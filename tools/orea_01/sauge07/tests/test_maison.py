"""Maison Sauge 07 : chaque pièce tient debout, et la maison meublée se visite. Sans Blender ni Unreal."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ICI))
import controle
import corps
import maison
import plan
from toile import Toile

TABLE = json.loads((ICI / "matieres.json").read_text("utf-8"))["matieres"]
NOMS = list(dict.fromkeys([n for l in (*maison.FIXES.values(), *maison.ETAGE.values()) for n in l] + [p[0] for p in maison.POSES] + maison.EN_PLUS))


def empreinte(t):
    P, F, T, m, C, _ = t.tout()
    h = hashlib.sha256()
    for a in (P.round(6), F, T.round(5), C.round(5)):
        h.update(a.tobytes())
    h.update("|".join(m).encode())
    return h.hexdigest()


class Pieces(unittest.TestCase):
    def test_chaque_piece(self):
        """Des points finis, autant de matières connues que de faces, aucune face à l'envers, un poids tenu."""
        for nom in NOMS:
            with self.subTest(nom):
                t = maison.toile(nom)
                P, F, T, m, C, _ = t.tout()
                self.assertTrue(np.isfinite(P).all() and np.isfinite(T).all())
                self.assertEqual(len(m), len(F))
                self.assertLessEqual(set(m), set(TABLE))
                self.assertLess(F.max(), len(P))
                self.assertTrue((C >= 0).all() and (C <= 1).all())
                self.assertEqual(controle.retournes(t), [])
                self.assertLess(t.triangles, 200_000 if nom == "Ardoises" else 180_000)        # un toit posé ardoise par ardoise
                self.assertIn(maison.climat(nom), ("", "_Bati", "_Dehors", "_Vent"))
                for c, s, *angles in t.creux:
                    self.assertGreater(min(s), 0)
                    self.assertTrue(np.isfinite([*c, *s, *angles]).all())

    def test_memes_graines_meme_piece(self):
        """Refaite de zéro, une pièce est la même au point près : le PC et la relecture parlent de la même maison."""
        for nom in ("Porte", "Assiette", "TabouretA" if "TabouretA" in NOMS else "Tabouret", "PotA", "Coussin"):
            self.assertEqual(empreinte(maison._module(nom)[1]()), empreinte(maison._module(nom)[1]()), nom)

    def test_miroir(self):
        a, b = maison._module("VoletMiroir")[1](), maison._module("VoletMiroir")[1]()
        P = a.tout()[0]
        b.miroir()
        np.testing.assert_allclose(b.tout()[0], P * (-1, 1, 1))
        self.assertEqual(controle.retournes(b), [])
        np.testing.assert_allclose(b.miroir().tout()[0], P)


    def test_aucun_bois_devant_une_ouverture(self):
        """Rives, consoles et aisseliers passent à côté des fenêtres : aucun bois du toit ne mord dans une baie, à trois centimètres près, ceux du dormant."""
        P, F, *_ = maison.toile("Rives").tout()
        centres = np.array([P[f[f >= 0]].mean(0) for f in F])
        larg, bas, haut = corps.FENESTRON
        for mur, c in corps.FENESTRONS:
            n, axe = np.array(mur.n), np.array(mur.u)
            dehors = centres @ n - np.array(mur.o) @ n
            long = centres @ axe - np.array(mur.o) @ axe
            devant = (abs(long - c) < larg / 2 - .03) & (centres[:, 2] > bas) & (centres[:, 2] < haut) & (dehors > 0) & (dehors < 1)
            self.assertEqual(int(devant.sum()), 0, (mur.n, c))

    def test_aucune_face_pincee(self):
        """Les pointes et les pôles perdent leurs faces sans surface avant l'export : le compte du kit est celui d'Unreal."""
        t = Toile("essai").pose([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 0)], [(0, 1, 2, 3), (0, 1, 2, 4), (0, 4, 1, 2), (0, 4, 1, 1)], np.zeros((4, 4, 2)) + np.arange(4)[None, :, None], "Lin")
        self.assertEqual(t.triangles, 8)
        t.epure()
        self.assertEqual(t.triangles, 4)
        self.assertEqual([sorted(f[f >= 0] % 4) for f in t.tout()[1]], [[0, 1, 2, 3], [0, 1, 2], [0, 1, 2]])
        self.assertEqual(len(t.M), 3)
        for nom in ("GirouetteAxe", "Bocaux", "Rosace"):
            t = maison._module(nom)[1]()
            avant, aire = t.triangles, controle.retournes(t)
            t.epure()
            P, F, *_ = t.tout()
            q = np.where(F >= 0, F, F[:, [2]])
            self.assertEqual(t.triangles, Toile("x").pose(P, F, np.zeros((len(F), 4, 2)), "Lin").epure().triangles)      # une seule passe suffit
            self.assertLessEqual(t.triangles, avant)
            self.assertEqual(controle.retournes(t), aire)


class Plan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.liste = plan.boites()

    def test_on_va_partout(self):
        """Du ponton, un héros de 36 cm de rayon atteint le feu, la table, le lit, les livres, les trophées et l'étage."""
        va = plan.acces(self.liste)
        self.assertEqual([k for k, v in va.items() if not v], [])

    def test_aucun_meuble_dans_un_autre(self):
        self.assertEqual(plan.chocs(self.liste), [])

    def test_porte_fermee(self):
        """Fermée, la porte arrête vraiment le visiteur : personne n'entre par un jour entre deux boîtes."""
        va = plan.acces(plan.boites(ouverture=0))
        self.assertEqual([k for k, v in va.items() if v], [])

    def test_meubles_dans_la_piece(self):
        for nom, x, y, z, a, groupe in maison.POSES:
            if groupe.startswith(("Exemple", "Vie")):
                appui = z > .8 and -.12 <= y <= 0                                # posé sur la tablette d'une fenêtre, dans l'épaisseur du mur
                self.assertTrue(-maison.M <= x <= maison.M and (0 <= y <= maison.P or appui) and z > -.01, nom)


if __name__ == "__main__":
    unittest.main()
