"""Textures de synthèse et faux téléchargements : aucun accès réseau."""
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

try:
    from PIL import Image
except ImportError:
    raise unittest.SkipTest('Pillow absent')

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import aelyra_assets as a  # noqa: E402
import lot_textures as t  # noqa: E402

N = 128


def carte(genre, teinte):
    """Rainures espacées de 32 pixels, donc raccordables. Le relief est à zéro dans les rainures."""
    if genre == 'Displacement':
        image = Image.new('I;16', (N, N))
        image.putdata([500 if x % 32 < 4 else 40000 + 37 * (x % 32) for y in range(N) for x in range(N)])
        return image
    valeur = {'Diffuse': teinte, 'nor_dx': (128, 128, 255), 'arm': (250, 160, 0)}[genre]
    return Image.new('RGB', (N, N), valeur)


class Lot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dossier = Path(tmp.name)
        for nom, valeur in (('PIXELS', {'2k': N, '4k': N}),):
            p = mock.patch.object(t, nom, valeur)
            p.start()
            self.addCleanup(p.stop)
        self.reseau, self.appels = {}, []
        for cle, teinte in (('bois', (150, 120, 90)), ('vert', (60, 120, 30))):
            api = {}
            for genre, ext in t.CARTES.values():
                tampon = io.BytesIO()
                carte(genre, teinte).save(tampon, 'PNG' if ext == 'png' else 'JPEG', **({} if ext == 'png' else dict(quality=100)))
                url = f'https://dl.polyhaven.org/{cle}/{cle}_{genre}.{ext}'
                self.reseau[url] = tampon.getvalue()
                x = dict(url=url, size=len(tampon.getvalue()), md5=hashlib.md5(tampon.getvalue()).hexdigest())
                api[genre] = {d: {ext: x} for d in ('2k', '4k')}
            self.reseau['https://api.polyhaven.com/files/' + cle] = json.dumps(api).encode()
        base = dict(source='bois', definition='4k', carreau_m=2, relief_conseille_m=.01, gain=[1, 1, 1], saturation=1, usage='essai')
        self.spec = dict(lot='essai', textures=dict(Sec=base, Mousse=dict(base, mousse=dict(
            source='vert', repetitions=2, gain=[1, 1, 1], saturation=1, creux=[.02, .2], etendue_px=2, humidite=.5, rugosite=.5))))

    def lire(self, url, limite, hotes=None):
        self.appels.append(url)
        return self.reseau[url]

    def preparer(self):
        t.preparer(self.spec, self.dossier, lire=self.lire)

    def test_lot_conforme_et_reprise_sans_telechargement(self):
        self.preparer()
        self.assertEqual(t.controler(self.spec, self.dossier), [])
        n = len(self.appels)
        self.preparer()
        self.assertEqual(len(self.appels), n)

    def test_mousse_dans_les_joints_seulement(self):
        self.preparer()
        lire = lambda c: Image.open(self.dossier / 'textures' / f'T_Quai_Mousse_{c}.png')
        couleur, orm = lire('Couleur'), lire('ORM')
        joint, planche = couleur.getpixel((2, 60)), couleur.getpixel((18, 60))
        self.assertGreater(joint[1], joint[0] * 1.5)
        self.assertAlmostEqual(planche[0], 75, delta=3)
        self.assertGreater(orm.getpixel((2, 60))[1], 220)
        self.assertAlmostEqual(orm.getpixel((18, 60))[1], 80, delta=4)
        self.assertEqual(lire('Hauteur').tobytes(), Image.open(self.dossier / 'textures/T_Quai_Sec_Hauteur.png').tobytes())

    def test_relief_livre_en_couleur(self):
        url = next(u for u in self.reseau if u.endswith('bois_Displacement.png'))
        tampon = io.BytesIO()
        Image.new('RGB', (N, N), (90, 90, 90)).save(tampon, 'PNG')
        manifeste = 'https://api.polyhaven.com/files/bois'
        self.reseau[manifeste] = self.reseau[manifeste].replace(
            hashlib.md5(self.reseau[url]).hexdigest().encode(), hashlib.md5(tampon.getvalue()).hexdigest().encode()).replace(
            f'"size": {len(self.reseau[url])}'.encode(), f'"size": {len(tampon.getvalue())}'.encode())
        self.reseau[url] = tampon.getvalue()
        self.preparer()
        self.assertEqual(Image.open(self.dossier / 'textures/T_Quai_Sec_Hauteur.png').mode, 'L')

    def test_telechargement_altere(self):
        url = next(u for u in self.reseau if u.endswith('bois_arm.jpg'))
        self.reseau[url] = self.reseau[url][:-1] + b'x'
        with self.assertRaisesRegex(a.Erreur, 'contenu inattendu'):
            self.preparer()

    def test_nom_de_source_hostile(self):
        self.spec['textures']['Sec']['source'] = '../dehors'
        with self.assertRaises(a.Erreur):
            self.preparer()
        self.assertEqual(self.appels, [])

    def test_defauts_detectes(self):
        self.preparer()
        chemin = self.dossier / 'textures/T_Quai_Sec_Couleur.png'
        degrade = Image.linear_gradient('L').resize((N, N)).convert('RGB')
        degrade.save(chemin)
        self.assertTrue(any('modifié' in e for e in t.controler(self.spec, self.dossier)))
        bilan = json.loads((self.dossier / 'textures.json').read_text(encoding='utf-8'))
        bilan['textures']['Sec']['fichiers']['Couleur']['sha256'] = a.empreinte(chemin)
        (self.dossier / 'textures.json').write_text(json.dumps(bilan), encoding='utf-8')
        (self.dossier / 'textures/intrus.png').write_bytes(b'x')
        erreurs = t.controler(self.spec, self.dossier)
        self.assertTrue(any('raccord visible' in e for e in erreurs), erreurs)
        self.assertTrue(any('non déclaré' in e for e in erreurs), erreurs)

    def test_texture_manquante(self):
        spec = copy.deepcopy(self.spec)
        self.preparer()
        spec['textures']['Autre'] = spec['textures']['Sec']
        self.assertTrue(any('Autre' in e for e in t.controler(spec, self.dossier)))

    def test_flou_raccordable(self):
        image = Image.new('L', (64, 64))
        image.paste(255, (0, 0, 2, 64))
        flou = t.flou_raccord(image, 3)
        self.assertAlmostEqual(flou.getpixel((63, 30)), flou.getpixel((2, 30)), delta=2)

    def test_raccord_repris_sans_toucher_au_centre(self):
        degrade = Image.linear_gradient('L').convert('RGB')
        self.assertGreater(t.defaut_raccord(degrade), t.RACCORD_MAX)
        repris = t.raccorder(degrade, 16)
        self.assertAlmostEqual(repris.getpixel((50, 0))[0], repris.getpixel((50, 255))[0], delta=1)
        self.assertEqual(repris.getpixel((50, 128)), degrade.getpixel((50, 128)))

    def test_normale_redressee(self):
        droite = t.redresser(Image.new('RGB', (8, 8), (150, 100, 240)))
        self.assertEqual(droite.getpixel((3, 3)), (128, 128, 240))

    def test_spec_du_quai(self):
        spec = a.lire_json((ICI.parent / 'lots/quai-01.json').read_bytes())
        for nom, r in spec['textures'].items():
            self.assertIn(r['definition'], ('2k', '4k'))
            self.assertGreater(r['carreau_m'], 0)
            for part in [r] + ([r['mousse']] if 'mousse' in r else []):
                self.assertEqual(len(part['gain']), 3, nom)


if __name__ == '__main__':
    unittest.main()
