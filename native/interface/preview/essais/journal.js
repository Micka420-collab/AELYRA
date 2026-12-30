// Essai du journal : l'histoire entière est calculée d'avance ; on s'y promène avec une réglette.
export default {
  ecran: "Journal", nom: "Journal", touche: "KeyJ",
  // Téléphone tenu droit : début de chaque page du livre, en points de maquette.
  pages: [["Sommaire", 196], ["Quête", 548], ["Carte", 984]],
  suite: nom => /^Ligne_\d+$/.test(nom) ? 1 : -1,          // toucher une quête mène à sa page
  aide: "Les quêtes sont les vraies ; l’avancée est calculée d’avance.",

  demarrer(jeu, partie) {
    this.partie = partie; this.moment = 0; this.buts = new Map(); this.suivie = partie.suivie;
    jeu.feed("heros", partie.heros);
    this.aller(jeu, partie.debut); jeu.feed("suivie", partie.suivie); jeu.feed("montrer", partie.suivie);
    jeu.widget("Repere").classList.add("bat");
  },
  panneau(jeu, boite) {
    boite.innerHTML = `<label for="temps">Avancée de l’histoire</label><input id="temps" type="range" min="0" max="${this.partie.moments.length}">
      <p id="fait" aria-live="polite"></p><div class="rang"><button id="recule">Reculer</button><button id="avance">Avancer</button></div>`;
    const temps = boite.querySelector("#temps"), bouge = vers => { this.aller(jeu, vers); jeu.montrer(); };
    temps.oninput = () => bouge(+temps.value);
    boite.querySelector("#avance").onclick = () => bouge(this.moment + 1);
    boite.querySelector("#recule").onclick = () => bouge(this.moment - 1);
    this.dire = () => { const m = this.partie.moments[this.moment - 1]; temps.value = this.moment; boite.querySelector("#fait").textContent = m ? `${this.moment} sur ${this.partie.moments.length} : ${m.fait}` : "Le voyage commence."; };
    this.dire();
  },
  aller(jeu, vers) {
    const { moments, depart } = this.partie, retour = vers < this.moment || !this.moment;
    vers = Math.max(0, Math.min(moments.length, vers));
    if (retour) { jeu.feed("quetes", depart); this.moment = 0; for (const q of depart) this.buts.set(q.id, q); }
    const lot = new Map();                                 // seul le dernier état de chaque quête compte
    while (this.moment < vers) for (const q of moments[this.moment++].quetes) lot.set(q.id, q);
    if (lot.size) jeu.feed("changement", [...lot.values()]);
    for (const [id, q] of lot) this.buts.set(id, q);
    this.chemin(jeu);
    if (vers) jeu.feed("montrer", moments[vers - 1].quetes[0].id);
    this.dire?.();
  },
  chemin(jeu) {                                            // dans le jeu, la navigation d'Unreal le donne
    const q = this.buts.get(this.suivie), { heros, chemins } = this.partie;
    jeu.feed("chemin", q?.at && q.zone === heros.zone && chemins[q.at.join()] || []);
  },
  repondre(jeu, verbe, args) {
    if (verbe !== "suivre_quete") return;
    this.suivie = args[0] || ""; this.chemin(jeu);         // préférence d'affichage : le serveur n'en sait rien
    return null;
  },
};
