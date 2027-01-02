// Essai du marché : tools/estate/market.py, cities.py et workshop.py rejoués ici, mêmes calculs et mêmes raisons de refus.
// tests/interface/test_marche.py compare chaque réponse à celle du serveur de référence.
import { compterEnvoi, premiereRecette, resteAEnvoyer } from "../serveur.js";
const JOUR = 86400, SEMAINE = 7 * JOUR, MAX = 1e9;
const entier = (v, bas = 1, haut = MAX) => Number.isInteger(v) && v >= bas && v <= haut;

export default {
  ecran: "Marche", nom: "Marché", touche: "KeyM",
  pages: [["Choix", 112], ["Liste", 316], ["Suite", 596], ["Fiche", 1056]],
  suite: nom => nom === "Onglet_00" ? 1 : /^Onglet_\d+$/.test(nom) ? 0 : /^(Vente|Etal|Rachat|Mienne|Matiere)_\d+$/.test(nom) ? 3 : /^(Mien|Bete|Recette)_\d+$/.test(nom) ? 2 : /^Rayon_\d+$/.test(nom) ? 1 : -1,
  aide: "Les ventes viennent d’une partie d’essai jouée avec les règles du jeu. Les autres joueurs n’y réagissent pas.",

  demarrer(jeu, d) {
    this.d = d; this.r = d.regles; this.s = structuredClone(d.serveur);
    this.ventes = new Map(d.ventes.map(v => [v.id, structuredClone(v)]));
    this.animaux = structuredClone(d.etat.animaux); this.metiers = structuredClone(d.etat.metiers); this.croisements = { ...d.etat.croisements };
    this.places = d.etat.ecurie + this.animaux.reduce((n, a) => n + (a.enclos ? 0 : a.places), 0);
    this.valeur = new Map(jeu.catalogue.items.map(i => [i.id, i]));
    jeu.feed("regles", d.regles); jeu.feed("ventes", d.ventes); this.revenir(jeu);
  },
  revenir(jeu) {
    this.heure = Math.floor(jeu.heure() / 3600);
    for (const v of this.ventes.values()) { const retenu = this.retenu(jeu, v, v.a_moi ? null : jeu.monde.nom); if (retenu !== v.retenu) { v.retenu = retenu; jeu.feed("vente", v); } }
    jeu.feed("etat", this.etat(jeu)); this.dire?.();
  },
  temps(jeu) {
    const dues = jeu.monde.ventes.filter(v => v.arrivee <= jeu.heure()).sort((a, b) => a.arrivee - b.arrivee || (a.id < b.id ? -1 : 1));   // Bank.deliver : l'or d'une vente très chère
    for (const v of dues) { jeu.monde.compte += v.or; (jeu.monde.lignes ||= []).push({ heure: jeu.heure(), or: v.or, motif: "market_sale" }); }
    if (dues.length) jeu.monde.ventes = jeu.monde.ventes.filter(v => !dues.includes(v));
    if (dues.length || Math.floor(jeu.heure() / 3600) !== this.heure) this.revenir(jeu);          // la bourse du port change avec le jour
  },

  // -- ce qui se vend très au-dessus de sa valeur : usual, between, over et held de Market
  habituel(v) {
    const h = this.r.habituel, i = v.objet && this.valeur.get(v.objet);
    return i ? v.nombre * (i.price ? i.price * h.fois : h.rarete[i.rarity] + (i.tempered_gold || 0) * h.fois) : Math.min(h.animal_max, h.animal + h.generation * (v.animal.generation - 1));
  },
  echanges(jeu, paire) { return (this.s.echanges[paire] || []).filter(([a]) => a > jeu.heure() - this.r.habituel.jours * JOUR); },
  paire(v, acheteur) { return `c:${acheteur}|${this.s.personnes[v.id]}`; },
  surplus(v, avant) {
    const quoi = v.objet || v.animal.id, cote = v.objet && this.valeur.get(v.objet).price;
    return !cote && !avant.some(([, x]) => x === quoi) ? 0 : Math.max(0, v.prix - Math.floor(this.habituel(v) / this.r.habituel.fois));
  },
  retenu(jeu, v, acheteur) {
    const plus = Math.max(0, v.prix - this.habituel(v)); if (!acheteur) return plus;
    const avant = this.echanges(jeu, this.paire(v, acheteur)), ici = this.surplus(v, avant);
    return Math.max(plus, Math.min(ici, avant.reduce((n, [, , or]) => n + or, 0) + ici - this.r.habituel.libre));
  },
  conclure(jeu, v, acheteur) {                              // note la vente entre ces deux personnes, et rend ce qui suit les règles d'un envoi
    const retenu = this.retenu(jeu, v, acheteur), paire = this.paire(v, acheteur), avant = this.echanges(jeu, paire);
    this.s.echanges[paire] = [...avant, [jeu.heure(), v.objet || v.animal.id, this.surplus(v, avant)]];
    if (retenu) this.s.serie++;                             // l'envoi prend un numéro
    return retenu;
  },

  // -- ce que le serveur sait
  ici(jeu) { return this.r.villes.find(v => v.id === jeu.monde.ville); },
  libre() { return this.places - this.animaux.reduce((n, a) => n + (a.enclos ? 0 : a.places), 0); },
  conclues(jeu) { const [semaine, n] = this.s.conclues; return semaine === Math.floor(jeu.heure() / SEMAINE) ? n : 0; },
  part(jeu) { return this.conclues(jeu) < this.r.fatigue.ventes ? this.r.part_bps : this.r.fatigue.part_bps; },
  accueil(jeu) { const v = this.s.voisin; return jeu.monde.niveau < v.below_level || (this.s.service !== null && jeu.heure() - this.s.service <= v.days * JOUR) ? 1 : v.stranger_mult; },
  bourse(jeu) {
    const b = this.s.bourse, h = jeu.heure(), entiere = Math.trunc((b.npc_buyback_daily_base_gold + b.npc_buyback_daily_per_level_gold * jeu.monde.niveau) * this.accueil(jeu));
    const [jour, donne, semaine, total] = this.s.rachete, reste = entiere * b.npc_buyback_days_per_week - (semaine === Math.floor(h / SEMAINE) ? total : 0);
    return { reste: Math.max(0, Math.min(entiere - (jour === Math.floor(h / JOUR) ? donne : 0), reste)), jour: entiere, semaine: Math.max(0, reste), connu: this.accueil(jeu) === 1 };
  },
  etalage(jeu) {
    const ville = this.ici(jeu), b = this.s.boutique; if (!ville) return [];
    return jeu.catalogue.items.filter(i => this.vendu(i)).map(i => {
      const specialite = ville.specialites.includes(i.id);
      return { objet: i.id, prix: Math.max(1, Math.floor(i.price * (specialite ? b.specialty_mult : b.price_mult) + 0.5)), specialite };
    });
  },
  vendu(i) { const b = this.s.boutique; return !!i && !!i.price && b.rarities.includes(i.rarity) && b.categories.includes(i.category); },
  coursier(jeu, v) { return v.ville === jeu.monde.ville || this.croisements[v.ville] > jeu.heure() ? 0 : v.animal ? this.r.coursier.animal : this.r.coursier.objet; },
  etat(jeu) {
    return { or: jeu.monde.or, niveau: jeu.monde.niveau, sac: jeu.monde.sac, ville: jeu.monde.ville, croisements: this.croisements, conclues: this.conclues(jeu), bourse: this.bourse(jeu),
      ecurie: this.libre(), etal: this.etalage(jeu), metiers: this.metiers, animaux: this.animaux, envoi: resteAEnvoyer(jeu, this.r.envoi), relais: this.d.etat.relais };
  },
  releve(jeu) {
    return { or: jeu.monde.or, niveau: jeu.monde.niveau, sac: jeu.monde.sac, ville: jeu.monde.ville, conclues: this.conclues(jeu), bourse: this.bourse(jeu), ecurie: this.libre(), etal: this.etalage(jeu), metiers: this.metiers, animaux: this.animaux.map(a => a.id).sort(),
      envoi: resteAEnvoyer(jeu, this.r.envoi), attendues: jeu.monde.ventes,
      ventes: [...this.ventes.values()].map(v => [v.id, v.objet || v.animal.id, v.nombre || 1, v.prix, v.vendeur, v.ville, this.coursier_ou(jeu, v), v.retenu]) };
  },
  coursier_ou(jeu, v) { return jeu.monde.ville ? this.coursier(jeu, v) : null; },

  // -- ce qui arrive sans demande du joueur : le serveur le constate
  evenement(jeu, quoi, args) {
    if (quoi === "voyage") { jeu.monde.ville = this.r.villes.find(v => v.zones.includes(args[0]))?.id ?? null; this.croisements = {}; for (const [a, b, fin] of this.rencontres ||= []) if ([a, b].includes(jeu.monde.ville)) this.croisements[a === jeu.monde.ville ? b : a] = fin; }
    else if (quoi === "croisement") {
      const ici = jeu.monde.ville, [autre, heures] = args, fin = jeu.heure() + heures * 3600;
      this.rencontres = [...(this.rencontres || []).filter(([a, b]) => !(a === ici && b === autre) && !(a === autre && b === ici)), [ici, autre, fin]]; this.croisements[autre] = fin;
    } else if (quoi === "acheteur") {                       // quelqu'un achète une de mes ventes
      const v = this.ventes.get(args[0]), or = v.prix - Math.ceil(v.prix * this.part(jeu) / 10000), arrivee = this.conclure(jeu, v, "Vadim") ? jeu.heure() + this.r.habituel.delai : 0;
      if (arrivee) jeu.monde.ventes = [...jeu.monde.ventes, { id: `t${this.s.serie}`, de: "Vadim", or, arrivee }]; else jeu.monde.or += or;
      this.s.conclues = [Math.floor(jeu.heure() / SEMAINE), this.conclues(jeu) + 1]; this.ventes.delete(v.id); jeu.feed("finie", { id: v.id, or, arrivee });
    } else if (quoi === "service") this.s.service = jeu.heure();
    else return undefined;
    this.revenir(jeu);
    return null;
  },

  repondre(jeu, verbe, args) {
    if (["voyage", "croisement", "acheteur", "service"].includes(verbe)) return this.evenement(jeu, verbe, args);
    const { monde } = jeu, { sac } = monde, r = this.r, n = i => Number(args[i]), a_du = id => sac[id] || 0;
    const prendre = (id, q) => { if (!(sac[id] -= q)) delete sac[id]; }, donner = (id, q) => { sac[id] = a_du(id) + q; };
    if (verbe === "market.buy") {
      const v = this.ventes.get(args[0]);
      if (!v) return "Cette vente est terminée";
      if (v.a_moi) return "C’est ta propre vente";
      if (v.prix !== n(1)) return "Le prix a changé";
      if (v.animal && this.d.etat.relais) return "Un animal t’attend au relais : accueille-le d’abord";
      if (!monde.ville) return "Il faut être dans une ville";
      const trajet = this.coursier(jeu, v), retenu = this.retenu(jeu, v, monde.nom);
      if (trajet > (n(2) || 0)) return `Un coursier demande ${trajet} pièces d’or depuis cette ville`;
      if (monde.or < trajet) return "Or insuffisant";
      if (retenu && monde.niveau < r.envoi.niveau) return `Un prix aussi haut s’ouvre au niveau ${r.envoi.niveau}, comme les envois`;
      if (retenu > resteAEnvoyer(jeu, r.envoi)) return "Ce qui dépasse la valeur habituelle passe ta limite d’envoi";
      if (monde.or < trajet + v.prix) return "Or insuffisant";
      if (v.animal && this.libre() < v.animal.places) return "Ton écurie est pleine";
      monde.or -= trajet + v.prix; if (this.conclure(jeu, v, monde.nom)) compterEnvoi(jeu, retenu);
      if (v.animal) this.animaux.push({ ...v.animal, enclos: false, attend: false, porte: false, lie: false }); else donner(v.objet, v.nombre);
      this.fermer(jeu, v);
    } else if (verbe === "market.sell_item") {
      const i = this.valeur.get(args[0]);
      if (!i?.tradable) return "Cet objet ne se vend pas";
      if (!entier(n(1))) return "Quantité invalide";
      const refus = this.poser(jeu, { objet: i.id, nombre: n(1), prix: n(2) }); if (refus) return refus;
      if (a_du(i.id) < n(1)) return `Il manque : ${i.name}`;
      prendre(i.id, n(1)); this.ouvrir(jeu, { objet: i.id, nombre: n(1), prix: n(2) });
    } else if (verbe === "market.sell_animal") {
      const a = this.animaux.find(x => x.id === args[0]), vendu = [...this.ventes.values()].find(v => v.animal?.id === args[0]);
      if (!a) return !vendu && !this.s.ailleurs.includes(args[0]) ? "Animal inconnu" : vendu?.a_moi ? "Cet animal est en vente" : "Cet animal n’est pas à toi";
      if (a.relais) return "Il t’attend au relais : fais-lui d’abord une place à l’écurie ou dans un enclos";
      if (a.attend) return "Attends d’abord la naissance";
      if (a.porte) return "Retire d’abord son équipement et son apparence";
      if (a.lie) return "Il t’a suivi dans l’histoire : il ne se vend pas";
      const refus = this.poser(jeu, { animal: a, prix: n(1) }); if (refus) return refus;
      a.enclos = false; this.animaux = this.animaux.filter(x => x !== a); this.ouvrir(jeu, { animal: a, prix: n(1) });
    } else if (verbe === "market.cancel") {
      const v = this.ventes.get(args[0]);
      if (!v) return "Cette vente est terminée";
      if (!v.reprise) return "Cette vente n’est pas à toi";
      if (v.a_moi && v.animal && this.libre() < v.animal.places) return "Ton écurie est pleine";
      if (v.a_moi) { if (v.animal) this.animaux.push(v.animal); else donner(v.objet, v.nombre); }
      this.fermer(jeu, v);
    } else if (verbe === "market.shop") {
      if (!monde.ville) return "Il faut être dans une ville";
      const i = this.valeur.get(args[0]);
      if (!this.vendu(i)) return "Le marchand n’en a pas";
      if (!entier(n(1), 1, r.achat_max)) return "Quantité invalide";
      const total = this.etalage(jeu).find(e => e.objet === i.id).prix * n(1);
      if (monde.or < total) return "Or insuffisant";
      monde.or -= total; donner(i.id, n(1));
    } else if (verbe === "market.buyback") {
      if (!monde.ville) return "Il faut être dans une ville";
      const i = this.valeur.get(args[0]), h = jeu.heure();
      if (!i?.tradable || !i.price) return "Le marchand n’en veut pas";
      if (!entier(n(1))) return "Quantité invalide";
      const total = Math.trunc(i.price * n(1) * r.rachat_part);
      if (total < 1) return "Il en faut davantage pour une pièce d’or";
      if (total > this.bourse(jeu).reste) return "Le marchand n’a plus d’or pour toi aujourd’hui";
      if (a_du(i.id) < n(1)) return `Il manque : ${i.name}`;
      const [jour, donne, semaine, deja] = this.s.rachete, j = Math.floor(h / JOUR), s = Math.floor(h / SEMAINE);
      this.s.rachete = [j, (jour === j ? donne : 0) + total, s, (semaine === s ? deja : 0) + total]; prendre(i.id, n(1)); monde.or += total;
    } else if (verbe === "craft.make") {
      const k = r.recettes.find(x => x.id === args[0]);
      if (!k) return "Recette inconnue";
      if (!entier(n(1), 1, r.fabrique_max)) return "Quantité invalide";
      const metier = this.metiers[k.metier];
      if (metier.niveau < k.metier_min) return "Ton métier n’est pas assez avancé";
      if (monde.niveau < this.valeur.get(k.objet).min_level) return "Niveau insuffisant pour cette recette";
      for (const [id, q] of k.matieres) if (a_du(id) < q * n(1)) return `Il manque : ${this.valeur.get(id).name}`;
      if (monde.or < k.or * n(1)) return "Or insuffisant";
      for (const [id, q] of k.matieres) prendre(id, q * n(1));
      monde.or -= k.or * n(1); donner(k.objet, k.nombre * n(1));
      metier.faites += n(1); metier.niveau = 1 + Math.trunc(Math.sqrt(metier.faites / 5)); metier.palier = 5 * metier.niveau ** 2;
      premiereRecette(jeu, k.id);
    } else return undefined;
    this.revenir(jeu);
    return "";
  },
  plafond(v) { return this.habituel(v) + this.r.envoi.niveau_max * this.r.envoi.par_niveau; },     // Market.highest : au-dessus, même le plus haut niveau ne pourrait pas payer
  poser(jeu, v) {                                           // Market._list : ce que toute mise en vente demande, dans cet ordre
    if (!jeu.monde.ville) return "Il faut être dans une ville";
    if ([...this.ventes.values()].filter(v => v.a_moi).length >= this.r.ventes_max) return "Tu as trop de ventes en cours";
    if (!entier(v.prix)) return "Quantité invalide";
    if (v.prix > this.plafond(v)) return "Personne ne peut payer ce prix";
    return jeu.monde.or < this.r.depot ? "Or insuffisant" : "";
  },
  ouvrir(jeu, quoi) {
    jeu.monde.or -= this.r.depot;
    const v = { id: `s${++this.s.serie}`, ville: jeu.monde.ville, depuis: jeu.heure(), vendeur: jeu.monde.nom, a_moi: true, reprise: true, ...quoi };
    this.s.personnes[v.id] = `c:${jeu.monde.nom}`; v.retenu = this.retenu(jeu, v, null);
    this.ventes.set(v.id, v); jeu.feed("vente", v);
  },
  fermer(jeu, v) { this.ventes.delete(v.id); jeu.feed("finie", { id: v.id }); },

  panneau(jeu, boite) {
    boite.innerHTML = `<label for="lieu">Où es-tu ?</label><select id="lieu" style="width:100%;min-height:40px;margin:4px 0 10px;font:inherit;background:#0b2f34;color:inherit;border:1px solid #67d8c480;border-radius:8px"></select>
      <div class="rang"><button id="passe">Un titan voisin passe, 3 h</button><button id="acheteur">Quelqu’un t’achète une vente</button></div>
      <div class="rang"><button id="jour">Un jour passe</button><button id="quete">Finir une quête</button></div>`;
    const lieu = boite.querySelector("#lieu"), fait = (quoi, ...args) => { this.evenement(jeu, quoi, args); jeu.montrer(); };
    lieu.append(...this.r.villes.map(v => new Option(v.nom, v.zones[0])), new Option("Sur la route, hors des villes", "star_ridge"));
    this.dire = () => { lieu.value = this.ici(jeu)?.zones[0] ?? "star_ridge"; }; this.dire();
    lieu.onchange = () => fait("voyage", lieu.value);
    boite.querySelector("#passe").onclick = () => {
      const autre = this.r.villes.find(v => v.id !== jeu.monde.ville && !(this.croisements[v.id] > jeu.heure()));
      if (jeu.monde.ville && autre) { fait("croisement", autre.id, 3); jeu.dire(`${autre.nom} touche la ville : plus de coursier depuis là-bas.`); } else jeu.dire("Aucun titan ne passe par ici.");
    };
    boite.querySelector("#acheteur").onclick = () => {
      const miennes = [...this.ventes.values()].filter(x => x.a_moi), { par_niveau, niveau_max } = this.r.envoi;
      const v = miennes.filter(x => x.retenu <= par_niveau * niveau_max).at(-1);                  // la dernière posée, si quelqu'un peut la payer
      if (v) fait("acheteur", v.id); else jeu.dire(miennes.length ? "Personne ne peut payer ces prix." : "Tu n’as rien en vente.");
    };
    boite.querySelector("#jour").onclick = () => jeu.avancer(JOUR);
    boite.querySelector("#quete").onclick = () => { fait("service"); jeu.dire("Le port ouvre sa bourse en entier."); };
  },
};
