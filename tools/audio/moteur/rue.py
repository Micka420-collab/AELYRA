"""La rue en fête : un tambour sur cadre, des mains qui claquent, des pieds sur les planches, et le quai où tout cela sonne.

Déclarés à part des instruments de l'orchestre : en ajouter un ici ne fait pas rejouer les partitions déjà rendues.
"""
from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path

import numpy as np

from .base import SR, ajouter, db, filtre, filtrer, fondu, lire
from .espace import SALLES, Salle
from .synthese import CALCULES

# Dehors, sur des planches : le ciel ne renvoie rien, les façades répondent une fois, l'eau emporte le reste.
LIEUX = {'quai': Salle('quai', (30, 54, 19), (0.95, 1.05, 0.90, 0.45), 0.42, -6.0, 'quai', (0.17, -21.0, 3000))}
SALLES.update(LIEUX)

RUE = 'originaux/instruments-de-rue'      # la VCSL, prises entières, CC0


def _sons() -> Path:
    return Path(os.environ.get('AELYRA_SONS', Path.home() / '.cache' / 'aelyra' / 'sons'))


@lru_cache(maxsize=None)
def _prise(nom: str, duree: float = 2.5) -> np.ndarray:
    """Un coup, mono, à 48 kHz, coupé trois millièmes avant son attaque."""
    import soundfile as sf
    chemin = _sons() / nom
    if not chemin.exists():
        raise FileNotFoundError(f'{nom} : enregistrement absent (variable AELYRA_SONS)')
    x, sr = sf.read(str(chemin), always_2d=True)
    x = x.mean(1)
    if sr != SR:
        x = lire(x[:, None], np.arange(int(len(x) * SR / sr)) * sr / SR, sr / SR)[:, 0]
    a = max(0, int(np.argmax(np.abs(x) > 0.20 * np.abs(x).max())) - int(0.003 * SR))
    x = x[a:a + int(duree * SR)].copy()
    n = min(int(0.08 * SR), len(x) // 3)
    x[-n:] *= fondu(n)[::-1]
    n = int(0.002 * SR)
    x[:n] *= fondu(n)
    return x / np.abs(x).max()


def _vite(x: np.ndarray, v: float) -> np.ndarray:
    return lire(x[:, None], np.arange(int(len(x) / v)) * v, v)[:, 0]


# -- Le tambour sur cadre ------------------------------------------------------------------------------------------------------

def paume(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, corps: float = 0.0, peau: float = -3.0) -> np.ndarray:
    """Le pouce au centre. Un grand tambour donne le corps, accordé sur ré ; une peau plus petite, une octave plus haut, le fait entendre sur un téléphone."""
    k = int(rng.integers(1, 3))
    grand = _vite(_prise(f'{RUE}/tambour_cadre/HDrumL_Hit_v3_rr{k}_Sum.wav'), 73.42 / (86.3, 84.5)[k - 1])
    petit = _vite(_prise(f'{RUE}/darbouka/Darbuka_1_hit_vl{1 if nuance < 0.45 else 2}_rr{int(rng.integers(1, 3))}.wav'), 146.83 / 143.8)
    y = np.zeros(max(len(grand), len(petit)))
    y[:len(grand)] += grand * float(db(corps))
    y[:len(petit)] += petit * float(db(peau))
    ouvert = 900 * 2 ** (2.4 * nuance)           # doux, la peau ; fort, l'ongle et le bois
    y = filtrer(np.stack([y, y], 1), filtre('bas', min(ouvert, 9000), 0.7))
    return y


def doigts(hauteur: float, duree: float, nuance: float, rng: np.random.Generator) -> np.ndarray:
    """Les doigts au bord : clair quand ils frappent, sec et court quand ils ne font que passer."""
    if nuance < 0.30:
        x = _prise(f'{RUE}/darbouka/Darbuka_{int(rng.integers(3, 5))}_hit_vl{int(rng.integers(1, 3))}_rr{int(rng.integers(1, 3))}.wav', 0.5)
        v = 146.83 / 144.0
    else:
        x = _prise(f'{RUE}/darbouka/Darbuka_2_hit_vl{1 if nuance < 0.5 else 2}_rr{int(rng.integers(1, 3))}.wav', 0.6)
        v = 783.99 / 728.0
    x = _vite(x, v * 2 ** (rng.normal(0, 0.12) / 12))
    return filtrer(np.stack([x, x], 1), filtre('haut', 170, 0.7), filtre('bas', 2400 + 4400 * nuance, 0.7), filtre('bas', 7000, 0.7))


# -- La foule --------------------------------------------------------------------------------------------------------------------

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


def _ensemble(prises: tuple[np.ndarray, ...], n: int, duree: float, ecart: float, rng: np.random.Generator, hauteurs: tuple[float, float]) -> np.ndarray:
    """Plusieurs personnes font le même geste : chacune a son retard, sa taille, sa place."""
    y = np.zeros((int(duree * SR), 2))
    for k in range(n):
        x = _vite(prises[int(rng.integers(len(prises)))], 2 ** (rng.uniform(*hauteurs) / 12))
        x = filtrer(x[:, None], filtre('cloche', 1800 * 2 ** rng.uniform(-0.5, 0.5), 0.8, rng.uniform(-4, 3)))[:, 0]
        pan = np.pi / 4 * (1 + 0.8 * rng.uniform(-1, 1))
        retard = abs(rng.normal(0, ecart)) if k else 0.0
        ajouter(y, x[:, None] * np.array([np.cos(pan), np.sin(pan)]) * float(db(rng.uniform(-7, 0))), int((0.02 + retard) * SR))
    return y


def mains(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, groupes: int = 3, seuls: int = 3) -> np.ndarray:
    """Le quai qui frappe dans ses mains : de vrais groupes, et quelques paumes plus proches."""
    y = _ensemble(tuple(_prise(f'{RUE}/mains/Clap_rr{k}.wav', 0.4) for k in range(1, 7)), groupes, 0.55, 0.010, rng, (-4.0, 1.0))
    fort = 2 + int(nuance > 0.5)
    z = _ensemble(tuple(_prise(f'{RUE}/mains/SoloClap_vl{k}.wav', 0.3) for k in (fort, fort + 1)), seuls, 0.55, 0.014, rng, (-5.0, 2.0))
    return filtrer(y + 0.55 * z, filtre('haut', 260, 0.7), filtre('plateau_haut', 5200, 0.7, -4.0))


def planches(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, personnes: int = 10) -> np.ndarray:
    """Des pieds qui frappent le quai."""
    return filtrer(_ensemble(_planches(), personnes, 0.8, 0.014, rng, (-9.0, -2.0)), filtre('cloche', 110, 0.8, 5.0), filtre('bas', 4200, 0.7))


DE_LA_RUE = {'cadre_grave': (paume, {}, True, 16), 'cadre_clair': (doigts, {}, True, 16), 'mains': (mains, {}, True, 18), 'planches': (planches, {}, True, 18)}
CALCULES.update(DE_LA_RUE)
