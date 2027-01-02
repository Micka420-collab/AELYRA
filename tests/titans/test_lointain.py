"""Ce qui doit rester vrai d'Ostrelle vue du large : les vides convenus avec la carte, les horloges à l'heure, les pattes qui portent.

    python -m unittest tests.titans.test_lointain

La ville se bâtit ici, sans Blender, sur une carapace inventée : rien à fabriquer d'avance. Les aiguilles du jeu (aiguilles.hlsl)
sont compilées en C++ avec quelques définitions, puis comparées à celles que la planche sait peindre.
"""
from __future__ import annotations

from functools import lru_cache
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError as e:
    raise unittest.SkipTest(f"numpy et scipy sont nécessaires : {e}")

from tools.titans.corps import allure, squelette
from tools.titans.ville import loin_bati as L, loin_exporter as X, loin_masses as M, loin_ostrelle as V, loin_planche as LP

RACINE = Path(__file__).resolve().parents[2]
HLSL = RACINE / "tools/titans/unreal/aiguilles.hlsl"
GPP = shutil.which("g++")


def carapace_inventee():
    """Un dos bombé aux mesures d'Ostrelle : 240 m de demi-largeur, le pont à 403,7 m, le bord cent mètres plus bas."""
    x, y = np.meshgrid(np.arange(-560, 561), np.arange(-260, 261), indexing="ij")
    f = (x / 540) ** 2 + (y / 240) ** 2
    return V.Carapace(np.where(f < 1, X.PONT + 30 - 130 * f ** 1.5, -1e9), X.PONT)


@lru_cache(None)
def ville():
    f = V.batir(carapace_inventee(), 5)
    return f, L.triangles(f)


def semis(P, n=6):
    """Des points sur chaque triangle, bords compris."""
    w = np.array([(i, j, n - i - j) for i in range(n + 1) for j in range(n + 1 - i)]) / n
    return np.einsum("kc,mcx->kmx", w, P).reshape(-1, 3)


class Ville(unittest.TestCase):
    def test_vides_de_la_carte(self):
        """La Main et ses ascenseurs, le quai des reviens-vite, la vue du Parvis vers la Tour, le ciel de la grand-place : rien dedans."""
        x, y, z = semis(ville()[1]["P"]).T
        for nom, dedans in {"Main": (np.abs(x) < 34) & (y < -150) & (z > 0), "reviens-vite": (x > -75) & (x < 15) & (y > 150) & (z > 0),
                            "Parvis": (np.abs(x) < 20) & (y > -132) & (y < 0) & (z > .5), "grand-place": (np.hypot(x, y) < 31) & (z > .5)}.items():
            self.assertEqual(int(dedans.sum()), 0, f"{nom} : {np.round(np.c_[x, y, z][dedans][:3], 1).tolist()}")

    def test_taille(self):
        """Assez large pour se lire du quai (plus de la moitié des 1 546 m de la bête), assez basse pour rester une ville."""
        P = ville()[1]["P"]
        bas, haut = P.min((0, 1)), P.max((0, 1))
        self.assertGreater(haut[0] - bas[0], 850), self.assertLess(haut[0] - bas[0], 1040)
        self.assertGreater(haut[2], 300), self.assertLess(haut[2], 380)
        self.assertLess(len(P), 400_000)

    def test_rien_de_casse(self):
        t = ville()[1]
        for k in ("P", "N", "UV", "A"):
            self.assertTrue(np.isfinite(t[k]).all(), k)
        self.assertLess(np.abs(np.linalg.norm(t["N"], axis=2) - 1).max(), 1e-6)

    def test_chacun_dans_sa_case(self):
        """Une face à cheval sur deux cases prendrait la couleur de la voisine : un rocher rouge érable, par exemple. Le mur, lui, court sur toute sa bande."""
        t = ville()[1]
        u = t["UV"][..., 0] * LP.LONG / LP.CASE
        faux = (np.floor(u.max(1) - 1e-4) != np.floor(u.min(1) + 1e-4)) & (t["B"] != LP.BANDES["muraille"])
        self.assertEqual(np.bincount(t["B"][faux], minlength=8).tolist(), [0] * 8)
        v = (1 - t["UV"][..., 1]) * LP.LONG / 16
        self.assertTrue((np.floor(v.max(1) - 1e-4) == t["B"]).all() and (np.floor(v.min(1) + 1e-4) == t["B"]).all())

    def test_une_fenetre_sur_trois(self):
        f, _ = ville()
        vitre, case = f["B"] == LP.BANDES["lumiere"], np.floor(f["U"][..., 0].mean(1) / LP.CASE).astype(int)
        allumees = int((vitre & np.isin(case, [LP.LUMIERES[k] for k in ("carreaux", "vantaux", "haute", "verriere")])).sum())
        eteintes = int((vitre & (case == LP.LUMIERES["eteinte"])).sum())
        self.assertGreater(allumees / (allumees + eteintes), .27), self.assertLess(allumees / (allumees + eteintes), .43)
        self.assertTrue((f["A"][vitre & (case == LP.LUMIERES["eteinte"]), 0] == 0).all())

    def test_cinq_grandes_horloges_a_babord(self):
        r = ville()[0]["R"]
        c = r[r[:, 0] == L.REPERES.index("cadran")]
        du_quai = c[:, 4:7] @ np.array([math.cos(math.radians(76)), math.sin(math.radians(76)), 0]) > .7
        self.assertGreaterEqual(int((du_quai & (c[:, 7] > 13)).sum()), 5)
        self.assertGreater(c[du_quai, 7].max(), 21)                      # la plus grande : plus de 2,7 % de la bête en largeur

    def test_rien_devant_les_cadrans(self):
        """Chaque horloge tournée vers le large se voit entière : aucun mur, aucun toit à moins de 50 m devant son émail."""
        f, t = ville()
        for r in f["R"][f["R"][:, 0] == 0]:
            c, n, rayon = r[1:4], r[4:7], r[7]
            if c[1] * n[1] < 0 or abs(c[1]) < 60:                        # les revers des halles donnent sur la montagne
                continue
            P = t["P"][np.linalg.norm(t["P"].mean(1) - c, axis=1) < 90]
            e1, e2, lat = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0], np.cross((0, 0, 1.0), n)
            h = np.cross(n, e2)
            det = (e1 * h).sum(1)
            inv = np.where(np.abs(det) > 1e-9, 1 / np.where(det == 0, 1, det), 0)
            for a in np.linspace(0, math.tau, 12, endpoint=False):
                for k in (.4, .9):
                    s = c + n * .8 + rayon * k * (lat * math.cos(a) + np.array((0, 0, 1)) * math.sin(a)) - P[:, 0]
                    q = np.cross(s, e1)
                    u, v, d = inv * (s * h).sum(1), inv * (q @ n), inv * (e2 * q).sum(1)
                    coupe = (inv != 0) & (u >= 0) & (v >= 0) & (u + v <= 1) & (d > 0) & (d < 50)
                    self.assertFalse(coupe.any(), f"cadran {np.round(c)} caché par {np.round(P[coupe].mean(1)[:2])}")

    def test_toujours_la_meme(self):
        a, b = ville()[0], V.batir(carapace_inventee(), 5)
        self.assertTrue(all(np.array_equal(a[k], b[k]) for k in ("P", "U", "A")))


class Masses(unittest.TestCase):
    def test_pan_courbe_sans_fente(self):
        """Un pan tombant suit le bord de la carapace : ses travées restent jointives, ses normales restent celles de ses faces."""
        recul = lambda x: 9 * (x / 40) ** 2
        t = M.pan_tombant(80, 30, 0, -50, np.random.default_rng(3), 5, recul=recul)
        P = t["P"]
        n = np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 1])
        a = np.linalg.norm(n, axis=1)
        plates = a > 1e-3
        accord = np.einsum("qi,qi->q", n[plates] / a[plates, None], t["N"][plates].mean(1))
        self.assertGreater(np.quantile(accord, .02), .9)
        self.assertGreater(float(P[..., 1].min()), -6)

    def test_socle_laisse_le_haut_ouvert(self):
        b = M.massif(40, 20, 10, -5, np.random.default_rng(1))
        P = b.fige()["P"]
        self.assertAlmostEqual(float(P[..., 2].min()), -5, 3), self.assertLess(float(P[..., 2].max()), 12)

    def test_eparpiller(self):
        r = np.zeros((40, 8))
        r[:, 1:4] = np.random.default_rng(2).uniform(-100, 100, (40, 3))
        e = X.eparpiller(r, 6)
        self.assertEqual(len(e), 6), self.assertEqual(len(np.unique(e[:, 1])), 6), self.assertEqual(len(X.eparpiller(r[:4], 6)), 4)
        self.assertEqual(float(e[0, 3]), float(r[:, 3].max()))

    def test_souder_garde_les_dos(self):
        """Deux faces dos à dos ont les mêmes sommets : un importateur jetterait la seconde si elle ne recevait pas les siens."""
        a = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0.0]])
        S, T = X.souder(np.stack([a, a[::-1], a + (0, 0, 1)]))
        self.assertEqual(len(np.unique(np.sort(T, 1), axis=0)), 3)
        self.assertTrue(np.allclose(S[T], np.stack([a, a[::-1], a + (0, 0, 1)])))


class Horloges(unittest.TestCase):
    HEURES = (0.0, 3.25, 8.3333, 12.5, 17.95, 23.5)
    N = 128

    @unittest.skipUnless(GPP, "g++ est nécessaire")
    def test_le_jeu_trace_les_memes_aiguilles(self):
        """aiguilles.hlsl, lu comme du C++, contre les aiguilles peintes par la planche."""
        source = '''#include <cmath>
#include <cstdio>
struct float2 { float x, y; float2 operator-(float2 o) const { return {x - o.x, y - o.y}; } float2 operator/(float k) const { return {x / k, y / k}; } };
static float frac(float x) { return x - std::floor(x); }
static float saturate(float x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
static float lerp(float a, float b, float t) { return a + (b - a) * t; }
static float length(float2 p) { return std::hypot(p.x, p.y); }
static float dot(float2 a, float2 b) { return a.x * b.x + a.y * b.y; }
static float step(float a, float b) { return b >= a ? 1.f : 0.f; }
static float pas_ecran;
static float2 ddx(float2) { return {pas_ecran, 0}; }
static float2 ddy(float2) { return {0, pas_ecran}; }
#define float2(...) float2{__VA_ARGS__}
static float max(float a, float b) { return a > b ? a : b; }
using std::abs; using std::sin; using std::cos;
static float aiguille(float2 UV, float Heure) {
''' + HLSL.read_text() + '''
}
int main(int n, char** a) {
    int c = atoi(a[1]); const float cote = 0.125f * 15 / 16; pas_ecran = cote / 0.057421875f / c;   // la case, moins sa marge
    for (int h = 2; h < n; h++) for (int j = 0; j < c; j++) for (int i = 0; i < c; i++)
        printf("%.3f\\n", aiguille(float2(0.5625f + ((i + .5f) / c - .5f) * cote, 0.9375f + ((j + .5f) / c - .5f) * cote), (float)atof(a[h])));
}'''
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.cpp").write_text(source)
            subprocess.run([GPP, "-std=c++20", "-O1", "-include", "cstdlib", f"{d}/a.cpp", "-o", f"{d}/a"], check=True, capture_output=True)
            r = subprocess.run([f"{d}/a", str(self.N), *map(str, self.HEURES)], check=True, capture_output=True, text=True)
        jeu = np.array(r.stdout.split(), float).reshape(len(self.HEURES), self.N, self.N)
        nu = LP._cadran(self.N)[0].mean(-1)
        for h, g in zip(self.HEURES, jeu):
            peint, clair = np.abs(LP._cadran(self.N, h)[0].mean(-1) - nu) > .08, nu > .5 * np.median(nu)
            g = np.where(clair, g, 0)                                    # sur un chiffre noir, une aiguille noire ne se voit pas
            commun, tout = (peint & (g > .5)).sum(), (peint | (g > .5)).sum()
            self.assertGreater(commun / tout, .70, f"{h} h : {commun} texels communs sur {tout}")

    def test_hors_du_cadran_rien(self):
        """Le centre et le rayon écrits dans le nuanceur sont ceux de la case du cadran."""
        texte = HLSL.read_text()
        centre = [float(x) for x in re.search(r"UV - float2\(([\d.]+), ([\d.]+)\)", texte).groups()]
        u, v = (LP.LUMIERES["cadran"] + .5) * LP.CASE / LP.LONG, (LP.BANDES["lumiere"] + .5) * 16 / LP.LONG
        self.assertEqual(centre, [u, v])
        self.assertLess(float(re.search(r"/ ([\d.]+);", texte).group(1)), .5 * LP.CASE / LP.LONG)


class Pattes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not GPP:
            raise unittest.SkipTest("g++ est nécessaire : les pattes viennent du moteur")
        cls.arret, cls.pas = allure.au_mole()[1], allure.en_plein_pas()[1]

    def test_les_os_gardent_leur_longueur(self):
        for j, p in zip(squelette.jambes("ostrelle"), self.pas.pattes):
            self.assertAlmostEqual(float(np.linalg.norm(p["genou"] - p["hanche"])), j.cuisse, 2)
            self.assertAlmostEqual(float(np.linalg.norm(p["cheville"] - p["genou"])), j.tibia, 2)

    def test_meme_fond_meme_corps(self):
        self.assertEqual(self.arret.corps, self.pas.corps)
        for a, p in zip(self.arret.pattes, self.pas.pattes):
            self.assertAlmostEqual(float(a["sole"][2]), float(p["sole"][2]), 6), self.assertAlmostEqual(float(a["sole"][1]), float(p["sole"][1]), 6)

    def test_trois_devant_trois_derriere(self):
        """La marche à six pattes : l'avant et l'arrière d'un flanc vont avec le milieu de l'autre ; le centre du corps reste entre les appuis."""
        d = {j.nom: float(p["cheville"][0] - p["hanche"][0]) for j, p in zip(squelette.jambes("ostrelle"), self.pas.pattes)}
        self.assertTrue(all(d[n] > 90 for n in ("avant_g", "milieu_d", "arriere_g")) and all(d[n] < -60 for n in ("avant_d", "milieu_g", "arriere_d")), d)
        x = [float(p["sole"][0]) for p in self.pas.pattes]
        self.assertLess(min(x), -300), self.assertGreater(max(x), 300)


class Cornes(unittest.TestCase):
    """Rien ne se traverse : la tête tourne, lève et baisse le nez, et les cornes restent loin des toits."""

    @staticmethod
    def cornes():
        """Les deux cornes au repos : [(points, rayons)], lues dans le sculpteur. Seul le dernier tiers vise la ville, mais on les prend entières."""
        texte, out = (RACINE / "native/titans/ostrelle.hpp").read_text(encoding="utf-8"), []
        for i, r0 in ((0, 25.0), (1, 20.0)):
            fil = re.search(r"corne\[%d\] = Fil\(\{Tete::monde\(.*?\), (.*?)\}, \d+, " % i, texte).group(1)
            c = np.array([[float(v) for v in q.split(",")] for q in re.findall(r"\{([^{}]+)\}", fil)])
            d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
            u = np.linspace(0, 1, 60)
            out.append((np.stack([np.interp(u, d / d[-1], c[:, k]) for k in range(3)], 1), r0 * (1 - u) ** .74 + 5.4))         # 5,4 : la meule et les anneaux, en large
        return out

    def test_la_tete_tourne_sans_toucher_la_ville(self):
        if not GPP:
            self.skipTest("g++ est nécessaire : la hauteur du corps vient du moteur")
        from scipy.spatial import cKDTree
        from tools.titans.corps.ostrelle import poser
        P = ville()[1]["P"]
        toits = cKDTree(semis(P[P[:, :, 0].max(1) > 150], 4))
        montee = allure.au_mole()[1].corps[2] - X.PONT
        b, pire = allure.BORNES, (1e9, None)
        for lacet in (b["lacet"][0], 0.0, .5, b["lacet"][1]):
            for cou in b["cou"]:
                for tete in b["tete"]:
                    R, t = poser(allure.tourner_la_tete(lacet, cou, tete))["tete"]
                    for q, r in self.cornes():
                        pire = min(pire, (float((toits.query(q @ R.T + t + (0, 0, montee))[0] - r).min()), (lacet, cou, tete)))
        self.assertGreater(pire[0], 10, f"la corne passe à {pire[0]:.1f} m d'un mur, pose {pire[1]}")

    def test_le_regard_du_mole_est_dans_les_bornes(self):
        b = allure.BORNES
        for vers in (-1.0, 1.0):
            a = allure.regard(vers)
            self.assertTrue(b["tete"][0] <= a["tete"][0] <= b["tete"][1] and b["cou"][0] <= a["cou_1"][0] <= b["cou"][1])
            self.assertEqual(a, allure.tourner_la_tete(vers, a["cou_1"][0], a["tete"][0]) | {n: q for n, q in a.items() if n.startswith("queue")})


class Livraison(unittest.TestCase):
    """Ce qui a été fabriqué, s'il est là : des fichiers de moins de 25 Mo, comptés juste."""

    def test_manifestes(self):
        vus = 0
        for d in (RACINE / "build/titans/lointain/ostrelle", RACINE / "build/titans/lointain/ville"):
            for m in ("corps.json", "corps_pas.json", "ville.json"):
                if (d / m).exists():
                    for f in json.loads((d / m).read_text())["fichiers"]:
                        vus += 1
                        self.assertLess(f["octets"], 25_000_000, f["fichier"])
                        self.assertEqual((d / f["fichier"]).stat().st_size, f["octets"], f["fichier"])
        if not vus:
            self.skipTest("rien de fabriqué ici")


if __name__ == "__main__":
    unittest.main()
