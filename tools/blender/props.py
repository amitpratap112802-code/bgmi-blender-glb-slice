"""Props: tree, rock, loot crate, airdrop, parachute.

Origins: tree/rock/crate/airdrop at ground/bottom centre; parachute at
the harness point below the canopy. Original scripted assets.
"""

import math
import random

import bpy

from common import (box, custom_mesh, join_parts, material, origin_to_zero,
                    sphere, tapered)

D = math.radians


def _canopy(name, radius, top_z, rim_z, mat, segments=18):
    """Open parachute dome as a lathe of rings (double-sided material)."""
    rings = [(0.02, top_z), (0.42, top_z - 0.10), (0.72, top_z - 0.34),
             (0.92, top_z - 0.68), (1.0, rim_z)]
    verts = []
    for rf, z in rings:
        for i in range(segments):
            a = i * math.tau / segments
            verts.append((radius * rf * math.cos(a), radius * rf * math.sin(a), z))
    faces = []
    for r in range(len(rings) - 1):
        for i in range(segments):
            j = (i + 1) % segments
            faces.append((r * segments + i, r * segments + j,
                          (r + 1) * segments + j, (r + 1) * segments + i))
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = False
    return custom_mesh(name, verts, faces, mat)


def build_tree():
    """~6 m tree: tapered trunk, branches, layered foliage blobs."""
    bark = material("tree_bark", (0.30, 0.20, 0.12), 0.95)
    leaf_a = material("tree_leaf_a", (0.13, 0.32, 0.12), 0.95)
    leaf_b = material("tree_leaf_b", (0.20, 0.42, 0.15), 0.95)
    p = []
    add = p.append
    add(tapered("trunk", (0, 0, 0.04), (0.15, 0.05, 2.9), 0.30, 0.16, bark, vertices=10))
    add(tapered("root_flare", (0, 0, 0), (0, 0, 0.5), 0.48, 0.30, bark, vertices=10))
    branches = [((0.12, 0.04, 2.5), (1.25, 0.35, 3.7)),
                ((0.13, 0.05, 2.7), (-1.15, -0.3, 3.9)),
                ((0.15, 0.05, 2.9), (0.25, 1.1, 4.2)),
                ((0.15, 0.05, 2.9), (-0.3, -1.05, 4.1))]
    for i, (a, b) in enumerate(branches):
        add(tapered(f"branch_{i}", a, b, 0.11, 0.05, bark, vertices=8))
    blobs = [((0, 0, 4.55), (1.85, 1.75, 1.25), leaf_a),
             ((1.25, 0.4, 3.95), (1.15, 1.05, 0.85), leaf_b),
             ((-1.2, -0.35, 4.1), (1.1, 1.0, 0.85), leaf_a),
             ((0.3, 1.15, 4.45), (1.0, 0.95, 0.8), leaf_b),
             ((-0.35, -1.1, 4.35), (1.0, 0.9, 0.8), leaf_b),
             ((0.1, 0.1, 5.55), (1.15, 1.05, 0.8), leaf_b)]
    for i, (loc, scale, mat) in enumerate(blobs):
        add(sphere(f"foliage_{i}", loc, scale, mat, segments=12))
    return origin_to_zero(join_parts(p, "tree_mesh"))


def build_rock():
    """Jittered icosphere boulder, ~1.8 m wide, flat-shaded."""
    rock_mat = material("rock_grey", (0.42, 0.41, 0.39), 0.98)
    dark_mat = material("rock_dark", (0.30, 0.29, 0.27), 0.98)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(0, 0, 0.62))
    obj = bpy.context.active_object
    obj.name = "rock_main"
    rnd = random.Random(99)
    for v in obj.data.vertices:
        n = v.co.normalized()
        v.co += n * rnd.uniform(-0.16, 0.16)
        v.co.x *= 0.95
        v.co.y *= 0.78
        v.co.z = max(v.co.z * 0.62, -0.60)
    obj.data.materials.append(rock_mat)
    for poly in obj.data.polygons:
        poly.use_smooth = False
    small = sphere("rock_small", (0.95, 0.35, 0.31), (0.42, 0.36, 0.30), dark_mat, segments=10)
    for poly in small.data.polygons:
        poly.use_smooth = False
    return origin_to_zero(join_parts([obj, small], "rock_mesh"))


def _crate_parts(prefix, size, body_mat, frame_mat, accent_mat):
    """Framed loot crate with corner posts, edge rails and cross braces.
    Bottom at z=0, centred on origin in XY."""
    p = []
    add = p.append
    s = size
    add(box(f"{prefix}_body", (0, 0, s / 2), (s, s, s), body_mat, bevel=0.02))
    t = 0.09 * s / 0.8
    for sx in (1, -1):
        for sy in (1, -1):
            add(box(f"{prefix}_post_{sx}_{sy}", (sx * (s / 2 - t / 2), sy * (s / 2 - t / 2), s / 2),
                    (t, t, s), frame_mat))
    for z in (t / 2, s - t / 2):
        for sy in (1, -1):
            add(box(f"{prefix}_rail_x_{z}_{sy}", (0, sy * (s / 2 - t / 2), z), (s + 0.02, t, t), frame_mat))
        for sx in (1, -1):
            add(box(f"{prefix}_rail_y_{z}_{sx}", (sx * (s / 2 - t / 2), 0, z), (t, s + 0.02, t), frame_mat))
    # lid + latch + accent stripe on the front (-Y) face
    add(box(f"{prefix}_lid", (0, 0, s + 0.035), (s + 0.06, s + 0.06, 0.07), frame_mat, bevel=0.02))
    add(box(f"{prefix}_latch", (0, -s / 2 - 0.02, s - 0.10), (0.16, 0.05, 0.22), accent_mat))
    add(box(f"{prefix}_stripe", (0, -s / 2 - 0.012, s * 0.55), (s * 0.7, 0.03, 0.14), accent_mat))
    return p


def build_crate():
    body = material("crate_body", (0.32, 0.36, 0.22), 0.85)
    frame = material("crate_frame", (0.16, 0.15, 0.12), 0.7, metallic=0.3)
    accent = material("crate_accent", (0.75, 0.55, 0.12), 0.5, metallic=0.4)
    return origin_to_zero(join_parts(_crate_parts("crate", 0.8, body, frame, accent), "crate_mesh"))


def build_airdrop():
    """1.3 m red/blue airdrop crate under a parachute canopy.
    Origin at crate bottom; canopy rim ~3.4 m up."""
    body = material("airdrop_body", (0.55, 0.14, 0.10), 0.7)
    frame = material("airdrop_frame", (0.14, 0.16, 0.28), 0.6, metallic=0.3)
    accent = material("airdrop_accent", (0.85, 0.80, 0.70), 0.6)
    canopy_mat = material("airdrop_canopy", (0.62, 0.18, 0.12), 0.9)
    line_mat = material("airdrop_line", (0.08, 0.08, 0.08), 0.9)
    p = _crate_parts("airdrop", 1.3, body, frame, accent)
    p.append(_canopy("airdrop_canopy_mesh", 1.9, 4.35, 3.45, canopy_mat))
    for i in range(8):
        a = i * math.tau / 8
        rim = (1.9 * math.cos(a), 1.9 * math.sin(a), 3.45)
        anchor = (0.55 * math.cos(a), 0.55 * math.sin(a), 1.42)
        p.append(tapered(f"airdrop_line_{i}", anchor, rim, 0.012, 0.012, line_mat, vertices=6))
    return origin_to_zero(join_parts(p, "airdrop_mesh"))


def build_parachute():
    """Player parachute: canopy radius 2.6 m, rim 2.9 m above the
    harness point (origin), lines converging to the origin."""
    canopy_mat = material("parachute_canopy", (0.16, 0.34, 0.52), 0.9)
    stripe_mat = material("parachute_stripe", (0.85, 0.82, 0.75), 0.9)
    line_mat = material("parachute_line", (0.08, 0.08, 0.08), 0.9)
    p = [_canopy("parachute_canopy_mesh", 2.6, 3.85, 2.9, canopy_mat, segments=20)]
    # vent cap + rim band segments (alternating stripe hint)
    p.append(tapered("parachute_vent", (0, 0, 3.80), (0, 0, 3.95), 0.30, 0.16, stripe_mat, vertices=14))
    for i in range(10):
        a = i * math.tau / 10
        rim = (2.6 * math.cos(a), 2.6 * math.sin(a), 2.9)
        p.append(tapered(f"parachute_line_{i}", (0, 0, 0.05), rim, 0.010, 0.010, line_mat, vertices=6))
        if i % 2 == 0:
            a2 = a + math.tau / 20
            p.append(box(f"parachute_band_{i}",
                         (2.58 * math.cos(a2), 2.58 * math.sin(a2), 2.97),
                         (0.75, 0.06, 0.20), stripe_mat, rot=(0, 0, a2 + math.pi / 2)))
    p.append(box("parachute_harness", (0, 0, 0.08), (0.34, 0.10, 0.16), line_mat, bevel=0.03))
    return origin_to_zero(join_parts(p, "parachute_mesh"))
