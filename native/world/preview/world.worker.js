// Le générateur C++ (WebAssembly) tourne ici, hors du fil d'affichage. La page lui demande des dalles de sol, des plantes et des modules.
"use strict";
let x = null, ready = false, epoch = 0;
const heap8 = () => new Uint8Array(x.memory.buffer);
const f32 = (p, n) => new Float32Array(x.memory.buffer, p, n).slice();
const u8 = (p, n) => new Uint8Array(x.memory.buffer, p, n).slice();
const u32 = (p, n) => new Uint32Array(x.memory.buffer, p, n).slice();
const decoder = new TextDecoder(), encoder = new TextEncoder();
function text(p, size) {
  if (size === undefined) { const h = heap8(); size = 0; while (h[p + size]) size++; }
  return decoder.decode(heap8().slice(p, p + size));
}
function put(s) {
  const b = encoder.encode(s + "\0"), p = x.aw_alloc(b.length);
  heap8().set(b, p);
  return p;
}
function withText(s, f) { const p = put(s); try { return f(p); } finally { x.aw_free(p); } }

function mesh(count) {
  const n = x.aw_mesh_idx_count();
  return { count, pos: f32(x.aw_mesh_pos(), count * 3), nrm: f32(x.aw_mesh_nrm(), count * 3), uv: f32(x.aw_mesh_uv(), count * 2), sway: f32(x.aw_mesh_sway(), count),
    rgba: u8(x.aw_mesh_rgba(), count * 4), mat: u8(x.aw_mesh_mat(), count), idx: u32(x.aw_mesh_idx(), n), bark: x.aw_mesh_bark() };
}

const ops = {
  async start({ wasm, tables, seed, faces }) {
    if (!x) {
      const wasi = new Proxy({}, { get: () => () => 0 });
      const { instance } = await WebAssembly.instantiate(wasm, { wasi_snapshot_preview1: wasi });
      x = instance.exports;
      x._initialize();
    }
    ready = false;
    const s = BigInt(seed);
    const bytes = encoder.encode(tables), p = x.aw_alloc(bytes.length);
    heap8().set(bytes, p);
    const stages = x.aw_begin(p, bytes.length, Number(s & 0xffffffffn), Number(s >> 32n), faces);
    x.aw_free(p);
    if (!stages) throw new Error(text(x.aw_error()));
    for (let i = 0; i < stages; i++) {
      postMessage({ stage: i, stages, name: text(x.aw_stage_name(i)) });
      if (!x.aw_stage(i)) throw new Error("étape refusée");
    }
    ready = true;
    const d = x.aw_describe();
    const world = JSON.parse(text(d, x.aw_text_size()));
    return { world, ground: f32(x.aw_grid(0), 1009 * 1009), bed: f32(x.aw_grid(7), 1009 * 1009), walk: u8(x.aw_grid(5), 1009 * 1009), zones: u8(x.aw_grid(6), 505 * 505), road: f32(x.aw_grid(1), 1009 * 1009), wet: f32(x.aw_grid(3), 1009 * 1009) };
  },
  // Une dalle de sol. De près, `both` rend aussi la nappe que les volumes recouvrent ; de loin, une seule nappe suffit : celle du dessous.
  chunk({ x0, y0, size, n, both }) {
    const c = (n + 1) * (n + 1), one = sheet => { const hung = x.aw_chunk(x0, y0, size, n, sheet); if (hung < 0) throw new Error("dalle refusée"); return { hung, geometry: f32(x.aw_chunk_geometry(), c * 6), matter: u8(x.aw_chunk_matter(), c * 12), edge: f32(x.aw_chunk_edge(), 4 * n), walk: f32(x.aw_chunk_walk(), c) }; };
    if (!both) return one(2);
    const top = one(0);
    if (!top.hung) return top;
    const low = one(1);
    return { ...top, lowGeometry: low.geometry, lowMatter: low.matter, lowEdge: low.edge };
  },
  // La peau du Titan : tête, cou, épaules et rebord. Avec elle, ses yeux et ses mousses pendantes.
  hull({ cell }) {
    const n = x.aw_hull(cell), k = x.aw_beards(), beards = f32(x.aw_floats(), k * 7), e = x.aw_eyes();
    return { n, k, geometry: f32(x.aw_hull_geometry(), n * 10), matter: u8(x.aw_hull_matter(), n * 16), idx: u32(x.aw_hull_idx(), x.aw_hull_idx_count()), beards, eyes: f32(x.aw_floats(), e * 10) };
  },
  // Sol fin autour du joueur, au demi-mètre.
  patch({ x0, y0, step, n }) {
    const h = new Float32Array(n * n);
    for (let j = 0, k = 0; j < n; j++) for (let i = 0; i < n; i++) h[k++] = x.aw_height(x0 + i * step, y0 + j * step);
    return { h };
  },
  plants({ cx, cy, layer }) { const n = x.aw_plants(cx, cy, layer); return { data: f32(x.aw_plants_data(), n * 8), n }; },
  // Touffes d'herbe d'une case : tirage au sort, puis on garde celles que le sol accepte.
  tufts({ x0, y0, size, count, seed }) {
    const n = 14, w = n + 1, step = size / n;
    if (x.aw_chunk(x0, y0, size, n, 0) < 0) return { data: new Float32Array(0) };
    const g = new Float32Array(x.memory.buffer, x.aw_chunk_geometry(), w * w * 6), m = new Uint8Array(x.memory.buffer, x.aw_chunk_matter(), w * w * 12), out = [];
    let s = seed || 1;
    const rnd = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
    for (let i = 0; i < count; i++) {
      const u = rnd() * n, v = rnd() * n, a = Math.min(n - 1, Math.floor(u)), b = Math.min(n - 1, Math.floor(v)), fu = u - a, fv = v - b, k = b * w + a, q = rnd(), yaw = rnd() * 6.283, r = rnd();
      const at = (f, i, stride) => (f[k * stride + i] * (1 - fu) + f[(k + 1) * stride + i] * fu) * (1 - fv) + (f[(k + w) * stride + i] * (1 - fu) + f[(k + w + 1) * stride + i] * fu) * fv;
      const grass = at(m, 0, 12) / 255, z = at(g, 2, 6), up = at(g, 5, 6), zone = m[k * 12 + 8];
      if (zone === 255 || up < 0.72 || z < 1.9 || q > grass * 1.35 - 0.12) continue;
      out.push(x0 + u * step, z - 0.04, y0 + v * step, yaw, (0.20 + 0.34 * r) * (0.55 + 0.6 * grass), zone);
    }
    return { data: Float32Array.from(out) };
  },
  // Tous les arbres d'un coup : ils ne sont que onze mille, et leurs silhouettes se voient de partout. Avec eux, les feuilles tombées.
  forest({ layer }) { const n = x.aw_forest(layer), data = f32(x.aw_plants_data(), n * 8); return { data, n, litter: u8(x.aw_litter(), 1009 * 1009 * 4) }; },
  leaf({ species }) { const n = x.aw_leaf(species); return { outline: f32(x.aw_floats(), n * 2) }; },
  plant({ species, variant, lod, solid }) { return mesh(x.aw_mesh_plant(species, variant, lod, solid ? 1 : 0)); },
  ruin({ i, detail }) { return mesh(x.aw_mesh_ruin(i, detail)); },
  town({ i, from, count, ox, oy, oz, detail }) { return mesh(x.aw_mesh_town(i, from, count, ox, oy, oz, detail)); },
  crossing({ i, detail }) { return mesh(x.aw_mesh_crossing(i, detail)); },
  fence({ i }) { return mesh(x.aw_mesh_fence(i, 0)); },
  arch({ second }) { return mesh(x.aw_mesh_arch(second ? 1 : 0, 0)); },
  gate({ ford }) { return mesh(x.aw_mesh_gate(ford ? 1 : 0, 0)); },
  door({ theme }) { return withText(theme, p => mesh(x.aw_mesh_door(p, 0))); },
  find({ tier }) { return withText(tier, p => mesh(x.aw_mesh_find(p))); },
  node({ kind, variant }) { return withText(kind, p => mesh(x.aw_mesh_node(p, variant))); },
  beast({ id, length, detail }) { return withText(id, p => mesh(x.aw_mesh_beast(p, length, detail))); },
  bodies() { const n = x.aw_solids(), solids = f32(x.aw_floats(), n * 8), m = x.aw_floors(); return { solids, floors: f32(x.aw_floats(), m * 7) }; },
  dungeon({ rule, seed }) { const s = BigInt(seed || 0), p = text(x.aw_dungeon(rule, Number(s & 0xffffffffn), Number(s >> 32n))); if (!p) throw new Error("donjon inconnu"); return { plan: JSON.parse(p) }; },
  dungeonMesh() { return mesh(x.aw_mesh_dungeon(0)); },
  // La nuit à une heure du serveur : le moment, les lunes de chaque zone, et chaque bête de meute dehors (meute, place, lunes, x, y, sens).
  night({ ms, zones }) { const n = x.aw_prowlers(ms), beasts = f32(x.aw_floats(), n * 7); return { n, beasts, watch: x.aw_watch(ms), moons: Int8Array.from({ length: zones }, (_, z) => x.aw_prowling(z, ms)) }; },
  // L'humeur de chaque zone pour `count` nuits de suite : une ligne par nuit, -1 là où la nuit ne change rien.
  moods({ ms, day, zones, count }) { return { moods: Int8Array.from({ length: zones * count }, (_, k) => x.aw_mood(k % zones, ms + Math.floor(k / zones) * day)) }; },
  finds({ a, b, rotation }) { const n = x.aw_finds(a, b, rotation); return { list: Array.from(new Int32Array(x.memory.buffer, x.aw_ints(), n)) }; },
  closed({ week }) { const n = x.aw_closed(week); return { list: Array.from(new Int32Array(x.memory.buffer, x.aw_ints(), n)) }; },
};

onmessage = async ({ data: { id, epoch: from, op, args } }) => {
  try {
    if (op === "start") epoch = from;
    else if (from !== epoch) throw new Error("ce monde n'est plus là");
    else if (!ready) throw new Error("monde absent");
    const out = await ops[op](args || {});
    const buffers = Object.values(out).filter(ArrayBuffer.isView).map(a => a.buffer);
    postMessage({ id, out }, [...new Set(buffers)]);
  } catch (e) {
    postMessage({ id, error: String(e && e.message || e) });
  }
};
