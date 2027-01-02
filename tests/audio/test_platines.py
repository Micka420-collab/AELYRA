"""Les platines du jeu (native/audio/platines.cpp) comparées au banc écrit à part : trois parties entières, échantillon par échantillon."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / 'tools'))

from audio import rejouer  # noqa: E402


class Calcule(rejouer.Banc):
    """Des bandes calculées : chaque échantillon dit de quelle pièce, de quelle couche et de quelle image il vient (essai_platines.cpp)."""

    def __init__(self):
        super().__init__()
        self.rang = {p: i for i, p in enumerate(self.rangs())}

    def rangs(self) -> list[str]:
        return [p for p, d in self.pieces.items() if len(d['couches']) <= 8]      # au-delà, le chef laisse la pièce à sa scène

    def longueur(self, piece: str, couche: int) -> int:
        p = self.pieces[piece]
        return p.get('echantillons') or rejouer.image(p['duree_s'])

    def bande(self, piece: str, couche: int, k: np.ndarray) -> np.ndarray:
        x = np.uint64((self.rang[piece] << 40) ^ (couche << 34)) ^ (k.astype(np.uint64) << np.uint64(1))
        y = np.empty((len(k), 2), np.float32)
        for cote in (0, 1):
            z = (x ^ np.uint64(cote)) + np.uint64(0x9E3779B97F4A7C15)
            z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
            z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
            y[:, cote] = (((z ^ (z >> np.uint64(31))) >> np.uint64(40)).astype(np.int64) - (1 << 23)) / (1 << 23)
        y[k >= self.longueur(piece, couche)] = 0
        return y


@unittest.skipUnless(shutil.which('g++') or shutil.which('clang++'), 'aucun compilateur ici')
class Platines(unittest.TestCase):
    def test_trois_parties_a_l_echantillon_pres(self):
        compilateur = os.environ.get('CXX') or ('g++' if shutil.which('g++') else 'clang++')
        parties = sorted((RACINE / 'tools/audio/parties').glob('*.json'))
        self.assertGreaterEqual(len(parties), 3)
        with tempfile.TemporaryDirectory() as dossier:
            essai, brut = rejouer.construire(Path(dossier) / 'essai', compilateur), Path(dossier) / 'partie.f32'
            for partie in parties:
                with self.subTest(partie.stem):
                    fini = subprocess.run([str(essai), str(RACINE / 'design'), 'melanger', str(partie), str(brut)], capture_output=True, text=True)
                    self.assertEqual(fini.returncode, 0, fini.stdout)
                    jeu = np.fromfile(brut, np.float32).reshape(-1, 2)
                    banc = Calcule().melanger(rejouer.feuille(partie, essai))
                    self.assertEqual(jeu.shape, banc.shape)
                    self.assertGreater(np.abs(banc).max(), 0.5)
                    self.assertLess(np.abs(jeu - banc).max(), 2e-6)


if __name__ == '__main__':
    unittest.main()
