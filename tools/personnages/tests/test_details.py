# SPDX-License-Identifier: GPL-3.0-or-later
"""Micro-relief : images sans couture, pose à l'échelle réelle, et même calcul dans Blender que dans Unreal. Demande bpy."""
import math
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI.parents[1])]

import faux_unreal  # noqa: E402
import test_import_unreal  # noqa: E402
from modeles import boule, ecrit_squelette, personnage  # noqa: E402
from personnages import assemblage, cuisson, details, matieres, niveaux, poids, rendu  # noqa: E402
from personnages.assemblage import Assemblage  # noqa: E402
from personnages.squelette import Squelette  # noqa: E402

UN_PAR_CLASSE = {"Etoffe": "toile", "Cuir": "cuir", "Metal": "fer", "Cendre": "cendre"}


def bord(im, axe):
    """(saut au passage du bord, plus petit écart entre voisins au bord), rapportés à ce qui se voit à l'intérieur."""
    x = np.moveaxis(im.astype(float), axe, 0)
    r = lambda k: np.roll(x, -k, 0)
    ecart = lambda a, b: np.sqrt(((a - b) ** 2).mean((1, 2)))
    saut, pas = ecart(1.5 * x - 0.5 * r(-1), 1.5 * r(1) - 0.5 * r(2)), ecart(r(1), x)       # les deux côtés, prolongés jusqu'au milieu
    return saut[-1] / np.percentile(saut[2:-2], 99), min(pas[-1], pas[0]) / np.percentile(pas[2:-2], 1)


class Images(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.im = {c: details.image(c) for c in details.CLASSES}

    def test_les_bords_se_raccordent_au_pixel_pres(self):
        for c, im in self.im.items():
            for axe in (0, 1):
                with self.subTest(c, axe=axe):
                    saut, pas = bord(im, axe)
                    self.assertLess(saut, 1.05)
                    self.assertGreater(pas, 0.9)
                    # le même contrôle doit voir une image à laquelle il manque un pixel, ou qui en compte un de trop
                    self.assertGreater(bord(np.delete(im, -1, axe), axe)[0], 1.05)
                    self.assertLess(bord(np.insert(im, 0, np.take(im, 0, axe), axe), axe)[1], 0.9)

    def test_ni_pente_ni_teinte_en_moyenne(self):
        """Vue de loin, l'image doit disparaître : ses trois canaux font 0,5 en moyenne, au dixième de niveau près."""
        for c, im in self.im.items():
            self.assertEqual((im.shape, im.dtype), ((details.TAILLE, details.TAILLE, 3), np.uint8))
            np.testing.assert_allclose(im.reshape(-1, 3).mean(0), 127.5, atol=0.1, err_msg=c)

    def test_pentes_lisibles_par_le_moteur(self):
        for c, im in self.im.items():
            p = np.hypot(*np.moveaxis(im[..., :2] / 255 * 2 - 1, -1, 0))
            self.assertLessEqual(p.max(), 1.0, c)
            self.assertGreater(np.percentile(p, 99.7), 0.85, c)                 # la plage de l'image est employée

    def test_rien_d_assez_large_pour_se_repeter_a_l_oeil(self):
        k = np.fft.fftfreq(details.TAILLE, 1 / details.TAILLE)
        large = (np.hypot(*np.meshgrid(k, k)) <= details.COTE_CM / 2.5)
        large[0, 0] = False
        for c, im in self.im.items():
            s = np.abs(np.fft.fft2(im / 255.0, axes=(0, 1))) ** 2
            s[0, 0] = 0
            self.assertLess(s[large].sum() / s.sum(), 0.001, c)

    def test_meme_dessin_a_toutes_les_tailles(self):
        for c, im in self.im.items():
            petite = details.image(c, 128).astype(float)
            moyenne = im.reshape(128, 4, 128, 4, 3).mean((1, 3))
            self.assertGreater(np.corrcoef(petite[..., 2].ravel(), moyenne[..., 2].ravel())[0, 1], 0.8, c)

    def test_ecrit_puis_relu(self):
        import cv2
        with tempfile.TemporaryDirectory() as d:
            noms = [f.name for f in details.ecrit(Path(d), 64)]
            self.assertEqual(noms, ["T_Detail_Etoffe.png", "T_Detail_Cuir.png", "T_Detail_Metal.png", "T_Detail_Cendre.png"])
            for c, n in zip(details.CLASSES, noms):
                np.testing.assert_array_equal(cv2.imread(str(Path(d) / n))[..., ::-1], details.image(c, 64))

    def test_taille_refusee(self):
        for n in (0, 16, 100):
            with self.assertRaisesRegex(ValueError, "puissance de deux"):
                details.image("Cuir", n)


class Table(unittest.TestCase):
    def test_chaque_matiere_du_garde_a_la_sienne(self):
        self.assertEqual([m for m in matieres.MATIERES if m not in details.CLASSE], [])
        self.assertLessEqual(set(details.CLASSE.values()), set(details.CLASSES))
        self.assertLessEqual(set(details.TRAME), set(details.CLASSE))
        self.assertEqual((set(details.FORCES), set(details.RELIEFS), set(details.VOISINAGE)), (set(details.CLASSES),) * 3)

    def test_matiere_inconnue(self):
        with self.assertRaisesRegex(ValueError, "'ecaille'.*details.CLASSE"):
            details.couleur("ecaille")

    def test_couleurs_a_l_abri_du_gamma(self):
        self.assertEqual([details.couleur(m) for m in UN_PAR_CLASSE.values()], [(1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, 0)])


class Pose(unittest.TestCase):
    def test_un_carreau_couvre_cinq_centimetres(self):
        plan = np.random.default_rng(1).uniform(-40, 90, (60, 2))
        ilot = np.repeat([0, 1, 2], 20)
        affines = np.repeat([[[0.004, 0, 0.1], [0, 0.004, 0.2]]], 3, 0)
        for matiere, finesse in (("toile", 1.0), ("laine", 1.8), ("corde", None)):
            uv, _ = details.pose(plan, ilot, affines, matiere)
            for i in range(3):
                m = ilot == i
                if finesse:
                    np.testing.assert_allclose((uv[m] - uv[m][0]) * 5.0 / finesse, plan[m] - plan[m][0], atol=1e-9)
                self.assertLessEqual(np.abs(uv[m].mean(0)).max(), 0.5 + 1e-9)            # près de zéro : juste en demi-précision

    def test_une_corde_a_des_fibres_et_pas_de_tissage(self):
        """Les fils du carreau courent le long des torons, bien plus longs que larges, quel que soit l'îlot."""
        angle, long, travers = details.TRAME["corde"]
        d = np.array([math.cos(math.radians(angle)), math.sin(math.radians(angle))])
        plan = np.array([[30.0, 12.0], [30.0, 12.0] + 2 * d, [30.0, 12.0] + 2 * np.array([-d[1], d[0]])])
        for tour in (0.0, 0.3):
            c, s = math.cos(tour * math.tau), math.sin(tour * math.tau)
            uv, couleur = details.pose(plan, np.zeros(3, int), np.array([[[c, -s, 0], [s, c, 0]]]) * 0.01, "corde")
            np.testing.assert_allclose((uv[1:] - uv[0]) * 5.0, [[2 * long, 0], [0, 2 * travers]], atol=1e-9)
            np.testing.assert_allclose((couleur[:, 3] - tour - angle / 360 + 0.5) % 1.0, 0.5, atol=1e-9)
        self.assertGreater(travers, 8 * long)

    def test_la_pente_tourne_avec_l_ilot(self):
        """Une bosse inclinée d'un côté doit pencher du même côté, que l'on parte du patron ou de l'image du personnage."""
        x, y = np.meshgrid(np.linspace(0, 12, 7), np.linspace(0, 9, 6))
        plan = np.column_stack([x.ravel(), y.ravel()])
        i = np.arange(42).reshape(6, 7)
        q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
        t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
        penche = np.linalg.qr(np.random.default_rng(2).normal(size=(3, 3)))[0]
        penche *= np.linalg.det(penche)
        rng = np.random.default_rng(3)
        for miroir in (1, -1):                                    # une pièce en miroir garde les UV de l'autre
            v = np.column_stack([plan * [miroir, 1], np.zeros(42)]) @ penche.T
            n = np.repeat([penche[:, 2] * miroir], 42, 0)          # devant, dans le sens des triangles
            for matiere, angle in (("toile", 0.0), ("toile", math.tau / 16), ("toile", math.tau / 4), ("toile", 3.6), ("corde", 0.0), ("corde", 2.0)):
                a = 0.03 * np.array([[math.cos(angle), -math.sin(angle)], [math.sin(angle), math.cos(angle)]])
                uv2, couleur = details.pose(plan, np.zeros(42, int), np.column_stack([a, [0.4, 0.5]])[None], matiere)
                cote = rng.uniform(0, math.tau)
                vrai = n[0] + 0.3 * (penche[:, :2] @ [math.cos(cote), math.sin(cote)])
                vrai = vrai / np.linalg.norm(vrai)
                lu = []
                for uv in (plan @ a.T + [0.4, 0.5], uv2):
                    tg, sg = cuisson.tangentes(v, n, t, uv)
                    bi = np.cross(n[t], tg) * sg[..., None]
                    lu.append(np.stack([tg @ vrai, -(bi @ vrai)], -1))                    # vert vers le bas : convention DirectX
                c, s = np.cos(couleur[t, 3] * math.tau), np.sin(couleur[t, 3] * math.tau)
                tourne = np.stack([c * lu[1][..., 0] + s * lu[1][..., 1], c * lu[1][..., 1] - s * lu[1][..., 0]], -1)
                np.testing.assert_allclose(tourne, lu[0], atol=1e-4, err_msg=f"{matiere}, miroir {miroir}, angle {angle}")
                self.assertGreater(np.abs(lu[1] - lu[0]).max(), 0.05 if couleur[0, 3] else -1)     # sans la rotation, l'essai échouerait


class Modele(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dossier = Path(d.name)
        self.a = personnage(Squelette(ecrit_squelette(self.dossier / "sq.json")))

    def test_un_ancien_modele_s_ouvre_sans_micro_relief(self):
        f = self.dossier / "a.npz"
        self.a.enregistre(f)
        z = dict(np.load(f))
        ancien = {k: x for k, x in z.items() if k not in ("uv2", "couleur")}
        self.assertEqual(len(z) - len(ancien), 2)
        np.savez(f, **ancien)
        b = Assemblage.ouvre(f)
        np.testing.assert_array_equal(b.v, self.a.v)
        np.testing.assert_array_equal(b.couleur, np.ones((len(b.v), 4)))
        self.assertEqual(b.uv2.shape, (len(b.v), 2))
        self.assertEqual(b.sans("boucle").couleur.min(), 1.0)

    def test_un_champ_obligatoire_manquant_reste_une_erreur(self):
        f = self.dossier / "a.npz"
        self.a.enregistre(f)
        z = dict(np.load(f))
        del z["uv"]
        np.savez(f, **z)
        with self.assertRaises(KeyError):
            Assemblage.ouvre(f)

    def test_mauvaise_taille_refusee(self):
        from dataclasses import replace
        with self.assertRaisesRegex(ValueError, "micro-relief"):
            replace(self.a, uv2=self.a.uv2[1:])

    def test_chaque_niveau_garde_son_micro_relief(self):
        cle = lambda a: np.round(np.column_stack([a.v, a.n, a.uv, a.uv2, a.couleur]), 9)
        origine = {tuple(x) for x in cle(self.a)}
        for budget in (1200, 160):
            b, _ = niveaux.reduit(self.a, niveaux.Niveau(budget))
            self.assertTrue({tuple(x) for x in cle(b)} <= origine)

    def test_une_bete_et_un_personnage_dans_le_meme_appel(self):
        """La bête nomme ses pièces sans micro-relief ; à côté d'elle, une matière de personnage oubliée est toujours refusée."""
        v, n, t = np.eye(3), np.ones((3, 3)) / math.sqrt(3), np.array([[0, 1, 2]])
        leger = SimpleNamespace(v=v, n=n, t=t, zone=np.zeros(3, int), plan=v[:, :2], ilot=np.zeros(3, int))
        piece = lambda nom, matiere: SimpleNamespace(nom=nom, matiere=matiere, os=poids.constant(root=1))
        bete, manche, oubli = piece("bete_peau", "goutte_peau"), piece("manche", "laine"), piece("gant", "goutte_peau")
        jeu = SimpleNamespace(nom="x", tranches=[SimpleNamespace(piece=p, leger=leger, uv=v[:, :2], affines=np.eye(2, 3)[None]) for p in (bete, manche, oubli)])
        a = assemblage.assemble([bete, manche], [jeu], ["root"], sans_micro={"bete_peau"})
        self.assertTrue((a.couleur[:3] == details.SANS).all())
        self.assertFalse(a.uv2[:3].any())
        np.testing.assert_allclose(a.couleur[3:, :3], [details.couleur("laine")] * 3)
        for appel in ([bete], [manche, oubli], [bete, oubli]):
            with self.assertRaisesRegex(ValueError, "matière sans micro-relief : 'goutte_peau'"):
                assemblage.assemble(appel, [jeu], ["root"], sans_micro={"bete_peau"} if oubli in appel else ())

    def test_une_plaquette_garde_celui_de_son_maillon(self):
        maillons = [boule(0.8, 5, (2.0 * i, 0, 100)) for i in range(6)]
        k = len(maillons[0][0])
        v, t = np.concatenate([p for p, _ in maillons]), np.concatenate([q + k * i for i, (_, q) in enumerate(maillons)])
        ilot = np.repeat(np.arange(6), k)
        tours = np.arange(6) / 16
        affines = np.array([[[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0]] for a in tours * math.tau])
        uv2, couleur = details.pose(v[:, [0, 2]] * 3, ilot, affines, "fer_chaine")
        zero, un = np.zeros(len(t), int), np.eye(4)[np.zeros(len(v), int)]
        a = Assemblage(v=v, n=(v - np.repeat(v[k - 2:k - 1], len(v), 0)), uv=v[:, [0, 2]] / 200, t=t, matiere=zero, piece=zero, zone=zero, os=np.zeros((len(v), 4), int),
                       w=un, noms=["chaine"], jeux=["armure"], noms_os=["bassin"], uv2=uv2, couleur=couleur)
        b = niveaux.plaquettes(a, "chaine", 2)
        self.assertEqual((len(b.v), len(b.t)), (12, 6))
        for p in range(3):
            q = slice(4 * p, 4 * p + 4)
            np.testing.assert_array_equal(b.couleur[q], np.repeat(b.couleur[q][:1], 4, 0))
            i = int(np.nonzero(np.isclose(tours, b.couleur[q][0, 3]))[0][0])                 # le maillon d'où vient la plaquette
            self.assertEqual(tuple(b.couleur[q][0, :3]), (0, 0, 1))
            self.assertTrue(((b.uv2[q] >= uv2[ilot == i].min(0)) & (b.uv2[q] <= uv2[ilot == i].max(0))).all())


class MemeCalculQuUnreal(test_import_unreal.Base):
    """La matière de Blender et celle qu'écrit le script d'import, au même point, avec les forces livrées."""
    LU = {c: np.array(x) / 255 for c, x in zip(details.CLASSES, ((201, 77, 180), (90, 160, 60), (30, 140, 220), (150, 240, 100)))}
    # matière, angle en tours, part de métal peinte, distance en mètres
    CAS = [("toile", 0.0, 0.0, 1.0), ("cuir", 0.25, 0.0, 1.0), ("fer", 0.6875, 0.0, 1.0), ("cendre", 0.4375, 0.0, 1.0), (None, 1.0, 0.0, 1.0),
           ("cuir", 0.0625, 0.7, 1.0), ("toile", 0.9375, 0.0, 4.0), ("fer", 0.125, 1.0, 6.9), ("cendre", 0.75, 0.0, 9.0)]

    def unie(self, nom, couleur):
        import cv2
        self.assertTrue(cv2.imwrite(str(self.dossier / nom), np.full((4, 4, len(couleur)), np.array(couleur)[[2, 1, 0, 3][:len(couleur)]], np.uint8)))

    def photo(self, colonnes, nom):
        """Image de face, sans perspective ni lissage : une colonne de pixels par carré."""
        import bpy
        sc = bpy.context.scene
        cam = bpy.data.cameras.new("c")
        cam.type, cam.ortho_scale = "ORTHO", colonnes
        o = bpy.data.objects.new("c", cam)
        o.location = (colonnes / 2, 2, 0)
        sc.collection.objects.link(o)
        sc.camera, sc.render.engine = o, "CYCLES"
        sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.pixel_filter_type = 4, False, "BOX"
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = colonnes, 4, 100      # quatre lignes : le minimum de Blender
        sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "OPEN_EXR", "32"
        sc.render.filepath = str(self.dossier / nom)
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(sc.render.filepath)
        p = np.empty(4 * colonnes * 4, np.float32)
        im.pixels.foreach_get(p)
        return p.reshape(4, colonnes, 4)[1]

    def carre(self, i, loin, matiere, tours, m):
        v = np.array([[i, 0, -loin], [i + 1, 0, -loin], [i + 1, 4, -loin], [i, 4, -loin]], float)
        couleur = np.tile([*details.couleur(matiere), tours] if matiere else details.SANS, (4, 1))
        rendu.maillage(f"o{i}", v, np.tile([0, 0, 1.0], (4, 1)), v[:, :2], [[0, 1, 2], [0, 2, 3]], np.zeros(2, int), [m], echelle=1.0, uv2=v[:, :2], couleur=couleur)

    def blender(self):
        """Rend une colonne par cas : les quatre sorties du micro-relief, en deux images."""
        import bpy
        r = []
        for sortie in range(2):
            rendu.neuf()
            for i, (matiere, tours, fer, loin) in enumerate(self.CAS):
                m = bpy.data.materials.new(f"m{i}")
                m.use_nodes = True
                g = m.node_tree
                g.nodes.clear()
                noeud = lambda t, g=g, **k: rendu._regle(g.nodes.new(t), **k)
                lie = lambda a, b, g=g: g.links.new(a, b)
                part = noeud("ShaderNodeValue")
                part.outputs[0].default_value = fer
                d = rendu._micro_relief(noeud, lie, self.dossier, part.outputs[0], 1.0, details.DISTANCE_CM)
                x, e, s = noeud("ShaderNodeCombineXYZ"), noeud("ShaderNodeEmission"), noeud("ShaderNodeOutputMaterial")
                for j in range(2):                                # une lumière ne peut pas être négative : tout est décalé d'un
                    a = noeud("ShaderNodeMath", operation="ADD")
                    lie(d[2 * sortie + j], a.inputs[0])
                    a.inputs[1].default_value = 1.0
                    lie(a.outputs[0], x.inputs[j])
                lie(x.outputs[0], e.inputs[0])
                lie(e.outputs[0], s.inputs[0])
                self.carre(i, loin, matiere, tours, m)
            r.append(self.photo(len(self.CAS), f"r{sortie}.exr")[:, :2] - 1.0)
        return np.hstack(r)

    def unreal(self, matiere, tours, fer, loin, peau=(0.5, 0.5, 0.5, 0.0), pente=(0.5, 0.5, 1.0, 1.0), mat=0.5):
        """Normale, rugosité et couleur que donne la matière écrite par le script d'import."""
        sommet = (*details.couleur(matiere), tours) if matiere else details.SANS
        images = {("T_Garde_Corps_BC", 0): peau, ("T_Garde_Corps_N", 0): pente, ("T_Garde_Corps_ORM", 0): (1.0, mat, fer, 1.0)}
        images.update({(f"T_Detail_{c}", 1): (*x, 1.0) for c, x in self.LU.items()})
        return [faux_unreal.evalue(self.u, "M_Garde_Braise", p, images, sommet, profondeur=100 * loin) for p in ("MP_NORMAL", "MP_ROUGHNESS", "MP_BASE_COLOR")]

    def setUp(self):
        super().setUp()
        self.rapport(lambda r: r.update(micro_relief=details.reglages()))
        self.lance()
        for c, x in self.LU.items():
            self.unie(details.nom_image(c), np.round(x * 255))

    def test_meme_normale_meme_couleur_meme_rugosite(self):
        """La matière entière, sur une peau colorée et déjà en relief : la pente s'ajoute du bon côté."""
        pente = np.array([165, 95, 0])
        pente[2] = round(127.5 * (1 + math.sqrt(1 - ((pente[:2] / 127.5 - 1) ** 2).sum())))
        self.unie("T_Garde_Corps_BC.png", (200, 120, 60, 0))
        self.unie("T_Garde_Corps_N.png", pente)
        self.unie("T_Garde_Corps_ORM.png", (255, 140, 0))
        lineaire = [((c / 255 + 0.055) / 1.055) ** 2.4 for c in (200, 120, 60)]
        cas = [("cuir", 0.25), ("toile", 0.6875), ("cendre", 0.0), (None, 1.0)]
        rendu.neuf()
        attendu = []
        for i, (matiere, tours) in enumerate(cas):
            n, r, c = self.unreal(matiere, tours, 0.0, 1.0, (*lineaire, 0.0), (*pente / 255, 1.0), 140 / 255)
            attendu += [[n.x, -n.y, n.z], [r] * 3, [c.r, c.g, c.b]]
            for j, entree in enumerate(("Normal", "Roughness", "Base Color")):
                m = rendu.materiau("corps", self.dossier, micro=self.dossier)
                g = m.node_tree
                source = next(x for x in g.nodes if x.bl_idname == "ShaderNodeBsdfPrincipled").inputs[entree].links[0].from_socket
                a, e = g.nodes.new("ShaderNodeVectorMath"), g.nodes.new("ShaderNodeEmission")
                a.inputs[1].default_value = (1.0, 1.0, 1.0)                  # une lumière ne peut pas être négative
                g.links.new(source, a.inputs[0])
                g.links.new(a.outputs[0], e.inputs[0])
                g.links.new(e.outputs[0], next(x for x in g.nodes if x.bl_idname == "ShaderNodeOutputMaterial").inputs[0])
                self.carre(3 * i + j, 1.0, matiere, tours, m)
        np.testing.assert_allclose(self.photo(3 * len(cas), "m.exr")[:, :3] - 1, attendu, atol=4e-3)      # la normale est lue sur huit bits

    def test_memes_ecarts_au_meme_point(self):
        attendu = []
        for cas in self.CAS:
            # sur une peau plate, grise et mate à moitié, les sorties de la matière disent directement ce que le détail ajoute
            n, r, c = self.unreal(*cas)
            attendu.append([n.x / n.z, n.y / n.z, r - 0.5, c.r / 0.5 - 1])
        attendu = np.array(attendu)
        np.testing.assert_allclose(self.blender(), attendu, atol=2e-5)
        self.assertGreater(np.abs(attendu[:4]).min(0).max(), 0.01)                       # les cas ne sont pas nuls par hasard
        np.testing.assert_array_equal(attendu[[4, 8]], 0)                                # maillage sans couleur, puis trop loin

    def test_sans_dossier_de_details_l_ancien_rendu(self):
        import bpy
        for jeu in ("corps", "casque"):
            for reglage, attendu in ((dict(), 0), (dict(micro=self.dossier, force_micro=0.0), 0), (dict(micro=self.dossier), 4)):
                rendu.neuf()
                m = rendu.materiau(jeu, self.dossier, **reglage)
                images = [n.image.name for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeTexImage"]
                self.assertEqual(sum(x.startswith("T_Detail_") for x in images), attendu)
                self.assertEqual(len(images), 3 + attendu)
        self.assertFalse(bpy.data.objects)


if __name__ == "__main__":
    unittest.main()
