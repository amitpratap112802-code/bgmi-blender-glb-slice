"""Validate every GLB in assets/models without third-party packages.

Parses the GLB header + JSON chunk and reports size, meshes, materials,
skins/joints, animations, triangle counts (from index accessors) and
approximate glTF-space bounds (node translations applied; rotations and
scales ignored, which is exact for this project's static assets).

Usage:  python tools/validate_glb.py [assets/models]
"""

import glob
import json
import os
import struct
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# per-file triangle budgets from the asset brief
TRI_BUDGETS = {
    "building_b.glb": 6000, "building_c.glb": 6000, "building_showcase.glb": 16000,
    "building_d.glb": 6000,
    "weapon_ar.glb": 12000, "weapon_smg.glb": 12000,
    "weapon_sniper.glb": 12000, "weapon_shotgun.glb": 12000,
    "buggy.glb": 15000, "tree.glb": 3000, "rock.glb": 1000,
}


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


def bounds(gltf):
    """Union of POSITION accessor min/max with node translations applied."""
    lo = [float("inf")] * 3
    hi = [float("-inf")] * 3
    nodes = gltf.get("nodes", [])

    def visit(idx, offset):
        node = nodes[idx]
        t = node.get("translation", [0, 0, 0])
        off = [offset[i] + t[i] for i in range(3)]
        if "mesh" in node:
            for prim in gltf["meshes"][node["mesh"]]["primitives"]:
                acc = gltf["accessors"][prim["attributes"]["POSITION"]]
                if "min" in acc and "max" in acc:
                    for i in range(3):
                        lo[i] = min(lo[i], acc["min"][i] + off[i])
                        hi[i] = max(hi[i], acc["max"][i] + off[i])
        for child in node.get("children", []):
            visit(child, off)

    scene = gltf.get("scenes", [{}])[gltf.get("scene", 0)]
    for idx in scene.get("nodes", []):
        visit(idx, [0, 0, 0])
    if lo[0] == float("inf"):
        return None
    return lo, hi


def main():
    models = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "assets", "models")
    paths = sorted(glob.glob(os.path.join(models, "*.glb")))
    assert paths, f"no GLBs found in {models}"
    total_bytes = 0
    total_tris = 0
    for path in paths:
        name = os.path.basename(path)
        gltf, size = parse_glb(path)
        tris = triangles(gltf)
        total_bytes += size
        total_tris += tris
        joints = sum(len(s.get("joints", [])) for s in gltf.get("skins", []))
        anims = [a.get("name", "?") for a in gltf.get("animations", [])]
        node_names = [n.get("name", "") for n in gltf.get("nodes", [])]
        b = bounds(gltf)
        dims = (" dims=" + "x".join(f"{b[1][i] - b[0][i]:.2f}" for i in range(3)) +
                " min=" + ",".join(f"{v:.2f}" for v in b[0])) if b else ""
        print(f"{name}: {size} bytes, {tris} triangles, "
              f"{len(gltf.get('meshes', []))} meshes, "
              f"{len(gltf.get('materials', []))} materials, "
              f"{len(gltf.get('images', []))} images, "
              f"{joints} skin joints, animations={anims}{dims}")
        if name in TRI_BUDGETS:
            assert tris <= TRI_BUDGETS[name], f"{name}: {tris} tris over budget {TRI_BUDGETS[name]}"
        if name in ("hero.glb", "bot.glb"):
            assert joints == 19, f"{name}: expected 19 joints, got {joints}"
            assert sorted(anims) == ["aim", "fire", "idle", "reload", "walk"], f"{name}: animations {anims}"
        if name == "buggy.glb":
            for wheel in ("wheel_FL", "wheel_FR", "wheel_RL", "wheel_RR"):
                assert wheel in node_names, f"buggy.glb: missing node {wheel} (have {node_names})"
    print(f"TOTAL: {total_bytes} bytes ({total_bytes / 1048576:.2f} MiB), "
          f"{total_tris} triangles, {len(paths)} files")
    assert total_bytes <= 20 * 1024 * 1024, "first-playable download budget exceeded"
    assert total_tris <= 1_200_000, "desktop triangle budget exceeded"
    print("VALIDATE_OK")


if __name__ == "__main__":
    main()
