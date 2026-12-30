import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import aelyra_assets as a

EXTRAIT = json.loads((ICI / 'polyhaven_extrait.json').read_text(encoding='utf-8'))  # réponses réelles de l'API, réduites


class Base(unittest.TestCase):
    """Copie du vrai catalogue dans un dossier temporaire : chaque test altère sa propre copie."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.depot = self.tmp / 'depot'
        shutil.copytree(a.DEPOT / 'assets', self.depot / 'assets')
        shutil.copytree(a.DEPOT / 'docs', self.depot / 'docs')
        self.stock, self.cible = self.tmp / 'stock', self.tmp / 'cible'
        self.stock.mkdir()
        self.cible.mkdir()

    def modifier(self, cle, action):
        for chemin in (self.depot / 'assets/library/fiches').glob('*.json'):
            lot = json.loads(chemin.read_text(encoding='utf-8'))
            for f in lot:
                if f['id'] == cle:
                    action(f)
                    chemin.write_text(json.dumps(lot, ensure_ascii=False), encoding='utf-8')
                    return
        self.fail(cle)

    def refuse(self, fragment):
        erreurs = a.valider(self.depot)
        self.assertTrue(any(fragment in e for e in erreurs), (fragment, erreurs))


class Catalogue(Base):
    def test_catalogue_du_depot(self):
        self.assertEqual(a.valider(), [])

    def test_couverture(self):
        _, fiches = a.charger()
        self.assertEqual({f['category'] for f in fiches}, set(a.CATEGORIES) - {'Licenses & Credits'})
        self.assertEqual(len(a.CATEGORIES), 12)

    def test_integre_exige_une_preuve(self):
        self.modifier('kite_shield', lambda f: f['integration'].update(status='integre'))
        self.refuse('vont ensemble')
        self.modifier('kite_shield', lambda f: f['validation'].update(status='valide_en_jeu'))
        self.refuse('intégration sans essai réussi en jeu')

    def test_un_essai_echoue_ne_prouve_rien(self):
        self.modifier('rock_01', lambda f: f['tests'][0].update(result='echoue'))
        self.refuse('intégration sans essai réussi en jeu')

    def test_preuve_hors_depot(self):
        self.modifier('rock_01', lambda f: f['tests'][0].update(evidence='../../etc/hostname'))
        self.refuse('preuve absente')

    def test_droits_inconnus(self):
        def verifier(f):
            f['license'].update(verified=True, verified_at='2026-12-30', proof='https://example.org/l')
        self.modifier('adobe_mixamo', verifier)
        self.refuse('droits sont inconnus')

    def test_etat_sans_licence(self):
        self.modifier('kite_shield', lambda f: f['license'].update(verified=False, verified_at=None, proof=None))
        self.refuse('sans licence vérifiée')

    def test_ia_generative_non_integrable(self):
        self.modifier('rock_01', lambda f: f['ai'].update(generated=True))
        self.refuse('IA générative')

    def test_adresses_privees(self):
        for valeur in ('http://192.168.1.4/x', 'C:\\Users\\nom\\x', '/home/nom/x', '100.101.2.3', '\\\\nas\\partage'):
            with self.subTest(valeur):
                self.modifier('kite_shield', lambda f: f.update(notes=valeur))
                self.refuse('adresse privée')

    def test_liens(self):
        for url in ('http://polyhaven.com/a', 'https://u:p@polyhaven.com/a', 'javascript:alert(1)', None):
            with self.subTest(url):
                self.modifier('kite_shield', lambda f: f.update(source=url))
                self.refuse('lien HTTPS attendu')

    def test_champ_manquant_et_doublon(self):
        self.modifier('kite_shield', lambda f: f.pop('author'))
        self.refuse('champs inattendus ou manquants')
        self.modifier('wooden_handle_saber', lambda f: f.update(id='ROCK_01'))
        self.refuse('identifiant répété')

    def test_cle_json_repetee(self):
        (self.depot / 'assets/library/fiches/magic-vfx.json').write_text('[{"id":"a","id":"b"}]')
        self.refuse('Clé JSON répétée')

    def test_budget_obligatoire(self):
        self.modifier('coast_rocks_05', lambda f: f.update(budget=None))
        self.refuse('sans budget')

    def test_divergence_avec_l_ancien_catalogue(self):
        self.modifier('rock_01', lambda f: f.update(author='Autre'))
        self.refuse('différents de orea/catalogue.json')

    def test_binaire_dans_le_depot(self):
        (self.depot / 'assets/library/x.uasset').write_bytes(b'x')
        self.refuse('binaire')

    def test_credits_perimes(self):
        (self.depot / 'assets/library/CREDITS.md').write_text('x')
        self.refuse('CREDITS.md périmé')

    def test_credit_obligatoire_avant_integration(self):
        """Une ressource CC BY peut être stockée et partagée avant d'entrer dans le jeu : son crédit doit déjà suivre."""
        licences, fiches = a.charger()
        texte = a.rendre_credits(licences, fiches)
        jeu, dues = texte.split('## Pas encore dans le jeu')
        dues, conditions = dues.split('## Conditions à respecter')
        attendues = [f for f in fiches if f['license']['id'] == 'CC-BY-4.0']
        self.assertTrue(attendues)
        for f in attendues:
            self.assertEqual(f['integration']['status'], 'non_integre')
            ligne = next(l for l in dues.splitlines() if f['source'] in l)
            self.assertIn(f['license']['attribution'], ligne)
            self.assertIn(licences['CC-BY-4.0']['url'], ligne)
            self.assertNotIn(f['source'], jeu)
        self.assertIn(licences['CC-BY-4.0']['name'], conditions)
        libre = next(f for f in fiches if f['id'] == 'kenney_ui_audio')
        self.assertNotIn(libre['source'], texte)

    def test_credit_apres_integration(self):
        licences, fiches = a.charger()
        f = next(f for f in fiches if f['license']['id'] == 'CC-BY-4.0')
        f['integration']['status'] = 'integre'
        texte = a.rendre_credits(licences, fiches)
        self.assertEqual(texte.count(f['source']), 1)
        self.assertIn(f['source'], texte.split('## Pas encore dans le jeu')[0])

    def test_sonniss_hors_du_stockage(self):
        licences, fiches = a.charger()
        self.assertFalse(a.publiable(next(f for f in fiches if f['id'] == 'sonniss_gdc_2026'), licences))

    def test_recherche(self):
        _, fiches = a.charger()
        ids = lambda *t, **k: {f['id'] for f in a.rechercher(fiches, *t, **k)}
        self.assertIn('wooden_lantern_01', ids('fete marees'))
        self.assertEqual(ids('kwang', integration='integre'), {'fab_paragon_kwang'})
        self.assertEqual(ids('introuvable-xyz'), set())


class Acquisition(Base):
    def test_plans_reels(self):
        modele = a.plan_polyhaven(EXTRAIT['kite_shield'], 'Weapons & Armor')
        self.assertEqual((len(modele), sum(p[1] for p in modele.values())), (8, 14345697))
        self.assertIn('textures/kite_shield_body_arm_2k.jpg', modele)
        self.assertEqual(len(a.plan_polyhaven(EXTRAIT['clay_plaster'], 'Textures & Materials')), 3)
        self.assertEqual(list(a.plan_polyhaven(EXTRAIT['approaching_storm'], 'Textures & Materials')), ['approaching_storm_4k.exr'])

    def test_plan_hostile(self):
        for nom in ('../x.jpg', '/x.jpg', 'a\\b.jpg', 'CON.jpg', 'x.exe', 'x.blend'):
            m = copy.deepcopy(EXTRAIT['kite_shield'])
            g = m['gltf']['2k']['gltf']
            g['include'] = {nom: g['include']['kite_shield.bin']}
            with self.subTest(nom), self.assertRaises(a.Erreur):
                a.plan_polyhaven(m, 'Weapons & Armor')

    def faux_reseau(self, corps):
        x = lambda n: dict(url='https://dl.polyhaven.org/' + n, size=len(corps[n]), md5=hashlib.md5(corps[n]).hexdigest())
        manifeste = {c: {'2k': {'jpg': x(n)}} for c, n in zip(('Diffuse', 'nor_dx', 'arm'), corps)}
        def lire(url, limite, hotes):
            if 'api.' in url:
                return json.dumps(manifeste).encode()
            return corps[url.rsplit('/', 1)[1]]
        return lire

    def test_acquerir_puis_publier_puis_lire(self):
        corps = {'d.jpg': b'dd', 'n.jpg': b'nnn', 'a.jpg': b'a'}
        a.acquerir(self.depot, self.stock, 'coral_stone_wall', self.faux_reseau(corps))
        self.assertEqual(a.valider(self.depot), [])
        (self.depot / 'assets/library/orea/sources-quai.json').write_text('[]')  # originaux absents ici
        with mock.patch.object(a, '_coherence', return_value=[]):
            v = a.publier(self.stock, self.cible, self.depot)
            self.assertEqual(v, a.publier(self.stock, self.cible, self.depot))
        self.assertEqual(a.verifier_depot(self.cible), (1, 3))
        base = a.Lecteur(self.cible).recuperer('coral_stone_wall', self.tmp / 'agent')
        self.assertEqual({p.name: p.read_bytes() for p in base.iterdir()}, corps)

    def test_contenu_inattendu(self):
        lire = self.faux_reseau({'d.jpg': b'dd', 'n.jpg': b'nnn', 'a.jpg': b'a'})
        with self.assertRaises(a.Erreur):
            a.acquerir(self.depot, self.stock, 'coral_stone_wall',
                       lambda u, *r: lire(u, *r) if 'api.' in u else b'zz')
        self.assertFalse((self.depot / 'assets/library/recus').exists())

    def test_fab_jamais_stocke(self):
        with self.assertRaisesRegex(a.Erreur, 'manuelle'):
            a.acquerir(self.depot, self.stock, 'fab_paragon_yin')
        with self.assertRaisesRegex(a.Erreur, 'droits insuffisants'):
            a.enregistrer(self.depot, self.stock, 'fab_paragon_yin')

    def test_reseau_refuse(self):
        for url in ('http://dl.polyhaven.org/x', 'file:///etc/passwd', 'https://exemple.org/x'):
            with self.subTest(url), self.assertRaisesRegex(a.Erreur, 'adresse refusée'):
                a.telecharger_url(url, 10, {'dl.polyhaven.org'})


class Publication(Base):
    def setUp(self):
        super().setUp()
        (self.depot / 'assets/library/orea/sources-quai.json').write_text('[]')
        dossier = self.stock / 'Audio & Music/kenney_rpg_audio/Audio'
        dossier.mkdir(parents=True)
        (dossier / 'pas.ogg').write_bytes(b'pas')
        a.enregistrer(self.depot, self.stock, 'kenney_rpg_audio')
        self.version = a.publier(self.stock, self.cible, self.depot)
        self.objet, = [p for p in (self.cible / 'objets').rglob('*') if p.is_file()]

    def test_simulation_sans_ecriture(self):
        vide = self.tmp / 'vide'
        vide.mkdir()
        self.assertEqual(a.publier(self.stock, vide, self.depot, simulation=True), self.version)
        self.assertEqual(list(vide.iterdir()), [])

    def test_ancienne_version_conservee(self):
        self.modifier('kite_shield', lambda f: f.update(notes='Autre note'))
        nouvelle = a.publier(self.stock, self.cible, self.depot)
        self.assertNotEqual(nouvelle, self.version)
        self.assertEqual(a.verifier_depot(self.cible), (2, 1))
        self.assertEqual(a.Lecteur(self.cible).version, nouvelle)
        self.assertEqual(a.Lecteur(self.cible, self.version).version, self.version)

    def test_coupure_garde_l_ancienne_version(self):
        self.modifier('kite_shield', lambda f: f.update(notes='Autre note'))
        reel = a.ecrire_atomique
        def coupe(cible, donnees):
            if cible.name == 'courant.json':
                raise OSError('coupure')
            reel(cible, donnees)
        with mock.patch.object(a, 'ecrire_atomique', coupe), self.assertRaises(OSError):
            a.publier(self.stock, self.cible, self.depot)
        self.assertEqual(a.Lecteur(self.cible).version, self.version)

    def test_source_alteree(self):
        (self.stock / 'Audio & Music/kenney_rpg_audio/Audio/pas.ogg').write_bytes(b'PAS')
        with self.assertRaisesRegex(a.Erreur, 'absente ou altérée'):
            a.publier(self.stock, self.cible, self.depot)

    def test_objet_altere(self):
        self.objet.write_bytes(b'PAS')
        with self.assertRaisesRegex(a.Erreur, 'altéré'):
            a.verifier_depot(self.cible)
        with self.assertRaisesRegex(a.Erreur, 'altéré'):
            a.publier(self.stock, self.cible, self.depot)
        with self.assertRaisesRegex(a.Erreur, 'altéré'):
            a.Lecteur(self.cible).recuperer('kenney_rpg_audio', self.tmp / 'agent')
        self.assertFalse((self.tmp / 'agent').exists())

    def test_index_altere(self):
        index = self.cible / 'versions' / self.version / 'index.json'
        index.write_bytes(index.read_bytes().replace(b'pas.ogg', b'abc.ogg'))
        with self.assertRaisesRegex(a.Erreur, 'index altéré'):
            a.Lecteur(self.cible)

    def test_version_hostile(self):
        (self.cible / 'courant.json').write_text('{"version": "../../x"}')
        with self.assertRaisesRegex(a.Erreur, 'version invalide'):
            a.Lecteur(self.cible)

    def test_fichier_local_conserve(self):
        dest = self.tmp / 'agent'
        base = a.Lecteur(self.cible).recuperer('kenney_rpg_audio', dest)
        (base / 'Audio/pas.ogg').write_bytes(b'travail')
        with self.assertRaisesRegex(a.Erreur, 'conservé'):
            a.Lecteur(self.cible).recuperer('kenney_rpg_audio', dest)
        self.assertEqual((base / 'Audio/pas.ogg').read_bytes(), b'travail')

    def test_lecture_https(self):
        def lire(url, limite, hotes=None):
            self.assertTrue(url.startswith('https://assets.example.org/'))
            return (self.cible / url.removeprefix('https://assets.example.org/')).read_bytes()
        with mock.patch.object(a, 'telecharger_url', lire):
            base = a.Lecteur('https://assets.example.org').recuperer('kenney_rpg_audio', self.tmp / 'agent')
        self.assertEqual((base / 'Audio/pas.ogg').read_bytes(), b'pas')

    def test_http_en_clair_refuse(self):
        with self.assertRaisesRegex(a.Erreur, 'adresse refusée'):
            a.Lecteur('http://assets.example.org')


if __name__ == '__main__':
    unittest.main()
