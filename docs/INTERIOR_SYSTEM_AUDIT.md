# Interior System Audit — all 44 buildings (2 Jan 2027)

Order: "Sab buildings me interiors karo". GPT two-tab exchange first
(`GPT-EXCHANGE-ALL-INTERIORS.md` in the workspace prototype notes):
Tab 1 proposed 4 reusable archetypes + per-instance data; Tab 2 caught
the critical gap — solid exterior shells have no real openings — plus
TPP camera collision, bullet/LOS/grenade occlusion, bot decisions vs
route validation, zone behaviour, payload order, streaming pop-in,
worst-case scene, AABB under rotation, match reset and per-building
evidence. This audit is Gate 0; implementation follows those gates.

## Inventory (deterministic placement, seed 20261226)

| Town | Requested | Placed | Note |
|---|---:|---:|---|
| Pochinki | 12 | 12 | |
| Georgopol | 8 | 8 | |
| School | 7 | 6 | placement guard (400 attempts) exhausted — pre-existing silent shortfall, now documented |
| Military Base | 9 | 9 | |
| Rozhok | 8 | 8 | |
| **Town archetype buildings** | 44 | **43** | + 1 enterable showcase in Pochinki = **44 structures total** |

Variant counts: `building` (2-storey shop-house) 10, `building_b`
(1-storey house) 10, `building_c` (3-storey block) 11, `building_d`
(warehouse + mezzanine) 12. Rotations are 90° steps (effective front
0°/90°/180°/270°), XZ scale 0.93–1.27, Y scale 0.87–1.50. Because
rotations are exact quarter turns, transformed local AABBs remain exact
world AABBs — no oriented-box approximation is needed, and collision,
render and navigation share the same per-instance transform.

## Architecture

- **4 archetypes, not 44 unique GLBs, not one floor plan 44×.** Each
  GLB variant was regenerated with real visible door/window openings
  (door leaves and blocking glass removed; warehouse shutter partially
  open), wall thickness, partitions with doorway gaps, stairs/landings
  where multi-floor, floor slabs with stair openings, base furniture.
  The showcase building stays as the fifth, hand-tuned layout.
- **`src/interiors.js`** carries matching local-space data: archetype
  dimensions/openings, collision generation (walls segmented by
  horizontal bands so multi-floor openings never pierce a doorway),
  floor/stair/mezzanine ground height, zone graph navigation
  (outside ↔ rooms ↔ stairs ↔ upper floors/mezzanine), loot spots on
  surfaces, and deterministic per-instance variation (3 furniture
  layouts × town palette, seeded per building).
- **Collision** reuses the existing Y-aware AABB system (Rapier not
  used — proven sufficient by Node QA). Floor/ceiling slabs are
  ray-only: bullets, bot LOS, grenade blast and the TPP camera respect
  walls/doors/windows/floors; bodies use ground-height ramps.
- **Bots** route through `world.routeBetween` for loot (38%
  enter-for-loot decisions to indoor spots), pursue, retreat and zone
  flee (exit route first; zone stays authoritative). Blocked recovery
  drops waypoints and re-routes. 20 bots preserved.
- **Streaming:** full GLB only for the nearest 2 buildings (HIGH) / 1
  (LOW) within 38/26 m; merged 1-call LOD to 240/150 m; per-instance
  furniture overlay (1 merged call) within 62/42 m, or while occupied,
  plus a 4 s grace period — an occupied interior never unloads.
- **Loot economy:** 82 indoor + 54 building-outdoor + 24 town/scatter
  = **160 total**; indoor share of building loot **60.3%**
  (target 55–65%). Deterministic per match seed, per-floor filtered,
  reset with the match.
- **Camera:** existing anchor→desired ray now shortens fast (λ=30)
  when a wall/ceiling obstructs and recovers smoothly (λ=7.5);
  minimum distance 0.32 m; floor-aware ground clamp indoors.

## Payload (verified definition)

Cold first-playable = `index.html` + CSS + full ES-module graph from
`src/game.js` (incl. `src/interiors.js`) + vendor modules actually
imported (three, GLTFLoader, BufferGeometryUtils) + all 19 GLBs
awaited in `boot()`. Uncompressed on-disk bytes; GitHub Pages gzip is
not counted. Measured by `tools/measure_payload.mjs`.
Before this pass: 8,073,237 B (7.699 MiB), headroom 315,371 B vs the
8 MiB (8,388,608 B) budget. After: see `docs/ACCEPTANCE.md`
(all-interiors section) for the final measured total.

## Known limits

Stylized Blender Python-scripted authoring, rigid skinning, not
photoreal. Interior glass is open (no breakable glass/destructibles,
no animated doors, no furniture physics — cut per GPT critique).
Real-GPU frame time, mobile-device layout and a full match played to
the end screen remain NOT VERIFIED unless the acceptance section says
otherwise; software-GL numbers are labelled as such.
