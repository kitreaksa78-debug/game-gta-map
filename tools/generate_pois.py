#!/usr/bin/env python3
"""Real OSM named places (hotels, restaurants, banks, shops, markets ...) for
in-world name signs.  Data: OpenStreetMap via Overpass API (ODbL).

Usage: python3 tools/generate_pois.py /path/to/overpass.json
Output: assets/map/pois.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/map/pois.json"

LAT_MIN, LAT_MAX = 10.49, 10.76
LON_MIN, LON_MAX = 103.40, 103.68
LAT0 = (LAT_MIN + LAT_MAX) * 0.5
LON0 = (LON_MIN + LON_MAX) * 0.5
M_LAT = 110574.0
M_LON = 111320.0 * math.cos(math.radians(LAT0))
HALF_X = 15317.6
HALF_Z = 14927.5

# category: (osm keys/values, sign colour)
CATS = [
    ("lodging", ("tourism", {"hotel", "guest_house", "hostel", "motel", "apartment", "resort", "chalet"}), "ffd27a"),
    ("food", ("amenity", {"restaurant", "cafe", "bar", "fast_food", "nightclub", "food_court", "pub"}), "ff9d5c"),
    ("bank", ("amenity", {"bank", "atm"}), "9fd8ff"),
    ("fuel", ("amenity", {"fuel"}), "a8e06a"),
    ("shop", ("shop", None), "ffffff"),
    ("shop", ("amenity", {"marketplace"}), "ffffff"),
    ("service", ("amenity", {"school", "hospital", "clinic", "bus_station", "ferry_terminal",
                              "place_of_worship", "casino", "police", "post_office", "library",
                              "university", "college", "townhall"}), "ffd0e8"),
    ("service", ("tourism", {"attraction", "information", "museum", "viewpoint"}), "ffd0e8"),
    ("service", ("leisure", {"park", "stadium", "sports_centre", "marina"}), "b9f5c0"),
]


def category(tags: dict) -> tuple[str, str] | None:
    for name, (key, vals), col in CATS:
        v = tags.get(key)
        if v is None:
            continue
        if vals is None or v in vals:
            return name, col
    return None


def has_cjk(s: str) -> bool:
    return any(ord(c) >= 0x2E80 for c in s)


def main() -> None:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/pois.json")
    data = json.loads(src.read_text(encoding="utf-8"))
    out = []
    seen = set()
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        name = str(tags.get("name", "")).strip()
        if len(name) < 2 or has_cjk(name):
            continue
        cat = category(tags)
        if cat is None:
            continue
        if el.get("type") == "node":
            lon, lat = el.get("lon"), el.get("lat")
        else:
            c = el.get("center") or {}
            lon, lat = c.get("lon"), c.get("lat")
        if lon is None or lat is None:
            continue
        x = (float(lon) - LON0) * M_LON
        z = (LAT0 - float(lat)) * M_LAT
        if abs(x) > HALF_X - 50 or abs(z) > HALF_Z - 50:
            continue
        key = (name.lower(), round(x / 25.0), round(z / 25.0))
        if key in seen:
            continue
        seen.add(key)
        name_km = str(tags.get("name:km", "") or tags.get("name:kh", "")).strip()
        if has_cjk(name_km) or name_km == name:
            name_km = ""
        out.append({
            "name": name, "name_km": name_km, "cat": cat[0], "col": cat[1],
            "kind": f"{next(k for k in ('amenity', 'tourism', 'shop', 'leisure', 'office', 'religion') if k in tags)}"
                    f"={tags[next(k for k in ('amenity', 'tourism', 'shop', 'leisure', 'office', 'religion') if k in tags)]}",
            "x": round(x, 1), "z": round(z, 1),
            "h": round(float(tags.get("height", 0) or 0), 1),
        })
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"[pois] wrote {OUT.name}: {len(out)} named places")
    from collections import Counter
    print(Counter(p["cat"] for p in out))


if __name__ == "__main__":
    main()
