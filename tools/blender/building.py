"""Archetype A: two-storey shop building, fully enterable.

8 m x 6 m footprint, floors at glTF y=0 / 3 (interior floor tops
0.12 / 3.12), height 6 m, wall thickness 0.25 m. Front faces -Z in
glTF space (Blender +Y); interiors/openings are authored in glTF
coords via common.g* helpers. Every door/window is a REAL opening:
no door leaf, no glass. Canonical layout (glTF local):
  door x=1.15 w=1.1; shopfront x=-1.9 w=3.0 sill 0.5;
  partition x=0.35 (0.18 thick), doorway gap z=-1.1 w=1.1 each floor;
  stair lane x[2.65,3.75], z=1.9 bottom -> z=-2.3 top, rise 3.0;
  upper slab opening over stair lane z[-2.3,1.9], guard on west edge.
Original scripted asset; 128 px textures to fund interior geometry.
"""

import math

from common import (box, gbox, gfurniture, gframe, gguard, gstair, gwall,
                    join_parts, material, noise_texture,
                    normal_noise_texture, origin_to_zero, sign_texture,
                    sphere, tapered)

D = math.radians
W, DEPTH, FLOOR, WALL = 8.0, 6.0, 3.0, 0.25


def build_building():
    plaster_tex = noise_texture("plaster_warm", (0.62, 0.54, 0.42), 0.045,
                                size=128, seed=41, streaks=True)
    concrete_tex = noise_texture("concrete", (0.42, 0.42, 0.42), 0.05,
                                 size=128, seed=43)
    roof_tex = noise_texture("roof_dark", (0.16, 0.15, 0.15), 0.035,
                             size=128, seed=47)
    normal = normal_noise_texture("wall_normal", size=128, strength=1.3,
                                  seed=53)
    sign_tex = sign_texture("shop_sign", (0.55, 0.16, 0.10),
                            (0.92, 0.85, 0.70), size=128)

    plaster = material("building_plaster", (1, 1, 1), 0.94, tex=plaster_tex,
                       normal=normal, normal_strength=0.4, tex_repeat=3.0)
    trim = material("building_trim", (0.78, 0.72, 0.62), 0.9, normal=normal,
                    normal_strength=0.25)
    concrete = material("building_concrete", (1, 1, 1), 0.96,
                        tex=concrete_tex, normal=normal,
                        normal_strength=0.45, tex_repeat=4.0)
    roof = material("building_roof", (1, 1, 1), 0.97, tex=roof_tex,
                    normal=normal, normal_strength=0.5, tex_repeat=5.0)
    frame = material("building_frame", (0.16, 0.15, 0.14), 0.6, metallic=0.3)
    metal = material("building_metal", (0.35, 0.37, 0.39), 0.45, metallic=0.8)
    sign = material("building_sign", (1, 1, 1), 0.7, tex=sign_tex)
    awning = material("building_awning", (0.12, 0.28, 0.24), 0.9,
                      normal=normal, normal_strength=0.3)
    interior = material("building_interior", (0.82, 0.76, 0.66), 0.95)
    floor_wood = material("building_floor_wood", (0.45, 0.32, 0.20), 0.9)
    fmats = {
        "wood": material("building_furn_wood", (0.42, 0.29, 0.17), 0.85),
        "dark": material("building_furn_dark", (0.26, 0.19, 0.13), 0.85),
        "fabric": material("building_furn_fabric", (0.35, 0.42, 0.48), 0.95),
    }
    lamp = material("building_lamp", (0.92, 0.82, 0.55), 0.5)

    parts = []
    add = parts.append
    total_h = FLOOR * 2
    fz, bz = -DEPTH / 2 + WALL / 2, DEPTH / 2 - WALL / 2  # front/back z c.

    # foundation / ground floor slab: top y=0.12, forms door threshold
    gbox(parts, "floor_ground", (0, 0.06, 0), (W + 0.24, 0.12, DEPTH + 0.24),
         concrete)
    # plinth band (gap at door so entry is never blocked)
    for i, (x0, x1) in enumerate(((-4.08, 0.6), (1.7, 4.08))):
        gbox(parts, f"plinth_front{i}", ((x0 + x1) / 2, 0.22, fz),
             (x1 - x0, 0.44, 0.34), concrete)
    gbox(parts, "plinth_back", (0, 0.22, bz), (W + 0.16, 0.44, 0.34), concrete)
    for s in (1, -1):
        gbox(parts, f"plinth_side{s}", (s * (W / 2 - WALL / 2), 0.22, 0),
             (0.34, 0.44, DEPTH), concrete)

    # ---- shell walls with real openings (per floor band) ----
    # front (z=-3): shop / door / window, then windows + balcony door
    gwall(parts, "wall_front_g", "x", fz, -4, 4, 0, 3, WALL,
          [(-1.9, 3.0, 0.5, 2.56), (1.15, 1.1, 0.0, 2.42),
           (2.9, 1.2, 0.9, 2.54)], plaster)
    gwall(parts, "wall_front_u", "x", fz, -4, 4, 3, 6, WALL,
          [(-2.3, 1.2, 3.9, 5.4), (0.0, 1.2, 3.12, 5.4),
           (2.3, 1.2, 3.9, 5.4)], plaster)
    # back (z=+3)
    gwall(parts, "wall_back_g", "x", bz, -4, 4, 0, 3, WALL,
          [(-2.2, 1.2, 1.1, 2.4)], plaster)
    gwall(parts, "wall_back_u", "x", bz, -4, 4, 3, 6, WALL,
          [(-2.2, 1.2, 4.1, 5.4), (1.6, 1.2, 4.1, 5.4)], plaster)
    # sides (x=+-4), window centred z=0.8 each floor
    for s in (1, -1):
        gwall(parts, f"wall_side{s}_g", "z", s * (W / 2 - WALL / 2),
              -3, 3, 0, 3, WALL, [(0.8, 1.1, 1.15, 2.45)], plaster)
        gwall(parts, f"wall_side{s}_u", "z", s * (W / 2 - WALL / 2),
              -3, 3, 3, 6, WALL, [(0.8, 1.1, 4.0, 5.3)], plaster)

    # open frames (no glass / no leaves)
    gframe(parts, "shop_frame", "x", fz, -1.9, 1.53, 3.0, 2.06, frame,
           sill_mat=trim)
    gframe(parts, "door_frame", "x", fz, 1.15, 1.27, 1.1, 2.3, frame,
           door=True)
    gframe(parts, "win_front_g", "x", fz, 2.9, 1.72, 1.2, 1.64, frame,
           sill_mat=trim)
    for cx in (-2.3, 2.3):
        gframe(parts, f"win_front_u{cx}", "x", fz, cx, 4.65, 1.2, 1.5,
               frame, sill_mat=trim)
        # shutters flat on exterior wall (identity, do not block opening)
        for s in (1, -1):
            gbox(parts, f"shutter{cx}_{s}", (cx + s * 0.82, 4.65, -3.04),
                 (0.36, 1.5, 0.04), awning)
    gframe(parts, "balcony_door_frame", "x", fz, 0.0, 4.26, 1.2, 2.28,
           frame, door=True)
    gframe(parts, "win_back_g", "x", bz, -2.2, 1.75, 1.2, 1.3, frame,
           sill_mat=trim)
    for cx in (-2.2, 1.6):
        gframe(parts, f"win_back_u{cx}", "x", bz, cx, 4.75, 1.2, 1.3,
               frame, sill_mat=trim)
    for s in (1, -1):
        for tag, yc in (("g", 1.8), ("u", 4.65)):
            gframe(parts, f"win_side{s}_{tag}", "z", s * (W / 2 - WALL / 2),
                   0.8, yc, 1.1, 1.3, frame, sill_mat=trim)

    # ---- upper floor slab (top 3.12) with stair opening ----
    gbox(parts, "floor_upper_main", (-0.55, 3.04, 0), (6.4, 0.16, 5.5),
         floor_wood)
    gbox(parts, "floor_upper_landing", (3.2, 3.04, -2.525), (1.1, 0.16, 0.45),
         floor_wood)
    gbox(parts, "floor_upper_back", (3.2, 3.04, 2.325), (1.1, 0.16, 0.85),
         floor_wood)
    for i, zz in enumerate((-1.6, 0.2, 2.0)):  # ceiling beams, ground floor
        gbox(parts, f"beam_g{i}", (-1.7, 2.88, zz), (4.0, 0.16, 0.18),
             fmats["dark"])
        gbox(parts, f"beam_u{i}", (-1.7, 5.9, zz), (4.0, 0.16, 0.18),
             fmats["dark"])

    # ---- partitions x=0.35, doorway gap z=-1.1 w=1.1 ----
    gwall(parts, "partition_g", "z", 0.35, -2.75, 2.75, 0.12, 2.96, 0.18,
          [(-1.1, 1.1, 0.12, 2.22)], interior)
    # upper partition stops 0.7 m short of front wall (balcony door x=0)
    gwall(parts, "partition_u", "z", 0.35, -2.05, 2.75, 3.12, 6.0, 0.18,
          [(-1.1, 1.1, 3.12, 5.22)], interior)
    gframe(parts, "gap_frame_g", "z", 0.35, -1.1, 1.17, 1.1, 2.1,
           fmats["dark"], door=True)
    gframe(parts, "gap_frame_u", "z", 0.35, -1.1, 4.17, 1.1, 2.1,
           fmats["dark"], door=True)

    # ---- stairs + guard ----
    gstair(parts, "stair", 2.65, 3.75, 1.9, -2.3, 0.12, 3.12, 15,
           concrete, metal, handrail_x=2.70)
    gguard(parts, "guard_upper", "z", 2.60, -2.3, 1.9, 3.12, metal)

    # ---- furniture / cover (routes door->gap->stair kept clear) ----
    gfurniture(parts, "counter", "counter", -1.9, -1.55, 0.12, 2.6, 0.6,
               fmats)
    gfurniture(parts, "shelf_shop", "shelf", -2.2, 2.5, 0.12, 2.6, 0.45,
               fmats)
    gfurniture(parts, "crate_shop1", "crate", -3.3, 0.9, 0.12, 0.8, 0.8,
               fmats)
    gfurniture(parts, "crate_shop2", "crate", -3.3, 0.05, 0.12, 0.8, 0.8,
               fmats)
    gfurniture(parts, "desk_g", "desk", 1.55, 2.48, 0.12, 1.4, 0.55, fmats)
    gfurniture(parts, "shelf_g", "shelf", 0.68, 1.1, 0.12, 2.0, 0.45, fmats,
               rot=True)
    gfurniture(parts, "bed_u", "bed", -3.0, 1.95, 3.12, 1.4, 1.5, fmats)
    gfurniture(parts, "desk_uw", "desk", -2.3, -2.45, 3.12, 1.2, 0.55, fmats)
    gfurniture(parts, "wardrobe_u", "wardrobe", -3.48, -0.9, 3.12, 0.5, 1.4,
               fmats)
    gfurniture(parts, "desk_ue", "desk", 1.55, 2.48, 3.12, 1.4, 0.55, fmats)
    gfurniture(parts, "shelf_u", "shelf", 0.68, 1.0, 3.12, 1.8, 0.45, fmats,
               rot=True)
    gfurniture(parts, "crate_u", "crate", 3.3, 2.35, 3.12, 0.75, 0.75, fmats)
    for i, (lx, ly) in enumerate(((-1.9, 2.92), (1.5, 2.92),
                                  (-1.9, 5.94), (1.5, 5.94))):
        add(tapered(f"ceiling_lamp{i}", (lx, 0, ly - 0.05), (lx, 0, ly),
                    0.18, 0.13, lamp, vertices=8))

    # ---- exterior identity (Blender coords, front = +Y) ----
    add(box("roof_slab", (0, 0, total_h + 0.08), (W + 0.3, DEPTH + 0.3, 0.16),
            roof))
    for s in (1, -1):
        add(box(f"parapet_x_{s}", (s * (W / 2 + 0.05), 0, total_h + 0.42),
                (0.18, DEPTH + 0.3, 0.52), trim))
        add(box(f"parapet_y_{s}", (0, s * (DEPTH / 2 + 0.05), total_h + 0.42),
                (W + 0.3, 0.18, 0.52), trim))
    add(box("cornice", (0, DEPTH / 2 + 0.06, total_h - 0.12),
            (W + 0.24, 0.3, 0.24), trim))
    add(box("floor_band", (0, DEPTH / 2 + 0.03, FLOOR), (W + 0.1, 0.18, 0.2),
            trim))
    for sx in (1, -1):
        add(box(f"pilaster_{sx}", (sx * (W / 2 - 0.02), DEPTH / 2 + 0.04,
                                   total_h / 2), (0.34, 0.16, total_h), trim))
        add(box(f"pilaster_cap_{sx}", (sx * (W / 2 - 0.02), DEPTH / 2 + 0.05,
                                       total_h - 0.3), (0.44, 0.2, 0.22), trim))
        add(box(f"pilaster_base_{sx}", (sx * (W / 2 - 0.02), DEPTH / 2 + 0.05,
                                        0.55), (0.44, 0.2, 0.3), trim))
    # shop sign + awning
    add(box("shop_sign", (-1.9, DEPTH / 2 + 0.10, 2.98), (3.3, 0.12, 0.52),
            sign))
    add(box("awning", (-1.9, DEPTH / 2 + 0.55, 2.52), (3.3, 1.15, 0.05),
            awning, rot=(D(-24), 0, 0), bevel=0.015))
    for sx in (-3.35, -0.45):
        add(tapered(f"awning_arm_{sx}", (sx, DEPTH / 2, 2.2),
                    (sx, DEPTH / 2 + 1.0, 2.32), 0.022, 0.022, metal,
                    vertices=8))
    # entrance step + lamp (door opening itself is clear)
    gbox(parts, "door_step", (1.15, 0.03, -3.5), (1.7, 0.06, 0.75), concrete)
    add(box("door_lamp", (1.95, DEPTH / 2 + 0.10, 2.45), (0.12, 0.12, 0.2),
            metal))
    add(sphere("lamp_bulb", (1.95, DEPTH / 2 + 0.12, 2.40),
               (0.045, 0.045, 0.045), lamp, segments=12))
    # balcony (open door onto it, slab top y=3.39)
    add(box("balcony_slab", (0, DEPTH / 2 + 0.62, 3.32), (2.3, 1.3, 0.14),
            concrete))
    for i in range(9):
        add(tapered(f"baluster_{i}", (-1.05 + i * 0.26, DEPTH / 2 + 1.22, 3.39),
                    (-1.05 + i * 0.26, DEPTH / 2 + 1.22, 4.28), 0.018, 0.018,
                    metal, vertices=6))
    add(box("balcony_rail", (0, DEPTH / 2 + 1.22, 4.31), (2.3, 0.06, 0.06),
            metal))
    for s in (1, -1):
        add(box(f"balcony_side_rail_{s}", (s * 1.12, DEPTH / 2 + 0.62, 4.31),
                (0.06, 1.26, 0.06), metal))
        add(tapered(f"balcony_post_{s}", (s * 1.12, DEPTH / 2 + 1.22, 3.39),
                    (s * 1.12, DEPTH / 2 + 1.22, 4.31), 0.025, 0.025, metal,
                    vertices=6))
    # roof props: water tank, antenna, AC unit, downspout
    add(tapered("water_tank", (-2.6, -1.4, total_h + 0.16),
                (-2.6, -1.4, total_h + 1.35), 0.72, 0.72,
                material("tank_black", (0.07, 0.07, 0.08), 0.7), vertices=16))
    add(sphere("tank_lid", (-2.6, -1.4, total_h + 1.38), (0.74, 0.74, 0.16),
               material("tank_lid", (0.10, 0.10, 0.11), 0.7), segments=16))
    add(tapered("antenna", (3.1, -2.0, total_h + 0.16),
                (3.1, -2.0, total_h + 2.5), 0.025, 0.012, metal, vertices=8))
    for i, z in enumerate((1.7, 2.05, 2.4)):
        add(box(f"antenna_bar_{i}", (3.1, -2.0, total_h + z),
                (0.9 - i * 0.2, 0.03, 0.03), metal))
    add(box("ac_unit", (2.2, 1.6, total_h + 0.48), (1.05, 0.65, 0.64), metal,
            bevel=0.03))
    add(tapered("ac_fan", (2.2, 1.94, total_h + 0.48),
                (2.2, 1.98, total_h + 0.48), 0.24, 0.24, frame, vertices=16))
    add(tapered("downspout", (W / 2 - 0.32, DEPTH / 2 + 0.10, total_h - 0.1),
                (W / 2 - 0.32, DEPTH / 2 + 0.10, 0.15), 0.045, 0.045, metal,
                vertices=8))

    return origin_to_zero(join_parts(parts, "building_mesh"))
