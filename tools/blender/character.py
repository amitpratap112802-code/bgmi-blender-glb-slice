"""Scripted stylized-tactical character: hero + bot variant.

Authoring method (honest label): Blender Python scripting only. Forms are
bevelled/tapered/ellipsoid primitives with smooth-by-angle shading, rigid
skinning (each part weighted 1.0 to one bone, joint ellipsoids cover the
seams) and keyframed pose-bone animation. This is NOT hand-modelled
production topology and NOT smooth deformation skinning. Original design.

Gate A+B pass: re-proportioned silhouette (smaller head, traps/deltoids,
tapered elliptical limbs, narrower waist), layered gear (segmented plate
carrier, MOLLE, pouches, radio, hydration tube, backpack), face/helmet
detail, fabric weave normal + roughness-variation textures, material
separation (fabric / polymer / rubber / metal / lens), improved
idle/walk/aim/reload poses and a short `fire` recoil clip.

COMPATIBILITY CONTRACT (do not break): the 19-joint skeleton below --
names, hierarchy and rest-pose head/tail positions -- is byte-identical
to the previous version, so bots, weapon attachment to hand.R and all
existing animation names keep working. `fire` is an additive clip.
"""

import math

import bmesh
import bpy
from mathutils import Euler

from common import (box, camo_texture, fabric_roughness_texture,
                    fabric_weave_normal_texture, join_parts, material,
                    sphere, tapered, torus)

D = math.radians

BONES = [
    # name, head, tail, parent
    ("hips", (0, 0, 0.98), (0, 0, 1.12), None),
    ("spine", (0, 0, 1.12), (0, 0, 1.32), "hips"),
    ("chest", (0, 0, 1.32), (0, 0, 1.52), "spine"),
    ("neck", (0, 0, 1.52), (0, 0, 1.62), "chest"),
    ("head", (0, 0, 1.62), (0, 0, 1.84), "neck"),
]
for side, s in (("R", 1), ("L", -1)):
    BONES += [
        (f"shoulder.{side}", (0.06 * s, 0, 1.50), (0.215 * s, 0, 1.50), "chest"),
        (f"upperArm.{side}", (0.215 * s, 0, 1.50), (0.255 * s, 0, 1.21), f"shoulder.{side}"),
        (f"forearm.{side}", (0.255 * s, 0, 1.21), (0.27 * s, 0.01, 0.94), f"upperArm.{side}"),
        (f"hand.{side}", (0.27 * s, 0.01, 0.94), (0.275 * s, 0.01, 0.78), f"forearm.{side}"),
        (f"thigh.{side}", (0.105 * s, 0, 0.98), (0.105 * s, 0, 0.52), "hips"),
        (f"shin.{side}", (0.105 * s, 0, 0.52), (0.105 * s, -0.01, 0.10), f"thigh.{side}"),
        (f"foot.{side}", (0.105 * s, -0.01, 0.10), (0.105 * s, 0.16, 0.04), f"shin.{side}"),
    ]


def _shell(name, loc, scale, mat, bone, keep):
    """Sphere with faces removed by a keep(x,y,z) predicate, then solidified."""
    obj = sphere(name, loc, scale, mat, bone, segments=22)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    doomed = [f for f in bm.faces
              if not keep(*(obj.matrix_world @ f.calc_center_median()))]
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    mod = obj.modifiers.new("solidify", "SOLIDIFY")
    mod.thickness = 0.011
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj


# ---------------------------------------------------------- part wrappers
# Cheaper tessellation than the common defaults (bevel seg 2, sphere seg
# 16, tube 12) so the extra layered detail stays inside the tri budget.

def _b(name, loc, dims, mat, bone, rot=(0, 0, 0), bevel=0.012):
    # 1-segment chamfer on small parts, 2-segment round on large forms:
    # keeps the layered detail inside the triangle/size budget
    return box(name, loc, dims, mat, bone, rot=rot, bevel=bevel,
               bevel_segments=2 if bevel >= 0.028 else 1)


def _e(name, loc, scale, mat, bone, rot=(0, 0, 0), seg=12):
    return sphere(name, loc, scale, mat, bone, rot=rot, segments=seg)


def _t(name, p1, p2, r1, r2, mat, bone, verts=10, sx=1.0, sy=1.0):
    """Tapered tube; sx/sy squash the cross-section into an ellipse
    (limbs are not circular). Only used on near-vertical segments."""
    obj = tapered(name, p1, p2, r1, r2, mat, bone, vertices=verts)
    if sx != 1.0 or sy != 1.0:
        obj.scale = (sx, sy, 1.0)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.transform_apply(location=False, rotation=False,
                                       scale=True)
        obj.select_set(False)
    return obj


def build_character(name, palette, headgear="helmet"):
    weave = fabric_weave_normal_texture("fabric_normal")
    rough = fabric_roughness_texture("fabric_rough")
    if palette == "hero":
        jacket_tex = camo_texture(
            "camo_olive", (0.155, 0.175, 0.10),
            [(0.09, 0.11, 0.055), (0.23, 0.24, 0.14), (0.12, 0.145, 0.115),
             (0.28, 0.25, 0.16), (0.07, 0.08, 0.05)], seed=7)
        pants_tex = camo_texture(
            "camo_olive_dark", (0.125, 0.145, 0.09),
            [(0.075, 0.095, 0.05), (0.19, 0.20, 0.12), (0.105, 0.125, 0.10),
             (0.22, 0.20, 0.13)], seed=9)
        cols = dict(skin=(0.46, 0.31, 0.21), skin_shadow=(0.30, 0.20, 0.14),
                    vest=(0.095, 0.105, 0.085), gear=(0.155, 0.165, 0.125),
                    polymer=(0.13, 0.14, 0.12), boots=(0.10, 0.085, 0.07),
                    helmet=(0.135, 0.155, 0.115), gaiter=(0.075, 0.085, 0.075),
                    gloves=(0.11, 0.11, 0.10), patch=(0.42, 0.36, 0.22))
    else:  # bot: desert palette, shared skeleton
        jacket_tex = camo_texture(
            "camo_desert", (0.42, 0.34, 0.20),
            [(0.33, 0.26, 0.15), (0.52, 0.43, 0.27), (0.38, 0.30, 0.20),
             (0.27, 0.21, 0.13), (0.58, 0.50, 0.34)], seed=21)
        pants_tex = camo_texture(
            "camo_desert_dark", (0.36, 0.29, 0.18),
            [(0.28, 0.22, 0.13), (0.45, 0.37, 0.23), (0.31, 0.25, 0.16)],
            seed=23)
        cols = dict(skin=(0.39, 0.25, 0.16), skin_shadow=(0.26, 0.165, 0.105),
                    vest=(0.30, 0.24, 0.15), gear=(0.36, 0.29, 0.18),
                    polymer=(0.33, 0.27, 0.17), boots=(0.17, 0.13, 0.085),
                    helmet=(0.40, 0.32, 0.19), gaiter=(0.45, 0.36, 0.22),
                    gloves=(0.21, 0.17, 0.12), patch=(0.30, 0.24, 0.15))

    # Material separation: matte fabric (weave normal + roughness map),
    # smoother polymer pads/helmet, near-matte rubber, metal hardware,
    # glossy lens. Names keep jacket/vest/gear/pants/gaiter/helmet
    # substrings so the game's outfit tinting keeps matching.
    m = {
        "skin": material(f"{name}_skin", cols["skin"], 0.58),
        "skin_shadow": material(f"{name}_skin_shadow", cols["skin_shadow"], 0.72),
        "jacket": material(f"{name}_jacket", (1, 1, 1), 1.0, tex=jacket_tex,
                           normal=weave, normal_strength=0.32, rough_tex=rough),
        "pants": material(f"{name}_pants", (1, 1, 1), 1.0, tex=pants_tex,
                          normal=weave, normal_strength=0.32, rough_tex=rough),
        "vest": material(f"{name}_vest", cols["vest"], 1.0, normal=weave,
                         normal_strength=0.38, rough_tex=rough),
        "gear": material(f"{name}_gear", cols["gear"], 1.0, normal=weave,
                         normal_strength=0.38, rough_tex=rough),
        "polymer": material(f"{name}_gear_polymer", cols["polymer"], 0.63,
                            normal=weave, normal_strength=0.10),
        "rubber": material(f"{name}_boots_rubber", (0.045, 0.045, 0.05), 0.96),
        "boots": material(f"{name}_boots", cols["boots"], 0.62, normal=weave,
                          normal_strength=0.14),
        "helmet": material(f"{name}_helmet", cols["helmet"], 0.58,
                           normal=weave, normal_strength=0.16),
        "gaiter": material(f"{name}_gaiter", cols["gaiter"], 1.0,
                           normal=weave, normal_strength=0.42, rough_tex=rough),
        "gloves": material(f"{name}_gloves", cols["gloves"], 0.78,
                           normal=weave, normal_strength=0.22),
        "dark": material(f"{name}_dark", (0.028, 0.028, 0.032), 0.50,
                         metallic=0.35),
        "metal": material(f"{name}_metal", (0.34, 0.36, 0.38), 0.34,
                          metallic=0.9),
        "lens": material(f"{name}_lens", (0.045, 0.11, 0.16), 0.07,
                         metallic=0.35),
        "patch": material(f"{name}_gear_patch", cols["patch"], 0.85,
                          normal=weave, normal_strength=0.3),
    }

    parts = []
    add = parts.append

    # torso: tapered jacket (narrow waist, wider chest), traps, collar --
    add(_b("abdomen", (0, 0.002, 1.165), (0.345, 0.215, 0.27), m["jacket"],
           "spine", bevel=0.055))
    add(_e("waist_front", (0, 0.075, 1.13), (0.145, 0.075, 0.13), m["jacket"],
           "spine"))
    add(_b("chest", (0, 0, 1.415), (0.415, 0.245, 0.32), m["jacket"],
           "chest", bevel=0.07))
    add(_e("pec_l", (-0.10, 0.085, 1.46), (0.105, 0.06, 0.085), m["jacket"],
           "chest"))
    add(_e("pec_r", (0.10, 0.085, 1.46), (0.105, 0.06, 0.085), m["jacket"],
           "chest"))
    add(_e("upper_back", (0, -0.085, 1.47), (0.17, 0.06, 0.09), m["jacket"],
           "chest"))
    for s in (1, -1):  # trapezius slope neck -> shoulder (kills toy look)
        add(_b(f"trap_{s}", (0.125 * s, -0.012, 1.535), (0.21, 0.17, 0.075),
               m["jacket"], "chest", rot=(0, D(24 * s), 0), bevel=0.03))
        add(_b(f"lat_{s}", (0.175 * s, -0.03, 1.33), (0.075, 0.16, 0.26),
               m["jacket"], "chest", rot=(0, D(-7 * s), 0), bevel=0.03))
        add(_b(f"chest_pocket_{s}", (0.115 * s, 0.128, 1.475),
               (0.11, 0.018, 0.085), m["gear"], "chest",
               rot=(D(-6), 0, D(4 * s)), bevel=0.006))
    add(_t("collar", (0, 0.004, 1.545), (0, 0.008, 1.60), 0.093, 0.082,
           m["jacket"], "chest", verts=14, sy=0.92))
    add(_b("zipper", (0, 0.126, 1.40), (0.016, 0.012, 0.30), m["dark"],
           "chest", bevel=0.004))
    add(_b("jacket_hem", (0, 0, 1.045), (0.36, 0.23, 0.055), m["jacket"],
           "spine", bevel=0.02))

    # plate carrier: segmented front plate, cummerbund, straps, MOLLE ---
    for i, (z, tilt) in enumerate(((1.505, -10), (1.415, -3), (1.325, 4))):
        add(_b(f"plate_front_{i}", (0, 0.138 - abs(i - 1) * 0.006, z),
               (0.335, 0.045, 0.105), m["vest"], "chest",
               rot=(D(tilt), 0, 0), bevel=0.018))
    add(_b("plate_back", (0, -0.138, 1.415), (0.335, 0.045, 0.34), m["vest"],
           "chest", bevel=0.02))
    add(_b("admin_pouch", (0, 0.168, 1.50), (0.17, 0.035, 0.085), m["gear"],
           "chest", rot=(D(-10), 0, 0), bevel=0.012))
    add(_b("name_patch", (0, 0.19, 1.512), (0.115, 0.008, 0.032), m["patch"],
           "chest", rot=(D(-10), 0, 0), bevel=0.003))
    for i in range(3):  # MOLLE webbing rows under the plate
        add(_b(f"molle_{i}", (0, 0.158, 1.245 - i * 0.052),
               (0.30, 0.014, 0.026), m["gear"], "chest", bevel=0.005))
        for j in range(5):  # vertical bartack divisions
            add(_b(f"molle_div_{i}_{j}", (-0.12 + j * 0.06, 0.162,
                   1.245 - i * 0.052), (0.012, 0.016, 0.03), m["vest"],
                   "chest", bevel=0.003))
    for i, x in enumerate((-0.112, 0.0, 0.112)):  # mag pouches + bungees
        add(_b(f"mag_pouch_{i}", (x, 0.185, 1.175), (0.092, 0.058, 0.15),
               m["gear"], "chest", bevel=0.016))
        add(_b(f"mag_pouch_flap_{i}", (x, 0.192, 1.262),
               (0.096, 0.052, 0.038), m["vest"], "chest", bevel=0.01))
        add(_t(f"bungee_{i}", (x - 0.032, 0.218, 1.245),
               (x + 0.032, 0.218, 1.155), 0.005, 0.005, m["dark"], "chest",
               verts=6))
    add(_b("tourniquet", (-0.145, 0.17, 1.345), (0.035, 0.03, 0.13),
           m["patch"], "chest", rot=(0, 0, D(8)), bevel=0.01))
    for s in (1, -1):
        add(_b(f"cummerbund_{s}", (0.192 * s, 0, 1.30), (0.04, 0.23, 0.17),
               m["vest"], "chest", bevel=0.015))
        add(_b(f"side_pouch_{s}", (0.215 * s, 0.055, 1.27),
               (0.045, 0.11, 0.15), m["gear"], "chest", bevel=0.014))
        # padded shoulder strap over the trap, front to back
        add(_b(f"strap_front_{s}", (0.128 * s, 0.115, 1.50),
               (0.075, 0.03, 0.17), m["vest"], "chest", rot=(D(-18), 0, 0),
               bevel=0.012))
        add(_b(f"strap_top_{s}", (0.128 * s, 0.0, 1.575),
               (0.078, 0.20, 0.032), m["gear"], "chest", bevel=0.012))
        add(_b(f"strap_back_{s}", (0.128 * s, -0.115, 1.50),
               (0.075, 0.03, 0.17), m["vest"], "chest", rot=(D(18), 0, 0),
               bevel=0.012))
        add(_b(f"strap_buckle_{s}", (0.128 * s, 0.145, 1.445),
               (0.055, 0.018, 0.045), m["polymer"], "chest", bevel=0.006))
    # radio on left cummerbund + antenna + handset on strap
    add(_b("radio", (-0.225, 0.02, 1.34), (0.05, 0.09, 0.16), m["dark"],
           "chest", bevel=0.012))
    add(_t("antenna", (-0.225, -0.015, 1.42), (-0.235, -0.03, 1.74),
           0.006, 0.0035, m["dark"], "chest", verts=6))
    add(_b("handset", (-0.128, 0.155, 1.475), (0.045, 0.03, 0.085),
           m["dark"], "chest", rot=(D(-14), 0, D(6)), bevel=0.01))
    # hydration tube over right shoulder to a chest clip
    add(_t("hydro_1", (0.10, -0.20, 1.55), (0.135, -0.02, 1.60),
           0.011, 0.011, m["dark"], "chest", verts=8))
    add(_t("hydro_2", (0.135, -0.02, 1.60), (0.14, 0.13, 1.50),
           0.011, 0.011, m["dark"], "chest", verts=8))
    add(_b("hydro_clip", (0.14, 0.145, 1.475), (0.03, 0.025, 0.05),
           m["polymer"], "chest", bevel=0.006))

    # backpack: shaped main body, lid, pockets, straps, bedroll --------
    add(_b("backpack", (0, -0.235, 1.355), (0.325, 0.155, 0.45), m["gear"],
           "chest", bevel=0.065))
    add(_b("pack_lid", (0, -0.245, 1.575), (0.29, 0.16, 0.09), m["vest"],
           "chest", bevel=0.03))
    add(_b("pack_front_pocket", (0, -0.325, 1.27), (0.23, 0.045, 0.26),
           m["gear"], "chest", bevel=0.02))
    for i in range(3):
        add(_b(f"pack_molle_{i}", (0, -0.352, 1.19 + i * 0.085),
               (0.19, 0.012, 0.028), m["vest"], "chest", bevel=0.005))
    for s in (1, -1):
        add(_b(f"pack_side_{s}", (0.195 * s, -0.235, 1.29),
               (0.065, 0.12, 0.25), m["gear"], "chest", bevel=0.02))
        add(_b(f"pack_strap_{s}", (0.09 * s, -0.32, 1.40),
               (0.035, 0.02, 0.40), m["dark"], "chest", bevel=0.006))
    add(_t("bedroll", (-0.16, -0.25, 1.645), (0.16, -0.25, 1.645),
           0.052, 0.052, m["gaiter"], "chest", verts=12))
    for s in (1, -1):
        add(torus(f"bedroll_strap_{s}", (0.10 * s, -0.25, 1.645), 0.054,
                  0.008, m["dark"], "chest", rot=(0, D(90), 0),
                  major_segments=16, minor_segments=6))

    # pelvis / belt -------------------------------------------------------
    add(_b("pelvis", (0, 0, 1.005), (0.35, 0.23, 0.25), m["pants"], "hips",
           bevel=0.065))
    add(_e("seat", (0, -0.07, 0.99), (0.155, 0.07, 0.11), m["pants"], "hips"))
    add(_b("belt", (0, 0, 1.115), (0.375, 0.25, 0.055), m["gear"], "hips",
           bevel=0.018))
    add(_b("buckle", (0, 0.132, 1.115), (0.085, 0.018, 0.042), m["metal"],
           "hips", bevel=0.006))
    for s in (1, -1):
        add(_b(f"belt_loop_{s}", (0.14 * s, 0.122, 1.115),
               (0.028, 0.014, 0.06), m["vest"], "hips", bevel=0.004))
        add(_b(f"hip_pouch_{s}", (0.205 * s, -0.02, 1.005),
               (0.075, 0.155, 0.185), m["gear"], "hips", bevel=0.02))
        add(_b(f"hip_pouch_flap_{s}", (0.205 * s, -0.02, 1.105),
               (0.08, 0.16, 0.035), m["vest"], "hips", bevel=0.01))
    add(_b("dump_pouch", (0.0, -0.165, 1.0), (0.17, 0.07, 0.19), m["gear"],
           "hips", bevel=0.025))

    # legs: elliptical tapered thigh/calf, quad + calf bulges, pads -----
    for side, s in (("R", 1), ("L", -1)):
        x = 0.105 * s
        add(_e(f"hip_joint_{side}", (x, 0, 0.97), (0.088, 0.092, 0.10),
               m["pants"], f"thigh.{side}"))
        add(_t(f"thigh_{side}", (x, 0, 0.99), (x, 0, 0.545), 0.091, 0.064,
               m["pants"], f"thigh.{side}", verts=12, sx=0.94, sy=1.10))
        add(_e(f"quad_{side}", (x, 0.045, 0.80), (0.072, 0.06, 0.17),
               m["pants"], f"thigh.{side}"))
        add(_e(f"hamstring_{side}", (x, -0.05, 0.78), (0.068, 0.05, 0.16),
               m["pants"], f"thigh.{side}"))
        add(_b(f"cargo_pocket_{side}", (x + 0.082 * s, 0.005, 0.795),
               (0.042, 0.135, 0.165), m["gear"], f"thigh.{side}", bevel=0.014))
        add(_b(f"cargo_flap_{side}", (x + 0.086 * s, 0.005, 0.885),
               (0.046, 0.14, 0.04), m["vest"], f"thigh.{side}", bevel=0.01))
        add(_b(f"thigh_strap_{side}", (x, 0, 0.665), (0.148, 0.168, 0.026),
               m["gear"], f"thigh.{side}", bevel=0.01))
        add(_e(f"knee_{side}", (x, 0, 0.52), (0.064, 0.066, 0.066),
               m["pants"], f"shin.{side}"))
        add(_e(f"knee_pad_{side}", (x, 0.052, 0.52), (0.056, 0.034, 0.068),
               m["polymer"], f"shin.{side}"))
        add(_b(f"knee_pad_ridge_{side}", (x, 0.088, 0.52),
               (0.07, 0.014, 0.03), m["dark"], f"shin.{side}", bevel=0.005))
        add(_b(f"knee_strap_{side}", (x, -0.045, 0.545), (0.13, 0.05, 0.03),
               m["dark"], f"shin.{side}", bevel=0.008))
        add(_t(f"calf_{side}", (x, 0, 0.535), (x, -0.01, 0.16), 0.066, 0.044,
               m["pants"], f"shin.{side}", verts=12, sx=0.92, sy=1.08))
        add(_e(f"calf_bulge_{side}", (x, -0.042, 0.42), (0.058, 0.048, 0.11),
               m["pants"], f"shin.{side}"))
        add(_b(f"shin_guard_{side}", (x, 0.046, 0.36), (0.095, 0.032, 0.22),
               m["polymer"], f"shin.{side}", rot=(D(3), 0, 0), bevel=0.016))
        add(_b(f"shin_ridge_{side}", (x, 0.065, 0.36), (0.022, 0.012, 0.19),
               m["dark"], f"shin.{side}", rot=(D(3), 0, 0), bevel=0.005))
        # boot: shaft, toe box, heel, lugged sole, laces
        add(_t(f"boot_shaft_{side}", (x, -0.008, 0.235), (x, -0.005, 0.10),
               0.056, 0.052, m["boots"], f"foot.{side}", verts=12, sy=1.12))
        add(_t(f"boot_cuff_{side}", (x, -0.008, 0.255), (x, -0.008, 0.225),
               0.060, 0.058, m["gear"], f"foot.{side}", verts=12, sy=1.12))
        add(_e(f"ankle_{side}", (x, -0.008, 0.115), (0.052, 0.058, 0.055),
               m["boots"], f"foot.{side}"))
        add(_b(f"boot_{side}", (x, 0.038, 0.062), (0.11, 0.255, 0.105),
               m["boots"], f"foot.{side}", bevel=0.034))
        add(_e(f"toe_cap_{side}", (x, 0.16, 0.055), (0.055, 0.062, 0.048),
               m["rubber"], f"foot.{side}"))
        add(_b(f"heel_{side}", (x, -0.085, 0.032), (0.105, 0.07, 0.055),
               m["rubber"], f"foot.{side}", bevel=0.012))
        add(_b(f"sole_{side}", (x, 0.04, 0.018), (0.118, 0.29, 0.03),
               m["rubber"], f"foot.{side}", bevel=0.01))
        for i in range(5):
            add(_b(f"tread_{side}_{i}", (x, -0.075 + i * 0.058, 0.006),
                   (0.112, 0.034, 0.013), m["dark"], f"foot.{side}",
                   bevel=0.004))
        for i in range(3):
            add(_b(f"lace_{side}_{i}", (x, 0.052 - i * 0.004, 0.145 + i * 0.038),
                   (0.062, 0.014, 0.012), m["dark"], f"foot.{side}",
                   rot=(D(-16), 0, 0), bevel=0.004))
    # holster on right thigh with retention strap + grip hint
    add(_b("holster", (0.20, 0.015, 0.815), (0.052, 0.095, 0.20), m["polymer"],
           "thigh.R", bevel=0.014))
    add(_b("holster_strap", (0.20, 0.015, 0.90), (0.058, 0.10, 0.028),
           m["dark"], "thigh.R", bevel=0.006))
    add(_b("holster_grip", (0.20, -0.01, 0.945), (0.036, 0.05, 0.07),
           m["dark"], "thigh.R", rot=(D(14), 0, 0), bevel=0.01))

    # arms: deltoid + shoulder plate, elliptical tapered segments ------
    for side, s in (("R", 1), ("L", -1)):
        add(_e(f"deltoid_{side}", (0.222 * s, 0, 1.495), (0.082, 0.088, 0.095),
               m["jacket"], f"upperArm.{side}"))
        add(_e(f"shoulder_plate_{side}", (0.24 * s, 0, 1.53),
               (0.044, 0.074, 0.06), m["polymer"], f"upperArm.{side}"))
        add(_b(f"arm_patch_{side}", (0.28 * s, 0.01, 1.50),
               (0.012, 0.075, 0.055), m["patch"], f"upperArm.{side}",
               bevel=0.004))
        add(_t(f"upper_arm_{side}", (0.218 * s, 0, 1.505),
               (0.255 * s, 0, 1.225), 0.068, 0.053, m["jacket"],
               f"upperArm.{side}", verts=12, sx=0.95, sy=1.05))
        add(_e(f"bicep_{side}", (0.232 * s, 0.028, 1.39), (0.058, 0.052, 0.105),
               m["jacket"], f"upperArm.{side}"))
        add(_e(f"tricep_{side}", (0.24 * s, -0.032, 1.36), (0.055, 0.045, 0.10),
               m["jacket"], f"upperArm.{side}"))
        add(_t(f"sleeve_cuff_{side}", (0.252 * s, 0, 1.285),
               (0.256 * s, 0, 1.235), 0.058, 0.056, m["gear"],
               f"upperArm.{side}", verts=12))
        add(_e(f"elbow_{side}", (0.255 * s, 0, 1.21), (0.053, 0.055, 0.055),
               m["jacket"], f"forearm.{side}"))
        add(_e(f"elbow_pad_{side}", (0.255 * s, -0.045, 1.21),
               (0.052, 0.032, 0.065), m["polymer"], f"forearm.{side}"))
        add(_t(f"forearm_{side}", (0.255 * s, 0, 1.225), (0.27 * s, 0.01, 0.955),
               0.053, 0.040, m["jacket"], f"forearm.{side}", verts=12,
               sx=0.94, sy=1.06))
        add(_e(f"forearm_bulge_{side}", (0.26 * s, 0.012, 1.13),
               (0.05, 0.048, 0.09), m["jacket"], f"forearm.{side}"))
        add(_b(f"forearm_guard_{side}", (0.262 * s, 0.044, 1.09),
               (0.064, 0.02, 0.135), m["gear"], f"forearm.{side}",
               rot=(0, D(-3 * s), 0), bevel=0.01))
        add(_t(f"wrist_cuff_{side}", (0.268 * s, 0.01, 1.0),
               (0.27 * s, 0.01, 0.945), 0.045, 0.043, m["gear"],
               f"forearm.{side}", verts=12))
        # glove: palm, knuckle plate, grooved fingers, thumb
        add(_e(f"glove_{side}", (0.273 * s, 0.012, 0.878), (0.044, 0.05, 0.068),
               m["gloves"], f"hand.{side}"))
        add(_b(f"knuckle_plate_{side}", (0.273 * s, 0.052, 0.845),
               (0.072, 0.022, 0.055), m["polymer"], f"hand.{side}",
               rot=(D(10), 0, 0), bevel=0.008))
        add(_b(f"fingers_{side}", (0.274 * s, 0.02, 0.788),
               (0.072, 0.052, 0.088), m["gloves"], f"hand.{side}",
               rot=(D(7), 0, 0), bevel=0.02))
        for i in range(3):
            add(_b(f"finger_groove_{side}_{i}",
                   (0.274 * s - 0.018 + i * 0.018, 0.047, 0.782),
                   (0.006, 0.008, 0.07), m["dark"], f"hand.{side}",
                   rot=(D(7), 0, 0), bevel=0.002))
        add(_t(f"thumb_{side}", (0.248 * s, 0.035, 0.875),
               (0.262 * s, 0.055, 0.795), 0.017, 0.014, m["gloves"],
               f"hand.{side}", verts=10))
        add(_b(f"glove_strap_{side}", (0.272 * s, 0.012, 0.928),
               (0.082, 0.09, 0.026), m["dark"], f"hand.{side}", bevel=0.008))

    # neck / head: smaller skull, jaw, brow, nose, cheekbones -----------
    add(_t("neck", (0, 0, 1.515), (0, 0.004, 1.65), 0.056, 0.047, m["skin"],
           "neck", verts=12, sy=1.05))
    add(_t("gaiter", (0, 0.004, 1.50), (0, 0.01, 1.60), 0.09, 0.077,
           m["gaiter"], "neck", verts=14, sy=0.95))
    add(_b("gaiter_fold", (0, 0.062, 1.545), (0.11, 0.035, 0.045),
           m["gaiter"], "neck", rot=(D(-12), 0, 0), bevel=0.014))
    add(_e("skull", (0, -0.008, 1.712), (0.090, 0.099, 0.118), m["skin"],
           "head", seg=20))
    add(_e("forehead", (0, 0.052, 1.755), (0.076, 0.052, 0.062), m["skin"],
           "head"))
    add(_b("brow_ridge", (0, 0.088, 1.732), (0.125, 0.03, 0.032), m["skin"],
           "head", rot=(D(-8), 0, 0), bevel=0.012))
    for s in (1, -1):
        add(_e(f"cheekbone_{s}", (0.054 * s, 0.048, 1.69),
               (0.026, 0.022, 0.03), m["skin"], "head"))
        add(_b(f"jaw_side_{s}", (0.05 * s, 0.014, 1.634),
               (0.04, 0.082, 0.075), m["skin"], "head",
               rot=(D(6), 0, D(-10 * s)), bevel=0.018))
        add(_e(f"ear_{s}", (0.090 * s, -0.006, 1.70), (0.016, 0.027, 0.037),
               m["skin"], "head"))
        add(_b(f"eye_socket_{s}", (0.036 * s, 0.088, 1.714),
               (0.038, 0.013, 0.022), m["skin_shadow"], "head", bevel=0.006))
        add(_e(f"eye_{s}", (0.036 * s, 0.093, 1.714), (0.012, 0.008, 0.01),
               m["dark"], "head", seg=12))
        add(_b(f"brow_{s}", (0.039 * s, 0.094, 1.736), (0.044, 0.011, 0.011),
               m["dark"], "head", rot=(0, 0, D(-7 * s)), bevel=0.004))
        add(_b(f"nasolabial_{s}", (0.032 * s, 0.082, 1.652),
               (0.010, 0.012, 0.045), m["skin_shadow"], "head",
               rot=(0, 0, D(12 * s)), bevel=0.004))
    add(_t("nose_bridge", (0, 0.084, 1.718), (0, 0.098, 1.692), 0.012, 0.015,
           m["skin"], "head", verts=10))
    add(_e("nose_tip", (0, 0.098, 1.686), (0.017, 0.016, 0.018), m["skin"],
           "head"))
    add(_b("nostril_base", (0, 0.094, 1.662), (0.038, 0.022, 0.015),
           m["skin_shadow"], "head", bevel=0.006))
    add(_b("mouth", (0, 0.086, 1.634), (0.046, 0.012, 0.011), m["dark"],
           "head", bevel=0.004))
    add(_e("chin", (0, 0.048, 1.606), (0.038, 0.034, 0.03), m["skin"],
           "head"))
    add(_b("jaw_front", (0, 0.032, 1.63), (0.098, 0.078, 0.062),
           m["skin"], "head", bevel=0.028))
    add(_b("stubble", (0, 0.062, 1.614), (0.08, 0.042, 0.048),
           m["skin_shadow"], "head", bevel=0.018))

    if headgear == "helmet":
        add(_shell("helmet", (0, -0.012, 1.762), (0.124, 0.134, 0.116),
                   m["helmet"], "head",
                   lambda x, y, z: z > 1.748 or y < -0.008
                   or (abs(x) > 0.082 and z > 1.678)))
        add(torus("helmet_brim", (0, -0.012, 1.75), 0.12, 0.013, m["helmet"],
                  "head", major_segments=24, minor_segments=6))
        parts[-1].scale = (1.0, 1.10, 0.55)
        bpy.context.view_layer.objects.active = parts[-1]
        bpy.ops.object.transform_apply(location=False, rotation=False,
                                       scale=True)
        add(_b("helmet_front_lip", (0, 0.118, 1.758), (0.15, 0.035, 0.022),
               m["helmet"], "head", rot=(D(-16), 0, 0), bevel=0.008))
        add(_b("helmet_velcro_top", (0, -0.01, 1.872), (0.09, 0.13, 0.012),
               m["gear"], "head", bevel=0.005))
        add(_b("nvg_shroud", (0, 0.112, 1.815), (0.055, 0.028, 0.07),
               m["polymer"], "head", rot=(D(-20), 0, 0), bevel=0.008))
        add(_b("nvg_mount", (0, 0.128, 1.80), (0.032, 0.03, 0.035), m["dark"],
               "head", rot=(D(-20), 0, 0), bevel=0.006))
        for s in (1, -1):
            add(_b(f"helmet_rail_{s}", (0.122 * s, 0.008, 1.752),
                   (0.02, 0.155, 0.034), m["polymer"], "head", bevel=0.006))
            for i in range(3):
                add(_b(f"rail_slot_{s}_{i}", (0.134 * s, -0.04 + i * 0.048,
                       1.752), (0.006, 0.026, 0.016), m["dark"], "head",
                       bevel=0.002))
            add(_e(f"ear_cup_{s}", (0.117 * s, -0.004, 1.698),
                   (0.034, 0.056, 0.064), m["gear"], "head"))
            add(_e(f"ear_cushion_{s}", (0.128 * s, -0.004, 1.698),
                   (0.02, 0.044, 0.052), m["rubber"], "head"))
            add(_t(f"chin_strap_{s}", (0.108 * s, 0.01, 1.665),
                   (0.035 * s, 0.045, 1.595), 0.011, 0.011, m["dark"], "head",
                   verts=8))
            add(_b(f"helmet_patch_{s}", (0.126 * s, -0.055, 1.80),
                   (0.01, 0.07, 0.045), m["patch"], "head", bevel=0.003))
        add(_b("chin_cup", (0, 0.05, 1.592), (0.07, 0.04, 0.028), m["dark"],
               "head", bevel=0.01))
        # goggles pushed up on the helmet front: frame, split lens, strap
        add(_b("goggle_frame", (0, 0.115, 1.822), (0.175, 0.04, 0.062),
               m["dark"], "head", rot=(D(-24), 0, 0), bevel=0.014))
        for s in (1, -1):
            add(_b(f"goggle_lens_{s}", (0.044 * s, 0.132, 1.826),
                   (0.076, 0.018, 0.048), m["lens"], "head",
                   rot=(D(-24), 0, 0), bevel=0.01))
            add(_b(f"goggle_strap_{s}", (0.115 * s, 0.02, 1.828),
                   (0.035, 0.17, 0.032), m["dark"], "head", bevel=0.008))
        add(_b("helmet_rear_pouch", (0, -0.135, 1.72), (0.11, 0.04, 0.09),
               m["gear"], "head", bevel=0.014))
    else:  # bot cap + scarf (desert identity preserved)
        add(_shell("cap", (0, -0.01, 1.752), (0.112, 0.12, 0.105), m["helmet"],
                   "head", lambda x, y, z: z > 1.762 or y < -0.018))
        for i, (dx, yaw) in enumerate(((-0.055, 14), (0.0, 0), (0.055, -14))):
            add(_b(f"cap_brim_{i}", (dx, 0.145 - abs(dx) * 0.35, 1.756),
                   (0.062, 0.125, 0.014), m["helmet"], "head",
                   rot=(D(-10), 0, D(yaw)), bevel=0.006))
        add(_e("cap_button", (0, -0.01, 1.858), (0.019, 0.019, 0.013),
               m["gear"], "head"))
        for s in (1, -1):
            add(_b(f"cap_seam_{s}", (0.052 * s, -0.01, 1.842),
                   (0.008, 0.17, 0.014), m["gear"], "head",
                   rot=(0, D(28 * s), 0), bevel=0.003))
            add(_b(f"cap_patch_{s}", (0.108 * s, 0.01, 1.79),
                   (0.01, 0.06, 0.04), m["patch"], "head", bevel=0.003))
        add(_b("cap_strap", (0, -0.118, 1.745), (0.11, 0.02, 0.035),
               m["dark"], "head", bevel=0.006))
        add(torus("scarf", (0, 0.006, 1.568), 0.092, 0.033, m["gaiter"],
                  "neck", major_segments=16, minor_segments=6))
        add(_e("scarf_knot", (0.055, 0.075, 1.55), (0.038, 0.034, 0.04),
               m["gaiter"], "neck"))
        add(_b("scarf_tail", (0.075, 0.085, 1.44), (0.07, 0.028, 0.19),
               m["gaiter"], "chest", rot=(D(-6), 0, D(-7)), bevel=0.012))
        add(_b("scarf_tail_2", (-0.06, 0.07, 1.47), (0.055, 0.024, 0.13),
               m["gaiter"], "chest", rot=(D(-4), 0, D(9)), bevel=0.01))

    mesh = join_parts(parts, f"{name}_mesh")

    # armature ---------------------------------------------------------------
    arm_data = bpy.data.armatures.new(f"{name}_rig")
    arm = bpy.data.objects.new(f"{name}_rig", arm_data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for bone_name, head, tail, parent in BONES:
        bone = arm_data.edit_bones.new(bone_name)
        bone.head, bone.tail = head, tail
        if parent:
            bone.parent = arm_data.edit_bones[parent]
        bone.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")

    mod = mesh.modifiers.new("armature", "ARMATURE")
    mod.object = arm
    mesh.parent = arm
    return arm, mesh


# ------------------------------------------------------------------ animation
# Pose rotations are degrees (x, y, z) in pose-bone local space.
# Character faces +Y. Arm/leg bones point down: +x swings the limb forward.
# Spine/chest/head bones point up: -x leans/looks forward, y twists
# (negative y blades the torso: left shoulder forward, right back).
# Hips location is in hips-bone local space: x lateral, y vertical,
# z backward -- verified empirically; the old clips bobbed on z, which
# was fore/aft sway, not vertical bob.
#
# Weapon alignment was FK-tuned against the weapon_ar points in
# weapons.py using the game's attach transform (rotation.x=PI/2,
# position (0,0.02,0) on hand.R). The upperArm y rotations are the yaw
# compensation that keeps the barrel on body-forward despite the bladed
# torso (without them the barrel sits ~33 degrees off heading).
# Measured at the AIM hold: barrel yaw -1.3 deg, pitch +1.5 deg, butt
# at the right chest/shoulder side, support palm 0.04 m from the rear
# handguard underside point (0.12 m behind the foregrip centre), sight
# line ~0.12 m below eye height. Rigid skinning + grip-at-wrist attach
# cannot close the last centimetres; parent IK/attach offset can.

LOW_READY = {
    "hips": (2, -3, 1), "spine": (-6, -9, 0), "chest": (-4, -14, 0),
    "neck": (2, 12, 0), "head": (3, 11, 0),
    "upperArm.R": (49, -34, -2), "forearm.R": (41, 0, 0), "hand.R": (8, 0, -6),
    "upperArm.L": (71, 15, 39), "forearm.L": (12, 0, 0), "hand.L": (20, 0, 0),
    "thigh.R": (-4, 0, -2), "shin.R": (-6, 0, 0), "foot.R": (8, 0, 0),
    "thigh.L": (6, 0, 2), "shin.L": (-9, 0, 0), "foot.L": (2, 0, 0),
}
AIM = {
    "hips": (3, -6, 2), "spine": (-5, -14, 0), "chest": (-4, -15, 0),
    "neck": (3, 16, -4), "head": (-5, 15, -6),
    "upperArm.R": (56, -37, -2), "forearm.R": (47, 0, 0), "hand.R": (0, 8, -2),
    "upperArm.L": (66, 12, 20), "forearm.L": (30, 0, 0), "hand.L": (10, 0, 0),
    "thigh.R": (-11, 0, -3), "shin.R": (-8, 0, 0), "foot.R": (16, 0, 0),
    "thigh.L": (14, 0, 3), "shin.L": (-17, 0, 0), "foot.L": (2, 0, 0),
    "_hips_loc": (0, -0.018, 0),
}


def _merge(base, extra):
    out = dict(base)
    out.update(extra)
    return out


def add_actions(arm):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 49

    def keyframe_action(action_name, frames):
        action = bpy.data.actions.new(action_name)
        arm.animation_data_create()
        arm.animation_data.action = action
        for frame, pose in sorted(frames.items()):
            scene.frame_set(frame)
            for pb in arm.pose.bones:
                rot = pose.get(pb.name, (0, 0, 0))
                pb.rotation_mode = "XYZ"
                pb.rotation_euler = Euler((D(rot[0]), D(rot[1]), D(rot[2])))
                pb.keyframe_insert("rotation_euler", frame=frame)
            hips = arm.pose.bones["hips"]
            hips.location = pose.get("_hips_loc", (0, 0, 0))
            hips.keyframe_insert("location", frame=frame)
        return action

    # idle: low-ready hold (stock shouldered, muzzle slightly down),
    # breathing, slight weight shift + head scan
    breathe = _merge(LOW_READY, {
        "chest": (-5, -14, 0), "head": (2, 14, 0),
        "upperArm.R": (51, -34, -2), "upperArm.L": (73, 15, 39),
        "_hips_loc": (0.006, -0.004, 0)})
    settle = _merge(LOW_READY, {
        "chest": (-3, -13, 0), "head": (4, 8, 0),
        "_hips_loc": (-0.005, 0.002, 0)})
    keyframe_action("idle", {1: LOW_READY, 17: breathe, 33: settle,
                             49: LOW_READY})

    def walk_pose(phase):
        # phase 0..1 (two steps). Stance foot kept flat by counter-pitching
        # foot against thigh+shin; swing foot toes clear via knee lift.
        # Arms keep the rifle shouldered across the body, small counter-bob.
        w = 2 * math.pi * phase
        swing = math.sin(w)
        lift_r = max(0.0, math.sin(w + 0.9)) ** 1.4
        lift_l = max(0.0, math.sin(w + math.pi + 0.9)) ** 1.4
        thigh_r, shin_r = 26 * swing, -7 - 38 * lift_r
        thigh_l, shin_l = -26 * swing, -7 - 38 * lift_l
        return _merge(LOW_READY, {
            "_hips_loc": (0.018 * swing, -0.030 + 0.016 * abs(math.cos(w)), 0),
            "hips": (4, -3 + 5 * swing, 3.5 * swing),
            "spine": (-7, -9 - 4 * swing, 0),
            "chest": (-5, -14 - 6 * swing, 0),
            "head": (5, 23 + 4 * swing, 0),
            "neck": (2, 12 + 2 * swing, 0),
            "thigh.R": (thigh_r, 0, -2), "shin.R": (shin_r, 0, 0),
            "foot.R": (-(thigh_r + shin_r) * 0.82 + 10 * lift_r, 0, 0),
            "thigh.L": (thigh_l, 0, 2), "shin.L": (shin_l, 0, 0),
            "foot.L": (-(thigh_l + shin_l) * 0.82 + 10 * lift_l, 0, 0),
            "upperArm.R": (49 + 4 * swing, -34, -2),
            "forearm.R": (41 + 3 * swing, 0, 0),
            "upperArm.L": (71 - 4 * swing, 15, 39),
            "forearm.L": (12 - 3 * swing, 0, 0),
        })

    keyframe_action("walk", {1 + 4 * i: walk_pose(i / 8.0) for i in range(9)})

    # aim: raise from low-ready, settle, micro breathing sway (hold
    # segment frames 12..34 for ADS; parent can trim/scrub as needed)
    aim_raise = _merge(AIM, {"upperArm.R": (52, -36, -2),
                             "upperArm.L": (62, 13, 24),
                             "chest": (-4, -14, 0)})
    aim_settle = _merge(AIM, {"chest": (-5, -15, 0), "head": (-6, 15, -6),
                              "upperArm.R": (57, -37, -2),
                              "upperArm.L": (67, 12, 20)})
    keyframe_action("aim", {1: LOW_READY, 7: aim_raise, 12: AIM,
                            23: aim_settle, 34: AIM})

    # fire: short recoil from the aim pose (frames 1..9 @24fps = 0.33 s).
    # Stock drives into the shoulder: chest/head pitch back, muzzle
    # climbs, both arms absorb, hips dip. Returns exactly to AIM so it
    # can retrigger/loop; play it as an additive/one-shot over aim.
    recoil = _merge(AIM, {
        "hips": (1, -6, 2), "spine": (-2, -14, 0), "chest": (0, -14, 0),
        "neck": (5, 16, -4), "head": (-1, 15, -7),
        "upperArm.R": (51, -37, -2), "forearm.R": (51, 0, 0),
        "hand.R": (6, 8, -2),
        "upperArm.L": (62, 12, 20), "forearm.L": (34, 0, 0),
        "_hips_loc": (0, -0.027, 0.012)})
    recover = _merge(AIM, {"chest": (-3, -15, 0), "head": (-4, 15, -6),
                           "upperArm.R": (54, -37, -2),
                           "hand.R": (3, 8, -2)})
    keyframe_action("fire", {1: AIM, 3: recoil, 6: recover, 9: AIM})

    # reload: weapon canted in right hand, left hand strips the mag,
    # drops to the belt pouch, seats a fresh mag, tugs, returns to
    # low-ready. Left palm measured ~0.18 m from the mag-base point at
    # the seat key (rigid-skinning limit; see report).
    reload_cant = _merge(LOW_READY, {
        "spine": (-7, -3, 0), "chest": (-6, -12, 0), "neck": (2, 8, 0),
        "head": (-15, 7, 0),
        "upperArm.R": (46, -28, 7), "forearm.R": (52, 0, 0),
        "hand.R": (1, 5, -1),
        "upperArm.L": (57, 10, 1), "forearm.L": (7, 0, 0),
        "hand.L": (-1, 0, 0)})
    reload_strip = _merge(reload_cant, {
        "head": (-19, 7, 0),
        "upperArm.L": (44, 16, 10), "forearm.L": (26, 0, 0),
        "hand.L": (10, 0, 0)})
    reload_pouch = _merge(reload_cant, {
        "spine": (-8, 0, 0), "chest": (-7, -6, 0), "head": (-21, 4, 0),
        "upperArm.L": (14, 4, 2), "forearm.L": (18, 0, 0),
        "hand.L": (8, 0, 0)})
    reload_seat = _merge(reload_cant, {"head": (-17, 7, 0)})
    reload_tug = _merge(reload_seat, {
        "upperArm.L": (52, 12, 4), "forearm.L": (14, 0, 0)})
    keyframe_action("reload", {1: LOW_READY, 10: reload_cant,
                               18: reload_strip, 27: reload_pouch,
                               37: reload_seat, 42: reload_tug,
                               49: LOW_READY})

    bpy.ops.object.mode_set(mode="OBJECT")
    if arm.animation_data:
        arm.animation_data.action = bpy.data.actions["idle"]
