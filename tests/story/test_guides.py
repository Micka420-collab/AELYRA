"""On joue l'un des cinq héros ; on suit Toumandre, Voltebrise ou Arpemonde. Aucun texte ne confond les deux."""
import copy
import re
import unittest
from itertools import product
from pathlib import Path

from tests.story.test_story import CHAPTER_ONE, DATA, LATE, STORY, Erreurs, act, play
from tools.story import check as checks
from tools.story import guides, texts
from tools.story.data import VOIES, StoryError
from tools.story.engine import State

TOKENS = DATA["lexicon"]["tokens"]
TOUCHED = ("scripts", "ruins", "voies", "founders", "npcs", "classes", "quests")
ROPES = {"Kwang": "rope_storm", "Yin": "rope_wind", "Voyageur": "rope_tide"}


def at(d, quest, step):
    return next(s for s in d["scripts"][quest]["steps"] if s["id"] == step)


def said(d, quest, step, line):
    return next(x for x in at(d, quest, step)["dialogue"] if x["id"] == line)


def reply(d, quest, step, option):
    return next(o for o in at(d, quest, step)["options"] if o["id"] == option)["reply"]


def hero(d, name):
    return next(r for r in d["founders"]["records"] if r["id"] == name)


class Fautes(Erreurs):
    """Une faute à la fois, dans une copie : le contrôle la voit, et dit laquelle."""

    def broken(self, edit, message):
        data = {**DATA, **copy.deepcopy({k: DATA[k] for k in TOUCHED})}
        edit(data)
        with self.assertRaisesRegex(StoryError, message):
            guides.check_guides(data, TOKENS)
            texts.check_notices(data["quests"], TOKENS, "title", "objective")

    def test_le_joueur_n_est_pas_l_un_des_trois(self):
        for text in ("Ton ordre garde les {titans}.", "Toumandre salue ta famille.", "Toumandre a trouvé le journal de ton vieil ancêtre.", "Chez toi, Toumandre, on se tait.",
                     "Toumandre compte sur les tiens.", "Toumandre a recousu ton manteau.", "Toumandre attend vos recrues."):
            with self.subTest(text=text):
                self.broken(lambda d, text=text: said(d, "q_halmyre", "titan", "l02").update(text=text), "q_halmyre.titan.l02 : .* prend le joueur pour l'un des trois")
        self.each([
            (lambda d: at(d, "q_kwang_page", "letter").update(objective="Lire la lettre de ton ordre"), "q_kwang_page.letter.objective : « ton ordre » prend"),
            (lambda d: at(d, "q_kwang_page", "answer")["options"][0].update(label="« Ton ordre est relevé. »"), "q_kwang_page.answer.write_relief.label : .* prend"),
            (lambda d: reply(d, "q_kwang_page", "answer", "write_relief")[0].update(text="Ton ordre te remercie."), "q_kwang_page.answer.write_relief.r01 : .* prend"),
            (lambda d: d["ruins"]["ruin_ash_04"]["sense"][0].update(text="Ton ordre t’a appris ce signe."), "ruin_ash_04.l01 : « Ton ordre » prend")])

    def test_qui_change_de_guide_n_a_pas_de_passe_avec_lui(self):
        for text, why in (("Voltebrise se tait. « Je t’avais demandé de me pousser. »", "Je t’avais"), ("Tu m’avais suivie, Voltebrise s’en souvient.", "Tu m’avais"),
                          ("Toute l’année, Voltebrise a dansé pour toi.", "Toute l’année"), ("L’année dernière, Voltebrise disait : ne retiens rien.", "L’année dernière"),
                          ("Depuis un an, Voltebrise te regarde danser.", "Depuis un an")):
            with self.subTest(text=text):
                self.broken(lambda d, text=text: said(d, "q_yin_answer", "alizee", "l02").update(text=text), f"q_yin_answer.alizee.l02 : « {why} » suppose qu'on suit ce guide depuis le début")
        self.assertIsNone(guides.SHARED.search("Ce soir, c’est toi qui donnes le signal."))

    def test_les_mots_communs_restent_permis(self):
        for text in ("Ta voie est celle de la foudre.", "Ton nom tient encore.", "Mon Ordre garde les {titans}.", "La famille d’Arpemonde a menti.", "Ta corde, c’est moi qui la tiens."):
            self.assertIsNone(guides.TAKEN_FOR.search(text), text)
        for text in ("Range ton arme.", "Tu as entendu ma cloche ?", "La lame d’essai est cassée.", "Ta cloison tremble."):
            self.assertIsNone(guides.WEAPON.search(text), text)

    def test_une_scene_de_voie_se_joue_avec_son_guide(self):
        def alone(d):
            for x in at(d, "q_veil_orea", "rope_storm")["dialogue"]:
                x["speaker"] = "alva"
        self.each([
            (alone, "q_veil_orea.rope_storm : une étape de voie se joue avec son guide, Toumandre"),
            (lambda d: at(d, "q_veil_orea", "rope_storm")["when"]["voie"].append("Yin"), "q_veil_orea.rope_storm : une étape de voie"),
            (lambda d: said(d, "q_halmyre", "titan", "l07").update(text="Sur la hanche, une marque de craie."), "q_halmyre.titan.l07 : Arpemonde n'y parle pas"),
            (lambda d: at(d, "q_ready_bag", "dawn")["dialogue"].remove(said(d, "q_ready_bag", "dawn", "l06")), "q_ready_bag.dawn : cette étape parle à .*Kwang.*Yin.*, et pas aux autres voies")])

    def test_une_quete_de_voie_dit_avec_qui_et_pourquoi_toi(self):
        self.each([
            (lambda d: d["scripts"]["q_yin_silence"].update(summary="Les {titans} chantent, et personne ne sait ce qui vient après."), "q_yin_silence : le résumé ne dit pas avec qui"),
            (lambda d: at(d, "q_yin_silence", "alizee")["dialogue"].remove(said(d, "q_yin_silence", "alizee", "l04")), "q_yin_silence : Voltebrise n'est pas là au début"),
            (lambda d: at(d, "q_yin_silence", "lesson")["dialogue"].remove(said(d, "q_yin_silence", "lesson", "l02")), "q_yin_silence.lesson : Voltebrise ne dit pas pourquoi"),
            (lambda d: reply(d, "q_yin_silence", "lesson", "name_rest").pop(), "q_yin_silence.lesson.name_rest : Voltebrise ne répond rien")])

    def test_un_guide_par_voie(self):
        self.each([
            (lambda d: d["voies"].pop("Yin"), "il en faut trois"),
            (lambda d: d["voies"]["Yin"].update(npc_id="toumandre"), "chaque voie a son guide"),
            (lambda d: d["voies"]["Yin"].update(npc_id="personne"), "chaque voie a son guide"),
            (lambda d: d["voies"]["Yin"].update(hero_name="Yin"), "Yin n'a pas le même nom que sa fiche")])

    def test_l_arme_du_joueur_n_est_jamais_supposee(self):
        self.each([
            (lambda d: d["scripts"]["q_bell"]["steps"][0]["dialogue"][0].update(text="Pose ton épée, on parle."), "« ton épée » suppose l'arme du joueur"),
            (lambda d: d["quests"]["q_bell"].update(objective="Ranger tes flèches, puis relever une cloche."), "q_bell.objective : « tes flèches » suppose"),
            (lambda d: d["ruins"]["ruin_ash_04"].update(heart="Le mur renvoie le bruit de ta hache."), "ruin_ash_04.heart : « ta hache » suppose")])

    def test_un_objectif_n_est_pas_une_note_de_travail(self):
        for text, why in (("Réunir les témoignages; repli narratif disponible.", "une note de travail"), ("Affronter une version solo ou duo.", "une note de travail, « solo »"),
                          ("Visiter une maison de démonstration.", "une note de travail"), ("Distribuer des remèdes fictifs.", "une note de travail"),
                          ("Aider la créature sans l'attaquer.", "caractère interdit"), ("Dire à Gîtelain d’où tu es venu.", "genre du personnage"), ("x" * 181, "181 caractères")):
            with self.subTest(text=text):
                self.broken(lambda d, text=text: d["quests"]["q_bell"].update(objective=text), why)

    def test_le_choix_du_personnage(self):
        self.each([
            (lambda d: d["founders"]["records"].pop(), "cinq héros, un par classe"),
            (lambda d: d["founders"]["records"].reverse(), "cinq héros, un par classe"),
            (lambda d: d["founders"]["voies"].reverse(), "les guides ne sont pas ceux des voies"),
            (lambda d: hero(d, "bow").pop("oath"), "bow : champ inconnu, manquant"),
            (lambda d: hero(d, "bow").update(age="vingt ans"), "bow : champ inconnu"),
            (lambda d: hero(d, "bow").update(hour="midnight"), "bow : .*heure inconnue"),
            (lambda d: hero(d, "bow").update(stop_id="stop_wells"), "bow : la halte de la Ronde et le lieu affiché"),
            (lambda d: hero(d, "bow").update(style="Tu tires 3 flèches."), "bow : un chiffre"),
            (lambda d: hero(d, "bow").update(line="x" * 91), "bow.line : 91 caractères"),
            (lambda d: hero(d, "bow").update(story="Tu es né sous les érables."), "bow.story : accord qui suppose un genre"),
            (lambda d: hero(d, "bow").update(story="La cloche a sonné treize fois."), "bow.story : ce nombre-là est le secret"),
            (lambda d: d["founders"]["voies"][0].update(story="Nous sommes treize."), "kwang.story : ce nombre-là est le secret"),
            (lambda d: d["founders"]["screen"].update(enter="Ce soir, au Treizième Coup."), "screen.enter : ce nombre-là")])

    def test_le_controle_de_l_histoire_passe_par_la(self):
        data = {**DATA, "voies": {**DATA["voies"], "Yin": {**DATA["voies"]["Yin"], "hero_name": "Yin"}}}
        with self.assertRaisesRegex(StoryError, "n'a pas le même nom que sa fiche"):
            checks.run(data)


class Arrivee(unittest.TestCase):
    """La fiche de mise en scène du premier soir cite les données : aucune réplique n'y vit de sa propre vie."""
    SHEET = Path(__file__).parents[2] / "docs/narration/ARRIVEE_OREA.md"
    SAID = re.compile(r"^- (\*Récit\*|[^\W\d_]+)(?:, [^:]+)? : (.+?)(?: \*\(.*\)\*)?$", re.M)

    def lines(self, *quests):
        """(qui, quoi) pour chaque réplique des quêtes, mots du monde compris, apostrophes droites comme dans la fiche."""
        for quest in quests:
            for step in DATA["scripts"][quest]["steps"]:
                for x in step["dialogue"]:
                    who = "*Récit*" if x["speaker"] == "narrator" else DATA["npcs"][x["speaker"]]["name"].split()[0]
                    yield who, x["text"].format(**TOKENS).replace("’", "'")

    def test_chaque_replique_citee_est_dans_les_donnees(self):
        known, cited = set(self.lines("q_first", "q_veil_orea")), self.SAID.findall(self.SHEET.read_text("utf-8"))
        self.assertGreater(len(cited), 30)
        self.assertEqual([c for c in cited if c not in known], [])

    def test_la_fiche_n_oublie_aucune_replique_de_la_soiree(self):
        cited = set(self.SAID.findall(self.SHEET.read_text("utf-8")))
        self.assertEqual([x for x in self.lines("q_first", "q_veil_orea") if x not in cited], [])

    def test_les_cinq_lanternes_repetent_la_fiche(self):
        sheet = self.SHEET.read_text("utf-8")
        for _, text in list(self.lines("q_lantern_echoes"))[:5]:
            quote = re.search("« .* »", text).group()
            self.assertIn(quote, sheet)


class Departs(unittest.TestCase):
    def test_les_textes_de_voie_sont_bien_lus(self):
        found = [key for script in DATA["scripts"].values() for key, *_ in guides.reserved(script)]
        self.assertGreater(len(found), 300)
        self.assertEqual(len(found), len(set(found)), "deux textes de voie sous la même clé")
        self.assertLessEqual(set(found), set(texts.strings(DATA["scripts"])), "une clé que la localisation ne connaît pas")

    def test_quinze_departs(self):
        """Cinq héros, trois voies. L'histoire ne dépend pas de l'arme : chaque héros vit la même année avec le guide qu'il veut."""
        book = {r["id"]: r for r in DATA["founders"]["records"]}
        sails = {}
        for name, voie in product(DATA["classes"], VOIES):
            with self.subTest(hero=name, voie=voie):
                guide, seen, state = DATA["voies"][voie]["npc_id"], [], State(voie=voie)
                self.assertTrue(book[name]["story"] and DATA["npcs"][guide]["name"])
                for quest in CHAPTER_ONE:
                    state = play(State(voie=voie, level=60, flags=state.flags, done=state.done), quest, trace=seen)
                self.assertEqual([s for s in seen if s.startswith("rope_")], [ROPES[voie]])
                rope = at(DATA, "q_veil_orea", ROPES[voie])
                self.assertEqual({x["speaker"] for x in rope["dialogue"]}, {guide})
                self.assertTrue(any("ta corde" in x["text"].lower() for x in rope["dialogue"]))
                sails.setdefault(voie, set()).add((tuple(seen), state.flags))
        self.assertEqual({len(v) for v in sails.values()}, {1}, "deux héros ne vivent pas le même chapitre un")

    def test_la_derniere_fete_rend_la_corde(self):
        """Un an après, chaque voie reprend la corde avec son guide, et lui seul."""
        done = frozenset(set(DATA["scripts"]) - {"q_second_veil"})
        world = type(LATE)(52, tuple((c, row["outcomes"][0]["id"]) for c, row in DATA["choices"].items()))
        for voie in VOIES:
            seen = []
            play(State(voie=voie, level=60, done=done), "q_second_veil", trace=seen, world=world)
            self.assertEqual([s for s in seen if s.startswith("rope_")], [ROPES[voie]])

    def test_les_deux_autres_guides_ne_disparaissent_pas(self):
        """Les trois sont des habitants : qui suit l'un rencontre aussi les deux autres, du premier soir au dernier."""
        scripts = {q: s for q, s in DATA["scripts"].items() if DATA["quests"][q]["mandatory"]}
        for voie, other in product(VOIES, VOIES):
            npc, weeks = DATA["voies"][other]["npc_id"], set()
            for script in scripts.values():
                for step in script["steps"]:
                    for x in step["dialogue"]:
                        met = x["speaker"] == npc or DATA["npcs"][npc]["name"] in x["text"]
                        if met and all(voie in (w or {}).get("voie", VOIES) for w in (script["when"], step["when"], x["when"])):
                            weeks.add(script["opens_week"])
            self.assertLessEqual({1, 4, 12, 34, 52}, weeks, f"{voie} ne voit {npc} que les semaines {sorted(weeks)}")

    def test_changer_de_voie_change_de_guide(self):
        """Qui change de voie en cours de route retrouve le nouveau guide dès la scène suivante."""
        state = STORY.start(State(voie="Kwang", level=60, done=frozenset(CHAPTER_ONE[:1])), "q_veil_orea", LATE)
        state = STORY.change_voie(state, "Voyageur")
        seen = []
        while "q_veil_orea" not in state.done:
            step = STORY.step(state, "q_veil_orea")
            seen.append(step["id"])
            option = STORY.options(state, "q_veil_orea", LATE)[0]["id"] if step["options"] else None
            for _ in range(step["count"]):
                state = act(state, "q_veil_orea", option)
        self.assertEqual([s for s in seen if s.startswith("rope_")], ["rope_tide"])


if __name__ == "__main__":
    unittest.main()
