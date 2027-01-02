"""Ce qui vit dans la pierre : l'eau qui tombe, la mousse qui pend, le ciel au bout des puits."""
from __future__ import annotations

import numpy as np

from .bruits import lisse, volume
from .formes import Maille, alea, normales, pose


LAMES = ((-0.11, 1.28, 0.30), (0.0, 1.0, 0.62), (0.17, 0.58, 1.0))      # avancée, largeur, vitesse : un film qui colle à la pierre, le corps de la chute, des paquets qui s'en détachent


def _ressauts(r, h):
    """Là où la paroi avance et casse l'eau : profondeurs sous la lèvre, et saillies."""
    n = 0 if h < 7 else 1 if h < 16 else 2 if h < 34 else 3
    return [(h * (k + r.uniform(0.30, 0.62)) / (n + 0.9), r.uniform(0.30, 0.62)) for k in range(n)]


def nappe(l, h, lance, r, d, avance=0.0, large=1.0, ressauts=(), graine=None):
    """Une nappe d'eau : elle glisse sur la lèvre, se jette, s'ouvre, rejaillit sur chaque ressaut et s'effiloche. Rend points, triangles, UV et couleurs."""
    n, k = (15, 9, 6, 4)[d], max(4, int(h / (0.55, 1.5, 2.6, 4.5)[d]) + 5)
    u = np.linspace(-0.5, 0.5, n)
    chute = np.linspace(0, 1, k - 2)[1:] ** 1.35 * h
    if d < 2 and len(ressauts):                             # des rangs serrés au pied de chaque ressaut : c'est là que l'eau change de chemin
        chute = np.unique(np.round(np.concatenate([chute, *[np.array([-0.12, 0.0, 0.14, 0.34, 0.62, 1.0]) + t for t, _ in ressauts]]), 3))
    s = np.concatenate([[-0.55, -0.22, 0.0], chute])        # avant zéro : sur la pierre
    k = len(s)
    X, S = np.meshgrid(u, s)
    X, S = X.ravel(), S.ravel()
    t = np.clip(S, 0, None)
    graine = float(r.uniform(0, 40)) if graine is None else graine
    b1 = volume(np.column_stack([X * l * 0.8 + graine, t * 0.16, 0 * X]), 1.0, 3, 5)
    b2 = volume(np.column_stack([X * l * 2.4, t * 0.33 + graine, 0 * X + 7]), 1.0, 2, 9)
    saut, blanc, etale = 0 * t, 0 * t, 0 * t
    for tr, sa in ressauts:
        e = t - tr - 0.25 * b2
        saut += sa * np.where(e > 0, (1 - np.exp(-e / 0.16)) * np.exp(-e / 2.6), 0) * (0.75 + 0.5 * b2)
        blanc = np.maximum(blanc, np.exp(-np.abs(e) / np.where(e > 0, 1.5, 0.10)))
        etale += 0.16 * lisse(e, 0, 1.2)
    ouvre = 1 + 0.30 * lisse(t, 0, 9) + 0.10 * b1 + etale
    x = X * l * large * ouvre + 0.10 * b1 * lisse(t, 0, 3)
    y = np.where(S < 0, -S, -lance * (1 - np.exp(-t / 1.1))) - avance * lisse(t, 0, 1.2) - (0.16 * b2 + 0.10 * b1) * lisse(t, 0.2, 5) - saut
    z = np.where(S < 0, 0.05 * np.cos(S * 2.8) + 0.02, -t + 0.05 * np.exp(-t * 6))
    p = np.column_stack([x, y, z])
    i = (np.arange(k - 1)[:, None] * n + np.arange(n - 1)).ravel()
    f = np.concatenate([np.stack([i, i + n, i + n + 1], 1), np.stack([i, i + n + 1, i + 1], 1)])
    bord = 1 - lisse(0.5 - np.abs(X) + 0.10 * b2 * lisse(t, 0, 2), 0.0, 0.16)
    fond = lisse(t, h * 0.86, h)
    c = np.column_stack([np.clip(0.18 + 0.50 * np.exp(-t / 0.5) + 0.30 * lisse(t, 1, 12) + 0.3 * b1 + 0.75 * blanc, 0, 1), np.clip(np.maximum(bord, fond), 0, 1), 0 * X, 0 * X])
    return p, f, np.column_stack([X * l, S]), c


def _jailli(m, r, l, h, lance, ressauts, d):
    """Ce que les ressauts jettent : des gouttes étirées sur leur lancée, et des bouffées d'embruns au bord flou (V de la couleur de sommet à part, B à 1)."""
    P, F, C, N, U, k = [], [], [], [], [], 0
    jets = [(tr, sa, 46) for tr, sa in ressauts] + [(0.12, 0.0, 10)]
    for tr, sa, nb in jets:
        for _ in range(nb // (1, 3)[d]):
            x0, v = r.normal(0, 0.34) * l, np.array([r.normal(0, 0.75), -abs(r.normal(0.9, 0.6)), r.uniform(0.2, 2.1)])
            e = r.uniform(0.02, 0.62)
            o = np.array([x0, -lance - sa * 0.5, -tr]) + v * e + np.array([0, 0, -4.9 * e * e])
            w = v + np.array([0, 0, -9.8 * e])
            w /= np.linalg.norm(w)
            lon, g = r.uniform(0.018, 0.075), r.uniform(0.0035, 0.0095)
            a = np.cross(w, (1.0, 0, 0.2)); a /= np.linalg.norm(a)
            b = np.cross(w, a)
            q = np.array([o - w * lon, o + a * g, o + b * g, o - a * g, o - b * g, o + w * lon * 0.55])
            P.append(q); C.append(np.tile((1.0, 0.0, 0, 0), (6, 1))); U.append(np.zeros((6, 2)) + r.uniform(0, 1, 2))
            n = q - o; N.append(n / np.linalg.norm(n, axis=1, keepdims=True))
            F.append(np.array([(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1), (5, 2, 1), (5, 3, 2), (5, 4, 3), (5, 1, 4)]) + k)
            k += 6
    if P:
        from .formes import accorde
        p, t, n = np.concatenate(P), np.concatenate(F), np.concatenate(N)
        m.ajoute(p, accorde(p, t, n), np.concatenate(U), "Cascade", n=n, c=np.concatenate(C))
    a, e = np.linspace(0, 2 * np.pi, (11, 7)[d]), np.linspace(0, np.pi, (7, 5)[d])
    for tr, sa in ressauts:                                 # les bouffées
        for j in range((7, 3)[d]):
            A_, E_ = np.meshgrid(a, e)
            n = np.column_stack([np.cos(A_.ravel()) * np.sin(E_.ravel()), np.sin(A_.ravel()) * np.sin(E_.ravel()), np.cos(E_.ravel())])
            g = np.array([r.uniform(0.30, 0.62), r.uniform(0.22, 0.42), r.uniform(0.24, 0.55)]) * (0.55 + 0.35 * l)
            o = np.array([r.uniform(-0.55, 0.55) * l, -lance - sa * r.uniform(0.5, 1.1), -tr - r.uniform(-0.15, 0.9)])
            na, ne = len(a), len(e)
            i = (np.arange(ne - 1)[:, None] * na + np.arange(na - 1)).ravel()
            t = np.concatenate([np.stack([i, i + na, i + na + 1], 1), np.stack([i, i + na + 1, i + 1], 1)])
            m.ajoute(o + n * g, t, np.column_stack([A_.ravel() / 6.28, E_.ravel() / 3.14]) + j, "Cascade", n=n, c=np.tile((1.0, 0.0, 1.0, r.uniform(0.5, 1.0)), (len(n), 1)))


def cascade(l=1.6, h=12.0, lance=0.55, v=0, d=0):
    """Chute d'eau turquoise. La lèvre est à l'origine, l'eau vient de +Y et tombe du côté -Y. Trois lames à trois vitesses (A de la couleur de sommet)."""
    m, r = Maille(), alea("cascade", l, h, v)
    ressauts, graine = _ressauts(r, h), float(r.uniform(0, 40))
    for avance, large, vite in LAMES if d < 2 else LAMES[1:2]:
        p, f, uv, c = nappe(l, h, lance, r, d, avance, large, ressauts, graine)
        n = normales(p, f)
        if n[:, 1].mean() > 0:
            f, n = f[:, ::-1], -n
        c[:, 3] = vite
        c[:, 0] = np.clip(c[:, 0] + (vite - 0.62) * 0.35, 0, 1)      # le film est sombre, les paquets sont blancs
        m.ajoute(p, f, uv + (r.uniform(0, 9), 0), "Cascade", n=n, c=c)
    if d < 2:
        _jailli(m, r, l, h, lance, ressauts, d)
    return m


def jour(rayon=3.0, d=0):
    """Le ciel au bout d'un puits : un disque qui regarde vers le bas. Sa couleur est celle de l'instance."""
    m = Maille()
    n = (32, 24, 16, 10)[d]
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    p = np.vstack([[0, 0, 0], np.column_stack([rayon * np.cos(a), rayon * np.sin(a), 0 * a])])
    j = np.arange(n)
    m.ajoute(p, np.stack([0 * j, 1 + (j + 1) % n, 1 + j], 1), p[:, :2] / (2 * rayon) + 0.5, "Jour", n=np.tile((0, 0, -1.0), (n + 1, 1)))
    return m


def mousse_pend(l=1.8, v=0, d=0):
    """Mousse d'ancre : des mèches qui pendent d'un rebord, longues au milieu, rares aux bouts. Accrochée le long de X, à l'origine."""
    m, r = Maille(), alea("mousse_pend", l, v)
    n = int(l * (26, 15, 8, 3)[d])
    P, F, U, C, N, k = [], [], [], [], [], 0
    touffes = r.uniform(-l / 2, l / 2, max(3, int(l * 2.4)))
    for i in range(n):
        x = float(np.clip(r.choice(touffes) + r.normal(0, 0.11), -l / 2, l / 2))
        long = float(np.clip(r.gamma(2.2, 0.17), 0.10, 1.35)) * (1 - 0.55 * (abs(x) / (l / 2)) ** 2)
        e = r.uniform(0.022, 0.050) * (1.0 if d < 2 else 1.7)
        j = (5, 4, 3, 2)[d]
        t = np.linspace(0, 1, j)
        cx = x + 0.05 * np.sin(t * r.uniform(1, 4) + r.uniform(0, 6)) * t
        cy = -0.03 - r.uniform(0, 0.09) - 0.035 * np.sin(t * 3 + r.uniform(0, 6)) * t
        cz = 0.05 - long * t
        a = r.uniform(-0.8, 0.8)
        w = e * (1 - t) ** 0.55 * (1 + 0.25 * np.sin(t * 13 + i)) + 0.004
        g = np.column_stack([cx - w * np.cos(a), cy - w * np.sin(a), cz])
        q = np.column_stack([cx + w * np.cos(a), cy + w * np.sin(a), cz])
        P += [g, q]
        s = np.arange(j - 1)
        F += [np.stack([k + s, k + s + 1, k + j + s + 1], 1), np.stack([k + s, k + j + s + 1, k + j + s], 1)]
        nn = np.array([np.sin(a), -np.cos(a), 0.25])
        N.append(np.tile(nn / np.linalg.norm(nn), (2 * j, 1)))
        uu = r.uniform(0, 1)
        U += [np.column_stack([np.full(j, uu), t * long]), np.column_stack([np.full(j, uu + 2 * e), t * long])]
        ton = r.uniform(0.3, 0.9)
        C.append(np.tile(np.column_stack([ton - 0.2 * t, 0.55 * (1 - t), 0 * t, 0 * t]), (2, 1)))
        k += 2 * j
    p, f, u, c, n = (np.concatenate(x) for x in (P, F, U, C, N))
    m.ajoute(p, _vers(p, f, n), u, "Mousse", n=n, c=c)
    coussin(m, r, (0, -0.02, 0.03), (l * 0.52, 0.13, 0.07), d)
    return m


def _vers(p, f, n):
    """Retourne les triangles qui tournent le dos à la normale voulue."""
    g = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    return np.where(((g * n[f[:, 0]]).sum(1) < 0)[:, None], f[:, ::-1], f)


def coussin(m, r, o, taille, d=0):
    """Un coussin de mousse, bosselé."""
    a, b = ((22, 7), (14, 5), (9, 3), (6, 2))[d]
    phi = np.linspace(0, 2 * np.pi, a, endpoint=False)
    th = np.linspace(0.06, np.pi / 2 + 0.25, b)
    A, B = np.meshgrid(phi, th)
    u = np.column_stack([np.sin(B.ravel()) * np.cos(A.ravel()), np.sin(B.ravel()) * np.sin(A.ravel()), np.cos(B.ravel())])
    q = u * taille
    g = float(r.uniform(0, 50))
    bosses = 1 + 0.42 * volume(q + g, 0.16, 2, 3) + 0.24 * volume(q + g, 0.055, 2, 4)
    p = np.vstack([[[0, 0, taille[2] * 1.05]], q * bosses[:, None]]) + o
    f = [(0, 1 + i, 1 + (i + 1) % a) for i in range(a)]
    f += [t for j in range(b - 1) for i in range(a) for t in ((1 + j * a + i, 1 + (j + 1) * a + i, 1 + (j + 1) * a + (i + 1) % a), (1 + j * a + i, 1 + (j + 1) * a + (i + 1) % a, 1 + j * a + (i + 1) % a))]
    n = normales(p, np.array(f))
    bas = np.concatenate([[0], np.repeat(np.linspace(0, 1, b), a)])
    m.ajoute(p, f, p[:, :2] / 0.5, "Mousse", n=n, c=np.column_stack([np.full(len(p), r.uniform(0.4, 0.8)), 0.75 * bas ** 3, 0.3 * (1 - bas), 0 * bas]))


def mousse_touffe(v=0, d=0):
    """Trois coussins de mousse au pied d'un mur ou sur une pierre, 80 cm de large."""
    m, r = Maille(), alea("mousse_touffe", v)
    for i in range(3 if d < 3 else 1):
        e = r.uniform(0.6, 1.0) * (1, 0.75, 0.5)[i]
        coussin(m, r, (r.uniform(-0.28, 0.28) * i, r.uniform(-0.12, 0.12) * i, -0.02), (0.30 * e, 0.22 * e, 0.105 * e), d)
    return m
