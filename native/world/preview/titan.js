// La peau d'Oréa : une vraie maille fermée pour la tête, le cou, les épaules et le rebord de la carapace. Puis ses yeux et ses mousses.
import * as THREE from "three";
import { dress, shared } from "./look.js";
import { groundMaterial, tintAt } from "./terrain.js";

const CELL = 260;  // côté d'un morceau de peau : hors de la vue, il ne coûte rien

// Le cuir : de grands écussons, des rides, des croûtes de minéral turquoise et de la mousse là où l'eau s'arrête.
const HIDE = {
  vertexPars: " attribute vec4 skinA, skinB; varying vec4 vHide, vKind;",
  vertex: " vHide = skinA; vKind = skinB;",
  fragmentPars: "varying vec4 vHide, vKind; float gHide = 0.0, gMoss = 0.0, gMineral = 0.0, gFold = 0.0;",
  color: `
      gHide = (1.0 - smoothstep(0.35, 0.65, vKind.y)) * (1.0 - vKind.w);
      if (gHide > 0.01) {
        vec4 plate = tri(0.0068), scale = tri(0.0215), crackle = tri(0.071), blot = tri(0.0019);
        float seam = smoothstep(0.0, 0.055, plate.g), line = smoothstep(0.0, 0.085, scale.g), hair = smoothstep(0.0, 0.10, crackle.g), horn = vHide.x;
        float dome = smoothstep(0.0, 0.62, plate.g), old = clamp(blot.a * 0.62 + mid.a * 0.38, 0.0, 1.0);
        vec3 skin = mix(vec3(0.235, 0.182, 0.118), vec3(0.460, 0.362, 0.236), smoothstep(0.30, 0.66, old));
        skin = mix(skin, vec3(0.520, 0.440, 0.318), 0.45 * dome * smoothstep(0.42, 0.62, mid.r + 0.2 * dome));
        skin = mix(skin, vec3(0.330, 0.268, 0.190) * (0.82 + 0.5 * streak), horn * 0.75);
        float fold = clamp(vHide.w, 0.0, 1.0); gFold = fold;
        skin *= (0.42 + 0.58 * seam) * (0.66 + 0.34 * line) * mix(1.0, 0.72 + 0.28 * hair, near) * (0.80 + 0.36 * g1) * (1.0 - 0.55 * fold);
        skin *= 0.88 + 0.24 * streak;
        // Le minéral remplit les écussons par le centre et laisse les coutures à nu.
        float ore = vHide.y * smoothstep(0.02, 0.20, plate.g) * smoothstep(0.30, 0.62, vHide.y * 0.55 + 0.45 * scale.a + 0.25 * (crackle.r - 0.5)); gMineral = ore;
        vec3 jade = mix(vec3(0.075, 0.205, 0.205), vec3(0.215, 0.440, 0.405), smoothstep(0.30, 0.75, scale.r * 0.6 + g1 * 0.4)); jade = mix(jade, vec3(0.36, 0.40, 0.30), 0.55 * smoothstep(0.50, 0.75, crackle.a));
        skin = mix(skin, jade * (0.62 + 0.38 * line), 0.82 * ore);
        // La mousse prend les replis et le dessus, avec un bord déchiré.
        float wet = vHide.z + 0.16 * (mid.a - 0.5) + 0.30 * (scale.r - 0.5) + 0.12 * fold; gMoss = smoothstep(0.40, 0.62, wet);
        float tuft = mix(0.5, texture2D(noise, vAt.xz * 0.19 + vAt.y * 0.11).r, 1.0 - sky), gilt = smoothstep(0.36, 0.66, far.a * 0.4 + mid.r * 0.6);
        vec3 moss = mix(vec3(0.070, 0.098, 0.030), vec3(0.290, 0.235, 0.060), gilt) * (0.42 + 1.10 * tuft);
        skin = mix(skin, moss, gMoss * 0.96);
        diffuseColor.rgb = mix(diffuseColor.rgb, skin, gHide);
        gRough = mix(gRough, 0.35 * near, gHide); gPlate *= 1.0 - gHide;
      }`,
  dent: `
      if (gHide > 0.01) {
        float bare_ = 1.0 - 0.75 * gMoss;
        dip += gHide * bare_ * (dent(wn, 0.0068, vec2(0.0, 0.95)) + dent(wn, 0.0215, vec2(0.25, 0.70)) + dent(wn, 0.071, vec2(0.30, 0.55) * (1.0 - 0.65 * smoothstep(150.0, 900.0, distance(vAt, cameraPosition)))));
        dip += gHide * gMoss * dent(wn, 0.052, vec2(1.1, 0.0));
      }`,
  ao: "reflectedLight.indirectDiffuse *= mix(1.0, 0.22 + 0.78 * vKind.z, 1.0 - vKind.w); reflectedLight.directDiffuse *= mix(1.0, 0.55 + 0.45 * vKind.z, 1.0 - vKind.w);",
};

// Une chevelure de mousse : des fibres serrées, inégales, qui s'écartent en tombant. x : présence, y : nuance.
const MANE = `
  vec2 mane(vec2 s, float seed) {
    vec2 best = vec2(0.0, 0.5); float t = s.y;
    for (int i = 0; i < 11; i++) {
      float k = float(i), h = fract(sin(k * 12.9898 + seed * 78.233) * 43758.5453), l = 0.30 + 0.70 * h * h + 0.12 * step(0.8, h), c = (k + 0.5) / 11.0 + 0.055 * t * sin(t * (5.0 + 4.0 * h) + k * 1.9 + seed * 6.0);
      float w = (0.078 - 0.050 * t / l) * (0.7 + 0.6 * fract(h * 7.0)) * (0.80 + 0.35 * sin(t * 60.0 * (0.6 + h) + k)), hit = smoothstep(w, w * 0.35, abs(s.x - c)) * step(t, l);
      if (hit > best.x) best = vec2(hit, fract(h * 13.0));
    }
    return best;
  }`;

export class Titan {
  constructor(scene, link, terrain, quality) {
    this.scene = scene; this.link = link; this.terrain = terrain; this.q = quality;
    this.group = new THREE.Group(); scene.add(this.group);
    this.next = 45; this.lid = { value: 0 };
  }
  async load() {
    const m = await this.link.ask("hull", { cell: this.q.skin });
    if (this.dead || !m.n) return;
    this.mesh(m); this.eyes(m.eyes); this.beards(m.beards, m.k);
  }
  mesh({ n, geometry: G, matter: M, idx }) {
    const T = this.terrain, pos = new Float32Array(n * 3), nrm = new Int8Array(n * 4), a = new Uint8Array(n * 4), b = new Uint8Array(n * 4), skinA = new Uint8Array(n * 4), skinB = new Uint8Array(n * 4), tint = new Uint8Array(n * 12);
    for (let i = 0; i < n; i++) {
      const g = i * 10, s = i * 16;
      pos[i * 3] = G[g]; pos[i * 3 + 1] = G[g + 2]; pos[i * 3 + 2] = G[g + 1];
      nrm[i * 4] = G[g + 3] * 127; nrm[i * 4 + 1] = G[g + 5] * 127; nrm[i * 4 + 2] = G[g + 4] * 127;
      for (let q = 0; q < 4; q++) { a[i * 4 + q] = M[s + q]; b[i * 4 + q] = M[s + 4 + q]; skinA[i * 4 + q] = Math.max(0, Math.min(255, G[g + 6 + q] * 255)); skinB[i * 4 + q] = M[s + 9 + q]; }
      tintAt(T.palette, T.zones, G[g], G[g + 1], 9, tint, i);
    }
    const t = new THREE.InterleavedBuffer(tint, 12), shareds = { position: new THREE.BufferAttribute(pos, 3), normal: new THREE.InterleavedBufferAttribute(new THREE.InterleavedBuffer(nrm, 4), 3, 0, true), matterA: new THREE.BufferAttribute(a, 4, true), matterB: new THREE.BufferAttribute(b, 4, true), skinA: new THREE.BufferAttribute(skinA, 4, true), skinB: new THREE.BufferAttribute(skinB, 4, true) };
    ["tintGrass", "tintEarth", "tintRock", "tintSand"].forEach((name, q) => { shareds[name] = new THREE.InterleavedBufferAttribute(t, 3, q * 3, true); });
    // Des morceaux de la même maille : chacun a sa boîte, tous partagent leurs sommets.
    const parts = new Map();
    for (let i = 0; i < idx.length; i += 3) {
      const p = idx[i] * 3, k = Math.floor(pos[p] / CELL) * 64 + Math.floor(pos[p + 2] / CELL);
      let l = parts.get(k); if (!l) parts.set(k, l = []);
      l.push(idx[i], idx[i + 2], idx[i + 1]);
    }
    this.material = groundMaterial(this.q, { skin: HIDE });
    this.skins = [];
    for (const l of parts.values()) {
      const g = new THREE.BufferGeometry(), box = new THREE.Box3(), v = new THREE.Vector3();
      for (const [name, at] of Object.entries(shareds)) g.setAttribute(name, at);
      for (const i of l) box.expandByPoint(v.fromArray(pos, i * 3));
      g.setIndex(new THREE.BufferAttribute(Uint32Array.from(l), 1)); g.boundingBox = box; g.boundingSphere = box.getBoundingSphere(new THREE.Sphere());
      const mesh = new THREE.Mesh(g, this.material); mesh.receiveShadow = true; mesh.castShadow = true; mesh.matrixAutoUpdate = false; this.group.add(mesh); this.skins.push(mesh);
    }
    this.count = idx.length / 3;
  }
  // L'œil : iris d'ambre strié, pupille ronde, reflet mouillé. La paupière le ferme parfois, lentement.
  eyes(E) {
    const m = dress(new THREE.MeshStandardMaterial({ roughness: 0.16, metalness: 0 }), {
      key: "eye", uniforms: { lid: this.lid }, vertexPars: "varying vec3 vEye;", vertex: "vEye = position;", fragmentPars: "varying vec3 vEye; uniform float lid; float gLid = 0.0;",
      color: `vec3 e = normalize(vEye); float off = acos(clamp(e.x, -1.0, 1.0)), turn = atan(e.y, e.z), iris = 0.46, pupil = 0.185;
        vec4 fibre = texture2D(noise, vec2(turn * 0.95, off * 0.55)), wide = texture2D(noise, vec2(turn * 0.32 + 0.2, off * 0.22));
        vec3 amber = mix(vec3(0.62, 0.20, 0.018), vec3(1.0, 0.60, 0.085), smoothstep(0.25, 0.75, fibre.b * 0.55 + fibre.r * 0.45)); amber = mix(amber, vec3(0.98, 0.78, 0.22), smoothstep(pupil + 0.14, pupil + 0.02, off) * 0.65);
        amber *= mix(1.0, 0.22, smoothstep(iris * 0.80, iris, off)) * (0.75 + 0.5 * wide.a);
        vec3 c = mix(vec3(0.004), amber, smoothstep(pupil * 0.93, pupil * 1.04, off)); c = mix(c, vec3(0.050, 0.036, 0.022) * (0.6 + 0.8 * wide.r), smoothstep(iris, iris * 1.06, off));
        // Paupières : deux voiles de peau ridée qui se rejoignent un peu sous le milieu.
        float up = e.y + 0.10, gap = 0.62 * (1.0 - lid), shut = smoothstep(gap - 0.02, gap + 0.02, abs(up)); gLid = shut;
        c = mix(c, vec3(0.30, 0.235, 0.155) * (0.55 + 0.7 * texture2D(noise, vec2(turn * 0.4, e.y * 2.2)).b), shut);
        diffuseColor.rgb = c;`,
      emissive: "roughnessFactor = mix(roughnessFactor, 0.9, gLid); totalEmissiveRadiance += diffuseColor.rgb * (1.0 - gLid) * (0.16 + 0.10 * night);" });
    this.eye = m; const ball = new THREE.SphereGeometry(1, 48, 32), basis = new THREE.Matrix4();
    for (let o = 0; o < E.length; o += 10) {
      const x = new THREE.Vector3(E[o + 3], E[o + 5], E[o + 4]).normalize(), z = new THREE.Vector3().crossVectors(x, new THREE.Vector3(E[o + 6], E[o + 8], E[o + 7])).normalize(), y = new THREE.Vector3().crossVectors(z, x);
      const mesh = new THREE.Mesh(ball, m); mesh.quaternion.setFromRotationMatrix(basis.makeBasis(x, y, z)); mesh.position.set(E[o], E[o + 2], E[o + 1]); mesh.scale.setScalar(E[o + 9]); mesh.receiveShadow = true;
      this.group.add(mesh);
    }
  }
  beards(B, count) {
    if (!count) return;
    const rows = 7, pos = [], idx = [], g = new THREE.InstancedBufferGeometry();
    // Deux rubans par barbe, l'un derrière l'autre et décalé : le bord n'est jamais un trait.
    for (let r = 0; r < 2; r++) for (let j = 0; j <= rows; j++) for (const x of [0, 1]) { const k = pos.length / 3; pos.push(x, j / rows, r); if (j && x) idx.push(k - 3, k - 1, k - 2, k - 2, k - 1, k); }
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("normal", new THREE.Float32BufferAttribute(pos.map((_, i) => i % 3 === 1 ? 1 : 0), 3)); g.setIndex(idx);
    const at = new Float32Array(count * 4), way = new Float32Array(count * 4);
    for (let i = 0; i < count; i++) { const o = i * 7; at.set([B[o], B[o + 2], B[o + 1], B[o + 5]], i * 4); way.set([B[o + 3], B[o + 4], B[o + 6], (i * 0.61803) % 1], i * 4); }
    g.setAttribute("at", new THREE.InstancedBufferAttribute(at, 4)); g.setAttribute("way", new THREE.InstancedBufferAttribute(way, 4)); g.instanceCount = count;
    const m = this.moss = dress(new THREE.MeshLambertMaterial({ side: THREE.DoubleSide, alphaTest: 0.30, alphaToCoverage: true }), {
      key: "mane", vertexPars: "attribute vec4 at, way; varying vec3 vMane; varying float vWho;",
      normal: "objectNormal = normalize(vec3(way.x, 0.55, way.y));",
      vertex: `float down = position.y, turn = position.z; vec2 across = vec2(-way.y, way.x); float w = way.z * (1.0 + 0.5 * turn) * (1.0 - 0.30 * down), l = at.w * (1.0 - 0.24 * turn);
        float air = sin(time * 0.55 + at.x * 0.05 + at.z * 0.04) + 0.45 * sin(time * 1.3 + at.x * 0.11 + turn * 2.0);
        transformed = at.xyz + vec3(across.x, 0.0, across.y) * (position.x - 0.5 + 0.3 * turn * (way.w - 0.5)) * w + vec3(way.x, 0.0, way.y) * (0.35 + 0.10 * way.z * (1.0 - turn) + 0.6 * sin(min(1.0, down * 4.0) * 1.57)) + vec3(0.8, 0.0, 0.5) * wind * air * down * down * at.w * 0.022;
        transformed.y += 0.6 - down * l; vMane = vec3(position.x, down, way.w + turn * 0.37); vWho = way.w;`,
      fragmentPars: "varying vec3 vMane; varying float vWho; uniform vec3 sunTint;" + MANE,
      color: `vec2 b = mane(vMane.xy, vMane.z); vec3 tone = mix(vec3(0.072, 0.092, 0.026), vec3(0.330, 0.270, 0.070), clamp(b.y * 0.8 + 0.35 * (vWho - 0.5), 0.0, 1.0)); diffuseColor = vec4(tone * (1.15 - 0.55 * vMane.y), b.x);`,
      emissive: "normal = normalize(vNormal); vec3 gaze = normalize(vHaze - cameraPosition); totalEmissiveRadiance += diffuseColor.rgb * sunTint * (0.05 + 0.55 * pow(max(dot(gaze, sunDir), 0.0), 3.0)) * day;" });
    const mesh = new THREE.Mesh(g, m); mesh.frustumCulled = false; mesh.receiveShadow = true; this.group.add(mesh); this.hair = mesh;
  }
  // Un battement de paupière de temps en temps : elle dort debout, elle ne dort jamais tout à fait.
  update(dt) {
    this.next -= dt;
    if (this.next < 0) this.next = 40 + 30 * Math.random();
    const t = this.next < 3.2 ? 1 - Math.abs(this.next - 1.6) / 1.6 : 0; this.lid.value = t * t * (3 - 2 * t);
  }
  dispose() { this.dead = true; this.scene.remove(this.group); this.group.traverse(o => o.geometry?.dispose()); this.material?.dispose(); this.eye?.dispose(); this.moss?.dispose(); }
}
