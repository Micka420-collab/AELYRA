// Sol en arbre quaternaire : des dalles d'un demi-mètre près du joueur, de cent mètres à l'horizon.
import * as THREE from "three";
import { dress } from "./look.js";

const HALF = 2016;
const hex = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];

// `skin` : la même matière pour la peau du Titan, avec son cuir en plus. `cut` : la nappe du haut, posée sur un volume.
export function groundMaterial(quality, { cut = false, skin = null } = {}) {
  return dress(new THREE.MeshLambertMaterial({}), {
    key: "ground" + quality.detail + (cut ? "cut" : "") + (skin ? "skin" : ""),
    vertexPars: "attribute vec4 matterA, matterB; attribute vec3 tintGrass, tintEarth, tintRock, tintSand; varying vec4 vA, vB; varying vec3 vGrass, vEarth, vRock, vSand, vAt, vUp;" + (cut ? "attribute vec4 torn; varying vec3 vTorn;" : "") + (skin?.vertexPars || ""),
    vertex: "vA = matterA; vB = matterB; vGrass = tintGrass; vEarth = tintEarth; vRock = tintRock; vSand = tintSand; vAt = (modelMatrix * vec4(transformed, 1.0)).xyz; vUp = normal;" + (cut ? "vTorn = torn.xyz;" : "") + (skin?.vertex || ""),
    fragmentPars: `${cut ? "varying vec3 vTorn;" : ""} ${skin?.fragmentPars || ""} uniform sampler2D paving, litterMap, leafTile; uniform vec2 litter; varying vec4 vA, vB; varying vec3 vGrass, vEarth, vRock, vSand, vAt, vUp; float gEmber = 0.0; float gRough = 0.0, gPlate = 0.0;
      vec4 tri(float s) { vec3 w = pow(abs(normalize(vUp)), vec3(5.0)); w /= w.x + w.y + w.z; vec4 c = texture2D(noise, vAt.xz * s) * w.y; if (w.x > 0.03) c += texture2D(noise, vAt.zy * s) * w.x; if (w.z > 0.03) c += texture2D(noise, vAt.xy * s) * w.z; return c; }
      vec3 dent(vec3 n, float s, vec2 pick) { vec3 w = pow(abs(n), vec3(5.0)); w /= w.x + w.y + w.z; vec4 q = texture2D(relief, vAt.xz * s) * 2.0 - 1.0; vec2 a = q.xy * pick.x + q.zw * pick.y; vec3 g = vec3(a.x, 0.0, a.y) * w.y;
        if (w.x > 0.05) { q = texture2D(relief, vAt.zy * s) * 2.0 - 1.0; a = q.xy * pick.x + q.zw * pick.y; g += vec3(0.0, a.y, a.x) * w.x; } if (w.z > 0.05) { q = texture2D(relief, vAt.xy * s) * 2.0 - 1.0; a = q.xy * pick.x + q.zw * pick.y; g += vec3(a.x, a.y, 0.0) * w.z; } return g; }`,
    color: `
      ${cut ? `// Le sol posé sur un volume : rien là où il se confond avec la nappe du dessous, rien dans le rideau qui pendrait du bord d'un surplomb.
      if (vTorn.z > 0.999 || (vTorn.x > 0.002 && abs(normalize(cross(dFdx(vAt), dFdy(vAt))).y) < vTorn.y)) discard;` : ""}
      vec4 far = texture2D(noise, vAt.xz * 0.0043), mid = tri(0.037);
      float away = distance(vAt, cameraPosition), near = 1.0 - smoothstep(30.0, 140.0, away), sky = smoothstep(500.0, 1500.0, away);
      // Vu du ciel, deux motifs larges et tournés remplacent le fin : le carrelage ne se voit pas.
      if (sky > 0.0) mid = mix(mid, 0.5 * texture2D(noise, vec2(vAt.x * 0.0083 + vAt.z * 0.0047, vAt.z * 0.0083 - vAt.x * 0.0047)) + 0.5 * texture2D(noise, vec2(vAt.x * 0.0021 - vAt.z * 0.0139, vAt.z * 0.0021 + vAt.x * 0.0139)), sky);
      vec4 fine = near > 0.0 ? tri(0.31) : vec4(0.5);
      vec3 cGrass = pow(vGrass, vec3(2.2)), cEarth = pow(vEarth, vec3(2.2)), cRock = pow(vRock, vec3(2.2)), cSand = pow(vSand, vec3(2.2));
      float g1 = mix(0.5, fine.r, near), blades = mix(0.5, 0.5 * texture2D(noise, vAt.xz * 1.37).r + 0.5 * texture2D(noise, vAt.zx * vec2(0.71, -0.71)).r, near);
      cGrass = mix(vec3(dot(cGrass, vec3(0.30, 0.59, 0.11))), cGrass, 0.76);
      cGrass = mix(cGrass, cGrass * vec3(1.26, 1.00, 0.62), clamp(dryness * 0.9 + 0.8 * (far.a - 0.50) * 2.0, 0.0, 1.0));
      cGrass *= 0.44 + 0.62 * mid.a + 0.85 * (blades - 0.5) + 0.30 * (g1 - 0.5) + 0.20 * far.r; cGrass = mix(cGrass, cGrass * vec3(0.80, 0.98, 0.72), smoothstep(0.50, 0.66, mid.r));
      cEarth *= 0.80 + 0.46 * mid.r + 0.40 * (g1 - 0.5); cEarth *= 0.84 + 0.30 * smoothstep(0.02, 0.22, mix(0.3, fine.g, near));
      // Pierre feuilletée : des lits d'épaisseur inégale, voilés, coupés de joints et délavés par la pluie.
      float warp = (texture2D(noise, vAt.xz * 0.0031).a - 0.5) * 9.0 + (mid.a - 0.5) * 2.6, high = vAt.y + warp;
      float bed = 0.55 * texture2D(noise, vec2((vAt.x + vAt.z) * 0.0023, high * 0.021)).b + 0.45 * texture2D(noise, vec2((vAt.x - vAt.z) * 0.007, high * 0.083)).b;
      // À plat, on voit le dessus des lits : des plaques craquelées. En pente, on voit leur tranche.
      float steep = 1.0 - smoothstep(0.74, 0.93, vUp.y), thin = mix(0.5, texture2D(noise, vec2((vAt.x + vAt.z) * 0.031, high * 0.37)).b, near); bed = mix(0.56 + 0.30 * (mid.r - 0.5), bed, 0.22 + 0.78 * steep);
      vec4 block = tri(0.052); float crack = smoothstep(0.0, 0.09, block.g) * mix(1.0, 0.55 + 0.45 * smoothstep(0.0, 0.10, tri(0.17).g), near); crack = mix(crack, 0.8, sky); float streak = texture2D(noise, vec2((vAt.x + vAt.z) * 0.052, vAt.y * 0.0045)).r;
      cRock *= mix(0.50, 1.22, smoothstep(0.22, 0.78, bed)) * (1.0 - 0.42 * steep * smoothstep(0.42, 0.26, thin)) * (0.74 + 0.26 * crack) * (0.84 + 0.30 * g1) * (0.80 + 0.40 * streak);
      cRock = mix(cRock, cGrass * 0.85, 0.35 * smoothstep(0.56, 0.72, mid.a + 0.25 * vUp.y - 0.1));
      // Carapace : de très grands écussons, cernes de croissance discrets, sutures sombres, lichen.
      vec4 big = tri(0.0036); float scute = big.g, inner = tri(0.0135).g, rings = 0.5 + 0.5 * sin(scute * 46.0 + 5.0 * mid.a), fades = 1.0 - smoothstep(180.0, 620.0, away);
      vec3 cShell = mix(vec3(0.190, 0.166, 0.132), vec3(0.330, 0.288, 0.216), smoothstep(0.0, 0.85, scute + 0.5 * (mid.a - 0.5)));
      cShell *= (0.95 + 0.09 * rings * fades) * (0.62 + 0.38 * smoothstep(0.0, 0.045, scute)) * (0.88 + 0.12 * smoothstep(0.0, 0.05, inner)) * (0.78 + 0.44 * g1) * (0.80 + 0.40 * streak);
      cShell = mix(cShell, vec3(0.20, 0.235, 0.15), 0.62 * smoothstep(0.50, 0.68, far.a * 0.5 + mid.r * 0.5) * smoothstep(0.30, 0.80, vUp.y));
      cSand *= 0.80 + 0.20 * mid.r + 0.18 * (texture2D(noise, vAt.xz * vec2(0.13, 0.045) + mid.a * 0.12).b - 0.5) + 0.12 * (g1 - 0.5);
      vec3 cMud = cEarth * vec3(0.62, 0.65, 0.62);
      vec3 cAsh = mix(vec3(0.040, 0.034, 0.033), vec3(0.125, 0.108, 0.100), mid.a) * (0.72 + 0.5 * g1);
      float ember = (1.0 - smoothstep(0.0, 0.07, tri(0.047).g)) * smoothstep(0.50, 0.66, far.r + 0.35 * mid.a - 0.12);
      vec4 slab = texture2D(paving, vAt.xz * 0.122); float joint = slab.b;
      vec3 cPave = pow(vRock, vec3(2.2)) * (0.50 + 0.34 * slab.a + 0.22 * mid.r + 0.24 * (g1 - 0.5)); cPave = mix(cPave, cPave * vec3(1.10, 0.97, 0.80), smoothstep(0.55, 0.95, slab.a)); cPave = mix(cEarth * 0.55, cPave, 0.12 + 0.88 * joint);
      // Mélange par hauteur : la matière la plus haute l'emporte, les transitions restent franches.
      vec4 a = vA, b = vB;
      a *= vec4(0.75 + 0.5 * blades, 0.70 + 0.6 * g1, 0.75 + 0.5 * bed, 0.9 + 0.2 * mid.a); b *= vec4(0.8 + 0.4 * mid.r, 0.9, 0.8 + 0.4 * g1, 0.55 + 0.9 * joint * (0.5 + g1));
      a = a * a * a; b = b * b * b; float sum = dot(a, vec4(1.0)) + dot(b, vec4(1.0)) + 1e-6; a /= sum; b /= sum;
      diffuseColor.rgb = cGrass * a.x + cEarth * a.y + cRock * a.z + cShell * a.w + cSand * b.x + cMud * b.y + cAsh * b.z + cPave * b.w;
      gEmber = ember * b.z;
      gRough = near * (0.55 * a.x + 0.70 * a.y + 0.85 * a.z + 0.40 * a.w + 0.40 * b.x + 0.35 * b.y + 0.8 * b.z + 0.25 * b.w); gPlate = b.w;
      // Feuilles tombées : une à une de près, un tapis de loin.
      vec4 fallen = texture2D(litterMap, (vAt.xz + 2018.0) / 4036.0); float lay = fallen.a * litter.x * (1.0 - 0.6 * b.w) * smoothstep(0.62, 0.86, vUp.y);
      if (lay > 0.02) {
        vec4 l1 = texture2D(leafTile, vAt.xz * 0.37), l2 = texture2D(leafTile, vec2(-vAt.z, vAt.x) * 0.31 + 0.41);
        float o1 = smoothstep(0.0, 0.07, lay * 1.05 - l1.r), o2 = smoothstep(0.0, 0.07, lay * 0.95 - 0.12 - l2.r), blur = smoothstep(12.0, 48.0, away);
        vec4 leaf = mix(l2, l1, o1); float on = mix(max(o1, o2), 0.80 * lay, blur);
        vec3 tone = pow(fallen.rgb, vec3(2.2)); tone = mix(tone, tone.rrr * vec3(0.42, 0.29, 0.19), litter.y); tone *= mix(vec3(1.16, 0.90, 0.74), vec3(0.86, 1.05, 0.98), mix(leaf.b, 0.5, blur));
        diffuseColor.rgb = mix(diffuseColor.rgb * (1.0 - 0.25 * lay), tone * mix(0.22 + 0.98 * leaf.g, 0.74, blur), on * 0.95);
        gRough *= 1.0 - 0.8 * on; gPlate *= 1.0 - 0.8 * on;
      }
      // Un sol mouillé est plus sombre.
      diffuseColor.rgb *= 1.0 - 0.28 * smoothstep(1.1, 0.0, vAt.y - 1.1 - 0.5 * mid.a) * (1.0 - a.w);
      ${skin?.color || ""}`,
    emissive: `
      totalEmissiveRadiance += vec3(1.0, 0.24, 0.05) * gEmber * (0.55 + 0.45 * sin(time * 0.9 + vAt.x * 0.21 + vAt.z * 0.17)) * (0.35 + 0.9 * night);
      ${quality.detail > 0 ? `vec3 wn = normalize(vUp), dip = dent(wn, 0.31, vec2(gRough, 0.0)) + dent(wn, 0.052, vec2(0.5 * gRough, 0.0));
      if (gPlate > 0.02) { vec4 q = texture2D(paving, vAt.xz * 0.122) * 2.0 - 1.0; dip -= vec3(q.x, 0.0, q.y) * 0.9 * gPlate * (1.0 - smoothstep(20.0, 90.0, distance(vAt, cameraPosition))); }
      ${skin?.dent || ""}
      normal = normalize((viewMatrix * vec4(wn - 0.62 * (dip - wn * dot(dip, wn)), 0.0)).xyz);` : ""} `, ao: skin?.ao,
  });
}

// Teintes d'un sommet : moyenne de cinq zones autour de lui, pour que deux milieux se fondent.
export function tintAt(palette, zones, x, y, reach, out, k) {
  const zone = (a, b) => zones[Math.min(504, Math.max(0, Math.round((b + HALF) / 8))) * 505 + Math.min(504, Math.max(0, Math.round((a + HALF) / 8)))];
  const jx = Math.sin(x * 0.11 + y * 0.07) * 7, jy = Math.sin(y * 0.09 - x * 0.05) * 7, five = [zone(x + jx, y + jy), zone(x + reach + jx, y + jy), zone(x - reach + jx, y + jy), zone(x + jx, y + reach + jy), zone(x + jx, y - reach + jy)];
  for (let c = 0; c < 12; c++) { let s = 0; for (const z of five) s += palette[z * 12 + c]; out[k * 12 + c] = s / 5; }
}

// Un sommet sur quatre mètres au plus : assez fin pour suivre les rues et les bords. Au-delà, la maille des volumes dessine le dessus.
const FINE = 4.2;

export class Terrain {
  constructor(scene, link, world, biomes, quality) {
    this.scene = scene; this.link = link; this.q = quality;
    this.group = new THREE.Group();
    scene.add(this.group);
    this.material = groundMaterial(quality); this.cut = groundMaterial(quality, { cut: true });
    this.zones = world.zonesGrid;
    // Les lieux bâtis gardent un sol fin de loin : leurs terrasses et leurs murs se voient depuis toute l'île.
    this.dear = [];
    const table = new Map(biomes.map(b => [b.id, b]));
    // Palette par zone : herbe, terre, roche, sable.
    this.palette = new Uint8Array(256 * 12);
    for (let z = 0; z < 256; z++) {
      const b = table.get(world.zones[z]?.biome) || table.get("molt");
      ["grass", "earth", "rock", "sand"].forEach((k, i) => this.palette.set(hex(b[k]), z * 12 + i * 3));
    }
    this.nodes = new Map();      // dalles prêtes
    this.asked = new Set();
    this.n = quality.quads;
    this.index = this.makeIndex(this.n);
    this.eye = new THREE.Vector3();
    this.busy = 0;
    this.maxDepth = quality.depth;
  }
  makeIndex(n) {
    const out = [], w = n + 1, ring = w * w;
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const a = j * w + i, b = a + 1, c = a + w, d = c + 1; ((i + j) & 1) ? out.push(a, c, b, b, c, d) : out.push(a, c, d, a, d, b); }
    // Jupes : une bande verticale cache les fentes entre deux finesses.
    const edge = [];
    for (let i = 0; i <= n; i++) edge.push(i);
    for (let j = 1; j <= n; j++) edge.push(j * w + n);
    for (let i = n - 1; i >= 0; i--) edge.push(n * w + i);
    for (let j = n - 1; j >= 1; j--) edge.push(j * w);
    this.edge = edge;
    for (let k = 0; k < edge.length; k++) { const l = (k + 1) % edge.length, a = edge[k], b = edge[l], c = ring + k, d = ring + l; out.push(a, b, c, b, d, c); }
    return new THREE.BufferAttribute(Uint16Array.from(out), 1);
  }
  key(depth, i, j) { return depth * 1048576 + j * 1024 + i; }
  build(depth, i, j) {
    const key = this.key(depth, i, j), size = 4032 / (1 << depth), x0 = -HALF + i * size, y0 = -HALF + j * size, n = this.n, fine = size / n <= FINE;
    this.asked.add(key); this.busy++;
    return this.link.ask("chunk", { x0, y0, size, n, both: fine }).then(m => {
      this.busy--;
      if (this.dead) return;
      const top = this.sheet(x0, y0, size, m.geometry, m.matter, m.edge, m.walk, fine && m.hung > 0), low = m.lowGeometry ? this.sheet(x0, y0, size, m.lowGeometry, m.lowMatter, m.lowEdge, m.walk, false) : null;
      // Une dalle grossière ne connaît que la nappe du dessous : sous un volume, elle ne peut pas dire où l'on marche.
      this.nodes.set(key, { mesh: top.mesh, under: low?.mesh, used: performance.now(), lo: Math.min(top.lo, low?.lo ?? 1e9), hi: top.hi, h: top.h, blind: !fine && m.hung > 0, coarse: !fine });
    }).catch(() => { this.busy--; this.asked.delete(key); });
  }
  sheet(x0, y0, size, geometry, matter, hem, walk, cut) {
    const n = this.n, count = (n + 1) * (n + 1), all = count + this.edge.length, step = size / n;
    const pos = new Float32Array(all * 3), nrm = new Int8Array(all * 4), a = new Uint8Array(all * 4), b = new Uint8Array(all * 4), torn = cut ? new Uint8Array(all * 4) : null, tint = new Uint8Array(all * 12);
    let lo = 1e9, hi = -1e9;
    const write = (k, s, down) => {
      const g = s * 6, m = s * 12, z = geometry[g + 2];
      pos[k * 3] = geometry[g]; pos[k * 3 + 1] = z - down; pos[k * 3 + 2] = geometry[g + 1];
      nrm[k * 4] = geometry[g + 3] * 127; nrm[k * 4 + 1] = geometry[g + 5] * 127; nrm[k * 4 + 2] = geometry[g + 4] * 127;
      for (let q = 0; q < 4; q++) { a[k * 4 + q] = matter[m + q]; b[k * 4 + q] = matter[m + 4 + q]; }
      if (torn) for (let q = 0; q < 3; q++) torn[k * 4 + q] = matter[m + 9 + q];
      if (z < lo) lo = z; if (z > hi) hi = z;
    };
    for (let k = 0; k < count; k++) write(k, k, 0);
    for (let j = 0, k = 0; j <= n; j++) for (let i = 0; i <= n; i++, k++) tintAt(this.palette, this.zones, x0 + i * step, y0 + j * step, Math.max(9, step), tint, k);
    let deep = lo;
    // La jupe de chaque sommet descend jusqu'au point le plus bas que la dalle voisine peut atteindre : aucune fente, même sur une falaise.
    this.edge.forEach((s, e) => { const k = count + e, z = geometry[s * 6 + 2]; if (hem[e] < deep) deep = hem[e]; write(k, s, z < -4 ? 0 : z - hem[e]); tint.copyWithin(k * 12, s * 12, s * 12 + 12); });
    const g = new THREE.BufferGeometry(), t = new THREE.InterleavedBuffer(tint, 12);
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    g.setAttribute("normal", new THREE.InterleavedBufferAttribute(new THREE.InterleavedBuffer(nrm, 4), 3, 0, true));
    g.setAttribute("matterA", new THREE.BufferAttribute(a, 4, true)); g.setAttribute("matterB", new THREE.BufferAttribute(b, 4, true));
    if (torn) g.setAttribute("torn", new THREE.BufferAttribute(torn, 4, true));
    ["tintGrass", "tintEarth", "tintRock", "tintSand"].forEach((name, q) => g.setAttribute(name, new THREE.InterleavedBufferAttribute(t, 3, q * 3, true)));
    g.setIndex(this.index);
    g.boundingBox = new THREE.Box3(new THREE.Vector3(0, deep, 0), new THREE.Vector3(size, hi, size));
    g.boundingSphere = new THREE.Sphere(); g.boundingBox.getBoundingSphere(g.boundingSphere);
    const mesh = new THREE.Mesh(g, cut ? this.cut : this.material);
    mesh.position.set(x0, 0, y0);
    mesh.receiveShadow = true; mesh.visible = false;
    mesh.matrixAutoUpdate = false; mesh.updateMatrix();
    this.group.add(mesh);
    return { mesh, lo, hi, h: walk };
  }
  heightAt(x, y) {
    for (let depth = this.maxDepth; depth >= 0; depth--) {
      const size = 4032 / (1 << depth), last = (1 << depth) - 1, i = Math.min(last, Math.max(0, Math.floor((x + HALF) / size))), j = Math.min(last, Math.max(0, Math.floor((y + HALF) / size))), node = this.nodes.get(this.key(depth, i, j));
      if (!node) continue;
      if (node.blind) return 0;
      const n = this.n, u = Math.min(n - 1e-4, Math.max(0, (x + HALF - i * size) / size * n)), v = Math.min(n - 1e-4, Math.max(0, (y + HALF - j * size) / size * n)), a = Math.floor(u), b = Math.floor(v), fu = u - a, fv = v - b, w = n + 1, h = node.h, k = b * w + a;
      // Même découpe en triangles que l'affichage : les pieds touchent le sol.
      const h00 = h[k], h10 = h[k + 1], h01 = h[k + w], h11 = h[k + w + 1];
      if ((a + b) & 1) return fu + fv < 1 ? h00 + (h10 - h00) * fu + (h01 - h00) * fv : h11 + (h01 - h11) * (1 - fu) + (h10 - h11) * (1 - fv);
      return fu > fv ? h00 + (h10 - h00) * fu + (h11 - h10) * fv : h00 + (h01 - h00) * fv + (h11 - h01) * fu;
    }
    return 0;
  }
  // Une dalle cède la place à ses quatre filles seulement quand elles sont toutes prêtes : jamais de trou.
  update(eye) {
    const now = performance.now(), wanted = [];
    for (const n of this.nodes.values()) { n.mesh.visible = false; if (n.under) n.under.visible = false; }
    const visit = (depth, i, j) => {
      const key = this.key(depth, i, j), node = this.nodes.get(key), size = 4032 / (1 << depth), x0 = -HALF + i * size, y0 = -HALF + j * size;
      const dx = Math.max(x0 - eye.x, 0, eye.x - x0 - size), dz = Math.max(y0 - eye.z, 0, eye.z - y0 - size), dy = node ? Math.max(node.lo - eye.y, 0, eye.y - node.hi) : 0;
      const d = Math.hypot(dx, dy, dz);
      if (!node && !this.asked.has(key)) wanted.push([depth * 1000 + d / (size + 1), depth, i, j]);
      if (node) node.used = now;
      const dear = size > 100 && this.dear.some(b => x0 < b[2] && x0 + size > b[0] && y0 < b[3] && y0 + size > b[1]);
      if (depth < this.maxDepth && d < size * this.q.split * (dear ? this.q.dear : 1)) {
        const kids = [[0, 0], [1, 0], [0, 1], [1, 1]].map(([a, b]) => [depth + 1, i * 2 + a, j * 2 + b]);
        const whole = kids.every(k => this.nodes.has(this.key(...k)));
        if (whole || !node) { for (const k of kids) visit(...k); return; }
        for (const [d2, a, b] of kids) { const k2 = this.key(d2, a, b); if (!this.nodes.has(k2) && !this.asked.has(k2)) wanted.push([d2 * 1000 + d / size, d2, a, b]); }
      }
      if (node) { node.mesh.visible = true; if (node.under) node.under.visible = true; }
    };
    visit(0, 0, 0);
    wanted.sort((a, b) => a[0] - b[0]);
    for (const [, depth, i, j] of wanted) { if (this.busy >= 6) break; this.build(depth, i, j); }
    this.settled = wanted.length === 0 && this.busy === 0;
    if (this.nodes.size > 420) for (const [key, n] of this.nodes) if (now - n.used > 12000 && key >= 3 * 1048576) { for (const m of [n.mesh, n.under]) if (m) { this.group.remove(m); m.geometry.dispose(); } this.nodes.delete(key); this.asked.delete(key); }
  }
  dispose() { this.dead = true; for (const n of this.nodes.values()) { n.mesh.geometry.dispose(); n.under?.geometry.dispose(); } this.material.dispose(); this.cut.dispose(); this.scene.remove(this.group); }
}
