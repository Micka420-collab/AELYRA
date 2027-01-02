"use strict";
/* Les écrans de l'établi jouable. Les règles sont dans regles.js, le monde inventé dans monde.js, le dessin dans
   scene.js : ici, on montre l'état et on transmet les gestes. Tout texte venu des données passe par esc().
   tests/estate/test_etabli.py dessine chaque écran et chaque feuille tout au long d'une partie, sans navigateur. */
if (typeof require !== "undefined") Object.assign(globalThis, require("./regles.js"), require("./monde.js"));

const $ = (q, el = document) => el.querySelector(q);
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const num = n => new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 }).format(n);
const plural = (n, one, many = one + "s") => `${num(n)} ${n < 2 ? one : many}`;
const cap = s => s[0].toUpperCase() + s.slice(1);
const KEY = "aelyra-etabli", TABS = ["trempe", "etabli", "halles", "commandes", "chasse"];
const TIMES = ["Pas encore trempée", "Trempée une fois", "Trempée deux fois", "Trempée trois fois", "Trempée quatre fois", "Trempée cinq fois"];
const OF = { forge: "de la forge", woodwork: "du bois", alchemy: "de l’alchimie", cooking: "de la cuisine" };
const WORDS = ["zéro", "une", "deux", "trois", "quatre", "cinq"];                                            // des coutures, des villes, des fois
const she = s => s.replace(/un$/, "une");                                                                 // « commun » pour un objet, « commune » pour une pièce
const of = name => /^[aeiouyhàâäéèêëîïôöùûüœæ]/i.test(name) ? `d’${name}` : `de ${name}`;
const SEAM = { marine: "#3fb6d9", noon_gold: "#ffd35a", pale_hemp: "#e9dcb4", ember: "#ff7a2e", twin_pearl: "#e6a8e8" };

class Ecran {
  constructor(facts, saved) {
    this.f = facts; this.d = facts.rules; this.p = facts.places; this.ui = { tab: "trempe", trade: "alchemy", kind: "blade", times: 1, sure: null, guess: [], last: null, most: 8 };
    this.load(saved);
    this.sons = new Sons(facts.sounds, this.ui.quiet);
    this.scene = new Scene($("#toile"), facts.images, id => this.sign(id));
    this.scene.ring = (...x) => this.sons.play(...x);
    this.listen();
    this.place(true);
    this.render();
    this.scene.start();
  }
  /* Reprend une partie gardée, ou en ouvre une neuve. Une partie trop vieille ou abîmée ne bloque jamais la page : on repart à neuf. */
  load(saved) {
    if (saved && saved.k === 1) try { return this._load(saved); } catch (e) { console.error(e); }
    this._load(null);
  }
  _load(saved) {
    this.m = new Monde(this.d, this.p, saved); this.a = this.m.a;
    if (!saved) return;
    const was = saved.ui || {}, fits = { tab: TABS.includes(was.tab), trade: was.trade in OF, kind: was.kind in this.p.classes, most: was.most > 0, quiet: was.quiet === true };
    this.need = this.begun ? this.wanted() : new Set();
    if (this.begun) for (const tab of TABS) this[tab]();                                                // les cinq pages, composées une fois à blanc : ce qui manque se voit ici
    for (const k of Object.keys(fits)) if (fits[k]) this.ui[k] = was[k];
  }
  state() { return { ...this.m.save(), ui: { tab: this.ui.tab, trade: this.ui.trade, kind: this.ui.kind, most: this.ui.most, quiet: this.ui.quiet } }; }
  keep() { try { localStorage.setItem(KEY, JSON.stringify(this.state())); } catch (e) { /* pas de place ou pas le droit : on joue quand même */ } }
  get begun() { return Boolean(this.m.v.main); }
  /* Ce qu'on vient d'obtenir est encore sur la table : la scène ne repasse pas à la ville. */
  get shown() { const { tab, last, made, loot } = this.ui; return Boolean(tab === "chasse" && last || tab === "etabli" && (made || loot)); }

  // -- petites pièces ---------------------------------------------------------------------
  sign(id) { const i = this.d.items[split(id)[0]] || {}, g = this.d.gear[split(id)[0]]; return g ? g.slot === "feet" ? "Botte" : g.slot === "weapon" ? "Epee" : "Armure" : { housing: "Maison", pen: "Maison", mount_skin: "Selle", mount_gear: "Selle", mount_evolution: "Etoile", relic: "Relique", consumable: "Fiole" }[i.category] || "Ranger"; }
  /* Une image d'objet, prise sur la planche. */
  ic(id) {
    const s = this.f.images.small, base = split(id)[0], at = s.at[base];
    if (!at) return this.sg(this.sign(id), "objet");
    return `<span class="objet" style="background-size:${s.wide * 100}% ${s.rows * 100}%;background-position:${at[0] / s.side / (s.wide - 1) * 100}% ${at[1] / s.side / (s.rows - 1) * 100}%"></span>`;
  }
  sg(name, more = "") { const s = this.f.images.signs, at = s.at[name]; return `<span class="signe ${more}" style="background-size:${s.wide * 100}% ${s.rows * 100}%;background-position:${at[0] / s.side / (s.wide - 1) * 100}% ${at[1] / s.side / (s.rows - 1) * 100}%"></span>`; }
  does(act, args = []) { return `data-do="${act}" data-a='${esc(JSON.stringify(args))}'`; }
  /* Un bouton. `why` : ce qui l'empêche, dit à qui le touche. */
  btn(label, act, args = [], { kind = "", why = "" } = {}) { return `<button type="button" class="b ${kind}" ${this.does(act, args)}${why ? ` aria-disabled="true" data-why="${esc(why)}"` : ""}>${label}</button>`; }
  /* Une case d'objet : l'image, le compte, et ce qui manque. Elle ouvre la fiche. */
  cell(id, n, need = 0, more = "") {
    const i = this.a.item(id), lacks = need > n, text = need ? `${num(n)}/${num(need)}` : n > 1 ? num(n) : "";
    return `<button class="case r-${i.rarity} ${lacks ? "manque" : ""} ${more}" ${this.does("ouvre", ["objet", id])} aria-label="${esc(i.name)}${need ? `, ${num(n)} sur ${num(need)}` : n > 1 ? `, ${num(n)}` : ""}">${this.ic(id)}${text ? `<b>${text}</b>` : ""}${this.need.has(id) && !need ? '<i class="etoile"></i>' : ""}</button>`;
  }
  /* Une ligne de liste : image, deux lignes de texte, et ce qu'on y fait. */
  row(pic, title, text, side = "", more = "") { return `<li class="ligne ${more}">${pic}<div><h3>${title}</h3>${text ? `<p>${text}</p>` : ""}</div>${side ? `<div class="gestes">${side}</div>` : ""}</li>`; }
  pile(goods, sep = " et ") { return Object.entries(goods).map(([i, n]) => `${n > 1 ? num(n) + " × " : ""}${esc(this.a.item(i).name)}`).join(sep); }
  cells(goods, times = 1, have = true) { return `<span class="cases">${Object.entries(goods).map(([i, n]) => this.cell(i, have ? this.a.count(i) : n * times, have ? n * times : 0)).join("")}</span>`; }
  steps(value, low, high, act) { return `<div class="compte"><button ${this.does(act, [-1])} aria-label="Moins" ${value <= low ? 'aria-disabled="true"' : ""}>−</button><output>${num(value)}</output><button ${this.does(act, [1])} aria-label="Plus" ${value >= high ? 'aria-disabled="true"' : ""}>+</button></div>`; }
  who(id) { return esc(this.p.npcs[id].name); }
  city(id) { return esc(this.d.cities[id].name); }

  /* Ce qui manque pour la prochaine trempe, matières comprises : ces objets portent une étoile partout. */
  wanted() {
    const out = new Set(), a = this.a, dig = (id, n, deep) => {
      const lack = n - a.count(id), r = a.recipeOf[id];
      if (lack <= 0) return;
      out.add(id);
      if (r && deep < 4) for (const x of r.inputs) dig(x.item_id, x.qty * Math.ceil(lack / a.yields(r)), deep + 1);
    };
    try { for (const [i, n] of Object.entries(a.step(this.m.v.main).asks)) dig(i, n, 0); } catch (e) { /* plus rien à tremper */ }
    return out;
  }

  // -- dessiner -------------------------------------------------------------------------------
  render() {
    const s = this.a.s, { tab } = this.ui, focus = this.focus() || this.lost;
    this.need = this.begun ? this.wanted() : new Set();
    document.body.className = this.begun ? this.busy || tab === "trempe" || tab === "etabli" && s.open || this.shown ? "jeu" : "jeu court" : "debut";
    for (const el of document.querySelectorAll(".signe[data-signe]")) { el.outerHTML = this.sg(el.dataset.signe); }
    if (this.begun) {
      $("#ville").textContent = this.d.cities[s.city].name; $("#heure").textContent = `Jour ${Math.floor(s.now / 24) + 1}, ${Math.floor(s.now % 24)} h`;
      $("#or").innerHTML = `${this.sg("Pieces")}<b>${num(s.gold)}</b><span class="lu"> or</span>`;
    }
    for (const b of $("#onglets").children) b.setAttribute("aria-current", String(JSON.parse(b.dataset.a)[0] === tab));
    $("#son").setAttribute("aria-pressed", String(!this.ui.quiet));
    $("#suite").innerHTML = this.busy ? this.caption || "" : this.begun ? this.suite() : "";
    $("#page").innerHTML = this.begun ? this[tab]() : this.debut();
    if (this.sheet) $("#contenu").innerHTML = `<button class="ferme" data-do="ferme" aria-label="Fermer">×</button>${this["f_" + this.sheet[0]](...this.sheet.slice(1))}`;
    this.lost = this.back(focus) ? null : focus;
    this.show();
  }
  /* Au clavier, on reste où l'on était : le même bouton après un nouveau dessin, sinon celui qui dit la suite. */
  focus() { const el = document.activeElement; return el && el.dataset && el.dataset.do ? [el.dataset.do, el.dataset.a] : null; }
  back(pair) {
    if (!pair) return true;
    const el = [...document.querySelectorAll("[data-do]")].find(x => x.dataset.do === pair[0] && x.dataset.a === pair[1]) || !this.busy && !this.sheet && $("#suite .b");
    if (el) el.focus({ preventScroll: true });
    return Boolean(el);
  }
  /* Ce que la scène montre quand rien ne s'y joue. */
  show() {
    if (this.busy) return;
    const { scene, ui, a, m } = this, o = a.s.open;
    scene.at(a.s.city, this.begun ? a.s.now % 24 : 17);
    if (!this.begun) { scene.wear(m.lent(ui.kind), 0, 5); scene.show("arme"); return this.title(""); }
    const [base, tier] = split(m.v.main);
    scene.wear(base, tier, a.most(a.item(base)));
    if (ui.tab === "etabli" && o) { scene.work(this.job(o)); this.title(""); }
    else if (ui.tab === "trempe") { scene.show("arme"); this.title(""); }
    else if (this.shown) { this.title(""); }
    else { scene.show("ville"); this.title(this.d.cities[a.s.city].name); }
    $("#toile").setAttribute("aria-label", ui.tab === "trempe" ? `${a.item(base).name}. ${TIMES[tier]}.` : o && ui.tab === "etabli" ? `La matière est ${a.mood(o.mood).name}. Forme ${o.form} sur ${o.need}, soin ${o.care}.` : `${this.d.cities[a.s.city].name}, sur le dos de son titan`);
  }
  title(text) { const el = $("#titre"); if (el.textContent !== text) { el.textContent = text; el.classList.remove("vient"); void el.offsetWidth; el.classList.add("vient"); } }
  /* Un mot en passant. Une feuille ouverte cache et rend muet tout le reste : le mot se pose alors dedans. */
  say(text, bad = false) { const el = $("#dit"), box = $("#feuille"), home = box.open ? box : document.body; if (el.parentNode !== home) home.append(el); el.textContent = text; el.className = bad ? "la non" : "la"; clearTimeout(this.hush); this.hush = setTimeout(() => { el.className = ""; }, 3200 + text.length * 35); }
  top() { scrollTo({ top: 0, behavior: this.scene.calm ? "auto" : "smooth" }); }
  place() { this.sons.place(this.a.s.city); }

  // -- « Et maintenant ? » ------------------------------------------------------------------------
  suite() {
    const n = this.m.next();
    if (this.a.s.open && this.ui.tab === "etabli") return "";
    if (!n) { const k = WORDS[split(this.m.v.main)[1]]; return `<div><h2>Et maintenant ?</h2><p>${cap(k)} coutures, ${k} villes. Elle bat ${k} fois, puis elle se tait.</p></div>${this.btn("Une autre arme", "ouvre", ["encore"])}`; }
    const label = { temper: "Tremper", fight: "Y aller", travel: "Partir", sleep: "Dormir", buy: "Acheter", swap: "Troquer", fill: "Livrer", seek: "Commander", collect: "Prendre", undo: "Démonter", craft: "Voir" }[n.act && n.act[0]] || "Voir";
    return `<div><h2>Et maintenant ?</h2><p>${esc(n.text)}.</p></div>${n.act || n.tab !== this.ui.tab ? this.btn(label, "suite") : ""}`;
  }

  // -- avant de commencer ----------------------------------------------------------------------------
  debut() {
    const kind = this.ui.kind, id = this.m.lent(kind), i = this.d.items[id];
    return `<div class="accueil"><h1>L’Établi des titans</h1>
      <p class="chapeau">Une arme, cinq villes, cinq coutures de lumière. Choisis celle qu’on te prête, et va la faire tremper.</p>
      <div class="armes" role="radiogroup" aria-label="L’arme prêtée">${Object.keys(this.p.classes).map(k => { const w = this.m.lent(k); return `<button role="radio" aria-checked="${k === kind}" ${this.does("choisit", [k])}>${this.ic(w)}<span>${esc(this.p.classes[k])}</span></button>`; }).join("")}</div>
      <p class="choix"><b>${esc(i.name)}</b><span>${esc(cap(this.p.rarities[i.rarity]))}, prêtée le temps de l’essai</span></p>
      ${this.btn("Prendre cette arme", "commence", [], { kind: "jade" })}
      <p class="petit">Les règles sont celles du jeu. La chasse, le port et les autres joueurs sont inventés pour l’essai. ${this.btn("En savoir plus", "ouvre", ["apropos"], { kind: "lien" })}</p></div>`;
  }

  // -- tremper ---------------------------------------------------------------------------------------------
  trempe() {
    const { a, d, m } = this, id = m.v.main, [base, tier] = split(id), it = d.items[base], most = a.most(it), t = d.crafts.temper, mine = a.s.firsts["temper:" + base];
    const rows = t.tiers.slice(0, most).map(x => {
      const done = x.tier <= tier, now = x.tier === tier + 1;
      return `<li class="${done ? "fait" : now ? "la" : ""}" style="--fil:${SEAM[x.seam]}"><span class="point" aria-hidden="true"></span><div><h3>${esc(x.name)}<small>${this.city(x.city)}, ${this.who(x.npc)}</small></h3>${now ? this.etape(id, x) : done ? "" : `<p class="petit">${esc(d.items[x.component].name)}, ${plural(x.threads, "fil")}${x.beats ? `, ${plural(x.beats, "battement")}` : ""}</p>`}</div></li>`;
    }).join("");
    const others = Object.keys(a.s.bag).filter(i => d.gear[split(i)[0]] && i !== id).sort((x, y) => a.threads(y) - a.threads(x));
    return `<section><h2>${esc(it.name)}</h2><p class="sous">${TIMES[tier]}${tier ? `, ${num(tier * d.equipment.temper.per_tier * 100)} % plus forte` : ""}. ${tier >= most ? "Elle a toutes ses coutures." : most < 5 ? `Une pièce ${esc(she(this.p.rarities[it.rarity]))} s’arrête à ${num(most)}.` : "Elle peut l’être cinq fois."}</p>
      <ol class="trempes">${rows}</ol>${tier >= most ? `<p class="carte">Plus une couture à poser. ${mine && mine[0] === "moi" ? "Ton nom est gravé à côté du sien." : ""}</p>` : ""}</section>
      ${others.length ? `<section><h2>Tes autres pièces</h2><p class="sous">${esc(d.crafts.undo.text)}</p><ul class="liste">${others.map(i => this.piece(i)).join("")}</ul></section>` : ""}
      ${m.v.filled || tier >= most ? "" : `<section class="carte"><h3>Pressé ?</h3><p>De quoi faire les cinq trempes tout de suite, et deux mille pièces d’or. Ce n’est pas le jeu, c’est l’essai.</p>${this.btn("Remplir le sac", "remplir")}</section>`}`;
  }
  etape(id, x) {
    const { a, d } = this, s = a.step(id), lacks = Object.entries(s.asks).filter(([i, n]) => a.count(i) < n), here = a.s.city === s.city, poor = a.s.gold < s.fee;
    const go = here ? this.btn(`Tremper, ${num(s.fee)} or`, "tremper", [], { kind: "jade", why: lacks.length ? `Il te manque : ${lacks.map(([i, n]) => `${num(n - a.count(i))} ${a.item(i).name}`).join(", ")}` : poor ? `Il te manque ${num(s.fee - a.s.gold)} or` : "" }) : this.btn(`Aller ${AT[s.city]}`, "va", [s.city], { kind: lacks.length || poor ? "" : "jade" });
    return `<p>${esc(x.text)}</p>${this.cells(s.asks)}<p class="petit">${lacks.length ? "Touche ce qui manque pour savoir où le trouver." : poor ? `Il te manque ${num(s.fee - a.s.gold)} or.` : here ? `${this.who(x.npc)} t’attend.` : `Tout est prêt. ${this.who(x.npc)} t’attend ${AT[s.city]}, pour ${num(s.fee)} or.`}${x.tier === d.crafts.temper.together.tier && here ? ` ${this.btn(a.s.together ? "Vous êtes deux : moitié prix" : "Venir avec quelqu’un : moitié prix", "ensemble", [], { kind: "lien" })}` : ""}</p>${go}`;
  }
  piece(id) {
    const { a, d } = this, [base, tier] = split(id), i = a.item(id), n = a.count(id), old = d.starters.includes(base), sure = this.ui.sure === id, got = a.threads(id);
    return this.row(this.cell(id, n), esc(i.name), old ? "Elle t’a vu commencer : elle ne se démonte pas." : `${esc(cap(she(this.p.rarities[i.rarity])))}${tier ? ", " + TIMES[tier].toLowerCase() : ""}${d.gear[base].class_id ? `. ${esc(this.p.classes[d.gear[base].class_id] || "")}` : ""}`,
      this.btn("Choisir", "prend", [id]) + (old ? "" : this.btn(sure ? `Oui, pour ${plural(got, "fil")}` : `Démonter, ${plural(got, "fil")}`, "demonte", [id], { kind: sure ? "vif" : "" })), "piece");
  }

  // -- l'établi ------------------------------------------------------------------------------------------------
  etabli() {
    const { a, d, ui } = this;
    if (a.s.open) return this.ouvrage(a.s.open);
    const trade = ui.trade, level = a.skill(trade), made = a.s.made[trade] || 0, next = 5 * level * level;
    const state = r => a.skill(r.profession) < r.min_skill ? 3 : r.inputs.every(i => a.count(i.item_id) >= i.qty) ? 0 : this.need.has(r.output_item) ? 1 : 2;
    const list = Object.values(d.recipes).filter(r => r.profession === trade).map(r => [state(r), r]).sort((x, y) => x[0] - y[0] || this.need.has(y[1].output_item) - this.need.has(x[1].output_item) || x[1].min_skill - y[1].min_skill || d.items[x[1].output_item].name.localeCompare(d.items[y[1].output_item].name, "fr"));
    const made_here = d.crafts.work.cities[a.s.city], p = a.lostIn(a.s.city);
    return `<section>${ui.made ? this.fini(ui.made) : ""}<h2>L’établi</h2>
      <div class="puces" role="group" aria-label="Métiers">${Object.keys(this.p.trades).map(t => `<button aria-pressed="${t === trade}" ${this.does("metier", [t])}>${esc(this.p.trades[t])} <b>${a.skill(t)}</b></button>`).join("")}</div>
      <p class="sous">${esc(this.p.trades[trade])} ${level}. Encore ${plural(next - made, "pièce")} pour passer au niveau ${level + 1}. ${made_here === trade ? `${this.city(a.s.city)} est la ville de ce métier : un ouvrage soigné y dure un geste de plus.` : ""}</p>
      <ul class="liste">${list.map(([k, r]) => this.recette(r, k)).join("")}</ul></section>
      <section class="carte"><h3>${esc(p.name)}</h3><p>${esc(p.text)}</p>${a.s.known[p.id] !== undefined ? "<p>Tu connais ce procédé : chaque fournée donne une pièce de plus.</p>" : this.btn("Chercher ce procédé perdu", "ouvre", ["procede"])}</section>`;
  }
  recette(r, k) {
    const { a } = this, i = a.item(r.output_item), lacks = r.inputs.filter(x => a.count(x.item_id) < x.qty), n = a.yields(r);
    return `<li class="ligne ouvre ${k === 0 ? "pret" : ""}"><button ${this.does("ouvre", ["recette", r.id])}><span class="case r-${i.rarity}">${this.ic(r.output_item)}${n > 1 ? `<b>${n}</b>` : ""}${this.need.has(r.output_item) ? '<i class="etoile"></i>' : ""}</span><span><b>${esc(i.name)}</b><small>${k === 3 ? `Il faut ${esc(this.p.trades[r.profession])} ${r.min_skill}` : k === 0 ? "Tu as tout ce qu’il faut" : `Il manque ${lacks.slice(0, 2).map(x => esc(a.item(x.item_id).name)).join(", ")}${lacks.length > 2 ? "…" : ""}`}</small></span></button></li>`;
  }
  job(o) { const r = this.d.recipes[o.recipe]; return { trade: r.profession, mood: o.mood, item: r.output_item, form: o.form, care: o.care, need: o.need, hold: o.hold, most: Math.max(this.ui.most, o.hold), ghost: null, marks: this.d.crafts.work.grades.slice(1).map(g => [g.care, g.name]) }; }
  ouvrage(o) {
    const { a, d } = this, w = d.crafts.work, r = d.recipes[o.recipe], mood = a.mood(o.mood), next = a.mood(o.next), sig = w.signatures[r.profession], rank = a.grade(o);
    const gestures = [...w.gestures, { id: "sign", ...sig }].map((x, k) => {
      const v = a.would(x.id), f = v.form - o.form, c = v.care - o.care, worth = [f ? `forme ${f > 0 ? "+" : "−"}${Math.abs(f)}` : "", c ? `soin ${c > 0 ? "+" : "−"}${Math.abs(c)}` : ""].filter(Boolean).join(", ") || (x.id === "rest" ? "l’humeur d’après sera bonne" : x.fresh ? "deux bonnes humeurs" : "rien, cette fois"), off = x.id === "sign" && o.signed;
      return `<button class="geste" ${this.does("geste", [x.id])} data-ghost='${JSON.stringify({ form: v.form, care: v.care })}'${off ? ' aria-disabled="true" data-why="Ce geste ne se fait qu’une fois par ouvrage"' : ""}><b>${esc(x.name)}</b><small>${off ? "déjà fait" : esc(worth)}</small><kbd aria-hidden="true">${k + 1}</kbd></button>`;
    }).join("");
    return `<section class="ouvrage"><h2>${esc(a.item(r.output_item).name)}${o.count > 1 ? `, ${plural(o.count, "fournée")}` : ""}</h2>
      <p class="humeur"><b>La matière est ${esc(mood.name)}.</b> ${esc(mood.text)} <span>Ensuite, elle sera ${esc(next.name)}.</span></p>
      <div class="gestes4">${gestures}</div>
      <div class="nombre"><span>Encore ${plural(o.hold, "geste")}</span>${this.btn(`Finir : ${esc(w.grades[rank].name)}`, "finit", [], { kind: rank ? "vif2" : "" })}</div>
      <p class="petit">Après le dernier geste, la matière refroidit et l’ouvrage se finit tout seul. Le même geste deux fois de suite perd ${plural(w.again, "point")}.</p></section>`;
  }
  /* Le résultat du dernier ouvrage soigné. */
  fini(x) {
    const g = this.d.crafts.work.grades.find(y => y.id === x.grade);
    return `<div class="carte fini"><h2>${esc(cap(g.name))}</h2><p>${esc(g.text)}</p><p>${this.pile({ [x.item]: x.qty })}${Object.keys(x.back).length ? `, et il te reste ${this.pile(x.back, ", ")}` : ""}.</p>${x.first ? "<p>Premier chef-d’œuvre de cette recette : ton nom est gravé.</p>" : ""}${this.btn("Poser", "pose")}</div>`;
  }

  // -- les halles ---------------------------------------------------------------------------------------------------
  halles() {
    const { a, d } = this, city = a.s.city, c = d.crafts.stalls, keeper = c.cities[city].npc, rank = a.rank(city), have = a.s.esteem[city] || 0, next = c.ranks[rank], left = a.swaps(city), used = a._used()[1];
    const rows = a.today(city).map(r => {
      const favour = "esteem" in r, lacks = Object.entries(r.ask).some(([i, n]) => a.count(i) < n), most = Math.min(favour ? c.times_per_request - (used[r.id] || 0) : left, ...Object.entries(r.ask).map(([i, n]) => Math.floor(a.count(i) / n)));
      const why = lacks ? "Il te manque ce qu’on demande" : favour && most <= 0 ? "C’est gentil, mais on en a assez pour aujourd’hui" : !favour && left <= 0 ? "Le comptoir a assez troqué avec toi aujourd’hui" : "";
      return `<li class="troc ${favour ? "service" : ""}"><p>${favour ? `<b>Un service, ${r.esteem} d’estime. </b>` : ""}${esc(r.text)}</p><div class="balance">${this.cells(r.ask)}<span class="signe-troc">${this.sg("Troc")}</span>${this.cells(r.give, 1, false)}<div class="gestes">${this.btn(favour ? "Offrir" : "Troquer", "troque", [r.id, 1], { why })}${most > 1 ? this.btn(`× ${most}`, "troque", [r.id, most]) : ""}</div></div></li>`;
    }).join("");
    const shop = Object.keys(d.items).filter(i => this.m.price(i) && ["consumable", "ingredient", "feed", "tool"].includes(d.items[i].category)).sort((x, y) => this.need.has(y) - this.need.has(x) || (d.items[x].category === "ingredient" ? 0 : 1) - (d.items[y].category === "ingredient" ? 0 : 1) || this.m.price(x) - this.m.price(y));
    return `<section><h2>Le comptoir ${esc(of(this.p.npcs[keeper].name))}</h2><p class="sous">${esc(c.text)}</p>
      <div class="jauge" style="--part:${next ? have / next.esteem : 1}"><b>${rank ? esc(c.ranks[rank - 1].name) : "On ne te connaît pas encore"}</b><span>${next ? `${num(have)} sur ${num(next.esteem)} d’estime` : `${num(have)} d’estime`}</span></div>
      ${rank ? `<p class="petit">${esc(c.ranks[rank - 1].text)}</p>` : ""}${a._best(city, "gift", false) ? this.btn("Prendre la pièce de la semaine", "cadeau", [], { kind: "jade", why: a.s.gifts[city] === a.week ? "Reviens la semaine prochaine" : "" }) : ""}
      <p class="petit">${left ? `Tu peux encore troquer ${num(left)} fois ici aujourd’hui.` : "Assez troqué pour aujourd’hui. Les étals changent chaque matin."}</p><ul class="liste">${rows}</ul></section>
      <section><h2>Le port</h2><p class="sous">Il vend le tout-venant, au prix de tout le monde.</p><div class="etal">${shop.map(i => `<span>${this.cell(i, 1)}<small>${num(this.m.price(i))} or</small></span>`).join("")}</div></section>`;
  }

  // -- les commandes -----------------------------------------------------------------------------------------------------
  commandes() {
    const { a, d, m } = this, s = a.s, here = Object.values(s.orders).filter(r => r.city === s.city && r.qty > 0 && s.now < r.until).sort((x, y) => Boolean(y.yours) - Boolean(x.yours) || Boolean(a.why(x)) - Boolean(a.why(y)) || y.price * y.qty - x.price * x.qty);
    const mine = Object.entries(s.mine), g = d.crafts.signs, rank = a.ranks().at(-1), next = g.ranks.find(r => s.people < r.people);
    return `<section><h2>${esc(cap(AT[s.city]))}, on demande</h2>${here.length ? `<ul class="liste">${here.map(r => this.demande(r)).join("")}</ul>` : '<p class="sous">Personne ne demande rien ici. Ça ne dure jamais.</p>'}</section>
      <section><h2>Tes commandes</h2>${mine.length ? `<ul class="liste">${mine.map(([oid, r]) => this.mienne(oid, r)).join("")}</ul>` : `<p class="sous">${esc(d.crafts.orders.text)}</p>`}${this.btn("Passer commande", "ouvre", ["commande"], { kind: "jade" })}</section>
      <section><h2>${rank ? esc(rank.name) : "Ton enseigne"}</h2><p class="sous">${rank ? esc(rank.text) : esc(g.text)}</p><div class="jauge" style="--part:${next ? s.people / next.people : 1}"><b>${plural(s.people, "personne servie", "personnes servies")}</b><span>${next ? `« ${esc(next.name)} » à ${num(next.people)}` : "Tout le monde te connaît"}</span></div>
        <h3>Ceux qu’on recommande</h3><ul class="liste">${CRAFTERS.map(c => this.row(`<span class="case">${this.sg({ forge: "Enclume", woodwork: "Ranger", alchemy: "Fiole", cooking: "Foyer" }[c.trade])}</span>`, esc(c.name), `${esc(this.p.trades[c.trade])} ${c.skill}, ${esc(AT[c.city])}. ${plural(c.people, "personne servie", "personnes servies")}`, this.btn("Demander", "ouvre", ["commande", c.id]))).join("")}</ul></section>
      ${m.v.news.length ? `<section><h2>On raconte</h2><ul class="bruits">${m.v.news.slice(-5).reverse().map(x => `<li>${esc(x)}</li>`).join("")}</ul></section>` : ""}`;
  }
  demande(r) {
    const { a, d } = this, made = a.out(r), why = a.why(r), have = r.recipe ? r.qty : Math.min(r.qty, a.count(made)), i = a.item(made), net = Math.floor(r.price * (1 - a.feeBps() / 10000));
    const text = r.recipe ? `${esc(r.owner)} a laissé de quoi en faire ${num(r.qty)}. ${num(r.price)} or la façon.` : `${esc(r.owner)} en cherche ${num(r.qty)}, à ${num(r.price)} or pièce. Tu en as ${num(a.count(made))}.`;
    return this.row(this.cell(made, r.recipe ? d.recipes[r.recipe].output_qty * r.qty : r.qty), esc(i.name), `${r.yours ? "<b>C’est toi qu’on demande. </b>" : ""}${text}${why ? ` <em>${esc(why)}.</em>` : ""}`,
      this.btn(r.recipe ? "Faire" : "Livrer", "livre", [r.id, 1], { why: why || (have < 1 ? `Il te manque : ${i.name}` : "") }) + (have > 1 && !why ? this.btn(`Les ${num(have)}`, "livre", [r.id, have]) : ""), net ? "" : "maigre");
  }
  mienne(oid, r) {
    const { a } = this, made = a.out(r), came = a.arrived(r), here = r.city === a.s.city, way = a.way(r.city), over = a.s.now >= r.until, c = CRAFTERS.find(x => x.id === r.to);
    return this.row(this.cell(made, came || 1), esc(a.item(made).name), `${came ? `${num(came)} t’attend${came > 1 ? "ent" : ""} ${esc(AT[r.city])}.` : over ? "Personne n’a répondu." : `${c && a.s.now < r.alone ? esc(c.name) + " y travaille" : "On y travaille"}, ${esc(AT[r.city])}.`} ${r.qty ? `Encore ${num(r.qty)} à venir.` : ""}`,
      came || over ? this.btn(here ? "Prendre" : `Par coursier, ${way} or`, "recoit", [oid], { kind: here ? "jade" : "" }) : this.btn("Annuler", "annule", [oid]));
  }

  // -- la chasse ------------------------------------------------------------------------------------------------------------
  chasse() {
    const { m, ui } = this, want = h => Object.keys(m.yieldOf[h.id].items).filter(i => this.need.has(i)).length + (this.need.has("loose_thread") && m.yieldOf[h.id].thread >= 1 ? 1 : 0);
    const card = h => {
      const y = m.yieldOf[h.id], goods = Object.entries(y.items).sort((a, b) => this.need.has(b[0]) - this.need.has(a[0]) || b[1] - a[1]).slice(0, 4), wait = h.boss ? m.wait(h.id) : 0;
      return `<li class="ligne lieu ${want(h) ? "utile" : ""}"><div><h3>${esc(h.name)}<small>${h.boss ? `${esc(h.place)}, ` : ""}niveau ${h.level}</small></h3><span class="cases petites">${goods.map(([i]) => this.cell(i, 1)).join("")}</span></div><div class="gestes">${this.btn(wait ? `Dans ${num(Math.ceil(wait))} h` : h.boss ? "Affronter" : "Une heure", "chasse", [h.id], { why: wait ? "Il n’est pas encore revenu" : "" })}</div></li>`;
    };
    const sort = rows => rows.sort((x, y) => (want(y) > 0) - (want(x) > 0) || x.level - y.level), last = ui.last && m.hunt(ui.last.id);
    return `${last ? `<section class="carte"><h3>${esc(last.name)}</h3><p>${Object.entries(ui.last.beasts).map(([n, k]) => last.boss ? "Tombé. Il reviendra demain" : `${k > 1 ? num(k) + " × " : ""}${esc(n)}`).join(", ")}. ${num(ui.last.gold)} or.</p>${ui.last.gear ? `<p>${esc(ui.last.gear)}</p>` : ""}${last.boss ? "" : this.btn("Encore une heure", "chasse", [last.id])}</section>` : ""}
      <section><h2>Une heure de chasse</h2><p class="sous">Ici, tu gagnes d’avance : on vient pour le butin. Dans le jeu, il faudra se battre. L’étoile marque ce qu’il te faut.</p><ul class="liste">${sort(this.p.hunts.filter(h => !h.boss)).map(card).join("")}</ul></section>
      <section><h2>Les boss</h2><p class="sous">Chacun laisse un battement, une fois par jour. C’est le cœur des ${WORDS[this.d.crafts.temper.tiers.filter(t => t.beats).length]} dernières trempes.</p><ul class="liste">${sort(this.p.hunts.filter(h => h.boss)).map(card).join("")}</ul></section>`;
  }

  // -- les feuilles ---------------------------------------------------------------------------------------------------------------
  head(title, text = "") { return `<h2 id="titre-feuille">${title}</h2>${text ? `<p class="sous">${text}</p>` : ""}`; }
  f_voyage() {
    const { a, d } = this, now = a.s.city;
    return `${this.head("Cinq villes, cinq titans", "Une heure de route, quand les dos se croisent.")}<ul class="villes">${Object.keys(FROM).map(c => { const t = a.tierOf[c], w = d.crafts.work.cities[c], wait = Object.values(a.s.mine).filter(r => r.city === c && a.arrived(r)).length; return `<li><button ${this.does("va", [c])} ${c === now ? 'aria-current="true"' : ""}><img src="images/${c}.webp" alt="" loading="lazy"><span><b>${this.city(c)}</b><small>${esc(t.name)}, ${this.who(t.npc)}. ${w === "together" ? "On y travaille à deux" : `Ville ${OF[w]}`}${wait ? `. ${plural(wait, "commande t’attend", "commandes t’attendent")}` : ""}</small></span></button></li>`; }).join("")}</ul>${this.btn("Dormir jusqu’à sept heures", "dort")}`;
  }
  f_sac() {
    const { a, d } = this, rows = Object.entries(a.s.bag), groups = [["Ce qui se porte", i => d.gear[split(i)[0]]], ["Pour la trempe", i => this.p.keep.includes(i)], ["Matières", i => ["resource", "ingredient", "material"].includes(a.item(i).category)], ["À manger, à boire, et le reste", () => true]], seen = new Set();
    return `${this.head("Ton sac", plural(rows.length, "objet différent", "objets différents"))}${groups.map(([name, test]) => { const mine = rows.filter(([i]) => !seen.has(i) && test(i)).sort((x, y) => a.item(x[0]).name.localeCompare(a.item(y[0]).name, "fr")); mine.forEach(([i]) => seen.add(i)); return mine.length ? `<h3>${name}</h3><span class="cases">${mine.map(([i, n]) => this.cell(i, n)).join("")}</span>` : ""; }).join("")}`;
  }
  /* La fiche d'un objet : où le trouver, comment l'avoir, à quoi il sert. */
  f_objet(id) {
    const { a, d, m } = this, [base, tier] = split(id), i = a.item(id), r = tier ? null : a.recipeOf[id], price = tier ? 0 : m.price(id), zones = m.zones(id).slice(0, 4), offers = m.offers(id), uses = Object.values(d.recipes).filter(x => x.inputs.some(y => y.item_id === id)).slice(0, 8), n = this.ui.times, temper = d.crafts.temper.tiers.find(t => t.component === id), beats = d.crafts.temper.beats, beat = beats.findIndex(b => b.item === id);
    const rows = [
      r && this.row(this.sg("Enclume", "gros"), "À fabriquer", `${esc(this.p.trades[r.profession])} ${r.min_skill}, tu es au niveau ${a.skill(r.profession)}`, this.btn("Voir", "ouvre", ["recette", r.id])),
      ...zones.map(z => { const wait = z.hunt.boss ? m.wait(z.hunt.id) : 0; return this.row(this.sg(z.hunt.boss ? "Titan" : "Patte", "gros"), esc(z.hunt.name), z.hunt.boss ? `boss, niveau ${z.hunt.level}` : `${id === "loose_thread" ? "en démontant ce qu’on y trouve, " : ""}environ ${num(Math.max(.1, Math.round(z.per * 10) / 10))} par heure`, this.btn(wait ? `Dans ${num(Math.ceil(wait))} h` : "Y aller", "chasse", [z.hunt.id], { why: wait ? "Il n’est pas encore revenu" : "" })); }),
      price && this.row(this.sg("Pieces", "gros"), "Au port", `${num(price)} or pièce`, `${this.steps(n, 1, 50, "nombre")}${this.btn(`${num(price * n)} or`, "achete", [id], { kind: "jade", why: a.s.gold < price * n ? "Or insuffisant" : "" })}`),
      ...offers.slice(0, 2).map(o => this.row(this.sg("Troc", "gros"), `Au comptoir, ${esc(AT[o.city])}`, `contre ${this.pile(o.row.ask)}`, o.city === a.s.city ? this.btn("Voir", "onglet", ["halles"]) : this.btn("Partir", "va", [o.city]))),
      id === "loose_thread" && this.row(this.sg("Epee", "gros"), "Démonter une pièce", `De ${plural(d.crafts.undo.threads.common, "fil")} pour une pièce commune à ${num(d.crafts.undo.threads.legendary)} pour une légendaire`, this.btn("Voir", "onglet", ["trempe"])),
      i.tradable && !tier && this.row(this.sg("Plume", "gros"), "Passer commande", "Quelqu’un le fera pour toi", this.btn("Demander", "ouvre", ["commande", null, id])),
    ].filter(Boolean);
    return `<div class="fiche"><span class="case grande r-${i.rarity}">${this.ic(id)}</span><div>${this.head(esc(i.name), `${esc(cap(this.p.rarities[i.rarity]))}. Tu en as ${num(a.count(id))}.`)}</div></div>
      ${temper ? `<p>C’est la pièce de la ${["première", "deuxième", "troisième", "quatrième", "cinquième"][temper.tier - 1]} trempe, ${esc(AT[temper.city])}.</p>` : beat >= 0 ? `<p>Il bat pour les pièces de niveau ${!beat ? `${beats[0].item_level} et moins` : beats[beat + 1] ? `${beats[beat - 1].item_level + 1} à ${beats[beat].item_level}` : `${beats[beat - 1].item_level + 1} et plus`}.</p>` : ""}
      ${d.gear[base] && a.count(id) ? `<p>${this.btn("Choisir cette pièce", "prend", [id])}</p>` : ""}${rows.length ? `<h3>Où le trouver</h3><ul class="liste">${rows.join("")}</ul>` : "<p>On n’en trouve plus. Garde celui que tu as.</p>"}
      ${uses.length ? `<h3>Sert à fabriquer</h3><span class="cases">${uses.map(x => this.cell(x.output_item, 1)).join("")}</span>` : ""}`;
  }
  f_recette(id) {
    const { a, d, ui } = this, r = d.recipes[id], i = a.item(r.output_item), can = Math.min(50, ...r.inputs.map(x => Math.floor(a.count(x.item_id) / x.qty))), n = Math.max(1, Math.min(ui.times, can)), w = d.crafts.work, one = i.stack_limit < 2, care = one ? 1 : Math.min(n, w.batch_max), low = a.skill(r.profession) < r.min_skill, lack = r.inputs.find(x => a.count(x.item_id) < x.qty * n);
    const why = low ? `Il faut ${this.p.trades[r.profession]} ${r.min_skill}` : lack ? `Il te manque : ${a.item(lack.item_id).name}` : a.s.gold < r.fee_gold * n ? "Or insuffisant" : "";
    return `<div class="fiche"><span class="case grande r-${i.rarity}">${this.ic(r.output_item)}</span><div>${this.head(esc(i.name), `${esc(this.p.trades[r.profession])} ${r.min_skill}. ${plural(a.yields(r), "pièce")} par fournée, ${num(r.fee_gold)} or.`)}</div></div>
      ${this.cells(Object.fromEntries(r.inputs.map(x => [x.item_id, x.qty])), n)}
      <div class="nombre"><span>${plural(n, "fournée")}, ${plural(n * a.yields(r), "pièce")}</span>${this.steps(n, 1, Math.max(1, can), "nombre")}</div>
      ${this.btn(`Fabriquer, ${num(r.fee_gold * n)} or`, "fabrique", [id, n], { why })}
      <div class="carte"><h3>Ou prendre son temps</h3><p>${esc(w.text)}</p>${this.btn(`Soigner l’ouvrage${care > 1 ? `, ${plural(care, "fournée")}` : ""}`, "soigne", [id, care], { kind: "jade", why: a.left() <= 0 ? "Tes mains ont assez travaillé aujourd’hui. L’établi ordinaire, lui, reste ouvert" : why })}<p class="petit">Encore ${plural(Math.max(0, a.left()), "ouvrage soigné", "ouvrages soignés")} aujourd’hui.</p></div>`;
  }
  f_commande(to = null, want = null) {
    const { a, d, m } = this, o = this.ui.order ||= { to, item: want || [...this.need].find(i => a.item(i).tradable) || "tide_bath", qty: 1, price: null, lend: false }, i = a.item(o.item), r = a.recipeOf[o.item], worth = Math.max(1, Math.ceil(m.worth(o.lend && r ? { recipe: r.id } : { item: o.item }))), price = o.price ?? worth, trade = r && r.profession;
    const items = Object.keys(d.items).filter(x => d.items[x].tradable && !["mount_skin", "mount_evolution", "pen", "housing", "mount_gear"].includes(d.items[x].category)).sort((x, y) => d.items[x].name.localeCompare(d.items[y].name, "fr")), total = o.lend && r ? (price + r.fee_gold) * o.qty : price * o.qty, option = x => `<option value="${x}" ${x === o.item ? "selected" : ""}>${esc(d.items[x].name)}</option>`, wanted = items.filter(x => this.need.has(x));
    return `${this.head("Passer commande", "L’or est mis de côté tout de suite. L’objet t’attendra au comptoir, ici.")}<form id="bon">
      <label>L’objet<select name="item">${wanted.length ? `<optgroup label="Il t’en faut">${wanted.map(option).join("")}</optgroup>` : ""}<optgroup label="Tout">${items.filter(x => !this.need.has(x)).map(option).join("")}</optgroup></select></label>
      ${r ? `<label class="coche"><input type="checkbox" name="lend" ${o.lend ? "checked" : ""}>Je fournis les matières : ${this.pile(Object.fromEntries(r.inputs.map(x => [x.item_id, x.qty])), ", ")}</label>` : ""}
      <div class="deux"><label>${o.lend ? "Fournées" : "Combien"}<input name="qty" type="number" inputmode="numeric" min="1" max="${o.lend ? 50 : 200}" value="${o.qty}"></label><label>${o.lend ? "Or par fournée" : "Or pièce"}<input name="price" type="number" inputmode="numeric" min="0" value="${price}"></label></div>
      <p class="petit">Un prix juste tourne autour de ${num(worth)} or. Plus bas, personne ne se presse.</p>
      <label>Pour qui<select name="to"><option value="">N’importe qui du métier</option>${CRAFTERS.map(c => `<option value="${c.id}" ${c.id === o.to ? "selected" : ""}>${esc(c.name)}, ${esc(this.p.trades[c.trade].toLowerCase())} ${c.skill}</option>`).join("")}</select></label>
      ${o.to && trade && CRAFTERS.find(c => c.id === o.to).trade !== trade ? `<p class="petit">Ce n’est pas son métier : ta commande attendra ${plural(d.crafts.orders.first_look_h / 24, "jour")} avant que d’autres la voient.</p>` : ""}
      ${this.btn(`Mettre ${num(total + d.economy.market_listing_fee_gold)} or de côté`, "commande", [], { kind: "jade" })}</form>`;
  }
  /* Quatre matières sur huit, dans l'ordre : le procédé perdu de la ville. */
  f_procede() {
    const { a, d, ui } = this, p = a.lostIn(a.s.city), r = a.recipeOf[a.tierOf[a.s.city].component], notes = a.s.notes[p.id] || [], known = a.s.known[p.id] !== undefined, first = a.s.firsts["lost:" + p.id], low = Math.max(d.crafts.lost.min_skill, r.min_skill), why = a.skill(r.profession) < low ? `Il faut ${this.p.trades[r.profession]} ${low}` : a.triesLeft() <= 0 ? "Laisse reposer : tu y verras plus clair demain" : ui.guess.length < 4 ? "Choisis quatre matières" : "", lack = ui.guess.find(i => a.count(i) < 1);
    return `${this.head(esc(p.name), esc(p.text))}${first ? `<p>${first[0] === "moi" ? "Ton nom est gravé dessous." : `${esc(first[0])} l’a retrouvé avant toi.`}</p>` : ""}
      ${known ? "<p>Tu le connais. Chaque fournée donne une pièce de plus.</p>" : `<p class="petit">${esc(d.crafts.lost.text)}</p>
      <ol class="essai">${[0, 1, 2, 3].map(k => ui.guess[k] ? `<li><button class="case" ${this.does("retire", [k])} aria-label="Retirer ${esc(d.items[ui.guess[k]].name)}">${this.ic(ui.guess[k])}</button></li>` : '<li><span class="case vide"></span></li>').join("")}</ol>
      <div class="cases">${p.among.map(i => `<button class="case ${ui.guess.includes(i) ? "pris" : ""} ${a.count(i) ? "" : "manque"}" ${this.does("essaie", [i])} aria-label="${esc(d.items[i].name)}, ${num(a.count(i))}">${this.ic(i)}<b>${num(a.count(i))}</b></button>`).join("")}</div>
      ${this.btn(`Essayer, reste ${num(a.triesLeft())}`, "tente", [p.id], { kind: "jade", why: why || (lack ? `Il te manque : ${d.items[lack].name}` : "") })}`}
      ${notes.length ? `<h3>Ton carnet</h3><ol class="carnet">${notes.slice().reverse().map(([row, placed, strayed]) => `<li>${row.map(i => `<span class="case">${this.ic(i)}</span>`).join("")}<span><b>${placed}</b> à ${placed > 1 ? "leur" : "sa"} place<br><b>${strayed}</b> mal assise${strayed > 1 ? "s" : ""}</span></li>`).join("")}</ol>` : ""}`;
  }
  f_encore() { return `${this.head("Une autre arme ?", "L’essai recommence : le sac, l’or et les jours repartent de zéro.")}${this.btn("Recommencer", "recommence", [], { kind: "jade" })}${this.btn("Garder la mienne", "ferme")}`; }
  f_apropos() {
    return `${this.head("Ce que tu essaies")}<p>C’est l’artisanat d’AELYRA, avec ses vraies règles : les recettes, les trempes, l’ouvrage soigné, les comptoirs, les commandes et les procédés perdus se calculent ici comme sur le serveur du jeu, et un contrôle rejoue les mêmes demandes des deux côtés.</p>
      <h3>Ce qui est inventé pour l’essai</h3><p>La chasse, où tu gagnes toujours. Le port. Les autres joueurs et leurs commandes. L’heure, qui avance quand tu agis. L’arme, qu’on te prête. Rien n’est encore dans le jeu sous Unreal, et rien ne part en ligne : ta partie reste dans ce navigateur.</p>
      <h3>Les images et les sons</h3><p>Objets et salle : rendus Blender faits pour AELYRA. Cartes des villes et cadres : dessinés par le code du jeu. Coutures, trempes et matière : dessinées par cette page. Aucune n’est une capture du jeu.</p>
      <p class="petit">Sons enregistrés, CC0 ou domaine public : Eero Yli-Vakkuri et Jesse Sipola (Ore.e Refineries), Patricio_San, SoAM_Sound_of_Any_Motion, vrodge, cabled_mess, spectral9, Sojan, satanicupsman, Nicholas A. Judy, FrogPrince79, c.ruetsch, Piotrek Zyla, Yponomeutaneko, florian.dangelo11, Natalia Beylis, dlee, RorySmith. Police Alegreya, licence OFL.</p>
      ${this.begun ? this.btn("Recommencer l’essai", "ouvre", ["encore"]) : ""}`;
  }

  // -- les gestes ----------------------------------------------------------------------------------------------------------------------
  listen() {
    const act = (name, args, el) => {
      if (el && el.getAttribute("aria-disabled") === "true") { if (el.dataset.why) this.say(el.dataset.why + ".", true); return; }
      if (this.busy && !["passer", "son", "ferme"].includes(name)) return;
      if (name !== "demonte") this.ui.sure = null;
      if (!["ouvre", "ferme", "nombre", "son"].includes(name)) this.ui.loot = false;
      Promise.resolve(this["on_" + name](...args)).catch(e => this.fail(e));
    };
    document.addEventListener("click", e => { const el = e.target.closest("[data-do]"); this.sons.wake(); if (el) try { act(el.dataset.do, JSON.parse(el.dataset.a || "[]"), el); } catch (x) { this.fail(x); } });
    $("#toile").addEventListener("click", () => { if (this.busy) this.on_passer(); else this.scene.feel(); });
    const ghost = e => { const el = e.target.closest && e.target.closest("[data-ghost]"); if (this.scene.job) this.scene.job.ghost = el ? JSON.parse(el.dataset.ghost) : null; };
    for (const k of ["pointerover", "focusin"]) document.addEventListener(k, ghost);
    document.addEventListener("visibilitychange", () => this.sons.rest(document.hidden));
    document.addEventListener("keydown", e => { if (this.a.s.open && this.ui.tab === "etabli" && !this.sheet && !this.busy && "1234".includes(e.key) && e.key) { const el = document.querySelectorAll(".geste")[+e.key - 1]; if (el) { e.preventDefault(); el.click(); } } });
    $("#feuille").addEventListener("close", () => { this.sheet = null; this.ui.order = null; document.body.append($("#dit")); this.back(this.from); this.from = null; });
    $("#feuille").addEventListener("click", e => { if (e.target === $("#feuille")) this.on_ferme(); });
    document.addEventListener("change", e => { if (e.target.form && e.target.form.id === "bon") { const o = this.ui.order, n = e.target.name; this.bon(); if (n === "item" || n === "lend") { o.price = null; if (n === "item") o.lend = false; } this.render(); } });
    document.addEventListener("submit", e => { e.preventDefault(); try { this.sons.wake(); this.on_commande(); } catch (x) { this.fail(x); } });
  }
  bon() { const f = new FormData($("#bon")), o = this.ui.order; Object.assign(o, { item: f.get("item"), lend: f.get("lend") !== null, qty: Math.max(1, Math.floor(+f.get("qty")) || 1), price: Math.max(0, Math.floor(+f.get("price")) || 0), to: f.get("to") || null }); }
  /* Un refus des règles se dit tel quel ; autre chose est une panne, et la partie n'a pas bougé. */
  fail(e) { if (!(e instanceof Refused)) console.error(e); this.busy = false; this.caption = ""; $("#passer").hidden = true; this.render(); this.say(e instanceof Refused ? e.message + "." : "Quelque chose a grincé. Rien n’a changé.", true); }
  /* Une action, puis l'écran. Ce que les autres ont fait pendant ce temps se dit en passant. */
  run(...act) { const heard = this.m.v.news.length, last = this.m.v.news.at(-1), got = this.m.run(...act); this.keep(); if (this.m.v.news.at(-1) !== last || this.m.v.news.length > heard) this.fresh = this.m.v.news.at(-1); return got; }
  done(text) { this.render(); const t = [text, this.fresh].filter(Boolean).join(" "); this.fresh = ""; if (t) this.say(t); }
  /* Une scène : la page attend, avec le texte du maître et de quoi passer. */
  async play(caption, scene) {
    this.busy = true; this.caption = caption; this.ui.made = null; this.on_ferme(); this.render(); this.title(""); $("#passer").hidden = false; this.top();
    try { await scene(); if (this.scene.calm) await new Promise(read => { this.read = read; setTimeout(read, 1500 + caption.length * 25); }); } finally { this.busy = false; this.caption = ""; $("#passer").hidden = true; }
  }

  on_passer() { this.scene.skip(); if (this.read) this.read(); }
  on_son() { this.ui.quiet = !this.ui.quiet; this.sons.mute(this.ui.quiet); if (!this.ui.quiet) this.place(); this.keep(); this.render(); this.say(this.ui.quiet ? "Silence." : "On entend la ville."); }
  on_onglet(tab) { this.on_ferme(); Object.assign(this.ui, { tab, last: null, made: null }); this.render(); this.top(); }
  on_ouvre(...sheet) { const box = $("#feuille"); if (!box.open) this.from = this.focus(); this.sheet = sheet; this.ui.times = 1; if (sheet[0] === "commande") this.ui.order = null; if (sheet[0] === "procede") this.ui.guess = []; this.render(); if (!box.open) box.showModal(); box.scrollTop = 0; }
  on_ferme() { const box = $("#feuille"); this.sheet = null; if (box.open) box.close(); }
  on_choisit(kind) { this.ui.kind = kind; this.render(); this.sons.play("maille1", { gain: .4 }); }
  on_commence() { this.m.begin(this.ui.kind); this.ui.tab = "trempe"; this.place(); this.keep(); this.render(); this.top(); this.say("Elle est à toi, le temps de l’essai."); }
  on_recommence() { const { kind, quiet } = this.ui; this.on_ferme(); this.load(null); Object.assign(this.ui, { kind, quiet, tab: "trempe", last: null, made: null }); try { localStorage.removeItem(KEY); } catch (e) { /* rien à effacer */ } this.render(); this.top(); }
  on_remplir() { this.m.fill(); this.keep(); this.sons.play("maille3"); this.done("Ton sac pèse lourd, d’un coup."); }
  on_ensemble() { this.a.s.together = !this.a.s.together; this.keep(); this.done(this.a.s.together ? "Vous êtes deux. Le nœud coûte la moitié." : "Tu viens sans personne. Le nœud attendra un peu plus d’or."); }

  async on_suite() {
    const n = this.m.next(); if (!n) return;
    const [what, ...args] = n.act || [];
    if (this.ui.tab !== n.tab) { this.ui.tab = n.tab; this.ui.last = this.ui.made = null; }
    if (what === "craft") { this.ui.trade = this.d.recipes[args[0]].profession; this.on_ouvre("recette", args[0]); this.ui.times = args[1]; return this.render(); }
    if (what === "temper") return this.on_tremper();
    if (what === "travel") return this.on_va(...args);
    if (what === "sleep") return this.on_dort();
    if (what === "fight") return this.on_chasse(...args);
    if (what === "undo") return this._undo(args[0]);
    if (!what) { this.render(); return this.top(); }
    if (what === "swap") return this.on_troque(...args);
    if (what === "fill") return this.on_livre(...args);
    if (what === "collect") return this.on_recoit(...args);
    if (what === "buy") { this.ui.times = args[1]; return this.on_achete(args[0]); }
    this.run(what, ...args);
    this.sons.play("toile", { gain: .6 });
    this.done("C’est noté. L’or est de côté.");
  }
  async on_va(city) {
    if (city === this.a.s.city) { this.on_ferme(); return this.render(); }
    this.run("travel", city); this.place();
    await this.play(`<p class="recit">En route vers ${this.city(city)}. Les dos se frôlent, on saute d’un pont à l’autre.</p>`, () => this.scene.go(city, this.a.s.now % 24));
    this.ui.last = null; this.done();
  }
  async on_dort() { this.run("sleep"); this.on_ferme(); this.ui.last = this.ui.made = null; if (this.ui.tab === "trempe") this.scene.show("arme"); this.sons.play("cloche", { gain: .35, after: .8 }); this.done("Sept heures. La ville marche encore."); }
  async on_chasse(id) {
    const got = this.run("fight", id), order = Object.keys(this.p.rarities), goods = Object.entries(got.items).map(([i, n]) => ({ id: i, n, rarity: this.a.item(i).rarity })).sort((x, y) => order.indexOf(x.rarity) - order.indexOf(y.rarity)), best = goods.filter(x => this.d.gear[x.id]).at(-1);
    this.on_ferme(); this.ui.tab = "chasse";
    this.ui.last = { id, gold: got.gold, beasts: got.beasts, gear: best ? `${this.a.item(best.id).name}. ${this.a.threads(best.id)} fils, si tu la démontes.` : "" };
    this.scene.loot(goods, got.gold); this.top(); this.done();
  }
  async on_tremper() {
    const { m, a, d } = this, id = m.v.main, [base, tier] = split(id), step = a.step(id), t = d.crafts.temper.tiers[tier];
    this.scene.wear(base, tier, a.most(d.items[base]));
    this.run("temper", id, step.fee);
    this.sons.hush(t.tier === 4 ? 7 : 5);
    await this.play(`<p class="recit">${esc(t.text)}</p>`, () => this.scene.temper(t.tier));
    const mine = step.last && a.s.firsts["temper:" + base];
    this.done(`${TIMES[t.tier]}. Elle bat ${WORDS[t.tier]} fois, puis se tait.${mine && mine[0] === "moi" ? " Ton nom est gravé." : ""}`);
  }
  on_prend(id) { this.m.v.main = id; this.keep(); this.on_ferme(); this.ui.tab = "trempe"; this.render(); this.top(); this.sons.play("maille2"); }
  on_demonte(id) { if (this.ui.sure !== id) { this.ui.sure = id; return this.render(); } this._undo(id); }
  _undo(id) { const n = this.run("undo", id, 1); this.ui.sure = null; this.sons.play("dechire", { gain: .8 }); this.done(`${plural(n, "fil décousu", "fils décousus")} dans ton sac.`); }

  on_metier(trade) { this.ui.trade = trade; this.ui.made = null; this.render(); }
  on_nombre(k) { const r = this.sheet && this.sheet[0] === "recette" && this.d.recipes[this.sheet[1]], most = r ? Math.max(1, Math.min(50, ...r.inputs.map(x => Math.floor(this.a.count(x.item_id) / x.qty)))) : 50; this.ui.times = Math.max(1, Math.min(this.ui.times + k, most)); this.render(); }
  on_fabrique(id, n) {
    const out = this.run("craft", id, n), got = this.a.yields(this.d.recipes[id]) * n;
    this.on_ferme(); Object.assign(this.ui, { tab: "etabli", trade: this.d.recipes[id].profession, made: null, loot: true });
    this.scene.loot([{ id: out, n: got, rarity: this.a.item(out).rarity }], 0); this.top(); this.done(`${this.m.name(out, got)}.`);
  }
  on_soigne(id, n) { const o = this.run("start", id, n); this.ui.most = o.hold; this.ui.trade = this.d.recipes[id].profession; this.on_ferme(); this.ui.tab = "etabli"; this.ui.made = null; this.scene.job = null; this.render(); this.top(); this.sons.play("souffle", { gain: .5 }); }
  async on_geste(act) {
    const open = this.a.s.open, got = this.run("play", act);
    this.scene.gesture(act);
    if (!got.done) return this.render();
    this.scene.job.form = got.form; this.scene.job.care = got.care; this.scene.job.hold = 0;
    await this._reveal(got, open);
  }
  async on_finit() { const got = this.run("finish"); await this._reveal(got); }
  async _reveal(got) {
    const grades = this.d.crafts.work.grades, k = grades.findIndex(g => g.id === got.grade);
    await this.play(`<p class="recit">${esc(grades[k].text)}</p>`, () => this.scene.reveal(k, grades[k].name));
    this.ui.made = got; this.done(got.first ? "Premier chef-d’œuvre de cette recette : ton nom est gravé." : "");
  }
  on_pose() { this.ui.made = null; this.render(); }

  on_troque(id, n) { const got = this.run("swap", id, n); this.sons.play("maille2", { gain: .7 }); this.done(`Tu reçois ${this.pile(Object.fromEntries(Object.entries(got).map(([i, k]) => [i, k * n])))}.`); }
  on_cadeau() { const id = this.run("gift", this.a.s.city); this.sons.play("verre", { gain: .5 }); this.done(`${this.a.item(id).name}. Offert par la maison.`); }
  on_achete(id) { this.run("buy", id, this.ui.times); this.sons.play("maille3", { gain: .6 }); this.done(`${this.m.name(id, this.ui.times)}, dans ton sac.`); }
  on_livre(oid, n) { const r = this.a.s.orders[oid], before = this.a.s.people; this.run("fill", oid, n, r.price); this.sons.play("maille1", { gain: .7 }); this.done(this.a.s.people > before ? `${r.owner} se souviendra de ton nom.` : "Livré."); }
  on_recoit(oid) { const r = this.a.s.mine[oid], got = this.run("collect", oid, this.a.way(r.city)); this.sons.play("maille2", { gain: .7 }); this.done(Object.keys(got).length ? `Tu reçois ${this.pile(got)}.` : "Ton or t’est rendu."); }
  on_annule(oid) { const r = this.a.s.mine[oid]; this.run("cancel", oid, this.a.way(r.city)); this.done("Annulée. Ton or t’est rendu."); }
  on_commande() {
    this.bon();
    const o = this.ui.order, r = this.a.recipeOf[o.item];
    o.lend && r ? this.run("commission", r.id, o.qty, o.price, o.to) : this.run("seek", o.item, o.qty, o.price, o.to);
    this.sons.play("toile", { gain: .6 }); this.on_ferme(); this.ui.tab = "commandes"; this.done("C’est noté. L’or est de côté.");
  }
  on_essaie(id) { const g = this.ui.guess; if (g.includes(id)) g.splice(g.indexOf(id), 1); else if (g.length < 4) g.push(id); this.sons.play("goutte1", { gain: .4 }); this.render(); }
  on_retire(k) { this.ui.guess.splice(k, 1); this.render(); }
  on_tente(id) {
    const got = this.run("attempt", id, this.ui.guess.slice());
    this.ui.guess = []; this.sons.play(got.found ? "gong" : "goutte2", { gain: .8 });
    this.done(got.found ? got.first ? "Retrouvé ! Ton nom est gravé." : "Retrouvé. Une pièce de plus à chaque fournée." : `${got.placed} à ${got.placed > 1 ? "leur" : "sa"} place, ${got.strayed} mal assise${got.strayed > 1 ? "s" : ""}.`);
  }
}

/* Au démarrage : la partie d'avant une mise à jour de la page, sinon celle de ce navigateur, sinon une nouvelle. */
async function demarre(kept) {
  try {
    const facts = await fetch("donnees.json").then(r => { if (!r.ok) throw Error("données introuvables"); return r.json(); });
    let saved = kept && kept.k ? kept : null;
    if (!saved) try { saved = JSON.parse(localStorage.getItem(KEY)); } catch (e) { /* rien de gardé */ }
    const page = window.etabli = new Ecran(facts, saved);
    window.claude?.hot?.snapshot?.(() => page.state());
  } catch (e) { console.error(e); $("#page").innerHTML = '<p class="attente">L’établi n’a pas pu s’ouvrir. Recharge la page dans un instant.</p>'; }
}
if (typeof window === "undefined") module.exports = { Ecran };
else window.claude?.hot?.ready ? window.claude.hot.ready(demarre) : demarre(window.claude?.hot?.data ?? {});
