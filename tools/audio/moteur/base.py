"""Outils communs du moteur sonore : lecture à vitesse variable, filtres, enveloppes, hasard rejouable."""
from __future__ import annotations

import hashlib

import numpy as np
from scipy.signal import sosfilt

try:
    from numba import njit
except ImportError:  # le moteur reste exact sans numba, seulement plus lent
    def njit(*args, **_):
        return args[0] if args and callable(args[0]) else (lambda f: f)

SR = 48_000
LA = 440.0


def db(x):
    """Décibels vers facteur."""
    return 10.0 ** (np.asarray(x, dtype=np.float64) / 20.0)


def en_db(x, plancher=-160.0):
    x = np.maximum(np.abs(np.asarray(x, dtype=np.float64)), 10 ** (plancher / 20))
    return 20.0 * np.log10(x)


def frequence(hauteur):
    return LA * 2.0 ** ((np.asarray(hauteur, dtype=np.float64) - 69.0) / 12.0)


def hasard(*cles) -> np.random.Generator:
    """Tirages propres à une clé : le résultat ne dépend ni de l'ordre des rendus ni du nombre de processus."""
    graine = hashlib.sha256('\x1f'.join(map(str, cles)).encode()).digest()
    return np.random.default_rng(np.frombuffer(graine, np.uint32))


# -- Lecture à vitesse variable ---------------------------------------------------------------

_TABLES: dict[tuple[int, int], np.ndarray] = {}
PHASES = 512


def table_sinc(rapport: float, demi: int = 16) -> np.ndarray:
    """Filtre d'interpolation : sinus cardinal fenêtré, coupé plus bas quand on transpose vers l'aigu."""
    coupure = min(1.0, 1.0 / max(rapport, 1e-6)) * 0.96
    cle = (int(round(coupure * 200)), demi)
    if cle not in _TABLES:
        c = cle[0] / 200.0
        a = np.arange(PHASES + 1)[:, None] / PHASES
        t = np.arange(-demi + 1, demi + 1)[None, :] - a
        fenetre = np.kaiser(4096, 8.6)
        w = np.interp(t / demi, np.linspace(-1, 1, 4096), fenetre)
        h = c * np.sinc(c * t) * w
        _TABLES[cle] = (h / h.sum(1, keepdims=True)).astype(np.float64)
    return _TABLES[cle]


@njit(cache=True, fastmath=True, nogil=True)
def _lire(source, positions, table, phases, demi, sortie):
    n, voies = source.shape
    taille = 2 * demi
    h = np.empty(taille)
    for i in range(positions.shape[0]):
        p = positions[i]
        k = int(np.floor(p))
        u = (p - k) * phases
        a = int(u)
        w = u - a
        j0 = k - demi + 1
        if j0 + taille <= 0 or j0 >= n:
            continue
        for t in range(taille):
            h[t] = table[a, t] * (1.0 - w) + table[a + 1, t] * w
        t0 = max(0, -j0)
        t1 = min(taille, n - j0)
        if voies == 2:   # le cas courant, écrit à part pour que le processeur traite les deux voies ensemble
            g = 0.0
            d = 0.0
            for t in range(t0, t1):
                g += source[j0 + t, 0] * h[t]
                d += source[j0 + t, 1] * h[t]
            sortie[i, 0] = g
            sortie[i, 1] = d
            continue
        for c in range(voies):
            s = 0.0
            for t in range(t0, t1):
                s += source[j0 + t, c] * h[t]
            sortie[i, c] = s


def lire(source: np.ndarray, positions: np.ndarray, rapport: float) -> np.ndarray:
    """Lit `source` (n, voies) aux positions fractionnaires demandées, sans repliement audible."""
    if source.ndim == 1:
        source = source[:, None]
    demi = 16
    sortie = np.zeros((len(positions), source.shape[1]), np.float64)
    _lire(np.ascontiguousarray(source), np.asarray(positions, np.float64), table_sinc(rapport, demi), PHASES, demi, sortie)
    return sortie


def reechantillonner(x: np.ndarray, sr: float, vers: float = SR) -> np.ndarray:
    if sr == vers:
        return np.asarray(x, np.float64)
    r = sr / vers
    n = int(np.floor(len(x) / r))
    y = lire(x, np.arange(n) * r, r)
    return y[:, 0] if x.ndim == 1 else y


# -- Filtres ----------------------------------------------------------------------------------

def _sos(b0, b1, b2, a0, a1, a2):
    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]])


def filtre(genre: str, f: float, q: float = 0.7071, gain: float = 0.0, sr: float = SR) -> np.ndarray:
    """Cellule du second ordre (formules de Robert Bristow-Johnson)."""
    f = float(np.clip(f, 1.0, sr * 0.49))
    w = 2 * np.pi * f / sr
    c, s = np.cos(w), np.sin(w)
    al = s / (2 * q)
    A = 10 ** (gain / 40)
    if genre == 'bas':
        return _sos((1 - c) / 2, 1 - c, (1 - c) / 2, 1 + al, -2 * c, 1 - al)
    if genre == 'haut':
        return _sos((1 + c) / 2, -(1 + c), (1 + c) / 2, 1 + al, -2 * c, 1 - al)
    if genre == 'bande':
        return _sos(al, 0, -al, 1 + al, -2 * c, 1 - al)
    if genre == 'cloche':
        return _sos(1 + al * A, -2 * c, 1 - al * A, 1 + al / A, -2 * c, 1 - al / A)
    r = 2 * np.sqrt(A) * al
    if genre == 'plateau_bas':
        return _sos(A * ((A + 1) - (A - 1) * c + r), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - r),
                    (A + 1) + (A - 1) * c + r, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - r)
    if genre == 'plateau_haut':
        return _sos(A * ((A + 1) + (A - 1) * c + r), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - r),
                    (A + 1) - (A - 1) * c + r, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - r)
    raise ValueError(f'filtre inconnu : {genre}')


def filtrer(x: np.ndarray, *cellules: np.ndarray) -> np.ndarray:
    return sosfilt(np.vstack(cellules), x, axis=0)


@njit(cache=True, nogil=True)
def _passe_bas_variable(x, coupures, sr):
    """Passe-bas du premier ordre, appliqué deux fois, dont la coupure suit un tableau."""
    n, voies = x.shape
    y = np.empty_like(x)
    for c in range(voies):
        a1 = 0.0
        a2 = 0.0
        g = 0.0
        for i in range(n):
            if i % 32 == 0:   # la coupure bouge lentement : 1500 mises à jour par seconde suffisent
                g = 1.0 - np.exp(-2.0 * np.pi * coupures[i] / sr)
            a1 += g * (x[i, c] - a1)
            a2 += g * (a1 - a2)
            y[i, c] = a2
    return y


def passe_bas_variable(x: np.ndarray, coupures: np.ndarray, sr: float = SR) -> np.ndarray:
    plat = x.ndim == 1
    y = _passe_bas_variable(np.atleast_2d(x.T).T.astype(np.float64), np.minimum(coupures, sr * 0.45).astype(np.float64), float(sr))
    return y[:, 0] if plat else y


# -- Formes -----------------------------------------------------------------------------------

def fondu(n: int, puissance: float = 1.0) -> np.ndarray:
    """Montée en demi-cosinus de 0 à 1."""
    if n <= 0:
        return np.zeros(0)
    return (0.5 - 0.5 * np.cos(np.pi * (np.arange(n) + 0.5) / n)) ** puissance


def courbe(points, instants) -> np.ndarray:
    """Interpolation adoucie entre des points (instant, valeur) : pas de cassure de pente audible."""
    t = np.array([p[0] for p in points], np.float64)
    v = np.array([p[1] for p in points], np.float64)
    instants = np.asarray(instants, np.float64)
    if len(t) == 1:
        return np.full(instants.shape, v[0])
    k = np.clip(np.searchsorted(t, instants, side='right') - 1, 0, len(t) - 2)
    d = np.maximum(t[k + 1] - t[k], 1e-9)
    u = np.clip((instants - t[k]) / d, 0, 1)
    u = u * u * (3 - 2 * u)
    return v[k] * (1 - u) + v[k + 1] * u


@njit(cache=True, nogil=True)
def _spline(pts, n, pas, x0):
    y = np.empty(n)
    fin = len(pts) - 3
    for i in range(n):
        x = x0 + i * pas
        k = min(int(x), fin)
        u = x - k
        p0, p1, p2, p3 = pts[k - 1], pts[k], pts[k + 1], pts[k + 2]
        y[i] = 0.5 * (2 * p1 + u * ((p2 - p0) + u * ((2 * p0 - 5 * p1 + 4 * p2 - p3) + u * (3 * p1 - p0 - 3 * p2 + p3))))
    return y


def bruit_lent(n: int, periode_s: float, rng: np.random.Generator, sr: float = SR) -> np.ndarray:
    """Hasard lent, entre -1 et 1 environ : dérive d'un musicien, d'un vent, d'une respiration."""
    pas = 1.0 / (periode_s * sr)
    m = max(5, int(np.ceil(n * pas)) + 5)
    return _spline(rng.standard_normal(m) * 0.6, n, pas, 1 + rng.random() * 0.5)


def ajouter(piste: np.ndarray, x: np.ndarray, debut: int) -> None:
    """Additionne un son dans une piste, en rognant ce qui dépasse."""
    a, b = max(0, debut), min(len(piste), debut + len(x))
    if b > a:
        piste[a:b] += x[a - debut:b - debut]
