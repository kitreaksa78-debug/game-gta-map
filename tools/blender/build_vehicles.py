"""Blender (artist step): builds the street vehicles for Kampong Som Explorer.

Run headless:
  blender -b -P tools/blender/build_vehicles.py -- [--preview /tmp/bl/preview.png]

Each vehicle is modelled from real-world proportions (sedan, SUV, pickup, tuk-tuk,
motorbike), bevelled for smooth 3D shading and exported as .glb (glTF 2.0) into
assets/models/props/.  Material names match scripts/material_library.gd so the game
swaps them for its shared PBR materials.

Models (front faces -X in Blender, +X stays +X, Blender Z-up -> glTF Y-up):
  car_sedan_white, car_sedan_red, car_suv_silver, car_pickup_blue,
  car_hatch_yellow, tuk_tuk, motorbike
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "assets", "models", "props")
PREVIEW = None
if "--" in sys.argv:
    args = sys.argv[sys.argv.index("--") + 1:]
    if "--preview" in args:
        PREVIEW = args[args.index("--preview") + 1]

# ---------------------------------------------------------------- scene / materials
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def srgb_to_lin(c):
    return tuple(((v / 12.92) if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c)


MAT_DEFS = {
    # name: (srgb colour, metallic, roughness, emission srgb or None)
    "car_paint_white": ((0.93, 0.93, 0.91), 0.35, 0.28, None),
    "car_paint_red": ((0.72, 0.07, 0.06), 0.40, 0.26, None),
    "car_paint_silver": ((0.62, 0.64, 0.67), 0.75, 0.30, None),
    "car_paint_blue": ((0.07, 0.21, 0.55), 0.40, 0.26, None),
    "car_paint_black": ((0.035, 0.035, 0.04), 0.45, 0.24, None),
    "car_paint_yellow": ((0.93, 0.70, 0.08), 0.40, 0.28, None),
    "car_glass": ((0.025, 0.045, 0.07), 0.55, 0.06, None),
    "car_tire": ((0.035, 0.035, 0.038), 0.0, 0.92, None),
    "car_chrome": ((0.82, 0.84, 0.87), 0.95, 0.12, None),
    "car_trim": ((0.07, 0.07, 0.075), 0.0, 0.62, None),
    "car_light_front": ((0.95, 0.94, 0.86), 0.1, 0.15, (1.0, 0.96, 0.86)),
    "car_light_rear": ((0.75, 0.05, 0.04), 0.1, 0.2, (1.0, 0.08, 0.05)),
    "plate_white": ((0.92, 0.92, 0.88), 0.0, 0.5, None),
    "tuk_canopy_red": ((0.72, 0.10, 0.09), 0.0, 0.75, None),
    "tuk_canopy_blue": ((0.08, 0.28, 0.62), 0.0, 0.75, None),
    "seat_dark": ((0.11, 0.095, 0.08), 0.0, 0.8, None),
}
MATS = {}


def material(name):
    if name in MATS:
        return MATS[name]
    col, metal, rough, emis = MAT_DEFS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    lin = srgb_to_lin(col)
    bsdf.inputs["Base Color"].default_value = (lin[0], lin[1], lin[2], 1.0)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if emis is not None:
        le = srgb_to_lin(emis)
        bsdf.inputs["Emission Color"].default_value = (le[0], le[1], le[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = 3.0
    MATS[name] = m
    return m


# ---------------------------------------------------------------- mesh helpers
def make_mesh(name, verts, faces, mat, bevel=0.0, segments=2, smooth=True, angle=38.0, subdiv=0):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    me.materials.append(material(mat))
    for p in me.polygons:
        p.use_smooth = smooth
    if subdiv and subdiv > 0:
        md = ob.modifiers.new("subdiv", "SUBSURF")
        md.levels = subdiv
        md.render_levels = subdiv
        md.subdivision_type = "CATMULL_CLARK"
    if bevel > 0.0:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = segments
        md.limit_method = "ANGLE"
        md.angle_limit = math.radians(angle)
        md.harden_normals = False
    return ob


def box(name, center, size, mat, bevel=0.0, segments=2, smooth=False, subdiv=0):
    cx, cy, cz = center
    sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    v = [(cx - sx, cy - sy, cz - sz), (cx + sx, cy - sy, cz - sz), (cx + sx, cy + sy, cz - sz), (cx - sx, cy + sy, cz - sz),
         (cx - sx, cy - sy, cz + sz), (cx + sx, cy - sy, cz + sz), (cx + sx, cy + sy, cz + sz), (cx - sx, cy + sy, cz + sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return make_mesh(name, v, f, mat, bevel=bevel, segments=segments, smooth=(bevel > 0.0 and smooth), subdiv=subdiv)


def extrude_profile(name, prof, half_w, mat, bevel=0.0, segments=3, subdiv=0):
    """Extrude a closed (x, z) outline along Y (symmetric, half width half_w)."""
    n = len(prof)
    verts = [(x, -half_w, z) for x, z in prof] + [(x, half_w, z) for x, z in prof]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return make_mesh(name, verts, faces, mat, bevel=bevel, segments=segments, subdiv=subdiv)


def loft(name, ring_a, ring_b, mat, bevel=0.0, segments=2, subdiv=0):
    """Closed loft between two quads given as 4 (x, y, z) corners each (same winding)."""
    verts = list(ring_a) + list(ring_b)
    faces = []
    for i in range(4):
        j = (i + 1) % 4
        faces.append((i, j, 4 + j, 4 + i))
    faces.append((0, 3, 2, 1))
    faces.append((4, 5, 6, 7))
    return make_mesh(name, verts, faces, mat, bevel=bevel, segments=segments, subdiv=subdiv)


def wheel(name, center, radius, width, rim_mat="car_chrome", segs=32, tire_mat="car_tire", hub=True):
    """Wheel with axis along Y (left/right side of the car)."""
    cx, cy, cz = center
    hw = width * 0.5
    verts = []
    for s in (-hw, hw):
        for i in range(segs):
            a = i / segs * math.tau
            verts.append((cx + math.cos(a) * radius, cy + s, cz + math.sin(a) * radius))
    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        faces.append((i, j, segs + j, segs + i))
    faces.append(tuple(range(segs - 1, -1, -1)))
    faces.append(tuple(range(segs, 2 * segs)))
    obs = [make_mesh(name, verts, faces, tire_mat, bevel=0.045, segments=3, angle=50.0)]
    if hub:
        r2 = radius * 0.62
        for s in (-1.0, 1.0):
            yy = cy + s * (hw + 0.006)
            hv = []
            for i in range(segs):
                a = i / segs * math.tau
                hv.append((cx + math.cos(a) * r2, yy, cz + math.sin(a) * r2))
            faces2 = [tuple(range(segs - 1, -1, -1)) if s < 0 else tuple(range(segs))]
            # thin disc with a tiny depth so it has two sides
            hv2 = [(x, yy + s * 0.02, z) for x, y, z in hv]
            verts2 = hv + hv2
            f2 = []
            for i in range(segs):
                j = (i + 1) % segs
                f2.append((i, j, segs + j, segs + i))
            f2.append(tuple(range(segs)) if s > 0 else tuple(range(segs - 1, -1, -1)))
            f2.append(tuple(range(segs, 2 * segs)) if s > 0 else tuple(range(2 * segs - 1, segs - 1, -1)))
            obs.append(make_mesh(name + "_hub", verts2, f2, rim_mat, bevel=0.0, segments=1, smooth=False))
    return obs


# ---------------------------------------------------------------- vehicle builders
def build_car(paint, kind="sedan"):
    """Returns list of objects. Front = -X, ground = z 0."""
    obs = []
    if kind == "sedan":
        L, W, belt, roof = 4.70, 1.82, 1.00, 1.46
        body_prof = [(-2.35, 0.36), (-2.35, 0.70), (-2.28, 0.83), (-1.30, 0.93), (-0.20, 0.985),
                     (0.90, belt), (1.42, 0.975), (2.24, 0.90), (2.35, 0.74), (2.35, 0.36)]
        cab_b = (-0.95, 0.92)
        cab_t = (-0.36, 0.60)
        cab_hw = (0.84, 0.69)
        wheel_r, wheel_x = 0.335, (-1.45, 1.42)
        wheel_y = 0.80
    elif kind == "hatch":
        L, W, belt, roof = 4.05, 1.74, 1.00, 1.50
        body_prof = [(-2.02, 0.36), (-2.02, 0.70), (-1.96, 0.84), (-1.15, 0.93), (-0.25, 0.985),
                     (0.80, belt), (1.35, 0.99), (1.82, 0.94), (2.02, 0.80), (2.02, 0.36)]
        cab_b = (-0.95, 1.62)
        cab_t = (-0.42, 1.28)
        cab_hw = (0.81, 0.67)
        wheel_r, wheel_x = 0.315, (-1.28, 1.26)
        wheel_y = 0.76
    elif kind == "suv":
        L, W, belt, roof = 4.85, 1.94, 1.14, 1.80
        body_prof = [(-2.42, 0.44), (-2.42, 0.86), (-2.34, 1.00), (-1.25, 1.08), (-0.20, 1.125),
                     (1.00, belt), (1.55, 1.115), (2.30, 1.04), (2.42, 0.90), (2.42, 0.44)]
        cab_b = (-1.30, 1.85)
        cab_t = (-1.12, 1.55)
        cab_hw = (0.90, 0.76)
        wheel_r, wheel_x = 0.38, (-1.52, 1.48)
        wheel_y = 0.85
        roof = 1.82
    else:  # pickup
        L, W, belt, roof = 5.25, 1.90, 1.10, 1.80
        body_prof = [(-2.62, 0.46), (-2.62, 0.88), (-2.54, 1.04), (-1.35, 1.10), (-0.15, 1.14),
                     (0.25, belt), (2.58, belt), (2.62, 1.06), (2.62, 0.46)]
        cab_b = (-0.60, 0.30)
        cab_t = (-0.52, 0.18)
        cab_hw = (0.87, 0.74)
        wheel_r, wheel_x = 0.39, (-1.62, 1.55)
        wheel_y = 0.84
        roof = 1.82

    hw = W * 0.5
    # main body shell
    obs.append(extrude_profile("body", body_prof, hw, paint, bevel=0.085, segments=4, subdiv=2))
    # greenhouse (glass) + roof panel
    z0 = belt + 0.005 if kind != "pickup" else 1.13
    xb0, xb1 = cab_b
    xt0, xt1 = cab_t
    hb, ht = cab_hw
    ring_b = [(xb0, -hb, z0), (xb1, -hb, z0), (xb1, hb, z0), (xb0, hb, z0)]
    ring_t = [(xt0, -ht, roof), (xt1, -ht, roof), (xt1, ht, roof), (xt0, ht, roof)]
    obs.append(loft("glass", ring_b, ring_t, "car_glass", bevel=0.045, segments=3, subdiv=1))
    # roof panel (paint) with slight overhang
    obs.append(box("roof", ((xt0 + xt1) * 0.5, 0.0, roof - 0.02), ((xt1 - xt0) + 0.10, ht * 2 + 0.06, 0.085),
                   paint, bevel=0.035, segments=3, smooth=False, subdiv=1))
    # A/B/C pillars (paint) over the glass sides
    for py in (-1.0, 1.0):
        for (xa, xc) in ((xt0, xb0), (xt1, xb1)):
            obs.append(box("pillar", ((xa + xc) * 0.5, py * (hb + 0.012), (z0 + roof) * 0.5),
                           (0.11, 0.035, roof - z0 + 0.02), paint, bevel=0.012, segments=1, smooth=False))
        # B pillar (middle)
        xm_b = xb0 + (xb1 - xb0) * 0.52
        xm_t = xt0 + (xt1 - xt0) * 0.52
        obs.append(box("pillar_b", ((xm_b + xm_t) * 0.5, py * (hb + 0.010), (z0 + roof) * 0.5),
                       (0.10, 0.03, roof - z0 + 0.02), "car_trim", bevel=0.010, segments=1, smooth=False))
    # wheel arches (dark trim) + wheels + rims
    for wx in wheel_x:
        for sy in (-1.0, 1.0):
            obs += wheel("wheel", (wx, sy * (wheel_y + 0.055), wheel_r), wheel_r, 0.245)
            # arch lip
            obs.append(box("arch", (wx, sy * (hw - 0.015), wheel_r + 0.10), (wheel_r * 2.32, 0.06, 0.10),
                           "car_trim", bevel=0.02, segments=1, smooth=False))
    # bumpers / lower skid
    fx = body_prof[0][0]
    rx = body_prof[-1][0]
    z_lo = body_prof[0][1]
    obs.append(box("bumper_f", (fx + 0.035, 0.0, z_lo + 0.10), (0.10, W - 0.10, 0.17), "car_trim", bevel=0.03, segments=2))
    obs.append(box("bumper_r", (rx - 0.035, 0.0, z_lo + 0.10), (0.10, W - 0.10, 0.17), "car_trim", bevel=0.03, segments=2))
    # grille
    obs.append(box("grille", (fx + 0.015, 0.0, z_lo + 0.30), (0.05, W * 0.46, 0.15), "car_trim", bevel=0.02, segments=1, smooth=False))
    obs.append(box("grille_chrome", (fx + 0.005, 0.0, z_lo + 0.30), (0.03, W * 0.46 + 0.08, 0.03), "car_chrome", bevel=0.008, segments=1, smooth=False))
    # headlights
    for sy in (-1.0, 1.0):
        obs.append(box("headlight", (fx + 0.01, sy * (hw - 0.36), z_lo + 0.40), (0.07, 0.36, 0.12),
                       "car_light_front", bevel=0.02, segments=2))
        obs.append(box("taillight", (rx - 0.02, sy * (hw - 0.34), z_lo + (0.46 if kind == "sedan" else 0.62)), (0.06, 0.40, 0.13),
                       "car_light_rear", bevel=0.02, segments=2))
        # mirrors
        obs.append(box("mirror", (cab_b[0] + 0.14, sy * (hb + 0.085), z0 + 0.07), (0.15, 0.15, 0.085), paint, bevel=0.03, segments=2))
        # door handles
        for hx in ((-0.15, 0.55) if kind in ("sedan", "hatch") else (-0.35, 0.45, 1.15)):
            if kind == "pickup" and hx > 0.6:
                continue
            obs.append(box("handle", (hx, sy * (hw + 0.006), belt - 0.10), (0.15, 0.028, 0.035), "car_chrome", bevel=0.008, segments=1, smooth=False))
    # plates
    obs.append(box("plate_f", (fx - 0.005, 0.0, z_lo + 0.16), (0.02, 0.46, 0.115), "plate_white", bevel=0.005, segments=1, smooth=False))
    obs.append(box("plate_r", (rx + 0.005, 0.0, z_lo + 0.30), (0.02, 0.46, 0.115), "plate_white", bevel=0.005, segments=1, smooth=False))
    if kind == "suv":
        # roof rails
        for sy in (-1.0, 1.0):
            obs.append(box("rail", ((cab_t[0] + cab_t[1]) * 0.5, sy * (ht - 0.06), roof + 0.05), (cab_t[1] - cab_t[0] - 0.15, 0.05, 0.05), "car_chrome", bevel=0.015, segments=1, smooth=False))
    if kind == "pickup":
        # open bed walls + tailgate + bed floor highlight
        bx0, bx1 = 0.40, 2.55
        for sy in (-1.0, 1.0):
            obs.append(box("bed_wall", ((bx0 + bx1) * 0.5, sy * (hw - 0.045), belt + 0.14), (bx1 - bx0, 0.09, 0.30), paint, bevel=0.03, segments=2))
        obs.append(box("tailgate", (bx1 - 0.03, 0.0, belt + 0.14), (0.08, W - 0.14, 0.30), paint, bevel=0.03, segments=2))
        obs.append(box("bed_floor", ((bx0 + bx1) * 0.5, 0.0, belt + 0.012), (bx1 - bx0, W - 0.22, 0.03), "car_trim", bevel=0.008, segments=1, smooth=False))
    if kind in ("sedan", "hatch", "suv"):
        # shark-fin antenna + exhaust tip
        obs.append(box("antenna", (cab_t[0] + 0.18, 0.0, roof + 0.045), (0.16, 0.05, 0.07), "car_trim", bevel=0.02, segments=1, smooth=False))
        obs.append(box("exhaust", (rx - 0.02, -0.48, z_lo + 0.04), (0.12, 0.09, 0.07), "car_chrome", bevel=0.02, segments=1, smooth=False))
    return obs


def build_tuk_tuk():
    """Khmer tuk-tuk: motorbike front + two-wheeled passenger cabin with canopy."""
    obs = []
    paint = "tuk_canopy_red"
    canopy = "tuk_canopy_blue"
    # cabin floor + lower body
    obs.append(box("floor", (0.62, 0.0, 0.52), (1.75, 1.28, 0.12), paint, bevel=0.04, segments=2))
    obs.append(box("side_l", (0.66, -0.62, 0.74), (1.66, 0.07, 0.34), paint, bevel=0.03, segments=2))
    obs.append(box("side_r", (0.66, 0.62, 0.74), (1.66, 0.07, 0.34), paint, bevel=0.03, segments=2))
    obs.append(box("back", (1.47, 0.0, 0.82), (0.08, 1.26, 0.62), paint, bevel=0.03, segments=2))
    obs.append(box("front_panel", (-0.12, 0.0, 0.80), (0.07, 1.24, 0.46), paint, bevel=0.025, segments=2))
    # bench seat
    obs.append(box("seat_base", (0.80, 0.0, 0.87), (0.78, 1.12, 0.14), "seat_dark", bevel=0.04, segments=2))
    obs.append(box("seat_back", (1.36, 0.0, 1.14), (0.12, 1.14, 0.58), "seat_dark", bevel=0.04, segments=2))
    # canopy roof (fabric with scalloped edge) + 4 posts
    obs.append(box("canopy", (0.60, 0.0, 1.83), (2.10, 1.46, 0.09), canopy, bevel=0.045, segments=3))
    obs.append(box("canopy_trim", (0.60, 0.0, 1.77), (2.14, 1.50, 0.045), paint, bevel=0.02, segments=2))
    for sx in (-0.36, 1.50):
        for sy in (-0.63, 0.63):
            obs.append(box("post", (sx, sy, 1.34), (0.055, 0.055, 0.95), "car_chrome", bevel=0.012, segments=1, smooth=False))
    # small rain curtain sides (glass panels, open front)
    for sy in (-0.615, 0.615):
        obs.append(box("side_glass", (0.56, sy, 1.36), (1.35, 0.02, 0.62), "car_glass", bevel=0.006, segments=1, smooth=False))
    # rear wheels
    for sy in (-1.0, 1.0):
        obs += wheel("wheel_r", (0.95, sy * 0.66, 0.285), 0.285, 0.16)
    # motorbike front: frame, fork, fender, wheel, handlebar, headlight, tank
    obs.append(box("frame", (-0.55, 0.0, 0.66), (0.95, 0.16, 0.12), "car_trim", bevel=0.03, segments=2))
    obs.append(box("cowl", (-0.82, 0.0, 0.84), (0.50, 0.36, 0.40), paint, bevel=0.07, segments=3, subdiv=1))
    obs.append(box("leg_shield", (-0.62, 0.0, 1.02), (0.10, 0.44, 0.44), paint, bevel=0.04, segments=2))
    obs.append(box("driver_seat", (-0.15, 0.0, 0.94), (0.52, 0.28, 0.10), "seat_dark", bevel=0.035, segments=2))
    # fork + front wheel
    obs.append(box("fork", (-0.92, 0.0, 0.62), (0.07, 0.10, 0.74), "car_chrome", bevel=0.02, segments=1, smooth=False))
    obs += wheel("wheel_f", (-1.02, 0.0, 0.285), 0.285, 0.12)
    obs.append(box("fender_f", (-1.02, 0.0, 0.60), (0.34, 0.16, 0.06), paint, bevel=0.025, segments=2))
    # handlebar + grips + mirrors
    for sy in (-1.0, 1.0):
        obs.append(box("bar", (-0.70, sy * 0.30, 1.14), (0.05, 0.52, 0.05), "car_chrome", bevel=0.02, segments=1, smooth=False))
        obs.append(box("grip", (-0.70, sy * 0.52, 1.14), (0.06, 0.13, 0.06), "car_tire", bevel=0.015, segments=1, smooth=False))
        obs.append(box("mirror_stem", (-0.70, sy * 0.44, 1.24), (0.025, 0.025, 0.22), "car_chrome", bevel=0.005, segments=1, smooth=False))
        obs.append(box("mirror", (-0.68, sy * 0.50, 1.37), (0.04, 0.12, 0.08), "car_trim", bevel=0.015, segments=2))
    # headlight + small windshield
    obs.append(box("headlight", (-1.085, 0.0, 0.97), (0.06, 0.20, 0.17), "car_light_front", bevel=0.03, segments=2))
    obs.append(box("windshield", (-0.55, 0.0, 1.36), (0.03, 0.80, 0.52), "car_glass", bevel=0.01, segments=1, smooth=False))
    # tail lights + plate
    for sy in (-1.0, 1.0):
        obs.append(box("tail", (1.515, sy * 0.42, 0.86), (0.04, 0.22, 0.11), "car_light_rear", bevel=0.015, segments=2))
    obs.append(box("plate", (1.53, 0.0, 0.66), (0.02, 0.32, 0.14), "plate_white", bevel=0.005, segments=1, smooth=False))
    return obs


def build_motorbike(paint="car_paint_red"):
    """Underbone motorbike (Honda Dream / Wave style) common on Khmer roads."""
    obs = []
    for wx in (-0.64, 0.62):
        obs += wheel("wheel", (wx, 0.0, 0.265), 0.265, 0.085, segs=20)
    # fenders
    obs.append(box("fender_f", (-0.64, 0.0, 0.56), (0.36, 0.11, 0.055), paint, bevel=0.022, segments=2))
    obs.append(box("fender_r", (0.62, 0.0, 0.56), (0.36, 0.12, 0.055), paint, bevel=0.022, segments=2))
    # frame: step-through body
    obs.append(extrude_profile("frame", [(-0.50, 0.48), (-0.44, 0.80), (-0.10, 0.84), (0.18, 0.74), (0.30, 0.84),
                                         (0.86, 0.86), (0.92, 0.74), (0.88, 0.52), (0.10, 0.42), (-0.30, 0.44)], 0.135,
                               paint, bevel=0.04, segments=3, subdiv=1))
    obs.append(box("seat", (0.42, 0.0, 0.92), (0.78, 0.24, 0.10), "seat_dark", bevel=0.035, segments=2))
    obs.append(box("engine", (0.06, 0.0, 0.42), (0.46, 0.24, 0.22), "car_trim", bevel=0.04, segments=2))
    # fork + handlebar + headlight
    obs.append(box("fork", (-0.54, 0.0, 0.66), (0.055, 0.07, 0.68), "car_chrome", bevel=0.015, segments=1, smooth=False))
    obs.append(box("cowl", (-0.52, 0.0, 0.96), (0.16, 0.30, 0.34), paint, bevel=0.055, segments=3, subdiv=1))
    obs.append(box("headlight", (-0.60, 0.0, 0.98), (0.04, 0.17, 0.14), "car_light_front", bevel=0.025, segments=2))
    for sy in (-1.0, 1.0):
        obs.append(box("bar", (-0.50, sy * 0.24, 1.14), (0.04, 0.42, 0.04), "car_chrome", bevel=0.015, segments=1, smooth=False))
        obs.append(box("grip", (-0.50, sy * 0.42, 1.14), (0.05, 0.11, 0.05), "car_tire", bevel=0.015, segments=1, smooth=False))
        obs.append(box("mirror_stem", (-0.50, sy * 0.34, 1.24), (0.02, 0.02, 0.20), "car_chrome", bevel=0.004, segments=1, smooth=False))
        obs.append(box("mirror", (-0.49, sy * 0.40, 1.36), (0.03, 0.10, 0.07), "car_trim", bevel=0.012, segments=2))
    # exhaust + tail light + plate
    obs.append(box("exhaust", (0.36, 0.14, 0.34), (0.72, 0.07, 0.07), "car_chrome", bevel=0.02, segments=2))
    obs.append(box("taillight", (0.94, 0.0, 0.80), (0.04, 0.16, 0.08), "car_light_rear", bevel=0.015, segments=2))
    obs.append(box("plate", (0.98, 0.0, 0.66), (0.02, 0.20, 0.11), "plate_white", bevel=0.005, segments=1, smooth=False))
    # kickstand-ish rear rack
    obs.append(box("rack", (0.86, 0.0, 0.93), (0.34, 0.18, 0.035), "car_chrome", bevel=0.01, segments=1, smooth=False))
    return obs


# ---------------------------------------------------------------- build, export, preview
MODELS = [
    ("car_sedan_white", lambda: build_car("car_paint_white", "sedan")),
    ("car_sedan_red", lambda: build_car("car_paint_red", "sedan")),
    ("car_sedan_silver", lambda: build_car("car_paint_silver", "sedan")),
    ("car_hatch_yellow", lambda: build_car("car_paint_yellow", "hatch")),
    ("car_suv_white", lambda: build_car("car_paint_white", "suv")),
    ("car_suv_silver", lambda: build_car("car_paint_silver", "suv")),
    ("car_suv_black", lambda: build_car("car_paint_black", "suv")),
    ("car_pickup_blue", lambda: build_car("car_paint_blue", "pickup")),
    ("car_pickup_silver", lambda: build_car("car_paint_silver", "pickup")),
    ("tuk_tuk", build_tuk_tuk),
    ("motorbike", build_motorbike),
]

def join_parts(name, obs):
    """Apply bevel modifiers and join all parts into one mesh with material slots."""
    for o in obs:
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        for md in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=md.name)
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.name = name
    return ob


os.makedirs(OUT, exist_ok=True)
built = []
for name, fn in MODELS:
    ob = join_parts(name, fn())
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_animations=False, export_cameras=False, export_lights=False)
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    built.append((name, ob))
    print(f"[blender] {name}: {len(ob.data.materials)} materials, {tris} tris -> {os.path.getsize(path)} bytes")

# ---------------------------------------------------------------- preview render (Cycles CPU)
if PREVIEW:
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 4.5
    sun.angle = math.radians(4)
    so = bpy.data.objects.new("sun", sun)
    so.rotation_euler = (math.radians(52), 0.0, math.radians(38))
    scene.collection.objects.link(so)
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.45, 0.62, 0.95, 1.0)
    bg.inputs[1].default_value = 0.9
    scene.world = world
    ground = box("ground", (0, 0, -0.06), (80, 80, 0.1), "car_trim", smooth=False)
    gm = ground.data.materials[0]
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.33, 0.3, 1.0)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    # arrange: cars in 2 rows, small ones in front
    cars_a = ["car_sedan_white", "car_sedan_red", "car_suv_silver", "car_pickup_blue"]
    cars_b = ["car_sedan_silver", "car_hatch_yellow", "car_suv_white", "car_suv_black", "car_pickup_silver"]
    lookup = dict(built)
    for i, n in enumerate(cars_a):
        lookup[n].location = (-6.6 + i * 4.4, 3.4, 0.0)
    for i, n in enumerate(cars_b):
        lookup[n].location = (-8.9 + i * 4.4, -2.8, 0.0)
    lookup["tuk_tuk"].location = (5.2, -8.4, 0.0)
    lookup["motorbike"].location = (-5.6, -8.2, 0.0)
    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 42
    cam = bpy.data.objects.new("cam", cam_data)
    cam.location = (2.0, -22.0, 9.5)
    scene.collection.objects.link(cam)
    scene.camera = cam
    target = Vector((0.0, -1.2, 0.8))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.filepath = PREVIEW
    scene.view_settings.view_transform = "Filmic"
    bpy.ops.render.render(write_still=True)
    print("[blender] preview ->", PREVIEW)
print("[blender] done")
