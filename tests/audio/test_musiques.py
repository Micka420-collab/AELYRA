"""La pose des musiques dans Unreal, essayée sur un faux éditeur strict (faux_unreal.py), pas sur le vrai moteur."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ICI = Path(__file__).resolve()
sys.path[:0] = [str(ICI.parent), str(ICI.parents[2] / 'tools')]
import petit_lot  # noqa: E402
from audio import ranger  # noqa: E402
from faux_unreal import fabriquer  # noqa: E402

SCRIPT = ICI.parents[2] / 'tools' / 'audio' / 'unreal' / 'musiques.py'
TOUS = {n for p in petit_lot.TABLE['pieces'] for n in p['couches'].values()}


def lancer(u, *arguments, libre=200 * 2 ** 30, **corrections):
    """Le script comme l'éditeur le lance. Rend le module et son journal."""
    with mock.patch.dict(sys.modules, unreal=u):
        plan = importlib.util.spec_from_file_location('musiques_unreal', SCRIPT)
        m = importlib.util.module_from_spec(plan)
        plan.loader.exec_module(m)
        for k, v in corrections.items():
            setattr(m, k, v)
        with mock.patch.object(m.shutil, 'disk_usage', lambda _: SimpleNamespace(free=libre)):
            return m, m.main([str(a) for a in arguments])


class Pose(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.modele = Path(t.name) / 'jeu'
        m = petit_lot.maitres(Path(t.name) / 'maitres')
        ranger.ranger([m / 'pre', m / 'scene'], cls.modele, 2, m / 'table.json')

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.jeu, self.projet = Path(t.name) / 'jeu', Path(t.name) / 'projet'
        shutil.copytree(self.modele, self.jeu)

    def editeur(self, disque=None, sortie=True, **plus):
        """Un éditeur neuf ; `disque` est ce que le précédent a laissé. Les réglages communs y sont déjà posés."""
        u = fabriquer(projet=self.projet, disque=disque, **plus)
        if sortie and disque is None:
            s = u.AssetToolsHelpers.get_asset_tools().create_asset('SMX_Musique', '/Game/Aelyra/Musique/Reglages', u.SoundSubmix, None)
            s._sale = False
        return u

    def rouvrir(self, u):
        """Le même éditeur, relancé : mêmes classes, même disque, un registre qui n'a encore rien lu."""
        v = self.editeur(u.disque)
        for nom in ('SoundWave', 'SoundSubmix', 'SoundWaveLoadingBehavior', 'SoundAssetCompressionType', 'SoundwaveSampleRateSettings', 'VirtualizationMode'):
            setattr(v, nom, getattr(u, nom))
        return v

    def sons(self, u):
        return {c.rsplit('/', 1)[1]: o for c, o in u.disque.items() if '/Jeu/' in c}

    def test_tout_se_pose(self):
        u = self.editeur()
        m, j = lancer(u, self.jeu, LOT=4)
        self.assertEqual((set(j['posé']), j['refusé'], j['différent'], j['en trop']), (TOUS, [], [], []))
        self.assertIn('TOUT Y EST', u.sorti[-1][1])
        sons, lot = self.sons(u), json.loads((self.jeu / 'Musiques.json').read_text(encoding='utf-8'))['sons']
        self.assertEqual(set(sons), TOUS, "ni Cue ni rien d'autre")
        for nom, o in sons.items():
            lu = o.get_editor_property
            self.assertFalse(lu('looping') or o._sale)
            self.assertIs(lu('loading_behavior'), u.SoundWaveLoadingBehavior.FORCE_INLINE)
            self.assertIs(lu('sound_asset_compression_type'), u.SoundAssetCompressionType.RAD_AUDIO)
            self.assertIs(lu('sound_submix_object'), u.disque[m.SORTIE])
            self.assertEqual(o._marques[m.MARQUE], f"1:{lot[nom]['sha256']}")
            self.assertIs(lu('virtualization_mode'), u.VirtualizationMode.PLAY_WHEN_SILENT if nom.startswith('grande') else u.VirtualizationMode.DISABLED)
        self.assertEqual(u.oublies, [4, 4, 4], 'la mémoire est rendue au fur et à mesure')
        self.assertEqual(json.loads((self.projet / 'Saved/Automation/Aelyra-Musiques.json').read_text(encoding='utf-8')), j)

    def test_relance_sans_rien_refaire(self):
        u = self.editeur()
        lancer(u, self.jeu)
        v = self.rouvrir(u)
        self.sons(u)['gong'].set_editor_property('looping', True)
        self.sons(u)['gong']._sale = False
        _, j = lancer(v, self.jeu)
        self.assertEqual((j['posé'], set(j['déjà là']), v.importes, v.enregistres), ([], TOUS, [], []))
        self.assertEqual(j['différent'], ['gong : looping : True au lieu de False'])
        self.assertTrue(self.sons(v)['gong'].get_editor_property('looping'), 'signalé, pas écrasé')
        self.assertIn('INCOMPLET', v.sorti[-1][1])

    def test_le_dossier_partage_a_colle_son_etiquette(self):
        for f in (self.jeu / 'Sons').iterdir():
            petit_lot.etiqueter(f)
        u = self.editeur()
        _, j = lancer(u, self.jeu)
        self.assertEqual((set(j['posé']), j['refusé']), (TOUS, []))

    def test_seul_ce_qui_a_change(self):
        u = self.editeur()
        lancer(u, self.jeu)
        m = petit_lot.maitres(self.jeu.parent / 'maitres')
        petit_lot.sf.write(str(m / 'pre/gong.flac'), petit_lot.son(petit_lot.SIGNAL + 400, 3), petit_lot.SR, subtype='PCM_16')
        ranger.ranger([m / 'pre', m / 'scene'], self.jeu, 1, m / 'table.json')
        v = self.rouvrir(u)
        _, j = lancer(v, self.jeu)
        self.assertEqual((j['posé'], v.importes, j['refusé'], j['différent']), (['gong'], ['gong'], [], []))

    def test_un_fichier_abime_et_rien_n_est_touche(self):
        f = self.jeu / 'Sons/pre_calme_chant.flac'
        o = f.read_bytes()
        for abime, mot in ((o[:-9], 'changé ou coupé'), (o[:5000] + b'\x00' + o[5001:], 'changé ou coupé'), (b'RIFF' + o[4:], "pas un FLAC"), (o[:30], "pas un FLAC"), (b'ID3', "pas un FLAC"), (b'', "pas un FLAC")):
            with self.subTest(mot, taille=len(abime)):
                f.write_bytes(abime)
                u = self.editeur()
                _, j = lancer(u, self.jeu)
                self.assertEqual((u.importes, self.sons(u), u.enregistres), ([], {}, []))
                self.assertRegex(j['refusé'][0], f"RIEN N'A ÉTÉ IMPORTÉ. pre_calme_chant : .*{mot}")
        f.unlink()
        _, j = lancer(self.editeur(), self.jeu)
        self.assertIn('pre_calme_chant : absent', j['refusé'][0])

    def test_une_table_qui_ne_dit_pas_la_verite(self):
        t = self.jeu / 'Musiques.json'
        for avant, apres, attendu in (('"images": 30011', '"images": 30012', 'images 38203 au lieu de 38204'), ('"gong": {', '"../gong": {', 'nom impossible'), ('"schema_version": 1', '"schema_version": 2', 'pas de cette version')):
            with self.subTest(attendu):
                shutil.copy(self.modele / 'Musiques.json', t)
                propre = t.read_text(encoding='utf-8')
                tete, queue = propre.split('"sons"')                  # « gong » nomme une pièce, puis un son
                texte = tete.replace(avant, apres) + '"sons"' + queue.replace(avant, apres, 1) if 'gong' not in avant else tete + '"sons"' + queue.replace(avant, apres)
                self.assertNotEqual(texte, propre)
                t.write_text(texte, encoding='utf-8')
                u = self.editeur()
                _, j = lancer(u, self.jeu)
                self.assertEqual(u.importes, [])
                self.assertIn(attendu, '\n'.join(j['refusé']))

    def test_le_nom_d_un_autre(self):
        """Un son posé à la main, ou autre chose qu'un son, garde sa place."""
        u = self.editeur()
        outils = u.AssetToolsHelpers.get_asset_tools()
        a = outils.create_asset('gong', '/Game/Aelyra/Musique/Jeu', u.SoundWave, None)
        b = outils.create_asset('pre_calme_fond', '/Game/Aelyra/Musique/Jeu', u.SoundAttenuation, None)
        a._sale = b._sale = False
        _, j = lancer(u, self.jeu)
        self.assertEqual(set(j['posé']), TOUS - {'gong', 'pre_calme_fond'})
        self.assertEqual(sorted(x.split(' :')[0] for x in j['refusé']), ['gong', 'pre_calme_fond'])
        self.assertIs(self.sons(u)['gong'], a)
        self.assertEqual(a.get_editor_property('duration'), 0.0)

    def test_un_import_rate_se_refait(self):
        u = self.editeur()
        propre = u.SoundAssetCompressionType
        u.SoundAssetCompressionType = type('SoundAssetCompressionType', (), {'BINK_AUDIO': propre.BINK_AUDIO})      # un moteur qui n'a pas ce format
        m, j = lancer(u, self.jeu, 'gong')
        self.assertEqual(j['posé'], [])
        self.assertIn('gong : sound_asset_compression_type', j['refusé'][0])
        self.assertEqual(self.sons(u)['gong']._marques[m.MARQUE], 'à refaire')
        self.assertFalse(self.sons(u)['gong']._sale, "laissé ouvert, il empêcherait l'éditeur de se fermer")
        u.SoundAssetCompressionType = propre
        _, j = lancer(self.rouvrir(u), self.jeu, 'gong')
        self.assertEqual((j['posé'], j['refusé']), (['gong'], []))

    def test_un_enregistrement_refuse_se_voit(self):
        u = self.editeur(rate=('gong',))
        _, j = lancer(u, self.jeu)
        self.assertEqual(set(j['posé']), TOUS - {'gong'})
        self.assertTrue(any("gong : l'éditeur ne l'a pas enregistré" in x for x in j['refusé']))
        self.assertTrue(any('Jeu/gong : laissé ouvert' in x for x in j['refusé']))

    def test_sans_les_reglages_communs(self):
        u = self.editeur(sortie=False)
        _, j = lancer(u, self.jeu)
        self.assertEqual(set(j['posé']), TOUS)
        self.assertRegex(j['refusé'][0], '^SMX_Musique : absente')

    def test_quelques_pieces(self):
        u = self.editeur()
        _, j = lancer(u, self.jeu, 'pre_calme')
        self.assertEqual((j['posé'], j['en trop']), (['pre_calme_fond', 'pre_calme_chant'], []))
        _, j = lancer(u, self.jeu, 'pre_calme', 'valse')
        self.assertIn('pièces inconnues : valse', j['refusé'][0])

    def test_ce_qui_n_est_plus_dans_le_lot(self):
        u = self.editeur()
        m, _ = lancer(u, self.jeu)
        vieux = u.AssetToolsHelpers.get_asset_tools().create_asset('vieux_chant', m.DOSSIER, u.SoundWave, None)
        u.EditorAssetLibrary.set_metadata_tag(vieux, m.MARQUE, '1:abc')
        vieux._sale = False
        v = self.rouvrir(u)
        _, j = lancer(v, self.jeu)
        self.assertEqual(j['en trop'], ['vieux_chant'])
        self.assertIn('vieux_chant', self.sons(v), 'nommé, pas effacé')

    def test_rien_sans_place_ni_pendant_une_partie(self):
        u = self.editeur()
        _, j = lancer(u, self.jeu, libre=15 * 2 ** 30)
        self.assertRegex(j['refusé'][0], "RIEN N'A ÉTÉ IMPORTÉ. il faut")
        self.assertEqual(u.importes, [])
        u = self.editeur(partie=True)
        _, j = lancer(u, self.jeu)
        self.assertIn('une partie est en cours', j['refusé'][0])
        _, j = lancer(self.editeur())
        self.assertIn('dis-moi où est le dossier', j['refusé'][0])

    def test_arrete_en_route(self):
        u = self.editeur()
        u.annule = lambda: len(u.importes) >= 3
        _, j = lancer(u, self.jeu)
        self.assertEqual((len(j['posé']), len(j['refusé'])), (3, 1))
        self.assertFalse(any(o._sale for o in u.disque.values()))
        _, j = lancer(self.rouvrir(u), self.jeu)
        self.assertEqual((len(j['posé']), len(j['déjà là']), j['refusé']), (len(TOUS) - 3, 3, []))


if __name__ == '__main__':
    unittest.main()
