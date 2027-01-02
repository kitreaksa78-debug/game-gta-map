// ksm_city.cpp — C++ city-building generator for Kampong Som Explorer.
//
// C++17, no external libraries. Generates every OSM building (houses, shophouses,
// hotels, glass towers, factories ...) as GLB city chunks in C++:
//   bevel corners, stepped podium + tower, round glass towers, facade walls,
//   windows / sills / AC units, balconies, flat or sloped roofs, parapets and
//   rooftop blocks, using the real OSM footprints and the DEM (kampong_som.bin).
//
//   -> assets/models/buildings/bld_<cx>_<cz>.glb   (2000 m chunks)
//
// Build:  g++ -O2 -std=c++17 tools/cpp/ksm_city.cpp -o tools/cpp/ksm_city
// Run:    tools/cpp/ksm_city        (from the project root)
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <functional>
#include <map>
#include <string>
#include <utility>
#include <vector>

namespace {

const double PI = 3.14159265358979323846;
const double CITY_CELL = 2000.0;

// ------------------------------------------------------------------ math
struct V3 { double x = 0, y = 0, z = 0; };
V3 operator+(V3 a, V3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
V3 operator-(V3 a, V3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
V3 operator*(V3 a, double s) { return {a.x * s, a.y * s, a.z * s}; }
V3 cross(V3 a, V3 b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
double len(V3 a) { return std::sqrt(a.x * a.x + a.y * a.y + a.z * a.z); }
V3 norm(V3 a) { double l = len(a); return l > 1e-12 ? a * (1.0 / l) : V3{0, 1, 0}; }

struct P2 { double x = 0, y = 0; };
double dist2(P2 a, P2 b) { return std::hypot(b.x - a.x, b.y - a.y); }

// deterministic per-building random (0..1)
uint64_t hash_str(const std::string& s) {
    uint64_t h = 1469598103934665603ull;
    for (unsigned char c : s) { h ^= c; h *= 1099511628211ull; }
    return h;
}
uint64_t mix64(uint64_t x) {
    x += 0x9E3779B97F4A7C15ull;
    x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ull;
    x = (x ^ (x >> 27)) * 0x94D049BB133111EBull;
    return x ^ (x >> 31);
}
double h01(const std::string& key, int salt) {
    return double(mix64(hash_str(key) ^ (uint64_t(salt) * 0x9E3779B97F4A7C15ull)) >> 11) / 9007199254740992.0;
}

// ------------------------------------------------------------------ geometry container
struct Surf {
    std::vector<float> pos, nrm, uv, col;
    std::vector<uint32_t> idx;
};
using Model = std::map<std::string, Surf>;

void tri(Surf& s, V3 a, V3 b, V3 c, V3 n, double ua, double va, double ub, double vb, double uc, double vc,
         double r, double g, double bl) {
    uint32_t i = static_cast<uint32_t>(s.pos.size() / 3);
    auto push = [&](V3 p, double u, double v) {
        s.pos.insert(s.pos.end(), {float(p.x), float(p.y), float(p.z)});
        s.nrm.insert(s.nrm.end(), {float(n.x), float(n.y), float(n.z)});
        s.uv.insert(s.uv.end(), {float(u), float(v)});
        s.col.insert(s.col.end(), {float(r), float(g), float(bl), 1.0f});
    };
    push(a, ua, va); push(b, ub, vb); push(c, uc, vc);
    s.idx.insert(s.idx.end(), {i, i + 1, i + 2});
}

// quad with explicit normal and per-corner uv + rgb tint
void quad(Surf& s, V3 p0, V3 p1, V3 p2, V3 p3, V3 n,
          double u0, double v0, double u1, double v1, double u2, double v2, double u3, double v3,
          double r, double g, double bl) {
    tri(s, p0, p1, p2, n, u0, v0, u1, v1, u2, v2, r, g, bl);
    tri(s, p0, p2, p3, n, u0, v0, u2, v2, u3, v3, r, g, bl);
}

// ------------------------------------------------------------------ polygon helpers
double poly_area2(const std::vector<P2>& p) {
    double a = 0;
    for (size_t i = 0; i < p.size(); ++i) {
        const P2& q = p[(i + 1) % p.size()];
        a += p[i].x * q.y - q.x * p[i].y;
    }
    return a;
}

std::vector<std::array<int, 3>> earclip(const std::vector<P2>& pts) {
    std::vector<std::array<int, 3>> out;
    int n = int(pts.size());
    if (n < 3) return out;
    std::vector<int> idx(n);
    for (int i = 0; i < n; ++i) idx[i] = i;
    if (poly_area2(pts) < 0) std::reverse(idx.begin(), idx.end());
    int guard = 0;
    while (idx.size() > 3 && guard < n * n * 2) {
        ++guard;
        bool found = false;
        int m = int(idx.size());
        for (int k = 0; k < m; ++k) {
            int i0 = idx[(k + m - 1) % m], i1 = idx[k], i2 = idx[(k + 1) % m];
            const P2& a = pts[i0]; const P2& b = pts[i1]; const P2& c = pts[i2];
            double cr = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
            if (cr <= 1e-8) continue;
            bool ok = true;
            for (int j : idx) {
                if (j == i0 || j == i1 || j == i2) continue;
                const P2& p = pts[j];
                double d1 = (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x);
                double d2 = (c.x - b.x) * (p.y - b.y) - (c.y - b.y) * (p.x - b.x);
                double d3 = (a.x - c.x) * (p.y - c.y) - (a.y - c.y) * (p.x - c.x);
                if (d1 >= -1e-9 && d2 >= -1e-9 && d3 >= -1e-9) { ok = false; break; }
            }
            if (ok) {
                out.push_back({i0, i1, i2});
                idx.erase(idx.begin() + k);
                found = true;
                break;
            }
        }
        if (!found) break;
    }
    if (idx.size() == 3) {
        out.push_back({idx[0], idx[1], idx[2]});
    } else if (idx.size() > 3) {
        for (size_t k = 1; k + 1 < idx.size(); ++k) out.push_back({idx[0], idx[k], idx[k + 1]});
    }
    return out;
}

P2 ring_centroid(const std::vector<P2>& p) {
    double a = 0, cx = 0, cz = 0;
    for (size_t i = 0; i < p.size(); ++i) {
        const P2& q = p[(i + 1) % p.size()];
        double f = p[i].x * q.y - q.x * p[i].y;
        a += f; cx += (p[i].x + q.x) * f; cz += (p[i].y + q.y) * f;
    }
    if (std::fabs(a) < 1e-9) {
        cx = cz = 0;
        for (const P2& q : p) { cx += q.x; cz += q.y; }
        return {cx / double(p.size()), cz / double(p.size())};
    }
    return {cx / (3.0 * a), cz / (3.0 * a)};
}

std::vector<P2> chamfer_ring(const std::vector<P2>& pts, double b) {
    int n = int(pts.size());
    if (n < 3 || b <= 0) return pts;
    std::vector<P2> out;
    out.reserve(n * 2);
    for (int i = 0; i < n; ++i) {
        const P2& pp = pts[(i - 1 + n) % n];
        const P2& p = pts[i];
        const P2& pn = pts[(i + 1) % n];
        double l1 = dist2(pp, p), l2 = dist2(p, pn);
        if (l1 < 2.2 * b || l2 < 2.2 * b) { out.push_back(p); continue; }
        double d1x = (p.x - pp.x) / l1, d1z = (p.y - pp.y) / l1;
        double d2x = (pn.x - p.x) / l2, d2z = (pn.y - p.y) / l2;
        out.push_back({p.x - d1x * b, p.y - d1z * b});
        out.push_back({p.x + d2x * b, p.y + d2z * b});
    }
    return out;
}

// convex hull (Andrew monotone chain)
std::vector<P2> convex_hull(std::vector<P2> p) {
    std::sort(p.begin(), p.end(), [](const P2& a, const P2& b) { return a.x < b.x || (a.x == b.x && a.y < b.y); });
    p.erase(std::unique(p.begin(), p.end(), [](const P2& a, const P2& b) {
        return std::fabs(a.x - b.x) < 1e-9 && std::fabs(a.y - b.y) < 1e-9;
    }), p.end());
    if (p.size() < 3) return p;
    std::vector<P2> h;
    for (int pass = 0; pass < 2; ++pass) {
        size_t start = h.size();
        for (size_t i = 0; i < p.size(); ++i) {
            const P2& q = pass == 0 ? p[i] : p[p.size() - 1 - i];
            while (h.size() >= start + 2) {
                const P2& a = h[h.size() - 2];
                const P2& b = h[h.size() - 1];
                double cr = (b.x - a.x) * (q.y - a.y) - (b.y - a.y) * (q.x - a.x);
                if (cr <= 0) h.pop_back(); else break;
            }
            h.push_back(q);
        }
        if (pass == 0 && !h.empty()) h.pop_back();
    }
    if (!h.empty()) h.pop_back();
    return h;
}

// minimum-area rotated rectangle around a ring -> 4 corners (c0..c3)
std::vector<P2> min_rect(const std::vector<P2>& ring) {
    std::vector<P2> h = convex_hull(ring);
    if (h.size() < 3) return {};
    double best_a = 1e300;
    std::vector<P2> best;
    for (size_t i = 0; i < h.size(); ++i) {
        const P2& a = h[i];
        const P2& b = h[(i + 1) % h.size()];
        double ex = b.x - a.x, ey = b.y - a.y;
        double l = std::hypot(ex, ey);
        if (l < 1e-9) continue;
        double ux = ex / l, uy = ey / l, vx = -uy, vy = ux;
        double umin = 1e300, umax = -1e300, vmin = 1e300, vmax = -1e300;
        for (const P2& p : h) {
            double pu = (p.x - a.x) * ux + (p.y - a.y) * uy;
            double pv = (p.x - a.x) * vx + (p.y - a.y) * vy;
            umin = std::min(umin, pu); umax = std::max(umax, pu);
            vmin = std::min(vmin, pv); vmax = std::max(vmax, pv);
        }
        double area = (umax - umin) * (vmax - vmin);
        if (area < best_a) {
            best_a = area;
            auto mk = [&](double u, double v) -> P2 { return {a.x + ux * u + vx * v, a.y + uy * u + vy * v}; };
            best = {mk(umin, vmin), mk(umax, vmin), mk(umax, vmax), mk(umin, vmax)};
        }
    }
    return best;
}

std::vector<P2> round_ring(const std::vector<P2>& ring, int segs = 16) {
    std::vector<P2> cs = min_rect(ring);
    if (cs.size() < 4) return {};
    double l01 = dist2(cs[0], cs[1]), l12 = dist2(cs[1], cs[2]);
    double a, b, ux, uz;
    if (l01 >= l12) {
        a = l01 * 0.5; b = l12 * 0.5;
        ux = (cs[1].x - cs[0].x) / l01; uz = (cs[1].y - cs[0].y) / l01;
    } else {
        a = l12 * 0.5; b = l01 * 0.5;
        ux = (cs[2].x - cs[1].x) / l12; uz = (cs[2].y - cs[1].y) / l12;
    }
    if (b < 4.0 || a > b * 2.2) return {};
    a *= 0.92; b *= 0.92;
    double vx = -uz, vz = ux;
    double mcx = (cs[0].x + cs[2].x) * 0.5, mcz = (cs[0].y + cs[2].y) * 0.5;
    std::vector<P2> out;
    for (int k = 0; k < segs; ++k) {
        double t = 2.0 * PI * k / segs;
        double ca = std::cos(t) * a, sa = std::sin(t) * b;
        out.push_back({mcx + ux * ca + vx * sa, mcz + uz * ca + vz * sa});
    }
    return out;
}

double tall_height(double h, int style) {
    if (style == 3) return std::min(h * 1.7 + 8.0, 122.0);
    if (style == 4) return std::min(h * 1.5 + 4.0, 88.0);
    if (style == 2) return std::min(h * 1.38 + 2.5, 56.0);
    if (style == 1) return std::min(h * 1.35 + 1.5, 38.0);
    if (style == 0 && h >= 5.0) return std::min(h * 1.15 + 0.8, 22.0);
    return h;
}

const double WALL_TINTS[16][3] = {
    {1.0, 0.96, 0.88}, {0.97, 0.9, 0.78}, {0.98, 0.86, 0.72}, {0.9, 0.93, 0.96},
    {1.0, 0.88, 0.82}, {0.88, 0.95, 0.87}, {0.94, 0.94, 0.91}, {1.0, 0.94, 0.78},
    {0.86, 0.91, 0.97}, {0.98, 0.86, 0.68}, {0.93, 0.9, 0.84}, {0.82, 0.9, 0.9},
    {1.0, 0.84, 0.62}, {0.8, 0.88, 0.98}, {1.0, 0.78, 0.76}, {0.8, 0.94, 0.8},
};
const double TILE_TINTS[5][3] = {{1.0, 1.0, 1.0}, {0.92, 0.88, 0.86}, {1.06, 0.98, 0.92}, {0.86, 0.82, 0.8}, {0.98, 0.92, 0.86}};
const double METAL_TINTS[5][3] = {{0.55, 0.72, 0.92}, {0.88, 0.42, 0.34}, {0.84, 0.86, 0.9}, {0.52, 0.76, 0.64}, {0.92, 0.9, 0.82}};

// ------------------------------------------------------------------ building pieces
struct Ctx {
    Model& m;
    Surf& s(const std::string& mat) { return m[mat]; }
};

void add_tri_up(Ctx& c, const std::string& mat, V3 p0, V3 p1, V3 p2, double uvs, double r, double g, double b) {
    V3 n = cross(p1 - p0, p2 - p0);
    if (n.y < 0) n = n * -1.0;
    n = norm(n);
    tri(c.s(mat), p0, p1, p2, n, p0.x / uvs, p0.z / uvs, p1.x / uvs, p1.z / uvs, p2.x / uvs, p2.z / uvs, r, g, b);
}

// vertical wall band from y0 to y1 around a footprint ring
void wall_ring(Ctx& c, const std::vector<P2>& ring, double cx, double cz, double y0, double y1, double g,
               int style, const double* tint) {
    int n = int(ring.size());
    double cum = 0;
    for (int i = 0; i < n; ++i) {
        const P2& a = ring[i];
        const P2& q = ring[(i + 1) % n];
        double ex = q.x - a.x, ez = q.y - a.y;
        double ln = std::hypot(ex, ez);
        if (ln < 0.05) continue;
        double nx = ez / ln, nz = -ex / ln;
        double mx = (a.x + q.x) * 0.5, mz = (a.y + q.y) * 0.5;
        if ((mx - cx) * nx + (mz - cz) * nz < 0) { nx = -nx; nz = -nz; }
        V3 nrm{nx, 0, nz};
        double u0 = cum / 4.0, u1 = (cum + ln) / 4.0;
        cum += ln;
        auto strip = [&](double ya, double yb, const std::string& mat, double v0, double v1) {
            quad(c.s(mat), {a.x, ya, a.y}, {q.x, ya, q.y}, {q.x, yb, q.y}, {a.x, yb, a.y}, nrm,
                 u0, v0, u1, v0, u1, v1, u0, v1, tint[0], tint[1], tint[2]);
        };
        if (style == 1 || style == 2) {
            double shop_top = g + 3.6;
            if (y0 < shop_top - 0.01) {
                double yb = std::min(y1, shop_top);
                strip(y0, yb, "shopfront", 1.0 - (y0 - g) / 3.6, y1 >= shop_top ? 0.0 : 1.0 - (yb - g) / 3.6);
            }
            if (y1 > shop_top + 0.4) {
                const std::string mat = style == 1 ? "facade_shophouse" : "facade_residential";
                double ya = std::max(y0, shop_top);
                strip(ya, y1, mat, -(ya - shop_top) / 3.3, -(y1 - shop_top) / 3.3);
            }
        } else if (style == 3) {
            strip(y0, y1, "glass_tower", -y0 / 4.0, -y1 / 4.0);
        } else if (style == 4) {
            strip(y0, y1, "facade_hotel", -y0 / 3.3, -y1 / 3.3);
        } else if (style == 5) {
            strip(y0, y1, "facade_industrial", -y0 / 3.5, -y1 / 3.5);
        } else if (style == 6) {
            strip(y0, y1, "roof_concrete", -y0 / 3.3, -y1 / 3.3);
        } else {
            strip(y0, y1, "facade_residential", -y0 / 3.3, -y1 / 3.3);
        }
    }
}

void flat_cap(Ctx& c, const std::vector<P2>& ring, double y, double level) {
    auto tris = earclip(ring);
    for (auto& t : tris) {
        V3 p0{ring[t[0]].x, y + 0.04, ring[t[0]].y}, p1{ring[t[1]].x, y + 0.04, ring[t[1]].y}, p2{ring[t[2]].x, y + 0.04, ring[t[2]].y};
        add_tri_up(c, "roof_concrete", p0, p1, p2, 4.0, level, level * 0.98, level * 0.94);
    }
}

void parapet_wall(Ctx& c, const std::vector<P2>& ring, double cx, double cz, double y, double ph, double level) {
    int n = int(ring.size());
    double col[3] = {level * 0.9, level * 0.88, level * 0.84};
    for (int i = 0; i < n; ++i) {
        const P2& a = ring[i];
        const P2& q = ring[(i + 1) % n];
        double ex = q.x - a.x, ez = q.y - a.y;
        double ln = std::hypot(ex, ez);
        if (ln < 0.05) continue;
        double nx = ez / ln, nz = -ex / ln;
        double mx = (a.x + q.x) * 0.5, mz = (a.y + q.y) * 0.5;
        if ((mx - cx) * nx + (mz - cz) * nz < 0) { nx = -nx; nz = -nz; }
        quad(c.s("roof_concrete"), {a.x, y, a.y}, {q.x, y, q.y}, {q.x, y + ph, q.y}, {a.x, y + ph, a.y},
             {nx, 0, nz}, 0, 0, ln / 2.0, 0, ln / 2.0, 0.4, 0, 0.4, col[0], col[1], col[2]);
    }
}

void windows_on_wall(Ctx& c, P2 a, P2 q, double wbase, double wtop, int style, int bi, double nx, double nz, double ln) {
    if (style == 3) return;
    double win_w = 1.15, win_h = 1.4, sill_step = 1.7;
    if (style == 6) { win_w = 0.85; win_h = 1.0; sill_step = 1.6; }
    else if (style == 1 || style == 2) { win_w = 1.05; win_h = 1.35; sill_step = 1.8; }
    else if (style == 5) { win_w = 1.2; win_h = 1.1; sill_step = 2.0; }
    int n_wins = std::max(1, std::min(7, int(ln / 2.7)));
    double spacing = ln / (n_wins + 1);
    double ex = q.x - a.x, ez = q.y - a.y;
    std::vector<double> levels;
    for (double y = wbase + 0.4; y + win_h < wtop; y += sill_step) levels.push_back(y);
    if (levels.empty()) levels.push_back(wbase + 0.3);
    for (double lvl : levels) {
        for (int i = 1; i <= n_wins; ++i) {
            double t = i * spacing / ln;
            double cx = a.x + ex * t, cz = a.y + ez * t;
            double wy0 = lvl, wy1 = lvl + win_h;
            if (wy1 > wtop) continue;
            double hw = win_w * 0.5;
            double wx0 = cx - (ex / ln) * hw, wz0 = cz - (ez / ln) * hw;
            double wx1 = cx + (ex / ln) * hw, wz1 = cz + (ez / ln) * hw;
            double off = 0.075;
            quad(c.s("glass_window"), {wx0 + nx * off, wy0, wz0 + nz * off}, {wx1 + nx * off, wy0, wz1 + nz * off},
                 {wx1 + nx * off, wy1, wz1 + nz * off}, {wx0 + nx * off, wy1, wz0 + nz * off}, {nx, 0, nz},
                 0, 0, 1, 0, 1, 1, 0, 1, 1, 1, 1);
            // sill
            double sw = win_w + 0.18;
            double sx0 = cx - (ex / ln) * (sw * 0.5), sz0 = cz - (ez / ln) * (sw * 0.5);
            double sx1 = cx + (ex / ln) * (sw * 0.5), sz1 = cz + (ez / ln) * (sw * 0.5);
            quad(c.s("window_sill"), {sx0 + nx * 0.06, wy0 - 0.06, sz0 + nz * 0.06}, {sx1 + nx * 0.06, wy0 - 0.06, sz1 + nz * 0.06},
                 {sx1 + nx * 0.14, wy0, sz1 + nz * 0.14}, {sx0 + nx * 0.14, wy0, sz0 + nz * 0.14}, norm(V3{nx, 0.3, nz}),
                 0, 0, 1, 0, 1, 1, 0, 1, 1, 1, 1);
            // AC unit below every other window on upper levels
            if (lvl > wbase + 1.0 && i % 2 == 0 && h01(std::to_string(bi) + std::to_string(i) + std::to_string(int(lvl)), 40) > 0.55) {
                double acw = 0.75, ach = 0.42, acd = 0.32;
                double ax0 = cx - (ex / ln) * (acw * 0.5), az0 = cz - (ez / ln) * (acw * 0.5);
                double ax1 = cx + (ex / ln) * (acw * 0.5), az1 = cz + (ez / ln) * (acw * 0.5);
                double ay0 = wy0 - 0.55, ay1 = ay0 + ach;
                quad(c.s("ac_unit"), {ax0 + nx * 0.08, ay0, az0 + nz * 0.08}, {ax1 + nx * 0.08, ay0, az1 + nz * 0.08},
                     {ax1 + nx * 0.08, ay1, az1 + nz * 0.08}, {ax0 + nx * 0.08, ay1, az0 + nz * 0.08}, {nx, 0, nz},
                     0, 0, 1, 0, 1, 1, 0, 1, 1, 1, 1);
                quad(c.s("ac_unit"), {ax0 + nx * 0.08, ay1, az0 + nz * 0.08}, {ax1 + nx * 0.08, ay1, az1 + nz * 0.08},
                     {ax1 + nx * (0.08 + acd), ay1, az1 + nz * (0.08 + acd)}, {ax0 + nx * (0.08 + acd), ay1, az0 + nz * (0.08 + acd)},
                     {0, 1, 0}, 0, 0, 1, 0, 1, 1, 0, 1, 1, 1, 1);
            }
        }
    }
}

void balconies(Ctx& c, const std::vector<P2>& pts, double cx, double cz, double g, double top, int style, int bi) {
    int n = int(pts.size());
    int best_i = -1;
    double best_ln = 0;
    for (int i = 0; i < n; ++i) {
        double ln = dist2(pts[i], pts[(i + 1) % n]);
        if (ln > best_ln) { best_ln = ln; best_i = i; }
    }
    if (best_i < 0 || best_ln < 5.0) return;
    const P2& a = pts[best_i];
    const P2& q = pts[(best_i + 1) % n];
    double ex = q.x - a.x, ez = q.y - a.y;
    double ln = std::hypot(ex, ez);
    double nx = ez / ln, nz = -ex / ln;
    double mx = (a.x + q.x) * 0.5, mz = (a.y + q.y) * 0.5;
    if ((mx - cx) * nx + (mz - cz) * nz < 0) { nx = -nx; nz = -nz; }
    double by = g + (top - g) * 0.55;
    double depth = 1.6;
    double width = std::min(ln * 0.7, 4.5);
    double cxw = (a.x + q.x) * 0.5, czw = (a.y + q.y) * 0.5;
    double x0 = cxw - (ex / ln) * (width * 0.5), z0 = czw - (ez / ln) * (width * 0.5);
    double x1 = cxw + (ex / ln) * (width * 0.5), z1 = czw + (ez / ln) * (width * 0.5);
    quad(c.s("balcony_concrete"), {x0 + nx * 0.1, by, z0 + nz * 0.1}, {x1 + nx * 0.1, by, z1 + nz * 0.1},
         {x1 + nx * depth, by, z1 + nz * depth}, {x0 + nx * depth, by, z0 + nz * depth}, {0, 1, 0},
         0, 0, 1, 0, 1, 1, 0, 1, 1, 1, 1);
    quad(c.s("balcony_concrete"), {x0 + nx * 0.1, by - 0.12, z0 + nz * 0.1}, {x1 + nx * 0.1, by - 0.12, z1 + nz * 0.1},
         {x1 + nx * depth, by - 0.12, z1 + nz * depth}, {x0 + nx * depth, by - 0.12, z0 + nz * depth}, {0, -1, 0},
         0, 0, 1, 0, 1, 1, 0, 1, 0.85, 0.83, 0.78);
    double rail_y = by + 1.0;
    quad(c.s("balcony_rail"), {x0 + nx * depth, rail_y, z0 + nz * depth}, {x1 + nx * depth, rail_y, z1 + nz * depth},
         {x1 + nx * depth, rail_y + 0.06, z1 + nz * depth}, {x0 + nx * depth, rail_y + 0.06, z0 + nz * depth}, {nx, 0, nz},
         0, 0, 1, 0, 1, 1, 0, 1, 1, 1, 1);
    int nb = std::max(2, int(width / 0.9));
    for (int k = 0; k <= nb; ++k) {
        double tx = double(k) / nb;
        double bx = x0 + (x1 - x0) * tx + nx * depth;
        double bz = z0 + (z1 - z0) * tx + nz * depth;
        quad(c.s("balcony_rail"), {bx - 0.03, by, bz - 0.03}, {bx + 0.03, by, bz + 0.03},
             {bx + 0.03, rail_y, bz + 0.03}, {bx - 0.03, rail_y, bz - 0.03}, {nx, 0, nz},
             0, 0, 1, 0, 1, 1, 0, 1, 1, 1, 1);
    }
    (void)style; (void)bi;
}

// ------------------------------------------------------------------ one building
void add_building(Model& model, int bi, int style, int roof, double h0, double cx, double cz, double g,
                  std::vector<P2> pts, bool real_h = false) {
    if (pts.size() < 3) return;
    const std::string key = std::to_string(bi);
    // real height (Google Open Buildings 2.5D) is used as-is; guessed heights get the style boost
    double h = real_h ? std::max(2.8, h0 * (1.0 + 0.03 * (h01(key, 31) - 0.5)))
                      : std::max(h0, tall_height(h0, style) * (1.0 + 0.12 * (h01(key, 31) - 0.5)));
    double top = g + h;
    double base = g - 1.6;
    Ctx c{model};

    // softened outline: bevel every sharp corner
    if (pts.size() <= 10) {
        double bev = std::min(1.4, std::max(0.3, 0.055 * std::sqrt(std::max(std::fabs(poly_area2(pts)), 1.0))));
        pts = chamfer_ring(pts, bev);
    }
    P2 ctr = ring_centroid(pts);
    double rcx = ctr.x, rcz = ctr.y;

    // round glass towers get an elliptical 16-gon footprint
    if (style == 3 && h >= 26.0 && h01(key, 35) < 0.55) {
        auto rp = round_ring(pts, 16);
        if (!rp.empty()) pts = rp;
    }

    // stepped tower: full-footprint podium, slimmer tower set back on top
    bool tiered = false;
    double tier_top = 0;
    std::vector<P2> ring_hi = pts;
    if (h >= 20.0 && (style == 2 || style == 3 || style == 4)) {
        double sf = 0.72 + 0.14 * h01(key, 34);
        double pod = g + std::max(6.0, std::min(h * 0.42, 11.0 + 7.0 * h01(key, 33)));
        if (top - pod > 7.0) {
            ring_hi.clear();
            for (const P2& p : pts) ring_hi.push_back({rcx + (p.x - rcx) * sf, rcz + (p.y - rcz) * sf});
            tier_top = pod;
            tiered = true;
        }
    }

    double tint[3];
    {
        int ti = int(h01(key, 7) * 16) % 16;
        tint[0] = WALL_TINTS[ti][0]; tint[1] = WALL_TINTS[ti][1]; tint[2] = WALL_TINTS[ti][2];
    }
    if (style == 3) { tint[0] = 0.88 + 0.1 * h01(key, 8); tint[1] = 0.93 + 0.06 * h01(key, 9); tint[2] = 1.0; }
    else if (style == 5) { tint[0] = 0.86 + 0.1 * h01(key, 10); tint[1] = 0.9; tint[2] = 0.96; }
    else if (style == 6) { tint[0] = 0.78; tint[1] = 0.78; tint[2] = 0.76; }

    if (tiered) {
        wall_ring(c, pts, rcx, rcz, base, tier_top, g, style, tint);
        flat_cap(c, pts, tier_top, 0.66);
        parapet_wall(c, pts, rcx, rcz, tier_top, 0.8, 0.58);
        wall_ring(c, ring_hi, rcx, rcz, tier_top, top, g, style, tint);
    } else {
        wall_ring(c, pts, rcx, rcz, base, top, g, style, tint);
    }

    // extra glass windows on plain concrete walls only
    if (style == 6 && top - base > 4.0 && !tiered) {
        int n = int(pts.size());
        for (int i = 0; i < n; ++i) {
            const P2& a = pts[i];
            const P2& q = pts[(i + 1) % n];
            double ex = q.x - a.x, ez = q.y - a.y;
            double ln = std::hypot(ex, ez);
            if (ln < 3.0) continue;
            double nx = ez / ln, nz = -ex / ln;
            double mx = (a.x + q.x) * 0.5, mz = (a.y + q.y) * 0.5;
            if ((mx - cx) * nx + (mz - cz) * nz < 0) { nx = -nx; nz = -nz; }
            double wbase = (style == 1 || style == 2) ? g + 4.0 : base + 1.2;
            double wtop = top - 0.6;
            if (wtop - wbase < 1.5) continue;
            windows_on_wall(c, a, q, wbase, wtop, style, bi, nx, nz, ln);
        }
    }

    // balconies on a subset of residential / hotel / shophouse buildings
    if (!tiered && (style == 0 || style == 1 || style == 2 || style == 4) && top - g > 6.0 && h01(key, 60) > 0.62) {
        balconies(c, pts, cx, cz, g, top, style, bi);
    }

    // ---- roof on the upper tower ring
    pts = ring_hi;
    double detail_r = h01(key, 21);
    auto tris = earclip(pts);
    if (roof == 0 || (h > 24.0 && roof != 2)) {
        // flat roof + parapet
        double rt = 0.62 + 0.2 * detail_r;
        for (auto& t : tris) {
            V3 p0{pts[t[0]].x, top + 0.04, pts[t[0]].y}, p1{pts[t[1]].x, top + 0.04, pts[t[1]].y}, p2{pts[t[2]].x, top + 0.04, pts[t[2]].y};
            add_tri_up(c, "roof_concrete", p0, p1, p2, 4.0, rt, rt * 0.98, rt * 0.94);
        }
        parapet_wall(c, pts, cx, cz, top, 0.75, rt);
        std::vector<P2> mc = min_rect(pts);
        if (mc.size() >= 4 && h > 5.0 && detail_r > 0.35) {
            double area = std::fabs(poly_area2(pts)) * 0.5;
            double iso = std::max(1.2, std::min(3.0, std::sqrt(area) * 0.22));
            double ox = (h01(key, 22) - 0.5) * iso * 2.4;
            double oz = (h01(key, 23) - 0.5) * iso * 2.4;
            double bx = cx + ox, bz = cz + oz;
            double bh = style == 3 ? 2.4 : 1.9;
            double bw = style == 3 ? iso * 1.6 : iso;
            double cc[3] = {0.68, 0.67, 0.64};
            double x0 = bx - bw, x1 = bx + bw, z0 = bz - bw, z1 = bz + bw;
            double yb = top, yt = top + bh;
            Surf& rs = c.s("concrete");
            quad(rs, {x0, yb, z1}, {x1, yb, z1}, {x1, yt, z1}, {x0, yt, z1}, {0, 0, 1}, 0, 0, 1, 0, 1, 1, 0, 1, cc[0], cc[1], cc[2]);
            quad(rs, {x1, yb, z0}, {x0, yb, z0}, {x0, yt, z0}, {x1, yt, z0}, {0, 0, -1}, 0, 0, 1, 0, 1, 1, 0, 1, cc[0], cc[1], cc[2]);
            quad(rs, {x1, yb, z1}, {x1, yb, z0}, {x1, yt, z0}, {x1, yt, z1}, {1, 0, 0}, 0, 0, 1, 0, 1, 1, 0, 1, cc[0], cc[1], cc[2]);
            quad(rs, {x0, yb, z0}, {x0, yb, z1}, {x0, yt, z1}, {x0, yt, z0}, {-1, 0, 0}, 0, 0, 1, 0, 1, 1, 0, 1, cc[0], cc[1], cc[2]);
            quad(rs, {x0, yt, z0}, {x0, yt, z1}, {x1, yt, z1}, {x1, yt, z0}, {0, 1, 0}, 0, 0, 0, 1, 1, 1, 1, 0,
                 cc[0] * 1.08, cc[1] * 1.08, cc[2] * 1.08);
        }
        if (style == 3) {
            Surf& ms = c.s("metal_light");
            double mx0 = cx, mz0 = cz, t2 = top + 9.0;
            quad(ms, {mx0 - 0.12, top, mz0 - 0.12}, {mx0 + 0.12, top, mz0 + 0.12}, {mx0 + 0.12, t2, mz0 + 0.12}, {mx0 - 0.12, t2, mz0 - 0.12},
                 {0, 0, 1}, 0, 0, 1, 0, 1, 1, 0, 1, 0.78, 0.8, 0.82);
            quad(ms, {mx0 - 0.12, top, mz0 + 0.12}, {mx0 + 0.12, top, mz0 - 0.12}, {mx0 + 0.12, t2, mz0 - 0.12}, {mx0 - 0.12, t2, mz0 + 0.12},
                 {0, 0, 1}, 0, 0, 1, 0, 1, 1, 0, 1, 0.78, 0.8, 0.82);
        }
    } else {
        // sloped roof (hipped / pyramid / metal) over the minimum rotated rectangle
        std::vector<P2> mc = min_rect(pts);
        if (mc.size() < 4) return;
        P2 c0 = mc[0], c1 = mc[1], c2 = mc[2], c3 = mc[3];
        double l01 = dist2(c0, c1), l12 = dist2(c1, c2);
        double ux, uz, vx, vz, long_l, short_l;
        if (l01 >= l12) {
            ux = (c1.x - c0.x) / l01; uz = (c1.y - c0.y) / l01;
            vx = (c3.x - c0.x) / std::max(l12, 1e-5); vz = (c3.y - c0.y) / std::max(l12, 1e-5);
            long_l = l01; short_l = l12;
        } else {
            ux = (c2.x - c1.x) / std::max(l12, 1e-5); uz = (c2.y - c1.y) / std::max(l12, 1e-5);
            vx = (c0.x - c1.x) / std::max(l01, 1e-5); vz = (c0.y - c1.y) / std::max(l01, 1e-5);
            long_l = l12; short_l = l01;
        }
        double mcx = (c0.x + c2.x) * 0.5, mcz = (c0.y + c2.y) * 0.5;
        double ov = 0.45, hl = long_l * 0.5 + ov, hs = short_l * 0.5 + ov;
        P2 A{mcx - ux * hl - vx * hs, mcz - uz * hl - vz * hs};
        P2 B{mcx + ux * hl - vx * hs, mcz + uz * hl - vz * hs};
        P2 C{mcx + ux * hl + vx * hs, mcz + uz * hl + vz * hs};
        P2 D{mcx - ux * hl + vx * hs, mcz - uz * hl + vz * hs};
        std::string mat;
        double rcol[3], rh, ridge_half;
        if (roof == 2) {
            mat = "roof_tile";
            if (h > 0) { rcol[0] = 0.92; rcol[1] = 0.58; rcol[2] = 0.46; } else { rcol[0] = rcol[1] = rcol[2] = 1; }
            rh = std::min(4.6, std::max(1.8, short_l * 0.48));
            ridge_half = 0.0;
        } else {
            if (roof == 3 || (style == 0 && detail_r < 0.34) || ((style == 1 || style == 2) && detail_r < 0.2)) {
                mat = "roof_metal";
                int mi = int(h01(key, 24) * 5) % 5;
                rcol[0] = METAL_TINTS[mi][0]; rcol[1] = METAL_TINTS[mi][1]; rcol[2] = METAL_TINTS[mi][2];
                rh = std::min(2.6, std::max(0.9, short_l * 0.17));
            } else {
                mat = "roof_tile";
                int ti = int(h01(key, 25) * 5) % 5;
                rcol[0] = TILE_TINTS[ti][0]; rcol[1] = TILE_TINTS[ti][1]; rcol[2] = TILE_TINTS[ti][2];
                rh = std::min(3.6, std::max(1.1, short_l * 0.26));
            }
            ridge_half = long_l > short_l * 1.12 ? std::max(0.0, (long_l - short_l) * 0.5 * 0.88) : 0.0;
            if (ridge_half * 2.0 < 0.8) ridge_half = 0.0;
        }
        Surf& rs = c.s(mat);
        double yb = top + 0.02, yt = top + rh;
        V3 a3{A.x, yb, A.y}, b3{B.x, yb, B.y}, c3p{C.x, yb, C.y}, d3{D.x, yb, D.y};
        std::vector<std::array<V3, 3>> faces;
        if (ridge_half <= 0.0) {
            V3 apex{mcx, yt, mcz};
            faces = {{{a3, b3, apex}}, {{b3, c3p, apex}}, {{c3p, d3, apex}}, {{d3, a3, apex}}};
        } else {
            V3 ra{mcx - ux * ridge_half, yt, mcz - uz * ridge_half};
            V3 rb{mcx + ux * ridge_half, yt, mcz + uz * ridge_half};
            faces = {{{a3, b3, rb}}, {{a3, rb, ra}}, {{c3p, d3, ra}}, {{c3p, ra, rb}}, {{b3, c3p, rb}}, {{d3, a3, ra}}};
        }
        for (auto& f : faces) {
            V3 p0 = f[0], p1 = f[1], p2 = f[2];
            V3 n = cross(p1 - p0, p2 - p0);
            if (len(n) < 1e-9) continue;
            if (n.y < 0) { std::swap(p1, p2); n = n * -1.0; }
            n = norm(n);
            tri(rs, p0, p1, p2, n, p0.x / 3.0, p0.z / 3.0, p1.x / 3.0, p1.z / 3.0, p2.x / 3.0, p2.z / 3.0, rcol[0], rcol[1], rcol[2]);
        }
    }
}

// ------------------------------------------------------------------ GLB writer
struct MatDef { float r = 0.7f, g = 0.7f, b = 0.7f, metal = 0.0f, rough = 0.85f; };
MatDef mat_def(const std::string& n) {
    static const std::map<std::string, MatDef> t = {
        {"concrete", {0.66f, 0.65f, 0.62f, 0.0f, 0.90f}},
        {"roof_concrete", {0.48f, 0.47f, 0.44f, 0.0f, 0.92f}},
        {"roof_metal", {0.62f, 0.66f, 0.70f, 0.25f, 0.55f}},
        {"roof_tile", {0.66f, 0.36f, 0.26f, 0.0f, 0.85f}},
        {"facade_residential", {0.9f, 0.87f, 0.8f, 0.0f, 0.9f}},
        {"facade_shophouse", {0.92f, 0.88f, 0.78f, 0.0f, 0.88f}},
        {"facade_hotel", {0.9f, 0.88f, 0.84f, 0.0f, 0.82f}},
        {"facade_industrial", {0.58f, 0.62f, 0.65f, 0.2f, 0.6f}},
        {"glass_tower", {0.24f, 0.42f, 0.55f, 0.45f, 0.15f}},
        {"shopfront", {0.85f, 0.8f, 0.72f, 0.0f, 0.85f}},
        {"glass_window", {0.30f, 0.42f, 0.55f, 0.35f, 0.08f}},
        {"window_sill", {0.62f, 0.60f, 0.56f, 0.0f, 0.8f}},
        {"ac_unit", {0.88f, 0.89f, 0.90f, 0.15f, 0.55f}},
        {"balcony_concrete", {0.72f, 0.70f, 0.66f, 0.0f, 0.85f}},
        {"balcony_rail", {0.55f, 0.56f, 0.58f, 0.5f, 0.4f}},
        {"metal_light", {0.72f, 0.75f, 0.78f, 0.65f, 0.35f}},
    };
    auto it = t.find(n);
    return it == t.end() ? MatDef{} : it->second;
}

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
    for (const auto& kv : model) {
        const Surf& s = kv.second;
        if (s.idx.empty()) continue;
        size_t n = s.pos.size() / 3;
        float mn[3] = {1e30f, 1e30f, 1e30f}, mx[3] = {-1e30f, -1e30f, -1e30f};
        for (size_t i = 0; i < n; ++i)
            for (int k = 0; k < 3; ++k) {
                float v = s.pos[i * 3 + k];
                if (v < mn[k]) mn[k] = v;
                if (v > mx[k]) mx[k] = v;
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
    if (prims.empty()) return;
    std::string js = "{\"asset\":{\"version\":\"2.0\",\"generator\":\"Kampong Som C++ city builder\"},"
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

struct Reader {
    std::vector<uint8_t> d;
    size_t off = 0;
    template <class T> T rd() {
        T v{};
        if (off + sizeof(T) > d.size()) return v;
        std::memcpy(&v, d.data() + off, sizeof(T));
        off += sizeof(T);
        return v;
    }
    void skip(size_t n) { off = std::min(d.size(), off + n); }
};

}  // namespace

int main(int argc, char** argv) {
    std::string root = ".";
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--root" && i + 1 < argc) root = argv[++i];
    }
    std::ifstream in(root + "/assets/map/kampong_som.bin", std::ios::binary);
    if (!in) { std::fprintf(stderr, "[ksm_city] missing assets/map/kampong_som.bin\n"); return 1; }
    Reader r;
    r.d.assign((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    r.skip(8);
    r.rd<uint32_t>();
    r.rd<double>();
    r.rd<double>();
    float min_x = r.rd<float>(), max_x = r.rd<float>(), min_z = r.rd<float>(), max_z = r.rd<float>();
    uint32_t gn = r.rd<uint32_t>();
    std::vector<float> heights(size_t(gn) * gn);
    std::memcpy(heights.data(), r.d.data() + r.off, heights.size() * 4);
    r.skip(heights.size() * 4);
    uint32_t names_len = r.rd<uint32_t>();
    r.skip(names_len);
    uint32_t nr = r.rd<uint32_t>(), nrp = r.rd<uint32_t>();
    r.skip(size_t(nr) * 16 + size_t(nrp) * 8);
    uint32_t nb = r.rd<uint32_t>(), nbp = r.rd<uint32_t>();
    struct BH { int32_t name_off; uint8_t kind, style, roof, r; uint16_t floors, r2; float height, cx, cz; uint32_t first, cnt; };
    std::vector<BH> bhs(nb);
    for (uint32_t i = 0; i < nb; ++i) {
        BH& h = bhs[i];
        h.name_off = r.rd<int32_t>();
        h.kind = r.rd<uint8_t>(); h.style = r.rd<uint8_t>(); h.roof = r.rd<uint8_t>(); h.r = r.rd<uint8_t>();
        h.floors = r.rd<uint16_t>(); h.r2 = r.rd<uint16_t>();
        h.height = r.rd<float>(); h.cx = r.rd<float>(); h.cz = r.rd<float>();
        h.first = r.rd<uint32_t>(); h.cnt = r.rd<uint32_t>();
    }
    std::vector<float> bpts(size_t(nbp) * 2);
    if (r.off + bpts.size() * 4 <= r.d.size()) std::memcpy(bpts.data(), r.d.data() + r.off, bpts.size() * 4);
    if (nb == 0) { std::fprintf(stderr, "[ksm_city] map parse failed\n"); return 1; }

    // real building heights (optional): lines of "<building index> <height m>", 0 = no data
    std::vector<float> real_h(nb, 0.0f);
    size_t real_n = 0;
    {
        std::ifstream hf(root + "/assets/map/building_heights.txt");
        int idx = 0; double hh = 0.0;
        while (hf >> idx >> hh) {
            if (idx >= 0 && idx < int(nb) && hh >= 2.5) { real_h[size_t(idx)] = float(hh); ++real_n; }
        }
    }
    std::printf("[ksm_city] real heights: %zu / %u buildings\n", real_n, nb);

    auto height_at = [&](double x, double z) -> double {
        double fx = (x - min_x) / (max_x - min_x) * double(gn - 1);
        double fz = (z - min_z) / (max_z - min_z) * double(gn - 1);
        fx = std::clamp(fx, 0.0, double(gn) - 1.001);
        fz = std::clamp(fz, 0.0, double(gn) - 1.001);
        int i = int(fx), j = int(fz);
        double tx = fx - i, tz = fz - j;
        size_t i00 = size_t(j) * gn + i;
        double h00 = heights[i00], h10 = heights[i00 + 1];
        double h01v = heights[i00 + gn], h11 = heights[i00 + gn + 1];
        return (h00 * (1 - tx) + h10 * tx) * (1 - tz) + (h01v * (1 - tx) + h11 * tx) * tz;
    };

    std::map<std::pair<int, int>, Model> chunks;
    int built = 0, tiered_n = 0, round_n = 0, sloped_n = 0;
    for (uint32_t bi = 0; bi < nb; ++bi) {
        const BH& h = bhs[bi];
        if (h.cnt < 3) continue;
        std::vector<P2> pts;
        pts.reserve(h.cnt);
        for (uint32_t k = 0; k < h.cnt && h.first + k < nbp; ++k) {
            P2 p{bpts[size_t(h.first + k) * 2], bpts[size_t(h.first + k) * 2 + 1]};
            if (!pts.empty() && dist2(pts.back(), p) < 0.05) continue;
            pts.push_back(p);
        }
        if (pts.size() >= 2 && dist2(pts.front(), pts.back()) < 0.05) pts.pop_back();
        if (pts.size() < 3) continue;
        double cx = h.cx, cz = h.cz;
        double g = std::max(0.62, height_at(cx, cz));
        int style = h.style, roof = h.roof;
        std::pair<int, int> key{int(std::floor(cx / CITY_CELL)), int(std::floor(cz / CITY_CELL))};
        Model& model = chunks[key];
        double bheight = h.height;
        bool use_real = real_h[bi] >= 2.5f;
        if (use_real) {
            // keep the modelled tall towers (style 2+) at least at their old height
            bheight = (style >= 2) ? std::max(double(real_h[bi]), double(h.height)) : double(real_h[bi]);
            // OSM often maps real high-rise condos / hotels as plain "house" or "building=yes".
            // The measured height is real, so give such buildings a tower / hotel facade.
            if (h.kind != 4 && h.kind != 5 && h.kind != 10 && style <= 2 && bheight >= 22.0) {
                if (bheight >= 46.0) style = 3;
                else if (bheight >= 34.0) style = (h01(std::to_string(bi), 71) < 0.8) ? 3 : 4;
                else style = 4;
                roof = 0;
            }
        }
        add_building(model, int(bi), style, roof, bheight, cx, cz, g, pts, use_real);
        ++built;
    }

    size_t total_tris = 0, total_bytes = 0;
    std::string out_dir = root + "/assets/models/buildings";
    for (auto& kv : chunks) {
        Model& m = kv.second;
        size_t tris = 0;
        for (auto& s : m) tris += s.second.idx.size() / 3;
        if (tris == 0) continue;
        char nm[64];
        std::snprintf(nm, sizeof(nm), "bld_%d_%d", kv.first.first, kv.first.second);
        std::string path = out_dir + "/" + nm + ".glb";
        write_glb(path, m, std::string("Bld_") + std::to_string(kv.first.first) + "_" + std::to_string(kv.first.second));
        std::ifstream f(path, std::ios::binary | std::ios::ate);
        total_bytes += size_t(f.tellg());
        total_tris += tris;
    }
    (void)tiered_n; (void)round_n; (void)sloped_n;
    std::printf("[ksm_city] %d buildings -> %zu chunks, %zu triangles, %.2f MB\n",
                built, chunks.size(), total_tris, double(total_bytes) / 1e6);
    return 0;
}
