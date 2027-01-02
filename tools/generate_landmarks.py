#!/usr/bin/env python3
"""Generate hero landmark .glb models for GTA Map: Kampong Som.

Each landmark listed in assets/map/landmarks.json ("type") has a detailed GLB
model built here from Sihanoukville's real landmarks.
Output: assets/models/landmarks/<type>.glb
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from glb_writer import ModelBuilder, export_model

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/models/landmarks"
R = np.random.default_rng(4242)


def rnd(a=0.0, b=1.0):
    return float(R.uniform(a, b))


# --------------------------------------------------------------------------- shared helpers
def plaza(mb: ModelBuilder, r: float, steps=2, col1=(0.62, 0.59, 0.52), col2=(0.78, 0.74, 0.66)):
    y = 0.0
    for i in range(steps):
        rr = r * (1.0 - i * 0.18)
        h = 0.32
        mb.cylinder("concrete" if i % 2 == 0 else "marble", (0, y, 0), rr, rr + 0.25, h, segs=28,
                    color=col1 if i % 2 == 0 else col2)
        y += h
    return y


def gold_spire(mb: ModelBuilder, base, height: float, r: float = 0.45, tiers=4):
    bx, by, bz = base
    y = by
    for i in range(tiers):
        h = height / tiers * (1.0 - i * 0.12)
        rr = r * (1.0 - i * 0.2)
        mb.cylinder("gold", (bx, y, bz), rr * 0.62, rr, h, segs=8, color=(1.0, 0.8, 0.34))
        mb.cylinder("gold_dark", (bx, y + h, bz), rr * 0.9, rr * 0.7, 0.14, segs=8, color=(0.8, 0.56, 0.18))
        y += h + 0.1
    mb.sphere("gold", (bx, y + 0.28, bz), r * 0.36, segs=8, rings=5, color=(1.0, 0.82, 0.36))
    mb.cone("gold", (bx, y + 0.45, bz), r * 0.22, height * 0.22, segs=8, color=(1.0, 0.82, 0.36))


def khmer_roof(mb: ModelBuilder, center, width, depth, height, yaw=0.0, ridge=0.0, tile_col=None,
               finials=True):
    cx, cy, cz = center
    col = tile_col or (1.0, 1.0, 1.0)
    mb.pyramid_roof("temple_roof", (cx, cy, cz), width, depth, height, yaw=yaw, overhang=0.75, color=col,
                    ridge=ridge)
    # decorative eave trim
    mb.box("gold_dark", (cx, cy + 0.05, cz), (width * 0.98, 0.16, depth * 0.98), yaw=yaw, color=(0.8, 0.58, 0.2))
    if finials:
        c, s = math.cos(yaw), math.sin(yaw)
        corners = []
        for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            x, z = sx * width * 0.5, sz * depth * 0.5
            corners.append((cx + x * c + z * s, cy, cz - x * s + z * c))
            # upward curled eave horn (simplified)
            mb.cone("gold", (corners[-1][0], corners[-1][1] + 0.1, corners[-1][2]), 0.14, 0.75, segs=6,
                    color=(1.0, 0.78, 0.3))
        if ridge > 0.01:
            for sx in (-1, 1):
                x = sx * ridge * 0.5
                px = cx + x * c
                pz = cz - x * s
                mb.cone("gold", (px, cy + height - 0.1, pz), 0.2, 1.5, segs=7, color=(1.0, 0.8, 0.34))
        mb.cylinder("gold", (cx, cy + height - 0.15, cz), 0.06, 0.3, height * 0.55, segs=8, color=(1.0, 0.8, 0.34))
        mb.sphere("gold", (cx, cy + height + height * 0.42, cz), 0.26, segs=8, rings=5, color=(1.0, 0.82, 0.36))


def naga_rail(mb: ModelBuilder, start, end, y_base, height=1.0, mat="laterite"):
    """Low balustrade with a naga head at the end (used on temple stairs)."""
    sx, sz = start
    ex, ez = end
    dx, dz = ex - sx, ez - sz
    ln = math.hypot(dx, dz)
    if ln < 0.1:
        return
    yaw = math.atan2(dx, dz)
    with mb.at((sx + ex) * 0.5, y_base, (sz + ez) * 0.5, yaw=yaw):
        mb.box(mat, (0, height * 0.5, 0), (0.35, height, ln), color=(0.56, 0.3, 0.22))
        mb.box("gold", (0, height + 0.04, 0), (0.42, 0.1, ln), color=(1.0, 0.78, 0.3))
        # naga head at end
        mb.sphere("gold", (0, height + 0.45, -ln * 0.5 + 0.2), 0.36, segs=10, rings=6, color=(1.0, 0.8, 0.32), yscale=1.2)
        for k in range(5):
            a = (-0.9 + k * 0.45)
            mb.cone("gold", (math.sin(a) * 0.28, height + 0.72, -ln * 0.5 + 0.1), 0.09, 0.62, segs=6, color=(1.0, 0.82, 0.36))
        mb.box("sign_red", (0, height + 0.36, -ln * 0.5 - 0.1), (0.24, 0.1, 0.14), color=(0.7, 0.15, 0.1))


def lotus_pedestal(mb: ModelBuilder, y, w, h, col=(0.82, 0.75, 0.6)):
    mb.box("marble", (0, y + h * 0.5, 0), (w * 1.15, h * 0.42, w * 1.15), color=col)
    mb.box("marble", (0, y + h * 0.7, 0), (w, h * 0.25, w), color=(col[0] * 0.94, col[1] * 0.94, col[2] * 0.94))
    mb.box("gold_dark", (0, y + h * 0.88, 0), (w * 1.06, h * 0.08, w * 1.06), color=(0.85, 0.64, 0.24))
    return y + h


def build_lion(mb: ModelBuilder, x=0.0, y=0.0, z=0.0, yaw=0.0, scale=1.0, mat="gold", pedestal_h=0.0,
               pedestal_w=1.5):
    """Stylised Khmer golden lion, standing, facing -Z, gold material."""
    gcol = (1.0, 0.78, 0.32) if mat == "gold" else (0.64, 0.58, 0.5)
    dcol = (0.82, 0.58, 0.2) if mat == "gold" else (0.52, 0.48, 0.42)
    with mb.at(x, y, z, yaw=yaw):
        if pedestal_h > 0:
            lotus_pedestal(mb, 0, pedestal_w, pedestal_h)
            with mb.at(0, pedestal_h, 0, scale=scale):
                _lion_body(mb, mat, gcol, dcol)
        else:
            with mb.at(0, 0, 0, scale=scale):
                _lion_body(mb, mat, gcol, dcol)


def _lion_body(mb: ModelBuilder, mat, gcol, dcol):
    # body
    mb.sphere(mat, (0, 1.12, 0.18), 0.62, segs=14, rings=9, color=gcol, yscale=0.95)
    mb.sphere(mat, (0, 1.3, -0.42), 0.52, segs=14, rings=8, color=gcol)
    mb.sphere(mat, (0, 1.02, 0.72), 0.55, segs=14, rings=8, color=gcol)
    # mane (layered lobes around head)
    mb.sphere(mat, (0, 1.58, -0.66), 0.64, segs=14, rings=9, color=dcol, yscale=1.05)
    for k in range(10):
        a = k / 10.0 * math.tau
        rr = 0.56
        mb.sphere(mat, (math.cos(a) * rr, 1.58 + math.sin(a) * rr, -0.7), 0.25, segs=9, rings=6,
                  color=gcol)
    # head
    mb.sphere(mat, (0, 1.68, -1.02), 0.4, segs=14, rings=8, color=gcol)
    mb.sphere(mat, (0, 1.56, -1.3), 0.24, segs=10, rings=6, color=gcol, yscale=0.8)
    mb.box(mat, (0, 1.55, -1.44), (0.28, 0.18, 0.24), color=dcol)
    mb.sphere("gold_dark" if mat == "gold" else "dark_stone", (0, 1.63, -1.56), 0.07, segs=8, rings=5, color=dcol)
    mb.box("dark_stone", (0, 1.43, -1.47), (0.22, 0.05, 0.18), color=(0.12, 0.1, 0.08))
    for sx in (-1, 1):
        mb.sphere(mat, (sx * 0.25, 2.0, -1.0), 0.15, segs=8, rings=5, color=gcol)  # ears
        mb.sphere("dark_stone", (sx * 0.15, 1.78, -1.37), 0.045, segs=7, rings=4, color=(0.1, 0.08, 0.06))
        # fangs
        mb.cone("white_wall", (sx * 0.11, 1.36, -1.58), 0.03, 0.12, segs=5, color=(0.95, 0.93, 0.86))
    # front legs
    for sx in (-1, 1):
        mb.cylinder(mat, (sx * 0.3, 0.12, -0.5), 0.14, 0.18, 1.05, segs=10, color=gcol)
        mb.sphere(mat, (sx * 0.3, 0.16, -0.64), 0.2, segs=10, rings=6, color=dcol, yscale=0.75)
        # claws
        for cx in (-0.08, 0.0, 0.08):
            mb.cone("white_wall", (sx * 0.3 + cx, 0.1, -0.82), 0.035, 0.14, segs=5, color=(0.94, 0.92, 0.85))
    # hind legs (crouched)
    for sx in (-1, 1):
        mb.sphere(mat, (sx * 0.43, 0.82, 0.72), 0.38, segs=12, rings=7, color=gcol)
        mb.cylinder(mat, (sx * 0.43, 0.1, 0.7), 0.14, 0.17, 0.72, segs=9, color=gcol)
        mb.sphere(mat, (sx * 0.43, 0.15, 0.45), 0.2, segs=10, rings=6, color=dcol, yscale=0.75)
    # tail
    pts_t = [(0, 1.2, 1.2), (0.12, 1.55, 1.5), (0.1, 1.95, 1.5), (0.0, 2.2, 1.35)]
    for i in range(len(pts_t) - 1):
        a, b = np.array(pts_t[i]), np.array(pts_t[i + 1])
        d = b - a
        ln = float(np.linalg.norm(d))
        yw = math.atan2(d[0], d[2])
        pt = math.acos(max(-1.0, min(1.0, d[1] / ln)))
        with mb.at(a[0], a[1], a[2], yaw=yw, pitch=pt):
            mb.cylinder(mat, (0, 0, 0), 0.08, 0.11, ln, segs=8, color=gcol)
    mb.sphere(mat, (0, 2.26, 1.32), 0.18, segs=9, rings=6, color=dcol)


def make_golden_lions(double=True):
    mb = ModelBuilder()
    top = 1.25
    mb.cylinder("concrete", (0, 0, 0), 6.0, 6.3, 0.45, segs=32, color=(0.68, 0.65, 0.58))
    mb.cylinder("marble", (0, 0.45, 0), 5.2, 5.3, 0.35, segs=32, color=(0.8, 0.77, 0.7))
    mb.cylinder("laterite", (0, 0.8, 0), 4.4, 4.5, 0.45, segs=32, color=(0.56, 0.3, 0.22))
    mb.cylinder("green_wall", (0, 0.45, 0), 5.65, 5.65, 0.22, segs=32, color=(0.28, 0.46, 0.26))
    # flower beds around plinth
    for k in range(8):
        a = k / 8.0 * math.tau + 0.4
        mb.sphere("fabric_red" if k % 2 == 0 else "fabric_yellow", (math.cos(a) * 5.65, 0.72, math.sin(a) * 5.65),
                  0.32, segs=8, rings=5, color=(0.82, 0.24, 0.2) if k % 2 == 0 else (0.94, 0.78, 0.25), yscale=0.7)
    # central shared pedestal
    mb.box("marble", (0, top + 0.85, 0), (3.6, 1.7, 4.6), color=(0.82, 0.78, 0.7))
    mb.box("sandstone", (0, top + 0.12, 0), (4.4, 0.35, 5.4), color=(0.7, 0.62, 0.48))
    mb.box("marble", (0, top + 1.78, 0), (4.0, 0.18, 5.0), color=(0.86, 0.82, 0.74))
    if double:
        build_lion(mb, -1.55, top, 0.0, yaw=-math.pi / 2, scale=1.5, pedestal_h=0.15, pedestal_w=1.9)
        build_lion(mb, 1.55, top, 0.0, yaw=math.pi / 2, scale=1.5, pedestal_h=0.15, pedestal_w=1.9)
        # golden ball between them (Khmer lion ball motif)
        mb.sphere("gold", (0, top + 0.72, 0.0), 0.6, segs=14, rings=8, color=(1.0, 0.8, 0.32))
    else:
        build_lion(mb, 0.0, top, 0.0, yaw=0.0, scale=1.35, pedestal_h=0.3, pedestal_w=2.0)
        mb.sphere("gold", (0, top + 0.42, -0.6), 0.38, segs=14, rings=8, color=(1.0, 0.8, 0.32))
        gold_spire(mb, (0, top + 2.05, 0.4), 2.2, 0.22)
    # 4 ornamental lamp posts
    for k in range(4):
        a = math.pi * 0.25 + k * math.pi * 0.5
        px, pz = math.cos(a) * 4.6, math.sin(a) * 4.6
        mb.cylinder("metal_dark", (px, 1.25, pz), 0.07, 0.12, 3.4, segs=8, color=(0.2, 0.22, 0.24))
        mb.sphere("emissive_warm", (px, 4.75, pz), 0.24, segs=10, rings=6, color=(1.0, 0.88, 0.6))
        mb.cone("metal_dark", (px, 4.9, pz), 0.3, 0.35, segs=8, color=(0.2, 0.22, 0.24))
    return export_model(OUT / ("golden_lions.glb" if double else "golden_lion_one.glb"), mb,
                        "golden_lions" if double else "golden_lion_one")


def make_dragon():
    mb = ModelBuilder()
    mb.cylinder("concrete", (0, 0, 0), 5.5, 5.8, 0.5, segs=28, color=(0.66, 0.63, 0.56))
    mb.cylinder("water_pool", (0, 0.5, 0), 4.4, 4.4, 0.18, segs=28, color=(0.14, 0.5, 0.58))
    mb.cylinder("laterite", (0, 0.5, 0), 1.7, 2.1, 1.3, segs=16, color=(0.54, 0.28, 0.2))
    # coiled naga body (stacked torus rings) rising to a hooded head
    cols = [(0.16, 0.48, 0.3), (0.82, 0.62, 0.2)]
    for k in range(4):
        r = 3.1 - k * 0.55
        y = 1.0 + k * 0.85
        mb.torus("metal_green" if k % 2 == 0 else "gold_dark", (0, y, 0), r, 0.42 - k * 0.04, segs=24, sides=9,
                 color=cols[k % 2], yscale=0.75)
    # rising neck
    mb.cylinder("metal_green", (0, 3.8, 0.3), 0.5, 0.68, 2.6, segs=12, color=(0.16, 0.48, 0.3))
    # hood with 5 naga heads
    mb.sphere("gold", (0, 6.6, 0.0), 1.35, segs=16, rings=9, color=(0.86, 0.66, 0.24), yscale=1.25)
    for k in range(5):
        a = -0.72 + k * 0.36
        hx = math.sin(a) * 1.15
        hz = -math.cos(a) * 1.15
        with mb.at(hx, 6.7 + (0.25 if k != 2 else 0.55), hz, yaw=a, scale=1.0 if k == 2 else 0.8):
            mb.sphere("gold", (0, 0, 0), 0.42, segs=10, rings=6, color=(0.92, 0.72, 0.28), yscale=1.15)
            mb.box("gold", (0, -0.1, -0.46), (0.32, 0.2, 0.4), color=(0.86, 0.66, 0.24))
            mb.cone("gold", (0, 0.45, 0.05), 0.15, 0.72, segs=6, color=(1.0, 0.82, 0.34))
            mb.cone("gold", (0, 0.35, 0.25), 0.12, 0.5, segs=6, color=(1.0, 0.82, 0.34))
            for sx in (-0.16, 0.16):
                mb.sphere("sign_red", (sx, 0.08, -0.33), 0.065, segs=6, rings=4, color=(0.85, 0.16, 0.1))
    gold_spire(mb, (0, 7.9, 0.15), 2.2, 0.24)
    return export_model(OUT / "dragon.glb", mb, "dragon")


# --------------------------------------------------------------------------- beach
def make_beach():
    mb = ModelBuilder()
    # paved small entrance pad
    mb.box("sidewalk", (0, 0.12, 0), (8.0, 0.24, 4.5), color=(0.66, 0.63, 0.57))
    # sign posts
    for sx in (-1.55, 1.55):
        mb.cylinder("wood", (sx, 0.24, 0), 0.11, 0.14, 3.2, segs=8, color=(0.46, 0.34, 0.22))
    mb.box("wood_dark", (0, 2.95, 0), (3.5, 1.25, 0.16), color=(0.34, 0.25, 0.16))
    mb.box("wood", (0, 2.95, -0.11), (3.2, 1.0, 0.08), color=(0.74, 0.56, 0.33))
    # decorative gold trim + wave motifs
    for k in range(3):
        mb.box("fabric_blue" if k % 2 == 0 else "gold", (0, 2.62 + k * 0.33, -0.16), (2.7 - k * 0.35, 0.06, 0.03),
               color=(0.14, 0.42, 0.64) if k % 2 == 0 else (0.95, 0.76, 0.28))
    # thatched roof over the sign
    with mb.at(0, 3.72, 0, yaw=math.pi / 4):
        mb.pyramid_roof("thatch", (0, 0, 0), 4.3, 2.5, 1.0, color=(0.68, 0.55, 0.32), overhang=0.35)
        mb.pyramid_roof("wood_dark", (0, -0.06, 0), 4.25, 2.45, 0.95, color=(0.44, 0.34, 0.2), overhang=0.33)
    # surfboards leaning on the sign
    for sx, col, mat in ((-2.6, (0.94, 0.76, 0.22), "fabric_yellow"), (2.65, (0.14, 0.44, 0.66), "fabric_blue")):
        with mb.at(sx, 0.25, 0.3, roll=0.18, pitch=-0.12):
            mb.sphere(mat, (0, 1.05, 0), 0.3, segs=12, rings=8, color=col, yscale=3.7)
            mb.box("fabric_white", (0, 1.05, -0.11), (0.07, 1.7, 0.02), color=(0.94, 0.92, 0.86))
    # floral pots & bench
    for sx in (-3.4, 3.4):
        mb.cylinder("concrete", (sx, 0.24, 0.9), 0.36, 0.28, 0.7, segs=10, color=(0.64, 0.62, 0.56))
        mb.sphere("green_wall", (sx, 1.05, 0.9), 0.42, segs=10, rings=6, color=(0.26, 0.46, 0.24), yscale=0.9)
        for k in range(3):
            mb.sphere("fabric_red" if k % 2 == 0 else "fabric_yellow",
                      (sx + math.cos(k * 2.1) * 0.26, 1.3 + k * 0.08, 0.9 + math.sin(k * 2.1) * 0.26), 0.13,
                      segs=7, rings=4, color=(0.86, 0.26, 0.22) if k % 2 == 0 else (0.95, 0.8, 0.28))
    # two decorative palms
    from generate_props import add_palm_crown
    for sx in (-4.0, 4.1):
        mb.cylinder("bark", (sx, 0.24, 1.9), 0.2, 0.28, 5.2, segs=8, uv_scale=2.0)
        add_palm_crown(mb, (sx, 5.44, 1.9), height_scale=0.72, n_fronds=11, seed=91 + int(sx))
    return export_model(OUT / "beach.glb", mb, "beach")


# --------------------------------------------------------------------------- waterfall
def make_waterfall():
    mb = ModelBuilder()
    rng = np.random.default_rng(501)
    # river pool
    mb.cylinder("rock", (0, 0.02, 0.5), 11.5, 12.5, 0.35, segs=24, color=(0.38, 0.36, 0.32))
    mb.cylinder("water_pool", (0, 0.28, 0.5), 9.6, 9.8, 0.18, segs=28, color=(0.15, 0.55, 0.6))
    # stream flowing out
    mb.box("water_pool", (0, 0.3, 12.5), (7.5, 0.1, 16.0), color=(0.16, 0.52, 0.58))
    # cliff wall built from stacked rock masses
    for level in range(4):
        y = 0.5 + level * 2.7
        for k in range(6):
            x = -11.0 + k * 4.4 + rng.uniform(-0.8, 0.8)
            z = 5.5 + level * 0.9 + rng.uniform(-0.7, 0.9)
            sx = rng.uniform(3.2, 5.4)
            sy = rng.uniform(2.8, 4.2)
            sz = rng.uniform(2.8, 4.4)
            col = (rng.uniform(0.42, 0.58), rng.uniform(0.38, 0.5), rng.uniform(0.32, 0.42))
            mb.sphere("rock", (x, y + rng.uniform(-0.3, 0.5), z), 1.0, segs=10, rings=6, color=col,
                      yscale=sy / 2.2)
            with mb.at(x, y - 0.4, z, yaw=rng.uniform(0, 1.5), scale=1.0):
                mb.box("rock", (0, 0.8, 0), (sx * 0.9, sy * 0.9, sz * 0.8), color=col)
    # side cliffs / boulders
    for k in range(14):
        a = rng.uniform(0, math.tau)
        if a < 1.9:
            continue
        r = rng.uniform(8.5, 15.0)
        x = math.cos(a) * r
        z = math.sin(a) * r * 0.75 + 3.0
        if z < 1.0:
            continue
        s = rng.uniform(0.7, 2.0)
        mb.sphere("rock", (x, 0.4 + s * 0.45, z), s, segs=10, rings=6,
                  color=(rng.uniform(0.4, 0.56), rng.uniform(0.37, 0.48), rng.uniform(0.3, 0.4)), yscale=0.8)
    # waterfall ribbons from cliff top to pool
    for cx, top_y, width in ((-2.9, 10.6, 1.4), (0.2, 11.6, 2.3), (3.0, 10.2, 1.5)):
        segs = 10
        s = mb.surf("waterfall")
        for i in range(segs):
            t0, t1 = i / segs, (i + 1) / segs
            y0 = top_y + (0.9 - top_y) * t0
            y1 = top_y + (0.9 - top_y) * t1
            z0 = 3.2 - 2.5 * (t0 ** 0.6)
            z1 = 3.2 - 2.5 * (t1 ** 0.6)
            w0 = width * (0.72 + 0.35 * t0)
            w1 = width * (0.72 + 0.35 * t1)
            p0 = mb._tp((cx - w0, y0, z0)); p1 = mb._tp((cx + w0, y0, z0))
            p2 = mb._tp((cx + w1, y1, z1)); p3 = mb._tp((cx - w1, y1, z1))
            c = (0.82, 0.92, 0.95, 1.0)
            s.quad(p0, p1, p2, p3, normal=mb._tn((0, 0, -1)), color=c)
        # mist / foam at base
        for k in range(3):
            mb.sphere("waterfall", (cx + rng.uniform(-1, 1), 0.9 + rng.uniform(0, 0.5), -1.5 + rng.uniform(-0.4, 0.6)),
                      rng.uniform(0.9, 1.5), segs=10, rings=6, color=(0.86, 0.94, 0.97), yscale=0.45)
    # top river above the falls
    mb.box("water_inland", (0.2, 11.55, 5.2), (9.0, 0.12, 6.0), color=(0.18, 0.5, 0.56))
    # trees on cliff top
    for k in range(7):
        tx = -10.0 + k * 3.3 + rng.uniform(-0.8, 0.8)
        tz = 8.5 + rng.uniform(-1.0, 1.5)
        ty = 10.8
        mb.cylinder("bark", (tx, ty, tz), 0.16, 0.24, 2.2, segs=6, uv_scale=2.0)
        for j in range(4):
            a = rng.uniform(0, math.tau)
            from generate_props import add_leaf_card
            add_leaf_card(mb, (tx + math.cos(a) * 0.6, ty + 2.6 + rng.uniform(0, 0.8), tz + math.sin(a) * 0.6),
                          rng.uniform(2.4, 3.2), a, rng.uniform(-0.6, 0.6), 0.0,
                          tint=(rng.uniform(0.8, 1.0), rng.uniform(0.9, 1.08), 0.85))
    # wooden viewing deck & path
    mb.box("wood", (0, 0.75, -7.5), (9.0, 0.22, 3.4), color=(0.56, 0.4, 0.25))
    for k in range(5):
        px = -4.0 + k * 2.0
        for pz in (-6.2, -8.8):
            mb.cylinder("wood_dark", (px, -0.6, pz), 0.12, 0.14, 1.4, segs=6, color=(0.34, 0.24, 0.15))
    for px in (-4.2, 4.2):
        mb.box("wood_dark", (px, 1.35, -8.9), (0.12, 0.9, 0.12), color=(0.36, 0.26, 0.16))
    mb.box("wood_dark", (0, 1.8, -8.9), (8.6, 0.1, 0.12), color=(0.36, 0.26, 0.16))
    mb.box("wood_dark", (0, 1.4, -8.9), (8.6, 0.06, 0.08), color=(0.36, 0.26, 0.16))
    # entry stairs
    for k in range(3):
        mb.box("concrete", (0, 0.15 + k * 0.2, -9.6 - k * 0.4), (3.6, 0.24, 0.5), color=(0.64, 0.61, 0.55))
    return export_model(OUT / "waterfall.glb", mb, "waterfall")


# --------------------------------------------------------------------------- ranger station (Ream NP)
def make_ranger_station():
    mb = ModelBuilder()
    # stilt ranger hut
    mb.box("sidewalk", (0, 0.12, 0), (11.0, 0.24, 8.0), color=(0.64, 0.6, 0.52))
    for sx in (-3.4, -1.2, 1.2, 3.4):
        for sz in (-2.6, 0.4, 2.6):
            mb.cylinder("wood_dark", (sx, 0.24, sz), 0.14, 0.17, 1.3, segs=6, color=(0.36, 0.26, 0.16))
    mb.box("wood", (0, 1.64, 0), (8.0, 0.24, 6.0), color=(0.58, 0.42, 0.26))
    # walls
    mb.box("bamboo", (0, 3.0, 2.5), (7.0, 2.7, 0.18), color=(0.66, 0.56, 0.34))
    for sx in (-3.45, 3.45):
        mb.box("bamboo", (sx, 3.0, 0), (0.18, 2.7, 5.0), color=(0.66, 0.56, 0.34))
    mb.box("bamboo", (-1.8, 3.0, -2.5), (3.8, 2.7, 0.18), color=(0.66, 0.56, 0.34))
    # door and window shutters
    mb.box("wood_dark", (1.9, 2.8, -2.55), (1.1, 2.0, 0.12), color=(0.34, 0.24, 0.15))
    mb.box("glass_dark", (1.9, 3.0, -2.52), (0.85, 1.4, 0.06), color=(0.1, 0.16, 0.2))
    mb.box("wood", (-1.8, 3.1, -2.58), (1.5, 1.0, 0.08), color=(0.5, 0.36, 0.22))
    # gabled thatch roof (two-slope, big overhang)
    with mb.at(0, 4.35, 0, yaw=math.pi / 4):
        mb.pyramid_roof("thatch", (0, 0, 0), 8.6, 6.6, 2.5, color=(0.68, 0.56, 0.34), overhang=0.55, ridge=3.2)
        mb.pyramid_roof("wood_dark", (0, -0.08, 0), 8.55, 6.55, 2.45, color=(0.44, 0.34, 0.2), overhang=0.5, ridge=3.2)
    # veranda railing
    for sz in (-3.2,):
        mb.box("wood_dark", (0, 2.75, sz), (8.0, 0.1, 0.1), color=(0.36, 0.26, 0.16))
        for k in range(9):
            mb.box("wood_dark", (-3.8 + k * 0.95, 2.45, sz), (0.08, 0.55, 0.08), color=(0.36, 0.26, 0.16))
    # stairs
    for k in range(4):
        mb.box("wood", (1.8, 0.35 + k * 0.33, -3.9 + k * 0.35), (1.5, 0.14, 0.36), color=(0.56, 0.4, 0.25))
    # info board with small roof
    for sx in (-6.0, -7.8):
        mb.cylinder("wood", (sx, 0.24, -2.0), 0.07, 0.09, 2.5, segs=6, color=(0.46, 0.34, 0.22))
    mb.box("wood", (-6.9, 2.05, -2.0), (2.2, 1.25, 0.12), color=(0.64, 0.46, 0.27))
    mb.box("sign_white", (-6.9, 2.1, -2.08), (1.95, 0.9, 0.06), color=(0.94, 0.92, 0.86))
    with mb.at(-6.9, 2.95, -2.0, yaw=math.pi / 4):
        mb.pyramid_roof("thatch", (0, 0, 0), 2.9, 1.4, 0.6, color=(0.68, 0.56, 0.34), overhang=0.2)
    # watchtower
    tx, tz = 6.8, 1.2
    for sx in (-1.3, 1.3):
        for sz in (-1.3, 1.3):
            mb.cylinder("wood", (tx + sx, 0.24, tz + sz), 0.13, 0.2, 9.2, segs=6, color=(0.46, 0.34, 0.22))
    # cross braces
    for y in (2.8, 5.4):
        for sx in (-1.3, 1.3):
            mb.box("wood", (tx + sx, y + 0.6, tz), (0.08, 0.1, 2.6), color=(0.42, 0.31, 0.2))
        for sz in (-1.3, 1.3):
            mb.box("wood", (tx, y + 0.6, tz + sz), (2.6, 0.1, 0.08), color=(0.42, 0.31, 0.2))
    mb.box("wood", (tx, 8.9, tz), (3.6, 0.22, 3.6), color=(0.58, 0.42, 0.26))
    mb.box("wood_dark", (tx, 9.85, tz - 1.75), (3.4, 0.9, 0.1), color=(0.36, 0.26, 0.16))
    for sx in (-1.75, 1.75):
        mb.box("wood_dark", (tx + sx, 9.85, tz), (0.1, 0.9, 3.4), color=(0.36, 0.26, 0.16))
    with mb.at(tx, 11.9, tz, yaw=math.pi / 4):
        mb.pyramid_roof("thatch", (0, 0, 0), 4.4, 4.4, 2.1, color=(0.68, 0.56, 0.34), overhang=0.5)
    # ladder
    for sx in (-0.35, 0.35):
        with mb.at(tx + sx, 0.3, tz - 2.1, pitch=-0.14):
            mb.box("wood", (0, 4.4, 0), (0.08, 9.0, 0.08), color=(0.5, 0.36, 0.23))
    for k in range(14):
        mb.box("wood", (tx, 0.9 + k * 0.57, tz - 2.35 + k * 0.08), (0.72, 0.06, 0.07), color=(0.5, 0.36, 0.23))
    # flag pole
    mb.cylinder("metal_light", (3.9, 0.24, -2.7), 0.05, 0.08, 7.0, segs=6, color=(0.76, 0.78, 0.8))
    mb.box("flag", (4.1, 6.8, -2.7), (1.5, 0.95, 0.04), color=(0.86, 0.2, 0.16))
    return export_model(OUT / "ranger_station.glb", mb, "ranger_station")


# --------------------------------------------------------------------------- Khmer temple
def make_temple():
    mb = ModelBuilder()
    # stepped terrace
    mb.box("laterite", (0, 0.3, 0), (34.0, 0.6, 28.0), color=(0.52, 0.27, 0.2))
    mb.box("sandstone", (0, 0.8, 0), (31.0, 0.45, 25.0), color=(0.68, 0.6, 0.46))
    mb.box("marble", (0, 1.2, 0), (28.5, 0.35, 22.5), color=(0.78, 0.72, 0.6))
    base_y = 1.38
    # boundary wall with gate opening at front (-Z)
    for sx in (-13.8, 13.8):
        mb.box("sandstone", (sx, base_y + 1.1, 0), (0.5, 2.2, 22.0), color=(0.72, 0.64, 0.5))
    mb.box("sandstone", (0, base_y + 1.1, 11.0), (28.0, 2.2, 0.5), color=(0.72, 0.64, 0.5))
    for sx in (-10.8, 10.8):
        mb.box("sandstone", (sx, base_y + 1.1, -11.0), (6.0, 2.2, 0.5), color=(0.72, 0.64, 0.5))
    for sx in (-13.2, 13.2):
        mb.cylinder("sandstone", (sx, base_y, -11.0), 0.75, 0.9, 3.0, segs=8, color=(0.74, 0.66, 0.52))
        gold_spire(mb, (sx, base_y + 3.0, -11.0), 1.6, 0.3)
    # gate piers
    for sx in (-7.6, 7.6):
        mb.box("laterite", (sx, base_y + 2.0, -11.0), (1.4, 4.0, 1.4), color=(0.56, 0.3, 0.22))
        khmer_roof(mb, (sx, base_y + 4.0, -11.0), 2.4, 2.4, 1.4, finials=True)
    # main vihara hall (front -Z)
    hz = 1.6
    mb.box("sandstone", (0, base_y + 0.45, hz), (16.0, 0.9, 13.0), color=(0.7, 0.62, 0.48))
    mb.box("cream_wall", (0, base_y + 3.6, hz), (13.2, 5.6, 9.6), color=(0.93, 0.89, 0.78))
    # pilasters & wall bands
    for sx in (-6.6, -3.3, 0.0, 3.3, 6.6):
        mb.box("sandstone", (sx, base_y + 3.6, hz - 4.85), (0.55, 5.4, 0.35), color=(0.76, 0.68, 0.52))
    for sx in (-6.7, 6.7):
        for sz in (-3.6, 0.0, 3.6):
            mb.box("sandstone", (sx, base_y + 3.6, hz + sz), (0.45, 5.4, 0.7), color=(0.76, 0.68, 0.52))
    # front doors & decorative lintels
    for sx in (-4.6, 0.0, 4.6):
        mb.box("wood_dark", (sx, base_y + 2.6, hz - 4.86), (1.8, 3.4, 0.14), color=(0.3, 0.2, 0.12))
        mb.box("gold", (sx, base_y + 4.45, hz - 4.92), (2.2, 0.42, 0.12), color=(0.96, 0.74, 0.28))
        mb.box("gold_dark", (sx, base_y + 2.7, hz - 4.94), (0.12, 3.0, 0.06), color=(0.8, 0.58, 0.2))
        for k in range(3):
            mb.sphere("gold", (sx - 0.6 + k * 0.6, base_y + 4.7, hz - 5.0), 0.14, segs=7, rings=4, color=(1.0, 0.82, 0.34))
    # side windows
    for sx in (-6.72, 6.72):
        for sz in (-2.4, 0.0, 2.4):
            mb.box("wood_dark", (sx, base_y + 3.7, hz + sz), (0.1, 1.8, 1.3), color=(0.32, 0.22, 0.13))
            mb.box("gold_dark", (sx * 1.006, base_y + 4.65, hz + sz), (0.12, 0.2, 1.5), color=(0.84, 0.62, 0.22))
    # front porch columns
    for sx in (-6.2, -3.1, 0.0, 3.1, 6.2):
        mb.cylinder("sandstone", (sx, base_y + 0.9, hz - 6.4), 0.36, 0.42, 5.4, segs=10, color=(0.8, 0.72, 0.56))
        mb.cylinder("gold", (sx, base_y + 5.4, hz - 6.4), 0.44, 0.44, 0.3, segs=10, color=(0.95, 0.75, 0.3))
    # tiered Khmer roofs
    y_roof = base_y + 6.4
    khmer_roof(mb, (0, y_roof, hz - 1.0), 15.4, 14.6, 2.6, tile_col=(0.92, 0.9, 0.86), ridge=6.0)
    khmer_roof(mb, (0, y_roof + 2.1, hz - 1.0), 11.2, 10.2, 2.4, tile_col=(0.86, 0.84, 0.8), ridge=4.2)
    khmer_roof(mb, (0, y_roof + 4.1, hz - 1.0), 7.0, 6.0, 2.0, tile_col=(0.82, 0.8, 0.76), ridge=2.2)
    # porch roof
    khmer_roof(mb, (0, base_y + 5.9, hz - 7.6), 13.0, 4.6, 1.6, tile_col=(0.9, 0.88, 0.84), ridge=5.0, finials=False)
    gold_spire(mb, (0, y_roof + 5.9, hz - 1.0), 4.0, 0.55)
    # gold gable ornaments on front
    for sx in (-5.6, 0.0, 5.6):
        mb.sphere("gold", (sx, base_y + 6.2, hz - 5.5), 0.38, segs=9, rings=6, color=(1.0, 0.8, 0.32), yscale=1.25)
        mb.cone("gold", (sx, base_y + 6.5, hz - 5.5), 0.14, 0.9, segs=6, color=(1.0, 0.84, 0.36))
    # stairs with naga balustrades
    for k in range(6):
        mb.box("sandstone", (0, 0.1 + k * 0.24, -15.2 + k * 0.62), (8.0, 0.26, 0.66), color=(0.78, 0.7, 0.56))
    naga_rail(mb, (-4.3, -15.5), (-4.3, -11.0), 0.2, 1.05, mat="laterite")
    naga_rail(mb, (4.3, -15.5), (4.3, -11.0), 0.2, 1.05, mat="laterite")
    # lion guardians at gate
    build_lion(mb, -5.6, base_y, -12.2, yaw=0.0, scale=0.48, mat="sandstone")
    build_lion(mb, 5.6, base_y, -12.2, yaw=0.0, scale=0.48, mat="sandstone")
    # prang / stupa on the left courtyard
    px, pz = -10.0, 3.0
    mb.box("sandstone", (px, base_y + 0.5, pz), (4.0, 1.0, 4.0), color=(0.7, 0.62, 0.48))
    mb.box("sandstone", (px, base_y + 1.3, pz), (3.0, 0.6, 3.0), color=(0.74, 0.66, 0.52))
    mb.cylinder("gold_dark", (px, base_y + 1.6, pz), 0.8, 1.2, 2.0, segs=12, color=(0.86, 0.64, 0.24))
    mb.sphere("gold", (px, base_y + 4.0, pz), 1.0, segs=12, rings=7, color=(0.95, 0.74, 0.28), yscale=0.9)
    mb.cylinder("gold", (px, base_y + 4.8, pz), 0.2, 0.5, 2.0, segs=8, color=(1.0, 0.8, 0.32))
    gold_spire(mb, (px, base_y + 6.7, pz), 3.6, 0.34)
    # bell tower right
    bx, bz = 10.2, 3.0
    mb.box("sandstone", (bx, base_y + 0.35, bz), (3.0, 0.7, 3.0), color=(0.72, 0.64, 0.5))
    for sx in (-1.1, 1.1):
        for sz in (-1.1, 1.1):
            mb.cylinder("sandstone", (bx + sx, base_y + 0.7, bz + sz), 0.16, 0.2, 3.0, segs=8, color=(0.8, 0.72, 0.56))
    mb.sphere("gold_dark", (bx, base_y + 2.6, bz), 0.5, segs=10, rings=6, color=(0.84, 0.62, 0.22), yscale=1.25)
    khmer_roof(mb, (bx, base_y + 3.8, bz), 3.4, 3.4, 1.6, ridge=0.0)
    # monk quarters (wooden house) at back right
    qx, qz = 9.4, 8.6
    for sx in (-1.5, 1.5):
        for sz in (-1.0, 1.0):
            mb.cylinder("wood_dark", (qx + sx, base_y, qz + sz), 0.1, 0.12, 1.0, segs=6, color=(0.34, 0.24, 0.15))
    mb.box("wood", (qx, base_y + 1.0, qz), (4.2, 0.2, 3.0), color=(0.56, 0.4, 0.25))
    mb.box("cream_wall", (qx, base_y + 2.0, qz), (3.6, 1.9, 2.5), color=(0.88, 0.83, 0.72))
    with mb.at(qx, base_y + 2.95, qz, yaw=math.pi / 4):
        mb.pyramid_roof("roof_metal", (0, 0, 0), 4.6, 3.4, 1.3, color=(0.56, 0.3, 0.24), overhang=0.4, ridge=1.8)
    return export_model(OUT / "temple.glb", mb, "temple")


# --------------------------------------------------------------------------- market
def make_market():
    mb = ModelBuilder()
    mb.box("sidewalk", (0, 0.12, 0), (46.0, 0.24, 32.0), color=(0.64, 0.61, 0.55))
    base_y = 0.24
    # main hall
    mb.box("yellow_wall", (0, base_y + 4.5, 0), (28.0, 9.0, 18.0), color=(0.93, 0.76, 0.28))
    mb.box("cream_wall", (0, base_y + 9.2, 0), (29.0, 0.5, 19.0), color=(0.9, 0.86, 0.74))
    # arcade arches front (-Z) & sides
    for k in range(7):
        sx = -12.0 + k * 4.0
        mb.box("white_wall", (sx, base_y + 2.6, -9.15), (0.7, 5.2, 0.6), color=(0.92, 0.88, 0.78))
        mb.box("glass_dark", (sx - 2.0, base_y + 2.2, -9.1), (2.2, 3.4, 0.12), color=(0.1, 0.16, 0.2))
    mb.box("white_wall", (0, base_y + 5.1, -9.2), (28.5, 0.75, 0.75), color=(0.9, 0.86, 0.76))
    # awnings over the front stalls
    for k in range(6):
        sx = -11.5 + k * 4.6
        mb.box("awning_stripes", (sx, base_y + 3.5, -10.6), (4.0, 0.08, 2.6), color=(0.92, 0.88, 0.8))
        for cx in (-1.7, 1.7):
            mb.cylinder("metal_dark", (sx + cx, base_y, -11.6), 0.05, 0.05, 3.4, segs=5, color=(0.24, 0.26, 0.28))
    # big tiered roofs
    khmer_roof(mb, (0, base_y + 9.4, 0), 30.0, 20.0, 3.0, tile_col=(0.86, 0.84, 0.8), ridge=17.0, finials=False)
    khmer_roof(mb, (0, base_y + 11.8, 0), 22.0, 13.0, 2.6, tile_col=(0.82, 0.8, 0.76), ridge=11.0, finials=False)
    # central clock tower
    mb.box("yellow_wall", (0, base_y + 14.2, -0.8), (7.0, 5.0, 7.0), color=(0.94, 0.78, 0.3))
    mb.box("cream_wall", (0, base_y + 16.8, -0.8), (7.8, 0.5, 7.8), color=(0.92, 0.88, 0.78))
    khmer_roof(mb, (0, base_y + 17.05, -0.8), 7.4, 7.4, 2.4, tile_col=(0.84, 0.82, 0.78), ridge=0.0)
    gold_spire(mb, (0, base_y + 19.3, -0.8), 3.2, 0.42)
    for face_z in (-4.35,):
        mb.cylinder("marble", (0, base_y + 14.3, face_z), 1.45, 1.45, 0.18, segs=20, color=(0.94, 0.92, 0.86))
        mb.cylinder("sign_blue", (0, base_y + 14.3, face_z - 0.12), 1.2, 1.2, 0.06, segs=20, color=(0.12, 0.3, 0.5))
    # corner towers
    for sx in (-14.5, 14.5):
        for sz in (-9.5, 9.5):
            mb.box("yellow_wall", (sx, base_y + 6.4, sz), (2.8, 4.2, 2.8), color=(0.92, 0.74, 0.26))
            khmer_roof(mb, (sx, base_y + 8.5, sz), 3.0, 3.0, 1.8, ridge=0.0)
    # surrounding market stalls with colourful tarps
    rng = np.random.default_rng(601)
    stall_cols = ["fabric_red", "fabric_blue", "fabric_green", "fabric_yellow", "fabric_white"]
    for i in range(10):
        sx = -19.0 + (i % 5) * 9.4 + rng.uniform(-0.5, 0.5)
        sz = -12.2 if i < 5 else 12.2
        mat = stall_cols[i % len(stall_cols)]
        mb.box("wood", (sx, base_y + 1.2, sz), (6.0, 0.2, 3.6), color=(0.55, 0.4, 0.25))  # counter
        for cx in (-2.8, 2.8):
            mb.cylinder("wood_dark", (sx + cx, base_y, sz - 1.6), 0.07, 0.08, 2.7, segs=5, color=(0.34, 0.25, 0.16))
            mb.cylinder("wood_dark", (sx + cx, base_y, sz + 1.6), 0.07, 0.08, 2.7, segs=5, color=(0.34, 0.25, 0.16))
        mb.box("awning_stripes", (sx, base_y + 2.75, sz), (6.4, 0.09, 4.2), color=(0.92, 0.88, 0.8))
        for k in range(4):
            mb.box(mat, (sx - 2.0 + k * 1.3, base_y + 1.55, sz), (0.9, 0.5, 0.8), color=(0.85, 0.8, 0.7))
    # parking & flag poles
    for sx in (-21.5, 21.5):
        mb.cylinder("metal_light", (sx, base_y, -13.8), 0.06, 0.09, 9.0, segs=6, color=(0.76, 0.78, 0.8))
        mb.box("flag", (sx + 0.9, base_y + 8.4, -13.8), (1.8, 1.1, 0.04), color=(0.86, 0.2, 0.16))
    return export_model(OUT / "market.glb", mb, "market")


# --------------------------------------------------------------------------- railway station
def make_station():
    mb = ModelBuilder()
    base_y = 0.4
    # platform & ballast/tracks
    mb.box("concrete", (0, 0.35, 0), (74.0, 0.7, 16.0), color=(0.68, 0.66, 0.6))
    mb.box("sand", (0, 0.2, -11.0), (90.0, 0.4, 5.2), color=(0.52, 0.48, 0.42))
    for k in range(30):
        z_sleeper = -13.2 + k * 1.55
        mb.box("wood_dark", (0, 0.42, z_sleeper), (0.28, 0.16, 2.7), color=(0.3, 0.22, 0.14))
    for sx in (-1.05, 1.05):
        mb.box("metal_light", (sx, 0.54, -11.0), (0.14, 0.16, 90.0), color=(0.66, 0.68, 0.7))
    # yellow platform edge
    mb.box("sign_yellow", (0, 0.75, 8.1), (72.0, 0.08, 0.35), color=(0.94, 0.78, 0.2))
    # station building (colonial style)
    bz = 2.5
    mb.box("cream_wall", (0, base_y + 4.6, bz), (34.0, 8.4, 11.0), color=(0.91, 0.84, 0.66))
    mb.box("white_wall", (0, base_y + 0.5, bz), (35.2, 1.0, 12.0), color=(0.86, 0.82, 0.72))
    # windows & doors along front (platform side +Z? platform at z 0..8; front faces -Z? Put doors on +Z toward platform)
    for k in range(9):
        sx = -14.0 + k * 3.5
        if k in (0, 8):
            mb.box("wood_dark", (sx, base_y + 2.6, bz - 5.56), (1.8, 3.6, 0.14), color=(0.34, 0.24, 0.15))
        else:
            mb.box("glass_dark", (sx, base_y + 4.6, bz - 5.56), (1.6, 2.4, 0.14), color=(0.12, 0.2, 0.26))
            mb.box("white_wall", (sx, base_y + 6.0, bz - 5.6), (2.1, 0.25, 0.24), color=(0.94, 0.92, 0.86))
            mb.box("white_wall", (sx, base_y + 3.25, bz - 5.6), (2.1, 0.25, 0.3), color=(0.94, 0.92, 0.86))
    for k in range(9):
        sx = -14.0 + k * 3.5
        mb.box("glass_dark", (sx, base_y + 4.6, bz + 5.56), (1.6, 2.4, 0.14), color=(0.12, 0.2, 0.26))
    # roof (hipped, long ridge)
    khmer_roof(mb, (0, base_y + 8.8, bz), 36.0, 13.0, 3.6, tile_col=(0.86, 0.3, 0.22), ridge=28.0, finials=False)
    # central clock pavilion
    mb.box("cream_wall", (0, base_y + 6.0, bz - 5.0), (7.0, 11.0, 4.0), color=(0.93, 0.87, 0.7))
    mb.box("white_wall", (0, base_y + 11.5, bz - 5.0), (7.8, 0.5, 4.8), color=(0.94, 0.9, 0.8))
    khmer_roof(mb, (0, base_y + 11.75, bz - 5.0), 8.0, 5.0, 2.6, tile_col=(0.84, 0.28, 0.2), ridge=1.2)
    mb.cylinder("marble", (0, base_y + 9.9, bz - 7.04), 1.3, 1.3, 0.22, segs=20, color=(0.95, 0.93, 0.87))
    mb.cylinder("glass_dark", (0, base_y + 9.92, bz - 7.2), 1.05, 1.05, 0.06, segs=20, color=(0.1, 0.16, 0.2))
    mb.box("metal_dark", (0.35, base_y + 10.05, bz - 7.28), (0.1, 0.65, 0.04), color=(0.1, 0.1, 0.1))
    mb.box("metal_dark", (0, base_y + 10.2, bz - 7.28), (0.5, 0.08, 0.04), color=(0.1, 0.1, 0.1))
    mb.box("sign_blue", (0, base_y + 8.0, bz - 7.08), (5.0, 0.8, 0.12), color=(0.14, 0.34, 0.6))
    # platform canopy (steel posts + hipped roof)
    for k in range(6):
        sx = -22.0 + k * 8.8
        for sz in (-3.4, 3.6):
            mb.cylinder("metal_green", (sx, 0.7, sz), 0.11, 0.14, 3.9, segs=8, color=(0.16, 0.4, 0.3))
            mb.box("metal_green", (sx, 4.45, sz), (0.16, 0.16, 0.8), color=(0.16, 0.4, 0.3))
    mb.box("roof_metal", (0, 4.75, 0.1), (54.0, 0.16, 8.8), color=(0.42, 0.52, 0.5))
    mb.box("white_wall", (0, 4.6, 0.1), (54.0, 0.14, 9.2), color=(0.88, 0.86, 0.8))
    # benches & lamps on platform
    for k in range(4):
        sx = -18.0 + k * 12.0
        mb.box("wood", (sx, 1.2, 5.6), (2.2, 0.1, 0.5), color=(0.55, 0.38, 0.22))
        mb.box("wood", (sx, 1.6, 5.85), (2.2, 0.7, 0.1), color=(0.55, 0.38, 0.22))
        for cx in (-0.9, 0.9):
            mb.box("metal_dark", (sx + cx, 0.95, 5.6), (0.08, 0.5, 0.5), color=(0.16, 0.18, 0.2))
    # water tower
    wx, wz = 21.0, 8.0
    for sx in (-1.2, 1.2):
        for sz in (-1.2, 1.2):
            mb.cylinder("metal_dark", (wx + sx, 0.7, wz + sz), 0.1, 0.14, 6.0, segs=6, color=(0.3, 0.32, 0.34))
    mb.cylinder("metal_light", (wx, 6.7, wz), 1.7, 1.7, 2.4, segs=14, color=(0.66, 0.68, 0.7))
    mb.cone("roof_metal", (wx, 9.1, wz), 1.9, 1.0, segs=14, color=(0.56, 0.32, 0.26))
    return export_model(OUT / "station.glb", mb, "station")


# --------------------------------------------------------------------------- airport
def make_airport():
    mb = ModelBuilder()
    # apron & forecourt
    mb.box("concrete", (0, 0.08, 12.0), (100.0, 0.16, 46.0), color=(0.64, 0.63, 0.6))
    base_y = 0.16
    # terminal main hall
    mb.box("white_wall", (0, base_y + 5.5, 0), (78.0, 11.0, 22.0), color=(0.9, 0.9, 0.88))
    mb.box("glass_blue", (0, base_y + 5.0, -11.1), (72.0, 7.6, 0.25), color=(0.32, 0.56, 0.7))
    for k in range(13):
        sx = -36.0 + k * 6.0
        mb.box("white_wall", (sx, base_y + 5.5, -11.4), (0.7, 11.0, 0.6), color=(0.94, 0.94, 0.92))
        mb.box("glass_dark", (sx - 3.0, base_y + 5.0, -11.25), (4.6, 6.8, 0.12), color=(0.08, 0.14, 0.18))
        mb.box("metal_light", (sx - 3.0, base_y + 5.0, -11.3), (0.12, 7.0, 0.1), color=(0.8, 0.82, 0.84))
    # entrance canopy / porte-cochere
    mb.box("roof_metal", (0, base_y + 6.4, -16.5), (30.0, 0.4, 9.0), color=(0.8, 0.82, 0.84))
    for sx in (-13.0, -4.5, 4.5, 13.0):
        mb.cylinder("metal_light", (sx, base_y, -19.5), 0.24, 0.3, 6.3, segs=10, color=(0.78, 0.8, 0.82))
        mb.cylinder("metal_light", (sx, base_y, -13.5), 0.24, 0.3, 6.3, segs=10, color=(0.78, 0.8, 0.82))
    mb.box("sign_blue", (0, base_y + 7.1, -21.1), (20.0, 1.3, 0.25), color=(0.1, 0.28, 0.52))
    # curved wave roof: barrel vault bays spanning the depth of the hall
    mb.box("white_wall", (0, base_y + 10.95, 0), (80.0, 0.5, 23.0), color=(0.9, 0.9, 0.88))
    for k in range(9):
        sx = -36.0 + k * 9.0
        col = (0.86, 0.88, 0.9) if k % 2 == 0 else (0.76, 0.78, 0.8)
        with mb.at(sx, base_y + 11.2, 0.0, roll=math.pi / 2):
            mb.cylinder("roof_metal", (0, -4.4, 0), 3.2, 3.2, 8.8, segs=16, color=col, top=True)
        mb.box("white_wall", (sx, base_y + 11.2, 11.4), (8.6, 0.5, 0.35), color=(0.9, 0.9, 0.88))
        mb.box("white_wall", (sx, base_y + 11.2, -11.4), (8.6, 0.5, 0.35), color=(0.9, 0.9, 0.88))
    # second floor departures glazing
    mb.box("glass_dark", (0, base_y + 13.3, -11.3), (70.0, 2.8, 0.16), color=(0.08, 0.14, 0.2))
    # control tower
    tx, tz = -30.0, 9.0
    mb.cylinder("white_wall", (tx, base_y, tz), 2.2, 3.0, 33.0, segs=16, color=(0.9, 0.9, 0.88))
    mb.cylinder("metal_light", (tx, base_y + 12.0, tz), 2.9, 2.9, 0.35, segs=16, color=(0.78, 0.8, 0.82))
    mb.cylinder("glass_blue", (tx, base_y + 31.5, tz), 4.6, 3.2, 4.2, segs=16, color=(0.3, 0.56, 0.7))
    mb.cylinder("white_wall", (tx, base_y + 35.7, tz), 5.0, 4.8, 0.5, segs=16, color=(0.94, 0.94, 0.92))
    mb.cylinder("metal_dark", (tx, base_y + 36.2, tz), 3.2, 3.4, 0.8, segs=16, color=(0.28, 0.3, 0.32))
    mb.cylinder("metal_light", (tx, base_y + 37.0, tz), 0.08, 0.14, 7.0, segs=6, color=(0.78, 0.8, 0.82))
    mb.sphere("emissive_red", (tx, base_y + 44.1, tz), 0.22, segs=8, rings=5, color=(1.0, 0.25, 0.2))
    mb.sphere("metal_light", (tx, base_y + 38.6, tz + 1.6), 1.5, segs=12, rings=8, color=(0.86, 0.88, 0.9), yscale=0.35)
    # jet bridges
    for jx in (18.0, 36.0):
        mb.box("metal_light", (jx, base_y + 3.2, -16.5), (3.0, 3.0, 9.0), color=(0.8, 0.82, 0.84))
        mb.cylinder("metal_light", (jx, base_y, -17.0), 0.5, 0.6, 3.2, segs=8, color=(0.72, 0.74, 0.76))
        mb.box("glass_dark", (jx, base_y + 3.3, -21.0), (2.4, 1.4, 0.2), color=(0.1, 0.16, 0.2))
    # small hangar & fuel tanks
    mb.box("metal_blue", (52.0, base_y + 4.5, 6.0), (20.0, 9.0, 16.0), color=(0.44, 0.52, 0.58))
    with mb.at(52.0, base_y + 9.0, 6.0, yaw=0.0):
        mb.pyramid_roof("roof_metal", (0, 0, 0), 20.0, 16.0, 3.5, color=(0.7, 0.72, 0.76), overhang=0.4, ridge=12.0)
    mb.box("glass_dark", (52.0, base_y + 3.4, -2.15), (12.0, 6.0, 0.2), color=(0.1, 0.16, 0.2))
    for k in range(3):
        mb.cylinder("white_wall", (-52.0, base_y, -2.0 + k * 5.0), 2.2, 2.2, 4.4, segs=14, color=(0.9, 0.9, 0.86))
        mb.sphere("white_wall", (-52.0, base_y + 4.4, -2.0 + k * 5.0), 2.2, segs=14, rings=7, color=(0.9, 0.9, 0.86), yscale=0.45)
    # entry sign / gateway
    for sx in (-16.0, 16.0):
        mb.box("white_wall", (sx, base_y + 4.0, -24.5), (2.0, 8.0, 2.0), color=(0.9, 0.9, 0.88))
        with mb.at(sx, base_y + 8.0, -24.5, yaw=math.pi / 4):
            mb.pyramid_roof("temple_roof", (0, 0, 0), 3.2, 3.2, 2.0, ridge=0.0, color=(0.88, 0.86, 0.8))
        gold_spire(mb, (sx, base_y + 10.0, -24.5), 1.8, 0.28)
    mb.box("white_wall", (0, base_y + 8.2, -24.5), (34.0, 1.4, 1.8), color=(0.9, 0.9, 0.88))
    mb.box("sign_blue", (0, base_y + 8.2, -25.45), (26.0, 1.0, 0.14), color=(0.1, 0.28, 0.52))
    return export_model(OUT / "airport.glb", mb, "airport")


# --------------------------------------------------------------------------- port
def make_port():
    mb = ModelBuilder()
    # quay platform (water at relative y=-5, so built from y=-6 to 0)
    mb.box("concrete", (0, -3.0, 0), (64.0, 6.0, 130.0), color=(0.62, 0.61, 0.58))
    mb.box("asphalt", (0, 0.02, 0), (60.0, 0.06, 126.0), color=(0.28, 0.28, 0.3))
    # edge fenders & bollards along west edge x=-32
    for k in range(12):
        z = -55.0 + k * 10.0
        mb.cylinder("metal_dark", (-30.0, 0.0, z), 0.28, 0.34, 0.8, segs=8, color=(0.2, 0.22, 0.24))
        mb.box("fabric_red", (-32.2, -1.5, z), (0.5, 2.4, 1.4), color=(0.2, 0.2, 0.22))
    # gantry cranes (ship-to-shore)
    for cz in (-34.0, 0.0, 34.0):
        col = (0.94, 0.68, 0.08) if cz != 0 else (0.78, 0.2, 0.12)
        with mb.at(-24.0, 0.0, cz):
            # rails & portal legs
            for lx in (-17.0, -4.0, 7.0):
                for lz in (-6.0, 6.0):
                    mb.box("metal_dark", (lx, 0.25, lz), (1.4, 0.5, 1.4), color=(0.24, 0.26, 0.28))
            legs = [(-4.0, -6.0), (-4.0, 6.0), (7.0, -6.0), (7.0, 6.0)]
            for lx, lz in legs:
                mb.box("crane_yellow" if col[0] > 0.8 else "crane_red", (lx, 16.0, lz), (1.3, 32.0, 1.3), color=col)
            # portal beams
            for lz in (-6.0, 6.0):
                mb.box("crane_yellow" if col[0] > 0.8 else "crane_red", (1.5, 12.0, lz), (12.5, 1.0, 1.0), color=col)
                mb.box("crane_yellow" if col[0] > 0.8 else "crane_red", (1.5, 30.0, lz), (12.5, 1.2, 1.2), color=col)
                # diagonal braces
                with mb.at(1.5, 21.0, lz, roll=0.55):
                    mb.box("crane_yellow" if col[0] > 0.8 else "crane_red", (0, 0, 0), (14.0, 0.5, 0.5), color=col)
            # cross beams over water side & land side
            for lx in (-4.0, 7.0):
                mb.box("crane_yellow" if col[0] > 0.8 else "crane_red", (lx, 30.2, 0.0), (1.0, 1.1, 13.0), color=col)
            # boom extending over the water (to -x)
            mb.box("crane_yellow" if col[0] > 0.8 else "crane_red", (-7.0, 35.0, -3.0), (38.0, 1.3, 1.4), color=col)
            mb.box("crane_yellow" if col[0] > 0.8 else "crane_red", (-7.0, 35.0, 3.0), (38.0, 1.3, 1.4), color=col)
            for gx in (-10.0, -16.0, -22.0, -28.0):
                mb.box("crane_yellow" if col[0] > 0.8 else "crane_red", (gx, 35.0, 0.0), (0.6, 0.8, 6.8), color=col)
            # A-frame tower & cables
            for lz in (-5.0, 5.0):
                with mb.at(0.0, 35.6, lz, roll=0.0):
                    with mb.at(0, 0, 0, pitch=0.0):
                        with mb.at(0, 0, 0, roll=0.0):
                            pass
            for lz in (-5.0, 5.0):
                with mb.at(2.0, 45.0, lz, yaw=0.0, roll=0.0):
                    pass
            # simple A-frame: tilted boxes from top girder to apex
            for lz in (-4.0, 4.0):
                with mb.at(-1.0, 39.0, lz, roll=0.55):
                    mb.box("crane_yellow" if col[0] > 0.8 else "crane_red", (0, 0, 0), (12.0, 0.7, 0.7), color=col)
                with mb.at(-1.0, 39.0, lz, roll=-0.55):
                    mb.box("crane_yellow" if col[0] > 0.8 else "crane_red", (0, 0, 0), (12.0, 0.7, 0.7), color=col)
            mb.box("crane_yellow" if col[0] > 0.8 else "crane_red", (0.5, 44.5, 0.0), (2.0, 2.0, 9.0), color=col)
            # cables to boom
            for bx in (-14.0, -26.0):
                for lz in (-2.0, 2.0):
                    with mb.at(bx * 0.5, 39.5, lz * 0.5, roll=0.5):
                        mb.cylinder("metal_dark", (0, 0, 0), 0.07, 0.07, 16.0, segs=5, color=(0.18, 0.2, 0.22))
            # trolley + spreader + container
            mb.box("metal_dark", (-15.0, 33.8, 0.0), (3.0, 1.4, 7.0), color=(0.2, 0.22, 0.24))
            for lz in (-2.4, 2.4):
                mb.cylinder("metal_dark", (-15.0, 27.0, lz), 0.07, 0.07, 6.8, segs=5, color=(0.18, 0.2, 0.22))
            mb.box("metal_light", (-15.0, 26.6, 0), (6.1, 0.5, 2.5), color=(0.74, 0.76, 0.78))
            mb.box("container_blue" if cz != 0 else "container_red", (-15.0, 24.9, 0), (6.05, 2.6, 2.44),
                   color=(0.14, 0.34, 0.58) if cz != 0 else (0.64, 0.18, 0.12))
            # machinery house
            mb.box("white_wall", (2.0, 28.5, -6.0), (4.0, 3.0, 3.0), color=(0.86, 0.86, 0.82))
    # container stacks on the quay
    rng = np.random.default_rng(701)
    cmats = ["container_blue", "container_red", "container_green", "container_orange", "container_white"]
    for row in range(7):
        x = -6.0 + row * 5.2
        for col_i in range(9):
            z = -46.0 + col_i * 10.5
            if row in (3, 4):
                continue  # roadway
            stack = int(rng.integers(1, 5))
            for lvl in range(stack):
                c_idx = int(rng.integers(0, len(cmats)))
                mat = cmats[c_idx]
                col = [(0.14, 0.34, 0.58), (0.64, 0.18, 0.12), (0.16, 0.44, 0.3), (0.82, 0.44, 0.14), (0.84, 0.84, 0.8)][c_idx]
                col = (col[0] * (0.88 + 0.2 * rng.random()), col[1] * (0.88 + 0.2 * rng.random()), col[2] * (0.88 + 0.2 * rng.random()))
                mb.box(mat, (x, 1.32 + lvl * 2.62, z), (2.44, 2.56, 6.0), color=col)
    # warehouses
    for wz in (-32.0, 32.0):
        mb.box("metal_blue", (19.0, 5.0, wz), (18.0, 10.0, 24.0), color=(0.46, 0.54, 0.6))
        with mb.at(19.0, 10.0, wz):
            mb.pyramid_roof("roof_metal", (0, 0, 0), 18.0, 24.0, 2.4, yaw=math.pi / 2, color=(0.7, 0.72, 0.76), overhang=0.4, ridge=14.0)
        for k in range(3):
            mb.box("container_orange", (9.95, 3.2, wz - 7.0 + k * 7.0), (0.2, 5.2, 5.0), color=(0.82, 0.46, 0.16))
    # container ship moored on the seaward side (x = -42)
    sx = -44.0
    # hull (simple pointed box with sloped bow at -z front)
    hull_col = (0.16, 0.2, 0.28)
    mb.box("metal_dark", (sx, -4.6, 2.0), (15.0, 9.0, 86.0), color=hull_col)
    mb.box("fabric_red", (sx, -8.9, 2.0), (15.2, 1.8, 86.0), color=(0.56, 0.15, 0.1))
    # bow wedge
    mb.tri("metal_dark", (sx - 7.5, -9.0, -41.0), (sx + 7.5, -9.0, -41.0), (sx, -9.0, -54.0), color=hull_col)
    mb.quad("metal_dark", (sx - 7.5, 4.4, -41.0), (sx + 7.5, 4.4, -41.0), (sx, 4.4, -54.0), (sx, 4.4, -54.0), color=hull_col)
    mb.quad("metal_dark", (sx - 7.5, -9.0, -41.0), (sx, -9.0, -54.0), (sx, 4.4, -54.0), (sx - 7.5, 4.4, -41.0), color=hull_col)
    mb.quad("metal_dark", (sx + 7.5, -9.0, -41.0), (sx + 7.5, 4.4, -41.0), (sx, 4.4, -54.0), (sx, -9.0, -54.0), color=hull_col)
    # deck
    mb.box("metal_grey", (sx, 0.1, 0.0), (14.6, 0.5, 86.0), color=(0.42, 0.44, 0.46))
    # deck container stacks
    for rr, lx in enumerate((-4.2, -1.4, 1.4, 4.2)):
        for cc in range(9):
            cz2 = -34.0 + cc * 8.2
            if cz2 > 26.0:
                continue
            st = int(rng.integers(1, 4))
            for lvl in range(st):
                c_idx = int(rng.integers(0, len(cmats)))
                mat = cmats[c_idx]
                col = [(0.14, 0.34, 0.58), (0.64, 0.18, 0.12), (0.16, 0.44, 0.3), (0.82, 0.44, 0.14), (0.84, 0.84, 0.8)][c_idx]
                mb.box(mat, (sx + lx, 1.9 + lvl * 2.62, cz2), (2.44, 2.56, 6.0), color=col)
    # superstructure / bridge at stern (+z)
    mb.box("white_wall", (sx, 8.0, 34.0), (12.0, 16.0, 11.0), color=(0.92, 0.92, 0.9))
    mb.box("white_wall", (sx, 13.6, 33.0), (14.0, 3.0, 8.0), color=(0.94, 0.94, 0.92))
    for lz in (29.0, 29.2):
        mb.box("glass_dark", (sx, 14.6, lz), (12.4, 1.3, 0.18), color=(0.08, 0.14, 0.2))
    mb.box("fabric_blue", (sx, 19.6, 37.0), (4.0, 6.0, 4.0), color=(0.16, 0.34, 0.6))
    mb.box("fabric_red", (sx, 21.0, 37.0), (4.2, 1.4, 4.2), color=(0.7, 0.16, 0.12))
    mb.cylinder("metal_light", (sx, 22.0, 37.0), 0.12, 0.2, 6.0, segs=6, color=(0.78, 0.8, 0.82))
    # quay light masts
    for k in range(6):
        lz = -50.0 + k * 20.0
        mb.cylinder("metal_light", (2.0, 0.0, lz), 0.12, 0.22, 22.0, segs=8, color=(0.74, 0.76, 0.78))
        mb.box("emissive_warm", (2.0, 22.3, lz), (3.2, 0.35, 1.2), color=(1.0, 0.9, 0.66))
    return export_model(OUT / "port.glb", mb, "port")


# --------------------------------------------------------------------------- hotels
def make_hotel_classic():
    """Independence Hotel: white terraced 1960s Khmer-modern hotel on the hill."""
    mb = ModelBuilder()
    # podium / entrance
    mb.box("concrete", (0, 0.25, 6.0), (52.0, 0.5, 34.0), color=(0.66, 0.64, 0.58))
    mb.box("marble", (0, 4.5, 5.0), (46.0, 9.0, 22.0), color=(0.88, 0.86, 0.8))
    mb.box("glass_dark", (0, 4.2, -6.1), (40.0, 6.5, 0.25), color=(0.1, 0.18, 0.22))
    for k in range(11):
        sx = -20.0 + k * 4.0
        mb.box("white_wall", (sx, 4.5, -6.3), (0.55, 9.0, 0.5), color=(0.94, 0.92, 0.86))
    mb.box("gold_dark", (0, 9.1, 5.0), (47.0, 0.45, 23.0), color=(0.86, 0.66, 0.26))
    # main tower: three stepped floors slabs with balconies
    floors = 8
    for fl in range(floors):
        t = fl / floors
        w = 44.0 - t * 12.0
        d = 15.0 - t * 3.0
        y = 9.4 + fl * 3.15
        z = 3.0
        mb.box("white_wall", (0, y + 1.45, z), (w - 3.0, 2.9, d - 1.6), color=(0.92, 0.9, 0.84))
        # continuous balcony slab
        mb.box("white_wall", (0, y + 0.16, z - 0.9), (w, 0.32, d + 1.8), color=(0.95, 0.94, 0.9))
        # glass strip
        mb.box("glass_blue", (0, y + 1.55, z - d * 0.5 + 0.55), (w - 4.2, 1.9, 0.18), color=(0.24, 0.44, 0.56))
        # balcony railing glass
        mb.box("glass_teal", (0, y + 0.95, z - d * 0.5 - 1.72), (w - 0.8, 0.9, 0.08), color=(0.2, 0.42, 0.5))
        # vertical fins
        for k in range(3):
            fx = -w * 0.28 + k * w * 0.28
            mb.box("white_wall", (fx, y + 1.3, z - d * 0.5 - 0.6), (0.5, 2.9, 1.4), color=(0.94, 0.92, 0.86))
    top_y = 9.4 + floors * 3.15
    # butterfly / folded roof crown
    for sx in (-1, 1):
        with mb.at(sx * 6.5, top_y + 0.3, 3.0, roll=-sx * 0.32):
            mb.box("roof_metal", (0, 0.4, 0), (17.0, 0.45, 17.0), color=(0.82, 0.84, 0.86))
    mb.box("white_wall", (0, top_y + 3.3, 3.0), (5.0, 6.0, 9.0), color=(0.93, 0.91, 0.86))
    gold_spire(mb, (0, top_y + 6.3, 3.0), 2.6, 0.32)
    # side wings (angled)
    for sx, yaw in ((-1, 0.28), (1, -0.28)):
        with mb.at(sx * 19.0, 0.0, 10.0, yaw=yaw):
            for fl in range(5):
                y = 9.4 + fl * 3.15
                mb.box("white_wall", (0, y + 1.45, 0), (16.0, 2.9, 10.0), color=(0.92, 0.9, 0.84))
                mb.box("white_wall", (0, y + 0.16, -0.8), (17.2, 0.3, 11.6), color=(0.95, 0.94, 0.9))
                mb.box("glass_blue", (0, y + 1.55, -5.08), (13.5, 1.8, 0.16), color=(0.24, 0.44, 0.56))
            mb.box("roof_metal", (0, 9.4 + 5 * 3.15 + 0.25, 0), (17.0, 0.5, 11.0), color=(0.8, 0.82, 0.84))
    # swimming pool terrace
    mb.box("marble", (0, 0.32, -12.5), (30.0, 0.3, 12.0), color=(0.86, 0.84, 0.78))
    mb.box("water_pool", (0, 0.55, -12.5), (24.0, 0.16, 7.0), color=(0.14, 0.56, 0.64))
    # entrance canopy & driveway
    mb.box("white_wall", (0, 7.2, -14.0), (16.0, 0.5, 9.0), color=(0.94, 0.92, 0.86))
    for sx in (-7.0, 7.0):
        mb.cylinder("white_wall", (sx, 0.5, -17.0), 0.3, 0.36, 6.7, segs=10, color=(0.92, 0.9, 0.85))
    mb.box("asphalt", (0, 0.5, -21.0), (26.0, 0.08, 7.0), color=(0.3, 0.3, 0.32))
    # flags
    for sx in (-11.0, 11.0):
        mb.cylinder("metal_light", (sx, 0.5, -9.0), 0.06, 0.09, 8.5, segs=6, color=(0.76, 0.78, 0.8))
        mb.box("flag", (sx + 0.9, 8.3, -9.0), (1.8, 1.1, 0.04), color=(0.86, 0.2, 0.16))
    return export_model(OUT / "hotel_classic.glb", mb, "hotel_classic")


def make_resort():
    """Sokha Beach Resort: Khmer-style large low-rise resort with pools."""
    mb = ModelBuilder()
    # grounds & driveway
    mb.box("concrete", (0, 0.15, 0), (120.0, 0.3, 84.0), color=(0.68, 0.66, 0.6))
    mb.box("green_wall", (0, 0.34, 18.0), (112.0, 0.16, 46.0), color=(0.26, 0.48, 0.26))
    base_y = 0.3
    # central lobby building with Khmer roofs
    mb.box("cream_wall", (0, base_y + 5.0, 12.0), (44.0, 10.0, 20.0), color=(0.92, 0.86, 0.72))
    for k in range(9):
        sx = -18.0 + k * 4.5
        mb.box("sandstone", (sx, base_y + 5.0, 2.0), (0.6, 10.0, 0.8), color=(0.76, 0.68, 0.52))
        mb.box("glass_dark", (sx - 2.25, base_y + 4.4, 2.02), (3.1, 7.0, 0.18), color=(0.1, 0.18, 0.22))
    mb.box("sandstone", (0, base_y + 9.7, 2.0), (45.0, 0.8, 1.2), color=(0.78, 0.7, 0.54))
    khmer_roof(mb, (0, base_y + 10.1, 12.0), 46.0, 22.0, 4.2, ridge=26.0, tile_col=(0.88, 0.86, 0.82), finials=False)
    khmer_roof(mb, (0, base_y + 13.4, 12.0), 32.0, 14.0, 3.6, ridge=14.0, tile_col=(0.84, 0.82, 0.78), finials=False)
    gold_spire(mb, (0, base_y + 16.4, 12.0), 4.5, 0.55)
    # entrance pavilion with columns
    for sx in (-10.0, -5.0, 0.0, 5.0, 10.0):
        mb.cylinder("sandstone", (sx, base_y, -3.5 + 5.0), 0.42, 0.48, 6.6, segs=10, color=(0.8, 0.72, 0.56))
    khmer_roof(mb, (0, base_y + 6.8, 2.0), 24.0, 8.0, 2.4, ridge=10.0, tile_col=(0.86, 0.84, 0.8), finials=False)
    # wings (left and right)
    for sx in (-44.0, 44.0):
        mb.box("cream_wall", (sx, base_y + 4.2, 14.0), (34.0, 8.4, 16.0), color=(0.92, 0.85, 0.7))
        khmer_roof(mb, (sx, base_y + 8.4, 14.0), 36.0, 18.0, 3.4, ridge=20.0, tile_col=(0.86, 0.3, 0.22), finials=False)
        for fl in range(2):
            y = base_y + 2.4 + fl * 3.6
            mb.box("glass_dark", (sx, y, 5.95), (28.0, 1.9, 0.16), color=(0.1, 0.18, 0.22))
            for k in range(8):
                mx = sx - 14.0 + k * 4.0
                mb.box("wood", (mx, y, 5.85), (0.35, 2.2, 0.3), color=(0.46, 0.32, 0.2))
        # private pool each wing
        mb.box("marble", (sx, base_y + 0.1, -6.0), (22.0, 0.2, 10.0), color=(0.86, 0.84, 0.78))
        mb.box("water_pool", (sx, base_y + 0.24, -6.0), (18.0, 0.12, 6.0), color=(0.14, 0.58, 0.64))
    # central freeform pool + deck
    mb.box("marble", (0, base_y + 0.1, -14.0), (38.0, 0.2, 16.0), color=(0.88, 0.85, 0.78))
    mb.cylinder("water_pool", (0, base_y + 0.23, -14.0), 14.0, 14.0, 0.14, segs=30, color=(0.14, 0.58, 0.64))
    mb.cylinder("water_pool", (-12.0, base_y + 0.23, -10.0), 5.0, 5.0, 0.15, segs=20, color=(0.16, 0.6, 0.66))
    mb.cylinder("water_pool", (12.5, base_y + 0.23, -17.0), 4.2, 4.2, 0.15, segs=20, color=(0.16, 0.6, 0.66))
    # pool bridge & fountain
    mb.box("wood", (0, base_y + 0.45, -14.0), (16.0, 0.25, 2.2), color=(0.56, 0.4, 0.25))
    mb.cylinder("water_pool", (0, base_y + 0.3, -14.0), 2.4, 2.4, 0.2, segs=16, color=(0.14, 0.52, 0.6))
    mb.cylinder("sandstone", (0, base_y + 0.5, -14.0), 0.4, 0.6, 1.6, segs=10, color=(0.8, 0.72, 0.56))
    mb.sphere("water", (0, base_y + 2.4, -14.0), 0.7, segs=10, rings=6, color=(0.72, 0.88, 0.92))
    # poolside sala pavilions & umbrellas
    for px, pz in ((-26.0, -22.0), (26.0, -22.0), (-43.0, -18.0), (43.0, -18.0)):
        for k in range(4):
            a = math.pi * 0.25 + k * math.pi * 0.5
            mb.cylinder("wood", (px + math.cos(a) * 2.2, base_y, pz + math.sin(a) * 2.2), 0.12, 0.14, 3.0, segs=6, color=(0.48, 0.36, 0.22))
        with mb.at(px, base_y + 3.0, pz, yaw=math.pi / 4):
            mb.pyramid_roof("thatch", (0, 0, 0), 5.6, 5.6, 2.0, color=(0.68, 0.56, 0.34), overhang=0.4)
        mb.box("wood", (px, base_y + 0.25, pz), (4.0, 0.25, 4.0), color=(0.58, 0.42, 0.27))
    rng = np.random.default_rng(801)
    for k in range(10):
        ux = -24.0 + k * 5.4
        uz = -22.0 + (k % 2) * 1.2
        mb.cylinder("wood", (ux, base_y + 0.2, uz), 0.04, 0.05, 2.3, segs=5, color=(0.55, 0.42, 0.28))
        mb.cone("fabric_yellow" if k % 2 == 0 else "fabric_white", (ux, base_y + 2.1, uz), 1.25, 0.65, segs=10,
                color=(0.94, 0.8, 0.36) if k % 2 == 0 else (0.94, 0.92, 0.86), top=True)
    # entrance gate + long driveway
    mb.box("asphalt", (0, 0.34, -34.0), (14.0, 0.08, 24.0), color=(0.3, 0.3, 0.32))
    for sx in (-24.0, 24.0):
        mb.box("cream_wall", (sx, base_y + 2.0, -36.0), (2.4, 4.0, 2.4), color=(0.9, 0.84, 0.7))
        khmer_roof(mb, (sx, base_y + 4.0, -36.0), 3.0, 3.0, 1.8, ridge=0.0)
    mb.cylinder("metal_light", (0, base_y, -34.0), 0.14, 0.2, 12.0, segs=8, color=(0.78, 0.8, 0.82))
    mb.box("flag", (1.2, base_y + 11.2, -34.0), (2.4, 1.5, 0.05), color=(0.86, 0.2, 0.16))
    return export_model(OUT / "resort.glb", mb, "resort")


def make_casino():
    """Queenco-style high-rise hotel & casino."""
    mb = ModelBuilder()
    mb.box("concrete", (0, 0.25, 0), (44.0, 0.5, 36.0), color=(0.64, 0.62, 0.57))
    base_y = 0.5
    # podium
    mb.box("cream_wall", (0, base_y + 6.0, 4.0), (36.0, 12.0, 26.0), color=(0.9, 0.84, 0.7))
    mb.box("gold_dark", (0, base_y + 12.2, 4.0), (37.0, 0.5, 27.0), color=(0.86, 0.64, 0.24))
    for k in range(9):
        sx = -16.0 + k * 4.0
        mb.box("glass_dark", (sx, base_y + 4.5, -9.05), (3.2, 8.0, 0.2), color=(0.1, 0.16, 0.2))
        mb.box("gold_dark", (sx - 2.0, base_y + 4.5, -9.15), (0.4, 8.4, 0.35), color=(0.82, 0.6, 0.22))
    mb.box("gold", (0, base_y + 9.6, -9.3), (34.0, 0.5, 0.5), color=(0.96, 0.76, 0.3))
    # entrance canopy
    mb.box("gold_dark", (0, base_y + 4.3, -14.5), (20.0, 0.6, 8.0), color=(0.84, 0.62, 0.22))
    mb.box("sign_red", (0, base_y + 4.9, -15.6), (14.0, 1.1, 0.3), color=(0.8, 0.14, 0.1))
    for sx in (-9.0, -3.0, 3.0, 9.0):
        mb.cylinder("gold_dark", (sx, base_y, -18.0), 0.32, 0.38, 4.2, segs=10, color=(0.86, 0.64, 0.24))
    # tower (glass + balcony bands)
    ty0 = base_y + 12.5
    floors = 14
    for fl in range(floors):
        y = ty0 + fl * 3.0
        mb.box("glass_tower", (0, y + 1.5, 4.0), (19.0, 2.9, 15.0), color=(0.84, 0.9, 0.96))
        mb.box("white_wall", (0, y + 0.18, 4.0), (20.4, 0.34, 16.4), color=(0.92, 0.88, 0.78))
        mb.box("gold_dark", (0, y + 2.7, 4.0), (19.4, 0.14, 15.4), color=(0.84, 0.62, 0.22))
    top_y = ty0 + floors * 3.0
    # crown
    mb.box("cream_wall", (0, top_y + 2.2, 4.0), (16.0, 4.4, 12.0), color=(0.92, 0.86, 0.72))
    mb.box("gold_dark", (0, top_y + 4.5, 4.0), (17.0, 0.5, 13.0), color=(0.86, 0.64, 0.24))
    for sx in (-6.0, 0.0, 6.0):
        khmer_roof(mb, (sx, top_y + 4.75, 4.0), 5.6, 10.6, 2.4, ridge=0.0)
    gold_spire(mb, (0, top_y + 7.4, 4.0), 5.0, 0.55)
    # rooftop sign
    mb.box("emissive_red", (0, top_y + 3.2, -2.15), (12.0, 1.6, 0.3), color=(1.0, 0.28, 0.2))
    # side wing
    mb.box("cream_wall", (-22.0, base_y + 6.0, 6.0), (10.0, 12.0, 20.0), color=(0.9, 0.84, 0.7))
    mb.box("roof_tile", (-22.0, base_y + 12.4, 6.0), (11.0, 0.7, 21.0), color=(0.86, 0.34, 0.24))
    # pool terrace + flags
    mb.box("marble", (0, base_y + 0.05, -13.0), (46.0, 0.25, 12.0), color=(0.86, 0.84, 0.78))
    mb.cylinder("water_pool", (12.0, base_y + 0.2, -13.0), 4.2, 4.2, 0.14, segs=22, color=(0.14, 0.56, 0.64))
    for sx in (-18.0, -12.0, 18.0):
        mb.cylinder("metal_light", (sx, base_y, -16.0), 0.07, 0.1, 11.0, segs=6, color=(0.78, 0.8, 0.82))
        mb.box("flag", (sx + 1.1, base_y + 10.2, -16.0), (2.2, 1.4, 0.05), color=(0.86, 0.2, 0.16))
    return export_model(OUT / "casino.glb", mb, "casino")


def make_hotel_modern():
    """Novotel-style modern beachfront hotel with stepped blocks and pool."""
    mb = ModelBuilder()
    mb.box("concrete", (0, 0.2, 0), (58.0, 0.4, 40.0), color=(0.68, 0.67, 0.63))
    base_y = 0.4
    # lobby podium
    mb.box("white_wall", (0, base_y + 4.2, 8.0), (40.0, 8.4, 18.0), color=(0.93, 0.92, 0.88))
    mb.box("glass_blue", (0, base_y + 4.0, -1.1), (36.0, 6.4, 0.2), color=(0.3, 0.54, 0.68))
    mb.box("wood", (0, base_y + 8.5, -2.0), (42.0, 0.4, 4.0), color=(0.48, 0.34, 0.22))  # canopy
    for sx in (-16.0, -8.0, 8.0, 16.0):
        mb.cylinder("metal_light", (sx, base_y, -3.5), 0.2, 0.25, 8.3, segs=8, color=(0.76, 0.78, 0.8))
    # hotel wings (L / stepped 5 floors)
    for sx, yaw in ((-20.0, 0.0), (20.0, 0.0)):
        for fl in range(5):
            y = base_y + 8.6 + fl * 3.1
            w = 22.0 - fl * 1.2
            mb.box("white_wall", (sx, y + 1.45, 12.0), (w - 2.0, 2.9, 13.0), color=(0.93, 0.91, 0.86))
            mb.box("white_wall", (sx, y + 0.15, 12.0), (w, 0.3, 15.0), color=(0.96, 0.95, 0.91))
            mb.box("glass_blue", (sx, y + 1.55, 5.45), (w - 4.0, 1.9, 0.16), color=(0.26, 0.48, 0.62))
            mb.box("glass_teal", (sx, y + 0.95, 4.45), (w - 1.0, 0.9, 0.08), color=(0.2, 0.42, 0.5))
        mb.box("green_wall", (sx, base_y + 8.6 + 5 * 3.1 + 0.3, 12.0), (17.0, 0.6, 11.0), color=(0.26, 0.48, 0.26))
        khmer_roof(mb, (sx, base_y + 8.6 + 5 * 3.1 + 0.6, 12.0), 5.0, 5.0, 1.8, ridge=0.0, finials=True)
    # central connecting block
    for fl in range(3):
        y = base_y + 8.6 + fl * 3.1
        mb.box("white_wall", (0, y + 1.45, 13.0), (18.0, 2.9, 12.0), color=(0.92, 0.9, 0.85))
        mb.box("white_wall", (0, y + 0.15, 13.0), (19.0, 0.3, 13.0), color=(0.96, 0.95, 0.91))
        mb.box("glass_blue", (0, y + 1.55, 6.95), (15.0, 1.9, 0.16), color=(0.26, 0.48, 0.62))
    mb.box("green_wall", (0, base_y + 8.6 + 3 * 3.1 + 0.3, 13.0), (19.5, 0.5, 13.5), color=(0.26, 0.48, 0.26))
    # pool + deck + sala
    mb.box("marble", (0, base_y + 0.1, -10.0), (28.0, 0.2, 14.0), color=(0.88, 0.86, 0.8))
    mb.box("water_pool", (0, base_y + 0.24, -10.0), (23.0, 0.14, 8.0), color=(0.14, 0.58, 0.66))
    for px in (-18.0, 18.0):
        for k in range(4):
            a = math.pi * 0.25 + k * math.pi * 0.5
            mb.cylinder("wood", (px + math.cos(a) * 1.8, base_y, -9.0 + math.sin(a) * 1.8), 0.1, 0.12, 2.7, segs=6, color=(0.48, 0.36, 0.22))
        with mb.at(px, base_y + 2.7, -9.0, yaw=math.pi / 4):
            mb.pyramid_roof("thatch", (0, 0, 0), 4.8, 4.8, 1.8, color=(0.68, 0.56, 0.34), overhang=0.35)
    # beachfront path & umbrellas
    mb.box("sidewalk", (0, base_y + 0.05, -22.0), (56.0, 0.18, 5.0), color=(0.72, 0.69, 0.62))
    for k in range(7):
        ux = -21.0 + k * 7.0
        mb.cylinder("wood", (ux, base_y, -20.0), 0.04, 0.05, 2.2, segs=5, color=(0.55, 0.42, 0.28))
        mb.cone("fabric_red" if k % 2 == 0 else "fabric_white", (ux, base_y + 2.0, -20.0), 1.2, 0.62, segs=10,
                color=(0.86, 0.26, 0.2) if k % 2 == 0 else (0.94, 0.92, 0.86))
    return export_model(OUT / "hotel_modern.glb", mb, "hotel_modern")


# --------------------------------------------------------------------------- monuments / viewpoints / signs
def _figure(mb: ModelBuilder, x, y, z, yaw=0.0, scale=1.0, mat="gold"):
    """Stylised standing Khmer figure (monument scale)."""
    col = (0.96, 0.76, 0.3) if mat == "gold" else (0.62, 0.3, 0.22)
    with mb.at(x, y, z, yaw=yaw, scale=scale):
        # legs
        for sx in (-0.28, 0.28):
            mb.cylinder(mat, (sx, 0, 0), 0.2, 0.26, 2.1, segs=10, color=col)
        # sampot / hip
        mb.cylinder(mat, (0, 2.0, 0), 0.58, 0.68, 0.7, segs=12, color=col)
        mb.box(mat, (0, 2.45, -0.4), (0.6, 0.5, 0.35), color=col)
        # torso
        mb.cylinder(mat, (0, 2.6, 0), 0.52, 0.46, 1.35, segs=12, color=col)
        mb.box(mat, (0, 3.7, 0), (0.95, 0.6, 0.52), color=col)
        # shoulders
        mb.sphere(mat, (0, 4.15, 0), 0.62, segs=12, rings=7, color=col, yscale=0.65)
        # arms: one arm down, other raised holding lotus
        mb.cylinder(mat, (0.66, 2.3, 0), 0.15, 0.18, 1.6, segs=9, color=col)
        with mb.at(-0.7, 4.0, 0, roll=-0.5):
            mb.cylinder(mat, (0, -1.5, 0), 0.15, 0.17, 1.5, segs=9, color=col)
        mb.sphere("gold" if mat == "gold" else "sandstone", (-1.35, 5.4, 0), 0.26, segs=8, rings=5, color=(1.0, 0.82, 0.36))
        # neck & head with crown
        mb.cylinder(mat, (0, 4.4, 0), 0.24, 0.28, 0.35, segs=10, color=col)
        mb.sphere(mat, (0, 5.05, 0), 0.48, segs=14, rings=8, color=col, yscale=1.15)
        mb.box(mat, (0, 4.95, -0.42), (0.2, 0.26, 0.22), color=col)
        mb.cylinder(mat, (0, 5.35, 0), 0.3, 0.5, 0.45, segs=12, color=col)
        for k in range(3):
            px = -0.32 + k * 0.32
            mb.cone("gold", (px, 5.72, 0), 0.13, 0.65 if k == 1 else 0.45, segs=7, color=(1.0, 0.82, 0.36))
        mb.cylinder(mat, (0, 5.7, 0), 0.08, 0.14, 0.35, segs=8, color=col)


def make_monument():
    mb = ModelBuilder()
    y0 = plaza(mb, 8.0, steps=3)
    # raised pedestal
    mb.box("sandstone", (0, y0 + 0.5, 0), (7.0, 1.0, 5.0), color=(0.72, 0.64, 0.5))
    mb.box("marble", (0, y0 + 1.15, 0), (6.2, 0.3, 4.2), color=(0.84, 0.8, 0.72))
    py = y0 + 1.3
    _figure(mb, -1.15, py, 0, yaw=0.15, scale=1.0, mat="laterite")
    _figure(mb, 1.15, py, 0, yaw=-0.15, scale=1.0, mat="laterite")
    # gold emblem / wreath held between them
    mb.torus("gold", (0, py + 3.9, -0.65), 0.85, 0.14, segs=20, sides=8, color=(1.0, 0.8, 0.34))
    mb.sphere("gold", (0, py + 3.9, -0.7), 0.42, segs=10, rings=6, color=(1.0, 0.8, 0.34))
    # red star / flag on top
    mb.cylinder("metal_light", (0, py + 5.8, 0.2), 0.07, 0.1, 6.5, segs=8, color=(0.8, 0.82, 0.84))
    mb.box("flag", (1.1, py + 11.8, 0.2), (2.2, 1.4, 0.05), color=(0.86, 0.2, 0.16))
    # flagpoles around plaza
    for k in range(4):
        a = math.pi * 0.25 + k * math.pi * 0.5
        px, pz = math.cos(a) * 6.3, math.sin(a) * 6.3
        mb.cylinder("metal_light", (px, y0, pz), 0.06, 0.09, 7.5, segs=6, color=(0.78, 0.8, 0.82))
        mb.box("flag", (px + 0.85, y0 + 6.9, pz), (1.7, 1.05, 0.04), color=(0.86, 0.2, 0.16))
    # flower beds
    for k in range(6):
        a = k / 6.0 * math.tau
        mb.box("green_wall", (math.cos(a) * 5.2, y0 + 0.1, math.sin(a) * 5.2), (1.8, 0.35, 1.2), yaw=-a, color=(0.26, 0.46, 0.26))
        mb.sphere("fabric_yellow" if k % 2 == 0 else "fabric_red", (math.cos(a) * 5.2, y0 + 0.45, math.sin(a) * 5.2),
                  0.34, segs=8, rings=5, color=(0.94, 0.78, 0.26) if k % 2 == 0 else (0.84, 0.24, 0.2))
    return export_model(OUT / "monument.glb", mb, "monument")


def make_hill_view():
    mb = ModelBuilder()
    y0 = plaza(mb, 9.5, steps=2, col1=(0.62, 0.59, 0.52), col2=(0.78, 0.74, 0.66))
    # balustrade ring
    for k in range(18):
        a = k / 18.0 * math.tau
        px, pz = math.cos(a) * 8.6, math.sin(a) * 8.6
        mb.cylinder("sandstone", (px, y0, pz), 0.26, 0.32, 1.0, segs=8, color=(0.82, 0.74, 0.6))
    yaws = 18
    for k in range(yaws):
        a0 = k / yaws * math.tau
        a1 = (k + 1) / yaws * math.tau
        p0 = (math.cos(a0) * 8.6, y0 + 0.86, math.sin(a0) * 8.6)
        p1 = (math.cos(a1) * 8.6, y0 + 0.86, math.sin(a1) * 8.6)
        if math.sin((a0 + a1) * 0.5) < -0.75:
            continue  # leave an opening for the stairs
        mid = ((p0[0] + p1[0]) * 0.5, y0 + 0.86, (p0[2] + p1[2]) * 0.5)
        ln = math.hypot(p1[0] - p0[0], p1[2] - p0[2])
        yaw = math.atan2(p1[0] - p0[0], p1[2] - p0[2])
        mb.box("sandstone", mid, (0.24, 0.22, ln + 0.15), yaw=yaw, color=(0.84, 0.76, 0.62))
        mb.box("sandstone", (mid[0], y0 + 0.35, mid[2]), (0.16, 0.16, ln + 0.15), yaw=yaw, color=(0.78, 0.7, 0.56))
    # stairs at front (-z)
    for k in range(5):
        mb.box("sandstone", (0, y0 + 0.1 - k * 0.13, -9.7 - k * 0.55), (4.6, 0.26, 0.6), color=(0.8, 0.72, 0.58))
    # open sala with 8 columns and two-tier roof
    for k in range(8):
        a = k / 8.0 * math.tau + math.pi / 8
        px, pz = math.cos(a) * 4.2, math.sin(a) * 4.2
        mb.cylinder("sandstone", (px, y0, pz), 0.28, 0.34, 4.4, segs=10, color=(0.82, 0.74, 0.6))
        mb.cylinder("gold", (px, y0 + 4.2, pz), 0.36, 0.36, 0.24, segs=10, color=(0.95, 0.75, 0.3))
    mb.box("marble", (0, y0 + 0.25, 0), (8.0, 0.5, 8.0), color=(0.84, 0.8, 0.72))
    khmer_roof(mb, (0, y0 + 4.4, 0), 10.0, 10.0, 2.4, ridge=0.0, tile_col=(0.86, 0.84, 0.8))
    khmer_roof(mb, (0, y0 + 6.3, 0), 6.0, 6.0, 1.9, ridge=0.0, tile_col=(0.82, 0.8, 0.76))
    gold_spire(mb, (0, y0 + 8.2, 0), 3.2, 0.42)
    # viewfinders (static)
    for px, pz, yaw in ((-2.6, -3.6, 0.4), (2.4, -3.7, -0.4)):
        mb.cylinder("metal_dark", (px, y0, pz), 0.07, 0.1, 1.25, segs=8, color=(0.24, 0.26, 0.28))
        with mb.at(px, y0 + 1.4, pz, yaw=yaw):
            mb.box("metal_green", (0, 0, 0), (0.34, 0.26, 0.5), color=(0.16, 0.4, 0.3))
            mb.cylinder("glass_dark", (0, 0.02, -0.26), 0.09, 0.09, 0.12, segs=8, color=(0.08, 0.12, 0.16))
    # info sign & flag pole
    for sx in (-1.0, 1.0):
        mb.cylinder("wood", (sx + 6.0, y0, -6.2), 0.06, 0.08, 2.0, segs=6, color=(0.48, 0.36, 0.22))
    mb.box("wood", (6.0, y0 + 1.7, -6.2), (2.4, 1.1, 0.12), color=(0.64, 0.46, 0.27))
    mb.box("sign_white", (6.0, y0 + 1.75, -6.28), (2.15, 0.8, 0.06), color=(0.94, 0.92, 0.86))
    mb.cylinder("metal_light", (-6.0, y0, -5.6), 0.07, 0.1, 9.0, segs=6, color=(0.78, 0.8, 0.82))
    mb.box("flag", (-4.9, y0 + 8.3, -5.6), (2.2, 1.4, 0.05), color=(0.86, 0.2, 0.16))
    return export_model(OUT / "hill_view.glb", mb, "hill_view")


def make_city_sign():
    mb = ModelBuilder()
    mb.box("sidewalk", (0, 0.12, 0), (22.0, 0.24, 15.0), color=(0.66, 0.63, 0.56))
    base_y = 0.24
    # two Khmer-style gate towers
    for sx in (-7.5, 7.5):
        mb.box("sandstone", (sx, base_y + 0.7, 0), (4.4, 1.4, 4.4), color=(0.72, 0.64, 0.5))
        mb.box("cream_wall", (sx, base_y + 3.6, 0), (3.0, 4.4, 3.0), color=(0.92, 0.86, 0.72))
        for k in range(4):
            a = k * math.pi * 0.5
            mb.box("sandstone", (sx + math.cos(a) * 1.55, base_y + 3.6, math.sin(a) * 1.55), (0.5, 4.4, 0.5), color=(0.78, 0.7, 0.54))
        khmer_roof(mb, (sx, base_y + 5.8, 0), 4.4, 4.4, 1.8, ridge=0.0)
        khmer_roof(mb, (sx, base_y + 7.4, 0), 2.8, 2.8, 1.5, ridge=0.0)
        gold_spire(mb, (sx, base_y + 8.8, 0), 3.2, 0.42)
        for k in range(3):
            mb.box("glass_dark", (sx, base_y + 2.4 + k * 1.05, -1.52), (1.5, 0.6, 0.12), color=(0.1, 0.16, 0.2))
    # lintel & sign board across
    mb.box("temple_roof", (0, base_y + 7.2, 0), (13.2, 0.9, 1.1), color=(0.88, 0.84, 0.76))
    mb.box("cream_wall", (0, base_y + 6.2, 0), (11.0, 2.0, 0.6), color=(0.92, 0.86, 0.72))
    mb.box("sign_red", (0, base_y + 6.25, -0.36), (10.2, 1.5, 0.1), color=(0.72, 0.16, 0.12))
    mb.box("gold", (0, base_y + 7.0, -0.43), (9.6, 0.12, 0.05), color=(0.98, 0.8, 0.32))
    mb.box("gold", (0, base_y + 5.5, -0.43), (9.6, 0.12, 0.05), color=(0.98, 0.8, 0.32))
    # flags & planters
    for sx in (-10.0, 10.0):
        mb.cylinder("metal_light", (sx, base_y, -4.5), 0.06, 0.09, 8.5, segs=6, color=(0.78, 0.8, 0.82))
        mb.box("flag", (sx + 0.95, base_y + 7.9, -4.5), (1.9, 1.2, 0.05), color=(0.86, 0.2, 0.16))
        mb.cylinder("sandstone", (sx * 0.8, base_y, 4.4), 0.8, 0.95, 0.7, segs=12, color=(0.74, 0.66, 0.52))
        mb.sphere("green_wall", (sx * 0.8, base_y + 1.2, 4.4), 0.9, segs=10, rings=6, color=(0.26, 0.46, 0.26), yscale=0.8)
        for k in range(4):
            a = k / 4.0 * math.tau
            mb.sphere("fabric_yellow" if k % 2 == 0 else "fabric_red",
                      (sx * 0.8 + math.cos(a) * 0.5, base_y + 1.75, 4.4 + math.sin(a) * 0.5), 0.17, segs=7, rings=4,
                      color=(0.94, 0.78, 0.26) if k % 2 == 0 else (0.84, 0.24, 0.2))
    return export_model(OUT / "city_sign.glb", mb, "city_sign")


def make_pier():
    """Serendipity Pier: 64 m wooden jetty with entrance gate & end pavilion (-Z direction)."""
    mb = ModelBuilder()
    deck_y = 1.9
    length = 70.0
    # deck planks
    for k in range(35):
        z = -k * 2.0 - 1.0
        mb.box("wood", (0, deck_y, z), (5.4, 0.22, 1.9), color=(0.56 + 0.04 * (k % 2), 0.41, 0.26))
    # support piles
    for k in range(13):
        z = -2.5 - k * 5.5
        for sx in (-2.5, 2.5):
            mb.cylinder("wood_dark", (sx, -4.2, z), 0.22, 0.28, 6.6, segs=8, color=(0.32, 0.23, 0.15))
        mb.box("wood_dark", (0, deck_y - 0.4, z), (5.6, 0.25, 0.3), color=(0.34, 0.25, 0.16))
    # railings
    for sx in (-2.62, 2.62):
        for k in range(18):
            z = -1.0 - k * 4.0
            if z < -length:
                continue
            mb.cylinder("wood_dark", (sx, deck_y, z), 0.07, 0.09, 1.15, segs=5, color=(0.36, 0.26, 0.16))
        for k in range(9):
            z = -9.0 - k * 8.0
            if z < -length:
                continue
            mb.box("wood", (sx, deck_y + 1.05, z), (0.12, 0.12, 7.8), color=(0.52, 0.38, 0.23))
            mb.box("wood", (sx, deck_y + 0.55, z), (0.08, 0.08, 7.8), color=(0.48, 0.35, 0.21))
    # lamp posts along pier
    for k in range(5):
        z = -8.0 - k * 14.0
        for sx in (-2.4, 2.4):
            mb.cylinder("metal_dark", (sx, deck_y, z), 0.06, 0.1, 3.6, segs=6, color=(0.2, 0.22, 0.24))
            mb.sphere("emissive_warm", (sx, deck_y + 3.8, z), 0.22, segs=8, rings=5, color=(1.0, 0.88, 0.6))
    # entrance gate with Khmer roof
    for sx in (-3.2, 3.2):
        mb.box("wood_dark", (sx, deck_y + 1.6, 1.2), (0.5, 3.2, 0.5), color=(0.36, 0.26, 0.16))
        mb.box("gold", (sx, deck_y + 3.1, 1.2), (0.62, 0.22, 0.62), color=(0.96, 0.76, 0.3))
    mb.box("wood", (0, deck_y + 3.25, 1.2), (7.6, 0.4, 0.6), color=(0.56, 0.4, 0.25))
    khmer_roof(mb, (0, deck_y + 3.45, 1.2), 8.4, 2.4, 1.5, ridge=5.4, tile_col=(0.86, 0.34, 0.24), finials=True)
    mb.box("sign_blue", (0, deck_y + 2.55, 1.52), (5.0, 0.7, 0.12), color=(0.12, 0.32, 0.56))
    # ticket booth at entrance
    mb.box("cream_wall", (4.6, deck_y + 1.35, 2.2), (2.0, 2.7, 2.0), color=(0.9, 0.85, 0.72))
    mb.box("glass_dark", (4.6, deck_y + 1.6, 1.18), (1.4, 1.1, 0.08), color=(0.1, 0.16, 0.2))
    with mb.at(4.6, deck_y + 2.7, 2.2, yaw=math.pi / 4):
        mb.pyramid_roof("roof_tile", (0, 0, 0), 2.8, 2.8, 1.0, ridge=0.0, color=(0.86, 0.36, 0.26))
    # end platform & pavilion
    ez = -length - 2.0
    for k in range(3):
        mb.box("wood", (0, deck_y, ez - k * 2.0), (11.0, 0.22, 1.95), color=(0.56, 0.41, 0.26))
    for sx in (-4.8, 4.8):
        for sz in (-3.0, 0.0, 3.0):
            mb.cylinder("wood_dark", (sx, -4.2, ez + sz), 0.24, 0.3, 6.6, segs=8, color=(0.32, 0.23, 0.15))
    for sx in (-4.0, 4.0):
        for sz in (-2.5, 2.5):
            mb.cylinder("wood", (sx, deck_y, ez + sz), 0.16, 0.2, 3.8, segs=8, color=(0.5, 0.36, 0.22))
    with mb.at(0, deck_y + 3.8, ez, yaw=math.pi / 4):
        mb.pyramid_roof("roof_tile", (0, 0, 0), 10.0, 10.0, 2.6, ridge=0.0, color=(0.86, 0.34, 0.24))
        mb.pyramid_roof("wood_dark", (0, -0.1, 0), 9.8, 9.8, 2.5, ridge=0.0, color=(0.42, 0.32, 0.2))
    gold_spire(mb, (0, deck_y + 6.2, ez), 2.6, 0.34)
    for k in range(2):
        mb.box("wood", (-2.8 + k * 5.6, deck_y + 0.55, ez - 2.6), (2.6, 0.14, 0.6), color=(0.56, 0.41, 0.26))
        for cx in (-1.0, 1.0):
            mb.box("wood_dark", (-2.8 + k * 5.6 + cx, deck_y + 0.3, ez - 2.6), (0.12, 0.5, 0.5), color=(0.34, 0.25, 0.16))
    # mooring bollards & ladder
    for sz in (-2.0, -6.0):
        mb.cylinder("metal_dark", (-5.2, deck_y, ez + sz), 0.18, 0.24, 0.55, segs=8, color=(0.2, 0.22, 0.24))
    for k in range(3):
        mb.box("metal_light", (5.55, deck_y - 0.6 - k * 0.45, ez), (0.08, 0.08, 1.0), color=(0.74, 0.76, 0.78))
    return export_model(OUT / "pier.glb", mb, "pier")


def make_stadium():
    """Preah Sihanouk provincial stadium: oval bowl, pitch, running track, roof canopy, floodlights."""
    mb = ModelBuilder()
    RX_OUT, RZ_OUT = 55.0, 43.0
    # flat concrete platform (hides the terrain under the bowl)
    mb.box("concrete", (0, -2.75, 0), (120.0, 6.5, 98.0), color=(0.66, 0.65, 0.62))
    YB = 0.5  # platform top
    # pitch (green) + white lines + running track ring + low pitch wall
    mb.box("lc_pitch", (0, YB + 0.06, 0), (60.0, 0.12, 40.0), color=(0.34, 0.62, 0.24))
    for lx, lz, sx, sz in ((0, -20.0, 60.4, 0.4), (0, 20.0, 60.4, 0.4), (-30.0, 0, 0.4, 40.4), (30.0, 0, 0.4, 40.4),
                           (0, 0, 0.4, 40.0)):
        mb.box("road_mark_white", (lx, YB + 0.14, lz), (sx, 0.04, sz), color=(0.94, 0.94, 0.9))
    mb.torus("road_mark_white", (0, YB + 0.14, 0), 6.0, 0.16, segs=24, sides=5, color=(0.94, 0.94, 0.9), yscale=0.12)
    SEG = 44
    for i in range(SEG):
        t = i / SEG * math.tau
        ct, st = math.cos(t), math.sin(t)
        tx, tz = -RX_OUT * st, RZ_OUT * ct
        yaw = math.atan2(tx, tz)   # local +z axis = tangent of the oval
        # running track band (radial depth x, tangential length z)
        mb.box("concrete", (ct * 40.0, YB + 0.10, st * 31.0), (8.2, 0.2, 6.6), yaw=yaw, color=(0.72, 0.33, 0.24))
        # stands: three stepped tiers around the oval
        seat = (0.14, 0.34, 0.62) if (i // 6) % 2 == 0 else (0.72, 0.2, 0.16)
        mb.box("concrete", (ct * 45.5, YB + 1.4, st * 34.5), (5.0, 2.8, 7.9), yaw=yaw, color=(0.66, 0.65, 0.62))
        mb.box("concrete", (ct * 45.8, YB + 2.9, st * 34.8), (4.8, 0.3, 7.8), yaw=yaw, color=seat)
        mb.box("concrete", (ct * 48.8, YB + 4.6, st * 37.0), (4.6, 3.6, 8.1), yaw=yaw, color=(0.72, 0.70, 0.66))
        mb.box("concrete", (ct * 48.9, YB + 6.5, st * 37.1), (4.4, 0.3, 8.0), yaw=yaw, color=seat)
        mb.box("concrete", (ct * 52.3, YB + 6.2, st * 39.6), (3.6, 5.6, 8.3), yaw=yaw, color=(0.62, 0.61, 0.58))
        mb.box("concrete", (ct * 52.2, YB + 9.0, st * 39.5), (3.4, 0.3, 8.2), yaw=yaw, color=seat)
        # outer facade band
        mb.box("concrete", (ct * RX_OUT, YB + 5.0, st * RZ_OUT), (0.7, 10.0, 8.8), yaw=yaw, color=(0.74, 0.73, 0.70))
        mb.box("sign_blue" if (i // 11) % 2 == 0 else "sign_red", (ct * (RX_OUT + 0.35), YB + 8.6, st * (RZ_OUT + 0.3)),
               (0.3, 1.2, 8.6), yaw=yaw, color=(0.16, 0.36, 0.66) if (i // 11) % 2 == 0 else (0.72, 0.16, 0.12))
        # roof canopy over the main stand (+z side)
        if st > 0.30:
            mb.cylinder("metal_light", (ct * 52.0, YB + 9.0, st * 39.4), 0.32, 0.42, 8.6, segs=8, color=(0.74, 0.76, 0.78))
            with mb.at(ct * 49.5, YB + 18.0, st * 37.6, yaw=yaw, roll=0.16):
                mb.box("roof_metal", (0, 0, 0), (9.5, 0.35, 8.4), color=(0.86, 0.88, 0.9))
            mb.box("sign_blue", (ct * 49.5, YB + 17.5, st * 37.6), (8.6, 0.5, 8.0), yaw=yaw, color=(0.16, 0.36, 0.66))
    # low pitch perimeter wall + tunnel / teams benches
    for i in range(SEG):
        t = i / SEG * math.tau
        ct, st = math.cos(t), math.sin(t)
        yaw = math.atan2(-37.0 * st, 28.5 * ct)
        mb.box("concrete", (ct * 37.0, YB + 0.7, st * 27.5), (0.35, 1.3, 6.0), yaw=yaw, color=(0.82, 0.81, 0.78))
    for sx in (-1, 1):
        mb.box("sign_blue", (sx * 9.0, YB + 1.5, 23.0), (8.0, 1.6, 1.4), color=(0.16, 0.36, 0.66))
    # scoreboard at the north (-z) end
    with mb.at(0.0, 0.0, -45.0):
        mb.box("metal_dark", (0, 10.0, 0), (14.0, 6.0, 1.2), color=(0.2, 0.22, 0.25))
        mb.box("glass_dark", (0, 10.0, 0.7), (12.6, 4.8, 0.2), color=(0.06, 0.1, 0.14))
        for sx in (-6.0, 6.0):
            mb.cylinder("metal_dark", (sx, YB, 0), 0.35, 0.45, 6.6, segs=8, color=(0.2, 0.22, 0.25))
    # floodlight masts on four corners
    for sx in (-1, 1):
        for sz in (-1, 1):
            px, pz = sx * (RX_OUT + 2.5), sz * (RZ_OUT - 4.0)
            mb.cylinder("metal_light", (px, YB, pz), 0.45, 0.8, 28.0, segs=10, color=(0.74, 0.76, 0.78))
            yaw_f = math.atan2(-px, -pz)
            with mb.at(px, YB, pz, yaw=yaw_f):
                mb.box("metal_dark", (0, 29.0, 0), (6.4, 3.0, 0.6), color=(0.22, 0.24, 0.27))
                mb.box("emissive_warm", (0, 29.0, 0.42), (5.8, 2.4, 0.3), color=(1.0, 0.92, 0.72))
    # entry plaza + ticket booths on the south (+z) side
    mb.box("sidewalk", (0, YB + 0.06, 50.0), (26.0, 0.24, 10.0), color=(0.78, 0.77, 0.74))
    for sx in (-10.0, 10.0):
        mb.box("white_wall", (sx, YB + 1.8, 48.0), (5.0, 3.6, 4.0), color=(0.92, 0.9, 0.84))
        mb.box("roof_tile", (sx, YB + 4.0, 48.0), (6.0, 0.5, 5.0), color=(0.72, 0.36, 0.26))
    return export_model(OUT / "stadium.glb", mb, "stadium")


BUILDERS = {
    "stadium": make_stadium,
    "golden_lions": lambda: make_golden_lions(True),
    "golden_lion_one": lambda: make_golden_lions(False),
    "dragon": make_dragon,
    "beach": make_beach,
    "waterfall": make_waterfall,
    "ranger_station": make_ranger_station,
    "temple": make_temple,
    "market": make_market,
    "station": make_station,
    "airport": make_airport,
    "port": make_port,
    "hotel_classic": make_hotel_classic,
    "resort": make_resort,
    "casino": make_casino,
    "hotel_modern": make_hotel_modern,
    "monument": make_monument,
    "hill_view": make_hill_view,
    "city_sign": make_city_sign,
    "pier": make_pier,
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    stats = []
    for name, fn in BUILDERS.items():
        s = fn()
        stats.append(s)
        print(f"  {name:16s} tris={s['tris']:6d} bytes={s['bytes']}")
    print(f"[landmarks] {len(stats)} GLB models, {sum(s['tris'] for s in stats)} triangles, "
          f"{sum(s['bytes'] for s in stats)/1e6:.2f} MB")


if __name__ == "__main__":
    main()
