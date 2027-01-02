"""La page d'écoute : chaque son rangé y a sa place, aucune boucle n'est coupée, aucun crédit dû ne manque.

Dépendances : numpy, scipy, soundfile, soxr. Ni ffmpeg ni Pillow : ils ne servent qu'à fabriquer les bandes et les images.
"""
import importlib.util, json, pathlib, re, shutil, subprocess, tempfile, unittest
from unittest import mock

import numpy as np

ICI = pathlib.Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location('sons_ecoute_preparer', ICI / 'ecoute' / 'preparer.py')
page = importlib.util.module_from_spec(_s)
_s.loader.exec_module(page)
SR = page.SR
GABARIT = (ICI / 'ecoute' / 'index.html').read_text(encoding='utf-8')


class Familles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lieux = page.definitions()
        cls.rang = {l['dossier']: l['sons'] for l in json.loads((ICI / 'provenance.json').read_text(encoding='utf-8'))['lots']}

    def test_chaque_son_range_a_sa_place_sur_la_page(self):
        dossiers = [l['dossier'] for l in self.lieux if 'dossier' in l]
        self.assertEqual(sorted(dossiers), sorted(d for d in self.rang if not d.startswith('originaux/')))
        for l in self.lieux:
            if 'dossier' not in l: continue
            with self.subTest(lieu=l['id']):
                places = page.repartir(l, self.rang[l['dossier']])
                self.assertEqual(set(places), {f['id'] for f in l['familles']})
                self.assertLessEqual(len(self.rang[l['dossier']]) - sum(map(len, places.values())), len(l.get('hors', {})))

    def test_chaque_prise_entiere_citee_existe(self):
        for l in self.lieux:
            for f in l.get('familles', []):
                if 'original' not in f: continue
                with self.subTest(famille=f['id']):
                    depot, _, fichier = f['original'].partition('/')
                    self.assertIn(fichier, {s['fichier'] for s in self.rang['originaux/' + depot]})
                    self.assertTrue(0 <= f['extrait'][0] < f['extrait'][1] <= f['extrait'][0] + 60)

    def test_un_son_oublie_ou_une_famille_vide_arretent_tout(self):
        lieu = {'id': 'essai', 'familles': [{'id': 'porte'}, {'id': 'clef'}], 'hors': {'echo': 'pour le moteur'}}
        sons = [{'fichier': n} for n in ('porte_01.wav', 'porte_02.wav', 'clef_01.wav', 'echo_01.wav')]
        self.assertEqual({k: len(v) for k, v in page.repartir(lieu, sons).items()}, {'porte': 2, 'clef': 1})
        with self.assertRaisesRegex(SystemExit, 'intrus_01.wav'): page.repartir(lieu, [*sons, {'fichier': 'intrus_01.wav'}])
        with self.assertRaisesRegex(SystemExit, 'clef'): page.repartir(lieu, [s for s in sons if 'clef' not in s['fichier']])
        with self.assertRaisesRegex(SystemExit, 'echo'): page.repartir(lieu, sons[:3])

    def test_la_courte_liste_ouvre_la_page_et_reste_courte(self):
        premier = self.lieux[0]
        self.assertTrue(15 <= len(premier['reprend']) <= 20)
        for lieu in ('port-Pas_', 'combat-', 'forge-', 'port-Ressac_'):
            self.assertTrue(any(c.startswith(lieu) for c in premier['reprend']), lieu)

    def test_une_liste_fausse_est_refusee(self):
        a = {'id': 'a', 'familles': [{'id': 'x'}, {'id': 'y'}]}
        self.assertEqual(len(page.verifier([a, {'id': 'b', 'reprend': ['a-x', 'a-y']}])), 2)
        for faux in ([a, {'id': 'b', 'reprend': ['a-z']}], [a, {'id': 'b', 'reprend': ['a-x', 'a-x']}], [a, a]):
            with self.assertRaises(SystemExit): page.verifier(faux)

    def test_chaque_famille_dit_ce_que_c_est(self):
        for l in self.lieux:
            self.assertTrue(l['nom'] and l['invite'], l['id'])
            for f in l.get('familles', []):
                with self.subTest(famille=f"{l['id']}-{f['id']}"): self.assertTrue(f['nom'].strip() and f['ou'].strip())


class Bande(unittest.TestCase):
    def test_chaque_prise_est_a_la_place_annoncee(self):
        prises = [np.full((int(d * SR), v), n) for d, v, n in ((.25, 1, .1), (.5, 2, .2), (.4, 1, .3))]
        bande, places = page.assembler(prises, False)
        self.assertEqual(bande.shape[1], 2)
        masque = np.zeros(len(bande), bool)
        for (debut, duree), p in zip(places, prises):
            a = round(debut * SR)
            self.assertAlmostEqual(duree, len(p) / SR, delta=1e-4)
            np.testing.assert_array_equal(bande[a:a + len(p)], np.broadcast_to(p[0, 0], (len(p), 2)))
            masque[a:a + len(p)] = True
        self.assertEqual(np.abs(bande[~masque]).max(), 0, 'seul du silence sépare les prises')
        self.assertGreaterEqual(places[1][0] - sum(places[0]), .33)

    def test_une_boucle_tourne_sans_raccord_ou_que_la_lecture_commence(self):
        x = np.random.default_rng(7).normal(0, .1, (2 * SR, 2))
        bande, [[marge, duree]] = page.assembler([x], True)
        a, n = round(marge * SR), round(duree * SR)
        np.testing.assert_array_equal(bande[a:a + n], x)
        for retard in (-a, -1105, 0, 1105, a - 1):      # le retard d'un décodeur MP3 déplace les deux bornes ensemble
            d = a + retard
            np.testing.assert_array_equal(bande[d:d + 8], bande[d + n:d + n + 8] if d + n + 8 <= len(bande) else x[d - a + np.arange(8)])

    def test_un_seul_gain_par_famille_et_jamais_de_saturation(self):
        t = np.arange(SR // 2) / SR
        fort = (.5 * np.sin(2 * np.pi * 800 * t) * np.exp(-8 * t))[:, None]
        g = page.gain_de([fort, fort / 4], False)
        self.assertAlmostEqual(g, page.gain_de([fort], False), places=6, msg='la prise la plus forte décide')
        y = fort * 10 ** (g / 20)
        self.assertLessEqual(page.crete_vraie(y), page.CRETE + 1e-6)
        self.assertLessEqual(page.courte(y), page.FORT + 1e-6)

    def test_un_coup_tres_pointu_est_retenu_par_sa_crete(self):
        """Un claquement d'un millième de seconde se lit très bas : viser la sonie seule le ferait saturer."""
        sec = np.zeros((SR // 2, 1)); sec[100:148, 0] = .5 * np.hanning(48)
        y = sec * 10 ** (page.gain_de([sec], False) / 20)
        self.assertAlmostEqual(page.crete_vraie(y), page.CRETE, delta=.01)
        self.assertLess(page.courte(y), page.FORT)

    def test_un_bruit_continu_se_lit_plus_bas_qu_un_coup(self):
        x = np.random.default_rng(8).normal(0, .05, (14 * SR, 1))
        self.assertAlmostEqual(page.integree(x * 10 ** (page.gain_de([x], True) / 20)), page.FOND, delta=.1)

    def test_le_grave_est_en_bas_et_l_aigu_en_haut(self):
        t = np.arange(SR) / SR
        for hz, moitie in ((120, 'bas'), (9000, 'haut')):
            v = page.dessiner((.3 * np.sin(2 * np.pi * hz * t))[:, None], 200)
            self.assertEqual(v.shape, (300, 200, 3))
            rang = int(v.sum(axis=(1, 2)).argmax())
            self.assertTrue(rang > 200 if moitie == 'bas' else rang < 100, (hz, rang))


class Credits(unittest.TestCase):
    def test_chaque_couche_est_citee_une_fois(self):
        q = lambda a, p, s='bsd': dict(auteur=a, titre='T ' + a, licence='CC0-1.0', licence_url='https://creativecommons.org/publicdomain/zero/1.0/', page=p, source=s)
        sons = [q('A', 'https://a/1') | {'couches': [q('A', 'https://a/1'), q('B', 'https://b/1')]}, q('A', 'https://a/1'), q('C', 'https://zenodo.org/records/1193957', 'vocalset')]
        self.assertEqual([(c[0], c[1]) for c in page.credits(sons)], [('A', 'T A'), ('B', 'T B'), ('C', 'VocalSet')])

    def test_la_licence_d_une_prise_entiere_se_lit_comme_les_autres(self):
        f = lambda l, u='https://creativecommons.org/', p='https://archive.org/': page.licence_courte({'licence': l, 'licence_url': u, 'page': p})['licence']
        self.assertEqual([f('CC0 1.0'), f('CC BY 4.0'), f('Domaine public (PDM 1.0)'), f('CC-BY-3.0')], ['CC0-1.0', 'CC-BY-4.0', 'PDM-1.0', 'CC-BY-3.0'])
        self.assertEqual(f('Domaine public des États-Unis', p='https://www.nps.gov/yell/'), 'Domaine-public-NPS')


class Gabarit(unittest.TestCase):
    def composer(self, lieux, musique=''):
        d = tempfile.TemporaryDirectory(prefix='page-ecoute-'); self.addCleanup(d.cleanup)
        s = pathlib.Path(d.name)
        (s / 'donnees.json').write_text(json.dumps({'marge': .25, 'lieux': lieux}, ensure_ascii=False), encoding='utf-8')
        with mock.patch.dict('os.environ', {'AELYRA_PAGE_MUSIQUE': musique}): page.composer(s)
        return (s / 'index.html').read_text(encoding='utf-8')

    PIEGE = 'Porte </script><script>alert(1)</script>'
    def lieux(self):
        c = lambda a, l, u, p: [a, 'Une <b>porte</b>', l, u, p]
        return [{'id': 'a', 'nom': 'A', 'invite': '', 'familles': [{'id': 'a-x', 'nom': self.PIEGE, 'ou': '', 'prises': [[0, 1]], 'duree': 1, 'octets': 1, 'credits': [
            c('Dû & <i>Fils</i>', 'CC-BY-4.0', 'https://creativecommons.org/licenses/by/4.0/', 'https://freesound.org/s/1/'),
            c('Offert', 'CC0-1.0', 'https://creativecommons.org/publicdomain/zero/1.0/', 'https://freesound.org/s/2/')]}]}]

    def test_un_titre_ne_peut_pas_ouvrir_une_balise(self):
        t = self.composer(self.lieux())
        self.assertEqual(t.count('<script'), GABARIT.count('<script'))
        bloc = re.search(r'<script type="application/json" id="donnees">(.*?)</script>', t, re.S)[1]
        self.assertEqual(json.loads(bloc)['lieux'][0]['familles'][0]['nom'], self.PIEGE)
        self.assertNotIn('<i>Fils', t)

    def test_les_credits_dus_sont_ecrits_sur_la_page(self):
        t = self.composer(self.lieux())
        corps = t[:t.index('id="donnees"')]
        self.assertIn('Dû &amp; &lt;i&gt;Fils&lt;/i&gt;', corps)
        self.assertIn('https://creativecommons.org/licenses/by/4.0/', corps)
        self.assertNotIn('Offert', corps)

    def test_l_adresse_privee_de_la_musique_ne_vient_que_du_dehors(self):
        self.assertNotIn('claude.ai', GABARIT + (ICI / 'ecoute' / 'familles.json').read_text(encoding='utf-8') + (ICI / 'ecoute' / 'preparer.py').read_text(encoding='utf-8'))
        self.assertNotIn('Musique d’AELYRA', self.composer(self.lieux()))
        self.assertIn('href="https://exemple.fr/m?a=1&amp;b=2"', self.composer(self.lieux(), 'https://exemple.fr/m?a=1&b=2'))
        for faux in ('http://exemple.fr/', 'javascript:alert(1)'):
            with self.assertRaises(SystemExit): self.composer(self.lieux(), faux)

    def test_rien_d_autre_que_les_lettres_ne_vient_d_un_autre_site(self):
        self.assertEqual(set(re.findall(r'(?:src|href)="(https?://[^/"]+)', GABARIT)), {'https://fonts.googleapis.com', 'https://fonts.gstatic.com'})
        for interdit in ('innerHTML', 'outerHTML', 'insertAdjacentHTML', 'document.write', 'eval('): self.assertNotIn(interdit, GABARIT)

    def test_la_ponctuation_francaise_ne_reste_pas_seule_en_debut_de_ligne(self):
        self.assertEqual(page.typographier("« L'eau » : prête ?"), '«\u00a0L’eau\u00a0»\u00a0: prête\u00a0?')

    @unittest.skipUnless(shutil.which('node'), 'node est absent')
    def test_le_script_de_la_page_se_lit_sans_faute(self):
        script = re.findall(r'<script>(.*?)</script>', GABARIT, re.S)
        self.assertEqual(len(script), 1)
        z = subprocess.run(['node', '--check', '-'], input=script[0], capture_output=True, text=True)
        self.assertEqual(z.returncode, 0, z.stderr)


if __name__ == '__main__':
    unittest.main()
