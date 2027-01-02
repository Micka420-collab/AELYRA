"use strict";
/* Le monde inventé autour de l'établi jouable : la chasse, le port, l'heure qui passe, les autres joueurs et leurs
   commandes. Rien d'ici n'existe sur le serveur ; ce qui se fabrique, se trempe et se livre passe par regles.js.

   Le hasard se calcule depuis la graine de la partie : recharger la page ne rejoue pas un tirage.
   next() répond à « Et maintenant ? » : la prochaine chose utile pour l'arme choisie. tests/estate/test_etabli.py
   suit ces conseils à l'aveugle, pour chaque arme, et doit arriver à la cinquième trempe. */
if (typeof require !== "undefined") Object.assign(globalThis, require("./regles.js"));

function unit(...parts) {
  let h = 2166136261;
  for (const c of parts.join("|")) h = Math.imul(h ^ c.codePointAt(0), 16777619);
  h = Math.imul(h ^ h >>> 16, 0x85ebca6b);
  h = Math.imul(h ^ h >>> 13, 0xc2b2ae35);
  return ((h ^ h >>> 16) >>> 0) / 4294967296;
}
const shuffle = (list, ...seed) => list.map((x, i) => [unit(...seed, i), x]).sort((a, b) => a[0] - b[0]).map(x => x[1]);

/* Des artisans connus, à qui une commande peut s'adresser. Mêmes prénoms que les joueurs d'exemple des écrans. */
const CRAFTERS = [
  { id: "c:tamaris", name: "Tamaris", trade: "cooking", skill: 5, city: "city_ostrelle", people: 41 },
  { id: "c:jorne", name: "Jorne", trade: "forge", skill: 5, city: "city_cindre", people: 83 },
  { id: "c:alienor", name: "Aliénor des Digues", trade: "alchemy", skill: 5, city: "city_orea", people: 57 },
  { id: "c:vadim", name: "Vadim", trade: "woodwork", skill: 5, city: "city_vesperine", people: 29 },
  { id: "c:ecume", name: "Écume", trade: "alchemy", skill: 3, city: "city_aumelin", people: 9 },
];
const FOLK = ["Ondine", "Taro", "Séléné", "Mirène", "Corentin", "Halcyon", "Lulune", "Osmane", "Perle-Rousse"];
const KINDS = ["Une voilière", "Un garde du pont", "Une cuisinière", "Un porteur", "Une archère", "Un pêcheur", "Une éleveuse", "Un veilleur", "Une conteuse", "Un charpentier", "Une soigneuse", "Un colporteur", "Une cartographe", "Un sonneur"];
const FROM = { city_orea: "d’Oréa", city_ostrelle: "d’Ostrelle", city_vesperine: "de Vesperine", city_cindre: "de Cindre", city_aumelin: "d’Aumelin" };
const AT = { city_orea: "à Oréa", city_ostrelle: "à Ostrelle", city_vesperine: "à Vesperine", city_cindre: "à Cindre", city_aumelin: "à Aumelin" };
const FINDERS = { 1: ["Ondine", 5], 2: ["Halcyon", 9], 3: ["Séléné", 16] };            // qui retrouve un procédé si le joueur tarde, et quel jour
const BOSS_H = 20, ROAD_H = 1, WAKE = 7;                                              // même verrou que les boss du jeu, une heure de route, réveil à sept heures

class Monde {
  constructor(data, places, saved) {
    this.d = data; this.p = places;
    this.v = { seed: Math.floor(Math.random() * 2 ** 31), n: 0, main: null, boss: {}, dawn: -1, news: [], filled: false, ...saved && saved.v };
    const v = this.v, stalls = data.crafts.stalls, lost = data.crafts.lost;
    this.a = new Atelier(data, {
      next: () => unit(v.seed, "geste", v.n++),
      today: (city, day) => [...shuffle(stalls.cities[city].offers, v.seed, city, day).slice(0, stalls.offers_per_day), ...shuffle(stalls.cities[city].requests, v.seed, city, day, "service").slice(0, stalls.requests_per_day)].map(r => r.id),
      answer: id => shuffle(lost.records.find(p => p.id === id).among, v.seed, id).slice(0, lost.slots),
      takes: who => CRAFTERS.some(c => c.id === who),
    }, saved && saved.s);
    this.yieldOf = Object.fromEntries(places.hunts.map(h => [h.id, this._yield(h)]));
    if (saved) this._mend();
  }
  /* Une partie gardée d'avant une mise à jour peut parler de choses qui n'existent plus : elles s'en vont, la partie reste. Des comptes illisibles ou un sac sans arme ne se rattrapent pas. */
  _mend() {
    const { a, d } = this, s = a.s, kind = x => Array.isArray(x) ? "liste" : x === null ? "rien" : typeof x;
    for (const [k, was] of Object.entries(Atelier.fresh())) if (was !== null && kind(s[k]) !== kind(was)) throw Error("partie abîmée : " + k);
    for (const i of Object.keys(s.bag)) if (!a.item(i)) delete s.bag[i];
    for (const box of [s.orders, s.mine]) for (const [id, r] of Object.entries(box)) if (!d.cities[r.city] || !(r.recipe ? d.recipes[r.recipe] : a.item(r.item))) delete box[id];
    if (s.open && !d.recipes[s.open.recipe]) s.open = null;
    if (this.v.main) { this._keep(); if (!a.count(this.v.main)) throw Error("partie sans arme"); }
  }
  save() { return { k: 1, v: this.v, s: this.a.s }; }

  // -- commencer ------------------------------------------------------------------
  /* L'arme prêtée pour l'essai : la première légendaire de chaque classe, cinq trempes possibles. */
  lent(kind) { return Object.entries(this.d.gear).filter(([i, g]) => g.class_id === kind && g.slot === "weapon" && this.d.items[i].rarity === "legendary").sort((a, b) => a[1].item_level - b[1].item_level)[0][0]; }
  begin(kind) {
    const main = this.lent(kind), spare = Object.entries(this.d.gear).filter(([i, g]) => g.class_id !== kind && g.slot === "weapon" && ["uncommon", "rare"].includes(this.d.items[i].rarity) && g.item_level <= 5).map(x => x[0]);
    Object.assign(this.a.s, { now: 9, gold: 180, city: "city_orea", level: 20, made: { forge: 20, woodwork: 20, alchemy: 20, cooking: 20 },
      bag: { [main]: 1, tide_bath: 1, loose_thread: 2, clean_water: 4, ash_salt: 2, amber_sap: 2, ...Object.fromEntries(shuffle(spare, this.v.seed, kind).slice(0, 4).map(i => [i, 1])) } });
    this.v.main = main;
    this.dawn();
  }
  /* De quoi essayer les cinq trempes sans attendre. */
  fill() {
    const t = this.d.crafts.temper, a = this.a;
    for (const x of t.tiers) a.put(x.component, 2);
    for (const b of t.beats) a.put(b.item, 8);
    a.put("loose_thread", 40);
    a.s.gold += 2000;
    for (const k of Object.keys(a.s.made)) a.s.made[k] = Math.max(a.s.made[k], 80);
    this.v.filled = true;
  }

  // -- l'heure ----------------------------------------------------------------------
  get hour() { return this.a.s.now % 24; }
  advance(hours) {
    for (let left = hours; left > 1e-9; left -= 1) { this.a.s.now += Math.min(1, left); this.dawn(); this._deliveries(); }
  }
  sleep() { const h = this.hour; this.advance(h < WAKE ? WAKE - h : 24 + WAKE - h); }
  travel(city) { if (city !== this.a.s.city) { this.advance(ROAD_H); this.a.s.city = city; } }
  say(text) { this.v.news.push(text); if (this.v.news.length > 12) this.v.news.shift(); }
  dawn() {
    const s = this.a.s, day = this.a.day;
    if (this.v.dawn === day) return;
    this.v.dawn = day;
    for (const [id, r] of Object.entries(s.orders)) if (!r.qty || s.now >= r.until) delete s.orders[id];
    for (const city of Object.keys(FROM)) for (let k = 0; k < 3; k++) this._post(city, day, k);
    for (const [tier, [who, when]] of Object.entries(FINDERS)) {
      const p = this.d.crafts.lost.records.find(x => x.tier === +tier);
      if (day >= when && !s.firsts["lost:" + p.id]) { s.firsts["lost:" + p.id] = [who, s.now]; this.say(`${who} a retrouvé « ${p.name} ». Son nom est gravé. On l’enseignera dans ${this.d.crafts.lost.teach_after_days} jours.`); }
    }
  }

  // -- les autres -------------------------------------------------------------------
  /* Une commande au comptoir : un objet que le joueur sait presque faire, ou des matières confiées. */
  _post(city, day, k) {
    const a = this.a, s = a.s, roll = (...x) => unit(this.v.seed, city, day, k, ...x), famous = k === 0 && a.ranks().length && s.hung === city;
    const pool = Object.values(this.d.recipes).filter(r => r.min_skill <= a.skill(r.profession) + (roll("plus") < .2) && this.d.items[r.output_item].tradable && this.d.items[r.output_item].npc_reference_gold && this.d.items[r.output_item].min_level <= 20);
    const r = pool[Math.floor(roll("quoi") * pool.length)], ref = this.d.items[r.output_item].npc_reference_gold, who = roll("qui"), craft = roll("sorte") < .4;
    const name = who < .3 ? FOLK[Math.floor(who / .3 * FOLK.length)] : `${KINDS[Math.floor((who - .3) / .7 * KINDS.length)]} ${FROM[Object.keys(FROM)[Math.floor(roll("où") * 5)]]}`;
    const row = { id: `${day}:${city}:${k}`, owner: name, level: 5 + Math.floor(roll("niveau", name) * 20), qty: 1 + Math.floor(roll("combien") * (ref > 40 ? 2 : 4)), city, until: s.now + 24 * this.d.crafts.orders.days };
    if (craft) Object.assign(row, { recipe: r.id, price: Math.max(1, Math.min(a.dearestCraft(r), Math.round(ref * r.output_qty * (.3 + .5 * roll("prix"))))) });
    else Object.assign(row, { item: r.output_item, price: Math.max(1, Math.round(ref * (1 + .6 * roll("prix")))) });
    if (famous) Object.assign(row, { yours: true, alone: s.now + this.d.crafts.orders.first_look_h, price: craft ? row.price : Math.ceil(row.price * 1.2) });
    s.orders[row.id] = row;
  }
  worth(row) { const r = row.recipe && this.d.recipes[row.recipe], i = this.a.item(r ? r.output_item : row.item); return r ? this.a.dearestCraft(r) * .3 : i.npc_reference_gold || this.a.usual(row.item, 1) / 10; }
  /* Une commande du joueur avance : la personne choisie d'abord, puis n'importe qui, si le prix est juste. */
  _deliveries() {
    const a = this.a, s = a.s;
    for (const [oid, row] of Object.entries(s.mine)) {
      if (!row.qty || s.now >= row.until || row.price < this.worth(row) * .8) continue;
      const made = this.d.recipes[row.recipe] || a.recipeOf[split(row.item || "")[0]], chosen = CRAFTERS.find(c => c.id === row.to);
      const can = chosen && (!made || chosen.trade === made.profession && chosen.skill >= made.min_skill);
      if (s.now < (row.alone || 0) ? !can : false) continue;
      if (unit(this.v.seed, "livre", oid, Math.floor(s.now)) > (can ? .3 : .12)) continue;
      const n = can ? row.qty : 1, name = can ? chosen.name : FOLK[Math.floor(unit(this.v.seed, oid, s.now) * FOLK.length)];
      a.arrive(oid, n);
      this.say(`${name} a livré ${a.item(a.out(row)).name} ${AT[row.city]}.`);
    }
  }

  // -- le port ----------------------------------------------------------------------
  price(id) { const i = this.d.items[id], s = this.p.shop; return i && i.npc_reference_gold && s.rarities.includes(i.rarity) && s.categories.includes(i.category) ? Math.ceil(i.npc_reference_gold * s.price_mult) : 0; }
  buy(id, n) { const gold = this.price(id) * n; need(gold, "Le port ne vend pas ça"); this.a.here(); this.a.pay(gold); this.a.put(id, n); }

  // -- la chasse --------------------------------------------------------------------
  hunt(id) { return this.p.hunts.find(h => h.id === id); }
  _yield(h) {
    const fights = (h.boss ? 1 : this.p.fights) / h.beasts.length, out = {};
    let gold = 0;
    for (const b of h.beasts) {
      gold += fights * (b.gold[0] + b.gold[1]) / 2;
      for (const [chance, rows] of b.rolls) for (const [i, w, lo, hi] of rows) out[i] = (out[i] || 0) + fights * chance * w / sum(rows.map(x => x[1])) * (lo + hi) / 2;
    }
    const thread = sum(Object.entries(out).filter(([i]) => this.d.gear[i] && !this.d.starters.includes(i)).map(([i, n]) => n * this.a.threads(i)));
    return { gold, items: out, thread };
  }
  wait(id) { return Math.max(0, (this.v.boss[id] === undefined ? -BOSS_H : this.v.boss[id]) + BOSS_H - this.a.s.now); }
  /* Une heure de chasse, ou un boss. Le combat est gagné d'avance : ici, on vient pour le butin. */
  fight(id) {
    const h = this.hunt(id), got = { gold: 0, items: {}, beasts: {} }, key = [this.v.seed, id, this.v.n++];
    need(!h.boss || this.wait(id) <= 0, "Il n’est pas encore revenu");
    for (let f = 0; f < (h.boss ? 1 : this.p.fights); f++) {
      const b = h.beasts[Math.floor(unit(...key, f, "bête") * h.beasts.length)];
      got.beasts[b.name] = (got.beasts[b.name] || 0) + 1;
      got.gold += b.gold[0] + Math.floor(unit(...key, f, "or") * (b.gold[1] - b.gold[0] + 1));
      b.rolls.forEach(([chance, rows], r) => {
        if (unit(...key, f, r, "chance") >= chance) return;
        let x = unit(...key, f, r, "lequel") * sum(rows.map(y => y[1]));
        const [i, , lo, hi] = rows.find(y => (x -= y[1]) < 0) || rows.at(-1);
        got.items[i] = (got.items[i] || 0) + lo + Math.floor(unit(...key, f, r, "combien") * (hi - lo + 1));
      });
    }
    if (h.boss) this.v.boss[id] = this.a.s.now;
    this.advance(1);
    this.a.s.gold += got.gold;
    for (const [i, n] of Object.entries(got.items)) this.a.put(i, n);
    return got;
  }

  // -- où trouver quelque chose -------------------------------------------------------
  zones(id) { return this.p.hunts.filter(h => id === "loose_thread" ? this.yieldOf[h.id].thread : this.yieldOf[h.id].items[id]).map(h => ({ hunt: h, per: id === "loose_thread" ? this.yieldOf[h.id].thread : this.yieldOf[h.id].items[id] })).sort((x, y) => y.per - x.per); }
  /* Une pièce à démonter : ni l'arme choisie, ni une pièce trempée, ni celles du premier jour. */
  spare() { return Object.keys(this.a.s.bag).filter(i => this.d.gear[i] && !this.d.starters.includes(i) && i !== this.v.main).sort((x, y) => this.a.threads(y) - this.a.threads(x)); }
  offers(id) { return Object.keys(FROM).flatMap(city => this.a.today(city).filter(r => r.give[id] && !("esteem" in r)).map(r => ({ city, row: r }))); }
  waiting(id) { return Object.entries(this.a.s.mine).find(([, r]) => this.a.out(r) === id && this.a.s.now < r.until); }
  name(id, n) { const i = this.a.item(id); return n > 1 ? `${n} × ${i.name}` : i.name; }

  /* Première chose à faire pour avoir `n` objets de plus. null : il n'y a plus rien à faire. */
  plan(id, n) {
    const a = this.a, r = a.recipeOf[id], beat = this.d.crafts.temper.beats.some(b => b.item === id), name = a.item(id).name;
    if (n <= 0) return null;
    if (id === "loose_thread" && this.spare().length) { const x = this.spare()[0]; return { act: ["undo", x, 1], tab: "trempe", text: `Démonte ${a.item(x).name} : ${a.threads(x)} fils pour ta couture` }; }
    if (beat) {
      const ready = this.zones(id).filter(z => this.wait(z.hunt.id) <= 0)[0];
      return ready ? { act: ["fight", ready.hunt.id], tab: "chasse", text: `Bats ${ready.hunt.name} : il te faut son battement` } : { act: ["sleep"], tab: "chasse", text: "Les boss sont tous tombés. Dors, ils reviennent" };
    }
    const order = this.waiting(id);
    if (order) {
      const [oid, row] = order, city = row.city;
      if (a.arrived(row)) return a.s.city === city ? { act: ["collect", oid], tab: "commandes", text: `Ta commande est arrivée : ${name}` } : { act: ["travel", city], tab: "commandes", text: `${name} t’attend au comptoir, ${AT[city]}` };
      return { act: ["sleep"], tab: "commandes", text: `Quelqu’un travaille pour toi : ${name}. Dors en attendant` };
    }
    if (r && a.skill(r.profession) >= r.min_skill && a.s.level >= a.item(id).min_level) {
      const times = Math.min(50, Math.ceil(n / a.yields(r)));
      for (const x of r.inputs) { const p = this.plan(x.item_id, x.qty * times - a.count(x.item_id)); if (p) return p; }
      return a.s.gold < r.fee_gold * times ? this.earn(r.fee_gold * times) : { act: ["craft", r.id, times], tab: "etabli", text: `Fabrique ${this.name(id, a.yields(r) * times)}` };
    }
    const gold = this.price(id) * n;
    if (gold) return a.s.gold < gold ? this.earn(gold) : { act: ["buy", id, n], tab: "halles", text: `Achète ${this.name(id, n)} au port, ${gold} or` };
    const zone = this.zones(id).filter(z => !z.hunt.boss && z.per >= .5)[0];
    if (zone) return { act: ["fight", zone.hunt.id], tab: "chasse", text: `Chasse une heure : ${zone.hunt.name}, pour ${id === "loose_thread" ? "des pièces à démonter" : name}` };
    for (const { city, row } of this.offers(id)) {
      const times = Math.ceil(n / row.give[id]), lacks = Object.entries(row.ask).some(([i, k]) => a.count(i) < k * times);
      if (!lacks && a.swaps(city) >= times) return a.s.city === city ? { act: ["swap", row.id, times], tab: "halles", text: `Troque contre ${name}` } : { act: ["travel", city], tab: "halles", text: `On échange ${name} ${AT[city]}` };
    }
    const price = Math.ceil(this.worth({ item: id })), fee = this.d.economy.market_listing_fee_gold, maker = r && CRAFTERS.find(c => c.trade === r.profession && c.skill >= r.min_skill);
    if (a.s.gold < price * n + fee) return this.earn(price * n + fee);
    if (Object.keys(a.s.mine).length >= this.d.crafts.orders.open_max) return { act: ["sleep"], tab: "commandes", text: `${this.d.crafts.orders.open_max} commandes en cours : dors, elles avancent` };
    return { act: ["seek", id, n, price, maker ? maker.id : null], tab: "commandes", text: maker ? `Commande ${this.name(id, n)} à ${maker.name}, ${price * n} or` : `Passe commande : ${this.name(id, n)}, ${price * n} or` };
  }
  /* Une commande du comptoir que le sac peut livrer tout de suite. */
  ready() { const a = this.a; return Object.values(a.s.orders).filter(r => r.city === a.s.city && !a.why(r) && (r.recipe || a.count(r.item) >= 1)); }
  earn(gold) {
    const a = this.a, row = this.ready().filter(r => r.recipe || !this.p.keep.includes(r.item))[0], text = `Il te faut ${gold} or, tu en as ${a.s.gold}. `;
    if (row) return { act: ["fill", row.id, row.recipe ? 1 : Math.min(row.qty, a.count(row.item)), row.price], tab: "commandes", text: text + `${row.owner} attend une livraison` };
    const best = this.p.hunts.filter(h => !h.boss).sort((x, y) => this.yieldOf[y.id].gold - this.yieldOf[x.id].gold)[0];
    return { act: ["fight", best.id], tab: "chasse", text: text + `Chasse : ${best.name}` };
  }
  /* Et maintenant ? La prochaine chose utile pour l'arme choisie. */
  next() {
    const a = this.a, id = this.v.main;
    if (a.s.open) return { act: null, tab: "etabli", text: "Finis l’ouvrage commencé : la matière t’attend" };
    if (split(id)[1] >= a.most(a.item(id))) return null;
    const step = a.step(id), npc = this.p.npcs[step.npc].name;
    for (const [i, n] of Object.entries(step.asks)) { const p = this.plan(i, n - a.count(i)); if (p) return p; }
    if (a.s.gold < step.fee) return this.earn(step.fee);
    if (a.s.city !== step.city) return { act: ["travel", step.city], tab: "trempe", text: `Tout est prêt. ${npc} t’attend ${AT[step.city]}` };
    return { act: ["temper", id, step.fee], tab: "trempe", text: `Tout est prêt : trempe ${a.item(split(id)[0]).name}` };
  }

  /* Une action de la page : ce que le monde invente ici, tout le reste par les règles du serveur. */
  run(what, ...args) {
    const own = { fight: "fight", travel: "travel", sleep: "sleep", buy: "buy" }[what];
    if (own) return this[own](...args);
    const command = Object.keys(COMMANDS).find(c => COMMANDS[c] === what), got = this.a.do(command, ...args);
    if (what === "temper" && args[0] === this.v.main) this.v.main = got;
    if (what === "undo" || what === "temper") this._keep();
    return got;
  }
  /* L'arme choisie a pu quitter le sac : on garde la plus belle de celles qui restent. */
  _keep() {
    if (this.a.count(this.v.main)) return;
    const left = Object.keys(this.a.s.bag).filter(i => this.a.item(i) && this.d.gear[split(i)[0]]);
    this.v.main = left.sort((x, y) => this.a.threads(y) - this.a.threads(x))[0] || this.v.main;
  }
}

if (typeof module !== "undefined") module.exports = { Monde, CRAFTERS, FOLK, KINDS, FROM, AT, unit, shuffle };
