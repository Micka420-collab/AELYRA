// Arbres, sous-bois et pierres : trois niveaux de détail, puis des vignettes jusqu'à l'horizon.
import * as THREE from "three";
import { dress, geometryOf, shared } from "./look.js";

const lin = h => new THREE.Color(Math.pow(parseInt(h.slice(1, 3), 16) / 255, 2.2), Math.pow(parseInt(h.slice(3, 5), 16) / 255, 2.2), Math.pow(parseInt(h.slice(5, 7), 16) / 255, 2.2));
const SWAY = `
  vec4 root4 = vec4(0.0, 0.0, 0.0, 1.0); float size2 = 1.0;
  #ifdef USE_INSTANCING
    root4 = instanceMatrix * root4; size2 = dot(instanceMatrix[0].xyz, instanceMatrix[0].xyz);
  #endif
  vRoot = root4.xyz; float gust = 0.55 + 0.45 * sin(time * 0.31 + root4.x * 0.011 + root4.z * 0.017);
  float phase = root4.x * 0.37 + root4.z * 0.61, soft = sway * sway;
  vec3 push = vec3(0.82, 0.0, 0.57) * soft * wind * gust * (0.34 + 0.16 * sin(time * 1.35 + phase)) + vec3(0.06, 0.05, -0.07) * soft * wind * sin(time * 4.3 + phase + position.x * 2.1 + position.y * 1.7);
  #ifdef USE_INSTANCING
    push = transpose(mat3(instanceMatrix)) * push / size2;
  #endif
  transformed += push;`;

// Mousse pendante : un ruban (uv.x de 2 à 3) s'effiloche en six fibres de longueurs inégales. x : présence, y : nuance.
const BEARD = `
  vec2 beard(vec2 s) {
    float seed = floor(s.y) + 1.0, t = fract(s.y), x = fract(s.x); vec2 best = vec2(0.0, 0.5);
    for (int i = 0; i < 6; i++) {
      float k = float(i), h = fract(sin(k * 12.9898 + seed * 78.233) * 43758.5453), l = 0.34 + 0.66 * h, c = (k + 0.5) / 6.0 + 0.10 * t * sin(t * 7.0 + k * 1.7 + seed * 2.1);
      float w = (0.105 - 0.062 * t / l) * (0.75 + 0.5 * fract(h * 7.0)), hit = smoothstep(w, w * 0.45, abs(x - c)) * step(t, l);
      if (hit > best.x) best = vec2(hit, h);
    }
    return best;
  }`;
const BEARD_TONE = "mix(vec3(0.085, 0.105, 0.030), vec3(0.34, 0.31, 0.075), b.y) * (1.12 - 0.42 * fract(vMapUv.y))";

// Un bouquet de feuilles, dessiné avec le vrai contour de l'espèce.
function leafTexture(outline, form) {
  const S = 256, c = document.createElement("canvas");
  c.width = c.height = S;
  const g = c.getContext("2d");
  let seed = 11;
  const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  const leaf = (x, y, angle, size, light) => {
    g.save(); g.translate(x, S - y); g.rotate(angle); g.scale(size, -size);
    g.beginPath();
    for (let i = 0; i < outline.length; i += 2) i ? g.lineTo(outline[i], outline[i + 1]) : g.moveTo(outline[0], outline[1]);
    g.closePath();
    const s = g.createLinearGradient(-0.4, 0, 0.4, 0.3), v = k => { const q = Math.round(255 * Math.min(1, light * k)); return `rgb(${q},${q},${q})`; };
    s.addColorStop(0, v(0.80)); s.addColorStop(0.49, v(0.92)); s.addColorStop(0.51, v(0.72)); s.addColorStop(1, v(0.98));
    g.fillStyle = s; g.fill();
    g.lineWidth = 0.022; g.strokeStyle = v(0.62);
    g.beginPath(); g.moveTo(0, 0); g.lineTo(0, 0.93); g.stroke();
    g.restore();
  };
  if (form === "page") leaf(S / 2, 6, 0, S * 0.96, 0.98);
  else if (form === "needle") for (let i = 0; i < 60; i++) { const t = i / 60, e = i & 1 ? 1 : -1; g.strokeStyle = `rgba(${170 + 70 * rnd()},${170 + 70 * rnd()},${180 + 60 * rnd()},1)`; g.lineWidth = 3.4; const x = S / 2, y = S * (0.98 - 0.88 * t), l = S * 0.46 * (1 - 0.45 * t); g.beginPath(); g.moveTo(x, y); g.lineTo(x + e * l * 0.86, y - l * (0.34 + 0.25 * rnd())); g.stroke(); }
  else {
    const n = form === "palmate" ? 13 : form === "flame" ? 8 : 17, big = form === "palmate" ? 0.33 : form === "compound" ? 0.36 : 0.34;
    g.strokeStyle = "rgb(120,112,100)"; g.lineWidth = 3; g.beginPath(); g.moveTo(S / 2, S); g.quadraticCurveTo(S * 0.47, S * 0.5, S * 0.5, S * 0.2); g.stroke();
    for (let i = 0; i < n; i++) { const t = (i + 0.4) / n, e = i & 1 ? 1 : -1; const far = i % 3 === 2 ? 0.17 : 0.03; leaf(S * (0.5 + far * e), S * (0.05 + 0.62 * t), e * (1.35 - 0.75 * t) * (0.75 + 0.45 * rnd()), S * big * (0.82 + 0.36 * rnd()), 0.66 + 0.34 * rnd()); }
    leaf(S * 0.5, S * 0.64, 0.08, S * big, 1);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.NoColorSpace; t.anisotropy = 4; t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
  return t;
}

// Un tapis de feuilles qui se répète. Rouge : rang d'apparition ; vert : ombre et nervures ; bleu : nuance.
function litterTile(outlines) {
  const S = 512, n = 460, c = document.createElement("canvas"); c.width = c.height = S;
  const g = c.getContext("2d"); g.fillStyle = "rgb(255,128,128)"; g.fillRect(0, 0, S, S);
  let seed = 29; const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  // Les premières à paraître sont dessinées en dernier : aucune n'est trouée par une voisine absente.
  for (let i = n - 1; i >= 0; i--) {
    const o = outlines[i % outlines.length], r = Math.round(238 * i / n), b = Math.round(255 * rnd()), size = 30 + 20 * rnd(), a = rnd() * 6.283, flat = 0.62 + 0.38 * rnd(), x = rnd() * S, y = rnd() * S, light = 0.72 + 0.28 * rnd();
    for (const dx of [-S, 0, S]) for (const dy of [-S, 0, S]) {
      if (x + dx < -60 || x + dx > S + 60 || y + dy < -60 || y + dy > S + 60) continue;
      g.save(); g.translate(x + dx, y + dy); g.rotate(a); g.scale(size * flat, -size);
      const path = () => { g.beginPath(); for (let k = 0; k < o.length; k += 2) k ? g.lineTo(o[k], o[k + 1] - 0.5) : g.moveTo(o[0], o[1] - 0.5); g.closePath(); };
      g.save(); g.translate(0.07, -0.09); path(); g.fillStyle = `rgb(${r},26,${b})`; g.fill(); g.restore();
      const shade = g.createLinearGradient(-0.4, 0, 0.4, 0.2), v = k => `rgb(${r},${Math.round(255 * Math.min(1, light * k))},${b})`;
      shade.addColorStop(0, v(0.86)); shade.addColorStop(0.49, v(1.0)); shade.addColorStop(0.51, v(0.62)); shade.addColorStop(1, v(0.80));
      path(); g.fillStyle = shade; g.fill(); g.lineWidth = 0.035; g.strokeStyle = v(0.5); g.beginPath(); g.moveTo(0, -0.62); g.lineTo(0, 0.36); g.stroke();
      g.restore();
    }
  }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.NoColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; return t;
}

export class Flora {
  constructor(scene, link, table, quality, renderer) {
    this.scene = scene; this.link = link; this.q = quality; this.renderer = renderer;
    this.species = table.species;
    this.group = new THREE.Group(); scene.add(this.group);
    this.sets = new Map(); this.asked = new Set(); this.cells = new Map();
    this.last = new THREE.Vector3(1e9, 0, 0); this.lastDir = new THREE.Vector3();
    this.frustum = new THREE.Frustum(); this.m4 = new THREE.Matrix4(); this.ball = new THREE.Sphere();
    this.leafCount = 0;
  }
  async load() {
    this.look = await Promise.all(this.species.map(async (s, i) => {
      const u = { leafA: { value: new THREE.Color() }, leafB: { value: new THREE.Color() }, keep: { value: 1 } };
      const barkColor = lin(s.bark || (s.leaves || ["#8d8478"])[0]);
      if (s.layer === "tree") {
        const bark = dress(new THREE.MeshLambertMaterial({ color: barkColor }), { key: "bark", vertexPars: "attribute float sway; varying vec3 vRoot; varying vec2 vSkin;", vertex: SWAY + " vSkin = uv;", fragmentPars: "varying vec3 vRoot; varying vec2 vSkin;",
          color: "diffuseColor.rgb *= 0.55 + 0.75 * texture2D(noise, vec2(vSkin.x * 1.0, vSkin.y * 0.10)).r * (0.7 + 0.6 * texture2D(noise, vSkin * vec2(2.0, 0.35)).b);" });
        let leaf = null;
        if (s.leaf && s.leaf.form !== "none") {
          const { outline } = await this.link.ask("leaf", { species: i });
          const map = leafTexture(outline, s.leaf.form);
          leaf = dress(new THREE.MeshLambertMaterial({ map, side: THREE.DoubleSide, alphaTest: 0.42, alphaToCoverage: true }), {
            key: "leaf", uniforms: u, vertexPars: "attribute float sway, card; varying vec3 vRoot; varying float vCard, vDeep; uniform float keep;",
            vertex: SWAY + ` vCard = fract(card + sin(root4.x * 12.9898 + root4.z * 78.233) * 43758.5453); vDeep = sway; if (vCard > keep && uv.x < 1.5) transformed *= 0.0;`,
            fragmentPars: "varying vec3 vRoot; varying float vCard, vDeep; uniform vec3 leafA, leafB, sunTint;" + BEARD,
            color: `float each = fract(sin(vRoot.x * 3.17 + vRoot.z * 5.71) * 4375.85), blend = clamp(vCard * 0.8 + each * 0.7 - 0.25, 0.0, 1.0);
              vec3 tone = mix(leafA, leafB, blend) * (0.72 + 0.46 * fract(vCard * 7.31)); diffuseColor.rgb = tone * pow(diffuseColor.rgb, vec3(1.4)) * 1.25;
              if (vMapUv.x > 1.5) { vec2 b = beard(vMapUv); diffuseColor = vec4(${BEARD_TONE}, b.x); }`,
            emissive: `normal = normalize(vNormal); vec3 look = normalize(vHaze - cameraPosition); float through = pow(max(dot(look, sunDir), 0.0), 3.0);
              totalEmissiveRadiance += diffuseColor.rgb * sunTint * (0.10 + 0.75 * through) * day; ${s.leaf.form === "flame" ? "totalEmissiveRadiance += diffuseColor.rgb * night * 1.4;" : ""}` });
        }
        return { s, u, bark, leaf };
      }
      if (s.layer === "rock") return { s, u, stone: dress(new THREE.MeshLambertMaterial({ color: barkColor }), { key: "stone", vertexPars: "varying vec3 vAt, vFace;", vertex: "vAt = (modelMatrix * instanceMatrix * vec4(transformed, 1.0)).xyz; vFace = normal;", fragmentPars: "varying vec3 vAt, vFace;",
        color: `float bed = texture2D(noise, vec2((vAt.x + vAt.z) * 0.02, vAt.y * 0.35)).b; vec4 g = texture2D(noise, vAt.xz * 0.23 + vAt.y * 0.11); diffuseColor.rgb *= 0.55 + 0.45 * bed + 0.35 * g.r; diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.16, 0.20, 0.09), 0.55 * smoothstep(0.45, 0.75, g.a + 0.35 * vFace.y - 0.1));` }) };
      const glow = s.id === "lamp_flower" || s.id === "ember_moss", hangs = s.id === "beard_moss";
      return { s, u, blade: dress(new THREE.MeshLambertMaterial(hangs ? { side: THREE.DoubleSide, alphaTest: 0.42, alphaToCoverage: true } : { side: THREE.DoubleSide }), { key: "blade" + glow + hangs, uniforms: u, vertexPars: "attribute float sway; varying vec3 vRoot; varying vec2 vSkin;", vertex: SWAY + " vSkin = uv;", fragmentPars: "varying vec3 vRoot; varying vec2 vSkin; uniform vec3 leafA, leafB, sunTint;" + (hangs ? BEARD : ""),
        color: "float each = fract(sin(vRoot.x * 3.17 + vRoot.z * 5.71) * 4375.85); vec3 tone = mix(leafA, leafB, each * 0.7); diffuseColor.rgb = tone * (vSkin.y < 0.0 ? 1.0 : 0.40 + 0.75 * vSkin.y);" + (hangs ? " vec2 b = beard(vSkin); diffuseColor = vec4(tone * (0.35 + 0.75 * b.y) * (1.12 - 0.42 * fract(vSkin.y)), b.x);" : ""),
        emissive: "normal = normalize(vNormal); " + (glow ? "if (vSkin.y < 0.0) totalEmissiveRadiance += tone * (0.45 + 2.2 * night);" : "totalEmissiveRadiance += diffuseColor.rgb * sunTint * 0.12 * day * min(1.0, vSkin.y);") }) };
    }));
    const forest = await this.link.ask("forest", { layer: 0 });
    this.trees = forest.data; this.treeCount = forest.n;
    // Sol des bois : la carte des feuilles tombées vient du générateur, leur dessin des vrais contours.
    const map = this.fallen = new THREE.DataTexture(forest.litter, 1009, 1009); map.magFilter = map.minFilter = THREE.LinearFilter; map.needsUpdate = true;
    const shapes = await Promise.all(["tide_maple", "rib_tree", "amber_tree", "pod_tree"].map(id => this.link.ask("leaf", { species: this.species.findIndex(s => s.id === id) })));
    this.tile = litterTile(shapes.map(s => s.outline));
    shared.litterMap.value = map; shared.leafTile.value = this.tile;
    this.season(1);
    await this.atlas();
    this.far();
  }
  // Saison continue, de 0 (printemps) à 4 : la couleur et la chute se fondent d'une saison à l'autre.
  season(t) {
    this.at = t; shared.season.value = t;
    const a = Math.floor(t) % 4, b = (a + 1) % 4, f = t - Math.floor(t), k = f * f * (3 - 2 * f);
    shared.dryness.value = [0.05, 0.25, 0.75, 0.55][a] * (1 - k) + [0.05, 0.25, 0.75, 0.55][b] * k;
    const lay = [[0.42, 0.85], [0.30, 0.70], [1.0, 0.0], [0.80, 0.55]]; shared.litter.value.set(lay[a][0] * (1 - k) + lay[b][0] * k, lay[a][1] * (1 - k) + lay[b][1] * k);
    for (const l of this.look) {
      if (!l.s.leaves) continue;
      const A = lin(l.s.leaves[a]), B = lin(l.s.leaves[b]);
      l.u.leafA.value.copy(A).lerp(B, k); l.u.leafB.value.copy(A).lerp(B, Math.min(1, k + 0.18));
      const fall = l.s.fall || [1, 1, 1, 1];
      l.u.keep.value = fall[a] * (1 - k) + fall[b] * k;
    }
  }
  geometry(species, variant, lod) {
    return this.link.ask("plant", { species, variant, lod, solid: false }).then(m => {
      const n = m.count, leaves = new Float32Array(n), from = m.bark < m.idx.length ? m.idx[m.bark] : n;
      for (let i = from; i < n; i++) leaves[i] = ((((i - from) >> 2) * 0.61803398875) % 1);
      const g = geometryOf(m);
      g.setAttribute("card", new THREE.BufferAttribute(leaves, 1));
      g.deleteAttribute("ink"); g.deleteAttribute("mat");
      if (m.bark === 0 || m.bark >= m.idx.length) g.clearGroups();
      g.userData.bark = m.bark;
      return g;
    });
  }
  // Une vignette par essence et par forme, photographiée de côté.
  async atlas() {
    const trees = this.look.map((l, i) => [l, i]).filter(([l]) => l.bark), CELL = this.q.detail ? 192 : 128;
    this.cols = 8; this.rows = Math.ceil(trees.length * 4 / this.cols);
    this.rt = new THREE.WebGLRenderTarget(this.cols * CELL, this.rows * CELL, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, depthBuffer: true });
    this.slot = new Map(); this.shots = [];
    const geos = await Promise.all(trees.flatMap(([, i]) => [0, 1, 2, 3].map(v => this.geometry(i, v, 1))));
    let k = 0;
    for (const [l, i] of trees) for (let v = 0; v < 4; v++, k++) {
      const g = geos[k];
      g.computeBoundingBox();
      const b = g.boundingBox, size = Math.max(b.max.y + 0.4, 2 * Math.max(-b.min.x, b.max.x, -b.min.z, b.max.z)) * 1.02;
      this.slot.set(i * 4 + v, { col: k % this.cols, row: Math.floor(k / this.cols), size });
      this.shots.push({ g, l, size, k });
      this.put(i, v, 1, g);
    }
    this.photograph();
  }
  photograph() {
    const r = this.renderer, CELL = this.rt.width / this.cols, scene = new THREE.Scene(), cam = new THREE.OrthographicCamera(-1, 1, 1, 0, -60, 60);
    const flat = (l, leaf) => new THREE.ShaderMaterial({ side: THREE.DoubleSide, toneMapped: false, uniforms: { map: { value: leaf ? l.leaf.map : null }, base: { value: leaf ? l.u.leafA.value : l.bark.color }, other: { value: l.u.leafB.value }, keep: l.u.keep, isLeaf: { value: leaf ? 1 : 0 }, noise: shared.noise },
      vertexShader: "attribute float card; varying vec2 vUv; varying float vCard; varying vec3 vN; void main() { vUv = uv; vCard = card; vN = normal; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
      fragmentShader: `varying vec2 vUv; varying float vCard; varying vec3 vN; uniform sampler2D map, noise; uniform vec3 base, other; uniform float keep, isLeaf; ${BEARD}
        void main() { vec3 c = base * (0.6 + 0.6 * texture2D(noise, vUv * vec2(1.0, 0.1)).r); if (isLeaf > 0.5 && vUv.x > 1.5) { vec2 b = beard(vUv); if (b.x < 0.4) discard; vec2 vMapUv = vUv; c = ${BEARD_TONE}; } else if (isLeaf > 0.5) { if (vCard > keep) discard; vec4 t = texture2D(map, vUv); if (t.a < 0.4) discard; c = mix(base, other, vCard * 0.6) * (0.72 + 0.46 * fract(vCard * 7.31)) * pow(t.r, 1.4) * 1.3; } c *= 0.74 + 0.26 * clamp(vN.y * 0.6 + 0.6, 0.0, 1.0); gl_FragColor = vec4(pow(c, vec3(1.0 / 2.2)), 1.0); }` });
    const old = r.getRenderTarget(), auto = r.autoClear;
    const tone = r.toneMapping; r.toneMapping = THREE.NoToneMapping;
    r.setRenderTarget(this.rt); r.setClearColor(0x4a5038, 0); r.clear(); r.autoClear = false;
    const made = new Map();
    for (const { g, l, size, k } of this.shots) {
      if (!made.has(l)) made.set(l, [flat(l, false), l.leaf ? flat(l, true) : null]);
      const [a, b] = made.get(l), mesh = new THREE.Mesh(g, g.groups.length ? [a, b] : a);
      cam.left = -size / 2; cam.right = size / 2; cam.top = size - 0.4; cam.bottom = -0.4; cam.updateProjectionMatrix();
      this.rt.viewport.set((k % this.cols) * CELL + 1, Math.floor(k / this.cols) * CELL + 1, CELL - 2, CELL - 2);
      r.setRenderTarget(this.rt); scene.add(mesh); r.render(scene, cam); scene.remove(mesh);
    }
    for (const [a, b] of made.values()) { a.dispose(); b?.dispose(); }
    r.autoClear = auto; r.toneMapping = tone; r.setRenderTarget(old); r.setClearColor(0x000000, 1);
    this.stamp = this.at;
  }
  far() {
    const n = this.treeCount, g = new THREE.PlaneGeometry(1, 1); g.translate(0, 0.5, 0);
    const cell = new Float32Array(n * 2), m = new THREE.Matrix4(), t = this.trees;
    const mat = dress(new THREE.MeshLambertMaterial({ map: this.rt.texture, alphaTest: 0.35, alphaToCoverage: true }), {
      key: "vignette", uniforms: { from: this.fromFar = { value: this.q.trees[2] }, grid: { value: new THREE.Vector2(this.cols, this.rows) } },
      vertexPars: "attribute vec2 cell; uniform float from; uniform vec2 grid; varying float vEach;",
      normal: `vec3 at0 = instanceMatrix[3].xyz, seen = normalize(vec3(cameraPosition.x - at0.x, 0.0, cameraPosition.z - at0.z)), across = vec3(seen.z, 0.0, -seen.x); objectNormal = normalize(across * position.x * 1.7 + vec3(0.0, (position.y - 0.38) * 1.7, 0.0) + seen * 0.75);`,
      vertex: `vec3 at1 = instanceMatrix[3].xyz; vec3 toEye = cameraPosition - at1; float flatly = length(toEye.xz); vec3 side = normalize(vec3(toEye.z, 0.0, -toEye.x)); transformed = flatly < from ? vec3(0.0) : side * position.x + vec3(0.0, position.y, 0.0); vMapUv = (cell + clamp(uv, 0.01, 0.99)) / grid; vEach = fract(sin(at1.x * 3.17 + at1.z * 5.71) * 4375.85);`,
      fragmentPars: "varying float vEach;", color: "diffuseColor.rgb = pow(diffuseColor.rgb, vec3(2.2)) * (0.82 + 0.40 * vEach);", emissive: "totalEmissiveRadiance += diffuseColor.rgb * 0.10 * day;" });
    const mesh = new THREE.InstancedMesh(g, mat, n);
    for (let i = 0; i < n; i++) {
      const o = i * 8, s = this.slot.get(t[o] * 4 + t[o + 1]);
      cell[i * 2] = s.col; cell[i * 2 + 1] = s.row;
      const k = s.size * t[o + 6];
      m.makeScale(k, k, k); m.setPosition(t[o + 2], t[o + 4] - 0.4 * t[o + 6], t[o + 3]);
      mesh.setMatrixAt(i, m);
    }
    g.setAttribute("cell", new THREE.InstancedBufferAttribute(cell, 2));
    mesh.frustumCulled = false;
    this.vignettes = mesh; this.group.add(mesh);
  }
  key(s, v, l) { return s * 64 + v * 8 + l; }
  put(species, variant, lod, g) {
    const l = this.look[species], mats = l.bark ? (g.groups.length ? [l.bark, l.leaf] : l.bark) : l.stone || l.blade;
    const mesh = this.instanced(g, mats, 32);
    mesh.castShadow = lod < 2 && (l.bark || l.stone) ? true : false; mesh.receiveShadow = lod === 0;
    this.sets.set(this.key(species, variant, lod), { mesh, g, mats, n: 0, lod });
  }
  instanced(g, mats, cap) { const m = new THREE.InstancedMesh(g, mats, cap); m.count = 0; m.frustumCulled = false; m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); this.group.add(m); return m; }
  add(species, variant, lod, x, y, z, yaw, scale) {
    const key = this.key(species, variant, lod), set = this.sets.get(key);
    if (!set) {
      if (!this.asked.has(key)) { this.asked.add(key); this.geometry(species, variant, lod).then(g => { if (!this.dead) { this.put(species, variant, lod, g); this.last.x = 1e9; } }); }
      return false;
    }
    if (set.n >= set.mesh.instanceMatrix.count) {
      const old = set.mesh; set.mesh = this.instanced(set.g, set.mats, old.instanceMatrix.count * 2);
      set.mesh.instanceMatrix.array.set(old.instanceMatrix.array); set.mesh.castShadow = old.castShadow; set.mesh.receiveShadow = old.receiveShadow;
      this.group.remove(old); old.dispose();
    }
    const a = set.mesh.instanceMatrix.array, o = set.n++ * 16, c = Math.cos(yaw) * scale, s = Math.sin(yaw) * scale;
    a[o] = c; a[o + 1] = 0; a[o + 2] = s; a[o + 3] = 0; a[o + 4] = 0; a[o + 5] = scale; a[o + 6] = 0; a[o + 7] = 0; a[o + 8] = -s; a[o + 9] = 0; a[o + 10] = c; a[o + 11] = 0; a[o + 12] = x; a[o + 13] = y; a[o + 14] = z; a[o + 15] = 1;
    return true;
  }
  wantCells(eye) {
    const R = this.q.under, i0 = Math.floor((eye.x + 2016) / 64), j0 = Math.floor((eye.z + 2016) / 64), r = Math.ceil(R / 64), todo = [];
    for (let j = j0 - r; j <= j0 + r; j++) for (let i = i0 - r; i <= i0 + r; i++) {
      if (i < 0 || j < 0 || i > 62 || j > 62) continue;
      const k = j * 63 + i, d = Math.hypot((i + 0.5) * 64 - 2016 - eye.x, (j + 0.5) * 64 - 2016 - eye.z);
      if (d < R + 45 && !this.cells.has(k)) todo.push([d, k, i, j]);
    }
    todo.sort((a, b) => a[0] - b[0]);
    for (const [, k, cx, cy] of todo.slice(0, 3)) {
      this.cells.set(k, null);
      Promise.all([1, 2, 3].map(layer => this.link.ask("plants", { cx, cy, layer }))).then(l => { this.cells.set(k, l.map(p => p.data)); this.last.x = 1e9; });
    }
    for (const k of this.cells.keys()) { const i = k % 63, j = (k - i) / 63; if (Math.abs(i - i0) > r + 3 || Math.abs(j - j0) > r + 3) this.cells.delete(k); }
    this.waiting = todo.length;
  }
  update(camera, eye) {
    if (!this.vignettes) return;
    this.wantCells(eye);
    if (Math.abs(this.stamp - this.at) > 0.04) { this.photograph(); }
    const dir = camera.getWorldDirection(new THREE.Vector3());
    if (this.last.distanceToSquared(camera.position) < 6 && dir.dot(this.lastDir) > 0.995) return;
    this.last.copy(camera.position); this.lastDir.copy(dir);
    this.m4.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    this.frustum.setFromProjectionMatrix(this.m4);
    // Un cône un peu plus large que la vue : on ne refait pas les listes à chaque degré.
    for (const p of this.frustum.planes) p.constant += 9;
    for (const s of this.sets.values()) s.n = 0;
    const [near, mid, far] = this.q.trees, t = this.trees, ex = camera.position.x, ez = camera.position.z, share = this.q.share;
    let missing = false;
    for (let i = 0, o = 0; i < this.treeCount; i++, o += 8) {
      const dx = t[o + 2] - ex, dz = t[o + 3] - ez, d2 = dx * dx + dz * dz;
      if (d2 > far * far) continue;
      const d = Math.sqrt(d2);
      this.ball.center.set(t[o + 2], t[o + 4] + 6, t[o + 3]); this.ball.radius = 11;
      if (d > 45 && !this.frustum.intersectsSphere(this.ball)) continue;
      const lod = d < near ? 0 : d < mid ? 1 : 2;
      if (!this.add(t[o], t[o + 1], lod, t[o + 2], t[o + 4], t[o + 3], t[o + 5], t[o + 6])) { missing = true; for (const q of [1, 2, 0]) if (q !== lod && this.sets.has(this.key(t[o], t[o + 1], q))) { this.add(t[o], t[o + 1], q, t[o + 2], t[o + 4], t[o + 3], t[o + 5], t[o + 6]); break; } }
    }
    const R = this.q.under;
    for (const cell of this.cells.values()) if (cell) for (const p of cell) for (let o = 0; o < p.length; o += 8) {
      const dx = p[o + 2] - ex, dz = p[o + 3] - ez, d = Math.hypot(dx, dz), rock = this.look[p[o]].stone, s = p[o + 6];
      if (d > (rock ? R * Math.min(1.25, 0.35 + s * 0.8) : R * (0.35 + 0.65 * p[o + 7])) || (p[o + 7] > share && d > 14)) continue;
      this.ball.center.set(p[o + 2], p[o + 4], p[o + 3]); this.ball.radius = 2.5;
      if (d > 20 && !this.frustum.intersectsSphere(this.ball)) continue;
      const lod = rock ? (d < 26 * s ? 0 : d < 70 * s ? 1 : 2) : d < 32 ? 0 : 1;
      if (!this.add(p[o], rock ? p[o + 1] : p[o + 1], lod, p[o + 2], p[o + 4], p[o + 3], p[o + 5], s)) missing = true;
    }
    this.missing = missing;
    for (const s of this.sets.values()) { s.mesh.count = s.n; s.mesh.visible = s.n > 0; if (s.n) { s.mesh.instanceMatrix.clearUpdateRanges(); s.mesh.instanceMatrix.addUpdateRange(0, s.n * 16); s.mesh.instanceMatrix.needsUpdate = true; } }
  }
  dispose() { this.dead = true; this.scene.remove(this.group); this.group.traverse(o => { o.geometry?.dispose(); o.dispose?.(); }); this.rt?.dispose(); this.fallen?.dispose(); this.tile?.dispose(); }
}
