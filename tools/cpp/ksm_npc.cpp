// ksm_npc.cpp — picks pedestrian NPC walking routes along the real road samples (C++17).
//
// Reads tools/build/road_samples.txt (same kerb samples the C++ map compiler uses: road
// centre points every ~2 m in OSM road order) and tools/build/hotspots.txt (busy places),
// then writes assets/map/npcs.json with ~36 routes: model variant, walking speed, start
// offset and the polyline the NPC ping-pongs along (loaded by scripts/npc_manager.gd).
//
// Build:  g++ -O2 -std=c++17 tools/cpp/ksm_npc.cpp -o tools/cpp/ksm_npc
// Run:    tools/cpp/ksm_npc            (from the project root)
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

namespace {

struct Sample { double x = 0, z = 0; int seq = 0; };
struct Hotspot { double x = 0, z = 0, r = 0, w = 0; };

uint64_t mix64(uint64_t x) {
    x += 0x9E3779B97F4A7C15ull;
    x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ull;
    x = (x ^ (x >> 27)) * 0x94D049BB133111EBull;
    return x ^ (x >> 31);
}

}  // namespace

int main(int argc, char** argv) {
    std::string root = ".";
    int target = 36;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--root" && i + 1 < argc) root = argv[++i];
        else if (a == "--count" && i + 1 < argc) target = std::stoi(argv[++i]);
    }

    // ---- road samples (real OSM roads, consecutive samples ~2 m apart inside one road)
    std::vector<Sample> rs;
    {
        std::ifstream in(root + "/tools/build/road_samples.txt");
        if (!in) { std::fprintf(stderr, "[ksm_npc] missing tools/build/road_samples.txt\n"); return 1; }
        std::string line;
        double px = 1e30, pz = 1e30;
        int seq = -1;
        while (std::getline(in, line)) {
            if (line.empty() || line[0] == '#') continue;
            std::istringstream ls(line);
            double x, z, y, tx, tz, off;
            int cls, fl, fr;
            if (!(ls >> x >> z >> y >> tx >> tz >> cls >> off >> fl >> fr)) continue;
            double d = std::hypot(x - px, z - pz);
            if (d > 5.5) ++seq;            // new road / big jump -> new sequence
            Sample s;
            s.x = x; s.z = z; s.seq = seq;
            rs.push_back(s);
            px = x; pz = z;
        }
    }
    if (rs.empty()) { std::fprintf(stderr, "[ksm_npc] no road samples\n"); return 1; }
    int seqs = rs.back().seq + 1;
    std::fprintf(stderr, "[ksm_npc] samples %zu, sequences %d\n", rs.size(), seqs);

    // ---- hotspots (busy places -> NPC routes start there)
    std::vector<Hotspot> hots;
    {
        std::ifstream in(root + "/tools/build/hotspots.txt");
        std::string line;
        while (std::getline(in, line)) {
            if (line.empty() || line[0] == '#') continue;
            std::istringstream ls(line);
            Hotspot h;
            if (ls >> h.x >> h.z >> h.r >> h.w) hots.push_back(h);
        }
    }

    uint64_t rng = mix64(0x5EEDCAFEull);
    auto rnd = [&]() {
        rng = mix64(rng);
        return double(rng >> 11) / 9007199254740992.0;
    };

    // ---- pick routes
    struct Route { int model; double speed, start; std::vector<int> idx; };
    std::vector<Route> routes;
    std::vector<bool> used(rs.size(), false);
    int tries = 0;
    while (int(routes.size()) < target && tries < target * 12) {
        ++tries;
        // anchor: nearest road sample to a random hotspot (busy areas get more pedestrians)
        int si = -1;
        if (!hots.empty() && rnd() < 0.85) {
            const Hotspot& h = hots[size_t(rnd() * hots.size()) % hots.size()];
            double best = 1e30;
            for (int i = 0; i < int(rs.size()); i += 7) {
                double dx = rs[i].x - h.x, dz = rs[i].z - h.z, d = dx * dx + dz * dz;
                if (d < best) { best = d; si = i; }
            }
            // refine around best
            int lo = std::max(0, si - 7), hi = std::min(int(rs.size()) - 1, si + 7);
            for (int i = lo; i <= hi; ++i) {
                double dx = rs[i].x - h.x, dz = rs[i].z - h.z, d = dx * dx + dz * dz;
                if (d < best) { best = d; si = i; }
            }
            if (best > 260.0 * 260.0) si = -1;
        }
        if (si < 0) si = int(rnd() * rs.size()) % int(rs.size());
        if (used[si]) continue;

        // build a polyline forward (and backward if short) inside the same road sequence
        std::vector<int> path;
        path.push_back(si);
        int max_len = 26 + int(rnd() * 26);
        double length = 0.0;
        auto seglen = [&](int a, int b) { return std::hypot(rs[a].x - rs[b].x, rs[a].z - rs[b].z); };
        int seq = rs[si].seq;
        int f = si;
        while (int(path.size()) < max_len && f + 1 < int(rs.size()) && rs[f + 1].seq == seq) {
            if (used[f + 1]) break;
            length += seglen(f, f + 1);
            path.push_back(++f);
        }
        int b = path.front();
        int guard = 0;
        while (length < 60.0 && b - 1 >= 0 && rs[b - 1].seq == seq && guard++ < 40) {
            if (used[b - 1]) break;
            length += seglen(b, b - 1);
            path.insert(path.begin(), --b);
        }
        if (length < 45.0 || path.size() < 16) continue;
        for (int k : path) used[k] = true;

        Route rt;
        rt.model = int(rnd() * 3.0) % 3;
        rt.speed = 1.05 + rnd() * 0.55;
        rt.start = rnd() * length;
        rt.idx = path;
        routes.push_back(std::move(rt));
    }

    // ---- write assets/map/npcs.json
    std::string js = "{\"models\":[\"npc_a\",\"npc_b\",\"npc_c\"],\"npcs\":[";
    size_t total_pts = 0;
    for (size_t r = 0; r < routes.size(); ++r) {
        const Route& rt = routes[r];
        char buf[160];
        std::snprintf(buf, sizeof(buf), "%s{\"m\":%d,\"s\":%.2f,\"d\":%.1f,\"pts\":[",
                      r ? "," : "", rt.model, rt.speed, rt.start);
        js += buf;
        for (size_t k = 0; k < rt.idx.size(); ++k) {
            const Sample& s = rs[rt.idx[k]];
            std::snprintf(buf, sizeof(buf), "%s[%.2f,%.2f]", k ? "," : "", s.x, s.z);
            js += buf;
            ++total_pts;
        }
        js += "]}";
    }
    js += "]}";
    std::ofstream out(root + "/assets/map/npcs.json");
    out << js << "\n";
    std::printf("[ksm_npc] %zu routes, %zu polyline points -> assets/map/npcs.json\n", routes.size(), total_pts);
    return 0;
}
