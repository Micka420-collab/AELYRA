"""Ce que le dépôt affirme sur les sons : une source lisible, une licence qui permet la vente, un crédit quand il est dû.

Sans dépendance : python -m unittest tools.sons.tests.test_provenance
"""
import json, pathlib, re, unittest, urllib.parse

ICI = pathlib.Path(__file__).resolve().parents[1]
LICENCES = {'CC0-1.0', 'PDM-1.0', 'CC-BY-3.0', 'CC-BY-4.0', 'Domaine-public-NPS', 'Permission-Iowa-MIS'}
SITES = {'archive.org', 'freesound.org', 'zenodo.org', 'theremin.music.uiowa.edu', 'www.nps.gov', 'catalog.data.gov', 'github.com'}
PAGES = {'https://huggingface.co/datasets/MLCommons/ml_spoken_words'}      # un site où chacun dépose ce qu'il veut : seule cette page a été lue
SONS = {'.wav', '.mp3', '.flac', '.ogg', '.aif', '.aiff', '.m4a', '.opus', '.wem', '.uasset'}


class Provenance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lots = json.loads((ICI / 'provenance.json').read_text(encoding='utf-8'))['lots']
        cls.credits = (ICI / 'CREDITS.md').read_text(encoding='utf-8')
        cls.sons = [(l['dossier'], s) for l in cls.lots for s in l['sons']]

    def test_chaque_son_a_une_source_et_une_licence_qui_permet_la_vente(self):
        self.assertGreater(len(self.sons), 800)
        for dossier, s in self.sons:
            with self.subTest(dossier=dossier, son=s['fichier']):
                self.assertRegex(s['sha256_son'], r'^[0-9a-f]{64}$')
                self.assertFalse(s['fichier'].startswith('/') or '..' in s['fichier'])
                self.assertTrue(s['prises'])
                for titre, auteur, licence, page, *_ in s['prises']:
                    self.assertTrue(titre and auteur)
                    self.assertIn(licence, LICENCES)
                    u = urllib.parse.urlsplit(page)
                    self.assertEqual(u.scheme, 'https')
                    self.assertTrue(u.hostname in SITES or page in PAGES, page)

    def test_aucun_son_en_double_dans_un_dossier(self):
        for l in self.lots:
            with self.subTest(dossier=l['dossier']):
                noms = [s['fichier'] for s in l['sons']]
                self.assertEqual(len(noms), len(set(noms)))

    def test_chaque_credit_obligatoire_est_ecrit(self):
        obligatoires = self.credits.split('## Crédit de courtoisie')[0]
        for dossier, s in self.sons:
            for titre, auteur, licence, page, *_ in s['prises']:
                if not licence.startswith('CC-BY'): continue
                with self.subTest(dossier=dossier, son=s['fichier'], titre=titre):
                    if dossier.startswith('originaux/'):
                        lignes = [x for x in self.credits.splitlines() if page in x and 'Crédit obligatoire' in x]
                    else:
                        lignes = [x for x in obligatoires.splitlines() if page in x and f"{dossier}/{s['fichier']}" in x]
                    self.assertTrue(lignes, 'crédit absent')
                    self.assertTrue(any(auteur in x for x in lignes), 'auteur absent')

    def test_un_cc0_que_sa_page_n_affiche_pas_a_sa_preuve(self):
        """La page du recueil « Sound of Work » dit Public Domain Mark : le CC0 d'une de ses prises se lit ailleurs."""
        prouves = 0
        for dossier, s in self.sons:
            for titre, auteur, licence, page, debut, fin, *preuve in s['prises']:
                due = licence == 'CC0-1.0' and page.endswith('/sow-blacksmith-ed1')
                with self.subTest(dossier=dossier, son=s['fichier'], titre=titre):
                    self.assertEqual(len(preuve), int(due))
                    if due:
                        self.assertRegex(preuve[0], r'^https://freesound\.org/s/\d+/$')
                        self.assertTrue([x for x in self.credits.splitlines() if preuve[0] in x and f"{dossier}/{s['fichier']}" in x])
                        prouves += 1
        self.assertGreater(prouves, 0)

    def test_ni_adresse_ni_telephone_recopie(self):
        for dossier, s in self.sons:
            for _, auteur, *_ in s['prises']:
                self.assertNotRegex(auteur, r'@|\+?\d[\d .-]{8,}', f"{dossier}/{s['fichier']}")


class Depot(unittest.TestCase):
    def test_aucun_son_dans_le_depot_public(self):
        intrus = [p.relative_to(ICI).as_posix() for p in ICI.rglob('*') if p.suffix.lower() in SONS]
        self.assertEqual(intrus, [])

    def test_aucun_chemin_de_poste_dans_les_outils(self):
        for p in [*ICI.glob('outils/*'), *ICI.glob('recettes/*')]:
            if p.suffix in {'.py', '.sh', '.json'} and not re.match(r'(lot|essai)-', p.name):
                with self.subTest(fichier=p.name):
                    self.assertNotRegex(p.read_text(encoding='utf-8'), r'/home/|/tmp/|/mnt/|[A-Z]:\\\\')


if __name__ == '__main__':
    unittest.main()
