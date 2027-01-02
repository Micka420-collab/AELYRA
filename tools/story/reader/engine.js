'use strict';
/* Règles du lecteur : les mêmes que le moteur de référence en Python (engine, missions, dungeons, ruins, titans).
   tests/story/test_page.py rejoue des années entières des deux côtés et compare chaque réplique.
   Tout est en mémoire. Chaque fonction rend un nouvel état et laisse l'ancien intact : on peut donc revenir en arrière. */
const Engine = (() => {
  const some = (set, list) => (list || []).some(x => set.has(x));
  const plus = (set, list) => new Set([...set, ...(list || [])]);

  function matches(when, state, world) {
    if (!when) return true;
    if (when.voie && !when.voie.includes(state.voie)) return false;
    if (when.lean && !when.lean.includes(state.lean)) return false;
    const known = Object.values(world.outcomes);
    if (when.outcome && !known.some(o => when.outcome.includes(o))) return false;
    if (when.not_outcome && known.some(o => when.not_outcome.includes(o))) return false;
    if (when.undecided && when.undecided.some(c => c in world.outcomes)) return false;
    if (when.flag && !some(state.flags, when.flag)) return false;
    return !some(state.flags, when.not_flag);
  }
  const here = (rows, state, world) => (rows || []).filter(r => matches(r.when, state, world));
  /* Ce qui vaut cette semaine pour tout le serveur, quelle que soit la personne. */
  const ANYONE = { voie: 'Kwang', lean: 'none', flags: new Set() };
  const now = (rows, world) => rows.filter(r => r.weeks[0] <= world.week && world.week <= r.weeks[1] && matches(r.when, ANYONE, world));

  const newState = voie => ({ voie, lean: 'none', flags: new Set(), done: new Set(), items: [], gold: 0, world: {}, log: [], ruins: new Set() });

  /* Une issue n'est connue qu'une fois son événement fini. */
  function worldAt(data, results, week) {
    const outcomes = {};
    for (const c of data.choices) if (c.id in results && c.closes < week) outcomes[c.id] = results[c.id];
    return { week, outcomes };
  }

  /* Quêtes */
  function isOpen(q, state, world) {
    return !state.done.has(q.id) && (q.requires || []).every(r => state.done.has(r)) && q.week <= world.week
      && (q.requires_choice || []).every(c => c in world.outcomes) && matches(q.when, state, world);
  }
  const available = (data, state, world) => data.quests.filter(q => isOpen(q, state, world));

  function add(world, delta) {
    const out = { ...world };
    for (const [k, v] of Object.entries(delta || {})) out[k] = (out[k] || 0) + v;
    return out;
  }
  /* Première étape qui te concerne à partir de `from`, ou null quand la quête est finie. */
  function nextStep(q, state, world, from = 0) {
    for (let i = from; i < q.steps.length; i++) if (matches(q.steps[i].when, state, world)) return { index: i, step: q.steps[i] };
    return null;
  }
  /* Parmi les quêtes qui s'excluent, la première finie paie. Les autres se jouent, après un changement de camp, pour leur histoire. */
  const paid = (q, state) => !some(state.done, q.rivals);
  /* Une fois le vote clos, la quête qui portait le bulletin raconte ce que la ville a décidé, et ne pèse plus sur rien. */
  const chronicle = (q, world) => (q.polls || []).some(c => c in world.outcomes);
  const share = (q, state, world, delta) => add(state.world, paid(q, state) && !chronicle(q, world) ? delta : {});
  const choose = (q, state, world, option) => ({ ...state, flags: plus(state.flags, option.sets), lean: option.lean || state.lean, world: share(q, state, world, option.world) });

  function rewards(q, state, world) {
    return paid(q, state) ? [...(q.items || []), ...here(q.variants, state, world).flatMap(v => v.items)] : [];
  }
  function finish(q, state, world) {
    return { ...state, gold: state.gold + (paid(q, state) ? q.gold || 0 : 0), items: [...state.items, ...rewards(q, state, world)],
      done: plus(state.done, [q.id]), flags: plus(state.flags, q.sets), world: share(q, state, world, q.world) };
  }
  function journal(q, state, world) {
    const note = state.done.has(q.id) && (q.after || []).find(n => matches(n.when, state, world));
    return note ? note.text : q.summary;
  }
  /* Joue une quête d'une traite. `pick` choisit parmi les options visibles, `see` reçoit chaque étape. */
  function playQuest(q, state, world, pick, see) {
    for (let at = nextStep(q, state, world); at; at = nextStep(q, state, world, at.index + 1)) {
      const options = here(at.step.options, state, world);
      const option = options.length ? pick(q, at.step, options) : null;
      if (see) see(at.step, here(at.step.dialogue, state, world), options, option);
      if (option) state = choose(q, state, world, option);
    }
    return finish(q, state, world);
  }

  /* Missions : mêmes tableaux passés, même semaine, même graine, même tableau. */
  const LAST = 52;

  function draw(data, seed, world, past) {
    const { missions, meetings, missionRules: rules } = data, seen = {};
    for (const week of Object.keys(past).map(Number).sort((a, b) => a - b))
      for (const pair of Object.entries(past[week])) for (const id of pair) seen[id] = week;
    const turn = new Map();
    const order = m => turn.get(m) || turn.set(m, [seen[m.id] || 0, sha256(`${seed}:${world.week}:${m.id}`)]).get(m);
    const less = (a, b) => { for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] < b[i] ? -1 : 1; return 0; };
    const rested = now(missions, world).filter(m => world.week - (m.id in seen ? seen[m.id] : -LAST) >= rules.rest_weeks);
    const spare = now(meetings, world).sort((a, b) => less(order(a), order(b)));
    const open = m => m.level <= rules.newcomer_level && !m.after, board = {};
    /* Une ville vidée par un vote n'a plus ni marché, ni noce, ni file d'attente. */
    const over = Object.values(world.outcomes), empty = data.choices.flatMap(c => c.outcomes).filter(o => over.includes(o.id)).flatMap(o => o.empties || []);
    const fits = (r, zone) => empty.includes(zone) ? r.places.includes('deserted') : r.places.some(p => p !== 'deserted' && rules.places[p].includes(zone));
    const byId = Object.fromEntries(missions.map(m => [m.id, m]));
    for (const slot of rules.slots) for (let n = 0; n < slot.count; n++) {
      let pool = rested.filter(m => m.party === slot.party && !(m.id in board));
      const fit = pool.filter(m => slot.newcomers === null || slot.newcomers === open(m));
      if (fit.length) pool = fit;
      const busy = Object.keys(board).flatMap(i => [byId[i].zone, byId[i].npc]);
      const count = x => busy.filter(b => b === x).length;
      const key = m => [count(m.zone) + count(m.npc), ...order(m)];
      const mission = pool.reduce((best, m) => !best || less(key(m), key(best)) < 0 ? m : best, null);
      const used = Object.values(board);
      const meeting = spare.find(r => !used.includes(r.id) && fits(r, mission.zone));
      board[mission.id] = meeting.id;
    }
    return board;
  }

  const played = (state, id) => state.log.filter(e => e.mission === id);
  function missionRefusal(m, state, week) {
    if (state.log.some(e => e.mission === m.id && e.week === week)) return 'Déjà rendue cette semaine';
    if (m.after && !state.done.has(m.after)) return 'Tu ne connais pas encore cette personne ou cet endroit';
    return null;
  }
  /* Au deuxième passage, la personne commence par donner des nouvelles. */
  function offer(m, state, world) {
    const past = played(state, m.id);
    const news = past.length === 1 ? m.answers.filter(a => a.id === past[0].answer).flatMap(a => a.again) : [];
    return here([...news, ...m.offer], state, world);
  }
  const scene = (data, m, board, state) => played(state, m.id).length ? data.meetings.find(r => r.id === board[m.id]) : m;
  function finishMission(data, m, board, answer, state, week) {
    const rules = data.missionRules, paid = state.log.filter(e => e.week === week).length < rules.paid_per_week;
    return { ...state, gold: state.gold + (paid ? rules.gold[m.party] : 0), items: paid ? [...state.items, ...m.items] : state.items,
      log: [...state.log, { week, mission: m.id, scene: scene(data, m, board, state).id, answer }] };
  }

  /* Donjons et ruines */
  const dungeonOpen = (d, state, world) => world.week >= d.week && d.quests.some(q => state.done.has(q));
  function visit(d, state, world) {
    const [boss] = here(d.bosses, state, world), [secret] = here(d.secrets, state, world);
    return { rooms: here(d.rooms, state, world).map(r => ({ ...r, lines: here(r.dialogue, state, world) })), boss, secret,
      phases: ['enter', 'half', 'end'].map(p => here(boss[p], state, world)), echo: d.echoes[(world.week - d.week) % d.echoes.length] };
  }
  const explore = (r, state) => ({ stele: r.stele, heart: r.heart, told: r.told[0], sense: here(r.sense, state, { outcomes: {} }).map(x => x.text) });
  function notebook(data, found, done) {
    const { days, quest, last } = data.ruinRules, pages = Array(days).fill(null);
    for (const r of data.ruins) if (r.day && found.has(r.id)) pages[r.day - 1] = r.stele;
    if (done.has(quest)) last.forEach((text, i) => { pages[days - last.length + i] = text; });
    return pages;
  }

  /* Titans : une fiche se remplit, une ville avance, et deux villes ne se redisent jamais la même chose. */
  const AFTER_VISIT = ['people', 'custom', 'market', 'home', 'ferry'];
  function card(titan, done, rules, world) {
    if (titan.seen && !done.has(titan.seen)) return null;
    const known = ['name', 'far', 'gait', ...(done.has(titan.visit) ? AFTER_VISIT : []), ...(done.has(rules.word_quest) ? ['word'] : []), ...(done.has(titan.unveil) ? ['secret'] : [])];
    const today = { ...titan, ...walk(titan, world) };
    return Object.fromEntries(known.filter(k => today[k]).map(k => [k, today[k]]));
  }
  const walk = (titan, world) => now(titan.walk, world)[0];
  const walkers = (titans, world) => titans.filter(t => walk(t, world).kind === 'ring').map(t => t.id);
  const heardKey = (crossing, scene) => `${crossing.id}.${scene.id}`;
  const openScenes = (crossing, world, at) => now(crossing.scenes, world).filter(s => !at || !s.at || s.at === at);
  /* Première scène qu'une personne présente n'a pas entendue, ou null. `heard` : un ensemble de clés par personne. */
  const crossingScene = (crossing, world, heard, at) => openScenes(crossing, world, at).find(s => heard.some(h => !h.has(heardKey(crossing, s)))) || null;
  const honor = (crossing, world, heard) => (world.week >= Math.max(...crossing.scenes.map(s => s.weeks[0])) && !crossingScene(crossing, world, [heard]) ? crossing.honor : null);

  /* SHA-256 synchrone (FIPS 180-4) : `crypto.subtle` est asynchrone et absent d'une page ouverte depuis le disque. */
  const primes = [];
  for (let n = 2; primes.length < 64; n++) if (primes.every(p => n % p)) primes.push(n);
  const frac = x => ((x - Math.floor(x)) * 0x100000000) >>> 0;
  const K = primes.map(p => frac(Math.cbrt(p))), H0 = primes.slice(0, 8).map(p => frac(Math.sqrt(p)));
  const rot = (x, n) => (x >>> n) | (x << (32 - n));
  function sha256(text) {
    const bytes = new TextEncoder().encode(text), size = ((bytes.length + 8) >> 6) + 1, words = new Uint32Array(size * 16);
    bytes.forEach((b, i) => { words[i >> 2] |= b << (24 - (i % 4) * 8); });
    words[bytes.length >> 2] |= 0x80 << (24 - (bytes.length % 4) * 8);
    words[words.length - 1] = bytes.length * 8;
    const hash = Uint32Array.from(H0), w = new Uint32Array(64);
    for (let block = 0; block < words.length; block += 16) {
      for (let i = 0; i < 64; i++) {
        if (i < 16) { w[i] = words[block + i]; continue; }
        const a = w[i - 15], b = w[i - 2];
        w[i] = w[i - 16] + (rot(a, 7) ^ rot(a, 18) ^ (a >>> 3)) + w[i - 7] + (rot(b, 17) ^ rot(b, 19) ^ (b >>> 10));
      }
      let [a, b, c, d, e, f, g, h] = hash;
      for (let i = 0; i < 64; i++) {
        const t1 = h + (rot(e, 6) ^ rot(e, 11) ^ rot(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i];
        const t2 = (rot(a, 2) ^ rot(a, 13) ^ rot(a, 22)) + ((a & b) ^ (a & c) ^ (b & c));
        [h, g, f, e, d, c, b, a] = [g, f, e, (d + t1) >>> 0, c, b, a, (t1 + t2) >>> 0];
      }
      [a, b, c, d, e, f, g, h].forEach((x, i) => { hash[i] += x; });
    }
    return [...hash].map(x => x.toString(16).padStart(8, '0')).join('');
  }

  return { matches, here, newState, worldAt, available, chronicle, nextStep, choose, paid, rewards, finish, journal, playQuest, draw, played,
    missionRefusal, offer, scene, finishMission, dungeonOpen, visit, explore, notebook, card, walk, walkers, heardKey, crossingScene, honor, sha256 };
})();
if (typeof module !== 'undefined') module.exports = Engine;
