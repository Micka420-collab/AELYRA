"""Oréa | Maison Sauge 07. Le menuisier : tables, sièges, rangements, lit, coffre et livres de la maison.

Mètres, Z vers le haut, l'avant regarde -Y, origine au centre de la base. Aucun appel à Blender ici.
Le mobilier est en chêne, chevillé, avec deux bois de ton différent, un peu de peinture sauge écaillée, du fer forgé et du laiton.
L'étoile de compas et la feuille de sauge sont sculptées à un ou deux endroits par meuble, pas plus.
"""
from math import atan2, ceil, cos, pi, radians, sin

import numpy as np

import formes
from formes import bloc, courbe
from toile import TAU, Toile, nuage, repere, tourne, unit, vec
from traces import Peau, boule, peint, ride

X, Y, Z = vec(1, 0, 0), vec(0, 1, 0), vec(0, 0, 1)
DEVANT = -Y


# -- sens des faces ----------------------------------------------------------------
# Certains gestes de formes.py (poutre, tube, clou) tendent leur peau à l'envers : on mesure le volume signé et on
# retourne au besoin. Si la bibliothèque est corrigée un jour, cette mesure ne change plus rien.
def _endroit(t, k0):
    if k0 >= len(t.P):
        return
    c = np.concatenate(t.P[k0:]).mean(0)
    vol, depart = 0., sum(len(p) for p in t.P[:k0])
    d = depart
    for P, F in zip(t.P[k0:], t.F[k0:]):
        q = np.where(F < 0, F[:, :1], F) - d
        A, B, C, D = (P[q[:, i]] - c for i in range(4))
        vol += np.einsum("ij,ij->i", A, np.cross(B, C) + np.cross(C, D)).sum()
        d += len(P)
    if vol < 0:
        for i in range(k0, len(t.P)):
            F, T = t.F[i], t.T[i]
            tri = F[:, 3] < 0
            ordre = np.where(tri[:, None], [[2, 1, 0, 3]], [[3, 2, 1, 0]])
            t.F[i] = np.take_along_axis(F, ordre, 1)
            t.T[i] = np.take_along_axis(T, ordre[..., None], 1)


def geste(f):
    def g(t, *a, **k):
        k0 = len(t.P)
        r = f(t, *a, **k)
        _endroit(t, k0)
        return r
    return g


poutre, planche, cheville, clou = (geste(getattr(formes, n)) for n in ("poutre", "planche", "cheville", "clou"))
tube, corde, tend = geste(formes.tube), geste(formes.corde), geste(Toile.peau)


def scie(t, k0, point, normale, axe):
    """Coupe d'onglet : ce qui dépasse du plan depuis la pièce k0 glisse le long de la pièce jusqu'au plan."""
    n, a, p = unit(normale), unit(axe), vec(point)
    for i in range(k0, len(t.P)):
        d = (t.P[i] - p) @ n
        t.P[i] = np.where((d > 0)[:, None], t.P[i] - a * (d / np.dot(a, n))[:, None], t.P[i])


# -- gestes du menuisier --------------------------------------------------------------
def lame(t, s, bas, haut, e, O, S, B, matiere="Chene", ecart=0., chan=.004, m=2, brut=.6, use=.42, sale=0., deco=None, bouts=(True, True), bout="BoisBout", biseau=.003):
    """Pièce découpée : le long de S, de bas(s) à haut(s) sur B, épaisse de e selon S×B. `ecart` la cintre, `deco` marque sa belle face."""
    O, S, B = vec(O), unit(S), unit(B)
    N = np.cross(S, B)
    s = np.asarray(s, float)
    n = len(s)
    bas, haut, e, ecart = (np.broadcast_to(np.asarray(x, float), n).copy() for x in (bas, haut, e, ecart))
    g = int(t.h(0, 1e6))
    larg = haut - bas
    ch = np.minimum(chan, np.minimum(larg, e) * .3)
    c = [ch * (1 + brut * np.clip(nuage(s[:, None] + 9 * i, 3.1, g + i, 3) * 1.9, -.45, 1.5)) for i in range(4)]
    f = np.linspace(1, 0, m + 1)
    b = [bas + c[0] + (larg - c[0] - c[1]) * x for x in f] + [bas, bas, bas, bas + c[2], (bas + haut) / 2, haut - c[3], haut, haut, haut]
    z = [e / 2] * (m + 1) + [e / 2 - c[0], 0 * e, -e / 2 + c[2], -e / 2, -e / 2, -e / 2, -e / 2 + c[3], 0 * e, e / 2 - c[1]]
    b, z = np.stack(b, 1), np.stack(z, 1)
    k = b.shape[1]
    u = np.full((n, k), use * .22)
    vif = [0, m, m + 1, m + 3, m + 4, m + 6, m + 7, m + 9]
    u[:, vif] = use * np.clip(1 + .9 * nuage(s[:, None] * vec(1, 0, 0) + 4, 4.3, g + 7, 2), .2, 1.7)[:, None]
    sa = np.broadcast_to(np.asarray(sale, float), (n, k)).copy()
    z[:, 1:m] += nuage(np.stack([np.repeat(s[:, None], m - 1, 1) * .5, b[:, 1:m], 0 * b[:, 1:m]], -1), 8, g + 5, 2) * .0016 * brut if m > 1 else 0
    P = O + s[:, None, None] * S + b[..., None] * B + (z + ecart[:, None])[..., None] * N
    if deco is not None:
        d, du, ds = deco(P[:, :m + 1])
        P[:, :m + 1] -= np.asarray(d)[..., None] * N
        u[:, :m + 1] = np.clip(u[:, :m + 1] + du, 0, 1)
        sa[:, :m + 1] = np.clip(sa[:, :m + 1] + ds, 0, 1)
    if biseau:
        for i in (0, -1):
            if bouts[i]:
                centre = P[i].mean(0)
                fin = S * (-1 if i else 1) * biseau
                petit = centre + (P[i] - centre) * (1 - np.minimum(.3, 1.1 * biseau / np.maximum(1e-4, np.linalg.norm(P[i] - centre, axis=1))))[:, None]
                P = np.concatenate([[petit, P[0] + fin], P[1:]]) if i == 0 else np.concatenate([P[:-1], [P[-1] + fin, petit]])
                u, sa = (np.concatenate([a[:1], a]) if i == 0 else np.concatenate([a, a[-1:]]) for a in (u, sa))
                u[i], u[1 if i == 0 else -2] = use * .5, use * .8
    return tend(t, P, matiere, bouts=bouts, bout=bout, use=u, sale=sa)


def _val(x, *a):
    return x(*a) if callable(x) else x


def relief(t, O, U, V, us, vs, f, matiere="Chene", use=.1, sale=0., fil=1, alea=None, lisse=True):
    """Face sculptée : hauteurs f(u, v) au-dessus du plan (U, V). `fil` : 1 si le fil du bois suit V, 0 s'il suit U."""
    O, U, V = vec(O), unit(U), unit(V)
    N = np.cross(U, V)
    u, v = np.meshgrid(np.asarray(us, float), np.asarray(vs, float), indexing="ij")
    h = np.broadcast_to(_val(f, u, v), u.shape)
    P = O + u[..., None] * U + v[..., None] * V + h[..., None] * N
    a, b = u.shape
    i, j = (x.ravel() for x in np.meshgrid(np.arange(a - 1), np.arange(b - 1), indexing="ij"))
    q = np.stack([i * b + j, (i + 1) * b + j, (i + 1) * b + j + 1, i * b + j + 1], 1)
    hh = h.ravel()[q]
    plat = np.abs(hh[:, 0] + hh[:, 2] - hh[:, 1] - hh[:, 3]) < 1e-5
    coupe = np.abs(hh[:, 0] - hh[:, 2]) <= np.abs(hh[:, 1] - hh[:, 3])
    r = q[~plat]
    c = coupe[~plat][:, None]
    F = np.concatenate([np.concatenate([q[plat], ], 0), np.concatenate([np.where(c, r[:, [0, 1, 2]], r[:, [0, 1, 3]]), -np.ones((len(r), 1), int)], 1),
                        np.concatenate([np.where(c, r[:, [0, 2, 3]], r[:, [1, 2, 3]]), -np.ones((len(r), 1), int)], 1)])
    uv = np.stack([u.ravel(), v.ravel()] if fil == 1 else [v.ravel(), u.ravel()], 1) + vec(t.h(0, 3), t.h(0, 3))
    us_, sa = (np.broadcast_to(_val(x, u, v), u.shape).ravel() for x in (use, sale))
    return t.pose(P.reshape(-1, 3), F, uv[np.where(F < 0, F[:, :1], F)], matiere, us_, sa, alea, lisse)


def grad(a, b, pas):
    return np.linspace(a, b, max(1, int(ceil((b - a) / pas - 1e-6))) + 1)


def panneau(t, c, U, V, w, h, matiere="Chene", biseau=.032, saillie=.007, fil=1, use=.3, sale=.0, pas=.09):
    """Panneau à plate-bande : bords amincis pris dans la rainure, petit listel, champ bombé à la main."""
    l = .0025
    bord = lambda d: np.concatenate([[-d / 2, -d / 2 + biseau * .5, -d / 2 + biseau, -d / 2 + biseau + l], grad(-d / 2 + biseau + l, d / 2 - biseau - l, pas)[1:-1], [d / 2 - biseau - l, d / 2 - biseau, d / 2 - biseau * .5, d / 2]])
    g = int(t.h(0, 1e6))

    def dist(u, v):
        return np.minimum(w / 2 - np.abs(u), h / 2 - np.abs(v))

    def f(u, v):
        d = dist(u, v)
        k = np.clip(nuage(np.stack([u, v, 0 * u], -1), 5, g, 2), -1, 1)
        return np.interp(d, [0, biseau, biseau + l, 1], [0, saillie * .55, saillie, saillie]) + k * .0012 * (d > biseau)
    us = lambda u, v: np.where(np.abs(dist(u, v) - biseau - l) < 1e-4, use * 1.6, use * .3)
    sa = lambda u, v: np.clip(np.interp(dist(u, v), [0, biseau * .5, biseau, biseau + l], [.55, .12, .3, 0]) + sale, 0, 1)
    return relief(t, c, U, V, bord(w), bord(h), f, matiere, us, sa, fil)


def moulure(t, chemin, profil, matiere="Chene", haut=Z, use=.5, sale=.35, pas=.3, sens=1, bout="BoisBout"):
    """Moulure poussée au rabot le long d'un chemin, coupée d'onglet aux angles. `profil` : points (dehors, dessus).
    Les arêtes saillantes se polissent, les creux gardent la cire noire."""
    C = [vec(p) for p in chemin]
    haut = unit(haut)
    d = [unit(C[i + 1] - C[i]) for i in range(len(C) - 1)]
    n = [np.cross(x, haut) * sens for x in d]
    pts, sortie = [], []
    for i in range(len(C)):
        if i == 0:
            m = n[0]
        elif i == len(C) - 1:
            m = n[-1]
        else:
            m = (n[i - 1] + n[i]) / (1 + float(np.dot(n[i - 1], n[i])))
        pts.append(C[i]), sortie.append(m)
        if i < len(C) - 1:
            k = int(np.linalg.norm(C[i + 1] - C[i]) / pas)
            for j in range(1, k + 1):
                pts.append(C[i] + (C[i + 1] - C[i]) * j / (k + 1)), sortie.append(n[i])
    p = np.asarray(profil, float)
    A = np.array(pts)[:, None] + p[None, :, :1] * np.array(sortie)[:, None] + p[None, :, 1:] * haut
    a, b = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p
    aire = np.cross(np.c_[p, 0 * p[:, 0]], np.c_[np.roll(p, -1, 0), 0 * p[:, 0]])[:, 2].sum()
    vire = np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1)) * np.sign(aire)
    g = int(t.h(0, 1e6))
    u = use * np.clip(vire / .8, .12, 1)[None] * np.clip(1 + .8 * nuage(np.array(pts) + 3, 3.7, g, 2), .3, 1.6)[:, None]
    s = np.broadcast_to(sale * np.clip(-vire / .8, 0, 1)[None], u.shape)
    return tend(t, A, matiere, bout=bout, use=u, sale=s)


def quart(x0, y0, x1, y1, n=4, creux=False):
    """Quart de rond (ou cavet) entre deux points d'un profil."""
    a = np.linspace(0, pi / 2, n + 1)[1:-1]
    k = np.stack([1 - np.cos(a), np.sin(a)], 1) if creux else np.stack([np.sin(a), 1 - np.cos(a)], 1)
    return [(x0 + (x1 - x0) * i, y0 + (y1 - y0) * j) for i, j in k]


def tourne_bois(t, profil, centre=(0, 0, 0), matiere="Chene", cotes=16, R=None, use=.55, sale=.5, tout=.12):
    """Pièce tournée dont les bagues se polissent et dont les gorges gardent la crasse."""
    p = np.asarray(profil, float)
    r, z = p[:, 0], p[:, 1]
    lisse = r.copy()
    lisse[1:-1] = (r[:-2] + r[2:]) / 2
    d = (r - lisse) / .0035
    k0 = len(t.P)
    u = np.repeat(tout + use * np.clip(d, 0, 1), cotes)
    s = np.repeat(sale * np.clip(-d, 0, 1), cotes)
    formes.tour(t, profil, centre, matiere, cotes, R, u, s, ondule=.012)
    if R is not None:
        _endroit(t, k0)
    return t


def bagues(z0, z1, r, motif):
    """Profil tourné : motif = [(hauteur 0..1, rayon relatif), …]."""
    return [(r * k, z0 + (z1 - z0) * h) for h, k in motif]


PIED_TOURNE = [(0, .62), (.03, .78), (.07, .86), (.12, .80), (.15, .62), (.165, .60), (.18, .80), (.2, .84), (.22, .80), (.235, .62), (.30, .70), (.45, .86), (.60, .98), (.68, 1.), (.74, .92), (.78, .68), (.795, .66), (.81, .92), (.84, 1.), (.87, .92), (.885, .7), (.91, .74), (.93, .96), (1., 1.)]
FUSEAU = [(0, .55), (.06, .62), (.16, .74), (.3, .92), (.40, 1.), (.44, .72), (.46, .74), (.48, 1.16), (.5, 1.24), (.52, 1.16), (.54, .74), (.56, .72), (.60, 1.), (.7, .92), (.84, .74), (.94, .62), (1, .55)]
BARREAU = [(0, .62), (.04, .66), (.2, .84), (.42, 1.), (.47, 1.02), (.485, .84), (.5, 1.12), (.515, .84), (.53, 1.02), (.58, 1.), (.8, .84), (.96, .66), (1, .62)]


def entre(t, p, q, r, motif=BARREAU, matiere="Chene", cotes=10, **k):
    """Barreau tourné entre deux points, ses tenons dans le bois."""
    p, q = vec(p), vec(q)
    l = np.linalg.norm(q - p)
    return tourne_bois(t, [(a, z) for a, z in bagues(0, l, r, motif)], p, matiere, cotes, repere(q - p).T, **k)


def etoile(t, c, U, V, R, e=.006, claire="Chene", sombre="ChenePatine", jonc=True, matiere_jonc=None, use=.55):
    """Étoile de compas à huit branches, taillée en facettes : une moitié claire, une moitié teintée."""
    c, U, V = vec(c), unit(U), unit(V)
    N = np.cross(U, V)
    a = np.arange(16) * TAU / 16
    r = np.where(np.arange(16) % 4 == 0, R, np.where(np.arange(16) % 2 == 0, R * .62, R * .235))
    bord = c + (np.cos(a) * r)[:, None] * U + (np.sin(a) * r)[:, None] * V - N * .0015
    for cote, mat, us, sa in ((0, claire, use, 0.), (1, sombre, .1, .3)):
        for lon in (1, 0):                                        # les branches courtes passent sous les longues
            pts, f = [], []
            for i in range(16):
                j = (i + 1) % 16
                pointe = i if i % 2 == 0 else j
                if (i % 2 != cote) or ((pointe % 4 == 0) != bool(lon)):
                    continue
                k = len(pts)
                pts += [c + N * e, bord[i], bord[j]]
                f.append((k, k + 1, k + 2))
            pts = np.array(pts)
            q = np.stack([(pts - c) @ U, (pts - c) @ V], 1) + t.h(0, 2)
            t.pose(pts, f, q[np.array(f)], mat, us, sa, t.h(.5, .8) if cote == 0 else t.h(.1, .4), False)
    if jonc:
        b = np.arange(36) * TAU / 36
        cercle = c + (np.cos(b) * R * 1.13)[:, None] * U + (np.sin(b) * R * 1.13)[:, None] * V
        tube(t, cercle, max(.0025, R * .045), matiere_jonc or claire, 6, ferme=True, use=.5)
    return t


def feuille_bois(t, p, direction, normale, long, large, e=.008, matiere="Chene", n=10, use=.5, vrille=0.):
    """Feuille de sauge sculptée en demi-relief : nervure creusée, bord épais, grain du limbe."""
    R = repere(direction, normale)
    C, N, D = R[0], R[1], R[2]
    s = np.linspace(0, 1, n + 1)
    x = np.array([-1, -.72, -.36, -.07, 0, .07, .36, .72, 1])
    demi = np.maximum(.05, np.sin(np.clip(s * .97 + .03, 0, 1) ** .72 * pi) ** .62) * large / 2
    S, K = np.meshgrid(s, x, indexing="ij")
    corps = (1 - np.abs(K) ** 2.6) * np.sin(np.clip(S * .9 + .08, 0, 1) * pi) ** .45
    nerv = np.where(np.abs(K) < .05, -.34, 0) + .13 * np.sin((S * 7 - np.abs(K) * 1.6) * TAU) * (np.abs(K) > .1) * (np.abs(K) < .9)
    h = e * (corps * (.95 + nerv) + .18 * K * vrille) - .0015 * (np.abs(K) > .99)
    cintre = vrille * long * .16 * S ** 2
    P = vec(p) + (S * long)[..., None] * D + (K * demi[:, None] + cintre)[..., None] * C + h[..., None] * N
    i, j = (a.ravel() for a in np.meshgrid(np.arange(n), np.arange(len(x) - 1), indexing="ij"))
    w = len(x)
    f = np.stack([i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j], 1)
    a = P.reshape(-1, 3)
    if np.dot(np.cross(a[f[0, 1]] - a[f[0, 0]], a[f[0, 3]] - a[f[0, 0]]), N) < 0:
        f = f[:, ::-1]
    uv = np.stack([(K * large / 2).ravel(), (S * long).ravel()], 1) + t.h(0, 3)
    return t.pose(a, f, uv[f], matiere, (use * (.25 + .75 * np.clip(corps, 0, 1)) * (np.abs(K) < .95)).ravel(), np.where(np.abs(K) < .05, .55, np.where(np.abs(K) > .99, .5, 0)).ravel())


def rameau(t, points, normale, taille=.07, large=.026, paires=5, e=.008, matiere="Chene", tige=.005, bout=True):
    """Rameau de sauge sculpté : tige, feuilles par paires qui rapetissent, feuille au bout."""
    L = courbe(points, 7)
    tube(t, L, np.linspace(tige, tige * .55, len(L)), matiere, 6, use=.45)
    N = unit(normale)
    for k in range(paires):
        s = (k + .55) / (paires + .25) * (len(L) - 1)
        i = min(int(s), len(L) - 2)
        p, d = L[i] + (L[i + 1] - L[i]) * (s - i), unit(L[i + 1] - L[i])
        c = np.cross(d, N)
        g = (1 - .42 * k / max(1, paires - 1)) * t.h(.92, 1.08)
        for cote in (1, -1):
            feuille_bois(t, p - N * .001, d * .72 + c * cote * .75, N, taille * g, large * g, e, matiere, 8, vrille=-.5 * cote)
    if bout:
        feuille_bois(t, L[-1] - unit(L[-1] - L[-2]) * .004 - N * .001, L[-1] - L[-3], N, taille * .72, large * .72, e, matiere, 8)
    return t


def bouquet(t, p, d, N, long, large, e=.0045, matiere="Chene"):
    """Trois feuilles de sauge et un bouton de fleur, pour un petit motif."""
    p, d, N = vec(p), unit(vec(d)), unit(vec(N))
    d = unit(d - N * np.dot(d, N))
    c = np.cross(d, N)
    for k, l in ((1, .58), (-1, .58), (0, 1.)):
        feuille_bois(t, p + d * (.10 * long if k == 0 else 0), d * (1 if k == 0 else .62) + c * k * .78, N, long * l, large * (.62 + .38 * l), e * (1 if k == 0 else .85), matiere, 8, vrille=-.5 * k)
    return tourne_bois(t, [(e * .75, -.001), (e * .8, e * .4), (e * .5, e * .85), (0, e * .95)], p, matiere, 10, repere(N).T)


def cordelette(t, ligne, r=.005, matiere="Corde", maille=1.7, use=.35, ferme=False):
    """Corde à trois torons d'un seul tenant, moins chère que `corde` : trois lobes qui tournent."""
    L = np.asarray(ligne, float)
    if ferme:
        L = np.concatenate([L, L[:1]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(L[1:] - L[:-1], axis=1))])
    n = max(3, int(s[-1] / (r * maille)))
    u = np.linspace(0, s[-1], n + 1)
    C = np.stack([np.interp(u, s, L[:, i]) for i in range(3)], 1)
    a = np.arange(6) * TAU / 6
    ray = np.where(np.arange(6) % 2 == 0, r, r * .62)
    base, avant, A = None, None, []
    for i in range(n + 1):
        d = unit(C[min(i + 1, n)] - C[max(i - 1, 0)])
        if base is None:
            base = repere(d)
        else:
            c = np.cross(avant, d)
            q = np.linalg.norm(c)
            base = (base @ tourne(c / q, atan2(q, float(np.dot(avant, d)))).T) if q > 1e-9 else base
        avant = d
        w = a + u[i] / (r * 9) * TAU
        A.append(C[i] + (np.cos(w) * ray)[:, None] * base[0] + (np.sin(w) * ray)[:, None] * base[1])
    return tend(t, np.array(A), matiere, use=np.tile(np.where(np.arange(6) % 2 == 0, use, 0), n + 1), sale=np.tile(np.where(np.arange(6) % 2 == 0, 0, .45), n + 1))


def ligature(t, c, axe, cote, a, b, tours, r=.004, matiere="Corde"):
    """Corde serrée autour d'une pièce de section a × b (demi-largeurs, selon `cote` et l'autre côté), un bout qui pend."""
    A = unit(axe)
    U = unit(vec(cote) - A * np.dot(cote, A))
    V = np.cross(A, U)
    w = np.linspace(0, tours * TAU, int(tours * 12) + 1)
    q = lambda x: np.sign(x) * np.abs(x) ** .55
    P = vec(c) + (q(np.cos(w)) * (a + r * .7))[:, None] * U + (q(np.sin(w)) * (b + r * .7))[:, None] * V + ((w / TAU - tours / 2) * r * 1.85)[:, None] * A
    cordelette(t, P, r, matiere)
    return P


def rond(c, U, V, r, n=16, a0=0., a1=TAU):
    a = np.linspace(a0, a1, n, endpoint=abs(a1 - a0) < TAU - 1e-6)
    return vec(c) + (np.cos(a) * r)[:, None] * unit(U) + (np.sin(a) * r)[:, None] * unit(V)


def bouton(t, p, normale, r=.016, matiere="Laiton", rosace=True):
    """Bouton tourné sur sa rosace."""
    R = repere(normale).T
    prof = ([(r * 1.15, -.001), (r * 1.15, .0015), (r * .9, .003), (r * .42, .004)] if rosace else [(r * .6, -.002)]) + [(r * .36, r * .6), (r * .5, r * .9), (r * .95, r * 1.15), (r, r * 1.4), (r * .8, r * 1.72), (r * .4, r * 1.85), (0, r * 1.88)]
    return tourne_bois(t, prof, p, matiere, 16, R, use=.5, sale=.5)


def anneau(t, p, normale, r=.026, e=.0035, matiere="Fer"):
    """Anneau de tirage qui pend d'un piton sur une platine ronde."""
    N, p = unit(normale), vec(p)
    tourne_bois(t, [(r * .78, -.002), (r * .78, .0015), (r * .62, .003), (r * .3, .0036), (r * .22, .010), (.0, .0125)], p, matiere, 14, repere(N).T, use=.4)
    U = unit(np.cross(Z, N))
    V = unit(Z * 1. - N * .16)
    return tube(t, rond(p + N * .0085 - V * r * .92, U, V, r, 18), e, matiere, 7, ferme=True, use=.6)


def penture(t, p, sens, normale, long=.2, large=.028, e=.0035, matiere="Fer", clous=3):
    """Penture forgée qui finit en feuille de sauge : plate-bande, étranglement, feuille, clous."""
    S, N = unit(sens), unit(normale)
    B = np.cross(N, S)
    s = np.array([0, .12, .3, .48, .60, .66, .70, .76, .82, .88, .94, 1.]) * long
    w = np.array([.5, .5, .46, .40, .32, .24, .34, .52, .56, .44, .24, .05]) * large
    lame(t, s, -w, w, e, vec(p) + N * e * .35, S, B, matiere, chan=.0012, m=2, use=.55, bout=matiere, biseau=.0008)
    for k in range(clous):
        clou(t, vec(p) + S * long * (.1 + .44 * k / max(1, clous - 1)) + N * e * .8, N, .0055, matiere)
    return t


def coussin(t, c, U, V, w, h, e, matiere="Cuir", bombe=.6, creux=.0, n=20, passepoil=.005, boutons=None, use=.28, plis=1., carre=4., flanc=0., capiton=()):
    """Coussin : deux faces gonflées, couture à passepoil, plis qui partent des coins, creux laissé par le corps."""
    c, U, V = vec(c), unit(U), unit(V)
    N = np.cross(U, V)
    x = np.sin(np.linspace(-1, 1, n + 1) * pi / 2)
    a, b = np.meshgrid(x, x, indexing="ij")
    r = (np.abs(a) ** carre + np.abs(b) ** carre) ** (1 / carre)
    k = np.maximum(np.abs(a), np.abs(b)) / np.maximum(r, 1e-9)        # le carré devient un carré aux coins ronds
    a2, b2 = a * k, b * k
    d = np.clip(1 - np.maximum(np.abs(a), np.abs(b)), 0, 1)
    gonfle = (1 - (1 - np.clip(d / .55, 0, 1)) ** 2.4) ** .62
    g = int(t.h(0, 1e6))
    coin = np.clip(np.abs(a * b) * 1.6 - .35, 0, 1)
    ang = np.arctan2(np.abs(b) - 1, np.abs(a) - 1)
    ride = plis * .0032 * (coin * np.sin(ang * 22 + g % 7) * np.clip(d * 7, 0, 1) + .55 * nuage(np.stack([a * 1.6, b * 1.6, a * 0], -1), 2.3, g, 3))
    P0 = c + (a2 * w / 2)[..., None] * U + (b2 * h / 2)[..., None] * V
    suite = np.arange((n + 1) ** 2).reshape(n + 1, n + 1)
    f = np.stack([suite[:-1, :-1], suite[1:, :-1], suite[1:, 1:], suite[:-1, 1:]], -1).reshape(-1, 4)
    al = t.h()
    for cote in (1, -1):
        H = gonfle * (e / 2) * (bombe + (1 - bombe) * np.clip(d / .9, 0, 1)) + ride
        us = np.full(a.shape, use * .35) + use * .55 * np.clip(d * 2, 0, 1) * np.clip(1 - (a * a + b * b) * 1.2, 0, 1)
        sa = np.where(d < 1e-6, .5, .12 * coin)
        if cote > 0:
            H = H - creux * np.exp(-((a / .55) ** 2 + ((b + .05) / .5) ** 2))
            for (q, s_) in boutons or []:
                l2 = ((a2 - q) * w / 2) ** 2 + ((b2 - s_) * h / 2) ** 2
                H = H - e * .26 * np.exp(-l2 / .030 ** 2) - e * .07 * np.exp(-l2 / .075 ** 2)
                sa = sa + .5 * np.exp(-l2 / .022 ** 2)
            for (q0, s0), (q1, s1) in capiton:                     # plis du capiton, d'un bouton à l'autre
                p0, dp = vec(q0 * w / 2, s0 * h / 2), vec((q1 - q0) * w / 2, (s1 - s0) * h / 2)
                k_ = np.clip(((a2 * w / 2 - p0[0]) * dp[0] + (b2 * h / 2 - p0[1]) * dp[1]) / (dp @ dp), 0, 1)
                l2 = (a2 * w / 2 - p0[0] - k_ * dp[0]) ** 2 + (b2 * h / 2 - p0[1] - k_ * dp[1]) ** 2
                H = H - e * .10 * np.exp(-l2 / .013 ** 2) * np.clip(d * 6, 0, 1)
                sa = sa + .16 * np.exp(-l2 / .009 ** 2)
        P = P0 + (cote * (np.maximum(H, 0) + flanc / 2))[..., None] * N
        q = np.stack([(a2 * w / 2).ravel(), (b2 * h / 2).ravel()], 1) + t.h(0, 2)
        F = f if cote > 0 else f[:, ::-1]
        t.pose(P.reshape(-1, 3), F, q[F], matiere, us.ravel(), sa.ravel(), al)
        if cote > 0:
            for (q_, s_) in boutons or []:
                i, j = np.abs(x - q_).argmin(), np.abs(x - s_).argmin()
                tourne_bois(t, [(.0105, -.004), (.011, .001), (.0085, .0045), (.004, .006), (0, .0063)], P[i, j], matiere, 12, repere(N).T)
    if passepoil:
        bord = np.concatenate([P0[:-1, 0], P0[-1, :-1], P0[:0:-1, -1], P0[0, :0:-1]])
        for s_ in ((-1, 1) if flanc else (0,)):
            tube(t, bord + N * s_ * flanc / 2, passepoil, matiere, 6, ferme=True, use=.55)
        if flanc:                                                  # bande de côté, un peu bombée
            sort = unit(bord - c - ((bord - c) @ N)[:, None] * N)
            s_ = np.linspace(-1, 1, 5)
            A = np.array([bord + N * k_ * flanc / 2 + sort * (.007 * (1 - k_ ** 2) + .0012 * nuage(bord * 9 + k_, 2, g, 2)[:, None]) for k_ in s_])
            k0 = len(t.P)
            t.peau(A, matiere, bouts=(False, False), use=use * .5, sale=np.repeat([.45, .08, 0, .08, .45], len(bord)), alea=al)
            _endroit(t, k0)
    return t


def queue(t, c, U, V, w0, w1, l, sort=.0006, matiere="BoisBout"):
    """Queue d'aronde affleurante : un trapèze de bois de bout, pris dans la joue."""
    c, U, V = vec(c), unit(U), unit(V)
    N = np.cross(U, V)
    p = np.array([(-l / 2, -w0 / 2), (l / 2, -w1 / 2), (l / 2, w1 / 2), (-l / 2, w0 / 2)])
    q = p * (1 - .0012 / np.abs(p).min())
    A = np.stack([c + p[:, :1] * U + p[:, 1:] * V - N * .003, c + p[:, :1] * U + p[:, 1:] * V + N * sort * .3, c + q[:, :1] * U + q[:, 1:] * V + N * sort])
    return tend(t, A, matiere, bouts=(False, True), use=.25, lisse=False)


def rayure(t, p, q, N=Z, large=.0014, matiere="Chene", use=.9, sale=0.):
    """Trait de couteau : une lèvre fine, presque au ras du bois."""
    p, q, N = vec(p), vec(q), unit(N)
    d = unit(q - p)
    c = np.cross(N, d) * large / 2
    pts = np.array([p + N * .0003, (p + q) / 2 + c + N * .0005, q + N * .0003, (p + q) / 2 - c + N * .0005])
    uv = np.array([[0, 0], [large, .5], [0, 1], [-large, .5]]) * np.linalg.norm(q - p)
    return t.pose(pts, [(0, 3, 2, 1)], uv[[[0, 3, 2, 1]]], matiere, use, sale, .9)


def brulure(x, y, r=.021, force=1.):
    """Rond brûlé par un pied de chandelle : anneau noir, cœur roussi, halo."""
    def deco(P):
        d = np.hypot(P[..., 0] - x, P[..., 1] - y)
        bord = np.exp(-((d - r) / (r * .28)) ** 2)
        k = nuage(P, 40, 5, 2)
        return .0016 * np.exp(-(d / (r * 1.1)) ** 4), 0 * d, force * np.clip(bord * (.95 + .5 * k) + .45 * np.exp(-(d / (r * 1.5)) ** 2), 0, 1)
    return deco


def cumule(*decos):
    def deco(P):
        out = [d(P) for d in decos]
        return tuple(sum(np.asarray(o[i]) for o in out) for i in range(3))
    return deco


def stations(a, b, pas, *marques):
    """Crans le long d'une planche, serrés autour des marques (centre, demi-largeur, pas fin)."""
    s = list(grad(a, b, pas))
    for c, l, fin in marques:
        s = [x for x in s if abs(x - c) > l] + list(grad(max(a, c - l), min(b, c + l), fin))
    return np.unique(np.round(s, 5))


def _toron(t, ligne, r, matiere, tour_=.034, cotes=7, **k):
    """Un toron de jonc : deux brins tordus l'un sur l'autre, donc une section en amande qui tourne en avançant."""
    L = np.asarray(ligne, float)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))])
    s = np.linspace(0, d[-1], max(3, int(d[-1] / (tour_ / 5.5)) + 1))
    L = np.stack([np.interp(s, d, L[:, q]) for q in range(3)], 1)
    T = np.gradient(L, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    A0 = np.cross(T, k.pop("cote"))
    A0 /= np.linalg.norm(A0, axis=1, keepdims=True)
    B0 = np.cross(T, A0)
    a = np.arange(cotes) * TAU / cotes
    phase = TAU * s[:, None] / tour_ + t.h(0, TAU)
    rayon = r * (1 + .17 * np.cos(2 * (a[None] - phase)))
    A = L[:, None] + rayon[..., None] * (np.cos(a)[None, :, None] * A0[:, None] + np.sin(a)[None, :, None] * B0[:, None])
    sillon = np.clip(-np.cos(2 * (a[None] - phase)), 0, 1)
    return t.peau(A, matiere, use=k["use"], sale=np.clip(.30 * sillon + k.get("sale", 0), 0, 1), bouts=k.get("bouts", (False, False)))


def paillage(t, coins, z, rail=.017, brin=.0076, matiere="Paille", creux=.014):
    """Assise paillée à quatre triangles : chaque toron enveloppe sa traverse, file vers la diagonale et y plonge.
    `coins` : quatre points (x, y) dans l'ordre avant gauche, avant droit, arrière droit, arrière gauche."""
    K = [vec(x, y, 0) for x, y in coins]
    c = sum(K) / 4
    casses = {(0, int(np.linalg.norm(K[1] - K[0]) / brin * t.h(.30, .40))): .50, (int(t.h(1, 4)), 14): .62}
    for i in range(4):
        a, b = K[i], K[(i + 1) % 4]
        d = unit(b - a)
        dedans = np.cross(Z, d)
        long = np.linalg.norm(b - a)
        prof = np.dot(c - a, dedans)
        n = int(round(long / brin))
        al = t.h(.3, .7)
        for j in range(n):
            s = (j + .5 + t.h(-.10, .10)) / n
            l = max(prof * min(s, 1 - s) * 2, .004)
            p = a + (b - a) * s
            w, v = t.h(-.0010, .0010), t.h(-.0012, .0012)                                        # aucun toron n'est tout à fait droit ni à la hauteur du voisin
            dip = creux * (l / prof) ** 1.5
            m = p + dedans * l
            dessus = [m + dedans * .0030 + Z * (z + rail * .05 - dip), m - dedans * .0015 + Z * (z + rail * .72 - dip), p + dedans * l * .55 + d * v + Z * (z + rail * .92 - dip * .35 + w)]
            autour = [p + dedans * rail * .35 + Z * (z + rail * 1.03 + w), p - dedans * rail * .72 + Z * (z + rail * .78), p - dedans * (rail * 1.07 + w) + Z * z, p - dedans * rail * .70 + Z * (z - rail * .78), p + dedans * rail * .5 + Z * (z - rail * 1.02)]
            ligne = (dessus if l > rail * 1.6 else []) + autour
            casse = (i, j) in casses
            if casse:                                                                            # un toron cassé : il s'arrête court, rebique et s'effiloche
                coupe = p + dedans * l * casses[i, j]
                ligne = [coupe + dedans * .006 + Z * (z + rail * .95 + .009), coupe - dedans * .010 + Z * (z + rail * .95 + .002)] + autour
            _toron(t, courbe(ligne, 7), brin * .53 * t.h(.94, 1.05), matiere, t.h(.030, .038), cote=d, use=.16 + .5 * (1 - s if s > .5 else s) * t.h(.2, 1), bouts=(casse, False))
            t.C[-1 - casse][:, 2] = np.clip(al + t.h(-.3, .3), 0, 1)
            if casse:
                for q in range(6):
                    o = unit(dedans * t.h(.3, 1) + d * t.h(-.8, .8) + Z * t.h(-.1, .7))
                    tube(t, [ligne[0] - dedans * .002, ligne[0] + o * t.h(.005, .010), ligne[0] + o * t.h(.011, .018) - Z * t.h(0, .005)], [.0007, .0006, .0002], matiere, 3, use=.3)
            else:
                tube(t, [m - dedans * .003 + Z * (z - rail * .8 - dip * .4), p + dedans * rail * .5 + Z * (z - rail * 1.02)], brin * .5, matiere, 4, bouts=(False, False), use=.1, sale=.35)
        # Là où l'on s'assoit, et au bord de devant sous les cuisses : aplati, foncé, lustré.
    for P, C, M in zip(t.P, t.C, t.M):
        if (M if isinstance(M, str) else M[0]) != matiere:
            continue
        poli = np.clip(1.25 - np.linalg.norm(P[:, :2] - c[:2], axis=1) / abs(c[1] - K[0][1]), 0, 1) ** .8 * (P[:, 2] > z - .012)
        devant = np.exp(-((P[:, 0] - c[0]) / (.34 * abs(K[1][0] - K[0][0]))) ** 4) * np.clip(1.2 - np.abs(P[:, 1] - K[0][1]) / .05, 0, 1) * (P[:, 2] > z - .004)
        poli = np.maximum(poli, devant)
        C[:, 0], C[:, 1] = np.maximum(C[:, 0], .90 * poli), np.maximum(C[:, 1], .80 * poli)
    return t


def rondelle(t, c, r, e, matiere="Chene", creux=.0, cotes=40, use=.5, sale=0.):
    """Plateau rond tiré d'une planche : le fil file droit, le chant est usé, le dessus creusé par l'assise."""
    g = int(t.h(0, 1e6))
    a = np.arange(cotes) * TAU / cotes
    prof = [(0., e / 2, 0), (.3, e / 2, .1), (.6, e / 2, .2), (.84, e / 2, .3), (.955, e / 2 - .001, 1), (.99, e / 2 - .006, 1), (1., 0, .5), (.975, -e / 2 + .008, .8), (.9, -e / 2, .3), (0., -e / 2, 0)]
    P, us = [], []
    for k, z, u in prof:
        q = np.stack([cos(0) * np.cos(a) * r * k, np.sin(a) * r * k, np.full(cotes, z)], 1)
        q[:, :2] *= (1 + .012 * nuage(q * 3, 2.2, g, 2))[:, None] if k > .8 else 1
        if z > 0 and k < .9:
            q[:, 2] -= creux * (1 - (k / .9) ** 2) ** 1.5
        P.append(q), us.append(np.full(cotes, use * u))
    P = np.array(P)
    n = len(prof)
    i, j = (x.ravel() for x in np.meshgrid(np.arange(n - 1), np.arange(cotes), indexing="ij"))
    k = (j + 1) % cotes
    f = np.stack([i * cotes + j, (i + 1) * cotes + j, (i + 1) * cotes + k, i * cotes + k], 1)
    f = np.where((i == 0)[:, None], np.stack([f[:, 0], f[:, 1], f[:, 2], -np.ones(len(f), int)], 1), f)
    f = np.where((i == n - 2)[:, None], np.stack([f[:, 0], f[:, 1], f[:, 3], -np.ones(len(f), int)], 1), f)
    q = P.reshape(-1, 3)
    uv = np.stack([q[:, 0], q[:, 1] + q[:, 2] * .8], 1) + t.h(0, 3)
    k0 = len(t.P)
    t.pose(q + vec(c), f, uv[np.where(f < 0, f[:, :1], f)], matiere, np.concatenate(us), sale)
    _endroit(t, k0)
    return t


# -- tables et sièges --------------------------------------------------------------------
def Table():
    """Table de deux : quatre planches prises dans des emboîtures, croix chevillées, entretoise à clés."""
    t = Toile("Table", 11)
    h, dessus, e = t.h, .76, .042
    zc = dessus - e / 2
    # Plateau : les planches ont séché, leurs joints se sont ouverts d'un cheveu et leurs bouts ne s'alignent plus.
    largeurs = [.196, .182, .205, .183]
    y = -sum(largeurs) / 2
    marque = {1: (-.38, .0), 3: (.43, .0)}
    for i, l in enumerate(largeurs):
        yc = y + l / 2
        bx = .664 + h(-.002, .002)
        serre, decos, m = [], [], 9
        if i in marque:
            mx, r = marque[i][0], (.021 if i == 1 else .016)
            serre, m = [(mx, r * 2.1, .0042)], int(l / .0052)
            decos.append(brulure(mx, yc + .012, r, 1. if i == 1 else .6))
        usures = [(-.38, -.25), (.33, .22)]

        def mains(P, u=usures):
            k = sum(np.exp(-((P[..., 0] - a) / .2) ** 2 - ((P[..., 1] - b) / .13) ** 2) for a, b in u)
            g = nuage(P, 9, 3, 3)
            return .0008 * k + .0006 * g, .24 * k * (1 + g), .10 * np.clip(nuage(P, 3.1, 8, 3) * 2 - .2, 0, 1)
        lame(t, stations(-bx, bx, .045, *serre), -l / 2 + .0009, l / 2 - .0009, e, (0, yc, zc + h(-.0012, .0012)), X, Y, "Chene", chan=.0035, m=m, use=.5, deco=cumule(mains, *decos))
        y += l
    for c in (-1, 1):                                              # emboîtures, tenons traversants, chevilles
        s = stations(-.39, .39, .05, (.385, .02, .006))
        cogne = np.interp(s, [.355, .372, .39], [0, .004, .017]) if c > 0 else np.interp(s, [-.39, -.385], [.004, 0])
        dehors, dedans = .75 - .0 * s, .664 + .0 * s
        a, b = (-dehors, -dedans) if c < 0 else (dedans, dehors - cogne)
        # S = Y, B = -X donne une belle face vers le haut
        lame(t, s, -b, -a, e, (0, 0, zc + .0008), Y, -X, "Chene", chan=.005, m=5, use=.62)
        for yy in (-.25, .0, .25):
            formes_p = (c * .707, yy + h(-.01, .01), dessus - .002)
            cheville(t, formes_p, Z, .0075, .0035, "ChenePatine")
            bloc(t, (c * .7470, yy, zc), (.006, .062, .015), "BoisBout", arrondi=.0015, eclat=.001, relief=.0004, maille=.05)
    rondelle(t, (0, 0, dessus - .0012), .083, .006, "ChenePatine", use=.35)          # médaillon encastré, à cheval sur le joint
    etoile(t, (0, 0, dessus + .0030), X, Y, .066, .0016, sombre="Porte", jonc=False, use=.8)
    tube(t, rond((0, 0, dessus + .0016), X, Y, .0735, 40), .0011, "Laiton", 6, ferme=True, use=.3)
    for x, y in ((-.36, -.39), (.34, .39)):                        # les avant-bras de qui s'assoit là, tous les soirs
        peint(t, ride(boule((x, y, dessus), (.27, .13, .1)), .035, 7, 3), .035, .92, .86, .11, lambda m: m == "Chene")
    peau = Peau(t, lambda m: m == "Chene", ((-.8, -.45, dessus - .006), (.8, .45, dessus + .01)))
    for k in range(26):                                            # traits de couteau, là où l'on coupe le pain
        px, py, a, l = -.06 + h(-.13, .11), -.22 + h(-.08, .07), (1.25 if k % 4 else .2) + h(-.22, .22), h(.025, .10)
        peau.entaille((px, py, dessus), (px + cos(a) * l, py + sin(a) * l, dessus), Z, h(.0009, .0019))
    for k, (x, y, r, f) in enumerate(((-.16, .17, .036, .8), (-.125, .205, .036, .5), (.47, .16, .034, .7), (.30, -.10, .041, .55), (-.50, -.04, .036, .45))):
        peau.rond((x, y, dessus), Z, r, .0055, f, 11 + k)          # tasses posées mouillées ; les deux premières, le même soir
    peau.rond((.52, -.20, dessus), Z, .088, .010, .55, 21)         # la marmite, une fois sans dessous-de-plat
    peau.tache((.10, .27, dessus), Z, .030, .55, .35, 1., 4), peau.tache((.145, .295, dessus), Z, .011, .7, .35, 1., 5)      # de l'huile, et sa goutte
    for x, y, r in ((.045, .135, .0075), (.068, .118, .004), (.020, .155, .0052)):                                     # cire tombée du bougeoir, jamais grattée
        tour = [(r * 1.15, .0), (r, .0008), (r * .62, .0016), (0, .0019)]
        tourne_bois(t, tour, (x, y, dessus - .0002), "Cire", 12)
    # Piètement : deux croix à mi-bois, galbées, chapeautées d'une traverse moulurée.
    bas = dessus - e
    for c in (-1, 1):
        x = c * .5
        croix = None
        for k, sens in enumerate((1, -1)):
            k0 = len(t.P)
            p, q = vec(x + c * .004 * (k * 2 - 1), -sens * .305, 0), vec(x + c * .004 * (k * 2 - 1), sens * .262, bas - .045)
            d = unit(q - p)
            L = np.linalg.norm(q - p)
            s = grad(-.07, L + .06, .03)
            f = s / L
            w = .036 + .013 * np.cos(np.clip((f - .5) * 2, -1, 1) * pi * 2) * (np.abs(f - .5) < .5) + .010 * np.exp(-((f - .03) / .07) ** 2)
            lame(t, s, -w, w, .046, p, d, np.cross(X, d), "Chene", chan=.006, m=3, use=.5, sale=np.clip(.35 - s * 3, 0, .35)[:, None])
            scie(t, k0, (0, 0, 0), -Z, d), scie(t, k0, (0, 0, bas - .035), Z, d)
        s = grad(-.345, .345, .0345)
        b = np.interp(np.abs(s), [.24, .27, .285, .30, .345], [-.05, -.046, -.036, -.030, -.026])
        lame(t, s, b, 0 * s + .001, .062, (x, 0, bas), Y, Z, "ChenePatine", chan=.005, m=2, use=.5)
        zx = .355 * 1.0
        for yy, zz in ((-.014, zx + .012), (.016, zx - .012)):
            cheville(t, (x + c * .026, yy, zz + .0), X * c, .007, .007)
        for yy in (-.2, .2):
            cheville(t, (x + c * .030, yy, bas - .025), X * c, .0065, .006)
    zx = .352
    s = stations(-.60, .60, .06)
    f = np.abs(s)
    hh = np.where(f > .47, .024, .030 + .013 * np.cos(np.clip(s / .47, -1, 1) * pi))
    lame(t, s, -hh, hh, .030, (0, 0, zx), X, Z, "Chene", chan=.005, m=3, use=.6)
    for c in (-1, 1):                                              # clés : elles serrent le tout sans une goutte de colle
        lame(t, [-.055, 0, .062], [-.008, -.0095, -.0125], [.008, .0095, .0125], .0135, (c * .5405, 0, zx), Z, X, "ChenePatine", chan=.002, m=1, use=.7)
        clou(t, (c * .17, -.0155, zx + .006), -Y, .006)
    t.volume((0, 0, dessus - e / 2), (1.5, .78, e))
    for c in (-1, 1):
        t.volume((c * .5, 0, bas / 2), (.09, .66, bas))
    t.ancre("centre", (0, 0, dessus + .001)).ancre("chandelle", (-.38, marque_y(largeurs, 1), dessus + .001)).ancre("place_0", (-.38, -.24, dessus + .001)).ancre("place_1", (.34, .24, dessus + .001), pi)
    return t


def marque_y(largeurs, i):
    return -sum(largeurs) / 2 + sum(largeurs[:i]) + largeurs[i] / 2 + .012


def _chassis_chaise(t, assise=.455, barreau_neuf=False):
    """Pieds avant tournés, montants arrière cintrés d'une seule pièce, barreaux."""
    dos = courbe([(0, .204, 0), (0, .178, .24), (0, .172, .45), (0, .190, .70), (0, .222, .955)], 5)
    at = lambda z: float(np.interp(z, dos[:, 2], dos[:, 1]))
    for c in (-1, 1):
        ligne = dos + np.array([[c * np.interp(z, [0, .45, .96], [.196, .187, .176]), 0, 0] for z in dos[:, 2]])
        poutre(t, ligne[0], ligne[-1], .034, .036, "Chene", (0, 1, 0), .006, .5, axe=ligne, use=.6)
        tourne_bois(t, [(.0135, -.006), (.0135, .0), (.009, .004), (.0095, .007), (.0155, .012), (.017, .018), (.0155, .0245), (.009, .029), (0, .030)], ligne[-1] - Z * .002, "Chene", 14)
        tourne_bois(t, bagues(0, assise + .012, .0205, PIED_TOURNE) + [(.016, assise + .016), (0, assise + .017)], (c * .203, -.203, 0), "Chene", 14, sale=.6)
    for z in (.155, .285):
        entre(t, (-.2, -.203, z), (.2, -.203, z), .0125)
    peint(t, boule((.02, -.215, .292), (.13, .05, .014)), .012, 1., 0., .012, None, (0, -.4, 1))                 # les talons, toujours au même barreau
    for c in (-1, 1):
        for k, z in enumerate((.125, .255)):
            if barreau_neuf and c > 0 and k:
                tube(t, courbe([(c * .203, -.2, z), (c * .2, -.05, z + .006), (c * .196, .07, z - .003), (c * .19, at(z), z + .004)], 5), .0105, "Buche", 8, use=.6)
            else:
                entre(t, (c * .203, -.2, z), (c * .191, at(z), z), .0115)
    entre(t, (-.19, at(.2), .2), (.19, at(.2), .2), .0115)
    return at


def _traverse(t, at, z0, z1, bas, haut, e=.017, creux=.016, matiere="Chene", deco=None, n=30, m=4, bois=.172):
    """Traverse de dossier cintrée vers l'arrière, entre les deux montants. Rend (point, côté, dessus, dehors) de sa belle face."""
    zc = (z0 + z1) / 2
    B = unit(vec(0, at(z1) - at(z0), z1 - z0))
    demi = np.interp(zc, [.45, .96], [.187, .176]) - .010
    s = np.linspace(-demi, demi, n + 1)
    f = s / demi
    O = vec(0, at(zc), zc)
    lame(t, s, _val(bas, f), _val(haut, f), e, O, X, B, matiere, ecart=-creux * (1 - f * f), chan=.004, m=m, use=.6, deco=deco)
    N = np.cross(X, B)
    return O + N * (e / 2 - creux), X, B, N


def _assise_cuir(t, z=.455):
    """Châssis de bois, cuir tendu et cloué de laiton."""
    for p, q in (((-.2, -.203), (.2, -.203)), ((-.186, .172), (.186, .172))):
        poutre(t, (*p, z - .024), (*q, z - .024), .03, .044, "Chene", use=.5, chanfrein=.004)
    for c in (-1, 1):
        poutre(t, (c * .202, -.2, z - .024), (c * .188, .17, z - .024), .03, .044, "Chene", use=.5, chanfrein=.004)
    coussin(t, (0, -.018, z + .0), X, Y, .405, .365, .05, "Cuir", bombe=.72, creux=.011, n=22, passepoil=0, carre=9., use=.5)
    for a, b, n in (((-.19, -.2205), (.19, -.2205), 13), ((-.206, -.19), (-.2, .15), 11), ((.206, -.19), (.2, .15), 11)):
        N = -Y if a[1] == b[1] else X * np.sign(a[0])
        L = np.array([(*a, z - .006), (*b, z - .006)])
        lame(t, grad(0, np.linalg.norm(L[1] - L[0]), .05), -.007, .007, .003, L[0], L[1] - L[0], Z if np.dot(np.cross(L[1] - L[0], Z), N) > 0 else -Z, "Cuir", chan=.001, m=1, use=.6, bout="Cuir", biseau=.0005)
        for i in range(n):
            p = L[0] + (L[1] - L[0]) * (i + .5) / n + N * .0016
            tourne_bois(t, [(.0052, -.001), (.005, .0008), (.0034, .0024), (0, .003)], p, "Laiton", 8, repere(N).T, use=.5)


def _volume_chaise(t):
    t.volume((0, -.01, .23), (.43, .44, .46))
    t.volume((0, .2, .71), (.40, .07, .52))
    return t.ancre("assise", (0, -.03, .47))


def Chaise():
    """Première chaise : dossier à étoile de compas, assise paillée."""
    t = Toile("Chaise", 21)
    at = _chassis_chaise(t)
    paillage(t, [(-.203, -.203), (.203, -.203), (.187, .172), (-.187, .172)], .445)
    haut = lambda f: .040 + .020 * np.exp(-(f / .34) ** 2) - .010 * np.exp(-((np.abs(f) - .62) / .2) ** 2)
    O, U, V, N = _traverse(t, at, .84, .94, lambda f: -.036 + .012 * np.cos(f * pi), haut)
    _traverse(t, at, .535, .595, lambda f: -.020 - .006 * np.cos(f * pi), lambda f: .020 + 0 * f, .016, .016)
    # Planche ajourée du milieu : un vase, avec l'étoile sur son ventre.
    z0, z1 = .575, .875
    y0, y1 = at(z0) + .016, at(z1) + .016
    S = unit(vec(0, y1 - y0, z1 - z0))
    L = (z1 - z0) / S[2]
    s = np.linspace(0, L, 34)
    w = np.interp(s / L, [0, .07, .12, .2, .35, .52, .68, .78, .84, .9, 1], [.030, .030, .019, .018, .036, .047, .036, .019, .018, .028, .032])
    w = np.convolve(np.pad(w, 2, mode="edge"), np.ones(5) / 5, "valid")
    lame(t, s, -w, w, .012, (0, y0, z0), S, -X, "Chene", chan=.003, m=4, use=.6)
    etoile(t, vec(0, y0, z0) + S * L * .52 + np.cross(S, -X) * .006, X, S, .034, .0055, jonc=True)
    for c in (-1, 1):
        for d in (.075, .122):
            entre(t, (c * d, at(z0) + .016 * (1 - (d / .17) ** 2), z0), (c * d, at(z1) + .016 * (1 - (d / .17) ** 2), z1), .0078, FUSEAU, cotes=9)
        cheville(t, (c * .176, at(.89) - .018, .89), -Y, .005, .004)
        cheville(t, (c * .183, at(.565) - .018, .565), -Y, .005, .004)
        bouquet(t, O + X * c * .062 + N * (.0006 + .016 * (.085 / .17) ** 2) + V * .004, X * c - V * .10, unit(N - X * c * .16), .058, .019)
    return _volume_chaise(t)


def ChaiseB():
    """Deuxième chaise : dossier à échelle, rameau de sauge sur la traverse haute, assise de cuir cloutée."""
    t = Toile("ChaiseB", 22)
    at = _chassis_chaise(t)
    _assise_cuir(t)
    for z0, z1, k in ((.55, .615, .8), (.675, .745, .9)):
        _traverse(t, at, z0, z1, lambda f: -.030 * k + .010 * np.cos(f * pi), lambda f: .024 * k + .011 * np.cos(f * pi) * (np.abs(f) < 1), .013, .020)
    O, U, V, N = _traverse(t, at, .81, .935, lambda f: -.045 + .014 * np.cos(f * pi), lambda f: .030 + .026 * np.cos(f * pi / 2) ** 2 + .006 * np.cos(f * pi * 3), .016, .022, n=40, m=5)
    for c in (-1, 1):
        pts = [O + U * c * a + V * b + N * (.022 * (a / .17) ** 2 - .0005) for a, b in ((.012, -.004), (.05, .014), (.09, .010), (.125, -.004))]
        rameau(t, pts, N, .036, .013, 3, .0045, tige=.0026)
        for z in (.583, .71, .872):
            cheville(t, (c * np.interp(z, [.45, .96], [.187, .176]), at(z) - .018, z), -Y, .005, .004)
    tourne_bois(t, [(.011, -.002), (.0115, .002), (.008, .005), (.004, .0062), (0, .0064)], O - V * .004, "Chene", 14, repere(N).T)
    return _volume_chaise(t)


def ChaiseC():
    """Troisième chaise : fuseaux, un montant recollé et ficelé, un barreau remplacé par une branche."""
    t = Toile("ChaiseC", 23)
    at = _chassis_chaise(t, barreau_neuf=True)
    paillage(t, [(-.203, -.203), (.203, -.203), (.187, .172), (-.187, .172)], .445, creux=.022)
    _traverse(t, at, .535, .595, lambda f: -.020 - .006 * np.cos(f * pi), lambda f: .020 + 0 * f, .016, .016)
    haut = lambda f: .030 + .030 * (1 - np.abs(f) ** 2.2) - .008 * np.exp(-((f - .28) / .07) ** 2)          # un éclat, là où elle est tombée
    O, U, V, N = _traverse(t, at, .83, .94, lambda f: -.034 + .006 * np.cos(f * pi), haut, n=44)
    for i, d in enumerate((-.128, -.077, -.026, .026, .077, .128)):
        k = .016 * (1 - (d / .17) ** 2)
        if i == 4:                                                 # le fuseau cassé, tenu par deux ligatures
            p, q = vec(d, at(.575) + k, .575), vec(d + .004, at(.87) + k, .87)
            entre(t, p, q, .0085, FUSEAU, "ChenePatine", 9)
            ligature(t, p + (q - p) * .36, q - p, X, .0082, .0082, 7, .0021)
            ligature(t, p + (q - p) * .64, q - p, X, .0082, .0082, 6, .0021)
        else:
            entre(t, (d, at(.575) + k, .575), (d, at(.87) + k, .87), .0085, FUSEAU, cotes=9)
    c = vec(-.1835, at(.66), .66)
    A = unit(vec(.011, at(.75) - at(.57), .18))
    P = ligature(t, c, A, X, .017, .018, 11, .0032)
    fin = P[-1]
    cordelette(t, courbe([P[-2], fin, fin + vec(-.006, -.008, -.012), fin + vec(-.010, -.010, -.045), fin + vec(-.006, -.006, -.075)], 6), .003)
    lame(t, [0, .09, .2, .26], [-.006, -.009, -.009, -.005], [.006, .009, .009, .005], .007, c - A * .13 + vec(-.019, 0, 0), A, Y if np.dot(np.cross(A, Y), -X) > 0 else -Y, "ChenePatine", chan=.002, m=1, use=.6)
    for s in (-1, 1):
        cheville(t, (s * .176, at(.885) - .018, .885), -Y, .005, .004)
    [bouquet(t, O + X * c_ * .010 + N * .0002, X * c_ + V * .10, N, .050, .018, .005) for c_ in (-1, 1)]
    return _volume_chaise(t)


def Tabouret():
    """Tabouret à trois pieds tournés, tenons traversants fendus et coincés."""
    t = Toile("Tabouret", 31)
    z = .455
    rondelle(t, (0, 0, z - .021), .168, .042, "Chene", creux=.008, use=.75)
    for i in range(3):
        a = i * TAU / 3 + pi / 6 + pi
        d = vec(cos(a), sin(a), 0)
        p, q = d * .158, d * .098 + Z * (z - .006)
        k0 = len(t.P)
        R = repere(q - p)
        L = np.linalg.norm(q - p)
        tourne_bois(t, [(r, s * L) for r, s in [(.014, -.03), (.0155, .04), (.018, .1), (.0185, .13), (.0135, .16), (.0132, .17), (.019, .19), (.0195, .205), (.0135, .225), (.015, .3), (.0195, .5), (.0215, .66), (.0205, .74), (.0145, .78), (.0145, .79), (.021, .81), (.019, .85), (.0155, .9), (.0155, 1.)]], p, "ChenePatine", 16, R.T, sale=.5)
        scie(t, k0, (0, 0, 0), -Z, R[2])
        u = unit(vec(-d[1], d[0], 0))
        lame(t, [0, .03], -.0022, .0022, .004, q - u * .015 + Z * .0005, u, d, "BoisBout", chan=.0008, m=1, use=.4, biseau=0)
    for i in range(3):                                             # entretoises en triangle
        a, b = (k * TAU / 3 + pi / 6 + pi for k in (i, i + 1))
        r = .158 - .060 * .36
        zz = .155 + .02 * i
        p, q = vec(cos(a) * r, sin(a) * r, zz), vec(cos(b) * r, sin(b) * r, zz)
        entre(t, p, q, .0105, BARREAU, "Chene", 9)
    etoile(t, (0, 0, z - .0057), X, Y, .038, .0003, jonc=False)          # incrustée au creux de l'assise, elle affleure
    t.volume((0, 0, z / 2), (.30, .30, z))
    return t.ancre("dessus", (0, 0, z))


def Banc():
    """Banc d'une seule planche épaisse : bord d'écorce, fente arrêtée par deux clés papillon, pieds découpés."""
    t = Toile("Banc", 32)
    h, z, e = t.h, .46, .045
    s = stations(-.60, .60, .018)
    vague = lambda g, k: .145 + .010 * nuage(s[:, None], 2.1, g, 2) + k * .004 * nuage(s[:, None], 9, g + 1, 2)
    fente = lambda x: .018 + .012 * np.sin(x * 9) + .006 * nuage(np.stack([x, 0 * x, 0 * x], -1), 14, 5, 2)

    def deco(P):
        x, y = P[..., 0], P[..., 1]
        ouvre = np.clip((x - .12) / .48, 0, 1)
        d = np.abs(y - fente(x))
        f = np.exp(-(d / (.0035 + .0035 * ouvre)) ** 2) * (x > .11) * np.clip(ouvre * 5, 0, 1)
        creux = sum(np.exp(-((x - a) / .17) ** 2 - ((y + .02) / .12) ** 2) for a in (-.28, .27))
        return .013 * f + .0045 * creux + .0012 * nuage(P, 11, 2, 3), .26 * creux, f * 1.2 + .1 * np.clip(nuage(P, 4, 9, 2) * 2, 0, 1)
    lame(t, s, -vague(3, 1), vague(7, 1), e, (0, 0, z - e / 2), X, Y, "Chene", chan=.007, m=38, use=.6, deco=deco)
    for x in (.27, .45):                                           # clés papillon en bois sombre
        y = fente(np.array(x))
        for c in (-1, 1):
            queue(t, (x, y + c * .0125, z - .0024), Y * c, np.cross(Z, Y * c), .012, .026, .0255, .0022, "ChenePatine")
    for c in (-1, 1):
        x = c * .43
        sz = np.concatenate([grad(0, .12, .012), grad(.12, z - e + .004, .03)[1:]])
        w = np.interp(sz, [0, .03, .06, .2, .33, .42], [.145, .145, .128, .112, .116, .135])
        # Pied en deux joues : l'arche du bas est découpée dans la planche.
        arc = np.where(sz < .105, .075 * np.sqrt(np.clip(1 - (sz / .105) ** 2, 0, 1)), 0)
        for k in (-1, 1):
            b0, b1 = (arc, w) if k > 0 else (-w, -arc)
            lame(t, sz, b0, b1, .036, (x, 0, 0), Z, Y * 1, "Chene", chan=.004, m=3, use=.5, sale=np.clip(.4 - sz * 6, 0, .4)[:, None])
        for yy in (-.07, .07):
            bloc(t, (x, yy, z - .003), (.030, .05, .010), "BoisBout", arrondi=.002, eclat=.001, relief=.0004, maille=.05)
            cheville(t, (x + c * .018, yy * .8, z - e - .02), X * c, .007, .006)
    s = stations(-.535, .535, .05)
    f = np.abs(s) / .41
    hh = np.where(f > 1, .022, .027 - .011 * np.cos(np.clip(f, 0, 1) * pi) * 1.)
    lame(t, s, -hh, hh, .028, (0, 0, .215), X, Z, "Chene", chan=.004, m=3, use=.65)
    for c in (-1, 1):
        lame(t, [-.045, 0, .05], [-.007, -.0085, -.011], [.007, .0085, .011], .012, (c * .4585, 0, .215), Z, X, "ChenePatine", chan=.002, m=1, use=.7)
    feuille_bois(t, (-.05, -.0140, .215), X, -Y, .10, .030, .005)
    t.volume((0, 0, z - e / 2), (1.2, .31, e))
    for c in (-1, 1):
        t.volume((c * .43, 0, .21), (.05, .29, .42))
    return t.ancre("place_0", (-.28, 0, z)).ancre("place_1", (.27, 0, z))



# -- rangements ---------------------------------------------------------------------------
def _cadre(t, c, U, V, w, h, e, montant=.06, trav=.065, matiere="Chene", panneau_m="Volet", biseau=.03, chevilles=True, pas=.09):
    """Cadre à tenons chevillés et son panneau flottant. `c` : milieu de la belle face ; l'épaisseur part vers l'arrière."""
    c, U, V = vec(c), unit(U), unit(V)
    N = np.cross(U, V)
    o = c - N * e / 2
    for k in (-1, 1):
        # montants : S = V, belle face N ; traverses : S = U
        lame(t, grad(-h / 2, h / 2, .07), -montant / 2, montant / 2, e, o + U * k * (w - montant) / 2, V, -U, matiere, chan=.0035, m=3, use=.55)
        lame(t, grad(-w / 2 + montant - .004, w / 2 - montant + .004, .08), -trav / 2, trav / 2, e - .0012, o + V * k * (h - trav) / 2 - N * .0006, U, V, matiere, chan=.003, m=3, use=.5)
        if chevilles:
            for a in (-1, 1):
                for d in (-.016, .016):
                    cheville(t, c + U * k * (w / 2 - montant * .5) + V * (a * (h - trav) / 2 + d) - N * .002, N, .0042, .0035, "ChenePatine")
    pw, ph = w - 2 * montant, h - 2 * trav
    q = [c + U * a * pw / 2 + V * b * ph / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(4):                                            # baguette moulurée au bord de la rainure
        a, b = q[i], q[(i + 1) % 4]
        d = unit(b - a)
        dedans = np.cross(N, d)
        prof = [(-.002, -.006), (-.002, .0012), (.0025, .0016), (.0055, -.001), (.0065, -.0045), (.0075, -.008)]
        P = np.array([[p + dedans * x + N * y for x, y in prof] for p in (a, a + d * .0075, b - d * .0075, b)])
        for j, (x, y) in enumerate(prof):                         # onglet
            P[0, j], P[3, j] = a + (dedans + d) * x + N * y, b + (dedans - d) * x + N * y
        tend(t, P, matiere, bouts=(False, False), use=np.tile([0, .1, .6, .5, .1, 0], 4), sale=np.tile([0, 0, 0, 0, .3, .6], 4))
    panneau(t, c - N * .0115, U, V, pw + .006, ph + .006, panneau_m, biseau, .0075, use=.16 if panneau_m == "Volet" else .4, pas=pas)
    return t


def _tiroir(t, cx, yf, z0, z1, w, prof, tirage="anneau"):
    """Tiroir monté à queues d'aronde semi-recouvertes : joues fines, fond pris dans la rainure, façade moulurée."""
    zc, h, e = (z0 + z1) / 2, z1 - z0, .023
    lame(t, grad(-w / 2, w / 2, .05), -h / 2, h / 2, e, (cx, yf + e / 2, zc), X, Z, "Chene", chan=.003, m=3, use=.55)
    b, l = .020, .0025                                            # façade : champ relevé
    bord = lambda d: np.array([-d / 2, -d / 2 + .004, *grad(-d / 2 + .012, d / 2 - .012, .1), d / 2 - .004, d / 2])
    pw, ph = w - 2 * b, h - 2 * b
    dist = lambda u, v: np.minimum(pw / 2 - np.abs(u), ph / 2 - np.abs(v))
    relief(t, (cx, yf + .0002, zc), X, Z, bord(pw), bord(ph), lambda u, v: np.interp(dist(u, v), [0, .004, .012], [-.001, .0045, .0055]), "Chene",
           use=lambda u, v: np.interp(dist(u, v), [0, .004, .012, .03], [0, .8, .5, .08]), sale=lambda u, v: np.interp(dist(u, v), [0, .004], [.6, 0]), fil=0)
    hj = h - .018
    for c in (-1, 1):
        x = cx + c * (w / 2 - .0065)
        lame(t, grad(yf + .0215, yf + prof, .09), -hj / 2, hj / 2, .0125, (x, 0, zc - .004), Y, Z if c > 0 else -Z, "Chene", chan=.0015, m=2, use=.4)
        n = 4
        for i in range(n):
            z = zc - .004 + ((i + .5) / n - .5) * hj
            queue(t, (cx + c * w / 2, yf + .0145, z), Y, Z * c, hj / n * .80, hj / n * .52, .0165, .0007, "Chene")
    planche(t, (cx - w / 2 + .01, yf + prof - .008, zc - .008), (cx + w / 2 - .01, yf + prof - .008, zc - .008), hj - .02, .011, "Chene", haut=-Y)
    planche(t, (cx, yf + e - .002, z0 + .014), (cx, yf + prof - .01, z0 + .014), w - .018, .007, "ChenePatine")
    if tirage == "anneau":
        for dx in ((-.15, .15) if w > .45 else (0,)):
            anneau(t, (cx + dx, yf - .0053, zc + .012), -Y, .024, .0033)
    else:
        bouton(t, (cx, yf - .0053, zc), -Y, .0145, "Laiton")
    return t


def cuillere(t, p, d, matiere="Chene", l=.24):
    """Cuillère de bois, le cuilleron creusé."""
    p, d = vec(p), unit(vec(d))
    R = repere(d)
    L = [p + d * s * l for s in (0, .25, .5, .72)]
    tube(t, L, [.0058, .0045, .0042, .0052], matiere, 8, use=.5)
    P = []
    for r, z in ((.35, -.006), (.8, -.003), (1, .0035), (.93, .0048), (.7, .0005), (.3, -.002)):
        a = np.arange(14) * TAU / 14
        P.append(p + d * (l * .84) + (np.cos(a) * r * .034)[:, None] * d + (np.sin(a) * r * .023)[:, None] * R[0] + z * R[1])
    return tend(t, np.array(P), matiere, use=.4)


def Buffet():
    """Buffet de cuisine : bâti chevillé, portes et flancs à panneaux peints en vert sauge, un tiroir mal refermé."""
    t = Toile("Buffet", 41)
    h = t.h
    H, e = .96, .038
    xm, yf, yb = .672, -.214, .218                                 # axe des montants
    for c in (-1, 1):                                              # pieds tournés, montants
        for y in (yf, yb):
            tourne_bois(t, [(.018, 0), (.027, .003), (.034, .018), (.037, .034), (.033, .050), (.022, .061), (.0215, .064), (.029, .069), (.030, .075), (.029, .081), (.024, .088), (.024, .1)], (c * xm, y, 0), "ChenePatine", 20, sale=.7)
            poutre(t, (c * xm, y, .088), (c * xm, y, H - e), .052, .052, "Chene", (0, -1, 0), .005, .6, fente=False, pas=.12, use=.6)
    avant = yf - .026
    for z0, z1 in ((.118, .182), (.632, .662), (.884, .9225)):       # traverses de façade
        lame(t, grad(-xm + .02, xm - .02, .09), z0, z1, .034, (0, avant + .0185, 0), X, Z, "Chene", chan=.003, m=2, use=.5)
    for z0, z1 in ((.18, .634), (.66, .886)):
        lame(t, grad(z0, z1, .08), -.021, .021, .034, (0, avant + .018, 0), Z, -X, "Chene", chan=.003, m=2, use=.55)
    for c in (-1, 1):
        for z in (.15, .647, .903):
            for d in (-.011, .011):
                cheville(t, (c * (xm + d), avant + .003, z + d * .5), -Y, .0045, .004, "ChenePatine")
    # Portes
    for c in (-1, 1):
        x0, x1 = .0235, xm - .0275
        cx, w = c * (x0 + x1) / 2, x1 - x0
        fz0, fz1 = .1845, .6295
        _cadre(t, (cx, avant - .002, (fz0 + fz1) / 2), X, Z, w, fz1 - fz0, .024, .062, .066)
        for z in (fz0 + .034, fz1 - .034):
            penture(t, (c * (x1 + .012), avant - .002, z), -X * c, -Y, .185, .030)
            tube(t, [(c * (x1 + .002), avant - .006, z - .022), (c * (x1 + .002), avant - .006, z + .022)], .0058, "Fer", 9, use=.6)
        xa = c * (x0 + .031)
        lame(t, np.array([0, .01, .022, .04, .058, .070, .08]) - .04, np.array([-.004, -.013, -.0155, -.011, -.0155, -.013, -.004]), np.array([.004, .013, .0155, .011, .0155, .013, .004]), .003, (xa, avant - .003, .405), Z, -X, "Fer", chan=.001, m=2, use=.5, bout="Fer", biseau=.0006)
        anneau(t, (xa, avant - .0045, .421), -Y, .019, .003)
        for z in (.372, .438):
            clou(t, (xa, avant - .0045, z), -Y, .0042)
        lame(t, [-.006, .004], [-.0016, -.0024], [.0016, .0024], .0008, (xa, avant - .0046, .386), Z, -X, "Suie", chan=.0002, m=1, bout="Suie", biseau=0)
    # Tiroirs : celui de droite n'est jamais refermé.
    for c, ouvre in ((-1, 0.), (1, .105)):
        x0, x1 = .0235, xm - .0275
        _tiroir(t, c * (x0 + x1) / 2, avant - .0005 - ouvre, .6645, .8815, x1 - x0, .36)
    for x in (.18, .50):                                           # coulisseaux
        planche(t, (x, avant + .02, .6635), (x, yb, .6635), .03, .008, "ChenePatine")
    yt = avant - .0005 - .105
    cuillere(t, (.25, yt + .045, .692), (.9, .28, .02), "Osier")
    cuillere(t, (.21, yt + .060, .694), (.95, .12, .0), "ChenePatine", .26)
    # Flancs, dos, fonds
    for c in (-1, 1):
        U = Y * c
        _cadre(t, (c * (xm + .016), .002, (.118 + .9225) / 2), U, Z, .392, .8045, .024, .055, .075, chevilles=False, pas=.12)
    for i in range(5):
        x = (i - 2) * .262
        planche(t, (x, yb + .016 + .0008 * (i % 2), .12), (x, yb + .016 + .0008 * (i % 2), .9225), .264, .014, "ChenePatine", haut=Y)
    planche(t, (-xm, 0, .170), (xm, 0, .170), .42, .018, "ChenePatine")
    # Socle mouluré
    prof = [(-.012, .088), (.010, .088), *quart(.010, .088, .0, .118, 4, True), (.0, .118), (-.012, .124)]
    chem = [(-xm - .022, yb + .02, 0), (-xm - .022, avant - .001, 0), (xm + .022, avant - .001, 0), (xm + .022, yb + .02, 0)]
    moulure(t, chem, prof, "Chene")
    # Plateau : trois planches, chant en doucine, brûlure, auréole de cruche.
    zc = H - e / 2
    ys, larg = -.26, (.170, .182, .168)
    for i, l in enumerate(larg):
        serre, m, decos = [], 8, []
        if i == 1:
            serre, m = [(-.47, .05, .0045), (.18, .075, .0055)], 32
            decos = [brulure(-.47, -.005, .019), aureole(.18, .0, .052)]

        def usage(P):
            k = np.exp(-((P[..., 0] - .1) / .34) ** 2 - ((P[..., 1] + .16) / .1) ** 2)
            return .0009 * k + .0005 * nuage(P, 9, 4, 2), .3 * k, .12 * np.clip(nuage(P, 3.3, 6, 3) * 2 - .1, 0, 1)
        fin = .73 - (.0 if i else .0)
        s = stations(-fin, fin, .05, (fin - .01, .015, .005), *serre)
        b = np.full(len(s), ys + .0008)
        if i == 0:
            b = b + np.interp(s, [fin - .022, fin - .01, fin], [0, .003, .013])          # coin cogné
        lame(t, s, b, ys + l - .0008, e, (0, 0, zc + h(-.0008, .0008)), X, Y, "Chene", chan=.006, m=m, use=.65, deco=cumule(usage, *decos))
        ys += l
    sous = H - e
    prof = [(-.014, sous + .002), (.030, sous + .002), (.030, sous - .005), *quart(.030, sous - .005, .007, sous - .026, 5), (.007, sous - .026), (.003, sous - .031), (-.004, sous - .035), (-.014, sous - .035)]
    moulure(t, chem, prof, "ChenePatine")
    for _ in range(8):
        px, py, a, l = h(-.25, .2), h(-.2, -.1), h(-.4, .4), h(.03, .09)
        rayure(t, (px, py, H + .0006), (px + cos(a) * l, py + sin(a) * l, H + .0006))
    t.volume((0, .0, (H - e) / 2 + .0), (1.40, .47, H - e)).volume((0, 0, H - e / 2), (1.46, .52, e))
    t.ancre("dessus_0", (-.47, 0, H)).ancre("dessus_1", (.0, .04, H)).ancre("dessus_2", (.48, .03, H)).ancre("chandelle", (-.47, -.005, H))
    return t


def aureole(x, y, r, force=.5):
    """Trace ronde laissée par une cruche mouillée."""
    def deco(P):
        d = np.hypot(P[..., 0] - x, P[..., 1] - y)
        return 0 * d, 0 * d, force * np.exp(-((d - r) / .0055) ** 2) * np.clip(.7 + nuage(P, 16, 4, 2), 0, 1)
    return deco


def crochet(t, p, l=.06, r=.0034):
    """Crochet forgé : platine, tige recourbée, pointe roulée."""
    p = vec(p)
    lame(t, [-.022, -.014, 0, .014, .022], [-.004, -.0085, -.006, -.0085, -.004], [.004, .0085, .006, .0085, .004], .0028, p - Y * .0006, Z, -X, "Fer", chan=.0008, m=1, use=.5, bout="Fer", biseau=.0005)
    for z in (-.014, .014):
        clou(t, p + Z * z - Y * .002, -Y, .003)
    L = courbe([p - Y * .001, p + vec(0, -.016, -.003), p + vec(0, -.021, -.020), p + vec(0, -.024, -l + .012), p + vec(0, -.036, -l), p + vec(0, -.050, -l + .010), p + vec(0, -.053, -l + .026), p + vec(0, -.049, -l + .031)], 4)
    return tube(t, L, np.linspace(r, r * .62, len(L)), "Fer", 7, use=.65)


def Vaisselier():
    """Étagère murale : joues découpées, deux tablettes à galerie, dos à lames vertes, crochets sous la rive."""
    t = Toile("Vaisselier", 42)
    H, xj = .95, .6605
    sz = grad(0, .90, .0155)
    prof = courbe([(0, .045), (.022, .060), (.05, .052), (.085, .070), (.15, .165), (.21, .222), (.255, .226), (.30, .170), (.37, .140), (.44, .160), (.50, .196), (.545, .200), (.60, .150), (.67, .128), (.76, .150), (.84, .205), (.90, .215)], 6)
    d = np.interp(sz, prof[:, 0], prof[:, 1])
    for c in (-1, 1):
        lame(t, sz, .002, d, .026, (c * xj, 0, 0), Z, -Y, "Chene", chan=.004, m=3, use=.65) if c < 0 else lame(t, sz, -d, -.002, .026, (c * xj, 0, 0), Z, Y, "Chene", chan=.004, m=3, use=.65)
    # Dos à lames, baguette en creux entre chaque
    n, l = 9, 2 * (xj - .013) / 9
    for i in range(n):
        x = -(xj - .013) + l * (i + .5)
        lame(t, grad(.045, .905, .11), -l / 2 - .0008, l / 2 + .0008, .012, (x, -.0085 - .0008 * (i % 2), 0), Z, -X, "Volet", chan=.0035, m=3, use=.22, bout="BoisBout")
    # Tablettes : rainure à assiettes, chant arrondi, galerie de fuseaux
    k = 0
    for z, p in ((.222, .214), (.522, .186)):
        def gorge(P, p=p):
            y = P[..., 1]
            g = np.exp(-((y + p * .42) / .006) ** 2)
            return .0045 * g + .0005 * nuage(P, 9, 3, 2), .12 * np.exp(-((y + p) / .03) ** 2), .55 * g
        lame(t, grad(-xj + .008, xj - .008, .07), -p, -.013, .022, (0, 0, z - .011), X, Y, "Chene", chan=.005, m=22, use=.65, deco=gorge)
        yg = -p + .014
        tube(t, [(x, yg, z + .068) for x in grad(-xj + .006, xj - .006, .2)], .0068, "Chene", 10, use=.65)
        for i in range(9):
            entre(t, ((i - 4) * .158, yg, z - .002), ((i - 4) * .158, yg, z + .067), .0068, [(0, .7), (.12, .95), (.2, .6), (.34, .9), (.5, 1.12), (.66, .9), (.8, .6), (.88, .95), (1, .7)], "ChenePatine", 9)
        for c in (-1, 1):                                          # tenons traversants des tablettes
            for y in (-p * .3, -p * .72):
                bloc(t, (c * (xj + .0125), y, z - .011), (.007, .034, .013), "BoisBout", arrondi=.0015, eclat=.001, relief=.0003, maille=.05)
        for i in range(4):
            t.ancre(f"assiette_{k}", ((i - 1.5) * .31, -p * .42, z - .003))
            k += 1
    # Corniche et rive découpée du haut
    planche(t, (-xj - .026, -.117, .931), (xj + .026, -.117, .931), .234, .026, "Chene", chanfrein=.004, use=.6)
    chem = [(-xj - .013, -.0005, 0), (-xj - .013, -.216, 0), (xj + .013, -.216, 0), (xj + .013, -.0005, 0)]
    moulure(t, chem, [(-.012, .9195), (.0145, .9195), (.0145, .914), *quart(.0145, .914, .003, .898, 5), (.003, .898), (.001, .890), (-.012, .888)], "ChenePatine", use=.6)
    moulure(t, chem, [(-.02, .9435), (.0245, .9435), (.0265, .9465), (.0245, .9498), (-.02, .9498)], "Chene", use=.6)
    s = grad(-xj + .012, xj - .012, .0105)
    f = s / (xj - .012)
    feston = np.abs(np.sin(f * pi * 3.5)) ** .7
    b = .842 - .022 * feston - .030 * np.exp(-(f / .13) ** 2) + .030 * np.clip(1 - np.abs(np.abs(f) - 1) / .12, 0, 1)
    lame(t, s, b, .905, .016, (0, -.196, 0), X, Z, "Chene", chan=.003, m=3, use=.6)
    etoile(t, (0, -.2045, .853), X, Z, .0285, .005, jonc=True)
    # Rive du bas, qui porte les crochets
    b = .036 + .016 * (1 - np.abs(np.cos(f * pi * 3))) ** 1.0 - .014 * np.exp(-(f / .1) ** 2)
    lame(t, s, b, .150, .020, (0, -.0235, 0), X, Z, "Chene", chan=.003, m=3, use=.6)
    for i in range(6):
        x = (i - 2.5) * .222
        crochet(t, (x, -.0335, .112))
        t.ancre(f"crochet_{i}", (x, -.0335 - .036, .112 - .060 + .0035))
    for c in (-1, 1):                                              # pattes de fer clouées au mur
        x = c * .47
        lame(t, [-.055, -.03, .0, .03, .042, .05], [-.016, -.016, -.016, -.016, -.011, -.004], [.016, .016, .016, .016, .011, .004], .0035, (x, -.0165, .900), Z, -X, "Fer", chan=.001, m=1, use=.5, bout="Fer", biseau=.0008)
        for z in (.862, .886, .932):
            clou(t, (x, -.0182, z), -Y, .0052)
    for c in (-1, 1):
        feuille_bois(t, (c * (xj + .0128), -.120, .238 - .0), vec(0, .30, 1), X * c, .085, .028, .005)
    t.volume((0, -.11, .22), (1.36, .22, .05)).volume((0, -.10, .52), (1.36, .20, .05)).volume((0, -.12, .90), (1.40, .24, .10)).volume((0, -.012, .47), (1.36, .024, .90))
    return t


def _pilastre(t, x, z0, z1, y, large=.058):
    """Montant mouluré : trois cannelures, congés, dé au pied et petit chapiteau."""
    a, g = large / 2, .0068
    p = [(-.012, -a), (.004, -a), (.007, -a + .003)]
    for c in (-.0165, 0, .0165):
        p += [(.007, c - g), (.0022, c - g * .55), (.0008, c), (.0022, c + g * .55), (.007, c + g)]
    p += [(.007, a - .003), (.004, a), (-.012, a)]
    b = .070
    moulure(t, [(x, y, z0 + b), (x, y, z1 - b * .8)], p, "Chene", haut=X, sens=-1, use=.6, sale=.6, pas=.11)
    bloc(t, (x, y - .001, z0 + b / 2), (large + .006, .024, b), "Chene", fil=2, arrondi=.003, eclat=.002, relief=.0006, maille=.06, use=.6)
    bloc(t, (x, y - .001, z1 - b * .4), (large + .006, .024, b * .8), "Chene", fil=2, arrondi=.003, eclat=.002, relief=.0006, maille=.06, use=.5)
    for z in (z0 + b + .002, z1 - b * .8 - .002):
        tube(t, [(x - a - .003, y - .005, z), (x, y - .005, z), (x + a + .003, y - .005, z)], .0052, "ChenePatine", 8, use=.6)
    return t


def Bibliotheque():
    """Longue bibliothèque basse : montants cannelés, tablettes qui plient un peu, frise à l'étoile, dessus pour les souvenirs."""
    t = Toile("Bibliotheque", 43)
    h = t.h
    L, P, H = 2.35, .40, 1.42
    xs = (-1.118, -.373, .373, 1.118)
    yb = P / 2 - .012
    y0 = -.158                                                    # nu avant des montants
    zbas, zfr = .112, 1.305
    for i, x in enumerate(xs):
        bord = i in (0, 3)
        c = np.sign(x)
        if bord:                                                   # joues : cadre et deux panneaux
            _cadre(t, (x + c * .018, .017, (zbas + zfr) / 2 + .03), Y * c, Z, .340, zfr - zbas + .06, .022, .05, .07, panneau_m="Chene", chevilles=False, pas=.14)
            lame(t, grad(zbas - .02, zfr + .05, .12), -.170, .170, .014, (x - c * .003, .017, 0), Z, -Y if c > 0 else Y, "ChenePatine", chan=.002, m=2, use=.3)
        else:
            lame(t, grad(zbas - .02, zfr + .05, .1), -.170, .170, .030, (x, .017, 0), Z, Y, "ChenePatine", chan=.003, m=2, use=.35)
        _pilastre(t, x, .10, zfr + .008, y0 + .006)
    # Tablettes
    haut = ((.100, .125), (.512, .538), (.902, .928))
    r = 0
    for j, (z0, z1) in enumerate(haut):
        for i in range(3):
            a, b = xs[i] + .013, xs[i + 1] - .013
            s = grad(a, b, .045)
            u = (s - a) / (b - a)
            plie = 0 if j == 0 else -(.0025 + .002 * ((i + j) % 2)) * np.sin(u * pi)
            neuve = (i, j) == (2, 1)                               # une tablette remplacée, plus claire
            lame(t, s, -.148, yb - .008, z1 - z0, (0, 0, (z0 + z1) / 2), X, Y, "Osier" if neuve else "Chene", ecart=plie, chan=.004, m=4, use=.55,
                 deco=lambda P: (.0006 * nuage(P, 8, 2, 2), .15 * np.exp(-((P[..., 1] + .14) / .04) ** 2), .22 * np.clip((P[..., 1] - .05) / .14, 0, 1)))
            # porte-étiquette de laiton au milieu du chant
            m = (a + b) / 2
            zl = (z0 + z1) / 2 + (0 if j == 0 else -.003)
            yl = -.1482
            if j:
                lame(t, [-.026, -.021, .021, .026], [-.004, -.0095, -.0095, -.004], [.004, .0095, .0095, .004], .0016, (m, yl, zl), X, Z, "Laiton", chan=.0005, m=1, use=.5, bout="Laiton", biseau=.0003)
                lame(t, [-.017, .017], -.0058, .0058, .0008, (m, yl - .0008, zl), X, Z, "Enduit", chan=.0002, m=1, use=.1, sale=.25, bout="Enduit", biseau=0)
                for c in (-1, 1):
                    clou(t, (m + c * .0215, yl - .0006, zl), -Y, .0018, "Laiton")
            # Repère « rayon_i » : milieu de la tablette, sur le bois, 12 mm derrière son chant ; largeur libre 0.70 m, profondeur 0.30 m.
            t.ancre(f"rayon_{r}", (m, -.136, z1 + (float(np.min(plie)) if j else 0)))
            r += 1
        for x in xs[1:3]:                                          # tenons passants chevillés
            cheville(t, (x - .0158, -.10, (z0 + z1) / 2), -X, .004, .003)
    # Équerre de fer sous la tablette réparée
    xa, za = xs[3] - .010, .512
    lame(t, [0, .05, .10, .112], -.011, [.011, .011, .009, .003], .004, (xa - .001, -.07, za - .0005), -Z, Y, "Fer", chan=.001, m=1, use=.5, bout="Fer", biseau=.0006)
    lame(t, [0, .06, .12, .132], -.011, [.011, .011, .009, .003], .004, (xa, -.07, za - .0018), -X, Y, "Fer", chan=.001, m=1, use=.5, bout="Fer", biseau=.0006)
    for d in (.03, .085):
        clou(t, (xa - .0032, -.07, za - d), -X, .0045)
        clou(t, (xa - d, -.07, za - .004), -Z, .0045)
    # Dos : lames verticales
    n = 14
    l = (xs[3] - xs[0] - .02) / n
    for i in range(n):
        x = xs[0] + .01 + l * (i + .5)
        lame(t, grad(.10, zfr + .05, .2), -l / 2 - .0008, l / 2 + .0008, .011, (x, yb - .004 - .0008 * (i % 2), 0), Z, -X, "ChenePatine", chan=.0025, m=2, use=.3)
    # Plinthe découpée et moulurée
    s = grad(-1.147, 1.147, .024)
    f = np.abs(s) / 1.147
    b = np.where(f < .86, .010 + .026 * np.clip((.86 - f) / .05, 0, 1) ** .6 - .016 * np.exp(-(f / .06) ** 2), 0)
    lame(t, s, b, .104, .022, (0, -.170, 0), X, Z, "Chene", chan=.004, m=2, use=.65, sale=0.)
    for c in (-1, 1):
        lame(t, grad(-.160, .188, .05), 0, .104, .022, (c * 1.147, 0, 0), Y, Z * 1. if c > 0 else -Z, "Chene", chan=.004, m=2, use=.6) if c > 0 else \
            lame(t, grad(-.188, .160, .05), 0, .104, .022, (c * 1.147, 0, 0), -Y, Z, "Chene", chan=.004, m=2, use=.6)
    chem = [(-1.147, .188, 0), (-1.147, -.170, 0), (1.147, -.170, 0), (1.147, .188, 0)]
    moulure(t, chem, [(-.012, .098), (.0135, .098), (.0155, .102), (.0135, .1065), *quart(.0135, .1065, .0, .122, 4, True), (.0, .122), (-.012, .126)], "ChenePatine", use=.6)
    for x in (-.9, -.3, .3, .9):
        bloc(t, (x, .10, .05), (.06, .08, .102), "ChenePatine", fil=2, arrondi=.003, maille=.1)
    lame(t, [0, .05, .07], [0, 0, .004], [.004, .011, .0125], .035, (1.10, -.205, 0), Y, Z, "Osier", chan=.001, m=1, use=.5)          # la cale
    # Frise
    zf0, zf1 = zfr, 1.372
    lame(t, grad(-1.145, 1.145, .1), zf0, zf1, .020, (0, y0 + .006, 0), X, Z, "Chene", chan=.003, m=2, use=.5)
    yfr = y0 - .004
    etoile(t, (0, yfr - .0002, 1.3325), X, Z, .0215, .0055, jonc=True)
    for c in (-1, 1):
        zz = 1.3325
        rameau(t, [(c * .04, yfr - .0005, zz - .004), (c * .11, yfr - .0005, zz + .009), (c * .19, yfr - .0005, zz - .008), (c * .27, yfr - .0005, zz + .006), (c * .325, yfr - .0005, zz)], -Y, .036, .0125, 7, .0052, tige=.0026)
        lame(t, grad(-.155, .188, .1), zf0, zf1, .018, (c * 1.146, 0, 0), Y, Z, "Chene", chan=.003, m=1, use=.5)
    # Dessus : deux planches, corniche
    e, zc = .034, H - .017
    ys = -P / 2
    for i, l in enumerate((.208, .192)):
        serre, m, decos = [], 7, []
        if i == 0:
            serre, m, decos = [(.60, .045, .0045), (-.56, .07, .0055)], 36, [brulure(.60, -.075, .017, .9), aureole(-.56, -.09, .045, .4)]

        def poussiere(P):
            return .0006 * nuage(P, 8, 5, 2), .22 * np.exp(-((P[..., 1] + .19) / .035) ** 2), .18 * np.clip(nuage(P, 2.6, 8, 3) * 2, 0, 1)
        s = stations(-L / 2, L / 2, .06, (-L / 2 + .012, .012, .004), *serre)
        b = np.full(len(s), ys + .0008)
        if i == 0:
            b = b + np.interp(s, [-L / 2, -L / 2 + .012, -L / 2 + .024], [.012, .003, 0])
        lame(t, s, b, ys + l - .0008, e, (0, 0, zc), X, Y, "Chene", chan=.0055, m=m, use=.65, deco=cumule(poussiere, *decos))
        ys += l
    sous = H - e
    chem = [(-1.146, .186, 0), (-1.146, y0 - .003, 0), (1.146, y0 - .003, 0), (1.146, .186, 0)]
    moulure(t, chem, [(-.014, sous + .002), (.026, sous + .002), (.026, sous - .005), *quart(.026, sous - .005, .008, sous - .019, 5), (.008, sous - .019), (.0095, sous - .0225), (.008, sous - .026), (-.014, sous - .027)], "ChenePatine", use=.6)
    for i, x in enumerate((-.87, -.29, .29, .87)):
        t.ancre(f"expose_{i}", (x, 0, H))
    t.ancre("chandelle", (.60, -.075, H))
    t.volume((0, .005, (H - e) / 2), (2.30, .36, H - e)).volume((0, 0, zc), (L, P, e))
    return t


# -- livres ---------------------------------------------------------------------------------
def _dorure(t, O, U, V, N, rects, matiere, use, sale, saute=.10, large=.0011, leve=.00055):
    """Filets poussés au fer sur un plat de livre : la feuille d'or a sauté par endroits, surtout près des bords qu'on tient."""
    P, F, T = [], [], []
    for a0, b0, a1, b1 in rects:
        for (xa, ya), (xb, yb) in (((a0, b0), (a1, b0)), ((a1, b0), (a1, b1)), ((a1, b1), (a0, b1)), ((a0, b1), (a0, b0))):
            lg = np.hypot(xb - xa, yb - ya)
            n = max(2, int(lg / .0055))
            d = ((xb - xa) / lg, (yb - ya) / lg)
            for i in range(n):
                if t.h() < saute * (2.6 if min(i, n - 1 - i) < 2 else 1):
                    continue
                k = len(P)
                for q, c in ((i / n, -1), (i / n, 1), ((i + 1) / n, 1), ((i + 1) / n, -1)):
                    x, y = xa + (xb - xa) * q - d[1] * c * large / 2, ya + (yb - ya) * q + d[0] * c * large / 2
                    P.append(O + U * x + V * y + N * leve)
                    T.append((c * large / 2, q * lg))
                F.append([k, k + 1, k + 2, k + 3])
    P, F, T = np.array(P), np.array(F), np.array(T)
    a, b, c = P[F[0, 0]], P[F[0, 1]], P[F[0, 2]]
    if np.cross(b - a, c - a) @ N < 0:
        F = F[:, ::-1]
    return t.pose(P, F, T[F], matiere, use, sale, None, False)


def _livre(t, L, p, e, plat="Cuir", dos="Cuir", ton=(.1, 0.), nerfs=4, coins=None, titre=None, dore=True, fermoir=None, signet=None, motif=False, R=None, a=(0, 0, 0)):
    """Livre relié : plats biseautés, mors, dos rond à nerfs, tranchefile, tranche de pages gauchie. Debout, dos vers -Y."""
    b = Toile("livre", 1)
    b.h = t.h
    h = b.h
    u0, s0 = ton
    ep = .0032
    creux_dos = .006 + e * .10
    yd = -p / 2 + creux_dos                                        # où le dos rejoint les plats
    hx = e / 2
    al = h(.25, .8)
    for c in (-1, 1):
        k0 = len(b.P)
        bloc(b, (c * (hx - ep / 2), (yd + .0055 + p / 2) / 2, L / 2), (ep, p / 2 - yd - .0055, L), plat, arrondi=.0013, eclat=.0012, relief=.0003, maille=.045, use=.85, sale=s0, fil=2)
        b.C[-1][:, 0] = np.clip(b.C[-1][:, 0] + u0, 0, 1)
        b.C[-1][:, 2] = al
    # Dos
    ang = np.linspace(0, pi, 13)
    arc = lambda d: np.stack([-np.cos(ang) * (hx + d * .25), yd - np.sin(ang) ** .85 * (creux_dos + d) + np.where(np.abs(np.cos(ang)) > .9, .0030, 0)], 1)
    zn = [L * (.14 + .72 * i / max(1, nerfs - 1)) for i in range(nerfs)]
    st = [(0, -.0012), (.0015, .0004), (.006, 0)]
    for z in zn:
        st += [(z - .0055, 0), (z - .0035, .0012), (z - .0012, .0027), (z + .0012, .0027), (z + .0035, .0012), (z + .0055, 0)]
    st += [(L - .006, 0), (L - .0015, .0004), (L, -.0012)]
    A, us, sa = [], [], []
    for z, d in st:
        o, i = arc(d), arc(-.0022)[::-1]
        A.append(np.concatenate([np.c_[o, np.full(13, z)], np.c_[i * [.93, 1], np.full(13, z)]]))
        bosse = np.clip(d / .0027, 0, 1)
        frot = (.10 + .62 * bosse * np.clip(1 + nuage(np.c_[o * 30, np.full(13, z * 9)], 2, 3, 2), .3, 1.4)) * np.sin(np.clip(ang, .3, pi - .3)) + u0
        if z < .002 or z > L - .002:
            frot = frot + .5
        us.append(np.r_[frot, np.zeros(13)]), sa.append(np.full(26, s0) + np.r_[.35 * (np.abs(np.cos(ang)) > .85), np.full(13, .3)])
    k0 = len(b.P)
    tend(b, np.array(A), dos, use=np.clip(np.concatenate(us), 0, 1), sale=np.clip(np.concatenate(sa), 0, 1), alea=al, bouts=(False, False))
    for iz, sens in ((0, -1), (-1, 1)):                              # chant du dos, en tête et en pied
        r = np.array(A[iz])
        f = [(i, i + 1, 24 - i, 25 - i) for i in range(12)]
        if sens < 0:
            f = [q[::-1] for q in f]
        q = r[:, :2]
        b.pose(r, f, q[np.array(f)], dos, .5, .2, al)
        P_ = b.P[-1]
        nrm = np.cross(P_[f[3][1]] - P_[f[3][0]], P_[f[3][2]] - P_[f[3][0]])
        if nrm[2] * sens < 0:
            b.F[-1], b.T[-1] = b.F[-1][:, ::-1], b.T[-1][:, ::-1]
    # Plats : un double filet, un cadre intérieur et un fleuron aux fers, dorés ou à froid.
    cuir = plat == "Cuir"
    or_ = ("Laiton", .55, .1) if dore else (dos if cuir else "Cuir", .0, .9)
    ya, yb = yd + .011, p / 2 - .006
    hy, hz, ym = (yb - ya) / 2, L / 2 - .007, (ya + yb) / 2
    for c in (-1, 1):
        O, N = vec(c * hx, ym, L / 2), X * c
        _dorure(b, O, Y, Z, N, [(-hy, -hz, hy, hz), (-hy + .0026, -hz + .0026, hy - .0026, hz - .0026)][:2 if cuir else 1], *or_, .1 if dore else 0)
        if cuir:
            _dorure(b, O, Y, Z, N, [(-hy * .58, -hz * .62, hy * .58, hz * .62)], *or_, .2 if dore else 0, .0009)
        if motif:
            etoile(b, O + N * .0004, Y * c, Z, p * .15, .0011, or_[0], or_[0], jonc=False, use=or_[1])
    # Pages
    px, y0, y1, z0, z1 = hx - ep - .0002, yd - .001, p / 2 - .0038, .0035, L - .0035
    n = int(np.clip(px * 2 / .0013, 12, 34))
    vs = np.linspace(-px, px, n + 1)
    g = [h(-1, 1) for _ in range(n + 1)]
    lig = lambda v: np.interp(v, vs, np.array(g))
    tache = lambda v: np.clip(.20 + .32 * lig(v), 0, 1)
    galbe = lambda v: -.0035 * (1 - (v / px) ** 2) * min(1, e / .03)
    relief(b, (0, y1, 0), Z, X, grad(z0, z1, .07), vs, lambda u, v: galbe(v) + .00035 * lig(v), "Enduit", .2, lambda u, v: tache(v), fil=0)
    bout = np.linspace(y0, y1, 4)
    for O, U, V, z in ((Z * z1, X, Y, 1), (Z * z0, Y, X, -1)):
        if z > 0:
            relief(b, O, U, V, vs, bout, lambda u, v: .0003 * lig(u), "Enduit", .2, lambda u, v: np.clip(tache(u) + .15, 0, 1))
        else:
            relief(b, O, U, V, bout, vs, lambda u, v: .0003 * lig(v), "Enduit", .2, lambda u, v: tache(v), fil=0)
    for k in (-3, -2, -1):                                           # le bord suit la tranche creusée
        q = b.P[k]
        if np.ptp(q[:, 1]) > .02:
            m = q[:, 1] > y1 - 1e-4
            q[m, 1] += galbe(q[m, 0])
    # Tranchefiles de fil, deux couleurs
    for z in (z1 + .0006, z0 - .0006):
        q = np.c_[-np.cos(ang[1:-1]) * (hx - .0042), yd - np.sin(ang[1:-1]) ** .85 * (creux_dos - .0036) + .001, np.full(11, z)]
        for i in range(10):
            tube(b, [q[i], q[i + 1]], .0015, "LinIndigo" if i % 2 else "LinAmbre", 5, bouts=(False, False), use=.3)
    # Filets dorés et pièce de titre
    bande = lambda za, zb, d, mat, us_: tend(b, np.array([np.c_[arc(d)[1:-1], np.full(11, z)] for z in np.linspace(za, zb, 2 if zb - za < .004 else 3)]), mat, ferme=False, use=us_, alea=h(.5, .9))
    if dore:
        for z in zn:
            for s in (-1, 1):
                bande(z + s * .0085 - .0005, z + s * .0085 + .0005, .00035, "Laiton", .5)
    if titre and nerfs > 1:
        za, zb = zn[-2] + .0115, zn[-1] - .0115
        bande(za, zb, .0005, titre, .25)
        for z in (za + .002, zb - .003):
            bande(z, z + .0009, .0008, "Laiton", .6)
        for i in range(2):                                          # lettres : on devine un titre
            zl = za + (zb - za) * (.36 + .28 * i)
            for j in range(3, 8):
                if h() < .85:
                    q = (arc(.0009)[j] + arc(.0009)[j + 1]) / 2
                    d = unit(arc(0)[j + 1] - arc(0)[j])
                    w = e * .045
                    lame(b, [-w, w], -.0009, .0009 + h(0, .0009), .0004, (*q, zl), (*d, 0), Z, "Laiton", chan=.0001, m=1, use=.5, bout="Laiton", biseau=0)
    if motif:
        q = arc(.0004)[6]
        etoile(b, (q[0], q[1], (zn[0] + zn[1]) / 2), X, Z, min(.009, e * .22), .0011, "Laiton", "Laiton", jonc=False)
    if coins:
        l = .020 + e * .1
        for c in (-1, 1):
            for z, s in ((0, 1), (L, -1)):
                q = vec(c * (hx - ep / 2), p / 2, z)
                tri = np.array([(.0008, -.0008), (.0008, l * .5), (.0008, l), (-l * .46, l * .46), (-l, -.0008), (-l * .5, -.0008)])
                cad = [q + np.c_[np.full(6, x), tri[:, 0] * k - (0 if k == 1 else .0006), (tri[:, 1] * k + (0 if k == 1 else .0006)) * s] for x, k in ((-ep / 2 - .0009, .95), (-ep / 2 - .0004, 1), (ep / 2 + .0004, 1), (ep / 2 + .0009, .95))]
                tend(b, np.array(cad), coins, use=.55, sale=.1)
                if coins != "Cuir":
                    clou(b, q + vec(c * (ep / 2 + .0006), -l * .30, l * .30 * s), X * c, .0017, coins)
    if fermoir:
        for z in (L * .28, L * .72):
            y = p / 2
            M = [(-hx - .0008, y - .030, z), (-hx - .0012, y - .004, z), (-hx * .8, y + .0016, z), (hx * .8, y + .0016, z), (hx + .0012, y - .004, z), (hx + .0008, y - .026, z)]
            tube(b, M, 1., "Cuir", plat=(.011, .0016), haut=X, use=.5)
            for c in (-1, 1):
                lame(b, [0, .004, .016, .020], [-.0035, -.0075, -.0075, -.004], [.0035, .0075, .0075, .004], .0014, (c * (hx + .0018), y - .034, z), Y, Z * c, fermoir, chan=.0004, m=1, use=.5, bout=fermoir, biseau=.0003)
                clou(b, (c * (hx + .0024), y - .024, z), X * c, .0022, fermoir)
    if signet:
        x = h(-.3, .3) * e
        Q = courbe([(x, y1 - .02, z0 + .001), (x + .001, y1 + .0045, z0 + .0005), (x + .004, y1 + .010, z0 + .0015), (x + .010, y1 + .024, z0 + .003)], 4)
        tube(b, Q, 1., signet, plat=(.007, .0007), haut=Z, use=.3)
    return t.coud(b, R, a)


LIVRES = {
    "LivreA": dict(L=.245, p=.168, e=.052, plat="Cuir", dos="Cuir", ton=(.06, .30), nerfs=5, coins="Laiton", titre="LinIndigo", motif=True),
    "LivreB": dict(L=.212, p=.142, e=.034, plat="LinSauge", dos="Cuir", ton=(.30, 0.), nerfs=4, coins="Cuir", titre="Cuir", motif=False),
    "LivreC": dict(L=.292, p=.198, e=.070, plat="Cuir", dos="Cuir", ton=(.0, .55), nerfs=5, coins="Fer", titre=None, dore=False, fermoir="Fer", motif=True),
    "LivreD": dict(L=.182, p=.122, e=.026, plat="LinIndigo", dos="LinIndigo", ton=(.12, 0.), nerfs=3, coins=None, titre="Cuir", signet="LinAmbre"),
    "LivreE": dict(L=.226, p=.152, e=.044, plat="Enduit", dos="Enduit", ton=(.1, .28), nerfs=4, coins=None, titre="Cuir", dore=False, signet="LinSauge"),
    "LivreF": dict(L=.262, p=.178, e=.058, plat="Cuir", dos="Cuir", ton=(.48, 0.), nerfs=5, coins="Laiton", titre="LinSauge", fermoir="Laiton", motif=False),
}


def _fait_livre(nom):
    def f():
        t = Toile(nom, 50 + ord(nom[-1]) - 65)
        k = LIVRES[nom]
        _livre(t, **k)
        t.volume((0, 0, k["L"] / 2), (k["e"], k["p"], k["L"]))
        return t
    f.__name__, f.__doc__ = nom, "Livre relié, debout, dos vers l'avant."
    return f


LivreA, LivreB, LivreC, LivreD, LivreE, LivreF = (_fait_livre(n) for n in LIVRES)


def PileLivres():
    """Cinq livres posés à plat, un peu de travers, comme on les laisse après une soirée."""
    t = Toile("PileLivres", 60)
    R0 = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float)        # l'épaisseur devient la hauteur, le dos reste vers -Y
    z = 0
    for nom, lacet, dx, dy, k in (("LivreC", .03, 0, 0, {}), ("LivreA", -.14, .008, .004, dict(signet="LinSauge")), ("LivreF", .10 + 0., -.012, -.004, dict(fermoir=None, ton=(.2, .1), coins=None)), ("LivreE", -.24, .010, .006, {}), ("LivreD", .34, -.006, .002, {})):
        f = {**LIVRES[nom], **k}
        R = tourne(Z, lacet) @ R0
        m = f["L"] / 2
        _livre(t, **f, R=R, a=vec(dx, dy, z + f["e"] / 2) - R @ vec(0, 0, m))
        z += f["e"] + .0006
    t.volume((0, 0, z / 2), (.27, .18, z))
    return t.ancre("dessus", (0, 0, z))



# -- chambre et coin lecture ---------------------------------------------------------------
def Lit():
    """Lit de chêne : tête sculptée (étoile de compas, deux rameaux de sauge), sommier de lattes et de corde lacée."""
    t = Toile("Lit", 51)
    h = t.h
    xp, yp = .770, 1.0215
    for c in (-1, 1):
        for y, haut in ((yp, 1.262), (-yp, .600)):
            tourne_bois(t, [(.026, 0), (.036, .004), (.041, .022), (.037, .044), (.027, .056), (.0265, .060), (.036, .066), (.037, .072), (.036, .078), (.030, .086)], (c * xp, y, 0), "Chene", 22, sale=.7)
            poutre(t, (c * xp, y, .080), (c * xp, y, haut), .078, .068, "Chene", (0, -1, 0), .009, .6, fente=False, pas=.10, use=.65)
            k = 1. if haut > 1 else .92
            tourne_bois(t, [(r * k, z * k) for r, z in [(.040, -.004), (.040, .010), (.034, .016), (.022, .020), (.019, .028), (.021, .033), (.034, .050), (.040, .068), (.039, .084), (.030, .103), (.018, .117), (.0125, .121), (.0135, .126), (.011, .133), (0, .137)]], (c * xp, y, haut), "ChenePatine", 24, sale=.6)
    # Marques d'encoches sur le poteau de tête : une par hiver passé ici.
    for i in range(9):
        z = .78 + .0125 * i + (.006 if i > 4 else 0)
        rayure(t, (-xp - .012, yp - .0352, z), (-xp + .008 + h(-.003, .003), yp - .0352, z + h(-.0015, .0015)), -Y, .0026, "Suie", .1, .5)
    # Longs pans, moulurés, lustrés au milieu : c'est là qu'on s'assoit.
    for c in (-1, 1):
        x = c * .7655
        s = grad(-yp + .03, yp - .03, .05)
        z0, z1 = .235, .452
        S, B = (Y, Z) if c > 0 else (-Y, Z)
        lame(t, s, z0, z1, .046, (x, 0, 0), S, B, "Chene", chan=.007, m=4, use=.7,
             deco=lambda P: (.0009 * nuage(P, 6, 4, 2), .34 * np.exp(-(P[..., 1] / .42) ** 2) * np.clip((P[..., 2] - .33) / .1, 0, 1), .18 * np.clip((.30 - P[..., 2]) / .07, 0, 1)))
        for z in (.262, .420):
            tube(t, [(x + c * .0225, y, z) for y in grad(-yp + .036, yp - .036, .4)], .0058, "ChenePatine", 8, use=.7)
        poutre(t, (c * .7265, -.975, .381), (c * .7265, .975, .381), .034, .036, "ChenePatine", chanfrein=.003, pas=.4, use=.3)
        for y in (-yp, yp):
            for z in (.30, .39):
                cheville(t, (c * (xp + .038), y + h(-.004, .004), z), X * c, .0085, .007, "ChenePatine")
    # Traverses de tête et de pied
    for y, z0, z1 in ((yp, .235, .52), (-yp, .235, .452)):
        lame(t, grad(-.74, .74, .1), z0, z1, .040, (0, y, 0), X, Z, "Chene", chan=.005, m=3, use=.55)
        for c in (-1, 1):
            for z in (z0 + .05, z1 - .05):
                cheville(t, (c * xp, y - .034, z), -Y, .0075, .006, "ChenePatine")
    # Lattes et corde
    ys = [-.89 + .178 * i for i in range(11)]
    for i, y in enumerate(ys):
        planche(t, (-.738, y + h(-.006, .006), .4085), (.738, y + h(-.006, .006), .4085), .088, .019, "Osier" if i == 4 else "Chene", fleche=-.003, pas=.2, use=.5)
    trous = [y + .089 for y in ys[:-1]]
    ligne = []
    r = .0062
    for i, y in enumerate(trous):
        c = 1 if i % 2 == 0 else -1
        ligne += [(-c * .792, y, .398), (-c * .74, y, .4025), (-c * .3, y, .3985), (c * .3, y, .3985), (c * .74, y, .4025), (c * .792, y, .398)]
        if i < len(trous) - 1:
            ligne += [(c * .7955, y + .018, .397), (c * .7955, y + .16, .397)]
    cordelette(t, ligne, r, maille=2.6)
    for c, y in ((-1, trous[0]), (-1 if len(trous) % 2 == 0 else 1, trous[-1])):       # nœuds d'arrêt
        cordelette(t, rond((c * .799, y, .398), Y, Z, .0095, 12), .006, ferme=True)
        cordelette(t, courbe([(c * .799, y, .390), (c * .806, y + .006, .370), (c * .7965, y + .004, .335)], 5), .0045)
    for i, y in enumerate(trous):                                   # œillets de bois dur
        for c in (-1, 1):
            tourne_bois(t, [(.0135, -.002), (.0135, .0015), (.0115, .003), (.0068, .0026)], (c * .7885, y, .398), "ChenePatine", 12, repere(X * c).T)
    # Tête : bâti, trois panneaux, fronton en accolade
    yf = yp - .018
    for x in (-.255, .255):
        lame(t, grad(.50, 1.09, .09), -.034, .034, .034, (x, yp, 0), Z, -X, "Chene", chan=.004, m=3, use=.5)
    for cx, w in ((-.511, .444), (0, .444), (.511, .444)):
        panneau(t, (cx, yf + .012, .795), X, Z, w + .012, .56, "ChenePatine", .040, .009, use=.5, pas=.05)
        planche(t, (cx, yf + .030, .51), (cx, yf + .030, 1.09), w + .01, .010, "ChenePatine", haut=Y)
        for a, b in (((cx - w / 2, .52), (cx - w / 2, 1.07)), ((cx + w / 2, .52), (cx + w / 2, 1.07)), ((cx - w / 2, 1.07), (cx + w / 2, 1.07)), ((cx - w / 2, .52), (cx + w / 2, .52))):
            tube(t, [(a[0], yf + .003, a[1]), (b[0], yf + .003, b[1])], .0062, "Chene", 8, use=.6)
    s = stations(-.735, .735, .028)
    f = np.abs(s) / .735
    fronton = lambda f: 1.198 + .232 * (np.cos(np.clip(f / .78, 0, 1) * pi) * .5 + .5) ** .85 + .045 * np.exp(-((f - 1.02) / .12) ** 2)
    lame(t, s, 1.068, fronton(f), .036, (0, yp, 0), X, Z, "Chene", chan=.004, m=6, use=.5)
    L = np.c_[s, np.full(len(s), yp - .004), fronton(f) + .008]
    L[0, 0], L[-1, 0] = -.7335, .7335
    tube(t, L, 1., "ChenePatine", plat=(.058, .020), use=.7)
    tube(t, L + vec(0, -.0195, -.0145), .0058, "Chene", 8, use=.7)
    ye, ze = yf - .0002, 1.245
    etoile(t, (0, ye, ze), X, Z, .092, .016, jonc=True)
    tube(t, rond((0, ye, ze), X, Z, .1165, 40), .0028, "ChenePatine", 6, ferme=True, use=.5)
    for i in range(16):                                             # perles entre les deux joncs
        a = (i + .5) * TAU / 16
        tourne_bois(t, [(.0038, -.001), (.0036, .0016), (.002, .0032), (0, .0037)], (cos(a) * .1102, ye, ze + sin(a) * .1102), "Chene", 7, repere(-Y).T, use=.6)
    for c in (-1, 1):
        P = [(c * .135, ye, 1.165), (c * .235, ye, 1.205), (c * .345, ye, 1.198), (c * .46, ye, 1.142), (c * .575, ye, 1.122), (c * .655, ye, 1.142)]
        rameau(t, P, -Y, .088, .031, 7, .0125, tige=.0062)
        feuille_bois(t, (c * .128, ye, 1.158), vec(c * .25, 0, -1), -Y, .062, .024, .010, vrille=c)
    # Pied de lit : planche basse, chapeau galbé
    s = stations(-.735, .735, .05)
    f = s / .735
    hz = .548 + .034 * np.cos(f * pi / 2) ** 2
    lame(t, s, .440, hz, .030, (0, -yp, 0), X, Z, "Chene", chan=.004, m=3, use=.55)
    L = np.c_[s, np.full(len(s), -yp), hz + .006]
    L[0, 0], L[-1, 0] = -.7335, .7335
    tube(t, L, 1., "ChenePatine", plat=(.064, .022), use=.8)
    for x in (-.49, 0, .49):
        panneau(t, (x, -yp - .0153, .492), X, Z, .43, .070, "ChenePatine", .012, .006, use=.5, fil=0)
    t.volume((0, 0, .24), (1.60, 2.02, .44)).volume((0, yp, .66), (1.62, .078, 1.32)).volume((0, -yp, .34), (1.62, .07, .68))
    # Le matelas (1.46 × 1.96) se pose sur les lattes, à z = 0.42.
    return t.ancre("matelas", (0, 0, .42)).ancre("oreiller_0", (-.36, .74, .42)).ancre("oreiller_1", (.36, .74, .42))


CX, CYA, CYR, CE = .500, -.290, .295, .024                          # coffre : demi-largeur, nu avant, nu arrière, épaisseur


def Coffre():
    """Coffre de marin : planches à queues d'aronde, cerclages de fer, serrure de laiton, poignées de corde, équipet."""
    t = Toile("Coffre", 52)
    h = t.h
    rang = [(.050, .198), (.200, .352), (.354, .500)]
    for j, (z0, z1) in enumerate(rang):
        ecl = lambda P: (.0011 * nuage(P, 7, 6, 3) + .002 * np.clip(nuage(P, 3, 9, 2) - .45, 0, 1), .10 * nuage(P, 4, 2, 2), .30 * np.clip((.16 - P[..., 2]) / .11, 0, 1))
        lame(t, grad(-CX, CX, .05), z0 + .0006, z1 - .0006, CE, (0, CYA + CE / 2, 0), X, Z, "Porte", chan=.003, m=5, use=.55, deco=ecl)
        lame(t, grad(-CX, CX, .1), z0 + .0006, z1 - .0006, CE, (0, CYR - CE / 2, 0), -X, Z, "Porte", chan=.003, m=3, use=.45)
        for c in (-1, 1):
            a, b = (CYA + CE - .002, CYR - CE + .002) if c > 0 else (-CYR + CE - .002, -CYA - CE + .002)
            lame(t, grad(a, b, .07), z0 + .0006, z1 - .0006, CE, (c * (CX - CE / 2), 0, 0), Y * c, Z, "Porte", chan=.003, m=4, use=.55, deco=ecl)
            for k in range(2):                                     # queues d'aronde vues de face
                z = z0 + (z1 - z0) * (.27 + .46 * k)
                queue(t, (c * (CX - CE / 2 - .0006), CYA, z), X * c, Z * c, .030, .046, CE - .002, .0009)
    planche(t, (-CX + .01, 0, .058), (CX - .01, 0, .058), CYR - CYA - .03, .018, "ChenePatine")
    for y in (-.19, 0, .19):
        poutre(t, (-CX + .02, y, .0255), (CX - .02, y, .0255), .05, .047, "ChenePatine", chanfrein=.004)
    # Plinthe
    chem = [(-CX, CYR, 0), (-CX, CYA, 0), (CX, CYA, 0), (CX, CYR, 0)]
    moulure(t, chem, [(-.004, .002), (.017, .002), (.020, .005), (.020, .066), (.0165, .072), *quart(.0165, .072, .004, .086, 4, True), (.004, .086), (-.004, .088)], "Chene", use=.75, sale=.5, pas=.10)
    for c in (-1, 1):
        for z in (.022, .050):
            queue(t, (c * (CX + .010), CYA - .020, z), X * c, Z * c, .010, .017, .0165, .0007)
    # Cerclages : une bande devant, une derrière, des équerres aux angles
    for x in (-.27, .27):
        sz = np.array([.004, .03, .060, .068, .075, .082, .089, .096, .12, .18, .25, .32, .39, .45, .494])
        lame(t, sz, -.0185, .0185, .0035, (x, CYA - .0012, 0), Z, -X, "Fer", chan=.001, m=2, use=.55, bout="Fer", biseau=.0008, ecart=np.interp(sz, [0, .066, .075, .082, .089, .096, .5], [.0205, .0205, .0160, .0095, .0050, .0012, .0003]))
        for z in (.13, .235, .34, .455):
            clou(t, (x + h(-.002, .002), CYA - .0030, z), -Y, .0068)
        clou(t, (x, CYA - .0234, .036), -Y, .0068)
        lame(t, grad(.10, .488, .06), -.0185, .0185, .0035, (x, CYR + .0012, 0), Z, X, "Fer", chan=.001, m=1, use=.4, bout="Fer", biseau=.0008)
        for z in (.16, .30, .43):
            clou(t, (x, CYR + .0026, z), Y, .0068)
        # charnon fixe : deux bagues autour de l'axe, à (y = 0.31, z = 0.50)
        for d in (-.0125, .0125):
            tube(t, [(x + d - .0055, .31, .50), (x + d + .0055, .31, .50)], .0062, "Fer", 12, use=.6)
            tube(t, [(x + d, .2975, .470), (x + d, .2985, .486), (x + d, .3045, .495)], 1., "Fer", plat=(.011, .0035), haut=-Y, use=.5)
        tube(t, [(x - .0225, .31, .50), (x + .0225, .31, .50)], .0028, "Fer", 8, use=.6)
    for c in (-1, 1):
        for z0, s in ((.468, -1), (.118, 1)):
            for axe in (0, 1):
                S = (-X * c if axe == 0 else Y)
                N = -Y if axe == 0 else X * c
                O = vec(c * (CX + .0008), CYA - .0010, z0)
                B = np.cross(N, S)
                lame(t, [0, .05, .095, .112, .122], [-.014, -.014, -.0125, -.008, -.002], [.014, .014, .0125, .008, .002], .003, O, S, B, "Fer", chan=.0008, m=1, use=.6, bout="Fer", biseau=.0006)
                for d in (.035, .088):
                    clou(t, O + S * d + N * .0014, N, .0052)
    # Serrure
    s = np.array([-.062, -.052, -.036, -.018, .0, .022, .040, .050])
    w = np.array([.006, .020, .030, .034, .040, .043, .043, .038])
    lame(t, s, -w, w, .004, (0, CYA - .0016, .440), Z, -X, "Laiton", chan=.0012, m=2, use=.5, bout="Laiton", biseau=.0008)
    tourne_bois(t, [(.0125, -.001), (.0125, .0015), (.0095, .003), (.0065, .0026), (.0062, -.0005), (0, -.0008)], (0, CYA - .0034, .425), "Laiton", 16, repere(-Y).T, use=.6, sale=.8)
    peau = Peau(t, lambda m: m == "Laiton", ((-.06, CYA - .02, .37), (.06, CYA + .02, .51)))
    for k in range(13):                                                                            # la clé qui cherche son trou, la nuit, en mer
        a, d, l = h(-2.9, .3), h(.014, .020), h(.006, .019)
        peau.griffe((cos(a) * d, CYA - .0036, .425 + sin(a) * d), (cos(a + h(-.25, .25)) * (d + l), CYA - .0036, .425 + sin(a) * (d + l)), -Y, h(.0006, .0012))
    lame(t, [-.013, -.002, .0], [-.0019, -.0015, -.0008], [.0019, .0015, .0008], .0008, (0, CYA - .0038, .424), Z, -X, "Suie", chan=.0001, m=1, bout="Suie", biseau=0)
    tourne_bois(t, [(.0036, -.0005), (.0036, .0004), (0, .0005)], (0, CYA - .0052, .4255), "Suie", 10, repere(-Y).T)
    for a in range(5):
        x, z = ((-.031, .478), (.031, .478), (-.030, .440), (.030, .440), (0, .386))[a]
        clou(t, (x, CYA - .0032, z), -Y, .0036, "Laiton")
        peau.rond((x, CYA - .0036, z), -Y, .0046, .0026, .7, a, sale=.85, matiere="Cuivre")
        if a in (0, 3):                                                                        # l'eau de mer a séché sous deux rivets seulement
            peau.coulure((x, CYA - .0036, z - .004), -Y, .030, .010, force=.55, sale=.9, graine=a)
    etoile(t, (0, CYA - .0004, .245), X, Z, .078, .0095, jonc=True)
    # Poignées : taquets percés, erse de corde garnie de cuir
    for c in (-1, 1):
        xo = c * (CX + .0125)
        sz = grad(-.115, .115, .012)
        b = np.interp(np.abs(sz), [0, .05, .075, .095, .115], [.034, .034, .030, .018, .006])
        lame(t, sz, -b * .55, b, .028, (xo, 0, .372), Y * c, Z, "ChenePatine", chan=.005, m=3, use=.75)
        for y in (-.088, .088):
            clou(t, (xo + c * .0135, y, .376), X * c, .0065)
        L = courbe([(xo - c * .002, -.062, .382), (xo + c * .016, -.063, .379), (xo + c * .025, -.058, .345), (xo + c * .027, -.040, .292), (xo + c * .027, 0, .272), (xo + c * .027, .040, .292), (xo + c * .025, .058, .345), (xo + c * .016, .063, .379), (xo - c * .002, .062, .382)], 7)
        corde(t, L, .0095, tours=22)
        k = len(L) // 2
        tube(t, L[k - 7:k + 8], .0122, "Cuir", 10, use=.7)
        for i in (k - 7, k + 7):
            d = unit(L[min(i + 1, len(L) - 1)] - L[i - 1])
            R = repere(d)
            tube(t, rond(L[i], R[0], R[1], .0122, 12), .0022, "Corde", 5, ferme=True)
        for y in (-.062, .062):
            tube(t, rond((xo + c * .0145, y, .380), Y, Z, .0125, 14), .0035, "Corde", 6, ferme=True, use=.5)
    # Équipet : petite case à gauche, avec son couvercle entrebâillé
    planche(t, (-.34, CYA + CE - .002, .405), (-.34, CYR - CE + .002, .405), .115, .012, "Chene", haut=X)
    planche(t, (-.40, CYA + CE - .002, .354), (-.40, CYR - CE + .002, .354), .135, .010, "Chene")
    # Éraflures du quai
    for _ in range(12):
        x, z, a, l = h(-.45, .45), h(.11, .30), h(-.35, .35), h(.03, .10)
        rayure(t, (x, CYA - .0006, z), (x + cos(a) * l, CYA - .0006, z + sin(a) * l), -Y, .0018, "Porte", .95)
    t.volume((0, 0, .25), (1.04, .62, .50))
    return t.ancre("charniere", (0, .31, .50)).ancre("butin", (.06, 0, .068)).ancre("equipet", (-.41, 0, .360))


def Couvercle():
    """Couvercle bombé du coffre. Origine : l'axe des charnières ; le couvercle s'étend vers -Y. Une carte est collée dessous."""
    t = Toile("Couvercle", 53)
    h = t.h
    y0, y1 = CYA - .31 - .012, CYR - .31 + .004                     # avant, arrière
    ym, demi = (y0 + y1) / 2, (y1 - y0) / 2
    mur, fl = .052, .128
    Rr = (demi ** 2 + fl ** 2) / (2 * fl)
    zc = mur + fl - Rr
    am = np.arcsin(demi / Rr)
    P = lambda a, r: vec(0, ym + sin(a) * r, zc + cos(a) * r)
    L = CX + .012
    n, e = 9, .019
    for i in range(n):                                              # douves
        a = -am + 2 * am * (i + .5) / n
        N = vec(0, sin(a), cos(a))
        larg = 2 * am * Rr / n - .0012

        def patine(Q):
            return .0008 * nuage(Q, 7, 3, 3), .16 * np.exp(-((Q[..., 1] - y0) / .12) ** 2) * np.exp(-(Q[..., 0] / .2) ** 2), .20 * np.clip(nuage(Q, 3, 5, 3) * 2 - .2, 0, 1)
        lame(t, grad(-L, L, .07), -larg / 2, larg / 2, e, P(a, Rr - e / 2) + N * h(-.0006, .0006), X, np.cross(N, X), "Porte", chan=.003, m=3, use=.6, deco=patine)
    for y, sens in ((y0 + .010, 1), (y1 - .010, -1)):
        lame(t, grad(-L, L, .08), .0008, mur + .006, .020, (0, y, 0), X * sens, Z, "Porte", chan=.003, m=3, use=.65)
    moulure(t, [(-L, y1 - .004, 0), (-L, y0, 0), (L, y0, 0), (L, y1 - .004, 0)], [(-.003, .0012), (.007, .0012), (.0095, .004), (.0095, .012), (.007, .016), (.003, .020), (-.003, .021)], "Chene", use=.75)
    sy = grad(-demi + .004, demi - .004, .024)
    arc = np.sqrt(np.maximum(0, Rr ** 2 - sy ** 2)) + zc
    for c in (-1, 1):
        lame(t, sy, .0008, arc - .0085, .022, (c * (L - .022), ym, 0), Y * c, Z, "Porte", chan=.002, m=5, use=.5) if c > 0 else lame(t, sy, .0008, arc - .0085, .022, (c * (L - .022), ym, 0), -Y, Z, "Porte", chan=.002, m=5, use=.5)
    # Cerclages
    for x in (-.27, .27, -L + .019, L - .019):
        w = .037 if abs(x) < .4 else .030
        aa = np.linspace(-am, am, 27)
        Q = [P(a, Rr + .0014) + X * x for a in aa]
        Q = [vec(x, y0 - .0012, .024)] + [vec(x, y0 - .0012, mur - .004)] + Q + [vec(x, y1 + .0012, mur - .004), vec(x, y1 + .0012, .018)]
        tube(t, Q, 1., "Fer", plat=(w, .0036), haut=-Y, use=.6)
        for a in np.linspace(-am * .9, am * .9, 7):
            clou(t, P(a, Rr + .003) + X * (x + h(-.002, .002)), vec(0, sin(a), cos(a)), .0066)
        clou(t, (x, y0 - .003, .034), -Y, .0062)
    for x in (-.27, .27):                                           # charnon mobile
        tube(t, [(x - .0062, 0, 0), (x + .0062, 0, 0)], .0062, "Fer", 12, use=.6)
        tube(t, [(x, y1 + .0012, .026), (x, y1 + .002, .012), (x, -.004, .0045)], 1., "Fer", plat=(.0115, .0036), haut=-Y, use=.5)
    # Moraillon : il descend sur la serrure
    tube(t, [(-.017, y0 - .007, .030), (.017, y0 - .007, .030)], .0045, "Laiton", 10, use=.6)
    lame(t, np.array([.030, .040, .060, .070]) + 0., [-.017, -.017, -.012, -.004], [.017, .017, .012, .004], .003, (0, y0 - .0018, 0), Z, -X, "Laiton", chan=.0008, m=1, use=.5, bout="Laiton", biseau=.0005, ecart=np.array([.002, .0, .0, 0]))
    lame(t, [-.050, -.044, -.030, -.010, .010, .028], [-.006, -.0125, -.0145, -.0115, -.013, -.0155], [.006, .0125, .0145, .0115, .013, .0155], .0034, (0, y0 - .0075, 0), Z, -X, "Laiton", chan=.001, m=2, use=.6, bout="Laiton", biseau=.0008)
    for c in (-1, 1):
        clou(t, (c * .009, y0 - .0026, .050), -Y, .003, "Laiton")
    bouton(t, (0, y0 - .0088, -.034), -Y, .0068, "Laiton", rosace=False)
    feuille_bois(t, (-.052, y0 - .0002, .0365), -X, -Y, .075, .021, .0045, "Porte")
    feuille_bois(t, (.052, y0 - .0002, .0365), X, -Y, .075, .021, .0045, "Porte")
    # La carte collée dessous : elle se lit quand le couvercle est relevé.
    nu, nv, r = 12, 14, Rr - e - .0012
    u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij")
    ang = .52 - v * 1.04
    coin = np.clip((u - .86) / .14, 0, 1) * np.clip((v - .84) / .16, 0, 1)
    rr = r - .0006 * nuage(np.stack([u * 3, v * 3, 0 * u], -1), 2, 4, 2) - .022 * coin ** 1.5
    Q = np.stack([-.30 + .60 * u, ym + np.sin(ang) * rr, zc + np.cos(ang) * rr], -1)
    i, j = (k.ravel() for k in np.meshgrid(np.arange(nu), np.arange(nv), indexing="ij"))
    f = np.stack([i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1], 1)
    uv = np.stack([u.ravel(), v.ravel()], 1)
    bord = (np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v)) < .02) * 1.
    t.pose(Q.reshape(-1, 3), f, uv[f], "Carte", .5 * bord.ravel(), .35 * bord.ravel())
    t.pose((Q + np.stack([0 * u, np.sin(ang), np.cos(ang)], -1) * .0006).reshape(-1, 3), f[:, ::-1], uv[f[:, ::-1]], "Carte", 0, .3)
    for a, b in ((0, 0), (nu, 0), (0, nv)):
        p = Q[a, b] + (Q[nu // 2, nv // 2] - Q[a, b]) * .05
        an = .52 - (b / nv) * 1.04
        clou(t, P(an * .95, r - .0010) + X * p[0], -vec(0, sin(an), cos(an)), .0045, "Laiton")
    t.volume((0, ym, .045), (2 * L, 2 * demi, .088)).volume((0, ym, .128), (2 * L, .44, .095))
    return t.ancre("prise", (0, y0 - .01, .02))


def Chevet():
    """Table de chevet : pieds tournés, un tiroir, une tablette basse, la trace du bougeoir."""
    t = Toile("Chevet", 54)
    h = t.h
    H, xm, ym = .60, .186, .146
    for c in (-1, 1):
        for d in (-1, 1):
            poutre(t, (c * xm, d * ym, .405), (c * xm, d * ym, H - .026), .036, .036, "Chene", (0, -1, 0), .004, .5, fente=False, pas=.06, use=.6)
            poutre(t, (c * xm, d * ym, .135), (c * xm, d * ym, .205), .034, .034, "Chene", (0, -1, 0), .004, .5, fente=False, pas=.04, use=.6)
            tourne_bois(t, bagues(.203, .407, .0175, [(0, .86), (.03, .98), (.06, .98), (.09, .7), (.12, .62), (.16, .74), (.3, .96), (.42, 1.), (.55, .88), (.72, .62), (.80, .54), (.84, .56), (.87, .84), (.9, .9), (.93, .84), (.95, .64), (1, .8)]), (c * xm, d * ym, 0), "Chene", 16)
            tourne_bois(t, bagues(0, .137, .0175, [(0, .58), (.03, .8), (.14, .92), (.28, .80), (.36, .56), (.40, .54), (.46, .7), (.66, .96), (.8, .98), (.88, .74), (.92, .7), (1, .86)]), (c * xm, d * ym, 0), "Chene", 16, sale=.7)
    for c in (-1, 1):                                               # flancs et dos
        lame(t, grad(-ym, ym, .05), .428, H - .025, .018, (c * (xm + .004), 0, 0), Y * c, Z, "Chene", chan=.003, m=3, use=.45)
        for z in (.45, .55):
            cheville(t, (c * (xm + .0175), -ym, z), X * c, .004, .003, "ChenePatine")
    lame(t, grad(-xm, xm, .06), .428, H - .025, .016, (0, ym + .004, 0), -X, Z, "Chene", chan=.003, m=2, use=.4)
    for z0, z1 in ((.420, .436), (H - .038, H - .025)):
        lame(t, grad(-xm + .015, xm - .015, .06), z0, z1, .024, (0, -ym - .003, 0), X, Z, "Chene", chan=.002, m=2, use=.5)
    _tiroir(t, 0, -ym - .0165, .4372, .5612, 2 * (xm - .0185) - .002, .27, tirage="bouton")
    planche(t, (0, -ym, .433), (0, ym, .433), .30, .006, "ChenePatine")
    for c in (-1, 1):
        bouquet(t, (c * .040, -ym - .0222, .4985), X * c, -Y, .062, .022, .0055)
    # Tablette basse, échancrée aux pieds
    s = stations(-.190, .190, .03, (-.166, .012, .003), (.166, .012, .003))
    ech = np.where(np.abs(s) > .166, .126, .150)
    lame(t, s, -ech, ech, .016, (0, 0, .170), X, Y, "Chene", chan=.003, m=5, use=.55, deco=lambda P: (.0006 * nuage(P, 9, 3, 2), 0 * P[..., 0], .2 * np.clip(nuage(P, 6, 2, 2) * 2, 0, 1)))
    # Dessus
    decos = cumule(brulure(.120, .045, .0185, 1.), aureole(-.09, -.03, .036, .45), lambda P: (.0005 * nuage(P, 9, 6, 2), .22 * np.exp(-((P[..., 1] + .17) / .03) ** 2), 0 * P[..., 0]))
    for a, b, m, serre in ((-.190, .0012, 30, [(-.09, .05, .0055)]), (.0020, .190, 34, [(.120, .042, .0045)])):
        s = stations(-.23, .23, .03, *serre)
        lame(t, s, a, b, .024, (0, 0, H - .012), X, Y, "Chene", chan=.005, m=m, use=.7, deco=decos)
    chem = [(-xm - .012, ym + .012, 0), (-xm - .012, -ym - .014, 0), (xm + .012, -ym - .014, 0), (xm + .012, ym + .012, 0)]
    moulure(t, chem, [(-.012, H - .0235), (.019, H - .0235), (.019, H - .027), *quart(.019, H - .027, .004, H - .040, 4), (.004, H - .040), (-.012, H - .042)], "ChenePatine", use=.6)
    t.volume((0, 0, .505), (.46, .38, .19)).volume((0, 0, .205), (.41, .33, .41))
    return t.ancre("chandelle", (.120, .045, H)).ancre("livre", (-.09, -.02, H)).ancre("bas", (0, 0, .178))


def Fauteuil():
    """Fauteuil de lecture : bas, larges accoudoirs, cuir capitonné, une pièce recousue sur l'assise."""
    t = Toile("Fauteuil", 55)
    h = t.h
    xa = .325
    dos = courbe([(0, .335, 0), (0, .262, .20), (0, .245, .36), (0, .292, .66), (0, .372, .985)], 6)
    at = lambda z: float(np.interp(z, dos[:, 2], dos[:, 1]))
    for c in (-1, 1):
        ligne = dos + X * c * (xa - .012)
        poutre(t, ligne[0], ligne[-1], .044, .048, "Chene", (0, 1, 0), .007, .5, axe=ligne, use=.65)
        tourne_bois(t, [(.018, -.006), (.019, .001), (.012, .005), (.012, .008), (.020, .0145), (.022, .021), (.019, .028), (.010, .0335), (0, .035)], ligne[-1] - Z * .001, "ChenePatine", 16)
        tourne_bois(t, bagues(0, .245, .030, [(0, .5), (.03, .74), (.10, .86), (.20, .78), (.27, .50), (.30, .48), (.34, .74), (.38, .8), (.42, .74), (.46, .54), (.62, .78), (.82, 1.), (.92, 1.), (1, .86)]), (c * xa, -.315, 0), "Chene", 22, sale=.7)
        poutre(t, (c * xa, -.315, .24), (c * xa, -.315, .385), .052, .052, "Chene", (0, -1, 0), .006, .6, fente=False, pas=.05, use=.65)
        tourne_bois(t, bagues(.383, .590, .024, [(0, 1.), (.05, 1.), (.09, .7), (.13, .66), (.2, .84), (.38, 1.06), (.52, 1.), (.72, .68), (.8, .62), (.84, .9), (.88, .96), (.92, .9), (1., .9)]), (c * xa, -.315, 0), "Chene", 20)
        # Accoudoir : large palette, lustrée au bout par la main
        za0, za1 = .600, .574
        p, q = vec(c * (xa + .004), -.392, za0), vec(c * (xa - .010), at(.58) + .012, za1)
        S = unit(q - p)
        L = np.linalg.norm(q - p)
        s = stations(0, L, .03, (.012, .012, .004))
        f = s / L
        ext = np.interp(f, [0, .012, .04, .09, .3, .6, .85, 1], [.028, .044, .054, .059, .055, .040, .026, .022])
        itr = np.interp(f, [0, .012, .04, .09, .3, .6, .85, 1], [.028, .044, .053, .057, .050, .038, .028, .022])
        B = np.cross(Z, S)
        bas, haut = (-ext, itr) if c > 0 else (-itr, ext)
        centre = vec(c * (xa + .004), -.33, 0)
        lame(t, s, bas, haut, .030, p, S, B, "Chene", chan=.007, m=8, use=.75, ecart=.006 * np.sin(f * pi),
             deco=lambda P, k=centre: (.0016 * np.exp(-((P[..., 0] - k[0]) / .04) ** 2 - ((P[..., 1] + .29) / .1) ** 2), .45 * np.exp(-((P[..., 1] + .34) / .13) ** 2), .12 * np.clip(nuage(P, 7, 3, 2) * 2, 0, 1)))
        for d in (-.011, .011):
            cheville(t, (c * xa + d, -.315, .6135), Z, .0055, .003, "ChenePatine")
        peint(t, ride(boule((c * (xa + .004), -.33, .60), (.07, .11, .05)), .02, 14, 6), .022, .95, .92, .05, lambda m: m == "Chene", Z)      # la paume, au bout de l'accoudoir
        # Traverses de côté, fuseaux
        S2 = Y * c
        y_a, y_b = -.30, .262
        s = grad(min(y_a * c, y_b * c), max(y_a * c, y_b * c), .05)
        lame(t, s, .262, .372, .030, (c * xa, 0, 0), S2, Z, "Chene", chan=.004, m=3, use=.5)
        for i in range(5):
            y = -.215 + i * .096
            zt = za0 + (za1 - za0) * (y + .392) / (q[1] + .392) - .012 + .004
            entre(t, (c * (xa + .002), y, .366), (c * (xa + .003), y, zt), .0125, FUSEAU, "Chene", 12)
        for z in (.285, .35):
            cheville(t, (c * (xa + .026), -.315, z), X * c, .006, .005, "ChenePatine")
            cheville(t, (c * xa, -.341, z), -Y, .006, .005, "ChenePatine")
    s = grad(-xa + .02, xa - .02, .03)                              # ceinture avant chantournée
    f = s / (xa - .02)
    lame(t, s, .300 - .028 * np.cos(f * pi * 2) ** 2 * (np.abs(f) < .76) - .010 * (np.abs(f) >= .76), .374, .028, (0, -.322, 0), X, Z, "Chene", chan=.004, m=4, use=.6)
    lame(t, grad(-xa + .02, xa - .02, .08), .262, .36, .028, (0, .252, 0), -X, Z, "Chene", chan=.004, m=2, use=.4)
    for z in (.13,):                                                # entrejambe
        entre(t, (-xa, -.315, z), (xa, -.315, z), .0155, cotes=12)
        for c in (-1, 1):
            entre(t, (c * xa, -.315, z + .03), (c * (xa - .012), at(z + .03), z + .03), .0145, cotes=12)
    planche(t, (0, -.305, .3655), (0, .250, .352), .60, .014, "ChenePatine")
    for i in range(5):                                              # sangles sous l'assise
        planche(t, ((i - 2) * .115, -.30, .3515), ((i - 2) * .115, .24, .338), .055, .003, "Cuir", bout="Cuir", chanfrein=.0008)
    # Assise
    V = unit(vec(0, 1, -.055))
    N = np.cross(X, V)
    ca = vec(0, -.045, .412)
    coussin(t, ca, X, V, .590, .575, .075, "Cuir", bombe=.70, creux=.016, n=34, passepoil=.0058, use=.55, plis=1.5, carre=7., flanc=.058)
    # Une pièce recousue au fil d'ambre
    pc = ca + X * .115 - V * .135
    u_, v_ = np.meshgrid(np.linspace(-1, 1, 9), np.linspace(-1, 1, 9), indexing="ij")
    faces = [p for p in t.P if len(p) == 35 * 35]
    sus = max(faces, key=lambda p: p[:, 2].max())

    def pose_sur(P):
        d = ((sus[None, :, :2] - P[:, None, :2]) ** 2).sum(-1)
        k = np.argsort(d, 1)[:, :4]
        w = 1 / (np.take_along_axis(d, k, 1) + 1e-6)
        return (sus[k][..., 2] * w).sum(1) / w.sum(1)
    Q = pc + (u_ * .052)[..., None] * X + (v_ * .044 * (1 + .06 * u_))[..., None] * V
    Q = Q.reshape(-1, 3)
    z = pose_sur(Q)
    bord = np.maximum(np.abs(u_), np.abs(v_)).ravel()
    Q[:, 2] = z + np.where(bord > .99, -.0005, .0022)
    i, j = (k.ravel() for k in np.meshgrid(np.arange(8), np.arange(8), indexing="ij"))
    f = np.stack([i * 9 + j, (i + 1) * 9 + j, (i + 1) * 9 + j + 1, i * 9 + j + 1], 1)
    t.pose(Q, f, (Q[:, :2] + 1)[f], "Cuir", np.where(bord > .99, .8, .55), np.where(bord > .99, .2, 0), .95)
    for k in range(4):
        for m in range(8):
            w = -.86 + 1.72 * m / 7
            a, b = ((w, -.9), (.9, w), (w, .9), (-.9, w))[k]
            d = ((0, 1), (1, 0), (0, 1), (1, 0))[k]
            G = np.array([pc + X * (a + d[0] * e_) * .052 + V * (b + d[1] * e_) * .044 for e_ in (-.11, 0, .11)])
            G[:, 2] = pose_sur(G) + np.array([.0016, .0036, .0016])
            tube(t, G, .0011, "LinAmbre", 5, use=.5)
    # Dossier capitonné, incliné
    zb, zh = .455, .945
    V = unit(vec(0, at(zh) - at(zb), zh - zb))
    cd = vec(0, at((zb + zh) / 2 - .018) - .028, (zb + zh) / 2 - .022)
    N = np.cross(X, V)
    bt = [(x, y) for y, xs in ((.52, (-.56, 0, .56)), (.06, (-.30, .30)), (-.40, (-.56, 0, .56))) for x in xs]
    voisins = [(p_, q_) for i_, p_ in enumerate(bt) for q_ in bt[i_ + 1:] if .2 < abs(p_[1] - q_[1]) < .6 and abs(p_[0] - q_[0]) < .5]
    bords = [((x_, y_), (x_, 1.02 * np.sign(y_))) for x_, y_ in bt if abs(y_) > .3] + [((x_, y_), (1.02 * np.sign(x_), y_)) for x_, y_ in bt if abs(x_) > .5] + [((x_, y_), (1.02 * np.sign(x_), y_)) for x_, y_ in bt if abs(x_) == .30]
    coussin(t, cd, X, V, .580, .530, .105, "Cuir", bombe=.74, creux=.004, n=58, passepoil=.0058, boutons=bt, use=.45, plis=1.1, carre=8., flanc=.030, capiton=voisins + bords)
    lame(t, grad(-.255, .255, .08), -.290, .290, .014, cd - N * .050, V, X if np.dot(np.cross(V, X), -N) > 0 else -X, "ChenePatine", chan=.003, m=4, use=.35)
    # Traverse haute, cintrée, à étoile
    zc = .955
    s = grad(-xa + .024, xa - .024, .022)
    f = s / (xa - .024)
    V = unit(vec(0, at(.985) - at(.90), .085))
    O = vec(0, at(zc), zc)
    lame(t, s, -.032 + .006 * np.cos(f * pi), .016 + .046 * np.cos(f * pi / 2) ** 1.6, .028, O, X, V, "Chene", chan=.005, m=5, use=.65)
    N = np.cross(X, V)
    etoile(t, O + N * .0138 + V * .014, X, V, .030, .006, jonc=True)
    for c in (-1, 1):
        rameau(t, [O + N * .0135 + X * c * a + V * b for a, b in ((.046, .006), (.10, .010), (.16, .0), (.215, -.006))], N, .038, .0135, 4, .005, tige=.003)
    t.volume((0, -.03, .24), (.70, .66, .47)).volume((0, .30, .72), (.68, .17, .58))
    for c in (-1, 1):
        t.volume((c * (xa + .002), -.06, .54), (.11, .64, .15))
    return t.ancre("assise", (0, -.06, .465)).ancre("accoudoir", (xa + .004, -.30, .617))


PENTE_LUTRIN = 28.                                                  # degrés : inclinaison du plan, le bas vers le lecteur (-Y)


def Lutrin():
    """Pupitre du journal : colonne tournée, pied en croix, plan gainé de cuir, tablette à plumes, deux doigts de laiton."""
    t = Toile("Lutrin", 56)
    a = radians(PENTE_LUTRIN)
    V, N = vec(0, cos(a), sin(a)), vec(0, -sin(a), cos(a))
    # Pied : deux patins croisés à mi-bois, qui relèvent leurs bouts
    for k, (S, demi) in enumerate(((X, .235), (Y, .215))):
        s = grad(-demi, demi, .0125)
        f = np.abs(s) / demi
        haut = np.interp(f, [0, .17, .24, .34, .6, .82, .93, 1], [.098, .098, .090, .070, .050, .046, .036, .018])
        bas = np.where(f < .74, .020 * np.clip((.74 - f) / .12, 0, 1) ** .7, 0) + .0
        bas = bas + np.where(f > .95, (f - .95) * .12, 0)
        B = Z
        lame(t, s, bas, haut, .058 - .003 * k, (0, 0, 0), S, B, "Chene", chan=.006, m=4, use=.65, sale=np.full((len(s), 1), .12))
        for c in (-1, 1):
            tourne_bois(t, [(.012, -.002), (.0125, .002), (.0085, .0045), (.006, .0035), (.0045, .006), (0, .007)], S * c * demi * .845 + np.cross(S, Z) * .0278 * (1 if k == 0 else -1) + Z * .024, "ChenePatine", 14, repere(np.cross(S, Z) * (1 if k == 0 else -1)).T)
    # Colonne
    prof = [(.044, .092), (.046, .100), (.046, .112), (.040, .119), (.030, .124), (.029, .130), (.036, .140), (.038, .148), (.036, .156), (.027, .166), (.025, .174), (.028, .20), (.036, .26), (.0395, .315), (.037, .37), (.030, .43), (.0245, .48), (.0235, .490), (.031, .497), (.034, .505), (.034, .512), (.031, .520), (.0235, .527),
            (.023, .535), (.0245, .58), (.0265, .66), (.027, .74), (.0255, .800), (.0245, .810), (.032, .818), (.036, .827), (.036, .836), (.032, .845), (.027, .851), (.028, .870), (.036, .887), (.038, .903)]
    tourne_bois(t, prof, (0, 0, 0), "Chene", 28, sale=.6)
    # Tête : chapeau, deux consoles découpées, dosseret à l'étoile
    zt = .903
    bloc(t, (0, 0, zt + .012), (.115, .115, .030), "ChenePatine", arrondi=.005, eclat=.003, relief=.0008, maille=.05, use=.7, fil=0)
    c0 = vec(0, 0, 1.020)                                            # milieu du plan, face du dessus
    ep = .020
    sous = lambda y: c0[2] + (y * sin(a) - ep) / cos(a)
    for x in (-.118, 0, .118):
        y = grad(-.165, .170, .0125)
        b = np.where(np.abs(y) < .055, zt + .020, zt + .020 + (sous(y) - zt - .030) * np.clip((np.abs(y) - .055) / .115, 0, 1) ** .55)
        b = np.minimum(b, sous(y) - .010)
        lame(t, y, b, np.maximum(b + .006, sous(y) + .002), .024, (x, 0, 0), Y, Z, "Chene", chan=.003, m=3, use=.55)
    planche(t, (-.13, -.052, .940), (.13, -.052, .940), .050, .016, "Chene", haut=-Y, use=.6)
    planche(t, (-.13, .050, .960), (.13, .050, .960), .095, .016, "Chene", haut=Y, use=.5)
    etoile(t, (0, -.0602, .940), X, Z, .0205, .004, jonc=True)
    # Plan : cadre, cuir, rebord, tablette à plumes
    w, l, m = .56, .405, .046
    for k in (-1, 1):
        O = c0 - N * ep / 2
        lame(t, grad(-l / 2, l / 2, .035), -m / 2, m / 2, ep, O + X * k * (w - m) / 2, V, -X, "Chene", chan=.004, m=3, use=.65)
        lame(t, grad(-w / 2 + m - .003, w / 2 - m + .003, .05), -m / 2, m / 2, ep - .001, O + V * k * (l - m) / 2 - N * .0005, X, V, "Chene", chan=.003, m=3, use=.6)
        for d in (-1, 1):
            for q in (-.011, .011):
                cheville(t, c0 + X * k * (w - m) / 2 + V * (d * (l - m) / 2 + q) - N * .002, N, .0042, .0032, "ChenePatine")
    lame(t, grad(-l / 2 + m - .004, l / 2 - m + .004, .06), -(w / 2 - m + .004), w / 2 - m + .004, .010, c0 - N * .013, V, -X, "ChenePatine", chan=.001, m=2, use=.3)
    pw, ph = w - 2 * m, l - 2 * m
    relief(t, c0 - N * .0078, X, V, grad(-pw / 2, pw / 2, .014), grad(-ph / 2, ph / 2, .014), lambda u, v: .0045 * np.clip(np.minimum(pw / 2 - np.abs(u), ph / 2 - np.abs(v)) / .012, 0, 1) ** .5 + .0006 * nuage(np.stack([u, v, 0 * u], -1), 12, 3, 3),
           "Cuir", lambda u, v: .12 + .5 * np.exp(-((u - .11) / .09) ** 2 - ((v + .09) / .05) ** 2), lambda u, v: np.clip(.5 - np.minimum(pw / 2 - np.abs(u), ph / 2 - np.abs(v)) / .02, 0, .5) + .8 * np.exp(-(((u + .13) / .009) ** 2 + ((v - .08) / .011) ** 2)) + .6 * np.exp(-(((u + .105) / .005) ** 2 + ((v - .098) / .005) ** 2)))
    for s1, s2, K in ((-1, 1, 0), (1, 1, 0), (1, -1, 1), (1, 1, 1)):  # filet de laiton autour du cuir
        i = .012
        p = [c0 + X * s1 * (pw / 2 - i) + V * d * (ph / 2 - i) for d in (-1, 1)] if K == 0 else [c0 + X * d * (pw / 2 - i) + V * s2 * (ph / 2 - i) for d in (-1, 1)]
        tube(t, [q - N * .0032 for q in p], .0011, "Laiton", 6, use=.5)
    # Rebord du bas, qui retient le livre
    bas = c0 - V * (l / 2 + .006)
    s = grad(-w / 2, w / 2, .02)
    f = s / (w / 2)
    lame(t, s, -ep - .002, .016 + .009 * np.cos(f * pi / 2) ** 2 + .006 * np.exp(-((np.abs(f) - 1) / .05) ** 2), .015, bas, X, N, "Chene", chan=.004, m=3, use=.75)
    for c in (-1, 1):                                               # doigts de laiton : ils tiennent la page
        o = bas + X * c * .150 + N * .0195
        tourne_bois(t, [(.0062, -.004), (.0062, .004), (.0045, .0065), (0, .007)], o, "Laiton", 12, repere(N).T, use=.5)
        tube(t, courbe([o + N * .003, o + N * .0085 + V * .012, o + N * .0070 + V * .050, o + N * .0072 + V * .085], 5), np.linspace(.0021, .0015, 16), "Laiton", 7, use=.6)
        tourne_bois(t, [(0, -.0045), (.0035, -.003), (.0045, 0), (.0035, .003), (0, .0045)], o + N * .0072 + V * .086, "Laiton", 10, repere(V).T, use=.6)
    # Tablette du haut : gorge à plume, trou d'encrier
    ht = c0 + V * (l / 2 - .002)
    yt, zt2 = ht[1], ht[2] - .004
    s = stations(-w / 2 + .01, w / 2 - .01, .03, (.185, .032, .004))

    def gorge(P):
        g = np.exp(-((P[..., 1] - yt - .018) / .0075) ** 4) * (np.abs(P[..., 0] + .07) < .165)
        d = np.hypot(P[..., 0] - .185, P[..., 1] - yt - .022)
        return .006 * g + .0 * d, 0 * d, .45 * g + .9 * np.exp(-((d - .020) / .004) ** 2) * (.5 + .5 * nuage(P, 30, 2, 2))
    lame(t, s, yt - .006, yt + .045, .016, (0, 0, zt2), X, Y, "Chene", chan=.003, m=18, use=.65, deco=gorge)
    for x in (-.2, 0, .2):
        bloc(t, (x, yt - .002, zt2 - .016), (.022, .020, .030), "ChenePatine", arrondi=.002, eclat=.001, relief=.0004, maille=.05)
    t.volume((0, 0, .05), (.47, .43, .10)).volume((0, 0, .48), (.10, .10, .78)).volume((0, .0, .985), (.56, .42, .24))
    # « journal » : milieu du cuir, sur le plan. Pour y poser un livre : tourner de +28 degrés autour de X (le haut du livre vers +Y monte).
    return t.ancre("journal", c0 - N * .0025).ancre("plume", (-.07, yt + .018, zt2 + .004)).ancre("encrier", (.185, yt + .022, zt2 + .0085))


PIECES = {"Table": Table, "Chaise": Chaise, "ChaiseB": ChaiseB, "ChaiseC": ChaiseC, "Tabouret": Tabouret, "Banc": Banc, "Buffet": Buffet, "Vaisselier": Vaisselier,
          "Bibliotheque": Bibliotheque, "LivreA": LivreA, "LivreB": LivreB, "LivreC": LivreC, "LivreD": LivreD, "LivreE": LivreE, "LivreF": LivreF, "PileLivres": PileLivres,
          "Lit": Lit, "Coffre": Coffre, "Couvercle": Couvercle, "Chevet": Chevet, "Fauteuil": Fauteuil, "Lutrin": Lutrin}


def tout():
    return {n: f() for n, f in PIECES.items()}


def _vue(*noms):
    return lambda: {n: PIECES[n]() for n in noms}


def coffre_ouvert(angle=-1.75):
    """Coffre et couvercle montés ensemble : pour vérifier l'axe des charnières. Angle 0 : fermé."""
    t = Coffre()
    return t.coud(Couvercle(), tourne(X, angle), (0, .31, .50))


def coffre_ferme():
    return coffre_ouvert(0.)


vue_livres = _vue("LivreA", "LivreB", "LivreC", "LivreD", "LivreE", "LivreF", "PileLivres")
vue_table = _vue("Table", "Banc", "Tabouret")
vue_rang = _vue("Buffet", "Vaisselier")
vue_lecture = _vue("Fauteuil", "Lutrin", "Chevet")
