#!/usr/bin/env python3
"""Small dependency-free GLB (glTF 2.0 binary) writer + geometry builder.

All models in this project are produced as .glb with named materials. Godot's
MaterialLibrary replaces the material definitions by name with shared PBR
textures/shaders at load time, so textures are not duplicated inside each GLB.
"""
from __future__ import annotations

import json
import math
import struct
from contextlib import contextmanager
from pathlib import Path

import numpy as np

# name: (baseColor RGB, metallic, roughness, flags)
# flags: "ds" double sided, "mask" alpha cutout, "blend", "emissive"
MATERIALS: dict[str, tuple] = {
    # ground / infrastructure
    "asphalt": ((0.20, 0.20, 0.22), 0.0, 0.95, ""),
    "road_mark_white": ((0.92, 0.92, 0.86), 0.0, 0.75, ""),
    "road_mark_yellow": ((0.95, 0.78, 0.2), 0.0, 0.75, ""),
    "sidewalk": ((0.62, 0.62, 0.58), 0.0, 0.9, ""),
    "terrain": ((0.45, 0.55, 0.35), 0.0, 1.0, ""),
    "sand": ((0.82, 0.74, 0.56), 0.0, 0.95, ""),
    "water": ((0.05, 0.3, 0.42), 0.1, 0.1, "ds"),
    "water_inland": ((0.08, 0.3, 0.36), 0.05, 0.08, "ds"),
    "waterfall": ((0.75, 0.88, 0.92), 0.0, 0.25, "ds"),
    "roof_tile": ((0.66, 0.36, 0.26), 0.0, 0.85, "ds"),
    "roof_metal": ((0.62, 0.66, 0.7), 0.25, 0.55, "ds"),
    "roof_concrete": ((0.48, 0.47, 0.44), 0.0, 0.92, "ds"),
    "facade_residential": ((0.9, 0.87, 0.8), 0.0, 0.9, "ds"),
    "facade_shophouse": ((0.92, 0.88, 0.78), 0.0, 0.88, "ds"),
    "shopfront": ((0.85, 0.8, 0.72), 0.0, 0.85, "ds"),
    "facade_hotel": ((0.9, 0.88, 0.84), 0.0, 0.82, "ds"),
    "glass_tower": ((0.24, 0.42, 0.55), 0.45, 0.15, "ds"),
    "facade_industrial": ((0.58, 0.62, 0.65), 0.2, 0.6, "ds"),
    "concrete": ((0.66, 0.65, 0.62), 0.0, 0.9, ""),
    "sandstone": ((0.72, 0.64, 0.5), 0.0, 0.9, ""),
    "temple_roof": ((0.58, 0.24, 0.14), 0.15, 0.6, "ds"),
    "rock": ((0.48, 0.44, 0.38), 0.0, 0.95, ""),
    "bark": ((0.42, 0.34, 0.24), 0.0, 0.95, ""),
    "palm_leaf": ((0.3, 0.52, 0.2), 0.0, 0.75, "ds mask"),
    "tree_leaf": ((0.26, 0.48, 0.18), 0.0, 0.78, "ds mask"),
    "banana_leaf": ((0.32, 0.55, 0.2), 0.0, 0.7, "ds mask"),
    "bush_leaf": ((0.26, 0.46, 0.18), 0.0, 0.8, "ds mask"),
    "awning_stripes": ((0.85, 0.5, 0.4), 0.0, 0.85, "ds"),
    "flag": ((0.2, 0.3, 0.65), 0.0, 0.8, "ds"),
    "soil": ((0.36, 0.28, 0.2), 0.0, 1.0, ""),
    # metals / paints
    "gold": ((1.0, 0.72, 0.22), 0.88, 0.25, ""),
    "gold_dark": ((0.78, 0.52, 0.14), 0.8, 0.35, ""),
    "silver": ((0.8, 0.82, 0.85), 0.85, 0.28, ""),
    "metal_dark": ((0.16, 0.18, 0.2), 0.6, 0.45, ""),
    "metal_light": ((0.72, 0.75, 0.78), 0.65, 0.35, ""),
    "metal_blue": ((0.12, 0.3, 0.52), 0.45, 0.5, ""),
    "metal_red": ((0.62, 0.14, 0.1), 0.35, 0.55, ""),
    "metal_green": ((0.14, 0.42, 0.3), 0.35, 0.5, ""),
    "metal_grey": ((0.42, 0.45, 0.48), 0.55, 0.45, ""),
    "crane_yellow": ((0.94, 0.68, 0.08), 0.35, 0.5, ""),
    "crane_red": ((0.72, 0.16, 0.1), 0.3, 0.55, ""),
    "container_blue": ((0.12, 0.3, 0.55), 0.25, 0.6, ""),
    "container_red": ((0.62, 0.16, 0.1), 0.25, 0.6, ""),
    "container_green": ((0.14, 0.42, 0.26), 0.25, 0.6, ""),
    "container_orange": ((0.8, 0.42, 0.12), 0.25, 0.6, ""),
    "container_white": ((0.82, 0.82, 0.78), 0.25, 0.6, ""),
    # walls / misc
    "white_wall": ((0.92, 0.9, 0.84), 0.0, 0.85, ""),
    "cream_wall": ((0.9, 0.83, 0.66), 0.0, 0.88, ""),
    "yellow_wall": ((0.92, 0.72, 0.2), 0.0, 0.85, ""),
    "red_wall": ((0.62, 0.2, 0.14), 0.0, 0.85, ""),
    "laterite": ((0.5, 0.23, 0.17), 0.0, 0.88, ""),
    "pink_wall": ((0.86, 0.6, 0.52), 0.0, 0.88, ""),
    "blue_wall": ((0.45, 0.66, 0.78), 0.0, 0.85, ""),
    "green_wall": ((0.46, 0.68, 0.52), 0.0, 0.85, ""),
    "dark_stone": ((0.28, 0.27, 0.26), 0.0, 0.9, ""),
    "marble": ((0.86, 0.85, 0.82), 0.0, 0.35, ""),
    "wood": ((0.48, 0.33, 0.2), 0.0, 0.88, ""),
    "wood_dark": ((0.28, 0.19, 0.12), 0.0, 0.9, ""),
    "thatch": ((0.62, 0.5, 0.28), 0.0, 0.95, "ds"),
    "bamboo": ((0.66, 0.58, 0.34), 0.0, 0.85, ""),
    "glass_blue": ((0.3, 0.52, 0.65), 0.5, 0.1, ""),
    "glass_dark": ((0.07, 0.12, 0.16), 0.5, 0.08, ""),
    "glass_teal": ((0.16, 0.4, 0.45), 0.5, 0.1, ""),
    "water_pool": ((0.12, 0.56, 0.66), 0.1, 0.05, ""),
    "emissive_warm": ((1.0, 0.85, 0.55), 0.0, 0.4, "emissive"),
    "emissive_white": ((0.95, 0.97, 1.0), 0.0, 0.4, "emissive"),
    "emissive_red": ((1.0, 0.2, 0.15), 0.0, 0.4, "emissive"),
    "emissive_green": ((0.2, 1.0, 0.45), 0.0, 0.4, "emissive"),
    "sign_red": ((0.72, 0.14, 0.1), 0.0, 0.7, ""),
    "sign_blue": ((0.12, 0.32, 0.6), 0.0, 0.7, ""),
    "sign_green": ((0.12, 0.45, 0.26), 0.0, 0.7, ""),
    "sign_yellow": ((0.95, 0.78, 0.14), 0.0, 0.7, ""),
    "sign_white": ((0.94, 0.93, 0.9), 0.0, 0.75, ""),
    "fabric_red": ((0.78, 0.2, 0.16), 0.0, 0.9, "ds"),
    "fabric_blue": ((0.16, 0.36, 0.66), 0.0, 0.9, "ds"),
    "fabric_yellow": ((0.92, 0.74, 0.2), 0.0, 0.9, "ds"),
    "fabric_white": ((0.93, 0.92, 0.87), 0.0, 0.9, "ds"),
    "fabric_green": ((0.18, 0.48, 0.34), 0.0, 0.9, "ds"),
    # character
    "skin": ((0.64, 0.45, 0.32), 0.0, 0.8, ""),
    "hair": ((0.08, 0.07, 0.06), 0.0, 0.8, ""),
    "shirt": ((0.16, 0.42, 0.6), 0.0, 0.85, ""),
    "shorts": ((0.22, 0.24, 0.28), 0.0, 0.85, ""),
    "shoes": ((0.1, 0.09, 0.09), 0.0, 0.8, ""),
    "hat": ((0.8, 0.7, 0.45), 0.0, 0.85, ""),
    "backpack": ((0.24, 0.3, 0.2), 0.0, 0.85, ""),
    "eye": ((0.05, 0.05, 0.05), 0.0, 0.4, ""),
}


def _mat_json(name: str) -> dict:
    rgb, metal, rough, flags = MATERIALS.get(name, ((0.7, 0.7, 0.7), 0.0, 0.8, ""))
    m: dict = {
        "name": name,
        "pbrMetallicRoughness": {
            "baseColorFactor": [rgb[0], rgb[1], rgb[2], 1.0],
            "metallicFactor": metal,
            "roughnessFactor": rough,
        },
    }
    if "ds" in flags:
        m["doubleSided"] = True
    if "mask" in flags:
        m["alphaMode"] = "MASK"
        m["alphaCutoff"] = 0.4
    if "blend" in flags:
        m["alphaMode"] = "BLEND"
    if "emissive" in flags:
        m["emissiveFactor"] = [rgb[0], rgb[1], rgb[2]]
    return m


def normalize(v) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    ln = np.linalg.norm(v)
    return v / ln if ln > 1e-12 else np.array([0.0, 1.0, 0.0])


class Surface:
    """One material primitive: triangle soup with optional UVs and colours."""

    def __init__(self, material: str):
        self.material = material
        self.positions: list[list[float]] = []
        self.normals: list[list[float]] = []
        self.uvs: list[list[float]] = []
        self.colors: list[list[float]] = []
        self.indices: list[int] = []
        self.has_uv = False
        self.has_color = False

    def add_vertex(self, pos, normal=None, uv=None, color=None) -> int:
        self.positions.append([float(pos[0]), float(pos[1]), float(pos[2])])
        n = normalize(normal) if normal is not None else np.array([0.0, 1.0, 0.0])
        self.normals.append([float(n[0]), float(n[1]), float(n[2])])
        if uv is not None:
            self.has_uv = True
            self.uvs.append([float(uv[0]), float(uv[1])])
        else:
            self.uvs.append([0.0, 0.0])
        if color is not None:
            self.has_color = True
            if len(color) == 3:
                self.colors.append([float(color[0]), float(color[1]), float(color[2]), 1.0])
            else:
                self.colors.append([float(color[0]), float(color[1]), float(color[2]), float(color[3])])
        else:
            self.colors.append([1.0, 1.0, 1.0, 1.0])
        return len(self.positions) - 1

    def tri(self, p0, p1, p2, normal=None, uv0=None, uv1=None, uv2=None, color=None,
            n0=None, n1=None, n2=None, colors=None) -> None:
        if normal is None and n0 is None:
            fn = np.cross(np.asarray(p1, dtype=float) - np.asarray(p0, dtype=float),
                          np.asarray(p2, dtype=float) - np.asarray(p0, dtype=float))
            nrm = normalize(fn)
            normal = (nrm, nrm, nrm)
        elif normal is not None and n0 is None:
            normal = (normal, normal, normal)
        else:
            normal = (n0, n1, n2)
        c = colors if colors is not None else (color, color, color)
        i0 = self.add_vertex(p0, normal[0], uv0, c[0])
        i1 = self.add_vertex(p1, normal[1], uv1, c[1])
        i2 = self.add_vertex(p2, normal[2], uv2, c[2])
        self.indices.extend([i0, i1, i2])

    def quad(self, p0, p1, p2, p3, normal=None, uvs=None, color=None, colors=None) -> None:
        u0, u1, u2, u3 = uvs if uvs is not None else (None, None, None, None)
        c0, c1, c2, c3 = colors if colors is not None else (color, color, color, color)
        if normal is None:
            fn = np.cross(np.asarray(p2, dtype=float) - np.asarray(p0, dtype=float),
                          np.asarray(p3, dtype=float) - np.asarray(p0, dtype=float))
            normal = normalize(fn)
        self.tri(p0, p1, p2, normal=normal, uv0=u0, uv1=u1, uv2=u2, color=c0, colors=(c0, c1, c2))
        self.tri(p0, p2, p3, normal=normal, uv0=u0, uv1=u2, uv2=u3, color=c0, colors=(c0, c2, c3))

    def merge(self, other: "Surface") -> None:
        base = len(self.positions)
        self.positions.extend(other.positions)
        self.normals.extend(other.normals)
        self.uvs.extend(other.uvs)
        self.colors.extend(other.colors)
        self.indices.extend([i + base for i in other.indices])
        self.has_uv = self.has_uv or other.has_uv
        self.has_color = self.has_color or other.has_color

    def count_tris(self) -> int:
        return len(self.indices) // 3


class ModelBuilder:
    """Geometry builder with transform stack. Coordinates: x east, y up, z south."""

    def __init__(self):
        self.surfaces: dict[str, Surface] = {}
        self.xf = np.eye(4, dtype=np.float64)
        self._stack: list[np.ndarray] = []

    # ------------------------------------------------------------ transforms
    @contextmanager
    def at(self, x=0.0, y=0.0, z=0.0, yaw=0.0, scale=1.0, pitch=0.0, roll=0.0):
        old = self.xf
        m = np.eye(4)
        cy, sy = math.cos(yaw), math.sin(yaw)
        cp, sp = math.cos(pitch), math.sin(pitch)
        cr, sr = math.cos(roll), math.sin(roll)
        ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
        rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
        rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
        m[:3, :3] = (ry @ rx @ rz) * scale
        m[:3, 3] = [x, y, z]
        self.xf = old @ m
        try:
            yield self
        finally:
            self.xf = old

    def _tp(self, p):
        v = self.xf @ np.array([p[0], p[1], p[2], 1.0])
        return v[:3]

    def _tn(self, n):
        r = self.xf[:3, :3]
        try:
            inv = np.linalg.inv(r).T
        except np.linalg.LinAlgError:
            inv = r
        return normalize(inv @ np.asarray(n, dtype=float))

    def surf(self, mat: str) -> Surface:
        if mat not in self.surfaces:
            self.surfaces[mat] = Surface(mat)
        return self.surfaces[mat]

    # ------------------------------------------------------------ primitives
    def tri(self, mat, p0, p1, p2, normal=None, uv0=None, uv1=None, uv2=None, color=None,
            n0=None, n1=None, n2=None, colors=None):
        s = self.surf(mat)
        P = [self._tp(p) for p in (p0, p1, p2)]
        if n0 is not None:
            n0, n1, n2 = self._tn(n0), self._tn(n1), self._tn(n2)
        elif normal is not None:
            normal = self._tn(normal)
        s.tri(P[0], P[1], P[2], normal=normal, uv0=uv0, uv1=uv1, uv2=uv2, color=color,
              n0=n0, n1=n1, n2=n2, colors=colors)

    def quad(self, mat, p0, p1, p2, p3, normal=None, uvs=None, color=None, colors=None):
        s = self.surf(mat)
        P = [self._tp(p) for p in (p0, p1, p2, p3)]
        if normal is not None:
            normal = self._tn(normal)
        if colors is not None:
            cc = tuple(self._tn(c) if False else c for c in colors)
        elif color is not None:
            cc = (color, color, color, color)
        else:
            cc = None
        s.quad(P[0], P[1], P[2], P[3], normal=normal, uvs=uvs, colors=cc, color=color)

    def box(self, mat, center, size, yaw=0.0, color=None, uv_scale=1.0, top_mat=None, bottom=True,
            faces=("+x", "-x", "+z", "-z", "+y", "-y")):
        """Axis-aligned box around center (with optional yaw around its centre)."""
        cx, cy, cz = center
        sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        c, s = math.cos(yaw), math.sin(yaw)

        def tr(p):
            x, y, z = p
            return (cx + x * c + z * s, cy + y, cz - x * s + z * c)

        def add_face(key, pts, n, uvs, mt):
            if key not in faces:
                return
            P = [tr(p) for p in pts]
            N = self._tn((n[0] * c + n[2] * s, n[1], -n[0] * s + n[2] * c))
            self.surf(mt).quad(P[0], P[1], P[2], P[3], normal=N, uvs=uvs, color=color)

        # +x face
        add_face("+x", [(sx, -sy, sz), (sx, -sy, -sz), (sx, sy, -sz), (sx, sy, sz)], (1, 0, 0),
                 [(0, sz / uv_scale * 2), (sz * 2 / uv_scale, sz * 2 / uv_scale), (sz * 2 / uv_scale, 0), (0, 0)], mat)
        add_face("-x", [(-sx, -sy, -sz), (-sx, -sy, sz), (-sx, sy, sz), (-sx, sy, -sz)], (-1, 0, 0),
                 [(0, sz * 2 / uv_scale), (sz * 2 / uv_scale, sz * 2 / uv_scale), (sz * 2 / uv_scale, 0), (0, 0)], mat)
        add_face("+z", [(-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)], (0, 0, 1),
                 [(0, sx * 2 / uv_scale), (sx * 2 / uv_scale, sx * 2 / uv_scale), (sx * 2 / uv_scale, 0), (0, 0)], mat)
        add_face("-z", [(sx, -sy, -sz), (-sx, -sy, -sz), (-sx, sy, -sz), (sx, sy, -sz)], (0, 0, -1),
                 [(0, sx * 2 / uv_scale), (sx * 2 / uv_scale, sx * 2 / uv_scale), (sx * 2 / uv_scale, 0), (0, 0)], mat)
        # top / bottom
        tm = top_mat or mat
        add_face("+y", [(-sx, sy, -sz), (-sx, sy, sz), (sx, sy, sz), (sx, sy, -sz)], (0, 1, 0),
                 [(0, 0), (0, 1), (1, 1), (1, 0)], tm)
        if bottom:
            add_face("-y", [(-sx, -sy, sz), (-sx, -sy, -sz), (sx, -sy, -sz), (sx, -sy, sz)], (0, -1, 0),
                     [(0, 1), (0, 0), (1, 0), (1, 1)], mat)

    def cylinder(self, mat, base, r_top, r_bot, height, segs=12, color=None, top=True, bottom=False,
                 top_mat=None, smooth=True, uv_scale=1.0):
        bx, by, bz = base
        s = self.surf(mat)
        ring_t = []
        ring_b = []
        for i in range(segs):
            a = i / segs * math.tau
            ca, sa = math.cos(a), math.sin(a)
            ring_t.append((bx + ca * r_top, by + height, bz + sa * r_top))
            ring_b.append((bx + ca * r_bot, by, bz + sa * r_bot))
        for i in range(segs):
            j = (i + 1) % segs
            p0, p1, p2, p3 = ring_b[i], ring_b[j], ring_t[j], ring_t[i]
            # local normals for smooth sides
            a0 = i / segs * math.tau
            a1 = j / segs * math.tau
            n0 = (math.cos(a0), 0.0, math.sin(a0))
            n1 = (math.cos(a1), 0.0, math.sin(a1))
            if smooth:
                slope = (r_bot - r_top) / max(height, 1e-5)
                nn0 = normalize((n0[0], slope, n0[2]))
                nn1 = normalize((n1[0], slope, n1[2]))
                s.tri(self._tp(p1), self._tp(p0), self._tp(p3), n0=self._tn(nn1), n1=self._tn(nn0), n2=self._tn(nn0),
                      uv0=((i + 1) / segs * uv_scale, 0), uv1=(i / segs * uv_scale, 0), uv2=(i / segs * uv_scale, height / uv_scale), color=color)
                s.tri(self._tp(p1), self._tp(p3), self._tp(p2), n0=self._tn(nn1), n1=self._tn(nn0), n2=self._tn(nn1),
                      uv0=((i + 1) / segs * uv_scale, 0), uv1=(i / segs * uv_scale, height / uv_scale), uv2=((i + 1) / segs * uv_scale, height / uv_scale), color=color)
            else:
                s.quad(self._tp(p1), self._tp(p0), self._tp(p3), self._tp(p2), color=color)
        tm = top_mat or mat
        if top and r_top > 0.001:
            for i in range(segs):
                j = (i + 1) % segs
                self.tri(tm, (bx, by + height, bz), ring_t[j], ring_t[i], normal=(0, 1, 0), color=color)
        if bottom and r_bot > 0.001:
            for i in range(segs):
                j = (i + 1) % segs
                self.tri(mat, (bx, by, bz), ring_b[i], ring_b[j], normal=(0, -1, 0), color=color)

    def cone(self, mat, base, radius, height, segs=12, color=None, top_mat=None, top=True):
        self.cylinder(mat, base, 0.001, radius, height, segs=segs, color=color, top=False, top_mat=top_mat)
        if top:
            bx, by, bz = base
            for i in range(segs):
                j = (i + 1) % segs
                a0, a1 = i / segs * math.tau, j / segs * math.tau
                p0 = (bx + math.cos(a0) * radius, by, bz + math.sin(a0) * radius)
                p1 = (bx + math.cos(a1) * radius, by, bz + math.sin(a1) * radius)
                self.tri(color and top_mat or top_mat or mat, (bx, by, bz), p1, p0, normal=(0, -1, 0), color=color)

    def sphere(self, mat, center, radius, segs=16, rings=10, color=None, yscale=1.0):
        cx, cy, cz = center
        s = self.surf(mat)
        grid = []
        for r in range(rings + 1):
            lat = -math.pi * 0.5 + math.pi * r / rings
            y = math.sin(lat) * radius * yscale
            rr = math.cos(lat) * radius
            row = []
            for i in range(segs):
                lon = i / segs * math.tau
                nx, ny, nz = math.cos(lat) * math.cos(lon), math.sin(lat), math.cos(lat) * math.sin(lon)
                row.append(((cx + nx * radius, cy + y, cz + nz * radius), (nx, ny / max(yscale, 0.01), nz)))
            grid.append(row)
        for r in range(rings):
            for i in range(segs):
                j = (i + 1) % segs
                p00, n00 = grid[r][i]
                p01, n01 = grid[r][j]
                p10, n10 = grid[r + 1][i]
                p11, n11 = grid[r + 1][j]
                s.tri(self._tp(p00), self._tp(p10), self._tp(p11),
                      n0=self._tn(n00), n1=self._tn(n10), n2=self._tn(n11), color=color)
                s.tri(self._tp(p00), self._tp(p11), self._tp(p01),
                      n0=self._tn(n00), n1=self._tn(n11), n2=self._tn(n01), color=color)

    def torus(self, mat, center, major_r, minor_r, segs=24, sides=10, color=None, yscale=1.0):
        cx, cy, cz = center
        s = self.surf(mat)
        for i in range(segs):
            a0 = i / segs * math.tau
            a1 = (i + 1) / segs * math.tau
            for k in range(sides):
                b0 = k / sides * math.tau
                b1 = (k + 1) / sides * math.tau

                def P(a, b):
                    rr = major_r + minor_r * math.cos(b)
                    return (cx + math.cos(a) * rr, cy + math.sin(b) * minor_r * yscale, cz + math.sin(a) * rr)

                def N(a, b):
                    return normalize((math.cos(a) * math.cos(b), math.sin(b) / max(yscale, 0.01), math.sin(a) * math.cos(b)))

                p00, p01, p10, p11 = P(a0, b0), P(a0, b1), P(a1, b0), P(a1, b1)
                n00, n01, n10, n11 = N(a0, b0), N(a0, b1), N(a1, b0), N(a1, b1)
                s.tri(self._tp(p00), self._tp(p10), self._tp(p11),
                      n0=self._tn(n00), n1=self._tn(n10), n2=self._tn(n11), color=color)
                s.tri(self._tp(p00), self._tp(p11), self._tp(p01),
                      n0=self._tn(n00), n1=self._tn(n11), n2=self._tn(n01), color=color)

    def pyramid_roof(self, mat, center, width, depth, height, yaw=0.0, overhang=0.4, color=None, ridge=0.0):
        """Hipped/pyramid roof with optional ridge length (ridge=0 -> pyramid)."""
        cx, cy, cz = center
        w = width * 0.5 + overhang
        d = depth * 0.5 + overhang
        c, s = math.cos(yaw), math.sin(yaw)

        def tr(x, y, z):
            return (cx + x * c + z * s, cy + y, cz - x * s + z * c)

        corners = [tr(-w, 0, -d), tr(w, 0, -d), tr(w, 0, d), tr(-w, 0, d)]
        cxyz = np.array(tr(0, 0, 0), dtype=float)

        def out_tri(a, b, c):
            pa, pb, pc = (np.asarray(p, dtype=float) for p in (a, b, c))
            nrm = np.cross(pb - pa, pc - pa)
            hint = (pa + pb + pc) / 3.0 - cxyz
            hint[1] = abs(hint[1]) + 0.2
            if float(np.dot(nrm, hint)) < 0.0:
                b, c = c, b
            self.tri(mat, a, b, c, color=color)

        if ridge <= 0.01:
            apex = tr(0, height, 0)
            for i in range(4):
                out_tri(corners[i], corners[(i + 1) % 4], apex)
        else:
            r = min(ridge * 0.5, w * 0.9)
            ra, rb = tr(-r, height, 0), tr(r, height, 0)
            out_tri(corners[0], corners[1], rb)
            out_tri(corners[0], rb, ra)
            out_tri(corners[2], corners[3], ra)
            out_tri(corners[2], ra, rb)
            out_tri(corners[1], corners[2], rb)
            out_tri(corners[1], rb, ra)
            out_tri(corners[3], corners[0], ra)
            out_tri(corners[3], ra, rb)

    def count_tris(self) -> int:
        return sum(s.count_tris() for s in self.surfaces.values())

    def merge_from(self, other: "ModelBuilder") -> None:
        for name, surf in other.surfaces.items():
            self.surf(name).merge(surf)


# --------------------------------------------------------------------------- GLB export
def _write_glb(path: Path, nodes: list[dict], scene_name: str = "Scene") -> None:
    """nodes: list of dicts {name, surfaces: {mat: Surface}, translation?, rotation?, scale?, children?: [indices]}."""
    json_nodes = []
    meshes = []
    materials_json = []
    mat_index: dict[str, int] = {}
    accessors = []
    buffer_views = []
    blob = bytearray()

    def add_view(data: bytes, target: int) -> int:
        while len(blob) % 4 != 0:
            blob.append(0)
        off = len(blob)
        blob.extend(data)
        buffer_views.append({"buffer": 0, "byteOffset": off, "byteLength": len(data), "target": target})
        return len(buffer_views) - 1

    def get_mat(name: str) -> int:
        if name not in mat_index:
            mat_index[name] = len(materials_json)
            materials_json.append(_mat_json(name))
        return mat_index[name]

    def add_accessor(view: int, comp_type: int, count: int, atype: str, minmax=None) -> int:
        acc = {"bufferView": view, "componentType": comp_type, "count": count, "type": atype}
        if minmax is not None:
            acc["min"], acc["max"] = minmax
        accessors.append(acc)
        return len(accessors) - 1

    for nd in nodes:
        node_json: dict = {"name": nd.get("name", "Node")}
        if nd.get("surfaces"):
            prims = []
            for mname, surf in nd["surfaces"].items():
                if not surf.indices:
                    continue
                pos = np.asarray(surf.positions, dtype=np.float32)
                nrm = np.asarray(surf.normals, dtype=np.float32)
                idx = np.asarray(surf.indices, dtype=np.uint32)
                pv = add_view(pos.tobytes(), 34962)
                nv = add_view(nrm.tobytes(), 34962)
                attrs = {}
                attrs["POSITION"] = add_accessor(pv, 5126, len(pos), "VEC3",
                                                 minmax=[[float(x) for x in pos.min(axis=0)], [float(x) for x in pos.max(axis=0)]])
                attrs["NORMAL"] = add_accessor(nv, 5126, len(nrm), "VEC3")
                if surf.has_uv:
                    uv = np.asarray(surf.uvs, dtype=np.float32)
                    uv_v = add_view(uv.tobytes(), 34962)
                    attrs["TEXCOORD_0"] = add_accessor(uv_v, 5126, len(uv), "VEC2")
                if surf.has_color or True:
                    col = np.asarray(surf.colors, dtype=np.float32)
                    if not surf.has_color:
                        col[:] = 1.0
                    cv = add_view(col.tobytes(), 34962)
                    attrs["COLOR_0"] = add_accessor(cv, 5126, len(col), "VEC4")
                iv = add_view(idx.tobytes(), 34963)
                ia = add_accessor(iv, 5125, len(idx), "SCALAR")
                prims.append({"attributes": attrs, "indices": ia, "material": get_mat(mname), "mode": 4})
            mesh_idx = len(meshes)
            meshes.append({"name": nd.get("name", "Mesh"), "primitives": prims})
            node_json["mesh"] = mesh_idx
        if "translation" in nd:
            node_json["translation"] = [float(v) for v in nd["translation"]]
        if "rotation" in nd:
            node_json["rotation"] = [float(v) for v in nd["rotation"]]
        if "scale" in nd:
            node_json["scale"] = [float(v) for v in nd["scale"]]
        if nd.get("children"):
            node_json["children"] = nd["children"]
        json_nodes.append(node_json)

    roots = [i for i in range(len(nodes)) if nodes[i].get("parent") is None]
    for i, nd in enumerate(nodes):
        if nd.get("parent") is not None:
            json_nodes[nd["parent"]].setdefault("children", []).append(i)

    gltf = {
        "asset": {"version": "2.0", "generator": "GTA Map Kampong Som procedural asset pipeline"},
        "scene": 0,
        "scenes": [{"name": scene_name, "nodes": roots}],
        "nodes": json_nodes,
        "meshes": meshes,
        "materials": materials_json,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(blob)}],
    }
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "
    while len(blob) % 4 != 0:
        blob.append(0)
    total = 12 + 8 + len(json_bytes) + 8 + len(blob)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total))
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        f.write(struct.pack("<II", len(blob), 0x004E4942))
        f.write(blob)


def export_model(path: Path, mb: ModelBuilder, name: str = "Model") -> dict:
    """Export a single-node model; returns stats."""
    _write_glb(path, [{"name": name, "surfaces": mb.surfaces}], scene_name=name)
    return {"path": str(path), "tris": mb.count_tris(), "materials": len(mb.surfaces),
            "bytes": path.stat().st_size}


def export_nodes(path: Path, nodes: list[dict], scene_name: str = "Model") -> dict:
    _write_glb(path, nodes, scene_name=scene_name)
    tris = sum(s.count_tris() for nd in nodes for s in nd.get("surfaces", {}).values())
    return {"path": str(path), "tris": tris, "nodes": len(nodes), "bytes": path.stat().st_size}
