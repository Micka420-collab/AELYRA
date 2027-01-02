"""Le mixage : correction, compression, chaleur, limiteur à crête vraie."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d, uniform_filter1d
from scipy.signal import resample_poly, welch

from .base import SR, db, filtre, filtrer, njit
from .mesure import crete_vraie, etendue, sonie, sonie_courte


@njit(cache=True, nogil=True)
def _suiveur(niveau, att, rel):
    y = np.empty_like(niveau)
    e = 0.0
    for i in range(len(niveau)):
        g = att if niveau[i] > e else rel
        e += g * (niveau[i] - e)
        y[i] = e
    return y


def gain_compresseur(x: np.ndarray, seuil: float, taux: float, attaque: float = 0.02, relache: float = 0.25,
                     genou: float = 6.0, rattrapage: float = 0.0, coupe_detection: float = 90.0) -> np.ndarray:
    """Le gain d'un compresseur à deux voies liées, échantillon par échantillon. La détection ignore l'extrême grave : le souffle ne pompe pas."""
    d = filtrer(x, filtre('haut', coupe_detection))
    puissance = uniform_filter1d((d ** 2).max(1), int(0.005 * SR) | 1)
    niveau = 10 * np.log10(np.maximum(puissance, 1e-14))
    dep = niveau - seuil
    exces = np.where(dep <= -genou / 2, 0.0, np.where(dep >= genou / 2, dep, (dep + genou / 2) ** 2 / (2 * genou)))
    red = _suiveur(exces * (1 - 1 / taux), 1 - np.exp(-1 / (attaque * SR)), 1 - np.exp(-1 / (relache * SR)))
    return db(rattrapage - red)


def compresser(x: np.ndarray, seuil: float, taux: float, *a, **k) -> np.ndarray:
    return x * gain_compresseur(x, seuil, taux, *a, **k)[:, None]


def chaleur(x: np.ndarray, pousse: float) -> np.ndarray:
    """Légère saturation douce, sur-échantillonnée pour ne pas replier."""
    if pousse <= 0:
        return x
    g = float(db(pousse))
    y = resample_poly(x, 2, 1, axis=0)
    y = np.tanh(y * g) / g
    return resample_poly(y, 1, 2, axis=0)[:len(x)]


def gain_limiteur(x: np.ndarray, plafond: float = -1.0, avance: float = 0.004, relache: float = 0.12) -> np.ndarray:
    """Le gain d'un limiteur à anticipation, calculé sur la crête vraie : rien ne dépasse le plafond."""
    n = len(x)
    haut = np.abs(resample_poly(x, 4, 1, axis=0)).max(1)
    haut = haut[:4 * n].reshape(-1, 4).max(1) if len(haut) >= 4 * n else np.abs(x).max(1)
    c = float(db(plafond - 0.1))
    besoin = np.maximum(haut / c, 1.0)
    k = int(avance * SR) | 1
    tenu = maximum_filter1d(besoin, 2 * k + 1)
    red = np.log(tenu)
    a = np.exp(-1 / (relache * SR))
    lent = _relache(red, a)
    lisse = uniform_filter1d(uniform_filter1d(lent, k, mode='nearest'), k, mode='nearest')
    lisse = np.maximum(lisse, 0.0)
    g = np.exp(-lisse)
    return g * float(db(min(0.0, plafond - crete_vraie(x * g[:, None]))))


def limiter(x: np.ndarray, plafond: float = -1.0, *a, **k) -> np.ndarray:
    return x * gain_limiteur(x, plafond, *a, **k)[:, None]


@njit(cache=True, nogil=True)
def _relache(red, a):
    y = np.empty_like(red)
    e = 0.0
    for i in range(len(red)):
        e = red[i] if red[i] > e else e * a
        y[i] = e
    return y


# Équilibre visé par octave, relatif au total, pour une musique d'orchestre claire sans dureté.
EQUILIBRE = {63: -8.5, 125: -5.5, 250: -5.5, 500: -6.5, 1000: -8.5, 2000: -12.0, 4000: -16.5, 8000: -23.0, 16000: -34.0}


def cellules_spectre(x: np.ndarray, force: float = 0.6, borne: float = 4.0, cible: dict[int, float] | None = None) -> list[np.ndarray]:
    """Les filtres qui rapprochent l'équilibre général d'une courbe de référence, sans jamais dépasser `borne` dB."""
    cible = cible or EQUILIBRE
    f, p = welch(x.mean(1) if x.ndim == 2 else x, SR, nperseg=8192)
    niveaux = {c: 10 * np.log10(p[(f >= c / 2 ** 0.5) & (f < c * 2 ** 0.5)].sum() + 1e-20) for c in cible}
    m = 10 * np.log10(sum(10 ** (v / 10) for v in niveaux.values()))
    ecarts = {c: cible[c] - (niveaux[c] - m) for c in cible}
    milieu = float(np.mean([ecarts[c] for c in (250, 500, 1000)]))
    cellules = []
    for c, e in ecarts.items():
        g = float(np.clip(force * (e - milieu), -borne, borne))
        if abs(g) < 0.3:
            continue
        cellules.append(filtre('plateau_haut', c / 2 ** 0.5, 0.7, g) if c == max(cible) else filtre('cloche', c, 1.0, g))
    return cellules


def accorder_spectre(x: np.ndarray, force: float = 0.6, borne: float = 4.0, cible: dict[int, float] | None = None) -> np.ndarray:
    """Corrige doucement l'équilibre général vers la courbe de référence."""
    cellules = cellules_spectre(x, force, borne, cible)
    return filtrer(x, *cellules) if cellules else x


def filtrer_boucle(x: np.ndarray, *cellules: np.ndarray, elan: float = 2.0) -> np.ndarray:
    """Filtre une boucle comme si elle tournait depuis toujours : le raccord reste invisible."""
    if not cellules:
        return x
    n = min(int(elan * SR), len(x))
    return filtrer(np.concatenate([x[-n:], x]), *cellules)[n:]


def resserrer(x: np.ndarray, etendue_max: float) -> np.ndarray:
    """La main sur le fader : remonte lentement les passages faibles et retient les forts, sans toucher aux attaques."""
    for _ in range(3):
        actuelle = etendue(x)
        if actuelle <= etendue_max + 0.3:
            break
        s = sonie_courte(x, SR, 3.0, 0.1)
        milieu = sonie(x)
        utile = np.maximum(s, milieu - 30)
        g = -(1 - etendue_max / actuelle) * (utile - milieu)
        g = gaussian_filter1d(g, 12)
        instants = (np.arange(len(g)) * 0.1 + 1.5) * SR
        x = x * db(np.interp(np.arange(len(x)), instants, g))[:, None]
    return x


def finir(x: np.ndarray, cible: float = -16.0, plafond: float = -1.0, colle: bool = True, etendue_max: float | None = 12.0) -> np.ndarray:
    """Version d'écoute : équilibre général, étendue tenue, colle légère, sonie visée, crête vraie sous le plafond."""
    y = accorder_spectre(filtrer(x, filtre('haut', 24, 0.7)))
    if etendue_max:
        y = resserrer(y, etendue_max)
    for _ in range(3):
        y = y * float(db(cible - sonie(y)))
        if colle:
            y = compresser(y, -17.0, 1.5, 0.035, 0.30, 8.0)
            colle = False
        y = limiter(y, plafond)
        if abs(sonie(y) - cible) < 0.15:
            break
    return y
