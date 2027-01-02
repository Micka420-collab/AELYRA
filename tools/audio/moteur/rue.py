"""La rue en fête : tambour sur cadre, mains qui claquent, pieds sur les planches, et le quai où tout cela sonne.

Déclarés à part des instruments de l'orchestre : en ajouter un ici ne fait pas rejouer les partitions déjà rendues.
"""
from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
import os
from pathlib import Path

import numpy as np

from .base import SR, ajouter, db, filtre, filtrer, lire
from .espace import SALLES, Salle
from .instruments import CATALOGUE, MIT, _sf2_regions
from .synthese import CALCULES

# Dehors, sur des planches : le ciel ne renvoie rien, les façades répondent une fois, l'eau emporte le reste.
LIEUX = {'quai': Salle('quai', (30, 54, 19), (0.95, 1.05, 0.90, 0.45), 0.42, -6.0, 'quai', (0.17, -21.0, 3000))}
SALLES.update(LIEUX)


def _peau(motif: str, hz: float):
    """Une vraie peau frappée à la main. `hz` : la note qu'elle sonne, mesurée ; sans elle, le tambour jouerait faux dans la musique."""
    return [[replace(r, hauteur=69 + 12 * float(np.log2(hz / 440))) for r in couche] for couche in _sf2_regions(128, 0, tenu=False, motif=motif, accord=False)]


PEAUX = {
    # La paume au centre, puis les doigts au bord. Un vrai tambour sur cadre les remplacera quand il sera enregistré.
    'cadre_grave': (lambda: _peau('^Low Tumba', 260.0), dict(tenu=False, relache=0.5, brillance=1.0, licence=MIT, source='musescore', reserve=1)),
    'cadre_clair': (lambda: _peau('^Low Bongo', 593.0), dict(tenu=False, relache=0.12, brillance=1.0, licence=MIT, source='musescore', reserve=1)),
}
CATALOGUE.update(PEAUX)


def _sons() -> Path:
    return Path(os.environ.get('AELYRA_SONS', Path.home() / '.cache' / 'aelyra' / 'sons'))


@lru_cache(maxsize=None)
def _planches() -> tuple[np.ndarray, ...]:
    """De vrais pas sur du bois, et de vraies réceptions de saut : le poids et la planche."""
    import soundfile as sf
    sortie = []
    for p in sorted((_sons() / 'port').glob('S_Astra_Pas_Bois_*.wav')) + sorted((_sons() / 'port').glob('S_Astra_Reception_Bois_*.wav')):
        x, sr = sf.read(str(p), always_2d=True)
        x = x.mean(1)
        if sr != SR:
            x = lire(x[:, None], np.arange(int(len(x) * SR / sr)) * sr / SR, sr / SR)[:, 0]
        a = max(0, int(np.argmax(np.abs(x) > 0.25 * np.abs(x).max())) - int(0.004 * SR))
        x = x[a:a + int(0.45 * SR)].copy()
        x[-int(0.08 * SR):] *= np.linspace(1, 0, int(0.08 * SR)) ** 2
        sortie.append(x / np.abs(x).max())
    if not sortie:
        raise FileNotFoundError(f'aucun pas sur le bois dans {_sons() / "port"} (variable AELYRA_SONS)')
    return tuple(sortie)


@lru_cache(maxsize=None)
def _mains() -> np.ndarray:
    from .instruments import _sf2
    z = next(z for z in _sf2().prereglage(128, 0).zones if z.nom == 'Clap')
    x = np.asarray(_sf2().son(z), np.float64)
    x = lire(x[:, None], np.arange(int(len(x) * SR / z.frequence)) * z.frequence / SR, z.frequence / SR)[:, 0]
    return x / np.abs(x).max()


def _ensemble(prises, n: int, duree: float, ecart: float, rng: np.random.Generator, graves: float, hauteurs: tuple[float, float]) -> np.ndarray:
    """Plusieurs personnes font le même geste : chacune a son retard, sa taille, sa place."""
    y = np.zeros((int(duree * SR), 2))
    for k in range(n):
        x = prises[int(rng.integers(len(prises)))] if isinstance(prises, tuple) else prises
        v = 2 ** (rng.uniform(*hauteurs) / 12)
        x = lire(x[:, None], np.arange(int(len(x) / v)) * v, v)[:, 0]
        if graves:
            x = filtrer(x[:, None], filtre('cloche', 1800 * 2 ** rng.uniform(-0.5, 0.5), 0.8, rng.uniform(-4, 3)))[:, 0]
        pan = np.pi / 4 * (1 + 0.8 * rng.uniform(-1, 1))
        retard = abs(rng.normal(0, ecart)) if k else 0.0
        ajouter(y, x[:, None] * np.array([np.cos(pan), np.sin(pan)]) * float(db(rng.uniform(-7, 0))), int((0.02 + retard) * SR))
    return y


def mains(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, personnes: int = 9) -> np.ndarray:
    """Des mains qui claquent ensemble, à peu près ensemble."""
    return _ensemble(_mains(), personnes, 0.55, 0.011, rng, 1.0, (-5.0, 3.0))


def planches(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, personnes: int = 10) -> np.ndarray:
    """Des pieds qui frappent le quai."""
    x = _ensemble(_planches(), personnes, 0.8, 0.014, rng, 1.0, (-9.0, -2.0))
    return filtrer(x, filtre('cloche', 110, 0.8, 5.0), filtre('bas', 4200, 0.7))


FOULE = {'mains': (mains, {}, True, 18), 'planches': (planches, {}, True, 18)}
CALCULES.update(FOULE)
DE_LA_RUE = frozenset(PEAUX) | frozenset(FOULE)
