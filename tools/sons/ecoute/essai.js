// Essaie la page d'écoute dans un vrai navigateur, sur téléphone et sur ordinateur, avec un carnet de choix factice.
//
// Usage : node essai.js <page préparée par preparer.py> [dossier où garder les vues]
// Demande Playwright et son Chromium. Rien n'est envoyé : les choix restent dans le navigateur d'essai.
// Sort avec le code 1 dès qu'un point est faux ou que la page signale une erreur.
const {chromium} = require('playwright'), http = require('http'), fs = require('fs'), path = require('path');
const [RACINE, VUES] = process.argv.slice(2).map(p => path.resolve(p));
if (!RACINE || !fs.existsSync(path.join(RACINE, 'index.html'))) { console.error('Usage : node essai.js <page préparée> [dossier des vues]'); process.exit(2); }
if (VUES) fs.mkdirSync(VUES, {recursive:true});

const TYPES = {'.html':'text/html; charset=utf-8', '.mp3':'audio/mpeg', '.webp':'image/webp'};
const serveur = http.createServer((q, r) => {
  const nom = decodeURIComponent(q.url.split('?')[0]), f = path.join(RACINE, nom === '/' ? 'index.html' : nom);
  if (!f.startsWith(RACINE + path.sep) || !TYPES[path.extname(f)] || !fs.existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, {'content-type':TYPES[path.extname(f)]}); fs.createReadStream(f).pipe(r);
});

// Le carnet factice garde les documents, prévient les abonnés, et refuse les premières écritures quand on le lui demande.
const CARNET = `(() => {
  const docs = new Map(JSON.parse(localStorage.getItem('faux-carnet') || '[]')), abonnes = [];
  window.__ecrits = []; window.__refus = 0;
  window.__echo = () => abonnes.forEach(f => f(vue()));
  const vue = () => ({docs:[...docs].map(([id, x]) => ({id, exists:true, data:() => x, metadata:{fromCache:false, hasPendingWrites:false}})), metadata:{fromCache:false, hasPendingWrites:false}});
  const db = {
    doc:p => ({set:async x => {
      await new Promise(r => setTimeout(r, 30));
      if (window.__refus-- > 0) throw {code:'unavailable'};
      docs.set(p.split('/')[1], x); window.__ecrits.push([p, x]);
      localStorage.setItem('faux-carnet', JSON.stringify([...docs])); abonnes.forEach(f => f(vue()));
    }}),
    collection:() => ({onSnapshot:f => { abonnes.push(f); setTimeout(() => f(vue()), 60); return () => {}; }})};
  window.claude = {use:async n => n === 'db' ? db : null};
})()`;

(async () => {
  await new Promise(r => serveur.listen(0, '127.0.0.1', r));
  const url = `http://127.0.0.1:${serveur.address().port}/`, nav = await chromium.launch(), fautes = [];
  const dit = (quoi, vrai) => { console.log((vrai ? 'ok   ' : 'FAUX ') + quoi); if (!vrai) fautes.push(quoi); };
  const ouvrir = async (taille, options = {}) => {
    const c = await nav.newContext({viewport:taille, ...options}); await c.addInitScript(CARNET);
    const p = await c.newPage();
    p.on('pageerror', e => fautes.push('erreur : ' + e.message));
    p.on('console', m => m.type() === 'error' && !/fonts\.g/.test(m.text() + m.location().url) && fautes.push('console : ' + m.text() + ' ' + m.location().url));
    await p.goto(url); await p.waitForTimeout(600); return p;
  };
  const p = await ouvrir({width:390, height:844}, {isMobile:true, hasTouch:true, deviceScaleFactor:2});
  const D = JSON.parse(await p.textContent('#donnees')), familles = D.lieux.flatMap(l => l.familles || []), total = familles.length;
  const fiche = id => familles.find(f => f.id === id), [courte, second] = D.lieux, n = courte.reprend.length;
  const lu = s => p.textContent(s), etat = () => p.getAttribute('#jouer', 'aria-pressed'), ouvert = () => p.$eval('#lieux [aria-selected=true]', b => b.dataset.lieu);
  const vue = (q, nom) => VUES ? q.screenshot({path:path.join(VUES, nom + '.png')}) : null, tient = q => q.evaluate(() => document.documentElement.scrollWidth <= innerWidth);
  await vue(p, 'telephone-1'); dit('téléphone : rien ne déborde de côté', await tient(p));

  // La courte liste montre des sons qui vivent ailleurs : un choix fait là se voit aussi chez eux.
  dit(`la page ouvre sur « ${courte.nom} », ${n} sons`, await ouvert() === courte.id && (await p.$$('#rangs button')).length === n && await lu('#nom') === fiche(courte.reprend[0]).nom);
  await p.tap('#garde'); await p.waitForTimeout(300);
  dit('garder passe au suivant sans quitter la liste', await ouvert() === courte.id && await lu('#nom') === fiche(courte.reprend[1]).nom);
  const chez = D.lieux.find(l => (l.familles || []).some(f => f.id === courte.reprend[0]));
  await p.tap('#onglet-' + chez.id); await p.waitForTimeout(150);
  dit(`le même choix se voit dans « ${chez.nom} »`, await lu(`#onglet-${chez.id} small`) === `1/${chez.familles.length}` && (await p.$$eval('#rangs em', x => x.map(y => y.textContent))).includes('Gardé'));
  await p.tap('#onglet-' + courte.id); await p.waitForTimeout(100);
  for (let i = 1; i < n; i++) { await p.tap('#garde'); await p.waitForTimeout(40); }
  await p.waitForTimeout(200);
  dit(`la liste finie, on passe à « ${second.nom} » et la page le dit`, await ouvert() === second.id && /^C.est tout pour/.test(await lu('#note')) && await lu(`#onglet-${courte.id} small`) === `${n}/${n}`);

  await p.tap('#jouer'); await p.evaluate(() => { window.__ecrits.length = 0; });
  await p.tap('#jouer'); await p.waitForTimeout(900); dit('un son joue', await etat() === 'true'); await vue(p, 'telephone-2');
  await p.tap('#jouer'); dit('il s\'arrête', await etat() === 'false');
  await p.tap('#garde'); await p.waitForTimeout(500); dit('garder lance le suivant', await lu('#nom') === second.familles[1].nom && await etat() === 'true');
  await p.tap('#refais'); await p.waitForTimeout(200); dit('« à refaire » ouvre la remarque', await p.isVisible('#mot'));
  await p.fill('#mot', 'trop <b>aigu</b>'); await p.waitForTimeout(1200);
  const e = await p.evaluate(() => window.__ecrits); dit('le carnet reçoit les deux choix et la remarque telle quelle', e.length === 3 && e[2][1].mot === 'trop <b>aigu</b>');
  dit('le compte est juste : ' + await lu('#compte'), (await lu('#compte')).startsWith(`${n + 2} triés sur ${total}`));
  // Le carnet renvoie l'ancien texte pendant la frappe, puis la page est fermée avant l'enregistrement : rien ne doit se perdre.
  await p.fill('#mot', 'trop aigu, trop court'); await p.evaluate(() => window.__echo()); await p.waitForTimeout(1200);
  dit('un écho du carnet n\'efface pas la remarque en cours', await p.evaluate(() => window.__ecrits.at(-1)[1].mot) === 'trop aigu, trop court');
  await p.fill('#mot', 'trop aigu'); await p.reload(); await p.waitForTimeout(900);
  dit('une remarque tapée juste avant de fermer la page est retrouvée, et envoyée', await p.inputValue('#mot') === 'trop aigu' && await p.evaluate(() => window.__ecrits.some(([, x]) => x.mot === 'trop aigu')));

  // Une famille à plusieurs prises : une prise seule s'arrête, « comme dans le jeu » les tire au hasard sans répéter.
  const k = Math.max(...familles.filter(f => f.rythme).map(f => f.prises.length)), serie = familles.find(f => f.rythme && f.prises.length === k), sien = D.lieux.find(l => (l.familles || []).includes(serie));
  await p.tap('#onglet-' + sien.id); await p.tap(`#rangs button:nth-child(${sien.familles.indexOf(serie) + 1})`); await p.waitForTimeout(1600);
  dit(`« ${serie.nom} » montre ses ${k} prises`, await p.$$eval('#prises button', b => b.length) === k); await vue(p, 'telephone-3');
  await p.tap('#prises button:nth-child(5)'); await p.waitForTimeout(160); dit('la prise 5 s\'allume', await p.$eval('#prises button:nth-child(5)', b => b.classList.contains('ici')));
  await p.waitForTimeout(600 + 1000 * serie.prises[4][1]); dit('elle s\'arrête seule', await etat() === 'false');
  await p.tap('#situation'); await p.waitForTimeout(400); const suite = [];
  for (let i = 0; i < 46; i++) { suite.push(await p.$$eval('#prises button', b => b.findIndex(x => x.classList.contains('ici')))); await p.waitForTimeout(90); }
  const tirees = suite.filter((x, i) => x >= 0 && x !== suite[i - 1]); dit('comme dans le jeu, au hasard : ' + tirees.join(' '), new Set(tirees).size >= 4); await p.tap('#jouer');

  await p.evaluate(() => { window.__refus = 1; }); await p.tap('#refais'); await p.waitForTimeout(300); dit('un refus du carnet se dit', /^Pas encore/.test(await lu('#note')));
  const repris = await p.waitForFunction(id => window.__ecrits.at(-1)?.[0] === 'avis/' + id, serie.id, {timeout:6000}).then(() => true, () => false);
  await p.waitForTimeout(100); dit('il est repris tout seul', repris && /^Tes choix/.test(await lu('#note')));
  await p.tap('#refais'); await p.waitForTimeout(300); dit('un second appui efface le choix', await p.evaluate(() => window.__ecrits.at(-1)[1].choix === ''));
  const boucle = familles.find(f => f.boucle), elle = D.lieux.find(l => (l.familles || []).includes(boucle));
  await p.tap('#onglet-' + elle.id); await p.tap(`#rangs button:nth-child(${elle.familles.indexOf(boucle) + 1})`); await p.waitForTimeout(1500);
  dit('une boucle joue', await etat() === 'true' && await p.isHidden('#situation')); await vue(p, 'telephone-4'); await p.tap('#jouer');
  await p.tap('#onglet-refaire'); await p.waitForTimeout(200); dit('la liste « à refaire » est juste', (await p.$$('#rangs button')).length === 1);
  const triees = new Set(await p.evaluate(() => JSON.parse(localStorage.getItem('faux-carnet')).filter(([, x]) => x.choix).map(([id]) => id))).size;
  await p.reload(); await p.waitForTimeout(600); dit('tout est retrouvé après rechargement : ' + await lu('#compte'), (await lu('#compte')).startsWith(`${triees} triés`));

  const q = await ouvrir({width:1280, height:800}); await q.click('#onglet-' + sien.id); await q.click('#rangs button:nth-child(1)'); await q.waitForTimeout(600); await vue(q, 'ordinateur');
  await q.keyboard.press('ArrowRight'); await q.waitForTimeout(300); dit('le clavier passe au suivant', await q.textContent('#nom') === sien.familles[1].nom);
  for (const [l, h] of [[720, 900], [360, 640]]) dit(`${l} pixels : rien ne déborde de côté`, await tient(await ouvrir({width:l, height:h})));
  console.log(fautes.length ? 'FAUTES\n' + [...new Set(fautes)].join('\n') : 'aucune faute'); await nav.close(); serveur.close(); process.exit(fautes.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
