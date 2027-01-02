"""L'arrivée à Oréa tient les règles de son histoire, et le format des gestes ne perd rien.

    python -m unittest tests.scenes.test_arrivee
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools" / "scenes"))
import arrivee  # noqa: E402
import expliquer  # noqa: E402
import gst  # noqa: E402

FICHE = json.loads((RACINE / "design" / "scenes" / "arrivee_voile.json").read_text("utf-8"))
TEXTES = json.loads((RACINE / "tools" / "scenes" / "apercu" / "arrivee_textes.json").read_text("utf-8"))


def ici(jeu, t):
    return np.asarray(jeu(t)[0].get("ici", (0, 0, 0)), float)


class Histoire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sc = arrivee.Scene(FICHE)
        cls.t = np.arange(0, FICHE["duree"], .1)
        cls.x = {n: np.array([ici(j, t) if not fin or t < fin else (np.nan,) * 3 for t in cls.t]) for n, (_, j, fin) in cls.sc.roles.items()}

    def test_les_plans_se_suivent_sans_trou(self):
        p = FICHE["plans"]
        self.assertEqual((p[0]["de"], p[-1]["a"]), (0, FICHE["duree"]))
        self.assertTrue(all(a["a"] == b["de"] for a, b in zip(p, p[1:])))
        self.assertEqual(len({q["id"] for q in p}), len(p))

    def test_douze_coups_puis_un_autre_au_pas_qui_manque(self):
        c = FICHE["coups"]
        self.assertEqual((c["nombre"], c["premier"] + c["nombre"] * c["ecart"]), (12, c["treizieme"]))
        self.assertEqual((c["treizieme"], c["treizieme"] % 8), (FICHE["arret"], 0))

    def test_sept_personnes_s_en_vont_et_pas_une_de_plus(self):
        partis = {n for n, (_, _, fin) in self.sc.roles.items() if fin is not None}
        self.assertEqual(partis, {"Vadrille", "Tardemain", "Fournaubin", "Versatout", "Indélébelle", "Écuelline", "Contrelise"})
        self.assertEqual(partis, {q["nom"] for q in FICHE["disparus"]["qui"]})
        self.assertEqual({fin for _, _, fin in self.sc.roles.values()} - {None}, {FICHE["arret"]})

    def test_personne_ne_marche_dans_personne(self):
        """Deux corps debout gardent trente centimètres entre leurs milieux. Deux couples se tiennent : le héros et Vadrille,
        et la petite sur les épaules de son père."""
        noms = list(self.x)
        x = np.stack([self.x[n][:, :2] for n in noms], 1)
        for i, a in enumerate(noms):
            d = np.linalg.norm(x[:, i + 1:] - x[:, i:i + 1], axis=-1)
            for k, b in zip(*np.nonzero(d < .30)):
                if {a, noms[i + 1 + b]} not in ({"héros", "Vadrille"}, {"petite", "foule 10"}):
                    self.fail(f"{a} et {noms[i + 1 + b]} sont à {d[k, b]:.2f} m à {self.t[k]:.1f} s")

    def test_la_petite_reste_sur_les_epaules_de_son_pere(self):
        """Même quand le quai trébuche : elle suit ses épaules à quelques centimètres, et jamais plus bas que lui."""
        ecart = np.linalg.norm(self.x["petite"][:, :2] - self.x["foule 10"][:, :2], axis=-1)
        self.assertLess(ecart.max(), .35)
        haut = [self.sc.roles["petite"][1](t)[0]["siege"] + self.x["petite"][k, 2] - self.x["foule 10"][k, 2] for k, t in enumerate(self.t) if not k % 5]
        self.assertGreater(min(haut), 1.15)
        self.assertLess(max(haut), 1.70)

    def test_personne_n_entre_dans_ce_qui_cache(self):
        """Les caisses posées devant la marmite sont pleines : aucun corps n'y passe, à vingt centimètres près."""
        self.assertTrue(self.sc.ecrans)
        for ou, cap, (e, l, _) in self.sc.ecrans:
            a = np.radians(cap)
            for n, x in self.x.items():
                d = x[:, :2] - ou[:2]
                u, v = d @ [np.cos(a), np.sin(a)], d @ [-np.sin(a), np.cos(a)]
                k = np.flatnonzero((abs(u) < e / 2 + .20) & (abs(v) < l / 2 + .20))
                self.assertFalse(len(k), f"{n} est dans les caisses à {self.t[k[0]] if len(k) else 0:.1f} s")

    def test_personne_ne_traverse_une_corde(self):
        """Une corde est à hauteur de ceinture : qui marche passe par son bout."""
        cordes = {v: (c.e[:2], c.a[:2]) for v, c in self.sc.cordes.items()}
        for n, x in self.x.items():
            for v, (e, a) in cordes.items():
                s, c = (x[:, :2] - e) @ a, (x[:, :2] - e) @ np.array([-a[1], a[0]])
                for k in np.flatnonzero(c[1:] * c[:-1] < 0):
                    self.assertFalse(.15 < s[k] < 12, f"{n} traverse la corde {v} à {self.t[k]:.1f} s, à {s[k]:.1f} m de son bout")

    def test_personne_ne_saute_d_une_place_a_l_autre(self):
        """D'une image à la suivante, un corps ne va jamais plus vite qu'une course, sauf là où le plan change."""
        coupes = [p["de"] for p in FICHE["plans"]]
        for n, x in self.x.items():
            for k in np.flatnonzero(np.linalg.norm(np.diff(x, axis=0), axis=1) > .6):
                self.assertTrue(any(self.t[k] < c <= self.t[k + 1] + 1e-6 for c in coupes), f"{n} saute à {self.t[k]:.1f} s")

    def test_rien_n_est_ecrit_pendant_le_silence(self):
        for l in FICHE["lignes"]:
            self.assertEqual(len(l["phrases"]), len(TEXTES["textes"][l["ligne"]]["phrases"]), l["ligne"])
            for a, b in l["phrases"]:
                self.assertTrue(b <= 86 or a >= 90, l["ligne"])
                self.assertGreaterEqual(b - a, 1.)
        tout = json.dumps(TEXTES, ensure_ascii=False).lower()
        self.assertNotIn("[cloche]", tout)

    def test_la_page_est_a_jour(self):
        self.assertEqual((RACINE / "docs" / "scenes" / "ARRIVEE_OREA.md").read_text("utf-8"), expliquer.page(FICHE), "relancer tools/scenes/expliquer.py")


class Format(unittest.TestCase):
    def test_aller_retour(self):
        g = np.random.default_rng(5)
        q = np.cumsum(g.normal(size=(120, 4, 4)) * .05, 0) + g.normal(size=(1, 4, 4))
        q /= np.linalg.norm(q, axis=-1, keepdims=True)
        q[60:, 1] *= -1                                   # la même rotation, écrite avec l'autre signe
        places = {"a": np.cumsum(g.normal(size=(120, 3)), 0)}
        ech, courbes = {"b": np.where(np.arange(120) < 80, 1., .0001)}, {"effort": g.uniform(0, 1, 120)}
        with tempfile.TemporaryDirectory() as d:
            f = gst.ecrire(Path(d) / "x.gst", list("abcd"), q, places, ech, courbes)
            h, q2, p2, e2, c2 = gst.relire(Path(d) / "x.gst")
            self.assertEqual((h["images"], h["os"], f["octets"]), (120, list("abcd"), (Path(d) / "x.gst").stat().st_size))
        r = gst.rotations(q)
        self.assertLess(np.abs(gst.rotations(q2 / np.linalg.norm(q2, axis=-1, keepdims=True)) - r).max(), 3e-4)
        self.assertLess(np.abs(np.diff(q2[:, 1], axis=0)).max(), .5, "une rotation ne change pas de signe en route")
        self.assertLess(np.abs(p2["a"] - places["a"] * 100).max(), 6e-4)
        self.assertEqual(e2["b"].tolist(), ech["b"].tolist())
        self.assertLess(np.abs(c2["effort"] - courbes["effort"]).max(), 6e-5)
        self.assertLess(np.abs(gst.rotations(gst.quaternions(r)) - r).max(), 1e-12)

    def test_un_saut_trop_grand_est_refuse(self):
        q = np.tile([0., 0, 0, 1], (3, 1, 1))
        with tempfile.TemporaryDirectory() as d, self.assertRaises(OverflowError):
            gst.ecrire(Path(d) / "x.gst", ["a"], q, echelles={"a": np.array([0., 9., 0.])})


if __name__ == "__main__":
    unittest.main()
