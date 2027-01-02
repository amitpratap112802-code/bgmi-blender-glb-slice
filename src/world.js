// Island world: terrain, water, roads, five towns of cloned GLB buildings,
// instanced trees/rocks/bushes, loot crates, colliders and the blue-zone
// wall. Buildings use full GLB clones near the camera and a merged
// single-mesh LOD at distance to hold the draw-call budget.
import * as THREE from "three";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { clamp, lerp, smoothstep, mulberry32, dist2d } from "./util.js";
import { cloneMerged, cloneRaw, instancedSource, assetCenter, hasAsset } from "./assets.js?v=20270102c";
import {
  ARCHETYPES, variationBoxes, worldColliders, groundHeightLocal,
  worldToLocal, localToWorld, insideLocal, zoneAt, routeWithin, lootSpots,
} from "./interiors.js";

// Enterable showcase building (Gate C): one instance in Pochinki, authored
// local coords in tools/blender/building_showcase.py. Door faces +Z (south).
export const SHOWCASE = { x: 14, z: 26, rotY: 0 };

export const MAP_HALF = 220;
export const TOWNS = [
  { name: "Pochinki", x: 0, z: 14, radius: 46, buildings: 12 },
  { name: "Georgopol", x: -122, z: -112, radius: 38, buildings: 8 },
  { name: "School", x: 98, z: -98, radius: 34, buildings: 7 },
  { name: "Military Base", x: 112, z: 118, radius: 40, buildings: 9 },
  { name: "Rozhok", x: -112, z: 104, radius: 36, buildings: 8 },
];
const POND = { x: 52, z: 58, r: 24 };
const ROAD_EDGES = [
  [0, 1], [0, 2], [0, 3], [0, 4], [1, 4], [2, 3],
];

export function heightAt(x, z) {
  let h = 1.7 * Math.sin(x * 0.017 + 1.3) * Math.cos(z * 0.015 - 0.7)
    + 1.15 * Math.sin(x * 0.043) * Math.sin(z * 0.039 + 2.0)
    + 0.45 * Math.sin(x * 0.11 + z * 0.09);
  // flatten near towns so buildings sit sensibly
  let flat = 1;
  for (const t of TOWNS) {
    const d = dist2d(x, z, t.x, t.z);
    flat = Math.min(flat, lerp(0.12, 1, smoothstep(t.radius * 0.8, t.radius + 46, d)));
  }
  h = 1.6 + h * flat;
  // pond depression
  const pd = dist2d(x, z, POND.x, POND.z);
  h -= 2.6 * Math.exp(-(pd * pd) / (POND.r * POND.r * 0.55));
  // sink into the sea at the island edge
  const r = Math.hypot(x, z);
  h = lerp(h, -4.5, smoothstep(198, 242, r));
  return h;
}

const BUILDING_VARIANTS = ["building", "building_b", "building_c", "building_d"];
const BUILDING_TINTS = [0xffffff, 0xf3e2c8, 0xdfe8ee, 0xf0d4c0, 0xe4ecd8, 0xece2f0];
const LOOT_COLORS = {
  weapon: 0xff8c2a, ammo: 0xffd23e, medkit: 0x3ee06a,
  drink: 0x2ac8e0, grenade: 0xe03a2a,
};

export class World {
  constructor(scene, quality = "HIGH") {
    this.scene = scene;
    this.quality = quality;
    this.buildings = []; // {group, full, merged, overlay, x, z, tier, inst}
    this.interiors = []; // placed archetype instances (43 town buildings)
    this.colliderGrid = new Map();
    this.buildingAABBs = [];
    this.loot = [];
    this.time = 0;
    this._tierTimer = 0;
    this._buildTerrain();
    this._buildRoads();
    this._buildTowns();
    this._buildShowcase();
    this._buildProps();
    this._buildZoneWall();
    this._buildClouds();
    this._buildMinimapBase();
    this.buggySpawns = [
      { x: 14, z: -6, heading: 0.4 },
      { x: -104, z: -96, heading: 2.2 },
      { x: 96, z: 102, heading: -1.1 },
    ];
  }

  // ---------- colliders ----------
  _gridKey(cx, cz) { return `${cx},${cz}`; }
  _addCollider(c) {
    const minCx = Math.floor((c.minX ?? c.x - c.r) / 16);
    const maxCx = Math.floor((c.maxX ?? c.x + c.r) / 16);
    const minCz = Math.floor((c.minZ ?? c.z - c.r) / 16);
    const maxCz = Math.floor((c.maxZ ?? c.z + c.r) / 16);
    for (let cx = minCx; cx <= maxCx; cx++) {
      for (let cz = minCz; cz <= maxCz; cz++) {
        const key = this._gridKey(cx, cz);
        if (!this.colliderGrid.has(key)) this.colliderGrid.set(key, []);
        this.colliderGrid.get(key).push(c);
      }
    }
    if (c.minX !== undefined) this.buildingAABBs.push(c);
  }
  _collidersNear(x, z) {
    const cx = Math.floor(x / 16), cz = Math.floor(z / 16);
    const out = [];
    for (let i = -1; i <= 1; i++) {
      for (let j = -1; j <= 1; j++) {
        const cell = this.colliderGrid.get(this._gridKey(cx + i, cz + j));
        if (cell) out.push(...cell);
      }
    }
    return out;
  }
  // Push a circle (pos.x/z, radius r) out of building AABBs and prop circles.
  resolveCollision(pos, r) {
    for (const c of this._collidersNear(pos.x, pos.z)) {
      if (c.rayOnly) continue;
      // Y-aware: a wall/floor only blocks bodies whose vertical span
      // overlaps it (lets the player stand on the showcase upper floor
      // above ground-floor furniture, and jump/land cleanly).
      if (c.minY !== undefined && pos.y !== undefined
        && (pos.y + 0.25 > c.maxY || pos.y + 1.6 < c.minY)) continue;
      if (c.minX !== undefined) {
        const nx = clamp(pos.x, c.minX, c.maxX);
        const nz = clamp(pos.z, c.minZ, c.maxZ);
        const dx = pos.x - nx, dz = pos.z - nz;
        const d2 = dx * dx + dz * dz;
        if (d2 < r * r) {
          if (d2 > 1e-6) {
            const d = Math.sqrt(d2);
            pos.x = nx + (dx / d) * r;
            pos.z = nz + (dz / d) * r;
          } else {
            // centre inside the box: push out along the smallest penetration
            const left = pos.x - c.minX, right = c.maxX - pos.x;
            const top = pos.z - c.minZ, bottom = c.maxZ - pos.z;
            const m = Math.min(left, right, top, bottom);
            if (m === left) pos.x = c.minX - r;
            else if (m === right) pos.x = c.maxX + r;
            else if (m === top) pos.z = c.minZ - r;
            else pos.z = c.maxZ + r;
          }
        }
      } else {
        const dx = pos.x - c.x, dz = pos.z - c.z;
        const rr = r + c.r;
        const d2 = dx * dx + dz * dz;
        if (d2 < rr * rr && d2 > 1e-6) {
          const d = Math.sqrt(d2);
          pos.x = c.x + (dx / d) * rr;
          pos.z = c.z + (dz / d) * rr;
        }
      }
    }
    const rr = Math.hypot(pos.x, pos.z);
    if (rr > 224) { pos.x *= 224 / rr; pos.z *= 224 / rr; }
  }
  // Ray vs building AABBs + terrain + tree trunks. Returns {dist, point} | null
  raycast(origin, dir, maxDist) {
    let best = null;
    for (const c of this.buildingAABBs) {
      let tmin = 0, tmax = maxDist;
      const axes = [
        [origin.x, dir.x, c.minX, c.maxX],
        [origin.y, dir.y, c.minY, c.maxY],
        [origin.z, dir.z, c.minZ, c.maxZ],
      ];
      let ok = true;
      for (const [o, d, lo, hi] of axes) {
        if (Math.abs(d) < 1e-8) {
          if (o < lo || o > hi) { ok = false; break; }
        } else {
          let t1 = (lo - o) / d, t2 = (hi - o) / d;
          if (t1 > t2) [t1, t2] = [t2, t1];
          tmin = Math.max(tmin, t1);
          tmax = Math.min(tmax, t2);
          if (tmin > tmax) { ok = false; break; }
        }
      }
      if (ok && tmin > 0.01 && (!best || tmin < best.dist)) {
        best = { dist: tmin, kind: "building" };
      }
    }
    // tree trunks / rocks: sample grid cells along the ray
    const steps = Math.ceil(maxDist / 10);
    const seen = new Set();
    for (let i = 1; i <= steps; i++) {
      const t = (i / steps) * maxDist;
      if (best && t > best.dist + 10) break;
      const px = origin.x + dir.x * t, pz = origin.z + dir.z * t;
      for (const c of this._collidersNear(px, pz)) {
        if (c.minX !== undefined || seen.has(c)) continue;
        seen.add(c);
        const ox = c.x - origin.x, oz = c.z - origin.z;
        const along = ox * dir.x + oz * dir.z;
        if (along < 0 || along > maxDist) continue;
        const perp2 = ox * ox + oz * oz - along * along;
        if (perp2 < c.r * c.r) {
          const yAt = origin.y + dir.y * along;
          if (yAt < heightAt(c.x, c.z) + (c.h || 3) && (!best || along < best.dist)) {
            best = { dist: along, kind: "prop" };
          }
        }
      }
    }
    // terrain: march and refine
    const step = 2.5;
    let prevT = 0;
    for (let t = step; t <= maxDist; t += step) {
      if (best && t > best.dist) break;
      const px = origin.x + dir.x * t;
      const py = origin.y + dir.y * t;
      const pz = origin.z + dir.z * t;
      if (py < heightAt(px, pz)) {
        let lo = prevT, hi = t;
        for (let k = 0; k < 8; k++) {
          const mid = (lo + hi) / 2;
          const my = origin.y + dir.y * mid;
          if (my < heightAt(origin.x + dir.x * mid, origin.z + dir.z * mid)) hi = mid;
          else lo = mid;
        }
        if (!best || hi < best.dist) best = { dist: hi, kind: "terrain" };
        break;
      }
      prevT = t;
    }
    if (best) {
      best.point = new THREE.Vector3(
        origin.x + dir.x * best.dist,
        origin.y + dir.y * best.dist,
        origin.z + dir.z * best.dist);
    }
    return best;
  }
  lineOfSight(a, b) {
    const dir = new THREE.Vector3().subVectors(b, a);
    const dist = dir.length();
    if (dist < 0.01) return true;
    dir.divideScalar(dist);
    for (const c of this.buildingAABBs) {
      let tmin = 0, tmax = dist;
      const axes = [
        [a.x, dir.x, c.minX, c.maxX],
        [a.y, dir.y, c.minY, c.maxY],
        [a.z, dir.z, c.minZ, c.maxZ],
      ];
      let ok = true;
      for (const [o, d, lo, hi] of axes) {
        if (Math.abs(d) < 1e-8) {
          if (o < lo || o > hi) { ok = false; break; }
        } else {
          let t1 = (lo - o) / d, t2 = (hi - o) / d;
          if (t1 > t2) [t1, t2] = [t2, t1];
          tmin = Math.max(tmin, t1);
          tmax = Math.min(tmax, t2);
          if (tmin > tmax) { ok = false; break; }
        }
      }
      if (ok && tmin < dist - 0.5 && tmax > 0.5) return false;
    }
    return true;
  }

  // ---------- construction ----------
  _buildTerrain() {
    const size = 640, seg = 120;
    const geom = new THREE.PlaneGeometry(size, size, seg, seg);
    geom.rotateX(-Math.PI / 2);
    const pos = geom.attributes.position;
    const colors = new Float32Array(pos.count * 3);
    const grassA = new THREE.Color(0x5d7d3c).convertSRGBToLinear();
    const grassB = new THREE.Color(0x7d9a4c).convertSRGBToLinear();
    const dry = new THREE.Color(0xa89a5e).convertSRGBToLinear();
    const sand = new THREE.Color(0xcbb98a).convertSRGBToLinear();
    const mud = new THREE.Color(0x6b5b40).convertSRGBToLinear();
    const tmp = new THREE.Color();
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i), z = pos.getZ(i);
      const h = heightAt(x, z);
      pos.setY(i, h);
      const n = 0.5 + 0.5 * Math.sin(x * 0.35 + Math.sin(z * 0.29) * 3.1)
        * Math.cos(z * 0.31 + Math.sin(x * 0.23) * 2.7);
      tmp.copy(grassA).lerp(grassB, n);
      if (n > 0.78) tmp.lerp(dry, (n - 0.78) * 2.4);
      if (h < 0.55) tmp.lerp(sand, smoothstep(0.55, -0.1, h));
      const pd = dist2d(x, z, POND.x, POND.z);
      if (pd < POND.r) tmp.lerp(mud, smoothstep(POND.r, POND.r * 0.4, pd) * 0.8);
      colors[i * 3] = tmp.r; colors[i * 3 + 1] = tmp.g; colors[i * 3 + 2] = tmp.b;
    }
    geom.setAttribute("color", new THREE.BufferAttribute(colors, 3));
    geom.computeVertexNormals();
    const terrain = new THREE.Mesh(geom, new THREE.MeshStandardMaterial({
      vertexColors: true, roughness: 1, metalness: 0,
    }));
    terrain.receiveShadow = true;
    this.scene.add(terrain);

    const water = new THREE.Mesh(
      new THREE.CircleGeometry(420, 48),
      new THREE.MeshStandardMaterial({
        color: 0x2a6d8f, roughness: 0.22, metalness: 0.15,
        transparent: true, opacity: 0.86,
      }));
    water.rotation.x = -Math.PI / 2;
    water.position.y = -0.55;
    this.scene.add(water);

    const pondY = heightAt(POND.x, POND.z) + 0.85;
    const pond = new THREE.Mesh(
      new THREE.CircleGeometry(POND.r * 0.72, 36),
      new THREE.MeshStandardMaterial({
        color: 0x35748f, roughness: 0.18, metalness: 0.12,
        transparent: true, opacity: 0.88,
      }));
    pond.rotation.x = -Math.PI / 2;
    pond.position.set(POND.x, pondY, POND.z);
    this.scene.add(pond);
    this.pondY = pondY;
  }

  _roadSegments() {
    const segs = [];
    for (const [a, b] of ROAD_EDGES) {
      segs.push([TOWNS[a].x, TOWNS[a].z, TOWNS[b].x, TOWNS[b].z]);
    }
    for (const t of TOWNS) {
      segs.push([t.x - t.radius, t.z, t.x + t.radius, t.z]);
      segs.push([t.x, t.z - t.radius, t.x, t.z + t.radius]);
    }
    return segs;
  }
  _buildRoads() {
    this.roadSegs = this._roadSegments();
    const parts = [];
    const width = 6.4;
    for (const [x1, z1, x2, z2] of this.roadSegs) {
      const len = dist2d(x1, z1, x2, z2);
      const steps = Math.max(2, Math.ceil(len / 7));
      const dx = (x2 - x1) / len, dz = (z2 - z1) / len;
      const px = -dz * width / 2, pz = dx * width / 2;
      for (let i = 0; i < steps; i++) {
        const t0 = i / steps, t1 = (i + 1) / steps;
        const ax = lerp(x1, x2, t0), az = lerp(z1, z2, t0);
        const bx = lerp(x1, x2, t1), bz = lerp(z1, z2, t1);
        const verts = new Float32Array([
          ax - px, heightAt(ax - px, az - pz) + 0.07, az - pz,
          ax + px, heightAt(ax + px, az + pz) + 0.07, az + pz,
          bx + px, heightAt(bx + px, bz + pz) + 0.07, bz + pz,
          ax - px, heightAt(ax - px, az - pz) + 0.07, az - pz,
          bx + px, heightAt(bx + px, bz + pz) + 0.07, bz + pz,
          bx - px, heightAt(bx - px, bz - pz) + 0.07, bz - pz,
        ]);
        const v0 = t0 * len / 9, v1 = t1 * len / 9;
        const g = new THREE.BufferGeometry();
        g.setAttribute("position", new THREE.BufferAttribute(verts, 3));
        g.setAttribute("uv", new THREE.BufferAttribute(
          new Float32Array([0, v0, 1, v0, 1, v1, 0, v0, 1, v1, 0, v1]), 2));
        g.computeVertexNormals();
        parts.push(g);
      }
    }
    const c = document.createElement("canvas");
    c.width = 128; c.height = 128;
    const g2 = c.getContext("2d");
    g2.fillStyle = "#43464a"; g2.fillRect(0, 0, 128, 128);
    for (let i = 0; i < 1600; i++) {
      const v = 56 + Math.random() * 30;
      g2.fillStyle = `rgb(${v},${v + 2},${v + 5})`;
      g2.fillRect(Math.random() * 128, Math.random() * 128, 2, 2);
    }
    g2.fillStyle = "#c8c2a8";
    g2.fillRect(60, 6, 8, 52); // centre dash
    g2.fillStyle = "rgba(220,216,200,0.55)";
    g2.fillRect(3, 0, 4, 128); g2.fillRect(121, 0, 4, 128);
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 4;
    const roads = new THREE.Mesh(mergeGeometries(parts, false),
      new THREE.MeshStandardMaterial({
        map: tex, roughness: 0.96,
        polygonOffset: true, polygonOffsetFactor: -2,
      }));
    roads.receiveShadow = true;
    this.scene.add(roads);
  }
  _distToRoad(x, z) {
    let best = Infinity;
    for (const [x1, z1, x2, z2] of this.roadSegs) {
      const dx = x2 - x1, dz = z2 - z1;
      const len2 = dx * dx + dz * dz;
      const t = clamp(((x - x1) * dx + (z - z1) * dz) / len2, 0, 1);
      best = Math.min(best, dist2d(x, z, x1 + dx * t, z1 + dz * t));
    }
    return best;
  }

  _buildTowns() {
    const rng = mulberry32(20261226);
    this.buildingSpots = []; // for loot placement
    for (const town of TOWNS) {
      let placed = 0, guard = 0;
      const taken = [];
      while (placed < town.buildings && guard++ < 400) {
        const ang = rng() * Math.PI * 2;
        const rad = rng.range(13, town.radius - 6);
        const x = town.x + Math.cos(ang) * rad;
        const z = town.z + Math.sin(ang) * rad;
        if (Math.abs(x - town.x) < 7.5 || Math.abs(z - town.z) < 7.5) continue; // keep streets clear
        if (dist2d(x, z, SHOWCASE.x, SHOWCASE.z) < 17) continue; // showcase plot reserved
        if (taken.some((p) => dist2d(x, z, p.x, p.z) < 15)) continue;
        taken.push({ x, z });
        const variant = BUILDING_VARIANTS[(placed + TOWNS.indexOf(town)) % 4];
        const rotSteps = rng.int(0, 3);
        // variant A door faces -Z in glTF; B/C/D doors face +Z. The
        // interior instance rotation is the effective front (+Z local).
        const rotY = rotSteps * Math.PI / 2 + (variant === "building" ? Math.PI : 0);
        const scale = rng.range(0.92, 1.28);
        const scaleY = scale * rng.range(0.9, 1.25);
        const tint = rng.pick(BUILDING_TINTS);
        const group = new THREE.Group();
        const y = heightAt(x, z) - 0.18;
        group.position.set(x, y, z);
        group.rotation.y = rotY;
        group.scale.set(scale, scaleY, scale);
        // Raw clone keeps authored local coords so GLB openings align
        // with interior collision/nav; merged LOD gets its bbox centre
        // added back for the same reason.
        const full = cloneRaw(variant);
        const merged = cloneMerged(variant, tint);
        const centre = assetCenter(variant);
        if (centre) merged.position.set(centre.x, 0, centre.z);
        merged.visible = false;
        const inst = {
          id: `B${this.interiors.length + 1}`, town: town.name, variant,
          x, y, z, rotY: rotY + (variant === "building" ? Math.PI : 0),
          scale, scaleY, seed: 0x1a2b3c + this.interiors.length * 7919, tint,
        };
        const overlay = this._interiorOverlay(inst);
        if (variant === "building") overlay.rotation.y = Math.PI;
        group.add(full, merged, overlay);
        this.scene.add(group);
        for (const c of worldColliders(inst)) this._addCollider(c);
        this.interiors.push(inst);
        const arch = ARCHETYPES[variant];
        const record = {
          group, full, merged, overlay, x, z, tier: "full", variant, inst,
          grace: 0, occupied: false,
        };
        this.buildings.push(record);
        this.buildingSpots.push({
          x, z, w: arch.w * scale, d: arch.d * scale, rotY: inst.rotY,
          town: town.name, inst,
        });
        placed++;
      }
    }
  }

  // Per-instance furniture/cover overlay: one merged vertex-colour mesh
  // (1 draw call) from the deterministic seed layout + town palette.
  _interiorOverlay(inst) {
    const { boxes } = variationBoxes(inst);
    const parts = [];
    for (const b of boxes) {
      const g = new THREE.BoxGeometry(
        b.maxX - b.minX, b.maxY - b.minY, b.maxZ - b.minZ).toNonIndexed();
      g.translate((b.minX + b.maxX) / 2, (b.minY + b.maxY) / 2, (b.minZ + b.maxZ) / 2);
      const c = new THREE.Color(b.color).convertSRGBToLinear();
      const n = g.attributes.position.count;
      const colors = new Float32Array(n * 3);
      for (let i = 0; i < n; i++) { colors[i * 3] = c.r; colors[i * 3 + 1] = c.g; colors[i * 3 + 2] = c.b; }
      g.setAttribute("color", new THREE.BufferAttribute(colors, 3));
      parts.push(g);
    }
    const mesh = new THREE.Mesh(mergeGeometries(parts, false),
      new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9 }));
    mesh.castShadow = false; // interior furniture: shadow pass saving
    mesh.receiveShadow = true;
    return mesh;
  }

  // ---- Gate C: enterable showcase building (one instance, Pochinki) ----
  // Colliders/floors/loot are coded against the authored local layout in
  // tools/blender/building_showcase.py (door +Z, ground walk y=0.15,
  // upper walk y=3.15, stair ramp x 3.55..4.65). Existing AABB collision
  // system extended with Y-awareness; Rapier not needed (documented).
  _buildShowcase() {
    const oy = heightAt(SHOWCASE.x, SHOWCASE.z) - 0.25;
    this.showcase = { x: SHOWCASE.x, z: SHOWCASE.z, oy };
    const group = new THREE.Group();
    const full = cloneRaw("building_showcase");
    const merged = cloneMerged("building_showcase", 0xe8dcc8);
    merged.position.set(0, 0, 0.69); // merged geom is bbox-centred
    merged.visible = false;
    group.add(full, merged);
    group.position.set(SHOWCASE.x, oy, SHOWCASE.z);
    this.scene.add(group);
    this.showcaseGroup = group;
    this.buildings.push({ group, full, merged, overlay: null, x: SHOWCASE.x, z: SHOWCASE.z,
      tier: "full", variant: "building_showcase", inst: null, showcase: true, grace: 0, occupied: false });
    const add = (minX, maxX, minY, maxY, minZ, maxZ, rayOnly = false) => {
      this._addCollider({
        minX: SHOWCASE.x + minX, maxX: SHOWCASE.x + maxX,
        minY: oy + minY, maxY: oy + maxY,
        minZ: SHOWCASE.z + minZ, maxZ: SHOWCASE.z + maxZ, rayOnly,
      });
    };
    // outer walls (front has door gap x -4..-2.8 y .15..2.45 and balcony
    // door gap x -3.75..-2.65 y 3.15..5.45)
    add(-5, -4, 0, 6.15, 3.75, 4);
    add(-4, -3.75, 0, 6.15, 3.75, 4);
    add(-3.75, -2.8, 2.45, 3.15, 3.75, 4); // lintel over front door
    add(-2.8, -2.65, 0, 6.15, 3.75, 4);
    add(-3.75, -2.65, 5.45, 6.15, 3.75, 4); // lintel over balcony door
    add(-2.65, 5, 0, 6.15, 3.75, 4);
    add(-5, 5, 0, 6.15, -4, -3.75); // back
    add(-5, -4.75, 0, 6.15, -3.75, 3.75); // west
    add(4.75, 5, 0, 6.15, -3.75, 3.75); // east
    // partition x .25-.45, doorway gap z -1.6..-0.6 both floors + lintels
    for (const [y0, y1, lintel] of [[0.15, 2.85, 2.35], [3.15, 5.85, 5.35]]) {
      add(0.25, 0.45, y0, y1, -3.71, -1.6);
      add(0.25, 0.45, y0, y1, -0.6, 3.71);
      add(0.25, 0.45, lintel, y1, -1.6, -0.6);
    }
    // floors/ceiling as ray-only slabs (bullets/LOS blocked, bodies use
    // groundHeightAt); upper slab excludes the stair opening
    add(-4.75, 3.45, 2.85, 3.15, -3.75, 3.75, true);
    add(3.45, 4.75, 2.85, 3.15, 1.6, 3.75, true);
    add(-4.75, 4.75, 5.85, 6.15, -3.75, 3.75, true);
    // stair handrail + opening guard rail + balcony rails
    add(3.5, 3.65, 0.15, 4.05, -2.35, 2.9);
    add(3.4, 3.5, 3.15, 4.05, -2.35, 1.6);
    add(-4.85, -1.7, 3.15, 4.05, 5.03, 5.15);
    add(-4.85, -4.73, 3.15, 4.05, 3.95, 5.15);
    add(-1.82, -1.7, 3.15, 4.05, 3.95, 5.15);
    // furniture cover AABBs (authored layout)
    const furniture = [
      [-0.62, 0.2, 0.15, 1.2, 0.12, 2.68], [-4.71, -4.31, 0.15, 2.15, -2.5, 0.5],
      [-3.2, -1.8, 0.15, 0.92, -1.2, -0.2], [-1.6, -0.8, 0.15, 1.59, 2.75, 3.55],
      [-2.85, -2.45, 0.15, 0.62, 1.15, 1.55],
      [0.7, 3.2, 0.15, 2.15, -3.68, -3.28], [0.6, 2.3, 0.15, 1.02, -2.7, -2.0],
      [0.75, 2.42, 0.15, 0.95, 2.75, 3.55], [0.85, 1.49, 0.15, 0.79, 2.01, 2.65],
      [2.55, 3.15, 0.15, 1.05, -3.55, -2.95],
      [-4.6, -2.6, 3.15, 4.1, -3.62, -2.2], [-4.6, -2.4, 3.15, 4.0, 2.8, 3.62],
      [-1.6, -0.4, 3.15, 3.92, -0.4, 0.6], [-0.45, 0.18, 3.15, 5.25, -3.62, -2.4],
      [-4.55, -3.91, 3.15, 3.79, -1.79, -1.15],
      [0.7, 2.7, 3.15, 4.1, -3.62, -2.5], [0.6, 2.0, 3.15, 3.92, 3.0, 3.62],
      [2.6, 3.3, 3.15, 4.39, 2.85, 3.55], [0.55, 0.95, 3.15, 5.05, -0.5, 1.5],
      [-2.35, -1.8, 3.15, 3.7, 4.4, 4.95],
    ];
    for (const f of furniture) add(...f);
    this.buildingSpots.push({
      x: SHOWCASE.x, z: SHOWCASE.z, w: 10.4, d: 9.8, rotY: 0,
      town: "Pochinki", showcase: true,
    });
  }

  // Walkable surface height: terrain, or showcase floors/stair ramp/
  // porch/balcony when inside its footprint. Picks the highest surface
  // at or below currentY + step tolerance so stairs/floors are climbable
  // and the stair opening can be fallen through.
  groundHeightAt(x, z, currentY = null) {
    const terrain = heightAt(x, z);
    // Archetype interiors: floors/stairs/mezzanine/thresholds.
    let bestInterior = null;
    for (const inst of this.interiors) {
      if (Math.abs(x - inst.x) > 9 || Math.abs(z - inst.z) > 9) continue;
      const l = worldToLocal(inst, x, currentY ?? inst.y, z);
      const curLocal = currentY === null ? null : (currentY - inst.y) / inst.scaleY;
      const g = groundHeightLocal(inst, l.x, l.z, curLocal);
      if (g !== null) {
        const wy = inst.y + g * inst.scaleY;
        if (bestInterior === null || wy > bestInterior) bestInterior = wy;
      }
    }
    if (bestInterior !== null && bestInterior >= terrain - 0.35) {
      // showcase check below can still win inside its own footprint
      const sc = this._showcaseGround(x, z, currentY, terrain);
      return sc !== null ? Math.max(sc, bestInterior) : bestInterior;
    }
    const sc = this._showcaseGround(x, z, currentY, terrain);
    return sc !== null ? sc : terrain;
  }
  _showcaseGround(x, z, currentY, terrain) {
    if (!this.showcase) return null;
    const lx = x - SHOWCASE.x, lz = z - SHOWCASE.z;
    if (Math.abs(lx) > 5.6 || lz < -4.6 || lz > 6.0) return null;
    const oy = this.showcase.oy;
    const cand = [];
    if (lx >= -4.85 && lx <= 0.45 && lz >= 3.95 && lz <= 5.25) cand.push(oy + 0.15); // porch
    if (lx >= -4.05 && lx <= -2.75 && lz > 5.25 && lz <= 5.58) cand.push(oy + 0.075); // step
    if (Math.abs(lx) <= 4.75 && Math.abs(lz) <= 3.75) {
      cand.push(oy + 0.15); // ground floor
      const inOpening = lx > 3.45 && lz < 1.6 && lz > -2.35;
      if (!inOpening) cand.push(oy + 3.15); // upper floor + stair-top landing
      if (lx >= 3.5 && lx <= 4.7 && lz >= -3.75 && lz <= 2.95) {
        cand.push(oy + 0.15 + clamp((2.9 - lz) / 5.53, 0, 1) * 3.0); // stair ramp
      }
    }
    if (lx >= -4.85 && lx <= -1.7 && lz >= 3.95 && lz <= 5.15) cand.push(oy + 3.15); // balcony
    if (!cand.length) return null;
    const limit = (currentY === null ? terrain : currentY) + 0.6;
    const ok = cand.filter((y) => y <= limit);
    return ok.length ? Math.max(...ok, terrain) : null;
  }

  insideShowcase(x, z, y = null) {
    const lx = x - SHOWCASE.x, lz = z - SHOWCASE.z;
    if (Math.abs(lx) > 4.75 || Math.abs(lz) > 3.75) return false;
    if (y !== null && this.showcase && y > this.showcase.oy + 6.3) return false;
    return true;
  }

  // Which enterable building contains a position, if any.
  // Returns {inst} for archetypes, {showcase:true}, or null.
  buildingAt(x, z, y = null) {
    for (const inst of this.interiors) {
      if (Math.abs(x - inst.x) > 9 || Math.abs(z - inst.z) > 9) continue;
      const l = worldToLocal(inst, x, y ?? inst.y, z);
      if (insideLocal(inst, l.x, l.y, l.z)) return { inst, zone: zoneAt(inst, l.x, l.y, l.z) };
    }
    if (this.insideShowcase(x, z, y)) return { showcase: true, zone: "showcase" };
    return null;
  }
  // General bot route between any two positions, entering/exiting
  // buildings through doors and stairs. Returns [] for a clear direct
  // outdoor/same-zone move (caller steers directly).
  routeBetween(from, to) {
    const a = this.buildingAt(from.x, from.z, from.y);
    const b = this.buildingAt(to.x, to.z, to.y);
    const sameBuilding = a && b && ((a.inst && a.inst === b.inst) || (a.showcase && b.showcase));
    if (!a && !b) return [];
    if (sameBuilding) {
      if (a.showcase) {
        return Math.abs(from.y - to.y) > 1.8 ? this.showcaseRoute(from, to) : [];
      }
      return a.zone === b.zone ? [] : routeWithin(a.inst, from, to);
    }
    const route = [];
    if (a) {
      const exit = a.showcase
        ? { x: SHOWCASE.x - 3.4, y: this.showcase.oy + 0.15, z: SHOWCASE.z + 7.2 }
        : localToWorld(a.inst, ARCHETYPES[a.inst.variant].door.x, 0.12,
            ARCHETYPES[a.inst.variant].d / 2 + 2.6);
      route.push(...(a.showcase ? this.showcaseRoute(from, exit) : routeWithin(a.inst, from, exit)));
      if (!b) { route.push({ x: to.x, y: to.y, z: to.z }); return route; }
    }
    if (b) {
      const entryFrom = route.length ? route[route.length - 1] : from;
      route.push(...(b.showcase ? this.showcaseRoute(entryFrom, to) : routeWithin(b.inst, entryFrom, to)));
    }
    return route;
  }
  // A random indoor loot/visit target inside a random building near a
  // town (bot enter-for-loot decisions), or null.
  indoorTarget(rng, nearTown = null) {
    const pool = nearTown
      ? this.interiors.filter((i) => i.town === nearTown)
      : this.interiors;
    if (!pool.length) return null;
    const inst = rng.pick(pool);
    const spots = lootSpots(inst);
    const s = rng.pick(spots);
    return { x: s.x, y: s.y, z: s.z, inst };
  }

  // Waypoint route into/through/out of the showcase building for bots.
  // Points are world coords; route goes door -> shop -> partition door ->
  // storage corridor -> stair foot -> top -> upper rooms (and reverse).
  showcaseRoute(from, to) {
    const oy = this.showcase ? this.showcase.oy : heightAt(SHOWCASE.x, SHOWCASE.z);
    const P = (lx, ly, lz) => ({
      x: SHOWCASE.x + lx, y: oy + ly, z: SHOWCASE.z + lz,
    });
    // Canonical zone chain; route is the slice between the two zones.
    const zones = ["outside", "groundWest", "groundEast", "upperEast", "upperWest"];
    const legs = [
      [P(-3.4, 0.15, 6.4), P(-3.4, 0.15, 4.6), P(-3.4, 0.15, 2.6)],
      [P(-1.2, 0.15, -1.1), P(0.35, 0.15, -1.1), P(1.6, 0.15, -1.1)],
      [P(2.95, 0.15, 1.6), P(2.95, 0.15, 3.45), P(4.1, 0.15, 3.45), P(4.1, 1.65, 0.1),
       P(4.1, 3.15, -2.9), P(2.9, 3.15, -3.0)],
      [P(1.6, 3.15, -1.1), P(0.35, 3.15, -1.1), P(-1.2, 3.15, -1.1)],
    ];
    const zoneOf = (pos) => {
      if (!this.insideShowcase(pos.x, pos.z, pos.y)) return 0;
      const upper = pos.y > oy + 2.2;
      const west = pos.x < SHOWCASE.x + 0.35;
      return upper ? (west ? 4 : 3) : (west ? 1 : 2);
    };
    const a = zoneOf(from), b = zoneOf(to);
    let route = [];
    if (a < b) {
      for (let i = a; i < b; i++) route.push(...legs[i]);
    } else if (a > b) {
      for (let i = a - 1; i >= b; i--) route.push(...[...legs[i]].reverse());
    }
    route.push({ x: to.x, y: to.y, z: to.z });
    return route;
  }

  _scatter(rng, count, { minTownDist = 0, roadClear = 5 } = {}) {
    const points = [];
    let guard = 0;
    while (points.length < count && guard++ < count * 30) {
      const ang = rng() * Math.PI * 2;
      const rad = Math.sqrt(rng()) * 206;
      const x = Math.cos(ang) * rad, z = Math.sin(ang) * rad;
      if (heightAt(x, z) < 0.25) continue;
      if (dist2d(x, z, POND.x, POND.z) < POND.r * 0.8) continue;
      if (TOWNS.some((t) => dist2d(x, z, t.x, t.z) < minTownDist)) continue;
      if (Math.abs(x - SHOWCASE.x) < 9 && Math.abs(z - SHOWCASE.z) < 9) continue;
      if (this._distToRoad(x, z) < roadClear) continue;
      points.push({ x, z });
    }
    return points;
  }
  _instanced(name, points, rng, scaleRange, { collideR = 0, collideH = 3 } = {}) {
    const sources = instancedSource(name);
    const meshes = [];
    const dummy = new THREE.Object3D();
    const matrices = points.map((p) => {
      const s = rng.range(scaleRange[0], scaleRange[1]);
      dummy.position.set(p.x, heightAt(p.x, p.z) - 0.08, p.z);
      dummy.rotation.set(0, rng() * Math.PI * 2, 0);
      dummy.scale.set(s, s * rng.range(0.9, 1.15), s);
      dummy.updateMatrix();
      if (collideR > 0) {
        this._addCollider({ x: p.x, z: p.z, r: collideR * s, h: collideH * s });
      }
      return dummy.matrix.clone();
    });
    for (const src of sources) {
      const mesh = new THREE.InstancedMesh(src.geometry, src.material, points.length);
      matrices.forEach((m, i) => mesh.setMatrixAt(i, m));
      mesh.castShadow = false; // instanced props: shadow-pass triangle saving
      mesh.receiveShadow = true;
      mesh.instanceMatrix.needsUpdate = true;
      mesh.frustumCulled = false;
      this.scene.add(mesh);
      meshes.push(mesh);
    }
    return meshes;
  }
  _buildProps() {
    const rng = mulberry32(777);
    const treePts = this._scatter(rng, 270, { minTownDist: 17, roadClear: 5.5 });
    this.treeMeshes = this._instanced("tree", treePts, rng, [0.8, 1.35],
      { collideR: 0.38, collideH: 5 });
    const rockPts = this._scatter(rng, 100, { minTownDist: 10, roadClear: 4.5 });
    this.rockMeshes = this._instanced("rock", rockPts, rng, [0.7, 1.9],
      { collideR: 0.75, collideH: 1.4 });
    // bushes: procedural instanced blobs (1 draw call)
    const bushPts = this._scatter(rng, 170, { minTownDist: 8, roadClear: 4 });
    const bushGeom = new THREE.IcosahedronGeometry(0.85, 1);
    bushGeom.scale(1.2, 0.62, 1.2);
    const bushMat = new THREE.MeshStandardMaterial({ color: 0x49683a, roughness: 1 });
    const bushes = new THREE.InstancedMesh(bushGeom, bushMat, bushPts.length);
    const dummy = new THREE.Object3D();
    bushPts.forEach((p, i) => {
      const s = rng.range(0.55, 1.15);
      dummy.position.set(p.x, heightAt(p.x, p.z) + 0.28 * s, p.z);
      dummy.rotation.y = rng() * Math.PI * 2;
      dummy.scale.setScalar(s);
      dummy.updateMatrix();
      bushes.setMatrixAt(i, dummy.matrix);
    });
    bushes.instanceMatrix.needsUpdate = true;
    bushes.frustumCulled = false;
    bushes.castShadow = false;
    this.scene.add(bushes);
    this.bushMesh = bushes;
    this.propCounts = {
      tree: treePts.length, rock: rockPts.length, bush: bushPts.length,
    };
    this.setQuality(this.quality);
  }

  _buildZoneWall() {
    const geom = new THREE.CylinderGeometry(1, 1, 130, 64, 1, true);
    const mat = new THREE.MeshBasicMaterial({
      color: 0x2a7fff, transparent: true, opacity: 0.16,
      side: THREE.DoubleSide, depthWrite: false, fog: false,
    });
    this.zoneWall = new THREE.Mesh(geom, mat);
    this.zoneWall.position.y = 60;
    this.zoneWall.renderOrder = 5;
    this.zoneWall.frustumCulled = false;
    this.scene.add(this.zoneWall);
    this.setZone(0, 0, 320);
  }
  setZone(x, z, radius) {
    this.zoneWall.position.x = x;
    this.zoneWall.position.z = z;
    this.zoneWall.scale.set(radius, 1, radius);
    this.zoneWall.visible = radius < 315;
  }

  _buildClouds() {
    const rng = mulberry32(4242);
    const geom = new THREE.SphereGeometry(1, 10, 7);
    geom.scale(1, 0.32, 1);
    const mat = new THREE.MeshBasicMaterial({
      color: 0xffffff, transparent: true, opacity: 0.5, fog: false,
    });
    this.clouds = new THREE.InstancedMesh(geom, mat, 34);
    this.cloudData = [];
    const dummy = new THREE.Object3D();
    for (let i = 0; i < 34; i++) {
      const c = {
        x: rng.range(-320, 320), y: rng.range(90, 120), z: rng.range(-320, 320),
        s: rng.range(10, 24),
      };
      this.cloudData.push(c);
      dummy.position.set(c.x, c.y, c.z);
      dummy.scale.set(c.s, c.s * 0.5, c.s * rng.range(0.6, 1));
      dummy.rotation.y = rng() * Math.PI;
      dummy.updateMatrix();
      this.clouds.setMatrixAt(i, dummy.matrix);
    }
    this.clouds.instanceMatrix.needsUpdate = true;
    this.clouds.frustumCulled = false;
    this.scene.add(this.clouds);
  }

  _buildMinimapBase() {
    const S = 440;
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = S;
    const g = canvas.getContext("2d");
    const toMap = (v) => ((v + MAP_HALF) / (MAP_HALF * 2)) * S;
    g.fillStyle = "#2a6d8f";
    g.fillRect(0, 0, S, S);
    const cell = 4;
    for (let py = 0; py < S; py += cell) {
      for (let px = 0; px < S; px += cell) {
        const x = (px / S) * MAP_HALF * 2 - MAP_HALF;
        const z = (py / S) * MAP_HALF * 2 - MAP_HALF;
        const h = heightAt(x, z);
        if (h < -0.2) continue;
        g.fillStyle = h < 0.5 ? "#cbb98a" : h < 2.2 ? "#6d8f47" : h < 3.4 ? "#7d9a4c" : "#93a85e";
        g.fillRect(px, py, cell, cell);
      }
    }
    g.fillStyle = "#35748f";
    g.beginPath();
    g.arc(toMap(POND.x), toMap(POND.z), POND.r * 0.72, 0, Math.PI * 2);
    g.fill();
    g.strokeStyle = "rgba(70,72,76,0.9)";
    g.lineWidth = 3;
    for (const [x1, z1, x2, z2] of this.roadSegs) {
      g.beginPath();
      g.moveTo(toMap(x1), toMap(z1));
      g.lineTo(toMap(x2), toMap(z2));
      g.stroke();
    }
    g.fillStyle = "rgba(90,80,70,0.85)";
    for (const b of this.buildingSpots) {
      g.fillRect(toMap(b.x) - 2.5, toMap(b.z) - 2.5, 5, 5);
    }
    g.font = "bold 12px 'Segoe UI', sans-serif";
    g.textAlign = "center";
    for (const t of TOWNS) {
      g.fillStyle = "rgba(0,0,0,0.55)";
      g.fillText(t.name, toMap(t.x) + 1, toMap(t.z) - t.radius * 0.62 + 1);
      g.fillStyle = "#ffffff";
      g.fillText(t.name, toMap(t.x), toMap(t.z) - t.radius * 0.62);
    }
    this.minimapBase = canvas;
  }

  // ---------- loot ----------
  resetLoot(seed) {
    const rng = mulberry32(seed);
    if (this.lootGroup) {
      this.scene.remove(this.lootGroup);
      this.lootGroup = null;
    }
    this.loot = [];
    const addItem = (x, z, forced = null) => {
      const roll = rng();
      let type, subtype = null, amount = 1;
      if (forced) { type = forced.type; subtype = forced.subtype; amount = forced.amount || 1; }
      else if (roll < 0.34) {
        type = "weapon";
        const w = rng();
        subtype = w < 0.4 ? "ar" : w < 0.7 ? "smg" : w < 0.9 ? "shotgun" : "sniper";
      } else if (roll < 0.56) { type = "ammo"; amount = rng.int(20, 40); }
      else if (roll < 0.72) { type = "medkit"; }
      else if (roll < 0.84) { type = "drink"; }
      else if (roll < 0.94) { type = "grenade"; amount = rng.int(1, 2); }
      else { type = "weapon"; subtype = rng.chance(0.5) ? "ar" : "smg"; }
      const y = heightAt(x, z);
      this.loot.push({
        id: this.loot.length, x, z, y, type, subtype, amount, taken: false,
        label: lootLabel(type, subtype, amount),
      });
    };
    // Building loot economy (~160 total): indoor spots per archetype
    // (house 1, shop-house/warehouse 2, block 2) + showcase 6 = ~82
    // indoors; 1 outdoor doorstep item per building + a second for
    // ~11 buildings = ~54 outdoors; town/scatter below adds 24.
    // Indoor share of building loot ~= 60% (GPT target 55-65%).
    let outdoorExtra = 11;
    for (const b of this.buildingSpots) {
      if (b.showcase || !b.inst) continue;
      const spots = lootSpots(b.inst);
      const indoorCount = b.inst.variant === "building_b" ? 1 : 2;
      const shuffled = [...spots].sort(() => rng() - 0.5);
      // prefer one ground + one upper spot where the archetype has both
      const chosen = [];
      for (const sp of shuffled) {
        if (chosen.length >= indoorCount) break;
        if (chosen.some((c) => c.local.floor === sp.local.floor)
          && shuffled.some((o) => o.local.floor !== sp.local.floor && !chosen.includes(o))) continue;
        chosen.push(sp);
      }
      for (const sp of chosen) {
        const roll = rng();
        const forced = roll < 0.4
          ? { type: "weapon", subtype: rng.pick(["ar", "smg", "shotgun", "sniper"]) }
          : null;
        const before = this.loot.length;
        addItem(sp.x, sp.z, forced);
        const item = this.loot[before];
        item.y = sp.y;
        item.interior = true;
        item.buildingId = b.inst.id;
      }
      const outdoorCount = 1 + (outdoorExtra > 0 && rng.chance(0.3) ? (outdoorExtra--, 1) : 0);
      for (let i = 0; i < outdoorCount; i++) {
        const door = localToWorld(b.inst,
          ARCHETYPES[b.inst.variant].door.x + rng.range(-1.6, 1.6), 0,
          ARCHETYPES[b.inst.variant].d / 2 + rng.range(1.3, 2.4));
        addItem(door.x, door.z);
      }
    }
    // Showcase interior loot on real surfaces (authored local spots)
    if (this.showcase) {
      const oy = this.showcase.oy;
      const spots = [
        [-0.2, 1.22, 2.48, { type: "weapon", subtype: "ar" }],
        [-2.5, 0.94, -0.7, { type: "ammo", amount: 40 }],
        [-1.2, 1.61, 3.15, { type: "medkit" }],
        [1.55, 1.04, -2.35, { type: "weapon", subtype: "shotgun" }],
        [3.0, 0.17, 3.15, { type: "grenade", amount: 2 }],
        [-1.0, 3.94, 0.1, { type: "weapon", subtype: "sniper" }],
        [1.3, 3.94, 3.2, { type: "ammo", amount: 30 }],
        [2.95, 4.41, 3.2, { type: "weapon", subtype: "smg" }],
      ];
      for (const [lx, ly, lz, forced] of spots) {
        const x = SHOWCASE.x + lx, z = SHOWCASE.z + lz;
        this.loot.push({
          id: this.loot.length, x, z, y: oy + ly,
          type: forced.type, subtype: forced.subtype || null,
          amount: forced.amount || 1, taken: false,
          label: lootLabel(forced.type, forced.subtype, forced.amount || 1),
          interior: true,
        });
      }
    }
    for (const t of TOWNS) {
      addItem(t.x + rng.range(-6, 6), t.z + rng.range(-6, 6), { type: "weapon", subtype: "ar" });
      addItem(t.x + rng.range(-8, 8), t.z + rng.range(-8, 8), { type: "medkit" });
    }
    for (let i = 0; i < 14; i++) {
      const p = this._scatter(rng, 1, { minTownDist: 30, roadClear: 3 })[0];
      if (p) addItem(p.x, p.z);
    }
    this._buildLootVisuals();
  }
  addLootDrop(x, z, items) {
    for (const it of items) {
      const ox = x + (Math.random() - 0.5) * 2.4;
      const oz = z + (Math.random() - 0.5) * 2.4;
      this.loot.push({
        id: this.loot.length, x: ox, z: oz, y: heightAt(ox, oz),
        type: it.type, subtype: it.subtype || null, amount: it.amount || 1,
        taken: false, label: lootLabel(it.type, it.subtype, it.amount || 1),
        dynamic: true,
      });
    }
    this._buildLootVisuals();
  }
  _buildLootVisuals() {
    if (this.lootGroup) this.scene.remove(this.lootGroup);
    this.lootGroup = new THREE.Group();
    const capacity = Math.max(1, this.loot.length);
    const crateSources = instancedSource("crate");
    this.crateMeshes = crateSources.map((src) => {
      const mesh = new THREE.InstancedMesh(src.geometry, src.material, capacity);
      mesh.castShadow = false; // loot crates: shadow pass saving
      mesh.frustumCulled = false;
      mesh.count = 0;
      this.lootGroup.add(mesh);
      return mesh;
    });
    const iconGeom = new THREE.OctahedronGeometry(0.21);
    const iconMat = new THREE.MeshBasicMaterial({ toneMapped: false });
    this.iconMesh = new THREE.InstancedMesh(iconGeom, iconMat, capacity);
    this.iconMesh.frustumCulled = false;
    this.iconMesh.count = 0;
    this.lootGroup.add(this.iconMesh);
    this.scene.add(this.lootGroup);
    this.visibleLoot = [];
    this._refreshLootVisuals(this._lootFocus || { x: 0, z: 0 });
  }
  // Only loot near the focus is submitted for drawing (80 m HIGH /
  // 55 m LOW); instanced lists are compacted so far crates cost nothing.
  _refreshLootVisuals(focus) {
    if (!this.iconMesh) return;
    this._lootFocus = { x: focus.x, z: focus.z };
    const lootDist = this.quality === "HIGH" ? 80 : 55;
    this.visibleLoot = this.loot.filter((item) =>
      !item.taken && dist2d(focus.x, focus.z, item.x, item.z) < lootDist);
    const dummy = new THREE.Object3D();
    for (const mesh of this.crateMeshes) {
      this.visibleLoot.forEach((item, i) => {
        dummy.position.set(item.x, item.y, item.z);
        dummy.rotation.set(0, (item.id * 0.7) % Math.PI, 0);
        dummy.scale.setScalar(1);
        dummy.updateMatrix();
        mesh.setMatrixAt(i, dummy.matrix);
      });
      mesh.count = this.visibleLoot.length;
      mesh.instanceMatrix.needsUpdate = true;
    }
    const color = new THREE.Color();
    this.visibleLoot.forEach((item, i) => {
      item._visIdx = i;
      this.iconMesh.setColorAt(i, color.setHex(LOOT_COLORS[item.type] || 0xffffff));
      this._setIconMatrix(item, i, this.time);
    });
    this.iconMesh.count = this.visibleLoot.length;
    if (this.iconMesh.instanceColor) this.iconMesh.instanceColor.needsUpdate = true;
    this.iconMesh.instanceMatrix.needsUpdate = true;
  }
  _setIconMatrix(item, i, t) {
    const dummy = World._dummy || (World._dummy = new THREE.Object3D());
    const bob = Math.sin(t * 2.6 + item.id * 1.7) * 0.09;
    dummy.position.set(item.x, item.y + 1.05 + bob, item.z);
    dummy.rotation.set(0, t * 1.8 + item.id, 0);
    dummy.scale.setScalar(1);
    dummy.updateMatrix();
    this.iconMesh.setMatrixAt(i, dummy.matrix);
  }
  takeLoot(item) {
    item.taken = true;
    this._refreshLootVisuals(this._lootFocus || item);
  }
  nearestLoot(x, z, maxDist, y = null) {
    let best = null, bestD = maxDist;
    for (const item of this.loot) {
      if (item.taken) continue;
      if (y !== null && Math.abs(item.y - y) > 2.2) continue; // other floor
      const d = dist2d(x, z, item.x, item.z);
      if (d < bestD) { bestD = d; best = item; }
    }
    return best;
  }

  setQuality(quality) {
    this.quality = quality;
    const frac = quality === "HIGH" ? 1 : 0.45;
    const apply = (meshes, total) => {
      if (!meshes) return;
      for (const m of meshes) m.count = Math.max(1, Math.floor(total * frac));
    };
    apply(this.treeMeshes, this.propCounts?.tree || 0);
    apply(this.rockMeshes, this.propCounts?.rock || 0);
    if (this.bushMesh) this.bushMesh.count = Math.floor((this.propCounts?.bush || 0) * frac);
  }

  update(dt, focusPos, occupants = null) {
    this.time += dt;
    this._tierTimer -= dt;
    if (this._tierTimer <= 0) {
      this._tierTimer = 0.4;
      const high = this.quality === "HIGH";
      const fullDist = high ? 38 : 26;
      const hideDist = high ? 210 : 135;
      const interiorDist = high ? 48 : 34;
      const maxFull = high ? 2 : 1;
      // occupancy: player focus + bot positions; an occupied building's
      // interior never unloads (grace period after the last occupant)
      const occ = occupants && occupants.length ? occupants : [focusPos];
      for (const b of this.buildings) {
        b.occupied = occ.some((o) => {
          const at = this.buildingAt(o.x, o.z, o.y);
          return at && ((b.inst && at.inst === b.inst) || (b.showcase && at.showcase));
        });
        if (b.occupied) b.grace = 4;
        else b.grace = Math.max(0, (b.grace || 0) - 0.4);
      }
      const ranked = [...this.buildings]
        .map((b) => ({ b, d: dist2d(focusPos.x, focusPos.z, b.x, b.z) }))
        .sort((p, q) => p.d - q.d);
      ranked.forEach(({ b, d }, rank) => {
        const tier = rank < maxFull && d < fullDist ? "full"
          : d < hideDist ? "merged" : "hidden";
        b.tier = tier;
        b.full.visible = tier === "full";
        b.merged.visible = tier === "merged";
        b.group.visible = tier !== "hidden" || b.occupied || b.grace > 0;
        if (b.overlay) {
          b.overlay.visible = b.group.visible
            && (d < interiorDist || b.occupied || b.grace > 0);
        }
        b.streamDist = d;
      });
      this._refreshLootVisuals(focusPos);
      // cloud drift
      const dummy = new THREE.Object3D();
      this.cloudData.forEach((c, i) => {
        c.x += dt * 1.1;
        if (c.x > 340) c.x = -340;
        dummy.position.set(c.x, c.y, c.z);
        dummy.scale.set(c.s, c.s * 0.5, c.s * 0.8);
        dummy.updateMatrix();
        this.clouds.setMatrixAt(i, dummy.matrix);
      });
      this.clouds.instanceMatrix.needsUpdate = true;
    }
    if (this.iconMesh && this.visibleLoot?.length) {
      for (const item of this.visibleLoot) {
        this._setIconMatrix(item, item._visIdx, this.time);
      }
      this.iconMesh.instanceMatrix.needsUpdate = true;
    }
    if (this.zoneWall.visible) {
      this.zoneWall.material.opacity = 0.13 + Math.sin(this.time * 2.2) * 0.035;
    }
  }
}

export function lootLabel(type, subtype, amount) {
  switch (type) {
    case "weapon":
      return { ar: "AR Rifle", smg: "SMG", sniper: "Sniper Rifle", shotgun: "Shotgun" }[subtype] || "Weapon";
    case "ammo": return `Ammo ×${amount}`;
    case "medkit": return "Medkit";
    case "drink": return "Energy Drink";
    case "grenade": return `Frag Grenade ×${amount}`;
    default: return type;
  }
}
export { hasAsset };
