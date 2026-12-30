// Volumes provisoires de la page d'essai : 21 meubles à leur largeur et leur profondeur vraies. Le jeu montre les vrais modèles.
//
// Repère d'un meuble : x sa largeur, y la hauteur, z sa profondeur, la face vers +z ; en mètres. Rien ne sort de son emprise.
import { des, zone } from "./peintures.js";

const TAU = Math.PI * 2, { sin, cos, hypot, abs, min, max } = Math;
export const GENRE = { uni: 0, bois: 1, tissu: 2, pierre: 3, metal: 4, nacre: 5, cristal: 6, lueur: 7, peint: 8, papier: 9, feu: 10, feuille: 11, mur: 20, sol: 21, ciel: 22, shoji: 23 };

// matière : genre, couleur, rugosité, éclat propre
export const M = {
  chene: ["bois", "#8a5c36", .5], noyer: ["bois", "#55331f", .45], ebene: ["bois", "#35211a", .42], blond: ["bois", "#c69a63", .5], acajou: ["bois", "#743a22", .42],
  laiton: ["metal", "#dcab52", .26], cuivre: ["metal", "#cf7d4e", .3], fer: ["metal", "#6a6d72", .42], pierre: ["pierre", "#a29a88", .85], ardoise: ["pierre", "#46535f", .6], brique: ["pierre", "#a8492d", .8], suie: ["uni", "#17100d", .95],
  marine: ["tissu", "#343a80", .9], lin: ["tissu", "#c4ab7e", .95], jaune: ["tissu", "#d8a850", .9], rouge: ["tissu", "#9c2c26", .9], sarcelle: ["tissu", "#1f7470", .9],
  corail: ["uni", "#d9543f", .5], nacre: ["nacre", "#f2e4e6", .2], perle: ["nacre", "#fbf5ee", .12], sel: ["cristal", "#f2aaa2", .2], glace: ["cristal", "#8fded6", .15], jade: ["cristal", "#3fc7a6", .12],
  ecume: ["uni", "#a4d6c5", .14], the: ["uni", "#9a4a1c", .08], cire: ["uni", "#f0e2c4", .5], cuir: ["uni", "#6a2f1e", .5], papier: ["uni", "#dcc391", .9], feuille: ["feuille", "#5f9a3a", .6],
};
const rvb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));

export const norme = v => { const l = hypot(...v) || 1; return v.map(x => x / l); };
export const vect = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const moins = (a, b) => a.map((v, i) => v - b[i]), mele = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);

export class Forme {
  constructor() { this.octets = new DataView(new ArrayBuffer(44 * 4096)); this.n = 0; this.i = []; this.pile = [[1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]]; this.lumieres = []; this.en("chene"); }
  en(matiere, eclat = 0, teinte) { const [g, c, r] = Array.isArray(matiere) ? matiere : M[matiere]; this.rvb = rvb(teinte || c); this.fil = false; this.par = [GENRE[g], r * 255, g === "metal" ? 255 : 0, min(255, eclat * 16)]; return this; }
  // ---- placement : dans(x, y, z, options, dessin)
  dans(x, y, z, { tx = 0, ty = 0, tz = 0, k = 1 } = {}, dessin) {
    const m = this.pile[this.pile.length - 1], [a, b, c] = [tx, ty, tz].map(d => d * Math.PI / 180), [kx, ky, kz] = Array.isArray(k) ? k : [k, k, k];
    const X = [cos(b) * cos(c), cos(b) * sin(c), -sin(b)], Y = [sin(a) * sin(b) * cos(c) - cos(a) * sin(c), sin(a) * sin(b) * sin(c) + cos(a) * cos(c), sin(a) * cos(b)], Z = [cos(a) * sin(b) * cos(c) + sin(a) * sin(c), cos(a) * sin(b) * sin(c) - sin(a) * cos(c), cos(a) * cos(b)];
    const l = [X.map(v => v * kx), Y.map(v => v * ky), Z.map(v => v * kz), [x, y, z]], app = ([p, q, r]) => [0, 1, 2].map(i => m[i] * p + m[3 + i] * q + m[6 + i] * r);
    this.pile.push([...app(l[0]), ...app(l[1]), ...app(l[2]), ...app(l[3]).map((v, i) => v + m[9 + i])]); dessin(this); this.pile.pop(); return this;
  }
  point(p, n, t = p) {
    const m = this.pile[this.pile.length - 1]; if ((this.n + 1) * 44 > this.octets.byteLength) { const v = new Uint8Array(this.octets.byteLength * 2); v.set(new Uint8Array(this.octets.buffer)); this.octets = new DataView(v.buffer); }
    const o = this.n * 44, d = this.octets, P = [0, 1, 2].map(i => m[i] * p[0] + m[3 + i] * p[1] + m[6 + i] * p[2] + m[9 + i]), N = norme([0, 1, 2].map(i => m[i] * n[0] / (m[0] ** 2 + m[1] ** 2 + m[2] ** 2) + m[3 + i] * n[1] / (m[3] ** 2 + m[4] ** 2 + m[5] ** 2) + m[6 + i] * n[2] / (m[6] ** 2 + m[7] ** 2 + m[8] ** 2)));
    [...P, ...N, ...t].forEach((v, i) => d.setFloat32(o + i * 4, v, true)); this.rvb.forEach((v, i) => d.setUint8(o + 36 + i, v)); this.par.forEach((v, i) => d.setUint8(o + 40 + i, v)); d.setUint8(o + 39, this.fil ? 0 : 255);
    return this.n++;
  }
  face(pts, n, tex = p => p) { n ||= norme(vect(moins(pts[1], pts[0]), moins(pts[2], pts[0]))); const d = pts.map(p => this.point(p, n, tex(p))); for (let i = 2; i < d.length; i++) this.i.push(d[0], d[i - 1], d[i]); return this; }
  // Pavé posé sur y, centré en x et z, aux arêtes adoucies. Le grain suit sa plus grande longueur.
  boite(x, y, z, w, h, d, b = .006) {
    const [a, e, f] = [w / 2, h / 2, d / 2], c = [x, y + e, z]; b = min(b, a * .45, e * .45, f * .45); const g = this.n * .371 % 7;
    const tex = w >= h && w >= d ? p => [p[0] + g, p[1] + g, p[2]] : h >= d ? p => [p[1] + g, p[0] + g, p[2]] : p => [p[2] + g, p[1] + g, p[0]], D = [a, e, f], pt = v => v.map((k, i) => k + c[i]);
    for (let k = 0; k < 3; k++) for (const s of [-1, 1]) {
      const [u, v] = [(k + 1) % 3, (k + 2) % 3], n = [0, 0, 0]; n[k] = s;
      this.face([[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([p, q]) => { const r = [0, 0, 0]; r[k] = s * D[k]; r[u] = p * (D[u] - b); r[v] = q * (D[v] - b); return pt(r); }), n, tex);
      for (const t of [-1, 1]) { const m = [0, 0, 0]; m[k] = s; m[u] = t; this.face([[0, -1], [1, -1], [1, 1], [0, 1]].map(([p, q]) => { const r = [0, 0, 0]; r[k] = s * (D[k] - (p ? b : 0)); r[u] = t * (D[u] - (p ? 0 : b)); r[v] = q * (D[v] - b); return pt(r); }), norme(m), tex); }
    }
    for (const p of [-1, 1]) for (const q of [-1, 1]) for (const r of [-1, 1]) this.face([[0, 1, 1], [1, 0, 1], [1, 1, 0]].map(o => pt([p, q, r].map((s, i) => s * (D[i] - o[i] * b)))), norme([p, q, r]), tex);
    return this;
  }
  // Surface tournée autour de y : profil [rayon, hauteur]. Un angle vif garde son arête.
  tour(profil, n = 20, x = 0, z = 0, uv = null) {
    const seg = profil.slice(1).map((p, i) => { const [r0, y0] = profil[i], l = hypot(p[0] - r0, p[1] - y0) || 1; return [(p[1] - y0) / l, -(p[0] - r0) / l]; }); let long = 0;
    for (let i = 0; i < seg.length; i++) {
      const doux = (j, k) => { const o = seg[k]; return o && o[0] * seg[j][0] + o[1] * seg[j][1] > .72 ? norme([o[0] + seg[j][0], o[1] + seg[j][1]]) : seg[j]; }, bas = doux(i, i - 1), haut = doux(i, i + 1), l0 = long; long += hypot(profil[i + 1][0] - profil[i][0], profil[i + 1][1] - profil[i][1]);
      const tete = this.n;
      for (let k = 0; k <= n; k++) { const a = k / n * TAU, c = cos(a), s = sin(a); for (const [[r, y], q, l, v] of [[profil[i], bas, l0, i], [profil[i + 1], haut, long, i + 1]]) this.point([x + r * c, y, z + r * s], [q[0] * c, q[1], q[0] * s], uv ? [uv[0] + (uv[2] - uv[0]) * ((k / n * 1.0) % 1.0001), uv[3] + (uv[1] - uv[3]) * v / seg.length, 0] : [l, r * a, 0]); }
      for (let k = 0; k < n; k++) { const o = tete + k * 2; this.i.push(o, o + 1, o + 3, o, o + 3, o + 2); }
    }
    return this;
  }
  boule(x, y, z, r, n = 14, k = 1) { const p = []; for (let i = 0; i <= n / 2; i++) { const a = -Math.PI / 2 + i / (n / 2) * Math.PI; p.push([cos(a) * r, y + sin(a) * r * k]); } return this.tour(p, n, x, z); }
  // Tube le long de points, adouci en courbe si `lisse`.
  tube(pts, rayon, n = 8, lisse = 0) {
    if (lisse) { const q = []; for (let i = 0; i < pts.length - 1; i++) { const [a, b, c, d] = [pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(pts.length - 1, i + 2)]]; for (let k = 0; k < lisse; k++) { const t = k / lisse; q.push(b.map((_, j) => .5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t ** 3))); } } q.push(pts[pts.length - 1]); pts = q; }
    let h = null, long = 0; const tete = this.n, m = pts.length, R = typeof rayon === "function" ? rayon : () => rayon;
    for (let i = 0; i < m; i++) {
      const t = norme(moins(pts[min(m - 1, i + 1)], pts[max(0, i - 1)])); h ||= abs(t[1]) < .9 ? [0, 1, 0] : [1, 0, 0]; const e = norme(vect(t, h)), f = vect(e, t); h = f; if (i) long += hypot(...moins(pts[i], pts[i - 1])); const r = R(i / (m - 1));
      for (let k = 0; k <= n; k++) { const a = k / n * TAU, o = e.map((v, j) => v * cos(a) + f[j] * sin(a)); this.point(pts[i].map((v, j) => v + o[j] * r), o, [long, a * r, 0]); }
    }
    for (let i = 0; i < m - 1; i++) for (let k = 0; k < n; k++) { const a = tete + i * (n + 1) + k, b = a + n + 1; this.i.push(a, b, b + 1, a, b + 1, a + 1); }
    for (const [i, s] of [[0, -1], [m - 1, 1]]) if (R(i ? 1 : 0) > .002) { const t = norme(moins(pts[min(m - 1, i + 1)], pts[max(0, i - 1)])).map(v => v * s), o = tete + i * (n + 1), c = this.point(pts[i], t), bord = []; for (let k = 0; k < n; k++) bord.push(this.point(pts[i].map((v, j) => v + (this.lu(o + k)[j] - this.monde(pts[i])[j])), t)); for (let k = 0; k < n; k++) this.i.push(c, bord[k], bord[(k + 1) % n]); }
    return this;
  }
  lu(i) { return [0, 4, 8].map(k => this.octets.getFloat32(i * 44 + k, true)); }
  monde(p) { const m = this.pile[this.pile.length - 1]; return [0, 1, 2].map(i => m[i] * p[0] + m[3 + i] * p[1] + m[6 + i] * p[2] + m[9 + i]); }
  // Nappe f(u, v) → point, avec les coordonnées d'une peinture si `uv` est donné.
  nappe(f, nu, nv, uv = null) {
    const tete = this.n, e = 1e-3;
    for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) { const u = i / nu, v = j / nv, p = f(u, v), n = norme(vect(moins(f(u + e, v), f(u - e, v)), moins(f(u, v + e), f(u, v - e)))); this.point(p, n, uv ? [uv[0] + (uv[2] - uv[0]) * u, uv[1] + (uv[3] - uv[1]) * v, 0] : p); }
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const a = tete + j * (nu + 1) + i, b = a + nu + 1; this.i.push(a, a + 1, b + 1, a, b + 1, b); }
    return this;
  }
  coussin(x, y, z, w, h, d, n = 14) { const s = (v, p) => Math.sign(v) * abs(v) ** p; return this.nappe((u, v) => { const a = u * TAU, b = (v - .5) * Math.PI, c = max(0, cos(b)) ** .32; return [x + s(cos(a), .38) * c * w / 2, y + h / 2 + s(sin(b), .8) * h / 2, z + s(sin(a), .38) * c * d / 2]; }, n * 2, n); }
  cristal(x, y, z, r, h, tx, tz) { return this.dans(x, y, z, { tx, tz, ty: x * 900 }, f => f.tour([[r, 0], [r * 1.05, h * .7], [0, h]], 6)); }
  lumiere(x, y, z, couleur, force, portee, vacille = 0) { this.lumieres.push({ p: [x, y, z], couleur, force, portee, vacille }); return this; }
  // Ramène dans l'emprise ce qui en sort de quelques centimètres : un volume ne ment pas sur sa place.
  tenir(w, d) {
    for (const [o, m] of [[0, w / 2], [8, d / 2]]) { let a = 0, b = 0; for (let i = 0; i < this.n; i++) { const v = this.octets.getFloat32(i * 44 + o, true); a = min(a, v); b = max(b, v); } if (b <= m && a >= -m) continue; const c = (a + b) / 2, k = min(1, 2 * m / (b - a)); for (let i = 0; i < this.n; i++) this.octets.setFloat32(i * 44 + o, (this.octets.getFloat32(i * 44 + o, true) - c) * k, true); }
    return this;
  }
  fini() { return { sommets: new Uint8Array(this.octets.buffer, 0, this.n * 44), indices: new Uint32Array(this.i), lumieres: this.lumieres }; }
}

// ---------------------------------------------------------------- Pièces répétées
function flammes(f, x, y, z, w, h, n) { f.en(["feu", "#ff9a3c", 1], 9); for (let i = 0; i < n; i++) { const a = (i / n - .5) * 1.7; f.dans(x, y, z, { ty: a * 60 }, g => g.face([[-w / 2, 0, 0], [w / 2, 0, 0], [w / 2, h, 0], [-w / 2, h, 0]], [0, 0, 1], p => [p[0] / w + .5, p[1] / h, i * .37])); } }
function gland(f, x, y, z, k, matiere = "jaune") { f.en("laiton").boule(x, y, z, .014 * k, 8); f.en(matiere).tour([[.004 * k, y - .01 * k], [.013 * k, y - .025 * k], [.017 * k, y - .1 * k], [0, y - .102 * k]], 8, x, z); }
// Étoffe pendue : ondule un peu, tient dans l'épaisseur donnée ; `fin(u)` relève le bas.
function etoffe(f, nom, x, y, w, h, z = 0, fin = () => 0, nu = 18, nv = 14) { f.en(["peint", "#ffffff", .85]).nappe((u, v) => { const b = v * (1 - fin(u) / h); return [x + (u - .5) * w, y - b * h, z + sin(u * 13 + 1) * .011 * v + sin(u * 7 + v * 2) * .008 * v]; }, nu, nv, zone(nom)); }
function pique(f, h) { f.en("noyer"); for (const s of [-1, 1]) { f.boite(s * .37, 0, 0, .05, .035, .098); f.boite(s * .37, .03, -.012, .026, h, .026); } f.boite(0, h, -.012, .78, .028, .028); }   // le bâti d'une pièce plate, loin d'un mur

// ---------------------------------------------------------------- Meubles
export const MODELES = {
  rib_chest(f) {
    f.en("chene").boite(0, .07, 0, .82, .27, .4, .01); f.en("noyer");
    for (const x of [-1, 1]) for (const z of [-1, 1]) f.boite(x * .41, 0, z * .21, .075, .36, .075, .01);
    for (const z of [-1, 1]) { f.boite(0, .05, z * .212, .78, .06, .05); f.boite(0, .305, z * .212, .78, .05, .05); } for (const x of [-1, 1]) { f.boite(x * .412, .05, 0, .05, .06, .4); f.boite(x * .412, .305, 0, .05, .05, .4); }
    for (let i = 0; i < 10; i++) { const a = (i + .5) / 10 * Math.PI; f.en(i % 2 ? "noyer" : "ebene").dans(0, .355 + sin(a) * .2, cos(a) * .205, { tx: 90 - a * 180 / Math.PI }, g => g.boite(0, -.02, 0, .84 + (i % 3) * .012, .045, .072, .012)); }
    f.en("chene"); for (const s of [-1, 1]) f.nappe((u, v) => { const a = u * Math.PI; return [s * .4, .355 + sin(a) * .2 * v, cos(a) * .2 * v]; }, 14, 2);
    f.en("laiton"); for (const x of [-.27, 0, .27]) { f.tube(Array.from({ length: 13 }, (_, i) => { const a = i / 12 * Math.PI; return [x, .355 + sin(a) * .236, cos(a) * .24]; }), .013, 6); f.boite(x, .1, .243, .026, .26, .012, .003); f.boite(x, .1, -.243, .026, .26, .012, .003); }
    f.dans(0, .315, .245, { tx: 90 }, g => g.tour([[0, 0], [.05, 0], [.054, .006], [.035, .014], [0, .015]], 18)); f.en("jade").boule(0, .318, .252, .017, 10, .8); f.en("laiton").tube(Array.from({ length: 13 }, (_, i) => [cos(i / 12 * TAU) * .028, .235 + sin(i / 12 * TAU) * .028, .247]), .005, 6);
  },
  seed_lamp(f) {
    f.en("cuivre").tour([[.02, .13], [.055, .15], [.075, .175], [.05, .19]], 18); for (let i = 0; i < 5; i++) { const a = i / 5 * TAU + .3; f.tube([[cos(a) * .03, .15, sin(a) * .03], [cos(a) * .075, .1, sin(a) * .075], [cos(a) * .1, .03, sin(a) * .1], [cos(a) * .135, .008, sin(a) * .135]], t => .014 * (1 - t * .7), 7, 4); }
    f.en(["lueur", "#ff9a34", .4], 3.4).tour([[.045, .185], [.088, .23], [.108, .3], [.1, .38], [.066, .46], [.026, .525], [.008, .55]], 10);
    f.en("cuivre"); for (let i = 0; i < 5; i++) { const a = i / 5 * TAU; f.tube([[.047, .183], [.092, .23], [.112, .3], [.104, .38], [.069, .46], [.02, .54]].map(([r, y]) => [cos(a) * r, y, sin(a) * r]), .0045, 5, 3); }
    f.en("feuille").tube([[0, .53, 0], [.005, .58, 0], [.03, .62, .005], [.055, .615, .01]], .006, 6, 4); f.nappe((u, v) => [-.005 - u * .1, .6 + sin(u * 3) * .025 - abs(v - .5) * .02, (v - .5) * .07 * sin(u * Math.PI) + .005], 8, 4);
    f.lumiere(0, .36, 0, [1, .55, .22], 1.0, 4.2, .05);
  },
  trophy_plinth(f) {
    f.en("pierre").boite(0, 0, 0, .6, .1, .6, .014); f.en("ardoise").boite(0, .1, 0, .5, .06, .5, .02); for (let i = 0; i < 5; i++) f.en(i % 2 ? "chene" : "pierre").boite(0, .16 + i * .088, 0, .38 + (i % 2) * .012, .086, .38 + (i % 2) * .012, .012);
    f.en("ardoise").boite(0, .6, 0, .46, .05, .46, .02).boite(0, .65, 0, .54, .06, .54, .02); f.en("laiton").tour([[0, .71], [.17, .71], [.215, .722], [.22, .74], [.2, .742], [.17, .73], [0, .728]], 32).tour([[0, .728], [.05, .73], [.055, .742], [0, .745]], 6);
    for (const x of [-1, 1]) for (const z of [-1, 1]) { f.boule(x * .255, .725, z * .255, .017, 10); f.tube([[x * .2, .16, z * .2], [x * .235, .19, z * .235], [x * .27, .11, z * .27]], .013, 7, 4); }
    for (let i = 0; i < 4; i++) f.dans(0, .29, 0, { ty: i * 90 }, g => { g.en(["peint", "#ffffff", .4]).face([[-.13, 0, .2], [.13, 0, .2], [.13, .19, .2], [-.13, .19, .2]], [0, 0, 1], ([x, y]) => { const [a, b, c, d] = zone("plaque"); return [a + (c - a) * (x / .26 + .5), d - (d - b) * y / .19, 0]; }); g.en("laiton"); for (const s of [-1, 1]) { g.boite(s * .133, -.005, .198, .012, .2, .01, .003); g.boite(0, s < 0 ? -.008 : .188, .198, .27, .012, .01, .003); } g.en("jade").boule(0, .345, .225, .014, 8); });
  },
  quay_lantern(f) {
    f.en("ebene").tour([[0, 0], [.14, 0], [.145, .012], [.12, .03], [.03, .045], [.018, .075], [0, .08]], 22).tube([[0, .04, -.06], [0, .7, -.075], [0, 1.24, -.09], [0, 1.4, -.05], [0, 1.41, .02]], .012, 8, 7);
    f.en("laiton").tube([[0, 1.41, .015], [0, 1.37, .015]], .004, 6).tube(Array.from({ length: 11 }, (_, i) => [cos(i / 10 * TAU) * .014, 1.355 + sin(i / 10 * TAU) * .014, .015]), .003, 5);
    f.dans(0, 1.18, .015, {}, g => { const p = []; for (let i = 0; i <= 26; i++) { const a = -Math.PI / 2 + (.13 + .74 * i / 26) * Math.PI; p.push([cos(a) * .124 + (i % 2 ? .0035 : 0), sin(a) * .15]); } g.en(["papier", "#ffffff", .6], 3.4).tour(p, 28, 0, 0, zone("papier")); g.en("laiton").tour([[0, .158], [.03, .156], [.052, .142], [.05, .13]], 18).tour([[.05, -.13], [.052, -.142], [.03, -.156], [0, -.158]], 18); gland(g, 0, -.168, 0, 1.25); });
    f.lumiere(0, 1.18, .015, [1, .42, .2], 1.2, 4.6, .06);
  },
  table_coral(f) {
    f.en("blond").boite(0, .505, 0, 1, .04, .58, .012); f.en("laiton").boite(0, .497, 0, 1.03, .018, .61, .006);
    f.en(["peint", "#ffffff", .35]).face([[-.485, .5455, -.275], [.485, .5455, -.275], [.485, .5455, .275], [-.485, .5455, .275]], [0, 1, 0], ([x, , z]) => { const [a, b, c, d] = zone("plateau"); return [a + (c - a) * (x / .97 + .5), d - (d - b) * (z / .55 + .5), 0]; });
    const d = des(5), pousse = (g, p, dir, r, l, n) => { const q = p.map((v, i) => v + dir[i] * l); q[1] = min(q[1], .492); g.tube([p, mele(p, q, .5).map((v, i) => v + (i === 1 ? 0 : (d() - .5) * .03)), q], t => r * (1 - t * .35), 7, 3); if (n) for (let i = 0; i < (n > 2 ? 3 : 2); i++) pousse(g, q, norme([dir[0] + (d() - .5) * 1.7, dir[1] * .85 + d() * .5, dir[2] + (d() - .5) * 1.7]), r * .66, l * .72, n - 1); else g.boule(q[0], q[1], q[2], r * .85, 7); };
    f.en("corail"); for (const x of [-1, 1]) for (const z of [-1, 1]) { f.tour([[0, 0], [.055, 0], [.045, .02], [.03, .04]], 9, x * .38, z * .19); pousse(f, [x * .38, .02, z * .19], [-x * .08, 1, -z * .05], .031, .16, 3); }
    f.en("nacre").dans(.34, .547, -.06, {}, g => { g.tour([[0, .004], [.05, .002], [.082, .022], [.078, .026], [.045, .01], [0, .011]], 18); g.en("perle").boule(0, .034, 0, .025, 12); });
  },
  astral_chair(f) {
    f.en("noyer"); for (const x of [-1, 1]) { f.tour([[.012, 0], [.016, .03], [.024, .06], [.017, .09], [.024, .22], [.032, .34], [.034, .37]], 12, x * .27, .27).tube([[x * .25, .37, -.2], [x * .26, .2, -.24], [x * .275, 0, -.315]], .022, 8, 5); f.en("laiton").tour([[0, 0], [.018, .002], [.021, .02], [.014, .034]], 12, x * .27, .27).en("noyer"); }
    f.boite(0, .345, .03, .64, .075, .6, .014); f.en("laiton").boite(0, .415, .03, .62, .012, .58, .004); f.en("marine").coussin(0, .41, .035, .57, .11, .53); f.en("laiton"); for (const x of [-1, 1]) for (const z of [-1, 1]) f.boule(x * .27, .462, .035 + z * .25, .012, 8);
    f.en("noyer"); for (const x of [-1, 1]) f.tube([[x * .255, .56, -.24], [x * .3, .655, -.12], [x * .325, .665, .1], [x * .325, .63, .25], [x * .315, .57, .27], [x * .3, .53, .23]], t => .022 + .006 * sin(t * 9), 9, 6).tube([[x * .29, .42, .17], [x * .315, .52, .18], [x * .322, .64, .16]], .018, 8, 5);
    f.dans(0, .77, -.24, { tx: -9 }, g => {
      g.en("noyer").tube([[-.13, -.36, .02], [-.12, -.2, 0], [-.13, -.12, 0]], .02, 8, 4).tube([[.13, -.36, .02], [.12, -.2, 0], [.13, -.12, 0]], .02, 8, 4); const o = (r, k, z = 0) => Array.from({ length: 41 }, (_, i) => { const a = i / 40 * TAU; return [cos(a) * r, sin(a) * r * k + .04, z]; });
      g.tube(o(.245, 1.05), .027, 9); g.en("laiton").tube(o(.215, 1.05, .018), .006, 6); const [a, b, c, d] = zone("dossier");
      g.en(["peint", "#ffffff", .8]).nappe((u, v) => { const t = u * TAU; return [cos(t) * .215 * v, .04 + sin(t) * .226 * v, .012 + .022 * (1 - v * v)]; }, 32, 5); g.repeint(a, b, c, d, .215, .226, .04);
      g.en("noyer").dans(0, .04, -.012, { tx: 90 }, h => h.tour([[0, 0], [.225, 0]], 24)); g.en("laiton"); for (let i = 0; i < 11; i++) { const t = (i / 10 * 230 - 25) * Math.PI / 180; g.dans(cos(t) * .27, .04 + sin(t) * .283, 0, { tz: t * 180 / Math.PI - 90 }, h => h.tour([[.009, 0], [.005, .02], [0, i % 5 ? .045 : .075]], 7)); }
    });
  },
  salt_bookcase(f) {
    f.en("blond"); for (const x of [-1, 1]) f.boite(x * .475, 0, 0, .05, 1.68, .36, .008); for (const y of [.03, .56, 1.08, 1.62]) f.boite(0, y, .005, .92, .035, .345, .006); f.boite(0, 1.68, 0, 1.02, .05, .39, .012).boite(0, 0, .01, 1, .035, .37); f.en("noyer").boite(0, .03, -.165, .92, 1.62, .02);
    const d = des(3), T = ["#7a2f2a", "#2d5a55", "#8a6a34", "#33406e", "#5a3a2c", "#9c8a63", "#3f6b48", "#6d2f4a"];
    for (const y of [.065, .595, 1.115]) for (let x = -.43; x < .4;) {
      const w = .022 + d() * .03, h = .26 + d() * .13, vide = d(); if (vide < .06 || (y === .595 && abs(x - .2) < .1)) { x += .1; continue; }
      f.en(["uni", T[d() * T.length | 0], .55]).dans(x + w / 2, y, .03, { tz: d() < .1 ? -7 : 0 }, g => { g.boite(0, 0, 0, w, h, .21, .005); g.en("laiton"); for (const k of [.16, .8]) g.boite(0, h * k, .103, w * .96, .008, .006, .001); }); x += w + .002;
    }
    f.en("glace", .5).cristal(.17, .595, .06, .035, .17, 4, 8); f.cristal(.23, .595, .08, .026, .11, -10, -14);
    f.en("sel", .35); for (const x of [-1, 1]) for (let i = 0; i < 9; i++) f.dans(x * .497, .06 + i * .178, .14, { ty: 45 + d() * 12, tz: d() * 6 - 3 }, g => g.boite(0, 0, 0, .042 + d() * .012, .17, .042 + d() * .012, .012)); for (let i = 0; i < 13; i++) { const x = -.42 + i * .07; f.cristal(x, 1.72, (d() - .5) * .16, .028 + d() * .018, .06 + (1 - abs(x) * 1.6) * .16 * (.5 + d()), (d() - .5) * 26, -x * 50 + (d() - .5) * 18); }
  },
  sun_rug(f) {
    const w = 1.45, d = 1.09, onde = (x, z) => .012 + .0025 * sin(x * 6 + z * 3) + .002 * sin(z * 9 - x * 2);
    f.en(["peint", "#ffffff", .97]).nappe((u, v) => { const x = (u - .5) * w, z = (.5 - v) * d; return [x, onde(x, z) * min(1, min(u, 1 - u, v, 1 - v) * 40 + .25), z]; }, 40, 28, zone("tapis"));
    f.en("jaune"); for (const s of [-1, 1]) for (let i = 0; i < 44; i++) { const z = (i + .5) / 44 * d - d / 2; f.face([[s * w / 2, .006, z - .006], [s * w / 2, .006, z + .006], [s * (w / 2 + .046), .003, z + .004 + sin(i * 5) * .004], [s * (w / 2 + .046), .003, z - .003 + sin(i * 5) * .004]], [0, 1, 0]); }
  },
  tide_harp(f) {
    f.en("ardoise").boite(0, 0, 0, .57, .05, .36, .014).boite(0, .05, 0, .48, .03, .28, .01); f.en("perle"); for (const [x, z] of [[-.2, .11], [.2, .11], [0, .12], [-.2, -.11], [.2, -.11]]) f.boule(x, .096, z, .022, 12);
    const col = [[-.19, .08, 0], [-.235, .35, 0], [-.225, .72, 0], [-.13, 1.02, 0], [.05, 1.16, 0], [.2, 1.1, 0], [.255, .97, 0], [.215, .87, 0], [.15, .87, 0], [.13, .93, 0], [.165, .955, 0]]; f.en("nacre").tube(col, t => .046 * (1 - t * .72) + .006, 12, 8); f.en("laiton").tube(col.map(([x, y]) => [x - .02, y + .008, .046 * .7]), t => .006 * (1 - t * .6), 6, 8);
    f.en("chene").tube([[-.17, .1, 0], [.0, .16, 0], [.16, .33, 0], [.225, .6, 0], [.205, .86, 0]], t => .05 * (1 - t * .55), 10, 8); f.en("laiton"); for (let i = 0; i < 9; i++) f.boule(-.12 + i * .036, .17 + i * i * .0075, .035, .006, 6);
    f.en(["lueur", "#8df0dc", .3], 2.4); f.fil = true;      // une corde ne compte ni dans le contour ni dans l'ombre
    for (let i = 0; i < 9; i++) { const x = -.13 + i * .037; f.tube([[x, .15 + i * i * .0078, 0], [x, 1.06 + .07 * sin(i / 8 * 2.6) - (i > 5 ? (i - 5) * .035 : 0), 0]], .0028, 5); }
    f.en("jade", .8).boule(-.236, .45, .04, .03, 12, 1.3); f.en("laiton").tube(Array.from({ length: 17 }, (_, i) => [-.236 + cos(i / 16 * TAU) * .034, .45 + sin(i / 16 * TAU) * .043, .042]), .005, 6); f.lumiere(.02, .62, .12, [.35, 1, .85], .28, 2);
  },
  hearth_oven(f) {
    const d = des(8); f.en("pierre"); for (const [y, n] of [[0, 6], [.12, 5]]) for (let i = 0; i < n; i++) { const w = 1.18 / n; for (const z of [-.33, 0, .33]) f.boite(-.59 + w * (i + .5), y, z * .87, w - .006, .117, .286, .014); }
    f.boite(0, .24, 0, 1.19, .05, .88, .014);
    const R = .4, bouche = (x, y) => abs(x) < .2 && y < .33;
    for (let k = 0; k < 8; k++) { const a = k / 8 * 1.45, y = .29 + sin(a) * .56, r = cos(a) * R, n = max(6, Math.round(r * 40)), h = .56 * (sin((k + 1) / 8 * 1.45) - sin(a)); for (let i = 0; i < n; i++) { const t = (i + (k % 2) * .5) / n * TAU, x = cos(t) * r, z = sin(t) * r - .03; if (z > .12 && bouche(x, y - .29)) continue; const g = .86 + d() * .22; f.en("pierre", 0, `#${[165 * g, 150 * g, 122 * g].map(v => min(255, v | 0).toString(16).padStart(2, "0")).join("")}`).dans(x, y, z, { ty: 90 - t * 180 / Math.PI, tx: 0 }, q => q.dans(0, 0, 0, { tx: -a * 48 }, s => s.boite(0, 0, -.04, TAU * r / n - .006, h + .012, .11, .02))); } }
    f.en("suie").boule(0, .36, -.03, .36, 18, 1.15).boite(0, .29, .2, .38, .02, .3); f.en("pierre").tour([[.2, .83], [.13, .87], [.12, .89]], 16, 0, -.03);
    for (let i = 0; i < 9; i++) { const a = i / 8 * Math.PI, y = .47 + sin(a) * .185; f.en("brique").dans(cos(a) * .215, y, .33, { tz: a * 180 / Math.PI - 90 }, g => g.boite(0, -.035, 0, .08, .075, .14, .01)); } for (const s of [-1, 1]) for (let i = 0; i < 2; i++) f.en("brique").boite(s * .215, .29 + i * .078, .33, .085, .074, .14, .01);
    f.en("suie").boite(0, .3, .1, .4, .36, .02); f.en(["lueur", "#ff5a18", .8], 1.6).boite(0, .3, .22, .3, .025, .16, .01); f.en("ebene").dans(0, .33, .24, { ty: 20 }, g => g.tube([[-.13, 0, 0], [.13, .015, 0]], .026, 8)).dans(0, .335, .24, { ty: -25 }, g => g.tube([[-.13, 0, 0], [.13, .02, 0]], .024, 8)); flammes(f, 0, .33, .25, .3, .27, 5);
    f.en("cuivre").tour([[.1, .86], [.098, .92], [.075, .94], [.07, 1.3], [.09, 1.31], [.09, 1.34], [.07, 1.345]], 20, 0, -.03).tour([[.13, 1.38], [.12, 1.4], [.02, 1.49], [.012, 1.52], [0, 1.525]], 20, 0, -.03); for (let i = 0; i < 4; i++) f.tube([[cos(i * 1.57) * .07, 1.34, sin(i * 1.57) * .07 - .03], [cos(i * 1.57) * .1, 1.39, sin(i * 1.57) * .1 - .03]], .006, 6);
    f.en("chene").dans(.5, .29, .36, { tx: -9, tz: 5 }, g => { g.tube([[0, 0, 0], [0, .72, 0]], .013, 8); g.en("fer").boite(0, .7, 0, .13, .18, .012, .004); });
    f.lumiere(0, .5, .72, [1, .40, .12], 1.7, 5.5, .22);
  },
  craft_bench(f) {
    f.en("acajou"); for (let i = 0; i < 4; i++) f.boite(0, .78, -.255 + i * .17, 1.38, .06, .168, .008); for (const x of [-1, 1]) { for (const z of [-1, 1]) f.boite(x * .58, 0, z * .25, .09, .78, .09, .01); f.boite(x * .58, .2, 0, .06, .07, .44).boite(x * .58, .68, 0, .06, .08, .44); }
    f.en("chene").boite(0, .22, 0, 1.12, .03, .46).boite(0, .69, .255, 1.08, .07, .03); f.en("noyer").boite(.28, .615, .2, .34, .13, .2, .01); f.en("laiton").tube([[.23, .68, .305], [.24, .665, .325], [.32, .665, .325], [.33, .68, .305]], .006, 6, 3);
    f.en("noyer").boite(-.36, .56, .3, .22, .2, .06, .01).boite(-.36, .6, .245, .18, .16, .04, .008); f.en("fer").tube([[-.36, .65, .24], [-.36, .65, .342]], .014, 10).tube([[-.42, .69, .34], [-.3, .61, .34]], .008, 7);
    f.dans(-.42, .84, .02, { ty: 24 }, g => { g.en("noyer").boite(0, 0, 0, .24, .07, .075, .012).boite(.09, .07, 0, .04, .06, .03).boite(-.09, .07, 0, .035, .04, .04); g.en("fer").boite(.01, .05, 0, .02, .09, .055, .003); });
    f.dans(.1, .84, .12, { ty: -14 }, g => { g.en("fer").boite(0, .002, 0, .34, .004, .08, .001); g.en("chene").boite(.21, 0, 0, .1, .024, .1, .012); }); f.dans(.42, .84, -.12, { ty: 40 }, g => { g.en("chene").tube([[-.14, .02, 0], [.1, .025, 0]], .013, 8); g.en("fer").boite(.12, .002, 0, .042, .046, .13, .006); });
    f.en("lin"); const d = des(2); for (let i = 0; i < 7; i++) { const x = -.2 + d() * .4, z = -.22 + d() * .2, r = .014 + d() * .012; f.tube(Array.from({ length: 12 }, (_, k) => [x + cos(k * .75) * r * (1 - k * .05), .848 + r + sin(k * .75) * r * (1 - k * .05), z + k * .0018]), .003, 4); }
    f.en("fer"); for (let i = 0; i < 4; i++) f.boite(-.38 + i * .1, .252, .02, .05, .12 + (i % 3) * .04, .2, .008); f.en("lin").coussin(.32, .25, 0, .3, .2, .3);
  },
  captain_cup(f) {
    f.en("ecume").tour([[0, .006], [.045, 0], [.05, .006], [.088, .016], [.099, .026], [.097, .03], [.05, .014], [0, .012]], 36).tour([[0, .014], [.034, .014], [.036, .02], [.03, .026], [.05, .05], [.062, .085], [.065, .112], [.062, .113], [.057, .086], [.04, .04], [0, .036]], 32); f.en(["peint", "#ffffff", .12]).tour([[.0315, .027], [.0512, .05], [.0632, .085], [.0655, .1115]], 32, 0, 0, zone("tasse"));
    f.en("laiton").tour([[.0985, .0265], [.0997, .0275], [.0975, .0305]], 36); f.en("the").tour([[0, .096], [.0595, .096]], 28); f.en("ecume").tube([[.06, .096, 0], [.09, .1, 0], [.096, .072, 0], [.075, .046, 0], [.05, .046, 0]], .0065, 8, 6);
  },
  cut_page(f) {
    f.en("cuir").dans(-.1, 0, 0, {}, g => { g.boite(0, 0, -.02, .055, .33, .13, .008); g.en("laiton"); for (const y of [.05, .165, .28]) g.boite(0, y, -.02, .06, .014, .136, .003); });
    f.en(["peint", "#ffffff", .9]).nappe((u, v) => [-.07 + u * .175, .322 - v * .315 + sin(u * 5) * .004, .02 + .05 * sin(u * 2.6) - v * .012], 14, 10, zone("page")); f.en("papier"); for (let i = 0; i < 4; i++) f.boite(-.07, .012, -.06 + i * .02, .05, .3, .004, .001);
    f.dans(.115, .0, .06, { tz: -9 }, g => { g.en("chene").boite(0, .0, 0, .018, .1, .012, .004); g.en("laiton").boite(0, .1, 0, .022, .01, .014, .002); g.en("fer").face([[-.009, .11, 0], [.009, .11, 0], [.009, .2, 0], [-.009, .235, 0]], [0, 0, 1]); });
  },
  wind_bell(f) {
    f.en("noyer").boite(0, 0, 0, .24, .025, .15, .008).tube([[-.095, .02, 0], [-.1, .3, 0], [-.06, .5, 0], [.03, .55, 0], [.07, .51, 0]], .009, 8, 7); f.en("rouge").tube([[.0, .545, 0], [0, .47, 0]], .003, 5); f.en("laiton").boule(0, .468, 0, .01, 8);
    f.en("jade", .25).tour([[.012, .46], [.045, .448], [.068, .415], [.075, .37], [.074, .345]], 24); f.en("laiton").tour([[.074, .352], [.079, .346], [.074, .34], [.07, .345]], 24); f.en("rouge").tube([[0, .4, 0], [0, .29, 0]], .002, 5); f.en("papier").boite(0, .16, 0, .04, .13, .003, .001); gland(f, 0, .152, 0, .8, "rouge");
  },
  linked_chart(f) {
    const [a, b, c, d] = zone("carte"), bord = [[.0, .3], [.36, .66], [.72, 1]];
    for (const [k, [g, h]] of bord.entries()) f.en(["peint", "#ffffff", .92]).nappe((u, v) => { const x = -.38 + .76 * (g + (h - g) * u) + (u < .02 || u > .98 ? sin(v * 23 + k * 2) * .012 : 0), y = 1.72 - v * (.56 + .05 * sin(k * 2.2)) + (v < .02 || v > .98 ? sin(u * 11 + k) * .012 : 0) - (k === 1 ? .04 : 0); return [x, y, -.028 + sin(u * 6 + k) * .008]; }, 14, 14, [a + (c - a) * g, b, a + (c - a) * h, d]);
    for (const [y, s] of [[1.58, 1], [1.42, -1], [1.26, 1]]) for (const x of [-.135, .14]) { const p = [x - .075, y, -.008], q = [x + .075, y + .02 * s, -.008]; f.en("chene"); for (const h of [0, .022]) f.tube([p, mele(p, q, .5).map((v, i) => v + (i === 1 ? -.03 : 0)), q].map(([X, Y, Z]) => [X, Y + h, Z]), .0032, 5, 6); for (let i = 1; i < 8; i++) { const t = i / 8; f.boite(p[0] + .15 * t, p[1] + .02 * s * t - .03 * sin(t * Math.PI) - .002, -.008, .008, .026, .012, .001); } f.en("cuivre").boule(...p, .012, 8).boule(...q, .012, 8); }
  },
  banner_oath(f) { banniere(f, "serment", .56, "fer", (u) => .2 - abs(u - .5) * .4); f.en("jaune"); f.tube([[-.28, .86, .006], [0, 1.06, .006], [.28, .86, .006]], .007, 6); },
  banner_abyss(f) {
    banniere(f, "abysses", .54, null, u => .07 + .07 * abs(sin(u * Math.PI * 3))); f.en("corail").tube([[-.36, 2.1, -.01], [-.18, 2.115, -.01], [.18, 2.105, -.01], [.36, 2.12, -.01]], .017, 8, 5); for (const s of [-1, 1]) f.tube([[s * .33, 2.12, -.01], [s * .37, 2.18, 0], [s * .36, 2.24, .01]], .011, 7, 4).tube([[s * .36, 2.17, 0], [s * .39, 2.2, 0]], .008, 6);
    f.en("perle"); for (let i = 0; i <= 6; i++) f.boule(-.27 + i * .09, .985 - .02 * (i % 2), .012, .013, 9);
  },
  banner_unbound(f) {
    f.en("noyer").tube([[-.3, 0, -.01], [-.335, 2.02, -.01]], .016, 9); f.en("fer").dans(-.336, 2.02, -.01, {}, g => g.tour([[.012, 0], [.032, .05], [0, .19]], 4)); f.en("lin"); for (const y of [1.18, 1.84, 1.5]) f.tour([[.02, y], [.024, y + .014], [.02, y + .03]], 10, -.325, -.01);
    f.en(["peint", "#ffffff", .9]).nappe((u, v) => { const t = u > .93 ? .05 * sin(v * 31) + .03 * sin(v * 13) : 0; return [-.315 + u * .68 - max(0, t) * 1.3, 1.86 - v * .64 - u * u * .16 + sin(u * 7) * .018, -.01 + sin(u * 9 + v) * .024 * u]; }, 26, 16, zone("affranchis")); f.en("cuivre").tube(Array.from({ length: 13 }, (_, i) => [-.31 + cos(i / 14 * TAU + .5) * .05, .95 + sin(i / 14 * TAU + .5) * .05, .01]), .009, 7);
    f.en("noyer").boite(-.3, 0, 0, .19, .04, .098, .008);
  },
  banner_blank(f) { banniere(f, "toile", .58, "noyer", u => .012 * abs(sin(u * 40))); f.en("lin"); for (let i = 0; i < 5; i++) f.tube(Array.from({ length: 9 }, (_, k) => [-.24 + i * .12, 2.105 + cos(k / 8 * TAU) * .024, -.012 + sin(k / 8 * TAU) * .024]), .005, 6); },
  pearl_lustre(f) {
    const O = 1.95; f.en("laiton").tube([[0, O + .42, 0], [0, 5, 0]], .008, 6); for (let i = 0; i < 40; i++) f.dans(0, O + .45 + i * .055, 0, { ty: (i % 2) * 90 }, g => g.tour([[.016, 0], [.016, .02], [.006, .045]], 6));
    f.tube(Array.from({ length: 49 }, (_, i) => [cos(i / 48 * TAU) * .33, O, sin(i / 48 * TAU) * .33]), .009, 7).tube(Array.from({ length: 33 }, (_, i) => [cos(i / 32 * TAU) * .19, O + .2, sin(i / 32 * TAU) * .19]), .006, 6).tour([[0, O - .16], [.02, O - .12], [.05, O - .08], [.03, O - .06]], 14).tour([[.02, O + .2], [.05, O + .3], [.02, O + .42]], 14);
    f.en(["lueur", "#c8fff2", .3], 5.5).boule(0, O + .04, 0, .115, 20, 1.15);
    for (let i = 0; i < 6; i++) { const a = i / 6 * TAU, r = (k, y) => [cos(a) * k, O + y, sin(a) * k]; f.en("nacre").tube([r(.04, .28), r(.15, .4), r(.29, .34), r(.38, .14), r(.425, .06), r(.415, .13)], t => .04 * sin(.5 + t * 2.4) + .004, 10, 6); f.en("perle").boule(...r(.4, -.06), .026, 10).boule(...r(.33, -.13), .02, 9); f.en("laiton").tube([r(.42, .05), r(.4, -.04)], .002, 4).tube([r(.33, 0), r(.33, -.11)], .002, 4); }
    f.en("perle"); for (let i = 0; i < 12; i++) { const a = (i + .5) / 12 * TAU; f.boule(cos(a) * .33, O - .05 - (i % 2) * .035, sin(a) * .33, .017, 8); } f.lumiere(0, O + .02, 0, [.62, 1, .92], 3, 7);
  },
  pearl_standard(f) {
    f.en("laiton").tour([[0, 0], [.094, 0], [.098, .014], [.07, .04], [.03, .06], [.024, .1], [.034, .12], [.014, .15]], 24).tube([[0, .12, -.02], [0, 1.72, -.02]], .012, 9).tube([[-.46, 1.6, -.01], [.46, 1.6, -.01]], .012, 9); for (const s of [-1, 1]) { f.boule(s * .475, 1.6, -.01, .021, 10); gland(f, s * .43, 1.56, .01, 1.5, "sarcelle"); }
    etoffe(f, "etendard", 0, 1.575, .72, .92, .012, u => .16 * abs(u - .5) * 2, 22, 14); f.en("perle"); for (let i = 0; i <= 8; i++) { const u = i / 8; f.boule((u - .5) * .72, 1.575 - .92 + .16 * abs(u - .5) * 2 - .014, .014, .015, 9); }
    f.en("nacre").tube([[0, 1.7, -.02], [-.07, 1.78, -.02], [-.075, 1.9, -.02], [.02, 1.97, -.02], [.09, 1.91, -.02], [.075, 1.83, -.02], [.03, 1.83, -.02]], t => .026 * (1 - t * .6), 10, 7); f.en(["lueur", "#e8fff6", .2], 3).boule(.012, 1.885, -.02, .03, 12); f.lumiere(0, 1.88, .1, [.7, 1, .92], .3, 2);
  },
};
function banniere(f, nom, w, tringle, fin) {
  if (tringle) { f.en(tringle).tube([[-.36, 2.1, -.012], [.36, 2.1, -.012]], .014, 9); f.en("laiton"); for (const s of [-1, 1]) f.boule(s * .375, 2.1, -.012, .022, 10); }
  f.en("laiton").tube([[-.3, 2.11, -.02], [-.15, 2.2, -.02], [0, 2.235, -.02], [.15, 2.2, -.02], [.3, 2.11, -.02]], .005, 6, 5).boule(0, 2.24, -.024, .016, 9); etoffe(f, nom, 0, 2.095, w, 1.24, -.002, fin, 24, 16);
}
// Peint un disque déjà posé avec une zone de l'atlas (dossier du fauteuil).
Forme.prototype.repeint = function (a, b, c, d, rx, ry, cy) { const n = 33 * 6; for (let k = this.n - n; k < this.n; k++) { const i = k - (this.n - n), u = i % 33 / 32 * TAU, v = (i / 33 | 0) / 5, o = k * 44; this.octets.setFloat32(o + 24, a + (c - a) * (.5 + cos(u) * v * .5), true); this.octets.setFloat32(o + 28, b + (d - b) * (.5 - sin(u) * v * .5), true); } };

export const PLATS = new Set(["linked_chart", "banner_oath", "banner_abyss", "banner_blank"]);     // accrochés au mur, ou à leur bâti
export const HAUTEUR = { rib_chest: .6, seed_lamp: .64, trophy_plinth: .76, quay_lantern: 1.42, table_coral: .58, astral_chair: 1.12, salt_bookcase: 1.92, sun_rug: .03, tide_harp: 1.2, hearth_oven: 1.52, craft_bench: .95, captain_cup: .12, cut_page: .33, wind_bell: .56, linked_chart: 1.76, banner_oath: 2.26, banner_abyss: 2.26, banner_unbound: 2.2, banner_blank: 2.26, pearl_lustre: 2.4, pearl_standard: 1.99 };
export const SOL = { linked_chart: 1.1, banner_oath: .84, banner_abyss: .84, banner_blank: .84, pearl_lustre: 1.72 };           // bas du volume, s'il ne touche pas le sol

export function meuble(id, w, d) {                                 // un objet encore sans volume reste un bloc honnête, à sa taille
  const f = new Forme(); if (MODELES[id]) MODELES[id](f); else f.en("chene").boite(0, 0, 0, w, .5, d, .02); return f.tenir(w, d).fini();
}
export function bati(id) { const f = new Forme(); pique(f, id === "linked_chart" ? 1.76 : 2.14); return f.fini(); }
