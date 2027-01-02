'use strict';
/* Joue une année entière en cliquant sur les boutons du lecteur, sans navigateur. Lancé par test_page.py, une fois par voie.
   Ce DOM minuscule ne connaît que ce dont la page se sert : lui demander autre chose arrête l'essai. */
const fs = require('fs'), path = require('path'), vm = require('vm');
const { folder, voie } = JSON.parse(fs.readFileSync(0, 'utf8'));
const BROKEN = /\b(undefined|null|NaN)\b|\[object|\{\w+\}/;

class Tag {
  constructor(tag) { Object.assign(this, { tag, attrs: {}, kids: [], on: {}, hidden: false, offsetHeight: 300, classList: { toggle() {} } }); }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  addEventListener(type, act) { this.on[type] = act; }
  append(...kids) { this.kids.push(...kids.map(k => (k instanceof Tag ? k : String(k)))); }
  replaceChildren(...kids) { this.kids = []; this.append(...kids); }
  focus() {}
  scrollIntoView() {}
  get text() { return this.kids.map(k => (typeof k === 'string' ? k : k.text)).join(' '); }
  all(tag, look) { return this.kids.filter(k => k instanceof Tag).flatMap(k => [...(k.tag === tag && (!look || (k.attrs.class || '').split(' ').includes(look)) ? [k] : []), ...k.all(tag, look)]); }
  querySelector(tag) { return this.all(tag)[0] || null; }
}

class Page {
  constructor(saved) {
    const parts = Object.fromEntries(['scene', 'ribbon', 'tabs', 'main', 'bar'].map(id => [id, new Tag(id)])), hot = { data: saved, snapshot: take => { this.save = take; } };
    Object.assign(this, parts);
    const find = look => ['section', 'div'].flatMap(tag => parts.main.all(tag, look))[0] || null;
    const document = { body: new Tag('body'), getElementById: id => parts[id], createElement: tag => new Tag(tag), createElementNS: (_, tag) => new Tag(tag),
      querySelector: css => (css === 'header' ? new Tag('header') : find(css.slice(1))) };
    const world = vm.createContext({ document, window: { claude: { hot } }, matchMedia: () => ({ matches: true }), scrollY: 0, scrollTo() {}, TextEncoder });
    for (const name of ['data.js', 'engine.js', 'scene.js', 'app.js']) vm.runInContext(fs.readFileSync(path.join(folder, name), 'utf8'), world, { filename: name });
    this.screens = 0;
    this.look();
  }
  /* Chaque écran affiché passe ici : un titre, des mots partout, et aucune donnée brute. */
  look() {
    const { main, bar, tabs, scene } = this, shown = main.text;
    const fail = why => { throw new Error(`${why} : ${shown.slice(0, 400)}`); };
    if (main.all('h1').length !== 1) fail('Il faut un titre, et un seul');
    for (const text of [shown, bar.text, tabs.text]) if (BROKEN.test(text)) fail(`« ${text.match(BROKEN)[0]} » affiché`);
    for (const b of [...main.all('button'), ...bar.all('button')]) if (!b.text.trim()) fail('Bouton sans texte');
    for (const x of [...scene.all('g'), ...scene.all('path'), ...main.all('path'), ...main.all('g')]) if (BROKEN.test(Object.values(x.attrs).join(' '))) fail(`Dessin cassé, ${JSON.stringify(x.attrs)}`);
    this.screens += 1;
  }
  click(button) {
    if (!button || 'disabled' in button.attrs) throw new Error(`Bouton absent ou inactif : ${this.main.text.slice(0, 200)} / ${this.bar.text}`);
    button.on.click();
    this.look();
  }
  buttons(label, where = this.main) { return where.all('button').filter(b => b.text.startsWith(label) && !('disabled' in b.attrs)); }
  tab(label) { this.click(this.buttons(label, this.tabs)[0]); }
  next(label = '') { this.click(this.buttons(label, this.bar)[0]); }
  change(id, value) { const list = [...this.main.all('select'), ...this.bar.all('select')].find(x => x.attrs.id === id); list.on.change({ target: { value } }); this.look(); }
  facts() { return Object.fromEntries(this.main.all('div', 'facts')[0].kids.map(k => [k.kids[1].text, Number(k.kids[0].text)])); }
}

let dice = 7 + voie;
const roll = n => { dice = (Math.imul(dice, 1103515245) + 12345) >>> 0; return (dice >>> 8) % n; };
const pick = list => list[roll(list.length)];
const need = (ok, why) => { if (!ok) throw new Error(why); };

function quests(page) {
  for (let open; (open = page.buttons('Jouer')).length;) {
    page.click(pick(open));
    while (!page.buttons('Retour', page.bar).length) {
      const options = page.main.all('button', 'choice').filter(b => !('disabled' in b.attrs));
      if (options.length) page.click(pick(options)); else page.next('Continuer');
    }
    page.next('Retour');
  }
}
function crossings(page) {
  const left = () => [...page.buttons('Écouter'), ...page.buttons('Attendre avec')];
  while (left().length) {
    page.click(left()[0]);
    while (page.buttons('Attendre un tour', page.bar).length) page.next('Attendre un tour');
    page.next('Repartir');
  }
}
function missions(page) {
  for (let i = 0; i < 4 && page.buttons('Accepter').length; i++) {
    page.click(pick(page.buttons('Accepter')));
    page.click(pick(page.main.all('button', 'choice')));
    page.next('Retour');
  }
}
/* Ouvre tout ce qui se lit dans un onglet, puis revient. */
function readAll(page, label, twice) {
  for (let i = 0; i < page.buttons(label).length; i++) { page.click(page.buttons(label)[i]); if (twice) page.click(page.buttons(twice)[0]); page.next(); }
}

/* L'un des cinq héros, puis l'un des trois guides : chacun garde son nom jusqu'à la page de l'année. */
function start(hero) {
  const page = new Page(), [me, mine] = [hero, voie].map(n => {
    const name = page.main.all('button')[n].all('b')[0].text;
    page.click(page.main.all('button')[n]);
    return name;
  });
  return { page, me, mine };
}
function starts() {
  return [0, 1, 2, 3, 4].map(hero => {
    const { page, me, mine } = start(hero);
    page.tab('Ton année');
    need(page.main.text.includes(`${me}.`), `${me} n'est plus nommé`);
    need(page.main.all('select').find(x => x.attrs.id === 'voie').all('option').find(x => 'selected' in x.attrs).text === mine, `${mine} ne tient plus la corde`);
    return `${me}, ${mine}`;
  });
}

function year() {
  const { page } = start(voie);
  for (let week = 1; week <= 52; week++) {
    quests(page);
    page.tab('Titans'); crossings(page); if (week % 6 === 0) readAll(page, 'Sa fiche');
    page.tab('Missions'); missions(page);
    page.tab('Donjons'); if (week % 6 === 0) readAll(page, 'Y descendre', 'Relire en équipe');
    page.tab('Ruines');
    for (const b of page.main.all('div', 'row').flatMap(r => r.all('button')).slice((week - 1) % 36, (week - 1) % 36 + 1)) { page.click(b); page.next(); }
    if (week === 52) readAll(page, '1');
    page.tab('Ton année'); if (week % 13 === 0) { page.change('mot', '1'); page.change('mot', '0'); }
    page.tab('Quêtes');
    if (week === 52) break;
    page.next('Semaine suivante');
    if (!page.bar.kids.length) page.click(pick(page.main.all('button', 'choice')));
  }
  page.next('Voir ton année');
  const facts = page.facts(), titles = page.main.text.includes('Tes titres');

  /* Une nouvelle version de la page reprend la lecture au même endroit, et revenir en arrière rend l'année d'avant. */
  const again = new Page(JSON.parse(JSON.stringify(page.save())));
  need(again.main.text === page.main.text, 'La lecture ne reprend pas au même endroit');
  const back = again.buttons('Rejouer');
  again.click(back[Math.floor(back.length / 2)]);
  again.tab('Ton année');
  need(again.facts()['quêtes finies'] < facts['quêtes finies'], 'Revenir en arrière ne change rien');
  need(JSON.stringify(page.facts()) === JSON.stringify(facts), 'Revenir en arrière change une autre lecture');
  return { facts, titles, screens: page.screens };
}

/* Avancer d'un coup, chapitre par chapitre, jusqu'à la dernière semaine. */
function jumps() {
  const { page } = start(4), weeks = [];
  for (let list; (list = page.bar.all('select')[0]);) {
    const target = list.all('option')[1].attrs.value;
    page.change('avancer', target);
    need(page.main.all('h1')[0].text === `Semaine ${target}`, `Avancer jusqu'à ${target}`);
    weeks.push(Number(target));
  }
  return weeks;
}

process.stdout.write(JSON.stringify({ ...year(), jumps: jumps(), starts: starts() }));
