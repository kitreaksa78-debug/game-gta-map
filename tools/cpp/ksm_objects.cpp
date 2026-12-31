// ksm_objects.cpp — C++ object builder + detail compiler for Kampong Som Explorer.
//
// C++17, no external libraries. Builds high-detail GLB models in C++ (own glTF 2.0 binary
// writer) and places them on the real OSM map (kampong_som.bin KSMAP001 + road_samples.txt):
//   roof objects : roof_water_tank, roof_solar_heater, roof_billboard, roof_ac_unit
//   shop fronts  : shop_awning, shop_sign   (on street-facing walls of shophouses)
//   pickups      : weapon_pistol, weapon_rifle, item_ammo_box, item_supply_crate
//   -> assets/map/details.json  (same schema as props.json, loaded by world_builder.gd)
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
#include <sstream>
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

void quad(Model& mb, const std::string& mat, V3 p0, V3 p1, V3 p2, V3 p3,
          double u0, double v0, double u1, double v1, double u2, double v2, double u3, double v3,
          float tint = 1.0f) {
    Surf& s = mb.surf(mat);
    V3 n = norm(cross(p1 - p0, p3 - p0));
    tri(s, p0, p1, p2, n, n, n, u0, v0, u1, v1, u2, v2, tint, tint, tint);
    tri(s, p0, p2, p3, n, n, n, u0, v0, u2, v2, u3, v3, tint, tint, tint);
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
        double u0 = i / double(segs) * uvs, u1 = (i + 1) / double(segs) * uvs;
        if (r0 > 1e-5) {
            tri(s, p01, p00, p10, n1, n0, n0, u1, 0, u0, 0, u0, h / uvs, tint, tint, tint);
            tri(s, p01, p10, p11, n1, n0, n1, u1, 0, u0, h / uvs, u1, h / uvs, tint, tint, tint);
        } else {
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
        {"metal_green", {0.14f, 0.42f, 0.30f, 0.35f, 0.50f}},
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
        {"wood", {0.48f, 0.32f, 0.19f, 0.0f, 0.85f}},
        {"wood_dark", {0.26f, 0.17f, 0.11f, 0.0f, 0.88f}},
        {"gold_dark", {0.66f, 0.46f, 0.12f, 0.80f, 0.32f}},
    };
    auto it = t.find(n);
    if (it == t.end()) return {0.7f, 0.7f, 0.7f, 0.0f, 0.8f};
    return it->second;
}

// ------------------------------------------------------------------ models: roof objects
void build_water_tank(Model& mb) {
    const char* md = "metal_dark";
    for (double lx : {-0.66, 0.66})
        for (double lz : {-0.66, 0.66})
            cyl(mb, md, {lx, 0, lz}, {0, 1, 0}, 0.05, 0.05, 1.02, 8, false, false);
    box(mb, md, 0, 0.5, 0.66, 1.32, 0.05, 0.05);
    box(mb, md, 0, 0.5, -0.66, 1.32, 0.05, 0.05);
    box(mb, md, 0.66, 0.5, 0, 0.05, 0.05, 1.32);
    box(mb, md, -0.66, 0.5, 0, 0.05, 0.05, 1.32);
    box(mb, md, 0, 1.02, 0, 1.55, 0.06, 1.55);
    cyl(mb, "metal_light", {0, 1.06, 0}, {0, 1, 0}, 0.93, 0.93, 1.50, 28, false, false);
    cyl(mb, "metal_light", {0, 2.56, 0}, {0, 1, 0}, 0.93, 0.58, 0.30, 28, false, true);
    cyl(mb, "metal_grey", {0, 1.30, 0}, {0, 1, 0}, 0.955, 0.955, 0.06, 28, false, false);
    cyl(mb, "metal_grey", {0, 2.15, 0}, {0, 1, 0}, 0.955, 0.955, 0.04, 28, false, false);
    cyl(mb, "silver", {0, 2.86, 0}, {0, 1, 0}, 0.20, 0.20, 0.10, 14, true, true);
    cyl(mb, md, {1.05, 0, 0}, {0, 1, 0}, 0.045, 0.045, 1.45, 8, false, false);
    box(mb, md, 0.74, 1.42, 0, 0.68, 0.045, 0.045);
    for (double lz : {-0.22, 0.22}) box(mb, md, -1.02, 1.95, lz, 0.045, 1.85, 0.045);
    for (int k = 0; k < 6; ++k) box(mb, md, -1.02, 1.10 + k * 0.30, 0, 0.04, 0.04, 0.44);
}

void build_solar_heater(Model& mb) {
    box(mb, "metal_light", 0, 0.16, 0.52, 2.30, 0.06, 0.06);
    box(mb, "metal_light", 0, 0.10, -0.62, 2.30, 0.06, 0.06);
    for (double lx : {-1.0, 1.0}) {
        box(mb, "metal_light", lx, 0.24, 0.52, 0.06, 0.48, 0.06);
        box(mb, "metal_light", lx, 0.10, -0.62, 0.06, 0.20, 0.06);
        box(mb, "metal_light", lx, 0.30, -0.05, 0.05, 0.05, 0.80);
    }
    cyl(mb, "metal_light", {-0.85, 0.74, 0.50}, {1, 0, 0}, 0.22, 0.22, 1.70, 20, true, true);
    V3 dir = norm({0, -0.55, -1.05});
    for (int k = 0; k < 10; ++k) {
        double x = -0.72 + k * 0.16;
        cyl(mb, "glass_dark", {x, 0.68, 0.38}, dir, 0.04, 0.04, 1.20, 10, false, true);
    }
    cyl(mb, "metal_grey", {-0.82, 0.11, -0.55}, {1, 0, 0}, 0.05, 0.05, 1.64, 10, true, true);
}

void build_billboard(Model& mb) {
    for (double lx : {-2.5, 2.5})
        for (double lz : {-0.40, 0.40})
            cyl(mb, "metal_dark", {lx, 0, lz}, {0, 1, 0}, 0.09, 0.11, 3.40, 12, false, false);
    for (double lx : {-2.5, 2.5}) box(mb, "metal_dark", lx, 1.20, 0, 0.07, 0.07, 0.80);
    for (double ly : {1.30, 2.20, 3.10}) box(mb, "metal_dark", 0, ly, 0, 5.40, 0.09, 0.09);
    box(mb, "white_wall", 0, 2.20, 0.0, 5.40, 2.00, 0.14);
    box(mb, "red_wall", 0, 3.05, -0.085, 5.40, 0.34, 0.03);
    box(mb, "blue_wall", 0, 1.42, -0.085, 5.40, 0.26, 0.03);
    box(mb, "yellow_wall", 0.55, 2.30, -0.085, 2.60, 0.50, 0.03);
    box(mb, "metal_grey", 0, 1.18, -0.42, 5.60, 0.06, 0.85);
    for (int k = 0; k <= 6; ++k) {
        double x = -2.80 + k * (5.60 / 6.0);
        box(mb, "metal_dark", x, 1.60, -0.82, 0.05, 0.85, 0.05);
    }
    box(mb, "metal_dark", 0, 2.02, -0.82, 5.60, 0.05, 0.05);
    for (double lx : {-1.8, 0.0, 1.8}) {
        box(mb, "metal_dark", lx, 3.45, -0.30, 0.06, 0.06, 0.70);
        box(mb, "metal_dark", lx, 3.42, -0.65, 0.28, 0.12, 0.22);
        box(mb, "emissive_warm", lx, 3.34, -0.65, 0.22, 0.05, 0.16);
    }
}

// Outdoor AC condenser (front faces -Z), origin at base centre.
void build_ac_unit(Model& mb) {
    box(mb, "metal_light", 0, 0.46, 0, 0.98, 0.80, 0.44);
    box(mb, "metal_grey", 0, 0.87, 0, 1.02, 0.04, 0.48);
    box(mb, "metal_dark", -0.36, 0.03, 0, 0.12, 0.06, 0.50);
    box(mb, "metal_dark", 0.36, 0.03, 0, 0.12, 0.06, 0.50);
    // fan grille on the front
    cyl(mb, "metal_dark", {0, 0.46, -0.222}, {0, 0, -1}, 0.34, 0.34, 0.012, 26, true, true);
    box(mb, "metal_grey", 0, 0.46, -0.240, 0.62, 0.045, 0.012);
    box(mb, "metal_grey", 0, 0.46, -0.240, 0.045, 0.62, 0.012);
    cyl(mb, "metal_grey", {0, 0.46, -0.235}, {0, 0, -1}, 0.07, 0.07, 0.03, 14, true, true);
    // side louvres
    for (int k = 0; k < 5; ++k) {
        double y = 0.16 + k * 0.13;
        box(mb, "metal_grey", 0.495, y, 0, 0.02, 0.025, 0.34);
        box(mb, "metal_grey", -0.495, y, 0, 0.02, 0.025, 0.34);
    }
    // refrigerant pipes and valve cover
    cyl(mb, "metal_dark", {0.36, 0, 0.24}, {0, 1, 0}, 0.03, 0.03, 0.55, 8, true, false);
    cyl(mb, "metal_dark", {0.28, 0, 0.24}, {0, 1, 0}, 0.022, 0.022, 0.42, 8, true, false);
    box(mb, "metal_grey", 0.42, 0.18, 0.24, 0.16, 0.16, 0.10);
    // brand strip
    box(mb, "metal_dark", 0, 0.74, -0.224, 0.50, 0.05, 0.010);
}

// ------------------------------------------------------------------ models: shop fronts
// Wall-mounted striped awning. Origin at the wall attach line (y=0, z=0), projects to -Z.
void build_shop_awning(Model& mb) {
    const double hw = 1.62;
    struct Row { double y, z; };
    Row rows[4] = {{0.0, 0.0}, {-0.33, -0.70}, {-0.56, -1.35}, {-0.80, -1.35}};
    for (int r = 0; r < 3; ++r) {
        V3 p0 = {-hw, rows[r].y, rows[r].z}, p1 = {hw, rows[r].y, rows[r].z};
        V3 p2 = {hw, rows[r + 1].y, rows[r + 1].z}, p3 = {-hw, rows[r + 1].y, rows[r + 1].z};
        double v0 = r * 0.45, v1 = (r + 1) * 0.45;
        quad(mb, "awning_stripes", p0, p1, p2, p3, 0, v0, 3.0, v0, 3.0, v1, 0, v1);
    }
    box(mb, "metal_dark", 0, 0.02, 0.02, 3.36, 0.08, 0.06);
    cyl(mb, "metal_dark", {-hw - 0.02, -0.57, -1.35}, {1, 0, 0}, 0.03, 0.03, 2 * hw + 0.04, 10, true, true);
    for (double x : {-1.55, 1.55}) {
        cyl(mb, "metal_dark", {x, 0.0, -0.02}, norm(V3{0, -0.56, -1.33}), 0.028, 0.028, 1.443, 8, true, false);
        cyl(mb, "metal_dark", {x, 0.0, -0.02}, {0, 0, -1}, 0.024, 0.024, 1.35, 8, true, true);
    }
    // scalloped side drops
    for (double x : {-hw, hw}) {
        quad(mb, "awning_stripes", {x, 0.0, 0.0}, {x, 0.0, -1.35}, {x, -0.56, -1.35}, {x, -0.30, -0.70},
             0, 0, 1.0, 0, 1.0, 0.5, 0, 0.25);
    }
}

// Wall-mounted shop signboard. Origin at the wall centre (y=0), projects to -Z.
void build_shop_sign(Model& mb) {
    box(mb, "metal_dark", 0, 0, -0.075, 3.30, 0.86, 0.10);
    box(mb, "white_wall", 0, 0, -0.135, 3.12, 0.70, 0.03);
    box(mb, "red_wall", 0, 0.30, -0.155, 3.04, 0.10, 0.02);
    box(mb, "yellow_wall", -1.36, 0.0, -0.155, 0.16, 0.70, 0.02);
    const double lx[7] = {-1.02, -0.76, -0.42, -0.14, 0.18, 0.5, 0.86};
    const double lw[7] = {0.22, 0.20, 0.32, 0.24, 0.28, 0.26, 0.34};
    for (int k = 0; k < 7; ++k) box(mb, "metal_dark", lx[k], -0.03, -0.155, lw[k], 0.26, 0.02);
    box(mb, "gold_dark", 1.30, -0.03, -0.155, 0.24, 0.24, 0.02);
    box(mb, "metal_dark", -1.05, 0.50, -0.05, 0.06, 0.14, 0.16);
    box(mb, "metal_dark", 1.05, 0.50, -0.05, 0.06, 0.14, 0.16);
    box(mb, "metal_grey", 0, -0.46, -0.11, 3.28, 0.05, 0.16);
}

// ------------------------------------------------------------------ models: weapons / items
void build_pistol(Model& mb) {
    box(mb, "metal_dark", 0, 0.118, -0.06, 0.032, 0.040, 0.205);
    for (int k = 0; k < 4; ++k) box(mb, "metal_grey", 0, 0.118, 0.022 + k * 0.012, 0.034, 0.036, 0.005);
    box(mb, "metal_grey", 0, 0.089, -0.05, 0.030, 0.024, 0.175);
    cyl(mb, "metal_dark", {0, 0.118, -0.16}, {0, 0, -1}, 0.011, 0.011, 0.016, 10, true, true);
    box(mb, "wood_dark", 0, 0.028, 0.030, 0.034, 0.118, 0.058);
    box(mb, "wood", 0, 0.026, 0.060, 0.036, 0.100, 0.012);
    box(mb, "metal_dark", 0, 0.050, -0.030, 0.026, 0.006, 0.070);
    box(mb, "metal_dark", 0, 0.066, -0.064, 0.026, 0.038, 0.006);
    box(mb, "metal_light", 0, 0.066, -0.028, 0.012, 0.028, 0.008);
    box(mb, "metal_dark", 0, 0.143, 0.030, 0.018, 0.012, 0.018);
    box(mb, "metal_dark", 0, 0.143, -0.150, 0.008, 0.012, 0.014);
    box(mb, "metal_light", 0.0165, 0.124, -0.045, 0.002, 0.016, 0.040);
    box(mb, "metal_dark", 0, -0.002, 0.030, 0.038, 0.010, 0.062);
    box(mb, "metal_light", 0, 0.010, 0.064, 0.010, 0.018, 0.006);
}

void build_rifle(Model& mb) {
    box(mb, "metal_dark", 0, 0.105, -0.05, 0.050, 0.090, 0.340);
    box(mb, "metal_grey", 0, 0.152, -0.10, 0.030, 0.018, 0.300);
    cyl(mb, "metal_dark", {0, 0.108, -0.22}, {0, 0, -1}, 0.014, 0.014, 0.40, 12, true, true);
    cyl(mb, "metal_grey", {0, 0.108, -0.60}, {0, 0, -1}, 0.021, 0.021, 0.085, 12, true, true);
    box(mb, "metal_dark", 0, 0.106, -0.37, 0.048, 0.058, 0.280);
    for (int k = 0; k < 4; ++k) {
        box(mb, "metal_grey", 0.0245, 0.106, -0.29 - k * 0.055, 0.004, 0.030, 0.034);
        box(mb, "metal_grey", -0.0245, 0.106, -0.29 - k * 0.055, 0.004, 0.030, 0.034);
    }
    box(mb, "metal_dark", 0, 0.098, 0.20, 0.042, 0.105, 0.230);
    box(mb, "metal_grey", 0, 0.092, 0.325, 0.046, 0.128, 0.022);
    box(mb, "metal_grey", 0, 0.160, 0.18, 0.036, 0.022, 0.16);
    box(mb, "wood_dark", 0, 0.022, 0.055, 0.036, 0.118, 0.055);
    box(mb, "metal_dark", 0, 0.052, -0.010, 0.026, 0.006, 0.062);
    box(mb, "metal_light", 0, 0.072, -0.012, 0.012, 0.030, 0.008);
    box(mb, "metal_grey", 0, 0.010, -0.115, 0.030, 0.130, 0.060);
    box(mb, "metal_grey", 0, -0.090, -0.140, 0.030, 0.090, 0.056);
    box(mb, "metal_dark", 0, 0.172, -0.155, 0.012, 0.050, 0.020);
    box(mb, "metal_dark", 0, 0.172, 0.055, 0.022, 0.044, 0.026);
    box(mb, "metal_dark", 0.0, 0.060, -0.46, 0.010, 0.022, 0.022);
    box(mb, "metal_light", 0.0255, 0.112, -0.07, 0.003, 0.022, 0.055);
}

void build_ammo_box(Model& mb) {
    box(mb, "metal_green", 0, 0.085, 0, 0.34, 0.17, 0.20);
    box(mb, "metal_green", 0, 0.180, 0, 0.36, 0.03, 0.22);
    box(mb, "metal_dark", 0, 0.162, 0, 0.362, 0.012, 0.222);
    box(mb, "metal_light", 0, 0.120, -0.104, 0.08, 0.075, 0.014);
    box(mb, "metal_dark", 0, 0.092, -0.110, 0.05, 0.022, 0.016);
    box(mb, "metal_dark", 0, 0.168, 0.112, 0.28, 0.016, 0.012);
    box(mb, "metal_dark", -0.09, 0.205, 0, 0.012, 0.022, 0.02);
    box(mb, "metal_dark", 0.09, 0.205, 0, 0.012, 0.022, 0.02);
    cyl(mb, "metal_dark", {-0.10, 0.214, 0}, {1, 0, 0}, 0.011, 0.011, 0.20, 8, true, true);
    box(mb, "yellow_wall", 0.0, 0.085, -0.102, 0.16, 0.045, 0.006);
    for (double z : {-0.05, 0.05}) {
        box(mb, "metal_dark", 0.172, 0.085, z, 0.006, 0.10, 0.012);
        box(mb, "metal_dark", -0.172, 0.085, z, 0.006, 0.10, 0.012);
    }
}

void build_supply_crate(Model& mb) {
    box(mb, "wood", 0, 0.35, 0, 0.86, 0.70, 0.70);
    for (int k = 0; k < 5; ++k) {
        double y = 0.08 + k * 0.14;
        box(mb, "wood_dark", 0, y, 0.352, 0.86, 0.012, 0.006);
        box(mb, "wood_dark", 0, y, -0.352, 0.86, 0.012, 0.006);
        box(mb, "wood_dark", 0.432, y, 0, 0.006, 0.012, 0.70);
        box(mb, "wood_dark", -0.432, y, 0, 0.006, 0.012, 0.70);
    }
    for (double sx : {-0.40, 0.40})
        for (double sz : {-0.32, 0.32}) {
            box(mb, "metal_dark", sx, 0.67, sz, 0.09, 0.09, 0.09);
            box(mb, "metal_dark", sx, 0.045, sz, 0.09, 0.09, 0.09);
        }
    for (int k = 0; k < 3; ++k) box(mb, "wood", 0, 0.708, -0.23 + k * 0.23, 0.90, 0.03, 0.20);
    box(mb, "white_wall", 0.15, 0.42, 0.352, 0.26, 0.12, 0.006);
    box(mb, "red_wall", -0.2, 0.42, 0.352, 0.22, 0.06, 0.006);
    cyl(mb, "wood_dark", {-0.11, 0.40, -0.37}, {1, 0, 0}, 0.018, 0.018, 0.22, 8, true, true);
    cyl(mb, "wood_dark", {-0.11, 0.40, 0.37}, {1, 0, 0}, 0.018, 0.018, 0.22, 8, true, true);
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

struct RoadSample {
    float x = 0, z = 0, y = 0, tx = 0, tz = 0, off = 0;
    int freeL = 0, freeR = 0;
};

struct Hotspot { double x = 0, z = 0, r = 0, w = 0; };

}  // namespace

int main(int argc, char** argv) {
    std::string root = ".";
    int max_instances = 1400;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--root" && i + 1 < argc) root = argv[++i];
        else if (a == "--max" && i + 1 < argc) max_instances = std::stoi(argv[++i]);
    }

    // ---- 1. build GLB objects in C++
    const char* kModels[10] = {
        "roof_water_tank", "roof_solar_heater", "roof_billboard", "roof_ac_unit",
        "shop_awning", "shop_sign",
        "weapon_pistol", "weapon_rifle", "item_ammo_box", "item_supply_crate",
    };
    void (*builders[10])(Model&) = {
        build_water_tank, build_solar_heater, build_billboard, build_ac_unit,
        build_shop_awning, build_shop_sign,
        build_pistol, build_rifle, build_ammo_box, build_supply_crate,
    };
    size_t tot_tris = 0;
    for (int k = 0; k < 10; ++k) {
        Model m;
        builders[k](m);
        write_glb(std::string(root) + "/assets/models/props/" + kModels[k] + ".glb", m, kModels[k]);
        tot_tris += model_tris(m);
        std::printf("[ksm_objects] %-20s.glb  %5zu tris\n", kModels[k], model_tris(m));
    }
    std::printf("[ksm_objects] 10 GLB objects, %zu triangles total\n", tot_tris);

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

    // building grid for "inside building?" tests
    std::map<std::pair<int, int>, std::vector<int>> bgrid;
    for (int i = 0; i < int(blds.size()); ++i) {
        const Building& b = blds[i];
        int gx0 = int(std::floor(b.minx / 48.0)), gx1 = int(std::floor(b.maxx / 48.0));
        int gz0 = int(std::floor(b.minz / 48.0)), gz1 = int(std::floor(b.maxz / 48.0));
        for (int gx = gx0; gx <= gx1; ++gx)
            for (int gz = gz0; gz <= gz1; ++gz) bgrid[{gx, gz}].push_back(i);
    }
    auto inside_building = [&](double x, double z) -> bool {
        auto it = bgrid.find({int(std::floor(x / 48.0)), int(std::floor(z / 48.0))});
        if (it == bgrid.end()) return false;
        for (int k : it->second) {
            const Building& b = blds[k];
            if (x < b.minx || x > b.maxx || z < b.minz || z > b.maxz) continue;
            if (point_in_poly(b.px, b.pz, x, z)) return true;
        }
        return false;
    };

    // road samples (kerb + near-road queries)
    std::vector<RoadSample> rs;
    {
        std::ifstream in(root + "/tools/build/road_samples.txt");
        std::string line;
        while (std::getline(in, line)) {
            if (line.empty() || line[0] == '#') continue;
            std::istringstream ls(line);
            RoadSample s;
            if (ls >> s.x >> s.z >> s.y >> s.tx >> s.tz >> s.freeL >> s.freeR) {
                // note: header order is x z y tx tz cls off freeL freeR
            }
        }
    }
    rs.clear();
    {
        std::ifstream in(root + "/tools/build/road_samples.txt");
        std::string line;
        while (std::getline(in, line)) {
            if (line.empty() || line[0] == '#') continue;
            std::istringstream ls(line);
            double x, z, y, tx, tz, off;
            int cls, fl, fr;
            if (ls >> x >> z >> y >> tx >> tz >> cls >> off >> fl >> fr) {
                RoadSample s;
                s.x = float(x); s.z = float(z); s.y = float(y); s.tx = float(tx); s.tz = float(tz);
                s.off = float(off); s.freeL = fl; s.freeR = fr;
                rs.push_back(s);
            }
        }
    }
    std::printf("[ksm_objects] road samples: %zu\n", rs.size());
    std::map<std::pair<int, int>, std::vector<int>> rgrid;
    for (int i = 0; i < int(rs.size()); ++i)
        rgrid[{int(std::floor(rs[i].x / 40.0)), int(std::floor(rs[i].z / 40.0))}].push_back(i);
    auto nearest_sample = [&](double x, double z) -> int {
        int gx = int(std::floor(x / 40.0)), gz = int(std::floor(z / 40.0));
        int best = -1; double bd = 1e30;
        for (int ix = gx - 2; ix <= gx + 2; ++ix)
            for (int iz = gz - 2; iz <= gz + 2; ++iz) {
                auto it = rgrid.find({ix, iz});
                if (it == rgrid.end()) continue;
                for (int k : it->second) {
                    double dx = rs[k].x - x, dz = rs[k].z - z, d = dx * dx + dz * dz;
                    if (d < bd) { bd = d; best = k; }
                }
            }
        return best;
    };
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

    // ---- 3. place objects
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
    auto add_spot = [&](int mi, double x, double y, double z, double yaw, double sc) {
        int idx = int(spots.size());
        spots.push_back({mi, x, y, z, yaw, sc});
        grid[{int(std::floor(x / 12.0)), int(std::floor(z / 12.0))}].push_back(idx);
    };

    int counts[10] = {0};

    // 3a. roof objects on flat roofs of the real buildings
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

        double g = std::max(0.62, height_at(b.cx, b.cz));
        double top = g + h + 0.05;

        double rr = rnd();
        int kind = -1;
        if (h >= 16.0) {
            if (b.area >= 90.0 && maxw >= 8.5 && rr < 0.32) kind = 2;
            else if (rr < 0.68) kind = 0;
            else if (rr < 0.74) kind = 1;
        } else if (h <= 14.0 && b.style == 0) {
            if (rr < 0.42) kind = 0;
            else if (rr < 0.80) kind = 1;
        } else {
            if (rr < 0.50) kind = 0;
            else if (rr < 0.62) kind = 1;
        }
        if (kind >= 0) {
            double need = (kind == 0) ? 2.8 : (kind == 1 ? 2.8 : 9.5);
            if (maxw < need || minw < 2.2) {
                if (kind == 2) { kind = 0; need = 2.8; }
                else kind = -1;
            }
            if (kind >= 0) {
                double lim_x = std::max(0.0, wx * 0.5 - need * 0.5);
                double lim_z = std::max(0.0, wz * 0.5 - need * 0.5);
                bool found = false;
                double px = 0, pz = 0;
                for (int t = 0; t < 8; ++t) {
                    double ox = (rnd() * 2.0 - 1.0) * lim_x;
                    double oz = (rnd() * 2.0 - 1.0) * lim_z;
                    double tx = b.cx + ox, tz = b.cz + oz;
                    if (!point_in_poly(b.px, b.pz, tx, tz)) continue;
                    if (too_close(tx, tz, 3.2)) continue;
                    px = tx; pz = tz; found = true;
                    break;
                }
                if (found) {
                    double yaw = (kind == 2) ? ((wx >= wz ? 0.0 : PI * 0.5) + (rnd() - 0.5) * 0.16) : rnd() * 2.0 * PI;
                    double sc = (kind == 2) ? 1.0 : (0.92 + rnd() * 0.22);
                    add_spot(kind, px, top, pz, yaw, sc);
                    counts[kind]++;
                }
            }
        }
        // AC condenser units on the same roof
        if (rnd() < 0.42 && counts[3] < 240 && int(spots.size()) < max_instances) {
            double lim_x = std::max(0.0, wx * 0.5 - 0.8);
            double lim_z = std::max(0.0, wz * 0.5 - 0.8);
            for (int t = 0; t < 6; ++t) {
                double ox = (rnd() * 2.0 - 1.0) * lim_x;
                double oz = (rnd() * 2.0 - 1.0) * lim_z;
                double tx = b.cx + ox, tz = b.cz + oz;
                if (!point_in_poly(b.px, b.pz, tx, tz)) continue;
                if (too_close(tx, tz, 1.7)) continue;
                add_spot(3, tx, top, tz, rnd() * 2.0 * PI, 0.9 + rnd() * 0.25);
                counts[3]++;
                break;
            }
        }
    }

    // 3b. shop awnings + signboards on street-facing walls of shophouses / shops (style 1,2)
    for (size_t bi = 0; bi < blds.size(); ++bi) {
        const Building& b = blds[bi];
        if (!(b.style == 1 || b.style == 2)) continue;
        if (b.height < 4.4 || b.area < 26.0 || b.area > 900.0) continue;
        if (b.px.size() < 3) continue;
        if (counts[4] >= 240 && counts[5] >= 240) break;
        int si = nearest_sample(b.cx, b.cz);
        if (si < 0) continue;
        double sx = rs[si].x, sz = rs[si].z;
        uint64_t s = mix64(uint64_t(bi) * 0x9E3779B97F4A7C15ull + 991ull);
        auto rnd = [&]() {
            s = mix64(s);
            return double(s >> 11) / 9007199254740992.0;
        };
        if (rnd() > 0.62) continue;
        size_t n = b.px.size();
        double bestd = 1e30, bnx = 0, bnz = 0, bmx = 0, bmz = 0, blen = 0;
        for (size_t i = 0; i < n; ++i) {
            double ax = b.px[i], az = b.pz[i], bx = b.px[(i + 1) % n], bz = b.pz[(i + 1) % n];
            double ex = bx - ax, ez = bz - az, l = std::hypot(ex, ez);
            if (l < 4.4) continue;
            double mx = (ax + bx) * 0.5, mz = (az + bz) * 0.5;
            double nx = ez / l, nz = -ex / l;
            if ((mx - b.cx) * nx + (mz - b.cz) * nz < 0) { nx = -nx; nz = -nz; }
            double dx = sx - mx, dz = sz - mz, d = std::hypot(dx, dz);
            if (d < 1e-6 || (dx * nx + dz * nz) / d < 0.25) continue;
            if (d < bestd) { bestd = d; bnx = nx; bnz = nz; bmx = mx; bmz = mz; blen = l; }
        }
        if (bestd > 1e29) continue;
        double g = std::max(0.62, height_at(b.cx, b.cz));
        double yaw = std::atan2(-bnx, -bnz);
        double ox = bmx + bnx * 0.04, oz = bmz + bnz * 0.04;
        if (counts[5] < 240 && rnd() < 0.78) {
            add_spot(5, ox, g + 3.50, oz, yaw, 1.0);
            counts[5]++;
        }
        if (counts[4] < 240 && rnd() < 0.72) {
            add_spot(4, ox, g + 2.95, oz, yaw, 1.0);
            counts[4]++;
        }
    }

    // 3c. pickups (weapon + supply crate, ammo boxes) on the kerb side near busy places
    auto kerb_pos = [&](const RoadSample& s, bool side_left, double extra, double& out_x, double& out_z) {
        double side = side_left ? 1.0 : -1.0;
        double nx = -double(s.tz) * side, nz = double(s.tx) * side;
        out_x = s.x + nx * (double(s.off) + extra);
        out_z = s.z + nz * (double(s.off) + extra);
    };
    if (!hots.empty() && !rs.empty()) {
        uint64_t s = mix64(1234567ull);
        auto rnd = [&]() {
            s = mix64(s);
            return double(s >> 11) / 9007199254740992.0;
        };
        auto pick_hotspot_sample = [&]() -> int {
            for (int attempt = 0; attempt < 400; ++attempt) {
                const Hotspot& h = hots[size_t(rnd() * hots.size()) % hots.size()];
                const RoadSample& rs0 = rs[size_t(rnd() * rs.size()) % rs.size()];
                double dx = rs0.x - h.x, dz = rs0.z - h.z;
                if (dx * dx + dz * dz > h.r * h.r) continue;
                return int(&rs0 - rs.data());
            }
            return -1;
        };
        auto try_kerb_spot = [&](int si, double extra, double& x, double& z) -> bool {
            if (si < 0) return false;
            const RoadSample& sm = rs[si];
            bool side_left = true;
            if (sm.freeL && sm.freeR) side_left = (rnd() < 0.5);
            else if (!sm.freeL && !sm.freeR) return false;
            else side_left = sm.freeL != 0;
            kerb_pos(sm, side_left, extra, x, z);
            if (height_at(x, z) < 0.75) return false;
            if (inside_building(x, z)) return false;
            if (too_close(x, z, 2.2)) return false;
            return true;
        };
        // 12 supply sites: crate + weapon on top + ammo box on the ground
        int sites = 0;
        for (int attempt = 0; attempt < 600 && sites < 12 && int(spots.size()) < max_instances; ++attempt) {
            int si = pick_hotspot_sample();
            double x = 0, z = 0;
            if (!try_kerb_spot(si, 1.1, x, z)) continue;
            double y = std::max(0.62, height_at(x, z));
            double yaw = rnd() * 2.0 * PI;
            add_spot(9, x, y, z, yaw, 1.0);
            counts[9]++;
            int wkind = (rnd() < 0.45) ? 7 : 6;      // rifle or pistol on the crate
            add_spot(wkind, x, y + 0.73, z, rnd() * 2.0 * PI, 1.0);
            counts[wkind]++;
            double ax = x + (rnd() - 0.5) * 1.3, az = z + (rnd() - 0.5) * 1.3;
            if (!inside_building(ax, az) && height_at(ax, az) >= 0.75) {
                add_spot(8, ax, std::max(0.62, height_at(ax, az)), az, rnd() * 2.0 * PI, 1.0);
                counts[8]++;
            }
            sites++;
        }
        // 10 loose ammo boxes
        for (int attempt = 0; attempt < 400 && counts[8] < 22 && int(spots.size()) < max_instances; ++attempt) {
            int si = pick_hotspot_sample();
            double x = 0, z = 0;
            if (!try_kerb_spot(si, 1.2, x, z)) continue;
            add_spot(8, x, std::max(0.62, height_at(x, z)), z, rnd() * 2.0 * PI, 1.0);
            counts[8]++;
        }
    }

    // ---- 4. write details.json (props.json schema)
    std::string js = "{\"models\":[";
    for (int k = 0; k < 10; ++k) { if (k) js += ","; js += std::string("\"") + kModels[k] + "\""; }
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
    std::printf("[ksm_objects] placed %zu detail objects -> assets/map/details.json\n", spots.size());
    std::printf("  roof: water_tank=%d solar=%d billboard=%d ac=%d\n", counts[0], counts[1], counts[2], counts[3]);
    std::printf("  shop: awning=%d sign=%d\n", counts[4], counts[5]);
    std::printf("  items: pistol=%d rifle=%d ammo_box=%d crate=%d\n", counts[6], counts[7], counts[8], counts[9]);
    return 0;
}
