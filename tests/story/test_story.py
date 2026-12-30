import copy
import unittest

from tools.story import check as checks
from tools.story.engine import LEANS, VOIES, State, Story, StoryError, resolve_choice

DATA = checks.load()
STORY = Story(DATA["quests"], DATA["scripts"])
MAIN = [q for q in ("q_first", "q_veil_orea", "q_quay_murmurs", "q_bell", "q_tide_child",
                    "q_three_lies", "q_under_orea", "q_still_night")]


def play(state, quest_id, picks=None, trace=None):
    state = STORY.start(state, quest_id)
    while quest_id not in state.done:
        step = STORY.step(state, quest_id)
        if trace is not None:
            trace.append(step["id"])
        options = [o["id"] for o in STORY.options(state, quest_id)]
        pick = next((o for o in options if o in (picks or ())), options[0]) if options else None
        state = STORY.report(state, quest_id, step["id"], pick)
    return state


def chapter(voie, picks=(), extra=()):
    state = State(voie=voie, level=3)
    for quest_id in MAIN:
        if quest_id == "q_under_orea":
            for side in extra:
                state = play(state, side, picks)
        state = play(state, quest_id, picks)
    return state


class Donnees(unittest.TestCase):
    def test_validation_et_parcours_exhaustif(self):
        checks.run(DATA)

    def broken(self, edit, message):
        data = copy.deepcopy(DATA)
        edit(data)
        with self.assertRaisesRegex(StoryError, message):
            checks.run(data)

    def test_chaque_controle_detecte_son_erreur(self):
        def step(d, q, i): return d["scripts"][q]["steps"][i]
        cases = [
            (lambda d: step(d, "q_bell", 0).update(npc_id="inconnu"), "PNJ inconnu"),
            (lambda d: step(d, "q_bell", 0).update(zone_id="nulle_part"), "zone inconnue"),
            (lambda d: step(d, "q_under_orea", 0).update(risk_notice=False), "risque non annoncé"),
            (lambda d: d["quests"]["q_bell"].update(choices=["share_clue"]), "choix différents"),
            (lambda d: step(d, "q_bell", 0)["dialogue"][0].update(text="x" * 181), "181 caractères"),
            (lambda d: step(d, "q_bell", 0)["dialogue"][0].update(text="{dragon}"), "jeton inconnu"),
            (lambda d: step(d, "q_bell", 0)["dialogue"][0].update(when={"flag": ["jamais"]}), "jamais posé"),
            (lambda d: step(d, "q_bell", 0)["dialogue"][0].update(when={"lune": ["pleine"]}), "condition mal formée"),
            (lambda d: step(d, "q_bell", 0)["dialogue"][0].update(when={"flag": ["spoke_oath"]}), "réplique inatteignable"),
            (lambda d: step(d, "q_three_lies", 1).update(when={"flag": ["spoke_oath"]}), "étape inatteignable"),
            (lambda d: d["scripts"]["q_still_night"]["reward_variants"].pop(), "0 variantes"),
            (lambda d: d["items"]["banner_oath"].update(rarity="legendary"), "valeur différente"),
            (lambda d: d["world"].pop("chain_evidence"), "variable de monde inconnue"),
            (lambda d: d["choices"]["storm_of_oaths"].update(vote_bound_to_faction=True), "vote doit rester libre"),
            (lambda d: d["choices"]["storm_of_oaths"].update(tie_outcome="district_saved",
                                                             empty_outcome="nulle_part"), "issue inconnue"),
            (lambda d: d["quests"]["q_veil_orea"].update(requires=["q_still_night"]), "impossible à atteindre"),
        ]
        for edit, message in cases:
            with self.subTest(message=message):
                self.broken(edit, message)

    def test_le_nom_primordial_tient_dans_tous_les_dialogues(self):
        checks.check_texts(DATA["scripts"], DATA["lexicon"]["alternatives"])


class Journal(unittest.TestCase):
    def test_reprend_les_quetes_du_journal(self):
        attendu = {
            "La voile d’Oréa": "main", "Les murmures du quai": "main",
            "Un thé pour le capitaine": "side", "Le collectionneur de cartes": "side",
            "Les hauteurs d’Oréa": "exploration", "Échos des lanternes": "exploration"}
        reel = {DATA["quests"][q]["title"]: s["journal"] for q, s in DATA["scripts"].items()}
        self.assertEqual(attendu, {t: reel.get(t) for t in attendu})

    def test_murmures_du_quai_comme_sur_l_image(self):
        script, row = DATA["scripts"]["q_quay_murmurs"], DATA["quests"]["q_quay_murmurs"]
        visibles = [s["objective"] for s in script["steps"] if not s["journal_hidden"]]
        self.assertEqual(visibles, ["Parler au gardien du quai", "Fouiller les anciens entrepôts"])
        self.assertEqual(sorted(row["reward_items"]), ["jade_shard", "jade_shard", "quay_map"])


class Parcours(unittest.TestCase):
    def test_chaque_voie_decouvre_son_propre_mensonge(self):
        attendu = {"Kwang": ({"order_vault", "order_master"}, "cut_page"),
                   "Yin": ({"wind_post", "wind_answer"}, "wind_bell"),
                   "Voyageur": ({"linked_charts", "eighth_port"}, "linked_chart")}
        propres = set().union(*(e for e, _ in attendu.values()))
        for voie, (etapes, objet) in attendu.items():
            state, trace = State(voie=voie, level=3), []
            for quest_id in MAIN[:6]:
                state = play(state, quest_id, trace=trace)
            self.assertEqual(set(trace) & propres, etapes)
            self.assertIn(objet, state.items)

    def test_toute_voie_peut_defendre_toute_conviction(self):
        choix = {"swear_oath": ("oathkeepers", "banner_oath"), "heed_abyss": ("abyss_heirs", "banner_abyss"),
                 "break_chains": ("unbound", "banner_unbound"), "wait_and_see": ("none", "banner_blank")}
        self.assertEqual({lean for lean, _ in choix.values()}, set(LEANS))
        for voie in VOIES:
            for option, (lean, banniere) in choix.items():
                fin = chapter(voie, [option])
                self.assertEqual((fin.lean, fin.items[-1]), (lean, banniere))

    def test_la_confiance_accordee_ne_verrouille_pas_la_conviction(self):
        self.assertEqual(chapter("Yin", ["entrust_idran", "break_chains"]).lean, "unbound")

    def test_estran_retrouve_son_nom_seulement_si_on_l_a_cherche(self):
        self.assertNotIn("estran_named", chapter("Kwang", ["name_estran"]).flags)
        self.assertIn("estran_named", chapter("Kwang", ["name_estran"], ["q_erased_names"]).flags)


class Autorite(unittest.TestCase):
    def test_refus_sans_effet(self):
        state = State(voie="Yin")
        for quest_id in ("q_veil_orea", "inconnue"):
            with self.assertRaises(StoryError):
                STORY.start(state, quest_id)
        started = STORY.start(state, "q_first")
        for step, option in (("origin", "guard"), ("chest", "guard"), ("nulle_part", None)):
            with self.assertRaises(StoryError):
                STORY.report(started, "q_first", step, option)
        self.assertEqual(started, STORY.start(state, "q_first"))
        with self.assertRaises(StoryError):
            STORY.start(started, "q_first")

    def test_un_message_rejoue_ne_paie_pas_deux_fois(self):
        fin = play(State(voie="Yin"), "q_first")
        self.assertEqual(fin.items.count("molt_canteen"), 1)
        with self.assertRaises(StoryError):
            STORY.report(fin, "q_first", "origin", "guard")
        with self.assertRaises(StoryError):
            STORY.start(fin, "q_first")

    def test_option_cachee_refusee(self):
        state = chapter_until_estran()
        with self.assertRaisesRegex(StoryError, "Choix indisponible"):
            STORY.report(state, "q_under_orea", "estran", "name_estran")

    def test_niveau_requis(self):
        state = play(play(play(play(State(voie="Yin"), "q_first"), "q_veil_orea"), "q_quay_murmurs"), "q_bell")
        with self.assertRaisesRegex(StoryError, "Niveau insuffisant"):
            STORY.start(state, "q_tide_child")

    def test_changer_de_voie_ne_bloque_jamais(self):
        for depart in VOIES:
            for arrivee in VOIES:
                for avance in range(4):
                    state = State(voie=depart, level=3)
                    for quest_id in MAIN[:5]:
                        state = play(state, quest_id)
                    state = STORY.start(state, "q_three_lies")
                    for _ in range(avance):
                        state = STORY.report(state, "q_three_lies", STORY.step(state, "q_three_lies")["id"])
                    state = STORY.change_voie(state, arrivee)
                    while "q_three_lies" not in state.done:
                        self.assertTrue(STORY.lines(state, "q_three_lies"))
                        state = STORY.report(state, "q_three_lies", STORY.step(state, "q_three_lies")["id"])
                    self.assertEqual(state.items.count("memory_thread"), 1)


def chapter_until_estran():
    state = State(voie="Kwang", level=3)
    for quest_id in MAIN[:6]:
        state = play(state, quest_id)
    state = STORY.start(state, "q_under_orea")
    while STORY.step(state, "q_under_orea")["id"] != "estran":
        state = STORY.report(state, "q_under_orea", STORY.step(state, "q_under_orea")["id"])
    return state


class Tempete(unittest.TestCase):
    storm = DATA["choices"]["storm_of_oaths"]

    def vote(self, *ballots):
        result = resolve_choice(self.storm, ballots)
        return result["outcome"], result["reason"]

    def test_les_quatre_sorts_du_quartier(self):
        self.assertEqual(self.vote(("a", "hold_anchor", 3)), ("district_saved", "majority"))
        self.assertEqual(self.vote(("a", "ask_titan", 3)), ("district_moved", "majority"))
        self.assertEqual(self.vote(("a", "open_way", 3)), ("district_deep_port", "majority"))
        self.assertEqual(self.vote(("a", "open_way", 0)), ("district_flooded", "unready"))

    def test_serveur_vide_egalite_et_abstention(self):
        self.assertEqual(self.vote(), ("district_saved", "empty"))
        self.assertEqual(self.vote(("a", "hold_anchor", 3), ("b", "open_way", 3)), ("district_moved", "tie"))
        self.assertEqual(self.vote(("a", None, 3)), ("district_moved", "tie"))

    def test_seuil_exact(self):
        # Cinq personnes, objectif 15, seuil 60 % : 9 suffit, 8 non.
        neuf = [(i, "open_way", 3 if i < 3 else 0) for i in range(5)]
        self.assertEqual(self.vote(*neuf)[1], "majority")
        neuf[0] = (0, "open_way", 2)
        self.assertEqual(self.vote(*neuf)[1], "unready")

    def test_jouer_beaucoup_ne_donne_pas_plus_de_voix(self):
        votes = [("acharné", "open_way", 10_000), ("b", "hold_anchor", 3), ("c", "hold_anchor", 3)]
        self.assertEqual(self.vote(*votes), ("district_saved", "majority"))
        self.assertEqual(resolve_choice(self.storm, votes)["prepared"], 11)

    def test_l_ordre_des_bulletins_ne_change_rien(self):
        votes = [(i, ("hold_anchor", "ask_titan", "open_way")[i % 3 if i < 99 else 1], i % 6) for i in range(100)]
        self.assertEqual(resolve_choice(self.storm, votes), resolve_choice(self.storm, votes[::-1]))

    def test_bulletins_invalides(self):
        for ballots in ([("a", "hold_anchor", 1)] * 2, [("a", "autre", 1)],
                        [("a", None, -1)], [("a", None, True)], [("a", None, 1.5)]):
            with self.assertRaises(StoryError):
                resolve_choice(self.storm, ballots)


if __name__ == "__main__":
    unittest.main()
