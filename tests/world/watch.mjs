// Essais des calculs de la nuit dans l'aperçu. Lancés par tests/world/test_night.py, ou seuls : node tests/world/watch.mjs
import { readFileSync } from "node:fs";
import { DAY, HOUR, MOON, eyesOf, lookout, nightOf, pass, pursue, sight, stamp, territory, tonight, walking } from "../../native/world/preview/watch.js";

const law = JSON.parse(readFileSync(new URL("../../design/data/night.json", import.meta.url), "utf8"));
let seen = 0, bad = 0;
const check = (ok, what) => { seen++; if (!ok) { bad++; console.log(`  raté : ${what}`); } };
const near = (a, b, e = 1e-9) => Math.abs(a - b) <= e;

// L'heure : une nuit va de midi à midi.
for (const night of [0, 7, 1249028]) {
  for (const hour of [0, 2, 5.95, 11.999, 12, 20, 21, 23.5, 23.9999]) {
    const ms = stamp(night, hour);
    check(nightOf(ms) === night, `la nuit ${night} à ${hour} h`);
    check(near(((ms % DAY) / HOUR), hour % 24, 1e-4), `l'heure ${hour} se retrouve`);
    check(Number.isInteger(ms), "le serveur compte en millisecondes entières");
  }
  check(stamp(night, 2) - stamp(night, 23) === 3 * HOUR, "2 h vient trois heures après 23 h, dans la même nuit");
}
const at = { night: 41, hour: 23.99 };
pass(at, 1); check(at.night === 41 && at.hour < 1, "minuit ne change pas de nuit");
at.hour = 11.99; pass(at, 1); check(at.night === 42 && at.hour >= 12, "midi change de nuit");
{ const a = { night: 10, hour: 6 }, from = stamp(a.night, a.hour); for (let i = 0; i < 1440 * 4; i++) pass(a, 0.25); check(near(stamp(a.night, a.hour) - from, DAY, 20), "vingt-quatre minutes font un jour, sans trou à midi ni à minuit"); }

// L'heure arrêtée : on reste dans la veille, et le temps de marche avance.
const names = law.watches, hourOf = ms => (ms % DAY) / HOUR;
const watchAt = h => { let best = null, back = 99; for (const w of names) { const b = (h - w.from_h + 24) % 24; if (b < back) { back = b; best = w.id; } } return best; };
for (const hour of [20.5, 21, 22.9, 23, 23.7, 0.5, 2.99, 3, 4.5, 5, 12]) {
  const ms = stamp(900, hour), id = watchAt(hour);
  check(walking(ms, 0, names) === ms, `à ${hour} h, rien n'a encore avancé`);
  for (let held = 0; held < 1.2 * DAY; held += 7777) { const t = walking(ms, held, names); if (watchAt(hourOf(t)) !== id) { check(false, `à ${hour} h, ${held} ms plus tard, la veille a changé`); break; } }
  const step = walking(ms, 1000, names) - ms; check(step === 1000 || step < 0, `à ${hour} h, une seconde de marche`);
}

// Les sens : plus larges la nuit, jamais au-delà de la laisse, jamais plus courts que le jour.
for (const l of law.levels) for (const [aggro_m, leash_m] of [[8, 30], [15, 35], [26, 30], [40, 30]]) {
  const s = sight({ aggro_m, leash_m }, l.senses, law.pack.leash_keep_m);
  check(s >= aggro_m && (s <= leash_m - law.pack.leash_keep_m || s === aggro_m), `flair ${aggro_m} m, laisse ${leash_m} m`);
}

// Une meute n'a qu'un territoire : ses bêtes y chassent et y renoncent toutes à la fois.
{
  const keep = law.pack.leash_keep_m, wait = law.pack.call_s, reach = territory([{ leash_m: 30 }, { leash_m: 35 }, { leash_m: 30 }], keep), posts = [[0, 0], [-2.4, 1.9], [-7.6, 0]];
  check(reach === 35 - keep, "la plus longue laisse vaut pour toutes");
  const play = steps => { let lost = 0, out = null; for (const [x, seconds] of steps) for (let t = 0; t < seconds - 1e-9; t += 0.05) { out = pursue(posts, x === null ? null : { x, z: 0 }, reach, lost, 0.05, wait); lost = out.lost; } return out; };
  for (const x of [0, reach, -7.6 - reach]) check(play([[x, 60]]).tied && !play([[x, 60]]).quit, `à ${x} m, elles ne lâchent pas`);
  for (const x of [reach + 0.1, -7.7 - reach]) { check(!play([[x, wait - 0.1]]).quit, `à ${x} m, un pas dehors ne suffit pas`); check(play([[x, wait + 0.1]]).quit, `à ${x} m, elles renoncent`); }
  check(!play([[60, wait - 0.1], [reach - 1, 0.05], [60, wait - 0.1]]).quit, "revenu à temps, tout recommence");
  check(play([[null, 0.05]]).quit, "dans un abri, aussitôt");
}

// Les yeux : une paire, devant, même quand une lanterne luit d'un seul côté.
const mesh = pts => ({ count: pts.length, pos: pts.flatMap(p => p.slice(0, 3)), rgba: pts.flatMap(p => [0, 0, 0, p[3] ?? 0]) });
{ const head = [[0, 0, 1], [0.5, 0, 0.7], [0.45, 0.1, 0.72, 200], [0.45, -0.1, 0.72, 200], [0.1, 0.4, 0.3, 255]], e = eyesOf(mesh(head), 1);
  check(near(e[0], 0.45) && near(e[1], 0.1) && near(e[2], 0.72), "deux yeux, et pas la lanterne"); }
{ const e = eyesOf(mesh([[0, 0, 1.8], [0.2, 0, 0]]), 1.8); check(e[0] > 0 && e[1] > 0 && near(e[2], 0.935 * 1.8, 1e-6), "sans lueur, les yeux se posent dans la tête"); }
{ const e = eyesOf(mesh([[0.3, 0.02, 0.5, 255], [0.3, 0.14, 0.5, 255], [0.3, 0.2, 0.5, 255], [0.6, 0, 0.4]]), 1); check(e.every(Number.isFinite) && e[1] >= 0.03, "une lueur de travers donne quand même une paire"); }
{ const e = eyesOf(mesh([[0.13, 0, 0.5], [-0.02, 0.05, 0.6, 255], [-0.02, -0.05, 0.6, 255]]), 1); check(near(e[0], 0.13), "un masque regarde devant lui"); }

// Le point de vue : hors du flair, au sec, la vue dégagée sur la sortie et sur le chemin.
const track = Array.from({ length: 11 }, (_, i) => [i * 7.8, 0]), crowd = track.flatMap(([x, y], t) => [[x, y, t], [x - 2.4, y + 1.9, t], [x - 2.7, y - 2.1, t]]), flat = () => 0, free = () => true;
const ahead = (v, x) => { const d = a => Math.atan2(Math.sin(a), Math.cos(a)), to = Math.atan2(-v.y, x - v.x), walk = d(Math.atan2(-v.y, x + 20 - v.x) - to), lead = d(v.yaw - to); return near(Math.abs(lead), 0.14, 1e-9) && near(lead, v.lean, 1e-9) && lead * walk > 0; };
const kept = v => crowd.every(p => Math.hypot(p[0] - v.x, p[1] - v.y) >= (p[2] ? 20 : 43));
{ const v = lookout(track, crowd, 43, 20, flat, free); check(v && kept(v), "jamais à portée de flair, ni trop près de sa sortie"); check(v && Math.min(...track.map(p => Math.hypot(p[0] - v.x, p[1] - v.y))) < 26, "assez près pour la voir passer"); check(v && ahead(v, 0) && v.seen === 1, "tourné vers l'endroit où elle sort, un peu en avance sur sa marche"); }
{ const v = lookout(track, crowd, 43, 20, (x, y) => y > 5 || Math.abs(y) < 1 ? 0 : null, free); check(v && v.y > 5 && kept(v), "jamais dans l'eau"); }
{ const v = lookout(track, crowd, 43, 20, flat, a => a[1] < 0); check(v && v.y < 0 && v.seen === 1, "du côté où l'on voit"); }
{ const v = lookout(track, crowd, 43, 20, flat, (a, b) => b[0] > 30); check(v && ahead(v, 31.2), "tourné vers le premier pas que l'on voit"); }
{ const v = lookout(track, crowd, 43, 20, (x, y) => (Math.abs(y) < 1 ? 30 : 0), free); check(v && v.pitch === 0.3, "les yeux levés vers une meute plus haute, sans excès"); }
{ const v = lookout(track, crowd, 43, 20, flat, free); check(v && Math.hypot(v.x, v.y) < 55, "pas trop loin de l'endroit où elle sort"); }
for (const side of [-1, 1]) { const v = lookout(track, crowd, 43, 20, flat, (a, b) => b[2] !== 2.4 || (b[1] - a[1]) * side > 0); check(v && v.y * side > 0, "de la place derrière soi pour la caméra"); }
{ const back = [...track, ...track.slice(0, 5).map(([x, y]) => [x, y + 24])], all = back.map(([x, y], t) => [x, y, t]), v = lookout(back, all, 43, 20, flat, free); check(!v || all.every(p => Math.hypot(p[0] - v.x, p[1] - v.y) >= (p[2] ? 20 : 43)), "un chemin qui revient compte aussi"); }
check(lookout(track, crowd, 43, 20, () => null, free) === null, "nulle part où se tenir : pas de réponse");

// La nuit qui compte : celle en cours jusqu'à l'aube, la suivante ensuite.
for (const [hour, next] of [[21, 0], [2, 0], [4.99, 0], [5, 1], [11.9, 1]]) check(tonight(stamp(300, hour)) === 300 + next, `à ${hour} h, la nuit qui compte`);
check(tonight(stamp(301, 12)) === 301 && tonight(stamp(301, 20)) === 301, "l'après-midi annonce déjà la nuit qui vient");
check(MOON.length === law.levels.length + 1 && new Set(MOON).size === MOON.length, "une couleur par niveau de danger, et une pour le repos");

console.log(bad ? `${bad} essais ratés sur ${seen}` : `OK ${seen} essais de la nuit dans l'aperçu`);
process.exit(bad ? 1 : 0);
