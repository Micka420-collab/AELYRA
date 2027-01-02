"""Parcours automatique de l'histoire.

Deux méthodes se complètent. `explore_quest` joue une quête dans toutes les
situations qu'elle peut rencontrer : voie, conviction, issues du serveur et choix
faits ailleurs. `play_year` déroule les 52 semaines pour un profil de joueur.
"""
from dataclasses import replace
from itertools import product
from math import prod

from .data import LEANS, VOIES, WEEKS, StoryError
from .engine import CONDITIONS, State, World, matches

MAX_LEVEL = 60
MAX_SITUATIONS = 100_000


def check(ok, message):
    if not ok:
        raise StoryError(message)


def week_of(day):
    """Semaine d'un jour de l'année. La cinquante-deuxième garde le ou les jours qui restent."""
    check(type(day) is int and 1 <= day <= 366, "Jour hors de l'année")
    return min(WEEKS, (day - 1) // 7 + 1)


def closing_weeks(choices, events):
    """Semaine où chaque choix du serveur est tranché."""
    return {c: week_of(events[row["event_id"]]["end_day"]) for c, row in choices.items()}


def world_at(results, closing, week):
    """Ce que le serveur sait une semaine donnée : une issue n'est connue qu'une fois son événement fini."""
    return World(week=week, outcomes=tuple(sorted((c, results[c]) for c, end in closing.items() if c in results and end < week)))


def structural(script):
    """Conditions qui changent le déroulé, par opposition à une simple réplique."""
    yield script["when"]
    for step in script["steps"]:
        yield step["when"]
        for option in step["options"]:
            yield option["when"]
    for variant in script["reward_variants"]:
        yield variant["when"]


class Graph:
    """Qui dépend de qui, et ce qui a pu se passer avant chaque quête.

    Un « axe » est une chose qui varie d'un joueur à l'autre : la voie, la
    conviction, l'issue d'un choix du serveur, ou une décision prise dans une quête.
    """

    def __init__(self, story, choices):
        self.story, self.choices = story, choices
        self.choice_of = {o["id"]: c for c, row in choices.items() for o in row["outcomes"]}
        self.before, self.decisions, self.axis_of, self.born = {}, {}, {}, {}
        for quest_id, script in story.scripts.items():
            self._ancestors(quest_id, ())
            for step in script["steps"]:
                values = tuple(dict.fromkeys(frozenset(o["sets"]) for o in step["options"]))
                self._decision(quest_id, step["id"], values, bool(step["when"]))
            self._decision(quest_id, "", (frozenset(script["sets"]),), False)
            # Une quête réservée à une issue pose des marques qui n'existent pas dans les autres histoires du serveur.
            if need := (script["when"] or {}).get("outcome"):
                for flag in {f for f, owner in self.axis_of.items() if owner[0] == quest_id}:
                    self.born[flag] = self.choice_of.get(need[0]), frozenset(need)

    def _ancestors(self, quest_id, path):
        check(quest_id not in path, f"{quest_id} : les prérequis tournent en rond")
        if quest_id not in self.before:
            found = set()
            for need in self.story.quests[quest_id]["requires"]:
                check(need in self.story.scripts, f"{quest_id} : prérequis sans script, {need}")
                found |= {need} | self._ancestors(need, (*path, quest_id))
            self.before[quest_id] = found
        return self.before[quest_id]

    def _decision(self, quest_id, step_id, values, optional):
        if not any(values):
            return
        self.decisions[quest_id, step_id] = values if not optional else (frozenset(), *values)
        for flag in set().union(*values):
            check(flag not in self.axis_of, f"{flag} : marqueur posé à deux endroits")
            self.axis_of[flag] = quest_id, step_id

    def decided(self, quest_id):
        """Choix du serveur forcément tranchés quand la quête commence."""
        chain = self.before[quest_id] | {quest_id}
        return sorted({c for q in chain for c in self.story.scripts[q]["requires_choice"]})

    def week(self, quest_id):
        return self.story.scripts[quest_id]["opens_week"]

    def coherent(self, flags, told):
        """Faux si une marque n'a pas pu naître. `told` : choix vers issue, ou None pour un choix encore ouvert."""
        return all(told[c] in need for c, need in (self.born[f] for f in flags if f in self.born) if c in told)

    def reads(self, quest_id, whens):
        """Axes lus par ces conditions. Refuse ce qui n'a pas pu se passer avant la quête.

        Seule la quête qui porte un bulletin parle de son vote tant qu'il est ouvert : il peut se clore pendant qu'elle se joue.
        """
        axes, own, settled = set(), self.story.polls[quest_id], self.decided(quest_id)
        for when in whens:
            for key, values in (when or {}).items():
                if key in ("voie", "lean"):
                    axes.add(key)
                elif key == "undecided":
                    check(set(values) <= set(own), f"{quest_id} : une quête ne parle pas d'un choix encore ouvert")
                    axes.update(values)
                elif key in ("outcome", "not_outcome"):
                    for outcome in values:
                        check(outcome in self.choice_of, f"{quest_id} : issue inconnue, {outcome}")
                        check(self.choice_of[outcome] in (*settled, *own), f"{quest_id} : lit une issue avant le choix du serveur")
                        axes.add(self.choice_of[outcome])
                else:
                    for flag in values:
                        check(flag in self.axis_of, f"{quest_id} : marqueur jamais posé, {flag}")
                        owner = self.axis_of[flag][0]
                        if owner != quest_id:
                            check(quest_id not in self.before[owner] and self.week(owner) <= self.week(quest_id),
                                  f"{quest_id} : lit {flag}, posé seulement plus tard")
                            axes.add(self.axis_of[flag])
                            if flag in self.born and self.born[flag][0] in settled:
                                axes.add(self.born[flag][0])
        return axes

    def values(self, quest_id, axis):
        """Toutes les valeurs qu'un axe peut avoir quand la quête commence."""
        if axis == "voie":
            return VOIES
        if axis == "lean":
            return LEANS
        if axis in self.choices:
            return tuple(o["id"] for o in self.choices[axis]["outcomes"]) + (None,) * (axis in self.story.polls[quest_id])
        known = self.decisions[axis]
        return known if axis[0] in self.before[quest_id] else tuple(dict.fromkeys((frozenset(), *known)))

    def places(self, quest_id, axes, voie=VOIES[0], lean="none", flags=frozenset(), outcomes=()):
        """État et monde de chaque situation possible. Les axes absents gardent la valeur fournie."""
        names = sorted(axes, key=str)
        domains = [self.values(quest_id, n) for n in names]
        check(prod(map(len, domains)) <= MAX_SITUATIONS, f"{quest_id} : trop de situations à vérifier")
        known, done = {c: self.choices[c]["outcomes"][0]["id"] for c in self.decided(quest_id)} | dict(outcomes), frozenset(self.before[quest_id])
        for values in product(*domains):
            now = dict(zip(names, values))
            told, marks = known | {k: v for k, v in now.items() if k in self.choices}, flags.union(*(v for k, v in now.items() if isinstance(k, tuple)))
            if self.coherent(marks, told):
                yield (State(voie=now.get("voie", voie), lean=now.get("lean", lean), level=MAX_LEVEL, flags=marks, done=done),
                       World(outcomes=tuple(sorted((c, o) for c, o in told.items() if o))))

    def closings(self, quest_id, world):
        """Le même monde, une fois clos un vote que la quête porte encore."""
        for choice in self.story.polls[quest_id]:
            if not world.decided(choice):
                for outcome in self.choices[choice]["outcomes"]:
                    yield replace(world, outcomes=tuple(sorted((*world.outcomes, (choice, outcome["id"])))))


def explore_quest(graph, quest_id):
    """Joue tous les chemins d'une quête, y compris ceux où son vote se clôt en route. Rend le nombre de fins."""
    story, script, party = graph.story, graph.story.scripts[quest_id], graph.story.quests[quest_id]["group_min"]
    shape = graph.reads(quest_id, structural(script))
    if any(o["lean"] for s in script["steps"] for o in s["options"]):
        shape.add("lean")
    reached, seen_variants, endings = {}, set(), 0
    for state, world in graph.places(quest_id, shape):
        if not matches(script["when"], state, world):
            continue
        stack, golds, sizes = [(story.start(state, quest_id, world), world)], set(), set()
        while stack:
            current, world = stack.pop()
            if quest_id in current.done:
                endings += 1
                golds.add(current.gold)
                sizes.add(len(current.items))
                fitting = [i for i, v in enumerate(script["reward_variants"]) if matches(v["when"], current, world)]
                check(not script["reward_variants"] or len(fitting) == 1,
                      f"{quest_id} : {len(fitting)} variantes de récompense au lieu d'une")
                seen_variants.update(fitting)
                continue
            stack += [(story.refresh(current, after), after) for after in graph.closings(quest_id, world)]
            step = story.step(current, quest_id)
            reached.setdefault((step["id"], None), set()).add((current.voie, current.lean, current.flags, world.outcomes))
            if step["options"]:
                offered = story.options(current, quest_id, world)
                check(len(offered) >= 2, f'{quest_id}.{step["id"]} : moins de deux options')
                for option in offered:
                    after = story.report(current, quest_id, step["id"], option["id"], world)
                    reached.setdefault((step["id"], option["id"]), set()).add(
                        (after.voie, after.lean, after.flags, world.outcomes))
                    stack.append((after, world))
            else:
                for count in range(step["count"]):
                    current = story.report(current, quest_id, step["id"], None, world, count, party)
                stack.append((current, world))
        check(len(golds) == 1, f"{quest_id} : l'or dépend du choix")
        check(len(sizes) == 1, f"{quest_id} : le nombre d'objets dépend du choix")
    check(endings, f"{quest_id} : aucune situation ne permet de la terminer")
    check(len(seen_variants) == len(script["reward_variants"]), f"{quest_id} : variante de récompense inatteignable")
    for step in script["steps"]:
        where = f'{quest_id}.{step["id"]}'
        check((step["id"], None) in reached, f"{where} : étape inatteignable")
        check_lines(graph, quest_id, where, step["dialogue"], reached[step["id"], None], shape)
        for option in step["options"]:
            check((step["id"], option["id"]) in reached, f'{where}.{option["id"]} : option inatteignable')
            check_lines(graph, quest_id, f'{where}.{option["id"]}', option["reply"], reached[step["id"], option["id"]], shape)
    return endings


def check_lines(graph, quest_id, where, lines, reached, shape):
    """Chaque réplique doit pouvoir être entendue, et personne ne doit tomber sur un silence."""
    def scenes(whens):
        free = graph.reads(quest_id, whens) - shape
        for voie, lean, flags, outcomes in reached:
            yield from graph.places(quest_id, free, voie, lean, flags, outcomes)

    for line in lines:
        if line["when"]:
            check(any(matches(line["when"], *scene) for scene in scenes([line["when"]])),
                  f'{where}.{line["id"]} : réplique inatteignable')
    if lines and all(x["when"] for x in lines):
        def silent(some):
            return next((scene for scene in scenes([x["when"] for x in some])
                         if not any(matches(x["when"], *scene) for x in some)), None)

        # Des répliques qui lisent les mêmes axes et couvrent tous les cas suffisent à le prouver.
        # Sans elles, il faut croiser tous les axes de l'étape, ce qui coûte leur produit.
        groups = {}
        for line in lines:
            groups.setdefault(frozenset(graph.reads(quest_id, [line["when"]])), []).append(line)
        if all(silent(group) for group in groups.values()) and (scene := silent(lines)):
            state, world = scene
            raise StoryError(f"{where} : aucune réplique pour {state.voie}, {state.lean}, {sorted(state.flags)}, {world.outcomes}")


def revisits(graph, closing, where, opens_week, sure, whens):
    """Situations d'un contenu que l'on rejoue : tout ce qui a pu se décider depuis, ou pas encore.

    Une quête se joue une fois, à son heure. Un donjon ou une mission revient toute l'année : chaque
    axe garde donc la valeur « pas encore », sauf s'il est tranché avant l'ouverture. `sure` liste
    les quêtes forcément finies avant d'entrer.
    """
    axes = {}
    for key, value in {(k, v) for when in whens for k, found in (when or {}).items() for v in found}:
        check(key in CONDITIONS, f"{where} : condition mal formée, {key}")
        if key in ("voie", "lean"):
            axes[key] = VOIES if key == "voie" else LEANS
            check(value in axes[key], f"{where} : {key} inconnue, {value}")
        elif key in ("outcome", "not_outcome", "undecided"):
            choice = value if key == "undecided" else graph.choice_of.get(value)
            check(choice in graph.choices, f"{where} : choix ou issue inconnue, {value}")
            late = closing[choice] >= opens_week
            check(key != "undecided" or late, f"{where} : {value} est toujours tranché à cette date")
            axes[choice] = tuple(o["id"] for o in graph.choices[choice]["outcomes"]) + (None,) * late
        else:
            check(value in graph.axis_of, f"{where} : marqueur jamais posé, {value}")
            axis = graph.axis_of[value]
            known = graph.decisions[axis]
            axes[axis] = known if axis[0] in sure else tuple(dict.fromkeys((frozenset(), *known)))
    names = sorted(axes, key=str)
    check(prod(len(axes[n]) for n in names) <= MAX_SITUATIONS, f"{where} : trop de situations à vérifier")
    for values in product(*(axes[n] for n in names)):
        now = dict(zip(names, values))
        flags = frozenset().union(*(v for k, v in now.items() if isinstance(k, tuple)))
        if graph.coherent(flags, {c: now[c] for c in graph.choices if c in now}):
            yield (State(voie=now.get("voie", VOIES[0]), lean=now.get("lean", "none"), level=MAX_LEVEL, flags=flags),
                   World(outcomes=tuple((c, now[c]) for c in graph.choices if now.get(c))))


def check_replayed(places, where, when, lines):
    """Comme `check_lines`, pour un contenu rejouable. `places` rend les situations d'une liste de conditions."""
    check(lines, f"{where} : aucun texte")
    waiting = {x["id"] for x in lines}
    check(len(waiting) == len(lines), f"{where} : réplique en double")
    for state, world in places([when, *(x["when"] for x in lines)]):
        if matches(when, state, world):
            said = {x["id"] for x in lines if matches(x["when"], state, world)}
            check(said, f"{where} : aucune réplique pour {state.voie}, {state.lean}, {sorted(state.flags)}, {world.outcomes}")
            waiting -= said
    check(not waiting, f"{where} : réplique inatteignable, {sorted(waiting)}")


def play_quest(story, state, quest_id, world, pick):
    """Joue une quête d'une traite, avec une équipe complète. `pick` choisit parmi les options offertes."""
    state, party = story.start(state, quest_id, world), story.quests[quest_id]["group_min"]
    while quest_id not in state.done:
        step = story.step(state, quest_id)
        option = pick(quest_id, step, story.options(state, quest_id, world)) if step["options"] else None
        state = story.report(state, quest_id, step["id"], option, world, state.progress(quest_id).count, party)
    return state


def play_year(graph, events, voie, pick, results, optional=True, arrives=1):
    """Déroule l'année. `results` donne l'issue de chaque choix du serveur, `arrives` la semaine où la personne découvre le jeu.

    Rend l'état final et la liste des quêtes jouées chaque semaine.
    """
    story = graph.story
    closing = closing_weeks(graph.choices, events)
    waiting = [q for q in story.scripts if optional or story.quests[q]["mandatory"]]
    state, diary = State(voie=voie, level=MAX_LEVEL), []
    for week in range(arrives, WEEKS + 1):
        world, played = world_at(results, closing, week), []
        while quest_id := next((q for q in waiting if story.refusal(state, q, world) is None), None):
            state = play_quest(story, state, quest_id, world, pick)
            waiting.remove(quest_id)
            played.append(quest_id)
        diary.append(played)
    return state, diary
