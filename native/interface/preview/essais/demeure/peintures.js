// Les peintures de la salle d'essai : motifs des tissus et du papier, nuit derrière les fenêtres, grain des matières.
// Tout est dessiné ici au pinceau du canvas ; aucune image n'est chargée.

export const des = graine => () => { graine = Math.imul(graine ^ graine >>> 15, 0x2c1b3c6d) + 0x9e3779b9 | 0; const t = Math.imul(graine ^ graine >>> 13, 0x297a2d39); return ((t ^ t >>> 16) >>> 0) / 4294967296; };
export const ATLAS = 2048;
const TAU = Math.PI * 2;

function crosse(c, x, y, r, tours = 1.6, sens = 1) {              // la volute de vague, emblème du monde
  c.beginPath();
  for (let i = 0; i <= 60; i++) { const t = i / 60, a = sens * (-Math.PI * .15 + t * TAU * tours), k = r * (1 - t * .86); c.lineTo(x + Math.cos(a) * k, y + Math.sin(a) * k); }
  c.stroke();
}
function vagues(c, x, y, w, h, encre, trait) {
  c.strokeStyle = encre; c.lineWidth = trait; c.lineCap = "round";
  for (const [px, py, r, s] of [[.42, .34, .3, 1], [.66, .56, .2, 1], [.3, .72, .16, 1]]) {
    crosse(c, x + w * px, y + h * py, w * r, 1.35, s);
    c.beginPath(); c.moveTo(x + w * (px + r * .98), y + h * py - w * r * .2);
    c.bezierCurveTo(x + w * (px + r * 1.05), y + h * py + w * r * 1.1, x + w * (px - r * .4), y + h * py + w * r * 1.5, x + w * (px - r * 1.5), y + h * py + w * r * 1.25); c.stroke();
  }
}
function degrade(c, x0, y0, x1, y1, ...couleurs) { const g = c.createLinearGradient(x0, y0, x1, y1); couleurs.forEach((k, i) => g.addColorStop(i / (couleurs.length - 1), k)); return g; }
function patine(c, w, h, d, force) {                                // usure légère, pour que rien ne soit un aplat
  for (let i = 0; i < w * h / 900; i++) { const v = d() < .5 ? 0 : 255, r = 2 + d() * 16; c.fillStyle = `rgba(${v},${v},${v},${d() * force})`; c.beginPath(); c.ellipse(d() * w, d() * h, r, r * (.2 + d() * .5), d() * 3, 0, TAU); c.fill(); }
}
function lignes(c, x, y, w, h, n, encre, d, trait = 2) {            // une écriture qu'on ne lit pas
  c.strokeStyle = encre; c.lineWidth = trait;
  for (let i = 0; i < n; i++) { const yy = y + h * (i + .5) / n, fin = x + w * (.7 + d() * .3); c.beginPath(); c.moveTo(x, yy); for (let q = x; q < fin; q += 5) c.lineTo(q, yy + (d() - .5) * h / n * .5); c.stroke(); }
}

const MOTIFS = {
  tapis: [0, 0, 1240, 880, (c, w, h) => {
    c.fillStyle = "#7c1f22"; c.fillRect(0, 0, w, h);
    for (const [m, k, t] of [[16, "#d9a24b", 10], [40, "#3c1218", 22], [70, "#e3b566", 5], [118, "#d9a24b", 6]]) { c.strokeStyle = k; c.lineWidth = t; c.strokeRect(m, m, w - 2 * m, h - 2 * m); }
    c.fillStyle = "#c8542c"; c.fillRect(124, 124, w - 248, h - 248); c.fillStyle = degrade(c, 0, 0, w, h, "#a8361f55", "#e07a3055", "#8d2a2455"); c.fillRect(124, 124, w - 248, h - 248);
    c.lineWidth = 6; for (let i = 0; i < 30; i++) for (const y of [94, h - 94]) { c.strokeStyle = i % 2 ? "#e3b566" : "#e8c98d"; crosse(c, 94 + (w - 188) * (i + .5) / 30, y, 13, 1.1, i % 2 ? 1 : -1); }
    for (let i = 0; i < 18; i++) for (const x of [94, w - 94]) { c.strokeStyle = i % 2 ? "#e3b566" : "#e8c98d"; crosse(c, x, 130 + (h - 260) * (i + .5) / 18, 13, 1.1, i % 2 ? 1 : -1); }
    c.save(); c.translate(w / 2, h / 2);
    for (let i = 0; i < 24; i++) { c.save(); c.rotate(i * TAU / 24); c.fillStyle = i % 2 ? "#f0b545" : "#f6d48a"; c.beginPath(); c.moveTo(150, -(i % 2 ? 24 : 15)); c.quadraticCurveTo(220, 0, i % 2 ? 300 : 246, 0); c.quadraticCurveTo(220, 6, 150, i % 2 ? 24 : 15); c.fill(); c.restore(); }
    c.fillStyle = "#f0b545"; c.beginPath(); c.arc(0, 0, 140, 0, TAU); c.fill(); c.fillStyle = "#8d2a24"; c.beginPath(); c.arc(0, 0, 122, 0, TAU); c.fill(); c.strokeStyle = "#f6d48a"; c.lineWidth = 14; c.lineCap = "round"; crosse(c, 0, 0, 92, 1.8);
    c.restore();
    c.strokeStyle = "#f0c878"; c.lineWidth = 7; for (const [sx, sy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) { const x = w / 2 + sx * (w / 2 - 205), y = h / 2 + sy * (h / 2 - 200); crosse(c, x, y, 52, 1.6, sx * sy); c.beginPath(); c.arc(x, y, 66, 0, TAU); c.stroke(); }
    c.globalAlpha = .07; c.strokeStyle = "#000"; c.lineWidth = 1; for (let y = 0; y < h; y += 4) { c.beginPath(); c.moveTo(0, y); c.lineTo(w, y); c.stroke(); } c.globalAlpha = 1;
  }],
  serment: [1250, 0, 380, 760, (c, w, h, d) => {
    c.fillStyle = degrade(c, 0, 0, 0, h, "#2f3272", "#242657", "#1a1b42"); c.fillRect(0, 0, w, h); c.strokeStyle = "#c9a052"; c.lineWidth = 10; c.strokeRect(16, -20, w - 32, h + 60);
    c.save(); c.translate(w / 2, h * .42); c.strokeStyle = "#d9b468"; c.fillStyle = "#d9b468"; c.lineWidth = 13; c.lineCap = "round";
    c.beginPath(); c.moveTo(0, -78); c.lineTo(0, 74); c.moveTo(-38, -48); c.lineTo(38, -48); c.stroke(); c.beginPath(); c.arc(0, -92, 15, 0, TAU); c.stroke(); c.beginPath(); c.arc(0, 8, 68, .35, Math.PI - .35); c.stroke();
    for (let i = 0; i < 9; i++) { const a = -Math.PI / 2 + (i + .5) * TAU / 9; c.lineWidth = 7; c.beginPath(); c.arc(Math.cos(a) * 128, Math.sin(a) * 128, 17, 0, TAU); c.stroke(); } c.restore();
  }],
  abysses: [1640, 0, 380, 760, (c, w, h, d) => {
    c.fillStyle = degrade(c, 0, 0, 0, h, "#1f6fae", "#1a4580", "#101d44", "#0a1230"); c.fillRect(0, 0, w, h); c.strokeStyle = "#0b1330"; c.lineWidth = 16; c.strokeRect(6, -20, w - 12, h + 60);
    c.strokeStyle = "#8fe6d8"; c.lineCap = "round"; c.lineWidth = 17; crosse(c, w / 2, h * .36, 104, 2.3); c.lineWidth = 6; crosse(c, w / 2, h * .36, 128, .8);
    c.lineWidth = 5; for (let k = 0; k < 4; k++) { c.globalAlpha = .9 - k * .18; c.beginPath(); for (let x = 20; x <= w - 20; x += 6) c.lineTo(x, h * (.66 + k * .05) + Math.sin(x * .045 + k) * 13); c.stroke(); } c.globalAlpha = 1;
    for (let i = 0; i < 60; i++) { c.fillStyle = `rgba(190,240,235,${d() * .5})`; c.beginPath(); c.arc(d() * w, d() * h, 1 + d() * 2.5, 0, TAU); c.fill(); }
  }],
  affranchis: [1250, 770, 480, 340, (c, w, h, d) => {
    c.fillStyle = degrade(c, 0, 0, w, h, "#d8622b", "#c14a1f", "#a83c1b"); c.fillRect(0, 0, w, h);
    c.strokeStyle = "#f5e2b8"; c.lineWidth = 26; c.beginPath(); c.arc(w * .42, h * .5, 82, .5, TAU - .75); c.stroke();
    c.strokeStyle = "#5b1a10"; c.lineWidth = 13; c.lineCap = "round"; for (let i = 0; i < 3; i++) { c.beginPath(); c.moveTo(w * .27, h * .66 - i * 8); c.quadraticCurveTo(w * .5, h * (.62 - i * .1), w * (.6 + i * .06), h * (.26 + i * .05)); c.stroke(); }
  }],
  toile: [1740, 770, 300, 600, (c, w, h, d) => {
    c.fillStyle = "#c6ae83"; c.fillRect(0, 0, w, h); c.globalAlpha = .16; for (let i = 0; i < 5; i++) { c.fillStyle = degrade(c, w * i / 5, 0, w * (i + 1) / 5, 0, "#fff0", "#fff", "#2a1a08", "#2a1a0800"); c.fillRect(w * i / 5, 0, w / 5, h); } c.globalAlpha = 1;
    c.strokeStyle = "#7d6540"; c.lineWidth = 3; c.setLineDash([9, 7]); c.strokeRect(14, -20, w - 28, h + 8); c.setLineDash([]);
    c.save(); c.translate(w * .62, h * .68); c.rotate(.08); c.fillStyle = "#b39561"; c.fillRect(-38, -48, 76, 96); c.strokeStyle = "#5e4826"; c.lineWidth = 4; for (let i = 0; i < 11; i++) for (const s of [-1, 1]) { c.beginPath(); c.moveTo(s * 32, -44 + i * 9); c.lineTo(s * 45, -41 + i * 9); c.stroke(); } c.restore();
  }],
  etendard: [0, 890, 420, 560, (c, w, h, d) => {
    c.fillStyle = "#cfe0da"; c.fillRect(0, 0, w, h); for (let i = 0; i < 26; i++) { c.fillStyle = ["#f1c9d8", "#b7ead9", "#c3c8f0", "#f3e6c4", "#9fd9cf"][i % 5] + "66"; c.beginPath(); c.ellipse(d() * w, d() * h, 40 + d() * 90, 16 + d() * 40, d() * 3, 0, TAU); c.fill(); }
    vagues(c, w * .1, h * .12, w * .8, h * .74, "#20696a", 13); c.strokeStyle = "#c9a052"; c.lineWidth = 12; c.strokeRect(10, -20, w - 20, h + 60);
  }],
  carte: [430, 890, 800, 480, (c, w, h, d) => {
    c.fillStyle = "#c9a86c"; c.fillRect(0, 0, w, h);
    c.strokeStyle = "#7a5a30"; c.lineWidth = 3; for (let k = 0; k < 9; k++) { c.globalAlpha = .55; c.beginPath(); for (let x = 0; x <= w; x += 8) c.lineTo(x, h * (k + .5) / 9 + Math.sin(x * .017 + k * 1.7) * 16 + Math.sin(x * .05 + k) * 5); c.stroke(); } c.globalAlpha = 1;
    c.strokeStyle = "#4d3318"; c.lineWidth = 4; for (let i = 0; i < 26; i++) { const x = d() * w, y = d() * h, s = 10 + d() * 16; c.beginPath(); c.moveTo(x - s, y + s); c.lineTo(x, y - s * .6); c.lineTo(x + s, y + s); c.stroke(); }
    c.fillStyle = "#2f6f73"; for (let i = 0; i < 9; i++) { c.beginPath(); c.arc(d() * w, d() * h, 7, 0, TAU); c.fill(); }
  }],
  page: [430, 1380, 260, 420, (c, w, h, d) => { c.fillStyle = "#dcc391"; c.fillRect(0, 0, w, h); lignes(c, 34, 46, w - 60, h - 90, 13, "#4a2f18", d, 3); c.fillStyle = "#9c2a22"; c.beginPath(); c.arc(w - 58, h - 40, 15, 0, TAU); c.fill(); }],
  dossier: [0, 1460, 420, 420, (c, w, h, d) => {
    c.fillStyle = "#24285c"; c.fillRect(0, 0, w, h); for (let i = 0; i < 110; i++) { c.fillStyle = `rgba(233,220,175,${.25 + d() * .7})`; c.beginPath(); c.arc(d() * w, d() * h, .8 + d() * 2, 0, TAU); c.fill(); }
    const P = [[.5, .2], [.72, .36], [.66, .62], [.5, .78], [.33, .6], [.28, .36], [.5, .5]].map(([x, y]) => [x * w, y * h]); c.strokeStyle = "#d9b468"; c.lineWidth = 4; c.beginPath(); for (const [x, y] of [P[0], P[1], P[2], P[3], P[4], P[5], P[0], P[6], P[3]]) c.lineTo(x, y); c.stroke(); c.beginPath(); c.moveTo(...P[5]); c.lineTo(...P[6]); c.lineTo(...P[2]); c.stroke();
    c.fillStyle = "#f3dfa4"; for (const [x, y] of P) { c.beginPath(); c.arc(x, y, 9, 0, TAU); c.fill(); }
  }],
  papier: [700, 1380, 720, 300, (c, w, h, d) => {
    c.fillStyle = degrade(c, 0, 0, 0, h, "#b8301f", "#e2492c", "#e2492c", "#b8301f"); c.fillRect(0, 0, w, h); c.strokeStyle = "#f8d79a"; c.lineCap = "round";
    for (let i = 0; i < 4; i++) { const x = w * (i + .5) / 4; c.lineWidth = 11; crosse(c, x, h * .46, 48, 1.5, i % 2 ? 1 : -1); c.lineWidth = 8; for (let k = 0; k < 3; k++) { c.beginPath(); c.arc(x, h * .46, 66 + k * 18, .5 + k * .2, 2.4 + k * .1); c.stroke(); } }
    c.globalAlpha = .28; c.strokeStyle = "#5b1208"; c.lineWidth = 3; for (let y = 10; y < h; y += 20) { c.beginPath(); c.moveTo(0, y); c.lineTo(w, y); c.stroke(); } c.globalAlpha = 1;
  }],
  plateau: [700, 1690, 560, 340, (c, w, h, d) => {
    c.fillStyle = degrade(c, 0, 0, w, 0, "#c79d66", "#d8b27b", "#c4975e"); c.fillRect(0, 0, w, h); c.globalAlpha = .22; c.strokeStyle = "#6b4520"; c.lineWidth = 2; for (let i = 0; i < 44; i++) { const y = d() * h; c.beginPath(); for (let x = 0; x <= w; x += 20) c.lineTo(x, y + Math.sin(x * .012 + i) * 6); c.stroke(); } c.globalAlpha = 1;
    c.strokeStyle = "#a8503a"; c.lineWidth = 6; c.strokeRect(22, 22, w - 44, h - 44); c.lineCap = "round"; crosse(c, w / 2, h / 2, 62, 1.7); c.beginPath(); c.arc(w / 2, h / 2, 82, 0, TAU); c.stroke(); for (const s of [-1, 1]) for (let k = 0; k < 3; k++) { c.beginPath(); c.arc(w / 2 + s * 170, h / 2 + 30, 26 + k * 18, Math.PI, TAU); c.stroke(); }
  }],
  plaque: [1270, 1690, 300, 200, (c, w, h, d) => { c.fillStyle = "#a9803c"; c.fillRect(0, 0, w, h); c.strokeStyle = "#5c3d14"; c.lineWidth = 7; c.strokeRect(12, 12, w - 24, h - 24); lignes(c, 40, 34, w - 80, h - 68, 4, "#4a2f0f", d, 5); }],
  tasse: [1430, 1380, 300, 300, (c, w, h) => { c.fillStyle = "#9ed3c1"; c.fillRect(0, 0, w, h); vagues(c, 0, 30, w * .8, h * .8, "#2f6d63", 10); c.fillStyle = "#d9b468"; c.fillRect(0, 14, w, 12); }],
};
export const zone = nom => { const [x, y, w, h] = MOTIFS[nom]; return [(x + 1.5) / ATLAS, (y + 1.5) / ATLAS, (x + w - 1.5) / ATLAS, (y + h - 1.5) / ATLAS]; };

export function atlas() {
  const t = document.createElement("canvas"); t.width = t.height = ATLAS; const c = t.getContext("2d");
  let n = 0;
  for (const [x, y, w, h, peindre] of Object.values(MOTIFS)) { const d = des(++n * 77); c.save(); c.translate(x, y); c.beginPath(); c.rect(0, 0, w, h); c.clip(); peindre(c, w, h, d); patine(c, w, h, d, .035); c.restore(); }
  return t;
}

// La ville endormie, tout autour : x fait le tour de l'horizon, y va de +40° (haut) à −50° (bas).
export function nuit() {
  const W = 2048, H = 1024, t = document.createElement("canvas"); t.width = W; t.height = H; const c = t.getContext("2d"), d = des(41), hz = H * 40 / 90;
  c.fillStyle = degrade(c, 0, 0, 0, hz, "#0b1330", "#172350", "#33407e", "#5b5f9c", "#8a7ea6"); c.fillRect(0, 0, W, hz + 2);
  for (let i = 0; i < 520; i++) { const y = d() * d() * hz; c.fillStyle = `rgba(226,232,255,${(.25 + d() * .7) * (1 - y / hz)})`; c.beginPath(); c.arc(d() * W, y, .5 + d() * 1.1, 0, TAU); c.fill(); }
  const lune = [W * .18, H * .2], g = c.createRadialGradient(...lune, 20, ...lune, 330); g.addColorStop(0, "#fff4d6"); g.addColorStop(.09, "#dcdffa88"); g.addColorStop(.35, "#97a4e02e"); g.addColorStop(1, "#97a4e000"); c.fillStyle = g; c.fillRect(0, 0, W, hz);
  c.fillStyle = "#fff6df"; c.beginPath(); c.arc(...lune, 34, 0, TAU); c.fill();
  for (let i = 0; i < 26; i++) { const x = d() * W, y = hz * (.45 + d() * .5), r = 90 + d() * 220, k = c.createRadialGradient(x, y, 0, x, y, r); k.addColorStop(0, "#a69cc42a"); k.addColorStop(1, "#a69cc400"); c.save(); c.translate(0, y * .82); c.scale(1, .18); c.translate(0, 0); c.fillStyle = k; c.fillRect(x - r, y - r, 2 * r, 2 * r); c.restore(); }
  const mer = degrade(c, 0, hz, 0, H, "#6e6b98", "#2f3a6c", "#182349", "#0d1532"); c.fillStyle = mer; c.fillRect(0, hz, W, H - hz);
  for (let i = 0; i < 900; i++) { const y = hz + d() ** 1.7 * H * .3, loin = (y - hz) / (H * .3), x = lune[0] + (d() + d() - 1) * (40 + loin * 170); c.fillStyle = `rgba(236,232,255,${(1 - loin) * .5 * d()})`; c.fillRect(x, y, 6 + d() * 26 * (1 - loin * .5), 1.3); }
  const mont = (base, ampl, k, encre) => { c.fillStyle = encre; c.beginPath(); c.moveTo(0, H); for (let x = 0; x <= W; x += 8) { const a = x / W * TAU; c.lineTo(x, base - ampl * (Math.sin(a * 3 + k) + .6 * Math.sin(a * 7 + k * 2) + .3 * Math.sin(a * 17 + k * 5) + 1) * .5 * Math.min(1, Math.max(0, Math.abs(x / W - .18) * 6 - .5))); } c.lineTo(W, H); c.fill(); };
  mont(hz + 14, 84, 1, "#59598c"); mont(hz + 26, 60, 4, "#3d4377");
  // Toits de plus en plus proches et sombres, avec leurs fenêtres allumées.
  for (let rang = 0; rang < 9; rang++) {
    const f = rang / 8, base = hz + 34 + f ** 1.25 * H * .52, s = 26 + f * 128, encre = `rgb(${54 - f * 40},${58 - f * 40},${104 - f * 66})`, clair = `rgb(${84 - f * 52},${88 - f * 50},${140 - f * 76})`;
    for (let x = -s + d() * s; x < W + s; x += s * (1.1 + d() * .9)) {
      const w = s * (.9 + d() * .8), h = s * (.5 + d() * .7), y = base + (d() - .5) * s * .5, pose = X => {
        c.fillStyle = encre; c.fillRect(X - w * .36, y - h * .5, w * .72, H - y + h);
        c.fillStyle = clair; c.beginPath(); c.moveTo(X - w * .62, y - h * .42); c.quadraticCurveTo(X - w * .3, y - h * .62, X - w * .14, y - h * 1.05); c.lineTo(X + w * .14, y - h * 1.05); c.quadraticCurveTo(X + w * .3, y - h * .62, X + w * .62, y - h * .42); c.quadraticCurveTo(X, y - h * .56, X - w * .62, y - h * .42); c.fill();
        c.strokeStyle = encre; c.lineWidth = 1 + f * 2; for (let q = -5; q <= 5; q++) { c.beginPath(); c.moveTo(X + q * w * .024, y - h * 1.04); c.lineTo(X + q * w * .1, y - h * .5); c.stroke(); }
      };
      const lit = [...Array(3)].map(() => [d(), d(), d()]); pose(x); if (x < s) pose(x + W); if (x > W - s) pose(x - W);
      for (const [i, [a, b, e]] of lit.entries()) if (a < .62) { const fw = s * .1, fh = s * .15, fx = x + (i - 1) * w * .22, fy = y - h * .22 + b * h * .1, l = c.createRadialGradient(fx, fy, 0, fx, fy, s * .5); l.addColorStop(0, `rgba(255,176,86,${.34 + e * .25})`); l.addColorStop(1, "rgba(255,150,60,0)"); c.fillStyle = l; c.fillRect(fx - s * .5, fy - s * .5, s, s); c.fillStyle = e > .4 ? "#ffd592" : "#ffb35e"; c.fillRect(fx - fw / 2, fy - fh / 2, fw, fh); c.fillStyle = encre; c.fillRect(fx - fw * .06, fy - fh / 2, fw * .12, fh); c.fillRect(fx - fw / 2, fy - fh * .06, fw, fh * .12); }
    }
    const voile = c.createLinearGradient(0, base - s, 0, base + s * .4); voile.addColorStop(0, "#8f8fc000"); voile.addColorStop(1, `rgba(112,116,176,${.2 * (1 - f)})`); c.fillStyle = voile; c.fillRect(0, base - s, W, s * 1.4);
  }
  return t;
}

// Grain répété : R nuage doux, G grain fin, B crêtes, A cellules.
export function grain(N = 256) {
  const d = des(9), out = new Uint8Array(N * N * 4), lisse = t => t * t * (3 - 2 * t);
  const nappe = (n, octaves) => {
    const s = new Float32Array(N * N); let poids = 1, total = 0;
    for (let o = 0; o < octaves; o++, n *= 2, poids *= .55) {
      const g = Float32Array.from({ length: n * n }, d); total += poids;
      for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const u = x * n / N, v = y * n / N, i = u | 0, j = v | 0, a = lisse(u - i), b = lisse(v - j), I = (i + 1) % n, J = (j + 1) % n; s[y * N + x] += poids * ((g[j * n + i] * (1 - a) + g[j * n + I] * a) * (1 - b) + (g[J * n + i] * (1 - a) + g[J * n + I] * a) * b); }
    }
    return s.map(v => v / total);
  };
  const etale = s => { let a = 1, b = 0; for (const v of s) { a = Math.min(a, v); b = Math.max(b, v); } return s.map(v => (v - a) / (b - a)); };
  const [r, g, b, a] = [etale(nappe(4, 5)), etale(nappe(64, 2)), etale(nappe(8, 4)), etale(nappe(32, 1))];
  for (let i = 0; i < N * N; i++) { out[i * 4] = r[i] * 255; out[i * 4 + 1] = g[i] * 255; out[i * 4 + 2] = Math.abs(b[i] * 2 - 1) * 255; out[i * 4 + 3] = a[i] * 255; }
  return { N, out };
}
