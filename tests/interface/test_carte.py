import json
import random
import re
import tempfile
import unittest
from pathlib import Path

from tests.interface import parite
from tools.estate.game import COMMANDS
from tools.estate.world import Refused
from tools.interface import donnees, images, partie
from tools.interface.essais import carte
from tools.story.data import DATA, read, table
from tools.world.ronde import Ronde

ATLAS = Path(__file__).resolve().parents[2] / "native" / "interface" / "atlas.cpp"


def inside(m, p):
    return -1e-6 <= m[0] * p["x"] + m[1] * p["y"] + m[2] <= 1 + 1e-6 and -1e-6 <= m[3] * p["x"] + m[4] * p["y"] + m[5] <= 1 + 1e-6


class Carte(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.places = donnees.Places()
        cls.data = carte.build(cls.places, "Yin")
        cls.world = cls.data["monde"]

    def test_marker(self):
        """Le repère personnel : la page garde le dernier posé, et n'attend aucune réponse du serveur."""
        dice, mark, operations, wanted = random.Random(11), None, [], []
        for _ in range(120):
            kind = dice.random()
            if kind < .6:
                x, y = round(dice.uniform(-9000, 9000), 1), round(dice.uniform(-9000, 9000), 1)
                sheet, name = dice.choice(self.world["feuilles"])["id"], dice.choice(("", "Halle d’Oréa"))
                operations.append(["poser_repere", sheet, f"{x:.1f}", f"{y:.1f}", name])
                mark = {"feuille": sheet, "nom": name, "at": [x, y]}
            elif kind < .85:
                operations.append(["retirer_repere"])
                mark = None
            else:
                operations.append(["temps", dice.choice((60, 3600))])
            wanted.append(mark)
        for got, mark in zip(parite.replay("carte", operations), wanted):
            self.assertIsNone(got["raison"])
            self.assertEqual(got["etat"]["repere"], mark)

    def test_nothing_the_server_does_not_know(self):
        """L'écran ne demande que son repère et l'ouverture du journal : aucun voyage instantané, aucune règle nouvelle."""
        self.assertEqual(set(re.findall(r'ask\("(\w+[\w.]*)"', ATLAS.read_text("utf-8"))), {"poser_repere", "retirer_repere", "ouvrir_ecran"})
        self.assertFalse({"poser_repere", "retirer_repere"} & set(COMMANDS))

    def test_fighting_rules(self):
        """Le mot « combat entre joueurs » apparaît là où entrer sans confirmer est refusé, et nulle part ailleurs."""
        game, risks = partie.build().game, self.world["risques"]
        rules = {z["id"]: z for z in read(DATA.parent / "world_rules.json")["zones"]}
        zones = {z["id"]: z for z in self.world["zones"]}
        self.assertEqual(set(zones), set(table("zones")))
        refused = 0
        for zone, row in zones.items():
            try:
                game.truces.enter(partie.ME, zone)
                asked = False
            except Refused as e:
                self.assertIn("autorise le combat entre joueurs", str(e))
                asked = True
            refused += asked
            risk = risks[row["risque"]]
            self.assertEqual(risk["combat"], asked, zone)
            self.assertEqual(risk["accord"], asked, zone)
            self.assertEqual(risk["perte"], rules[table("zones")[zone]["risk"]]["full_loot"], zone)
        self.assertGreater(refused, 0)
        self.assertLess(refused, len(zones))

    def test_titans_walk_like_the_world(self):
        """La place interpolée par l'écran reste à moins de dix mètres de la vraie (un point de la carte en couvre 26), et l'arrêt annoncé est le bon."""
        ronde, dice = Ronde.load(), random.Random(3)
        titans = {t["zone"]: t for t in self.world["titans"]}
        self.assertEqual(set(titans), {w.zone for w in ronde.walkers})
        for w in ronde.walkers:
            t = titans[w.zone]
            self.assertEqual((t["tour"], t["decalage"], len(t["trace"])), (ronde.lap, ronde.offset, 3 * ronde.lap / t["pas"]))
            for _ in range(60):
                now = self.data["heure"] + dice.randrange(10 ** 6)
                pose, time = ronde.pose(w, now), (now + t["decalage"]) % t["tour"]
                i, k = divmod(time / t["pas"], 1)
                a, b = (t["trace"][3 * n:3 * n + 2] for n in (int(i), (int(i) + 1) % (len(t["trace"]) // 3)))
                self.assertLess(abs(a[0] + (b[0] - a[0]) * k - pose.x) + abs(a[1] + (b[1] - a[1]) * k - pose.y), 10, w.zone)
                here = next((c for c in t["appels"] if c["de"] <= time < c["a"]), None)
                self.assertEqual(here is not None, pose.halted)
                nxt = here or min(t["appels"], key=lambda c: (c["de"] - time) % t["tour"])
                self.assertEqual(nxt["nom"], ronde.stops[pose.stop].name)
                self.assertAlmostEqual(here["a"] - time if here else (nxt["de"] - time) % t["tour"], pose.left, 6)

    def test_meetings(self):
        """Deux villes se croisent là où leurs deux horaires le disent."""
        calls = {(t["zone"], c["de"], c["nom"]): c["croise"] for t in self.world["titans"] for c in t["appels"] if c["croise"]}
        self.assertTrue(calls)
        for (zone, start, stop), other in calls.items():
            self.assertEqual(calls.get((other, start, stop)), zone)

    def test_every_place_holds(self):
        """Lieux uniques, feuilles connues, arches par paires, et chaque lieu dans l'image de sa carte."""
        sheets, places = {s["id"]: s for s in self.world["feuilles"]}, {p["id"]: p for p in self.world["lieux"]}
        self.assertEqual(len(places), len(self.world["lieux"]))
        self.assertEqual(set(sheets), set(table("zones")) | {donnees.WORLD})
        for p in places.values():
            self.assertTrue(p["nom"], p["id"])
            self.assertIn(p["feuille"], {"", *sheets})
            self.assertIn(p.get("vers", ""), {"", *sheets})
            if p["feuille"] and p["genre"] != "titan":
                self.assertTrue(inside(self.places.maps[p["feuille"]]["m"], p), p["id"])
            if p["genre"] == "portail":
                twin = places[p["jumeau"]]
                self.assertEqual(twin["jumeau"], p["id"])
                self.assertNotEqual(twin["feuille"], p["feuille"])
        arches = read(DATA / "world" / "orea.json")["arches"]
        self.assertEqual({p["id"] for p in places.values() if p["genre"] == "portail"}, {f"{a['id']}_{e}" for a in arches for e in "ab"})
        self.assertEqual({p["id"] for p in places.values() if p["genre"] == "ruine"}, set(table("ruins")))
        self.assertEqual({p["vers"] for p in places.values() if p["genre"] == "zone" and not p["feuille"]}, {s["id"] for s in sheets.values() if not s["parent"]} - {donnees.ROUTE})
        self.assertEqual([places["zone:lauze_valley"][k] for k in "xy"], read(DATA / "world" / "land.json")["lauze"]["p"])
        self.assertLessEqual(set(table("dungeons")), set(places))
        self.assertLessEqual(set(table("estate_plots")), set(places))

    def test_reads_both_surveys(self):
        """cartes.json (cartes_zones.py) et le relevé du quai (carte_orea.py) donnent des mètres vers la partie utile de l'image."""
        zones = {"cartes": {"ash_ravine": {
            "taille": [512, 512], "utile": [19, 0, 493, 512], "releve": True, "repere": {"nom": "monde", "axes": "x vers l'est, y vers le sud"},
            "transformation": {"matrice": [[.5, 0, 200], [0, .5, 100]]}, "echelle": {"largeur_utile_m": 948}, "lieux": [{"id": "a", "nom": "A", "type": "ruine", "zone": "ash_ravine", "m": [10, 20], "px": [205, 110]}]}}}
        quay = {"taille": [1024, 1024], "partie_utile": {"x": 0, "y": 0, "largeur": 948, "hauteur": 1024}, "unreal_vers_pixels": {"a": .1, "b": 0, "c": 474, "d": 0, "e": .1, "f": 512},
                "nord": {"degres_sens_horaire_depuis_le_haut": 0}, "lieux": [{"nom": "Phare", "objet": "Phare", "x": 0, "y": 30, "visible": True}, {"nom": "Caché", "objet": "X", "x": 1, "y": 1, "visible": False}]}
        with tempfile.TemporaryDirectory() as folder:
            textures = Path(folder) / "textures"
            textures.mkdir()
            (textures / "cartes.json").write_text(json.dumps(zones), "utf-8")
            (textures / "T_UI_Carte_orea_quay.json").write_text(json.dumps(quay), "utf-8")
            read_, surveys = donnees.Places(folder), images.maps(textures)
        m, p = read_.maps["ash_ravine"]["m"], read_.known["ash_ravine"][0]
        self.assertAlmostEqual(m[0] * p["x"] + m[2], (205 - 19) / 474, 6)
        self.assertAlmostEqual(m[4] * p["y"] + m[5], 110 / 512, 6)
        self.assertEqual(surveys["ash_ravine"]["uv"], [round(v, 6) for v in (19 / 512, 0, 493 / 512, 1)])
        m = read_.maps["orea_quay"]["m"]
        self.assertEqual([p["nom"] for p in read_.known["orea_quay"]], ["Phare"])
        self.assertAlmostEqual(m[2], .5)
        self.assertAlmostEqual(m[5], .5)
        north = read_.known["orea_quay"][0]                               # le relevé du quai compte y vers le nord, le jeu vers le sud
        self.assertEqual(north["y"], -30)
        self.assertAlmostEqual(m[4] * north["y"] + m[5], (512 - 300) / 1024, 6)
        self.assertEqual(surveys["orea_quay"]["uv"], [0, 0, round(948 / 1024, 6), 1])


if __name__ == "__main__":
    unittest.main()
