// Ciel, soleil, lune, nuages, étoiles, et l'atmosphère propre à chaque zone.
import * as THREE from "./lib/three.module.min.js";
import { shared } from "./look.js";

const raw = h => new THREE.Color().setRGB(parseInt(h.slice(1, 3), 16) / 255, parseInt(h.slice(3, 5), 16) / 255, parseInt(h.slice(5, 7), 16) / 255);
const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

export class Sky {
  constructor(scene, biomes, shadowSize) {
    this.moods = new Map(biomes.map(b => [b.id, { fog: raw(b.fog), sky: raw(b.sky), light: raw(b.light), haze: b.haze }]));
    this.now = { fog: raw("#cfdcdc"), sky: raw("#6fa3b8"), light: raw("#ffe6c0"), haze: 0.55 };
    this.sun = new THREE.DirectionalLight(0xffffff, 3);
    this.sun.castShadow = shadowSize > 0;
    if (shadowSize) {
      this.sun.shadow.mapSize.set(shadowSize, shadowSize);
      const c = this.sun.shadow.camera;
      this.reach = shadowSize > 1500 ? 85 : 60;
      c.left = c.bottom = -this.reach; c.right = c.top = this.reach; c.near = 1; c.far = 420;
      this.sun.shadow.bias = -0.0006; this.sun.shadow.normalBias = 0.35;
    }
    this.fill = new THREE.HemisphereLight(0xffffff, 0x887766, 1.5);
    scene.add(this.sun, this.sun.target, this.fill);
    scene.fog = new THREE.Fog(0xffffff, 1, 2);  // active seulement nos propres formules de brume
    this.uniforms = { ...shared, cover: { value: 0.5 } };
    this.dome = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 32), new THREE.ShaderMaterial({
      side: THREE.BackSide, depthWrite: false, depthTest: false, fog: false, toneMapped: false, uniforms: this.uniforms,
      vertexShader: "varying vec3 vDir; void main() { vDir = position; vec4 p = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.0); gl_Position = p.xyww; }",
      fragmentShader: `
        varying vec3 vDir; uniform vec3 haze, hazeSun, skyTop, sunDir, sunTint; uniform float time, night, cover, day; uniform sampler2D noise;
        float hash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
        void main() {
          vec3 d = normalize(vDir); float h = max(d.y, 0.0), s = max(dot(d, sunDir), 0.0);
          vec3 c = mix(haze, skyTop, 1.0 - pow(1.0 - h, 3.1));
          c = mix(c, hazeSun, pow(s, 6.0) * 0.75 * pow(1.0 - h, 2.0));
          c += sunTint * day * (pow(s, 48.0) * 0.16 + smoothstep(0.99955, 0.99985, s) * 1.3);
          // Nuages : une nappe ronde éclairée par le soleil, et un voile très haut.
          vec2 p = d.xz / (h + 0.15), drift = vec2(time * 0.00042, time * 0.00018);
          p += 1.5 * (texture2D(noise, p * 0.043 + drift).ar - 0.5);
          float big = texture2D(noise, p * 0.019 + drift).a, mids = texture2D(noise, p * 0.071 + drift * 2.6).a, puff = texture2D(noise, p * 0.19 - drift * 3.0).r, w = big * 0.56 + mids * 0.26 + puff * 0.18;
          float low = 0.605 - 0.17 * cover, body = smoothstep(low, low + 0.050, w) * smoothstep(0.02, 0.15, h);
          vec2 q = p + sunDir.xz * 0.8; float sunward = texture2D(noise, q * 0.019 + drift).a * 0.56 + texture2D(noise, q * 0.071 + drift * 2.6).a * 0.26 + puff * 0.18;
          float thick = smoothstep(low, low + 0.22, w), shade = clamp(0.42 + (sunward - w) * 5.0, 0.0, 1.0);
          vec3 bright = mix(vec3(1.0, 0.995, 0.98), sunTint, 0.18) * (0.16 + 0.86 * day), under = mix(haze, skyTop, 0.50) * 0.90;
          vec3 cloud = mix(bright, under, clamp(shade * 0.72 + (thick - 0.5) * 0.30, 0.0, 1.0)); cloud = mix(cloud, hazeSun, 0.35 * pow(s, 5.0));
          cloud = mix(cloud, vec3(0.105, 0.135, 0.195), night * 0.85);
          float veil = texture2D(noise, d.xz / (h + 0.35) * vec2(0.05, 0.012) + time * 0.0002).b;
          c = mix(c, mix(haze, vec3(1.0), 0.55), smoothstep(0.50, 0.92, veil) * 0.34 * (1.0 - night) * smoothstep(0.08, 0.45, h));
          c = mix(c, cloud, body * (0.62 + 0.36 * thick));
          if (night > 0.01) {
            vec3 q = floor(d * 190.0); float n = hash(q), tw = 0.7 + 0.3 * sin(time * 2.0 + n * 90.0);
            vec3 f = fract(d * 190.0) - 0.5;
            c += vec3(0.85, 0.92, 1.0) * smoothstep(0.9965, 1.0, n) * smoothstep(0.42, 0.05, length(f)) * tw * night * smoothstep(0.02, 0.25, h) * (1.0 - body);
            float m = max(dot(d, normalize(vec3(-sunDir.x, max(0.25, -sunDir.y), -sunDir.z))), 0.0);
            c += vec3(0.80, 0.88, 1.0) * night * (smoothstep(0.99935, 0.9996, m) * 0.9 + pow(m, 90.0) * 0.12);
          }
          gl_FragColor = vec4(c, 1.0);
        }`,
    }));
    this.dome.frustumCulled = false; this.dome.renderOrder = -10;
    scene.add(this.dome);
    this.tmp = new THREE.Color();
  }
  // hour : de 0 à 24. `mix` : vitesse du fondu vers l'atmosphère de la zone.
  update(hour, biome, eye, focus, dt, cloud = 0.5) {
    const m = this.moods.get(biome) || this.moods.get("molt"), n = this.now, k = dt >= 1e3 ? 1 : 1 - Math.exp(-dt * 0.9);
    n.fog.lerp(m.fog, k); n.sky.lerp(m.sky, k); n.light.lerp(m.light, k); n.haze += (m.haze - n.haze) * k;
    const a = (hour - 6) / 12 * Math.PI, high = Math.sin(a), dir = shared.sunDir.value;
    dir.set(Math.cos(a) * 0.86, high * 0.92 + 0.02, -0.46 + 0.22 * Math.cos(a)).normalize();
    const day = smooth(-0.10, 0.22, high), gold = day * (1 - smooth(0.12, 0.62, high)), night = 1 - smooth(-0.22, 0.05, high);
    shared.night.value = night; shared.day.value = day;
    const set = (c, r, g, b) => c.setRGB(r, g, b);
    // Couleurs d'affichage (déjà en sRGB) pour le ciel et la brume.
    const fog = shared.haze.value.copy(n.fog); fog.multiplyScalar(0.10 + 0.90 * day); fog.lerp(set(this.tmp, 0.96, 0.66, 0.46), gold * 0.42); fog.lerp(set(this.tmp, 0.120, 0.160, 0.235), night * 0.86);
    const top = shared.skyTop.value.copy(n.sky); top.lerp(set(this.tmp, 0.20, 0.47, 0.76), 0.55); top.multiplyScalar(0.08 + 0.92 * day); top.lerp(set(this.tmp, 0.42, 0.42, 0.60), gold * 0.35); top.lerp(set(this.tmp, 0.030, 0.048, 0.105), night * 0.9);
    shared.hazeSun.value.copy(n.light).lerp(set(this.tmp, 1.0, 0.60, 0.30), gold * 0.8).multiplyScalar(0.12 + 0.88 * day).lerp(set(this.tmp, 0.10, 0.13, 0.20), night);
    shared.sunTint.value.copy(n.light).lerp(set(this.tmp, 1.0, 0.62, 0.34), gold * 0.75);
    shared.hazeAmount.value.set((0.00010 + 0.00034 * n.haze) * (1 + 0.5 * gold), 0.0052);
    this.uniforms.cover.value = cloud;
    // Lumières de la scène, en linéaire.
    const lin = c => { c.r = Math.pow(c.r, 2.2); c.g = Math.pow(c.g, 2.2); c.b = Math.pow(c.b, 2.2); return c; };
    if (night > 0.5) { this.sun.color.setRGB(0.42, 0.56, 0.95); this.sun.intensity = 1.55 * smooth(0.5, 0.95, night); }
    else { this.sun.color.copy(lin(this.tmp.copy(shared.sunTint.value))); this.sun.intensity = 3.1 * day; }
    this.fill.color.copy(lin(this.tmp.copy(top).lerp(fog, 0.45))); this.fill.color.lerp(this.tmp.setRGB(1, 1, 1), 0.25);
    this.fill.groundColor.setRGB(0.36, 0.31, 0.24).lerp(this.tmp.setRGB(0.10, 0.12, 0.17), night); this.fill.color.lerp(this.tmp.setRGB(0.20, 0.29, 0.46), night);
    this.fill.intensity = 1.22 * day + 0.45 * gold + 1.55 * night + 0.22;
    const from = night > 0.5 ? this.tmpDir || (this.tmpDir = new THREE.Vector3()) : dir;
    if (night > 0.5) from.set(-dir.x, Math.max(0.25, -dir.y), -dir.z).normalize();
    // L'ombre suit le visiteur par pas d'un texel : elle ne tremble pas.
    const step = this.reach ? 2 * this.reach / this.sun.shadow.mapSize.x * 8 : 1;
    this.sun.target.position.set(Math.round(focus.x / step) * step, Math.round(focus.y / step) * step, Math.round(focus.z / step) * step);
    this.sun.position.copy(this.sun.target.position).addScaledVector(from, 200);
    this.dome.position.copy(eye);
  }
}
