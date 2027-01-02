// Le visiteur : marche, course, saut, survol, caméra, collisions et seuils.
import * as THREE from "three";

const BODY = 0.42;

function figure(material) {
  // Une silhouette simple en cape : elle donne l'échelle, ce n'est pas un personnage du jeu.
  const parts = [], ink = [], mats = [], add = (g, color, mat, at) => { g.translate(...at); parts.push(g.toNonIndexed()); ink.push(color); mats.push(mat); };
  const make = list => {
    const n = list.reduce((s, g) => s + g.attributes.position.count, 0), out = new THREE.BufferGeometry(), pos = new Float32Array(n * 3), nrm = new Float32Array(n * 3), c = new Uint8Array(n * 4), m = new Float32Array(n);
    let o = 0;
    list.forEach((g, i) => { pos.set(g.attributes.position.array, o * 3); nrm.set(g.attributes.normal.array, o * 3); for (let k = 0; k < g.attributes.position.count; k++) { c.set([...ink[i], 0], (o + k) * 4); m[o + k] = mats[i]; } o += g.attributes.position.count; });
    out.setAttribute("position", new THREE.BufferAttribute(pos, 3)); out.setAttribute("normal", new THREE.BufferAttribute(nrm, 3)); out.setAttribute("ink", new THREE.BufferAttribute(c, 4, true)); out.setAttribute("mat", new THREE.BufferAttribute(m, 1));
    parts.length = ink.length = mats.length = 0;
    return new THREE.Mesh(out, material);
  };
  add(new THREE.ConeGeometry(0.36, 1.05, 12, 3), [46, 92, 84], 4, [0, 0.98, 0]); add(new THREE.CylinderGeometry(0.17, 0.23, 0.42, 10), [120, 88, 56], 3, [0, 1.20, 0]);
  add(new THREE.TorusGeometry(0.15, 0.055, 6, 12).rotateX(Math.PI / 2), [196, 134, 66], 4, [0, 1.43, 0]);
  add(new THREE.SphereGeometry(0.125, 14, 10), [214, 178, 146], 7, [0.02, 1.60, 0]); add(new THREE.SphereGeometry(0.152, 14, 10, 0, 6.3, 0, 1.75), [40, 78, 72], 4, [-0.03, 1.625, 0]);
  const body = make(parts.slice());
  const limb = (r, l, color, mat, y) => { add(new THREE.CapsuleGeometry(r, l, 3, 8), color, mat, [0, -l / 2, 0]); const m = make(parts.slice()); const g = new THREE.Group(); g.position.y = y; g.add(m); return g; };
  const legs = [limb(0.085, 0.60, [88, 70, 56], 7, 0.70), limb(0.085, 0.60, [88, 70, 56], 7, 0.70)], arms = [limb(0.062, 0.46, [70, 120, 108], 7, 1.36), limb(0.062, 0.46, [70, 120, 108], 7, 1.36)];
  const g = new THREE.Group(); g.add(body);
  legs.forEach((l, i) => { l.position.z = i ? 0.1 : -0.1; g.add(l); }); arms.forEach((a, i) => { a.position.z = i ? 0.24 : -0.24; a.rotation.x = i ? -0.14 : 0.14; g.add(a); });
  g.traverse(o => { o.castShadow = true; });
  return { g, body, legs, arms };
}

export class Visitor {
  constructor(scene, material, canvas, ground, bodies, zoneAt, tide) {
    this.ground = ground; this.zoneAt = zoneAt; this.tide = tide; this.canvas = canvas;
    this.pos = new THREE.Vector3(); this.vel = new THREE.Vector3(); this.yaw = 0; this.pitch = -0.16; this.far = 6.5; this.face = 0; this.step = 0; this.air = 0;
    this.flying = false; this.locked = true; this.keys = new Set(); this.stick = { x: 0, y: 0 }; this.consent = new Set(); this.block = () => false;
    this.doll = figure(material); scene.add(this.doll.g); this.scene = scene;
    this.solids = new Map(); this.floors = new Map();
    const file = (map, size, i, x, y, r) => { for (let b = Math.floor((y - r) / size); b <= Math.floor((y + r) / size); b++) for (let a = Math.floor((x - r) / size); a <= Math.floor((x + r) / size); a++) { const k = a * 4096 + b; if (!map.has(k)) map.set(k, []); map.get(k).push(i); } };
    const S = this.S = bodies.solids, F = this.F = bodies.floors;
    for (let i = 0; i < S.length; i += 8) file(this.solids, 16, i, S[i], S[i + 1], (S[i + 3] > 0 ? Math.hypot(S[i + 3], S[i + 4]) / 2 : S[i + 2]) + 0.6);
    for (let i = 0; i < F.length; i += 7) file(this.floors, 16, i, F[i], F[i + 1], Math.hypot(F[i + 2], F[i + 3]) / 2);
    this.trees = new Map(); this.T = null;
    this.listen();
  }
  forest(data, count, trunk) { this.T = data; for (let i = 0; i < count; i++) { const o = i * 8, k = Math.floor(data[o + 2] / 16) * 4096 + Math.floor(data[o + 3] / 16); if (!this.trees.has(k)) this.trees.set(k, []); this.trees.get(k).push(o); } this.trunk = trunk; }
  // Le plancher sous les pieds : sol, tablier de pont, ponton, marche.
  floor(x, y, feet) {
    let best = this.ground(x, y), deck = false;
    const F = this.F;
    for (const i of this.floors.get(Math.floor(x / 16) * 4096 + Math.floor(y / 16)) || []) {
      const c = Math.cos(F[i + 4]), s = Math.sin(F[i + 4]), dx = x - F[i], dy = y - F[i + 1], u = dx * c + dy * s, v = dy * c - dx * s;
      if (Math.abs(u) > F[i + 2] / 2 || Math.abs(v) > F[i + 3] / 2) continue;
      const z = F[i + 5] + (F[i + 6] - F[i + 5]) * (u / F[i + 2] + 0.5);
      if (z > best && z < feet + 0.62) { best = z; deck = true; }
    }
    this.onDeck = deck;
    return best;
  }
  // Repousse hors des murs, des piles et des troncs.
  push(p) {
    const S = this.S, kx = Math.floor(p.x / 16), ky = Math.floor(p.z / 16);
    for (let turn = 0; turn < 2; turn++) for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) {
      const k = (kx + a) * 4096 + ky + b;
      if (!turn) for (const o of this.trees.get(k) || []) { const T = this.T, r = this.trunk[T[o]] * T[o + 6] + BODY * 0.8, dx = p.x - T[o + 2], dy = p.z - T[o + 3], d = Math.hypot(dx, dy); if (d < r && d > 1e-4 && p.y < T[o + 4] + 4) { p.x += dx / d * (r - d); p.z += dy / d * (r - d); } }
      if (a || b) continue;
      for (const i of this.solids.get(k) || []) {
        if (S[i + 7] < p.y + 0.5 || S[i + 6] > p.y + 1.6) continue;
        const dx = p.x - S[i], dy = p.z - S[i + 1];
        if (S[i + 3] <= 0) { const r = S[i + 2] + BODY, d = Math.hypot(dx, dy); if (d < r && d > 1e-4) { p.x += dx / d * (r - d); p.z += dy / d * (r - d); } continue; }
        const c = Math.cos(S[i + 5]), s = Math.sin(S[i + 5]), u = dx * c + dy * s, v = dy * c - dx * s, hu = S[i + 3] / 2, hv = S[i + 4] / 2, qu = Math.max(-hu, Math.min(hu, u)), qv = Math.max(-hv, Math.min(hv, v));
        let nu = u - qu, nv = v - qv, d = Math.hypot(nu, nv);
        if (d >= BODY) continue;
        if (d > 1e-4) { nu = nu / d * (BODY - d); nv = nv / d * (BODY - d); }
        else if (hu - Math.abs(u) < hv - Math.abs(v)) { nu = Math.sign(u) * (hu - Math.abs(u) + BODY); nv = 0; } else { nu = 0; nv = Math.sign(v) * (hv - Math.abs(v) + BODY); }
        p.x += nu * c - nv * s; p.z += nu * s + nv * c;
      }
    }
  }
  // Vrai si ce point est dans un mur, une pile ou une maison.
  inside(x, y, z) {
    const S = this.S;
    for (const i of this.solids.get(Math.floor(x / 16) * 4096 + Math.floor(y / 16)) || []) {
      if (z < S[i + 6] - 0.1 || z > S[i + 7] + 0.1 || (S[i + 3] > 0 && Math.min(S[i + 3], S[i + 4]) < 0.35)) continue;
      const dx = x - S[i], dy = y - S[i + 1];
      if (S[i + 3] <= 0) { if (Math.hypot(dx, dy) < S[i + 2] + 0.25) return true; continue; }
      const c = Math.cos(S[i + 5]), s = Math.sin(S[i + 5]);
      if (Math.abs(dx * c + dy * s) < S[i + 3] / 2 + 0.25 && Math.abs(dy * c - dx * s) < S[i + 4] / 2 + 0.25) return true;
    }
    return false;
  }
  // Vrai si une butte, un mur ou un arbre cache la vue entre deux points [x, y, z]. Tout près de l'œil, le feuillage gêne autant que le tronc.
  hidden(a, b) {
    const dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy) || 1, n = Math.ceil(d / 2.5);
    for (let i = 1; i < n; i++) { const t = i / n, x = a[0] + dx * t, y = a[1] + dy * t, z = a[2] + (b[2] - a[2]) * t; if (this.ground(x, y) > z || this.inside(x, y, z)) return true; }
    const cell = v => Math.floor(v / 16), i0 = cell(Math.min(a[0], b[0]) - 3), i1 = cell(Math.max(a[0], b[0]) + 3), j0 = cell(Math.min(a[1], b[1]) - 3), j1 = cell(Math.max(a[1], b[1]) + 3);
    for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) for (const o of this.trees.get(i * 4096 + j) || []) {
      const T = this.T, x = T[o + 2] - a[0], y = T[o + 3] - a[1], t = (x * dx + y * dy) / d;
      if (t > -3 && t < d && Math.abs(x * dy - y * dx) / d < this.trunk[T[o]] * T[o + 6] + (t < 14 ? 2.6 : 0.4)) return true;
    }
    return false;
  }
  put(x, y, yaw, lift = 0) { this.pos.set(x, 0, y); this.pos.y = this.floor(x, y, 1e9); for (let i = 0; i < 4; i++) this.push(this.pos); this.pos.y = this.floor(this.pos.x, this.pos.z, 1e9) + lift; this.vel.set(0, 0, 0); if (yaw !== undefined) { this.yaw = yaw; this.face = yaw; } this.air = 0; }
  jump() { if (!this.flying && this.air < 0.12) { this.vel.y = 6.4; this.air = 1; } }
  fly(on) { this.flying = on; this.vel.set(0, 0, 0); if (on) this.pos.y += 2; this.far = on ? 11 : 6.5; }
  listen() {
    const c = this.canvas, down = new Map();
    addEventListener("keydown", e => { if (this.locked || e.target.closest?.("input,select,textarea")) return; this.keys.add(e.code); if (e.code === "Space") { e.preventDefault(); this.jump(); } if (e.code.startsWith("Arrow")) e.preventDefault(); });
    addEventListener("keyup", e => this.keys.delete(e.code));
    addEventListener("blur", () => { this.keys.clear(); this.stick.x = this.stick.y = 0; });
    c.addEventListener("pointerdown", e => { down.set(e.pointerId, { x: e.clientX, y: e.clientY }); c.setPointerCapture(e.pointerId); });
    c.addEventListener("pointermove", e => {
      const p = down.get(e.pointerId); if (!p) return;
      const dx = e.clientX - p.x, dy = e.clientY - p.y; 
      if (down.size === 2) { const [a, b] = [...down.values()], was = Math.hypot(a.x - b.x, a.y - b.y); p.x = e.clientX; p.y = e.clientY; const is = Math.hypot(a.x - b.x, a.y - b.y); this.zoom((was - is) * 0.03); return; }
      this.yaw += dx * 0.0052; this.pitch = Math.max(-1.25, Math.min(0.75, this.pitch - dy * 0.0042)); p.x = e.clientX; p.y = e.clientY;
    });
    const up = e => down.delete(e.pointerId);
    c.addEventListener("pointerup", up); c.addEventListener("pointercancel", up);
    c.addEventListener("wheel", e => { e.preventDefault(); this.zoom(Math.sign(e.deltaY) * 0.9); }, { passive: false });
  }
  zoom(d) { this.far = Math.max(2.2, Math.min(26, this.far + d)); }
  held(...codes) { return codes.some(c => this.keys.has(c)); }
  update(dt, camera) {
    let mx = this.stick.x, my = -this.stick.y;
    if (!this.locked) { mx += +this.held("KeyD", "ArrowRight") - +this.held("KeyA", "KeyQ", "ArrowLeft"); my += +this.held("KeyW", "KeyZ", "ArrowUp") - +this.held("KeyS", "ArrowDown"); }
    let l = Math.hypot(mx, my); if (l > 1) { mx /= l; my /= l; l = 1; }
    const run = this.held("ShiftLeft", "ShiftRight") || this.running, c = Math.cos(this.yaw), s = Math.sin(this.yaw), wx = c * my - s * mx, wz = s * my + c * mx;
    if (this.flying) {
      const v = (run ? 95 : 32), lift = (+this.held("Space") - +this.held("KeyC", "ControlLeft")) * 0.7 + (this.rise || 0), up = Math.sin(this.pitch) * my, flat = Math.cos(this.pitch);
      this.vel.lerp(new THREE.Vector3(wx * flat * v, (up + lift) * v, wz * flat * v), 1 - Math.exp(-dt * 4));
      this.pos.addScaledVector(this.vel, dt);
      this.pos.x = Math.max(-2500, Math.min(2500, this.pos.x)); this.pos.z = Math.max(-2500, Math.min(2500, this.pos.z)); this.pos.y = Math.min(1500, this.pos.y);
      const g = Math.max(this.ground(this.pos.x, this.pos.z), this.tide.value) + 1.2; if (this.pos.y < g) this.pos.y = g;
      this.notice = null;
    } else {
      const v = run ? 9.5 : 5.2, k = 1 - Math.exp(-dt * (this.air > 0.1 ? 2.5 : 11));
      this.vel.x += (wx * v - this.vel.x) * k; this.vel.z += (wz * v - this.vel.z) * k; this.vel.y -= 17 * dt;
      const next = this.pos.clone(); next.x += this.vel.x * dt; next.z += this.vel.z * dt;
      this.push(next);
      this.notice = null;
      const here = this.floor(this.pos.x, this.pos.z, this.pos.y), was = this.onDeck, there = this.floor(next.x, next.z, this.pos.y), go = Math.hypot(next.x - this.pos.x, next.z - this.pos.z);
      const deep = !this.onDeck && there < this.tide.value - 1.25 && there < here, steep = go > 1e-4 && (there - Math.max(here, this.pos.y)) / go > 1.35 && there - this.pos.y > 0.06 && !this.onDeck && !was;
      if (deep || steep || Math.abs(next.x) > 2010 || Math.abs(next.z) > 2010) { this.notice = deep ? "water" : steep ? "steep" : null; this.vel.x *= 0.2; this.vel.z *= 0.2; next.x = this.pos.x; next.z = this.pos.z; }
      else if (go > 1e-4 && this.block(next.x, next.z, this.pos)) { this.vel.x = this.vel.z = 0; next.x = this.pos.x; next.z = this.pos.z; }
      this.pos.x = next.x; this.pos.z = next.z; this.pos.y += this.vel.y * dt;
      const f = this.floor(this.pos.x, this.pos.z, this.pos.y);
      if (this.pos.y <= f || (this.vel.y <= 0 && this.air < 0.08 && this.pos.y - f < 0.45)) { this.pos.y = this.pos.y < f - 0.02 && f - this.pos.y < 0.7 ? this.pos.y + (f - this.pos.y) * Math.min(1, dt * 18) : f; this.vel.y = 0; this.air = 0; } else this.air += dt;
    }
    const speed = Math.hypot(this.vel.x, this.vel.z);
    if (speed > 0.3) { const want = Math.atan2(this.vel.z, this.vel.x); let t = want - this.face; t = Math.atan2(Math.sin(t), Math.cos(t)); this.face += t * Math.min(1, dt * 12); }
    this.step += speed * dt * 1.55;
    const d = this.doll, sw = Math.min(1, speed / 5) * (this.air > 0.1 ? 0.3 : 1);
    d.g.position.copy(this.pos); d.g.rotation.set(0, -this.face, 0);
    d.legs.forEach((q, i) => { q.rotation.z = Math.sin(this.step + i * Math.PI) * 0.75 * sw + (this.flying ? -0.5 : 0); }); d.arms.forEach((q, i) => { q.rotation.z = Math.sin(this.step + (1 - i) * Math.PI) * 0.6 * sw + (this.flying ? -1.1 : 0); });
    d.body.position.y = Math.abs(Math.sin(this.step)) * 0.05 * sw; d.body.rotation.z = -Math.min(0.14, speed * 0.012) - (this.flying ? Math.min(0.9, speed * 0.02) : 0);
    // Caméra : derrière l'épaule, jamais sous le sol.
    const cp = Math.cos(this.pitch), eye = new THREE.Vector3(this.pos.x, this.pos.y + 1.62, this.pos.z), dir = new THREE.Vector3(c * cp, Math.sin(this.pitch), s * cp);
    let far = this.far;
    for (let t = 1; t <= 8; t++) { const q = this.far * t / 8, x = eye.x - dir.x * q, z = eye.z - dir.z * q, y = eye.y - dir.y * q; if (y < this.ground(x, z) + 0.35) { far = Math.max(1.2, this.far * (t - 1) / 8); break; } }
    if (!this.flying) { const n = Math.ceil(far / 0.35); for (let t = 2; t <= n; t++) { const q = far * t / n; if (this.inside(eye.x - dir.x * q, eye.z - dir.z * q, eye.y - dir.y * q)) { far = Math.max(1.2, q - 0.5); break; } } }
    this.seen = this.seen === undefined ? far : this.seen + (far - this.seen) * Math.min(1, dt * (far < this.seen ? 16 : 4));
    camera.position.copy(eye).addScaledVector(dir, -this.seen); camera.position.y = Math.max(camera.position.y, this.ground(camera.position.x, camera.position.z) + 0.35);
    camera.lookAt(eye.addScaledVector(dir, 20));
    this.speed = speed;
  }
  dispose() { this.scene.remove(this.doll.g); }
}
