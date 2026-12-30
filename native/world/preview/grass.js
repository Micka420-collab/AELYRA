// Herbe dense autour du visiteur, posée là où le générateur dit « herbe », et feuilles qui tombent en automne.
import * as THREE from "./lib/three.module.min.js";
import { dress, shared } from "./look.js";

const CELL = 14;

export class Grass {
  constructor(scene, link, palette, quality) {
    this.scene = scene; this.link = link; this.palette = palette; this.q = quality;
    this.cells = new Map(); this.busy = 0;
    this.per = Math.round(CELL * CELL * quality.grass); this.R = quality.grassReach;
    const span = Math.ceil(this.R / CELL) * 2 + 2;
    this.cap = span * span * this.per;
    if (!this.per) return;
    const pos = [], blade = [], idx = [];
    for (let b = 0; b < 4; b++) {
      const a = b * 1.571 + 0.4 * (b % 2), c = Math.cos(a), s = Math.sin(a), out = 0.04 + 0.07 * (b % 2), tall = [1, 0.74, 0.88, 0.62][b], lean = 0.20 + 0.16 * (b % 3), k = pos.length / 3;
      for (const [t, w] of [[0, 0.034], [0.5, 0.027], [1, 0]]) for (const e of t < 1 ? [-1, 1] : [0]) { pos.push(c * (out + lean * t * t) - s * w * e, tall * t, s * (out + lean * t * t) + c * w * e); blade.push(t); }
      idx.push(k, k + 1, k + 2, k + 2, k + 1, k + 3, k + 2, k + 3, k + 4);
    }
    const g = new THREE.InstancedBufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("blade", new THREE.Float32BufferAttribute(blade, 1));
    g.setAttribute("normal", new THREE.Float32BufferAttribute(pos.map((_, i) => i % 3 === 1 ? 1 : 0), 3));
    g.setIndex(idx);
    this.spot = new THREE.InstancedBufferAttribute(new Float32Array(this.cap * 4), 4).setUsage(THREE.DynamicDrawUsage);
    this.tint = new THREE.InstancedBufferAttribute(new Float32Array(this.cap * 4), 4).setUsage(THREE.DynamicDrawUsage);
    this.rank = new THREE.InstancedBufferAttribute(new Float32Array(this.cap), 1).setUsage(THREE.DynamicDrawUsage);
    g.setAttribute("spot", this.spot); g.setAttribute("tint", this.tint); g.setAttribute("rank", this.rank); g.instanceCount = 0;
    // Au loin, il reste moins de touffes, mais plus larges : la prairie garde sa densité pour l'œil.
    const m = dress(new THREE.MeshLambertMaterial({ side: THREE.DoubleSide }), {
      key: "grass", uniforms: { reach: { value: this.R }, feet: this.feet = { value: new THREE.Vector3() } },
      vertexPars: "attribute vec4 spot, tint; attribute float blade, rank; uniform float reach; uniform vec3 feet; varying float vBlade; varying vec3 vTint; varying vec2 vOver;",
      vertex: `vBlade = blade; vTint = tint.rgb; vOver = spot.xz; float c = cos(tint.a), s = sin(tint.a), far = distance(spot.xz, cameraPosition.xz) / reach, keep = 1.0 - 0.78 * smoothstep(0.18, 0.95, far), fade = smoothstep(0.0, 0.14, keep - rank) * (1.0 - smoothstep(0.82, 1.0, far));
        transformed = vec3(transformed.x * c - transformed.z * s, transformed.y, transformed.x * s + transformed.z * c) * spot.w * vec3(1.0 / keep, fade, 1.0 / keep) * step(0.001, fade);
        float gust = 0.5 + 0.5 * sin(time * 0.8 + spot.x * 0.09 + spot.z * 0.06);
        transformed.xz += vec2(0.82, 0.57) * blade * blade * spot.w * wind * (0.10 + 0.24 * gust + 0.07 * sin(time * 3.1 + spot.x * 2.0));
        vec2 off = spot.xz - feet.xz; float near = smoothstep(0.95, 0.15, length(off)) * step(abs(spot.y - feet.y), 1.0); transformed.xz += normalize(off + 0.001) * near * blade * 0.45; transformed.y *= 1.0 - 0.55 * near;
        transformed += spot.xyz;`,
      fragmentPars: "varying float vBlade; varying vec3 vTint; varying vec2 vOver; uniform vec3 sunTint;",
      color: `float patchy = texture2D(noise, vOver * 0.037).a, wide = texture2D(noise, vOver * 0.0043).a;
        vec3 tone = mix(vec3(dot(vTint, vec3(0.30, 0.59, 0.11))), vTint, 0.80); tone = mix(tone, tone * vec3(1.28, 1.01, 0.60), clamp(dryness * 0.9 + 1.6 * (wide - 0.5), 0.0, 1.0));
        diffuseColor.rgb = tone * (0.62 + 0.62 * patchy) * mix(vec3(0.60), vec3(1.34, 1.30, 1.06), vBlade);`,
      emissive: "normal = normalize(vNormal); totalEmissiveRadiance += diffuseColor.rgb * sunTint * 0.14 * vBlade * day;",
    });
    this.mesh = new THREE.Mesh(g, m); this.mesh.frustumCulled = false; this.mesh.receiveShadow = quality.detail > 0;
    scene.add(this.mesh);
  }
  update(eye, feet) {
    if (!this.per) return;
    this.feet.value.copy(feet);
    const i0 = Math.floor(eye.x / CELL), j0 = Math.floor(eye.z / CELL), r = Math.ceil(this.R / CELL), todo = [];
    for (let j = j0 - r; j <= j0 + r; j++) for (let i = i0 - r; i <= i0 + r; i++) {
      const d = Math.hypot((i + 0.5) * CELL - eye.x, (j + 0.5) * CELL - eye.z), k = i + "," + j;
      if (d < this.R + CELL * 0.7 && !this.cells.has(k) && Math.abs(i * CELL) < 2000 && Math.abs(j * CELL) < 2000) todo.push([d, k, i, j]);
    }
    todo.sort((a, b) => a[0] - b[0]);
    for (const [, k, i, j] of todo) {
      if (this.busy > 3) break;
      this.cells.set(k, null); this.busy++;
      this.link.ask("tufts", { x0: i * CELL, y0: j * CELL, size: CELL, count: this.per, seed: (i * 73856093 ^ j * 19349663) >>> 0 }).then(({ data }) => { this.busy--; this.cells.set(k, data); this.dirty = true; }).catch(() => { this.busy--; });
    }
    for (const k of this.cells.keys()) { const [i, j] = k.split(",").map(Number); if (Math.abs(i - i0) > r + 1 || Math.abs(j - j0) > r + 1) { this.cells.delete(k); this.dirty = true; } }
    this.settled = !todo.length && !this.busy;
    if (!this.dirty) return;
    this.dirty = false;
    let n = 0; const S = this.spot.array, T = this.tint.array, K = this.rank.array, P = this.palette;
    for (const d of this.cells.values()) if (d) for (let o = 0; o < d.length && n < this.cap; o += 6, n++) {
      const z = d[o + 5] * 12, v = 0.80 + 0.36 * ((o * 0.618) % 1);
      S[n * 4] = d[o]; S[n * 4 + 1] = d[o + 1]; S[n * 4 + 2] = d[o + 2]; S[n * 4 + 3] = d[o + 4];
      for (let c = 0; c < 3; c++) T[n * 4 + c] = Math.pow(P[z + c] / 255, 2.2) * v;
      T[n * 4 + 3] = d[o + 3]; K[n] = o / d.length;
    }
    this.mesh.geometry.instanceCount = n; this.spot.needsUpdate = this.tint.needsUpdate = this.rank.needsUpdate = true;
  }
  dispose() { if (this.mesh) { this.scene.remove(this.mesh); this.mesh.geometry.dispose(); this.mesh.material.dispose(); } }
}

// Feuilles et graines portées par le vent autour de la caméra.
export class Drift {
  constructor(scene, count) {
    this.scene = scene; this.n = count;
    const g = new THREE.InstancedBufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute([-0.5, 0, 0, 0, 0.12, 0.5, 0.5, 0, 0, 0, 0.12, -0.5], 3)); g.setIndex([0, 1, 2, 0, 2, 3]);
    const seed = new Float32Array(count * 4); for (let i = 0; i < seed.length; i++) seed[i] = Math.random();
    g.setAttribute("seed", new THREE.InstancedBufferAttribute(seed, 4)); g.instanceCount = count;
    this.u = { ...shared, tone: { value: new THREE.Color(0.85, 0.5, 0.2) }, amount: { value: 0 }, eye: { value: new THREE.Vector3() }, small: { value: 0 } };
    this.mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ side: THREE.DoubleSide, transparent: true, toneMapped: false, uniforms: this.u,
      vertexShader: `attribute vec4 seed; uniform float time, amount, small, wind; uniform vec3 eye; varying float vLight, vOn;
        void main() { vec3 box = vec3(44.0, 22.0, 44.0); vec3 p = seed.xyz * box + vec3(2.1 * time * wind, -time * (0.55 + 0.6 * seed.w) * (1.0 - 0.6 * small), 1.3 * time * wind) + vec3(sin(time * 1.1 + seed.w * 40.0), 0.0, cos(time * 0.9 + seed.w * 31.0)) * 0.9;
          p = mod(p - eye + box * 0.5, box) - box * 0.5 + eye; vOn = step(seed.w, amount) * smoothstep(1.5, 4.0, distance(p, eye)) * smoothstep(22.0, 15.0, distance(p.xz, eye.xz));
          float a = time * (1.5 + 2.0 * seed.x) + seed.y * 30.0, b = time * (1.1 + seed.z) + seed.x * 20.0; vec3 q = position * mix(0.16, 0.045, small) * (0.7 + 0.6 * seed.y);
          q = vec3(q.x * cos(a) - q.z * sin(a), q.y, q.x * sin(a) + q.z * cos(a)); q = vec3(q.x, q.y * cos(b) - q.z * sin(b), q.y * sin(b) + q.z * cos(b)); vLight = 0.72 + 0.28 * sin(b);
          gl_Position = projectionMatrix * viewMatrix * vec4(p + q * vOn, 1.0); }`,
      fragmentShader: "varying float vLight, vOn; uniform vec3 tone; uniform float day; void main() { if (vOn < 0.05) discard; gl_FragColor = vec4(tone * vLight * (0.25 + 0.75 * day), vOn); }" }));
    this.mesh.frustumCulled = false; this.mesh.renderOrder = 9; scene.add(this.mesh);
  }
  update(eye, season, biome) {
    this.u.eye.value.copy(eye);
    const autumn = Math.max(0, 1 - Math.abs(season - 2) * 1.4), spring = Math.max(0, 1 - Math.min(season, 4 - season) * 1.6);
    const look = biome === "ash" || biome === "suture" ? [0.95, 0.42, 0.18, 0.55, 1] : biome === "star" ? [0.72, 0.84, 1.0, 0.35, 1] : biome === "gallery" ? [0.93, 0.89, 0.78, 0.55, 0] : autumn > 0.05 ? [0.86, 0.50, 0.18, 0.75 * autumn, 0] : spring > 0.05 ? [0.98, 0.90, 0.90, 0.5 * spring, 0.6] : biome === "fold" ? [0.96, 0.95, 0.78, 0.5, 1] : [0.95, 0.92, 0.75, 0.10, 1];
    this.u.tone.value.setRGB(look[0], look[1], look[2]); this.u.amount.value = look[3]; this.u.small.value = look[4];
  }
  dispose() { this.scene.remove(this.mesh); this.mesh.geometry.dispose(); this.mesh.material.dispose(); }
}
