"""Buggy + transport plane.

Buggy: origin at ground centre, nose toward Blender +Y (forward = -Z in
glTF space), ~3.2 m long. Wheels are separate nodes named wheel_FL/FR/
RL/RR with origins at their hubs so the game can spin them about X.
Plane: origin at fuselage centre, nose +Y Blender (forward -Z glTF).
Original scripted assets, no textures.
"""

import math

from common import box, join_parts, material, origin_to_zero, sphere, tapered, torus

D = math.radians


def _wheel(name, cx, cy, mats):
    """One wheel node, origin at hub centre, axle along X."""
    r, width = 0.34, 0.24
    parts = [
        tapered(f"{name}_tyre", (cx - width / 2, cy, r), (cx + width / 2, cy, r),
                r, r, mats["tyre"], vertices=20),
        tapered(f"{name}_hub", (cx - width / 2 - 0.015, cy, r), (cx + width / 2 + 0.015, cy, r),
                0.15, 0.15, mats["hub"], vertices=14),
    ]
    for i in range(5):  # spokes, visible when spinning
        a = i * math.tau / 5
        parts.append(box(f"{name}_spoke_{i}",
                         (cx + (width / 2 + 0.02) * (1 if cx > 0 else -1),
                          cy + 0.09 * math.cos(a), r + 0.09 * math.sin(a)),
                         (0.03, 0.07, 0.20), mats["hub"], rot=(a, 0, 0), bevel=0.008))
    wheel = join_parts(parts, name)
    # move origin to hub centre, keep world geometry
    from mathutils import Matrix, Vector
    wheel.data.transform(Matrix.Translation(Vector(wheel.location) - Vector((cx, cy, r))))
    wheel.location = (cx, cy, r)
    return wheel


def build_buggy():
    mats = {
        "body": material("buggy_body", (0.55, 0.42, 0.16), 0.5, metallic=0.25),
        "frame": material("buggy_frame", (0.10, 0.10, 0.11), 0.45, metallic=0.7),
        "seat": material("buggy_seat", (0.16, 0.15, 0.14), 0.9),
        "tyre": material("buggy_tyre", (0.05, 0.05, 0.05), 0.95),
        "hub": material("buggy_hub", (0.45, 0.46, 0.48), 0.35, metallic=0.85),
        "glass": material("buggy_glass", (0.10, 0.17, 0.22), 0.1, metallic=0.35),
        "light": material("buggy_light", (0.9, 0.8, 0.5), 0.25),
        "accent": material("buggy_accent", (0.55, 0.16, 0.10), 0.6),
    }
    m = mats
    p = []
    add = p.append
    # chassis / floor pan / nose (front +Y), total length ~3.2 m
    add(box("floor_pan", (0, 0, 0.42), (1.45, 2.7, 0.14), m["frame"], bevel=0.03))
    add(box("hood", (0, 1.12, 0.72), (1.35, 1.0, 0.30), m["body"], rot=(D(-7), 0, 0), bevel=0.06))
    add(box("nose_panel", (0, 1.58, 0.58), (1.25, 0.14, 0.42), m["body"], bevel=0.05))
    add(box("grille", (0, 1.66, 0.55), (0.8, 0.05, 0.28), m["frame"]))
    for s in (1, -1):
        add(sphere(f"headlight_{s}", (0.48 * s, 1.64, 0.68), (0.11, 0.05, 0.11), m["light"], segments=14))
        add(box(f"side_panel_{s}", (0.72 * s, -0.15, 0.62), (0.10, 1.7, 0.42), m["body"], bevel=0.04))
        add(box(f"fender_f_{s}", (0.78 * s, 1.05, 0.78), (0.34, 0.95, 0.10), m["body"],
                rot=(D(0), 0, 0), bevel=0.04))
        add(box(f"fender_r_{s}", (0.78 * s, -1.05, 0.78), (0.34, 0.95, 0.10), m["body"], bevel=0.04))
        add(box(f"mudflap_{s}", (0.78 * s, -1.48, 0.30), (0.30, 0.04, 0.45), m["frame"]))
    add(box("rear_deck", (0, -1.28, 0.72), (1.4, 0.65, 0.28), m["body"], bevel=0.05))
    add(box("rear_panel", (0, -1.60, 0.60), (1.3, 0.10, 0.4), m["body"], bevel=0.04))
    for s in (1, -1):
        add(box(f"tail_light_{s}", (0.5 * s, -1.66, 0.68), (0.22, 0.04, 0.10), m["accent"]))
    add(box("front_bumper", (0, 1.68, 0.38), (1.5, 0.10, 0.16), m["frame"], bevel=0.03))
    add(box("rear_bumper", (0, -1.68, 0.38), (1.5, 0.10, 0.16), m["frame"], bevel=0.03))
    # dashboard + steering wheel (left seat) + seats
    add(box("dashboard", (0, 0.55, 0.88), (1.35, 0.22, 0.22), m["frame"], bevel=0.04))
    add(tapered("steering_column", (-0.38, 0.48, 0.85), (-0.38, 0.30, 0.98),
                0.025, 0.025, m["frame"], vertices=10))
    add(torus("steering_wheel", (-0.38, 0.28, 1.0), 0.19, 0.022, m["frame"], rot=(D(65), 0, 0)))
    add(box("steering_hub", (-0.38, 0.28, 1.0), (0.09, 0.05, 0.09), m["frame"], rot=(D(65), 0, 0)))
    for s in (1, -1):
        add(box(f"seat_base_{s}", (0.38 * s, -0.25, 0.58), (0.58, 0.55, 0.14), m["seat"], bevel=0.05))
        add(box(f"seat_back_{s}", (0.38 * s, -0.55, 0.95), (0.58, 0.14, 0.72), m["seat"],
                rot=(D(-10), 0, 0), bevel=0.05))
        add(box(f"headrest_{s}", (0.38 * s, -0.62, 1.38), (0.34, 0.10, 0.20), m["seat"], bevel=0.04))
    add(box("gear_lever_base", (0, 0.05, 0.55), (0.22, 0.5, 0.18), m["frame"], bevel=0.03))
    add(tapered("gear_lever", (0, 0.12, 0.62), (0, 0.05, 0.82), 0.016, 0.016, m["hub"], vertices=8))
    add(sphere("gear_knob", (0, 0.05, 0.84), (0.035, 0.035, 0.035), m["accent"], segments=12))
    # roll cage: A-pillars, roof bars, rear stays, side bars
    cage = [
        ((-0.68, 0.55, 0.75), (-0.62, 0.28, 1.62)), ((0.68, 0.55, 0.75), (0.62, 0.28, 1.62)),
        ((-0.62, 0.28, 1.62), (-0.62, -0.75, 1.62)), ((0.62, 0.28, 1.62), (0.62, -0.75, 1.62)),
        ((-0.62, 0.28, 1.62), (0.62, 0.28, 1.62)), ((-0.62, -0.75, 1.62), (0.62, -0.75, 1.62)),
        ((-0.62, -0.75, 1.62), (-0.68, -1.35, 0.80)), ((0.62, -0.75, 1.62), (0.68, -1.35, 0.80)),
        ((-0.62, -0.75, 1.62), (-0.68, -0.75, 0.75)), ((0.62, -0.75, 1.62), (0.68, -0.75, 0.75)),
        ((-0.70, 0.45, 1.05), (-0.70, -0.75, 1.05)), ((0.70, 0.45, 1.05), (0.70, -0.75, 1.05)),
        ((-0.62, -0.25, 1.62), (0.62, -0.25, 1.62)),
    ]
    for i, (a, b) in enumerate(cage):
        add(tapered(f"cage_{i}", a, b, 0.035, 0.035, m["frame"], vertices=10))
    # windscreen hint + roof light bar + exhaust + spare wheel on rear
    add(box("windscreen", (0, 0.42, 1.22), (1.18, 0.03, 0.62), m["glass"], rot=(D(18), 0, 0)))
    add(box("light_bar", (0, 0.34, 1.70), (0.9, 0.09, 0.09), m["frame"], bevel=0.02))
    for i in range(4):
        add(sphere(f"roof_lamp_{i}", (-0.33 + i * 0.22, 0.40, 1.70), (0.055, 0.03, 0.055),
                   m["light"], segments=12))
    add(tapered("exhaust", (0.45, -1.45, 0.32), (0.45, -1.72, 0.32), 0.045, 0.05, m["hub"], vertices=12))
    add(tapered("spare_tyre", (0, -1.72, 0.95), (0, -1.90, 0.95), 0.32, 0.32, m["tyre"], vertices=18))
    add(tapered("spare_hub", (0, -1.90, 0.95), (0, -1.94, 0.95), 0.14, 0.14, m["hub"], vertices=12))
    # suspension arms hint
    for sx in (1, -1):
        for cy in (1.05, -1.05):
            add(tapered(f"susp_{sx}_{cy}", (0.35 * sx, cy, 0.45), (0.72 * sx, cy, 0.34),
                        0.03, 0.03, m["frame"], vertices=8))
    body = origin_to_zero(join_parts(p, "buggy_body"))
    wheels = [
        _wheel("wheel_FL", -0.78, 1.05, mats),
        _wheel("wheel_FR", 0.78, 1.05, mats),
        _wheel("wheel_RL", -0.78, -1.05, mats),
        _wheel("wheel_RR", 0.78, -1.05, mats),
    ]
    return body, wheels


def build_plane():
    """Simple twin-prop transport plane for the drop intro.
    ~16 m long, ~19 m wingspan, origin at fuselage centre, nose +Y."""
    m = {
        "hull": material("plane_hull", (0.42, 0.45, 0.40), 0.55, metallic=0.3),
        "dark": material("plane_dark", (0.12, 0.12, 0.13), 0.6, metallic=0.4),
        "glass": material("plane_glass", (0.08, 0.14, 0.20), 0.1, metallic=0.35),
        "accent": material("plane_accent", (0.60, 0.30, 0.10), 0.6),
    }
    p = []
    add = p.append
    add(tapered("fuselage", (0, -7.0, 0), (0, 5.2, 0), 1.15, 1.45, m["hull"], vertices=18))
    add(sphere("nose", (0, 5.6, -0.1), (1.35, 1.9, 1.30), m["hull"], segments=18))
    add(sphere("cockpit", (0, 5.9, 0.75), (1.05, 1.3, 0.62), m["glass"], segments=16))
    add(tapered("tail_cone", (0, -7.0, 0.1), (0, -8.6, 0.85), 1.1, 0.45, m["hull"], vertices=16))
    add(box("cargo_ramp", (0, -8.2, 0.15), (1.9, 1.6, 0.12), m["dark"], rot=(D(24), 0, 0)))
    # high wing + tailplane + fin
    add(box("wing", (0, 1.2, 1.55), (19.0, 2.6, 0.28), m["hull"], bevel=0.10))
    for s in (1, -1):
        add(box(f"wingtip_{s}", (9.35 * s, 1.2, 1.75), (0.5, 2.2, 0.55), m["accent"], bevel=0.08))
        add(box(f"aileron_{s}", (7.2 * s, -0.25, 1.52), (3.6, 0.5, 0.16), m["dark"]))
    add(box("tailplane", (0, -8.0, 1.55), (7.2, 1.7, 0.22), m["hull"], bevel=0.08))
    add(box("fin", (0, -7.9, 2.9), (0.24, 2.4, 3.0), m["hull"], rot=(D(-8), 0, 0), bevel=0.08))
    add(box("fin_tip", (0, -8.25, 4.35), (0.28, 1.7, 0.5), m["accent"], rot=(D(-8), 0, 0), bevel=0.06))
    # two engine nacelles + propellers (static blades)
    for s in (1, -1):
        add(tapered(f"nacelle_{s}", (3.6 * s, -0.4, 1.05), (3.6 * s, 3.1, 1.05),
                    0.55, 0.62, m["dark"], vertices=14))
        add(sphere(f"spinner_{s}", (3.6 * s, 3.35, 1.05), (0.22, 0.42, 0.22), m["accent"], segments=12))
        for i in range(3):
            a = i * math.tau / 3 + 0.4
            add(box(f"prop_{s}_{i}", (3.6 * s + 0.95 * math.cos(a), 3.28, 1.05 + 0.95 * math.sin(a)),
                    (1.85, 0.07, 0.30), m["dark"], rot=(0, -a, 0), bevel=0.03))
    # fuselage stripe + roundel-ish discs + side doors
    add(box("stripe", (0, -0.5, 0.35), (2.92, 9.0, 0.35), m["accent"]))
    for s in (1, -1):
        add(tapered(f"roundel_{s}", (1.42 * s, -3.4, 0.55), (1.48 * s, -3.4, 0.55),
                    0.55, 0.55, m["accent"], vertices=18))
        for i in range(5):
            add(box(f"window_{s}_{i}", (1.44 * s, 3.6 - i * 1.35, 0.62), (0.06, 0.5, 0.42), m["glass"]))
    return origin_to_zero(join_parts(p, "plane_mesh"))
