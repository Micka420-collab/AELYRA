"""Essais du montage : des scènes posées sur une ligne de temps, des courts récits à écouter, et la table « scène, son ».

Dépendances : numpy, scipy, soundfile, soxr. Rien n'est téléchargé, et aucun son rangé n'est demandé.
"""
import contextlib, fnmatch, io, json, pathlib, runpy, unittest
from unittest import mock

import numpy as np
import soundfile as sf

from .atelier import ATELIER, BY4, OUTILS, RECETTES, SR, coup, dossier, force, hauteur, lancer, original      # avant les outils : il choisit le dossier où ils travaillent

import chemins, monter, recit, sonie, table_scenes

RANGES = {l['dossier']: l['sons'] for l in json.loads((OUTILS.parent / 'provenance.json').read_text(encoding='utf-8'))['lots']}


def voyelle(duree, hz=140., niveau=.2):
    """Une voix tenue : huit harmoniques, sans attaque."""
    t = np.arange(int(duree * SR)) / SR
    return niveau * sum(np.sin(2 * np.pi * k * hz * t + k) / k for k in range(1, 9))


class Tenir(unittest.TestCase):
    def test_une_voyelle_trop_courte_est_tenue_sans_trou_ni_saut_de_hauteur(self):
        court = voyelle(.07); y = monter.tenir(court, .4)
        self.assertEqual(len(y), int(.4 * SR)); np.testing.assert_array_equal(y[:len(court) - int(.035 * SR)], court[:len(court) - int(.035 * SR)], 'l’attaque reste celle de la prise')
        self.assertAlmostEqual(hauteur(y[:int(.34 * SR)]), 140, delta=1)
        n = 3 * SR // 140; niveaux = [force(y[k:k + n]) for k in range(0, int(.34 * SR), n)]; self.assertLess(max(niveaux) - min(niveaux), .5, 'de trois périodes en trois périodes, ni trou ni bosse')
        self.assertLess(np.abs(np.diff(y)).max(), 1.3 * np.abs(np.diff(court)).max(), 'aucun claquement'); self.assertLess(abs(y[-1]), 1e-4)

    def test_une_voix_qui_baisse_continue_de_baisser_du_meme_pas(self):
        """La suite se raccorde à la force où la voix en était : elle ne remonte jamais d'un coup."""
        court = voyelle(.07) * np.linspace(1, .4, int(.07 * SR)); y = monter.tenir(court, .25); n = 3 * SR // 140; pas = np.diff([force(y[k:k + n]) for k in range(0, int(.19 * SR), n)])
        self.assertTrue(all(-4 < p < -1 for p in pas), pas)

    def test_une_voyelle_plus_longue_que_demande_est_raccourcie(self):
        self.assertEqual(len(monter.tenir(voyelle(.5), .2)), int(.2 * SR))

    def test_une_prise_trop_courte_est_refusee(self):
        for x, d in ((voyelle(.02), .2), (voyelle(.2), 0)):
            with self.assertRaisesRegex(ValueError, 'trop courte'): monter.tenir(x, d)


class Corps(unittest.TestCase):
    PARTIELS = [[220., 0., 1.2], [554.4, -12., .6]]
    def frapper(self, contact_ms):
        """Un marteau dur touche un demi-millième de seconde ; un marteau plus mou, trois fois plus longtemps, et il donne deux fois moins à la note aiguë."""
        return np.concatenate([np.sin(np.linspace(0, np.pi, int(contact_ms * SR / 1000))), np.zeros(SR // 100)])

    def test_chaque_note_culmine_au_niveau_ecrit_quel_que_soit_le_coup(self):
        for contact_ms in (.5, 1.5):
            with self.subTest(contact_ms=contact_ms):
                x = self.frapper(contact_ms); y = monter.corps(x, dict(partiels=self.PARTIELS)); t = np.arange(len(y)) / SR
                forces = [abs((y * np.exp(-2j * np.pi * hz * t)).sum()) / tombe for hz, _, tombe in self.PARTIELS]      # une note qui s'éteint : sa raie vaut son départ multiplié par sa durée
                self.assertAlmostEqual(20 * np.log10(forces[1] / forces[0]), -12, delta=1)
                self.assertAlmostEqual((y ** 2).sum() / (x ** 2).sum(), 1, places=6, msg='le corps rend la force qu’on lui donne')

    def test_chaque_note_s_eteint_a_son_rythme(self):
        for hz, _, tombe in self.PARTIELS:
            with self.subTest(hz=hz):
                y = monter.corps(self.frapper(.5), dict(partiels=[[hz, 0., tombe]])); n = int(.02 * SR); e = [force(y[k:k + n]) for k in range(n, int(.8 * tombe * SR), n)]
                self.assertAlmostEqual(-60 / (np.polyfit(np.arange(len(e)) * .02, e, 1)[0]), tombe, delta=.04 * tombe)


class Feler(unittest.TestCase):
    def test_la_felure_gresille_tant_que_la_cloche_est_forte_puis_se_tait(self):
        t = np.arange(SR) / SR; x = .5 * np.sin(2 * np.pi * 500 * t) * np.exp(-5 * t); y = monter.feler(x, .3)
        self.assertLess(y.max(), .55 * x.max()); self.assertLess(y.min(), .8 * x.min(), 'un seul côté de l’onde bute')
        octave = lambda z, a, b: np.abs(np.fft.rfft(z[int(a * SR):int(b * SR)] * np.hanning(int(b * SR) - int(a * SR)), SR))[1000] / np.abs(np.fft.rfft(z[int(a * SR):int(b * SR)] * np.hanning(int(b * SR) - int(a * SR)), SR))[500]
        self.assertGreater(octave(y, .0, .1), .1); self.assertLess(octave(x, .0, .1), .001); self.assertLess(octave(y, .6, .9), .001, 'sous le seuil, la cloche sonne juste')

    def test_une_felure_hors_de_0_a_1_est_refusee(self):
        for s in (0, -.1, 1.01):
            with self.assertRaisesRegex(ValueError, 'hors de 0 à 1'): monter.feler(np.ones(SR), s)


class Semis(unittest.TestCase):
    def semer(self, **k):
        s = {**dict(n=24, graine=5, de=1., jusqu=9., niveau_db=[-20, 0], coupe_haut=[500, 8000], place=[-.8, .8], vitesse=[.8, 1.2], ecart_s=.1), **k}
        return monter.semer(dict(role='gouttes', prises=[['a.wav', 0, .5], ['b.wav', 0, .5], ['c.wav', 1, 1.5]], semis=s, sortie_ms=30, pente_haut=2))

    def test_la_meme_graine_rend_la_meme_scene(self):
        self.assertEqual(self.semer(), self.semer()); self.assertNotEqual(self.semer(), self.semer(graine=6))

    def test_les_passages_respectent_leurs_bornes_et_leur_ecart(self):
        L = self.semer(); a = [q['a'] for q in L]; self.assertEqual(len(L), 24); self.assertEqual(a, sorted(a)); self.assertTrue(1 <= a[0] and a[-1] <= 9); self.assertGreaterEqual(min(np.diff(a)), .1)
        for cle, bas, haut in (('niveau_db', -20, 0), ('place', -.8, .8), ('vitesse', .8, 1.2), ('coupe_haut', 500, 8000)): self.assertTrue(all(bas <= q[cle] <= haut for q in L), cle)
        self.assertTrue(all((q['role'], q['sortie_ms'], q['pente_haut']) == ('gouttes', 30, 2) for q in L))

    def test_deux_passages_qui_se_suivent_ne_viennent_pas_de_la_meme_prise(self):
        for g in range(12):
            L = self.semer(graine=g); self.assertFalse([1 for p, q in zip(L, L[1:]) if p['source'] == q['source']], g)

    def test_plus_un_passage_est_faible_plus_il_est_sourd(self):
        L = sorted(self.semer(), key=lambda q: q['niveau_db']); self.assertEqual([q['coupe_haut'] for q in L], sorted(q['coupe_haut'] for q in L)); self.assertGreater(L[-1]['coupe_haut'] / L[0]['coupe_haut'], 4)

    def test_une_densite_rassemble_les_passages(self):
        a = [q['a'] for q in self.semer(n=60, ecart_s=0, densite=[[1, 0], [4, 0], [5, 1], [6, 0], [9, 0]])]; self.assertTrue(all(4 <= t <= 6 for t in a))

    def test_trop_de_passages_pour_la_place_sont_refuses(self):
        with self.assertRaisesRegex(ValueError, 'ne tiennent pas'): self.semer(n=100, ecart_s=.2)


class Scene(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.b = original(701, coup(hz=500)), original(702, coup(hz=2500, niveau=.05, graine=2), auteur='Une autre', licence=BY4)

    def piste(self, source=None, a=0., **k): return dict(source=source or self.a, debut=.45, fin=.9, a=a, entree_ms=0, caler=False, **k)
    def scene(self, *pistes, duree=2., **k): return dict(nom='scene_01', geste='un essai', duree_s=duree, pistes=list(pistes), **{**dict(entree_ms=0, sortie_ms=0), **k})

    def test_chaque_piste_part_a_son_heure_et_a_son_niveau(self):
        y = monter.monter(self.scene(self.piste(a=.2), self.piste(self.b, a=1.2, niveau_db=-15)))[:, 0]
        self.assertEqual(len(y), 2 * SR)
        for depart, niveau, hz in ((.2, -23, 500), (1.2, -38, 2500)):
            z = y[int((depart - .1) * SR):int((depart + .6) * SR)]; k = np.flatnonzero(np.abs(z) > .1 * np.abs(z).max())[0] / SR
            self.assertAlmostEqual(k, .15, delta=.005); self.assertAlmostEqual(sonie.courte(z[:, None]), niveau, delta=.1); self.assertAlmostEqual(hauteur(z), hz, delta=15)

    def test_la_courbe_la_vitesse_et_le_filtre_agissent_dans_cet_ordre(self):
        lent = monter.sec(self.piste(vitesse=.5)); droit = monter.sec(self.piste()); self.assertAlmostEqual(len(lent) / len(droit), 2, places=3); self.assertAlmostEqual(hauteur(lent), 250, delta=8)
        plat = monter.sec(self.piste(courbe=[[0, 0], [.2, 0], [.2001, -40], [1, -40]])); np.testing.assert_allclose(plat[:int(.19 * SR)], droit[:int(.19 * SR)]); self.assertAlmostEqual(force(plat[int(.25 * SR):]) - force(droit[int(.25 * SR):]), -40, delta=.1)
        net, doux = (monter.sec(self.piste(self.b, coupe_haut=600, pente_haut=p, niveau_db=0)) for p in (4, 1)); self.assertAlmostEqual(sonie.courte(net[:, None]), -23, delta=.05); self.assertAlmostEqual(sonie.courte(doux[:, None]), -23, delta=.05)

    def test_un_son_qui_passe_va_d_une_oreille_a_l_autre(self):
        x = np.ones(SR); y = monter.placer(x, [-1, 1]); np.testing.assert_allclose(y[0], [1, 0], atol=1e-9); np.testing.assert_allclose(y[-1], [0, 1], atol=1e-4); np.testing.assert_allclose((y ** 2).sum(axis=1), 1)
        for place in ([-1.1, 0], 1.5):
            with self.assertRaisesRegex(ValueError, 'hors de l’image'): monter.placer(x, place)

    def test_une_place_ouvre_la_stereo_et_rien_d_autre(self):
        self.assertEqual(monter.monter(self.scene(self.piste())).shape[1], 1); self.assertEqual(monter.monter(self.scene(self.piste(place=.5), self.piste(a=1))).shape[1], 2)
        y = monter.monter(self.scene(self.piste(), canaux=2)); np.testing.assert_allclose(y[:, 0], y[:, 1])

    def test_une_piste_hors_de_la_scene_est_refusee(self):
        for a in (-.1, 2.):
            with self.assertRaisesRegex(ValueError, 'hors de la scène'): monter.monter(self.scene(self.piste(a=a)))

    def test_un_fondu_fait_tourner_la_scene_en_rond(self):
        souffle = original(703, np.random.default_rng(9).normal(0, .05, 6 * SR)); y = monter.monter(self.scene(dict(source=souffle, debut=.5, fin=5.5, a=0., caler=False, entree_ms=0, sortie_ms=0), duree=3., fondu=1.5))
        self.assertEqual(len(y), 3 * SR); d = np.abs(np.diff(y[:, 0])); self.assertLess(abs(y[0, 0] - y[-1, 0]), d.max()); self.assertLess(abs(force(y[:SR]) - force(y[2 * SR:])), .6)

    def test_une_scene_enroulee_rend_au_debut_ce_qui_depasse_la_fin(self):
        """Un coup donné à la fin s'éteint au début, et une nappe plus longue que la boucle en fait plusieurs fois le tour."""
        nappe = original(705, np.random.default_rng(4).normal(0, .05, 4 * SR)); L = [self.piste(a=.1), self.piste(self.b, a=.8, place=.6), dict(source=nappe, debut=.2, fin=3.6, a=.45, caler=False, entree_ms=0, sortie_ms=0, niveau_db=-20, place=-.3)]
        droite, ronde = monter.monter(self.scene(*L, duree=5.)), monter.monter(self.scene(*L, duree=1., enroule=True)); self.assertEqual(ronde.shape, (SR, 2))
        np.testing.assert_allclose(ronde, sum(droite[k * SR:(k + 1) * SR] for k in range(5)), atol=1e-12); self.assertGreater(force(droite[3 * SR:int(3.5 * SR)]), -60, 'la nappe fait bien quatre tours')
        with self.assertRaisesRegex(ValueError, 'fondue ou enroulée'): monter.monter(self.scene(*L, enroule=True, fondu=.5))
        d = dossier(); r, c = d / 'r.json', d / 'c.json'; r.write_text(json.dumps([self.scene(self.piste(a=.8), duree=1., **k) | dict(nom=n) for n, k in (('ronde_01', dict(enroule=True)), ('droite_01', {}))]), encoding='utf-8'); z = lancer('monter.py', r, d / 'sons', c); self.assertEqual(z.returncode, 0, z.stderr)
        ronde, droite = json.loads(c.read_text(encoding='utf-8')); self.assertEqual((ronde.get('boucle'), droite.get('boucle')), (True, None)); self.assertEqual([x['traitement'][-1] == 'ce qui dépasse la fin revient au début' for x in (ronde, droite)], [True, False])

    def test_un_ronflement_retire_laisse_les_notes_voisines(self):
        """Le secteur ronfle à 100 Hz sous de vrais fils qui chantent un ré : l'un s'en va, les deux autres ne bougent pas."""
        t = np.arange(4 * SR) / SR; fils = original(706, .1 * np.sin(2 * np.pi * 146.83 * t) + .05 * np.sin(2 * np.pi * 293.66 * t) + .2 * np.sin(2 * np.pi * 100 * t)); p = dict(source=fils, debut=0., fin=4., a=0., role='le fil', caler=False, entree_ms=0, sortie_ms=0)
        def raie(x, hz): m = slice(SR, 3 * SR); return 20 * np.log10(np.abs((x[m] * np.hanning(2 * SR) * np.exp(-2j * np.pi * hz * t[m])).mean()) + 1e-12)
        avant, apres = monter.sec(p), monter.sec({**p, 'sans_raies': [100]}); self.assertAlmostEqual(raie(avant, 100) - raie(avant, 146.83), 6.02, delta=.1)
        self.assertLess(raie(apres, 100) - raie(apres, 146.83), -50); self.assertAlmostEqual(raie(apres, 146.83) - raie(apres, 293.66), 6.02, delta=.1)
        l = self.scene({**p, 'sans_raies': [100, 200]}, duree=4.); self.assertIn('raies retirées : 100, 200 Hz', monter.raconter(l, monter.citer(l)))

    def test_l_echo_d_un_lieu_entoure_la_piste_sans_la_deplacer(self):
        from .test_outils import salle
        lieu = dict(source=original(704, salle(1.2, .5)[0]), impact=1.5, duree_s=1.5, nom='une salle d’essai'); sec, mouille = (monter.monter(self.scene(self.piste(a=.1, **k))) for k in ({}, dict(echo=dict(lieu=lieu, db=-6))))
        self.assertEqual(sec.shape, mouille.shape); n = int(.01 * SR); a = int(.15 * SR); self.assertLess(np.abs(mouille[a:a + 48] - sec[a:a + 48]).max(), .1 * np.abs(sec).max(), 'l’attaque reste nette')
        self.assertGreater(force(mouille[int(1. * SR):int(1.2 * SR)]) - force(sec[int(1. * SR):int(1.2 * SR)]), 20, 'l’écho continue après la prise')

    def test_un_passage_repete_est_cite_une_fois_et_compte(self):
        l = self.scene(self.piste(role='pas'), self.piste(a=.5, role='pas'), self.piste(self.b, a=1, role='éclat', vitesse=1.5)); P = monter.citer(l)
        self.assertEqual([(q['auteur'], q.get('nombre'), q.get('vitesse')) for q in P], [('Une personne', 2, None), ('Une autre', None, 1.5)])
        dit = monter.raconter(l, P); self.assertEqual(dit[0], 'montage : 3 passages de 2 vraies prises'); self.assertIn('lu 1.5 fois la vitesse', dit[2])

    def test_refaire_une_famille_garde_les_autres_et_leur_ordre(self):
        L = [self.scene(self.piste(), self.piste(self.b, a=.5)) | dict(nom=n) for n in ('porte_01', 'clef_01', 'clef_02')]; d = dossier(); r, s, c = d / 'r.json', d / 'sons', d / 'c.json'
        r.write_text(json.dumps(L), encoding='utf-8'); z = lancer('monter.py', r, s, c); self.assertEqual(z.returncode, 0, z.stderr); avant = json.loads(c.read_text(encoding='utf-8')); self.assertEqual([x['nom'] for x in avant], ['porte_01.wav', 'clef_01.wav', 'clef_02.wav'])
        self.assertEqual([(q['auteur'], q['licence']) for q in avant[0]['couches']], [('Une personne', 'CC0-1.0'), ('Une autre', 'CC-BY-4.0')]); self.assertTrue(all(x['crete_dbtp'] <= -1 + 1e-6 for x in avant))
        for l in L: l['geste'] = 'un autre geste'
        r.write_text(json.dumps(L), encoding='utf-8'); porte = (s / 'porte_01.wav').stat().st_mtime_ns; z = lancer('monter.py', r, s, c, 'clef'); self.assertEqual(z.returncode, 0, z.stderr)
        self.assertEqual([(x['nom'], x['geste']) for x in json.loads(c.read_text(encoding='utf-8'))], [('porte_01.wav', 'un essai'), ('clef_01.wav', 'un autre geste'), ('clef_02.wav', 'un autre geste')]); self.assertEqual((s / 'porte_01.wav').stat().st_mtime_ns, porte)

    def test_un_nom_en_double_ou_mal_ecrit_est_refuse(self):
        d = dossier(); r = d / 'r.json'
        for noms in (('porte_01', 'porte_01'), ('../porte_01',), ('Porte_01',)):
            r.write_text(json.dumps([self.scene(self.piste()) | dict(nom=n) for n in noms]), encoding='utf-8'); z = lancer('monter.py', r, d / 'sons', d / 'c.json')
            with self.subTest(noms=noms): self.assertNotEqual(z.returncode, 0); self.assertIn('nom en double', z.stderr); self.assertFalse(list((d / 'sons').glob('*.wav')))


class Recit(unittest.TestCase):
    """Une racine en miniature : sons/essai/ avec son catalogue, et musique/ sans catalogue."""
    @classmethod
    def setUpClass(cls):
        cls.R = dossier(); d = cls.R / 'sons' / 'essai'; d.mkdir(parents=True); (cls.R / 'musique').mkdir(); t = np.arange(SR) / SR
        sf.write(str(d / 'coup_01.wav'), coup(.6, .05, 800, .8), SR, subtype='PCM_24'); sf.write(str(d / 'nappe_01.wav'), np.random.default_rng(2).normal(0, .03, (SR, 2)), SR, subtype='PCM_24'); sf.write(str(d / 'faible_01.wav'), coup(.6, .05, 800, .01), SR, subtype='PCM_24')
        sf.write(str(cls.R / 'musique' / 'pas_01.wav'), .3 * np.sin(2 * np.pi * 60 * t)[:, None] * np.hanning(SR)[:, None], SR, subtype='PCM_24')
        q = lambda n: dict(sha256_original='0' * 64, original=f'bsd/{n}.wav', source='bsd', titre=f'T{n}', auteur=f'A{n}', licence='CC0-1.0', licence_url='https://creativecommons.org/publicdomain/zero/1.0/', page=f'https://freesound.org/s/{n}/', role='corps')
        (d / 'catalogue.json').write_text(json.dumps({'sons': [dict(fichier='coup_01.wav', **q(1), couches=[q(1), q(2)]), dict(fichier='nappe_01.wav', **q(3)), dict(fichier='faible_01.wav', **q(1))]}), encoding='utf-8')

    def p(self, son='coup_01', a=0., fort=-20, **k): return dict(son=son if '/' in son else f'sons/essai/{son}.wav', a=a, fort=fort, **k)
    def scene(self, *P, duree=6.): return dict(nom='recit_essai', geste='un essai', duree_s=duree, pistes=list(P))

    def test_un_chemin_ne_sort_pas_du_dossier(self):
        for c in ('../secret.wav', 'sons/../../secret.wav', '/etc/passwd'):
            with self.subTest(chemin=c), self.assertRaisesRegex(ValueError, 'chemin refusé'): recit.chemin(self.R, c)

    def test_une_nappe_tourne_aussi_longtemps_qu_on_la_tient(self):
        x = recit.lire(self.R, self.p('nappe_01')); self.assertEqual(x.shape, (SR, 2)); y = recit.lire(self.R, self.p('nappe_01', tenir=2.5, de=.25)); self.assertEqual(len(y), int(2.5 * SR))
        np.testing.assert_array_equal(y[:int(.75 * SR)], x[int(.25 * SR):]); np.testing.assert_array_equal(y[int(.75 * SR):int(1.75 * SR)], x)

    def test_on_regle_ce_que_l_on_entend_pas_un_gain(self):
        for son in ('coup_01', 'faible_01', 'nappe_01'):
            with self.subTest(son=son): self.assertAlmostEqual(sonie.courte(recit.piste(self.R, self.p(son, fort=-27))), -27 + (3.01 if son != 'nappe_01' else 0), delta=.1)      # un son mono au centre sort des deux oreilles
        loin = recit.piste(self.R, self.p('nappe_01', fort=-27, loin_hz=500)); self.assertAlmostEqual(sonie.courte(loin), -27, delta=.1); pres = recit.piste(self.R, self.p('nappe_01', fort=-27))
        aigus = lambda z: (np.abs(np.fft.rfft(z[:, 0]))[8000:] ** 2).sum() / (np.abs(np.fft.rfft(z[:, 0])) ** 2).sum(); self.assertLess(aigus(loin), .2 * aigus(pres))

    def test_une_place_penche_sans_perdre_de_force(self):
        x = np.ones((10, 1)); np.testing.assert_allclose(recit.poser(x, 0), 1); np.testing.assert_allclose(recit.poser(x, -1)[0], [2 ** .5, 0], atol=1e-9)
        for v in (-.6, .3, 1): self.assertAlmostEqual((recit.poser(x, v)[0] ** 2).sum(), 2)
        np.testing.assert_allclose(recit.poser(np.ones((3, 2)), .25)[0], [.75, 1])

    def test_les_fondus_commencent_et_finissent_a_zero(self):
        y = recit.piste(self.R, self.p('nappe_01', tenir=3., monte=1, baisse=.5)); self.assertEqual(np.abs(y[0]).max(), 0); self.assertLess(np.abs(y[-1]).max(), 1e-6); self.assertLess(force(y[:SR // 4]), force(y[SR:2 * SR]) - 10)

    def test_un_choc_est_retenu_avant_d_arriver_et_rien_d_autre_ne_bouge(self):
        n = 2 * SR; doux = .1 * np.sin(2 * np.pi * 300 * np.arange(n) / SR); y = np.repeat(doux[:, None], 2, axis=1); c = SR; y[c:c + 480] += 1.5 * np.hanning(480)[:, None]; z = recit.retenir(y, .8)
        self.assertLessEqual(np.abs(z).max(), .8 + 1e-3); self.assertGreater(np.abs(z).max(), .7); loin = c - int(.02 * SR); np.testing.assert_allclose(z[:loin], y[:loin], rtol=1e-9)
        g = np.abs(z[c - 96:c, 0]).max() / np.abs(y[c - 96:c, 0]).max(); self.assertLess(g, .9, 'le niveau descend juste avant le choc'); gain = lambda s: np.abs(z[c + int(s * SR):c + int(s * SR) + 480, 0]).max() / np.abs(y[c + int(s * SR):c + int(s * SR) + 480, 0]).max()
        self.assertLess(gain(.04), .75, 'puis il remonte sans hâte'); self.assertGreater(gain(.2), gain(.04) + .1); np.testing.assert_allclose(z[-SR // 10:], y[-SR // 10:], rtol=.01)
        np.testing.assert_allclose(recit.retenir(.5 * y / np.abs(y).max(), .8), .5 * y / np.abs(y).max(), rtol=1e-12)

    def test_la_scene_garde_sa_crete_et_sa_duree(self):
        y = recit.monter(self.scene(self.p('nappe_01', tenir=6, fort=-40), self.p('coup_01', a=2., fort=-8), self.p('musique/pas_01.wav', a=4., fort=-20)), self.R); self.assertEqual(y.shape, (6 * SR, 2)); self.assertLessEqual(sonie.crete_vraie(y), recit.PLAFOND + 1e-6)
        k = np.abs(y).max(axis=1).argmax() / SR; self.assertAlmostEqual(k, 2.05, delta=.02); self.assertLess(np.abs(y[-1]).max(), 1e-6)
        with self.assertRaisesRegex(ValueError, 'part après la fin'): recit.monter(self.scene(self.p(a=6.)), self.R)

    def test_chaque_prise_entendue_est_citee_une_fois_meme_a_travers_la_musique(self):
        O = recit.origines(self.scene(self.p(), self.p('faible_01'), self.p('musique/pas_01.wav', d_apres=['sons/essai/nappe_01.wav'])), self.R)
        self.assertEqual([(q['auteur'], q['role']) for q in O], [('A1', 'entendue dans sons/essai/coup_01.wav'), ('A2', 'entendue dans sons/essai/coup_01.wav'), ('A3', 'entendue dans sons/essai/nappe_01.wav')]); self.assertNotIn('couches', O[0])

    def test_un_son_sans_catalogue_et_sans_origine_arrete_tout(self):
        with self.assertRaises((KeyError, FileNotFoundError)): recit.origines(self.scene(self.p('musique/pas_01.wav')), self.R)

    def test_la_commande_ne_refait_que_la_scene_nommee(self):
        d = dossier(); r, s, c = d / 'r.json', d / 'sons', d / 'c.json'; L = [self.scene(self.p(), duree=2.) | dict(nom=n) for n in ('recit_a', 'recit_b')]; r.write_text(json.dumps(L), encoding='utf-8')
        z = lancer('recit.py', r, self.R, s, c); self.assertEqual(z.returncode, 0, z.stderr); a = (s / 'recit_a.wav').stat().st_mtime_ns
        L[1]['geste'] = 'autre'; r.write_text(json.dumps(L), encoding='utf-8'); z = lancer('recit.py', r, self.R, s, c, 'recit_b'); self.assertEqual(z.returncode, 0, z.stderr)
        F = json.loads(c.read_text(encoding='utf-8')); self.assertEqual([(f['nom'], f['geste'], len(f['couches'])) for f in F], [('recit_a.wav', 'un essai', 2), ('recit_b.wav', 'autre', 2)]); self.assertEqual((s / 'recit_a.wav').stat().st_mtime_ns, a)


class Table(unittest.TestCase):
    def setUp(self):
        self.R = dossier(); d = self.R / 'sons' / 'essai'; d.mkdir(parents=True)
        for n in ('porte_01', 'porte_02', 'cloche_01'): (d / f'{n}.wav').write_bytes(b'')
        (d / 'porte_notes.txt').write_bytes(b''); (d / 'catalogue.json').write_text(json.dumps({'sons': [dict(fichier='porte_01.wav', duree_s=1.25), dict(fichier='porte_02.wav', duree_s=2.)]}), encoding='utf-8')
        self.livret = {'records': [{'id': 'sc_a', 'title': 'La porte', 'beats': [{'at': 'q_a.un', 'caption': '[une porte]', 'hear': 'Une porte grince.'}, {'cue': 'q_a.deux', 'caption': '[un chant]'}, {'at': 'q_a.rien'}]}]}

    def ligne(self, **k): return {**dict(n=1, scene='sc_a', repere='q_a.un', legende='[une porte]', qui='bruits', jouer=[dict(sons='sons/essai/porte_*.wav', mode='au hasard', note='')]), **k}
    def chant(self, **k): return self.ligne(**{**dict(n=2, repere='q_a.deux', legende='[un chant]', qui='musique', jouer=[]), **k})

    def test_un_motif_devient_la_liste_de_ses_fichiers(self):
        T, fautes = table_scenes.dresser([self.ligne(), self.chant()], self.R, self.livret); self.assertEqual(fautes, []); j = T[0]['jouer'][0]
        self.assertEqual((j['fichiers'], j['duree_s']), (['sons/essai/porte_01.wav', 'sons/essai/porte_02.wav'], [1.25, 2.])); self.assertEqual((T[0]['titre'], T[0]['on_entend']), ('La porte', 'Une porte grince.'))
        p = table_scenes.en_page(T); self.assertIn('## La porte', p); self.assertIn('- `sons/essai/porte_*.wav` (2 fichiers, au hasard, 2,0 s)', p); self.assertIn('- Fil de la musique', p)

    def test_un_motif_ne_sort_pas_du_dossier(self):
        for m in ('../sons/essai/porte_01.wav', '/etc/*.wav', 'sons/*/porte_01.wav'):
            with self.subTest(motif=m), self.assertRaisesRegex(ValueError, 'chemin refusé'): table_scenes.trouver(self.R, m)
        self.assertEqual(table_scenes.trouver(self.R, 'sons/absent/porte_*.wav'), [])

    def test_chaque_faute_est_nommee(self):
        seule = lambda l, *reste: ' | '.join(table_scenes.dresser([l, *reste], self.R, self.livret)[1]); j = lambda **k: [{**dict(sons='sons/essai/cloche_*.wav', mode='une fois', note=''), **k}]
        for attendu, l in (('on ne sait pas qui fournit', self.ligne(qui='personne')), ('des sons annoncés mais aucun donné', self.ligne(jouer=[])), ('aucun fichier pour', self.ligne(jouer=j(sons='sons/essai/fenetre_*.wav'))), ('façon de jouer inconnue', self.ligne(jouer=j(mode='peut-être'))), ('le livret n’a pas', self.ligne(legende='[une fenêtre]'))):
            with self.subTest(faute=attendu): self.assertIn(attendu, seule(l, self.chant()))
        self.assertIn('la table non', seule(self.ligne())); self.assertIn('deux lignes pour', seule(self.ligne(), self.ligne(n=3), self.chant())); self.assertEqual(seule(self.ligne(), self.chant()), '')

    def test_rien_n_est_ecrit_tant_qu_une_ligne_est_fausse(self):
        d = dossier(); (d / 'livret.json').write_text(json.dumps(self.livret), encoding='utf-8')
        for L, juste in (([self.ligne()], False), ([self.ligne(), self.chant()], True)):
            (d / 't.json').write_text(json.dumps(L), encoding='utf-8'); z = lancer('table_scenes.py', d / 't.json', self.R, d / 'TABLE', d / 'livret.json')
            self.assertEqual((z.returncode == 0, (d / 'TABLE.json').exists(), (d / 'TABLE.md').exists()), (juste,) * 3, z.stderr)


class HistoireRangee(unittest.TestCase):
    """Ce que le dépôt dit de l'histoire : la recette, les sons rangés et la table « scène, son » doivent parler des mêmes sons."""
    def test_la_recette_ecrit_exactement_les_sons_ranges(self):
        """histoire.json pèse un mégaoctet et se refabrique en une seconde : seul son script est dans le dépôt."""
        d = dossier()
        with mock.patch.object(chemins, 'RECETTES', d), contextlib.redirect_stdout(io.StringIO()): runpy.run_path(str(RECETTES / 'ecrire_histoire.py'), run_name='__main__')
        L, regles = (json.loads((d / f'{n}.json').read_text(encoding='utf-8')) for n in ('histoire', 'regles_histoire')); ranges = {s['fichier']: s for s in RANGES['histoire']}
        self.assertEqual({l['nom'] + '.wav' for l in L}, set(ranges)); self.assertEqual({n.rsplit('_', 1)[0] for n in ranges}, set(regles)); self.assertEqual(sum(r['n'] for r in regles.values()), len(ranges))
        for l in L:
            with self.subTest(son=l['nom']): self.assertAlmostEqual(l['duree_s'], ranges[l['nom'] + '.wav']['duree_s'], delta=.002); self.assertEqual(l['geste'], ranges[l['nom'] + '.wav']['usage'])

    def test_chaque_recit_est_fait_de_sons_ranges(self):
        L = json.loads((RECETTES / 'recit.json').read_text(encoding='utf-8')); self.assertEqual({(l['nom'] + '.wav', l['duree_s']) for l in L}, {(s['fichier'], s['duree_s']) for s in RANGES['recit']})
        for l in L:
            for p in l['pistes']:
                for son in p.get('d_apres', [p['son']]):
                    with self.subTest(recit=l['nom'], son=son): _, d, f = son.split('/'); self.assertIn(f, {s['fichier'] for s in RANGES[d]})

    def test_la_table_ne_cite_que_des_sons_ranges(self):
        T = json.loads((RECETTES / 'table_histoire.json').read_text(encoding='utf-8')); self.assertEqual([l['n'] for l in T], list(range(1, len(T) + 1))); vus = set()
        for l in T:
            self.assertIn(l['qui'], table_scenes.QUI); self.assertEqual(l['qui'] == 'bruits', bool(l['jouer']), l['n'])
            for j in l['jouer']:
                self.assertIn(j['mode'], table_scenes.MODES); q = pathlib.PurePosixPath(j['sons'])
                if q.parts[0] != 'sons': continue      # les sons de la musique vivent dans le dossier de son fil
                trouves = fnmatch.filter([s['fichier'] for s in RANGES[q.parts[1]]], q.name); vus |= {(q.parts[1], f) for f in trouves}
                with self.subTest(ligne=l['n'], motif=j['sons']): self.assertTrue(trouves)
        famille = lambda f: f.rsplit('_', 1)[0]; self.assertEqual({famille(s['fichier']) for s in RANGES['histoire']} - {famille(f) for d, f in vus if d == 'histoire'}, set(), 'une famille que la table n’emploie nulle part')


if __name__ == '__main__':
    unittest.main()
