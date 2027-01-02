"""La cuisson des bêtes : la même image que celle des personnages, faite à plusieurs, et un masque que personne ne peint.

Demande le module bpy, pour les bases tangentes.
"""
import os
import signal
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI.parents[1])]

import goutte  # noqa: E402
from creatures import cuisson as Q  # noqa: E402
from creatures import teinte as T  # noqa: E402
from personnages import cuisson as C  # noqa: E402
from personnages import matieres  # noqa: E402

REGLAGES = dict(taille=128, sur=2, pas_occlusion=2, rayons=6, processus=2)


def lineaire(x):
    x = np.asarray(x, float) / 255
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


class Cuisson(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        p = mock.patch.dict(matieres.MATIERES, goutte.peintres())
        p.start()
        cls.addClassCleanup(p.stop)
        cls.m = goutte.monte(dossier=Path(t.name))
        cls.jeu = cls.m.range()
        cls.im = Q.cuit(cls.jeu, cls.m.scenes, teintes=goutte.teintes(), **REGLAGES)
        cls.plein = C.balaye(cls.jeu, REGLAGES["taille"])[1][::-1]

    def test_les_memes_images_que_la_cuisson_des_personnages(self):
        modele = C.cuit(self.jeu, self.m.scenes, 128, 2, pas_occlusion=2, rayons=6)
        for k, x in modele.items():
            np.testing.assert_array_equal(self.im[k], x, k)

    def test_le_nombre_de_processus_et_de_lots_ne_change_rien(self):
        with mock.patch.object(Q, "LOT", 700):
            morceaux = Q.cuit(self.jeu, self.m.scenes, teintes=goutte.teintes(), **{**REGLAGES, "processus": 3})
        seul = Q.cuit(self.jeu, self.m.scenes, teintes=goutte.teintes(), **{**REGLAGES, "processus": 1})
        for k, x in self.im.items():
            np.testing.assert_array_equal(morceaux[k], x, k)
            np.testing.assert_array_equal(seul[k], x, k)

    def test_le_masque_suit_la_peinture(self):
        """Repeindre la bête avec d'autres couleurs ou la teinter avec le masque donne presque la même image."""
        neuf = dict(FLANC=goutte.GARANCE.flanc, DESSOUS=goutte.GARANCE.dessous, CORNU=goutte.GARANCE.corne)
        with mock.patch.multiple(goutte, **neuf):
            voulue = lineaire(Q.cuit(self.jeu, self.m.scenes, masque=False, **REGLAGES)["BC"][..., :3])[self.plein]
        base, m = lineaire(self.im["BC"][..., :3])[self.plein], self.im["M"][self.plein] / 255
        faite = T.teinte(base, m[:, :3], goutte.LIVREE, goutte.GARANCE)
        avant, apres = np.abs(base - voulue).mean(), np.abs(faite - voulue).mean()
        self.assertGreater(avant, 0.08, "les deux livrées se ressemblent, l'essai ne prouve rien")
        self.assertLess(apres, 0.10 * avant)             # le reste vient des endroits sales ou usés, dont la clarté trompe un peu la formule
        self.assertLess(np.quantile(np.abs(faite - voulue), 0.99), 0.04)

    def test_le_masque_dit_ou_est_chaque_zone(self):
        m = self.im["M"][self.plein] / 255
        for i, z in enumerate(Q.ZONES):
            self.assertGreater(m[:, i].max(), 0.6, z)
            self.assertLess(m[:, i].min(), 0.05, z)
        self.assertLessEqual(m[:, :3].sum(1).max(), 1.02)
        self.assertGreater(np.ptp(np.quantile(m[:, 3], (0.05, 0.95))), 0.2, "l'apparence rare se poserait partout d'un coup")

    def test_la_peinture_retrouve_ses_couleurs(self):
        avant = goutte.FLANC
        with self.assertRaises(ZeroDivisionError), Q.decale(goutte, "FLANC", 0.1):
            self.assertAlmostEqual(goutte.FLANC[0][0], avant[0][0] + 0.1)
            1 / 0
        self.assertIs(goutte.FLANC, avant)

    def test_une_zone_inconnue(self):
        with self.assertRaisesRegex(ValueError, "zones de teinte inconnues : .'dos'"):
            Q.cuit(self.jeu, self.m.scenes, teintes={"dos": []}, **REGLAGES)

    def test_une_erreur_de_peinture_remonte_avec_sa_piece(self):
        def folle(c, rivets=None):
            return matieres.Couche(c, (np.nan, 0, 0), 0.5, 0.0)
        with mock.patch.dict(matieres.MATIERES, goutte_corne=folle), self.assertRaisesRegex(RuntimeError, "pied : couleur invalide"):
            Q.cuit(self.jeu, self.m.scenes, **REGLAGES)
        self.assertEqual(Q._T, {}, "la mémoire commune est rendue même après une erreur")

    def test_des_masques_qui_changent_d_un_lot_a_l_autre(self):
        p = self.m.sources["coque"]
        with mock.patch.object(p, "relief3d", lambda P, N, a: (0 * P[:, 0], {"grand": P[:, 0]} if len(P) > 100 else {})):
            with self.assertRaisesRegex(RuntimeError, "coque : ses masques changent d'un lot à l'autre, .'grand'"):
                Q.cuit(self.jeu, self.m.scenes, **REGLAGES)


class Ensemble(unittest.TestCase):
    """Le partage du travail, sans rien peindre."""

    def test_un_processus_bloque_ne_bloque_pas_la_cuisson(self):
        moi, fait = os.getpid(), Q._partage((6,))

        def tache(k):
            if k == 2 and os.getpid() != moi:
                signal.pause()                           # attend un signal qui ne vient pas
            fait[k] += 1 if fait[k] == 0 else 0
            return k
        Q._T["essai"] = tache
        self.addCleanup(Q._T.clear)
        with mock.patch.object(Q, "PATIENCE", 1.0):
            self.assertEqual(sorted(Q._a_plusieurs(_appelle, list(range(6)), 2)), list(range(6)))
        np.testing.assert_array_equal(fait, 1)

    def test_la_memoire_est_commune(self):
        a = Q._partage((3, 2), valeur=5)
        Q._T["essai"] = lambda k: a.__setitem__(k, k)
        self.addCleanup(Q._T.clear)
        Q._a_plusieurs(_appelle, [0, 1, 2], 2)
        np.testing.assert_array_equal(a[:, 0], [0, 1, 2])

    def test_openmp_interdit_de_se_dedoubler(self):
        with mock.patch("numba.threading_layer", return_value="omp"), mock.patch.object(Q.mp, "get_context", side_effect=AssertionError("aucun processus")):
            self.assertEqual(Q._a_plusieurs(str, [1, 2, 3], 4), ["1", "2", "3"])


def _appelle(k):
    return Q._T["essai"](k)


if __name__ == "__main__":
    unittest.main()
