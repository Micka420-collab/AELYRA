"""La page d'écoute : chaque son rangé y a sa place, aucune boucle n'est coupée, aucun crédit dû ne manque.

Dépendances : numpy, scipy, soundfile, soxr, Pillow. Là où ffmpeg manque, une doublure lit le même flux et écrit le même MP3.
"""
import importlib.util, json, os, pathlib, re, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

import numpy as np
import soundfile as sf
from PIL import Image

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
        dossiers = {l['dossier'] for l in self.lieux if 'dossier' in l}
        self.assertEqual(dossiers, {d for d in self.rang if not d.startswith('originaux/')})
        parts = page.partager(self.lieux, self.rang.__getitem__)
        for d in sorted(dossiers):
            with self.subTest(dossier=d):
                la = [l for l in self.lieux if l.get('dossier') == d]
                for l in la: self.assertEqual(set(parts[l['id']]), {f['id'] for f in l['familles']})
                places = [s['fichier'] for l in la for L in parts[l['id']].values() for s in L]
                self.assertEqual(len(places), len(set(places)), 'un son a deux places')
                hors = tuple(l.get('prefixe', '') + h for l in la for h in l.get('hors', {}))
                self.assertEqual([s['fichier'] for s in self.rang[d] if s['fichier'] not in places and not s['fichier'].startswith(hors or '?')], [])

    def test_une_ligne_peut_reunir_plusieurs_familles_a_tour_de_role(self):
        lieu = {'id': 'essai', 'familles': [{'id': 'souffle', 'reunit': ['inspire', 'expire']}]}
        sons = [{'fichier': f'{n}.wav'} for n in ('expire_01', 'inspire_01', 'inspire_02', 'inspire_03', 'expire_02')]
        self.assertEqual([s['fichier'][:-4] for s in page.repartir(lieu, sons)['souffle']], ['inspire_01', 'expire_01', 'inspire_02', 'expire_02', 'inspire_03'])
        with self.assertRaisesRegex(SystemExit, 'sans aucun son : expire'): page.repartir(lieu, [s for s in sons if 'expire' not in s['fichier']])
        with self.assertRaisesRegex(SystemExit, 'deux fois'): page.repartir({**lieu, 'familles': [*lieu['familles'], {'id': 'inspire'}]}, sons)

    def test_deux_rubriques_se_partagent_un_dossier_et_le_vident_ensemble(self):
        monde, gens = {'id': 'monde', 'dossier': 'h', 'familles': [{'id': 'cloche'}]}, {'id': 'gens', 'dossier': 'h', 'familles': [{'id': 'rire'}], 'hors': {'echo': 'pour le moteur'}}
        sons = [{'fichier': f'{n}.wav'} for n in ('cloche_01', 'rire_01', 'rire_02', 'echo_01')]; lire = lambda d: sons if d == 'h' else self.fail(d)
        P = page.partager([{'id': 'premiers', 'reprend': []}, monde, gens], lire)
        self.assertEqual({k: {f: len(L) for f, L in v.items()} for k, v in P.items()}, {'monde': {'cloche': 1}, 'gens': {'rire': 2}})
        with self.assertRaisesRegex(SystemExit, 'monde et gens : toux_01.wav'): page.partager([monde, gens], lambda d: [*sons, {'fichier': 'toux_01.wav'}])
        for faux in ({**gens, 'prefixe': 'S_'}, {**gens, 'familles': [{'id': 'cloche'}, {'id': 'rire'}]}):
            with self.assertRaisesRegex(SystemExit, 'préfixe différent ou une famille en double'): page.partager([monde, faux], lire)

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


DOUBLURE = """#!{python} -I
# Tient le rôle de ffmpeg là où il manque : les mêmes options, et aucune autre ; le même flux brut ; un vrai MP3, écrit par libsndfile.
import argparse, sys
import numpy as np, soundfile as sf
a = argparse.ArgumentParser(allow_abbrev=False)
for o, v in (('-v', ['error']), ('-f', ['f32le']), ('-ar', ['48000']), ('-ac', ['1', '2']), ('-i', ['-']), ('-c:a', ['libmp3lame']), ('-q:a', ['2'])): a.add_argument(o, choices=v, required=True)
a.add_argument('-y', action='store_true', required=True); a.add_argument('-metadata', action='append', default=[]); a.add_argument('sortie')
o = vars(a.parse_args()); x = np.frombuffer(sys.stdin.buffer.read(), '<f4').reshape(-1, int(o['ac']))
sf.write(o['sortie'], x, 48000, format='MP3', bitrate_mode='VARIABLE', compression_level=.2)
taille = lambda n: bytes(n >> k & 127 for k in (21, 14, 7, 0)); T = b''      # étiquettes ID3v2.4
for m in o['metadata']: cle, v = m.split('=', 1); v = bytes([3]) + v.encode(); T += dict(title=b'TIT2', artist=b'TPE1', copyright=b'TCOP')[cle] + taille(len(v)) + bytes(2) + v
son = open(o['sortie'], 'rb').read(); open(o['sortie'], 'wb').write(b'ID3' + bytes([4, 0, 0]) + taille(len(T)) + T + son)
"""


def ton(hz, duree, sr=SR, niveau=.3):
    return niveau * np.sin(2 * np.pi * hz * np.arange(int(duree * sr)) / sr)


def raie(x):
    """La fréquence la plus forte d'un passage."""
    m = x.mean(axis=1) * np.hanning(len(x))
    return float(np.abs(np.fft.rfft(m, 1 << 17)).argmax() * SR / (1 << 17))


class Fabrique(unittest.TestCase):
    """Trois petits sons fabriqués passent par toute la fabrique : l'extrait d'une prise entière, une boucle, et une famille réduite par « garder »."""
    @classmethod
    def setUpClass(cls):
        d = tempfile.TemporaryDirectory(prefix='fabrique-'); cls.addClassCleanup(d.cleanup); cls.T = pathlib.Path(d.name)
        bin_ = cls.T / 'bin'; bin_.mkdir(); (bin_ / 'ffmpeg').write_text(DOUBLURE.format(python=sys.executable), encoding='utf-8'); (bin_ / 'ffmpeg').chmod(0o755)
        cls.doublure = {**os.environ, 'PATH': f"{bin_}{os.pathsep}{os.environ.get('PATH', '')}"}
        # Les sons rangés : cinq portes de plus en plus aiguës, un vent en boucle, et un lac entier que l'on n'entendra qu'en partie.
        R = cls.R = cls.T / 'sons'; (R / 'essai').mkdir(parents=True); (R / 'originaux/lac').mkdir(parents=True)
        q = lambda a, l='CC0-1.0', u='https://creativecommons.org/publicdomain/zero/1.0/', **k: dict(auteur=a, titre='Prise de ' + a, licence=l, licence_url=u, page=f'https://freesound.org/s/{a}/', source='bsd', **k)
        for i in range(5): sf.write(str(R / f'essai/porte_0{i + 1}.wav'), ton(500 + 200 * i, .4) * np.linspace(1, 0, int(.4 * SR)), SR, subtype='PCM_24')
        cls.vent = np.stack([ton(300, 2), ton(450, 2)], axis=1); sf.write(str(R / 'essai/vent_01.wav'), cls.vent, SR, subtype='PCM_24')
        sons = [dict(fichier=f'porte_0{i + 1}.wav', **q('Zoé', 'CC-BY-4.0', 'https://creativecommons.org/licenses/by/4.0/')) for i in range(5)] + [dict(fichier='vent_01.wav', boucle=True, **q('Aude'))]
        (R / 'essai/catalogue.json').write_text(json.dumps({'sons': sons}), encoding='utf-8')
        sf.write(str(R / 'originaux/lac/lac.flac'), ton(1000, 8, 44100) + ton(40, 8, 44100), 44100); (R / 'originaux/lac/fiches.json').write_text(json.dumps({'fiches': [dict(fichier='lac.flac', **q('Yann', 'Domaine public (PDM 1.0)', 'https://creativecommons.org/publicdomain/mark/1.0/'))]}), encoding='utf-8')
        # Un petit atelier : la vraie fabrique et le vrai gabarit, avec une courte liste de familles.
        for f in ('ecoute/preparer.py', 'ecoute/index.html', 'outils/sonie.py'): (cls.T / f).parent.mkdir(exist_ok=True); shutil.copyfile(ICI / f, cls.T / f)
        cls.lieux = [{'id': 'premiers', 'nom': 'Pour commencer', 'invite': 'Deux sons.', 'reprend': ['lieu-vent', 'lac-nuit']},
                     {'id': 'lieu', 'nom': 'Essai', 'invite': 'Des portes.', 'dossier': 'essai', 'rythme': 1, 'familles': [{'id': 'porte', 'nom': 'Porte', 'ou': 'À la ferme', 'garder': 3}, {'id': 'vent', 'nom': 'Vent', 'ou': 'Dehors'}]},
                     {'id': 'lac', 'nom': 'Un lac', 'invite': 'La nuit.', 'familles': [{'id': 'nuit', 'nom': 'Le lac', 'ou': 'Au loin', 'original': 'lac/lac.flac', 'extrait': [2, 5], 'coupe_bas': 200}]}]
        (cls.T / 'ecoute/familles.json').write_text(json.dumps({'lieux': cls.lieux}), encoding='utf-8')

    def fabriquer(self, sortie, *voulues):
        z = subprocess.run([sys.executable, '-I', str(self.T / 'ecoute/preparer.py'), str(self.R), str(sortie), *voulues], capture_output=True, text=True, env=self.doublure); self.assertEqual(z.returncode, 0, z.stderr)
        return {f['id']: f for l in json.loads((sortie / 'donnees.json').read_text(encoding='utf-8'))['lieux'] for f in l.get('familles', [])}, z.stdout

    def entendre(self, sortie, fiche):
        """Décode la bande comme le fera le navigateur, et rend chaque prise à la place que la page annonce."""
        x, sr = sf.read(str(sortie / f"son/{fiche['id']}.mp3"), always_2d=True); self.assertEqual(sr, SR); self.assertAlmostEqual(len(x) / SR, fiche['duree'], delta=.06)
        return x, [x[int(a * SR):int((a + d) * SR)] for a, d in fiche['prises']]

    def test_un_extrait_est_coupe_adouci_et_debarrasse_de_son_grondement(self):
        p = self.R / 'originaux/lac/lac.flac'; x = page.lire(p, [2, 5], 200)[:, 0]; self.assertEqual(len(x), 3 * SR); entier = page.lire(p)[:, 0]; self.assertAlmostEqual(len(entier) / SR, 8, places=3)
        basse = lambda y: abs((y * np.exp(-2j * np.pi * 40 * np.arange(len(y)) / SR)).mean()); self.assertLess(basse(x[SR:2 * SR]), .02 * basse(entier[SR:2 * SR]))
        self.assertLess(abs(x[0]) + abs(x[-1]), 1e-6); milieu = np.abs(x[SR:SR + 4800]).max(); k = len(x) - int(.45 * SR)
        self.assertAlmostEqual(np.abs(x[k - 240:k + 240]).max() / milieu, .5, delta=.02, msg='la fin s’éteint en 0,9 s'); self.assertLess(np.abs(x[:int(.01 * SR)]).max(), .3 * milieu, 'le début monte en 30 ms')
        np.testing.assert_allclose(page.lire(p, [2, 5])[int(.1 * SR):2 * SR, 0], entier[int(2.1 * SR):4 * SR], atol=2e-3, err_msg='l’extrait commence où on l’a dit')

    def test_la_page_entiere_se_fabrique_et_chaque_prise_est_a_sa_place(self):
        s = self.T / 'page'; F, dit = self.fabriquer(s); self.assertIn('3 familles, 5 prises', dit); self.assertEqual(sorted(F), ['lac-nuit', 'lieu-porte', 'lieu-vent'])
        porte, vent, lac = F['lieu-porte'], F['lieu-vent'], F['lac-nuit']
        # « garder » : trois prises sur cinq, prises au début, au milieu et à la fin, et la page dit combien il y en a en tout
        self.assertEqual((len(porte['prises']), porte['total'], porte['rythme']), (3, 5, 1)); _, prises = self.entendre(s, porte)
        for x, hz in zip(prises, (500, 900, 1300)): self.assertAlmostEqual(raie(x), hz, delta=5)
        # la boucle : un débord de chaque côté, et le même son d'un tour à l'autre
        self.assertEqual((vent['boucle'], vent['prises'], 'rythme' in vent), (2., [[page.BORD, 2.]], False)); x, _ = self.entendre(s, vent); self.assertEqual(x.shape[1], 2); self.assertAlmostEqual(len(x) / SR, 2 + 2 * page.BORD, delta=.06)
        a, n = int(.3 * SR), 2 * SR - int(.1 * SR); tour = x[a:a + n]; self.assertGreater(np.corrcoef(tour[:4800, 0], self.vent[int(.05 * SR):int(.05 * SR) + 4800, 0])[0, 1], .9)
        self.assertEqual([round(float(np.abs(np.fft.rfft(tour[:SR, v])).argmax())) for v in (0, 1)], [300, 450], 'chaque oreille garde sa voix')
        # l'extrait : trois secondes, sans « total » ni rythme, et une licence écrite comme les autres
        self.assertEqual((lac['prises'][0][1], 'total' in lac, 'rythme' in lac), (3., False, False)); self.assertAlmostEqual(raie(self.entendre(s, lac)[1][0]), 1000, delta=5); self.assertEqual(lac['credits'][0][:3], ['Yann', 'Prise de Yann', 'PDM-1.0'])
        for f in F.values():
            with sf.SoundFile(str(s / f"son/{f['id']}.mp3")) as m: self.assertEqual((m.title, m.artist), (f['nom'], f['credits'][0][0])); self.assertIn(f['credits'][0][2], m.copyright)
            self.assertEqual(f['octets'], (s / f"son/{f['id']}.mp3").stat().st_size)
            with Image.open(s / f"vue/{f['id']}.webp") as i: self.assertEqual(i.size, (1200, 300))
        t = (s / 'index.html').read_text(encoding='utf-8'); self.assertIn('<strong>Zoé</strong>', t); self.assertNotIn('<strong>Aude</strong>', t); self.assertEqual(json.loads((s / 'donnees.json').read_text(encoding='utf-8'))['lieux'][0]['reprend'], ['lieu-vent', 'lac-nuit'])

    def test_refaire_une_ligne_garde_les_autres(self):
        s = self.T / 'reprise'; F, _ = self.fabriquer(s, 'lieu-vent'); self.assertEqual(len(F), 3, 'sans page précédente, tout est à faire')
        dates = {i: (s / f'son/{i}.mp3').stat().st_mtime_ns for i in F}; (s / 'son/lac-nuit.mp3').write_bytes(b'intact'); G, _ = self.fabriquer(s, 'lieu-vent')
        self.assertEqual(G, F); self.assertGreater((s / 'son/lieu-vent.mp3').stat().st_mtime_ns, dates['lieu-vent']); self.assertEqual((s / 'son/lieu-porte.mp3').stat().st_mtime_ns, dates['lieu-porte']); self.assertEqual((s / 'son/lac-nuit.mp3').read_bytes(), b'intact')

    @unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg est absent')
    def test_le_vrai_ffmpeg_rend_la_meme_bande_que_sa_doublure(self):
        lieu, fam = self.lieux[1], self.lieux[1]['familles'][0]; sons = json.loads((self.R / 'essai/catalogue.json').read_text(encoding='utf-8'))['sons'][:2]; rendues = []
        for nom, chemin in (('vraie', os.environ['PATH']), ('doublure', self.doublure['PATH'])):
            s = self.T / nom; (s / 'son').mkdir(parents=True); (s / 'vue').mkdir()
            with mock.patch.dict('os.environ', {'PATH': chemin}): f = page.faire(lieu, {k: v for k, v in fam.items() if k != 'garder'}, sons, self.R, s)
            x, prises = self.entendre(s, f); rendues.append([raie(p) for p in prises] + [20 * np.log10(np.abs(x).max())])
        np.testing.assert_allclose(rendues[0], rendues[1], atol=.5)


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
