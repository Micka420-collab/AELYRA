"""Oréa | Maison Sauge 07. Les gestes du charpentier, du maçon, du couvreur, du forgeron, du tisserand et du jardinier.

Chaque geste ajoute à une `Toile` une pièce telle qu'on la fabrique : une poutre équarrie à la hache, fendue, avec son bois de bout ;
une pierre aux arêtes ébréchées ; une ardoise clivée. Tailles en mètres. Aucun appel à Blender ici.
"""
from functools import lru_cache
from math import atan2, ceil, cos, hypot, pi, sin

import numpy as np

from toile import TAU, Toile, bruit, nuage, repere, tourne, unit, vec


# -- bois ------------------------------------------------------------------------
def _section(w, h, c, fente):
    """Contour d'une poutre : coins abattus, un point au milieu de chaque face, et une fente en V sur la face du dessus."""
    a, b = w / 2, h / 2
    haut = [(a - c, b), (a * .30, b), (.0, b), (-a * .30, b), (-a + c, b)] if not fente else \
        [(a - c, b), (a * .42, b), (.022 * w + .004, b), (0., b), (-.022 * w - .004, b), (-a * .42, b), (-a + c, b)]
    tour = haut + [(-a, b - c), (-a, 0), (-a, -b + c), (-a + c, -b), (0, -b), (a - c, -b), (a, -b + c), (a, 0), (a, b - c)]
    coins = [0, len(haut) - 1, len(haut), len(haut) + 2, len(haut) + 3, len(haut) + 5, len(haut) + 6, len(haut) + 8]
    return np.array(tour), coins, 3 if fente else None


def poutre(t, p, q, w, h, matiere="Charpente", haut=(0, 0, 1), chanfrein=.014, brut=1., fleche=0., fente=None, pas=.16, bout="BoisBout", use=.35, sale=0., bouts=(True, True), axe=None):
    """Pièce de bois de p à q, largeur w, hauteur h. `axe` : points intermédiaires pour une pièce courbe."""
    p, q = vec(p), vec(q)
    d = t.h
    fente = (min(w, h) > .09 and d() < .6) if fente is None else fente
    long = np.linalg.norm(q - p)
    if axe is None:
        n = max(2, ceil(long / pas))
        s = np.linspace(0, 1, n + 1)
        ligne = p + (q - p) * s[:, None]
    else:
        ligne = np.asarray(axe, float)
        pas_vrais = np.linalg.norm(ligne[1:] - ligne[:-1], axis=1)
        s = np.concatenate([[0], np.cumsum(pas_vrais)])
        long, s = s[-1], s / s[-1]
        n = len(ligne) - 1
    section, coins, fond = _section(w, h, chanfrein, fente)
    k = len(section)
    g = int(d(0, 1e6))
    R = np.stack([repere(ligne[min(i + 1, n)] - ligne[max(i - 1, 0)], haut) for i in range(n + 1)])
    metre = s * long
    # Les coins ont perdu du bois çà et là : le chanfrein varie le long de la pièce.
    A = np.repeat(section[None], n + 1, 0)
    for c in range(4):
        i, j = coins[2 * c], coins[2 * c + 1]
        perte = chanfrein * brut * np.clip(nuage(metre[:, None], 2.6, g + c, 3) * 1.9, -.45, 1.6)
        sens = np.sign(section[i] + section[j])
        A[:, i, 0 if c % 2 == 0 else 1] -= perte * (sens[0] if c % 2 == 0 else sens[1])
        A[:, j, 1 if c % 2 == 0 else 0] -= perte * (sens[1] if c % 2 == 0 else sens[0])
    place = np.concatenate([A, np.repeat(metre[:, None, None], k, 1)], 2)
    relief = nuage(place * vec(1, 1, .45), 7, g + 9, 3) * .0042 * brut * min(1, min(w, h) / .12)
    A = A * (1 + relief[..., None] / max(.02, min(w, h) / 2))
    if fond is not None:
        fenetre = np.clip(nuage(metre[:, None], .9, g + 5, 2) * 2.4 + .35, 0, 1) * np.clip(np.minimum(metre, long - metre) / .1 + .35, 0, 1)
        A[:, fond, 1] -= fenetre * min(.05, h * .22)
        A[:, fond - 1:fond + 2, 0] += (nuage(metre[:, None], 1.7, g + 6, 2) * w * .16)[:, None]
    anneaux = ligne[:, None] + A[..., :1] * R[:, None, 0] + A[..., 1:2] * R[:, None, 1]
    if fleche:
        anneaux += (np.sin(s * pi) * fleche)[:, None, None] * R[n // 2, 1]
    usure = np.full((n + 1, k), use * .25)
    usure[:, coins] = use * (1 + .9 * nuage(np.stack([metre] * 3, 1), 3.1, g + 3, 2))[:, None]
    salete = np.broadcast_to(sale, (n + 1, k)).copy()
    if fond is not None:
        salete[:, fond] = 1
        usure[:, fond] = 0
    # Un petit biseau au bout : le bois scié n'a pas d'arête vive.
    if min(w, h) > .03 and long > .05:
        biseau = min(.006, long * .2)
        for b, (i, v) in enumerate(((0, 1), (-1, -1))):
            if bouts[b]:
                petit = ligne[i] + (anneaux[i] - ligne[i]) * (1 - 2.2 * biseau / min(w, h))
                plein = anneaux[i] + R[i, 2] * v * biseau
                anneaux = np.concatenate([[petit, plein], anneaux[1:]]) if i == 0 else np.concatenate([anneaux[:-1], [plein, petit]])
                rang = lambda a: np.concatenate([a[:1], a]) if i == 0 else np.concatenate([a, a[-1:]])
                usure, salete = rang(usure), rang(salete)
    t.peau(anneaux, matiere, bouts=bouts, bout=bout, use=usure, sale=salete)
    return t


def planche(t, p, q, w, e, matiere="Chene", haut=(0, 0, 1), brut=.5, pas=.3, chanfrein=.003, use=.3, sale=0., bouts=(True, True), bout=None, fleche=0.):
    """Planche de p à q, largeur w, épaisseur e. `haut` : vers où regarde sa face."""
    return poutre(t, p, q, w, e, matiere, haut, chanfrein, brut, fleche, False, pas, bout or "BoisBout", use, sale, bouts)


def cheville(t, p, axe, r=.013, sort=.011, matiere="Chene"):
    """Cheville de bois tapée dans l'assemblage : elle dépasse un peu, de travers."""
    a = unit(vec(axe) + vec(t.h(-.09, .09), t.h(-.09, .09), t.h(-.09, .09)))
    return tube(t, [vec(p) - a * .004, vec(p) + a * sort * t.h(.6, 1.3)], r, matiere, 7, bout="BoisBout", use=.5)


def console(t, p, dehors, saillie, haut, large, matiere="Charpente", use=.55, volute=True, sale=.12):
    """Console taillée qui porte un débord. `p` : haut du côté du mur ; le dessous descend en doucine, avec un listel et deux volutes."""
    p, o = vec(p), unit(vec(dehors))
    c = unit(np.cross(o, (0, 0, 1)))
    s = np.concatenate([np.linspace(0, .60, 9), [.625, .63, .66, .67], np.linspace(.70, .97, 7), [1.]])
    f = haut * (.30 + .70 * (.5 + .5 * np.cos(pi * np.clip(s * 1.12, 0, 1))) ** 1.15)
    f = f - .020 * ((s > .622) & (s < .668)) + .05 * haut * np.sin(np.clip((s - .70) / .3, 0, 1) * pi)
    ch, larg = min(.016, large * .12), np.where(s < .66, large, large * .88)
    A = []
    for k, (x, h, w) in enumerate(zip(s, f, larg)):
        b = w / 2
        jeu = ch * (1 + .8 * t.h(-1, 1))
        q = [(b - ch, 0), (-b + ch, 0), (-b, -ch), (-b, -h + jeu), (-b + jeu, -h), (b - jeu, -h), (b, -h + jeu), (b, -ch)]
        A.append([p + o * saillie * x + c * u + vec(0, 0, v) for u, v in q])
    usure = np.tile(np.array([.3, .3, .5, .9, .9, .9, .9, .5]) * use * 1.3, (len(s), 1))
    creux = np.full((len(s), 8), float(sale))
    creux[9:13, 3:7] = .6
    # Le contour tourne à l'envers du sens de la saillie : on le retourne, sinon la console serait invisible dans Unreal.
    t.peau(np.array(A)[:, ::-1], matiere, bouts=(True, True), bout="BoisBout", use=np.clip(usure, 0, 1)[:, ::-1], sale=creux[:, ::-1])
    if volute:
        for k in (-1, 1):
            r = min(haut, saillie) * .24
            centre = p + o * saillie * .24 + c * k * (large / 2 + .004) - vec(0, 0, haut * .42)
            tube(t, spirale(centre, (o, (0, 0, 1)), r, r * .14, -1.9, -9.4, 30), np.linspace(1, .55, 30), matiere, plat=(r * .30, .020), haut=c * k, use=.9, sale=.2)
            tube(t, courbe([centre + o * r * -.35 + vec(0, 0, r * 1.0), p + o * saillie * .52 + c * k * (large * .46 + .004) - vec(0, 0, haut * .16), p + o * saillie * .86 + c * k * (large * .44 + .002) - vec(0, 0, haut * .20)], 8), 1, matiere, plat=(r * .24, .016), haut=c * k, use=.9, sale=.2)
    return t


# -- pierre ------------------------------------------------------------------------
@lru_cache(maxsize=256)
def _cube(nx, ny, nz):
    """Surface d'un cube quadrillé, sommets partagés. Rend les indices (i, j, k) des points, les faces et l'axe de chacune."""
    n, pts, faces, axes = (nx, ny, nz), {}, [], []

    def at(c):
        return pts.setdefault(c, len(pts))
    for axe in range(3):
        u, v = (axe + 1) % 3, (axe + 2) % 3
        for cote in (0, n[axe]):
            for i in range(n[u]):
                for j in range(n[v]):
                    f = []
                    for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        c = [0, 0, 0]
                        c[axe], c[u], c[v] = cote, i + du, j + dv
                        f.append(at(tuple(c)))
                    faces.append(f if cote else f[::-1])
                    axes.append(axe)
    return np.array(list(pts)), np.array(faces), np.array(axes)


def _crans(demi, r, maille):
    n = max(1, int(round((2 * demi - 2 * r) / maille)))
    return np.concatenate([[-demi, -demi + r], np.linspace(-demi + r, demi - r, n + 1)[1:-1], [demi - r, demi]])


def bloc(t, centre, taille, matiere="Calcaire", R=None, arrondi=.012, eclat=.012, relief=.004, maille=.09, use=.5, sale=0., fil=None, deforme=None):
    """Pierre (ou pain, sac, coussin dur) : arêtes arrondies et ébréchées, faces vivantes. `fil` : axe (0 à 2) qui porte le fil du bois."""
    demi = vec(taille) / 2
    r = min(arrondi, demi.min() * .8)
    crans = [_crans(d, r, maille) for d in demi]
    ijk, faces, axes = _cube(*(len(c) - 1 for c in crans))
    p = np.stack([crans[a][ijk[:, a]] for a in range(3)], 1)
    dedans = np.clip(p, -(demi - r), demi - r)
    sortie = p - dedans
    n = unit(sortie)
    coin = (np.abs(sortie) > 1e-9).sum(1)
    g = int(t.h(0, 1e6))
    plein = dedans + n * r
    trou = np.clip(nuage(plein, 9 if maille < .2 else 5, g, 3) * 1.8 - .25, 0, 1.4) * (coin >= 2)
    q = plein - n * (eclat * trou)[:, None] + n * (relief * nuage(plein, 5.5, g + 4, 3))[:, None]
    if deforme is not None:
        q = deforme(q)
    usure = use * np.where(coin >= 2, 1.0, .18) * np.clip(1 + .8 * nuage(plein, 6, g + 8, 2), .2, 1.6)
    salete = sale(plein + vec(centre)) if callable(sale) else sale
    dec = vec(t.h(0, 3), t.h(0, 3))
    uv = np.empty((len(faces), 4, 2))
    for axe in range(3):
        u, v = (axe + 1) % 3, (axe + 2) % 3
        if fil is not None and fil != axe:
            u, v = 3 - axe - fil, fil
        elif fil is None and v == 0:
            u, v = v, u
        ici = axes == axe
        uv[ici] = plein[faces[ici]][..., (u, v)] + dec
    if R is not None:
        q = q @ np.asarray(R, float).T
    return t.pose(q + vec(centre), faces, uv, matiere, usure, salete)


def assise(t, x0, x1, y, z0, z1, e, matiere="Calcaire", normale=-1, long=(.24, .52), joint=.012, axe=0, **k):
    """Une rangée de pierres de longueurs inégales, à joints creux. Le long de x (axe=0) ou de y (axe=1)."""
    x = x0
    while x < x1 - 1e-6:
        l = min(t.h(*long), x1 - x)
        if x1 - x - l < long[0] * .7:
            l = x1 - x
        sort = t.h(-.012, .016)
        c = [x + l / 2, y + normale * sort, (z0 + z1) / 2]
        s = [l - joint, e, z1 - z0 - joint]
        if axe:
            c, s = [y + normale * sort, x + l / 2, (z0 + z1) / 2], [e, l - joint, z1 - z0 - joint]
        R = tourne((0, 0, 1), t.h(-.006, .006)) @ tourne((1, 0, 0), t.h(-.008, .008))
        bloc(t, c, s, matiere, R, **k)
        x += l
    return t


# -- ardoise -------------------------------------------------------------------------
def ardoise(t, p, R, w, l, e=.009, matiere="Ardoise", casse=0., sale=0., dessous=False):
    """Ardoise clivée. R : côté, descente de la pente, dehors. Le bas est retaillé à la main, et parfois cassé. `dessous` : pour celles qui débordent, qu'on voit d'en bas."""
    h = t.h
    m = 5
    bas = [(-w / 2 + w * i / (m - 1), l + h(-.012, .008)) for i in range(m)]
    bas[0], bas[-1] = (bas[0][0] + h(0, .016), bas[0][1] - h(0, .022)), (bas[-1][0] - h(0, .016), bas[-1][1] - h(0, .022))
    if h() < casse:
        i = 0 if h() < .5 else m - 1
        bas[i] = (bas[i][0] * h(.55, .85), bas[i][1] - h(.03, .07))
    c = np.array([(w / 2, 0), (w / 2, l * .5)] + [(x, y) for x, y in bas[::-1]] + [(-w / 2, l * .5), (-w / 2, 0)])
    n = len(c)
    milieu = c.mean(0)
    biais = .0035
    dans = milieu + (c - milieu) * (1 - 2 * biais / np.maximum(.03, np.abs(c - milieu).max(0)))
    g = int(h(0, 1e6))
    z = lambda q, base: base + nuage(np.concatenate([q, np.zeros((len(q), 1))], 1), 9, g, 2) * .0028
    sous = np.concatenate([c, np.zeros((n, 1))], 1)
    flanc = np.concatenate([c, z(c, e - biais)[:, None]], 1)
    dessus = np.concatenate([dans, z(dans, e)[:, None]], 1)
    pts = np.concatenate([sous, flanc, dessus, [[milieu[0], milieu[1], e + h(-.001, .003)]]])
    i, j = np.arange(n), (np.arange(n) + 1) % n
    f = np.concatenate([np.stack([i, j, j + n, i + n], 1), np.stack([i + n, j + n, j + 2 * n, i + 2 * n], 1)])
    f3 = np.stack([i + 2 * n, j + 2 * n, np.full(n, 3 * n), -np.ones(n, int)], 1)
    f = np.concatenate([f, f3])
    if dessous:                                                   # même éventail que le dessus : ils se courbent ensemble et ne se croisent jamais
        f = np.concatenate([f, np.stack([j, i, np.full(n, 3 * n + 1), -np.ones(n, int)], 1)])
        pts = np.concatenate([pts, [[milieu[0], milieu[1], 0]]])
    uv = pts[:, :2] + vec(h(0, 3), h(0, 3))
    uv = uv + pts[:, 2:3] * 1.0
    use = np.concatenate([np.full(n, .2), np.full(n, .75), np.full(n, .22), [0] * (1 + dessous)])
    s = np.broadcast_to(sale, 1)[0]
    return t.pose(vec(p) + pts @ np.asarray(R), f, uv[np.where(f < 0, f[:, :1], f)], matiere, use, s, lisse=False)


# -- métal et tubes ------------------------------------------------------------------
def tube(t, ligne, rayon, matiere="Fer", cotes=8, bouts=(True, True), bout=None, use=.4, sale=0., plat=None, haut=(0, 0, 1), ferme=False, torsion=0.):
    """Barre le long d'une ligne. `rayon` : nombre ou liste ; `plat` : (largeur, épaisseur) pour du fer plat, arêtes abattues."""
    L = np.asarray(ligne, float)
    n = len(L)
    rayon = np.broadcast_to(rayon, n)
    if plat is None:
        a = np.arange(cotes) * TAU / cotes
        forme = np.stack([np.cos(a), np.sin(a)], 1)
    else:
        w, e = plat[0] / 2, plat[1] / 2
        c = min(w, e) * .45
        forme = np.array([(w, -e + c), (w, e - c), (w - c, e), (-w + c, e), (-w, e - c), (-w, -e + c), (-w + c, -e), (w - c, -e)])
    R, avant = [], None
    for i in range(n):
        d = unit(L[(i + 1) % n if ferme else min(i + 1, n - 1)] - L[(i - 1) % n if ferme else max(i - 1, 0)])
        if avant is None:
            base = repere(d, haut)
        else:                                                     # transport parallèle : la barre ne vrille pas
            axe, s = np.cross(avant, d), np.linalg.norm(np.cross(avant, d))
            base = (base @ tourne(axe / s, atan2(s, float(np.dot(avant, d)))).T) if s > 1e-9 else base
        avant = d
        R.append(tourne(d, torsion * i / max(1, n - 1)) @ base.T)
    R = np.array([r.T for r in R])
    A = L[:, None] + rayon[:, None, None] * (forme[None, :, :1] * R[:, None, 0] + forme[None, :, 1:] * R[:, None, 1])
    if ferme:
        A, bouts = np.concatenate([A, A[:1]]), (False, False)
    return t.peau(A, matiere, bouts=bouts, bout=bout, use=use, sale=sale)


def tour(t, profil, centre=(0, 0, 0), matiere="TerreCuite", cotes=24, R=None, use=.3, sale=0., ondule=0., matieres=None):
    """Pièce tournée : profil [(rayon, hauteur), …] de bas en haut. Un rayon nul ferme la pièce."""
    P = np.asarray(profil, float)
    a = np.arange(cotes) * TAU / cotes
    A = np.stack([P[:, :1] * np.cos(a), P[:, :1] * np.sin(a), np.repeat(P[:, 1:], cotes, 1)], 2)
    if ondule:
        A[..., :2] *= 1 + ondule * nuage(A, 6, int(t.h(0, 1e6)), 2)[..., None]
    if R is not None:
        A = A @ np.asarray(R, float).T
    pas = np.concatenate([[0], np.cumsum(np.linalg.norm(P[1:] - P[:-1], axis=1))])
    tourne_u = np.arange(cotes + 1) * TAU / cotes * max(P[:, 0].max(), .01)
    return t.peau(A + vec(centre), matiere, u=tourne_u, v=pas, bouts=(P[0, 0] > 1e-6, P[-1, 0] > 1e-6), use=use, sale=sale)


def clou(t, p, normale, r=.011, matiere="Fer"):
    """Clou forgé à quatre facettes, jamais tout à fait droit."""
    R = repere(unit(vec(normale) + vec(t.h(-.12, .12), t.h(-.12, .12), t.h(-.12, .12))))
    a = np.arange(6) * TAU / 6 + t.h(0, 1)
    tour_ = np.stack([np.cos(a) * r, np.sin(a) * r, np.full(6, -.002)], 1) * np.array([1, 1, 1])
    haut = np.stack([np.cos(a) * r * .8, np.sin(a) * r * .8, np.full(6, r * .28)], 1)
    pts = np.concatenate([tour_, haut, [[0, 0, r * .55]]])
    i, j = np.arange(6), (np.arange(6) + 1) % 6
    f = np.concatenate([np.stack([i, j, j + 6, i + 6], 1), np.stack([i + 6, j + 6, np.full(6, 12), -np.ones(6, int)], 1)])
    return t.pose(vec(p) + pts @ R, f, pts[np.where(f < 0, f[:, :1], f)][..., :2], matiere, .7, 0., lisse=False)


def spirale(centre, plan, r0, r1, a0, a1, n=22):
    """Points d'une volute forgée dans le plan (u, v)."""
    u, v = (unit(x) for x in plan)
    s = np.linspace(0, 1, n)
    a, r = a0 + (a1 - a0) * s, r0 + (r1 - r0) * s ** .8
    return vec(centre) + (np.cos(a) * r)[:, None] * u + (np.sin(a) * r)[:, None] * v


def courbe(points, n=8):
    """Ligne lissée (Catmull-Rom) passant par les points donnés."""
    P = np.asarray(points, float)
    Q = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]])
    out = []
    for i in range(1, len(Q) - 2):
        s = np.linspace(0, 1, n, endpoint=False)[:, None]
        a, b, c, d = Q[i - 1:i + 3]
        out.append(.5 * (2 * b + (c - a) * s + (2 * a - 5 * b + 4 * c - d) * s ** 2 + (3 * b - a - 3 * c + d) * s ** 3))
    return np.concatenate(out + [P[-1:]])


def corde(t, ligne, r=.012, matiere="Corde", torons=3, tours=18., cotes=5, use=.3):
    """Corde à torons, tordus autour d'une ligne."""
    L = np.asarray(ligne, float)
    pas = np.linalg.norm(L[1:] - L[:-1], axis=1)
    s = np.concatenate([[0], np.cumsum(pas)])
    n = max(len(L), int(s[-1] * tours * 6))
    u = np.linspace(0, s[-1], n)
    C = np.stack([np.interp(u, s, L[:, i]) for i in range(3)], 1)
    R = repere(C[1] - C[0])
    for k in range(torons):
        a = u * tours * 1.0 * TAU / 2 + k * TAU / torons
        D = []
        for i in range(n):
            R = repere(C[min(i + 1, n - 1)] - C[max(i - 1, 0)], R[1])
            D.append((cos(a[i]) * R[0] + sin(a[i]) * R[1]) * r * .55)
        tube(t, C + np.array(D), r * .52, matiere, cotes, use=use)
    return t


# -- étoffe --------------------------------------------------------------------------
def etoffe(largeur, longueur, maille, place, fixe=None, obstacle=None, tours=160, poids=9.8, raideur=.8, pli=.35, graine=3, serre=1.):
    """Étoffe laissée à elle-même : points reliés, gravité, obstacles. Rend une grille (ny, nx, 3).

    place(u, v) donne la position de départ ; fixe(u, v) dit quels points tiennent ; obstacle(P) repousse les points hors des volumes."""
    nx, ny = max(3, int(round(largeur / maille)) + 1), max(3, int(round(longueur / maille)) + 1)
    u, v = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny))
    P = np.asarray(place(u, v), float)
    P = P + nuage(np.stack([u * largeur, v * longueur, u * 0], -1), 3, graine, 2)[..., None] * .012
    tient = np.zeros((ny, nx), bool) if fixe is None else np.asarray(fixe(u, v), bool)
    depart, avant = P.copy(), P.copy()
    dx, dy = largeur / (nx - 1) * serre, longueur / (ny - 1)
    liens = [(0, 1, dx, 1.), (1, 0, dy, 1.), (1, 1, hypot(dx, dy), raideur * .6), (0, 2, 2 * dx, pli), (2, 0, 2 * dy, pli)]
    dt = 1 / 60
    w = np.where(tient, 0., 1.)[..., None]
    for pas in range(tours):
        vitesse = (P - avant) * .965
        avant = P.copy()
        P = P + (vitesse + vec(0, 0, -poids) * dt * dt) * w
        for _ in range(7):
            for a, b, L, k in liens:
                paires = [((slice(None, ny - a), slice(None, nx - b)), (slice(a, None), slice(b, None)))]
                if a and b:
                    paires.append(((slice(None, ny - a), slice(b, None)), (slice(a, None), slice(None, nx - b))))
                for A, B in paires:
                    d = P[B] - P[A]
                    l = np.linalg.norm(d, axis=-1, keepdims=True) + 1e-9
                    ecart = (l - L) / l * k * d / np.maximum(w[A] + w[B], 1)
                    if max(a, b) == 2:                               # on résiste au pliage serré, pas à l'étirement
                        ecart = ecart * (l < L)
                    P[A] = P[A] + ecart * w[A] * .9
                    P[B] = P[B] - ecart * w[B] * .9
            if obstacle is not None:
                Q = np.where(w > 0, obstacle(P), P)
                touche = (np.abs(Q - P).sum(-1, keepdims=True) > 1e-7) & (w > 0)
                P = np.where(touche, avant + (Q - avant) * vec(1, 1, 1) - (Q - avant) * vec(.8, .8, 0), Q)     # le tissu accroche
        P = np.where(w > 0, P, depart)
    return P


def toile_de(t, grille, matiere="Lin", epaisseur=.004, ourlet=.018, use=.1, sale=0., alea=None, retourne=False):
    """Coud une étoffe : deux faces, chant fermé, ourlet plus épais."""
    G = np.asarray(grille, float)
    ny, nx = G.shape[:2]
    du, dv = np.gradient(G, axis=1), np.gradient(G, axis=0)
    N = unit(np.cross(du, dv))
    bord = np.minimum(np.minimum(np.arange(nx), np.arange(nx)[::-1])[None], np.minimum(np.arange(ny), np.arange(ny)[::-1])[:, None])
    e = epaisseur / 2 * np.where(bord <= 1, 1.9, 1.)
    u = np.concatenate([[0], np.cumsum(np.linalg.norm(G[:, 1:] - G[:, :-1], axis=2).mean(0))])
    v = np.concatenate([[0], np.cumsum(np.linalg.norm(G[1:] - G[:-1], axis=2).mean(1))])
    U = np.stack(np.meshgrid(u, v), -1)
    i, j = np.meshgrid(np.arange(ny - 1), np.arange(nx - 1), indexing="ij")
    i, j = i.ravel(), j.ravel()
    f = np.stack([i * nx + j, i * nx + j + 1, (i + 1) * nx + j + 1, (i + 1) * nx + j], 1)
    dessus, dessous = G + N * e[..., None], G - N * e[..., None]
    n = nx * ny
    tour_ = np.concatenate([np.arange(nx), np.arange(2 * nx - 1, n, nx), np.arange(n - 2, n - nx - 1, -1), np.arange(n - 2 * nx, 0, -nx)])
    suite = np.roll(tour_, -1)
    cote = np.stack([tour_, tour_ + n, suite + n, suite], 1)
    F = np.concatenate([f, f[:, ::-1] + n, cote])
    T = np.concatenate([U.reshape(-1, 2)] * 2)
    T[n:] += epaisseur * 2
    P = np.concatenate([dessus.reshape(-1, 3), dessous.reshape(-1, 3)])
    usure = np.tile((use + .5 * (bord == 0)).ravel(), 2)
    return t.pose(P, F, T[F], matiere, usure, sale, alea)


def hors_boite(centre, taille, marge=.006):
    """Repousse des points hors d'une boîte droite : table, matelas, coffre."""
    c, d = vec(centre), vec(taille) / 2 + marge

    def pousse(P):
        q = P - c
        reste = d - np.abs(q)
        dedans = (reste > 0).all(-1)
        axe = reste.argmin(-1)
        sortie = np.take_along_axis(np.where(q >= 0, d, -d), axe[..., None], -1)
        r = q.copy()
        np.put_along_axis(r, axe[..., None], sortie, -1)
        return np.where(dedans[..., None], r, q) + c
    return pousse


def au_dessus(z):
    def pousse(P):
        P = P.copy()
        P[..., 2] = np.maximum(P[..., 2], z)
        return P
    return pousse


def ensemble(*obstacles):
    def pousse(P):
        for o in obstacles:
            P = o(P)
        return P
    return pousse


# -- jardin ----------------------------------------------------------------------------
def feuille(t, p, direction, normale, long, large, matiere="Sauge", creux=.18, retombe=.25, pointe=.55, n=4, sale=0., alea=None, dents=0., use=0., lobes=None):
    """Feuille en volume, sans transparence : nervure creusée, bord qui retombe. `lobes` : demi-largeurs le long de la feuille."""
    R = repere(direction, normale)
    s = np.linspace(0, 1, n + 1)
    demi = np.interp(s, np.linspace(0, 1, len(lobes)), lobes) if lobes is not None else np.sin(np.clip(s, .02, 1) ** pointe * pi) ** .8
    demi = np.maximum(demi, .03) * large / 2
    demi[-1] = large * .01
    y = s * long
    z = -retombe * long * s ** 2
    g = t.h(-1, 1) * large * .08
    pts = []
    for i in range(n + 1):
        d = demi[i] * (1 + dents * (i % 2))
        pts += [(-d, y[i], z[i] + creux * d + g * s[i]), (0, y[i], z[i]), (d, y[i], z[i] + creux * d - g * s[i])]
    pts = np.array(pts)
    M = pts[:, :1] * R[0] + pts[:, 1:2] * R[2] + pts[:, 2:] * R[1]
    f = []
    for i in range(n):
        a = 3 * i
        f += [(a, a + 3, a + 4, a + 1), (a + 1, a + 4, a + 5, a + 2)]
    f = np.array(f)
    uv = np.stack([.5 + pts[:, 0] / max(large, 1e-4) * .9, np.repeat(s, 3)], 1)
    return t.pose(vec(p) + M, f, uv[f], matiere, use, sale, alea)


def flamme(t, p, h=.055, r=.012, matiere="Flamme"):
    profil = [(r * .25, 0), (r * .8, h * .12), (r, h * .28), (r * .78, h * .5), (r * .42, h * .74), (.0, h)]
    return tour(t, profil, p, matiere, 10, use=0., ondule=.15)


def bougie(t, p, h=.16, r=.021, matiere="Cire"):
    p = vec(p)
    tour(t, [(r * 1.04, 0), (r, h * .5), (r * 1.02, h - .004), (r * .86, h), (r * .5, h - .005), (.0, h - .007)], p, matiere, 18, ondule=.035)
    for _ in range(3):                                            # coulures
        a, l = t.h(0, TAU), t.h(.02, .5) * h
        q = p + vec(cos(a) * r, sin(a) * r, h - .002)
        tube(t, [q, q - vec(0, 0, l * .6), q - vec(0, 0, l)], [r * .16, r * .2, r * .24], matiere, 6, use=0.)
    tube(t, [p + vec(0, 0, h - .008), p + vec(.001, 0, h + .009)], .0013, "Suie", 5, use=0.)
    return flamme(t, p + vec(0, 0, h + .004))
