// In-match HUD: bars, ammo, minimap, compass, kill feed, hit feedback and
// mobile touch controls. DOM writes are cached so per-frame updates stay
// cheap. Lobby/pause/summary screens are wired in game.js.
import { clamp } from "./util.js";
import { MAP_HALF, TOWNS } from "./world.js?v=20270102c";

const $ = (id) => document.getElementById(id);

export function createHUD(input, callbacks) {
  const els = {
    root: $("hud"),
    alive: $("alive-count"), kills: $("kill-count"),
    compass: $("compass"), minimap: $("minimap"),
    zoneTimer: $("zone-timer"), killfeed: $("killfeed"),
    banner: $("banner"), prompt: $("prompt"),
    crosshair: $("crosshair"), hitmarker: $("hitmarker"),
    hitDir: $("hit-dir"), vignette: $("vignette"), scope: $("scope"),
    healthFill: $("health-fill"), boostFill: $("boost-fill"),
    staminaWrap: $("stamina-wrap"), staminaFill: $("stamina-fill"),
    hpNum: $("hp-num"), medkits: $("medkit-count"), grenades: $("grenade-count"),
    slot1: $("slot-1"), slot2: $("slot-2"),
    ammoBig: $("ammo-big"), weaponName: $("weapon-name"),
    altitude: $("altitude"), altNum: $("alt-num"), altSpeed: $("alt-speed"),
    perf: $("perf"), fallbackNote: $("fallback-note"),
    healWrap: $("heal-wrap"), healFill: $("heal-fill"),
  };
  const compassCtx = els.compass.getContext("2d");
  const minimapCtx = els.minimap.getContext("2d");
  let minimapBase = null;
  let last = {};
  let bannerTimer = null;
  let hitmarkerTimer = null;
  let minimapTimer = 0;

  const setText = (key, el, value) => {
    if (last[key] !== value) { last[key] = value; el.textContent = value; }
  };

  function drawCompass(heading) {
    const c = els.compass;
    const w = c.width, h = c.height;
    const g = compassCtx;
    g.clearRect(0, 0, w, h);
    g.fillStyle = "rgba(10,14,18,0.55)";
    g.fillRect(0, 0, w, h);
    const deg = ((heading * 180 / Math.PI) % 360 + 360) % 360;
    const pxPerDeg = w / 120;
    g.font = "bold 13px 'Segoe UI', sans-serif";
    g.textAlign = "center";
    const labels = { 0: "N", 45: "NE", 90: "E", 135: "SE", 180: "S", 225: "SW", 270: "W", 315: "NW" };
    for (let d = -75; d <= 75; d += 5) {
      const world = ((Math.round((deg + d) / 5) * 5) % 360 + 360) % 360;
      const x = w / 2 + (world - deg > 180 ? world - deg - 360
        : world - deg < -180 ? world - deg + 360 : world - deg) * pxPerDeg;
      if (x < 0 || x > w) continue;
      if (labels[world]) {
        g.fillStyle = world === 0 ? "#ffb02e" : "#e8eef2";
        g.fillText(labels[world], x, 16);
      } else if (world % 15 === 0) {
        g.fillStyle = "rgba(232,238,242,0.6)";
        g.fillRect(x, 4, 1.5, 7);
      }
    }
    g.fillStyle = "#ffb02e";
    g.beginPath();
    g.moveTo(w / 2 - 5, h); g.lineTo(w / 2 + 5, h); g.lineTo(w / 2, h - 7);
    g.fill();
  }

  function drawMinimap(s) {
    const c = els.minimap;
    const g = minimapCtx;
    const S = c.width;
    const toMap = (v) => ((v + MAP_HALF) / (MAP_HALF * 2)) * S;
    g.clearRect(0, 0, S, S);
    if (minimapBase) g.drawImage(minimapBase, 0, 0, S, S);
    const scale = S / (MAP_HALF * 2);
    // next zone (white) and current zone (blue)
    if (s.zone.nextRadius != null && s.zone.nextRadius < s.zone.radius - 1) {
      g.strokeStyle = "rgba(255,255,255,0.95)";
      g.lineWidth = 1.6;
      g.beginPath();
      g.arc(toMap(s.zone.nextX), toMap(s.zone.nextZ), s.zone.nextRadius * scale, 0, Math.PI * 2);
      g.stroke();
    }
    if (s.zone.radius < 315) {
      g.strokeStyle = "rgba(42,127,255,0.95)";
      g.lineWidth = 2;
      g.beginPath();
      g.arc(toMap(s.zone.x), toMap(s.zone.z), s.zone.radius * scale, 0, Math.PI * 2);
      g.stroke();
      g.fillStyle = "rgba(42,127,255,0.10)";
      g.beginPath();
      g.rect(0, 0, S, S);
      g.arc(toMap(s.zone.x), toMap(s.zone.z), s.zone.radius * scale, 0, Math.PI * 2, true);
      g.fill();
    }
    if (s.airdrop) {
      g.fillStyle = "#e03a2a";
      g.strokeStyle = "#ffffff";
      g.lineWidth = 1.2;
      const ax = toMap(s.airdrop.x), ay = toMap(s.airdrop.z);
      g.beginPath(); g.arc(ax, ay, 5, 0, Math.PI * 2); g.fill(); g.stroke();
      g.fillStyle = "#ffffff";
      g.font = "bold 8px sans-serif";
      g.textAlign = "center";
      g.fillText("DROP", ax, ay - 8);
    }
    // player arrow
    const px = toMap(s.player.x), py = toMap(s.player.z);
    g.save();
    g.translate(px, py);
    g.rotate(s.player.heading);
    g.fillStyle = "#ffb02e";
    g.strokeStyle = "rgba(0,0,0,0.7)";
    g.lineWidth = 1;
    g.beginPath();
    g.moveTo(0, -8); g.lineTo(5.5, 6); g.lineTo(0, 3); g.lineTo(-5.5, 6);
    g.closePath(); g.fill(); g.stroke();
    g.restore();
  }

  const api = {
    setVisible(v) { els.root.hidden = !v; },
    setMinimapBase(canvas) { minimapBase = canvas; },
    setFallbackNote(text) {
      els.fallbackNote.hidden = !text;
      if (text) els.fallbackNote.textContent = text;
    },
    banner(text, ms = 3200) {
      els.banner.textContent = text;
      els.banner.classList.add("show");
      clearTimeout(bannerTimer);
      bannerTimer = setTimeout(() => els.banner.classList.remove("show"), ms);
    },
    killFeed(text, highlight = false) {
      const div = document.createElement("div");
      div.className = "feed-item" + (highlight ? " highlight" : "");
      div.textContent = text;
      els.killfeed.prepend(div);
      while (els.killfeed.children.length > 5) els.killfeed.lastChild.remove();
      setTimeout(() => { div.classList.add("fade"); }, 4200);
      setTimeout(() => { div.remove(); }, 5000);
    },
    clearFeed() { els.killfeed.innerHTML = ""; },
    hitmarker(kill = false) {
      els.hitmarker.className = "show" + (kill ? " kill" : "");
      clearTimeout(hitmarkerTimer);
      hitmarkerTimer = setTimeout(() => { els.hitmarker.className = ""; }, kill ? 420 : 160);
    },
    damageDirection(relativeAngle) {
      els.hitDir.style.transform = `translate(-50%, -50%) rotate(${relativeAngle}rad)`;
      els.hitDir.classList.remove("show");
      void els.hitDir.offsetWidth;
      els.hitDir.classList.add("show");
    },
    hurt(intensity = 0.55) {
      els.vignette.style.opacity = String(clamp(intensity, 0, 0.85));
    },
    prompt(text) {
      if (last.prompt !== text) {
        last.prompt = text;
        els.prompt.hidden = !text;
        if (text) els.prompt.textContent = text;
      }
    },
    update(s, dt) {
      setText("alive", els.alive, String(s.alive));
      setText("kills", els.kills, String(s.kills));
      setText("zone", els.zoneTimer, s.zoneText);
      els.zoneTimer.classList.toggle("danger", !!s.zoneDanger);
      const hpPct = clamp(s.health, 0, 100);
      els.healthFill.style.width = `${hpPct}%`;
      els.healthFill.className = hpPct <= 25 ? "low" : hpPct <= 55 ? "mid" : "";
      els.boostFill.style.width = `${clamp(s.boost, 0, 100)}%`;
      setText("hp", els.hpNum, String(Math.ceil(s.health)));
      const stamShow = s.stamina < 99;
      els.staminaWrap.hidden = !stamShow;
      if (stamShow) els.staminaFill.style.width = `${clamp(s.stamina, 0, 100)}%`;
      setText("med", els.medkits, `Medkit ×${s.medkits} (H)`);
      setText("gre", els.grenades, `Frag ×${s.grenades} (G)`);
      setText("weapon", els.weaponName, s.weaponName);
      setText("ammo", els.ammoBig, s.ammoText);
      const slotText = (slot) => slot.empty ? "— empty —" : `${slot.name}  ${slot.mag}/${slot.reserve}`;
      setText("slot1", els.slot1, `1  ${slotText(s.slots[0])}`);
      setText("slot2", els.slot2, `2  ${slotText(s.slots[1])}`);
      els.slot1.classList.toggle("active", s.activeSlot === 0);
      els.slot2.classList.toggle("active", s.activeSlot === 1);
      els.crosshair.hidden = !s.crosshair;
      if (s.crosshair) {
        els.crosshair.style.setProperty("--spread", `${s.spreadPx}px`);
      }
      els.scope.hidden = !s.scope;
      els.altitude.hidden = !s.altitude.show;
      if (s.altitude.show) {
        setText("alt", els.altNum, `${Math.max(0, Math.round(s.altitude.alt))} m`);
        setText("alts", els.altSpeed, `${Math.round(s.altitude.speed)} m/s${s.altitude.chute ? " · parachute open" : ""}`);
      }
      els.healWrap.hidden = !(s.healProgress > 0);
      if (s.healProgress > 0) els.healFill.style.width = `${s.healProgress * 100}%`;
      if (s.perfText) setText("perf", els.perf, s.perfText);
      drawCompass(s.heading);
      minimapTimer -= dt;
      if (minimapTimer <= 0) {
        minimapTimer = 0.12;
        drawMinimap(s);
      }
      // vignette decay handled by game via hurt() calls; fade here
      const current = parseFloat(els.vignette.style.opacity || "0");
      const base = s.health <= 30 && s.health > 0 ? 0.34 : 0;
      if (current > base) {
        els.vignette.style.opacity = String(Math.max(base, current - dt * 0.9));
      } else if (current < base) {
        els.vignette.style.opacity = String(base);
      }
    },
  };

  // ---------- mobile touch controls ----------
  const isTouch = window.matchMedia("(pointer: coarse)").matches || "ontouchstart" in window;
  input.isTouch = isTouch;
  if (isTouch) {
    document.body.classList.add("touch");
    const joy = $("joystick");
    const knob = $("joy-knob");
    let joyId = null;
    const joyCenter = () => {
      const r = joy.getBoundingClientRect();
      return { x: r.left + r.width / 2, y: r.top + r.height / 2, rad: r.width / 2 };
    };
    joy.addEventListener("pointerdown", (e) => {
      joyId = e.pointerId;
      joy.setPointerCapture(e.pointerId);
      e.preventDefault();
    });
    joy.addEventListener("pointermove", (e) => {
      if (e.pointerId !== joyId) return;
      const c = joyCenter();
      let dx = (e.clientX - c.x) / c.rad;
      let dy = (e.clientY - c.y) / c.rad;
      const len = Math.hypot(dx, dy);
      if (len > 1) { dx /= len; dy /= len; }
      input.joyX = dx;
      input.joyY = dy;
      knob.style.transform = `translate(${dx * 34}px, ${dy * 34}px)`;
    });
    const joyEnd = (e) => {
      if (e.pointerId !== joyId) return;
      joyId = null;
      input.joyX = 0; input.joyY = 0;
      knob.style.transform = "translate(0, 0)";
    };
    joy.addEventListener("pointerup", joyEnd);
    joy.addEventListener("pointercancel", joyEnd);

    const look = $("look-area");
    let lookId = null, lastX = 0, lastY = 0;
    look.addEventListener("pointerdown", (e) => {
      lookId = e.pointerId;
      lastX = e.clientX; lastY = e.clientY;
      look.setPointerCapture(e.pointerId);
    });
    look.addEventListener("pointermove", (e) => {
      if (e.pointerId !== lookId) return;
      input.lookDX += (e.clientX - lastX) * 2.4;
      input.lookDY += (e.clientY - lastY) * 2.4;
      lastX = e.clientX; lastY = e.clientY;
    });
    const lookEnd = (e) => { if (e.pointerId === lookId) lookId = null; };
    look.addEventListener("pointerup", lookEnd);
    look.addEventListener("pointercancel", lookEnd);

    document.querySelectorAll("[data-btn]").forEach((btn) => {
      const name = btn.dataset.btn;
      btn.addEventListener("pointerdown", (e) => {
        e.preventDefault();
        btn.classList.add("pressed");
        callbacks.onButton(name, true);
      });
      const up = (e) => {
        e.preventDefault();
        btn.classList.remove("pressed");
        callbacks.onButton(name, false);
      };
      btn.addEventListener("pointerup", up);
      btn.addEventListener("pointercancel", up);
      btn.addEventListener("contextmenu", (e) => e.preventDefault());
    });
    const pauseBtn = $("pause-btn");
    if (pauseBtn) pauseBtn.addEventListener("click", () => callbacks.onPause());
  }
  return api;
}
export { TOWNS };
