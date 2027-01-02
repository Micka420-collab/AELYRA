"""Tables d'évolution, d'expérience et de tenues : le contrôle doit voir chaque erreur qu'il est là pour voir."""
import copy
import unittest
from unittest import mock

from tools.evolution import check
from tools.evolution import rules as R
from tools.evolution.render import files

DATA = check.load()
EDITED = ("evolution", "experience", "outfits", "quests", "creatures", "zones")


def plate(d, i):
    return d["evolution"]["plates"][i]


def outfit(d, name):
    return next(o for o in d["outfits"]["records"] if o["id"] == "outfit_" + name)


def piece(d, name):
    return next(p for p in d["outfits"]["pieces"] if p["id"] == name)


def title(d, name):
    return next(t for t in d["evolution"]["titles"] if t["id"] == "title_" + name)


def gain(d, name):
    return next(g for g in d["experience"]["gains"] if g["id"] == name)


class TablesTest(unittest.TestCase):
    def broken(self, edit):
        """Tables abîmées. Seules celles qu'un essai modifie sont recopiées : l'histoire est lourde, et reste intacte."""
        data = {**DATA, **copy.deepcopy({k: DATA[k] for k in EDITED})}
        edit(data)
        return check.problems(data)

    def each(self, *cases):
        for edit, message in cases:
            with self.subTest(message):
                self.assertTrue(any(message in one for one in self.broken(edit)), self.broken(edit)[:5])

    def test_tables_are_sound(self):
        self.assertEqual(check.problems(DATA), [])

    def test_everything_written_is_up_to_date(self):
        for path, text in files({**DATA, "experience": copy.deepcopy(DATA["experience"])}).items():
            self.assertEqual(path.read_text(encoding="utf-8"), text, "%s : lancer python -m tools.evolution.render" % path.name)

    def test_all_defects_come_at_once(self):
        found = self.broken(lambda d: (plate(d, 0).update(triangles=99999), outfit(d, "wall").update(opens_week=52), gain(d, "event").update(points=0)))
        self.assertGreaterEqual(len(found), 3)

    # -- rien ne se glisse dans une ligne ---------------------------------------
    def test_no_line_may_carry_power_price_or_luck(self):
        for name, value in (("attack", 3), ("power", 1), ("price_eur", 5), ("price_gold", 40), ("chance", .5), ("diamonds", 10)):
            for row in (lambda d: outfit(d, "wall"), lambda d: outfit(d, "wall")["looks"][0], lambda d: outfit(d, "wall")["source"], lambda d: piece(d, "name_tag"), lambda d: plate(d, 3),
                        lambda d: title(d, "rain"), lambda d: d["evolution"]["ranks"][4], lambda d: d["evolution"]["feats"][0], lambda d: gain(d, "ruin")):
                found = self.broken(lambda d: row(d).update({name: value}))
                self.assertEqual(len(found), 1)
                self.assertIn(name, found[0])

    def test_shape_of_the_rows(self):
        self.each(
            (lambda d: plate(d, 0).pop("rejected"), "manquants ['rejected']"),
            (lambda d: d["evolution"]["titles"].append(title(d, "rain")), "identifiant en double"),
            (lambda d: outfit(d, "wall")["source"].update(kind="sewn"), "outfit_wall : champs inconnus"))

    # -- niveaux et points ------------------------------------------------------
    def test_nobody_is_ever_stuck(self):
        self.each(
            (lambda d: d["quests"]["q_first"].update(min_level=2), "q_first : demande le niveau 2, l'histoire n'a porté qu'au niveau 1"),
            (lambda d: d["quests"]["q_tracks"].update(min_level=9), "la table lift n'est plus à jour"),
            (lambda d: d["experience"]["rules"].update(lift_max=100), "la table lift n'est plus à jour"),
            (lambda d: d["experience"]["lift"][20].update(points=0), "la table lift n'est plus à jour"),
            (lambda d: d["quests"]["q_soup"].update(min_level=24), "q_soup : demande le niveau 24"),
            (lambda d: d["quests"]["q_raid"].update(min_level=1), "q_raid : demande le niveau 1"),              # une exception qui n'en est plus une
            (lambda d: d["experience"]["rules"].update(lift_exceptions=["q_raid", "q_rien"]), "exception inconnue"),
            (lambda d: d["quests"]["q_doors"].update(requires=["q_price"]), "q_doors : demande une quête qui vient après"),
            (lambda d: d["quests"]["q_heart"].update(min_level=25), "Une quête demande plus que le dernier niveau"),
            (lambda d: [c.update(level=1) for c in d["creatures"].values()], "niveau 8 : moins de trois créatures"))

    def test_points_cannot_be_farmed(self):
        self.each(
            (lambda d: gain(d, "dungeon").pop("per_day"), "dungeon : ce qui se répète a une limite"),
            (lambda d: gain(d, "dungeon").update(again=500), "dungeon : ce qui se répète"),
            (lambda d: gain(d, "ruin").update(points=0), "ruin : points"),
            (lambda d: gain(d, "event").update(once="week"), "event : une limite par identifiant"),
            (lambda d: gain(d, "creature").pop("gap"), "trois gains s'éteignent"),
            (lambda d: d["experience"]["gains"].pop(), "gains inconnus ou manquants"),
            (lambda d: d["experience"]["rules"].update(never_lost=False), "rien ne se perd"))

    # -- corps ------------------------------------------------------------------
    def test_plates(self):
        self.each(
            (lambda d: plate(d, 2).update(level=6), "plaques : une par niveau"),
            (lambda d: plate(d, 8).update(level=23), "la dernière au dernier niveau"),
            (lambda d: plate(d, 1).update(titan_id="titan_orea"), "une par Titan, puis la sienne"),
            (lambda d: plate(d, 8)["pattern"].update(bits=8), "seule la dernière a un dessin unique"),
            (lambda d: plate(d, 1).update(text="Deux jambières."), "plate_aumelin : sa phrase dit le mot de son Titan"),
            (lambda d: plate(d, 8).update(text="Elle vient de toi, et elle attend la porte."), "plate_own : sa phrase dit le mot"),
            (lambda d: plate(d, 1).update(zone="forearm_r"), "deux au même endroit"),
            (lambda d: plate(d, 1).update(triangles=5000), "plaques : trop de triangles"),
            (lambda d: d["evolution"]["rules"]["model"]["bodies"].append("kwang"), "à tailler sur les cinq héros que l'on joue"),
            (lambda d: d["outfits"]["rules"]["model"]["bodies"].pop(), "à tailler sur les cinq héros que l'on joue"),
            (lambda d: plate(d, 3).update(target_cm2={"front": 5, "side": 5, "back": 5}), "plate_cindre : invisible à 20 m"),
            (lambda d: d["evolution"]["rules"]["growth"][0].update({"from": .2}), "étapes de la pousse"),
            (lambda d: d["evolution"]["rules"].update(real_money="sometimes"), "ni puissance, ni argent"),
            (lambda d: d["evolution"]["rules"]["may_hide"].append("level"), "ne se cache pas"),
            (lambda d: d["evolution"]["stages"][0].update(from_level=2), "linge : trois âges"),
            (lambda d: d["evolution"]["stages"][1]["parts"].pop("cape"), "mêmes parties du corps"))

    def test_thread(self):
        rank = lambda d, i: d["evolution"]["ranks"][i]
        self.each(
            (lambda d: rank(d, 4).update(feats=11), "du premier au dernier exploit"),
            (lambda d: rank(d, 2).update(rarity="epic"), "un rang par rareté"),
            (lambda d: rank(d, 2).update(stitch="point droit"), "chaque rang a son point"),
            (lambda d: rank(d, 2).update(color=d["danger"]), "amber : sa lumière ressemble à un danger"),
            (lambda d: rank(d, 4)["light"].update(every_s=3), "elle ne clignote pas"),
            (lambda d: d["evolution"]["light"].update(ground_shape="circle"), "rien au sol"))

    def test_seniority_and_cities(self):
        patch = lambda d, i: d["evolution"]["patches"]["records"][i]
        self.each(
            (lambda d: d["evolution"]["knots"].update(tide_days=30), "une marée dure pareil"),
            (lambda d: d["evolution"]["ages"].pop(4), "une année entière a son nom"),
            (lambda d: d["evolution"]["ages"].reverse(), "ancienneté : dans l'ordre"),
            (lambda d: d["evolution"]["rules"]["finished"].append("recipe"), "ce que l'or accélère ne compte pas"),
            (lambda d: title(d, "high_sea").pop("living"), "un seul passe de main en main"),
            (lambda d: title(d, "high_sea")["source"].update(kind="champion"), "ses deux titres"),
            (lambda d: d["evolution"]["champion"]["steps"].update(only_in="anywhere"), "une trace dirait où l'on se cache"),
            (lambda d: patch(d, 0).update(titan_id="titan_cindre"), "pièces : une par Titan"),
            (lambda d: patch(d, 0).update(sign="sign_rien"), "patch_orea : signe inconnu"),
            (lambda d: patch(d, 2)["source"].update(ids=["nulle_part"]), "patch_ostrelle : quartier inconnu"),
            (lambda d: (d["zones"].update(vide={}), patch(d, 2)["source"].update(ids=["vide"])), "patch_ostrelle : rien ne se termine"),
            (lambda d: patch(d, 2)["source"]["ids"].append("cindre"), "cindre : dans deux villes"))

    # -- tenues -----------------------------------------------------------------
    def test_pieces(self):
        self.each(
            (lambda d: piece(d, "sail_coat").update(triangles=9000), "sail_coat : trop de triangles"),
            (lambda d: piece(d, "sail_coat").update(zones=["face"]), "sail_coat : endroit, matière ou usure"),
            (lambda d: piece(d, "sail_coat").update(materials=["or"]), "sail_coat : endroit, matière ou usure"),
            (lambda d: piece(d, "sail_coat")["size_cm"].update(depth=40), "sail_coat : dépasse trop"),
            (lambda d: piece(d, "sail_coat").update(hides=["genou"]), "cache une plaque inconnue"),
            (lambda d: piece(d, "sail_coat").update(hides=[p["zone"] for p in d["evolution"]["plates"]]), "outfit_year_one_coat : on ne voit plus assez de plaques"),
            (lambda d: piece(d, "sail_coat").update(shows="film"), "sail_coat : montre quoi"),
            (lambda d: d["outfits"]["pieces"].append({**piece(d, "name_tag"), "id": "medal", "name": "Médaille"}), "jamais portées : ['medal']"),
            (lambda d: d["outfits"]["rules"]["mend"].update(npc="personne"), "tenues : perte et couture"),
            (lambda d: d["outfits"]["rules"].update(shop="here"), "ni puissance, ni argent"),
            (lambda d: d["outfits"]["keepsakes"].pop(), "un par donjon qui se fait sans aide"),
            (lambda d: d["outfits"]["prints"].pop(0), "motifs : un par issue"),
            (lambda d: d["outfits"]["rules"]["button"].update(quest="q_rien"), "bouton : quête inconnue"))

    def test_nothing_passes_through_anything(self):
        rule = lambda d: d["outfits"]["rules"]["contact"]
        self.each(
            (lambda d: rule(d).update(crossed_max_mm=3), "ce qui traverse d'un millimètre"),
            (lambda d: rule(d)["gap_mm"].update(cloth=0), "ce qui traverse d'un millimètre"),
            (lambda d: rule(d)["body"].reverse(), "repères du corps, de haut en bas"),
            (lambda d: rule(d)["body"][0].update(cm=190), "repères du corps, de haut en bas"),
            (lambda d: rule(d)["moves"].pop(7), "contact : gestes à essayer"),
            (lambda d: rule(d)["moves"].append(rule(d)["moves"][0]), "contact : gestes à essayer"),
            (lambda d: rule(d)["touches"].remove("monture"), "ce que touche une étoffe"),
            (lambda d: rule(d)["over"].reverse(), "ce que touche une étoffe"),
            (lambda d: piece(d, "name_tag").update(contact=piece(d, "half_cape")["contact"]), "name_tag : une étoffe flotte, une pièce rigide non"),
            (lambda d: piece(d, "half_cape").update(contact=piece(d, "molt_plate")["contact"]), "half_cape : une étoffe flotte, une pièce rigide non"),
            (lambda d: piece(d, "shoulder_lantern")["contact"].update(swing_deg=45), "shoulder_lantern : balance trop loin"),
            (lambda d: piece(d, "shoulder_lantern")["contact"].update(swing_deg=0), "shoulder_lantern : balance trop loin"),
            (lambda d: piece(d, "watch_cape")["size_cm"].update(height=95), "watch_cape : sa longueur mène à 58 cm du sol, pas au repère « mollet »"),
            (lambda d: piece(d, "watch_cape")["size_cm"].update(height=145), "watch_cape : traîne par terre"),
            (lambda d: piece(d, "half_cape")["size_cm"].update(height=55), "half_cape : sa longueur mène à 93 cm du sol, pas au repère « ceinture »"),
            (lambda d: piece(d, "half_cape")["contact"].update(to="sol"), "half_cape : sa longueur mène à"),
            (lambda d: piece(d, "long_scarf")["contact"].update(cape="over"), "long_scarf : flotte par-dessus la cape"),
            (lambda d: piece(d, "long_scarf")["contact"].update(cape="replaces"), "long_scarf : prend la place de la cape sans couvrir"),
            (lambda d: plate(d, 0).update(fits="Rien — du tout."), "plate_orea.fits"),
            (lambda d: piece(d, "sail_coat")["contact"].update(legs="L'ourlet."), "sail_coat.contact.legs"))
        self.each(
            (lambda d: piece(d, "sail_coat")["contact"].pop("legs"), "sail_coat : champs inconnus [], manquants ['legs']"),
            (lambda d: piece(d, "molt_plate")["contact"].update(swing_deg=10), "molt_plate : champs inconnus ['swing_deg']"),
            (lambda d: piece(d, "molt_plate")["contact"].update(moves="floats"), "molt_plate : champs inconnus ['text']"),
            (lambda d: piece(d, "molt_plate").pop("contact"), "molt_plate : champs inconnus [], manquants ['contact']"),
            (lambda d: plate(d, 0).pop("fits"), "plate_orea : champs inconnus [], manquants ['fits']"))

    def test_outfits(self):
        look = lambda d, name, i=0: outfit(d, name)["looks"][i]
        self.each(
            (lambda d: outfit(d, "wall")["pieces"].append("couronne"), "outfit_wall : pièce inconnue"),
            (lambda d: outfit(d, "wall")["pieces"].extend(["sail_coat", "watch_cape"]), "outfit_wall : trop de pièces, ou deux étoffes"),
            (lambda d: outfit(d, "wall")["pieces"].append("ember_bracer"), "outfit_wall : deux pièces au même endroit"),
            (lambda d: outfit(d, "wall").update(rarity="mythic"), "outfit_wall : rareté sans prix"),
            (lambda d: outfit(d, "wall").update(group="autres"), "outfit_wall : rareté sans prix de couture, ou groupe inconnu"),
            (lambda d: outfit(d, "wall").update(looks=[]), "outfit_wall : allures absentes"),
            (lambda d: look(d, "wall").pop("glow"), "outfit_wall.discreet : lumière sans pièce"),
            (lambda d: look(d, "wall").pop("sign"), "outfit_wall.discreet : signe"),
            (lambda d: look(d, "wall").update(print="print_saved"), "outfit_wall.discreet : motif inconnu, ou que rien ne porte"),
            (lambda d: look(d, "address").update(home="city_nulle"), "outfit_address.ostrelle : ville inconnue"),
            (lambda d: look(d, "storm_night").update(print="print_moved"), "outfit_storm_night.%s : le motif raconte une autre issue" % look(DATA, "storm_night")["id"]),
            (lambda d: look(d, "wall").update(main="#4a4541", trim="#c79a68"), "deux allures ont les mêmes couleurs"),
            (lambda d: look(d, "wall").update(main="#BLEU"), "couleur mal écrite"))

    def test_every_story_opens_one_look(self):
        looks = lambda d, name: outfit(d, name)["looks"]
        self.each(
            (lambda d: looks(d, "address").pop(), "outfit_address : quelqu'un finit q_walking_address sans aucune allure"),
            (lambda d: looks(d, "storm_night").pop(), "outfit_storm_night : il faut une allure par issue"),
            (lambda d: looks(d, "address")[0].pop("when"), "outfit_address : une allure par choix"),
            (lambda d: looks(d, "address")[0].update(when={"flag": ["coat_out"]}), "quelqu'un finit q_walking_address sans aucune allure"),
            (lambda d: outfit(d, "answer")["noticed"].pop(), "outfit_answer : une allure dont personne ne parle"),
            (lambda d: outfit(d, "wall").update(noticed=[]), "outfit_wall : une allure dont personne ne parle"))

    # -- ce qui se gagne --------------------------------------------------------
    def test_everything_can_be_earned(self):
        source = lambda d, name: outfit(d, name)["source"]
        offered = sum(m["when"] is None for m in DATA["missions"].values())            # celles que toutes les villes reçoivent, quelle que soit l'issue des votes
        self.each(
            (lambda d: source(d, "wall").update(kind="gold"), "outfit_wall : le serveur ne constate jamais « gold »"),
            (lambda d: source(d, "thousand").update(ids=["dg_rien"]), "outfit_thousand : source inconnue ['dg_rien']"),
            (lambda d: source(d, "snail").update(count=37), "outfit_snail : demande 37, l'année n'en offre que 36"),
            (lambda d: source(d, "thirteen").update(count=8), "outfit_thirteen : demande 8, l'année n'en offre que 7"),
            (lambda d: source(d, "around").update(count=offered + 1), "outfit_around : demande %d, l'année n'en offre que %d" % (offered + 1, offered)),
            (lambda d: source(d, "answer").update(ids=["q_kwang_last_oath"]), "outfit_answer : une voie ou un camp n'y a pas droit"),
            (lambda d: source(d, "answer").update(ids=["q_kwang_last_oath", "q_relay"]), "que tout le monde ne peut pas faire"),
            (lambda d: outfit(d, "thousand").update(opens_week=20), "outfit_thousand : s'annonce après avoir pu être gagnée"),
            (lambda d: outfit(d, "lit_window").update(opens_week=30), "outfit_lit_window : s'annonce après"),
            (lambda d: outfit(d, "births").update(opens_week=9), "outfit_births : s'annonce après"),
            (lambda d: source(d, "lit_window")["items"][0].update(item_id="rien"), "outfit_lit_window : matière inconnue"),
            (lambda d: source(d, "lit_window").update(quest="q_rien"), "outfit_lit_window : couture"),
            (lambda d: d["evolution"]["feats"][0].update(title_id="title_rien"), "exploits : titre inconnu"),
            (lambda d: d["evolution"]["feats"][0].update(title_id="title_rain"), "feat_first : son titre se gagne autrement"),
            (lambda d: d["evolution"]["feats"][0].update(source={"kind": "recipe", "ids": "all", "count": 1}), "feat_first : un exploit ne s'achète pas"),
            (lambda d: d["evolution"]["rules"]["groups"]["eleven"].pop(), "les donjons où l'on peut entrer seul"),
            (lambda d: d["evolution"]["rules"].update(raid_small_group=3), "raid : le petit nombre"))

    # -- textes -----------------------------------------------------------------
    def test_texts(self):
        self.each(
            (lambda d: outfit(d, "wall").update(name="Un nom beaucoup trop long pour un écran"), "outfit_wall.name"),
            (lambda d: outfit(d, "wall").update(text="Une phrase — coupée."), "outfit_wall.text"),
            (lambda d: outfit(d, "wall").update(text="Une phrase avec l'apostrophe droite."), "outfit_wall.text"),
            (lambda d: outfit(d, "wall")["noticed"][0].update(speaker="personne"), "outfit_wall.n1 : personnage inconnu"),
            (lambda d: outfit(d, "wall").update(name="Un escargot entier"), "même nom que"),
            (lambda d: title(d, "rain").update(name="Un escargot entier"), "même nom que"),
            (lambda d: outfit(d, "wall").update(text=outfit(d, "snail")["text"]), "outfit_wall.text"),
            (lambda d: title(d, "rain").update(hint="Rester dehors toute une tempête du serveur."), "title_rain.hint : « serveur »"),
            (lambda d: d.update(shop={"records": [{"name": "Fil d’étoile"}]}), "boutique : elle vend un nom qui se gagne"))

    def test_a_missing_shop_does_not_silence_its_check(self):
        with mock.patch.object(check, "SHOP", check.SHOP.with_name("absente.json")), self.assertRaises(FileNotFoundError):
            check.load()

    def test_words_and_tables_say_the_same_numbers(self):
        self.each(
            (lambda d: d["evolution"]["rules"].update(grow_days=5), "pousse : la phrase ne dit pas « cinq »"),
            (lambda d: d["evolution"]["knots"].update(days_needed=4), "nœuds : la phrase ne dit pas « quatre »"),
            (lambda d: d["evolution"]["champion"].update(dungeons_min=5), "Pleine mer : la phrase ne dit pas « cinq »"),
            (lambda d: d["experience"]["rules"].update(gap_levels=4), "écart de niveau"),
            (lambda d: d["experience"]["rules"].update(cap_level=30), "la phrase ne dit pas le bon niveau"),
            (lambda d: d["outfits"]["rules"]["mark"].update(max=7), "point de travers"),
            (lambda d: gain(d, "mission").update(per_week=5), "missions : la phrase"),
            (lambda d: outfit(d, "crafts")["source"].update(count=20), "outfit_crafts : ses phrases ne disent pas « vingt »"),
            (lambda d: title(d, "helpful")["source"].update(count=30), "title_helpful : ses phrases ne disent pas « trente »"))


class CurveTest(unittest.TestCase):
    """Règles pures de la courbe, sans serveur."""
    X = DATA["experience"]

    def test_curve_and_its_inverse(self):
        cap = self.X["rules"]["cap_level"]
        for level in range(1, cap + 1):
            self.assertEqual(R.level_of(self.X, R.needed(self.X, level)), level)
            if level > 1:
                self.assertEqual(R.level_of(self.X, R.needed(self.X, level) - 1), level - 1)
        self.assertEqual(R.level_of(self.X, 10 ** 9), cap)

    def test_lift_carries_from_afar_and_never_too_much(self):
        x = {"rules": {"square": 100, "cap_level": 24, "lift_max": 1000}}
        got = R.lift(x, [("a", 1), ("b", 1), ("c", 1), ("d", 6)])          # niveau 6 : 2 500 points
        self.assertEqual(got, {"a": 500, "b": 1500, "c": 2500, "d": 2500})

    def test_real_lift_never_jumps_and_never_goes_down(self):
        points = [row["points"] for row in self.X["lift"]]
        self.assertEqual(points, sorted(points))
        self.assertLessEqual(max(b - a for a, b in zip([0] + points, points)), self.X["rules"]["lift_max"])

    def test_plates_grow_one_at_a_time(self):
        week = 168
        self.assertEqual(R.growth((), 0, week), (0, None))
        self.assertEqual(R.growth((0,), 0, week), (0, 0.0))
        self.assertEqual(R.growth((0,), 84, week), (0, .5))
        self.assertEqual(R.growth((0,), 168, week), (1, None))
        self.assertEqual(R.growth((0, 0, 0), 168 * 2.25, week), (2, .25))               # trois ouvertes d'un coup : l'une après l'autre
        self.assertEqual(R.growth((0, 500), 500, week), (1, 0.0))                       # rien ne pousse avant l'heure
        self.assertEqual(R.growth((128.1,), 128.1, week), (0, 0.0))                     # 128,1 + 168 − 128,1 dépasse 168 d'un rien : la part ne passe jamais sous zéro
        self.assertEqual(R.ripe((0, 10, 1000), week), [168, 336, 1168])

    def test_counting(self):
        groups = {"eleven": ["a", "b"]}
        self.assertEqual(R.have({"ids": "all", "count": 5}, {"a", "c"}, groups), 2)
        self.assertEqual(R.have({"ids": "eleven", "count": 5}, {"a", "c"}, groups), 1)
        self.assertEqual(R.have({"ids": ["e_03"], "count": 3}, {"e_03:64", "e_03:65", "e_04:91"}, groups), 2)
        self.assertEqual(R.have({"ids": "all", "count": 3}, {"a", "b", "c", "d"}, groups), 3)     # jamais plus que demandé
        self.assertEqual(R.have({"ids": "all", "count": 50}, 12, groups), 12)


if __name__ == "__main__":
    unittest.main()
