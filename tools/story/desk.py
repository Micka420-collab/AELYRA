"""Comptoir des missions : qui en a pris une, avec qui, où elle en est, et qui l'a rendue.

Le serveur garde un seul comptoir et lui dit ce qu'il a vu. La semaine, le tableau, l'équipe, le compteur et les
journaux restent ici : une demande de joueur ne les fournit jamais. Tout est en mémoire et chaque commande rend un
nouveau comptoir, comme dans `engine`.
"""
from dataclasses import dataclass, field, replace

from .data import StoryError
from .engine import World, matches
from .missions import ANYONE, RETURNED, Board, Entry, Log


@dataclass(frozen=True)
class Run:
    """Mission en cours. La semaine et la scène sont celles du départ, et la première personne est celle qui l'a prise."""
    week: int
    mission: str
    scene: str
    people: tuple
    count: int = 0


def settle(answers):
    """Réponse d'une équipe : la plus donnée. À égalité, la première citée, celle de qui a pris la mission."""
    if not answers:
        raise StoryError("Personne n'a répondu")
    return max(answers, key=answers.count)


@dataclass(frozen=True)
class Desk:
    tables: Board
    world: World | None = None
    boards: dict = field(default_factory=dict)  # semaine -> tableau affiché
    logs: dict = field(default_factory=dict)    # personne -> missions rendues
    runs: tuple = ()

    def log(self, who):
        return self.logs.get(who, Log())

    def running(self, who):
        """Missions en cours d'une personne, dans l'ordre où elle les a prises."""
        return [run for run in self.runs if who in run.people]

    def open(self, world):
        """Affiche le tableau de la semaine, et referme les missions que le monde ne permet plus.

        Le serveur l'appelle quand la semaine avance et quand un vote est tranché. Un tableau affiché ne change plus.
        """
        if self.world and world.week < self.world.week:
            raise StoryError("Semaine déjà passée")
        board = self.boards.get(world.week) or self.tables.draw(world, self.boards)
        return replace(self, world=world, boards={**self.boards, world.week: board},
                       runs=tuple(r for r in self.runs if matches(self.tables.missions[r.mission]["when"], ANYONE, world)))

    def start(self, mission_id, people, states):
        """Prend une mission du tableau. `people` est l'équipe que le serveur connaît, en commençant par qui la prend.

        `states` donne l'état de chaque personne. Qui a déjà rendu la mission cette semaine peut revenir aider, sans
        être payé de nouveau, si l'équipe compte quelqu'un qui ne l'a pas encore rendue.
        """
        people = tuple(people)
        if self.world is None:
            raise StoryError("Aucun tableau n'est encore affiché")
        if not people or len(set(people)) < len(people) or not set(people) <= states.keys():
            raise StoryError("Une équipe réunit des personnes connues, toutes différentes")
        if len(people) > self.tables.rules["group_max"]:
            raise StoryError("Équipe trop grande")
        board = self.boards[self.world.week]
        reasons = {who: self.tables.refusal(mission_id, states[who], self.log(who), self.world, board, len(people)) for who in people}
        helpers = {who for who, reason in reasons.items() if reason == RETURNED}
        for who, reason in reasons.items():
            if reason and (who not in helpers or len(helpers) == len(people)):
                raise StoryError(reason if who == people[0] else f"{who} : {reason}")
        if any(r.mission == mission_id and set(people) & set(r.people) for r in self.runs):
            raise StoryError("Mission déjà en cours")
        scene = self.tables.scene(mission_id, board, [self.log(who) for who in people])
        return replace(self, runs=(*self.runs, Run(self.world.week, mission_id, scene["id"], people)))

    def advance(self, mission_id, present, count):
        """Compte une action que le serveur a vue. `present` nomme les personnes qui l'ont faite ensemble.

        `count` est le compteur que la demande a sous les yeux : un message rejoué ou en avance est refusé.
        """
        run, mission = self._run(mission_id, present), self.tables.missions[mission_id]
        if len(set(present)) < mission["party"]:
            raise StoryError("Équipe trop petite")
        if type(count) is not int or count != run.count or count >= mission["count"]:
            raise StoryError("Action déjà comptée ou pas encore attendue")
        return self._swap(run, replace(run, count=count + 1))

    def leave(self, mission_id, who):
        """Quitte une mission en cours. Accomplie, elle reste à rendre par les autres. Sinon, elle s'arrête si l'équipe devient trop petite."""
        run, mission = self._run(mission_id, (who,)), self.tables.missions[mission_id]
        people = tuple(p for p in run.people if p != who)
        if not people or len(people) < mission["party"] and run.count < mission["count"]:
            return self._swap(run)
        return self._swap(run, replace(run, people=people))

    def finish(self, mission_id, answers, states):
        """Rend une mission accomplie, une seule fois, avec la réponse de chaque personne de l'équipe.

        Rend le comptoir et l'état de chaque personne. Les premières missions rendues dans la semaine sont payées ;
        les suivantes se font pour l'histoire, ou pour aider.
        """
        run, mission, rules = self._run(mission_id, answers), self.tables.missions[mission_id], self.tables.rules
        if run.count < mission["count"]:
            raise StoryError("Mission pas encore accomplie")
        if answers.keys() != set(run.people):
            raise StoryError("Il manque la réponse de quelqu'un")
        scene = self.tables.meetings.get(run.scene, mission)
        if not set(answers.values()) <= {a["id"] for a in scene["answers"]}:
            raise StoryError("Réponse indisponible")
        entry = Entry(run.week, mission_id, run.scene, settle([answers[who] for who in run.people]), self.world.week)
        logs, after = dict(self.logs), {}
        for who in run.people:
            log, after[who] = self.log(who), states[who]
            if log.returned(mission_id, run.week):
                continue
            if sum(e.ended == entry.ended for e in log.done) < rules["paid_per_week"]:
                after[who] = replace(states[who], gold=states[who].gold + rules["gold"][str(mission["party"])],
                                     items=states[who].items + tuple(mission["reward_items"]))
            logs[who] = Log((*log.done, entry))
        return replace(self._swap(run), logs=logs), after

    def _run(self, mission_id, people):
        """La mission en cours de ces personnes. Toutes doivent en faire partie depuis le départ."""
        people = set(people)
        run = next((r for r in self.runs if r.mission == mission_id and people & set(r.people)), None)
        if run is None:
            raise StoryError("Mission non commencée, ou refermée depuis")
        if not people <= set(run.people):
            raise StoryError("Quelqu'un ne fait pas partie de cette équipe")
        return run

    def _swap(self, old, new=None):
        """Remplace une mission en cours, ou la retire."""
        return replace(self, runs=tuple(new if r is old else r for r in self.runs if new or r is not old))
