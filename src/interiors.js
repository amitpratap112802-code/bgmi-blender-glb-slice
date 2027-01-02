// Data-driven interior system for every town building.
//
// Four reusable archetypes match the four Blender GLB variants. The GLBs
// carry the shell with real door/window openings, partitions, stairs and
// base furniture; this module carries the matching collision, floor,
// navigation, loot and per-instance variation data in the same local
// coordinates, transformed per placed instance (position, 90-degree
// rotation steps, uniform XZ scale, separate Y scale).
//
// Local convention: x = width, z = depth, front/door wall at z = +d/2,
// y = 0 at ground. Variant A ("building") is authored with its door
// facing -Z in glTF space; the placement code adds PI to its rotation so
// the effective front matches this convention.
import { clamp, mulberry32 } from "./util.js";

export const ARCHETYPES = {
  building: {
    // GLB front faces -Z; JS local front is +Z, so this archetype is
    // the exact mirror (x,z) of the authored GLB layout: door west,
    // shop east, stair lane west rising back->front.
    label: "2-storey shop-house", w: 8, d: 6, height: 6, floors: [0, 3],
    door: { x: -1.15, w: 1.1, h: 2.42 },
    frontOpenings: [
      { x: 1.9, w: 3.0, sill: 0.5, top: 2.56, kind: "shop" },
      { x: -2.9, w: 1.2, sill: 0.9, top: 2.54, kind: "window" },
      { x: -2.3, w: 1.2, sill: 3.9, top: 5.4, kind: "window" },
      { x: 0, w: 1.2, sill: 3.12, top: 5.4, kind: "balcony" },
      { x: 2.3, w: 1.2, sill: 3.9, top: 5.4, kind: "window" },
    ],
    backOpenings: [
      { x: 2.2, w: 1.2, sill: 1.1, top: 2.4 },
      { x: 2.2, w: 1.2, sill: 4.1, top: 5.4 }, { x: -1.6, w: 1.2, sill: 4.1, top: 5.4 },
    ],
    sideOpenings: [
      { z: -0.8, w: 1.1, sill: 1.15, top: 2.45 }, { z: -0.8, w: 1.1, sill: 4.0, top: 5.3 },
    ],
    partitionX: -0.35, partitionGapZ: 1.1,
    partitionZ: [[-2.75, 2.75], [-2.75, 2.05]],
    stairs: [{ floor: 0, x0: -3.75, x1: -2.65, zBottom: -1.9, zTop: 2.3, rise: 3 }],
  },
  building_b: {
    label: "1-storey house", w: 7, d: 5.5, height: 3.1, floors: [0],
    door: { x: 0, w: 1.1, h: 2.35 },
    frontOpenings: [
      { x: -2.1, w: 1.3, sill: 1.0, top: 2.4, kind: "window" },
      { x: 2.1, w: 1.3, sill: 1.0, top: 2.4, kind: "window" },
    ],
    backOpenings: [
      { x: -2.0, w: 1.2, sill: 1.05, top: 2.35 }, { x: 1.9, w: 1.2, sill: 1.05, top: 2.35 },
    ],
    sideOpenings: [{ z: 1.5, w: 0.9, sill: 1.05, top: 2.35 }, { z: -0.6, w: 1.1, sill: 1.05, top: 2.35 }],
    partitionX: 0.35, partitionGapZ: -0.9, partitionZ: [[-2.5, 1.8]],
    stairs: [],
  },
  building_c: {
    label: "3-storey block", w: 8, d: 7, height: 9, floors: [0, 3, 6],
    door: { x: 0, w: 1.2, h: 2.4 },
    frontOpenings: [
      { x: -2.6, w: 1.4, sill: 1.0, top: 2.4, kind: "window" },
      { x: 2.6, w: 1.4, sill: 1.0, top: 2.4, kind: "window" },
      ...[3, 6].flatMap((f) => [-2.6, 0, 2.6].map((x) => ({
        x, w: 1.4, sill: f + 0.95, top: f + 2.45, kind: "window",
      }))),
    ],
    backOpenings: [0, 3, 6].flatMap((f) => [-2.2, 1.5].map((x) => ({
      x, w: 1.3, sill: f + 1.05, top: f + 2.35,
    }))),
    sideOpenings: [0, 3, 6].flatMap((f) => [-1.6, 1.6].map((z) => ({
      z, w: 1.1, sill: f + 1.05, top: f + 2.35,
    }))),
    partitionX: 0.35, partitionGapZ: -1.1, partitionZ: [[-3.25, 2.05], [-3.25, 2.05], [-3.25, 2.05]],
    stairs: [
      { floor: 0, x0: 2.65, x1: 3.75, zBottom: 2.2, zTop: -2.6, rise: 3 },
      { floor: 1, x0: 1.45, x1: 2.55, zBottom: -2.6, zTop: 2.2, rise: 3 }, // second lane: same-lane switchback breaks ground selection
    ],
  },
  building_d: {
    label: "warehouse with mezzanine", w: 10, d: 7, height: 4.2, floors: [0],
    mezzanine: { y: 2.6, x0: -4.75, x1: 1.4, z0: -3.5, z1: -1.2 },
    door: { x: 2.9, w: 1.1, h: 2.35 },
    shutter: { x: -1.6, w: 4.4, h: 2.44 },
    frontOpenings: [{ x: 4.15, w: 1.0, sill: 2.3, top: 3.4, kind: "window" }],
    backOpenings: [
      { x: -3, w: 1.2, sill: 2.9, top: 3.9 }, { x: 0, w: 1.2, sill: 2.9, top: 3.9 },
      { x: 3.2, w: 1.2, sill: 1.1, top: 2.4 },
    ],
    sideOpenings: [2.0, -0.2, -2.4].map((z) => ({ z, w: 1.2, sill: 2.55, top: 3.45 })),
    partitionX: 1.4, partitionGapZ: -1.0,
    stairs: [{ floor: 0, x0: -4.75, x1: -3.65, zBottom: 0.8, zTop: -1.2, rise: 2.6 }],
  },
};

export const TOWN_PALETTES = {
  Pochinki: [0xc96f4a, 0x4a7a8c, 0xd8b36a, 0x7a9a5a],
  Georgopol: [0x5a6e8c, 0x8c5a4a, 0xb8c4cc, 0x6e7a52],
  School: [0xd8a03c, 0x4a8c6e, 0xc45a3c, 0x5a7ab8],
  "Military Base": [0x5a6b4a, 0x8a7a52, 0x4a5a5e, 0xa85a3c],
  Rozhok: [0xb87a5a, 0x6e8c7a, 0xd0b890, 0x7a5a8c],
};

// ---------- transforms ----------
export function localToWorld(inst, lx, ly, lz) {
  const c = Math.cos(inst.rotY), s = Math.sin(inst.rotY);
  const x = lx * inst.scale, z = lz * inst.scale;
  return {
    x: inst.x + x * c + z * s,
    y: inst.y + ly * inst.scaleY,
    z: inst.z - x * s + z * c,
  };
}
export function worldToLocal(inst, wx, wy, wz) {
  const c = Math.cos(inst.rotY), s = Math.sin(inst.rotY);
  const dx = wx - inst.x, dz = wz - inst.z;
  return {
    x: (dx * c - dz * s) / inst.scale,
    y: (wy - inst.y) / inst.scaleY,
    z: (dx * s + dz * c) / inst.scale,
  };
}
function transformBox(inst, b) {
  const corners = [
    localToWorld(inst, b.minX, b.minY, b.minZ),
    localToWorld(inst, b.maxX, b.minY, b.maxZ),
    localToWorld(inst, b.minX, b.minY, b.maxZ),
    localToWorld(inst, b.maxX, b.minY, b.minZ),
  ];
  return {
    minX: Math.min(...corners.map((p) => p.x)),
    maxX: Math.max(...corners.map((p) => p.x)),
    minZ: Math.min(...corners.map((p) => p.z)),
    maxZ: Math.max(...corners.map((p) => p.z)),
    minY: inst.y + b.minY * inst.scaleY,
    maxY: inst.y + b.maxY * inst.scaleY,
    rayOnly: !!b.rayOnly,
    buildingId: inst.id,
  };
}

// ---------- per-instance variation (deterministic seed) ----------
// Furniture/cover overlay boxes in local coords, against walls and clear
// of door -> partition -> stair routes. Three layout variants per
// archetype; colours come from the town palette.
export function variationBoxes(inst) {
  const a = ARCHETYPES[inst.variant];
  const rng = mulberry32(inst.seed);
  const layout = rng.int(0, 2);
  const palette = TOWN_PALETTES[inst.town] || TOWN_PALETTES.Pochinki;
  const boxes = [];
  const add = (minX, maxX, minY, maxY, minZ, maxZ, ci) => boxes.push({
    minX, maxX, minY, maxY, minZ, maxZ, color: palette[ci % palette.length],
  });
  const hw = a.w / 2 - 0.28, hd = a.d / 2 - 0.28;
  if (a.mezzanine) {
    // warehouse: racking/crates in the open bay + office desk, clear of
    // the west stair lane (x < -3.6, z > -1.2) and shutter route
    if (layout === 0) {
      add(-3.3, -1.9, 0.12, 1.9, -0.6, 0.1, 0);
      add(0.2, 1.15, 0.12, 1.05, 1.9, 2.65, 1);
      add(2.0, 3.4, 0.12, 0.85, -3.2, -2.45, 2);
    } else if (layout === 1) {
      add(-3.2, -2.1, 0.12, 1.15, 1.7, 2.5, 1);
      add(-0.4, 0.9, 0.12, 1.9, -0.7, 0.0, 2);
      add(3.9, 4.65, 0.12, 1.95, -1.2, 0.4, 3);
    } else {
      add(-3.35, -2.3, 0.12, 0.8, -0.9, -0.15, 3);
      add(0.3, 1.2, 0.12, 1.3, -3.2, -2.5, 0);
      add(2.1, 3.3, 0.12, 0.9, 2.2, 2.95, 1);
    }
    add(-3.4, -2.2, 2.72, 3.55, -3.35, -2.65, 0);
    add(-0.6, 0.6, 2.72, 3.4, -3.35, -2.7, 2);
    return { layout, boxes };
  }
  for (const f of a.floors) {
    if (layout === 0) {
      add(-hw, -hw + 1.7, f + 0.12, f + 0.92, -hd, -hd + 0.8, 0); // table west-back
      add(-hw, -hw + 0.55, f + 0.12, f + 1.95, 0.7, 2.1, 1); // shelf west wall
      const cx0 = a.door.x > 0.5 ? -2.9 : a.partitionX + 0.55;
      add(cx0, cx0 + 1.0, f + 0.12, f + 1.05, hd - 0.75, hd, 2); // counter (clear of door)
    } else if (layout === 1) {
      add(-hw + 0.4, -hw + 2.1, f + 0.12, f + 0.72, hd - 0.95, hd, 1); // bench front-west
      add(-1.9, -0.9, f + 0.12, f + 1.15, -hd, -hd + 0.7, 2); // crates back
      add(hw - 0.6, hw, f + 0.12, f + 2.0, -0.4, 0.9, 3); // locker east (clear of stair lane x>2.65 when hw=3.72: 3.12..3.72 overlaps lane edge on A/C)
    } else {
      add(-hw, -hw + 1.25, f + 0.12, f + 1.3, -0.6, 0.65, 3); // cabinet west
      add(-1.55, -0.95, f + 0.12, f + 0.85, hd - 0.8, hd, 0); // small table (clear of door)
      add(a.partitionX + 0.5, a.partitionX + 1.35, f + 0.12, f + 0.8, -hd, -hd + 0.85, 1);
    }
  }
  if (a.mezzanine) {
    add(-3.4, -2.2, 2.72, 3.55, -3.35, -2.65, 0);
    add(-0.6, 0.6, 2.72, 3.4, -3.35, -2.7, 2);
  }
  // Locker in layout 1 must not intrude into the stair lane on A/C.
  if (inst.variant === "building") {
    for (const b of boxes) if (b.maxX > 2.6 && b.minX > 2.4) { b.minX = 1.95; b.maxX = 2.55; }
  }
  if (inst.variant === "building_c") {
    // both stair lanes occupy the east room; locker goes to west wall
    for (const b of boxes) if (b.maxX > 2.6 && b.minX > 2.4) { b.minX = -3.72; b.maxX = -3.12; }
  }
  if (inst.variant === "building") {
    // mirror to the GLB's actual (front -Z) layout
    for (const b of boxes) {
      [b.minX, b.maxX] = [-b.maxX, -b.minX];
      [b.minZ, b.maxZ] = [-b.maxZ, -b.minZ];
    }
  }
  return { layout, boxes };
}

// ---------- collision boxes (local) ----------
function wallWithOpenings(boxes, axis, fixed, from, to, y0, y1, openings, t = 0.25) {
  // axis "x": wall runs along x at z=fixed; axis "z": runs along z at x=fixed.
  // Segment by horizontal bands so openings on different floors with
  // overlapping x spans never create full-height piers over a doorway.
  const spans = openings
    .map((o) => ({ c: axis === "x" ? o.x : o.z, w: o.w, sill: Math.max(o.sill, y0), top: Math.min(o.top, y1) }))
    .filter((o) => o.top > o.sill);
  const push = (a0, a1, b0, b1) => {
    if (a1 - a0 < 0.02 || b1 - b0 < 0.02) return;
    if (axis === "x") boxes.push({ minX: a0, maxX: a1, minY: b0, maxY: b1, minZ: fixed - t / 2, maxZ: fixed + t / 2 });
    else boxes.push({ minX: fixed - t / 2, maxX: fixed + t / 2, minY: b0, maxY: b1, minZ: a0, maxZ: a1 });
  };
  const ys = [...new Set([y0, y1, ...spans.flatMap((o) => [o.sill, o.top])])]
    .filter((y) => y >= y0 && y <= y1).sort((a, b) => a - b);
  for (let i = 0; i < ys.length - 1; i++) {
    const b0 = ys[i], b1 = ys[i + 1], mid = (b0 + b1) / 2;
    const active = spans.filter((o) => mid > o.sill && mid < o.top)
      .sort((p, q) => p.c - q.c);
    const edges = [from];
    for (const o of active) edges.push(o.c - o.w / 2, o.c + o.w / 2);
    edges.push(to);
    for (let j = 0; j < edges.length; j += 2) push(edges[j], edges[j + 1], b0, b1);
  }
}

export function localColliders(inst) {
  const a = ARCHETYPES[inst.variant];
  const boxes = [];
  const hw = a.w / 2, hd = a.d / 2;
  const front = [
    { x: a.door.x, w: a.door.w, sill: 0, top: a.door.h },
    ...(a.shutter ? [{ x: a.shutter.x, w: a.shutter.w, sill: 0, top: a.shutter.h }] : []),
    ...a.frontOpenings,
  ];
  wallWithOpenings(boxes, "x", hd - 0.125, -hw, hw, 0, a.height, front);
  wallWithOpenings(boxes, "x", -hd + 0.125, -hw, hw, 0, a.height, a.backOpenings);
  wallWithOpenings(boxes, "z", -hw + 0.125, -hd, hd, 0, a.height, a.sideOpenings);
  wallWithOpenings(boxes, "z", hw - 0.125, -hd, hd, 0, a.height, a.sideOpenings);
  // partition with doorway gap on every floor (warehouse: ground only,
  // mezzanine is open-plan west of the office partition)
  const partFloors = a.mezzanine ? [0] : a.floors;
  partFloors.forEach((f, fi) => {
    const top = f + (a.floors[1] ? a.floors[1] - a.floors[0] : a.height);
    const [pz0, pz1] = (a.partitionZ && a.partitionZ[fi]) || [-hd + 0.25, hd - 0.25];
    wallWithOpenings(boxes, "z", a.partitionX, pz0, pz1, f + 0.12, Math.min(top, a.height),
      [{ z: a.partitionGapZ, w: 1.1, sill: f + 0.12, top: f + 2.32 }], 0.18);
  });
  // floor slabs + ceiling as ray-only (bodies use groundHeightLocal);
  // slab excludes the stair opening so shots/LOS pass the stairwell and
  // bodies can fall/climb through it.
  for (let i = 1; i < a.floors.length; i++) {
    const y = a.floors[i];
    const stair = a.stairs[i - 1];
    if (stair && (stair.x0 + stair.x1) / 2 < a.partitionX) {
      boxes.push({ minX: stair.x1, maxX: hw - 0.25, minY: y - 0.18, maxY: y, minZ: -hd + 0.25, maxZ: hd - 0.25, rayOnly: true });
    } else {
      boxes.push({ minX: -hw + 0.25, maxX: stair ? stair.x0 : hw - 0.25, minY: y - 0.18, maxY: y, minZ: -hd + 0.25, maxZ: hd - 0.25, rayOnly: true });
    }
    if (stair) {
      const zLo = Math.min(stair.zBottom, stair.zTop), zHi = Math.max(stair.zBottom, stair.zTop);
      boxes.push({ minX: stair.x0, maxX: stair.x1, minY: y - 0.18, maxY: y, minZ: -hd + 0.25, maxZ: zLo, rayOnly: true });
      boxes.push({ minX: stair.x0, maxX: stair.x1, minY: y - 0.18, maxY: y, minZ: zHi, maxZ: hd - 0.25, rayOnly: true });
      // guard rail along the west edge of the stair opening, stopping
      // short of the top landing so bodies can step off the flight
      const gLo = stair.zTop < stair.zBottom ? zLo + 0.95 : zLo;
      const gHi = stair.zTop > stair.zBottom ? zHi - 0.95 : zHi;
      const westLane = (stair.x0 + stair.x1) / 2 < a.partitionX;
      boxes.push(westLane
        ? { minX: stair.x1, maxX: stair.x1 + 0.09, minY: y, maxY: y + 0.9, minZ: gLo, maxZ: gHi }
        : { minX: stair.x0 - 0.09, maxX: stair.x0, minY: y, maxY: y + 0.9, minZ: gLo, maxZ: gHi });
    }
  }
  if (a.mezzanine) {
    const m = a.mezzanine;
    boxes.push({ minX: m.x0, maxX: m.x1, minY: m.y - 0.16, maxY: m.y, minZ: m.z0, maxZ: m.z1, rayOnly: true });
    boxes.push({ minX: m.x0 + 1.1, maxX: m.x1, minY: m.y, maxY: m.y + 0.9, minZ: m.z1 - 0.09, maxZ: m.z1 }); // mezz guard (stair gap west)
  }
  boxes.push({ minX: -hw, maxX: hw, minY: a.height - 0.05, maxY: a.height + 0.35, minZ: -hd, maxZ: hd, rayOnly: true });
  // base GLB furniture/cover (main pieces from the authored layouts)
  const base = {
    building: [
      [-3.24, -0.56, 0.12, 1.12, -1.89, -1.21], [-3.5, -0.9, 0.12, 2.0, 2.27, 2.73],
      [0.85, 2.25, 0.12, 0.9, 2.2, 2.75], [0.45, 0.91, 0.12, 2.0, 0.1, 2.1],
      [-3.7, -2.3, 3.12, 3.85, 1.2, 2.7], [0.45, 0.91, 3.12, 5.0, 0.1, 1.9],
    ],
    building_b: [
      [-3.25, -2.55, 0.12, 0.95, -1.4, 0.6], [-2.2, -1.2, 0.12, 0.8, -0.85, 0.05],
      [1.87, 3.22, 0.12, 0.75, -2.45, -0.85], [0.44, 0.92, 0.12, 2.0, 0.9, 2.2],
    ],
    building_c: [
      [-3.4, -1.2, 0.12, 1.1, 2.4, 3.0], [-3.72, -3.27, 0.12, 2.0, -1.7, 0.7],
      [0.45, 0.91, 0.12, 2.0, 0, 1.8], [-3.7, -2.3, 3.12, 3.85, -3.2, -1.7],
      [-3.7, -2.3, 6.12, 6.85, -3.2, -1.7],
    ],
    building_d: [
      [-4.2, -0.8, 0.12, 1.9, -3.22, -2.67], [0.82, 1.27, 0.12, 1.9, 0.5, 2.7],
      [-2.6, -1.0, 0.12, 1.0, 0.15, 1.05], [2.55, 4.05, 0.12, 0.9, -3.2, -2.6],
      [4.27, 4.72, 0.12, 2.0, -1.8, 0.2],
    ],
  }[inst.variant] || [];
  for (const [x0, x1, y0, y1, z0, z1] of base) {
    if (inst.variant === "building") {
      boxes.push({ minX: -x1, maxX: -x0, minY: y0, maxY: y1, minZ: -z1, maxZ: -z0 });
    } else {
      boxes.push({ minX: x0, maxX: x1, minY: y0, maxY: y1, minZ: z0, maxZ: z1 });
    }
  }
  // variation furniture/cover
  for (const b of variationBoxes(inst).boxes) boxes.push({ ...b });
  return boxes;
}
export function worldColliders(inst) {
  return localColliders(inst).map((b) => transformBox(inst, b));
}

// ---------- floors / ground ----------
export function groundHeightLocal(inst, lx, lz, currentLocalY = null) {
  const a = ARCHETYPES[inst.variant];
  const hw = a.w / 2, hd = a.d / 2;
  const cand = [];
  // threshold / step in front of the door (and shutter)
  const doors = [a.door, ...(a.shutter ? [a.shutter] : [])];
  for (const d of doors) {
    if (Math.abs(lx - d.x) < d.w / 2 + 0.35 && lz >= hd - 0.3 && lz <= hd + 1.15) cand.push(0.1);
  }
  if (Math.abs(lx) <= hw - 0.1 && Math.abs(lz) <= hd - 0.1) {
    cand.push(0.12);
    for (let i = 1; i < a.floors.length; i++) {
      const stair = a.stairs[i - 1];
      const inOpening = stair && lx > stair.x0 && lx < stair.x1
        && lz > Math.min(stair.zBottom, stair.zTop) && lz < Math.max(stair.zBottom, stair.zTop);
      if (!inOpening) cand.push(a.floors[i] + 0.12);
    }
    if (a.mezzanine) {
      const m = a.mezzanine;
      if (lx >= m.x0 && lx <= m.x1 && lz >= m.z0 && lz <= m.z1) cand.push(m.y + 0.12);
    }
    for (const s of a.stairs) {
      if (lx >= s.x0 - 0.05 && lx <= s.x1 + 0.05) {
        const zLo = Math.min(s.zBottom, s.zTop) - 0.55;
        const zHi = Math.max(s.zBottom, s.zTop) + 0.55;
        if (lz >= zLo && lz <= zHi) {
          const t = clamp((lz - s.zBottom) / (s.zTop - s.zBottom), 0, 1);
          cand.push(a.floors[s.floor] + 0.12 + t * s.rise);
        }
      }
    }
  }
  if (!cand.length) return null;
  const limit = (currentLocalY === null ? 0 : currentLocalY) + 0.65;
  const ok = cand.filter((y) => y <= limit);
  if (!ok.length) return null;
  return Math.max(...ok);
}

export function insideLocal(inst, lx, ly, lz) {
  const a = ARCHETYPES[inst.variant];
  return Math.abs(lx) <= a.w / 2 && Math.abs(lz) <= a.d / 2 && ly >= -0.4 && ly <= a.height + 0.4;
}
export function floorIndexAt(inst, ly) {
  const a = ARCHETYPES[inst.variant];
  if (a.mezzanine && ly > a.mezzanine.y - 0.6) return 1;
  let idx = 0;
  a.floors.forEach((f, i) => { if (ly >= f - 0.6) idx = i; });
  return idx;
}
export function zoneAt(inst, lx, ly, lz) {
  if (!insideLocal(inst, lx, ly, lz)) return "outside";
  const a = ARCHETYPES[inst.variant];
  if (a.mezzanine && ly > a.mezzanine.y - 0.6) return "mezz";
  const f = floorIndexAt(inst, ly);
  return `f${f}${lx < a.partitionX ? "W" : "E"}`;
}

// ---------- navigation graph ----------
function navGraph(inst) {
  const a = ARCHETYPES[inst.variant];
  const hd = a.d / 2;
  const nodes = { outside: { x: a.door.x, y: 0.12, z: hd + 2.4 } };
  const edges = [];
  const edge = (u, v, pts) => edges.push({ u, v, pts });
  const westX = -a.w / 4, eastX = a.mezzanine ? 3.2 : 1.55;
  for (let i = 0; i < a.floors.length; i++) {
    nodes[`f${i}W`] = { x: westX, y: a.floors[i] + 0.12, z: 0.6 };
    nodes[`f${i}E`] = { x: eastX, y: a.floors[i] + 0.12, z: 0.6 };
    edge(`f${i}W`, `f${i}E`, [
      { x: a.partitionX - 0.95, y: a.floors[i] + 0.12, z: a.partitionGapZ },
      { x: a.partitionX, y: a.floors[i] + 0.12, z: a.partitionGapZ },
      { x: a.partitionX + 0.95, y: a.floors[i] + 0.12, z: a.partitionGapZ },
    ]);
  }
  if (a.mezzanine) nodes.mezz = { x: -1.6, y: a.mezzanine.y + 0.12, z: -2.4 };
  // entrances
  const doorZone = a.door.x < a.partitionX ? "f0W" : "f0E";
  edge("outside", doorZone, [
    { x: a.door.x, y: 0.12, z: hd + 1.1 },
    { x: a.door.x, y: 0.12, z: hd - 1.05 },
  ]);
  if (a.shutter) {
    edge("outside", "f0W", [
      { x: a.shutter.x, y: 0.12, z: hd + 2.4 },
      { x: a.shutter.x, y: 0.12, z: hd + 1.1 },
      { x: a.shutter.x, y: 0.12, z: hd - 1.05 },
    ]);
  }
  // stairs
  for (const s of a.stairs) {
    const cx = (s.x0 + s.x1) / 2;
    const y0 = a.floors[s.floor] + 0.12;
    const approachX = cx + (cx < a.partitionX ? 1.15 : -1.15);
    const pts = [
      { x: approachX, y: y0, z: clamp(s.zBottom + (s.zBottom > s.zTop ? 0.85 : -0.85), -hd + 0.55, hd - 0.55) },
      { x: cx, y: y0, z: clamp(s.zBottom + (s.zBottom > s.zTop ? 0.45 : -0.45), -hd + 0.4, hd - 0.4) },
      { x: cx, y: y0 + s.rise * 0.5, z: (s.zBottom + s.zTop) / 2 },
      { x: cx, y: y0 + s.rise, z: clamp(s.zTop + (s.zTop > s.zBottom ? 0.3 : -0.3), -hd + 0.4, hd - 0.4) },
      { x: approachX, y: y0 + s.rise, z: clamp(s.zTop + (s.zTop > s.zBottom ? 0.55 : -0.55), -hd + 0.55, hd - 0.55) },
    ];
    if (a.mezzanine) edge("f0W", "mezz", pts);
    else {
      const side = cx < a.partitionX ? "W" : "E";
      edge(`f${s.floor}${side}`, `f${s.floor + 1}${side}`, pts);
    }
  }
  return { nodes, edges };
}

// Route in world coords from `from` to `to`, both possibly inside this
// building or outside it. Returns [] when both are outside / same zone
// with a clear direct line handled by the caller.
export function routeWithin(inst, from, to) {
  const lf = worldToLocal(inst, from.x, from.y, from.z);
  const lt = worldToLocal(inst, to.x, to.y, to.z);
  const za = zoneAt(inst, lf.x, lf.y, lf.z);
  const zb = zoneAt(inst, lt.x, lt.y, lt.z);
  if (za === zb) return [{ x: to.x, y: to.y, z: to.z }];
  const { nodes, edges } = navGraph(inst);
  // BFS over zones
  const prev = new Map([[za, null]]);
  const queue = [za];
  while (queue.length) {
    const cur = queue.shift();
    if (cur === zb) break;
    for (const e of edges) {
      const nxt = e.u === cur ? e.v : e.v === cur ? e.u : null;
      if (nxt && !prev.has(nxt)) { prev.set(nxt, { from: cur, edge: e }); queue.push(nxt); }
    }
  }
  if (!prev.has(zb)) return [{ x: to.x, y: to.y, z: to.z }];
  const chain = [];
  let cur = zb;
  while (cur !== za) { const p = prev.get(cur); chain.unshift(p); cur = p.from; }
  const localPts = [];
  for (const step of chain) {
    const pts = step.edge.u === step.from ? step.edge.pts : [...step.edge.pts].reverse();
    localPts.push(...pts);
    const node = nodes[step.edge.u === step.from ? step.edge.v : step.edge.u];
    if (node) localPts.push(node);
  }
  const route = localPts.map((p) => localToWorld(inst, p.x, p.y, p.z));
  route.push({ x: to.x, y: to.y, z: to.z });
  return route;
}

// ---------- loot spots (local, on surfaces) ----------
export function lootSpots(inst) {
  const a = ARCHETYPES[inst.variant];
  const spots = [];
  for (const f of a.floors) {
    spots.push(
      { x: -a.w / 2 + 1.1, y: f + 0.95, z: -a.d / 2 + 0.75, floor: f },
      { x: -1.4, y: f + 0.14, z: a.d / 2 - 1.15, floor: f },
      { x: a.door.x > 0.5 ? -2.4 : a.partitionX + 1.05, y: f + 1.08, z: a.d / 2 - 0.65, floor: f },
      { x: a.partitionX + 0.95, y: f + 0.14, z: -a.d / 2 + 0.95, floor: f },
    );
  }
  if (a.mezzanine) {
    spots.push(
      { x: -2.8, y: a.mezzanine.y + 0.98, z: -3.0, floor: a.mezzanine.y },
      { x: 0, y: a.mezzanine.y + 0.14, z: -2.0, floor: a.mezzanine.y },
    );
  }
  const placed = inst.variant === "building"
    ? spots.map((s) => ({ ...s, x: -s.x, z: -s.z })) : spots;
  return placed.map((s) => ({ ...localToWorld(inst, s.x, s.y, s.z), local: s }));
}
