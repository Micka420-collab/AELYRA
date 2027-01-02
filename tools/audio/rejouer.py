"""Rejoue une partie : le vrai chef d'orchestre du jeu (native/audio) décide, les vraies musiques sonnent.

    python tools/audio/rejouer.py partie.json --sons DOSSIER --vers partie.flac

La partie dit ce qui arrive au joueur, seconde par seconde ; rien n'y dit quoi jouer. Les sons sont ceux de `aelyra_son.py rendre`.
"""
from __future__ import annotations

import argparse
from functools import lru_cache
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
import soundfile as sf

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audio.moteur.base import SR  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
DRAPEAUX = '-std=c++17 -O2 -fno-exceptions -fno-rtti -ffp-contract=off'.split()
GLISSE = 0.1        # le jeu rejoint chaque gain en un dixième de seconde
AVANCE = 0.03       # une boucle part trois centièmes avant l'heure, et s'ouvre en deux : ses attaques restent entières
OUVRE = 0.02


def construire(vers: Path, compilateur: str = 'g++') -> Path:
    """L'essai du chef, construit une fois."""
    natif = RACINE / 'native'
    subprocess.run([compilateur, *DRAPEAUX, *map(str, sorted((natif / 'audio').glob('*.cpp'))), str(natif / 'world/ronde.cpp'), '-o', str(vers)], check=True)
    return vers


def feuille(partie: Path, essai: Path) -> dict:
    """Ce que le chef a décidé, battement par battement."""
    fini = subprocess.run([str(essai), str(RACINE / 'design'), 'jouer', str(partie)], capture_output=True, text=True, check=True)
    return json.loads(fini.stdout)


class Banc:
    """Les platines du jeu, hors du jeu : chaque voix entre à l'échantillon près, et ses couches suivent les gains du chef."""

    def __init__(self, sons: Path):
        self.sons = sons
        self.pieces = {p['id']: p for p in json.loads((RACINE / 'design/audio/musiques.json').read_text(encoding='utf-8'))['pieces']}
        self.fichiers = {f.stem: f for f in sorted(sons.rglob('*.flac')) + sorted(sons.rglob('*.wav'))}
        self.prendre = lru_cache(maxsize=24)(self._prendre)

    def _prendre(self, nom: str) -> np.ndarray:
        x, taux = sf.read(str(self.fichiers[nom]), always_2d=True, dtype='float32')
        assert taux == SR, nom
        return x

    def extrait(self, piece: str, couche: int, origine: float, a: int, b: int) -> np.ndarray:
        """Les échantillons [a, b[ de la partie, pour une pièce partie à `origine` secondes."""
        p = self.pieces[piece]
        x = self.prendre(list(p['couches'].values())[couche])
        k = np.arange(a, b) - round(origine * SR)
        if 'echantillons' in p:
            return x[k % p['echantillons']]
        y = np.zeros((b - a, 2), np.float32)
        dedans = (k >= 0) & (k < len(x))
        y[dedans] = x[k[dedans]]
        return y

    def melanger(self, f: dict) -> np.ndarray:
        n = round(f['duree'] * SR)
        sortie = np.zeros((n, 2), np.float64)
        temps = np.array([b[0] for b in f['feuille']])
        voix: dict[int, dict] = {}
        for i, (_, platines, *_reste) in enumerate(f['feuille']):
            for v in platines:
                if v:
                    d = voix.setdefault(v[1], {'piece': v[0], 'origine': v[2], 'de': v[3], 'i': i, 'gains': []})
                    d['a'] = v[4]
                    d['gains'].append(v[5])
        for d in voix.values():
            g = np.array(d['gains'])
            i, j = d['i'], d['i'] + len(g)
            fin = temps[j] if j < len(temps) else f['duree'] + 1
            boucle = 'echantillons' in self.pieces[d['piece']]
            a, b = max(0, round((d['de'] - AVANCE * boucle) * SR)), min(n, round(min(d['a'], fin + GLISSE) * SR))
            if b <= a:
                continue
            t = np.arange(a, b) / SR
            for c in range(g.shape[1]):
                if g[:, c].max() <= 0:
                    continue
                points = np.concatenate([[temps[i]], temps[i:j] + GLISSE / 2, [fin + GLISSE]])
                e = np.interp(t, points, np.concatenate([[g[0, c]], g[:, c], [0 if j < len(temps) else g[-1, c]]]))
                bords = np.minimum(1, (b - np.arange(a, b)) / (OUVRE * SR))
                if boucle:
                    bords = np.minimum(bords, np.arange(b - a) / (OUVRE * SR))
                sortie[a:b] += self.extrait(d['piece'], c, d['origine'], a, b) * (e * bords)[:, None]
        coups = {s[2]: s for b in f['feuille'] for s in b[2]}
        for piece, couche, _, a in coups.values():
            x = self.prendre(list(self.pieces[piece]['couches'].values())[couche])
            k = round(a * SR)
            m = min(len(x), n - k)
            if m > 0:
                sortie[k:k + m] += x[:m]
        return sortie


def main(arguments: list[str] | None = None) -> int:
    lecteur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lecteur.add_argument('partie', type=Path)
    lecteur.add_argument('--sons', type=Path, required=True)
    lecteur.add_argument('--vers', type=Path, required=True)
    lecteur.add_argument('--essai', type=Path, help="l'essai du chef déjà construit")
    a = lecteur.parse_args(arguments)
    with tempfile.TemporaryDirectory() as dossier:
        f = feuille(a.partie, a.essai or construire(Path(dossier) / 'essai'))
    from audio.rendu import ecrire
    ecrire(a.vers, Banc(a.sons).melanger(f), 24)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
