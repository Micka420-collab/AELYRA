'use strict';
// Décor et mise en scène de l'aperçu. Une scène (design/vfx/scenes) dit qui agit et quand ; le moteur C++ dit quoi montrer.
const lin = h => [1, 3, 5].map(i => { const c = parseInt(h.substr(i, 2), 16) / 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4; });
const LUMIERE_SOIR = { uSoleil: V.unit([.42, -.80, .40]), uSoleilC: [1.95, 1.12, .70], uCielH: [.050, .062, .125], uCielB: [.15, .095, .10], uSolC: [.060, .046, .040], uBrume: [.070, .056, .078] };
const PIERRE = lin('#8d8272'), PALETTE = { joueur: [lin('#2a2530'), lin('#cfc3ab'), lin('#b88a4a'), lin('#d9dce4'), lin('#5d4430'), [0, 0, 0], lin('#4a3026'), [0, 0, 0]].flat(), hache: [lin('#262a2c'), lin('#cfc3a8'), lin('#a9743a'), lin('#c9c6bd'), lin('#4d3a29'), [0, 0, 0], lin('#54361f'), [0, 0, 0]].flat(), arme_hache: [lin('#262a2c'), lin('#7d7266'), lin('#a9743a'), lin('#dcd8ce'), lin('#4d3a29'), [0, 0, 0], lin('#54361f'), [0, 0, 0]].flat(), cible: [lin('#23262b'), lin('#5c6266'), lin('#6d5a3c'), lin('#9a9da6'), lin('#5d4430'), [0, 0, 0], lin('#2a2522'), [0, 0, 0]].flat(), pierre: Array(8).fill(PIERRE).flat() };
const rigide = (p, a = 0, s = 1) => { const c = Math.cos(a) * s, d = Math.sin(a) * s; return new Float32Array([c, -d, 0, p[0], d, c, 0, p[1], 0, 0, s, p[2]]); };
const DECOR = [[-5.2, -5.6, .3, 1.05, 0], [-1.6, -7.9, 1.5, .9, 1], [2.3, -7.2, .1, 1.12, 0], [6.2, -6.1, -.6, .95, 1], [8.8, -2.6, 1.3, 1.1, 0], [9.6, 2.4, 1.8, .8, 1], [-8.8, -1.8, 1.4, 1.15, 0], [4.4, -10.5, .4, 1.35, 0], [-4.6, -10.8, -.3, 1.25, 1], [11.6, -6.6, .8, 1.3, 0]]
  .map(([x, y, a, s, k]) => ({ mesh: k ? 'pierre2' : 'pierre', fixe: true, os: rigide([x, y, -.06], a, s), couleurs: PALETTE.pierre, sansOmbre: Math.hypot(x, y) > 5 }));

async function images(sources) { const r = {}; await Promise.all(Object.entries(sources).map(async ([k, s]) => { if (typeof s !== 'string') { r[k] = s; return; } const i = new Image(); i.src = s; await i.decode(); r[k] = i; })); return r; }
async function ouvrir(reglages = {}) {
  DONNEES.images = await images(DONNEES.images); DONNEES.couches = JSON.parse(DONNEES.fiches.couches); DONNEES.style = JSON.parse(DONNEES.fiches.style);
  const b = atob(DONNEES.wasm), o = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) o[i] = b.charCodeAt(i);
  const m = moteur(document.getElementById('toile'), DONNEES, reglages); m.noyau = await ouvrirNoyau(o, DONNEES.fiches); m.reglages = reglages; return m;
}

// ---- mouvements cuits par tools/vfx/gestes.py
function piste(g) {
  const b = atob(g.m), o = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) o[i] = b.charCodeAt(i);
  const m = new Float32Array(o.buffer), n = g.os * 12;
  return { coupes: g.coupes, lire(t) { // mélange deux images voisines
    const x = serre(t * g.cadence, 0, g.images - 1.001), i = Math.floor(x), k = x - i, r = new Float32Array(n); for (let j = 0; j < n; j++) r[j] = m[i * n + j] * (1 - k) + m[(i + 1) * n + j] * k; return r; } };
}
const REPOS = DONNEES.corps.repos, OS = DONNEES.corps.os;
const point = (m, os, p) => { const k = os * 12; return [0, 1, 2].map(l => m[k + l * 4] * p[0] + m[k + l * 4 + 1] * p[1] + m[k + l * 4 + 2] * p[2] + m[k + l * 4 + 3]); };
const CAPSULES = [['pelvis', 'spine_02', .13], ['spine_02', 'neck_01', .14], ['head', null, .11], ...['r', 'l'].flatMap(c => [['upperarm_' + c, 'lowerarm_' + c, .055], ['lowerarm_' + c, 'hand_' + c, .05], ['thigh_' + c, 'calf_' + c, .08], ['calf_' + c, 'foot_' + c, .06]])];
function capsules(m) { return CAPSULES.map(([a, b, r]) => [point(m, OS.indexOf(a), REPOS[a]), b ? point(m, OS.indexOf(b), REPOS[b]) : point(m, OS.indexOf(a), [0, 0, 1.78]), r]); }
// Place un mouvement dans le monde : décalage et demi-tour éventuel.
function placer(m, p, a = 0) {
  if (!a && !p[0] && !p[1] && !p[2]) return m; const c = Math.cos(a), s = Math.sin(a), r = new Float32Array(m.length);
  for (let i = 0; i < m.length; i += 12) for (let k = 0; k < 4; k++) { const x = m[i + k], y = m[i + 4 + k]; r[i + k] = x * c - y * s + (k === 3 ? p[0] : 0); r[i + 4 + k] = x * s + y * c + (k === 3 ? p[1] : 0); r[i + 8 + k] = m[i + 8 + k] + (k === 3 ? p[2] : 0); }
  return r;
}

// ---- étoffe : deux pans accrochés à la ceinture, calculés une fois au départ (décor de l'aperçu, hors du jeu)
function pans(p, duree, souffles, lieu = () => [0, 0, 0], angle = 0) {
  const PAS = 1 / 240, N = 13, L = .078, H = 120, attaches = [[-.10, .085, 1.02], [-.115, -.055, 1.02]], nb = Math.ceil(duree * H) + 1, trace = new Float32Array(nb * 2 * N * 3);
  const os = OS.indexOf('pelvis'), brins = attaches.map(a => { const m = placer(p.lire(0), lieu(0), angle), h = point(m, os, a); return Array.from({ length: N }, (_, i) => { const q = [h[0] - .02 * i, h[1], h[2] - L * i * .98]; return { q, v: q.slice() }; }); });
  let k = 0;
  for (let s = 0; s <= nb * 2; s++) {
    const t = s * PAS, m = placer(p.lire(t), lieu(t), angle), caps = capsules(m).filter((_, i) => i < 2 || i % 4 >= 1);
    brins.forEach((b, j) => {
      const h = point(m, os, attaches[j]);
      for (let i = 1; i < N; i++) {
        const o = b[i], v = V.moins(o.q, o.v); o.v = o.q; let q = V.plus(o.q, V.fois(v, .988)); q[2] -= 9.8 * PAS * PAS;
        const vent = [Math.sin(t * 1.7 + i * .3 + j) * .5 - .5, Math.sin(t * 2.3 + i * .5 + j * 2) * .6, 0]; for (const w of souffles) if (t >= w.t && t < w.t + .16) { const d = V.moins(q, w.p), l = Math.max(V.long(d), .4), f = w.f / l * (1 - (t - w.t) / .16); vent[0] += d[0] / l * f; vent[1] += d[1] / l * f; vent[2] += (Math.abs(d[2]) / l + .5) * f; }
        o.q = V.plus(q, V.fois(vent, PAS * PAS));
      }
      b[0].q = h; b[0].v = h;
      for (let r = 0; r < 10; r++) for (let i = 1; i < N; i++) {
        const a = b[i - 1], c = b[i], d = V.moins(c.q, a.q), l = V.long(d), e = (l - L) / l; if (i === 1) c.q = V.moins(c.q, V.fois(d, e)); else { a.q = V.plus(a.q, V.fois(d, e * .5)); c.q = V.moins(c.q, V.fois(d, e * .5)); }
        if (r % 3 === 0) { for (const [p0, p1, ray] of caps) { const ba = V.moins(p1, p0), u = serre(V.dot(V.moins(c.q, p0), ba) / V.dot(ba, ba)), n = V.moins(c.q, V.plus(p0, V.fois(ba, u))), z = V.long(n), rr = ray + .025; if (z < rr) c.q = V.plus(c.q, V.fois(n, (rr - z) / z)); } if (c.q[2] < .02) c.q[2] = .02; }
      }
    });
    if (s % 2 === 0 && k < nb) { brins.forEach((b, j) => b.forEach((o, i) => trace.set(o.q, (k * 2 * N + j * N + i) * 3))); k++; }
  }
  return { N, lire(t) { const x = serre(t * H, 0, nb - 1.001), i = Math.floor(x), f = x - i, n = 2 * N * 3, r = new Float32Array(n); for (let j = 0; j < n; j++) r[j] = trace[i * n + j] * (1 - f) + trace[(i + 1) * n + j] * f; return r; } };
}

// ---- mise en scène
const LAC = Object.fromEntries(Object.entries({ ...JSON.parse(DONNEES.fiches.style).classes, ...JSON.parse(DONNEES.fiches.style).voies }).map(([k, c]) => [k, { coeur: lin(c.coeur), teinte: lin(c.teinte), encre: lin(c.encre) }]));
const NBOS = OS.length * 12, RANG = Object.fromEntries(OS.map((n, i) => [n, i])), DEG = Math.PI / 180;
const versAxe = d => { const x = V.unit(d), y = V.unit(V.croix(Math.abs(x[2]) > .9 ? [0, 1, 0] : [0, 0, 1], x)); return quat(x, y, V.croix(x, y)); };

function partition(moteur) {
  const N = moteur.noyau, SC = DONNEES.scene, REGL = moteur.reglages, DUREE = SC.duree;
  const acteurs = Object.entries(SC.acteurs).map(([nom, a]) => ({ nom, ...a, place: a.place || [0, 0, 0], angle: (a.angle || 0) * DEG, sens: [Math.cos((a.angle || 0) * DEG), Math.sin((a.angle || 0) * DEG)], teintes: LAC[a.classe], os: piste(DONNEES.gestes[nom]) })), qui = n => acteurs.find(a => a.nom === n);
  const actions = SC.actions.map((x, k) => {
    const f = DONNEES.techniques[x.technique] || {}, i = N.infos(x.technique); if (!i) throw new Error('effet absent : ' + x.technique);
    const incantation = x.incantation ?? f.incantation ?? 0, source = qui(x.qui), cibles = (x.cibles || []).map(qui);
    return { ...x, f, i, k, source, cibles, incantation, coup: x.t + incantation, touche: x.t + incantation + (incantation > 0 ? 0 : i.contact), graine: x.graine ?? 97 * (k + 1) };
  });
  // Bonds et percées : le serveur déplace le corps à vitesse constante (0,25 s), le geste reste sur place.
  const lieu = (acteur, t) => actions.reduce((p, a) => a.source === acteur && a.elan ? V.plus(p, V.fois([...a.elan, 0], serre((t - a.coup) / (a.elan_duree ?? .25)))) : p, acteur.place);
  const demande = (a, phase, t, cible, ancres) => ({ effet: a.technique, phase, t, incantation: a.incantation, rayon: a.f.rayon, portee: a.f.portee, largeur: a.f.largeur, angle: a.f.angle, puissance: a.f.puissance, taille: a.source.taille ?? 1, tailleCible: (cible && cible.taille) ?? 1, element: a.f.element, lien: a.lien || 'moi', graine: a.graine, ancres });

  // Le temps du corps vient du moteur : il s'arrête un instant à chaque impact, pour celui qui frappe comme pour celui qui reçoit.
  const NEUTRE = { sol: [0, 0, 0], sens: [1, 0] }, enCours = (acteur, t) => { let r = null; for (const a of actions) if (a.t <= t && (a.source === acteur || (a.cibles.includes(acteur) && a.touche <= t))) r = a; return r; };
  let gestes = new Map(); const lancerGestes = t => { gestes = new Map(); for (const a of actions) if (a.t <= t) { const id = N.jouer(demande(a, 'geste', a.t, a.cibles[0], a.depart || NEUTRE)); gestes.set(a.k, id); if (a.cibles.length && t >= a.touche && x_touche(a)) N.toucher(id); } };
  const x_touche = a => a.touche_cible !== false;
  const horloge = (acteur, t) => { const a = enCours(acteur, t); if (!a) return t; const id = gestes.get(a.k), g = id ? N.temps(id, t) : -1; return g < 0 ? t : a.t + g; };
  const pose = (acteur, t) => placer(acteur.os.lire(horloge(acteur, t)), lieu(acteur, t), acteur.angle);
  const os = m => m.slice(0, NBOS), arme = m => m.slice(NBOS, NBOS + 12), surArme = (m, l) => { const w = arme(m); return [0, 1, 2].map(i => w[i * 4] * l[0] + w[i * 4 + 1] * l[1] + w[i * 4 + 2] * l[2] + w[i * 4 + 3]); };
  const colonne = (w, i) => V.unit([w[i], w[4 + i], w[8 + i]]);
  function ancres(a, cible, t, m = pose(a.source, t)) {
    const s = a.source, d = DONNEES.corps.armes[s.arme || 'aucune'], w = arme(m), j = n => point(m, RANG[n], REPOS[n]), ici = lieu(s, t), r = { sol: ici, buste: j('spine_03'), tete: j('head'), main: j('hand_r'), gauche: j('hand_l'), talon: surArme(m, d.talon), pointe: surArme(m, d.pointe), arme: quat(colonne(w, 0), colonne(w, 1), colonne(w, 2)), sens: s.sens };
    if (cible) { const c = pose(cible, t), k = n => point(c, RANG[n], REPOS[n]); Object.assign(r, { cible: k('spine_03'), pieds: lieu(cible, t), front: k('head') }); const v = [cible.place[0] - ici[0], cible.place[1] - ici[1]], l = Math.hypot(...v); if (l > .01) r.sens = [v[0] / l, v[1] / l]; }
    else { const v = V.plus(ici, [s.sens[0] * (a.f.portee || 2), s.sens[1] * (a.f.portee || 2), 0]); Object.assign(r, { cible: V.plus(v, [0, 0, 1.2]), pieds: v, front: V.plus(v, [0, 0, 1.6]) }); }
    r.zone = a.zone || r.pieds; return r;
  }
  // Ancres du départ de chaque phase, calculées une seule fois.
  N.vider(); lancerGestes(DUREE + 60);
  const evenements = []; for (const a of actions) {
    const p = a.i.phases; a.depart = ancres(a, a.cibles[0], a.t);
    if (p.includes('marque')) for (const c of a.cibles.length ? a.cibles : [null]) evenements.push({ t: a.t, a, phase: 'marque', c, ancres: ancres(a, c, a.t) });
    if (p.includes('coup')) evenements.push({ t: a.coup, a, phase: 'coup', c: a.cibles[0], ancres: ancres(a, a.cibles[0], a.coup) });
    if (p.includes('impact') && x_touche(a)) for (const c of a.cibles) evenements.push({ t: a.touche, a, phase: 'impact', c, ancres: ancres(a, c, a.touche) });
    if (p.includes('zone')) evenements.push({ t: a.coup, a, phase: 'zone', c: a.cibles[0], duree: a.zone_duree ?? a.f.zone_duree ?? 4, ancres: ancres(a, a.cibles[0], a.coup) });
    if (p.includes('etat')) for (const c of a.cibles.length ? a.cibles : [a.source]) evenements.push({ t: a.touche, a, phase: 'etat', c, duree: a.etat_duree ?? a.f.etat_duree ?? 4, ancres: ancres(a, c, a.touche) });
  }
  N.vider();

  // Vide le moteur, rejoue tout ce qui a commencé avant t, puis place les ancres du moment : l'image ne dépend que de t.
  function rejouer(t) {
    N.vider(); lancerGestes(t); const poses = new Map(acteurs.map(a => [a, pose(a, t)])), roles = new Map();
    for (const a of actions) { const id = gestes.get(a.k); if (id) { N.suivre(id, ancres(a, a.cibles[0], t, poses.get(a.source))); roles.set(id, { source: a.source, cible: a.cibles[0] }); } }
    for (const e of evenements) if (e.t <= t) { const id = N.jouer({ ...demande(e.a, e.phase, e.t, e.c, e.ancres), duree: e.duree, touche: true }); if (id) { roles.set(id, { source: e.a.source, cible: e.c }); N.suivre(id, ancres(e.a, e.c, t, poses.get(e.a.source))); } }
    return { poses, roles };
  }

  const souffles = actions.filter(a => a.souffle).map(a => { N.vider(); lancerGestes(a.touche + .02); const p = surArme(pose(a.source, a.touche + .02), DONNEES.corps.armes[a.source.arme || 'aucune'].pointe); return { t: a.touche, p: [p[0], 0, 0], f: a.souffle }; }); N.vider();
  const drape = acteurs.find(a => a.etoffe), etoffes = drape && pans(drape.os, DUREE, souffles, t => lieu(drape, t), drape.angle);
  const cameras = Object.fromEntries(Object.entries(SC.plans).map(([k, p]) => [k, N.calculer(p)]));
  const RALENTI = [.022, .046, .072], FANTOME = [1, 2 / 3, 1 / 3];

  function etat(t, plan = 'jeu', o = {}) {
    const g = { ...REGL, ...o }, cam = { roulis: 0, ...cameras[plan](t) }, { poses, roles } = rejouer(t), lu = N.lire(cam.oeil, t, g), e = lu.ecran, jour = 1 - e.nuit;
    const r = { temps: t, couches: o.couches === false ? [] : lu.couches, laissees: lu.laissees, lampes: lu.lampes, etats: [], corps: [], capsules: [], amas: [], jour, lumiere: { ...LUMIERE_SOIR, uSoleilC: V.fois(LUMIERE_SOIR.uSoleilC, 1 - .968 * e.nuit) }, centre: cam.centre || SC.centre || [1, 0, .9],
      post: { halo: .13, expo: 1.3, radial: e.flou, aberration: e.aberration, choc: e.choc, chocA: e.encre, chocB: V.mel(e.coeur, [1, 1, 1], .2), chocC: e.teinte, centre: e.centre } };
    const chaleur = new Map();
    for (const c of lu.corps) {
      const a = (c.cible ? roles.get(c.id)?.cible : roles.get(c.id)?.source); if (!a) continue; const m = poses.get(a), pinceau = { mode: c.mode, age: c.age, coeur: c.coeur, teinte: c.teinte, encre: c.encre };
      if (c.effet === 'lame') { chaleur.set(a, (chaleur.get(a) || 0) + c.force); continue; }
      if (c.effet === 'remanence') RALENTI.forEach((d, i) => { const q = pose(a, t - d), force = c.force * FANTOME[i] * .9; if (force > .02) { r.etats.push({ ...pinceau, mesh: a.mesh, os: os(q), force }); if (a.arme) r.etats.push({ ...pinceau, mesh: a.arme, fixe: true, os: arme(q), force: force * 1.2 }); } });
      else { r.etats.push({ ...pinceau, mesh: a.mesh, os: os(m), force: c.force }); if (a.arme && c.effet !== 'eclair') r.etats.push({ ...pinceau, mesh: a.arme, fixe: true, os: arme(m), force: c.force }); }
      if (c.effet === 'absence' && c.force > .02) a.cache = t;
    }
    for (const a of acteurs) {
      const m = poses.get(a), feu = 2.2 + (chaleur.get(a) || 0), k = a.teintes, couleurs = PALETTE[a.couleurs || 'joueur'], os_ = os(m), caps = capsules(m); r.capsules.push(...caps); r.amas.push(caps[0][0]);
      if (a.cache === t) continue;
      r.corps.push({ mesh: a.mesh, couleurs, coeur: k ? [...k.teinte, 4 + feu * .5] : [...lin('#ff7350'), 5], os: os_ });
      if (a.arme) r.corps.push({ mesh: a.arme, couleurs: PALETTE['arme_' + a.arme] || couleurs, coeur: k ? [...V.mel(k.teinte, k.coeur, serre(feu / 22)), feu] : [...lin('#ff7350'), 5], fixe: true, os: arme(m) });
      if (a === drape) { r.corps.push({ mesh: 'etoffe', couleurs, fixe: true, os: rigide([0, 0, 0]) }); r.etoffe = etoffes.lire(horloge(a, t)); }
    }
    r.corps.push(...DECOR.map(d => ({ ...d, decor: true })));
    // poussière dans la lumière du soir : décor de l'aperçu, pas un effet d'attaque
    if (g.poussiere !== false) { r.couches.push({ forme: 'gerbe', matiere: 'etincelle', p: [.8, -1.2, .1], q: versAxe([0, .2, 1]), A: [.05, .35, 1.5, 4.5], B: [-.02, .15, .0045, 0], C: [t + 6, 14, 12, -9], D: [0, 0, 0, 0], nombre: 170, coeur: lin('#ffe2b8'), teinte: lin('#d9a066'), encre: lin('#3a2614'), gain: 1.1 * jour, graine: .61, ordre: 2 }); r.couches.sort((x, y) => (x.ordre || 0) - (y.ordre || 0)); }
    const s = lu.secousse; r.camera = { oeil: V.plus(cam.oeil, s.oeil), cible: V.plus(cam.cible, s.vise), fov: cam.fov * (1 - s.serre), roulis: cam.roulis + s.roulis };
    return r;
  }
  // Tous les sons déclenchés, dans l'ordre : [nom, instant, force, position]. Lus une seule fois, à la cadence du jeu.
  function sons(cadence = 60) {
    const r = []; N.vider(); const lances = new Set(); gestes = new Map();
    for (let i = 0; i <= DUREE * cadence; i++) {
      const t = i / cadence, vifs = [];
      for (const a of actions) if (a.t <= t) { if (!gestes.has(a.k)) gestes.set(a.k, N.jouer(demande(a, 'geste', a.t, a.cibles[0], a.depart))); if (a.cibles.length && t >= a.touche && x_touche(a)) N.toucher(gestes.get(a.k)); }
      for (const e of evenements) if (e.t <= t && !lances.has(e)) { lances.add(e); e.id = N.jouer({ ...demande(e.a, e.phase, e.t, e.c, e.ancres), duree: e.duree, touche: true }); }
      for (const a of actions) if (gestes.get(a.k)) vifs.push([gestes.get(a.k), a, a.cibles[0]]); for (const e of evenements) if (lances.has(e) && e.id) vifs.push([e.id, e.a, e.c]);
      for (const [id, a, c] of vifs) N.suivre(id, ancres(a, c, t));
      const net = x => Math.round(x * 1e4) / 1e4; for (const s of N.lire([0, 0, 1.6], t, { qualite: 4 }).sons) r.push([s.son, net(s.t), net(s.force), s.p.map(net)]);
    }
    N.vider(); return r;
  }
  // Ce qu'il faut au mélange des sons : qui frappe, d'où, et l'oreille, placée à la caméra de chaque plan.
  const net = v => v.map(x => Math.round(x * 1e4) / 1e4), oreille = (plan, t) => { const c = cameras[plan](t); return [net(c.oeil), net(c.cible)]; };
  const trajet = a => { const r = []; for (const x of actions) if (x.source === a && x.elan) for (let i = 0; i <= 10; i++) { const t = x.coup + (x.elan_duree ?? .25) * i / 10; r.push([net([t])[0], ...net(lieu(a, t))]); } return r; };
  const roles = { trajets: Object.fromEntries(acteurs.map(a => [a.nom, trajet(a)]).filter(([, r]) => r.length)), acteurs: Object.fromEntries(Object.entries(SC.acteurs).map(([k, a]) => [k, [...(a.place || [0, 0, 0]), a.angle || 0]])), actions: SC.actions.map(a => ({ t: a.t, qui: a.qui, technique: a.technique, cible: a.cibles?.[0] })) };
  return { etat, sons, oreille, roles, DUREE, acteurs, actions, titres: SC.titres || [], nom: SC.nom };
}
