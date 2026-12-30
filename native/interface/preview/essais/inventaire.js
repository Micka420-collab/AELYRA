// Essai de l'inventaire : équiper, retirer, manger et réparer, avec les raisons de refus de tools/combat et tools/estate.
export default {
  ecran: "Inventaire", nom: "Inventaire", touche: "KeyI",
  pages: [["Tenue", 112], ["Sac", 424], ["Fiche", 1056]],
  suite: nom => /^(Case|Tenue)_\d+$/.test(nom) ? 2 : -1,
  aide: "Le sac vient d’une partie d’essai ; équiper, manger et réparer suivent les règles du jeu.",

  demarrer(jeu, donnees) {
    this.d = donnees; this.etat = structuredClone(donnees.etat);
    for (const id of Object.values(this.etat.tenue)) if (jeu.monde.sac[id] && !--jeu.monde.sac[id]) delete jeu.monde.sac[id];   // porté : plus dans le sac
    jeu.feed("heros", donnees.heros); this.revenir(jeu); jeu.feed("montrer", { objet: "tide_axe" });
  },
  revenir(jeu) {
    const u = this.etat.usure, r = this.d.reparation;
    u.part = u.heures / r.bloque; u.hors_usage = u.heures >= r.bloque;
    u.prix = u.heures > 0 ? Math.max(r.minimum, Math.ceil(u.heures * r.par_niveau_et_heure * this.d.heros.niveau - 1e-9)) : 0;
    this.etat.sac = jeu.monde.sac; this.etat.or = jeu.monde.or; jeu.feed("etat", this.etat);
  },
  releve(jeu) { return { or: jeu.monde.or, sac: jeu.monde.sac, prix: this.etat.usure.prix, repas: this.etat.repas }; },   // comparé au serveur de référence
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
    const { sac } = jeu.monde, { tenue, chiffres, apports, usure } = this.etat, objet = id => jeu.catalogue.items.find(i => i.id === id);
    const prendre = id => { if (--sac[id] < 1) delete sac[id]; };
    const mesure = (id, sens) => { const b = apports[id]; if (b) { chiffres.hp += sens * b.hp; chiffres.power += sens * b.power; } };
    if (verbe === "gear.equip") {
      const [place, id] = args, i = objet(id);
      if (!sac[id]) return `Il manque : ${i.name}`;
      if (i.slot !== place) return `Emplacement invalide : ${id}`;
      if (i.class && i.class !== this.d.heros.classe) return "Cette pièce appartient à une autre classe";
      if (i.min_level > this.d.heros.niveau) return `Niveau insuffisant pour ${i.name}`;
      const avant = tenue[place];
      if (avant) { mesure(avant, -1); sac[avant] = (sac[avant] || 0) + 1; }
      prendre(id); tenue[place] = id; mesure(id, 1);
    } else if (verbe === "gear.unequip") {
      const id = tenue[args[0]];
      if (args[0] === "weapon") return "Une arme de classe est nécessaire";
      mesure(id, -1); delete tenue[args[0]]; sac[id] = (sac[id] || 0) + 1;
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
