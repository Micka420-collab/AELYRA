"""Missions tournantes : un tableau par semaine, le même pour tout le serveur.

Rien n'est tiré au hasard. Une graine, que le serveur garde pour lui, départage les missions : mêmes
tableaux passés, même semaine, même graine, même tableau. Tout est en mémoire et chaque commande rend
un nouvel état, comme dans `engine`.

Une mission raconte son propre imprévu la première fois. Quand elle revient, la personne qui la confie
donne des nouvelles de ce que l'on avait répondu, et une rencontre remplace l'imprévu.
"""
from dataclasses import dataclass, replace
from hashlib import sha256
from typing import NamedTuple

from .data import VOIES, WEEKS, StoryError
from .engine import State, World, matches
from .explore import check, check_replayed, revisits, world_at

KINDS = {"deliver": "Livraison", "escort": "Escorte", "patrol": "Ronde", "craft": "Coup de main", "collect": "Collecte",
         "harvest": "Récolte", "hunt": "Chasse", "care": "Soin", "repair": "Réparation", "rescue": "Sauvetage", "search": "Recherche",
         "investigate": "Enquête", "listen": "Écoute", "observe": "Observation", "survey": "Relevé", "train": "Entraînement",
         "trade": "Échange", "defend": "Garde"}
ANYONE = State(voie=VOIES[0])
SEEDS = 6
SEED_BYTES = 16  # en dessous, une graine se retrouve en essayant, et toute l'année avec elle
DESERTED = "deserted"  # lieu des rencontres d'une ville vidée par un vote : là, plus de marché, de noce ni de file d'attente
EXAMPLE = "graine d'exemple"  # celle du livret MISSIONS.md et du lecteur, publique : jamais celle d'un vrai serveur


class Entry(NamedTuple):
    week: int
    mission: str
    scene: str
    answer: str


@dataclass(frozen=True)
class Log:
    """Missions rendues par un personnage, dans l'ordre."""
    done: tuple = ()

    def of(self, mission_id):
        return [e for e in self.done if e.mission == mission_id]

    def during(self, week):
        return [e for e in self.done if e.week == week]


def settle(answers):
    """Réponse d'une équipe : la plus donnée. À égalité, la première citée, celle de qui a pris la mission."""
    if not answers:
        raise StoryError("Personne n'a répondu")
    return max(answers, key=answers.count)


class Board:
    def __init__(self, missions, meetings, rules, choices, seed):
        check(isinstance(seed, str) and len(seed.encode()) >= SEED_BYTES, f"Graine du tableau trop courte : {SEED_BYTES} octets au moins, tirés par secrets.token_hex(32)")
        self.missions, self.meetings, self.rules, self.seed = missions, meetings, rules, seed
        self.empties = {o["id"]: set(o.get("empties", ())) for c in choices.values() for o in c["outcomes"]}

    def welcoming(self, mission):
        """Mission ouverte à quelqu'un qui arrive, même au milieu de l'année."""
        return mission["min_level"] <= self.rules["newcomer_level"] and not mission["after"]

    def fits(self, meeting, zone_id, world):
        if any(zone_id in self.empties[outcome] for _, outcome in world.outcomes):
            return DESERTED in meeting["places"]
        return any(zone_id in self.rules["places"][p] for p in meeting["places"] if p != DESERTED)

    def draw(self, world, past):
        """Tableau de la semaine : {mission: rencontre}. `past` donne les tableaux déjà affichés, par semaine.

        Le serveur conserve `past` : ajouter une mission en cours d'année ne réécrit donc jamais une semaine passée.
        """
        seen = {i: week for week, board in sorted(past.items()) for pair in board.items() for i in pair}

        def ready(row):
            return row["weeks"][0] <= world.week <= row["weeks"][1] and matches(row["when"], ANYONE, world)

        def turn(row):
            return seen.get(row["id"], 0), sha256(f'{self.seed}:{world.week}:{row["id"]}'.encode()).digest()

        rested = [m for m in self.missions.values() if ready(m) and world.week - seen.get(m["id"], -WEEKS) >= self.rules["rest_weeks"]]
        meetings = sorted(filter(ready, self.meetings.values()), key=turn)
        board = {}
        for slot in (s for s in self.rules["slots"] for _ in range(s["count"])):
            pool = [m for m in rested if m["party"] == slot["party"] and m["id"] not in board]
            pool = [m for m in pool if slot["newcomers"] in (None, self.welcoming(m))] or pool
            busy = [self.missions[i][k] for i in board for k in ("zone_id", "npc_id")]
            mission = min(pool, key=lambda m: (busy.count(m["zone_id"]) + busy.count(m["npc_id"]), *turn(m)), default=None)
            meeting = mission and next((r for r in meetings if r["id"] not in board.values() and self.fits(r, mission["zone_id"], world)), None)
            check(meeting, f'Semaine {world.week} : pas assez de {"rencontres" if mission else "missions"} pour « {slot["name"]} »')
            board[mission["id"]] = meeting["id"]
        return board

    def year(self, results, closing):
        """Tous les tableaux d'une année. `results` donne l'issue de chaque choix du serveur."""
        past = {}
        for week in range(self.rules["opens_week"], WEEKS + 1):
            past[week] = self.draw(world_at(results, closing, week), past)
        return past

    def refusal(self, mission_id, state, log, world, board, party=1):
        """Raison du refus, ou None si la mission peut commencer."""
        if mission_id not in board:
            return "Cette mission n'est pas au tableau"
        mission = self.missions[mission_id]
        if mission_id in {e.mission for e in log.during(world.week)}:
            return "Mission déjà rendue cette semaine"
        if mission["after"] and mission["after"] not in state.done:
            return "Tu ne connais pas encore cette personne ou cet endroit"
        if state.level < mission["min_level"]:
            return "Niveau insuffisant"
        if party < mission["party"]:
            return "Équipe trop petite"
        return None

    def offer(self, mission_id, state, log, world):
        """Ce que dit la personne qui confie la mission. Au deuxième passage, elle commence par donner des nouvelles."""
        mission, past = self.missions[mission_id], log.of(mission_id)
        news = [a["again"] for a in mission["answers"] if len(past) == 1 and a["id"] == past[0].answer]
        return [x for part in (*news, mission["offer"]) for x in part if matches(x["when"], state, world)]

    def scene(self, mission_id, board, logs):
        """L'imprévu de la mission si quelqu'un de l'équipe ne l'a jamais vécu, sinon la rencontre de la semaine."""
        if all(log.of(mission_id) for log in logs):
            return self.meetings[board[mission_id]]
        return self.missions[mission_id]

    def finish(self, mission_id, answer, state, log, world, board, party=None):
        """Rend la mission. `party` donne le journal de chaque personne de l'équipe, toi compris ; sans équipe, seul le tien.

        Les premières de la semaine sont payées. Les suivantes se font pour l'histoire, ou pour aider.
        """
        party = (log,) if party is None else tuple(party)
        reason = self.refusal(mission_id, state, log, world, board, len(party))
        if reason:
            raise StoryError(reason)
        if log not in party:
            raise StoryError("Tu ne fais pas partie de cette équipe")
        mission, scene = self.missions[mission_id], self.scene(mission_id, board, party)
        if answer not in {a["id"] for a in scene["answers"]}:
            raise StoryError("Réponse indisponible")
        if len(log.during(world.week)) < self.rules["paid_per_week"]:
            state = replace(state, gold=state.gold + self.rules["gold"][str(mission["party"])], items=state.items + tuple(mission["reward_items"]))
        return state, Log((*log.done, Entry(world.week, mission_id, scene["id"], answer)))


def check_rows(data, graph, closing):
    """Références, récompenses et textes. Rend les choix du serveur dont le tableau dépend."""
    missions, meetings, rules, scripts = data["missions"], data["meetings"], data["mission_rules"], data["scripts"]
    lost = {n["npc_id"]: n["quest_id"] for n in data["names"].values()}
    placed = {z for zones in rules["places"].values() for z in zones}
    check(placed <= set(data["zones"]) and set(rules["open_zones"]) <= set(data["zones"]), "Missions : lieu inconnu dans les règles")
    for name, row in [*missions.items(), *meetings.items()]:
        first, last = row["weeks"]
        check(1 <= first <= last <= WEEKS, f"{name} : semaines")
        check(set(row["when"] or ()) <= {"outcome", "not_outcome"}, f"{name} : ne dépend que d'une issue du serveur, le tableau est commun à tous")
        check(len({a["id"] for a in row["answers"]}) == len(row["answers"]) == 2, f"{name} : il faut deux réponses différentes")
        check(all(bool(a["again"]) == (name in missions) for a in row["answers"]), f"{name} : seule une mission donne des nouvelles, et toujours")
        sure = graph.before[row["after"]] | {row["after"]} if row.get("after") in scripts else set()

        def places(whens, where=name, week=first, done=sure):
            return revisits(graph, closing, where, week, done, whens)
        for part in ("offer", "done"):
            if name in missions:
                check_replayed(places, f"{name}.{part}", row["when"], row[part])
        for answer in row["answers"]:
            for part in ("reply", "again")[:1 + (name in missions)]:
                check_replayed(places, f'{name}.{answer["id"]}.{part}', row["when"], answer[part])
        said = {x["speaker"] for part in (row.get("offer", []), row.get("done", []), *(a[k] for a in row["answers"] for k in ("reply", "again"))) for x in part}
        check(said <= {"narrator", *data["npcs"]}, f"{name} : locuteur inconnu")
    for name, row in missions.items():
        zone, after = data["zones"].get(row["zone_id"]), row["after"]
        check(name.startswith("m_") and row["kind"] in KINDS and zone and row["npc_id"] in data["npcs"], f"{name} : identifiant, type, lieu ou PNJ")
        check(zone["min_level"] <= row["min_level"] and row["count"] >= 1, f"{name} : niveau ou quantité")
        check(row["zone_id"] in placed, f"{name} : aucune rencontre prévue dans ce lieu")
        check(not after or (after in scripts and not scripts[after]["when"] and graph.week(after) <= row["weeks"][0]), f"{name} : quête préalable fermée à certains, ou trop tardive")
        known = graph.before[after] | {after} if after else set()
        check(after or row["zone_id"] in rules["open_zones"], f"{name} : l'histoire n'a pas encore ouvert ce lieu")
        check(lost.get(row["npc_id"]) in {None, *known}, f'{name} : confiée par quelqu\'un que tout le monde a oublié')
        party = str(row["party"])
        check(party in rules["gold"] and len(row["reward_items"]) == rules["reward_count"].get(party), f"{name} : équipe ou nombre d'objets")
        for item in (data["items"].get(i) for i in row["reward_items"]):
            check(item and item["category"] in rules["reward_categories"] and item["rarity"] in rules["reward_rarities"], f"{name} : récompense")
    for name, row in meetings.items():
        check(name.startswith("r_") and row["places"] and set(row["places"]) <= {DESERTED, *rules["places"]}, f"{name} : identifiant ou lieu")
    exclusive = {}
    for row in missions.values():
        for outcome in (row["when"] or {}).get("outcome", ()):
            worth = row["min_level"], row["party"], tuple(sorted(row["reward_items"]))
            exclusive.setdefault((graph.choice_of[outcome], tuple(row["weeks"])), []).append((outcome, worth))
    for (choice, _), found in exclusive.items():
        check(sorted(o for o, _ in found) == sorted(o["id"] for o in data["choices"][choice]["outcomes"]), f"{choice} : une mission par issue, pas plus")
        check(len({w for _, w in found}) == 1, f"{choice} : missions inégales selon l'issue")
    return {graph.choice_of[o] for row in [*missions.values(), *meetings.values()] for named in (row["when"] or {}).values() for o in named}


def check_boards(data, histories, closing, seeds=SEEDS):
    """Affiche une année de tableaux pour chaque histoire de serveur et plusieurs graines."""
    missions, meetings, rules, choices = data["missions"], data["meetings"], data["mission_rules"], data["choices"]
    size, shown = sum(s["count"] for s in rules["slots"]), set()
    for results in histories:
        possible = {i for i, m in missions.items() if matches(m["when"], ANYONE, world_at(results, closing, m["weeks"][1]))}
        for seed in range(seeds):
            tables = Board(missions, meetings, rules, choices, f"graine de contrôle {seed}")
            boards, last = tables.year(results, closing), {}
            for week, board in boards.items():
                where = f"Graine {seed}, semaine {week}"
                rows = [missions[i] for i in board]
                check(len(board) == len(set(board.values())) == size, f"{where} : tableau incomplet ou rencontre en double")
                check(all(week - last.get(i, -WEEKS) >= rules["rest_weeks"] for i in board), f"{where} : mission revenue trop vite")
                check(sum(tables.welcoming(m) for m in rows) >= rules["paid_per_week"], f"{where} : pas assez de missions pour qui débute")
                check(sum(m["party"] == 1 for m in rows) >= rules["paid_per_week"], f"{where} : pas assez de missions sans équipe")
                check(len({m["zone_id"] for m in rows}) > size // 2, f"{where} : trop de missions au même endroit")
                last |= dict.fromkeys(board, week)
            check(possible <= set(last), f"Graine {seed} : jamais affichées, {sorted(possible - set(last))}")
            shown |= {r for board in boards.values() for r in board.values()}
    check(shown == set(meetings), f"Rencontres que personne ne verra : {sorted(set(meetings) - shown)}")
    return len(histories) * seeds * (WEEKS + 1 - rules["opens_week"])


def check_missions(data, graph, closing):
    read = check_rows(data, graph, closing)
    rows = [(c, [o["id"] for o in data["choices"][c]["outcomes"]]) for c in sorted(read)]
    histories = [{}]
    for choice, outcomes in rows:
        histories = [{**h, choice: o} for h in histories for o in outcomes]
    return check_boards(data, histories, closing)
