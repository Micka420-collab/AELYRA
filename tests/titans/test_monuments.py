"""Ce qui doit rester vrai des monuments d'Ostrelle, quoi qu'on y retouche : les emprises, les raccords de la terrasse, les pentes que l'on
gravit, les passages libres, les prises que le moteur attend, et deux ou trois choses que dit l'histoire.

    python -m unittest tests.titans.test_monuments

Tout se vérifie sur les maillages, sans moteur et sans image. La géométrie des grandes pièces est lue au niveau 1 ; le contrôle du
catalogue (budgets, silhouettes, sens des faces), lui, bâtit tous les niveaux une fois.
"""
from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
import importlib.util
import math
import unittest

PRET = all(importlib.util.find_spec(m) for m in ("numpy", "scipy", "PIL", "bpy"))
if PRET:
    import numpy as np

    from tools.titans.commun import actif
    from tools.titans.commun.forge import Forge
    from tools.titans.ville import monuments as M
    from tools.titans.ville import monuments_arche as A
    from tools.titans.ville import monuments_escalier as E
    from tools.titans.ville import monuments_porte as G
    from tools.titans.ville import monuments_terrasse as T
    from tools.titans.ville import monuments_tour as H

MURS = ("Mur_Terrasse_A", "Mur_Terrasse_B", "Mur_Terrasse_C")


# ------------------------------------------------------------------------------------------------ les outils
@lru_cache(None)
def piece(nom, d=1):
    return M.CATALOGUE["SM_AEL_OST_" + nom].construire(d)


@lru_cache(None)
def volumes(nom):
    """Les collisions d'une volée, sans rebâtir la volée."""
    f = Forge(nom, 0)
    {"Grand_Escalier": E.collisions_escalier, "Rampe": E.collisions_rampe}[nom](f)
    return f.volumes


def triangles(f, matieres=None):
    r = [np.stack([p[:, 0], p[:, k], p[:, k + 1]], 1) for p, _, _, _, m in f.lots if matieres is None or f.noms[m] in matieres for k in range(1, p.shape[1] - 1)]
    return np.concatenate(r) if r else np.zeros((0, 3, 3))


def sommets(f, matieres=None):
    return triangles(f, matieres).reshape(-1, 3)


class Sonde:
    """Des rayons parallèles à un axe, à travers un maillage."""

    def __init__(self, t, axe):
        self.t, self.axe, (self.u, self.v) = t, axe, [k for k in range(3) if k != axe]
        self.lo, self.hi = t.min(1), t.max(1)

    def touches(self, a, b):
        """Où le rayon mené par (a, b), dans le plan des deux autres axes, traverse la matière : les abscisses, triées."""
        u, v = self.u, self.v
        k = (self.lo[:, u] <= a) & (self.hi[:, u] >= a) & (self.lo[:, v] <= b) & (self.hi[:, v] >= b)
        q = self.t[k]
        if not len(q):
            return np.zeros(0)
        d = q[:, :, [u, v]] - (a, b)
        x = lambda i, j: d[:, i, 0] * d[:, j, 1] - d[:, i, 1] * d[:, j, 0]
        w = np.stack([x(1, 2), x(2, 0), x(0, 1)], 1)
        s = w.sum(1)
        ok = np.abs(s) > 1e-12
        w = np.where(ok[:, None], w / np.where(ok, s, 1)[:, None], -1)
        ok &= (w > -1e-9).all(1)
        return np.sort(np.sum(w[ok] * q[ok][:, :, self.axe], 1))


def jours(t, azimut, garde, ech=40, mini=8):
    """Les taches de lumière enfermées dans l'ombre portée d'un maillage, regardé à l'horizontale : [(aire en pixels, x, z)].
    `garde(x, z)` : la part de l'image où il ne doit pas y en avoir ; x court vers la droite du spectateur."""
    from PIL import Image, ImageDraw
    from scipy.ndimage import find_objects, label
    a = math.radians(azimut)
    x, z = t[..., :2] @ (-math.sin(a), math.cos(a)), t[..., 2]
    x0, z0 = x.min() - 0.3, z.min()
    im = Image.new("L", (int((x.max() + 0.3 - x0) * ech), int((z.max() + 0.3 - z0) * ech)), 255)
    d = ImageDraw.Draw(im)
    for q in np.stack([(x - x0) * ech, im.height - 1 - (z - z0) * ech], -1).round(1).tolist():
        d.polygon([tuple(v) for v in q], fill=0)
    taches, _ = label(np.asarray(im) > 0)
    dehors, r = set(np.concatenate([taches[0], taches[:, 0], taches[:, -1]]).tolist()), []
    for k, (h, l) in enumerate(find_objects(taches), 1):
        n = int((taches[h, l] == k).sum())
        p = (x0 + (l.start + l.stop) / 2 / ech, z0 + (im.height - 1 - (h.start + h.stop) / 2) / ech)
        if k not in dehors and n >= mini and garde(*p):
            r.append((n, round(p[0], 2), round(p[1], 2)))
    return sorted(r, reverse=True)


def dedans(t, lo, hi):
    """Ce que les triangles laissent dans une boîte. Chacun est rogné par les six plans : rien ne passe entre les mailles."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    out = []
    for q in t[(t.max(1) > lo).all(1) & (t.min(1) < hi).all(1)]:
        q = list(q)
        for axe in range(3):
            for borne, sens in ((lo[axe], 1), (hi[axe], -1)):
                r = []
                for a, b in zip(q, q[1:] + q[:1]):
                    da, db = sens * (a[axe] - borne), sens * (b[axe] - borne)
                    if da >= 0:
                        r.append(a)
                    if da * db < 0:
                        r.append(a + (b - a) * da / (da - db))
                q = r
                if not q:
                    break
            if not q:
                break
        if q:
            out.append(np.mean(q, 0))
    return np.array(out).reshape(-1, 3)


def perdus(t, oeil, cibles, loin=12.0):
    """Combien de regards partis d'`oeil` vers chaque cible traversent le maillage sans rien toucher."""
    o, d = np.asarray(oeil, float), np.asarray(cibles, float) - oeil
    d /= np.linalg.norm(d, axis=1)[:, None]
    e1, e2, s = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0], o - t[:, 0]
    q = np.cross(s, e1)
    n = 0
    for r in d:
        h = np.cross(r, e2)
        det = (e1 * h).sum(1)
        k = np.where(np.abs(det) > 1e-12, 1 / np.where(det == 0, 1, det), 0)
        u, v, x = k * (s * h).sum(1), k * (q @ r), k * (e2 * q).sum(1)
        n += not bool(((u >= 0) & (v >= 0) & (u + v <= 1) & (x > 0.05) & (x < loin) & (k != 0)).any())
    return n


def plans(volume):
    """Les faces d'une collision convexe : normale et distance."""
    from scipy.spatial import ConvexHull
    return ConvexHull(volume).equations


def heurte(volumes, points):
    """Quels points tombent dans une collision."""
    p = np.asarray(points, float)
    r = np.zeros(len(p), bool)
    for v in volumes:
        e = plans(v)
        r |= (p @ e[:, :3].T + e[:, 3] < -1e-6).all(1)
    return r


@unittest.skipUnless(PRET, "il faut numpy, scipy et bpy, comme pour modeler")
class Monuments(unittest.TestCase):
    def entre(self, x, a, b, message=""):
        self.assertGreaterEqual(x, a, message)
        self.assertLessEqual(x, b, message)

    # ---------------------------------------------------------------------------------------- les emprises
    def test_emprises(self):
        """Personne ne déborde de la place que le plan de la ville lui donne."""
        limites = {                                                    # x, y, z : au moins, au plus
            "Porte_Greffe": ((-8, 8), (-4, 4.001), (-0.03, 15)),
            "Mur_Terrasse_Angle": ((-1.35, 1.35), (-1.35, 1.35), (-0.03, 17.5)),
            "Grand_Escalier": ((-7.25, 7.25), (-1.2, 28.1), (-0.001, 14.2)),
            "Rampe": ((-3.75, 3.75), (-0.1, 32.1), (-0.001, 14.5)),
            "Arche_Soeur": ((-3.95, 3.95), (-1.6, 1.6), (-0.03, 6.45)),
        }
        for nom, bornes in limites.items():
            for d in (1, 2, 3):
                p = sommets(piece(nom, d))
                for axe, (a, b) in enumerate(bornes):
                    self.entre(p[:, axe].min(), a, b, f"{nom}, niveau {d}, axe {axe}")
                    self.entre(p[:, axe].max(), a, b, f"{nom}, niveau {d}, axe {axe}")

    def test_la_tour_tient_dans_sa_place(self):
        for d in (1, 2, 3):
            p = sommets(piece("Tour_Heure", d))
            r = np.hypot(p[:, 0], p[:, 1])
            self.assertLessEqual(r[p[:, 2] < 3].max(), 6.5, "les racines sortent de l'emprise")
            self.assertLessEqual(r.max(), 7.2)                         # les auvents et l'os, bien au-dessus des têtes
            self.entre(p[:, 2].max(), 46, 52)
        self.assertEqual(r[(p[:, 2] < 2.3) & (r > 6.5)].size, 0)

    def test_la_salle_tient_dans_sa_place(self):
        for d in (1, 2, 3):
            p = sommets(piece("Salle_Copies", d))
            self.assertLessEqual(np.hypot(p[:, 0], p[:, 1]).max(), 10.0)
            self.entre(p[:, 2].max(), 21, 22.02)
            dome = p[np.hypot(p[:, 0], p[:, 1] - 2.6) > 3.2]           # sans la lanterne ni ses oreilles
            self.entre(dome[:, 2].max(), 16, 18.0)

    def test_matieres(self):
        """Huit au plus de près, quatre de loin : chacune est un appel de dessin."""
        for nom in M.CATALOGUE:
            for d, n in ((1, 8), (2, 4), (3, 4)):
                self.assertLessEqual(len(piece(nom[11:], d).noms), n, f"{nom}, niveau {d}")

    def test_les_assises_sont_couchees(self):
        """La maçonnerie se lit à l'endroit : sur un mur, c'est V qui monte, et non U. Une boîte plus haute que large la couchait sur le côté."""
        for nom in ("Tour_Heure", "Salle_Copies", "Porte_Greffe", *MURS, "Mur_Terrasse_Angle", "Grand_Escalier", "Rampe"):
            f = piece(nom)
            p, uv = (np.concatenate([l[k][:, [0, i, i + 1]] for l in f.lots if f.noms[l[4]] == "calcaire_taille" for i in range(1, l[k].shape[1] - 1)]) for k in (0, 2))
            a, b = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
            n = np.cross(a, b)
            aire = np.linalg.norm(n, axis=1)
            mur = (aire > 1e-6) & (np.abs(n[:, 2]) < 0.35 * aire)
            aa, ab, bb, aire = (a * a).sum(1)[mur], (a * b).sum(1)[mur], (b * b).sum(1)[mur], aire[mur]
            det = aa * bb - ab * ab
            x, y = (bb * a[mur, 2] - ab * b[mur, 2]) / det, (aa * b[mur, 2] - ab * a[mur, 2]) / det
            u, v = np.abs(x[:, None] * (uv[mur, 1] - uv[mur, 0]) + y[:, None] * (uv[mur, 2] - uv[mur, 0])).T
            with self.subTest(nom):
                self.assertGreater(aire.sum(), 10)
                self.assertLess(aire[u > 1.2 * v].sum() / aire.sum(), 0.04)

    # ---------------------------------------------------------------------------------------- la terrasse
    def test_les_modules_ont_le_meme_gabarit(self):
        for nom in MURS:
            for d in range(4):
                p = sommets(piece(nom, d))
                self.assertAlmostEqual(p[:, 0].min(), -4.0, delta=0.005, msg=f"{nom} {d}")
                self.entre(p[:, 0].max(), 3.995, 4.15, f"{nom} {d}")   # un bout de racine ou de lierre entre dans le contrefort voisin, pas plus
                self.assertAlmostEqual(p[:, 1].max(), 1.6, delta=0.005)
                self.assertGreaterEqual(p[:, 1].min(), -0.80, f"{nom} {d}")
                self.assertGreaterEqual(p[:, 2].min(), -0.005)
                # La main courante, d'un bout à l'autre, à la même hauteur dans les trois modules.
                s = Sonde(triangles(piece(nom, d)), 2)
                for x in (-2.0, 0.0, 3.9):
                    self.assertAlmostEqual(s.touches(x, 0.0)[-1], 13.0, delta=0.03, msg=f"{nom} {d} x={x}")

    def test_les_lits_du_titan_filent_d_un_module_a_l_autre(self):
        for a, b in zip(T._lignes(-4.0), T._lignes(4.0)):
            self.assertAlmostEqual(float(a), float(b), places=9)

    def test_aucun_jour_entre_deux_modules(self):
        """Bout à bout, dans n'importe quel ordre : un regard droit rencontre toujours la pierre, du sol aux dalles de la terrasse."""
        z = np.linspace(0.02, 11.94, 60)
        for d in range(4):
            s = {nom: Sonde(triangles(piece(nom, d)), 1) for nom in MURS}
            for x in (3.985, 3.9995, 4.0005, 4.015):
                premier = lambda y: y[0] if len(y) else np.inf
                droite = {nom: np.array([premier(s[nom].touches(x, q)) for q in z]) for nom in MURS}
                gauche = {nom: np.array([premier(s[nom].touches(x - 8.0, q)) for q in z]) for nom in MURS}
                for g in MURS:
                    for h in MURS:
                        jour = z[np.minimum(droite[g], gauche[h]) > 0.6]
                        self.assertEqual(len(jour), 0, f"{g} puis {h}, niveau {d} : on voit le jour en x={x}, z={jour[:4].round(2)}")

    def test_aucune_fente_dans_un_module(self):
        """D'un bord à l'autre, aux quatre niveaux : ni jour entre le contrefort et le champ, ni pierre oubliée, ni niche décousue."""
        for d in range(4):
            for nom in MURS:
                self.assertEqual(jours(triangles(piece(nom, d)), -90, lambda x, z: z < 11.9, ech=80, mini=2), [], f"{nom}, niveau {d}")

    def test_la_niche_est_fermee(self):
        """La coquille et le tambour de la fontaine se rejoignent sans jour, à l'œil d'un joueur, et la bouche a un fond."""
        a = np.linspace(0.02, math.pi - 0.02, 61)
        joint = np.concatenate([np.column_stack([T.FX + T.FR * np.cos(a), 0.86 * np.sin(a), 0 * a + T.FN + z]) for z in (-0.03, 0.0, 0.02, 0.04, 0.07)])
        x, z = np.meshgrid(np.linspace(-0.5, 0.5, 21), np.linspace(-0.12, 0.12, 9))
        bouche = np.column_stack([T.FX + x.ravel(), np.full(x.size, 0.80), 3.05 + z.ravel()])
        for d in (0, 1):
            t = triangles(piece("Mur_Terrasse_B", d))
            for x in (-0.9, 0.62, 2.1):
                self.assertEqual(perdus(t, (x, -2.6, 1.7), np.concatenate([joint, bouche])), 0, f"niveau {d}, œil en x = {x}")

    def test_le_pilier_ferme_le_bout_du_mur(self):
        """Posé comme le dit la note du catalogue, il ne laisse pas de jour contre la tranche."""
        for d in range(4):
            p = triangles(piece("Mur_Terrasse_Angle", d)) + (4.75, 0.55, 0)
            for nom in MURS:
                for azimut in (-90, -70):
                    self.assertEqual(jours(np.concatenate([triangles(piece(nom, d)), p]), azimut, lambda x, z: z < 11.9, ech=60, mini=3), [], f"{nom}, niveau {d}, vu de {azimut}°")

    def test_le_dessus_du_mur_porte(self):
        for nom in MURS:
            p = np.array([(x, y, z) for x in np.linspace(-3.95, 3.95, 9) for y in (0.1, 0.8, 1.55) for z in (0.5, 6.0, 11.95)])
            self.assertTrue(heurte(piece(nom, 0).volumes, p).all(), nom)
            self.assertFalse(heurte(piece(nom, 0).volumes, p[p[:, 1] > 0.7] * (1, 1, 0) + (0, 0, 12.05)).any(), nom)

    # ---------------------------------------------------------------------------------------- l'escalier
    def test_les_marches(self):
        self.assertEqual(len(E.Y), E.N)
        self.assertAlmostEqual(E.PAS * E.N, 12.0)
        self.assertLess(E.PAS, 0.18)
        self.assertAlmostEqual(E.Y[-1], 28.0)                                          # la dernière contremarche porte la terrasse
        girons = np.diff(E.Y)
        self.assertEqual(int(np.sum(np.abs(girons - 0.40) < 1e-9)), E.N - 3)
        self.assertEqual(int(np.sum(np.abs(girons - 0.60) < 1e-9)), 2)                 # deux paliers, à peine marqués
        droite = E.PAS + (12.0 - E.PAS) * E.Y / E.Y[-1]
        self.assertLess(np.abs(E.Z - droite).max(), 0.075)

    def test_l_escalier_se_gravit_comme_une_pente(self):
        """La rampe de collision suit le nez des marches : jamais dessous de plus d'un doigt, jamais plus haut qu'une marche."""
        tous = volumes("Grand_Escalier")
        s = Sonde(triangles(piece("Grand_Escalier", 1)), 2)
        pente = max(tous, key=lambda v: np.ptp(np.asarray(v)[:, 0]))
        v = np.asarray(pente)
        self.assertEqual(len(tous), 3)                                                 # une rampe convexe, deux murs
        haut = plans(pente)
        haut = haut[np.argmax(haut[:, 2])]
        for x in (-5.6, -3.1, 1.4, 4.7):
            for y in np.arange(0.03, 27.98, 0.11):
                z = s.touches(x, y)
                z = z[z < 12.0 * y / 28 + 0.9].max()
                self.entre(-(haut[0] * x + haut[1] * y + haut[3]) / haut[2] - z, -0.085, 0.235, f"x={x}, y={y:.2f}")
        self.assertAlmostEqual(math.degrees(math.atan2(-haut[1], haut[2])), math.degrees(math.atan2(12, 28)), delta=0.6)
        self.assertGreater(np.ptp(v[:, 0]), 13.0)
        for w in tous:
            if w is not pente:
                self.assertGreaterEqual(np.abs(np.asarray(w)[:, 0]).min(), 6.55)

    def test_l_escalier_touche_la_terrasse(self):
        s = Sonde(triangles(piece("Grand_Escalier", 1)), 2)
        for x in (-5.0, 3.0):
            self.assertAlmostEqual(s.touches(x, 28.02)[-1], 12.0, delta=0.04)

    # ---------------------------------------------------------------------------------------- la rampe
    def test_la_rampe_est_reguliere(self):
        for d in (1, 2, 3):
            s = Sonde(triangles(piece("Rampe", d)), 2)
            for x in (-2.5, -1.6, -0.3, 1.1, 2.4):
                for y in np.linspace(0.05, 31.95, 60):
                    z = s.touches(x, y)
                    self.assertAlmostEqual(z[z < 12 * y / 32 + 0.5].max(), 12 * y / 32, delta=0.05, msg=f"niveau {d}, x={x}, y={y:.1f}")
        p = np.array([(x, y, 12 * y / 32) for x in (-2.7, 0, 2.7) for y in np.linspace(0.2, 31.8, 40)])
        self.assertEqual(len(volumes("Rampe")), 3)
        self.assertTrue(heurte(volumes("Rampe"), p - (0, 0, 0.02)).all())
        self.assertFalse(heurte(volumes("Rampe"), p + (0, 0, 0.02)).any())

    def test_une_caravane_passe_sur_la_rampe(self):
        """Cinq mètres vingt entre les chasse-roues, et rien au-dessus."""
        t = triangles(piece("Rampe", 1)).copy()
        t[..., 2] -= t[..., 1] * 12 / 32
        reste = dedans(t, (-2.6, 0.0, 0.08), (2.6, 32.0, 6.0))
        self.assertEqual(len(reste), 0, reste[:4].round(2).tolist())

    # ---------------------------------------------------------------------------------------- la tour
    def test_prises_de_la_tour(self):
        attendu = {"Aiguilles_1": (0, -1), "Aiguilles_2": (0, 1), "Aiguilles_3": (1, 0), "Aiguilles_4": (-1, 0)}
        p = piece("Tour_Heure").prises
        for nom, sens in attendu.items():
            x, y, z = p[nom]
            self.assertGreater(x * sens[0] + y * sens[1], 3.5, nom)
            self.assertAlmostEqual(x * sens[1] - y * sens[0], 0.0, delta=0.01)
            self.entre(z, 29, 31.5)
        for nom in ("Cloche", "Anneaux", "Balancier"):
            self.assertIn(nom, p)
        self.assertLess(p["Balancier"][2], p["Cloche"][2])
        self.assertLess(p["Cloche"][2], p["Anneaux"][2])
        self.entre(p["Lumiere_Porche"][2], 4.2, 4.9)               # sous la voûte, au-dessus des poids de l'horloge

    def test_les_aiguilles(self):
        """Pivot au centre du cadran, pointe en haut ; elles tournent sans rien toucher du cadran."""
        long = {}
        for nom in ("Heures", "Minutes"):
            p = sommets(piece("Tour_Aiguille_" + nom, 0))
            long[nom] = p[:, 2].max()
            self.assertGreater(p[:, 2].max(), 2.5 * -p[:, 2].min())                    # la pointe est du côté +Z
            self.assertLess(np.abs(p[np.argmax(p[:, 2]), 0]), 0.02)
            self.assertLess(np.hypot(p[:, 0], p[:, 2]).max(), 2.47)                    # le cercle de laiton
        self.assertLess(long["Heures"], long["Minutes"])
        petite, grande = (sommets(piece("Tour_Aiguille_" + n, 0)) for n in ("Heures", "Minutes"))
        bras = lambda p: p[np.hypot(p[:, 0], p[:, 2]) > 0.30]
        self.assertGreater(bras(petite)[:, 1].min() - bras(grande)[:, 1].max(), 0.005) # la grande passe devant la petite
        cadran = triangles(piece("Tour_Heure", 1))
        y = piece("Tour_Heure", 1).prises["Aiguilles_1"][1]
        reste = [q for q in dedans(cadran, (-1.7, y + petite[:, 1].min(), 30.3 - 1.7), (1.7, y + bras(petite)[:, 1].max(), 30.3 + 1.7)) if math.hypot(q[0], q[2] - 30.3) > 0.4]
        self.assertEqual(len(reste), 0, np.round(reste[:4], 2).tolist())

    def test_on_passe_sous_la_tour(self):
        """Les quatre arches : deux rues qui se croisent sous le Titan, libres pour l'œil et pour le pas."""
        f = piece("Tour_Heure", 1)
        for k in range(2):
            t = triangles(f)
            t = t if k == 0 else t[..., [1, 0, 2]] * (-1, 1, 1)
            for y0, y1 in ((-6.4, -2.2), (2.2, 6.4)):                                  # au milieu pendent les poids de l'horloge
                reste = dedans(t, (-1.05, y0, 0.35), (1.05, y1, 2.35))
                self.assertEqual(len(reste), 0, f"arche {k} : {reste[:4].round(2).tolist()}")

    def test_ce_qui_bouge_s_enleve(self):
        """Le moteur anime la cloche, le balancier et les anneaux : la tour doit pouvoir s'en passer."""
        f, g = piece("Tour_Heure", 1), H.tour_heure(1, mobiles=False)
        self.assertLess(g.triangles(), f.triangles() - 300)
        for nom in ("Cloche", "Anneaux", "Balancier"):
            np.testing.assert_allclose(g.prises[nom], f.prises[nom], atol=1e-9)

    # ---------------------------------------------------------------------------------------- la salle
    def test_prises_de_la_salle(self):
        p = piece("Salle_Copies").prises
        for nom in ("Porte", "Lumiere_Lanterne", "Girouette"):
            self.assertIn(nom, p)
        self.assertLess(p["Porte"][1], -7)

    # ---------------------------------------------------------------------------------------- la porte du Greffe
    def test_les_huit_trous(self):
        """À hauteur de bouche, quatre de chaque côté ; le deuxième est rebouché au plâtre, et lui seul."""
        f = piece("Porte_Greffe", 1)
        x = [f.prises[f"Trou_{k}"][0] for k in range(1, 9)]
        self.assertEqual(x, sorted(x))
        self.assertEqual(sum(q < -2.4 for q in x), 4)
        self.assertEqual(sum(q > 2.4 for q in x), 4)
        s = Sonde(triangles(f), 1)
        for k in range(1, 9):
            a, _, z = f.prises[f"Trou_{k}"]
            self.entre(z - G.SOL, 1.35, 1.65)
            creux = s.touches(a, z)[0] - G.MUR
            if k == 2:
                self.assertLess(creux, 0.10, "le trou d'Halmyre doit rester bouché")
            else:
                self.assertGreater(creux, 0.25, f"le trou {k} n'est pas creux")
        platre = sommets(f, ("crepi",))
        platre = platre[platre[:, 2] < 4]                                              # plus haut, c'est le même pétale muet de la rosace
        self.assertGreater(len(platre), 0)
        self.assertLess(np.abs(platre[:, 0] - x[1]).max(), 0.45)

    def test_prises_de_la_porte(self):
        p = piece("Porte_Greffe").prises
        for nom in ("Porte", "Feu_1", "Feu_2", "Lumiere_Rosace"):
            self.assertIn(nom, p)
        self.assertLess(p["Feu_1"][0], -2.4)
        self.assertGreater(p["Feu_2"][0], 2.4)

    def test_les_battants_font_sept_metres(self):
        self.assertAlmostEqual(G.H, 7.0)
        s = Sonde(triangles(piece("Porte_Greffe", 1)), 1)
        for z in (1.0, 3.0, 5.0, G.SOL + 6.3):
            self.assertGreater(s.touches(0.05, z)[0], 0.3, f"quelque chose bouche la porte à z={z}")

    def test_le_dos_est_plat(self):
        """Il s'adosse à la nuque : au bout des quatre mètres, un plan, rien qui dépasse."""
        p = sommets(piece("Porte_Greffe", 1))
        self.assertAlmostEqual(p[:, 1].max(), 4.0, delta=0.005)

    # ---------------------------------------------------------------------------------------- l'arche-sœur
    def test_sept_lettres_toutes_differentes(self):
        self.assertEqual(len(A.LETTRES), 7)
        def nuage(lettre):
            traits, points = lettre
            q = [np.asarray(points, float).reshape(-1, 2)]
            for t in traits:
                t = np.asarray(t, float)
                n = np.linspace(0, len(t) - 1, 40)
                q.append(np.column_stack([np.interp(n, np.arange(len(t)), t[:, i]) for i in (0, 1)]))
            return np.concatenate(q)
        n = [nuage(l) for l in A.LETTRES]
        for i in range(7):
            self.assertLess(np.abs(n[i]).max(), 0.62)
            for j in range(i):
                e = np.linalg.norm(n[i][:, None] - n[j][None], axis=2)
                self.assertGreater(max(e.min(1).max(), e.min(0).max()), 0.12, f"les lettres {i + 1} et {j + 1} se confondent")

    def test_on_passe_sous_l_arche(self):
        f = piece("Arche_Soeur", 0)
        reste = dedans(triangles(f), (-0.85, -1.5, 0.55), (3.0, 1.5, 2.4))             # plus bas : le seuil, les herbes, les cailloux des voyageurs
        self.assertEqual(len(reste), 0, reste[:4].round(2).tolist())
        p = np.array([(x, y, z) for x in np.linspace(-0.85, 3.0, 9) for y in np.linspace(-1.5, 1.5, 7) for z in (0.15, 1.0, 2.0, 2.4)])
        self.assertFalse(heurte(f.volumes, p).any())
        v = f.prises["Voile"]
        self.entre(v[0], -0.85, 3.0)
        self.entre(v[2], 1.5, 2.4)
        self.assertAlmostEqual(v[1], 0.0)

    def test_la_moitie_manque(self):
        """Une demi-arche : elle ne touche le sol que d'un côté, et finit au plus haut."""
        p = sommets(piece("Arche_Soeur", 1))
        self.assertAlmostEqual(np.ptp(p[:, 0]), 7.8, delta=0.12)
        self.assertAlmostEqual(p[:, 2].max(), 6.4, delta=0.06)
        self.assertEqual(int(((p[:, 0] > 2.0) & (p[:, 2] > 0.9) & (p[:, 2] < 3.5)).sum()), 0)
        self.assertGreater(p[p[:, 2] > 6.0][:, 0].max(), 3.0)

    # ---------------------------------------------------------------------------------------- la matière est cousue
    def test_aucun_jour_au_travers(self):
        """De loin les pièces perdent leurs détails, pas leur corps : aucune fente dans le fût, le tambour, le dôme, le flanc des rampes.
        Une fente de dix centimètres scintille à trois cents mètres, surtout la nuit."""
        cas = (("Tour_Heure", (1, 2, 3), (0, 45, 90), lambda x, z: 9 < z < 16 and abs(x) < 2.6),
               ("Tour_Heure", (1, 2, 3), (0, 45), lambda x, z: 27 < z < 34 and abs(x) < 4.2),
               ("Salle_Copies", (1, 2, 3), (0, 75), lambda x, z: 0 < z < 17 and abs(x) < 6),
               ("Rampe", (1, 2, 3), (0, 180), lambda x, z: z > 0.05),
               ("Mur_Terrasse_Angle", (0, 1, 2, 3), (-90, -45, 20), lambda x, z: 0 < z < 11.9 and abs(x) < 0.7))
        for nom, niveaux, azimuts, garde in cas:
            for d in niveaux:
                for a in azimuts:
                    self.assertEqual(jours(triangles(piece(nom, d)), a, garde)[:5], [], f"{nom}, niveau {d}, vu de {a}°")

    # ---------------------------------------------------------------------------------------- les collisions
    def test_le_catalogue_passe_le_controle(self):
        for nom, x in M.CATALOGUE.items():
            with self.subTest(nom[11:]):
                actif.controler(nom, replace(x, construire=lambda d, n=nom[11:]: piece(n, d)))

    def test_rien_ne_fige_l_exportation(self):
        """Une face qui passe deux fois par le même sommet soudé, et Blender tourne sans fin en posant les normales."""
        for nom, x in M.CATALOGUE.items():
            for d in x.lods:
                with self.subTest(nom[11:], niveau=d):
                    _, tailles, coins, normales, _, _, _ = piece(nom[11:], d).tableaux()
                    face = np.repeat(np.arange(len(tailles)), tailles)
                    self.assertEqual(len(np.unique(np.stack([face, coins], 1), axis=0)), len(coins), "un sommet deux fois dans la même face")
                    self.assertGreater(np.linalg.norm(normales, axis=1).min(), 0.5, "une normale nulle")

    def test_on_ne_marche_pas_sur_la_mousse(self):
        """Dans la matière, la mousse commence à couvrir une dalle vers 0,15 : là où l'on passe, on reste en dessous."""
        for nom, ou in (("Grand_Escalier", lambda p: (np.abs(p[:, 0]) > 1.4) & (np.abs(p[:, 0]) < 5.4)), ("Rampe", lambda p: np.abs(p[:, 0]) < 2.0),
                        ("Porte_Greffe", lambda p: (np.abs(p[:, 0]) < 5.0) & (p[:, 2] < 0.6) & (p[:, 1] < 0)), ("Salle_Copies", lambda p: (np.abs(p[:, 0]) < 2.6) & (p[:, 1] < -8.2) & (p[:, 2] < 1.1)),
                        ("Tour_Heure", lambda p: p[:, 2] < 0.3)):
            f = piece(nom, 0)
            p, n, c = (np.concatenate([l[k].reshape(-1, l[k].shape[-1]) for l in f.lots]) for k in (0, 1, 3))
            sol = ou(p) & (n[:, 2] > 0.86)
            with self.subTest(nom):
                self.assertGreater(sol.sum(), 20)
                self.assertLess(float(c[sol, 3].max()), 0.15)

    def test_collisions_bien_formees(self):
        """Des volumes convexes, pleins, et qui restent dans la pièce."""
        pieces = [(nom, piece(nom, 0).volumes, piece(nom, 0)) for nom in (*MURS, "Mur_Terrasse_Angle", "Arche_Soeur")]
        for nom, tous, f in pieces + [(nom, volumes(nom), piece(nom)) for nom in ("Rampe", "Grand_Escalier")]:
            p = sommets(f)
            self.assertGreater(len(tous), 0, nom)
            for v in tous:
                v = np.asarray(v, float)
                self.assertGreater(min(np.ptp(v, 0)), 0.05, nom)
                plans(v)
                self.assertTrue((v >= p.min(0) - 0.35).all() and (v <= p.max(0) + 0.35).all(), nom)


if __name__ == "__main__":
    unittest.main()
