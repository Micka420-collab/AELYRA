// Joue avec la page de la Trame comme une vraie personne : souris, clavier, doigt, trois tailles d'écran.
//
//   python native/arena/build.py --trame DOSSIER
//   node native/arena/essai_trame.mjs DOSSIER
//
// Sort 1 au premier défaut, avec ce qui était attendu et la phrase que la page montrait. Playwright doit être installé.
import { createRequire } from "node:module";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

let pw;
for (const base of [process.cwd() + "/", "/usr/lib/node_modules/", "/usr/local/lib/node_modules/"]) { try { pw = createRequire(base)("playwright"); break; } catch { /* dossier suivant */ } }
if (!pw || !process.argv[2]) { console.error(pw ? "Donner le dossier de la page" : "Playwright introuvable"); process.exit(2); }

const PAGE = pathToFileURL(join(resolve(process.argv[2]), "index.html")).href;
const CLASSES = ["blade", "axe", "staff", "necromancer", "bow"];
const navigateur = await pw.chromium.launch(), erreurs = [];
let faits = 0;
function voir(vrai, attendu) { faits++; if (!vrai) throw Error(attendu); }

async function ouvrir(options) {
  const p = await (await navigateur.newContext(options)).newPage();
  p.setDefaultTimeout(6000);
  p.on("pageerror", e => erreurs.push(e.message));
  p.on("console", m => m.type() === "error" && erreurs.push(m.text()));
  await p.goto(PAGE);
  await prete(p);
  return p;
}
const prete = p => p.waitForFunction(() => window.trame && !document.getElementById("enter").disabled);
const etat = p => p.evaluate(() => { const s = trame.state(); return { code: s.now.code, poses: s.now.used.length, libres: s.now.free, niveau: s.level, classe: s.cls }; });
const texte = (p, id) => p.textContent("#" + id);
const niveau = (p, v) => p.$eval("#level", (e, v) => { e.value = v; e.dispatchEvent(new Event("input")); }, String(v));
async function coller(p, code) { await p.fill("#code", code); await p.dispatchEvent("#code", "change"); }

async function souris(p) {
  let s = await etat(p);
  voir(s.niveau === 14 && s.poses === 13 && s.libres === 0, "la page s'ouvre au niveau 14, treize points posés");
  voir((await p.$$(".node")).length === 33, "33 points à l'écran");
  for (const b of (await p.$$("#classes button")).reverse()) {
    await b.click();
    voir(await p.$eval("#weapon", e => e.complete && e.naturalWidth > 0), "une arme porte l'arbre : " + await b.textContent());
  }
  await p.click("#n-blade_feint_1");
  voir(/Tous tes points sont cousus/.test(await texte(p, "why")) && (await etat(p)).poses === 13, "un point de trop est refusé avec des mots : " + await texte(p, "why"));
  await p.click("#clear"); s = await etat(p);
  voir(s.poses === 0 && s.libres === 13, "tout reprendre rend treize points");
  await p.click("#undo");
  voir((await etat(p)).poses === 13, "annuler les remet");
  await p.click("#clear");
  await p.click("#n-blade_ward_10");
  voir(/niveau 20/.test(await texte(p, "why")), "un maître-point dit son niveau : " + await texte(p, "why"));
  await p.click("#n-blade_ward_3");
  voir(/points dans cette branche/.test(await texte(p, "why")), "un étage fermé dit combien il manque : " + await texte(p, "why"));
  for (let i = 0; i < 3; i++) await p.click("#n-blade_ward_1");
  s = await etat(p);
  voir(s.poses === 3 && s.code[0] === "3", "trois rangs");
  await p.click("#n-blade_ward_1");
  voir((await etat(p)).poses === 3, "pas de quatrième rang");
  await p.click("#n-blade_ward_3");
  voir((await etat(p)).poses === 4, "l'étage s'ouvre");
  await p.click("#n-blade_ward_1", { button: "right" });
  voir((await etat(p)).poses === 4 && /tiennent/.test(await texte(p, "why")), "un point qui en porte d'autres ne se retire pas : " + await texte(p, "why"));
  await p.hover("#n-blade_edge_1");
  const survol = await texte(p, "name");
  await p.hover("#card");
  voir(survol !== await texte(p, "name"), "la fiche suit la souris, puis revient au point choisi");
}

async function clavier(p) {
  await p.focus("#n-blade_ward_3");
  await p.keyboard.press("Backspace");
  voir((await etat(p)).poses === 3, "effacer retire un point");
  await p.keyboard.press("Enter");
  voir((await etat(p)).poses === 4, "entrée le coud");
  await p.keyboard.press("Control+z");
  voir((await etat(p)).poses === 3, "Ctrl+Z annule");
}

async function niveaux(p) {
  await p.click("#chips button >> nth=0");
  const plein = (await etat(p)).code;
  for (const [v, poses] of [[5, 4], [1, 0], [14, 13]]) { await niveau(p, v); voir((await etat(p)).poses === poses, `niveau ${v} : ${poses} points`); }
  voir((await etat(p)).code === plein, "remonter rend les mêmes points");
  for (const c of CLASSES) {
    await p.click(`#classes [data-c=${c}]`);
    voir((await p.$$(".node")).length === 33, c + " : 33 points");
    for (let i = 0; i < 6; i++) {
      await p.click(`#chips button >> nth=${i}`);
      for (const v of [24, 13, 7, 2]) { await niveau(p, v); const s = await etat(p); voir(s.poses === v - 1 && s.libres === 0, `${c}, arbre conseillé ${i + 1}, niveau ${v} : accepté en entier par le moteur`); }
      await niveau(p, 24);
    }
  }
}

async function codes(p) {
  await p.click("#classes [data-c=blade]");
  await coller(p, "3");
  voir((await etat(p)).poses === 3 && /posé/.test(await texte(p, "codesay")), "un code juste se pose");
  for (const faux of ["9", "3a", "٣", "3333333333333333333333333333333333333333", "<img src=x onerror=alert(1)>"]) {
    await coller(p, faux);
    voir((await etat(p)).poses === 3 && !/posé/.test(await texte(p, "codesay")), "code refusé : " + faux);
  }
}

async function chute(p) {
  await p.click("#chips button >> nth=3");
  await niveau(p, 14);
  const avant = await etat(p);
  await p.click("#die");
  await p.waitForTimeout(1500);
  const apres = await etat(p);
  voir(avant.code === apres.code && apres.niveau === 14 && apres.poses === 13, "tomber ne change ni le niveau ni l'arbre");
  voir(/À terre/.test(await texte(p, "lost")), "la page dit ce qui est tombé");
  await p.click("#die");
  voir(/zone dangereuse/.test(await texte(p, "lost")), "se rééquiper");
  await p.reload();
  await prete(p);
  voir((await etat(p)).code === apres.code, "l'arbre est là après un rechargement");
}

async function arene(p) {
  await p.click("#enter");
  const cadre = await (await p.waitForSelector("#arena iframe")).contentFrame();
  await cadre.waitForFunction(() => /Ton arbre/.test(document.getElementById("tree").selectedOptions[0]?.textContent || ""), null, { timeout: 15000 });
  await cadre.waitForFunction(() => !document.getElementById("go").disabled);
  await cadre.click("#go");
  await p.waitForTimeout(700);
  voir(!(await cadre.evaluate(() => document.getElementById("err").textContent)), "l'arène accepte l'arbre");
  await p.click("#arena button");
  voir(!(await p.$("#arena iframe")), "retour à l'arbre");
}

async function doigt() {
  const p = await ouvrir({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  const poses = async () => (await etat(p)).poses;
  voir(await p.$eval("#card", e => e.getBoundingClientRect().height < 60) && /Touche un point/.test(await texte(p, "text")), "à l'ouverture, la fiche tient sur une ligne et laisse voir l'arbre");
  await p.tap("#clear");
  await p.evaluate(() => scrollTo(0, 200));
  await p.tap("#n-blade_edge_1");
  voir(await poses() === 0, "le premier toucher montre, sans coudre");
  voir(await p.$eval("#card", e => { const r = e.getBoundingClientRect(); return r.bottom <= innerHeight && r.top > 0; }), "la fiche est à l'écran");
  await p.tap("#n-blade_edge_1");
  voir(await poses() === 1, "le second coud");
  await p.tap("#add");
  voir(await poses() === 2, "bouton coudre");
  await p.tap("#sub");
  voir(await poses() === 1, "bouton reprendre");
  // La fiche se pose sur l'arbre : chaque point touché, même le plus bas, reste en vue au-dessus d'elle.
  const q = await ouvrir({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, reducedMotion: "reduce" });
  for (const id of await q.$$eval(".node", l => l.map(e => e.id))) {
    await q.tap("#" + id);
    voir(await q.evaluate(id => { const [n, c] = [id, "card"].map(x => document.getElementById(x).getBoundingClientRect()); return n.top >= 0 && n.bottom <= c.top && c.bottom <= innerHeight; }, id), id + " caché par sa fiche");
  }
  await q.tap("#loom", { position: { x: 187, y: 6 } });
  voir(await q.$eval("#card", e => e.getBoundingClientRect().height < 60), "toucher à côté referme la fiche");
}

async function tailles() {
  for (const [width, height] of [[390, 844], [720, 1000], [1280, 900]]) {
    const p = await ouvrir({ viewport: { width, height }, hasTouch: width < 760, isMobile: width < 760 });
    voir(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${width} px : rien ne déborde sur le côté`);
    const petits = await p.$$eval("button,select,input", l => l.filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.height < 43.5 || r.width < 43.5); }).map(e => e.id || e.className || e.tagName));
    voir(!petits.length, `${width} px : chaque bouton se touche du doigt, sauf ${petits}`);
    await p.context().close();
  }
}

try {
  const p = await ouvrir({ viewport: { width: 1280, height: 900 } });
  for (const partie of [souris, clavier, niveaux, codes, chute, arene]) await partie(p);
  await doigt();
  await tailles();
  voir(!erreurs.length, "aucune erreur de script : " + erreurs.join(" ; "));
  console.log(`OK page de la Trame : ${faits} vérifications`);
} catch (e) {
  console.error("DÉFAUT après " + faits + " vérifications : " + String(e.message).slice(0, 400));
  process.exitCode = 1;
}
await navigateur.close();
