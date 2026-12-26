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

---

# Full Game Expansion — Acceptance Evidence (26 Dec 2026)

Amit approved expanding the slice into the full game ("Full game me expand
karo", 26 Dec 2026). Measured on the build machine: Blender 5.2.4 LTS
headless for assets; game checked in headless Chromium with SwiftShader
software WebGL at 960×540. **Software-GL frame times are not real-GPU
proof.**

## Assets (tools/validate_glb.py, auto-discovers all GLBs)

18 GLBs, **4,851,704 bytes (4.63 MiB), 93,900 triangles total**,
`VALIDATE_OK`. New: building_b (162,972 B / 1,324 tris), building_c
(248,524 / 2,848), building_d (193,060 / 2,128), weapon_ar (108,820 /
3,684), weapon_smg (124,804 / 4,584), weapon_sniper (108,776 / 3,572),
weapon_shotgun (76,024 / 2,352), buggy (307,200 / 11,004, wheel nodes
asserted), tree (41,096 / 1,192), rock (20,780 / 220), crate (24,468 /
544), airdrop (40,268 / 848), parachute (31,156 / 660), plane (112,112 /
3,640). Hero/bot regenerated at identical sizes: 19 joints,
idle/walk/aim/reload. All per-file triangle budgets met. All 14 new GLBs
also rendered back through Blender Cycles CPU for a visual contact check.

Conventions: weapons origin at pistol grip, barrel −Z / sights +Y (same
attach rotation as rifle); buildings B/C/D door +Z, variant A door −Z
(game rotates A by π); buggy origin ground centre, forward −Z, wheels
`wheel_FL/FR/RL/RR` spin about local X.

## Game checklist

| # | Test | Result | Evidence |
| --- | --- | --- | --- |
| 1 | Lobby loads, hero showcase, settings | PASS | `docs/screenshots/game-lobby.png`; "All 18 GLB assets loaded" |
| 2 | Parachute drop + landing | PASS | `docs/screenshots/game-drop.png`, `game-ground.png`; altitude HUD, auto-deploy |
| 3 | Gameplay scene (town, bots, HUD, minimap, zone) | PASS | `docs/screenshots/game-fight.png` (Pochinki, ALIVE 21, zone timer) |
| 4 | Console errors | PASS | Clean in lobby/drop/ground/fight/viewer (`GAME_READY {"missing":[]}`); `?break=1` shows only the deliberate 404 resource log |
| 5 | Interactive input (Playwright) | PASS | Pointer lock, W movement, firing (mag 30→29), grenade, jump, crouch/reload keys, zero page errors |
| 6 | Fallback on asset failure | PASS | `?break=1` → procedural stand-in + banner, game runs (`docs/screenshots/game-break.png`) |
| 7 | Slice viewer still works | PASS | `viewer.html` `SLICE_READY`, aim animation, `?anim/?quality/?break` intact |
| 8 | Draw calls ≤ 200 desktop | PASS | ~100–124 in Pochinki fight scene (merged LODs, culling, loot compaction) |
| 9 | Triangles ≤ 1.2 M | PASS | ~0.77 M after LOD cuts; ~1.12 M in one pre-cut capture — inside budget, close to it |
| 10 | First-playable download ≤ 20 MB | PASS | 4.85 MB GLBs + 1.7 MB vendored Three.js, offline, no CDN |
| 11 | JS syntax | PASS | `node --check` on all 8 `src/*.js` files |
| 12 | Fresh-copy run | PASS | Clean copy: validator `VALIDATE_OK`; served index/viewer/game.js/GLBs all HTTP 200 |
| 13 | Frame p95 ≤ 16.7 ms desktop | NOT PROVEN | ~150–167 ms p95 in SwiftShader software WebGL — CPU rasterizer, not the scene; needs a real GPU |
| 14 | Real-GPU HIGH / Amit's Windows run | NOT TESTED | Needs his machine; run steps are Windows PowerShell |
| 15 | Full match to end screen | NOT PLAYED THROUGH | Win/death summary, zone endgame, buggy drive, airdrop landing logic exercised via test spawns only (software-GL speed) |
| 16 | Mobile device / audible audio | NOT TESTED | Touch layout + procedural audio implemented; headless checks only, no errors |
| 17 | Gated-link grep | PASS | No gated WBC link anywhere in the repo |

## Verdict

The full game is **built and playable in headless verification**: lobby,
drop, five-town island, loot, 20 scheduled-animation bots, zone, buggy,
airdrops, HUD/minimap/compass, mobile controls, procedural audio, summary
screen and asset fallback, inside the download/draw-call/triangle budgets.
It remains stylized scripted-Blender art, not photoreal and not
hand-modelled. Ready to push pending a real-GPU frame-time check and
Amit's Windows run, which only his machine can prove.
