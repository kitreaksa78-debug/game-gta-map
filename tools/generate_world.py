#!/usr/bin/env python3
"""Build world GLB chunks (terrain, roads, buildings, beaches, lots, inland waters)
and scatter props.json from the real Kampong Som map.

Outputs:
  assets/models/world/terrain_<cx>_<cz>.glb   (6x6 DEM terrain chunks)
  assets/models/city/city_<cx>_<cz>.glb       (2000 m city chunks: roads + buildings + overlays)
  assets/map/props.json                        (prop instance placements for MultiMesh)
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

from glb_writer import Surface, _write_glb

ROOT = Path(__file__).resolve().parents[1]
MAP_BIN = ROOT / "assets/map/kampong_som.bin"
LM_JSON = ROOT / "assets/map/landmarks.json"
WORLD_DIR = ROOT / "assets/models/world"
CITY_DIR = ROOT / "assets/models/city"
PROPS_JSON = ROOT / "assets/map/props.json"
MANIFEST_JSON = ROOT / "assets/map/world_manifest.json"
TEX_DIR = ROOT / "assets/textures"

CITY_CELL = 2000.0
TERRAIN_CHUNKS = 6

RNG = np.random.default_rng(20261230)


def h01(key, salt=0) -> float:
    d = hashlib.md5(f"{key}:{salt}".encode()).digest()
    return int.from_bytes(d[:4], "little") / 4294967296.0


def rnd(a=0.0, b=1.0) -> float:
    return float(RNG.uniform(a, b))


# --------------------------------------------------------------------------- map reader
def decode_name(buf: bytes, off: int) -> str:
    if off < 0 or off >= len(buf):
        return ""
    end = buf.find(b"\0", off)
    if end < 0:
        end = len(buf)
    return buf[off:end].decode("utf-8", errors="replace")


def read_map():
    data = MAP_BIN.read_bytes()
    off = 8
    ver, = struct.unpack_from("<I", data, off); off += 4
    lat0, lon0 = struct.unpack_from("<dd", data, off); off += 16
    min_x, max_x, min_z, max_z = struct.unpack_from("<ffff", data, off); off += 16
    n, = struct.unpack_from("<I", data, off); off += 4
    heights = np.frombuffer(data, "<f4", n * n, off).reshape(n, n).astype(np.float32).copy(); off += 4 * n * n
    nl, = struct.unpack_from("<I", data, off); off += 4
    names_buf = data[off:off + nl]; off += nl

    nr, nrp = struct.unpack_from("<II", data, off); off += 8
    rh = []
    for _ in range(nr):
        rh.append(struct.unpack_from("<iBBBBII", data, off)); off += 16
    rpts = np.frombuffer(data, "<f4", nrp * 2, off).reshape(nr, 2) if False else np.frombuffer(data, "<f4", nrp * 2, off).reshape(-1, 2); off += nrp * 8
    roads = []
    for name_off, cls, lanes, flags, _r, first, cnt in rh:
        roads.append({"name": decode_name(names_buf, name_off), "cls": cls, "lanes": lanes,
                      "flags": flags, "pts": rpts[first:first + cnt].copy()})

    nb, nbp = struct.unpack_from("<II", data, off); off += 8
    bh = []
    for _ in range(nb):
        bh.append(struct.unpack_from("<iBBBBHHfffII", data, off)); off += 32
    bpts = np.frombuffer(data, "<f4", nbp * 2, off).reshape(-1, 2); off += nbp * 8
    buildings = []
    for name_off, kind, style, roof, _r, floors, _r2, height, cx, cz, first, cnt in bh:
        buildings.append({"name": decode_name(names_buf, name_off), "kind": kind, "style": style, "roof": roof,
                          "floors": floors, "height": height, "cx": cx, "cz": cz,
                          "pts": bpts[first:first + cnt].copy()})

    nw, nwp = struct.unpack_from("<II", data, off); off += 8
    wh = [struct.unpack_from("<BBBBII", data, off + i * 12) for i in range(nw)]; off += nw * 12
    wpts = np.frombuffer(data, "<f4", nwp * 2, off).reshape(-1, 2); off += nwp * 8
    waters = [{"kind": h[0], "pts": wpts[h[4]:h[4] + h[5]].copy()} for h in wh]

    nbc, nbcp = struct.unpack_from("<II", data, off); off += 8
    bch = [struct.unpack_from("<II", data, off + i * 8) for i in range(nbc)]; off += nbc * 8
    bcpts = np.frombuffer(data, "<f4", nbcp * 2, off).reshape(-1, 2); off += nbcp * 8
    beaches = [{"pts": bcpts[h[0]:h[0] + h[1]].copy()} for h in bch]

    nlc, nlcp = struct.unpack_from("<II", data, off); off += 8
    lch = [struct.unpack_from("<BBBBII", data, off + i * 12) for i in range(nlc)]; off += nlc * 12
    lcpts = np.frombuffer(data, "<f4", nlcp * 2, off).reshape(-1, 2); off += nlcp * 8
    landcover = [{"kind": h[0], "pts": lcpts[h[4]:h[4] + h[5]].copy()} for h in lch]

    return {"lat0": lat0, "lon0": lon0, "min_x": min_x, "max_x": max_x, "min_z": min_z, "max_z": max_z,
            "grid_n": n, "heights": heights, "roads": roads, "buildings": buildings,
            "waters": waters, "beaches": beaches, "landcover": landcover}


MAP = read_map()
H = MAP["heights"]
GN = MAP["grid_n"]
MINX, MAXX, MINZ, MAXZ = MAP["min_x"], MAP["max_x"], MAP["min_z"], MAP["max_z"]
DX = (MAXX - MINX) / (GN - 1)
DZ = (MAXZ - MINZ) / (GN - 1)


def height_at(x: float, z: float) -> float:
    fx = (x - MINX) / DX
    fz = (z - MINZ) / DZ
    fx = min(max(fx, 0.0), GN - 1.001)
    fz = min(max(fz, 0.0), GN - 1.001)
    i = int(fx)
    j = int(fz)
    tx = fx - i
    tz = fz - j
    h00 = float(H[j, i]); h10 = float(H[j, i + 1])
    h01 = float(H[j + 1, i]); h11 = float(H[j + 1, i + 1])
    return (h00 * (1 - tx) + h10 * tx) * (1 - tz) + (h01 * (1 - tx) + h11 * tx) * tz


def ground_y(x: float, z: float) -> float:
    return max(0.62, height_at(x, z))


# --------------------------------------------------------------------------- geometry helpers
def poly_area2(pts) -> float:
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return a


def earclip(pts):
    n = len(pts)
    if n < 3:
        return []
    idx = list(range(n))
    if poly_area2(pts) < 0:
        idx.reverse()
    tris = []
    guard = 0
    while len(idx) > 3 and guard < n * n * 2:
        guard += 1
        found = False
        m = len(idx)
        for k in range(m):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % m]
            a, b, c = pts[i0], pts[i1], pts[i2]
            cr = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if cr <= 1e-8:
                continue
            ok = True
            for j in idx:
                if j in (i0, i1, i2):
                    continue
                p = pts[j]
                d1 = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
                d2 = (c[0] - b[0]) * (p[1] - b[1]) - (c[1] - b[1]) * (p[0] - b[0])
                d3 = (a[0] - c[0]) * (p[1] - c[1]) - (a[1] - c[1]) * (p[0] - c[0])
                if d1 >= -1e-9 and d2 >= -1e-9 and d3 >= -1e-9:
                    ok = False
                    break
            if ok:
                tris.append((i0, i1, i2))
                idx.pop(k)
                found = True
                break
        if not found:
            break
    if len(idx) == 3:
        tris.append((idx[0], idx[1], idx[2]))
    elif len(idx) > 3:
        for k in range(1, len(idx) - 1):
            tris.append((idx[0], idx[k], idx[k + 1]))
    return tris


def add_quad_up(surf: Surface, p0, p1, p2, p3, uv=None, color=None):
    """Quad with +Y normal (winding fixed for upward facing)."""
    a = np.asarray(p0, dtype=float)
    b = np.asarray(p1, dtype=float)
    c = np.asarray(p2, dtype=float)
    d = np.asarray(p3, dtype=float)
    nrm = np.cross(c - a, d - b)
    if nrm[1] < 0:
        nrm = -nrm
    n = nrm / (np.linalg.norm(nrm) + 1e-12)
    u = uv if uv is not None else [(0, 0), (1, 0), (1, 1), (0, 1)]
    surf.quad([float(v) for v in a], [float(v) for v in b], [float(v) for v in c], [float(v) for v in d],
              normal=n, uvs=u, color=color)


def add_tri_up(surf: Surface, p0, p1, p2, uv=None, color=None, normal=None):
    a = np.asarray(p0, dtype=float)
    b = np.asarray(p1, dtype=float)
    c = np.asarray(p2, dtype=float)
    if normal is None:
        nrm = np.cross(b - a, c - a)
        if nrm[1] < 0:
            nrm = -nrm
        normal = nrm / (np.linalg.norm(nrm) + 1e-12)
    u = uv if uv is not None else [(0, 0), (1, 0), (0.5, 1)]
    surf.tri([float(v) for v in a], [float(v) for v in b], [float(v) for v in c], normal=normal,
             uv0=u[0], uv1=u[1], uv2=u[2], color=color)


# --------------------------------------------------------------------------- terrain
def build_terrain():
    WORLD_DIR.mkdir(parents=True, exist_ok=True)
    n = GN
    # vertex vertical positions & normals
    y = np.where(H > 0.25, np.maximum(H, 0.72), -0.7).astype(np.float32)
    # smooth normals from DEM
    dzdx = np.gradient(H, DX, axis=1)
    dzdz = np.gradient(H, DZ, axis=0)
    nx = -dzdx
    nz = -dzdz
    ny = np.ones_like(H)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx /= ln; ny /= ln; nz /= ln

    # ---- paint landcover masks on the grid
    masks = {}
    for kind in (0, 1, 2, 3, 4, 5, 6):
        img = Image.new("L", (n, n), 0)
        d = ImageDraw.Draw(img)
        for lc in MAP["landcover"]:
            if lc["kind"] != kind:
                continue
            pts = [((p[0] - MINX) / DX, (p[1] - MINZ) / DZ) for p in lc["pts"]]
            if len(pts) >= 3:
                d.polygon(pts, fill=255)
        m = np.asarray(img, dtype=np.uint8) > 127
        if kind in (3, 4, 6):
            m = ndimage.binary_dilation(m, iterations=1)
        masks[kind] = m
    beach_img = Image.new("L", (n, n), 0)
    bd = ImageDraw.Draw(beach_img)
    for b in MAP["beaches"]:
        pts = [((p[0] - MINX) / DX, (p[1] - MINZ) / DZ) for p in b["pts"]]
        if len(pts) >= 3:
            bd.polygon(pts, fill=255)
    beach_mask = ndimage.binary_dilation(np.asarray(beach_img) > 127, iterations=1)

    jj, ii = np.mgrid[0:n, 0:n]
    xs_grid = MINX + ii * DX
    zs_grid = MINZ + jj * DZ
    sand = np.zeros((n, n), dtype=np.float32)
    grass = np.where(H > 0.25, 1.0, 0.0).astype(np.float32)
    rock = np.zeros((n, n), dtype=np.float32)
    forest = np.full((n, n), 0.08, dtype=np.float32)

    sand[beach_mask] = 1.0
    grass[beach_mask] = 0.0
    forest[beach_mask] = 0.0
    sand[masks[3]] = 1.0
    grass[masks[3]] = 0.0
    # forest / scrub / wetland / farmland
    for m, f in ((masks[1], 0.95), (masks[2], 0.6), (masks[4], 0.75), (masks[5], 0.32), (masks[0], 0.05), (masks[6], 0.05)):
        forest[m] = f
        grass[m] = 1.0
        sand[m] = 0.0
    # slopes & peaks -> rock
    slope = np.sqrt(dzdx * dzdx + dzdz * dzdz)
    rk = np.clip((slope - 0.32) * 2.2, 0.0, 1.0)
    rk = np.maximum(rk, np.clip((H - 150.0) / 90.0, 0.0, 1.0))
    rk[H <= 0.25] = 0.0
    rock = rk
    grass = grass * (1.0 - rk * 0.9)
    # shoreline sand blending
    sea = H <= 0.25
    near_sea = ndimage.binary_dilation(sea, iterations=1)
    shore = near_sea & (~sea) & (H < 14.0) & (masks[1] == False)
    sand[shore] = np.maximum(sand[shore], 0.65)
    grass[shore] = np.where(sand[shore] >= 0.99, 0.0, 0.35)

    col = np.zeros((n, n, 4), dtype=np.float32)
    col[..., 0] = sand
    col[..., 1] = grass
    col[..., 2] = rock
    col[..., 3] = forest
    # sea vertices colour (unused mostly)
    col[H <= 0.25] = (0.6, 0.3, 0.1, 0.0)

    # terrain chunks (TERRAIN_CHUNKS x TERRAIN_CHUNKS)
    cells_per = (n - 1) / TERRAIN_CHUNKS
    chunks = {}
    stats_tris = 0
    for j in range(n - 1):
        for i in range(n - 1):
            if H[j, i] <= 0.25 and H[j + 1, i] <= 0.25 and H[j, i + 1] <= 0.25 and H[j + 1, i + 1] <= 0.25:
                continue
            ck = (min(TERRAIN_CHUNKS - 1, int(i / cells_per)), min(TERRAIN_CHUNKS - 1, int(j / cells_per)))
            surf = chunks.get(ck)
            if surf is None:
                surf = Surface("terrain")
                chunks[ck] = surf
            for (a_i, a_j, b_i, b_j, c_i, c_j) in (
                (i, j, i + 1, j, i + 1, j + 1),
                (i, j, i + 1, j + 1, i, j + 1),
            ):
                p = []
                uv = []
                cols = []
                nrm = []
                for gi, gj in ((a_i, a_j), (b_i, b_j), (c_i, c_j)):
                    px = float(xs_grid[gj, gi])
                    pz = float(zs_grid[gj, gi])
                    p.append((px, float(y[gj, gi]), pz))
                    uv.append((px / 10.0, pz / 10.0))
                    cols.append(tuple(float(v) for v in col[gj, gi]))
                    nrm.append((float(nx[gj, gi]), float(ny[gj, gi]), float(nz[gj, gi])))
                surf.tri(p[0], p[1], p[2], n0=nrm[0], n1=nrm[1], n2=nrm[2],
                         uv0=uv[0], uv1=uv[1], uv2=uv[2], colors=tuple(cols))
                stats_tris += 1
    for (cx, cz), surf in chunks.items():
        _write_glb(WORLD_DIR / f"terrain_{cx}_{cz}.glb",
                   [{"name": f"Terrain_{cx}_{cz}", "surfaces": {"terrain": surf}}], scene_name="Terrain")
    print(f"[world] terrain chunks: {len(chunks)}, triangles: {stats_tris}")
    return len(chunks)


# --------------------------------------------------------------------------- city chunks (roads + buildings + overlays)
def chunk_for(x: float, z: float):
    return (int(math.floor(x / CITY_CELL)), int(math.floor(z / CITY_CELL)))


def get_surf(chunks: dict, key, mat: str) -> Surface:
    c = chunks.get(key)
    if c is None:
        c = {}
        chunks[key] = c
    s = c.get(mat)
    if s is None:
        s = Surface(mat)
        c[mat] = s
    return s


WALL_TINTS = [
    (1.0, 0.96, 0.88), (0.97, 0.9, 0.78), (0.98, 0.86, 0.72), (0.9, 0.93, 0.96),
    (1.0, 0.88, 0.82), (0.88, 0.95, 0.87), (0.94, 0.94, 0.91), (1.0, 0.94, 0.78),
    (0.86, 0.91, 0.97), (0.98, 0.86, 0.68), (0.93, 0.9, 0.84), (0.82, 0.9, 0.9),
    (1.0, 0.84, 0.62), (0.8, 0.88, 0.98), (1.0, 0.78, 0.76), (0.8, 0.94, 0.8),
]
TILE_TINTS = [(1.0, 1.0, 1.0), (0.92, 0.88, 0.86), (1.06, 0.98, 0.92), (0.86, 0.82, 0.8), (0.98, 0.92, 0.86)]
METAL_TINTS = [(0.55, 0.72, 0.92), (0.88, 0.42, 0.34), (0.84, 0.86, 0.9), (0.52, 0.76, 0.64), (0.92, 0.9, 0.82)]

ROAD_WIDTH = {0: 16.5, 1: 12.0, 2: 7.6, 3: 5.2, 4: 4.2, 5: 1.9}
SIDEWALK_W = {0: 3.2, 1: 2.5, 2: 1.7}


def build_roads(chunks: dict):
    count = 0
    for ri, rd in enumerate(MAP["roads"]):
        pts = rd["pts"]
        if len(pts) < 2:
            continue
        cls = int(rd["cls"])
        if cls not in ROAD_WIDTH:
            continue
        half = ROAD_WIDTH[cls] * 0.5
        tint = 0.9 + 0.16 * h01(str(ri), 1)
        # resample polyline with world y
        rp = []
        s_acc = 0.0
        for k in range(len(pts) - 1):
            ax, az = float(pts[k][0]), float(pts[k][1])
            bx, bz = float(pts[k + 1][0]), float(pts[k + 1][1])
            seg = math.hypot(bx - ax, bz - az)
            if seg < 0.05:
                continue
            steps = max(1, int(math.ceil(seg / (13.0 if cls <= 1 else 22.0))))
            for s in range(steps):
                t = s / steps
                px = ax + (bx - ax) * t
                pz = az + (bz - az) * t
                rp.append((px, pz, s_acc + seg * t))
            s_acc += seg
        if len(pts) >= 2:
            rp.append((float(pts[-1][0]), float(pts[-1][1]), s_acc))
        if len(rp) < 2:
            continue
        # chunk by first point (split roads rarely cross chunks; long roads split per segment)
        for k in range(len(rp) - 1):
            ax, az, sa = rp[k]
            bx, bz, sb = rp[k + 1]
            dx, dz = bx - ax, bz - az
            seg = math.hypot(dx, dz)
            if seg < 0.03:
                continue
            ux, uz = dx / seg, dz / seg
            px, pz = -uz, ux
            ya = max(height_at(ax, az) + 0.075 + cls * 0.004, 0.36)
            yb = max(height_at(bx, bz) + 0.075 + cls * 0.004, 0.36)
            key = chunk_for((ax + bx) * 0.5, (az + bz) * 0.5)

            def strip(mat, o0, o1, y_off=0.0, col=(1, 1, 1), uv_u=(0.0, 1.0), vtile=6.0):
                surf = get_surf(chunks, key, mat)
                p0 = (ax + px * o0, ya + y_off, az + pz * o0)
                p1 = (ax + px * o1, ya + y_off, az + pz * o1)
                p2 = (bx + px * o1, yb + y_off, bz + pz * o1)
                p3 = (bx + px * o0, yb + y_off, bz + pz * o0)
                add_quad_up(surf, p0, p1, p2, p3,
                            uv=[(uv_u[0], sa / vtile), (uv_u[1], sa / vtile), (uv_u[1], sb / vtile), (uv_u[0], sb / vtile)],
                            color=col)

            if cls == 5:
                # footpath / beach path
                strip("sidewalk", -0.95, 0.95, 0.0, col=(0.82, 0.78, 0.66), uv_u=(0.0, 1.4), vtile=2.4)
                count += 1
                continue
            # asphalt roadway
            if cls == 4:
                strip("asphalt", -half, half, 0.0, col=(0.88, 0.78, 0.62) if False else (0.95 * tint, 0.84 * tint, 0.68 * tint),
                      uv_u=(0.0, ROAD_WIDTH[cls] / 6.0))
            else:
                strip("asphalt", -half, half, 0.0, col=(tint, tint, tint), uv_u=(0.0, ROAD_WIDTH[cls] / 6.0))
            # sidewalks for major streets
            if cls <= 1 and ya > 0.55 and yb > 0.55 and not (rd["flags"] & 2):
                sw = SIDEWALK_W[cls]
                st = 0.92 + 0.12 * h01(str(ri), 3)
                strip("sidewalk", half, half + sw, 0.06, col=(st, st, st * 0.96), uv_u=(0.0, sw / 2.4), vtile=2.4)
                strip("sidewalk", -half - sw, -half, 0.06, col=(st, st, st * 0.96), uv_u=(0.0, sw / 2.4), vtile=2.4)
            # markings (kept light for mobile: centre lines on trunk/secondary, edges on avenues)
            mark_off = 0.04
            if cls == 0:
                strip("road_mark_yellow", -0.32, -0.13, mark_off, col=(1, 0.95, 0.8), vtile=6.0)
                strip("road_mark_yellow", 0.13, 0.32, mark_off, col=(1, 0.95, 0.8), vtile=6.0)
                strip("road_mark_white", half - 0.62, half - 0.46, mark_off, col=(0.92, 0.92, 0.88), vtile=6.0)
                strip("road_mark_white", -half + 0.46, -half + 0.62, mark_off, col=(0.92, 0.92, 0.88), vtile=6.0)
            elif cls == 1:
                strip("road_mark_white", -0.11, 0.11, mark_off, col=(0.9, 0.9, 0.86), vtile=6.0)
            count += 1
    print(f"[world] road quads added: {count}")


def _add_windows_to_wall(chunks, key, a, q, wbase, wtop, style, bi, nx, nz, ln):
    """Add glass window quads (with frames) to a wall segment."""
    if style == 3:  # glass tower: whole wall is glass
        return
    if style == 6:
        win_w, win_h, sill_step = 0.85, 1.0, 1.6
    elif style in (1, 2):
        win_w, win_h, sill_step = 1.05, 1.35, 1.8
    elif style == 5:
        win_w, win_h, sill_step = 1.2, 1.1, 2.0
    else:
        win_w, win_h, sill_step = 1.15, 1.4, 1.7

    n_wins = max(1, min(7, int(ln / 2.7)))
    spacing = ln / (n_wins + 1)
    ex, ez = q[0] - a[0], q[1] - a[1]
    # vertical levels
    levels = []
    y = wbase + 0.4
    while y + win_h < wtop:
        levels.append(y)
        y += sill_step + win_h
    if not levels:
        levels = [wbase + 0.3]

    for lvl in levels:
        for i in range(1, n_wins + 1):
            t = i * spacing / ln
            cx = a[0] + ex * t
            cz = a[1] + ez * t
            wy0 = lvl
            wy1 = lvl + win_h
            if wy1 > wtop:
                continue
            half_w = win_w * 0.5
            wx0 = cx - (ex / ln) * half_w
            wz0 = cz - (ez / ln) * half_w
            wx1 = cx + (ex / ln) * half_w
            wz1 = cz + (ez / ln) * half_w
            off = 0.075
            # glass quad
            surf = get_surf(chunks, key, "glass_window")
            g0 = (wx0 + nx * off, wy0, wz0 + nz * off)
            g1 = (wx1 + nx * off, wy0, wz1 + nz * off)
            g2 = (wx1 + nx * off, wy1, wz1 + nz * off)
            g3 = (wx0 + nx * off, wy1, wz0 + nz * off)
            surf.quad(g0, g1, g2, g3, normal=(nx, 0, nz),
                      uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], color=(1, 1, 1))
            # window sill (thin ledge below)
            ssurf = get_surf(chunks, key, "window_sill")
            sill_w = win_w + 0.18
            shx0 = cx - (ex / ln) * (sill_w * 0.5)
            shz0 = cz - (ez / ln) * (sill_w * 0.5)
            shx1 = cx + (ex / ln) * (sill_w * 0.5)
            shz1 = cz + (ez / ln) * (sill_w * 0.5)
            ssurf.quad(
                (shx0 + nx * 0.06, wy0 - 0.06, shz0 + nz * 0.06),
                (shx1 + nx * 0.06, wy0 - 0.06, shz1 + nz * 0.06),
                (shx1 + nx * 0.14, wy0, shz1 + nz * 0.14),
                (shx0 + nx * 0.14, wy0, shz0 + nz * 0.14),
                normal=(nx, 0.3, nz), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], color=(1, 1, 1))
            # AC unit below some windows (every other, on upper levels)
            if lvl > wbase + 1.0 and i % 2 == 0 and h01(str(bi) + str(i) + str(int(lvl)), 40) > 0.55:
                acsurf = get_surf(chunks, key, "ac_unit")
                acw, ach, acd = 0.75, 0.42, 0.32
                ax0 = cx - (ex / ln) * (acw * 0.5)
                az0 = cz - (ez / ln) * (acw * 0.5)
                ax1 = cx + (ex / ln) * (acw * 0.5)
                az1 = cz + (ez / ln) * (acw * 0.5)
                ay0 = wy0 - 0.55
                ay1 = ay0 + ach
                # box (front face)
                acsurf.quad(
                    (ax0 + nx * 0.08, ay0, az0 + nz * 0.08),
                    (ax1 + nx * 0.08, ay0, az1 + nz * 0.08),
                    (ax1 + nx * 0.08, ay1, az1 + nz * 0.08),
                    (ax0 + nx * 0.08, ay1, az0 + nz * 0.08),
                    normal=(nx, 0, nz), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], color=(1, 1, 1))
                # top
                acsurf.quad(
                    (ax0 + nx * 0.08, ay1, az0 + nz * 0.08),
                    (ax1 + nx * 0.08, ay1, az1 + nz * 0.08),
                    (ax1 + nx * (0.08 + acd), ay1, az1 + nz * (0.08 + acd)),
                    (ax0 + nx * (0.08 + acd), ay1, az0 + nz * (0.08 + acd)),
                    normal=(0, 1, 0), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], color=(1, 1, 1))


def _add_balconies(chunks, key, pts, cx, cz, g, top, style, bi):
    """Add one protruding balcony slab with railing on the longest wall."""
    n = len(pts)
    best_i = -1; best_ln = 0.0
    for i in range(n):
        a = pts[i]; q = pts[(i + 1) % n]
        ln = math.hypot(q[0] - a[0], q[1] - a[1])
        if ln > best_ln:
            best_ln = ln; best_i = i
    if best_i < 0 or best_ln < 5.0:
        return
    i = best_i
    a = pts[i]; q = pts[(i + 1) % n]
    ex, ez = q[0] - a[0], q[1] - a[1]
    ln = math.hypot(ex, ez)
    nx2, nz2 = ez / ln, -ex / ln
    mx, mz = (a[0] + q[0]) * 0.5, (a[1] + q[1]) * 0.5
    if (mx - cx) * nx2 + (mz - cz) * nz2 < 0.0:
        nx2, nz2 = -nx2, -nz2
    by = g + (top - g) * 0.55
    # balcony slab
    depth = 1.6
    width = min(ln * 0.7, 4.5)
    cxw = (a[0] + q[0]) * 0.5
    czw = (a[1] + q[1]) * 0.5
    x0 = cxw - (ex / ln) * (width * 0.5)
    z0 = czw - (ez / ln) * (width * 0.5)
    x1 = cxw + (ex / ln) * (width * 0.5)
    z1 = czw + (ez / ln) * (width * 0.5)
    bsurf = get_surf(chunks, key, "balcony_concrete")
    bsurf.quad(
        (x0 + nx2 * 0.1, by, z0 + nz2 * 0.1),
        (x1 + nx2 * 0.1, by, z1 + nz2 * 0.1),
        (x1 + nx2 * depth, by, z1 + nz2 * depth),
        (x0 + nx2 * depth, by, z0 + nz2 * depth),
        normal=(0, 1, 0), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], color=(1, 1, 1))
    bsurf.quad(
        (x0 + nx2 * 0.1, by - 0.12, z0 + nz2 * 0.1),
        (x1 + nx2 * 0.1, by - 0.12, z1 + nz2 * 0.1),
        (x1 + nx2 * depth, by - 0.12, z1 + nz2 * depth),
        (x0 + nx2 * depth, by - 0.12, z0 + nz2 * depth),
        normal=(0, -1, 0), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], color=(0.85, 0.83, 0.78))
    # railing
    rsurf = get_surf(chunks, key, "balcony_rail")
    rail_y = by + 1.0
    rsurf.quad(
        (x0 + nx2 * depth, rail_y, z0 + nz2 * depth),
        (x1 + nx2 * depth, rail_y, z1 + nz2 * depth),
        (x1 + nx2 * depth, rail_y + 0.06, z1 + nz2 * depth),
        (x0 + nx2 * depth, rail_y + 0.06, z0 + nz2 * depth),
        normal=(nx2, 0, nz2), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], color=(1, 1, 1))
    nb = max(2, int(width / 0.9))
    for k in range(nb + 1):
        tx = k / nb
        bx = x0 + (x1 - x0) * tx + nx2 * depth
        bz = z0 + (z1 - z0) * tx + nz2 * depth
        rsurf.quad(
            (bx - 0.03, by, bz - 0.03), (bx + 0.03, by, bz + 0.03),
            (bx + 0.03, rail_y, bz + 0.03), (bx - 0.03, rail_y, bz - 0.03),
            normal=(nx2, 0, nz2), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], color=(1, 1, 1))


def _tall_height(h: float, style: int) -> float:
    """Skyline shaping: busy town styles get taller; towers reach high-rise heights."""
    if style == 3:
        return min(h * 1.7 + 8.0, 122.0)
    if style == 4:
        return min(h * 1.5 + 4.0, 88.0)
    if style == 2:
        return min(h * 1.38 + 2.5, 56.0)
    if style == 1:
        return min(h * 1.35 + 1.5, 38.0)
    if style == 0 and h >= 5.0:
        return min(h * 1.15 + 0.8, 22.0)
    return h


def chamfer_ring(pts, b: float):
    """Bevel every corner of a footprint ring (replaces sharp corners with short diagonal walls)."""
    n = len(pts)
    if n < 3 or b <= 0.0:
        return pts
    out = []
    for i in range(n):
        pp = pts[(i - 1) % n]
        p = pts[i]
        pn = pts[(i + 1) % n]
        l1 = math.hypot(p[0] - pp[0], p[1] - pp[1])
        l2 = math.hypot(pn[0] - p[0], pn[1] - p[1])
        if l1 < 2.2 * b or l2 < 2.2 * b:
            out.append(p)
            continue
        d1x, d1z = (p[0] - pp[0]) / l1, (p[1] - pp[1]) / l1
        d2x, d2z = (pn[0] - p[0]) / l2, (pn[1] - p[1]) / l2
        out.append((p[0] - d1x * b, p[1] - d1z * b))
        out.append((p[0] + d2x * b, p[1] + d2z * b))
    return out


def _round_ring(poly, segs: int = 16):
    """Elliptical footprint fitted to the building's minimum rotated rectangle (for round towers)."""
    try:
        mrr = poly.minimum_rotated_rectangle
        cs = list(mrr.exterior.coords)[:4]
    except Exception:
        return None
    if len(cs) < 4:
        return None
    l01 = math.hypot(cs[1][0] - cs[0][0], cs[1][1] - cs[0][1])
    l12 = math.hypot(cs[2][0] - cs[1][0], cs[2][1] - cs[1][1])
    if l01 >= l12:
        a, b = l01 * 0.5, l12 * 0.5
        ux, uz = (cs[1][0] - cs[0][0]) / l01, (cs[1][1] - cs[0][1]) / l01
    else:
        a, b = l12 * 0.5, l01 * 0.5
        ux, uz = (cs[2][0] - cs[1][0]) / l12, (cs[2][1] - cs[1][1]) / l12
    if b < 4.0 or a > b * 2.2:
        return None
    a *= 0.92
    b *= 0.92
    vx, vz = -uz, ux
    mcx = (cs[0][0] + cs[2][0]) * 0.5
    mcz = (cs[0][1] + cs[2][1]) * 0.5
    out = []
    for k in range(segs):
        t = 2.0 * math.pi * k / segs
        ca, sa = math.cos(t) * a, math.sin(t) * b
        out.append((mcx + ux * ca + vx * sa, mcz + uz * ca + vz * sa))
    return out


def _wall_ring(chunks: dict, key, ring, cx: float, cz: float, y0: float, y1: float, g: float,
               style: int, tint) -> None:
    """Vertical wall band from y0 to y1 around a footprint ring."""
    n = len(ring)
    cum = 0.0
    for i in range(n):
        a = ring[i]
        q = ring[(i + 1) % n]
        ex, ez = q[0] - a[0], q[1] - a[1]
        ln = math.hypot(ex, ez)
        if ln < 0.05:
            continue
        nx2, nz2 = ez / ln, -ex / ln
        mx, mz = (a[0] + q[0]) * 0.5, (a[1] + q[1]) * 0.5
        if (mx - cx) * nx2 + (mz - cz) * nz2 < 0.0:
            nx2, nz2 = -nx2, -nz2
        nrm = (nx2, 0.0, nz2)
        u0 = cum / 4.0
        u1 = (cum + ln) / 4.0
        cum += ln

        def wall_strip(ya, yb, mat, v0, v1):
            surf = get_surf(chunks, key, mat)
            surf.quad((a[0], ya, a[1]), (q[0], ya, q[1]), (q[0], yb, q[1]), (a[0], yb, a[1]),
                      normal=nrm, uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)], color=tint)

        if style in (1, 2):
            shop_top = g + 3.6
            if y0 < shop_top - 0.01:
                yb = min(y1, shop_top)
                wall_strip(y0, yb, "shopfront", 1.0 - (y0 - g) / 3.6, 0.0 if y1 >= shop_top else 1.0 - (yb - g) / 3.6)
            if y1 > shop_top + 0.4:
                mat = "facade_shophouse" if style == 1 else "facade_residential"
                ya = max(y0, shop_top)
                wall_strip(ya, y1, mat, -(ya - shop_top) / 3.3, -(y1 - shop_top) / 3.3)
        elif style == 3:
            wall_strip(y0, y1, "glass_tower", -y0 / 4.0, -y1 / 4.0)
        elif style == 4:
            wall_strip(y0, y1, "facade_hotel", -y0 / 3.3, -y1 / 3.3)
        elif style == 5:
            wall_strip(y0, y1, "facade_industrial", -y0 / 3.5, -y1 / 3.5)
        elif style == 6:
            wall_strip(y0, y1, "roof_concrete", -y0 / 3.3, -y1 / 3.3)
        else:
            wall_strip(y0, y1, "facade_residential", -y0 / 3.3, -y1 / 3.3)


def _flat_cap(chunks: dict, key, ring, y: float, level: float) -> None:
    """Flat horizontal concrete deck (roof or terrace) over a footprint ring."""
    tris = earclip(ring)
    if not tris:
        return
    surf = get_surf(chunks, key, "roof_concrete")
    rcol = (level, level * 0.98, level * 0.94)
    for (i0, i1, i2) in tris:
        p0 = (ring[i0][0], y + 0.04, ring[i0][1])
        p1 = (ring[i1][0], y + 0.04, ring[i1][1])
        p2 = (ring[i2][0], y + 0.04, ring[i2][1])
        add_tri_up(surf, p0, p1, p2,
                   uv=[(ring[i0][0] / 4.0, ring[i0][1] / 4.0), (ring[i1][0] / 4.0, ring[i1][1] / 4.0),
                       (ring[i2][0] / 4.0, ring[i2][1] / 4.0)], color=rcol)


def _parapet(chunks: dict, key, ring, cx: float, cz: float, y: float, ph: float, level: float) -> None:
    """Low parapet wall around a flat roof edge."""
    psurf = get_surf(chunks, key, "roof_concrete")
    n = len(ring)
    col = (level * 0.9, level * 0.88, level * 0.84)
    for i in range(n):
        a = ring[i]
        q = ring[(i + 1) % n]
        ex, ez = q[0] - a[0], q[1] - a[1]
        ln = math.hypot(ex, ez)
        if ln < 0.05:
            continue
        nx2, nz2 = ez / ln, -ex / ln
        mx, mz = (a[0] + q[0]) * 0.5, (a[1] + q[1]) * 0.5
        if (mx - cx) * nx2 + (mz - cz) * nz2 < 0:
            nx2, nz2 = -nx2, -nz2
        psurf.quad((a[0], y, a[1]), (q[0], y, q[1]), (q[0], y + ph, q[1]), (a[0], y + ph, a[1]),
                   normal=(nx2, 0, nz2), uvs=[(0, 0), (ln / 2.0, 0), (ln / 2.0, 0.4), (0, 0.4)], color=col)


def add_building(chunks: dict, bi: int, b: dict):
    pts = [(float(p[0]), float(p[1])) for p in b["pts"]]
    if len(pts) < 3:
        return
    # drop duplicate consecutive points
    clean = [pts[0]]
    for p in pts[1:]:
        if abs(p[0] - clean[-1][0]) + abs(p[1] - clean[-1][1]) > 0.05:
            clean.append(p)
    if len(clean) >= 2 and abs(clean[0][0] - clean[-1][0]) + abs(clean[0][1] - clean[-1][1]) < 0.05:
        clean.pop()
    pts = clean
    if len(pts) < 3:
        return
    cx, cz = float(b["cx"]), float(b["cz"])
    g = max(0.62, height_at(cx, cz))
    kind, style, roof, h0 = int(b["kind"]), int(b["style"]), int(b["roof"]), float(b["height"])
    h = max(h0, _tall_height(h0, style) * (1.0 + 0.12 * (h01(str(bi), 31) - 0.5)))
    top = g + h
    base = g - 1.6
    key = chunk_for(cx, cz)
    cycle = 2.0 * math.pi

    # ---- softened outline: bevel sharp corners so buildings read as real structures, not plain boxes
    if len(pts) <= 10:
        bev = min(1.4, max(0.3, 0.055 * math.sqrt(max(abs(poly_area2(pts)), 1.0))))
        pts = chamfer_ring(pts, bev)

    poly0 = None
    try:
        poly0 = Polygon(pts).buffer(0)
        if poly0.geom_type != "Polygon" or poly0.is_empty:
            poly0 = None
    except Exception:
        poly0 = None
    rcx, rcz = (float(poly0.centroid.x), float(poly0.centroid.y)) if poly0 is not None else (cx, cz)

    # ---- rounded towers: compact glass towers get an elliptical footprint instead of box corners
    if style == 3 and poly0 is not None and h >= 26.0 and h01(str(bi), 35) < 0.55:
        rpts = _round_ring(poly0, 16)
        if rpts:
            pts = rpts

    # ---- stepped tower: full-footprint podium, slimmer upper tower set back on top
    tier_top = None
    ring_hi = pts
    if h >= 20.0 and style in (2, 3, 4) and poly0 is not None:
        sf = 0.72 + 0.14 * h01(str(bi), 34)
        pod = g + max(6.0, min(h * 0.42, 11.0 + 7.0 * h01(str(bi), 33)))
        if top - pod > 7.0:
            ring_hi = [(rcx + (p[0] - rcx) * sf, rcz + (p[1] - rcz) * sf) for p in pts]
            tier_top = pod

    n = len(pts)
    wall_tint = WALL_TINTS[int(h01(str(bi), 7) * len(WALL_TINTS)) % len(WALL_TINTS)]
    if style == 3:
        wall_tint = (0.88 + 0.1 * h01(str(bi), 8), 0.93 + 0.06 * h01(str(bi), 9), 1.0)
    elif style == 5:
        wall_tint = (0.86 + 0.1 * h01(str(bi), 10), 0.9, 0.96)
    elif style == 6:
        wall_tint = (0.78, 0.78, 0.76)

    # ---- walls (podium + upper tower when the building is stepped)
    if tier_top is not None:
        _wall_ring(chunks, key, pts, rcx, rcz, base, tier_top, g, style, wall_tint)
        _flat_cap(chunks, key, pts, tier_top, 0.66)
        _parapet(chunks, key, pts, rcx, rcz, tier_top, 0.8, 0.58)
        _wall_ring(chunks, key, ring_hi, rcx, rcz, tier_top, top, g, style, wall_tint)
    else:
        _wall_ring(chunks, key, pts, rcx, rcz, base, top, g, style, wall_tint)

    # ---- windows on plain concrete walls only: the painted facade tiles already show aligned
    # windows, frames and AC units, so extra glass quads on them looked doubled and messy
    if style == 6 and top - base > 4.0 and tier_top is None:
        for i in range(n):
            a = pts[i]
            q = pts[(i + 1) % n]
            ex, ez = q[0] - a[0], q[1] - a[1]
            ln = math.hypot(ex, ez)
            if ln < 3.0:
                continue
            nx2, nz2 = ez / ln, -ex / ln
            mx, mz = (a[0] + q[0]) * 0.5, (a[1] + q[1]) * 0.5
            if (mx - cx) * nx2 + (mz - cz) * nz2 < 0.0:
                nx2, nz2 = -nx2, -nz2
            if style in (1, 2):
                wbase = g + 4.0
            else:
                wbase = base + 1.2
            wtop = top - 0.6
            if wtop - wbase < 1.5:
                continue
            _add_windows_to_wall(chunks, key, a, q, wbase, wtop, style, bi, nx2, nz2, ln)

    # ---- balconies on residential / hotel / shophouse buildings (subset, to keep size sane)
    if tier_top is None and style in (0, 1, 2, 4) and top - g > 6.0 and h01(str(bi), 60) > 0.62:
        _add_balconies(chunks, key, pts, cx, cz, g, top, style, bi)

    # ---- roof sits on the upper tower ring when the building is stepped
    pts = ring_hi
    n = len(pts)
    tris = earclip(pts)

    # ---- roof
    try:
        poly = Polygon(pts)
        if not poly.is_valid:
            poly = poly.buffer(0)
        mrr = poly.minimum_rotated_rectangle
        mc = list(mrr.exterior.coords)[:4] if mrr.geom_type == "Polygon" else None
    except Exception:
        mc = None

    detail_r = h01(str(bi), 21)
    if roof == 0 or h > 24.0 and roof != 2:
        # flat roof + parapet
        surf = get_surf(chunks, key, "roof_concrete")
        rt = 0.62 + 0.2 * detail_r
        rcol = (rt, rt * 0.98, rt * 0.94)
        for (i0, i1, i2) in tris:
            p0 = (pts[i0][0], top + 0.04, pts[i0][1])
            p1 = (pts[i1][0], top + 0.04, pts[i1][1])
            p2 = (pts[i2][0], top + 0.04, pts[i2][1])
            add_tri_up(surf, p0, p1, p2,
                       uv=[(pts[i0][0] / 4.0, pts[i0][1] / 4.0), (pts[i1][0] / 4.0, pts[i1][1] / 4.0),
                           (pts[i2][0] / 4.0, pts[i2][1] / 4.0)], color=rcol)
        # parapet
        psurf = get_surf(chunks, key, "roof_concrete")
        for i in range(n):
            a = pts[i]; q = pts[(i + 1) % n]
            ex, ez = q[0] - a[0], q[1] - a[1]
            ln = math.hypot(ex, ez)
            if ln < 0.05:
                continue
            nx2, nz2 = ez / ln, -ex / ln
            mx, mz = (a[0] + q[0]) * 0.5, (a[1] + q[1]) * 0.5
            if (mx - cx) * nx2 + (mz - cz) * nz2 < 0:
                nx2, nz2 = -nx2, -nz2
            ph = 0.75
            psurf.quad((a[0], top, a[1]), (q[0], top, q[1]), (q[0], top + ph, q[1]), (a[0], top + ph, a[1]),
                       normal=(nx2, 0, nz2), uvs=[(0, 0), (ln / 2.0, 0), (ln / 2.0, 0.4), (0, 0.4)],
                       color=(rt * 0.9, rt * 0.88, rt * 0.84))
        # rooftop details (water tank / lift room / AC block)
        if mc is not None and h > 5.0 and detail_r > 0.35:
            rsurf = get_surf(chunks, key, "concrete")
            iso = max(1.2, min(3.0, math.sqrt(abs(poly.area)) * 0.22))
            ox = (h01(str(bi), 22) - 0.5) * iso * 2.4
            oz = (h01(str(bi), 23) - 0.5) * iso * 2.4
            bx, bz = cx + ox, cz + oz
            bh = 2.4 if style == 3 else 1.9
            bw = iso * 1.6 if style == 3 else iso
            c = (0.68, 0.67, 0.64)
            for (x0, x1, z0, z1) in ((bx - bw, bx + bw, bz - bw, bz + bw),):
                # simple roof box
                hw = bw
                yb, yt = top, top + bh
                cc = c
                rsurf.quad((x0, yb, z1), (x1, yb, z1), (x1, yt, z1), (x0, yt, z1), normal=(0, 0, 1), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], color=cc)
                rsurf.quad((x1, yb, z0), (x0, yb, z0), (x0, yt, z0), (x1, yt, z0), normal=(0, 0, -1), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], color=cc)
                rsurf.quad((x1, yb, z1), (x1, yb, z0), (x1, yt, z0), (x1, yt, z1), normal=(1, 0, 0), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], color=cc)
                rsurf.quad((x0, yb, z0), (x0, yb, z1), (x0, yt, z1), (x0, yt, z0), normal=(-1, 0, 0), uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], color=cc)
                rsurf.quad((x0, yt, z0), (x0, yt, z1), (x1, yt, z1), (x1, yt, z0), normal=(0, 1, 0), uvs=[(0, 0), (0, 1), (1, 1), (1, 0)], color=(cc[0] * 1.08, cc[1] * 1.08, cc[2] * 1.08))
        if style == 3 and mc is not None:
            # antenna mast
            msurf = get_surf(chunks, key, "metal_light")
            mx0, mz0 = cx, cz
            for (p, q) in (((mx0 - 0.12, mz0 - 0.12), (mx0 + 0.12, mz0 + 0.12)), ((mx0 - 0.12, mz0 + 0.12), (mx0 + 0.12, mz0 - 0.12))):
                msurf.quad((p[0], top, p[1]), (q[0], top, q[1]), (q[0], top + 9.0, q[1]), (p[0], top + 9.0, p[1]),
                           normal=(0, 0, 1), color=(0.78, 0.8, 0.82))
    else:
        # sloped roof: hipped / pyramid / metal over minimum rotated rectangle
        if mc is None or len(mc) < 4:
            return
        c0, c1, c2, c3 = mc[0], mc[1], mc[2], mc[3]
        l01 = math.hypot(c1[0] - c0[0], c1[1] - c0[1])
        l12 = math.hypot(c2[0] - c1[0], c2[1] - c1[1])
        if l01 >= l12:
            ux, uz = (c1[0] - c0[0]) / l01, (c1[1] - c0[1]) / l01
            vx, vz = (c3[0] - c0[0]) / max(l12, 1e-5), (c3[1] - c0[1]) / max(l12, 1e-5)
            long_l, short_l = l01, l12
        else:
            ux, uz = (c2[0] - c1[0]) / max(l12, 1e-5), (c2[1] - c1[1]) / max(l12, 1e-5)
            vx, vz = (c0[0] - c1[0]) / max(l01, 1e-5), (c0[1] - c1[1]) / max(l01, 1e-5)
            long_l, short_l = l12, l01
        mcx, mcz = (c0[0] + c2[0]) * 0.5, (c0[1] + c2[1]) * 0.5
        # sign of v axis to build rectangle
        ov = 0.45
        hl = long_l * 0.5 + ov
        hs = short_l * 0.5 + ov
        A = (mcx - ux * hl - vx * hs, mcz - uz * hl - vz * hs)
        B = (mcx + ux * hl - vx * hs, mcz + uz * hl - vz * hs)
        C = (mcx + ux * hl + vx * hs, mcz + uz * hl + vz * hs)
        D = (mcx - ux * hl + vx * hs, mcz - uz * hl + vz * hs)
        if roof == 2:
            mat = "roof_tile"
            rt = (0.92, 0.58, 0.46) if h > 0 else (1, 1, 1)
            rh = min(4.6, max(1.8, short_l * 0.48))
            ridge_half = 0.0
            rcol = (rt[0], rt[1], rt[2])
        else:
            if roof == 3 or (style == 0 and detail_r < 0.34) or (style in (1, 2) and detail_r < 0.2):
                mat = "roof_metal"
                mt = METAL_TINTS[int(h01(str(bi), 24) * len(METAL_TINTS)) % len(METAL_TINTS)]
                rcol = mt
                rh = min(2.6, max(0.9, short_l * 0.17))
            else:
                mat = "roof_tile"
                tt = TILE_TINTS[int(h01(str(bi), 25) * len(TILE_TINTS)) % len(TILE_TINTS)]
                rcol = tt
                rh = min(3.6, max(1.1, short_l * 0.26))
            ridge_half = max(0.0, (long_l - short_l) * 0.5 * 0.88) if long_l > short_l * 1.12 else 0.0
            if ridge_half * 2.0 < 0.8:
                ridge_half = 0.0
        surf = get_surf(chunks, key, mat)
        yb = top + 0.02
        yt = top + rh
        a3 = (A[0], yb, A[1]); b3 = (B[0], yb, B[1]); c3p = (C[0], yb, C[1]); d3 = (D[0], yb, D[1])
        if ridge_half <= 0.0:
            apex = (mcx, yt, mcz)
            faces = [(a3, b3, apex), (b3, c3p, apex), (c3p, d3, apex), (d3, a3, apex)]
        else:
            ra = (mcx - ux * ridge_half, yt, mcz - uz * ridge_half)
            rb = (mcx + ux * ridge_half, yt, mcz + uz * ridge_half)
            faces = [
                (a3, b3, rb), (a3, rb, ra),
                (c3p, d3, ra), (c3p, ra, rb),
                (b3, c3p, rb),
                (d3, a3, ra),
            ]
        for (p0, p1, p2) in faces:
            # outward / upward normal
            pa, pb, pc = np.array(p0), np.array(p1), np.array(p2)
            nrm = np.cross(pb - pa, pc - pa)
            if np.linalg.norm(nrm) < 1e-9:
                continue
            if nrm[1] < 0:
                p1, p2 = p2, p1
                pb, pc = pc, pb
                nrm = -nrm
            nrm = nrm / np.linalg.norm(nrm)
            surf.tri(p0, p1, p2, normal=tuple(float(v) for v in nrm),
                     uv0=(p0[0] / 3.0, p0[2] / 3.0), uv1=(p1[0] / 3.0, p1[2] / 3.0),
                     uv2=(p2[0] / 3.0, p2[2] / 3.0), color=rcol)


def drape_polygon(chunks: dict, mat: str, pts_world, offset: float, col=None, uv_tile: float = 6.0,
                  seg_len: float = 28.0, y_mode: str = "drape"):
    if len(pts_world) < 3:
        return False
    try:
        poly = Polygon([(float(x), float(z)) for x, z in pts_world])
        if not poly.is_valid:
            poly = poly.buffer(0)
        if poly.is_empty:
            return False
        if poly.geom_type == "MultiPolygon":
            polys = list(poly.geoms)
        else:
            polys = [poly]
    except Exception:
        return False
    added = False
    for p in polys:
        p2 = p.segmentize(seg_len) if p.length > seg_len * 1.5 else p
        ring = [(float(x), float(z)) for x, z in list(p2.exterior.coords)[:-1]]
        if len(ring) < 3:
            continue
        tris = earclip(ring)
        if not tris:
            continue
        cx = sum(q[0] for q in ring) / len(ring)
        cz = sum(q[1] for q in ring) / len(ring)
        key = chunk_for(cx, cz)
        surf = get_surf(chunks, key, mat)
        ys = []
        for x, z in ring:
            if y_mode == "flat":
                ys.append(offset)
            elif y_mode == "water":
                ys.append(max(height_at(x, z), 0.62) + offset)
            else:
                ys.append(max(height_at(x, z), 0.62) + offset)
        for (i0, i1, i2) in tris:
            p0 = (ring[i0][0], ys[i0], ring[i0][1])
            p1 = (ring[i1][0], ys[i1], ring[i1][1])
            p2 = (ring[i2][0], ys[i2], ring[i2][1])
            add_tri_up(surf, p0, p1, p2,
                       uv=[(ring[i0][0] / uv_tile, ring[i0][1] / uv_tile),
                           (ring[i1][0] / uv_tile, ring[i1][1] / uv_tile),
                           (ring[i2][0] / uv_tile, ring[i2][1] / uv_tile)], color=col)
        added = True
    return added


def build_chunks():
    CITY_DIR.mkdir(parents=True, exist_ok=True)
    chunks = {}
    build_roads(chunks)
    for bi, b in enumerate(MAP["buildings"]):
        add_building(chunks, bi, b)
    print(f"[world] buildings added: {len(MAP['buildings'])}")
    # beaches (sand overlay)
    nb = 0
    for b in MAP["beaches"]:
        t = 0.95 + 0.08 * rnd()
        if drape_polygon(chunks, "sand", b["pts"], 0.14, col=(t, t * 0.99, t * 0.96), uv_tile=7.0, seg_len=48.0):
            nb += 1
    # high-resolution sand strip: clip each beach polygon to 24 m cells and drape it on the terrain
    # so wide beaches stay sandy instead of being hidden by the coarse DEM mesh
    nsand = 0
    cell = 24.0
    for b in MAP["beaches"]:
        try:
            poly = Polygon([(float(x), float(z)) for x, z in b["pts"]]).buffer(0).buffer(18.0, join_style=2)
        except Exception:
            continue
        if poly.is_empty:
            continue
        polys = list(poly.geoms) if poly.geom_type == "MultiPolygon" else [poly]
        for p in polys:
            minx, minz, maxx, maxz = p.bounds
            gx = math.floor(minx / cell) * cell
            while gx < maxx:
                gz = math.floor(minz / cell) * cell
                while gz < maxz:
                    cbox = box(gx, gz, gx + cell, gz + cell)
                    if p.intersects(cbox):
                        piece = p.intersection(cbox)
                        geoms = list(piece.geoms) if piece.geom_type in ("MultiPolygon", "GeometryCollection") else [piece]
                        for g2 in geoms:
                            if g2.geom_type != "Polygon" or g2.area < 3.0:
                                continue
                            ring = [(float(x), float(z)) for x, z in list(g2.exterior.coords)[:-1]]
                            if len(ring) < 3:
                                continue
                            tris = earclip(ring)
                            if not tris:
                                continue
                            cx = sum(q[0] for q in ring) / len(ring)
                            cz = sum(q[1] for q in ring) / len(ring)
                            surf = get_surf(chunks, chunk_for(cx, cz), "sand")
                            t = 0.95 + 0.07 * h01("sand%d_%d" % (int(gx), int(gz)), 4)
                            colr = (t, t * 0.99, t * 0.96)
                            for (i0, i1, i2) in tris:
                                q0, q1, q2 = ring[i0], ring[i1], ring[i2]
                                p0 = (q0[0], max(height_at(q0[0], q0[1]), 0.62) + 0.24, q0[1])
                                p1 = (q1[0], max(height_at(q1[0], q1[1]), 0.62) + 0.24, q1[1])
                                p2 = (q2[0], max(height_at(q2[0], q2[1]), 0.62) + 0.24, q2[1])
                                add_tri_up(surf, p0, p1, p2,
                                           uv=[(q0[0] / 7.0, q0[1] / 7.0), (q1[0] / 7.0, q1[1] / 7.0), (q2[0] / 7.0, q2[1] / 7.0)], color=colr)
                            nsand += 1
                    gz += cell
                gx += cell
    print(f"[world] sand strip cells: {nsand}")
    # inland waters
    nw = 0
    for w in MAP["waters"]:
        if drape_polygon(chunks, "water_inland", w["pts"], 0.16, col=(1, 1, 1), uv_tile=30.0, seg_len=70.0, y_mode="water"):
            nw += 1
    # paved/pitch landcover overlays
    nl = 0
    for lc in MAP["landcover"]:
        k = lc["kind"]
        if k == 6:
            if drape_polygon(chunks, "lc_pitch", lc["pts"], 0.13, col=(0.95, 1.0, 0.92), uv_tile=8.0, seg_len=50.0):
                nl += 1
        elif k == 7:
            if drape_polygon(chunks, "lc_asphalt", lc["pts"], 0.12, col=(0.92, 0.92, 0.94), uv_tile=8.0, seg_len=65.0):
                nl += 1
        elif k == 8:
            if drape_polygon(chunks, "lc_concrete", lc["pts"], 0.11, col=(0.92, 0.91, 0.88), uv_tile=6.0, seg_len=65.0):
                nl += 1
    print(f"[world] overlays: beaches {nb}/{len(MAP['beaches'])}, waters {nw}/{len(MAP['waters'])}, paved/pitch {nl}")
    total_tris = 0
    total_bytes = 0
    for (cx, cz), surfaces in sorted(chunks.items()):
        surfaces = {k: v for k, v in surfaces.items() if v.indices}
        if not surfaces:
            continue
        p = CITY_DIR / f"city_{cx}_{cz}.glb"
        _write_glb(p, [{"name": f"City_{cx}_{cz}", "surfaces": surfaces}], scene_name=f"City_{cx}_{cz}")
        total_tris += sum(s.count_tris() for s in surfaces.values())
        total_bytes += p.stat().st_size
    print(f"[world] city chunks: {len(chunks)}, triangles: {total_tris}, size: {total_bytes/1e6:.2f} MB")
    return len(chunks)


# --------------------------------------------------------------------------- prop scatter
def build_props():
    rng = np.random.default_rng(20261230)
    instances = {}


    def add(model: str, x: float, z: float, yaw: float = 0.0, scale: float = 1.0, y=None, floats=False):
        if y is None:
            y = 0.0 if floats else ground_y(x, z)
        instances.setdefault(model, []).append([round(x, 2), round(float(y), 2), round(z, 2),
                                                 round(float(yaw), 3), round(float(scale), 3)])

    # spatial structures
    b_polys = []
    grid = {}
    for b in MAP["buildings"]:
        pts = [(float(p[0]), float(p[1])) for p in b["pts"]]
        if len(pts) < 3:
            continue
        try:
            poly = Polygon(pts)
            if not poly.is_valid:
                poly = poly.buffer(0)
        except Exception:
            continue
        if poly.is_empty:
            continue
        b_polys.append(poly)
        minx, minz, maxx, maxz = poly.bounds
        for gx in range(int(minx // 80), int(maxx // 80) + 1):
            for gz in range(int(minz // 80), int(maxz // 80) + 1):
                grid.setdefault((gx, gz), []).append(len(b_polys) - 1)

    def inside_building(x, z):
        for idx in grid.get((int(x // 80), int(z // 80)), ()):
            if b_polys[idx].contains(Point(x, z)):
                return True
        return False

    road_lines = []
    for rd in MAP["roads"]:
        if len(rd["pts"]) >= 2:
            road_lines.append(LineString([(float(p[0]), float(p[1])) for p in rd["pts"]]))
    road_tree = STRtree(road_lines) if road_lines else None

    def road_clear(x, z, need=2.5):
        if road_tree is None:
            return True
        p = Point(x, z)
        idx = road_tree.query_nearest(p, max_distance=need)
        return len(idx) == 0

    def free(x, z, need=2.5, min_h=0.75):
        if x < MINX + 30 or x > MAXX - 30 or z < MINZ + 30 or z > MAXZ - 30:
            return False
        if height_at(x, z) < min_h:
            return False
        if inside_building(x, z):
            return False
        if not road_clear(x, z, need):
            return False
        return True

    # ---------------- export kerb samples + hotspots for the C++ map compiler (tools/cpp/ksm_map.cpp)
    build_dir = ROOT / "tools" / "build"
    build_dir.mkdir(parents=True, exist_ok=True)
    n_samples = 0
    with open(build_dir / "road_samples.txt", "w", encoding="utf-8") as fh:
        fh.write("# x z y tx tz cls off freeL freeR\n")
        for rd in MAP["roads"]:
            cls = int(rd["cls"])
            pts = rd["pts"]
            if cls > 2 or len(pts) < 2:
                continue
            off = ROAD_WIDTH[cls] * 0.5 + 0.35
            for k in range(len(pts) - 1):
                ax, az = float(pts[k][0]), float(pts[k][1])
                bx, bz = float(pts[k + 1][0]), float(pts[k + 1][1])
                dx, dz = bx - ax, bz - az
                seg = math.hypot(dx, dz)
                if seg < 2.0:
                    continue
                tx, tz = dx / seg, dz / seg
                nx, nz = -tz, tx
                d = 2.0
                while d <= seg - 1.0:
                    px, pz = ax + tx * d, az + tz * d
                    lx, lz = px + nx * off, pz + nz * off
                    rx, rz = px - nx * off, pz - nz * off
                    fl = 1 if free(lx, lz, 0.9, 0.75) else 0
                    fr = 1 if free(rx, rz, 0.9, 0.75) else 0
                    if fl or fr:
                        fh.write(f"{px:.2f} {pz:.2f} {ground_y(px, pz):.2f} {tx:.4f} {tz:.4f} {cls} {off:.2f} {fl} {fr}\n")
                        n_samples += 1
                    d += 4.0
    print(f"[props] road samples for C++ compiler: {n_samples}")
    hot_words = ("Roundabout", "Beach", "Night Market", "Downtown", "Monument", "Pier", "Port", "Market", "Bus Station", "Ferry")
    with open(build_dir / "hotspots.txt", "w", encoding="utf-8") as fh:
        fh.write("# x z radius weight\n")
        for lm in json.loads(LM_JSON.read_text(encoding="utf-8")):
            if any(w_ in lm["name"] for w_ in hot_words):
                fh.write(f"{float(lm['x']):.2f} {float(lm['z']):.2f} 170.0 6.0\n")

    beach_shapes = []
    for b in MAP["beaches"]:
        pts = [(float(p[0]), float(p[1])) for p in b["pts"]]
        if len(pts) >= 3:
            try:
                poly = Polygon(pts)
                if not poly.is_valid:
                    poly = poly.buffer(0)
                if not poly.is_empty:
                    beach_shapes.append(poly)
            except Exception:
                pass
    park_shapes = []
    for lc in MAP["landcover"]:
        if lc["kind"] in (0, 1, 2, 5):
            pts = [(float(p[0]), float(p[1])) for p in lc["pts"]]
            if len(pts) >= 3:
                try:
                    poly = Polygon(pts)
                    if not poly.is_valid:
                        poly = poly.buffer(0)
                    if not poly.is_empty:
                        park_shapes.append((lc["kind"], poly))
                except Exception:
                    pass

    # ---------------- beaches: umbrellas, loungers, huts, palms, surfboards
    # Every beach polygon gets its own budget; candidate spots are shuffled so furniture is
    # spread along the whole beach instead of clustering at one corner.
    n_u = n_l = n_hut = n_surf = n_bpalm = 0
    for bi, poly in enumerate(beach_shapes):
        area = abs(poly.area)
        b_palm = int(min(16, max(3, area / 8000.0)))
        b_u = int(min(46, max(6, area / 2600.0)))
        b_hut = 1 if area > 15000.0 else 0
        b_surf = 2 if area > 9000.0 else 0
        pbuf = poly.buffer(10.0, join_style=2)
        brng = np.random.default_rng(20261230 + bi * 131 + 7)
        cands = []
        minx, minz, maxx, maxz = poly.bounds
        gx = minx
        while gx <= maxx:
            gz = minz
            while gz <= maxz:
                px = gx + float(brng.uniform(-3, 3))
                pz = gz + float(brng.uniform(-3, 3))
                if pbuf.contains(Point(px, pz)):
                    h = height_at(px, pz)
                    if 0.9 < h < 9.0 and not inside_building(px, pz) and road_clear(px, pz, 2.0):
                        cands.append((px, pz))
                gz += 15.0
            gx += 15.0
        if not cands:
            continue
        order = brng.permutation(len(cands))
        used = []
        total = b_palm + b_u + b_hut + b_surf
        for oi in order:
            if len(used) >= total:
                break
            px, pz = cands[int(oi)]
            if any((px - ux) ** 2 + (pz - uz) ** 2 < 64.0 for ux, uz in used):
                continue
            used.append((px, pz))
            k = len(used) - 1
            if k < b_palm:
                m = ["palm_coconut_a", "palm_coconut_b", "palm_coconut_c"][k % 3]
                add(m, px, pz, float(brng.uniform(0, 6.28)), float(brng.uniform(0.85, 1.12)))
                n_bpalm += 1
            elif k < b_palm + b_u:
                yo = float(brng.uniform(0, 6.28))
                add("beach_umbrella" if brng.random() < 0.62 else "beach_umbrella_blue", px, pz, yo, 1.0)
                lx = px + math.cos(yo) * 1.7
                lz = pz + math.sin(yo) * 1.7
                add("sun_lounger", lx, lz, yo + 1.57, 1.0)
                if brng.random() < 0.62:
                    add("sun_lounger", lx + 1.1, lz + 0.2, yo + 1.57, 1.0)
                    n_l += 2
                else:
                    n_l += 1
                n_u += 1
            elif k < b_palm + b_u + b_hut:
                add("beach_hut", px, pz, float(brng.uniform(0, 6.28)), 1.0)
                n_hut += 1
            else:
                add("surfboard", px, pz, float(brng.uniform(0, 6.28)), 1.0)
                n_surf += 1
    print(f"[props] beach props: umbrellas {n_u}, loungers {n_l}, huts {n_hut}, surfboards {n_surf}, palms {n_bpalm}")

    # ---------------- palm / tropical trees along roads
    n_road_palm = n_road_tree = 0
    for attempt in range(6200):
        if n_road_palm >= 720 and n_road_tree >= 170:
            break
        rd = MAP["roads"][int(rng.integers(0, len(MAP["roads"])))]
        cls = int(rd["cls"])
        if cls > 3 or len(rd["pts"]) < 2:
            continue
        pts = rd["pts"]
        k = int(rng.integers(0, len(pts) - 1))
        a = pts[k]; b = pts[k + 1]
        dx, dz = float(b[0] - a[0]), float(b[1] - a[1])
        seg = math.hypot(dx, dz)
        if seg < 1.0:
            continue
        t = rng.random()
        px = float(a[0]) + dx * t
        pz = float(a[1]) + dz * t
        side = -1.0 if rng.random() < 0.5 else 1.0
        off = ROAD_WIDTH[cls] * 0.5 + float(rng.uniform(2.8, 7.5))
        nx, nz = -dz / seg * side, dx / seg * side
        qx, qz = px + nx * off, pz + nz * off
        if not free(qx, qz, 2.2, 0.8):
            continue
        if rng.random() < 0.74 and n_road_palm < 720:
            m = ["palm_coconut_a", "palm_coconut_b", "palm_coconut_c"][int(rng.integers(0, 3))]
            add(m, qx, qz, float(rng.uniform(0, 6.28)), float(rng.uniform(0.85, 1.18)))
            n_road_palm += 1
        elif n_road_tree < 170:
            m = ["tree_tropical_a", "tree_tropical_b", "tree_tropical_c"][int(rng.integers(0, 3))]
            add(m, qx, qz, float(rng.uniform(0, 6.28)), float(rng.uniform(0.85, 1.15)))
            n_road_tree += 1
    print(f"[props] roadside: palms {n_road_palm}, trees {n_road_tree}")

    # ---------------- parks / forest / grass scatter
    n_trees = n_bush = n_banana = n_fern = n_palm_park = n_sala = 0
    target_trees, target_bush, target_banana, target_fern, target_palm_park = 520, 280, 70, 110, 190
    for kind, poly in park_shapes:
        minx, minz, maxx, maxz = poly.bounds
        if (maxx - minx) > 3200 or (maxz - minz) > 3200:
            step = 110.0
        else:
            step = 46.0
        gx = minx
        while gx <= maxx:
            gz = minz
            while gz <= maxz:
                px = gx + float(rng.uniform(-step * 0.4, step * 0.4))
                pz = gz + float(rng.uniform(-step * 0.4, step * 0.4))
                if poly.contains(Point(px, pz)) and free(px, pz, 2.5, 0.85):
                    r = rng.random()
                    if kind == 1:  # forest
                        if r < 0.5 and n_trees < target_trees:
                            add(["tree_tropical_a", "tree_tropical_c", "tree_tropical_b"][int(rng.integers(0, 3))],
                                px, pz, float(rng.uniform(0, 6.28)), float(rng.uniform(1.0, 1.35)))
                            n_trees += 1
                        elif r < 0.62 and n_bush < target_bush:
                            add(["bush_a", "bush_b"][int(rng.integers(0, 2))], px, pz, float(rng.uniform(0, 6.28)),
                                float(rng.uniform(0.9, 1.5)))
                            n_bush += 1
                        elif r < 0.7 and n_palm_park < target_palm_park:
                            add("palm_coconut_a", px, pz, float(rng.uniform(0, 6.28)), float(rng.uniform(0.9, 1.2)))
                            n_palm_park += 1
                    elif kind == 2:  # scrub
                        if r < 0.42 and n_bush < target_bush:
                            add(["bush_a", "bush_b", "fern_cluster"][int(rng.integers(0, 3))], px, pz,
                                float(rng.uniform(0, 6.28)), float(rng.uniform(0.8, 1.4)))
                            n_bush += 1
                        elif r < 0.55 and n_trees < target_trees:
                            add("tree_tropical_c", px, pz, float(rng.uniform(0, 6.28)), float(rng.uniform(0.8, 1.1)))
                            n_trees += 1
                    else:  # grass / park / farmland
                        if r < 0.3 and n_palm_park < target_palm_park:
                            add(["palm_coconut_a", "palm_coconut_b", "palm_travelers"][int(rng.integers(0, 3))],
                                px, pz, float(rng.uniform(0, 6.28)), float(rng.uniform(0.85, 1.15)))
                            n_palm_park += 1
                        elif r < 0.44 and n_fern < target_fern:
                            add("fern_cluster", px, pz, float(rng.uniform(0, 6.28)), float(rng.uniform(0.9, 1.5)))
                            n_fern += 1
                        elif r < 0.54 and n_banana < target_banana:
                            add("banana_plant", px, pz, float(rng.uniform(0, 6.28)), float(rng.uniform(0.9, 1.25)))
                            n_banana += 1
                        elif r < 0.62 and n_sala < 6:
                            add("sala_shelter", px, pz, float(rng.uniform(0, 6.28)), 1.0)
                            n_sala += 1
                        elif r < 0.76 and n_trees < target_trees:
                            add(["tree_tropical_a", "tree_tropical_b", "tree_tropical_c"][int(rng.integers(0, 3))],
                                px, pz, float(rng.uniform(0, 6.28)), float(rng.uniform(0.9, 1.2)))
                            n_trees += 1
                gz += step
            gx += step
    print(f"[props] green areas: trees {n_trees}, palms {n_palm_park}, bushes {n_bush}, ferns {n_fern}, banana {n_banana}, sala {n_sala}")

    # ---------------- street lamps along main roads
    n_lamp = n_lamp2 = 0
    cap_lamps = 230
    for ri, rd in enumerate(MAP["roads"]):
        cls = int(rd["cls"])
        if cls > 2 or len(rd["pts"]) < 2 or n_lamp + n_lamp2 >= cap_lamps:
            continue
        pts = rd["pts"]
        # cumulative length
        acc = rng.uniform(0, 30.0)
        prev = None
        s = 0.0
        for k in range(len(pts) - 1):
            a = pts[k]; b = pts[k + 1]
            ax, az = float(a[0]), float(a[1])
            bx, bz = float(b[0]), float(b[1])
            dx, dz = bx - ax, bz - az
            seg = math.hypot(dx, dz)
            if seg < 0.05:
                continue
            pos = 0.0
            while pos < seg and n_lamp + n_lamp2 < cap_lamps:
                if s + pos >= acc:
                    t = pos / seg
                    px = ax + dx * t; pz = az + dz * t
                    side = -1.0 if ((n_lamp + n_lamp2) % 2 == 0) else 1.0
                    nx, nz = -dz / seg * side, dx / seg * side
                    off = ROAD_WIDTH[cls] * 0.5 + SIDEWALK_W.get(cls, 1.5) * 0.55
                    qx, qz = px + nx * off, pz + nz * off
                    if 0.7 < height_at(qx, qz) and not inside_building(qx, qz):
                        yaw = math.atan2(-nx, -nz) + float(rng.uniform(-0.15, 0.15))
                        if cls == 0 and (n_lamp2 % 2 == 0):
                            add("street_lamp_double", qx, qz, yaw, 1.0)
                            n_lamp2 += 1
                        else:
                            add("street_lamp", qx, qz, yaw, 1.0)
                            n_lamp += 1
                    acc += 46.0 + float(rng.uniform(-6, 10))
                pos += 4.0
            s += seg
    print(f"[props] street lamps: single {n_lamp}, double {n_lamp2}")

    # ---------------- market stalls near Phsar Leu & beaches
    landmarks = json.loads(LM_JSON.read_text(encoding="utf-8"))
    n_stall = 0
    def scatter_near(anchor_x, anchor_z, count, model, rmin, rmax, bases=None):
        nonlocal n_stall
        placed = 0
        for _ in range(count * 30):
            if placed >= count:
                break
            a = float(rng.uniform(0, 6.28))
            r = float(rng.uniform(rmin, rmax))
            px = anchor_x + math.cos(a) * r
            pz = anchor_z + math.sin(a) * r
            if free(px, pz, 3.5, 0.8):
                add(model, px, pz, float(rng.uniform(0, 6.28)), float(rng.uniform(0.92, 1.08)))
                placed += 1
                n_stall += 1
        return placed

    for lm in landmarks:
        if lm["type"] == "market":
            scatter_near(lm["x"], lm["z"], 12, "market_stall", 78.0, 105.0)
        if lm["type"] == "beach" and lm["name"] in ("Ochheuteal Beach", "Serendipity Beach", "Otres Beach", "Sokha Beach"):
            scatter_near(lm["x"], lm["z"], 4, "market_stall", 45.0, 85.0)
    print(f"[props] market stalls: {n_stall}")

    # ---------------- boats in the sea near beaches / pier / port
    def find_sea_near(x, z, rmin=80.0, rmax=600.0):
        cands = []
        for _ in range(260):
            a = float(rng.uniform(0, 6.28))
            r = float(rng.uniform(rmin, rmax))
            px = x + math.cos(a) * r
            pz = z + math.sin(a) * r
            if px < MINX + 20 or px > MAXX - 20 or pz < MINZ + 20 or pz > MAXZ - 20:
                continue
            if height_at(px, pz) < -0.25:
                cands.append((r, px, pz))
        if not cands:
            return None
        cands.sort(key=lambda c: c[0])
        c = cands[int(rng.integers(0, min(6, len(cands))))]
        return (c[1], c[2])

    boat_specs = [
        ("Serendipity Pier", "speed_boat", 4, 85.0, 420.0),
        ("Sokha Beach", "speed_boat", 2, 130.0, 520.0),
        ("Otres Beach", "longtail_boat", 3, 120.0, 520.0),
        ("Ochheuteal Beach", "longtail_boat", 3, 120.0, 520.0),
        ("Hawaii Beach", "longtail_boat", 2, 120.0, 520.0),
        ("Victory Beach", "longtail_boat", 2, 120.0, 520.0),
        ("Ream National Park", "fishing_boat", 2, 250.0, 1200.0),
        ("Sihanoukville Autonomous Port", "fishing_boat", 2, 170.0, 700.0),
    ]
    n_boats = 0
    for lname, model, count, rmin, rmax in boat_specs:
        lm = next((l for l in landmarks if l["name"] == lname), None)
        if lm is None:
            continue
        placed = 0
        for _ in range(count * 20):
            if placed >= count:
                break
            sp = find_sea_near(lm["x"], lm["z"], rmin, rmax)
            if sp is None:
                continue
            h0 = height_at(sp[0], sp[1])
            if h0 < -0.22:
                add(model, sp[0], sp[1], float(rng.uniform(0, 6.28)), float(rng.uniform(0.9, 1.15)), floats=True)
                placed += 1
                n_boats += 1
    print(f"[props] boats: {n_boats}")

    # ---------------- benches / bins near landmarks & beaches
    n_bench = n_bin = n_flagpole = n_bollard = 0
    for lm in landmarks:
        if lm["type"] in ("beach", "hill_view", "golden_lions", "golden_lion_one", "dragon", "monument", "city_sign", "pier"):
            for _ in range(24):
                if n_bench >= 34 and n_bin >= 18:
                    break
                a = float(rng.uniform(0, 6.28))
                r = float(rng.uniform(13.0, 34.0))
                px = lm["x"] + math.cos(a) * r
                pz = lm["z"] + math.sin(a) * r
                if not free(px, pz, 2.0, 0.8):
                    continue
                if n_bench < 34:
                    add("bench", px, pz, float(rng.uniform(0, 6.28)), 1.0)
                    n_bench += 1
                elif n_bin < 18:
                    add("bin", px + 1.2, pz + 0.4, 0.0, 1.0)
                    n_bin += 1
    # bollards near Golden Lions & city sign
    for lname in ("Two Golden Lions Roundabout", "Downtown Sihanoukville"):
        lm = next((l for l in landmarks if l["name"] == lname), None)
        if lm is None:
            continue
        for k in range(10):
            a = k / 10.0 * 6.283
            r = 12.5 if lname.startswith("Two") else 11.0
            px = lm["x"] + math.cos(a) * r
            pz = lm["z"] + math.sin(a) * r
            if height_at(px, pz) > 0.7 and not inside_building(px, pz):
                add("bollard", px, pz, 0.0, 1.0)
                n_bollard += 1
    # flag poles at hill view & monument & city sign entrances
    for lname in ("Wat Leu", "Ream National Park", "Sihanoukville Railway Station", "Kbal Chhay Waterfall"):
        lm = next((l for l in landmarks if l["name"] == lname), None)
        if lm is None:
            continue
        for _ in range(20):
            px = lm["x"] + float(rng.uniform(-35, 35))
            pz = lm["z"] + float(rng.uniform(-35, 35))
            if free(px, pz, 3.0, 0.8):
                add("flag_pole", px, pz, float(rng.uniform(0, 6.28)), 1.0)
                n_flagpole += 1
                break
    print(f"[props] benches {n_bench}, bins {n_bin}, bollards {n_bollard}, flagpoles {n_flagpole}")

    # ---------------- mangroves near coast / wetlands
    n_mangrove = 0
    coast = np.asarray(Image.open(TEX_DIR / "coast_mask.png").convert("RGB")) if (TEX_DIR / "coast_mask.png").exists() else None
    if coast is not None:
        N = coast.shape[0]
        for _ in range(2600):
            if n_mangrove >= 34:
                break
            x = float(rng.uniform(MINX + 100, MAXX - 100))
            z = float(rng.uniform(MINZ + 100, MAXZ - 100))
            h = height_at(x, z)
            if not (0.6 < h < 3.2):
                continue
            u = int((x - MINX) / (MAXX - MINX) * (N - 1))
            v = int((z - MINZ) / (MAXZ - MINZ) * (N - 1))
            r, g, b = coast[v, u]
            if r > 50 or g < 10:  # not land or not shallow sea nearby
                continue
            if not free(x, z, 3.0, 0.6):
                continue
            add("mangrove", x, z, float(rng.uniform(0, 6.28)), float(rng.uniform(0.8, 1.2)))
            n_mangrove += 1
    print(f"[props] mangroves: {n_mangrove}")

    # ---------------- coastal greenery behind the main beaches (fills the strip between road and sand)
    n_coast = 0
    for lname in ("Ochheuteal Beach", "Serendipity Beach", "Sokha Beach", "Otres Beach",
                  "Independence Beach", "Hawaii Beach", "Victory Beach", "Otres 2 Beach"):
        lm = next((l for l in landmarks if l["name"] == lname), None)
        if lm is None:
            continue
        placed_p = placed_t = 0
        for _ in range(500):
            if placed_p >= 18 and placed_t >= 10:
                break
            a = float(rng.uniform(0, 6.28))
            r = float(rng.uniform(35, 190))
            px = lm["x"] + math.cos(a) * r
            pz = lm["z"] + math.sin(a) * r
            if not free(px, pz, 3.0, 1.0):
                continue
            if height_at(px, pz) > 12.0:
                continue
            if placed_p < 18:
                add(["palm_coconut_a", "palm_coconut_b", "palm_coconut_c"][placed_p % 3], px, pz,
                    float(rng.uniform(0, 6.28)), float(rng.uniform(0.85, 1.2)))
                placed_p += 1
                n_coast += 1
            elif placed_t < 10:
                add(["tree_tropical_a", "tree_tropical_b", "tree_tropical_c"][placed_t % 3], px, pz,
                    float(rng.uniform(0, 6.28)), float(rng.uniform(0.85, 1.15)))
                placed_t += 1
                n_coast += 1
    print(f"[props] coastal greenery: {n_coast}")

    # ---------------- hero palms around landmark plazas (roundabout, monument, downtown, hill)
    n_hero = 0
    for lname, radius, count in (("Two Golden Lions Roundabout", 31.0, 20), ("Cambodia-Vietnam Friendship Monument", 27.0, 10),
                                 ("Downtown Sihanoukville", 23.0, 8), ("Victory Hill", 26.0, 8)):
        lm = next((l for l in landmarks if l["name"] == lname), None)
        if lm is None:
            continue
        for k in range(count):
            a = k / float(count) * 6.2832 + h01(lname + str(k), 3)
            r = radius + 4.0 * h01(lname + str(k), 5)
            px = lm["x"] + math.cos(a) * r
            pz = lm["z"] + math.sin(a) * r
            if free(px, pz, 2.6, 0.75):
                m = ["palm_coconut_a", "palm_coconut_b", "palm_coconut_c"][k % 3]
                add(m, px, pz, float(rng.uniform(0, 6.28)), float(rng.uniform(0.95, 1.25)))
                n_hero += 1
    print(f"[props] hero plaza palms: {n_hero}")

    # ---------------- lush Golden Lions roundabout island: palm ring + flowering bushes
    n_island = 0
    lm_rb = next((l for l in landmarks if l["name"] == "Two Golden Lions Roundabout"), None)
    if lm_rb is not None:
        for k in range(11):
            a = k / 11.0 * 6.2832 + 0.23
            r = 10.9 + 1.3 * h01("rbpalm" + str(k), 2)
            px = lm_rb["x"] + math.cos(a) * r
            pz = lm_rb["z"] + math.sin(a) * r
            if height_at(px, pz) > 0.6 and not inside_building(px, pz):
                m = ["palm_coconut_a", "palm_coconut_b", "palm_coconut_c"][k % 3]
                add(m, px, pz, a + 1.2 + float(rng.uniform(-0.4, 0.4)), float(rng.uniform(0.74, 0.94)))
                n_island += 1
        for k in range(16):
            a = k / 16.0 * 6.2832 + 0.31
            r = 11.6 + 0.9 * h01("rbbush" + str(k), 2)
            px = lm_rb["x"] + math.cos(a) * r
            pz = lm_rb["z"] + math.sin(a) * r
            if height_at(px, pz) > 0.6 and not inside_building(px, pz):
                add(["bush_a", "bush_b", "fern_cluster"][k % 3], px, pz, float(rng.uniform(0, 6.28)), float(rng.uniform(0.7, 1.0)))
                n_island += 1
    print(f"[props] roundabout island plants: {n_island}")

    # ---------------- parked vehicles placed by the C++ map compiler (tools/cpp/ksm_map)
    veh_path = ROOT / "assets" / "map" / "vehicles.json"
    if veh_path.exists():
        try:
            veh = json.loads(veh_path.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"[props] WARNING: vehicles.json unreadable: {exc}")
            veh = {"instances": []}
        n_veh = 0
        for item in veh.get("instances", []):
            name, vx, vy, vz, vyaw, vsc = item
            instances.setdefault(str(name), []).append([round(float(vx), 2), round(float(vy), 2), round(float(vz), 2),
                                                         round(float(vyaw), 3), round(float(vsc), 3)])
            n_veh += 1
        print(f"[props] vehicles from C++ map compiler: {n_veh}")

    # ---------------- write props.json
    models = sorted(instances.keys())
    flat = []
    counts = {}
    for mi, m in enumerate(models):
        counts[m] = len(instances[m])
        for inst in instances[m]:
            flat.append([mi] + inst)
    out = {"models": models, "instances": flat}
    PROPS_JSON.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    total = len(flat)
    print(f"[props] wrote {PROPS_JSON.name}: {total} instances of {len(models)} GLB models")
    print("[props] " + ", ".join(f"{m}:{counts[m]}" for m in models))
    return total


def write_manifest():
    # Explicit chunk list for exported builds (directory listing is not reliable inside an APK).
    out = {
        "terrain": sorted(p.name for p in WORLD_DIR.glob("*.glb")),
        "city": sorted(p.name for p in CITY_DIR.glob("*.glb")),
    }
    MANIFEST_JSON.write_text(json.dumps(out, indent=0), encoding="utf-8")
    print(f"[manifest] {len(out['terrain'])} terrain, {len(out['city'])} city chunks")


def main():
    build_terrain()
    build_chunks()
    build_props()
    write_manifest()


if __name__ == "__main__":
    main()
