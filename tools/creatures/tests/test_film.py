# SPDX-License-Identifier: GPL-3.0-or-later
"""Le film de l'atelier : un petit décor relevé une fois, une boule posée dedans, et la même image que Cycles.

`film.py` refait à la main les lampes, les ombres, les reflets et la matière. La preuve qu'il ne ment pas est ici : la même
boule, avec les mêmes textures, rendue par Cycles et par lui.
"""
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from PIL import Image  # noqa: E402

from creatures import decor, film, images  # noqa: E402

TAILLE = (128, 72)
RAYON, CENTRE = 25.0, np.array([0, 0, 25.0])


def boule(n=64):
    """Sommets, normales, UV et triangles d'une boule posée au sol, en centimètres ; u fait le tour, v monte."""
    a, b = np.meshgrid(np.linspace(0, np.pi, n // 2 + 1), np.linspace(0, 2 * np.pi, n + 1), indexing="ij")
    p = np.stack([np.sin(a) * np.cos(b), np.sin(a) * np.sin(b), np.cos(a)], -1).reshape(-1, 3)
    uv = np.stack([b / (2 * np.pi), 1 - a / np.pi], -1).reshape(-1, 2)
    i = np.arange(n // 2)[:, None] * (n + 1) + np.arange(n)
    q = np.stack([i, i + n + 1, i + n + 2, i + 1], -1).reshape(-1, 4)
    t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    e = np.linalg.norm(np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]), axis=1)
    return p * RAYON + CENTRE, p, uv, t[e > 1e-9]


def textures(dossier, nom="essai", vert=1, metal=0, c=256):
    """Deux peintures, des lattes en relief qui regardent tour à tour vers le haut et vers le bas, et un anneau qui luit."""
    y, x = np.mgrid[0:c, 0:c]
    bc = np.zeros((c, c, 4), np.uint8)
    bc[..., :3] = np.where((x // 32 % 2)[..., None] == 0, (196, 120, 70), (110, 160, 170))
    anneau = abs(y - 100) < 6
    bc[anneau] = (255, 190, 90, 128)
    pente = np.where(y // 16 % 2 == 0, 0.35, -0.35) * vert * ~anneau                 # vers le haut de l'image, puis vers le bas
    n = np.stack([np.zeros((c, c)), -pente, np.sqrt(1 - pente ** 2)], -1)               # normale DirectX : vert vers le bas
    orm = np.full((c, c, 3), (255, 140, 255 * metal), np.uint8)
    for k, im in (("BC", bc), ("N", np.round(n * 127.5 + 127.5).astype(np.uint8)), ("ORM", orm)):
        Image.fromarray(im).save(Path(dossier) / f"T_{nom}_{k}.png")


def vise(o, cible):
    o.rotation_euler = (Vector(cible) - o.location).to_track_quat("-Z", "Y").to_euler()


def scene(textures_=None, jeu="essai"):
    """Un sol mouillé, un ciel gris, un soleil et une lampe large ; avec la boule si on donne ses textures."""
    decor.neuf()
    sc = bpy.context.scene
    sc.world = bpy.data.worlds.new("ciel")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.30, 0.35, 0.42, 1)
    sol = bpy.data.meshes.new("sol")
    sol.from_pydata([(-8, -8, 0), (8, -8, 0), (8, 8, 0), (-8, 8, 0)], [], [(0, 1, 2, 3)])
    sol.materials.append(bpy.data.materials.new("dalle"))
    sol.materials[0].use_nodes = True
    b = sol.materials[0].node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.45, 0.42, 0.38, 1), 0.12
    pose = lambda nom, d: (lambda o: (sc.collection.objects.link(o), o)[1])(bpy.data.objects.new(nom, d))
    pose("sol", sol)
    l = bpy.data.lights.new("soleil", "SUN")
    l.energy, l.angle, l.color = 3.0, 0.03, (1.0, 0.85, 0.65)
    pose("soleil", l).rotation_euler = (0.7, 0.35, 0)
    l = bpy.data.lights.new("lampe", "AREA")
    l.energy, l.size, l.color = 30.0, 0.8, (0.6, 0.75, 1.0)
    o = pose("lampe", l)
    o.location = (1.5, -0.9, 1.5)
    vise(o, (0, 0, 0.2))
    c = pose("camera", bpy.data.cameras.new("camera"))
    c.location = (0, -2.2, 0.62)                                      # assez bas pour voir aussi l'horizon
    vise(c, (0, 0, 0.26))
    sc.camera = c
    if textures_ is not None:
        v, _, uv, t = boule()
        me = bpy.data.meshes.new("boule")
        me.from_pydata((v / 100).tolist(), [], t.tolist())
        me.uv_layers.new(name="UV").data.foreach_set("uv", uv[t.ravel()].ravel())
        me.shade_smooth()
        me.materials.append(images.materiau(jeu, textures_))
        pose("boule", me)
        for o in sc.objects:
            if o.type == "LIGHT":
                o.visible_camera = False
    return sc


def rend(dossier, echantillons):
    sc = decor._reglages(TAILLE, echantillons)
    bpy.context.view_layer.update()
    return decor._tire(sc, dossier)


class Film(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.TemporaryDirectory()
        cls.addClassCleanup(d.cleanup)
        cls.d = Path(d.name)
        textures(cls.d)
        textures(cls.d, "envers", vert=-1)
        textures(cls.d, "metal", metal=1)
        scene(cls.d)
        cls.cycles = rend(cls.d, 256)
        scene()
        cls.vide = rend(cls.d, 64)
        scene()
        cls.r = decor.releve(cls.d / "decor.npz", TAILLE, centre=(0, 0, 0.25), echantillons=64)
        v, cls.n, cls.uv, cls.t = boule()
        cls.v = v
        cls.studio = cls.monte("essai")
        cls.im = cls.studio.image(v, cls.n, v, cls.n)
        from scipy.ndimage import binary_dilation, binary_erosion
        plein = cls.silhouette(cls.studio, v) >= 0
        cls.boule, cls.sol = binary_erosion(plein, iterations=2), ~binary_dilation(plein, iterations=2)

    @classmethod
    def monte(cls, jeu, lueur=film.LUEUR, passes=12):
        return film.Studio(cls.d / "decor.npz", cls.t, cls.uv, np.zeros(len(cls.t)), film.textures(cls.d, [jeu]), [lueur], passes=passes, carte=600)

    @staticmethod
    def silhouette(s, v):
        xy, q = s._projette(v, s.oeil, s.larg / 2, s.haut / 2)
        qui = np.full((s.haut, s.larg), -1, np.int32)
        film._pixels(xy, q, s.t, s.larg, s.haut, 1, np.zeros((s.haut, s.larg)), qui, np.zeros((s.haut, s.larg, 2), np.float32))
        return qui

    def ecart(self, im, ou):
        return np.abs(im - self.cycles)[ou].mean() / self.cycles[ou].mean()

    def filme(self, jeu, **kw):
        return self.monte(jeu, **kw).image(self.v, self.n, self.v, self.n)

    def test_la_meme_image_que_cycles(self):
        """Boule texturée, relief, lueur et ombre portée : moins de 5 % d'écart sur la lumière moyenne, partout du même côté."""
        for nom, ou, lumiere, pixel in (("boule", self.boule, 0.05, 0.12), ("sol", self.sol, 0.03, 0.04)):
            with self.subTest(nom):
                self.assertAlmostEqual(self.im[ou].mean() / self.cycles[ou].mean(), 1.0, delta=lumiere)
                self.assertLess(self.ecart(self.im, ou), pixel)

    def test_un_relief_a_l_envers_se_verrait(self):
        """Témoin de l'essai précédent : la même boule, vert de la normale retourné, s'écarte nettement de Cycles."""
        self.assertGreater(self.ecart(self.filme("envers"), self.boule), 1.5 * self.ecart(self.im, self.boule))

    def test_un_metal_mat_garde_sa_lumiere(self):
        """Cuivre et ferrures : une seule réflexion par facette rendrait un métal mat un cinquième trop sombre."""
        scene(self.d, "metal")
        cycles = rend(self.d, 128)
        self.assertAlmostEqual(self.filme("metal")[self.boule].mean() / cycles[self.boule].mean(), 1.0, delta=0.08)

    def test_les_plaques_s_additionnent(self):
        """Une image par lampe, plus le ciel : leur somme est le décor entier."""
        somme = self.r["plaques"].astype(float).sum(0)
        self.assertEqual(self.r["plaques"].shape, (3, TAILLE[1], TAILLE[0], 3))
        self.assertLess(np.abs(somme - self.vide).mean() / self.vide.mean(), 0.03)

    def test_le_sol_est_reconnu(self):
        """Rugosité dans le rouge, présence dans le vert ; le ciel n'est pas du sol."""
        np.testing.assert_allclose(self.r["sol"][-8:], np.broadcast_to([0.12, 1.0], (8, TAILLE[0], 2)), atol=0.01)
        self.assertEqual(np.abs(self.r["sol"][:4]).max(), 0.0)

    def test_seul_l_anneau_luit(self):
        sans = self.filme("essai", lueur=0.0)
        d = (self.im - sans).max(2)
        self.assertGreater(d.max(), 1.0)
        self.assertTrue(0.05 < (d[self.boule] > 0.02).mean() < 0.3, "la lueur déborde de l'anneau, ou il en manque")
        self.assertLess(d[self.sol].max(), 0.01)

    def test_le_flou_suit_le_mouvement(self):
        """L'obturateur reste ouvert la moitié de l'image : une boule qui file de 24 cm laisse une traînée de 12 cm, pas plus."""
        s, milieu, loin = self.studio, TAILLE[1] // 2, 24.0
        bouge = np.abs(s.image(self.v, self.n, self.v + [loin, 0, 0], self.n) - self.im).max(2)[milieu]
        bord = np.nonzero(self.silhouette(s, self.v)[milieu] >= 0)[0][-1]
        trainee = np.nonzero(bouge[bord + 1:] > 0.02)[0].max() + 1
        self.assertAlmostEqual(trainee, loin / 2 * s.foc / np.linalg.norm(s.oeil - CENTRE), delta=1.5)       # en pixels

    def test_les_couleurs_d_ecran(self):
        """Gris resté gris, du noir au blanc sans retour en arrière."""
        x = np.concatenate([[0.0], np.geomspace(1e-3, 60, 63)])
        e = self.studio.developpe(np.repeat(x, 3).reshape(1, 64, 3).astype(np.float32), halo=0.0)[0].astype(int)
        self.assertLessEqual(np.abs(e - e[:, :1]).max(), 2)
        self.assertTrue((np.diff(e[:, 0]) >= 0).all())
        self.assertLess(e[0, 0], 8)
        self.assertGreater(e[-1, 0], 245)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg manque")
    def test_un_film_se_termine(self):
        """Les ouvriers héritent du tuyau vers ffmpeg : mal fermé, il attendrait la fin du film pour toujours."""
        import cv2
        np.savez(self.d / "boule.npz", v=self.v, n=self.n, uv=self.uv, t=self.t)
        code = ("import sys, numpy as np; from creatures import film as F; d = sys.argv[1] + '/'; b = np.load(d + 'boule.npz'); v, n, t = b['v'], b['n'], b['t']\n"
                "s = F.Studio(d + 'decor.npz', t, b['uv'], np.zeros(len(t)), F.textures(d, ['essai']), [5.0], passes=2, carte=200)\n"
                "p = F.Plan('', [(v + [2.0 * i - 20, 0, 0], n) for i in range(20)], secousse={10: 3.0}, fige=3)\n"
                "print(F.tourne(d + 'film.mp4', [p, p], [s, s], cadence=30, finit=lambda im, plan, i: im if plan else im[::-1].copy(), ouvriers=2))")
        env = {**os.environ, "PYTHONPATH": str(Path(film.__file__).resolve().parents[1])}
        p = subprocess.Popen([sys.executable, "-W", "ignore", "-c", code, str(self.d)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True)
        try:
            sortie, faute = p.communicate(timeout=90)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
            self.fail("le film ne se termine pas")
        self.assertEqual(p.returncode, 0, faute.decode()[-2000:])
        self.assertEqual(sortie.decode().split()[-1], "46")                                 # deux plans de vingt images, trois d'arrêt chacun
        c = cv2.VideoCapture(str(self.d / "film.mp4"))
        lues = []
        while True:
            ok, im = c.read()
            if not ok:
                break
            lues.append(im)
        self.assertEqual((len(lues), lues[0].shape, round(c.get(cv2.CAP_PROP_FPS))), (46, (TAILLE[1], TAILLE[0], 3), 30))
        x = np.array(lues, float).mean(3)
        self.assertGreater(np.abs(x[24] - x[42]).max(), 40, "la boule n'a pas bougé")
        self.assertLess(np.abs(x[43] - x[45]).mean(), 1.0, "l'arrêt sur image bouge")
        self.assertGreater(np.abs(x[1] - x[24]).mean(), 5, "`finit` n'a pas eu la main sur le premier plan")


class Calculs(unittest.TestCase):
    """Les pièces du calcul, une par une, contre des valeurs connues."""

    def test_un_ciel_uni_eclaire_pareil_partout(self):
        sens = list(decor.FACES.values())
        r, diffus = film.sonde(np.full((6, 24, 24, 3), (0.2, 0.5, 1.0), np.float32), sens)
        np.testing.assert_allclose(r, np.broadcast_to([0.2, 0.5, 1.0], r.shape), rtol=1e-4)
        np.testing.assert_allclose(diffus[0], [0.2, 0.5, 1.0], rtol=2e-3)                      # un mur blanc rend exactement le ciel
        self.assertLess(np.abs(diffus[1:]).max(), 2e-3)

    def test_la_sonde_regarde_dans_le_bon_sens(self):
        """Une seule face éclairée : le reflet le plus net et la lumière diffuse viennent de ce côté-là."""
        axes = {"x": (1, 0, 0), "-x": (-1, 0, 0), "y": (0, 1, 0), "-y": (0, -1, 0), "z": (0, 0, 1), "-z": (0, 0, -1)}
        for i, (nom, d) in enumerate(axes.items()):
            f = np.zeros((6, 16, 16, 3), np.float32)
            f[i] = 1.0
            r, diffus = film.sonde(f, list(decor.FACES.values()))
            env = np.empty(3, np.float32)
            film._sonde(*map(float, d), 0.05, r, env)
            np.testing.assert_allclose(env, 1.0, atol=0.02, err_msg=nom)
            film._sonde(*(-float(k) for k in d), 0.05, r, env)
            np.testing.assert_allclose(env, 0.0, atol=0.02, err_msg=nom)
            np.testing.assert_allclose(diffus[[3, 1, 2], 0] / np.linalg.norm(diffus[[3, 1, 2], 0]), d, atol=1e-3, err_msg=nom)

    def test_le_triangle_le_plus_proche_gagne(self):
        """`q` est l'inverse de la profondeur ; vu de dos, un triangle n'est pas dessiné."""
        carre = np.array([(2, 2), (2, 18), (18, 2)], float)
        xy = np.concatenate([carre, carre, carre[::-1]])
        q = np.repeat([0.1, 0.2, 0.9], 3)
        qui, pres = np.full((20, 20), -1, np.int32), np.zeros((20, 20))
        film._pixels(xy, q, np.arange(9).reshape(3, 3), 20, 20, 1, pres, qui, np.zeros((20, 20, 2), np.float32))
        self.assertEqual((qui[5, 5], pres[5, 5]), (1, 0.2))
        self.assertEqual(qui[17, 17], -1)
        self.assertEqual(set(np.unique(qui)), {-1, 1})

    def test_la_texture_suit_la_perspective(self):
        """Au milieu de l'écran entre un point proche et un point trois fois plus loin, on est au quart du chemin."""
        xy = np.array([(0.5, 0.5), (0.5, 40.5), (40.5, 0.5)])
        q = np.array([1.0, 1.0, 1 / 3])                                                          # le troisième sommet est trois fois plus loin
        bar = np.zeros((41, 41, 2), np.float32)
        film._pixels(xy, q, np.array([[0, 1, 2]]), 41, 41, 1, np.zeros((41, 41)), np.full((41, 41), -1, np.int32), bar)
        a, b = bar[0, 20]
        self.assertAlmostEqual(1 - a - b, 0.25, places=5)

    def test_une_image_impaire_est_refusee_avant_de_calculer(self):
        with self.assertRaisesRegex(ValueError, "image de 97 sur 54 : la vidéo demande des côtés pairs"):
            film.tourne("jamais.mp4", [], [SimpleNamespace(haut=54, larg=97)])

    def test_la_pyramide_garde_la_lumiere(self):
        """Chaque niveau est la moyenne du précédent, prise en lumière et non en valeurs d'écran."""
        with tempfile.TemporaryDirectory() as d:
            textures(d)
            pyr, debut, cote = film.textures(d, ["essai"])
            self.assertEqual(cote[0].tolist(), [256, 128, 64, 32, 16, 8, 4, 2])
            moyennes = np.array([pyr[o:o + c * c].astype(float).mean(0) for o, c in zip(debut[0], cote[0])])
            np.testing.assert_allclose(moyennes, np.broadcast_to(moyennes[0], moyennes.shape), atol=1e-6)
            u = np.asarray(Image.open(Path(d) / "T_essai_BC.png"))[..., 0] / 255
            self.assertAlmostEqual(moyennes[0, 0], np.where(u <= 0.04045, u / 12.92, ((u + 0.055) / 1.055) ** 2.4).mean(), places=5)


if __name__ == "__main__":
    unittest.main()
