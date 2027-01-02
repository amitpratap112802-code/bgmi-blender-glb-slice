// 20 AI bots on the shared bot GLB skeleton. States: loot/wander, engage,
// flee-zone, heal, dead. Animation mixers and detail tiers are scheduled by
// distance so 20 skinned characters stay inside the frame budget.
import * as THREE from "three";
import { clamp, lerp, mulberry32, dist2d, headingOf, angleLerp, playAnim } from "./util.js";
import { cloneCharacter, makeWeapon } from "./assets.js?v=20270102c";
import { heightAt, TOWNS } from "./world.js?v=20270102c";

export const BOT_NAMES = [
  "ViperX", "ShadowFox", "RogueOne", "NightHawk", "BlazeOP", "GhostRider",
  "SniperWolf", "IronClad", "RapidFire", "SilentStorm", "DesertFox", "CobraKai",
  "ThunderBolt", "ZeroGravity", "PixelPirate", "TurboTiger", "EchoStrike",
  "FrostByte", "Maverick", "RavenClaw",
];
const OUTFIT_TINTS = [
  0xffffff, 0xd8c9a8, 0xa8c8d8, 0xc8d8a8, 0xd8a8a8, 0xb8a8d8,
  0xf0e0c0, 0x9ab8a0, 0xc0c8d0, 0xe0c8b0,
];
const BOT_WEAPONS = [
  ["ar", 0.42], ["smg", 0.3], ["shotgun", 0.18], ["sniper", 0.1],
];

export class BotManager {
  constructor(scene, world, hooks) {
    this.scene = scene;
    this.world = world;
    this.hooks = hooks; // onKill, onPlayerDamage, onShot, spawnTracer, onBotDeath
    this.bots = [];
    this.time = 0;
    this._lodTimer = 0;
  }
  get aliveCount() { return this.bots.filter((b) => b.alive).length; }

  clear() {
    for (const bot of this.bots) this.scene.remove(bot.char.root);
    this.bots = [];
  }

  spawn(seed, avoidPos) {
    this.clear();
    const rng = mulberry32(seed);
    const positions = [];
    for (let i = 0; i < 20; i++) {
      let x = 0, z = 0, ok = false, guard = 0;
      while (!ok && guard++ < 200) {
        if (rng.chance(0.72)) {
          const town = rng.pick(TOWNS);
          const ang = rng() * Math.PI * 2;
          const rad = rng.range(6, town.radius + 14);
          x = town.x + Math.cos(ang) * rad;
          z = town.z + Math.sin(ang) * rad;
        } else {
          const ang = rng() * Math.PI * 2;
          const rad = Math.sqrt(rng()) * 185;
          x = Math.cos(ang) * rad;
          z = Math.sin(ang) * rad;
        }
        ok = heightAt(x, z) > 0.3
          && positions.every((p) => dist2d(x, z, p.x, p.z) > 16)
          && (!avoidPos || dist2d(x, z, avoidPos.x, avoidPos.z) > 42);
      }
      positions.push({ x, z });
      const tint = OUTFIT_TINTS[i % OUTFIT_TINTS.length];
      const char = cloneCharacter("bot", tint);
      char.setDetail(false);
      const weaponRoll = rng();
      let acc = 0, weapon = "ar";
      for (const [w, p] of BOT_WEAPONS) { acc += p; if (weaponRoll < acc) { weapon = w; break; } }
      let gun = null;
      if (char.hand) {
        gun = makeWeapon(weapon, { simple: true });
        gun.rotation.set(Math.PI / 2, 0, 0);
        gun.position.set(0, 0.02, 0);
        char.hand.add(gun);
      }
      const bot = {
        id: i,
        name: BOT_NAMES[i],
        char,
        pos: new THREE.Vector3(x, heightAt(x, z), z),
        heading: rng() * Math.PI * 2,
        hp: 100,
        alive: true,
        weapon,
        gun,
        skill: rng.range(0.55, 1.05),
        speed: rng.range(3.7, 5.0),
        state: "loot",
        target: null, // {kind:'player'|'bot', ref, pos}
        moveTarget: new THREE.Vector3(x, 0, z),
        decisionTimer: rng.range(0, 0.3),
        perceptionTimer: rng.range(0, 0.25),
        fireTimer: rng.range(0.4, 1.2),
        burstLeft: 0,
        burstPause: 0,
        reaction: 0,
        strafeDir: rng.chance(0.5) ? 1 : -1,
        strafeTimer: rng.range(1, 3),
        medkits: rng.int(1, 2),
        healTimer: 0,
        zoneTick: 0,
        kills: 0,
        deathTimer: 0,
        animPhase: rng() * 10,
        moving: false,
        lastAttacker: null,
      };
      char.root.position.copy(bot.pos);
      char.root.rotation.y = -bot.heading;
      playAnim(char, "idle");
      if (char.mixer) char.mixer.update(rng.range(0, 1));
      this.scene.add(char.root);
      this.bots.push(bot);
    }
  }

  damageBot(bot, dmg, attackerName, weaponLabel, headshot = false, fromPlayer = false) {
    if (!bot.alive) return false;
    bot.hp -= dmg;
    bot.lastAttacker = attackerName;
    if (fromPlayer && bot.state !== "engage") {
      bot.state = "engage";
      bot.target = { kind: "player" };
      bot.reaction = Math.max(bot.reaction, 0.25);
    }
    if (bot.hp <= 0) {
      bot.hp = 0;
      bot.alive = false;
      bot.state = "dead";
      bot.deathTimer = 0;
      this.hooks.onKill(attackerName, bot.name, weaponLabel, fromPlayer, headshot);
      this.hooks.onBotDeath(bot);
      return true;
    }
    return false;
  }

  _perceive(bot, ctx) {
    const eye = new THREE.Vector3(bot.pos.x, bot.pos.y + 1.55, bot.pos.z);
    let best = null, bestDist = 98;
    const consider = (kind, ref, pos, alive) => {
      if (!alive) return;
      const d = dist2d(bot.pos.x, bot.pos.z, pos.x, pos.z);
      if (d > bestDist) return;
      const chest = new THREE.Vector3(pos.x, pos.y + 1.25, pos.z);
      if (!this.world.lineOfSight(eye, chest)) return;
      bestDist = d;
      best = { kind, ref, dist: d };
    };
    // do not engage the player while they are still parachuting in
    if (ctx.player.alive && (ctx.player.altitude ?? 0) < 28) {
      consider("player", null, ctx.player.pos, true);
    }
    for (const other of this.bots) {
      if (other === bot || !other.alive) continue;
      consider("bot", other, other.pos, true);
    }
    if (best) {
      const engageRange = bot.weapon === "sniper" ? 120 : bot.weapon === "shotgun" ? 34 : 82;
      if (best.dist < engageRange || bot.state === "engage") {
        if (!bot.target || bot.target.kind !== best.kind || bot.target.ref !== best.ref) {
          bot.reaction = Math.max(bot.reaction, 0.45 / bot.skill);
        }
        bot.target = best;
        if (bot.state !== "heal") bot.state = "engage";
        return;
      }
    }
    if (bot.state === "engage") {
      bot.state = "loot";
      bot.target = null;
    }
  }

  _decide(bot, ctx, rng) {
    const zoneDist = dist2d(bot.pos.x, bot.pos.z, ctx.zone.x, ctx.zone.z);
    const outside = zoneDist > ctx.zone.radius - 6;
    if (bot.hp < 38 && bot.medkits > 0 && bot.state !== "engage") {
      bot.state = "heal";
      bot.healTimer = 3.2;
      return;
    }
    if (outside && bot.state !== "engage") {
      bot.state = "flee";
      const ang = Math.atan2(bot.pos.x - ctx.zone.x, bot.pos.z - ctx.zone.z)
        + (rng() - 0.5) * 0.8;
      const r = Math.max(0, ctx.zone.radius * rng.range(0.35, 0.75));
      bot.moveTarget.set(ctx.zone.x + Math.sin(ang) * r, 0, ctx.zone.z + Math.cos(ang) * r);
      return;
    }
    if (bot.state === "flee" && !outside) bot.state = "loot";
    if (bot.state === "loot") {
      const d = dist2d(bot.pos.x, bot.pos.z, bot.moveTarget.x, bot.moveTarget.z);
      if (d < 4 || rng.chance(0.25)) {
        if (rng.chance(0.38)) {
          // enter-for-loot: pick an indoor spot in a random building
          // (any of the 44 enterable buildings) and route through its
          // door/stairs via world.routeBetween.
          const target = this.world.indoorTarget(rng);
          if (target) {
            bot.moveTarget.set(target.x, target.y, target.z);
            bot.route = null;
          }
        } else if (rng.chance(0.65)) {
          const town = rng.pick(TOWNS);
          bot.moveTarget.set(
            town.x + rng.range(-town.radius, town.radius) * 0.8, 0,
            town.z + rng.range(-town.radius, town.radius) * 0.8);
        } else {
          const ang = rng() * Math.PI * 2;
          const r = Math.sqrt(rng()) * Math.min(185, ctx.zone.radius + 30);
          bot.moveTarget.set(
            ctx.zone.x + Math.sin(ang) * r * 0.7, 0,
            ctx.zone.z + Math.cos(ang) * r * 0.7);
        }
      }
    }
  }

  _shoot(bot, ctx, dt) {
    bot.fireTimer -= dt;
    if (bot.reaction > 0) { bot.reaction -= dt; return; }
    const targetPos = bot.target.kind === "player" ? ctx.player.pos : bot.target.ref.pos;
    const dist = dist2d(bot.pos.x, bot.pos.z, targetPos.x, targetPos.z);
    const range = bot.weapon === "sniper" ? 160 : bot.weapon === "shotgun" ? 40 : 105;
    if (dist > range) return;
    if (bot.burstPause > 0) { bot.burstPause -= dt; return; }
    if (bot.fireTimer > 0) return;
    if (bot.burstLeft <= 0) {
      bot.burstLeft = bot.weapon === "sniper" ? 1 : bot.weapon === "shotgun" ? 2
        : Math.floor(3 + Math.random() * 4);
    }
    bot.burstLeft--;
    const interval = bot.weapon === "sniper" ? 1.7 : bot.weapon === "shotgun" ? 0.95
      : bot.weapon === "smg" ? 0.085 : 0.115;
    bot.fireTimer = interval;
    if (bot.burstLeft <= 0) bot.burstPause = 0.55 + Math.random() * 0.9;

    const muzzle = new THREE.Vector3(
      bot.pos.x + Math.sin(bot.heading) * 0.65,
      bot.pos.y + 1.42,
      bot.pos.z - Math.cos(bot.heading) * 0.65);
    // accuracy model
    let hitChance = 0.42 * bot.skill;
    hitChance *= clamp(1.15 - dist / 95, 0.12, 1);
    if (bot.target.kind === "player") {
      if (ctx.player.speed > 5.5) hitChance *= 0.55;
      else if (ctx.player.speed > 2.5) hitChance *= 0.78;
      if (ctx.player.crouch) hitChance *= 0.72;
      if (ctx.player.inVehicle) hitChance *= ctx.player.speed > 12 ? 0.35 : 0.7;
    } else if (bot.target.ref.moving) hitChance *= 0.8;
    if (bot.weapon === "sniper") hitChance *= 1.25;
    if (bot.weapon === "shotgun") hitChance *= dist < 14 ? 1.5 : 0.5;
    // combat occlusion: no firing through walls/floors even if the
    // target was perceived a tick ago; doorways/windows pass LOS.
    const chest = new THREE.Vector3(targetPos.x, targetPos.y + 1.2, targetPos.z);
    if (!this.world.lineOfSight(muzzle, chest)) return;
    const hit = Math.random() < hitChance;
    const aimPoint = new THREE.Vector3(targetPos.x, targetPos.y + 1.2, targetPos.z);
    if (!hit) {
      aimPoint.x += (Math.random() - 0.5) * (1.6 + dist * 0.03);
      aimPoint.y += (Math.random() - 0.5) * 1.5;
      aimPoint.z += (Math.random() - 0.5) * (1.6 + dist * 0.03);
    }
    this.hooks.spawnTracer(muzzle, aimPoint, 0xffc46b);
    const distToPlayer = dist2d(bot.pos.x, bot.pos.z, ctx.player.pos.x, ctx.player.pos.z);
    this.hooks.onShot(bot.weapon, distToPlayer, bot.pos);
    if (!hit) return;
    const baseDmg = bot.weapon === "sniper" ? 46 : bot.weapon === "shotgun" ? 17
      : bot.weapon === "smg" ? 7.5 : 9.5;
    const falloff = clamp(1 - Math.max(0, dist - 45) / 160, 0.45, 1);
    const dmg = baseDmg * falloff * (0.85 + Math.random() * 0.3);
    if (bot.target.kind === "player") {
      this.hooks.onPlayerDamage(dmg, bot.pos, bot.name, bot.weapon);
    } else {
      const killed = this.damageBot(bot.target.ref, dmg, bot.name,
        bot.weapon.toUpperCase());
      if (killed) { bot.kills++; bot.target = null; bot.state = "loot"; }
    }
  }

  update(dt, ctx) {
    this.time += dt;
    const rng = mulberry32((Math.floor(this.time * 997) ^ 0x9e3779b9) >>> 0);
    const playerPos = ctx.player.pos;
    // detail tiers: nearest 5 bots within 48 m get the full GLB
    this._lodTimer -= dt;
    if (this._lodTimer <= 0) {
      this._lodTimer = 0.5;
      const sorted = [...this.bots]
        .filter((b) => b.alive)
        .sort((a, b) => dist2d(a.pos.x, a.pos.z, playerPos.x, playerPos.z)
          - dist2d(b.pos.x, b.pos.z, playerPos.x, playerPos.z));
      sorted.forEach((bot, i) => {
        const d = dist2d(bot.pos.x, bot.pos.z, playerPos.x, playerPos.z);
        const high = this.world.quality === "HIGH";
        bot.char.setDetail(i < (high ? 2 : 1) && d < (high ? 38 : 30));
        bot.char.setVisible(d < (high ? 165 : 125));
        if (bot.gun) bot.gun.visible = d < (high ? 70 : 55); // far weapons
      });
      for (const bot of this.bots) {
        if (!bot.alive) bot.char.setVisible(
          dist2d(bot.pos.x, bot.pos.z, playerPos.x, playerPos.z) < 140);
      }
    }

    for (const bot of this.bots) {
      const distPlayer = dist2d(bot.pos.x, bot.pos.z, playerPos.x, playerPos.z);
      if (!bot.alive) {
        if (bot.deathTimer < 0.6) {
          bot.deathTimer += dt;
          const t = clamp(bot.deathTimer / 0.6, 0, 1);
          bot.char.root.rotation.x = -Math.PI / 2 * t * 0.94;
          bot.char.root.position.y = bot.pos.y + 0.12 * t;
        }
        continue;
      }
      // zone damage
      const zoneDist = dist2d(bot.pos.x, bot.pos.z, ctx.zone.x, ctx.zone.z);
      if (zoneDist > ctx.zone.radius && ctx.zone.dps > 0) {
        bot.zoneTick += dt;
        if (bot.zoneTick >= 1) {
          bot.zoneTick = 0;
          this.damageBot(bot, ctx.zone.dps, "Blue Zone", "ZONE");
          if (!bot.alive) continue;
        }
      }
      bot.perceptionTimer -= dt;
      if (bot.perceptionTimer <= 0) {
        bot.perceptionTimer = 0.22 + (bot.id % 5) * 0.03;
        this._perceive(bot, ctx);
      }
      bot.decisionTimer -= dt;
      if (bot.decisionTimer <= 0) {
        bot.decisionTimer = 0.45;
        this._decide(bot, ctx, rng);
      }

      let moveX = 0, moveZ = 0, moveSpeed = 0;
      let faceHeading = bot.heading;
      // Indoor routing: whenever the bot and its destination are in
      // different buildings/zones/floors (loot, pursue, retreat, zone
      // flee), follow the authored door/stair waypoint route instead
      // of pushing through walls. Zone flee targets are outdoors, so
      // the route exits the building first — zone stays authoritative.
      const destPos = bot.state === "engage" && bot.target
        ? (bot.target.kind === "player" ? playerPos : bot.target.ref.pos)
        : bot.moveTarget;
      const destY = destPos.y !== undefined && destPos.y > 0.5 ? destPos.y : bot.pos.y;
      if (bot.state !== "heal" && (!bot.route || !bot.route.length)) {
        const route = this.world.routeBetween(bot.pos,
          { x: destPos.x, y: destY, z: destPos.z });
        if (route.length) bot.route = route;
      }
      // blocked recovery: routed but not progressing -> drop the
      // waypoint, then the whole route (recomputed next tick)
      bot._stuckTimer = (bot._stuckTimer || 0) + dt;
      if (bot._stuckTimer > 1.2) {
        const moved = bot._lastPos
          ? Math.hypot(bot.pos.x - bot._lastPos.x, bot.pos.z - bot._lastPos.z) : 9;
        if (bot.route && bot.route.length && moved < 0.25 && bot.state !== "heal") {
          bot.route.shift();
          if (!bot.route.length) bot.route = null;
          bot.strafeDir *= -1;
        }
        bot._lastPos = { x: bot.pos.x, z: bot.pos.z };
        bot._stuckTimer = 0;
      }
      let routed = false;
      if (bot.route && bot.route.length && bot.state !== "heal") {
        const wp = bot.route[0];
        const dx = wp.x - bot.pos.x, dz = wp.z - bot.pos.z;
        const dist = Math.hypot(dx, dz);
        if (dist < 0.7 && Math.abs((wp.y ?? bot.pos.y) - bot.pos.y) < 1.0) {
          bot.route.shift();
        } else {
          moveX = dx / (dist || 1); moveZ = dz / (dist || 1);
          moveSpeed = bot.speed * 0.95;
          faceHeading = headingOf(dx, dz);
          routed = true;
        }
        if (bot.state === "engage" && bot.target) this._shoot(bot, ctx, dt);
      }
      if (routed) {
        // waypoint movement above already set moveX/moveZ/moveSpeed
      } else if (bot.state === "heal") {
        bot.healTimer -= dt;
        if (bot.healTimer <= 0) {
          bot.medkits--;
          bot.hp = Math.min(100, bot.hp + 45);
          bot.state = "loot";
        }
      } else if (bot.state === "engage" && bot.target) {
        const targetPos = bot.target.kind === "player" ? playerPos : bot.target.ref.pos;
        const targetAlive = bot.target.kind === "player" ? ctx.player.alive : bot.target.ref.alive;
        if (!targetAlive) { bot.state = "loot"; bot.target = null; }
        else {
          const dx = targetPos.x - bot.pos.x, dz = targetPos.z - bot.pos.z;
          const dist = Math.hypot(dx, dz) || 1;
          faceHeading = headingOf(dx, dz);
          const preferred = bot.weapon === "shotgun" ? 11 : bot.weapon === "sniper" ? 55 : 26;
          bot.strafeTimer -= dt;
          if (bot.strafeTimer <= 0) {
            bot.strafeTimer = 1.2 + rng() * 2.2;
            if (rng() < 0.55) bot.strafeDir *= -1;
          }
          let radial = 0;
          if (dist > preferred + 7) radial = 1;
          else if (dist < preferred - 7) radial = -0.7;
          const strafe = dist < 60 ? 0.55 * bot.strafeDir : 0;
          moveX = (dx / dist) * radial + (-dz / dist) * strafe;
          moveZ = (dz / dist) * radial + (dx / dist) * strafe;
          const m = Math.hypot(moveX, moveZ);
          if (m > 0.05) { moveX /= m; moveZ /= m; moveSpeed = bot.speed * 0.82; }
          this._shoot(bot, ctx, dt);
        }
      } else {
        const dx = bot.moveTarget.x - bot.pos.x;
        const dz = bot.moveTarget.z - bot.pos.z;
        const dist = Math.hypot(dx, dz);
        if (dist > 2.5) {
          moveX = dx / dist; moveZ = dz / dist;
          moveSpeed = bot.state === "flee" ? bot.speed * 1.18 : bot.speed;
          faceHeading = headingOf(dx, dz);
        }
      }
      // separation
      for (const other of this.bots) {
        if (other === bot || !other.alive) continue;
        const dx = bot.pos.x - other.pos.x, dz = bot.pos.z - other.pos.z;
        const d2 = dx * dx + dz * dz;
        if (d2 < 2.6 && d2 > 0.001) {
          const d = Math.sqrt(d2);
          moveX += (dx / d) * 0.6;
          moveZ += (dz / d) * 0.6;
          if (moveSpeed === 0) moveSpeed = bot.speed * 0.5;
        }
      }
      const mLen = Math.hypot(moveX, moveZ);
      bot.moving = moveSpeed > 0 && mLen > 0.05;
      if (bot.moving) {
        bot.pos.x += (moveX / mLen) * moveSpeed * dt;
        bot.pos.z += (moveZ / mLen) * moveSpeed * dt;
        this.world.resolveCollision(bot.pos, 0.42);
      }
      bot.pos.y = this.world.groundHeightAt(bot.pos.x, bot.pos.z, bot.pos.y);
      bot.heading = angleLerp(bot.heading, faceHeading, clamp(dt * 7, 0, 1));
      bot.char.root.position.copy(bot.pos);
      bot.char.root.rotation.y = -bot.heading;
      // animation state
      const wantAnim = bot.state === "heal" ? "idle"
        : bot.state === "engage" ? (bot.moving ? "walk" : "aim")
        : bot.moving ? "walk" : "idle";
      if (bot.char.currentName !== wantAnim) playAnim(bot.char, wantAnim);
      else if (wantAnim === "walk" && bot.char.current) {
        bot.char.current.timeScale = clamp(moveSpeed / 4.2, 0.7, 1.5);
      }
      // mixer scheduling by distance
      if (bot.char.mixer) {
        if (distPlayer < 70) bot.char.mixer.update(dt);
        else if (distPlayer < 140) {
          bot._animAcc = (bot._animAcc || 0) + dt;
          if ((bot.id + Math.floor(this.time * 60)) % 3 === 0) {
            bot.char.mixer.update(bot._animAcc);
            bot._animAcc = 0;
          }
        } else {
          bot._animAcc = (bot._animAcc || 0) + dt;
          if ((bot.id + Math.floor(this.time * 60)) % 10 === 0) {
            bot.char.mixer.update(bot._animAcc);
            bot._animAcc = 0;
          }
        }
      } else if (bot.char.limbs) {
        const t = this.time * (bot.moving ? 7.5 : 1.6) + bot.animPhase;
        const swing = bot.moving ? Math.sin(t) * 0.55 : Math.sin(t) * 0.05;
        bot.char.limbs.armL.rotation.x = swing;
        bot.char.limbs.armR.rotation.x = bot.state === "engage" ? -1.35 : -swing;
        bot.char.limbs.legL.rotation.x = -swing;
        bot.char.limbs.legR.rotation.x = swing;
      }
    }
  }
}
