// Lumière, brume, bruit et matières partagés par toute la scène.
import * as THREE from "three";

export const shared = {
  time: { value: 0 }, wind: { value: 1 }, tide: { value: 0.2 },
  sunDir: { value: new THREE.Vector3(0.5, 0.6, 0.3).normalize() }, sunTint: { value: new THREE.Color(1, 0.9, 0.7) },
  haze: { value: new THREE.Color(0.8, 0.85, 0.85) }, hazeSun: { value: new THREE.Color(1, 0.88, 0.66) }, hazeAmount: { value: new THREE.Vector2(0.00055, 0.006) },
  skyTop: { value: new THREE.Color(0.4, 0.6, 0.75) }, night: { value: 0 }, noise: { value: null }, relief: { value: null }, paving: { value: null }, litterMap: { value: null }, leafTile: { value: null }, litter: { value: new THREE.Vector2(0.3, 0.7) }, season: { value: 1 }, dryness: { value: 0 }, day: { value: 1 },
};

// Brume : plus dense en bas, dorée vers le soleil. Elle remplace celle de three.js dans toutes les matières.
THREE.ShaderChunk.fog_pars_vertex = "#ifdef USE_FOG\n varying vec3 vHaze;\n#endif";
THREE.ShaderChunk.fog_vertex = `#ifdef USE_FOG
 vec4 hazeAt = vec4(transformed, 1.0);
 #ifdef USE_INSTANCING
  hazeAt = instanceMatrix * hazeAt;
 #endif
 vHaze = (modelMatrix * hazeAt).xyz;
#endif`;
const HAZE = `
uniform vec3 haze, hazeSun, sunDir; uniform vec2 hazeAmount;
vec3 withHaze(vec3 color, vec3 at) {
  vec3 to = at - cameraPosition; float d = length(to); vec3 dir = to / max(d, 0.001);
  float low = exp(-max(0.0, mix(cameraPosition.y, at.y, 0.6)) * hazeAmount.y);
  float f = 1.0 - exp(-d * hazeAmount.x * (0.25 + 1.6 * low));
  float s = pow(max(dot(dir, sunDir), 0.0), 6.0);
  return mix(color, mix(haze, hazeSun, s * 0.75), clamp(f, 0.0, 0.985));
}`;
THREE.ShaderChunk.fog_pars_fragment = `#ifdef USE_FOG\n varying vec3 vHaze;\n${HAZE}\n#endif`;
THREE.ShaderChunk.fog_fragment = "#ifdef USE_FOG\n gl_FragColor.rgb = withHaze(gl_FragColor.rgb, vHaze);\n#endif";
export { HAZE };

// Donne à une matière les réglages partagés et, au besoin, du code à elle.
export function dress(material, { uniforms = {}, vertexPars = "", vertex = "", normal = "", fragmentPars = "", color = "", emissive = "", ao = "", key }) {
  material.onBeforeCompile = s => {
    Object.assign(s.uniforms, shared, uniforms);
    s.vertexShader = s.vertexShader.replace("#include <common>", `#include <common>\nuniform float time, wind;\n${vertexPars}`)
      .replace("#include <begin_vertex>", `#include <begin_vertex>\n${vertex}`);
    if (normal) s.vertexShader = s.vertexShader.replace("#include <beginnormal_vertex>", `#include <beginnormal_vertex>\n${normal}`);
    s.fragmentShader = s.fragmentShader.replace("#include <common>", `#include <common>\nuniform float time, night, season, dryness, day; uniform sampler2D noise, relief;\n${fragmentPars}`)
      .replace("#include <color_fragment>", `#include <color_fragment>\n${color}`)
      .replace("#include <emissivemap_fragment>", `#include <emissivemap_fragment>\n${emissive}`)
      .replace("#include <aomap_fragment>", `#include <aomap_fragment>\n${ao}`);
  };
  material.customProgramCacheKey = () => key;
  return material;
}

// Quatre bruits qui se raccordent : grain, cellules, stries, grandes taches.
export function noiseTextures(size = 256) {
  let seed = 7;
  const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  const lattice = n => Float32Array.from({ length: n * n }, rnd);
  const smooth = t => t * t * (3 - 2 * t);
  const layer = (grid, n, x, y) => {
    const fx = x * n, fy = y * n, i = Math.floor(fx), j = Math.floor(fy), u = smooth(fx - i), v = smooth(fy - j), at = (a, b) => grid[((b % n) + n) % n * n + ((a % n) + n) % n];
    return (at(i, j) * (1 - u) + at(i + 1, j) * u) * (1 - v) + (at(i, j + 1) * (1 - u) + at(i + 1, j + 1) * u) * v;
  };
  const fine = [8, 16, 32, 64].map(n => [n, lattice(n)]), big = [3, 6, 12, 24].map(n => [n, lattice(n)]);
  const cells = 9, px = Float32Array.from({ length: cells * cells * 2 }, rnd), stripes = [[4, 48], [8, 96]].map(([a, b]) => [a, b, Float32Array.from({ length: a * b }, rnd)]);
  const data = new Uint8Array(size * size * 4);
  for (let j = 0, k = 0; j < size; j++) for (let i = 0; i < size; i++, k += 4) {
    const x = i / size, y = j / size;
    let r = 0, a = 0, w = 0.5;
    for (const [n, g] of fine) { r += w * layer(g, n, x, y); w *= 0.6; }
    w = 0.5; for (const [n, g] of big) { a += w * layer(g, n, x, y); w *= 0.55; }
    let d1 = 9, d2 = 9;
    const cx = Math.floor(x * cells), cy = Math.floor(y * cells);
    for (let q = -1; q <= 1; q++) for (let p = -1; p <= 1; p++) {
      const gi = (cx + p + cells) % cells, gj = (cy + q + cells) % cells, o = (gj * cells + gi) * 2;
      const dx = cx + p + 0.15 + 0.7 * px[o] - x * cells, dy = cy + q + 0.15 + 0.7 * px[o + 1] - y * cells, d = Math.hypot(dx, dy);
      if (d < d1) { d2 = d1; d1 = d; } else if (d < d2) d2 = d;
    }
    let b = 0; w = 0.6;
    for (const [n, m, g] of stripes) {
      const fx = x * n, fy = y * m, i0 = Math.floor(fx), j0 = Math.floor(fy), u = smooth(fx - i0), v = smooth(fy - j0), at = (p, q) => g[(q % m) * n + p % n];
      b += w * ((at(i0, j0) * (1 - u) + at(i0 + 1, j0) * u) * (1 - v) + (at(i0, j0 + 1) * (1 - u) + at(i0 + 1, j0 + 1) * u) * v); w *= 0.55;
    }
    data[k] = Math.min(255, r / 1.09 * 255); data[k + 1] = Math.min(255, (d2 - d1) * 255); data[k + 2] = Math.min(255, b / 0.93 * 255); data[k + 3] = Math.min(255, a / 1.01 * 255);
  }
  // Pentes du grain et des cellules : elles donnent du relief à la lumière, sans marches d'escalier.
  const relief = new Uint8Array(size * size * 4), high = (i, j, c) => data[(((j + size) % size) * size + (i + size) % size) * 4 + c];
  const plate = (i, j) => Math.min(70, high(i, j, 1)) * 1.5 + 0.35 * high(i, j, 0);
  for (let j = 0, k = 0; j < size; j++) for (let i = 0; i < size; i++, k += 4) {
    const put = (o, v, g) => { relief[k + o] = Math.max(0, Math.min(255, 128 + v * g)); };
    put(0, high(i + 1, j, 0) - high(i - 1, j, 0), 3.2); put(1, high(i, j + 1, 0) - high(i, j - 1, 0), 3.2);
    put(2, plate(i + 1, j) - plate(i - 1, j), 1.9); put(3, plate(i, j + 1) - plate(i, j - 1), 1.9);
  }
  return [data, relief].map(d => {
    const t = new THREE.DataTexture(d, size, size, THREE.RGBAFormat);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter;
    t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true;
    return t;
  });
}

// Dallage : des pierres inégales. Rouge et vert : la pente du bord ; bleu : le joint ; alpha : la teinte de chaque pierre.
export function pavingTexture(size = 512, cells = 13) {
  let seed = 91;
  const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  const at = Float32Array.from({ length: cells * cells * 3 }, rnd), high = new Float32Array(size * size), tone = new Float32Array(size * size), joint = new Float32Array(size * size), data = new Uint8Array(size * size * 4);
  for (let j = 0, k = 0; j < size; j++) for (let i = 0; i < size; i++, k++) {
    const x = i / size * cells, y = j / size * cells, cx = Math.floor(x), cy = Math.floor(y); let d1 = 9, d2 = 9, who = 0;
    for (let q = -1; q <= 1; q++) for (let p = -1; p <= 1; p++) {
      const o = (((cy + q + cells) % cells) * cells + (cx + p + cells) % cells) * 3, dx = cx + p + 0.12 + 0.76 * at[o] - x, dy = cy + q + 0.12 + 0.76 * at[o + 1] - y, d = Math.max(Math.abs(dx), Math.abs(dy)) * 0.45 + Math.hypot(dx, dy) * 0.55;
      if (d < d1) { d2 = d1; d1 = d; who = at[o + 2]; } else if (d < d2) d2 = d;
    }
    const e = Math.min(1, (d2 - d1) / 0.20), s = e * e * (3 - 2 * e);
    high[k] = s; joint[k] = Math.min(1, Math.max(0, (d2 - d1 - 0.022) / 0.06)); tone[k] = who;
  }
  const h = (i, j) => high[((j + size) % size) * size + (i + size) % size];
  for (let j = 0, k = 0; j < size; j++) for (let i = 0; i < size; i++, k++) { data[k * 4] = Math.max(0, Math.min(255, 128 + 420 * (h(i + 1, j) - h(i - 1, j)))); data[k * 4 + 1] = Math.max(0, Math.min(255, 128 + 420 * (h(i, j + 1) - h(i, j - 1)))); data[k * 4 + 2] = 255 * joint[k]; data[k * 4 + 3] = 255 * tone[k]; }
  const t = new THREE.DataTexture(data, size, size, THREE.RGBAFormat); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.needsUpdate = true;
  return t;
}

// Maillage du générateur (x est, y sud, z haut) vers three.js (x, y haut, z sud) : l'échange retourne les triangles.
export function geometryOf(m) {
  const n = m.count, pos = new Float32Array(n * 3), nrm = new Float32Array(n * 3), idx = m.idx;
  for (let i = 0; i < n * 3; i += 3) { pos[i] = m.pos[i]; pos[i + 1] = m.pos[i + 2]; pos[i + 2] = m.pos[i + 1]; nrm[i] = m.nrm[i]; nrm[i + 1] = m.nrm[i + 2]; nrm[i + 2] = m.nrm[i + 1]; }
  for (let i = 0; i < idx.length; i += 3) { const t = idx[i + 1]; idx[i + 1] = idx[i + 2]; idx[i + 2] = t; }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  g.setAttribute("normal", new THREE.BufferAttribute(nrm, 3));
  g.setAttribute("uv", new THREE.BufferAttribute(m.uv, 2));
  g.setAttribute("sway", new THREE.BufferAttribute(m.sway, 1));
  g.setAttribute("ink", new THREE.BufferAttribute(m.rgba, 4, true));
  g.setAttribute("mat", new THREE.BufferAttribute(Float32Array.from(m.mat), 1));
  g.setIndex(new THREE.BufferAttribute(n < 65536 ? Uint16Array.from(idx) : idx, 1));
  if (m.bark > 0 && m.bark < idx.length) { g.addGroup(0, m.bark, 0); g.addGroup(m.bark, idx.length - m.bark, 1); }
  return g;
}

// Matière des modules bâtis : la couleur vient du sommet, le motif de surface vient du numéro de matière.
export function builtMaterial() {
  const m = new THREE.MeshStandardMaterial({ roughness: 0.92, metalness: 0 });
  return dress(m, {
    key: "built",
    vertexPars: "attribute vec4 ink; attribute float mat; varying vec4 vInk; varying float vMat; varying vec3 vAt, vFace;",
    vertex: `vInk = ink; vMat = mat; vFace = normal;
      vec4 builtAt = vec4(transformed, 1.0);
      #ifdef USE_INSTANCING
        builtAt = instanceMatrix * builtAt;
      #endif
      vAt = (modelMatrix * builtAt).xyz;
      if (mat > 3.5 && mat < 4.5) transformed += normal * 0.05 * wind * sin(time * 2.1 + vAt.x * 1.7 + vAt.y * 2.3 + vAt.z);`,
    fragmentPars: `varying vec4 vInk; varying float vMat; varying vec3 vAt, vFace;
      // Repère d'un mur : on le ramène à l'une de seize directions, sinon une tour ronde brouillerait son propre appareil.
      vec2 wallSide() { float a = floor(atan(vFace.z, vFace.x) * 2.5464790894703255 + 0.5) * 0.39269908169872414; return vec2(cos(a) * vAt.z - sin(a) * vAt.x, vAt.y); }
      float dice(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }`,
    color: `
      vec3 base = pow(vInk.rgb, vec3(2.2));
      vec2 side = abs(vFace.y) > 0.6 ? vAt.xz : wallSide();
      vec4 g = texture2D(noise, side * 0.21), G = texture2D(noise, side * 0.037 + 0.3);
      float tone = 0.72 + 0.5 * g.r;
      if (vMat < 0.5) { // pierre appareillée : assises, blocs inégaux, joints creux, coulures sous les corniches
        float bed = texture2D(noise, vec2(side.x * 0.05, side.y * 0.42)).b, wall = 1.0 - smoothstep(0.55, 0.75, abs(vFace.y));
        float row = floor(side.y * 1.7), wide = 0.45 + 0.45 * dice(vec2(row, 3.0)), run = side.x * wide + 7.0 * dice(vec2(row, 9.0)), px = fwidth(side.y) + fwidth(side.x);
        vec2 q = vec2(fract(run), fract(side.y * 1.7)), rim = min(q, 1.0 - q) / vec2(wide, 1.7);
        float near = 1.0 - smoothstep(0.10, 0.42, px), block = mix(0.5, dice(vec2(floor(run), row)), near), joint = mix(1.0, smoothstep(0.004, 0.022 + px, min(rim.x, rim.y)), near * wall);
        tone = mix(tone, 0.90 + 0.17 * block + 0.26 * (bed - 0.5) + 0.30 * (g.r - 0.5), wall) * (0.80 + 0.20 * joint) * (0.86 + 0.26 * G.a) * (1.0 - 0.30 * (1.0 - wall) * (1.0 - smoothstep(0.0, 0.05, texture2D(noise, side * 0.052).g)));
        tone *= 1.0 - 0.26 * wall * smoothstep(0.50, 0.82, texture2D(noise, vec2(side.x * 0.16, side.y * 0.018)).r);
        base = mix(base, base * vec3(0.72, 0.84, 0.66), smoothstep(0.52, 0.8, G.a + 0.2 * vFace.y));
      } else if (vMat < 1.5) { float r = fract(length(side * vec2(0.6, 0.9) + G.r) * 1.6); tone *= 0.86 + 0.24 * smoothstep(0.0, 0.25, r) * smoothstep(1.0, 0.6, r);
      } else if (vMat < 2.5) { base = mix(base, vec3(0.27, 0.12, 0.05), smoothstep(0.55, 0.75, g.a) * 0.55); tone = 0.75 + 0.55 * g.r;
      } else if (vMat < 3.5) { tone = 0.62 + 0.62 * texture2D(noise, vec2(side.y * 0.10, side.x * 0.32)).b;
      } else if (vMat < 4.5) { tone = 0.86 + 0.2 * texture2D(noise, side * 1.3).r;
      } else if (vMat < 5.5) { // toit : écailles qui se recouvrent
        vec2 s = vec2(side.x * 2.6, vAt.y * 3.4); float row = floor(s.y); s.x += 0.5 * mod(row, 2.0);
        vec2 c = fract(s) - vec2(0.5, 0.0); float d = length(c * vec2(1.0, 0.75));
        tone = (0.70 + 0.34 * smoothstep(0.62, 0.42, d)) * (0.82 + 0.34 * fract(sin(dot(floor(s), vec2(12.9, 78.2))) * 43758.5));
      } else if (vMat > 6.5 && vMat < 7.5) { tone = 0.82 + 0.24 * g.r - 0.16 * smoothstep(0.55, 0.8, G.a);
      } else if (vMat > 12.5 && vMat < 13.5) { // mousse : touffes serrées, plaques d'or et de vert sombre
        float tuft = texture2D(noise, side * 0.95).r, patchy = texture2D(noise, side * 0.17 + 0.6).a;
        tone = 0.38 + 1.0 * tuft; base = mix(base * vec3(0.70, 0.86, 0.72), base * vec3(1.28, 1.10, 0.70), smoothstep(0.38, 0.72, patchy)); }
      diffuseColor.rgb = base * tone;`,
    emissive: `
      float lit = vInk.a * (0.35 + 0.65 * night);
      totalEmissiveRadiance += pow(vInk.rgb, vec3(2.2)) * lit * (1.1 + 1.6 * night) * (0.92 + 0.08 * sin(time * 7.0 + vAt.x * 3.0));
      if (vMat > 1.5 && vMat < 2.5) { roughnessFactor = 0.55; metalnessFactor = 0.35; }
      if (vMat > 7.5 && vMat < 8.5) { roughnessFactor = 0.12; }
      if (vMat < 1.5) { vec3 fw = normalize(vFace); vec4 q = texture2D(relief, side * 0.27) * 2.0 - 1.0; vec3 across = abs(fw.y) > 0.6 ? vec3(q.x, 0.0, q.y) : vec3(q.x * 0.7, q.y, q.x * 0.7); normal = normalize(normal - 0.38 * (viewMatrix * vec4(across - fw * dot(across, fw), 0.0)).xyz); }`,
  });
}
