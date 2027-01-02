"""Les marques du temps et des outils : coups de marteau, taloche, rayures, griffures, fissures. Tout est raccordable."""
from __future__ import annotations

import math

import numpy as np

from .socle import F, alea, lisse
from numba import njit, prange  # après le socle, qui fixe le nombre de fils


# ------------------------------------------------------------------------------------------------ cuvettes
@njit(parallel=True, fastmath=True, cache=True)
def _cuvettes(X, Y, PX, PY, A, B, TX, TY, CA, SA, ex, ey, rx, ry, k, out, dehors):
    fy, fx = PX.shape
    H, W = out.shape
    for j in prange(H):
        v = np.empty(25)
        for i in range(W):
            x, y = X[j, i] * fx, Y[j, i] * fy
            cx, cy = int(math.floor(x)), int(math.floor(y))
            mini, m = 1e9, 0
            for q in range(-2, 3):
                for p in range(-2, 3):
                    a, b = (cx + p) % fx, (cy + q) % fy
                    dx, dy = (x - cx - p - PX[b, a]) * ex, (y - cy - q - PY[b, a]) * ey
                    u, w = (dx * CA[b, a] + dy * SA[b, a]) / rx, (-dx * SA[b, a] + dy * CA[b, a]) / ry
                    v[m] = (u * u + w * w) * A[b, a] + B[b, a] + TX[b, a] * u + TY[b, a] * w
                    mini = min(mini, v[m])
                    m += 1
            s, g = 0.0, 0.0
            for m in range(25):
                e = math.exp(-k * (v[m] - mini))
                s += e
                g = max(g, e)
            out[j, i] = mini - math.log(s) / k
            dehors[j, i] = 1 - g / s                      # 0 au fond d'une cuvette, 0,5 et plus sur les arêtes


def cuvettes(t, maille, graine, adouci=12.0, gigue=0.95, inegal=0.30, pente=0.30, tourne=0.0, decale=0.0, x=None, y=None):
    """Coups qui se recoupent en arêtes douces : le minimum adouci de paraboloïdes, continu partout.
    `maille` en mètres, ou (x, y). `adouci` : plus grand, arêtes plus vives. `inegal` : écarts de profondeur.
    Rend (hauteur, d'environ 0 au fond à 1 sur les arêtes ; arêtes de 0 à 1)."""
    fx, fy = t._mailles(maille)
    if decale:
        fy += fy & 1
    ex, ey = t.m / fx, t.m / fy
    r = alea(graine, 61)
    g = lambda a, b: r.uniform(a, b, (fy, fx))
    jy = np.arange(fy)[:, None]
    PX, PY = 0.5 + gigue * g(-0.5, 0.5) + decale * ((jy & 1) - 0.5), 0.5 + gigue * g(-0.5, 0.5)
    an = g(-1, 1) * tourne
    h, a = t.vide(), t.vide()
    _cuvettes(t.x if x is None else x.astype(F), t.y if y is None else y.astype(F), PX.astype(float), PY.astype(float), g(1 - inegal, 1 + inegal), g(-0.5, 0.5) * inegal,
              g(-pente, pente), g(-pente, pente), np.cos(an), np.sin(an), ex, ey, 0.66 * ex, 0.66 * ey, float(adouci), h, a)
    h = h - F(np.percentile(h[::7, ::7], 1))
    return (h / F(np.percentile(h[::7, ::7], 99))).astype(F), a


# ------------------------------------------------------------------------------------------------ taloche
@njit(fastmath=True, cache=True)
def _taloche(n, px, x, y, an, lo, la, co, fond, tx, ty, garde, bourrelet, G, R, B, H, U, V, ID):
    """Des passes de taloche, l'une après l'autre : chacune écrase la précédente et laisse un filet d'un seul côté.
    G : bruit de garde (où l'outil touche), R : raies de l'outil, B : interruptions du bourrelet."""
    for k in range(len(x)):
        c, s = math.cos(an[k]), math.sin(an[k])
        e = (lo[k] + la[k] * 1.4) / px
        for j in range(int(y[k] / px - e), int(y[k] / px + e) + 1):
            jj = j % n
            for i in range(int(x[k] / px - e), int(x[k] / px + e) + 1):
                dx, dy = (i + 0.5) * px - x[k], (j + 0.5) * px - y[k]
                u, v = dx * c + dy * s, -dx * s + dy * c
                a = u / lo[k]
                if abs(a) >= 1.15:
                    continue
                v = v - co[k] * lo[k] * (a * a - 0.33)
                b = v / la[k]
                if abs(b) >= 1.3:
                    continue
                ii = i % n
                # Couverture : franche sur un bord, fondue sur l'autre et aux deux bouts.
                w = min(1.0, (1.10 - abs(a)) / 0.55) if abs(a) < 1.10 else 0.0
                w *= min(1.0, max(0.0, (1.0 - b) / 0.10)) * min(1.0, max(0.0, (b + 1.0) / 0.75))
                g = G[jj, ii] + 0.55
                w *= min(1.0, max(0.0, g * 1.6))
                if w <= 0 and not (1.0 <= b < 1.3):
                    continue
                w = w * w * (3 - 2 * w)
                pose = fond[k] + tx[k] * a + ty[k] * b
                H[jj, ii] += garde * w * (pose - H[jj, ii])
                f = (b - 1.02) / 0.075
                fin = max(0.0, 1 - a * a * 0.95)
                H[jj, ii] += bourrelet[k] * math.exp(-f * f) * fin * min(1.0, max(0.0, B[jj, ii] * 0.8 + 0.35))
                if w > 0.35:
                    U[jj, ii], V[jj, ii], ID[jj, ii] = u, v, k


def taloche(t, n, graine, longueur, largeur, creux=0.0008, filet=0.0007, champ=None, garde=0.8):
    """Rend (relief en mètres, u et v le long et en travers de la dernière passe, numéro de la passe)."""
    r = alea(graine, 62)
    x, y = r.uniform(0, t.m, n), r.uniform(0, t.m, n)
    an = r.normal(0, 0.45, n)
    if champ is not None:
        an = an + champ[(y / t.px).astype(int) % t.n, (x / t.px).astype(int) % t.n]
    an = an + math.pi * r.integers(0, 2, n)
    H, U, V, I = t.vide(0, np.float64), t.vide(), t.vide(), t.vide(-1, np.int32)
    _taloche(t.n, t.px, x, y, an, r.uniform(*longueur, n) / 2, r.uniform(*largeur, n) / 2, r.uniform(-0.30, 0.30, n), r.normal(0, creux, n), r.normal(0, creux * 0.7, n), r.normal(0, creux * 0.7, n),
             garde, r.uniform(0.15, 1.0, n) ** 1.5 * filet, t.bruit(largeur[1] * 1.2, 4, 0.55, graine + 1), t.bruit(0.02, 2, 0.5, graine + 2), t.bruit(largeur[1], 3, 0.6, graine + 3), H, U, V, I)
    return H.astype(F), U, V, I


# ------------------------------------------------------------------------------------------------ traits
def rayures(t, n, graine, longueur=(0.05, 0.4), largeur=0.0009, courbe=0.15, angle=None, ecart=0.4):
    """Fines éraflures en arc. `angle` : direction dominante. Rend un masque de 0 à 1."""
    r = alea(graine, 31)
    L = []
    for _ in range(n):
        x, y, a, l = r.uniform(0, t.m), r.uniform(0, t.m), r.uniform(0, 2 * math.pi) if angle is None else r.normal(angle, ecart), r.uniform(*longueur)
        s = np.linspace(-0.5, 0.5, 7)
        b = a + s * r.uniform(-courbe, courbe) * 4
        dx, dy = np.cos(b) * l / 6, np.sin(b) * l / 6
        L.append(np.stack([x + np.cumsum(dx), y + np.cumsum(dy)], 1))
    d, s, k, _ = t.traits(L, [largeur * np.array([0.3, 0.8, 1, 1, 1, 0.7, 0.2])] * n)
    f = np.append(r.uniform(0.25, 1.0, n), 0).astype(F)[k]
    return lisse(1.0, 0.1, d) * f


def eraflures(t, groupes, graine, longueur, largeur, brins=(2, 5), courbe=0.35, angle=None):
    """Des griffures par paquets presque parallèles. Rend (profil en creux 0 à 1, bourrelet)."""
    r = alea(graine, 51)
    L, R = [], []
    for _ in range(groupes):
        x, y, a = r.uniform(0, t.m), r.uniform(0, t.m), r.uniform(0, 2 * math.pi) if angle is None else r.normal(*angle)
        lo, la, c = r.uniform(*longueur), r.uniform(*largeur), r.uniform(-courbe, courbe)
        for b in range(int(r.integers(*brins))):
            m = 12
            u = np.linspace(-0.5, 0.5, m)
            f = lo * r.uniform(0.55, 1.0)
            an = a + c * u * 2 + r.normal(0, 0.03)
            ec = (b + r.uniform(-.2, .2)) * la * 5.5
            px, py = x - math.sin(a) * ec + np.cumsum(np.cos(an)) * f / m, y + math.cos(a) * ec + np.cumsum(np.sin(an)) * f / m
            L.append(np.stack([px, py], 1)), R.append(la * r.uniform(0.5, 1.0) * np.sin(np.linspace(0.05, math.pi - 0.05, m)) ** 0.6)
    d, s, k, c = t.traits(L, R, 2.2)
    return lisse(1.0, 0.0, d), lisse(2.2, 1.35, d) * lisse(0.8, 1.2, d)


def fissures(t, n, graine, longueur, largeur, angle=None, brise=0.45, branches=2, dans=None, portee=1.0, fuseau=False):
    """Fentes brisées qui bifurquent et s'affinent. `angle` : direction dominante. `dans` : (x, y) des départs, en mètres.
    `fuseau` : la branche maîtresse naît aussi fine qu'elle meurt. Rend un masque de 0 à 1 ; avec `portee` > 1, rend aussi la distance
    divisée par la demi-largeur."""
    r = alea(graine, 52)
    L, R = [], []
    for q in range(n):
        x0, y0 = (r.uniform(0, t.m), r.uniform(0, t.m)) if dans is None else dans[q]
        pile = [(x0, y0, r.uniform(0, 7) if angle is None else r.normal(angle, 0.35) + math.pi * r.integers(0, 2), r.uniform(*longueur), r.uniform(*largeur), 0)]
        while pile:
            x, y, a, lo, la, g = pile.pop()
            m = max(6, int(lo / t.px / 7))
            b = a + np.cumsum(r.normal(0, brise * math.sqrt(6 / m), m)) * 0.8 + r.normal(0, brise * 0.6, m)
            p = np.stack([x + np.concatenate([[0], np.cumsum(np.cos(b))]) * lo / m, y + np.concatenate([[0], np.cumsum(np.sin(b))]) * lo / m], 1)
            fil = np.linspace(1, 0.12, m + 1) ** 0.8
            if fuseau and g == 0:
                fil = fil * np.clip(np.linspace(0.12, 4.0, m + 1), 0, 1)
            L.append(p), R.append(la * fil)
            if g < branches:
                for _ in range(int(r.integers(0, 3))):
                    j = int(r.integers(1, m))
                    pile.append((p[j, 0], p[j, 1], b[j] + r.choice((-1, 1)) * r.uniform(0.4, 1.0), lo * r.uniform(0.25, 0.5), la * 0.6, g + 1))
    d, _, _, _ = t.traits(L, R, portee)
    m = lisse(1.0, 0.15, d)
    return (m, d) if portee > 1 else m
