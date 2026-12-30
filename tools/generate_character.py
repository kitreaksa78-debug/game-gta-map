#!/usr/bin/env python3
"""Generate the player character GLB (articulated explorer) for GTA Map: Kampong Som.

Node hierarchy (animated in scripts/walker.gd):
  Character (root)
    Torso -> Head, ArmL, ArmR, Backpack
    LegL, LegR
Faces -Z, height ~1.78 m, feet on y=0.
"""
from __future__ import annotations

import math
from pathlib import Path

from glb_writer import ModelBuilder, export_nodes

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/models/character/explorer.glb"


def part_box(mb: ModelBuilder, *args, **kw):
    mb.box(*args, **kw)


def build_torso() -> dict:
    mb = ModelBuilder()
    # pelvis / shorts top
    mb.box("shorts", (0, 0.07, 0), (0.34, 0.16, 0.22), color=(0.22, 0.24, 0.28))
    mb.box("wood_dark", (0, 0.14, 0), (0.36, 0.045, 0.235), color=(0.2, 0.14, 0.1))  # belt
    mb.box("gold", (0, 0.14, -0.125), (0.07, 0.055, 0.02), color=(0.95, 0.78, 0.32))  # buckle
    # torso (shirt) tapered
    mb.cylinder("shirt", (0, 0.15, 0), 0.215, 0.175, 0.39, segs=12, color=(0.18, 0.46, 0.62), uv_scale=1.0)
    # flatten torso a bit by adding chest/back panels
    mb.box("shirt", (0, 0.36, 0), (0.37, 0.2, 0.2), color=(0.18, 0.46, 0.62))
    # collar
    mb.cylinder("shirt", (0, 0.52, 0), 0.085, 0.11, 0.06, segs=10, color=(0.14, 0.38, 0.54))
    # chest pocket
    mb.box("shirt", (-0.11, 0.38, -0.115), (0.09, 0.09, 0.02), color=(0.14, 0.39, 0.54))
    # shoulder caps
    for sx in (-0.21, 0.21):
        mb.sphere("shirt", (sx, 0.46, 0), 0.095, segs=10, rings=6, color=(0.18, 0.46, 0.62))
    return {"name": "Torso", "surfaces": mb.surfaces, "translation": [0.0, 0.94, 0.0]}


def build_head() -> dict:
    mb = ModelBuilder()
    # neck
    mb.cylinder("skin", (0, 0.0, 0), 0.062, 0.07, 0.1, segs=10, color=(0.64, 0.45, 0.32))
    # head
    mb.sphere("skin", (0, 0.18, 0), 0.135, segs=16, rings=10, color=(0.66, 0.47, 0.34), yscale=1.08)
    # jaw / chin
    mb.sphere("skin", (0, 0.105, -0.035), 0.095, segs=12, rings=7, color=(0.64, 0.45, 0.32), yscale=0.9)
    # ears
    for sx in (-0.135, 0.135):
        mb.sphere("skin", (sx, 0.19, 0), 0.035, segs=8, rings=5, color=(0.6, 0.42, 0.3))
    # hair under cap
    mb.sphere("hair", (0, 0.22, 0.025), 0.138, segs=14, rings=8, color=(0.08, 0.07, 0.06), yscale=0.9)
    # explorer cap
    mb.sphere("hat", (0, 0.27, 0.0), 0.145, segs=16, rings=8, color=(0.8, 0.7, 0.46), yscale=0.72)
    mb.cylinder("hat", (0, 0.245, -0.035), 0.175, 0.175, 0.025, segs=16, color=(0.74, 0.64, 0.4))
    # brim
    mb.box("hat", (0, 0.255, -0.2), (0.24, 0.028, 0.17), color=(0.76, 0.66, 0.42))
    # cap band
    mb.cylinder("shirt", (0, 0.22, 0), 0.152, 0.152, 0.035, segs=16, color=(0.16, 0.36, 0.5))
    # eyes + brows + nose + mouth
    for sx in (-0.048, 0.048):
        mb.sphere("eye", (sx, 0.195, -0.122), 0.016, segs=8, rings=5, color=(0.05, 0.05, 0.05))
        mb.box("hair", (sx, 0.225, -0.124), (0.05, 0.012, 0.012), color=(0.08, 0.07, 0.06))
    mb.sphere("skin", (0, 0.175, -0.14), 0.026, segs=8, rings=5, color=(0.62, 0.43, 0.3), yscale=1.2)
    mb.box("red_wall", (0, 0.118, -0.118), (0.06, 0.015, 0.012), color=(0.55, 0.25, 0.2))
    return {"name": "Head", "surfaces": mb.surfaces, "translation": [0.0, 0.56, 0.0]}


def build_arm(side: int) -> dict:
    """side: -1 left, +1 right. Pivot at shoulder (local y=0), hangs down."""
    mb = ModelBuilder()
    x = 0.0
    # shoulder/sleeve
    mb.sphere("shirt", (0, -0.02, 0), 0.085, segs=10, rings=6, color=(0.18, 0.46, 0.62))
    mb.cylinder("shirt", (0, -0.24, 0), 0.072, 0.082, 0.24, segs=10, color=(0.18, 0.46, 0.62))
    # cuff
    mb.cylinder("shirt", (0, -0.26, 0), 0.076, 0.076, 0.03, segs=10, color=(0.14, 0.38, 0.54))
    # upper arm skin
    mb.cylinder("skin", (0, -0.46, 0), 0.058, 0.068, 0.2, segs=10, color=(0.64, 0.45, 0.32))
    # elbow + forearm
    mb.sphere("skin", (0, -0.47, 0), 0.06, segs=8, rings=5, color=(0.62, 0.43, 0.3))
    mb.cylinder("skin", (0, -0.66, 0), 0.045, 0.058, 0.19, segs=10, color=(0.64, 0.45, 0.32))
    # wrist band / watch
    mb.cylinder("metal_dark", (0, -0.645, 0), 0.052, 0.052, 0.035, segs=10, color=(0.16, 0.18, 0.2))
    # hand
    mb.sphere("skin", (0, -0.7, 0), 0.055, segs=10, rings=6, color=(0.64, 0.45, 0.32), yscale=1.25)
    return {"name": "ArmL" if side < 0 else "ArmR", "surfaces": mb.surfaces,
            "translation": [side * 0.235, 0.47, 0.0]}


def build_leg(side: int) -> dict:
    mb = ModelBuilder()
    # shorts leg
    mb.cylinder("shorts", (0, -0.3, 0), 0.088, 0.098, 0.3, segs=10, color=(0.22, 0.24, 0.28))
    mb.cylinder("shorts", (0, -0.32, 0), 0.094, 0.094, 0.035, segs=10, color=(0.18, 0.2, 0.24))
    # knee + calf
    mb.cylinder("skin", (0, -0.62, 0), 0.062, 0.082, 0.3, segs=10, color=(0.64, 0.45, 0.32))
    mb.sphere("skin", (0, -0.34, -0.015), 0.078, segs=8, rings=5, color=(0.62, 0.43, 0.3))
    # ankle + sock
    mb.cylinder("fabric_white", (0, -0.78, 0), 0.058, 0.06, 0.05, segs=10, color=(0.9, 0.89, 0.84))
    # shoe: sole + upper + toe
    mb.box("shoes", (0, -0.87, -0.045), (0.125, 0.09, 0.3), color=(0.12, 0.11, 0.11))
    mb.box("fabric_white", (0, -0.915, -0.045), (0.135, 0.035, 0.32), color=(0.86, 0.85, 0.8))
    mb.sphere("shoes", (0, -0.86, -0.18), 0.07, segs=10, rings=6, color=(0.12, 0.11, 0.11), yscale=0.75)
    return {"name": "LegL" if side < 0 else "LegR", "surfaces": mb.surfaces,
            "translation": [side * 0.105, 0.92, 0.0]}


def build_backpack() -> dict:
    mb = ModelBuilder()
    # backpack body on the back (+Z), relative to torso node origin
    mb.box("backpack", (0, 0.36, 0.17), (0.32, 0.42, 0.17), color=(0.26, 0.32, 0.2))
    mb.box("backpack", (0, 0.24, 0.235), (0.24, 0.15, 0.07), color=(0.2, 0.25, 0.16))
    mb.box("wood", (0, 0.42, 0.262), (0.26, 0.05, 0.025), color=(0.5, 0.36, 0.22))
    # straps over shoulders
    for sx in (-0.12, 0.12):
        mb.box("wood_dark", (sx, 0.46, 0.02), (0.05, 0.36, 0.32), color=(0.24, 0.18, 0.12))
    # rolled sleeping mat strapped across the top of the pack (horizontal along X)
    with mb.at(0.0, 0.585, 0.17, roll=math.pi / 2):
        mb.cylinder("fabric_yellow", (0, -0.22, 0), 0.062, 0.062, 0.44, segs=10, color=(0.86, 0.56, 0.24))
        mb.cylinder("wood_dark", (0, 0.17, 0), 0.052, 0.052, 0.03, segs=10, color=(0.3, 0.22, 0.16))
        mb.cylinder("wood_dark", (0, -0.17, 0), 0.052, 0.052, 0.03, segs=10, color=(0.3, 0.22, 0.16))
    return {"name": "Backpack", "surfaces": mb.surfaces, "translation": [0.0, 0.0, 0.0]}


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    nodes = [
        {"name": "Character"},                       # 0 root
        build_torso(),                               # 1
        build_head(),                                # 2
        build_arm(-1),                               # 3 ArmL
        build_arm(1),                                # 4 ArmR
        build_leg(-1),                               # 5 LegL
        build_leg(1),                                # 6 LegR
        build_backpack(),                            # 7 Backpack
    ]
    parents = [None, 0, 1, 1, 1, 0, 0, 1]
    for i, p in enumerate(parents):
        nodes[i]["parent"] = p
    # adjust local translations: Head/Arm/Backpack are children of Torso (which sits at y=0.94).
    nodes[2]["translation"] = [0.0, 0.5, 0.0]
    nodes[3]["translation"] = [-0.235, 0.47, 0.0]
    nodes[4]["translation"] = [0.235, 0.47, 0.0]
    nodes[7]["translation"] = [0.0, 0.0, 0.0]
    stats = export_nodes(OUT, nodes, scene_name="Explorer")
    print(f"[character] {stats}")


if __name__ == "__main__":
    main()
