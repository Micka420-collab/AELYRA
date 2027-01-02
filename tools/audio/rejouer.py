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
DRAPEAUX = '-std=c++17 -O2 -fno-exceptions -fno-rtti -ffp-contract=off -pthread'.split()
# Les mêmes nombres que les platines du jeu (native/audio/platines.cpp), en images.
GLISSE = SR // 20        # un gain rejoint la feuille en un vingtième de seconde
AVANCE = SR * 3 // 100   # une boucle part trois centièmes avant l'heure : ses attaques restent entières
BORD = SR // 50          # une pièce s'ouvre ou se ferme en deux centièmes
DOUCEMENT = SR // 2      # en retard, elle s'ouvre d'autant plus doucement, jusqu'à une demi-seconde
TRANCHE = 1 << 20


def construire(vers: Path, compilateur: str = 'g++') -> Path:
    """L'essai du son, construit une fois."""
    natif = RACINE / 'native'
    subprocess.run([compilateur, *DRAPEAUX, *map(str, sorted((natif / 'audio').glob('*.cpp'))), str(natif / 'world/ronde.cpp'), '-o', str(vers)], check=True)
    return vers


def feuille(partie: Path, essai: Path) -> dict:
    """Ce que le chef a décidé, battement par battement."""
    fini = subprocess.run([str(essai), str(RACINE / 'design'), 'jouer', str(partie)], capture_output=True, text=True, check=True)
    return json.loads(fini.stdout)


def image(t: float) -> int:
    return int(np.floor(t * SR + 0.5))


def courbe(quand: list[int], gains: list[float]) -> tuple[list[int], list[float]]:
    """Un gain au fil des feuilles : à chaque nouvelle valeur, une rampe droite repart de là où il en est."""
    xs, ys = [quand[0]], [gains[0]]
    de = vers = gains[0]
    depuis = quand[0]
    for f, g in zip(quand[1:], gains[1:]):
        if g == vers:
            continue
        if f - depuis >= GLISSE:
            xs.append(depuis + GLISSE)
            ys.append(vers)
            de = vers
        else:
            de += (vers - de) * (f - depuis) / GLISSE
        xs.append(f)
        ys.append(de)
        vers, depuis = g, f
    return xs + [depuis + GLISSE], ys + [vers]


class Banc:
    """Les platines du jeu, refaites à part : la même promesse écrite deux fois, pour que l'une contrôle l'autre.

    Le jeu mélange bloc par bloc, en suivant la feuille. Ici la feuille est connue d'avance, et chaque voix se pose d'un trait.
    """

    def __init__(self, sons: Path | None = None):
        self.pieces = {p['id']: p for p in json.loads((RACINE / 'design/audio/musiques.json').read_text(encoding='utf-8'))['pieces']}
        self.fichiers = {f.stem: f for f in sorted(sons.rglob('*.flac')) + sorted(sons.rglob('*.wav'))} if sons else {}
        self.prendre = lru_cache(maxsize=24)(self._prendre)

    def _prendre(self, piece: str, couche: int) -> np.ndarray:
        nom = list(self.pieces[piece]['couches'].values())[couche]
        x, taux = sf.read(str(self.fichiers[nom]), always_2d=True, dtype='float32')
        assert taux == SR, nom
        return x

    def longueur(self, piece: str, couche: int) -> int:
        return len(self.prendre(piece, couche))

    def bande(self, piece: str, couche: int, k: np.ndarray) -> np.ndarray:
        """Les images `k` d'une couche ; passé sa fin, du silence."""
        x = self.prendre(piece, couche)
        y = np.zeros((len(k), 2), np.float32)
        y[k < len(x)] = x[k[k < len(x)]]
        return y

    def voix(self, f: dict) -> list[dict]:
        """Chaque voix de la partie : ce qu'elle joue, d'où à où, et ses gains."""
        n, quand = image(f['duree']), [image(b[0]) for b in f['feuille']]
        toutes: dict[int, dict] = {}
        for i, (_, platines, *_reste) in enumerate(f['feuille']):
            for v in platines:
                if v:
                    d = toutes.setdefault(v[1], {'piece': v[0], 'origine': image(v[2]), 'de': image(v[3]), 'i': i, 'fins': [], 'gains': []})
                    d['fins'].append(v[4])
                    d['gains'].append(v[5])
        gardees = []
        for d in toutes.values():
            i, j = d['i'], d['i'] + len(d['gains'])
            p = self.pieces[d['piece']]
            tourne = 'echantillons' in p
            debut = d['de'] - AVANCE * tourne
            a, ouvre = max(debut, quand[i]), BORD * tourne
            if quand[i] > debut:
                ouvre = min(max(BORD, quand[i] - debut), DOUCEMENT)
            b = 1 << 60
            for q, fin in zip(quand[i:j], d['fins']):
                if b - q > BORD:                      # une fois en train de se fermer, elle ne change plus d'avis
                    b = max(image(fin), q + BORD)
            if j < len(quand):                        # la feuille ne la nomme plus
                b = min(b, quand[j] + GLISSE) if quand[j] > a else a
            dernier = n if tourne else min(n, d['origine'] + max(self.longueur(d['piece'], c) for c in range(len(p['couches']))))
            if min(b, dernier) <= a:
                continue
            fins = [0.0] * len(d['gains'][0]) if j < len(quand) else d['gains'][-1]
            colonnes = list(zip(*d['gains'], fins))
            instants = quand[i:j] + [quand[j] if j < len(quand) else n]
            gardees.append({'piece': d['piece'], 'origine': d['origine'], 'a': a, 'b': b, 'n': min(b, dernier), 'ouvre': ouvre,
                            'tour': p.get('echantillons'), 'gains': {c: courbe(instants, g) for c, g in enumerate(colonnes) if max(g) > 0}})
        for piece, couche, _, t in {s[2]: s for b in f['feuille'] for s in b[2]}.values():
            a = image(t)
            b = min(n, a + self.longueur(piece, couche))
            if b > a:
                gardees.append({'piece': piece, 'origine': a, 'a': a, 'b': 1 << 60, 'n': b, 'ouvre': 0, 'tour': None, 'gains': {couche: ([a], [1.0])}})
        return gardees

    def melanger(self, f: dict) -> np.ndarray:
        sortie = np.zeros((image(f['duree']), 2), np.float64)
        for v in self.voix(f):
            for a in range(v['a'], v['n'], TRANCHE):
                t = np.arange(a, min(a + TRANCHE, v['n']))
                bords = np.minimum(1, (v['b'] - t) / BORD)
                if v['ouvre']:
                    bords = np.minimum(bords, (t - v['a']) / v['ouvre'])
                k = t - v['origine']
                if v['tour']:
                    k %= v['tour']
                for c, points in v['gains'].items():
                    e = np.interp(t, *points) * bords
                    if e.any():
                        sortie[a:a + len(t)] += self.bande(v['piece'], c, k) * e[:, None]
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
