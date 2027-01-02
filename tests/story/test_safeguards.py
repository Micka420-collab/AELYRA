"""Un essai par défaut trouvé à la relecture : chacun échoue si le défaut revient."""
import copy
import unittest
from dataclasses import replace

from tools.story.data import StoryError
from tools.story.engine import Progress, State, Story, World
from tools.story.explore import week_of
from tools.story.missions import EXAMPLE, SEED_BYTES, Board

from .test_story import DATA, LATE, STORY, Erreurs, play, step


def at(quest_id, step_id, count=0, **who):
    """Une personne arrêtée sur cette étape."""
    return State(**{"voie": "Kwang", "level": 60} | who, active=((quest_id, Progress(step_id, count)),))


class Calendrier(unittest.TestCase):
    def test_chaque_jour_de_l_annee_a_sa_semaine(self):
        weeks = [week_of(day) for day in range(1, 367)]
        self.assertEqual((weeks[0], weeks[6], weeks[7], weeks[363], weeks[364], weeks[365]), (1, 1, 2, 52, 52, 52))
        self.assertEqual(weeks, sorted(weeks))
        self.assertEqual({World(week=w).week for w in weeks}, set(range(1, 53)))
        for day in (0, -1, 367, True, 1.5, "7", None):
            with self.subTest(day=day), self.assertRaisesRegex(StoryError, "Jour hors de l'année"):
                week_of(day)


class ErreursDeCalendrier(Erreurs):
    def test_un_vote_ne_se_saute_jamais(self):
        for choice in DATA["choices"].values():
            event = choice["event_id"]
            with self.subTest(event):
                self.broken(lambda d: d["events"][event].update(activation="calendar_or_skip_if_arc_not_ready", fallback="archive_after_arc_activation"),
                            f'{choice["id"]} : un vote ne se saute jamais')
        self.each([
            (lambda d: d["events"]["e_14"].update(fallback="archive_after_arc_activation"), "e_14 : activation inconnue, ou sans son recours"),
            (lambda d: d["events"]["e_01"].update(activation="quand_on_veut"), "e_01 : activation inconnue"),
            (lambda d: d["events"]["e_14"].update(quest_ids=[]), "ne cite pas la quête du vote"),
        ])


class ErreursDeRecompense(Erreurs):
    def test_une_recompense_reste_dans_ses_bornes(self):
        self.each([
            (lambda d: d["quests"]["q_bell"].update(reward_gold=5000), "q_bell : 5000 or, le chapitre en donne 60 au plus"),
            (lambda d: d["quests"]["q_bell"]["reward_items"].append("rebirth_seal"), "q_bell : rebirth_seal est trop rare"),
            (lambda d: d["quests"]["q_bell"].update(reward_items=["jade_shard"] * 50), "q_bell : trop d'objets"),
            (lambda d: d["quests"]["q_bell"].update(reward_items=["jade_shard"] * 3), "q_bell : trop d'objets, ou trop de fois le même"),
            (lambda d: d["items"]["travel_cloak"].update(rarity="rare"), "travel_cloak, l'équipement d'une quête reste ordinaire"),
            (lambda d: step(d, "q_bell", 1).update(count=300), "q_bell : plus de 13 fois la même action"),
        ])

    def test_un_niveau_reste_dans_la_fourchette_de_son_chapitre(self):
        self.each([
            (lambda d: d["quests"]["q_bell"].update(min_level=9), "q_bell : niveau 9 hors de la fourchette 1 à 3"),
            (lambda d: d["chapters"]["ch3_storm_of_oaths"].pop("level_exceptions"), "q_raid : niveau 20 hors de la fourchette 5 à 6"),
            (lambda d: d["chapters"]["ch3_storm_of_oaths"]["level_exceptions"].update(q_raid=""), "exception de niveau sans quête ou sans raison"),
            (lambda d: d["chapters"]["ch1_still_night"].update(level_exceptions={"q_bell": "pour voir"}), "q_bell .* ou exception inutile"),
            (lambda d: d["chapters"]["ch8_what_we_remember"].update(levels=[15, 22]), "aucune quête n'atteint une borne"),
        ])


class Actions(unittest.TestCase):
    """Un message ne vaut qu'une fois, pour l'action qu'il nomme, et un effort ne se paie qu'une fois."""

    def refused(self, reason, state, quest_id, step_id, option=None, world=LATE, count=0, party=1):
        with self.assertRaises(StoryError) as caught:
            STORY.report(state, quest_id, step_id, option, world, count, party)
        self.assertEqual(str(caught.exception), reason)

    def test_une_action_rejouee_ou_devancee_ne_compte_pas(self):
        late = "Action déjà comptée ou pas encore attendue"
        once = STORY.report(at("q_under_orea", "ash_guards"), "q_under_orea", "ash_guards", count=0)
        self.assertEqual(once.progress("q_under_orea"), Progress("ash_guards", 1))
        for count in (0, 2, -1, True, "1", 1.0, None):
            with self.subTest(count=count):
                self.refused(late, once, "q_under_orea", "ash_guards", count=count)
        twice = STORY.report(once, "q_under_orea", "ash_guards", count=1)
        last = STORY.report(twice, "q_under_orea", "ash_guards", count=2)
        self.assertEqual(last.progress("q_under_orea"), Progress("estran"))
        self.refused("Étape déjà franchie ou pas encore atteinte", last, "q_under_orea", "ash_guards", count=2)
        self.refused(late, last, "q_under_orea", "estran", "leave_estran", count=3)

    def test_un_combat_de_raid_demande_l_equipe_annoncee(self):
        for quest_id, step_id, after in (("q_raid", "keeper", "return_names"), ("q_heart", "keeper", "casket")):
            state = at(quest_id, step_id)
            for party in (0, 1, 3, True, "4", 4.0, None):
                with self.subTest(quest_id, party=party):
                    self.refused("Équipe trop petite", state, quest_id, step_id, party=party)
            for party in (4, 8):
                self.assertEqual(STORY.report(state, quest_id, step_id, party=party).progress(quest_id), Progress(after))
        self.assertEqual(STORY.report(at("q_raid", "gather"), "q_raid", "gather").progress("q_raid"), Progress("faces"), "on parle sans attendre les autres")

    def test_des_quetes_jumelles_ne_paient_qu_une_fois(self):
        """Changer de camp ouvre la quête de l'autre camp. Elle se joue, elle se retient, et elle ne rapporte plus rien."""
        quests, scripts = copy.deepcopy((DATA["quests"], DATA["scripts"]))
        for name in ("q_oath_join", "q_free_join"):
            scripts[name]["world"] = {"chain_evidence": 1}
        story = Story(quests, scripts)

        def whole(state, quest_id):
            state = story.start(state, quest_id)
            while quest_id not in state.done:
                here, options = story.step(state, quest_id), story.options(state, quest_id)
                state = story.report(state, quest_id, here["id"], options[0]["id"] if options else None, count=state.progress(quest_id).count)
            return state

        first = whole(State(voie="Yin", level=60, lean="oathkeepers", done=frozenset({"q_still_night"})), "q_oath_join")
        self.assertEqual((first.gold, first.contributions), (26, (("chain_evidence", 1),)))
        self.assertTrue(first.items)
        other = replace(first, lean="unbound")
        self.assertEqual((story.paid(other, "q_oath_join"), story.paid(other, "q_free_join"), story.paid(other, "q_kwang_vow")), (True, False, True))
        second = whole(other, "q_free_join")
        self.assertLess(first.flags | first.done, second.flags | second.done)
        self.assertEqual((second.gold, second.items, second.contributions), (first.gold, first.items, first.contributions))

    def test_une_etape_refermee_laisse_sa_place(self):
        """Le camp a changé ailleurs : l'étape de l'ancien camp se refuse, et la quête reprend à celle du nouveau."""
        state = at("q_under_orea", "oath_door", lean="unbound")
        self.refused("Étape refermée : le monde a changé", state, "q_under_orea", "oath_door")
        self.assertEqual(STORY.refresh(state).progress("q_under_orea"), Progress("crew_tunnel"))
        still = at("q_under_orea", "ash_guards", 2, lean="unbound")
        self.assertEqual(STORY.refresh(still), still, "une étape ouverte garde son compteur")

    def test_chaque_refus_de_commencer(self):
        ready = State(voie="Yin", level=60, done=frozenset({"q_quay_murmurs", "q_bell"}))
        self.assertIsNone(STORY.refusal(ready, "q_tide_child"))
        for reason, state, quest_id, world in (
            ("Quête inconnue", ready, "q_nulle_part", LATE),
            ("Quête déjà terminée", replace(ready, done=ready.done | {"q_tide_child"}), "q_tide_child", LATE),
            ("Quête déjà commencée", STORY.start(ready, "q_tide_child"), "q_tide_child", LATE),
            ("Étape précédente manquante", replace(ready, done=frozenset({"q_bell"})), "q_tide_child", LATE),
            ("Niveau insuffisant", replace(ready, level=1), "q_tide_child", LATE),
            ("Quête pas encore ouverte", ready, "q_tide_child", World(week=2)),
            ("Le serveur n'a pas encore tranché", replace(ready, done=frozenset({"q_oaths"})), "q_first_step", LATE),
            ("Cette quête suit un autre choix", replace(ready, done=frozenset({"q_still_night"})), "q_oath_join", LATE),
        ):
            with self.subTest(reason):
                self.assertEqual(STORY.refusal(state, quest_id, world), reason)
                with self.assertRaisesRegex(StoryError, reason):
                    STORY.start(state, quest_id, world)

    def test_chaque_refus_d_avancer(self):
        rope = at("q_kwang_vow", DATA["scripts"]["q_kwang_vow"]["steps"][0]["id"])
        first = rope.progress("q_kwang_vow").step
        self.refused("Quête non commencée", State(voie="Kwang"), "q_bell", "clue")
        self.refused("Quête en pause : elle appartient à une autre voie", replace(rope, voie="Yin"), "q_kwang_vow", first)
        self.assertNotEqual(STORY.report(rope, "q_kwang_vow", first).progress("q_kwang_vow"), rope.progress("q_kwang_vow"))
        self.refused("Étape déjà franchie ou pas encore atteinte", rope, "q_kwang_vow", "ailleurs")
        choice = at("q_tide_child", "entrust")
        for option in (None, "nulle_part", "", 3):
            with self.subTest(option=option):
                self.refused("Choix indisponible", choice, "q_tide_child", "entrust", option)
        self.refused("Cette étape n'attend aucun choix", rope, "q_kwang_vow", first, "entrust_idran")


class ErreursDeChoix(Erreurs):
    def test_un_choix_ne_peut_pas_se_refaire(self):
        """Une étape réservée se rejoue quand on change de camp : un choix posé là se referait, et ses effets avec."""
        self.broken(lambda d: step(d, "q_under_orea", 6).update(when={"lean": ["none"]}), "q_under_orea.estran : un choix réservé pourrait se refaire")

    def test_une_replique_impossible_se_voit(self):
        """Une marque posée dans une quête que la ville n'a jamais ouverte ne peut pas coexister avec l'issue d'en face."""
        def line(d, **when):
            step(d, "q_second_veil", 0)["dialogue"].append({"id": "l99", "speaker": "narrator", "text": "Une phrase que personne n’entendra, puisque la ville a choisi autre chose.", "when": when})
        self.broken(lambda d: line(d, flag=["ramp_build"], outcome=["cindre_freed"]), r"q_second_veil\.\w+\.l99 : réplique inatteignable")
        self.broken(lambda d: line(d, flag=["ramp_build"], not_outcome=["cindre_fallen"]), r"q_second_veil\.\w+\.l99 : réplique inatteignable")


class ErreursDeJournal(Erreurs):
    def test_chaque_reecriture_peut_s_afficher(self):
        def first(d):
            d["scripts"]["q_second_veil"]["summary_after"].insert(0, {"text": "Une année a passé.", "when": None})

        def hidden(d):
            d["scripts"]["q_second_veil"]["summary_after"].append({"text": "Une année a passé.", "when": None})
        self.each([(first, "q_second_veil : journal, une réécriture sans condition doit rester la dernière"),
                   (hidden, "q_second_veil : journal, réécriture que personne ne lira")])


class Graine(unittest.TestCase):
    def test_une_graine_courte_est_refusee(self):
        def board(seed): return Board(DATA["missions"], DATA["meetings"], DATA["mission_rules"], seed)
        for seed in ("", "essai", "x" * (SEED_BYTES - 1), 7, None, b"x" * 32):
            with self.subTest(seed=seed), self.assertRaisesRegex(StoryError, "Graine du tableau trop courte"):
                board(seed)
        self.assertEqual([board(s).seed for s in (EXAMPLE, "x" * SEED_BYTES)], [EXAMPLE, "x" * SEED_BYTES])


if __name__ == "__main__":
    unittest.main()
