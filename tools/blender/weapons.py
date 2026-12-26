"""Weapon set: AR / SMG / sniper / shotgun.

Same convention as rifle.py: origin at the pistol grip, barrel toward
Blender +Y (glTF -Z), sights up +Z (glTF +Y), so the viewer's attach
rotation (Math.PI/2, 0, 0) on hand.R works unchanged. Original designs,
dark metal + one accent material each, no textures (small files).
"""

import math

from common import box, join_parts, material, origin_to_zero, sphere, tapered, torus

D = math.radians


def _mats(prefix, accent):
    return {
        "metal": material(f"{prefix}_gunmetal", (0.075, 0.08, 0.085), 0.42, metallic=0.82),
        "poly": material(f"{prefix}_polymer", (0.11, 0.115, 0.10), 0.78),
        "dark": material(f"{prefix}_dark", (0.04, 0.04, 0.045), 0.55, metallic=0.5),
        "lens": material(f"{prefix}_lens", (0.06, 0.16, 0.22), 0.08, metallic=0.3),
        "accent": material(f"{prefix}_accent", accent, 0.55, metallic=0.25),
    }


def _grip(parts, m, y=0.0):
    parts.append(box("grip", (0, y - 0.015, -0.075), (0.042, 0.055, 0.13), m["poly"],
                     rot=(D(18), 0, 0), bevel=0.014))
    parts.append(torus("trigger_guard", (0, y + 0.055, -0.035), 0.032, 0.006, m["dark"], rot=(0, D(90), 0)))
    parts.append(box("trigger", (0, y + 0.045, -0.03), (0.01, 0.014, 0.045), m["dark"],
                     rot=(D(15), 0, 0), bevel=0.003))


def _stock(parts, m, rear_y, z=0.04):
    parts.append(tapered("buffer_tube", (0, rear_y + 0.20, 0.055), (0, rear_y + 0.02, 0.055),
                         0.021, 0.021, m["metal"], vertices=12))
    parts.append(box("stock", (0, rear_y - 0.06, z), (0.045, 0.22, 0.125), m["poly"],
                     rot=(D(4), 0, 0), bevel=0.018))
    parts.append(box("butt_pad", (0, rear_y - 0.175, z - 0.005), (0.048, 0.025, 0.145),
                     m["dark"], bevel=0.01))


def build_weapon_ar():
    """~1.05 m assault rifle, tan furniture + red-dot sight."""
    m = _mats("ar", (0.45, 0.35, 0.20))
    p, add = [], None
    add = p.append
    add(box("receiver", (0, 0.06, 0.055), (0.052, 0.32, 0.085), m["metal"], bevel=0.012))
    add(box("top_rail", (0, 0.12, 0.108), (0.034, 0.40, 0.022), m["dark"], bevel=0.005))
    add(box("ejection_port", (0.028, 0.09, 0.062), (0.006, 0.09, 0.04), m["dark"]))
    add(box("charging_handle", (0, -0.115, 0.075), (0.07, 0.03, 0.028), m["dark"], bevel=0.006))
    _stock(p, m, -0.28)
    _grip(p, m)
    # curved magazine
    add(box("mag_well", (0, 0.11, -0.01), (0.045, 0.07, 0.07), m["metal"], bevel=0.008))
    add(box("mag_1", (0, 0.12, -0.085), (0.04, 0.06, 0.11), m["accent"], rot=(D(-8), 0, 0), bevel=0.01))
    add(box("mag_2", (0, 0.15, -0.175), (0.04, 0.058, 0.10), m["accent"], rot=(D(-20), 0, 0), bevel=0.01))
    add(box("mag_3", (0, 0.195, -0.245), (0.04, 0.056, 0.085), m["accent"], rot=(D(-34), 0, 0), bevel=0.01))
    # tan handguard with vents + angled foregrip
    add(box("handguard", (0, 0.36, 0.055), (0.058, 0.30, 0.072), m["accent"], bevel=0.02))
    for i in range(4):
        for s in (1, -1):
            add(box(f"vent_{i}_{s}", (0.031 * s, 0.26 + i * 0.06, 0.055), (0.006, 0.032, 0.03), m["dark"]))
    add(box("foregrip", (0, 0.40, -0.03), (0.04, 0.05, 0.10), m["poly"], rot=(D(24), 0, 0), bevel=0.012))
    # barrel + flash hider: muzzle tip y=0.60, butt y=-0.455 -> ~1.05 m
    add(tapered("barrel", (0, 0.49, 0.06), (0, 0.56, 0.06), 0.013, 0.012, m["metal"], vertices=12))
    add(tapered("flash_hider", (0, 0.56, 0.06), (0, 0.60, 0.06), 0.017, 0.015, m["dark"], vertices=12))
    # red-dot sight
    add(box("reddot_mount", (0, 0.08, 0.135), (0.04, 0.07, 0.035), m["dark"], bevel=0.006))
    add(tapered("reddot_body", (0, 0.035, 0.175), (0, 0.125, 0.175), 0.026, 0.026, m["metal"], vertices=16))
    add(sphere("reddot_lens", (0, 0.127, 0.175), (0.022, 0.006, 0.022), m["lens"], segments=16))
    add(tapered("reddot_knob", (0.02, 0.08, 0.175), (0.045, 0.08, 0.175), 0.013, 0.013, m["dark"], vertices=10))
    add(box("front_sight", (0, 0.47, 0.115), (0.012, 0.02, 0.045), m["dark"]))
    return origin_to_zero(join_parts(p, "weapon_ar_mesh"))


def build_weapon_smg():
    """~0.65 m compact SMG with suppressor and long straight magazine."""
    m = _mats("smg", (0.20, 0.34, 0.30))
    p = []
    add = p.append
    add(box("receiver", (0, 0.03, 0.05), (0.05, 0.26, 0.08), m["metal"], bevel=0.012))
    add(box("top_rail", (0, 0.05, 0.10), (0.032, 0.24, 0.02), m["dark"], bevel=0.005))
    add(box("ejection_port", (0.027, 0.05, 0.055), (0.006, 0.07, 0.035), m["dark"]))
    # short folding stock
    add(box("stock_arm", (0, -0.16, 0.06), (0.03, 0.12, 0.03), m["metal"], bevel=0.008))
    add(box("stock_pad", (0, -0.235, 0.045), (0.04, 0.035, 0.11), m["poly"], bevel=0.012))
    _grip(p, m, y=-0.04)
    # long straight magazine ahead of grip, slight forward rake
    add(box("mag_well", (0, 0.07, -0.005), (0.042, 0.06, 0.06), m["metal"], bevel=0.008))
    add(box("mag", (0, 0.085, -0.16), (0.036, 0.05, 0.27), m["poly"], rot=(D(-6), 0, 0), bevel=0.01))
    add(box("mag_base", (0, 0.10, -0.30), (0.042, 0.06, 0.025), m["accent"], rot=(D(-6), 0, 0), bevel=0.006))
    # short handguard + suppressor: tip y=0.415, butt y=-0.252 -> ~0.67 m
    add(box("handguard", (0, 0.19, 0.05), (0.055, 0.10, 0.065), m["accent"], bevel=0.018))
    add(tapered("barrel", (0, 0.23, 0.055), (0, 0.27, 0.055), 0.012, 0.012, m["metal"], vertices=12))
    add(tapered("suppressor", (0, 0.27, 0.055), (0, 0.415, 0.055), 0.026, 0.026, m["dark"], vertices=16))
    add(tapered("suppressor_cap", (0, 0.405, 0.055), (0, 0.42, 0.055), 0.027, 0.024, m["metal"], vertices=16))
    for i in range(3):
        add(torus(f"supp_ring_{i}", (0, 0.30 + i * 0.04, 0.055), 0.026, 0.0035, m["metal"], rot=(D(90), 0, 0)))
    # small reflex sight + charging handle
    add(box("sight_mount", (0, 0.02, 0.125), (0.036, 0.06, 0.03), m["dark"], bevel=0.005))
    add(box("sight_body", (0, 0.02, 0.16), (0.04, 0.055, 0.045), m["metal"], bevel=0.01))
    add(sphere("sight_lens", (0, 0.05, 0.16), (0.016, 0.005, 0.018), m["lens"], segments=14))
    add(tapered("charging", (-0.025, 0.12, 0.07), (-0.055, 0.12, 0.07), 0.009, 0.011, m["dark"], vertices=10))
    return origin_to_zero(join_parts(p, "weapon_smg_mesh"))


def build_weapon_sniper():
    """~1.35 m bolt-action sniper, long barrel, big scope, bipod."""
    m = _mats("sniper", (0.30, 0.33, 0.22))
    p = []
    add = p.append
    add(box("receiver", (0, 0.02, 0.05), (0.05, 0.30, 0.075), m["metal"], bevel=0.012))
    add(box("top_rail", (0, 0.04, 0.10), (0.032, 0.26, 0.02), m["dark"], bevel=0.005))
    # bolt handle on the right side
    add(tapered("bolt_arm", (0.02, -0.05, 0.05), (0.075, -0.085, 0.035), 0.008, 0.008, m["metal"], vertices=10))
    add(sphere("bolt_knob", (0.082, -0.09, 0.032), (0.017, 0.017, 0.017), m["dark"], segments=14))
    # chassis stock with cheek riser (olive accent)
    add(box("stock", (0, -0.33, 0.025), (0.048, 0.42, 0.115), m["accent"], rot=(D(3), 0, 0), bevel=0.02))
    add(box("cheek_riser", (0, -0.32, 0.095), (0.052, 0.24, 0.035), m["poly"], bevel=0.012))
    add(box("butt_pad", (0, -0.55, 0.015), (0.05, 0.03, 0.15), m["dark"], bevel=0.01))
    _grip(p, m, y=-0.08)
    add(box("mag", (0, 0.06, -0.075), (0.04, 0.065, 0.11), m["poly"], rot=(D(-6), 0, 0), bevel=0.01))
    # forend + long barrel + muzzle brake: tip y=0.80, butt y=-0.565 -> ~1.37 m
    add(box("forend", (0, 0.30, 0.035), (0.055, 0.34, 0.06), m["accent"], bevel=0.02))
    add(tapered("barrel", (0, 0.42, 0.06), (0, 0.74, 0.06), 0.014, 0.012, m["metal"], vertices=14))
    add(tapered("muzzle_brake", (0, 0.74, 0.06), (0, 0.80, 0.06), 0.021, 0.021, m["dark"], vertices=14))
    for i in range(3):
        add(box(f"brake_slot_{i}", (0, 0.752 + i * 0.018, 0.06), (0.046, 0.008, 0.02), m["metal"]))
    # big scope: long tube, objective bell, turrets
    add(box("scope_mount_f", (0, 0.14, 0.125), (0.04, 0.05, 0.04), m["dark"], bevel=0.006))
    add(box("scope_mount_r", (0, -0.04, 0.125), (0.04, 0.05, 0.04), m["dark"], bevel=0.006))
    add(tapered("scope_tube", (0, -0.10, 0.17), (0, 0.24, 0.17), 0.024, 0.024, m["metal"], vertices=18))
    add(tapered("scope_bell", (0, 0.24, 0.17), (0, 0.32, 0.17), 0.024, 0.037, m["metal"], vertices=18))
    add(sphere("scope_lens", (0, 0.322, 0.17), (0.033, 0.008, 0.033), m["lens"], segments=18))
    add(tapered("scope_eye", (0, -0.155, 0.17), (0, -0.10, 0.17), 0.032, 0.024, m["dark"], vertices=16))
    add(tapered("turret_top", (0, 0.05, 0.19), (0, 0.05, 0.235), 0.021, 0.021, m["dark"], vertices=12))
    add(tapered("turret_side", (0.02, 0.05, 0.17), (0.055, 0.05, 0.17), 0.019, 0.019, m["dark"], vertices=12))
    # folded bipod under the forend
    for s in (1, -1):
        add(tapered(f"bipod_leg_{s}", (0.02 * s, 0.42, -0.005), (0.05 * s, 0.30, -0.16),
                    0.009, 0.008, m["dark"], vertices=8))
        add(box(f"bipod_foot_{s}", (0.052 * s, 0.295, -0.165), (0.035, 0.05, 0.015), m["dark"]))
    return origin_to_zero(join_parts(p, "weapon_sniper_mesh"))


def build_weapon_shotgun():
    """~1.0 m pump shotgun, thick barrel, ribbed pump, tube magazine."""
    m = _mats("shotgun", (0.42, 0.26, 0.13))
    p = []
    add = p.append
    add(box("receiver", (0, 0.02, 0.05), (0.055, 0.26, 0.09), m["metal"], bevel=0.014))
    add(box("ejection_port", (0.03, 0.05, 0.055), (0.006, 0.08, 0.04), m["dark"]))
    add(box("loading_port", (0, 0.05, -0.002), (0.035, 0.09, 0.012), m["dark"]))
    # wooden stock
    add(box("stock", (0, -0.28, 0.02), (0.048, 0.36, 0.105), m["accent"], rot=(D(5), 0, 0), bevel=0.022))
    add(box("butt_pad", (0, -0.475, 0.005), (0.05, 0.03, 0.14), m["dark"], bevel=0.01))
    _grip(p, m, y=-0.06)
    # thick barrel over tube magazine: tip y=0.50, butt y=-0.525 -> ~1.03 m
    add(tapered("barrel", (0, 0.13, 0.075), (0, 0.50, 0.075), 0.019, 0.017, m["metal"], vertices=16))
    add(tapered("muzzle", (0, 0.47, 0.075), (0, 0.505, 0.075), 0.021, 0.021, m["dark"], vertices=16))
    add(tapered("tube_mag", (0, 0.13, 0.028), (0, 0.46, 0.028), 0.016, 0.016, m["metal"], vertices=14))
    add(tapered("tube_cap", (0, 0.46, 0.028), (0, 0.485, 0.028), 0.018, 0.018, m["dark"], vertices=14))
    # ribbed wooden pump around the tube
    add(box("pump", (0, 0.30, 0.028), (0.062, 0.20, 0.062), m["accent"], bevel=0.02))
    for i in range(5):
        add(box(f"pump_rib_{i}", (0, 0.225 + i * 0.038, 0.028), (0.066, 0.014, 0.066), m["dark"]))
    # bead sight + heat shield holes hint
    add(sphere("bead_sight", (0, 0.475, 0.102), (0.008, 0.008, 0.008),
               material("shotgun_bead", (0.8, 0.65, 0.3), 0.3, metallic=0.8), segments=10))
    add(box("rear_sight", (0, -0.08, 0.105), (0.03, 0.04, 0.025), m["dark"], bevel=0.005))
    # spare shells in a side saddle
    for i in range(3):
        add(tapered(f"shell_{i}", (-0.038, -0.02 + i * 0.045, 0.01), (-0.038, -0.02 + i * 0.045, 0.075),
                    0.011, 0.011, material("shotgun_shell", (0.55, 0.12, 0.08), 0.5), vertices=10))
    return origin_to_zero(join_parts(p, "weapon_shotgun_mesh"))
