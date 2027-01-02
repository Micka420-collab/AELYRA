"""Les musiques rangées pour le jeu : même son, mêmes longueurs que la table du chef, des marges qui ne s'entendent jamais, et personne d'oublié."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import soundfile as sf

ICI = Path(__file__).resolve()
sys.path[:0] = [str(ICI.parent), str(ICI.parents[2] / 'tools')]
import petit_lot as lot  # noqa: E402
from audio import ranger, tables  # noqa: E402

M = tables.MARGE


class Lot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._t.cleanup)
        cls.maitres, cls.jeu = lot.maitres(Path(cls._t.name) / 'maitres'), Path(cls._t.name) / 'jeu'
        cls.rendu = ranger.ranger([cls.maitres / 'pre', cls.maitres / 'scene'], cls.jeu, 2, cls.maitres / 'table.json')

    def lire(self, nom):
        return sf.read(str(self.jeu / 'Sons' / f'{nom}.flac'), dtype='int16', always_2d=True)[0]

    def test_une_boucle_se_lit_en_rond(self):
        for couche in ('fond', 'chant'):
            y = self.lire(f'pre_calme_{couche}')
            self.assertEqual(len(y), lot.BOUCLE + 2 * M)
            corps = y[M:M + lot.BOUCLE]
            np.testing.assert_array_equal(y[:M], corps[-M:], 'avant la boucle, sa propre fin')
            np.testing.assert_array_equal(y[M + lot.BOUCLE:], corps[:M], 'après la boucle, son propre début')
            x = sf.read(str(self.maitres / f'pre/pre_calme_{couche}.wav'), always_2d=True)[0]
            self.assertLessEqual(np.abs(corps / 32768 - x).max(), 1.5 / 32768)

    def test_le_reste_attend_dans_le_silence(self):
        y = self.lire('gong')
        self.assertEqual(len(y), lot.SIGNAL + 2 * M)
        self.assertFalse(y[:M].any() or y[-M:].any())
        x = sf.read(str(self.maitres / 'pre/gong.flac'), dtype='int16', always_2d=True)[0]
        np.testing.assert_array_equal(y[M + 4096:-M], x[4096:], 'un maître déjà en 16 bits passe tel quel')
        self.assertFalse(y[M:M + 4096].any(), 'ce qui n\'est que du bruit de dispersion redevient du silence')

    def test_une_scene_n_a_pas_de_marge(self):
        for p in lot.PISTES:
            np.testing.assert_array_equal(self.lire(f'grande_scene_{p}'), sf.read(str(self.maitres / f'scene/grande_scene_{p}.wav'), dtype='int16', always_2d=True)[0])

    def test_la_table_dit_vrai(self):
        d = json.loads((self.jeu / 'Musiques.json').read_text(encoding='utf-8'))
        self.assertEqual(d, self.rendu)
        self.assertEqual(set(d['sons']), {n for p in lot.TABLE['pieces'] for n in p['couches'].values()})
        for nom, s in d['sons'].items():
            o = (self.jeu / 'Sons' / f'{nom}.flac').read_bytes()
            self.assertEqual(hashlib.sha256(o).hexdigest(), s['sha256'])
            self.assertEqual(o[26:42].hex(), s['md5_son'], "l'empreinte que tout lecteur de FLAC peut refaire")
            self.assertEqual((s['marge'], s['boucle']), (0 if nom.startswith('grande') else M, nom.startswith('pre')))
            self.assertEqual(s['crete'], np.abs(self.lire(nom).astype(int)).max())
        self.assertNotIn(Path(self._t.name).name, json.dumps(d), "aucun chemin de la machine qui l'a rangé")

    def test_chacun_est_credite(self):
        notice = (self.jeu / 'CREDITS.md').read_text(encoding='utf-8')
        self.assertEqual(notice.count(lot.CREDIT['titre']), 1, 'une fois, même si trois pièces s\'en servent')
        self.assertIn('Crédit obligatoire', notice)

    def test_deux_fois_le_meme_fichier(self):
        encore = ranger.ranger([self.maitres / 'pre', self.maitres / 'scene'], self.jeu.parent / 'encore', 1, self.maitres / 'table.json')
        self.assertEqual(encore, self.rendu)


class Refus(unittest.TestCase):
    """Un seul maître qui ne va pas, et rien n'est écrit."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.maitres, self.jeu = lot.maitres(Path(t.name) / 'maitres'), Path(t.name) / 'jeu'

    def refuse(self, attendu):
        with self.assertRaisesRegex(ranger.Refuse, attendu):
            ranger.ranger([self.maitres / 'pre', self.maitres / 'scene'], self.jeu, 1, self.maitres / 'table.json')
        self.assertFalse(self.jeu.exists())

    def test_une_boucle_trop_courte_d_un_echantillon(self):
        sf.write(str(self.maitres / 'pre/pre_calme_chant.wav'), lot.son(lot.BOUCLE - 1, 1), lot.SR, subtype='PCM_24')
        self.refuse(f'pre_calme_chant : {lot.BOUCLE - 1} échantillons, la table en veut {lot.BOUCLE}')

    def test_tous_les_defauts_d_un_coup(self):
        (self.maitres / 'pre/gong.flac').unlink()
        sf.write(str(self.maitres / 'scene/grande_scene_piste3.wav'), lot.son(lot.SCENE, 1)[:, 0], lot.SR)
        self.refuse(r'(?s)gong : aucun maître.*grande_scene_piste3 : 48000 Hz et 1 voies')

    def test_deux_maitres_du_meme_nom(self):
        sf.write(str(self.maitres / 'scene/gong.wav'), lot.son(lot.SIGNAL, 1), lot.SR)
        self.refuse('gong : deux maîtres du même nom')

    def test_un_son_sans_auteur(self):
        (self.maitres / 'pre/gong.json').write_text('{"titre": "Le gong", "credits": []}', encoding='utf-8')
        self.refuse('gong : aucune fiche avec ses crédits')


class Vraie(unittest.TestCase):
    def test_la_marge_du_jeu(self):
        d = json.loads(tables.FICHIER.read_text(encoding='utf-8'))
        self.assertEqual(d['marge'], M)
        for p in d['pieces']:
            if 'echantillons' in p:
                self.assertGreater(p['echantillons'], 2 * M, p['id'])


if __name__ == '__main__':
    unittest.main()
