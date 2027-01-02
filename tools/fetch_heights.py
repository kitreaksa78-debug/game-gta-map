#!/usr/bin/env python3
"""Download real building heights for the Kampong Som game area from the open
Google Open Buildings 2.5D Temporal dataset (year 2023, CC-BY 4.0 / ODbL 1.0).

Source bucket: gs://open-buildings-temporal-data/v1/geotiffs/... (anonymous)
Manifest: v1/manifests/31_EPSG_32648_2023_06_30.json (UTM 48N)

Outputs:
  tools/build/bld_heights.npz            (5 m height grid in UTM 48N + transform)
  assets/map/building_heights.txt        (one line per map building: index height_m)
"""
import json
import math
import os
import struct
import sys

import numpy as np
import rasterio
from rasterio.windows import from_bounds

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = "https://storage.googleapis.com/open-buildings-temporal-data/v1/manifests/31_EPSG_32648_2023_06_30.json"
STEP = 5.0  # metres per grid cell


def utm48n(lat, lon):
    """WGS84 lat/lon (deg) -> UTM zone 48N easting/northing (m), numpy friendly."""
    a, f, k0 = 6378137.0, 1 / 298.257223563, 0.9996
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    lat = np.radians(np.asarray(lat, dtype=np.float64))
    lon = np.radians(np.asarray(lon, dtype=np.float64))
    lon0 = math.radians(105.0)
    N = a / np.sqrt(1 - e2 * np.sin(lat) ** 2)
    T = np.tan(lat) ** 2
    C = ep2 * np.cos(lat) ** 2
    A = np.cos(lat) * (lon - lon0)
    M = a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * lat
             - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * np.sin(2 * lat)
             + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * np.sin(4 * lat)
             - (35 * e2 ** 3 / 3072) * np.sin(6 * lat))
    E = k0 * N * (A + (1 - T + C) * A ** 3 / 6 + (5 - 18 * T + T ** 2 + 72 * C - 58 * ep2) * A ** 5 / 120) + 500000.0
    Nn = k0 * (M + N * np.tan(lat) * (A ** 2 / 2 + (5 - T + 9 * C + 4 * C ** 2) * A ** 4 / 24
                                        + (61 - 58 * T + T ** 2 + 600 * C - 330 * ep2) * A ** 6 / 720))
    return E, Nn


def read_map(path):
    d = open(path, "rb").read()
    off = 0

    def rd(fmt):
        nonlocal off
        v = struct.unpack_from(fmt, d, off)
        off += struct.calcsize(fmt)
        return v[0] if len(v) == 1 else v

    off += 8
    rd("<I")
    lat0, lon0 = rd("<dd")
    min_x, max_x, min_z, max_z = rd("<ffff")
    gn = rd("<I")
    off += gn * gn * 4
    names_len = rd("<I")
    off += names_len
    nr, nrp = rd("<II")
    off += nr * 16 + nrp * 8
    nb, nbp = rd("<II")
    blds = []
    for i in range(nb):
        name_off = rd("<i")
        kind, style, roof, _ = rd("<BBBB")
        floors, _ = rd("<HH")
        height, cx, cz = rd("<fff")
        first, cnt = rd("<II")
        blds.append((i, cx, cz, height, floors, kind, style, roof))
    return dict(lat0=lat0, lon0=lon0, min_x=min_x, max_x=max_x, min_z=min_z, max_z=max_z), blds


def main():
    meta, blds = read_map(os.path.join(ROOT, "assets/map/kampong_som.bin"))
    # world metres -> lat/lon (same linear mapping the game uses)
    lat0, lon0 = meta["lat0"], meta["lon0"]
    m_lon = 111320.0 * math.cos(math.radians(lat0))
    m_lat = 110574.0
    # building centroids already stored in world metres (x east, z south)
    cx = np.array([b[1] for b in blds], dtype=np.float64)
    cz = np.array([b[2] for b in blds], dtype=np.float64)
    lon = lon0 + cx / m_lon
    lat = lat0 - cz / m_lat
    E, N = utm48n(lat, lon)

    # AOI grid in UTM 48N (whole game world + margin)
    margin = 400.0
    clon = lon0 + np.array([meta["min_x"], meta["max_x"]]) / m_lon
    clat = lat0 - np.array([meta["min_z"], meta["max_z"]]) / m_lat
    CE, CN = utm48n(clat, clon)
    e0 = math.floor((min(float(E.min()), float(CE.min())) - margin) / STEP) * STEP
    e1 = math.ceil((max(float(E.max()), float(CE.max())) + margin) / STEP) * STEP
    n0 = math.floor((min(float(N.min()), float(CN.min())) - margin) / STEP) * STEP
    n1 = math.ceil((max(float(N.max()), float(CN.max())) + margin) / STEP) * STEP
    W = int(round((e1 - e0) / STEP))
    H = int(round((n1 - n0) / STEP))
    print(f"[heights] AOI UTM E {e0:.0f}..{e1:.0f}  N {n0:.0f}..{n1:.0f}  grid {W}x{H} @ {STEP} m")

    hgrid = np.zeros((H, W), dtype=np.float32)   # building height (m)
    pgrid = np.zeros((H, W), dtype=np.float32)   # building presence (0..1)

    import urllib.request
    with urllib.request.urlopen(MANIFEST, timeout=60) as resp:
        man = json.loads(resp.read())
    pre = man["uriPrefix"].replace("gs://", "https://storage.googleapis.com/")
    base = pre.rsplit("/", 1)[0] + "/"
    prefix_tok = pre.rsplit("/", 1)[1]
    tiles = []
    for ts in man["tilesets"]:
        for src in ts["sources"]:
            a = src["affineTransform"]; d = src["dimensions"]
            x0 = a["translateX"]; y0 = a["translateY"]
            x1 = x0 + d["width"] * a["scaleX"]; y1 = y0 + d["height"] * a["scaleY"]
            if x1 > e0 and x0 < e1 and y1 > n0 and y0 < n1:
                tiles.append((base + prefix_tok + src["uris"][0], x0, y0, x1, y1))
    print(f"[heights] {len(tiles)} tiles to read")

    # grid cell centre coordinates
    ge = e0 + (np.arange(W) + 0.5) * STEP
    gn_ = n1 - (np.arange(H) + 0.5) * STEP  # row 0 = north edge

    for url, x0, ytop, x1, ybot in tiles:
        # sub-window of the global grid covered by this tile (ytop > ybot)
        c0 = max(0, int(math.floor((x0 - e0) / STEP)))
        c1 = min(W, int(math.ceil((x1 - e0) / STEP)))
        r0 = max(0, int(math.floor((n1 - ytop) / STEP)))
        r1 = min(H, int(math.ceil((n1 - ybot) / STEP)))
        if c1 <= c0 or r1 <= r0:
            continue
        sw, sh = c1 - c0, r1 - r0
        # window in tile bounds (x0..x1, bottom..top)
        bx0, by0, bx1, by1 = max(x0, e0 + c0 * STEP), max(ybot, n1 - r1 * STEP), min(x1, e0 + c1 * STEP), min(ytop, n1 - r0 * STEP)
        with rasterio.open(url) as ds:
            win = from_bounds(bx0, by0, bx1, by1, ds.transform)
            arr = ds.read([2, 3], window=win, out_shape=(2, sh, sw), boundless=True, fill_value=0)
        hh = arr[0].astype(np.float32)
        pp = arr[1].astype(np.float32)
        hh[(hh < 0) | (hh > 120)] = 0.0
        pp[(pp < 0) | (pp > 1.5)] = 0.0
        np.maximum(hgrid[r0:r1, c0:c1], hh, out=hgrid[r0:r1, c0:c1])
        np.maximum(pgrid[r0:r1, c0:c1], pp, out=pgrid[r0:r1, c0:c1])
        print(f"[heights]   read {os.path.basename(url)} -> {sh}x{sw}  max {hh.max():.1f} m, built cells {(hh > 2).sum()}")

    os.makedirs(os.path.join(ROOT, "tools/build"), exist_ok=True)
    np.savez_compressed(os.path.join(ROOT, "tools/build/bld_heights.npz"),
                        h=hgrid, p=pgrid, e0=e0, n1=n1, step=STEP, W=W, H=H)
    built_cells = int((hgrid > 2).sum())
    print(f"[heights] grid saved: {built_cells} cells with height > 2 m, max {hgrid.max():.1f} m")

    # sample for each building: max height in a small window around the centroid
    rad = 8.0
    out = []
    matched = 0
    for i, (bi, bx, bz, bh, bfl, bkind, bstyle, broof) in enumerate(blds):
        e, n = E[i], N[i]
        c = int((e - e0) / STEP); r = int((n1 - n) / STEP)
        rr = int(math.ceil(rad / STEP))
        cs, ce = max(0, c - rr), min(W, c + rr + 1)
        rs, re = max(0, r - rr), min(H, r + rr + 1)
        hmax = float(hgrid[rs:re, cs:ce].max()) if (ce > cs and re > rs) else 0.0
        if hmax >= 2.5:
            matched += 1
        else:
            hmax = 0.0
        out.append((bi, hmax, bh, bfl, bkind))
    path = os.path.join(ROOT, "assets/map/building_heights.txt")
    with open(path, "w") as f:
        for bi, hmm, bh, bfl, bkind in out:
            f.write(f"{bi} {hmm:.1f}\n")
    print(f"[heights] wrote {path}: {matched}/{len(blds)} buildings have a real height")


if __name__ == "__main__":
    sys.exit(main())
