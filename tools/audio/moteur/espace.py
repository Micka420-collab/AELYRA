"""L'espace : une salle calculée par réflexions, où chaque pupitre a sa place devant deux micros."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.signal import oaconvolve, sosfilt

from .base import SR, db, filtre, hasard

SON = 343.0  # m/s


@dataclass(frozen=True)
class Salle:
    nom: str
    dimensions: tuple[float, float, float]      # largeur, profondeur, hauteur, en mètres
    rt60: tuple[float, float, float, float]     # durée de réverbération à 125, 500, 2000 et 8000 Hz
    reflexion: float = 0.80                     # part d'énergie gardée par paroi
    diffus: float = 0.0                         # niveau de la queue, en dB
    graine: str = 'salle'
    echo: tuple[float, float, float] | None = None   # retard, niveau en dB, coupure : paroi lointaine, vallée


SALLES = {
    # La salle de référence de l'orchestre : grande, claire, sans traîner sur les graves.
    'nef': Salle('nef', (26, 44, 17), (2.9, 2.6, 2.1, 1.1), 0.78, 0.0, 'nef'),
    # Petite salle de bois : tavernes, veillées, table du soir.
    'veillee': Salle('veillee', (9, 13, 4.5), (0.9, 0.95, 0.85, 0.5), 0.62, -3.0, 'veillee'),
    # L'intérieur d'un titan : immense, sombre, qui respire longtemps.
    'flanc': Salle('flanc', (60, 90, 34), (6.5, 5.2, 3.2, 1.0), 0.86, 1.0, 'flanc'),
    # Dehors : presque pas de salle, une paroi au loin.
    'vallee': Salle('vallee', (90, 140, 60), (1.6, 1.8, 1.3, 0.6), 0.35, -9.0, 'vallee', (0.41, -19.0, 2400)),
    # Pierre humide et galeries.
    'galerie': Salle('galerie', (7, 34, 6), (2.2, 2.6, 2.2, 1.0), 0.88, -1.0, 'galerie'),
}


@lru_cache(maxsize=None)
def queue(nom: str) -> np.ndarray:
    """Queue diffuse : bruit dont chaque bande s'éteint à sa propre vitesse, graves communs aux deux voies."""
    s = SALLES[nom]
    duree = max(s.rt60) * 1.15
    n = int(duree * SR)
    t = np.arange(n) / SR
    rng = hasard('queue', s.graine)
    commun, cotes = rng.standard_normal(n), rng.standard_normal((n, 2))
    bandes = [(None, 220, s.rt60[0], 0.85), (220, 1000, s.rt60[1], 0.25), (1000, 4000, s.rt60[2], 0.0), (4000, None, s.rt60[3], 0.0)]
    # Un auditeur reçoit les premières réflexions diffuses après le trajet moyen dans la salle.
    libre = 4 * np.prod(s.dimensions) / (2 * (s.dimensions[0] * s.dimensions[1] + s.dimensions[1] * s.dimensions[2]
                                              + s.dimensions[0] * s.dimensions[2])) / SON
    monte = 1 - np.exp(-t / (0.6 * libre))
    ir = np.zeros((n, 2))
    for bas, haut, rt, part in bandes:
        x = part ** 0.5 * commun[:, None] + (1 - part) ** 0.5 * cotes
        if bas:
            x = sosfilt(np.vstack([filtre('haut', bas), filtre('haut', bas)]), x, axis=0)
        if haut:
            x = sosfilt(np.vstack([filtre('bas', haut), filtre('bas', haut)]), x, axis=0)
        ir += x * np.exp(-6.9078 * t / rt)[:, None]
    ir *= monte[:, None]
    ir /= np.sqrt((ir ** 2).sum(0).mean())
    return ir * float(db(s.diffus))


@lru_cache(maxsize=None)
def precoces(nom: str, x: float, y: float) -> np.ndarray:
    """Son direct et premières réflexions pour une source à (x, y), captés par un couple de micros écartés de 60 cm."""
    s = SALLES[nom]
    L, P, H = s.dimensions
    # L'auditeur est au tiers de la salle ; y est la distance devant lui, x l'écart à droite.
    aud = np.array([L / 2, P * 0.32, 1.6])
    src = np.array([np.clip(L / 2 + x, 0.5, L - 0.5), np.clip(aud[1] + max(y, 1.0), 0.5, P - 0.5), 1.4])
    n = int(0.16 * SR)
    ordres = [np.zeros((n, 2)) for _ in range(5)]
    direct = np.linalg.norm(src - aud)
    for nx in range(-2, 3):
        for ny in range(-2, 3):
            for nz in range(-1, 2):
                for sx in (0, 1):
                    for sy in (0, 1):
                        for sz in (0, 1):
                            o = abs(2 * nx - sx) + abs(2 * ny - sy) + abs(2 * nz - sz)
                            if o > 4 or (nx, ny, nz, sx, sy, sz) == (0, 0, 0, 0, 0, 0) and o:
                                continue
                            img = np.array([(1 - 2 * sx) * src[0] + 2 * nx * L, (1 - 2 * sy) * src[1] + 2 * ny * P,
                                            (1 - 2 * sz) * src[2] + 2 * nz * H])
                            for c, cote in enumerate((-1, 1)):
                                micro = aud + np.array([0.30 * cote, 0, 0])
                                v = img - micro
                                d = np.linalg.norm(v)
                                # Micro cardioïde ouvert à 50 degrés de son côté.
                                axe = np.array([np.sin(np.radians(50)) * cote, np.cos(np.radians(50)), 0])
                                g = 0.5 + 0.5 * float(v @ axe) / d
                                r = (d - direct) / SON * SR + 48
                                k = int(r)
                                if k + 1 >= n:
                                    continue
                                a = g * (direct / d) * s.reflexion ** (o / 2)
                                f = r - k
                                ordres[o][k, c] += a * (1 - f)
                                ordres[o][k + 1, c] += a * f
    ir = ordres[0]
    for o in range(1, 5):  # chaque rebond mange un peu d'aigu
        z = ordres[o]
        for _ in range(o):
            z = sosfilt(filtre('plateau_haut', 5000, gain=-2.5), z, axis=0)
        ir = ir + z
    return ir


def placer(x: np.ndarray, salle: str, position: tuple[float, float], envoi: float = 0.0, sec: float = 0.0,
           largeur: float = 0.35) -> np.ndarray:
    """Pose un son stéréo dans la salle.

    `position` est (écart à droite, distance), en mètres. `envoi` règle la queue, `sec` ajoute du son proche,
    `largeur` garde une part de l'image stéréo d'origine.
    """
    s = SALLES[salle]
    m = x.mean(1).astype(np.float32)
    cote = 0.5 * (x[:, 0] - x[:, 1]) * largeur
    p = precoces(salle, float(position[0]), float(position[1])).astype(np.float32)
    q = queue(salle).astype(np.float32)
    n = len(x) + len(q)
    d = np.stack([oaconvolve(m, p[:, c]) for c in (0, 1)], 1)
    y = np.zeros((n, 2))
    y[:len(d)] += d
    y[48:48 + len(x), 0] += cote
    y[48:48 + len(x), 1] -= cote
    distance = float(np.hypot(*position))
    # Rapport du champ diffus au direct : il grandit avec la distance, le direct baisse.
    niveau = -15.0 + 20 * np.log10(max(distance, 2.0) / 8.0) + envoi
    r = np.stack([oaconvolve(m, q[:, c]) for c in (0, 1)], 1)
    y[:len(r)] += r * float(db(niveau)) * 1.0
    if sec:
        y[48:48 + len(x)] += x * float(sec)
    if distance > 14:  # l'air absorbe l'aigu des sources lointaines
        y = sosfilt(filtre('plateau_haut', 6000, gain=-0.12 * (distance - 14)), y, axis=0)
    if s.echo:
        retard, niv, coupe = s.echo
        k = int(retard * SR)
        e = sosfilt(filtre('bas', coupe), y[:-k] if k < len(y) else y * 0, axis=0) * float(db(niv))
        y[k:k + len(e)] += e
    return y
