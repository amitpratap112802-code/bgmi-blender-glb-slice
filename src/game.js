// Island Royale — full playable solo TPP battle royale built on the
// Blender/GLB slice assets. Original assets only; no multiplayer, rank or
// store. See viewer.html for the original feasibility-slice viewer.
import * as THREE from "three";
import {
  clamp, lerp, damp, mulberry32, dist2d, headingForward, headingRight,
  headingOf, angleLerp, playAnim, TAU,
} from "./util.js";
import {
  loadAssets, missingAssets, hasAsset, cloneCharacter, cloneMerged,
  makeWeapon, makeBuggy,
} from "./assets.js?v=20270102c";
import { World, heightAt, TOWNS, lootLabel } from "./world.js?v=20270102c";
import { BotManager } from "./bots.js";
import { createHUD } from "./hud.js";
import { GameAudio } from "./audio.js";

const params = new URLSearchParams(location.search);
const BREAK = params.get("break") === "1";
const TEST = params.get("test"); // ground | drop (screenshot/QA hooks)
const AUTOSTART = params.get("autostart") === "1" || !!TEST;

const saved = JSON.parse(localStorage.getItem("islandRoyaleSettings") || "{}");
const settings = {
  quality: params.get("quality") === "low" ? "LOW" : (saved.quality || "HIGH"),
  sensitivity: saved.sensitivity ?? 1,
  sound: saved.sound ?? true,
};
function persistSettings() {
  localStorage.setItem("islandRoyaleSettings", JSON.stringify(settings));
}

const WEAPONS = {
  ar: { name: "AR Rifle", dmg: 16, rpm: 600, mag: 30, reload: 2.1, auto: true, spreadHip: 1.7, spreadAds: 0.35, range: 230, pellets: 1, ammoBonus: 60 },
  smg: { name: "SMG", dmg: 11, rpm: 800, mag: 35, reload: 1.8, auto: true, spreadHip: 2.3, spreadAds: 0.65, range: 150, pellets: 1, ammoBonus: 70 },
  shotgun: { name: "Shotgun", dmg: 9, rpm: 55, mag: 6, reload: 2.6, auto: false, spreadHip: 4.6, spreadAds: 3.2, range: 65, pellets: 8, ammoBonus: 12 },
  sniper: { name: "Sniper Rifle", dmg: 74, rpm: 38, mag: 5, reload: 2.8, auto: false, spreadHip: 3.2, spreadAds: 0.02, range: 420, pellets: 1, ammoBonus: 10 },
};
const ZONE_PHASES = [
  { wait: 42, shrink: 36, radius: 150, dps: 1 },
  { wait: 36, shrink: 30, radius: 95, dps: 2 },
  { wait: 30, shrink: 26, radius: 55, dps: 4 },
  { wait: 26, shrink: 20, radius: 30, dps: 7 },
  { wait: 20, shrink: 16, radius: 14, dps: 10 },
  { wait: 16, shrink: 14, radius: 5, dps: 14 },
];

// ---------- renderer / scenes ----------
const canvas = document.getElementById("scene");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.1;

const camera = new THREE.PerspectiveCamera(62, 1, 0.1, 900);

const matchScene = new THREE.Scene();
matchScene.background = new THREE.Color(0x8fc0de);
matchScene.fog = new THREE.Fog(0x8fc0de, 95, 340);
const hemi = new THREE.HemisphereLight(0xcfe6ff, 0x5c6248, 0.95);
matchScene.add(hemi);
const sun = new THREE.DirectionalLight(0xfff1d8, 2.7);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.camera.left = -62; sun.shadow.camera.right = 62;
sun.shadow.camera.top = 62; sun.shadow.camera.bottom = -62;
sun.shadow.camera.near = 5; sun.shadow.camera.far = 220;
sun.shadow.bias = -0.0006;
matchScene.add(sun, sun.target);
const SUN_DIR = new THREE.Vector3(-0.55, 0.95, -0.42).normalize();

const lobbyScene = new THREE.Scene();
lobbyScene.background = new THREE.Color(0x87b5d6);
lobbyScene.fog = new THREE.Fog(0x87b5d6, 18, 60);
lobbyScene.add(new THREE.HemisphereLight(0xcfe6ff, 0x5c5648, 1.0));
const lobbySun = new THREE.DirectionalLight(0xfff1d8, 2.6);
lobbySun.position.set(-6, 10, -5);
lobbySun.castShadow = true;
lobbySun.shadow.mapSize.set(1024, 1024);
lobbyScene.add(lobbySun);

const audio = new GameAudio();
audio.enabled = settings.sound;

// ---------- input ----------
const input = {
  keys: new Set(), joyX: 0, joyY: 0, lookDX: 0, lookDY: 0,
  fireHeld: false, adsHeld: false, adsTouch: false, isTouch: false,
};
const hud = createHUD(input, {
  onButton: (name, down) => handleTouchButton(name, down),
  onPause: () => pauseGame(),
});

// ---------- game state ----------
let phase = "loading"; // lobby | drop | play | end
let paused = false;
let world = null;
let botManager = null;
let lobbyHero = null;
let matchTime = 0;
let endTimer = -1;
let suppressPause = false;
let shake = 0;

const player = {
  char: null, weaponMesh: null,
  pos: new THREE.Vector3(0, 0, 0), velY: 0,
  heading: 0, pitch: 0, hp: 100, boost: 0, stamina: 100, staminaDelay: 0,
  alive: true, crouch: false, ads: false, grounded: true,
  weapons: [null, null], activeSlot: 0,
  ammo: { ar: 0, smg: 0, shotgun: 0, sniper: 0 },
  medkits: 1, grenades: 0,
  fireTimer: 0, reloadTimer: 0, healTimer: 0, healTotal: 0,
  speed: 0, sprinting: false, inVehicle: null,
  drop: { active: false, chute: false, fallSpeed: 0, vel: new THREE.Vector3() },
  stats: { kills: 0, damage: 0, shots: 0, hits: 0 },
  animTimer: 0, stepTimer: 0, zoneTick: 0, deathRank: 21,
};
const zone = {
  x: 0, z: 0, radius: 320, dps: 0,
  fromX: 0, fromZ: 0, fromRadius: 320,
  nextX: 0, nextZ: 0, nextRadius: null,
  phaseIndex: 0, state: "wait", timer: ZONE_PHASES[0].wait, warned: false,
};
const buggies = [];
const grenades = [];
let airdrop = null;
let airdropSchedule = [70, 235];
let planeMesh = null;
let chuteMesh = null;

const _v1 = new THREE.Vector3(), _v2 = new THREE.Vector3(), _v3 = new THREE.Vector3();
const _fwd = new THREE.Vector3(), _right = new THREE.Vector3();

// ---------- FX pools (tracers, particles, muzzle flash) ----------
const tracers = [];
function initFx() {
  const geom = new THREE.CylinderGeometry(0.014, 0.014, 1, 5, 1, true);
  geom.translate(0, 0.5, 0);
  for (let i = 0; i < 36; i++) {
    const mat = new THREE.MeshBasicMaterial({
      color: 0xffd98a, transparent: true, opacity: 0,
      blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false,
    });
    const mesh = new THREE.Mesh(geom, mat);
    mesh.visible = false;
    mesh.frustumCulled = false;
    matchScene.add(mesh);
    tracers.push({ mesh, life: 0 });
  }
}
function spawnTracer(from, to, color = 0xffd98a) {
  const t = tracers.find((x) => x.life <= 0) || tracers[0];
  const dir = _v1.subVectors(to, from);
  const len = dir.length();
  if (len < 0.1) return;
  dir.divideScalar(len);
  t.mesh.position.copy(from);
  t.mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
  t.mesh.scale.set(1, len, 1);
  t.mesh.material.color.setHex(color);
  t.mesh.material.opacity = 0.85;
  t.mesh.visible = true;
  t.life = 0.075;
}
const PARTICLE_MAX = 700;
const particles = {
  pos: new Float32Array(PARTICLE_MAX * 3),
  col: new Float32Array(PARTICLE_MAX * 3),
  vel: new Float32Array(PARTICLE_MAX * 3),
  life: new Float32Array(PARTICLE_MAX),
  grav: new Float32Array(PARTICLE_MAX),
  cursor: 0, points: null,
};
function initParticles() {
  for (let i = 0; i < PARTICLE_MAX; i++) particles.pos[i * 3 + 1] = -999;
  const geom = new THREE.BufferGeometry();
  geom.setAttribute("position", new THREE.BufferAttribute(particles.pos, 3));
  geom.setAttribute("color", new THREE.BufferAttribute(particles.col, 3));
  const mat = new THREE.PointsMaterial({
    size: 0.14, vertexColors: true, transparent: true, opacity: 0.95,
    depthWrite: false, sizeAttenuation: true,
  });
  particles.points = new THREE.Points(geom, mat);
  particles.points.frustumCulled = false;
  matchScene.add(particles.points);
}
function spawnParticles(origin, colorHex, count, speed, life, gravity = -6, up = 0.4) {
  const color = new THREE.Color(colorHex);
  for (let n = 0; n < count; n++) {
    const i = particles.cursor;
    particles.cursor = (particles.cursor + 1) % PARTICLE_MAX;
    particles.pos[i * 3] = origin.x;
    particles.pos[i * 3 + 1] = origin.y;
    particles.pos[i * 3 + 2] = origin.z;
    const theta = Math.random() * TAU;
    const phi = Math.acos(2 * Math.random() - 1);
    const s = speed * (0.35 + Math.random() * 0.85);
    particles.vel[i * 3] = Math.sin(phi) * Math.cos(theta) * s;
    particles.vel[i * 3 + 1] = Math.abs(Math.cos(phi)) * s * up + speed * 0.18;
    particles.vel[i * 3 + 2] = Math.sin(phi) * Math.sin(theta) * s;
    particles.col[i * 3] = color.r;
    particles.col[i * 3 + 1] = color.g;
    particles.col[i * 3 + 2] = color.b;
    particles.life[i] = life * (0.6 + Math.random() * 0.7);
    particles.grav[i] = gravity;
  }
}
function updateParticles(dt) {
  for (let i = 0; i < PARTICLE_MAX; i++) {
    if (particles.life[i] <= 0) continue;
    particles.life[i] -= dt;
    if (particles.life[i] <= 0) { particles.pos[i * 3 + 1] = -999; continue; }
    particles.vel[i * 3 + 1] += particles.grav[i] * dt;
    particles.pos[i * 3] += particles.vel[i * 3] * dt;
    particles.pos[i * 3 + 1] += particles.vel[i * 3 + 1] * dt;
    particles.pos[i * 3 + 2] += particles.vel[i * 3 + 2] * dt;
  }
  particles.points.geometry.attributes.position.needsUpdate = true;
  particles.points.geometry.attributes.color.needsUpdate = true;
}
const muzzleLight = new THREE.PointLight(0xffb45e, 0, 16, 1.8);
matchScene.add(muzzleLight);
const explosionLight = new THREE.PointLight(0xff8a4a, 0, 30, 1.6);
matchScene.add(explosionLight);

// ---------- boot ----------
const $ = (id) => document.getElementById(id);

function buildLobby() {
  const ground = new THREE.Mesh(
    new THREE.CircleGeometry(30, 40),
    new THREE.MeshStandardMaterial({ color: 0x6d8f47, roughness: 1 }));
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  lobbyScene.add(ground);
  const platform = new THREE.Mesh(
    new THREE.CylinderGeometry(1.5, 1.7, 0.22, 28),
    new THREE.MeshStandardMaterial({ color: 0x39434c, roughness: 0.7 }));
  platform.position.set(-3.4, 0.11, 0);
  platform.receiveShadow = true;
  lobbyScene.add(platform);
  // backdrop silhouettes from the same GLB set
  const spots = [
    ["building", -10, 15, 0.4], ["building_b", 12, 16, -0.5],
    ["tree", -5.5, 7.5, 0], ["tree", 8, 6.5, 0], ["tree", 5.5, 11, 0],
    ["tree", -1.5, 12, 0], ["rock", -3.2, 4.2, 0],
  ];
  for (const [name, x, z, ry] of spots) {
    const mesh = cloneMerged(name, name.startsWith("building") ? 0xcbb59a : 0xffffff);
    mesh.position.set(x, 0, z);
    mesh.rotation.y = ry;
    lobbyScene.add(mesh);
  }
  lobbyHero = cloneCharacter("hero");
  lobbyHero.setDetail(true);
  lobbyHero.root.position.set(-3.4, 0.22, 0);
  if (lobbyHero.hand) {
    const gun = makeWeapon("ar");
    gun.rotation.set(Math.PI / 2, 0, 0);
    gun.position.set(0, 0.02, 0);
    lobbyHero.hand.add(gun);
  }
  playAnim(lobbyHero, "idle");
  lobbyScene.add(lobbyHero.root);
}

async function boot() {
  initFx();
  initParticles();
  const statusEl = $("asset-status");
  await loadAssets({
    breakHero: BREAK,
    onProgress: (done, total) => {
      statusEl.textContent = `Loading assets… ${done}/${total}`;
    },
  });
  world = new World(matchScene, settings.quality);
  hud.setMinimapBase(world.minimapBase);
  botManager = new BotManager(matchScene, world, {
    onKill: handleKill,
    onPlayerDamage: (dmg, fromPos, attacker, weapon) =>
      damagePlayer(dmg, fromPos, attacker, weapon),
    onShot: (kind, dist, pos) => {
      const rel = headingOf(pos.x - player.pos.x, pos.z - player.pos.z) - player.heading;
      audio.shot(kind, dist, Math.sin(rel) * 0.7);
    },
    spawnTracer,
    onBotDeath: handleBotDeath,
  });
  // player character
  player.char = cloneCharacter("hero");
  player.char.setDetail(true);
  player.char.root.visible = false;
  matchScene.add(player.char.root);
  // buggies
  for (const spawn of world.buggySpawns) {
    const buggy = makeBuggy();
    const state = {
      ...buggy, pos: new THREE.Vector3(spawn.x, 0, spawn.z),
      heading: spawn.heading, speed: 0, steer: 0,
      spawn: { ...spawn }, runOverCooldown: new Map(),
    };
    state.pos.y = heightAt(spawn.x, spawn.z);
    buggy.group.position.copy(state.pos);
    buggy.group.rotation.order = "YXZ";
    buggy.group.rotation.y = -spawn.heading;
    matchScene.add(buggy.group);
    buggies.push(state);
  }
  planeMesh = cloneMerged("plane");
  planeMesh.visible = false;
  matchScene.add(planeMesh);
  chuteMesh = new THREE.Group();
  const canopy = cloneMerged("parachute");
  chuteMesh.add(canopy);
  const lineGeom = new THREE.BufferGeometry();
  const linePts = [];
  for (const [lx, lz] of [[-1.85, -1.85], [1.85, -1.85], [-1.85, 1.85], [1.85, 1.85]]) {
    linePts.push(lx, 2.85, lz, lx * 0.14, 0.15, lz * 0.14);
  }
  lineGeom.setAttribute("position", new THREE.BufferAttribute(new Float32Array(linePts), 3));
  chuteMesh.add(new THREE.LineSegments(lineGeom,
    new THREE.LineBasicMaterial({ color: 0x333333 })));
  chuteMesh.visible = false;
  matchScene.add(chuteMesh);

  buildLobby();
  applyQuality();
  syncSettingsUI();
  const missing = missingAssets();
  const startBtn = $("start-btn");
  startBtn.disabled = false;
  startBtn.textContent = "START MATCH";
  if (missing.length) {
    statusEl.textContent =
      `${19 - missing.length}/19 GLB assets loaded. Procedural placeholders in use for: ${missing.join(", ")}.`;
    hud.setFallbackNote(
      `Fallback placeholders active (missing GLB): ${missing.join(", ")}`);
  } else {
    statusEl.textContent = "All 19 GLB assets loaded. Good luck, soldier.";
    hud.setFallbackNote(null);
  }
  phase = "lobby";
  window.__gameReady = true;
  console.info("GAME_READY", JSON.stringify({ missing }));
  if (AUTOSTART) startMatch();
}

// ---------- settings / UI ----------
function applyQuality() {
  const high = settings.quality === "HIGH";
  renderer.setPixelRatio(high ? Math.min(devicePixelRatio, 1.75) : 1);
  sun.castShadow = high;
  matchScene.fog.near = high ? 95 : 55;
  matchScene.fog.far = high ? 340 : 215;
  if (world) world.setQuality(settings.quality);
  onResize();
}
function syncSettingsUI() {
  for (const [low, high] of [["q-low", "q-high"], ["pq-low", "pq-high"]]) {
    $(low).classList.toggle("active", settings.quality === "LOW");
    $(high).classList.toggle("active", settings.quality === "HIGH");
  }
  for (const id of ["sound-toggle", "psound-toggle"]) {
    $(id).classList.toggle("active", settings.sound);
    $(id).textContent = settings.sound ? "ON" : "OFF";
  }
  $("sens").value = settings.sensitivity;
  $("sens-val").textContent = Number(settings.sensitivity).toFixed(2);
}
function setQuality(q) {
  settings.quality = q;
  persistSettings();
  applyQuality();
  syncSettingsUI();
}
function setSound(on) {
  settings.sound = on;
  audio.setEnabled(on);
  persistSettings();
  syncSettingsUI();
}
$("q-low").addEventListener("click", () => setQuality("LOW"));
$("q-high").addEventListener("click", () => setQuality("HIGH"));
$("pq-low").addEventListener("click", () => setQuality("LOW"));
$("pq-high").addEventListener("click", () => setQuality("HIGH"));
$("sound-toggle").addEventListener("click", () => { audio.init(); setSound(!settings.sound); });
$("psound-toggle").addEventListener("click", () => { audio.init(); setSound(!settings.sound); });
$("sens").addEventListener("input", (e) => {
  settings.sensitivity = Number(e.target.value);
  $("sens-val").textContent = settings.sensitivity.toFixed(2);
  persistSettings();
});
$("start-btn").addEventListener("click", () => { audio.init(); audio.click(); startMatch(); });
$("resume-btn").addEventListener("click", () => resumeGame());
$("restart-btn").addEventListener("click", () => { audio.init(); startMatch(); });
$("again-btn").addEventListener("click", () => { audio.init(); startMatch(); });
$("lobby-btn").addEventListener("click", () => backToLobby());
$("summary-lobby-btn").addEventListener("click", () => backToLobby());

function lockPointer() {
  if (input.isTouch) return;
  const p = canvas.requestPointerLock?.();
  if (p && p.catch) p.catch(() => {});
}
document.addEventListener("pointerlockchange", () => {
  const locked = document.pointerLockElement === canvas;
  if (!locked && (phase === "play" || phase === "drop") && !paused && !suppressPause
      && player.alive && endTimer < 0) {
    pauseGame();
  }
  suppressPause = false;
});
canvas.addEventListener("click", () => {
  if ((phase === "play" || phase === "drop") && !paused
      && document.pointerLockElement !== canvas) lockPointer();
});
document.addEventListener("contextmenu", (e) => {
  if (phase === "play" || phase === "drop") e.preventDefault();
});
document.addEventListener("mousemove", (e) => {
  if (document.pointerLockElement !== canvas || paused) return;
  if (phase !== "play" && phase !== "drop") return;
  player.heading += e.movementX * 0.0021 * settings.sensitivity;
  player.pitch = clamp(player.pitch - e.movementY * 0.0021 * settings.sensitivity, -0.62, 0.98);
});
document.addEventListener("mousedown", (e) => {
  if (paused || (phase !== "play" && phase !== "drop")) return;
  if (!input.isTouch && document.pointerLockElement !== canvas) return;
  if (e.button === 0) { input.fireHeld = true; player.firePressed = true; }
  if (e.button === 2) input.adsHeld = true;
});
document.addEventListener("mouseup", (e) => {
  if (e.button === 0) input.fireHeld = false;
  if (e.button === 2) input.adsHeld = false;
});
document.addEventListener("wheel", () => {
  if (phase === "play" && !paused) switchSlot(1 - player.activeSlot);
});
document.addEventListener("keydown", (e) => {
  if (e.repeat) return;
  input.keys.add(e.code);
  if (paused) {
    if (e.code === "KeyP") resumeGame();
    return;
  }
  if (phase !== "play" && phase !== "drop") return;
  switch (e.code) {
    case "Space":
      e.preventDefault();
      if (phase === "drop") deployChute();
      else jump();
      break;
    case "KeyR": startReload(); break;
    case "KeyF": interact(); break;
    case "KeyG": throwGrenade(); break;
    case "KeyH": useMedkit(); break;
    case "KeyC": player.crouch = !player.crouch; break;
    case "Digit1": switchSlot(0); break;
    case "Digit2": switchSlot(1); break;
    case "KeyP": pauseGame(); break;
  }
});
document.addEventListener("keyup", (e) => input.keys.delete(e.code));

function handleTouchButton(name, down) {
  if (paused || (phase !== "play" && phase !== "drop")) return;
  switch (name) {
    case "fire":
      input.fireHeld = down;
      if (down) player.firePressed = true;
      break;
    case "aim": if (down) input.adsTouch = !input.adsTouch; break;
    case "jump": if (down) { if (phase === "drop") deployChute(); else jump(); } break;
    case "reload": if (down) startReload(); break;
    case "crouch": if (down) player.crouch = !player.crouch; break;
    case "pickup": if (down) interact(); break;
    case "grenade": if (down) throwGrenade(); break;
    case "medkit": if (down) useMedkit(); break;
    case "swap": if (down) switchSlot(1 - player.activeSlot); break;
  }
}

function pauseGame() {
  if (phase !== "play" && phase !== "drop") return;
  paused = true;
  $("pause").hidden = false;
  audio.engineStop();
  suppressPause = true;
  if (document.pointerLockElement) document.exitPointerLock();
}
function resumeGame() {
  paused = false;
  $("pause").hidden = true;
  audio.init();
  lockPointer();
  if (player.inVehicle) audio.engineStart();
}
function backToLobby() {
  paused = false;
  phase = "lobby";
  $("pause").hidden = true;
  $("summary").hidden = true;
  $("lobby").hidden = false;
  hud.setVisible(false);
  $("look-area").hidden = true;
  audio.engineStop();
  suppressPause = true;
  if (document.pointerLockElement) document.exitPointerLock();
  player.char.root.visible = false;
  chuteMesh.visible = false;
}

// ---------- match flow ----------
function startMatch() {
  audio.init();
  const seed = params.get("seed") ? Number(params.get("seed"))
    : Math.floor(Math.random() * 1e9);
  const rng = mulberry32(seed);
  matchTime = 0;
  endTimer = -1;
  paused = false;
  $("pause").hidden = true;
  $("summary").hidden = true;
  $("lobby").hidden = true;
  hud.setVisible(true);
  hud.clearFeed();
  $("look-area").hidden = !input.isTouch;

  world.resetLoot(seed ^ 0x5eed);
  // drop start: offset from a random town, heading toward it
  const town = rng.pick(TOWNS);
  const ang = rng() * TAU;
  const startX = clamp(town.x + Math.cos(ang) * 105, -200, 200);
  const startZ = clamp(town.z + Math.sin(ang) * 105, -200, 200);
  botManager.spawn(seed ^ 0xb07, { x: town.x, z: town.z });

  // reset player
  Object.assign(player, {
    hp: 100, boost: 0, stamina: 100, alive: true, crouch: false, ads: false,
    weapons: [null, null], activeSlot: 0,
    ammo: { ar: 0, smg: 0, shotgun: 0, sniper: 0 },
    medkits: 1, grenades: 0, fireTimer: 0, reloadTimer: 0, healTimer: 0,
    inVehicle: null, velY: 0, pitch: -0.08,
    stats: { kills: 0, damage: 0, shots: 0, hits: 0 },
  });
  input.fireHeld = false; input.adsHeld = false; input.adsTouch = false;
  attachWeaponMesh();
  player.char.root.visible = true;
  player.char.root.rotation.set(0, 0, 0);
  player.char.setDetail(true);

  // reset zone
  Object.assign(zone, {
    x: 0, z: 0, radius: 320, dps: 0,
    fromX: 0, fromZ: 0, fromRadius: 320,
    nextX: 0, nextZ: 0, nextRadius: null,
    phaseIndex: 0, state: "wait", timer: ZONE_PHASES[0].wait, warned: false,
  });
  chooseNextZone(rng);
  world.setZone(0, 0, 320);

  // reset buggies / grenades / airdrop
  for (const buggy of buggies) {
    buggy.pos.set(buggy.spawn.x, heightAt(buggy.spawn.x, buggy.spawn.z), buggy.spawn.z);
    buggy.heading = buggy.spawn.heading;
    buggy.speed = 0; buggy.steer = 0;
    buggy.group.visible = true;
    buggy.runOverCooldown.clear();
  }
  for (const g of grenades) matchScene.remove(g.mesh);
  grenades.length = 0;
  if (airdrop) { matchScene.remove(airdrop.group); airdrop = null; }
  planeMesh.visible = false;
  airdropSchedule = [70, 235];
  audio.engineStop();

  if (TEST === "interior" || TEST === "ads" || TEST === "botgate") {
    phase = "play";
    giveWeapon("ar");
    player.ammo.ar = 120;
    player.grenades = 2;
    player.medkits = 2;
    player.drop.active = false;
    chuteMesh.visible = false;
    const oy = world.showcase.oy;
    if (TEST === "interior") {
      // inside the showcase shop, facing the partition doorway
      player.pos.set(14 - 2.6, oy + 0.15, 26 + 2.4);
      player.heading = 0.5;
    } else if (TEST === "ads") {
      player.pos.set(10.6, 0, 34);
      player.pos.y = world.groundHeightAt(player.pos.x, player.pos.z, 99);
      player.heading = headingOf(14 - 3.4 - player.pos.x, 26 - player.pos.z);
      input.adsHeld = true;
    } else {
      // bot gate: player upstairs, one bot outside must route in and up
      player.pos.set(14 - 2.2, oy + 3.15, 26 - 0.5);
      player.heading = Math.PI;
      const bot = botManager.bots[0];
      bot.pos.set(14 - 3.4, 0, 26 + 9);
      bot.pos.y = world.groundHeightAt(bot.pos.x, bot.pos.z, 99);
      bot.state = "engage";
      bot.target = { kind: "player" };
      bot.route = null;
    }
    hud.banner(`Test spawn — ${TEST}`, 2000);
  } else if (TEST === "ground" || TEST === "fight") {
    phase = "play";
    player.pos.set(6, 0, 52);
    player.pos.y = heightAt(player.pos.x, player.pos.z);
    player.heading = Math.PI; // face south->north into Pochinki (heading 0 = north)
    player.heading = 0;
    giveWeapon("ar");
    player.ammo.ar = 120;
    player.grenades = 2;
    player.medkits = 2;
    player.drop.active = false;
    chuteMesh.visible = false;
    if (TEST === "fight") {
      botManager.bots.slice(0, 3).forEach((bot, i) => {
        bot.pos.set(-6 + i * 6, 0, 34 - i * 3);
        bot.pos.y = heightAt(bot.pos.x, bot.pos.z);
        bot.state = "engage";
        bot.target = { kind: "player" };
      });
    }
    hud.banner("Test spawn — Pochinki", 2000);
  } else {
    phase = "drop";
    player.pos.set(startX, heightAt(startX, startZ) + 150, startZ);
    player.heading = headingOf(town.x - startX, town.z - startZ);
    player.drop = { active: true, chute: false, fallSpeed: 4, vel: new THREE.Vector3() };
    player.pitch = -0.42;
    chuteMesh.visible = false;
    hud.banner(`Drop zone: ${town.name} — steer with WASD`, 3400);
  }
  camera.position.copy(player.pos).add(new THREE.Vector3(0, 4, 9));
  lockPointer();
}
function chooseNextZone(rng = Math.random) {
  const phaseDef = ZONE_PHASES[zone.phaseIndex];
  if (!phaseDef) { zone.nextRadius = null; return; }
  const maxOffset = Math.max(0, zone.radius - phaseDef.radius) * 0.75;
  const ang = rng() * TAU;
  const off = (rng.range ? rng.range(0, maxOffset) : Math.random() * maxOffset);
  zone.nextX = clamp(zone.x + Math.cos(ang) * off, -190, 190);
  zone.nextZ = clamp(zone.z + Math.sin(ang) * off, -190, 190);
  zone.nextRadius = phaseDef.radius;
}
function endMatch(won) {
  phase = "end";
  suppressPause = true;
  if (document.pointerLockElement) document.exitPointerLock();
  audio.engineStop();
  const rank = won ? 1 : player.deathRank;
  $("summary-rank").textContent = `#${rank}`;
  $("summary-title").textContent = won
    ? "Winner Winner Chicken Dinner!"
    : rank <= 5 ? "So close — top 5 finish" : "Match over";
  const acc = player.stats.shots
    ? Math.round((player.stats.hits / player.stats.shots) * 100) : 0;
  const mins = Math.floor(matchTime / 60);
  const secs = Math.floor(matchTime % 60);
  $("summary-stats").innerHTML = [
    ["Placement", `#${rank} / 21`],
    ["Kills", player.stats.kills],
    ["Damage dealt", Math.round(player.stats.damage)],
    ["Accuracy", `${acc}% (${player.stats.hits}/${player.stats.shots})`],
    ["Time survived", `${mins}:${String(secs).padStart(2, "0")}`],
  ].map(([k, v]) => `<div><span>${k}</span><span>${v}</span></div>`).join("");
  $("summary").hidden = false;
  $("look-area").hidden = true;
  if (won) audio.jingle();
}

// ---------- weapons & combat ----------
const currentWeapon = () => player.weapons[player.activeSlot];
let interactTarget = null;
let wonPending = false;
let hurtSoundTimer = 0;

function attachWeaponMesh() {
  if (player.weaponMesh && player.weaponMesh.parent) {
    player.weaponMesh.parent.remove(player.weaponMesh);
  }
  player.weaponMesh = null;
  const weapon = currentWeapon();
  if (weapon && player.char.hand) {
    const mesh = makeWeapon(weapon.type);
    mesh.rotation.set(Math.PI / 2, 0, 0);
    mesh.position.set(0, 0.02, 0);
    player.char.hand.add(mesh);
    player.weaponMesh = mesh;
  }
}
function giveWeapon(type) {
  const def = WEAPONS[type];
  const emptySlot = player.weapons.indexOf(null);
  if (emptySlot >= 0) {
    player.weapons[emptySlot] = { type, mag: def.mag };
    player.activeSlot = emptySlot;
  } else {
    const old = currentWeapon();
    if (old && old.type !== type) {
      world.addLootDrop(player.pos.x, player.pos.z,
        [{ type: "weapon", subtype: old.type }]);
    }
    player.weapons[player.activeSlot] = { type, mag: def.mag };
  }
  player.ammo[type] += def.ammoBonus;
  player.reloadTimer = 0;
  attachWeaponMesh();
}
function switchSlot(index) {
  if (index === player.activeSlot || !player.weapons[index]) return;
  player.activeSlot = index;
  player.reloadTimer = 0;
  player.fireTimer = Math.max(player.fireTimer, 0.28);
  attachWeaponMesh();
  audio.click();
}
function startReload() {
  const weapon = currentWeapon();
  if (!weapon || player.reloadTimer > 0 || phase !== "play") return;
  const def = WEAPONS[weapon.type];
  if (weapon.mag >= def.mag || player.ammo[weapon.type] <= 0) return;
  player.reloadTimer = def.reload;
  playAnim(player.char, "reload", { once: true, speed: 1.6 / def.reload + 0.4 });
  audio.reload();
}
function useMedkit() {
  if (phase !== "play" || !player.alive || player.inVehicle) return;
  if (player.medkits <= 0 || player.hp >= 100 || player.healTimer > 0) return;
  player.medkits--;
  player.healTotal = 3;
  player.healTimer = 3;
}
function jump() {
  if (phase !== "play" || !player.alive || player.inVehicle) return;
  if (player.grounded) {
    player.velY = 5.4;
    player.grounded = false;
  }
}
function deployChute() {
  if (phase !== "drop" || player.drop.chute) return;
  player.drop.chute = true;
  chuteMesh.visible = true;
  audio.parachute();
}
function throwGrenade() {
  if (phase !== "play" || !player.alive || player.inVehicle) return;
  if (player.grenades <= 0) return;
  player.grenades--;
  const mesh = new THREE.Mesh(
    new THREE.SphereGeometry(0.09, 10, 8),
    new THREE.MeshStandardMaterial({ color: 0x3d4a34, roughness: 0.6 }));
  mesh.castShadow = true;
  headingForward(player.heading, _fwd);
  const dir = new THREE.Vector3(
    Math.sin(player.heading) * Math.cos(player.pitch),
    Math.sin(player.pitch) + 0.32,
    -Math.cos(player.heading) * Math.cos(player.pitch)).normalize();
  const pos = player.pos.clone().add(new THREE.Vector3(0, 1.55, 0))
    .addScaledVector(_fwd, 0.5);
  mesh.position.copy(pos);
  matchScene.add(mesh);
  grenades.push({
    mesh, pos, vel: dir.multiplyScalar(19), fuse: 2.3,
  });
  audio.throwWhoosh();
}
function explode(pos) {
  const distPlayer = dist2d(pos.x, pos.z, player.pos.x, player.pos.z);
  spawnParticles(pos, 0xff8a3a, 46, 9, 0.7, -4, 0.8);
  spawnParticles(pos, 0x555049, 30, 5, 1.4, 1.5, 0.9);
  explosionLight.position.copy(pos).y += 1;
  explosionLight.intensity = 90;
  audio.explosion(distPlayer);
  shake = Math.max(shake, clamp(0.55 - distPlayer * 0.012, 0, 0.55));
  const radius = 7.5;
  for (const bot of botManager.bots) {
    if (!bot.alive) continue;
    const d = bot.pos.distanceTo(pos);
    // walls/floors occlude blast; doorways/windows pass (LOS ray)
    const chest = bot.pos.clone(); chest.y += 1.1;
    const blastFrom = pos.clone(); blastFrom.y += 0.25;
    if (d < radius && world.lineOfSight(blastFrom, chest)) {
      const dmg = 88 * (1 - d / radius) + 8;
      botManager.damageBot(bot, dmg, "You", "FRAG", false, true);
      player.stats.damage += dmg;
    }
  }
  const pd = player.pos.distanceTo(pos);
  const pChest = player.pos.clone(); pChest.y += 1.1;
  const pBlast = pos.clone(); pBlast.y += 0.25;
  if (pd < radius && player.alive && world.lineOfSight(pBlast, pChest)) {
    damagePlayer((88 * (1 - pd / radius) + 8) * 0.55, pos, "Your grenade", "FRAG");
  }
}
function updateGrenades(dt) {
  for (let i = grenades.length - 1; i >= 0; i--) {
    const g = grenades[i];
    g.fuse -= dt;
    g.vel.y -= 13.5 * dt;
    g.pos.addScaledVector(g.vel, dt);
    const ground = world.groundHeightAt(g.pos.x, g.pos.z, g.pos.y) + 0.09; // floors/stairs indoors
    if (g.pos.y < ground) {
      g.pos.y = ground;
      g.vel.y = Math.abs(g.vel.y) > 1.6 ? -g.vel.y * 0.42 : 0;
      g.vel.x *= 0.72; g.vel.z *= 0.72;
    }
    world.resolveCollision(g.pos, 0.12);
    g.mesh.position.copy(g.pos);
    g.mesh.rotation.x += dt * 7;
    if (g.fuse <= 0) {
      explode(g.pos.clone());
      matchScene.remove(g.mesh);
      grenades.splice(i, 1);
    }
  }
}

function raySphere(origin, dir, centre, radius) {
  _v3.subVectors(centre, origin);
  const along = _v3.dot(dir);
  if (along < 0) return null;
  const perp2 = _v3.lengthSq() - along * along;
  if (perp2 > radius * radius) return null;
  return along - Math.sqrt(radius * radius - perp2);
}
function shoot() {
  const weapon = currentWeapon();
  const def = WEAPONS[weapon.type];
  weapon.mag--;
  player.fireTimer = 60 / def.rpm;
  player.animTimer = 0.35;
  // Gate B: authored fire/recoil clip, one-shot over aim pose
  if (player.char.actions && player.char.actions.fire) {
    playAnim(player.char, "fire", { once: true, restart: true, fade: 0.05,
      speed: clamp(def.rpm / 240, 1, 3.2) });
  }
  const spreadDeg = (player.ads ? def.spreadAds : def.spreadHip)
    * (player.speed > 3 ? 1.5 : 1) * (!player.grounded ? 1.8 : 1);
  const baseDir = new THREE.Vector3(
    Math.sin(player.heading) * Math.cos(player.pitch),
    Math.sin(player.pitch),
    -Math.cos(player.heading) * Math.cos(player.pitch));
  headingRight(player.heading, _right);
  const up = new THREE.Vector3().crossVectors(_right, baseDir).normalize();
  headingForward(player.heading, _fwd);
  const muzzle = player.pos.clone()
    .add(new THREE.Vector3(0, player.crouch ? 1.18 : 1.45, 0))
    .addScaledVector(_fwd, 0.72).addScaledVector(_right, 0.24);
  audio.shot(weapon.type, 0);
  muzzleLight.position.copy(muzzle);
  muzzleLight.intensity = weapon.type === "sniper" ? 46 : 26;
  spawnParticles(muzzle, 0xffc46b, 3, 2.2, 0.16, 0, 0.3);
  shake = Math.max(shake, weapon.type === "sniper" ? 0.16
    : weapon.type === "shotgun" ? 0.13 : 0.045);
  player.pitch = clamp(player.pitch + (weapon.type === "sniper" ? 0.035 : 0.008), -0.62, 0.98);

  for (let p = 0; p < def.pellets; p++) {
    player.stats.shots++;
    const spreadRad = spreadDeg * Math.PI / 180;
    const dir = baseDir.clone()
      .addScaledVector(_right, (Math.random() + Math.random() - 1) * Math.tan(spreadRad))
      .addScaledVector(up, (Math.random() + Math.random() - 1) * Math.tan(spreadRad))
      .normalize();
    const worldHit = world.raycast(camera.position, dir, def.range);
    const maxT = worldHit ? worldHit.dist : def.range;
    let bestBot = null, bestT = maxT, headshot = false;
    for (const bot of botManager.bots) {
      if (!bot.alive) continue;
      const spheres = [
        [new THREE.Vector3(bot.pos.x, bot.pos.y + 1.62, bot.pos.z), 0.27, true],
        [new THREE.Vector3(bot.pos.x, bot.pos.y + 1.12, bot.pos.z), 0.45, false],
        [new THREE.Vector3(bot.pos.x, bot.pos.y + 0.45, bot.pos.z), 0.4, false],
      ];
      for (const [centre, radius, isHead] of spheres) {
        const t = raySphere(camera.position, dir, centre, radius);
        if (t !== null && t < bestT && t > 0.4) {
          bestT = t; bestBot = bot; headshot = isHead;
        }
      }
    }
    const hitPoint = camera.position.clone().addScaledVector(dir, bestT);
    spawnTracer(muzzle, hitPoint);
    if (bestBot) {
      player.stats.hits++;
      const falloff = weapon.type === "sniper" ? 1
        : clamp(1 - Math.max(0, bestT - def.range * 0.4) / (def.range * 0.9), 0.5, 1);
      const dmg = def.dmg * falloff
        * (headshot ? (weapon.type === "shotgun" ? 1.5 : 2) : 1);
      const hpBefore = bestBot.hp;
      const killed = botManager.damageBot(
        bestBot, dmg, "You", def.name, headshot, true);
      player.stats.damage += Math.min(dmg, hpBefore);
      spawnParticles(hitPoint, 0xd84a3a, 7, 2.6, 0.45, -5);
      hud.hitmarker(killed);
      audio.hit(killed);
    } else if (worldHit) {
      spawnParticles(hitPoint,
        worldHit.kind === "terrain" ? 0xa89068 : 0xcfc8b8, 6, 2.2, 0.5, -6);
    }
  }
  if (weapon.mag === 0) setTimeout(() => startReload(), 240);
}
function punch() {
  player.fireTimer = 0.45;
  player.animTimer = 0.3;
  headingForward(player.heading, _fwd);
  let best = null, bestD = 2.2;
  for (const bot of botManager.bots) {
    if (!bot.alive) continue;
    const dx = bot.pos.x - player.pos.x, dz = bot.pos.z - player.pos.z;
    const d = Math.hypot(dx, dz);
    if (d < bestD && (dx * _fwd.x + dz * _fwd.z) / (d || 1) > 0.35) {
      best = bot; bestD = d;
    }
  }
  audio.punch();
  if (best) {
    const killed = botManager.damageBot(best, 14, "You", "Fists", false, true);
    player.stats.damage += 14;
    hud.hitmarker(killed);
    audio.hit(killed);
  }
}
function handleFire(dt) {
  player.fireTimer -= dt;
  if (phase !== "play" || !player.alive || player.inVehicle || player.healTimer > 0) return;
  const weapon = currentWeapon();
  if (!input.fireHeld) return;
  if (!weapon) {
    if (player.firePressed && player.fireTimer <= 0) punch();
    return;
  }
  const def = WEAPONS[weapon.type];
  if (!def.auto && !player.firePressed) return;
  if (player.fireTimer > 0 || player.reloadTimer > 0) return;
  if (weapon.mag <= 0) {
    audio.dryFire();
    player.fireTimer = 0.32;
    startReload();
    return;
  }
  shoot();
}

function damagePlayer(dmg, fromPos, attacker, weaponLabel) {
  if (!player.alive || phase === "end" || phase === "lobby") return;
  if (player.inVehicle) dmg *= 0.65;
  player.hp -= dmg;
  player.healTimer = 0;
  hud.hurt(0.4 + dmg / 90);
  if (fromPos) {
    const rel = headingOf(fromPos.x - player.pos.x, fromPos.z - player.pos.z)
      - player.heading;
    hud.damageDirection(rel);
  }
  hurtSoundTimer -= 1;
  if (hurtSoundTimer <= 0) { audio.hurt(); hurtSoundTimer = 3; }
  shake = Math.max(shake, 0.12);
  if (player.hp <= 0) {
    player.hp = 0;
    player.alive = false;
    player.deathRank = botManager.aliveCount + 1;
    hud.killFeed(`${attacker} ▸ You (${weaponLabel})`, true);
    hud.banner(`Eliminated by ${attacker}`, 2600);
    if (player.inVehicle) exitVehicle();
    player.char.root.visible = true;
    audio.defeat();
    audio.engineStop();
    wonPending = false;
    endTimer = 2.0;
  }
}
function handleKill(killer, victim, weaponLabel, fromPlayer, headshot) {
  if (victim === "You") return; // damagePlayer already reported it
  hud.killFeed(
    `${killer} ▸ ${victim} (${weaponLabel}${headshot ? " · headshot" : ""})`,
    fromPlayer);
  if (fromPlayer) {
    player.stats.kills++;
    hud.hitmarker(true);
    audio.hit(true);
  }
}
function handleBotDeath(bot) {
  const drops = [];
  if (Math.random() < 0.65) drops.push({ type: "medkit" });
  drops.push({ type: "ammo", amount: 24 });
  if (Math.random() < 0.4) drops.push({ type: "weapon", subtype: bot.weapon });
  if (Math.random() < 0.3) drops.push({ type: "grenade", amount: 1 });
  world.addLootDrop(bot.pos.x, bot.pos.z, drops);
}

// ---------- interaction / loot / vehicle ----------
function computeInteract() {
  interactTarget = null;
  if (phase !== "play" || !player.alive) return null;
  if (player.inVehicle) return { kind: "exit" };
  const loot = world.nearestLoot(player.pos.x, player.pos.z, 2.7, player.pos.y);
  let buggy = null, buggyD = 4.2;
  for (const b of buggies) {
    const d = dist2d(player.pos.x, player.pos.z, b.pos.x, b.pos.z);
    if (d < buggyD) { buggyD = d; buggy = b; }
  }
  if (loot && (!buggy || dist2d(player.pos.x, player.pos.z, loot.x, loot.z) <= buggyD)) {
    interactTarget = { kind: "loot", item: loot };
  } else if (buggy) {
    interactTarget = { kind: "buggy", buggy };
  }
  return interactTarget;
}
function interact() {
  if (phase === "drop") { deployChute(); return; }
  if (phase !== "play" || !player.alive) return;
  const target = computeInteract();
  if (!target) return;
  if (target.kind === "exit") exitVehicle();
  else if (target.kind === "buggy") enterVehicle(target.buggy);
  else if (target.kind === "loot") takeLoot(target.item);
}
function takeLoot(item) {
  world.takeLoot(item);
  audio.pickup();
  switch (item.type) {
    case "weapon":
      giveWeapon(item.subtype);
      break;
    case "ammo": {
      const weapon = currentWeapon();
      const type = weapon ? weapon.type : "ar";
      player.ammo[type] += item.amount;
      break;
    }
    case "medkit": player.medkits++; break;
    case "drink":
      player.boost = clamp(player.boost + 60, 0, 100);
      break;
    case "grenade": player.grenades += item.amount; break;
  }
  hud.killFeed(`Picked up ${item.label}`);
}
function enterVehicle(buggy) {
  player.inVehicle = buggy;
  player.char.root.visible = false;
  player.crouch = false;
  audio.engineStart();
  hud.banner("Buggy — WASD to drive, F to exit", 2400);
}
function exitVehicle() {
  const buggy = player.inVehicle;
  if (!buggy) return;
  headingRight(buggy.heading, _right);
  player.pos.copy(buggy.pos).addScaledVector(_right, -2.3);
  player.pos.y = heightAt(player.pos.x, player.pos.z);
  world.resolveCollision(player.pos, 0.42);
  player.inVehicle = null;
  player.char.root.visible = true;
  audio.engineStop();
}

// ---------- per-frame updates ----------
function moveInput() {
  let f = (input.keys.has("KeyW") || input.keys.has("ArrowUp") ? 1 : 0)
    - (input.keys.has("KeyS") || input.keys.has("ArrowDown") ? 1 : 0)
    - input.joyY;
  let r = (input.keys.has("KeyD") || input.keys.has("ArrowRight") ? 1 : 0)
    - (input.keys.has("KeyA") || input.keys.has("ArrowLeft") ? 1 : 0)
    + input.joyX;
  const len = Math.hypot(f, r);
  if (len > 1) { f /= len; r /= len; }
  return { f, r, mag: Math.min(1, len) };
}
function applyLook() {
  if (input.lookDX || input.lookDY) {
    player.heading += input.lookDX * 0.0042 * settings.sensitivity;
    player.pitch = clamp(
      player.pitch - input.lookDY * 0.0042 * settings.sensitivity, -0.62, 0.98);
    input.lookDX = 0; input.lookDY = 0;
  }
}

function updateDrop(dt) {
  applyLook();
  const { f, r } = moveInput();
  headingForward(player.heading, _fwd);
  headingRight(player.heading, _right);
  const maxSteer = player.drop.chute ? 7.5 : 13.5;
  _v1.set(0, 0, 0).addScaledVector(_fwd, f).addScaledVector(_right, r)
    .multiplyScalar(maxSteer);
  player.drop.vel.x = damp(player.drop.vel.x, _v1.x, player.drop.chute ? 1.4 : 0.8, dt);
  player.drop.vel.z = damp(player.drop.vel.z, _v1.z, player.drop.chute ? 1.4 : 0.8, dt);
  const targetFall = player.drop.chute ? 5.6 : 24;
  player.drop.fallSpeed = damp(player.drop.fallSpeed, targetFall, 1.1, dt);
  player.pos.x += player.drop.vel.x * dt;
  player.pos.z += player.drop.vel.z * dt;
  player.pos.y -= player.drop.fallSpeed * dt;
  const rr = Math.hypot(player.pos.x, player.pos.z);
  if (rr > 222) { player.pos.x *= 222 / rr; player.pos.z *= 222 / rr; }
  const ground = heightAt(player.pos.x, player.pos.z);
  const altitude = player.pos.y - ground;
  if (!player.drop.chute && altitude < 42) deployChute();
  player.speed = Math.hypot(player.drop.vel.x, player.drop.vel.z);
  player.char.root.position.copy(player.pos);
  player.char.root.rotation.y = -player.heading;
  player.char.root.rotation.x = damp(
    player.char.root.rotation.x, player.drop.chute ? 0 : -0.5, 3, dt);
  if (player.char.currentName !== "idle") playAnim(player.char, "idle");
  if (player.char.mixer) player.char.mixer.update(dt);
  if (chuteMesh.visible) {
    chuteMesh.position.copy(player.pos).y += 1.35; // harness point at shoulders
    chuteMesh.rotation.y = -player.heading;
    chuteMesh.rotation.z = Math.sin(matchTime * 1.3) * 0.06;
  }
  if (altitude <= 0.05) {
    player.pos.y = ground;
    player.drop.active = false;
    phase = "play";
    chuteMesh.visible = false;
    player.char.root.rotation.x = 0;
    audio.land();
    shake = Math.max(shake, 0.22);
    const town = TOWNS.reduce((best, t) => {
      const d = dist2d(player.pos.x, player.pos.z, t.x, t.z);
      return d < best.d ? { t, d } : best;
    }, { t: null, d: Infinity });
    hud.banner(town.d < town.t.radius + 24
      ? `Landed near ${town.t.name} — loot up!`
      : "Landed — find loot and stay in the zone", 3000);
  }
}

function updateVehicle(dt) {
  const buggy = player.inVehicle;
  const { f, r } = moveInput();
  const throttle = f;
  if (throttle !== 0) {
    buggy.speed += throttle * (throttle > 0 ? 13.5 : 9) * dt;
  } else {
    buggy.speed = damp(buggy.speed, 0, 0.45, dt);
  }
  if (throttle < 0 && buggy.speed > 1) buggy.speed -= 22 * dt; // brake
  if (throttle > 0 && buggy.speed < -1) buggy.speed += 22 * dt;
  buggy.speed = clamp(buggy.speed, -8.5, 27);
  buggy.steer = damp(buggy.steer, r, 8, dt);
  buggy.heading += buggy.steer * clamp(buggy.speed * 0.085, -1.05, 1.05) * dt;
  headingForward(buggy.heading, _fwd);
  const beforeX = buggy.pos.x, beforeZ = buggy.pos.z;
  buggy.pos.addScaledVector(_fwd, buggy.speed * dt);
  world.resolveCollision(buggy.pos, 1.55);
  const pushed = Math.hypot(buggy.pos.x - beforeX, buggy.pos.z - beforeZ);
  const expected = Math.abs(buggy.speed) * dt;
  if (expected > 0.01 && pushed < expected * 0.45 && Math.abs(buggy.speed) > 4) {
    buggy.speed *= 0.35;
    shake = Math.max(shake, 0.3);
    audio.land();
  }
  buggy.pos.y = damp(buggy.pos.y, heightAt(buggy.pos.x, buggy.pos.z), 10, dt);
  // orient to terrain
  headingRight(buggy.heading, _right);
  const hF = heightAt(buggy.pos.x + _fwd.x * 1.4, buggy.pos.z + _fwd.z * 1.4);
  const hB = heightAt(buggy.pos.x - _fwd.x * 1.4, buggy.pos.z - _fwd.z * 1.4);
  const hL = heightAt(buggy.pos.x - _right.x * 0.9, buggy.pos.z - _right.z * 0.9);
  const hR = heightAt(buggy.pos.x + _right.x * 0.9, buggy.pos.z + _right.z * 0.9);
  buggy.group.position.copy(buggy.pos);
  buggy.group.rotation.y = -buggy.heading;
  buggy.group.rotation.x = Math.atan2(hF - hB, 2.8) * 0.85;
  buggy.group.rotation.z = Math.atan2(hR - hL, 1.8) * 0.85;
  for (const wheel of buggy.wheels) {
    if (wheel.front) wheel.holder.rotation.y = buggy.steer * 0.42;
    for (const child of wheel.holder.children) {
      child.rotation.x += (buggy.speed * dt) / 0.42;
    }
  }
  // run over bots
  if (Math.abs(buggy.speed) > 6) {
    for (const bot of botManager.bots) {
      if (!bot.alive) continue;
      const cooldown = buggy.runOverCooldown.get(bot.id) || 0;
      if (matchTime < cooldown) continue;
      if (dist2d(buggy.pos.x, buggy.pos.z, bot.pos.x, bot.pos.z) < 2.1) {
        buggy.runOverCooldown.set(bot.id, matchTime + 2);
        botManager.damageBot(bot, 58, "You", "BUGGY", false, true);
        player.stats.damage += 58;
        shake = Math.max(shake, 0.28);
        audio.punch();
      }
    }
  }
  player.pos.copy(buggy.pos);
  player.speed = Math.abs(buggy.speed);
  player.heading = angleLerp(player.heading, buggy.heading, clamp(dt * 3.2, 0, 1));
  player.pitch = damp(player.pitch, 0.1, 3, dt);
  audio.engineUpdate(Math.abs(buggy.speed) / 27, Math.abs(throttle));
}

function updatePlayer(dt) {
  applyLook();
  player.animTimer -= dt;
  if (!player.alive) {
    // death fall
    player.char.root.rotation.x = damp(player.char.root.rotation.x, -Math.PI / 2 * 0.94, 5, dt);
    if (player.char.mixer) player.char.mixer.update(dt);
    return;
  }
  if (player.inVehicle) {
    updateVehicle(dt);
    handleFire(dt);
    return;
  }
  const { f, r, mag } = moveInput();
  player.ads = (input.adsHeld || input.adsTouch) && !!currentWeapon()
    && player.reloadTimer <= 0 && !player.sprinting;
  const wantSprint = (input.keys.has("ShiftLeft") || input.keys.has("ShiftRight")
    || (input.isTouch && mag > 0.94))
    && f > 0.25 && !player.ads && !player.crouch && player.stamina > 0
    && player.healTimer <= 0;
  player.sprinting = wantSprint && mag > 0.1;
  if (player.sprinting) {
    player.stamina = Math.max(0, player.stamina - 15 * dt);
    player.staminaDelay = 1;
  } else {
    player.staminaDelay -= dt;
    if (player.staminaDelay <= 0) {
      player.stamina = Math.min(100, player.stamina + 13 * dt);
    }
  }
  let maxSpeed = player.crouch ? 2.4 : player.ads ? 2.9 : player.sprinting ? 7.3 : 4.7;
  if (player.healTimer > 0) maxSpeed = Math.min(maxSpeed, 2.2);
  if (player.boost > 0) maxSpeed *= 1.05;
  headingForward(player.heading, _fwd);
  headingRight(player.heading, _right);
  _v1.set(0, 0, 0).addScaledVector(_fwd, f).addScaledVector(_right, r);
  if (_v1.lengthSq() > 1) _v1.normalize();
  _v1.multiplyScalar(maxSpeed * Math.max(mag, _v1.length() > 0 ? 0.35 : 0));
  if (!player.moveVel) player.moveVel = new THREE.Vector3();
  const accel = player.grounded ? 11 : 2.2;
  player.moveVel.x = damp(player.moveVel.x, _v1.x, accel, dt);
  player.moveVel.z = damp(player.moveVel.z, _v1.z, accel, dt);
  player.pos.x += player.moveVel.x * dt;
  player.pos.z += player.moveVel.z * dt;
  world.resolveCollision(player.pos, 0.42);
  player.speed = Math.hypot(player.moveVel.x, player.moveVel.z);

  const ground = world.groundHeightAt(player.pos.x, player.pos.z, player.pos.y);
  if (!player.grounded || player.pos.y > ground + 0.02) {
    player.velY -= 14.5 * dt;
    player.pos.y += player.velY * dt;
    if (player.pos.y <= ground) {
      player.pos.y = ground;
      if (player.velY < -12) {
        damagePlayer((-player.velY - 12) * 4, null, "Fall damage", "FALL");
      }
      if (player.velY < -3.5) audio.land();
      player.velY = 0;
      player.grounded = true;
    }
  } else {
    player.pos.y = ground;
    player.grounded = true;
  }

  // reload / heal / boost
  if (player.reloadTimer > 0) {
    player.reloadTimer -= dt;
    if (player.reloadTimer <= 0) {
      const weapon = currentWeapon();
      if (weapon) {
        const def = WEAPONS[weapon.type];
        const need = def.mag - weapon.mag;
        const take = Math.min(need, player.ammo[weapon.type]);
        weapon.mag += take;
        player.ammo[weapon.type] -= take;
      }
    }
  }
  if (player.healTimer > 0) {
    player.healTimer -= dt;
    if (player.healTimer <= 0) {
      player.hp = Math.min(100, player.hp + 60);
      audio.heal();
      hud.killFeed("Medkit used (+60 HP)");
    }
  }
  if (player.boost > 0) {
    player.boost = Math.max(0, player.boost - dt * 1.15);
    if (player.hp < 100) player.hp = Math.min(100, player.hp + dt * 0.85);
  }
  handleFire(dt);

  // footsteps
  if (player.grounded && player.speed > 1.2) {
    player.stepTimer -= dt * player.speed;
    if (player.stepTimer <= 0) {
      player.stepTimer = player.sprinting ? 3.4 : 2.7;
      audio.footstep(player.sprinting);
    }
  }
  // animation
  const moving = player.speed > 0.6;
  let wantAnim = "idle";
  if (player.reloadTimer > 0) wantAnim = "reload";
  else if ((player.ads || player.animTimer > 0) && currentWeapon() && !moving) wantAnim = "aim";
  else if (moving) wantAnim = "walk";
  else if (player.animTimer > 0 && currentWeapon()) wantAnim = "aim";
  const firing = player.char.currentName === "fire" && player.char.current
    && player.char.current.isRunning() && player.fireTimer > -0.12;
  if (!firing && player.char.currentName !== wantAnim && wantAnim !== "reload") {
    playAnim(player.char, wantAnim);
  } else if (wantAnim === "walk" && player.char.current) {
    player.char.current.timeScale = clamp(player.speed / 4.4, 0.55, 1.75);
  }
  if (player.char.mixer) player.char.mixer.update(dt);
  else if (player.char.limbs) {
    const t = matchTime * (moving ? 8 : 1.7);
    const swing = moving ? Math.sin(t) * 0.55 : Math.sin(t) * 0.05;
    const aiming = player.ads || player.animTimer > 0;
    player.char.limbs.armL.rotation.x = aiming ? -1.25 : swing;
    player.char.limbs.armR.rotation.x = aiming ? -1.35 : -swing;
    player.char.limbs.legL.rotation.x = -swing;
    player.char.limbs.legR.rotation.x = swing;
  }
  player.char.root.position.copy(player.pos);
  player.char.root.rotation.y = -player.heading;
  player.char.root.rotation.x = 0;
  const targetScaleY = player.crouch ? 0.8 : 1;
  player.char.root.scale.y = damp(player.char.root.scale.y, targetScaleY, 12, dt);
}

function updateZone(dt) {
  const phaseDef = ZONE_PHASES[zone.phaseIndex];
  if (phaseDef) {
    zone.timer -= dt;
    if (zone.state === "wait") {
      if (zone.timer <= 10 && !zone.warned) {
        zone.warned = true;
        hud.banner("Blue zone shrinks in 10 seconds", 2400);
        audio.zoneWarn();
      }
      if (zone.timer <= 0) {
        zone.state = "shrink";
        zone.timer = phaseDef.shrink;
        zone.fromX = zone.x; zone.fromZ = zone.z; zone.fromRadius = zone.radius;
        hud.banner("Blue zone is shrinking — move!", 2600);
        audio.zoneWarn();
      }
    } else if (zone.state === "shrink") {
      const t = clamp(1 - zone.timer / phaseDef.shrink, 0, 1);
      zone.x = lerp(zone.fromX, zone.nextX, t);
      zone.z = lerp(zone.fromZ, zone.nextZ, t);
      zone.radius = lerp(zone.fromRadius, zone.nextRadius, t);
      zone.dps = phaseDef.dps;
      if (zone.timer <= 0) {
        zone.x = zone.nextX; zone.z = zone.nextZ; zone.radius = zone.nextRadius;
        zone.phaseIndex++;
        zone.warned = false;
        if (ZONE_PHASES[zone.phaseIndex]) {
          zone.state = "wait";
          zone.timer = ZONE_PHASES[zone.phaseIndex].wait;
          chooseNextZone();
        } else {
          zone.state = "done";
          zone.nextRadius = null;
        }
      }
    }
  }
  world.setZone(zone.x, zone.z, zone.radius);
  // player zone damage
  if (player.alive && zone.dps > 0
      && dist2d(player.pos.x, player.pos.z, zone.x, zone.z) > zone.radius) {
    player.zoneTick += dt;
    if (player.zoneTick >= 1) {
      player.zoneTick = 0;
      damagePlayer(zone.dps, null, "Blue Zone", "ZONE");
      hud.banner("You are outside the blue zone!", 1400);
    }
  } else {
    player.zoneTick = 0;
  }
}

function startAirdrop() {
  const ang = Math.random() * TAU;
  const r = Math.random() * Math.min(zone.radius * 0.65, 150);
  const dropX = clamp(zone.x + Math.cos(ang) * r, -185, 185);
  const dropZ = clamp(zone.z + Math.sin(ang) * r, -185, 185);
  const heading = Math.random() * TAU;
  headingForward(heading, _fwd);
  const group = new THREE.Group();
  // airdrop.glb already includes its canopy (origin at crate bottom);
  // the procedural fallback is crate-only, so add a canopy for that case.
  const crate = cloneMerged("airdrop");
  group.add(crate);
  let canopy = null;
  if (!hasAsset("airdrop")) {
    canopy = cloneMerged("parachute");
    canopy.position.y = 1.5;
    canopy.scale.setScalar(0.85);
    group.add(canopy);
  }
  group.visible = false;
  matchScene.add(group);
  airdrop = {
    state: "plane", group, canopy,
    dropPoint: new THREE.Vector3(dropX, 0, dropZ),
    planePos: new THREE.Vector3(dropX - _fwd.x * 330, 88, dropZ - _fwd.z * 330),
    planeDir: _fwd.clone(), planeHeading: heading,
    pos: new THREE.Vector3(dropX, 86, dropZ),
    smokeTimer: 0, smokeTime: 0, sniperItem: null, released: false,
  };
  planeMesh.visible = true;
  hud.banner("Airdrop incoming — check the minimap", 3200);
  audio.zoneWarn();
}
function updateAirdrop(dt) {
  if (!airdrop) {
    if (airdropSchedule.length && matchTime > airdropSchedule[0]
        && botManager.aliveCount > 3 && phase === "play") {
      airdropSchedule.shift();
      startAirdrop();
    }
    return;
  }
  const ad = airdrop;
  if (ad.state === "plane" || ad.state === "falling" || ad.state === "landed") {
    ad.planePos.addScaledVector(ad.planeDir, 58 * dt);
    planeMesh.position.copy(ad.planePos);
    planeMesh.rotation.y = -ad.planeHeading;
    if (Math.hypot(ad.planePos.x, ad.planePos.z) > 430) planeMesh.visible = false;
  }
  if (ad.state === "plane") {
    const toDrop = _v1.subVectors(ad.dropPoint, ad.planePos);
    if (toDrop.dot(ad.planeDir) <= 0) {
      ad.state = "falling";
      ad.group.visible = true;
      ad.pos.set(ad.dropPoint.x, 84, ad.dropPoint.z);
    }
  } else if (ad.state === "falling") {
    ad.pos.y -= 6.2 * dt;
    ad.pos.x = ad.dropPoint.x + Math.sin(matchTime * 0.9) * 1.6;
    ad.pos.z = ad.dropPoint.z + Math.cos(matchTime * 0.7) * 1.6;
    ad.group.position.copy(ad.pos);
    ad.group.rotation.z = Math.sin(matchTime * 0.9) * 0.08;
    const ground = heightAt(ad.pos.x, ad.pos.z);
    if (ad.pos.y <= ground) {
      ad.pos.y = ground;
      ad.state = "landed";
      if (ad.canopy) ad.canopy.visible = false;
      else {
        // swap crate+canopy GLB for a plain landed crate
        ad.group.clear();
        const landed = cloneMerged("crate");
        landed.scale.setScalar(1.9);
        ad.group.add(landed);
      }
      ad.group.position.copy(ad.pos);
      ad.group.rotation.z = 0;
      world.addLootDrop(ad.pos.x, ad.pos.z, [
        { type: "weapon", subtype: "sniper" },
        { type: "medkit" },
        { type: "ammo", amount: 20 },
        { type: "grenade", amount: 1 },
      ]);
      ad.sniperItem = world.loot[world.loot.length - 4];
      hud.banner("Airdrop has landed — sniper rifle inside", 3200);
      audio.land();
    }
  } else if (ad.state === "landed") {
    ad.smokeTime += dt;
    ad.smokeTimer -= dt;
    if (ad.smokeTime < 50 && ad.smokeTimer <= 0) {
      ad.smokeTimer = 0.14;
      _v1.copy(ad.pos).y += 1.4;
      spawnParticles(_v1, 0xe03a2a, 2, 0.7, 2.6, 2.2, 1);
    }
  }
}

// ---------- camera ----------
const camTargetPos = new THREE.Vector3(0, 3, 10);
let currentFov = 62;
function updateCamera(dt) {
  if (phase === "lobby" || phase === "loading") {
    const t = performance.now() / 1000;
    camera.position.set(-0.55 + Math.sin(t * 0.16) * 0.3, 1.78, -4.2);
    camera.lookAt(-1.5, 1.0, 0);
    if (Math.abs(currentFov - 46) > 0.1) {
      currentFov = damp(currentFov, 46, 6, dt);
      camera.fov = currentFov;
      camera.updateProjectionMatrix();
    }
    if (lobbyHero) {
      lobbyHero.root.rotation.y = -0.32 + Math.sin(t * 0.38) * 0.42;
      if (lobbyHero.mixer) lobbyHero.mixer.update(dt);
    }
    return;
  }
  const weapon = currentWeapon();
  const scoped = player.ads && weapon && weapon.type === "sniper" && player.alive;
  player.scoped = scoped;
  if (player.char) {
    player.char.root.visible = !player.inVehicle && !scoped;
  }
  const fwd3 = _v1.set(
    Math.sin(player.heading) * Math.cos(player.pitch),
    Math.sin(player.pitch),
    -Math.cos(player.heading) * Math.cos(player.pitch));
  headingRight(player.heading, _right);
  let back = 3.7, shoulder = 0.74, up = player.crouch ? 1.28 : 1.62;
  if (player.ads) { back = 1.75; shoulder = 0.56; }
  if (scoped) { back = 0.25; shoulder = 0; up = 1.58; }
  if (phase === "drop") { back = 6.4; shoulder = 0; up = 1.4; }
  if (player.inVehicle) { back = 8.2; shoulder = 0; up = 2.6; }
  if (!player.alive) { back = 5.5; shoulder = 0; up = 2.2; }
  const anchor = _v2.copy(player.pos);
  anchor.y += up;
  const desired = _v3.copy(anchor)
    .addScaledVector(fwd3, -back)
    .addScaledVector(_right, shoulder);
  // camera collision against buildings/terrain
  const toCam = desired.clone().sub(anchor);
  const camDist = toCam.length();
  if (camDist > 0.05 && phase !== "drop") {
    const hit = world.raycast(anchor, toCam.clone().normalize(), camDist);
    if (hit && hit.dist < camDist) {
      desired.copy(anchor).addScaledVector(
        toCam.normalize(), Math.max(0.32, hit.dist - 0.24));
    }
  }
  const groundY = world.groundHeightAt(desired.x, desired.z, desired.y) + 0.34;
  if (desired.y < groundY && phase !== "drop") desired.y = groundY;
  // shorten fast when a wall/ceiling obstructs, recover smoothly
  const curDist = camTargetPos.distanceTo(anchor);
  const wantDist = desired.distanceTo(anchor);
  const lambda = phase === "drop" ? 5.5 : player.inVehicle ? 6.5
    : wantDist < curDist - 0.05 ? 30 : 7.5;
  camTargetPos.x = damp(camTargetPos.x, desired.x, lambda, dt);
  camTargetPos.y = damp(camTargetPos.y, desired.y, lambda, dt);
  camTargetPos.z = damp(camTargetPos.z, desired.z, lambda, dt);
  camera.position.copy(camTargetPos);
  if (shake > 0.001) {
    camera.position.x += (Math.random() - 0.5) * shake * 0.35;
    camera.position.y += (Math.random() - 0.5) * shake * 0.35;
    shake = Math.max(0, shake - dt * 1.7);
  }
  const look = camera.position.clone().addScaledVector(fwd3, 12);
  camera.lookAt(look);
  const targetFov = scoped ? 24 : player.ads ? 47
    : player.sprinting ? 67 : player.inVehicle ? 66 : phase === "drop" ? 64 : 62;
  if (Math.abs(currentFov - targetFov) > 0.05) {
    currentFov = damp(currentFov, targetFov, 10, dt);
    camera.fov = currentFov;
    camera.updateProjectionMatrix();
  }
  // sun shadow follows the player
  const snap = 2;
  const sx = Math.round(player.pos.x / snap) * snap;
  const sz = Math.round(player.pos.z / snap) * snap;
  sun.position.set(sx + SUN_DIR.x * 95, SUN_DIR.y * 95, sz + SUN_DIR.z * 95);
  sun.target.position.set(sx, 0, sz);
}

// ---------- HUD snapshot ----------
let perfText = "—";
let perfTimer = 0;
function updateHud(dt) {
  const weapon = currentWeapon();
  const def = weapon ? WEAPONS[weapon.type] : null;
  const target = computeInteract();
  let promptText = null;
  if (phase === "drop" && !player.drop.chute) {
    promptText = input.isTouch ? "Tap JUMP to deploy parachute" : "[Space] Deploy parachute";
  } else if (target) {
    const key = input.isTouch ? "USE" : "F";
    if (target.kind === "loot") promptText = `[${key}] Pick up ${target.item.label}`;
    else if (target.kind === "buggy") promptText = `[${key}] Drive buggy`;
    else if (target.kind === "exit" && Math.abs(player.inVehicle.speed) < 2) {
      promptText = `[${key}] Exit buggy`;
    }
  }
  hud.prompt(promptText);
  const spreadDeg = def
    ? (player.ads ? def.spreadAds : def.spreadHip) * (player.speed > 3 ? 1.5 : 1)
    : 2;
  const spreadPx = Math.tan(spreadDeg * Math.PI / 180)
    * (innerHeight / 2) / Math.tan(currentFov * Math.PI / 360) + 5;
  let zoneText, zoneDanger = false;
  const outside = dist2d(player.pos.x, player.pos.z, zone.x, zone.z) > zone.radius;
  if (outside && zone.dps > 0) { zoneText = "OUTSIDE ZONE — MOVE!"; zoneDanger = true; }
  else if (zone.state === "wait") {
    const t = Math.max(0, Math.ceil(zone.timer));
    zoneText = `Zone shrinks in ${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
    zoneDanger = zone.timer <= 10;
  } else if (zone.state === "shrink") {
    zoneText = "Zone shrinking!";
    zoneDanger = true;
  } else zoneText = "Final zone";
  const slotInfo = (w) => w
    ? { empty: false, name: WEAPONS[w.type].name, mag: w.mag, reserve: player.ammo[w.type] }
    : { empty: true };
  hud.update({
    alive: botManager.aliveCount + (player.alive ? 1 : 0),
    kills: player.stats.kills,
    health: player.hp,
    boost: player.boost,
    stamina: player.stamina,
    medkits: player.medkits,
    grenades: player.grenades,
    weaponName: def ? def.name + (player.reloadTimer > 0 ? " · reloading…" : "")
      : player.inVehicle ? "Buggy" : "Unarmed (fists)",
    ammoText: weapon ? `${weapon.mag} / ${player.ammo[weapon.type]}` : "—",
    slots: [slotInfo(player.weapons[0]), slotInfo(player.weapons[1])],
    activeSlot: player.activeSlot,
    zoneText, zoneDanger,
    heading: player.heading,
    player: { x: player.pos.x, z: player.pos.z, heading: player.heading },
    zone: {
      x: zone.x, z: zone.z, radius: zone.radius,
      nextX: zone.nextX, nextZ: zone.nextZ, nextRadius: zone.nextRadius,
    },
    airdrop: airdrop && airdrop.state !== "plane"
      && !(airdrop.sniperItem && airdrop.sniperItem.taken)
      ? { x: airdrop.pos.x, z: airdrop.pos.z } : null,
    crosshair: phase === "play" && player.alive && !player.inVehicle && !player.scoped,
    spreadPx: clamp(spreadPx, 5, 90),
    scope: !!player.scoped,
    altitude: {
      show: phase === "drop",
      alt: player.pos.y - heightAt(player.pos.x, player.pos.z),
      speed: player.drop.fallSpeed,
      chute: player.drop.chute,
    },
    healProgress: player.healTimer > 0 ? 1 - player.healTimer / player.healTotal : 0,
    perfText,
  }, dt);
}

// ---------- main loop ----------
const frameTimes = [];
let lastNow = performance.now();
function animate(now) {
  requestAnimationFrame(animate);
  const dtMs = now - lastNow;
  lastNow = now;
  const dt = Math.min(dtMs / 1000, 0.08);
  if (dtMs > 0) {
    frameTimes.push(Math.min(dtMs, 1000));
    if (frameTimes.length > 180) frameTimes.shift();
  }
  if (phase === "lobby" || phase === "loading") {
    updateCamera(dt);
    renderer.render(lobbyScene, camera);
    return;
  }
  if (!paused) {
    if (phase === "drop" || phase === "play") matchTime += dt;
    if (phase === "drop") updateDrop(dt);
    else updatePlayer(dt);
    const altitude = player.pos.y - heightAt(player.pos.x, player.pos.z);
    botManager.update(dt, {
      player: {
        pos: player.pos, hp: player.hp, alive: player.alive,
        crouch: player.crouch, speed: player.speed,
        inVehicle: !!player.inVehicle, altitude,
      },
      zone: { x: zone.x, z: zone.z, radius: zone.radius, dps: zone.dps },
    });
    if (phase === "drop" || phase === "play") {
      updateZone(dt);
      updateAirdrop(dt);
      updateGrenades(dt);
    }
    world.update(dt, player.pos, [player.pos, ...botManager.bots.filter((b) => b.alive).map((b) => b.pos)]);
    for (const buggy of buggies) {
      buggy.group.visible = player.inVehicle === buggy
        || dist2d(buggy.pos.x, buggy.pos.z, player.pos.x, player.pos.z)
          < (settings.quality === "HIGH" ? 190 : 140);
    }
    // fx decay
    for (const t of tracers) {
      if (t.life > 0) {
        t.life -= dt;
        t.mesh.material.opacity = Math.max(0, t.life / 0.075) * 0.85;
        if (t.life <= 0) t.mesh.visible = false;
      }
    }
    updateParticles(dt);
    muzzleLight.intensity = Math.max(0, muzzleLight.intensity - dt * 320);
    explosionLight.intensity = Math.max(0, explosionLight.intensity - dt * 260);
    hurtSoundTimer = Math.max(0, hurtSoundTimer - dt * 2);
    // win / death resolution
    if ((phase === "play" || phase === "drop") && player.alive
        && botManager.aliveCount === 0 && endTimer < 0) {
      wonPending = true;
      endTimer = 1.6;
      hud.banner("Winner Winner Chicken Dinner!", 3000);
    }
    if (endTimer > 0) {
      endTimer -= dt;
      if (endTimer <= 0) endMatch(wonPending);
    }
    player.firePressed = false;
  }
  updateCamera(dt);
  if (phase !== "lobby") updateHud(dt);
  renderer.render(matchScene, camera);
  perfTimer -= dt;
  if (perfTimer <= 0 && frameTimes.length > 8) {
    perfTimer = 0.5;
    const sorted = [...frameTimes].sort((a, b) => a - b);
    const p95 = sorted[Math.floor(sorted.length * 0.95)];
    const avg = frameTimes.reduce((a, b) => a + b, 0) / frameTimes.length;
    const info = renderer.info.render;
    perfText = `${(1000 / avg).toFixed(0)} FPS · p95 ${p95.toFixed(1)} ms · `
      + `${info.calls} calls · ${(info.triangles / 1000).toFixed(0)}k tris · ${settings.quality}`;
    window.__game.stats = {
      fps: 1000 / avg, p95, calls: info.calls, triangles: info.triangles,
      alive: botManager ? botManager.aliveCount + (player.alive ? 1 : 0) : 0,
      phase,
    };
  }
}

function onResize() {
  renderer.setSize(innerWidth, innerHeight);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
}
addEventListener("resize", onResize);
onResize();
applyQuality();
syncSettingsUI();

window.__game = {
  get phase() { return phase; },
  get paused() { return paused; },
  player, settings, stats: {},
  startMatch, backToLobby,
  botsAlive: () => (botManager ? botManager.aliveCount : -1),
  get world() { return world; },
  get bots() { return botManager ? botManager.bots : []; },
  endMatch, giveWeapon,
  missing: () => missingAssets(),
};
requestAnimationFrame(animate);
boot().catch((err) => {
  console.error("GAME_BOOT_ERROR", err);
  const el = document.getElementById("asset-status");
  if (el) el.textContent = `Failed to start: ${err.message}`;
});
