// Essai de la carte : le monde et l'horaire des Titans viennent des données du jeu. Le repère personnel est une préférence
// d'affichage, comme la quête suivie : aucune règle de tools/estate n'en parle, le serveur n'a donc rien à répondre.
export default {
  ecran: "Carte", nom: "Carte", touche: "KeyN",
  pages: [["Lieux", 52], ["Carte", 520], ["Fiche", 1018]],
  suite: nom => /^Lieu_\d+$/.test(nom) ? 1 : -1,           // toucher un nom le montre sur la carte
  aide: "La carte ne déplace personne. Les Titans suivent leur véritable horaire ; les boutons ci-dessous font passer le temps.",

  demarrer(jeu, donnees) {
    this.d = donnees; this.etat = { moi: donnees.moi, groupe: donnees.groupe, quete: donnees.quete, repere: donnees.repere };
    jeu.feed("monde", donnees.monde); jeu.feed("domaines", donnees.domaines);
    globalThis.addEventListener?.("resize", () => { if (this.cadre(jeu)) jeu.montrer(); });
    this.dire(jeu); this.revenir(jeu);
  },
  dire(jeu) { for (const [quoi, etat] of Object.entries(this.etat)) jeu.feed(quoi, etat); },
  revenir(jeu) {
    const [zone = "", quete = ""] = jeu.vise || [];
    this.cadre(jeu); jeu.feed("ouvrir", { zone, quete });
  },
  // Téléphone tenu droit : seule une bande de la carte est visible, la vue se borne à elle.
  cadre(jeu) {
    const droit = globalThis.innerWidth < globalThis.innerHeight;
    if (droit === this.droit) return false;
    this.droit = droit;
    return jeu.feed("fenetre", droit ? { x: 84, w: 440 } : { x: 0, w: 608 });
  },
  releve() { return { repere: this.etat.repere }; },
  panneau(jeu, boite) {
    boite.innerHTML = `<div class="rang"><button data-t="600">Dix minutes plus tard</button><button data-t="3600">Une heure plus tard</button></div>
      <div class="rang"><button id="ailleurs">Changer de lieu</button><button id="quete">Suivre une quête ou non</button><button id="groupe">Avec ou sans groupe</button></div>`;
    for (const b of boite.querySelectorAll("[data-t]")) b.onclick = () => jeu.avancer(+b.dataset.t);
    const change = f => () => { f(); this.dire(jeu); jeu.montrer(); };
    boite.querySelector("#ailleurs").onclick = change(() => {
      const zones = new Set(this.d.monde.zones.map(z => z.id)), lieux = this.d.monde.lieux.filter(p => zones.has(p.feuille) && p.feuille !== this.etat.moi.zone && p.genre !== "titan"), p = lieux[Math.floor(Math.random() * lieux.length)];
      this.etat.moi = { zone: p.feuille, at: [p.x, p.y], yaw: 0 }; jeu.dire(`Tu es maintenant ici : ${jeu.catalogue.zones[p.feuille]}.`);
    });
    boite.querySelector("#quete").onclick = change(() => { this.etat.quete = this.etat.quete ? null : this.d.quete; });
    boite.querySelector("#groupe").onclick = change(() => { this.etat.groupe = this.etat.groupe.length ? [] : this.d.groupe; });
  },
  repondre(jeu, verbe, args) {
    if (verbe === "poser_repere") this.etat.repere = { feuille: args[0], nom: args[3], at: [+args[1], +args[2]] };
    else if (verbe === "retirer_repere") this.etat.repere = null;
    else return undefined;
    return null;
  },
};
