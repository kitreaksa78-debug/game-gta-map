// ksm_map.cpp — Kampong Som Explorer map compiler (C++17, no external libraries).
//
// Programmer step of the content pipeline:
//   1. reads the road curb samples and hotspots exported by tools/generate_world.py
//      (tools/build/road_samples.txt, tools/build/hotspots.txt),
//   2. picks parking spots along the real roads (spacing, hotspots, road class) and
//      writes parked-vehicle placements for the Blender-authored GLB models
//      (assets/map/vehicles.json),
//   3. inspects every vehicle GLB in assets/models/props (GLB 2.0 container parser:
//      JSON chunk, accessors, materials) and writes assets/map/models_index.json.
//
// Build:  g++ -O2 -std=c++17 tools/cpp/ksm_map.cpp -o tools/cpp/ksm_map
// Run:    tools/cpp/ksm_map            (from the project root)
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

namespace {

struct Rng {
    uint64_t s = 0x9E3779B97F4A7C15ull;
    uint64_t next() {
        s ^= s << 13; s ^= s >> 7; s ^= s << 17;
        return s;
    }
    double uniform() { return (next() >> 11) * (1.0 / 9007199254740992.0); }
    double range(double a, double b) { return a + (b - a) * uniform(); }
    int pick(const std::vector<double>& w) {
        double sum = 0.0;
        for (double v : w) sum += v;
        double r = uniform() * sum;
        for (size_t i = 0; i < w.size(); ++i) {
            r -= w[i];
            if (r <= 0.0) return static_cast<int>(i);
        }
        return static_cast<int>(w.size()) - 1;
    }
};

struct Sample {
    double x, z, y;      // road centre point + terrain height
    double tx, tz;       // unit tangent
    int cls;             // OSM road class (0..2)
    double off;          // lateral offset (m) from centreline to the kerb parking lane
    bool freeL, freeR;   // kerb side is clear for parking
};

struct Hotspot { double x, z, radius, weight; };

std::string read_file(const std::string& path, bool& ok) {
    std::ifstream in(path, std::ios::binary);
    if (!in) { ok = false; return {}; }
    std::ostringstream ss; ss << in.rdbuf();
    ok = true;
    return ss.str();
}

// ------------------------------------------------------------------ GLB inspection
struct GlbInfo {
    std::string path;
    size_t bytes = 0;
    int version = 0;
    bool valid = false;
    int meshes = 0, primitives = 0, triangles = 0;
    std::vector<std::string> materials;
};

// Finds the JSON array that starts at `key` (e.g. "\"accessors\":[") and returns the
// slice [begin, end) of the array body, matching brackets/strings.
bool find_array(const std::string& js, const std::string& key, size_t& begin, size_t& end) {
    size_t p = js.find(key);
    if (p == std::string::npos) return false;
    p = js.find('[', p + key.size());
    if (p == std::string::npos) return false;
    int depth = 0; bool instr = false, esc = false;
    for (size_t i = p; i < js.size(); ++i) {
        char c = js[i];
        if (instr) {
            if (esc) esc = false;
            else if (c == '\\') esc = true;
            else if (c == '"') instr = false;
            continue;
        }
        if (c == '"') instr = true;
        else if (c == '[' || c == '{') ++depth;
        else if (c == ']' || c == '}') {
            --depth;
            if (depth == 0) { begin = p + 1; end = i; return true; }
        }
    }
    return false;
}

// All occurrences of "<key>":<int> inside a JSON slice.
std::vector<long long> ints_after(const std::string& slice, const std::string& key) {
    std::vector<long long> out;
    size_t pos = 0;
    while (true) {
        size_t p = slice.find(key, pos);
        if (p == std::string::npos) break;
        p += key.size();
        while (p < slice.size() && (slice[p] == ' ' || slice[p] == '\t' || slice[p] == '\n')) ++p;
        size_t q = p;
        while (q < slice.size() && (isdigit(static_cast<unsigned char>(slice[q])))) ++q;
        if (q > p) out.push_back(std::stoll(slice.substr(p, q - p)));
        pos = p;
    }
    return out;
}

// Split a JSON array body into top-level object slices.
std::vector<std::string> split_objects(const std::string& body) {
    std::vector<std::string> out;
    int depth = 0; bool instr = false, esc = false; size_t start = std::string::npos;
    for (size_t i = 0; i < body.size(); ++i) {
        char c = body[i];
        if (instr) {
            if (esc) esc = false;
            else if (c == '\\') esc = true;
            else if (c == '"') instr = false;
            continue;
        }
        if (c == '"') instr = true;
        else if (c == '{') { if (depth == 0) start = i; ++depth; }
        else if (c == '}') {
            --depth;
            if (depth == 0 && start != std::string::npos) { out.push_back(body.substr(start, i - start + 1)); start = std::string::npos; }
        }
    }
    return out;
}

std::string first_string(const std::string& obj, const std::string& key) {
    size_t p = obj.find(key);
    if (p == std::string::npos) return {};
    p = obj.find('"', p + key.size());
    if (p == std::string::npos) return {};
    size_t q = obj.find('"', p + 1);
    if (q == std::string::npos) return {};
    return obj.substr(p + 1, q - p - 1);
}

GlbInfo inspect_glb(const std::string& path) {
    GlbInfo info;
    info.path = path;
    bool ok = false;
    std::string data = read_file(path, ok);
    if (!ok) return info;
    info.bytes = data.size();
    if (data.size() < 20) return info;
    uint32_t magic, version, length;
    std::memcpy(&magic, data.data(), 4);
    std::memcpy(&version, data.data() + 4, 4);
    std::memcpy(&length, data.data() + 8, 4);
    if (magic != 0x46546C67u || version != 2) return info;   // "glTF"
    info.version = static_cast<int>(version);
    uint32_t json_len = 0, json_type = 0;
    std::memcpy(&json_len, data.data() + 12, 4);
    std::memcpy(&json_type, data.data() + 16, 4);
    if (json_type != 0x4E4F534Au || 20 + json_len > data.size()) return info;   // "JSON"
    std::string js = data.substr(20, json_len);
    info.valid = true;

    // accessors: count per accessor index
    std::vector<long long> acc_count;
    size_t b = 0, e = 0;
    if (find_array(js, "\"accessors\":", b, e)) {
        for (const std::string& o : split_objects(js.substr(b, e - b))) {
            auto v = ints_after(o, "\"count\":");
            acc_count.push_back(v.empty() ? 0 : v[0]);
        }
    }
    // materials: names
    if (find_array(js, "\"materials\":", b, e)) {
        for (const std::string& o : split_objects(js.substr(b, e - b))) {
            std::string n = first_string(o, "\"name\":");
            if (!n.empty()) info.materials.push_back(n);
        }
    }
    // meshes -> primitives -> indices accessor
    if (find_array(js, "\"meshes\":", b, e)) {
        for (const std::string& mesh : split_objects(js.substr(b, e - b))) {
            ++info.meshes;
            size_t pb = 0, pe = 0;
            if (!find_array(mesh, "\"primitives\":", pb, pe)) continue;
            std::string prims = mesh.substr(pb, pe - pb);
            for (const std::string& prim : split_objects(prims)) {
                ++info.primitives;
                auto idx = ints_after(prim, "\"indices\":");
                if (!idx.empty() && idx[0] >= 0 && static_cast<size_t>(idx[0]) < acc_count.size())
                    info.triangles += static_cast<int>(acc_count[idx[0]] / 3);
            }
        }
    }
    return info;
}

std::string json_escape(const std::string& s) {
    std::string o;
    for (char c : s) { if (c == '"' || c == '\\') o += '\\'; o += c; }
    return o;
}

const char* kModels[] = {
    "car_sedan_white", "car_sedan_red", "car_sedan_silver", "car_hatch_yellow",
    "car_suv_white", "car_suv_silver", "car_suv_black",
    "car_pickup_blue", "car_pickup_silver", "tuk_tuk", "motorbike",
};
const double kModelWeight[] = {
    11.0, 8.0, 10.0, 9.0,
    9.0, 8.0, 7.0,
    7.0, 7.0, 9.0, 9.0,
};

}  // namespace

int main(int argc, char** argv) {
    std::string root = ".";
    int max_vehicles = 820;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--root" && i + 1 < argc) root = argv[++i];
        else if (a == "--max" && i + 1 < argc) max_vehicles = std::stoi(argv[++i]);
    }

    // ---- 1. load road samples + hotspots
    bool ok = false;
    std::string sfile = read_file(root + "/tools/build/road_samples.txt", ok);
    if (!ok) { std::fprintf(stderr, "[ksm_map] missing tools/build/road_samples.txt (run tools/generate_world.py first)\n"); return 1; }
    std::vector<Sample> samples;
    {
        std::istringstream in(sfile);
        std::string line;
        while (std::getline(in, line)) {
            if (line.empty() || line[0] == '#') continue;
            std::istringstream ls(line);
            Sample s{};
            int fl = 0, fr = 0;
            if (ls >> s.x >> s.z >> s.y >> s.tx >> s.tz >> s.cls >> s.off >> fl >> fr) {
                s.freeL = fl != 0; s.freeR = fr != 0;
                samples.push_back(s);
            }
        }
    }
    std::vector<Hotspot> hotspots;
    std::string hfile = read_file(root + "/tools/build/hotspots.txt", ok);
    if (ok) {
        std::istringstream in(hfile);
        std::string line;
        while (std::getline(in, line)) {
            if (line.empty() || line[0] == '#') continue;
            std::istringstream ls(line);
            Hotspot h{};
            if (ls >> h.x >> h.z >> h.radius >> h.weight) hotspots.push_back(h);
        }
    }
    std::printf("[ksm_map] road samples: %zu, hotspots: %zu\n", samples.size(), hotspots.size());

    // ---- 2. inspect GLB models
    std::vector<GlbInfo> infos;
    for (const char* m : kModels) infos.push_back(inspect_glb(root + "/assets/models/props/" + m + ".glb"));
    {
        std::ofstream out(root + "/assets/map/models_index.json");
        out << "{\"models\":[";
        for (size_t i = 0; i < infos.size(); ++i) {
            const GlbInfo& g = infos[i];
            if (i) out << ",";
            out << "{\"name\":\"" << json_escape(g.path.substr(g.path.find_last_of('/') + 1)) << "\",\"valid\":" << (g.valid ? "true" : "false")
                << ",\"bytes\":" << g.bytes << ",\"meshes\":" << g.meshes << ",\"primitives\":" << g.primitives
                << ",\"triangles\":" << g.triangles << ",\"materials\":[";
            for (size_t k = 0; k < g.materials.size(); ++k) { if (k) out << ","; out << "\"" << json_escape(g.materials[k]) << "\""; }
            out << "]}";
        }
        out << "]}\n";
    }
    int bad = 0, total_tris = 0;
    for (const GlbInfo& g : infos) {
        if (!g.valid || g.materials.empty() || g.triangles <= 0) ++bad;
        total_tris += g.triangles;
    }
    std::printf("[ksm_map] models: %zu GLB, %d triangles, %d invalid\n", infos.size(), total_tris, bad);
    if (bad > 0) { std::fprintf(stderr, "[ksm_map] invalid GLB models found, abort\n"); return 2; }

    // ---- 3. pick parking spots
    Rng rng;
    struct Spot { int mi; double x, y, z, yaw; };
    std::vector<Spot> spots;
    std::map<std::pair<int, int>, std::vector<int>> grid;   // 9 m buckets -> chosen indices
    auto blocked = [&](double x, double z, double min_d) {
        int gx = static_cast<int>(std::floor(x / 9.0)), gz = static_cast<int>(std::floor(z / 9.0));
        for (int ix = gx - 1; ix <= gx + 1; ++ix)
            for (int iz = gz - 1; iz <= gz + 1; ++iz) {
                auto it = grid.find({ix, iz});
                if (it == grid.end()) continue;
                for (int k : it->second) {
                    double dx = spots[k].x - x, dz = spots[k].z - z;
                    if (dx * dx + dz * dz < min_d * min_d) return true;
                }
            }
        return false;
    };

    // visit samples in a deterministic pseudo-random order
    std::vector<int> order(samples.size());
    for (size_t i = 0; i < order.size(); ++i) order[i] = static_cast<int>(i);
    for (size_t i = order.size(); i > 1; --i) {
        size_t j = static_cast<size_t>(rng.next() % i);
        std::swap(order[i - 1], order[j]);
    }
    for (int si : order) {
        if (static_cast<int>(spots.size()) >= max_vehicles) break;
        const Sample& s = samples[si];
        // density weight from hotspots (busy places get more cars)
        double w = 1.0;
        for (const Hotspot& h : hotspots) {
            double d = std::hypot(s.x - h.x, s.z - h.z);
            w += h.weight * std::exp(-d / h.radius);
        }
        // also thin out long quiet roads so busy roads look livelier
        if (rng.uniform() * 8.5 > w) continue;
        bool side_left = (s.freeL && s.freeR) ? (rng.next() & 1) != 0 : s.freeL;
        if (!side_left && !s.freeR) continue;
        double side = side_left ? 1.0 : -1.0;
        double nx = -s.tz * side, nz = s.tx * side;
        double x = s.x + nx * s.off, z = s.z + nz * s.off;
        if (blocked(x, z, 5.2)) continue;
        // heading: random direction along the road (+ small parking jitter)
        double dir = (rng.next() & 1) ? 1.0 : -1.0;
        double tx = s.tx * dir, tz = s.tz * dir;
        double yaw = std::atan2(tz, -tx) + rng.range(-0.05, 0.05);
        // model choice: small vehicles prefer kerbs near hotspots, SUVs/pickups main roads
        std::vector<double> mw(std::begin(kModelWeight), std::end(kModelWeight));
        double busy = w - 1.0;
        mw[9] *= 1.0 + 0.9 * busy;   // tuk_tuk
        mw[10] *= 1.0 + 0.7 * busy;  // motorbike
        if (s.cls == 0) { mw[4] *= 1.35; mw[5] *= 1.35; mw[6] *= 1.35; }  // SUVs on main roads
        int mi = rng.pick(mw);
        double y = s.y + 0.085 + 0.004 * s.cls;
        int idx = static_cast<int>(spots.size());
        spots.push_back({mi, x, y, z, yaw});
        grid[{static_cast<int>(std::floor(x / 9.0)), static_cast<int>(std::floor(z / 9.0))}].push_back(idx);
    }

    // ---- 4. write vehicles.json
    std::map<std::string, int> counts;
    {
        std::ofstream out(root + "/assets/map/vehicles.json");
        out << "{\"instances\":[";
        for (size_t i = 0; i < spots.size(); ++i) {
            const Spot& sp = spots[i];
            const char* m = kModels[sp.mi];
            counts[m]++;
            if (i) out << ",";
            char buf[160];
            std::snprintf(buf, sizeof(buf), "[\"%s\",%.2f,%.2f,%.2f,%.3f,1.0]", m, sp.x, sp.y, sp.z, sp.yaw);
            out << buf;
        }
        out << "]}\n";
    }
    std::printf("[ksm_map] placed %zu parked vehicles -> assets/map/vehicles.json\n", spots.size());
    for (auto& kv : counts) std::printf("  %-20s %d\n", kv.first.c_str(), kv.second);
    return 0;
}
