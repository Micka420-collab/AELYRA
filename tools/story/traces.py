"""Traces de référence pour le portage en C++ des quêtes.

Une trace part d'un état et envoie des commandes. Chacune porte sa réponse : le
texte du refus après « ! », sinon l'empreinte de l'état et de ce que le joueur
voit alors. Les textes n'entrent pas dans l'empreinte : corriger une réplique ne
change rien, ajouter une réplique, une condition ou une quête demande --write.

    python -m tools.story.traces                          # vérifie
    python -m tools.story.traces --write                  # régénère après un changement voulu
    python -m tools.story.traces --show annee_yin 12      # état attendu après la commande 12
    python -m tools.story.traces --random 3000 --out f    # essai au hasard, à rejouer avec story_test
"""
import argparse
import json
import random
import tempfile
import zlib
from dataclasses import replace
from pathlib import Path

from .data import LEANS, ROOT, VOIES, WEEKS, StoryError, load_scripts, records, table
from .engine import CONDITIONS, CROWD, STORY_ONLY, TOGETHER, Progress, State, Story, World, matches, resolve_choice

FILE = ROOT / "tests" / "story" / "traces.json"
TOP = 60


# --- Forme commune aux deux moteurs. story_test.cpp écrit exactement les mêmes chaînes.

def write_state(state):
    active = (f"{q}:{p.step}:{p.count}" for q, p in state.active)
    return "|".join([state.voie, state.lean, str(state.level), str(state.gold), ",".join(sorted(state.flags)), ",".join(sorted(state.done)),
                     ",".join(active), ",".join(f"{k}={v}" for k, v in state.contributions), ",".join(state.items)])


def note(story, state, quest_id, world):
    """Rang du texte de journal choisi : 0 pour le résumé, puis chaque réécriture."""
    script = story.scripts[quest_id]
    return [script["summary"], *(n["text"] for n in script["summary_after"])].index(story.journal(state, quest_id, world))


def write_view(story, state, quest_id, world):
    if quest_id not in story.scripts:
        return ""
    shown = str(note(story, state, quest_id, world))
    if state.progress(quest_id) is None:
        return shown
    ids = [",".join(x["id"] for x in rows(state, quest_id, world)) for rows in (story.lines, story.options)]
    return "/".join([shown, story.step(state, quest_id)["id"], *ids])


def attempt(call, *args):
    """Résultat de l'appel et texte du refus, l'un des deux vaut None."""
    try:
        return call(*args), None
    except StoryError as error:
        return None, str(error)


def write_rows(story, state, world):
    """Le journal entier, tel que StoryBook::journal doit le rendre, écrit depuis les fonctions publiques."""
    out = []
    for quest_id, script in story.scripts.items():
        row, steps, progress = story.quests[quest_id], script["steps"], state.progress(quest_id)
        here, reached, reason = None, 0, story.refusal(state, quest_id, world) or ""
        if quest_id in state.done:
            status, reason, reached = "done", "", len(steps)
        elif progress:
            here = story.step(state, quest_id)
            reached = steps.index(here)
            wrong = attempt(story.report, state, quest_id, "", None, world)[1]
            status, reason = ("paused", wrong) if wrong.startswith("Quête en pause") else ("active", "")
        else:
            status = "refused" if reason else "open"
        goals, paid = [s["objective"] for s in steps], story.paid(state, quest_id)
        if not paid and status in ("active", "open"):
            reason = STORY_ONLY
        passed = [str(goals.index(s["objective"])) for s in steps[:reached] if not s["journal_hidden"] and not {"voie", "lean"} & set(s["when"] or ()) and matches(s["when"], state, world)]
        bonus = [i for v in script["reward_variants"] if not (status == "done" and "voie" in (v["when"] or ())) and matches(v["when"], state, world) for i in v["items"]]
        where = here or row
        out.append("/".join([quest_id, status, reason, str(note(story, state, quest_id, world)), ",".join(passed), here["id"] if here else "",
                             f'{progress.count}:{here["count"]}' if here else "0:0", where["zone_id"], where["npc_id"] or "", "1" if here and here["risk_notice"] else "0",
                             ",".join(row["reward_items"] * paid), str(row["reward_gold"] * paid), ",".join(bonus * paid)]))
    return "\n".join(out)


def run(story, state, world, command):
    """Applique une commande. Rend l'état, le monde et le texte du refus, ou None."""
    op, *args = command
    if op == "world":
        return state, World(week=args[0], outcomes=tuple(sorted(args[1].items()))), None
    if op == "level":
        return replace(state, level=args[0]), world, None
    if op == "journal":
        return state, world, None
    call = {"start": lambda q: story.start(state, q, world), "voie": lambda v: story.change_voie(state, v, world), "refresh": lambda: story.refresh(state, world),
            "report": lambda q, step, option, count, party: story.report(state, q, step, option or None, world, count, party)}[op]
    new, error = attempt(call, *args)
    return (state if error else new), world, error


def expected(story, state, world, command):
    """Texte complet dont la trace garde l'empreinte."""
    op, *args = command
    seen = write_rows(story, state, world) if op in ("world", "journal", "refresh") else write_view(story, state, args[0], world) if op in ("start", "report") else ""
    return write_state(state) + "\n" + seen


def digest(text):
    return f'{zlib.crc32(text.encode("utf-8")):08x}'


def dump_state(state):
    return {"voie": state.voie, "lean": state.lean, "level": state.level, "flags": sorted(state.flags), "done": sorted(state.done),
            "active": {q: [p.step, p.count] for q, p in state.active}, "contributions": dict(state.contributions), "items": list(state.items), "gold": state.gold}


def read_state(row):
    return State(voie=row["voie"], lean=row["lean"], level=row["level"], flags=frozenset(row["flags"]), done=frozenset(row["done"]),
                 active=tuple(sorted((q, Progress(*p)) for q, p in row["active"].items())), contributions=tuple(sorted(row["contributions"].items())),
                 items=tuple(row["items"]), gold=row["gold"])


class Recorder:
    """Joue et note tout. `seen` retient ce qui est couvert, d'une trace à l'autre."""

    def __init__(self, story, name, state, rng, seen):
        self.story, self.name, self.state, self.world, self.rng, self.seen = story, name, state, World(), rng, seen
        self.first, self.log, self.last = dump_state(state), [], None

    def do(self, *command):
        before = self.state
        self.state, self.world, error = run(self.story, self.state, self.world, command)
        self.log.append([*command, "!" + error if error else digest(expected(self.story, self.state, self.world, command))])
        if error:
            self.seen.add(("refus", error))
        elif command[0] == "report":
            self.last = command
            if command[3]:
                self.seen.add(("option", command[1], command[3]))
        for quest_id in self.state.done - before.done:
            self.seen.add(("quête", quest_id, self.state.voie))
        return error is None

    def active(self):
        return [q for q, _ in self.state.active]

    def report(self, quest_id, option="", step=None, count=None, party=None):
        """Annonce une action, avec le compteur et l'équipe que le serveur attend si rien d'autre n'est dit."""
        now, least = self.state.progress(quest_id), self.story.quests[quest_id]["group_min"]
        return self.do("report", quest_id, step or now.step, option, now.count if count is None else count, least if party is None else party)

    def advance(self, quest_id):
        """Valide l'étape courante, en préférant une option jamais prise. Tente d'abord une option cachée, ou une équipe trop petite."""
        if not matches(self.story.step(self.state, quest_id)["when"], self.state, self.world):
            self.report(quest_id)  # refusé : le monde a refermé l'étape depuis
            self.do("refresh")
            if quest_id not in self.active():
                return True
        for option in self.hidden(quest_id)[:1]:
            self.report(quest_id, option)
        if self.story.quests[quest_id]["group_min"] > 1 and self.story.step(self.state, quest_id)["kind"] in TOGETHER:
            self.report(quest_id, party=self.story.quests[quest_id]["group_min"] - 1)
        options = [o["id"] for o in self.story.options(self.state, quest_id, self.world)]
        fresh = [o for o in options if ("option", quest_id, o) not in self.seen]
        return self.report(quest_id, self.rng.choice(fresh or options) if options else "")

    def hidden(self, quest_id):
        """Options de l'étape courante que ce personnage ne voit pas."""
        shown = self.story.options(self.state, quest_id, self.world)
        return [o["id"] for o in self.story.step(self.state, quest_id)["options"] if o not in shown]

    def by_refusal(self):
        """Quêtes regroupées par raison de refus."""
        out = {}
        for quest_id in self.story.scripts:
            out.setdefault(self.story.refusal(self.state, quest_id, self.world) or "", []).append(quest_id)
        return [out[reason] for reason in sorted(out)]

    def finish(self, quest_id):
        while quest_id in self.active() and self.advance(quest_id):
            pass

    def blunder(self):
        """Une demande que le serveur doit refuser, ou qui n'a rien à faire là."""
        rng, ids = self.rng, list(self.story.scripts)
        kind = rng.randrange(7)
        if kind == 0 and self.last:
            return self.do(*self.last)
        if kind == 1:
            return self.do("start", "q_inconnue")
        if kind == 2:
            return self.do("report", rng.choice([*ids, "q_inconnue"]), "nulle_part", "", 0, 1)
        if kind == 3:
            return self.do("voie", "Administrateur")
        if kind in (4, 5) and self.state.active:
            quest_id = rng.choice(self.active())
            if kind == 4:
                return self.report(quest_id, step=rng.choice(self.story.scripts[quest_id]["steps"])["id"], count=rng.choice((None, 0, 1, 2)))
            return self.report(quest_id, rng.choice(self.hidden(quest_id) or ["option_absente"]))
        return self.do("start", rng.choice(rng.choice(self.by_refusal())))

    def trace(self):
        self.do("journal")
        return {"id": self.name, "state": self.first, "log": self.log, "end": write_state(self.state)}


def replay(story, trace, seen):
    """Rejoue une trace. Rend le premier écart, ou None."""
    rec = Recorder(story, trace["id"], read_state(trace["state"]), None, seen)
    for n, (*command, answer) in enumerate(trace["log"], 1):
        try:
            rec.do(*command)
        except (KeyError, StopIteration):  # l'état de départ nomme une étape que les données n'ont plus
            return f'{trace["id"]} n° {n} {command} : quête ou étape disparue'
        if rec.log[-1][-1] != answer:
            return f'{trace["id"]} n° {n} {command} : attendu {answer}, obtenu {rec.log[-1][-1]}'
    return None if write_state(rec.state) == trace["end"] else f'{trace["id"]} : état final {write_state(rec.state)}'


def show(story, trace, stop):
    """Texte complet dont la commande `stop` garde l'empreinte, pour comparer à ce qu'affiche story_test."""
    rec = Recorder(story, trace["id"], read_state(trace["state"]), None, set())
    for *command, _ in trace["log"][:stop]:
        rec.do(*command)
    return f"{rec.log[-1]}\n{expected(story, rec.state, rec.world, command)}"


def year(story, choices, voie, rng, seen):
    """Une année jouée semaine après semaine, plusieurs quêtes à la fois, avec des erreurs."""
    rec, outcomes = Recorder(story, f"annee_{voie.lower()}", State(voie=voie), rng, seen), {}
    needed = {}  # première semaine où une quête attend ce choix
    for script in story.scripts.values():
        for choice in script["requires_choice"]:
            needed[choice] = min(script["opens_week"], needed.get(choice, WEEKS))
    for week in range(1, WEEKS + 1):
        rec.do("world", week, dict(outcomes))
        if week % 13 == 0:  # au moins une demande pour chaque raison de refus du moment
            for group in rec.by_refusal():
                rec.do("start", rng.choice(group))
        late = [c for c in choices if needed.get(c) == week]
        if late:  # le serveur tranche en retard : les quêtes concernées restent fermées
            waiting = [q for q in story.scripts if "tranché" in (story.refusal(rec.state, q, rec.world) or "")]
            for quest_id in waiting[:1]:
                rec.do("start", quest_id)
            for choice in late:
                fresh = [o["id"] for o in choices[choice]["outcomes"] if ("issue", o["id"]) not in seen]
                outcomes[choice] = rng.choice(fresh or [o["id"] for o in choices[choice]["outcomes"]])
                seen.add(("issue", outcomes[choice]))
            rec.do("world", week, dict(outcomes))
        while True:
            ready = story.available(rec.state, rec.world)
            short = [q for q in story.scripts if "Niveau" in (story.refusal(rec.state, q, rec.world) or "")]
            if rng.random() < .04:
                rec.blunder()
            if ready and len(rec.active()) < 3:
                rec.do("start", rng.choice(ready))
            elif rec.active():
                rec.advance(rng.choice(rec.active()))
            elif short:
                rec.do("start", short[0])
                rec.do("level", min(story.quests[q]["min_level"] for q in short))
            else:
                break
    return rec.trace()


def markers(story):
    """Marqueurs que les données posent, dans un ordre stable."""
    return sorted({f for s in story.scripts.values() for source in (s, *(o for step in s["steps"] for o in step["options"])) for f in source["sets"]})


def wanted(story, quest_id, seen):
    """Ce qu'il reste à montrer pour cette quête : une voie qui ne l'a pas finie, ou une option jamais prise."""
    script = story.scripts[quest_id]
    allowed = (script["when"] or {}).get("voie") or VOIES
    voies = [v for v in VOIES if v in allowed and ("quête", quest_id, v) not in seen]
    options = [o for step in script["steps"] for o in step["options"] if ("option", quest_id, o["id"]) not in seen]
    return voies, options, allowed


def catch_up(story, choices, rng, seen, limit=60):
    """Reprises en fin d'année : chaque quête manquante, avec la voie, la conviction et l'issue qu'elle demande."""
    out = []
    for n in range(limit):
        left = {q: wanted(story, q, seen) for q in story.scripts}
        left = {q: w for q, w in left.items() if w[0] or w[1]}
        if not left:
            break
        voie = max(VOIES, key=lambda v: sum(v in w[0] for w in left.values()))
        lean = LEANS[n % len(LEANS)]
        world = World(outcomes=tuple(sorted((c, row["outcomes"][n % len(row["outcomes"])]["id"]) for c, row in choices.items())))
        flags = set(rng.sample(markers(story), 8))
        for option in (o for _, options, _ in left.values() for o in options):
            flags |= set((option["when"] or {}).get("flag", ())[:1])
        todo = [q for q, (voies, options, allowed) in left.items() if voie in allowed and (voie in voies or options)]
        done = {need for q in todo for need in story.quests[q]["requires"]} - set(todo)
        rec = Recorder(story, f"reprise_{n + 1}", State(voie=voie, lean=lean, level=TOP, flags=frozenset(flags), done=frozenset(done)), rng, seen)
        rec.do("world", WEEKS, dict(world.outcomes))
        for quest_id in todo:
            if story.refusal(rec.state, quest_id, rec.world) is None:
                rec.do("start", quest_id)
                rec.finish(quest_id)
        if len(rec.log) > 1:
            out.append(rec.trace())
    return out


def closings(story, choices, rng, seen):
    """Chaque bulletin déposé à temps, puis un vote qui se clôt sous les yeux de qui allait voter, une fois par issue."""
    out = []
    for quest_id, polls in story.polls.items():
        for choice in polls:
            ballot = next(s for s in story.scripts[quest_id]["steps"] if s["options"] and s["when"] == {"undecided": [choice]})
            known = {c: row["outcomes"][0]["id"] for c, row in choices.items() if c != choice}
            issues = [o["id"] for o in choices[choice]["outcomes"]]
            for n, option in enumerate([*(o["id"] for o in ballot["options"]), *[None] * len(issues)]):
                state = State(voie=VOIES[n % 3], level=TOP, done=frozenset(story.quests[quest_id]["requires"]))
                rec = Recorder(story, f"cloture_{quest_id}_{n + 1}", state, rng, seen)
                rec.do("world", story.scripts[quest_id]["opens_week"], dict(known))
                rec.do("start", quest_id)
                while rec.state.progress(quest_id).step != ballot["id"]:
                    rec.advance(quest_id)
                if option:
                    rec.report(quest_id, option)
                    rec.do("journal")
                rec.do("world", WEEKS, known | {choice: issues[n % len(issues)]})
                rec.finish(quest_id)
                out.append(rec.trace())
    return out


def detours(story, choices, rng, seen):
    """Changements de voie à chaque étape des quêtes qui en dépendent."""
    out = []
    for quest_id, script in story.scripts.items():
        whens = [script["when"], *(s["when"] for s in script["steps"])]
        if not any("voie" in (w or {}) for w in whens):
            continue
        for depart in (script["when"] or {}).get("voie") or VOIES:
            state = State(voie=depart, level=TOP, done=frozenset(story.quests[quest_id]["requires"]))
            rec = Recorder(story, f"detour_{quest_id}_{depart.lower()}", state, rng, seen)
            rec.do("world", WEEKS, {c: row["outcomes"][0]["id"] for c, row in choices.items()})
            rec.do("start", quest_id)
            for turn in range(len(script["steps"])):
                if quest_id not in rec.active():
                    break
                rec.do("voie", rng.choice([v for v in VOIES if v != rec.state.voie]))
                if quest_id in rec.active() and not rec.advance(quest_id):
                    rec.report(quest_id, step="nulle_part")  # la pause se dit avant l'erreur d'étape
                    rec.do("journal")
                    rec.do("voie", depart)
                    rec.advance(quest_id)
            rec.finish(quest_id)
            out.append(rec.trace())
    return out


def some(rng, pool, most):
    return rng.sample(pool, rng.randrange(min(most, len(pool)) + 1))


def chance(story, choices, name, rng, seen, commands=8):
    """État et monde au hasard, même incohérents, puis des commandes au hasard."""
    ids, active = list(story.scripts), {}
    for quest_id in some(rng, ids, 4):
        step = rng.choice(story.scripts[quest_id]["steps"])
        active[quest_id] = Progress(step["id"], rng.randrange(max(1, step["count"])))
    done = set(some(rng, ids, 11)) - (set(active) if rng.random() < .9 else set())
    for quest_id in rng.sample(ids, 4):
        done |= set(story.quests[quest_id]["requires"])
    world = {k: rng.randrange(-3, 9) for q in some(rng, ids, 6) for k in story.scripts[q]["world"]}
    state = State(voie=rng.choice(VOIES), lean=rng.choice(LEANS), level=rng.choice((1, 5, 12, TOP)), flags=frozenset(some(rng, markers(story), 11)),
                  done=frozenset(done), active=tuple(sorted(active.items())), contributions=tuple(sorted(world.items())),
                  items=tuple(story.quests[rng.choice(ids)]["reward_items"]), gold=rng.randrange(500))
    rec = Recorder(story, name, state, rng, seen)
    for n in range(commands):
        roll, ready = rng.random(), story.available(rec.state, rec.world)
        if n == 0 or roll < .06:
            decided = {c: rng.choice(choices[c]["outcomes"])["id"] for c in sorted(some(rng, list(choices), len(choices)))}
            rec.do("world", rng.choice((WEEKS, rng.randint(1, WEEKS))), decided)
        elif roll < .16:
            rec.do("voie", rng.choice(VOIES))
        elif roll < .3:
            rec.blunder()
        elif ready and (roll < .5 or not rec.state.active):
            rec.do("start", rng.choice(ready))
        elif rec.state.active:
            rec.advance(rng.choice(rec.active()))
    return rec.trace()


# Une issue porte le nom d'un autre choix : confondre les deux se voit.
TALE_CHOICES = {"c1": {"outcomes": [{"id": "a1"}, {"id": "c2"}]}, "c2": {"outcomes": [{"id": "b1"}, {"id": "b2"}]}}


def tale(rng, name, traces=10, commands=14):
    """Histoire miniature tirée au hasard. Elle combine ce que les vraies données évitent : variantes
    cumulées, dernière étape conditionnelle, choix répétés, conditions vides, conviction inconnue."""
    flags = ["f1", "f2", "f3", "f4"]
    issues = ("a1", "c2", "b1", "b2")
    pools = {"voie": VOIES, "lean": LEANS, "outcome": issues, "not_outcome": issues, "undecided": ("c1", "c2"), "flag": flags, "not_flag": flags}

    def when(odds):
        keys = rng.sample(CONDITIONS, rng.choice((0, 1, 1, 1, 1, 2)))
        return {"when": {k: rng.sample(pools[k], rng.choice((0, 1, 1, 2, 2))) for k in keys}} if rng.random() < odds else {}

    def option(n):
        return {"id": f"o{n}", "label": "x", **when(.4), "sets": some(rng, flags, 2), "lean": rng.choice((None, None, *LEANS, "inconnue")), "world": {"w1": rng.randrange(-2, 5)}, "reply": []}

    def step(n):
        extra = {"options": [option(k) for k in range(rng.randint(1, 3))]} if rng.random() < .3 else {}
        lines = [{"id": f"l{k}", "speaker": "x", "text": "x", **when(.6)} for k in range(rng.randrange(3))]
        return {"id": f"s{n}", "kind": rng.choice(("talk", "talk", *TOGETHER)), "zone_id": f"z{n}", "npc_id": rng.choice((None, "n1")), "objective": f"But {n}", "count": rng.choice((1, 1, 1, 2, 3)), **when(.4),
                "journal_hidden": rng.random() < .2, "risk_notice": rng.random() < .2, "dialogue": lines, **extra}
    quests, scripts = [], []
    for n in range(1, 8):
        quest_id = f"q{n}"
        quests.append({"id": quest_id, "title": "Le {titan}", "zone_id": "z0", "npc_id": "n0", "requires": some(rng, [q["id"] for q in quests], 1), "min_level": rng.choice((1, 1, 5)),
                       "group_min": rng.choice((1, 1, 3)), "kind": "talk", "objective": "x", "reward_items": some(rng, ["i1", "i2"], 2), "reward_gold": rng.randrange(9), "mandatory": False, "repeatable": False})
        scripts.append({"id": quest_id, "journal": "side", "chapter": "conte", "opens_week": rng.choice((1, 1, 26)), "summary": f"{n}.0", "fallback": "x", "failure": "x",
                        "summary_after": [{"text": f"{n}.{k}", **when(.8)} for k in range(1, 3)], **when(.3), "requires_choice": some(rng, ["c1", "c2"], 1) if rng.random() < .3 else [],
                        "world": {"w1": 1, "w2": -2}, "sets": some(rng, flags, 1), "reward_variants": [{"when": None, "items": [f"v{k}"], **when(.7)} for k in range(rng.randrange(4))],
                        "steps": [step(k) for k in range(1, rng.randint(2, 6))]})
    out = tale_files(quests, scripts)
    return {**out, "traces": [chance(tale_story(out), TALE_CHOICES, f"{name}_{n + 1}", rng, set(), commands) for n in range(traces)]}


def crossroads():
    """Cas précis que le hasard peut manquer. Un seul changement de voie finit trois quêtes d'un coup et ne remonte
    pas avant une condition vide. q3 est à la fois finie et en cours. q4 propose une conviction inconnue et une option cachée."""
    names = ("q1", "q2", "q3", "q4")
    quests = [{"id": q, "title": q, "zone_id": "z0", "npc_id": "n0", "requires": [], "min_level": 1, "group_min": 1, "kind": "talk", "objective": "x", "reward_items": [q],
               "reward_gold": 1, "mandatory": False, "repeatable": False} for q in names]
    base = {"journal": "side", "chapter": "conte", "opens_week": 1, "summary": "x", "fallback": "x", "failure": "x"}
    steps = [{"id": f"s{n}", "kind": "talk", "zone_id": "z0", "objective": f"But {n}", "when": when} for n, when in enumerate(({}, {"voie": ["Kwang"]}, {"voie": ["Kwang"]}), 1)]
    options = [{"id": i, "label": "x", "reply": [], **extra} for i, extra in (("o1", {"lean": "inconnue", "sets": ["f1"]}), ("o2", {"when": {"flag": ["f9"]}}), ("o3", {"lean": "unbound", "world": {"w1": 2}}))]
    scripts = [{"id": q, **base, "steps": steps} for q in names[:3]]
    scripts.append({"id": "q4", **base, "steps": [{**steps[0], "count": 2, "options": options}], "reward_variants": [{"when": None, "items": ["v1"]}, {"when": {}, "items": ["v2"]}]})
    out = tale_files(quests, scripts)
    rec = Recorder(tale_story(out), "carrefour", State(voie="Kwang", done=frozenset({"q3"}), active=(("q3", Progress("s1")),)), None, set())
    for quest_id in names[:3]:
        rec.do("start", quest_id)
        rec.report(quest_id)
    rec.report("q2")
    rec.do("voie", "Yin")
    rec.do("start", "q4")
    for option, count in (("o1", 0), ("o2", 0), ("o3", 1), ("o3", 0), ("o3", 0), ("o3", 1)):
        rec.do("report", "q4", "s1", option, count, 1)
    return {**out, "traces": [rec.trace()]}


def tale_files(quests, scripts):
    return {name: json.dumps({"schema_version": 1, "records": rows}, separators=(",", ":")) for name, rows in (("quests", quests), ("script", scripts))}


def tale_story(row):
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "conte.json").write_text(row["script"], encoding="utf-8")
        return Story(records(json.loads(row["quests"]), "quests"), load_scripts(folder))


def vote(choice, ballots, expected):
    result, error = attempt(resolve_choice, choice, [tuple(b) for b in ballots], expected)
    return "!" + error if error else result


def case(choice, rows, expected):
    return {"choice": choice["id"], "ballots": rows, "expected": expected, "expect": vote(choice, rows, expected)}


def ballots(choices, rng, count):
    out = []
    for n in range(count):
        choice = choices[list(choices)[n % len(choices)]]
        names, cap = [o["id"] for o in choice["options"]], choice["contribution_cap"]
        rows = [[f"p{i}", rng.choice([*names, None]), rng.choice((0, 1, 2, cap, cap + 95, choice["target_per_participant"]))] for i in range((0, 1, 2, 3, 5, 9, 2, 3)[n % 8])]
        if n % 8 == 7:
            rows.append(([rows[0][0], names[0], 1], ["x", "option_absente", 1], ["x", None, -1], ["X", "option_absente", -1], ["", None, 1], ["é", None, 1], ["x" * 65, None, 1])[n // 8 % 7])
        out.append(case(choice, rows, rng.choice((0, 1, 4, 5, len(rows), 4 * len(rows), 12, 40, 400))))
    for choice in choices.values():  # juste au seuil, puis un point en dessous ; et les deux bouts de la population
        cap, share = choice["contribution_cap"], choice["target_per_participant"] * choice["readiness_percent"]
        size = next(n for n in range(1, 101) if n * share % 100 == 0)
        for need in (size * share // 100, size * share // 100 - 1):
            rows = [[f"p{i}", choice["options"][0]["id"], max(0, min(cap, need - i * cap))] for i in range(size)]
            out.append(case(choice, rows, size * 100 // choice["turnout_percent"]))
        out += [case(choice, [["p0", choice["options"][0]["id"], cap]], expected) for expected in (CROWD, CROWD + 1, -1)]
    return out


def read_folder(files):
    """Lit des chapitres fictifs avec le vrai lecteur. Rend le texte du refus."""
    with tempfile.TemporaryDirectory() as folder:
        for name, text in files.items():
            (Path(folder) / f"{name}.json").write_text(text, encoding="utf-8")
        return attempt(load_scripts, folder)[1]


def broken():
    """Données invalides et refus attendus. Le premier cas est valide et sert de témoin."""
    step = {"id": "s1", "kind": "talk", "zone_id": "z", "objective": "Parler"}
    script = {"id": "q_a", "journal": "main", "chapter": "ch1", "opens_week": 1, "summary": "Résumé", "fallback": "Recours", "failure": "Aucun échec", "steps": [step]}

    def chapter(*records, version=1):
        return json.dumps({"schema_version": version, "records": records}, ensure_ascii=False)

    def without(row, key):
        return {k: v for k, v in row.items() if k != key}
    cases = [{"ch1": chapter(script)}, {"ch1": chapter(script, version=2)}, {"ch1": chapter(script, script)}, {"ch2": chapter(script)},
             {"ch1": chapter(script), "ch2": chapter(script)}, {"ch1": chapter({**script, "sumary": "", "annee": 1})}]
    cases += [{"ch1": chapter(without(script, k))} for k in script if k not in ("id", "chapter")]
    cases += [{"ch1": chapter({**script, "steps": [without(step, k)]})} for k in step if k != "id"]
    line, option = {"id": "l1", "speaker": "n", "text": "Oui."}, {"id": "o1", "label": "Oui", "reply": []}
    inner = [{"dialog": []}, {"dialogue": [line, {**line, "id": "l2", "txt": ""}]}, {"dialogue": [without(line, "speaker")]}, {"dialogue": [{"speaker": "n"}]},
             {"options": [{**option, "whn": None}]}, {"options": [without(option, "reply")]}, {"options": [{**option, "reply": [without(line, "text")]}]}]
    cases += [{"ch1": chapter({**script, "steps": [{**step, **extra}]})} for extra in inner]
    cases += [{"ch1": chapter({**script, **extra})} for extra in ({"reward_variants": [{"items": []}]}, {"summary_after": [{"when": None}]}, {"summary_after": [{"text": "", "id": "n1"}]})]
    cases += [{"ch1": chapter({**without(script, "failure"), "steps": [without(step, "kind")]})}]
    return [{"files": files, "error": read_folder(files) or ""} for files in cases]


def record(story, choices, seed=1):
    rng, seen = random.Random(seed), set()
    traces = [year(story, choices, voie, rng, seen) for voie in VOIES]
    traces += closings(story, choices, rng, seen)
    traces += catch_up(story, choices, rng, seen)
    traces += detours(story, choices, rng, seen)
    traces += [chance(story, choices, f"hasard_{n + 1}", rng, seen) for n in range(20)]
    return {"traces": traces, "tales": [crossroads(), *(tale(rng, f"conte_{n + 1}") for n in range(4))], "votes": ballots(choices, rng, 40), "broken": broken()}, seen


def gaps(story, seen):
    """Quêtes qu'une voie ne finit dans aucune trace, ou dont une option n'est jamais prise."""
    return [f"{q} : jamais montrée en entier" for q in story.scripts if any(wanted(story, q, seen)[:2])]


def verify(story, choices, data):
    """Liste des écarts, vide si le moteur rend encore les mêmes réponses."""
    seen = set()
    bad = [gap for t in data["traces"] if (gap := replay(story, t, seen))] or gaps(story, seen)
    bad += [gap for row in data["tales"] for t in row["traces"] if (gap := replay(tale_story(row), t, set()))]
    bad += [f'vote {n} : {v["choice"]}' for n, v in enumerate(data["votes"], 1) if vote(choices[v["choice"]], v["ballots"], v["expected"]) != v["expect"]]
    return bad + [f'données {n} : {b["error"]}' for n, b in enumerate(data["broken"]) if (read_folder(b["files"]) or "") != b["error"]]


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace('{"id":', '\n{"id":') + "\n", encoding="utf-8")
    print("Traces écrites :", path.name, path.stat().st_size, "octets,", sum(len(t["log"]) for source in (data, *data["tales"]) for t in source["traces"]), "commandes")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--show", nargs=2, metavar=("TRACE", "COMMANDE"))
    p.add_argument("--random", type=int, metavar="ETATS")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    story, choices = Story.load(), table("server_choices")
    if a.random:
        rng, seen = random.Random(a.seed), set()
        rows = [chance(story, choices, f"hasard_{n + 1}", rng, seen) for n in range(a.random)]
        tales = [tale(rng, f"conte_{n + 1}") for n in range(a.random // 10)]
        return save(a.out or p.error("--random demande --out"), {"traces": rows, "tales": tales, "votes": ballots(choices, rng, a.random), "broken": broken()})
    if a.write:
        data, seen = record(story, choices)
        if missing := gaps(story, seen):
            raise SystemExit("\n".join(missing))
        return save(a.out or FILE, data)
    data = json.loads(FILE.read_text(encoding="utf-8"))
    if a.show:
        found = [show(tale_story(source) if "script" in source else story, t, int(a.show[1])) for source in (data, *data["tales"]) for t in source["traces"] if t["id"] == a.show[0]]
        return print(*found or p.error("trace inconnue : " + a.show[0]))
    if bad := verify(story, choices, data):
        raise SystemExit("\n".join([*bad[:10], f"{len(bad)} écart(s). Après un changement voulu : python -m tools.story.traces --write"]))
    print(f'OK : {len(data["traces"])} traces, {len(data["tales"])} histoires miniatures, {len(data["votes"])} votes et {len(data["broken"])} fichiers rejoués à l\'identique.')


if __name__ == "__main__":
    main()
