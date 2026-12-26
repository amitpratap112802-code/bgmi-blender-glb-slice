"""Weapon set: AR / SMG / sniper / shotgun.

Same convention as rifle.py: origin at the pistol grip, barrel toward
Blender +Y (glTF -Z), sights up +Z (glTF +Y), so the viewer's attach
rotation (Math.PI/2, 0, 0) on hand.R works unchanged. Original designs,
dark metal + one accent material each. The AR additionally carries the
shared gun_normal texture for metal/polymer surface breakup.

AR ALIGNMENT POINTS (Gate A+B, for parent IK / ADS / attach offset).
Local glTF space (x right, y up, z toward shooter; barrel = -Z),
origin at the top of the pistol grip:
  grip point (origin)        (0, 0, 0)
  palm centre on grip        (0, -0.075, 0.018)
  trigger                    (0, -0.028, -0.048)
  support-hand point         (0, -0.045, -0.318)  angled foregrip centre
  handguard underside rear   (0, -0.012, -0.240)  fallback support point
  magazine base              (0, -0.285, -0.205)  reload hand target
  stock butt centre         (0, 0.032, 0.452)    butt-pad rear face
  bore line height           y = 0.060
  sight line height          y = 0.175  (red-dot centre; ADS camera axis)
  muzzle tip                 (0, 0.060, -0.605)
Overall length ~1.06 m. In Blender authoring space (x, y fwd, z up)
the same points are (x, -z_gltf, y_gltf).
"""

import math

from common import (box, join_parts, material, normal_noise_texture,
                    origin_to_zero, sphere, tapered, torus)

D = math.radians

# AR alignment points, glTF local space (see module docstring).
AR_GRIP_POINT = (0.0, 0.0, 0.0)
AR_PALM_POINT = (0.0, -0.075, 0.018)
AR_SUPPORT_POINT = (0.0, -0.045, -0.318)
AR_SUPPORT_REAR_POINT = (0.0, -0.012, -0.240)
AR_MAG_BASE_POINT = (0.0, -0.285, -0.205)
AR_BUTT_POINT = (0.0, 0.032, 0.452)
AR_BORE_HEIGHT = 0.060
AR_SIGHT_HEIGHT = 0.175
AR_MUZZLE_POINT = (0.0, 0.060, -0.605)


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
    """~1.06 m assault rifle, tan furniture + red-dot sight.

    Gate A+B refinement: receiver controls, railed handguard with M-LOK
    slots, ribbed magazine, shaped stock/grip, hooded red dot, and
    metal/polymer/rubber material separation with gun_normal breakup.
    Alignment points are documented in the module docstring; origin,
    barrel direction and sight height are unchanged from the previous
    version so existing attach code keeps working.
    """
    normal = normal_noise_texture("gun_normal", strength=0.7, seed=31)
    m = {
        "metal": material("ar_gunmetal", (0.072, 0.077, 0.082), 0.38,
                          metallic=0.85, normal=normal, normal_strength=0.10),
        "poly": material("ar_polymer", (0.105, 0.11, 0.095), 0.72,
                         normal=normal, normal_strength=0.16),
        "dark": material("ar_dark", (0.038, 0.038, 0.042), 0.50, metallic=0.5),
        "rubber": material("ar_rubber", (0.045, 0.045, 0.048), 0.95),
        "lens": material("ar_lens", (0.05, 0.15, 0.21), 0.06, metallic=0.35),
        "accent": material("ar_accent", (0.45, 0.35, 0.20), 0.68,
                           normal=normal, normal_strength=0.14),
        "brass": material("ar_brass", (0.38, 0.26, 0.11), 0.35, metallic=0.85),
    }
    p = []
    add = p.append

    def b(name, loc, dims, mat, rot=(0, 0, 0), bevel=0.008):
        add(box(name, loc, dims, mat, rot=rot, bevel=bevel,
                bevel_segments=2 if bevel >= 0.016 else 1))

    # receiver: upper/lower split, rail with teeth, controls -------------
    b("receiver_upper", (0, 0.055, 0.062), (0.052, 0.33, 0.072), m["metal"],
      bevel=0.01)
    b("receiver_lower", (0, 0.015, 0.008), (0.047, 0.21, 0.052), m["metal"],
      bevel=0.01)
    b("mag_well", (0, 0.115, -0.018), (0.046, 0.072, 0.06), m["metal"],
      rot=(D(-6), 0, 0), bevel=0.008)
    b("top_rail", (0, 0.13, 0.106), (0.034, 0.42, 0.02), m["dark"], bevel=0.004)
    for i in range(10):
        b(f"rail_tooth_{i}", (0, -0.055 + i * 0.042, 0.119),
          (0.038, 0.02, 0.011), m["metal"], bevel=0.002)
    b("ejection_port", (0.0275, 0.095, 0.066), (0.005, 0.09, 0.038),
      m["dark"], bevel=0.002)
    b("brass_deflector", (0.03, 0.028, 0.07), (0.014, 0.045, 0.04),
      m["metal"], rot=(0, 0, D(-18)), bevel=0.004)
    add(tapered("forward_assist", (0.026, 0.005, 0.055), (0.042, -0.02, 0.04),
                0.011, 0.013, m["dark"], vertices=10))
    b("charging_handle", (0, -0.118, 0.078), (0.072, 0.03, 0.026), m["dark"],
      bevel=0.006)
    for s in (1, -1):  # selector + takedown pins, both sides
        b(f"selector_{s}", (0.03 * s, -0.018, 0.022), (0.01, 0.05, 0.015),
          m["dark"], rot=(D(32), 0, 0), bevel=0.003)
        add(tapered(f"pin_f_{s}", (0.02 * s, 0.16, 0.03), (0.03 * s, 0.16, 0.03),
                    0.007, 0.007, m["brass"], vertices=8))
        add(tapered(f"pin_r_{s}", (0.02 * s, -0.07, 0.035),
                    (0.03 * s, -0.07, 0.035), 0.007, 0.007, m["brass"],
                    vertices=8))
    add(tapered("mag_release", (0.024, 0.055, 0.005), (0.038, 0.055, 0.005),
                0.011, 0.011, m["dark"], vertices=10))
    b("bolt_catch", (-0.028, 0.045, 0.045), (0.008, 0.035, 0.045), m["dark"],
      bevel=0.003)

    # stock: buffer tube, shaped body, cheek riser, rubber butt pad -----
    # butt-pad rear face at y=-0.452 (AR_BUTT_POINT), centre z=0.032
    add(tapered("buffer_tube", (0, -0.10, 0.058), (0, -0.27, 0.058),
                0.020, 0.020, m["metal"], vertices=12))
    b("castle_nut", (0, -0.125, 0.058), (0.05, 0.028, 0.05), m["dark"],
      bevel=0.006)
    b("stock_body", (0, -0.355, 0.036), (0.046, 0.20, 0.118), m["accent"],
      rot=(D(5), 0, 0), bevel=0.018)
    b("stock_toe", (0, -0.40, -0.018), (0.044, 0.11, 0.055), m["accent"],
      rot=(D(16), 0, 0), bevel=0.014)
    b("cheek_riser", (0, -0.345, 0.102), (0.05, 0.19, 0.032), m["poly"],
      bevel=0.01)
    b("butt_pad", (0, -0.438, 0.032), (0.05, 0.028, 0.152), m["rubber"],
      rot=(D(-5), 0, 0), bevel=0.01)
    b("stock_lever", (0, -0.30, -0.005), (0.03, 0.07, 0.02), m["dark"],
      bevel=0.005)
    add(tapered("qd_socket", (-0.02, -0.42, 0.02), (-0.032, -0.42, 0.02),
                0.009, 0.009, m["metal"], vertices=8))

    # pistol grip (origin at its top), trigger guard, trigger -----------
    b("grip", (0, -0.018, -0.078), (0.042, 0.056, 0.135), m["poly"],
      rot=(D(17), 0, 0), bevel=0.015)
    b("grip_beavertail", (0, -0.048, -0.012), (0.04, 0.045, 0.035), m["poly"],
      rot=(D(28), 0, 0), bevel=0.01)
    b("grip_base", (0, -0.042, -0.148), (0.046, 0.062, 0.022), m["dark"],
      rot=(D(17), 0, 0), bevel=0.006)
    for i in range(3):  # finger grooves on the grip front strap
        b(f"grip_groove_{i}", (0, 0.008 - i * 0.013, -0.062 - i * 0.034),
          (0.044, 0.01, 0.012), m["dark"], rot=(D(17), 0, 0), bevel=0.003)
    add(torus("trigger_guard", (0, 0.052, -0.038), 0.031, 0.006, m["dark"],
              rot=(0, D(90), 0), major_segments=18, minor_segments=6))
    b("trigger", (0, 0.048, -0.032), (0.01, 0.014, 0.045), m["dark"],
      rot=(D(14), 0, 0), bevel=0.003)

    # curved ribbed magazine; base at AR_MAG_BASE_POINT ------------------
    b("mag_1", (0, 0.125, -0.09), (0.04, 0.06, 0.115), m["poly"],
      rot=(D(-8), 0, 0), bevel=0.01)
    b("mag_2", (0, 0.155, -0.18), (0.04, 0.058, 0.105), m["poly"],
      rot=(D(-20), 0, 0), bevel=0.01)
    b("mag_3", (0, 0.198, -0.25), (0.04, 0.056, 0.09), m["poly"],
      rot=(D(-33), 0, 0), bevel=0.01)
    for i, (y, z, tilt) in enumerate(((0.132, -0.115, -12), (0.162, -0.185, -22),
                                      (0.20, -0.245, -32))):
        b(f"mag_rib_{i}", (0, y, z), (0.043, 0.061, 0.013), m["dark"],
          rot=(D(tilt), 0, 0), bevel=0.004)
    b("mag_base", (0, 0.222, -0.292), (0.047, 0.072, 0.026), m["accent"],
      rot=(D(-33), 0, 0), bevel=0.006)

    # handguard: tan shell, M-LOK slots, top rail, angled foregrip ------
    # foregrip centre = AR_SUPPORT_POINT (Blender y=0.318, z=-0.045)
    b("handguard", (0, 0.375, 0.055), (0.058, 0.315, 0.074), m["accent"],
      bevel=0.02)
    b("handguard_top_rail", (0, 0.40, 0.098), (0.034, 0.30, 0.018), m["dark"],
      bevel=0.004)
    for i in range(6):
        b(f"hg_rail_tooth_{i}", (0, 0.275 + i * 0.05, 0.11),
          (0.038, 0.022, 0.01), m["metal"], bevel=0.002)
    for i in range(4):
        for s in (1, -1):
            b(f"mlok_{i}_{s}", (0.0305 * s, 0.285 + i * 0.062, 0.048),
              (0.005, 0.04, 0.016), m["dark"], bevel=0.002)
            b(f"mlok_top_{i}_{s}", (0.0305 * s, 0.285 + i * 0.062, 0.078),
              (0.005, 0.04, 0.012), m["dark"], bevel=0.002)
    b("foregrip", (0, 0.318, -0.045), (0.04, 0.052, 0.105), m["poly"],
      rot=(D(22), 0, 0), bevel=0.013)
    b("hand_stop", (0, 0.405, -0.012), (0.042, 0.03, 0.045), m["poly"],
      rot=(D(-18), 0, 0), bevel=0.008)
    add(tapered("qd_front", (-0.028, 0.27, 0.03), (-0.04, 0.27, 0.03),
                0.009, 0.009, m["metal"], vertices=8))
    b("weapon_light", (0.045, 0.50, 0.055), (0.03, 0.085, 0.038), m["dark"],
      bevel=0.008)
    add(sphere("light_lens", (0.045, 0.545, 0.055), (0.013, 0.006, 0.015),
               m["lens"], segments=12))

    # barrel, gas block, muzzle brake; tip y=0.605 (AR_MUZZLE_POINT) ----
    add(tapered("barrel", (0, 0.50, 0.06), (0, 0.565, 0.06), 0.013, 0.012,
                m["metal"], vertices=12))
    b("gas_block", (0, 0.505, 0.075), (0.034, 0.045, 0.055), m["dark"],
      bevel=0.006)
    add(tapered("muzzle_brake", (0, 0.555, 0.06), (0, 0.605, 0.06),
                0.018, 0.016, m["dark"], vertices=14))
    for i in range(3):
        b(f"brake_slot_{i}", (0, 0.568 + i * 0.016, 0.06),
          (0.04, 0.007, 0.018), m["metal"], bevel=0.002)
    b("front_sight", (0, 0.50, 0.122), (0.012, 0.02, 0.04), m["dark"],
      bevel=0.003)

    # red-dot sight: mount, hooded body, front/rear lens, turrets -------
    # lens centre z=0.175 = AR_SIGHT_HEIGHT
    b("reddot_mount", (0, 0.08, 0.132), (0.04, 0.075, 0.032), m["dark"],
      bevel=0.006)
    b("reddot_lever", (0.032, 0.06, 0.125), (0.025, 0.045, 0.016), m["metal"],
      rot=(0, 0, D(-24)), bevel=0.004)
    add(tapered("reddot_body", (0, 0.032, 0.175), (0, 0.128, 0.175),
                0.027, 0.027, m["metal"], vertices=18))
    add(torus("reddot_hood", (0, 0.13, 0.175), 0.027, 0.006, m["dark"],
              rot=(D(90), 0, 0), major_segments=20, minor_segments=6))
    add(sphere("reddot_lens", (0, 0.129, 0.175), (0.022, 0.006, 0.022),
               m["lens"], segments=16))
    add(sphere("reddot_lens_rear", (0, 0.031, 0.175), (0.02, 0.005, 0.02),
               m["lens"], segments=14))
    add(tapered("reddot_turret_top", (0, 0.08, 0.198), (0, 0.08, 0.222),
                0.014, 0.014, m["dark"], vertices=12))
    add(tapered("reddot_knob", (0.02, 0.08, 0.175), (0.046, 0.08, 0.175),
                0.013, 0.013, m["dark"], vertices=10))
    b("rear_sight", (0, -0.055, 0.128), (0.036, 0.028, 0.032), m["dark"],
      bevel=0.004)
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
