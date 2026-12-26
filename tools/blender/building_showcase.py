"""Gate C showcase building: two-storey ENTERABLE shop-house for Pochinki.

Run headless (regenerates the GLB + showcase_* textures from this file alone):

    blender --background --factory-startup \
        --python tools/blender/building_showcase.py

Conventions (same as buildings.py): authored in Blender metres, origin at
ground centre of the 10 m x 8 m footprint, front/door wall on Blender -Y,
which exports (export_yup) to door facing +Z in glTF space.
Blender (x, y, z) -> glTF (x, z, -y).  All layout numbers below are Blender
unless marked glTF.

Layout (axis-aligned, wall thickness 0.25 m, floor-to-floor 3.0 m):
  footprint      x -5.00..5.00, y -4.00..4.00; walls z 0..6.15
  ground walk    z 0.15 (slab 0..0.15); upper walk z 3.15 (slab 2.85..3.15);
                 ceiling slab 5.85..6.15, roof slab 6.15..6.33, parapet ..6.85
  partition      x 0.25..0.45 both floors, doorway gap y 0.60..1.60
                 (ground z 0.15..2.35, upper z 3.15..5.35)
  west rooms     shop (ground) / living-bedroom (upper), x -4.75..0.25
  east rooms     storage + stair hall (ground) / bedroom (upper), x 0.45..4.75
  front door     x -4.00..-2.80, z 0.15..2.45, leaf open inward (no blocker)
  balcony door   x -3.75..-2.65, z 3.15..5.45, leaf flat on exterior wall;
                 balcony slab x -4.85..-1.70, y -5.15..-3.95, top z 3.15
  stairs         straight flight x 3.55..4.65 (1.10 wide), 15 risers x 0.20,
                 treads 0.3687 deep, foot y -2.90 (z 0.15) -> top y 2.63
                 (z 3.15); upper-slab opening x 3.45..4.75, y -1.60..3.75,
                 guarded on x=3.45 for y -1.60..2.35, exit gap y 2.35..3.75
Original scripted asset, stylized, no copied geometry/textures.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

from common import (MODELS_DIR, TEXTURES_DIR, box, clean_scene, export_glb,  # noqa: E402
                    join_parts, material, noise_texture, normal_noise_texture,
                    origin_to_zero, sign_texture, sphere, tapered)

D = math.radians
PARTS = []


# ------------------------------------------------------------------ helpers

def B(name, x0, x1, y0, y1, z0, z1, mat, bevel=0.0, rot=(0, 0, 0)):
    """Axis-aligned box from bounds (the layout language of this file)."""
    obj = box(name, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
              (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), mat,
              bevel=bevel, rot=rot)
    PARTS.append(obj)
    return obj


def add(obj):
    PARTS.append(obj)
    return obj


def wall_x(name, yc, thick, x0, x1, z0, z1, openings, mat):
    """Wall running along X at y=yc. Openings: (cx, width, z_bot, z_top)."""
    spans = sorted((cx - w / 2, cx + w / 2) for cx, w, _, _ in openings)
    edges = [x0] + [v for s in spans for v in s] + [x1]
    for i in range(0, len(edges), 2):
        if edges[i + 1] - edges[i] > 0.01:
            B(f"{name}_pier{i}", edges[i], edges[i + 1],
              yc - thick / 2, yc + thick / 2, z0, z1, mat)
    for cx, w, zb, zt in openings:
        if zb > z0 + 0.01:
            B(f"{name}_sill{cx}", cx - w / 2, cx + w / 2,
              yc - thick / 2, yc + thick / 2, z0, zb, mat)
        if zt < z1 - 0.01:
            B(f"{name}_lintel{cx}", cx - w / 2, cx + w / 2,
              yc - thick / 2, yc + thick / 2, zt, z1, mat)


def wall_y(name, xc, thick, y0, y1, z0, z1, openings, mat):
    """Wall running along Y at x=xc. Openings: (cy, width, z_bot, z_top)."""
    spans = sorted((cy - w / 2, cy + w / 2) for cy, w, _, _ in openings)
    edges = [y0] + [v for s in spans for v in s] + [y1]
    for i in range(0, len(edges), 2):
        if edges[i + 1] - edges[i] > 0.01:
            B(f"{name}_pier{i}", xc - thick / 2, xc + thick / 2,
              edges[i], edges[i + 1], z0, z1, mat)
    for cy, w, zb, zt in openings:
        if zb > z0 + 0.01:
            B(f"{name}_sill{cy}", xc - thick / 2, xc + thick / 2,
              cy - w / 2, cy + w / 2, z0, zb, mat)
        if zt < z1 - 0.01:
            B(f"{name}_lintel{cy}", xc - thick / 2, xc + thick / 2,
              cy - w / 2, cy + w / 2, zt, z1, mat)


def patterned_texture(name, size, fn):
    """Small procedural albedo from a per-pixel function fn(x, y)->(r,g,b)
    in linear space; saved under assets/textures/<name>.png and packed."""
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, width=size, height=size, alpha=True)
    px = [0.0] * (size * size * 4)
    for y in range(size):
        for x in range(size):
            r, g, b = fn(x, y)
            i = (y * size + x) * 4
            px[i], px[i + 1], px[i + 2], px[i + 3] = (
                r ** 0.4545, g ** 0.4545, b ** 0.4545, 1.0)
    img.pixels = px
    os.makedirs(TEXTURES_DIR, exist_ok=True)
    img.filepath_raw = os.path.join(TEXTURES_DIR, name + ".png")
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


# ---------------------------------------------------------------- materials

def make_mats():
    ext_tex = noise_texture("showcase_wall_ext", (0.60, 0.45, 0.29), 0.045,
                            size=128, seed=91, streaks=True)
    roof_tex = noise_texture("showcase_roof", (0.23, 0.22, 0.21), 0.04,
                             size=128, seed=93)
    conc_tex = noise_texture("showcase_floor_concrete", (0.45, 0.45, 0.44),
                             0.05, size=128, seed=95)
    normal = normal_noise_texture("showcase_normal", size=128, strength=1.2,
                                  seed=97)
    checker = patterned_texture(
        "showcase_floor_shop", 128,
        lambda x, y: (0.10, 0.32, 0.30) if (x // 32 + y // 32) % 2
        else (0.82, 0.78, 0.68))
    wood = patterned_texture(
        "showcase_floor_wood", 128,
        lambda x, y: (0.42 + 0.05 * ((y // 16) % 3), 0.27, 0.15)
        if y % 16 else (0.25, 0.16, 0.09))
    stripes = patterned_texture(
        "showcase_awning", 128,
        lambda x, y: (0.62, 0.16, 0.12) if (x // 16) % 2
        else (0.88, 0.84, 0.74))
    sign = sign_texture("showcase_sign", (0.08, 0.30, 0.28), (0.95, 0.85, 0.55),
                        size=256)

    glass = material("showcase_glass", (0.62, 0.76, 0.80), 0.05, metallic=0.1)
    bsdf = glass.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Alpha"].default_value = 0.30
    glass.diffuse_color = (0.62, 0.76, 0.80, 0.30)
    for key in ("Emission Color", "Emission"):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = (0.30, 0.42, 0.48, 1.0)
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 0.35
    try:
        glass.surface_render_method = "BLENDED"
    except Exception:
        pass

    bulb = material("showcase_bulb", (1.0, 0.85, 0.55), 0.4)
    b = bulb.node_tree.nodes["Principled BSDF"]
    for key in ("Emission Color", "Emission"):
        if key in b.inputs:
            b.inputs[key].default_value = (1.0, 0.75, 0.4, 1.0)
    if "Emission Strength" in b.inputs:
        b.inputs["Emission Strength"].default_value = 2.0

    return {
        "ext": material("showcase_ext_mat", (1, 1, 1), 0.94, tex=ext_tex,
                        normal=normal, normal_strength=0.35, tex_repeat=3.0),
        "roof": material("showcase_roof_mat", (1, 1, 1), 0.97, tex=roof_tex,
                         normal=normal, normal_strength=0.4, tex_repeat=4.0),
        "shop_floor": material("showcase_shop_floor_mat", (1, 1, 1), 0.7,
                               tex=checker, tex_repeat=5.0),
        "conc_floor": material("showcase_conc_floor_mat", (1, 1, 1), 0.96,
                               tex=conc_tex, tex_repeat=3.0),
        "wood_floor": material("showcase_wood_floor_mat", (1, 1, 1), 0.8,
                               tex=wood, tex_repeat=4.0),
        "awning": material("showcase_awning_mat", (1, 1, 1), 0.9,
                           tex=stripes, tex_repeat=3.0),
        "sign": material("showcase_sign_mat", (1, 1, 1), 0.85, tex=sign),
        "cream": material("showcase_in_cream", (0.87, 0.80, 0.66), 0.95),
        "sage": material("showcase_in_sage", (0.58, 0.66, 0.55), 0.95),
        "blue": material("showcase_in_blue", (0.48, 0.58, 0.68), 0.95),
        "terra": material("showcase_in_terra", (0.78, 0.58, 0.44), 0.95),
        "ceiling": material("showcase_ceiling", (0.90, 0.88, 0.82), 0.97),
        "trim": material("showcase_trim", (0.92, 0.88, 0.78), 0.9),
        "accent": material("showcase_accent_teal", (0.08, 0.34, 0.32), 0.8),
        "red": material("showcase_accent_red", (0.60, 0.16, 0.12), 0.85),
        "mustard": material("showcase_accent_mustard", (0.80, 0.58, 0.16), 0.85),
        "frame": material("showcase_frame", (0.28, 0.25, 0.21), 0.6, metallic=0.3),
        "metal": material("showcase_metal", (0.38, 0.40, 0.42), 0.45, metallic=0.8),
        "wood_dark": material("showcase_wood_dark", (0.32, 0.20, 0.11), 0.85),
        "wood_light": material("showcase_wood_light", (0.55, 0.38, 0.22), 0.85),
        "fabric": material("showcase_fabric", (0.30, 0.38, 0.48), 0.98),
        "fabric2": material("showcase_fabric2", (0.55, 0.30, 0.26), 0.98),
        "bedding": material("showcase_bedding", (0.85, 0.82, 0.74), 0.98),
        "glass": glass,
        "bulb": bulb,
    }


# ------------------------------------------------------- window/door dressing

def window(m, axis, fixed, centre, w, zb, zt, outward):
    """Recessed framed glass in an existing wall opening.
    axis 'x': wall runs along X at y=fixed; axis 'y': along Y at x=fixed.
    outward: sign of the exterior normal along the fixed axis."""
    glass_c = fixed - outward * 0.055          # glass set back from outer face
    sill_c = fixed + outward * 0.16
    cz = (zb + zt) / 2

    def put(name, along0, along1, fix0, fix1, z0, z1, mat):
        if axis == "x":
            B(name, along0, along1, fix0, fix1, z0, z1, mat)
        else:
            B(name, fix0, fix1, along0, along1, z0, z1, mat)

    put("win_glass", centre - w / 2 + 0.03, centre + w / 2 - 0.03,
        glass_c - 0.02, glass_c + 0.02, zb + 0.03, zt - 0.03, m["glass"])
    for s in (-1, 1):  # side frames
        put("win_frame_v", centre + s * w / 2 - 0.035, centre + s * w / 2 + 0.035,
            glass_c - 0.06, glass_c + 0.06, zb, zt, m["frame"])
    for zc in (zb + 0.035, zt - 0.035):  # head / sill frames
        put("win_frame_h", centre - w / 2, centre + w / 2,
            glass_c - 0.06, glass_c + 0.06, zc - 0.035, zc + 0.035, m["frame"])
    put("win_mull_v", centre - 0.025, centre + 0.025,
        glass_c - 0.035, glass_c + 0.035, zb, zt, m["frame"])
    put("win_mull_h", centre - w / 2, centre + w / 2,
        glass_c - 0.035, glass_c + 0.035, cz - 0.025, cz + 0.025, m["frame"])
    put("win_sill", centre - w / 2 - 0.10, centre + w / 2 + 0.10,
        sill_c - 0.11, sill_c + 0.11, zb - 0.09, zb, m["trim"])


def door_trim(m, axis, fixed, centre, w, zb, zt, mat_key="accent"):
    """Trim border around a doorway opening (no leaf, stays walkable)."""
    def put(name, along0, along1, fix0, fix1, z0, z1):
        if axis == "x":
            B(name, along0, along1, fix0, fix1, z0, z1, m[mat_key])
        else:
            B(name, fix0, fix1, along0, along1, z0, z1, m[mat_key])

    for s in (-1, 1):
        put("door_trim_v", centre + s * w / 2 - 0.05, centre + s * w / 2 + 0.05,
            fixed - 0.16, fixed + 0.16, zb, zt)
    put("door_trim_h", centre - w / 2 - 0.05, centre + w / 2 + 0.05,
        fixed - 0.16, fixed + 0.16, zt - 0.02, zt + 0.08)


def rail(m, p1, p2, zbase, height=0.90):
    """Guard railing along a straight horizontal run (posts + 2 rails)."""
    x1, y1 = p1
    x2, y2 = p2
    length = math.hypot(x2 - x1, y2 - y1)
    n = max(2, int(length / 0.85) + 1)
    for i in range(n + 1):
        t = i / n
        x, y = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        add(tapered("rail_post", (x, y, zbase), (x, y, zbase + height),
                    0.028, 0.028, m["frame"], vertices=8))
    for h in (height, height * 0.55):
        add(tapered("rail_bar", (x1, y1, zbase + h), (x2, y2, zbase + h),
                    0.032, 0.032, m["wood_dark"], vertices=8))


# ---------------------------------------------------------------- furniture

def crate(m, x0, y0, z0, s=0.8, mat_key="wood_light"):
    B("crate", x0, x0 + s, y0, y0 + s, z0, z0 + s, m[mat_key], bevel=0.02)
    B("crate_band", x0 - 0.01, x0 + s + 0.01, y0 + s / 2 - 0.07,
      y0 + s / 2 + 0.07, z0 + s / 2 - 0.07, z0 + s / 2 + 0.07, m["wood_dark"])


def table(m, x0, x1, y0, y1, zfloor, top_z, mat_key="wood_dark"):
    B("table_top", x0, x1, y0, y1, top_z - 0.06, top_z, m[mat_key], bevel=0.015)
    for x in (x0 + 0.07, x1 - 0.07):
        for y in (y0 + 0.07, y1 - 0.07):
            B("table_leg", x - 0.035, x + 0.035, y - 0.035, y + 0.035,
              zfloor, top_z - 0.06, m["frame"])


def shelf_unit(m, x0, x1, y0, y1, zfloor, height, goods=True):
    """Open shelving against a wall; goods boxes on 3 levels."""
    depth_axis_x = (x1 - x0) < (y1 - y0)
    for z in (zfloor + 0.04, zfloor + height * 0.38,
              zfloor + height * 0.70, zfloor + height - 0.04):
        B("shelf_board", x0, x1, y0, y1, z - 0.025, z + 0.025, m["wood_dark"])
    for fx in (x0 + 0.03, x1 - 0.03):
        for fy in (y0 + 0.03, y1 - 0.03):
            B("shelf_upright", fx - 0.03, fx + 0.03, fy - 0.03, fy + 0.03,
              zfloor, zfloor + height, m["frame"])
    if goods:
        keys = ("accent", "mustard", "red", "fabric", "bedding")
        span = (y1 - y0) if depth_axis_x else (x1 - x0)
        n = max(2, int(span / 0.42))
        for lvl, z in enumerate((zfloor + 0.07, zfloor + height * 0.41,
                                 zfloor + height * 0.73)):
            for i in range(n):
                if (i + lvl) % 4 == 3:
                    continue
                t0 = (i + 0.12) / n
                t1 = (i + 0.82) / n
                h = 0.26 + 0.05 * ((i * 7 + lvl * 3) % 3)
                if depth_axis_x:
                    B("goods", x0 + 0.05, x1 - 0.05, y0 + span * t0,
                      y0 + span * t1, z, z + h, m[keys[(i + lvl) % len(keys)]])
                else:
                    B("goods", x0 + span * t0, x0 + span * t1, y0 + 0.05,
                      y1 - 0.05, z, z + h, m[keys[(i + lvl) % len(keys)]])


def bed(m, x0, x1, y0, y1, zfloor, head_at_max_y=True):
    B("bed_base", x0, x1, y0, y1, zfloor, zfloor + 0.32, m["wood_dark"],
      bevel=0.02)
    B("bed_mattress", x0 + 0.05, x1 - 0.05, y0 + 0.05, y1 - 0.05,
      zfloor + 0.32, zfloor + 0.50, m["bedding"], bevel=0.04)
    B("bed_blanket", x0 + 0.05, x1 - 0.05,
      y0 + 0.05 if head_at_max_y else y0 + (y1 - y0) * 0.45,
      y1 - (y1 - y0) * 0.45 if head_at_max_y else y1 - 0.05,
      zfloor + 0.50, zfloor + 0.57, m["fabric2"], bevel=0.03)
    hy0, hy1 = (y1 - 0.42, y1 - 0.08) if head_at_max_y else (y0 + 0.08, y0 + 0.42)
    B("bed_pillow", x0 + 0.18, x1 - 0.18, hy0, hy1,
      zfloor + 0.50, zfloor + 0.62, m["trim"], bevel=0.05)
    B("bed_headboard", x0, x1, y1 - 0.07 if head_at_max_y else y0,
      y1 if head_at_max_y else y0 + 0.07, zfloor, zfloor + 0.95,
      m["wood_dark"])


def sofa(m, x0, x1, y0, y1, zfloor):
    B("sofa_base", x0, x1, y0, y1, zfloor + 0.12, zfloor + 0.45,
      m["fabric"], bevel=0.05)
    B("sofa_back", x0, x1, y0, y0 + 0.22, zfloor + 0.45, zfloor + 0.85,
      m["fabric"], bevel=0.05)
    for x in (x0, x1 - 0.22):
        B("sofa_arm", x, x + 0.22, y0, y1, zfloor + 0.45, zfloor + 0.68,
          m["fabric"], bevel=0.05)
    mid = (x0 + x1) / 2
    for cx0, cx1 in ((x0 + 0.24, mid - 0.03), (mid + 0.03, x1 - 0.24)):
        B("sofa_cushion", cx0, cx1, y0 + 0.24, y1 - 0.04,
          zfloor + 0.45, zfloor + 0.56, m["fabric2"], bevel=0.04)


def pendant(m, x, y, zceil):
    add(tapered("lamp_cord", (x, y, zceil), (x, y, zceil - 0.45),
                0.012, 0.012, m["frame"], vertices=6))
    add(tapered("lamp_shade", (x, y, zceil - 0.62), (x, y, zceil - 0.42),
                0.20, 0.07, m["accent"], vertices=14))
    add(sphere("lamp_bulb", (x, y, zceil - 0.66), (0.05, 0.05, 0.05),
               m["bulb"], segments=10))


# -------------------------------------------------------------------- build

# Opening schedules (centre, width, z_bot, z_top), shared by shell + lining.
FRONT_OPEN = [(-3.40, 1.20, 0.15, 2.45),   # front door
              (-0.90, 2.20, 0.75, 2.55),   # shop window
              (2.60, 1.60, 1.00, 2.50),    # storage window
              (-3.20, 1.10, 3.15, 5.45),   # balcony door
              (-0.70, 1.80, 4.00, 5.60),   # upper west window
              (2.60, 1.60, 4.00, 5.60)]    # upper east window
BACK_OPEN = [(-2.50, 1.20, 1.10, 2.50), (1.80, 1.20, 1.10, 2.50),
             (-2.50, 1.40, 4.00, 5.60), (1.80, 1.40, 4.00, 5.60),
             (4.10, 0.80, 4.20, 5.60)]
WEST_OPEN = [(0.50, 1.20, 1.10, 2.50), (-2.40, 1.00, 4.00, 5.60),
             (0.50, 1.40, 4.00, 5.60)]
EAST_OPEN = [(-1.80, 1.20, 1.10, 2.50), (-1.80, 1.20, 4.00, 5.60),
             (1.80, 1.00, 4.30, 5.70)]


def build_showcase():
    m = make_mats()
    ext = m["ext"]

    # ---- floor slabs (first part unrotated: join origin maths) ----
    B("floor_shop", -4.75, 0.25, -3.75, 3.75, 0.0, 0.15, m["shop_floor"])
    B("floor_storage", 0.25, 4.75, -3.75, 3.75, 0.0, 0.15, m["conc_floor"])
    # upper slab: west (wood) / east (wood) with stair opening x>3.45, y>-1.60
    B("slab_upper_west", -4.75, 0.25, -3.75, 3.75, 2.85, 3.15, m["wood_floor"])
    B("slab_upper_east", 0.25, 3.45, -3.75, 3.75, 2.85, 3.15, m["wood_floor"])
    B("slab_upper_strip", 3.45, 4.75, -3.75, -1.60, 2.85, 3.15, m["wood_floor"])
    B("slab_edge_trim", 3.40, 3.50, -1.60, 3.75, 2.85, 3.15, m["wood_dark"])
    B("ceiling_slab", -4.75, 4.75, -3.75, 3.75, 5.85, 6.15, m["ceiling"])
    # ceiling beams (headroom under beams: 2.53 m ground / 2.53 m upper)
    for y in (-2.4, 0.0, 2.4):
        B("beam_ground", -4.75, 0.25, y - 0.09, y + 0.09, 2.68, 2.85,
          m["wood_dark"])
        B("beam_upper", -4.75, 3.45, y - 0.09, y + 0.09, 5.68, 5.85,
          m["wood_dark"])

    # ---- outer shell, 0.25 m walls, real openings ----
    wall_x("wall_front", -3.875, 0.25, -5.0, 5.0, 0.0, 6.15, FRONT_OPEN, ext)
    wall_x("wall_back", 3.875, 0.25, -5.0, 5.0, 0.0, 6.15, BACK_OPEN, ext)
    wall_y("wall_west", -4.875, 0.25, -3.75, 3.75, 0.0, 6.15, WEST_OPEN, ext)
    wall_y("wall_east", 4.875, 0.25, -3.75, 3.75, 0.0, 6.15, EAST_OPEN, ext)

    # ---- interior lining panels (0.04) -> per-room wall colours ----
    def lining_x(name, yc, x0, x1, z0, z1, openings, mat):
        wall_x(name, yc, 0.04, x0, x1, z0, z1,
               [(c, w + 0.04, max(z0, zb - 0.02), zt + 0.02)
                for c, w, zb, zt in openings], mat)

    def lining_y(name, xc, y0, y1, z0, z1, openings, mat):
        wall_y(name, xc, 0.04, y0, y1, z0, z1,
               [(c, w + 0.04, max(z0, zb - 0.02), zt + 0.02)
                for c, w, zb, zt in openings], mat)

    # front lining y -3.75..-3.71, back y 3.71..3.75
    lining_x("lin_front_gw", -3.73, -4.75, 0.25, 0.15, 2.85,
             FRONT_OPEN[:2], m["cream"])
    lining_x("lin_front_ge", -3.73, 0.45, 4.75, 0.15, 2.85,
             [FRONT_OPEN[2]], m["sage"])
    lining_x("lin_front_uw", -3.73, -4.75, 0.25, 3.15, 5.85,
             FRONT_OPEN[3:5], m["blue"])
    lining_x("lin_front_ue", -3.73, 0.45, 4.75, 3.15, 5.85,
             [FRONT_OPEN[5]], m["terra"])
    lining_x("lin_back_gw", 3.73, -4.75, 0.25, 0.15, 2.85,
             [BACK_OPEN[0]], m["cream"])
    lining_x("lin_back_ge", 3.73, 0.45, 4.75, 0.15, 2.85,
             [BACK_OPEN[1]], m["sage"])
    lining_x("lin_back_uw", 3.73, -4.75, 0.25, 3.15, 5.85,
             [BACK_OPEN[2]], m["blue"])
    lining_x("lin_back_ue", 3.73, 0.45, 4.75, 3.15, 5.85,
             BACK_OPEN[3:], m["terra"])
    lining_y("lin_west_g", -4.73, -3.75, 3.75, 0.15, 2.85,
             [WEST_OPEN[0]], m["cream"])
    lining_y("lin_west_u", -4.73, -3.75, 3.75, 3.15, 5.85,
             WEST_OPEN[1:], m["blue"])
    lining_y("lin_east_g", 4.73, -3.75, 3.75, 0.15, 2.85,
             [EAST_OPEN[0]], m["sage"])
    lining_y("lin_east_u", 4.73, -3.75, 3.75, 3.15, 5.85,
             EAST_OPEN[1:], m["terra"])

    # ---- partition x 0.25..0.45, doorway gap y 0.60..1.60 both floors ----
    part_open_g = [(1.10, 1.00, 0.15, 2.35)]
    part_open_u = [(1.10, 1.00, 3.15, 5.35)]
    wall_y("partition_g", 0.35, 0.20, -3.75, 3.75, 0.15, 2.85,
           part_open_g, m["ceiling"])
    wall_y("partition_u", 0.35, 0.20, -3.75, 3.75, 3.15, 5.85,
           part_open_u, m["ceiling"])
    lining_y("lin_part_gw", 0.235, -3.75, 3.75, 0.15, 2.85, part_open_g,
             m["cream"])
    lining_y("lin_part_ge", 0.465, -3.75, 3.75, 0.15, 2.85, part_open_g,
             m["sage"])
    lining_y("lin_part_uw", 0.235, -3.75, 3.75, 3.15, 5.85, part_open_u,
             m["blue"])
    lining_y("lin_part_ue", 0.465, -3.75, 3.75, 3.15, 5.85, part_open_u,
             m["terra"])
    door_trim(m, "y", 0.35, 1.10, 1.00, 0.15, 2.35, "wood_dark")
    door_trim(m, "y", 0.35, 1.10, 1.00, 3.15, 5.35, "wood_dark")

    # ---- windows (glass recessed, framed) + door trims ----
    for c, w, zb, zt in FRONT_OPEN[1:3] + FRONT_OPEN[4:]:
        window(m, "x", -3.875, c, w, zb, zt, -1)
    for c, w, zb, zt in BACK_OPEN:
        window(m, "x", 3.875, c, w, zb, zt, 1)
    for c, w, zb, zt in WEST_OPEN:
        window(m, "y", -4.875, c, w, zb, zt, -1)
    for c, w, zb, zt in EAST_OPEN:
        window(m, "y", 4.875, c, w, zb, zt, 1)
    door_trim(m, "x", -3.875, -3.40, 1.20, 0.15, 2.45)
    door_trim(m, "x", -3.875, -3.20, 1.10, 3.15, 5.45)

    # front door leaf, open inward against the west side (walkway stays clear)
    leaf = box("front_door_leaf", (-4.16, -3.28, 1.28), (0.06, 1.14, 2.26),
               m["accent"], bevel=0.01, rot=(0, 0, D(14)))
    add(leaf)
    add(sphere("front_door_knob", (-4.02, -2.78, 1.20), (0.04, 0.04, 0.04),
               m["metal"], segments=10))
    # balcony door leaf flat against exterior wall, west of the opening
    B("balcony_door_leaf", -4.85, -3.80, -4.07, -4.01, 3.18, 5.42, m["accent"],
      bevel=0.01)
    B("balcony_door_glass", -4.62, -4.03, -4.09, -4.07, 4.35, 5.15, m["glass"])

    # ---- stairs: solid flight x 3.55..4.65, foot y -2.90 -> top y 2.63 ----
    steps, rise = 15, 0.20
    tread = 5.53 / steps
    for i in range(steps):
        y0 = -2.90 + i * tread
        top = 0.15 + rise * (i + 1)
        B(f"stair_step_{i}", 3.55, 4.65, y0, y0 + tread + 0.01, 0.15, top,
          m["conc_floor"] if i % 2 == 0 else m["wood_light"])
        B(f"stair_nosing_{i}", 3.53, 4.67, y0 - 0.015, y0 + 0.05,
          top - 0.035, top, m["wood_dark"])
    # sloped handrail on the open (west) side + balusters
    add(tapered("stair_handrail", (3.60, -2.95, 1.12), (3.60, 2.68, 4.12),
                0.035, 0.035, m["wood_dark"], vertices=10))
    for i in range(0, steps, 2):
        y = -2.90 + (i + 0.5) * tread
        top = 0.15 + rise * (i + 1)
        rail_z = 1.12 + (y + 2.95) / 5.63 * 3.0
        add(tapered("stair_baluster", (3.60, y, top), (3.60, y, rail_z),
                    0.022, 0.022, m["frame"], vertices=8))
    # guard rail around upper opening (west edge), exit gap y 2.35..3.75
    rail(m, (3.45, -1.60), (3.45, 2.35), 3.15)

    # ---- shopfront: porch slab, step, awning, sign, planters ----
    B("porch_slab", -4.85, 0.45, -5.25, -3.95, 0.0, 0.15, m["conc_floor"])
    B("porch_step", -4.05, -2.75, -5.58, -5.25, 0.0, 0.075, m["conc_floor"])
    awning = box("awning", (-2.20, -4.58, 2.74), (5.0, 1.30, 0.07),
                 m["awning"], rot=(D(18), 0, 0))
    add(awning)
    for x in (-4.55, 0.15):
        add(tapered("awning_post", (x, -5.08, 0.15), (x, -5.08, 2.52),
                    0.045, 0.045, m["accent"], vertices=10))
    # sign mounted on the balcony fascia so it reads from the street
    B("sign_backing", -4.72, -1.83, -5.27, -5.19, 2.78, 3.32, m["accent"])
    sign_mesh = bpy.data.meshes.new("sign_face")
    sign_mesh.from_pydata(
        [(-4.70, -5.275, 2.80), (-1.85, -5.275, 2.80),
         (-1.85, -5.275, 3.30), (-4.70, -5.275, 3.30)], [], [(0, 3, 2, 1)])
    sign_mesh.update()
    uv = sign_mesh.uv_layers.new(name="UVMap")
    for loop, co in zip(sign_mesh.loops,
                        [(0, 0), (0, 1), (1, 1), (1, 0)]):
        uv.data[loop.index].uv = co
    sign_obj = bpy.data.objects.new("sign_face", sign_mesh)
    bpy.context.collection.objects.link(sign_obj)
    sign_obj.data.materials.append(m["sign"])
    PARTS.append(sign_obj)
    B("sign_frame_top", -4.78, -1.77, -5.29, -5.17, 3.32, 3.39, m["accent"])
    B("sign_frame_bot", -4.78, -1.77, -5.29, -5.17, 2.71, 2.78, m["accent"])
    for cx in (-1.70, -0.10):
        B("planter", cx - 0.55, cx + 0.55, -4.42, -4.08, 0.15, 0.48,
          m["terra"], bevel=0.02)
        add(sphere("shrub", (cx, -4.25, 0.62), (0.48, 0.16, 0.20),
                   material("showcase_shrub", (0.16, 0.34, 0.14), 0.95),
                   segments=12))

    # ---- balcony over the shopfront ----
    B("balcony_slab", -4.85, -1.70, -5.15, -3.95, 2.95, 3.15, m["conc_floor"])
    B("balcony_fascia", -4.85, -1.70, -5.18, -5.12, 2.88, 3.15, m["accent"])
    rail(m, (-4.80, -5.08), (-1.75, -5.08), 3.15)
    rail(m, (-4.80, -5.08), (-4.80, -4.05), 3.15)
    rail(m, (-1.75, -5.08), (-1.75, -4.05), 3.15)
    for x in (-4.55, -2.0):
        add(tapered("balcony_bracket", (x, -3.98, 2.15), (x, -4.95, 2.95),
                    0.04, 0.04, m["frame"], vertices=8))
    crate(m, -2.35, -4.95, 3.15, s=0.55)

    # ---- exterior dressing: plinth, floor band, corner pilasters ----
    B("plinth_front_w", -5.08, -4.02, -4.08, -4.0, 0.0, 0.30, m["conc_floor"])
    B("plinth_front_e", -2.78, 5.08, -4.08, -4.0, 0.0, 0.30, m["conc_floor"])
    B("plinth_back", -5.08, 5.08, 4.0, 4.08, 0.0, 0.30, m["conc_floor"])
    B("plinth_west", -5.08, -5.0, -4.0, 4.0, 0.0, 0.30, m["conc_floor"])
    B("plinth_east", 5.0, 5.08, -4.0, 4.0, 0.0, 0.30, m["conc_floor"])
    B("band_front", -5.06, 5.06, -4.07, -4.0, 3.02, 3.28, m["accent"])
    B("band_back", -5.06, 5.06, 4.0, 4.07, 3.02, 3.28, m["accent"])
    B("band_west", -5.07, -5.0, -4.0, 4.0, 3.02, 3.28, m["accent"])
    B("band_east", 5.0, 5.07, -4.0, 4.0, 3.02, 3.28, m["accent"])
    for sx in (-1, 1):
        for sy in (-1, 1):
            B("pilaster", sx * 4.93 - 0.14, sx * 4.93 + 0.14,
              sy * 3.93 - 0.14, sy * 3.93 + 0.14, 0.30, 6.15, m["trim"])

    # ---- flat roof + parapet + roof props ----
    B("roof_slab", -5.20, 5.20, -4.20, 4.20, 6.15, 6.33, m["roof"])
    B("parapet_front", -5.13, 5.13, -4.13, -3.95, 6.33, 6.85, ext)
    B("parapet_back", -5.13, 5.13, 3.95, 4.13, 6.33, 6.85, ext)
    B("parapet_west", -5.13, -4.95, -3.95, 3.95, 6.33, 6.85, ext)
    B("parapet_east", 4.95, 5.13, -3.95, 3.95, 6.33, 6.85, ext)
    B("parapet_coping_f", -5.17, 5.17, -4.17, -3.91, 6.85, 6.93, m["trim"])
    B("parapet_coping_b", -5.17, 5.17, 3.91, 4.17, 6.85, 6.93, m["trim"])
    B("parapet_coping_w", -5.17, -4.91, -3.91, 3.91, 6.85, 6.93, m["trim"])
    B("parapet_coping_e", 4.91, 5.17, -3.91, 3.91, 6.85, 6.93, m["trim"])
    B("roof_ac", -3.60, -2.40, 1.05, 1.95, 6.33, 7.03, m["metal"], bevel=0.03)
    add(tapered("roof_ac_fan", (-3.0, 1.5, 7.03), (-3.0, 1.5, 7.10),
                0.34, 0.34, m["frame"], vertices=16))
    add(tapered("roof_tank", (3.20, 2.20, 6.55), (3.20, 2.20, 7.65),
                0.65, 0.60, m["accent"], vertices=18))
    B("roof_tank_stand", 2.70, 3.70, 1.70, 2.70, 6.33, 6.55, m["frame"])
    add(tapered("roof_vent", (1.20, -2.60, 6.33), (1.20, -2.60, 7.15),
                0.14, 0.17, m["metal"], vertices=12))

    # ---- skirting (partition + front/back interior, door gaps left) ----
    for z0 in (0.15, 3.15):
        B("skirt_part_w1", 0.19, 0.22, -3.71, 0.58, z0, z0 + 0.12,
          m["wood_dark"])
        B("skirt_part_w2", 0.19, 0.22, 1.62, 3.71, z0, z0 + 0.12,
          m["wood_dark"])
        B("skirt_part_e1", 0.48, 0.51, -3.71, 0.58, z0, z0 + 0.12,
          m["wood_dark"])
        B("skirt_part_e2", 0.48, 0.51, 1.62, 3.71, z0, z0 + 0.12,
          m["wood_dark"])
        B("skirt_back", -4.71, 4.71, 3.68, 3.71, z0, z0 + 0.12, m["wood_dark"])
    B("skirt_front_g1", -2.78, 4.71, -3.71, -3.68, 0.15, 0.27, m["wood_dark"])
    B("skirt_front_u1", -4.71, -3.77, -3.71, -3.68, 3.15, 3.27, m["wood_dark"])
    B("skirt_front_u2", -2.63, 4.71, -3.71, -3.68, 3.15, 3.27, m["wood_dark"])

    # ================= furniture / cover (doorways + stairs kept clear) ====
    # Ground shop (west): counter along partition, shelves west wall,
    # centre table, crate stack by shop window, rug.
    B("counter_body", -0.55, 0.15, -2.60, -0.20, 0.15, 1.14, m["accent"],
      bevel=0.02)
    B("counter_top", -0.62, 0.20, -2.68, -0.12, 1.14, 1.20, m["wood_light"],
      bevel=0.015)
    B("counter_shelf", -0.50, 0.10, -2.50, -0.30, 0.62, 0.67, m["wood_dark"])
    for i, y in enumerate((-2.30, -1.75, -1.20, -0.65)):
        B("counter_goods", -0.42, -0.05, y, y + 0.34, 1.20,
          1.20 + 0.22 + 0.04 * (i % 2),
          m[("mustard", "red", "bedding", "fabric")[i]])
    shelf_unit(m, -4.71, -4.31, -0.50, 2.50, 0.15, 2.0)
    table(m, -3.20, -1.80, 0.20, 1.20, 0.15, 0.92)
    B("shop_rug", -3.55, -1.45, -0.25, 1.65, 0.15, 0.175, m["fabric2"])
    crate(m, -1.60, -3.55, 0.15, s=0.80)
    crate(m, -1.52, -3.47, 0.95, s=0.64, mat_key="wood_dark")
    B("shop_stool", -2.85, -2.45, -1.55, -1.15, 0.15, 0.62, m["mustard"],
      bevel=0.03)

    # Ground storage (east): back shelves, workbench, crates; corridor
    # x 2.45..3.55 and stair foot (y<-2.90, x>3.45) kept clear.
    shelf_unit(m, 0.70, 3.20, 3.28, 3.68, 0.15, 2.0)
    table(m, 0.60, 2.30, 2.00, 2.70, 0.15, 1.02, mat_key="wood_light")
    B("bench_vice", 0.75, 1.05, 2.15, 2.45, 1.02, 1.22, m["metal"])
    crate(m, 0.75, -3.55, 0.15, s=0.80)
    crate(m, 1.62, -3.55, 0.15, s=0.80, mat_key="wood_dark")
    crate(m, 0.85, -2.65, 0.15, s=0.64)
    B("storage_barrel", 2.55, 3.15, 2.95, 3.55, 0.15, 1.05, m["accent"],
      bevel=0.06)

    # Upper west living/bedroom: bed, sofa, table, wardrobe, rug.
    bed(m, -4.60, -2.60, 2.20, 3.62, 3.15)
    sofa(m, -4.60, -2.40, -3.62, -2.80, 3.15)
    table(m, -1.60, -0.40, -0.60, 0.40, 3.15, 3.92)
    B("wardrobe", -0.45, 0.18, 2.40, 3.62, 3.15, 5.25, m["wood_dark"],
      bevel=0.02)
    B("wardrobe_door_split", -0.16, -0.11, 2.38, 2.42, 3.25, 5.15, m["frame"])
    B("upper_rug", -3.90, -1.10, -1.70, 0.90, 3.15, 3.175, m["fabric"])
    crate(m, -4.55, 1.15, 3.15, s=0.64)

    # Upper east bedroom: bed, desk, crates, shelf; stair exit corridor
    # x 2.70..3.45 (y 0.60..3.75) and partition-door path kept clear.
    bed(m, 0.70, 2.70, 2.50, 3.62, 3.15)
    table(m, 0.60, 2.00, -3.62, -3.00, 3.15, 3.92, mat_key="wood_light")
    B("desk_monitor", 1.05, 1.65, -3.52, -3.44, 3.98, 4.38, m["frame"])
    B("desk_screen", 1.08, 1.62, -3.44, -3.425, 4.01, 4.35, m["glass"])
    crate(m, 2.60, -3.55, 3.15, s=0.70)
    crate(m, 2.68, -3.47, 3.85, s=0.54, mat_key="wood_dark")
    shelf_unit(m, 0.55, 0.95, -1.50, 0.50, 3.15, 1.9)

    # pendant lights, one per room
    pendant(m, -2.20, 0.0, 2.85)
    pendant(m, 2.20, 0.60, 2.85)
    pendant(m, -2.20, 0.0, 5.85)
    pendant(m, 1.90, 0.60, 5.85)

    joined = origin_to_zero(join_parts(PARTS, "building_showcase_mesh"))
    return joined


def main():
    clean_scene()
    build_showcase()
    export_glb(os.path.join(MODELS_DIR, "building_showcase.glb"))
    print("BUILDING_SHOWCASE_DONE")


if __name__ == "__main__":
    main()
