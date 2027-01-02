// Essai de la banque : le comptoir de tools/estate/bank.py, avec les mêmes raisons de refus dans le même ordre.
import { compterEnvoi, depense, refusDeNom, resteAEnvoyer, verrouille } from "../serveur.js";
const JOUR = 86400, SEMAINE = 7 * JOUR, DROITS = ["look", "put", "take"], RANG = { moi: 0, guilde: 1, autre: 2 };

export default {
  ecran: "Banque", nom: "Banque", touche: "KeyB",
  pages: [["Agir", 112], ["Détail", 544], ["Suite", 988]],
  suite: nom => /^Coffre_\d+$|^Ouvrir_|^Motif_/.test(nom) ? 1 : /^Volet_|^Secours_/.test(nom) ? 2 : /^Onglet_|^Recu_\d+$/.test(nom) ? 0 : -1,
  aide: "Dépôts, envois, coffres et verrou suivent les règles du jeu. Rien n’est sauvegardé.",

  demarrer(jeu, donnees) {
    const d = structuredClone(donnees);
    this.regles = d.regles; this.villes = d.villes; this.serveur = d.serveur; this.etat = d.etat;
    this.maximum = d.regles.maximum;
    if (globalThis.document) for (let i = 0; i < 4; i++) { const o = jeu.widget(`Onglet_0${i}`); o.classList.add("suit"); o.style.setProperty("--n", i + .5); }
    jeu.feed("regles", d.regles); this.revenir(jeu);
  },
  revenir(jeu) {                                              // le marché, ouvert au moment d'une arrivée, a noté ici ce que le relevé doit dire
    this.etat.releve = [...(jeu.monde.lignes || []).reverse(), ...this.etat.releve].slice(0, 50); jeu.monde.lignes = [];
    jeu.feed("etat", this.releve(jeu));
  },

  // ------------------------------------------------ lectures du serveur
  objet: (jeu, id) => jeu.catalogue.items.find(i => i.id === id),
  piles(jeu, contenu) { return Object.entries(contenu).reduce((n, [id, q]) => n + Math.ceil(q / this.objet(jeu, id).stack), 0); },
  frais(or) { return Math.floor((or * this.regles.envoi.frais + 9999) / 10000); },
  garde(jeu) {
    const tresor = this.serveur.tresor ? this.etat.guilde.or + this.serveur.ventes_guilde.reduce((n, v) => n + v.or, 0) : 0;   // une guilde presque vide : son trésor compte avec l'or de qui la dirige
    const fortune = jeu.monde.or + jeu.monde.compte + tresor + this.etat.route.reduce((n, r) => n + r.or + r.frais, 0) + jeu.monde.ventes.reduce((n, v) => n + v.or, 0), paliers = this.regles.garde;
    const du = paliers.reduce((n, [seuil, taux], i) => n + Math.max(0, Math.min(fortune, paliers[i + 1]?.[0] ?? Infinity) - seuil) * taux, 0);
    return { fortune, du: Math.floor(du / 10000), tresor };
  },
  releve(jeu) {                                             // tout ce que l'écran montre ; comparé au serveur de référence
    const { monde } = jeu, ici = monde.ville ? this.villes[monde.ville] : null;
    return {
      ...this.etat, moi: monde.nom, or: monde.or, compte: monde.compte, niveau: monde.niveau, sac: monde.sac, ville: ici, garde: this.garde(jeu), envoye: monde.envoye, verrou: monde.verrou, ventes: monde.ventes,
      recus: this.etat.recus.filter(r => r.heure > jeu.heure() - this.regles.recus * JOUR),
      coffres: this.etat.coffres.map(c => ici ? c : { ...c, contenu: null, journal: [] }).sort((a, b) => RANG[a.qui] - RANG[b.qui]),
    };
  },

  // ------------------------------------------------ faits du serveur
  temps(jeu) {                                              // bank.deliver, à chaque battement
    const arrives = [...this.etat.route.map(r => ({ ...r, mien: true })), ...jeu.monde.ventes.map(v => ({ ...v, vente: true })), ...this.serveur.ventes_guilde.map(v => ({ ...v, guilde: true })), ...this.serveur.attendus].filter(r => r.arrivee <= jeu.heure());
    if (!arrives.length) return;
    for (const r of arrives.sort((a, b) => a.arrivee - b.arrivee || (a.id < b.id ? -1 : 1))) {
      if (r.mien) {
        this.etat.route = this.etat.route.filter(x => x.id !== r.id);
        if (!this.etat.connus.includes(r.a)) this.etat.connus = [...this.etat.connus, r.a].sort();
      } else if (r.vente) {
        jeu.monde.ventes = jeu.monde.ventes.filter(x => x.id !== r.id); this.compte(jeu, r.or, "market_sale");
      } else if (r.guilde) {
        this.serveur.ventes_guilde = this.serveur.ventes_guilde.filter(x => x.id !== r.id); this.etat.guilde.or += r.or;
      } else {
        this.serveur.attendus = this.serveur.attendus.filter(x => x.id !== r.id);
        this.compte(jeu, r.or, "transfer_in"); this.etat.recus.unshift({ heure: jeu.heure(), de: r.de, or: r.or });
      }
    }
    this.revenir(jeu);
  },
  garder(jeu) {                                             // bank.keep, à la première connexion de la semaine
    const semaine = Math.floor(jeu.heure() / SEMAINE); if (this.serveur.semaine >= semaine) return 0;
    this.serveur.semaine = semaine;
    const { du } = this.garde(jeu), compte = Math.min(du, jeu.monde.compte), bourse = Math.min(du - compte, jeu.monde.or), g = this.etat.guilde, commun = this.serveur.tresor ? Math.min(du - compte - bourse, g.or) : 0;
    if (compte) this.compte(jeu, -compte, "custody");
    jeu.monde.or -= bourse; if (commun) g.or -= commun;
    return compte + bourse + commun;
  },
  compte(jeu, or, motif) { jeu.monde.compte += or; this.etat.releve = [{ heure: jeu.heure(), or, motif }, ...this.etat.releve].slice(0, 50); },
  ecrire(jeu, coffre, objet, nombre) { coffre.journal = [{ heure: jeu.heure(), qui: jeu.monde.nom, objet, nombre }, ...coffre.journal].slice(0, 50); },
  faits: { garder(jeu) { this.garder(jeu); }, ville(jeu, id) { jeu.monde.ville = id; } },          // rejoués par les essais de parité
  serie(lettre) { return lettre + ++this.serveur.serie; },

  panneau(jeu, boite) {
    boite.innerHTML = `<div class="rang"><button id="heure">Une heure plus tard</button><button id="jour">Un jour plus tard</button></div>
      <div class="rang"><button id="semaine">Semaine suivante</button><button id="ville">Quitter la ville</button></div>`;
    const quoi = id => boite.querySelector(id), ville = jeu.monde.ville || Object.keys(this.villes)[0];
    const nommer = () => { quoi("#ville").textContent = jeu.monde.ville ? "Quitter la ville" : "Rentrer en ville"; };
    quoi("#heure").onclick = () => jeu.avancer(3600);
    quoi("#jour").onclick = () => jeu.avancer(JOUR);
    quoi("#semaine").onclick = () => {
      jeu.avancer(SEMAINE - jeu.heure() % SEMAINE + 8 * 3600); const pris = this.garder(jeu);
      jeu.dire(pris ? `Nouvelle semaine : ${pris} or de frais de garde.` : "Nouvelle semaine, sans frais de garde."); this.revenir(jeu); jeu.montrer();
    };
    quoi("#ville").onclick = () => { jeu.monde.ville = jeu.monde.ville ? null : ville; nommer(); this.revenir(jeu); jeu.montrer(); };
    nommer();
  },

  repondre(jeu, verbe, args) {
    const raison = this.juger(jeu, verbe, args);
    if (raison === "" || raison === "Le prix a changé") this.revenir(jeu);       // l'écran montrait un ancien prix : il reçoit le nouveau avec le refus
    return raison;
  },
  juger(jeu, verbe, args) {
    const { monde, catalogue } = jeu, { sac } = monde, { etat, regles, serveur } = this, heure = jeu.heure(), jour = Math.floor(heure / JOUR);
    const entier = v => +v >= 1, vu = v => v === undefined || v === "" ? null : +v;                 // la forme est déjà lue ; `vu` : le prix que l'écran montrait, s'il l'envoie
    const ferme = () => verrouille(jeu), libre = () => !monde.ville ? "Il faut être dans une ville" : ferme();
    const coffre = droit => { const c = etat.coffres.find(x => x.id === args[0]); return c && (c.droit === "own" || (droit !== "own" && DROITS.indexOf(c.droit) >= DROITS.indexOf(droit))) ? c : null; };
    const payer = (qui, prix) => {                             // Guilds.spend, puis World.pay : l'or de la guilde suit la limite du jour de ce rang
      const g = qui === "guilde" ? etat.guilde : null, bourse = g || monde, compte = g?.retire && depense(regles.rangs.find(r => r.id === g.rang).par_jour, g.depense, jour, prix);
      if (g && !g.retire) return "Ton rang ne permet pas de dépenser le trésor";
      if (g && !compte) return "Limite de retrait du jour atteinte";
      if (bourse.or < prix) return "Or insuffisant";
      bourse.or -= prix; if (g) g.depense = compte;
      return "";
    };

    if (verbe === "bank.deposit" || verbe === "bank.withdraw") {
      const sort = verbe === "bank.withdraw", or = +args[0];
      if (sort) { const non = libre(); if (non) return non; } else if (!monde.ville) return "Il faut être dans une ville";
      if (!entier(args[0])) return "Quantité invalide";
      if ((sort ? monde.compte : monde.or) < or) return "Or insuffisant";
      monde.or += sort ? or : -or; this.compte(jeu, sort ? -or : or, sort ? "bank_withdraw" : "bank_deposit");
    } else if (verbe === "bank.guard") {
      const pose = args[0] === "true"; if (pose === monde.verrou.ferme) return "C’est déjà fait";
      monde.verrou = { ferme: pose, ouverture: pose ? 0 : heure + regles.ouverture };
    } else if (verbe === "bank.send") {
      const [a, somme, frais, motif] = args, t = regles.envoi, or = +somme, nom = a.slice(2), non = libre();
      if (non) return non;
      if (monde.niveau < t.niveau) return `Les envois s’ouvrent au niveau ${t.niveau}`;
      if (!a.startsWith("c:") || !serveur.personnes.includes(nom) || nom === monde.nom) return "Destinataire introuvable";
      if (serveur.bloques.includes(nom)) return "Destinataire introuvable";
      if (!t.motifs.includes(motif)) return "Motif inconnu";
      if (!entier(somme)) return "Quantité invalide";
      if (this.frais(or) !== +frais) return "Les frais ont changé";
      if (or > resteAEnvoyer(jeu, t)) return "Limite d’envoi atteinte";
      if (etat.route.length >= t.en_route) return "Trop d’envois en route";
      if (monde.compte < or + +frais) return "Or insuffisant";
      const long = or > t.gros || !etat.connus.includes(nom);
      this.compte(jeu, -(or + +frais), "transfer_out");
      compterEnvoi(jeu, or);
      etat.route = [...etat.route, { id: this.serie("t"), a: nom, or, frais: +frais, motif, depart: heure, arrivee: heure + (long ? t.long : t.delai) }];
    } else if (verbe === "bank.cancel") {
      const r = etat.route.find(x => x.id === args[0]), achat = serveur.achats.find(x => x.id === args[0]);
      if (achat && heure < achat.arrivee) return "Cet achat est conclu";
      if (!r || heure >= r.arrivee) return "Cet envoi est déjà arrivé";
      this.compte(jeu, r.or + r.frais, "transfer_back"); etat.route = etat.route.filter(x => x !== r);
    } else if (verbe === "coffer.open") {
      const [qui, nom, prevu] = args, guilde = qui === "guild", prix = regles.coffres[guilde ? "guilde" : "moi"], n = guilde ? etat.guilde?.coffres : etat.coffres.filter(c => c.qui === "moi").length;
      if (!monde.ville) return "Il faut être dans une ville";
      if (qui !== "me" && !guilde) return "Propriétaire inconnu";
      if (ferme()) return ferme();
      if (guilde && !etat.guilde) return "Tu n’as pas de guilde";
      if (guilde && !etat.guilde.batit) return "Ton rang ne le permet pas";
      if (n >= prix.length) return "Tu as déjà tous tes coffres";
      if (![null, prix[n]].includes(vu(prevu))) return "Le prix a changé";
      const propre = nom.normalize("NFC"), refus = refusDeNom(propre, ...regles.coffres.nom) || payer(guilde ? "guilde" : "moi", prix[n]);
      if (refus) return refus;
      const rang = regles.rangs.find(r => r.id === etat.guilde?.rang);
      if (guilde) ++etat.guilde.coffres;
      etat.coffres.push({ id: this.serie("v"), nom: propre, qui: guilde ? "guilde" : "moi", de: "", places: regles.coffres.places, droit: guilde && !rang.regle ? "take" : "own", verrou: null, partage: {}, pris: [0, 0], contenu: {}, journal: [] });
    } else if (verbe === "coffer.put" || verbe === "coffer.take") {
      const [, id, combien] = args, prend = verbe === "coffer.take", n = +combien;
      if (prend) { const non = libre(); if (non) return non; } else if (!monde.ville) return "Il faut être dans une ville";
      const c = coffre(prend ? "take" : "put"), o = this.objet(jeu, id);
      if (!c) return "Tu n’as pas accès à ce coffre";
      if (prend && heure < (serveur.verrous[c.de] || 0)) return "Le compte de son propriétaire est verrouillé";
      if (!o || !(o.tradable || c.qui === "moi")) return prend ? "Cet objet est lié à son propriétaire" : "Cet objet est lié à toi";
      if (!entier(combien)) return "Quantité invalide";
      const [de, vers] = prend ? [c.contenu, sac] : [sac, c.contenu], sortis = (c.pris[0] === jour ? c.pris[1] : 0) + Math.ceil(n / o.stack);
      if (prend && c.droit !== "own" && sortis > regles.coffres.sorties) return "Tu as assez pris dans ce coffre aujourd’hui";
      if ((de[id] || 0) < n) return `Il manque : ${o.name}`;
      if (!prend && this.piles(jeu, { ...vers, [id]: (vers[id] || 0) + n }) > c.places) return "Ce coffre est plein";
      if (prend && c.droit !== "own") c.pris = [jour, sortis];
      if (!(de[id] -= n)) delete de[id];
      vers[id] = (vers[id] || 0) + n; this.ecrire(jeu, c, id, prend ? -n : n);
    } else if (verbe === "coffer.share") {
      const [, qui, droit] = args;
      if (!monde.ville) return "Il faut être dans une ville";
      const c = coffre("own"); if (!c) return "Tu n’as pas accès à ce coffre";
      if (droit && !DROITS.includes(droit)) return "Droit inconnu";
      if (droit && ferme()) return ferme();                 // retirer un droit reste permis : cela protège
      if (c.qui === "guilde") { if (!regles.rangs.some(r => r.id === qui)) return "Rang inconnu"; }
      else if (!qui.startsWith("c:") || !serveur.personnes.includes(qui.slice(2)) || qui.slice(2) === monde.nom) return "Personnage introuvable";
      const apres = { ...c.partage }; if (droit) apres[qui] = droit; else delete apres[qui];
      if (Object.keys(apres).length > Math.max(regles.coffres.personnes, regles.rangs.length)) return "Trop de personnes ont accès à ce coffre";
      c.partage = apres;
    } else if (verbe === "coffer.grow" || verbe === "coffer.close") {
      if (!monde.ville) return "Il faut être dans une ville";
      const c = coffre("own"); if (!c) return "Tu n’as pas accès à ce coffre";
      if (ferme()) return ferme();
      if (verbe === "coffer.close") {
        if (Object.keys(c.contenu).length) return "Vide d’abord ce coffre";
        etat.coffres = etat.coffres.filter(x => x !== c);
        if (c.qui === "guilde") --etat.guilde.coffres;
      } else {
        const suite = regles.coffres.tailles.find(([places]) => places > c.places);
        if (!suite) return "Ce coffre a déjà sa plus grande taille";
        if (![null, suite[1]].includes(vu(args[1]))) return "Le prix a changé";
        const refus = payer(c.qui, suite[1]); if (refus) return refus;
        c.places = suite[0];
      }
    } else return undefined;
    return "";
  },
};
