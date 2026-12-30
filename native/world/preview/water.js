// La mer et sa marée, les rivières et les lacs.
import * as THREE from "three";
import { HAZE, shared } from "./look.js";

const SKY = `
  vec3 skyAt(vec3 d) { float h = max(d.y, 0.0), s = max(dot(d, sunDir), 0.0); vec3 c = mix(haze, skyTop, 1.0 - pow(1.0 - h, 2.4)); return mix(c, hazeSun, pow(s, 6.0) * 0.7 * pow(1.0 - h, 2.0)); }
  vec3 ripple(vec2 p, float k) {
    vec2 a = p * 0.052 + vec2(time * 0.012, time * 0.008), b = p * 0.131 - vec2(time * 0.017, -time * 0.011); float e = 0.004;
    float h0 = texture2D(noise, a).r + 0.6 * texture2D(noise, b).r, hx = texture2D(noise, a + vec2(e, 0.0)).r + 0.6 * texture2D(noise, b + vec2(e, 0.0)).r, hy = texture2D(noise, a + vec2(0.0, e)).r + 0.6 * texture2D(noise, b + vec2(0.0, e)).r;
    return normalize(vec3((h0 - hx) * k, 1.0, (h0 - hy) * k));
  }`;
const HEAD = `varying vec3 vAt; varying vec2 vFlow; varying float vSlope; uniform float time, night, tide, day; uniform sampler2D noise, bed; uniform vec3 skyTop, sunTint;\n${HAZE}\n${SKY}`;
const VERT = `attribute vec2 flow; attribute float drop; varying vec3 vAt; varying vec2 vFlow; varying float vSlope;
  void main() { vFlow = flow; vSlope = drop; vec4 w = modelMatrix * vec4(position, 1.0); vAt = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;

export class Water {
  constructor(scene, world, terrain) {
    this.scene = scene;
    this.group = new THREE.Group();
    scene.add(this.group);
    const N = 1009, half = new Uint16Array(N * N), g = world.ground;
    for (let i = 0; i < half.length; i++) half[i] = THREE.DataUtils.toHalfFloat(g[i]);
    this.bed = new THREE.DataTexture(half, N, N, THREE.RedFormat, THREE.HalfFloatType);
    this.bed.magFilter = this.bed.minFilter = THREE.LinearFilter; this.bed.needsUpdate = true;
    const uniforms = { ...shared, bed: { value: this.bed } };
    this.sea = new THREE.Mesh(this.rings(), new THREE.ShaderMaterial({
      uniforms, transparent: true, toneMapped: false, depthWrite: false, vertexShader: VERT, fragmentShader: `${HEAD}
      void main() {
        vec2 uv = ((vAt.xz + 2016.0) / 4.0 + 0.5) / 1009.0; float out_ = max(max(-vAt.x, vAt.x), max(-vAt.z, vAt.z)) - 1990.0;
        float ground = texture2D(bed, clamp(uv, 0.0, 1.0)).r; if (ground < 0.0) ground = mix(ground, -70.0, smoothstep(-300.0, 0.0, out_)); ground = mix(ground, -70.0, smoothstep(0.0, 26.0, out_)); float deep = tide - ground;
        if (deep < -1.2) discard;
        vec3 to = vAt - cameraPosition; float far = length(to); vec3 v = to / far;
        float high = smoothstep(800.0, 2600.0, far); vec3 n = ripple(vAt.xz, mix(15.0, 3.0, smoothstep(20.0, 900.0, far)) * (1.0 - 0.85 * high));
        float f = 0.03 + 0.97 * pow(1.0 - max(dot(-v, n), 0.0), 5.0);
        // L'eau d'Oréa : jade sur le sable, vert-de-gris au large. Jamais noire.
        vec3 body = mix(vec3(0.52, 0.72, 0.66), vec3(0.16, 0.43, 0.46), smoothstep(0.0, 7.0, deep)); body = mix(body, vec3(0.075, 0.23, 0.30), smoothstep(5.0, 32.0, deep));
        body *= 0.16 + 0.84 * day; body *= 0.88 + 0.26 * texture2D(noise, vAt.xz * 0.0021 + time * 0.0006).a;
        vec3 r = reflect(v, n); r.y = abs(r.y); vec3 c = mix(body, skyAt(r), clamp(f, 0.0, 0.82));
        vec3 light = night > 0.5 ? normalize(vec3(-sunDir.x, max(0.25, -sunDir.y), -sunDir.z)) : sunDir; float g = max(dot(r, light), 0.0);
        c += (night > 0.5 ? vec3(0.55, 0.65, 0.85) : sunTint) * (pow(g, 240.0) * 0.9 * (1.0 - high) + pow(g, 28.0) * (0.10 + 0.12 * high)) * (0.25 + 0.75 * max(day, night));
        // Écume : trois lignes qui montent vers la plage, déchirées par le bruit.
        float torn = texture2D(noise, vAt.xz * 0.043 + time * 0.004).r, line = sin(deep * 3.4 + time * 0.85 + torn * 5.0);
        float foam = smoothstep(0.55, 0.95, line) * smoothstep(3.2, 0.1, deep) * smoothstep(0.30, 0.62, torn) + smoothstep(0.42, 0.02, deep) * (0.35 + 0.65 * torn);
        float crest = smoothstep(0.80, 0.95, texture2D(noise, vAt.xz * vec2(0.012, 0.019) + time * 0.006).r) * smoothstep(10.0, 30.0, deep) * 0.30 * smoothstep(1400.0, 200.0, far);
        c = mix(c, vec3(0.95, 0.97, 0.94) * (0.18 + 0.82 * day), clamp(foam + crest, 0.0, 0.92));
        float a = clamp(0.30 + 0.34 * deep + f * 0.5, 0.0, mix(0.97, 1.0, smoothstep(6.0, 14.0, deep))) * smoothstep(-0.10, 0.06, deep);
        gl_FragColor = vec4(withHaze(c, vAt), max(a, clamp(foam, 0.0, 0.9) * smoothstep(-0.1, 0.05, deep)));
      }` }));
    this.sea.frustumCulled = false; this.sea.renderOrder = 5;
    this.group.add(this.sea);
    const fresh = new THREE.ShaderMaterial({
      uniforms, transparent: true, toneMapped: false, depthWrite: false, side: THREE.DoubleSide, vertexShader: VERT, fragmentShader: `${HEAD}
      void main() {
        vec3 to = vAt - cameraPosition; float far = length(to); vec3 v = to / far; float speed = 0.35 + 1.5 * vSlope;
        vec2 q = vec2(vFlow.x * 1.3, vFlow.y * 0.11 - time * 0.16 * speed);
        float a1 = texture2D(noise, q).r, a2 = texture2D(noise, q * vec2(0.5, 0.45) + 0.37).b;
        vec3 n = normalize(vec3((a1 - 0.5) * 0.7, 1.0, (a2 - 0.5) * 0.7)); float f = 0.04 + 0.96 * pow(1.0 - max(dot(-v, n), 0.0), 5.0);
        vec3 body = mix(vec3(0.34, 0.54, 0.47), vec3(0.17, 0.36, 0.35), smoothstep(1.0, 0.2, abs(vFlow.x))) * (0.16 + 0.84 * day);
        vec3 r = reflect(v, n); r.y = abs(r.y); vec3 c = mix(body, skyAt(r), clamp(f, 0.0, 0.7));
        c += sunTint * pow(max(dot(r, sunDir), 0.0), 120.0) * 0.6 * day;
        float edge = smoothstep(0.62, 1.0, abs(vFlow.x)), white = smoothstep(0.16, 0.75, vSlope) * smoothstep(0.34, 0.66, a1 + 0.25 * vSlope) + edge * smoothstep(0.45, 0.7, a2) * 0.5;
        c = mix(c, vec3(0.93, 0.97, 0.95) * (0.2 + 0.8 * day), clamp(white, 0.0, 0.9));
        gl_FragColor = vec4(withHaze(c, vAt), clamp(0.66 + f * 0.3 + white * 0.3, 0.0, 0.95) * smoothstep(1.0, 0.86, abs(vFlow.x)));
      }` });
    for (const r of world.world.rivers) this.ribbon(r, fresh);
    for (const l of world.world.lakes) this.disc(l, fresh);
    void terrain;
  }
  rings() {
    // Anneaux serrés près de l'œil, larges à l'horizon.
    const pos = [0, 0, 0], idx = [], R = [6, 16, 40, 100, 240, 600, 1500, 4000, 12000], S = 48;
    R.forEach((r, k) => { for (let s = 0; s < S; s++) { const a = s / S * Math.PI * 2; pos.push(Math.cos(a) * r, 0, Math.sin(a) * r); } for (let s = 0; s < S; s++) { const t = (s + 1) % S, b = 1 + k * S; if (!k) idx.push(0, b + t, b + s); else { const c = b - S; idx.push(c + s, b + t, b + s, c + s, c + t, b + t); } } });
    const g = new THREE.BufferGeometry(), n = pos.length / 3;
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute("flow", new THREE.BufferAttribute(new Float32Array(n * 2), 2)); g.setAttribute("drop", new THREE.BufferAttribute(new Float32Array(n), 1));
    g.setIndex(idx);
    return g;
  }
  ribbon(r, material) {
    const n = r.length / 4;
    if (n < 2) return;
    const pos = [], flow = [], drop = [], idx = [];
    let along = 0;
    for (let i = 0; i < n; i++) {
      const p = i * 4, a = Math.max(0, i - 1) * 4, b = Math.min(n - 1, i + 1) * 4;
      let dx = r[b] - r[a], dy = r[b + 1] - r[a + 1]; const l = Math.hypot(dx, dy) || 1; dx /= l; dy /= l;
      if (i) along += Math.hypot(r[p] - r[p - 4], r[p + 1] - r[p - 3]);
      const w = r[p + 3] * 0.5 + 0.9, s = Math.min(1.4, Math.abs(r[a + 2] - r[b + 2]) / l);
      for (const side of [-1, 0, 1]) { pos.push(r[p] - dy * w * side, r[p + 2] + (side ? 0 : 0.04), r[p + 1] + dx * w * side); flow.push(side, along); drop.push(s); }
      if (i) for (let q = 0; q < 2; q++) { const c = i * 3 + q, d = c - 3; idx.push(d, c, d + 1, d + 1, c, c + 1); }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("flow", new THREE.Float32BufferAttribute(flow, 2)); g.setAttribute("drop", new THREE.Float32BufferAttribute(drop, 1));
    g.setIndex(idx);
    const m = new THREE.Mesh(g, material);
    m.renderOrder = 4;
    this.group.add(m);
  }
  disc(l, material) {
    const R = Math.sqrt(l.area_m2 / Math.PI) * 1.7, pos = [l.p[0], l.p[2], l.p[1]], flow = [0, 0], drop = [0], idx = [], S = 40;
    for (let s = 0; s < S; s++) { const a = s / S * Math.PI * 2; pos.push(l.p[0] + Math.cos(a) * R, l.p[2], l.p[1] + Math.sin(a) * R); flow.push(0.5, a * 6); drop.push(0); idx.push(0, 1 + (s + 1) % S, 1 + s); }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("flow", new THREE.Float32BufferAttribute(flow, 2)); g.setAttribute("drop", new THREE.Float32BufferAttribute(drop, 1));
    g.setIndex(idx);
    const m = new THREE.Mesh(g, material);
    m.renderOrder = 4;
    this.group.add(m);
  }
  update(eye) { this.sea.position.set(eye.x, shared.tide.value, eye.z); }
  dispose() { this.scene.remove(this.group); this.group.traverse(o => { o.geometry?.dispose(); }); this.bed.dispose(); }
}
