"""Sur le vrai quai, rien ne passe à travers rien : ni un corps, ni une corde, ni une caméra. Et ce que la toile et le Titan font tient debout.

    python -m unittest tests.scenes.test_lieu

La carte des solides vient des modèles du quai (design/scenes/quai_releve.json). Les corps, eux, n'entrent pas dans le dépôt :
ici chacun est une colonne de 24 cm de rayon, du genou à l'épaule.
"""
import json
from pathlib import Path
import sys
import unittest

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools" / "scenes"))
import arrivee  # noqa: E402
from cameras import Cadreur  # noqa: E402
from lieu import Lieu  # noqa: E402
import pas  # noqa: E402
from titan import Titan  # noqa: E402
import voile  # noqa: E402

FICHE = json.loads((RACINE / "design" / "scenes" / "arrivee_voile.json").read_text("utf-8"))
HAUT = np.array([0, 0, 1.])


class Tige:
    """Un corps réduit à ce qu'une caméra vise : une tête au-dessus des pieds, deux mains là où le geste les veut."""

    def __init__(self, nom):
        self.nom = nom

    def jouer(self, p):
        tete = np.asarray(p["ici"], float) + HAUT * (p["siege"] + .78 if p.get("siege") else 1.58)
        mains = {f"hand_{b}": np.asarray(p[c]["p"] if isinstance(p.get(c), dict) else tete - HAUT * .5, float) for b, c in (("r", "d"), ("l", "g"))}
        return None, {"head": tete, **mains}, {}


class Carte(unittest.TestCase):
    def test_les_reperes_connus(self):
        """Ce que l'on a mesuré à la main dans le niveau se retrouve dans la carte, et les passages restent libres."""
        L = Lieu()
        pleins = {"le grand mât": (-163, 6, 1.5), "le treuil de l'est": (-129, 11.5, .6), "un poteau de la rambarde": (-130.7, 16.48, .9), "le tronc du chêne": (-120, 4.6, 1.5)}
        libres = {"la promenade": (-140, 15, 1.), "devant la file": (-136, 2, 1.), "au large": (-140, 30, 1.)}
        for nom, p in pleins.items():
            self.assertTrue(L.touche(p, .25)[0], nom)
        for nom, p in libres.items():
            self.assertFalse(L.touche(p, .25, True)[0], nom)
        self.assertEqual((float(L.sol(5.)), round(float(L.sol(-3.)), 3)), (0., .036))
        self.assertAlmostEqual(L.rambarde, 16.48, 2)
        self.assertAlmostEqual(L.dessus, 1.124, 2)


class Quai(unittest.TestCase):
    """Les trois voies : le joueur suit l'un des trois guides, et toute la file change de place avec lui."""

    def voie(self, suivi):
        sc = arrivee.Scene(FICHE, suivi)
        L, ts = sc.lieu, np.arange(0, FICHE["duree"], .5)
        ici = {}
        for nom, (_, jeu, fin) in sc.roles.items():
            x = np.full((len(ts), 3), np.nan)
            k = np.array([i for i, t in enumerate(ts) if not fin or t < fin])
            x[k] = [jeu(ts[i])[0]["ici"] for i in k]
            ici[nom] = x
            if nom == "Vadrille":                                  # lui seul grimpe sur la rambarde, et c'est écrit
                k = k[ts[k] < 53]
            h = .62 if nom.startswith("enfant") else 1.
            for z in (.35, .7, 1.05, 1.4):
                p = x[k] + HAUT * z * h
                for i in np.flatnonzero(L.touche(p, .24, True)):
                    self.fail(f"{suivi} : {nom} est dans {L.quoi(p[i], .4)} à {ts[k][i]:.1f} s, en {p[i].round(2)}")
        noms = [n for n in ici if n != "petite"]
        x = np.stack([ici[n][:, :2] for n in noms], 1)
        for i, a in enumerate(noms):
            d = np.linalg.norm(x[:, i + 1:] - x[:, i:i + 1], axis=-1)
            for k, b in zip(*np.nonzero(d < .30)):
                self.assertEqual({a, noms[i + 1 + b]}, {"héros", "Vadrille"}, f"{suivi} : à {ts[k]:.1f} s, {d[k, b]:.2f} m")
        for nom, c in sc.cordes.items():
            p = np.array([c.a_(s) for s in np.arange(0, c.long - .25, .05)])
            i = np.flatnonzero(L.plein(p))
            self.assertFalse(len(i), f"{suivi} : la corde {nom} entre dans {L.quoi(p[i[0]]) if len(i) else ''}")
        return sc

    def cadres(self, sc):
        """Aucune caméra dans un tronc ou une treille, et rien entre elle et ce qu'elle regarde."""
        cad = Cadreur(sc, Tige)
        for p in FICHE["plans"]:
            for t in np.linspace(p["de"], p["a"] - .05, 7):
                oeil, vise, champ = cad(t, p)
                self.assertTrue(20 <= champ <= 75, p["id"])
                self.assertFalse(sc.lieu.touche(oeil, .10)[0] or sc.lieu.plein(oeil, True)[0], f"{sc.suivi} : la caméra {p['id']} est dans {sc.lieu.quoi(oeil, .4)} à {t:.1f} s")
                if p.get("tient_a") != "mer":
                    libre = sc.lieu.segments(oeil, vise)[0]
                    self.assertGreater(libre, .8, f"{sc.suivi} : {p['id']} regarde {sc.lieu.quoi(oeil + (vise - oeil) * libre)} à {t:.1f} s")

    def test_toumandre(self):
        self.cadres(self.voie("kwang"))

    def test_voltebrise(self):
        self.cadres(self.voie("yin"))

    def test_arpemonde(self):
        self.cadres(self.voie("voyageur"))


class Toile(unittest.TestCase):
    def test_la_vergue_monte_sans_rien_toucher(self):
        """Tant qu'elle n'est pas arrivée à son mât, la vergue reste loin de tout ce qui est plein sur le quai."""
        L, v, sol = Lieu(), FICHE["voile"], FICHE["sol"]
        for t in np.arange(8, 27.6, .2):
            g, p = (np.array(voile.cle(v["coins"][c], t)) for c in ("gorge", "pic"))
            q = (g + (p - g) * np.linspace(0, 1, 60)[:, None]) * [1, -1, 1] - [0, 0, sol]
            self.assertFalse(L.touche(q, .15).any(), f"à {t:.1f} s")

    def test_une_lanterne_s_ouvre_une_fois_et_reste_ouverte(self):
        """Une toile d'essai, droite, dont les rangs se libèrent l'un après l'autre : chaque lanterne attend, tombe, s'ouvre, et ne se referme pas."""
        n, nv, nu, dt = 240, 9, 9, 1 / 30
        y, z = np.meshgrid(np.linspace(-10, -6, nu), np.linspace(90, 84, nv))
        x = np.broadcast_to(np.stack([np.full_like(y, -160.), y, z], -1), (n, nv, nu, 3)).copy()
        places = [(j, i) for j in (2, 4, 6) for i in (2, 4, 6)]
        quand = {2: 30, 4: 75, 6: 120}                             # en images
        libres = np.zeros((n, nv, nu), bool)
        for j, k in quand.items():
            libres[k:, j] = True
        acc, lan, ouverte = voile.lanternes(x, places, dt, 5., 0, libres)
        for k, (j, _) in enumerate(places):
            o, debut = ouverte[:, k], quand[j]
            self.assertTrue(np.allclose(o[:debut], voile.PLATE), "pliée tant que son pli est serré")
            self.assertTrue((o[debut + 12:] > .8).all() and abs(o[-1] - 1) < .01, "ouverte en moins d'une demi-seconde, pour de bon")
            self.assertEqual(np.count_nonzero((o[1:] >= .5) != (o[:-1] >= .5)), 1)
        devant = (lan - x[:, [j for j, _ in places], [i for _, i in places]])[..., 0]
        self.assertGreater(devant[-1].min(), .14, "elle pend devant la toile")
        self.assertGreater(devant.min(), -.001, "elle ne passe jamais derrière")
        corde = np.linalg.norm(lan - acc, axis=-1)
        self.assertLess(np.abs(corde - voile.FILET * ouverte).max(), 1e-6)

    def test_l_ecoute_passe_par_dessus_la_rambarde(self):
        """La corde de Voltebrise traîne sur les planches, franchit la lisse par le dessus, et ne bondit jamais."""
        ips, t = 30, np.arange(0, 7, 1 / 30)
        coin = np.stack([np.interp(t, [0, 2, 6], q) for q in ([-159.9, -159.9, -157.5], [-24.1, -24.1, -22.5], [80., 80., 85.9])], 1)
        x = voile.trainer(FICHE, coin, ips).astype(float)
        self.assertLess(np.abs(x[:, -1] - coin).max(), 1e-3)
        sur = (x[..., 1] > -17.45) & (x[..., 1] < 0)
        sur[:, 0] = False                                          # le premier brin sort de sa poulie
        self.assertGreater((x[..., 2] - FICHE["sol"])[sur].min(), -.002)
        a, b = x[:, :-1], x[:, 1:]
        g = (-16.48 - a[..., 1]) / np.where(b[..., 1] == a[..., 1], 1, b[..., 1] - a[..., 1])
        z = (a[..., 2] + (b[..., 2] - a[..., 2]) * g)[(g > 0) & (g < 1)]
        self.assertTrue(len(z) >= len(x) and z.min() > 79.142, "toujours par-dessus la lisse")
        self.assertLess(np.linalg.norm(np.diff(x, axis=0), axis=-1).max() * ips, 12.5)


class Geant(unittest.TestCase):
    def setUp(self):
        self.o = Titan(FICHE, pas.Marche(FICHE["arret"]))
        self.t = np.arange(30, 120, 1 / 30)

    def test_l_oeil_s_ouvre_une_fois_en_deux_temps(self):
        u = np.array([self.o.ouvert(t) for t in self.t])
        a, b = FICHE["titan"]["paupiere"]["reveil"]
        self.assertTrue((u[self.t < a] == 0).all())
        self.assertTrue(np.allclose(u[self.t > b + 1], 1))
        self.assertGreater(np.diff(u).min(), -.02, "il hésite, il ne se referme pas")
        milieu = (u > .45) & (u < .55)
        self.assertGreater(milieu.sum() / 30, .2, "un arrêt à mi-course")
        self.assertTrue(np.allclose(self.o.paupiere(119.), np.eye(3)))
        p = np.array([1., 2, 3])
        self.assertAlmostEqual(np.linalg.norm(self.o.paupiere(20.) @ p), np.linalg.norm(p), 9)

    def test_la_tete_suit_le_pas_d_un_bloc_puis_s_arrete(self):
        q = np.array([self.o.pose(t)[0] @ (self.o.oeil - self.o.pivot) + self.o.pivot + self.o.pose(t)[1] for t in self.t])
        for t in (33., 47., 81., 119.):
            R, _ = self.o.pose(t)
            self.assertTrue(np.allclose(R @ R.T, np.eye(3)) and np.linalg.det(R) > 0)
        d = np.linalg.norm(np.diff(q, axis=0), axis=1) * 30
        self.assertLess(d.max(), 14., "une masse pareille ne file pas")
        self.assertGreater(np.ptp(q[self.t < 72][:, 2]), 5., "elle descend avec le pied, et remonte")
        self.assertLess(d[self.t[1:] > FICHE["arret"] + 4.1].max(), 1e-9, "après l'arrêt, plus rien")


if __name__ == "__main__":
    unittest.main()
