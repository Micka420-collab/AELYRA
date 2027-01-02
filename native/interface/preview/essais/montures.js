// Essai des montures : soins, harnais, mues, enclos et naissances selon tools/estate/herd.py, tirages au sort compris.
import { lire, refusDeNom } from "../serveur.js";

class Refus extends Error {}
const exige = (vrai, raison) => { if (!vrai) throw new Refus(raison); };
const JAUGES = ["satiety", "rest", "trust", "spark"];

export default {
  ecran: "Montures", nom: "Montures", touche: "KeyO",
  // Téléphone tenu droit : la liste, puis la page en trois volets.
  pages: [["Troupeau", 104], ["Fiche", 484], ["Suite", 776], ["Agir", 980]],
  suite: nom => /^Ligne_\d+$/.test(nom) ? 1 : /^(Forme|Harnais|Parent)_\d+$/.test(nom) ? 3 : -1,
  aide: "Les bêtes viennent d’une partie d’essai. Fais passer le temps pour voir vivre les jauges, les récoltes et la gestation.",

  demarrer(jeu, donnees) {
    this.d = donnees; this.etat = structuredClone(donnees.etat); this.srv = structuredClone(donnees.serveur); this.vu = jeu.heure();
    const { mounts, breeding, feeds, skins } = donnees.regles, par = rows => Object.fromEntries(rows.map(r => [r.id, r]));
    this.r = {
      m: mounts.rules, b: breeding.rules, fixe: donnees.regles.fixed, especes: par(mounts.records), harnais: par(mounts.gear), marques: par(breeding.marks), objets: par(breeding.objects),
      repas: par(feeds), apparences: par(skins), formes: Object.fromEntries(mounts.records.flatMap(f => f.forms).map(f => [f.id, f])), articles: par(jeu.catalogue.items),
    };
    jeu.feed("regles", donnees.regles); this.revenir(jeu);
    const muee = this.etat.betes.find(a => a.form);                                                                // l'écran s'ouvre sur une bête déjà mûrie
    if (muee && !jeu.vise?.length) jeu.feed("montrer", { animal: muee.id, page: 0 });
  },
  revenir(jeu) {
    this.temps(jeu);
    this.etat.or = jeu.monde.or; this.etat.sac = jeu.monde.sac;
    for (const p of this.etat.lieux) p.used = p.places - (p.id ? this.reste(p.id) : this.ecurie());
    for (const k of Object.values(this.etat.lignees)) k.known = false;
    for (const a of [...this.etat.betes, ...this.etat.saillies]) Object.assign(this.etat.lignees[a.id], { known: true, name: a.name, family: a.family, sex: a.sex, coat: a.coat });
    for (const id of Object.keys(this.d.etat.lignees)) if (this.d.etat.lignees[id].known && ![...this.d.etat.betes, ...this.d.etat.saillies].some(a => a.id === id)) this.etat.lignees[id].known = true;
    jeu.feed("etat", this.etat);
    const [lieu] = jeu.vise || [];                                                                                 // un autre écran demande à voir ce lieu
    if (lieu && this.etat.lieux.some(p => p.id === lieu)) jeu.feed("montrer", { animal: "", lieu, page: 4 });
    else if (lieu) jeu.dire("Cet enclos n’existe que dans l’essai des domaines : chaque écran d’essai garde ses propres bêtes.");
  },
  temps(jeu) { const h = jeu.heure(); if (h > this.vu) this.srv.maintenant += (h - this.vu) / 3600; this.vu = h; },
  releve(jeu) {                                             // comparé au serveur de référence
    const net = v => Math.floor(v * 1e4 + .5) / 1e4, { betes, saillies, lieux } = this.etat;
    return {
      or: jeu.monde.or, sac: jeu.monde.sac, tirage: this.srv.tirage, serie: this.srv.serie,
      animaux: Object.fromEntries([...betes, ...saillies].map(a => [a.id, [a.name, a.sex, a.coat, a.genes, a.marks, JAUGES.map(g => net(a.gauges[g])), net(a.growth), a.xp, a.form, a.gear, a.skin, a.pen, a.away, a.litters, net(a.ready),
        a.due === null ? null : net(a.due), a.cared, net(a.product), a.stud, a.parents, a.generation, net(a.inbreeding), a.ancestral, a.bound]])),
      enclos: Object.fromEntries(lieux.filter(p => p.id).map(p => [p.id, [net(p.at), p.used, p.things.map(t => [t.id, t.item, net(t.life)])]])),
    };
  },
  panneau(jeu, boite) {
    boite.innerHTML = `<div class="rang"><button data-h="1">Une heure plus tard</button><button data-h="24">Un jour plus tard</button><button id="caisse">Recevoir une caisse d’éleveur</button></div>
      <div class="rang"><button id="relais">Quitter une guilde : un animal part au relais</button></div>`;
    for (const b of boite.querySelectorAll("[data-h]")) b.onclick = () => { jeu.avancer(3600 * +b.dataset.h); jeu.dire(+b.dataset.h > 1 ? "Un jour a passé." : "Une heure a passé."); };
    boite.querySelector("#relais").onclick = () => {        // comme Herd.sent_away
      const a = this.etat.betes.find(x => x.pen && !x.guild && !x.away);
      if (!a) return jeu.dire("Aucun animal ne vit plus dans un enclos.");
      this.temps(jeu); this.poser(a); Object.assign(a, { pen: null, stud: null, away: true });
      this.revenir(jeu); jeu.montrer(); jeu.dire(`${a.name || "Un animal"} attend maintenant au relais.`);
    };
    boite.querySelector("#caisse").onclick = () => {
      const { sac } = jeu.monde, utiles = [...Object.keys(this.r.repas), ...Object.keys(this.r.objets), ...Object.keys(this.r.harnais), ...Object.keys(this.r.articles).filter(i => /^molt_(shard|heart)_/.test(i)), this.r.m.evolution.revert_item, this.r.m.strains.pollen_item];
      for (const id of utiles) sac[id] = (sac[id] || 0) + (this.r.repas[id] ? 10 : 1);
      this.revenir(jeu); jeu.montrer(); jeu.dire("Rations, objets d’enclos, harnais et objets de mue rejoignent ton sac.");
    };
  },

  // -------------------------------------------------------------- Le temps, comme Herd.settle et Herd._pass_time
  effet(a, nom) { return Object.keys(a.marks).reduce((v, m) => v * (this.r.marques[m].effect[nom] ?? 1), 1); },
  vieillir(a, vitesses, fin) {                              // à vitesse constante : regarder mille fois ou une seule donne le même animal
    const { b } = this.r, heures = fin - a.at, espece = this.r.especes[a.family], eveil = this.effet(a, "spark_mult"), faim = b.hungry_below;
    if (heures <= 0) return;
    let nourri = 0;
    for (const [cle, g] of Object.entries(b.gauges)) {
      const avant = a.gauges[cle], pente = g.per_h * (cle === "rest" && !a.pen ? this.r.fixe.stable_rest : 1) + (vitesses[cle] || 0) * (cle === "spark" ? eveil : 1);
      a.gauges[cle] = Math.min(100, Math.max(Math.min(g.floor, avant), avant + pente * heures));
      if (cle !== "satiety") continue;
      const passe = pente ? Math.min(heures, Math.max(0, (faim - avant) / pente)) : 0;
      nourri = pente < 0 ? passe : pente > 0 ? heures - passe : avant >= faim ? heures : 0;
    }
    const avant = a.growth;
    a.growth += nourri + (heures - nourri) * b.hungry_growth_mult;
    if (a.pen) a.product = Math.min(espece.product.store_max, a.product + Math.max(0, a.growth - Math.max(avant, espece.growth_h)) / espece.product.every_h);
    a.at = fin;
  },
  poser(a) {
    const { maintenant } = this.srv, lieu = a.pen && this.etat.lieux.find(p => p.id === a.pen);
    if (a.away) { a.at = maintenant; return; }
    if (!lieu) { this.vieillir(a, {}, maintenant); return; }
    const heures = maintenant - lieu.at;
    if (heures <= 0) return;
    const bouts = [...new Set(lieu.things.map(t => t.life).filter(v => v > 0 && v < heures))].sort((x, y) => x - y).concat(heures).map(bout => {
      const vitesses = {};
      for (const t of lieu.things) if (t.life >= bout) { const o = this.r.objets[t.item]; vitesses[o.gauge] = (vitesses[o.gauge] || 0) + o.per_h; }
      return [maintenant - (heures - bout), vitesses];
    });
    for (const x of this.etat.betes) if (x.pen === a.pen) for (const [fin, vitesses] of bouts) this.vieillir(x, vitesses, fin);
    for (const t of lieu.things) t.life = Math.max(0, t.life - heures);
    lieu.at = maintenant;
  },
  poserLieu(lieu) { const ici = this.etat.betes.find(a => a.pen === lieu.id); if (ici) this.poser(ici); else lieu.at = this.srv.maintenant; },

  // -------------------------------------------------------------- Lecture
  adulte(a) { return a.growth >= this.r.especes[a.family].growth_h; },
  niveau(a) { return Math.min(this.r.m.level_max, Math.max(1, Math.trunc((a.xp / this.r.m.xp_square) ** .5))); },
  ecurie() { return this.r.b.stable_places - this.etat.betes.filter(a => !a.guild && !a.pen && !a.listed && !a.away).reduce((n, a) => n + this.r.especes[a.family].places, 0); },
  reste(id) { return this.etat.lieux.find(p => p.id === id).places - this.etat.betes.filter(a => a.pen === id).reduce((n, a) => n + this.r.especes[a.family].places, 0); },
  mien(id, decide = false, relais = false) {
    const a = this.etat.betes.find(x => x.id === id);
    if (!a) exige(this.etat.saillies.some(x => x.id === id), "Animal inconnu");
    exige(a && !(decide && a.locked), "Cet animal n’est pas à toi");
    exige(!a.listed, "Cet animal est en vente");
    exige(relais || !a.away, "Il t’attend au relais : fais-lui d’abord une place à l’écurie ou dans un enclos");
    this.poser(a);
    return a;
  },
  enclos(id) { const p = id && this.etat.lieux.find(x => x.id === id); exige(p, "Enclos inconnu"); exige(!p.closed, "Cet enclos n’est pas à toi"); return p; },
  parente(x, y) {
    const memo = new Map(), arbre = this.etat.lignees;
    const va = (a, b, n) => {
      if (!a || !b || n < 0) return 0;
      const cle = a <= b ? `${a} ${b} ${n}` : `${b} ${a} ${n}`;
      if (!memo.has(cle)) {
        const p = arbre[a], q = arbre[b];
        memo.set(cle, a === b ? .5 * (1 + va(p.mother, p.father, n - 1)) : p.order > q.order ? .5 * (va(p.mother, b, n - 1) + va(p.father, b, n - 1)) : .5 * (va(a, q.mother, n - 1) + va(a, q.father, n - 1)));
      }
      return memo.get(cle);
    };
    return va(x, y, this.r.b.breed.pedigree_depth * 2);
  },

  // -------------------------------------------------------------- Gestes
  tire() { return this.d.serveur.tirages[(this.srv.tirage++ - this.d.serveur.tirage) % this.d.serveur.tirages.length]; },   // le hasard du serveur est secret : la page en reçoit la suite
  gagne(a, gains) {
    if ("trust" in gains) for (const m of Object.keys(a.marks)) gains.trust *= this.r.marques[m].effect.trust_mult ?? 1;
    for (const [cle, v] of Object.entries(gains)) a.gauges[cle] = Math.min(100, Math.max(0, a.gauges[cle] + v));
  },
  fertile(a, sexe) {
    const c = this.r.b.breed;
    exige(a.sex === sexe, "Il faut une femelle et un mâle");
    exige(this.adulte(a) && this.niveau(a) >= this.r.m.breed_min_level, `Ils doivent être adultes et de niveau ${this.r.m.breed_min_level}`);
    exige(a.due === null, "Elle attend déjà un petit");
    exige(a.litters < this.r.especes[a.family].litters_max, "Il a déjà donné toutes ses portées");
    exige(this.srv.maintenant >= a.ready, "Il doit se reposer avant une nouvelle portée");
    for (const g of JAUGES) exige(a.gauges[g] >= c[g], `${this.r.b.gauges[g].name} insuffisant : ${Math.trunc(a.gauges[g])} sur ${c[g]}`);
  },
  concevoir(m, f, parente, pollen) {
    const { b } = this.r, c = b.breed, regles = this.r.m.strains, souches = this.r.especes[m.family].strains, cote = paire => paire[Math.trunc(this.tire() * 2)];
    const coat = [cote(m.coat), cote(f.coat)], connues = new Set([...m.coat, ...f.coat].map(s => souches.findIndex(x => x.id === s) + 1));
    for (const w of regles.awakenings) if (w.needs.every(n => connues.has(n)) && this.tire() < w.chance * (pollen ? regles.pollen_mult : 1)) { const i = Math.trunc(this.tire() * 2); coat[i] = souches[w.strain - 1].id; }
    const genes = {};
    for (const apt of Object.keys(m.genes)) genes[apt] = [m, f].map(parent => {
      let g = cote(parent.genes[apt]);
      if (this.tire() < c.mutation_chance) g += this.tire() < c.mutation_up ? 1 : -1;
      return Math.min(b.allele_max, Math.max(1, g));
    });
    const marks = {};
    for (const mark of [...new Set([...Object.keys(m.marks), ...Object.keys(f.marks)])].sort()) if (Object.keys(marks).length < b.marks.inherited_max && this.tire() < b.marks.inherit_chance) marks[mark] = "ancestral";
    const x = this.r.formes[m.form], y = this.r.formes[f.form];
    return { coat, genes, marks, bound: m.bound || f.bound, parents: [m.id, f.id], inbreeding: parente, generation: 1 + Math.max(m.generation, f.generation), ancestral: x && y && x.branch === y.branch ? x.branch : null };
  },

  gestes: {
    "animal.name"(jeu, [id, nom]) {
      const net = nom.normalize("NFC"), tort = refusDeNom(net, this.r.fixe.name_low, this.r.fixe.name_high);
      exige(!tort, tort);
      this.mien(id).name = net;
    },
    "animal.care"(jeu, [id]) {
      const a = this.mien(id), jour = Math.floor(this.srv.maintenant / 24), faits = a.cared[0] === jour ? a.cared[1] : 0, soin = this.r.b.care;
      exige(faits < soin.per_day, "Cet animal a eu assez de soins aujourd’hui");
      a.cared = [jour, faits + 1]; this.gagne(a, { trust: soin.trust, spark: soin.spark }); a.xp += this.r.m.xp.care;
    },
    "animal.feed"(jeu, [id, repas]) {
      const a = this.mien(id), r = this.r.repas[repas];
      exige(r, "Cet animal ne mange pas cela");
      exige(r.any_diet || this.r.especes[a.family].diet.includes(repas), "Ce n’est pas son régime");
      exige(a.gauges.satiety <= this.r.fixe.fed_max, "Il n’a plus faim");
      this.prendre(jeu, repas); this.gagne(a, { satiety: r.satiety, trust: r.trust });
      if (r.any_diet) a.xp += this.r.m.xp.feast;
    },
    "animal.collect"(jeu, [id]) {
      const a = this.mien(id), n = Math.trunc(a.product + 1e-9);
      exige(n >= 1, "Rien à récolter pour l’instant");
      this.rendre(jeu, a, this.r.especes[a.family].product.item_id, n); a.product -= n;
    },
    "animal.move"(jeu, [id, vers]) {
      const a = this.mien(id, false, true), taille = this.r.especes[a.family].places;
      if (!vers) {
        exige(!a.guild, "Un animal de guilde reste à l’enclos");
        exige(this.ecurie() >= taille, "Ton écurie est pleine");
      } else {
        const p = this.enclos(vers);
        exige(!a.guild || p.guild, "Un animal de guilde reste chez sa guilde");
        this.poserLieu(p);
        exige(a.pen !== vers, "Il y est déjà");
        exige(this.reste(vers) >= taille, "Cet enclos est plein");
      }
      a.pen = vers || null; a.away = false;
    },
    "animal.evolve"(jeu, [id, voie]) {
      const a = this.mien(id), regle = this.r.m.evolution, la = this.r.formes[a.form], palier = la ? la.tier + 1 : 1;
      exige(palier <= 2, "Il a déjà achevé sa Mue");
      exige((voie === "a" || voie === "b") && (!la || la.branch === voie), "Il a déjà choisi son autre voie");
      exige(this.adulte(a), "Il est encore trop jeune");
      const niveau = regle.levels[palier - 1] - (a.ancestral === voie ? regle.ancestral_level_cut : 0);
      exige(this.niveau(a) >= niveau, `Il doit atteindre le niveau ${niveau}`);
      exige(a.gauges.trust >= regle.trust, "Il ne te fait pas encore assez confiance");
      const forme = this.r.especes[a.family].forms.find(f => f.branch === voie && f.tier === palier);
      this.prendre(jeu, regle.items[palier - 1].replace("{element}", forme.element)); a.form = forme.id;
    },
    "animal.revert"(jeu, [id]) { const a = this.mien(id); exige(a.form, "Il a déjà sa forme de naissance"); this.prendre(jeu, this.r.m.evolution.revert_item); a.form = null; },
    "animal.equip"(jeu, [id, objet]) {
      const a = this.mien(id), h = this.r.harnais[objet];
      exige(h && this.r.especes[a.family].ride, "Cet objet ne lui va pas");
      exige(this.niveau(a) >= this.r.articles[objet].min_level, "Son niveau est insuffisant");
      this.prendre(jeu, objet); this.oter(jeu, a, h.slot); a.gear[h.slot] = objet;
    },
    "animal.unequip"(jeu, [id, place]) { this.oter(jeu, this.mien(id), place); },
    "animal.dress"(jeu, [id, tenue]) {
      const a = this.mien(id), r = this.r.apparences[tenue];
      exige(r && (r.families === "all" || r.families.includes(a.family)), "Cette apparence ne lui va pas");
      exige(this.adulte(a), "Il est encore trop jeune");
      exige(!a.guild, "Seul un animal à toi peut porter une apparence");
      this.prendre(jeu, tenue); this.devetir(jeu, a); a.skin = tenue;
    },
    "animal.undress"(jeu, [id]) { this.devetir(jeu, this.mien(id)); },
    "animal.stud"(jeu, [id, prix]) {
      const a = this.mien(id, true);
      exige(a.sex === "M", "Seul un mâle peut être proposé");
      exige(!a.bound, "Il t’a suivi dans l’histoire : ses saillies ne se vendent pas");
      exige(prix === null || prix >= 1, "Quantité invalide");
      a.stud = prix;
    },
    "animal.release"(jeu, [id]) {
      const a = this.mien(id, true, true);
      exige(!a.unique, "Il n’y en a qu’un sur ce serveur : il reste avec toi");
      exige(!Object.keys(a.gear).length && !a.skin && a.due === null, "Retire d’abord son équipement et attends les naissances");
      this.etat.betes.splice(this.etat.betes.indexOf(a), 1);
    },
    "pen.object"(jeu, [lieu, objet]) {
      const p = this.enclos(lieu), r = this.r.objets[objet];
      exige(r, "Cet objet ne sert pas dans un enclos");
      this.poserLieu(p);
      p.things = p.things.filter(t => t.life > 0);
      exige(p.things.length < p.objects, "Il n’y a plus de place pour un objet");
      this.prendre(jeu, objet); p.things.push({ id: `o${++this.srv.serie}`, item: objet, life: r.life_h });
    },
    "animal.breed"(jeu, [mere, pere, pollen = false, prix = null]) {
      const m = this.mien(mere), c = this.r.b.breed;
      let f;
      if (prix === null) f = this.mien(pere);
      else {
        f = [...this.etat.betes, ...this.etat.saillies].find(x => x.id === pere);
        exige(f && !f.listed && f.stud !== null, "Ce mâle n’est pas proposé");
        exige(f.stud === prix, "Le prix de la saillie a changé");
        this.poser(f);
      }
      exige(m.family === f.family, "Ils sont d’espèces différentes");
      exige(m.pen, "La femelle doit être dans un enclos");
      this.enclos(m.pen);
      exige(prix !== null || m.pen === f.pen, "Ils doivent partager un enclos");
      this.fertile(m, "F"); this.fertile(f, "M");
      const parente = this.parente(m.id, f.id);
      exige(parente <= c.kinship_max, "Ils sont trop proches parents");
      this.payer(jeu, c.fee_gold);
      if (prix !== null && f.master) this.payer(jeu, prix);
      if (pollen) this.prendre(jeu, this.r.m.strains.pollen_item);
      const petits = [];
      for (let n = this.tire() < c.twin_chance ? 2 : 1; n > 0; n--) petits.push(this.concevoir(m, f, parente, pollen));
      m.due = this.srv.maintenant + this.r.especes[m.family].gestation_h; this.srv.a_naitre[m.id] = petits;
      for (const a of [m, f]) { a.litters++; a.ready = this.srv.maintenant + c.cooldown_h; this.gagne(a, Object.fromEntries(Object.entries(c.cost).map(([k, v]) => [k, -v]))); }
    },
    "animal.birth"(jeu, [mere]) {
      const m = this.mien(mere), petits = this.srv.a_naitre[mere];
      exige(m.due !== null && this.srv.maintenant >= m.due, "Ce n’est pas encore l’heure");
      exige((m.pen ? this.reste(m.pen) : this.ecurie()) >= this.r.especes[m.family].places * petits.length, "Fais d’abord de la place");
      for (const y of petits) {
        const sex = this.tire() < .5 ? "F" : "M", id = `a${++this.srv.serie}`, maintenant = this.srv.maintenant;
        this.etat.betes.push({
          ...structuredClone(y), id, name: null, family: m.family, sex, master: null, guild: m.guild, locked: m.locked, gauges: Object.fromEntries(Object.entries(this.r.b.gauges).map(([k, g]) => [k, g.start])),
          at: maintenant, growth: 0, xp: 0, form: null, gear: {}, skin: null, pen: m.pen, away: false, litters: 0, ready: 0, due: null, cared: [0, 0], product: 0, listed: null, stud: null, unique: null,
        });
        this.etat.lignees[id] = { mother: y.parents[0], father: y.parents[1], order: this.srv.rang++ };
      }
      m.due = null; delete this.srv.a_naitre[mere];
    },
  },
  prendre(jeu, id) { const { sac } = jeu.monde; exige(sac[id] > 0, `Il manque : ${this.r.articles[id].name}`); if (--sac[id] < 1) delete sac[id]; },
  rendre(jeu, a, id, n = 1) { if (!a.guild) jeu.monde.sac[id] = (jeu.monde.sac[id] || 0) + n; },      // le bien d'une guilde va dans son coffre
  oter(jeu, a, place) { const vieux = a.gear[place]; if (vieux) { this.rendre(jeu, a, vieux); delete a.gear[place]; } },
  devetir(jeu, a) { if (a.skin) { this.rendre(jeu, a, a.skin); a.skin = null; } },
  payer(jeu, somme) { exige(jeu.monde.or >= somme, "Or insuffisant"); jeu.monde.or -= somme; },

  repondre(jeu, verbe, args) {
    const geste = this.gestes[verbe];
    if (!geste) return undefined;
    const lus = lire(jeu.monde.formes[verbe], args, jeu.monde.maximum);          // la forme est déjà vérifiée par « demander »
    this.temps(jeu);
    const avant = structuredClone({ etat: this.etat, srv: this.srv, or: jeu.monde.or, sac: jeu.monde.sac });
    try { geste.call(this, jeu, lus); } catch (e) {
      if (!(e instanceof Refus)) throw e;
      this.etat = avant.etat; this.srv = avant.srv; jeu.monde.or = avant.or; jeu.monde.sac = avant.sac;             // un refus ne laisse aucune trace
      this.etat.sac = avant.sac;
      return e.message;
    }
    this.revenir(jeu);
    return "";
  },
};
