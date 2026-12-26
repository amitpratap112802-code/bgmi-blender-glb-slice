"""Shared helpers for the BGMI-style Blender/GLB feasibility slice.

Everything in this project is authored by Blender Python scripting
(headless, no hand modelling). The helpers below build bevelled,
smooth-shaded primitives, procedural PBR textures and materials, and
rigid-skinned character parts so the resulting GLBs can be regenerated
deterministically with one command.
"""

import math
import os
import random
import struct
import zlib

import bpy
from mathutils import Vector

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MODELS_DIR = os.path.join(PROJECT_ROOT, "assets", "models")
TEXTURES_DIR = os.path.join(PROJECT_ROOT, "assets", "textures")


def clean_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials,
                  bpy.data.actions, bpy.data.cameras, bpy.data.lights):
        for item in list(block):
            if item.users == 0:
                block.remove(item)


# ---------------------------------------------------------------- textures

def _new_image(name, size):
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    return bpy.data.images.new(name, width=size, height=size, alpha=True)


def _save_image(img, filename):
    os.makedirs(TEXTURES_DIR, exist_ok=True)
    path = os.path.join(TEXTURES_DIR, filename)
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


def camo_texture(name, base, blotches, size=256, seed=7):
    """Olive/desert camouflage: base colour with soft overlapping blotches."""
    rnd = random.Random(seed)
    img = _new_image(name, size)
    px = [0.0] * (size * size * 4)
    shapes = []
    # two scales: large soft fields + smaller broken edge blotches so the
    # pattern reads as printed fabric camo rather than smooth blobs
    for _ in range(70):
        shapes.append((rnd.uniform(0, size), rnd.uniform(0, size),
                       rnd.uniform(18, 56), rnd.uniform(10, 32),
                       rnd.uniform(0, math.pi), rnd.choice(blotches)))
    for _ in range(150):
        shapes.append((rnd.uniform(0, size), rnd.uniform(0, size),
                       rnd.uniform(5, 18), rnd.uniform(3, 10),
                       rnd.uniform(0, math.pi), rnd.choice(blotches)))
    for y in range(size):
        for x in range(size):
            r, g, b = base
            for cx, cy, rx, ry, ang, col in shapes:
                dx, dy = x - cx, y - cy
                # wrap for tiling
                dx -= size * round(dx / size)
                dy -= size * round(dy / size)
                ca, sa = math.cos(ang), math.sin(ang)
                u = (dx * ca + dy * sa) / rx
                v = (-dx * sa + dy * ca) / ry
                d = u * u + v * v
                if d < 1.0:
                    t = min(1.0, (1.0 - d) * 2.2)
                    r = r * (1 - t) + col[0] * t
                    g = g * (1 - t) + col[1] * t
                    b = b * (1 - t) + col[2] * t
            # fine weave grain: alternating thread shading + speckle
            grain = rnd.uniform(-0.015, 0.015)
            grain += 0.006 if (x + y) % 2 == 0 else -0.006
            i = (y * size + x) * 4
            px[i] = max(0.0, r + grain) ** 0.4545
            px[i + 1] = max(0.0, g + grain) ** 0.4545
            px[i + 2] = max(0.0, b + grain) ** 0.4545
            px[i + 3] = 1.0
    img.pixels = px
    return _save_image(img, name + ".png")


def noise_texture(name, base, variance, size=256, seed=11, streaks=False):
    """Speckled plaster/concrete/fabric albedo."""
    rnd = random.Random(seed)
    img = _new_image(name, size)
    px = [0.0] * (size * size * 4)
    # low-frequency blotches via a coarse random grid, bilinearly sampled
    grid_n = 16
    grid = [[rnd.uniform(-1, 1) for _ in range(grid_n + 1)] for _ in range(grid_n + 1)]
    for y in range(size):
        for x in range(size):
            gx, gy = x / size * grid_n, y / size * grid_n
            ix, iy = int(gx), int(gy)
            fx, fy = gx - ix, gy - iy
            low = (grid[iy][ix] * (1 - fx) * (1 - fy) + grid[iy][ix + 1] * fx * (1 - fy)
                   + grid[iy + 1][ix] * (1 - fx) * fy + grid[iy + 1][ix + 1] * fx * fy)
            v = low * variance + rnd.uniform(-variance, variance) * 0.55
            if streaks and (x % 64) < 2:
                v -= 0.05
            i = (y * size + x) * 4
            px[i] = max(0.0, base[0] + v) ** 0.4545
            px[i + 1] = max(0.0, base[1] + v) ** 0.4545
            px[i + 2] = max(0.0, base[2] + v) ** 0.4545
            px[i + 3] = 1.0
    img.pixels = px
    return _save_image(img, name + ".png")


def normal_noise_texture(name, size=256, seed=13, strength=1.6):
    """Tangent-space normal map derived from value-noise height."""
    rnd = random.Random(seed)
    grid_n = 32
    grid = [[rnd.uniform(0, 1) for _ in range(grid_n + 1)] for _ in range(grid_n + 1)]

    def height(x, y):
        gx, gy = (x % size) / size * grid_n, (y % size) / size * grid_n
        ix, iy = int(gx), int(gy)
        fx, fy = gx - ix, gy - iy
        return (grid[iy][ix] * (1 - fx) * (1 - fy) + grid[iy][ix + 1] * fx * (1 - fy)
                + grid[iy + 1][ix] * (1 - fx) * fy + grid[iy + 1][ix + 1] * fx * fy)

    img = _new_image(name, size)
    px = [0.0] * (size * size * 4)
    for y in range(size):
        for x in range(size):
            dx = (height(x + 1, y) - height(x - 1, y)) * strength
            dy = (height(x, y + 1) - height(x, y - 1)) * strength
            inv = 1.0 / math.sqrt(dx * dx + dy * dy + 1.0)
            i = (y * size + x) * 4
            px[i] = (-dx * inv) * 0.5 + 0.5
            px[i + 1] = (-dy * inv) * 0.5 + 0.5
            px[i + 2] = inv * 0.5 + 0.5
            px[i + 3] = 1.0
    # Write the PNG bytes directly: Blender colour management would
    # otherwise mangle tangent-space values on save (verified: black map).
    os.makedirs(TEXTURES_DIR, exist_ok=True)
    path = os.path.join(TEXTURES_DIR, name + ".png")
    raw = bytearray()
    for y in range(size):
        raw.append(0)
        for x in range(size):
            i = (y * size + x) * 4
            raw += bytes((int(px[i] * 255), int(px[i + 1] * 255),
                          int(px[i + 2] * 255), 255))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    bpy.data.images.remove(img)
    loaded = bpy.data.images.load(path)
    loaded.colorspace_settings.name = "Non-Color"
    loaded.pack()
    return loaded


def _write_png(path, size, rows):
    """rows: list of rows of (r, g, b) 0..255 tuples. Direct PNG bytes so
    Blender colour management cannot mangle data textures on save."""
    raw = bytearray()
    for row in rows:
        raw.append(0)
        for r, g, b in row:
            raw += bytes((r, g, b, 255))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


def fabric_weave_normal_texture(name="fabric_normal", size=256, seed=17):
    """Woven-fabric tangent-space normal map: plain-weave thread bumps
    over low-frequency cloth undulation. Visibly finer than noise normal
    at character close-up range; tiles seamlessly (period divides size)."""
    rnd = random.Random(seed)
    grid_n = 16
    grid = [[rnd.uniform(0, 1) for _ in range(grid_n + 1)] for _ in range(grid_n + 1)]

    def height(x, y):
        gx, gy = (x % size) / size * grid_n, (y % size) / size * grid_n
        ix, iy = int(gx), int(gy)
        fx, fy = gx - ix, gy - iy
        low = (grid[iy][ix] * (1 - fx) * (1 - fy) + grid[iy][ix + 1] * fx * (1 - fy)
               + grid[iy + 1][ix] * (1 - fx) * fy + grid[iy + 1][ix + 1] * fx * fy)
        # plain weave: warp/weft threads alternate over-under every 4 px
        weave = math.sin(x * math.pi / 2.0) * math.sin(y * math.pi / 2.0)
        thread = 0.5 + 0.5 * math.cos((x + y) * math.pi / 2.0)
        return low * 0.55 + weave * 0.30 + thread * 0.15

    rows = []
    for y in range(size):
        row = []
        for x in range(size):
            dx = (height(x + 1, y) - height(x - 1, y)) * 1.15
            dy = (height(x, y + 1) - height(x, y - 1)) * 1.15
            inv = 1.0 / math.sqrt(dx * dx + dy * dy + 1.0)
            row.append((int(((-dx * inv) * 0.5 + 0.5) * 255),
                        int(((-dy * inv) * 0.5 + 0.5) * 255),
                        int((inv * 0.5 + 0.5) * 255)))
        rows.append(row)
    path = os.path.join(TEXTURES_DIR, name + ".png")
    _write_png(path, size, rows)
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    loaded = bpy.data.images.load(path)
    loaded.colorspace_settings.name = "Non-Color"
    loaded.pack()
    return loaded


def fabric_roughness_texture(name="fabric_rough", size=128, seed=19,
                             base=0.92, variance=0.10):
    """Roughness variation for cloth/gear: worn smoother patches in a
    mostly-matte field. Written as greyscale data PNG (Non-Color)."""
    rnd = random.Random(seed)
    grid_n = 8
    grid = [[rnd.uniform(-1, 1) for _ in range(grid_n + 1)] for _ in range(grid_n + 1)]
    rows = []
    for y in range(size):
        row = []
        for x in range(size):
            gx, gy = x / size * grid_n, y / size * grid_n
            ix, iy = int(gx), int(gy)
            fx, fy = gx - ix, gy - iy
            low = (grid[iy][ix] * (1 - fx) * (1 - fy) + grid[iy][ix + 1] * fx * (1 - fy)
                   + grid[iy + 1][ix] * (1 - fx) * fy + grid[iy + 1][ix + 1] * fx * fy)
            v = base + low * variance + rnd.uniform(-0.03, 0.03)
            if (x + y) % 2 == 0:
                v -= 0.02  # weave threads catch light slightly differently
            g = max(0, min(255, int(v * 255)))
            row.append((g, g, g))
        rows.append(row)
    path = os.path.join(TEXTURES_DIR, name + ".png")
    _write_png(path, size, rows)
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    loaded = bpy.data.images.load(path)
    loaded.colorspace_settings.name = "Non-Color"
    loaded.pack()
    return loaded


def sign_texture(name, bg, fg, size=256):
    """Painted shop sign: striped board with block lettering shapes."""
    img = _new_image(name, size)
    px = [0.0] * (size * size * 4)
    for y in range(size):
        for x in range(size):
            r, g, b = bg
            if y < 26 or y > size - 26:
                r, g, b = fg
            # two rows of letter-like blocks
            for row, (y0, y1) in enumerate(((70, 118), (140, 176))):
                if y0 <= y <= y1:
                    col = (x - 24) // 30
                    if 0 <= col < 7 and (x - 24) % 30 < 19:
                        # cut counters so blocks read as glyphs, not bars
                        if not (y0 + 14 < y < y1 - 14 and (x - 24) % 30 > 6
                                and (col + row) % 2 == 0):
                            r, g, b = fg
            i = (y * size + x) * 4
            px[i], px[i + 1], px[i + 2], px[i + 3] = r ** 0.4545, g ** 0.4545, b ** 0.4545, 1.0
    img.pixels = px
    return _save_image(img, name + ".png")


# ---------------------------------------------------------------- materials

def material(name, color, roughness=0.85, metallic=0.0, tex=None, normal=None,
             normal_strength=0.35, tex_repeat=1.0, rough_tex=None):
    mat = bpy.data.materials.get(name)
    if mat:
        bpy.data.materials.remove(mat)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    links = mat.node_tree.links
    if tex is not None:
        node = mat.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = tex
        if tex_repeat != 1.0:
            mapping = mat.node_tree.nodes.new("ShaderNodeMapping")
            coord = mat.node_tree.nodes.new("ShaderNodeTexCoord")
            mapping.inputs["Scale"].default_value = (tex_repeat, tex_repeat, tex_repeat)
            links.new(coord.outputs["UV"], mapping.inputs["Vector"])
            links.new(mapping.outputs["Vector"], node.inputs["Vector"])
        links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
    if normal is not None:
        ntex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        ntex.image = normal
        nmap = mat.node_tree.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    if rough_tex is not None:
        # glTF exporter folds this into metallicRoughnessTexture (G=rough);
        # the scalar Roughness input becomes roughnessFactor multiplier,
        # so callers pass roughness=1.0 with an absolute-value map.
        rtex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        rtex.image = rough_tex
        links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])
    return mat


# ---------------------------------------------------------------- geometry

def _finish(obj, mat, bone=None, smooth=True):
    if mat:
        obj.data.materials.append(mat)
    if smooth:
        for poly in obj.data.polygons:
            poly.use_smooth = True
        try:
            bpy.context.view_layer.objects.active = obj
            obj.select_set(True)
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(42))
            obj.select_set(False)
        except Exception:
            pass
    if bone:
        group = obj.vertex_groups.new(name=bone)
        group.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    return obj


def box(name, loc, dims, mat, bone=None, rot=(0, 0, 0), bevel=0.0,
        bevel_segments=3):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width = min(bevel, min(dims) * 0.45)
        mod.segments = bevel_segments
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return _finish(obj, mat, bone, smooth=bevel > 0)


def tapered(name, p1, p2, r1, r2, mat, bone=None, vertices=14):
    """Tapered tube between two points (limbs, barrel, straps)."""
    p1, p2 = Vector(p1), Vector(p2)
    mid = (p1 + p2) / 2
    depth = (p2 - p1).length
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=r1, radius2=r2,
                                    depth=depth, location=mid)
    obj = bpy.context.active_object
    obj.name = name
    direction = (p2 - p1).normalized()
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(direction)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return _finish(obj, mat, bone)


def sphere(name, loc, scale, mat, bone=None, rot=(0, 0, 0), segments=20):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=max(8, segments // 2),
                                         location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _finish(obj, mat, bone)


def torus(name, loc, major, minor, mat, bone=None, rot=(0, 0, 0),
          major_segments=24, minor_segments=10):
    bpy.ops.mesh.primitive_torus_add(major_segments=major_segments,
                                     minor_segments=minor_segments,
                                     major_radius=major, minor_radius=minor,
                                     location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    return _finish(obj, mat, bone)


def join_parts(parts, name):
    bpy.ops.object.select_all(action="DESELECT")
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = name
    return joined


def origin_to_zero(obj):
    """Shift mesh data so the object origin sits at world (0,0,0),
    preserving world-space geometry. Assumes no object rotation/scale
    (true for joined parts whose active part was unrotated)."""
    offset = Vector(obj.location)
    if offset.length > 0:
        obj.data.transform(__import__("mathutils").Matrix.Translation(offset))
        obj.location = (0, 0, 0)
    return obj


def custom_mesh(name, verts, faces, mat, smooth=True):
    """Mesh from explicit verts/faces (roof prisms, parachute canopies)."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    # simple planar UVs so textured materials still shade sanely
    uv = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        v = mesh.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = (v.x * 0.25, (v.y + v.z) * 0.25)
    return _finish(obj, mat, smooth=smooth)


def export_glb(filepath):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_skins=True,
        export_image_format="AUTO",
    )
    size = os.path.getsize(filepath)
    print(f"EXPORTED {filepath} {size} bytes")
    return size
