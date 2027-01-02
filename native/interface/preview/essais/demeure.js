// Essai de « Ma demeure » : le serveur qui juge et garde l'aménagement (tools/estate/housing.py), et une vraie salle dessinée derrière l'écran.
//
// Les volumes de la salle sont provisoires (essais/demeure/) ; leurs largeurs et leurs profondeurs sont celles de la règle. Le jeu montre ses modèles.
import { depense, verrouille } from "../serveur.js";

const LIBRE = { x: 240, y: 214, w: 966, h: 372 }, DROIT = { x: 12, y: 214, w: 416, h: 350 };      // place laissée à la salle, en points
const copie = x => structuredClone(x);

// ---------------------------------------------------------------- Règle de l'aménagement, comme Estates.check_layout
function arrondi(v) {                                             // au millimètre ; l'exact milieu va au chiffre pair
  const a = Math.abs(v), n = Math.floor(a * 1000), r = Number.isInteger(a * 16) && !Number.isInteger(a * 8) ? (n + n % 2) / 1000 : Number(a.toFixed(3));
  return v < 0 ? -r : r;
}
function coins(x, z, w, d, cap) { const a = cap * Math.PI / 180, c = Math.cos(a), s = Math.sin(a); return [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([u, v]) => [x + u * w / 2 * c - v * d / 2 * s, z + u * w / 2 * s + v * d / 2 * c]); }
function touche(p, q) {
  for (const f of [p, q]) for (let i = 0; i < 2; i++) {
    const ax = f[i + 1][0] - f[i][0], az = f[i + 1][1] - f[i][1], [a, b] = [p, q].map(s => s.map(([x, z]) => ax * x + az * z));
    if (Math.max(...a) <= Math.min(...b) + 1e-6 || Math.max(...b) <= Math.min(...a) + 1e-6) return false;
  }
  return true;
}
const PERSONNE = .25, MAILLE = .2;                                  // WALKER et GRID de housing.py, en mètres
function entre(w, p, porte, pleins) {                             // way_in : passée la porte, on atteint au moins la moitié du sol libre
  const nx = Math.trunc((w - PERSONNE) * 2 / MAILLE) + 1, nz = Math.trunc((p - PERSONNE) * 2 / MAILLE) + 1, libre = new Uint8Array(nx * nz).fill(1), X = i => PERSONNE - w + i * MAILLE, Z = k => PERSONNE - p + k * MAILLE;
  for (const [a, b, , d] of pleins) {
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]), h = Math.hypot(d[0] - a[0], d[1] - a[1]), [ux, uz, vx, vz] = [(b[0] - a[0]) / l, (b[1] - a[1]) / l, (d[0] - a[0]) / h, (d[1] - a[1]) / h];
    for (let i = 0; i < nx; i++) for (let k = 0; k < nz; k++) {
      const x = X(i) - a[0], z = Z(k) - a[1], u = x * ux + z * uz, v = x * vx + z * vz;
      if (-PERSONNE < u && u < l + PERSONNE && -PERSONNE < v && v < h + PERSONNE) libre[i * nz + k] = 0;
    }
  }
  const total = libre.reduce((n, l) => n + l, 0), reste = []; let vues = 0;
  const visiter = (i, k) => { if (i >= 0 && k >= 0 && i < nx && k < nz && libre[i * nz + k]) { libre[i * nz + k] = 0; vues++; reste.push([i, k]); } };
  for (let i = 0; i < nx; i++) for (let k = 0; k < nz; k++) if (Math.abs(X(i)) <= porte.largeur / 2 && Z(k) <= porte.degagement - p) visiter(i, k);
  while (reste.length) { const [i, k] = reste.pop(); visiter(i + 1, k); visiter(i - 1, k); visiter(i, k + 1); visiter(i, k - 1); }
  return vues * 2 >= total;
}
function juger(regles, noms, salle, lignes) {                     // rend { raison } ou { range }
  if (lignes.length > Math.min(regles.maximum, salle.maximum)) return { raison: "Trop de meubles pour cette pièce" };
  const w = salle.largeur / 2, p = salle.profondeur / 2, seuil = coins(0, -p + regles.porte.degagement / 2, regles.porte.largeur, regles.porte.degagement, 0), range = [], pleins = [], tapis = [], bati = (salle.fixes || []).map(([nom, x, z, l, d]) => [nom, coins(x, z, l, d, 0)]);
  for (const l of lignes) {
    if (!Array.isArray(l) || l.length !== 4 || typeof l[0] !== "string" || !l.slice(1).every(v => typeof v === "number" && Number.isFinite(v) && Math.abs(v) <= 1000)) return { raison: "Aménagement illisible" };
    const id = l[0], [x, z, cap] = l.slice(1).map(arrondi), m = regles.meubles.find(f => f.id === id); if (!m) return { raison: "Ce n’est pas un meuble" };
    const boite = coins(x, z, m.w, m.d, cap), couche = m.tapis ? tapis : pleins;
    if (!boite.every(([a, b]) => Math.abs(a) <= w + 1e-6 && Math.abs(b) <= p + 1e-6)) return { raison: noms[id] + " dépasse du mur" };
    const contre = bati.find(([, b]) => touche(boite, b)); if (contre) return { raison: noms[id] + " touche " + contre[0] };
    if (couche.some(b => touche(boite, b))) return { raison: noms[id] + " touche un autre meuble" };
    if (!m.tapis && touche(boite, seuil)) return { raison: noms[id] + " bloque la porte" };
    let tour = cap % 360; if (tour < 0) tour += 360; tour = arrondi(tour) % 360; couche.push(boite); range.push([id, x, z, tour]);
  }
  return entre(w, p, regles.porte, [...pleins, ...bati.map(([, b]) => b)]) ? { range } : { raison: "On ne pourrait plus entrer dans la pièce" };
}

export default {
  ecran: "Demeure", nom: "Demeure", touche: "KeyH",
  pages: [["Outils", 0], ["Gauche", 274], ["Salle", 548], ["Droite", 822], ["Pièce", 1096]],
  suite: nom => /^Case_\d+$/.test(nom) ? 4 : nom === "Geste_00" || nom === "Geste_01" ? 2 : -1,
  aide: "Les volumes de cette salle sont provisoires, à leurs mesures vraies : le jeu montre les vrais modèles. Clique un meuble pour le choisir, encore pour le prendre ; ou fais-le glisser. La molette le tourne, ou rapproche la vue.",

  async demarrer(jeu, donnees) {
    this.d = donnees; this.demeures = copie(donnees.demeures); this.ici = 0; this.noms = Object.fromEntries(jeu.catalogue.items.map(i => [i.id, i.name])); this.favoris = [];
    jeu.feed("regles", donnees.regles); jeu.feed("favoris", this.favoris); this.revenir(jeu);
    if (typeof document !== "undefined") await this.ouvrirSalle(jeu);
  },
  revenir(jeu) {
    const jour = Math.floor(jeu.heure() / 86400);
    for (const d of this.demeures) if (!d.guilde) { d.sac = jeu.monde.sac; d.caisse = jeu.monde.or; } else if (d.par_jour !== null) d.reste = Math.max(0, d.par_jour - (d.depense?.[0] === jour ? d.depense[1] + d.depense[2] : 0));
    const d = this.demeures[this.ici]; d.or = jeu.monde.or; jeu.feed("demeure", d); this.demander?.();
  },
  releve(jeu) {                                                   // comparé au serveur de référence
    return { or: jeu.monde.or, sac: { ...jeu.monde.sac }, demeures: Object.fromEntries(this.demeures.map(d => [d.id, { caisse: d.guilde ? d.caisse : jeu.monde.or, depense: d.guilde ? d.depense : null, sac: d.guilde ? { ...d.sac } : null, salles: Object.fromEntries(d.salles.filter(s => s.batie).map(s => [s.id, [s.murs, s.sols, copie(s.disposition)]])) }])) };
  },

  temps(jeu) { this.revenir(jeu); },

  repondre(jeu, verbe, args) {
    if (verbe === "preferer_meuble") { this.favoris = args[1] === "1" ? [...this.favoris, args[0]] : this.favoris.filter(i => i !== args[0]); return null; }   // simple préférence d'affichage
    if (!["estate.furnish", "estate.style", "estate.room"].includes(verbe)) return undefined;
    const [id, piece, ...suite] = args, d = this.demeures.find(x => x.id === id); if (!d) return "Domaine inconnu";
    if (!(verbe === "estate.room" ? d.batir : d.decorer)) return "Tu n’as pas ce droit ici";
    const s = d.salles.find(x => x.id === piece), sac = d.guilde ? d.sac : jeu.monde.sac, regles = this.d.regles;
    if (verbe === "estate.furnish") {
      if (!s?.batie) return "Cette pièce n’est pas construite";
      if (suite[1] && JSON.stringify(JSON.parse(suite[1])) !== JSON.stringify(s.disposition)) return "La salle a changé";     // une autre personne vient de l'aménager
      const { raison, range } = juger(regles, this.noms, s, JSON.parse(suite[0])); if (raison) return raison;
      const change = {}; for (const [l, sens] of [[range, 1], [s.disposition, -1]]) for (const [i] of l) change[i] = (change[i] || 0) + sens;
      for (const i of Object.keys(change).sort()) if (change[i] > (sac[i] || 0)) return `Il manque : ${this.noms[i]}`;
      for (const [i, n] of Object.entries(change)) { sac[i] = (sac[i] || 0) - n; if (!sac[i]) delete sac[i]; }
      s.disposition = range;
    } else if (verbe === "estate.style") {
      const [part, style] = suite, ou = { walls: "murs", floors: "sols" }[part]; if (!s?.batie || !ou) return "Pièce inconnue";
      const f = regles[ou].find(x => x.id === style); if (!f) return "Finition inconnue";
      if (s[ou] !== style) { if (jeu.monde.or < f.prix) return "Or insuffisant"; jeu.monde.or -= f.prix; s[ou] = style; }     // la personne paie, même chez sa guilde
    } else {
      if (!s) return "Pièce inconnue"; if (s.batie) return "Cette pièce existe déjà";
      if (suite[0] !== undefined && suite[0] !== "" && +suite[0] !== s.prix) return "Le prix a changé";
      const compte = d.guilde && d.retire && depense(d.par_jour, d.depense, Math.floor(jeu.heure() / 86400), s.prix);
      if (d.guilde && !d.retire) return "Ton rang ne permet pas de dépenser le trésor"; if (d.guilde && verrouille(jeu)) return verrouille(jeu); if (d.guilde && !compte) return "Limite de retrait du jour atteinte";
      if ((d.guilde ? d.caisse : jeu.monde.or) < s.prix) return "Or insuffisant";
      if (d.guilde) for (const g of this.demeures.filter(x => x.guilde)) Object.assign(g, { caisse: d.caisse - (g === d ? 0 : s.prix), depense: compte }); else jeu.monde.or -= s.prix;
      if (d.guilde) d.caisse -= s.prix;
      Object.assign(s, { batie: true, murs: regles.murs[0].id, sols: regles.sols[0].id, disposition: [] });
    }
    this.revenir(jeu);
    return "";
  },

  autre(jeu, hasard = Math.random) {                              // une autre personne déplace ou range un meuble de la salle montrée, et valide
    const d = this.demeures[this.ici], s = d.salles.find(x => x.id === this.vue?.salle.id) || d.salles.find(x => x.batie), sac = d.guilde ? d.sac : jeu.monde.sac;
    if (!s?.disposition.length) return false;
    const n = Math.floor(hasard() * s.disposition.length), reste = s.disposition.filter((_, i) => i !== n), [id, , , cap] = s.disposition[n]; let neuve = null;
    for (let essai = 0; essai < 60 && !neuve; essai++) neuve = juger(this.d.regles, this.noms, s, [...reste, [id, arrondi((hasard() - .5) * s.largeur), arrondi((hasard() - .5) * s.profondeur), cap]]).range;
    if (!neuve) { neuve = reste; sac[id] = (sac[id] || 0) + 1; }
    s.disposition = neuve; this.revenir(jeu); jeu.montrer(); return true;
  },

  panneau(jeu, boite) {
    boite.innerHTML = `<label for="chez">Demeure</label><div class="rang" id="chez"></div><div class="rang"><button id="recu">Recevoir un meuble</button><button id="or">Recevoir 100\u00A0or</button></div><div class="rang"><button id="autre">Quelqu’un change la salle</button></div><div class="rang"><button id="fin">Rendu fin</button></div>`;
    const chez = boite.querySelector("#chez"), dit = () => { this.revenir(jeu); jeu.montrer(); }, marquer = () => [...chez.children].forEach((b, i) => b.setAttribute("aria-pressed", i === this.ici));
    chez.append(...this.demeures.map((d, i) => { const b = document.createElement("button"); b.textContent = d.nom; b.onclick = () => { this.ici = i; marquer(); dit(); }; return b; })); marquer();
    boite.querySelector("#recu").onclick = () => { const f = this.d.regles.meubles[Math.floor(Math.random() * this.d.regles.meubles.length)].id, sac = this.demeures[this.ici].guilde ? this.demeures[this.ici].sac : jeu.monde.sac; sac[f] = (sac[f] || 0) + 1; jeu.dire(`${this.noms[f]} : reçu.`); dit(); };
    boite.querySelector("#or").onclick = () => { jeu.monde.or += 100; dit(); };
    boite.querySelector("#autre").onclick = () => { jeu.dire(this.autre(jeu) ? "Quelqu’un d’autre vient d’aménager cette salle." : "Rien n’a pu bouger ici."); };
    const fin = boite.querySelector("#fin"); fin.setAttribute("aria-pressed", !!this.fin); fin.onclick = () => { this.regler(!this.fin); fin.setAttribute("aria-pressed", this.fin); };
  },

  // ---------------------------------------------------------------- La salle, et ce que la souris ou le doigt y vise
  scene(jeu, s) { this.vue = s && typeof s === "object" ? s : null; if (this.vue && this.rendu) { this.rendu.montre(this.vue); this.demander(); } },
  async ouvrirSalle(jeu) {
    const { Rendu } = await import("./demeure/rendu.js"), monde = jeu.widget("Monde"), racine = jeu.widget("Racine"), toile = document.createElement("canvas");
    toile.id = "salle"; toile.style.cssText = "position:sticky;left:0;top:0;display:block;pointer-events:none"; racine.prepend(toile); monde.style.touchAction = "none";
    const bas = document.createElement("style"); bas.textContent = '.pages [data-nom="Racine"] .bas.bas { translate: calc(var(--suit) + 48px) 272px; }'; document.head.append(bas); for (const n of ["Avis_Bloc", "Etat"]) jeu.widget(n).classList.add("bas");      // téléphone droit : sous la barre, visible de toutes les pages
    try { this.rendu = new Rendu(toile); } catch (e) { toile.remove(); jeu.dire("Ce navigateur ne dessine pas la salle : tout reste jouable aux flèches."); return; }
    const calme = matchMedia("(prefers-reduced-motion: reduce)"); let attente = 0, avant = 0, mesures = 0, bouge = true; this.fin = true; this.rendu.vif = !calme.matches;
    const cadre = () => {                                         // du repère de la maquette aux pixels de la toile
      const t = toile.getBoundingClientRect(), m = racine.querySelector('[data-nom="Cadrage"] > .SizeBox').getBoundingClientRect(), k = m.width / 1536 || 1, q = toile.width / (t.width || 1), droit = document.body.classList.contains("pages"), l = droit ? DROIT : LIBRE;
      return [{ x: ((droit ? 0 : m.left - t.left) + l.x * k) * q, y: (m.top - t.top + l.y * k) * q, w: l.w * k * q, h: l.h * k * q }, k * q, t, q];
    };
    const dessiner = t => {
      attente = 0; const cache = toile.closest(".absent"), L = racine.parentElement?.clientWidth, H = racine.parentElement?.clientHeight; if (!toile.isConnected || cache || !L || !H || !this.vue) return;
      const vif = this.rendu.vif; if (vif && !bouge && t - avant < 30) { this.demander(); return; }             // trente images par seconde suffisent aux flammes
      const q = Math.min(this.fin ? 2 : .7, (this.fin ? devicePixelRatio || 1 : .7), Math.sqrt((this.fin ? 3.4e6 : .7e6) / (L * H))), W = Math.max(2, Math.round(L * q)), h = Math.max(2, Math.round(H * q)); if (toile.width !== W || toile.height !== h) { toile.width = W; toile.height = h; } toile.style.width = `${L}px`; toile.style.height = `${H}px`;
      const [zone, k] = cadre(), debut = performance.now(); bouge = this.rendu.image(zone, k, avant ? (t - avant) / 1000 : 0); avant = t;
      if (mesures < 4) { const gl = this.rendu.gl; gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4)); if (mesures++ && performance.now() - debut > 110 && !this.force) this.regler(false); }   // machine lente : image plus légère, sans animation
      if (this.rendu.vif) this.demander();
    };
    this.demander = () => { attente ||= requestAnimationFrame(dessiner); };
    this.regler = (fin, force = false) => { this.fin = fin; this.force = force; this.rendu.qualite = fin ? 2 : 1; this.rendu.vif = fin && !calme.matches && !force; bouge = true; this.demander(); };
    toile.addEventListener("webglcontextlost", e => e.preventDefault()); toile.addEventListener("webglcontextrestored", () => { this.rendu = new Rendu(toile); this.regler(this.fin); if (this.vue) this.rendu.montre(this.vue); });
    addEventListener("resize", () => { bouge = true; this.demander(); });

    let vise = "", prise = null, avale = false; const doigts = new Map();
    document.addEventListener("keydown", () => { this.rendu.fige = false; }, true); document.addEventListener("pointerdown", e => { this.rendu.fige = monde.contains(e.target); }, true);
    const viser = e => { const [, , t, q] = cadre(), r = this.rendu.touche((e.clientX - t.left) * q, (e.clientY - t.top) * q), d = r ? { x: Math.round(r.x * 1000) / 1000, z: Math.round(r.z * 1000) / 1000, meuble: r.meuble } : {}, cle = JSON.stringify(d); if (cle !== vise) { vise = cle; jeu.feed("viser", d); } return r; };
    monde.addEventListener("pointerdown", e => {
      doigts.set(e.pointerId, [e.clientX, e.clientY]); avale = false; if (e.button) return; const r = viser(e); prise = doigts.size === 1 ? { x: e.clientX, y: e.clientY, r } : null; if (e.pointerType === "touch") jeu.montrer();
    });
    monde.addEventListener("pointermove", e => {
      if (doigts.has(e.pointerId) && doigts.size === 2) {          // deux doigts qui s'écartent rapprochent la vue
        const loin = () => { const [a, b] = [...doigts.values()]; return Math.hypot(a[0] - b[0], a[1] - b[1]); }, l = loin(); doigts.set(e.pointerId, [e.clientX, e.clientY]); this.ecart = (this.ecart || 0) + loin() - l; if (Math.abs(this.ecart) > 46) { monde.dispatchEvent(new WheelEvent("wheel", { deltaY: -this.ecart, bubbles: true, cancelable: true })); this.ecart = 0; } avale = true; return;
      }
      if (doigts.has(e.pointerId)) doigts.set(e.pointerId, [e.clientX, e.clientY]);
      const tenu = this.vue?.meubles.some(m => m.tenu);
      if (prise?.r && !tenu && prise.r.meuble >= 0 && this.vue.meubles.some(m => m.rang === prise.r.meuble) && Math.hypot(e.clientX - prise.x, e.clientY - prise.y) > 6) { jeu.feed("saisir", { meuble: prise.r.meuble }); prise = { glisse: true }; try { monde.setPointerCapture(e.pointerId); } catch { /* pointeur déjà levé */ } }
      if (e.pointerType === "touch" && !tenu && !prise?.glisse) return;
      if (tenu || prise?.glisse) this.rendu.fige = true; const r = viser(e); monde.style.cursor = tenu || prise?.glisse ? "grabbing" : r?.meuble >= 0 ? "grab" : "default"; jeu.montrer();
    });
    const fin = e => { doigts.delete(e.pointerId); if (prise?.glisse) { jeu.feed("lacher", {}); avale = true; jeu.montrer(); } prise = null; };
    monde.addEventListener("pointerup", fin); monde.addEventListener("pointercancel", fin);
    monde.addEventListener("pointerleave", () => { if (vise && vise !== "{}" && !prise?.glisse) { vise = "{}"; jeu.feed("viser", {}); jeu.montrer(); } });
    monde.addEventListener("click", e => { if (avale) { e.stopPropagation(); avale = false; } });
    for (const nom of ["touchstart", "touchmove"]) monde.addEventListener(nom, e => e.stopPropagation(), { passive: true });       // glisser dans la salle n'est pas faire défiler une liste
    if (this.vue) this.rendu.montre(this.vue); this.demander();
  },
};
