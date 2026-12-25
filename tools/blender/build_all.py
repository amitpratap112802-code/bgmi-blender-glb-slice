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

    clean_scene()
    build_rifle()
    export_glb(os.path.join(out_dir, "rifle.glb"))

    clean_scene()
    build_building()
    export_glb(os.path.join(out_dir, "building.glb"))

    print("BUILD_ALL_DONE", out_dir)


if __name__ == "__main__":
    main()
