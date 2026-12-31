// ksm_objects.cpp — C++ object builder + rooftop detail compiler for Kampong Som Explorer.
//
// C++17, no external libraries. Two jobs:
//   1. Builds high-detail GLB models of street/building objects in C++ (its own glTF 2.0
//      binary writer: positions, normals, UVs, vertex colours, named materials):
//        assets/models/props/roof_water_tank.glb
//        assets/models/props/roof_solar_heater.glb
//        assets/models/props/roof_billboard.glb
//   2. Reads the real OSM map (assets/map/kampong_som.bin, KSMAP001: DEM heights + building
//      footprints) and places those objects on flat roofs of the real buildings, writing
//      assets/map/details.json (same format as props.json, loaded by world_builder.gd).
//
// Build:  g++ -O2 -std=c++17 tools/cpp/ksm_objects.cpp -o tools/cpp/ksm_objects
// Run:    tools/cpp/ksm_objects        (from the project root)
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>
#include <string>
#include <vector>

namespace {

const double PI = 3.14159265358979323846;

// ------------------------------------------------------------------ math
struct V3 { double x = 0, y = 0, z = 0; };
V3 operator+(V3 a, V3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
V3 operator-(V3 a, V3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
V3 operator*(V3 a, double s) { return {a.x * s, a.y * s, a.z * s}; }
V3 cross(V3 a, V3 b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
double len(V3 a) { return std::sqrt(a.x * a.x + a.y * a.y + a.z * a.z); }
V3 norm(V3 a) { double l = len(a); return l > 1e-12 ? a * (1.0 / l) : V3{0, 1, 0}; }

// ------------------------------------------------------------------ geometry container
struct Surf {
    std::vector<float> pos, nrm, uv, col;
    std::vector<uint32_t> idx;
};
struct Model {
    std::map<std::string, Surf> s;
    Surf& surf(const std::string& m) { return s[m]; }
};

void tri(Surf& s, V3 a, V3 b, V3 c, V3 na, V3 nb, V3 nc,
         double ua, double va, double ub, double vb, double uc, double vc,
         float r = 1.0f, float g = 1.0f, float bl = 1.0f) {
    uint32_t i = static_cast<uint32_t>(s.pos.size() / 3);
    auto push = [&](V3 p, V3 n, double u, double v) {
        s.pos.insert(s.pos.end(), {static_cast<float>(p.x), static_cast<float>(p.y), static_cast<float>(p.z)});
        s.nrm.insert(s.nrm.end(), {static_cast<float>(n.x), static_cast<float>(n.y), static_cast<float>(n.z)});
        s.uv.insert(s.uv.end(), {static_cast<float>(u), static_cast<float>(v)});
        s.col.insert(s.col.end(), {r, g, bl, 1.0f});
    };
    push(a, na, ua, va);
    push(b, nb, ub, vb);
    push(c, nc, uc, vc);
    s.idx.insert(s.idx.end(), {i, i + 1, i + 2});
}

// Box around centre with optional yaw (radians around Y). Face UVs in metres / uvs.
void box(Model& mb, const std::string& mat, double cx, double cy, double cz,
         double sx, double sy, double sz, double yaw = 0.0, double uvs = 2.0, float tint = 1.0f) {
    Surf& s = mb.surf(mat);
    double hx = sx * 0.5, hy = sy * 0.5, hz = sz * 0.5;
    double c = std::cos(yaw), sn = std::sin(yaw);
    auto tr = [&](double x, double y, double z) -> V3 { return {cx + x * c + z * sn, cy + y, cz - x * sn + z * c}; };
    auto rn = [&](double x, double y, double z) -> V3 { return {x * c + z * sn, y, -x * sn + z * c}; };
    auto face = [&](V3 p0, V3 p1, V3 p2, V3 p3, V3 n, double uw, double uh) {
        tri(s, p0, p1, p2, n, n, n, 0, uh, uw, uh, uw, 0, tint, tint, tint);
        tri(s, p0, p2, p3, n, n, n, 0, uh, uw, 0, 0, 0, tint, tint, tint);
    };
    face(tr(hx, -hy, hz), tr(hx, -hy, -hz), tr(hx, hy, -hz), tr(hx, hy, hz), rn(1, 0, 0), 2 * hz / uvs, 2 * hy / uvs);
    face(tr(-hx, -hy, -hz), tr(-hx, -hy, hz), tr(-hx, hy, hz), tr(-hx, hy, -hz), rn(-1, 0, 0), 2 * hz / uvs, 2 * hy / uvs);
    face(tr(-hx, -hy, hz), tr(hx, -hy, hz), tr(hx, hy, hz), tr(-hx, hy, hz), rn(0, 0, 1), 2 * hx / uvs, 2 * hy / uvs);
    face(tr(hx, -hy, -hz), tr(-hx, -hy, -hz), tr(-hx, hy, -hz), tr(hx, hy, -hz), rn(0, 0, -1), 2 * hx / uvs, 2 * hy / uvs);
    face(tr(-hx, hy, -hz), tr(-hx, hy, hz), tr(hx, hy, hz), tr(hx, hy, -hz), rn(0, 1, 0), 2 * hx / uvs, 2 * hz / uvs);
    face(tr(-hx, -hy, hz), tr(-hx, -hy, -hz), tr(hx, -hy, -hz), tr(hx, -hy, hz), rn(0, -1, 0), 2 * hx / uvs, 2 * hz / uvs);
}

// Cylinder / cone along an arbitrary axis. Smooth side normals, optional caps.
void cyl(Model& mb, const std::string& mat, V3 base, V3 axis, double r0, double r1, double h,
         int segs, bool cap0, bool cap1, float tint = 1.0f, double uvs = 1.0) {
    Surf& s = mb.surf(mat);
    V3 w = norm(axis);
    V3 t = std::fabs(w.y) > 0.9 ? V3{1, 0, 0} : V3{0, 1, 0};
    V3 u = norm(cross(t, w));
    V3 v = cross(w, u);
    auto ring = [&](double rr, double hh, double a) -> V3 {
        return base + w * hh + u * (std::cos(a) * rr) + v * (std::sin(a) * rr);
    };
    auto rn = [&](double a) -> V3 { return norm(u * std::cos(a) + v * std::sin(a)); };
    for (int i = 0; i < segs; ++i) {
        double a0 = i * 2.0 * PI / segs, a1 = (i + 1) * 2.0 * PI / segs;
        V3 p00 = ring(r0, 0, a0), p01 = ring(r0, 0, a1), p10 = ring(r1, h, a0), p11 = ring(r1, h, a1);
        V3 n0 = rn(a0), n1 = rn(a1);
        if (r0 > 1e-5) {
            double u0 = i / double(segs) * uvs, u1 = (i + 1) / double(segs) * uvs;
            tri(s, p01, p00, p10, n1, n0, n0, u1, 0, u0, 0, u0, h / uvs, tint, tint, tint);
            tri(s, p01, p10, p11, n1, n0, n1, u1, 0, u0, h / uvs, u1, h / uvs, tint, tint, tint);
        } else {
            // cone tip at p10 (degenerate base ring)
            double u0 = i / double(segs) * uvs, u1 = (i + 1) / double(segs) * uvs;
            tri(s, p01, p00, p10, n1, n0, w, u1, 0, u0, 0, (u0 + u1) * 0.5, h / uvs, tint, tint, tint);
        }
    }
    if (cap0 && r0 > 1e-5) {
        V3 n = w * -1.0, c0 = base;
        for (int i = 0; i < segs; ++i) {
            double a0 = i * 2.0 * PI / segs, a1 = (i + 1) * 2.0 * PI / segs;
            tri(s, c0, ring(r0, 0, a1), ring(r0, 0, a0), n, n, n, 0.5, 0.5,
                0.5 + 0.5 * std::cos(a1), 0.5 + 0.5 * std::sin(a1),
                0.5 + 0.5 * std::cos(a0), 0.5 + 0.5 * std::sin(a0), tint, tint, tint);
        }
    }
    if (cap1 && r1 > 1e-5) {
        V3 c1 = base + w * h;
        for (int i = 0; i < segs; ++i) {
            double a0 = i * 2.0 * PI / segs, a1 = (i + 1) * 2.0 * PI / segs;
            tri(s, c1, ring(r1, h, a0), ring(r1, h, a1), w, w, w, 0.5, 0.5,
                0.5 + 0.5 * std::cos(a0), 0.5 + 0.5 * std::sin(a0),
                0.5 + 0.5 * std::cos(a1), 0.5 + 0.5 * std::sin(a1), tint, tint, tint);
        }
    }
}

// ------------------------------------------------------------------ material table
struct MatDef { float r, g, b, metal, rough; };
MatDef mat_def(const std::string& n) {
    static const std::map<std::string, MatDef> t = {
        {"metal_light", {0.72f, 0.75f, 0.78f, 0.65f, 0.35f}},
        {"metal_dark", {0.16f, 0.18f, 0.20f, 0.60f, 0.45f}},
        {"metal_grey", {0.42f, 0.45f, 0.48f, 0.55f, 0.45f}},
        {"silver", {0.80f, 0.82f, 0.85f, 0.85f, 0.28f}},
        {"glass_window", {0.30f, 0.42f, 0.55f, 0.35f, 0.08f}},
        {"glass_dark", {0.10f, 0.16f, 0.22f, 0.40f, 0.10f}},
        {"white_wall", {0.92f, 0.90f, 0.84f, 0.0f, 0.85f}},
        {"red_wall", {0.62f, 0.20f, 0.14f, 0.0f, 0.85f}},
        {"blue_wall", {0.45f, 0.66f, 0.78f, 0.0f, 0.85f}},
        {"yellow_wall", {0.92f, 0.72f, 0.20f, 0.0f, 0.85f}},
        {"emissive_warm", {1.00f, 0.80f, 0.46f, 0.0f, 0.40f}},
        {"concrete", {0.66f, 0.65f, 0.62f, 0.0f, 0.90f}},
        {"roof_metal", {0.62f, 0.66f, 0.70f, 0.25f, 0.55f}},
    };
    auto it = t.find(n);
    if (it == t.end()) return {0.7f, 0.7f, 0.7f, 0.0f, 0.8f};
    return it->second;
}

// ------------------------------------------------------------------ models
void build_water_tank(Model& mb) {
    const char* md = "metal_dark";
    // steel stand: 4 legs + ring braces + platform
    for (double lx : {-0.66, 0.66})
        for (double lz : {-0.66, 0.66})
            cyl(mb, md, {lx, 0, lz}, {0, 1, 0}, 0.05, 0.05, 1.02, 8, false, false);
    box(mb, md, 0, 0.5, 0.66, 1.32, 0.05, 0.05);
    box(mb, md, 0, 0.5, -0.66, 1.32, 0.05, 0.05);
    box(mb, md, 0.66, 0.5, 0, 0.05, 0.05, 1.32);
    box(mb, md, -0.66, 0.5, 0, 0.05, 0.05, 1.32);
    box(mb, md, 0, 1.02, 0, 1.55, 0.06, 1.55);
    // stainless tank body (28 segments, smooth) + dome cap
    cyl(mb, "metal_light", {0, 1.06, 0}, {0, 1, 0}, 0.93, 0.93, 1.50, 28, false, false);
    cyl(mb, "metal_light", {0, 2.56, 0}, {0, 1, 0}, 0.93, 0.58, 0.30, 28, false, true);
    // reinforcing bands
    cyl(mb, "metal_grey", {0, 1.30, 0}, {0, 1, 0}, 0.955, 0.955, 0.06, 28, false, false);
    cyl(mb, "metal_grey", {0, 2.15, 0}, {0, 1, 0}, 0.955, 0.955, 0.04, 28, false, false);
    // top hatch
    cyl(mb, "silver", {0, 2.86, 0}, {0, 1, 0}, 0.20, 0.20, 0.10, 14, true, true);
    // inlet pipe + elbow
    cyl(mb, md, {1.05, 0, 0}, {0, 1, 0}, 0.045, 0.045, 1.45, 8, false, false);
    box(mb, md, 0.74, 1.42, 0, 0.68, 0.045, 0.045);
    // ladder
    for (double lz : {-0.22, 0.22}) box(mb, md, -1.02, 1.95, lz, 0.045, 1.85, 0.045);
    for (int k = 0; k < 6; ++k) box(mb, md, -1.02, 1.10 + k * 0.30, 0, 0.04, 0.04, 0.44);
}

void build_solar_heater(Model& mb) {
    // frame rails
    box(mb, "metal_light", 0, 0.16, 0.52, 2.30, 0.06, 0.06);
    box(mb, "metal_light", 0, 0.10, -0.62, 2.30, 0.06, 0.06);
    for (double lx : {-1.0, 1.0}) {
        box(mb, "metal_light", lx, 0.24, 0.52, 0.06, 0.48, 0.06);
        box(mb, "metal_light", lx, 0.10, -0.62, 0.06, 0.20, 0.06);
        box(mb, "metal_light", lx, 0.30, -0.05, 0.05, 0.05, 0.80);
    }
    // horizontal tank
    cyl(mb, "metal_light", {-0.85, 0.74, 0.50}, {1, 0, 0}, 0.22, 0.22, 1.70, 20, true, true);
    // evacuated glass tubes (sloped from tank down to the front rail)
    V3 dir = norm({0, -0.55, -1.05});
    for (int k = 0; k < 10; ++k) {
        double x = -0.72 + k * 0.16;
        cyl(mb, "glass_dark", {x, 0.68, 0.38}, dir, 0.04, 0.04, 1.20, 10, false, true);
    }
    // bottom manifold
    cyl(mb, "metal_grey", {-0.82, 0.11, -0.55}, {1, 0, 0}, 0.05, 0.05, 1.64, 10, true, true);
}

void build_billboard(Model& mb) {
    // steel posts
    for (double lx : {-2.5, 2.5})
        for (double lz : {-0.40, 0.40})
            cyl(mb, "metal_dark", {lx, 0, lz}, {0, 1, 0}, 0.09, 0.11, 3.40, 12, false, false);
    for (double lx : {-2.5, 2.5}) box(mb, "metal_dark", lx, 1.20, 0, 0.07, 0.07, 0.80);
    for (double ly : {1.30, 2.20, 3.10}) box(mb, "metal_dark", 0, ly, 0, 5.40, 0.09, 0.09);
    // painted panel + colour bands
    box(mb, "white_wall", 0, 2.20, 0.0, 5.40, 2.00, 0.14);
    box(mb, "red_wall", 0, 3.05, -0.085, 5.40, 0.34, 0.03);
    box(mb, "blue_wall", 0, 1.42, -0.085, 5.40, 0.26, 0.03);
    box(mb, "yellow_wall", 0.55, 2.30, -0.085, 2.60, 0.50, 0.03);
    // catwalk + railing
    box(mb, "metal_grey", 0, 1.18, -0.42, 5.60, 0.06, 0.85);
    for (int k = 0; k <= 6; ++k) {
        double x = -2.80 + k * (5.60 / 6.0);
        box(mb, "metal_dark", x, 1.60, -0.82, 0.05, 0.85, 0.05);
    }
    box(mb, "metal_dark", 0, 2.02, -0.82, 5.60, 0.05, 0.05);
    // spotlights on arms
    for (double lx : {-1.8, 0.0, 1.8}) {
        box(mb, "metal_dark", lx, 3.45, -0.30, 0.06, 0.06, 0.70);
        box(mb, "metal_dark", lx, 3.42, -0.65, 0.28, 0.12, 0.22);
        box(mb, "emissive_warm", lx, 3.34, -0.65, 0.22, 0.05, 0.16);
    }
}

// ------------------------------------------------------------------ GLB writer
void write_glb(const std::string& path, const Model& model, const std::string& name) {
    std::vector<uint8_t> blob;
    std::string views, accs, mats, prims;
    int view_n = 0, acc_n = 0, mat_n = 0;
    auto pad4 = [&]() { while (blob.size() % 4) blob.push_back(0); };
    auto add_view = [&](const void* data, size_t bytes, int target) -> int {
        pad4();
        uint32_t off = static_cast<uint32_t>(blob.size());
        const uint8_t* p = static_cast<const uint8_t*>(data);
        blob.insert(blob.end(), p, p + bytes);
        if (!views.empty()) views += ",";
        views += "{\"buffer\":0,\"byteOffset\":" + std::to_string(off) + ",\"byteLength\":" + std::to_string(bytes) +
                 ",\"target\":" + std::to_string(target) + "}";
        return view_n++;
    };
    auto add_acc = [&](int view, int comp, int count, const char* type, bool minmax, const float* mn, const float* mx) -> int {
        std::string a = "{\"bufferView\":" + std::to_string(view) + ",\"componentType\":" + std::to_string(comp) +
                        ",\"count\":" + std::to_string(count) + ",\"type\":\"" + type + "\"";
        if (minmax) {
            char b[256];
            std::snprintf(b, sizeof(b), ",\"min\":[%.6g,%.6g,%.6g],\"max\":[%.6g,%.6g,%.6g]",
                          mn[0], mn[1], mn[2], mx[0], mx[1], mx[2]);
            a += b;
        }
        a += "}";
        if (!accs.empty()) accs += ",";
        accs += a;
        return acc_n++;
    };

    for (const auto& kv : model.s) {
        const Surf& s = kv.second;
        if (s.idx.empty()) continue;
        size_t n = s.pos.size() / 3;
        float mn[3] = {1e30f, 1e30f, 1e30f}, mx[3] = {-1e30f, -1e30f, -1e30f};
        for (size_t i = 0; i < n; ++i) {
            for (int k = 0; k < 3; ++k) {
                float v = s.pos[i * 3 + k];
                if (v < mn[k]) mn[k] = v;
                if (v > mx[k]) mx[k] = v;
            }
        }
        int pv = add_view(s.pos.data(), s.pos.size() * 4, 34962);
        int pacc = add_acc(pv, 5126, static_cast<int>(n), "VEC3", true, mn, mx);
        int nv = add_view(s.nrm.data(), s.nrm.size() * 4, 34962);
        int nacc = add_acc(nv, 5126, static_cast<int>(n), "VEC3", false, nullptr, nullptr);
        int uv = add_view(s.uv.data(), s.uv.size() * 4, 34962);
        int uacc = add_acc(uv, 5126, static_cast<int>(n), "VEC2", false, nullptr, nullptr);
        int cv = add_view(s.col.data(), s.col.size() * 4, 34962);
        int cacc = add_acc(cv, 5126, static_cast<int>(n), "VEC4", false, nullptr, nullptr);
        int iv = add_view(s.idx.data(), s.idx.size() * 4, 34963);
        int iacc = add_acc(iv, 5125, static_cast<int>(s.idx.size()), "SCALAR", false, nullptr, nullptr);

        if (!prims.empty()) prims += ",";
        prims += "{\"attributes\":{\"POSITION\":" + std::to_string(pacc) + ",\"NORMAL\":" + std::to_string(nacc) +
                 ",\"TEXCOORD_0\":" + std::to_string(uacc) + ",\"COLOR_0\":" + std::to_string(cacc) +
                 "},\"indices\":" + std::to_string(iacc) + ",\"material\":" + std::to_string(mat_n) + ",\"mode\":4}";

        MatDef md = mat_def(kv.first);
        char mbuf[512];
        std::snprintf(mbuf, sizeof(mbuf),
                      "{\"name\":\"%s\",\"doubleSided\":true,\"pbrMetallicRoughness\":{\"baseColorFactor\":[%.3g,%.3g,%.3g,1],"
                      "\"metallicFactor\":%.3g,\"roughnessFactor\":%.3g}}",
                      kv.first.c_str(), md.r, md.g, md.b, md.metal, md.rough);
        if (!mats.empty()) mats += ",";
        mats += mbuf;
        ++mat_n;
    }

    std::string js = "{\"asset\":{\"version\":\"2.0\",\"generator\":\"Kampong Som C++ object builder\"},"
                     "\"scene\":0,\"scenes\":[{\"name\":\"" + name + "\",\"nodes\":[0]}],"
                     "\"nodes\":[{\"name\":\"" + name + "\",\"mesh\":0}],"
                     "\"meshes\":[{\"name\":\"" + name + "\",\"primitives\":[" + prims + "]}],"
                     "\"materials\":[" + mats + "],\"accessors\":[" + accs + "],\"bufferViews\":[" + views + "],"
                     "\"buffers\":[{\"byteLength\":" + std::to_string(blob.size()) + "}]}";
    while (js.size() % 4) js += ' ';
    while (blob.size() % 4) blob.push_back(0);
    uint32_t total = static_cast<uint32_t>(12 + 8 + js.size() + 8 + blob.size());
    std::ofstream out(path, std::ios::binary);
    uint32_t hdr[3] = {0x46546C67u, 2u, total};
    out.write(reinterpret_cast<const char*>(hdr), 12);
    uint32_t jh[2] = {static_cast<uint32_t>(js.size()), 0x4E4F534Au};
    out.write(reinterpret_cast<const char*>(jh), 8);
    out.write(js.data(), js.size());
    uint32_t bh[2] = {static_cast<uint32_t>(blob.size()), 0x004E4942u};
    out.write(reinterpret_cast<const char*>(bh), 8);
    out.write(reinterpret_cast<const char*>(blob.data()), blob.size());
}

size_t model_tris(const Model& m) {
    size_t n = 0;
    for (const auto& kv : m.s) n += kv.second.idx.size() / 3;
    return n;
}

// ------------------------------------------------------------------ map binary reader (KSMAP001)
struct Reader {
    std::vector<uint8_t> d;
    size_t off = 0;
    bool ok = true;
    template <class T> T rd() {
        T v{};
        if (off + sizeof(T) > d.size()) { ok = false; return v; }
        std::memcpy(&v, d.data() + off, sizeof(T));
        off += sizeof(T);
        return v;
    }
    void skip(size_t n) { off = std::min(d.size(), off + n); }
};

bool point_in_poly(const std::vector<float>& px, const std::vector<float>& pz, double x, double z) {
    bool inside = false;
    size_t n = px.size();
    if (n < 3) return false;
    size_t j = n - 1;
    for (size_t i = 0; i < n; ++i) {
        double xi = px[i], zi = pz[i], xj = px[j], zj = pz[j];
        if (((zi > z) != (zj > z)) && (x < (xj - xi) * (z - zi) / (zj - zi) + xi)) inside = !inside;
        j = i;
    }
    return inside;
}

uint64_t mix64(uint64_t x) {
    x += 0x9E3779B97F4A7C15ull;
    x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ull;
    x = (x ^ (x >> 27)) * 0x94D049BB133111EBull;
    return x ^ (x >> 31);
}

struct Building {
    int style = 0, roof = 0;
    double height = 0, cx = 0, cz = 0;
    double minx = 0, maxx = 0, minz = 0, maxz = 0, area = 0;
    std::vector<float> px, pz;
};

}  // namespace

int main(int argc, char** argv) {
    std::string root = ".";
    int max_instances = 900;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--root" && i + 1 < argc) root = argv[++i];
        else if (a == "--max" && i + 1 < argc) max_instances = std::stoi(argv[++i]);
    }

    // ---- 1. build GLB objects in C++
    {
        Model m;
        build_water_tank(m);
        write_glb(root + "/assets/models/props/roof_water_tank.glb", m, "roof_water_tank");
        std::printf("[ksm_objects] roof_water_tank.glb  %zu tris\n", model_tris(m));
    }
    {
        Model m;
        build_solar_heater(m);
        write_glb(root + "/assets/models/props/roof_solar_heater.glb", m, "roof_solar_heater");
        std::printf("[ksm_objects] roof_solar_heater.glb  %zu tris\n", model_tris(m));
    }
    {
        Model m;
        build_billboard(m);
        write_glb(root + "/assets/models/props/roof_billboard.glb", m, "roof_billboard");
        std::printf("[ksm_objects] roof_billboard.glb  %zu tris\n", model_tris(m));
    }

    // ---- 2. read the real map
    Reader r;
    {
        std::ifstream in(root + "/assets/map/kampong_som.bin", std::ios::binary);
        if (!in) { std::fprintf(stderr, "[ksm_objects] missing assets/map/kampong_som.bin\n"); return 1; }
        r.d.assign((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    }
    r.skip(8);                       // "KSMAP001"
    r.rd<uint32_t>();                // version
    r.rd<double>();                  // lat0
    r.rd<double>();                  // lon0
    float min_x = r.rd<float>(), max_x = r.rd<float>(), min_z = r.rd<float>(), max_z = r.rd<float>();
    uint32_t gn = r.rd<uint32_t>();
    std::vector<float> heights(static_cast<size_t>(gn) * gn);
    std::memcpy(heights.data(), r.d.data() + r.off, heights.size() * 4);
    r.skip(heights.size() * 4);
    uint32_t names_len = r.rd<uint32_t>();
    r.skip(names_len);
    uint32_t nr = r.rd<uint32_t>(), nrp = r.rd<uint32_t>();
    r.skip(static_cast<size_t>(nr) * 16 + static_cast<size_t>(nrp) * 8);
    uint32_t nb = r.rd<uint32_t>(), nbp = r.rd<uint32_t>();
    struct BH { int32_t name_off; uint8_t kind, style, roof, r; uint16_t floors, r2; float height, cx, cz; uint32_t first, cnt; };
    std::vector<BH> bhs(nb);
    for (uint32_t i = 0; i < nb; ++i) {
        BH h{};
        h.name_off = r.rd<int32_t>();
        h.kind = r.rd<uint8_t>(); h.style = r.rd<uint8_t>(); h.roof = r.rd<uint8_t>(); h.r = r.rd<uint8_t>();
        h.floors = r.rd<uint16_t>(); h.r2 = r.rd<uint16_t>();
        h.height = r.rd<float>(); h.cx = r.rd<float>(); h.cz = r.rd<float>();
        h.first = r.rd<uint32_t>(); h.cnt = r.rd<uint32_t>();
        bhs[i] = h;
    }
    std::vector<float> bpts(static_cast<size_t>(nbp) * 2);
    if (r.off + bpts.size() * 4 <= r.d.size()) std::memcpy(bpts.data(), r.d.data() + r.off, bpts.size() * 4);
    if (!r.ok || nb == 0) { std::fprintf(stderr, "[ksm_objects] map parse failed\n"); return 1; }

    auto height_at = [&](double x, double z) -> double {
        double fx = (x - min_x) / (max_x - min_x) * double(gn - 1);
        double fz = (z - min_z) / (max_z - min_z) * double(gn - 1);
        fx = std::clamp(fx, 0.0, double(gn) - 1.001);
        fz = std::clamp(fz, 0.0, double(gn) - 1.001);
        int i = int(fx), j = int(fz);
        double tx = fx - i, tz = fz - j;
        size_t i00 = size_t(j) * gn + i;
        double h00 = heights[i00], h10 = heights[i00 + 1];
        double h01 = heights[i00 + gn], h11 = heights[i00 + gn + 1];
        return (h00 * (1 - tx) + h10 * tx) * (1 - tz) + (h01 * (1 - tx) + h11 * tx) * tz;
    };

    std::vector<Building> blds;
    blds.reserve(nb);
    for (uint32_t i = 0; i < nb; ++i) {
        const BH& h = bhs[i];
        Building b;
        b.style = h.style; b.roof = h.roof; b.height = h.height; b.cx = h.cx; b.cz = h.cz;
        b.px.reserve(h.cnt); b.pz.reserve(h.cnt);
        double a = 0;
        b.minx = 1e30; b.maxx = -1e30; b.minz = 1e30; b.maxz = -1e30;
        for (uint32_t k = 0; k < h.cnt && h.first + k < nbp; ++k) {
            float x = bpts[(size_t(h.first + k)) * 2], z = bpts[(size_t(h.first + k)) * 2 + 1];
            b.px.push_back(x); b.pz.push_back(z);
            b.minx = std::min(b.minx, double(x)); b.maxx = std::max(b.maxx, double(x));
            b.minz = std::min(b.minz, double(z)); b.maxz = std::max(b.maxz, double(z));
        }
        size_t n = b.px.size();
        for (size_t k = 0; k < n; ++k) {
            size_t j = (k + 1) % n;
            a += double(b.px[k]) * double(b.pz[j]) - double(b.px[j]) * double(b.pz[k]);
        }
        b.area = std::fabs(a) * 0.5;
        blds.push_back(std::move(b));
    }
    std::printf("[ksm_objects] map: %u buildings, %u DEM cells\n", nb, gn * gn);

    // ---- 3. place objects on flat roofs of the real buildings
    const char* kModels[3] = {"roof_water_tank", "roof_solar_heater", "roof_billboard"};
    struct Spot { int mi; double x, y, z, yaw, sc; };
    std::vector<Spot> spots;
    std::map<std::pair<int, int>, std::vector<int>> grid;   // 12 m buckets (overlap check)
    auto too_close = [&](double x, double z, double min_d) {
        int gx = int(std::floor(x / 12.0)), gz = int(std::floor(z / 12.0));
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

    int counts[3] = {0, 0, 0};
    for (size_t bi = 0; bi < blds.size() && int(spots.size()) < max_instances; ++bi) {
        const Building& b = blds[bi];
        double h = b.height;
        bool flat = (b.roof == 0) || (h > 24.0 && b.roof != 2);
        if (!flat || b.style == 6 || h < 4.2 || b.area < 16.0) continue;
        double wx = b.maxx - b.minx, wz = b.maxz - b.minz;
        double maxw = std::max(wx, wz), minw = std::min(wx, wz);
        if (maxw < 2.6 || minw < 2.2) continue;

        uint64_t s = mix64(uint64_t(bi) * 0x9E3779B97F4A7C15ull + 77ull);
        auto rnd = [&]() {
            s = mix64(s);
            return double(s >> 11) / 9007199254740992.0;
        };

        double r = rnd();
        int kind = -1;
        if (h >= 16.0) {
            if (b.area >= 90.0 && maxw >= 8.5 && r < 0.32) kind = 2;
            else if (r < 0.68) kind = 0;
            else if (r < 0.74) kind = 1;
        } else if (h <= 14.0 && b.style == 0) {
            if (r < 0.42) kind = 0;
            else if (r < 0.80) kind = 1;
        } else {
            if (r < 0.50) kind = 0;
            else if (r < 0.62) kind = 1;
        }
        if (kind < 0) continue;
        double need = (kind == 0) ? 2.8 : (kind == 1 ? 2.8 : 9.5);
        if (maxw < need || minw < 2.2) {
            if (kind == 2) { kind = 0; need = 2.8; }
            else continue;
        }
        double lim_x = std::max(0.0, wx * 0.5 - need * 0.5);
        double lim_z = std::max(0.0, wz * 0.5 - need * 0.5);
        double px = 0, pz = 0;
        bool found = false;
        for (int t = 0; t < 8; ++t) {
            double ox = (rnd() * 2.0 - 1.0) * lim_x;
            double oz = (rnd() * 2.0 - 1.0) * lim_z;
            double tx = b.cx + ox, tz = b.cz + oz;
            if (!point_in_poly(b.px, b.pz, tx, tz)) continue;
            if (too_close(tx, tz, 3.2)) continue;
            px = tx; pz = tz; found = true;
            break;
        }
        if (!found) continue;

        double g = std::max(0.62, height_at(b.cx, b.cz));
        double top = g + h + 0.05;
        double yaw = (kind == 2) ? ((wx >= wz ? 0.0 : PI * 0.5) + (rnd() - 0.5) * 0.16) : rnd() * 2.0 * PI;
        double sc = (kind == 2) ? 1.0 : (0.92 + rnd() * 0.22);
        int idx = int(spots.size());
        spots.push_back({kind, b.cx + (px - b.cx), top, b.cx + (pz - b.cz), yaw, sc});
        // note: b.cx/b.cz are centroid; spots store absolute world x/z
        spots.back().x = px;
        spots.back().z = pz;
        grid[{int(std::floor(px / 12.0)), int(std::floor(pz / 12.0))}].push_back(idx);
        counts[kind]++;
    }

    // ---- 4. write details.json (props.json schema)
    std::string js = "{\"models\":[";
    for (int k = 0; k < 3; ++k) { if (k) js += ","; js += std::string("\"") + kModels[k] + "\""; }
    js += "],\"instances\":[";
    for (size_t i = 0; i < spots.size(); ++i) {
        const Spot& sp = spots[i];
        char buf[160];
        std::snprintf(buf, sizeof(buf), "%s[%d,%.2f,%.2f,%.2f,%.3f,%.2f]",
                      i ? "," : "", sp.mi, sp.x, sp.y, sp.z, sp.yaw, sp.sc);
        js += buf;
    }
    js += "]}";
    std::ofstream out(root + "/assets/map/details.json");
    out << js << "\n";
    std::printf("[ksm_objects] placed %zu roof objects: water_tank=%d solar_heater=%d billboard=%d -> assets/map/details.json\n",
                spots.size(), counts[0], counts[1], counts[2]);
    return 0;
}
