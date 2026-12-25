"""Scripted ~1.15 m carbine. Origin at the pistol grip, barrel toward +Y,
sights up +Z. All parts are original bevelled/tapered primitives."""

import math

from common import box, join_parts, material, normal_noise_texture, sphere, tapered, torus

D = math.radians


def build_rifle():
    normal = normal_noise_texture("gun_normal", strength=0.7, seed=31)
    gunmetal = material("rifle_gunmetal", (0.075, 0.08, 0.085), 0.42, metallic=0.82,
                        normal=normal, normal_strength=0.12)
    polymer = material("rifle_polymer", (0.11, 0.115, 0.10), 0.78, normal=normal,
                       normal_strength=0.2)
    dark = material("rifle_dark", (0.04, 0.04, 0.045), 0.55, metallic=0.5)
    lens = material("rifle_lens", (0.06, 0.16, 0.22), 0.08, metallic=0.3)
    brass = material("rifle_accent", (0.35, 0.24, 0.10), 0.4, metallic=0.8)

    parts = []
    add = parts.append
    # receiver + rail (grip origin at y=0, receiver centred near y=0.06)
    add(box("receiver", (0, 0.07, 0.055), (0.052, 0.34, 0.085), gunmetal, bevel=0.012))
    add(box("top_rail", (0, 0.10, 0.108), (0.034, 0.42, 0.022), dark, bevel=0.005))
    for i in range(9):  # rail teeth
        add(box(f"rail_tooth_{i}", (0, -0.08 + i * 0.045, 0.122), (0.038, 0.02, 0.012),
                gunmetal, bevel=0.003))
    add(box("ejection_port", (0.028, 0.10, 0.062), (0.006, 0.09, 0.04), dark, bevel=0.002))
    add(box("charging_handle", (0, -0.115, 0.075), (0.07, 0.03, 0.028), dark, bevel=0.006))
    add(box("selector", (-0.032, -0.01, 0.035), (0.012, 0.055, 0.016), dark,
            rot=(0, 0, D(35)), bevel=0.004))
    # stock (rear, -Y): buffer tube + buttstock with cheek riser
    add(tapered("buffer_tube", (0, -0.10, 0.055), (0, -0.30, 0.055), 0.021, 0.021,
                gunmetal, vertices=12))
    add(box("stock", (0, -0.40, 0.035), (0.045, 0.24, 0.13), polymer,
            rot=(D(4), 0, 0), bevel=0.018))
    add(box("cheek_riser", (0, -0.38, 0.105), (0.05, 0.20, 0.035), polymer, bevel=0.012))
    add(box("butt_pad", (0, -0.525, 0.03), (0.048, 0.025, 0.15), dark, bevel=0.01))
    # pistol grip + trigger guard
    add(box("grip", (0, -0.015, -0.075), (0.042, 0.055, 0.13), polymer,
            rot=(D(18), 0, 0), bevel=0.014))
    add(torus("trigger_guard", (0, 0.055, -0.035), 0.032, 0.006, dark, rot=(0, D(90), 0)))
    add(box("trigger", (0, 0.045, -0.03), (0.01, 0.014, 0.045), dark,
            rot=(D(15), 0, 0), bevel=0.003))
    # curved magazine (three angled segments) ahead of the grip
    add(box("mag_well", (0, 0.115, -0.01), (0.045, 0.07, 0.07), gunmetal, bevel=0.008))
    add(box("mag_1", (0, 0.125, -0.085), (0.04, 0.06, 0.11), polymer,
            rot=(D(-8), 0, 0), bevel=0.01))
    add(box("mag_2", (0, 0.155, -0.175), (0.04, 0.058, 0.10), polymer,
            rot=(D(-20), 0, 0), bevel=0.01))
    add(box("mag_3", (0, 0.20, -0.25), (0.04, 0.056, 0.09), polymer,
            rot=(D(-34), 0, 0), bevel=0.01))
    add(box("mag_base", (0, 0.235, -0.295), (0.046, 0.07, 0.025), dark,
            rot=(D(-34), 0, 0), bevel=0.006))
    # handguard with vents + foregrip
    add(box("handguard", (0, 0.40, 0.055), (0.058, 0.34, 0.072), polymer, bevel=0.02))
    for i in range(5):
        for s in (1, -1):
            add(box(f"vent_{i}_{s}", (0.031 * s, 0.28 + i * 0.06, 0.055),
                    (0.006, 0.032, 0.03), dark, bevel=0.002))
    add(box("foregrip", (0, 0.42, -0.035), (0.04, 0.05, 0.11), polymer,
            rot=(D(12), 0, 0), bevel=0.012))
    add(box("weapon_light", (0.045, 0.52, 0.055), (0.032, 0.09, 0.04), dark, bevel=0.008))
    add(sphere("light_lens", (0.045, 0.568, 0.055), (0.014, 0.006, 0.016), lens))
    # barrel + muzzle brake (front, +Y) -> total length ~1.15 m
    add(tapered("barrel", (0, 0.55, 0.06), (0, 0.78, 0.06), 0.013, 0.012,
                gunmetal, vertices=12))
    add(tapered("muzzle", (0, 0.78, 0.06), (0, 0.86, 0.06), 0.019, 0.019,
                dark, vertices=12))
    for i in range(3):
        add(torus(f"muzzle_ring_{i}", (0, 0.80 + i * 0.025, 0.06), 0.019, 0.004,
                  gunmetal, rot=(D(90), 0, 0)))
    # optic: mount, tube, objective bell, turret, lens
    add(box("optic_mount", (0, 0.10, 0.135), (0.04, 0.09, 0.035), dark, bevel=0.006))
    add(tapered("optic_tube", (0, -0.02, 0.175), (0, 0.20, 0.175), 0.026, 0.026,
                gunmetal, vertices=16))
    add(tapered("optic_bell", (0, 0.20, 0.175), (0, 0.26, 0.175), 0.026, 0.034,
                gunmetal, vertices=16))
    add(sphere("optic_lens", (0, 0.262, 0.175), (0.03, 0.008, 0.03), lens))
    add(tapered("optic_eye", (0, -0.055, 0.175), (0, -0.02, 0.175), 0.03, 0.026,
                dark, vertices=16))
    add(tapered("turret", (0, 0.09, 0.195), (0, 0.09, 0.23), 0.02, 0.02,
                dark, vertices=12))
    # backup iron sights
    add(box("rear_sight", (0, -0.06, 0.135), (0.04, 0.03, 0.035), dark, bevel=0.005))
    add(box("front_sight", (0, 0.56, 0.115), (0.012, 0.02, 0.05), dark, bevel=0.003))
    # sling hint: two strap segments under the rifle
    add(tapered("sling_1", (0.02, -0.34, -0.02), (0.03, 0.05, -0.16), 0.009, 0.009,
                polymer, vertices=8))
    add(tapered("sling_2", (0.03, 0.05, -0.16), (0.02, 0.50, -0.01), 0.009, 0.009,
                polymer, vertices=8))
    add(sphere("accent_pin", (-0.03, 0.16, 0.03), (0.008, 0.008, 0.008), brass))

    return join_parts(parts, "rifle_mesh")
