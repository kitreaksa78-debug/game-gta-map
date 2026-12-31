#!/usr/bin/env python3
"""Render the whole Kampong Som map as a PNG overview for the in-game full-map screen.

The texture bakes land/sea, beaches, inland water, real OSM building footprints and the
real road network (by road class) into assets/map/full_map.png. The game overlays live
markers (player, destination, route, landmarks) on top of it.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_world as g  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "assets/map/full_map.png"
SIZE = 1400

MINX, MAXX, MINZ, MAXZ = g.MINX, g.MAXX, g.MINZ, g.MAXZ


def to_px(x: float, z: float):
    return ((x - MINX) / (MAXX - MINX) * SIZE, (z - MINZ) / (MAXZ - MINZ) * SIZE)


def main() -> None:
    H = g.H
    # DEM raster upscaled to the texture size
    himg = Image.fromarray(np.ascontiguousarray(H, dtype=np.float32), mode="F").resize((SIZE, SIZE), Image.BILINEAR)
    ha = np.asarray(himg)
    img = np.zeros((SIZE, SIZE, 3), np.float32)
    img[:, :] = (0.055, 0.19, 0.28)
    img[(ha >= 0.4) & (ha < 5.0)] = (0.46, 0.45, 0.34)      # coastal low land / sand edge
    img[(ha >= 5.0) & (ha < 30.0)] = (0.15, 0.30, 0.19)     # town low land
    img[(ha >= 30.0) & (ha < 95.0)] = (0.12, 0.26, 0.17)    # hills
    img[ha >= 95.0] = (0.18, 0.27, 0.17)                    # high hills
    # subtle hill shading from the DEM gradient
    gy, gx = np.gradient(ha)
    shade = np.clip(1.0 - (gx + gy) * 0.09, 0.78, 1.28)
    img *= shade[..., None]
    base = Image.fromarray(np.clip(img * 255.0, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")

    overlay = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    dr = ImageDraw.Draw(overlay)

    # beaches
    for b in g.MAP["beaches"]:
        pts = [to_px(float(x), float(z)) for x, z in b["pts"]]
        if len(pts) >= 3:
            dr.polygon(pts, fill=(214, 196, 146, 235))

    # inland water
    for w in g.MAP["waters"]:
        pts = [to_px(float(x), float(z)) for x, z in w["pts"]]
        if len(pts) >= 3:
            dr.polygon(pts, fill=(36, 98, 122, 235))

    # real OSM building footprints (thin light dots / blocks)
    nb = 0
    for b in g.MAP["buildings"]:
        pts = [to_px(float(x), float(z)) for x, z in b["pts"]]
        if len(pts) >= 3:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            if (max(xs) - min(xs)) < 0.6 and (max(ys) - min(ys)) < 0.6:
                continue
            dr.polygon(pts, fill=(186, 180, 166, 220))
            nb += 1

    # road network by class (same colour language as the radar minimap)
    road_style = {
        0: ((252, 198, 84, 255), 3.4),
        1: ((248, 214, 118, 250), 2.5),
        2: ((232, 232, 226, 240), 1.9),
        3: ((214, 218, 222, 230), 1.4),
        4: ((196, 202, 208, 210), 1.0),
        5: ((170, 176, 168, 0), 0.0),
    }
    for rd in g.MAP["roads"]:
        cls = int(rd["cls"])
        st = road_style.get(cls)
        if st is None or st[1] <= 0.0:
            continue
        pts = rd["pts"]
        if len(pts) < 2:
            continue
        col, wpx = st
        xy = [to_px(float(x), float(z)) for x, z in pts]
        dr.line(xy, fill=col, width=max(1, int(round(wpx))), joint="curve")

    out = Image.alpha_composite(base, overlay).convert("RGB")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT, optimize=True)
    print(f"[fullmap] {OUT.name}: {SIZE}x{SIZE}, buildings {nb}, roads {len(g.MAP['roads'])}, {OUT.stat().st_size/1024:.0f} KB")


if __name__ == "__main__":
    main()
