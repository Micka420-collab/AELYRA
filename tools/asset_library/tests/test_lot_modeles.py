# SPDX-License-Identifier: GPL-3.0-or-later
"""Chaîne des modèles avec de fausses sources. L'essai complet demande le module bpy (Blender) ; sinon il est sauté."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

try:
    from PIL import Image
except ImportError:
    raise unittest.SkipTest('Pillow absent')

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import aelyra_assets as a  # noqa: E402
import lot_modeles as m  # noqa: E402


def glb(**objets):
    """GLB minimal : {nom: (triangles, bas, haut, matiere)}. Seul l'en-tête JSON compte pour le contrôle."""
    d = dict(nodes=[], meshes=[], accessors=[], materials=[])
    for nom, (n, bas, haut, matiere) in objets.items():
        k = len(d['accessors'])
        d['accessors'] += [dict(min=bas, max=haut, count=n * 3), dict(count=n * 3)]
        p = dict(attributes=dict(POSITION=k, NORMAL=k, TEXCOORD_0=k), indices=k + 1)
        if matiere:
            p['material'] = len(d['materials'])
            d['materials'].append(dict(name=matiere))
        d['nodes'].append(dict(name=nom, mesh=len(d['meshes'])))
        d['meshes'].append(dict(primitives=[p]))
    return emballer(d)


def emballer(d):
    j = json.dumps(d).encode()
    j += b' ' * (-len(j) % 4)
    return struct.pack('<4sIII4s', b'glTF', 2, 20 + len(j), len(j), b'JSON') + j


class Lecture(unittest.TestCase):
    def test_resume(self):
        r = m.lire_glb(glb(SM_Quai_X_A=(40, [0, 0, 0], [1, 2, 1], 'M')))
        self.assertEqual((r['SM_Quai_X_A']['triangles'], r['SM_Quai_X_A']['haut']), (40, [1, 2, 1]))

    def test_refus(self):
        bon = glb(X=(1, [0, 0, 0], [1, 1, 1], None))
        for mauvais in (b'', bon[:-1], b'xxxx' + bon[4:], emballer(dict(images=[{}])),
                        emballer(dict(nodes=[dict(mesh=0, name='X', scale=[2, 2, 2])]))):
            with self.assertRaises(a.Erreur):
                m.lire_glb(mauvais)

    def test_matieres(self):
        d = lambda *n: dict(materials=[dict(name=x) for x in n])
        self.assertEqual(m.matieres(d('fut_01_barrel01', 'fut_01_glass'), 'fut_01'), ['barrel01', 'glass'])
        self.assertEqual(m.matieres(d('fut_01'), 'fut_01'), [''])
        with self.assertRaises(a.Erreur):
            m.matieres(d('fut_01_../x'), 'fut_01')

    def test_spec_du_quai(self):
        spec = a.lire_json((ICI.parent / 'lots/quai-01-modeles.json').read_bytes())
        for nom, r in spec['modeles'].items():
            self.assertIn(r['genre'], m.TRIANGLES_MAX, nom)
            self.assertTrue(r['objets'] and all(r['objets'].values()), nom)


class Chaine(unittest.TestCase):
    """Sources, Blender, manifeste et contrôle, sur une caisse et deux plantes de synthèse."""
    @classmethod
    def setUpClass(cls):
        if importlib.util.find_spec('bpy') is None:
            raise unittest.SkipTest('bpy absent')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.dossier = Path(cls.tmp.name)
        fabrique = cls.dossier / 'fabrique.py'
        fabrique.write_text('''
import bpy, sys, random
from pathlib import Path
sortie = Path(sys.argv[1])
def vider(): bpy.ops.wm.read_factory_settings(use_empty=True)
def matiere(o, nom):
    o.data.materials.append(bpy.data.materials.get(nom) or bpy.data.materials.new(nom))
vider()
bpy.ops.mesh.primitive_cube_add(size=1, location=(3, 0, 5)); o = bpy.context.object; o.name = 'caisse_01'; o.scale = (.8, .4, .4); matiere(o, 'caisse_01')
bpy.ops.export_scene.gltf(filepath=str(sortie / 'caisse_01.gltf'), export_format='GLTF_SEPARATE')
vider()
h = random.Random(1)
for x in (0, .5):
    bpy.ops.mesh.primitive_cylinder_add(radius=.01, depth=.5, location=(x, 0, .25), vertices=6); matiere(bpy.context.object, 'plante_01')
    for i in range(60):
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4, size=.05, location=(x + h.uniform(-.1, .1), h.uniform(-.1, .1), h.uniform(.1, .5)), rotation=(h.random(), h.random(), 0)); matiere(bpy.context.object, 'plante_01')
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.join(); bpy.context.object.name = 'plante_01'
bpy.ops.export_scene.gltf(filepath=str(sortie / 'plante_01.gltf'), export_format='GLTF_SEPARATE')
''', encoding='utf-8')
        subprocess.run([sys.executable, fabrique, cls.dossier], check=True, capture_output=True, timeout=90)
        cls.reseau = {}
        for cle in ('caisse_01', 'plante_01'):
            def x(nom, donnees, genre):
                url = f'https://dl.polyhaven.org/{genre}/{nom}'
                cls.reseau[url] = donnees
                return dict(url=url, size=len(donnees), md5=hashlib.md5(donnees).hexdigest())
            gltf = x(cle + '_2k.gltf', (cls.dossier / f'{cle}.gltf').read_bytes(), 'gltf')
            gltf['include'] = {cle + '.bin': x(cle + '.bin', (cls.dossier / f'{cle}.bin').read_bytes(), 'bin')}
            api = dict(gltf={'2k': dict(gltf=gltf)})
            for genre in ('Diffuse', 'nor_dx', 'arm') + (('Alpha',) if cle == 'plante_01' else ()):
                image = Image.new('L' if genre == 'Alpha' else 'RGB', (m.COTE, m.COTE), 255 if genre == 'Alpha' else (128, 128, 255))
                if genre == 'Alpha':
                    image.paste(0, (0, 0, 700, m.COTE))
                ext, tampon = ('png' if genre == 'Alpha' else 'jpg'), io.BytesIO()
                image.save(tampon, 'PNG' if ext == 'png' else 'JPEG')
                api[genre] = {'2k': {ext: x(f'{cle}_{genre}.{ext}', tampon.getvalue(), 'cartes')}}
            cls.reseau['https://api.polyhaven.com/files/' + cle] = json.dumps(api).encode()
        base = dict(gain=[1, 1, 1], saturation=1, usage='essai')
        cls.spec = dict(lot='essai', modeles=dict(
            Caisse=dict(base, source='caisse_01', genre='opaque', objets=dict(A=['*'])),
            Plante=dict(base, source='plante_01', genre='feuillage', objets={'': ['*']}, separer=2, triangles_max=1500)))
        chemin = cls.dossier / 'spec.json'
        chemin.write_text(json.dumps(cls.spec), encoding='utf-8')
        m.sources(cls.spec, cls.dossier, lire=lambda url, limite, hotes=None: cls.reseau[url])
        r = subprocess.run([sys.executable, ICI.parent / 'lot_modeles_blender.py', '--', chemin, cls.dossier],
                           capture_output=True, text=True, timeout=110)
        if r.returncode:
            raise AssertionError(r.stdout[-2000:] + r.stderr[-3000:])
        cls.bilan = m.manifeste(cls.spec, cls.dossier)

    def test_lot_conforme(self):
        self.assertEqual(m.controler(self.spec, self.dossier), [])

    def test_echelle_pivot_et_collision(self):
        c = self.bilan['modeles']['SM_Quai_Caisse_A']
        self.assertEqual(c['taille_m'], dict(largeur=.8, hauteur=.4, profondeur=.4))
        self.assertEqual(c['collisions'], ['UCX_SM_Quai_Caisse_A_00'])
        self.assertTrue(c['nanite'])

    def test_plantes_separees_et_allegees(self):
        for lettre in 'AB':
            n = [self.bilan['modeles'][f'SM_Quai_Plante_{lettre}{s}']['triangles'] for s in ('', '_LOD1', '_LOD2')]
            self.assertEqual(n, sorted(set(n), reverse=True))
            self.assertLessEqual(n[0], 1500)
            self.assertLess(self.bilan['modeles'][f'SM_Quai_Plante_{lettre}']['taille_m']['largeur'], .4)

    def test_apercus(self):
        for nom in ('Caisse', 'Plante'):
            self.assertGreater((self.dossier / f'apercus/modele-{nom}.jpg').stat().st_size, 2000)

    def test_alteration_detectee(self):
        chemin = self.dossier / 'modeles/SM_Quai_Caisse_A.glb'
        avant = chemin.read_bytes()
        self.addCleanup(chemin.write_bytes, avant)
        chemin.write_bytes(avant + b' ')
        self.assertTrue(any('modifié' in e for e in m.controler(self.spec, self.dossier)))


if __name__ == '__main__':
    unittest.main()
