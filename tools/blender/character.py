"""Scripted stylized-tactical character: hero + bot variant.

Authoring method (honest label): Blender Python scripting only. Forms are
bevelled/tapered primitives with smooth-by-angle shading, rigid skinning
(each part weighted 1.0 to one bone, joint spheres cover the seams) and
keyframed pose-bone animation. This is NOT hand-modelled production
topology and NOT smooth deformation skinning.
"""

import math

import bmesh
import bpy
from mathutils import Euler

from common import (box, camo_texture, join_parts, material, noise_texture,
                    normal_noise_texture, sphere, tapered, torus)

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
    obj = sphere(name, loc, scale, mat, bone, segments=28)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    doomed = [f for f in bm.faces
              if not keep(*(obj.matrix_world @ f.calc_center_median()))]
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    mod = obj.modifiers.new("solidify", "SOLIDIFY")
    mod.thickness = 0.012
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj


def build_character(name, palette, headgear="helmet"):
    normal = normal_noise_texture("fabric_normal", strength=1.1)
    if palette == "hero":
        jacket_tex = camo_texture(
            "camo_olive", (0.16, 0.18, 0.10),
            [(0.10, 0.12, 0.06), (0.23, 0.24, 0.14), (0.13, 0.15, 0.12),
             (0.28, 0.25, 0.16)], seed=7)
        pants_tex = camo_texture(
            "camo_olive_dark", (0.13, 0.15, 0.09),
            [(0.08, 0.10, 0.05), (0.19, 0.20, 0.12), (0.11, 0.13, 0.10)], seed=9)
        cols = dict(skin=(0.45, 0.30, 0.20), vest=(0.10, 0.11, 0.09),
                    gear=(0.16, 0.17, 0.13), boots=(0.09, 0.08, 0.07),
                    helmet=(0.14, 0.16, 0.12), gaiter=(0.08, 0.09, 0.08),
                    gloves=(0.10, 0.10, 0.09))
    else:  # bot: desert palette, shared skeleton
        jacket_tex = camo_texture(
            "camo_desert", (0.42, 0.34, 0.20),
            [(0.33, 0.26, 0.15), (0.52, 0.43, 0.27), (0.38, 0.30, 0.20),
             (0.27, 0.21, 0.13)], seed=21)
        pants_tex = camo_texture(
            "camo_desert_dark", (0.36, 0.29, 0.18),
            [(0.28, 0.22, 0.13), (0.45, 0.37, 0.23)], seed=23)
        cols = dict(skin=(0.38, 0.24, 0.15), vest=(0.30, 0.24, 0.15),
                    gear=(0.36, 0.29, 0.18), boots=(0.16, 0.12, 0.08),
                    helmet=(0.40, 0.32, 0.19), gaiter=(0.45, 0.36, 0.22),
                    gloves=(0.20, 0.16, 0.11))

    m = {
        "skin": material(f"{name}_skin", cols["skin"], 0.62),
        "jacket": material(f"{name}_jacket", (1, 1, 1), 0.92, tex=jacket_tex,
                           normal=normal, normal_strength=0.25),
        "pants": material(f"{name}_pants", (1, 1, 1), 0.92, tex=pants_tex,
                          normal=normal, normal_strength=0.25),
        "vest": material(f"{name}_vest", cols["vest"], 0.88, normal=normal,
                         normal_strength=0.3),
        "gear": material(f"{name}_gear", cols["gear"], 0.9, normal=normal,
                         normal_strength=0.3),
        "boots": material(f"{name}_boots", cols["boots"], 0.72),
        "helmet": material(f"{name}_helmet", cols["helmet"], 0.66, normal=normal,
                           normal_strength=0.18),
        "gaiter": material(f"{name}_gaiter", cols["gaiter"], 0.95, normal=normal,
                           normal_strength=0.3),
        "gloves": material(f"{name}_gloves", cols["gloves"], 0.85),
        "dark": material(f"{name}_dark", (0.03, 0.03, 0.035), 0.45),
        "metal": material(f"{name}_metal", (0.32, 0.34, 0.36), 0.38, metallic=0.85),
        "lens": material(f"{name}_lens", (0.05, 0.10, 0.14), 0.12, metallic=0.4),
    }

    parts = []
    add = parts.append

    # torso ---------------------------------------------------------------
    add(box("abdomen", (0, 0, 1.17), (0.38, 0.23, 0.26), m["jacket"], "spine", bevel=0.06))
    add(box("chest", (0, 0, 1.405), (0.44, 0.26, 0.33), m["jacket"], "chest", bevel=0.08))
    add(box("vest_front", (0, 0.145, 1.38), (0.36, 0.05, 0.40), m["vest"], "chest", bevel=0.02))
    add(box("vest_back", (0, -0.145, 1.38), (0.36, 0.05, 0.40), m["vest"], "chest", bevel=0.02))
    for i in range(4):  # MOLLE rows
        add(box(f"molle_{i}", (0, 0.176, 1.245 + i * 0.09), (0.30, 0.016, 0.034),
                m["gear"], "chest", bevel=0.006))
    for i, x in enumerate((-0.115, 0.0, 0.115)):  # front pouches
        add(box(f"pouch_{i}", (x, 0.195, 1.185), (0.095, 0.06, 0.14), m["gear"],
                "chest", bevel=0.016))
        add(box(f"pouch_flap_{i}", (x, 0.20, 1.265), (0.10, 0.055, 0.035), m["vest"],
                "chest", bevel=0.01))
    add(box("backpack", (0, -0.245, 1.36), (0.34, 0.16, 0.46), m["gear"], "chest", bevel=0.06))
    add(box("backpack_flap", (0, -0.33, 1.50), (0.30, 0.03, 0.18), m["vest"], "chest", bevel=0.012))
    for s in (1, -1):
        add(box(f"pack_side_{s}", (0.205 * s, -0.24, 1.30), (0.07, 0.12, 0.24),
                m["gear"], "chest", bevel=0.02))
        add(tapered(f"strap_{s}", (0.13 * s, 0.10, 1.54), (0.13 * s, 0.17, 1.32),
                    0.028, 0.028, m["vest"], "chest", vertices=10))
        add(box(f"vest_side_{s}", (0.205 * s, 0, 1.31), (0.045, 0.24, 0.12),
                m["vest"], "chest", bevel=0.015))

    # pelvis / belt ---------------------------------------------------------
    add(box("pelvis", (0, 0, 1.005), (0.37, 0.24, 0.25), m["pants"], "hips", bevel=0.07))
    add(box("belt", (0, 0, 1.12), (0.39, 0.26, 0.06), m["gear"], "hips", bevel=0.02))
    add(box("buckle", (0, 0.138, 1.12), (0.09, 0.02, 0.045), m["metal"], "hips", bevel=0.006))
    for s in (1, -1):
        add(box(f"hip_pouch_{s}", (0.215 * s, -0.01, 1.01), (0.08, 0.16, 0.19),
                m["gear"], "hips", bevel=0.02))

    # legs ------------------------------------------------------------------
    for side, s in (("R", 1), ("L", -1)):
        x = 0.105 * s
        add(sphere(f"hip_joint_{side}", (x, 0, 0.97), (0.09, 0.09, 0.10), m["pants"], f"thigh.{side}"))
        add(tapered(f"thigh_{side}", (x, 0, 0.99), (x, 0, 0.54), 0.088, 0.066,
                    m["pants"], f"thigh.{side}"))
        add(box(f"thigh_pocket_{side}", (x + 0.075 * s, 0.01, 0.80), (0.045, 0.14, 0.17),
                m["gear"], f"thigh.{side}", bevel=0.014))
        add(sphere(f"knee_{side}", (x, 0, 0.52), (0.066, 0.066, 0.066), m["pants"], f"shin.{side}"))
        add(box(f"knee_pad_{side}", (x, 0.062, 0.52), (0.13, 0.05, 0.15), m["gear"],
                f"shin.{side}", bevel=0.02))
        add(tapered(f"calf_{side}", (x, 0, 0.53), (x, -0.01, 0.15), 0.064, 0.046,
                    m["pants"], f"shin.{side}"))
        add(box(f"shin_guard_{side}", (x, 0.052, 0.34), (0.11, 0.04, 0.30), m["gear"],
                f"shin.{side}", bevel=0.016))
        add(sphere(f"ankle_{side}", (x, -0.01, 0.12), (0.052, 0.055, 0.055), m["boots"], f"foot.{side}"))
        add(box(f"boot_{side}", (x, 0.045, 0.062), (0.115, 0.27, 0.115), m["boots"],
                f"foot.{side}", bevel=0.032))
        add(sphere(f"toe_{side}", (x, 0.175, 0.052), (0.057, 0.065, 0.05), m["boots"], f"foot.{side}"))
        add(box(f"sole_{side}", (x, 0.045, 0.016), (0.122, 0.295, 0.032), m["dark"],
                f"foot.{side}", bevel=0.01))
    # holster on right thigh
    add(box("holster", (0.205, 0.02, 0.82), (0.055, 0.10, 0.20), m["vest"], "thigh.R", bevel=0.014))

    # arms ------------------------------------------------------------------
    for side, s in (("R", 1), ("L", -1)):
        add(sphere(f"shoulder_pad_{side}", (0.215 * s, 0, 1.505), (0.092, 0.095, 0.09),
                   m["jacket"], f"upperArm.{side}"))
        add(tapered(f"upper_arm_{side}", (0.215 * s, 0, 1.51), (0.255 * s, 0, 1.22),
                    0.070, 0.056, m["jacket"], f"upperArm.{side}"))
        add(sphere(f"elbow_{side}", (0.255 * s, 0, 1.21), (0.056, 0.056, 0.056),
                   m["jacket"], f"forearm.{side}"))
        add(box(f"elbow_pad_{side}", (0.255 * s, -0.052, 1.21), (0.10, 0.04, 0.12),
                m["gear"], f"forearm.{side}", bevel=0.016))
        add(tapered(f"forearm_{side}", (0.255 * s, 0, 1.22), (0.27 * s, 0.01, 0.95),
                    0.054, 0.043, m["jacket"], f"forearm.{side}"))
        add(tapered(f"cuff_{side}", (0.269 * s, 0.01, 0.99), (0.27 * s, 0.01, 0.93),
                    0.047, 0.045, m["gear"], f"forearm.{side}", vertices=12))
        add(sphere(f"glove_{side}", (0.275 * s, 0.01, 0.865), (0.046, 0.052, 0.082),
                   m["gloves"], f"hand.{side}"))
        add(box(f"fingers_{side}", (0.275 * s, 0.018, 0.775), (0.076, 0.046, 0.095),
                m["gloves"], f"hand.{side}", bevel=0.02))

    # neck / head -------------------------------------------------------------
    add(tapered("neck", (0, 0, 1.53), (0, 0, 1.65), 0.052, 0.048, m["skin"], "neck"))
    add(tapered("gaiter", (0, 0.005, 1.505), (0, 0.01, 1.605), 0.088, 0.076,
                m["gaiter"], "neck", vertices=16))
    add(sphere("skull", (0, -0.005, 1.71), (0.104, 0.114, 0.129), m["skin"], "head", segments=28))
    add(box("jaw", (0, 0.032, 1.618), (0.128, 0.125, 0.105), m["skin"], "head", bevel=0.042))
    add(sphere("chin", (0, 0.062, 1.585), (0.045, 0.04, 0.035), m["skin"], "head"))
    for s in (1, -1):
        add(sphere(f"cheek_{s}", (0.064 * s, 0.072, 1.668), (0.04, 0.036, 0.046), m["skin"], "head"))
        add(sphere(f"ear_{s}", (0.104 * s, -0.005, 1.70), (0.018, 0.03, 0.04), m["skin"], "head"))
        add(sphere(f"eye_{s}", (0.041 * s, 0.104, 1.716), (0.016, 0.011, 0.013), m["dark"], "head"))
        add(box(f"brow_{s}", (0.043 * s, 0.106, 1.742), (0.052, 0.018, 0.014),
                m["dark"], "head", bevel=0.005))
    add(box("nose", (0, 0.114, 1.688), (0.034, 0.042, 0.068), m["skin"], "head",
            rot=(D(10), 0, 0), bevel=0.012))
    add(box("mouth", (0, 0.096, 1.622), (0.05, 0.014, 0.012), m["dark"], "head", bevel=0.004))

    if headgear == "helmet":
        add(_shell("helmet", (0, -0.012, 1.752), (0.136, 0.146, 0.126), m["helmet"], "head",
                   lambda x, y, z: z > 1.735 or y < -0.01 or (abs(x) > 0.088 and z > 1.665)))
        add(torus("helmet_brim", (0, -0.012, 1.738), 0.132, 0.014, m["helmet"], "head",
                  rot=(0, 0, 0)))
        parts[-1].scale = (1.0, 1.08, 0.55)
        bpy.context.view_layer.objects.active = parts[-1]
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        for s in (1, -1):
            add(box(f"helmet_rail_{s}", (0.132 * s, 0.01, 1.745), (0.022, 0.15, 0.035),
                    m["dark"], "head", bevel=0.006))
            add(box(f"ear_cup_{s}", (0.128 * s, -0.005, 1.695), (0.042, 0.11, 0.125),
                    m["gear"], "head", bevel=0.018))
        add(box("goggles", (0, 0.122, 1.795), (0.175, 0.045, 0.062), m["lens"], "head",
                rot=(D(-14), 0, 0), bevel=0.016))
        add(box("goggle_strap", (0, -0.02, 1.805), (0.24, 0.20, 0.028), m["dark"], "head",
                bevel=0.01))
        add(box("helmet_mount", (0, 0.128, 1.83), (0.05, 0.03, 0.045), m["dark"], "head",
                bevel=0.008))
    else:  # bot cap + scarf
        add(_shell("cap", (0, -0.008, 1.745), (0.122, 0.13, 0.11), m["helmet"], "head",
                   lambda x, y, z: z > 1.755 or y < -0.02))
        add(box("cap_brim", (0, 0.155, 1.752), (0.165, 0.135, 0.016), m["helmet"], "head",
                rot=(D(-9), 0, 0), bevel=0.007))
        add(sphere("cap_button", (0, -0.008, 1.855), (0.02, 0.02, 0.014), m["gear"], "head"))
        add(torus("scarf", (0, 0.005, 1.565), 0.095, 0.034, m["gaiter"], "neck"))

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
# Spine/chest/head bones point up: -x leans/looks forward, y twists.

LOW_READY = {
    "spine": (-3, 0, 0), "chest": (-2, 0, 0), "head": (5, 0, 0),
    "upperArm.R": (38, 0, -6), "forearm.R": (44, 0, 0), "hand.R": (10, 0, 0),
    "upperArm.L": (30, 0, 8), "forearm.L": (60, 0, 0), "hand.L": (10, 0, 0),
}
AIM = {
    "hips": (0, 0, 2), "spine": (-4, -12, 0), "chest": (-3, -16, 0),
    "neck": (2, 14, 0), "head": (-4, 14, 0),
    "upperArm.R": (74, 0, -4), "forearm.R": (20, 0, 0), "hand.R": (6, 0, 0),
    "upperArm.L": (66, 0, 20), "forearm.L": (24, 0, 0), "hand.L": (6, 0, 0),
    "thigh.R": (-9, 0, 0), "shin.R": (-7, 0, 0), "foot.R": (14, 0, 0),
    "thigh.L": (11, 0, 0), "shin.L": (-14, 0, 0), "foot.L": (2, 0, 0),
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

    breathe = _merge(LOW_READY, {"chest": (-4, 0, 0),
                                 "upperArm.R": (40, 0, -6), "upperArm.L": (32, 0, 8)})
    keyframe_action("idle", {1: LOW_READY, 25: breathe, 49: LOW_READY})

    def walk_pose(phase):
        # phase 0..1, legs alternate; arms keep the rifle across the body
        swing = math.sin(phase * 2 * math.pi)
        lift_r = max(0.0, math.sin(phase * 2 * math.pi + 0.6))
        lift_l = max(0.0, math.sin(phase * 2 * math.pi + math.pi + 0.6))
        return _merge(LOW_READY, {
            "_hips_loc": (0, 0, -0.025 + 0.02 * abs(math.cos(phase * 2 * math.pi))),
            "hips": (0, 4 * swing, 3 * swing),
            "chest": (-5, -6 * swing, 0),
            "thigh.R": (27 * swing, 0, 0), "shin.R": (-8 - 34 * lift_r, 0, 0),
            "foot.R": (-14 * swing + 8 * lift_r, 0, 0),
            "thigh.L": (-27 * swing, 0, 0), "shin.L": (-8 - 34 * lift_l, 0, 0),
            "foot.L": (14 * swing + 8 * lift_l, 0, 0),
            "upperArm.R": (38 + 3 * swing, 0, -6),
            "upperArm.L": (30 - 3 * swing, 0, 8),
        })

    keyframe_action("walk", {1: walk_pose(0.0), 9: walk_pose(0.25),
                             17: walk_pose(0.5), 25: walk_pose(0.75),
                             33: walk_pose(1.0)})

    keyframe_action("aim", {1: LOW_READY, 10: AIM, 25: _merge(AIM, {"chest": (-4, -16, 0)})})

    reload_down = _merge(LOW_READY, {
        "spine": (-7, 0, 0), "chest": (-6, 6, 0), "head": (-16, 0, 0),
        "upperArm.R": (52, 0, -4), "forearm.R": (34, 0, 0), "hand.R": (0, 0, 18),
        "upperArm.L": (24, 0, 4), "forearm.L": (18, 0, 0),
    })
    reload_mag = _merge(reload_down, {
        "upperArm.L": (14, 0, 2), "forearm.L": (8, 0, 0), "head": (-20, 0, 0),
    })
    reload_in = _merge(reload_down, {
        "upperArm.L": (56, 0, 14), "forearm.L": (66, 0, 0),
    })
    keyframe_action("reload", {1: LOW_READY, 12: reload_down, 24: reload_mag,
                               36: reload_in, 49: LOW_READY})

    bpy.ops.object.mode_set(mode="OBJECT")
    if arm.animation_data:
        arm.animation_data.action = bpy.data.actions["idle"]
