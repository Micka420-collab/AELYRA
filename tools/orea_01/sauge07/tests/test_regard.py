"""Aucune pièce de la maison n'a de trou dans Unreal. Demande Blender (ou le module bpy) : sans lui, ces essais sont sautés."""
import importlib.util
import sys
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ICI))
import maison
from formes import console, planche
from toile import Toile

BPY = importlib.util.find_spec("bpy") is not None
NOMS = list(dict.fromkeys([n for l in (*maison.FIXES.values(), *maison.ETAGE.values()) for n in l] + [p[0] for p in maison.POSES] + maison.EN_PLUS))
# Ce qui se voit sur la pièce seule et jamais dans la maison.
CACHE = {
    "Murs": "deux peaux d'enduit, le colombage ferme l'entre-deux",
    "Lit": "le laçage de corde, sous le matelas",
    "Chaise": "les brins de paille, pris dans le tressage",
    "ChaiseC": "les brins de paille, pris dans le tressage",
}


def juge(nom):
    import regard
    return nom, regard.perdus(maison.toile(nom))


def contre_un_appui(sens):
    """Vu seulement par-dessous ou depuis le mur : la pièce y est posée ou accrochée."""
    return sens[2] < -.55 or sens[1] > .55


@unittest.skipUnless(BPY, "bpy absent")
class Regard(unittest.TestCase):
    def test_le_controle_lui_meme(self):
        """Une planche et une console passent ; la même console cousue à l'envers, ou une applique posée à l'envers sur une planche, se voient."""
        import regard
        for nom, geste in {"planche": lambda t: planche(t, (0, 0, 0), (1, 0, 0), .2, .03, "Chene", (0, 0, 1)),
                           "console": lambda t: console(t, (0, 0, 1), (0, -1, 0), .46, .62, .26)}.items():
            with self.subTest(nom):
                t = Toile("Essai", 1)
                geste(t)
                self.assertEqual(regard.perdus(t, 4000), {})
                for f in t.F:
                    f[:] = np.where(f[:, 3:] < 0, f[:, [0, 2, 1, 3]], f[:, [0, 3, 2, 1]])
                self.assertGreater(sum(x[0] for x in regard.perdus(t, 4000).values()), .5)
        carre = np.array([(-.1, -.1, 0), (.1, -.1, 0), (.1, .1, 0), (-.1, .1, 0)], float)
        endroit, dos = (0, 1, 2, 3), (0, 3, 2, 1)
        for haut, ordre, attendu in ((.001, endroit, False), (.006, dos, True), (.001, dos, False)):
            t = Toile("Essai", 1)                                 # à un millimètre du bois, une applique absente ne laisse pas de trou
            t.pose(carre * 2, [endroit], carre[None, :, :2], "Chene", .5, 0., lisse=False)
            t.pose(carre + (0, 0, haut), [ordre], carre[list(ordre)][None, :, :2], "Laiton", .5, 0., lisse=False)
            self.assertEqual("Laiton" in regard.perdus(t, 6000), attendu, (haut, ordre))

    def test_chaque_piece(self):
        """Regardée de partout, aucune pièce ne perd plus de deux regards sur mille, sauf contre le sol, contre le mur, ou pour une raison écrite ici."""
        with ProcessPoolExecutor(3) as atelier:
            for nom, trous in atelier.map(juge, NOMS):
                with self.subTest(nom):
                    if nom not in CACHE:
                        self.assertEqual({m: x for m, x in trous.items() if not contre_un_appui(x[1])}, {})


if __name__ == "__main__":
    unittest.main()
