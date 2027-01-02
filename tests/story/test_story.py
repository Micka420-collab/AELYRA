import copy
import random
import unittest
from dataclasses import replace

from tools.story import check as checks
from tools.story import texts
from tools.story.data import DUNGEON, MEETING, MISSION, RUIN, StoryError, dumps, fill, fill_script, load_scripts, strip, strip_script
from tools.story.dungeons import visit
from tools.story.engine import LEANS, VOIES, State, Story, World, resolve_choice
from tools.story.explore import Graph, closing_weeks, play_year, world_at
from tools.story.missions import Board, Entry, Log, settle
from tools.story.render import FOLDER, pages
from tools.story.ruins import explore, honor, last_days, notebook

DATA = checks.load()
STORY = Story(DATA["quests"], DATA["scripts"])
LATE = World()
CHAPTER_ONE = ["q_first", "q_veil_orea", "q_quay_murmurs", "q_bell", "q_tide_child",
               "q_three_lies", "q_under_orea", "q_still_night"]


def act(state, quest_id, option=None, world=LATE):
    """Une action de l'étape en cours, avec le compteur que l'écran montre et l'équipe que la quête demande."""
    return STORY.report(state, quest_id, STORY.step(state, quest_id)["id"], option, world,
                        state.progress(quest_id).count, DATA["quests"][quest_id]["group_min"])


def play(state, quest_id, picks=(), trace=None, world=LATE):
    def pick(_, step, options):
        ids = [o["id"] for o in options]
        return next((i for i in ids if i in picks), ids[0])
    state = STORY.start(state, quest_id, world)
    while quest_id not in state.done:
        step = STORY.step(state, quest_id)
        if trace is not None:
            trace.append(step["id"])
        option = pick(quest_id, step, STORY.options(state, quest_id, world)) if step["options"] else None
        state = act(state, quest_id, option, world)
    return state


def chapter_one(voie, picks=(), extra=(), until=None):
    state = State(voie=voie, level=60)
    for quest_id in CHAPTER_ONE:
        if quest_id == until:
            break
        if quest_id == "q_under_orea":
            for side in extra:
                state = play(state, side, picks)
        state = play(state, quest_id, picks)
    return state


def step(d, q, i):
    return d["scripts"][q]["steps"][i]


def line(d, **change):
    step(d, "q_bell", 0)["dialogue"][0].update(change)


class Erreurs(unittest.TestCase):
    """Chaque contrôle doit voir l'erreur qu'il est là pour voir."""

    def broken(self, edit, message):
        data = copy.deepcopy(DATA)
        edit(data)
        with self.assertRaisesRegex(StoryError, message):
            checks.run(data)

    def each(self, cases):
        for edit, message in cases:
            with self.subTest(message=message):
                self.broken(edit, message)


class ErreursDeQuete(Erreurs):
    def test_quetes_et_textes(self):
        self.each([
            (lambda d: step(d, "q_bell", 0).update(npc_id="inconnu"), "PNJ inconnu"),
            (lambda d: step(d, "q_bell", 0).update(zone_id="nulle_part"), "zone inconnue"),
            (lambda d: step(d, "q_under_orea", 0).update(risk_notice=False), "risque non annoncé"),
            (lambda d: d["quests"]["q_bell"].update(choices=["share_clue"]), "choix différents"),
            (lambda d: d["quests"]["q_bell"].update(status="outline_not_scripted"), "Statut et script en désaccord"),
            (lambda d: line(d, text="x" * 181), "181 caractères"),
            (lambda d: line(d, text="{dragon}"), "jeton inconnu"),
            (lambda d: line(d, text="Il a dit « non."), "guillemets non fermés"),
            (lambda d: line(d, text="Tu es enfin arrivé."), "genre du personnage"),
            (lambda d: line(d, text="Le garde t’a suivi jusqu’ici."), "genre du personnage"),
            (lambda d: line(d, speaker="mahe", text="Je suis resté là tout l’hiver."), "suppose un genre"),
            (lambda d: line(d, text="Vadrille est assis sur la malle."), "suppose un genre"),
            (lambda d: line(d, text=step(d, "q_veil_orea", 0)["dialogue"][0]["text"]), "même réplique"),
            (lambda d: line(d, when={"flag": ["jamais"]}), "jamais posé"),
            (lambda d: line(d, when={"lune": ["pleine"]}), "condition mal formée"),
            (lambda d: line(d, when={"flag": ["spoke_oath"]}), "posé seulement plus tard"),
            (lambda d: line(d, when={"outcome": ["district_saved"]}), "avant le choix du serveur"),
            (lambda d: step(d, "q_three_lies", 1).update(when={"flag": ["clue_kept"], "not_flag": ["clue_kept"]}), "étape inatteignable"),
            (lambda d: d["scripts"]["q_still_night"]["reward_variants"].pop(), "0 variantes"),
            (lambda d: d["items"]["banner_oath"].update(rarity="legendary"), "valeur différente"),
            (lambda d: d["world"].pop("chain_evidence"), "variable de monde inconnue"),
            (lambda d: d["choices"]["storm_of_oaths"].update(vote_bound_to_faction=True), "vote doit rester libre"),
            (lambda d: d["choices"]["storm_of_oaths"].update(tie_outcome="district_saved", empty_outcome="nulle_part"), "issue inconnue"),
            (lambda d: d["quests"]["q_veil_orea"].update(requires=["q_still_night"]), "tournent en rond"),
            (lambda d: d["scripts"]["q_bell"].update(opens_week=9), "semaine hors du chapitre"),
            (lambda d: d["scripts"]["q_quay_murmurs"].update(opens_week=4), "s'ouvre avant son prérequis"),
            (lambda d: d["scripts"]["q_oath_join"].update(when={"lean": ["unbound"]}), "exactement une quête"),
            (lambda d: d["quests"]["q_oath_join"].update(reward_gold=1), "récompenses inégales"),
            (lambda d: d["quests"]["q_lauze"].update(requires=["q_oath_join"]), "que tout le monde ne peut pas faire"),
            (lambda d: d["names"]["briac"].update(flag="name_personne"), "aucune quête ne rend ce nom"),
            (lambda d: (d["story_requests"].pop("faceless_archivist"), d["creatures"].pop("faceless_archivist")), "Adversaire sans fiche ni demande"),
        ])

    def test_un_silence_est_detecte(self):
        def edit(data):
            for x in data["scripts"]["q_bell"]["steps"][0]["dialogue"]:
                x["when"] = {"voie": ["Kwang"]}
        self.broken(edit, "aucune réplique pour Yin")

    def test_un_silence_est_detecte_meme_entre_plusieurs_choix(self):
        def edit(data):
            step = next(x for x in data["scripts"]["q_breach"]["steps"] if x["id"] == "muster")
            step["dialogue"] = [x for x in step["dialogue"] if x["when"] in ({"flag": ["ninth_wait"]}, {"flag": ["turn_year"]})]
        self.broken(edit, r"q_breach.muster : aucune réplique")

    def test_un_choix_oublie_est_detecte(self):
        def edit(data):
            for script in data["scripts"].values():
                for step in script["steps"]:
                    step["dialogue"] = [x for x in step["dialogue"] if x["when"] != {"flag": ["ring_school"]}]
        self.broken(edit, "rien ne rappelle jamais.*ring_school")


class ErreursDeDonjon(Erreurs):
    def test_donjons(self):
        self.each([
            (lambda d: d["dungeons"].pop("dg_breach"), "Donjon sans quête ou sans histoire"),
            (lambda d: d["dungeons"]["dg_breach"].update(opens_week=49), "ne s'ouvre pas avec sa quête"),
            (lambda d: d["dungeons"]["dg_low_sluices"]["bosses"].pop(), "un seul boss"),
            (lambda d: d["dungeons"]["dg_breach"].update(title="Un autre couloir"), "absent de dungeons.json, ou sous un autre nom"),
            (lambda d: d["dungeons"]["dg_underways"]["bosses"][0].update(name="Le Casque bleu"), "red_helm sans fiche, ou sous un autre nom"),
            (lambda d: d["dungeons"]["dg_breach"]["bosses"][0].update(quest_name=None), "first_knock sans fiche, ou sous un autre nom"),
            (lambda d: d["dungeons"]["dg_underways"]["bosses"][0].update(quest_name="Le Casque rouge"), "deux fois le même nom"),
            (lambda d: d["story_requests"]["rust_knot"].update(name="La Rouille"), "Demande sous un autre nom : .*rust_knot"),
            (lambda d: d["mounts"][0].update(name="Rocher"), "Demande sous un autre nom : .*mount_cliff_mounter_first"),
            (lambda d: d["dungeons"]["dg_low_sluices"]["secrets"][0].update(word="cela"), "le mot caché dépend d'un choix"),
            (lambda d: d["dungeons"]["dg_breach"]["bosses"][0]["end"][0].update(when={"flag": ["jamais"]}), "marqueur jamais posé"),
            (lambda d: d["dungeons"]["dg_breach"]["bosses"][0]["end"][0].update(when={"flag": ["knock_answered"]}), "aucune réplique"),
            (lambda d: d["dungeons"]["dg_breach"]["rooms"][0]["dialogue"][0].update(when={"undecided": ["storm_of_oaths"]}), "toujours tranché"),
            (lambda d: d["dungeons"]["dg_breach"].update(solo="Tu es enfin arrivé."), "genre du personnage"),
            (lambda d: d["dungeons"]["dg_breach"].update(solo=step(d, "q_bell", 0)["dialogue"][0]["text"]), "même réplique"),
        ])


class ErreursDeMission(Erreurs):
    def test_missions_et_rencontres(self):
        self.each([
            (lambda d: d["missions"]["m_sail_hands"].update(reward_items=["echo_shard"]), "m_sail_hands : récompense"),
            (lambda d: d["missions"]["m_sail_hands"].update(reward_items=["living_fiber"] * 2), "équipe ou nombre d'objets"),
            (lambda d: d["missions"]["m_sail_hands"].update(zone_id="halmyre", min_level=17), "n'a pas encore ouvert ce lieu"),
            (lambda d: d["missions"]["m_sail_hands"].update(npc_id="mirel"), "tout le monde a oublié"),
            (lambda d: d["missions"]["m_lamp_oil"].update(weeks=[2, 52]), "ou trop tardive"),
            (lambda d: d["missions"]["m_sail_hands"].update(when={"voie": ["Yin"]}), "commun à tous"),
            (lambda d: d["missions"]["m_sail_hands"]["answers"][0].update(again=[]), "donne des nouvelles, et toujours"),
            (lambda d: d["missions"]["m_sail_hands"]["answers"][0].update(label="J’y suis allé"), "suppose un genre"),
            (lambda d: d["missions"]["m_sail_hands"]["offer"][0].update(speaker="personne"), "locuteur inconnu"),
            (lambda d: d["missions"].pop("m_two_buckets") and [d["missions"].pop(i) for i, m in list(d["missions"].items()) if m["party"] == 2], "pas assez de missions"),
            (lambda d: d["meetings"].clear(), "pas assez de rencontres"),
            (lambda d: d["mission_rules"].update(rest_weeks=12), "pas assez de missions"),
        ])


class ErreursDeRuine(Erreurs):
    def test_ruines(self):
        self.each([
            (lambda d: d["ruins"]["ruin_fold_04"].update(day=7), "un jour manque"),
            (lambda d: d["ruin_rules"].update(step="sisters"), "un jour manque"),
            (lambda d: d["ruins"].pop("ruin_molt_05"), "une seule pierre doit rester vide"),
            (lambda d: d["ruins"]["ruin_fold_04"].update(by="clervie"), "n'annonce pas son jour"),
            (lambda d: d["ruins"]["ruin_fold_04"].update(zone_id="nulle_part"), "lieu ou main inconnus"),
            (lambda d: d["ruins"]["ruin_fold_04"]["told"][0].update(speaker="mirel"), "tout le monde la connaît"),
            (lambda d: d["ruins"]["ruin_ash_04"]["sense"][0]["when"]["voie"].append("Yin"), "une seule voie"),
            (lambda d: d["ruins"]["ruin_ash_04"]["sense"].clear(), "remarque plus de choses"),
            (lambda d: d["ruins"]["ruin_fold_04"].update(heart="Ici, tout le monde pense à Halmyre."), "le mot que les pierres taisent"),
            (lambda d: d["ruins"]["ruin_fold_04"].update(heart="x" * 181), "181 caractères"),
        ])


class Donnees(unittest.TestCase):
    def test_validation_complete(self):
        stats = checks.run(DATA)
        self.assertEqual(stats["années simulées"], len(checks.histories(DATA["choices"])))

    def test_le_nom_primordial_tient_dans_tous_les_textes(self):
        texts.check_scripts(DATA["scripts"], DATA["lexicon"]["alternatives"])

    def test_les_fichiers_sont_dans_leur_forme_stable(self):
        for path in sorted((checks.DATA / "quest_scripts").glob("*.json")):
            raw = checks.read(path)
            again = {**raw, "records": [strip_script(fill_script(r)) for r in raw["records"]]}
            self.assertEqual(path.read_text(encoding="utf-8"), dumps(again), path.name)

    def test_une_faute_de_frappe_dans_une_cle_est_refusee(self):
        row = strip_script(DATA["scripts"]["q_first"])
        with self.assertRaisesRegex(StoryError, "clé inconnue"):
            fill_script({**row, "sumary": "oups"})
        with self.assertRaisesRegex(StoryError, "steps manquant"):
            fill_script({k: v for k, v in row.items() if k != "steps"})

    def test_chargement_repetable(self):
        self.assertEqual(load_scripts(), DATA["scripts"])

    def test_les_livrets_sont_a_jour_et_sans_jeton(self):
        for name, text in pages(DATA).items():
            with self.subTest(name):
                self.assertNotRegex(text, r"[{}]")
                self.assertEqual((FOLDER / name).read_text(encoding="utf-8"), text)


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

    def test_le_journal_oublie_mahe_puis_se_souvient(self):
        """C'est le treizième coup qui efface Vadrille, pas la fin d'une quête : jusque-là, vous êtes deux."""
        arrivee = play(State(voie="Yin"), "q_first")
        self.assertIn("Vadrille", STORY.journal(arrivee, "q_first"))
        arret = play(arrivee, "q_veil_orea")
        rendu = replace(arret, flags=arret.flags | {"name_mahe"})
        for quest in ("q_first", "q_veil_orea"):
            self.assertNotIn("Vadrille", STORY.journal(arret, quest))
            self.assertIn("Vadrille", STORY.journal(rendu, quest))


class Parcours(unittest.TestCase):
    def test_chaque_voie_decouvre_son_propre_mensonge(self):
        attendu = {"Kwang": ({"order_vault", "order_master"}, "cut_page"),
                   "Yin": ({"wind_post", "wind_answer"}, "wind_bell"),
                   "Voyageur": ({"linked_charts", "eighth_port"}, "linked_chart")}
        propres = set().union(*(e for e, _ in attendu.values()))
        for voie, (etapes, objet) in attendu.items():
            trace = []
            state = play(chapter_one(voie, until="q_three_lies"), "q_three_lies", trace=trace)
            self.assertEqual(set(trace) & propres, etapes)
            self.assertIn(objet, state.items)

    def test_toute_voie_peut_defendre_toute_conviction(self):
        choix = {"swear_oath": ("oathkeepers", "banner_oath"), "heed_abyss": ("abyss_heirs", "banner_abyss"),
                 "break_chains": ("unbound", "banner_unbound"), "wait_and_see": ("none", "banner_blank")}
        self.assertEqual({lean for lean, _ in choix.values()}, set(LEANS))
        for voie in VOIES:
            for option, (lean, banniere) in choix.items():
                fin = chapter_one(voie, [option])
                self.assertEqual((fin.lean, fin.items[-1]), (lean, banniere))

    def test_chaque_conviction_ouvre_sa_propre_quete(self):
        ouvre = {"swear_oath": "q_oath_join", "heed_abyss": "q_abyss_join",
                 "break_chains": "q_free_join", "wait_and_see": "q_witness_join"}
        for option, attendue in ouvre.items():
            libres = set(STORY.available(chapter_one("Yin", [option]), World(week=7)))
            self.assertEqual(libres & set(ouvre.values()), {attendue})

    def test_la_confiance_accordee_ne_verrouille_pas_la_conviction(self):
        self.assertEqual(chapter_one("Yin", ["entrust_idran", "break_chains"]).lean, "unbound")

    def test_estran_retrouve_son_nom_seulement_si_on_l_a_cherche(self):
        self.assertNotIn("estran_named", chapter_one("Kwang", ["name_estran"]).flags)
        self.assertIn("estran_named", chapter_one("Kwang", ["name_estran"], ["q_erased_names"]).flags)


class Annee(unittest.TestCase):
    """L'année entière, jouée pour de vrai, puis regardée depuis la dernière fête."""

    @staticmethod
    def finish(results, voie="Yin", lean="none", optional=True):
        graph = Graph(STORY, DATA["choices"])
        state, _ = play_year(graph, DATA["events"], voie, checks.picker(lean, 1), results, optional)
        return state

    def finale(self, state, results):
        """Répliques entendues à chaque étape de la dernière quête."""
        world, heard = World(week=52, outcomes=tuple(sorted(results.items()))), {}
        state = STORY.start(replace(state, done=state.done - {"q_second_veil"}), "q_second_veil", world)
        while "q_second_veil" not in state.done:
            step = STORY.step(state, "q_second_veil")
            heard[step["id"]] = [x["text"] for x in STORY.lines(state, "q_second_veil", world)]
            state = act(state, "q_second_veil", step["options"][0]["id"] if step["options"] else None, world)
        return heard

    def test_treize_noms_rendus_a_qui_joue_tout(self):
        results = checks.histories(DATA["choices"])[0]
        state = self.finish(results)
        self.assertLessEqual({n["flag"] for n in DATA["names"].values()}, state.flags)
        said = " ".join(self.finale(state, results)["thirteen"])
        for name in DATA["names"].values():
            self.assertIn(name["name"], said)

    def test_la_derniere_fete_montre_les_quatre_choix_du_serveur(self):
        seen, years = {}, checks.histories(DATA["choices"])
        for results in years:
            state = State(voie="Yin", level=60, done=frozenset(set(DATA["scripts"]) - {"q_second_veil"}))
            lines = self.finale(state, results)["quay"]
            self.assertEqual(len(lines), len(results))
            seen[tuple(sorted(results.values()))] = tuple(lines)
        self.assertEqual(len(set(seen.values())), len(years))

    def test_l_histoire_principale_suffit_pour_comprendre_la_fin(self):
        results = checks.histories(DATA["choices"])[-1]
        for voie in VOIES:
            state = self.finish(results, voie, optional=False)
            self.assertIn("name_mahe", state.flags)
            heard = self.finale(state, results)
            self.assertTrue(all(heard.values()))
            self.assertIn("« Pardon du retard. »", heard["letter"])


class Donjons(unittest.TestCase):
    def test_ils_changent_avec_le_serveur_et_restent_ouverts_toute_l_annee(self):
        graph, bosses = Graph(STORY, DATA["choices"]), set()
        for results in checks.histories(DATA["choices"])[::17]:
            state, _ = play_year(graph, DATA["events"], "Yin", checks.picker("unbound", 1), results)
            world = World(week=52, outcomes=tuple(sorted(results.items())))
            for dungeon in DATA["dungeons"].values():
                story = visit(dungeon, state, world, party=4)
                self.assertTrue(all(story["rooms"].values()) and story["enter"] and story["half"] and story["end"])
                bosses.add(story["boss"])
        self.assertEqual(bosses, {b["id"] for d in DATA["dungeons"].values() for b in d["bosses"]})

    def test_la_chaine_se_raconte_avant_et_apres_la_tempete(self):
        dungeon, state = DATA["dungeons"]["dg_underways"], State(voie="Kwang", done=frozenset({"q_under_orea"}))
        said = {visit(dungeon, state, World(week=20, outcomes=o))["rooms"]["shaft"][0]
                for o in ((), *((("storm_of_oaths", x["id"]),) for x in DATA["choices"]["storm_of_oaths"]["outcomes"]))}
        self.assertEqual(len(said), 5)

    def test_quatre_semaines_de_suite_quatre_details_differents(self):
        for dungeon in DATA["dungeons"].values():
            state, first = State(voie="Yin", done=frozenset(dungeon["story_quests"])), dungeon["opens_week"]
            world = [World(week=w, outcomes=(("storm_of_oaths", "district_saved"),)) for w in range(min(first, 49), min(first, 49) + 4)]
            echoes = [visit(dungeon, state, w)["echo"] for w in world if w.week >= first]
            self.assertEqual(len(set(echoes)), len(echoes))

    def test_on_n_entre_pas_avant_l_histoire(self):
        dungeon, done = DATA["dungeons"]["dg_dead_beacon"], frozenset({"q_dead_beacon"})
        for state, week, party in ((State(voie="Yin"), 42, 1), (State(voie="Yin", done=done), 41, 1),
                                   (State(voie="Yin", done=done), 42, 0), (State(voie="Yin", done=done), 42, True)):
            with self.assertRaises(StoryError):
                visit(dungeon, state, World(week=week), party)
        story = visit(dungeon, State(voie="Yin", done=done), World(week=42), 1)
        self.assertEqual(story["offer"], dungeon["solo"])

    def test_les_douze_mots_caches_forment_une_phrase(self):
        rows = sorted(DATA["dungeons"].values(), key=lambda d: d["opens_week"])
        words = [d["secrets"][0]["word"] for d in rows]
        self.assertEqual(" ".join(words), "Si quelqu’un lit ceci nous aussi on a gardé la lumière allumée")



class Missions(unittest.TestCase):
    """Le tableau hebdomadaire : juste pour tout le serveur, et qui se souvient de chaque personne."""
    rules, closing = DATA["mission_rules"], closing_weeks(DATA["choices"], DATA["events"])
    results = checks.histories(DATA["choices"])[0]
    veteran = State(voie="Yin", level=60, done=frozenset(DATA["scripts"]))

    def setUp(self):
        self.tables = Board(DATA["missions"], DATA["meetings"], self.rules, DATA["choices"], "graine des essais")
        self.year = self.tables.year(self.results, self.closing)
        self.week = 30
        self.board, self.world = self.year[self.week], world_at(self.results, self.closing, self.week)

    def slot(self, party):
        """Une mission du tableau pour cette taille d'équipe."""
        return next(i for i in self.board if DATA["missions"][i]["party"] == party)

    def finish(self, mission_id, state=veteran, log=Log(), party=None, option=0):
        answer = self.tables.scene(mission_id, self.board, party or (log,))["answers"][option]["id"]
        return self.tables.finish(mission_id, answer, state, log, self.world, self.board, party)

    def test_meme_graine_meme_tableau(self):
        self.assertEqual(self.tables.year(self.results, self.closing), self.year)
        self.assertNotEqual(Board(DATA["missions"], DATA["meetings"], self.rules, DATA["choices"], "une autre graine d'essai").year(self.results, self.closing), self.year)

    def test_une_mission_ajoutee_en_cours_d_annee_ne_reecrit_pas_le_passe(self):
        new = {**DATA["missions"]["m_sail_hands"], "id": "m_ajout"}
        patched = Board({**DATA["missions"], "m_ajout": new}, DATA["meetings"], self.rules, DATA["choices"], "graine des essais")
        past = {w: b for w, b in self.year.items() if w < 21}
        kept = copy.deepcopy(past)
        for week in range(21, 53):
            past[week] = patched.draw(world_at(self.results, self.closing, week), past)
        self.assertEqual({w: b for w, b in past.items() if w < 21}, kept)
        self.assertIn("m_ajout", past[21])

    def test_le_tableau_ne_revele_pas_un_vote_en_cours(self):
        # Mêmes tableaux jusqu'à la tempête, quel que soit le sort que le quartier connaîtra.
        years = [self.tables.year({**self.results, "storm_of_oaths": o["id"]}, self.closing)
                 for o in DATA["choices"]["storm_of_oaths"]["outcomes"]]
        for week in range(2, self.closing["storm_of_oaths"] + 1):
            self.assertEqual(len({tuple(y[week].items()) for y in years}), 1)
        self.assertEqual(len({str(y) for y in years}), len(years))

    def test_des_nouvelles_au_deuxieme_passage_seulement(self):
        choice_of = {o["id"]: c["id"] for c in DATA["choices"].values() for o in c["outcomes"]}
        for mission in DATA["missions"].values():
            world = World(week=52, outcomes=tuple((choice_of[o], o) for o in (mission["when"] or {}).get("outcome", ())))
            for answer in mission["answers"]:
                first = Entry(3, mission["id"], mission["id"], answer["id"])
                later = Entry(9, mission["id"], "r_door_queue", "join")
                offers = [self.tables.offer(mission["id"], self.veteran, Log(done), world) for done in ((), (first,), (first, later))]
                self.assertEqual(offers[1], [*answer["again"], *offers[0]])
                self.assertEqual(offers[2], offers[0])

    def test_l_imprevu_d_abord_la_rencontre_ensuite(self):
        mission_id = self.slot(4)
        old, new = Log((Entry(2, mission_id, mission_id, "x"),)), Log()
        self.assertEqual(self.tables.scene(mission_id, self.board, (old, old))["id"], self.board[mission_id])
        self.assertEqual(self.tables.scene(mission_id, self.board, (old, old, old, new))["id"], mission_id)

    def test_trois_missions_payees_puis_l_histoire_seulement(self):
        state, log = self.veteran, Log()
        for n, mission_id in enumerate(self.board):
            before, party = state, (log,) * DATA["missions"][mission_id]["party"]
            state, log = self.finish(mission_id, state, log, party)
            row, paid = DATA["missions"][mission_id], n < self.rules["paid_per_week"]
            self.assertEqual(state.gold - before.gold, self.rules["gold"][str(row["party"])] if paid else 0)
            self.assertEqual(state.items[len(before.items):], tuple(row["reward_items"]) if paid else ())
        self.assertEqual([e.mission for e in log.during(self.week)], list(self.board))
        self.assertEqual((state.flags, state.done), (self.veteran.flags, self.veteran.done))

    def test_refus_sans_effet(self):
        solo, four = self.slot(1), self.slot(4)
        state, log = self.finish(solo)
        with self.assertRaisesRegex(StoryError, "déjà rendue"):
            self.finish(solo, state, log)
        with self.assertRaisesRegex(StoryError, "Équipe trop petite"):
            self.finish(four, party=(Log(),) * 3)
        with self.assertRaisesRegex(StoryError, "pas partie de cette équipe"):
            self.finish(four, log=log, party=(Log(),) * 4)
        with self.assertRaisesRegex(StoryError, "Réponse indisponible"):
            self.tables.finish(solo, "autre", self.veteran, Log(), self.world, self.board)
        with self.assertRaisesRegex(StoryError, "pas au tableau"):
            absent = next(i for i in DATA["missions"] if i not in self.board)
            self.tables.finish(absent, "x", self.veteran, Log(), self.world, self.board)
        self.assertEqual((self.veteran.gold, self.veteran.items, Log().done), (0, (), ()))

    def test_une_mission_attend_l_histoire_et_le_niveau(self):
        for board_week, board in self.year.items():
            world = world_at(self.results, self.closing, board_week)
            for mission_id in board:
                row = DATA["missions"][mission_id]
                def refusal(state): return self.tables.refusal(mission_id, state, Log(), world, board, row["party"])
                self.assertIsNone(refusal(self.veteran))
                if row["after"]:
                    self.assertRegex(refusal(replace(self.veteran, done=self.veteran.done - {row["after"]})), "pas encore cette personne")
                if row["min_level"] > 1:
                    self.assertEqual(refusal(replace(self.veteran, level=row["min_level"] - 1)), "Niveau insuffisant")

    def test_la_reponse_d_une_equipe(self):
        self.assertEqual(settle(["a", "b", "b", "c"]), "b")
        self.assertEqual(settle(["a", "b", "b", "a"]), "a")
        with self.assertRaises(StoryError):
            settle([])


class Ruines(unittest.TestCase):
    """Trente-six pierres lues dans le désordre, et un carnet de quarante jours."""
    ruins, quest = DATA["ruins"], DATA["ruin_rules"]["quest"]

    def test_chaque_voie_remarque_ce_que_les_autres_ne_voient_pas(self):
        seen = [{x for r in self.ruins.values() for x in explore(r, State(voie=v))["sense"]} for v in VOIES]
        self.assertEqual({len(s) for s in seen}, {4})
        self.assertEqual(len(set.union(*seen)), 4 * len(VOIES))

    def test_le_carnet_se_remplit_dans_n_importe_quel_ordre(self):
        self.assertFalse(any(notebook(DATA, ()).values()))
        pages = notebook(DATA, ["ruin_ridge_03", "ruin_molt_05", "ruin_amber_01"])
        self.assertEqual([day for day, text in pages.items() if text], [1, 29])
        self.assertEqual(notebook(DATA, sorted(self.ruins)), notebook(DATA, sorted(self.ruins, reverse=True)))
        with self.assertRaisesRegex(StoryError, "Ruine inconnue"):
            notebook(DATA, ["ruin_nulle_part"])

    def test_les_derniers_jours_ne_sont_dans_aucune_ruine(self):
        self.assertEqual([day for day, text in notebook(DATA, self.ruins).items() if not text], [36, 37, 38, 39, 40])
        self.assertIsNone(honor(DATA, self.ruins))
        self.assertIsNone(honor(DATA, list(self.ruins)[1:], {self.quest}))
        self.assertEqual(honor(DATA, self.ruins, {self.quest}), DATA["ruin_rules"]["honor"])
        stones = " ".join(str(r) for r in self.ruins.values())
        self.assertFalse([x for x in last_days(DATA) if x in stones])

    def test_on_peut_finir_l_enquete_sans_avoir_trouve_les_ruines(self):
        # Une exploration n'est jamais un verrou : la quête raconte tout ce qu'il faut savoir.
        self.assertFalse([q for q, s in DATA["scripts"].items() if "ruin_" in str(s)])


class Tables(unittest.TestCase):
    def test_chaque_table_est_dans_sa_forme_stable(self):
        for name, shape in (("dungeon_stories", DUNGEON), ("missions", MISSION), ("meetings", MEETING), ("ruins", RUIN)):
            path = checks.DATA / f"{name}.json"
            raw = checks.read(path)
            again = {**raw, "records": [strip(fill(r, shape, r["id"]), shape) for r in raw["records"]]}
            self.assertEqual(path.read_text(encoding="utf-8"), dumps(again), name)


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
        state = STORY.start(chapter_one("Kwang", until="q_under_orea"), "q_under_orea")
        while STORY.step(state, "q_under_orea")["id"] != "estran":
            state = act(state, "q_under_orea")
        with self.assertRaisesRegex(StoryError, "Choix indisponible"):
            act(state, "q_under_orea", "name_estran")

    def test_niveau_et_semaine_requis(self):
        state = State(voie="Yin", level=1, done=frozenset({"q_quay_murmurs", "q_bell"}))
        self.assertEqual(STORY.refusal(state, "q_tide_child"), "Niveau insuffisant")
        state = State(voie="Yin", level=60, done=frozenset({"q_bell"}))
        self.assertEqual(STORY.refusal(state, "q_tracks", World(week=4)), "Quête pas encore ouverte")
        self.assertIsNone(STORY.refusal(state, "q_tracks", World(week=5)))
        for semaine in (0, 53, True, 1.5):
            with self.assertRaises(StoryError):
                World(week=semaine)

    def test_changer_de_voie_ne_bloque_jamais(self):
        for depart in VOIES:
            for arrivee in VOIES:
                for avance in range(4):
                    state = STORY.start(chapter_one(depart, until="q_three_lies"), "q_three_lies")
                    for _ in range(avance):
                        state = act(state, "q_three_lies")
                    state = STORY.change_voie(state, arrivee)
                    while "q_three_lies" not in state.done:
                        self.assertTrue(STORY.lines(state, "q_three_lies"))
                        state = act(state, "q_three_lies")
                    self.assertEqual(state.items.count("memory_thread"), 1)


class Tempete(unittest.TestCase):
    storm = DATA["choices"]["storm_of_oaths"]

    def vote(self, *ballots, expected=None):
        result = resolve_choice(self.storm, ballots, len(ballots) if expected is None else expected)
        return result["outcome"], result["reason"]

    def test_les_quatre_sorts_du_quartier(self):
        self.assertEqual(self.vote(("a", "hold_anchor", 3)), ("district_saved", "majority"))
        self.assertEqual(self.vote(("a", "ask_titan", 3)), ("district_moved", "majority"))
        self.assertEqual(self.vote(("a", "open_way", 3)), ("district_deep_port", "majority"))
        self.assertEqual(self.vote(("a", "open_way", 1)), ("district_flooded", "unready"))

    def test_serveur_vide_egalite_et_abstention(self):
        self.assertEqual(self.vote(), ("district_saved", "empty"))
        self.assertEqual(self.vote(("a", "hold_anchor", 3), ("b", "open_way", 3)), ("district_moved", "tie"))
        self.assertEqual(self.vote(("a", None, 3)), ("district_moved", "tie"))
        seule = self.storm | {"options": self.storm["options"][:1]}
        self.assertEqual(resolve_choice(seule, [("a", None, 3)], 1)["reason"], "tie")  # une option seule ne gagne pas sans une voix
        # Qui s'abstient prépare la ville comme les autres, et laisse les autres trancher.
        self.assertEqual(self.vote(("a", "open_way", 1), *((f"p{i}", None, 3) for i in range(9))), ("district_deep_port", "majority"))

    def test_seuil_exact(self):
        # Vingt comptes actifs, un quart attendu : objectif 15, seuil 60 %. 9 points suffisent, 8 non.
        neuf = [("a", "open_way", 5), ("b", "open_way", 4)]
        self.assertEqual(self.vote(*neuf, expected=20)[1], "majority")
        self.assertEqual(self.vote(*neuf, expected=21)[1], "unready")  # un sixième compte attendu : objectif 18, il en faut 11
        neuf[1] = ("b", "open_way", 3)
        self.assertEqual(self.vote(*neuf, expected=20)[1], "unready")
        # Un serveur où personne n'a joué de la semaine garde l'objectif d'une personne.
        self.assertEqual([self.vote(("a", "open_way", n), expected=0)[1] for n in (1, 2)], ["unready", "majority"])

    def test_jouer_beaucoup_ne_donne_pas_plus_de_voix(self):
        votes = [("acharne", "open_way", 10_000), ("b", "hold_anchor", 3), ("c", "hold_anchor", 3)]
        self.assertEqual(self.vote(*votes), ("district_saved", "majority"))
        self.assertEqual(resolve_choice(self.storm, votes, 3)["prepared"], 11)

    def test_quelques_personnes_ne_decident_pas_pour_une_grande_ville(self):
        self.assertEqual(self.vote(("a", "open_way", 5), expected=5_000), ("district_flooded", "unready"))
        foule = [(f"p{i}", "open_way", 5) for i in range(450)]
        self.assertEqual(self.vote(*foule, expected=5_000)[1], "majority")
        self.assertEqual(self.vote(*foule[1:], expected=5_000)[1], "unready")
        self.assertEqual(self.vote(("a", "open_way", 2), expected=4), ("district_deep_port", "majority"))  # et un petit serveur réussit

    def test_un_compte_de_plus_ne_nuit_jamais(self):
        """Ni un compte vide, ni quelqu'un qui vient seulement voter ne rend la ville moins prête."""
        ville = [(f"p{i}", "hold_anchor", 3) for i in range(59)]
        base = resolve_choice(self.storm, ville, 100)
        self.assertEqual((base["outcome"], base["reason"]), ("district_saved", "majority"))
        vides = [(f"vide-{i}", ("open_way", None)[i % 2], 0) for i in range(500)]
        self.assertEqual(resolve_choice(self.storm, ville + vides, 100), base)
        self.assertEqual(resolve_choice(self.storm, vides, 100)["reason"], "empty")
        rng = random.Random(12)
        for _ in range(300):
            expected, votes = rng.randrange(60), [(f"p{i}", "hold_anchor", rng.randrange(7)) for i in range(rng.randrange(12))]
            before = resolve_choice(self.storm, votes, expected)
            after = resolve_choice(self.storm, [*votes, ("nouveau", "hold_anchor", rng.randrange(7))], expected)
            self.assertEqual(before["target"], after["target"])
            self.assertGreaterEqual(after["prepared"], before["prepared"])
            if before["reason"] == "majority":
                self.assertEqual(after["reason"], "majority", (expected, votes))

    def test_l_ordre_des_bulletins_ne_change_rien(self):
        votes = [(f"p{i}", ("hold_anchor", "ask_titan", "open_way")[i % 3 if i < 99 else 1], i % 6) for i in range(100)]
        self.assertEqual(resolve_choice(self.storm, votes, 100), resolve_choice(self.storm, votes[::-1], 100))

    def test_bulletins_invalides(self):
        for ballots, reason in (([("a", "hold_anchor", 1)] * 2, "Compte en double"), ([("a", "hold_anchor", 0), ("a", None, 1)], "Compte en double"),
                                ([("a", "autre", 1)], "Option inconnue"), ([("a", "autre", 0)], "Option inconnue"),
                                ([("a", None, -1)], "Préparation invalide"), ([("a", None, True)], "Préparation invalide"), ([("a", None, 1.5)], "Préparation invalide"),
                                *(([(who, None, 1)], "Compte invalide") for who in ("Ana", "", "a b", "é", "x" * 65, None, 7, True, "ana\n", "compte/perso"))):
            with self.assertRaises(StoryError) as refus:
                resolve_choice(self.storm, ballots, 1)
            self.assertEqual(str(refus.exception), reason, ballots)
        for expected in (-1, True, 2.0, None, 1_000_000_001):
            with self.assertRaises(StoryError) as refus:
                resolve_choice(self.storm, [], expected)
            self.assertEqual(str(refus.exception), "Population invalide")


if __name__ == "__main__":
    unittest.main()
