// Forme d'une demande, comme Game.do de tools/estate/game.py : le nombre d'arguments et leur genre d'abord, les règles ensuite.
// L'écran n'envoie que des textes : un nombre en chiffres, « true » ou « false », rien pour « aucun ». Rend les valeurs, ou rien si la forme est mauvaise.
const COURT = 80, LISTE = 200;
const texte = v => typeof v === "string" && v.length > 0 && [...v].length <= COURT;

export function lire(forme, args, maximum) {
  if (forme === "l") return args.length <= LISTE && args.every(texte) ? [args] : undefined;
  const [voulus] = forme.split("/"), lettres = forme.replace("/", ""), out = [];
  if (args.length < voulus.length || args.length > lettres.length) return undefined;
  for (const [i, v] of args.entries()) {
    const genre = lettres[i];
    if ((genre === "o" || genre === "n") && v === "") out.push(null);
    else if (genre === "i" || genre === "n") { if (!/^-?\d+$/.test(v) || Math.abs(+v) > maximum) return undefined; out.push(+v); }
    else if (genre === "b") { if (v !== "true" && v !== "false") return undefined; out.push(v === "true"); }
    else { if (!texte(v)) return undefined; out.push(v); }
  }
  return out;
}

// Un nom, déjà en NFC : lettres d'un seul alphabet, chiffres, espaces simples, tirets et apostrophes (clean_name de tools/estate/guild.py).
// Rend la raison du refus, ou une chaîne vide.
const ECRITURES = Object.entries({ LATIN: "Latin", EST: "Han Hiragana Katakana Hangul Bopomofo", ...Object.fromEntries("Cyrillic Greek Arabic Hebrew Armenian Georgian Thai Devanagari Bengali Tamil Telugu Ethiopic Khmer Lao Myanmar Sinhala Tibetan Mongolian Cherokee".split(" ").map(x => [x, x])) })
  .map(([nom, liste]) => [nom, new RegExp(`[${liste.split(" ").map(x => `\\p{Script=${x}}`).join("")}]`, "u")]);
const ecriture = c => { const nom = ECRITURES.find(([, forme]) => forme.test(c))?.[0]; return nom === "LATIN" && !/[\0-\u017f\u1e00-\u1effƠơƯưȘșȚț]/u.test(c) ? undefined : nom; };
export function malNomme(nom, min, max) {
  const n = [...nom].length, ecritures = new Set((nom.match(/\p{L}/gu) || []).map(ecriture));
  if (!(n >= min && n <= max && /^[\p{L}0-9’'-]+( [\p{L}0-9’'-]+)*$/u.test(nom) && nom.normalize("NFKC") === nom)) return "Nom invalide";
  return ecritures.size === 1 && !ecritures.has(undefined) ? "" : "Nom invalide : un seul alphabet par nom";
}
