"""Coupe d'un donjon entier : les murs s'arrêtent à hauteur d'homme, le toit est ôté, et la roche tient les pièces ensemble."""
from __future__ import annotations

import numpy as np

from .formes import Maille, boite, grille, plan, pose
from .kit import CASE, RIVE

HAUT = 2.6                                 # hauteur de coupe au-dessus du sol


def tranche(maille, haut):
    """Coupe net une maille par un plan horizontal : les triangles à cheval sont recoupés."""
    r = Maille()
    for p, n, uv, c, t, mat in maille.lots:
        z = p[:, 2]
        d = z[t] <= haut
        k = d.sum(1)
        P, N, U, C, T = [p], [n], [uv], [c], [t[k == 3]]
        base = len(p)
        for combien in (1, 2):
            q = t[k == combien]
            if not len(q):
                continue
            seul = d[k == combien] if combien == 1 else ~d[k == combien]
            i = seul.argmax(1)
            a, b, e = (q[np.arange(len(q)), (i + j) % 3] for j in range(3))
            f1, f2 = ((haut - z[a]) / (z[x] - z[a]) for x in (b, e))
            m = lambda v, x, f: v[a] + (v[x] - v[a]) * f[:, None]
            g = len(q)
            for v, S in ((p, P), (n, N), (uv, U), (c, C)):
                S += [m(v, b, f1), m(v, e, f2)]
            u, w = base + np.arange(g), base + g + np.arange(g)
            T.append(np.stack([a, u, w], 1) if combien == 1 else np.concatenate([np.stack([u, b, e], 1), np.stack([u, e, w], 1)]))
            base += 2 * g
        T = np.concatenate(T)
        if len(T):
            r.lots.append((np.concatenate(P), np.concatenate(N), np.concatenate(U), np.concatenate(C), T, mat))
    return r


def coupe_module(nom, maille, haut=HAUT):
    """Coupe adaptée au module : les rampes gardent leur pente, le puits garde sa profondeur."""
    if any(k in nom for k in ("paroi_basse", "eau_puits", "sol", "volee", "tournant", "rebord")):
        return maille
    return tranche(maille, haut + (1.6 if "rampe" in nom else 0.0) + (1.0 if "arene" in nom or "gardien" in nom else 0.0))


def roche(D, epais=0.62):
    """Le pourtour de roche de chaque case bâtie : ce qui reste quand on a coupé. Une boîte par bord libre."""
    from .formes import alea
    P, lots = D.plan, []
    vus = {}
    for l in P.liens:
        for m in l.marches:
            vus[m.case] = (min(m.z0, m.z1), f"c{l.id}", abs(m.z1 - m.z0) > 0.3 or m.chute)
    for p in P.pieces:
        if not p.ronde:
            for c in p.cases:
                vus[c] = (p.z, f"p{p.id}", False)
    m = Maille()
    for c, (z, lieu, rampe) in sorted(vus.items()):
        x, y, _ = P.centre(c)
        h = HAUT + (1.6 if rampe else 0)
        for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            if (c[0] + dx, c[1] + dy) in P.cases:
                continue
            n = np.array([dx, -dy], float)
            o = np.array([x, y]) + n * (RIVE + 0.18 + epais / 2)
            l = CASE + (2 * epais + 0.36 if abs(dx) else 0)
            t = (epais, l, h + 1.1) if abs(dx) else (l, epais, h + 1.1)
            boite(m, t, "Strate", o=(o[0], o[1], z + (h - 1.1) / 2), biseau=0.0, d=2, ton=0.35, creux=0.15)
    return m
