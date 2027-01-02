"""Oréa dans le paquet d'Unreal : sa place, sa paupière, et l'eau qui tombe de sa carapace.

    python -m unittest tests.scenes.test_titan
"""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "tools" / "scenes")]
import arrivee  # noqa: E402
import cuire  # noqa: E402
import gst  # noqa: E402

FICHE = json.loads((RACINE / "design" / "scenes" / "arrivee_voile.json").read_text("utf-8"))
IPS = cuire.IPS


def unreal(tangage, lacet, roulis):
    """La matrice qu'Unreal tire de ses trois angles (FRotationMatrix), une colonne par axe."""
    (sp, cp), (sy, cy), (sr, cr) = ((math.sin(a), math.cos(a)) for a in map(math.radians, (tangage, lacet, roulis)))
    return np.array([[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp], [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]]).T


class Titan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sc = arrivee.Scene(FICHE, "kwang")
        cls.n = int(FICHE["duree"] * IPS) + 1
        cls.pieces = {p["nom"]: p for p in cuire.cuire_titan(cls.sc, cls.n)}

    def test_les_angles_sont_ceux_d_unreal(self):
        g = np.random.default_rng(3)
        for a in g.uniform([-80, -175, -175], [80, 175, 175], (40, 3)):
            np.testing.assert_allclose(cuire.angles(unreal(*a)), a, atol=1e-8)

    def ou(self, nom, p, t):
        """Un point d'une pièce, donné dans le repère du quai, là où Unreal le mettra entre deux clés."""
        c = np.array(self.pieces[nom]["cles"])
        k = [np.interp(t * IPS, c[:, 0], c[:, i]) for i in range(1, 7)]
        o = self.sc.titan
        base = o.oeil if nom == "Paupiere" else np.array([0, 0, -FICHE["sol"]])
        return unreal(k[3], k[4], k[5]) @ (o.ici(p) - base) + np.array(k[:3]) / 100

    def test_chaque_point_suit_le_pas(self):
        """Entre deux clés, la tête reste à cinq centimètres de sa place : elle est à treize cents mètres."""
        loin = np.array([[-1560., -60., 210.], [-1300., 250., 70.]])
        for t in np.arange(.05, FICHE["duree"], 1.37):
            for p in loin:
                np.testing.assert_allclose(self.ou("Tete", p, t), self.sc.titan.suit(self.sc.titan.ici(p), t), atol=.05)
        self.assertEqual(len(self.pieces["Bord"]["cles"]), 1, "le bord porte le quai : il ne bouge pas par rapport à lui")
        self.assertEqual(self.pieces["Bord"]["cles"][0][1:], [0, 0, -7801.8, 0, 0, 0])

    def test_la_paupiere_s_ouvre_autour_de_l_oeil(self):
        o, cil = self.sc.titan, np.array([-1400., 20., 300.])
        for t in (10., 40.5, 41.4, 42.2, 43., 43.9, 100.):
            R, T = o.pose(t)
            juste = R @ o.paupiere(t) @ (o.ici(cil) - o.oeil) + R @ (o.oeil - o.pivot) + o.pivot + T
            np.testing.assert_allclose(self.ou("Paupiere", cil, t), juste, atol=.05)
        fermee, ouverte = self.ou("Paupiere", cil, 40.), self.ou("Paupiere", cil, 50.)
        self.assertGreater(np.linalg.norm(fermee - ouverte), 8)

    def test_elle_s_arrete_au_treizieme(self):
        c = np.array(self.pieces["Tete"]["cles"])
        fin = c[c[:, 0] > (FICHE["coups"]["treizieme"] + 20) * IPS][:, 1:4]
        self.assertLess(np.ptp(fin, axis=0).max(), 2, "deux centimètres, sur trois cents mètres de tête")

    def test_l_eau_tombe_quand_le_pied_se_pose(self):
        with tempfile.TemporaryDirectory() as d:
            g, m = cuire.filets(self.sc, self.n, Path(d))
            _, _, places, tailles, _ = gst.relire(Path(d) / Path(g["fichier"]).name)
        noms = [o[0] for o in m["os"][1:]]
        self.assertEqual(len(noms), len(FICHE["titan"]["eau"]) + len(FICHE["titan"]["brins"]))
        self.assertEqual(len(m["tailles"]), len(noms))
        large = np.stack([np.asarray(tailles[o]).reshape(self.n, -1)[:, 1] for o in noms], 1)
        self.assertTrue(np.isfinite(large).all())
        bord = large[:, :len(FICHE["titan"]["eau"])]
        for pas in range(8, 73, 8):                                       # chaque pas amène l'eau, et chaque joint la rend à son heure
            avant, apres = bord[int((pas - .2) * IPS)], bord[pas * IPS:int((pas + 3) * IPS)]
            self.assertTrue((apres.max(0) > avant + .3).all(), f"au pas de {pas} s")
            self.assertGreater(len(set(apres.argmax(0).tolist())), 6, "ils ne tombent pas tous ensemble")
        self.assertLess(large[110 * IPS:].max(), .01, "à la fin, plus une goutte")


if __name__ == "__main__":
    unittest.main()
