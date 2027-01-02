"""Le comptoir des missions : on ne rend que ce que l'on a pris, fait soi-même, et avec les mêmes personnes."""
import random
import unittest
from collections import Counter
from dataclasses import replace

from tools.story import check as checks
from tools.story.data import StoryError
from tools.story.desk import Desk, settle
from tools.story.engine import State
from tools.story.explore import closing_weeks, world_at
from tools.story.missions import Board, Entry, Log

DATA = checks.load()
MISSIONS, RULES = DATA["missions"], DATA["mission_rules"]
CLOSING = closing_weeks(DATA["choices"], DATA["events"])
RESULTS = checks.histories(DATA["choices"])[0]
TABLES = Board(MISSIONS, DATA["meetings"], RULES, DATA["choices"], "graine des essais")
TEAM = ("ana", "bob", "cleo", "dora", "elie")
VETERAN = State(voie="Yin", level=60, done=frozenset(DATA["scripts"]))


def week(number, **results):
    return world_at({**RESULTS, **results}, CLOSING, number)


def worth(mission_id):
    return RULES["gold"][str(MISSIONS[mission_id]["party"])]


class Comptoir(unittest.TestCase):
    def setUp(self):
        self.desk, self.states = Desk(TABLES).open(week(30)), dict.fromkeys(TEAM, VETERAN)
        self.board = self.desk.boards[30]

    def slot(self, party, least=1):
        """Une mission du tableau pour cette taille d'équipe, avec assez d'actions à faire."""
        return next(i for i in self.board if MISSIONS[i]["party"] == party and MISSIONS[i]["count"] >= least)

    def refuse(self, message, command, *args):
        with self.assertRaisesRegex(StoryError, message):
            command(*args)

    def work(self, desk, mission_id, people):
        for count in range(MISSIONS[mission_id]["count"]):
            desk = desk.advance(mission_id, people, count)
        return desk

    def answers(self, desk, mission_id, people, option=0):
        run = next(r for r in desk.running(people[0]) if r.mission == mission_id)
        return dict.fromkeys(people, {**MISSIONS, **DATA["meetings"]}[run.scene]["answers"][option]["id"])

    def play(self, desk, mission_id, people):
        """Une mission entière : départ, chaque action, retour."""
        desk = self.work(desk.start(mission_id, people, self.states), mission_id, people)
        desk, after = desk.finish(mission_id, self.answers(desk, mission_id, people), self.states)
        self.states |= after
        return desk

    def gold(self, *people):
        return [self.states[who].gold for who in people]

    def test_qui_n_a_rien_pris_ne_rend_rien(self):
        # Absent toute l'année : en semaine 52, seul le tableau de la semaine se prend, et rien ne se rend.
        desk = self.desk
        for number in range(31, 53):
            desk = desk.open(week(number))
        for mission_id in {i for number, board in desk.boards.items() for i in board if number < 52}:
            self.refuse("non commencée", desk.finish, mission_id, {"ana": MISSIONS[mission_id]["answers"][0]["id"]}, self.states)
            self.refuse("non commencée", desk.advance, mission_id, TEAM[:4], 0)
            if mission_id not in desk.boards[52]:
                self.refuse("pas au tableau", desk.start, mission_id, TEAM[:4], self.states)

    def test_le_tableau_ouvre_a_sa_semaine(self):
        """Le serveur ouvre le comptoir dès le premier jour. Rien ne s'affiche avant la semaine prévue, et l'année n'en est pas décalée."""
        desk = Desk(TABLES)
        for number in range(1, 53):
            desk = desk.open(week(number))
            if number < RULES["opens_week"]:
                self.refuse("pas au tableau", desk.start, next(iter(MISSIONS)), TEAM[:1], self.states)
        self.assertEqual({number: board for number, board in desk.boards.items() if board}, TABLES.year(RESULTS, CLOSING))

    def test_une_personne_ne_compte_qu_une_fois(self):
        four = self.slot(4)
        self.refuse("toutes différentes", self.desk.start, four, ("ana",) * 4, self.states)
        self.refuse("toutes différentes", self.desk.start, four, ("ana", "bob", "cleo", "ana"), self.states)
        desk = self.desk.start(four, TEAM[:4], self.states)
        self.refuse("trop petite", desk.advance, four, ("ana",) * 4, 0)

    def test_une_equipe_est_connue_et_bornee(self):
        four = self.slot(4)
        self.refuse("personnes connues", self.desk.start, four, (), self.states)
        self.refuse("personnes connues", self.desk.start, four, (*TEAM[:3], "zoé"), self.states)
        self.refuse("trop petite", self.desk.start, four, TEAM[:3], self.states)
        self.refuse("trop grande", self.desk.start, four, TEAM, self.states)
        self.assertEqual(self.desk.start(self.slot(2), TEAM[:3], self.states).running("cleo")[0].people, TEAM[:3])

    def test_chaque_personne_de_l_equipe_remplit_les_conditions(self):
        desk = replace(self.desk, boards={30: {"m_loose_words": "r_door_queue"}})
        for bob, reason in ((replace(VETERAN, level=1), "Niveau insuffisant"),
                            (replace(VETERAN, done=frozenset()), "Tu ne connais pas encore cette personne ou cet endroit")):
            self.states["bob"] = bob
            self.refuse(f"^bob : {reason}$", desk.start, "m_loose_words", ("ana", "bob"), self.states)
            self.refuse(f"^{reason}$", desk.start, "m_loose_words", ("bob", "ana"), self.states)

    def test_une_mission_se_joue_avant_de_se_rendre(self):
        mission_id = self.slot(1, 2)
        desk, last = self.desk.start(mission_id, ("ana",), self.states), MISSIONS[mission_id]["count"]
        answers = self.answers(desk, mission_id, ("ana",))
        for count in range(last):
            self.refuse("pas encore accomplie", desk.finish, mission_id, answers, self.states)
            for wrong in (count - 1, count + 1, None, str(count), float(count)):
                self.refuse("déjà comptée", desk.advance, mission_id, ("ana",), wrong)
            desk = desk.advance(mission_id, ("ana",), count)
        self.refuse("déjà comptée", desk.advance, mission_id, ("ana",), last)
        self.assertEqual(desk.finish(mission_id, answers, self.states)[1]["ana"].gold, worth(mission_id))

    def test_vrai_ne_vaut_pas_un(self):
        mission_id = self.slot(1, 2)
        desk = self.desk.start(mission_id, ("ana",), self.states).advance(mission_id, ("ana",), 0)
        self.refuse("déjà comptée", desk.advance, mission_id, ("ana",), True)

    def test_une_mission_rendue_l_est_une_seule_fois(self):
        mission_id = self.slot(1)
        done = self.work(self.desk.start(mission_id, ("ana",), self.states), mission_id, ("ana",))
        answers = self.answers(done, mission_id, ("ana",))
        desk, after = done.finish(mission_id, answers, self.states)
        self.assertEqual([e.mission for e in desk.log("ana").done], [mission_id])
        self.refuse("non commencée", desk.finish, mission_id, answers, after)
        self.refuse("déjà rendue cette semaine", desk.start, mission_id, ("ana",), after)

    def test_seule_l_equipe_du_depart_avance_et_rend(self):
        mission_id = self.slot(4)
        desk = self.desk.start(mission_id, TEAM[:4], self.states)
        self.refuse("pas partie de cette équipe", desk.advance, mission_id, ("ana", "bob", "cleo", "elie"), 0)
        self.refuse("trop petite", desk.advance, mission_id, TEAM[:3], 0)
        desk = self.work(desk, mission_id, TEAM[:4])
        answers = self.answers(desk, mission_id, TEAM[:4])
        self.refuse("pas partie de cette équipe", desk.finish, mission_id, {**answers, "elie": answers["ana"]}, self.states)
        self.refuse("manque la réponse", desk.finish, mission_id, {k: v for k, v in answers.items() if k != "dora"}, self.states)
        self.refuse("Réponse indisponible", desk.finish, mission_id, {**answers, "dora": "autre"}, self.states)
        desk, after = desk.finish(mission_id, answers, self.states)
        self.assertEqual(({who: s.gold for who, s in after.items()}, desk.runs), (dict.fromkeys(TEAM[:4], worth(mission_id)), ()))

    def test_une_seule_fois_a_la_fois(self):
        mission_id = self.slot(2)
        desk = self.desk.start(mission_id, ("ana", "bob"), self.states)
        self.refuse("déjà en cours", desk.start, mission_id, ("cleo", "bob"), self.states)
        desk = desk.start(mission_id, ("cleo", "dora"), self.states).advance(mission_id, ("cleo", "dora"), 0)
        self.assertEqual([r.count for who in ("ana", "cleo") for r in desk.running(who)], [0, 1])
        self.refuse("pas partie de cette équipe", desk.advance, mission_id, ("bob", "cleo"), 0)

    def test_trois_missions_payees_puis_l_histoire_seulement(self):
        desk = self.desk
        for n, mission_id in enumerate(self.board):
            before, row = self.states["ana"], MISSIONS[mission_id]
            desk, paid = self.play(desk, mission_id, TEAM[:row["party"]]), n < RULES["paid_per_week"]
            self.assertEqual(self.states["ana"].gold - before.gold, worth(mission_id) if paid else 0)
            self.assertEqual(self.states["ana"].items[len(before.items):], tuple(row["reward_items"]) if paid else ())
        self.assertEqual([e.mission for e in desk.log("ana").done], list(self.board))
        self.assertEqual((self.states["ana"].flags, self.states["ana"].done), (VETERAN.flags, VETERAN.done))

    def test_rendue_la_semaine_suivante(self):
        # La scène et la semaine restent celles du départ ; la paie compte dans la semaine du retour.
        late, desk = self.slot(1), self.desk
        desk = desk.start(late, ("ana",), self.states).open(week(31))
        self.assertNotIn(late, desk.boards[31])
        desk = self.work(desk, late, ("ana",))
        desk, self.states = desk.finish(late, self.answers(desk, late, ("ana",)), self.states)
        entry = desk.log("ana").done[0]
        self.assertEqual((entry.week, entry.scene, entry.ended), (30, late, 31))
        solo = [i for i in desk.boards[31] if MISSIONS[i]["party"] == 1]
        for mission_id in solo:
            desk = self.play(desk, mission_id, ("ana",))
        self.assertEqual(self.gold("ana"), [RULES["paid_per_week"] * worth(late)])
        self.assertGreater(len(solo), RULES["paid_per_week"])

    def test_quitter_une_equipe(self):
        four, two = self.slot(4), self.slot(2)
        desk = self.desk.start(four, TEAM[:4], self.states)
        self.refuse("non commencée", desk.leave, four, "elie")
        self.assertEqual(desk.leave(four, "bob").runs, ())          # à trois, elle ne peut plus se faire
        self.assertEqual(self.desk.start(two, TEAM[:3], self.states).leave(two, "ana").running("bob")[0].people, ("bob", "cleo"))
        done = self.work(desk, four, TEAM[:4]).leave(four, "bob")   # accomplie, elle se rend sans lui
        rest = ("ana", "cleo", "dora")
        answers = self.answers(done, four, rest)
        self.refuse("pas partie de cette équipe", done.finish, four, {**answers, "bob": answers["ana"]}, self.states)
        done, after = done.finish(four, answers, self.states)
        self.assertEqual((set(after), done.log("bob").done), (set(rest), ()))
        solo = self.slot(1)
        alone = self.work(self.desk.start(solo, ("ana",), self.states), solo, ("ana",))
        self.assertEqual(alone.leave(solo, "ana").runs, ())

    def test_revenir_aider(self):
        mission_id = self.slot(4)
        desk = self.play(self.desk, mission_id, TEAM[:4])
        self.refuse("^Mission déjà rendue cette semaine$", desk.start, mission_id, TEAM[:4], self.states)
        before, logs = self.gold(*TEAM[:4]), [desk.log(who) for who in TEAM[:4]]
        desk = self.play(desk, mission_id, ("ana", "bob", "cleo", "elie"))
        self.assertEqual((self.gold(*TEAM[:4]), [desk.log(who) for who in TEAM[:4]]), (before, logs))
        self.assertEqual((self.gold("elie"), len(desk.log("elie").done)), ([worth(mission_id)], 1))

    def test_qui_decouvre_ramene_l_imprevu(self):
        mission_id = self.slot(2)
        lived = Log((Entry(10, mission_id, mission_id, MISSIONS[mission_id]["answers"][0]["id"], 10),))
        desk = replace(self.desk, logs={"ana": lived, "bob": lived})
        for people, scene in ((("ana", "cleo"), mission_id), (("ana", "bob"), self.board[mission_id])):
            new = self.play(desk, mission_id, people)
            self.assertEqual([new.log(who).done[-1].scene for who in people], [scene, scene])

    def test_une_ville_perdue_referme_ses_missions(self):
        last, mission_id = CLOSING["cindre_wound"], "m_soot_windows"
        desk = replace(Desk(TABLES, week(last)), boards={last: {mission_id: "r_wall_cat"}}).start(mission_id, ("ana",), self.states)
        self.assertEqual(len(desk.open(week(last + 1, cindre_wound="cindre_freed")).runs), 1)
        lost = week(last + 1, cindre_wound="cindre_fallen")
        desk = desk.open(lost)
        self.refuse("refermée depuis", desk.advance, mission_id, ("ana",), 0)
        # Un vote tranché en pleine semaine : le tableau affiché ne change plus, mais la mission ne se prend plus.
        self.refuse("le monde a changé", replace(desk, boards={last + 1: {mission_id: "r_wall_cat"}}).start, mission_id, ("ana",), self.states)

    def test_la_semaine_ne_recule_pas(self):
        self.refuse("Aucun tableau", Desk(TABLES).start, self.slot(1), ("ana",), self.states)
        self.refuse("déjà passée", self.desk.open, week(29))
        self.assertEqual(self.desk.open(week(30)), self.desk)
        self.assertEqual(self.desk.open(week(31)).boards[30], self.board)

    def test_la_reponse_d_une_equipe(self):
        self.assertEqual(settle(["a", "b", "b", "c"]), "b")
        self.assertEqual(settle(["a", "b", "b", "a"]), "a")
        self.refuse("Personne n'a répondu", settle, [])
        # À égalité, c'est celle de qui a pris la mission, quel que soit l'ordre des réponses reçues.
        mission_id = self.slot(2)
        desk = self.work(self.desk.start(mission_id, ("bob", "ana"), self.states), mission_id, ("ana", "bob"))
        first, second = (a["id"] for a in MISSIONS[mission_id]["answers"])
        desk, _ = desk.finish(mission_id, {"ana": first, "bob": second}, self.states)
        self.assertEqual([desk.log(who).done[0].answer for who in ("ana", "bob")], [second, second])


class AnneeAuHasard(unittest.TestCase):
    """Une année de demandes justes, doublées, en avance ou tordues, comparée à un registre tenu à part."""

    def test_rien_n_est_paye_sans_avoir_ete_fait(self):
        dice, states = random.Random(11), dict.fromkeys(TEAM, VETERAN)
        desk, asked, accepted = Desk(TABLES), Counter(), Counter()
        work, team, returned, paid = {}, {}, Counter(), Counter()  # le registre : actions, équipe, retours, paies
        for number in range(RULES["opens_week"], 53):
            desk = desk.open(week(number, cindre_wound="cindre_fallen"))
            work = {k: n for k, n in work.items() if any((r.mission, r.people[0]) == k for r in desk.runs)}
            for _ in range(70):
                command = dice.choices(("start", "advance", "finish", "leave"), (4, 10, 4, 1))[0]
                mission_id = dice.choice([*desk.boards[number], *(r.mission for r in desk.runs for _ in range(3))])
                run = next((r for r in desk.runs if r.mission == mission_id), None)
                people = run.people if run and command != "start" and dice.random() < .8 else dice.choices(TEAM, k=dice.randint(1, 5))
                if command == "start" and dice.random() < .8:
                    people = dice.sample(TEAM, MISSIONS[mission_id]["party"])
                scene = {**MISSIONS, **DATA["meetings"]}[run.scene if run else mission_id]
                asked[command] += 1
                try:
                    if command == "start":
                        new = desk.start(mission_id, people, states)
                        key = mission_id, people[0]
                        self.assertEqual(len(set(people)), len(people))
                        work[key], team[key] = 0, (number, set(people))
                    elif command == "advance":
                        count = run.count if run and dice.random() < .8 else dice.randint(-1, 5)
                        new = desk.advance(mission_id, people, count)
                        key = next(k for k in work if k[0] == mission_id and set(people) <= team[k][1])
                        self.assertGreaterEqual(len(set(people)), MISSIONS[mission_id]["party"])
                        self.assertEqual(count, work[key])
                        work[key] += 1
                    elif command == "leave":
                        new = desk.leave(mission_id, people[0])
                        key = next(k for k in work if k[0] == mission_id and people[0] in team[k][1])
                        count, (began, members) = work.pop(key), team.pop(key)
                        members = members - {people[0]}
                        if members and (count == MISSIONS[mission_id]["count"] or len(members) >= MISSIONS[mission_id]["party"]):
                            key = mission_id, next(r.people[0] for r in new.runs if r.mission == mission_id and set(r.people) == members)
                            work[key], team[key] = count, (began, members)
                    else:
                        new, after = desk.finish(mission_id, {who: dice.choice(scene["answers"])["id"] for who in people}, states)
                        key = next(k for k in work if k[0] == mission_id and set(people) == team[k][1])
                        self.assertEqual(work.pop(key), MISSIONS[mission_id]["count"])
                        began, members = team.pop(key)
                        for who in members:
                            due = not returned[who, mission_id, began] and paid[who, number] < RULES["paid_per_week"]
                            returned[who, mission_id, began] = 1
                            paid[who, number] += due
                            self.assertEqual(after[who].gold - states[who].gold, worth(mission_id) * due)
                        states |= after
                except StoryError:
                    continue
                desk = new
                accepted[command] += 1
                self.assertEqual({(r.mission, frozenset(r.people)): r.count for r in desk.runs},
                                 {(k[0], frozenset(team[k][1])): n for k, n in work.items()})
        self.assertEqual({who: len(desk.log(who).done) for who in TEAM}, {who: sum(k[0] == who for k in returned) for who in TEAM})
        for command, number in asked.items():
            self.assertGreater(accepted[command], 30, command)
            self.assertGreater(number - accepted[command], 10, command)
