"""Le bois : charpente huilée, planches blanchies, écorce. Le fil suit toujours U, l'horizontale de l'image."""
from __future__ import annotations

import math

import numpy as np

from .marques import cuvettes
from .socle import F, Toile, alea, fois, lisse, livrer, mele, nuancer, pos, rampe
from numba import njit, prange  # après le socle, qui fixe le nombre de fils


@njit(parallel=True, fastmath=True, cache=True)
def _noeuds(X, Y, m, xk, yk, rk, et, DY, Q, idx, TH):
    """Le fil contourne les noeuds comme l'eau un pilier. DY : déplacement du fil ; Q : distance au noeud (1 = bord)."""
    n, w = X.shape
    for j in prange(n):
        for i in range(w):
            s, qm, km, th = 0.0, 1e9, -1, 0.0
            for k in range(len(xk)):
                dx, dy = X[j, i] - xk[k], Y[j, i] - yk[k]
                dx = (dx - m * math.floor(dx / m + 0.5)) / et[k]
                dy = dy - m * math.floor(dy / m + 0.5)
                r2 = dx * dx + dy * dy
                a2 = rk[k] * rk[k]
                loin = math.exp(-r2 / (a2 * 30.0))
                s -= dy * min(1.0, a2 / max(r2, 1e-9)) * loin
                q = math.sqrt(r2) / rk[k]
                if q < qm:
                    qm, km, th = q, k, math.atan2(dy, dx)
            DY[j, i], Q[j, i], idx[j, i], TH[j, i] = s, qm, km, th


@njit(parallel=True, fastmath=True, cache=True)
def _gerces(X, Y, m, xc, yc, lo, la, sens, fin, D, S):
    """Fentes le long du fil. X, Y : coordonnées suivant le fil. D : 1 au coeur de la fente, 0 dehors.
    sens : 0 des deux côtés du point, 1 ou -1 d'un seul (fente ouverte au bout d'une planche).
    fin : demi-largeur la plus fine qu'on sache dessiner ; en dessous, la fente pâlit au lieu de se hacher."""
    n, w = X.shape
    for j in prange(n):
        for i in range(w):
            v, ab = 0.0, 0.0
            for k in range(len(xc)):
                dx = X[j, i] - xc[k]
                dx = (dx - m * math.floor(dx / m + 0.5)) / lo[k]
                if dx * dx >= 1 or dx * sens[k] < 0:
                    continue
                dy = Y[j, i] - yc[k]
                w0 = la[k] * (1 - dx * dx)
                w1 = max(w0, fin)
                dy = abs(dy - m * math.floor(dy / m + 0.5)) / w1
                f = (1 - dy) * w0 / w1
                if dy < 1 and f > v:
                    v, ab = f, dx
            D[j, i], S[j, i] = v, ab


def noeuds(t, X, Y, xk, yk, rk, et):
    o = [t.vide(), t.vide(), t.vide(-1, np.int32), t.vide()]
    _noeuds(X, Y, t.m, *(np.asarray(a, float) for a in (xk, yk, rk, et)), *o)
    return o


def gerces(t, X, Y, xc, yc, lo, la, sens=None):
    D, S = t.vide(), t.vide()
    _gerces(X, Y, t.m, *(np.asarray(a, float) for a in (xc, yc, lo, la, np.zeros(len(xc)) if sens is None else sens)), 1.3 * t.px, D, S)
    return D, S


def cernes(rho):
    """Une cerne : bois tendre qui monte lentement vers le bois dur, puis retombe d'un coup. Rend 0 à 1."""
    f = rho - np.floor(rho)
    return (f ** 2.4 * lisse(1.0, 0.90, f)).astype(F)


def bois_sombre(n=None):
    t = Toile("bois_sombre", n)
    r = alea(610)
    X, Y = t.x * t.m, t.y * t.m
    k = 8
    xk, yk = r.uniform(0, t.m, k), (np.arange(k) + r.uniform(0.15, 0.85, k)) * t.m / k
    rk, et = r.uniform(0.014, 0.034, k), r.uniform(1.5, 2.3, k)
    dy, q, kn, th = noeuds(t, X + 0.006 * t.bruit(0.14, 2, 0.5, 1), Y + 0.003 * t.bruit(0.10, 2, 0.5, 2), xk, yk, rk, et)
    onde = 0.028 * t.bruit((1.3, 0.42), 3, 0.40, 3) + 0.0040 * t.bruit((0.55, 0.12), 2, 0.5, 4)
    Yd = (Y + onde + dy).astype(F)
    yd = Yd / t.m
    rho = 92 * yd + 0.8 * t.bruit((1.0, 0.14), 2, 0.5, 5, "", None, yd)
    cer = cernes(rho)
    dur = t.bruit((2.0, 0.09), 4, 0.55, 6, "", None, yd)
    cer = cer * lisse(-1.5, 0.9, dur)
    fibre = t.bruit((0.40, 0.0080), 3, 0.60, 7, "", None, yd)
    meche = t.bruit((0.9, 0.040), 4, 0.55, 8, "", None, yd)
    pores = pos(t.bruit((0.045, 0.0038), 2, 0.5, 9, "", None, yd) - 1.15) * (0.35 + 0.65 * lisse(0.5, 0.0, cer))
    # Noeuds : cernes serrées, coeur fendu, bord qui se détache.
    dedans = lisse(1.03, 0.93, q)
    rq = q * 6.0 + 0.30 * t.bruit(0.03, 2, 0.5, 10)
    cn = cernes(rq)
    liseré = lisse(0.15, 0.0, np.abs(q - 1.0))
    etoile = lisse(0.13, 0.0, np.abs(np.sin(th * 1.5 + kn * 2.1))) * lisse(0.72, 0.1, q) * (0.35 + 0.65 * (kn % 2))
    # Gerces : longues, droites, elles suivent le fil.
    g = 24
    D, _ = gerces(t, X, Yd + 0.0010 * t.bruit((0.22, 0.05), 2, 0.5, 11), r.uniform(0, t.m, g), r.uniform(0, t.m, g), r.uniform(0.10, 0.48, g), r.uniform(0.0011, 0.0032, g))
    D = D * (1 - dedans)
    # Coups d'herminette : de larges cuvettes, plus longues que hautes, aux arêtes douces.
    c, aretes = cuvettes(t, (0.21, 0.115), 612, 9.0, 0.95, 0.40, 0.35, 0.25, 0.5, t.x + 0.004 * t.bruit(0.3, 2, 0.5, 13), t.y + 0.003 * t.bruit(0.3, 2, 0.5, 14))
    h = 0.0032 * c + 0.0012 * t.bruit((0.9, 0.25), 3, 0.5, 15) + 0.00036 * cer * (1 - dedans) + 0.00013 * fibre + 0.00020 * meche - 0.00055 * pores
    h = h * (1 - 0.6 * dedans) + dedans * (0.0009 + 0.0005 * cn) - 0.0016 * liseré * lisse(-0.8, 0.5, np.sin(th + kn)) - 0.0026 * etoile - 0.0050 * D ** 0.7
    # Couleur : l'huile fonce les pores et réchauffe le bois tendre ; la main polit les arêtes.
    ton = 0.62 * meche + 0.36 * fibre + 0.40 * dur - 1.45 * (cer - 0.25)
    col = rampe(ton, (-2.4, "#28140B"), (-1.0, "#422514"), (0.2, "#5C371E"), (1.3, "#764A29"), (2.6, "#94643C"))
    col = nuancer(col, "#A8421F", 0.30 * lisse(-0.6, 2.2, t.bruit((1.0, 0.16), 4, 0.5, 16, "", None, yd)))
    col = nuancer(col, "#8A7A4A", 0.22 * lisse(0.2, 2.2, t.bruit((0.8, 0.14), 4, 0.5, 17, "", None, yd)))
    ncol = rampe(cn, (0, "#633A1E"), (0.5, "#442614"), (1.0, "#24120A"))
    col = mele(col, ncol, dedans)
    halo = lisse(2.8, 1.0, q) * (1 - dedans)
    col = fois(col, 1 - 0.28 * halo - 0.45 * liseré)
    use = aretes * lisse(-1.0, 0.8, t.bruit(0.30, 4, 0.5, 18)) * lisse(0.45, 0.9, c)
    col = fois(col, (1 + 0.9 * np.clip(t.bosse(h, 0.012), -0.25, 0.30)) * (1 + 0.55 * use) * (1 + 0.07 * t.bruit((0.7, 0.35), 4, 0.5, 19)))
    col = mele(col, "#1C0E07", np.clip(0.85 * lisse(0.0, 0.45, D) + 0.42 * np.clip(pores, 0, 1) + 0.7 * etoile, 0, 0.92))
    rug = 0.62 - 0.24 * use - 0.05 * cer + 0.025 * fibre + 0.16 * lisse(0, 0.4, D) + 0.10 * np.clip(pores, 0, 1) - 0.03 * meche - 0.10 * dedans + 0.05 * lisse(0.5, 0.0, c)
    return livrer(t, col, h, rug, occ=t.creux(h, (0.003, 0.010, 0.03), 1.2), salir=0.35)


def bois_clair(n=None):
    t = Toile("bois_clair", n)
    r = alea(620)
    X, Y = t.x * t.m, t.y * t.m
    np_ = 8
    lp = t.m / np_
    rang = np.minimum(np_ - 1, (Y / lp).astype(np.int32))
    dans = Y - (rang + 0.5) * F(lp)                                            # distance à l'axe de la planche
    # Une coupe par rang, toujours sur une solive (tous les 0,667 m) ; trois rangs en ont deux.
    solives = (np.arange(3) + 0.5) * t.m / 3
    coupes = []
    avant = -1
    for j in range(np_):
        c = int(r.choice([s for s in range(3) if s != avant]))
        coupes.append(sorted({c, (c + 1) % 3} if j in (1, 4, 6) else {c}))
        avant = c
    idx, dc, long = t.vide(0, np.int32), t.vide(9.0), t.vide()                 # long : distance depuis la coupe de gauche
    num = 0
    for j in range(np_):
        m = rang == j
        xs = [float(solives[c] + r.uniform(-.012, .012)) for c in coupes[j]]
        x = X[m]
        qui = np.searchsorted(np.array(xs), x) % len(xs)
        idx[m] = num + qui
        e = np.min([np.abs(x - v - t.m * np.round((x - v) / t.m)) for v in xs], 0)
        dc[m] = e
        long[m] = (x - np.array(xs)[qui - 1]) % t.m
        num += len(xs)
        coupes[j] = xs
    par = lambda lo, hi, g: alea(620, g).uniform(lo, hi, num).astype(F)[idx]
    # Noeuds, un ou deux par planche.
    k = 13
    pl = r.integers(0, np_, k)
    xk, yk = r.uniform(0, t.m, k), (pl + r.uniform(0.25, 0.75, k)) * lp
    rk, et = r.uniform(0.007, 0.018, k), r.uniform(1.3, 2.1, k)
    dy, q, kn, th = noeuds(t, X + 0.004 * t.bruit(0.10, 2, 0.5, 1), Y + 0.002 * t.bruit(0.08, 2, 0.5, 2), xk, yk, rk, et)
    dy = dy * lisse(0.0, 0.02, lp / 2 - np.abs(dans))
    ox, oy = par(0, 1, 3), par(0, 1, 4)
    onde = 0.020 * t.bruit((1.6, 0.30), 3, 0.4, 5, "", t.x + ox, t.y + oy) + 0.0035 * t.bruit((0.4, 0.07), 3, 0.5, 6, "", t.x + ox, t.y + oy)
    Yd = Y + onde + dy + 0.018 * par(-1, 1, 7) * (long - 0.8)
    yd = Yd / t.m + oy
    rho = Yd * par(55, 105, 8) + par(0, 1, 9) + 0.8 * t.bruit((1.0, 0.10), 3, 0.5, 10, "", t.x + ox, yd)
    cer = cernes(rho)
    fibre = t.bruit((0.30, 0.0070), 3, 0.62, 11, "", t.x + ox, yd)
    meche = t.bruit((0.8, 0.030), 4, 0.55, 12, "", t.x + ox, yd)
    dedans = lisse(1.02, 0.92, q)
    cn = cernes(q * 5 + 0.2 * t.bruit(0.03, 2, 0.5, 13))
    # Fentes : au hasard, et depuis les bouts de planche.
    g = 26
    xc, yc, lo, la, sens = list(r.uniform(0, t.m, g)), list(r.uniform(0, t.m, g)), list(r.uniform(0.06, 0.30, g)), list(r.uniform(0.0010, 0.0022, g)), [0] * g
    for j in range(np_):
        for v in coupes[j]:
            for s in (-1, 1):
                for _ in range(int(r.choice([0, 1, 1, 2, 3]))):
                    xc.append(v + s * 0.002), yc.append((j + r.uniform(0.15, 0.85)) * lp), lo.append(r.uniform(0.05, 0.26)), la.append(r.uniform(0.0013, 0.0032)), sens.append(s)
    D, _ = gerces(t, X, Y + dy + 0.0010 * t.bruit((0.20, 0.04), 2, 0.5, 14), xc, yc, lo, la, sens)
    # Contour des planches : l'intervalle est vide et noir.
    b = lp / 2 - np.abs(dans) - par(0.0020, 0.0034, 15) + 0.0011 * t.bruit((0.16, 0.05), 4, 0.5, 16)
    b = b - 0.0055 * pos(t.bruit((0.30, 0.05), 3, 0.5, 17) - 1.3) * lisse(0.02, 0, b)
    b = np.minimum(b, dc - 0.0016 + 0.0006 * t.bruit(0.035, 3, 0.55, 26))
    plein = lisse(-0.0004, 0.0016, b)
    k0 = np.clip(b / 0.006, 0, 1)
    tuilage = (dans / (lp / 2)) ** 2
    large = t.bruit((0.7, 0.2), 4, 0.5, 18, "", t.x + ox, t.y + oy)
    h = par(-0.0016, 0.0016, 19) + tuilage * par(-0.0014, 0.0022, 20) + dans * par(-0.012, 0.012, 21) + 0.0007 * large
    h = h + 0.00085 * cer * (1 - dedans) + 0.00026 * fibre + 0.00030 * meche + dedans * (0.0012 + 0.0004 * cn)
    h = h + (np.sqrt(1 - (1 - k0) ** 2) - 1) * 0.005 - 0.0050 * D ** 0.7 * plein
    h = np.where(plein > 0, h * plein - 0.014 * (1 - plein), -0.014).astype(F)
    # Clous : deux par solive et par planche, plus deux de l'autre côté d'une coupe.
    cx, cy = [], []
    for j in range(np_):
        for s in solives:
            pres = [v for v in coupes[j] if abs(v - s) < 0.05]
            for o in ((-0.032, 0.032) if pres else (0.0,)):
                for yy in (0.24, 0.76):
                    cx.append((pres[0] if pres else s) + o + r.uniform(-.006, .006)), cy.append((j + yy + r.uniform(-.04, .04)) * lp)
    ci, ca, cb, _ = t.semis(cx, cy, 0.0062)
    cq = np.sqrt(ca * ca + cb * cb)
    clou = (ci >= 0) * lisse(1.0, 0.82, cq)
    ti, ta, tb, _ = t.semis(cx, cy, 0.0125)
    cuvette = (ti >= 0) * lisse(1.0, 0.45, np.sqrt(ta * ta + tb * tb))
    fi = np.append(alea(620, 60).uniform(0, 7, len(cx)), 0).astype(F)[ci]
    h = h - 0.0011 * cuvette * (1 - clou) + clou * (0.0006 + 0.0009 * np.sqrt(np.clip(1 - cq * cq, 0, 1)) + 0.0002 * np.sin(5 * ca + fi) * np.cos(4 * cb - fi))
    # Couleur : miel dans les creux, gris d'argent sur les crêtes ; chaque planche a vieilli à sa façon.
    ton = 0.50 * meche + 0.42 * fibre + 0.9 * (cer - 0.25) + 0.25 * large
    miel = rampe(ton, (-2.2, "#5B3F27"), (-0.6, "#7C5A3B"), (0.6, "#977350"), (2.2, "#B08C64"))
    gris = rampe(ton, (-2.2, "#5E5042"), (-0.6, "#867462"), (0.6, "#A3907A"), (2.2, "#C2B29B"))
    vent = np.clip(par(0.10, 0.85, 22) + 0.22 * t.bruit((0.6, 0.12), 4, 0.55, 23, "", t.x + ox, t.y + oy), 0, 1)
    col = mele(miel, gris, vent)
    col = fois(col, par(0.84, 1.16, 24))
    col = mele(col, rampe(cn, (0, "#6E4728"), (0.5, "#4B2E19"), (1, "#2D1A0F")), dedans * 0.92)
    col = fois(col, 1 - 0.28 * lisse(2.4, 1.0, q) * (1 - dedans))
    rouille = t.semis(cx, cy, 0.085, 0.010)
    traine = (rouille[0] >= 0) * pos(1 - rouille[1] ** 2 - rouille[2] ** 2) * lisse(-1.2, 0.8, t.bruit((0.09, 0.008), 3, 0.5, 25))
    col = mele(col, "#4A2E1C", 0.55 * traine)
    arete = np.clip(t.bosse(h, 0.006), -0.35, 0.30)
    col = fois(col, 1 + 0.55 * arete)
    col = mele(col, "#2A1B10", np.clip(0.85 * lisse(0, 0.5, D), 0, 0.9))
    col = mele(col, "#1E140D", 1 - plein)
    col = mele(col, "#3A3533", clou)
    rug = 0.78 - 0.05 * cer + 0.03 * fibre * 0.5 + 0.08 * (1 - plein) - 0.28 * clou + 0.05 * vent
    met = 0.85 * clou
    return livrer(t, col, h, rug, metal=met, occ=t.creux(h, (0.004, 0.012, 0.03), 0.9), pas=(None, t.n // np_))


def ecorce(n=None):
    """Tronc couché : les fentes profondes courent selon U, se rejoignent et se séparent ; les plaques se cassent en travers."""
    t = Toile("ecorce", n)
    x, y = t.x + 0.030 * t.bruit((0.55, 0.25), 3, 0.5, 1) / t.m, t.y + (0.026 * t.bruit((0.75, 0.30), 3, 0.45, 2) + 0.0035 * t.bruit((0.10, 0.05), 3, 0.5, 22)) / t.m
    w = t.worley((0.42, 0.092), 3, 0.98, decale=0.5, x=x, y=y, etire=4.0)
    s = w.bord + 0.0035 * t.bruit((0.09, 0.03), 4, 0.6, 4)
    x2, y2 = t.x + 0.010 * t.bruit((0.20, 0.08), 3, 0.5, 5) / t.m, t.y + 0.009 * t.bruit((0.30, 0.07), 3, 0.5, 6) / t.m
    w2 = t.worley((0.165, 0.036), 7, 0.98, decale=0.5, x=x2, y=y2, etire=3.6)
    s2 = w2.bord + 0.0014 * t.bruit((0.06, 0.02), 3, 0.6, 8)
    plaque = lisse(0.0, 0.024, s) ** 0.7
    petite = lisse(0.0, 0.006, s2)
    # Feuillets : la plaque s'use par marches, plus courtes vers les bords.
    e = t.bruit((0.34, 0.06), 4, 0.52, 9, "", x, y) * 0.9 + w.tirage(10, -0.8, 0.8) + 0.8 * plaque
    f = e * 1.5
    marche = np.floor(f) + lisse(0.0, 0.25, f - np.floor(f))
    fibre = t.bruit((0.20, 0.006), 4, 0.58, 11, "", x, y)
    grain = t.bruit((0.020, 0.012), 4, 0.6, 12)
    h = 0.0185 * plaque * w.tirage(13, 0.65, 1.15) + 0.0046 * petite * plaque + 0.0015 * marche * plaque + 0.00050 * fibre + 0.00030 * grain + 0.0016 * t.bruit((0.4, 0.12), 3, 0.5, 14)
    fond = 1 - lisse(0.10, 0.55, plaque)
    ton = 0.50 * marche + 0.45 * fibre + 0.25 * grain + w.tirage(15, -0.7, 0.7) + 0.5 * w2.tirage(16, -0.6, 0.6)
    col = rampe(ton, (-2.4, "#3E2F24"), (-0.8, "#574536"), (0.6, "#6E5B49"), (2.4, "#917E69"))
    col = mele(col, rampe(fibre, (-2, "#281A12"), (0, "#432B1D"), (2, "#65452E")), 0.90 * fond)
    col = fois(col, 1 + 0.5 * np.clip(t.bosse(h, 0.012), -0.4, 0.32))
    col = nuancer(col, "#9C5A34", 0.35 * lisse(0.2, 2, t.bruit((0.7, 0.2), 4, 0.5, 17)))
    col = nuancer(col, "#7F8B94", 0.35 * lisse(0.4, 2, t.bruit((0.6, 0.2), 4, 0.5, 23)))
    # Lichens : des taches rondes, gris-vert, posées sur les plaques.
    v = t.worley(0.13, 18, 1.0, x=t.x + 0.008 * grain / t.m, y=t.y + 0.008 * t.bruit(0.03, 3, 0.5, 19) / t.m)
    rl = v.tirage(20, -0.06, 0.032)
    lic = lisse(0.0, -0.006, v.f1 - rl) * lisse(0.45, 0.8, plaque) * lisse(-1.2, 0.3, t.bruit(0.02, 3, 0.6, 21))
    col = mele(col, rampe(grain, (-2, "#7F8A6C"), (0, "#99A286"), (2, "#B7BDA4")), 0.62 * lic)
    h = h + 0.0006 * lic
    rug = 0.90 + 0.02 * grain - 0.05 * lisse(0.6, 1, plaque) + 0.04 * fond
    return livrer(t, col, h, rug, occ=t.creux(h, (0.005, 0.016, 0.045), 0.9), salir=0.45)


SERIE = {"bois_sombre": bois_sombre, "bois_clair": bois_clair, "ecorce": ecorce}
