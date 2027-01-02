"""Les outils de la chaîne, un par un : temps, ressorts, appuis, squelette, chute, sculpture, réserve, montage.

Chaque essai compare à une loi connue (la pesanteur, une boule, une fonction écrite à la main) ou montre qu'une faute est
refusée avec un message clair.
"""
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from creatures import arthropode as A  # noqa: E402
from creatures import chute as C  # noqa: E402
from creatures import montage as Mo  # noqa: E402
from creatures import mouvement as Mv  # noqa: E402
from creatures import reserve as Re  # noqa: E402
from creatures import sculpture as S  # noqa: E402
from creatures.depliage import sculpte  # noqa: E402
from personnages.maillage import unitaire  # noqa: E402
from personnages.pieces import Piece  # noqa: E402

G = Mv.GRAVITE


def est_rotation(r, tol=1e-9):
    r = np.asarray(r)
    return np.abs(np.swapaxes(r, -1, -2) @ r - np.eye(3)).max() < tol and (np.linalg.det(r) > 0).all()


# ---- le temps ----------------------------------------------------------------------------------------------------------
class Temps(unittest.TestCase):
    def test_chaque_allure_va_de_zero_a_un(self):
        u = np.linspace(0, 1, 401)
        for nom, f in Mv.ALLURES.items():
            y = f(u)
            self.assertAlmostEqual(y[0], 0.0, places=12, msg=nom)
            self.assertAlmostEqual(y[-1], 1.0, places=12, msg=nom)
            if nom == "depasse":
                self.assertTrue(1.05 < y.max() < 1.15, "elle dépasse d'un dixième, puis revient")
            else:
                self.assertTrue((np.diff(y) >= -1e-12).all(), f"{nom} revient en arrière")

    def test_joue_passe_par_ses_cles_et_s_y_tient(self):
        x = Mv.joue([-1.0, 0.0, 0.5, 1.0, 2.0, 9.0], (0, 2.0), (1, 4.0, "droit"), (2, -1.0, "claque"))
        np.testing.assert_allclose(x, [2, 2, 3, 4, -1, -1])

    def test_joue_des_vecteurs(self):
        x = Mv.joue(np.array([0.25, 0.75]), (0, (0, 0, 0)), (0.5, (2, 4, 6), "droit"), (1, (0, 0, 0), "droit"))
        np.testing.assert_allclose(x, [(1, 2, 3), (1, 2, 3)])

    def test_joue_refuse_des_cles_en_desordre(self):
        for cles in (((0, 1),), ((0, 1), (0, 2)), ((1, 1), (0, 2))):
            with self.assertRaisesRegex(ValueError, "deux clés, dans l'ordre du temps"):
                Mv.joue([0.0], *cles)

    def test_instants(self):
        np.testing.assert_allclose(Mv.instants(0.1, 30), [0, 1 / 30, 2 / 30, 3 / 30])
        np.testing.assert_allclose(Mv.instants(0.1, 30, boucle=True), [0, 1 / 30, 2 / 30])
        with self.assertRaisesRegex(ValueError, "ne tombent pas juste à 30 images"):
            Mv.instants(0.11, 30)

    def test_derive(self):
        t = np.arange(60) / 60
        np.testing.assert_allclose(Mv.derive(3 * t + 1, 60), 3.0, atol=1e-9)
        v = Mv.derive(np.sin(2 * np.pi * t), 60, boucle=True)
        np.testing.assert_allclose(v, 2 * np.pi * np.cos(2 * np.pi * t), atol=0.02 * 2 * np.pi)

    def test_un_ressort_au_repos_ne_bouge_pas(self):
        np.testing.assert_allclose(Mv.ressort(np.full((20, 3), 4.0), 30, 3.0), 4.0, atol=1e-12)

    def test_un_ressort_depasse_puis_se_pose(self):
        """Une marche de 0 à 1 : le dépassement est celui de la formule, exp(-pi z / racine(1 - z²))."""
        x = np.ones(301)
        x[0] = 0
        for z in (0.2, 0.55):
            y = Mv.ressort(x, 60, 2.0, amorti=z, pas=64)
            self.assertAlmostEqual(y.max() - 1, math.exp(-math.pi * z / math.sqrt(1 - z * z)), delta=0.02)
            self.assertAlmostEqual(y[-1], 1.0, places=3)

    def test_un_ressort_ne_depend_pas_de_la_cadence(self):
        """À 30 et à 60 images par seconde, la même queue balance pareil."""
        f = lambda t: np.sin(2 * np.pi * t) + 0.3 * np.sin(6 * np.pi * t)
        a, b = (Mv.ressort(f(np.arange(c) / c), c, 2.5, 0.3, boucle=True, pas=960 // c) for c in (30, 60))
        self.assertLess(np.abs(a - b[::2]).max(), 0.02)

    def test_un_ressort_en_boucle_se_referme(self):
        """La suite se répète : partir d'une autre image donne la même courbe, décalée."""
        x = np.sin(2 * np.pi * np.arange(48) / 48) ** 3
        y = Mv.ressort(x, 60, 1.5, 0.2, boucle=True)
        np.testing.assert_allclose(Mv.ressort(np.roll(x, -17), 60, 1.5, 0.2, boucle=True), np.roll(y, -17), atol=1e-3)
        pas = np.abs(np.diff(np.append(y, y[0])))
        self.assertLess(pas[-1], 1.2 * pas[:-1].max())


# ---- rotations ---------------------------------------------------------------------------------------------------------
class Rotations(unittest.TestCase):
    def test_sens_de_l_assiette(self):
        """Dos vers la droite (-Y), nez en bas (-Z), tête vers la gauche (+Y) quand l'angle est positif."""
        self.assertLess((Mv.assiette(20, 0, 0) @ [0, 0, 1])[1], 0)
        self.assertLess((Mv.assiette(0, 20, 0) @ [1, 0, 0])[2], 0)
        self.assertGreater((Mv.assiette(0, 0, 20) @ [1, 0, 0])[1], 0)
        self.assertTrue(est_rotation(Mv.assiette(20, -30, 140)))

    def test_l_angle_se_relit(self):
        for a in (0.0, 1e-7, 0.01, 35.0, 179.0, 180.0):
            self.assertAlmostEqual(Mv.angle(Mv.tour((1, -2, 0.5), a)), a, delta=1e-9 + 1e-6 * a)

    def test_arc(self):
        alea = np.random.default_rng(2)
        for _ in range(100):
            a, b = unitaire(alea.normal(size=(2, 3)))
            r = Mv.arc(a, b)
            np.testing.assert_allclose(r @ a, b, atol=1e-9)
            self.assertAlmostEqual(Mv.angle(r), math.degrees(math.acos(np.clip(a @ b, -1, 1))), places=6)
            self.assertLessEqual(Mv.angle(Mv.arc(a, b, 25.0)), 25.0 + 1e-9)
        np.testing.assert_allclose(Mv.arc((0, 0, 2), (0, 0, 5)), np.eye(3))
        for a in np.eye(3):                                            # directions opposées : un demi-tour, jamais une division par zéro
            np.testing.assert_allclose(Mv.arc(a, -a) @ a, -a, atol=1e-9)

    def test_les_deux_ateliers_tournent_pareil(self):
        np.testing.assert_allclose(Mv.tour((1, 2, 3), 40), A.tour((1, 2, 3), 40), atol=1e-15)


# ---- membres et appuis -------------------------------------------------------------------------------------------------
class Appuis(unittest.TestCase):
    def test_coude_a_portee(self):
        """La main est sur la cible, les os gardent leur longueur et le coude sort du côté demandé."""
        alea = np.random.default_rng(4)
        for _ in range(200):
            e, cible, cote = alea.normal(size=(3, 3)) * [[1], [6], [1]]
            l1, l2 = 9.0, 12.0
            d = np.linalg.norm(cible - e)
            c, m = Mv.coude(e, cible, l1, l2, cote)
            self.assertAlmostEqual(np.linalg.norm(c - e), l1, places=6)
            self.assertAlmostEqual(np.linalg.norm(m - c), l2, places=6)
            if abs(l1 - l2) * 1.03 < d < (l1 + l2) * 0.998:
                np.testing.assert_allclose(m, cible, atol=1e-6)
            u = (m - e) / np.linalg.norm(m - e)
            self.assertGreater((c - e) @ (cote - (cote @ u) * u), -1e-9)

    def test_coude_trop_court(self):
        c, m = Mv.coude(np.zeros(3), (100, 0, 0), 9, 12, (0, 0, 1))
        self.assertTrue(20.9 < m[0] <= 21 and abs(m[1]) < 1e-9 and abs(m[2]) < 1e-9)
        self.assertGreater(c[2], 0)

    def test_pas_ne_glisse_pas_et_se_pose_sans_racler(self):
        ph = np.linspace(0, 1, 4001)[:-1]
        x, z, pose = Mv.pas(ph, 0.6, 30.0, 8.0)
        self.assertAlmostEqual(x[0], 15.0)                                  # se pose loin devant
        v = np.diff(np.append(x, x[0])) * 4000
        np.testing.assert_allclose(v[pose][:-1], -30.0 / 0.6, rtol=1e-6)      # recule à la vitesse de la bête
        self.assertTrue((z[pose] == 0).all() and z.max() <= 8.0 and z.max() > 7.9)
        self.assertLess(np.abs(np.diff(v)).max(), 1.0, "la vitesse saute au lever ou au poser")

    def test_ecarte_rend_le_plus_petit_ecart(self):
        self.assertEqual(Mv.ecarte(lambda x: 1.0, 40.0), 0.0)
        self.assertAlmostEqual(Mv.ecarte(lambda x: x - 37.4, 0.0), 37.4, delta=0.01)
        self.assertAlmostEqual(Mv.ecarte(lambda x: x - 37.4, 40.0), 37.4, delta=0.01)
        self.assertAlmostEqual(Mv.ecarte(lambda x: -abs(x - 20) - 1, 0.0), 20.0, delta=3.0)      # rien ne dégage : le moins mauvais

    def test_enveloppe_ne_passe_jamais_dessous(self):
        x = np.zeros(90)
        x[40:46] = 25.0
        e = Mv.enveloppe(x, 60)
        self.assertTrue((e >= x - 1e-12).all())
        self.assertLess(np.abs(np.diff(e)).max(), 0.5 * 25.0, "le membre se dégage d'un coup sec")
        self.assertLess(e[:20].max() + e[70:].max(), 1e-3)

    def corps(self, position, cadence=60, assiette=None):
        n = len(position)
        r = np.broadcast_to(np.eye(3), (n, 3, 3)) if assiette is None else assiette
        return np.stack([Mv.pose4(a, p) for a, p in zip(r, position)])

    def test_pendule_au_repos(self):
        d = Mv.pendule(self.corps(np.zeros((30, 3))), (0, 0, 10), 12.0, 60)
        np.testing.assert_allclose(d, np.tile([0, 0, -1.0], (30, 1)), atol=1e-12)

    def test_pendule_traine_derriere(self):
        """Une accélération constante vers l'avant : la chaîne se couche vers l'arrière de atan(a / g)."""
        t = np.arange(600) / 60
        d = Mv.pendule(self.corps(np.outer(0.5 * 300 * t ** 2, [1, 0, 0])), (0, 0, 0), 12.0, 60, amorti=0.4)
        np.testing.assert_allclose(math.degrees(math.atan2(-d[-5, 0], -d[-5, 2])), math.degrees(math.atan(300 / G)), atol=0.5)

    def test_pendule_reste_vertical_quand_le_corps_penche(self):
        r = Mv.assiette(0, 30, 0)
        d = Mv.pendule(self.corps(np.zeros((240, 3)), assiette=[r] * 240), (0, 0, 0), 12.0, 60, amorti=0.5, repos=r.T @ [0, 0, -1])
        np.testing.assert_allclose(r @ d[-1], [0, 0, -1], atol=1e-6)


# ---- squelette et gestes ---------------------------------------------------------------------------------------------------
def marcheur():
    return A.Ossature("essai").ajoute("racine", None, (0, 0, 0)).ajoute("corps", "racine", (0, 0, 20)).ajoute("pied", "corps", (0, 5, 0))


class Pantins(unittest.TestCase):
    def test_un_tour_se_transmet_aux_enfants(self):
        p = Mv.Pantin(marcheur())
        repos = p.pose()
        np.testing.assert_allclose(repos["pied"][:3, 3], (0, 5, 0))
        m = p.pose({"corps": Mv.tour((0, 0, 1), 90)})
        np.testing.assert_allclose(m["pied"][:3, 3], (-5, 0, 0), atol=1e-12)
        m = p.pose({"corps": Mv.tour((0, 0, 1), 90)}, {"pied": Mv.pose4(np.eye(3), (1, 2, 3))})
        np.testing.assert_allclose(m["pied"][:3, 3], (1, 2, 3))

    def test_un_os_inconnu_est_nomme(self):
        with self.assertRaisesRegex(KeyError, "os inconnus : .*queue"):
            Mv.Pantin(marcheur()).pose({"queue": np.eye(3)})

    def geste(self, n=12, boucle=True, **kw):
        """Un pied qui recule au sol sur la moitié du cycle, à la vitesse annoncée."""
        p = Mv.Pantin(marcheur())
        x, z, pose = Mv.pas(np.arange(n) / n, 0.5, 6.0, 3.0)
        poses = [p.pose({"pied": Mv.pose4(np.eye(3), (a, 0, b))}) for a, b in zip(x, z)]
        return Mv.Geste("trot", poses, 30, boucle, vitesse=6.0 / (0.5 * n / 30), appuis={"pied": pose}, **kw)

    def juge(self, g, **kw):
        return Mv.controle_geste(g, marcheur(), {"pied": np.zeros(3)}, libres=("racine", "corps", "pied"), **kw)

    def test_duree_et_images(self):
        g = self.geste()
        self.assertAlmostEqual(g.duree, 12 / 30)
        self.assertAlmostEqual(self.geste(boucle=False).duree, 11 / 30)
        self.assertEqual(g.image(0.1), 3)
        for t in (0.05, 12 / 30, -1 / 30):
            with self.assertRaisesRegex(ValueError, "trot : .* n'est pas une image de l'animation"):
                g.image(t)

    def test_un_geste_juste_passe(self):
        r = self.juge(self.geste())
        self.assertEqual((r["images"], r["boucle"]), (12, True))
        self.assertLess(r["glisse_max"], 1e-9)

    def test_chaque_faute_est_nommee(self):
        def fausse(change, motif, **kw):
            g = self.geste()
            change(g)
            with self.subTest(motif), self.assertRaisesRegex(ValueError, motif):
                self.juge(g, **kw)

        def etire(g): g.poses[3]["pied"][:3, 0] *= 1.1
        def racine(g): g.poses[2]["racine"][0, 3] = 1
        def rien(g): g.poses[1]["pied"][0, 3] = np.nan
        def vite(g): g.vitesse *= 2
        def enfonce(g): [p["pied"].__setitem__((2, 3), p["pied"][2, 3] - 1.0) for p in g.poses]
        def tourne(g): g.poses[5]["corps"][:3, :3] = Mv.tour((0, 0, 1), 170)
        def saute(g):
            for k, p in enumerate(g.poses):
                p["corps"][2, 3] += 0.2 * k
        for change, motif in ((etire, "pied est déformé"), (racine, "la racine bouge"), (rien, "pied n'a pas de place"), (vite, "pied glisse de 1,?.*cm par image"),
                              (enfonce, "pied enfoncé de"), (tourne, "corps tourne de 85 degrés en une image"), (saute, "corps : la boucle saute \\(place")):
            fausse(change, motif)
        g = self.geste()
        with self.assertRaisesRegex(ValueError, "pied se détache de corps de"):
            Mv.controle_geste(g, marcheur(), {"pied": np.zeros(3)})


# ---- bêtes à carapace ------------------------------------------------------------------------------------------------------
class Carapace(unittest.TestCase):
    LONGS = (22.0, 26.0, 18.0)

    def test_ossature_refuse(self):
        sq = marcheur()
        for args, motif in ((("corps", "racine", (0, 0, 0)), "os corps déjà posé"), (("bec", "tete", (0, 0, 0)), "son parent tete doit venir avant lui"),
                            (("bec", "corps", (0, 0, 0), np.diag([1.0, 1, -1])), "ne forment pas une rotation"), (("bec", "corps", (0, 0, 0), 2 * np.eye(3)), "ne forment pas")):
            with self.subTest(motif), self.assertRaisesRegex(ValueError, motif):
                sq.ajoute(*args)
        self.assertEqual(sq.noms, ["racine", "corps", "pied"])

    def test_places_locales_et_globales(self):
        sq = marcheur().ajoute("griffe", "pied", (3, 5, -2), Mv.assiette(10, 20, 30))
        m = np.eye(4)
        for n in ("racine", "corps", "pied", "griffe"):
            m = m @ sq.locale(n)
            np.testing.assert_allclose(m, sq.matrice(n), atol=1e-12)

    def test_repere_garde_le_dos_en_haut(self):
        alea = np.random.default_rng(5)
        for x in alea.normal(size=(50, 3)):
            r = A.repere(x)
            self.assertTrue(est_rotation(r))
            np.testing.assert_allclose(r[:, 0], x / np.linalg.norm(x))
            self.assertGreater(r[2, 2], 0)

    def test_une_patte_atteint_son_pied(self):
        alea = np.random.default_rng(6)
        for _ in range(200):
            h = np.array([0, 0, 24.0])
            cap, loin = alea.uniform(0, 2 * np.pi), alea.uniform(18, 46)
            pied = np.array([loin * math.cos(cap), loin * math.sin(cap), alea.uniform(-3, 6)])
            rot, pts, manque = A.plie(h, pied, self.LONGS, 15.0)
            self.assertLess(manque, 1e-6)
            np.testing.assert_allclose(pts[3], pied, atol=1e-6)
            for i, l in enumerate(self.LONGS):
                np.testing.assert_allclose(pts[i] + l * rot[i][:, 0], pts[i + 1], atol=1e-6)      # chaque os mène au suivant
                self.assertTrue(est_rotation(rot[i]))
            corde = h + (pts[2] - h) * 0.5
            self.assertGreater(pts[1][2], corde[2], "le genou passe sous la patte")

    def test_un_pied_trop_loin_dit_combien_il_manque(self):
        rot, pts, manque = A.plie((0, 0, 24), (120, 0, 0), self.LONGS, 15.0)
        self.assertAlmostEqual(manque, np.linalg.norm(pts[3] - [120, 0, 0]))
        self.assertGreater(manque, 40)
        self.assertGreater(pts[3][0], 55, "la patte se tend vers le pied demandé")
        for i, l in enumerate(self.LONGS):
            self.assertAlmostEqual(np.linalg.norm(pts[i + 1] - pts[i]), l, places=6)

    def test_les_angles_reposent_la_meme_patte(self):
        """`patte` est l'inverse de `angles_patte`, même quand l'ongle passe la verticale."""
        alea = np.random.default_rng(7)
        for _ in range(100):
            h = alea.normal(size=3) * 5 + [0, 0, 24]
            pied = h + [alea.uniform(15, 45) * alea.choice([-1, 1]), alea.uniform(-30, 30), -24]
            rot, pts, _m = A.plie(h, pied, self.LONGS, alea.uniform(-25, 40))
            r2, p2 = A.patte(h, A.angles_patte(rot), self.LONGS)
            np.testing.assert_allclose(p2, pts, atol=1e-6)
            np.testing.assert_allclose(r2, rot, atol=1e-6)

    def test_emboiture(self):
        """Loin du creux, rien ne change ; dans le creux, la matière est ôtée ; au bord, l'ourlet déborde."""
        d, creux = np.array([-3.0, -3.0, 0.0]), np.array([20.0, -2.0, 0.75])
        r = A.emboiture(d, creux)
        self.assertAlmostEqual(r[0], -3.0)
        self.assertGreater(r[1], 1.9)
        self.assertAlmostEqual(r[2], -0.22, places=6)


# ---- chute -------------------------------------------------------------------------------------------------------------------
def brique(a=30.0, b=20.0, h=12.0, n=5):
    x = np.stack(np.meshgrid(*[np.linspace(-1, 1, n)] * 3, indexing="ij"), -1).reshape(-1, 3)
    return x[np.abs(x).max(1) == 1] * [a / 2, b / 2, h / 2]


class Chute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = C.Solide.coque(brique())
        cls.m, cls.charge = C.tombe(cls.s, Mv.pose4(Mv.assiette(25, 10, 0), (0, 0, 60)), (40, 0, 0), (0, 200, 60), 3.0, 60)

    def test_inertie_d_une_coque(self):
        """Une ellipse pleine de demi-axes a, b, h : (b² + h²) / 5 autour de X. Une coque creuse pèse plus sur ses bords."""
        np.testing.assert_allclose(np.diag(self.s.inertie), [(100 + 36) / 5, (225 + 36) / 5, (225 + 100) / 5])
        np.testing.assert_allclose(C.Solide.coque(brique(), part=1.6).inertie, 1.6 * self.s.inertie)
        np.testing.assert_allclose(self.s.centre, 0, atol=1e-12)

    def test_avant_le_sol_c_est_la_pesanteur(self):
        t = np.arange(12) / 60
        np.testing.assert_allclose(self.m[:12, 2, 3], 60 - 0.5 * G * t ** 2, atol=0.05 + 1e-3 * G * t.max())
        np.testing.assert_allclose(self.m[:12, 0, 3], 40 * t, atol=1e-6)
        self.assertEqual(self.charge[:12].max(), 0.0)

    def test_en_l_air_le_moment_cinetique_ne_change_pas(self):
        """Lancée de travers, une brique culbute : sa vitesse de rotation change, son moment cinétique non."""
        m, _ = C.tombe(self.s, Mv.pose4(np.eye(3), (0, 0, 5000)), (0, 0, 0), (300, 40, 500), 1.0, 480)
        r = m[:, :3, :3]
        w = np.stack([np.array([d[2, 1] - d[1, 2], d[0, 2] - d[2, 0], d[1, 0] - d[0, 1]]) / 2 for d in (np.diff(r, axis=0) * 480) @ np.swapaxes((r[1:] + r[:-1]) / 2, 1, 2)])
        milieu = (r[1:] + r[:-1]) / 2
        l = np.einsum("nij,jk,nlk,nl->ni", milieu, self.s.inertie, milieu, w)
        self.assertLess(np.linalg.norm(l - l[0], axis=1).max() / np.linalg.norm(l[0]), 0.01)
        self.assertGreater(np.linalg.norm(w - w[0], axis=1).max() / np.linalg.norm(w[0]), 0.1)

    def test_elle_se_pose_a_plat_et_ne_bouge_plus(self):
        fin = self.m[-1]
        bas = (self.s.points @ fin[:3, :3].T + fin[:3, 3])[:, 2].min()
        self.assertTrue(-0.6 < bas < 0.05, f"{bas:.2f} cm du sol")
        self.assertAlmostEqual(self.charge[-10:].mean(), 1.0, delta=0.02)       # le sol porte exactement son poids
        self.assertLess(np.abs(self.m[-1] - self.m[-20]).max(), 0.02)
        self.assertGreater(self.charge.max(), 3.0, "le choc ne se voit pas dans la charge")
        self.assertAlmostEqual(np.abs(fin[2, :3]).max(), 1.0, delta=0.002)      # une face contre terre
        self.assertTrue(est_rotation(self.m[:, :3, :3], 1e-9))

    def test_elle_ne_gagne_jamais_d_energie(self):
        v = np.diff(self.m[:, :3, 3], axis=0) * 60
        haut = 0.5 * (self.m[1:, 2, 3] + self.m[:-1, 2, 3])
        r = self.m[:, :3, :3]
        w = np.array([math.radians(Mv.angle(a.T @ b)) * 60 for a, b in zip(r, r[1:])])
        e = 0.5 * (v ** 2).sum(1) + G * haut + 0.5 * np.diag(self.s.inertie).min() * w ** 2
        self.assertLess(e.max(), 1.02 * (0.5 * 40 ** 2 + G * 60 + 0.5 * np.diag(self.s.inertie).max() * math.radians(210) ** 2))

    def test_meme_depart_meme_chute_a_toute_cadence(self):
        d = Mv.pose4(Mv.assiette(25, 10, 0), (0, 0, 60))
        m, _ = C.tombe(self.s, d, (40, 0, 0), (0, 200, 60), 3.0, 60)
        np.testing.assert_array_equal(m, self.m)
        m30, _ = C.tombe(self.s, d, (40, 0, 0), (0, 200, 60), 3.0, 30)
        self.assertLess(np.abs(m30[:30] - self.m[:60:2]).max(), 0.05)

    def test_un_sol_trop_raide_est_dit(self):
        """À 1e9 la brique repart à seize mètres, à 1e12 sa rotation n'est plus un nombre : aucun des deux ne doit passer."""
        for raideur in (1e9, 1e12):
            with self.subTest(raideur=raideur), self.assertRaisesRegex(RuntimeError, "la chute a divergé : baisser la raideur"):
                C.tombe(self.s, Mv.pose4(Mv.assiette(25, 10, 0), (0, 0, 60)), (40, 0, 0), (0, 200, 60), 2.0, 60, raideur=raideur)


# ---- sculpture ---------------------------------------------------------------------------------------------------------------
def boule(p):
    return S.boule(p, (0, 0, 0), 5)


class Formes(unittest.TestCase):
    def test_section_nulle_sur_son_bord(self):
        """Ovale, carrée ou lame de couteau : zéro sur le bord, négative dedans, et la distance est bonne tout près."""
        a = np.linspace(0, 2 * np.pi, 400)
        for ra, rb, n in ((4, 2, 2.0), (4, 2, 4.0), (10, 0.5, 2.0), (3, 3, 2.6)):
            r = S.ovale(a, ra, rb, n)
            x, y = r * np.cos(a), r * np.sin(a)
            self.assertLess(np.abs(S.section(x, y, ra, rb, n)).max(), 1e-9, (ra, rb, n))
            self.assertTrue((S.section(0.98 * x, 0.98 * y, ra, rb, n) < 0).all())
            self.assertTrue((S.section(1.02 * x, 1.02 * y, ra, rb, n) > 0).all())
        self.assertAlmostEqual(S.section(np.array([0.0]), np.array([0.51]), 10, 0.5)[0], 0.01, places=3)
        self.assertAlmostEqual(S.section(np.array([10.05]), np.array([0.0]), 10, 0.5)[0], 0.05, places=3)

    def test_autour_ne_depasse_jamais_la_vraie_distance(self):
        p = np.random.default_rng(8).uniform(-20, 20, (5000, 3))
        vrai = S.boule(p, (3, 0, 0), 2)
        x = S.autour(p, (3, 0, 0), 4, lambda q: S.boule(q, (3, 0, 0), 2))
        dedans = np.linalg.norm(p - [3, 0, 0], axis=1) < 3
        np.testing.assert_allclose(x[dedans], np.minimum(vrai[dedans], 1.0))
        self.assertTrue((x <= vrai + 1e-9).all() and (np.sign(x) == np.sign(vrai)).all())

    def test_membre_droit(self):
        """Un membre droit de rayon constant est un cylindre."""
        axe = S.Axe([(0, 0, 0), (30, 0, 0)])
        p = np.array([[15.0, 3.0, 0], [15.0, 0, 5.0], [8.0, 0, 0]])
        np.testing.assert_allclose(S.membre(p, axe, lambda a, phi: 4.0), [-1, 1, -4], atol=1e-6)

    def test_reunit(self):
        p = np.zeros((1, 3))
        f = [S.boule(p, (x, 0, 0), 1) for x in (4, 3, 9)]
        self.assertEqual(S.reunit(f)[0], 2.0)

    def test_pente_d_une_boule(self):
        n = unitaire(np.random.default_rng(9).normal(size=(200, 3)))
        np.testing.assert_allclose(S.pente(boule, n * 5.5), n, atol=2.5e-3)

    def test_touche(self):
        """Un rayon trouve la surface devant lui ; à côté, trop loin ou dans le vide, il le dit."""
        o = np.array([(20.0, 0, 0), (0, 20, 0), (20, 6, 0), (20, 4, 0)])
        p, ok = S.touche(boule, o, [(-1.0, 0, 0), (0, -3, 0), (-1, 0, 0), (-1, 0, 0)])
        self.assertEqual(ok.tolist(), [True, True, False, True])
        np.testing.assert_allclose(p[[0, 1, 3]], [(5, 0, 0), (0, 5, 0), (3, 4, 0)], atol=0.03)
        self.assertFalse(S.touche(boule, (20, 0, 0), (-1, 0, 0), portee=10.0)[1][0])
        self.assertFalse(S.touche(boule, (20, 0, 0), (1, 0, 0))[1][0])

    def test_affine_retrouve_la_forme(self):
        """Des facettes à 0,2 cm de la boule : le relief rend l'écart exact, puis ajoute le détail fin."""
        n = unitaire(np.random.default_rng(10).normal(size=(500, 3)))
        P = n * 4.8
        h, masques = S.affine(boule)(P, n, None)
        np.testing.assert_allclose(h, 0.2, atol=1e-6)
        self.assertEqual(masques, {})
        h, masques = S.affine(boule, lambda p, n_, att: (np.where(p[:, 2] > 0, 0.05, 0.0), {"haut": p[:, 2] > 0}))(P, n, None)
        np.testing.assert_allclose(h, np.where(n[:, 2] > 0, 0.25, 0.2), atol=1e-6)
        self.assertTrue((masques["haut"] == (n[:, 2] > 0)).all())
        self.assertLessEqual(np.abs(S.affine(boule)(n * 3.0, n, None)[0]).max(), 0.35)       # jamais au-delà de sa borne

    def test_par_lots_ou_d_un_coup(self):
        p = np.random.default_rng(11).normal(size=(1234, 3)) * 5
        np.testing.assert_array_equal(S._par_lots(boule, p, 100), boule(p))

    def test_triangule_par_la_courte_diagonale(self):
        v = np.array([(0, 0, 0), (4, 0, 0), (4, 1, 0), (0, 1, 0), (1, 2, 0)], float)
        t = S.triangule(v, np.array([[0, 1, 2, 4]]))
        self.assertEqual({frozenset(x) for x in t.tolist()}, {frozenset((0, 1, 2)), frozenset((0, 2, 4))} if np.linalg.norm(v[2] - v[0]) <= np.linalg.norm(v[4] - v[1]) else
                         {frozenset((1, 2, 4)), frozenset((1, 4, 0))})
        self.assertEqual(len(S.triangule(v, np.array([[0, 1, 1, 0]]))), 0)                    # un quadrilatère écrasé disparaît


# ---- réserve -----------------------------------------------------------------------------------------------------------------
BAS, HAUT = (-7, -7, -7), (7, 7, 7)


class Reserve(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = Path(d.name) / "neuf"                                 # la réserve crée son dossier
        for p in (mock.patch.object(Re, "DOSSIER", self.d), mock.patch.object(S, "extrait", side_effect=S.extrait)):
            x = p.start()
            self.addCleanup(p.stop)
        self.calculs = x

    def test_une_forme_inchangee_n_est_calculee_qu_une_fois(self):
        a = Re.forme("boule", boule, BAS, HAUT, 1.0)
        b = Re.forme("boule", boule, BAS, HAUT, 1.0)
        self.assertEqual(self.calculs.call_count, 1)
        np.testing.assert_array_equal(a.v, b.v)
        np.testing.assert_array_equal(a.t, b.t)
        self.assertEqual([f.suffixes for f in self.d.iterdir()], [[".npz"]], "un fichier provisoire est resté")

    def test_tout_changement_change_la_cle(self):
        k = Re.cle(boule, BAS, HAUT, 1.0)
        self.assertEqual(k, Re.cle(boule, BAS, HAUT, 1.0))
        rayon = {"r": 5.0}
        f = lambda p: S.boule(p, (0, 0, 0), rayon["r"])
        kf = Re.cle(f, BAS, HAUT, 1.0)
        rayon["r"] = 5.0001                                             # une table voisine change, pas le texte de la fonction
        self.assertNotEqual(kf, Re.cle(f, BAS, HAUT, 1.0))
        self.assertEqual(len({k, Re.cle(boule, BAS, HAUT, 0.9), Re.cle(boule, (-8, -7, -7), HAUT, 1.0), Re.cle(boule, BAS, HAUT, 1.0, detend=2)}), 4)

    def test_un_fichier_abime_est_refait(self):
        a = Re.forme("boule", boule, BAS, HAUT, 1.0)
        f = next(self.d.iterdir())
        for contenu in (b"", b"PK\x03\x04 coupe", f.read_bytes()[:200]):
            f.write_bytes(contenu)
            n = self.calculs.call_count
            np.testing.assert_array_equal(Re.forme("boule", boule, BAS, HAUT, 1.0).v, a.v)
            self.assertEqual(self.calculs.call_count, n + 1)
        np.testing.assert_array_equal(Re.forme("boule", boule, BAS, HAUT, 1.0).v, a.v)         # et le fichier refait se relit
        self.assertEqual(self.calculs.call_count, 4)

    def test_une_version_legere_abimee_est_refaite(self):
        m = S.extrait(boule, BAS, HAUT, 1.0)
        fait = lambda: sculpte("boule", "peau", m, 120, lambda c, n: (c[:, 2] > 0).astype(int), reserve=self.d).leger()
        a = fait()
        f = next(self.d.glob("leger-boule-*.npz"))
        f.write_bytes(b"PK\x03\x04 coupe")
        for _ in range(2):
            b = fait()
            np.testing.assert_allclose(b.v, a.v, atol=1e-9)
            np.testing.assert_array_equal(b.t, a.t)


# ---- montage ----------------------------------------------------------------------------------------------------------------
class Taillee(Piece):
    """Une pièce sculptée réduite à ce que le montage en regarde : son nom et sa forme fine."""

    def __init__(self, nom, haute):
        super().__init__(nom, "peau")
        self.haute = haute


def volume(m):
    p = m.v[m.t]
    return float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() / 6)


class Montages(unittest.TestCase):
    def setUp(self):
        sq = marcheur().ajoute("pied_g", "corps", (0, 8, 4)).ajoute("pied_d", "corps", (0, -8, 4))
        corne = lambda p: S.capsule(p, (0, 0, 0), (0, 3, 2), 1.0, 0.6)          # penche vers la gauche : son reflet se reconnaît
        self.m = Mo.Montage("essai", sq, {"corne": None, "boule": None})
        self.m.sources = {"corne": Taillee("corne", S.extrait(corne, (-3, -3, -3), (3, 6, 5), 0.4)), "boule": Taillee("boule", S.extrait(boule, BAS, HAUT, 1.0))}

    def tout_pose(self):
        self.m.pose("boule", "corps")
        self.m.paire("corne", "pied_{}")
        return self.m

    def test_une_piece_oubliee_est_nommee(self):
        self.m.pose("boule", "corps")
        with self.assertRaisesRegex(ValueError, r"pièces jamais posées : \['corne'\]"):
            self.m.verifie()

    def test_une_piece_sans_ombre_est_nommee(self):
        m = self.tout_pose()
        m.ombre_locale("boule", "corps")
        with self.assertRaisesRegex(ValueError, r"pièces sans scène d'ombre : \['corne'\]"):
            m.verifie()
        m.ombre_au_sol("corne", -2.0)
        self.assertIs(m.verifie(), m)

    def test_la_droite_est_le_reflet_de_la_gauche(self):
        m = self.tout_pose()
        e = m.ensemble(["corne"])
        g, d = e.v[e.v[:, 1] > 0], e.v[e.v[:, 1] < 0]
        self.assertEqual(len(g), len(d))
        self.assertGreater(g[:, 1].max(), 11.0)                                  # la corne penche vers le dehors des deux côtés
        np.testing.assert_allclose(np.sort(g[:, 1]), np.sort(-d[:, 1]), atol=1e-9)
        une = volume(m.sources["corne"].haute)
        self.assertGreater(une, 0)
        self.assertAlmostEqual(volume(e), 2 * une, places=6)                      # le reflet n'est pas retourné comme un gant

    def test_l_ombre_locale_voit_ses_voisins_a_leur_place(self):
        """Dans le repère du pied, la boule du corps est décalée comme dans le monde."""
        m = self.tout_pose()
        m.ombre_locale("corne", "pied_g", voisins=[("boule", "corps")])
        v, t = m.scenes["corne"]
        n = len(m.sources["corne"].haute.v)
        np.testing.assert_allclose(v[n:].mean(0), m.sources["boule"].haute.v.mean(0) + [0, -8, 16], atol=1e-9)
        self.assertEqual(len(t), len(m.sources["corne"].haute.t) + len(m.sources["boule"].haute.t))
        m.ombre_monde("monde", ["boule"], ["boule"])
        m.ombre_locale("corne", "pied_g", monde="monde")
        np.testing.assert_allclose(m.scenes["corne"][0][n:], v[n:], atol=1e-9)

    def test_regions_d_une_patte(self):
        joint = np.array([10.0, 0, 0])
        f = Mo.region_membre(2.0, joint, 1.5)
        c = np.array([(0.1, 1.9, 0), (5, 0, 2), (11, 0, 0)], float)
        n = np.array([(0, 1, 0), (0, 0, 1), (-1, 0, 0)], float)                   # la rotule, l'enveloppe, le fond du creux qui regarde l'articulation
        self.assertEqual(f(c, n).tolist(), [1, 0, 2])
        axe = S.Axe([(0, 0, 0), (12, 0, 0)])
        self.assertEqual(Mo.region_membre(1.0, axe=axe)(np.array([(5.0, 2, 0), (5, -2, 0)]), n[:2]).tolist(), [0, 3])
        self.assertEqual(Mo.region_faces(axe)(np.array([(5.0, 0, 1), (5, 0, -1)]), n[:2]).tolist(), [0, 1])

    def test_une_recette_fausse_dit_quelle_piece(self):
        r = Mo.Recette(lambda p: S.boule(p, (0, 0, 0), 9), BAS, HAUT, 1.0, 100, lambda c, n: np.zeros(len(c), int), "peau")
        m = Mo.Montage("essai", marcheur(), {"trop_grosse": r}, tempfile.gettempdir())
        with mock.patch.object(Re, "DOSSIER", Path(tempfile.gettempdir()) / "aelyra-essai"), self.assertRaisesRegex(RuntimeError, "pièce trop_grosse : la forme touche le bord"):
            m.realise(2)


if __name__ == "__main__":
    unittest.main()
