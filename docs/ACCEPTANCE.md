# Acceptance Evidence — Blender/GLB Feasibility Slice

Measured 25 Dec 2026 on the build machine. Blender 5.2.4 LTS (official
mirror download, SHA-256 verified) run headless; viewer checked in headless
Chromium with SwiftShader software WebGL. **Software-GL frame times are not
real-GPU proof** and are reported as such.

## Assets (tools/validate_glb.py)

| File | Bytes | Triangles | Materials | Images | Skin joints | Animations |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| hero.glb | 1,196,476 | 20,488 | 12 | 3 | 19 | aim, idle, reload, walk |
| bot.glb | 1,151,632 | 19,588 | 11 | 3 | 19 | aim, idle, reload, walk |
| rifle.glb | 362,236 | 10,932 | 5 | 1 | — | — |
| building.glb | 541,300 | 4,292 | 13 | 5 | — | — |
| **Total** | **3,251,644** | **55,300** | | | | |

## Checklist

| # | Test | Result | Evidence |
| --- | --- | --- | --- |
| 1 | Blender actually available | PASS | `blender --version` → Blender 5.2.4 LTS; capability is Python scripting, not hand modelling |
| 2 | GLBs regenerate from scripts | PASS | Fresh copy with GLBs deleted → `build_all.py` reproduced byte-identical sizes; validator `VALIDATE_OK` |
| 3 | GLB structure (skins, animations) | PASS | 19 joints per character; idle/walk/aim/reload in both character GLBs |
| 4 | Viewer loads all assets, no console errors | PASS | `SLICE_READY`, loaded = hero/bot/rifle/building, errors = [] |
| 5 | Rifle attached to hand bone | PASS | HUD: "rifle.glb — attached to hand.R bone"; visible in idle/aim screenshots. Left-hand handguard contact is approximate, not exact |
| 6 | Animation buttons / URL params | PASS | idle, walk, aim, reload each loaded and played (`?anim=`), screenshots in `docs/screenshots/` |
| 7 | Fallback on asset failure | PASS | `?break=1`: hero 404 → procedural stand-in + banner, other assets keep running (`docs/screenshots/fallback-break.png`) |
| 8 | LOW/HIGH quality toggle | PASS | `?quality=low` loads, HUD reports LOW, shadows off, pixel ratio 1 |
| 9 | Draw calls ≤ 200 desktop | PASS | 42 draw calls in viewer overlay |
| 10 | Triangles ≤ 1.2 M | PASS | 55.3k rendered |
| 11 | First-playable download ≤ 20 MB | PASS | 3.25 MB of GLBs; Three.js vendored locally (1.49 MB), no CDN |
| 12 | Frame p95 ≤ 16.7 ms desktop | NOT PROVEN | 100–233 ms p95 in SwiftShader software WebGL at 1024×640 — this measures the CPU rasterizer, not the scene. Needs a real-GPU run |
| 13 | Real-GPU HIGH/ULTRA | NOT TESTED | No real GPU in the build environment |
| 14 | Amit's Windows/VS Code run | NOT TESTED | Run steps are Windows PowerShell; needs his machine |
| 15 | Hosted-URL deployment | NOT TESTED | Served on localhost only; relative paths + manifest are deployment-ready |
| 16 | Full match / bot navigation / collision | OUT OF SCOPE | Slice only; the procedural game still owns gameplay |

## Verdict

The authored pipeline is **feasible and reproducible**: scripted Blender
authoring produces skinned, animated GLBs that load in Three.js with a shared
skeleton, bone-attached weapon and working fallback, far inside the size,
triangle and draw-call budgets. Visually the figures read as coherent
stylized-tactical soldiers with real gear silhouettes — a clear step above the
procedural game's blocky figures — but they are still stylized, not
photoreal, and faces/clothing remain simplified. Expansion to the full game
is justified for characters/weapons/buildings **if** a real-GPU frame-time
check and Amit's Windows run pass; hand-modelled topology and smooth skin
weights remain the quality ceiling to raise next.
