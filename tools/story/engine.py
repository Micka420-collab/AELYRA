"""Moteur de référence des quêtes, en mémoire uniquement.

Il sert de spécification exécutable pour le futur serveur et de banc d'essai pour
les textes. Il n'écrit rien sur disque et n'est pas branché à Unreal. Chaque
fonction reçoit un état et en rend un nouveau : l'état d'origine reste intact,
même quand une commande est refusée.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import json
from pathlib import Path
from types import MappingProxyType

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "design" / "data"
VOIES = ("Kwang", "Yin", "Voyageur")
LEANS = ("none", "oathkeepers", "abyss_heirs", "unbound")
CONDITIONS = ("voie", "lean", "flag", "not_flag")


class StoryError(ValueError):
    """Commande refusée. L'état du joueur n'a pas changé."""


def table(name, data=DATA):
    raw = json.loads((Path(data) / f"{name}.json").read_text(encoding="utf-8"))
    rows = raw["records"]
    out = {row["id"]: row for row in rows}
    if len(out) != len(rows):
        raise StoryError(f"{name} : identifiant en double")
    return out


@dataclass(frozen=True)
class Progress:
    step: str
    count: int = 0


@dataclass(frozen=True)
class State:
    """État d'un personnage. `active` et `world` sont des tuples triés, donc comparables."""
    voie: str
    level: int = 1
    lean: str = "none"
    flags: frozenset = frozenset()
    done: frozenset = frozenset()
    active: tuple = ()
    world: tuple = ()
    items: tuple = ()
    gold: int = 0

    def __post_init__(self):
        if self.voie not in VOIES or self.lean not in LEANS:
            raise StoryError("Voie ou conviction inconnue")
        if type(self.level) is not int or self.level < 1:
            raise StoryError("Niveau invalide")

    def progress(self, quest_id):
        return dict(self.active).get(quest_id)


def matches(when, state):
    """Toutes les clés doivent passer. Dans une clé, une seule valeur suffit,
    sauf `not_flag` où aucune ne doit être présente."""
    if not when:
        return True
    unknown = set(when) - set(CONDITIONS)
    if unknown:
        raise StoryError(f"Condition inconnue : {sorted(unknown)}")
    return ((state.voie in when["voie"] if "voie" in when else True)
            and (state.lean in when["lean"] if "lean" in when else True)
            and (bool(state.flags & set(when["flag"])) if "flag" in when else True)
            and not (state.flags & set(when.get("not_flag", ()))))


class Story:
    def __init__(self, quests, scripts):
        self.quests = MappingProxyType(dict(quests))
        self.scripts = MappingProxyType(dict(scripts))

    @classmethod
    def load(cls, data=DATA):
        return cls(table("quests", data), table("quest_scripts", data))

    def available(self, state):
        return [q for q in self.scripts if self.refusal(state, q) is None]

    def refusal(self, state, quest_id):
        """Raison du refus, ou None si la quête peut commencer."""
        if quest_id not in self.scripts or quest_id not in self.quests:
            return "Quête inconnue"
        row = self.quests[quest_id]
        if quest_id in state.done:
            return "Quête déjà terminée"
        if state.progress(quest_id):
            return "Quête déjà commencée"
        if not set(row["requires"]) <= state.done:
            return "Étape précédente manquante"
        if state.level < row["min_level"]:
            return "Niveau insuffisant"
        return None

    def start(self, state, quest_id):
        reason = self.refusal(state, quest_id)
        if reason:
            raise StoryError(reason)
        return self._goto(state, quest_id, 0)

    def step(self, state, quest_id):
        progress = state.progress(quest_id)
        if progress is None:
            raise StoryError("Quête non commencée")
        return next(s for s in self.scripts[quest_id]["steps"] if s["id"] == progress.step)

    def lines(self, state, quest_id):
        return [x for x in self.step(state, quest_id)["dialogue"] if matches(x["when"], state)]

    def options(self, state, quest_id):
        return [o for o in self.step(state, quest_id)["options"] if matches(o["when"], state)]

    def report(self, state, quest_id, step_id, option_id=None):
        """Valide une unité de progression sur l'étape courante.

        L'appelant nomme l'étape attendue. Un message rejoué ou en retard vise une
        étape déjà franchie et se fait refuser, sans double récompense.
        """
        step = self.step(state, quest_id)
        if step["id"] != step_id:
            raise StoryError("Étape déjà franchie ou pas encore atteinte")
        if step["options"]:
            option = next((o for o in self.options(state, quest_id) if o["id"] == option_id), None)
            if option is None:
                raise StoryError("Choix indisponible")
            state = replace(state, flags=state.flags | set(option["sets"]),
                            lean=option["lean"] or state.lean,
                            world=_add(state.world, option["world"]))
        elif option_id is not None:
            raise StoryError("Cette étape n'attend aucun choix")
        progress = state.progress(quest_id)
        if progress.count + 1 < step["count"]:
            return self._put(state, quest_id, Progress(step_id, progress.count + 1))
        steps = self.scripts[quest_id]["steps"]
        return self._goto(state, quest_id, steps.index(step) + 1)

    def change_voie(self, state, voie):
        """Changer de voie ramène à la première étape propre à la voie quittée.

        Sans cette règle, un joueur resterait bloqué sur une étape qu'il ne voit plus.
        """
        state = replace(state, voie=voie)
        for quest_id, progress in state.active:
            steps = self.scripts[quest_id]["steps"]
            index = next(i for i, s in enumerate(steps) if s["id"] == progress.step)
            if not matches(steps[index]["when"], state):
                while index and steps[index - 1]["when"]:
                    index -= 1
                state = self._goto(state, quest_id, index)
        return state

    def _goto(self, state, quest_id, index):
        for step in self.scripts[quest_id]["steps"][index:]:
            if matches(step["when"], state):
                return self._put(state, quest_id, Progress(step["id"]))
        return self._finish(state, quest_id)

    @staticmethod
    def _put(state, quest_id, progress):
        active = dict(state.active)
        active[quest_id] = progress
        return replace(state, active=tuple(sorted(active.items())))

    def _finish(self, state, quest_id):
        row, script = self.quests[quest_id], self.scripts[quest_id]
        rewards = list(row["reward_items"])
        for variant in script["reward_variants"]:
            if matches(variant["when"], state):
                rewards += variant["items"]
        active = dict(state.active)
        active.pop(quest_id, None)
        return replace(state, active=tuple(sorted(active.items())), done=state.done | {quest_id},
                       gold=state.gold + row["reward_gold"], items=state.items + tuple(rewards),
                       world=_add(state.world, script["world"]))


def _add(world, delta):
    out = dict(world)
    for key, value in delta.items():
        out[key] = out.get(key, 0) + value
    return tuple(sorted(out.items()))


def resolve_choice(choice, ballots):
    """Tranche un choix de serveur. Fonction pure : mêmes bulletins, même résultat.

    `ballots` contient des triplets (participant, option ou None, préparation).
    Une personne compte pour une voix. Sa préparation est plafonnée et ne sert
    qu'à savoir si la ville était prête, jamais à peser plus lourd dans le vote.
    """
    known = {o["id"]: o for o in choice["options"]}
    votes, prepared, seen = dict.fromkeys(known, 0), 0, set()
    for who, option, points in ballots:
        if who in seen:
            raise StoryError("Participant en double")
        if option is not None and option not in known:
            raise StoryError("Option inconnue")
        if type(points) is not int or points < 0:
            raise StoryError("Préparation invalide")
        seen.add(who)
        prepared += min(points, choice["contribution_cap"])
        if option is not None:
            votes[option] += 1
    target = len(seen) * choice["target_per_participant"]
    if not seen:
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
            "prepared": prepared, "target": target, "participants": len(seen)}
