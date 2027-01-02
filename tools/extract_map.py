#!/usr/bin/env python3
"""Extract the real Kampong Som / Sihanoukville map from OpenStreetMap.

Input : Geofabrik Cambodia extract (cambodia-latest.osm.pbf)
Output: assets/map/kampong_som.bin   (compact binary map for Godot)
        assets/map/landmarks.json    (curated real landmarks / destinations)
        assets/textures/coast_mask.png (R land, G shallow sea, B shore foam)
        assets/map/terrain_meta.json (grid meta for world GLB builder)

Data (c) OpenStreetMap contributors, ODbL 1.0.
Elevation: AWS Terrain Tiles (Mapzen terrarium, public domain-ish open data).
Usage: python3 tools/extract_map.py /tmp/cambodia.osm.pbf
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import struct
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import linemerge, polygonize, unary_union

ROOT = Path(__file__).resolve().parents[1]
MAP_DIR = ROOT / "assets/map"
TEX_DIR = ROOT / "assets/textures"

# Map area: Krong Preah Sihanouk (Sihanoukville / Kampong Som) mainland
LAT_MIN, LAT_MAX = 10.49, 10.76
LON_MIN, LON_MAX = 103.40, 103.68
LAT0 = (LAT_MIN + LAT_MAX) * 0.5
LON0 = (LON_MIN + LON_MAX) * 0.5
M_LAT = 110574.0
M_LON = 111320.0 * math.cos(math.radians(LAT0))
GRID_N = 193
COAST_MASK_SIZE = 1024


def to_world(lon: float, lat: float) -> tuple[float, float]:
    return (lon - LON0) * M_LON, (LAT0 - lat) * M_LAT


def to_latlon(x: float, z: float) -> tuple[float, float]:
    return LAT0 - z / M_LAT, LON0 + x / M_LON


# Curated real landmarks / destinations (coordinates from OSM / verified).
LANDMARKS = [
    {"name": "Two Golden Lions Roundabout", "name_km": "រង្វង់មូលតោពីរ", "type": "golden_lions",
     "lat": 10.61064, "lon": 103.52364, "clear_r": 26, "dest": True, "yaw": 0.0},
    {"name": "Serendipity Beach", "name_km": "ឆ្នេរសេរិនឌីពីធី", "type": "beach",
     "lat": 10.60467, "lon": 103.52479, "clear_r": 0, "dest": True, "yaw": 0.0},
    {"name": "Ochheuteal Beach", "name_km": "ឆ្នេរអូរឈើទាល", "type": "beach",
     "lat": 10.59366, "lon": 103.53617, "clear_r": 0, "dest": True, "yaw": 0.0},
    {"name": "Otres Beach", "name_km": "ឆ្នេរអូរត្រេះ", "type": "beach",
     "lat": 10.57550, "lon": 103.54917, "clear_r": 0, "dest": True, "yaw": 0.0},
    {"name": "Otres 2 Beach", "name_km": "ឆ្នេរអូរត្រេះ ២", "type": "beach",
     "lat": 10.55787, "lon": 103.55959, "clear_r": 0, "dest": True, "yaw": 0.0},
    {"name": "Sokha Beach", "name_km": "ឆ្នេរសុខា", "type": "beach",
     "lat": 10.60882, "lon": 103.50698, "clear_r": 0, "dest": True, "yaw": 0.0},
    {"name": "Independence Beach", "name_km": "ឆ្នេរឯករាជ្យ", "type": "beach",
     "lat": 10.61635, "lon": 103.49475, "clear_r": 0, "dest": True, "yaw": 0.0},
    {"name": "Hawaii Beach", "name_km": "ឆ្នេរហាវៃ", "type": "beach",
     "lat": 10.63203, "lon": 103.49841, "clear_r": 0, "dest": True, "yaw": 0.0},
    {"name": "Victory Beach", "name_km": "ឆ្នេរជ័យជំនះ", "type": "beach",
     "lat": 10.63311, "lon": 103.49934, "clear_r": 0, "dest": True, "yaw": 0.0},
    {"name": "Ratanak Beach", "name_km": "ឆ្នេររតនៈ", "type": "beach",
     "lat": 10.62209, "lon": 103.49044, "clear_r": 0, "dest": True, "yaw": 0.0},
    {"name": "Prek Treng Beach", "name_km": "ឆ្នេរព្រែកត្រែង", "type": "beach",
     "lat": 10.69148, "lon": 103.54437, "clear_r": 0, "dest": True, "yaw": 0.0},
    {"name": "Kbal Chhay Waterfall", "name_km": "ទឹកធ្លាក់ក្បាលឆាយ", "type": "waterfall",
     "lat": 10.67497, "lon": 103.60904, "clear_r": 85, "dest": True, "yaw": 0.0},
    {"name": "Ream National Park", "name_km": "ឧទ្យានជាតិរាម", "type": "ranger_station",
     "lat": 10.57827, "lon": 103.64164, "clear_r": 45, "dest": True, "yaw": 0.0},
    {"name": "Wat Leu", "name_km": "វត្តលើ", "type": "temple",
     "lat": 10.63479, "lon": 103.52305, "clear_r": 55, "dest": True, "yaw": 0.3},
    {"name": "Wat Krom", "name_km": "វត្តក្រោម", "type": "temple",
     "lat": 10.62418, "lon": 103.50354, "clear_r": 52, "dest": True, "yaw": 0.0},
    {"name": "Wat Otres", "name_km": "វត្តអូរត្រេះ", "type": "temple",
     "lat": 10.57728, "lon": 103.56610, "clear_r": 42, "dest": True, "yaw": 0.0},
    {"name": "Wat Ream", "name_km": "វត្តរាម", "type": "temple",
     "lat": 10.51454, "lon": 103.61701, "clear_r": 40, "dest": True, "yaw": 0.0},
    {"name": "Phsar Leu Market", "name_km": "ផ្សារលើ", "type": "market",
     "lat": 10.62344, "lon": 103.52959, "clear_r": 75, "dest": True, "yaw": 0.2},
    {"name": "Sihanoukville Railway Station", "name_km": "ស្ថានីយ៍រថភ្លើងព្រះសីហនុ", "type": "station",
     "lat": 10.64367, "lon": 103.51542, "clear_r": 65, "dest": True, "yaw": 0.0},
    {"name": "Sihanoukville International Airport", "name_km": "អាកាសយានដ្ឋានអន្តរជាតិព្រះសីហនុ", "type": "airport",
     "lat": 10.58079, "lon": 103.64077, "clear_r": 240, "dest": True, "yaw": 0.0},
    {"name": "Sihanoukville Autonomous Port", "name_km": "កំពង់ផែស្វយ័តក្រុងព្រះសីហនុ", "type": "port",
     "lat": 10.64283, "lon": 103.50084, "clear_r": 175, "dest": True, "yaw": 0.0},
    {"name": "Independence Hotel", "name_km": "សណ្ឋាគារឯករាជ្យ", "type": "hotel_classic",
     "lat": 10.61734, "lon": 103.49519, "clear_r": 80, "dest": True, "yaw": 0.4},
    {"name": "Sokha Beach Resort", "name_km": "រមណីយដ្ឋានឆ្នេរសុខា", "type": "resort",
     "lat": 10.60908, "lon": 103.51487, "clear_r": 150, "dest": True, "yaw": 0.0},
    {"name": "Queenco Hotel & Casino", "name_km": "សណ្ឋាគារ និងកាស៊ីណូ Queenco", "type": "casino",
     "lat": 10.63733, "lon": 103.50129, "clear_r": 95, "dest": True, "yaw": 0.6},
    {"name": "Novotel Sihanoukville", "name_km": "សណ្ឋាគារ Novotel ព្រះសីហនុ", "type": "hotel_modern",
     "lat": 10.61073, "lon": 103.50296, "clear_r": 85, "dest": True, "yaw": 0.0},
    {"name": "Cambodia-Vietnam Friendship Monument", "name_km": "វិមានមិត្តភាពកម្ពុជា-វៀតណាម", "type": "monument",
     "lat": 10.63179, "lon": 103.49988, "clear_r": 24, "dest": True, "yaw": 0.0},
    {"name": "Victory Hill", "name_km": "ភ្នំជ័យជំនះ", "type": "hill_view",
     "lat": 10.63493, "lon": 103.50585, "clear_r": 32, "dest": True, "yaw": 0.0},
    {"name": "Serendipity Pier", "name_km": "កំពង់ផែសេរិនឌីពីធី", "type": "pier",
     "lat": 10.60625, "lon": 103.52137, "clear_r": 28, "dest": True, "yaw": 0.3},
    {"name": "Preah Sihanouk Provincial Stadium", "name_km": "ពហុកីឡដ្ឋានខេត្តព្រះសីហនុ", "type": "stadium",
     "lat": 10.6541133, "lon": 103.6047904, "clear_r": 80, "dest": True, "yaw": 0.0},
    {"name": "Downtown Sihanoukville", "name_km": "ផ្សារក្រុងព្រះសីហនុ", "type": "city_sign",
     "lat": 10.62205, "lon": 103.52234, "clear_r": 18, "dest": True, "yaw": 0.0},
    {"name": "One Golden Lion", "name_km": "តោមាសមួយ", "type": "golden_lion_one",
     "lat": 10.64251, "lon": 103.50390, "clear_r": 22, "dest": False, "yaw": 0.0},
    {"name": "Dragon Head Monument", "name_km": "វិមានក្បាលនាគ", "type": "dragon",
     "lat": 10.60948, "lon": 103.51296, "clear_r": 20, "dest": False, "yaw": 0.0},
]

HW_CLASS = {
    "motorway": 0, "motorway_link": 0, "trunk": 0, "trunk_link": 0, "primary": 0, "primary_link": 0,
    "secondary": 1, "secondary_link": 1, "tertiary": 1, "tertiary_link": 1,
    "residential": 2, "unclassified": 2, "living_street": 2, "road": 2,
    "service": 3,
    "track": 4, "raceway": 4,
    "footway": 5, "path": 5, "steps": 5, "pedestrian": 5, "cycleway": 5, "bridleway": 5,
}
ROAD_NAMES = {0: "major", 1: "secondary", 2: "street", 3: "service", 4: "track", 5: "footpath"}


def h01(key: str, salt: int = 0) -> float:
    d = hashlib.md5(f"{key}:{salt}".encode()).digest()
    return int.from_bytes(d[:4], "little") / 4294967296.0


def parse_float(tags: dict, key: str) -> float | None:
    v = tags.get(key)
    if not v:
        return None
    try:
        return float(v.replace("m", "").replace(" ", "").split(";")[0])
    except ValueError:
        return None


def parse_levels(tags: dict) -> float | None:
    v = tags.get("building:levels")
    if not v:
        return None
    try:
        return float(v.split(";")[0])
    except ValueError:
        return None


def classify_building(tags: dict) -> int:
    b = tags.get("building", "yes").lower()
    a = tags.get("amenity", "").lower()
    t = tags.get("tourism", "").lower()
    s = tags.get("shop", "").lower()
    l = tags.get("leisure", "").lower()
    if b in ("temple", "pagoda", "monastery") or a == "place_of_worship" or tags.get("religion") == "buddhist":
        return 5
    if t in ("hotel", "resort") or b == "hotel" or l == "resort":
        return 2
    if b == "apartments":
        return 3
    if a in ("school", "college", "university", "kindergarten", "library"):
        return 6
    if a in ("hospital", "clinic") or tags.get("healthcare"):
        return 7
    if a == "marketplace":
        return 8
    if b in ("industrial", "warehouse", "factory", "hangar") or tags.get("landuse") == "industrial":
        return 4
    if b == "construction" or tags.get("landuse") == "construction":
        return 11
    if b in ("commercial", "retail", "office", "supermarket") or s or a in ("restaurant", "bank", "cafe", "marketplace"):
        return 1
    if b in ("house", "residential", "detached", "semidetached_house", "bungalow", "villa"):
        return 0
    if a in ("public_building", "townhall", "courthouse", "police", "post_office", "prison"):
        return 7
    if b == "roof":
        return 10
    return 0


def facade_style(kind: int, height: float, tags: dict) -> int:
    # 0 residential plaster, 1 shophouse (shopfront + balcony), 2 commercial,
    # 3 glass tower, 4 hotel balcony, 5 industrial, 6 construction shell
    if kind == 3:
        return 3 if height >= 22 else 1
    if kind == 2:
        return 4
    if kind == 1:
        if height >= 26:
            return 3
        return 2 if h01(str(tags.get("_id", "")), 3) < 0.55 else 1
    if kind == 4:
        return 5
    if kind == 11:
        return 6
    if kind in (5, 6, 7, 8, 9):
        return 1
    return 1 if (height > 9.0 or h01(str(tags.get("_id", "")), 5) < 0.38) else 0


def estimate_height(kind: int, tags: dict, area: float, cx: float, cz: float) -> float:
    h = parse_float(tags, "height")
    if h is not None and 2.0 <= h <= 300.0:
        return h
    lv = parse_levels(tags)
    if lv is not None and 0.5 <= lv <= 80.0:
        return lv * 3.3 + 1.2
    key = str(tags.get("_id", "x"))
    r = h01(key, 11)
    r2 = h01(key, 12)
    # Downtown / beach strip coordinates in world metres are near the origin (0..2500 m).
    d_center = math.hypot(cx, cz)
    core = max(0.0, 1.0 - d_center / 2600.0)
    if kind == 3:  # apartments / condos
        return 12.0 + r * 12.0 + core * r2 * 38.0
    if kind == 2:  # hotel / resort
        base = 12.0 + r * 10.0 + core * r2 * 34.0
        return min(base, 58.0)
    if kind == 1:  # commercial / shophouse
        base = 6.5 + r * 4.0 + core * (4.0 + r2 * 18.0)
        return min(base, 34.0)
    if kind == 4:
        return 6.0 + r * 4.5
    if kind == 11:
        return 12.0 + r * 22.0 + core * r2 * 30.0
    if kind == 8:
        return 7.5
    if kind in (5, 6, 7, 9):
        return 8.0 + r * 5.0
    if kind == 10:
        return 4.5
    # residential / houses: 1-3 floors, smaller = lower
    floors = 1 + int(r * 2.4) + (1 if area > 180.0 and r2 > 0.45 else 0)
    return min(floors, 4) * 3.25 + 0.9


def roof_type(kind: int, style: int, height: float) -> int:
    # 0 flat concrete, 1 hipped tile, 2 pyramid tile, 3 metal shed
    if kind in (6, 7, 8):
        return 1
    if kind == 5:
        return 2
    if kind in (4, 10, 11):
        return 3 if kind != 11 else 0
    if style in (3, 4) or height >= 20.0:
        return 0
    if style == 0 or style == 1:
        return 1
    return 0


class OsmCollector:
    def __init__(self):
        import osmium

        outer = self

        class Handler(osmium.SimpleHandler):
            def way(self, w):
                try:
                    pts = [(n.lon, n.lat) for n in w.nodes]
                except Exception:
                    return
                if len(pts) < 2:
                    return
                # Keep ways intersecting an expanded box (needed for relations / coastline).
                if not any(LON_MIN - 0.02 <= x <= LON_MAX + 0.02 and LAT_MIN - 0.02 <= y <= LAT_MAX + 0.02 for x, y in pts):
                    return
                tags = {str(k): str(v) for k, v in w.tags}
                outer.ways[w.id] = (pts, tags)

            def relation(self, r):
                tags = {str(k): str(v) for k, v in r.tags}
                if tags.get("type") != "multipolygon":
                    return
                outer.relations.append((r.id, tags, [(m.type, m.ref, m.role) for m in r.members]))

        self.osmium = osmium
        self.ways = {}
        self.relations = []
        self.Handler = Handler

    def run(self, pbf: str):
        h = self.Handler()
        h.apply_file(pbf, locations=True)


def ring_polygons(linestrings: list[LineString]) -> list[Polygon]:
    if not linestrings:
        return []
    try:
        merged = linemerge(linestrings)
        parts = [merged] if merged.geom_type == "LineString" else list(getattr(merged, "geoms", []))
        polys = list(polygonize(unary_union([g for g in parts if not g.is_empty])))
        out = []
        for p in polys:
            if not p.is_valid:
                p = p.buffer(0)
            if p.is_empty:
                continue
            if p.geom_type == "Polygon":
                out.append(p)
            elif p.geom_type == "MultiPolygon":
                out.extend(list(p.geoms))
        return [p for p in out if p.area > 1e-9]
    except Exception:
        return []


def relation_polygons(rel, ways: dict) -> list[Polygon]:
    _, tags, members = rel
    outer = []
    for mtype, ref, role in members:
        if mtype != "w" or role == "inner":
            continue
        w = ways.get(ref)
        if w is None:
            continue
        pts, _ = w
        if len(pts) >= 2:
            outer.append(LineString(pts))
    return ring_polygons(outer)


def clip_polys(geoms, min_area_m2: float = 2.0) -> list[list[tuple[float, float]]]:
    bbox = box(LON_MIN, LAT_MIN, LON_MAX, LAT_MAX)
    out = []
    for g in geoms:
        if g is None or g.is_empty:
            continue
        try:
            c = g.buffer(0).intersection(bbox)
        except Exception:
            continue
        if c.is_empty:
            continue
        polys = [c] if c.geom_type == "Polygon" else [x for x in getattr(c, "geoms", []) if x.geom_type == "Polygon"]
        for p in polys:
            if p.area <= 0:
                continue
            area_m2 = p.area * M_LAT * M_LON
            if area_m2 < min_area_m2:
                continue
            p = p.simplify(0.000012 if area_m2 < 600 else 0.000045, preserve_topology=True)
            if p.is_empty:
                continue
            pts = []
            for lon, lat in p.exterior.coords[:-1]:
                x, z = to_world(lon, lat)
                pts.append((x, z))
            if len(pts) >= 3:
                out.append(pts)
    return out


def clip_lines(pts, step_min: float = 0.0) -> list[list[tuple[float, float]]]:
    bbox = box(LON_MIN, LAT_MIN, LON_MAX, LAT_MAX).buffer(1e-6)
    try:
        g = LineString(pts).intersection(bbox)
    except Exception:
        return []
    if g.is_empty:
        return []
    lines = [g] if g.geom_type == "LineString" else [x for x in getattr(g, "geoms", []) if x.geom_type == "LineString"]
    out = []
    for ln in lines:
        wpts = []
        for lon, lat in ln.coords:
            x, z = to_world(lon, lat)
            if not wpts or math.hypot(x - wpts[-1][0], z - wpts[-1][1]) > step_min:
                wpts.append((x, z))
        if len(wpts) >= 2:
            out.append(wpts)
    return out


def terrain_tile_mosaic() -> tuple[np.ndarray, int, int, int]:
    Z = 12
    Wt = 256

    def deg2num(lat, lon):
        n = 2 ** Z
        x = (lon + 180.0) / 360.0 * n
        y = (1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n
        return x, y

    x0, y0 = deg2num(LAT_MAX + 0.01, LON_MIN - 0.01)
    x1, y1 = deg2num(LAT_MIN - 0.01, LON_MAX + 0.01)
    tx0, tx1 = int(x0), int(x1)
    ty0, ty1 = int(y0), int(y1)
    cache = Path("/tmp/dem")
    cache.mkdir(parents=True, exist_ok=True)
    mosaic = np.zeros(((ty1 - ty0 + 1) * Wt, (tx1 - tx0 + 1) * Wt), dtype=np.float32)
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            fn = cache / f"{Z}_{tx}_{ty}.png"
            if not fn.exists():
                url = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{tx}/{ty}.png"
                urllib.request.urlretrieve(url, fn)
            im = np.asarray(Image.open(fn).convert("RGB"), dtype=np.float32)
            h = im[:, :, 0] * 256.0 + im[:, :, 1] + im[:, :, 2] / 256.0 - 32768.0
            mosaic[(ty - ty0) * Wt:(ty - ty0 + 1) * Wt, (tx - tx0) * Wt:(tx - tx0 + 1) * Wt] = h
    return mosaic, tx0, ty0, Z


def sample_dem(mosaic, tx0, ty0, Z, lat, lon) -> float:
    n = 2 ** Z
    x = (lon + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n
    px = int(round((x - tx0) * 256.0))
    py = int(round((y - ty0) * 256.0))
    px = max(0, min(mosaic.shape[1] - 1, px))
    py = max(0, min(mosaic.shape[0] - 1, py))
    return float(mosaic[py, px])


def build_land_mask(ways: dict, relations: list) -> list[Polygon]:
    """Polygonize the OSM coastline to get the mainland + island land polygons."""
    s, w, n, e = LAT_MIN - 0.07, LON_MIN - 0.08, LAT_MAX + 0.08, LON_MAX + 0.08
    lines = []
    for pts, tags in ways.values():
        if tags.get("natural") != "coastline":
            continue
        if any(w <= x <= e and s <= y <= n for x, y in pts):
            lines.append(LineString(pts))
    clip = box(w, s, e, n)
    merged = linemerge(lines)
    segs = [merged] if merged.geom_type == "LineString" else list(merged.geoms)
    segs = [g.intersection(clip) for g in segs]
    segs = [g for g in segs if not g.is_empty]
    faces = list(polygonize(unary_union([clip.boundary] + segs)))
    sea_pt = Point(103.42, 10.60)  # open sea west of Sihanoukville
    land_faces = []
    sea_face = None
    for f in faces:
        if f.contains(sea_pt):
            sea_face = f
        else:
            land_faces.append(f)
    if sea_face is None:
        print("[warn] no sea face found; using DEM-only land mask")
        return []
    # Remove faces that are actually holes/sea pockets (contained inside sea face without coast) - keep all others.
    land = unary_union(land_faces)
    land = land.intersection(box(LON_MIN, LAT_MIN, LON_MAX, LAT_MAX))
    polys = [land] if land.geom_type == "Polygon" else [g for g in land.geoms if g.geom_type == "Polygon"]
    return polys


def main() -> None:
    pbf = sys.argv[1] if len(sys.argv) > 1 else "/tmp/cambodia.osm.pbf"
    if not os.path.exists(pbf):
        sys.exit(f"PBF not found: {pbf} (download https://download.geofabrik.de/asia/cambodia-latest.osm.pbf)")
    MAP_DIR.mkdir(parents=True, exist_ok=True)
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    print("[extract] reading OSM ways/relations ...")
    col = OsmCollector()
    col.run(pbf)
    ways = col.ways
    print(f"[extract] ways kept near bbox: {len(ways)}, relations: {len(col.relations)}")

    bbox_deg = box(LON_MIN, LAT_MIN, LON_MAX, LAT_MAX)
    land_polys = build_land_mask(ways, col.relations)
    print(f"[extract] coastline land polygons: {len(land_polys)}")

    # ---------------- Landmarks (world coords + exclusion circles)
    landmarks = []
    exclusions = []
    for lm in LANDMARKS:
        x, z = to_world(lm["lon"], lm["lat"])
        item = dict(lm)
        item["x"] = round(x, 2)
        item["z"] = round(z, 2)
        landmarks.append(item)
        if lm["clear_r"] > 0:
            exclusions.append((x, z, lm["clear_r"]))

    # ---------------- Roads
    road_names = []
    name_index: dict[str, int] = {}

    def name_id(s: str) -> int:
        if not s:
            return -1
        if s not in name_index:
            name_index[s] = len(road_names)
            road_names.append(s)
        return name_index[s]

    roads = []
    for wid, (pts, tags) in ways.items():
        hw = tags.get("highway")
        if hw not in HW_CLASS:
            continue
        if tags.get("area") == "yes":
            continue
        if hw in ("proposed", "construction"):
            continue
        cls = HW_CLASS[hw]
        name = tags.get("name", "")
        lanes = 0
        try:
            lanes = int(float(tags.get("lanes", "0").split(";")[0]))
        except ValueError:
            lanes = 0
        if lanes <= 0:
            lanes = {0: 4, 1: 2, 2: 2, 3: 1, 4: 1, 5: 1}[cls]
        flags = 0
        if tags.get("oneway") in ("yes", "true", "1", "-1"):
            flags |= 1
        if tags.get("bridge") not in (None, "no"):
            flags |= 2
        if cls == 5:
            flags |= 4
        if tags.get("surface") in ("unpaved", "dirt", "gravel", "ground", "sand"):
            flags |= 8
        for wline in clip_lines(pts, 0.7):
            roads.append({
                "name": name_id(name), "cls": cls, "lanes": min(lanes, 8), "flags": flags,
                "pts": wline,
            })
    print(f"[extract] roads: {len(roads)} segments, {sum(len(r['pts']) for r in roads)} pts")

    # ---------------- Buildings (ways + multipolygon relations)
    buildings = []
    skipped_ex = 0
    raw_polys = []  # (tags, polygon)
    for wid, (pts, tags) in ways.items():
        if "building" not in tags or len(pts) < 4:
            continue
        try:
            p = Polygon(pts)
            if not p.is_valid:
                p = p.buffer(0)
            if p.geom_type == "Polygon" and not p.is_empty:
                raw_polys.append((tags, p))
            elif p.geom_type == "MultiPolygon":
                for g in p.geoms:
                    raw_polys.append((tags, g))
        except Exception:
            continue
    for rel in col.relations:
        tags = rel[1]
        if "building" not in tags:
            continue
        for p in relation_polygons(rel, ways):
            raw_polys.append((tags, p))
    for i, (tags, p) in enumerate(raw_polys):
        try:
            pc = p.intersection(bbox_deg)
        except Exception:
            continue
        if pc.is_empty:
            continue
        polys = [pc] if pc.geom_type == "Polygon" else [g for g in getattr(pc, "geoms", []) if g.geom_type == "Polygon"]
        for q in polys:
            if q.area * M_LAT * M_LON < 9.0:
                continue
            c = q.centroid
            cx, cz = to_world(c.x, c.y)
            if any(math.hypot(cx - ex, cz - ez) < er for ex, ez, er in exclusions):
                skipped_ex += 1
                continue
            q = q.simplify(0.000010, preserve_topology=True)
            if q.is_empty:
                continue
            footprint = [to_world(lon, lat) for lon, lat in q.exterior.coords[:-1]]
            if len(footprint) < 3:
                continue
            area = q.area * M_LAT * M_LON
            t2 = dict(tags)
            t2["_id"] = f"w{col.ways and i}"
            kind = classify_building(t2)
            height = estimate_height(kind, t2, area, cx, cz)
            height = max(3.0, min(height, 160.0))
            style = facade_style(kind, height, t2)
            roof = roof_type(kind, style, height)
            floors = max(1, int(round(height / 3.3)))
            # Ground floor shopfronts on commercial/residential streets: style 1/2 gets shopfront.
            name = tags.get("name", "")
            buildings.append({
                "name": name_id(name), "kind": kind, "style": style, "roof": roof,
                "floors": min(floors, 60), "height": height, "cx": cx, "cz": cz, "pts": footprint,
            })
    print(f"[extract] buildings: {len(buildings)} (excluded near landmarks: {skipped_ex}), pts {sum(len(b['pts']) for b in buildings)}")

    # ---------------- Waters, beaches, landcover
    waters = []
    beaches = []
    landcover = []

    def add_poly_from_way_or_rel(geom_list, min_area):
        out = []
        for g in geom_list:
            out.extend(clip_polys([g], min_area))
        return out

    NAT_WATER = {"lake", "pond", "reservoir", "river", "canal", "basin", "stream", "pool", "lagoon", "oxbow", "water"}
    for wid, (pts, tags) in ways.items():
        if len(pts) < 4:
            continue
        try:
            p = Polygon(pts)
            if not p.is_valid:
                p = p.buffer(0)
        except Exception:
            continue
        if p.is_empty:
            continue
        area_m2 = p.area * M_LAT * M_LON
        if area_m2 > 40000 and area_m2 > 0:
            pass
        is_water = (
            (tags.get("natural") == "water")
            or tags.get("waterway") == "riverbank"
            or (tags.get("landuse") in ("reservoir", "basin"))
            or (tags.get("natural") == "wetland" and tags.get("water"))
        )
        if tags.get("waterway") == "riverbank":
            is_water = True
        if is_water and tags.get("water", "") not in ("river", "canal"):
            for rp in clip_polys([p], 250.0):
                waters.append({"kind": 1 if tags.get("water") in ("river", "canal") else 0, "pts": rp})
        if tags.get("natural") == "beach":
            for rp in clip_polys([p], 120.0):
                beaches.append({"pts": rp})
        kind = None
        if tags.get("aeroway") in ("runway", "taxiway", "apron", "taxilane"):
            kind = 7
        elif tags.get("landuse") in ("industrial", "commercial", "retail", "construction", "port", "railway"):
            kind = 8
        elif tags.get("natural") == "wood" or tags.get("landuse") == "forest":
            kind = 1
        elif tags.get("natural") == "scrub" or tags.get("landuse") == "scrub":
            kind = 2
        elif tags.get("natural") == "sand" or tags.get("landuse") == "sand":
            kind = 3
        elif tags.get("natural") == "wetland":
            kind = 4
        elif tags.get("landuse") in ("farmland", "orchard", "farmyard", "plant_nursery"):
            kind = 5
        elif tags.get("leisure") in ("park", "garden", "golf_course", "playground", "recreation_ground") \
                or tags.get("landuse") in ("grass", "meadow", "village_green", "recreation_ground") \
                or tags.get("natural") in ("grassland", "meadow"):
            kind = 0
        elif tags.get("leisure") in ("pitch", "track") or tags.get("landuse") == "cemetery":
            kind = 6
        if kind is not None:
            for rp in clip_polys([p], 180.0):
                landcover.append({"kind": kind, "pts": rp})

    for rel in col.relations:
        _, tags, _ = rel
        polys = relation_polygons(rel, ways)
        if not polys:
            continue
        if (tags.get("natural") == "water" and tags.get("water", "") not in ("river", "canal")) or tags.get("landuse") in ("reservoir", "basin"):
            for rp in clip_polys(polys, 300.0):
                waters.append({"kind": 1 if tags.get("water") in ("river", "canal") else 0, "pts": rp})
        if tags.get("natural") == "beach":
            for rp in clip_polys(polys, 120.0):
                beaches.append({"pts": rp})
        kind = None
        if tags.get("natural") == "wood" or tags.get("landuse") == "forest":
            kind = 1
        elif tags.get("natural") == "scrub":
            kind = 2
        elif tags.get("natural") == "sand":
            kind = 3
        elif tags.get("natural") == "wetland":
            kind = 4
        elif tags.get("landuse") in ("farmland", "orchard", "farmyard", "plant_nursery"):
            kind = 5
        elif tags.get("leisure") in ("park", "garden", "golf_course", "recreation_ground") or tags.get("landuse") in ("grass", "meadow"):
            kind = 0
        elif tags.get("leisure") in ("pitch", "track") or tags.get("landuse") == "cemetery":
            kind = 6
        if kind is not None:
            for rp in clip_polys(polys, 300.0):
                landcover.append({"kind": kind, "pts": rp})

    # Drop small landcover polygons to keep the mobile map light.
    landcover = [lc for lc in landcover if len(lc["pts"]) >= 3]
    print(f"[extract] waters: {len(waters)}, beaches: {len(beaches)}, landcover: {len(landcover)}")

    # ---------------- Terrain DEM grid
    print("[extract] sampling elevation tiles ...")
    mosaic, tx0, ty0, Z = terrain_tile_mosaic()
    heights = np.zeros((GRID_N, GRID_N), dtype=np.float32)
    for j in range(GRID_N):
        lat = LAT_MAX - (LAT_MAX - LAT_MIN) * j / (GRID_N - 1)
        for i in range(GRID_N):
            lon = LON_MIN + (LON_MAX - LON_MIN) * i / (GRID_N - 1)
            heights[j, i] = sample_dem(mosaic, tx0, ty0, Z, lat, lon)
    # Clean micro noise but keep hills (Wat Leu ~100 m, Ream hills).
    heights = ndimage.gaussian_filter(heights, sigma=0.55)
    heights = np.clip(heights, -8.0, 300.0)
    print(f"[extract] DEM grid {GRID_N}x{GRID_N}: min {heights.min():.1f}, max {heights.max():.1f}, mean {heights.mean():.1f}")

    # ---------------- World bounds & binary packing
    x_w, z_n = to_world(LON_MIN, LAT_MAX)
    x_e, z_s = to_world(LON_MAX, LAT_MIN)
    min_x, max_x, min_z, max_z = x_w, x_e, z_n, z_s
    print(f"[extract] world bounds x[{min_x:.0f},{max_x:.0f}] z[{min_z:.0f},{max_z:.0f}] metres")

    # names table shared by roads & buildings
    all_names = []
    nidx: dict[str, int] = {}

    def gname(s: str) -> int:
        if not s:
            return -1
        if s not in nidx:
            nidx[s] = len(all_names)
            all_names.append(s)
        return nidx[s]

    # unify name ids from earlier name_id mapping: rebuild with gname
    def remap(old: int, lookup: list[str]) -> int:
        return gname(lookup[old]) if old >= 0 else -1

    for r in roads:
        r["name"] = remap(r["name"], road_names)
    for b in buildings:
        b["name"] = remap(b["name"], road_names)

    names_bytes = bytearray()
    name_offsets = []
    for s in all_names:
        name_offsets.append(len(names_bytes))
        names_bytes.extend(s.encode("utf-8"))
        names_bytes.append(0)

    out_path = MAP_DIR / "kampong_som.bin"
    build_binary(out_path, roads, buildings, waters, beaches, landcover, heights,
                 all_names, min_x, max_x, min_z, max_z)
    print(f"[extract] wrote {out_path} ({out_path.stat().st_size / 1e6:.2f} MB)")

    # ---------------- Landmarks JSON (world coords included for convenience)
    lm_path = MAP_DIR / "landmarks.json"
    lm_path.write_text(json.dumps(landmarks, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---------------- Coast mask texture (R land, G shallow, B foam)
    print("[extract] rasterising coast mask ...")
    size = COAST_MASK_SIZE
    land_img = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(land_img)

    def px(x, z):
        u = (x - min_x) / (max_x - min_x) * (size - 1)
        v = (z - min_z) / (max_z - min_z) * (size - 1)
        return (u, v)

    for p in land_polys:
        rings = [p.exterior] + list(p.interiors)
        ext = [px(*to_world(lon, lat)) for lon, lat in p.exterior.coords]
        if len(ext) >= 3:
            draw.polygon(ext, fill=255)
        for hole in p.interiors:
            hp = [px(*to_world(lon, lat)) for lon, lat in hole.coords]
            if len(hp) >= 3:
                draw.polygon(hp, fill=0)
    land_arr = np.asarray(land_img, dtype=np.uint8) > 127
    # distance from land in pixels (1 px ~ 30 m)
    dist_px = ndimage.distance_transform_edt(~land_arr)
    px_m = ((max_x - min_x) / (size - 1) + (max_z - min_z) / (size - 1)) * 0.5
    dist_m = dist_px * px_m
    shallow = np.where(~land_arr, np.clip(1.0 - dist_m / 420.0, 0.0, 1.0), 0.0)
    foam = np.where(~land_arr, np.clip(1.0 - dist_m / 95.0, 0.0, 1.0), 0.0)
    mask = np.zeros((size, size, 3), dtype=np.uint8)
    mask[:, :, 0] = np.where(land_arr, 255, 0).astype(np.uint8)
    mask[:, :, 1] = (shallow * 255).astype(np.uint8)
    mask[:, :, 2] = (foam * 255).astype(np.uint8)
    Image.fromarray(mask, "RGB").save(TEX_DIR / "coast_mask.png")
    print(f"[extract] wrote coast_mask.png ({size}x{size}, px ~ {px_m:.1f} m)")

    # ---------------- Extras for world GLB builder & docs
    meta = {
        "lat0": LAT0, "lon0": LON0, "min_x": min_x, "max_x": max_x, "min_z": min_z, "max_z": max_z,
        "grid_n": GRID_N, "landmark_count": len(landmarks),
        "stats": {
            "roads": len(roads), "road_points": sum(len(r["pts"]) for r in roads),
            "buildings": len(buildings), "building_points": sum(len(b["pts"]) for b in buildings),
            "waters": len(waters), "beaches": len(beaches), "landcover": len(landcover),
        },
    }
    (MAP_DIR / "terrain_meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print("[extract] stats:", json.dumps(meta["stats"]))
    print("[extract] DONE")


def build_binary(out_path: Path, roads, buildings, waters, beaches, landcover, heights,
                 all_names, min_x, max_x, min_z, max_z) -> None:
    """Write the compact KSMAP001 file read by scripts/map_data.gd."""
    names_bytes = bytearray()
    offs = []
    for s in all_names:
        offs.append(len(names_bytes))
        names_bytes.extend(s.encode("utf-8"))
        names_bytes.append(0)
    with open(out_path, "wb") as f:
        f.write(b"KSMAP001")
        f.write(struct.pack("<I", 1))
        f.write(struct.pack("<dd", LAT0, LON0))
        f.write(struct.pack("<ffff", min_x, max_x, min_z, max_z))
        f.write(struct.pack("<I", GRID_N))
        f.write(heights.astype("<f4").tobytes())
        f.write(struct.pack("<I", len(names_bytes)))
        f.write(names_bytes)

        # roads
        rpts = [p for r in roads for p in r["pts"]]
        f.write(struct.pack("<II", len(roads), len(rpts)))
        first = 0
        for r in roads:
            off = offs[r["name"]] if r["name"] >= 0 else -1
            f.write(struct.pack("<iBBBBII", off, r["cls"], r["lanes"], r["flags"], 0, first, len(r["pts"])))
            first += len(r["pts"])
        for x, z in rpts:
            f.write(struct.pack("<ff", x, z))

        # buildings
        bpts = [p for b in buildings for p in b["pts"]]
        f.write(struct.pack("<II", len(buildings), len(bpts)))
        first = 0
        for b in buildings:
            off = offs[b["name"]] if b["name"] >= 0 else -1
            f.write(struct.pack("<iBBBBHHfffII", off, b["kind"], b["style"], b["roof"], 0,
                                b["floors"], 0, b["height"], b["cx"], b["cz"], first, len(b["pts"])))
            first += len(b["pts"])
        for x, z in bpts:
            f.write(struct.pack("<ff", x, z))

        # waters
        wpts = [p for w in waters for p in w["pts"]]
        f.write(struct.pack("<II", len(waters), len(wpts)))
        first = 0
        for w in waters:
            f.write(struct.pack("<BBBBII", w["kind"], 0, 0, 0, first, len(w["pts"])))
            first += len(w["pts"])
        for x, z in wpts:
            f.write(struct.pack("<ff", x, z))

        # beaches
        bpts2 = [p for b in beaches for p in b["pts"]]
        f.write(struct.pack("<II", len(beaches), len(bpts2)))
        first = 0
        for b in beaches:
            f.write(struct.pack("<II", first, len(b["pts"])))
            first += len(b["pts"])
        for x, z in bpts2:
            f.write(struct.pack("<ff", x, z))

        # landcover
        lpts = [p for lc in landcover for p in lc["pts"]]
        f.write(struct.pack("<II", len(landcover), len(lpts)))
        first = 0
        for lc in landcover:
            f.write(struct.pack("<BBBBII", lc["kind"], 0, 0, 0, first, len(lc["pts"])))
            first += len(lc["pts"])
        for x, z in lpts:
            f.write(struct.pack("<ff", x, z))


if __name__ == "__main__":
    main()
