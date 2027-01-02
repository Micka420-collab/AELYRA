"""Essais des outils sur des sons fabriqués, dont la bonne réponse est connue d'avance.

Dépendances : numpy, scipy, soundfile, soxr. Rien n'est téléchargé.
"""
import contextlib, hashlib, io, json, os, pathlib, re, struct, subprocess, sys, tempfile, unittest

import numpy as np
import soundfile as sf

OUTILS = pathlib.Path(__file__).resolve().parents[1] / 'outils'
DOSSIER = tempfile.TemporaryDirectory(prefix='atelier-sons-')
ATELIER = pathlib.Path(DOSSIER.name).resolve()
os.environ['AELYRA_ATELIER_SONS'] = str(ATELIER)          # avant tout import des outils : ils lisent ce dossier
sys.path.insert(0, str(OUTILS))

import bsd_cherche, boucler, couches, decouper, deposer, empreinte, prendre, provenance, ranger, sonie  # noqa: E402

SR = 48000
CC0 = 'https://creativecommons.org/publicdomain/zero/1.0/'
BY4 = 'https://creativecommons.org/licenses/by/4.0/'


def tearDownModule():
    DOSSIER.cleanup()


def coup(duree=1.0, a=.5, hz=900, niveau=.5, graine=1):
    """Un fond très faible, puis un coup qui s'éteint, à l'instant a."""
    t = np.arange(int(duree * SR)) / SR
    x = np.random.default_rng(graine).normal(0, 1e-4, len(t))
    u = t - a
    return x + np.where(u >= 0, niveau * np.sin(2 * np.pi * hz * u) * np.exp(-np.clip(u, 0, None) * 30), 0)


def original(nom, x, auteur='Une personne', licence=CC0):
    """Dépose un faux original et son reçu, comme le fait prendre_bsd.py."""
    p = ATELIER / 'brut' / 'bsd' / f'{nom}.wav'
    p.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(p), x, SR, subtype='PCM_24')
    recu = dict(titre=f'Prise {nom}', auteur=auteur, licence_url=licence, page=f'https://freesound.org/s/{nom}/', archive='essai', fichier_source=f'audio/{nom}.wav', sha256=empreinte.sha(p))
    p.with_suffix('.json').write_text(json.dumps(recu), encoding='utf-8')
    return f'brut/bsd/{nom}.wav'


def lancer(outil, *arguments):
    return subprocess.run([sys.executable, '-I', str(OUTILS / outil), *map(str, arguments)], capture_output=True, text=True, env={**os.environ})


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
