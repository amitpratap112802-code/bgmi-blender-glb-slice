"""Validate the slice GLBs without any third-party packages.

Parses the GLB header + JSON chunk and reports size, meshes, materials,
skins/joints, animations and triangle counts (from index accessors).

Usage:  python tools/validate_glb.py [assets/models]
"""

import json
import os
import struct
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def parse_glb(path):
    with open(path, "rb") as fh:
        data = fh.read()
    magic, version, length = struct.unpack_from("<III", data, 0)
    assert magic == 0x46546C67, f"{path}: bad magic"
    assert length == len(data), f"{path}: length mismatch"
    chunk_len, chunk_type = struct.unpack_from("<II", data, 12)
    assert chunk_type == 0x4E4F534A, f"{path}: first chunk is not JSON"
    gltf = json.loads(data[20:20 + chunk_len])
    return gltf, len(data)


def triangles(gltf):
    total = 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh["primitives"]:
            if prim.get("mode", 4) != 4:
                continue
            if "indices" in prim:
                total += gltf["accessors"][prim["indices"]]["count"] // 3
            else:
                total += gltf["accessors"][prim["attributes"]["POSITION"]]["count"] // 3
    return total


def main():
    models = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "assets", "models")
    total_bytes = 0
    total_tris = 0
    for name in ("hero.glb", "bot.glb", "rifle.glb", "building.glb"):
        path = os.path.join(models, name)
        gltf, size = parse_glb(path)
        tris = triangles(gltf)
        total_bytes += size
        total_tris += tris
        joints = sum(len(s.get("joints", [])) for s in gltf.get("skins", []))
        anims = [a.get("name", "?") for a in gltf.get("animations", [])]
        print(f"{name}: {size} bytes, {tris} triangles, "
              f"{len(gltf.get('meshes', []))} meshes, "
              f"{len(gltf.get('materials', []))} materials, "
              f"{len(gltf.get('images', []))} images, "
              f"{joints} skin joints, animations={anims}")
    print(f"TOTAL: {total_bytes} bytes, {total_tris} triangles")
    assert total_bytes <= 20 * 1024 * 1024, "first-playable download budget exceeded"
    assert total_tris <= 1_200_000, "desktop triangle budget exceeded"
    print("VALIDATE_OK")


if __name__ == "__main__":
    main()
