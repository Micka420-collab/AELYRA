"""Maison Sauge 07 : chaque pièce tient debout, et la maison meublée se visite. Sans Blender ni Unreal."""
import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ICI))
import controle
import corps
import maison
import peint
import plan
import traces
from formes import bloc, console, planche, tube
from toile import Toile

FICHES = json.loads((ICI / "matieres.json").read_text("utf-8"))
TABLE = FICHES["matieres"]
NOMS = list(dict.fromkeys([n for l in (*maison.FIXES.values(), *maison.ETAGE.values()) for n in l] + [p[0] for p in maison.POSES] + maison.EN_PLUS))


def empreinte(t):
    P, F, T, m, C, _ = t.tout()
    h = hashlib.sha256()
    for a in (P.round(6), F, T.round(5), C.round(5)):
        h.update(a.tobytes())
    h.update("|".join(m).encode())
    return h.hexdigest()


class Pieces(unittest.TestCase):
    def test_chaque_piece(self):
        """Des points finis, autant de matières connues que de faces, aucune face à l'envers, un poids tenu."""
        for nom in NOMS:
            with self.subTest(nom):
                t = maison.toile(nom)
                P, F, T, m, C, _ = t.tout()
                self.assertTrue(np.isfinite(P).all() and np.isfinite(T).all())
                self.assertEqual(len(m), len(F))
                self.assertLessEqual(set(m), set(TABLE))
                self.assertLess(F.max(), len(P))
                self.assertTrue((C >= 0).all() and (C <= 1).all())
                self.assertEqual(controle.retournes(t), [])
                self.assertLess(t.triangles, 200_000 if nom == "Ardoises" else 180_000)        # un toit posé ardoise par ardoise
                self.assertIn(maison.climat(nom), ("", "_Bati", "_Dehors", "_Pendu", "_Vent"))
                for c, s, *angles in t.creux:
                    self.assertGreater(min(s), 0)
                    self.assertTrue(np.isfinite([*c, *s, *angles]).all())

    def test_un_volume_retourne_se_voit(self):
        """Le contrôle lui-même : il laisse passer un volume et un pan de mur, et attrape les mêmes volumes cousus à l'envers."""
        for nom, geste in {"bloc": lambda t: bloc(t, (0, 0, 0), (.4, .3, .2), "Pierre"), "tube": lambda t: tube(t, [(0, 0, 0), (0, 0, 1)], .02, "Acier"),
                           "planche": lambda t: planche(t, (0, 0, 0), (1, 0, 0), .2, .03, "Chene", (0, 0, 1)),
                           "console": lambda t: console(t, (0, 0, 1), (0, -1, 0), .46, .62, .26)}.items():
            with self.subTest(nom):
                t = Toile("Essai", 1)
                geste(t)
                self.assertEqual(controle.retournes(t), [])
                for f in t.F:
                    f[:] = np.where(f[:, 3:] < 0, f[:, [0, 2, 1, 3]], f[:, [0, 3, 2, 1]])
                self.assertIn(0, controle.retournes(t))
        self.assertEqual(controle.retournes(corps.Murs()), [])

    def test_memes_graines_meme_piece(self):
        """Refaite de zéro, une pièce est la même au point près : le PC et la relecture parlent de la même maison."""
        for nom in ("Porte", "Assiette", "TabouretA" if "TabouretA" in NOMS else "Tabouret", "PotA", "Coussin"):
            self.assertEqual(empreinte(maison._module(nom)[1]()), empreinte(maison._module(nom)[1]()), nom)

    def test_miroir(self):
        a, b = maison._module("VoletMiroir")[1](), maison._module("VoletMiroir")[1]()
        P = a.tout()[0]
        b.miroir()
        np.testing.assert_allclose(b.tout()[0], P * (-1, 1, 1))
        self.assertEqual(controle.retournes(b), [])
        np.testing.assert_allclose(b.miroir().tout()[0], P)


    def test_aucun_bois_devant_une_ouverture(self):
        """Rives, consoles et aisseliers passent à côté des fenêtres : aucun bois du toit ne mord dans une baie, à trois centimètres près, ceux du dormant."""
        P, F, *_ = maison.toile("Rives").tout()
        centres = np.array([P[f[f >= 0]].mean(0) for f in F])
        larg, bas, haut = corps.FENESTRON
        for mur, c in corps.FENESTRONS:
            n, axe = np.array(mur.n), np.array(mur.u)
            dehors = centres @ n - np.array(mur.o) @ n
            long = centres @ axe - np.array(mur.o) @ axe
            devant = (abs(long - c) < larg / 2 - .03) & (centres[:, 2] > bas) & (centres[:, 2] < haut) & (dehors > 0) & (dehors < 1)
            self.assertEqual(int(devant.sum()), 0, (mur.n, c))

    def test_aucune_face_pincee(self):
        """Les pointes et les pôles perdent leurs faces sans surface avant l'export : le compte du kit est celui d'Unreal."""
        t = Toile("essai").pose([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 0)], [(0, 1, 2, 3), (0, 1, 2, 4), (0, 4, 1, 2), (0, 4, 1, 1)], np.zeros((4, 4, 2)) + np.arange(4)[None, :, None], "Lin")
        self.assertEqual(t.triangles, 8)
        t.epure()
        self.assertEqual(t.triangles, 4)
        self.assertEqual([sorted(f[f >= 0] % 4) for f in t.tout()[1]], [[0, 1, 2, 3], [0, 1, 2], [0, 1, 2]])
        self.assertEqual(len(t.M), 3)
        for nom in ("GirouetteAxe", "Bocaux", "Rosace"):
            t = maison._module(nom)[1]()
            avant, aire = t.triangles, controle.retournes(t)
            t.epure()
            P, F, *_ = t.tout()
            q = np.where(F >= 0, F, F[:, [2]])
            self.assertEqual(t.triangles, Toile("x").pose(P, F, np.zeros((len(F), 4, 2)), "Lin").epure().triangles)      # une seule passe suffit
            self.assertLessEqual(t.triangles, avant)
            self.assertEqual(controle.retournes(t), aire)

    def test_deux_faces_dos_a_dos(self):
        """Blender efface une face posée sur les mêmes points qu'une autre : chacune doit avoir les siens, sans que l'objet change."""
        q, uv = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], np.zeros((2, 4, 2))
        t = Toile("essai").pose(q, [(0, 1, 2, 3), (3, 2, 1, 0)], uv, "Lin").pose(q, [(0, 1, 2, -1), (0, 2, 3, -1)], uv, "Fer", use=.7).dos_a_dos()
        P, F, _, M, C, _ = t.tout()
        self.assertEqual(len({frozenset(f[f >= 0]) for f in F}), 4)
        self.assertEqual((len(P), list(M)), (12, ["Lin", "Lin", "Fer", "Fer"]))
        np.testing.assert_allclose(P[F[1]], np.array(q, float)[::-1]), np.testing.assert_allclose(P[F[3][:3]], np.array(q, float)[[0, 2, 3]])
        np.testing.assert_allclose(C[F[2][:3], 0], .7)
        for nom in ("Rosace", "Caisse"):
            t = maison._module(nom)[1]()
            avant, n = [np.concatenate(t.P)[f[f >= 0]].sum(0) for f in np.concatenate(t.F)], t.triangles
            t.dos_a_dos()
            F = np.concatenate(t.F)
            self.assertEqual((t.triangles, len(np.unique(np.sort(F, 1), axis=0))), (n, len(F)))
            np.testing.assert_allclose([np.concatenate(t.P)[f[f >= 0]].sum(0) for f in F], avant)


class TracesDeVie(unittest.TestCase):
    """Une trace ne change que l'usure : ni la matière, ni la lecture, ni la forme de ce qu'elle marque."""

    def setUp(self):
        self.t = Toile("Essai", 3)
        for i in range(3):
            planche(self.t, (-.6, i * .2, 0), (.6, i * .2, 0), .196, .04, "Chene", (0, 0, 1))
        self.neuf = self.t.triangles

    def surface(self):
        P, F, *_ = self.t.tout()
        q = np.where(F < 0, F[:, :1], F)
        return sum(np.linalg.norm(np.cross(P[q[:, a]] - P[q[:, 0]], P[q[:, b]] - P[q[:, 0]]), axis=1).sum() / 2 for a, b in ((1, 2), (2, 3)))

    def test_peindre_garde_la_forme(self):
        avant = self.surface()
        traces.peint(self.t, traces.boule((.1, .2, .02), .2), .05, use=.9, sale=.8, fond=.08, vers=(0, 0, 1))
        P, F, T, M, C, _ = self.t.tout()
        self.assertAlmostEqual(avant, self.surface(), places=6)
        self.assertEqual((len(F), len(F)), (len(M), len(T)))
        self.assertLess(F.max(), len(P))
        dedans = np.linalg.norm(P - (.1, .2, .02), axis=1) < .1
        self.assertGreater(C[dedans & (P[:, 2] > .015), 0].min(), .7)
        loin = np.linalg.norm(P - (.1, .2, .02), axis=1) > .25
        self.assertLess(C[loin, 1].max(), .2)
        self.assertEqual(controle.verifie(self.t), [])

    def test_un_trait_reprend_la_planche_dessous(self):
        traces.Peau(self.t).rond((.1, .1, .02), (0, 0, 1), .05)                     # à cheval sur un joint
        P, F, T, M, C, _ = self.t.tout()
        neufs = F[-(len(F) - sum(len(f) for f in self.t.F[:-1])):]
        self.assertGreater(len(neufs), 40)
        haut = P[neufs[neufs >= 0]][:, 2]
        self.assertTrue(((haut > .0194) & (haut < .0210)).all())                    # au ras de la peau : ni creux, ni en l'air
        self.assertEqual(set(M[-len(neufs):]), {"Chene"})
        # La lecture avance d'autant de mètres que la surface : le fil du bois n'est ni étiré ni tourné.
        q, l = P[neufs], T[-len(neufs):]
        bon = np.linalg.norm(q[:, 1] - q[:, 0], axis=1) > 1e-3
        self.assertTrue(np.allclose(np.linalg.norm(l[:, 1] - l[:, 0], axis=1)[bon], np.linalg.norm(q[:, 1] - q[:, 0], axis=1)[bon], rtol=.12))

    def test_hors_de_la_piece_rien(self):
        traces.Peau(self.t).entaille((3, 3, .02), (3.1, 3, .02), (0, 0, 1))
        self.assertEqual(self.t.triangles, self.neuf)


class UsureCommune(unittest.TestCase):
    def test_chaque_famille_a_son_grain(self):
        for nom, f in FICHES["vieux"].items():
            self.assertIn(f["menu"], FICHES["menus"], nom)
        for nom, f in TABLE.items():
            if f["genre"] in ("opaque", "etoffe", "feuille"):
                self.assertIn(f["vieux"], FICHES["vieux"], nom)
                self.assertTrue(f["jeu"] in FICHES["jeux"] or f["jeu"] in FICHES["peints"], nom)

    def test_le_grain_se_raccorde(self):
        """Une image qui se répète ne doit montrer aucune couture : le saut du bord vaut un pas ordinaire."""
        for nom in FICHES["menus"]:
            with self.subTest(nom):
                im = getattr(peint, nom)(256)
                self.assertEqual(im.shape, (256, 256, 3))
                self.assertTrue(np.isfinite(im).all() and im.min() >= 0 and im.max() <= 1)
                for axe in (0, 1):
                    pas = np.abs(np.diff(im, axis=axe)).mean((0, 1))
                    saut = np.abs(im.take(0, axe) - im.take(-1, axe)).mean(0)
                    self.assertTrue((saut < pas * 1.9 + .01).all(), (saut, pas))

    def test_une_recette_changee_refait_les_images(self):
        """Un dossier d'images gardé d'une ancienne version ne passe plus pour neuf."""
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(peint.a_jour(d))
            (Path(d) / "recette.txt").write_text(peint.recette(), "utf-8")
            self.assertTrue(peint.a_jour(d))
            (Path(d) / "recette.txt").write_text("0" * 64, "utf-8")
            self.assertFalse(peint.a_jour(d))

    def test_une_tache_suit_son_objet(self):
        """Après le choix du repère, aucune formule commune ne relit la position du monde : sinon la porte glisse sous ses taches."""
        texte = (ICI / "unreal_matieres.py").read_text("utf-8")
        commun = texte[texte.index('COMMUN = """'):texte.index("COULEUR = COMMUN")]
        self.assertIn("float3 W = lerp(P, L, Mobile);", commun)
        suite = commun[commun.index("float abri"):]
        self.assertEqual(re.findall(r"\bP\b", suite), [])


class Bibliotheque(unittest.TestCase):
    def test_les_livres_tiennent_dans_leur_rayon(self):
        """Rangés par une main et non par une règle : de travers, mais ni l'un dans l'autre, ni hors du rayon."""
        x0, y0 = next(p[1:3] for p in maison.POSES if p[0] == "Bibliotheque")
        rayons = {}
        for nom, x, y, z, lacet, _ in maison.POSES:
            if nom.startswith(("Livre", "PileLivres")) and abs(x - x0) < .3 and abs(y - y0) < 1.2 and z < 1.40:
                P = maison.toile(nom).tout()[0] @ maison.tourne((0, 0, 1), float(np.radians(lacet))).T
                ancre = min((v[0] for k, v in maison.toile("Bibliotheque").ancres.items() if k.startswith("rayon_")), key=lambda a: abs(y0 - a[0] - y) + 3 * abs(a[2] - z))
                rayons.setdefault(tuple(ancre), []).append((y + P[:, 1].min(), y + P[:, 1].max(), lacet))
        self.assertEqual(len(rayons), 9)
        self.assertGreater(sum(map(len, rayons.values())), 70)
        for ancre, livres in rayons.items():
            livres.sort()
            milieu = y0 - ancre[0]
            self.assertGreater(livres[0][0], milieu - .36), self.assertLess(livres[-1][1], milieu + .36)
            for a, b in zip(livres, livres[1:]):
                self.assertGreater(b[0] - a[1], -.008)
            self.assertGreater(len({l[2] for l in livres}), 1, "une rangée au cordeau ne vit pas")


class Plan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.liste = plan.boites()

    def test_on_va_partout(self):
        """Du ponton, un héros de 36 cm de rayon atteint le feu, la table, le lit, les livres, les trophées et l'étage."""
        va = plan.acces(self.liste)
        self.assertEqual([k for k, v in va.items() if not v], [])

    def test_une_visite_a_pied(self):
        """Le trajet que le héros refait dans Unreal existe de bout en bout : chaque but s'atteint depuis le précédent, l'étage compris."""
        visite = plan.parcours(self.liste)
        self.assertEqual([n for n, points in visite if not points], [])
        self.assertEqual(tuple(n for n, _ in visite), plan.VISITE)

    def test_aucun_meuble_dans_un_autre(self):
        self.assertEqual(plan.chocs(self.liste), [])

    def test_porte_fermee(self):
        """Fermée, la porte arrête vraiment le visiteur : personne n'entre par un jour entre deux boîtes."""
        va = plan.acces(plan.boites(ouverture=0))
        self.assertEqual([k for k, v in va.items() if v], [])

    def test_meubles_dans_la_piece(self):
        for nom, x, y, z, a, groupe in maison.POSES:
            if groupe.startswith(("Exemple", "Vie")):
                appui = z > .8 and -.12 <= y <= 0                                # posé sur la tablette d'une fenêtre, dans l'épaisseur du mur
                self.assertTrue(-maison.M <= x <= maison.M and (0 <= y <= maison.P or appui) and z > -.01, nom)


if __name__ == "__main__":
    unittest.main()
