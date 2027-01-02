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
import maison
import plan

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


class Plan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.liste = plan.boites()

    def test_on_va_partout(self):
        """Du ponton, un héros de 34 cm de rayon atteint le feu, la table, le lit, les livres, les trophées et l'étage."""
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
