// Le moteur C++ des effets (native/vfx), compilé en WebAssembly : l'aperçu montre exactement ce que le jeu calcule.
const PHASES = ['geste', 'marque', 'coup', 'impact', 'zone', 'etat'], ELEMENTS = ['none', 'stone', 'sap', 'frost', 'fire', 'storm', 'echo'], LIENS = ['moi', 'sur_moi', 'allie', 'ennemi'];
const ENDROITS = ['sol', 'buste', 'tete', 'main', 'gauche', 'talon', 'pointe', 'cible', 'pieds', 'front', 'zone'];

async function ouvrirNoyau(octets, fiches) {
  const { instance } = await WebAssembly.instantiate(octets, { wasi_snapshot_preview1: new Proxy({}, { get: () => () => 0 }) }), W = instance.exports; W._initialize?.();
  const dec = new TextDecoder(), enc = new TextEncoder();
  const texte = p => { const m = new Uint8Array(W.memory.buffer); let e = p; while (m[e]) e++; return dec.decode(m.subarray(p, e)); };
  const avec = (s, f) => { const b = enc.encode(s), p = W.vx_alloc(b.length + 1); new Uint8Array(W.memory.buffer).set(b, p); const r = f(p, b.length); W.vx_free(p); return r; };
  if (W.vx_layer_size() !== 164) throw new Error('couche de taille inattendue');
  let noms = null;
  function recharger(f) { // f : { couches, style, coupes, fiches: [texte…] }
    W.vx_reset(); const lire = (genre, s) => avec(s, (p, n) => W.vx_load(genre, p, n)); lire(0, f.couches); lire(1, f.style); lire(2, f.coupes); for (const x of f.fiches) lire(3, x);
    const e = texte(W.vx_errors()); noms = JSON.parse(texte(W.vx_ready())); noms.rang = Object.fromEntries(noms.effets.map((n, i) => [n, i])); return e;
  }
  const erreurs = recharger(fiches);
  const demande = () => new Float64Array(W.memory.buffer, W.vx_request(), 64);
  function ancres(d, a) { ENDROITS.forEach((n, i) => { const p = a[n] || a.sol; for (let k = 0; k < 3; k++) d[16 + i * 3 + k] = p[k]; }); const o = 16 + ENDROITS.length * 3; d[o] = a.sens[0]; d[o + 1] = a.sens[1]; (a.arme || [0, 0, 0, 1]).forEach((x, i) => { d[o + 2 + i] = x; }); }
  const infos = n => { const i = noms.rang[n]; if (i === undefined) return null; const [p, contact, cast] = noms.phases[i].split(':'); return { rang: i, geste: noms.gestes[i], phases: PHASES.filter((_, k) => p[k] === '1'), contact: +contact, incantation: +cast }; };
  return {
    erreurs, recharger, infos, get noms() { return noms; },
    jouer(q) {
      const i = noms.rang[q.effet]; if (i === undefined) return 0; const d = demande();
      [i, PHASES.indexOf(q.phase), q.t, q.incantation || 0, q.rayon ?? 2, q.portee ?? 2, q.largeur ?? 1, q.angle ?? 1.5, q.puissance ?? 1, q.taille ?? 1, q.tailleCible ?? 1, q.duree || 0, q.touche ? 1 : 0, Math.max(0, ELEMENTS.indexOf(q.element || 'none')), Math.max(0, LIENS.indexOf(q.lien || 'moi')), q.graine ?? 1].forEach((x, k) => { d[k] = x; });
      ancres(d, q.ancres); return W.vx_play();
    },
    suivre(id, a) { ancres(demande(), a); W.vx_follow(id); },
    toucher: id => W.vx_hit(id), finir: (id, t) => W.vx_stop(id, t), vider: () => W.vx_clear(), temps: (id, t) => W.vx_gesture_time(id, t),
    // Plans de caméra écrits avec les formules des fiches. plan : { formules: {nom: texte}, …: nombre, texte ou liste }. Rend une fonction du temps.
    calculer(plan) {
      const une = (x, nom = '') => { const r = avec(String(x), (p, n) => avec(nom, (q, k) => W.vx_formula(p, n, q, k))); if (r < 0) throw new Error(`« ${x} » ${texte(W.vx_text())}`); return t => W.vx_value(r, t); };
      W.vx_formula_names(); for (const [k, v] of Object.entries(plan.formules || {})) une(v, k);
      const f = Object.entries(plan).filter(([k]) => k !== 'formules' && k !== 'note').map(([k, v]) => [k, Array.isArray(v) ? v.map(x => une(x)) : une(v)]);
      return t => Object.fromEntries(f.map(([k, v]) => [k, Array.isArray(v) ? v.map(g => g(t)) : v(t)]));
    },
    lire(oeil, t, r = {}) {
      const c = new Int32Array(W.memory.buffer, W.vx_collect(oeil[0], oeil[1], oeil[2], t, r.qualite ?? 4, (r.flashs === 'reduit' ? 1 : 0) | (r.danger === 'contraste' ? 2 : 0), r.secousse ?? 1, r.allies ?? 0), 5).slice(), m = W.memory.buffer;
      const bloc = (p, n) => new Float32Array(m, p, n), couches = [], F = bloc(W.vx_layers(), c[0] * 41), O = new Uint8Array(m, W.vx_layers(), c[0] * 164);
      for (let k = 0; k < c[0]; k++) { const f = F.subarray(k * 41, k * 41 + 41), o = k * 164 + 160; couches.push({ p: [...f.subarray(0, 3)], age: f[3], q: [...f.subarray(4, 8)], A: f.slice(8, 12), B: f.slice(12, 16), C: f.slice(16, 20), D: f.slice(20, 24), coeur: f.slice(24, 27), gain: f[27], teinte: f.slice(28, 31), opacite: f[31], encre: f.slice(32, 35), graine: f[35], doux: f[36], nombre: f[37], ordre: f[38], forme: noms.formes[O[o]], matiere: noms.matieres[O[o + 1]] }); }
      const S = bloc(W.vx_sounds(), c[1] * 6), B = bloc(W.vx_bodies(), c[2] * 14), L = bloc(W.vx_lights(), c[3] * 8), E = bloc(W.vx_screen(), 24);
      return {
        couches, laissees: c[4],
        sons: Array.from({ length: c[1] }, (_, k) => ({ son: noms.sons[S[k * 6]], force: S[k * 6 + 1], p: [...S.subarray(k * 6 + 2, k * 6 + 5)], t: S[k * 6 + 5] })),
        corps: Array.from({ length: c[2] }, (_, k) => { const b = B.slice(k * 14, k * 14 + 14); return { id: b[0], effet: noms.corps[b[1]], mode: b[1], cible: !!b[2], force: b[3], age: b[4], coeur: b.slice(5, 8), teinte: b.slice(8, 11), encre: b.slice(11, 14) }; }),
        lampes: Array.from({ length: c[3] }, (_, k) => ({ p: [...L.subarray(k * 8, k * 8 + 3)], r: L[k * 8 + 3], c: [...L.subarray(k * 8 + 4, k * 8 + 7)] })),
        ecran: { choc: E[0], flou: E[1], aberration: E[2], nuit: E[3], centre: [E[4], E[5], E[6]], encre: [E[7], E[8], E[9]], coeur: [E[10], E[11], E[12]], teinte: [E[21], E[22], E[23]] }, secousse: { oeil: [E[13], E[14], E[15]], vise: [E[16], E[17], E[18]], roulis: E[19], serre: E[20] },
      };
    },
  };
}
