"use strict";
/* La scène, en haut de la page : l'arme et sa couture de lumière, les cinq trempes, la matière que l'on travaille, le
   butin qui tombe sur la table, la ville qui marche. Un seul canevas, aucune bibliothèque.
   Elle ne connaît aucune règle : ecran.js lui dit quoi montrer, et attend la fin d'une scène avec `await`. */

const TAU = Math.PI * 2;
const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x;
const mix = (a, b, t) => a + (b - a) * t;
const part = (t, a, b) => clamp((t - a) / (b - a));
const soft = x => x * x * (3 - 2 * x);
const late = x => 1 - (1 - x) ** 3;
const rgba = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;
const any = (a, b) => a + Math.random() * (b - a);

/* Une couleur et un point par trempe : chaque maître a sa façon de coudre. */
const SEAMS = [null,
  { light: [196, 246, 255], deep: [32, 158, 208], knit: "wave" },                                     // bleu marée
  { light: [255, 248, 206], deep: [246, 178, 38], knit: "line" },                                     // or de midi
  { light: [255, 251, 236], deep: [206, 182, 132], knit: "cross" },                                   // chanvre clair
  { light: [255, 226, 184], deep: [255, 92, 18], knit: "spike" },                                     // braise
  { light: [255, 208, 238], deep: [214, 120, 220], knit: "twin", other: [150, 208, 255] },            // nacre, deux teintes
];
const COUNT = ["un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", "onze"];
const TEMPERS = [null,
  { draw: "bath", length: 4.7, cues: [[0, "plonge", { gain: .8, rate: .7 }], [.9, "goutte1", { pan: -.4 }], [1.7, "goutte2", { pan: .4 }], [2.6, "goutte3"], [3.9, "goutte1", { rate: 1.2 }], [4.3, "goutte2", { rate: .9 }]] },
  { draw: "noon", length: 4.6, cues: [[0, "verre", { gain: .22, rate: .7 }], [2.1, "midi", { gain: .9 }], [2.9, "goutte3", { rate: .6, gain: .4 }], [3.3, "goutte1", { rate: .6, gain: .4 }]] },
  { draw: "knots", length: 4.9, cues: [...COUNT.map((_, i) => [.3 + i * .3, "corde" + (1 + i % 3), { gain: .4 + .03 * i, rate: 1.3 + .05 * (i % 4), pan: i % 2 ? .25 : -.25 }]), [3.84, "corde2", { rate: .7 }], [3.86, "toile", {}]] },
  { draw: "blow", length: 4.5, cues: [[.1, "souffle", { gain: .5, rate: .8 }], [.95, "souffle", { gain: .6, rate: .9 }], [2.05, "enclume1", { gain: 1.25 }]] },
  { draw: "twins", length: 4.9, cues: [[.1, "verre", { gain: .5 }], [1.6, "verre", { gain: .35, rate: 1.5 }], [3.4, "cloche", { gain: .6 }]] },
];
const PLAIN = [[.19, .83, .037], [.41, .59, .064], [.52, .47, .075], [.84, .12, .053]];                  // une pièce sans couture mesurée : du manche à la pointe
const SEW = 2.1, CYCLE = 8, GAP = .74;                                                                 // coudre, puis battre : autant de fois que de trempes toutes les huit secondes

/* L'humeur de la matière, en mouvement. */
const MOODS = {
  calm: { wave: .035, k: 3, pace: .9, spike: 0, facet: 0, dim: 0, shine: .25 }, supple: { wave: .13, k: 2, pace: 1.7, spike: 0, facet: 0, dim: 0, shine: .35 },
  bright: { wave: .012, k: 5, pace: .5, spike: 0, facet: 1, dim: 0, shine: 1 }, sulky: { wave: .03, k: 7, pace: 3.4, spike: .17, facet: 0, dim: .42, shine: .05 },
};
const MATTER = {
  forge: [[255, 243, 205], [255, 150, 52], [190, 50, 12], [44, 10, 6]], woodwork: [[255, 236, 190], [206, 148, 78], [116, 70, 32], [30, 18, 10]],
  alchemy: [[220, 255, 246], [64, 208, 190], [14, 110, 124], [3, 30, 44]], cooking: [[255, 246, 214], [244, 190, 84], [184, 112, 30], [48, 24, 8]],
};
const SKY = [[0, [58, 76, 138]], [4.5, [62, 78, 140]], [6.5, [238, 178, 158]], [9, [255, 244, 228]], [13, [255, 255, 255]], [17, [255, 236, 204]], [19.5, [238, 150, 112]], [21.5, [84, 88, 156]], [24, [58, 76, 138]]];
const ROOM = { city_orea: [188, 232, 244], city_ostrelle: [255, 236, 188], city_vesperine: [214, 206, 255], city_cindre: [255, 190, 150], city_aumelin: [220, 248, 214] };
const LAMPS = [[.191, .104, 1], [.402, .125, .7], [.5, .063, .8], [.591, .107, .7], [.361, .344, .6], [.651, .357, .6], [.78, .067, .9], [.976, .236, 1.4], [.035, .219, 1.4], [.405, .484, .5], [.73, .494, .5], [.027, .81, 1.3]];      // les lanternes de la salle
const AIR = { city_orea: ["spray", [170, 235, 245]], city_ostrelle: ["dust", [255, 222, 150]], city_vesperine: ["wind", [225, 222, 255]], city_cindre: ["ember", [255, 140, 50]], city_aumelin: ["petal", [255, 196, 214]] };
const GLOW = { common: null, uncommon: [96, 220, 110], rare: [86, 160, 255], epic: [188, 110, 255], legendary: [255, 180, 70], mythic: [255, 84, 96] };

class Scene {
  constructor(canvas, facts, signOf) {
    this.c = canvas; this.g = canvas.getContext("2d"); this.d = facts; this.signOf = signOf;
    this.calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.ring = () => {};                                                                              // ecran.js y branche les sons
    Object.assign(this, { t: 0, mode: "ville", near: 1, city: "city_orea", hour: 9, goal: 9, gear: null, act: null, job: null, drops: null, trip: null, sparks: [], motes: [], shake: 0, flash: 0, dark: 0, bow: 0, beat0: -9, heard: 0, veil: 0, seen: true, w: 1, h: 1, dpr: 1, S: 1, cx: 0, cy: 0, tilt: 0, fine: 2, pace: 16 });
    this.pics = {}; this.halos = {}; this.known = {};
    this.cloth = document.createElement("canvas"); this.tin = document.createElement("canvas");
    new ResizeObserver(() => this.fit()).observe(canvas);
    new IntersectionObserver(rows => { this.seen = rows.at(-1).isIntersecting; }).observe(canvas);
    this.fit();
  }
  fit() {
    const w = this.c.clientWidth, h = this.c.clientHeight;
    if (!w || !h) return;
    Object.assign(this, { w, h, dpr: Math.min(this.fine, window.devicePixelRatio || 1), known: {} });
    this.c.width = Math.round(w * this.dpr); this.c.height = Math.round(h * this.dpr);
  }
  start() {
    let last = 0;
    const turn = ms => {
      requestAnimationFrame(turn);
      if (!this.seen && !this.awaited || this.calm && ms - last < 250) return;                          // une scène que la page attend se joue même si l'on a fait défiler l'écran
      const gone = ms - last, dt = Math.min(.05, gone / 1000); last = ms;
      if (!this.calm && gone < 250) { this.pace += (gone - this.pace) * .04; if (this.pace > 30 && this.dpr > 1) { this.fine = Math.max(1, this.dpr * .75); this.pace = 16; this.fit(); } }      // un appareil qui peine dessine moins fin, sans saccade
      this.tick(dt);
    };
    requestAnimationFrame(turn);
  }
  get awaited() { return Boolean(this.act || this.trip || this.job && this.job.end && this.job.end.done); }
  /* Une image. Si le dessin casse, la scène en cours se termine quand même : la partie ne s'arrête jamais pour un dessin. */
  tick(dt) {
    try { this.draw(dt); } catch (e) {
      console.error(e);
      const trip = this.trip, end = this.job && this.job.end, told = end && end.done;
      this.fit(); this.trip = null; this._end();                                                       // fit() rend aussi un canevas neuf : ni masque ni voile oubliés
      if (trip) { this.city = trip.city; trip.done(); }
      if (told) { end.done = null; told(); }
    }
  }

  // -- images -------------------------------------------------------------------------
  art(name) { const im = this.pics[name] ||= Object.assign(new Image(), { src: `images/${name}.webp` }); return im.complete && im.naturalWidth ? im : null; }
  /* La plus grande image que l'on ait d'un objet, sinon un signe du jeu. */
  pic(id) {
    const b = this.d.big[id], big = b && this.art(b[0]), s = this.d.small.at[id];
    if (big) return [big, b[1], b[2], b[3]];
    if (s) return [this.art("objets"), s[0], s[1], this.d.small.side];
    return [this.art("signes"), ...this.d.signs.at[this.signOf(id)], this.d.signs.side];
  }
  put(g, id, x, y, size) { const [im, sx, sy, n] = this.pic(id); if (im) g.drawImage(im, sx, sy, n, n, x - size / 2, y - size / 2, size, size); return Boolean(im); }
  glow(x, y, r, rgb, a) {
    if (a <= .004 || r <= 0) return;
    const key = rgb.join(); let s = this.halos[key];
    if (!s) {
      if (Object.keys(this.halos).length > 160) this.halos = {};                                       // la couleur du ciel change toute la journée
      s = this.halos[key] = document.createElement("canvas"); s.width = s.height = 64;
      const q = s.getContext("2d"), f = q.createRadialGradient(32, 32, 0, 32, 32, 32);
      for (const [at, k] of [[0, 1], [.18, .62], [.42, .22], [.7, .06], [1, 0]]) f.addColorStop(at, rgba(rgb, k));
      q.fillStyle = f; q.fillRect(0, 0, 64, 64);
    }
    this.g.globalAlpha = Math.min(1, a); this.g.drawImage(s, x - r, y - r, r * 2, r * 2); this.g.globalAlpha = 1;
  }
  /* Un rayon aux bords doux, de (x, y) vers (x2, y2). */
  beam(x, y, x2, y2, wide, rgb, a) {
    const g = this.g, l = Math.hypot(x2 - x, y2 - y); g.save(); g.translate(x, y); g.rotate(Math.atan2(y2 - y, x2 - x)); g.scale(l / 100, wide / 100); g.beginPath(); g.rect(0, -100, 100, 200); g.clip(); this.glow(0, 0, 100, rgb, a); g.restore();
  }
  light(paint) { const g = this.g; g.save(); g.globalCompositeOperation = "lighter"; paint(g); g.restore(); }
  words(text, x, y, size, rgb, a, align = "center", face = "italic 700") {
    if (a <= .01) return;
    const g = this.g; g.save(); g.font = `${face} ${size}px Alegreya, Georgia, serif`; g.textAlign = align; g.textBaseline = "middle"; g.globalAlpha = a;
    g.shadowColor = "rgba(2,8,14,.9)"; g.shadowBlur = size * .35; g.fillStyle = rgba(rgb, 1); g.fillText(text, x, y); g.restore();
  }

  // -- ce que demande la page ----------------------------------------------------------
  show(mode) { if (this.mode !== mode) { this.mode = mode; this.veil = 1; } }
  wear(id, tiers, most) { if (!this.gear || this.gear.id !== id || this.gear.tiers !== tiers) { this.gear = { id, tiers, most }; this.beat0 = this.t + .4; this.heard = 99; } }
  at(city, hour) { this.city = city; this.goal = hour; }
  /* Une route : la ville passe sous les nuages, et c'en est une autre. */
  async go(city, hour) {
    this.goal = hour;
    if (this.calm) { this.city = city; return; }
    this.show("ville"); this.art(city); this.ring("toile", { gain: .8 });
    await new Promise(done => { this.trip = { t: 0, city, done }; });
  }
  /* Une trempe : la scène du maître, puis l'aiguille de lumière. Se termine seule, ou avec skip(). */
  async temper(tier) {
    if (this.calm || !this.gear) { if (this.gear) this.gear.tiers = tier; return; }
    this.show("arme"); this.drops = null;
    await new Promise(done => { this.act = { ...TEMPERS[tier], tier, t: 0, cue: 0, done }; });
  }
  skip() { if (this.act) this.act.t = Math.max(this.act.t, this.act.length + SEW); if (this.trip) this.trip.t = Math.max(this.trip.t, 1.6); if (this.job && this.job.end) this.job.end.t = Math.max(this.job.end.t, 2.4); for (const s of this.sparks) s.life = Math.min(s.life, s.age + .5); }
  _end() { const a = this.act; if (!a) return; this.act = null; this.gear.tiers = a.tier; this.beat0 = this.t + .25; this.heard = 0; this.dark = 0; a.done(); }
  /* L'arme bat sous le doigt : un tour de battements, avec le son. */
  feel() { if (this.mode === "arme" && !this.act && this.gear && this.gear.tiers) { this.beat0 = this.t; this.heard = 0; } }
  work(job) { const old = this.job; this.job = { ...job, seen: old && old.item === job.item && !old.end ? old.seen : { form: 0, care: 0, ...MOODS[job.mood] }, push: old ? old.push : null, end: null }; this.show("ouvrage"); }
  gesture(act) { if (this.job) { this.job.push = { act, t: 0 }; this.ring(...{ shape: ["enclume3", { gain: .35, rate: 1.3 }], polish: ["toile", { gain: .5, rate: 1.5 }], rest: ["souffle", { gain: .4 }], sign: { forge: ["enclume2", { gain: .8 }], woodwork: ["corde1", { gain: .8 }], alchemy: ["goutte1", { gain: 1 }], cooking: ["verre", { gain: .4, rate: 1.6 }] }[this.job.trade] }[act]); } }
  /* L'ouvrage est fini : la matière s'ouvre, l'objet reste. */
  async reveal(grade, label) {
    const j = this.job; if (!j) return;
    j.end = { t: 0, grade, label, cue: 0 };
    if (this.calm) { j.end.t = 9; return; }
    await new Promise(done => { j.end.done = done; });
  }
  /* Le butin tombe sur la table. rows : [{id, n, rarity}], le plus beau en dernier. */
  loot(rows, gold) { this.show("butin"); this.drops = { t: this.calm ? 9 : 0, gold, rows: rows.slice(-10).map((r, k) => ({ ...r, born: .1 + k * .13, spin: any(-1, 1), hit: 0 })), more: Math.max(0, rows.length - 10) }; this.ring("maille1", { gain: .5 }); }

  // -- une image -------------------------------------------------------------------------
  draw(dt) {
    const g = this.g, { w, h } = this;
    this.t += this.calm ? 0 : dt;
    const far = ((this.goal - this.hour) % 24 + 24) % 24;                                            // l'heure rattrape celle du jeu, toujours en avant
    this.hour = this.calm || far < .02 ? this.goal : (this.hour + Math.min(far, dt * Math.max(2.5, far * 1.6))) % 24;
    this.near += ((this.mode === "ville" ? 1 : 0) - this.near) * Math.min(1, dt * 5 + this.calm);
    this.shake *= Math.exp(-dt * 6); this.flash *= Math.exp(-dt * 7); this.veil = Math.max(0, this.veil - dt * 4 - this.calm);
    g.setTransform(this.dpr, 0, 0, this.dpr, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = "source-over";
    g.fillStyle = "#04121B"; g.fillRect(0, 0, w, h);
    g.save();
    if (this.shake > .25) g.translate(any(-.5, .5) * this.shake, any(-.5, .5) * this.shake);
    this.mode === "ville" ? this.ville(dt) : this.salle(dt);
    if (this.mode !== "ville") this[this.mode](dt);
    this._air(dt);
    this._sparks(dt);
    g.restore();
    const v = g.createRadialGradient(w / 2, h * .46, Math.min(w, h) * .36, w / 2, h * .5, Math.hypot(w, h) * .6);
    v.addColorStop(0, "rgba(4,18,27,0)"); v.addColorStop(1, `rgba(4,18,27,${this.mode === "ville" ? .62 : .78})`);
    g.fillStyle = v; g.fillRect(0, 0, w, h);
    if (this.flash > .01) this.light(q => { q.fillStyle = `rgba(255,232,196,${Math.min(1, this.flash)})`; q.fillRect(0, 0, w, h); });
    if (this.veil > .01) { g.fillStyle = `rgba(4,18,27,${soft(this.veil)})`; g.fillRect(0, 0, w, h); }
  }
  sky() { const k = Math.max(1, SKY.findIndex(x => x[0] >= this.hour)), [a, from] = SKY[k - 1], [b, to] = SKY[k], t = (this.hour - a) / (b - a); return from.map((v, i) => Math.round(mix(v, to[i], t))); }
  get night() { const x = this.hour; return x < 12 ? 1 - part(x, 4.5, 7) : part(x, 18.3, 21); }

  // -- la ville, sur le dos d'un titan ------------------------------------------------------
  ville(dt) {
    const { g, w, h, t } = this, trip = this.trip, zoom = trip ? 1 + .35 * Math.sin(Math.PI * part(trip.t, 0, 1.6)) : 1;
    const beat = t % 4.6, stride = this.calm ? 0 : Math.sin(Math.min(1, beat / .5) * Math.PI) * 2.6 * Math.exp(-beat * 1.5);          // un pas, puis rien, puis un pas
    const s = Math.max(w * 1.12, h * 1.18) * zoom, x = (w - s) / 2 + Math.sin(t * .09) * s * .035, y = (h - s) / 2 + Math.cos(t * .07) * s * .03 + stride, map = this.art(this.city);
    if (map) g.drawImage(map, x, y, s, s);
    g.save(); g.globalCompositeOperation = "multiply"; g.fillStyle = rgba(this.sky(), 1); g.fillRect(-20, -20, w + 40, h + 40); g.restore();
    const dusk = this.night;
    if (dusk > 0 && map) this.light(() => this.d.lamps[this.city].forEach(([u, v], i) => {                 // chaque fenêtre a son heure
      const own = (i * .618) % 1, on = part(dusk, own * .75, own * .75 + .2) * (this.hour > 1 && this.hour < 5 && own > .35 ? .12 : 1) * (.86 + .14 * Math.sin(t * (2 + own * 4) + i));
      this.glow(x + u * s, y + v * s, s * .016, [255, 176, 84], on * .85); this.glow(x + u * s, y + v * s, s * .005, [255, 236, 190], on);
    }));
    for (let k = 0; k < 3; k++) { const c = ((t * .012 + k * .37) % 1.5 - .25) * w, r = h * (.4 + .12 * k); g.save(); g.globalCompositeOperation = "multiply"; this.glow(c, h * (.25 + .3 * k), r, [70, 90, 120], .5); g.restore(); }      // l'ombre des nuages
    if (!trip) return;
    trip.t += dt;
    const k = Math.sin(Math.PI * part(trip.t, 0, 1.6));
    for (let i = 0; i < 16; i++) { const own = (i * .618) % 1, cx = mix(-.4, 1.4, (own + trip.t * .42) % 1) * w; this.glow(cx, h * ((i * .37) % 1), h * (.5 + .3 * own), [236, 226, 208], k * .95); }
    if (trip.t > .8 && this.city !== trip.city) this.city = trip.city;
    if (trip.t >= 1.6) { this.trip = null; trip.done(); }
  }

  // -- la salle : la taverne du journal de voyage ---------------------------------------------
  salle(dt) {
    this.bow += ((this.mode === "butin" ? 1 : 0) - this.bow) * Math.min(1, dt * 7 + this.calm);      // pour le butin, le regard descend sur la table
    const { g, w, h, t } = this, k = mix(Math.max(w / 1600, h / 900), Math.max(w / 1600, h * 2.3 / 900), this.bow), iw = 1600 * k, ih = 900 * k, x = (w - iw) / 2, y = h - ih, room = this.art("salle"), sky = this.sky(), day = 1 - this.night;
    this.table = y + ih * .735;
    if (room) g.drawImage(room, x, y, iw, ih);
    const wx = x + iw * .5, wy = y + ih * .229, wr = iw * .096;
    g.save(); g.beginPath(); g.arc(wx, wy, wr, 0, TAU); g.clip();                                      // par la fenêtre ronde, l'heure qu'il est
    g.globalCompositeOperation = day > .5 ? "lighter" : "multiply"; g.fillStyle = day > .5 ? rgba(sky, .2 * day) : rgba([120, 134, 200], 1 - day); g.fillRect(wx - wr, wy - wr, wr * 2, wr * 2); g.restore();
    if (day > .3) this.light(() => { for (let i = -1; i < 2; i++) this.beam(wx + i * wr * .55, wy - wr * .3, wx + i * wr * 1.5 + wr * .9, h * 1.25, wr * .55, sky, .17 * day); this.glow(wx, wy, wr * 2.6, sky, .2 * day); });
    g.save(); g.globalCompositeOperation = "multiply"; g.fillStyle = rgba(ROOM[this.city], 1); g.fillRect(-20, -20, w + 40, h + 40); g.restore();
    this.light(() => LAMPS.forEach(([u, v, r], i) => this.glow(x + u * iw, y + v * ih, iw * .05 * r, [255, 168, 76], (.34 + .08 * Math.sin(t * 2.1 + i * 1.7) + .05 * Math.sin(t * 7.3 + i * 4)) * (1 - this.dark))));
    if (this.dark > 0) { g.fillStyle = `rgba(4,10,18,${this.dark})`; g.fillRect(-20, -20, w + 40, h + 40); }
  }

  // -- l'arme -------------------------------------------------------------------------------------
  _hold() { this.g.translate(this.cx, this.cy); this.g.rotate(this.tilt); }
  /* Un point de la couture : u va du manche à la pointe. Dans le repère de l'arme. */
  _at(u) {
    const id = this.gear.id, path = this.d.seams[id] || PLAIN, k = this.known[id] ||= path.reduce((a, p, i) => (a.push(i ? a[i - 1] + Math.hypot(p[0] - path[i - 1][0], p[1] - path[i - 1][1]) : 0), a), []);
    const far = clamp(u) * k.at(-1); let i = 1;
    while (i < k.length - 1 && k[i] < far) i++;
    const a = path[i - 1], b = path[i], f = (far - k[i - 1]) / (k[i] - k[i - 1] || 1), S = this.S, l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, tx = (b[0] - a[0]) / l, ty = (b[1] - a[1]) / l;
    return { x: (mix(a[0], b[0], f) - .5) * S, y: (mix(a[1], b[1], f) - .5) * S, w: mix(a[2], b[2], f) * S, tx, ty, nx: -ty, ny: tx, long: k.at(-1) * S };
  }
  /* Le même point, à l'écran. */
  pt(u) {
    const p = this._at(u), c = Math.cos(this.tilt), s = Math.sin(this.tilt), turn = (x, y) => [x * c - y * s, x * s + y * c], [x, y] = turn(p.x, p.y), [tx, ty] = turn(p.tx, p.ty);
    return { ...p, x: x + this.cx, y: y + this.cy, tx, ty, nx: -ty, ny: tx, a: Math.atan2(ty, tx) };
  }
  /* La même ligne sans ses angles, à l'écran : pour ce qui s'enroule autour de l'arme. */
  ease(u) {
    const S = this.S, n = 48, rows = this.known[this.gear.id + "~"] ||= Array.from({ length: n + 1 }, (_, i) => { const near = [-3, -2, -1, 0, 1, 2, 3].map(k => this._at(i / n + k * .03)); return ["x", "y", "w"].map(key => near.reduce((a, p) => a + p[key], 0) / 7 / S); });
    const f = clamp(u) * n, i = Math.min(n - 1, Math.floor(f)), [x, y, w] = rows[i].map((v, k) => mix(v, rows[i + 1][k], f - i) * S), a = rows[Math.max(0, i - 1)], b = rows[Math.min(n, i + 2)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, tx = (b[0] - a[0]) / l, ty = (b[1] - a[1]) / l, c = Math.cos(this.tilt), s = Math.sin(this.tilt);
    return { x: x * c - y * s + this.cx, y: x * s + y * c + this.cy, w, nx: -(tx * s + ty * c), ny: tx * c - ty * s };
  }
  /* L'arme et son ombre, peintes une fois par taille : une ombre floue à chaque image coûterait plus que tout le reste. */
  _portrait(g, id, S) {
    const [im, x] = this.pic(id), key = `${id}|${S}|${im && im.src}|${x}`, all = S * 1.3; let c = this.known.portrait;
    if (!im) return;
    if (!c || c.key !== key) {
      c = this.known.portrait = document.createElement("canvas"); c.key = key; c.width = c.height = Math.ceil(all * this.dpr);
      const q = c.getContext("2d"); q.scale(this.dpr, this.dpr); q.translate(all / 2, all / 2); q.shadowColor = "rgba(2,8,14,.65)"; q.shadowBlur = S * .05 * this.dpr; q.shadowOffsetY = S * .03 * this.dpr; this.put(q, id, 0, 0, S);
    }
    g.drawImage(c, -all / 2, -all / 2, all, all);
  }
  /* Peint quelque chose sur l'arme, sans déborder. */
  onGear(paint, op = "source-over", alpha = 1) {
    const L = this.tin, q = L.getContext("2d"), S = this.S, px = Math.max(1, Math.min(900, Math.round(S * this.dpr)));
    if (L.width !== px) L.width = L.height = px;
    q.setTransform(1, 0, 0, 1, 0, 0); q.globalCompositeOperation = "source-over"; q.globalAlpha = 1; q.clearRect(0, 0, px, px);
    q.setTransform(px / S, 0, 0, px / S, px / 2, px / 2);
    paint(q);
    q.globalCompositeOperation = "destination-in"; q.globalAlpha = 1;
    if (!this.put(q, this.gear.id, 0, 0, S)) return;
    const g = this.g; g.save(); this._hold(); g.globalCompositeOperation = op; g.globalAlpha = alpha; g.drawImage(L, -S / 2, -S / 2, S, S); g.restore();
  }
  /* Le battement au point u, de 0 à 1 : il court du manche à la pointe. */
  beat(u) {
    const n = this.act ? 0 : this.gear.tiers, c = ((this.t - this.beat0) % CYCLE + CYCLE) % CYCLE; let b = 0;
    if (this.calm) return n ? .45 : 0;
    for (let i = 0; i < n; i++) { const x = c - i * GAP - u * .26; if (x > 0 && x < .72) b = Math.max(b, x < .07 ? x / .07 : Math.exp((.07 - x) * 5.2)); }
    return b;
  }
  arme(dt) {
    const { g, w, h, t, gear, act } = this;
    if (!gear) return;
    this.S = Math.min(w * .95, h * .98); this.cx = w / 2; this.cy = h * .47 + Math.sin(t * .9) * h * .009; this.tilt = Math.sin(t * .55) * .014;
    if (act) this._play(act, dt);
    const S = this.S, pulse = this.beat(.5), rgb = gear.tiers ? SEAMS[gear.tiers].deep : [245, 205, 140];
    this.light(() => { this.glow(this.cx, this.cy, S * .62, rgb, .16 + .2 * pulse); this.glow(this.cx, this.table + (h - this.table) * .5, S * .5, rgb, .10 + .12 * pulse); });
    g.save(); g.beginPath(); g.rect(0, this.table + 2, w, h); g.clip(); g.globalAlpha = .2; g.translate(this.cx, h * 1.34 - (this.cy - h * .47)); g.scale(1, -.62); g.rotate(this.tilt); this.put(g, gear.id, 0, 0, S); g.restore();      // le reflet dans le bois ciré
    if (this.act) this[act.draw](act.t, true, dt);
    g.save(); this._hold(); this._portrait(g, gear.id, S); g.restore();
    const sweep = (t * .16) % 1;                                                                     // une lumière qui passe sur le métal
    if (sweep < .5 && !act) this.onGear(q => { const c = mix(-.8, .8, sweep * 2) * S, f = q.createLinearGradient(c - S * .16, c - S * .16, c + S * .16, c + S * .16); f.addColorStop(0, "rgba(255,244,220,0)"); f.addColorStop(.5, "rgba(255,244,220,.5)"); f.addColorStop(1, "rgba(255,244,220,0)"); q.fillStyle = f; q.fillRect(-S / 2, -S / 2, S, S); }, "lighter", .5);
    this._seams();
    if (this.act) this[act.draw](act.t, false, dt);
    if (!act && gear.tiers) { const k = Math.floor((t - this.beat0) / GAP); if (this.heard <= k && k < gear.tiers && t - this.beat0 < CYCLE && k >= 0 && this.heard < 99) { this.heard = k + 1; this.ring("coeur", { gain: .9, rate: 1 + .04 * k }); } }
  }
  _play(act, dt) {
    const from = act.t; act.t += dt;
    while (act.cue < act.cues.length && act.cues[act.cue][0] <= act.t) { const c = act.cues[act.cue++]; if (c[0] >= from - .3) this.ring(c[1], c[2]); }
    if (act.t >= act.length + SEW) { this.burst(26, () => { const p = this.pt(any(0, 1)); return { kind: "mote", x: p.x, y: p.y, vx: any(-30, 30), vy: any(-50, 5), life: any(.6, 1.5), size: any(3, 8), rgb: SEAMS[act.tier].light }; }); this._end(); }
  }

  // -- la couture -----------------------------------------------------------------------------------
  _stitches() {
    const { id, most } = this.gear, key = `${id}|${most}|${Math.round(this.S)}`;
    if (this.known.stitches !== key) {
      const rows = [], long = this._at(0).long, n = clamp(Math.round(long / most / (this.S * .034)), 3, 11);
      for (let k = 1; k <= most; k++) for (let i = 0; i < n; i++) { const u = (k - 1 + .07 + .86 * (i + .5) / n) / most, p = this._at(u); rows.push({ k, i, n, u, ...p, half: clamp(p.w * .6, this.S * .011, this.S * .044), step: .86 * long / most / n }); }
      Object.assign(this.known, { stitches: key, rows });
    }
    return this.known.rows;
  }
  _seams() {
    const { g, S, gear, act, t } = this;
    if (!this.d.seams[gear.id] || !gear.most) return;
    const L = this.cloth, q = L.getContext("2d"), px = Math.max(1, Math.min(1100, Math.round(S * this.dpr))), rows = this._stitches(), sewn = act ? part(act.t, act.length - .25, act.length + SEW - .2) : 0, count = act ? act.tier : 0;
    const lit = rows.map(s => [s, SEAMS[s.k], Math.max(this.beat(s.u), act && s.k === count ? .8 : 0), s.k <= gear.tiers ? 1 : s.k === count ? clamp(sewn * (s.n + .5) - s.i) : 0]), still = !(sewn > 0) && lit.every(x => x[2] < .004 || !x[3]), key = `${this.known.stitches}|${gear.tiers}|${px}|${(this.pic(gear.id)[0] || {}).src}`;
    if (!still || this.known.cloth !== key) {                                                          // au repos, la couture déjà peinte suffit
      this.known.cloth = still ? key : "";
      if (L.width !== px) L.width = L.height = px;
      q.setTransform(1, 0, 0, 1, 0, 0); q.globalCompositeOperation = "source-over"; q.globalAlpha = 1; q.clearRect(0, 0, px, px); q.setTransform(px / S, 0, 0, px / S, px / 2, px / 2); q.lineCap = "round"; q.lineJoin = "round";
      for (const [s, c, b, on] of lit) {
        if (on <= 0) { for (const d of [-1, 1]) { q.globalAlpha = .55; q.fillStyle = "rgba(3,12,18,.9)"; q.beginPath(); q.arc(s.x + s.nx * s.half * .8 * d, s.y + s.ny * s.half * .8 * d, S * .0042, 0, TAU); q.fill(); q.globalAlpha = .5; q.strokeStyle = "rgba(245,220,174,.8)"; q.lineWidth = S * .0016; q.stroke(); } continue; }      // des trous déjà percés
        const pass = (rgb, width, a, other) => { q.strokeStyle = rgba(rgb, 1); q.globalAlpha = a * on; q.lineWidth = width; this._knit(q, c.knit, s, other); };
        pass([2, 10, 16], S * .019, .62); pass(c.deep, S * .0125, .75 + .25 * b);
        if (c.other) pass(c.other, S * .0095, .9, true);
        pass(c.light, S * .0052, .5 + .5 * b);
      }
      q.globalCompositeOperation = "destination-in"; q.globalAlpha = 1; this.put(q, gear.id, 0, 0, S);
    }
    g.save(); this._hold(); g.drawImage(L, -S / 2, -S / 2, S, S);
    g.globalCompositeOperation = "lighter"; g.globalAlpha = .25 + .6 * this.beat(.5); g.drawImage(L, -S / 2, -S / 2, S, S);
    for (const [s, c, b, on] of lit) if (on && s.i % 2 === 0) { this.glow(s.x, s.y, S * (.045 + .05 * b), c.deep, (.13 + .5 * b) * on * (c.knit === "spike" ? .8 + .3 * Math.sin(t * 9 + s.i * 2.3) : 1)); if (b > .4) this.glow(s.x, s.y, S * .03, c.light, (b - .4) * .7); }
    if (count && sewn > 0 && sewn < 1) this._needle(rows.filter(s => s.k === count), sewn, SEAMS[count]);
    g.restore();
  }
  _knit(q, kind, s, other) {
    const { x, y, nx, ny, tx, ty, half: a, step: e } = s, go = (i, n, d) => [x + nx * a * n + tx * e * d, y + ny * a * n + ty * e * d];
    q.beginPath();
    if (kind === "wave") { q.moveTo(...go(0, -1, -.1)); q.bezierCurveTo(...go(0, -.35, .75), ...go(0, .35, -.75), ...go(0, 1, .1)); }
    else if (kind === "line") { for (const d of [-.3, .3]) { q.moveTo(...go(0, d, -.36)); q.lineTo(...go(0, d, .36)); } }
    else if (kind === "cross") { q.moveTo(...go(0, -.85, -.36)); q.lineTo(...go(0, .85, .36)); q.moveTo(...go(0, .85, -.36)); q.lineTo(...go(0, -.85, .36)); }
    else if (kind === "spike") { q.moveTo(...go(0, -.95, -.42)); q.lineTo(...go(0, 0, .42)); q.lineTo(...go(0, .95, -.42)); }
    else { const f = other ? -1 : 1, w = s.i % 2 ? f : -f; q.moveTo(...go(0, -.7 * w, -.5)); q.bezierCurveTo(...go(0, -.7 * w, .05), ...go(0, .7 * w, -.05), ...go(0, .7 * w, .5)); }
    q.stroke();
  }
  /* L'aiguille de lumière : elle passe d'un bord à l'autre en tirant le fil. */
  _needle(rows, p, c) {
    const g = this.g, S = this.S, n = rows.length, place = k => { const u = clamp(k / n) * (n - 1), i = Math.min(n - 2, Math.floor(u)), a = rows[i], b = rows[i + 1], f = u - i, side = Math.sin(k * Math.PI) * 1.9; return [mix(a.x, b.x, f) + a.nx * a.half * side, mix(a.y, b.y, f) + a.ny * a.half * side]; };
    const k = p * n, tip = place(k), eye = place(Math.max(0, k - .42)), from = rows[0];
    g.globalAlpha = .8; g.strokeStyle = rgba(c.light, 1); g.lineWidth = S * .003; g.beginPath(); g.moveTo(from.x - from.tx * S * .1 - from.nx * S * .12, from.y - from.ty * S * .1 - from.ny * S * .12); g.quadraticCurveTo(eye[0] - from.nx * S * .14, eye[1] + S * .1, ...eye); g.stroke();
    g.globalAlpha = 1; g.lineWidth = S * .007; g.beginPath(); g.moveTo(...eye); g.lineTo(...tip); g.stroke();
    this.glow(...tip, S * .1, c.light, .9); this.glow(...tip, S * .03, [255, 255, 255], 1);
    if (Math.random() < .5) { const [x, y] = [tip[0] + this.cx, tip[1] + this.cy]; this.sparks.push({ kind: "mote", x, y, vx: any(-20, 20), vy: any(-10, 40), life: any(.3, .8), age: 0, size: any(2, 5), rgb: c.light }); }
    if (Math.floor(k) !== this.stitch) { this.stitch = Math.floor(k); this.ring("maille" + (1 + this.stitch % 3), { gain: .13, rate: 1.7 + .06 * this.stitch }); }
  }

  // -- première trempe : le bain -------------------------------------------------------------------------
  bath(t, back, dt) {
    if (back) return;
    const { g, w, h } = this, up = late(part(t, 0, 1.5)) * (1 - soft(part(t, 3.3, 4.7))), y0 = this.level = mix(h * 1.12, h * .06, up), now = this.t;
    if (up < .01) return;
    const wave = (x, k) => y0 - k * 8 + Math.sin(x * .018 + now * 1.7 + k * 1.9) * 5 + Math.sin(x * .041 - now * 2.3 + k) * 2.5, line = k => { g.beginPath(); for (let x = -12; x <= w + 12; x += 12) g.lineTo(x, wave(x, k)); };
    for (const k of [1, 0]) {
      const f = g.createLinearGradient(0, y0, 0, h);
      f.addColorStop(0, k ? "rgba(90,210,215,.20)" : "rgba(30,146,170,.44)"); f.addColorStop(.5, k ? "rgba(10,90,120,.16)" : "rgba(8,76,106,.52)"); f.addColorStop(1, k ? "rgba(2,30,60,.2)" : "rgba(2,20,42,.88)");
      g.fillStyle = f; line(k); g.lineTo(w + 12, h + 20); g.lineTo(-12, h + 20); g.fill();
    }
    g.save(); g.beginPath(); g.rect(-20, y0, w + 40, h); g.clip();
    this.light(q => {
      for (let i = 0; i < 7; i++) { const x = w * (i + .3) / 7 + Math.sin(now * .5 + i * 2) * 24; this.beam(x, y0 - 10, x + 60, y0 + h * 1.3, w * (.05 + .03 * (i % 3)), [160, 245, 240], .34 + .12 * Math.sin(now * 1.3 + i)); }
      for (let j = 0; j < 10; j++) { const y = mix(y0, h, (j + .5) / 10); q.strokeStyle = rgba([176, 255, 246], .05 + .09 * Math.sin(now * 1.1 + j * 1.7) ** 2); q.lineWidth = 1 + 2.4 * Math.sin(now * .9 + j) ** 2; q.beginPath(); for (let x = -12; x <= w + 12; x += 12) q.lineTo(x, y + Math.sin(x * .021 + now * 1.3 + j * 2) * 9 + Math.sin(x * .052 - now * 1.8 + j) * 4); q.stroke(); }
    });
    g.restore();
    g.strokeStyle = "rgba(210,255,250,.8)"; g.lineWidth = 1.6; line(0); g.stroke();
    this.every(dt, up * (t < 3 ? 46 : 8), () => { const p = Math.random() < .6 ? this.pt(any(0, 1)) : { x: any(0, w), y: h }; this.sparks.push({ kind: "bubble", x: p.x + any(-8, 8), y: p.y, vx: 0, vy: -any(50, 150), life: 4, age: 0, size: any(1.5, 6), rgb: [200, 250, 250], turn: any(0, TAU) }); });
    if (t > 3.4) this.every(dt, 26, () => { const p = this.pt(any(0, 1)); this.sparks.push({ kind: "drop", x: p.x, y: p.y, vx: 0, vy: 0, life: 1.4, age: 0, size: any(1.5, 3), rgb: [180, 240, 250] }); });
  }

  // -- deuxième : la cire, à midi pile ---------------------------------------------------------------------
  noon(t, back) {
    const { g, w, h, S, cx, cy } = this, climb = soft(part(t, 0, 2.1)), a = mix(-2.9, -Math.PI / 2, climb), R = Math.min(w * .44, h * .44), away = soft(part(t, 3.8, 4.7)), x = cx + Math.cos(a) * R * 1.05, y = cy + Math.sin(a) * R * .96, born = soft(part(t, 0, .5)) * (1 - away);
    if (back) {
      g.save(); g.translate(cx, cy); g.globalAlpha = born * .9; g.strokeStyle = "#F5DCAE"; g.lineWidth = 1.5; g.beginPath(); g.arc(0, 0, R, 0, TAU); g.stroke();      // le cadran : l'ombre tourne, puis n'est plus là
      for (let i = 0; i < 24; i++) { const k = i * TAU / 24 - Math.PI / 2, l = i % 6 ? i % 2 ? .035 : .06 : .11; g.lineWidth = i % 6 ? 1.2 : 2.6; g.beginPath(); g.moveTo(Math.cos(k) * R * .985, Math.sin(k) * R * .985); g.lineTo(Math.cos(k) * R * (1 - l), Math.sin(k) * R * (1 - l)); g.stroke(); }
      g.restore();
      const far = (1 - climb) * S * .3;
      if (far > 1) { const keep = [this.cx, this.cy]; this.cx -= Math.cos(a) * far; this.cy -= Math.sin(a) * far * .55; this.onGear(q => { q.fillStyle = "#03090f"; q.fillRect(-S / 2, -S / 2, S, S); }, "source-over", .5 * born); [this.cx, this.cy] = keep; }
      return;
    }
    this.light(q => {
      const beam = soft(part(t, 1.5, 2.1)) * (1 - away), far = h * 1.5;
      for (const k of [-.16, 0, .16]) this.beam(cx, -h * .1, cx + w * k, far, w * .2, [255, 214, 128], .5 * beam);
      this.glow(x, y, h * .32, [255, 198, 96], .6 * born); this.glow(x, y, h * .085, [255, 246, 220], born);
      if (t > 2.1) { q.fillStyle = `rgba(255,224,150,${.6 * Math.exp((2.1 - t) * 2.4)})`; q.fillRect(-20, -20, w + 40, h + 40); }
    });
    if (t > 2) this.onGear(q => { q.lineCap = "round"; for (let i = 0; i < 20; i++) { const own = (i * .618) % 1, p = this._at(.06 + .9 * ((i * .382) % 1)), run = late(part(t, 2.1 + own * .6, 3.7 + own * .5)) * S * (.1 + .12 * own), x0 = p.x + p.nx * p.w * (own - .5) * 1.3, y0 = p.y + p.ny * p.w * (own - .5) * 1.3; if (run <= 0) continue; const f = q.createLinearGradient(0, y0, 0, y0 + run); f.addColorStop(0, "rgba(255,190,70,.2)"); f.addColorStop(1, "rgba(255,206,96,.98)"); q.strokeStyle = f; q.lineWidth = S * (.011 + .012 * own); q.beginPath(); q.moveTo(x0, y0); q.lineTo(x0 + Math.sin(i) * 3, y0 + run); q.stroke(); q.fillStyle = "rgba(255,246,212,.95)"; q.beginPath(); q.arc(x0 + Math.sin(i) * 3, y0 + run, S * (.0095 + .009 * own), 0, TAU); q.fill(); } }, "source-over", 1 - soft(part(t, 4.3, 5.6)));
    this.words("midi", cx, h * .87, h * .11, [255, 236, 190], part(t, 2.1, 2.2) * (1 - part(t, 2.9, 3.4)));
    this.words("midi une", cx, h * .87, h * .085, [214, 190, 150], part(t, 3.7, 3.9) * (1 - part(t, 4.5, 5)));
  }

  // -- troisième : onze nœuds ----------------------------------------------------------------------------------
  knots(t, back) {
    const { g, w, h } = this, n = clamp(Math.floor((t - .3) / .3) + 1, 0, 11), pull = soft(part(t, 3.84, 3.94)), fade = 1 - soft(part(t, 4.9, 6)), hum = t > 3.9 ? Math.sin(t * 70) * 5 * Math.exp((3.9 - t) * 4) : 0;
    if (!n || fade <= 0) return;
    const rope = (path, a = 1) => { g.lineCap = "round"; for (const [rgb, l, dash] of [[[58, 42, 26], 7.5, []], [[201, 172, 122], 5.4, []], [[246, 228, 188], 2, [5, 6]]]) { g.globalAlpha = a * fade; g.strokeStyle = rgba(rgb, 1); g.lineWidth = l * Math.max(.8, this.S / 380); g.setLineDash(dash); g.beginPath(); path(); g.stroke(); } g.setLineDash([]); g.globalAlpha = 1; };
    const spot = i => this.pt(.05 + .9 * i / 10), first = spot(0), last = spot(n - 1), loose = (1 - pull) * h * .3;
    if (t > 3.84 && !this.act.held) { this.act.held = true; this.shake = 9; }
    if (back) { rope(() => { g.moveTo(-20, h * .9); g.quadraticCurveTo(first.x * .5, mix(h * .95, (h * .9 + first.y) / 2, pull) + loose * .4 + hum, first.x, first.y); }); rope(() => { g.moveTo(w + 20, h * .1); g.quadraticCurveTo((last.x + w) / 2, (last.y + h * .1) / 2 + loose + hum, last.x, last.y); }); }
    for (let i = 0; i < n; i++) {
      const p = spot(i), k = late(part(t, .3 + i * .3, .52 + i * .3)), r = (p.w + this.S * .018) * mix(2.8, 1, k);
      if (!back && i) { const o = spot(i - 1); rope(() => { g.moveTo(o.x + o.nx * o.w * .5, o.y + o.ny * o.w * .5); g.quadraticCurveTo((o.x + p.x) / 2 - p.nx * p.w * .4, (o.y + p.y) / 2 - p.ny * p.w * .4, p.x - p.nx * p.w * .3, p.y - p.ny * p.w * .3); }, k); }
      g.save(); g.translate(p.x, p.y); g.rotate(p.a);
      for (const o of [-3.4, 3.4]) rope(() => g.ellipse(o, 0, 5, r, 0, back ? Math.PI / 2 : -Math.PI / 2, back ? Math.PI * 1.5 : Math.PI / 2), k);
      if (!back) { const s = Math.max(.8, this.S / 380) * k; g.globalAlpha = fade * k; g.fillStyle = "#3a2a1a"; g.beginPath(); g.ellipse(6, 0, 9.5 * s, 8 * s, .5, 0, TAU); g.fill(); g.fillStyle = "#dcc08a"; g.beginPath(); g.ellipse(5.4, -.8, 7.6 * s, 6.2 * s, .5, 0, TAU); g.fill(); g.strokeStyle = "#7a5c34"; g.lineWidth = 1.4; g.beginPath(); g.arc(5, -.5, 4 * s, .4, 3.4); g.stroke(); g.globalAlpha = 1; }
      g.restore();
    }
    if (back) return;
    const born = .3 + (n - 1) * .3;
    if (t < 3.8) this.words(COUNT[n - 1], w * (n % 2 ? .2 : .8), h * (.24 + .1 * (n % 3)), Math.min(h * (.1 + .006 * n), w * .12), [245, 220, 174], 1 - part(t, born + .16, born + .32 + (n === 11) * .4));
    this.words("Elle tient.", w / 2, h * .88, h * .1, [255, 246, 226], part(t, 4, 4.15) * (1 - part(t, 5.2, 5.8)));
  }

  // -- quatrième : un seul coup -----------------------------------------------------------------------------------
  blow(t, back, dt) {
    const { g, w, h, S, cx } = this, at = 2.05, hit = t - at, heat = hit < 0 ? soft(part(t, .1, 1.9)) : Math.exp(-hit * .62), p = this.pt(.7);
    this.dark = hit < 0 ? .5 * soft(part(t, 0, 1.4)) : .5 * (1 - soft(part(t, 3.4, 4.6)));
    if (back) {
      this.light(() => { this.glow(cx, h * 1.04, w * .7, [255, 92, 18], heat * (.5 + .07 * Math.sin(t * 13) + .05 * Math.sin(t * 29))); this.glow(cx, h * .98, w * .3, [255, 190, 90], heat * .5); });
      this.every(dt, heat * 30, () => this.sparks.push({ kind: "mote", x: any(w * .1, w * .9), y: h, vx: any(-14, 14), vy: -any(50, 170), life: any(1, 2.4), age: 0, size: any(2, 5), rgb: [255, 140, 50] }));
      return;
    }
    const fire = stops => q => { const c = this._at(.7), f = q.createRadialGradient(c.x, c.y, 0, c.x, c.y, S * .66); stops.forEach((x, i) => f.addColorStop(i / (stops.length - 1), x)); q.fillStyle = f; q.fillRect(-S / 2, -S / 2, S, S); };
    this.onGear(fire(["#ffb054", "#ff6a1e", "#c2300c", "#7a4030", "#ffffff"]), "multiply", heat * .96);      // le métal rougit, puis brille par le milieu
    this.onGear(fire(["rgba(255,214,140,.95)", "rgba(255,120,30,.6)", "rgba(200,40,0,.28)", "rgba(90,10,0,0)"]), "lighter", heat * (.8 + .06 * Math.sin(t * 17)));
    if (t > 1.1 && t < 3.1) {                                                                         // le marteau : il monte sans hâte, il redescend une fois
      const L = Math.max(w, h) * .8, k = S / 330, up = t < 1.72 ? mix(.45, 1, soft(part(t, 1.1, 1.72))) : hit < 0 ? 1 - part(t, 1.72, at) ** 2.6 : .34 * late(part(t, at, at + .5));
      g.save(); g.globalAlpha = part(t, 1.1, 1.35) * (1 - part(t, 2.6, 3)); g.translate(p.x + L, p.y + 30 * k); g.rotate(up * .36);
      const wood = g.createLinearGradient(0, -8 * k - 30 * k, 0, 8 * k - 30 * k); wood.addColorStop(0, "#6b4526"); wood.addColorStop(.4, "#3c2413"); wood.addColorStop(1, "#1a0e07"); g.fillStyle = wood; g.beginPath(); g.roundRect(-L - 6 * k, -62 * k, L + 40, 15 * k, 6 * k); g.fill();
      const iron = g.createLinearGradient(-L, -106 * k, -L, -30 * k); iron.addColorStop(0, "#6f7478"); iron.addColorStop(.25, "#34383c"); iron.addColorStop(.8, "#15181b"); iron.addColorStop(1, heat > .3 ? "#ff8a34" : "#3a2a22"); g.fillStyle = iron; g.beginPath(); g.roundRect(-L - 33 * k, -104 * k, 66 * k, 74 * k, 9 * k); g.fill();
      g.strokeStyle = "rgba(255,196,130,.5)"; g.lineWidth = 1.5; g.stroke(); g.fillStyle = "rgba(0,0,0,.35)"; g.fillRect(-L - 33 * k, -62 * k, 66 * k, 15 * k); g.restore();
    }
    if (hit >= 0 && !this.act.struck) {
      this.act.struck = true; this.shake = 22; this.flash = .8;
      this.burst(150, () => { const a = any(-Math.PI, 0) + any(-.25, .25), v = any(120, 760); return { kind: "spark", x: p.x, y: p.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v * .9, life: any(.4, 1.7), size: any(.8, 2.4), rgb: [[255, 214, 140], [255, 150, 50], [255, 244, 214]][Math.floor(any(0, 3))] }; });
    }
    if (hit > 0 && hit < 1.2) this.light(q => { q.strokeStyle = rgba([255, 210, 150], .8 * Math.exp(-hit * 4)); q.lineWidth = 5 * Math.exp(-hit * 2); q.beginPath(); q.ellipse(p.x, p.y, hit * w * 1.1, hit * w * .7, 0, 0, TAU); q.stroke(); this.glow(p.x, p.y, S * .6, [255, 170, 80], Math.exp(-hit * 3)); });
    if (hit > .3 && hit < 1.8) this.every(dt, 16, () => { const s = this.pt(any(.3, 1)); this.sparks.push({ kind: "smoke", x: s.x, y: s.y, vx: any(-10, 10), vy: -any(20, 60), life: any(1, 2), age: 0, size: any(10, 26), rgb: [150, 140, 136] }); });
  }

  // -- cinquième : le nœud, à deux ------------------------------------------------------------------------------------
  twins(t, back, dt) {
    const { g, w, h, S } = this, grow = soft(part(t, .1, 3.2)), tie = late(part(t, 3.3, 4)), fade = 1 - soft(part(t, 4.9, 6.2)), N = 240, STEP = 3, start = this.ease(.02);
    if (fade <= 0) return;
    g.save(); g.lineCap = g.lineJoin = "round"; g.globalAlpha = fade;
    for (const side of [0, 1]) {
      const rgb = side ? [140, 204, 255] : [255, 168, 220], far = side ? [w + 30, h * .5] : [-30, h * .25], n = Math.floor(N * grow / STEP) * STEP;
      const at = i => {
        const q = i / N;
        if (q < .3) { const e = soft(q / .3); return [mix(far[0], start.x, e), mix(far[1], start.y, e) + Math.sin(q * 24 + this.t * 3 + side * 3) * h * .09 * (1 - e), 1]; }      // le bout libre, tenu par l'un des deux
        const p = this.ease(.02 + (q - .3) / .7 * .95), a = q * 36.6 - 10.4 + side * Math.PI + this.t * 1.3, r = (p.w + S * .03) * mix(1.5, 1, tie) * soft(part(q, .3, .44));
        return [p.x + p.nx * Math.cos(a) * r, p.y + p.ny * Math.cos(a) * r, Math.sin(a)];
      };
      for (let i = 0, from = at(0); i < n; i += STEP) {                                                 // devant l'arme, le ruban est large et clair ; derrière, fin et sombre
        const row = [from]; for (let k = 1; k <= STEP; k++) row.push(at(i + k)); from = row[STEP];
        const z = row[1][2]; if (z < 0 !== back) continue;
        const k = (z + 1) / 2, c = rgb.map(v => v * mix(.34, 1, k));
        g.beginPath(); row.forEach((p, j) => j ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1]));
        g.strokeStyle = rgba(c, 1); g.lineWidth = mix(2.4, 6.8, k) * S / 360; g.stroke();
        g.strokeStyle = rgba(c.map(v => mix(v, 255, .75 * k)), 1); g.lineWidth = mix(.5, 2, k) * S / 360; g.stroke();
      }
      if (!back && n && grow < 1) { const p = at(n); this.light(() => { this.glow(p[0], p[1], S * .12, rgb, .95); this.glow(p[0], p[1], S * .035, [255, 255, 255], 1); }); }
    }
    g.restore();
    if (back) return;
    if (tie > 0) { const p = this.pt(.55), r = S * .17 * tie; for (const side of [-1, 1]) { const rgb = side > 0 ? [140, 204, 255] : [255, 168, 220]; for (const [l, c, a] of [[9, rgb, .85], [2.4, [255, 255, 255], .9]]) { g.save(); g.translate(p.x, p.y); g.lineCap = "round"; g.globalAlpha = a * fade; g.strokeStyle = rgba(c, 1); g.lineWidth = l * S / 360; g.beginPath(); g.moveTo(0, 0); g.bezierCurveTo(side * r * 1.5, -r * 1.2, side * r * 1.9, r * .5, 0, 0); g.bezierCurveTo(side * r * .3, r * .5, side * r * .8, r * .9, side * r * .7, r * 1.35); g.stroke(); g.restore(); } } this.light(() => this.glow(p.x, p.y, S * .28, [255, 220, 245], (1 - tie) * 1.4 * fade + .12)); }
    this.every(dt, 9 * fade, () => this.sparks.push({ kind: "petal", x: any(0, w), y: -10, vx: any(-14, 20), vy: any(26, 60), life: 7, age: 0, size: any(4, 8), rgb: Math.random() < .5 ? [255, 190, 222] : [196, 222, 255], turn: any(0, TAU) }));
  }

  // -- l'ouvrage soigné : une matière vivante ------------------------------------------------------------------------------
  ouvrage(dt) {
    const j = this.job; if (!j) return;
    const { g, w, h, t } = this, v = j.seen, m = MOODS[j.mood], end = j.end, [hi, main, low, edge] = MATTER[j.trade], R = Math.min(w * .2, h * .215), cx = w / 2 - Math.max(0, 420 - w) * .13, cy = h * .43, ease = Math.min(1, dt * 5 + this.calm);
    for (const k of Object.keys(m)) v[k] += (m[k] - v[k]) * ease;
    v.form += (j.form - v.form) * ease; v.care += (j.care - v.care) * ease;
    if (j.push) { j.push.t += dt; if (j.push.t > 1) j.push = null; }
    if (end) this._close(j, dt);
    const p = j.push, k = p ? Math.exp(-p.t * 4) * Math.sin(p.t * 15) : 0, act = p && p.act, wide = 1 + (act === "shape" ? .2 : act === "sign" ? .12 : 0) * k, high = 1 - (act === "shape" ? .22 : 0) * k + (act === "rest" ? .1 * Math.sin(part(p ? p.t : 1, 0, 1) * Math.PI) : 0), open = end ? soft(part(end.t, .15, .5)) : 0, made = clamp(v.form / j.need);
    this.light(() => { this.glow(cx, cy, R * 2.9, main, .3 * (1 - v.dim) + .25 * (end ? 1 - open : 0)); this.glow(cx, this.table + (h - this.table) * .35, R * 2.2, main, .34 * (1 - v.dim)); });
    if (open < 1) {
      const out = a => { const f = TAU / 9, cut = Math.cos(f / 2) / Math.cos(((a + t * .12) % f + f) % f - f / 2), thorn = Math.abs(((a * 9 / TAU + .13 * Math.sin(t * 6)) % 1 + 1) % 1 - .5) * 2; return R * (1 - open * .96) * (1 + v.wave * (Math.sin(v.k * a + t * v.pace * 2) + .6 * Math.sin((Math.round(v.k) + 1) * a - t * v.pace * 2.6 + 1)) + v.spike * (thorn ** 3 - .2) + (v.spike ? .014 * Math.sin(t * 31) * v.spike * 6 : 0)) * mix(1, cut, v.facet); };
      const trace = s => { g.beginPath(); for (let i = 0; i <= 90; i++) { const a = i / 90 * TAU, r = out(a) * s; g.lineTo(cx + Math.cos(a) * r * wide, cy + Math.sin(a) * r * high); } g.closePath(); };
      const f = g.createRadialGradient(cx - R * .35, cy - R * .42, R * .05, cx, cy, R * 1.12), dim = c => c.map(x => Math.round(x * (1 - v.dim)));
      f.addColorStop(0, rgba(dim(hi), 1)); f.addColorStop(.3, rgba(dim(main), 1)); f.addColorStop(.72, rgba(dim(low), 1)); f.addColorStop(1, rgba(edge, 1));
      g.save(); g.globalAlpha = 1 - .55 * soft(made); g.shadowColor = "rgba(2,8,14,.7)"; g.shadowBlur = 24 * this.dpr; g.shadowOffsetY = 10 * this.dpr; g.fillStyle = f; trace(1); g.fill(); g.restore();
      g.save(); trace(1); g.clip(); g.globalCompositeOperation = "lighter";                          // le dedans : veines de feu, cernes du bois, bulles, grains de sucre
      if (j.trade === "woodwork") for (let i = 1; i < 7; i++) { g.strokeStyle = rgba([255, 220, 160], .13 * (1 - v.dim)); g.lineWidth = 2; trace(i / 7); g.stroke(); }
      else if (j.trade === "forge") for (let i = 0; i < 6; i++) { g.strokeStyle = rgba([255, 226, 150], (.14 + .16 * Math.sin(t * 2 + i * 2) ** 2) * (1 - v.dim)); g.lineWidth = 2.4; g.beginPath(); for (let s = 0; s <= 8; s++) { const a = i * 1.05 + Math.sin(s * 1.3 + t * .5 + i) * .4, r = R * s / 8; g.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r); } g.stroke(); }
      else for (let i = 0; i < 16; i++) { const own = (i * .618) % 1, rise = (t * (.1 + .16 * own) + own) % 1, a = (i * .377 % 1 - .5) * 1.5; g.strokeStyle = rgba(hi, .4 * Math.sin(rise * Math.PI) * (1 - v.dim)); g.lineWidth = 1.2; g.beginPath(); g.arc(cx + a * R + Math.sin(t * 2 + i) * 4, cy + R - rise * R * 2, 2 + own * 6, 0, TAU); j.trade === "cooking" ? (g.fillStyle = g.strokeStyle, g.fill()) : g.stroke(); }
      g.restore();
      this.light(q => { q.strokeStyle = rgba(hi, .35 + .4 * v.shine); q.lineWidth = 1.6; trace(.985); q.stroke(); q.fillStyle = `rgba(255,255,255,${.22 * (1 - v.dim)})`; q.beginPath(); q.ellipse(cx - R * .36, cy - R * .46, R * .26, R * .13, -.7, 0, TAU); q.fill(); });
      if (v.shine > .5) this.light(() => { for (let i = 0; i < 7; i++) { const own = (i * .618) % 1, k2 = (t * .7 + own) % 1, a = own * TAU * 3; this.glow(cx + Math.cos(a) * R * .8, cy + Math.sin(a) * R * .8, 9 * Math.sin(k2 * Math.PI), [255, 255, 255], (v.shine - .5) * 2 * Math.sin(k2 * Math.PI)); } });
    }
    const look = end ? mix(.9, 1.28, late(part(end.t, .2, .8))) : mix(.72, .9, made), a = end ? 1 : soft(made) * .96 + .04;
    if (end && end.t > .2) this._halo(j, end, cx, cy, R);
    g.save(); g.globalAlpha = a; if (a > .6) { g.shadowColor = "rgba(2,8,14,.7)"; g.shadowBlur = 16 * this.dpr; g.shadowOffsetY = 6 * this.dpr; } this.put(g, j.item, cx, cy, R * 2 * look); g.restore();
    if (p && act === "polish") this.light(() => { for (let i = 0; i < 9; i++) { const s = p.t * 9 - i * .16, r = R * 1.1; this.glow(cx + Math.cos(s) * r, cy + Math.sin(s) * r, 16 - i, [255, 244, 214], .8 * (1 - p.t) * (1 - i / 9)); } });
    if (p && act === "sign" && p.t < .05) this.burst(40, () => { const s = any(0, TAU), q = any(60, 340); return { kind: j.trade === "forge" ? "spark" : "mote", x: cx, y: cy, vx: Math.cos(s) * q, vy: Math.sin(s) * q, life: any(.4, 1), size: j.trade === "forge" ? any(1, 2) : any(3, 8), rgb: hi }; });
    if (!end) this._gauges(j, cx, cy, R * 1.72);
  }
  /* Forme à gauche, soin à droite, et le fantôme de ce que donnerait le geste montré. */
  _gauges(j, cx, cy, R) {
    const { g, h, w } = this, v = j.seen, span = 1.75, ghost = j.ghost, size = clamp(Math.min(h * .046, w * .036), 13, 20);
    const arc = (side, most, value, more, rgb, marks, name, text) => {
      const at = x => side < 0 ? Math.PI / 2 + (Math.PI - span) / 2 + span * clamp(x / most) : Math.PI / 2 - (Math.PI - span) / 2 - span * clamp(x / most), draw = (a, b, l, c) => { g.strokeStyle = c; g.lineWidth = l; g.beginPath(); g.arc(cx, cy, R, Math.min(at(a), at(b)), Math.max(at(a), at(b))); g.stroke(); };
      g.lineCap = "round"; draw(0, most, 11, "rgba(3,12,18,.82)"); draw(0, most, 7, "rgba(245,220,174,.13)");
      if (more > value) draw(value, more, 7, rgba(rgb, .38));
      if (value > .05) { draw(0, value, 7, rgba(rgb, 1)); this.light(() => this.glow(cx + Math.cos(at(value)) * R, cy + Math.sin(at(value)) * R, 15, rgb, .8)); }
      for (const [x, label] of marks) { const a = at(x), on = value >= x - .05; g.strokeStyle = on ? "#fff6de" : "#F5DCAE"; g.lineWidth = on ? 3 : 1.6; g.beginPath(); g.moveTo(cx + Math.cos(a) * (R - 8), cy + Math.sin(a) * (R - 8)); g.lineTo(cx + Math.cos(a) * (R + 9), cy + Math.sin(a) * (R + 9)); g.stroke(); this.words(label, cx + Math.cos(a) * (R + 14), cy + Math.sin(a) * (R + 14), size, on ? [255, 246, 222] : [214, 196, 160], on ? 1 : .8, side < 0 ? "right" : "left", on ? "700" : "500"); }
      const foot = at(0); this.words(name, cx + Math.cos(foot) * (R + 6) + side * 12, cy + Math.sin(foot) * R + size * .9, size * 1.06, rgb, 1, side < 0 ? "right" : "left", "700"); this.words(text, cx + Math.cos(foot) * (R + 6) + side * 12, cy + Math.sin(foot) * R + size * 2.15, size * 1.3, [255, 246, 222], 1, side < 0 ? "right" : "left", "700");
    };
    arc(-1, j.need * 1.3, v.form, ghost ? ghost.form : 0, [103, 216, 196], [[j.need, "assez"]], "Forme", `${j.form} / ${j.need}`);
    arc(1, 20, v.care, ghost ? ghost.care : 0, [246, 190, 88], j.marks, "Soin", String(j.care));
    const gap = Math.min(19, w * .05), n = j.most; for (let i = 0; i < n; i++) { const x = w / 2 + (i - (n - 1) / 2) * gap, y = h - 15, on = i < j.hold; g.fillStyle = "rgba(3,12,18,.85)"; g.beginPath(); g.arc(x, y, 6.4, 0, TAU); g.fill(); g.fillStyle = on ? "#67D8C4" : "rgba(245,220,174,.16)"; g.beginPath(); g.arc(x, y, 4.4, 0, TAU); g.fill(); if (on) this.light(() => this.glow(x, y, 11, [103, 216, 196], .45)); }
  }
  _close(j, dt) {
    const e = j.end, { w, h } = this, cx = w / 2 - Math.max(0, 420 - w) * .13, cy = h * .43, [hi] = MATTER[j.trade], from = e.t; e.t += dt;
    const on = (x, f) => { if (from < x && e.t >= x) f(); };
    on(.32, () => { this.flash = .35 + .2 * e.grade; this.shake = 3 + e.grade * 2; this.ring(["maille2", "verre", "verre", "gong"][e.grade], { gain: [.5, .5, .6, 1][e.grade], rate: e.grade === 1 ? 1.5 : 1 }); this.burst(30 + 40 * e.grade, () => { const a = any(0, TAU), v = any(60, 200 + 120 * e.grade); return { kind: "mote", x: cx, y: cy, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: any(.5, 1.6), size: any(2, 8), rgb: Math.random() < .5 ? hi : [245, 205, 140] }; }); });
    if (e.grade > 1) on(1.25, () => { this.shake = 7; this.ring("enclume3", { gain: .5, rate: .6 }); });
    if (e.t >= 2.2 && e.done) { e.done(); e.done = null; }
  }
  _halo(j, e, cx, cy, R) {
    const { g, t, h } = this, k = late(part(e.t, .25, 1));
    if (e.grade === 3) this.light(q => { for (let i = 0; i < 14; i++) { const a = i / 14 * TAU + t * .16, l = R * (2.5 + .5 * Math.sin(i * 2.4 + t)) * k, f = q.createRadialGradient(cx, cy, R * .3, cx, cy, l); f.addColorStop(0, "rgba(255,214,130,.4)"); f.addColorStop(1, "rgba(255,190,80,0)"); q.fillStyle = f; q.beginPath(); q.moveTo(cx, cy); q.arc(cx, cy, l, a - .07, a + .07); q.fill(); } });
    if (e.grade) { g.save(); g.globalAlpha = k * .9; g.strokeStyle = e.grade === 3 ? "#ffd98a" : "#F5DCAE"; g.lineWidth = 1 + e.grade * .8; g.beginPath(); g.arc(cx, cy, R * 1.5 * mix(.7, 1, k), -Math.PI / 2, -Math.PI / 2 + TAU * k); g.stroke(); g.restore(); }
    const wax = this.art("Cire"), s = part(e.t, 1.1, 1.25);
    this.words(e.label, cx, h * .86, h * .1, e.grade ? [255, 230, 176] : [226, 220, 204], part(e.t, .6, .9));
    if (e.grade > 1 && wax && s > 0) { const size = R * .95 * mix(2.2, 1, s); g.save(); g.globalAlpha = s; g.translate(cx + R * 1.05, cy + R * .95); g.rotate(-.2); g.drawImage(wax, -size / 2, -size / 2, size, size); g.restore(); }
  }

  // -- le butin ------------------------------------------------------------------------------------------------------------
  butin(dt) {
    const d = this.drops; if (!d) return;
    const { g, w, h } = this, rows = d.rows, wide = Math.min(rows.length, w < 520 ? 4 : 5) || 1, deep = Math.ceil(rows.length / wide), size = Math.min(w / (wide + .5), h * (deep > 2 ? .3 : deep > 1 ? .36 : .46), 150);
    d.t += dt;
    this.light(() => this.glow(w * .42, h * .74, w * .6, [255, 164, 84], .2));
    rows.forEach((r, k) => {
      const line = Math.floor(k / wide), inline = Math.min(wide, rows.length - line * wide), f = deep > 1 ? line / (deep - 1) : .6, s0 = size * mix(.86, 1, f), x = w / 2 + (k % wide - (inline - 1) / 2) * size * mix(1, 1.08, f), y = mix(this.table, h, deep > 1 ? mix(deep > 2 ? .2 : .3, .84, f) : .6) - s0 * .36, s = s0, age = d.t - r.born;
      if (age < 0) return;
      const fall = .34, up = age < fall ? (1 - (age / fall) ** 2) * (y + size) : Math.abs(Math.sin(Math.min(1, (age - fall) / .26) * Math.PI)) * 18 + Math.abs(Math.sin(clamp((age - fall - .26) / .18) * Math.PI)) * 6, rgb = GLOW[r.rarity], rest = part(age, fall, fall + .5);
      if (age >= fall && !r.hit) { r.hit = 1; this.ring(rgb && r.rarity !== "uncommon" ? "verre" : "maille" + (1 + k % 3), { gain: rgb && r.rarity !== "uncommon" ? .5 : .35, rate: any(.9, 1.15), pan: (x / w - .5) * .8 }); if (r.rarity === "legendary" || r.rarity === "epic") { this.shake = 6; this.burst(36, () => ({ kind: "mote", x, y: y + s * .3, vx: any(-120, 120), vy: -any(30, 260), life: any(.5, 1.3), size: any(2, 6), rgb })); } }
      if (rgb) this.light(() => { const tall = { uncommon: 0, rare: .45, epic: .7, legendary: .95, mythic: 1 }[r.rarity] * rest * (.85 + .15 * Math.sin(this.t * 3 + k)); if (tall) this.beam(x, y + s * .42, x, y - s * 2.1, s * .46, rgb, tall); this.glow(x, y + s * .2, s * .85, rgb, .5 * rest); });
      g.save(); g.globalAlpha = .55 * clamp(1 - up / 160); g.fillStyle = "#02080e"; g.beginPath(); g.ellipse(x, y + s * .43, s * .36, s * .09, 0, 0, TAU); g.fill(); g.restore();
      g.save(); g.translate(x, y - up); g.rotate(age < fall ? r.spin * (1 - age / fall) * 2 : 0); this.put(g, r.id, 0, 0, s); g.restore();
      if (r.n > 1) this.words("×" + r.n, x + s * .4, y + s * .34, clamp(s * .22, 15, 24), [255, 246, 222], rest, "right", "700");
    });
    if (d.gold) this.words(`+ ${d.gold} or`, w / 2, h * .1, clamp(h * .075, 18, 30), [255, 224, 150], part(d.t, .5 + rows.length * .13, .9 + rows.length * .13), "center", "700");
    if (!rows.length) this.words("Rien. Même la table a l’air déçue.", w / 2, h * .5, clamp(h * .06, 16, 24), [226, 220, 204], part(d.t, .2, .6));
  }

  // -- ce qui vole -------------------------------------------------------------------------------------------------------------
  every(dt, rate, make) { let n = this.sparks.length > 420 ? 0 : rate * dt; while (n > Math.random()) { make(); n--; } }
  burst(n, make) { if (!this.calm) for (let i = 0; i < n; i++) this.sparks.push({ age: 0, ...make() }); }
  _sparks(dt) {
    const g = this.g, { h } = this; g.save(); g.lineCap = "round";
    this.sparks = this.sparks.filter(s => {
      s.age += dt; if (s.age > s.life) return false;
      const k = 1 - s.age / s.life;
      if (s.kind === "spark" || s.kind === "drop") { s.vy += 980 * dt; if (s.kind === "spark" && s.vy > 0 && s.y > mix(this.table || h, h, .5)) { s.vy *= -.35; s.vx *= .6; } }
      else if (s.kind === "mote") { s.vx *= 1 - dt * 1.6; s.vy *= 1 - dt * 1.2; }
      if (s.kind === "bubble") { s.x += Math.sin(s.age * 6 + s.turn) * 16 * dt; if (s.y < (this.level || 0) + 4) return false; }
      if (s.kind === "petal") { s.x += Math.sin(s.age * 2 + s.turn) * 26 * dt; if (s.y > h + 12) return false; }
      s.x += s.vx * dt; s.y += s.vy * dt;
      g.globalCompositeOperation = s.kind === "smoke" || s.kind === "petal" || s.kind === "bubble" ? "source-over" : "lighter";
      if (s.kind === "spark" || s.kind === "drop") { g.globalAlpha = Math.min(1, k * 1.6); g.strokeStyle = rgba(s.rgb, 1); g.lineWidth = s.size; g.beginPath(); g.moveTo(s.x, s.y); g.lineTo(s.x - s.vx * .022, s.y - s.vy * .022); g.stroke(); }
      else if (s.kind === "bubble") { g.globalAlpha = Math.min(.8, s.age * 4); g.strokeStyle = rgba(s.rgb, .8); g.lineWidth = 1; g.beginPath(); g.arc(s.x, s.y, s.size, 0, TAU); g.stroke(); g.fillStyle = "rgba(255,255,255,.7)"; g.beginPath(); g.arc(s.x - s.size * .35, s.y - s.size * .35, s.size * .22, 0, TAU); g.fill(); }
      else if (s.kind === "petal") { g.globalAlpha = Math.min(1, k * 4) * .9; g.fillStyle = rgba(s.rgb, 1); g.beginPath(); g.ellipse(s.x, s.y, s.size, s.size * (.25 + .35 * Math.abs(Math.sin(s.age * 2.4 + s.turn))), s.age + s.turn, 0, TAU); g.fill(); }
      else if (s.kind === "smoke") this.glow(s.x, s.y, s.size * (1 + s.age * 1.6), s.rgb, .16 * k);
      else this.glow(s.x, s.y, s.size * (1 + k), s.rgb, k);
      return true;
    });
    g.restore();
  }
  /* L'air de la ville : embruns, poussière d'or, vent, braises, pétales. */
  _air(dt) {
    const g = this.g, { w, h, t } = this, [kind, rgb] = AIR[this.city], many = this.calm ? 0 : Math.round(clamp(w * h / 7000, 14, 44));
    while (this.motes.length < many) this.motes.push({ x: Math.random(), y: Math.random(), z: any(.4, 1), o: any(0, TAU) });
    g.save(); g.lineCap = "round"; if (kind !== "petal") g.globalCompositeOperation = "lighter";
    for (const m of this.motes) {
      const [vx, vy] = { spray: [.012, -.02], dust: [.014, .008], wind: [.3, .02], ember: [.01, -.07], petal: [.03, .05] }[kind];
      m.x += vx * m.z * dt; m.y += vy * m.z * dt; m.x -= Math.floor(m.x); m.y -= Math.floor(m.y);
      const x = (m.x + .012 * Math.sin(t * .8 + m.o)) * w, y = m.y * h, a = Math.min(1, Math.min(m.y, 1 - m.y) * 6) * (.5 + .5 * Math.sin(t * (kind === "ember" ? 5 : 1.1) + m.o));
      if (kind === "wind") { g.globalAlpha = .22 * a * m.z; g.strokeStyle = rgba(rgb, 1); g.lineWidth = m.z * 1.2; g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x - 24 * m.z, y - 4, x - 52 * m.z, y + 3 * Math.sin(m.o)); g.stroke(); }
      else if (kind === "petal") { g.globalAlpha = .75 * a * m.z; g.fillStyle = rgba(rgb, 1); g.beginPath(); g.ellipse(x, y, 4.4 * m.z, 4.4 * m.z * (.3 + .4 * Math.abs(Math.sin(t * 1.3 + m.o))), t * .7 + m.o, 0, TAU); g.fill(); }
      else this.glow(x, y, (kind === "ember" ? 5 : 4) * m.z, rgb, (kind === "ember" ? .9 : .5) * a * m.z);
    }
    g.restore();
  }
}
