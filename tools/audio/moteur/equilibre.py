"""L'oreille de remplacement : dit si chaque pupitre s'entend au milieu des autres, et propose les niveaux.

Personne n'écoute pendant le mixage. On mesure donc, bande par bande, de combien un pupitre dépasse ce qui le
masque, puis on règle les gains pour que chacun tienne son rôle. C'est un modèle, pas un jugement de goût.
"""
from __future__ import annotations

import numpy as np

from .base import SR, db
from .mesure import ponderation_k

TAILLE, PAS = 4096, 2048

# De combien, en dB, un pupitre doit dépasser le reste dans ses propres bandes, selon son rôle.
ROLES = {'chant': 3.0, 'reponse': -1.0, 'marche': -4.0, 'frappe': -1.0, 'basse': -1.0, 'nappe': -7.5, 'lueur': -9.0, 'coup': 6.0}


def _bandes() -> np.ndarray:
    """Matrice (bandes, raies) : bandes d'un tiers d'octave de 40 Hz à 14 kHz."""
    f = np.fft.rfftfreq(TAILLE, 1 / SR)
    centres = 40 * 2 ** (np.arange(26) / 3)
    m = np.zeros((len(centres), len(f)))
    for i, c in enumerate(centres):
        a, b = c * 2 ** (-1 / 6), c * 2 ** (1 / 6)
        poids = np.clip((np.minimum(f + SR / TAILLE / 2, b) - np.maximum(f - SR / TAILLE / 2, a)) / (SR / TAILLE), 0, 1)
        m[i] = poids
    return m


def _poids_k() -> np.ndarray:
    from scipy.signal import sosfreqz
    c = 40 * 2 ** (np.arange(26) / 3)
    _, h = sosfreqz(ponderation_k(), worN=2 * np.pi * c / SR)
    return np.abs(h) ** 2


def energies(x: np.ndarray) -> np.ndarray:
    """Énergie pondérée K par trame et par bande (trames, 26)."""
    fen = np.hanning(TAILLE).astype(np.float32)
    n = max(1, (len(x) - TAILLE) // PAS + 1)
    if len(x) < TAILLE:
        x = np.pad(x, ((0, TAILLE - len(x)), (0, 0)))
    M = (_bandes() * _poids_k()[:, None]).T.astype(np.float32)
    sortie = np.zeros((n, M.shape[1]))
    for a in range(0, n, 512):
        idx = np.arange(a, min(n, a + 512))
        for c in range(2):
            t = np.lib.stride_tricks.sliding_window_view(x[:, c], TAILLE)[idx * PAS]
            sortie[idx] += (np.abs(np.fft.rfft(t * fen, axis=1)) ** 2).astype(np.float32) @ M
    return sortie


def _etaler(e: np.ndarray) -> np.ndarray:
    """Un son fort masque aussi ses voisins, surtout vers l'aigu."""
    y = e.copy()
    for k, haut, bas in ((1, 10 ** -1.0, 10 ** -1.8), (2, 10 ** -1.9, 10 ** -3.4), (3, 10 ** -2.7, 10 ** -5.0)):
        y[:, k:] += e[:, :-k] * haut
        y[:, :-k] += e[:, k:] * bas
    return y


def _par_trame(en: dict[str, np.ndarray], gains: dict[str, float]) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
    """Dépassement de chaque pupitre à chaque trame (nan : il se tait, ou joue presque seul), et son poids."""
    E = {k: v * float(db(2 * gains.get(k, 0.0))) for k, v in en.items()}
    total = sum(E.values())
    seuil = 1e-9 * max(float(total.max()), 1e-12)
    a, w = {}, {}
    for k, e in E.items():
        force = e.sum(1)
        autres = np.maximum(total - e, 0)
        actif = (force > max(float(force.max()) * 10 ** -2.2, seuil)) & (autres.sum(1) > force * 10 ** -1.6)
        v = np.full(len(e), np.nan)
        if actif.any():
            r = 10 * np.log10(np.maximum(e[actif], seuil * 1e-3) / (_etaler(autres[actif]) + seuil))
            poids = e[actif] ** 0.6   # les bandes où il est fort comptent le plus
            v[actif] = (poids * np.clip(r, -40, 24)).sum(1) / np.maximum(poids.sum(1), 1e-30)
        a[k], w[k] = v, force ** 0.3
    return a, w


def audibilite(en: dict[str, np.ndarray], gains: dict[str, float] | None = None, zone: slice = slice(None)) -> dict[str, float]:
    """Pour chaque pupitre, dépassement moyen en dB au-dessus du reste, là où il a de la concurrence.

    Les passages où il joue presque seul ne comptent pas : rien ne l'y masque. `nan` : jamais de concurrence.
    """
    a, w = _par_trame({k: v[zone] for k, v in en.items()}, gains or {})
    return {k: float(np.average(v[~np.isnan(v)], weights=w[k][~np.isnan(v)])) if np.sum(~np.isnan(v)) >= 8 else float('nan')
            for k, v in a.items()}


def equilibrer(en: dict[str, np.ndarray], roles: dict[str, str | float], tours: int = 24, rappel: float = 0.12,
               borne: float = 10.0) -> dict[str, float]:
    """Cherche les gains qui donnent à chacun la place de son rôle.

    À chaque instant, seul compte l'écart entre pupitres qui jouent ensemble : l'écart commun est retiré trame par
    trame. Les instruments étant étalonnés (à nuance égale, ils sonnent aussi fort), un `rappel` vers zéro garde les
    intentions écrites dans la partition ; la mesure ne corrige que ce qui se masque.
    """
    gains = {k: 0.0 for k in en}
    noms = [k for k in roles if k in en]
    if not noms:
        return gains        # personne n'a de place à tenir : les niveaux restent ceux de la partition
    cible = {k: (ROLES[roles[k]] if isinstance(roles[k], str) else float(roles[k])) for k in noms}
    for t in range(tours):
        a, w = _par_trame(en, gains)
        manque = np.stack([cible[k] - a[k] for k in noms])
        present = ~np.isnan(manque)
        commun = np.where(present, manque, 0).sum(0) / np.maximum(present.sum(0), 1)
        pas = 0.6 if t < tours // 2 else 0.35
        for i, k in enumerate(noms):
            p = present[i]
            d = float(np.average(np.clip((manque[i] - commun)[p], -12, 12), weights=w[k][p])) if p.sum() >= 8 else 0.0
            gains[k] = float(np.clip(gains[k] + pas * (d - rappel * gains[k] * 2), -borne, borne))
    return {k: round(v, 2) for k, v in gains.items()}
