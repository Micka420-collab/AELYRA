// Planche d'images fixes d'une scène d'attaque, pour régler les fiches sans tourner de film.
//   node tools/vfx/planche.mjs page.html sortie.jpg "0.95,1,1.05" colonnes largeur hauteur [plan] [réglages JSON]
// Les instants acceptent aussi « début:fin:pas ». Réglages : qualite 0 à 4, flashs "reduit", danger "contraste", allies 0 à 2,
// secousse, sol et ombre (taille des images), lissage, couches false (décor seul). DETAIL=1 liste les couches de chaque instant.
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [page, sortie, instants, colonnes = '4', l = '480', h = '270', plan = 'jeu', reglages = '{}'] = process.argv.slice(2);
if (!instants) { console.error('usage : planche.mjs page.html sortie.jpg "t1,t2,…" colonnes largeur hauteur [plan] [réglages JSON]'); process.exit(1); }
const temps = instants.split(',').flatMap(x => { const [a, b, p] = x.split(':').map(Number); return p ? Array.from({ length: Math.floor((b - a) / p + 1.001) }, (_, i) => +(a + i * p).toFixed(4)) : [a]; });
const { chromium } = createRequire(process.env.PLAYWRIGHT || '/opt/node-tools/node_modules/')('playwright');
const debut = Date.now(), b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const p = await b.newPage({ viewport: { width: 320, height: 200 } });
let fautes = 0; p.on('pageerror', e => { fautes++; console.error('page :', e.message.slice(0, 1500)); });
p.on('console', m => { const t = m.text(); if (!t.includes('GPU stall')) console.log(t); });
await p.goto(pathToFileURL(path.resolve(page)).href);
const image = await p.evaluate(async ({ temps, col, l, h, plan, r, detail }) => {
  const m = await ouvrir({ sol: 1536, ombre: 2048, ...r }); if (m.noyau.erreurs) console.log('FICHES REFUSÉES\n' + m.noyau.erreurs);
  const P = partition(m), etats = temps.map(t => P.etat(t, plan)), paires = [...new Set(etats.flatMap(e => e.couches.map(c => c.forme + '/' + c.matiere)))].map(x => x.split('/'));
  const fautes = m.verifier(paires); if (fautes.length) { for (const f of fautes) console.log('SHADER REFUSÉ ' + f); return null; }
  const c = document.createElement('canvas'), x = c.getContext('2d'), toile = document.getElementById('toile'); c.width = l * col; c.height = h * Math.ceil(temps.length / col); let somme = 0;
  etats.forEach((e, i) => {
    const t0 = performance.now(); m.dessine(e, l, h); m.gl.readPixels(0, 0, 1, 1, m.gl.RGBA, m.gl.UNSIGNED_BYTE, new Uint8Array(4)); if (i) somme += performance.now() - t0;
    const X = (i % col) * l, Y = Math.floor(i / col) * h; x.drawImage(toile, X, Y); x.font = '13px sans-serif'; x.fillStyle = 'rgba(0,0,0,.55)'; x.fillRect(X, Y, 132, 18); x.fillStyle = '#fff'; x.fillText(`${e.temps.toFixed(3)} s  ${e.couches.length} couches`, X + 5, Y + 13);
    if (detail) { const n = {}; for (const k of e.couches) { const s = k.forme + '/' + k.matiere; n[s] = (n[s] || 0) + 1; } console.log(e.temps.toFixed(3), JSON.stringify(n), 'lampes', e.lampes.map(q => Math.max(...q.c).toFixed(1)).join(' '), 'états', e.etats.length, 'laissées', e.laissees); }
  });
  const g = m.gl.getError(); if (g) console.log('ERREUR WebGL', g); if (temps.length > 1) console.log((somme / (temps.length - 1)).toFixed(0), 'ms par image');
  return c.toDataURL('image/jpeg', .92);
}, { temps, col: +colonnes, l: +l, h: +h, plan, r: JSON.parse(reglages), detail: !!process.env.DETAIL });
await b.close();
if (image) { fs.writeFileSync(sortie, Buffer.from(image.slice(image.indexOf(',') + 1), 'base64')); console.log(sortie, temps.length, 'images', ((Date.now() - debut) / 1000).toFixed(1), 's'); }
if (!image || fautes) process.exit(1);
