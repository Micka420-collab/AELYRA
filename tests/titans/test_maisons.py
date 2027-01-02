"""Ce qui doit rester vrai des maisons d'Ostrelle, quoi qu'on y retouche : leur emprise, leur porte, leurs prises, leur poids, leur
silhouette, et le choix d'une maison pour chaque place du plan.

    python -m unittest tests.titans.test_maisons
    AELYRA_LENT=1 python -m unittest tests.titans.test_maisons      les vingt-trois maisons à leur niveau 0, au lieu de sept

Une vingtaine de secondes. Tout se vérifie sur les maillages ; le contrôle complet de chaque niveau reste l'affaire de
`python -m tools.titans.ville.maisons`. Sans `villes.json`, les tests du plan sont sautés.
"""
from __future__ import annotations

from functools import lru_cache
import importlib.util
import json
import math
import os
from pathlib import Path
import unittest

PRET = all(importlib.util.find_spec(m) for m in ("numpy", "scipy", "bpy"))
PLAN = Path(os.environ.get("AELYRA_VILLES", "/mnt/project-files/carte/villes/villes.json"))
LENT = os.environ.get("AELYRA_LENT", "") not in ("", "0")
if PRET:
    import numpy as np
    from scipy.optimize import linprog
    from scipy.spatial import ConvexHull

    from tools.titans.commun.actif import controler
    from tools.titans.ville import maisons as M

OST = "SM_AEL_OST_"
LETTRES = "ABCDEFGH"
COURANTES = [f"Maison_{l}{n}" for l in LETTRES for n in (2, 3)]
# Écrit à la main, d'après la commande : largeur, profondeur et hauteur des murs de la maison du plan que chacune remplace.
UNIQUES = {"Auberge": (8.54, 7.42, 6.2), "Comptoir": (8.16, 7.78, 6.2), "Logements": (9.29, 7.97, 9.3), "Guildes": (9.19, 8.06, 6.2), "Halle": (8.86, 8.41, 9.3)}
JOUEURS = ("Quai_Neuf", "Horaires")
TOUTES = [*COURANTES, *UNIQUES, *JOUEURS]
DE_PRES = TOUTES if LENT else ["Maison_A2", "Maison_C3", "Maison_D2", "Maison_H2", "Halle", "Quai_Neuf", "Horaires"]
# Au-dessus de 2,6 m, l'avancée permise sur la rue et sur les côtés ; en dessous, celle des seuils, des appuis et des pots de fleurs.
AVANCE_HAUTE, AVANCE_BASSE, JEU = (0.55, 0.30), (0.18, 0.11), 0.07
MOBILES = {
    "Maison_B3": ("Aiguilles", "Cloche", "Girouette"), "Maison_C2": ("Palan",), "Maison_C3": ("Palan",), "Maison_D2": ("Semaphore_00", "Semaphore_01"), "Maison_D3": ("Semaphore_00", "Semaphore_01"),
    "Maison_G2": ("Aiguilles", "Armillaire", "Engrenage_00"), "Maison_G3": ("Aiguilles", "Balancier", "Engrenage_00"), "Comptoir": ("Coffre",),
    "Halle": ("Balance", "Plateau_00", "Plateau_01", "Cloche"), "Quai_Neuf": ("Semaphore_00", "Palan", "Vapeur"), "Horaires": ("Aiguilles", "Cloche", "Girouette"),
}


# ------------------------------------------------------------------------------------------------ les outils
@lru_cache(None)
def maison(nom, d=0):
    return M.CATALOGUE[OST + nom].construire(d)


def emprise(nom):
    return (9.0, 7.75) if nom in COURANTES else (12.5, 10.0) if nom in JOUEURS else UNIQUES[nom][:2]


def triangles(f):
    return np.concatenate([np.stack([p[:, 0], p[:, k], p[:, k + 1]], 1) for p, *_ in f.lots for k in range(1, p.shape[1] - 1)])


def tranche(f, z0, z1):
    """Les points extrêmes de ce que la maison occupe entre deux hauteurs : ses sommets, et l'endroit où ses arêtes passent z0 et z1."""
    a = triangles(f)
    b = np.roll(a, -1, 1)
    out = [a[(a[..., 2] >= z0) & (a[..., 2] <= z1)]]
    for z in (z0, z1):
        da, db = a[..., 2] - z, b[..., 2] - z
        s = da * db < 0
        out.append(a[s] + (b[s] - a[s]) * (da[s] / (da[s] - db[s]))[:, None])
    return np.concatenate(out)


def relief(f, pas=0.5):
    """La maison vue du ciel : la hauteur la plus grande de chaque carreau d'un demi-mètre."""
    s = np.array([(a, b, 1 - a - b) for a in np.linspace(0, 1, 12) for b in np.linspace(0, 1, 12) if a + b <= 1.0001])
    q = np.einsum("sk,tkc->tsc", s, triangles(f)).reshape(-1, 3)
    i = np.floor((q[:, :2] + 5) / pas).astype(int)
    ok = ((i >= 0) & (i < 20)).all(1)
    z = np.zeros((20, 20))
    np.maximum.at(z, (i[ok, 0], i[ok, 1]), q[ok, 2])
    return z


def se_coupent(v, bas, haut):
    """Un volume convexe rencontre-t-il une boîte ?"""
    h = ConvexHull(v)
    return linprog(np.zeros(3), A_ub=h.equations[:, :3], b_ub=-h.equations[:, 3], bounds=list(zip(bas, haut)), method="highs").status == 0


def sol_sous_les_pieds(volumes, x, y, tete):
    """Le dessus des collisions à la verticale d'un point, sous la hauteur `tete`."""
    z = 0.0
    for e in volumes:
        pente, reste = e[:, 2], -(e[:, 0] * x + e[:, 1] * y + e[:, 3])
        if (reste[np.abs(pente) < 1e-9] < -1e-6).any():
            continue
        bas = (reste / np.where(pente < -1e-9, pente, np.nan))
        haut = (reste / np.where(pente > 1e-9, pente, np.nan))
        bas, haut = np.nanmax(bas), np.nanmin(haut)
        if haut > bas and bas < tete:
            z = max(z, float(haut))
    return z


@unittest.skipUnless(PRET, "numpy, scipy et bpy sont nécessaires")
class Catalogue(unittest.TestCase):
    def test_les_vingt_trois_noms_et_leurs_budgets(self):
        attendu = {**{OST + n: 18000 for n in COURANTES}, **{OST + n: 30000 for n in UNIQUES}, **{OST + n: 35000 for n in JOUEURS}}
        self.assertEqual({n: a.budget for n, a in M.CATALOGUE.items()}, attendu)
        self.assertTrue(all(a.lods == (0, 1, 2, 3) and a.note for a in M.CATALOGUE.values()))

    def test_controle_de_quelques_maisons(self):
        for n in ("Maison_A2", "Maison_E3", "Guildes"):
            fiche = controler(OST + n, M.CATALOGUE[OST + n])
            self.assertEqual([x["niveau"] for x in fiche["niveaux"]], [0, 1, 2, 3])

    def test_le_hasard_est_fixe(self):
        for n, d in (("Maison_C2", 0), ("Halle", 1), ("Horaires", 2)):
            a = maison(n, d)
            np.random.seed(7), np.random.random(100)           # le hasard du voisin n'y change rien
            b = M.CATALOGUE[OST + n].construire(d)
            self.assertEqual((a.noms, len(a.lots), sorted(a.prises)), (b.noms, len(b.lots), sorted(b.prises)), n)
            self.assertTrue(all(la[4] == lb[4] and all(np.array_equal(x, y) for x, y in zip(la[:4], lb[:4])) for la, lb in zip(a.lots, b.lots)), n)


@unittest.skipUnless(PRET, "numpy, scipy et bpy sont nécessaires")
class DePres(unittest.TestCase):
    def test_emprises(self):
        for n in DE_PRES:
            l, p = emprise(n)
            f = maison(n)
            self.assertLess(abs(f.boite_englobante()[0][2]), 0.20, f"{n} : les pieds au sol")
            bandes = [(-1, 60, (0, 0), 0.02)] if n in JOUEURS else [(-1, 2.55, AVANCE_BASSE, 0), (2.65, 60, AVANCE_HAUTE, JEU)]
            for z0, z1, (rue, cote), jeu in bandes:
                q = tranche(f, z0, z1)
                self.assertLessEqual(np.abs(q[:, 0]).max(), l / 2 + cote + jeu, f"{n} : trop large entre {z0} et {z1} m")
                self.assertGreaterEqual(q[:, 1].min(), -p / 2 - rue - jeu, f"{n} : avance trop sur la rue entre {z0} et {z1} m")

    def test_la_porte_donne_sur_la_rue_et_rien_ne_la_barre(self):
        for n in DE_PRES:
            f = maison(n)
            x, y, z = f.prises["Porte"]
            self.assertLess(abs(x), 0.02, n)
            self.assertLess(y, -0.9, f"{n} : `Porte` doit être côté rue, le service s'appelle `Porte_01`")
            self.assertLessEqual(z, 0.8, n)
            passage = (x - 0.40, -7.0, z + 0.40), (x + 0.40, y + 0.30, z + 1.85)
            self.assertFalse([k for k, v in enumerate(f.volumes) if se_coupent(v, *passage)], f"{n} : une collision barre la porte")

    def test_on_monte_jusqu_a_la_porte(self):
        """De la rue au seuil, jamais de marche plus haute que ce qu'un personnage franchit en marchant."""
        for n in DE_PRES:
            f = maison(n)
            _, y, z = f.prises["Porte"]
            volumes = [ConvexHull(v).equations for v in f.volumes]
            for x in (-0.35, 0.0, 0.35):
                pied = [0.0]
                for q in np.arange(-6.0, y + 0.5, 0.05):
                    pied.append(sol_sous_les_pieds(volumes, x, q, pied[-1] + 1.0))
                self.assertLess(np.abs(np.diff(pied)).max(), 0.20, f"{n} : une marche trop haute")
                self.assertAlmostEqual(pied[-1], z, delta=0.16, msg=f"{n} : le seuil et la prise `Porte` ne sont pas au même niveau")

    def test_prises(self):
        for n in DE_PRES:
            f = maison(n)
            lo, hi = f.boite_englobante()
            for prise in ("Porte", "Fumee", "Lumiere_00", *MOBILES.get(n, ())):
                self.assertIn(prise, f.prises, n)
            for k, p in f.prises.items():
                self.assertTrue((p > lo - 0.75).all() and (p < hi + 0.75).all(), f"{n} : {k} est loin de la maison")
        horloges = {k: tuple(np.round(p, 2)) for k, p in maison("Horaires").prises.items() if k.startswith("Aiguilles")}
        self.assertEqual((len(horloges), len(set(horloges.values()))), (5, 5), "les quatre cadrans de la tour et celui de la halle")

    def test_huit_matieres(self):
        for n in DE_PRES:
            self.assertLessEqual(len(maison(n).noms), 8, n)

    def test_collisions(self):
        for n in DE_PRES:
            f = maison(n)
            lo, hi = f.boite_englobante()
            self.assertLessEqual(len(f.volumes), 20, n)
            for v in f.volumes:
                self.assertGreater(ConvexHull(v).volume, 1e-4, f"{n} : un volume plat")
                self.assertTrue((v.min(0) > lo - 0.12).all() and (v.max(0) < hi + 0.12).all(), f"{n} : une collision invisible dépasse")
            l, p = emprise(n)
            if n in COURANTES:                                 # on n'entre pas dans le corps de la maison par ses côtés
                self.assertTrue(any(se_coupent(v, (l / 2 - 1.0, -0.5, 1.0), (l / 2 - 0.7, 0.5, 1.8)) for v in f.volumes), n)


@unittest.skipUnless(PRET, "numpy, scipy et bpy sont nécessaires")
class DeLoin(unittest.TestCase):
    def test_quatre_matieres_et_un_poids_de_plume(self):
        for n in TOUTES:
            for d, borne in ((2, 1100), (3, 280)):
                f = maison(n, d)
                self.assertLessEqual(len(f.noms), 4, f"{n}, niveau {d}")
                self.assertLessEqual(f.triangles(), borne, f"{n}, niveau {d}")

    def test_la_nuit_chaque_maison_a_ses_carreaux(self):
        """Au niveau 3, la ville n'est plus que des masses et des fenêtres : au moins deux restent allumées sur la rue."""
        for n in TOUTES:
            f = maison(n, 3)
            verre = f.noms.index("verre_chaud")
            allumes = sum(int(((n_[:, 0, 1] < -0.5) & (c[:, :, :3].mean((1, 2)) > 0.10)).sum()) for _, n_, _, c, m in f.lots if m == verre)
            self.assertGreaterEqual(allumes, 2, n)

    def test_huit_silhouettes_vues_du_ciel(self):
        for h in "23":
            r = {l: relief(maison(f"Maison_{l}{h}", 2)) for l in LETTRES}
            for i, a in enumerate(LETTRES):
                for b in LETTRES[i + 1:]:
                    self.assertGreater(np.abs(r[a] - r[b]).mean(), 0.35, f"{a}{h} et {b}{h} se ressemblent trop")

    def test_trois_niveaux_ne_sont_pas_deux_niveaux_etires(self):
        for l in LETTRES:
            a, b = (relief(maison(f"Maison_{l}{h}", 2)) for h in "23")
            self.assertGreater(np.median(b[b > 0]) - np.median(a[a > 0]), 1.7, f"{l} : un étage de plus, coupoles et girouettes mises à part")
            self.assertGreater(np.abs(a / a.max() - b / b.max()).mean(), 0.04, l)


@unittest.skipUnless(PRET, "numpy, scipy et bpy sont nécessaires")
class Choix(unittest.TestCase):
    def test_caractere_et_niveaux(self):
        for i, l in enumerate(LETTRES):
            for h, n in ((6.2, 2), (9.3, 3)):
                self.assertEqual(M.choisir({"variant": 2 * i, "size_m": [9.0, 7.75, h]}), (f"{OST}Maison_{l}{n}", 1.0, 1.0))

    def test_echelles_bornees(self):
        self.assertEqual(M.choisir({"variant": 0, "size_m": [6.0, 20.0, 6.2]})[1:], (0.95, 1.05))
        self.assertAlmostEqual(M.choisir({"variant": 0, "size_m": [9.18, 7.75, 6.2]})[1], 1.02)

    @unittest.skipUnless(PLAN.exists(), "le plan des villes n'est pas là")
    def test_les_320_places_du_plan(self):
        ville = next(v for v in json.loads(PLAN.read_text(encoding="utf-8")) if v["id"] == "city_ostrelle")
        places = [p for p in ville["pieces"] if p["part"] == "house"]
        self.assertEqual(len(places), 320)
        choix = [M.choisir(p) for p in places]
        self.assertTrue(all(n in M.CATALOGUE for n, *_ in choix))
        self.assertEqual({n for n, *_ in choix}, {OST + n for n in COURANTES}, "les seize maisons servent toutes")
        self.assertTrue(all(0.95 <= e <= 1.05 for c in choix for e in c[1:]))
        # Les toits de deux voisines ne se croisent jamais, avancées comprises.
        coins = []
        for p, (n, ex, ey) in zip(places, choix):
            lo, hi = maison(n[len(OST):], 2).boite_englobante()
            a = math.radians(p["yaw_deg"])
            tour = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
            coins.append(np.array([(lo[0] * ex, lo[1] * ey), (hi[0] * ex, lo[1] * ey), (hi[0] * ex, hi[1] * ey), (lo[0] * ex, hi[1] * ey)]) @ tour + np.array(p["p"][:2]))
        centres = np.array([p["p"] for p in places], float)
        for i in range(len(places)):
            for j in range(i + 1, len(places)):
                if np.hypot(*(centres[i] - centres[j])[:2]) < 14 and abs(centres[i][2] - centres[j][2]) < 6:
                    self.assertGreater(self._jour(coins[i], coins[j]), 0.25, f"les toits des places {i} et {j} se touchent")

    @staticmethod
    def _jour(a, b):
        """L'écart entre deux rectangles tournés, négatif s'ils se croisent."""
        jour = -math.inf
        for q in (a, b):
            for k in range(4):
                e = q[(k + 1) % 4] - q[k]
                n = np.array([e[1], -e[0]]) / np.linalg.norm(e)
                jour = max(jour, (b @ n).min() - (a @ n).max(), (a @ n).min() - (b @ n).max())
        return jour


if __name__ == "__main__":
    unittest.main()
