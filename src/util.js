// Shared helpers: seeded RNG, math, animation crossfade.
export const TAU = Math.PI * 2;
export const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export const lerp = (a, b, t) => a + (b - a) * t;
export const damp = (a, b, lambda, dt) => lerp(a, b, 1 - Math.exp(-lambda * dt));
export const smoothstep = (a, b, x) => {
  const t = clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
export function angleLerp(a, b, t) {
  let d = (b - a) % TAU;
  if (d > Math.PI) d -= TAU;
  if (d < -Math.PI) d += TAU;
  return a + d * t;
}
export const dist2d = (ax, az, bx, bz) => Math.hypot(ax - bx, az - bz);

// Deterministic RNG so the island layout is identical every load and
// screenshots/tests are reproducible. Match loot/bots use a per-match seed.
export function mulberry32(seed) {
  let a = seed >>> 0;
  const next = () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  next.range = (lo, hi) => lo + next() * (hi - lo);
  next.int = (lo, hi) => Math.floor(next.range(lo, hi + 1));
  next.pick = (arr) => arr[Math.floor(next() * arr.length)];
  next.chance = (p) => next() < p;
  return next;
}

// Heading convention for the whole game: heading 0 = north (-Z),
// heading +90deg = east (+X). Character GLBs face -Z, so
// root.rotation.y = -heading.
export function headingForward(h, out) {
  out.set(Math.sin(h), 0, -Math.cos(h));
  return out;
}
export function headingRight(h, out) {
  out.set(Math.cos(h), 0, Math.sin(h));
  return out;
}
export const headingOf = (fx, fz) => Math.atan2(fx, -fz);

// Crossfade helper for character animation actions (idle/walk/aim/reload).
export function playAnim(char, name, opts = {}) {
  if (!char || !char.actions) return;
  const next = char.actions[name];
  if (!next) return;
  if (char.current === next && !opts.restart) {
    if (opts.speed) next.timeScale = opts.speed;
    return;
  }
  const fade = opts.fade ?? 0.22;
  if (char.current && char.current !== next) char.current.fadeOut(fade);
  next.reset();
  next.setLoop(opts.once ? 2200 /* LoopOnce */ : 2201 /* LoopRepeat */, opts.once ? 1 : Infinity);
  next.clampWhenFinished = !!opts.once;
  next.timeScale = opts.speed || 1;
  next.fadeIn(fade).play();
  char.current = next;
  char.currentName = name;
}
