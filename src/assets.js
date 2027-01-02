// Asset pipeline: loads the Blender-scripted GLBs from assets/models/,
// clones them for gameplay, and substitutes honest procedural placeholders
// when a file is missing (the parallel asset build may not have landed
// every file yet). Nothing here crashes on a missing GLB.
//
// Draw-call strategy: full GLB clones are used close to the camera; a
// merged single-mesh vertex-colour version (same geometry, simplified
// materials) is used at distance. Bots/buildings swap tiers by distance.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";

export const ASSET_FILES = [
  "hero", "bot", "rifle", "weapon_ar", "weapon_smg", "weapon_sniper",
  "weapon_shotgun", "building", "building_b", "building_c", "building_d",
  "building_showcase",
  "buggy", "tree", "rock", "crate", "airdrop", "parachute", "plane",
];
export const WEAPON_ASSET = {
  ar: "weapon_ar", smg: "weapon_smg", sniper: "weapon_sniper", shotgun: "weapon_shotgun",
};

const templates = new Map(); // name -> gltf | null
export const assetStatus = []; // {name, ok}
const mergedGeomCache = new Map();
const normCache = new Map();
const materialCache = new Map();

export async function loadAssets({ breakHero = false, onProgress = null } = {}) {
  const loader = new GLTFLoader();
  let done = 0;
  await Promise.all(ASSET_FILES.map(async (name) => {
    let url = `assets/models/${name}.glb`;
    if (breakHero && name === "hero") url = "assets/models/does-not-exist.glb";
    try {
      const gltf = await loader.loadAsync(url);
      gltf.scene.traverse((o) => {
        if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; }
      });
      templates.set(name, gltf);
      assetStatus.push({ name, ok: true });
    } catch {
      templates.set(name, null);
      assetStatus.push({ name, ok: false });
    }
    done++;
    if (onProgress) onProgress(done, ASSET_FILES.length);
  }));
  return assetStatus;
}
export const hasAsset = (name) => !!templates.get(name);
export const missingAssets = () => assetStatus.filter((s) => !s.ok).map((s) => s.name);

// ---- material colour sampling (for vertex-colour merged LODs) ----
const avgColorCache = new Map();
function materialColor(mat) {
  if (!mat) return new THREE.Color(0x888888);
  if (avgColorCache.has(mat.uuid)) return avgColorCache.get(mat.uuid);
  const color = mat.color ? mat.color.clone() : new THREE.Color(0xffffff);
  if (mat.map && mat.map.image) {
    try {
      const c = document.createElement("canvas");
      c.width = c.height = 8;
      const g = c.getContext("2d", { willReadFrequently: true });
      g.drawImage(mat.map.image, 0, 0, 8, 8);
      const px = g.getImageData(0, 0, 8, 8).data;
      let r = 0, gg = 0, b = 0;
      for (let i = 0; i < px.length; i += 4) { r += px[i]; gg += px[i + 1]; b += px[i + 2]; }
      const n = px.length / 4 / 255;
      // texture pixels are sRGB; convert roughly to linear to match renderer
      const lin = (v) => Math.pow(v / n, 2.2);
      color.multiply(new THREE.Color(lin(r), lin(gg), lin(b)));
    } catch { /* keep material colour */ }
  }
  avgColorCache.set(mat.uuid, color);
  return color;
}

function vertexColorMaterial(tint = 0xffffff, roughness = 0.88) {
  const key = `vc:${tint}:${roughness}`;
  if (!materialCache.has(key)) {
    materialCache.set(key, new THREE.MeshStandardMaterial({
      vertexColors: true, color: tint, roughness, metalness: 0.04,
    }));
  }
  return materialCache.get(key);
}

// Merge every mesh under `root` into one geometry with per-vertex colours
// sampled from the original materials. For skinned characters the bind-space
// geometry + skin attributes are preserved (no node transforms applied).
function mergedGeometryOf(root, { skinned = false, exclude = null } = {}) {
  root.updateMatrixWorld(true);
  const parts = [];
  root.traverse((o) => {
    if (!o.isMesh) return;
    if (exclude && exclude(o)) return;
    let geom = o.geometry.clone();
    if (geom.index) geom = geom.toNonIndexed();
    if (!skinned) geom.applyMatrix4(o.matrixWorld);
    const keep = ["position", "normal", "uv", "skinIndex", "skinWeight"];
    for (const attr of Object.keys(geom.attributes)) {
      if (!keep.includes(attr)) geom.deleteAttribute(attr);
    }
    if (!geom.attributes.uv) {
      geom.setAttribute("uv", new THREE.BufferAttribute(
        new Float32Array(geom.attributes.position.count * 2), 2));
    }
    if (!geom.attributes.normal) geom.computeVertexNormals();
    const color = materialColor(Array.isArray(o.material) ? o.material[0] : o.material);
    const count = geom.attributes.position.count;
    const colors = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      colors[i * 3] = color.r; colors[i * 3 + 1] = color.g; colors[i * 3 + 2] = color.b;
    }
    geom.setAttribute("color", new THREE.BufferAttribute(colors, 3));
    parts.push(geom);
  });
  if (!parts.length) return null;
  // mergeGeometries needs identical attribute sets; drop skin attrs if mixed
  const hasSkin = parts.map((p) => !!p.attributes.skinIndex);
  if (hasSkin.some(Boolean) && !hasSkin.every(Boolean)) {
    for (const p of parts) { p.deleteAttribute("skinIndex"); p.deleteAttribute("skinWeight"); }
  }
  return mergeGeometries(parts, false);
}

// ---- grouped full-detail clones (draw-call budget) ----
// A full GLB clone costs one draw call per material primitive (buildings
// 13-27, hero/bot 15-16) and the shadow pass repeats every caster, which
// put the fight scene at 162-165 calls vs the <=125 budget. Grouped
// clones keep only textured / transparent / emissive primitives on their
// authored materials and merge every plain-colour primitive into two
// vertex-colour buckets (rough + metal), preserving geometry, colours
// and openings exactly. Tradeoff: normal-map detail on plain-colour
// parts (trim, gear) is dropped; textured walls/roofs/camo keep theirs.
const groupedCache = new Map();
function needsOwnMaterial(mat) {
  if (!mat) return false;
  if (mat.map || mat.transparent) return true;
  return !!(mat.emissive && mat.emissiveIntensity > 0
    && (mat.emissive.r + mat.emissive.g + mat.emissive.b) > 0.01);
}
function extractGeom(o, { skinned = false, color = null } = {}) {
  let geom = o.geometry.clone();
  if (geom.index) geom = geom.toNonIndexed();
  if (!skinned) geom.applyMatrix4(o.matrixWorld);
  const keep = ["position", "normal", "uv", "skinIndex", "skinWeight"];
  for (const attr of Object.keys(geom.attributes)) {
    if (!keep.includes(attr)) geom.deleteAttribute(attr);
  }
  if (!geom.attributes.uv) {
    geom.setAttribute("uv", new THREE.BufferAttribute(
      new Float32Array(geom.attributes.position.count * 2), 2));
  }
  if (!geom.attributes.normal) geom.computeVertexNormals();
  if (color) {
    const count = geom.attributes.position.count;
    const colors = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      colors[i * 3] = color.r; colors[i * 3 + 1] = color.g; colors[i * 3 + 2] = color.b;
    }
    geom.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  }
  return geom;
}
// Returns [{geometry, material}] — material null means vertex-colour
// bucket; bucket material chosen by `metal` flag on the entry.
function groupedParts(root, { skinned = false, exclude = null, colorFor = null } = {}) {
  root.updateMatrixWorld(true);
  const own = new Map(); // material uuid -> {material, parts}
  const buckets = { rough: [], metal: [] };
  root.traverse((o) => {
    if (!o.isMesh) return;
    if (exclude && exclude(o)) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    // GLTFLoader splits multi-primitive meshes, so mats.length is 1 in
    // practice; if an array ever appears, keep the whole mesh authored.
    if (mats.length > 1 || needsOwnMaterial(mats[0])) {
      const mat = mats[0];
      if (!own.has(mat.uuid)) own.set(mat.uuid, { material: mat, parts: [] });
      own.get(mat.uuid).parts.push(extractGeom(o, { skinned }));
    } else {
      const mat = mats[0];
      let color = materialColor(mat);
      if (colorFor) color = colorFor(mat, color.clone());
      const bucket = (mat && mat.metalness >= 0.4) ? "metal" : "rough";
      buckets[bucket].push(extractGeom(o, { skinned, color }));
    }
  });
  const out = [];
  for (const { material, parts } of own.values()) {
    out.push({ geometry: mergeGeometries(parts, false), material, metal: false });
  }
  for (const [bucket, parts] of Object.entries(buckets)) {
    if (parts.length) {
      out.push({
        geometry: mergeGeometries(parts, false), material: null,
        metal: bucket === "metal",
      });
    }
  }
  return out;
}
function bucketMaterial(metal) {
  const key = metal ? "vcBucket:metal" : "vcBucket:rough";
  if (!materialCache.has(key)) {
    materialCache.set(key, new THREE.MeshStandardMaterial({
      vertexColors: true,
      roughness: metal ? 0.42 : 0.9,
      metalness: metal ? 0.75 : 0.03,
    }));
  }
  return materialCache.get(key);
}
function groupedMeshes(name, opts = {}) {
  const cacheKey = `grouped:${name}:${opts.cacheSuffix || ""}`;
  if (!groupedCache.has(cacheKey)) {
    const gltf = templates.get(name);
    groupedCache.set(cacheKey, gltf ? groupedParts(gltf.scene, opts) : null);
  }
  return groupedCache.get(cacheKey);
}

// Normalisation info for static assets: centre XZ on origin, base at y=0,
// plus a sanity scale for assets far outside expected size.
const SIZE_GUARDS = {
  building: { minH: 3, maxH: 16, targetH: 7 },
  building_b: { minH: 3, maxH: 16, targetH: 7 },
  building_c: { minH: 3, maxH: 16, targetH: 7 },
  building_d: { minH: 3, maxH: 16, targetH: 7 },
  tree: { minH: 2.5, maxH: 14, targetH: 6 },
  rock: { minH: 0.4, maxH: 4, targetH: 1.3 },
  crate: { minH: 0.3, maxH: 2, targetH: 0.75 },
  airdrop: { minH: 0.6, maxH: 3.5, targetH: 1.5 },
  buggy: { minH: 0.8, maxH: 3, targetH: 1.7 },
  parachute: { minH: 1, maxH: 9, targetH: 4.2 },
  plane: { minH: 1.5, maxH: 10, targetH: 4 },
};
function normInfo(name) {
  if (normCache.has(name)) return normCache.get(name);
  const gltf = templates.get(name);
  let info = null;
  if (gltf) {
    const geom = mergedGeometryOf(gltf.scene);
    if (geom) {
      geom.computeBoundingBox();
      const bb = geom.boundingBox;
      const size = new THREE.Vector3();
      bb.getSize(size);
      const guard = SIZE_GUARDS[name];
      let scale = 1;
      if (guard && (size.y < guard.minH || size.y > guard.maxH) && size.y > 0.001) {
        scale = guard.targetH / size.y;
      }
      info = {
        size: size.clone().multiplyScalar(scale),
        center: new THREE.Vector3(
          (bb.min.x + bb.max.x) / 2, bb.min.y, (bb.min.z + bb.max.z) / 2),
        scale,
      };
      // bake normalisation into the cached merged geometry
      geom.translate(-info.center.x, -info.center.y, -info.center.z);
      if (scale !== 1) geom.scale(scale, scale, scale);
      geom.computeBoundingBox();
      mergedGeomCache.set(name, geom);
    }
  }
  normCache.set(name, info);
  return info;
}
export function assetSize(name) {
  const info = normInfo(name);
  return info ? info.size : null;
}
// Bbox centre used by merged-geometry normalisation. Buildings add this
// back as a position offset so merged LODs keep authored local coords
// (door/interior alignment) instead of bbox-centred coords.
export function assetCenter(name) {
  const info = normInfo(name);
  return info ? info.center : null;
}

// ---- procedural placeholder geometry (merged, vertex-coloured) ----
function box(w, h, d, x, y, z, color, ry = 0, rx = 0, rz = 0) {
  const g = new THREE.BoxGeometry(w, h, d).toNonIndexed();
  const m = new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(rx, ry, rz));
  m.setPosition(x, y, z);
  g.applyMatrix4(m);
  return paint(g, color);
}
function cyl(rTop, rBot, h, seg, x, y, z, color, rx = 0, rz = 0) {
  const g = new THREE.CylinderGeometry(rTop, rBot, h, seg).toNonIndexed();
  const m = new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(rx, 0, rz));
  m.setPosition(x, y, z);
  g.applyMatrix4(m);
  return paint(g, color);
}
function cone(r, h, seg, x, y, z, color) {
  const g = new THREE.ConeGeometry(r, h, seg).toNonIndexed();
  g.translate(x, y, z);
  return paint(g, color);
}
function ball(r, x, y, z, color, sy = 1) {
  const g = new THREE.SphereGeometry(r, 12, 9).toNonIndexed();
  g.scale(1, sy, 1);
  g.translate(x, y, z);
  return paint(g, color);
}
function paint(geom, hex) {
  const c = new THREE.Color(hex);
  // store linear-ish values so colours match the lit scene
  c.convertSRGBToLinear();
  const count = geom.attributes.position.count;
  const colors = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    colors[i * 3] = c.r; colors[i * 3 + 1] = c.g; colors[i * 3 + 2] = c.b;
  }
  geom.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  return geom;
}
const mergeParts = (parts) => mergeGeometries(parts, false);

function fallbackGeometry(name) {
  const key = `fallback:${name}`;
  if (mergedGeomCache.has(key)) return mergedGeomCache.get(key);
  let geom;
  switch (name) {
    case "building": case "building_b": case "building_c": case "building_d": {
      // Enterable fallback shell: real door/window gaps, partition,
      // floors and stairs matching src/interiors.js archetypes, so a
      // missing building GLB never leaves a solid box over live
      // interior collision/navigation.
      const spec = {
        building: { w: 8, d: 6, h: 6, floors: [3], doorX: 1.15, wall: 0xcbb59a },
        building_b: { w: 7, d: 5.5, h: 3.1, floors: [], doorX: 0, wall: 0xb7c3c9 },
        building_c: { w: 8, d: 7, h: 9, floors: [3, 6], doorX: 0, wall: 0xd3a184 },
        building_d: { w: 10, d: 7, h: 4.2, floors: [], doorX: 2.9, wall: 0xa9b79a },
      }[name];
      const { w, d, h, doorX, wall } = spec;
      const parts = [];
      const seg = (x0, x1, y0, y1, z) => {
        if (x1 - x0 > 0.02 && y1 - y0 > 0.02) {
          parts.push(box(x1 - x0, y1 - y0, 0.25, (x0 + x1) / 2, (y0 + y1) / 2, z, wall));
        }
      };
      // front wall with door gap + window gaps
      const openings = [{ x: doorX, w: 1.2, sill: 0, top: 2.4 },
        { x: -w / 4 - 0.6, w: 1.3, sill: 1.0, top: 2.4 },
        ...(name === "building_d" ? [{ x: -1.6, w: 4.4, sill: 0, top: 2.6 }] : [])];
      const edges = [-w / 2];
      for (const o of openings.sort((a, b) => a.x - b.x)) edges.push(o.x - o.w / 2, o.x + o.w / 2);
      edges.push(w / 2);
      for (let i = 0; i < edges.length; i += 2) seg(edges[i], edges[i + 1], 0, h, d / 2 - 0.125);
      for (const o of openings) { seg(o.x - o.w / 2, o.x + o.w / 2, 0, o.sill, d / 2 - 0.125); seg(o.x - o.w / 2, o.x + o.w / 2, o.top, h, d / 2 - 0.125); }
      parts.push(box(w, h, 0.25, 0, h / 2, -d / 2 + 0.125, wall)); // back
      for (const sx of [-1, 1]) parts.push(box(0.25, h, d, sx * (w / 2 - 0.125), h / 2, 0, wall));
      parts.push(box(w, 0.18, d, 0, h + 0.09, 0, 0x6b4a3a)); // roof
      parts.push(box(w - 0.4, 0.12, d - 0.4, 0, 0.06, 0, 0x8a7a66)); // ground floor
      const px = name === "building_d" ? 1.4 : 0.35;
      for (const f of [0, ...spec.floors]) {
        if (f > 0) parts.push(box(w - 1.6, 0.16, d - 0.4, -0.55, f - 0.08, 0, 0x9a8a76));
        if (name !== "building_d" || f === 0) {
          parts.push(box(0.18, 2.2, d / 2 - 1.6, px, f + 1.22, (d / 2 - 0.25 + -0.55) / 2 + 0.55, 0xd8cbb4));
          parts.push(box(0.18, 2.2, d / 2 - 1.9, px, f + 1.22, -(d / 4 + 0.85), 0xd8cbb4));
        }
      }
      if (name === "building_d") parts.push(box(6.15, 0.16, 2.3, -1.675, 2.52, -2.35, 0x9a8a76)); // mezzanine
      for (const f of spec.floors) { // stair flight, east lane
        for (let i = 0; i < 10; i++) {
          const t = i / 9;
          parts.push(box(1.1, 0.14, 0.5, w / 2 - 0.8, f - 3 + 0.25 + t * 2.75, (name === "building_c" && f === 6 ? -2.4 + t * 4.6 : 1.7 - t * 4.0), 0x7a6a58));
        }
      }
      if (name === "building") { // authored front is -Z: mirror fallback
        for (const g of parts) g.scale(1, 1, -1);
      }
      geom = mergeParts(parts);
      break;
    }
    case "tree":
      geom = mergeParts([
        cyl(0.14, 0.22, 2.2, 7, 0, 1.1, 0, 0x6a4a30),
        cone(1.7, 3.4, 9, 0, 3.6, 0, 0x3f6b34),
        cone(1.25, 2.6, 9, 0, 5.1, 0, 0x4a7a3c),
      ]);
      break;
    case "rock": {
      const g = new THREE.IcosahedronGeometry(0.85, 0).toNonIndexed();
      g.scale(1.15, 0.75, 0.95);
      g.translate(0, 0.5, 0);
      geom = paint(g, 0x8a8d90);
      break;
    }
    case "crate":
      geom = mergeParts([
        box(0.75, 0.55, 0.75, 0, 0.28, 0, 0x7a6238),
        box(0.82, 0.1, 0.82, 0, 0.58, 0, 0x5e4a2a),
        box(0.82, 0.12, 0.12, 0, 0.3, 0.36, 0x4c3c22),
        box(0.82, 0.12, 0.12, 0, 0.3, -0.36, 0x4c3c22),
      ]);
      break;
    case "airdrop":
      geom = mergeParts([
        box(1.3, 1.1, 1.3, 0, 0.55, 0, 0x51603e),
        box(1.4, 0.16, 1.4, 0, 1.16, 0, 0x3e4a30),
        box(1.34, 0.2, 0.24, 0, 0.62, 0, 0xc23b2a),
        box(0.24, 0.2, 1.34, 0, 0.62, 0, 0xc23b2a),
      ]);
      break;
    case "parachute": {
      const canopy = new THREE.SphereGeometry(2.3, 14, 7, 0, Math.PI * 2, 0, Math.PI * 0.48)
        .toNonIndexed();
      canopy.scale(1, 0.55, 1);
      canopy.translate(0, 2.6, 0);
      geom = mergeParts([paint(canopy, 0xd86a2a), ball(0.32, 0, 3.75, 0, 0xb3541e)]);
      break;
    }
    case "plane":
      geom = mergeParts([
        cyl(0.9, 0.55, 11, 10, 0, 1.6, 0, 0x9aa4ac, Math.PI / 2),
        box(13, 0.18, 2.2, 0, 1.9, -0.4, 0x7e8892),
        box(4.6, 0.14, 1.4, 0, 2.0, 5.2, 0x7e8892),
        box(0.16, 1.9, 1.5, 0, 2.9, 5.2, 0x5e6a74),
        box(1.5, 0.7, 1.8, 0, 2.35, -4.4, 0x2c3e4a),
      ]);
      break;
    default:
      geom = mergeParts([box(1, 1, 1, 0, 0.5, 0, 0xb3541e)]);
  }
  geom.computeBoundingBox();
  mergedGeomCache.set(key, geom);
  return geom;
}

// Merged single-mesh clone (1 draw call). Falls back to placeholder.
export function cloneMerged(name, tint = 0xffffff) {
  let geom = null;
  if (hasAsset(name)) {
    normInfo(name); // populates mergedGeomCache
    geom = mergedGeomCache.get(name);
  }
  if (!geom) geom = fallbackGeometry(name);
  const mesh = new THREE.Mesh(geom, vertexColorMaterial(tint));
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

// Full-detail clone with normalisation wrapper (centre XZ, base y=0).
// Grouped materials (see groupedParts) keep it to ~4-6 draw calls.
// Falls back to the merged placeholder when the GLB is missing.
export function cloneFull(name) {
  const parts = groupedMeshes(name);
  if (!parts) {
    const group = new THREE.Group();
    group.add(cloneMerged(name));
    group.userData.fallback = true;
    return group;
  }
  const info = normInfo(name);
  const inner = new THREE.Group();
  for (const part of parts) {
    const mesh = new THREE.Mesh(part.geometry,
      part.material || bucketMaterial(part.metal));
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    inner.add(mesh);
  }
  if (info) {
    inner.position.set(-info.center.x, -info.center.y, -info.center.z);
  }
  const group = new THREE.Group();
  if (info && info.scale !== 1) group.scale.setScalar(info.scale);
  group.add(inner);
  return group;
}

// Raw clone with authored origin preserved (no centre normalisation).
// Used by the enterable buildings, whose colliders/loot are coded
// against authored local coordinates; grouped geometry is extracted in
// authored space so openings still align. Falls back to merged shell.
export function cloneRaw(name) {
  const parts = groupedMeshes(name);
  if (!parts) {
    const group = new THREE.Group();
    group.add(cloneMerged(name));
    group.userData.fallback = true;
    return group;
  }
  const group = new THREE.Group();
  for (const part of parts) {
    const mesh = new THREE.Mesh(part.geometry,
      part.material || bucketMaterial(part.metal));
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    group.add(mesh);
  }
  return group;
}

// Single merged vertex-colour source for InstancedMesh props
// (tree/rock/crate): 1 draw call instead of one per material primitive.
// Colours are sampled per primitive, so the look is unchanged.
export function instancedSource(name) {
  if (hasAsset(name)) {
    normInfo(name); // populates mergedGeomCache with normalised geometry
    const geom = mergedGeomCache.get(name);
    if (geom) return [{ geometry: geom, material: vertexColorMaterial() }];
  }
  return [{ geometry: fallbackGeometry(name), material: vertexColorMaterial() }];
}

// ---- characters ----
function cloneSkinnedScene(gltf) {
  const clone = gltf.scene.clone(true);
  const srcBones = {};
  const dstBones = {};
  gltf.scene.traverse((o) => { if (o.isBone) srcBones[o.name] = o; });
  clone.traverse((o) => { if (o.isBone) dstBones[o.name] = o; });
  clone.traverse((o) => {
    if (o.isSkinnedMesh) {
      const bones = o.skeleton.bones.map((b) => dstBones[b.name] || b);
      o.bind(new THREE.Skeleton(bones, o.skeleton.boneInverses), o.bindMatrix);
      o.frustumCulled = false;
    }
  });
  return clone;
}

const TINTABLE = /jacket|vest|gear|pants|gaiter|helmet|cloth|camo|fabric|shirt|uniform|body/i;
function tintedMaterial(mat, tint) {
  const key = `tint:${mat.uuid}:${tint}`;
  if (!materialCache.has(key)) {
    const copy = mat.clone();
    copy.color = mat.color.clone().multiply(new THREE.Color(tint));
    materialCache.set(key, copy);
  }
  return materialCache.get(key);
}

function proceduralFigure(tint) {
  // Honest stand-in figure with swingable limbs; used only when a character
  // GLB is missing (including the deliberate ?break=1 test).
  const group = new THREE.Group();
  const mat = (hex) => new THREE.MeshStandardMaterial({ color: hex, roughness: 0.85 });
  const suit = new THREE.Color(0x5a6b4a).multiply(new THREE.Color(tint));
  const torso = new THREE.Mesh(new THREE.CapsuleGeometry(0.27, 0.62, 5, 12), mat(suit.getHex()));
  torso.position.y = 1.12;
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.17, 14, 11), mat(0xd9a066));
  head.position.y = 1.72;
  const helmet = new THREE.Mesh(
    new THREE.SphereGeometry(0.2, 14, 8, 0, Math.PI * 2, 0, Math.PI * 0.55), mat(0x44503c));
  helmet.position.y = 1.76;
  group.add(torso, head, helmet);
  const limbs = {};
  for (const side of [-1, 1]) {
    const arm = new THREE.Group();
    arm.position.set(0.36 * side, 1.42, 0);
    const armMesh = new THREE.Mesh(new THREE.CapsuleGeometry(0.09, 0.5, 4, 9), mat(suit.getHex()));
    armMesh.position.y = -0.32;
    arm.add(armMesh);
    group.add(arm);
    limbs[side < 0 ? "armL" : "armR"] = arm;
    const leg = new THREE.Group();
    leg.position.set(0.15 * side, 0.88, 0);
    const legMesh = new THREE.Mesh(new THREE.CapsuleGeometry(0.11, 0.62, 4, 9), mat(0x4a4238));
    legMesh.position.y = -0.42;
    leg.add(legMesh);
    group.add(leg);
    limbs[side < 0 ? "legL" : "legR"] = leg;
  }
  group.traverse((o) => { if (o.isMesh) { o.castShadow = true; } });
  group.userData.limbs = limbs;
  return group;
}

// Returns { root, mixer, actions, current, hand, setDetail(full), fallback }
export function cloneCharacter(name, tint = 0xffffff) {
  const gltf = templates.get(name);
  const root = new THREE.Group();
  if (!gltf) {
    const figure = proceduralFigure(tint);
    root.add(figure);
    const hand = new THREE.Object3D();
    hand.position.set(0.38, 1.05, -0.25);
    root.add(hand);
    return {
      root, mixer: null, actions: {}, current: null, currentName: null,
      hand, fallback: true, limbs: figure.userData.limbs,
      setDetail() {}, setVisible(v) { root.visible = v; },
    };
  }
  const rig = cloneSkinnedScene(gltf);
  root.add(rig);
  // Grouped full detail (~4 calls vs 15-16 primitives): textured camo
  // prims keep authored materials, plain-colour prims merge into
  // vertex-colour buckets with the outfit tint baked into tintable
  // parts only. Original rig meshes stay hidden; bones drive all tiers.
  const rigMeshes = [];
  rig.traverse((o) => { if (o.isSkinnedMesh) rigMeshes.push(o); });
  for (const m of rigMeshes) m.visible = false;
  const tintColor = new THREE.Color(tint);
  const parts = groupedMeshes(name, {
    skinned: true,
    cacheSuffix: `char:${tint}`,
    colorFor: (mat, color) => (tint !== 0xffffff && TINTABLE.test(mat.name || "")
      ? color.multiply(tintColor) : color),
  }) || [];
  const fullMeshes = [];
  for (const part of parts) {
    let mat = part.material;
    if (mat && tint !== 0xffffff && TINTABLE.test(mat.name || "")) {
      mat = tintedMaterial(mat, tint);
    }
    const mesh = new THREE.SkinnedMesh(part.geometry,
      mat || bucketMaterial(part.metal));
    if (rigMeshes.length) mesh.bind(rigMeshes[0].skeleton, rigMeshes[0].bindMatrix);
    mesh.frustumCulled = false;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    root.add(mesh);
    fullMeshes.push(mesh);
  }
  // merged 1-call skinned LOD sharing the same skeleton
  let mergedMesh = null;
  const cacheKey = `skinned:${name}`;
  if (!mergedGeomCache.has(cacheKey)) {
    mergedGeomCache.set(cacheKey, mergedGeometryOf(gltf.scene, { skinned: true }));
  }
  const mergedGeom = mergedGeomCache.get(cacheKey);
  if (mergedGeom && rigMeshes.length) {
    const mat = new THREE.MeshStandardMaterial({
      vertexColors: true, color: tint, roughness: 0.88, metalness: 0.03,
    });
    mergedMesh = new THREE.SkinnedMesh(mergedGeom, mat);
    mergedMesh.bind(rigMeshes[0].skeleton, rigMeshes[0].bindMatrix);
    mergedMesh.frustumCulled = false;
    mergedMesh.castShadow = true;
    mergedMesh.visible = false;
    root.add(mergedMesh);
  }
  let hand = null;
  rig.traverse((o) => {
    if (o.isBone && (o.name === "handR" || o.name === "hand.R")) hand = o;
  });
  const mixer = new THREE.AnimationMixer(root);
  const actions = {};
  for (const clip of gltf.animations) actions[clip.name] = mixer.clipAction(clip);
  return {
    root, mixer, actions, current: null, currentName: null, hand,
    fallback: false, limbs: null,
    setDetail(full) {
      for (const m of fullMeshes) m.visible = full;
      if (mergedMesh) mergedMesh.visible = !full;
    },
    setVisible(v) { root.visible = v; },
  };
}

// ---- weapons ----
function proceduralGun(type) {
  const key = `gun:${type}`;
  if (mergedGeomCache.has(key)) return mergedGeomCache.get(key);
  const dark = 0x2c2f33, polymer = 0x3d4148;
  let parts;
  if (type === "sniper") {
    parts = [
      box(0.07, 0.13, 0.85, 0, 0.02, -0.18, dark),
      cyl(0.022, 0.022, 0.62, 8, 0, 0.05, -0.85, dark, Math.PI / 2),
      box(0.06, 0.1, 0.3, 0, -0.02, 0.32, polymer),
      box(0.055, 0.2, 0.09, 0, -0.13, -0.08, polymer),
      cyl(0.035, 0.035, 0.24, 9, 0, 0.15, -0.22, dark, Math.PI / 2),
      box(0.05, 0.16, 0.07, 0, -0.1, 0.02, polymer, 0, 0.3),
    ];
  } else if (type === "shotgun") {
    parts = [
      box(0.075, 0.13, 0.6, 0, 0.02, -0.05, 0x4a3a2c),
      cyl(0.03, 0.03, 0.55, 9, 0, 0.06, -0.6, dark, Math.PI / 2),
      cyl(0.038, 0.038, 0.2, 9, 0, -0.02, -0.5, 0x6a5238, Math.PI / 2),
      box(0.06, 0.11, 0.3, 0, -0.01, 0.36, 0x5a4632),
      box(0.05, 0.16, 0.07, 0, -0.1, 0.05, polymer, 0, 0.3),
    ];
  } else if (type === "smg") {
    parts = [
      box(0.07, 0.14, 0.5, 0, 0.02, -0.08, dark),
      cyl(0.02, 0.02, 0.24, 8, 0, 0.05, -0.44, dark, Math.PI / 2),
      box(0.05, 0.3, 0.08, 0, -0.18, -0.18, polymer, 0, 0.12),
      box(0.055, 0.09, 0.2, 0, 0.0, 0.26, polymer),
      box(0.05, 0.15, 0.07, 0, -0.1, 0.04, polymer, 0, 0.3),
      box(0.04, 0.09, 0.04, 0, 0.13, -0.3, dark),
    ];
  } else { // ar
    parts = [
      box(0.07, 0.14, 0.62, 0, 0.02, -0.12, dark),
      cyl(0.021, 0.021, 0.4, 8, 0, 0.05, -0.62, dark, Math.PI / 2),
      box(0.055, 0.24, 0.09, 0, -0.15, -0.2, polymer, 0, 0.18),
      box(0.06, 0.1, 0.28, 0, -0.01, 0.32, polymer),
      box(0.05, 0.16, 0.07, 0, -0.1, 0.03, polymer, 0, 0.3),
      box(0.045, 0.1, 0.16, 0, 0.14, -0.18, dark),
    ];
  }
  const geom = mergeParts(parts);
  mergedGeomCache.set(key, geom);
  return geom;
}

// Weapon mesh in glTF space: origin at pistol grip, barrel -Z, sights +Y.
// Caller attaches to the hand bone with rotation.x = PI/2 (viewer-proven).
export function makeWeapon(type, { simple = false } = {}) {
  const assetName = WEAPON_ASSET[type] || "weapon_ar";
  const scaleFor = { ar: 1, smg: 0.82, sniper: 1.18, shotgun: 1.05 }[type] || 1;
  if (hasAsset(assetName)) {
    if (simple) {
      const key = `weaponMerged:${assetName}`;
      if (!mergedGeomCache.has(key)) {
        mergedGeomCache.set(key, mergedGeometryOf(templates.get(assetName).scene));
      }
      const mesh = new THREE.Mesh(mergedGeomCache.get(key), vertexColorMaterial(0xdddddd, 0.6));
      mesh.castShadow = false; // held weapon: hero shadow is enough
      return mesh;
    }
    // grouped full weapon (~2-3 calls vs 5-7 primitives)
    const group = new THREE.Group();
    for (const part of groupedMeshes(assetName) || []) {
      const mesh = new THREE.Mesh(part.geometry,
        part.material || bucketMaterial(part.metal));
      mesh.castShadow = false;
      group.add(mesh);
    }
    return group;
  }
  if (hasAsset("rifle")) {
    // specific weapon GLB not generated yet: reuse the slice rifle, rescaled
    if (simple) {
      const key = "weaponMerged:rifle";
      if (!mergedGeomCache.has(key)) {
        mergedGeomCache.set(key, mergedGeometryOf(templates.get("rifle").scene));
      }
      const mesh = new THREE.Mesh(mergedGeomCache.get(key), vertexColorMaterial(0xdddddd, 0.6));
      mesh.scale.setScalar(scaleFor);
      mesh.castShadow = false;
      return mesh;
    }
    const group = new THREE.Group();
    for (const part of groupedMeshes("rifle") || []) {
      const mesh = new THREE.Mesh(part.geometry,
        part.material || bucketMaterial(part.metal));
      mesh.castShadow = false;
      group.add(mesh);
    }
    group.scale.setScalar(scaleFor);
    return group;
  }
  const mesh = new THREE.Mesh(proceduralGun(type), vertexColorMaterial(0xffffff, 0.6));
  mesh.castShadow = false;
  return mesh;
}
export const weaponAssetOk = (type) => hasAsset(WEAPON_ASSET[type]) || hasAsset("rifle");

// ---- buggy (body + separately spinning wheels) ----
export function makeBuggy() {
  const group = new THREE.Group();
  const wheels = [];
  const gltf = templates.get("buggy");
  if (gltf) {
    const info = normInfo("buggy");
    const wheelNodes = [];
    gltf.scene.traverse((o) => {
      if (/^wheel[_-]?[fr][lr]$/i.test(o.name || "")) wheelNodes.push(o);
    });
    const isUnderWheel = (obj) => {
      let p = obj;
      while (p) { if (wheelNodes.includes(p)) return true; p = p.parent; }
      return false;
    };
    // grouped body (wheel subtrees excluded; wheels re-added below as
    // spinning holders) — ~2-3 calls instead of one per primitive
    if (info) {
      const bodyInner = new THREE.Group();
      const parts = groupedMeshes("buggy", {
        cacheSuffix: "body",
        exclude: (o) => isUnderWheel(o),
      }) || [];
      for (const part of parts) {
        const mesh = new THREE.Mesh(part.geometry,
          part.material || bucketMaterial(part.metal));
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        bodyInner.add(mesh);
      }
      bodyInner.position.set(-info.center.x, -info.center.y, -info.center.z);
      const bodyWrap = new THREE.Group();
      if (info.scale !== 1) bodyWrap.scale.setScalar(info.scale);
      bodyWrap.add(bodyInner);
      group.add(bodyWrap);
    }
    gltf.scene.updateMatrixWorld(true);
    for (const node of wheelNodes) {
      const holder = new THREE.Group();
      const clone = node.clone(true);
      clone.position.set(0, 0, 0);
      clone.rotation.set(0, 0, 0);
      clone.scale.set(1, 1, 1);
      // recentre wheel geometry on its axle using its world bbox
      const geomParts = [];
      node.traverse((o) => {
        if (o.isMesh) {
          const g = o.geometry.clone().applyMatrix4(o.matrixWorld);
          geomParts.push({ g, mat: o.material });
        }
      });
      const bb = new THREE.Box3();
      for (const p of geomParts) { p.g.computeBoundingBox(); bb.union(p.g.boundingBox); }
      const centre = bb.getCenter(new THREE.Vector3());
      // one merged vertex-colour mesh per wheel (tyre + hub colours kept)
      const painted = geomParts.map((p) => {
        let g = p.g.index ? p.g.toNonIndexed() : p.g;
        g.translate(-centre.x, -centre.y, -centre.z);
        const keep = ["position", "normal", "uv"];
        for (const attr of Object.keys(g.attributes)) {
          if (!keep.includes(attr)) g.deleteAttribute(attr);
        }
        if (!g.attributes.uv) {
          g.setAttribute("uv", new THREE.BufferAttribute(
            new Float32Array(g.attributes.position.count * 2), 2));
        }
        if (!g.attributes.normal) g.computeVertexNormals();
        const color = materialColor(Array.isArray(p.mat) ? p.mat[0] : p.mat);
        const count = g.attributes.position.count;
        const colors = new Float32Array(count * 3);
        for (let i = 0; i < count; i++) {
          colors[i * 3] = color.r; colors[i * 3 + 1] = color.g; colors[i * 3 + 2] = color.b;
        }
        g.setAttribute("color", new THREE.BufferAttribute(colors, 3));
        return g;
      });
      const wheelMesh = new THREE.Mesh(
        mergeGeometries(painted, false), bucketMaterial(false));
      wheelMesh.castShadow = true;
      holder.add(wheelMesh);
      if (info) {
        holder.position.set(
          (centre.x - info.center.x) * info.scale,
          (centre.y - info.center.y) * info.scale,
          (centre.z - info.center.z) * info.scale);
        holder.scale.setScalar(info.scale);
      } else {
        holder.position.copy(centre);
      }
      group.add(holder);
      wheels.push({ holder, front: /f/i.test(node.name.replace(/wheel/i, "")) });
    }
    if (wheels.length) return { group, wheels, fallback: false };
    // GLB present but no wheel nodes: fall through to procedural buggy
    group.clear();
    wheels.length = 0;
  }
  // procedural buggy: forward -Z, origin ground centre
  const bodyParts = [
    box(1.7, 0.42, 3.1, 0, 0.62, 0, 0x8a6a34),
    box(1.6, 0.3, 1.1, 0, 0.95, 0.55, 0x74582a),
    box(1.5, 0.12, 0.9, 0, 1.42, 0.45, 0x3a3f45),
    cyl(0.045, 0.045, 1.35, 7, -0.72, 1.12, 0.02, 0x2c2f33, 0.25),
    cyl(0.045, 0.045, 1.35, 7, 0.72, 1.12, 0.02, 0x2c2f33, 0.25),
    cyl(0.045, 0.045, 1.35, 7, -0.72, 1.12, 0.88, 0x2c2f33, -0.18),
    cyl(0.045, 0.045, 1.35, 7, 0.72, 1.12, 0.88, 0x2c2f33, -0.18),
    box(1.45, 0.1, 0.5, 0, 0.78, -1.45, 0x2c2f33),
    box(0.34, 0.18, 0.08, -0.55, 0.72, -1.58, 0xf2d38a),
    box(0.34, 0.18, 0.08, 0.55, 0.72, -1.58, 0xf2d38a),
    box(0.7, 0.34, 0.5, -0.38, 0.92, 0.62, 0x33383e),
    box(0.7, 0.34, 0.5, 0.38, 0.92, 0.62, 0x33383e),
  ];
  const body = new THREE.Mesh(mergeParts(bodyParts), vertexColorMaterial(0xffffff, 0.55));
  body.castShadow = true; body.receiveShadow = true;
  group.add(body);
  const wheelGeom = mergeParts([
    cyl(0.42, 0.42, 0.3, 14, 0, 0, 0, 0x1e2124, 0, Math.PI / 2),
    cyl(0.2, 0.2, 0.32, 10, 0, 0, 0, 0x9aa0a6, 0, Math.PI / 2),
  ]);
  for (const [x, z, front] of [[-0.88, -1.08, true], [0.88, -1.08, true], [-0.88, 1.08, false], [0.88, 1.08, false]]) {
    const holder = new THREE.Group();
    holder.position.set(x, 0.42, z);
    const wheel = new THREE.Mesh(wheelGeom, vertexColorMaterial(0xffffff, 0.7));
    wheel.castShadow = true;
    holder.add(wheel);
    group.add(holder);
    wheels.push({ holder, front });
  }
  return { group, wheels, fallback: true };
}
