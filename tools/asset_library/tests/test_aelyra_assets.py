import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import aelyra_assets as a

EXTRAIT = json.loads((ICI / 'polyhaven_extrait.json').read_text(encoding='utf-8'))  # réponses réelles de l'API, réduites
OGG, JPG = b'OggS', b'\xff\xd8\xff'  # débuts réels de ces formats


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

    def ranger(self, cle, nom, octets):
        f = a.trouver(a.charger(self.depot)[1], cle)
        chemin = self.stock / f['category'] / cle / nom
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_bytes(octets)
        return chemin

    def registre(self, cle, action):
        chemin = self.depot / 'assets/library/licences.json'
        licences = json.loads(chemin.read_text(encoding='utf-8'))
        action(next(l for l in licences if l['id'] == cle))
        chemin.write_text(json.dumps(licences, ensure_ascii=False), encoding='utf-8')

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

    def test_licence_differente_de_l_ancien_catalogue(self):
        chemin = self.depot / 'assets/library/orea/catalogue.json'
        ancien = json.loads(chemin.read_text(encoding='utf-8'))
        next(x for x in ancien if x['id'] == 'rock_01')['license'] = 'MIT'
        chemin.write_text(json.dumps(ancien), encoding='utf-8')
        self.refuse('rock_01 : licence différente')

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


class Qualite(Base):
    def regles(self, action):
        chemin = self.depot / 'assets/library/qualite.json'
        r = json.loads(chemin.read_text(encoding='utf-8'))
        action(r)
        chemin.write_text(json.dumps(r), encoding='utf-8')

    def test_cibles_demandees(self):
        classes = a.regles_qualite()['classes']
        self.assertEqual({k: (c['min_k'], c['max_k']) for k, c in classes.items()}, {
            'personnage_principal': (4, 8), 'pnj_secondaire': (2, 4), 'arme_legendaire': (4, 4), 'objet_ordinaire': (1, 2), 'batiment': (2, 4)})

    def test_onze_categories_en_francais(self):
        noms = ('textures et matériaux', 'personnages et PNJ', 'animaux et créatures', 'armes et armures', 'bâtiments', 'mobilier et décorations',
                'nature et végétation', 'animations', 'magie et effets visuels', 'audio et musique', 'licences et crédits')
        self.assertEqual({a.categorie(n) for n in noms}, set(a.CATEGORIES) - {'Plugins & Tools'})
        self.assertEqual(a.categorie('BATIMENTS'), a.categorie('buildings-architecture'))
        with self.assertRaises(a.Erreur):
            a.categorie('divers')

    def test_taille_annoncee(self):
        for texte, attendu in (('2K retenu, 8K disponible', (2, 8)), ('4K et 2K retenus, 8K disponible', (4, 8)), ('1K, 2K et 4K, rapport 1 à 4', (4, None)),
                               ('2048 × 2048', (2, None)), ('512 × 512', (.5, None)), ('Corps et armure 2048 px, casque 1024 px', (2, None)),
                               ('44,1 kHz, 16 bits', (None, None)), ('48 kHz, 24 bits', (None, None)), (None, (None, None))):
            with self.subTest(texte=texte):
                self.assertEqual(a.qualite.annoncee(texte), attendu)

    def test_dimensions_lues_dans_les_fichiers(self):
        n = lambda v, t=2, o='big': v.to_bytes(t, o)
        sains = {
            'a.png': b'\x89PNG\r\n\x1a\n' + n(13, 4) + b'IHDR' + n(4096, 4) + n(2048, 4),
            'a.jpg': JPG + b'\xe0' + n(4) + b'ab\xff\xff\xc2' + n(17) + b'\x08' + n(2048) + n(4096),
            'a.tga': bytes(12) + n(4096, 2, 'little') + n(2048, 2, 'little') + bytes(2),
            'a.exr': b'\x76\x2f\x31\x01' + bytes(4) + b'dataWindow\0box2i\0' + n(16, 4, 'little') + bytes(8) + n(4095, 4, 'little') + n(2047, 4, 'little'),
            'a.hdr': b'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 2048 +X 4096\n'}
        for nom, d in sains.items():
            with self.subTest(nom=nom):
                self.assertEqual(a.qualite.dimensions(nom, d), (4096, 2048))
                for fin in range(0, len(d), 3):  # un fichier coupé ne plante jamais
                    a.qualite.dimensions(nom, d[:fin])
        self.assertIsNone(a.qualite.dimensions('a.png', JPG))

    def test_les_fichiers_l_emportent_sur_la_fiche(self):
        png = lambda cote: b'\x89PNG\r\n\x1a\n' + (13).to_bytes(4, 'big') + b'IHDR' + cote.to_bytes(4, 'big') * 2
        self.ranger('kite_shield', 'petite.png', png(512))
        regles, fiches = a.regles_qualite(self.depot), a.charger(self.depot)[1]
        b = lambda: next(x for x in a.bilan_qualite(regles, fiches, self.stock) if x['id'] == 'kite_shield')
        self.assertEqual((b()['verdict'], b()['source'], b()['rattrapable']), ('trop_basse', 'fichiers', True))
        self.ranger('kite_shield', 'grande.png', png(2048))
        self.assertEqual(b()['verdict'], 'conforme')
        self.assertIn('| Armes et armures |', a.tableau_qualite(a.bilan_qualite(regles, fiches), []))

    def test_ressource_du_jeu_sous_sa_cible(self):
        self.modifier('clay_plaster', lambda f: f.update(resolution='1K retenu, 16K disponible'))
        self.refuse('sous la cible de 2K')

    def test_regles_mal_ecrites(self):
        for action, mot in ((lambda r: r['ressources'].update(inconnue='batiment'), 'inconnu dans ressources'),
                            (lambda r: r['categories'].update({'Animations': 'luxe'}), 'classe inconnue'),
                            (lambda r: r['classes']['batiment'].update(min_k=8), 'mal formée'), (lambda r: r.pop('classes'), 'attendues')):
            self.setUp()
            self.regles(action)
            self.refuse(mot)

    def test_recherche_par_classe(self):
        fiches = a.viser(a.regles_qualite(), a.charger()[1])
        trouvees = a.rechercher(fiches, categorie='textures et matériaux', classe='batiment')
        self.assertIn('clay_plaster', {f['id'] for f in trouvees})
        self.assertNotIn('snow_02', {f['id'] for f in trouvees})


class Droits(Base):
    """Une ressource n'est partageable que si sa licence est libre et permise sur son site d'origine."""

    def test_aucune_fiche_fermee_ne_devient_libre(self):
        licences, fiches = a.charger()
        essais = 0
        for f in fiches:
            if a.publiable(f, licences):
                continue
            for libre in set(a.LIBRES) - {f['license']['id']}:
                g = copy.deepcopy(f)
                g['license'].update(id=libre, verified=True, verified_at='2026-12-30', proof=f['license']['proof'] or f['source'])
                g['validation']['status'] = 'licence_verifiee'
                g['ai']['generated'] = False
                essais += 1
                with self.subTest(f['id'], licence=libre):
                    self.assertTrue(any('n’est pas permise' in e for e in a._controler_fiche(g, licences, a.DEPOT)))
                    self.assertFalse(a.publiable(g, licences))
        self.assertGreater(essais, 200)

    def test_registre_non_assouplissable(self):
        for cle in ('LicenseRef-Fab-Standard', 'LicenseRef-Sonniss-GDC', 'LicenseRef-Adobe-Mixamo'):
            with self.subTest(cle):
                self.registre(cle, lambda l: l.update(redistribution='libre', commercial_use=True, checked_at='2026-12-30'))
                self.refuse(f'licence {cle} : redistribution libre refusée')
                licences, fiches = a.charger(self.depot)
                self.assertFalse(any(a.publiable(f, licences) for f in fiches if f['license']['id'] == cle))

    def test_creations_aelyra_reservees(self):
        """LICENSE, README et registre disent la même chose : tous droits réservés."""
        lire = lambda nom: (a.DEPOT / nom).read_text(encoding='utf-8')
        self.assertIn('Tous droits réservés', lire('LICENSE'))
        self.assertNotIn('Permission is hereby granted', lire('LICENSE'))
        self.assertIn('Tous droits réservés', lire('README.md'))
        self.assertIn('LICENSE', lire('README.md'))
        licences, fiches = a.charger()
        self.assertEqual(licences['LicenseRef-AELYRA']['redistribution'], 'collaborateurs')
        siennes = [f for f in fiches if f['origin'] == 'aelyra']
        self.assertTrue(siennes)
        self.assertEqual({f['license']['id'] for f in siennes}, {'LicenseRef-AELYRA'})
        self.assertFalse(any(a.publiable(f, licences) for f in siennes))

    def test_sites_trop_larges(self):
        for site in ('www.fab.com', 'github.com', 'pypi.org', 'auteur.itch.io', 'dev.epicgames.com/page', 'sonniss.com/x', 'www.mixamo.com/x'):
            with self.subTest(site):
                licence = copy.deepcopy(a.charger()[0]['CC0-1.0'])
                licence['sites'].append(site)
                self.assertTrue(any(site in e for e in a._controler_licence(licence)))

    def test_pages_fab_libres(self):
        """Fab porte aussi des œuvres CC BY 4.0 : cinq pages lues une à une, et aucune autre."""
        licences, fiches = a.charger()
        pages = {s for cle in a.LIBRES for s in licences[cle]['sites'] if 'fab.com' in s}
        lues = {f['source'].removeprefix('https://') for f in fiches
                if 'fab.com' in f['source'] and f['license']['id'] == 'CC-BY-4.0'}
        self.assertEqual(pages, lues)
        self.assertEqual(len(pages), 5)

    def test_adresses_voisines(self):
        licence = dict(sites=['polyhaven.com', 'github.com/zeux/meshoptimizer'])
        for url, attendu in (('https://polyhaven.com/a/x', True), ('https://github.com/zeux/meshoptimizer', True),
                             ('https://github.com/zeux/meshoptimizer/releases', True), ('https://github.com/zeux/meshoptimizer2', False),
                             ('https://github.com/zeux/meshoptimizer/../autre', False), ('https://github.com/zeux/meshoptimizer/%2e%2e/x', False),
                             ('https://polyhaven.com.exemple.org/a', False), ('https://exemple.org/polyhaven.com', False),
                             ('https://sous.polyhaven.com/a', False), ('http://polyhaven.com/a', False)):
            with self.subTest(url):
                self.assertEqual(a.site_permis(url, licence), attendu)

    def test_chaque_condition_compte(self):
        licences, fiches = a.charger()
        f = next(f for f in fiches if f['id'] == 'kenney_rpg_audio')
        self.assertTrue(a.publiable(f, licences))
        for nom, action in {'non lue': lambda g, l: g['license'].update(verified=False),
                            'IA': lambda g, l: g['ai'].update(generated=True),
                            'écartée': lambda g, l: g['validation'].update(status='ecartee'),
                            'téléchargée ailleurs': lambda g, l: g.update(download='https://exemple.org/x'),
                            'sans droit commercial': lambda g, l: l['CC0-1.0'].update(commercial_use=False),
                            'non redistribuable': lambda g, l: l['CC0-1.0'].update(redistribution='collaborateurs'),
                            'licence inconnue': lambda g, l: g['license'].update(id='X'),
                            'licence mal typée': lambda g, l: g['license'].update(id=['CC0-1.0'])}.items():
            g, l = copy.deepcopy(f), copy.deepcopy(licences)
            action(g, l)
            with self.subTest(nom):
                self.assertFalse(a.publiable(g, l))

    def test_credit_obligatoire_fige(self):
        for cle in ('MIT', 'Apache-2.0', 'CC-BY-4.0'):
            with self.subTest(cle):
                self.registre(cle, lambda l: l.update(attribution_required=False))
                self.refuse(f'licence {cle} : droits différents')

    def test_credit_sans_auteur(self):
        self.modifier('fab_zac_fantasy_music', lambda f: f['license'].update(attribution='Musique libre'))
        self.refuse('sans le nom de l’auteur')

    def test_faits_lus_sur_les_pages(self):
        """Faits relevés à la source, que rien d'autre ne protège d'une faute de frappe."""
        fiches = {f['id']: f for f in a.charger()[1]}
        self.assertTrue(fiches['agentonair_medieval_50']['ai']['generated'])
        self.assertTrue(fiches['isthmus_medieval_armoury']['ai']['generated'])
        self.assertTrue(fiches['fab_game_animation_sample']['ai']['no_ai'])
        self.assertEqual({c for c, f in fiches.items() if f['license']['id'] == 'CC-BY-4.0'},
                         {'fab_baracsi_fantasy_music', 'fab_cinematsic_starter', 'fab_khs_lava_tube',
                          'fab_quendel_city_nature', 'fab_zac_fantasy_music',
                          'son_doi_zenodo_20428705', 'son_freesound_822739', 'son_zenodo_1193957'})


class DonneesPubliques(Base):
    PRIVEES = ('prenom.nom@exemple.org', 'C:\\Utilisateurs\\nom', 'D:\\jeu\\stock', 'D:/jeu', '/root/projet', '/mnt/partage/x',
               '~/projet', 'fd7a:115c:a1e0::1', 'fe80::1', '169.254.1.1', '192.168.1.20', 'nas.local', '\\\\nas\\partage', 'vm.abc.ts.net')

    def test_formes_privees(self):
        for valeur in self.PRIVEES:
            with self.subTest(valeur):
                self.assertTrue(a.prive({'x': [f'Voir {valeur} pour la suite']}))
        for valeur in ('https://polyhaven.com/a/x', 'Voir 4K : 2/3', 'Durée 10:30:15', 'version 1.2.3.4', 'a:\nb', 'Unreal 5.9 / Lumen'):
            with self.subTest(valeur):
                self.assertFalse(a.prive(valeur))

    def test_partout_dans_le_catalogue(self):
        """Fiches, registre des licences et reçus, sans répéter la donnée dans le message : la CI est publique."""
        secret = self.PRIVEES[0]
        self.modifier('kite_shield', lambda f: f.update(notes=secret))
        self.refuse('adresse privée')
        self.assertNotIn(secret, '\n'.join(a.valider(self.depot)))
        self.modifier('kite_shield', lambda f: f.update(notes=None))
        self.registre('CC0-1.0', lambda l: l['conditions'].append(f'Écrire à {secret}'))
        self.refuse('donnée personnelle dans assets/library/licences.json')
        self.assertNotIn(secret, '\n'.join(a.valider(self.depot)))

    def test_recu(self):
        self.ranger('kenney_rpg_audio', 'pas.ogg', OGG)
        recu = a.enregistrer(self.depot, self.stock, 'kenney_rpg_audio')
        sain = json.loads(recu.read_text(encoding='utf-8'))
        self.assertEqual(a.valider(self.depot), [])
        for champ, valeur, attendu in (('credit', 'D:\\stock', 'donnée personnelle'), ('credit', 'aucun crédit', 'crédit du reçu'),
                                       ('terms', 'https://exemple.org', 'page de licence du reçu'), ('note', 'x', 'champs inattendus')):
            with self.subTest(champ, valeur=valeur):
                recu.write_text(json.dumps({**sain, champ: valeur}), encoding='utf-8')
                self.refuse(attendu)

    def test_injection_dans_les_credits(self):
        for texte in ('Piste\n\n## Titre', '<img src=x>', '[clic](x)', '![x](y)', 'a`b', 'a\\', 'https://exemple.org', 'www.exemple.org',
                      'mot\u202einverse', 'mot\u200bcaché', '\u2028', ' '):
            for champ in ('name', 'author', 'attribution'):
                with self.subTest(texte, champ=champ):
                    f = copy.deepcopy(next(f for f in a.charger()[1] if f['id'] == 'fab_zac_fantasy_music'))
                    (f['license'] if champ == 'attribution' else f)[champ] = texte
                    self.assertTrue(any('non affichable' in e for e in a._controler_fiche(f, a.charger()[0], a.DEPOT)))
        for url in ('https://exemple.org/)[x](https://autre.org', 'https://exemple.org/a b', 'https://exemple.org/<x>',
                    'https://exemple.org/a|b', 'https://exemple.org:8443/a', 'https://exemple.org/\n'):
            with self.subTest(url):
                self.assertFalse(a.lien_https(url))
        self.registre('CC0-1.0', lambda l: l['conditions'].append('Ligne\n# Titre'))
        self.refuse('non affichable')

    def test_preuve_sans_rapport(self):
        def declarer(f):
            f['tests'] = [dict(date='2026-12-30', kind='jeu', result='reussi', evidence='docs/BACKLOG.md', note=None)]
        self.modifier('kite_shield', declarer)
        self.refuse('ne parle pas de la ressource')

    def test_meme_page_deux_fiches(self):
        self.modifier('kaykit_skeletons', lambda f: f.update(source='https://kaylousberg.itch.io/kaykit-adventurers'))
        self.refuse('même page source')

    def test_identifiant_de_licence_mal_type(self):
        self.modifier('kaykit_skeletons', lambda f: f['license'].update(id=['CC0-1.0']))
        self.refuse('licence absente du registre')

    def test_details_de_fiche(self):
        for cle, action, attendu in (
                ('kite_shield', lambda f: f['license'].update(verified_at='2999-01-01'), 'sans date'),
                ('kite_shield', lambda f: f['license'].update(proof='https://exemple.org/'), 'proof : site'),
                ('fab_paragon_kwang', lambda f: f.update(category='Animations'), 'rangé dans'),
                ('khronos_blender_gltf_io', lambda f: f.update(tests=[]), 'outil utilisé sans essai'),
                ('cobblestone_pavement', lambda f: f['license'].update(id='LicenseRef-Fab-Standard'), 'site où la licence'),
                ('adobe_mixamo', lambda f: (f['integration'].update(status='outil_utilise')), 'usage sans droit commercial')):
            with self.subTest(cle, attendu=attendu):
                self.modifier(cle, action)
                self.refuse(attendu)

    def test_conditions_dans_les_credits(self):
        licences, fiches = a.charger()
        for condition in licences['CC-BY-4.0']['conditions']:
            self.assertIn(f'- {condition}', a.rendre_credits(licences, fiches))


GLTF = json.dumps(dict(asset=dict(version='2.0'), buffers=[dict(uri='x.bin', byteLength=4)], images=[dict(uri='textures/x.jpg')])).encode()
SAINS = {'x.gltf': GLTF, 'x.bin': b'\0\0\x80\x3f', 'x.glb': b'glTF\2\0\0\0\x0e\0\0\0ab', 'x.fbx': b'Kaydara FBX Binary  \0\x1a\0',
         'x.obj': b'# objet\nv 0 0 0\n', 'x.mtl': b'newmtl bois\n', 'x.png': b'\x89PNG\r\n\x1a\n..', 'x.jpg': JPG, 'x.jpeg': JPG,
         'x.tga': bytes([0, 0, 2] + [0] * 9 + [4, 0, 4, 0, 32, 0]) + b'pix', 'x.exr': b'\x76\x2f\x31\x01..', 'x.hdr': b'#?RADIANCE\n',
         'x.wav': b'RIFF\4\0\0\0WAVE', 'x.ogg': OGG, 'x.mp3': b'\xff\xfb\x90\0', 'x.flac': b'fLaC', 'x.txt': 'Créé en 2026\r\n'.encode()}


class Contenu(unittest.TestCase):
    def test_formats_sains(self):
        self.assertEqual({Path(n).suffix for n in SAINS}, a.EXTENSIONS)
        for nom, octets in SAINS.items():
            with self.subTest(nom):
                a.controler_contenu(nom, octets)
        a.controler_contenu('avec_id3.mp3', b'ID3\4')
        a.controler_contenu('latin.txt', 'Créé'.encode('cp1252'))

    def test_deguises(self):
        """Chaque format interdit est refusé sous chacune des extensions permises."""
        pe = b'MZ' + b'\0' * 58 + (64).to_bytes(4, 'little') + b'PE\0\0'
        for debut in (*a.INTERDITS, pe):
            for ext in a.EXTENSIONS:
                with self.subTest(debut, ext=ext), self.assertRaises(a.Erreur):
                    a.controler_contenu('x' + ext, debut + b'\0' * 80)

    def test_extension_echangee(self):
        for nom, octets in SAINS.items():
            for autre in a.EXTENSIONS - {Path(nom).suffix, '.bin', '.txt'}:
                if {Path(nom).suffix, autre} == {'.jpg', '.jpeg'}:
                    continue
                with self.subTest(nom, autre=autre), self.assertRaises(a.Erreur):
                    a.controler_contenu('x' + autre, octets)

    def test_glb_avec_ajout(self):
        with self.assertRaises(a.Erreur):
            a.controler_contenu('x.glb', SAINS['x.glb'] + b'ajout')

    def test_gltf_hors_du_lot(self):
        for uri in ('https://exemple.org/x.jpg', '../x.jpg', '%2e%2e/x.jpg', '/etc/x', 'C:/x.jpg', '\\\\serveur\\x.jpg', 3):
            with self.subTest(uri), self.assertRaises(a.Erreur):
                a.controler_contenu('x.gltf', json.dumps(dict(asset=dict(version='2.0'), images=[dict(uri=uri)])).encode())
        a.controler_contenu('x.gltf', json.dumps(dict(asset=dict(version='2.0'), images=[dict(uri='data:image/png;base64,AA')])).encode())

    def test_json_trop_imbrique(self):
        with self.assertRaises(a.Erreur):
            a.lire_json(b'[' * 200_000)

    def test_noms(self):
        for nom in ('CON.ogg', 'nul.a.ogg', 'com1/x.ogg', '../x.ogg', 'x.ogg.', 'x.uasset', 'x.zip', 'x', 'a/b/c/d/e.ogg', '', None):
            with self.subTest(nom), self.assertRaises(a.Erreur):
                a.chemin_relatif(nom)


class Stock(Base):
    def test_contenu_deguise_refuse(self):
        self.ranger('kenney_rpg_audio', 'pas.ogg', b'\xc1\x83\x2a\x9e')
        with self.assertRaisesRegex(a.Erreur, 'contenu Unreal'):
            a.enregistrer(self.depot, self.stock, 'kenney_rpg_audio')
        self.assertFalse((self.depot / 'assets/library/recus').exists())

    def test_recu_ecrit_a_la_main(self):
        """Un reçu recopié à la main ne contourne pas le contrôle du contenu."""
        self.ranger('kenney_rpg_audio', 'pas.ogg', OGG)
        with mock.patch.object(a, 'controler_contenu'):
            (self.stock / 'Audio & Music/kenney_rpg_audio/pas.ogg').write_bytes(b'BLENDER')
            a.enregistrer(self.depot, self.stock, 'kenney_rpg_audio')
        (self.depot / 'assets/library/orea/sources-quai.json').write_text('[]')
        with self.assertRaisesRegex(a.Erreur, 'fichier Blender'):
            a.publier(self.stock, self.cible, self.depot)
        self.assertEqual(list(self.cible.iterdir()), [])

    @unittest.skipIf(os.name == 'nt', 'créer un lien demande des droits particuliers sous Windows')
    def test_liens(self):
        vrai = self.ranger('fab_paragon_kwang', 'Kwang.ogg', OGG).parent
        (self.stock / 'Audio & Music').mkdir()
        dossier = self.stock / 'Audio & Music/kenney_rpg_audio'
        def essayer(nom):
            with self.subTest(nom), self.assertRaisesRegex(a.Erreur, 'lien refusé'):
                a.enregistrer(self.depot, self.stock, 'kenney_rpg_audio')
        dossier.symlink_to(vrai)
        essayer('dossier de la ressource')
        dossier.unlink()
        dossier.mkdir()
        (dossier / 'b.ogg').symlink_to(vrai / 'Kwang.ogg')
        essayer('fichier')
        (dossier / 'b.ogg').unlink()
        (dossier / 'sous').symlink_to(vrai)
        essayer('sous-dossier')
        shutil.rmtree(self.stock / 'Audio & Music')
        (self.stock / 'Audio & Music').symlink_to(self.stock / 'Characters & NPCs')
        (self.stock / 'Characters & NPCs/kenney_rpg_audio').symlink_to(vrai)
        essayer('catégorie')

    @unittest.skipIf(os.name == 'nt', 'créer un lien demande des droits particuliers sous Windows')
    def test_lien_pose_apres_le_recu(self):
        fichier = self.ranger('kenney_rpg_audio', 'pas.ogg', OGG)
        a.enregistrer(self.depot, self.stock, 'kenney_rpg_audio')
        (self.depot / 'assets/library/orea/sources-quai.json').write_text('[]')
        copie = self.ranger('fab_paragon_kwang', 'Kwang.ogg', OGG)
        fichier.unlink()
        fichier.symlink_to(copie)
        with self.assertRaisesRegex(a.Erreur, 'lien refusé'):
            a.publier(self.stock, self.cible, self.depot)

    def test_copie_d_une_ressource_fermee(self):
        (self.depot / 'assets/library/orea/sources-quai.json').write_text('[]')
        self.ranger('kenney_rpg_audio', 'pas.ogg', OGG + b'1')
        ferme = self.ranger('fab_paragon_kwang', 'sons/Kwang.ogg', OGG + b'1')
        with self.assertRaisesRegex(a.Erreur, 'déjà rangé sous fab_paragon_kwang'):
            a.enregistrer(self.depot, self.stock, 'kenney_rpg_audio')
        self.assertFalse((self.depot / 'assets/library/recus').exists())
        ferme.write_bytes(OGG + b'2')  # même taille, autre contenu : permis
        a.enregistrer(self.depot, self.stock, 'kenney_rpg_audio')
        ferme.write_bytes(OGG + b'1')  # rangé après le reçu : la publication le voit
        with self.assertRaisesRegex(a.Erreur, 'déjà rangé sous fab_paragon_kwang'):
            a.publier(self.stock, self.cible, self.depot)
        self.assertEqual(list(self.cible.iterdir()), [])

    def test_fiche_refusee(self):
        self.ranger('kenney_rpg_audio', 'pas.ogg', OGG)
        self.modifier('kenney_rpg_audio', lambda f: f.update(notes='D:/x'))
        with self.assertRaisesRegex(a.Erreur, 'fiche refusée'):
            a.enregistrer(self.depot, self.stock, 'kenney_rpg_audio')

    def test_recu_controle(self):
        licences, fiches = a.charger()
        par_id = {f['id']: f for f in fiches}
        f = par_id['kenney_rpg_audio']
        sain = dict(id=f['id'], credit='x', license=f['license']['id'], source=f['source'], terms=f['license']['proof'],
                    category=f['category'], files=[dict(name='a.ogg', bytes=1, sha256='0' * 64)])
        a.controler_recu(sain, par_id, licences)
        trop = dict(name='a.ogg', bytes=a.MAX_FICHIER + 1, sha256='0' * 64)
        for change in (dict(source='https://kenney.nl/autre'), dict(license='MIT'), dict(category='Animations'), dict(files=[]),
                       dict(files=[trop]), dict(files=[dict(name=f'{i}.ogg', bytes=a.MAX_FICHIER, sha256='0' * 64) for i in range(5)]),
                       dict(files=sain['files'] * 2), dict(files=[dict(sain['files'][0], name=a.CREDIT)]),
                       dict(id='fab_paragon_kwang')):
            with self.subTest(change), self.assertRaises(a.Erreur):
                a.controler_recu({**sain, **change}, par_id, licences)
        k = par_id['fab_paragon_kwang']  # reçu par ailleurs exact d'une ressource Fab
        with self.assertRaisesRegex(a.Erreur, 'droits insuffisants'):
            a.controler_recu({**sain, 'id': k['id'], 'license': k['license']['id'], 'source': k['source'],
                              'terms': k['license']['proof'], 'category': k['category']}, par_id, licences)
        self.assertEqual((a.MAX_FICHIER, a.MAX_RESSOURCE), (128 * 1024**2, 512 * 1024**2))

    def test_deux_recus(self):
        chemin = self.depot / 'assets/library/orea/sources-quai.json'
        recus = json.loads(chemin.read_text(encoding='utf-8'))
        chemin.write_text(json.dumps(recus + recus[:1]), encoding='utf-8')
        self.refuse('deux reçus')

    def test_ecriture_atomique(self):
        cible = self.tmp / 'x'
        cible.write_bytes(b'ancien')
        with mock.patch.object(a.os, 'replace', side_effect=OSError('coupure')), self.assertRaises(OSError):
            a.ecrire_atomique(cible, b'nouveau')
        self.assertEqual(cible.read_bytes(), b'ancien')
        self.assertEqual(list(self.tmp.glob('.part-*')), [])


class Reseau(unittest.TestCase):
    def test_redirection_et_taille(self):
        class Flux(io.BytesIO):
            pass
        ouvreur = mock.Mock()
        ouvreur.open.return_value = Flux(b'12345')
        with mock.patch.object(a, 'build_opener', return_value=ouvreur) as fabrique:
            with self.assertRaisesRegex(a.Erreur, 'taille dépassée'):
                a.telecharger_url('https://exemple.org/x', 4)
        self.assertIn(a._SansRedirection, fabrique.call_args.args)
        self.assertIsNone(a._SansRedirection().redirect_request())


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
        corps = {'d.jpg': JPG + b'dd', 'n.jpg': JPG + b'nnn', 'a.jpg': JPG + b'a'}
        a.acquerir(self.depot, self.stock, 'coral_stone_wall', self.faux_reseau(corps))
        self.assertEqual(a.valider(self.depot), [])
        (self.depot / 'assets/library/orea/sources-quai.json').write_text('[]')  # originaux absents ici
        with mock.patch.object(a, '_coherence', return_value=[]):
            v = a.publier(self.stock, self.cible, self.depot)
            self.assertEqual(v, a.publier(self.stock, self.cible, self.depot))
        self.assertEqual(a.verifier_depot(self.cible), (1, 3))
        base = a.Lecteur(self.cible).recuperer('coral_stone_wall', self.tmp / 'agent')
        self.assertEqual({p.name: p.read_bytes() for p in base.iterdir() if p.name != a.CREDIT}, corps)

    def test_contenu_inattendu(self):
        lire = self.faux_reseau({'d.jpg': JPG + b'dd', 'n.jpg': JPG + b'nnn', 'a.jpg': JPG + b'a'})
        with self.assertRaises(a.Erreur):
            a.acquerir(self.depot, self.stock, 'coral_stone_wall',
                       lambda u, *r: lire(u, *r) if 'api.' in u else b'zz')
        self.assertFalse((self.depot / 'assets/library/recus').exists())

    def test_hotes_taille_et_somme(self):
        corps = {'d.jpg': JPG + b'dd', 'n.jpg': JPG + b'nn', 'a.jpg': JPG + b'aa'}
        lire, hotes = self.faux_reseau(corps), []
        def espion(url, limite, permis):
            hotes.append(permis)
            return lire(url, limite, permis)
        a.acquerir(self.depot, self.stock, 'coral_stone_wall', espion)
        self.assertEqual(hotes[0], {'api.polyhaven.com'})
        self.assertTrue(all(h == {'dl.polyhaven.org', 'dl.polyhaven.com'} for h in hotes[1:]))
        for faux in (JPG + b'zz', JPG):  # bonne taille et mauvaise somme, puis mauvaise taille
            shutil.rmtree(self.stock / 'Textures & Materials')
            with self.subTest(faux), self.assertRaisesRegex(a.Erreur, 'contenu inattendu'):
                a.acquerir(self.depot, self.stock, 'coral_stone_wall', lambda u, *r: lire(u, *r) if 'api.' in u else faux)
            (self.stock / 'Textures & Materials').mkdir(exist_ok=True)

    def test_somme_seule(self):
        """Taille fausse mais somme juste : le manifeste est incohérent, donc refusé."""
        corps = {'d.jpg': JPG + b'd', 'n.jpg': JPG + b'n', 'a.jpg': JPG + b'a'}
        lire = self.faux_reseau(corps)
        def menteur(url, limite, permis):
            if 'api.' in url:
                m = json.loads(lire(url, limite, permis))
                m['Diffuse']['2k']['jpg']['size'] += 1
                return json.dumps(m).encode()
            return lire(url, limite, permis)
        with self.assertRaisesRegex(a.Erreur, 'contenu inattendu'):
            a.acquerir(self.depot, self.stock, 'coral_stone_wall', menteur)

    def test_telechargement_deguise(self):
        lire = self.faux_reseau({'d.jpg': b'BLENDER', 'n.jpg': JPG, 'a.jpg': JPG + b'a'})
        with self.assertRaisesRegex(a.Erreur, 'fichier Blender'):
            a.acquerir(self.depot, self.stock, 'coral_stone_wall', lire)
        self.assertEqual([p for p in self.stock.rglob('*') if p.is_file()], [])

    def test_droits_avant_le_reseau(self):
        self.modifier('coral_stone_wall', lambda f: f['validation'].update(status='ecartee'))
        with self.assertRaisesRegex(a.Erreur, 'droits insuffisants'):
            a.acquerir(self.depot, self.stock, 'coral_stone_wall', lambda *r: self.fail('réseau appelé'))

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
        (dossier / 'pas.ogg').write_bytes(OGG + b'pas')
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
        nouvelle = a.publier(self.stock, self.cible, self.depot, remplace=self.version)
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
            a.publier(self.stock, self.cible, self.depot, remplace=self.version)
        self.assertEqual(a.Lecteur(self.cible).version, self.version)

    def test_source_alteree(self):
        (self.stock / 'Audio & Music/kenney_rpg_audio/Audio/pas.ogg').write_bytes(OGG + b'PAS')
        with self.assertRaisesRegex(a.Erreur, 'absente ou altérée'):
            a.publier(self.stock, self.cible, self.depot)

    def test_objet_altere(self):
        self.objet.write_bytes(OGG + b'PAS')
        with self.assertRaisesRegex(a.Erreur, 'altéré'):
            a.verifier_depot(self.cible)
        with self.assertRaisesRegex(a.Erreur, 'altéré'):
            a.publier(self.stock, self.cible, self.depot)
        with self.assertRaisesRegex(a.Erreur, 'altéré'):
            a.Lecteur(self.cible).recuperer('kenney_rpg_audio', self.tmp / 'agent')
        self.assertFalse((self.tmp / 'agent').exists())

    def nouvelle_note(self, note='Autre note', depot=None):
        self.modifier('kite_shield', lambda f: f.update(notes=note))

    def test_copie_ancienne_refusee(self):
        ancienne = self.tmp / 'ancienne'
        shutil.copytree(self.depot, ancienne)
        (ancienne / 'assets/library/recus/kenney_rpg_audio.json').unlink()
        with self.assertRaisesRegex(a.Erreur, self.version + r'(?s:.*)kenney_rpg_audio'):
            a.publier(self.stock, self.cible, ancienne)
        with self.assertRaisesRegex(a.Erreur, 'version active'):
            a.publier(self.stock, self.cible, ancienne, remplace='0' * 64)
        self.assertEqual(a.version_courante(self.cible), self.version)
        self.assertEqual(a.verifier_depot(self.cible), (1, 1))
        choisie = a.publier(self.stock, self.cible, ancienne, remplace=self.version)
        self.assertEqual(a.version_courante(self.cible), choisie)

    def test_remplacer_dans_un_depot_vide(self):
        vide = self.tmp / 'vide'
        vide.mkdir()
        with self.assertRaisesRegex(a.Erreur, 'aucune version'):
            a.publier(self.stock, vide, self.depot, remplace=self.version)

    def test_une_seule_publication(self):
        self.nouvelle_note()
        with a.verrou(self.cible), self.assertRaisesRegex(a.Erreur, 'autre publication'):
            a.publier(self.stock, self.cible, self.depot, remplace=self.version)
        self.assertEqual(a.version_courante(self.cible), self.version)
        a.publier(self.stock, self.cible, self.depot, remplace=self.version)
        self.assertFalse((self.cible / '.publication').exists())

    def test_source_changee_pendant_la_copie(self):
        vide = self.tmp / 'vide'
        vide.mkdir()
        reel = a.preparer
        def puis_change(*x):
            resultat = reel(*x)
            (self.stock / 'Audio & Music/kenney_rpg_audio/Audio/pas.ogg').write_bytes(OGG + b'XXX')
            return resultat
        with mock.patch.object(a, 'preparer', puis_change), self.assertRaisesRegex(a.Erreur, 'pendant la publication'):
            a.publier(self.stock, vide, self.depot)
        self.assertIsNone(a.version_courante(vide))

    def test_catalogue_invalide_jamais_publie(self):
        self.modifier('kite_shield', lambda f: f.update(author=''))
        with self.assertRaisesRegex(a.Erreur, 'catalogue refusé'):
            a.publier(self.stock, self.cible, self.depot, remplace=self.version)

    def test_verifier_signale_les_intrus(self):
        orphelin = 'f' * 64
        for rel in ('Kwang/SK_Kwang.uasset', f'objets/ff/{orphelin}', 'objets/ff/.part-abc', f'versions/{self.version}/note.txt',
                    'versions/lisez-moi.txt', '.publication'):
            chemin = self.cible / rel
            chemin.parent.mkdir(parents=True, exist_ok=True)
            chemin.write_bytes(b'x')
            with self.subTest(rel), self.assertRaisesRegex(a.Erreur, 'fichier inattendu ' + rel.replace('.', r'\.')):
                a.verifier_depot(self.cible)
            chemin.unlink()
        self.assertEqual(a.verifier_depot(self.cible), (1, 1))

    def test_verifier_nomme_toutes_les_anomalies(self):
        (self.cible / 'versions' / self.version / 'CREDITS.md').write_text('effacé')
        (self.cible / 'x.uasset').write_bytes(b'x')
        self.objet.unlink()
        with self.assertRaises(a.Erreur) as e:
            a.verifier_depot(self.cible)
        for attendu in ('anomalies trouvées : 3', 'crédits absents ou altérés', 'x.uasset', 'objet absent'):
            self.assertIn(attendu, str(e.exception))

    def test_version_alteree_refusee_a_la_publication(self):
        (self.cible / 'versions' / self.version / 'CREDITS.md').write_text('effacé')
        with self.assertRaisesRegex(a.Erreur, 'version altérée'):
            a.publier(self.stock, self.cible, self.depot)

    @unittest.skipIf(os.name == 'nt', 'créer un lien demande des droits particuliers sous Windows')
    def test_verifier_signale_un_lien(self):
        (self.cible / 'objets/ailleurs').symlink_to(self.stock)
        with self.assertRaisesRegex(a.Erreur, 'lien inattendu objets/ailleurs'):
            a.verifier_depot(self.cible)

    def test_verifier_ignore_le_bruit_des_systemes(self):
        for rel in ('versions/Thumbs.db', 'versions/desktop.ini', '.DS_Store'):
            (self.cible / rel).write_bytes(b'x')
        (self.cible / 'lost+found').mkdir()
        (self.cible / 'lost+found/#123').write_bytes(b'x')
        self.assertEqual(a.verifier_depot(self.cible), (1, 1))

    def test_verifier_courant(self):
        a.ecrire_atomique(self.cible / 'courant.json', a.ecrire_json(dict(schema=1, version='0' * 64)))
        with self.assertRaisesRegex(a.Erreur, 'version absente'):
            a.verifier_depot(self.cible)

    def test_version_incomplete_nommee_puis_reprise(self):
        self.nouvelle_note()
        reel = a.ecrire_atomique
        def coupe(cible, donnees):
            if cible.name == 'index.json':
                raise OSError('coupure')
            reel(cible, donnees)
        with mock.patch.object(a, 'ecrire_atomique', coupe), self.assertRaises(OSError):
            a.publier(self.stock, self.cible, self.depot, remplace=self.version)
        coupee, = {p.name for p in (self.cible / 'versions').iterdir()} - {self.version}
        self.assertEqual(a.Lecteur(self.cible).version, self.version)
        with self.assertRaisesRegex(a.Erreur, 'version incomplète.*' + coupee):
            a.verifier_depot(self.cible)
        self.assertEqual(a.publier(self.stock, self.cible, self.depot, remplace=self.version), coupee)
        self.assertEqual(a.verifier_depot(self.cible), (2, 1))

    def test_retouche_du_texte_des_credits(self):
        reel = a.rendre_credits
        with mock.patch.object(a, 'rendre_credits', lambda *x: reel(*x).replace('Ne pas le modifier', 'Ne jamais le modifier')):
            (self.depot / 'assets/library/CREDITS.md').write_text(a.rendre_credits(*a.charger(self.depot)), encoding='utf-8')
            nouvelle = a.publier(self.stock, self.cible, self.depot, remplace=self.version)
        self.assertNotEqual(nouvelle, self.version)
        self.assertEqual(a.verifier_depot(self.cible), (2, 1))

    def test_retrait(self):
        self.nouvelle_note()
        seconde = a.publier(self.stock, self.cible, self.depot, remplace=self.version)
        sha = self.objet.name
        self.assertEqual(a.retirer(self.cible, 'kenney_rpg_audio', 'Licence contestée', simulation=True), ([sha], []))
        self.assertTrue(self.objet.exists())
        self.assertEqual(a.retirer(self.cible, 'kenney_rpg_audio', 'Licence contestée'), ([sha], []))
        self.assertFalse(self.objet.exists())
        for version in (None, self.version, seconde):
            with self.subTest(version), self.assertRaisesRegex(a.Erreur, 'retirée le .*Licence contestée'):
                a.Lecteur(self.cible, version).recuperer('kenney_rpg_audio', self.tmp / 'agent')
        self.assertFalse((self.tmp / 'agent').exists())
        self.assertEqual(a.verifier_depot(self.cible), (2, 0))
        with self.assertRaisesRegex(a.Erreur, 'supprimer son reçu'):
            a.publier(self.stock, self.cible, self.depot)
        (self.depot / 'assets/library/recus/kenney_rpg_audio.json').unlink()
        a.publier(self.stock, self.cible, self.depot, remplace=seconde)
        self.assertEqual(a.verifier_depot(self.cible), (3, 0))

    def test_retrait_sous_un_autre_nom(self):
        a.retirer(self.cible, 'kenney_rpg_audio', 'Licence contestée')
        (self.depot / 'assets/library/recus/kenney_rpg_audio.json').unlink()
        self.ranger('kenney_ui_audio', 'autre.ogg', OGG + b'pas')
        a.enregistrer(self.depot, self.stock, 'kenney_ui_audio')
        with self.assertRaisesRegex(a.Erreur, 'ressource retirée'):
            a.publier(self.stock, self.cible, self.depot, remplace=self.version)

    def test_retrait_garde_un_fichier_partage(self):
        self.ranger('kenney_ui_audio', 'autre.ogg', OGG + b'pas')
        a.enregistrer(self.depot, self.stock, 'kenney_ui_audio')
        a.publier(self.stock, self.cible, self.depot, remplace=self.version)
        self.assertEqual(a.retirer(self.cible, 'kenney_rpg_audio', 'Licence contestée'), ([], [self.objet.name]))
        base = a.Lecteur(self.cible).recuperer('kenney_ui_audio', self.tmp / 'agent')
        self.assertEqual((base / 'autre.ogg').read_bytes(), OGG + b'pas')
        with self.assertRaisesRegex(a.Erreur, 'retirée'):
            a.Lecteur(self.cible).recuperer('kenney_rpg_audio', self.tmp / 'agent')
        # La seconde est contestée à son tour : plus personne n'a le droit au fichier, il disparaît.
        self.assertEqual(a.retirer(self.cible, 'kenney_ui_audio', 'Licence contestée')[0], [self.objet.name])
        self.assertEqual(a.verifier_depot(self.cible), (2, 0))

    def test_retrait_coupe_puis_relance(self):
        with mock.patch.object(Path, 'unlink', side_effect=OSError('coupure')), self.assertRaises(OSError):
            a.retirer(self.cible, 'kenney_rpg_audio', 'Licence contestée')
        with self.assertRaisesRegex(a.Erreur, 'retirée'):
            a.Lecteur(self.cible).recuperer('kenney_rpg_audio', self.tmp / 'agent')
        (self.cible / '.publication').unlink()
        with self.assertRaisesRegex(a.Erreur, 'fichier inattendu objets'):
            a.verifier_depot(self.cible)
        a.retirer(self.cible, 'kenney_rpg_audio', 'Licence contestée')
        self.assertEqual(a.verifier_depot(self.cible), (1, 0))

    def test_retrait_refuse(self):
        for cle, motif in (('kite_shield', 'x'), ('kenney_rpg_audio', ''), ('kenney_rpg_audio', 'voir nom@exemple.org')):
            with self.subTest(cle, motif=motif), self.assertRaises(a.Erreur):
                a.retirer(self.cible, cle, motif)

    def test_contenu_deguise_deja_publie(self):
        """Publié par une version de l'outil sans ce contrôle : verifier le signale et recuperer le refuse."""
        self.ranger('kenney_ui_audio', 'a.ogg', b'BLENDER')
        with mock.patch.object(a, 'controler_contenu'):
            a.enregistrer(self.depot, self.stock, 'kenney_ui_audio')
            a.publier(self.stock, self.cible, self.depot, remplace=self.version)
        with self.assertRaisesRegex(a.Erreur, 'fichier Blender'):
            a.verifier_depot(self.cible)
        with self.assertRaisesRegex(a.Erreur, 'fichier Blender'):
            a.Lecteur(self.cible).recuperer('kenney_ui_audio', self.tmp / 'agent')
        self.assertFalse((self.tmp / 'agent').exists())

    def test_credit_pose_avant_le_fichier(self):
        reel = a.ecrire_atomique
        def coupe(cible, donnees):
            if cible.name == 'pas.ogg':
                raise OSError('coupure')
            reel(cible, donnees)
        with mock.patch.object(a, 'ecrire_atomique', coupe), self.assertRaises(OSError):
            a.Lecteur(self.cible).recuperer('kenney_rpg_audio', self.tmp / 'agent')
        self.assertTrue((self.tmp / 'agent/Audio & Music/kenney_rpg_audio' / a.CREDIT).is_file())

    def test_registre_des_retraits_obligatoire(self):
        (self.cible / 'retraits.json').unlink()
        with self.assertRaises((a.Erreur, OSError)):
            a.Lecteur(self.cible).recuperer('kenney_rpg_audio', self.tmp / 'agent')
        with self.assertRaises((a.Erreur, OSError)):
            a.verifier_depot(self.cible)

    def test_credit_rendu_avec_la_ressource(self):
        self.ranger('fab_quendel_city_nature', 'foret.wav', SAINS['x.wav'])
        a.enregistrer(self.depot, self.stock, 'fab_quendel_city_nature')
        a.publier(self.stock, self.cible, self.depot, remplace=self.version)
        base = a.Lecteur(self.cible).recuperer('fab_quendel_city_nature', self.tmp / 'agent')
        texte = (base / a.CREDIT).read_text(encoding='utf-8')
        licences, fiches = a.charger(self.depot)
        f = a.trouver(fiches, 'fab_quendel_city_nature')
        for attendu in (f['license']['attribution'], f['source'], licences['CC-BY-4.0']['url'], *licences['CC-BY-4.0']['conditions']):
            self.assertIn(attendu, texte)
        (base / a.CREDIT).unlink()  # perdu : une nouvelle demande le remet, sans retélécharger
        a.Lecteur(self.cible).recuperer('fab_quendel_city_nature', self.tmp / 'agent')
        self.assertTrue((base / a.CREDIT).is_file())

    def forger(self, action):
        """Version fabriquée à la main, avec une empreinte juste, comme le ferait un compte de publication volé."""
        index = json.loads((self.cible / 'versions' / self.version / 'index.json').read_bytes())
        action(index)
        octets = a.ecrire_json(index)
        version = hashlib.sha256(octets).hexdigest()
        dossier = self.cible / 'versions' / version
        dossier.mkdir()
        (dossier / 'index.json').write_bytes(octets)
        return version

    def test_index_forge(self):
        def fichiers(cle, nom):
            def action(index):
                a.trouver(index['resources'], cle)['files'] = [dict(name=nom, bytes=1, sha256='0' * 64)]
            return action
        for cle, nom in (('fab_paragon_kwang', 'Kwang.fbx'), ('kenney_rpg_audio', '../x.ogg'), ('kenney_rpg_audio', 'x.uasset')):
            with self.subTest(cle, nom=nom), self.assertRaises(a.Erreur):
                a.Lecteur(self.cible, self.forger(fichiers(cle, nom)))

    def test_objet_remplace_a_taille_egale(self):
        self.objet.write_bytes(OGG + b'SAP')
        with self.assertRaisesRegex(a.Erreur, 'objet altéré'):
            a.Lecteur(self.cible).recuperer('kenney_rpg_audio', self.tmp / 'agent')

    def test_pointeur_hostile(self):
        for corps in ('[]', 'null', '{"version":["a"]}', '{"version":"x"}', '{}'):
            (self.cible / 'courant.json').write_text(corps)
            with self.subTest(corps), self.assertRaisesRegex(a.Erreur, 'version invalide'):
                a.Lecteur(self.cible)

    def test_commandes(self):
        """Ce que lit la personne qui publie : version remplacée, pertes, et aucune suppression sans --appliquer."""
        def lancer(*mots):
            sortie, erreur = io.StringIO(), io.StringIO()
            with mock.patch.object(a, 'preparer', lambda stock, depot=None, reel=a.preparer: reel(stock, self.depot)), \
                    contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
                code = a.main([str(m) for m in mots])
            return code, sortie.getvalue() + erreur.getvalue()
        (self.depot / 'assets/library/recus/kenney_rpg_audio.json').unlink()
        code, texte = lancer('publier', '--stock', self.stock, '--cible', self.cible, '--simulation')
        self.assertEqual(code, 0)
        self.assertIn(f'Version remplacée : {self.version}', texte)
        self.assertIn('retirées ou changées : kenney_rpg_audio', texte)
        code, texte = lancer('publier', '--stock', self.stock, '--cible', self.cible)
        self.assertEqual((code, self.version in texte), (1, True))
        code, _ = lancer('publier', '--stock', self.stock, '--cible', self.cible, '--remplace', self.version)
        self.assertEqual(code, 0)
        retrait = ('retirer', 'kenney_rpg_audio', '--cible', self.cible, '--motif', 'Licence contestée')
        self.assertIn('rien n’a été fait', lancer(*retrait)[1])
        self.assertTrue(self.objet.exists())
        self.assertEqual(lancer(*retrait, '--appliquer')[0], 0)
        self.assertFalse(self.objet.exists())
        self.assertEqual(lancer('verifier', self.cible)[0], 0)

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
        self.assertEqual((base / 'Audio/pas.ogg').read_bytes(), OGG + b'pas')

    def test_http_en_clair_refuse(self):
        with self.assertRaisesRegex(a.Erreur, 'adresse refusée'):
            a.Lecteur('http://assets.example.org')


class Deploiement(unittest.TestCase):
    """Le serveur n'est pas déployé : ces règles évitent d'ouvrir le partage par une modification du dépôt."""
    DOSSIER = a.DEPOT / 'deploy/asset-library'

    def lire(self, nom):
        lignes = (self.DOSSIER / nom).read_text(encoding='utf-8').splitlines()
        return [l.strip() for l in lignes if l.strip() and not l.strip().startswith(('#', '//'))]

    def test_samba(self):
        lignes = self.lire('smb.conf')
        for attendu in ('bind interfaces only = no', 'hosts allow = 127. ::1 100.64.0.0/10 fd7a:115c:a1e0::/48', 'smb ports = 445',
                        'disable netbios = yes', 'server min protocol = SMB3', 'server smb encrypt = required',
                        'map to guest = never', 'valid users = aelyra-publication', 'follow symlinks = no'):
            self.assertIn(attendu, lignes)
        self.assertFalse([l for l in lignes if l.startswith(('guest', 'public', 'interfaces', 'include', 'wide links'))])

    @unittest.skipUnless(shutil.which('testparm'), 'Samba absent')
    def test_samba_decide(self):
        """Décision réelle de Samba pour une adresse de chaque réseau."""
        for adresse, attendu in (('100.64.0.10', 'Allow'), ('fd7a:115c:a1e0::10', 'Allow'), ('127.0.0.1', 'Allow'), ('100.128.0.1', 'Deny'),
                                 ('192.168.50.10', 'Deny'), ('10.0.0.4', 'Deny'), ('fd7a:115c:a1e1::10', 'Deny'), ('2001:db8::10', 'Deny')):
            sortie = subprocess.run(['testparm', '-s', self.DOSSIER / 'smb.conf', 'client', adresse], capture_output=True, text=True)
            with self.subTest(adresse):
                self.assertIn(f'{attendu} connection from client ({adresse})', sortie.stdout + sortie.stderr)

    def maison(self, *options):
        """Lance la partie du script qui fabrique les réglages, et rend ceux qu'il poserait."""
        texte = (self.DOSSIER / 'preparer-vm.sh').read_text(encoding='utf-8')
        debut = texte[:texte.index('# nmbd annonce')].replace('$(dirname "$0")', str(self.DOSSIER))
        return subprocess.run(['bash', '-c', debut + 'cat "$SAMBA"; echo COUPE; cat "$SYSTEMD"', 'x', '--simuler', *options], capture_output=True, text=True)

    def test_reseau_de_la_maison(self):
        r = self.maison('--reseau-local=192.0.2.0/24')
        samba, systemd = r.stdout.split('COUPE\n')
        self.assertIn('   hosts allow = 127. ::1 192.0.2.0/24\n', samba)
        self.assertEqual([l for l in systemd.splitlines() if l.startswith('IPAddress')], ['IPAddressDeny=any', 'IPAddressAllow=localhost', 'IPAddressAllow=192.0.2.0/24'])
        for garde in ('server smb encrypt = required', 'map to guest = never', 'restrict anonymous = 2'):
            self.assertIn(garde, samba)
        self.assertEqual(samba.count('valid users = aelyra-publication'), samba.count('path = '))  # aucun partage sans compte
        for faux in ('0.0.0.0/0', '10.0.0.0/8', '', '192.0.2.0/24 0.0.0.0/0'):
            with self.subTest(faux):
                self.assertEqual(self.maison(f'--reseau-local={faux}').returncode, 2)
        if shutil.which('testparm'):
            with tempfile.NamedTemporaryFile('w', suffix='.conf') as f:
                f.write(samba)
                f.flush()
                for adresse, attendu in (('192.0.2.10', 'Allow'), ('100.64.0.10', 'Deny'), ('198.51.100.4', 'Deny'), ('fd7a:115c:a1e0::10', 'Deny')):
                    s = subprocess.run(['testparm', '-s', f.name, 'client', adresse], capture_output=True, text=True)
                    with self.subTest(adresse):
                        self.assertIn(f'{attendu} connection from client ({adresse})', s.stdout + s.stderr)

    def test_systemd(self):
        self.assertEqual(self.lire('smbd-reseau.conf'), ['[Unit]', 'RequiresMountsFor=/srv/aelyra-assets', '[Service]', 'IPAddressDeny=any', 'IPAddressAllow=localhost',
                                                         'IPAddressAllow=100.64.0.0/10', 'IPAddressAllow=fd7a:115c:a1e0::/48'])

    def test_script(self):
        lignes = self.lire('preparer-vm.sh')
        self.assertIn('APPLIQUER=false', lignes)
        self.assertTrue(any('smbd-reseau.conf' in l for l in lignes))
        self.assertTrue(any(l.startswith('faire tailscale serve --bg --https=443') for l in lignes))
        self.assertFalse([l for l in lignes if 'funnel' in l])

    def test_droits_tailscale(self):
        regles = [l for l in self.lire('tailscale-grants.hujson') if '"ip":' in l]
        self.assertEqual(len(regles), 3)
        # La troisième règle ne donne que la lecture des mesures : ni partage, ni administration.
        self.assertEqual([l.split('"ip":')[1] for l in regles if '"src": ["tag:aelyra-assets"]' in l], [' ["tcp:9100"]},'])
        for l in regles:
            self.assertNotIn('*', l)
            self.assertEqual('tcp:445' in l, '"src": ["tag:aelyra-publication"]' in l)


if __name__ == '__main__':
    unittest.main()
