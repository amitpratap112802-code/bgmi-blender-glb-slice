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

---

# Realism Vertical Slice — Acceptance Evidence (26 Dec 2026)

GPT two-tab exchange (`GPT-EXCHANGE-ISLAND-ROYALE.md` in the workspace
prototype notes): exactly three gated deliverables — improved hero,
aligned AR interaction, one enterable building. Rigify **not used**
(headless reliability unproven; would break the exact 19-joint skeleton
bots/weapons/clips depend on). Rapier **not used** (existing AABB system
extended with Y-awareness + floor/stair ground height; proven sufficient
below). KTX2/Meshopt **not used** (payload already inside budget; no
Pages decoder proof, per GPT critique).

## Gate A — hero (before → after)
| Asset | Before | After |
| --- | --- | --- |
| hero.glb | 1,196,476 B, 20,488 tris, 12 mats | 1,508,460 B, 19,472 tris, 16 mats, 19 joints, idle/walk/aim/**fire**/reload |
| bot.glb | 1,151,632 B, 19,588 tris, 11 mats | 1,418,556 B, 18,392 tris, 15 mats, same skeleton/clips |

Joint names/hierarchy/rest pose verified identical to pre-change GLBs.
Proportions, face/helmet, layered carrier/gear, fabric-vs-polymer-vs-
rubber-vs-metal material separation (weave normal + roughness maps).
Evidence: `hero-old-samecam.png` vs `hero-new-samecam.png` (same Blender
Cycles camera/light, aim clip), `hero-new-aim.png`, `hero-new-closeup.png`.
Face remains stylized/cartoonish at close-up; fingers are grooved mittens.

## Gate B — AR interaction
weapon_ar.glb 108,820 B/3,684 tris → 292,700 B/5,000 tris, detailed
controls/handguard/stock/optic. Aim pose FK-tuned to the game attach
transform: barrel yaw −1.3°/pitch +1.5° (was ~33° off body-forward),
stock butt at shoulder, support palm 0.04 m from rear-handguard underside
point (0, −0.012, −0.240); foregrip centre (0, −0.045, −0.318), stock
butt (0, 0.032, 0.452), sight line y=0.175 (glTF local, grip origin).
New 0.375 s fire/recoil clip wired into `shoot()` as one-shot over aim;
reload left palm ~0.18 m from magazine base at seat key. All 4 weapons
keep the same attach convention. Residual: sight line ~0.12 m below eye
height in pose; left palm on rear handguard, not foregrip.

## Gate C — enterable showcase building
building_showcase.glb: 808,496 B, 14,894 tris, 26 materials, placed in
Pochinki (14, 26), door +Z. Two floors, partition rooms, stairs, balcony,
furniture cover, 10 interior loot spots on authored surfaces. Colliders:
authored wall/partition/furniture AABBs with door gaps, ray-only floor/
ceiling slabs, stair-ramp ground height, Y-aware collision resolution.
Node logic QA (real `src/world.js`, stubbed canvas): player route
outside → door → shop → partition door → stairs → upper floor PASS
(y = upper walk 3.15 local), wall-block PASS (stopped at partition),
exit route PASS, interior loot nearest-per-floor PASS (sniper upstairs /
ammo downstairs at same XZ), door ray passes through doorway (11.75 m)
vs wall ray blocked (4.0 m). **Bot gate PASS** in the same simulation:
bot outside → entered → upstairs → reached player position upstairs;
in-game bots also route via `showcaseRoute` when engaging/looting across
the walls and occasionally target interior loot. Screenshots:
`showcase-exterior.png`, `showcase-interior.png`, `showcase-stair.png`
(Blender Cycles from the exported GLB).

## Budgets
- 19 GLBs: **6,422,988 B (6.13 MiB), 107,898 tris**, `VALIDATE_OK`
  (before: 18 GLBs, 4.63 MiB, 93,900 tris). New slice assets ≤ 5 MiB ✓.
- Initial playable payload (index + src incl. vendored Three.js + GLBs)
  ≈ 7.74 MiB ≤ 8 MiB ✓ (texture PNGs are authoring sources, embedded in
  GLBs, not fetched at runtime).
- Draw calls / visible triangles / frame p50-p95: **NOT TESTED in a
  browser this pass** — headless Chromium download required an approval
  that timed out and was not retried. Mitigations applied instead:
  showcase merged-LOD beyond 40 m (HIGH) / 26 m (LOW), building hide
  distance 240/150 m, full-detail bots nearest 2 (HIGH) / 1 (LOW).
  Previous fight scene measured ~100–124 calls, ~0.77–1.12M tris
  (software GL); hero/bot triangle counts went *down*, showcase adds
  ~11k tris over the building it replaces. Re-measure on the live link /
  real GPU before claiming the ≤125-call / ≤1.2M / LOW ≤100-call /
  ≤800K budgets.
- Fallback: `?break=1` code path unchanged; browser re-check NOT TESTED
  this pass (same reason). Fresh-copy serve check: see commit report.
- Full match to end screen, mobile device, real-GPU FPS, audible audio:
  NOT TESTED. Scripted end-screen hook exists (`__game.endMatch`) but was
  not browser-exercised this pass.

---

# All 44 Buildings Interiors — Acceptance Evidence (2 Jan 2027)

Order: "Sab buildings me interiors karo". GPT two-tab exchange first
(architecture + critique: real exterior openings as a first-class gate,
camera collision, combat occlusion, bot decisions, zone exits, payload
order, streaming, per-building evidence). Audit:
`docs/INTERIOR_SYSTEM_AUDIT.md`. Coverage:
`docs/BUILDING_INTERIOR_COVERAGE.md`. Node QA:
`docs/INTERIOR_NODE_QA.md` (`tools/qa_interiors.mjs`).

## Inventory correction

Deterministic placement places **43 town buildings** (School 6/7 —
placement guard exhausted, pre-existing) + 1 showcase = **44 structures
total**. All 44 are enterable. Variants: shop-house 10, house 10,
3-storey block 11, warehouse 12.

## Archetype GLBs (Blender-scripted, real openings, no door leaves/glass)

| Asset | Before | After | Tris after |
|---|---:|---:|---:|
| building.glb (A) | 541,300 B | 374,168 B | 4,608 |
| building_b.glb | 162,972 B | 204,348 B | 1,800 |
| building_c.glb | 248,524 B | 432,788 B | 5,836 |
| building_d.glb | 193,060 B | 296,704 B | 3,844 |

Net +162,152 B (A textures 256→128 px funded most of its interior).
19 GLBs total **6,585,140 B (6.28 MiB), 113,394 tris, `VALIDATE_OK`**
(no validator budget change needed). Renders (Blender Cycles, labelled
renders, not gameplay): `exterior-opening-{a,b,c,d}.png`,
`interior-{a-ground,a-upper,b,c-ground,c-upper,d-ground,d-mezzanine}.png`,
`dense-town-render.png`.

## Systems

`src/interiors.js`: 4 archetypes, band-segmented wall collision with
door/window gaps, partitions (stopping short where authored), stairs
(C flight 2 in a second lane — same-lane switchback broke ground
selection in QA), mezzanine, base + per-instance seed furniture
(3 layouts × town palettes), zone-graph nav, loot spots. Quarter-turn
rotations keep transformed AABBs exact. Bots: enter-for-loot decisions,
pursue/retreat/zone-flee routing through doors/stairs, blocked
recovery. Occlusion: player rays, bot LOS + shot recheck, grenade
blast LOS, TPP camera fast-shorten/smooth-recover. Streaming: full GLB
nearest 2 (HIGH)/1 (LOW), merged LOD, overlay within 62/42 m or
occupied + 4 s grace. Fallback building GLBs are enterable procedural
shells, so `?break=1` never leaves a solid box over live interiors.

## Evidence

| Test | Result |
|---|---|
| Node QA per building (entry, inside, top floor/mezzanine, exit, wall/partition/floor blocked, door/window/partition-door pass, camera ray, loot, variation) | **VERIFIED 43/43** + showcase Gate C |
| Loot economy | **VERIFIED** 82 indoor + 54 building-outdoor + 24 town/scatter = 160; indoor share 60.3% |
| Payload (cold first-playable, `tools/measure_payload.mjs`) | **VERIFIED** 8,073,237 → **8,267,099 B (7.884 MiB)** ≤ 8 MiB, headroom 121,509 B |
| GLB validator | **VERIFIED** `VALIDATE_OK`, 19 files |
| JS syntax | **VERIFIED** `node --check` all `src/*.js` + QA tools |
| Fresh-copy serve | **VERIFIED** (see final commit report) |
| Gated WBC link grep | **VERIFIED** clean |
| Draw calls / triangles HIGH ≤125/≤1.2M, LOW ≤100/≤800K | **NOT VERIFIED in browser** — no usable headless Chromium in this environment (snap stub; meta-chromium refuses startup). Analytical bound: merged buildings ~189k tris total, trees 322k, bots 368k, terrain 29k; full-GLB cap 2/1, far bot weapons hidden, prop shadows off. Parent must measure `renderer.info` on the live link (`?test=fight`, `?quality=low`) before claiming budgets |
| Real-GPU FPS / mobile indoor / full match to end screen | **NOT VERIFIED** |
| Match reset ×3 | **PARTIAL** — loot/occupancy/route state model verified in Node QA; browser Play Again not exercised |

Verdict: **ready to push** pending parent live-link browser QA
(draw calls/triangles, interior entry on the deployed build).

---

# Draw-Call Optimisation — Evidence (2 Jan 2027)

Live browser QA after all-interiors + startup/cache fixes: game works
(lobby, START drop, interior entry), but HIGH draw calls over the GPT
budget (≤125 calls / ≤1.2M tris; LOW ≤100 / ≤800K):

| Scene (before) | Calls | Tris |
|---|---:|---:|
| `?test=fight` HIGH | 162–165 | ~855k |
| `?test=interior` HIGH | 142–148 | 786–804k |
| drop HIGH | 66–104 | 708–744k |

Triangles were inside budget; calls were not. Root cause: a full GLB
clone costs one draw call per material primitive (buildings 13–16,
showcase 27, hero 16, bot 15, weapon 5–7, buggy 16) and the shadow
pass repeats every caster inside the sun frustum.

## Changes (no gameplay/interior/bot/loot removal)

- **Grouped full-detail clones** (`src/assets.js`): textured /
  transparent / emissive primitives keep authored materials; every
  plain-colour primitive merges into two vertex-colour buckets
  (rough + metal) with exact colours and geometry/openings preserved.
  Counts: building 16→6, b 13→3, c/d 13→4, showcase 27→11,
  hero 16→4, bot 15→4, weapons 5–7→2, buggy body+wheels 16→~6.
  Bot outfit tint is baked into tintable vertex colours; camo
  textures stay authored. Tradeoff: normal-map detail on plain-colour
  parts (trim/gear) is dropped; textured walls/roofs/camo keep theirs.
- **Instanced props merged**: tree 3→1, rock 2→1, loot crate 3→1
  instanced sources (per-primitive colours sampled, look unchanged).
- **Shadow casters off** for interior furniture overlays, loot crates
  and held weapons (hero/building/bot silhouettes still cast).
- **Tighter distance caps**: building hide 240/150→210/135 m
  (HIGH/LOW), furniture overlay 62/42→48/34 m, loot visuals
  95→80/55 m, bot weapons 85→70/55 m, bot visibility LOW 165→125 m,
  full-detail bots within 38/30 m, buggy hide 190/140 m. LOW keeps
  no shadow pass, 1 full building, 1 full bot, 45% props.
- Cache-bust bumped to `v=20270102c` (index, world and assets imports
  uniformly, so no duplicate module instances).

## Expected after (analytical, NOT browser-measured)

Main-pass savings in the fight scene: hero −12, 2 full bots −22,
2 full buildings ~−20, player weapon −5, instanced props/loot −5;
shadow pass repeats most of the hero/bot/building savings, plus
overlay/crate/weapon casters removed. Expected: **fight HIGH
~75–95 calls, interior HIGH ~85–100, LOW fight ~70–90** — inside
≤125 / ≤100 if the analytical model holds. Parent must re-measure
`renderer.info` on the live link (`?test=fight`, `?test=interior`,
`?quality=low`) before claiming the budgets pass. Triangles
unchanged (~855k fight HIGH, inside ≤1.2M; LOW prop/bot caps keep
it under the HIGH figure).

## Evidence

| Test | Result |
|---|---|
| Node QA interiors | **VERIFIED 43/43** |
| JS syntax | **VERIFIED** `node --check` all `src/*.js` + tools |
| GLB validator | **VERIFIED** `VALIDATE_OK`, 19 files |
| Payload | **VERIFIED** 8,275,521 B (7.892 MiB) ≤ 8 MiB |
| Gated WBC link grep | **VERIFIED** clean |
| Draw calls after | **NOT VERIFIED in browser** — analytical estimate above; parent live re-measure required |
