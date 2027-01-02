"""Building archetypes B/C/D, fully enterable (A is building.py).

Authored in glTF local coords (x width, y up, z depth, front/door
wall at +Z) via common.g* helpers. Every door/window is a REAL
opening: no door leaves, no glass in openings. Canonical layouts:
  B house 7x5.5, 1 floor h3.1, door x=0, partition x=0.35 gap z=-0.9.
  C block 8x7, floors y=0/3/6 h9, door x=0, partition x=0.35 gap
    z=-1.1; flight 1 lane x[2.65,3.75] z2.2->-2.6 (front->back),
    flight 2 lane x[1.45,2.55] z-2.6->2.2 (back->front, switchback
    in a second lane), slab openings over each flight's lane,
    guard rails between lanes.
  D warehouse 10x7 h4.2, personnel door x=2.9, roller shutter
    x=-1.6 partially open (clear entry 2.44 m), office partition
    x=1.4 gap z=-1.0, mezzanine y=2.6 back strip, stairs west wall.
Interior floor tops: ground 0.12, upper slabs floor+0.12.
Original scripted assets, 128 px textures, plain interior materials.
"""

import math

from common import (box, custom_mesh, gbox, gfurniture, gframe, gguard,
                    gstair, gwall, join_parts, material, noise_texture,
                    normal_noise_texture, origin_to_zero, sphere, tapered)

D = math.radians
WALL = 0.25


def _mats(prefix, wall_base, roof_base, trim_col, accent_col, seed):
    wall_tex = noise_texture(f"{prefix}_wall", wall_base, 0.045, size=128,
                             seed=seed, streaks=True)
    roof_tex = noise_texture(f"{prefix}_roof", roof_base, 0.04, size=128,
                             seed=seed + 2)
    normal = normal_noise_texture(f"{prefix}_normal", size=128,
                                  strength=1.2, seed=seed + 4)
    return {
        "wall": material(f"{prefix}_wall_mat", (1, 1, 1), 0.94,
                         tex=wall_tex, normal=normal, normal_strength=0.35,
                         tex_repeat=3.0),
        "roof": material(f"{prefix}_roof_mat", (1, 1, 1), 0.97,
                         tex=roof_tex, normal=normal, normal_strength=0.4,
                         tex_repeat=4.0),
        "trim": material(f"{prefix}_trim", trim_col, 0.9),
        "floor": material(f"{prefix}_floor", (0.42, 0.42, 0.42), 0.96),
        "glass": material(f"{prefix}_glass", (0.10, 0.17, 0.22), 0.1,
                          metallic=0.35),
        "frame": material(f"{prefix}_frame", (0.16, 0.15, 0.14), 0.6,
                          metallic=0.3),
        "metal": material(f"{prefix}_metal", (0.35, 0.37, 0.39), 0.45,
                          metallic=0.8),
        "accent": material(f"{prefix}_accent", accent_col, 0.85),
        "interior": material(f"{prefix}_interior", (0.82, 0.78, 0.70), 0.95),
        "floor_wood": material(f"{prefix}_floor_wood", (0.46, 0.33, 0.21),
                               0.9),
        "lamp": material(f"{prefix}_lamp", (0.92, 0.82, 0.55), 0.5),
        "fmats": {
            "wood": material(f"{prefix}_furn_wood", (0.42, 0.29, 0.17), 0.85),
            "dark": material(f"{prefix}_furn_dark", (0.26, 0.19, 0.13), 0.85),
            "fabric": material(f"{prefix}_furn_fabric", (0.38, 0.44, 0.50),
                               0.95),
        },
    }


def _foundation(parts, w, d, m, front_gaps):
    """Ground slab (top y=0.12, door threshold) + plinth band with
    gaps at front openings so entries are never blocked."""
    gbox(parts, "floor_ground", (0, 0.06, 0), (w + 0.24, 0.12, d + 0.24),
         m["floor"])
    fz = d / 2 - WALL / 2
    edges = [-w / 2 - 0.08]
    for x0, x1 in sorted(front_gaps):
        edges += [x0, x1]
    edges.append(w / 2 + 0.08)
    for i in range(0, len(edges), 2):
        x0, x1 = edges[i], edges[i + 1]
        if x1 - x0 > 0.05:
            gbox(parts, f"plinth_front{i}", ((x0 + x1) / 2, 0.18, fz),
                 (x1 - x0, 0.36, 0.34), m["floor"])
    gbox(parts, "plinth_back", (0, 0.18, -fz), (w + 0.16, 0.36, 0.34),
         m["floor"])
    for s in (1, -1):
        gbox(parts, f"plinth_side{s}", (s * (w / 2 - WALL / 2), 0.18, 0),
             (0.34, 0.36, d), m["floor"])


def _sill(parts, name, axis, fixed, centre, y_bottom, w, m):
    """Exterior sill strip under a side/back opening (frame omitted
    there to save geometry; the opening itself is real)."""
    if axis == "x":
        gbox(parts, name, (centre, y_bottom - 0.04, fixed),
             (w + 0.24, 0.09, 0.46), m["trim"])
    else:
        gbox(parts, name, (fixed, y_bottom - 0.04, centre),
             (0.46, 0.09, w + 0.24), m["trim"])


def _flat_roof(parts, w, d, height, m, parapet=0.45):
    gbox(parts, "roof_slab", (0, height + 0.08, 0), (w + 0.3, 0.16, d + 0.3),
         m["roof"])
    for s in (1, -1):
        gbox(parts, f"parapet_x{s}", (s * (w / 2 + 0.05), height + parapet / 2,
                                      0), (0.18, parapet, d + 0.3), m["trim"])
        gbox(parts, f"parapet_z{s}", (0, height + parapet / 2,
                                      s * (d / 2 + 0.05)),
             (w + 0.3, parapet, 0.18), m["trim"])


def _lamps(parts, m, spots):
    for i, (lx, ly, lz) in enumerate(spots):
        parts.append(tapered(f"ceiling_lamp{i}", (lx, -lz, ly - 0.05),
                             (lx, -lz, ly), 0.18, 0.13, m["lamp"],
                             vertices=8))


def build_building_b():
    """1-storey house 7x5.5 m, pitched terracotta roof, porch."""
    m = _mats("house", (0.72, 0.64, 0.50), (0.45, 0.20, 0.12),
              (0.85, 0.80, 0.70), (0.16, 0.32, 0.26), 61)
    parts, add = [], None
    add = parts.append
    w, d, h = 7.0, 5.5, 3.1
    fz, bz, sx = d / 2 - WALL / 2, -d / 2 + WALL / 2, w / 2 - WALL / 2
    _foundation(parts, w, d, m, [(-0.55, 0.55)])
    gbox(parts, "floor_wood", (0, 0.11, 0), (w - 0.5, 0.02, d - 0.5),
         m["floor_wood"])
    # shell with real openings
    gwall(parts, "wall_front", "x", fz, -w / 2, w / 2, 0, h, WALL,
          [(-2.1, 1.3, 1.0, 2.4), (0.0, 1.1, 0.0, 2.35),
           (2.1, 1.3, 1.0, 2.4)], m["wall"])
    gwall(parts, "wall_back", "x", bz, -w / 2, w / 2, 0, h, WALL,
          [(-2.0, 1.2, 1.05, 2.35), (1.9, 1.2, 1.05, 2.35)], m["wall"])
    for s in (1, -1):
        gwall(parts, f"wall_side{s}", "z", s * sx, -d / 2, d / 2, 0, h, WALL,
              [(1.5, 0.9, 1.05, 2.35), (-0.6, 1.1, 1.05, 2.35)], m["wall"])
    for cx in (-2.1, 2.1):
        gframe(parts, f"win_front{cx}", "x", fz, cx, 1.7, 1.3, 1.4,
               m["frame"], sill_mat=m["trim"])
    gframe(parts, "door_frame", "x", fz, 0.0, 1.235, 1.1, 2.23, m["accent"],
           door=True)
    for cx in (-2.0, 1.9):
        _sill(parts, f"sill_back{cx}", "x", bz, cx, 1.05, 1.2, m)
    for s in (1, -1):
        _sill(parts, f"sill_side{s}a", "z", s * sx, 1.5, 1.05, 0.9, m)
        _sill(parts, f"sill_side{s}b", "z", s * sx, -0.6, 1.05, 1.1, m)
    # ceiling + beams
    gbox(parts, "ceiling", (0, 3.04, 0), (w - 0.5, 0.12, d - 0.5),
         m["interior"])
    for i, zz in enumerate((-1.4, 0.4)):
        gbox(parts, f"beam{i}", (-1.6, 2.9, zz), (3.8, 0.16, 0.18),
             m["fmats"]["dark"])
    # partition x=0.35, gap z=-0.9; stops short of front (door x=0)
    gwall(parts, "partition", "z", 0.35, -2.5, 1.8, 0.12, 2.98, 0.18,
          [(-0.9, 1.1, 0.12, 2.22)], m["interior"])
    gframe(parts, "gap_frame", "z", 0.35, -0.9, 1.17, 1.1, 2.1,
           m["fmats"]["dark"], door=True)
    # furniture (door -> gap route along x~0 kept clear)
    fm = m["fmats"]
    gfurniture(parts, "sofa", "sofa", -2.9, -0.4, 0.12, 0.7, 2.0, fm)
    gfurniture(parts, "table", "table", -1.7, -0.4, 0.12, 1.0, 0.9, fm)
    gfurniture(parts, "shelf_w", "shelf", -2.5, -2.28, 0.12, 1.6, 0.45, fm)
    gfurniture(parts, "crate_w", "crate", -2.9, 2.05, 0.12, 0.75, 0.75, fm)
    gfurniture(parts, "bed", "bed", 2.55, -1.65, 0.12, 1.35, 1.6, fm)
    gfurniture(parts, "desk", "desk", 2.4, 2.22, 0.12, 1.2, 0.55, fm)
    gfurniture(parts, "wardrobe", "wardrobe", 0.68, 1.55, 0.12, 0.48, 1.3,
               fm)
    _lamps(parts, m, [(-1.7, 2.95, -0.4), (1.9, 2.95, 0.2)])
    # exterior identity (Blender coords, front = -Y): pitched roof, porch
    hw, hd, rise = 3.85, 3.1, 1.7
    verts = [(-hw, -hd, h), (hw, -hd, h), (hw, hd, h), (-hw, hd, h),
             (-hw, 0, h + rise), (hw, 0, h + rise)]
    faces = [(0, 1, 5, 4), (3, 2, 5, 4), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
    add(custom_mesh("pitched_roof", verts, faces, m["roof"], smooth=False))
    add(box("ridge_cap", (0, 0, h + rise + 0.04), (7.8, 0.3, 0.1), m["trim"]))
    add(box("porch_roof", (0, -3.35, 2.62), (2.6, 1.4, 0.09), m["roof"],
            rot=(D(10), 0, 0)))
    for px in (-1.15, 1.15):
        add(tapered(f"porch_post_{px}", (px, -3.9, 0), (px, -3.9, 2.45),
                    0.06, 0.06, m["trim"], vertices=10))
    add(box("porch_slab", (0, -3.4, 0.07), (2.8, 1.6, 0.14), m["floor"]))
    add(box("chimney", (2.4, 0.9, h + 1.55), (0.55, 0.55, 1.5), m["accent"]))
    add(box("chimney_cap", (2.4, 0.9, h + 2.35), (0.7, 0.7, 0.12), m["trim"]))
    shrub = material("house_shrub", (0.14, 0.30, 0.13), 0.95)
    for cx in (-2.1, 2.1):
        add(box(f"planter_{cx}", (cx, -3.05, 0.62), (1.5, 0.35, 0.3),
                m["accent"]))
        add(sphere(f"shrub_{cx}", (cx, -3.05, 0.88), (0.7, 0.2, 0.22),
                   shrub, segments=12))
    return origin_to_zero(join_parts(parts, "building_b_mesh"))


def build_building_c():
    """3-storey block 8x7 m, flat roof, balconies, blue-grey plaster."""
    m = _mats("block", (0.46, 0.54, 0.60), (0.18, 0.18, 0.19),
              (0.80, 0.82, 0.82), (0.55, 0.22, 0.14), 71)
    parts = []
    add = parts.append
    w, d, fh, floors = 8.0, 7.0, 3.0, 3
    total = fh * floors
    fz, bz, sx = d / 2 - WALL / 2, -d / 2 + WALL / 2, w / 2 - WALL / 2
    _foundation(parts, w, d, m, [(-0.6, 0.6)])
    for f in range(floors):
        z0 = f * fh
        if f == 0:
            front = [(-2.6, 1.4, 1.0, 2.4), (0.0, 1.2, 0.0, 2.4),
                     (2.6, 1.4, 1.0, 2.4)]
        else:
            front = [(x, 1.4, z0 + 0.95, z0 + 2.45) for x in (-2.6, 0.0, 2.6)]
        gwall(parts, f"wall_front{f}", "x", fz, -w / 2, w / 2, z0, z0 + fh,
              WALL, front, m["wall"])
        gwall(parts, f"wall_back{f}", "x", bz, -w / 2, w / 2, z0, z0 + fh,
              WALL, [(-2.2, 1.3, z0 + 1.05, z0 + 2.35),
                     (1.5, 1.3, z0 + 1.05, z0 + 2.35)], m["wall"])
        for s in (1, -1):
            gwall(parts, f"wall_side{s}_{f}", "z", s * sx, -d / 2, d / 2,
                  z0, z0 + fh, WALL,
                  [(1.6, 1.1, z0 + 1.05, z0 + 2.35),
                   (-1.6, 1.1, z0 + 1.05, z0 + 2.35)], m["wall"])
            _sill(parts, f"sill_side{s}_{f}a", "z", s * sx, 1.6, z0 + 1.05,
                  1.1, m)
            _sill(parts, f"sill_side{s}_{f}b", "z", s * sx, -1.6, z0 + 1.05,
                  1.1, m)
        for cx in (-2.2, 1.5):
            _sill(parts, f"sill_back{f}_{cx}", "x", bz, cx, z0 + 1.05, 1.3, m)
        # front window frames (open, glassless)
        for cx, wd, yb, yt in front:
            if yb == 0.0:
                gframe(parts, "door_frame", "x", fz, cx, 1.26, wd, 2.28,
                       m["accent"], door=True)
            else:
                gframe(parts, f"win_front{f}_{cx}", "x", fz, cx,
                       (yb + yt) / 2, wd, yt - yb, m["frame"],
                       sill_mat=m["trim"])
        if f > 0:
            gbox(parts, f"floor_band{f}", (0, z0, d / 2 + 0.03),
                 (8.14, 0.18, 0.16), m["trim"])
            # balcony in front of centre window (Blender front = -Y)
            z_slab = z0 + 0.88
            add(box(f"balcony_slab_{f}", (0, -4.05, z_slab), (2.2, 1.15, 0.14),
                    m["floor"]))
            add(box(f"balcony_rail_{f}", (0, -4.58, z_slab + 0.95),
                    (2.2, 0.06, 0.06), m["metal"]))
            for i, bx in enumerate((-1.0, 0.0, 1.0)):
                add(box(f"balcony_post_{f}_{i}", (bx, -4.58, z_slab + 0.51),
                        (0.05, 0.05, 0.88), m["metal"]))
    # slabs: y3.12 opening over flight-1 lane; y6.12 over flight-2 lane
    gbox(parts, "slab1_main", (-0.55, 3.04, 0), (6.4, 0.16, 6.5),
         m["floor_wood"])
    gbox(parts, "slab1_landing_back", (3.2, 3.04, -2.925), (1.1, 0.16, 0.65),
         m["floor_wood"])
    gbox(parts, "slab1_front", (3.2, 3.04, 2.725), (1.1, 0.16, 1.05),
         m["floor_wood"])
    gbox(parts, "slab2_main", (-1.15, 6.04, 0), (5.2, 0.16, 6.5),
         m["floor_wood"])
    gbox(parts, "slab2_east", (3.15, 6.04, 0), (1.2, 0.16, 6.5),
         m["floor_wood"])
    gbox(parts, "slab2_back", (2.0, 6.04, -2.925), (1.1, 0.16, 0.65),
         m["floor_wood"])
    gbox(parts, "slab2_landing_front", (2.0, 6.04, 2.725), (1.1, 0.16, 1.05),
         m["floor_wood"])
    for f in range(floors):
        yb = f * fh + 0.12
        yt = (f + 1) * fh - 0.04 if f < 2 else total
        # partition x=0.35 gap z=-1.1; stops short of front wall
        gwall(parts, f"partition{f}", "z", 0.35, -3.25, 2.05, yb, yt, 0.18,
              [(-1.1, 1.1, yb, yb + 2.1)], m["interior"])
        gframe(parts, f"gap_frame{f}", "z", 0.35, -1.1, yb + 1.05, 1.1, 2.1,
               m["fmats"]["dark"], door=True)
        for i, zz in enumerate((-1.8, 0.6)):
            gbox(parts, f"beam{f}_{i}", (-1.7, yt - 0.08, zz),
                 (4.0, 0.16, 0.18), m["fmats"]["dark"])
    # stairs: flight 1 east lane front->back, flight 2 west-of-it lane
    gstair(parts, "stair1", 2.65, 3.75, 2.2, -2.6, 0.12, 3.12, 15,
           m["floor"], m["metal"], handrail_x=2.70)
    gstair(parts, "stair2", 1.45, 2.55, -2.6, 2.2, 3.12, 6.12, 15,
           m["floor"], m["metal"], handrail_x=2.50)
    gguard(parts, "guard_y3_between", "z", 2.60, -2.6, 2.2, 3.12, m["metal"])
    gguard(parts, "guard_y6_west", "z", 1.40, -2.6, 2.2, 6.12, m["metal"])
    gguard(parts, "guard_y6_between", "z", 2.60, -2.6, 2.2, 6.12, m["metal"])
    # furniture per floor (routes door/gap/stair/landings kept clear)
    fm = m["fmats"]
    gfurniture(parts, "counter_g", "counter", -2.3, 2.7, 0.12, 2.2, 0.6, fm)
    gfurniture(parts, "shelf_gw", "shelf", -3.5, -0.5, 0.12, 2.4, 0.45, fm,
               rot=True)
    gfurniture(parts, "crate_gw", "crate", -3.25, -2.8, 0.12, 0.85, 0.85, fm)
    gfurniture(parts, "table_g", "table", -1.6, -1.8, 0.12, 1.2, 0.9, fm)
    gfurniture(parts, "desk_ge", "desk", 1.55, -2.95, 0.12, 1.4, 0.55, fm)
    gfurniture(parts, "shelf_ge", "shelf", 0.68, 0.9, 0.12, 1.8, 0.45, fm,
               rot=True)
    gfurniture(parts, "crate_ge", "crate", 1.9, 2.85, 0.12, 0.75, 0.75, fm)
    gfurniture(parts, "bed_1", "bed", -3.0, -2.45, 3.12, 1.4, 1.5, fm)
    gfurniture(parts, "desk_1w", "desk", -2.6, 2.9, 3.12, 1.3, 0.55, fm)
    gfurniture(parts, "wardrobe_1", "wardrobe", -3.48, 0.6, 3.12, 0.5, 1.4,
               fm)
    gfurniture(parts, "crate_1e", "crate", 3.25, 2.75, 3.12, 0.8, 0.8, fm)
    gfurniture(parts, "shelf_1e", "shelf", 0.68, 1.7, 3.12, 1.2, 0.45, fm,
               rot=True)
    gfurniture(parts, "crate_under2", "crate", 2.0, 0.6, 3.12, 0.8, 0.8, fm)
    gfurniture(parts, "bed_2", "bed", -3.0, -2.45, 6.12, 1.4, 1.5, fm)
    gfurniture(parts, "desk_2w", "desk", -2.6, 2.9, 6.12, 1.3, 0.55, fm)
    gfurniture(parts, "shelf_2w", "shelf", -1.2, -3.0, 6.12, 1.8, 0.45, fm)
    gfurniture(parts, "desk_2e", "desk", 3.15, -2.9, 6.12, 1.0, 0.55, fm)
    gfurniture(parts, "shelf_2e", "shelf", 0.68, 1.0, 6.12, 1.8, 0.45, fm,
               rot=True)
    gfurniture(parts, "crate_2e", "crate", 3.2, 2.8, 6.12, 0.8, 0.8, fm)
    _lamps(parts, m, [(-1.9, 2.92, 0), (0.95, 2.92, 2.6), (-1.9, 5.92, 0),
                      (-1.9, 8.94, 0), (3.15, 8.94, 0)])
    _flat_roof(parts, w, d, total, m)
    # roof props (Blender coords)
    add(tapered("water_tank", (-2.7, 1.6, total + 0.16),
                (-2.7, 1.6, total + 1.3), 0.7, 0.7, m["frame"], vertices=16))
    add(sphere("tank_lid", (-2.7, 1.6, total + 1.33), (0.72, 0.72, 0.15),
               m["frame"], segments=16))
    for i, x in enumerate((1.6, 2.9)):
        add(box(f"ac_unit_{i}", (x, 2.2, total + 0.45), (1.0, 0.6, 0.6),
                m["metal"], bevel=0.03))
    add(tapered("antenna", (3.3, -2.6, total + 0.16),
                (3.3, -2.6, total + 2.4), 0.022, 0.01, m["metal"],
                vertices=8))
    for i, z in enumerate((1.6, 1.95, 2.3)):
        add(box(f"antenna_bar_{i}", (3.3, -2.6, total + z),
                (0.85 - i * 0.18, 0.03, 0.03), m["metal"]))
    gbox(parts, "door_step", (0, 0.03, 3.85), (1.8, 0.06, 0.7), m["floor"])
    return origin_to_zero(join_parts(parts, "building_c_mesh"))


def build_building_d():
    """Warehouse/shop 10x7 m, flat roof, roller shutter, loading dock."""
    m = _mats("warehouse", (0.55, 0.50, 0.44), (0.22, 0.21, 0.20),
              (0.72, 0.70, 0.66), (0.62, 0.30, 0.10), 81)
    parts = []
    add = parts.append
    w, d, h = 10.0, 7.0, 4.2
    fz, bz, sx = d / 2 - WALL / 2, -d / 2 + WALL / 2, w / 2 - WALL / 2
    _foundation(parts, w, d, m, [(-3.8, 0.6), (2.35, 3.45)])
    gwall(parts, "wall_front", "x", fz, -w / 2, w / 2, 0, h, WALL,
          [(-1.6, 4.4, 0.0, 3.3), (2.9, 1.1, 0.0, 2.35),
           (4.15, 1.0, 2.3, 3.4)], m["wall"])
    gwall(parts, "wall_back", "x", bz, -w / 2, w / 2, 0, h, WALL,
          [(-3.0, 1.2, 2.9, 3.9), (0.0, 1.2, 2.9, 3.9),
           (3.2, 1.2, 1.1, 2.4)], m["wall"])
    for s in (1, -1):
        gwall(parts, f"wall_side{s}", "z", s * sx, -d / 2, d / 2, 0, h, WALL,
              [(2.0, 1.2, 2.55, 3.45), (-0.2, 1.2, 2.55, 3.45),
               (-2.4, 1.2, 2.55, 3.45)], m["wall"])
        for cz in (2.0, -0.2, -2.4):
            _sill(parts, f"sill_side{s}_{cz}", "z", s * sx, cz, 2.55, 1.2, m)
    for cx, yb in ((-3.0, 2.9), (0.0, 2.9), (3.2, 1.1)):
        _sill(parts, f"sill_back{cx}", "x", bz, cx, yb, 1.2, m)
    gframe(parts, "door_frame", "x", fz, 2.9, 1.235, 1.1, 2.23, m["accent"],
           door=True)
    gframe(parts, "win_front", "x", fz, 4.15, 2.85, 1.0, 1.1, m["frame"],
           sill_mat=m["trim"])
    # roller shutter partially open: slats only above y=2.5, clear
    # entry height 2.44 m under the bottom bar
    for i, yc in enumerate((2.65, 2.92, 3.19)):
        gbox(parts, f"shutter_slat{i}", (-1.6, yc, 3.42), (4.4, 0.24, 0.06),
             m["metal"] if i % 2 == 0 else m["frame"])
    gbox(parts, "shutter_bottom_bar", (-1.6, 2.5, 3.42), (4.4, 0.12, 0.09),
         m["accent"])
    for gx in (-3.85, 0.65):
        gbox(parts, f"shutter_guide{gx}", (gx, 1.65, 3.45), (0.1, 3.3, 0.1),
             m["frame"])
    add(tapered("shutter_drum", (-3.8, -3.15, 3.38), (0.6, -3.15, 3.38),
                0.22, 0.22, m["metal"], vertices=12))
    # dock (top 0.42) + ramp + interior step down to floor 0.12
    gbox(parts, "dock", (-1.6, 0.21, 4.35), (5.6, 0.42, 1.7), m["floor"])
    add(box("dock_ramp", (-1.6, -5.55, 0.14), (3.2, 0.9, 0.1), m["floor"],
            rot=(D(-14), 0, 0)))
    gbox(parts, "shutter_step", (-1.6, 0.18, 3.22), (4.0, 0.12, 0.5),
         m["floor"])
    gbox(parts, "door_step", (2.9, 0.03, 3.85), (1.8, 0.06, 0.7), m["floor"])
    for bx in (-4.1, 0.9):
        add(tapered(f"bollard_{bx}", (bx, -4.9, 0), (bx, -4.9, 0.85),
                    0.09, 0.09, m["accent"], vertices=10))
    # sign band + vents (exterior identity, Blender front = -Y)
    add(box("sign_band", (-1.6, -3.62, 3.78), (5.4, 0.14, 0.62), m["accent"]))
    add(box("sign_stripe", (-1.6, -3.70, 3.78), (4.6, 0.04, 0.3), m["trim"]))
    for s in (1, -1):
        add(box(f"vent_{s}", (s * 5.06, 0.2, 1.6), (0.1, 1.1, 0.8),
                m["metal"]))
        for i in range(4):
            add(box(f"vent_slat_{s}_{i}", (s * 5.12, 0.2, 1.32 + i * 0.19),
                    (0.04, 1.0, 0.07), m["frame"]))
    # office partition x=1.4, gap z=-1.0
    gwall(parts, "partition_office", "z", 1.4, -3.25, 3.25, 0.12, h, 0.18,
          [(-1.0, 1.1, 0.12, 2.32)], m["interior"])
    gframe(parts, "gap_frame", "z", 1.4, -1.0, 1.22, 1.1, 2.2,
           m["fmats"]["dark"], door=True)
    # mezzanine slab top y=2.6 over back strip + posts + guard
    gbox(parts, "mezzanine", (-1.675, 2.52, -2.225), (6.15, 0.16, 2.05),
         m["floor_wood"])
    gbox(parts, "mezz_beam", (-1.675, 2.36, -1.28), (6.15, 0.16, 0.14),
         m["metal"])
    for px in (-3.5, -1.0, 1.2):
        gbox(parts, f"mezz_post{px}", (px, 1.28, -1.35), (0.14, 2.32, 0.14),
             m["metal"])
    gstair(parts, "stair_mezz", -4.75, -3.65, 0.8, -1.2, 0.12, 2.6, 12,
           m["floor"], m["metal"], handrail_x=-3.70)
    gguard(parts, "guard_mezz", "x", -1.2, -3.65, 1.4, 2.6, m["metal"])
    # furniture / cover
    fm = m["fmats"]
    gfurniture(parts, "shelf_under", "shelf", -2.5, -2.95, 0.12, 3.4, 0.55,
               fm)
    gfurniture(parts, "crate_under", "crate", 0.6, -2.8, 0.12, 0.85, 0.85,
               fm)
    gfurniture(parts, "rack", "shelf", 1.05, 1.6, 0.12, 2.2, 0.45, fm,
               rot=True)
    gfurniture(parts, "crate_west", "crate", -4.3, 2.85, 0.12, 0.75, 0.75,
               fm)
    gfurniture(parts, "workbench", "table", -1.8, 0.6, 0.12, 1.6, 0.9, fm)
    gfurniture(parts, "crate_mid", "crate", 0.2, -0.2, 0.12, 0.85, 0.85, fm)
    gfurniture(parts, "desk_office", "desk", 3.3, -2.9, 0.12, 1.5, 0.6, fm)
    gfurniture(parts, "shelf_office", "shelf", 4.5, -0.8, 0.12, 2.0, 0.45,
               fm, rot=True)
    gfurniture(parts, "cabinet_office", "wardrobe", 1.72, 2.45, 0.12, 0.46,
               1.3, fm)
    gfurniture(parts, "table_office", "table", 3.4, 0.9, 0.12, 1.1, 0.8, fm)
    gfurniture(parts, "crate_mezz", "crate", -4.05, -2.8, 2.6, 0.85, 0.85,
               fm)
    gfurniture(parts, "shelf_mezz", "shelf", -1.2, -3.0, 2.6, 2.6, 0.45, fm)
    gfurniture(parts, "desk_mezz", "desk", 0.8, -1.85, 2.6, 1.1, 0.55, fm)
    _lamps(parts, m, [(-2.0, 4.14, 0.5), (0.2, 4.14, -2.2), (3.2, 4.14, 0)])
    _flat_roof(parts, w, d, h, m, parapet=0.35)
    for x in (-3.0, 0.5):
        add(box(f"skylight_{x}", (x, 0.8, h + 0.42), (1.8, 1.2, 0.5),
                m["glass"], bevel=0.04))
    for x in (3.2, 4.3):
        add(tapered(f"exhaust_{x}", (x, -1.8, h + 0.16), (x, -1.8, h + 0.85),
                    0.32, 0.38, m["metal"], vertices=12))
    add(box("dock_crate_1", (3.9, -4.3, 0.45), (0.9, 0.9, 0.9), m["accent"],
            bevel=0.02))
    add(box("dock_crate_2", (3.85, -4.35, 1.32), (0.8, 0.8, 0.8), m["trim"],
            rot=(0, 0, D(14)), bevel=0.02))
    return origin_to_zero(join_parts(parts, "building_d_mesh"))
