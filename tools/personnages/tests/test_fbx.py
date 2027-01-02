"""Écriture et relecture d'un FBX par Blender, avec un squelette inventé. Demande le module bpy."""
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI.parents[1])]

from modeles import ecrit_squelette, personnage  # noqa: E402
from personnages import fichier as F  # noqa: E402
from personnages.squelette import Squelette  # noqa: E402

MATIERES = ["M_Corps", "M_Armure"]


class Fbx(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.d.cleanup)
        cls.dossier = Path(cls.d.name)
        cls.sq = Squelette(ecrit_squelette(cls.dossier / "sq.json"))
        cls.a = personnage(cls.sq)
        cls.f = F.ecrit_fbx(cls.a, cls.sq, cls.dossier / "essai.fbx", "SK_Essai", MATIERES)

    def test_le_fichier_rend_exactement_le_modele(self):
        r = F.controle(self.f, self.a, self.sq, MATIERES)
        self.assertEqual((r["triangles"], r["os"], r["matieres"]), (len(self.a.t), 5, MATIERES))
        self.assertLess(r["ecart_position_cm"], 0.001)
        self.assertLessEqual(r["os_par_sommet"], 4)

    def test_pas_de_racine_en_trop_ni_d_echelle_cachee(self):
        f = F.lit_fbx(self.f)
        self.assertEqual(f["os"]["racine"][0], "Armature")
        self.assertEqual(f["reglages"]["UnitScaleFactor"], 1.0)
        for n, (_, m) in f["os"].items():
            np.testing.assert_allclose(np.linalg.norm(m[:3, :3], axis=0), 1, atol=1e-5, err_msg=n)

    def refuse(self, motif, a=None, sq=None):
        with self.assertRaisesRegex(ValueError, motif):
            F.controle(self.f, a or self.a, sq or self.sq, MATIERES)

    def autre_squelette(self, **ecarts):
        sq = Squelette(self.dossier / "sq.json")
        for n, (dp, dr) in ecarts.items():
            o = sq.os[n]
            o.position = o.position + dp
            o.rotation = dr @ o.rotation
        return sq

    def test_os_deplace_d_un_dixieme_de_millimetre(self):
        self.refuse("os décalé", sq=self.autre_squelette(main=(np.array([0.01, 0, 0]), np.eye(3))))

    def test_os_tourne_d_un_dixieme_de_degre(self):
        t = np.radians(0.1)
        r = np.array([[np.cos(t), -np.sin(t), 0], [np.sin(t), np.cos(t), 0], [0, 0, 1]])
        self.refuse("os tourné", sq=self.autre_squelette(bras=(np.zeros(3), r)))

    def test_os_manquant(self):
        sq = self.autre_squelette()
        del sq.os["main"]
        self.refuse("os différents", sq=sq)

    def test_normales_changees(self):
        self.refuse("normales déviées", a=replace(self.a, n=self.a.n @ np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]])))

    def test_uv_changees(self):
        self.refuse("UV ont changé", a=replace(self.a, uv=self.a.uv * 0.99))

    def test_echelle_du_micro_relief_changee(self):
        self.refuse("UV de micro-relief", a=replace(self.a, uv2=self.a.uv2 * 1.01))

    def test_classe_de_micro_relief_changee(self):
        self.refuse("couleurs de sommet", a=replace(self.a, couleur=self.a.couleur[:, [1, 0, 2, 3]]))

    def test_les_deux_couches_d_uv_et_la_couleur_reviennent_intactes(self):
        f = F.lit_fbx(self.f)
        np.testing.assert_allclose(f["uv2"], self.a.uv2[self.a.t], atol=1e-5)
        np.testing.assert_allclose(f["couleur"], self.a.couleur[self.a.t], atol=1e-6)
        self.assertEqual({tuple(x) for x in f["couleur"].reshape(-1, 4)[:, :3].tolist()}, {(1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 0.0, 0.0)})

    def test_fichier_sans_micro_relief(self):
        from unittest import mock
        lu = F.lit_fbx(self.f)
        with mock.patch.object(F, "lit_fbx", return_value={**lu, "uv2": None, "couleur": None}):
            self.refuse("micro-relief absent")

    def test_matieres_inversees(self):
        self.refuse("matières mélangées", a=replace(self.a, matiere=1 - self.a.matiere))

    def test_triangles_perdus(self):
        self.refuse("triangles au lieu de", a=self.a.garde(np.arange(len(self.a.t) - 1)))


if __name__ == "__main__":
    unittest.main()
