// Essai de l'inventaire : équiper, retirer, manger et réparer, avec les raisons de refus de tools/combat et tools/estate.
export default {
  ecran: "Inventaire", nom: "Inventaire", touche: "KeyI",
  pages: [["Tenue", 112], ["Sac", 432], ["Sac 2", 616], ["Fiche", 1040]],
  suite: nom => /^(Case|Tenue)_\d+$/.test(nom) ? 3 : -1,
  aide: "Le sac vient d’une partie d’essai ; équiper, manger et réparer suivent les règles du jeu.",

  demarrer(jeu, donnees) {
    this.d = donnees; this.etat = structuredClone(donnees.etat);
    for (const id of Object.values(this.etat.tenue)) if (jeu.monde.sac[id] && !--jeu.monde.sac[id]) delete jeu.monde.sac[id];   // porté : plus dans le sac
    jeu.feed("heros", donnees.heros); this.revenir(jeu); jeu.feed("montrer", { objet: "tide_axe" });
  },
  mesurer() {
    const { nu, apports } = this.d.corps[this.d.heros.classe], c = this.etat.chiffres = { ...nu };
    for (const id of Object.values(this.etat.tenue)) { c.hp += apports[id].hp; c.power += apports[id].power; }
    this.etat.apports = apports;
  },
  revenir(jeu) {
    const u = this.etat.usure, r = this.d.reparation;
    u.part = u.heures / r.bloque; u.hors_usage = u.heures >= r.bloque;
    u.prix = u.heures > 0 ? Math.max(r.minimum, Math.ceil(u.heures * r.par_niveau_et_heure * this.d.heros.niveau - 1e-9)) : 0;
    this.etat.sac = jeu.monde.sac; this.etat.or = jeu.monde.or; jeu.feed("etat", this.etat);
  },
  releve(jeu) {                                            // comparé au serveur de référence
    return { or: jeu.monde.or, sac: jeu.monde.sac, prix: this.etat.usure.prix, repas: this.etat.repas, tenue: this.etat.tenue, chiffres: this.etat.chiffres };
  },
  panneau(jeu, boite) {
    boite.innerHTML = `<div class="rang"><button id="butin">Ramasser un butin</button><button id="user">Combattre une heure</button><button id="temps">Une demi-heure plus tard</button></div>`;
    const dit = () => { this.revenir(jeu); jeu.montrer(); };
    boite.querySelector("#butin").onclick = () => {
      const absents = jeu.catalogue.items.filter(i => !jeu.monde.sac[i.id] && (i.slot || i.category === "resource")), tire = absents[Math.floor(Math.random() * absents.length)];
      if (tire) { jeu.monde.sac[tire.id] = 1; jeu.dire(`${tire.name} rejoint le sac.`); } dit();
    };
    boite.querySelector("#user").onclick = () => { this.etat.usure.heures = Math.min(this.d.reparation.maximum, this.etat.usure.heures + 1); dit(); };
    boite.querySelector("#temps").onclick = () => jeu.avancer(1800);
  },
  repondre(jeu, verbe, args) {
    const { sac } = jeu.monde, { tenue, usure } = this.etat, objet = id => jeu.catalogue.items.find(i => i.id === id);
    const prendre = id => { if (--sac[id] < 1) delete sac[id]; };
    const rendre = place => { sac[tenue[place]] = (sac[tenue[place]] || 0) + 1; delete tenue[place]; };
    if (verbe === "equip") {                               // l'emplacement se déduit de l'objet, et l'arme fait la classe
      const [id] = args, i = objet(id), change = i.slot === "weapon" && i.class !== this.d.heros.classe;
      if (!sac[id]) return `Il manque : ${i.name}`;
      if (!i.slot) return `Emplacement invalide : ${id}`;
      if (tenue[i.slot] === id) return "Cette pièce est déjà portée";
      if (i.class && i.class !== this.d.heros.classe && !change) return "Cette pièce appartient à une autre classe";
      if (i.min_level > this.d.heros.niveau) return `Niveau insuffisant pour ${i.name}`;
      if (tenue[i.slot]) rendre(i.slot);
      prendre(id); tenue[i.slot] = id;
      if (change) {
        this.d.heros.classe = i.class;
        for (const [place, porte] of Object.entries(tenue)) if (objet(porte).class && objet(porte).class !== i.class) rendre(place);
        jeu.feed("heros", this.d.heros);
      }
      this.mesurer();
    } else if (verbe === "unequip") {
      if (args[0] === "weapon") return "Une arme de classe est nécessaire";
      rendre(args[0]); this.mesurer();
    } else if (verbe === "meal.eat") {
      if (!this.d.repas[args[0]]) return "Cela ne se mange pas";
      if (!sac[args[0]]) return `Il manque : ${objet(args[0]).name}`;
      prendre(args[0]); this.etat.repas = { objet: args[0], fin: jeu.heure() + this.d.repas[args[0]] };
    } else if (verbe === "gear.repair") {
      if (usure.prix <= 0) return "Rien à réparer";
      const paye = Math.min(usure.prix, jeu.monde.or);
      if (paye <= 0) return "Il te faut au moins une pièce d’or";
      jeu.monde.or -= paye; usure.heures = paye < usure.prix ? usure.heures * (1 - paye / usure.prix) : 0;
    } else return undefined;
    this.revenir(jeu);
    return "";
  },
};
