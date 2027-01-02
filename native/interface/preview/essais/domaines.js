// Essai des domaines : acheter, agrandir, bâtir, vendre et ouvrir sa porte, avec les règles et les raisons de tools/estate/housing.py.
import { depense, verrouille } from "../serveur.js";
export default {
  ecran: "Domaines", nom: "Domaines", touche: "KeyU",
  pages: [["Villes", 76], ["Terrains", 510], ["Fiche", 980]],
  suite: nom => /^Ville_\d+/.test(nom) ? 1 : /^Terrain_\d+/.test(nom) ? 2 : -1,
  aide: "Tes lieux viennent d’une partie d’essai ; prix, limites et refus suivent les règles du jeu.",

  demarrer(jeu, donnees) {
    this.d = donnees; this.r = donnees.registre; this.etat = structuredClone(donnees.etat); this.mobilier = structuredClone(donnees.mobilier); this.numero = donnees.numero;
    jeu.feed("registre", this.r); jeu.feed("connus", donnees.connus); this.revenir(jeu);
    const premier = this.etat.domaines.find(d => !d.guilde && d.paye)?.id || jeu.monde.ville;
    if (premier) jeu.feed("montrer", { lieu: premier });
  },
  revenir(jeu) { this.etat.or = jeu.monde.or; this.etat.ville = jeu.monde.ville || ""; jeu.feed("etat", this.etat); },
  releve(jeu) { const g = this.etat.guilde; return { or: jeu.monde.or, tresor: g && [g.or, g.depense], sac: jeu.monde.sac, ville: jeu.monde.ville, domaines: this.etat.domaines }; },   // comparé au serveur de référence

  // Faits constatés par le serveur, sans demande : un voyage, une récompense, un rang, des animaux déplacés depuis un autre écran.
  fait(jeu, quoi, valeur) {
    if (quoi === "aller") jeu.monde.ville = this.r.villes.find(v => !v.libre && v.zones.includes(valeur))?.id ?? null;
    else if (quoi === "or") jeu.monde.or += +valeur;
    else if (quoi === "tresor") this.etat.guilde.or += +valeur;
    else if (quoi === "rang") this.etat.guilde.rang = valeur;
    else if (quoi === "verrou") jeu.monde.verrou = { ferme: true, ouverture: 0 };
    else if (quoi === "animaux") for (const d of this.etat.domaines) if (!d.guilde) d.animaux = d.places = 0;
    this.revenir(jeu);
    return null;
  },
  panneau(jeu, boite) {
    const villes = this.r.villes.filter(v => !v.libre), rangs = this.r.regles.rangs, liste = "width:100%;min-height:40px;margin:4px 0 10px;background:#0b2f34;color:inherit;border:1px solid #67d8c480;border-radius:8px;font:inherit";
    boite.innerHTML = `<label for="aller">Voyager</label><select id="aller" style="${liste}"><option value="">Hors des villes</option>${villes.map(v => `<option value="${v.zones[0]}">${v.nom}</option>`).join("")}</select>
      <label for="rang">Ton rang dans la guilde</label><select id="rang" style="${liste}">${rangs.map(r => `<option value="${r.id}">${r.nom}</option>`).join("")}</select>
      <div class="rang"><button id="or">Recevoir 1 000 or</button><button id="animaux">Sortir les animaux de l’enclos</button></div>`;
    const aller = boite.querySelector("#aller"), rang = boite.querySelector("#rang"), agir = (quoi, valeur) => { this.fait(jeu, quoi, valeur); jeu.montrer(); };
    aller.value = villes.find(v => v.id === jeu.monde.ville)?.zones[0] || ""; rang.value = this.etat.guilde?.rang || ""; rang.disabled = !this.etat.guilde;
    aller.onchange = () => agir("aller", aller.value); rang.onchange = () => agir("rang", rang.value);
    boite.querySelector("#or").onclick = () => agir("or", 1000); boite.querySelector("#animaux").onclick = () => agir("animaux");
  },

  repondre(jeu, verbe, args) {
    if (verbe === "fait") return this.fait(jeu, ...args);
    if (!verbe.startsWith("estate.")) return undefined;
    const { villes, terrains, offres, regles } = this.r, { domaines, guilde } = this.etat;
    const offre = id => offres.find(o => o.id === id), rang = () => regles.rangs.find(r => r.id === guilde?.rang);
    const lieu = domaines.find(d => d.id === args[0]), droit = (d, vendre) => !d.guilde || !!rang()?.[vendre ? "vendre" : "batir"];
    const payer = (commun, prix) => {                          // Estates._pay : bâtir avec le trésor entame la même limite qu'un retrait
      const bourse = commun ? guilde : jeu.monde, r = rang(), compte = commun && r.retire && depense(r.par_jour, guilde.depense, Math.floor(jeu.heure() / 86400), prix);
      if (commun && !r.retire) return "Ton rang ne permet pas de dépenser le trésor";
      if (commun && verrouille(jeu)) return verrouille(jeu);
      if (commun && !compte) return "Limite de retrait du jour atteinte";
      if (bourse.or < prix) return "Or insuffisant";
      bourse.or -= prix; if (commun) guilde.depense = compte;
      return "";
    };
    const change = prix => args[1] !== undefined && args[1] !== "" && +args[1] !== prix;                 // le prix que l'écran montrait, s'il l'envoie
    let raison = "";
    if (verbe === "estate.buy") {
      const t = terrains.find(x => x.id === args[0]);
      if (!t) return "Terrain inconnu";
      const o = offre(t.offre), ville = villes.find(v => v.id === t.ville);
      if (!ville.libre && jeu.monde.ville !== ville.id) return "Rends-toi d’abord dans cette ville";
      if (o.guilde && !guilde) return "Tu n’as pas de guilde";
      if (o.guilde && !rang().batir) return "Ton rang ne le permet pas";
      let memes = domaines.filter(d => d.guilde === o.guilde && offre(d.offre).sorte === o.sorte), prix = o.prix, limite = regles.au_plus[o.sorte];
      if (o.sorte === "pen") limite = regles.au_plus[o.guilde ? "guild_pen" : "pen"];
      if (o.sorte === "house") {
        memes = memes.filter(d => (d.offre === "nook") === (o.id === "nook"));
        limite = regles.au_plus[o.id === "nook" ? "nook" : "house"];
        if (o.id !== "nook") {
          if (memes.some(d => terrains.find(x => x.id === d.terrain).ville === ville.id)) return "Tu as déjà une maison dans cette ville";
          prix = o.prix * regles.maisons[Math.min(memes.length, regles.maisons.length - 1)];
        }
      }
      if (memes.length >= limite) return "Tu possèdes déjà ce type de domaine";
      if (change(prix)) return "Le prix a changé";
      if ((raison = payer(o.guilde, prix))) return raison;
      domaines.push({ id: `e${++this.numero}`, terrain: t.id, offre: o.id, guilde: o.guilde, paye: prix, acces: "private", amis: [],
                      pieces: o.pieces.filter(p => !p.prix).map(p => p.id), meubles: 0, animaux: 0, places: 0, objets: 0, neufs: 0, finitions: 0 });
      this.revenir(jeu);
      return "";
    }
    if (verbe === "estate.access" && !regles.acces.includes(args[1])) return "Choix inconnu";
    if (!lieu) return "Domaine inconnu";
    if (!droit(lieu, verbe === "estate.sell")) return "Tu n’as pas ce droit ici";
    if (verbe === "estate.upgrade") {
      const suite = offres.find(o => o.suite_de === lieu.offre);
      if (!suite) return "Ce domaine a déjà sa plus grande taille";
      if (change(suite.prix)) return "Le prix a changé";
      if ((raison = payer(lieu.guilde, suite.prix))) return raison;
      lieu.offre = suite.id; lieu.paye += suite.prix;
    } else if (verbe === "estate.room") {
      const piece = offre(lieu.offre).pieces.find(p => p.id === args[1]);
      if (!piece) return "Pièce inconnue";
      if (lieu.pieces.includes(piece.id)) return "Cette pièce existe déjà";
      if (args[2] !== undefined && args[2] !== "" && +args[2] !== piece.prix) return "Le prix a changé";
      if ((raison = payer(lieu.guilde, piece.prix))) return raison;
      lieu.paye += piece.prix; lieu.pieces.push(piece.id);
    } else if (verbe === "estate.sell") {
      if (lieu.offre === "nook") return "L’alcôve est à toi pour toujours";
      if (lieu.animaux) return "Déplace d’abord les animaux";
      if (!lieu.guilde) for (const [objet, n] of Object.entries(this.mobilier[lieu.id] || {})) jeu.monde.sac[objet] = (jeu.monde.sac[objet] || 0) + n;
      (lieu.guilde ? guilde : jeu.monde).or += Math.trunc(lieu.paye * regles.remise);
      domaines.splice(domaines.indexOf(lieu), 1);
      if (lieu.guilde && offre(lieu.offre).sorte === "guild_hq") guilde.exposees = 0;
    } else if (verbe === "estate.access") lieu.acces = args[1];
    else if (verbe === "estate.friend") {
      const nom = args[1].slice(2), oui = args[2] === "true";
      if (!args[1].startsWith("c:")) return "Personnage inconnu";
      const amis = [...new Set(oui ? [...lieu.amis, nom] : lieu.amis.filter(a => a !== nom))];
      if (amis.length > regles.amis) return "Ta liste est pleine";
      lieu.amis = amis.sort((a, b) => a < b ? -1 : a > b ? 1 : 0);
    } else return undefined;
    this.revenir(jeu);
    return "";
  },
};
