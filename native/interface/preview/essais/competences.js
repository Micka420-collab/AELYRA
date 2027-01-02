// Essai des compétences : la page rejoue Realm::weave (native/zone) avec les règles de tools/combat/talents.py, les mêmes raisons de refus
// et le même ordre ; tests/interface/test_competences.py le vérifie.
const octets = texte => new TextEncoder().encode(texte).length;

export default {
  ecran: "Competences", nom: "Compétences", touche: "KeyC",
  pages: [["Branche 1", 100], ["Branche 2", 366], ["Branche 3", 568], ["Fiche", 996]],
  suite: nom => /^Point_\d+$/.test(nom) ? 3 : -1,                                                 // sur un téléphone, un point mène à sa fiche
  aide: "Un point par niveau, cousu dans l’arbre de l’école en main. Compose librement, puis valide : le serveur d’essai relit tout l’arbre, avec les règles du jeu.",

  demarrer(jeu, donnees) { this.d = donnees; this.t = structuredClone(donnees.trame); this.terre = this.combat = this.scelle = false; this.revenir(jeu); },
  revenir(jeu) { jeu.feed("trame", this.t); },
  releve() { return this.t; },                                                                    // comparé aux règles de référence
  faits: {                                                                                        // ce que le serveur constate sans qu'on le demande
    niveau(jeu, n) { this.t.niveau = Number(n); this.revenir(jeu); },
    ecole(jeu, classe) { this.t.classe = classe; this.revenir(jeu); },
    terre(jeu, oui) { this.terre = oui; },
    combat(jeu, oui) { this.combat = oui; },
    sceller(jeu, oui) { this.scelle = oui; },
  },

  // ---------------------------------------------------------------- Le serveur
  repondre(jeu, verbe, args) {
    if (verbe !== "weave") return undefined;
    if (args.length !== 2 || args.some(a => typeof a !== "string" || octets(a) > this.d.regles.long)) return "Demande mal formée";
    const [classe, code] = args, { t } = this, net = code.replace(/0+$/, "");
    if (classe !== t.classe) return "Cet arbre est celui d’une autre école";
    if (this.scelle) return "La Trame ne se recoud pas ici";
    if (net === (t.arbres[classe] || "")) return "Ton arbre est déjà ainsi";
    if (this.terre) return "Tu es à terre";
    if (this.combat) return "Impossible en combat";
    const refus = this.relire(classe, t.niveau, code);
    if (refus) return refus;
    if (net) t.arbres[classe] = net; else delete t.arbres[classe];
    this.revenir(jeu);
    return "";
  },
  relire(classe, niveau, code) {                                                                  // Trame.decode puis Trame.check
    const r = this.d.regles, points = this.d.arbres[classe];
    if (!/^[0-9]*$/.test(code) || code.length > points.length) return "Patron illisible";
    const rangs = points.map((_, i) => Number(code[i] || 0)), somme = garde => points.reduce((s, p, i) => s + (garde(p) ? rangs[i] : 0), 0);
    if (points.some(([sorte], i) => rangs[i] > r.rangs[sorte])) return "Rang trop haut";
    if (somme(() => true) > r.points * (niveau - 1)) return "Points insuffisants";
    if (somme(([sorte]) => sorte === "master") > r.maitres) return "Un seul maître-point à la fois";
    for (const [i, [sorte, a, b]] of points.entries()) {
      if (!rangs[i]) continue;
      const couture = sorte === "seam", porte = couture ? r.couture : r.etages[b - 1];
      if (niveau < porte.level) return `Ce point s’ouvre au niveau ${porte.level}`;
      const dans = (branche, avant = 99) => somme(p => p[0] !== "seam" && p[1] === branche && p[2] < avant);
      if ((couture ? Math.min(dans(a), dans(b)) : dans(a, b)) < porte.spent) return `Il faut d’abord ${porte.spent} points dans ${couture ? "chacune des deux branches" : "cette branche"}`;
    }
    return "";
  },

  // ---------------------------------------------------------------- Panneau d'essai
  panneau(jeu, boite) {
    boite.innerHTML = `<label>Un moment de sa vie</label>
      <div class="rang"><button data-partie="premier">Niveau 1</button><button data-partie="deux">Le premier point</button><button data-partie="plein">Tout est cousu</button><button data-partie="maitre">Un maître-point, cinq écoles</button></div>
      <div class="rang"><button id="niveau">Gagner un niveau</button><button id="arme">Changer d’école d’arme</button><button id="chute">Tomber au combat</button></div>
      <div class="rang"><button id="combat">En combat</button><button id="sceller">Donjon commencé</button></div>`;
    const clic = (id, f) => { boite.querySelector(id).onclick = () => { f(); this.revenir(jeu); jeu.montrer(); }; }, ecoles = Object.keys(this.d.arbres);
    const allume = () => { for (const [id, oui] of [["#chute", this.terre], ["#combat", this.combat], ["#sceller", this.scelle]]) boite.querySelector(id).setAttribute("aria-pressed", oui); };
    for (const b of boite.querySelectorAll("[data-partie]")) b.onclick = () => { this.t = structuredClone(this.d.parties[b.dataset.partie]); this.revenir(jeu); jeu.montrer(); };
    clic("#niveau", () => { if (this.t.niveau < 60) this.t.niveau++; jeu.dire(`Niveau ${this.t.niveau} : un point de plus.`); });
    clic("#arme", () => { this.t.classe = ecoles[(ecoles.indexOf(this.t.classe) + 1) % ecoles.length]; jeu.dire("Une autre arme en main : l’arbre de l’ancienne l’attend."); });
    clic("#chute", () => { this.terre = !this.terre; allume(); jeu.dire(this.terre ? "Ton équipement reste par terre. Ton niveau et ton arbre, non : rien n’a bougé." : "Te revoilà debout, avec le même arbre."); });
    clic("#combat", () => { this.combat = !this.combat; allume(); jeu.dire(this.combat ? "Le serveur refusera : on ne recoud pas son arbre en plein combat." : "Le calme est revenu."); });
    clic("#sceller", () => { this.scelle = !this.scelle; allume(); jeu.dire(this.scelle ? "Le donjon est commencé : l’arbre attendra la sortie." : "Hors du donjon."); });
    allume();
  },
};
