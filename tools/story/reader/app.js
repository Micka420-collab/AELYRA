'use strict';
/* Écran du lecteur. L'année vit dans `year`, en mémoire : fermer la page efface tout. */
{
  const D = window.AELYRA, E = Engine, $ = id => document.getElementById(id);
  const index = rows => Object.fromEntries(rows.map(r => [r.id, r]));
  const quests = index(D.quests), missions = index(D.missions), choices = index(D.choices);
  const CAMPS = { none: 'Aucun camp', oathkeepers: 'Gardiens du Serment', abyss_heirs: 'Héritiers des Abysses', unbound: 'Affranchis' };
  const JOURNAL = { main: 'Quête principale', side: 'Quête secondaire', exploration: 'Exploration' };
  const TABS = [['quests', 'Quêtes'], ['titans', 'Titans'], ['missions', 'Missions'], ['dungeons', 'Donjons'], ['ruins', 'Ruines'], ['you', 'Ton année']];
  const TINTS = { blade: '#ffa392', axe: '#e8c184', staff: '#93dcd4', necromancer: '#c9b6f2', bow: '#bdd494', Kwang: '#ffb391', Yin: '#bfe6d8', Voyageur: '#ffdc8f' };
  const { heroes, guides } = D.start, called = (rows, id) => (rows.find(r => r.id === id) || {}).name;
  let hero = null, year = null, view = 'quests', play = null, word = 0;

  /* Espaces insécables : un guillemet ou un point d'interrogation ne commence jamais une ligne. */
  const fr = text => String(text).replace(/« /g, '«\u00a0').replace(/ ([»?!:;])/g, '\u00a0$1');
  /* Tout texte passe par des nœuds de texte, jamais par du HTML. */
  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith('on')) el.addEventListener(k.slice(2), v); else el.setAttribute(k, v === true ? '' : v);
    }
    el.append(...kids.flat(9).filter(k => k != null && k !== false && k !== '').map(k => (typeof k === 'object' ? k : fr(k))));
    return el;
  }
  const say = text => text.replace(/\{(\w+)\}/g, (_, k) => D.tokens[word][k]);
  const why = when => (when ? say(D.why[JSON.stringify(when)]) : '');
  const count = (n, one, many = `${one}s`) => `${n} ${n > 1 ? many : one}`;
  const gift = id => { const [kind, name] = D.gifts[id]; return { mount: `une monture : ${name}`, skin: `une tenue : ${name}`, unique: `${name}, s’il n’a encore trouvé personne` }[kind]; };
  const goods = ids => [...new Set(ids)].map(i => D.items[i] + (ids.filter(x => x === i).length > 1 ? ` × ${ids.filter(x => x === i).length}` : '')).join(', ');
  const world = (week = year.week) => E.worldAt(D, year.results, week);
  const chapter = week => D.chapters.find(c => c.weeks[0] <= week && week <= c.weeks[1]);
  const button = (label, onclick, look = 'go', more = {}) => h('button', { class: look, type: 'button', onclick, ...more }, label);
  const line = x => h('div', { class: x.speaker === 'narrator' ? 'say tale' : 'say' },
    x.speaker !== 'narrator' || x.when ? h('b', {}, x.speaker !== 'narrator' && D.npcs[x.speaker][0], x.when && h('small', { class: 'why' }, why(x.when))) : null, h('span', {}, say(x.text)));
  const others = lines => lines.length > 0 && h('details', {}, h('summary', {}, `${count(lines.length, 'réplique')} que d’autres entendent ici`), lines.map(line));

  /* L'année */
  const snapshot = () => ({ ...year, trail: [...year.trail] });
  function prepare(week) {
    if (week >= D.missionRules.opens_week && !year.boards[week]) year.boards = { ...year.boards, [week]: E.draw(D, D.seed, world(week), year.boards) };
  }
  function begin(voie) {
    year = { hero, state: E.newState(voie), week: 1, results: {}, votes: {}, boards: {}, trail: [], words: [], heard: new Set() };
    show('quests');
  }
  function show(next) { view = next; play = null; render(); top(); }
  /* Chaque pas garde l'année telle qu'elle était, sans la liste des pas : sinon tout serait contenu dans tout. */
  function record(title, { trail, ...before }, said) { year.trail = [...trail, { week: before.week, title, before, said }]; }
  function rewind(step) { year = { ...step.before, trail: year.trail.slice(0, year.trail.indexOf(step)) }; show('quests'); }
  const due = () => D.choices.find(c => c.closes === year.week && !(c.id in year.results));
  function settle(choice, outcome) { year.results = { ...year.results, [choice.id]: outcome }; }
  function turn() { year.week += 1; prepare(year.week); }
  function nextWeek() {
    if (due()) { play = { kind: 'vote', choice: due() }; render(); top(); } else if (year.week < D.weeks) { turn(); show('quests'); } else show('you');
  }

  /* Avance tout seul : chaque quête se joue selon la voie et le camp, avec des réponses variées. */
  function jump(target) {
    while (year.week < target) {
      for (let q; (q = E.available(D, year.state, world())[0]);) {
        const before = snapshot(), said = [], lean = year.state.lean;
        year.state = E.playQuest(q, year.state, world(), (_, step, options) => {
          const option = options.find(o => o.lean && o.lean === lean) || options[parseInt(E.sha256(`${year.state.voie}:${step.id}:${q.id}`).slice(0, 6), 16) % options.length];
          note(q, step, option, said);
          return option;
        });
        record(q.title, before, said);
      }
      const vote = due();
      if (vote) settle(vote, year.votes[vote.id] || vote.unready);
      turn();
    }
    show('quests');
  }
  function note(q, step, option, said) {
    said.push(option.label);
    const vote = D.choices.find(c => c.quest === q.id && c.step === step.id);
    if (vote) year.votes = { ...year.votes, [vote.id]: vote.votes[option.id] };
  }

  /* Une quête */
  function start(q) { play = { kind: 'quest', q, before: snapshot(), steps: [], said: [], end: null }; go(0); top(); }
  function go(from) {
    const w = world(), at = E.nextStep(play.q, year.state, w, from), seen = rows => E.here(rows, year.state, w);
    if (at) play.steps.push({ ...at, lines: seen(at.step.dialogue), options: seen(at.step.options), hidden: (at.step.dialogue || []).filter(x => !E.matches(x.when, year.state, w)) });
    else {
      const { q } = play, gained = E.rewards(q, year.state, w), paid = E.paid(q, year.state);
      year.state = E.finish(q, year.state, w);
      const after = E.journal(q, year.state, w);
      play.end = { gained, paid, after: after !== q.summary && after };
      record(q.title, play.before, play.said);
    }
    render();
    follow(play.steps.length > 1 || play.end);
  }
  /* La suite du texte prend le clavier, et l'écran la suit quand elle n'est pas en tête de page. */
  function follow(scroll) {
    const last = document.querySelector('.fresh');
    if (last) { last.focus({ preventScroll: true }); if (scroll) last.scrollIntoView({ block: 'start', behavior: calm() }); }
  }
  function pick(entry, option) {
    note(play.q, entry.step, option, play.said);
    year.state = E.choose(play.q, year.state, world(), option);
    entry.picked = option;
    entry.reply = E.here(option.reply, year.state, world());
    render();
    reveal();
  }
  const calm = () => (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth');
  const reveal = () => { const el = document.querySelector('.reply'); if (el) el.scrollIntoView({ block: 'center', behavior: calm() }); const b = $('bar').querySelector('button'); if (b) b.focus({ preventScroll: true }); };
  /* Revient au début du texte, sans faire remonter jusqu'à l'image quand on l'a déjà passée. */
  const top = () => { const y = document.querySelector('header').offsetHeight; if (scrollY > y) scrollTo(0, y); };

  function options(list, picked, onpick) {
    return list.map(o => h('button', { type: 'button', class: o === picked ? 'choice taken' : 'choice', disabled: Boolean(picked), onclick: () => onpick(o) }, say(o.label), o.when && h('small', {}, why(o.when))));
  }
  function questView() {
    const { q, steps, end } = play;
    return [h('h1', {}, q.title), h('p', { class: 'meta' }, [JOURNAL[q.journal], D.zones[q.zone], q.when && why(q.when)].filter(Boolean).join(', ')), h('p', { class: 'lead' }, say(q.summary)),
      steps.map((e, i) => h('section', { class: `step${i === steps.length - 1 && !end ? ' fresh' : ''}`, tabindex: -1 },
        h('h3', {}, say(e.step.objective) + (e.step.count > 1 ? ` (${e.step.count} fois)` : '')),
        h('p', { class: 'meta' }, [D.zones[e.step.zone], e.step.scene_moment, e.step.dungeon_id && `donjon : ${index(D.dungeons)[e.step.dungeon_id].title}`, e.step.risk_notice && 'zone dangereuse : tout ce que tu portes peut s’y perdre'].filter(Boolean).join(', ')),
        e.step.when && h('p', { class: 'note why' }, `Cette étape t’est propre : ${why(e.step.when)}`),
        e.lines.map(line), others(e.hidden), options(e.options, e.picked, o => pick(e, o)), e.reply && h('div', { class: 'reply' }, e.reply.map(line)))),
      end && h('section', { class: 'gain fresh', tabindex: -1 }, h('h3', {}, 'Quête terminée'),
        h('p', {}, !end.paid ? `${D.unpaid}.` : [q.gold && `${q.gold} or`, end.gained.length > 0 && goods(end.gained), q.special && gift(q.special)].filter(Boolean).join(', ') || 'Aucune récompense, et c’est voulu.'),
        end.after && h('p', {}, h('em', {}, `Ton journal se réécrit : ${say(end.after)}`)))];
  }

  /* La semaine */
  function weekView() {
    const w = world(), c = chapter(year.week), open = E.available(D, year.state, w), done = D.quests.filter(q => year.state.done.has(q.id));
    const events = D.events.filter(e => e.week === year.week).map(e => e.name), fresh = D.choices.find(x => x.closes === year.week - 1 && x.id in year.results);
    const outcome = fresh && fresh.outcomes.find(o => o.id === year.results[fresh.id]);
    const card = q => h('article', {}, h('h3', {}, q.title), h('p', { class: 'meta' }, `${JOURNAL[q.journal]}, ${D.zones[q.zone]}`, q.when && h('span', { class: 'why' }, `, ${why(q.when)}`)), h('p', {}, say(q.summary)), !E.paid(q, year.state) && h('p', { class: 'note' }, D.unpaid), button('Jouer', () => start(q), q.journal === 'main' ? 'go' : 'plain'));
    return [h('h1', {}, `Semaine ${year.week}`), h('p', { class: 'lead' }, `Chapitre ${c.number}, ${c.title}. ${say(c.question)}`), events.length > 0 && h('p', { class: 'meta' }, `En ville : ${events.join(', ')}`), !done.length && h('p', { class: 'tale' }, say(D.start.enter)),
      outcome && h('section', { class: 'gain' }, h('h3', {}, `Le serveur a choisi : ${say(outcome.name)}`), h('p', {}, say(outcome.change)), h('p', {}, `On y gagne : ${say(outcome.gain)}`), h('p', {}, `On y perd : ${say(outcome.loss)}`), h('p', {}, `Pour réparer : ${say(outcome.repair)}`)),
      open.length ? h('div', { class: 'list' }, ['main', 'side', 'exploration'].flatMap(j => open.filter(q => q.journal === j)).map(card)) : h('p', {}, 'Tout est joué pour cette semaine. Le tableau des missions, les ruines et les donjons restent ouverts.'),
      done.length > 0 && h('details', {}, h('summary', {}, `Ton journal, ${count(done.length, 'quête finie', 'quêtes finies')}`), [...done].reverse().map(q => h('div', { class: 'say' }, h('b', {}, q.title), h('span', {}, say(E.journal(q, year.state, w))))))];
  }
  function voteView() {
    const { choice } = play, mine = choice.outcomes.find(o => o.id === year.votes[choice.id]);
    return [h('h1', {}, choice.title), h('p', { class: 'lead' }, say(choice.question)),
      h('p', {}, mine ? `Ta voix allait vers « ${say(mine.name)} ». En jeu, tout le serveur vote. Ici, c’est toi qui dis ce qu’il a décidé.` : 'En jeu, tout le serveur vote. Ici, c’est toi qui dis ce qu’il a décidé.'),
      choice.outcomes.map(o => h('button', { class: 'choice', type: 'button', onclick: () => { settle(choice, o.id); if (year.week < D.weeks) turn(); show('quests'); } }, say(o.name), h('small', {}, say(o.change))))];
  }

  /* Les Titans */
  const COUNT = ['Aucune ville ne suit', 'Une ville suit', 'Deux villes suivent', 'Trois villes suivent', 'Quatre villes suivent'];
  const PLACES = [['mole', () => 'Au bout de la jetée d’Oréa'], ['hand', () => `Face à face, sur ${D.titanRules.terms.route}`], ['trace', () => 'À la même halte, sans jamais se voir']];
  const FACTS = [['custom', 'La coutume'], ['market', 'Le marché'], ['home', 'Y habiter'], ['ferry', 'La barque'], ['word', 'Son mot du serment'], ['secret', 'Ce qu’on a fini par comprendre']];
  const titans = index(D.titans), sheet = t => E.card(t, year.state.done, D.titanRules, world());
  const pair = c => c.titans.map(i => titans[i].name).join(' et ');
  const news = (c, at) => E.crossingScene(c, world(), [year.heard], at);
  function titanList() {
    const w = world(), ring = E.walkers(D.titans, w), route = D.titanRules.terms.route;
    const card = t => h('article', { class: 'postcard' }, Scene.portrait(t.id, year.week, w.outcomes), h('h3', {}, sheet(t).name), h('p', { class: 'meta' }, D.walks[E.walk(t, w).kind]), h('p', {}, say(E.walk(t, w).text)), button('Sa fiche', () => { play = { kind: 'titan', t }; render(); top(); }, 'plain', { 'aria-label': `La fiche de ${t.name}` }));
    const row = c => h('article', {}, h('h3', {}, pair(c)), h('p', {}, say(c.call)), h('div', { class: 'row' }, (c.meet === 'trace' ? c.titans : [null]).map(at => (news(c, at)
      ? button(at ? `Attendre avec ${titans[at].name}` : 'Écouter', () => listen(c, at), 'plain', { 'aria-label': `${pair(c)} : écouter${at ? ` à la halte, avec ${titans[at].name}` : ''}` }) : h('span', { class: 'note' }, at ? `Rien de neuf côté ${titans[at].name}` : 'Rien de neuf cette semaine')))));
    return [h('h1', {}, say('Les {titans}')), h('p', { class: 'lead' }, say(`${COUNT[ring.length]} ${route}, chacune sur le dos de son {titan}. Ce sont des zones sûres, ouvertes dès le premier jour : on y vend, on y achète, on peut y habiter.`)),
      h('div', { class: 'list' }, D.titans.filter(t => ring.includes(t.id)).map(card)),
      h('h2', {}, 'Quand deux villes se croisent'), year.week < D.titanRules.first_week ? h('p', {}, 'La première arrive devant Oréa la semaine prochaine.') : [h('p', { class: 'lead' }, 'Une passerelle s’ouvre quelques minutes, et il s’y passe quelque chose. Jamais deux fois la même scène.'),
        PLACES.map(([meet, label]) => [h('h3', { class: 'place' }, label()), h('div', { class: 'list tight' }, D.crossings.filter(c => c.meet === meet).map(row))])],
      h('h2', {}, `Celles qui ne suivent pas ${route}`), h('div', { class: 'list' }, D.titans.filter(t => !ring.includes(t.id) && sheet(t)).map(card))];
  }
  function titanView() {
    const { t } = play, c = sheet(t), at = E.walk(t, world());
    return [h('h1', {}, c.name), h('p', { class: 'meta' }, [D.walks[at.kind], c.people && `habitants : ${c.people}`].filter(Boolean).join(', ')), h('div', { class: 'big' }, Scene.portrait(t.id, year.week, world().outcomes)),
      h('p', { class: 'lead' }, say(at.text)), h('p', {}, say(c.far)), c.gait && h('p', {}, say(c.gait)),
      FACTS.filter(([k]) => c[k]).map(([k, label]) => h('section', { class: 'step' }, h('h3', {}, label), h('p', {}, k === 'word' ? `« ${say(c[k])} »` : say(c[k])))),
      !c.people && h('p', { class: 'note' }, 'La suite de cette fiche se remplit quand l’histoire t’y emmène.')];
  }
  function listen(c, at) { play = { kind: 'crossing', c, at, told: [] }; hear(); top(); }
  function hear() {
    const { c, at, told } = play, s = news(c, at);
    if (s) { year.heard = new Set([...year.heard, E.heardKey(c, s)]); told.push(s); }
    render();
    follow(told.length > 1);
  }
  function crossingView() {
    const { c, at, told } = play, honor = E.honor(c, world(), year.heard);
    return [h('h1', {}, pair(c)), h('p', { class: 'lead' }, say(c.call)), h('p', { class: 'meta' }, [c.stop && D.titanRules.terms[c.stop], at && `avec ${titans[at].name}`].filter(Boolean).join(', ')),
      told.map((s, i) => h('section', { class: `step${i === told.length - 1 ? ' fresh' : ''}`, tabindex: -1 }, i > 0 && h('h3', {}, 'Un tour plus tard'), s.when && h('p', { class: 'note why' }, why(s.when)), s.dialogue.map(line))),
      !news(c, at) && (honor ? h('section', { class: 'gain' }, h('h3', {}, 'Tu as suivi ces deux villes jusqu’au bout'), h('p', {}, 'On te donne un titre : ', h('b', {}, `« ${say(honor)} »`))) : h('p', { class: 'note' }, 'C’est tout pour cette semaine. En jeu, quand il n’y a rien de neuf, on se tait.'))];
  }

  /* Les missions */
  function missionList() {
    const board = year.boards[year.week], w = world();
    if (!board) return [h('h1', {}, 'Missions'), h('p', { class: 'lead' }, `Le tableau s’affiche à partir de la semaine ${D.missionRules.opens_week}.`)];
    const ids = Object.keys(board), paid = year.state.log.filter(e => e.week === year.week).length, slots = D.missionRules.slots.flatMap(s => Array(s.count).fill(s.name));
    return [h('h1', {}, 'Le tableau de la semaine'), h('p', { class: 'lead' }, `Sept missions, les mêmes pour tout le serveur. Les trois premières sont payées. ${paid ? `Tu en as fait ${paid}.` : ''}`),
      h('div', { class: 'list' }, ids.map((id, i) => {
        const m = missions[id], no = E.missionRefusal(m, year.state, year.week), back = E.played(year.state, id).length;
        return h('article', {}, h('h3', {}, m.title), h('p', { class: 'meta' }, `${slots[i]}, ${m.kind.toLowerCase()}, ${D.zones[m.zone]}`, back > 0 && !no && h('span', { class: 'why' }, ', on t’y connaît déjà')), h('p', {}, say(m.objective)),
          no ? h('p', { class: 'note' }, no) : button('Accepter', () => { play = { kind: 'mission', m, board, offer: E.offer(m, year.state, w), scene: E.scene(D, m, board, year.state) }; render(); top(); }, 'plain'));
      }))];
  }
  function missionView() {
    const { m, offer, scene, picked } = play, w = world();
    const answer = a => {
      play.before = snapshot(); play.picked = a;
      const gold = year.state.gold;
      year.state = E.finishMission(D, m, play.board, a.id, year.state, year.week);
      play.paid = year.state.gold - gold;
      record(m.title, play.before, [a.label]);
      render(); reveal();
    };
    return [h('h1', {}, m.title), h('p', { class: 'meta' }, `${m.kind}, ${D.zones[m.zone]}, ${m.party > 1 ? `à ${m.party === 2 ? 'deux' : 'quatre'}` : 'sans équipe'}`),
      h('section', { class: 'step' }, h('h3', {}, D.npcs[m.npc][0]), offer.map(line)),
      h('section', { class: 'step' }, h('h3', {}, say(m.objective) + (m.count > 1 ? ` (${m.count} fois)` : '')), scene !== m && h('p', { class: 'note why' }, 'Tu connais déjà cette mission : une rencontre remplace l’imprévu.'),
        h('div', { class: 'say tale' }, h('span', {}, say(scene.twist))), options(scene.answers, picked, answer),
        picked && h('div', { class: 'reply' }, E.here(picked.reply, year.state, w).map(line), E.here(m.done, year.state, w).map(line),
          h('p', { class: 'note' }, play.paid ? `${play.paid} or, ${goods(m.items)}` : 'Déjà trois missions payées cette semaine. Celle-ci était pour l’histoire.')))];
  }

  /* Les donjons */
  function dungeonList() {
    const w = world(), open = D.dungeons.filter(d => E.dungeonOpen(d, year.state, w));
    return [h('h1', {}, 'Donjons'), h('p', { class: 'lead' }, open.length ? `${open.length} sur ${D.dungeons.length} ouverts. Leur récit change avec les votes, avec tes choix et chaque semaine.` : 'Le premier s’ouvre avec l’histoire, au chapitre deux.'),
      h('div', { class: 'list' }, open.map(d => h('article', {}, h('h3', {}, d.title), h('p', { class: 'meta' }, `${D.zones[d.zone]} · ${say(d.subtitle)}`), h('p', {}, say(d.hook)), button('Y descendre', () => { play = { kind: 'dungeon', d, team: false }; if (!year.words.includes(d.id)) year.words = [...year.words, d.id]; render(); top(); }, 'plain')))),
      year.words.length > 0 && [h('h2', {}, 'Les mots trouvés au fond'), h('p', { class: 'lead' }, D.dungeons.filter(d => year.words.includes(d.id)).map(d => E.visit(d, year.state, w).secret.word).join(' · ')), h('p', { class: 'meta' }, `${year.words.length} sur ${D.dungeons.length}, une écriture d’enfant`)]];
  }
  function dungeonView() {
    const { d, team } = play, v = E.visit(d, year.state, world());
    return [h('h1', {}, d.title), h('p', { class: 'meta' }, `${D.zones[d.zone]} · ${say(d.subtitle)}`), h('p', { class: 'lead' }, say(team ? d.group : d.solo)),
      button(team ? 'Relire seul' : 'Relire en équipe', () => { play.team = !team; render(); }, 'plain'),
      v.rooms.map(r => h('section', { class: 'step' }, h('h3', {}, say(r.name)), h('p', { class: 'meta' }, say(r.play)), r.when && h('p', { class: 'note why' }, why(r.when)), r.lines.map(line), others(r.dialogue.filter(x => !r.lines.includes(x))),
        v.secret.room_id === r.id && h('div', { class: 'stele' }, say(v.secret.text), h('small', {}, `Le mot : « ${v.secret.word} »`)))),
      h('section', { class: 'step' }, h('h3', {}, say(v.boss.name)), h('p', { class: 'meta' }, `${say(v.boss.who)} ${say(v.boss.wants)}`), v.boss.quest_name && h('p', { class: 'note' }, `Dans la quête : ${say(v.boss.quest_name)}. Depuis, voici ce qui en est resté.`), v.boss.when && h('p', { class: 'note why' }, why(v.boss.when)), v.phases.map((lines, i) => [h('p', { class: 'note' }, ['À l’entrée', 'À la moitié du combat', 'À la fin'][i]), lines.map(line)])),
      h('section', { class: 'step' }, h('h3', {}, 'Cette semaine seulement'), h('p', {}, say(v.echo)))];
  }

  /* Les ruines */
  function ruinList() {
    const { state } = year, pages = E.notebook(D, state.ruins, state.done), full = pages.every(Boolean), zones = [...new Set(D.ruins.map(r => r.zone))];
    return [h('h1', {}, 'Le carnet des ruines'), h('p', { class: 'lead' }, full ? `Quarante jours, sans un trou. On te donne un titre : « ${D.ruinRules.honor} ».` : 'Trente-six ruines, quarante jours, et aucun ordre. Selon qui tient ta corde, tu y remarques des détails que les autres ne voient pas.'),
      h('div', { class: 'days' }, pages.map((text, i) => h('button', { type: 'button', class: text && 'read', disabled: !text, 'aria-label': `Jour ${i + 1}${text ? '' : ', page vide'}`, onclick: () => { play = { kind: 'page', text }; render(); top(); } }, i + 1))),
      zones.map(z => [h('h2', {}, D.zones[z]), h('div', { class: 'row' }, D.ruins.filter(r => r.zone === z).map(r => button(r.name, () => { year.state = { ...state, ruins: new Set([...state.ruins, r.id]) }; play = { kind: 'ruin', r }; render(); top(); }, state.ruins.has(r.id) ? 'plain why' : 'plain')))])];
  }
  function ruinView() {
    const { r } = play, x = E.explore(r, year.state);
    return [h('h1', {}, r.name), h('p', { class: 'meta' }, D.zones[r.zone]), h('div', { class: 'stele' }, say(x.stele), h('small', {}, r.by === 'clervie' ? 'Signé d’un demi-escargot, coquille à droite' : 'Signé d’un demi-escargot, coquille à gauche')),
      h('div', { class: 'say tale' }, h('b', {}, 'Au cœur de la ruine'), h('span', {}, say(x.heart))), x.sense.map(t => h('div', { class: 'say tale' }, h('b', { class: 'why' }, `Un détail appris avec ${called(guides, year.state.voie)}`), h('span', {}, say(t)))), line(x.told)];
  }

  /* Le bilan */
  function yearView() {
    const { state } = year, given = D.names.filter(n => state.flags.has(n.flag)).length, votes = D.choices.filter(c => c.id in year.results);
    const honors = [...D.crossings.map(c => E.honor(c, world(), year.heard)), E.notebook(D, state.ruins, state.done).every(Boolean) && D.ruinRules.honor].filter(Boolean);
    const pickOne = (id, label, value, rows, onchange) => h('div', {}, h('label', { for: id }, label), h('br'), h('select', { id, onchange: e => onchange(e.target.value) }, rows.map(([v, t]) => h('option', { value: v, selected: v === value }, t))));
    return [h('h1', {}, 'Ton année'), h('div', { class: 'facts' }, [[state.done.size, 'quêtes finies'], [state.log.length, 'missions rendues'], [state.ruins.size, 'ruines lues'], [year.heard.size, 'scènes de passerelle'], [state.gold, 'or gagné']].map(([n, t]) => h('div', {}, h('b', {}, n), h('span', {}, t)))),
      h('p', {}, year.hero && `${called(heroes, year.hero)}. `, `Ton camp : ${CAMPS[state.lean]}.`), h('div', { class: 'row' }, pickOne('voie', 'Qui tient ta corde', state.voie, guides.map(g => [g.id, g.name]), v => { year.state = { ...state, voie: v }; render(); }),
        pickOne('mot', 'Le mot employé', String(word), [['0', D.tokens[0].titan], ['1', D.tokens[1].titan]], v => { word = Number(v); render(); })),
      h('h2', {}, `${given} noms rendus sur treize`), h('ul', { class: 'lamps' }, D.names.map(n => h('li', { class: state.flags.has(n.flag) && 'lit' }, state.flags.has(n.flag) ? n.name : 'Quelqu’un'))),
      honors.length > 0 && [h('h2', {}, 'Tes titres'), honors.map(t => h('p', {}, `« ${say(t)} »`))],
      votes.length > 0 && [h('h2', {}, 'Ce que les villes ont décidé'), votes.map(c => h('p', {}, `${c.title} : ${say(c.outcomes.find(o => o.id === year.results[c.id]).name)}`))],
      year.trail.length > 0 && [h('h2', {}, 'Revenir en arrière'), h('ol', { class: 'trail', reversed: true }, [...year.trail].reverse().map(t => h('li', {}, h('span', { class: 'meta' }, `Semaine ${t.week}`), h('span', {}, t.title, t.said.length > 0 && h('small', { class: 'meta' }, ` ${t.said.map(say).join(', ')}`)), button('Rejouer', () => rewind(t), 'plain', { 'aria-label': `Rejouer à partir de ${t.title}` }))))],
      h('div', { class: 'row' }, button('Recommencer l’année', () => { hero = null; year = null; show('quests'); }, 'plain'))];
  }

  /* Le départ : qui l'on est, puis qui tient la corde. Ce sont les textes de l'écran du jeu. */
  function startView() {
    const cards = (rows, pick) => h('div', { class: rows.length === 5 ? 'cards five' : 'cards' }, rows.map(r => h('button', { type: 'button', style: `--c:${TINTS[r.id]}`, onclick: () => pick(r.id) }, h('b', {}, r.name), h('small', {}, r.at), h('em', {}, say(r.line)), r.story && h('span', {}, say(r.story)))));
    const choose = id => { hero = id; render(); top(); };
    if (hero) return [h('h1', {}, D.start.title), h('p', { class: 'lead' }, say(heroes.find(r => r.id === hero).past)), h('p', {}, say(D.start.hint)), cards(guides, begin), h('div', { class: 'row' }, button('Revenir aux cinq héros', () => choose(null), 'plain'))];
    return [h('h1', {}, 'Une année à Oréa'), h('p', { class: 'lead' }, 'Cinquante-deux semaines d’histoire, avec tes choix et leurs conséquences. D’abord, qui es-tu ?'), cards(heroes, choose),
      h('p', { class: 'meta' }, 'Lecteur du scénario d’AELYRA : tous les textes de l’année un, sans les combats. Rien n’est gardé quand la page se ferme, mais on peut avancer d’un coup jusqu’à n’importe quel chapitre.')];
  }

  const VIEWS = { quests: weekView, titans: titanList, missions: missionList, dungeons: dungeonList, ruins: ruinList, you: yearView };
  const PLAYS = { quest: questView, vote: voteView, titan: titanView, crossing: crossingView, mission: missionView, dungeon: dungeonView, ruin: ruinView, page: () => [h('h1', {}, 'Le carnet'), h('div', { class: 'stele' }, say(play.text))] };

  /* Boutons du bas : toujours la suite logique, au même endroit. */
  function actions() {
    if (!year) return [];
    if (play && play.kind === 'quest') {
      const last = play.steps.at(-1);
      if (play.end) return [button('Retour à la semaine', () => show('quests')), button('Rejouer autrement', () => { const { q } = play; year = { ...play.before }; start(q); }, 'plain')];
      return last.options.length && !last.picked ? [] : [button('Continuer', () => go(last.index + 1))];
    }
    if (play && play.kind === 'mission') return [button(play.picked ? 'Retour au tableau' : 'Pas cette fois', () => show('missions'), play.picked ? 'go' : 'plain')];
    if (play && play.kind === 'crossing' && news(play.c, play.at)) return [button('Attendre un tour', hear), button('Repartir', () => show('titans'), 'plain')];
    if (play) return play.kind === 'vote' ? [] : [button({ dungeon: 'Remonter', titan: 'Retour aux villes', crossing: 'Repartir' }[play.kind] || 'Retour au carnet', () => show(view))];
    if (view !== 'quests') return [];
    const later = [...D.chapters.map(c => [c.weeks[0], `Chapitre ${c.number}, ${c.title}`]), [D.weeks, 'La seconde fête des marées']].filter(([w]) => w > year.week);
    return [button(year.week === D.weeks ? 'Voir ton année' : 'Semaine suivante', nextWeek),
      later.length > 0 && h('select', { id: 'avancer', 'aria-label': 'Avancer d’un coup', onchange: e => jump(Number(e.target.value)) }, h('option', { value: '' }, 'Avancer jusqu’à…'), later.map(([w, t]) => h('option', { value: w }, t)))].filter(Boolean);
  }

  function render() {
    const week = year ? year.week : 1, votes = new Set(D.choices.map(c => c.closes));
    document.body.classList.toggle('start', !year);
    document.body.classList.toggle('reading', Boolean(play) && !['vote', 'crossing'].includes(play.kind));
    Scene.draw($('scene'), { week, chapter: chapter(week).number, outcomes: year ? world().outcomes : {}, wide: Boolean(year), meet: play && play.kind === 'crossing' ? { ...play.c, at: play.at } : null });
    $('ribbon').replaceChildren(...Array.from({ length: D.weeks }, (_, i) => h('i', { class: [votes.has(i + 1) && 'vote', year && i + 1 < week && 'past', year && i + 1 === week && 'now'].filter(Boolean).join(' ') || null })));
    $('tabs').hidden = !year;
    $('tabs').replaceChildren(...TABS.map(([id, label]) => h('button', { type: 'button', 'aria-current': view === id && 'page', onclick: () => show(id) }, label)));
    $('main').replaceChildren(...(!year ? startView() : play ? PLAYS[play.kind]() : VIEWS[view]()).flat(9).filter(Boolean));
    const next = actions();
    $('bar').replaceChildren(...next);
    $('bar').hidden = !next.length;
  }

  /* Une nouvelle version de la page ne fait pas perdre la lecture en cours. Chaque objet n'est écrit qu'une fois :
     d'un pas à l'autre, presque rien ne change. */
  function pack(root) {
    const seen = new Map(), rows = [];
    const put = v => {
      if (!v || typeof v !== 'object') return v;
      if (!seen.has(v)) {
        const i = rows.push(null) - 1;
        seen.set(v, i);
        rows[i] = v instanceof Set ? { set: [...v] } : Array.isArray(v) ? { list: v.map(put) } : { map: Object.fromEntries(Object.entries(v).map(([k, x]) => [k, put(x)])) };
      }
      return { at: seen.get(v) };
    };
    return { root: put(root), rows };
  }
  function unpack({ root, rows }) {
    const made = [], build = row => (row.set ? new Set(row.set) : row.list ? row.list.map(get) : Object.fromEntries(Object.entries(row.map).map(([k, x]) => [k, get(x)])));
    const get = v => (v && typeof v === 'object' ? made[v.at] || (made[v.at] = build(rows[v.at])) : v);
    return get(root);
  }
  const hot = window.claude && window.claude.hot;
  /* Si les textes ont trop changé pour reprendre la lecture, on recommence plutôt que d'afficher une page cassée. */
  function boot(saved) {
    if (saved && saved.year) try { year = unpack(saved.year); view = saved.view; word = saved.word; return render(); } catch { year = null; view = 'quests'; word = 0; }
    render();
  }
  if (hot && hot.snapshot) hot.snapshot(() => ({ year: year && pack(year), view, word }));
  if (hot && hot.ready) hot.ready(boot); else boot(hot && hot.data);
}
