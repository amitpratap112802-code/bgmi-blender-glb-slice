// Cold first-playable payload: index + CSS + ES module graph from
// src/game.js + vendor modules actually imported + all GLBs awaited
// in boot(). Uncompressed on-disk bytes (GitHub Pages gzip not counted).
import { statSync } from "node:fs";
const files = [
  "index.html", "src/game.css",
  "src/game.js", "src/util.js", "src/assets.js", "src/world.js",
  "src/interiors.js", "src/bots.js", "src/hud.js", "src/audio.js",
  "src/vendor/three.module.js",
  "src/vendor/addons/loaders/GLTFLoader.js",
  "src/vendor/addons/utils/BufferGeometryUtils.js",
  ...["hero","bot","rifle","weapon_ar","weapon_smg","weapon_sniper",
    "weapon_shotgun","building","building_b","building_c","building_d",
    "building_showcase","buggy","tree","rock","crate","airdrop",
    "parachute","plane"].map((n) => `assets/models/${n}.glb`),
];
let total = 0;
for (const f of files) { const n = statSync(new URL(`../${f}`, import.meta.url)).size; total += n; console.log(n, f); }
console.log(`TOTAL ${total} bytes = ${(total / 1048576).toFixed(3)} MiB; budget 8388608; headroom ${8388608 - total}`);
process.exit(total <= 8388608 ? 0 : 1);
