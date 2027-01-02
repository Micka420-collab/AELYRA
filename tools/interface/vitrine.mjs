// Enregistre ce que la page d'essai donne à chaque écran en l'ouvrant, et le photographie : la vitrine que le jeu rejoue.
//
//   node tools/interface/vitrine.mjs PAGE DOSSIER [--taille 1920x1080] [--ecrans Journal,Carte]
//
// Écrit DOSSIER/<Écran>.json et DOSSIER/page/<Écran>.png. Dans Unreal, `Aelyra.Vitrine DOSSIER` donne les mêmes données au même
// écran et le photographie à son tour : les deux images se comparent alors une à une. Sort 1 si un écran ne s'ouvre pas.
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { extname, join, resolve } from "node:path";

let pw;
for (const base of [process.cwd() + "/", "/usr/lib/node_modules/", "/usr/local/lib/node_modules/"]) { try { pw = createRequire(base)("playwright"); break; } catch { /* dossier suivant */ } }
if (!pw) { console.error("Playwright introuvable"); process.exit(2); }
const [page, dossier, ...reste] = process.argv.slice(2), option = {};
if (!page || !dossier) { console.error("node tools/interface/vitrine.mjs PAGE DOSSIER [--taille 1920x1080] [--ecrans Journal,Carte]"); process.exit(2); }
for (let i = 0; i < reste.length; i += 2) option[reste[i].replace(/^--/, "")] = reste[i + 1];
const [width, height] = (option.taille || "1920x1080").split("x").map(Number), racine = resolve(page);
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".webp": "image/webp" };
const serveur = createServer((q, r) => {
  const f = join(racine, new URL(q.url, "http://x").pathname.replace(/\/$/, "/index.html"));
  if (!f.startsWith(racine) || !existsSync(f)) { r.writeHead(404).end(); return; }
  r.writeHead(200, { "content-type": TYPES[extname(f)] || "text/plain" }).end(readFileSync(f));
}).listen(0);
mkdirSync(join(dossier, "page"), { recursive: true });
const nav = await pw.chromium.launch();
// Une page neuve par écran : rien de ce qu'un autre écran a changé n'entre dans l'enregistrement.
async function ouvrir(nom) {
  const p = await nav.newPage({ viewport: { width, height }, reducedMotion: "reduce" }), erreurs = [];
  p.on("pageerror", e => erreurs.push(e.message));
  await p.goto(`http://localhost:${serveur.address().port}/#${nom}`);
  await p.waitForFunction(() => document.documentElement.dataset.pret, null, { timeout: 15000 }).catch(() => erreurs.push("la page ne s'ouvre pas"));
  return { p, erreurs };
}
const premiere = await ouvrir(""), ecrans = option.ecrans?.split(",") ?? await premiere.p.evaluate(() => [...document.querySelectorAll("#ecrans [data-ecran]")].map(b => b.dataset.ecran));
await premiere.p.close();
let defauts = 0;
for (const nom of ecrans) {
  const { p, erreurs } = await ouvrir(nom), vitrine = await p.evaluate(() => ({ ecran: window.essai?.module.ecran, heure: window.essai?.jeu.heure(), dits: window.essai?.dits })).catch(() => ({}));
  const texte = JSON.stringify(vitrine);
  if (erreurs.length || vitrine.ecran !== nom || !vitrine.dits?.length) { defauts++; console.log(`${nom} : ${erreurs[0] || "rien à enregistrer"}`); await p.close(); continue; }
  writeFileSync(join(dossier, `${nom}.json`), texte);
  await p.evaluate(() => { for (const e of document.querySelectorAll("#essai")) e.remove(); dispatchEvent(new Event("resize")); });   // le panneau d'essai n'existe pas dans le jeu
  await p.waitForTimeout(400);
  await p.screenshot({ path: join(dossier, "page", `${nom}.png`) });
  console.log(`${nom} : ${vitrine.dits.length} données, ${Math.ceil(texte.length / 1024)} Ko`);
  await p.close();
}
await nav.close(); serveur.close();
process.exit(defauts ? 1 : 0);
