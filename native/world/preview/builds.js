// Ruines, villages, ponts, portails, seuils, portes de donjon, ressources et trouvailles.
import * as THREE from "./lib/three.module.min.js";
import { HAZE, builtMaterial, geometryOf, shared } from "./look.js";

const place = (o, x, y, z, yaw = 0) => { o.position.set(x, z, y); o.rotation.y = -yaw; o.updateMatrix(); o.matrixAutoUpdate = false; return o; };

export class Builds {
  constructor(scene, link, world, quality) {
    this.scene = scene; this.link = link; this.w = world; this.q = quality;
    this.group = new THREE.Group(); scene.add(this.group);
    this.material = builtMaterial();
    this.items = [];
    this.busy = 0;
    const add = (x, y, z, yaw, r, near, load, single = false) => this.items.push({ x, y, z, yaw, r, near, load, single, mesh: [null, null], asked: [false, false] });
    world.ruins.forEach((r, i) => add(r.p[0], r.p[1], r.p[2], 0, r.r + 8, 190, detail => link.ask("ruin", { i, detail })));
    world.towns.forEach((t, i) => {
      const size = t.id === "road_lamps" ? 20 : 16;
      for (let from = 0; from < t.pieces.length; from += size) {
        const part = t.pieces.slice(from, from + size);
        const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
        for (const q of part) for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], q[2 + k]); hi[k] = Math.max(hi[k], q[2 + k]); }
        const o = [0, 1, 2].map(k => (lo[k] + hi[k]) / 2);
        add(o[0], o[1], o[2], 0, Math.hypot(hi[0] - lo[0], hi[1] - lo[1]) / 2 + 12, 210, detail => link.ask("town", { i, from, count: size, ox: o[0], oy: o[1], oz: o[2], detail }));
      }
    });
    world.crossings.forEach((c, i) => add(c[0], c[1], c[2], 0, Math.hypot(c[3] - c[0], c[4] - c[1]) + 5, 200, detail => link.ask("crossing", { i, detail })));
    world.plots.forEach((p, i) => add(p.p[0], p.p[1], p.p[2], p.yaw, Math.hypot(p.w, p.d), 420, () => link.ask("fence", { i }), true));
    this.veils = [];
  }
  async load() {
    const one = async (op, args) => geometryOf(await this.link.ask(op, args));
    const [first, second, bridge, ford] = await Promise.all([one("arch", { second: false }), one("arch", { second: true }), one("gate", { ford: false }), one("gate", { ford: true })]);
    const put = (g, x, y, z, yaw) => { const m = place(new THREE.Mesh(g, this.material), x, y, z, yaw); m.castShadow = m.receiveShadow = true; this.group.add(m); return m; };
    this.veil = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false, uniforms: { ...shared, open: { value: 0 } },
      vertexShader: "varying vec2 vP; varying vec3 vAt; void main() { vP = position.zy; vec4 w = modelMatrix * vec4(position, 1.0); vAt = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }",
      fragmentShader: `varying vec2 vP; varying vec3 vAt; uniform float time, open, night; uniform sampler2D noise; ${HAZE}
        void main() { vec2 q = vec2(vP.x / 3.9, (vP.y + 0.4) / 6.4); float edge = 1.0 - dot(q, q); if (edge < 0.0) discard;
          float a = atan(q.y, q.x) * 0.32, r = length(q), n = texture2D(noise, vec2(a + r * 0.55 - time * 0.02, r * 0.5 - time * 0.05)).r, m = texture2D(noise, q * 0.35 + vec2(time * 0.03, -time * 0.02)).b;
          vec3 c = mix(vec3(0.42, 0.83, 0.70), vec3(1.0, 0.80, 0.46), smoothstep(0.35, 0.65, n)); float glow = smoothstep(0.0, 0.25, edge) * smoothstep(0.42, 0.72, n * 0.6 + m * 0.5) + 0.55 * smoothstep(0.22, 0.0, edge);
          gl_FragColor = vec4(withHaze(c * (0.85 + 0.4 * night), vAt), glow * open * 0.78); }` });
    const half = new THREE.PlaneGeometry(7.8, 6.4, 1, 1); half.translate(0, 2.8, 0); half.rotateY(Math.PI / 2);
    this.arches = [];
    this.w.arches.forEach((a, i) => [[a.a, first], [a.b, second]].forEach(([p, g], s) => {
      put(g, p[0], p[1], p[2], p[3]);
      const v = place(new THREE.Mesh(half, this.veil.clone()), p[0], p[1], p[2], p[3]);
      Object.assign(v.material.uniforms, shared); v.renderOrder = 7; this.group.add(v);
      this.arches.push({ i, s, id: a.id, x: p[0], y: p[1], z: p[2], yaw: p[3], open: v.material.uniforms.open });
    }));
    for (const g of this.w.gates) put(g.kind === "ford" ? ford : bridge, g.sill[0], g.sill[1], g.sill[2], g.sill[3]);
    const themes = new Map();
    for (const d of this.w.doors) { if (!themes.has(d.theme)) themes.set(d.theme, await one("door", { theme: d.theme })); put(themes.get(d.theme), d.p[0], d.p[1], d.p[2], d.p[3]); }
    // Ressources : quelques formes, beaucoup d'exemplaires.
    const groups = new Map();
    this.w.nodes.forEach((n, i) => { const k = n.kind + "/" + i % 3; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(n); });
    for (const [k, list] of groups) {
      const [kind, variant] = k.split("/"), g = await one("node", { kind, variant: +variant }), m = new THREE.InstancedMesh(g, this.material, list.length), t = new THREE.Object3D();
      list.forEach((n, i) => { t.position.set(n.p[0], n.p[2], n.p[1]); t.rotation.y = -n.yaw; t.updateMatrix(); m.setMatrixAt(i, t.matrix); });
      m.castShadow = true; m.frustumCulled = false; this.group.add(m);
    }
    this.findShape = {};
    for (const tier of ["cache", "relic", "marvel"]) this.findShape[tier] = await one("find", { tier });
    this.beam = new THREE.CylinderGeometry(0.16, 0.5, 9, 10, 1, true); this.beam.translate(0, 4.6, 0);
    this.beamMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false, blending: THREE.AdditiveBlending, uniforms: { ...shared },
      vertexShader: "varying float vH; varying vec3 vC; void main() { vH = position.y / 9.0; vC = instanceColor; gl_Position = projectionMatrix * viewMatrix * modelMatrix * instanceMatrix * vec4(position, 1.0); }",
      fragmentShader: "varying float vH; varying vec3 vC; uniform float time; void main() { gl_FragColor = vec4(vC, (1.0 - vH) * (0.16 + 0.05 * sin(time * 2.0))); }" });
  }
  // Trouvailles actives : dans le jeu, seul le serveur connaît ce tirage. Ici, une clé d'exemple.
  async finds(rotation) {
    const { list } = await this.link.ask("finds", { a: 2026, b: 813, rotation });
    if (this.dead) return;
    for (const m of this.findMeshes || []) { this.group.remove(m); m.dispose(); }
    this.findMeshes = [];
    this.active = list.map(i => ({ ...this.w.finds[i], index: i }));
    const color = { cache: [1.0, 0.72, 0.30], relic: [0.62, 0.50, 1.0], marvel: [1.0, 0.45, 0.85] }, t = new THREE.Object3D();
    for (const tier of Object.keys(this.findShape)) {
      const l = this.active.filter(f => f.tier === tier);
      if (!l.length) continue;
      const m = new THREE.InstancedMesh(this.findShape[tier], this.material, l.length), b = new THREE.InstancedMesh(this.beam, this.beamMat, l.length);
      l.forEach((f, i) => { t.position.set(f.p[0], f.p[2], f.p[1]); t.updateMatrix(); m.setMatrixAt(i, t.matrix); b.setMatrixAt(i, t.matrix); b.setColorAt(i, new THREE.Color(...color[tier])); f.mesh = m; f.beam = b; f.slot = i; });
      m.frustumCulled = b.frustumCulled = false; b.renderOrder = 8;
      this.group.add(m, b); this.findMeshes.push(m, b);
    }
  }
  take(f) { const zero = new THREE.Matrix4().makeScale(0, 0, 0); for (const m of [f.mesh, f.beam]) { m.setMatrixAt(f.slot, zero); m.instanceMatrix.needsUpdate = true; } this.active.splice(this.active.indexOf(f), 1); }
  update(eye) {
    let wanted = [];
    for (const it of this.items) {
      const d = Math.max(0, Math.hypot(it.x - eye.x, it.y - eye.z, (it.z - eye.y) * 0.6) - it.r), near = d < it.near * this.q.reach, want = near ? 0 : 1;
      if (it.single) { if (near && !it.asked[0]) wanted.push([d, it, 0]); if (it.mesh[0]) it.mesh[0].visible = d < it.near * 2.2; continue; }
      if (!it.asked[want] && (near || d < 3200)) wanted.push([near ? d : 1000 + d, it, want]);
      const show = it.mesh[want] ? want : it.mesh[1 - want] ? 1 - want : -1;
      for (let k = 0; k < 2; k++) if (it.mesh[k]) it.mesh[k].visible = k === show;
      if (it.mesh[0] && d > it.near * 3) { this.group.remove(it.mesh[0]); it.mesh[0].geometry.dispose(); it.mesh[0] = null; it.asked[0] = false; }
    }
    wanted.sort((a, b) => a[0] - b[0]);
    for (const [, it, k] of wanted) {
      if (this.busy > 5) break;
      it.asked[k] = true; this.busy++;
      it.load(k).then(m => {
        this.busy--;
        if (this.dead || !m.count) return;
        const mesh = place(new THREE.Mesh(geometryOf(m), this.material), it.x, it.y, it.z, it.yaw);
        mesh.castShadow = k === 0; mesh.receiveShadow = true; mesh.visible = false;
        this.group.add(mesh); it.mesh[k] = mesh;
      }).catch(() => { this.busy--; });
    }
    this.settled = !wanted.length && !this.busy;
  }
  dispose() { this.dead = true; this.scene.remove(this.group); this.group.traverse(o => o.geometry?.dispose()); this.material.dispose(); }
}
