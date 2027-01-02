"""Les textures partagées des quatre villes et des quatre Titans : présence, tailles, raccord, couleur, relief.

    python -m unittest discover -s tests/titans -t .

Les images sont fabriquées par `python -m tools.titans.textures` et ne sont pas suivies par git : sans elles, tout est sauté.
Chaque image n'est lue qu'une fois ; l'ensemble prend une quinzaine de secondes.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import unittest

try:
    import numpy as np
    from PIL import Image
except ImportError as e:
    raise unittest.SkipTest(f"numpy et Pillow sont nécessaires : {e}")

from tools.titans.commun.matieres import IMAGES, MATIERES, TEXTURES, fichier

# Écrit à la main, d'après la commande : le test ne demande pas au code testé ce qu'il doit trouver.
GRANDES = {"calcaire_taille", "calcaire_lisse", "pave", "dalle", "crepi", "bois_sombre", "bois_clair", "tuile_rang", "carapace", "peau",
           "ecorce", "herbe", "terre", "enseignes"}
AILLEURS = {"feuillage", "eau"}                     # le feuillage a son auteur et son test ; l'eau n'a pas d'image
NOMS = [n for n in MATIERES if n not in AILLEURS]
FIL_SELON_U = ("bois_sombre", "bois_clair", "ecorce", "corde", "corne")


def _ecarts(a, axe):
    """Écart moyen entre chaque ligne (axe 0) ou colonne (axe 1) et la précédente ; l'indice 0 compare les deux bords opposés."""
    b = np.empty(a.shape[axe])
    q = np.moveaxis(a, axe, 0)
    for k in range(0, len(b), 64):
        lot = q[k:k + 64]
        avant = np.concatenate([q[k - 1:k] if k else q[-1:], lot[:-1]])
        b[k:k + 64] = np.abs(lot - avant).reshape(len(lot), -1).mean(1)
    return b


def _relief(n, orm):
    """Le sens du relief, lu dans l'image seule. Une carte de relief dérive d'une hauteur : ses deux pentes doivent s'accorder.
    Si le vert n'était pas inversé, elles se contrediraient. Rend (désaccord, désaccord avec le vert retourné, lien hauteur-ombre)."""
    c = n.shape[0]
    k = c // 512
    v = (n.reshape(512, k, 512, k, 3).astype(np.float32).mean((1, 3)) / 127.5) - 1
    p, q = -v[..., 0] / np.maximum(v[..., 2], .05), -v[..., 1] / np.maximum(v[..., 2], .05)     # dh/dcolonne, dh/dligne
    P, Q = np.fft.rfft2(p - p.mean()), np.fft.rfft2(q - q.mean())
    fy, fx = np.sin(2 * np.pi * np.fft.fftfreq(512))[:, None], np.sin(2 * np.pi * np.fft.rfftfreq(512))[None]
    bas = np.hypot(np.fft.fftfreq(512)[:, None], np.fft.rfftfreq(512)[None]) < .16                # loin de la trame et du repli
    juste, faux = (np.abs((fy * P - fx * Q) * bas) ** 2).sum(), (np.abs((fy * P + fx * Q) * bas) ** 2).sum()
    d = fx ** 2 + fy ** 2
    H = np.where(d > 1e-6, (fx * P + fy * Q) / (1j * np.maximum(d, 1e-6)), 0) * bas
    H = H * (1 - np.exp(-(np.hypot(np.fft.fftfreq(512)[:, None], np.fft.rfftfreq(512)[None]) * 24) ** 2))   # sans les grandes ondes
    h = np.fft.irfft2(H, s=(512, 512))
    o = orm[..., 0].reshape(512, k, 512, k).astype(np.float32).mean((1, 3))
    lien = float(np.corrcoef(h.ravel(), o.ravel())[0, 1]) if o.std() > 2.0 else None
    return float(juste), float(faux), lien


def _mesurer(nom):
    m = {"tailles": [], "modes": [], "raccord": 0.0}
    ims = []
    for i in IMAGES:
        with Image.open(fichier(nom, i)) as im:
            m["tailles"].append(im.size), m["modes"].append(im.mode)
            ims.append(np.asarray(im.convert("RGB")))
    bc, n, orm = ims
    m["bornes"] = int(bc.min()), int(bc.max())
    m["moyenne"] = bc.reshape(-1, 3).mean(0)
    pires = []
    for i, a in zip(IMAGES, ims):
        a = a.astype(np.int16)
        for axe in (0, 1):
            e = _ecarts(a, axe)
            pires.append((float(e[0] / max(1e-9, e.mean())), f"{i} axe {axe}"))
            if i == "BC":
                m[f"grain{axe}"] = float(e.mean())
    m["raccord"], m["ou"] = max(pires)
    d = n[::2, ::2].astype(np.float32) / 127.5 - 1
    norme = np.sqrt((d ** 2).sum(-1))
    m["norme"] = float(np.percentile(norme, .1)), float(np.percentile(norme, 99.9))
    m["face"], m["penche"] = float(d[..., 2].min()), np.abs(d[..., :2].reshape(-1, 2).mean(0)).max()
    m["pente"] = float(np.degrees(np.arctan2(np.hypot(d[..., 0], d[..., 1]), d[..., 2])).mean())
    m["relief"] = _relief(n, orm)
    m["orm"] = orm.reshape(-1, 3).mean(0) / 255
    m["laiton"] = float((orm[..., 2] > 200).mean())
    # Une lumière cuite ferait dépendre la clarté de l'orientation de la surface.
    lum = bc[::4, ::4].astype(np.float32) @ np.array([.2126, .7152, .0722], np.float32)
    v = n[::4, ::4].astype(np.float32)
    m["cuite"] = max(abs(float(np.corrcoef(lum.ravel(), v[..., c].ravel())[0, 1])) for c in (0, 1))
    if nom == "enseignes":
        c = bc.shape[0] // 4
        m["laque"] = np.median(bc[int(.10 * c):int(.18 * c), 2 * c + int(.42 * c):2 * c + int(.46 * c)].reshape(-1, 3), 0)
    return m


@unittest.skipUnless(TEXTURES.is_dir() and any(TEXTURES.glob("T_AEL_*_BC.png")), "textures absentes : python -m tools.titans.textures")
class Textures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manquent = [fichier(n, i).name for n in NOMS for i in IMAGES if not fichier(n, i).is_file()]
        presents = [n for n in NOMS if all(fichier(n, i).is_file() for i in IMAGES)]
        with ThreadPoolExecutor(2) as ex:
            cls.m = dict(zip(presents, ex.map(_mesurer, presents)))

    def chaque(self, controle, sauf=()):
        """Applique le contrôle à chaque matière ; un échec n'empêche pas les suivants et porte le nom de la matière."""
        for nom, m in self.m.items():
            if nom not in sauf:
                with self.subTest(matiere=nom):
                    controle(nom, m)

    def test_presence(self):
        self.assertEqual(self.manquent, [])
        self.assertEqual([p.name for p in TEXTURES.glob(".T_AEL_*.tmp")], [], "un fichier provisoire traîne")

    def test_tailles(self):
        def controle(nom, m):
            c = 2048 if nom in GRANDES else 1024
            self.assertEqual(m["tailles"], [(c, c)] * 3)
            self.assertEqual(m["modes"], ["RGB"] * 3)
        self.chaque(controle)

    def test_raccord(self):
        """L'écart entre bords opposés ne dépasse pas l'écart moyen entre pixels voisins. Un atlas ne se répète pas."""
        self.chaque(lambda nom, m: self.assertLessEqual(m["raccord"], 1.0, m["ou"]), sauf=("enseignes",))

    def test_couleur_moyenne(self):
        """À 5 % près de la couleur de secours, canal par canal."""
        def controle(nom, m):
            vise = np.array([int(MATIERES[nom]["secours"][i:i + 2], 16) for i in (1, 3, 5)])
            self.assertLessEqual(float(np.abs(m["moyenne"] / vise - 1).max()), 0.05, f"{m['moyenne'].round(1)} au lieu de {vise}")
        self.chaque(controle, sauf=("enseignes",))

    def test_atlas(self):
        """Laque indigo, cadrans d'ivoire et bord de laiton ne peuvent pas donner ensemble la moyenne de secours : on contrôle la laque
        elle-même, et que le métal s'arrête au laiton."""
        m = self.m["enseignes"]
        self.assertLessEqual(float(np.abs(m["laque"] - np.array([0x1E, 0x2A, 0x44])).max()), 14, m["laque"])
        self.assertTrue(0.10 < m["laiton"] < 0.60, m["laiton"])

    def test_valeurs(self):
        def controle(nom, m):
            self.assertGreaterEqual(m["bornes"][0], 25)
            self.assertLessEqual(m["bornes"][1], 245)
        self.chaque(controle)

    def test_presque_blanches(self):
        for nom in ("tuile", "tuile_rang", "toile"):
            with self.subTest(matiere=nom):
                self.assertGreater(self.m[nom]["moyenne"].min(), 195)
                self.assertLess(np.ptp(self.m[nom]["moyenne"]), 21)

    def test_relief_norme(self):
        def controle(nom, m):
            self.assertGreater(m["norme"][0], 0.98)
            self.assertLess(m["norme"][1], 1.02)
            self.assertGreater(m["face"], 0.0, "une normale regarde derrière")
            self.assertLess(m["penche"], 0.06, "la surface entière penche")
            self.assertGreater(m["pente"], 0.8, "relief plat")
        self.chaque(controle)

    def test_vert_inverse(self):
        """DirectX : les deux pentes dérivent d'une même hauteur quand on lit le vert vers le bas de l'image, pas vers le haut."""
        self.chaque(lambda nom, m: self.assertLess(m["relief"][0], 0.5 * m["relief"][1]))

    def test_creux_sombres(self):
        """Les creux du relief sont bien les creux de l'occlusion : rien n'est retourné. Ce qui luit n'a pas d'ombre dans ses creux."""
        def controle(nom, m):
            if m["relief"][2] is not None and not MATIERES[nom].get("emission"):
                self.assertGreater(m["relief"][2], 0.08)
        self.chaque(controle)

    def test_metal_et_rugosite(self):
        def controle(nom, m):
            d = MATIERES[nom]
            self.assertAlmostEqual(m["orm"][2], d.get("metal", 0.0), delta=0.05)
            self.assertAlmostEqual(m["orm"][1], d["rugosite"], delta=0.03)
        self.chaque(controle, sauf=("enseignes",))

    def test_fil_selon_u(self):
        """Le fil suit U : on change moins en avançant le long de U qu'en le traversant."""
        for nom in FIL_SELON_U:
            with self.subTest(matiere=nom):
                self.assertLess(self.m[nom]["grain1"], 0.85 * self.m[nom]["grain0"])

    def test_pas_de_lumiere_cuite(self):
        self.chaque(lambda nom, m: self.assertLess(m["cuite"], 0.25), sauf=("enseignes",))


if __name__ == "__main__":
    unittest.main()
