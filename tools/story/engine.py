"""Moteur de référence des quêtes, en mémoire uniquement.

Il sert de spécification exécutable pour le futur serveur et de banc d'essai pour
les textes. Il n'écrit rien sur disque et n'est pas branché à Unreal. Chaque
fonction reçoit un état et en rend un nouveau : l'état d'origine reste intact,
même quand une commande est refusée.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from types import MappingProxyType

from .data import LEANS, VOIES, WEEKS, StoryError, load_scripts, table

CONDITIONS = ("voie", "lean", "outcome", "not_outcome", "undecided", "flag", "not_flag")
# Étapes qu'une quête à plusieurs refuse à une équipe trop petite. On parle et on fouille à son rythme.
TOGETHER = ("fight", "dungeon", "defend")
# Un compte s'écrit d'une seule façon : deux écritures du même nom ne font jamais deux voix.
ACCOUNT = re.compile(r"[a-z0-9_-]{1,64}")
CROWD = 1_000_000_000  # au-delà, le nombre d'habitants est une erreur et non une foule
STORY_ONLY = "Pour l'histoire seulement : une quête jumelle a déjà payé"  # raison d'une ligne du journal sans récompense


@dataclass(frozen=True)
class World:
    """Ce que le serveur sait : la semaine en cours et les choix déjà tranchés."""
    week: int = WEEKS
    outcomes: tuple = ()  # paires (choix, issue)

    def __post_init__(self):
        if type(self.week) is not int or not 1 <= self.week <= WEEKS:
            raise StoryError("Semaine invalide")
        if len(dict(self.outcomes)) != len(self.outcomes):
            raise StoryError("Un choix du serveur a deux issues")

    def decided(self, choice_id):
        return choice_id in dict(self.outcomes)


@dataclass(frozen=True)
class Progress:
    step: str
    count: int = 0


@dataclass(frozen=True)
class State:
    """État d'un personnage. Les tuples sont triés, donc deux états égaux se comparent."""
    voie: str
    level: int = 1
    lean: str = "none"
    flags: frozenset = frozenset()
    done: frozenset = frozenset()
    active: tuple = ()
    contributions: tuple = ()
    items: tuple = ()
    gold: int = 0

    def __post_init__(self):
        if self.voie not in VOIES or self.lean not in LEANS:
            raise StoryError("Voie ou conviction inconnue")
        if type(self.level) is not int or self.level < 1:
            raise StoryError("Niveau invalide")

    def progress(self, quest_id):
        return dict(self.active).get(quest_id)


def matches(when, state, world=World()):
    """Toutes les clés doivent passer. Dans une clé, une seule valeur suffit, sauf `not_flag` (aucun marqueur
    présent), `not_outcome` (aucune de ces issues connue) et `undecided` (aucun choix encore tranché)."""
    if not when:
        return True
    unknown = set(when) - set(CONDITIONS)
    if unknown:
        raise StoryError(f"Condition inconnue : {sorted(unknown)}")
    if "voie" in when and state.voie not in when["voie"]:
        return False
    if "lean" in when and state.lean not in when["lean"]:
        return False
    known = {o for _, o in world.outcomes}
    if "outcome" in when and not known & set(when["outcome"]):
        return False
    if known & set(when.get("not_outcome", ())):
        return False
    if any(world.decided(c) for c in when.get("undecided", ())):
        return False
    if "flag" in when and not state.flags & set(when["flag"]):
        return False
    return not state.flags & set(when.get("not_flag", ()))


def exclusive(scripts):
    """Quêtes réservées qui s'excluent, regroupées par semaine et par sorte de réserve : une voie, un camp ou une issue."""
    groups = {}
    for quest_id, script in scripts.items():
        if script["when"]:
            groups.setdefault((script["opens_week"], *sorted(script["when"])), []).append(quest_id)
    return groups


class Story:
    def __init__(self, quests, scripts):
        self.quests = MappingProxyType(dict(quests))
        self.scripts = MappingProxyType(dict(scripts))
        self.rivals = MappingProxyType({q: frozenset(ids) - {q} for ids in exclusive(scripts).values() for q in ids})
        # Choix du serveur dont une étape porte le bulletin : elle ne s'ouvre que tant qu'il n'est pas tranché.
        self.polls = MappingProxyType({q: tuple(c for s in script["steps"] for c in (s["when"] or {}).get("undecided", ())) for q, script in scripts.items()})

    @classmethod
    def load(cls):
        return cls(table("quests"), load_scripts())

    def available(self, state, world=World()):
        return [q for q in self.scripts if self.refusal(state, q, world) is None]

    def refusal(self, state, quest_id, world=World()):
        """Raison du refus, ou None si la quête peut commencer."""
        if quest_id not in self.scripts or quest_id not in self.quests:
            return "Quête inconnue"
        row, script = self.quests[quest_id], self.scripts[quest_id]
        if quest_id in state.done:
            return "Quête déjà terminée"
        if state.progress(quest_id):
            return "Quête déjà commencée"
        if not set(row["requires"]) <= state.done:
            return "Étape précédente manquante"
        if state.level < row["min_level"]:
            return "Niveau insuffisant"
        if script["opens_week"] > world.week:
            return "Quête pas encore ouverte"
        if not all(world.decided(c) for c in script["requires_choice"]):
            return "Le serveur n'a pas encore tranché"
        if not matches(script["when"], state, world):
            return "Cette quête suit un autre choix"
        return None

    def start(self, state, quest_id, world=World()):
        reason = self.refusal(state, quest_id, world)
        if reason:
            raise StoryError(reason)
        return self._goto(state, quest_id, 0, world)

    def step(self, state, quest_id):
        progress = state.progress(quest_id)
        if progress is None:
            raise StoryError("Quête non commencée")
        return next(s for s in self.scripts[quest_id]["steps"] if s["id"] == progress.step)

    def lines(self, state, quest_id, world=World()):
        return [x for x in self.step(state, quest_id)["dialogue"] if matches(x["when"], state, world)]

    def options(self, state, quest_id, world=World()):
        return [o for o in self.step(state, quest_id)["options"] if matches(o["when"], state, world)]

    def journal(self, state, quest_id, world=World()):
        """Texte du journal. Une quête finie peut se réécrire selon ce qui s'est passé depuis."""
        script = self.scripts[quest_id]
        if quest_id in state.done:
            for note in script["summary_after"]:
                if matches(note["when"], state, world):
                    return note["text"]
        return script["summary"]

    def paid(self, state, quest_id):
        """Parmi les quêtes qui s'excluent, la première finie paie. Les autres se jouent, après un changement de voie ou de camp, pour leur histoire."""
        return not self.rivals.get(quest_id, frozenset()) & state.done

    def chronicle(self, quest_id, world):
        """Vrai quand la quête portait un bulletin et que le vote est clos : elle raconte alors ce que la ville a décidé, et ne pèse plus sur rien."""
        return any(world.decided(c) for c in self.polls[quest_id])

    def _share(self, state, quest_id, world, delta):
        """Ce que la quête ajoute aux compteurs de la ville."""
        return _add(state.contributions, delta if self.paid(state, quest_id) and not self.chronicle(quest_id, world) else {})

    def report(self, state, quest_id, step_id, option_id=None, world=World(), count=0, party=1):
        """Valide une unité de progression sur l'étape courante.

        L'appelant nomme l'étape et le compteur qu'il a sous les yeux. Un message rejoué ou en retard vise une
        action déjà comptée et se fait refuser, sans double récompense. `party` est le nombre de personnes que
        le serveur a vues agir ensemble : il ne vient jamais de la demande d'un joueur.
        """
        step, progress = self.step(state, quest_id), state.progress(quest_id)
        voies = (self.scripts[quest_id]["when"] or {}).get("voie")
        if voies and state.voie not in voies:
            raise StoryError("Quête en pause : elle appartient à une autre voie")
        if step["id"] != step_id:
            raise StoryError("Étape déjà franchie ou pas encore atteinte")
        if not matches(step["when"], state, world):
            raise StoryError("Étape refermée : le monde a changé")
        if type(count) is not int or count != progress.count:
            raise StoryError("Action déjà comptée ou pas encore attendue")
        if step["kind"] in TOGETHER and (type(party) is not int or party < self.quests[quest_id]["group_min"]):
            raise StoryError("Équipe trop petite")
        if step["options"]:
            option = next((o for o in self.options(state, quest_id, world) if o["id"] == option_id), None)
            if option is None:
                raise StoryError("Choix indisponible")
            state = replace(state, flags=state.flags | set(option["sets"]),
                            lean=option["lean"] or state.lean,
                            contributions=self._share(state, quest_id, world, option["world"]))
        elif option_id is not None:
            raise StoryError("Cette étape n'attend aucun choix")
        if progress.count + 1 < step["count"]:
            state = self._put(state, quest_id, Progress(step_id, progress.count + 1))
        else:
            steps = self.scripts[quest_id]["steps"]
            state = self._goto(state, quest_id, steps.index(step) + 1, world)
        return self.refresh(state, world)

    def change_voie(self, state, voie, world=World()):
        return self.refresh(replace(state, voie=voie), world)

    def refresh(self, state, world=World()):
        """Remet sur une étape ouverte chaque quête en cours dont l'étape vient de se refermer.

        Le serveur l'appelle quand la semaine avance ou qu'un choix est tranché. Une voie, un camp ou une marque
        qui change passe déjà par ici. On repart du début de la suite d'étapes qui posent la même sorte de
        condition : qui passe de Yin à Kwang joue les étapes de Kwang depuis la première. Sans cette règle, un
        joueur resterait bloqué sur une étape qu'il ne voit plus.
        """
        while (closed := self._closed(state, world)) is not None:
            state = self._goto(state, *closed, world)
        return state

    def _closed(self, state, world):
        """Première quête arrêtée sur une étape fermée, et le rang d'où repartir."""
        for quest_id, progress in state.active:
            steps = self.scripts[quest_id]["steps"]
            index = next(i for i, s in enumerate(steps) if s["id"] == progress.step)
            if not matches(steps[index]["when"], state, world):
                while index and set(steps[index - 1]["when"] or ()) == set(steps[index]["when"]):
                    index -= 1
                return quest_id, index
        return None

    def _goto(self, state, quest_id, index, world):
        for step in self.scripts[quest_id]["steps"][index:]:
            if matches(step["when"], state, world):
                return self._put(state, quest_id, Progress(step["id"]))
        return self._finish(state, quest_id, world)

    @staticmethod
    def _put(state, quest_id, progress):
        active = dict(state.active)
        active[quest_id] = progress
        return replace(state, active=tuple(sorted(active.items(), key=lambda kv: kv[0])))

    def _finish(self, state, quest_id, world):
        row, script = self.quests[quest_id], self.scripts[quest_id]
        paid, rewards = self.paid(state, quest_id), list(row["reward_items"])
        for variant in script["reward_variants"]:
            if matches(variant["when"], state, world):
                rewards += variant["items"]
        active = dict(state.active)
        active.pop(quest_id, None)
        return replace(state, active=tuple(sorted(active.items(), key=lambda kv: kv[0])),
                       done=state.done | {quest_id}, flags=state.flags | set(script["sets"]),
                       gold=state.gold + row["reward_gold"] * paid, items=state.items + tuple(rewards) * paid,
                       contributions=self._share(state, quest_id, world, script["world"]))


def _add(world, delta):
    out = dict(world)
    for key, value in delta.items():
        out[key] = out.get(key, 0) + value
    return tuple(sorted(out.items()))


def resolve_choice(choice, ballots, expected):
    """Tranche un choix de serveur. Fonction pure : mêmes bulletins, même résultat, quel que soit leur ordre.

    `ballots` contient des triplets (compte, option ou None, préparation), et `expected` le nombre de comptes
    actifs relevé à l'ouverture du vote. Un compte vaut une voix. Sa préparation est plafonnée et ne sert qu'à
    savoir si la ville était prête, jamais à peser plus lourd dans le vote. L'objectif vient de `expected` et non
    des bulletins : un bulletin de plus ne rend jamais la ville moins prête, et un compte qui n'a rien préparé
    ne change rien.
    """
    if type(expected) is not int or not 0 <= expected <= CROWD:
        raise StoryError("Population invalide")
    known = {o["id"]: o for o in choice["options"]}
    votes, prepared, seen, here = dict.fromkeys(known, 0), 0, set(), 0
    for who, option, points in ballots:
        if not isinstance(who, str) or not ACCOUNT.fullmatch(who):
            raise StoryError("Compte invalide")
        if who in seen:
            raise StoryError("Compte en double")
        if option is not None and option not in known:
            raise StoryError("Option inconnue")
        if type(points) is not int or points < 0:
            raise StoryError("Préparation invalide")
        seen.add(who)
        if not points:
            continue
        here += 1
        prepared += min(points, choice["contribution_cap"])
        if option is not None:
            votes[option] += 1
    target = max(1, -(-expected * choice["turnout_percent"] // 100)) * choice["target_per_participant"]
    if not here:
        reason, outcome = "empty", choice["empty_outcome"]
    elif prepared * 100 < target * choice["readiness_percent"]:
        reason, outcome = "unready", choice["unready_outcome"]
    else:
        best = max(votes.values())
        winners = [o for o, n in votes.items() if n == best]
        if best == 0 or len(winners) > 1:
            reason, outcome = "tie", choice["tie_outcome"]
        else:
            reason, outcome = "majority", known[winners[0]]["outcome"]
    return {"outcome": outcome, "reason": reason, "votes": votes,
            "prepared": prepared, "target": target, "participants": here}
