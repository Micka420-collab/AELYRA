// Les meutes de nuit. Le moteur dit qui marche, où, et sous combien de lunes ; la page les fait sortir de terre, suivre leur chemin,
// flairer le visiteur, s'appeler, l'entourer, puis renoncer. Elles ne frappent pas : le combat est l'affaire du serveur.
import * as THREE from "three";
import { shared } from "./look.js";
import { DAY, HOUR, MOON, lookout, pursue, sight, stamp, territory, tonight, walking } from "./watch.js";

const REST = { tied: false, lost: 0, quit: false }, TINT = MOON.map(h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255));
const FAR = 340, clamp = v => Math.min(1, Math.max(0, v)), ease = v => { const t = clamp(v); return t * t * (3 - 2 * t); };

// Toutes les lueurs d'un coup : un point par œil, dessiné devant la bête, et qui ne descend jamais sous trois pixels.
class Eyes {
  constructor(scene, cap = 1600) {
    const g = new THREE.BufferGeometry(), line = (name, n) => { const a = new THREE.BufferAttribute(new Float32Array(cap * n), n).setUsage(THREE.DynamicDrawUsage); g.setAttribute(name, a); return a; };
    this.cap = cap; this.n = 0; this.at = line("position", 3); this.hue = line("hue", 3); this.gleam = line("gleam", 2);
    const tall = { value: 800 }, size = new THREE.Vector2();
    this.points = new THREE.Points(g, new THREE.ShaderMaterial({
      uniforms: { tall }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false, toneMapped: false,
      vertexShader: `attribute vec3 hue; attribute vec2 gleam; uniform float tall; varying vec3 vHue; varying float vGleam;
        void main() {
          vec4 at = viewMatrix * vec4(position, 1.0); float d = max(0.3, length(at.xyz)), px = gleam.x * tall / d;
          at.xyz *= 1.0 - min(0.5, gleam.x * 0.8 / d);  // un peu devant, sinon le crâne les cacherait
          gl_Position = projectionMatrix * at; gl_PointSize = clamp(px, tall * 0.0042, tall * 0.11);
          vHue = hue; vGleam = gleam.y * exp(-d * 0.0032);
        }`,
      fragmentShader: `varying vec3 vHue; varying float vGleam;
        void main() {
          float r = length(gl_PointCoord - 0.5) * 2.0; if (r > 1.0) discard;
          float core = smoothstep(0.30, 0.08, r), halo = (1.0 - r) * (1.0 - r);
          gl_FragColor = vec4(mix(vHue, vec3(1.0, 0.97, 0.88), core * 0.35) * (core + halo * 0.8) * vGleam, 1.0);
        }`,
    }));
    this.points.frustumCulled = false; this.points.renderOrder = 6;
    this.points.onBeforeRender = (renderer, _, camera) => { tall.value = renderer.getDrawingBufferSize(size).y * camera.projectionMatrix.elements[5] / 2; };
    scene.add(this.points);
  }
  add(x, y, z, tint, size, force) {
    if (this.n >= this.cap) return;
    const i = this.n++; this.at.setXYZ(i, x, y, z); this.hue.setXYZ(i, tint[0], tint[1], tint[2]); this.gleam.setXY(i, size, force);
  }
  flush() { this.points.visible = this.n > 0; this.points.geometry.setDrawRange(0, this.n); for (const a of [this.at, this.hue, this.gleam]) { a.clearUpdateRanges(); a.addUpdateRange(0, this.n * a.itemSize); a.needsUpdate = true; } }
  dispose() { this.points.removeFromParent(); this.points.geometry.dispose(); this.points.material.dispose(); }
}

export class Night {
  // `refuge(x, y)` : vrai là où aucune meute ne poursuit personne.
  constructor(scene, link, world, law, bodies, life, refuge) {
    this.link = link; this.law = law; this.life = life; this.refuge = refuge; this.zones = world.zones; this.eyes = new Eyes(scene);
    this.index = new Map(world.zones.map((z, i) => [z.id, i]));
    const kinds = new Map(world.species.map((s, i) => [s.id, i])), body = new Map(bodies.map(b => [b.id, b])), row = new Map(law.zones.map(z => [z.zone_id, z.pack]));
    this.packs = world.night.packs.map((p, i) => ({ ...p, i, z: this.index.get(p.zone), kinds: row.get(p.zone).map(id => kinds.get(id)), bodies: row.get(p.zone).map(id => body.get(id)), beasts: [], bearing: 0, lost: 0 }));
    for (const p of this.packs) p.land = territory(p.bodies, law.pack.leash_keep_m);
    this.watch = -1; this.moons = new Int8Array(world.zones.length); this.moods = new Int8Array(world.zones.length).fill(-1); this.held = 0; this.due = 0; this.ms = -1; this.hunters = 0; this.cried = null; this.eye = new THREE.Vector3();
  }
  moonsOf(zone) { return this.moons[this.index.get(zone)] || 0; }
  moodOf(zone) { return this.law.moods[this.moods[this.index.get(zone)]] || null; }
  // Le plus dur de la nuit en cours ou de la prochaine, dans une zone.
  worst(zone) { return Math.max(0, ...(this.moodOf(zone)?.levels || [])); }

  // Appelée avant tout dessin : l'heure avance, et deux fois par seconde la page redemande au moteur qui est dehors.
  clock(dt, night, hour, flow, eye) {
    const sky = stamp(night, hour); this.eyes.n = 0; this.eye.copy(eye); this.now = this.life.now;
    this.held = flow || sky !== this.sky ? 0 : this.held + dt * 1000; this.sky = sky;
    const ms = Math.round(walking(sky, this.held, this.law.watches)), gone = ms - this.ms;
    if (this.ms < 0 || gone < 0 || gone > 4000) this.jumped = true;
    this.ms = ms; this.due -= dt;
    if (tonight(ms) !== this.tonight) { const n = this.tonight = tonight(ms); this.ahead(n, 1).then(r => { if (n === this.tonight) this.moods = r; }); }
    if (!this.asking && (this.jumped || this.due <= 0)) {
      const jumped = this.jumped; this.jumped = false; this.asking = true; this.due = 0.5;
      this.link.ask("night", { ms, zones: this.zones.length }).then(r => { this.asking = false; if (!this.dead) this.read(r, ms, jumped); });
    }
  }
  // L'humeur de chaque zone pour `count` nuits de suite, une ligne par nuit.
  ahead(night, count) { return this.link.ask("moods", { ms: stamp(night, 22), day: DAY, zones: this.zones.length, count }).then(r => r.moods); }
  read({ n, beasts, watch, moons }, at, jumped) {
    this.watch = watch; this.moons = moons;
    for (const p of this.packs) for (const b of p.beasts) if (b) b.out = false;
    for (let i = 0; i < n; i++) {
      const [pack, den, level, x, y, dx, dy] = beasts.subarray(i * 7, i * 7 + 7), p = this.packs[pack];
      const b = p.beasts[den] ||= { s: p.kinds[den], body: p.bodies[den], den, x, y, tx: x, ty: y, yaw: Math.atan2(dy, dx), strain: -1, wait: 0, pace: 0, phase: (pack * 3.7 + den * 1.9) % 9, fly: this.life.hover[p.kinds[den]], z: 0, flare: 0, rise: -0.15 * den, up: false };
      if (jumped) Object.assign(b, { rise: -0.15 * den, up: false, hunt: false, back: false, call: 0, yaw: Math.atan2(dy, dx) });
      Object.assign(b, { out: true, sx: x, sy: y, dx, dy, at, moons: level, scent: sight(p.bodies[den], this.law.levels[level - 1].senses, this.law.pack.leash_keep_m) });
    }
    if (jumped) for (const p of this.packs) p.beasts = p.beasts.map(b => b?.out ? b : undefined);
  }
  // La première qui sent quelqu'un crie ; celles qui l'entendent arrivent un instant plus tard, jamais ensemble.
  cry(p, b, who) {
    b.hunt = true; b.flare = 1; p.bearing = Math.atan2(b.y - who.z, b.x - who.x); this.cried = { name: this.life.species[b.s].name, at: this.now };
    for (const o of p.beasts) if (o && o !== b && !o.hunt && !o.back && Math.hypot(o.x - b.x, o.y - b.y) < this.law.pack.call_m) o.call = this.law.pack.call_s;
  }
  update(dt, who, flying, reach) {
    const law = this.law.pack, prey = !flying && !this.refuge(who.x, who.z); this.hunters = 0;
    for (const p of this.packs) {
      const lead = p.beasts.find(Boolean); if (!lead) continue;
      const awake = Math.hypot(lead.sx - who.x, lead.sy - who.z) < Math.max(reach, FAR) + 60, chase = p.beasts.filter(b => b?.hunt); this.hunters += chase.length;
      if (chase.length) p.bearing += dt * 0.16;
      const place = b => { const age = Math.max(0, (this.ms - b.at) / 1000) * law.pace_mps; return [b.sx + b.dx * age, b.sy + b.dy * age]; };
      const { tied, lost, quit } = chase.length ? pursue(p.beasts.filter(Boolean).map(place), prey ? who : null, p.land, p.lost, dt, law.call_s) : REST;
      p.lost = lost;
      for (const b of p.beasts) {
        if (!b) continue;
        const s = this.life.species[b.s], [px, py] = place(b);
        // Loin des yeux : rien à jouer, elle est à sa place.
        if (!awake) { Object.assign(b, { x: px, y: py, yaw: Math.atan2(b.dy, b.dx), hunt: false, back: false, call: 0, up: true, rise: 1 }); if (!b.out) p.beasts[b.den] = undefined; continue; }
        // Aucune ne sort de terre près de quelqu'un.
        if (!b.up) { b.x = px; b.y = py; b.yaw = Math.atan2(b.dy, b.dx); if (!b.out) { p.beasts[b.den] = undefined; continue; } if (!flying && Math.hypot(px - who.x, py - who.z) < law.shy_m) continue; b.up = true; b.rise = Math.min(b.rise, 0); }
        const leaving = (!b.out && !b.hunt) || b.sink;
        b.rise = leaving ? b.rise - dt / 2.4 : Math.min(1, b.rise + dt / 1.7);
        if (b.rise <= 0 && leaving) { if (b.out) Object.assign(b, { up: false, sink: false, back: false, rise: 0 }); else p.beasts[b.den] = undefined; continue; }
        const near = Math.hypot(who.x - b.x, who.z - b.y);
        if (b.hunt && quit) Object.assign(b, { hunt: false, back: true, slow: 0 });
        else if (b.call > 0 && !b.hunt) { b.call -= dt; if (b.call <= 0 && tied) b.hunt = true; }
        else if (!b.hunt && !b.back && b.out && b.rise >= 1 && prey && near < b.scent) this.cry(p, b, who);
        b.flare = Math.max(0, b.flare - dt * 0.8);
        if (b.hunt) this.stalk(p, b, s, chase, who, dt);
        else if (b.back) {
          const was = Math.hypot(px - b.x, py - b.y); b.tx = px; b.ty = py; this.life.walk(b, b.body.speed_mps, dt);
          if (was < 1) b.back = false; else if ((b.slow = Math.hypot(px - b.x, py - b.y) > was - 0.5 * dt ? b.slow + dt : 0) > 2.5) b.sink = true;  // un mur entre elle et sa place : elle s'y rend par-dessous
        } else {
          const k = 1 - Math.exp(-dt * 6), turn = Math.atan2(b.dy, b.dx) - b.yaw;
          b.x += (px - b.x) * k; b.y += (py - b.y) * k; b.yaw += Math.atan2(Math.sin(turn), Math.cos(turn)) * (1 - Math.exp(-dt * 4)); b.pace += (law.pace_mps - b.pace) * Math.min(1, dt * 5);
        }
        const rise = ease(b.rise); if (rise <= 0) continue;
        if (near > reach || !this.life.draw(b, s, near, { level: p.level, foe: true, chase: b.hunt, moons: b.moons }, rise)) { b.z = this.life.ground(b.x, b.y) + (b.fly || 0); b.tilt = 0; }
        this.look(b, s, b.moons, near, rise);
      }
    }
    this.eyes.flush();
  }
  // Autour du visiteur, chacune a sa place dans un arc. De temps en temps l'une d'elles feint un bond : ses yeux s'allument d'abord, toujours.
  stalk(p, b, s, chase, who, dt) {
    const m = chase.length, k = chase.indexOf(b), ring = 1.9 + s.length_m * 0.75;
    b.feint = (b.feint ?? 2 + (b.den * 1.7) % 3) - dt;
    if (b.feint <= 0) b.feint = (2.6 + (b.den * 2.3 + this.now) % 3) * this.law.levels[b.moons - 1].pause;
    if (b.feint < 0.95) b.flare = Math.max(b.flare, 0.9 * (1 - b.feint / 0.95));
    const a = p.bearing + (k - (m - 1) / 2) * Math.min(5.4 / Math.max(1, m), 2.3 / ring), r = b.feint < 0.28 ? ring * 0.55 : ring;
    b.tx = who.x + Math.cos(a) * r; b.ty = who.z + Math.sin(a) * r;
    const left = Math.hypot(b.tx - b.x, b.ty - b.y), pace = left < 0.3 ? 0 : b.feint < 0.28 ? b.body.speed_mps * 2 : left > 5 ? b.body.speed_mps : b.body.speed_mps * 0.55;
    this.life.walk(b, pace, dt);
    if (left < 1.2) { const turn = Math.atan2(who.z - b.y, who.x - b.x) - b.yaw; b.yaw += Math.atan2(Math.sin(turn), Math.cos(turn)) * (1 - Math.exp(-dt * 6)); }
  }
  // Deux lueurs à la place des yeux : elles s'éteignent quand la bête tourne le dos ou cligne, et flambent quand elle crie ou va bondir.
  look(b, s, moons, near, rise = 1) {
    const e = near < FAR && (this.life.kinds.get(b.s) || this.life.kind(b.s))?.eyes; if (!e) return;
    const c = Math.cos(b.yaw), q = Math.sin(b.yaw), dx = this.eye.x - b.x, dy = this.eye.z - b.y, front = (dx * c + dy * q) / (Math.hypot(dx, dy, this.eye.y - b.z) + 0.01);
    const open = ease((front + 0.15) / 0.55) * ((this.now * 0.23 + b.phase) % 1 < 0.03 ? 0.04 : 1) * rise, flare = b.flare || 0;
    if (open < 0.02) return;
    const force = open * shared.night.value * (0.62 + 0.16 * moons) * (1 + 1.3 * flare), size = Math.min(1, 0.26 + s.length_m * 0.14) * (1 + 0.9 * flare);
    // Même bascule que le corps sur la pente : la lueur reste sur l'œil.
    const ct = Math.cos(b.tilt || 0), st = Math.sin(b.tilt || 0), ahead = (e[0] * ct - e[2] * st) * rise, lift = b.z + (e[0] * st + e[2] * ct) * rise;
    for (const side of [-1, 1]) this.eyes.add(b.x + c * ahead - q * e[1] * side * rise, lift, b.y + q * ahead + c * e[1] * side * rise, TINT[moons], size, force);
  }

  // Les meutes assez proches pour se voir venir : leur tête, et leurs lunes.
  close(x, y, reach = this.law.pack.seen_m) {
    const out = [];
    for (const p of this.packs) { const b = p.beasts.find(q => q?.out); if (b && Math.hypot(b.x - x, b.y - y) < reach) out.push({ type: "pack", x: b.x, y: b.y, moons: b.moons }); }
    return out;
  }
  // La zone à meutes la plus proche : celle où l'on est, sinon celle du chemin le plus près, hors des zones entre joueurs.
  wild(x, y, zone) {
    if (zone && this.packs.some(p => p.zone === zone)) return zone;
    let best = null, low = 1e9;
    for (const p of this.packs) if (this.zones[p.z].risk === "frontier") for (const q of p.loop) { const d = Math.hypot(q[0] - x, q[1] - y); if (d < low) { low = d; best = p.zone; } }
    return best;
  }
  // Les repères de la carte : une meute là où elle marche, ou au départ de son chemin quand elle dort.
  marks() {
    const several = (n, one) => `${n} ${one}${n > 1 ? "s" : ""}`, hour = this.ms % DAY / HOUR, dark = hour >= 21 || hour < 5;
    return this.packs.map(p => {
      const out = p.beasts.filter(b => b?.out), lead = out[0], mood = this.moodOf(p.zone), worst = this.worst(p.zone);
      const note = lead ? `${several(out.length, "bête")} dehors, danger ${lead.moons} sur 3.` : `${dark ? "Elle dort encore" : "Elle dort le jour"}. ${mood ? `${dark ? "Cette nuit" : "Ce soir"} : ${mood.name.toLowerCase()}, danger ${worst} sur 3 au plus.` : ""}`;
      return { type: "pack", pack: p.i, zone: p.zone, loop: p.loop, moons: lead?.moons || 0, worst, name: `Meute : ${[...new Set(p.kinds)].map(k => this.life.species[k].name.toLowerCase()).join(" et ")}`, note: `Niveau ${p.level}. ${note}`, x: lead ? lead.sx : p.loop[0][0], y: lead ? lead.sy : p.loop[0][1] };
    });
  }
  // D'où regarder une meute sans être senti, à l'heure `ms` : celle qu'on nomme, sinon l'une des plus dures près d'ici, hors des zones
  // entre joueurs. Sans `from`, la distance ne compte pas. Rend null si elle n'est pas dehors, ou si l'on ne la voit de nulle part.
  async approach(ms, from, which, stand, clear) {
    // Une minute de marche, regardée toutes les six secondes.
    const soon = await Promise.all(Array.from({ length: 11 }, (_, i) => this.link.ask("night", { ms: ms + i * 6000, zones: 0 }))), seen = new Map();
    soon.forEach(({ n, beasts }, t) => {
      for (let i = 0; i < n; i++) {
        const [pack, den, moons, x, y] = beasts.subarray(i * 7, i * 7 + 5);
        if (!t && !seen.has(pack)) seen.set(pack, { track: [], crowd: [], moons });
        const w = seen.get(pack); if (!w) continue;
        if (!den) w.track.push([x, y]);
        w.crowd.push([x, y, t]);
      }
    });
    const worth = k => { const w = seen.get(k), [x, y] = w.crowd[0], i = this.packs[k].kinds[0]; return w.moons * 500 + this.life.species[i].length_m * (this.life.hover[i] === null ? 260 : 130) - (from ? Math.hypot(x - from.x, y - from.z) : 0); };
    const list = which !== undefined ? [which].filter(k => seen.has(k)) : [...seen.keys()].filter(k => this.zones[this.packs[k].z].risk === "frontier").sort((a, b) => worth(b) - worth(a)).slice(0, 16);
    let best = null;
    for (const k of list) {
      const { track, crowd, moons } = seen.get(k), p = this.packs[k], scent = Math.max(...p.bodies.map(b => sight(b, this.law.levels[moons - 1].senses, this.law.pack.leash_keep_m)));
      const v = lookout(track, crowd, this.law.pack.shy_m + 3, scent + 3, stand, clear);
      if (v && (!best || v.score > best.score + 0.4)) best = { ...v, pack: k, moons, scent, level: p.level, name: this.life.species[p.kinds[0]].name };
      if (best?.score > 3.6) break;
    }
    return best;
  }
  dispose() { this.dead = true; this.eyes.dispose(); }
}
