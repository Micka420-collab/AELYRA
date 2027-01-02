// Troupeaux, monstres et bêtes d'ambiance : des mannequins à la bonne taille, avec un comportement simple.
import * as THREE from "three";
import { builtMaterial, geometryOf } from "./look.js";
import { eyesOf } from "./watch.js";

const HOVER = { bird: 11, ray: 4.5, moth: 1.7, wisp: 1.3, veil: 2.2, mask: 1.7, fish: 0 };
const hex = h => [1, 3, 5].map(i => Math.pow(parseInt(h.slice(i, i + 2), 16) / 255, 2.2));

export class Life {
  constructor(scene, link, world, table, ground, tide) {
    this.scene = scene; this.link = link; this.ground = ground; this.tide = tide;
    this.group = new THREE.Group(); scene.add(this.group);
    this.species = world.species; this.kinds = new Map();
    const plan = new Map(table.species.map(s => [s.id, s.plan]));
    this.hover = world.species.map(s => HOVER[plan.get(s.id)] ?? null);
    let seed = 5;
    this.rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
    this.packs = [];
    const beast = (b, pack) => ({ s: b[0], x: b[1], y: b[2], hx: b[1], hy: b[2], yaw: b[4], variant: b[5], strain: b[6], pack, tx: b[1], ty: b[2], wait: this.rnd() * 6, pace: 0, phase: this.rnd() * 9, fly: this.hover[b[0]], z: b[3] });
    for (const h of world.herds) { const p = { kind: "herd", x: h.graze[0], y: h.graze[1], r: h.r, h, level: 0, zone: h.zone }; p.beasts = h.beasts.map(b => beast(b, p)); this.packs.push(p); }
    for (const c of world.camps) { const p = { kind: "camp", x: c.p[0], y: c.p[1], r: c.r, level: c.level, zone: c.zone, loop: c.loop, at: 0 }; p.beasts = c.beasts.map(b => beast(b, p)); this.packs.push(p); }
    this.material = builtMaterial();
    const inner = this.material.onBeforeCompile;
    this.material.onBeforeCompile = s => {
      inner(s);
      s.vertexShader = s.vertexShader.replace("attribute vec4 ink;", "attribute vec4 ink, robe; attribute vec3 gait;")
        .replace("vInk = ink;", `vInk = ink; if (mat > 6.5 && mat < 7.5) vInk.rgb = mix(ink.rgb, pow(robe.rgb, vec3(1.0 / 2.2)) * (0.55 + 0.75 * dot(ink.rgb, vec3(0.33))), robe.a);
          float swing = sin(6.2831853 * (time * gait.y + gait.x + uv.x)), rise = cos(6.2831853 * (time * gait.y + gait.x + uv.x));
          if (uv.y > 0.0) { transformed.x += uv.y * swing * gait.z; transformed.y += max(0.0, rise) * uv.y * 0.55 * gait.z; }
          if (uv.y < 0.0) transformed.y += -uv.y * swing * 0.9;
          if (uv.y == 0.0) transformed.y += 0.012 * sin(time * 1.7 + gait.x * 9.0);`);
    };
    this.material.customProgramCacheKey = () => "beast";
  }
  kind(i) {
    let k = this.kinds.get(i);
    if (k) return k.mesh ? k : null;
    k = { mesh: null, n: 0 }; this.kinds.set(i, k);
    const s = this.species[i];
    this.link.ask("beast", { id: s.id, length: s.length_m, detail: 0 }).then(m => {
      if (this.dead || !m.count) return;
      k.eyes = eyesOf(m, s.length_m);
      const g = geometryOf(m), cap = 160;
      g.setAttribute("robe", new THREE.InstancedBufferAttribute(new Float32Array(cap * 4), 4).setUsage(THREE.DynamicDrawUsage));
      g.setAttribute("gait", new THREE.InstancedBufferAttribute(new Float32Array(cap * 3), 3).setUsage(THREE.DynamicDrawUsage));
      k.mesh = new THREE.InstancedMesh(g, this.material, cap); k.cap = cap;
      k.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage); k.mesh.frustumCulled = false; k.mesh.castShadow = true; k.mesh.count = 0;
      k.robes = s.strains.map(q => hex(q[1]));
      this.group.add(k.mesh);
    });
    return null;
  }
  // Où va le troupeau à cette heure : il boit matin et soir, dort la nuit, broute le reste du temps.
  haunt(p, hour) {
    const h = p.h, d = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t], ramp = (a, b) => Math.min(1, Math.max(0, (hour - a) / (b - a)));
    if (hour < 5.5) return h.rest;
    if (hour < 6.5) return d(h.rest, h.drink, ramp(5.5, 6.5));
    if (hour < 8) return h.drink;
    if (hour < 9) return d(h.drink, h.graze, ramp(8, 9));
    if (hour < 17) return h.graze;
    if (hour < 18) return d(h.graze, h.drink, ramp(17, 18));
    if (hour < 19.5) return h.drink;
    if (hour < 20.5) return d(h.drink, h.rest, ramp(19.5, 20.5));
    return h.rest;
  }
  // Un pas vers son but, en tournant : ni falaise, ni eau profonde. Rend l'allure qu'elle a pu tenir.
  walk(b, pace, dt) {
    const dx = b.tx - b.x, dy = b.ty - b.y, l = Math.hypot(dx, dy);
    if (pace > 0 && l > 0.1) {
      const want = Math.atan2(dy, dx); let turn = want - b.yaw; turn = Math.atan2(Math.sin(turn), Math.cos(turn)); b.yaw += Math.max(-3.2 * dt, Math.min(3.2 * dt, turn));
      const step = Math.min(l, pace * dt * Math.max(0.15, Math.cos(turn)));
      const nx = b.x + Math.cos(b.yaw) * step, ny = b.y + Math.sin(b.yaw) * step, h0 = this.ground(b.x, b.y), h1 = this.ground(nx, ny);
      if (b.fly !== null || (h1 > this.tide.value - 0.7 && Math.abs(h1 - h0) < step * 1.6 + 0.05)) { b.x = nx; b.y = ny; } else { b.tx = b.x; b.ty = b.y; b.wait = 1; }
    } else pace = 0;
    b.pace += (pace - b.pace) * Math.min(1, dt * 5);
    return pace;
  }
  // Pose son mannequin sur la pente, avec sa robe et son allure. `rise` : de 0, encore sous terre, à 1. `more` : ce que l'étiquette dira d'elle.
  draw(b, s, near, more, rise = 1) {
    const k = this.kind(b.s), size = s.length_m;
    if (!k || k.n >= k.cap) return false;
    let z = this.ground(b.x, b.y), tilt = 0;
    if (b.fly !== null) z = Math.max(z, this.tide.value) + b.fly + Math.sin(this.now * 0.7 + b.phase) * 0.35 * Math.min(3, b.fly);
    else { const e = Math.max(0.3, size * 0.35); tilt = Math.atan2(this.ground(b.x + Math.cos(b.yaw) * e, b.y + Math.sin(b.yaw) * e) - this.ground(b.x - Math.cos(b.yaw) * e, b.y - Math.sin(b.yaw) * e), 2 * e); }
    z -= (1 - rise) * size * 0.55; b.z = z; b.tilt = tilt;
    const i = k.n++, a = k.mesh.instanceMatrix.array, o = i * 16, c = Math.cos(b.yaw) * rise, q = Math.sin(b.yaw) * rise, ct = Math.cos(tilt), st = Math.sin(tilt);
    a[o] = c * ct; a[o + 1] = st * rise; a[o + 2] = q * ct; a[o + 3] = 0; a[o + 4] = -c * st; a[o + 5] = ct * rise; a[o + 6] = -q * st; a[o + 7] = 0; a[o + 8] = -q; a[o + 9] = 0; a[o + 10] = c; a[o + 11] = 0; a[o + 12] = b.x; a[o + 13] = z; a[o + 14] = b.y; a[o + 15] = 1;
    const robe = k.mesh.geometry.attributes.robe.array, gait = k.mesh.geometry.attributes.gait.array, coat = k.robes[b.strain];
    robe[i * 4] = coat ? coat[0] : 1; robe[i * 4 + 1] = coat ? coat[1] : 1; robe[i * 4 + 2] = coat ? coat[2] : 1; robe[i * 4 + 3] = coat ? 0.85 : 0;
    gait[i * 3] = b.phase; gait[i * 3 + 1] = b.fly !== null ? 1.6 / Math.sqrt(size) : (0.5 + b.pace * 0.55) / Math.sqrt(size); gait[i * 3 + 2] = b.fly !== null ? 1 : Math.min(1, b.pace * 0.6);
    // Une bête de nuit se nomme de plus loin : c'est à cette distance qu'on décide de l'éviter.
    if (near < Math.min(this.closest?.near ?? 99, more.moons ? 46 : 19)) this.closest = { b, s, near, top: z + size * 0.9 + 0.5, ...more };
    return true;
  }
  update(dt, hour, who, flying, reach) {
    for (const k of this.kinds.values()) k.n = 0;
    this.closest = null;
    const jump = Math.abs(hour - (this.hour ?? -9)) > 0.3;
    this.hour = hour;
    for (const p of this.packs) {
      let cx = p.x, cy = p.y;
      if (p.kind === "herd") [cx, cy] = this.haunt(p, hour);
      const away = Math.hypot(cx - who.x, cy - who.z);
      if (away > reach + 60) { p.asleep = true; continue; }
      const wake = p.asleep || jump; p.asleep = false;
      for (const b of p.beasts) {
        const s = this.species[b.s], foe = s.disposition === "hostile";
        const ox = b.hx - p.x, oy = b.hy - p.y;
        if (wake) { b.x = cx + ox; b.y = cy + oy; b.tx = b.x; b.ty = b.y; b.wait = this.rnd() * 5; }
        const px = who.x - b.x, py = who.z - b.y, near = Math.hypot(px, py), size = s.length_m;
        let pace = s.speed * 0.32, chase = false;
        if (foe && !flying && p.kind === "camp" && near < 13 + size && Math.hypot(b.x - b.hx, b.y - b.hy) < 34) { chase = true; pace = s.speed * 1.0; if (near > 1.6 + size * 0.6) { b.tx = who.x; b.ty = who.z; } else { b.tx = b.x; b.ty = b.y; b.yaw = Math.atan2(py, px); } b.wait = 0; }
        else if (!foe && !flying && near < 5 + size && s.speed > 0) { const k = 11 / (near + 0.01); b.tx = b.x - px * k; b.ty = b.y - py * k; b.wait = 0; pace = s.speed * 0.95; }
        else if (b.wait > 0) { b.wait -= dt; pace = 0; }
        else if (Math.hypot(b.tx - b.x, b.ty - b.y) < 0.6) {
          const a = this.rnd() * 6.283, r = Math.sqrt(this.rnd()) * Math.min(p.r, 16) * (p.kind === "camp" ? 0.6 : 1), ax = p.kind === "camp" ? b.hx : cx, ay = p.kind === "camp" ? b.hy : cy;
          b.tx = ax + Math.cos(a) * r; b.ty = ay + Math.sin(a) * r; b.wait = b.fly ? 0 : 1.5 + this.rnd() * 7; pace = 0;
          if (s.speed <= 0) { b.tx = b.x; b.ty = b.y; b.wait = 99; }
        }
        this.walk(b, pace, dt);
        // La nuit durcit aussi les bêtes hostiles des camps : mêmes lunes, mêmes yeux.
        const moons = foe && p.kind === "camp" ? this.night?.moonsOf(p.zone) || 0 : 0;
        if (near <= reach && this.draw(b, s, near, { level: p.level || s.level, foe, chase, moons }) && moons) this.night.look(b, s, moons, near);
      }
    }
    this.night?.update(dt, who, flying, reach);
    for (const k of this.kinds.values()) if (k.mesh) { k.mesh.count = k.n; k.mesh.visible = k.n > 0; if (k.n) { k.mesh.instanceMatrix.needsUpdate = true; k.mesh.geometry.attributes.robe.needsUpdate = true; k.mesh.geometry.attributes.gait.needsUpdate = true; } }
  }
  dispose() { this.dead = true; this.scene.remove(this.group); this.group.traverse(o => o.geometry?.dispose()); this.material.dispose(); }
}
