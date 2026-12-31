#!/usr/bin/env python3
"""Generate 3 pedestrian NPC GLB variants for Kampong Som Explorer.

Reuses the articulated rig of generate_character.py (Torso, Head, ArmL, ArmR, LegL, LegR)
and recolours shirt / shorts / cap / skin so walking NPCs (scripts/npc_manager.gd) look
different. Output: assets/models/character/npc_a.glb, npc_b.glb, npc_c.glb.
"""
from pathlib import Path

from generate_character import build_arm, build_head, build_leg, build_torso
from glb_writer import export_nodes

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/models/character"

SHIRT = [(0.18, 0.46, 0.62), (0.14, 0.38, 0.54), (0.14, 0.39, 0.54), (0.16, 0.36, 0.5)]
HAT = [(0.8, 0.7, 0.46), (0.74, 0.64, 0.4), (0.76, 0.66, 0.42)]
SHORTS = [(0.22, 0.24, 0.28), (0.18, 0.2, 0.24)]
SKIN = [(0.64, 0.45, 0.32), (0.66, 0.47, 0.34), (0.62, 0.43, 0.3), (0.6, 0.42, 0.3)]


def remap(surfaces, mapping) -> None:
    for surf in surfaces.values():
        for c in surf.colors:
            key = (round(c[0], 2), round(c[1], 2), round(c[2], 2))
            if key in mapping:
                nc = mapping[key]
                c[0], c[1], c[2] = nc


def build_variant(name: str, shirt, alt, hat, shorts, skin=None) -> dict:
    nodes = [
        {"name": "Character"},
        build_torso(), build_head(), build_arm(-1), build_arm(1), build_leg(-1), build_leg(1),
    ]
    parents = [None, 0, 1, 1, 1, 0, 0]
    for i, p in enumerate(parents):
        nodes[i]["parent"] = p
    nodes[2]["translation"] = [0.0, 0.5, 0.0]
    nodes[3]["translation"] = [-0.235, 0.47, 0.0]
    nodes[4]["translation"] = [0.235, 0.47, 0.0]
    mapping = {SHIRT[0]: shirt, SHIRT[1]: alt, SHIRT[2]: alt, SHIRT[3]: alt}
    for i in range(3):
        mapping[HAT[i]] = hat[i]
    for i in range(2):
        mapping[SHORTS[i]] = shorts[i]
    if skin is not None:
        for old, new in zip(SKIN, skin):
            mapping[old] = new
    for nd in nodes[1:]:
        remap(nd["surfaces"], mapping)
    return export_nodes(OUT / f"{name}.glb", nodes, scene_name=name)


def main() -> None:
    variants = [
        # red polo, jeans, blue cap
        ("npc_a", (0.72, 0.16, 0.12), (0.56, 0.11, 0.09), [(0.16, 0.26, 0.5), (0.13, 0.22, 0.44), (0.14, 0.24, 0.47)],
         [(0.15, 0.2, 0.32), (0.12, 0.17, 0.28)], None),
        # yellow shirt, khaki shorts, green cap, darker skin
        ("npc_b", (0.86, 0.66, 0.16), (0.70, 0.53, 0.12), [(0.16, 0.38, 0.26), (0.12, 0.31, 0.21), (0.14, 0.34, 0.23)],
         [(0.5, 0.44, 0.3), (0.42, 0.37, 0.25)],
         [(0.5, 0.34, 0.24), (0.52, 0.36, 0.26), (0.48, 0.33, 0.23), (0.47, 0.32, 0.22)]),
        # green shirt, grey shorts, dark hair look (cap recoloured to hair)
        ("npc_c", (0.16, 0.48, 0.3), (0.11, 0.36, 0.22), [(0.09, 0.08, 0.07), (0.08, 0.07, 0.06), (0.09, 0.08, 0.07)],
         [(0.3, 0.3, 0.32), (0.24, 0.24, 0.26)], None),
    ]
    for v in variants:
        stats = build_variant(*v)
        print(f"[npcs] {Path(stats['path']).name}: {stats['tris']} tris, {stats['bytes']} bytes")


if __name__ == "__main__":
    main()
