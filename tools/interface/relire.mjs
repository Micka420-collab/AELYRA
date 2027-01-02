// Relit une page d'essai dans Chromium : captures, textes qui débordent, textes qui se chevauchent, images et widgets manquants.
//
//   node tools/interface/relire.mjs PAGE [--ecran Nom] [--taille 1536x864] [--image fichier.png] [--script fichier.js] [--gestes N] [--survol Nom] [--texte 1.15] [--vif 1]
//
// `--texte` : taille du texte, 1.15 et 1.3 étant les deux crans des réglages.
// `--script` : corps d'une fonction async (essai, jeu, gestes) lancée après l'ouverture, pour amener l'écran dans un état précis.
// `--vif 1` : laisse jouer les entrées en scène. Sans lui, mouvements réduits : tout est à sa place dès l'ouverture.
// `--survol Nom` : la souris passe sur chaque widget Nom_00, Nom_01…, l'écran relu à chacun : une fiche a autant de textes que de lignes à montrer.
// `--gestes N` : N gestes au hasard, l'écran relu après chacun. Sort 1 si un défaut est trouvé. Playwright doit être installé.
import { createServer } from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { extname, join, resolve } from "node:path";

let pw;
for (const base of [process.cwd() + "/", "/usr/lib/node_modules/", "/usr/local/lib/node_modules/"]) { try { pw = createRequire(base)("playwright"); break; } catch { /* dossier suivant */ } }
if (!pw) { console.error("Playwright introuvable"); process.exit(2); }
const [page, ...reste] = process.argv.slice(2), option = {};
for (let i = 0; i < reste.length; i += 2) option[reste[i].replace(/^--/, "")] = reste[i + 1];
const [w, h] = (option.taille || "1536x864").split("x").map(Number), racine = resolve(page);
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".webp": "image/webp" };
const serveur = createServer((q, r) => {
  const f = join(racine, new URL(q.url, "http://x").pathname.replace(/\/$/, "/index.html"));
  if (!f.startsWith(racine) || !existsSync(f)) { r.writeHead(404).end(); return; }
  r.writeHead(200, { "content-type": TYPES[extname(f)] || "text/plain" }).end(readFileSync(f));
}).listen(0);
const nav = await pw.chromium.launch(), p = await nav.newPage({ viewport: { width: w, height: h }, reducedMotion: option.vif ? "no-preference" : "reduce" }), erreurs = [];
p.on("pageerror", e => erreurs.push(`erreur : ${e.message}`));
p.on("console", m => m.type() === "error" && !/404/.test(m.text()) && erreurs.push(`console : ${m.text()}`));
await p.goto(`http://localhost:${serveur.address().port}/#${option.ecran || ""}`);
await p.waitForFunction(() => document.documentElement.dataset.pret, null, { timeout: 15000 }).catch(() => erreurs.push("la page ne s'ouvre pas"));
const montre = await p.evaluate(() => window.essai?.module.ecran);
if (option.ecran && montre !== option.ecran) { console.log(`aucun écran « ${option.ecran} » dans cette page : elle montre « ${montre} »`); process.exit(2); }

// Un texte déborde s'il sort de sa case, de son parent à taille fixe ou de l'écran. Deux textes se chevauchent si leurs lignes se touchent.
const relire = () => p.evaluate(() => {
  const root = window.essai.ecran.root, k = root.querySelector('[data-nom="Cadrage"] > .SizeBox').getBoundingClientRect().width / 1536, vus = [], defauts = [];
  const dialogue = root.querySelector('[data-nom="Dialogue"]:not(.absent), [data-nom="Capture"]:not(.absent)');   // ce qui couvre tout l'écran
  for (const e of (dialogue || root).querySelectorAll(".TextBlock")) {
    if (!e.textContent.trim() || !e.getClientRects().length) continue;
    let voile = 1; for (let a = e; a && a !== root; a = a.parentElement) voile *= +getComputedStyle(a).opacity; if (voile < .05) continue;
    const zone = document.createRange(); zone.selectNodeContents(e); const r = zone.getBoundingClientRect();
    const nom = e.dataset.nom || `« ${e.textContent.slice(0, 40)} »`, coupe = e.classList.contains("coupe") || e.classList.contains("lignes");
    if (e.classList.contains("lignes")) {                         // ses lignes permises doivent tenir en hauteur, sinon la dernière est tranchée
      const ligne = parseFloat(getComputedStyle(e).lineHeight), veut = Math.min(e.scrollHeight, ligne * +getComputedStyle(e).webkitLineClamp), manque = veut - e.clientHeight;
      if (manque > 4) defauts.push(`ligne tranchée de ${Math.round(manque)} points : ${nom} : « ${e.textContent.slice(0, 60)} »`);
    }
    let defile = null; for (let a = e.parentElement; a && a !== root; a = a.parentElement) if (a.classList.contains("ScrollBox")) { defile = a; break; }
    if (!coupe) for (let a = e; a && a !== root; a = a.parentElement) {
      if (a === defile) break;
      const s = a.w?.slot || {}, l = s.w ?? a.w?.w, t = s.h ?? a.w?.h; if (l === undefined && t === undefined) continue;
      const b = a.getBoundingClientRect(), dx = Math.max(b.left - r.left, r.right - b.right) / k, dy = Math.max(b.top - r.top, r.bottom - b.bottom) / k;
      if ((l !== undefined && dx > 1.5) || (t !== undefined && dy > 5)) defauts.push(`déborde de ${Math.round(Math.max(l !== undefined ? dx : 0, t !== undefined ? dy : 0))} points : ${nom} dans ${a.dataset.nom || a.className} : « ${e.textContent.slice(0, 60)} »`);
      break;
    }
    const f = defile?.getBoundingClientRect(), x = coupe ? e.getBoundingClientRect() : r;
    const vu = { nom, e, l: x.left, r: x.right, t: Math.max(x.top, f?.top ?? -1e9), b: Math.min(x.bottom, f?.bottom ?? 1e9) };
    if (vu.b - vu.t > 2) vus.push(vu);
  }
  for (let i = 0; i < vus.length; i++) for (let j = i + 1; j < vus.length; j++) {
    const a = vus[i], b = vus[j], dx = (Math.min(a.r, b.r) - Math.max(a.l, b.l)) / k, dy = (Math.min(a.b, b.b) - Math.max(a.t, b.t)) / k;
    if (dx > 2 && dy > 7) defauts.push(`chevauchement : ${a.nom} et ${b.nom}`);
  }
  window.coupes ??= new Set();                                    // un nom coupé dans une liste se lit en entier dans sa fiche : dit, pas compté
  for (const v of vus) if (v.e?.classList.contains('coupe') && v.e.scrollWidth > v.e.clientWidth + 1) window.coupes.add(`${v.nom} : « ${v.e.textContent} »`);
  return defauts;
});
if (option.texte) { await p.evaluate(t => document.documentElement.style.setProperty("--texte", t), option.texte); await p.waitForTimeout(150); }
const defauts = new Set(await relire());
if (option.script) { await p.evaluate(`(async (essai, jeu, gestes) => {${readFileSync(option.script, "utf8")}})(window.essai, window.essai.jeu, window.essai.geste)`); await p.waitForTimeout(250); for (const d of await relire()) defauts.add(d); }
if (option.image) { await p.waitForTimeout(200); await p.screenshot({ path: option.image }); }
const rangs = option.survol ? await p.evaluate(nom => [...window.essai.ecran.root.querySelectorAll("[data-nom]")].map(e => e.dataset.nom).filter(e => new RegExp(`^${nom}_\\d+$`).test(e)), option.survol) : [];
for (const nom of rangs) {
  const b = await p.locator(`[data-nom="${nom}"]`).boundingBox();
  if (!b) continue;
  await p.mouse.move(b.x + b.width / 2, b.y + b.height / 2);
  await p.waitForTimeout(20);
  for (const d of await relire()) defauts.add(`${d} (${nom})`);
}
for (let i = 0; i < +(option.gestes || 0); i++) {
  await p.evaluate(n => { const G = ["Up", "Down", "Left", "Right", "Accept", "NextTab", "Alt1", "Back", "PageDown", "Down", "Right", "PrevTab"]; let g = G[(n * 7919 + n * n) % G.length]; if (g === "Back" && !window.essai.ecran.root.querySelector('[data-nom="Dialogue"]:not(.absent)')) g = "Down"; window.essai.geste(g); }, i);
  for (const d of await relire()) defauts.add(d);
}
const manque = await p.evaluate(() => [...window.essai.ecran.missing]);
for (const c of await p.evaluate(() => [...window.coupes])) console.log(`coupé : ${c}`);
const widgets = manque.filter(m => !m.includes("/")), images = manque.filter(m => m.includes("/"));
for (const d of [...erreurs, ...defauts, ...widgets.map(m => `widget ou style inconnu : ${m}`)]) console.log(d);
console.log(`${option.ecran || "premier écran"} en ${w} × ${h}${option.texte ? `, texte × ${option.texte}` : ""} : ${erreurs.length + defauts.size + widgets.length} défaut(s), ${images.length} image(s) absente(s)${images.length ? " : " + images.filter(i => !i.startsWith("Icones/")).join(", ") : ""}`);
await nav.close(); serveur.close();
process.exit(erreurs.length + defauts.size + widgets.length ? 1 : 0);
