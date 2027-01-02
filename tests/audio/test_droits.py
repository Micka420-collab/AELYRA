"""Les droits : aucun son ne peut entrer dans un fichier livré sans un auteur, une licence qui permet la vente, et une page pour le prouver."""
from __future__ import annotations

import ast
import copy
import json
from pathlib import Path
import re
import sys
import unittest
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / 'tools'))
from audio import droits, fiches  # noqa: E402
from audio.moteur import rue  # noqa: E402
from audio.moteur.instruments import CATALOGUE  # noqa: E402
from audio.moteur.manieres import MANIERES  # noqa: E402
from audio.moteur.synthese import CALCULES  # noqa: E402
from audio.repertoire import pieces  # noqa: E402

CODE = sorted((RACINE / 'tools/audio').rglob('*.py'))
PRIVE = re.compile(r'(?i)[a-z]:\\users|/home/|/mnt/|/root/|\b\d{1,3}(?:\.\d{1,3}){3}\b|[\w.+-]+@[\w-]+\.[a-z]{2,}')


class Registre(unittest.TestCase):
    def test_chaque_fiche_est_complete_et_permet_de_vendre(self):
        s = droits.sources()
        for k, f in {**s['banques'], **s['enregistrements']}.items():
            with self.subTest(k):
                self.assertTrue(f['titre'] and f['auteur'])
                self.assertIn(f['licence'], droits.PERMISES)
                self.assertIn(f['licence'], s['licences'])
                self.assertRegex(f['page'], r'^https://')

    def test_chaque_archive_se_verifie(self):
        for k, b in droits.sources()['banques'].items():
            for a in b.get('archives', ()):
                with self.subTest(k):
                    self.assertRegex(a['sha256'], r'^[0-9a-f]{64}$')
                    self.assertGreater(a['octets'], 0)

    def test_une_page_qui_annonce_deux_licences_ne_suffit_pas(self):
        """Une page ne dit qu'une licence. Le son qui en porte une autre cite, à part, la page qui la prouve."""
        pages = {}
        for k, f in droits.sources()['enregistrements'].items():
            pages.setdefault(f['page'], {}).setdefault(f['licence'], []).append((k, f.get('preuve')))
        for page, licences in pages.items():
            if len(licences) > 1:
                with self.subTest(page):
                    sans = [nom for nom, sons in licences.items() if not all(preuve for _, preuve in sons)]
                    self.assertEqual(len(sans), 1, f'{page} : {sorted(licences)}')
                    for nom, sons in licences.items():
                        if nom not in sans:
                            self.assertTrue(all(preuve.startswith('https://') and preuve != page for _, preuve in sons))

    def test_chaque_prise_nommee_dans_les_partitions_a_sa_fiche(self):
        """Le contrôle se fait sans ouvrir les prises : leurs noms sont écrits dans le code, parfois avec un numéro variable."""
        connues, noms = droits.sources()['enregistrements'], set()
        for f in sorted((RACINE / 'tools/audio/oeuvres').rglob('*.py')):
            arbre = ast.parse(f.read_text('utf-8'))
            dans = {id(v) for n in ast.walk(arbre) if isinstance(n, ast.JoinedStr) for v in n.values}
            for n in ast.walk(arbre):
                if isinstance(n, ast.JoinedStr):
                    noms.add(''.join(re.escape(v.value) if isinstance(v, ast.Constant) else r'[\w\-]+' for v in n.values))
                elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in dans:
                    noms.add(re.escape(n.value))
        noms = {n for n in noms if re.search(r'/.*\.(wav|flac|mp3)$', n)}
        self.assertGreater(len(noms), 20)
        for n in sorted(noms):
            with self.subTest(n):
                self.assertTrue(any(re.search(f'(^|/){n}$', k) for k in connues))

    def test_rien_de_prive_dans_ce_qui_est_publie(self):
        for f in [*CODE, droits.SOURCES, *sorted((RACINE / 'tests/audio').glob('*.py'))]:
            if f.name != Path(__file__).name:
                with self.subTest(f.name):
                    self.assertIsNone(PRIVE.search(f.read_text('utf-8')))


class Credits(unittest.TestCase):
    def test_chaque_instrument_sait_d_ou_il_vient(self):
        for i in {*MANIERES, *CATALOGUE, *CALCULES, *rue.DE_LA_RUE}:
            with self.subTest(i):
                droits.credits(droits.banque(i))

    def test_chaque_piece_a_ses_credits_sans_la_rendre(self):
        for p in pieces().values():
            with self.subTest(p.id):
                droits.credits(droits.des_instruments(q.jeu.instrument for m in p.relire() for q in m.pupitres))

    def test_les_voix_et_la_banque_mit_sont_des_credits_obligatoires(self):
        lignes = droits.credits(droits.banque('femmes') + droits.banque('cor'))
        obligatoires = [f for f in lignes if f['obligatoire']]
        self.assertTrue(any('VocalSet' in f['titre'] for f in obligatoires))
        self.assertIn('Crédit obligatoire', droits.texte(obligatoires))

    def test_un_credit_obligatoire_dit_tout_ce_que_sa_licence_demande(self):
        s = droits.sources()
        for k, f in {**s['banques'], **s['enregistrements']}.items():
            if droits.PERMISES[f['licence']]:
                with self.subTest(k):
                    ligne = droits.texte(droits.credits([k]))
                    for demande in (f['titre'], f['auteur'], f['page'], s['licences'][f['licence']]['url'], 'transformé'):
                        self.assertIn(demande, ligne)

    def test_un_son_sans_fiche_arrete_la_fabrication(self):
        with self.assertRaisesRegex(droits.SansDroits, 'inconnu.wav'):
            droits.credits({'sons/effets/inconnu.wav'})

    def test_une_licence_qui_interdit_la_vente_est_refusee(self):
        s = droits.sources()
        for licence in ('CC-BY-NC-4.0', 'CC-BY-SA-4.0', 'GPL-3.0', 'inconnue', ''):
            faux = {**s, 'enregistrements': {'sons/effets/x.wav': {'titre': 'x', 'auteur': 'x', 'licence': licence, 'page': 'https://exemple.org'}}}
            with self.subTest(licence), mock.patch.object(droits, 'sources', return_value=faux), self.assertRaises(droits.SansDroits):
                droits.credits({'sons/effets/x.wav'})

    def test_un_instrument_sans_origine_est_refuse(self):
        with self.assertRaises(droits.SansDroits):
            droits.banque('violon_pris_ailleurs')

    def test_un_fichier_hors_du_catalogue_ne_donne_pas_son_chemin(self):
        self.assertEqual(droits.cle('/un/dossier/personnel/son.wav'), 'hors-catalogue/son.wav')


class Fiches(unittest.TestCase):
    """La bibliothèque du projet dit la même chose que le moteur."""

    def test_les_fiches_publiees_sont_a_jour(self):
        lues, registre = (json.loads(f.read_text('utf-8')) for f in (fiches.FICHES, fiches.LICENCES))
        attendues, voulu = fiches.bibliotheque(copy.deepcopy(lues), copy.deepcopy(registre))
        self.assertEqual(attendues, lues, 'refaire : python -m audio.fiches, depuis tools/')
        self.assertEqual(voulu, registre)

    def test_chaque_musique_du_jeu_a_sa_fiche_et_dit_qui_l_a_ecrite(self):
        publiees = {f['id']: f for f in json.loads(fiches.FICHES.read_text('utf-8'))}
        for p in pieces().values():
            with self.subTest(p.id):
                self.assertEqual(fiches.nom_de_fiche(p) in publiees, p.etat != 'a_refaire')
                if p.etat != 'a_refaire':
                    self.assertTrue(publiees[fiches.nom_de_fiche(p)]['ai']['generated'], 'partition écrite par une IA : le dire')

    def test_les_fiches_des_autres_restent_intactes(self):
        autre = {'id': 'bigsoundbank_0001', 'name': 'à quelqu\'un d\'autre'}
        sortie, _ = fiches.bibliotheque([autre], json.loads(fiches.LICENCES.read_text('utf-8')))
        self.assertIn(autre, sortie)


if __name__ == '__main__':
    unittest.main()
