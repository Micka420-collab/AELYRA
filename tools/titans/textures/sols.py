"""Les sols vivants, vus de dessus : mousse, trèfles et brins ras ; terre battue."""
from __future__ import annotations

import math

import numpy as np

from .marques import rayures
from .socle import F, Toile, alea, fois, lisse, livrer, mele, norme, nuancer, pos, rampe
from numba import njit  # après le socle, qui fixe le nombre de fils


@njit(fastmath=True, cache=True)
def _brins(n, x, y, an, lo, la, co, z, monte, bombe, H, ID, T, C):
    """Des brins couchés, vus de dessus : position, angle, longueur, largeur, courbure (pixels, radians). Le plus haut gagne."""
    for k in range(len(x)):
        pas = int(lo[k] * 1.6) + 2
        px, py = x[k], y[k]
        for s in range(pas + 1):
            t = s / pas
            a = an[k] + co[k] * t
            c, d = math.cos(a), math.sin(a)
            px += c * lo[k] / pas
            py += d * lo[k] / pas
            w = la[k] * (1 - t) ** 0.55 * (0.55 + 0.45 * min(1.0, t * 5))
            v = z[k] + monte[k] * math.sin(min(1.0, t * 1.15) * 2.0)
            m = int(w * 2) + 1
            for q in range(-m, m + 1):
                e = q * 0.5
                if abs(e) > w + 0.25:
                    continue
                i, j = int(math.floor(px - d * e)) % n, int(math.floor(py + c * e)) % n
                r = e / (w + 0.3)
                f = v - bombe * r * r
                if f > H[j, i]:
                    H[j, i], ID[j, i], T[j, i], C[j, i] = f, k, t, r


@njit(fastmath=True, cache=True)
def _trefles(n, x, y, an, R, z, px, H, ID, U, V):
    """Trois folioles en coeur. U : du centre vers le bout, V : en travers, de -1 à 1."""
    for k in range(len(x)):
        e = R[k] * 2.1
        for j in range(int(y[k] - e), int(y[k] + e) + 1):
            for i in range(int(x[k] - e), int(x[k] + e) + 1):
                dx, dy = i + 0.5 - x[k], j + 0.5 - y[k]
                q = math.sqrt(dx * dx + dy * dy)
                if q > e:
                    continue
                a = math.atan2(dy, dx) - an[k]
                f = a / (2 * math.pi / 3)
                b = (f - math.floor(f + 0.5)) * 2 * math.pi / 3
                u, v = q * math.cos(b) / R[k], q * math.sin(b) / R[k]
                lu = u - 1.02
                phi = math.atan2(v, lu)
                bord = 0.93 * (1 - 0.30 * math.exp(-phi * phi / 0.10))
                d = math.sqrt(lu * lu + v * v) / bord
                if d >= 1:
                    continue
                h = z[k] + px * R[k] * (0.16 * u + 0.30 * abs(v) - 0.25 * d ** 4)
                jj, ii = j % n, i % n
                if h > H[jj, ii]:
                    H[jj, ii], ID[jj, ii], U[jj, ii], V[jj, ii] = h, k, u / 2, v


def lire(a, x, y):
    """Valeur d'une image aux points (x, y) en pixels."""
    n = a.shape[0]
    return a[np.floor(y).astype(int) % n, np.floor(x).astype(int) % n]


def touffes(t, H0, ou, vent, r, nombre):
    """L'herbe pousse en touffes : les brins partent du pied et s'ouvrent, poussés par le vent. Dessinés deux fois trop grands
    puis réduits, pour des bords doux. Rend (couleur, couverture, hauteur)."""
    n2, e = 2 * t.n, t.n / 1024                                                    # e : pixels de l'image double, pour deux pixels de 2048
    px, py = r.uniform(0, t.m, nombre), r.uniform(0, t.m, nombre)
    ok = r.random(nombre) < lire(ou, px / t.px, py / t.px)
    px, py = px[ok], py[ok]
    nt = len(px)
    q = np.repeat(np.arange(nt), r.integers(12, 34, nt))
    k = len(q)
    taille = r.uniform(0.6, 1.15, nt)[q]
    a0 = r.uniform(0, 2 * math.pi, k)
    w, pli = (lire(vent, px / t.px, py / t.px) + r.normal(0, 0.5, nt))[q], r.uniform(0.2, 1.3, nt)[q]
    an = np.arctan2(np.sin(a0) + pli * np.sin(w), np.cos(a0) + pli * np.cos(w))
    ecart = r.uniform(0, 0.012, k)
    x, y = (px[q] + ecart * np.cos(a0)) / t.px * 2, (py[q] + ecart * np.sin(a0)) / t.px * 2
    H = np.repeat(np.repeat(H0, 2, 0), 2, 1).astype(F)
    ID, T, C = np.full((n2, n2), -1, np.int32), np.zeros((n2, n2), F), np.zeros((n2, n2), F)
    base = H.copy()
    _brins(n2, x, y, an, r.uniform(9, 30, k) * taille * e, r.uniform(0.52, 1.05, k) * e, r.normal(0, 0.45, k), lire(H0, x / 2, y / 2) + r.uniform(0.0002, 0.0018, k),
           r.uniform(0.0008, 0.0032, k) * taille, 0.0004, H, ID, T, C)
    ton = np.append(r.uniform(-0.42, 0.42, k) + r.normal(0, 0.18, nt)[q], 0).astype(F)
    sec = np.append(((r.random(k) < 0.07) + 0.8 * (r.random(nt) < 0.05)[q]).clip(0, 1), 0).astype(F)
    bleu = np.append(r.uniform(0, 1, nt)[q], 0).astype(F)
    col, vu, h = np.empty((t.n, t.n, 3), F), np.empty((t.n, t.n), F), np.empty((t.n, t.n), F)
    moy = lambda a: a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, -1).mean((1, 3))
    for b in range(0, n2, n2 // 8):                                                # par bandes : l'image double est lourde
        z = slice(b, b + n2 // 8)
        i = ID[z]
        m = ((i >= 0) & (H[z] > base[z] + 1e-6)).astype(F)
        c = rampe(1.05 * T[z] + ton[i] - 0.16 * C[z] * C[z], (-0.4, "#3A4D1E"), (0.25, "#5F7A35"), (0.8, "#8AA24E"), (1.4, "#C0C67C"))
        c = mele(c, rampe(0.8 * T[z] + ton[i], (-0.3, "#6E6038"), (1.2, "#D2C28A")), 0.80 * sec[i])
        c = nuancer(c, "#6FA06A", 0.40 * bleu[i])
        o = slice(b // 2, b // 2 + n2 // 16)
        col[o], vu[o], h[o] = moy(c * m[..., None]), moy(m)[..., 0], moy(H[z])[..., 0]
    return col, vu, h


def herbe(n=None):
    """Vue de dessus : des coussins de mousse, des touffes de brins ras couchés par le vent, des nappes de trèfle."""
    t = Toile("herbe", n)
    e = t.n / 2048
    r = alea(910)
    # Coussins de mousse, au poil fin et serré.
    x, y = t.deforme(0.5, 0.03, 1)
    w, w2 = t.worley(0.30, 2, 0.95, x=x, y=y), t.worley(0.085, 3, 0.95, x=x, y=y)
    c1 = np.sqrt(np.clip(1 - (w.f1 / 0.27) ** 2, 0, 1)) * w.tirage(4, 0.5, 1.0)
    c2 = np.sqrt(np.clip(1 - (w2.f1 / 0.075) ** 2, 0, 1)) * w2.tirage(5, 0.6, 1.0)
    gros = t.bruit(1.7, 4, 0.5, 6)
    poil, poil2 = t.grain(7, 2.2, 14.0, 0.8), t.grain(17, 6.0, 30.0, 1.0)
    H0 = (0.020 * c1 + 0.0085 * c2 + 0.010 * gros + 0.0006 * poil + 0.0016 * poil2).astype(F)
    herbeux = lisse(-0.65, 0.55, t.bruit(1.3, 5, 0.5, 8))
    trefle = lisse(0.55, 1.05, t.bruit(1.05, 5, 0.5, 9))
    vent = 1.3 * t.bruit(1.6, 3, 0.5, 10)
    brin, vu, h = touffes(t, H0, (0.05 + 0.95 * herbeux) * (1 - 0.75 * trefle), vent, r, 17000)
    HT, IT, U, V = h.copy(), t.vide(-1, np.int32), t.vide(), t.vide()
    kt = 21000
    tx, ty = r.uniform(0, t.n, kt), r.uniform(0, t.n, kt)
    garde = r.random(kt) < 0.010 + 0.990 * lire(trefle, tx, ty)
    tx, ty = tx[garde], ty[garde]
    kt = len(tx)
    _trefles(t.n, tx, ty, r.uniform(0, 7, kt), r.uniform(3.4, 6.2, kt) * e, lire(H0, tx, ty) + r.uniform(0.003, 0.009, kt), t.px * 0.6, HT, IT, U, V)
    h = np.maximum(h, HT)
    # Couleurs.
    hue = t.bruit(0.8, 4, 0.55, 11)
    base = 0.8 * (c1 - 0.5) + 0.7 * (c2 - 0.5) + 0.20 * poil + 0.24 * poil2 + 0.25 * gros
    col = rampe(base, (-1.6, "#2F3B18"), (-0.5, "#4F6128"), (0.3, "#6E8238"), (1.0, "#8EA04A"), (1.8, "#B0BC66"))
    col = nuancer(col, "#D0A73C", 0.42 * lisse(0.0, 2.0, hue))
    col = mele(col, "#A9B863", 0.45 * pos(poil - 1.1) * (0.4 + 0.6 * c2))          # les pointes de la mousse accrochent le jour
    col = col * (1 - vu[..., None]) + brin
    pt = lambda lo, hi, g: np.append(alea(911, g).uniform(lo, hi, kt), 0).astype(F)[IT]
    chevron = lisse(0.075, 0.02, np.abs(U - 0.52 - 0.22 * np.abs(V)))
    f = rampe(0.55 * U + 0.35 * np.abs(V) + pt(-0.35, 0.35, 1), (-0.3, "#35521F"), (0.3, "#56782F"), (0.8, "#7E9C48"), (1.2, "#A5BC6A"))
    f = mele(f, "#BFD096", 0.50 * chevron)
    f = fois(f, 1 - 0.30 * lisse(0.10, 0.0, np.abs(V)))
    col = mele(col, f, IT >= 0)
    # Quelques fleurs blanches, trois ou quatre par mètre carré de trèfle.
    m = 150
    fx, fy = r.uniform(0, t.m, 900), r.uniform(0, t.m, 900)
    ok = lire(trefle + 0.6 * herbeux, fx / t.px, fy / t.px) > 0.75
    fx, fy = fx[ok][:m], fy[ok][:m]
    i, a, b, _ = t.semis(fx, fy, r.uniform(0.010, 0.017, len(fx)))
    q = np.sqrt(a * a + b * b)
    fl = (i >= 0) * lisse(1.0, 0.8, q + 0.16 * np.sin(np.arctan2(b, a) * 9))
    col = mele(col, rampe(q, (0, "#E2D58C"), (0.35, "#EFEBDD"), (1, "#D9D2C6")), fl)
    h = h + fl * (0.007 + 0.003 * (1 - q))
    occ = t.creux(h, (0.006, 0.020, 0.09), 1.1)
    col = fois(col, 1 + 0.07 * t.bruit(1.5, 4, 0.5, 12))
    rug = 0.93 - 0.10 * (IT >= 0) - 0.05 * vu + 0.012 * poil2
    return livrer(t, col, h, rug, occ=occ, salir=0.60)


def terre(n=None):
    t = Toile("terre", n)
    r = alea(920)
    gros, moy, fin = t.bruit(1.6, 4, 0.5, 1), t.bruit(0.26, 5, 0.55, 2), norme(t.grain(3, 2.2, 12.0, 0.8) + 1.2 * t.grain(33, 6.0, 36.0, 1.0))
    tasse = lisse(-0.7, 0.9, t.bruit(1.2, 4, 0.5, 4))                                # battue, lisse ; ailleurs, grumeleuse
    x, y = t.deforme(0.10, 0.012, 5, 4)
    mottes = t.worley(0.060, 6, 0.98, x=x, y=y)
    m = lisse(0.0, 0.020, mottes.bord) * mottes.tirage(7, 0.2, 1.0)
    sol = 0.0105 * gros + 0.0034 * moy * (1.1 - 0.7 * tasse) + 0.0050 * m * (1 - tasse) + 0.00055 * fin * (1.3 - 0.8 * tasse)
    x2, y2 = t.deforme(0.22, 0.03, 8, 4)
    w = t.worley(0.30, 9, 0.95, x=x2, y=y2)
    sec = lisse(0.55, 1.2, t.bruit(1.3, 3, 0.5, 10)) * tasse
    fente = lisse(0.0075, 0.0005, w.bord + 0.0015 * fin) * sec
    sol = sol - 0.0060 * fente + 0.0016 * lisse(0.0, 0.05, w.bord) * sec
    # Cailloux : trois tailles, à demi enfoncés.
    h, idx, dome = sol.copy(), t.vide(-1, np.int32), t.vide()
    base = 0
    teintes, ton = [], []
    for g, (k, lo, hi) in enumerate(((5200, 0.0035, 0.0085), (900, 0.008, 0.018), (110, 0.018, 0.042))):
        px, py = r.uniform(0, t.m, k), r.uniform(0, t.m, k)
        ok = r.random(k) < 0.25 + 0.75 * lire(1 - 0.8 * tasse, px / t.px, py / t.px)
        px, py = px[ok], py[ok]
        k = len(px)
        ray = r.uniform(lo, hi, k)
        sx, sy = px, py
        i, a, b, z = t.semis(sx, sy, ray, ray * r.uniform(0.62, 0.95, k), r.uniform(0, math.pi, k), z=lire(sol, px / t.px, py / t.px) - ray * r.uniform(0.25, 0.60, k), h=ray * r.uniform(0.75, 1.05, k))
        facette = 0.10 * np.append(ray, 0).astype(F)[i] * t.bruit(max(0.012, hi * 0.9), 2, 0.5, 60 + g)
        z = z + facette
        pris = (i >= 0) & (z > h)
        h = np.where(pris, z, h)
        idx = np.where(pris, i + base, idx)
        dome = np.where(pris, np.sqrt(np.clip(1 - a * a - b * b, 0, 1)), dome)
        base += k
    # Racines : elles affleurent, plongent et reparaissent.
    L, R = [], []
    for _ in range(9):
        x0, y0, an = r.uniform(0, t.m), r.uniform(0, t.m), r.uniform(0, 7)
        lo, ray = r.uniform(1.2, 2.6), r.uniform(0.010, 0.021)
        for br in range(int(r.integers(1, 4))):
            m2 = 26
            b = an + np.cumsum(r.normal(0, 0.16, m2)) + (0 if br == 0 else r.choice((-1, 1)) * 0.7)
            p = np.stack([x0 + np.cumsum(np.cos(b)) * lo / m2, y0 + np.cumsum(np.sin(b)) * lo / m2], 1)
            L.append(p), R.append(ray * np.linspace(1, 0.18, m2))
            j = int(r.integers(5, 16))
            x0, y0, an, lo, ray = p[j, 0], p[j, 1], b[j], lo * 0.55, ray * 0.62
    d, s, k, c = t.traits(L, R)
    rr = np.append([q[0] for q in R], 0).astype(F)[k]
    plonge = 0.75 * lisse(-0.5, 1.3, t.bruit(0.45, 3, 0.5, 11))
    fil = t.bruit((0.006, 0.006), 2, 0.5, 12)
    rac = t.flou(sol, 0.03) + rr * (1.15 * np.sqrt(np.clip(1 - d * d, 0, 1)) - 0.45 - plonge) + 0.0007 * np.sin(c * 9 + s * 14) * (d < 1)
    rm = lisse(0.0, 0.0018, rac - h) * (k >= 0)
    h = np.where(rm > 0, np.maximum(h, rac), h)
    # Couleur.
    humide = lisse(0.2, 1.8, -gros + 0.6 * t.bruit(0.7, 4, 0.55, 13))
    col = rampe(0.55 * moy + 0.45 * fin + 0.35 * m, (-2.4, "#48351F"), (-0.7, "#614A30"), (0.6, "#755D40"), (2.4, "#947A56"))
    col = mele(col, rampe(fin, (-2, "#7D664A"), (2, "#A58B66")), 0.45 * tasse)
    col = fois(col, 1 - 0.32 * humide)
    col = nuancer(col, "#A4683A", 0.24 * lisse(0.0, 2.2, t.bruit(0.9, 5, 0.6, 14)))
    pal = np.array([rampe(np.zeros((1, 1)), (0, c), (1, c))[0, 0] for c in ("#8D8372", "#A2957C", "#776E63", "#B3A68B", "#6B6660", "#94785A")])
    cail = np.vstack([pal[r.integers(0, 6, base)] * r.uniform(0.75, 1.2, (base, 1)), [[0, 0, 0]]]).astype(F)[idx]
    cail = fois(cail, 0.62 + 0.45 * dome + 0.05 * fin)
    col = mele(col, cail, 0.92 * (idx >= 0))
    ecorc = rampe(np.sin(c * 9 + s * 14) * 0.5 + 0.5 * fin, (-1.5, "#3E2C1D"), (0, "#5E452E"), (1.5, "#80634A"))
    col = mele(col, ecorc, rm)
    col = fois(col, 1 + 0.45 * np.clip(t.bosse(h, 0.012), -0.4, 0.3))
    col = mele(col, "#2C2015", 0.65 * fente)
    paille = rayures(t, 420, 921, (0.02, 0.07), 0.0022, 0.4) * (1 - rm)
    col = mele(col, "#B79F6B", 0.70 * paille)
    h = h + 0.0010 * paille
    rug = 0.95 - 0.10 * humide - 0.14 * (idx >= 0) * dome
    return livrer(t, col, h, rug, occ=t.creux(h, (0.006, 0.02, 0.07), 0.9), salir=0.45)


SERIE = {"herbe": herbe, "terre": terre}
