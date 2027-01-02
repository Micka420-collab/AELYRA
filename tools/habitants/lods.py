"""Quatre niveaux de détail par habitant : le même manteau, la même coiffure, de moins en moins de triangles.

Le premier se regarde à un mètre, le dernier au bout du quai. Les cheveux ne se simplifient pas comme un
tissu : on garde moins de mèches, plus larges, pour que la silhouette de la tête ne bouge pas.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .habitant import Habitant
from .maille import PLI, Morceau, _composantes, redresse, simplifie
from .squelette import NOMS, RANG, ramasse


@dataclass(frozen=True)
class Niveau:
    etoffe: float                 # erreur admise, en cm
    peau: float
    yeux: float
    meches: float                 # part des mèches gardées
    large: float                  # élargissement des mèches gardées
    cils: bool
    dents: bool
    expressions: bool
    ecran: float                  # hauteur à l'écran (part) au-dessous de laquelle le niveau sert


NIVEAUX = (
    Niveau(0.0, 0.0, 0.0, 1.00, 1.00, True, True, True, 1.0),
    Niveau(0.32, 0.12, 0.02, 0.42, 1.60, False, False, True, 0.45),
    Niveau(0.85, 0.32, 0.06, 0.24, 2.10, False, False, False, 0.20),
    Niveau(2.20, 0.90, 0.25, 0.10, 3.20, False, False, False, 0.085),
)

# au loin, doigts et os de torsion ne se voient plus : leurs points suivent l'os qui les porte
LOINTAIN = {}
for _n in NOMS:
    _r = _n.split("_")[0]
    if _r in ("thumb", "index", "middle", "ring", "pinky"):
        LOINTAIN[_n] = "hand_" + _n[-1]
    elif "twist" in _n:
        LOINTAIN[_n] = f"{_r}_{_n[-1]}"
    elif _r == "ball":
        LOINTAIN[_n] = "foot_" + _n[-1]


def _os_lointains(w: np.ndarray) -> np.ndarray:
    w = w.copy()
    for a, b in LOINTAIN.items():
        w[:, RANG[b]] += w[:, RANG[a]]
        w[:, RANG[a]] = 0
    return w


def _soude(m: Morceau, t) -> np.ndarray:
    """Triangles dont les sommets confondus (même place, même texture) ne font qu'un."""
    k = np.round(np.column_stack([m.v * 200, m.uv * 8192, m.n * 8]), 0).astype(np.int64)
    _, prem, inv = np.unique(k, axis=0, return_index=True, return_inverse=True)
    return prem[inv.reshape(-1)][t]


def _allege(m: Morceau, erreur: float, poids_n: float, repos=None) -> Morceau:
    """`repos` : articulations au repos ; donné, le morceau garde aussi sa forme une fois plié."""
    if erreur <= 0 or not len(m.t):
        return m
    a, p = np.column_stack([m.n, m.uv * 6.0]), [poids_n] * 5
    if repos is not None:
        a, p = np.column_stack([a, ramasse(repos, m.v, m.w)]), p + [PLI] * 3
    t = simplifie(m.v, a, np.array(p), _soude(m, m.t), erreur)
    return Morceau(m.v, m.n, m.uv, m.uv1, m.c, m.w, redresse(m.uv, m.v, t), m.forme).compact() if len(t) else m


def _bandes(m: Morceau, il, garde, rangs: int) -> np.ndarray:
    """Chaque bande de cheveux réduite à `rangs` rangs de deux points, du même côté que l'original."""
    i = np.flatnonzero(garde[il])
    g = np.round(m.uv1[i, 0] * 1024).astype(np.int64)          # de la racine à la pointe
    i = i[np.lexsort((i, g, il[i]))]
    g, c = np.round(m.uv1[i, 0] * 1024).astype(np.int64), il[i]
    neuf = np.r_[True, (c[1:] != c[:-1]) | (g[1:] != g[:-1])]
    deb = np.flatnonzero(neuf)
    fin = np.r_[deb[1:], len(i)] - 1
    a, b, carte = i[deb], i[fin], c[deb]                       # premier et dernier point de chaque rang
    u, d0, n = np.unique(carte, return_index=True, return_counts=True)
    t = []
    for d, k in zip(d0, n):
        if k < 2:
            continue
        r = d + np.unique(np.round(np.linspace(0, k - 1, min(rangs, k))).astype(int))
        p, q = r[:-1], r[1:]
        t.append(np.concatenate([np.column_stack([a[p], b[p], b[q]]), np.column_stack([a[p], b[q], a[q]])]))
    t = np.concatenate(t) if t else np.zeros((0, 3), int)
    f = m.v[t]
    e = np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0])
    return t[np.linalg.norm(e, axis=1) > 1e-6]


def _meches(m: Morceau, part: float, large: float, graine: int, erreur: float) -> Morceau:
    """Moins de mèches, plus larges. Tresses et chignons, eux, se simplifient comme un tissu."""
    if part >= 1:
        return m
    il = _composantes(len(m.v), m.t)
    nt = np.bincount(il[m.t[:, 0]], minlength=il.max() + 1)
    pleines = nt > 90
    ordre = np.random.default_rng(graine).permutation(il.max() + 1)
    bandes = np.flatnonzero(~pleines & (nt > 0))
    garde = np.zeros(il.max() + 1, bool)
    b = bandes[np.argsort(ordre[bandes])]
    garde[b[:int(np.ceil(part * len(b)))]] = True
    # largeur : chaque rang de la bande s'écarte de son milieu
    v = m.v.copy()
    i = np.flatnonzero(garde[il])
    cle = il[i].astype(np.int64) * 4096 + np.round(m.uv1[i, 0] * 1024).astype(np.int64)
    _, inv = np.unique(cle, return_inverse=True)
    n = np.bincount(inv)
    mil = np.column_stack([np.bincount(inv, v[i, k]) for k in range(3)]) / n[:, None]
    v[i] = mil[inv] + (v[i] - mil[inv]) * large
    t = m.t[garde[il[m.t[:, 0]]]] if part > 0.4 else _bandes(m, il, garde, 3 if part > 0.15 else 2)
    r = Morceau(v, m.n, m.uv, m.uv1, m.c, m.w, t, m.forme)
    p = m.t[pleines[il[m.t[:, 0]]]]
    if len(p):
        q = _allege(Morceau(m.v, m.n, m.uv, m.uv1, m.c, m.w, p, m.forme).compact(), erreur, 0.3)
        r = r.compact() + q if len(r.t) else q
    return r.compact() if len(r.t) else r


def niveau(h: Habitant, k: int) -> dict[str, Morceau]:
    """Les quatre matières de l'habitant au niveau k."""
    if k == 0:
        return h.morceaux
    z, r = NIVEAUX[k], {}
    graine = int.from_bytes(h.id.encode()[:4].ljust(4, b"x"), "little") % 99991
    for nom, m in h.morceaux.items():
        if nom == "etoffe":
            m = _allege(m, z.etoffe, 0.45 if k < 3 else 0.9, h.carrure.repos)
        elif nom == "peau":
            m = _allege(m, z.peau, 0.35, h.carrure.repos)
        elif nom == "yeux":
            dents = m.c[:, 2] > 0.5
            t = m.t if z.dents else m.t[~dents[m.t].any(1)]
            m = _allege(Morceau(m.v, m.n, m.uv, m.uv1, m.c, m.w, t, m.forme).compact(), z.yeux, 0.1)
        elif nom == "garnitures":                               # boucles, boutons et cordons restent au deuxième niveau ; les coutures, non
            t = m.t[(m.uv1[m.t, 0] > 0.5).all(1)] if k == 1 else m.t[:0]
            m = Morceau(m.v, m.n, m.uv, m.uv1, m.c, m.w, t, m.forme)
        else:
            cils = m.c[:, 2] < 0.5
            t = m.t if z.cils else m.t[~cils[m.t].any(1)]
            m = _meches(Morceau(m.v, m.n, m.uv, m.uv1, m.c, m.w, t, m.forme).compact(), z.meches, z.large, graine, z.etoffe * 0.5) if len(t) else Morceau(m.v, m.n, m.uv, m.uv1, m.c, m.w, t, m.forme)
        if not len(m.t):
            continue
        r[nom] = Morceau(m.v, m.n, m.uv, m.uv1, m.c, _os_lointains(m.w) if k >= 2 else m.w, m.t, m.forme if z.expressions else {})
    return r
