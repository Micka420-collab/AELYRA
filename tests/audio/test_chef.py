"""Le chef d'orchestre du jeu (native/audio) : ses tables suivent les partitions, ses règles nomment de vrais lieux, ses preuves passent."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / 'tools'))

from audio import tables  # noqa: E402
from audio.repertoire import pieces  # noqa: E402

DRAPEAUX = '-std=c++17 -O2 -Wall -Wextra -Wshadow -Werror -fno-exceptions -fno-rtti -ffp-contract=off -pthread'.split()


def lire(chemin: str):
    return json.loads((RACINE / 'design' / chemin).read_text(encoding='utf-8'))


class Tables(unittest.TestCase):
    def test_les_partitions_et_la_table_disent_la_meme_chose(self):
        self.assertEqual(tables.FICHIER.read_text(encoding='utf-8'), tables.texte(), 'relancer « python tools/audio/aelyra_son.py tables »')

    def test_une_piece_a_refaire_n_est_pas_donnee_au_jeu(self):
        connues = {p['id'] for p in lire('audio/musiques.json')['pieces']}
        self.assertEqual({p.id for p in pieces().values() if p.etat != 'a_refaire'}, connues)

    def test_les_lieux_les_donjons_et_les_gardiens_existent(self):
        regles = lire('audio/chef.json')
        zones = {z['id'] for z in lire('data/zones.json')['records']}
        donjons = {d['id']: d for d in lire('data/dungeons.json')['records']}
        for lieu in regles['lieux']:
            self.assertIn(lieu['zone'], zones)
        for d in regles['donjons']:
            creatures = {s['creature_id'] for e in donjons[d['donjon']]['encounters'] for s in e['spawn']}
            for g in d['gardiens']:
                self.assertIn(g['creature'], creatures, d['donjon'])

    def test_chaque_forme_du_calme_laisse_du_silence(self):
        calme = lire('audio/chef.json')['calme']
        self.assertGreaterEqual(calme['silences'], 1)
        for forme in calme['formes']:
            self.assertEqual(forme['couches']['fond'], [0, 8], 'le fond porte tout le passage')
            self.assertLess(max(a for a, b in forme['couches'].values()), 8)


@unittest.skipUnless(shutil.which('g++') or shutil.which('clang++'), 'aucun compilateur ici')
class Chef(unittest.TestCase):
    def test_toutes_les_preuves(self):
        compilateur = os.environ.get('CXX') or ('g++' if shutil.which('g++') else 'clang++')
        natif = RACINE / 'native'
        with tempfile.TemporaryDirectory() as dossier:
            essai = Path(dossier) / 'essai'
            subprocess.run([compilateur, *DRAPEAUX, *map(str, sorted((natif / 'audio').glob('*.cpp'))), str(natif / 'world/ronde.cpp'), '-o', str(essai)], check=True)
            fini = subprocess.run([str(essai), str(RACINE / 'design'), 'verifier'], capture_output=True, text=True)
        self.assertEqual(fini.returncode, 0, fini.stdout[-4000:])


if __name__ == '__main__':
    unittest.main()
