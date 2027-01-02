"""L'établi jouable : ses règles en JavaScript rendent-elles exactement ce que rend le serveur de référence ?

Python joue des centaines de demandes au hasard, note les tirages du serveur, puis Node rejoue les mêmes demandes avec les
mêmes tirages dans tools/estate/etabli/regles.js. Refus, réponses et état doivent être identiques à chaque pas.
Puis quelqu'un suit « Et maintenant ? » sans réfléchir, avec chaque arme : il doit arriver à la cinquième trempe.
"""
from collections import Counter
import json
from pathlib import Path
from random import Random
import re
import shutil
import subprocess
import unittest

from tests.estate.test_estate import RULES
from tools.combat import temper
from tools.estate.careful import GESTURES, gesture
from tools.estate.etabli.build import AIRS, PAGE, SIGNS, SOUNDS, lent
from tools.estate.etabli.donnees import rules_for_js, world
from tools.estate.game import Game
from tools.estate.world import Refused

JS = Path(__file__).resolve().parents[2] / "tools" / "estate" / "etabli"
ME = "c:moi"
CLIENTS = {"c:client%d" % i: level for i, level in enumerate((3, 8, 12, 20, 20, 22, 24, 30))}
ZONES = {"city_orea": "orea_quay", "city_ostrelle": "ostrelle", "city_vesperine": "vesperine", "city_cindre": "cindre", "city_aumelin": "aumelin", None: "ash_ravine"}
RARE = ("last_name", "still_night", "squall_bow", "last_name_t1", "squall_bow_t3")      # sans prix de référence : le port ne sait pas ce que ça vaut
COMMANDS = ("forge.temper", "forge.undo", "craft.make", "work.start", "work.play", "work.finish", "stall.swap", "stall.gift", "lost.try", "lost.learn",
            "order.seek", "order.make", "order.fill", "order.take", "order.cancel")
REPLAY = r"""
const { Atelier, Refused, split } = require(process.argv[1] + "/regles.js");
const { data, steps, answers } = JSON.parse(require("fs").readFileSync(0, "utf8"));
let draws = [], stalls = {};
const game = new Atelier(data, { next: () => draws.shift(), today: city => stalls[city], answer: id => answers[id], takes: who => who === "c:client7" });
const out = [], names = {};
const seen = f => { try { return f(); } catch (e) { if (!(e instanceof Refused)) throw e; return e.message; } };
for (const s of steps) {
  for (const [k, v] of Object.entries(s.set || {})) game.s[k] = v;
  for (const [i, n] of Object.entries(s.give || {})) game.put(i, n);
  if (s.post) game.s.orders[s.post.id] = s.post;
  if (s.gone) delete game.s.orders[s.gone];
  if (s.arrive) game.arrive(names[s.arrive[0]], s.arrive[1]);
  draws = s.draws || []; stalls = s.stalls || stalls;
  let said = null;
  if (s.command) {
    const args = s.args.map(a => a !== null && typeof a === "object" && "mine" in a ? names[a.mine] || a.mine : a);
    try { const got = game.do(s.command, ...args); if (s.names) names[s.names] = got; said = { ok: s.names ? true : got === undefined ? null : got }; }
    catch (e) { if (!(e instanceof Refused)) throw e; said = { no: e.message }; }
  }
  const x = game.s, mine = Object.fromEntries(Object.entries(names).filter(([, v]) => x.mine[v]).map(([k, v]) => { const r = x.mine[v]; return [k, [r.qty, r.gold, game.arrived(r)]]; }));
  const bag = Object.fromEntries(Object.entries(x.bag).sort()), gear = Object.keys(bag).filter(i => data.gear[split(i)[0]]).sort();
  const views = { steps: Object.fromEntries(gear.map(i => [i, seen(() => game.step(i))])), threads: gear.map(i => game.threads(i)), dearest: gear.map(i => game.dearest(i)), holds: x.city ? Object.values(data.recipes).slice(0, 40).map(r => game.hold(r)) : null };
  out.push(JSON.stringify({ said, left: draws.length, state: { gold: x.gold, bag, made: x.made, open: x.open, works: game.left(), fame: x.fame, firsts: Object.keys(x.firsts).filter(f => x.firsts[f][0] === "moi").sort(), esteem: x.esteem, swaps: x.city ? game.swaps(x.city) : null,
    known: Object.keys(x.known).sort(), tries: game.triesLeft(), notes: x.notes, people: x.people, hung: x.hung, fee: game.feeBps(), sold: game.sold(), views, board: Object.fromEntries(Object.values(x.orders).map(r => [r.id, [r.qty, game.why(r)]])), mine } }));
}
process.stdout.write("[" + out + "]");
"""

GUIDE = r"""
const { Monde } = require(process.argv[1] + "/monde.js");
const { data, places } = JSON.parse(require("fs").readFileSync(0, "utf8"));
const out = [];
for (const kind of Object.keys(places.classes)) for (const seed of [1, 2, 3]) {
  let m = new Monde(data, places), n = 0, todo; m.v.seed = seed; m.begin(kind);
  const tabs = new Set(), lent = m.v.main;
  while (n < 200 && (todo = m.next())) {
    if (!todo.act) throw Error("un conseil sans geste : " + todo.text);
    tabs.add(todo.tab); m.run(...todo.act); n++;
    if (m.a.s.gold < 0 || Object.values(m.a.s.bag).some(k => !(k > 0))) throw Error("compte impossible après : " + todo.text);
    if (n % 7 === 0) { const was = JSON.stringify(m.save()); m = new Monde(data, places, JSON.parse(was)); if (JSON.stringify(m.save()) !== was) throw Error("une partie rechargée a changé"); }
  }
  out.push({ kind, seed, lent, main: m.v.main, gestes: n, heures: m.a.s.now, tabs: [...tabs] });
}
process.stdout.write(JSON.stringify(out));
"""

SCREENS = r"""
const { Ecran } = require(process.argv[1] + "/ecran.js"), { Monde } = require(process.argv[1] + "/monde.js");
const { data, places, signs } = JSON.parse(require("fs").readFileSync(0, "utf8"));
const images = { small: { wide: 12, rows: 9, side: 128, at: { tide_bath: [128, 0] } }, signs: { wide: 5, rows: 5, side: 96, at: Object.fromEntries(signs.map((n, i) => [n, [i % 5 * 96, 0]])) } };
const bad = [], used = new Set(), mute = { play() {}, hush() {} }, plain = s => s.replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
const ends = {};
let drawn = 0;
function look(where, html) {
  drawn++;
  const open = [], words = html.replace(/<[^>]*>/g, " ");
  const hole = /undefined|NaN|\[object|\bnull\b|Infinity|\$\{/.exec(html.replace(/data-a='[^']*'/g, "")); if (hole) bad.push([where, html.slice(Math.max(0, hole.index - 60), hole.index + 40)]);
  if (/ {2}[a-zà-ÿ]|\.\.(?!\.)|,\s*[,.]/.test(words.replace(/\s*\n\s*/g, "\n").replace(/(?<=\s) +/g, ""))) bad.push([where, "ponctuation : " + words.slice(0, 200)]);
  const slip = /(?<![\p{L}’-])(?:de|le|la|que|se|ne|je|te|me) (?=[aeiouyàâäéèêëîïôöùûüœ](?!nz))|(?<![\d,\u202f])1 t’\S*ent(?!\p{L})|pièce (?:peu )?commun(?!\p{L})/iu.exec(words); if (slip) bad.push([where, "français : " + words.slice(Math.max(0, slip.index - 40), slip.index + 60)]);
  for (const [, close, tag, rest] of html.matchAll(/<(\/?)([a-z][a-z0-9]*)([^>]*)>/g)) {
    if (["img", "input", "br"].includes(tag)) continue;
    if (!close) open.push(tag); else if (open.pop() !== tag) { bad.push([where, "balise " + tag + " mal fermée"]); break; }
  }
  if (open.length) bad.push([where, "balises ouvertes : " + open]);
  for (const [, name, args] of html.matchAll(/data-do="([a-z]+)" data-a='([^']*)'/g)) {
    const a = JSON.parse(plain(args)); used.add(name);
    if (typeof Ecran.prototype["on_" + name] !== "function") bad.push([where, "geste inconnu : " + name]);
    if (name === "ouvre" && typeof Ecran.prototype["f_" + a[0]] !== "function") bad.push([where, "feuille inconnue : " + a[0]]);
    if (name === "onglet" && typeof Ecran.prototype[a[0]] !== "function") bad.push([where, "onglet inconnu : " + a[0]]);
  }
}
function all(page, sheets) {
  page.need = page.begun ? page.wanted() : new Set();
  for (const tab of ["trempe", "etabli", "halles", "commandes", "chasse"]) { page.ui.tab = tab; look(tab, page[tab]()); look("suite", page.suite()); }
  for (const [name, ...args] of sheets) { page.ui.order = null; look(name + " " + args, page["f_" + name](...args)); }
}
const kinds = Object.keys(places.classes);
for (const kind of kinds) {
  const m = new Monde(data, places), page = Object.create(Ecran.prototype); m.v.seed = 4;
  Object.assign(page, { f: { rules: data, places, images }, d: data, p: places, m, a: m.a, sons: mute, ui: { tab: "trempe", trade: "alchemy", kind, times: 1, sure: null, guess: [], last: null, most: 8 } });
  look("debut", page.debut()); m.begin(kind);
  const sheets = [["voyage"], ["sac"], ["procede"], ["encore"], ["apropos"], ["commande"], ["commande", "c:jorne"], ["commande", null, "noon_wax"]];
  for (let n = 0, todo; n < 200 && (todo = m.next()); n++) {
    if (todo.act[0] === "craft") sheets[8] = ["recette", todo.act[1]];
    page.ui.trade = ["alchemy", "forge", "woodwork", "cooking"][n % 4]; page.ui.sure = m.spare()[0];
    const got = m.run(...todo.act); page.ui.last = todo.act[0] === "fight" ? { id: todo.act[1], gold: got.gold, beasts: got.beasts, gear: "" } : null;
    all(page, [...sheets, ...Object.keys(m.a.s.bag).slice(n % 5, n % 5 + 3).map(i => ["objet", i])]);
  }
  if (kind !== kinds[0]) continue;
  for (const i of Object.keys(data.items)) { look("objet " + i, page.f_objet(i)); if (data.gear[i]) look("objet trempé " + i, page.f_objet(i + "_t2")); }
  for (const r of Object.keys(data.recipes)) { look("recette " + r, page.f_recette(r)); }
  for (const [rarity, most] of Object.entries(data.equipment.temper.max_tier)) {                           // une pièce de chaque rareté, choisie nue, puis cousue jusqu'au bout
    const base = Object.keys(data.gear).find(i => data.items[i].rarity === rarity && !data.starters.includes(i)), was = m.v.main;
    for (let tier = 0; tier <= most; tier++) { m.v.main = tier ? base + "_t" + tier : base; m.a.put(m.v.main, 1); page.need = page.wanted(); look("trempe " + m.v.main, page.trempe()); look("suite " + m.v.main, page.suite()); m.a.put(m.v.main, -1); }
    ends[rarity] = /<p>([^<]*)</.exec(page.suite())[1]; m.v.main = was;
  }
  m.a.s.made = { forge: 500, woodwork: 500, alchemy: 500, cooking: 500 }; m.a.s.gold = 9999;
  for (const [city, p] of Object.keys(data.cities).map(c => [c, m.a.lostIn(c)])) {                         // chaque ville, chaque métier à l'ouvrage, puis les notes d'un procédé
    m.a.s.now += 24; m.a.s.city = city; for (const i of p.among) m.a.put(i, 9); page.ui.guess = p.among.slice(0, 4); m.a.do("lost.try", p.id, p.among.slice(0, 4)); m.a.s.esteem[city] = 400;
    const r = Object.values(data.recipes).find(r => data.crafts.work.cities[city] === r.profession || city === "city_aumelin"); for (const x of r.inputs) m.a.put(x.item_id, x.qty);
    m.a.do("work.start", r.id, 1); all(page, sheets);
    for (const act of ["shape", "polish", "sign", "rest", "shape", "polish", "shape", "polish", "rest", "shape", "polish", "shape", "polish"]) { const got = m.a.do("work.play", act); if (got.done) { page.ui.made = got; all(page, []); page.ui.made = null; break; } look("ouvrage", page.etabli()); }
  }
  m.a.s.people = 90; m.a.s.hung = m.a.s.city; m.a.do("order.seek", "noon_wax", 2, 20, "c:tamaris"); m.a.do("order.seek", "ore_fragment", 3, 9, null); all(page, sheets);
  for (const oid of Object.keys(m.a.s.mine)) m.a.arrive(oid, 1); all(page, []); m.a.s.now += 24 * 9; all(page, []);
}
const never = Object.getOwnPropertyNames(Ecran.prototype).filter(k => k.startsWith("on_")).map(k => k.slice(3)).filter(k => !used.has(k) && !["passer", "son"].includes(k)).sort();
process.stdout.write(JSON.stringify({ bad, drawn, never, ends }));
"""


KEPT = r"""
/* Une partie gardée par une page plus ancienne, ou abîmée : on la reprend si l'on peut, on repart à neuf sinon, et la page s'ouvre toujours. */
const { Ecran } = require(process.argv[1] + "/ecran.js"), { Monde } = require(process.argv[1] + "/monde.js");
const { data, places, signs } = JSON.parse(require("fs").readFileSync(0, "utf8")), copy = x => JSON.parse(JSON.stringify(x));
const images = { small: { wide: 12, rows: 9, side: 128, at: {} }, signs: { wide: 5, rows: 5, side: 96, at: Object.fromEntries(signs.map((n, i) => [n, [i % 5 * 96, 0]])) } };
let told = 0; console.error = () => told++;
const open = saved => { const page = Object.create(Ecran.prototype); told = 0; Object.assign(page, { f: { rules: data, places, images }, d: data, p: places, ui: { tab: "trempe", trade: "alchemy", kind: "blade", times: 1, sure: null, guess: [], last: null, most: 8 } }); page.load(saved); return page; };
const first = new Monde(data, places); first.v.seed = 11; first.begin("bow");
for (let n = 0; n < 25; n++) first.run(...first.next().act);
first.a.do("order.seek", "noon_wax", 1, 20, null);
const good = { ...copy(first.save()), ui: { tab: "halles", trade: "forge", kind: "bow", most: 9, quiet: true } }, out = {};
const say = (name, saved) => { const page = open(saved), m = page.m; let n = 0, todo; const begun = page.begun, kept = m.v.seed === 11, ui = { ...page.ui }, mine = Object.keys(m.a.s.mine).length, bag = Object.keys(m.a.s.bag).filter(i => !m.a.item(i));
  if (!begun) m.begin("blade"); while (n < 200 && (todo = m.next())) { m.run(...todo.act); n++; } out[name] = { kept, begun, told, tab: ui.tab, trade: ui.trade, most: ui.most, quiet: ui.quiet === true, mine, bag, ends: m.v.main.endsWith("_t5") }; };
const with_ = f => { const x = copy(good); f(x); return x; };
say("la même", good);
say("sans les champs récents", with_(x => { for (const k of ["met", "people", "hung", "sales", "traded", "notes", "tries"]) delete x.s[k]; delete x.v.filled; delete x.v.news; }));
say("objets, recettes et villes disparus", with_(x => { Object.assign(x.s.bag, { objet_disparu: 3, last_name_t9: 1 }); x.s.open = { recipe: "r_disparue" }; for (const [k, r] of Object.entries({ a: { item: "objet_disparu" }, b: { recipe: "r_disparue" }, c: { item: "noon_wax", city: "city_disparue" } })) x.s.mine[k] = { ...Object.values(x.s.mine)[0], recipe: null, ...r }; }));
say("un écran disparu", with_(x => { x.ui = { tab: "disparu", trade: "couture", kind: "lance", most: null, quiet: "oui" }; }));
say("une arme disparue", with_(x => { x.v.main = "arme_disparue"; x.s.bag = {}; }));
say("une arme disparue, une autre au sac", with_(x => { x.v.main = "arme_disparue"; delete x.s.bag[good.v.main]; x.s.bag[Object.keys(data.gear).find(i => data.items[i].rarity === "legendary")] = 1; }));
say("des comptes illisibles", with_(x => { x.s.bag = 3; }));
say("une liste à la place du sac", with_(x => { x.s.bag = []; }));
for (const [name, saved] of Object.entries({ rien: null, "une autre page": { k: 2, v: good.v, s: good.s }, vide: { k: 1 }, "des trous": { k: 1, v: null, s: null, ui: null }, "n'importe quoi": { k: 1, v: { main: 7, seed: 11 }, s: { bag: 3, mine: "x", orders: 1 }, ui: 4 } })) say(name, saved);
process.stdout.write(JSON.stringify(out));
"""

SCENE = r"""
/* La scène, jouée sans navigateur : un canevas qui refuse ce qu'un vrai refuserait, et une horloge que l'essai avance. */
const { data, places, signs, lent } = JSON.parse(require("fs").readFileSync(0, "utf8")), source = require("fs").readFileSync(process.argv[1] + "/scene.js", "utf8");
let seed = 7, loaded = true, wide = 390, high = 300, breaks = 0, painted = 0, frame = null, glance = null, calm = false;
Math.random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
const bad = new Set(), note = (...x) => { if (bad.size < 20) bad.add(x.join(" ")); }, number = x => typeof x === "number" && Number.isFinite(x);
const color = c => typeof c === "object" && c !== null || /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.test(c) || (/^rgba?\(([^)]*)\)$/.exec(c) || ["", ""])[1].split(",").filter(x => x.trim() && Number.isFinite(+x)).length >= 3;
const shade = () => ({ addColorStop(at, c) { if (!(at >= 0 && at <= 1) || !color(c)) note("dégradé", at, c); } });
function context(c) {
  const fresh = () => ({ globalAlpha: 1, globalCompositeOperation: "source-over", fillStyle: "#000", strokeStyle: "#000", lineWidth: 1, shadowBlur: 0, shadowOffsetY: 0, shadowColor: "#000", font: "", textAlign: "", textBaseline: "", lineCap: "", lineJoin: "" });
  const own = { now: fresh(), pile: [], masks: 0 };
  const calls = {
    save() { own.pile.push([{ ...own.now }, own.masks]); }, restore() { if (!own.pile.length) return note("restore de trop"); [own.now, own.masks] = own.pile.pop(); }, clip() { own.masks++; }, setLineDash() {},
    createRadialGradient(...a) { if (!a.every(number) || a[2] < 0 || a[5] < 0) note("rond", a); return shade(); }, createLinearGradient(...a) { if (!a.every(number)) note("ligne", a); return shade(); },
    arc(x, y, r, ...a) { if (![x, y, r, a[0], a[1]].every(number) || r < 0) note("arc", x, y, r); }, ellipse(x, y, a, b, ...k) { if (![x, y, a, b, k[0], k[1], k[2]].every(number) || a < 0 || b < 0) note("ellipse", x, y, a, b); },
    drawImage(im, ...a) { if (!im || !(im.width > 0) || !a.every(number)) note("image", im && im.width, a); painted++; }, fillText(text, ...a) { if (typeof text !== "string" || !a.every(number)) note("texte", text, a); },
    fillRect(...a) { if (breaks > 0 && c.main) { breaks--; throw Error("le dessin casse"); } if (!a.every(number)) note("fillRect", a); painted++; },
  };
  for (const k of ["beginPath", "closePath", "fill", "stroke", "moveTo", "lineTo", "quadraticCurveTo", "bezierCurveTo", "rect", "roundRect", "clearRect", "translate", "rotate", "scale", "setTransform"]) calls[k] = (...a) => { if (!a.every(number)) note(k, a); };
  return new Proxy(own, { get: (_, k) => k in own ? own[k] : k in calls ? calls[k] : k in own.now ? own.now[k] : note("inconnu", String(k)),
    set(_, k, v) { if (k === "reset") { own.now = fresh(); own.pile = []; own.masks = 0; return true; } if (!(k in own.now)) note("inconnu", String(k)); if (/Style$/.test(k) && !color(v) || k === "globalAlpha" && !(v >= 0 && v <= 1) || k === "lineWidth" && !(v > 0) || k === "shadowBlur" && !(v >= 0)) note(k, v); own.now[k] = v; return true; } });
}
function canvas(main) { const size = { width: 300, height: 150 }, c = { main, get clientWidth() { return wide; }, get clientHeight() { return high; }, getContext() { return c.brush ||= context(c); } }; for (const k of ["width", "height"]) Object.defineProperty(c, k, { get: () => size[k], set(v) { if (!(v >= 0)) note(k, v); size[k] = Math.floor(v); c.getContext().reset = true; } }); return c; }
class Image { get complete() { return loaded; } get naturalWidth() { return loaded ? 1600 : 0; } get width() { return 1600; } }
const make = new Function("document", "window", "matchMedia", "ResizeObserver", "IntersectionObserver", "Image", "requestAnimationFrame", source + "\nreturn { Scene, TEMPERS, SEW };");
const { Scene, TEMPERS, SEW } = make({ createElement: () => canvas(false) }, { devicePixelRatio: 2 }, () => ({ matches: calm }), class { observe() {} }, class { constructor(f) { glance = on => f([{ isIntersecting: on }]); } observe() {} }, Image, f => { frame = f; });
const at = n => Object.fromEntries(n.map((k, i) => [k, [i % 12 * 128, 0]]));
const facts = { big: Object.fromEntries(lent.map(i => [i, [i, 0, 0, 512]])), small: { at: at(["noon_wax", "tide_bath", "ore_fragment"]), side: 128 }, signs: { at: at(signs), side: 96 }, lamps: Object.fromEntries(Object.keys(data.cities).map(c => [c, [[.4, .5], [.6, .55], [.3, .7]]])), seams: Object.fromEntries(lent.map((i, n) => [i, [[.2, .85, .02], [.35, .6 - .03 * n, .05], [.8, .15, .03]]])) };
let logs = 0; console.error = e => { logs++; if (!/le dessin casse/.test(e.message)) note("erreur", e.stack); };
const stage = () => new Scene(canvas(true), facts, () => "Epee"), tidy = (s, where) => { const g = s.g; if (g.pile.length || g.masks) note("canevas laissé ouvert", where, g.pile.length, g.masks); };
let frames = 0;
const run = (s, seconds, dt = 1 / 30, where = "") => { for (let t = 0; t < seconds; t += dt) { s.tick(dt); frames++; tidy(s, where); } };
/* Joue une scène attendue jusqu'à son dernier mot. Rend le temps qu'elle a pris. */
async function until(s, scene, most, where, dt = 1 / 30) { let over = false, t = 0; scene.then(() => { over = true; }); await null; while (!over && t < most) { s.tick(dt); frames++; tidy(s, where); t += dt; await null; await null; await null; } if (!over) note("sans fin", where); return t; }
const job = (trade, mood) => ({ trade, mood, item: "noon_wax", form: 9, care: 4, need: 18, hold: 5, most: 9, ghost: { form: 14, care: 6 }, marks: [[8, "belle"], [14, "fine"], [19, "chef-d’œuvre"]] });
(async () => {
  for (const [w, h, ready] of [[390, 300, true], [1440, 430, true], [320, 210, false]]) {
    [wide, high, loaded] = [w, h, ready]; const s = stage();
    for (const city of Object.keys(data.cities)) { const took = await until(s, s.go(city, 21), 3, "route " + city); if (s.city !== city || took < 1.4) note("route", city, took); for (const hour of [1, 5, 8, 12, 18, 20, 23]) { s.at(city, hour); run(s, .6, 1 / 20, city); } }
    for (const gear of lent) {
      s.wear(gear, 0, 5); s.show("arme"); run(s, .5, 1 / 30, gear);
      for (let tier = 1; tier <= 5; tier++) { const took = await until(s, s.temper(tier), 9, gear + " " + tier, tier % 2 ? 1 / 30 : .05); if (s.gear.tiers !== tier || s.dark || Math.abs(took - TEMPERS[tier].length - SEW) > .2) note("trempe", gear, tier, took, s.dark); run(s, 2, 1 / 30, "repos " + tier); s.feel(); }
    }
    s.wear("arme_sans_couture", 2, 3); run(s, .5); await until(s, s.temper(3), 9, "arme sans couture");
    for (const trade of ["forge", "woodwork", "alchemy", "cooking"]) for (const [k, mood] of ["calm", "supple", "bright", "sulky"].entries()) {
      s.work(job(trade, mood)); run(s, .4, 1 / 30, trade + mood); s.gesture(["shape", "polish", "sign", "rest"][k]); run(s, 1.2, 1 / 30, trade + mood);
      const took = await until(s, s.reveal(k, "belle"), 4, "fin " + trade); if (took < 2) note("fin trop courte", trade, took); run(s, 1, 1 / 30, "après " + trade);
    }
    for (const n of [1, 6, 14]) { s.loot(Array.from({ length: n }, (_, i) => ({ id: i % 3 ? "noon_wax" : lent[i % 5], n: 1 + i, rarity: ["common", "uncommon", "rare", "epic", "legendary", "mythic"][i % 6] })), 120); run(s, 4, 1 / 30, "butin " + n); }
  }
  [wide, high, loaded] = [390, 300, true];
  const whole = frames, skipped = [], saved = [];
  for (const [name, scene, ok] of [["route", s => s.go("city_cindre", 9), s => s.city === "city_cindre"], ["trempe", s => s.temper(4), s => s.gear.tiers === 4 && !s.dark], ["ouvrage", s => { s.work(job("forge", "calm")); return s.reveal(3, "belle"); }, () => true]]) {
    const one = stage(); one.wear(lent[0], 3, 5); let end = scene(one); run(one, .7); one.skip(); skipped.push([name, await until(one, end, 1, "passer " + name), ok(one)]);      // « Passer » finit la scène tout de suite
    const two = stage(); two.wear(lent[0], 3, 5); end = scene(two); run(two, .7); breaks = 1; logs = 0; saved.push([name, await until(two, end, 1, "panne " + name), ok(two), logs]); run(two, 1, 1 / 30, "après la panne");      // un dessin qui casse aussi
  }
  const s = stage(), turn = n => { for (let i = 0; i < n; i++) { ms += 16; frame(ms); } }; let ms = 0; s.wear(lent[1], 1, 5); s.show("arme"); s.start(); turn(20);
  const still = []; glance(false); painted = 0; turn(20); still.push(painted);                                                  // hors de l'écran, rien ne se dessine
  let over = false; s.temper(2).then(() => { over = true; }); turn(Math.ceil((TEMPERS[2].length + SEW) / .016) + 5); await null; await null; still.push(over); painted = 0; turn(20); still.push(painted);      // mais une scène attendue va au bout
  over = false; s.work(job("alchemy", "supple")); s.reveal(1, "belle").then(() => { over = true; }); turn(150); await null; await null; still.push(over); painted = 0; turn(20); still.push(painted);
  calm = true; const quiet = stage(); quiet.wear(lent[0], 1, 5); const before = frames; await Promise.all([quiet.go("city_aumelin", 7), quiet.temper(2)]); quiet.work(job("cooking", "bright")); await quiet.reveal(2, "fine"); run(quiet, .5);
  process.stdout.write(JSON.stringify({ bad: [...bad], whole, skipped, saved, still, quiet: [quiet.city, quiet.gear.tiers, quiet.t] }));
})();
"""


class Played:
    """Une partie jouée par le serveur de référence, notée pas à pas."""

    def __init__(self, seed, grid=0):
        """`grid` : des tirages arrondis à 1/grid : à 10, ils tombent souvent pile entre deux humeurs."""
        self.rng, self.g, self.steps, self.want = Random(seed), Game(RULES, seed=seed), [], []
        self.w, self.n, self.mine, self.done, self.edges = self.g.world, 0, {}, Counter(), Counter()
        self.w.fact = lambda who, kind, what: None     # l'expérience se joue ailleurs : cette page n'a que l'établi, et son niveau ne bouge pas tout seul
        draw = self.w.rng.next
        self.draws = []
        self.w.rng.next = lambda: self.draws.append(int(draw() * grid) / grid if grid else draw()) or self.draws[-1]
        self.w.levels.update({ME: 20, **CLIENTS})
        self.home = False                          # son propre établi, posé chez lui dans chaque ville
        self.g.estates.furnished = lambda who, here, item: who == ME and item == "craft_bench" and self.home
        for who in CLIENTS:
            self.g.truces.enter(who, "orea_quay")
            self.w.grant(who, 10 ** 6, [(i, 400) for i, r in RULES.items.items() if r["category"] != "quest" and i != RULES.rarities["tide"]["item_id"]])
            self.g.workshop.made.update({(who, t): 500 for t in ("forge", "woodwork", "alchemy", "cooking")})
        self.move("city_orea")
        self.grant(900, {})
        self.do(None)

    def note(self, **step):
        self.steps.append(step)

    def move(self, city):
        self.city = city
        self.g.truces.enter(ME, ZONES[city], confirmed=True)
        self.note(set={"city": city})
        self.want.append(None)

    def grant(self, gold, items):
        self.w.grant(ME, gold, list(items.items()))
        self.note(set={"gold": self.w.gold[ME]}, give=items)
        self.want.append(None)

    def advance(self, hours):
        self.w.advance(hours)
        self.note(set={"now": self.w.now}, stalls={c: list(self.g.stalls.today(c)) for c in RULES.crafts["stalls"]["cities"]})
        self.want.append(None)

    def until(self, at):
        """Jusqu'à cette heure exacte."""
        if at > self.w.now:
            self.advance(at - self.w.now)

    def purse(self, gold):
        """La bourse ramenée à ce montant exact."""
        more = gold - self.w.gold[ME]
        self.w.apply(self.w.pay, *((None, ME) if more > 0 else (ME, None)), abs(more), "grant")
        self.note(set={"gold": gold})
        self.want.append(None)

    def settle(self, bench, together):
        """Chez soi avec son établi, et quelqu'un du groupe qui attend à Aumelin."""
        self.home = bench
        self.g.truces.enter("c:compagne", "aumelin", confirmed=True)
        for who in (ME, "c:compagne"):
            self.g.truces.party_of.update({who: "duo"}) if together else self.g.truces.party_of.pop(who, None)
        self.note(set={"bench": bench, "together": together})
        self.want.append(None)

    def level(self, n):
        self.w.levels[ME] = n
        self.note(set={"level": n})
        self.want.append(None)

    def trades(self, levels):
        made = {t: 5 * (n - 1) ** 2 for t, n in levels.items()}
        self.g.workshop.made.update({(ME, t): n for t, n in made.items()})
        self.note(set={"made": {k[1]: n for k, n in self.g.workshop.made.items() if k[0] == ME}})
        self.want.append(None)

    def known_here(self, esteem, found):
        """Une habitude prise aux comptoirs, et des procédés déjà retrouvés par quelqu'un d'autre : {procédé: heure}."""
        self.g.stalls.esteem.update({(ME, city): n for city, n in esteem.items()})
        self.g.workshop.firsts.update({"lost:" + p: ("c:client1", at) for p, at in found.items()})
        self.note(set={"esteem": esteem, "firsts": {"lost:" + p: ["Ondine", at] for p, at in found.items()}})
        self.want.append(None)

    def post(self, who, command, *args):
        """Quelqu'un d'autre passe commande : pour tous, pour soi, ou pour une autre personne. À la sixième, sa plus vieille s'en va."""
        mine = self.g.orders.mine.get(who, ())
        if len(mine) == RULES.crafts["orders"]["open_max"]:
            self.ask(who, "order.cancel", mine[0], 4)
            self.note(gone=mine[0])
            self.want.append(None)
        try:
            oid = self.ask(who, command, *args)
        except Refused:
            return None
        row = self.g.orders.open[oid]
        self.note(post={**{k: row[k] for k in ("item", "recipe", "qty", "price", "city", "until", "alone") if k in row}, "id": oid, "owner": who, "level": CLIENTS[who], "yours": row.get("to") == ME})
        self.want.append(None)
        return oid

    def ask(self, who, command, *args):
        self.n += 1
        return self.g.do("%d:e%d" % (self.w.now // 24, self.n), who, command, *args)

    def deliver(self):
        """Quelqu'un livre une commande du joueur : un fait du monde pour la page."""
        names = [k for k, oid in self.mine.items() if oid in self.g.orders.open and self.g.orders.open[oid]["qty"]]
        if names:
            k = self.rng.choice(names)
            row = self.g.orders.open[self.mine[k]]
            try:
                self.g.truces.enter("c:client7", ZONES[row["city"]])
                self.ask("c:client7", "order.fill", self.mine[k], 1, row["price"])
            except Refused:
                return
            self.note(arrive=[k, 1])
            self.want.append(None)

    def do(self, command, *args):
        self.draws.clear()
        said, step = None, {}
        if command:
            step = {"command": command, "args": list(args)}
            args = [self.mine.get(a["mine"], a["mine"]) if type(a) is dict else a for a in args]
            try:
                got = self.ask(ME, command, *args)
                if command in ("order.seek", "order.make"):
                    step["names"] = "o%d" % len(self.steps)
                    self.mine[step["names"]], got = got, True
                elif isinstance(got, dict):
                    got = {k: v for k, v in got.items() if k != "id"}
                said = {"ok": got}
            except Refused as no:
                said = {"no": str(no)}
            self.done[command, "ok" in said] += 1
        self.note(**step, draws=list(self.draws))
        self.want.append({"said": said, "left": 0, "state": self.state()})

    def state(self):
        g, w = self.g, self.w
        mine = lambda table: {k[1]: v for k, v in table.items() if k[0] == ME}
        row = g.careful.open.get(ME)
        gear = sorted(i for (who, i), n in w.items.items() if who == ME and n and temper.split(i)[0] in g.forge.gear)
        views = {"steps": {i: self.seen(g.forge.step, ME, i) for i in gear}, "threads": [g.forge.threads(i) for i in gear], "dearest": [g.orders.dearest(i) for i in gear], "holds": self.city and [g.careful.hold(ME, r) for r in list(RULES.recipes.values())[:40]]}
        return json.loads(json.dumps({
            "gold": w.gold[ME], "bag": dict(sorted((i, n) for (who, i), n in w.items.items() if who == ME and n)), "made": mine(g.workshop.made), "open": row and {k: v for k, v in row.items() if k != "id"}, "works": g.careful.left(ME),
            "fame": mine(g.careful.fame), "firsts": sorted(f for f, (who, _) in g.workshop.firsts.items() if who == ME), "esteem": mine(g.stalls.esteem), "swaps": self.city and g.stalls.left(ME, self.city),
            "known": sorted(mine(g.lost.known)), "tries": g.lost.left(ME), "notes": mine(g.lost.notes), "people": g.signs.people.get(ME, 0), "hung": g.signs.hung.get(ME), "fee": g.market.fee_bps(ME), "sold": g.market.sales(ME), "views": views,
            "board": {oid: [r["qty"], self.why(r)] for oid, r in g.orders.open.items() if r["owner"] != ME}, "mine": {k: [r["qty"], w.gold["m:" + oid], w.count("m:" + oid, self.out(r))] for k, oid in self.mine.items() if (r := g.orders.open.get(oid))}}))

    def why(self, row):
        return self.seen(self.g.orders._allowed, ME, row) or ""

    @staticmethod
    def seen(view, *args):
        """Ce qu'une vue montre, ou la raison qu'elle donne."""
        try:
            return view(*args)
        except Refused as no:
            return str(no)

    @staticmethod
    def out(row):
        return row["item"] if "item" in row else RULES.recipes[row["recipe"]]["output_item"]


class EtabliTest(unittest.TestCase):
    """Sans Node, rien à comparer : la CI l'a toujours."""

    def node(self, script, **read):
        run = subprocess.run([shutil.which("node"), "-e", script, str(JS)], input=json.dumps({"data": rules_for_js(RULES), **read}), capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        return json.loads(run.stdout)

    def replay(self, game):
        answers = {p: game.g.lost._answer(p) for p in game.g.lost.rows}
        for n, (got, want) in enumerate(zip(self.node(REPLAY, steps=game.steps, answers=answers), game.want, strict=True)):
            if want is not None:
                self.assertEqual(got, want, "pas %d : %s" % (n, {k: v for k, v in game.steps[n].items() if k != "stalls"}))

    def random_game(self, seed, steps):
        p, rng, c = Played(seed), Random(seed + 1000), RULES.crafts
        p.advance(24 * c["lost"]["teach_after_days"] + .5)
        goods = sorted({i["item_id"] for r in RULES.recipes.values() for i in r["inputs"]} | {i for v in c["stalls"]["cities"].values() for x in (*v["offers"], *v["requests"]) for i in x["ask"]} | {b["item"] for b in c["temper"]["beats"]} | {t["component"] for t in c["temper"]["tiers"]})
        gear = [e["id"] for e in RULES.equipment["records"] if e["id"] in RULES.items]
        easy = [r["id"] for r in RULES.recipes.values() if r["min_skill"] <= 3]
        p.grant(4000, {i: 60 for i in goods if i != RULES.rarities["tide"]["item_id"]} | {"loose_thread": 90} | {i: 2 for i in gear})
        p.trades({"forge": 4, "woodwork": 3, "alchemy": 3, "cooking": 5})
        found = list(p.g.lost.rows)
        p.known_here({"city_orea": 400, "city_ostrelle": 160, "city_cindre": 399, "city_aumelin": 410}, {found[0]: 0, found[2]: 0, found[3]: p.w.now - 1})
        for step in range(steps):
            x = rng.random()
            if x < .05:
                p.advance(rng.choice((.5, 3, 9, 24, 60)))
            elif x < .09:
                p.move(rng.choice([*c["stalls"]["cities"], *c["stalls"]["cities"], None]))
            elif x < .14:
                who = rng.choice(list(CLIENTS))
                p.g.truces.enter(who, ZONES[rng.choice([k for k in ZONES if k])])
                item = rng.choice([t["component"] for t in c["temper"]["tiers"]] + ["heal_draught", "ore_fragment", "phoenix_saber_t1", "last_name"])
                if rng.random() < .6:
                    p.post(who, "order.seek", item, rng.choice((1, 3)), min(p.g.orders.dearest(item), rng.choice((5, 20, 260))), rng.choice((None, None, ME, "c:client1")))
                else:
                    r = RULES.recipes[rng.choice(easy)]
                    p.post(who, "order.make", r["id"], 1, min(20, p.g.orders.dearest_craft(r)), rng.choice((None, None, ME, "c:client1")))
            elif x < .17:
                p.deliver()
            elif x < .2:
                p.grant(rng.choice((0, 50, 400)), {rng.choice(goods[:-1]): 9, "loose_thread": 5, rng.choice(gear): 1})
            else:
                self.brink(rng, p, goods, gear, easy) if x < .45 else p.do(*self.demand(rng, p, goods, gear, easy))
        return p

    def brink(self, rng, p, goods, gear, easy):
        """Une demande posée juste au bord d'une règle, d'un côté ou de l'autre : c'est là que deux copies se séparent."""
        g, w, off, kind = p.g, p.w, rng.choice((0, 1)), rng.choice(("quantity", "unknown", "dearest", "purse", "hour", "level", "again", "pair", "deliver"))
        at, r, client = p.city or "city_orea", RULES.recipes[rng.choice(easy)], rng.choice(("c:client3", "c:client4"))
        pid = next(q for q, row in g.lost.rows.items() if row["city"] == at)
        among, some, calls = g.lost.rows[pid]["among"], rng.choice([*goods, *gear, *RARE]), list(g.orders.mine.get(ME, ()))
        if kind in ("dearest", "purse") and len(calls) == RULES.crafts["orders"]["open_max"]:
            p.do("order.cancel", {"mine": next(k for k, oid in p.mine.items() if oid in calls)}, 4)      # une place pour la commande à venir
        if kind == "quantity":
            n = rng.choice((0, -1, 11, 51, 100, 201, 10 ** 9))
            ask = rng.choice((("craft.make", r["id"], n), ("work.start", r["id"], n), ("forge.undo", rng.choice(gear), n), ("stall.swap", rng.choice(list(g.stalls.today(at))), n), ("order.seek", some, n, 5, None),
                              ("order.seek", some, 1, n, None), ("order.make", r["id"], n, 1, None), ("order.make", r["id"], 1, n, None), ("order.fill", next(iter(g.orders.open), "rien"), n, 5, 4)))
        elif kind == "unknown":
            odd = rng.choice(("rien", "ore_fragment", "ore_fragment_t1", "tide_axe_t5", "skin_pearl_lamp", "r_skin_pearl_lamp"))
            ask = rng.choice((("forge.temper", odd, 1), ("forge.undo", odd, 1), ("craft.make", odd, 1), ("work.start", odd, 1), ("order.make", odd, 1, 1, None), ("order.seek", odd, 1, 1, None), ("stall.swap", odd, 1), ("stall.gift", odd), ("lost.learn", odd, 80),
                              ("lost.try", odd, among[:4]), ("lost.try", pid, [*among[:3], among[0]]), ("lost.try", pid, among[:3]), ("lost.try", pid, among[:5]), ("lost.try", pid, [*among[:3], "heal_draught"]), ("order.fill", odd, 1, 1, 4), ("order.take", odd, 4)))
        elif kind == "dearest":
            most = g.orders.dearest(some) if off or rng.random() < .7 else g.orders.dearest_craft(r)
            ask = ("order.seek", some, 1, g.orders.dearest(some) + off, None) if rng.random() < .6 else ("order.make", r["id"], 1, g.orders.dearest_craft(r) + off, None)
            p.grant(0, {i["item_id"]: i["qty"] for i in r["inputs"]})
            p.purse(most + 20000)
        elif kind == "purse":
            item = rng.choice([i for (who, i), n in w.items.items() if who == ME and n and temper.split(i)[0] in g.forge.gear and temper.split(i)[1] < temper.most(g.forge.law, RULES.items[i])] or ["tide_axe"])
            step = g.forge.step(ME, item)
            p.grant(0, {**step["asks"], item: 1, **{i["item_id"]: i["qty"] * 3 for i in r["inputs"]}})
            cost, ask = rng.choice(((step["fee"], ("forge.temper", item, step["fee"])), (r["fee_gold"] * 3, ("craft.make", r["id"], 3)), (2 + r["fee_gold"], ("order.make", r["id"], 1, 1, None)), (11, ("order.seek", "ore_fragment", 2, 5, None)),
                                    (g.lost.rows[pid]["fee_gold"], ("lost.learn", pid, g.lost.rows[pid]["fee_gold"]))))
            if ask[0] == "forge.temper":
                p.move(step["city"])
            p.purse(max(0, cost - off))
        elif kind == "hour":
            hours = [24 * (w.now // 24 + 1), 168 * (w.now // 168 + 1)] + [x for row in g.orders.open.values() for x in (row["until"], row.get("alone", 0))] + [x[0] + 24 * 7 for rows in g.market.traded.values() for x in rows]
            p.until(rng.choice([h for h in hours if h > w.now]) - off / 2)
            ask = self.demand(rng, p, goods, gear, easy)
        elif kind == "level":
            r = RULES.recipes[rng.choice([x for x in easy if RULES.items[RULES.recipes[x]["output_item"]]["min_level"] > 1])]
            p.grant(50, {i["item_id"]: i["qty"] for i in r["inputs"]})
            p.level(RULES.items[r["output_item"]]["min_level"] - off)
            ask = (rng.choice(("craft.make", "work.start")), r["id"], 1)
        elif kind == "again":                                                                  # deux fois ce qui ne se fait qu'une fois, ou une par une
            wish = rng.choice([i for i, row in g.stalls.today(at).items() if "esteem" in row])
            p.grant(50, {i: n * 6 for i, n in g.stalls.today(at)[wish]["ask"].items()})
            p.do("stall.swap", wish, 2)
            ask = rng.choice((("stall.swap", wish, 1 + off), ("work.start", next(x for x in easy if RULES.items[RULES.recipes[x]["output_item"]]["stack_limit"] == 1), 2)))
        elif kind == "deliver":                                                                # tout ce qu'on demande, et une pièce de trop
            oid, row = rng.choice([(oid, x) for oid, x in g.orders.open.items() if x["owner"] != ME and not p.why(x)] or [("rien", {"item": "ore_fragment", "qty": 1, "price": 1})])
            p.grant(50, {row.get("item", "ore_fragment"): row["qty"] + 1})
            ask = ("order.fill", oid, row["qty"] + off, row["price"], 4)
        else:                                                                                  # ce que deux personnes peuvent se verser en une semaine, à une pièce d'or près
            rare = rng.choice(RARE)
            spent = sum(x[2] for x in g.market.between(g.market.pair(client, ME)))
            price = min(g.orders.dearest(rare), max(1, g.orders.dearest(rare) // 10 + RULES.economy["market_hold"]["pair_free_gold"] - spent + off))
            p.grant(50, {rare: 1})
            g.truces.enter(client, ZONES[at])
            ask = ("order.fill", p.post(client, "order.seek", rare, 1, price, None), 1, price, 4)
        p.do(*ask)
        p.edges[kind, "ok" in p.want[-1]["said"]] += 1
        p.level(20)
        p.purse(900)

    @staticmethod
    def demand(rng, p, goods, gear, easy):
        g, c, at = p.g, RULES.crafts, p.city or "city_orea"
        have = [i for (who, i), n in p.w.items.items() if who == ME and n and temper.split(i)[0] in g.forge.gear] or ["tide_axe"]
        if ME in g.careful.open and rng.random() < .7:
            return ("work.play", rng.choice(("shape", "shape", "polish", "polish", "rest", "sign", "rien"))) if rng.random() < .95 else ("work.finish",)
        command = rng.choice(COMMANDS)
        if command == "work.finish":
            return (command,)
        if command == "work.play":
            return command, "shape"
        if command == "forge.temper":
            item = rng.choice([i for i in have if temper.split(i)[1] < 5 and c["temper"]["tiers"][temper.split(i)[1]]["city"] == at] or have)
            try:
                return command, item, g.forge.step(ME, item)["fee"] + (rng.random() < .1)
            except Refused:
                return command, item, 1
        if command == "forge.undo":
            return command, rng.choice(have + ["ore_fragment"]), rng.choice((1, 1, 2))
        if command in ("craft.make", "work.start"):
            return command, rng.choice(easy + list(RULES.recipes)), rng.choice((1, 1, 2, 5))
        if command == "stall.swap":
            return command, rng.choice(list(g.stalls.today(at))), rng.choice((1, 1, 2, 3))
        if command == "stall.gift":
            return command, at
        if command == "lost.try":
            pid = rng.choice([p_ for p_, row in g.lost.rows.items() if row["city"] == at])
            return command, pid, rng.sample(g.lost.rows[pid]["among"], 4) if rng.random() < .8 else g.lost._answer(pid)
        if command == "lost.learn":
            pid = rng.choice(list(g.lost.rows))
            return command, pid, g.lost.rows[pid]["fee_gold"]
        if command == "order.seek":
            return command, rng.choice(goods + gear), rng.choice((1, 2, 4)), rng.choice((1, 8, 40, 9000)), rng.choice((None, None, "c:client7", "c:personne"))
        if command == "order.make":
            return command, rng.choice(easy), rng.choice((1, 2)), rng.choice((0, 3, 900)), rng.choice((None, "c:client7"))
        if command == "order.fill":
            rows = [(oid, r) for oid, r in g.orders.open.items() if r["owner"] != ME]
            oid, row = rng.choice(rows or [("rien", {"qty": 1, "price": 1})])
            return command, oid, min(max(1, row["qty"]), rng.choice((1, 3))), row["price"] + (rng.random() < .05), rng.choice((4, 4, 0, -1))
        names = [k for k, oid in p.mine.items() if oid in g.orders.open] or list(p.mine)
        return command, {"mine": rng.choice(names or ["rien"])}, rng.choice((4, 4, 0))

    def test_the_page_plays_by_the_servers_rules(self):
        done, edges = Counter(), Counter()
        for seed in (1, 2, 3, 4):
            game = self.random_game(seed, 700)
            done, edges = done + game.done, edges + game.edges
            self.assertEqual(game.w.audit(), [])
            with self.subTest(graine=seed):
                self.replay(game)
        never = [c for c in COMMANDS if not done[(c, True)] or not done[(c, False)]]
        self.assertEqual(never, [], "chaque demande doit avoir réussi et échoué au moins une fois : %s" % dict(done))
        self.assertEqual({k for k, ok in edges if ok} | {"unknown"}, {k for k, ok in edges if not ok}, "et chaque bord doit se voir des deux côtés")

    def test_reputation_reaches_its_last_rank_the_same_way(self):
        """Soixante-dix clients différents, puis un coursier qui ne compte plus le chemin."""
        p = Played(9)
        p.trades({"forge": 3, "woodwork": 3, "alchemy": 3, "cooking": 3})
        p.grant(0, {"tide_bath": 99})
        for n in range(RULES.crafts["signs"]["ranks"][-1]["people"] + 1):
            who = "c:nouveau%d" % n
            CLIENTS[who] = p.w.levels[who] = 20
            p.g.truces.enter(who, "orea_quay")
            p.w.grant(who, 500)
            p.post(who, "order.seek", "tide_bath", 1, 14)
            del CLIENTS[who]
            if n == RULES.crafts["signs"]["ranks"][-1]["people"]:
                p.move("city_cindre")
            p.do("order.fill", list(p.g.orders.open)[-1], 1, 14)
            self.assertIn("ok", p.want[-1]["said"])
        self.assertEqual(p.want[-1]["state"]["works"], RULES.crafts["work"]["per_day"] + 1)
        self.replay(p)

    @staticmethod
    def hands(p):
        """Le geste d'une personne qui lit l'humeur du moment et la suivante."""
        r, o, moods = p.g.careful.r, p.g.careful.open[ME], p.g.careful.moods
        trade, top = RULES.recipes[o["recipe"]]["profession"], r["grades"][-1]["care"]

        def gain(hold, form, care, mood, last, signed, after):
            found = (-99, None)
            for act in GESTURES:
                if hold > 0 and not (act == "sign" and signed):
                    h, f, c, l, s, *_ = gesture(r, trade, (hold, form, care, moods[mood], last, signed), act)
                    worth = 2 * (min(f, o["need"]) - min(form, o["need"])) + min(c, top) - min(care, top) - 2.3 * (hold - h) + 1.6 * (act == "rest")
                    found = max(found, (worth + max(0, gain(h, f, c, after, l, s, None)[0] if after else 0), act))
            return found
        return gain(o["hold"], o["form"], o["care"], o["mood"], o["last"], o["signed"], o["next"])[1]

    def test_a_masterpiece_comes_out_the_same(self):
        """Les meilleures mains, leur établi, la bonne ville, quelqu'un avec soi : chefs-d'œuvre, armes déjà trempées, premiers noms gravés."""
        p, best = Played(5, grid=10), Counter()
        p.trades({"forge": 5, "woodwork": 5, "alchemy": 5, "cooking": 5})
        p.settle(True, True)
        made = {"together": ["r_pearl_lustre"]}                                                   # une matière que même le soin ne rend pas
        for t in ("forge", "woodwork", "alchemy", "cooking"):
            rows = [r for r in RULES.recipes.values() if r["profession"] == t and r["min_skill"] == 1]
            made[t] = [r["id"] for r in [r for r in rows if r["output_item"] in p.g.forge.gear][:1] + rows[-1:]]
        for turn in range(40):
            city, trade = [(c, t) for c, t in RULES.crafts["work"]["cities"].items()][turn % 5]
            if turn % 5 == 0:
                p.advance(24)
            if p.city != city:
                p.move(city)
            r = RULES.recipes[made[trade][turn // 5 % len(made[trade])]]
            count = 1 if RULES.items[r["output_item"]]["stack_limit"] == 1 else 10
            p.grant(100, {i["item_id"]: i["qty"] * count for i in r["inputs"]})
            if count == 1:
                p.do("work.start", r["id"], 2)
                self.assertEqual(p.want[-1]["said"], {"no": "Une pièce comme celle-là se fait une par une"})
            p.do("work.start", r["id"], count)
            self.assertEqual(p.g.careful.open[ME]["hold"], RULES.crafts["work"]["hold_max"])
            while ME in p.g.careful.open:
                p.do("work.play", self.hands(p))
            got = p.want[-1]["said"]["ok"]
            best[trade, got["grade"], temper.split(got["item"])[1]] += 1
            self.assertNotIn("thirteenth_tide_pearl", got["back"])
        self.assertEqual({t for t, grade, _ in best if grade == "master"}, set(made), dict(best))
        self.assertEqual({tier for _, _, tier in best}, {0, 1}, "une arme de maître sort déjà trempée une fois")
        self.replay(p)

    def test_weeks_and_lessons_turn_at_the_exact_hour(self):
        """Une demi-heure avant : non. À l'heure pile : oui."""
        p, pid, late = Played(6), next(q for q, row in Game(RULES).lost.rows.items() if row["city"] == "city_orea"), 24 * RULES.crafts["lost"]["teach_after_days"]
        p.known_here({"city_orea": 400}, {pid: 0})
        gift, learn = ("stall.gift", "city_orea"), ("lost.learn", pid, p.g.lost.rows[pid]["fee_gold"])
        for at, ask, ok in ((0, gift, True), (167.5, gift, False), (168, gift, True), (late - .5, learn, False), (late, learn, True)):
            p.until(at)
            p.do(*ask)
            self.assertEqual("ok" in p.want[-1]["said"], ok, (at, ask, p.want[-1]["said"]))
        p.until(24 * 7 * 5)                                                                        # une vente au tout début d'une semaine, dont la part du port tombe à un centième près
        p.grant(0, {"last_name": 1})
        gold = p.w.gold[ME]
        p.do("order.fill", p.post("c:client6", "order.seek", "last_name", 1, 14967, None), 1, 14967, -1)      # sur place, le chemin ne coûte rien, quoi qu'on annonce
        self.assertEqual((p.w.gold[ME] - gold, p.want[-1]["state"]["sold"]), (14967 - 450, 1))
        self.replay(p)

    def test_every_hunt_of_the_page_comes_from_the_loot_tables(self):
        places = world(RULES)
        left = {r["creature_id"] for r in RULES.raw["loot_tables"]["records"]}
        self.assertEqual(sum(len(h["beasts"]) for h in places["hunts"]), len(left))
        self.assertEqual({h["boss"] for h in places["hunts"] if h["id"] in RULES.zones}, {False})
        self.assertTrue(all(i in RULES.items for h in places["hunts"] for b in h["beasts"] for _, rows in b["rolls"] for i, *_ in rows))

    def test_following_the_guide_blindly_reaches_the_fifth_temper(self):
        """Quinze parties, cinq armes : aucun refus, aucune impasse, et jamais plus de quelques jours."""
        games = self.node(GUIDE, places=world(RULES))
        self.assertEqual(len(games), 15)
        for game in games:
            with self.subTest(arme=game["kind"], graine=game["seed"]):
                self.assertEqual(game["main"], game["lent"] + "_t5")
                self.assertLess(game["gestes"], 80)
                self.assertLess(game["heures"], 24 * 8)
                self.assertLessEqual(set(game["tabs"]), {"trempe", "etabli", "halles", "commandes", "chasse"})

    def test_every_screen_draws_all_along_a_game(self):
        """Cinq onglets et huit feuilles à chaque pas : aucun trou dans un texte, aucune balise ouverte, aucun bouton sans geste."""
        got = self.node(SCREENS, places=world(RULES), signs=SIGNS)
        self.assertEqual(got["bad"][:5], [])
        self.assertGreater(got["drawn"], 3000)
        self.assertEqual(got["never"], [])
        for rarity, most in RULES.equipment["temper"]["max_tier"].items():
            n = ("zéro", "une", "deux", "trois", "quatre", "cinq")[most]
            self.assertEqual(got["ends"][rarity], "%s coutures, %s villes. Elle bat %s fois, puis elle se tait." % (n.capitalize(), n, n))

    def test_an_old_or_broken_game_never_locks_the_page(self):
        got = self.node(KEPT, places=world(RULES), signs=SIGNS)
        for name, x in got.items():
            with self.subTest(name):
                self.assertTrue(x["ends"])                               # quoi qu'on ait gardé, la partie va jusqu'à la cinquième trempe
                self.assertEqual(x["bag"], [])
        same = {"kept": True, "begun": True, "told": 0, "tab": "halles", "trade": "forge", "most": 9, "quiet": True, "mine": 1, "bag": [], "ends": True}
        for name in ("la même", "sans les champs récents", "objets, recettes et villes disparus"):
            self.assertEqual(got[name], same, name)
        self.assertEqual(got["un écran disparu"], {**same, "tab": "trempe", "trade": "alchemy", "most": 8, "quiet": False})
        self.assertEqual(got["une arme disparue, une autre au sac"], same)
        for name in ("une arme disparue", "des comptes illisibles", "une liste à la place du sac", "rien", "une autre page", "des trous", "n'importe quoi"):
            self.assertEqual((got[name]["begun"], got[name]["mine"]), (False, 0), name)
        self.assertEqual([got[n]["told"] for n in ("une arme disparue", "des comptes illisibles", "une liste à la place du sac", "rien", "une autre page")], [1, 1, 1, 0, 0])      # une panne se note, une page neuve non

    def test_no_scene_ever_holds_the_game_back(self):
        """Trois écrans, toutes les scènes : aucune mesure impossible, aucun masque oublié, et la page reprend toujours la main."""
        got = self.node(SCENE, signs=SIGNS, lent=lent(RULES))
        self.assertEqual(got["bad"], [])
        self.assertGreater(got["whole"], 10000)
        for name, took, ok in got["skipped"]:
            self.assertTrue(ok and took < .1, (name, took))
        for name, took, ok, told in got["saved"]:
            self.assertTrue(ok and took < .1 and told == 1, (name, took, told))
        self.assertEqual(got["still"], [0, True, 0, True, 0])
        self.assertEqual(got["quiet"], ["city_aumelin", 2, 0])

    def test_the_page_holds_together(self):
        page, screen = (JS / "index.html").read_text("utf-8"), (JS / "ecran.js").read_text("utf-8")
        self.assertEqual([*re.findall(r'<script src="([a-z]+\.js)">', page)], [n for n in PAGE if n.endswith(".js")])
        self.assertLessEqual(set(re.findall(r'data-signe="(\w+)"', page)), set(SIGNS))
        scene = (JS / "scene.js").read_text("utf-8")
        rung = set(re.findall(r'sons\.play\("(\w+)"', screen)) | set(re.findall(r'(?:ring\(|\[[\d.]+, )"(\w+)"', scene))
        self.assertGreater(len(rung), 10)
        self.assertLessEqual({n for n in rung if not n.endswith("maille")} - {"maille", "corde", "goutte"}, set(SOUNDS) | set(AIRS))
        for name in PAGE:                                                # rien ne part ailleurs, rien ne vient d'ailleurs
            self.assertNotRegex((JS / name).read_text("utf-8"), r"(?:https?:)?//[a-z]+\.[a-z]|XMLHttpRequest|WebSocket|sendBeacon|document\.cookie|\beval\(", name)


if __name__ == "__main__":
    unittest.main()
