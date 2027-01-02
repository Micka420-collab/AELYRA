// Filme l'aperçu image par image, sans écran, puis écrit un MP4.
//   node tools/vfx/filmer.mjs page.html film.json bande.wav|sons/ sortie.mp4 [navigateurs]
//   node tools/vfx/filmer.mjs page.html film.json --sons evenements.json      écrit seulement les sons à jouer, pour mixer.py
// film.json : { "ips", "taille": [l, h], "segments": [{ "plan", "de", "a", "vitesse" }] }, et au besoin "titres", "reglages", "crf", "silences".
// Les sons viennent des fiches jouées par le moteur : [nom, instant dans la scène, force, [x, y, z]]. « sons » dans film.json les remplace.
// Avec un dossier, chaque son est posé à son instant ; avec un fichier .wav, la bande déjà mixée est utilisée telle quelle.
// Chaque navigateur calcule sa part des images ; tout dépend de l'instant demandé, l'ordre ne compte pas.
import { spawn, execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [page, filmF, sons, sortie, nb = '4'] = process.argv.slice(2);
if (!sortie) { console.error('usage : filmer.mjs page.html film.json sons/ sortie.mp4 [navigateurs]'); process.exit(1); }
const { chromium } = createRequire(process.env.PLAYWRIGHT || '/opt/node-tools/node_modules/')('playwright');
const film = JSON.parse(fs.readFileSync(filmF, 'utf8')), [L, H] = film.taille, IPS = film.ips;
const NAVIGATEUR = { args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] };
const temps = [];
for (const s of film.segments) { const n = Math.round((s.a - s.de) / s.vitesse * IPS); for (let i = 0; i < n; i++) temps.push({ t: s.de + i / IPS * s.vitesse, plan: s.plan, titre: s.titre, i, n }); }
const dossier = fs.mkdtempSync(path.join(os.tmpdir(), 'film-'));
const debut = Date.now(); let faites = 0;

// Joue la scène sans rien dessiner et relève chaque son déclenché.
async function evenements() {
  const b = await chromium.launch(NAVIGATEUR), p = await b.newPage(); p.on('pageerror', e => { console.error('page :', e.message); process.exit(1); });
  await p.goto(pathToFileURL(path.resolve(page)).href);
  const r = await p.evaluate(async ([r, segments]) => { const m = await ouvrir({ ...r, sol: 64, ombre: 64 }), P = partition(m); return { scene: P.nom, duree: P.DUREE, titres: P.titres, sons: P.sons(60), ...P.roles, oreilles: segments.map(s => P.oreille(s.plan, s.de + .4 * (s.a - s.de))), erreurs: m.noyau.erreurs }; }, [film.reglages || {}, film.segments]);
  await b.close(); if (r.erreurs) { console.error('FICHES REFUSÉES\n' + r.erreurs); process.exit(1); } return r;
}
const joue = await evenements(); film.sons ??= joue.sons; film.titres ??= joue.titres;
if (sons === '--sons') { fs.writeFileSync(sortie, JSON.stringify({ scene: joue.scene, duree: joue.duree, acteurs: joue.acteurs, trajets: joue.trajets, actions: joue.actions, segments: film.segments.map((s, i) => ({ ...s, oreille: joue.oreilles[i] })), silences: film.silences || [], sons: film.sons }, null, 1) + '\n'); console.log(sortie, film.sons.length, 'sons'); process.exit(0); }

async function tourner(k, n) {
  const b = await chromium.launch(NAVIGATEUR);
  const p = await b.newPage({ viewport: { width: 320, height: 200 } }); p.on('pageerror', e => { console.error('page :', e.message); process.exit(1); });
  await p.goto(pathToFileURL(path.resolve(page)).href);
  await p.evaluate(async ([l, h, r, titres]) => {
    const m = await ouvrir(r), P = partition(m), c = document.createElement('canvas'); c.width = l; c.height = h; const x = c.getContext('2d'), toile = document.getElementById('toile');
    window.image = (t, plan, titre, i, n) => {
      m.dessine(P.etat(t, plan), l, h); x.drawImage(toile, 0, 0);
      const e = h / 720, voile = (a, b, s) => Math.max(0, Math.min(1, (s - a) / .12, (b - s) / .25));
      x.textBaseline = 'alphabetic'; x.fillStyle = 'rgba(233,225,210,.62)'; x.font = `${15 * e}px "DejaVu Sans", sans-serif`; x.fillText("Aperçu hors d'Unreal, mannequins d'essai", 22 * e, h - 20 * e);
      if (titre) { x.textAlign = 'right'; x.globalAlpha = .8 * Math.min(1, i / 12, (n - i) / 12); x.fillText(titre, l - 22 * e, h - 20 * e); x.globalAlpha = 1; x.textAlign = 'left'; }
      if (plan === 'jeu') for (const [a, b, texte] of titres) { const o = voile(a, b, t); if (o > 0) { x.globalAlpha = o; x.font = `600 ${30 * e}px "DejaVu Serif", Georgia, serif`; x.shadowColor = 'rgba(0,0,0,.7)'; x.shadowBlur = 12 * e; x.fillStyle = '#f3e9da'; x.fillText(texte, 24 * e, 52 * e); x.fillStyle = '#ff5c8a'; x.fillRect(24 * e, 64 * e, (90 + 240 * Math.min(1, (t - a) / .3)) * e, 2 * e); x.shadowBlur = 0; x.globalAlpha = 1; } }
      return c.toDataURL('image/jpeg', .96);
    };
  }, [L, H, film.reglages || {}, film.titres || []]);
  for (let j = k; j < temps.length; j += n) {
    const q = temps[j], d = await p.evaluate(q => image(q.t, q.plan, q.titre, q.i, q.n), q);
    fs.writeFileSync(path.join(dossier, String(j).padStart(5, '0') + '.jpg'), Buffer.from(d.slice(d.indexOf(',') + 1), 'base64'));
    if (++faites % 100 === 0) console.log(faites, '/', temps.length, ((Date.now() - debut) / 1000) | 0, 's');
  }
  await b.close();
}

// ---- son : les WAV posés à leur instant, étirés comme l'image dans les ralentis
function lireWav(f) { const b = fs.readFileSync(f); const o = b.indexOf('data') + 8; return new Int16Array(b.buffer.slice(b.byteOffset + o, b.byteOffset + b.length)); }
function mixer() {
  if (sons.endsWith('.wav')) return sons;
  const SR = 48000, total = temps.length / IPS, x = new Float32Array(Math.ceil((total + .02) * SR) * 2); let depart = 0;
  // « silences » : [de, a, force restante]. Tout ce qui a commencé avant s'efface, pour que le coup suivant tombe dans le vide.
  const retrait = (nom, t0, t) => { let g = 1; for (const [a, b, r] of film.silences || []) if (t0 < b && t > a) g *= r + (1 - r) * Math.max(0, 1 - (t - a) / .03, Math.min(1, (t - b) / .5)); return g; };
  for (const s of film.segments) {
    const duree = (s.a - s.de) / s.vitesse, fin = depart + duree;
    for (const [nom, t, force] of film.sons) {
      if (!fs.existsSync(path.join(sons, nom + '.wav'))) { console.error('son absent :', nom); continue; }
      const w = lireWav(path.join(sons, nom + '.wav')), n = w.length / 2, k0 = Math.round((depart + (t - s.de) / s.vitesse) * SR), m = Math.floor(n / s.vitesse);
      if (t < s.de - .3 || t >= s.a) continue;
      for (let i = 0; i < m; i++) { const j = k0 + i, u = j / SR; if (j < 0 || u >= fin) continue; const y = i * s.vitesse, a = Math.floor(y), f = y - a, q = s.de + (u - depart) * s.vitesse, g = force * (s.son ?? 1) * retrait(nom, t, q) * Math.min(1, (fin - u) / .25, (u - depart) / .01 + .01); for (let c = 0; c < 2; c++) x[j * 2 + c] += g * ((w[a * 2 + c] || 0) * (1 - f) + (w[(a + 1) * 2 + c] || 0) * f) / 32768; }
    }
    depart = fin;
  }
  // Limiteur à anticipation : le niveau baisse 4 ms avant une crête et remonte en 120 ms, sans écraser les écarts.
  const plafond = .80, av = Math.round(.004 * SR), monte = Math.exp(-1 / (.12 * SR)), N = x.length / 2, gain = new Float32Array(N).fill(1);
  let crete = 0; for (const v of x) crete = Math.max(crete, Math.abs(v)); const niveau = Math.max(1, (film.niveau ?? 1.25)) * plafond / Math.max(plafond, crete);
  for (let i = 0; i < N; i++) gain[i] = Math.min(1, plafond / Math.max(1e-6, niveau * Math.max(Math.abs(x[i * 2]), Math.abs(x[i * 2 + 1]))));
  for (let i = N - 2; i >= 0; i--) gain[i] = Math.min(gain[i], gain[i + 1] + 1 / av);
  for (let i = 1; i < N; i++) gain[i] = Math.min(gain[i], 1 - (1 - gain[i - 1]) * monte);
  const d = Buffer.alloc(44 + x.length * 2); d.write('RIFF', 0); d.writeUInt32LE(36 + x.length * 2, 4); d.write('WAVEfmt ', 8); d.writeUInt32LE(16, 16); d.writeUInt16LE(1, 20); d.writeUInt16LE(2, 22); d.writeUInt32LE(SR, 24); d.writeUInt32LE(SR * 4, 28); d.writeUInt16LE(4, 32); d.writeUInt16LE(16, 34); d.write('data', 36); d.writeUInt32LE(x.length * 2, 40);
  for (let i = 0; i < x.length; i++) d.writeInt16LE(Math.round(x[i] * niveau * gain[i >> 1] * 32767), 44 + i * 2);
  const f = path.join(dossier, 'son.wav'); fs.writeFileSync(f, d); return f;
}

// VIDEO=ancien.mp4 garde les images déjà calculées et refait seulement le son.
if (process.env.VIDEO) {
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', process.env.VIDEO, '-i', mixer(), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', sortie], { stdio: 'inherit' });
  fs.rmSync(dossier, { recursive: true }); console.log(sortie, 'son refait'); process.exit(0);
}
const n = +nb; await Promise.all(Array.from({ length: n }, (_, k) => tourner(k, n)));
execFileSync('ffmpeg', ['-v', 'error', '-y', '-framerate', String(IPS), '-i', path.join(dossier, '%05d.jpg'), '-i', mixer(), '-c:v', 'libx264', '-preset', 'slow', '-crf', String(film.crf || 17), '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', sortie], { stdio: 'inherit' });
console.log(sortie, temps.length, 'images', (temps.length / IPS).toFixed(1), 's,', (fs.statSync(sortie).size / 1048576).toFixed(1), 'Mo,', ((Date.now() - debut) / 1000) | 0, 's de calcul');
if (!process.env.GARDER) fs.rmSync(dossier, { recursive: true }); else console.log(dossier);
