"""Ce que les mains tiennent, elles le tiennent vraiment : la corde, les planches, la boussole. Et chaque lanterne claque là où elle s'ouvre.

Les corps du jeu ne sont pas dans le dépôt : ces essais jouent la scène sur le squelette public des gestes de combat,
mis à la taille de chacun.

    python -m unittest tests.scenes.test_prises
"""
import importlib.util
import json
import math
from pathlib import Path
import sys
import unittest

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools" / "scenes"))
import arrivee  # noqa: E402
from acteur import Acteur  # noqa: E402
from cameras import Cadreur  # noqa: E402

_s = importlib.util.spec_from_file_location("scenes_sons", RACINE / "tools" / "scenes" / "sons.py")      # les effets de combat ont aussi leur « sons »
sons = importlib.util.module_from_spec(_s)
_s.loader.exec_module(sons)

DESSINS = RACINE / "design" / "scenes"
FICHE = json.loads((DESSINS / "arrivee_voile.json").read_text("utf-8"))
REPOS = json.loads((RACINE / "design" / "vfx" / "squelette.json").read_text("utf-8"))["repos"]
TETE = {"Toumandre": 1.86, "Arpemonde": 1.64, "Voltebrise": 1.53, "héros": 1.61, "Vadrille": 1.54}      # hauteur de l'os de la tête, en mètres
IMAGE = 2.39                                                                                        # largeur de l'image sur sa hauteur
GUIDES = {"kwang": "Toumandre", "yin": "Voltebrise", "voyageur": "Arpemonde"}


def acteur(nom):
    e = TETE[nom] / REPOS["head"][2]
    return Acteur({k: np.array(v) * e for k, v in REPOS.items()})


class Prises(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenes = {v: arrivee.Scene(FICHE, v) for v in GUIDES}

    def joue(self, voie, nom, instants):
        sc, a = self.scenes[voie], acteur(nom)
        for t in instants:
            p, objets = sc.roles[nom][1](t)
            yield float(t), p, objets, a.jouer(p)

    def test_les_mains_arrivent_ou_le_geste_les_veut(self):
        """Une main qui manque son but de plus de huit centimètres tient le vide, et cela se voit."""
        for voie, guide in GUIDES.items():
            for nom in (guide, "héros", "Vadrille"):
                fin = self.scenes[voie].roles[nom][2] or FICHE["duree"]
                for t, _, _, (_, _, manque) in self.joue(voie, nom, np.arange(.25, fin, .5)):
                    for os_ in ("hand_r", "hand_l"):
                        self.assertLess(manque.get(os_, 0.), .08, f"{nom} ({voie}), {os_} à {t} s")

    def test_la_paume_de_toumandre_touche_les_planches(self):
        for t, _, _, (_, x, _) in self.joue("kwang", "Toumandre", (105.5, 106.5, 107.5)):
            self.assertLess(x["hand_r"][2], .12, t)       # le poignet, au-dessus d'une paume à plat
            self.assertGreater(x["hand_r"][2], .02, t)

    def test_la_boussole_pend_a_un_lacet_qui_ne_s_allonge_pas_et_montre_le_large(self):
        """Elle fait un tour complet et un quart, sans saut d'une image à l'autre, puis son aiguille reste vers la mer, au sud du quai."""
        long_, avant, tour = [], None, 0.
        for t, p, o, (_, x, _) in self.joue("voyageur", "Arpemonde", np.arange(83.5, 110, 1 / 30)):
            cou, main = x["neck_01"], x["hand_l"] if np.linalg.norm(x["hand_l"] - o["boussole"][2][:, 3]) < np.linalg.norm(x["hand_r"] - o["boussole"][2][:, 3]) else x["hand_r"]
            long_.append(np.linalg.norm(o["cordon"][2][:, 3] - o["boussole"][2][:, 3]))
            self.assertLess(np.linalg.norm(o["boussole"][2][:, 3] - cou), .62, t)
            if t > 85:
                self.assertLess(np.linalg.norm(o["boussole"][2][:, 3] - main), .13, f"il la tient à {t:.1f} s")
            B, n = o["boussole"][2][:, :3], o["aiguille"][2][:, 0]
            a = math.degrees(math.atan2(n @ B[:, 1], n @ B[:, 0]))
            if t > 88 and avant is not None:
                d = (a - avant + 180) % 360 - 180
                tour += d
                self.assertLess(abs(d), 25, f"l'aiguille saute à {t:.2f} s")
            avant = a
            if t > 109:
                self.assertGreater(n[1] / math.hypot(n[0], n[1]), .97, "elle montre le large")
        self.assertLess(max(long_) - min(long_), 1e-6)
        self.assertGreater(abs(tour), 360)

    def test_chacun_des_trois_guides_a_son_cadre(self):
        """À la fin du plan, le visage de celui que l'on suit est dans l'image, et la caméra n'y est pas entrée."""
        for voie, guide in GUIDES.items():
            sc = self.scenes[voie]
            cad = Cadreur(sc, acteur)
            plan = next(p for p in FICHE["plans"] if p["id"] == "s10")
            for t in (109., 109.9):
                oeil, vise, champ = cad(t, plan)
                _, x, _ = acteur(guide).jouer(sc.roles[guide][1](t)[0])
                av = vise - oeil
                av = av / np.linalg.norm(av)
                dr = np.cross(av, [0, 0, 1.])
                dr /= np.linalg.norm(dr)
                # le dessus du cou et le milieu du visage, un peu au-dessus de l'os de la tête
                d = x["head"] + [0, 0, .07] - oeil
                h = math.tan(math.radians(champ / 2))
                gauche, haut = d @ dr / (d @ av) / h, d @ np.cross(dr, av) / (d @ av) / h * IMAGE
                self.assertLess(abs(gauche), .95, f"{guide} sort par le côté à {t} s")
                self.assertLess(abs(haut), 1.15, f"{guide} sort par le haut ou le bas à {t} s")
                self.assertGreater(np.linalg.norm(d), .35, guide)


class Lanternes(unittest.TestCase):
    class Banque:
        """Une banque sans fichiers : les prises y portent seulement un numéro."""

        def prises(self, famille):
            return [f"{famille}_{i:02d}.wav" for i in range(1, 5)]

    def test_chaque_lanterne_claque_a_sa_place_et_a_son_instant(self):
        f = json.loads((DESSINS / "arrivee_sons.json").read_text("utf-8"))
        o = json.loads((DESSINS / "arrivee_lanternes.json").read_text("utf-8"))["ouvertures"]
        self.assertEqual(len(o), FICHE["voile"]["lanternes"])
        for g in f["gestes"]:
            if "source" in g:
                g["places"] = json.loads((DESSINS / g["source"][0]).read_text("utf-8"))[g["source"][1]]
        ev = [e for e in sons.deplier(f, self.Banque()) if "place" in e]
        self.assertEqual(len(ev), len(o))
        attendu = {}
        for t, *place in o:
            attendu.setdefault(tuple(place), []).append(t)
        for e in ev:
            t = attendu[tuple(e["place"])]
            self.assertLess(min(abs(e["t"] - q) for q in t), .09)
        premier, dernier = min(x[0] for x in o), max(x[0] for x in o)
        self.assertGreater(premier, 8., "aucune ne s'ouvre avant le premier effort des équipes")
        self.assertLess(dernier, 32., "toutes sont ouvertes avant que l'on voie la voile depuis l'eau")


if __name__ == "__main__":
    unittest.main()
