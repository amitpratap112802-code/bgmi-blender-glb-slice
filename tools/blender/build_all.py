"""Regenerate every GLB in the slice. Run headless:

    blender --background --factory-startup --python tools/blender/build_all.py

Optional: append `-- --out <dir>` to export somewhere else.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from common import MODELS_DIR, clean_scene, export_glb  # noqa: E402
from character import add_actions, build_character  # noqa: E402
from rifle import build_rifle  # noqa: E402
from building import build_building  # noqa: E402
from buildings import build_building_b, build_building_c, build_building_d  # noqa: E402
from building_showcase import build_showcase as build_building_showcase  # noqa: E402
from weapons import (build_weapon_ar, build_weapon_shotgun,  # noqa: E402
                     build_weapon_smg, build_weapon_sniper)
from vehicles import build_buggy, build_plane  # noqa: E402
from props import (build_airdrop, build_crate, build_parachute,  # noqa: E402
                   build_rock, build_tree)

# (filename, builder) for every static asset; characters handled below
STATIC_ASSETS = [
    ("rifle.glb", build_rifle),
    ("building.glb", build_building),
    ("building_b.glb", build_building_b),
    ("building_c.glb", build_building_c),
    ("building_d.glb", build_building_d),
    ("building_showcase.glb", build_building_showcase),
    ("weapon_ar.glb", build_weapon_ar),
    ("weapon_smg.glb", build_weapon_smg),
    ("weapon_sniper.glb", build_weapon_sniper),
    ("weapon_shotgun.glb", build_weapon_shotgun),
    ("buggy.glb", build_buggy),
    ("tree.glb", build_tree),
    ("rock.glb", build_rock),
    ("crate.glb", build_crate),
    ("airdrop.glb", build_airdrop),
    ("parachute.glb", build_parachute),
    ("plane.glb", build_plane),
]


def main():
    out_dir = MODELS_DIR
    if "--" in sys.argv:
        args = sys.argv[sys.argv.index("--") + 1:]
        if "--out" in args:
            out_dir = os.path.abspath(args[args.index("--out") + 1])
    os.makedirs(out_dir, exist_ok=True)

    clean_scene()
    arm, _mesh = build_character("hero", "hero", headgear="helmet")
    add_actions(arm)
    export_glb(os.path.join(out_dir, "hero.glb"))

    clean_scene()
    arm, _mesh = build_character("bot", "bot", headgear="cap")
    add_actions(arm)
    export_glb(os.path.join(out_dir, "bot.glb"))

    for filename, builder in STATIC_ASSETS:
        clean_scene()
        builder()
        export_glb(os.path.join(out_dir, filename))

    print("BUILD_ALL_DONE", out_dir)


if __name__ == "__main__":
    main()
