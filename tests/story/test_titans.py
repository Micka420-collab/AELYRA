"""Titans : quatre marchent, Oréa reste, et deux villes qui se croisent ne se répètent jamais."""
import copy
import unittest

from tools.story import check as checks
from tools.story.data import CROSSING, TITAN, WALK, StoryError, dumps, fill, strip
from tools.story.engine import Story, World
from tools.story.explore import Graph, closing_weeks, world_at
from tools.story.titans import card, check_round, check_titans, honor, key, open_scenes, scene, walk, walkers

DATA = checks.load()
TITANS, CROSSINGS, RULES = DATA["titans"], DATA["crossings"], DATA["titan_rules"]
GRAPH = Graph(Story(DATA["quests"], DATA["scripts"]), DATA["choices"])
CLOSING = closing_weeks(DATA["choices"], DATA["events"])
HISTORIES = checks.histories(DATA["choices"])
RING = ["titan_ostrelle", "titan_cindre", "titan_vesperine", "titan_aumelin"]


def server(week, cindre="cindre_sworn"):
    """Ce qu'un serveur sait une semaine donnée, selon ce qu'il a décidé pour Cindre."""
    results = next(h for h in HISTORIES if h["cindre_wound"] == cindre)
    return world_at(results, CLOSING, week)


def at(data, crossing, i):
    return next(s for s in data["crossings"][crossing]["scenes"] if s["id"] == i)


def drop(data, crossing, *ids):
    rows = data["crossings"][crossing]["scenes"]
    kept = [s for s in rows if s["id"] not in ids]
    assert len(kept) == len(rows) - len(ids), "scène inconnue dans le test"
    rows[:] = kept


def mute(data, crossing, *npcs):
    for s in data["crossings"][crossing]["scenes"]:
        for line in s["dialogue"]:
            line.update(speaker="narrator" if line["speaker"] in npcs else line["speaker"])


def leg(kind, **when):
    """Une marche de toute l'année, pour un serveur qui a voté ainsi."""
    return fill({"kind": kind, "text": "Elle est là.", "when": when}, WALK, kind)


class ErreursDeTitan(unittest.TestCase):
    """Chaque contrôle doit voir l'erreur qu'il est là pour voir."""

    def each(self, cases, run=lambda d: check_titans(d, GRAPH, CLOSING, HISTORIES)):
        for edit, message in cases:
            with self.subTest(message=message):
                data = copy.deepcopy(DATA)
                edit(data)
                with self.assertRaisesRegex(StoryError, message):
                    run(data)

    def test_fiches(self):
        self.each([
            (lambda d: d["titans"]["titan_orea"].update(order=2), "ordre du serment"),
            (lambda d: (d["titans"]["titan_orea"].update(order=2), d["titans"]["titan_halmyre"].update(order=1)), "ne forment pas le serment"),
            (lambda d: d["titans"]["titan_orea"].update(zone_id="nulle_part"), "zone inconnue"),
            (lambda d: d["titans"]["titan_orea"]["crew"].append("mirel"), "tout le monde a oublié"),
            (lambda d: d["titans"]["titan_ostrelle"].update(visit="q_oath_join"), "fermée à certains"),
            (lambda d: d["titans"]["titan_ostrelle"].update(unveil="q_first"), "avant la visite"),
            (lambda d: d["titans"]["titan_ostrelle"]["walk"][0].update(when={"voie": ["Yin"]}), "dépend d'une seule personne"),
            (lambda d: d["titans"]["titan_ostrelle"].update(far="On la voit depuis Halmyre."), "dit trop tôt"),
            (lambda d: d["titans"]["titan_ostrelle"]["walk"][0].update(text="Elle marche vers Halmyre."), "dit trop tôt"),
            (lambda d: d["titans"]["titan_cindre"]["walk"][1].update(gait="Un pas vers Halmyre."), "dit trop tôt"),
            (lambda d: d["titans"]["titan_tessane"]["walk"][0].update(ferry="Une barque de trop."), "réécrit ce que la fiche ne dit pas"),
            (lambda d: d["titan_rules"]["terms"].update(route="Le « Sillon"), "guillemets non fermés"),
        ])

    def test_marche(self):
        self.each([
            (lambda d: d["titans"]["titan_ostrelle"]["walk"][0].update(kind="still"), "il en faut 4 qui marchent"),
            (lambda d: d["titans"]["titan_orea"]["walk"][0].update(kind="ring"), "sans compter Oréa"),
            (lambda d: d["titans"]["titan_orea"]["walk"][1].update(kind="ring"), "marchent encore|remise en marche"),
            (lambda d: d["zones"]["cindre"].update(min_level=5), "ville fermée à certains"),
            (lambda d: d["zones"]["cindre"].update(risk="frontier_pve"), "ville fermée à certains"),
            (lambda d: d["titans"]["titan_vesperine"].update(ferry=None), "sans barque"),
            (lambda d: d["titans"]["titan_tessane"].update(ferry="Une barque de trop."), "barque sans ville qui marche"),
            (lambda d: d["titans"]["titan_cindre"]["walk"].pop(), "0 marches à la fois"),
            (lambda d: d["titans"]["titan_ileane"]["walk"][1].update(weeks=[45, 52]), "titan_ileane : 0 marches à la fois, semaine 44"),
            (lambda d: d["titans"]["titan_cindre"]["walk"][1].update(when=None), "marches à la fois"),
            (lambda d: d["titans"]["titan_vesperine"].update(walk=[leg("ring", undecided=["cindre_wound"]), leg("lying", outcome=["cindre_fallen"]),
             leg("ring", outcome=["cindre_freed", "cindre_sworn", "cindre_tided"])]), "2 marchent encore"),
        ])

    def test_croisements(self):
        self.each([
            (lambda d: d["crossings"].pop("cross_orea_cindre"), "une paire manque"),
            (lambda d: d["crossings"]["cross_orea_cindre"].update(titans=["titan_orea", "titan_tessane"]), "une paire manque"),
            (lambda d: d["crossings"]["cross_ostrelle_vesperine"].update(meet="hand", stop=None), "suit exactement une autre ville"),
            (lambda d: d["crossings"]["cross_orea_cindre"].update(meet="hand", stop=None), "façon de se rencontrer"),
            (lambda d: d["crossings"]["cross_orea_cindre"].update(stop="stop_nulle_part"), "arrêt inconnu"),
            (lambda d: at(d, "cross_ostrelle_vesperine", "old_game").update(at=None), "à qui est la halte"),
            (lambda d: at(d, "cross_ostrelle_vesperine", "old_game").update(at="titan_vesperine"), "sans être là"),
            (lambda d: at(d, "cross_orea_cindre", "sheets")["dialogue"][0].update(speaker="rosalie"), "sans être là"),
            (lambda d: at(d, "cross_orea_cindre", "white_sheets").update(weeks=[33, 52]), "issue inconnue à cette date|désordre"),
            (lambda d: at(d, "cross_orea_cindre", "sheets").update(when={"voie": ["Yin"]}), "la même scène pour toute la passerelle"),
            (lambda d: at(d, "cross_orea_cindre", "sheets")["dialogue"][0].update(when={"lean": ["none"]}), "la même scène pour toute la passerelle"),
            (lambda d: at(d, "cross_ostrelle_vesperine", "old_game")["dialogue"][0].update(text="Tout le monde parle de Halmyre."), "nom dit trop tôt"),
            (lambda d: at(d, "cross_orea_vesperine", "too_fast")["dialogue"][0].update(text="Une voix répond : « Tenir. »"), "mot du serment dit trop tôt"),
            (lambda d: d["crossings"]["cross_orea_cindre"]["scenes"].reverse(), "dans le désordre"),
            (lambda d: mute(d, "cross_vesperine_aumelin", "suzon", "basile"), "ne dit jamais rien"),
        ])

    def test_rythme(self):
        self.each([
            (lambda d: drop(d, "cross_orea_ostrelle", "late"), r"sans scène nouvelle \[2\]"),
            (lambda d: drop(d, "cross_orea_cindre", "she_breathes"), r"sans scène nouvelle \[36\].*cindre_fallen"),
            (lambda d: drop(d, "cross_vesperine_aumelin", "chair_label"), r"sans scène nouvelle \[50\].*memory_kept"),
            (lambda d: drop(d, "cross_cindre_aumelin", "same_thread", "knock_wall"), "arrêtées trop tôt.*cross_cindre_aumelin"),
            (lambda d: drop(d, "cross_cindre_aumelin", "knock_wall"), "arrêtées trop tôt.*cross_cindre_aumelin"),
            (lambda d: at(d, "cross_cindre_aumelin", "same_thread").update(when={"outcome": ["cindre_freed"]}), "arrêtées trop tôt"),
            (lambda d: at(d, "cross_vesperine_aumelin", "words").update(when={"outcome": ["cindre_freed"]}), "plus de scènes sur un serveur que sur un autre"),
            (lambda d: at(d, "cross_vesperine_aumelin", "words").update(when={"outcome": []}), "personne n'entendra.*words"),
        ])

    def test_textes_relus_avec_ceux_des_quetes(self):
        self.each([
            (lambda d: at(d, "cross_orea_cindre", "sheets")["dialogue"][0].update(text="x" * 181), "181 caractères"),
            (lambda d: d["titans"]["titan_orea"].update(home="Tu es enfin arrivé."), "genre du personnage"),
            (lambda d: at(d, "cross_orea_cindre", "sheets")["dialogue"][0].update(text=TITANS["titan_orea"]["far"]), "même réplique"),
            (lambda d: d["crossings"].pop("cross_orea_cindre"), "une paire manque"),
        ], checks.run)


class Ronde(unittest.TestCase):
    """Ce que la carte et l'histoire disent toutes les deux doit rester vrai des deux côtés."""
    TABLE = {"walkers": [{"id": i, "zone": i.removeprefix("titan_"), "lane": lane} for i, lane in zip(RING, ("outer", "inner", "outer", "inner"))],
             "stations": [{"id": "stop_mole", "name": "Le Môle"}],
             "halts": {"outer": [{"id": "stop_salt", "name": "Halte du Sel"}], "inner": [{"id": "stop_reeds", "name": "Halte des Roseaux"}]}}

    def test_accord_avec_la_carte(self):
        check_round(DATA, self.TABLE)
        for edit, message in (
                (lambda t: t["walkers"].pop(), "la carte fait marcher"),
                (lambda t: t["walkers"][0].update(zone="cindre"), "zone différente"),
                (lambda t: t["walkers"][0].update(lane="inner"), "marcher autrement"),
                (lambda t: t["stations"][0].update(name="Le Vieux Môle"), "arrêt inconnu de la carte"),
                (lambda t: t["halts"].update(outer=t["halts"]["inner"], inner=t["halts"]["outer"]), "arrêt sur l'autre piste")):
            with self.subTest(message=message):
                table = copy.deepcopy(self.TABLE)
                edit(table)
                with self.assertRaisesRegex(StoryError, message):
                    check_round(DATA, table)


class Titans(unittest.TestCase):
    def test_les_tables_sont_dans_leur_forme_stable(self):
        for name, shape in (("titans", TITAN), ("crossings", CROSSING)):
            path = checks.DATA / f"{name}.json"
            raw = checks.read(path)
            again = {**raw, "records": [strip(fill(r, shape, r["id"]), shape) for r in raw["records"]]}
            self.assertEqual(path.read_text(encoding="utf-8"), dumps(again), name)

    def test_quatre_marchent_et_orea_reste(self):
        for outcome, count in (("cindre_freed", 4), ("cindre_sworn", 4), ("cindre_tided", 4), ("cindre_fallen", 3)):
            self.assertEqual(sorted(walkers(TITANS, server(34, outcome))), sorted(RING))
            self.assertEqual(len(walkers(TITANS, server(35, outcome))), count, outcome)
            self.assertNotIn("titan_orea", walkers(TITANS, server(52, outcome)))
        self.assertEqual(walk(TITANS["titan_cindre"], server(52, "cindre_fallen"))["kind"], "lying")

    def test_la_fiche_se_remplit_avec_l_histoire(self):
        def fiche(name, *done, world=World(week=20)):
            return card(TITANS[name], set(done), RULES, world)
        ostrelle = TITANS["titan_ostrelle"]
        self.assertEqual(set(fiche("titan_ostrelle")), {"name", "far", "gait"})
        self.assertIsNone(fiche("titan_halmyre", "q_first"))
        self.assertEqual(set(fiche("titan_halmyre", "q_doors")), {"name", "far", "gait"})
        self.assertEqual(set(fiche("titan_ostrelle", "q_six_twelve")), {"name", "far", "gait", "people", "custom", "market", "home", "ferry"})
        self.assertNotIn("ferry", fiche("titan_tessane", "q_known_by_name"))
        self.assertEqual(fiche("titan_ostrelle", "q_six_twelve", "q_rhyme")["word"], "nous descendrons")
        self.assertEqual(fiche("titan_ostrelle", *DATA["scripts"])["secret"], ostrelle["secret"])

    def test_la_fiche_ne_dit_jamais_le_contraire_de_la_carte(self):
        """Une ville guérie ne tousse plus, une ville couchée n'a plus de file, et des toits sortis de l'eau se voient."""
        def changed(name, before, after):
            one, two = (card(TITANS[name], set(DATA["scripts"]), RULES, world) for world in (before, after))
            self.assertEqual(set(one), set(two))
            return {k for k in one if one[k] != two[k]}
        facts = {"far", "gait", "custom", "market", "home", "ferry"}
        for outcome, same in (("cindre_freed", {"custom", "market"}), ("cindre_sworn", {"market", "home"}), ("cindre_tided", {"custom"}), ("cindre_fallen", set())):
            self.assertEqual(changed("titan_cindre", server(34, outcome), server(35, outcome)), facts - same, outcome)
        self.assertEqual(changed("titan_ostrelle", server(34, "cindre_fallen"), server(35, "cindre_fallen")), {"market", "home"})
        self.assertEqual(changed("titan_ostrelle", server(34), server(35)), set())
        self.assertEqual(changed("titan_halmyre", server(12), server(13)), {"far", "gait"})
        self.assertEqual(changed("titan_halmyre", server(39), server(40)), {"far", "gait", "custom"})
        self.assertEqual(changed("titan_ileane", server(43), server(44)), {"far"})


class Croisements(unittest.TestCase):
    def year(self, crossing, cindre="cindre_sworn", arrival=2):
        """Une personne présente chaque semaine, à partir de son arrivée, à chaque passage."""
        heard = []
        for week in range(arrival, 53):
            world = server(week, cindre)
            while found := scene(crossing, world, [heard]):
                heard.append(key(crossing, found))
        return heard

    def test_une_annee_sans_une_seule_redite(self):
        for cindre in ("cindre_freed", "cindre_sworn", "cindre_tided", "cindre_fallen"):
            heard = [k for c in CROSSINGS.values() for k in self.year(c, cindre)]
            self.assertEqual(len(heard), len(set(heard)))
            self.assertEqual(len(heard), 55, cindre)

    def test_une_scene_se_rejoue_seulement_pour_qui_ne_l_a_pas_entendue(self):
        crossing, world = CROSSINGS["cross_orea_ostrelle"], server(2)
        first = scene(crossing, world, [[]])
        done = [key(crossing, first)]
        self.assertIsNone(scene(crossing, world, [done]))
        self.assertIsNone(scene(crossing, world, [done, done]))
        self.assertEqual(scene(crossing, world, [done, []]), first)
        self.assertIsNone(scene(crossing, world, []), "personne sur la passerelle")

    def test_qui_arrive_tard_entend_la_suite_dans_l_ordre(self):
        crossing = CROSSINGS["cross_ostrelle_aumelin"]
        self.assertEqual(self.year(crossing), self.year(crossing, arrival=52))
        late = self.year(CROSSINGS["cross_orea_ostrelle"], arrival=30)
        self.assertNotIn("cross_orea_ostrelle.late", late, "Oréa a déjà fait son pas : personne ne la dit plus en retard")

    def test_a_la_halte_chaque_ville_ne_joue_que_ses_coups(self):
        crossing, world = CROSSINGS["cross_ostrelle_vesperine"], server(45)
        sides = [open_scenes(crossing, world, i) for i in crossing["titans"]]
        self.assertEqual([{s["at"] for s in rows} for rows in sides], [{i} for i in crossing["titans"]])
        self.assertEqual(sum(map(len, sides)), len(open_scenes(crossing, world)))
        self.assertEqual(scene(crossing, world, [[]], "titan_vesperine")["id"], "one_finger")

    def test_ce_que_l_on_voit_ne_revient_jamais_en_arriere(self):
        """Une personne qui arrive tard ne fait pas rejouer une scène dont l'objet a changé depuis."""
        for name, before, after in (
                ("cross_orea_aumelin", "right_feet", "last_shoe"), ("cross_orea_aumelin", "last_shoe", "right_guest"),
                ("cross_orea_cindre", "sheets", "grey_sheets"), ("cross_orea_cindre", "grey_sheets", "pause"),
                ("cross_ostrelle_vesperine", "old_game", "two_stools"), ("cross_ostrelle_vesperine", "under_board", "two_stools"),
                ("cross_cindre_aumelin", "mittens", "one_mitten"), ("cross_cindre_aumelin", "cough_along", "one_mitten"),
                ("cross_cindre_aumelin", "shrunk_mitten", "same_thread"), ("cross_vesperine_aumelin", "excellent_chair", "chair_label")):
            rows = {s["id"]: s["weeks"] for s in CROSSINGS[name]["scenes"]}
            self.assertLess(rows[before][1], rows[after][0], f"{name} : {before} après {after}")
        # À la Halte du Sel, chaque ville garde quelque chose à dire une fois les tabourets posés.
        for week in range(49, 53):
            for city in CROSSINGS["cross_ostrelle_vesperine"]["titans"]:
                self.assertTrue(open_scenes(CROSSINGS["cross_ostrelle_vesperine"], server(week), city), (week, city))

    def test_le_titre_vient_avec_la_derniere_scene(self):
        for crossing in CROSSINGS.values():
            for arrival in (2, 40, 52):
                heard = self.year(crossing, arrival=arrival)
                self.assertEqual(honor(crossing, server(52), heard), crossing["honor"])
                self.assertIsNone(honor(crossing, server(52), heard[:-1]))
        self.assertIsNone(honor(CROSSINGS["cross_ostrelle_aumelin"], World(week=2), []), "rien entendu, rien de fini")


if __name__ == "__main__":
    unittest.main()
