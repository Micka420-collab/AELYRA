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
