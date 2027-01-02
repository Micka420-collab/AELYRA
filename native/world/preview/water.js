// La mer et sa marée, les rivières, les lacs et les chutes.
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
    const N = 1009, half = new Uint16Array(N * N), g = world.bed;  // sous un surplomb, l'eau voit la nappe du dessous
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
    // Une chute : le dessin est rangé par instant de départ du bord, donc il s'étire en prenant de la vitesse, comme l'eau.
    const veil = new THREE.ShaderMaterial({
      uniforms: { ...shared }, transparent: true, toneMapped: false, depthWrite: false, side: THREE.DoubleSide,
      vertexShader: `attribute vec4 fall; attribute vec2 veil; varying vec3 vAt; varying vec4 vFall; varying vec2 vVeil;
        void main() { vFall = fall; vVeil = veil; vec4 w = modelMatrix * vec4(position, 1.0); vAt = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: `varying vec3 vAt; varying vec4 vFall; varying vec2 vVeil; uniform float time, night, tide, day; uniform sampler2D noise; uniform vec3 skyTop, sunTint;\n${HAZE}
      void main() {
        float x = vFall.x, u = vFall.y + 31.7 * vVeil.x + vVeil.y, since = vFall.z - time, t = vFall.w;
        float strand = texture2D(noise, vec2(since * 0.041, u * 0.0151)).b, thread = texture2D(noise, vec2(since * 0.097 + 0.31, u * 0.0433)).b, clump = texture2D(noise, vec2(u * 0.0193, since * 0.171)).a, spray = texture2D(noise, vec2(u * 0.113, since * 0.41)).r;
        float body = 0.46 * strand + 0.30 * thread + 0.24 * clump + 0.16 * (spray - 0.5);
        // Une nappe au bord, des mèches plus bas ; chaque voile est plus déchiré que celui qu'il couvre.
        float open = mix(0.24, 0.40, smoothstep(0.02, 0.65, t)) + 0.085 * vVeil.x + 0.34 * pow(abs(x), 4.0);
        float a = smoothstep(open, open + 0.20, body) * smoothstep(1.0, 0.90, abs(x)) * smoothstep(1.0, 0.86, t + 0.10 * (1.0 - spray));
        float bright = smoothstep(0.34, 0.68, body + 0.20 * t - 0.05 * vVeil.x);
        vec3 c = mix(vec3(0.33, 0.52, 0.53), vec3(0.78, 0.91, 0.90), bright) * (0.18 + 0.82 * day);
        vec3 to = normalize(vAt - cameraPosition); c += sunTint * day * (0.10 * bright + 0.45 * pow(max(dot(to, sunDir), 0.0), 6.0) * (1.0 - 0.5 * a));
        gl_FragColor = vec4(withHaze(c, vAt), a * (0.93 - 0.16 * vVeil.x));
      }` });
    // La brume qui monte au pied d'une chute : des bouffées tournées vers l'œil, sans bord net.
    const puff = new THREE.ShaderMaterial({
      uniforms: { ...shared }, transparent: true, toneMapped: false, depthWrite: false,
      vertexShader: `attribute vec4 at, way; varying vec3 vAt; varying vec2 vUvw; varying float vLife, vSeed; uniform float time, wind;
        void main() {
          float life = fract(way.w + time / (9.0 + 6.0 * way.z)), grow = at.w * (0.55 + 0.75 * life); vLife = life; vSeed = way.w; vUvw = position.xy;
          vec3 c = at.xyz + vec3(way.x, 0.0, way.y) * (1.0 + 2.2 * life) * at.w * 0.5 + vec3(0.8 * wind, 1.0, 0.5 * wind) * life * at.w * 0.85;
          vec3 right = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]), up = vec3(0.0, 1.0, 0.0);
          vAt = c + (right * position.x + up * (position.y + 0.55)) * grow; gl_Position = projectionMatrix * viewMatrix * vec4(vAt, 1.0);
        }`,
      fragmentShader: `varying vec3 vAt; varying vec2 vUvw; varying float vLife, vSeed; uniform float time, night, day; uniform sampler2D noise; uniform vec3 skyTop, sunTint;\n${HAZE}
      void main() {
        float r = length(vUvw), n = texture2D(noise, vUvw * 0.055 + vSeed * 7.0 + time * 0.0035).a, m = texture2D(noise, vUvw * 0.16 + vSeed * 3.0 - time * 0.006).r;
        float a = smoothstep(1.0, 0.15, r + 0.55 * (n - 0.5) + 0.28 * (m - 0.5)) * smoothstep(0.0, 0.18, vLife) * smoothstep(1.0, 0.45, vLife) * smoothstep(-1.0, -0.35, vUvw.y);
        vec3 c = mix(vec3(0.62, 0.76, 0.77), vec3(0.90, 0.95, 0.94), n) * (0.18 + 0.82 * day), to = normalize(vAt - cameraPosition); c += sunTint * day * 0.35 * pow(max(dot(to, sunDir), 0.0), 6.0);
        gl_FragColor = vec4(withHaze(c, vAt), a * 0.24);
      }` });
    for (const r of world.world.rivers) this.ribbon(r, fresh);
    for (const l of world.world.lakes) this.disc(l, fresh);
    for (const f of world.world.falls) this.fall(f, veil);
    this.springs(world.world.falls, puff);
    void terrain;
  }
  // Trois voiles d'eau l'un devant l'autre, qui suivent la courbe calculée par le générateur : du bord jusqu'au pied.
  fall(f, material) {
    const P = f.path, COLS = 26, pos = [], fall = [], veil = [], idx = [], [dx, dy] = f.dir, top = P[0][2], drop = Math.max(1, top - f.foot);
    // Un rang avant le bord : l'eau du ruisseau y arrive à plat.
    const line = [[P[0][0] - dx * 2.6, P[0][1] - dy * 2.6, P[0][2] + 0.05], ...P];
    for (let k = 0; k < 3; k++) {
      const from = pos.length / 3;
      line.forEach(([px, py, pz], j) => {
        const t = Math.max(0, (top - pz) / drop), since = j ? Math.sqrt(2 * Math.max(0, top - pz) / 9.81) + 0.02 * j : -0.8;
        for (let i = 0; i <= COLS; i++) {
          const x = i / COLS * 2 - 1, half = f.width / 2 * (0.94 + 0.16 * t + 0.05 * k), across = x * half, lump = Math.sin(across * 0.55 + 1.7 * k + f.width) * 0.6 + Math.sin(across * 1.31 + 4.0 * k) * 0.35;
          const out = j ? 0.25 + 0.9 * k * (0.4 + t) + (lump - 0.10 * half * x * x) * Math.min(1, 0.25 + 3 * t) : 0;
          pos.push(px + dx * out - dy * across, pz + (j < 2 ? 0.10 * k : 0), py + dy * out + dx * across); fall.push(x, across, since, t); veil.push(k, f.width * 3.7);
        }
        if (j) for (let i = 0; i < COLS; i++) { const c = from + j * (COLS + 1) + i, d = c - COLS - 1; idx.push(d, c, d + 1, d + 1, c, c + 1); }
      });
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("fall", new THREE.Float32BufferAttribute(fall, 4)); g.setAttribute("veil", new THREE.Float32BufferAttribute(veil, 2)); g.setIndex(idx);
    const m = new THREE.Mesh(g, material);
    m.renderOrder = 6;
    this.group.add(m);
  }
  springs(falls, material) {
    const at = [], way = [], g = new THREE.InstancedBufferGeometry();
    for (const f of falls) {
      const [x, y, z] = f.path[f.path.length - 1], n = 14 + Math.round(f.width * 0.5), size = Math.min(26, 5 + (f.top[2] - f.foot) * 0.13 + f.width * 0.12);
      for (let i = 0; i < n; i++) { const a = i * 2.399963, r = Math.sqrt((i + 0.5) / n); at.push(x - f.dir[1] * Math.cos(a) * r * f.width * 0.55 + f.dir[0] * size * 0.25, z, y + f.dir[0] * Math.cos(a) * r * f.width * 0.55 + f.dir[1] * size * 0.25, size * (0.6 + 0.5 * ((i * 0.618) % 1))); way.push(Math.cos(a) * r, Math.sin(a) * r, (i * 0.754877) % 1, (i * 0.569841) % 1); }
    }
    g.setAttribute("position", new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); g.setIndex([0, 1, 2, 0, 2, 3]);
    g.setAttribute("at", new THREE.InstancedBufferAttribute(Float32Array.from(at), 4)); g.setAttribute("way", new THREE.InstancedBufferAttribute(Float32Array.from(way), 4)); g.instanceCount = at.length / 4;
    const m = new THREE.Mesh(g, material);
    m.frustumCulled = false; m.renderOrder = 7;
    this.group.add(m);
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
