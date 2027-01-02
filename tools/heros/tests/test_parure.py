"""Ce qui se porte par-dessus : étoffe ouverte, fil à plomb, cordes serrées, nœud, chaperon. Sur des volumes simples."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from heros import cape, ceinture, liens, teintures  # noqa: E402
from heros.couture import Obstacle, controle  # noqa: E402
from heros.protections import Manchon, baudrier  # noqa: E402


def cone(r0, r1, z0, z1, n=72, m=40):
    """Tronc de cône fermé, tourné vers le dehors."""
    a, z = np.linspace(0, 2 * np.pi, n, endpoint=False), np.linspace(z0, z1, m)
    r = np.linspace(r0, r1, m)
    v = np.concatenate([np.column_stack([q * np.cos(a), q * np.sin(a), np.full(n, h)]) for q, h in zip(r, z)] + [[[0, 0, z0]], [[0, 0, z1]]])
    i, j = np.meshgrid(np.arange(m - 1), np.arange(n), indexing="ij")
    b, k = (i * n + j).ravel(), (i * n + (j + 1) % n).ravel()
    f = [np.column_stack([b, k, k + n]), np.column_stack([b, k + n, b + n])]
    s, t = np.arange(n), (np.arange(n) + 1) % n
    f += [np.column_stack([t, s, np.full(n, n * m)]), np.column_stack([(m - 1) * n + s, (m - 1) * n + t, np.full(n, n * m + 1)])]
    return v, np.concatenate(f)


class Etoffe(unittest.TestCase):
    def test_au_dela_du_bord_est_dehors(self):
        g = np.linspace(-10, 10, 21)
        x, y = np.meshgrid(g, g, indexing="ij")
        v = np.column_stack([x.ravel(), y.ravel(), 0 * x.ravel()])
        i = (np.arange(20)[:, None] * 21 + np.arange(20)).ravel()
        f = np.concatenate([np.column_stack([i, i + 21, i + 22]), np.column_stack([i, i + 22, i + 1])])
        p = np.array([[0, 0, 2.0], [0, 0, -2.0], [14, 0, -1.0]])
        ouvert = Obstacle([(v, f)], .5, ouvert=True).lit(p)[0]
        ferme = Obstacle([(v, f)], .5).lit(p)[0]
        self.assertAlmostEqual(ouvert[0], 2, delta=.05)
        self.assertAlmostEqual(ouvert[1], -2, delta=.05)
        self.assertGreater(ouvert[2], 3.9)
        self.assertLess(ferme[2], 0)  # ce que l'option corrige


class Parure(unittest.TestCase):
    def setUp(self):
        self.v, self.f = cone(26, 15, 60, 112)
        self.o = Obstacle([(self.v, self.f)], .8)

    def test_ce_qui_pend_repose_sur_la_jupe(self):
        t = ceinture.Tour(self.v, self.f, 104.0)
        for nom, p in ceinture.bout_pendant((self.v, self.f), t, .6, 4.0).items():
            with self.subTest(nom):
                d = self.o.lit(p.dense(.3).v)[0]
                self.assertGreater(d.min(), -.25)
        outils = ceinture.pendu("bobine", ceinture.objets_couseur(), t, -.5, 7.4, (self.v, self.f))
        for nom, p in outils.items():
            with self.subTest(nom):
                self.assertGreater(self.o.lit(p.dense(.2).v)[0].min(), -.25)
                self.assertGreater(len(p.leger().t), 20)

    def test_corde_serree_sans_entrer(self):
        axe = lambda t, a: (np.column_stack([0 * t, 0 * t, t]), np.column_stack([np.sin(a), -np.cos(a), 0 * a]))
        M = Manchon(axe, self.v, self.f, 70, 100, loin=40.0)
        p, o, q = liens.tours(M, 84.0, 2.2, .27, 0.0)
        d = self.o.lit(p)[0]
        self.assertGreater(d.min(), -.05)  # l'axe reste dehors : la corde se voit toujours
        self.assertLess(d.max(), .36)  # et elle touche ce qu'elle serre
        at = liens.Attirail("lin", teintures.corde_lin)
        c = at.corde("lien", p, o, .27, q)
        at.noue("lien", p[3], p[6] - p[0], o[3], .27, self.o, {"pelvis": 1.0})
        self.assertEqual(len(at.noeuds.poses), 1)
        self.assertEqual(len(at.bouts.poses), 2)
        self.assertGreater(len(c.leger().t), 100)
        for k in at.cordes[1:]:
            self.assertGreater(self.o.lit(k.c)[0].min(), 0)  # les bouts pendent dehors

    def test_noeud_et_coulant(self):
        n = liens.Noeud("noeud", teintures.corde_lin)
        self.assertTrue(np.isfinite(n.haute.v).all() and np.isfinite(n._v).all())
        self.assertLess(len(n._t), 400)
        self.assertLess(np.ptp(n._v[:, 1]), np.ptp(n._v[:, 0]))  # plus long qu'épais
        self.assertGreater(len(liens.coulant("coulant", .6).leger().t), 50)

    def test_baudrier_part_de_l_agrafe(self):
        haut = np.array([-9.0, -12.0, 108.0])
        p, o, q = baudrier(self.v, self.f, haut, (14, 0, 80), centre_y=0.0, loin=45.0)
        self.assertLess(np.linalg.norm(p[0] - haut), 8)
        self.assertLess(np.linalg.norm(np.diff(p, axis=0), axis=1).max(), .2)
        self.assertGreater(self.o.lit(p)[0].min(), 0)


class Chaperon(unittest.TestCase):
    def test_il_tombe_sans_entrer_dans_les_epaules(self):
        v, f = cone(24, 7, 118, 158)
        o = Obstacle([(v, f)], .9, haut=np.array([40, 40, 190.0]), bas=np.array([-40, -40, 100.0]))
        c = cape.chaperon(o, 2.6)
        g = cape.rabat(c, o, (.25, .15))
        self.assertEqual(int((o.lit(g.x)[0] < .05).sum()), 0)
        self.assertFalse(np.isnan(g.x).any())
        self.assertLess(controle(g.x, g.aretes, g.repos)[0], 1.15)
        e, n = np.unique(np.sort(np.concatenate([g.f[:, [0, 1]], g.f[:, [1, 2]], g.f[:, [2, 0]]]), 1), axis=0, return_counts=True)
        self.assertEqual(int((n > 2).sum()), 0)
        self.assertEqual(g.st.shape, (len(g.f), 3, 2))


if __name__ == "__main__":
    unittest.main()
