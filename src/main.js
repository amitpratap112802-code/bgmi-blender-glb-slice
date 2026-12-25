import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const params = new URLSearchParams(location.search);
const BREAK = params.get("break") === "1"; // deliberate asset-failure test
let quality = params.get("quality") === "low" ? "LOW" : "HIGH";

const canvas = document.getElementById("scene");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.12;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x9fc3dd);
scene.fog = new THREE.Fog(0x9fc3dd, 26, 70);

const camera = new THREE.PerspectiveCamera(46, 1, 0.1, 200);
camera.position.set(-3.1, 2.0, -6.1);

const controls = new OrbitControls(camera, canvas);
controls.target.set(0.1, 1.05, 0.7);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI * 0.52;
controls.minDistance = 2;
controls.maxDistance = 30;

const hemi = new THREE.HemisphereLight(0xcfe6ff, 0x5c5648, 0.95);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xfff1d8, 2.6);
sun.position.set(-7, 11, -6);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.camera.left = -10; sun.shadow.camera.right = 10;
sun.shadow.camera.top = 10; sun.shadow.camera.bottom = -10;
sun.shadow.camera.far = 40;
sun.shadow.bias = -0.0004;
scene.add(sun);
const fill = new THREE.DirectionalLight(0xbcd4ff, 0.5);
fill.position.set(7, 4, -8);
scene.add(fill);

// procedural plaza ground (also the visual fallback surface)
function groundTexture() {
  const c = document.createElement("canvas");
  c.width = c.height = 512;
  const g = c.getContext("2d");
  g.fillStyle = "#8d8a80"; g.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 9000; i++) {
    const v = 118 + Math.random() * 42;
    g.fillStyle = `rgb(${v},${v - 3},${v - 12})`;
    g.fillRect(Math.random() * 512, Math.random() * 512, 2, 2);
  }
  g.strokeStyle = "rgba(52,50,44,0.85)"; g.lineWidth = 4;
  for (let i = 0; i <= 4; i++) {
    g.beginPath(); g.moveTo(i * 128, 0); g.lineTo(i * 128, 512); g.stroke();
    g.beginPath(); g.moveTo(0, i * 128); g.lineTo(512, i * 128); g.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(20, 20);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}
const ground = new THREE.Mesh(
  new THREE.CircleGeometry(34, 48),
  new THREE.MeshStandardMaterial({ map: groundTexture(), roughness: 0.96 })
);
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);

const loader = new GLTFLoader();
const mixers = [];
const characters = {}; // name -> { root, actions, current }
const status = { loaded: [], errors: [] };
window.__slice = status;

const assetsList = document.getElementById("assets");
function reportAsset(name, ok, detail) {
  const li = document.createElement("li");
  li.className = ok ? "ok" : "err";
  li.textContent = `${name} — ${detail}`;
  assetsList.appendChild(li);
  (ok ? status.loaded : status.errors).push(name);
}

function proceduralFallback(x, label) {
  // Deliberately simple stand-in: proves the game keeps running and the
  // player sees an honest placeholder instead of a crash or invisible man.
  const group = new THREE.Group();
  const body = new THREE.Mesh(
    new THREE.CapsuleGeometry(0.26, 0.95, 6, 14),
    new THREE.MeshStandardMaterial({ color: 0xb3541e, roughness: 0.8 })
  );
  body.position.y = 0.95;
  body.castShadow = true;
  const head = new THREE.Mesh(
    new THREE.SphereGeometry(0.17, 18, 14),
    new THREE.MeshStandardMaterial({ color: 0xd9a066, roughness: 0.7 })
  );
  head.position.y = 1.78;
  head.castShadow = true;
  group.add(body, head);
  group.position.x = x;
  scene.add(group);
  const banner = document.getElementById("fallback-banner");
  banner.hidden = false;
  banner.textContent = `Fallback active: ${label} failed to load, procedural stand-in shown. The slice keeps running.`;
  return group;
}

async function loadGLB(name, url) {
  if (BREAK && name === "hero.glb") url = "assets/models/does-not-exist.glb";
  const gltf = await loader.loadAsync(url);
  gltf.scene.traverse((o) => {
    if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; }
  });
  return gltf;
}

function setupCharacter(name, gltf, position, rotY, phaseOffset) {
  const root = gltf.scene;
  root.position.copy(position);
  root.rotation.y = rotY;
  scene.add(root);
  const mixer = new THREE.AnimationMixer(root);
  mixers.push(mixer);
  const actions = {};
  for (const clip of gltf.animations) {
    const action = mixer.clipAction(clip);
    action.enabled = true;
    actions[clip.name] = action;
  }
  characters[name] = { root, mixer, actions, current: null, phaseOffset };
  return characters[name];
}

function playAnimation(name) {
  for (const ch of Object.values(characters)) {
    const next = ch.actions[name];
    if (!next) continue;
    if (ch.current && ch.current !== next) ch.current.fadeOut(0.25);
    if (name === "aim") { next.setLoop(THREE.LoopOnce); next.clampWhenFinished = true; }
    else next.setLoop(THREE.LoopRepeat);
    next.reset().fadeIn(0.25).play();
    next.time = ch.phaseOffset * next.getClip().duration;
    ch.current = next;
  }
  document.querySelectorAll("[data-anim]").forEach((b) =>
    b.classList.toggle("active", b.dataset.anim === name));
  status.animation = name;
}

let hero = null;
async function init() {
  try {
    const heroGltf = await loadGLB("hero.glb", "assets/models/hero.glb");
    hero = setupCharacter("hero", heroGltf, new THREE.Vector3(0, 0, 0), 0, 0);
    reportAsset("hero.glb", true, `animations: ${heroGltf.animations.map((a) => a.name).join(", ")}`);
  } catch (err) {
    console.error("hero load failed", err);
    proceduralFallback(0, "hero.glb");
    reportAsset("hero.glb", false, "load failed, procedural fallback shown");
  }

  try {
    const botGltf = await loadGLB("bot.glb", "assets/models/bot.glb");
    setupCharacter("bot", botGltf, new THREE.Vector3(-2.3, 0, 0.7), 0.45, 0.5);
    reportAsset("bot.glb", true, "shared skeleton, desert variant");
  } catch (err) {
    console.error("bot load failed", err);
    proceduralFallback(-2.3, "bot.glb");
    reportAsset("bot.glb", false, "load failed, procedural fallback shown");
  }

  try {
    const rifleGltf = await loadGLB("rifle.glb", "assets/models/rifle.glb");
    const rifle = rifleGltf.scene;
    let hand = null;
    if (hero) hero.root.traverse((o) => { if (o.isBone && (o.name === "hand.R" || o.name === "handR")) hand = o; }); // three.js sanitizes "." out of node names
    if (hand) {
      // Rifle origin is the pistol grip; barrel points -Z, sights +Y in
      // glTF space. Offset tuned against the hand.R bone axes.
      rifle.position.set(0.0, 0.02, 0.0);
      rifle.rotation.set(Math.PI / 2, 0, 0);
      hand.add(rifle);
      reportAsset("rifle.glb", true, "attached to hand.R bone");
    } else {
      rifle.position.set(1.6, 1.0, -0.6);
      rifle.rotation.y = Math.PI / 2;
      scene.add(rifle);
      reportAsset("rifle.glb", true, "hero missing, rifle shown on stand-in position");
    }
  } catch (err) {
    console.error("rifle load failed", err);
    reportAsset("rifle.glb", false, "load failed");
  }

  try {
    const buildingGltf = await loadGLB("building.glb", "assets/models/building.glb");
    buildingGltf.scene.position.set(3.6, 0, 7.6);
    scene.add(buildingGltf.scene);
    reportAsset("building.glb", true, "8 m x 6 m modular, 2 floors");
  } catch (err) {
    console.error("building load failed", err);
    reportAsset("building.glb", false, "load failed");
  }

  playAnimation(params.get("anim") || "idle");
  console.log("SLICE_READY", JSON.stringify(status));
}

document.querySelectorAll("[data-anim]").forEach((b) =>
  b.addEventListener("click", () => playAnimation(b.dataset.anim)));

const qualityBtn = document.getElementById("quality");
function applyQuality() {
  const high = quality === "HIGH";
  renderer.setPixelRatio(high ? Math.min(devicePixelRatio, 2) : 1);
  sun.castShadow = high;
  qualityBtn.textContent = `Quality: ${quality}`;
  onResize();
}
qualityBtn.addEventListener("click", () => {
  quality = quality === "HIGH" ? "LOW" : "HIGH";
  applyQuality();
});

function onResize() {
  renderer.setSize(innerWidth, innerHeight);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
}
addEventListener("resize", onResize);
applyQuality();

const statsEl = document.getElementById("stats");
const frameTimes = [];
let last = performance.now();
let lastStats = 0;
function animate(now) {
  requestAnimationFrame(animate);
  const dtMs = now - last;
  last = now;
  if (dtMs < 250) frameTimes.push(dtMs); // ignore load stalls
  if (frameTimes.length > 180) frameTimes.shift();
  const dt = Math.min(dtMs / 1000, 0.05);
  for (const mixer of mixers) mixer.update(dt);
  controls.update();
  renderer.render(scene, camera);
  if (now - lastStats > 300 && frameTimes.length > 20) {
    lastStats = now;
    const sorted = [...frameTimes].sort((a, b) => a - b);
    const p95 = sorted[Math.floor(sorted.length * 0.95)];
    const avg = frameTimes.reduce((a, b) => a + b, 0) / frameTimes.length;
    const info = renderer.info.render;
    statsEl.textContent =
      `${(1000 / avg).toFixed(0)} FPS · frame p95 ${p95.toFixed(1)} ms · ` +
      `${info.calls} draw calls · ${(info.triangles / 1000).toFixed(1)}k triangles · ${quality}`;
    status.stats = { fps: 1000 / avg, p95, calls: info.calls, triangles: info.triangles };
  }
}
requestAnimationFrame(animate);
init();
