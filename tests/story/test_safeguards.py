"""Un essai par défaut trouvé à la relecture : chacun échoue si le défaut revient."""
import unittest

from tools.story.data import StoryError
from tools.story.engine import World
from tools.story.explore import week_of
from tools.story.missions import EXAMPLE, SEED_BYTES, Board

from .test_story import DATA, Erreurs, step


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
