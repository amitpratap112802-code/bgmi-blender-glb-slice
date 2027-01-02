# Interior Node QA — all buildings (2 Jan 2027)

Harness: `tools/qa_interiors.mjs` — replicates deterministic placement (seed 20261226), simulates a bot-speed agent following door/stair routes with game AABB collision + ground-height rules, and ray-tests the occlusion matrix per building. Showcase building is covered by its existing Gate C route QA and counted separately.

- Archetype buildings placed: **43** + showcase = **44 structures**
- Per-building checks passed: **43/43** (entry route, inside, top floor/mezzanine, exit route, wall blocked, door passes, window passes, floor/roof blocked, partition blocked, partition doorway passes, camera shortening ray, loot spots, variation)
- Colliders generated: 2586
- Loot economy: 82 indoor + 54 building-outdoor + 24 town/scatter = **160 total**; indoor share of building loot **60.3%** (target 55–65%)
- Match reset cycles (loot/occupancy/route state): VERIFIED (3/3, state model)

| ID | Town | Archetype | Front rot | Scale XZ/Y | Layout | Route in | Route out | Result |
|---|---|---|---|---|---|---|---|---|
| B1 | Pochinki | building | 180° | 1.161/1.263 | L1 | 8.7s | 8.8s | VERIFIED |
| B2 | Pochinki | building_b | 0° | 1.157/1.42 | L0 | 6.2s | 3.5s | VERIFIED |
| B3 | Pochinki | building_c | 180° | 1.187/1.325 | L2 | 16.9s | 15.3s | VERIFIED |
| B4 | Pochinki | building_d | 90° | 1.114/1.311 | L2 | 10.1s | 4.5s | VERIFIED |
| B5 | Pochinki | building | 0° | 0.936/0.996 | L2 | 4.6s | 4.4s | VERIFIED |
| B6 | Pochinki | building_b | 0° | 1.221/1.48 | L2 | 3.9s | 3.9s | VERIFIED |
| B7 | Pochinki | building_c | 180° | 0.937/1.143 | L2 | 14.3s | 13s | VERIFIED |
| B8 | Pochinki | building_d | 180° | 0.947/1.125 | L1 | 7.1s | 4.1s | VERIFIED |
| B9 | Pochinki | building | 270° | 1.171/1.083 | L0 | 10.9s | 5.6s | VERIFIED |
| B10 | Pochinki | building_b | 0° | 0.943/0.886 | L1 | 2.9s | 2.8s | VERIFIED |
| B11 | Pochinki | building_c | 0° | 1.021/1.13 | L2 | 15.1s | 13.8s | VERIFIED |
| B12 | Pochinki | building_d | 0° | 1.184/1.207 | L2 | 10.6s | 4.8s | VERIFIED |
| B13 | Georgopol | building_b | 180° | 1.024/1.146 | L1 | 3.3s | 3.1s | VERIFIED |
| B14 | Georgopol | building_c | 90° | 0.97/1.068 | L0 | 14.4s | 10.8s | VERIFIED |
| B15 | Georgopol | building_d | 180° | 1.152/1.297 | L0 | 10.3s | 4.6s | VERIFIED |
| B16 | Georgopol | building | 180° | 1.241/1.332 | L1 | 9.1s | 9.3s | VERIFIED |
| B17 | Georgopol | building_b | 90° | 1.253/1.478 | L1 | 4.1s | 4s | VERIFIED |
| B18 | Georgopol | building_c | 180° | 1.149/1.079 | L2 | 16.4s | 15s | VERIFIED |
| B19 | Georgopol | building_d | 90° | 1.24/1.447 | L1 | 11s | 5.3s | VERIFIED |
| B20 | Georgopol | building | 270° | 1.026/1.13 | L2 | 5.1s | 4.9s | VERIFIED |
| B21 | School | building_c | 180° | 1.081/1.154 | L1 | 12.7s | 8.5s | VERIFIED |
| B22 | School | building_d | 180° | 0.942/0.927 | L0 | 9.5s | 3.8s | VERIFIED |
| B23 | School | building | 270° | 0.982/0.919 | L1 | 5s | 7.8s | VERIFIED |
| B24 | School | building_b | 0° | 1.269/1.296 | L0 | 6.7s | 3.9s | VERIFIED |
| B25 | School | building_c | 90° | 1.272/1.424 | L2 | 17.8s | 16.3s | VERIFIED |
| B26 | School | building_d | 270° | 1.08/1.098 | L2 | 10.1s | 4.3s | VERIFIED |
| B27 | Military Base | building_d | 270° | 0.935/1.08 | L1 | 6.9s | 4s | VERIFIED |
| B28 | Military Base | building | 0° | 1.214/1.504 | L0 | 11.2s | 5.8s | VERIFIED |
| B29 | Military Base | building_b | 270° | 0.933/1.142 | L1 | 2.9s | 2.8s | VERIFIED |
| B30 | Military Base | building_c | 0° | 0.955/0.869 | L2 | 14.6s | 13.2s | VERIFIED |
| B31 | Military Base | building_d | 90° | 1.11/1.034 | L2 | 10.3s | 4.4s | VERIFIED |
| B32 | Military Base | building | 270° | 0.967/0.907 | L0 | 7.3s | 4.5s | VERIFIED |
| B33 | Military Base | building_b | 90° | 0.95/1.165 | L0 | 5.5s | 2.8s | VERIFIED |
| B34 | Military Base | building_c | 180° | 1.19/1.222 | L2 | 17s | 15.3s | VERIFIED |
| B35 | Military Base | building_d | 90° | 1.067/1.298 | L1 | 10.2s | 4.5s | VERIFIED |
| B36 | Rozhok | building | 270° | 1.121/1.277 | L0 | 10.6s | 5.3s | VERIFIED |
| B37 | Rozhok | building_b | 180° | 1.136/1.417 | L0 | 6.2s | 3.5s | VERIFIED |
| B38 | Rozhok | building_c | 270° | 0.978/1.028 | L2 | 14.7s | 13.3s | VERIFIED |
| B39 | Rozhok | building_d | 180° | 0.933/0.947 | L1 | 6.9s | 4s | VERIFIED |
| B40 | Rozhok | building | 0° | 1.068/1.249 | L0 | 7.8s | 5s | VERIFIED |
| B41 | Rozhok | building_b | 0° | 1.122/1.097 | L0 | 6.1s | 3.4s | VERIFIED |
| B42 | Rozhok | building_c | 0° | 1.174/1.394 | L2 | 16.8s | 15.2s | VERIFIED |
| B43 | Rozhok | building_d | 90° | 1.031/1.023 | L1 | 10.1s | 4.4s | VERIFIED |
