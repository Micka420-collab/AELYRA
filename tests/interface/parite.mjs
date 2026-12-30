// Rejoue un module d'essai sans navigateur : node parite.mjs module.js donnees.json commun.json catalogue.json operations.json
// Une opération est [verbe, ...arguments] ou ["temps", secondes]. Sort, pour chacune, { raison, etat } où `etat` vient de module.releve(jeu).
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { demander } from "../../native/interface/preview/serveur.js";
const [module, ...fichiers] = process.argv.slice(2), [donnees, commun, catalogue, operations] = fichiers.map(f => JSON.parse(readFileSync(f, "utf8")));
const essai = (await import(pathToFileURL(module))).default;
const muet = { classList: { add() {}, remove() {} }, style: {} };
const jeu = { monde: commun, catalogue, feed: () => true, montrer() {}, dire() {}, widget: () => muet, heure: () => commun.heure, avancer() {} };
await essai.demarrer(jeu, donnees);
const sortie = [];
for (const [verbe, ...args] of operations) {
  let raison = null;
  if (verbe === "temps") { commun.heure += args[0]; essai.temps?.(jeu); } else if (essai.faits?.[verbe]) essai.faits[verbe].call(essai, jeu, ...args); else raison = demander(essai, jeu, verbe, args);
  if (raison === undefined) throw new Error(`demande sans réponse : ${verbe}`);
  sortie.push({ raison, etat: structuredClone(essai.releve(jeu)), compte: commun.compte });
}
process.stdout.write(JSON.stringify(sortie));
