"use strict";
/* Jumeau des règles d'artisanat de tools/estate, pour jouer dans un navigateur : workshop, forge, careful, stalls,
   lost, orders et signs, vus par une seule personne. Mêmes noms, mêmes refus, mêmes calculs.
   tests/estate/test_etabli.py rejoue les mêmes demandes ici et en Python, puis compare tout.

   Le hasard vient de `luck` : next() pour les humeurs, today(ville, jour) pour les comptoirs, answer(procédé) pour
   la réponse d'un procédé perdu, takes(personne) pour savoir à qui une commande peut s'adresser. Le vrai serveur
   garde tout cela pour lui. */

class Refused extends Error {}
const need = (ok, text) => { if (!ok) throw new Refused(text); };
const whole = (v, low = 1, high = 1e9) => { need(Number.isInteger(v) && v >= low && v <= high, "Quantité invalide"); return v; };
const sum = list => list.reduce((a, b) => a + b, 0);
const split = id => { const m = /^(.+)_t([1-9])$/.exec(id); return m ? [m[1], +m[2]] : [id, 0]; };
const named = (base, tier) => tier ? base + "_t" + tier : base;

const COMMANDS = {
  "forge.temper": "temper", "forge.undo": "undo", "craft.make": "craft", "work.start": "start", "work.play": "play", "work.finish": "finish",
  "stall.swap": "swap", "stall.gift": "gift", "lost.try": "attempt", "lost.learn": "learn",
  "order.seek": "seek", "order.make": "commission", "order.fill": "fill", "order.take": "collect", "order.cancel": "cancel",
};

/* Ce que fait un geste, hasard mis à part : la même fonction que careful.gesture. */
function gesture(r, trade, s, mood, act) {
  const again = s.last === act ? r.again : 0, step = { hold: s.hold - 1, form: s.form, care: s.care, last: act, signed: s.signed, fresh: false, good: false };
  if (act === "shape") return { ...step, form: s.form + mood.form - again };
  if (act === "polish") return { ...step, care: s.care + mood.care - again };
  if (act === "rest") return { ...step, last: "", good: true };
  const g = r.signatures[trade], with_mood = g.mood ? 1 : 0;
  return { hold: s.hold - g.hold, form: s.form + g.form + with_mood * mood.form, care: s.care + g.care + with_mood * mood.care, last: "", signed: true, fresh: g.fresh, good: g.fresh };
}

class Atelier {
  constructor(data, luck, state) {
    this.d = data; this.c = data.crafts; this.law = data.equipment.temper; this.luck = luck;
    this.recipeOf = Object.fromEntries(Object.values(data.recipes).map(r => [r.output_item, r]));
    this.stallOf = Object.fromEntries(Object.entries(this.c.stalls.cities).flatMap(([city, v]) => [...v.offers, ...v.requests].map(x => [x.id, city])));
    this.tierOf = Object.fromEntries(this.c.temper.tiers.map(t => [t.city, t]));
    this.derived = new Map();
    this.s = { ...Atelier.fresh(), ...state };
  }

  static fresh() {
    return { now: 0, city: "city_orea", near: [], level: 20, gold: 0, bag: {}, bench: false, together: false, serial: 0,
      made: {}, open: null, days: [null, 0], fame: {}, firsts: {},                  // métiers, ouvrage en cours, chefs-d'œuvre, premières gravées {exploit: [qui, heure]}
      esteem: {}, used: [null, 0, {}], gifts: {},                                   // comptoirs
      known: {}, tries: [null, 0], notes: {},                                       // procédés perdus
      orders: {}, mine: {}, sales: [null, 0], traded: {},                           // commandes des autres, les siennes, ventes de la semaine
      met: {}, people: 0, hung: null };                                             // enseigne
  }

  /* Une demande réussit en entier ou ne change rien. */
  do(command, ...args) {
    const before = JSON.stringify(this.s);
    try { return this[COMMANDS[command]](...args); } catch (e) { this.s = JSON.parse(before); throw e; }
  }

  // -- le sac -------------------------------------------------------------------
  item(id) {
    const [base, tier] = split(id), from = this.d.items[base];
    if (!tier || !from) return from;
    if (!this.d.gear[base] || tier > this.most(from)) return undefined;
    if (!this.derived.has(id)) {
      const paid = sum(this.law.gold_per_level.slice(0, tier)) * this.d.gear[base].item_level, price = from.npc_reference_gold;
      this.derived.set(id, { ...from, id, base, tier, name: `${from.name}, ${tier} trempe${tier > 1 ? "s" : ""}`, npc_reference_gold: price && price + paid, tempered_gold: paid });
    }
    return this.derived.get(id);
  }
  count(id) { return this.s.bag[id] || 0; }
  put(id, n) { const k = this.count(id) + n; if (k) this.s.bag[id] = k; else delete this.s.bag[id]; }
  take(id, n) { need(this.count(id) >= n, "Il manque : " + this.item(id).name); this.put(id, -n); }
  pay(gold) { need(this.s.gold >= gold, "Or insuffisant"); this.s.gold -= gold; }
  get day() { return Math.floor(this.s.now / 24); }
  get week() { return Math.floor(this.s.now / 168); }
  here() { need(this.s.city !== null, "Il faut être dans une ville"); return this.s.city; }
  near(city) { return this.here() === city || this.s.near.includes(city); }        // deux titans qui se croisent : leurs ateliers se touchent

  // -- l'établi ordinaire ---------------------------------------------------------
  skill(trade) { return 1 + Math.floor(Math.sqrt((this.s.made[trade] || 0) / 5)); }
  ready(recipe_id, count, most = 50) {
    const r = this.d.recipes[recipe_id];
    need(r, "Recette inconnue");
    whole(count, 1, most);
    need(this.skill(r.profession) >= r.min_skill, "Ton métier n’est pas assez avancé");
    need(this.s.level >= this.item(r.output_item).min_level, "Niveau insuffisant pour cette recette");
    return r;
  }
  extra(recipe) { const p = this.process(recipe); return p && this.s.known[p.id] !== undefined ? this.c.lost.extra : 0; }
  yields(recipe) { return recipe.output_qty + this.extra(recipe); }
  practise(trade, n) { this.s.made[trade] = (this.s.made[trade] || 0) + n; }
  engrave(feat) { if (this.s.firsts[feat]) return false; this.s.firsts[feat] = ["moi", this.s.now]; return true; }
  craft(recipe_id, count) {
    const r = this.ready(recipe_id, count);
    for (const i of r.inputs) this.take(i.item_id, i.qty * count);
    this.pay(r.fee_gold * count);
    this.put(r.output_item, this.yields(r) * count);
    this.practise(r.profession, count);
    return r.output_item;
  }

  // -- la trempe --------------------------------------------------------------------
  most(item) { return this.law.max_tier[item.rarity] || 0; }
  step(id) {
    const [base, tier] = split(id), row = this.d.gear[base], item = this.item(id), t = this.c.temper.tiers[tier], both = this.c.temper.together;
    need(row && item, "Cette pièce ne se trempe pas");
    need(tier < this.most(item), "Cette pièce ne supporte pas une trempe de plus");
    const asks = { [t.component]: 1, loose_thread: t.threads };
    if (t.beats) asks[this.c.temper.beats.find(b => row.item_level <= b.item_level).item] = t.beats;
    const half = t.tier === both.tier && this.s.together ? both.fee_pct : 100;
    return { item: named(base, tier + 1), tier: tier + 1, city: t.city, npc: t.npc, asks, last: tier + 1 === this.most(item),
      fee: Math.ceil(this.law.gold_per_level[tier] * row.item_level * half * this.feePct(t.city) / 10000) };
  }
  temper(id, fee) {
    this.here();
    const step = this.step(id);
    need(this.near(step.city), "Cette trempe se fait à " + this.d.cities[step.city].name);
    need(fee === step.fee, "Le prix a changé");
    for (const [asked, n] of Object.entries(step.asks)) this.take(asked, n);
    this.pay(fee);
    this.take(id, 1);
    this.put(step.item, 1);
    if (step.last) this.engrave("temper:" + split(id)[0]);
    return step.item;
  }
  threads(id) {
    const [base, tier] = split(id), u = this.c.undo;
    return u.threads[this.d.items[base].rarity] + Math.floor(sum(this.c.temper.tiers.slice(0, tier).map(t => t.threads)) * u.tempered_back_pct / 100);
  }
  undo(id, count) {
    this.here();
    const base = split(id)[0];
    need(this.d.gear[base] && this.item(id), "Cette pièce ne se démonte pas");
    need(!this.d.starters.includes(base), "Elle t’a vu commencer : elle ne se démonte pas");
    this.take(id, whole(count, 1, 50));
    const got = this.threads(id) * count;
    this.put("loose_thread", got);
    return got;
  }

  // -- l'ouvrage soigné ---------------------------------------------------------------
  mood(id) { return this.c.work.moods.find(m => m.id === id); }
  _mood(restful = false) {
    const r = this.c.work, rows = r.moods.filter(m => !restful || r.restful.includes(m.id));
    let x = this.luck.next() * sum(rows.map(m => m.weight));
    for (const m of rows.slice(0, -1)) { x -= m.weight; if (x < 0) return m.id; }
    return rows.at(-1).id;
  }
  left() { const r = this.c.work, [day, n] = this.s.days; return r.per_day + sum(this.ranks().map(x => x.works || 0)) - (day === this.day ? n : 0); }
  hold(recipe) {
    const r = this.c.work, skill = this.skill(recipe.profession);
    const town = Object.entries(r.cities).some(([city, mine]) => this.near(city) && (mine === recipe.profession || mine === "together" && this.s.together));
    return Math.min(r.hold_max, r.hold + r.hold_at_skill.filter(k => skill >= k).length + town + this.s.bench);
  }
  start(recipe_id, count) {
    const r = this.c.work;
    this.here();
    need(!this.s.open, "Finis d’abord l’ouvrage commencé");
    const recipe = this.ready(recipe_id, count, r.batch_max);
    need(count === 1 || this.item(recipe.output_item).stack_limit > 1, "Une pièce comme celle-là se fait une par une");
    need(this.left() > 0, "Tes mains ont assez travaillé aujourd’hui. L’établi ordinaire, lui, reste ouvert");
    for (const i of recipe.inputs) this.take(i.item_id, i.qty * count);
    this.pay(recipe.fee_gold * count);
    const [day, n] = this.s.days;
    this.s.days = [this.day, (day === this.day ? n : 0) + 1];
    this.s.open = { recipe: recipe_id, count, need: r.form_by_skill[recipe.min_skill - 1], hold: this.hold(recipe), form: 0, care: 0, mood: this._mood(), next: this._mood(), last: "", signed: false };
    return { ...this.s.open };
  }
  /* Ce que donnerait un geste, pour le montrer avant de le faire. */
  would(act) { const o = this.s.open; return gesture(this.c.work, this.d.recipes[o.recipe].profession, o, this.mood(o.mood), act); }
  _mine() { this.here(); need(this.s.open, "Tu n’as aucun ouvrage en cours"); return this.s.open; }
  play(act) {
    const o = this._mine();
    need(["shape", "polish", "rest", "sign"].includes(act), "Geste inconnu");
    need(act !== "sign" || !o.signed, "Ce geste ne se fait qu’une fois par ouvrage");
    const { fresh, good, ...step } = this.would(act), mood = fresh ? this._mood(true) : o.next;
    this.s.open = { ...o, ...step, mood, next: this._mood(good) };
    return step.hold <= 0 ? this._end() : { ...this.s.open };
  }
  finish() { this._mine(); return this._end(); }
  grade(o) { return o.form >= o.need ? this.c.work.grades.slice(1).filter(g => o.care >= g.care).length : 0; }
  _end() {
    const o = this.s.open, r = this.c.work, recipe = this.d.recipes[o.recipe], rank = this.grade(o), g = r.grades[rank], out = recipe.output_item, trade = recipe.profession;
    const best = rank === r.grades.length - 1, dipped = Boolean(best && this.d.gear[out] && this.most(this.item(out)) > 0), back = {};
    for (const i of recipe.inputs) {
      const kept = dipped || r.never_back.includes(i.item_id) ? 0 : Math.floor(i.qty * o.count * g.back_pct / 100);
      if (kept) { back[i.item_id] = kept; this.put(i.item_id, kept); }
    }
    const given = dipped ? named(out, 1) : out, qty = this.yields(recipe) * o.count;
    this.put(given, qty);
    this.practise(trade, o.count + g.practice);
    if (best) this.s.fame[trade] = (this.s.fame[trade] || 0) + 1;
    const first = best && this.engrave("master:" + o.recipe);
    this.s.open = null;
    return { done: true, grade: g.id, item: given, qty, back, form: o.form, care: o.care, first };
  }

  // -- les halles ------------------------------------------------------------------------
  today(city) { const c = this.c.stalls.cities[city], rows = [...c.offers, ...c.requests]; return this.luck.today(city, this.day).map(id => rows.find(r => r.id === id)); }
  rank(city) { const have = this.s.esteem[city] || 0; return this.c.stalls.ranks.filter(r => have >= r.esteem).length; }
  _best(city, key, otherwise) { const r = this.c.stalls.ranks.slice(0, this.rank(city)).reverse().find(x => key in x); return r ? r[key] : otherwise; }
  feePct(city) { return this._best(city, "fee_pct", 100); }
  _used() { const [day, done, helped] = this.s.used; return day === this.day ? [done, { ...helped }] : [0, {}]; }
  swaps(city) { return Math.max(0, this.c.stalls.swaps_per_day + this._best(city, "swaps", 0) - this._used()[0]); }
  _stall(city) { need(this.c.stalls.cities[city] && this.near(city), "Ce comptoir n’est pas ici"); return city; }
  swap(id, times) {
    const city = this._stall(this.stallOf[id]), row = this.today(city).find(r => r.id === id);
    need(row, "Ce troc n’est pas proposé aujourd’hui");
    let [done, helped] = this._used();
    whole(times, 1, 99);
    if ("esteem" in row) {
      need((helped[id] || 0) + times <= this.c.stalls.times_per_request, "C’est gentil, mais on en a assez pour aujourd’hui");
      helped[id] = (helped[id] || 0) + times;
      this.s.esteem[city] = (this.s.esteem[city] || 0) + row.esteem * times;
    } else {
      need(times <= this.swaps(city), "Le comptoir a assez troqué avec toi aujourd’hui");
      done += times;
    }
    for (const [i, n] of Object.entries(row.ask)) this.take(i, n * times);
    for (const [i, n] of Object.entries(row.give)) this.put(i, n * times);
    this.s.used = [this.day, done, helped];
    return { ...row.give };
  }
  gift(city) {
    this._stall(city);
    need(this._best(city, "gift", false), "On ne te connaît pas encore assez pour ça");
    need(this.s.gifts[city] !== this.week, "Reviens la semaine prochaine");
    this.s.gifts[city] = this.week;
    this.put(this.tierOf[city].component, 1);
    return this.tierOf[city].component;
  }

  // -- les procédés perdus -------------------------------------------------------------------
  process(recipe) { const t = this.c.temper.tiers.find(x => x.component === recipe.output_item); return t && this.c.lost.records.find(p => p.tier === t.tier); }
  lostIn(city) { return this.c.lost.records.find(p => p.tier === this.tierOf[city].tier); }
  triesLeft() { const [day, n] = this.s.tries; return this.c.lost.tries_per_day - (day === this.day ? n : 0); }
  _lost(id) {
    const p = this.c.lost.records.find(x => x.id === id);
    need(p, "Procédé inconnu");
    const t = this.c.temper.tiers.find(x => x.tier === p.tier);
    need(this.near(t.city), "Ce procédé se cherche à " + this.d.cities[t.city].name);
    need(this.s.known[id] === undefined, "Tu connais déjà ce procédé");
    return [p, this.recipeOf[t.component]];
  }
  attempt(id, order) {
    const [p, recipe] = this._lost(id), r = this.c.lost;
    need(order.length === r.slots && new Set(order).size === r.slots && order.every(x => p.among.includes(x)), "Il faut quatre matières différentes, prises dans la liste");
    need(this.skill(recipe.profession) >= Math.max(r.min_skill, recipe.min_skill), "Ton métier n’est pas assez avancé");
    need(this.triesLeft() > 0, "Laisse reposer : tu y verras plus clair demain");
    for (const i of order) this.take(i, 1);
    this.s.tries = [this.day, r.tries_per_day - this.triesLeft() + 1];
    const answer = this.luck.answer(id), placed = order.filter((x, i) => x === answer[i]).length, strayed = order.filter(x => answer.includes(x)).length - placed, found = placed === r.slots;
    this.s.notes[id] = [...(this.s.notes[id] || []), [[...order], placed, strayed]].slice(-r.kept);
    if (found) this.s.known[id] = this.s.now;
    return { placed, strayed, found, first: found && this.engrave("lost:" + id) };
  }
  learn(id, fee) {
    const [p] = this._lost(id), first = this.s.firsts["lost:" + id];
    need(first && this.s.now >= first[1] + this.c.lost.teach_after_days * 24, "Personne ici ne peut encore l’enseigner");
    need(fee === p.fee_gold, "Le prix a changé");
    this.pay(fee);
    this.s.known[id] = this.s.now;
  }

  // -- les commandes des autres -----------------------------------------------------------------
  way(city) { return this.here() === city ? 0 : this.d.economy.courier.item_gold; }
  _courier(city, courier, free) { const way = free && this.here() ? 0 : this.way(city); need(way <= courier || way === 0, `Un coursier demande ${way} pièces d’or depuis cette ville`); this.pay(way); }
  allowed(row) {
    need(row.qty > 0 && this.s.now < row.until, "Cette commande est terminée");
    need(this.s.now >= (row.alone || 0) || row.yours, "Cette commande attend quelqu’un d’autre");
    if (row.recipe) this.ready(row.recipe, 1);
  }
  why(row) { try { this.allowed(row); return ""; } catch (e) { return e.message; } }
  sold() { const [week, n] = this.s.sales; return week === this.week ? n : 0; }
  feeBps() { const e = this.d.economy; return this.sold() < e.market_fatigue.sales_per_week ? e.market_fee_bps : e.market_fatigue.after_fee_bps; }
  /* Valeur ordinaire de `n` pièces, dix fois le prix de référence : le même plafond qu'au marché. */
  usual(id, n) {
    const h = this.d.economy.market_hold, item = this.item(id);
    return n * (item.npc_reference_gold ? item.npc_reference_gold * h.reference_mult : h.rarity_gold[item.rarity] + (item.tempered_gold || 0) * h.reference_mult);
  }
  _over(id, n, gold, before) {
    const h = this.d.economy.market_hold, rare = x => !this.item(x).npc_reference_gold, found = new Set(before.map(x => x[1]).filter(rare));
    if (rare(id) && !found.has(id) && found.size + 1 <= h.pair_first_sales) return 0;
    return Math.max(0, gold - Math.floor(this.usual(id, n) / h.reference_mult));
  }
  fill(oid, qty, price, courier = 0) {
    const row = this.s.orders[oid], h = this.d.economy.market_hold;
    need(row, "Cette commande est terminée");
    this.allowed(row);
    need(row.price === price, "Le prix a changé");
    need(whole(qty) <= row.qty, "On n’en demande pas autant");
    this._courier(row.city, courier, this.carried());
    const gold = qty * price, before = (this.s.traded[row.owner] || []).filter(x => x[0] > this.s.now - 24 * h.pair_days);
    let made = row.item, over;
    if (made) { over = this._over(made, qty, gold, before); this.take(made, qty); }
    else { const r = this.ready(row.recipe, qty); made = r.output_item; over = gold; this.practise(r.profession, qty); }      // les matières et le coût d'atelier attendaient déjà au comptoir
    need(sum(before.map(x => x[2])) + over <= h.pair_free_gold, "Vous avez beaucoup échangé cette semaine, tous les deux. Laisse cette commande à quelqu’un d’autre");
    this.s.gold += gold - Math.floor((gold * this.feeBps() + 9999) / 10000);
    this.s.sales = [this.week, this.sold() + 1];
    this.s.traded[row.owner] = [...before, [this.s.now, made, over]];
    this._known(row.owner, row.level, made, row.city);
    row.qty -= qty;
  }

  // -- l'enseigne ------------------------------------------------------------------------------------
  _known(customer, level, id, city) {
    const r = this.c.signs, recipe = this.recipeOf[split(id)[0]];
    if (!recipe || this.skill(recipe.profession) < Math.max(r.min_skill, recipe.min_skill)) return;
    this.s.hung = city;
    if (this.s.met[customer] === undefined && level >= r.customer_level) { this.s.met[customer] = this.s.now; this.s.people++; }
  }
  ranks() { return this.c.signs.ranks.filter(r => this.s.people >= r.people); }
  carried() { return this.ranks().some(r => r.carried); }

  // -- ses propres commandes ---------------------------------------------------------------------------
  dearest(id) { return this.usual(id, 1); }
  dearestCraft(r) { return Math.floor(this.usual(r.output_item, r.output_qty) / this.d.economy.market_hold.reference_mult); }
  _post(row, to, gold, goods) {
    const city = this.here(), r = this.c.orders;
    need(Object.keys(this.s.mine).length < r.open_max, "Tu as trop de commandes en cours");
    if (to !== null) { need(this.luck.takes(to), "Cette personne ne prend pas de commande"); row = { ...row, to, alone: this.s.now + r.first_look_h }; }
    this.pay(this.d.economy.market_listing_fee_gold);
    this.pay(gold);
    for (const [i, n] of goods) this.take(i, n);
    const oid = "m" + ++this.s.serial;
    this.s.mine[oid] = { ...row, city, until: this.s.now + 24 * r.days, gold, goods: Object.fromEntries(goods) };
    return oid;
  }
  seek(id, qty, price, to = null) {
    const item = this.item(id);
    need(item && item.tradable, "Cet objet ne se vend pas");
    whole(qty, 1, this.c.orders.qty_max);
    need(whole(price) <= this.dearest(id), "À ce prix-là, passe par le marché");
    return this._post({ item: id, qty, price }, to, qty * price, []);
  }
  commission(recipe_id, count, reward, to = null) {
    const r = this.d.recipes[recipe_id];
    need(r, "Recette inconnue");
    need(this.item(r.output_item).tradable, "Cet objet ne se confie pas");
    whole(count, 1, 50);
    need(whole(reward, 0) <= this.dearestCraft(r), "Une façon ne se paie pas plus cher que l’objet");
    return this._post({ recipe: recipe_id, qty: count, price: reward }, to, (reward + r.fee_gold) * count, r.inputs.map(i => [i.item_id, i.qty * count]));
  }
  out(row) { return row.item || this.d.recipes[row.recipe].output_item; }
  arrived(row) { return row.goods[this.out(row)] || 0; }
  /* Fait du monde : quelqu'un d'autre a livré `n` pièces, ou `n` fournées. */
  arrive(oid, n) {
    const row = this.s.mine[oid], r = this.d.recipes[row.recipe];
    row.gold -= n * (row.price + (r ? r.fee_gold : 0));
    for (const i of r ? r.inputs : []) row.goods[i.item_id] -= i.qty * n;
    row.goods[this.out(row)] = this.arrived(row) + n * (r ? r.output_qty : 1);
    row.qty -= n;
  }
  _own(oid, courier) { const row = this.s.mine[oid]; need(row, "Cette commande est terminée"); this._courier(row.city, courier, false); return row; }
  _close(oid, row) {
    const got = Object.fromEntries(Object.entries(row.goods).filter(([, n]) => n));
    for (const [i, n] of Object.entries(got)) this.put(i, n);
    this.s.gold += row.gold;
    delete this.s.mine[oid];
    return got;
  }
  collect(oid, courier = 0) {
    const row = this._own(oid, courier), id = this.out(row), n = this.arrived(row);
    if (row.qty === 0 || this.s.now >= row.until) return this._close(oid, row);
    need(n, "Rien n’est encore arrivé");
    this.put(id, n);
    row.goods[id] = 0;
    return { [id]: n };
  }
  cancel(oid, courier = 0) { return this._close(oid, this._own(oid, courier)); }
}

if (typeof module !== "undefined") module.exports = { Atelier, Refused, COMMANDS, gesture, split, named, need, sum };
