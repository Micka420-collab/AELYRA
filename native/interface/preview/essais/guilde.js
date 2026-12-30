// Essai de la guilde : la page rejoue tools/estate/guild.py, truce.py et voice.py, avec les mêmes raisons de refus.
// `faire` accepte n'importe quel personnage : le panneau d'essai fait agir les autres par les mêmes règles.
import { lire } from "../formes.js";
class Refus extends Error {}
const faut = (ok, texte) => { if (!ok) throw new Refus(texte); };
// Un nom de guilde : un seul alphabet, et sans lettres jumelles pour la comparaison (clean_name et folded de tools/estate/guild.py).
const JUMELLES = Object.fromEntries([..."авекмнорстухіїѕјһԁԛԝѵьгαβεζηικμνορτυχγωl1ı0"].map((c, i) => [c, [..."abekmhopctyxiisjhdqwvbrabezhikmnoptyxywiiio"][i]]));
const plie = nom => nom.normalize("NFKD").toLowerCase().replaceAll("ß", "ss").replaceAll("ς", "σ").replace(/[^\p{L}\p{N}]/gu, "").replace(/./gu, c => JUMELLES[c] ?? c);
const ECRITURES = Object.entries({ LATIN: "Latin", EST: "Han Hiragana Katakana Hangul Bopomofo", ...Object.fromEntries("Cyrillic Greek Arabic Hebrew Armenian Georgian Thai Devanagari Bengali Tamil Telugu Ethiopic Khmer Lao Myanmar Sinhala Tibetan Mongolian Cherokee".split(" ").map(x => [x, x])) })
  .map(([nom, liste]) => [nom, new RegExp(`[${liste.split(" ").map(x => `\\p{Script=${x}}`).join("")}]`, "u")]);
const ecriture = c => { const nom = ECRITURES.find(([, forme]) => forme.test(c))?.[0]; return nom === "LATIN" && !/[\0-\u017f\u1e00-\u1effƠơƯưȘșȚț]/u.test(c) ? undefined : nom; };
const tri = liste => [...liste].sort((a, b) => { const x = [...a], y = [...b]; for (let i = 0; i < Math.min(x.length, y.length); i++) if (x[i] !== y[i]) return x[i].codePointAt(0) - y[i].codePointAt(0); return x.length - y.length; });

export default {
  ecran: "Guilde", nom: "Guilde", touche: "KeyG",
  pages: [["Liste", 112], ["Suite", 544], ["Fiche", 976]],
  suite(nom) { return /^(Proche|Ligne)_\d/.test(nom) && !this.jeu.widget("VueFiche").classList.contains("absent") ? 2 : -1; },   // sur un téléphone, une ligne mène à sa fiche
  aide: "Guilde, équipe et voix viennent d’une partie d’essai ; droits, limites et refus suivent les règles du jeu. Aucun son n’est transmis.",

  demarrer(jeu, donnees) {
    this.jeu = jeu; this.moi = donnees.heros.id; this.m = structuredClone(donnees.monde); this.r = donnees.regles; this.b = donnees.bareme;
    jeu.feed("regles", this.r); jeu.feed("heros", donnees.heros); jeu.feed("portee", donnees.portee); this.mode = donnees.portee.mode;
    this.revenir(jeu); jeu.feed("montrer", { onglet: 0 });
  },
  revenir(jeu) { for (const [quoi, valeur] of Object.entries(this.vue(jeu))) jeu.feed(quoi, valeur); },
  temps(jeu) { for (const quoi of ["equipe", "voix"]) jeu.feed(quoi, this.vue(jeu)[quoi]); },   // une trêve qui s'ouvre, une voix qui s'éloigne
  releve(jeu) { return this.vue(jeu); },                                                          // comparé au serveur de référence

  // ---------------------------------------------------------------- Lecture : même résultat que tools/interface/essais/guilde.py
  guildeDe(qui) { return this.m.guildes[this.m.de[qui]]; },
  rang(g, qui) { return this.r.rangs.find(r => r.id === g?.rangs[qui]); },
  ordre(id) { return this.r.rangs.findIndex(r => r.id === id); },
  peut(qui, droit) { return !!this.rang(this.guildeDe(qui), qui)?.droits.includes(droit); },
  places(g) { return g.quartier ? g.quartier.places : this.r.fonder.places; },
  or(jeu, qui) { return qui === this.moi ? jeu.monde.or : this.m.or[qui] || 0; },
  verser(jeu, qui, n) { if (qui === this.moi) jeu.monde.or += n; else this.m.or[qui] = (this.m.or[qui] || 0) + n; },
  risque(qui) { const zone = this.m.entre[qui]; return zone ? this.b.zones[zone].risque : "safe"; },
  libre(qui) { faut(!((this.m.verrous[qui] || 0) > this.jeu.heure()), "Ton compte est verrouillé"); },
  garde(g) {
    const libre = this.b.libre * Object.keys(g.rangs).length, bords = [...this.b.garde.map(p => p.above_gold + libre), Infinity];
    return Math.trunc(this.b.garde.reduce((s, p, i) => s + Math.max(0, Math.min(g.or, bords[i + 1]) - bords[i]) * p.bps / 10000, 0));
  },
  ancien(g, qui) { return (g.signe[qui] ?? Infinity) <= this.jeu.heure(); },                      // un rang signe après trois jours
  nommer(g, qui, rang) {                                                                          // Guilds._rank : prendre ou perdre une signature laisse une trace
    const signe = !!rang && this.r.rangs.find(r => r.id === rang).droits.includes("withdraw"), h = this.jeu.heure();
    if (qui in g.signe && !signe) { if (this.ancien(g, qui)) g.veille = Math.max(g.veille, h + this.b.anciennete); delete g.signe[qui]; } else if (signe && !(qui in g.signe)) g.signe[qui] = h + this.b.anciennete;
    if (rang) g.rangs[qui] = rang; else delete g.rangs[qui];
  },
  depense(g, qui, or, dehors) {                                                                   // Guilds.spend : retirer et bâtir entament la même limite du jour
    const limite = this.rang(g, qui).par_jour, jour = Math.floor(this.jeu.heure() / 86400), [avant, pris, bati] = g.retire[qui] || [jour, 0, 0], [p, b] = avant === jour ? [pris, bati] : [0, 0];
    faut(limite === null || p + b + or <= limite, "Limite de retrait du jour atteinte");
    return [jour, p + (dehors ? or : 0), b + (dehors ? 0 : or)];
  },
  signataires(g, qui) {
    const lignes = Object.keys(g.rangs).filter(x => this.rang(g, x).droits.includes("withdraw") && (x === qui || this.ancien(g, x))), libre = x => this.rang(g, x).par_jour === null;
    return lignes.filter(x => x !== qui && ((lignes.includes(qui) && libre(qui)) || libre(x)));
  },
  blesse(jeu, a, b) {
    const { entre, protege, groupe, de } = this.m, h = jeu.heure(), t = this.b.treve;
    if (a === b || !entre[a] || entre[a] !== entre[b] || !this.adverses(jeu, a, b) || [a, b].some(x => h < (protege[x]?.[1] ?? 0))) return false;
    if ((groupe[a] && groupe[a] === groupe[b]) || (de[a] && de[a] === de[b])) return true;      // chaque lien est déjà ouvert des deux côtés
    const vues = x => new Set([this.m.de[x], ...Object.entries(this.m.partis[x] || {}).filter(([, t0]) => h - t0 < t.former_ally_s).map(([g]) => g)].filter(Boolean)), va = vues(a);
    return ![...vues(b)].some(g => va.has(g));
  },
  adverses(jeu, a, b) {                                                                           // Truces.opponents : la protection d'arrivée retarde les coups, pas l'adversité
    const { entre, groupe, de, ouvert } = this.m, h = jeu.heure(), liens = [];
    if ([a, b].every(x => !entre[x] || this.b.treve.zone_rules[this.risque(x)] !== "consent")) return false;
    if (groupe[a] && groupe[a] === groupe[b]) liens.push("party");
    if (de[a] && de[a] === de[b]) liens.push("guild");
    return liens.every(p => [a, b].every(x => h >= (ouvert[`${x}|${p}`] ?? Infinity)));
  },
  melange(jeu, qui) {                                                                             // Voice.mix, sans mur
    const v = this.m.voix, r = this.b.voix, h = jeu.heure(), rien = [0, 0], force = voix => {
      if (voix === qui || !v.active[voix] || !v.parle[voix] || !v.place[voix] || !v.place[qui] || h < (v.silence[voix] || 0)) return rien;
      if (v.coupes[qui]?.includes(voix) || v.bloques[qui]?.includes(voix) || v.bloques[voix]?.includes(qui)) return rien;
      const [ia, xa, ya] = v.place[voix], [ib, xb, yb] = v.place[qui], [mode, depuis] = v.parle[voix], m = r.modes.find(x => x.id === mode), k = r.zone_mult[this.risque(voix)];
      if (ia !== ib || (this.adverses(jeu, voix, qui) && !(v.adversaires[voix] && v.adversaires[qui])) || (m.max_s && h - depuis > m.max_s)) return rien;
      const loin = ((xa - xb) ** 2 + (ya - yb) ** 2) ** .5, portee = m.range_m * k, plein = m.full_m * k;
      return loin >= portee ? rien : [Math.round(Math.min(1, (portee - loin) / (portee - plein)) ** 2 * 1e4) / 1e4, loin];
    };
    if (!v.active[qui]) return {};
    const lignes = Object.keys(v.parle).map(x => [x, ...force(x)]).filter(([, f]) => f > .01).sort((a, b) => b[1] - a[1] || a[2] - b[2] || (a[0] < b[0] ? -1 : 1)).slice(0, r.speakers_max).map(l => l.slice(0, 2));
    if (qui === this.moi) { for (const x in v.entendu) if (h - v.entendu[x] > r.report_window_s) delete v.entendu[x]; for (const [x] of lignes) v.entendu[x] = h; }
    return Object.fromEntries(lignes);
  },
  vue(jeu) {
    const { m, moi } = this, h = jeu.heure(), g = this.guildeDe(moi), v = m.voix, niveau = x => m.niveaux[x] ?? 1, risque = this.risque(moi), zone = m.entre[moi] && this.b.zones[m.entre[moi]];
    const force = this.melange(jeu, moi), R = this.b.voix, limite = h - R.reports_window_h * 3600;
    const equipe = m.groupe[moi] ? Object.keys(m.groupe).filter(x => m.groupe[x] === m.groupe[moi]) : [], ouvert = p => m.ouvert[`${moi}|${p}`] ?? 0;
    return {
      bourse: { or: jeu.monde.or, sac: jeu.monde.sac },
      guilde: g ? {
        id: g.id, nom: g.nom, or: g.or, places: this.places(g), membres: Object.entries(g.rangs).map(([x, rang]) => ({ id: x, rang, niveau: niveau(x), depuis: g.depuis[x], signe: g.signe[x] ?? null })),
        invites: Object.entries(g.invites).filter(([, fin]) => fin >= h).map(([id, fin]) => ({ id, fin })), retire: { jour: g.retire[moi]?.[0] ?? 0, or: g.retire[moi]?.[1] ?? 0, bati: g.retire[moi]?.[2] ?? 0 }, veille: g.veille, en_route: g.en_route, verrou: (m.verrous[moi] || 0) > h,
        demandes: Object.entries(g.demandes).filter(([, d]) => d.fin >= h).map(([id, d]) => ({ id, qui: d.qui, or: d.or, fin: d.fin })), coffre: g.coffre, journal: g.journal.slice(0, 50), garde: this.garde(g),
        quartier: g.quartier && { nom: g.quartier.nom, socles: g.quartier.socles }, victoires: g.victoires, exposes: g.exposes, domaines: g.domaines, animaux: g.animaux, coffres: g.coffres,
      } : {},
      invitations: { liste: Object.values(m.guildes).filter(o => (o.invites[moi] ?? -1) >= h).map(o => ({ id: o.id, nom: o.nom, membres: Object.keys(o.rangs).length, places: this.places(o), fin: o.invites[moi] })) },
      equipe: { membres: equipe.map(id => ({ id, niveau: niveau(id), blesse: this.blesse(jeu, moi, id) })) },
      treve: { party: ouvert("party"), guild: ouvert("guild"), combat: m.combat[moi] !== undefined ? m.combat[moi] + this.b.treve.enable_delay_s : 0, zone: zone?.nom ?? "", permis: !!zone && this.b.treve.zone_rules[zone.risque] === "consent" },
      voix: {
        active: !!v.active[moi], adversaires: !!v.adversaires[moi], parle: v.parle[moi]?.[0] ?? "", silence: (v.silence[moi] || 0) > h ? v.silence[moi] : 0,
        modes: R.modes.map(x => ({ id: x.id, nom: x.name, portee: x.range_m * R.zone_mult[risque], permis: !x.cooldown_s || R.shout_zones.includes(risque) })),
        autour: Object.entries(v.entendu).filter(([, a]) => h - a <= R.report_window_s).map(([id, a]) => ({ id, niveau: niveau(id), force: force[id] ?? 0, mode: id in force ? v.parle[id][0] : "", a })),
        coupes: tri(v.coupes[moi] || []), bloques: tri(v.bloques[moi] || []), signales: tri(Object.keys(v.signale).filter(x => v.signale[x].some(([par, a]) => par === moi && a > limite))),
      },
    };
  },

  // ---------------------------------------------------------------- Le serveur
  repondre(jeu, verbe, args) {
    if (verbe === "choisir_voix") { this.mode = args[0]; jeu.feed("portee", { mode: args[0] }); return null; }   // préférence de la personne, le serveur n'en sait rien
    const autre = /^@(.+) (\S+)$/.exec(verbe);                                                    // « @Ondine guild.invite » : une autre personne agit (tests/interface/test_guilde.py)
    if (autre) return this.autrui(jeu, autre[1], autre[2], args);
    return verbe in this.b.formes ? this.faire(jeu, this.moi, verbe, args) : undefined;
  },
  autrui(jeu, qui, verbe, args) {
    if (["guild.deposit_item", "guild.take", "guild.disband"].includes(verbe)) throw new Error("le sac des autres n’est pas dans la page");
    if (!(verbe in this.faits)) return this.faire(jeu, `c:${qui}`, verbe, args);
    this.faits[verbe].call(this, jeu.heure(), `c:${qui}`, ...args); this.revenir(jeu);
    return "";
  },
  faits: {                                                                                        // ce que le serveur constate sans qu'on le demande
    arriver(h, qui, zone) {
      const { entre, protege, combat } = this.m, t = this.b.treve, avant = entre[qui];
      entre[qui] = zone;                                                                          // une protection par arrivée, pas une par aller-retour
      if (avant !== zone && t.zone_rules[this.risque(qui)] === "consent" && h - (protege[qui]?.[0] ?? -Infinity) >= t.entry_protection_every_s && h - (combat[qui] ?? -Infinity) >= t.entry_protection_calm_s) protege[qui] = [h, h + t.entry_protection_s];
    },
    frapper(h, qui) { this.m.combat[qui] = h; if (this.m.protege[qui]) this.m.protege[qui][1] = 0; },
    marcher(h, qui, x, y) { this.m.voix.place[qui] = ["orea_quay", Number(x), Number(y)]; },
  },
  faire(jeu, qui, verbe, args) {
    try { this[verbe](jeu, qui, ...this.lire(this.b.formes[verbe], args)); } catch (e) { if (e instanceof Refus) return e.message; throw e; }
    this.revenir(jeu);
    return "";
  },
  lire(forme, args) { const lu = lire(forme, args, this.b.maximum); faut(lu, "Demande mal formée"); return lu; },
  exige(qui, droit) { const g = this.guildeDe(qui); faut(g, "Tu n’as pas de guilde"); faut(this.peut(qui, droit), "Ton rang ne le permet pas"); return g; },
  entier(n) { faut(n >= 1 && n <= this.b.maximum, "Quantité invalide"); return n; },
  note(g, jeu, ligne) { g.journal.unshift({ a: jeu.heure(), qui: "", objet: "", n: 0, quoi: "", avec: "", ...ligne }); },
  payer(jeu, g, qui, n, quoi, avec = "") {                                                        // n > 0 : vers la guilde ; n < 0 : vers la personne
    faut(n > 0 ? this.or(jeu, qui) >= n : g.or >= -n, "Or insuffisant");
    this.verser(jeu, qui, -n); g.or += n; this.note(g, jeu, { qui, n, quoi, avec });
  },
  deplacer(jeu, g, qui, id, n, quoi) {
    const sac = jeu.monde.sac, objet = jeu.catalogue.items.find(i => i.id === id), [de, vers] = n > 0 ? [sac, g.coffre] : [g.coffre, sac], q = Math.abs(n);
    faut((de[id] || 0) >= q, `Il manque : ${objet?.name}`);
    if (!(de[id] -= q)) delete de[id];
    vers[id] = (vers[id] || 0) + q; this.note(g, jeu, { qui, objet: id, n, quoi });
    if (vers === g.coffre) g.coffre = Object.fromEntries(tri(Object.keys(vers)).map(k => [k, vers[k]]));
  },
  sortir(jeu, g, qui) { this.nommer(g, qui, null); delete g.depuis[qui]; delete this.m.de[qui]; this.m.partis[qui] = { ...this.m.partis[qui], [g.id]: jeu.heure() }; },

  "guild.create"(jeu, qui, nom) {
    nom = nom.normalize("NFC");
    const { min, max, prix } = this.r.fonder, n = [...nom].length, ecritures = new Set((nom.match(/\p{L}/gu) || []).map(ecriture));
    faut(n >= min && n <= max && /^[\p{L}0-9’'-]+( [\p{L}0-9’'-]+)*$/u.test(nom) && nom.normalize("NFKC") === nom, "Nom invalide");
    faut(ecritures.size === 1 && !ecritures.has(undefined), "Nom invalide : un seul alphabet par nom");
    faut(!this.m.de[qui], "Tu as déjà une guilde");
    faut(!Object.values(this.m.guildes).some(g => plie(g.nom) === plie(nom)), "Ce nom est déjà pris");
    faut(this.or(jeu, qui) >= prix, "Or insuffisant");
    this.verser(jeu, qui, -prix);
    const id = `guild${++this.m.serie}`;
    this.m.guildes[id] = { id, nom, rangs: { [qui]: "founder" }, depuis: { [qui]: jeu.heure() }, invites: {}, retire: {}, pris: {}, signe: { [qui]: 0 }, veille: 0, en_route: false, demandes: {}, quartier: null, exposes: [], or: 0, coffre: {}, journal: [], victoires: [], domaines: 0, animaux: 0, coffres: 0 };
    this.m.de[qui] = id;
  },
  "guild.invite"(jeu, qui, cible) {
    const g = this.exige(qui, "invite");
    faut(cible.startsWith("c:") && !this.m.de[cible], "Invitation impossible"); faut(cible in this.m.niveaux, "Personnage introuvable");
    g.invites[cible] = jeu.heure() + this.b.invitation;
  },
  "guild.accept"(jeu, qui, gid) {
    const g = this.m.guildes[gid];
    faut(g && (g.invites[qui] ?? -1) >= jeu.heure(), "Aucune invitation valable");
    faut(!this.m.de[qui], "Tu as déjà une guilde");
    faut(Object.keys(g.rangs).length < this.places(g), "La guilde est complète");
    delete g.invites[qui]; this.nommer(g, qui, "recruit"); g.depuis[qui] = jeu.heure(); this.m.de[qui] = gid;
  },
  "guild.leave"(jeu, qui) {
    const g = this.guildeDe(qui);
    faut(g, "Tu n’as pas de guilde"); faut(g.rangs[qui] !== "founder", "Transmets d’abord la guilde");
    this.sortir(jeu, g, qui);
  },
  "guild.kick"(jeu, qui, cible) {
    const g = this.exige(qui, "kick");
    faut(g.rangs[cible] && this.ordre(g.rangs[cible]) > this.ordre(g.rangs[qui]), "Tu ne peux exclure qu’un rang inférieur");
    this.sortir(jeu, g, cible);
  },
  "guild.promote"(jeu, qui, cible, rang) {
    const g = this.exige(qui, "promote");
    faut(g.rangs[cible] && cible !== qui, "Ce personnage n’est pas concerné"); faut(this.ordre(rang) >= 0, "Rang inconnu");
    if (rang === "founder") this.nommer(g, qui, "officer");
    this.nommer(g, cible, rang);
  },
  "guild.disband"(jeu, qui) {
    const g = this.exige(qui, "promote");
    faut(Object.keys(g.rangs).length === 1, "Il reste des membres"); faut(jeu.heure() >= g.veille, "Une personne qui signait vient de partir : attends trois jours");
    faut(!g.en_route, "L’or d’une vente est encore en route"); faut(!g.domaines, "Vends d’abord les domaines de la guilde");
    faut(!g.animaux, "Il reste des animaux de guilde"); faut(!g.coffres, "Vide puis ferme d’abord les coffres de la guilde");
    this.verser(jeu, qui, g.or);
    for (const [id, n] of Object.entries(g.coffre)) jeu.monde.sac[id] = (jeu.monde.sac[id] || 0) + n;
    this.sortir(jeu, g, qui); delete this.m.guildes[g.id];
  },
  "guild.deposit_gold"(jeu, qui, or) { const g = this.exige(qui, "deposit"); this.payer(jeu, g, qui, this.entier(or), "guild_deposit"); },
  "guild.deposit_item"(jeu, qui, id, n) {
    faut(jeu.catalogue.items.find(i => i.id === id)?.tradable, "Cet objet est lié à toi");
    const g = this.exige(qui, "deposit"); this.deplacer(jeu, g, qui, id, this.entier(n), "guild_deposit");
  },
  "guild.take"(jeu, qui, id, n) {
    const g = this.exige(qui, "build"); this.libre(qui);
    const objet = jeu.catalogue.items.find(i => i.id === id), jour = Math.floor(jeu.heure() / 86400), [avant, deja] = g.pris[qui] || [jour, 0];
    faut(objet, "Objet inconnu");
    const piles = (avant === jour ? deja : 0) + Math.ceil(this.entier(n) / objet.stack), compte = !this.peut(qui, "promote");
    faut(!compte || piles <= this.b.piles, "Tu as assez pris dans ce coffre aujourd’hui");
    this.deplacer(jeu, g, qui, id, -n, "guild_take"); if (compte) g.pris[qui] = [jour, piles];
  },
  "guild.withdraw"(jeu, qui, or) {
    const g = this.exige(qui, "withdraw"); this.libre(qui); const compte = this.depense(g, qui, this.entier(or), true);
    if (compte[1] > this.r.au_dela) {
      faut(!this.signataires(g, qui).length, "Demande l’accord d’une deuxième personne");
      faut(jeu.heure() >= g.veille, "Une personne qui signait vient de partir : au-delà de cette somme, attends trois jours");
      faut(this.ancien(g, qui), "Ton rang est trop récent pour une telle somme");
    }
    this.payer(jeu, g, qui, -or, "guild_withdraw"); g.retire[qui] = compte;
  },
  "guild.ask"(jeu, qui, or) {
    const g = this.exige(qui, "withdraw"); this.libre(qui);
    faut(this.entier(or) <= g.or, "Or insuffisant"); faut(this.ancien(g, qui), "Ton rang est trop récent pour une telle somme"); faut(this.signataires(g, qui).length, "Personne d’autre ne peut signer pour l’instant");
    faut(!Object.values(g.demandes).some(d => d.qui === qui && d.fin >= jeu.heure()), "Tu as déjà une demande en attente");
    g.demandes[`ask${++this.m.serie}`] = { qui, or, fin: jeu.heure() + this.b.signature };
  },
  "guild.sign"(jeu, qui, id, or) {
    const g = this.exige(qui, "withdraw"), d = g.demandes[id]; this.libre(qui);
    faut(d && d.fin >= jeu.heure(), "Cette demande n’est plus valable"); faut(d.or === or, "Le montant a changé");
    faut(g.rangs[d.qui] && this.rang(g, d.qui).droits.includes("withdraw") && this.ancien(g, d.qui), "Cette personne n’a plus ce droit"); this.libre(d.qui);
    faut(this.signataires(g, d.qui).includes(qui), "Il faut l’accord d’une autre personne, dont une sans limite de retrait");
    this.payer(jeu, g, d.qui, -or, "guild_withdraw", qui); delete g.demandes[id];
  },
  "guild.refuse"(jeu, qui, id) { const g = this.exige(qui, "withdraw"); faut(g.demandes[id], "Cette demande n’est plus valable"); delete g.demandes[id]; },
  "guild.exhibit"(jeu, qui, boss) {
    const g = this.exige(qui, "trophies");
    faut(g.quartier, "Il faut un quartier général");
    faut(new Set(boss).size === boss.length && boss.every(b => g.victoires.some(v => v.boss === b)), "Victoire inconnue");
    faut(boss.length <= g.quartier.socles, "Il n’y a pas assez de socles"); g.exposes = [...boss];
  },
  "truce.damage"(jeu, qui, portee, oui) {
    const h = jeu.heure(), cle = `${qui}|${portee}`, t = this.b.treve;
    faut(t.scopes.includes(portee), "Réglage inconnu");
    if (!oui) { delete this.m.ouvert[cle]; return; }
    faut(h - (this.m.combat[qui] ?? -Infinity) >= t.enable_delay_s, "Impossible en combat"); this.m.ouvert[cle] ??= h + t.enable_delay_s;
  },
  "voice.set"(jeu, qui, oui, adversaires) {
    const v = this.m.voix, n = this.b.voix.new_character_level;
    faut(!oui || (this.m.niveaux[qui] ?? 1) >= n, `La voix s’ouvre au niveau ${n}`);
    if (oui) v.active[qui] = true; else { delete v.active[qui]; delete v.parle[qui]; }
    if (oui && adversaires) v.adversaires[qui] = true; else delete v.adversaires[qui];
  },
  marquer(table, qui, cible, oui) {
    faut(cible.startsWith("c:") && cible !== qui, "Personne inconnue");
    const liste = (table[qui] || []).filter(x => x !== cible); if (oui) liste.push(cible);
    faut(liste.length <= 500, "Ta liste est pleine"); if (liste.length) table[qui] = liste; else delete table[qui];
  },
  "voice.mute"(jeu, qui, cible, oui) { this.marquer(this.m.voix.coupes, qui, cible, oui); },
  "voice.block"(jeu, qui, cible, oui) { this.marquer(this.m.voix.bloques, qui, cible, oui); },
  "voice.talk"(jeu, qui, mode) {
    const v = this.m.voix, h = jeu.heure(), m = this.b.voix.modes.find(x => x.id === mode);
    faut(m, "Voix inconnue"); faut(v.active[qui] && v.place[qui], "Active d’abord la voix"); faut(h >= (v.silence[qui] || 0), "Ta voix est coupée pour le moment");
    if (m.cooldown_s) { faut(this.b.voix.shout_zones.includes(this.risque(qui)), "On ne crie pas ici"); faut(h - (v.cri[qui] ?? -Infinity) >= m.cooldown_s, "Reprends ton souffle"); v.cri[qui] = h; }
    v.parle[qui] = [mode, h];
  },
  "voice.hush"(jeu, qui) { delete this.m.voix.parle[qui]; },
  "voice.report"(jeu, qui, cible) {
    const v = this.m.voix, h = jeu.heure(), r = this.b.voix, entendu = v.entendu[cible], limite = h - r.reports_window_h * 3600;
    faut(entendu !== undefined && h - entendu <= r.report_window_s, "Tu ne l’as pas entendue récemment");
    faut(Object.values(v.signale).flat().filter(([par, a]) => par === qui && a > limite).length < r.reports_per_day, "Trop de signalements aujourd’hui");
    const lignes = (v.signale[cible] || []).filter(([, a]) => a > limite);
    faut(!lignes.some(([par]) => par === qui), "Tu l’as déjà signalée"); v.signale[cible] = [...lignes, [qui, h]];   // un seul compte ici : jamais assez pour couper une voix
  },

  // ---------------------------------------------------------------- Panneau d'essai
  panneau(jeu, boite) {
    boite.innerHTML = `<label for="rang">Voir l’écran au rang de</label><div class="rang" id="rang">${this.r.rangs.map(r => `<button data-rang="${r.id}">${r.nom}</button>`).join("")}</div>
      <div class="rang"><button id="zone">Changer de zone</button><button id="accord">L’équipe accepte</button><button id="combat">Donner un coup</button></div>
      <div class="rang"><button id="signer">Une autre personne signe</button><button id="inviter">Recevoir une invitation</button></div>
      <div class="rang"><button id="parler">Parler (maintenir)</button><button id="dix">Dix secondes</button><button id="jour">Un jour</button></div>`;
    const { moi, m } = this, clic = (id, f) => { boite.querySelector(id).onclick = () => { f(); this.revenir(jeu); jeu.montrer(); }; }, equipe = () => Object.keys(m.groupe).filter(x => m.groupe[x] === m.groupe[moi]);
    for (const b of boite.querySelectorAll("[data-rang]")) b.onclick = () => {
      const g = this.guildeDe(moi); if (!g) { jeu.dire("Rejoins d’abord une guilde."); return; }
      const chef = Object.keys(g.rangs).find(x => g.rangs[x] === "founder"), autre = Object.keys(g.rangs).find(x => x !== moi);
      if (b.dataset.rang === "founder") { if (chef !== moi) this.nommer(g, chef, "officer"); } else if (chef === moi) { if (!autre) { jeu.dire("Il faut quelqu’un d’autre pour diriger la guilde."); return; } this.nommer(g, autre, "founder"); }
      this.nommer(g, moi, b.dataset.rang); g.signe[moi] &&= 0; this.revenir(jeu); jeu.montrer();
    };
    clic("#zone", () => { const vers = m.entre[moi] === "suture_border" ? "orea_quay" : "suture_border"; for (const x of new Set([moi, ...equipe()])) this.autrui(jeu, x.slice(2), "arriver", [vers]); jeu.dire(`${this.b.zones[vers].nom}, avec ton équipe.`); });
    clic("#accord", () => { for (const x of equipe()) if (x !== moi) for (const p of this.b.treve.scopes) this.autrui(jeu, x.slice(2), "truce.damage", [p, "true"]); jeu.dire("Ton équipe accepte aussi les dégâts, dans dix secondes."); });
    clic("#combat", () => { this.autrui(jeu, moi.slice(2), "frapper", []); jeu.dire("Tu viens de donner un coup."); });
    clic("#signer", () => {
      const g = this.guildeDe(moi), d = g && Object.entries(g.demandes).find(([, x]) => x.qui === moi && x.fin >= jeu.heure()); if (!d) { jeu.dire("Tu n’as aucune demande en attente."); return; }
      const qui = this.signataires(g, moi)[0].slice(2), non = this.autrui(jeu, qui, "guild.sign", [d[0], String(d[1].or)]); jeu.dire(non || `${qui} a signé.`);
    });
    clic("#inviter", () => {
      if (this.guildeDe(moi)) { jeu.dire("Quitte d’abord ta guilde : on n’invite que les personnes libres."); return; }
      if (!m.de["c:Vadim"]) this.autrui(jeu, "Vadim", "guild.create", ["Les Gens du Flanc"]);
      for (const x of ["Vadim", "Ondine"]) this.autrui(jeu, x, "guild.invite", [moi]);
    });
    const micro = boite.querySelector("#parler"), dire = verbe => { const non = this.faire(jeu, moi, verbe, verbe === "voice.talk" ? [this.mode] : []); if (non) jeu.dire(non); jeu.montrer(); };
    micro.onpointerdown = () => dire("voice.talk"); micro.onpointerup = micro.onpointerleave = () => { if (m.voix.parle[moi]) dire("voice.hush"); };
    boite.querySelector("#dix").onclick = () => { jeu.avancer(10); this.revenir(jeu); jeu.montrer(); }; boite.querySelector("#jour").onclick = () => { jeu.avancer(86400); this.revenir(jeu); jeu.montrer(); };
  },
};
