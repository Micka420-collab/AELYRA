"""Rendu d'essai des scènes, hors d'Unreal : juger un cadre, un geste ou une lumière sans carte graphique.

Un tampon de visibilité, des lampes rangées dans une grille, deux ombres portées, l'occlusion, la brume éclairée par les lampes,
la mise au point d'un vrai objectif. Tout tient dans numba : une image de 1280 × 536 prend environ une seconde sur un cœur.
Ces images servent à répéter. Elles ne valident jamais l'aspect du jeu : seul Unreal le fait.

Repère : x est, y sud, z en haut (main gauche), mètres, planches à zéro. Couleurs linéaires.
"""
import math

import numba as nb
import numpy as np

PEAU, TOILE, LAINE, CUIR, CHEVEU, OEIL, MARQUE = range(7)
PLANCHE, PAVE, BOIS, MUR, TOIT, VOILE, PAPIER, FLAMME, VERRE, METAL, FENETRE, EAU, FEUILLE, CORDE, LIQUIDE, PIERRE, FAIENCE, NOIR, TITAN, CHUTE, PRUNELLE = range(10, 31)
TEXTURES = {PLANCHE: 0, BOIS: 0, PAVE: 1, MUR: 2, TOIT: 3, PIERRE: 2}
PRES = .06
opt = dict(cache=True, fastmath=True, error_model="numpy")


# ---- outils
@nb.njit(inline="always", fastmath=True)
def _hache(i, j, k):
    n = (i * 73856093) ^ (j * 19349663) ^ (k * 83492791)
    n = (n ^ (n >> 13)) * 1274126177
    return ((n ^ (n >> 16)) & 0xffffff) / 16777215.


@nb.njit(**opt)
def bruit(x, y, z):
    """Bruit de valeurs, entre 0 et 1."""
    i, j, k = math.floor(x), math.floor(y), math.floor(z)
    u, v, w = x - i, y - j, z - k
    i, j, k = int(i), int(j), int(k)
    u, v, w = u * u * (3 - 2 * u), v * v * (3 - 2 * v), w * w * (3 - 2 * w)
    a = _hache(i, j, k) * (1 - u) + _hache(i + 1, j, k) * u
    b = _hache(i, j + 1, k) * (1 - u) + _hache(i + 1, j + 1, k) * u
    c = _hache(i, j, k + 1) * (1 - u) + _hache(i + 1, j, k + 1) * u
    d = _hache(i, j + 1, k + 1) * (1 - u) + _hache(i + 1, j + 1, k + 1) * u
    return (a * (1 - v) + b * v) * (1 - w) + (c * (1 - v) + d * v) * w


@nb.njit(parallel=True, **opt)
def habiller(v, n, os_, poids, M0, M1, s0, s1, v0, v1, nn):
    """Peau sur les os, aux deux bouts de l'obturateur."""
    for i in nb.prange(len(v)):
        for d in range(3):
            v0[i, d] = v1[i, d] = nn[i, d] = 0
        for k in range(4):
            w = poids[i, k]
            if w <= 0:
                continue
            o = os_[i, k]
            for d in range(3):
                a, b = M0[o, d], M1[o, d]
                v0[i, d] += w * (a[0] * v[i, 0] + a[1] * v[i, 1] + a[2] * v[i, 2] + a[3])
                v1[i, d] += w * (b[0] * v[i, 0] + b[1] * v[i, 1] + b[2] * v[i, 2] + b[3])
                nn[i, d] += w * (a[0] * n[i, 0] + a[1] * n[i, 1] + a[2] * n[i, 2])


@nb.njit(parallel=True, **opt)
def projeter(v0, v1, s, o, R, kx, W, H, gx, gy, P):
    """Places à l'écran (x, y, 1/profondeur). Un sommet derrière l'œil garde sa place projetée, avec une profondeur négative : tramer() sait s'en servir."""
    for i in nb.prange(len(v0)):
        x, y, z = v0[i, 0] + (v1[i, 0] - v0[i, 0]) * s - o[0], v0[i, 1] + (v1[i, 1] - v0[i, 1]) * s - o[1], v0[i, 2] + (v1[i, 2] - v0[i, 2]) * s - o[2]
        a, b, c = R[0, 0] * x + R[0, 1] * y + R[0, 2] * z, R[1, 0] * x + R[1, 1] * y + R[1, 2] * z, R[2, 0] * x + R[2, 1] * y + R[2, 2] * z
        if abs(c) < 1e-3:
            c = -1e-3 if c < 0 else 1e-3
        P[i, 0], P[i, 1], P[i, 2] = W / 2 + kx * a / c + gx, H / 2 - kx * b / c + gy, 1 / c


@nb.njit(parallel=True, **opt)
def tramer(P, T, dos, W, H, IZ, TR, B, bandes):
    """Tampon de visibilité : quel triangle, où dedans, à quelle profondeur."""
    for q in nb.prange(bandes):
        ya, yb = H * q // bandes, H * (q + 1) // bandes
        for y in range(ya, yb):
            for x in range(W):
                IZ[y, x] = 0
                TR[y, x] = -1
        for t in range(len(T)):
            a, b, c = T[t, 0], T[t, 1], T[t, 2]
            za, zb, zc = P[a, 2], P[b, 2], P[c, 2]
            if za <= 0 and zb <= 0 and zc <= 0:
                continue
            y0, y1, y2 = P[a, 1], P[b, 1], P[c, 1]
            x0, x1, x2 = P[a, 0], P[b, 0], P[c, 0]
            if za <= 0 or zb <= 0 or zc <= 0:          # une planche qui passe sous l'œil : ses barycentres restent justes, mais son image n'a plus de bornes
                if dos[t]:
                    continue
                ca, cb, cc = 1 / za, 1 / zb, 1 / zc
                if (x0 * ca < 0 and x1 * cb < 0 and x2 * cc < 0) or ((x0 - W) * ca > 0 and (x1 - W) * cb > 0 and (x2 - W) * cc > 0) or \
                   (y0 * ca < 0 and y1 * cb < 0 and y2 * cc < 0) or ((y0 - H) * ca > 0 and (y1 - H) * cb > 0 and (y2 - H) * cc > 0):
                    continue
                d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
                if d == 0:
                    continue
                d = 1 / d
                for y in range(ya, yb):
                    for x in range(W):
                        px, py = x + .5, y + .5
                        u = ((x1 - px) * (y2 - py) - (x2 - px) * (y1 - py)) * d
                        v = ((x2 - px) * (y0 - py) - (x0 - px) * (y2 - py)) * d
                        ga, gb, gc = u * za, v * zb, (1 - u - v) * zc
                        z = ga + gb + gc
                        if ga >= 0 and gb >= 0 and gc >= 0 and IZ[y, x] < z < 1 / PRES:
                            IZ[y, x] = z
                            TR[y, x] = t
                            B[y, x, 0] = u
                            B[y, x, 1] = v
                continue
            m, M = min(y0, y1, y2), max(y0, y1, y2)
            if M < ya or m > yb:
                continue
            n, N = min(x0, x1, x2), max(x0, x1, x2)
            if N < 0 or n > W:
                continue
            d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if d == 0 or (dos[t] and d < 0):           # une vitre ne se voit que par l'intérieur : la flamme reste devant
                continue
            d = 1 / d
            i0, i1 = max(int(math.ceil(m - .5)), ya), min(int(math.floor(M - .5)), yb - 1)
            j0, j1 = max(int(math.ceil(n - .5)), 0), min(int(math.floor(N - .5)), W - 1)
            dux, dvx = (y1 - y2) * d, (y2 - y0) * d
            duy, dvy = (x2 - x1) * d, (x0 - x2) * d
            px, py = j0 + .5, i0 + .5
            u0 = ((x1 - px) * (y2 - py) - (x2 - px) * (y1 - py)) * d
            v0 = ((x2 - px) * (y0 - py) - (x0 - px) * (y2 - py)) * d
            for y in range(i0, i1 + 1):
                u, v = u0, v0
                for x in range(j0, j1 + 1):
                    if u >= 0 and v >= 0 and u + v <= 1:
                        z = u * za + v * zb + (1 - u - v) * zc
                        if IZ[y, x] < z < 1 / PRES:
                            IZ[y, x] = z
                            TR[y, x] = t
                            B[y, x, 0] = u
                            B[y, x, 1] = v
                    u += dux
                    v += dvx
                u0 += duy
                v0 += dvy


@nb.njit(parallel=True, **opt)
def ombrer(v0, v1, T, A, S, carte, bandes):
    """Carte d'ombre à rayons parallèles. A : 3 × 4, vers (colonne, ligne, profondeur)."""
    n = len(v0)
    Q = np.empty((n, 3), np.float32)
    for i in nb.prange(n):
        x, y, z = (v0[i, 0] + v1[i, 0]) * .5, (v0[i, 1] + v1[i, 1]) * .5, (v0[i, 2] + v1[i, 2]) * .5
        for d in range(3):
            Q[i, d] = A[d, 0] * x + A[d, 1] * y + A[d, 2] * z + A[d, 3]
    for q in nb.prange(bandes):
        ya, yb = S * q // bandes, S * (q + 1) // bandes
        carte[ya:yb] = 1e9
        for t in range(len(T)):
            a, b, c = T[t, 0], T[t, 1], T[t, 2]
            y0, y1, y2 = Q[a, 1], Q[b, 1], Q[c, 1]
            m, M = min(y0, y1, y2), max(y0, y1, y2)
            if M < ya or m > yb:
                continue
            x0, x1, x2 = Q[a, 0], Q[b, 0], Q[c, 0]
            k, K = min(x0, x1, x2), max(x0, x1, x2)
            if K < 0 or k > S:
                continue
            d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if d == 0:
                continue
            d = 1 / d
            for y in range(max(int(m), ya), min(int(M) + 1, yb)):
                for x in range(max(int(k), 0), min(int(K) + 1, S)):
                    px, py = x + .5, y + .5
                    u = ((x1 - px) * (y2 - py) - (x2 - px) * (y1 - py)) * d
                    v = ((x2 - px) * (y0 - py) - (x0 - px) * (y2 - py)) * d
                    if u >= -.02 and v >= -.02 and u + v <= 1.02:
                        z = u * Q[a, 2] + v * Q[b, 2] + (1 - u - v) * Q[c, 2]
                        if z < carte[y, x]:
                            carte[y, x] = z


@nb.njit(**opt)
def eclaire(carte, A, x, y, z, rayon, biais, g):
    """Part de lumière reçue : neuf lectures tournées d'un pixel à l'autre."""
    S = carte.shape[0]
    u = A[0, 0] * x + A[0, 1] * y + A[0, 2] * z + A[0, 3]
    v = A[1, 0] * x + A[1, 1] * y + A[1, 2] * z + A[1, 3]
    w = A[2, 0] * x + A[2, 1] * y + A[2, 2] * z + A[2, 3] - biais
    if u < 2 or v < 2 or u > S - 3 or v > S - 3:
        return 1.
    # largeur de la pénombre d'après l'écart moyen avec ce qui fait de l'ombre
    k = 0
    e = 0.
    r0 = rayon * 9
    for i in range(6):
        a = g * 6.2832 + i * 2.4
        r = r0 * math.sqrt((i + .5) / 6)
        p, q = int(u + r * math.cos(a)), int(v + r * math.sin(a))
        if 0 <= p < S and 0 <= q < S and carte[q, p] < w:
            e += w - carte[q, p]
            k += 1
    if k == 0:
        return 1.
    r0 = min(max(rayon * e / k, .8), r0)
    s = 0.
    for i in range(9):
        a = g * 6.2832 + i * 2.4
        r = r0 * math.sqrt((i + .5) / 9)
        p, q = int(u + r * math.cos(a)), int(v + r * math.sin(a))
        if 0 <= p < S and 0 <= q < S and carte[q, p] < w:
            s += 1
    return 1 - s / 9


@nb.njit(**opt)
def lire_texture(tex, debut, cote, u, v, lod, out):
    """Six canaux (couleur, rugosité, pente en u et en v), entre quatre points du bon niveau."""
    n = int(min(max(lod, 0.), 9.))
    S = cote >> n
    o = debut
    for i in range(n):
        o += (cote >> i) * (cote >> i) * 6
    u, v = (u - math.floor(u)) * S - .5, (v - math.floor(v)) * S - .5
    i, j = math.floor(u), math.floor(v)
    fu, fv = u - i, v - j
    a, b = int(i) % S, int(j) % S
    a1, b1 = (a + 1) % S, (b + 1) % S
    for c in range(6):
        out[c] = ((tex[o + (b * S + a) * 6 + c] * (1 - fu) + tex[o + (b * S + a1) * 6 + c] * fu) * (1 - fv) + (tex[o + (b1 * S + a) * 6 + c] * (1 - fu) + tex[o + (b1 * S + a1) * 6 + c] * fu) * fv) / 255


@nb.njit(**opt)
def ciel(x, y, z, lune, out):
    h = max(z, 0.)
    nuage = bruit(x * 3 / (h + .25) + 4, y * 3 / (h + .25), 1.3) * .6 + bruit(x * 7 / (h + .25), y * 7 / (h + .25), 7.1) * .4
    nuage = min(max((nuage - .42) * 3, 0.), 1.) * (1 - math.exp(-h * 9))
    k = math.exp(-h * 3.2)
    m = max(x * lune[0] + y * lune[1] + z * lune[2], 0.)
    halo = .30 * m ** 24 + .9 * m ** 700
    for c, (bas, haut, nu) in enumerate(((.020, .0035, .020), (.031, .0062, .027), (.058, .0170, .046))):
        out[c] = haut + (bas - haut) * k + nuage * nu * (.35 + 1.6 * m ** 6) + halo * (.55, .68, .92)[c] * (1 - .6 * nuage)
    if m > .99982:
        for c in range(3):
            out[c] += (2.2, 2.3, 2.5)[c] * (1 - .7 * nuage)
    # la Voie lactée, penchée vers la ville ; puis des étoiles, beaucoup de faibles et peu de vives
    e = -.1246 * x + .8862 * y + .4462 * z
    f = math.exp(-(e / .17) ** 2) * (.35 + 1.1 * bruit(x * 9, y * 9, z * 9) * bruit(x * 23 + 5, y * 23, z * 23)) * (1 - nuage) * min(h * 5, 1.)
    out[0] += .020 * f
    out[1] += .023 * f
    out[2] += .034 * f
    a, b, c_ = int(x * 880 + 2000), int(y * 880 + 2000), int(z * 880 + 2000)
    e = _hache(a, b, c_)
    if e > .9976 - .0022 * f and h > .02:
        e = _hache(b, c_, a)
        e = (.05 + 1.5 * e ** 14) * (1 - nuage) * min(h * 6, 1)
        f = _hache(c_, a, b)
        out[0] += e * (.75 + .4 * f)
        out[1] += e * .9
        out[2] += e * (1.25 - .4 * f)


@nb.njit(parallel=True, **opt)
def nuancer(W, H, IZ, TR, B, T, P, V0, V1, s, N, C, R, M, o, Rc, kx, gx, gy, lampes, gdeb, gliste, gorig, gdim, gpas, dlune, clune, Alune, Olune, dvoile, Avoile, Ovoile, foyers, ambiant, tex, tdeb, tcote, noms, temps, glob, image, profil):
    """Une couleur par pixel. lampes : x, y, z, portée, r, v, b, rayon. foyers : la grande voile, en quelques points qui portent loin."""
    for y in nb.prange(H):
        t6 = np.empty(6, np.float32)
        ci = np.empty(3, np.float32)
        for x in range(W):
            rx, ry_ = (x + .5 - gx - W / 2) / kx, (H / 2 - (y + .5 - gy)) / kx
            dx, dy, dz = Rc[0, 0] * rx + Rc[1, 0] * ry_ + Rc[2, 0], Rc[0, 1] * rx + Rc[1, 1] * ry_ + Rc[2, 1], Rc[0, 2] * rx + Rc[1, 2] * ry_ + Rc[2, 2]
            q = TR[y, x]
            if q < 0:
                l = 1 / math.sqrt(dx * dx + dy * dy + dz * dz)
                ciel(dx * l, dy * l, dz * l, dlune, ci)
                for c in range(3):
                    image[y, x, c] = ci[c]
                profil[y, x, 0] = 9000.
                profil[y, x, 1] = profil[y, x, 2] = profil[y, x, 3] = 0
                continue
            a, b, c_ = T[q, 0], T[q, 1], T[q, 2]
            z = 1 / IZ[y, x]
            u, v = B[y, x, 0] * P[a, 2] * z, B[y, x, 1] * P[b, 2] * z
            w = 1 - u - v
            px, py, pz = u * (V0[a, 0] + (V1[a, 0] - V0[a, 0]) * s) + v * (V0[b, 0] + (V1[b, 0] - V0[b, 0]) * s) + w * (V0[c_, 0] + (V1[c_, 0] - V0[c_, 0]) * s), u * (V0[a, 1] + (V1[a, 1] - V0[a, 1]) * s) + v * (V0[b, 1] + (V1[b, 1] - V0[b, 1]) * s) + w * (V0[c_, 1] + (V1[c_, 1] - V0[c_, 1]) * s), u * (V0[a, 2] + (V1[a, 2] - V0[a, 2]) * s) + v * (V0[b, 2] + (V1[b, 2] - V0[b, 2]) * s) + w * (V0[c_, 2] + (V1[c_, 2] - V0[c_, 2]) * s)
            nx, ny, nz = u * N[a, 0] + v * N[b, 0] + w * N[c_, 0], u * N[a, 1] + v * N[b, 1] + w * N[c_, 1], u * N[a, 2] + v * N[b, 2] + w * N[c_, 2]
            cr, cv, cb = u * C[a, 0] + v * C[b, 0] + w * C[c_, 0], u * C[a, 1] + v * C[b, 1] + w * C[c_, 1], u * C[a, 2] + v * C[b, 2] + w * C[c_, 2]
            r0, r1, r2 = u * R[a, 0] + v * R[b, 0] + w * R[c_, 0], u * R[a, 1] + v * R[b, 1] + w * R[c_, 1], u * R[a, 2] + v * R[b, 2] + w * R[c_, 2]
            mat = M[a]
            l = 1 / math.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
            nx, ny, nz = nx * l, ny * l, nz * l
            dist = math.sqrt(dx * dx + dy * dy + dz * dz) * z
            l = -z / dist
            vx, vy, vz = dx * l, dy * l, dz * l            # vers l'œil
            nv = nx * vx + ny * vy + nz * vz
            if nv < 0:
                nx, ny, nz, nv = -nx, -ny, -nz, -nv
            rug, f0, duvet, perce, metal = .8, .035, 0., 0., 0.
            e0 = e1 = e2 = 0.
            wr = wv = wb = 0.          # enveloppement de la lumière, par couleur : la peau laisse passer le rouge
            pixel = z / kx
            fin = min(max(1.5 - pixel * 900, 0.), 1.)       # le détail fin s'efface quand il devient plus petit qu'un pixel
            graine = _hache(x, y, int(glob[7]))
            if mat in (PLANCHE, PAVE, BOIS, MUR, TOIT, PIERRE):
                # une image posée à plat sur la face la plus tournée vers nous, dans le repère de l'objet
                an, bn, cn = abs(nx), abs(ny), abs(nz)
                k = 0
                ech = 1.
                sombre = 1.
                if mat == PLANCHE:
                    i = math.floor(r0 / .215)
                    j = math.floor(r1 / 3.4 + _hache(int(i), 3, 1))
                    f = r0 / .215 - i
                    bord = min(f, 1 - f) * .215
                    bout = r1 / 3.4 + _hache(int(i), 3, 1) - j
                    bord = min(bord, min(bout, 1 - bout) * 3.4)
                    al = _hache(int(i), int(j), 5)
                    U, VV = (f * .215 + al * 7) / 1.6, (r1 + al * 13) / 1.6
                    sombre = min(max((bord - .0025) / .004, .10), 1.) * (.62 + .55 * al)
                    nx += (al - .5) * .035 + (.35 if f < .03 else -.35 if f > .97 else 0) * fin
                    ech = 1.6
                elif mat == PAVE:
                    U, VV, k, ech = r0 / 2.6, r1 / 2.6, 1, 2.6
                else:
                    ech, k = (1.3, 0) if mat == BOIS else (2.4, 2) if mat == MUR else (2.2, 3) if mat == TOIT else (1.7, 2)
                    if cn > an and cn > bn:
                        U, VV = r0 / ech, r1 / ech
                    elif an > bn:
                        U, VV = r1 / ech, r2 / ech
                    else:
                        U, VV = r0 / ech, r2 / ech
                    if mat == TOIT:
                        VV = math.sqrt(r1 * r1 + r2 * r2) / ech
                cote = tcote[k]
                lod = math.log2(max(pixel / max(nv, .15) * cote / ech, 1e-3)) + .2
                lire_texture(tex, tdeb[k], cote, U, VV, lod, t6)
                moy = .333 * (t6[0] + t6[1] + t6[2])
                if mat == MUR:                         # enduit : on ne garde du relief qu'une ombre
                    f = .55 + .9 * moy * (.7 + .6 * bruit(r0 * 1.7, r1 * 1.7, r2 * 1.7))
                    cr, cv, cb = cr * f, cv * f, cb * f
                    t6[4], t6[5] = .5 + (t6[4] - .5) * .5, .5 + (t6[5] - .5) * .5
                else:
                    cr, cv, cb = cr * t6[0] * 2, cv * t6[1] * 2, cb * t6[2] * 2
                cr, cv, cb = cr * sombre, cv * sombre, cb * sombre
                rug = .35 + .6 * t6[3]
                if mat in (PLANCHE, PAVE):             # le quai est mouillé par endroits
                    eau = min(max((bruit(px * .45 + 3, py * .45, .5) * .65 + bruit(px * 1.9, py * 1.9, 4.5) * .35 - .46) * 6, 0.), 1.) * sombre
                    rug = rug * (1 - eau) + .13 * eau
                    f = 1 - .45 * eau
                    cr, cv, cb = cr * f, cv * f, cb * f
                    t6[4], t6[5] = .5 + (t6[4] - .5) * (1 - .75 * eau), .5 + (t6[5] - .5) * (1 - .75 * eau)
                    f0 = .045
                su, sv = (t6[4] - .5) * 1.7, (t6[5] - .5) * 1.7
                if mat == PLANCHE and dist < 6.:       # de près : le fil du bois, creusé par les pas et le sel, et ses fentes
                    k_ = (1 - dist / 6.) * fin
                    u_ = r0 * 210 + 5 * bruit(r0 * 7, r1 * 2.1, al * 9)
                    h = bruit(u_, r1 * 7, al * 31) * .7 + bruit(u_ * 2.7, r1 * 15, al * 17) * .3
                    g = bruit(u_ + .4, r1 * 7, al * 31) * .7 + bruit(u_ * 2.7 + .4, r1 * 15, al * 17) * .3
                    nx -= (g - h) * 1.5 * k_ * (1 - .6 * eau)
                    f = 1 + (h - .5) * .75 * k_
                    c_f = bruit(r0 * 31 + 3 * bruit(r0 * 4, r1 * 1.3, al * 5), r1 * 1.4, al * 23)
                    f *= 1 - .82 * min(max((c_f - .83) * 22, 0.), 1.) * k_
                    cr, cv, cb = cr * f, cv * f, cb * f
                if cn > an and cn > bn:
                    nx += su
                    ny -= sv
                elif an > bn:
                    ny += su
                    nz -= sv
                else:
                    nx += su
                    nz -= sv
            elif mat == PEAU or mat == MARQUE:
                g = bruit(r0 * 34, r1 * 34, r2 * 34)
                f = .90 + .16 * g
                cr, cv, cb = cr * f, cv * f * (.97 + .05 * g), cb * f * (.96 + .06 * g)
                h = bruit(r0 * 900, r1 * 900, r2 * 900) - .5
                nx, ny, nz = nx + h * .10 * fin, ny + (bruit(r1 * 900, r2 * 900, r0 * 900) - .5) * .10 * fin, nz + h * .06 * fin
                rug, f0, duvet = .47 + .12 * g, .030, .06
                wr, wv, wb = .24, .12, .08
            elif mat in (TOILE, LAINE):
                g = bruit(r0 * 9, r1 * 9, r2 * 9) * .6 + bruit(r0 * 31, r1 * 31, r2 * 31) * .4
                f = .74 + .5 * g
                k = 2300. if mat == TOILE else 1100.
                # les plis que le corps donne au tissu : longs de haut en bas, serrés en travers
                u_, v_, w_ = r0 * 12 + 3 + r2 * 1.5, r1 * 12, r2 * 3.1
                h = bruit(u_, v_, w_)
                l = .60 if mat == TOILE else .42
                nx, ny, nz = nx - (bruit(u_ + .2, v_, w_) - h) * 5 * l, ny - (bruit(u_, v_ + .2, w_) - h) * 5 * l, nz - (bruit(u_, v_, w_ + .2) - h) * 2 * l
                f *= .80 + .36 * h
                tis = math.sin(r2 * k) * math.sin((r0 + r1) * k)
                f *= 1 + .16 * tis * fin
                cr, cv, cb = cr * f, cv * f, cb * f
                nx, ny, nz = nx + .10 * tis * fin, ny + .08 * math.sin(r2 * k) * fin, nz + .10 * math.sin((r0 + r1) * k) * fin
                gr = (bruit(r0 * 26, r1 * 26, r2 * 13) - .5) * .30
                nx, ny = nx + gr, ny - gr
                rug, f0, duvet, perce = .86, .03, .30 if mat == LAINE else .14, .12
                wr = wv = wb = .12
            elif mat == CUIR:
                g = bruit(r0 * 55, r1 * 55, r2 * 55)
                f = .7 + .6 * bruit(r0 * 8, r1 * 8, r2 * 8)
                cr, cv, cb = cr * f, cv * f, cb * f
                nx, ny, nz = nx + (g - .5) * .28, ny - (g - .5) * .2, nz + (g - .5) * .2
                rug, f0 = .42 + .2 * g, .045
            elif mat == CHEVEU:
                g = bruit(r0 * 330, r1 * 330, r2 * 16)
                f = .55 + .9 * g
                cr, cv, cb = cr * f, cv * f, cb * f
                nx, ny = nx + (g - .5) * .7 * (.35 + .65 * fin), ny + (bruit(r1 * 330, r0 * 330, r2 * 16) - .5) * .7 * (.35 + .65 * fin)
                rug, f0, duvet = .58, .035, .16
                wr = wv = wb = .25
            elif mat == OEIL:
                l = 1 / math.sqrt(r0 * r0 + r1 * r1 + r2 * r2 + 1e-12)
                g = r0 * l
                if g > .981:                                 # pupille, iris, blanc
                    cr = cv = cb = .004
                elif g > .925:
                    f = .55 + 1.1 * bruit(math.atan2(r1, r2) * 9, g * 30, 1.) - (.6 if g < .937 else 0)
                    cr, cv, cb = cr * f, cv * f, cb * f
                else:
                    cr, cv, cb = .58, .53, .50
                rug, f0 = .07, .05
                wr, wv, wb = .3, .2, .2
            elif mat == VOILE:
                S_ = noms.shape[0]
                i, j = min(max(int(r1 * S_), 0), S_ - 1), min(max(int(r0 * noms.shape[1]), 0), noms.shape[1] - 1)
                encre = noms[i, j, 0] / 255 * glob[3]
                g = noms[i, j, 1] / 255 * glob[4] * min(max((.92 - abs(nz)) / .35, .04), 1.)          # un pli couché cache la lumière à son voisin
                f = .86 + .2 * bruit(r0 * 60, r1 * 80, 1.) + .05 * math.sin(r0 * 41 * 12.566) * fin
                lais = abs((r0 * 9) % 1 - .5) * 2               # les coutures des laizes
                f *= 1 - .22 * (lais > .985)
                cr, cv, cb = cr * f * (1 - .93 * encre), cv * f * (1 - .93 * encre), cb * f * (1 - .88 * encre)
                e0, e1, e2 = cr * g * 1.9, cv * g * 1.0, cb * g * .36          # chaque lanterne éclaire la toile autour d'elle
                rug, perce = .9, .55
                wr = wv = wb = .25
            elif mat == PAPIER:
                f = (.55 + .75 * math.exp(-(r2 + .25) ** 2 * 3.2)) * (1 - .35 * (abs((r0 * 8) % 1 - .5) > .46)) * (.9 + .2 * bruit(r0 * 9, r2 * 5, r1))
                e0, e1, e2 = cr * f * glob[4], cv * f * f * glob[4], cb * f * f * f * glob[4]
                cr, cv, cb = cr * .5, cv * .4, cb * .3
            elif mat == FLAMME:
                f = glob[4] * (.9 + .2 * math.sin(temps * 17 + r1 * 40))
                e0, e1, e2 = 5.2 * f, 2.5 * f * (.8 + .5 * r2), .55 * f * (.7 + .8 * r2)
                cr = cv = cb = 0
            elif mat == VERRE:
                d2 = r0 * r0 + r1 * r1 + (r2 * .8) ** 2
                f = (.16 + .95 * math.exp(-d2 / .0065)) * glob[4] * (.8 + .4 * bruit(r0 * 40, r1 * 40, r2 * 22))
                e0, e1, e2 = cr * f, cv * f, cb * f
                cr = cv = cb = .02
                rug = .12
            elif mat == FENETRE:
                i, j = r0 - math.floor(r0), r1 - math.floor(r1)
                plomb = min(min(i, 1 - i), min(j, 1 - j))
                f = (.55 + .8 * _hache(int(math.floor(r0)), int(math.floor(r1)), int(r2 * 97))) * (.5 + .7 * math.exp(-((r1 % 6) - 2.) ** 2 * .12)) * (1. if plomb > .07 else .05)
                e0, e1, e2 = cr * f * glob[4], cv * f * glob[4], cb * f * glob[4]
                cr = cv = cb = .03
                rug = .15
            elif mat == METAL:
                f = .6 + .7 * bruit(r0 * 30, r1 * 30, r2 * 30)
                cr, cv, cb = cr * f, cv * f, cb * f
                rug, metal = .33 + .25 * bruit(r0 * 70, r1 * 70, r2 * 70), 1.
            elif mat == CORDE:
                f = math.sin(r0 * 92 + r1 * 6.2832 * 1.)          # trois torons, leurs creux, leurs fils
                k = .30 + .85 * math.sqrt(abs(f)) * (.72 + .56 * bruit(r0 * 420 + r1 * 30, r1 * 46, 2.))
                cr, cv, cb = cr * k, cv * k, cb * k
                f = math.cos(r0 * 92 + r1 * 6.2832) * (1 if f > 0 else -1)
                nx, ny, nz = nx + .55 * f * fin, ny, nz + .35 * f * fin
                rug, duvet = .9, .2
            elif mat == LIQUIDE:
                # un pas fait partir le rond du bord, un coup le fait partir du milieu
                ra = math.sqrt(r0 * r0 + r1 * r1) + 1e-5
                g = 0.
                pl = 150. if r2 < .2 else 62.             # une coupe a des rides plus serrées qu'une marmite
                ag = glob[0]
                if ag < 2.2:
                    g += math.sin(ra * pl - ag * 19) * math.exp(-ag * 1.6) * (ra * pl < ag * 19 + 1)
                ag = glob[1]
                if ag < 2.6:
                    g += .7 * math.sin(ra * pl * .9 + ag * 15) * math.exp(-ag * 1.3)
                nx, ny = nx + r0 / ra * g * .38, ny + r1 / ra * g * .38
                # les lanternes au-dessus s'y reflètent : la pente du rond les attrape
                f = 1 / math.sqrt(nx * nx + ny * ny + nz * nz)
                d2 = max((nx * vx + ny * vy + nz * vz) * f, 0.)
                f = min(max((2 * d2 * nz * f - vz - .34) / .22, 0.), 1.)
                f = f * f * (3 - 2 * f) * (.05 + .95 * (1 - d2) ** 5) * .75
                e0, e1, e2 = f, f * .60, f * .26
                rug, f0 = .06, .05
            elif mat == FEUILLE:
                f = .5 + 1. * _hache(int(r0 * 50), int(r1 * 50), int(r2 * 50))
                cr, cv, cb = cr * f, cv * f, cb * f
                rug, perce = .55, .5
            elif mat == FAIENCE:
                rug, f0 = .22, .05
            elif mat == TITAN:                                   # de loin : des écailles, des plis, et l'eau qui les vernit près de la mer
                g = bruit(r0 * .55, r1 * .55, r2 * .55) * .6 + bruit(r0 * 1.7, r1 * 1.7, r2 * 1.7) * .4
                f = .55 + .9 * g
                h = min(max((glob[5] + 5.5 - pz) / 4.5, 0.), 1.)
                cr, cv, cb = cr * f * (1 - .45 * h), cv * f * (1 - .45 * h), cb * f * (1 - .42 * h)
                nx, ny, nz = nx + (bruit(r0 * 1.7, r1 * 1.7, r2 * 1.7) - .5) * .8, ny + (bruit(r1 * 1.7, r2 * 1.7, r0 * 1.7) - .5) * .8, nz + (g - .5) * .5
                rug, f0 = .82 - .52 * h, .04
            elif mat == CHUTE:
                rug, f0, perce = .35, .05, .75
                wr = wv = wb = .5
            elif mat == PRUNELLE:                                # l'œil d'Oréa : r0 dit de combien on s'écarte du regard
                g = math.acos(min(max(r0, -1.), 1.))
                a_ = math.atan2(r2, r1)
                if g < .22:
                    cr = cv = cb = .002
                elif g < .62:
                    f = (.45 + .9 * bruit(a_ * 11, g * 9, 2.) + .35 * bruit(a_ * 31, g * 5, 7.)) * (1 - .75 * min(max((g - .50) / .12, 0.), 1.)) * (.55 + 1.5 * (g - .22))
                    cr, cv, cb = .62 * f, .255 * f, .035 * f
                else:
                    cr, cv, cb = .020, .014, .010
                e0, e1, e2 = cr * .15, cv * .15, cb * .15
                # la voile et ses trois cents lanternes, toutes petites au fond de l'œil
                f = 2 * (nx * vx + ny * vy + nz * vz)
                lx, ly, lz = foyers[0, 0] - px, foyers[0, 1] - py, foyers[0, 2] - pz
                l = 1 / math.sqrt(lx * lx + ly * ly + lz * lz)
                f = ((f * nx - vx) * lx + (f * ny - vy) * ly + (f * nz - vz) * lz) * l
                f = min(max((f - .982) / .012, 0.), 1.) * (1 + .25 * math.sin(temps * 2.3) * min(glob[2], 1.)) * 2.6
                e0, e1, e2 = e0 + f, e1 + f * .62, e2 + f * .27
                rug, f0 = .11, .09
            elif mat == EAU:
                # houle courte, cassée par le pas ; après l'arrêt, un miroir
                amp = glob[2]
                h1 = (bruit(px * .55 + temps * .35, py * .55, temps * .22) - .5) * .30 + (bruit(px * 1.9 - temps * .7, py * 1.9 + temps * .3, temps * .6) - .5) * .17
                h2 = (bruit(px * .5, py * .6 + temps * .4, 9 + temps * .2) - .5) * .30 + (bruit(px * 2.1 + temps * .6, py * 1.8, 5 + temps * .7) - .5) * .17
                pl = math.exp(-dist * .006)
                nx, ny, nz = h1 * amp * pl, h2 * amp * pl, 1.
                cr, cv, cb = .004, .010, .016
                rug, f0 = .05 + .10 * amp, .03
            else:
                rug = .7
            l = 1 / math.sqrt(nx * nx + ny * ny + nz * nz)
            nx, ny, nz = nx * l, ny * l, nz * l
            nv = max(nx * vx + ny * vy + nz * vz, .02)
            if metal:
                fr, fv, fb = cr, cv, cb
                cr = cv = cb = 0.
            else:
                fr = fv = fb = f0
            al = rug * rug
            a2 = al * al
            sr = sv_ = sb = 0.
            dr = dv = db = 0.
            # ---- la lune, puis la voile, puis les lampes proches
            n_cell = -1
            i, j, k = int((px - gorig[0]) / gpas), int((py - gorig[1]) / gpas), int((pz - gorig[2]) / gpas)
            deb = end = 0
            if 0 <= i < gdim[0] and 0 <= j < gdim[1] and 0 <= k < gdim[2]:
                n_cell = (i * gdim[1] + j) * gdim[2] + k
                deb, end = gdeb[n_cell], gdeb[n_cell + 1]
            nf = len(foyers)
            for li in range(1 + nf + end - deb):
                if li == 0:
                    lx, ly, lz = dlune[0], dlune[1], dlune[2]
                    nl = nx * lx + ny * ly + nz * lz
                    if nl <= -.45 and perce == 0:
                        continue
                    om = eclaire(Olune, Alune, px + nx * .02, py + ny * .02, pz + nz * .02, .10, .02, graine)
                    om *= 2.2 if mat == TITAN else 1.
                    ir, iv, ib = clune[0] * om, clune[1] * om, clune[2] * om
                    a2l = a2
                elif li <= nf:
                    if mat == VOILE or mat == PAPIER:
                        continue
                    L = foyers[li - 1]
                    lx, ly, lz = L[0] - px, L[1] - py, L[2] - pz
                    d2 = lx * lx + ly * ly + lz * lz
                    l = 1 / math.sqrt(d2)
                    lx, ly, lz = lx * l, ly * l, lz * l
                    if li == 1:
                        ov = eclaire(Ovoile, Avoile, px + nx * .03, py + ny * .03, pz + nz * .03, .22, .05, graine)
                    f = ov / (d2 + 9) * (900. if mat == TITAN and d2 > 90000 else 9. if mat == PRUNELLE else 1.)          # la fête dore la joue d'Oréa : une lampe pour elle seule
                    ir, iv, ib = L[4] * f, L[5] * f, L[6] * f
                    a2l = min(a2 + .02, 1.)
                else:
                    L = lampes[gliste[deb + li - 1 - nf]]
                    lx, ly, lz = L[0] - px, L[1] - py, L[2] - pz
                    d2 = lx * lx + ly * ly + lz * lz
                    if d2 > L[3] * L[3]:
                        continue
                    l = 1 / math.sqrt(d2 + 1e-6)
                    lx, ly, lz = lx * l, ly * l, lz * l
                    f = 1 - d2 / (L[3] * L[3])
                    f = f * f / (d2 + L[7] * L[7])
                    ir, iv, ib = L[4] * f, L[5] * f, L[6] * f
                    f = L[7] * l
                    a2l = min(a2 + .25 * f * f, 1.)
                nl = nx * lx + ny * ly + nz * lz
                p_ = max(nl, 0.)
                dr += ir * (max((nl + wr) / ((1 + wr) * (1 + wr)), 0.) + perce * max(-nl, 0.))
                dv += iv * (max((nl + wv) / ((1 + wv) * (1 + wv)), 0.) + perce * max(-nl, 0.) * .72)
                db += ib * (max((nl + wb) / ((1 + wb) * (1 + wb)), 0.) + perce * max(-nl, 0.) * .5)
                if p_ > 0:
                    hx, hy, hz = lx + vx, ly + vy, lz + vz
                    l = 1 / math.sqrt(hx * hx + hy * hy + hz * hz + 1e-9)
                    nh = max((nx * hx + ny * hy + nz * hz) * l, 0.)
                    vh = max((vx * hx + vy * hy + vz * hz) * l, 0.)
                    f = nh * nh * (a2l - 1) + 1
                    D = a2l / (3.1416 * f * f) * (a2 / a2l) ** .5
                    G = .5 / (p_ * math.sqrt(nv * nv * (1 - a2) + a2) + nv * math.sqrt(p_ * p_ * (1 - a2) + a2) + 1e-5)
                    F = (1 - vh) ** 5
                    f = min(D * G, 60.) * p_
                    sr += ir * f * (fr + (1 - fr) * F)
                    sv_ += iv * f * (fv + (1 - fv) * F)
                    sb += ib * f * (fb + (1 - fb) * F)
                    if duvet:
                        f = duvet * (1 - nv) ** 3 * p_ * .6
                        dr += ir * f
                        dv += iv * f
                        db += ib * f
            # ---- le ciel au-dessus, le bois éclairé au-dessous
            f = .5 + .5 * nz
            ar, av, ab = ambiant[0, 0] * (1 - f) + ambiant[1, 0] * f, ambiant[0, 1] * (1 - f) + ambiant[1, 1] * f, ambiant[0, 2] * (1 - f) + ambiant[1, 2] * f
            k = (1 - nv) ** 4 * .5 * (1 - rug) + f0
            # ce qui est direct d'un côté, ce qui vient de partout de l'autre : l'occlusion ne touche que le second
            image[y, x, 0] = cr * dr / 3.1416 + sr + e0
            image[y, x, 1] = cv * dv / 3.1416 + sv_ + e1
            image[y, x, 2] = cb * db / 3.1416 + sb + e2
            profil[y, x, 0] = z
            profil[y, x, 1] = cr * ar + (fr if metal else k) * ar
            profil[y, x, 2] = cv * av + (fv if metal else k) * av
            profil[y, x, 3] = cb * ab + (fb if metal else k) * ab
            if mat == EAU:
                profil[y, x, 0] = -z
                profil[y, x, 1], profil[y, x, 2] = nx, ny
                profil[y, x, 3] = .02 + .98 * (1 - nv) ** 5


@nb.njit(parallel=True, **opt)
def occlusion(prof, kx, occ):
    """Creux et contacts, à demi-taille, d'après la seule profondeur."""
    H, W = occ.shape
    for y in nb.prange(H):
        for x in range(W):
            Y, X = min(y * 2, prof.shape[0] - 1), min(x * 2, prof.shape[1] - 1)
            z = abs(prof[Y, X, 0])
            if z > 200:
                occ[y, x] = 1
                continue
            g = ((x * 7 + y * 13) % 16) / 16 * 6.2832
            s = 0.
            for i in range(14):
                r = (i + .6) / 14
                R_ = .55 * r
                rp = min(R_ * kx / z, 90.)
                a = g + i * 2.39996
                p, q = int(X + rp * math.cos(a)), int(Y + rp * math.sin(a))
                if p < 0 or q < 0 or p >= prof.shape[1] or q >= prof.shape[0]:
                    continue
                # un point et son opposé : sur un plan, leurs écarts s'annulent
                p2, q2 = min(max(2 * X - p, 0), prof.shape[1] - 1), min(max(2 * Y - q, 0), prof.shape[0] - 1)
                e = z - abs(prof[q, p, 0])
                e2 = z - abs(prof[q2, p2, 0])
                e = e if e < R_ * 2.2 else 0.
                e2 = e2 if e2 < R_ * 2.2 else 0.
                f = (e + e2) * .5 / (R_ + .01)
                s += min(max(f - .03, 0.), 1.)
            occ[y, x] = max(1 - s / 14 * 2.1, .12)


@nb.njit(parallel=True, **opt)
def lisser_occ(occ, prof, out):
    H, W = occ.shape
    for y in nb.prange(H):
        for x in range(W):
            z = abs(prof[min(y * 2, prof.shape[0] - 1), min(x * 2, prof.shape[1] - 1), 0])
            s = t = 0.
            for j in range(-2, 3):
                for i in range(-2, 3):
                    q, p = min(max(y + j, 0), H - 1), min(max(x + i, 0), W - 1)
                    w = 1 / (1 + abs(abs(prof[min(q * 2, prof.shape[0] - 1), min(p * 2, prof.shape[1] - 1), 0]) - z) * 40 / max(z, .5))
                    s += occ[q, p] * w
                    t += w
            out[y, x] = s / t


@nb.njit(parallel=True, **opt)
def reunir(image, prof, occ, reflet, o, Rc, kx, lampes, foyers, brume, glob, halo_w, sortie):
    """Ambiance, reflets de l'eau, brume, et le halo des lampes dans la brume (calculé au quart)."""
    H, W = prof.shape[:2]
    h4, w4 = (H + 3) // 4 + 1, (W + 3) // 4 + 1
    halo = np.zeros((h4, w4, 3), np.float32)
    loin = np.empty((h4, w4), np.float32)
    for y in nb.prange(h4):
        for x in range(w4):
            X, Y = min(x * 4, W - 1), min(y * 4, H - 1)
            loin[y, x] = abs(prof[Y, X, 0])
            rx, ry_ = (X + .5 - W / 2) / kx, (H / 2 - Y - .5) / kx
            dx, dy, dz = Rc[0, 0] * rx + Rc[1, 0] * ry_ + Rc[2, 0], Rc[0, 1] * rx + Rc[1, 1] * ry_ + Rc[2, 1], Rc[0, 2] * rx + Rc[1, 2] * ry_ + Rc[2, 2]
            l = 1 / math.sqrt(dx * dx + dy * dy + dz * dz)
            D = min(abs(prof[Y, X, 0]) / l, 300.)
            dx, dy, dz = dx * l, dy * l, dz * l
            for q in range(len(lampes) + len(foyers)):
                L = lampes[q] if q < len(lampes) else foyers[q - len(lampes)]
                ax, ay, az = L[0] - o[0], L[1] - o[1], L[2] - o[2]
                b = ax * dx + ay * dy + az * dz
                d2 = max(ax * ax + ay * ay + az * az - b * b, 0.) + (.03 if q < len(lampes) else 6.)
                lim = 400. if q < len(lampes) else 12000.
                if b < -6 or d2 > lim:
                    continue
                r = math.sqrt(d2)
                f = (math.atan((D - b) / r) + math.atan(b / r)) / r
                f *= brume[3] * halo_w * (1. if q < len(lampes) else .0007) * (1 - d2 / lim) ** 2          # s'éteint sans bord
                for c in range(3):
                    halo[y, x, c] += L[4 + c] * f
    for y in nb.prange(H):
        for x in range(W):
            z = prof[y, x, 0]
            oc = occ[min(y // 2, occ.shape[0] - 1), min(x // 2, occ.shape[1] - 1)]
            u, v = x / 4, y / 4
            i, j = int(u), int(v)
            u, v = u - i, v - j
            # le halo est calculé au quart : on ne mélange que des voisins à la même distance, sinon il bave en escalier
            w0, w1, w2, w3 = (1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v
            g = 12 / max(abs(z), .5)
            w0 = (w0 + .02) / (1 + abs(loin[j, i] - abs(z)) * g)
            w1 = (w1 + .02) / (1 + abs(loin[j, i + 1] - abs(z)) * g)
            w2 = (w2 + .02) / (1 + abs(loin[j + 1, i] - abs(z)) * g)
            w3 = (w3 + .02) / (1 + abs(loin[j + 1, i + 1] - abs(z)) * g)
            g = 1 / (w0 + w1 + w2 + w3)
            f = 1 - math.exp(-min(abs(z), 150. + max(abs(z) - 150., 0.) * .085) * brume[4])          # l'air du large est plus clair que celui du port
            direct = .55 + .45 * oc
            for c in range(3):
                if z < 0:          # l'eau : le reflet, étiré par la houle
                    k = prof[y, x, 3]
                    am = min(1100 / (-z + 4), 190.)
                    s = 0.
                    for t in range(7):
                        e = (t - 3) * .09 * glob[2]
                        p, q = x + prof[y, x, 1] * am * .8, y + (prof[y, x, 2] * .9 + abs(prof[y, x, 1]) * .3 + e) * am * .55
                        p_, q_ = min(max(int(p * reflet.shape[1] / W), 0), reflet.shape[1] - 1), min(max(int(q * reflet.shape[0] / H), 0), reflet.shape[0] - 1)
                        s += reflet[q_, p_, c] / 7
                    val = image[y, x, c] + s * min(k * 1.5 + .05, 1.)
                else:
                    val = image[y, x, c] * (direct if z < 8000 else 1) + prof[y, x, 1 + c] * oc
                h = (halo[j, i, c] * w0 + halo[j, i + 1, c] * w1 + halo[j + 1, i, c] * w2 + halo[j + 1, i + 1, c] * w3) * g
                sortie[y, x, c] = val * (1 - f * (z < 8000)) + brume[c] * f * (z < 8000) + h


@nb.njit(parallel=True, **opt)
def souffler(im, prof, B, lum, kx, temps):
    """Vapeur, haleine, fumée, poussière : des boules molles, de la plus loin à la plus proche, coupées en douceur par ce qu'elles touchent.
    B : x et y à l'écran, distance, rayon, densité, genre, graine."""
    H, W = prof.shape[:2]
    for y in nb.prange(H):
        for q in range(len(B)):
            cx, cy, zc, r, dens, genre, gr = B[q]
            rp = max(r * kx / zc, .8)
            dy = (y + .5 - cy) / rp
            if abs(dy) >= 1:
                continue
            for x in range(max(int(cx - rp), 0), min(int(cx + rp) + 1, W - 1) + 1):
                dx = (x + .5 - cx) / rp
                d2 = dx * dx + dy * dy
                if d2 >= 1:
                    continue
                e = (abs(prof[y, x, 0]) - zc) / r * .5 + .5
                if e <= 0:
                    continue
                k = dens * (1 - d2) ** 2 * min(e, 1.)
                if genre != 1:
                    n = bruit(dx * 1.7 + gr, dy * 1.7 + temps * .7, gr * 3.1) * .62 + bruit(dx * 4.3 - gr, dy * 4.3 + temps * 1.1, gr) * .38
                    k *= min(max((n - .30) * 2.6, 0.), 1.5) if genre == 2 else min(.62 + .8 * max(n - .30, 0.), 1.1)       # la poussière fait des paquets, la vapeur des voiles
                k = min(k, .95)
                perte = .7 if genre == 1 or genre == 2 else .3        # une goutte d'eau rend la lumière, elle ne noircit pas ce qui est derrière
                for c in range(3):
                    im[y, x, c] = im[y, x, c] * (1 - k * perte) + lum[q, c] * k


@nb.njit(parallel=True, **opt)
def objectif(im, prof, net, ouverture, sortie):
    """Mise au point : chaque pixel ramasse ce que les pixels flous autour de lui étalent sur lui."""
    H, W = prof.shape[:2]
    n = 40
    for y in nb.prange(H):
        for x in range(W):
            z = abs(prof[y, x, 0])
            c0 = min(abs(z - net) / z * ouverture, 22.)
            rm = c0
            for q in range(8):                # un voisin proche et flou déborde sur nous
                a = q * .785
                for d in (6., 14.):
                    p_, q_ = min(max(int(x + d * math.cos(a)), 0), W - 1), min(max(int(y + d * math.sin(a)), 0), H - 1)
                    zz = abs(prof[q_, p_, 0])
                    if zz < z:
                        cc = min(abs(zz - net) / zz * ouverture, 22.)
                        if cc > d * .7:
                            rm = max(rm, cc)
            if rm < .7:
                for c in range(3):
                    sortie[y, x, c] = im[y, x, c]
                continue
            g = _hache(x, y, 3) * 6.2832
            s0, s1, s2, t = im[y, x, 0], im[y, x, 1], im[y, x, 2], 1.
            for i in range(n):
                r = rm * math.sqrt((i + .5) / n)
                a = g * .35 + i * 2.39996
                p_, q_ = int(x + r * math.cos(a) + .5), int(y + r * math.sin(a) + .5)
                if p_ < 0 or q_ < 0 or p_ >= W or q_ >= H:
                    continue
                zz = abs(prof[q_, p_, 0])
                cc = min(abs(zz - net) / zz * ouverture, 22.)
                if zz > z * 1.02:
                    cc = min(cc, c0)          # le fond ne bave pas sur le devant net
                w = min(max(cc - r + 1, 0.), 1.)
                s0 += im[q_, p_, 0] * w
                s1 += im[q_, p_, 1] * w
                s2 += im[q_, p_, 2] * w
                t += w
            sortie[y, x, 0], sortie[y, x, 1], sortie[y, x, 2] = s0 / t, s1 / t, s2 / t


@nb.njit(parallel=True, **opt)
def developper(im, lueur, expo, grain, graine, sortie):
    """Lueur, courbe de pellicule, partage chaud et froid, vignettage de l'objectif, grain."""
    H, W = im.shape[:2]
    for y in nb.prange(H):
        for x in range(W):
            dx, dy = (x / W - .5) * 2, (y / H - .5) * 2 * H / W
            vi = 1 / (1 + .16 * (dx * dx + dy * dy)) ** 2
            r, v, b = (im[y, x, 0] * .93 + lueur[y, x, 0] * .07) * expo * vi, (im[y, x, 1] * .93 + lueur[y, x, 1] * .07) * expo * vi, (im[y, x, 2] * .93 + lueur[y, x, 2] * .07) * expo * vi
            m = max(r, v, b, 1e-6)
            # la courbe s'applique au plus fort des trois, puis un peu à chacun : une flamme reste ambre
            f = (m * (2.51 * m + .03)) / (m * (2.43 * m + .59) + .14) / m
            g = (_hache(x, y, graine) + _hache(x, y, graine + 7) - 1) * grain
            for c, q in enumerate((r, v, b)):
                seul = (q * (2.51 * q + .03)) / (q * (2.43 * q + .59) + .14)
                val = min(max(.62 * q * f + .38 * seul, 0.), 1.)
                val = 12.92 * val if val <= .0031308 else 1.055 * val ** (1 / 2.4) - .055
                sortie[y, x, c] = int(min(max(val + g * (.35 + val * (1 - val) * 2), 0.), 1.) * 255 + .5)


def lueur(im, niveaux=5):
    """Ce que l'objectif étale autour des lumières."""
    from scipy.ndimage import uniform_filter
    H, W = im.shape[:2]
    a = np.minimum(im, 24.)
    tot, poids = np.zeros_like(im), 0
    for k in range(niveaux):
        h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
        if min(h, w) < 8:
            break
        a = (a[:h:2, :w:2] + a[1:h:2, :w:2] + a[:h:2, 1:w:2] + a[1:h:2, 1:w:2]) * .25
        b = uniform_filter(uniform_filter(a, (5, 5, 1)), (3, 3, 1))
        yy = np.minimum((np.arange(H) + .5) * b.shape[0] / H - .5, b.shape[0] - 1.001).clip(0)
        xx = np.minimum((np.arange(W) + .5) * b.shape[1] / W - .5, b.shape[1] - 1.001).clip(0)
        i, j = yy.astype(int), xx.astype(int)
        fy, fx = (yy - i)[:, None, None].astype(np.float32), (xx - j)[None, :, None].astype(np.float32)
        l0, l1 = b[i], b[np.minimum(i + 1, b.shape[0] - 1)]
        j1 = np.minimum(j + 1, b.shape[1] - 1)
        tot += ((l0[:, j] * (1 - fx) + l0[:, j1] * fx) * (1 - fy) + (l1[:, j] * (1 - fx) + l1[:, j1] * fx) * fy)
        poids += 1
    return tot / max(poids, 1)


def textures(dossiers, cote=1024):
    """Range couleur, rugosité et pente de chaque matière, avec toutes ses tailles réduites."""
    from PIL import Image
    bloc, debut = [], []
    n = 0
    for couleur, rug, normale in dossiers:
        c = (np.asarray(Image.open(couleur).convert("RGB").resize((cote, cote), Image.LANCZOS), np.float32) / 255) ** 2.2
        r = np.asarray(Image.open(rug).convert("L").resize((cote, cote), Image.LANCZOS), np.float32)[..., None] / 255
        g = np.asarray(Image.open(normale).convert("RGB").resize((cote, cote), Image.LANCZOS), np.float32)[..., :2] / 255
        c = c / np.maximum(c.mean((0, 1)), 1e-4) * .22          # moyenne ramenée à une même valeur : la teinte vient du décor
        a = np.concatenate([np.clip(c, 0, 1), r, g], 2)
        debut.append(n)
        while True:
            bloc.append((a * 255 + .5).clip(0, 255).astype(np.uint8).ravel())
            n += bloc[-1].size
            if a.shape[0] <= 2:
                break
            a = (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) * .25
    return np.concatenate(bloc), np.array(debut, np.int64), np.array([cote] * len(debut), np.int64)


def grille(lampes, pas=2.5):
    """Pour chaque case du quai, les lampes qui l'atteignent."""
    if not len(lampes):
        return np.zeros(2, np.int64), np.zeros(1, np.int64), np.zeros(3), np.ones(3, np.int64), pas
    bas, haut = (lampes[:, :3] - lampes[:, 3:4]).min(0), (lampes[:, :3] + lampes[:, 3:4]).max(0)
    dim = np.maximum(np.ceil((haut - bas) / pas).astype(np.int64), 1)
    cases = [[] for _ in range(int(dim.prod()))]
    for q, L in enumerate(lampes):
        a, b = ((L[:3] - L[3] - bas) / pas).astype(int).clip(0), np.minimum(((L[:3] + L[3] - bas) / pas).astype(int), dim - 1)
        for i in range(a[0], b[0] + 1):
            for j in range(a[1], b[1] + 1):
                for k in range(a[2], b[2] + 1):
                    c = bas + (np.array([i, j, k]) + .5) * pas
                    d = np.maximum(np.abs(c - L[:3]) - pas / 2, 0)
                    if d @ d < L[3] ** 2:
                        cases[(i * dim[1] + j) * dim[2] + k].append(q)
    deb = np.r_[0, np.cumsum([len(c) for c in cases])].astype(np.int64)
    return deb, np.array([q for c in cases for q in c] or [0], np.int64), bas, dim, pas


def soleil(direction, centre, demi, cote):
    """Matrice d'une ombre à rayons parallèles : 3 × 4 vers (colonne, ligne, profondeur en mètres)."""
    f = -np.asarray(direction, float)
    r = np.cross([0, 0, 1.], f)
    r /= np.linalg.norm(r)
    h = np.cross(f, r)
    k = cote / (2 * demi)
    A = np.zeros((3, 4))
    A[0, :3], A[1, :3], A[2, :3] = r * k, h * k, f
    c = A[:, :3] @ np.asarray(centre, float)
    A[:, 3] = [cote / 2 - c[0], cote / 2 - c[1], -c[2]]
    return A


class Image3:
    """Assemble les maillages d'une image et la développe."""

    def __init__(self, tex, noms, W=1280, H=536):
        self.tex, self.noms, self.W, self.H = tex, noms, W, H
        self.fixe, self.ville, self.choix = None, [], None

    def decor(self, mailles, ville=()):
        """Ce qui ne bouge pas : rangé une fois. ville : ce qu'on ne dessine que s'il est en vue, ou assez près pour jeter son ombre."""
        self.fixe = self._coller(mailles)
        for m in ville:
            a, b = m["v"].min(0), m["v"].max(0)
            self.ville.append((self._coller([m]), (a + b) / 2, float(np.linalg.norm(b - a) / 2)))

    def _en_vue(self, oeil, f, demi, centre, ombre):
        """Les morceaux de ville utiles à cette image. Tant que le choix ne change pas, rien n'est recollé."""
        c = tuple(k for k, (_, m, r) in enumerate(self.ville) for d in [m - oeil] for z in [d @ f]
                  if (z > -r and np.linalg.norm(d - z * f) < max(z, 0) * math.tan(demi) + r / math.cos(demi)) or np.linalg.norm(m - centre) < ombre + r)
        if self.choix is None or self.choix[0] != c:
            self.choix = c, self._coller([self.fixe, *(self.ville[k][0] for k in c)])
        else:                                                      # l'eau du décor monte et descend entre deux images
            for q in ("v0", "v1"):
                self.choix[1][q][:len(self.fixe[q])] = self.fixe[q]
        return self.choix[1]

    @staticmethod
    def _coller(mailles):
        q = {k: [] for k in ("v0", "v1", "n", "c", "r", "m", "t")}
        n = 0
        for m in mailles:
            v0 = np.asarray(m["v0"] if "v0" in m else m["v"], np.float32)
            q["v0"].append(v0)
            q["v1"].append(np.asarray(m.get("v1", v0), np.float32))
            q["n"].append(np.asarray(m["n"], np.float32))
            q["c"].append(np.asarray(m["c"], np.float32))
            q["r"].append(np.asarray(m.get("r", v0), np.float32))
            q["m"].append(np.broadcast_to(np.asarray(m["m"], np.int64), len(v0)))
            q["t"].append(np.asarray(m["t"], np.int64) + n)
            n += len(v0)
        return {k: np.concatenate(v) for k, v in q.items()}

    def rendre(self, mailles, cam, lampes, foyers, temps, passes=3, eau=False, lune=(-.45, .62, .64), clair=(.50, .64, 1.0), ciel_=((.0105, .0085, .0085), (.011, .016, .031)), brume=(.010, .015, .028, .0030, .0045),
               pas_age=9., coup_age=9., houle=1., noms_visibles=1., eclat=1., expo=1., grain=.035, diaphragme=2.0, ombre=14., voile_dir=(-.9, .1, .4), voile_centre=None, graine=0, net=None, niveau=-1.25, souffles=None):
        W, H = self.W, self.H
        oeil, vers, champ = (np.asarray(q, float) for q in cam)
        f = vers - oeil
        loin = np.linalg.norm(f)
        f /= loin
        r = np.cross([0, 0, 1.], f)
        r /= np.linalg.norm(r)
        Rc = np.stack([r, np.cross(f, r), f])
        kx = W / 2 / math.tan(math.radians(float(champ)) / 2)
        centre = oeil + f * min(loin, ombre * .8)
        centre[2] = min(centre[2], 3)
        g = self._coller([self._en_vue(oeil, f, math.atan(math.hypot(W, H) / 2 / kx), centre, ombre), *mailles] if self.fixe is not None else mailles)
        T, n = g["t"], len(g["v0"])
        dos = g["m"][T[:, 0]] == VERRE
        bandes = nb.get_num_threads() * 2 if nb.get_num_threads() > 1 else 1
        lune = np.asarray(lune, float) / np.linalg.norm(lune)
        Al, Av = soleil(lune, centre, ombre, 1536), soleil(np.asarray(voile_dir) / np.linalg.norm(voile_dir), centre if voile_centre is None else voile_centre, ombre, 1536)
        Ol, Ov = np.empty((1536, 1536), np.float32), np.empty((1536, 1536), np.float32)
        ombrer(g["v0"], g["v1"], T[self._porte(g, T, False)], Al, 1536, Ol, bandes)
        ombrer(g["v0"], g["v1"], T[self._porte(g, T, True)], Av, 1536, Ov, bandes)
        lampes = np.asarray(lampes, float).reshape(-1, 8)
        foyers = np.asarray(foyers, float).reshape(-1, 8)
        if not len(foyers):
            foyers = np.array([[0, 0, 500., 1, 0, 0, 0, 1.]])
        gr = grille(lampes)
        amb = np.array(ciel_, float)
        glob = np.array([coup_age, pas_age, houle, noms_visibles, eclat, niveau, 0, graine], float)
        P = np.empty((n, 3), np.float32)
        IZ, TR, B = np.empty((H, W), np.float32), np.empty((H, W), np.int64), np.empty((H, W, 2), np.float32)
        im, pr = np.empty((H, W, 3), np.float32), np.empty((H, W, 4), np.float32)
        occ, occ2 = np.empty((H // 2, W // 2), np.float32), np.empty((H // 2, W // 2), np.float32)
        som, sor = np.zeros((H, W, 3), np.float32), np.empty((H, W, 3), np.float32)
        profondeur = None
        ref = np.zeros((2, 2, 3), np.float32)
        if eau:                         # la scène vue de sous l'eau, à demi-taille, d'une hauteur symétrique
            ref = self._reflet(g, T, oeil, Rc, kx, lampes, foyers, gr, lune, clair, Al, Ol, Av, Ov, voile_dir, amb, glob, temps, brume, bandes, niveau)
        fond = brume[3] * 1.
        for k in range(passes):
            gx, gy = ((k * .7549 + .25) % 1 - .5), ((k * .5698 + .25) % 1 - .5)
            s = (k + .5) / passes
            projeter(g["v0"], g["v1"], s, oeil, Rc, kx, W, H, gx, gy, P)
            tramer(P, T, dos, W, H, IZ, TR, B, bandes)
            nuancer(W, H, IZ, TR, B, T, P, g["v0"], g["v1"], s, g["n"], g["c"], g["r"], g["m"], oeil, Rc, kx, gx, gy, lampes, *gr, lune, np.asarray(clair, float), Al, Ol, np.asarray(voile_dir, float), Av, Ov, foyers, amb, *self.tex, self.noms, temps, glob, im, pr)
            occlusion(pr, kx, occ)
            lisser_occ(occ, pr, occ2)
            reunir(im, pr, occ2, ref, oeil, Rc, kx, lampes, foyers, np.array([*brume[:3], fond, brume[4]]), glob, 1., sor)
            som += sor
            if k == 0:
                profondeur = pr.copy()
        som /= passes
        if souffles is not None and len(souffles):
            self._souffler(som, profondeur, np.asarray(souffles, float), oeil, Rc, kx, lampes, foyers, amb, temps)
        focale = .01245 / math.tan(math.radians(float(champ)) / 2)
        zf = loin if net is None else net
        ouverture = focale ** 2 / (diaphragme * (zf - focale)) / .0249 * W / 2
        if ouverture > .4:
            flou = np.empty_like(som)
            objectif(som, profondeur, zf, ouverture, flou)
            som = flou
        out = np.empty((H, W, 3), np.uint8)
        developper(som, lueur(som).astype(np.float32), expo, grain, graine % 9973, out)
        return out

    @staticmethod
    def _souffler(som, prof, S, oeil, Rc, kx, lampes, foyers, amb, temps):
        """souffles : x, y, z, rayon, densité, genre, graine. Une vapeur s'allume surtout quand la lampe est derrière elle."""
        H, W = prof.shape[:2]
        v = (S[:, :3] - oeil) @ Rc.T
        k = (v[:, 2] > .12) & ((v[:, 2] < 16) | (S[:, 3] * kx > 2 * v[:, 2])) & (S[:, 4] > .002)
        S, v = S[k], v[k]
        if not len(S):
            return
        k = np.argsort(-v[:, 2])
        S, v = S[k], v[k]
        L = np.concatenate([lampes, foyers])
        e = S[:, None, :3] - L[None, :, :3]
        d2 = (e * e).sum(-1)
        vers = (oeil - S[:, :3]) / np.linalg.norm(oeil - S[:, :3], axis=1, keepdims=True)
        cos = np.einsum("nlc,nc->nl", e, vers) / np.sqrt(d2 + 1e-9)
        phase = .75 / (1 + .25 - np.clip(cos, -1, 1)) ** 1.5 * .34
        lum = .55 * np.einsum("nl,lc->nc", phase / (d2 + .05), L[:, 4:7]) + amb.sum(0) * .8 + np.array([.011, .014, .022])
        B = np.column_stack([W / 2 + v[:, 0] / v[:, 2] * kx, H / 2 - v[:, 1] / v[:, 2] * kx, v[:, 2], S[:, 3], S[:, 4], S[:, 5], S[:, 6]])
        souffler(som, prof, B, lum, kx, temps)

    @staticmethod
    def _porte(g, T, voile):
        """Ce qui fait de l'ombre : pas l'eau ni les flammes ; et, pour la lumière de la voile, pas la voile elle-même."""
        m = g["m"][T[:, 0]]
        ok = (m != EAU) & (m != FLAMME) & (m != VERRE) & (m != PAPIER) & (m != CHUTE)
        return ok & (m != VOILE) if voile else ok

    def _reflet(self, g, T, oeil, Rc, kx, lampes, foyers, gr, lune, clair, Al, Ol, Av, Ov, voile_dir, amb, glob, temps, brume, bandes, niveau=-1.25):
        W, H = self.W // 2, self.H // 2
        m = g["m"][T[:, 0]]
        garde = T[(m != EAU) & (np.maximum(np.maximum(g["v0"][T[:, 0], 2], g["v0"][T[:, 1], 2]), g["v0"][T[:, 2], 2]) > niveau)]
        mi = np.array([1, 1, -1.])
        v0, v1 = (g[k] * mi.astype(np.float32) + np.float32([0, 0, 2 * niveau]) for k in ("v0", "v1"))
        P = np.empty((len(v0), 3), np.float32)
        IZ, TR, B = np.empty((H, W), np.float32), np.empty((H, W), np.int64), np.empty((H, W, 2), np.float32)
        im, pr, sor = np.empty((H, W, 3), np.float32), np.empty((H, W, 4), np.float32), np.empty((H, W, 3), np.float32)
        projeter(v0, v1, .5, oeil, Rc, kx / 2, W, H, 0., 0., P)
        tramer(P, garde, g["m"][garde[:, 0]] == VERRE, W, H, IZ, TR, B, bandes)
        # on éclaire les points réels (au-dessus de l'eau) vus depuis l'œil symétrique
        o2, Rc2 = oeil * mi + [0, 0, 2 * niveau], Rc * mi
        nuancer(W, H, IZ, TR, B, garde, P, g["v0"], g["v1"], .5, g["n"], g["c"], g["r"], g["m"], o2, Rc2, kx / 2, 0., 0., lampes, *gr, lune, np.asarray(clair, float), Al, Ol, np.asarray(voile_dir, float), Av, Ov, foyers, amb, *self.tex, self.noms, temps, glob, im, pr)
        occ = np.ones((H // 2, W // 2), np.float32)
        reunir(im, pr, occ, np.zeros((2, 2, 3), np.float32), o2, Rc2, kx / 2, lampes, foyers, np.array([*brume[:3], brume[3], brume[4]]), glob, .6, sor)
        return sor
