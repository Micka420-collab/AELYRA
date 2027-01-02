// Essai de l'Atelier : fabriquer, soigner un ouvrage, tremper, défaire et chercher les procédés perdus. Les règles sont dans ../etabli.js.
// tests/interface/test_atelier.py compare chaque réponse à celle du serveur de référence.
import { Atelier, Refused } from "../etabli.js";
import { lire, premiereRecette } from "../serveur.js";
const DEMANDES = ["craft.make", "work.start", "work.play", "work.finish", "forge.temper", "forge.undo", "lost.try", "lost.learn"];
const METIERS = ["alchemy", "cooking", "forge", "woodwork"];

export default {
  ecran: "Atelier", nom: "Atelier", touche: "KeyT",
  pages: [["Liste", 104], ["Page", 484], ["Suite", 940]],
  suite: nom => /^(Ligne|Onglet)_\d+$/.test(nom) ? 1 : /^(Etape|Matiere)_\d+$/.test(nom) ? 2 : -1,
  aide: "Les recettes, les trempes et les procédés suivent les règles du jeu. Change de ville pour voir ce que chaque maître accepte.",

  demarrer(jeu, d) {
    const { tables, gardees } = d.regles, par = lignes => Object.fromEntries(lignes.map(l => [l.id, l]));
    this.d = d; this.villes = tables.estate.cities; this.ami = d.serveur.ami; this.rencontres = []; this.rang = 0;
    const items = jeu.catalogue.items.map(i => [i.id, { name: i.name, category: i.category, rarity: i.rarity, min_level: i.min_level, stack_limit: i.stack, npc_reference_gold: i.price, tradable: i.tradable }]);
    const regles = { items: Object.fromEntries(items), recipes: par(tables.recipes.records), crafts: tables.crafts, equipment: tables.equipment, gear: par(tables.equipment.records), starters: gardees, cities: par(this.villes) };
    this.a = new Atelier(regles, { next: () => d.serveur.tirages[this.rang++] ?? Math.random(), answer: id => d.serveur.reponses[id] }, structuredClone(d.serveur.etat));
    jeu.feed("regles", d.regles); this.revenir(jeu);
  },
  revenir(jeu) {
    this.vu = this.moment(jeu); jeu.feed("etat", this.etat(jeu)); this.dire?.();
    const [genre, id] = jeu.vise || [];                       // un autre écran demande à voir une recette ou une pièce
    if (id) jeu.feed("montrer", { [genre]: id });
  },
  moment(jeu) { return `${Math.floor(jeu.heure() / 3600)} ${this.rencontres.filter(r => r[2] > jeu.heure()).length}`; },
  temps(jeu) { if (this.moment(jeu) !== this.vu) this.revenir(jeu); },   // un nouveau jour rend ses ouvrages et ses essais, un croisement finit
  releve(jeu) { return this.etat(jeu); },

  entrer(jeu) {                                             // ce que les écrans partagent entre à l'atelier, le temps d'une lecture ou d'une demande
    const { monde } = jeu, ici = monde.ville, proches = this.rencontres.filter(([a, b, fin]) => fin > jeu.heure() && (a === ici || b === ici)).map(([a, b]) => a === ici ? b : a);
    Object.assign(this.a.s, { now: jeu.heure() / 3600, city: ici, near: proches, level: monde.niveau, gold: monde.or, bag: { ...monde.sac }, bench: this.d.serveur.etablis.includes(ici), together: this.ami });
    return this.a;
  },
  etat(jeu) {
    const a = this.entrer(jeu), { crafts, recipes } = this.d.regles.tables, { s } = a, { ville, nom } = jeu.monde, dehors = ville ? "" : "Il faut être dans une ville", deux = crafts.temper.together;
    const loin = (c, texte) => ville && a.near(c) ? "" : `${texte} à ${this.villes.find(v => v.id === c).name}`, paliers = crafts.temper.tiers;
    const proceder = p => { const premier = s.firsts["lost:" + p.id]; return { refus: loin(paliers.find(t => t.tier === p.tier).city, "Ce procédé se cherche"), connu: p.id in s.known, lecon: !!premier && s.now >= premier[1] + crafts.lost.teach_after_days * 24, notes: s.notes[p.id] || [] }; };
    return {
      or: s.gold, niveau: s.level, sac: s.bag, metiers: Object.fromEntries(METIERS.map(t => [t, { faites: s.made[t] || 0, maitres: s.fame[t] || 0 }])), faites: [...jeu.monde.progression.recettes].sort(),
      gestes: ville ? Object.fromEntries(METIERS.map(t => [t, a.hold({ profession: t })])) : {}, ouvrages: a.left(), essais: a.triesLeft(), ouvrage: s.open,
      ici: Object.fromEntries(DEMANDES.map(v => [v, v === "craft.make" ? "" : dehors])), trempes: paliers.map(t => ({ bps: a.feePct(t.city) * (t.tier === deux.tier && s.together ? deux.fee_pct : 100), refus: loin(t.city, "Cette trempe se fait") })),
      procedes: Object.fromEntries(crafts.lost.records.map(p => [p.id, proceder(p)])), premieres: Object.fromEntries(Object.entries(s.firsts).map(([quoi, [qui, le]]) => [quoi, { nom: qui === "moi" ? nom : qui, moi: qui === "moi" || qui === nom, le: Math.round(le * 3600) }])),
    };
  },

  repondre(jeu, verbe, args) {
    if (!DEMANDES.includes(verbe)) return undefined;
    const a = this.entrer(jeu), { monde } = jeu, recette = verbe === "craft.make" ? args[0] : a.s.open?.recipe;
    let fait;
    try { fait = a.do(verbe, ...lire(monde.formes[verbe], args, monde.maximum)); } catch (e) { if (e instanceof Refused) return e.message; throw e; }
    monde.or = a.s.gold;
    for (const id of Object.keys(monde.sac)) if (!(id in a.s.bag)) delete monde.sac[id];
    Object.assign(monde.sac, a.s.bag);
    if (verbe === "craft.make" || fait?.done) premiereRecette(jeu, recette);
    this.revenir(jeu);
    return "";
  },

  // -- ce qui arrive sans demande du joueur : le serveur le constate
  faits: {
    voyage(jeu, zone) { jeu.monde.ville = this.villes.find(v => v.zone_ids.includes(zone))?.id ?? null; this.revenir(jeu); },
    croisement(jeu, autre, heures) {
      const ici = jeu.monde.ville;
      this.rencontres = [...this.rencontres.filter(([a, b]) => !(a === ici && b === autre) && !(a === autre && b === ici)), [ici, autre, jeu.heure() + heures * 3600]]; this.revenir(jeu);
    },
    ami(jeu, present) { this.ami = present; this.revenir(jeu); },
    caisse(jeu, nombre) {                                   // de quoi faire chaque recette, chaque trempe et chaque essai
      const { tables } = this.d.regles, { temper, lost } = tables.crafts, { sac } = jeu.monde;
      for (const id of new Set([...tables.recipes.records.flatMap(r => r.inputs.map(i => i.item_id)), ...temper.tiers.map(t => t.component), ...temper.beats.map(b => b.item), "loose_thread", ...lost.records.flatMap(p => p.among)])) sac[id] = (sac[id] || 0) + nombre;
      this.revenir(jeu);
    },
    metier(jeu, trade, n) { this.a.s.made[trade] = n; this.revenir(jeu); },
  },

  panneau(jeu, boite) {
    boite.innerHTML = `<label for="lieu">Où es-tu ?</label><select id="lieu" style="width:100%;min-height:40px;margin:4px 0 10px;font:inherit;background:#0b2f34;color:inherit;border:1px solid #67d8c480;border-radius:8px"></select>
      <div class="rang"><button id="caisse">Recevoir une caisse de matières</button><button id="maitre">Apprendre tous les métiers</button></div>
      <div class="rang"><button id="ami"></button><button id="passe">Un titan voisin passe, 3 h</button></div><div class="rang"><button id="jour">Un jour passe</button></div>`;
    const q = s => boite.querySelector(s), lieu = q("#lieu"), ami = q("#ami"), fait = (nom, texte, ...args) => { this.faits[nom].call(this, jeu, ...args); jeu.montrer(); jeu.dire(texte); };
    lieu.append(...this.villes.map(v => new Option(v.name, v.zone_ids[0])), new Option("Sur la route", "route"));
    this.dire = () => { lieu.value = this.villes.find(v => v.id === jeu.monde.ville)?.zone_ids[0] ?? "route"; ami.textContent = this.ami ? "Ton groupe quitte Aumelin" : "Un ami t’attend à Aumelin"; };      // gardés à part : `revenir` passe avant que ce panneau soit reposé dans la page
    lieu.onchange = () => fait("voyage", "Te voilà ailleurs.", lieu.value);
    q("#caisse").onclick = () => fait("caisse", "Quarante pièces de chaque matière rejoignent ton sac.", 40);
    q("#maitre").onclick = () => { for (const t of METIERS) this.a.s.made[t] = Math.max(this.a.s.made[t] || 0, 130); this.revenir(jeu); jeu.montrer(); jeu.dire("Tes quatre métiers sont au niveau 6."); };
    ami.onclick = () => fait("ami", this.ami ? "Tu es seul de ton groupe." : "À deux, la dernière trempe coûte moitié moins.", !this.ami);
    q("#passe").onclick = () => { const autre = this.villes.find(v => v.id !== jeu.monde.ville && !this.a.near(v.id)); if (jeu.monde.ville && autre) fait("croisement", `${autre.name} passe tout près : ses maîtres sont à portée.`, autre.id, 3); else jeu.dire("Personne ne passe par ici."); };
    q("#jour").onclick = () => { jeu.avancer(86400); jeu.dire("Un jour a passé."); };
    this.dire();
  },
};
