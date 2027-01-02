'use strict';
/* Rejoue des années avec le moteur du lecteur. Lancé par test_page.py, qui compare chaque ligne au moteur de référence. */
const E = require('../../tools/story/reader/engine.js');
const { data, runs } = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const ids = rows => rows.map(x => x.id).join(',');

function year({ voie, results, picks, seed, finds, late }) {
  const out = [], boards = {}, found = new Set(), heard = [new Set(), new Set()], next = () => picks.shift();
  let state = E.newState(voie);
  const status = () => `${state.gold} ${state.items.length} ${state.lean} ${[...state.flags].sort()} ${JSON.stringify(Object.entries(state.world).sort())}`;
  /* Qui est en retard ne prend la quête d'un vote qu'une fois la ville décidée. */
  const ready = world => E.available(data, state, world).filter(q => !(late && q.polls) || E.chronicle(q, world));
  for (let week = 1; week <= data.weeks; week++) {
    const world = E.worldAt(data, results, week);
    for (let quest; (quest = ready(world)[0]);) {
      state = E.playQuest(quest, state, world, (q, step, options) => options[next() % options.length],
        (step, lines, options, option) => out.push(`${week} ${quest.id} ${step.id} ${ids(lines)} ${ids(options)} ${option ? option.id : ''}`));
      out.push(`${status()} ${E.journal(quest, state, world)}`);
    }
    if (week >= data.missionRules.opens_week) {
      const board = boards[week] = E.draw(data, seed, world, boards);
      out.push(JSON.stringify(board));
      for (const id of Object.keys(board)) {
        const m = data.missions.find(x => x.id === id), refused = Boolean(E.missionRefusal(m, state, week));
        out.push(`${id} ${refused}`);
        if (refused || next() % 3 === 0) continue;
        const scene = E.scene(data, m, board, state), answer = scene.answers[next() % 2];
        out.push(`${ids(E.offer(m, state, world))} ${scene.id} ${ids(E.here(answer.reply, state, world))} ${ids(E.here(m.done, state, world))}`);
        state = E.finishMission(data, m, board, answer.id, state, week);
      }
      out.push(status());
    }
    for (const d of data.dungeons) {
      if (!E.dungeonOpen(d, state, world)) continue;
      const v = E.visit(d, state, world);
      out.push(`${d.id} ${v.echo} ${v.rooms.map(r => `${r.id}:${ids(r.lines)}`)} ${v.boss.id} ${v.phases.map(ids)} ${v.secret.word}`);
    }
    for (const id of finds[week - 1]) {
      found.add(id);
      out.push(E.explore(data.ruins.find(r => r.id === id), state).sense.join('|'));
    }
    out.push(E.notebook(data, found, state.done).map(p => (p ? 1 : 0)).join(''));
    out.push(E.walkers(data.titans, world).join(' '));
    for (const t of data.titans) out.push(`${t.id} ${JSON.stringify(E.card(t, state.done, data.titanRules, world))} ${E.walk(t, world).text}`);
    for (const c of data.crossings) {
      for (const at of c.meet === 'trace' ? c.titans : [null]) {
        const told = E.crossingScene(c, world, heard, at);
        out.push(`${c.id} ${at || ''} ${told ? told.id : ''}`);
        const who = told ? next() % 4 : 0;
        heard.forEach((h, i) => { if (who >> i & 1) h.add(E.heardKey(c, told)); });
      }
      out.push(heard.map(h => E.honor(c, world, h) || '').join('|'));
    }
  }
  return out;
}
process.stdout.write(JSON.stringify(runs.map(year)));
