// La carte dessinée : relief ombré, zones, chemins, repères. Toucher un repère permet d'y aller.
import { MOON } from "./watch.js";

const HALF = 2016, N = 1009, Z = 505;
const hex = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
export const RISK = { safe: ["Zone sûre", "#2f7d6b"], frontier: ["Monstres", "#8a6a1f"], pvp: ["Combat entre joueurs", "#a4333a"], arena: ["Arène, sans perte", "#7a4f9a"] };

export class Atlas {
  constructor(canvas, mini, start, biomes, trees, treeCount) {
    this.c = canvas; this.g = canvas.getContext("2d"); this.mini = mini; this.mg = mini.getContext("2d");
    this.w = start.world; this.start = start; this.show = new Set(["place", "arch", "dungeon", "ruin", "gate"]);
    this.scale = 0.2; this.x = 0; this.y = 0; this.pick = null;
    this.base = this.paint(biomes, trees, treeCount); this.risk = this.overlay();
    this.lines = this.trace(); this.markers = this.mark();
    this.listen();
  }
  paint(biomes, trees, treeCount) {
    const { ground, zones, world } = this.start, c = document.createElement("canvas"); c.width = c.height = N;
    const g = c.getContext("2d"), img = g.createImageData(N, N), d = img.data, table = new Map(biomes.map(b => [b.id, b]));
    const tone = Array.from({ length: 256 }, (_, i) => { const b = table.get(world.zones[i]?.biome) || table.get("molt"); return { grass: hex(b.grass), rock: hex(b.rock), sand: hex(b.sand), earth: hex(b.earth), ash: b.id === "ash" }; });
    for (let j = 0, k = 0; j < N; j++) for (let i = 0; i < N; i++, k++) {
      const h = ground[k], l = ground[k - (i > 0)], r = ground[k + (i < N - 1)], u = ground[k - (j > 0 ? N : 0)], b = ground[k + (j < N - 1 ? N : 0)], dx = (r - l) / 8, dy = (b - u) / 8, slope = Math.hypot(dx, dy);
      const nz = 1 / Math.sqrt(1 + dx * dx + dy * dy), light = Math.max(0, (dx * 0.55 + dy * 0.55 + 0.75) * nz) * 0.92 + 0.30;
      let q;
      if (h < -0.6) { const t = Math.min(1, -h / 34); q = [164 - 92 * t, 196 - 78 * t, 188 - 62 * t]; if (h > -2.8) q = [186, 200, 178]; }
      else {
        const t = tone[zones[Math.round(j / 2) * Z + Math.round(i / 2)]], s = Math.min(1, Math.max(0, (slope - 0.42) / 0.55)), shore = Math.min(1, Math.max(0, (3.4 - h) / 2.4)), a = t.ash ? t.earth : t.grass;
        q = [0, 1, 2].map(n => { const m = a[n] + (t.rock[n] - a[n]) * s; return (m + (t.sand[n] - m) * shore) * (0.42 + 0.66 * Math.min(1.25, light)); });
      }
      d[k * 4] = q[0]; d[k * 4 + 1] = q[1]; d[k * 4 + 2] = q[2]; d[k * 4 + 3] = 255;
    }
    g.putImageData(img, 0, 0);
    g.fillStyle = "rgba(38,66,40,0.40)";
    for (let i = 0; i < treeCount; i++) g.fillRect((trees[i * 8 + 2] + HALF) / 4 - 0.6, (trees[i * 8 + 3] + HALF) / 4 - 0.6, 1.6, 1.6);
    return c;
  }
  overlay() {
    const { zones, world } = this.start, k = 2, c = document.createElement("canvas"); c.width = c.height = Z * k;
    const g = c.getContext("2d"), img = g.createImageData(Z * k, Z * k), d = img.data, at = (i, j) => zones[Math.min(Z - 1, Math.max(0, j)) * Z + Math.min(Z - 1, Math.max(0, i))];
    for (let y = 0, o = 0; y < Z * k; y++) for (let x = 0; x < Z * k; x++, o += 4) {
      const i = Math.floor(x / k), j = Math.floor(y / k), z = at(i, j); if (z === 255) continue;
      const risk = world.zones[z].risk, edge = at(i + 1, j) !== z || at(i - 1, j) !== z || at(i, j + 1) !== z || at(i, j - 1) !== z;
      if (risk === "pvp") { const hatch = (x + y) % 9 < 3; d[o] = 164; d[o + 1] = 40; d[o + 2] = 46; d[o + 3] = edge ? 235 : hatch ? 120 : 58; }
      else if (edge) { d[o] = 32; d[o + 1] = 52; d[o + 2] = 46; d[o + 3] = 92; }
    }
    g.putImageData(img, 0, 0);
    return c;
  }
  // Vus du ciel, les ruisseaux qui passent sous le Titan ne se voient pas : on ne garde que les bouts à ciel ouvert.
  daylit(rivers) {
    const g = this.start.ground, at = v => Math.max(0, Math.min(N - 1, Math.round((v + HALF) / 4))), out = [];
    for (const r of rivers) { let run = []; for (let i = 0; i < r.length; i += 4) { if (g[at(r[i + 1]) * N + at(r[i])] - r[i + 2] < 6) run.push(r[i], r[i + 1], r[i + 2], r[i + 3]); else { if (run.length > 4) out.push(run); run = []; } } if (run.length > 4) out.push(run); }
    return out;
  }
  trace() {
    const path = (list, stride) => { const p = new Path2D(); for (const r of list) for (let i = 0; i < r.length; i += stride) i ? p.lineTo(r[i], r[i + 1]) : p.moveTo(r[0], r[1]); return p; };
    return { main: path(this.w.paths.filter(p => p.main).map(p => p.pts), 3), small: path(this.w.paths.filter(p => !p.main).map(p => p.pts), 3), river: path(this.daylit(this.w.rivers), 4) };
  }
  mark() {
    const m = [], zone = id => this.w.zones.find(z => z.id === id);
    for (const p of this.w.places) if (!p.dungeon || p.kind === "town" || p.id === "sluice_square") m.push({ type: "place", name: p.name, x: p.p[0], y: p.p[1], big: p.kind === "town" || p.kind === "arena", note: zone(p.zone).name, zone: p.zone, go: [p.p[0] + 4, p.p[1] + 4], r: p.r });
    for (const a of this.w.arches) for (const [p, z, o] of [[a.a, a.zone_a, a.zone_b], [a.b, a.zone_b, a.zone_a]]) m.push({ type: "arch", name: "Arche-sœur", x: p[0], y: p[1], note: `Sa moitié se trouve ici : ${zone(o).name}`, zone: z, pair: a, go: [p[0] - Math.cos(p[3]) * 9, p[1] - Math.sin(p[3]) * 9, p[3]] });
    for (const d of this.w.doors) m.push({ type: "dungeon", id: d.id, name: d.name, x: d.p[0], y: d.p[1], note: `Donjon, ${zone(d.zone).name}`, zone: d.zone, go: [d.p[0] - Math.cos(d.p[3]) * 9, d.p[1] - Math.sin(d.p[3]) * 9, d.p[3]] });
    for (const r of this.w.ruins) m.push({ type: "ruin", name: r.name, x: r.p[0], y: r.p[1], note: `Ruine à explorer, ${zone(r.zone).name}`, zone: r.zone, go: [r.entrance[0], r.entrance[1], Math.atan2(r.p[1] - r.entrance[1], r.p[0] - r.entrance[0])] });
    for (const g of this.w.gates) m.push({ type: "gate", name: "Seuil", x: g.sill[0], y: g.sill[1], note: `Entrée de ${zone(g.zone).name}`, zone: g.to, go: [g.sill[0] - Math.cos(g.sill[3]) * 11, g.sill[1] - Math.sin(g.sill[3]) * 11, g.sill[3]] });
    const kinds = new Map(this.w.species.map(s => [s.id, s]));
    for (const h of this.w.herds) m.push({ type: "herd", name: kinds.get(h.species).name, x: h.graze[0], y: h.graze[1], note: `Troupeau de ${h.beasts.length}`, zone: h.zone, go: [h.graze[0] - 14, h.graze[1]] });
    for (const c of this.w.camps) m.push({ type: "camp", name: this.w.species[c.beasts[0][0]].name, x: c.p[0], y: c.p[1], note: `Niveau conseillé ${c.level}, ${c.beasts.length} créature${c.beasts.length > 1 ? "s" : ""}`, zone: c.zone, go: [c.p[0] - c.r - 8, c.p[1]] });
    for (const p of this.w.plots) m.push({ type: "plot", name: { house: "Terrain de maison", pen: "Enclos à louer", guild_hq: "Quartier de guilde" }[p.type] || "Terrain", x: p.p[0], y: p.p[1], note: `${Math.round(p.w)} × ${Math.round(p.d)} m`, zone: p.zone, go: [p.p[0] - Math.sin(p.yaw) * (p.d / 2 + 5), p.p[1] + Math.cos(p.yaw) * (p.d / 2 + 5)] });
    return m;
  }
  listen() {
    const down = new Map(); let moved = 0;
    this.c.addEventListener("pointerdown", e => { down.set(e.pointerId, [e.clientX, e.clientY]); this.c.setPointerCapture(e.pointerId); if (down.size === 1) moved = 0; });
    this.c.addEventListener("pointermove", e => {
      const p = down.get(e.pointerId); if (!p) return;
      const k = 1 / this.scale;
      if (down.size === 2) { const [a, b] = [...down.values()], was = Math.hypot(a[0] - b[0], a[1] - b[1]); p[0] = e.clientX; p[1] = e.clientY; this.zoom(Math.hypot(a[0] - b[0], a[1] - b[1]) / was, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); moved = 99; return; }
      const dx = e.clientX - p[0], dy = e.clientY - p[1]; moved += Math.abs(dx) + Math.abs(dy); this.x -= dx * k; this.y -= dy * k; p[0] = e.clientX; p[1] = e.clientY; this.draw();
    });
    const up = e => { if (down.delete(e.pointerId) && moved < 8 && e.type === "pointerup") this.tap(e); };
    this.c.addEventListener("pointerup", up); this.c.addEventListener("pointercancel", up);
    this.c.addEventListener("wheel", e => { e.preventDefault(); this.zoom(Math.exp(-Math.sign(e.deltaY) * 0.18), e.clientX, e.clientY); }, { passive: false });
  }
  zoom(k, cx, cy) {
    const b = this.c.getBoundingClientRect(), sx = cx - b.left - b.width / 2, sy = cy - b.top - b.height / 2, next = Math.max(0.09, Math.min(2.2, this.scale * k));
    this.x += sx / this.scale - sx / next; this.y += sy / this.scale - sy / next; this.scale = next; this.draw();
  }
  tap(e) {
    const b = this.c.getBoundingClientRect(), wx = this.x + (e.clientX - b.left - b.width / 2) / this.scale, wy = this.y + (e.clientY - b.top - b.height / 2) / this.scale;
    let best = 26 / this.scale, hit = null;
    for (const m of [...this.markers, ...this.packs()]) if (this.show.has(m.type)) { const d = Math.hypot(m.x - wx, m.y - wy); if (d < best) { best = d; hit = m; } }
    if (!hit && Math.abs(wx) < HALF && Math.abs(wy) < HALF) { const z = this.w.zones[this.start.zones[Math.round((wy + HALF) / 8) * Z + Math.round((wx + HALF) / 8)]]; if (z) hit = { type: "spot", name: z.name, note: `Niveaux ${z.levels[0]} à ${z.levels[1]}`, x: wx, y: wy, zone: z.id, go: [wx, wy] }; }
    this.pick = hit; this.onPick?.(hit); this.draw();
  }
  // Les meutes de nuit, là où elles sont à cette heure.
  packs() { return this.show.has("pack") ? this.live?.() || [] : []; }
  open(x, y) { const b = this.c.getBoundingClientRect(); this.scale = Math.max(0.12, Math.min(b.width, b.height) / 3700); this.x = Math.abs(x) < HALF ? x * 0.15 : 0; this.y = Math.abs(y) < HALF ? y * 0.15 : 0; this.pick = null; this.draw(); }
  field(g, w, h, scale, x, y) {
    g.save(); g.fillStyle = "#48767e"; g.fillRect(0, 0, w, h); g.translate(w / 2, h / 2); g.scale(scale, scale); g.translate(-x, -y);
    g.imageSmoothingEnabled = true; g.drawImage(this.base, -HALF - 2, -HALF - 2, 4036, 4036); g.drawImage(this.risk, -HALF - 4, -HALF - 4, 4040, 4040);
    g.lineJoin = g.lineCap = "round";
    g.strokeStyle = "#5f9aa0"; g.lineWidth = Math.max(5, 1.4 / scale); g.stroke(this.lines.river);
    g.strokeStyle = "rgba(44,38,28,.75)"; g.lineWidth = Math.max(9, 4 / scale); g.stroke(this.lines.main); g.strokeStyle = "#f3e6c4"; g.lineWidth = Math.max(6, 2.4 / scale); g.stroke(this.lines.main);
    g.setLineDash([14, 12]); g.strokeStyle = "#f3e6c4"; g.lineWidth = Math.max(4, 1.5 / scale); g.stroke(this.lines.small); g.setLineDash([]);
    g.restore();
  }
  glyph(g, m, x, y, k) {
    g.lineWidth = 1.5; g.strokeStyle = "#1b2b28";
    if (m.type === "place") { g.fillStyle = "#f7f1e1"; g.beginPath(); g.arc(x, y, (m.big ? 6 : 4.5) * k, 0, 7); g.fill(); g.stroke(); g.fillStyle = "#2f7d6b"; g.beginPath(); g.arc(x, y, (m.big ? 3 : 2) * k, 0, 7); g.fill(); }
    else if (m.type === "arch") { g.lineWidth = 6 * k; g.strokeStyle = "#1b2b28"; g.beginPath(); g.arc(x, y + 3 * k, 5.5 * k, Math.PI, 0); g.stroke(); g.lineWidth = 3.2 * k; g.strokeStyle = "#ffcf6e"; g.stroke(); }
    else if (m.type === "dungeon") { g.fillStyle = "#1b2b28"; g.strokeStyle = "#f7f1e1"; g.beginPath(); g.moveTo(x, y - 8 * k); g.lineTo(x + 7 * k, y); g.lineTo(x, y + 8 * k); g.lineTo(x - 7 * k, y); g.closePath(); g.fill(); g.stroke(); }
    else if (m.type === "ruin") { g.fillStyle = "#d9cba8"; g.beginPath(); g.moveTo(x - 5 * k, y + 4 * k); g.lineTo(x - 5 * k, y - 4 * k); g.lineTo(x - 1 * k, y - 1 * k); g.lineTo(x + 2 * k, y - 5 * k); g.lineTo(x + 5 * k, y + 1 * k); g.lineTo(x + 5 * k, y + 4 * k); g.closePath(); g.fill(); g.stroke(); }
    else if (m.type === "gate") { g.fillStyle = "#c2343c"; g.strokeStyle = "#fff"; g.beginPath(); g.moveTo(x, y - 7 * k); g.lineTo(x + 7 * k, y + 5 * k); g.lineTo(x - 7 * k, y + 5 * k); g.closePath(); g.fill(); g.stroke(); }
    else if (m.type === "camp") { g.fillStyle = "#7d2a2a"; g.strokeStyle = "#f7f1e1"; g.lineWidth = 1; g.beginPath(); g.arc(x, y, 4 * k, 0, 7); g.fill(); g.stroke(); }
    else if (m.type === "herd") { g.fillStyle = "#4f8f4a"; g.strokeStyle = "#f7f1e1"; g.lineWidth = 1; g.beginPath(); g.arc(x, y, 4 * k, 0, 7); g.fill(); g.stroke(); }
    else if (m.type === "pack") {  // un croissant : plein de couleur quand la meute marche, pâle quand elle dort
      g.fillStyle = "#14211f"; g.beginPath(); g.arc(x, y, 7 * k, 0, 7); g.fill(); g.strokeStyle = g.fillStyle = m.moons ? MOON[m.moons] : MOON[0]; g.stroke();
      g.beginPath(); g.arc(x, y, 4.4 * k, 0.9, 5.4); g.arc(x + 1.6 * k, y - 0.6 * k, 3.4 * k, 5.2, 1.1, true); g.closePath(); g.fill();
    }
    else if (m.type === "plot") { g.fillStyle = "#e3b04b"; g.fillRect(x - 4 * k, y - 4 * k, 8 * k, 8 * k); g.strokeRect(x - 4 * k, y - 4 * k, 8 * k, 8 * k); }
  }
  draw() {
    const b = this.c.getBoundingClientRect(), r = Math.min(2, devicePixelRatio || 1), W = b.width, H = b.height; if (!W) return;
    if (this.c.width !== Math.round(W * r) || this.c.height !== Math.round(H * r)) { this.c.width = Math.round(W * r); this.c.height = Math.round(H * r); }
    const g = this.g; g.setTransform(r, 0, 0, r, 0, 0);
    this.x = Math.max(-HALF, Math.min(HALF, this.x)); this.y = Math.max(-HALF, Math.min(HALF, this.y));
    this.field(g, W, H, this.scale, this.x, this.y);
    const px = x => (x - this.x) * this.scale + W / 2, py = y => (y - this.y) * this.scale + H / 2, k = Math.min(1.5, 0.8 + this.scale * 0.9), boxes = [];
    if (this.pick?.pair) { const a = this.pick.pair; g.strokeStyle = "#ffcf6e"; g.lineWidth = 2; g.setLineDash([6, 6]); g.beginPath(); g.moveTo(px(a.a[0]), py(a.a[1])); g.lineTo(px(a.b[0]), py(a.b[1])); g.stroke(); g.setLineDash([]); }
    const packs = this.packs(), picked = m => m === this.pick || (m.type === "pack" && m.pack === this.pick?.pack);
    for (const m of packs) {
      g.beginPath(); m.loop.forEach((p, i) => i ? g.lineTo(px(p[0]), py(p[1])) : g.moveTo(px(p[0]), py(p[1]))); g.closePath();
      g.setLineDash([7, 5]); g.lineWidth = picked(m) ? 5 : 3.4; g.strokeStyle = "rgba(20,33,31,.72)"; g.stroke(); g.lineWidth = picked(m) ? 3 : 1.7; g.strokeStyle = MOON[m.moons || m.worst]; g.globalAlpha = m.moons || picked(m) ? 1 : 0.6; g.stroke(); g.globalAlpha = 1; g.setLineDash([]);
    }
    for (const m of [...this.markers, ...packs]) { if (!this.show.has(m.type) || (m.type === "ruin" && this.scale < 0.13)) continue; const x = px(m.x), y = py(m.y); if (x < -20 || y < -20 || x > W + 20 || y > H + 20) continue; this.glyph(g, m, x, y, picked(m) ? k * 1.5 : k); boxes.push([x - 8, y - 8, x + 8, y + 8]); }
    g.textAlign = "center"; g.textBaseline = "middle"; g.lineJoin = "round";
    const text = (s, x, y, size, ink, halo, family) => {
      g.font = `${size}px ${family}`; const w = g.measureText(s).width / 2 + 3, box = [x - w, y - size * 0.6, x + w, y + size * 0.6];
      if (boxes.some(o => o[0] < box[2] && o[2] > box[0] && o[1] < box[3] && o[3] > box[1])) return false;
      boxes.push(box); g.lineWidth = 3.5; g.strokeStyle = halo; g.strokeText(s, x, y); g.fillStyle = ink; g.fillText(s, x, y); return true;
    };
    const title = "Marcellus, Georgia, serif", body = "Figtree, system-ui, sans-serif", small = W < 620;
    for (const m of this.markers) if (m.type === "place" && this.show.has("place") && (m.big || this.scale > 0.30)) text(m.name, px(m.x), py(m.y) + 15, small ? 12 : 13, "#142320", "rgba(250,245,230,.92)", body);
    for (const z of this.centres()) { const s = Math.max(small ? 13 : 15, Math.min(28, Math.sqrt(z.area) * this.scale * 0.055)); for (const dy of [0, 22, -22, 44]) if (text(z.name, px(z.x), py(z.y) + dy, s, z.risk === "pvp" ? "#fff2ee" : "#fffaf0", z.risk === "pvp" ? "rgba(112,22,30,.92)" : "rgba(24,46,42,.82)", title)) break; }
    if (this.scale > 0.55) { for (const m of this.markers) if (["ruin", "dungeon"].includes(m.type) && this.show.has(m.type)) text(m.name, px(m.x), py(m.y) + 15, 12, "#142320", "rgba(250,245,230,.9)", body); for (const a of this.w.subareas) text(a.name, px(a.p[0]), py(a.p[1]), 13, "#20332f", "rgba(250,245,230,.75)", title); }
    if (this.me) this.arrow(g, px(this.me.x), py(this.me.y), this.me.yaw, 11);
  }
  centres() {
    if (this.mid) return this.mid;
    const sum = this.w.zones.map(() => [0, 0, 0]), zones = this.start.zones;
    for (let k = 0; k < zones.length; k++) if (zones[k] !== 255) { const s = sum[zones[k]]; s[0] += k % Z; s[1] += Math.floor(k / Z); s[2]++; }
    return this.mid = this.w.zones.map((z, i) => ({ name: z.name, risk: z.risk, area: sum[i][2] * 64, x: sum[i][0] / sum[i][2] * 8 - HALF, y: sum[i][1] / sum[i][2] * 8 - HALF })).filter(z => z.area > 0).sort((a, b) => b.area - a.area);
  }
  arrow(g, x, y, yaw, s) { g.save(); g.translate(x, y); g.rotate(yaw); g.beginPath(); g.moveTo(s, 0); g.lineTo(-s * 0.75, s * 0.68); g.lineTo(-s * 0.35, 0); g.lineTo(-s * 0.75, -s * 0.68); g.closePath(); g.fillStyle = "#e8552f"; g.strokeStyle = "#fff"; g.lineWidth = 2; g.fill(); g.stroke(); g.restore(); }
  small(x, y, yaw) {
    const r = Math.min(2, devicePixelRatio || 1), W = this.mini.clientWidth; if (!W) return;
    if (this.mini.width !== W * r) this.mini.width = this.mini.height = W * r;
    const g = this.mg, s = W / 620; g.setTransform(r, 0, 0, r, 0, 0); this.field(g, W, W, s, x, y);
    for (const m of [...this.markers, ...(this.close?.(x, y) || [])]) { if (!["place", "arch", "dungeon", "ruin", "gate", "pack"].includes(m.type)) continue; const px = (m.x - x) * s + W / 2, py = (m.y - y) * s + W / 2; if (Math.hypot(px - W / 2, py - W / 2) < W / 2 + 6) this.glyph(g, m, px, py, 0.8); }
    this.arrow(g, W / 2, W / 2, yaw, 8);
  }
}
