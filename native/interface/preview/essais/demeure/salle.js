// La salle d'essai : murs à colombages, fenêtre-lune sur la ville, sol, lanternes. Rien n'y prend de place au sol.
//
// Chaque mur est un volume à part, que la vue ôte quand il cache la pièce. Le nu intérieur du mur est exactement à la limite de la règle.
import { des } from "./peintures.js";
import { Forme } from "./formes.js";

const TAU = Math.PI * 2, { sin, cos, min, max, abs, PI } = Math;
export const LAMPE = 2.62, LUNE = [-.36, .62, .7];                // hauteur de la grande lanterne ; d'où vient la lune

// Lanterne de bois et de papier. y : son milieu.
function lanterne(f, x, y, z, k = 1) {
  f.dans(x, y, z, { k }, g => {
    g.en(["lueur", "#ffb060", .8], 3.6); const n = 6, p = (i, r) => [cos(i / n * TAU) * r, sin(i / n * TAU) * r]; for (let i = 0; i < n; i++) { const [a, b] = p(i, .118), [c, d] = p(i + 1, .118); g.face([[a, -.15, b], [c, -.15, d], [c, .15, d], [a, .15, b]], [cos((i + .5) / n * TAU), 0, sin((i + .5) / n * TAU)], q => [0, q[1] / .15, 0]); }
    g.en("noyer"); for (let i = 0; i < n; i++) { const [a, b] = p(i, .126); g.tube([[a, -.165, b], [a, .165, b]], .0095, 6); const [c, d] = p(i + 1, .126); for (const h of [-.155, -.05, .06, .155]) g.tube([[a, h, b], [c, h, d]], abs(h) > .1 ? .01 : .005, 6); }
    g.tour([[.0, .27], [.03, .255], [.05, .225], [.115, .2], [.165, .172], [.16, .16], [0, .165]], 6); g.tour([[0, -.165], [.13, -.165], [.13, -.18], [.05, -.2], [0, -.205]], 6); g.en("laiton").boule(0, .285, 0, .017, 10).boule(0, -.215, 0, .014, 10);
  });
}
function applique(f, x, y, lampes) {                                // sur un poteau, au-dessus de tous les meubles
  f.en("noyer").boite(x, y + .1, .012, .09, .22, .024); f.en("fer").tube([[x, y + .27, .02], [x, y + .31, .1], [x, y + .27, .155]], .008, 7, 5).tube([[x, y + .14, .02], [x, y + .22, .06], [x, y + .285, .1]], .006, 6, 4);
  lanterne(f, x, y + .06, .155, .62); lampes.push([x, y + .06, .3]);
}
function erable(f, r, d) {                                          // derrière la vitre, dans l'épaisseur du mur
  f.en("ebene"); const bouts = [], pousse = (p, a, l, e, n) => { const q = [p[0] + cos(a) * l, p[1] + sin(a) * l, max(-.3, min(-.08, p[2] + (d() - .5) * .1))]; f.tube([p, [(p[0] + q[0]) / 2 + (d() - .5) * l * .2, (p[1] + q[1]) / 2 + (d() - .5) * l * .2, (p[2] + q[2]) / 2], q], t => e * (1 - t * .4), 6, 3); if (n < 3) bouts.push(q); if (n) for (const s of [-1, 1]) pousse(q, a + s * (.3 + d() * .5), l * (.66 + d() * .2), e * .6, n - 1); };
  pousse([r * .72, -r * 1.02, -.2], 2.05, r * .62, .05, 4); pousse([r * .72, -r * 1.02, -.2], 1.75, r * .4, .04, 3);
  for (const [x, y, z] of bouts) for (let i = 0; i < 7; i++) {
    const a = d() * TAU, o = d() ** .6 * r * .2, px = x + cos(a) * o, py = y + sin(a) * o * .7, s = r * (.028 + d() * .034), t = d() * TAU, n = [(d() - .5) * .9, (d() - .5) * .9, 1]; if (px * px + py * py > r * r * 1.02) continue;
    f.en(["feuille", ["#c22a22", "#e0452a", "#d9341f", "#f0713a", "#a81f22"][d() * 5 | 0], .6]); const pts = []; for (let k = 0; k < 10; k++) { const b = t + k / 10 * TAU, q = k % 2 ? s * .45 : s * (k === 0 ? 1.25 : 1); pts.push([px + cos(b) * q, py + sin(b) * q, max(-.33, min(-.05, z)) + (d() - .5) * .05]); } f.face(pts, n);
  }
}
// Fenêtre-lune : cercle de bois, embrasure, croisillons de part et d'autre, ville au loin.
function lune(f, x, y, r, d, arbre) {
  f.dans(x, y, 0, {}, g => {
    const rond = (k, z) => Array.from({ length: 57 }, (_, i) => [cos(i / 56 * TAU) * k, sin(i / 56 * TAU) * k, z]);
    g.en("noyer").nappe((u, v) => [cos(u * TAU) * r * (1 + .02 * v), sin(u * TAU) * r * (1 + .02 * v), -.36 * v], 56, 1); g.tube(rond(r + .035, -.012), .062, 9); g.en("laiton").tube(rond(r - .028, .012), .0085, 6);
    g.en(["ciel", "#ffffff", 1], 1).nappe((u, v) => [cos(u * TAU) * r * 1.03 * v, sin(u * TAU) * r * 1.03 * v, -.355], 40, 1); if (arbre) erable(g, r, d);
    g.en("noyer"); const barre = (a, b, e) => g.tube([a, b], e, 6), c = k => Math.sqrt(max(0, r * r - k * k));
    if (r > .7) { for (const s of [-1, 1]) { const k = r * .56; barre([s * k, -c(k), -.05], [s * k, c(k), -.05], .017); barre([s * r * .78, -c(r * .78), -.05], [s * r * .78, c(r * .78), -.05], .01); for (const h of [-.6, -.36, -.12, .12, .36, .6]) { const q = c(h * r); if (q > k) barre([s * k, h * r, -.05], [s * q, h * r, -.05], .01); } } barre([-r * .56, r * .72, -.05], [r * .56, r * .72, -.05], .013); }
    else { barre([0, -r, -.05], [0, r, -.05], .013); barre([-r, 0, -.05], [r, 0, -.05], .013); }
  });
}
function shoji(f, x, y, w, h) {                                     // baie de papier, éclairée par la nuit
  f.en("noyer"); for (const s of [-1, 1]) { f.boite(x + s * (w / 2 + .03), y - .06, -.05, .07, h + .12, .1); f.boite(x, s < 0 ? y - .07 : y + h, -.05, w + .13, .07, .1); }
  f.en(["shoji", "#c9d3f2", .9], 1).face([[x - w / 2, y, -.055], [x + w / 2, y, -.055], [x + w / 2, y + h, -.055], [x - w / 2, y + h, -.055]], [0, 0, 1], p => [p[0] - x, p[1] - y, 0]); f.en("noyer");
  const n = max(2, Math.round(w / .26)); for (let i = 1; i < n; i++) f.boite(x - w / 2 + w * i / n, y, -.044, i * 2 === n ? .034 : .014, h, .018, .002); for (let i = 1; i < 5; i++) f.boite(x, y + h * i / 5, -.044, w, .012, .016, .002);
}
function niche(f, x, y, w, h, d, lampes, cave) {                    // creusée dans le mur, pas dans la salle
  const P = .3; f.en("ebene").boite(x, y, -P, w, h, .02); f.en("noyer"); for (const s of [-1, 1]) f.boite(x + s * (w / 2 + .025), y - .04, -P / 2, .05, h + .08, P); for (const k of [0, .5, 1]) f.boite(x, y + h * k - .035, -P / 2, w, .035, P);
  const T = ["#7a2f2a", "#2d5a55", "#8a6a34", "#33406e", "#5a3a2c", "#9c8a63"];
  for (const k of [0, .5]) { const b = y + h * k; for (let q = x - w / 2 + .05; q < x + w / 2 - .08;) { const s = d(); if (cave ? s < .75 : s < .3) { q += .09 + d() * .12; continue; } const e = .022 + d() * .025, t = h * (.24 + d() * .12); f.en(["uni", T[d() * 6 | 0], .6]).boite(q, b, -.17, e, t, .17, .004); q += e + .003; } }
  const bougie = (bx, by) => { f.en("laiton").tour([[0, by], [.05, by], [.055, by + .008], [.02, by + .014]], 16, bx, -.1); f.en("cire").tour([[.022, by + .012], [.021, by + .1], [0, by + .102]], 12, bx, -.1); f.en(["lueur", "#ffb861", 1], 12).tour([[0, by + .105], [.0075, by + .12], [.006, by + .135], [0, by + .16]], 8, bx, -.1); };
  bougie(x + w * .06, y); if (w > .8) { f.en("ecume").tour([[0, y + h * .5], [.05, y + h * .5], [.085, y + h * .5 + .08], [.06, y + h * .5 + .17], [.035, y + h * .5 + .2], [.045, y + h * .5 + .22]], 20, x - w * .16, -.14); f.en("jade", .5).cristal(x + w * .3, y + h * .5, -.13, .03, .2, 4, 6); f.cristal(x + w * .3 + .05, y + h * .5, -.12, .022, .13, -6, -14); }
  lampes.push([x + w * .06, y + .2, .12]);
}

// Un mur vu de l'intérieur : x le long du mur, y la hauteur, z vers la salle, à 0 sur la limite.
function mur(L, { baies = [], porte = null, d, lampes, cave }) {
  const f = new Forme(), H = 2.52, S = .78, trous = [...baies.map(b => [b.x, b.r ?? b.w / 2, b]), ...(porte ? [[0, porte / 2, { porte: true }]] : [])].sort((a, b) => a[0] - b[0]);
  const enduit = (a, b, y0, y1, z = -.05) => { if (b - a > .005 && y1 - y0 > .005) f.en(["mur", "#ffffff", .9]).face([[a, y0, z], [b, y0, z], [b, y1, z], [a, y1, z]], [0, 0, 1]); };
  const lambris = (a, b) => { if (b - a < .02) return; const n = max(1, Math.round((b - a) / .15)); for (let i = 0; i < n; i++) f.en(i % 3 ? "chene" : "noyer", 0, i % 3 ? ["#6f4629", "#664026"][i % 2] : "#5f3b23").boite(a + (b - a) * (i + .5) / n, .1, -.035, (b - a) / n - .004, S - .12, .03, .005); };
  let x = -L / 2;
  for (const [c, r, b] of [...trous, [L / 2, 0, null]]) {
    const g = b ? c - r : L / 2; enduit(x, g, S, H); lambris(x, b?.porte ? c - r : g); if (!b) break;
    if (b.porte) enduit(c - r, c + r, 2.2, H); else {
      lambris(g, c + r);
      if (b.r) { f.en(["mur", "#ffffff", .9]); for (const [y0, y1] of [[S, H]]) { const bord = a => { const k = min(r / max(1e-6, abs(cos(a))), (sin(a) > 0 ? y1 - b.y : b.y - y0) / max(1e-6, abs(sin(a)))); return [c + cos(a) * k, b.y + sin(a) * k, -.05]; }; const A = [...Array.from({ length: 64 }, (_, i) => i / 64 * TAU), ...[[r, y1 - b.y], [-r, y1 - b.y], [-r, y0 - b.y], [r, y0 - b.y]].map(([u, v]) => (Math.atan2(v, u) + TAU) % TAU)].sort((p, q) => p - q); for (const [i, p] of A.entries()) { const q = A[i + 1] ?? A[0] + TAU; if (q - p > 1e-6) f.face([[c + cos(p) * r, b.y + sin(p) * r, -.05], [c + cos(q) * r, b.y + sin(q) * r, -.05], bord(q), bord(p)], [0, 0, 1]); } } }
      else { enduit(g, c + r, S, b.y); enduit(g, c + r, b.y + b.h, H); }
    }
    x = c + r;
  }
  for (const b of baies) if (b.r) lune(f, b.x, b.y, b.r, d, b.arbre); else if (b.niche) niche(f, b.x, b.y, b.w, b.h, d, lampes, cave); else shoji(f, b.x, b.y, b.w, b.h);
  // Poteaux de part et d'autre des baies, puis là où il reste un grand vide.
  let P = [-L / 2 + .06, L / 2 - .06]; for (const [c, r] of trous) for (const s of [-1, 1]) { const p = c + s * (r + .16); if (P.every(q => abs(q - p) > .5) && abs(p) < L / 2) P.push(p); } P.sort((a, b) => a - b);
  for (let i = 0; i < P.length - 1; i++) { const [a, b] = [P[i], P[i + 1]], plein = !trous.some(([c]) => c > a && c < b), n = plein ? Math.floor((b - a) / 1.7) : 0; for (let k = 1; k <= n; k++) P.push(a + (b - a) * k / (n + 1)); } P = [...new Set(P)].sort((a, b) => a - b);
  f.en("noyer"); for (const p of P) f.boite(p, 0, -.05, .13, 3.4, .1, .009);
  for (let i = 0; i < P.length - 1; i++) { const [a, b] = [P[i], P[i + 1]], w = b - a - .13; if (w < .3) continue; const l = min(.5, w * .42); f.en("noyer"); for (const [p, s] of [[a + .065, 1], [b - .065, -1]]) f.dans(p + s * l / 2, H - l / 2, -.045, { tz: s * 45 }, g => g.boite(0, -.035, 0, l * 1.36, .07, .06, .008)); }
  const barre = (y, h, z, e, dans) => { let a = -L / 2; for (const [c, r] of [...trous.filter(t => dans && t[2].porte), [L / 2, 0]]) { const b = c - r; f.boite((a + b) / 2, y, z, b - a, h, e, .008); a = c + r; } };
  f.en("noyer"); barre(0, .11, -.04, .08, true); barre(S - .04, .07, -.04, .08, true); f.boite(0, H, -.055, L, .17, .11, .012);
  enduit(-L / 2, L / 2, H + .16, 3.2); f.en("noyer").boite(0, 3.18, -.05, L, .22, .1, .012); f.en("ebene"); for (let i = 0, n = Math.ceil(L / .32); i < n; i++) f.boite(-L / 2 + L * (i + .5) / n, 3.4, -.08, L / n - .006, 1.7, .03, .004);
  f.en("ebene"); for (const s of [-1, 1]) f.boite(s * (L / 2 + .055), -.2, -.08, .1, 5.3, .17, .01);
  if (porte) {
    const w = porte / 2; f.en("noyer"); for (const s of [-1, 1]) f.boite(s * (w + .02), 0, -.06, .08, 2.24, .12); f.boite(0, 2.14, -.06, porte + .2, .1, .12);
    for (const s of [-1, 1]) { const c = s * w / 2; f.en("chene").boite(c, .02, -.085, w - .01, .8, .035); f.en("noyer"); for (const k of [.02, .74, 2.02]) f.boite(c, k, -.075, w - .01, .1, .045); for (const t of [-1, 1]) f.boite(c + t * (w / 2 - .035), .02, -.075, .07, 2.1, .045); f.en(["shoji", "#d8c6b4", .9], .8).face([[c - w / 2, .84, -.085], [c + w / 2, .84, -.085], [c + w / 2, 2.03, -.085], [c - w / 2, 2.03, -.085]], [0, 0, 1], p => [p[0], p[1] - .84, 0]); f.en("noyer"); for (const t of [-1, 1]) f.boite(c + t * w * .16, .84, -.08, .014, 1.2, .016, .002); for (let i = 1; i < 4; i++) f.boite(c, .84 + i * .3, -.08, w - .14, .012, .016, .002); f.en("laiton").tour([[0, 0], [.03, 0], [.03, .006], [.02, .01]], 16); }
    f.en("fer"); f.boite(-.055, .98, -.05, .012, .16, .016).boite(.055, .98, -.05, .012, .16, .016);
  }
  const proches = P.filter(p => abs(p) < L / 2 - .3), qui = proches.length > 3 ? [proches[0], proches[proches.length - 1]] : proches.slice(0, 2); for (const p of qui) applique(f, p, 1.98, lampes);
  return f;
}

const COTES = { porte: { ty: 0, n: [0, 1] }, fond: { ty: 180, n: [0, -1] }, gauche: { ty: 90, n: [1, 0] }, droite: { ty: 270, n: [-1, 0] } };
export function salle({ id, largeur: w, profondeur: p, porte }) {
  const d = des(Math.round(w * 31 + p * 7)), cave = id === "cellar", r = min(1, p * .22, w * .2), murs = {}, lumieres = [], X = w * .22;
  const plans = {
    fond: [w, cave ? { baies: [{ x: w * .24, w: min(1.3, w * .22), y: .98, h: 1.2, niche: true }, { x: -w * .24, w: min(1.3, w * .22), y: .98, h: 1.2, niche: true }] } : { baies: [{ x: X, y: 1.62 > r + .62 ? 1.62 : r + .62, r: min(r, .86), arbre: true }, ...(w > 7 ? [{ x: -w * .27, w: min(1.7, w * .19), y: .98, h: 1.24, niche: true }] : [])] }],
    gauche: [p, { baies: cave ? [] : [{ x: p * .04, w: min(2.1, p * .34), y: .98, h: 1.26 }] }], droite: [p, { baies: cave ? [{ x: 0, w: min(1.3, p * .3), y: .98, h: 1.2, niche: true }] : [{ x: -p * .06, y: 1.6, r: min(.62, p * .13) }] }], porte: [w, { porte, baies: w > 6 && !cave ? [{ x: -w * .3, y: 1.6, r: .42 }, { x: w * .3, y: 1.6, r: .42 }] : [] }],
  };
  for (const [nom, [L, plan]] of Object.entries(plans)) {
    const lampes = [], f = mur(L, { ...plan, d, lampes, cave }), { ty, n } = COTES[nom], pose = { x: -n[0] * w / 2, z: -n[1] * p / 2, cap: { porte: 0, fond: 180, gauche: 270, droite: 90 }[nom] }, c = cos(pose.cap * PI / 180), s = sin(pose.cap * PI / 180);
    murs[nom] = { forme: f.fini(), pose, n }; for (const [x, y, z] of lampes) lumieres.push({ p: [pose.x + x * c - z * s, y, pose.z + x * s + z * c], couleur: [1, .56, .25], force: y < 1.9 ? .2 : .6, portee: y < 1.9 ? 1.6 : 4.6, vacille: .03, mur: nom });
  }
  const f = new Forme(), m = .1; f.en(["sol", "#ffffff", .4]).face([[-w / 2 - m, 0, -p / 2 - m], [w / 2 + m, 0, -p / 2 - m], [w / 2 + m, 0, p / 2 + m], [-w / 2 - m, 0, p / 2 + m]], [0, 1, 0]);
  f.en("ebene"); for (const s of [-1, 1]) { f.boite(s * (w / 2 + .06), -.26, 0, .16, .258, p + .28, .012); f.boite(0, -.26, s * (p / 2 + .06), w + .28, .258, .16, .012); }
  const haut = new Forme(), n = w > 11 ? 3 : 1; for (let i = 0; i < n; i++) { const x = (i - (n - 1) / 2) * w / n; lanterne(haut, x, LAMPE, 0, 1.25); haut.en("fer").tube([[x, LAMPE + .34, 0], [x, 5, 0]], .006, 6); if (i !== (n - 1) / 2) lumieres.push({ p: [x, LAMPE, 0], couleur: [1, .62, .32], force: 4, portee: 8, vacille: .02 }); }
  return { murs, sol: f.fini(), haut: haut.fini(), lumieres, lune: cave ? null : { c: [-X, plans.fond[1].baies[0].y], r: min(r, .86) } };
}
