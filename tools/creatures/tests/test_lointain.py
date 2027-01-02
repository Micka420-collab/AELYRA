"""Les niveaux de détail d'une bête : rien ne disparaît sans être nommé, et la texture ne se mélange jamais."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from creatures import lointain as L  # noqa: E402
from personnages.assemblage import Assemblage  # noqa: E402


def tube(rayon, long, n=24, m=12, centre=(0, 0, 0)):
    """Capsule fermée le long de X, dépliée en `n` / 4 bandes : (v, n, uv, t), sommets dédoublés aux coutures."""
    v, nn, uv, t = [], [], [], []
    a = np.linspace(0, 2 * np.pi, n + 1)
    x = np.concatenate([[-long / 2 - rayon], np.linspace(-long / 2, long / 2, m), [long / 2 + rayon]])
    r = np.concatenate([[1e-3], np.full(m, rayon), [1e-3]])
    for b in range(4):                                   # quatre morceaux de texture, un par quart de tour
        k = np.arange(b * n // 4, (b + 1) * n // 4 + 1)
        d = sum(map(len, v))
        for i in range(len(x)):
            c = np.column_stack([np.zeros(len(k)), np.cos(a[k]), np.sin(a[k])])
            v.append(c * r[i] + [x[i], 0, 0])
            bout = {0: -1.0, len(x) - 1: 1.0}.get(i, 0.0)
            nn.append(np.where(bout, [[bout, 0, 0]], c))
            uv.append(np.column_stack([np.full(len(k), 0.05 + 0.9 * i / (len(x) - 1)), 0.02 + b * 0.25 + 0.2 * np.linspace(0, 1, len(k))]))
        l = len(k)
        q = d + np.add.outer(np.arange(len(x) - 1) * l, np.arange(l - 1)).ravel()
        t.append(np.concatenate([np.column_stack([q, q + l, q + l + 1]), np.column_stack([q, q + l + 1, q + 1])]))
    v, t = np.concatenate(v), np.concatenate(t)
    p = v[t]
    if np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() < 0:
        t = t[:, ::-1]
    return v + np.asarray(centre, float), np.concatenate(nn).astype(float), np.concatenate(uv), t


def bete(*tubes):
    """Un os et une pièce par tube."""
    d = np.cumsum([0] + [len(x[0]) for x in tubes])
    n = len(tubes)
    piece = np.concatenate([np.full(len(x[3]), k) for k, x in enumerate(tubes)])
    os_, w = np.zeros((d[-1], 4), int), np.zeros((d[-1], 4))
    os_[:, 0], w[:, 0] = np.repeat(np.arange(n), np.diff(d)), 1
    return Assemblage(v=np.concatenate([x[0] for x in tubes]), n=np.concatenate([x[1] for x in tubes]), uv=np.concatenate([x[2] for x in tubes]), t=np.concatenate([x[3] + k for x, k in zip(tubes, d)]),
                      matiere=np.zeros(len(piece), int), piece=piece, zone=np.zeros(len(piece), int), os=os_, w=w, noms=[f"tube_{k}" for k in range(n)], jeux=["x"], noms_os=[f"os_{k}" for k in range(n)])


def volume(a, piece):
    p = a.v[a.t[a.piece == piece]]
    return float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() / 6)


def sens(a):
    q = a.uv[a.t]
    return (q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0])


class Lointain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = bete(tube(20, 60), tube(1.0, 30, centre=(0, 40, 0)), tube(0.8, 4, centre=(0, -40, 0)))

    def test_un_membre_fin_ne_disparait_pas(self):
        """Même quand l'erreur permise dépasse de loin son épaisseur, et sans devenir un ruban plat."""
        for coutures in (True, False):
            r, e, _ = L.reduit(self.a, L.Loin(90, coutures=coutures, mini=8))
            self.assertLessEqual(len(r.t), 90)
            self.assertGreater(e, 0.7, "l'erreur permise dépasse l'épaisseur du plus petit tube")
            for k in range(3):
                self.assertGreater(volume(r, k) / volume(self.a, k), 0.38, f"tube_{k}, coutures={coutures}")

    def test_une_piece_nommee_disparait(self):
        r, _, _ = L.reduit(self.a, L.Loin(120, sans=("tube_1",), coutures=False))
        self.assertEqual(set(r.piece), {0, 2})
        self.assertTrue(set(r.os[:, 0]) == {0, 2}, "les os restent ceux de la pièce")

    def test_chaque_triangle_reste_dans_un_seul_morceau_de_texture(self):
        r, _, k = L.reduit(self.a, L.Loin(200, coutures=False))
        bande = np.floor((r.uv[r.t][..., 1] - 0.0101) / 0.25).astype(int)
        self.assertTrue((bande == bande[:, :1]).all())
        self.assertTrue((r.uv >= 0).all() and (r.uv <= 1).all())
        self.assertLess(k["ecrases"], 0.4 * len(r.t))

    def test_aucun_triangle_ne_retourne_sa_texture(self):
        s = np.sign(np.median(sens(self.a)))
        r, _, _ = L.reduit(self.a, L.Loin(200, coutures=False))
        self.assertGreater((sens(r) * s).min(), 0)

    def test_un_prisme_garde_l_epaisseur_du_tube(self):
        r, _, _ = L.reduit(self.a, L.Loin(90, coutures=False, mini=8))
        maigre = L._Segment(self.a, np.nonzero(self.a.piece == 1)[0], 1.0, L.Loin(90, coutures=False)).reduit(30.0)
        v0, p = volume(self.a, 1), self.a.v[maigre]
        creux = float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() / 6)
        self.assertGreater(volume(r, 1) / v0, creux / v0 + 0.1, "il a regagné du volume")
        self.assertLess(volume(r, 1) / v0, 1.25)

    def test_les_normales_et_les_poids_suivent(self):
        r, _, _ = L.reduit(self.a, L.Loin(200, coutures=False))
        np.testing.assert_allclose(np.linalg.norm(r.n, axis=1), 1, atol=1e-6)
        np.testing.assert_allclose(r.w.sum(1), 1)
        self.assertTrue((r.os[r.t][..., 0] == r.piece[:, None]).all())

    def test_le_micro_relief_suit_sa_texture(self):
        bande = lambda uv: np.floor(uv[:, 1] / 0.25)
        carreau = lambda uv: uv * [3.0, 5.0] + bande(uv)[:, None]
        teinte = lambda uv: np.column_stack([bande(uv) % 2, bande(uv) // 2, 0 * bande(uv), bande(uv) / 4])
        r, _, k = L.reduit(replace(self.a, uv2=carreau(self.a.uv), couleur=teinte(self.a.uv)), L.Loin(200, coutures=False))
        self.assertGreater(k["ecrases"], 0, "les petites places font partie de l'essai")
        np.testing.assert_allclose(r.uv2, carreau(r.uv), atol=1e-6)
        np.testing.assert_allclose(r.couleur, teinte(r.uv))

    def test_avec_coutures_rien_n_est_invente(self):
        r, _, _ = L.reduit(self.a, L.Loin(400))
        connus = {tuple(x) for x in np.round(np.column_stack([self.a.v, self.a.uv]), 6)}
        self.assertTrue(all(tuple(x) in connus for x in np.round(np.column_stack([r.v, r.uv]), 6)))

    def test_budget_impossible(self):
        with self.assertRaisesRegex(RuntimeError, "10 triangles ne suffisent pas à 3 segments"):
            L.reduit(self.a, L.Loin(10))

    def test_ce_qui_compte_s_use_moins_vite(self):
        n = lambda soin: int((L.reduit(self.a, L.Loin(300, coutures=False), soin)[0].piece == 1).sum())
        self.assertGreater(n({"tube_1": 0.2}), n({}))


if __name__ == "__main__":
    unittest.main()
