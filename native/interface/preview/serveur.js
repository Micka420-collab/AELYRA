// Ce que tous les serveurs d'essai partagent avec tools/estate : la forme d'une demande (Game.do) et les noms propres (clean_name).

const COURT = 80, LISTE = 200;
const texte = v => typeof v === "string" && v.length > 0 && [...v].length <= COURT;
const nombre = (v, maximum) => typeof v === "number" && Number.isFinite(v) && (!Number.isInteger(v) || Math.abs(v) <= maximum);

// La forme d'abord, les règles ensuite. L'écran n'envoie que des textes : un nombre en chiffres, « true » ou « false », rien pour « aucun »,
// une liste en JSON quand elle n'est pas seule. Rend les valeurs lues, ou undefined si la demande est mal formée.
export function lire(forme, args, maximum) {
  if (forme === "l") return args.length <= LISTE && args.every(texte) ? [args] : undefined;
  const voulus = forme.split("/")[0].length, lettres = forme.replace("/", ""), out = [];
  if (args.length < voulus || args.length > lettres.length) return undefined;
  for (const [i, v] of args.entries()) {
    const genre = lettres[i];
    if ((genre === "o" || genre === "n") && v === "") out.push(null);
    else if (genre === "i" || genre === "n") { if (!/^-?\d+$/.test(v) || Math.abs(+v) > maximum) return undefined; out.push(+v); }
    else if (genre === "b") { if (v !== "true" && v !== "false") return undefined; out.push(v === "true"); }
    else if (genre === "l") {
      const liste = JSON.parse(v);
      if (!Array.isArray(liste) || liste.length > LISTE || !liste.every(x => texte(x) || (Array.isArray(x) && x.length <= 8 && x.every(y => texte(y) || nombre(y, maximum))))) return undefined;
      out.push(liste);
    } else { if (!texte(v)) return undefined; out.push(v); }
  }
  return out;
}

// La réponse d'un module à une demande de l'écran, comme Game.do : aucune règle n'est lue si la forme est mauvaise.
export function demander(essai, jeu, verbe, args) {
  const { formes, maximum } = jeu.monde;
  return verbe in formes && !lire(formes[verbe], args, maximum) ? "Demande mal formée" : essai.repondre(jeu, verbe, args);
}

// Un nom : un seul alphabet, et sans lettres jumelles pour la comparaison.
const JUMELLES = Object.fromEntries([..."авекмнорстухіїѕјһԁԛԝѵьгαβεζηικμνορτυχγωl1ı0"].map((c, i) => [c, [..."abekmhopctyxiisjhdqwvbrabezhikmnoptyxywiiio"][i]]));
const ALPHABETS = Object.entries({ LATIN: "Latin", EST: "Han Hiragana Katakana Hangul Bopomofo", ...Object.fromEntries("Cyrillic Greek Arabic Hebrew Armenian Georgian Thai Devanagari Bengali Tamil Telugu Ethiopic Khmer Lao Myanmar Sinhala Tibetan Mongolian Cherokee".split(" ").map(x => [x, x])) })
  .map(([nom, liste]) => [nom, new RegExp(`[${liste.split(" ").map(x => `\\p{Script=${x}}`).join("")}]`, "u")]);
const alphabet = c => { const nom = ALPHABETS.find(([, forme]) => forme.test(c))?.[0]; return nom === "LATIN" && !/[\0-\u017f\u1e00-\u1effƠơƯưȘșȚț]/u.test(c) ? undefined : nom; };   // le latin des phonéticiens ne passe pas

export const plie = nom => nom.normalize("NFKD").toLowerCase().replaceAll("ß", "ss").replaceAll("ς", "σ").replace(/[^\p{L}\p{N}]/gu, "").replace(/./gu, c => JUMELLES[c] ?? c);
export function refusDeNom(nom, court, long) {                    // la raison du refus, ou "" ; les deux remplissages hangul sont des lettres sans dessin
  const n = [...nom].length, alphabets = new Set((nom.match(/\p{L}/gu) || []).map(alphabet));
  if (n < court || n > long || /[\u115f\u1160]/.test(nom) || !/^[\p{L}0-9’'-]+( [\p{L}0-9’'-]+)*$/u.test(nom) || nom.normalize("NFKC") !== nom) return "Nom invalide";
  return alphabets.size === 1 && !alphabets.has(undefined) ? "" : "Nom invalide : un seul alphabet par nom";
}

// Ce qu'une personne peut encore envoyer aujourd'hui, comme Bank.left, et le compte de ses envois, comme Bank._count.
const JOUR = 86400, SEMAINE = 7 * JOUR;
export function resteAEnvoyer(jeu, regle) {
  const e = jeu.monde.envoye, h = jeu.heure(), plein = regle.par_niveau * jeu.monde.niveau;
  return Math.max(0, Math.min(plein - (e.jour === Math.floor(h / JOUR) ? e.or : 0), plein * regle.jours - (e.semaine === Math.floor(h / SEMAINE) ? e.total : 0)));
}
export function compterEnvoi(jeu, or) {
  const e = jeu.monde.envoye, jour = Math.floor(jeu.heure() / JOUR), semaine = Math.floor(jeu.heure() / SEMAINE);
  jeu.monde.envoye = { jour, or: (e.jour === jour ? e.or : 0) + or, semaine, total: (e.semaine === semaine ? e.total : 0) + or };
}

// Compte verrouillé, comme Bank.unlocked : rien n'en sort, et il ne dépense pas l'or de sa guilde.
export const verrouille = jeu => jeu.monde.verrou.ferme || jeu.heure() < jeu.monde.verrou.ouverture ? "Ton compte est verrouillé" : "";

// Une recette réussie pour la première fois rapporte des points, et le niveau suit, comme Evolution.fact. Rien ici ne redescend.
export function premiereRecette(jeu, id) {
  const p = jeu.monde.progression;
  if (p.recettes.includes(id)) return;
  p.recettes.push(id);
  p.points = Math.min(p.points + p.gain, p.carre * (p.dernier - 1) ** 2);
  jeu.monde.niveau = Math.max(jeu.monde.niveau, 1 + Math.floor(Math.sqrt(p.points / p.carre)));
}

// Une dépense du trésor, comme Guilds.spend : retirer de l'or et bâtir entament la même limite du jour.
export function depense(limite, compte, jour, or, dehors = false) {   // rend le nouveau compte [jour, retiré, bâti], ou rien si la limite est dépassée
  const [avant, pris, bati] = compte || [jour, 0, 0], [p, b] = avant === jour ? [pris, bati] : [0, 0];
  return limite === null || p + b + or <= limite ? [jour, p + (dehors ? or : 0), b + (dehors ? 0 : or)] : undefined;
}
