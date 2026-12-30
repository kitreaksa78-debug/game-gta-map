#!/usr/bin/env python3
"""Generate all prop GLB models: palms, tropical trees, bushes, boats, beach huts,
umbrellas, loungers, lamps, benches, market stalls, signs, flags and more.

Output: assets/models/props/*.glb
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from glb_writer import ModelBuilder, export_model

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/models/props"
R = np.random.default_rng(777)


def rnd(a=0.0, b=1.0):
    return float(R.uniform(a, b))


# --------------------------------------------------------------------------- foliage cards
def add_frond(mb: ModelBuilder, base, yaw: float, pitch: float, length: float, droop: float,
              mat: str = "palm_leaf", segs: int = 4, tint=(1.0, 1.0, 1.0)):
    """Feather palm frond as a curved textured card (texture base at uv u=0)."""
    bx, by, bz = base
    d = np.array([math.cos(yaw), 0.0, math.sin(yaw)])
    side = np.array([-math.sin(yaw), 0.0, math.cos(yaw)])
    half_w = length * 0.26
    pts = []
    for k in range(segs + 1):
        t = k / segs
        cx = bx + d[0] * length * t
        cz = bz + d[2] * length * t
        cy = by + math.sin(pitch) * length * t - droop * length * t * t
        cx += 0.12 * length * t * t * math.cos(yaw + 1.2)
        w = half_w * (0.55 + 0.45 * math.sin(math.pi * min(1.0, 0.15 + t * 0.9)))
        pts.append((np.array([cx, cy, cz]), t, w))
    s = mb.surf(mat)
    for k in range(segs):
        p0, t0, w0 = pts[k]
        p1, t1, w1 = pts[k + 1]
        a = mb._tp(p0 - side * w0)
        b = mb._tp(p0 + side * w0)
        c = mb._tp(p1 + side * w1)
        d2 = mb._tp(p1 - side * w1)
        n = np.array([0.0, 1.0, 0.0])
        c_tint = (tint[0] * (0.82 + 0.18 * t0), tint[1] * (0.9 + 0.1 * t0), tint[2] * (0.85 + 0.15 * t0))
        c_tint2 = (tint[0] * (0.82 + 0.18 * t1), tint[1] * (0.9 + 0.1 * t1), tint[2] * (0.85 + 0.15 * t1))
        s.quad(a, b, c, d2, normal=mb._tn(n), uvs=[(t0, 1.0), (t0, 0.0), (t1, 0.0), (t1, 1.0)],
               colors=(c_tint, c_tint, c_tint2, c_tint2))


def add_leaf_card(mb: ModelBuilder, center, size, yaw: float, pitch: float, roll: float = 0.0,
                  mat: str = "tree_leaf", tint=(1.0, 1.0, 1.0)):
    """Textured foliage card centred at center, facing yaw, tilted by pitch/roll."""
    w = size * 0.5
    h = size * 0.5
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cr, sr = math.cos(roll), math.sin(roll)

    def pt(lx, ly):
        # card plane local x (right) / y (up), rotated roll, pitch, then yaw
        x1 = lx * cr - ly * sr
        y1 = lx * sr + ly * cr
        y2 = y1 * cp
        z2 = -y1 * sp
        x3 = x1 * cy + z2 * sy
        z3 = -x1 * sy + z2 * cy
        return mb._tp((center[0] + x3, center[1] + y2, center[2] + z3))

    # card normal = local +z after rotations
    nx1, ny1, nz1 = -sp * sy, cp, -sp * cy
    p0 = pt(-w, -h)
    p1 = pt(w, -h)
    p2 = pt(w, h)
    p3 = pt(-w, h)
    s = mb.surf(mat)
    n = mb._tn((nx1, ny1, nz1))
    s.quad(p0, p1, p2, p3, normal=n, uvs=[(0, 1), (1, 1), (1, 0), (0, 0)],
           colors=(tint, tint, tint, tint))


def add_palm_crown(mb: ModelBuilder, top, height_scale=1.0, n_fronds=14, seed=1):
    rng = np.random.default_rng(seed)
    # coconuts
    for k in range(5):
        a = k / 5.0 * math.tau + rng.uniform(-0.2, 0.2)
        mb.sphere("wood_dark", (top[0] + math.cos(a) * 0.36, top[1] - 0.35 - rng.uniform(0, 0.2), top[2] + math.sin(a) * 0.36),
                  0.2, segs=8, rings=5, color=(0.55, 0.5, 0.3))
    for k in range(n_fronds):
        a = k / n_fronds * math.tau + rng.uniform(-0.16, 0.16)
        up = rng.uniform(-0.12, 0.75)
        length = rng.uniform(3.6, 4.9) * height_scale
        droop = rng.uniform(0.75, 1.15)
        g = rng.uniform(0.88, 1.08)
        add_frond(mb, (top[0] + math.cos(a) * 0.18, top[1] + 0.15, top[2] + math.sin(a) * 0.18),
                  a, up, length, droop, segs=4, tint=(0.95 * g, 1.0 * g, 0.9 * g))


def make_palm(name: str, height: float, lean: float, seed: int, n_fronds=14, lean_dir=0.0):
    mb = ModelBuilder()
    rng = np.random.default_rng(seed)
    segs = 10
    prev = np.array([0.0, 0.0, 0.0])
    base_r = 0.34
    top_r = 0.16
    for i in range(1, segs + 1):
        t = i / segs
        x = math.cos(lean_dir) * lean * (t ** 1.6)
        z = math.sin(lean_dir) * lean * (t ** 1.6)
        y = height * t
        r = base_r + (top_r - base_r) * (t ** 0.7)
        # slight bulge at base
        if i <= 2:
            r *= 1.25
        mb.cylinder("bark", (x, y - height / segs, z), r * 0.94, r, height / segs + 0.05, segs=8,
                    top=False, uv_scale=2.0)
        if i == segs - 1:
            prev = np.array([x, y, z])
    # crown base
    if segs >= 1:
        t = 1.0
        top = np.array([math.cos(lean_dir) * lean, height, math.sin(lean_dir) * lean])
    add_palm_crown(mb, tuple(top), height_scale=min(1.15, max(0.78, height / 11.0)), n_fronds=n_fronds, seed=seed + 1)
    return export_model(OUT / f"{name}.glb", mb, name)


def make_travelers_palm():
    mb = ModelBuilder()
    h = 5.2
    mb.cylinder("bark", (0, 0, 0), 0.42, 0.55, h, segs=10, top=False, uv_scale=2.0)
    # fan of big banana-like leaves at the crown
    for k in range(10):
        a = k / 10.0 * math.pi * 1.7 - 0.35 * math.pi
        yaw = a
        pitch = rnd(0.1, 0.9) if k % 2 == 0 else rnd(-0.15, 0.35)
        length = rnd(3.0, 4.2)
        add_frond(mb, (0, h - 0.15, 0), yaw, pitch, length, 0.35, mat="banana_leaf", segs=3,
                  tint=(0.95, 1.02, 0.9))
    # second smaller fan
    for k in range(5):
        yaw = k / 5.0 * math.tau + 0.4
        add_frond(mb, (0, h - 0.6, 0), yaw, rnd(0.4, 1.0), rnd(2.2, 2.9), 0.45, mat="banana_leaf", segs=3)
    return export_model(OUT / "palm_travelers.glb", mb, "palm_travelers")


def make_tree(name: str, height: float, spread: float, seed: int, flower=None, cards=16):
    mb = ModelBuilder()
    rng = np.random.default_rng(seed)
    trunk_h = height * 0.48
    mb.cylinder("bark", (0, 0, 0), 0.28, 0.46, trunk_h, segs=9, top=False, uv_scale=2.0)
    # main branches
    fork = (0.0, trunk_h * 0.92, 0.0)
    tips = []
    n_br = 5
    for k in range(n_br):
        a = k / n_br * math.tau + rng.uniform(-0.3, 0.3)
        ln = spread * rng.uniform(0.65, 0.95)
        rise = height * rng.uniform(0.22, 0.38)
        ex = math.cos(a) * ln
        ez = math.sin(a) * ln
        ey = trunk_h * 0.9 + rise
        with mb.at(0, fork[1], 0, yaw=0):
            # branch as tilted cylinder along direction
            v = np.array([ex, rise, ez])
            dist = float(np.linalg.norm(v))
            pitch = math.asin(rise / dist)
            yaw = math.atan2(ez, ex)
            # cylinder along +Y; rotate to point along v: use at with roll/pitch? simpler: place tilted via at()
            # build segment by segment along the branch
            prev = np.array(fork, dtype=float)
            for s in range(1, 5):
                t = s / 4.0
                cur = np.array([fork[0] + ex * t, fork[1] + rise * (t ** 0.85), fork[2] + ez * t])
                mid = (prev + cur) * 0.5
                d = cur - prev
                ln2 = float(np.linalg.norm(d))
                # cylinder aligned along d using rotation: yaw around Y then pitch around X
                yw = math.atan2(d[0], d[2])
                pt = math.acos(max(-1.0, min(1.0, d[1] / ln2)))
                with mb.at(mid[0], mid[1], mid[2], yaw=yw, pitch=pt):
                    mb.cylinder("bark", (0, -ln2 * 0.5, 0), 0.09, 0.19, ln2, segs=6, top=False, uv_scale=2.0)
                prev = cur
            tips.append(prev)
    # canopy cards around branch tips + top
    c_y = trunk_h + (height - trunk_h) * 0.55
    tint_base = (1.0, 1.0, 1.0)
    for i in range(cards):
        if i < len(tips) * 2:
            base = tips[i % len(tips)]
            cx = base[0] + rng.uniform(-1.0, 1.0)
            cy = base[1] + rng.uniform(-0.5, 1.1)
            cz = base[2] + rng.uniform(-1.0, 1.0)
        else:
            a = rng.uniform(0, math.tau)
            rr = rng.uniform(0, spread * 0.75)
            cx = math.cos(a) * rr
            cz = math.sin(a) * rr
            cy = c_y + rng.uniform(-height * 0.12, height * 0.2)
        size = rng.uniform(spread * 0.62, spread * 0.95)
        tint = (rng.uniform(0.82, 1.05), rng.uniform(0.88, 1.08), rng.uniform(0.8, 1.0))
        if flower and rng.random() < 0.45:
            tint = flower
        add_leaf_card(mb, (cx, cy, cz), size, rng.uniform(0, math.tau), rng.uniform(-0.9, 0.9), rng.uniform(-0.6, 0.6),
                      tint=tint)
    return export_model(OUT / f"{name}.glb", mb, name)


def make_banana():
    mb = ModelBuilder()
    mb.cylinder("bark", (0, 0, 0), 0.16, 0.24, 2.4, segs=8, color=(0.55, 0.66, 0.36), top=False)
    for k in range(9):
        a = k / 9.0 * math.tau + rnd(-0.2, 0.2)
        add_frond(mb, (0, rnd(1.1, 2.4), 0), a, rnd(0.1, 0.85), rnd(2.0, 3.0), rnd(0.35, 0.6),
                  mat="banana_leaf", segs=3, tint=(0.95, 1.02, 0.9))
    return export_model(OUT / "banana_plant.glb", mb, "banana_plant")


def make_bush(name="bush_a", radius=0.9, height=1.1, seed=31):
    mb = ModelBuilder()
    rng = np.random.default_rng(seed)
    for k in range(8):
        a = k / 8.0 * math.tau
        cx = math.cos(a) * rnd(0.05, radius * 0.55)
        cz = math.sin(a) * rnd(0.05, radius * 0.55)
        cy = height * rnd(0.35, 0.75)
        add_leaf_card(mb, (cx, cy, cz), radius * rnd(1.4, 2.1), a + rnd(-0.4, 0.4), rnd(-0.5, 0.5), 0.0,
                      mat="bush_leaf", tint=(rng.uniform(0.8, 1.05), rng.uniform(0.88, 1.1), rng.uniform(0.8, 1.0)))
    return export_model(OUT / f"{name}.glb", mb, name)


def make_mangrove():
    mb = ModelBuilder()
    rng = np.random.default_rng(41)
    # arching stilt roots
    for k in range(7):
        a = k / 7.0 * math.tau
        r0 = 1.5
        r1 = 0.18
        p0 = np.array([math.cos(a) * r0, -0.05, math.sin(a) * r0])
        p2 = np.array([math.cos(a) * r1, 2.4, math.sin(a) * r1])
        for s in range(5):
            t0, t1 = s / 5.0, (s + 1) / 5.0
            q0 = p0 * (1 - t0) ** 2 + np.array([0, 1.0, 0]) * 2 * t0 * (1 - t0) * 0.5 + p2 * t0 * t0
            q1 = p0 * (1 - t1) ** 2 + np.array([0, 1.0, 0]) * 2 * t1 * (1 - t1) * 0.5 + p2 * t1 * t1
            d = q1 - q0
            ln = float(np.linalg.norm(d))
            yw = math.atan2(d[0], d[2])
            pt = math.acos(max(-1.0, min(1.0, d[1] / ln)))
            with mb.at(q0[0], q0[1], q0[2], yaw=yw, pitch=pt):
                mb.cylinder("wood_dark", (0, 0, 0), 0.06, 0.12, ln, segs=6, top=False)
    mb.cylinder("bark", (0, 2.2, 0), 0.28, 0.42, 2.5, segs=8, top=False)
    for k in range(12):
        a = rng.uniform(0, math.tau)
        rr = rng.uniform(0, 2.4)
        add_leaf_card(mb, (math.cos(a) * rr, rng.uniform(3.8, 5.2), math.sin(a) * rr), rng.uniform(2.4, 3.6),
                      rng.uniform(0, math.tau), rng.uniform(-0.8, 0.8), rng.uniform(-0.5, 0.5),
                      tint=(0.9, rng.uniform(0.95, 1.1), 0.88))
    return export_model(OUT / "mangrove.glb", mb, "mangrove")


def make_fern():
    mb = ModelBuilder()
    for k in range(8):
        a = k / 8.0 * math.tau + rnd(-0.15, 0.15)
        add_frond(mb, (0, 0.1, 0), a, rnd(0.5, 1.0), rnd(1.2, 1.8), 0.55, segs=3)
    return export_model(OUT / "fern_cluster.glb", mb, "fern_cluster")


# --------------------------------------------------------------------------- beach props
def make_umbrella(name="beach_umbrella", r=1.25, h=2.35, red=True):
    mb = ModelBuilder()
    mb.cylinder("wood", (0, 0, 0), 0.035, 0.045, h, segs=6, top=False)
    # canopy: shallow cone from 8 wedges alternating fabric_red / fabric_white
    segs = 10
    apex = (0.0, h + 0.35, 0.0)
    rim = []
    for i in range(segs):
        a = i / segs * math.tau
        rim.append((math.cos(a) * r, h - 0.18, math.sin(a) * r))
    # alternating wedges around the apex
    for i in range(segs):
        j = (i + 1) % segs
        if red:
            mat = "fabric_red" if i % 2 == 0 else "fabric_white"
            col = (0.86, 0.25, 0.2) if i % 2 == 0 else (0.95, 0.93, 0.88)
        else:
            mat = "fabric_blue" if i % 2 == 0 else "fabric_white"
            col = (0.14, 0.38, 0.66) if i % 2 == 0 else (0.93, 0.92, 0.86)
        mb.tri(mat, rim[i], rim[j], apex, color=col)
    return export_model(OUT / f"{name}.glb", mb, name)


def make_lounger():
    mb = ModelBuilder()
    wood = (0.62, 0.45, 0.28)
    cushion = (0.92, 0.9, 0.84)
    # length along z, width x
    for sx in (-0.32, 0.32):
        mb.box("wood", (sx, 0.28, 0.1), (0.08, 0.08, 1.9), color=wood)
        mb.box("wood", (sx, 0.18, -0.75), (0.08, 0.36, 0.08), color=wood)
        mb.box("wood", (sx, 0.18, 0.95), (0.08, 0.36, 0.08), color=wood)
    for z in (-0.65, -0.2, 0.25, 0.7):
        mb.box("wood", (0, 0.32, z), (0.72, 0.06, 0.14), color=wood)
    # flat cushion
    mb.box("fabric_white", (0, 0.42, 0.22), (0.66, 0.09, 1.2), color=cushion, top_mat="fabric_white")
    # raised backrest
    for k in range(4):
        t = k / 3.0
        y = 0.48 + t * 0.68
        z = -0.42 - t * 0.55
        mb.box("fabric_white", (0, y, z), (0.66, 0.09, 0.22), yaw=0.0, color=cushion)
    return export_model(OUT / "sun_lounger.glb", mb, "sun_lounger")


def make_beach_hut():
    mb = ModelBuilder()
    S = 3.2
    # posts
    for sx in (-S / 2, S / 2):
        for sz in (-S / 2, S / 2):
            mb.cylinder("wood", (sx, 0, sz), 0.09, 0.11, 2.5, segs=6, color=(0.5, 0.36, 0.22))
    # half-height bamboo walls
    for sx, yaw in ((S / 2, math.pi / 2), (-S / 2, math.pi / 2)):
        mb.box("bamboo", (sx, 0.9, 0.0), (0.08, 1.8, S), color=(0.68, 0.58, 0.36))
    mb.box("bamboo", (0, 0.9, -S / 2), (S, 1.8, 0.08), color=(0.68, 0.58, 0.36))
    # thatched roof (hipped)
    with mb.at(0, 2.5, 0, yaw=math.pi / 4):
        mb.pyramid_roof("thatch", (0, 0, 0), S * 1.45, S * 1.45, 1.8, color=(0.7, 0.58, 0.34), overhang=0.25)
        mb.pyramid_roof("wood_dark", (0, -0.08, 0), S * 1.42, S * 1.42, 1.75, color=(0.44, 0.34, 0.2), overhang=0.22)
    # deck
    mb.box("wood", (0, 0.12, 0), (S + 0.3, 0.12, S + 0.9), color=(0.56, 0.4, 0.25))
    return export_model(OUT / "beach_hut.glb", mb, "beach_hut")


def _hull(mb: ModelBuilder, length: float, beam: float, depth: float, hull_mat: str, hull_col,
          trim_mat: str, trim_col, deck_mat: str, deck_col, bow_rise=0.45):
    """Simple lofted boat hull; bow at -Z, stern at +Z. Returns top height."""
    stations = [
        (0.00, 0.40, 0.55, -depth * 0.42, 0.00),
        (0.14, 0.48, 0.52, -depth * 0.86, 0.00),
        (0.35, 0.50, 0.50, -depth * 1.00, 0.00),
        (0.62, 0.46, 0.58, -depth * 0.90, 0.02),
        (0.84, 0.30, 0.78, -depth * 0.55, bow_rise * 0.55),
        (1.00, 0.025, 1.02, 0.15, bow_rise),
    ]
    rings = []
    for t, hw_frac, sheer, keel, rise in stations:
        z = length * 0.5 - t * length
        hw = beam * 0.5 * hw_frac
        top = 0.55 + sheer * 0.35 + rise
        # cross-section: gunwale L, chine L, keel, chine R, gunwale R
        sec = [
            np.array([-hw, top, z]),
            np.array([-hw * 0.80, keel * 0.5 + 0.15, z]),
            np.array([0.0, keel + 0.15, z]),
            np.array([hw * 0.80, keel * 0.5 + 0.15, z]),
            np.array([hw, top, z]),
        ]
        rings.append((sec, top, z))
    s = mb.surf(hull_mat)
    st = mb.surf(trim_mat)
    sd = mb.surf(deck_mat)
    for i in range(len(rings) - 1):
        sec0, top0, z0 = rings[i]
        sec1, top1, z1 = rings[i + 1]
        for k, (mat, col, surf) in enumerate(((st, trim_col, None), (hull_mat, hull_col, None), (hull_mat, hull_col, None), (st, trim_col, None))):
            # strip k connects sec[k]-sec[k+1]; bottom strips use trim, sides use hull
            use_trim = k in (0, 3)
            target_mat = trim_mat if use_trim else hull_mat
            target_col = trim_col if use_trim else hull_col
            P = [mb._tp(sec0[k]), mb._tp(sec1[k]), mb._tp(sec1[k + 1]), mb._tp(sec0[k + 1])]
            mb.surf(target_mat).quad(P[0], P[1], P[2], P[3], color=target_col)
        # deck surface across top gunwales
        dp0 = mb._tp(sec0[0]); dp1 = mb._tp(sec0[4]); dp2 = mb._tp(sec1[4]); dp3 = mb._tp(sec1[0])
        mb.surf(deck_mat).quad(dp0, dp1, dp2, dp3, normal=(0, 1, 0), color=deck_col)
    # transom (stern)
    sec, top, z = rings[0]
    P = [mb._tp(p) for p in sec]
    for k in range(len(P) - 1):
        mb.surf(hull_mat).tri(P[0], P[k], P[k + 1], color=hull_col)
    return rings[1][1]


def make_longtail_boat(name="longtail_boat"):
    mb = ModelBuilder()
    L = 7.2
    top = _hull(mb, L, 1.35, 0.85, "wood", (0.45, 0.3, 0.18), "metal_blue", (0.14, 0.4, 0.62),
                "wood", (0.58, 0.43, 0.28))
    # thwarts / benches
    for z in (-1.6, -0.4, 0.8, 1.9):
        mb.box("wood", (0, 0.58, z), (1.05, 0.08, 0.28), color=(0.5, 0.36, 0.22))
    # coloured prow decoration
    mb.cylinder("wood", (0, 0.75, -L / 2 + 0.05), 0.03, 0.06, 1.2, segs=6, color=(0.55, 0.36, 0.2))
    mb.box("fabric_red", (0, 1.7, -L / 2 + 0.02), (0.34, 0.3, 0.05), color=(0.82, 0.2, 0.15))
    mb.sphere("fabric_yellow", (0, 1.92, -L / 2 + 0.02), 0.13, segs=8, rings=5, color=(0.95, 0.78, 0.2))
    # engine on stern
    mb.box("metal_dark", (0, 0.85, L / 2 + 0.18), (0.42, 0.5, 0.5), color=(0.2, 0.22, 0.24))
    mb.box("metal_red", (0, 1.14, L / 2 + 0.18), (0.44, 0.16, 0.52), color=(0.66, 0.18, 0.12))
    with mb.at(0.0, 1.0, L / 2 + 0.35, pitch=0.85):
        mb.cylinder("metal_light", (0, 0, 0), 0.035, 0.045, 2.6, segs=6, color=(0.72, 0.75, 0.78))
    mb.cylinder("metal_light", (0, 0.86, L / 2 + 0.18), 0.03, 0.03, 1.3, segs=6)
    # canopy for tourists (optional but nice)
    for sx in (-0.48, 0.48):
        for z in (-0.6, 1.2):
            mb.cylinder("wood", (sx, 0.62, z), 0.03, 0.035, 1.25, segs=5, color=(0.5, 0.38, 0.24))
    mb.box("thatch", (0, 1.92, 0.3), (1.25, 0.06, 2.3), color=(0.7, 0.58, 0.34))
    return export_model(OUT / f"{name}.glb", mb, name)


def make_speed_boat():
    mb = ModelBuilder()
    L = 6.2
    _hull(mb, L, 1.75, 0.95, "metal_light", (0.88, 0.9, 0.92), "metal_blue", (0.12, 0.35, 0.62),
          "wood", (0.62, 0.58, 0.5), bow_rise=0.3)
    # windshield + seats
    with mb.at(0, 0.8, -0.6, pitch=-0.35):
        mb.box("glass_dark", (0, 0.35, 0), (1.25, 0.65, 0.06), color=(0.12, 0.2, 0.26))
    mb.box("fabric_white", (0, 0.72, 0.2), (1.2, 0.22, 0.6), color=(0.92, 0.9, 0.84))
    mb.box("fabric_blue", (0, 1.0, 0.75), (1.2, 0.55, 0.16), color=(0.16, 0.36, 0.62))
    mb.box("metal_light", (0, 0.75, 0.15), (1.15, 0.1, 0.8), color=(0.82, 0.84, 0.86))
    # outboard
    mb.box("metal_dark", (0, 0.8, L / 2 + 0.2), (0.3, 0.55, 0.34), color=(0.18, 0.2, 0.22))
    with mb.at(0, 0.55, L / 2 + 0.2):
        mb.cylinder("metal_dark", (0, 0, 0), 0.04, 0.05, 0.85, segs=6, color=(0.18, 0.2, 0.22))
    mb.cylinder("metal_light", (0, 0.8, -L / 2 + 0.25), 0.02, 0.025, 0.7, segs=5)
    return export_model(OUT / "speed_boat.glb", mb, "speed_boat")


def make_fishing_boat():
    mb = ModelBuilder()
    L = 11.0
    top = _hull(mb, L, 3.0, 1.6, "wood", (0.42, 0.28, 0.16), "fabric_red", (0.68, 0.2, 0.15),
                "wood", (0.56, 0.4, 0.25), bow_rise=0.9)
    mb.box("fabric_blue", (0, top + 0.04, -0.3), (2.5, 0.1, 2.2), color=(0.14, 0.34, 0.56))
    # cabin
    mb.box("white_wall", (0, top + 1.1, 1.2), (2.3, 2.0, 2.8), color=(0.9, 0.88, 0.82))
    mb.box("roof_metal", (0, top + 2.22, 1.2), (2.6, 0.16, 3.1), color=(0.5, 0.56, 0.62))
    for sx in (-1.16, 1.16):
        mb.box("glass_dark", (sx, top + 1.45, 1.2), (0.05, 0.65, 1.6), color=(0.1, 0.16, 0.2))
    mb.box("glass_dark", (0, top + 1.45, -0.22), (1.4, 0.6, 0.05), color=(0.1, 0.16, 0.2))
    # red/blue stripe on cabin
    mb.box("fabric_red", (0, top + 0.42, 1.2), (2.36, 0.28, 2.86), color=(0.7, 0.17, 0.12))
    # mast + boom
    mb.cylinder("wood", (0, top + 2.2, -1.2), 0.07, 0.11, 6.2, segs=6, color=(0.46, 0.34, 0.22))
    with mb.at(0, top + 2.6, -1.2, roll=math.pi / 2):
        mb.cylinder("wood", (0, 0, 0), 0.05, 0.06, 3.4, segs=5)
    mb.cylinder("metal_light", (0, top + 2.2, 1.9), 0.02, 0.025, 2.4, segs=5)
    # boom rigging
    for sx in (-1.18, 1.18):
        for z in (-0.2, 2.2):
            mb.cylinder("wood", (sx, top, z), 0.05, 0.06, 1.0, segs=5, color=(0.5, 0.36, 0.22))
    # fishing nets / crates on deck
    for k in range(3):
        mb.box("wood", (-0.8 + k * 0.8, top + 0.35, 2.2), (0.6, 0.45, 0.7), color=(0.55, 0.4, 0.24))
    return export_model(OUT / "fishing_boat.glb", mb, "fishing_boat")


# --------------------------------------------------------------------------- street props
def make_street_lamp(name="street_lamp", double=False, h=8.2):
    mb = ModelBuilder()
    mb.cylinder("metal_grey", (0, 0, 0), 0.09, 0.17, 0.7, segs=8, color=(0.3, 0.32, 0.34))
    mb.cylinder("metal_grey", (0, 0.7, 0), 0.06, 0.09, h, segs=8, color=(0.36, 0.38, 0.4))
    sides = (-1, 1) if double else (1,)
    for sd in sides:
        # horizontal arm
        with mb.at(0, h + 0.55, 0, yaw=0, roll=0):
            mb.box("metal_grey", (sd * 0.85, 0, 0), (1.7, 0.09, 0.09), color=(0.36, 0.38, 0.4))
        mb.box("metal_dark", (sd * 1.75, h + 0.62, 0), (0.75, 0.18, 0.34), color=(0.22, 0.24, 0.26))
        mb.box("emissive_warm", (sd * 1.75, h + 0.515, 0), (0.6, 0.05, 0.26), color=(1.0, 0.9, 0.65))
    # small sign/banner bracket
    mb.cylinder("metal_grey", (0, h - 1.2, 0), 0.05, 0.05, 0.9, segs=6, color=(0.36, 0.38, 0.4))
    return export_model(OUT / f"{name}.glb", mb, name)


def make_bench():
    mb = ModelBuilder()
    for z in (-0.18, 0.0, 0.18):
        mb.box("wood", (0, 0.48, z), (1.7, 0.06, 0.14), color=(0.55, 0.38, 0.22))
    for y, z in ((0.66, -0.28), (0.84, -0.31)):
        mb.box("wood", (0, y, z), (1.7, 0.12, 0.05), color=(0.55, 0.38, 0.22))
    for sx in (-0.68, 0.68):
        mb.box("metal_dark", (sx, 0.34, 0.05), (0.08, 0.68, 0.48), color=(0.16, 0.18, 0.2))
        mb.box("metal_dark", (sx, 0.6, -0.3), (0.08, 0.75, 0.08), color=(0.16, 0.18, 0.2))
    return export_model(OUT / "bench.glb", mb, "bench")


def make_bin():
    mb = ModelBuilder()
    mb.cylinder("metal_green", (0, 0, 0), 0.35, 0.3, 0.85, segs=10, color=(0.16, 0.42, 0.3))
    mb.cylinder("metal_dark", (0, 0.85, 0), 0.38, 0.38, 0.08, segs=10, color=(0.18, 0.2, 0.2))
    mb.cylinder("metal_dark", (0, 0.93, 0), 0.12, 0.24, 0.16, segs=10, color=(0.18, 0.2, 0.2))
    return export_model(OUT / "bin.glb", mb, "bin")


def make_sign(name="road_sign_round", kind="round"):
    mb = ModelBuilder()
    mb.cylinder("metal_light", (0, 0, 0), 0.035, 0.04, 2.6, segs=6, color=(0.72, 0.75, 0.78))
    if kind == "round":
        mb.cylinder("sign_red", (0, 2.3, 0.02), 0.36, 0.36, 0.04, segs=20, color=(0.8, 0.14, 0.1))
        mb.cylinder("sign_white", (0, 2.32, 0.035), 0.27, 0.27, 0.05, segs=20, color=(0.94, 0.93, 0.9))
    elif kind == "info":
        mb.box("wood_dark", (0, 2.1, 0), (0.08, 1.2, 0.08), color=(0.42, 0.32, 0.2))
        mb.box("wood", (0, 2.55, 0.06), (1.5, 0.85, 0.06), color=(0.66, 0.46, 0.26))
        mb.box("sign_white", (0, 2.6, 0.1), (1.28, 0.55, 0.02), color=(0.94, 0.92, 0.86))
    elif kind == "street":
        mb.box("sign_blue", (0, 2.55, 0.05), (1.1, 0.28, 0.04), color=(0.14, 0.36, 0.64))
    return export_model(OUT / f"{name}.glb", mb, name)


def make_traffic_light():
    mb = ModelBuilder()
    mb.cylinder("metal_dark", (0, 0, 0), 0.07, 0.1, 5.2, segs=8, color=(0.24, 0.26, 0.28))
    mb.box("metal_dark", (0.35, 5.2, 0), (0.7, 0.08, 0.08), color=(0.24, 0.26, 0.28))
    mb.box("metal_dark", (0.68, 4.65, 0), (0.3, 0.95, 0.32), color=(0.12, 0.14, 0.16))
    for k, (mat, col) in enumerate((("emissive_red", (1.0, 0.2, 0.15)), ("emissive_warm", (0.45, 0.32, 0.1)), ("emissive_green", (0.18, 0.55, 0.25)))):
        mb.sphere(mat, (0.68, 4.95 - k * 0.3, 0.17), 0.1, segs=10, rings=6, color=col)
    return export_model(OUT / "traffic_light.glb", mb, "traffic_light")


def make_market_stall():
    mb = ModelBuilder()
    # posts
    for sx in (-1.5, 1.5):
        for sz in (-1.1, 1.1):
            mb.cylinder("wood", (sx, 0, sz), 0.04, 0.05, 2.3, segs=5, color=(0.5, 0.38, 0.24))
    # striped tarp roof (slightly sloped)
    mb.box("awning_stripes", (0, 2.42, 0), (3.4, 0.05, 2.6), color=(0.92, 0.88, 0.8))
    mb.box("fabric_blue", (-1.72, 1.95, 0), (0.04, 0.9, 2.6), color=(0.14, 0.36, 0.64))
    # table with goods
    mb.box("wood", (0, 0.85, 0.5), (2.7, 0.08, 1.0), color=(0.56, 0.4, 0.25))
    for sx in (-1.2, 1.2):
        for sz in (0.1, 0.9):
            mb.box("wood_dark", (sx, 0.42, sz), (0.08, 0.84, 0.08), color=(0.32, 0.22, 0.14))
    cols = ["fabric_red", "fabric_yellow", "fabric_green", "fabric_blue", "container_orange", "fabric_white"]
    rng = np.random.default_rng(901)
    for k in range(8):
        cx = -1.15 + k * 0.33
        mat = cols[k % len(cols)]
        sz = rng.uniform(0.22, 0.32)
        mb.box(mat, (cx, 0.9 + sz * 0.5, 0.5 + rng.uniform(-0.2, 0.2)), (0.28, sz, 0.35), color=(0.85, 0.8, 0.7))
    # hanging goods / lanterns
    for k in range(3):
        mb.sphere("emissive_warm" if k == 1 else "fabric_red", (-1.1 + k * 1.1, 2.15, 1.18), 0.13, segs=8, rings=5,
                  color=(1.0, 0.78, 0.45) if k == 1 else (0.82, 0.22, 0.16))
    # crates on the side
    mb.box("wood", (-1.9, 0.3, -0.4), (0.55, 0.6, 0.6), color=(0.56, 0.42, 0.26))
    return export_model(OUT / "market_stall.glb", mb, "market_stall")


def make_flag_pole():
    mb = ModelBuilder()
    mb.cylinder("metal_light", (0, 0, 0), 0.07, 0.15, 10.0, segs=8, color=(0.78, 0.8, 0.82))
    mb.sphere("gold", (0, 10.05, 0), 0.13, segs=8, rings=5, color=(1.0, 0.76, 0.25))
    # wavy flag made of vertical strips
    fx0, fy0, fh = 0.12, 6.9, 2.7
    strips = 8
    fw = 4.4
    s = mb.surf("flag")
    for i in range(strips):
        u0, u1 = i / strips, (i + 1) / strips
        x0, x1 = fx0 + u0 * fw, fx0 + u1 * fw
        z0 = math.sin(u0 * 7.0) * 0.22
        z1 = math.sin(u1 * 7.0) * 0.22
        p0 = mb._tp((x0, fy0, z0))
        p1 = mb._tp((x1, fy0, z1))
        p2 = mb._tp((x1, fy0 + fh, z1 * 0.8))
        p3 = mb._tp((x0, fy0 + fh, z0 * 0.8))
        s.quad(p0, p1, p2, p3, normal=mb._tn((0, 0, -1)), uvs=[(u0, 1), (u1, 1), (u1, 0), (u0, 0)],
               color=(1.0, 1.0, 1.0))
    return export_model(OUT / "flag_pole.glb", mb, "flag_pole")


def make_surfboard():
    mb = ModelBuilder()
    # elongated flattened ellipsoid board, standing upright, tilted
    with mb.at(0, 0, 0, pitch=0.35, roll=0.35):
        mb.sphere("fabric_yellow", (0, 1.1, 0), 0.28, segs=10, rings=8, yscale=4.2, color=(0.94, 0.76, 0.22))
        with mb.at(0, 0, 0):
            mb.box("fabric_blue", (0, 1.1, 0), (0.12, 2.0, 0.4), color=(0.14, 0.4, 0.62))
    return export_model(OUT / "surfboard.glb", mb, "surfboard")


def make_bollard():
    mb = ModelBuilder()
    mb.cylinder("concrete", (0, 0, 0), 0.13, 0.16, 0.85, segs=8, color=(0.7, 0.68, 0.62))
    mb.sphere("concrete", (0, 0.85, 0), 0.15, segs=8, rings=5, color=(0.7, 0.68, 0.62))
    mb.cylinder("fabric_red", (0, 0.6, 0), 0.17, 0.17, 0.1, segs=8, color=(0.78, 0.2, 0.15))
    return export_model(OUT / "bollard.glb", mb, "bollard")


def make_beach_sign():
    mb = ModelBuilder()
    for sx in (-0.85, 0.85):
        mb.cylinder("wood", (sx, 0, 0), 0.07, 0.09, 2.9, segs=6, color=(0.48, 0.35, 0.22))
    mb.box("wood_dark", (0, 2.55, 0), (2.1, 0.9, 0.1), color=(0.36, 0.26, 0.16))
    mb.box("wood", (0, 2.55, 0.07), (1.9, 0.72, 0.06), color=(0.72, 0.55, 0.32))
    with mb.at(0, 3.45, 0, yaw=math.pi / 4):
        mb.pyramid_roof("thatch", (0, 0, 0), 1.7, 1.7, 0.65, color=(0.68, 0.54, 0.3), overhang=0.25)
    return export_model(OUT / "beach_sign.glb", mb, "beach_sign")


def make_palm_hut_bundle():
    mb = ModelBuilder()
    # a small round thatched sala / shelter
    for k in range(6):
        a = k / 6.0 * math.tau
        mb.cylinder("wood", (math.cos(a) * 2.2, 0, math.sin(a) * 2.2), 0.09, 0.11, 2.7, segs=6, color=(0.5, 0.37, 0.23))
    mb.cylinder("thatch", (0, 2.7, 0), 0.25, 3.5, 2.0, segs=12, color=(0.68, 0.56, 0.34), top=False)
    mb.cylinder("wood", (0, 0.1, 0), 2.5, 2.5, 0.14, segs=14, color=(0.56, 0.42, 0.27))
    return export_model(OUT / "sala_shelter.glb", mb, "sala_shelter")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    stats = []
    stats.append(make_palm("palm_coconut_a", 10.5, 1.4, 11, n_fronds=15, lean_dir=0.6))
    stats.append(make_palm("palm_coconut_b", 8.2, 2.2, 12, n_fronds=13, lean_dir=2.1))
    stats.append(make_palm("palm_coconut_c", 12.5, 0.8, 13, n_fronds=16, lean_dir=4.0))
    stats.append(make_travelers_palm())
    stats.append(make_tree("tree_tropical_a", 9.5, 4.6, 21, cards=18))
    stats.append(make_tree("tree_tropical_b", 6.8, 3.4, 22, flower=(1.05, 0.62, 0.62), cards=14))
    stats.append(make_tree("tree_tropical_c", 7.8, 3.9, 23, flower=(1.05, 0.82, 0.45), cards=15))
    stats.append(make_banana())
    stats.append(make_bush("bush_a", 0.95, 1.15, 31))
    stats.append(make_bush("bush_b", 0.75, 0.9, 32))
    stats.append(make_mangrove())
    stats.append(make_fern())
    stats.append(make_umbrella("beach_umbrella", 1.3, 2.4, True))
    stats.append(make_umbrella("beach_umbrella_blue", 1.15, 2.2, False))
    stats.append(make_lounger())
    stats.append(make_beach_hut())
    stats.append(make_longtail_boat())
    stats.append(make_speed_boat())
    stats.append(make_fishing_boat())
    stats.append(make_street_lamp("street_lamp", False))
    stats.append(make_street_lamp("street_lamp_double", True))
    stats.append(make_bench())
    stats.append(make_bin())
    stats.append(make_sign("road_sign_round", "round"))
    stats.append(make_sign("info_sign", "info"))
    stats.append(make_traffic_light())
    stats.append(make_market_stall())
    stats.append(make_flag_pole())
    stats.append(make_surfboard())
    stats.append(make_bollard())
    stats.append(make_beach_sign())
    stats.append(make_palm_hut_bundle())
    tot = sum(s["tris"] for s in stats)
    print(f"[props] {len(stats)} GLB models, {tot} triangles, {sum(s['bytes'] for s in stats)/1e6:.2f} MB")
    for s in stats:
        print(f"  {Path(s['path']).name:24s} tris={s['tris']:6d} bytes={s['bytes']}")


if __name__ == "__main__":
    main()
