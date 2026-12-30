"""Chaîne des feuillages avec des feuilles de synthèse. L'essai complet demande le module bpy (Blender)."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

try:
    from PIL import Image, ImageDraw, ImageStat
except ImportError:
    raise unittest.SkipTest('Pillow absent')

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import aelyra_assets as a  # noqa: E402
import lot_feuillages as f  # noqa: E402
import lot_modeles as m  # noqa: E402


def archive(cle='LeafSet999', cote=600):
    opacite, couleur = Image.new('L', (cote, cote)), Image.new('RGB', (cote, cote), (0, 0, 0))
    for k in range(9):
        x, y = k % 3 * cote // 3, k // 3 * cote // 3
        ImageDraw.Draw(opacite).ellipse((x + 50, y + 20, x + 150, y + 180), fill=255)
        ImageDraw.Draw(couleur).rectangle((x, y, x + 200, y + 200), fill=(60 + 15 * k, 140, 40))
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, 'w') as z:
        for nom, image in dict(Color=couleur, Opacity=opacite, Roughness=Image.new('L', (cote, cote), 128),
                               NormalGL=Image.new('RGB', (cote, cote), (128, 128, 255))).items():
            t = io.BytesIO()
            image.save(t, 'PNG')
            z.writestr(f'{cle}_2K-PNG_{nom}.png', t.getvalue())
    return tampon.getvalue()


class Pieces(unittest.TestCase):
    def test_boites(self):
        b = f.boites(f.extraire(archive(), 'LeafSet999')['Opacity'])
        self.assertEqual(len(b), 9)
        self.assertEqual(b[0], [44, 14, 157, 187])
        with self.assertRaises(a.Erreur):
            f.boites(Image.new('L', (600, 600)))

    def test_teinte_rouge(self):
        c = f.extraire(archive(), 'LeafSet999')
        r, v, b = ImageStat.Stat(f.teinter(c['Color'], c['Opacity'], [[52, 7, 9], [158, 26, 20], [226, 92, 40]]), c['Opacity']).mean
        self.assertGreater(r, 2 * v)
        self.assertGreater(r, 2 * b)

    def test_couleur_prolongee_sans_toucher_aux_feuilles(self):
        image, alpha = Image.new('RGB', (64, 64)), Image.new('L', (64, 64))
        image.paste((200, 30, 20), (20, 20, 40, 40))
        alpha.paste(255, (20, 20, 40, 40))
        r = f.etendre(image, alpha)
        self.assertEqual(r.getpixel((30, 30)), (200, 30, 20))
        self.assertGreater(r.getpixel((0, 0))[0], 150)

    def test_archive_modifiee_refusee(self):
        x = archive()
        spec = dict(modeles=dict(X=dict(source='LeafSet999', zip=dict(bytes=len(x), sha256='0' * 64))))
        with tempfile.TemporaryDirectory() as t, self.assertRaises(a.Erreur):
            f.sources(spec, Path(t), lire=lambda *_: x)
        self.assertRaises(KeyError, f.extraire, x, 'Autre')


class Chaine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if importlib.util.find_spec('bpy') is None:
            raise unittest.SkipTest('bpy absent')
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.d, x = Path(tmp.name), archive()
        reel = json.loads((ICI.parent / 'lots/feuillages-01.json').read_text(encoding='utf-8'))
        cls.spec = dict(lot='essai', cote=512, modeles={n: dict(reel['modeles'][n], source='LeafSet999', zip=dict(
            bytes=len(x), sha256=hashlib.sha256(x).hexdigest())) for n in ('ErableRouge', 'Lierre')})
        for n, r in cls.spec['modeles'].items():  # deux dossiers sources distincts
            r['source'] = {'ErableRouge': 'LeafSet999', 'Lierre': 'LeafSet998'}[n]
        y = archive('LeafSet998')
        cls.spec['modeles']['Lierre']['zip'] = dict(bytes=len(y), sha256=hashlib.sha256(y).hexdigest())
        s = cls.d / 'spec.json'
        s.write_text(json.dumps(cls.spec), encoding='utf-8')
        f.sources(cls.spec, cls.d, lire=lambda url, *_: x if '999' in url else y)
        for etape in ('cuire', 'rameaux'):
            taches = [subprocess.Popen([sys.executable, ICI.parent / 'lot_feuillages_blender.py', '--', etape, s, cls.d, n],
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for n in cls.spec['modeles']]
            for t in taches:
                texte = t.communicate(timeout=80)[0]
                if t.returncode:
                    raise AssertionError(texte[-3000:])
            if etape == 'cuire':
                f.finir(cls.spec, cls.d)
        cls.bilan = m.manifeste(cls.spec, cls.d)

    def test_lot_conforme(self):
        self.assertEqual(m.controler(self.spec, self.d), [])

    def test_budget_et_gabarit(self):
        for nom, x in self.bilan['modeles'].items():
            self.assertLessEqual(x['triangles'], 200, nom)
            self.assertFalse(x['nanite'])
        self.assertAlmostEqual(self.bilan['modeles']['SM_Quai_Lierre_8m']['taille_m']['hauteur'], 8, delta=0.4)

    def test_pivots(self):
        for nom, haut in (('SM_Quai_Lierre_3m', True), ('SM_Quai_ErableRouge_A', False)):
            x = m.lire_glb((self.d / f'modeles/{nom}.glb').read_bytes())[nom]
            self.assertLess(abs(x['haut'][1]) if haut else abs(x['bas'][0]), 0.2, nom)

    def test_planche(self):
        def image(genre):
            with Image.open(self.d / f'textures-modeles/T_Quai_ErableRouge_{genre}.png') as i:
                i.load()
                return i
        couleur, normale = image('Couleur'), image('Normale')
        alpha = couleur.getchannel('A')
        self.assertTrue(60 < ImageStat.Stat(alpha).mean[0] < 200)
        self.assertGreater(ImageStat.Stat(normale, alpha.point(lambda v: 255 * (v > 200))).mean[2], 200)
        self.assertEqual(image('ORM').getchannel('B').getextrema(), (0, 0))
        # L'écorce, au bord droit en bas, ne laisse pas passer la lumière.
        self.assertLess(max(ImageStat.Stat(image('Translucidite').crop((490, 275, 510, 500))).mean), 5)


if __name__ == '__main__':
    unittest.main()
