"""Scripted modular two-storey building.

Module rules (snap-friendly): 2 m structural grid, 8 m x 6 m footprint,
3 m floor height, 0.25 m wall thickness. Front faces +Y. Recessed
windows/door, balcony, roof parapet, interior floor + stair hint so the
slice proves architecture depth, not a textured box.
"""

import math

from common import (box, join_parts, material, noise_texture,
                    normal_noise_texture, sign_texture, sphere, tapered)

D = math.radians
W, DEPTH, FLOOR, WALL = 8.0, 6.0, 3.0, 0.25


def build_building():
    plaster_tex = noise_texture("plaster_warm", (0.62, 0.54, 0.42), 0.045,
                                seed=41, streaks=True)
    concrete_tex = noise_texture("concrete", (0.42, 0.42, 0.42), 0.05, seed=43)
    roof_tex = noise_texture("roof_dark", (0.16, 0.15, 0.15), 0.035, seed=47)
    normal = normal_noise_texture("wall_normal", strength=1.3, seed=53)
    sign_tex = sign_texture("shop_sign", (0.55, 0.16, 0.10), (0.92, 0.85, 0.70))

    plaster = material("building_plaster", (1, 1, 1), 0.94, tex=plaster_tex,
                       normal=normal, normal_strength=0.4, tex_repeat=3.0)
    trim = material("building_trim", (0.78, 0.72, 0.62), 0.9, normal=normal,
                    normal_strength=0.25)
    concrete = material("building_concrete", (1, 1, 1), 0.96, tex=concrete_tex,
                        normal=normal, normal_strength=0.45, tex_repeat=4.0)
    roof = material("building_roof", (1, 1, 1), 0.97, tex=roof_tex,
                    normal=normal, normal_strength=0.5, tex_repeat=5.0)
    glass = material("building_glass", (0.10, 0.17, 0.22), 0.1, metallic=0.35)
    frame = material("building_frame", (0.16, 0.15, 0.14), 0.6, metallic=0.3)
    metal = material("building_metal", (0.35, 0.37, 0.39), 0.45, metallic=0.8)
    sign = material("building_sign", (1, 1, 1), 0.7, tex=sign_tex)
    awning = material("building_awning", (0.12, 0.28, 0.24), 0.9, normal=normal,
                      normal_strength=0.3)
    interior = material("building_interior", (0.55, 0.48, 0.40), 0.95)

    parts = []
    add = parts.append
    total_h = FLOOR * 2

    # shell: four walls with real thickness (front wall built around openings
    # is approximated by segments so window/door recesses read in depth)
    add(box("wall_back", (0, -DEPTH / 2 + WALL / 2, total_h / 2), (W, WALL, total_h), plaster))
    for s in (1, -1):
        add(box(f"wall_side_{s}", (s * (W / 2 - WALL / 2), 0, total_h / 2),
                (WALL, DEPTH, total_h), plaster))
    # front wall segments: piers between openings + lintel/sill bands
    front_y = DEPTH / 2 - WALL / 2
    # ground floor: shopfront opening x[-3.4,-0.4], door x[0.6,1.7], window x[2.3,3.5]
    add(box("front_pier_l", (-3.7, front_y, 1.5), (0.6, WALL, 3.0), plaster))
    add(box("front_pier_m1", (0.1, front_y, 1.5), (1.0, WALL, 3.0), plaster))
    add(box("front_pier_m2", (2.0, front_y, 1.5), (0.6, WALL, 3.0), plaster))
    add(box("front_pier_r", (3.75, front_y, 1.5), (0.5, WALL, 3.0), plaster))
    add(box("front_lintel_g", (0, front_y, 2.78), (W, WALL, 0.44), plaster))
    add(box("front_sill_shop", (-1.9, front_y, 0.25), (3.0, WALL, 0.5), plaster))
    add(box("front_sill_win", (2.9, front_y, 0.45), (1.2, WALL, 0.9), plaster))
    # upper floor: three windows x[-2.9,-1.7], [-0.6,0.6] (balcony door), [1.7,2.9]
    add(box("front_upper_band_low", (0, front_y, 3.45), (W, WALL, 0.9), plaster))
    add(box("front_upper_band_high", (0, front_y, 5.72), (W, WALL, 0.56), plaster))
    for x, w in ((-3.45, 1.1), (-1.15, 1.1), (1.15, 1.1), (3.45, 1.1)):
        add(box(f"front_upper_pier_{x}", (x, front_y, 4.65), (w, WALL, 1.5), plaster))

    # floors / roof / parapet
    add(box("floor_ground", (0, 0, 0.06), (W - 0.1, DEPTH - 0.1, 0.12), concrete))
    add(box("floor_upper", (0, -0.4, FLOOR), (W - 0.4, DEPTH - 1.2, 0.16), interior))
    add(box("roof_slab", (0, 0, total_h + 0.08), (W + 0.3, DEPTH + 0.3, 0.16), roof))
    for s in (1, -1):
        add(box(f"parapet_x_{s}", (s * (W / 2 + 0.05), 0, total_h + 0.42),
                (0.18, DEPTH + 0.3, 0.52), trim))
        add(box(f"parapet_y_{s}", (0, s * (DEPTH / 2 + 0.05), total_h + 0.42),
                (W + 0.3, 0.18, 0.52), trim))
    add(box("cornice", (0, DEPTH / 2 + 0.06, total_h - 0.12), (W + 0.24, 0.3, 0.24), trim))
    add(box("floor_band", (0, DEPTH / 2 + 0.03, FLOOR), (W + 0.1, 0.18, 0.2), trim))
    add(box("plinth", (0, 0, 0.22), (W + 0.16, DEPTH + 0.16, 0.44), concrete))

    # corner pilasters with capitals/bases
    for sx in (1, -1):
        add(box(f"pilaster_{sx}", (sx * (W / 2 - 0.02), DEPTH / 2 + 0.04, total_h / 2),
                (0.34, 0.16, total_h), trim))
        add(box(f"pilaster_cap_{sx}", (sx * (W / 2 - 0.02), DEPTH / 2 + 0.05, total_h - 0.3),
                (0.44, 0.2, 0.22), trim))
        add(box(f"pilaster_base_{sx}", (sx * (W / 2 - 0.02), DEPTH / 2 + 0.05, 0.55),
                (0.44, 0.2, 0.3), trim))

    def window(cx, cz, w, h, shutters=False):
        y = DEPTH / 2
        add(box(f"win_reveal_{cx}_{cz}", (cx, y - 0.10, cz), (w + 0.1, 0.22, h + 0.1), trim))
        add(box(f"win_glass_{cx}_{cz}", (cx, y - 0.16, cz), (w, 0.04, h), glass))
        add(box(f"win_mull_v_{cx}_{cz}", (cx, y - 0.13, cz), (0.05, 0.05, h), frame))
        add(box(f"win_mull_h_{cx}_{cz}", (cx, y - 0.13, cz), (w, 0.05, 0.05), frame))
        add(box(f"win_sill_{cx}_{cz}", (cx, y + 0.05, cz - h / 2 - 0.05),
                (w + 0.24, 0.22, 0.09), trim))
        add(box(f"win_lintel_{cx}_{cz}", (cx, y + 0.03, cz + h / 2 + 0.07),
                (w + 0.2, 0.16, 0.14), trim))
        if shutters:
            for s in (1, -1):
                add(box(f"shutter_{cx}_{s}", (cx + s * (w / 2 + 0.22), y + 0.02, cz),
                        (0.36, 0.04, h), awning, bevel=0.01))

    window(-2.3, 4.65, 1.2, 1.5, shutters=True)
    window(2.3, 4.65, 1.2, 1.5, shutters=True)
    window(2.9, 1.72, 1.2, 1.64)
    # side windows
    for s in (1, -1):
        for cz in (1.8, 4.65):
            add(box(f"side_glass_{s}_{cz}", (s * (W / 2 - 0.10), -0.8, cz),
                    (0.05, 1.1, 1.3), glass))
            add(box(f"side_frame_{s}_{cz}", (s * (W / 2 - 0.04), -0.8, cz),
                    (0.08, 1.24, 0.08), frame))
            add(box(f"side_sill_{s}_{cz}", (s * (W / 2 + 0.04), -0.8, cz - 0.72),
                    (0.2, 1.34, 0.09), trim))

    # shopfront: recessed glass, mullions, kick plate, awning, sign
    add(box("shop_glass", (-1.9, DEPTH / 2 - 0.34, 1.52), (3.0, 0.05, 2.0), glass))
    for i in range(4):
        add(box(f"shop_mull_{i}", (-3.28 + i * 0.92, DEPTH / 2 - 0.30, 1.52),
                (0.07, 0.07, 2.0), frame))
    add(box("shop_kick", (-1.9, DEPTH / 2 - 0.30, 0.62), (3.0, 0.06, 0.28), frame))
    add(box("shop_sign", (-1.9, DEPTH / 2 + 0.10, 2.98), (3.3, 0.12, 0.52), sign))
    add(box("awning", (-1.9, DEPTH / 2 + 0.55, 2.52), (3.3, 1.15, 0.05), awning,
            rot=(D(-24), 0, 0), bevel=0.015))
    for sx in (-3.35, -0.45):
        add(tapered(f"awning_arm_{sx}", (sx, DEPTH / 2, 2.2), (sx, DEPTH / 2 + 1.0, 2.32),
                    0.022, 0.022, metal, vertices=8))

    # entrance: recessed door, frame, steps, lamp
    add(box("door_reveal", (1.15, DEPTH / 2 - 0.12, 1.28), (1.3, 0.26, 2.56), trim))
    add(box("door", (1.15, DEPTH / 2 - 0.30, 1.24), (1.05, 0.07, 2.42), frame, bevel=0.015))
    add(box("door_glass", (1.15, DEPTH / 2 - 0.26, 1.78), (0.62, 0.04, 0.95), glass))
    add(sphere("door_knob", (1.52, DEPTH / 2 - 0.22, 1.12), (0.04, 0.04, 0.04), metal))
    add(box("step_1", (1.15, DEPTH / 2 + 0.32, 0.10), (1.7, 0.7, 0.2), concrete))
    add(box("step_2", (1.15, DEPTH / 2 + 0.16, 0.26), (1.5, 0.42, 0.16), concrete))
    add(box("door_lamp", (1.95, DEPTH / 2 + 0.10, 2.45), (0.12, 0.12, 0.2), metal))
    add(sphere("lamp_bulb", (1.95, DEPTH / 2 + 0.12, 2.40), (0.045, 0.045, 0.045),
               material("lamp_glow", (0.9, 0.75, 0.45), 0.4)))

    # balcony in front of upper centre door
    add(box("balcony_door_glass", (0, DEPTH / 2 - 0.16, 4.42), (1.15, 0.05, 2.1), glass))
    add(box("balcony_door_frame", (0, DEPTH / 2 - 0.12, 4.42), (1.28, 0.06, 0.09), frame))
    add(box("balcony_slab", (0, DEPTH / 2 + 0.62, 3.32), (2.3, 1.3, 0.14), concrete))
    for i in range(9):
        add(tapered(f"baluster_{i}", (-1.05 + i * 0.26, DEPTH / 2 + 1.22, 3.39),
                    (-1.05 + i * 0.26, DEPTH / 2 + 1.22, 4.28), 0.018, 0.018, metal,
                    vertices=8))
    add(box("balcony_rail", (0, DEPTH / 2 + 1.22, 4.31), (2.3, 0.06, 0.06), metal))
    for s in (1, -1):
        add(box(f"balcony_side_rail_{s}", (s * 1.12, DEPTH / 2 + 0.62, 4.31),
                (0.06, 1.26, 0.06), metal))
        add(tapered(f"balcony_post_{s}", (s * 1.12, DEPTH / 2 + 1.22, 3.39),
                    (s * 1.12, DEPTH / 2 + 1.22, 4.31), 0.025, 0.025, metal, vertices=8))

    # roof props: water tank, antenna, AC unit, downspout
    add(tapered("water_tank", (-2.6, -1.4, total_h + 0.16), (-2.6, -1.4, total_h + 1.35),
                0.72, 0.72, material("tank_black", (0.07, 0.07, 0.08), 0.7), vertices=20))
    add(sphere("tank_lid", (-2.6, -1.4, total_h + 1.38), (0.74, 0.74, 0.16),
               material("tank_lid", (0.10, 0.10, 0.11), 0.7)))
    add(tapered("antenna", (3.1, -2.0, total_h + 0.16), (3.1, -2.0, total_h + 2.5),
                0.025, 0.012, metal, vertices=8))
    for i, z in enumerate((1.7, 2.05, 2.4)):
        add(box(f"antenna_bar_{i}", (3.1, -2.0, total_h + z), (0.9 - i * 0.2, 0.03, 0.03), metal))
    add(box("ac_unit", (2.2, 1.6, total_h + 0.48), (1.05, 0.65, 0.64), metal, bevel=0.03))
    add(tapered("ac_fan", (2.2, 1.94, total_h + 0.48), (2.2, 1.98, total_h + 0.48),
                0.24, 0.24, frame, vertices=20))
    add(tapered("downspout", (W / 2 - 0.32, DEPTH / 2 + 0.10, total_h - 0.1),
                (W / 2 - 0.32, DEPTH / 2 + 0.10, 0.15), 0.045, 0.045, metal, vertices=10))

    # interior hints visible through glass: counter, shelves, stairs
    add(box("counter", (-1.9, 1.55, 0.62), (2.6, 0.6, 1.0), interior, bevel=0.02))
    for i in range(3):
        add(box(f"shelf_{i}", (-2.6, 0.4, 0.8 + i * 0.55), (2.2, 0.35, 0.06), interior))
    for i in range(8):  # stair flight along right interior wall
        add(box(f"stair_{i}", (3.15, -1.9 + i * 0.42, 0.28 + i * 0.36),
                (1.15, 0.44, 0.14), concrete))

    return join_parts(parts, "building_mesh")
