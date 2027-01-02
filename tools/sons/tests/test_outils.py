"""Essais des outils sur des sons fabriqués, dont la bonne réponse est connue d'avance.

Dépendances : numpy, scipy, soundfile, soxr. Rien n'est téléchargé.
"""
import contextlib, io, json, os, pathlib, re, runpy, struct, tempfile, unittest
from unittest import mock

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

from .atelier import ATELIER, BY4, CC0, OUTILS, SR, coup, dossier, force, lancer, original      # avant les outils : il choisit le dossier où ils travaillent

import bsd_cherche, boucler, chemins, couches, deposer, empreinte, gammes, prendre, provenance, ranger, recette, resonner, resumer, sonie


class Empreintes(unittest.TestCase):
    def setUp(self):
        self.p = ATELIER / 'empreinte.wav'
        sf.write(str(self.p), coup(.3, .1), SR, subtype='PCM_24')

    def test_une_etiquette_change_le_fichier_mais_pas_le_son(self):
        avant, son = empreinte.sha(self.p), empreinte.sha_son(self.p)
        b = self.p.read_bytes()
        bloc = b'LIST' + struct.pack('<I', 4) + b'INFO'
        b = b[:4] + struct.pack('<I', len(b) - 8 + len(bloc)) + b[8:] + bloc
        self.p.write_bytes(b)
        self.assertNotEqual(empreinte.sha(self.p), avant)
        self.assertEqual(empreinte.sha_son(self.p), son)

    def test_un_seul_echantillon_change_le_son(self):
        son = empreinte.sha_son(self.p)
        b = bytearray(self.p.read_bytes())
        b[-30] ^= 1
        self.p.write_bytes(bytes(b))
        self.assertNotEqual(empreinte.sha_son(self.p), son)

    def test_un_fichier_coupe_est_refuse(self):
        self.p.write_bytes(self.p.read_bytes()[:-100])
        with self.assertRaises(AssertionError): empreinte.sha_son(self.p)


class Niveaux(unittest.TestCase):
    def test_sinus_de_reference_de_la_recommandation(self):
        """ITU-R BS.1770 : 997 Hz à pleine échelle sur une voie se lit -3,01 LUFS."""
        x = np.sin(2 * np.pi * 997 * np.arange(5 * SR) / SR)
        self.assertAlmostEqual(sonie.integree(x[:, None]), -3.01, delta=.05)

    def test_la_crete_vraie_depasse_la_crete_lue(self):
        """À fs/4 et 45 degrés, aucun échantillon ne tombe sur le sommet de l'onde."""
        x = np.sin(2 * np.pi * (SR / 4) * np.arange(SR) / SR + np.pi / 4)
        self.assertAlmostEqual(20 * np.log10(np.abs(x).max()), -3.01, delta=.01)
        self.assertAlmostEqual(sonie.crete_vraie(x[:, None]), 0., delta=.15)


class Coupes(unittest.TestCase):
    def test_le_geste_part_tout_de_suite_et_la_famille_a_un_seul_niveau(self):
        L = [dict(nom=f'coup_0{k}', source=original(100 + k, coup(a=.5, hz=h, niveau=n, graine=k)), debut=.2, fin=.95, geste='un coup', seuil_db=30)
             for k, (h, n) in enumerate([(700, .6), (900, .05), (1300, .2)], 1)]
        r, s, c = ATELIER / 'coupes.json', ATELIER / 'coupes', ATELIER / 'catalogue.json'
        r.write_text(json.dumps(L), encoding='utf-8')
        z = lancer('decouper.py', r, s, c)
        self.assertEqual(z.returncode, 0, z.stderr)
        F = json.loads(c.read_text(encoding='utf-8'))
        self.assertEqual(len(F), 3)
        for f in F:
            i = sf.info(str(s / f['nom']))
            self.assertEqual((i.samplerate, i.subtype, i.channels), (SR, 'PCM_24', 1))
            x, _ = sf.read(str(s / f['nom']))
            attaque = np.flatnonzero(np.abs(x) > np.abs(x).max() * .05)[0] / SR
            self.assertLess(abs(attaque - .003), .002, f['nom'])
            self.assertLessEqual(f['crete_dbtp'], -1 + 1e-6)
            self.assertEqual((f['licence'], f['auteur']), ('CC0-1.0', 'Une personne'))
        niveaux = [f['sonie_100ms'] for f in F]
        self.assertLess(max(niveaux) - min(niveaux), .05)

    def test_une_raie_retiree_est_ecrite_dans_le_catalogue(self):
        t = np.arange(2 * SR) / SR; L = [dict(nom=f'fil_0{k}', source=original(160 + k, .1 * np.sin(2 * np.pi * 440 * t) + .1 * np.sin(2 * np.pi * 100 * t)), debut=0., fin=2., geste='un fil', seuil_db=30, **r) for k, r in ((1, {}), (2, dict(sans_raies=[100])))]
        d = dossier(); r, c = d / 'r.json', d / 'c.json'; r.write_text(json.dumps(L), encoding='utf-8'); z = lancer('decouper.py', r, d / 'sons', c); self.assertEqual(z.returncode, 0, z.stderr)
        self.assertEqual([['raies retirées : 100 Hz' in f['traitement']] for f in json.loads(c.read_text(encoding='utf-8'))], [[False], [True]])

    def test_un_original_modifie_depuis_son_recu_arrete_tout(self):
        s = original(150, coup())
        with open(ATELIER / s, 'ab') as f: f.write(b'x')
        with self.assertRaises(AssertionError): provenance.provenance(s)

    def test_deux_prises_superposees_au_bon_instant_et_toutes_deux_citees(self):
        a, b = original(201, coup(hz=500)), original(202, coup(hz=3000, graine=2), auteur='Une autre', licence=BY4)
        l = dict(nom='double_01', geste='deux temps', duree_s=.8, couches=[dict(source=a, debut=.3, fin=.9, role='corps'), dict(source=b, debut=.3, fin=.9, role='éclat', retard_ms=300, coupe_bas=1500)])
        x = couches.melanger(l)[:, 0]
        n = SR // 100
        aigu = np.array([np.abs(np.diff(x[k:k + n])).max() for k in range(0, len(x) - n, n)])
        self.assertLess(abs(int(aigu.argmax()) * .01 - .30), .03)
        r, s, c = ATELIER / 'double.json', ATELIER / 'double', ATELIER / 'double-catalogue.json'
        r.write_text(json.dumps([l]), encoding='utf-8')
        z = lancer('couches.py', r, s, c)
        self.assertEqual(z.returncode, 0, z.stderr)
        f = json.loads(c.read_text(encoding='utf-8'))[0]
        self.assertEqual([(p['auteur'], p['licence']) for p in f['couches']], [('Une personne', 'CC0-1.0'), ('Une autre', 'CC-BY-4.0')])


class Couches(unittest.TestCase):
    def melange(self, *couches_):
        return couches.melanger(dict(nom='essai_01', geste='essai', duree_s=.8, entree_ms=0, sortie_ms=0, couches=list(couches_)))

    def test_sans_place_le_son_reste_mono(self):
        a = original(601, coup(hz=600))
        self.assertEqual(self.melange(dict(source=a, debut=.3, fin=.9)).shape, (int(.8 * SR), 1))

    def test_une_place_ecarte_les_voix_sans_changer_leur_puissance(self):
        a = original(602, coup(hz=600)); seul = (self.melange(dict(source=a, debut=.3, fin=.9)) ** 2).sum()
        for place, gauche in ((-1, 1.), (0, .5), (.5, .146), (1, 0.)):
            with self.subTest(place=place):
                y = self.melange(dict(source=a, debut=.3, fin=.9, place=place)); g, d = (y ** 2).sum(axis=0)
                self.assertAlmostEqual((g + d) / seul, 1, places=6); self.assertAlmostEqual(g / (g + d), gauche, places=2)

    def test_chaque_couche_a_le_niveau_qu_on_lui_ecrit(self):
        """La force de la prise d'origine ne compte pas : seul « niveau_db » décide."""
        fort, faible = original(605, coup(hz=600, niveau=.6)), original(606, coup(hz=600, niveau=.03))
        for source, n in ((fort, 0), (fort, -12), (faible, 0), (faible, 6)):
            with self.subTest(source=source, niveau_db=n): self.assertAlmostEqual(sonie.courte(self.melange(dict(source=source, debut=.3, fin=.9, niveau_db=n))), -23 + n, delta=.05)
        corps, eclat = dict(source=fort, debut=.3, fin=.9), dict(source=original(607, coup(hz=3000, niveau=.9, graine=2)), debut=.3, fin=.9, niveau_db=-9)
        self.assertAlmostEqual(sonie.courte(self.melange(corps, eclat) - self.melange(corps)), -32, delta=.05)

    def test_une_place_hors_de_l_image_est_refusee(self):
        a = original(603, coup(hz=600))
        with self.assertRaisesRegex(ValueError, 'hors de l’image'): self.melange(dict(source=a, debut=.3, fin=.9, place=1.2))

    def test_la_vitesse_monte_le_son_et_le_raccourcit(self):
        a = original(604, coup(hz=600)); pic = {}; fin = {}
        for v in (1, 1.25):
            y = self.melange(dict(source=a, debut=.3, fin=.9, vitesse=v))[:, 0]; n = 1 << 17
            pic[v] = np.abs(np.fft.rfft(y, n)).argmax() * SR / n; fin[v] = np.flatnonzero(np.abs(y) > 1e-9)[-1] / SR
        self.assertAlmostEqual(pic[1.25] / pic[1], 1.25, places=2); self.assertAlmostEqual(fin[1] / fin[1.25], 1.25, places=1)


class Boucles(unittest.TestCase):
    def test_la_fin_enchaine_sur_le_debut_sans_creux(self):
        x = np.random.default_rng(3).normal(0, .1, (12 * SR, 2))
        x = np.cumsum(x, axis=0) * .02
        x -= np.linspace(x[0], x[-1], len(x))
        n, f = 8 * SR, 3 * SR
        y = boucler.boucle(x, n, f)
        self.assertEqual(len(y), n)
        ordinaire = np.abs(np.diff(y, axis=0)).max()
        self.assertLess(np.abs(y[0] - y[-1]).max(), ordinaire * 1.5)
        np.testing.assert_allclose(y[0], x[n], atol=ordinaire)

    def test_un_bruit_garde_son_niveau_dans_le_fondu(self):
        x = np.random.default_rng(4).normal(0, .1, (12 * SR, 1))
        y = boucler.boucle(x, 8 * SR, 3 * SR)
        fondu, reste = (10 * np.log10((z ** 2).mean()) for z in (y[:3 * SR], y[3 * SR:]))
        self.assertLess(abs(fondu - reste), .2)


def salle(graves_s, aigus_s, fond=-60., avant=1.5, duree=4., voies=2, graine=11):
    """Un coup bref dans une salle dont on connaît l'écho : une durée sous 1 kHz, une autre au-dessus, et un fond de micro."""
    g = np.random.default_rng(graine); n, k = int((avant + duree) * SR), int(avant * SR)
    t = np.arange(n - k) / SR; y = g.normal(0, 10 ** (fond / 20), (n, voies))
    for s, genre in ((graves_s, 'lowpass'), (aigus_s, 'highpass')):
        b = sosfiltfilt(butter(4, 1000, genre, fs=SR, output='sos'), g.normal(0, 1, (len(t), voies)), axis=0)
        y[k:] += .1 * b * 10 ** (-3 * t / s)[:, None]
    y[k:k + 24] += .8 * np.hanning(24)[:, None]
    return y, k


def duree_d_echo(y, hz):
    """Durée pour 60 dB, lue sur la courbe de Schroeder entre -5 et -25 dB, dans une octave."""
    x = sosfiltfilt(butter(4, (hz / 2 ** .5, hz * 2 ** .5), 'bandpass', fs=SR, output='sos'), y, axis=0)
    e = (x ** 2).sum(axis=1)[::-1].cumsum()[::-1]; d = 10 * np.log10(e / e[0] + 1e-30)
    a, b = np.argmax(d < -5), np.argmax(d < -25)
    return 3 * (b - a) / SR


class Echo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x, cls.k = salle(2.4, .9)
        cls.h, cls.rt = resonner.reponse(cls.x, cls.k, 3.5)

    def test_la_duree_d_echo_de_la_salle_est_retrouvee(self):
        for hz, attendu in ((250, 2.4), (500, 2.4), (2000, .9), (4000, .9), (8000, .9)):
            with self.subTest(hz=hz):
                self.assertAlmostEqual(self.rt[hz], attendu, delta=.1 * attendu)
                self.assertAlmostEqual(duree_d_echo(self.h, hz), attendu, delta=.15 * attendu)

    def test_le_souffle_du_micro_ne_passe_pas_dans_l_echo(self):
        """À -60 dB le fond couvrirait la fin de l'écho : la décroissance doit continuer dessous."""
        bruyante, k = salle(2.4, .9, fond=-45.)
        h, _ = resonner.reponse(bruyante, k, 3.5)
        niveau = lambda y, a, b: 10 * np.log10((y[int(a * SR):int(b * SR)] ** 2).mean())
        self.assertLess(niveau(bruyante[k:], .05, .15) - niveau(bruyante[k:], 3.2, 3.4), 35)
        self.assertGreater(niveau(h, .05, .15) - niveau(h, 3.2, 3.4), 60)

    def test_un_lieu_raccourci_garde_ses_proportions(self):
        h, rt = resonner.reponse(self.x, self.k, 3.5, raccourci=.5)
        self.assertEqual({b: round(d / 2, 2) for b, d in self.rt.items()}.keys(), rt.keys())
        for hz in (500, 4000):
            with self.subTest(hz=hz): self.assertAlmostEqual(duree_d_echo(h, hz) / duree_d_echo(self.h, hz), .5, delta=.08)

    def test_rien_ne_sonne_avant_la_prise_et_son_attaque_reste_nette(self):
        sec = np.zeros((SR // 2, 1)); a = SR // 10
        sec[a:, 0] = .5 * np.sin(2 * np.pi * 900 * np.arange(SR // 2 - a) / SR) * np.exp(-np.arange(SR // 2 - a) / SR * 40)
        y = resonner.resonner(sec, self.h, 0., 2 * SR)
        self.assertEqual(y.shape, (2 * SR, 2))
        self.assertLess(np.abs(y[:a]).max(), 1e-9)
        m = SR // 1000
        self.assertLess(np.abs(y[a:a + m] - sec[a:a + m]).max(), .02 * np.abs(sec).max())
        self.assertGreater(np.abs(y[SR:SR + SR // 2]).max(), 1e-4, 'l\'écho continue après la prise')

    def test_sans_calme_avant_le_coup_on_s_arrete(self):
        with self.assertRaises(AssertionError): resonner.reponse(self.x[self.k - SR // 4:], SR // 4, 2.)

    def test_une_bande_noyee_dans_le_souffle_ne_donne_rien(self):
        """Une salle qui ne rend pas d'aigus : au-dessus, il ne reste que le souffle du micro. Y lire un écho serait l'inventer."""
        sourde = sosfiltfilt(butter(8, 1500, 'lowpass', fs=SR, output='sos'), self.x, axis=0) + np.random.default_rng(13).normal(0, 1e-3, self.x.shape)
        h, rt = resonner.reponse(sourde, self.k, 3.)
        self.assertAlmostEqual(rt[500], 2.4, delta=.24); self.assertFalse({4000, 8000, 12699, 16000} & set(rt), rt)
        aigu = sosfiltfilt(butter(4, 6000, 'highpass', fs=SR, output='sos'), h, axis=0)
        self.assertLess(force(aigu) - force(h), -60)

    def test_une_bande_trop_courte_ne_se_mesure_pas(self):
        t = np.arange(40) * .01
        self.assertIsNone(resonner.decroissance(10 ** (-60 * t / .2 / 10), 1e-3, .01), 'sept instants au-dessus du fond : pas assez pour une pente')
        a, pente, n = resonner.decroissance(10 ** (-60 * t / .8 / 10), 1e-4, .01); self.assertAlmostEqual(-60 / pente, .8, delta=.02); self.assertGreaterEqual(n, 8)

    def test_une_prise_qui_commence_sur_le_coup_mesure_son_fond_a_la_fin(self):
        x, k = salle(.6, .3, avant=0, duree=3.); self.assertEqual(k, 0)
        with self.assertRaises(AssertionError): resonner.reponse(x, k, 1.5)
        rt = resonner.reponse(x, k, 1.5, fond='fin')[1]
        for hz, attendu in ((500, .6), (4000, .3)):
            with self.subTest(hz=hz): self.assertAlmostEqual(rt[hz], attendu, delta=.15 * attendu)

    def test_deux_prises_du_meme_lieu_font_les_deux_oreilles(self):
        g, d = (original(410 + i, salle(1.2, .5, graine=20 + i, duree=2.5)[0]) for i in (1, 2)); l = dict(impact=1.5, duree_s=1.5, nom='la même pièce')
        (deux, _), (a, _), (b, _) = resonner.lieu({**l, 'source': g, 'droite': [d, 1.5]}), resonner.lieu({**l, 'source': g}), resonner.lieu({**l, 'source': d})
        np.testing.assert_array_equal(deux, np.stack([a[:, 0], b[:, 0]], axis=1)); self.assertLess(abs(np.corrcoef(deux.T)[0, 1]), .2)

    def test_la_prise_et_le_lieu_sont_cites_tous_les_deux(self):
        lieu = dict(source=original(401, self.x, auteur='Qui a tapé', licence=BY4), impact=1.5, duree_s=2.5, nom='une salle d\'essai')
        L = [dict(nom='goutte_01', geste='une goutte dans la salle', source=original(402, coup(hz=1500)), debut=.3, fin=.9, lieu=lieu, duree_s=2., sortie_ms=500),
             dict(nom='salle_01', geste='l\'écho seul', lieu=lieu, duree_s=2.5, sortie_ms=500)]
        r, s, c = ATELIER / 'echo.json', ATELIER / 'echo', ATELIER / 'echo-catalogue.json'
        r.write_text(json.dumps(L), encoding='utf-8')
        z = lancer('resonner.py', r, s, c)
        self.assertEqual(z.returncode, 0, z.stderr)
        goutte, seul = json.loads(c.read_text(encoding='utf-8'))
        self.assertEqual([(q['auteur'], q['licence'], q['role']) for q in goutte['couches']], [('Une personne', 'CC0-1.0', 'prise sèche'), ('Qui a tapé', 'CC-BY-4.0', 'écho du lieu')])
        self.assertEqual((seul['auteur'], 'couches' in seul), ('Qui a tapé', False))
        for f, d in ((goutte, 2.), (seul, 2.5)):
            i = sf.info(str(s / f['nom']))
            self.assertEqual((i.samplerate, i.subtype, i.channels, i.frames), (SR, 'PCM_24', 2, int(d * SR)))
            self.assertLessEqual(f['crete_dbtp'], -1 + 1e-6)


class Gammes(unittest.TestCase):
    """L'alto de l'Iowa : un fichier qui annonce 44 100 échantillons par seconde et n'est juste qu'à 96 000."""
    def gamme(self, vraie, annoncee, notes=(60, 64, 67, 71), nom='Essai.mf.C4B4.wav'):
        g = np.random.default_rng(12); t = np.arange(int(1.2 * vraie)) / vraie; vide = np.zeros(int(.4 * vraie)); x = [vide]
        for m in notes:
            phase = 2 * np.pi * 440 * 2 ** ((m - 69) / 12) * t + .25 * np.sin(2 * np.pi * 5.5 * t)
            x += [sum(np.sin(k * phase) / k for k in range(1, 6)) * np.minimum(1, np.minimum(t, t[-1] - t) / .05) * .1, vide]
        x = np.concatenate(x); x += .002 * g.normal(size=len(x)) + .03 * np.sin(2 * np.pi * 21 * np.arange(len(x)) / vraie)      # souffle et grondement
        p = pathlib.Path(tempfile.mkdtemp(dir=ATELIER)) / nom; sf.write(str(p), x, annoncee, subtype='PCM_24'); return p

    def test_une_cadence_fausse_est_vue_et_la_vraie_est_nommee(self):
        self.assertEqual(gammes.voir(self.gamme(96000, 44100))[:2], (44100, 96000))
        z = lancer('gammes.py', self.gamme(96000, 44100)); self.assertEqual(z.returncode, 1); self.assertIn('FAUX, juste à 96000', z.stdout)

    def test_une_cadence_juste_ne_declenche_rien(self):
        for c in (44100, 96000):
            with self.subTest(cadence=c): self.assertEqual(gammes.voir(self.gamme(c, c))[:2], (c, c))

    def test_ce_qui_ne_se_repete_pas_n_a_pas_de_hauteur(self):
        n = SR // 4; h = lambda x: gammes.hauteur(x, SR)
        self.assertAlmostEqual(h(np.sin(2 * np.pi * 220 * np.arange(n) / SR)), 220, delta=1)
        self.assertTrue(np.isnan(h(np.ones(n))), 'une pression constante'); self.assertTrue(np.isnan(h(np.random.default_rng(6).normal(size=n))), 'du souffle')

    def test_un_fichier_sans_note_dans_son_nom_est_dit_puis_passe(self):
        """Il n'est même pas ouvert, et la gamme qui le suit est quand même jugée."""
        z = lancer('gammes.py', ATELIER / 'porte_01.wav', self.gamme(44100, 44100)); self.assertEqual(z.returncode, 0, z.stderr)
        self.assertEqual([l.split(' : ')[1].split(',')[0] for l in z.stdout.splitlines()], ['pas de gamme lisible', 'annonce 44100'])

    def test_ce_qui_n_est_pas_une_gamme_n_est_pas_juge(self):
        self.assertEqual(gammes.bornes('Bass.arco.sulD.pp.D2Bb2.stereo.aif'), (38, 46)); self.assertIsNone(gammes.bornes('porte_01.wav'))
        p = self.gamme(44100, 44100); sf.write(str(p), np.random.default_rng(5).normal(0, .05, 3 * 44100), 44100)
        self.assertIsNone(gammes.voir(p))
        self.assertIsNone(gammes.voir(self.gamme(44100, 44100, notes=(40, 41), nom='Autre.mf.C6B6.wav')), 'le nom ne correspond à rien de mesuré')


class Recettes(unittest.TestCase):
    def test_une_famille_compte_ses_prises_et_garde_ses_reglages(self):
        d = pathlib.Path(tempfile.mkdtemp(dir=ATELIER)); R = recette.Recette('essai')
        R.famille('clef', (.2, .6), [('a.wav', 0, 1, 'une clef'), ('b.wav', 1, 2, 'une autre', dict(sortie_ms=9))], ('bip',), coupe_bas=200)
        with mock.patch.object(recette, 'RECETTES', d), contextlib.redirect_stdout(io.StringIO()): R.ecrire()
        L, regles = (json.loads((d / f'{n}.json').read_text(encoding='utf-8')) for n in ('essai', 'regles_essai'))
        self.assertEqual([(l['nom'], l['coupe_bas'], l['sortie_ms']) for l in L], [('clef_01', 200, 45), ('clef_02', 200, 9)])
        self.assertEqual(regles, {'clef': {'n': 2, 'duree': [.2, .6], 'attendu': ['bip'], 'depart_ms': 120}})

    def test_chaque_recette_est_celle_que_son_script_ecrit(self):
        """Une recette corrigée à la main serait perdue à la prochaine écriture : le script et son résultat vont ensemble."""
        for nom in ('arrivee', 'craquements', 'forge', 'haltes', 'port_armure', 'recit', 'table_histoire'):      # les autres lisent les originaux, qui ne sont pas dans le dépôt
            d = pathlib.Path(tempfile.mkdtemp(dir=ATELIER))
            with self.subTest(script=nom), mock.patch.object(chemins, 'RECETTES', d), mock.patch.object(recette, 'RECETTES', d), contextlib.redirect_stdout(io.StringIO()):
                runpy.run_path(str(OUTILS.parent / 'recettes' / f'ecrire_{nom}.py'), run_name='__main__')
                ecrites = sorted(d.glob('*.json'))
                self.assertTrue(ecrites)
                for f in ecrites: self.assertEqual(json.loads(f.read_text(encoding='utf-8')), json.loads((OUTILS.parent / 'recettes' / f.name).read_text(encoding='utf-8')), f.name)


class Rangement(unittest.TestCase):
    def setUp(self):
        self.R = pathlib.Path(tempfile.mkdtemp(dir=ATELIER))
        lic = ATELIER / 'reseau' / 'lic'
        lic.mkdir(parents=True, exist_ok=True)
        for n in ranger.CODES.values(): (lic / n).write_text('texte', encoding='utf-8')
        a, b = original(301, coup(hz=600)), original(302, coup(hz=2500, graine=5), auteur='Crédit Dû', licence=BY4)
        l = [dict(nom='porte_01', geste='une porte', duree_s=.6, couches=[dict(source=a, debut=.3, fin=.9), dict(source=b, debut=.3, fin=.9)])]
        (ATELIER / 'porte.json').write_text(json.dumps(l), encoding='utf-8')
        z = lancer('couches.py', ATELIER / 'porte.json', ATELIER / 'porte', ATELIER / 'porte-catalogue.json')
        self.assertEqual(z.returncode, 0, z.stderr)

    def lot(self, **k):
        return dict(lot='port', titre='Essai', pour='essai', catalogues=['porte-catalogue.json'], sons=['porte'], notes=[]) | k

    def test_la_seconde_prise_d_un_son_superpose_est_creditee(self):
        ranger.ranger(self.lot(), self.R); ranger.sources(self.R); ranger.credits(self.R)
        t = (self.R / 'CREDITS.md').read_text(encoding='utf-8')
        du = t.split('## Crédit obligatoire, CC BY 4.0')[1].split('\n## ')[0]
        self.assertIn('Crédit Dû', du)
        self.assertIn('port/porte_01.wav', du)
        F = json.loads((self.R / 'sources/bsd/fiches.json').read_text(encoding='utf-8'))
        self.assertEqual(set(F), {'bsd/301.wav', 'bsd/302.wav'})

    def test_la_preuve_d_un_cc0_et_la_famille_cachee_arrivent_dans_le_resume(self):
        ranger.ranger(self.lot(), self.R); c = self.R / 'port' / 'catalogue.json'; preuve = 'https://freesound.org/s/123/'
        d = json.loads(c.read_text(encoding='utf-8')); d['sons'][0]['couches'][0]['preuve_cc0'] = preuve; d['sons'][0]['famille'] = 'battant'
        c.write_text(json.dumps(d), encoding='utf-8'); ranger.credits(self.R)
        s = json.loads(resumer.resumer(self.R))['lots'][0]['sons'][0]
        self.assertEqual(s['famille'], 'battant')
        self.assertEqual([q[6:] for q in s['prises']], [[preuve], []])
        self.assertEqual(sum(preuve in x and 'port/porte_01.wav' in x for x in (self.R / 'CREDITS.md').read_text(encoding='utf-8').splitlines()), 1)

    def test_la_commande_range_le_lot_demande_et_lui_seul(self):
        lots = self.R / 'lots.json'; lots.write_text(json.dumps([self.lot(), self.lot(lot='autre')]), encoding='utf-8'); R = self.R / 'rangé'
        z = lancer('ranger.py', lots, R, 'port'); self.assertEqual(z.returncode, 0, z.stderr)
        self.assertEqual(sorted(p.relative_to(R).as_posix() for p in R.glob('*')), ['CREDITS.md', 'port', 'sources'])
        self.assertEqual(json.loads((R / 'port/catalogue.json').read_text(encoding='utf-8'))['sons'][0]['fichier'], 'porte_01.wav')
        self.assertIn('Crédit Dû', (R / 'CREDITS.md').read_text(encoding='utf-8')); self.assertTrue((R / 'sources/bsd/LICENCE.txt').is_file())

    def test_les_prises_entieres_sont_creditees_et_les_dues_passent_devant(self):
        f = lambda n, licence, auteur, **k: dict(local=str(ATELIER / original(n, coup(hz=n))), fichier=f'{n}.wav', titre=f'Prise {n}', auteur=auteur, licence='lue', licence_url=licence, page=f'https://archive.org/details/{n}', **k)
        L = [f(321, CC0, 'Aude'), f(322, CC0, 'Aude'), f(323, BY4, 'Zoé'), f(324, BY4, 'Yann', credit='« Le lac », Yann, CC BY 4.0.')]; L[1]['page'] = L[0]['page']
        deposer.deposer(dict(lot='essai', titre='Un essai', pour='essai', licence_texte='lue', fiches=L), self.R); ranger.credits(self.R)
        t = (self.R / 'CREDITS.md').read_text(encoding='utf-8').split("## Enregistrements d'origine")[1]; self.assertIn('### Un essai (originaux/essai/)', t)
        dus, libre = [x for x in t.splitlines() if x.startswith('- Crédit obligatoire. ')], [x for x in t.splitlines() if x.startswith('- ')][-1]
        self.assertEqual(len(dus), 2); self.assertTrue(any('Zoé' in x and BY4 in x and '« Prise 323 »' in x for x in dus))
        self.assertTrue(any('« Le lac », Yann, CC BY 4.0. Page lue : https://archive.org/details/324.' in x for x in dus), 'le crédit que l’auteur demande est recopié mot pour mot')
        self.assertIn('Aude', libre); self.assertIn('(2 prises)', libre)

    def test_un_dossier_oublie_arrete_le_rangement(self):
        with self.assertRaises(ValueError): ranger.ranger(self.lot(catalogues=['porte-catalogue.json'] * 2), self.R)

    def test_une_source_qui_ne_sert_plus_est_nommee(self):
        ranger.ranger(self.lot(), self.R); ranger.sources(self.R)
        (self.R / 'sources/bsd/originaux/999.wav').write_bytes(b'reste')
        with contextlib.redirect_stdout(io.StringIO()) as dit: ranger.sources(self.R)
        self.assertIn("PLUS UTILISÉS ['999.wav']", dit.getvalue())

    def test_deux_sources_du_meme_nom_arretent_tout(self):
        ranger.ranger(self.lot(), self.R); c = self.R / 'port' / 'catalogue.json'
        d = json.loads(c.read_text(encoding='utf-8')); d['sons'][0]['couches'][1]['original'] = 'bsd/ailleurs/301.wav'
        c.write_text(json.dumps(d), encoding='utf-8')
        with self.assertRaises(SystemExit): ranger.sources(self.R)

    def test_le_sceau_voit_un_son_change(self):
        ranger.ranger(self.lot(), self.R)
        self.assertEqual(lancer('sceller.py', self.R).returncode, 0)
        p = self.R / 'port' / 'porte_01.wav'
        b = bytearray(p.read_bytes()); b[len(b) // 2] ^= 1; p.write_bytes(bytes(b))
        z = lancer('sceller.py', self.R)
        self.assertEqual(z.returncode, 1)
        self.assertIn('porte_01.wav', z.stdout)

    def test_un_original_n_en_ecrase_jamais_un_autre(self):
        a, b = ATELIER / original(311, coup(hz=400)), ATELIER / original(312, coup(hz=800))
        fiche = lambda p, n='cor.wav': dict(local=str(p), fichier=n, titre='t', auteur='a', licence='CC0-1.0', licence_url=CC0, page='https://freesound.org/s/311/')
        lot = lambda *F: dict(lot='essai', titre='Essai', pour='essai', licence_texte='CC0', fiches=list(F))
        deposer.deposer(lot(fiche(a)), self.R)
        with self.assertRaises(RuntimeError): deposer.deposer(lot(fiche(b)), self.R)
        with self.assertRaises(AssertionError): deposer.deposer(lot(fiche(a, '../dehors.wav')), self.R)
        self.assertEqual(empreinte.sha_son(self.R / 'originaux/essai/cor.wav'), empreinte.sha_son(a))


class Licences(unittest.TestCase):
    def test_un_mot_parle_ne_dit_jamais_qui_parle(self):
        """Le corpus interdit de chercher qui parle : même si un reçu portait un identifiant de personne, il ne passerait pas."""
        d = ATELIER / 'brut' / 'mswc' / 'essai'; d.mkdir(parents=True, exist_ok=True); p = d / 'deux__common_voice_fr_1.wav'; sf.write(str(p), coup(.3, .1), SR)
        recu = {'sha256': empreinte.sha(p), 'mot': 'deux', 'fichier_source': 'deux/common_voice_fr_1.opus', 'client_id': 'QUELQU-UN', 'locuteur': 'QUELQU-UN'}
        (d / 'recus.json').write_text(json.dumps({p.name: recu}), encoding='utf-8'); r = provenance.provenance(f'brut/mswc/essai/{p.name}')
        self.assertEqual((r['source'], r['licence'], r['titre']), ('mswc', 'CC-BY-4.0', 'Multilingual Spoken Words Corpus : « deux »')); self.assertIn('Mozilla Common Voice', r['auteur'])
        self.assertNotIn('QUELQU-UN', json.dumps(r)); self.assertEqual(provenance.identifiant(r['licence_url']), r['licence'])

    def test_une_prise_d_un_parc_porte_la_fiche_du_parc(self):
        d = dossier(); p = ATELIER / 'brut' / 'parcs' / 'grue.mp3'; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b'une grue')
        f = dict(local='brut/parcs/grue.mp3', fichier='grue.mp3', titre='Deux grues', auteur='Un garde du parc', licence_url='https://www.nps.gov/aboutus/disclaimer.htm', page='https://www.nps.gov/grue.htm', url='https://www.nps.gov/grue.mp3')
        (d / 'lot-parcs.json').write_text(json.dumps({'fiches': [{**f, 'local': 'brut/parcs/autre.mp3', 'titre': 'Autre'}, f]}), encoding='utf-8')
        with mock.patch.object(provenance, 'RECETTES', d): r = provenance.provenance('brut/parcs/grue.mp3')
        self.assertEqual((r['source'], r['titre'], r['licence'], r['page']), ('nps-parcs', 'Deux grues', 'Domaine-public-NPS', f['page'])); self.assertIn('nps-parcs', ranger.NOMS)

    def test_un_original_change_apres_une_premiere_lecture_est_encore_vu(self):
        """L'empreinte est gardée en mémoire, car une scène relit la même prise des dizaines de fois : elle ne doit pas cacher un changement."""
        s = original(151, coup()); provenance.provenance(s); p = ATELIER / s; b = bytearray(p.read_bytes()); b[-30] ^= 1; date = p.stat().st_mtime_ns
        p.write_bytes(bytes(b)); os.utime(p, ns=(date + 10 ** 9, date + 10 ** 9))
        with self.assertRaises(AssertionError): provenance.provenance(s)

    def test_une_source_inconnue_arrete_tout(self):
        p = ATELIER / 'brut' / 'ailleurs' / 'x.wav'; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b'x')
        with self.assertRaises(KeyError): provenance.provenance('brut/ailleurs/x.wav')

    def test_seules_les_licences_qui_permettent_la_vente_passent(self):
        for u, n in {'http://creativecommons.org/publicdomain/zero/1.0/': 'CC0-1.0', 'https://www.creativecommons.org/licenses/by/4.0': 'CC-BY-4.0', 'https://creativecommons.org/publicdomain/mark/1.0/': 'PDM-1.0', 'http://creativecommons.org/licenses/by/3.0/': 'CC-BY-3.0'}.items():
            self.assertEqual(prendre.licence(u), n)
            self.assertEqual(provenance.identifiant(u), n)
        for u in ('https://creativecommons.org/licenses/by-nc/4.0/', 'https://creativecommons.org/licenses/by-sa/4.0/', 'https://creativecommons.org/licenses/by-nd/4.0/', 'https://creativecommons.org/licenses/by/4.0/../by-nc/4.0/', 'https://exemple.fr/publicdomain/zero/1.0/', '', None):
            with self.subTest(adresse=u):
                self.assertIsNone(prendre.licence(u))
                with self.assertRaises(ValueError): provenance.identifiant(u)

    def test_chaque_source_connue_a_son_nom_et_son_texte(self):
        """Une source ajoutée à provenance.py sans son nom dans ranger.py arrêtait le rangement au milieu."""
        connues = set(re.findall(r"source='([a-z0-9-]+)'", (OUTILS / 'provenance.py').read_text(encoding='utf-8')))
        self.assertGreaterEqual(len(connues), 7); self.assertEqual(set(), connues - set(ranger.NOMS))

    def test_l_ecoute_automatique_lit_ses_modeles_dans_l_atelier(self):
        """Rien de lourd à côté du code : les modèles et les originaux vivent dans l'atelier, hors du dépôt."""
        for p in sorted(OUTILS.glob('*.py')):
            if p.name != 'chemins.py': self.assertNotRegex(p.read_text(encoding='utf-8'), r"__file__\).*'(modeles|brut|rapports|reseau)", p.name)

    def test_un_nom_distant_ne_sort_pas_de_son_dossier(self):
        for n in ('../../etc/passwd', '/etc/passwd', '..', 'a/../../b.wav', 'é è.wav'):
            with self.subTest(nom=n): self.assertRegex(prendre.nom_sur(n), r'^[A-Za-z0-9_-][A-Za-z0-9._-]*$')

    def test_une_page_web_n_est_pas_un_son(self):
        p = ATELIER / 'page.wav'
        p.write_bytes(b'<!DOCTYPE html><html></html>')
        self.assertFalse(prendre.audio(p))

    def test_les_sons_faits_par_une_ia_sont_signales(self):
        self.assertTrue(bsd_cherche.IA.search('This loop was AI generated with Suno'))
        self.assertFalse(bsd_cherche.IA.search('Rain on a tin roof, main street'))


if __name__ == '__main__':
    unittest.main()
