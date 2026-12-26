"""Building variants B/C/D (variant A is building.py).

Convention (all variants here): origin at ground centre, front/door wall
on Blender -Y, which exports (export_yup) to door facing +Z in glTF space.
Wall thickness 0.25 m, recessed glass/door, low triangle counts, 128 px
procedural textures to keep the download small. Original scripted assets.
"""

import math

from common import (box, custom_mesh, join_parts, material, noise_texture,
                    normal_noise_texture, origin_to_zero, sphere, tapered)

D = math.radians
WALL = 0.25


class Builder:
    """Front wall = -Y. Openings are (cx, width, z_bottom, z_top)."""

    def __init__(self, w, depth, mats):
        self.w, self.d, self.m = w, depth, mats
        self.parts = []
        self.front_y = -depth / 2          # outer face of front wall
        self.wall_cy = -depth / 2 + WALL / 2

    def add(self, obj):
        self.parts.append(obj)
        return obj

    def shell(self, height, floors):
        """Back + side walls solid; front wall segmented around openings.
        floors: list of (z0, z1, [openings]) covering 0..height."""
        m = self.m
        self.add(box("wall_back", (0, self.d / 2 - WALL / 2, height / 2),
                     (self.w, WALL, height), m["wall"]))
        for s in (1, -1):
            self.add(box(f"wall_side_{s}", (s * (self.w / 2 - WALL / 2), 0, height / 2),
                         (WALL, self.d, height), m["wall"]))
        for z0, z1, openings in floors:
            spans = sorted((cx - wd / 2, cx + wd / 2) for cx, wd, _, _ in openings)
            edges = [-self.w / 2] + [v for span in spans for v in span] + [self.w / 2]
            for i in range(0, len(edges), 2):  # piers between openings
                x0, x1 = edges[i], edges[i + 1]
                if x1 - x0 > 0.01:
                    self.add(box(f"pier_{z0}_{i}", ((x0 + x1) / 2, self.wall_cy, (z0 + z1) / 2),
                                 (x1 - x0, WALL, z1 - z0), m["wall"]))
            for cx, wd, zb, zt in openings:
                if zb > z0 + 0.01:
                    self.add(box(f"sillwall_{cx}_{zb}", (cx, self.wall_cy, (z0 + zb) / 2),
                                 (wd, WALL, zb - z0), m["wall"]))
                if zt < z1 - 0.01:
                    self.add(box(f"lintel_{cx}_{zt}", (cx, self.wall_cy, (zt + z1) / 2),
                                 (wd, WALL, z1 - zt), m["wall"]))
        self.add(box("floor_ground", (0, 0, 0.06), (self.w - 0.1, self.d - 0.1, 0.12), m["floor"]))
        self.add(box("plinth", (0, 0, 0.18), (self.w + 0.16, self.d + 0.16, 0.36), m["floor"]))

    def window(self, cx, cz, w, h):
        """Recessed front window: reveal, glass set back, mullions, sill."""
        m, y = self.m, self.front_y
        self.add(box(f"win_reveal_{cx}_{cz}", (cx, y + 0.10, cz), (w + 0.12, 0.22, h + 0.12), m["trim"]))
        self.add(box(f"win_glass_{cx}_{cz}", (cx, y + 0.17, cz), (w, 0.04, h), m["glass"]))
        self.add(box(f"win_mull_v_{cx}_{cz}", (cx, y + 0.14, cz), (0.05, 0.05, h), m["frame"]))
        self.add(box(f"win_mull_h_{cx}_{cz}", (cx, y + 0.14, cz), (w, 0.05, 0.05), m["frame"]))
        self.add(box(f"win_sill_{cx}_{cz}", (cx, y - 0.04, cz - h / 2 - 0.05),
                     (w + 0.24, 0.22, 0.09), m["trim"]))

    def side_window(self, side, cy, cz, w=1.1, h=1.3):
        m = self.m
        x = side * (self.w / 2)
        self.add(box(f"side_reveal_{side}_{cy}_{cz}", (x - side * 0.10, cy, cz),
                     (0.22, w + 0.12, h + 0.12), m["trim"]))
        self.add(box(f"side_glass_{side}_{cy}_{cz}", (x - side * 0.17, cy, cz),
                     (0.04, w, h), m["glass"]))
        self.add(box(f"side_mull_{side}_{cy}_{cz}", (x - side * 0.14, cy, cz),
                     (0.05, 0.05, h), m["frame"]))

    def door(self, cx, w=1.05, h=2.3, mat_key="frame"):
        m, y = self.m, self.front_y
        self.add(box(f"door_reveal_{cx}", (cx, y + 0.11, h / 2 + 0.06), (w + 0.24, 0.24, h + 0.12), m["trim"]))
        self.add(box(f"door_{cx}", (cx, y + 0.20, h / 2 + 0.04), (w, 0.07, h), m[mat_key], bevel=0.015))
        self.add(box(f"door_glass_{cx}", (cx, y + 0.16, h * 0.72), (w * 0.55, 0.04, h * 0.34), m["glass"]))
        self.add(sphere(f"door_knob_{cx}", (cx + w / 2 - 0.13, y + 0.13, 1.05),
                        (0.04, 0.04, 0.04), m["metal"], segments=12))
        self.add(box(f"step_{cx}", (cx, y - 0.30, 0.09), (w + 0.7, 0.65, 0.18), m["floor"]))

    def flat_roof(self, height, parapet=0.45):
        m = self.m
        self.add(box("roof_slab", (0, 0, height + 0.08), (self.w + 0.3, self.d + 0.3, 0.16), m["roof"]))
        for s in (1, -1):
            self.add(box(f"parapet_x_{s}", (s * (self.w / 2 + 0.05), 0, height + parapet / 2),
                         (0.18, self.d + 0.3, parapet), m["trim"]))
            self.add(box(f"parapet_y_{s}", (0, s * (self.d / 2 + 0.05), height + parapet / 2),
                         (self.w + 0.3, 0.18, parapet), m["trim"]))

    def finish(self, name):
        return origin_to_zero(join_parts(self.parts, name))


def _mats(prefix, wall_base, roof_base, trim_col, accent_col, seed):
    wall_tex = noise_texture(f"{prefix}_wall", wall_base, 0.045, size=128, seed=seed, streaks=True)
    roof_tex = noise_texture(f"{prefix}_roof", roof_base, 0.04, size=128, seed=seed + 2)
    normal = normal_noise_texture(f"{prefix}_normal", size=128, strength=1.2, seed=seed + 4)
    return {
        "wall": material(f"{prefix}_wall_mat", (1, 1, 1), 0.94, tex=wall_tex,
                         normal=normal, normal_strength=0.35, tex_repeat=3.0),
        "roof": material(f"{prefix}_roof_mat", (1, 1, 1), 0.97, tex=roof_tex,
                         normal=normal, normal_strength=0.4, tex_repeat=4.0),
        "trim": material(f"{prefix}_trim", trim_col, 0.9),
        "floor": material(f"{prefix}_floor", (0.42, 0.42, 0.42), 0.96),
        "glass": material(f"{prefix}_glass", (0.10, 0.17, 0.22), 0.1, metallic=0.35),
        "frame": material(f"{prefix}_frame", (0.16, 0.15, 0.14), 0.6, metallic=0.3),
        "metal": material(f"{prefix}_metal", (0.35, 0.37, 0.39), 0.45, metallic=0.8),
        "accent": material(f"{prefix}_accent", accent_col, 0.85),
    }


def build_building_b():
    """1-storey house 7x5.5 m, pitched terracotta roof, porch."""
    m = _mats("house", (0.72, 0.64, 0.50), (0.45, 0.20, 0.12), (0.85, 0.80, 0.70), (0.16, 0.32, 0.26), 61)
    b = Builder(7.0, 5.5, m)
    h = 3.1
    b.shell(h, [(0, h, [(-2.1, 1.3, 1.0, 2.4), (0.0, 1.1, 0.0, 2.35), (2.1, 1.3, 1.0, 2.4)])])
    b.window(-2.1, 1.7, 1.3, 1.4)
    b.window(2.1, 1.7, 1.3, 1.4)
    b.door(0.0, mat_key="accent")
    for s in (1, -1):
        b.side_window(s, 0.6, 1.7)
        b.side_window(s, -1.5, 1.7, w=0.9)
    # pitched roof prism, ridge along X, overhangs all round
    hw, hd, rise = 3.85, 3.1, 1.7
    verts = [(-hw, -hd, h), (hw, -hd, h), (hw, hd, h), (-hw, hd, h),
             (-hw, 0, h + rise), (hw, 0, h + rise)]
    faces = [(0, 1, 5, 4), (3, 2, 5, 4), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
    b.add(custom_mesh("pitched_roof", verts, faces, m["roof"], smooth=False))
    b.add(box("ridge_cap", (0, 0, h + rise + 0.04), (7.8, 0.3, 0.1), m["trim"]))
    # porch: slab roof on two posts over the door
    b.add(box("porch_roof", (0, -3.35, 2.62), (2.6, 1.4, 0.09), m["roof"], rot=(D(10), 0, 0)))
    for sx in (-1.15, 1.15):
        b.add(tapered(f"porch_post_{sx}", (sx, -3.9, 0), (sx, -3.9, 2.45), 0.06, 0.06, m["trim"], vertices=10))
    b.add(box("porch_slab", (0, -3.4, 0.07), (2.8, 1.6, 0.14), m["floor"]))
    # chimney + planter boxes under front windows
    b.add(box("chimney", (2.4, 0.9, h + 1.55), (0.55, 0.55, 1.5), m["accent"]))
    b.add(box("chimney_cap", (2.4, 0.9, h + 2.35), (0.7, 0.7, 0.12), m["trim"]))
    for cx in (-2.1, 2.1):
        b.add(box(f"planter_{cx}", (cx, -2.95, 0.85), (1.5, 0.35, 0.3), m["accent"]))
        b.add(sphere(f"shrub_{cx}", (cx, -2.95, 1.12), (0.7, 0.2, 0.22),
                     material("house_shrub", (0.14, 0.30, 0.13), 0.95), segments=12))
    return b.finish("building_b_mesh")


def build_building_c():
    """3-storey block 8x7 m, flat roof, balconies, blue-grey plaster."""
    m = _mats("block", (0.46, 0.54, 0.60), (0.18, 0.18, 0.19), (0.80, 0.82, 0.82), (0.55, 0.22, 0.14), 71)
    b = Builder(8.0, 7.0, m)
    floor_h, floors = 3.0, 3
    total = floor_h * floors
    bands = []
    for f in range(floors):
        z0 = f * floor_h
        if f == 0:
            openings = [(-2.6, 1.4, z0 + 1.0, z0 + 2.4), (0.0, 1.2, z0, z0 + 2.4),
                        (2.6, 1.4, z0 + 1.0, z0 + 2.4)]
        else:
            openings = [(x, 1.4, z0 + 0.95, z0 + 2.45) for x in (-2.6, 0.0, 2.6)]
        bands.append((z0, z0 + floor_h, openings))
    b.shell(total, bands)
    b.door(0.0, w=1.15, h=2.35, mat_key="accent")
    for f in range(floors):
        zc = f * floor_h + 1.7
        for x in (-2.6, 2.6):
            b.window(x, zc, 1.4, 1.5)
        if f > 0:
            b.window(0.0, zc, 1.4, 1.5)
            # balcony slab + simple rail in front of centre window
            z_slab = f * floor_h + 0.88
            b.add(box(f"balcony_slab_{f}", (0, -4.05, z_slab), (2.2, 1.15, 0.14), m["floor"]))
            b.add(box(f"balcony_rail_{f}", (0, -4.58, z_slab + 0.95), (2.2, 0.06, 0.06), m["metal"]))
            for i in range(7):
                b.add(tapered(f"baluster_{f}_{i}", (-1.0 + i * 0.33, -4.58, z_slab + 0.07),
                              (-1.0 + i * 0.33, -4.58, z_slab + 0.95), 0.016, 0.016, m["metal"], vertices=6))
        if f > 0:
            b.add(box(f"floor_band_{f}", (0, -3.56, f * floor_h), (8.14, 0.16, 0.18), m["trim"]))
        for s in (1, -1):
            b.side_window(s, -1.6, zc)
            b.side_window(s, 1.6, zc)
    b.flat_roof(total)
    # roof props: water tank, AC units, antenna
    b.add(tapered("water_tank", (-2.7, 1.6, total + 0.16), (-2.7, 1.6, total + 1.3),
                  0.7, 0.7, m["frame"], vertices=16))
    b.add(sphere("tank_lid", (-2.7, 1.6, total + 1.33), (0.72, 0.72, 0.15), m["frame"], segments=16))
    for i, x in enumerate((1.6, 2.9)):
        b.add(box(f"ac_unit_{i}", (x, 2.2, total + 0.45), (1.0, 0.6, 0.6), m["metal"], bevel=0.03))
    b.add(tapered("antenna", (3.3, -2.6, total + 0.16), (3.3, -2.6, total + 2.4),
                  0.022, 0.01, m["metal"], vertices=8))
    for i, z in enumerate((1.6, 1.95, 2.3)):
        b.add(box(f"antenna_bar_{i}", (3.3, -2.6, total + z), (0.85 - i * 0.18, 0.03, 0.03), m["metal"]))
    return b.finish("building_c_mesh")


def build_building_d():
    """Warehouse/shop 10x7 m, flat roof, roller shutter, loading dock."""
    m = _mats("warehouse", (0.55, 0.50, 0.44), (0.22, 0.21, 0.20), (0.72, 0.70, 0.66), (0.62, 0.30, 0.10), 81)
    b = Builder(10.0, 7.0, m)
    h = 4.2
    b.shell(h, [(0, h, [(-1.6, 4.4, 0.0, 3.3), (2.9, 1.1, 0.0, 2.35), (4.15, 1.0, 2.3, 3.4)])])
    # roller shutter: recessed frame + horizontal slats
    b.add(box("shutter_reveal", (-1.6, -3.38, 1.68), (4.7, 0.26, 3.36), m["trim"]))
    for i in range(9):
        b.add(box(f"shutter_slat_{i}", (-1.6, -3.30, 0.22 + i * 0.36), (4.4, 0.06, 0.30),
                  m["metal"] if i % 2 == 0 else m["frame"]))
    b.add(box("shutter_bottom_bar", (-1.6, -3.28, 0.10), (4.4, 0.09, 0.2), m["accent"]))
    b.door(2.9, mat_key="accent")
    b.window(4.15, 2.85, 1.0, 1.1)
    # sign band + dock + bollards
    b.add(box("sign_band", (-1.6, -3.62, 3.78), (5.4, 0.14, 0.62), m["accent"]))
    b.add(box("sign_stripe", (-1.6, -3.70, 3.78), (4.6, 0.04, 0.3), m["trim"]))
    b.add(box("dock", (-1.6, -4.35, 0.30), (5.6, 1.7, 0.6), m["floor"]))
    b.add(box("dock_ramp", (-1.6, -5.55, 0.20), (3.2, 0.9, 0.1), m["floor"], rot=(D(-18), 0, 0)))
    for x in (-4.1, 0.9):
        b.add(tapered(f"bollard_{x}", (x, -4.9, 0), (x, -4.9, 0.85), 0.09, 0.09, m["accent"], vertices=12))
    # high side windows + vents
    for s in (1, -1):
        for cy in (-2.0, 0.2, 2.4):
            b.side_window(s, cy, 3.0, w=1.2, h=0.9)
        b.add(box(f"vent_{s}", (s * 5.06, 0.2, 1.6), (0.1, 1.1, 0.8), m["metal"]))
        for i in range(4):
            b.add(box(f"vent_slat_{s}_{i}", (s * 5.12, 0.2, 1.32 + i * 0.19),
                      (0.04, 1.0, 0.07), m["frame"]))
    b.flat_roof(h, parapet=0.35)
    # roof: skylight boxes + exhaust fans
    for x in (-3.0, 0.5):
        b.add(box(f"skylight_{x}", (x, 0.8, h + 0.42), (1.8, 1.2, 0.5), m["glass"], bevel=0.04))
    for x in (3.2, 4.3):
        b.add(tapered(f"exhaust_{x}", (x, -1.8, h + 0.16), (x, -1.8, h + 0.85),
                      0.32, 0.38, m["metal"], vertices=14))
    # crates stacked by the dock (static dressing)
    b.add(box("dock_crate_1", (3.9, -4.3, 0.45), (0.9, 0.9, 0.9), m["accent"], bevel=0.02))
    b.add(box("dock_crate_2", (3.85, -4.35, 1.32), (0.8, 0.8, 0.8), m["trim"],
              rot=(0, 0, D(14)), bevel=0.02))
    return b.finish("building_d_mesh")
