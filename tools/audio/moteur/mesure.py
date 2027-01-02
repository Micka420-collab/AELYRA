"""Mesures objectives : sonie (UIT-R BS.1770-5, EBU R 128), crête vraie, équilibre, boucles, clics.

Personne ici n'entend le résultat. Ces mesures disent ce qui est vérifiable, jamais si c'est beau.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import resample_poly, sosfilt, welch

from .base import SR, en_db


def ponderation_k(sr: float = SR) -> np.ndarray:
    """Les deux cellules de la pondération K, recalculées pour toute fréquence d'échantillonnage."""
    f0, g, q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    k = np.tan(np.pi * f0 / sr)
    vh, vb = 10 ** (g / 20), 10 ** (g / 20) ** 0.4996667741545416
    a0 = 1 + k / q + k * k
    un = [(vh + vb * k / q + k * k) / a0, 2 * (k * k - vh) / a0, (vh - vb * k / q + k * k) / a0,
          1, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0]
    f0, q = 38.13547087602444, 0.5003270373238773
    k = np.tan(np.pi * f0 / sr)
    a0 = 1 + k / q + k * k
    deux = [1, -2, 1, 1, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0]
    return np.array([un, deux])


def _puissances(x: np.ndarray, sr: float, bloc: float, pas: float) -> np.ndarray:
    """Puissance pondérée K de chaque bloc, voies additionnées."""
    x = np.atleast_2d(np.asarray(x, np.float64).T).T
    y = sosfilt(ponderation_k(sr), x, axis=0) ** 2
    n, p = int(round(bloc * sr)), int(round(pas * sr))
    if len(y) < n:
        return np.array([y.sum(1).mean()]) if len(y) else np.array([0.0])
    cumul = np.concatenate([[0.0], np.cumsum(y.sum(1))])
    debuts = np.arange(0, len(y) - n + 1, p)
    return (cumul[debuts + n] - cumul[debuts]) / n


def _lufs(puissance):
    return -0.691 + 10 * np.log10(np.maximum(puissance, 1e-20))


def sonie(x: np.ndarray, sr: float = SR) -> float:
    """Sonie intégrée, avec les deux seuils de la norme."""
    p = _puissances(x, sr, 0.4, 0.1)
    p = p[_lufs(p) > -70]
    if not len(p):
        return -np.inf
    p = p[_lufs(p) > _lufs(p.mean()) - 10]
    return float(_lufs(p.mean()))


def sonie_courte(x: np.ndarray, sr: float = SR, bloc: float = 3.0, pas: float = 0.1) -> np.ndarray:
    return _lufs(_puissances(x, sr, bloc, pas))


def etendue(x: np.ndarray, sr: float = SR) -> float:
    """Étendue de sonie (EBU Tech 3342) : écart entre les passages calmes et les passages forts."""
    s = sonie_courte(x, sr)
    s = s[s > -70]
    if len(s) < 2:
        return 0.0
    s = s[s > _lufs(np.mean(10 ** ((s + 0.691) / 10))) - 20]
    return float(np.percentile(s, 95) - np.percentile(s, 10))


def crete_vraie(x: np.ndarray) -> float:
    """Crête vraie en dBTP, sur-échantillonnée quatre fois."""
    x = np.atleast_2d(np.asarray(x, np.float64).T).T
    haut = 0.0
    pas = SR * 20
    for i in range(0, len(x), pas):
        bloc = x[max(0, i - 64):i + pas + 64]
        haut = max(haut, float(np.abs(resample_poly(bloc, 4, 1, axis=0, window=('kaiser', 8.0))).max(initial=0.0)))
    return float(en_db(max(haut, float(np.abs(x).max(initial=0.0)))))


def correlation(x: np.ndarray, sr: float = SR, bloc: float = 0.4) -> float:
    """Corrélation gauche-droite moyenne : 1 mono, 0 large, négative si une voie annule l'autre."""
    n = int(bloc * sr)
    m = len(x) // n
    if m == 0:
        return 1.0
    y = x[:m * n].reshape(m, n, 2)
    num, den = (y[..., 0] * y[..., 1]).sum(1), np.sqrt((y[..., 0] ** 2).sum(1) * (y[..., 1] ** 2).sum(1))
    actifs = den > den.max() * 1e-4
    return float((num[actifs] / np.maximum(den[actifs], 1e-20)).mean()) if actifs.any() else 1.0


def perte_mono(x: np.ndarray, sr: float = SR) -> float:
    """Écart de sonie, en LU, entre la stéréo et son écoute sur un seul haut-parleur."""
    m = x.mean(1)
    return sonie(np.stack([m, m], 1), sr) - sonie(x, sr)


BANDES = [31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]


def spectre_octaves(x: np.ndarray, sr: float = SR) -> dict[float, float]:
    """Niveau moyen par octave, en dB par rapport au total."""
    m = np.atleast_2d(np.asarray(x, np.float64).T).T
    f, p = welch(m, sr, nperseg=min(16384, len(m)), axis=0)
    p = p.sum(1)
    total = p[(f > 20) & (f < 20000)].sum()
    return {b: float(10 * np.log10(max(p[(f >= b / 2 ** 0.5) & (f < b * 2 ** 0.5)].sum() / total, 1e-12))) for b in BANDES}


def pente(x: np.ndarray, sr: float = SR, bas: float = 100, haut: float = 8000) -> float:
    """Pente du spectre moyen, en dB par octave et par hertz, entre deux fréquences."""
    m = np.atleast_2d(np.asarray(x, np.float64).T).T
    f, p = welch(m, sr, nperseg=min(16384, len(m)), axis=0)
    p = p.sum(1)
    centres = np.geomspace(bas, haut, 40)
    niveaux = [10 * np.log10(p[(f >= c / 2 ** (1 / 6)) & (f <= c * 2 ** (1 / 6))].mean() + 1e-20) for c in centres]
    return float(np.polyfit(np.log2(centres), niveaux, 1)[0])


def resonances(x: np.ndarray, sr: float = SR, seuil: float = 9.0) -> list[tuple[float, float]]:
    """Fréquences qui dépassent nettement leurs voisines sur la moyenne du morceau (sifflement, bourdon)."""
    m = np.atleast_2d(np.asarray(x, np.float64).T).T
    f, p = welch(m, sr, nperseg=min(32768, len(m)), axis=0)
    p = 10 * np.log10(p.sum(1) + 1e-20)
    centres = np.geomspace(150, 14000, 160)
    n = np.array([p[(f >= c * 2 ** (-1 / 24)) & (f <= c * 2 ** (1 / 24))].mean() for c in centres])
    noyau = np.hanning(41)
    lisse = np.convolve(np.pad(n, 20, mode='edge'), noyau / noyau.sum(), 'valid')
    return [(float(c), float(e)) for c, e in zip(centres, n - lisse) if e > seuil]


def clics(x: np.ndarray, sr: float = SR, seuil: float = 14.0) -> list[float]:
    """Instants où le signal saute d'un échantillon à l'autre bien plus que son voisinage."""
    m = np.atleast_2d(np.asarray(x, np.float64).T).T
    trouves = []
    for c in range(m.shape[1]):
        d = np.abs(np.diff(m[:, c], n=2))
        fen = int(0.004 * sr)
        cumul = np.concatenate([[0.0], np.cumsum(d)])
        k = np.arange(len(d))
        a, b = np.maximum(k - fen, 0), np.minimum(k + fen + 1, len(d))
        local = (cumul[b] - cumul[a] - d) / np.maximum(b - a - 1, 1)
        suspects = np.flatnonzero((d > seuil * local) & (d > 2e-3))
        trouves += [round(float(s) / sr, 4) for s in suspects]
    return sorted(set(trouves))


def tintements(x: np.ndarray, sr: float = SR, plancher: float = 950.0, plafond: float = 6500.0, seuil: float = 12.0) -> list[tuple[float, float]]:
    """Les « ting » : une attaque nette, une hauteur aiguë et pure qui s'éteint, sans note plus grave dessous.

    Rend des couples (seconde, fréquence). Un instrument tenu, un tambour, un froissement de feuilles ou l'harmonique
    d'une corde pincée n'en font pas partie. Sert à garder les ambiances libres des tintements que la direction a écartés.
    """
    from scipy.ndimage import median_filter
    m = np.asarray(x, np.float64).mean(1) if np.ndim(x) == 2 else np.asarray(x, np.float64)
    T, H = 4096, 512
    if len(m) < 8 * T:
        m = np.pad(m, (0, 8 * T - len(m)))
    fen, f = np.hanning(T), np.fft.rfftfreq(T, 1 / sr)
    haut = np.searchsorted(f, plafond)
    vues = np.lib.stride_tricks.sliding_window_view(m, T)[::H]
    L = np.concatenate([10 * np.log10(np.abs(np.fft.rfft(vues[i:i + 512] * fen, axis=1))[:, :haut] ** 2 + 1e-10) for i in range(0, len(vues), 512)])
    saillie = L - median_filter(L, size=(1, 41), mode='nearest')
    bas = np.searchsorted(f, plancher)
    niveau = np.percentile(L[:, bas:].max(1), 95)
    avant, tenu, apres = 7, 5, int(0.35 * sr / H)
    sortie: list[tuple[float, float]] = []
    for t in range(avant, len(L) - apres):
        k = bas + int(np.argmax(np.where(saillie[t, bas:] > 15, L[t, bas:], -200)))
        v = slice(max(0, k - 1), k + 2)
        if saillie[t, k] <= 15 or L[t, k] < niveau - 24 or L[t, k] < L[t - 1:t + 2, k].max() - 1e-9:
            continue
        monte, chute = L[t, k] - L[t - avant, v].max(), L[t, k] - L[t + apres, v].max()
        pur = min(float(saillie[t + i, v].max()) for i in range(tenu))      # la hauteur tient une cinquantaine de millisecondes
        if monte < seuil or chute < 6 or pur < 11:
            continue
        # Une note plus grave a-t-elle commencé au même instant ? Alors ce n'est que son harmonique.
        partiel = False
        for d in (2, 3, 4, 5, 6):
            j = int(round(k / d))
            w = slice(max(0, j - 1), j + 2)
            if f[j] > 55 and L[t, w].max() > L[t, k] - 10 and saillie[t, w].max() > 7 and L[t, w].max() - L[t - avant, w].max() > 5:
                partiel = True
        if not partiel and (not sortie or t * H / sr - sortie[-1][0] > 0.09):
            sortie.append((round(t * H / sr, 2), round(float(f[k]), 0)))
    return sortie


def raccord(x: np.ndarray, sr: float = SR) -> dict[str, float]:
    """Qualité d'une boucle : saut au point de retour et changement de niveau autour de ce point."""
    x = np.atleast_2d(np.asarray(x, np.float64).T).T
    autour = np.concatenate([x[-2048:], x[:2048]])
    d2 = np.abs(np.diff(autour, n=2, axis=0)).max(1)
    centre = d2[2044:2050].max()
    fond = np.percentile(np.concatenate([d2[:2040], d2[2054:]]), 99.5)
    n = int(0.4 * sr)
    fin, deb = np.sqrt((x[-n:] ** 2).mean()), np.sqrt((x[:n] ** 2).mean())
    return {'saut': float(centre / max(fond, 1e-9)), 'ecart_niveau_db': float(en_db(deb + 1e-9) - en_db(fin + 1e-9))}


def rapport(x: np.ndarray, sr: float = SR) -> dict:
    """Fiche de mesures d'un son fini."""
    s = sonie_courte(x, sr)
    s = s[s > -70]
    return {
        'duree_s': round(len(x) / sr, 3),
        'sonie_lufs': round(sonie(x, sr), 2),
        'etendue_lu': round(etendue(x, sr), 2),
        'sonie_courte_max': round(float(s.max()), 2) if len(s) else None,
        'crete_dbtp': round(crete_vraie(x), 2),
        'correlation': round(correlation(x, sr), 3) if x.ndim == 2 else 1.0,
        'perte_mono_lu': round(perte_mono(x, sr), 2) if x.ndim == 2 else 0.0,
        'pente_db_oct': round(pente(x, sr), 2),
        'octaves_db': {str(k): round(v, 1) for k, v in spectre_octaves(x, sr).items()},
        'resonances': [(round(f), round(e, 1)) for f, e in resonances(x, sr)],
        'clics': len(clics(x, sr)),
    }
