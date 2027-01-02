"""Oréa | Maison Sauge 07. Les ouvrages posés dans le corps : baies à petits plombs, rosace, porte, volets, marquise, gouttières,
foyer, parquet, lambris, mezzanine, escalier et garde-corps. Même repère que corps.py."""
from math import atan2, cos, hypot, pi, sin, sqrt

import numpy as np

import corps
from corps import ARRIERE, AVANT, BAIE, BAIES, BORD, COMBLE, DOS, DROITE, E, ETAGE, FACADE, FENESTRON, FENESTRONS, FOYER, GAUCHE, L, LONG, M, P, PORTE, CROISEE, POELE, RIVE, ROSACE, SABLIERE, SOL, TRAVERSE, VIGIE, Mur, pente, toit
from formes import ardoise, assise, bloc, cheville, clou, console, courbe, feuille, planche, poutre, spirale, tour, tube
from toile import TAU, Toile, nuage, repere, tourne, unit, vec
from traces import Peau, boule, chemin as sentier, peint, ride, sous


# -- verre et plomb ----------------------------------------------------------------------
def coupe(poly, x0, x1, z0, z1):
    """Découpe d'un polygone par un cadre droit."""
    for axe, borne, signe in ((0, x0, 1), (0, x1, -1), (1, z0, 1), (1, z1, -1)):
        out = []
        for i, p in enumerate(poly):
            q = poly[i - 1]
            dp, dq = signe * (p[axe] - borne), signe * (q[axe] - borne)
            if dp * dq < 0:
                k = dq / (dq - dp)
                out.append((q[0] + (p[0] - q[0]) * k, q[1] + (p[1] - q[1]) * k))
            if dp >= 0:
                out.append(p)
        poly = out
        if len(poly) < 3:
            return []
    return poly


def carreau(t, mur, poly, d, matiere="Verre", ep=.004, lueur=0.):
    """Un verre soufflé : un peu bombé, un peu de travers dans son plomb. C'est ce qui casse les reflets.
    `lueur` : ce qu'il garde de la lampe de la pièce, de 0 à 1, ou une fonction (u, z) qui le dit point par point, pour la seule face du dehors."""
    p = np.array(poly, float)
    if len(p) < 3:
        return
    suivant = np.roll(p, -1, 0)
    if ((p[:, 0] * suivant[:, 1] - suivant[:, 0] * p[:, 1]).sum()) < 0:
        p = p[::-1]
    if np.dot(np.cross(mur.u, (0, 0, 1)), mur.n) < 0:
        p = p[::-1]
    c = p.mean(0)
    a, b = t.h(-.022, .022), t.h(-.022, .022)
    f = lambda q, e: np.array([mur(u, z, d + e + (u - c[0]) * a + (z - c[1]) * b) for u, z in q])
    n = len(p)
    milieu, i, j = .0016, np.arange(n), (np.arange(n) + 1) % n
    dessus = np.concatenate([f(p, ep / 2), f([c], ep / 2 + milieu)])
    dessous = np.concatenate([f(p, -ep / 2), f([c], -ep / 2 + milieu)])
    pts = np.concatenate([dessus, dessous])
    F = np.concatenate([np.stack([i, j, np.full(n, n)], 1), np.stack([j, i, np.full(n, n)], 1) + n + 1])
    uv = np.concatenate([p, [c], p, [c]])
    if callable(lueur):
        q = np.concatenate([p, [c]])
        lueur = np.concatenate([lueur(q[:, 0], q[:, 1]), np.zeros(n + 1)])
    t.pose(pts, F, uv[F], matiere, lueur, np.concatenate([np.full(n, .35), [0], np.full(n, .35), [0]]))


def plomb(t, mur, a, b, d, l=.0115, ep=.011, matiere="Plomb"):
    p, q = mur(*a, d), mur(*b, d)
    if np.linalg.norm(q - p) > .004:
        tube(t, [p, q], 1, matiere, plat=(l, ep), haut=mur.n, use=.25, sale=.25)


def losanges(t, mur, x0, x1, z0, z1, d, lw=.142, lh=.212, teintes=(("Verre", 1.),)):
    """Vitrail à losanges : chaque verre est pris entre ses plombs, avec un point de soudure aux croisements."""
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    for i in range(-12, 13):
        for j in range(-26, 27):
            if (i + j) % 2:
                continue
            c = (cx + i * lw / 2, cz + j * lh / 2)
            poly = coupe([(c[0], c[1] - lh / 2), (c[0] + lw / 2, c[1]), (c[0], c[1] + lh / 2), (c[0] - lw / 2, c[1])], x0, x1, z0, z1)
            if poly:
                r, k = t.h(), 0
                for nom, part in teintes:
                    k += part
                    if r <= k:
                        break
                carreau(t, mur, poly, d, nom)
                if x0 + .01 < c[0] < x1 - .01 and z0 + .01 < c[1] + lh / 2 < z1 - .01:
                    bloc(t, mur(c[0], c[1] + lh / 2, d), (.013, .013, .013), "Plomb", None, .004, 0, 0, .05, .3, .2)
    pente_ = lh / lw
    for sens in (-1, 1):
        for k in range(-40, 41):
            o = k * lh + lh / 2
            pts = []
            for x in (x0, x1):
                z = cz + sens * (x - cx) * pente_ + o
                if z0 <= z <= z1:
                    pts.append((x, z))
            for z in (z0, z1):
                x = cx + sens * (z - cz - o) / pente_
                if x0 < x < x1:
                    pts.append((x, z))
            if len(pts) >= 2:
                pts.sort()
                plomb(t, mur, pts[0], pts[-1], d)
    for a, b in (((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))):
        plomb(t, mur, a, b, d, .012, .012)


def _traverse(t, mur, a, b, l, e, d, matiere="Croisee", **k):
    return poutre(t, mur(*a, d), mur(*b, d), l, e, matiere, mur.n, .006, .5, fente=False, pas=.35, **{"use": .5, "sale": .1, **k})


# Où l'on devine une lampe derrière les croisées de la rue : u, z, rayon, force. Une bougie sur la tablette, une lanterne plus loin dans la pièce.
VEILLEUSES = ((-3.48, 1.10, .26, 1.), (-2.92, 1.52, .17, .8), (-3.66, 1.72, .13, .55), (3.47, 1.10, .26, 1.), (2.86, 1.58, .18, .8), (3.72, 1.66, .13, .55))


def habite(t, mur):
    """La lumière d'une maison habitée, carreau par carreau : un fond ambré, et deux ou trois foyers plus vifs. Aucun verre n'a tout à fait celle de son voisin."""
    k = t.h(.15, 1.5)
    def lueur(u, z):
        fond = .03 + .06 * np.clip((2.2 - z) / 1.4, 0, 1)
        return np.clip(k * (fond + (sum(f * np.exp(-((u - a) ** 2 + (z - b) ** 2) / r ** 2) for a, b, r, f in VEILLEUSES) if mur is FACADE else 0)), 0, 1)
    return lueur


def _ogives(t, mur, x0, x1, z0, z1, d, colonnes=3, rangs=4):
    """Croisée à petits bois : des verres clairs en bas, et des plombs qui montent, se croisent et finissent en ogives entrelacées."""
    X, Z = np.linspace(x0, x1, colonnes + 1), np.linspace(z0, z1, rangs + 1)
    w = X[1] - X[0]
    for a, b in zip(X[:-1], X[1:]):
        for p, q in zip(Z[:-1], Z[1:]):
            carreau(t, mur, [(a, p), (b, p), (b, q), (a, q)], d, "VerreNacre" if t.h() < .05 else "VerreCroisee", lueur=habite(t, mur))
    pied = Z[-3] + .42 * (Z[-2] - Z[-3])                                                          # les ogives naissent dans l'avant-dernier rang
    for k, x in enumerate(X):
        if 0 < k < colonnes:
            plomb(t, mur, (x, z0), (x, pied), d, .010, .014)
        for s in (-1, 1):
            if 0 <= k + s <= colonnes:
                h = np.linspace(0, 1, 17)
                tube(t, [mur(x + s * w * (1 - cos(pi * v)) / 2, pied + v * (z1 - pied), d + s * .0012) for v in h], 1, "Plomb", plat=(.010, .013), haut=mur.n, use=.25, sale=.25)
    for z in Z[1:-1]:
        _traverse(t, mur, (x0 - .004, z), (x1 + .004, z), .020, .034, d)
    for a, b in (((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))):
        plomb(t, mur, a, b, d, .012, .012)


def _vantail(t, mur, x0, x1, z0, z1, d, charniere, ogives=False):
    """Ouvrant : cadre assemblé à onglets chevillés, jet d'eau, vitrage, paumelles et crémone."""
    l, e = .058, .046
    for x in (x0 + l / 2, x1 - l / 2):
        _traverse(t, mur, (x, z0), (x, z1), l, e, d)
    for z in (z0 + l / 2, z1 - l / 2):
        _traverse(t, mur, (x0 + l, z), (x1 - l, z), l, e, d)
    _traverse(t, mur, (x0 + .01, z0 + .03), (x1 - .01, z0 + .03), .035, .035, d + e / 2 + .012)
    jour = (x0 + l - .006, x1 - l + .006, z0 + l - .006, z1 - l + .006, d)
    if ogives:
        _ogives(t, mur, *jour)
    else:
        losanges(t, mur, *jour, teintes=(("Verre", .93), ("VerreNacre", 1.)))
    for x in (x0 + l / 2, x1 - l / 2):
        for z in (z0 + l / 2, z1 - l / 2):
            for f in (-1, 1):
                cheville(t, mur(x, z, d + f * e / 2), mur.n * f, .007, .004)
    x = x0 if charniere < 0 else x1
    for z in (z0 + .22, z1 - .22):
        p = mur(x, z, d + e / 2 + .010)
        tube(t, [p - vec(0, 0, .045), p + vec(0, 0, .045)], .009, "Fer", 10)
        for s in (-1, 1):
            tour(t, [(.009, 0), (.011, .004), (.007, .012), (0, .016)], p + vec(0, 0, .045 * s), "Fer", 10, R=None if s > 0 else tourne((1, 0, 0), pi))
        tube(t, [p, mur(x - charniere * .09, z, d + e / 2 + .004)], 1, "Fer", plat=(.022, .005), haut=mur.n)
        clou(t, mur(x - charniere * .06, z, d + e / 2 + .007), mur.n, .006)


def _baie(t, mur, c, larg, z0, z1, vantaux=2, imposte=.42, dedans=True, ogives=False):
    """Croisée complète : dormant, meneau, imposte de verres teintés ou non, deux ouvrants, appui et tablettes."""
    x0, x1 = c - larg / 2, c + larg / 2
    d = .045
    l = .07
    for x in (x0 + l / 2, x1 - l / 2):
        _traverse(t, mur, (x, z0), (x, z1), l, .11, d)
    for z in (z0 + l / 2, z1 - l / 2):
        _traverse(t, mur, (x0 + l, z), (x1 - l, z), l, .11, d)
    zi = z1 - imposte if imposte else z1 - l
    if imposte:
        _traverse(t, mur, (x0 + l, zi), (x1 - l, zi), .06, .12, d)
        _traverse(t, mur, (c, zi + .03), (c, z1 - l), .05, .09, d)
        for a, b in ((x0 + l, c - .025), (c + .025, x1 - l)):                             # imposte : les losanges finissent en écailles
            base, h = zi + .03, z1 - l - zi - .03
            n, w = 3, (b - a) / 3
            for i in range(n):
                m, arc = a + w * (i + .5), np.linspace(0, pi, 9)
                haut_ = [(m + cos(x) * w / 2, base + h * .48 + sin(x) * h * .40) for x in arc]
                carreau(t, mur, [(a + w * i, base), (a + w * (i + 1), base)] + haut_, d, ("Verre", "VerreNacre", "Verre")[i])
                plomb(t, mur, (a + w * i, base), (a + w * i, base + h * .48), d), plomb(t, mur, (a + w * (i + 1), base), (a + w * (i + 1), base + h * .48), d)
                tube(t, [mur(*p, d) for p in haut_], 1, "Plomb", plat=(.009, .011), haut=mur.n, use=.25, sale=.25)
                plomb(t, mur, (m, base + h * .88), (m, base + h), d)
                for s in (-1, 1):
                    p = [(m, base + h * .88), (m, base + h), (m + s * w / 2, base + h)] + [(m + s * cos(x) * w / 2, base + h * .48 + sin(x) * h * .40) for x in np.linspace(0, pi / 2, 5)[:-1]]
                    carreau(t, mur, p, d, "Verre")
            for p_, q_ in (((a, base), (b, base)), ((a, base + h), (b, base + h)), ((a, base), (a, base + h)), ((b, base), (b, base + h))):
                plomb(t, mur, p_, q_, d, .012, .012)
    bas, haut = z0 + l, zi - (.03 if imposte else 0)
    if vantaux == 2:
        _vantail(t, mur, x0 + l + .002, c - .001, bas + .002, haut - .002, d, -1, ogives), _vantail(t, mur, c + .001, x1 - l - .002, bas + .002, haut - .002, d, 1, ogives)
        _traverse(t, mur, (c, bas + .01), (c, haut - .01), .045, .016, d + .030)                    # battement
        p = mur(c, (bas + haut) / 2 - .1, d - .036)                                                 # crémone du côté de la pièce
        tube(t, [p - vec(0, 0, haut - bas) * .0 + vec(0, 0, -(haut - bas) * .36), p + vec(0, 0, (haut - bas) * .46)], .006, "Fer", 8)
        tour(t, [(.0, -.03), (.016, -.028), (.02, 0), (.016, .028), (.0, .03)], p, "Laiton", 14)
        tube(t, courbe([p, p - mur.n * .03, p - mur.n * .036 + mur.u * .03, p - mur.n * .03 + mur.u * .075], 5), [.006] * 15 + [.009], "Laiton", 8)
    else:
        _vantail(t, mur, x0 + l + .002, x1 - l - .002, bas + .002, haut - .002, d, 1)
    # Appui de pierre dehors, tablette de chêne dedans, larmier de bois au-dessus.
    R = np.stack([mur.u, -mur.n, vec(0, 0, 1)], 1)
    if np.linalg.det(R) < 0:
        R[:, 0] *= -1
    def coule(p):
        p = p.copy()
        p[:, 2] -= np.where(p[:, 2] > 0, np.clip(-p[:, 1] + .07, 0, .2) * .16, 0)
        return p
    bloc(t, mur(c, z0 - .035, .135), (larg + .10, .20, .075), "CalcaireUse", R, .012, .012, .002, .08, .55, .22, deforme=coule)
    _traverse(t, mur, (x0 - .04, z1 + .012), (x1 + .04, z1 + .012), .03, .10, .155, "Charpente")
    if dedans:
        planche(t, mur(x0 - .05, z0 - .012, -.095), mur(x1 + .05, z0 - .012, -.095), .19, .032, "Chene", (0, 0, 1), .7, use=.6)
        for s in (-1, 1):
            planche(t, mur(c + s * (larg / 2 - .004), z0, -.07), mur(c + s * (larg / 2 - .004), z1, -.07), .15, .016, "Chene", mur.u * -s, .4, use=.3)
        planche(t, mur(x0, z1 - .006, -.07), mur(x1, z1 - .006, -.07), .15, .016, "Chene", (0, 0, -1), .4, use=.3)


def Fenetres():
    t = Toile("Fenetres", 31)
    for mur, c in BAIES:
        _baie(t, mur, c * (1 if mur is FACADE else -1), BAIE[0], BAIE[1], BAIE[2], 2, 0, ogives=True)
    for mur, c in FENESTRONS:
        _baie(t, mur, c, FENESTRON[0], FENESTRON[1], FENESTRON[2], 1, 0)
    _baie(t, DOS, COMBLE[0], COMBLE[1], COMBLE[2], COMBLE[3], 1, 0), _baie(t, DROITE, *VIGIE, 2, 0)
    return t


def Rosace():
    """Rosace du pignon : rose des vents de laiton sur un filet de verres couleur de miel. C'est le phare de la maison."""
    t = Toile("Rosace", 32)
    z, r = ROSACE
    d = .04
    for r_, w, p, dd in ((r + .105, .15, .40, .02), (r + .018, .050, .22, .03), (r + .185, .035, .34, .0)):     # cerces de bois cintré, en trois ressauts
        for k in range(8):
            b = np.linspace(k * TAU / 8 + .005, (k + 1) * TAU / 8 - .005, 11)
            axe = np.array([FACADE(cos(x) * r_, z + sin(x) * r_, dd) for x in b])
            poutre(t, axe[0], axe[-1], p, w, "Charpente", (axe[5] - FACADE(0, z, dd)), .012, .7, fente=False, axe=axe, use=.5, sale=.14)
        for k in range(8):
            if r_ < r + .15 and w > .1:
                o = k * TAU / 8 + TAU / 16 * .22
                clou(t, FACADE(cos(o) * r_, z + sin(o) * r_, dd + p / 2 + .002), FACADE.n, .017)
    R = [.135, .27, .41, .55, .68, r - .005]
    parts = [16, 16, 32, 32, 32]
    def pt(a, q, e=0.):
        return (cos(a) * q, z + sin(a) * q)
    for (r0, r1), n in zip(zip(R[:-1], R[1:]), parts):                                            # verres : chacun sa teinte et son biais
        decale = 0
        for k in range(n):
            a0, a1 = pi / 2 + (k + decale) * TAU / n, pi / 2 + (k + 1 + decale) * TAU / n
            m = "VerreMiel" if t.h() < .22 else "VerreAmbre"
            x, q = (a0 + a1) / 2, (r0 + r1) / 2                                                       # la lampe pend sous la rosace : le bas brûle, le haut s'éteint
            lueur = np.clip(.46 - .52 * sin(x) * q / r + .16 * cos(2 * x + .6) * q / r + t.h(-.18, .18), .03, 1)
            arc = max(1, 32 // n)
            carreau(t, FACADE, [pt(x, r0) for x in np.linspace(a1, a0, arc + 1)] + [pt(x, r1) for x in np.linspace(a0, a1, arc + 1)], d, m, lueur=lueur)
            plomb(t, FACADE, pt(a0, r0), pt(a0, r1), d, .011, .016, "Laiton")
    for q, l in zip(R, (.018, .014, .018, .014, .018, .022)):
        tube(t, [FACADE(*pt(x, q), d) for x in np.linspace(0, TAU, 65)[:-1]], 1, "Laiton", plat=(l, .019), haut=FACADE.n, ferme=True, use=.34, sale=.34)
    carreau(t, FACADE, [pt(x, R[0]) for x in np.linspace(0, TAU, 21)[:-1]], d, "VerreAmbre", lueur=.5)
    for cote in (1, -1):                                                                          # rose des vents, devant et derrière le vitrage
        for k in range(8):
            o = pi / 2 + k * TAU / 8
            long, l = ((r + .03, .040) if k % 2 == 0 else (.66, .024))
            u, v = vec(cos(o), 0, sin(o)), vec(-sin(o), 0, cos(o))
            c, n = FACADE(0, z, d), FACADE.n * cote
            for s in (-1, 1):                                                                     # aiguille à deux pans
                q = np.array([c + u * .10 + n * .030, c + u * long + n * .014, c + u * .10 + v * s * l + n * .012, c + u * long * .62 + v * s * l * .62 + n * .012])
                f = np.array([(0, 3, 1, -1), (0, 2, 3, -1)])
                if np.dot(np.cross(q[3] - q[0], q[1] - q[0]), n) < 0:
                    f = f[:, [0, 2, 1, 3]]
                f = np.concatenate([f, f[:, [0, 2, 1, 3]]])                                       # et son dos : à travers le verre, on voit celles d'en face par derrière
                t.pose(q, f, (np.stack([(q - c) @ u, (q - c) @ v], 1))[np.where(f < 0, f[:, :1], f)], "Laiton", .5, .15, .5 if s > 0 else .3, False)
            if k % 2 == 0:
                tour(t, [(.0, -.02), (.020, -.014), (.026, 0), (.020, .014), (.0, .02)], c + u * .48 + n * .020, "Laiton", 14, R=repere(n).T, use=.6)
        profil = [(.185, 0), (.190, .012), (.174, .022), (.156, .024), (.150, .034)] + [(.146 * cos(x), .034 + .124 * sin(x)) for x in np.linspace(.0, pi / 2, 11)]
        profil[-1] = (.0, .158)
        tour(t, profil, FACADE(0, z, d + cote * .008), "Laiton", 40, R=repere(FACADE.n * cote).T, use=.55, sale=.10)
        tour(t, [(.146, 0), (.151, .005), (.146, .010)], FACADE(0, z, d + cote * .072), "Laiton", 40, R=repere(FACADE.n * cote).T, use=.8)
    for k in range(4):                                                                            # barlotières de fer, scellées dans le bois
        o = pi / 4 + k * pi / 2
        tube(t, [FACADE(*pt(o, .1), d - .016), FACADE(*pt(o, r + .03), d - .016)], .007, "Fer", 8)
    return t


# -- porte --------------------------------------------------------------------------------------
def penture(t, p, sens, long, n=(0, -1, 0), ep=.007):
    """Penture forgée : bande effilée, deux volutes et une feuille de sauge au bout, clous à tête taillée."""
    p, n = vec(p), vec(n)
    u = vec(sens, 0, 0)
    s = np.linspace(0, 1, 12)
    ligne = p + u * (s * long)[:, None]
    tube(t, ligne, np.interp(s, [0, .8, 1], [1.15, .8, .55]), "Fer", plat=(.050, ep), haut=n, use=.55, sale=.25)
    bout = p + u * long
    for k in (-1, 1):
        for a0, r, x in ((.0, .055, .30), (.0, .060, .66)):
            c = p + u * (long * x) + vec(0, 0, k * (.018 + r * .55))
            tube(t, spirale(c, (vec(0, 0, -k), u), r * .62, r * .12, 0, 4.9, 18), np.linspace(1, .6, 18), "Fer", plat=(.013, ep * .9), haut=n, use=.55, sale=.2)
    for k in range(7):                                                                            # feuille martelée à nervure
        x = k / 6
        larg = sin(pi * min(.97, x + .03)) ** .7 * .042
        a = bout + u * (x * .15)
        if k:
            for z_ in (-1, 1):
                f = [avant, a, a + vec(0, 0, z_ * larg), avant + vec(0, 0, z_ * lavant)]
                q = np.array([v + n * (ep * (.55 if i < 2 else .12)) for i, v in enumerate(f)] + [v - n * ep * .3 for v in f])
                F = np.array([(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
                if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), n) < 0:
                    F = F[:, ::-1]
                t.pose(q, F, (q @ np.stack([u, vec(0, 0, 1)], 1))[F], "Fer", .5, .15, lisse=False)
        avant, lavant = a, larg
    for x in (.05, .18, .46, .82):
        clou(t, p + u * long * x + n * (ep * .6), n, .012)


def compas(t, centre, r, plan, n, matieres=("Laiton", "Cuivre"), relief=.010):
    """Étoile de compas à huit branches, à facettes, en métal repoussé."""
    c, (u, v), n = vec(centre), (vec(x) for x in plan), vec(n)
    for k in range(8):
        R_, l, m = (r, .19 * r, matieres[0]) if k % 2 == 0 else (r * .66, .17 * r, matieres[1])
        a = k * TAU / 8
        d, e = u * sin(a) + v * cos(a), u * cos(a) - v * sin(a)
        z = .0 if k % 2 == 0 else -.002
        for s in (-1, 1):
            q = np.array([c + n * (relief + z), c + d * R_ + n * z, c + d * l * 1.1 + e * s * l + n * z])
            f = np.array([(0, 1, 2)]) if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), n) > 0 else np.array([(0, 2, 1)])
            t.pose(q, f, np.array([(0, 0), (R_, 0), (0, l)], float)[f], m, .5, .1, .5 if s > 0 else .3, False)
    tour(t, [(r * .16, 0), (r * .17, relief * .8), (r * .11, relief * 1.5), (0, relief * 1.8)], c, matieres[0], 20, R=np.stack([u, np.cross(n, u), n], 1))


def Porte():
    """Vantail de chêne sur deux épaisseurs. Origine : axe des gonds, au sol ; il s'étend vers -X, ferme en y = 0 et s'ouvre vers la pièce."""
    t = Toile("Porte", 33)
    larg, haut, ep = PORTE[0] - .02, PORTE[1] - .025, .036
    n = 6
    bords = np.linspace(.01, larg, n + 1) + np.array([0] + [t.h(-.02, .02) for _ in range(n - 1)] + [0])
    for a, b in zip(bords[:-1], bords[1:]):                                                       # planches bouvetées, chants abattus
        planche(t, ((a + b) / 2, -.018, .012), ((a + b) / 2, -.018, haut), b - a - .004, ep, "Porte", (0, -1, 0), .9, .18, .006, .36, .12)
    planche(t, (larg / 2, .0035, .02), (larg / 2, .0035, haut - .008), larg - .016, .007, "Porte", (0, 1, 0), .2, .7, .001, .1, .6)     # voliges serrées derrière : le jour ne passe pas
    for z, h in ((.20, .20), (1.14, .17), (2.10, .18)):                                           # traverses et écharpes du côté de la pièce
        planche(t, (.06, .018, z), (larg - .05, .018, z), h, .038, "Porte", (0, 1, 0), .7, .2, .010, .5, .08)
    for a, b in (((.16, .018, .30), (larg - .16, .018, 1.05)), ((.16, .018, 1.23), (larg - .16, .018, 2.01))):
        planche(t, a, b, .13, .036, "Porte", (0, 1, 0), .7, .2, .010, .4, .08)
    cloues = []
    for z, r in ((.285, .019), (1.14, .017), (2.06, .017)):                                       # gros clous forgés, à pointe rabattue dans la pièce
        for a, b in zip(bords[:-1], bords[1:]):
            x = (a + b) / 2
            if z != 1.14 or abs(x - larg / 2) > .22:
                cloues.append((x + t.h(-.01, .01), z + t.h(-.006, .006)))
                clou(t, (cloues[-1][0], -.0365, cloues[-1][1]), (0, -1, 0), r), clou(t, (x, .0375, z), (0, 1, 0), .007)
    bois = lambda m: m == "Porte"
    x = larg - .12
    for s, y in ((-1, -.036), (1, .004)):                                                         # la main qui cherche l'anneau, l'épaule qui pousse
        peint(t, ride(boule((x - .01, y, .99), (.13, .06, .21)), .03, 8, 5 + s), .05, .95, .92, .10, bois, (0, s, 0))
    peint(t, ride(boule((.30, -.036, .33), (.17, .06, .10)), .03, 9, 8), .05, .95, .0, .08, bois, (0, -1, 0))                       # le pied qui la pousse quand les mains sont prises
    peint(t, ride(sous(.38), .10, 5, 9), .06, None, .62, .30, bois, (0, -1, 0))                                                     # la pluie qui rejaillit du perron
    peau = Peau(t, bois, ((-.1, -.06, 0), (larg + .1, 0, haut)))
    for k, (x, z) in enumerate(cloues):                                                           # le fer a noirci le chêne, et pleuré dessous
        peau.tache((x, -.036, z), (0, -1, 0), .031 + t.h(0, .014), .9, 0, 1, k, .62, 4, 20, (1, 1.25)), peau.coulure((x + t.h(-.004, .004), -.036, z - .010), (0, -1, 0), t.h(.10, .34), .020, graine=40 + k, force=.95)
    for k in range(7):                                                                            # griffes : la bête de la maison veut rentrer
        x0 = .22 + .017 * (k % 4) + .11 * (k // 4)
        peau.entaille((x0, -.036, .62 - .012 * k), (x0 + .022, -.036, .43 + .02 * (k % 3)), (0, -1, 0), .0022)
    planche(t, (.012, -.040, .085), (larg - .002, -.040, .085), .165, .022, "Porte", (0, -1, 0), .9, .18, .006, .7, .35)   # plinthe rapportée, mangée par la pluie
    for z in (.20, 2.10):
        penture(t, (.0, .0405, z), 1, 1.02, (0, 1, 0))
        tour(t, [(.017, -.045), (.019, -.04), (.019, .04), (.017, .045), (.010, .052), (.0, .06)], (-.004, .040, z), "Fer", 14)
    # Losange de la maison : champ sauge, cadre de laiton, étoile.
    c, r = vec(larg / 2, -.040, 1.46), .345
    q = [c + vec(0, 0, r), c + vec(r * .94, 0, 0), c - vec(0, 0, r), c - vec(r * .94, 0, 0)]
    fond = np.array([x + vec(0, -.002, 0) for x in q] + [x + vec(0, .003, 0) for x in q])
    F = np.array([(0, 3, 2, 1)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)])
    t.pose(fond, F, fond[F][..., (0, 2)], "Gres", .2, .15, .4, False)
    for a, b in zip(q, q[1:] + q[:1]):
        tube(t, [a + vec(0, -.006, 0), b + vec(0, -.006, 0)], 1, "Cuivre", plat=(.024, .016), haut=(0, -1, 0), use=.35, sale=.4)
    for a in q:
        clou(t, a + vec(0, -.010, 0), (0, -1, 0), .019, "Cuivre")
    compas(t, c + vec(0, -.005, 0), .285, ((1, 0, 0), (0, 0, 1)), (0, -1, 0), ("Cuivre", "Laiton"), .024)
    # Anneau de tirage, platine et serrure, des deux côtés.
    for s, y in ((-1, -.038), (1, .040)):
        x, z = larg - .12, 1.02
        bloc(t, (x, y + s * .002, z - .03), (.085, .008, .25), "Fer", None, .004, .001, .001, .03, .7, .2)
        for dz in (-.13, .07):
            clou(t, (x, y + s * .006, z + dz), (0, s, 0), .009)
        tour(t, [(.026, 0), (.024, .012), (.012, .016), (.012, .030), (.016, .036), (0, .040)], (x, y + s * .005, z), "Fer", 18, R=repere((0, s, 0)).T)
        a = np.linspace(0, TAU, 29)[:-1]
        tenu = np.append(a, a[0])                                                            # poli en bas, où la main le prend ; crasseux en haut, où il pivote
        tube(t, np.stack([x + np.sin(a) * .072, np.full(28, y + s * .034), z - .072 + np.cos(a) * .072], 1), .0085 * (1 + .25 * np.cos(a + pi) ** 2), "Acier", 10, ferme=True, use=np.repeat(.3 + .5 * np.clip(-np.cos(tenu), 0, 1), 10), sale=np.repeat(.45 * np.clip(np.cos(tenu), 0, 1), 10))
        tube(t, [(x, y + s * .006, z - .125), (x, y + s * .0075, z - .125)], .008, "Suie", 10)
    t.volume((PORTE[0] / 2, 0, PORTE[1] / 2), (PORTE[0] - .03, .09, PORTE[1] - .03))
    t.ancre("heurtoir", (larg / 2, -.042, 1.06)), t.ancre("poignee", (larg - .12, -.05, .95))
    return t.miroir()


def Volet(miroir=1):
    """Volet de planches vert sauge, peinture passée, deux barres chevillées. Origine : gonds, en bas ; il s'étend vers X = 0,66 × sens."""
    t = Toile("Volet" if miroir > 0 else "VoletMiroir", 34 if miroir > 0 else 35)
    larg, haut, ep = .655, BAIE[2] - BAIE[1] - .02, .032
    n = 4
    b = np.linspace(.012, larg, n + 1) + np.array([0, *(t.h(-.018, .018) for _ in range(n - 1)), 0])
    for i in range(n):
        x = miroir * (b[i] + b[i + 1]) / 2
        planche(t, (x, t.h(-.002, .002), .01 + t.h(0, .010)), (x, t.h(-.002, .002), haut - t.h(0, .010)), b[i + 1] - b[i] - .007, ep, "Volet", (0, -1, 0), 1.2, .16, .007, .6, .14)
    for z in (.26, haut - .28):                                                                   # barres : on les voit, volet ouvert
        planche(t, (miroir * .015, -ep / 2 - .014, z), (miroir * (larg - .012), -ep / 2 - .014, z + t.h(-.004, .004)), .125, .028, "Volet", (0, -1, 0), 1.1, .2, .009, .75, .14)
        for i in range(n):
            for dz in (-.030, .030):
                clou(t, (miroir * (b[i] + b[i + 1]) / 2 + t.h(-.02, .02), -ep / 2 - .029, z + dz + t.h(-.006, .006)), (0, -1, 0), .0095)
        # Penture courte et gond, sous la peinture usée.
        p = vec(0, -ep / 2 - .032, z)
        tube(t, [p, p + vec(miroir * .13, 0, 0), p + vec(miroir * .20, 0, 0)], [1, .9, .45], "Fer", plat=(.040, .006), haut=(0, -1, 0), use=.5, sale=.35)
        tour(t, [(.015, -.036), (.017, -.03), (.017, .03), (.015, .036), (0, .050)], p, "Fer", 12, sale=.3)
        for x in (.05, .12):
            clou(t, p + vec(miroir * x, -.004, 0), (0, -1, 0), .010)
        planche(t, (miroir * .03, ep / 2 + .012, z), (miroir * (larg - .03), ep / 2 + .012, z), .09, .022, "Volet", (0, 1, 0), .8, .2, .007, .6, .12)
    tube(t, courbe([(miroir * (larg - .07), -ep / 2 - .004, haut * .50), (miroir * (larg - .07), -ep / 2 - .030, haut * .50 - .01), (miroir * (larg - .07), -ep / 2 - .030, haut * .50 - .09), (miroir * (larg - .07), -ep / 2 - .004, haut * .50 - .10)], 5), .0055, "Fer", 8, use=.7)
    t.volume((miroir * larg / 2, 0, haut / 2), (larg, .08, haut))
    return t


def VoletMiroir():
    return Volet(-1)


# -- marquise et gouttières ---------------------------------------------------------------------------
def _acanthe(t, p, s, r, n=(0, -1, 0), matiere="Charpente"):
    """Feuille d'acanthe couchée sur sa volute, taillée dans la masse : tige, trois lobes, œil."""
    p, n = vec(p), vec(n)
    u, v = vec(s, 0, 0), vec(0, 0, 1)
    tige = spirale(p, (u, v), r, r * .13, 2.9, -6.0, 36)
    tube(t, tige, np.linspace(1.15, .5, 36), matiere, plat=(r * .34, r * .36), haut=n, use=.95, sale=.25)
    tour(t, [(.0, 0), (r * .20, .002), (r * .22, r * .10), (r * .12, r * .20), (.0, r * .24)], p + n * r * .05, matiere, 14, R=repere(n).T, use=.9)
    for k, (i, l, a) in enumerate(((2, .95, .55), (8, .85, .85), (14, .70, 1.1))):                # lobes en gouttière, dehors de la volute
        o = tige[i]
        d = unit(o - p) * cos(a) + unit(tige[i + 1] - tige[i]) * -sin(a)
        c = np.cross(n, d)
        x = np.linspace(0, 1, 9)
        larg = np.sin(pi * np.clip(x * .92 + .08, 0, 1)) ** .7 * r * .30
        axe = np.array([o + d * r * l * q + c * r * .22 * q * q * (1 if s > 0 else -1) + n * (r * .10 * sin(pi * q)) for q in x])
        A = []
        for a_, w, q in zip(axe, larg, x):
            creux = r * .10 * (1 - q * .5)
            A.append([a_ + c * w + n * creux, a_ + c * w * .45 - n * creux * .1, a_ + n * creux * .55, a_ - c * w * .45 - n * creux * .1, a_ - c * w + n * creux, a_ - c * w * .8 - n * r * .16, a_ + c * w * .8 - n * r * .16])
        A = np.array(A)
        if np.dot(np.cross(A[4, 1] - A[4, 0], A[5, 0] - A[4, 0]), n) * 1 < 0:
            A = A[:, ::-1]
        t.peau(A, matiere, bouts=(True, True), use=np.tile([.9, .1, .55, .1, .9, .2, .2], (9, 1)), sale=np.tile([.0, .55, .1, .55, .0, .3, .3], (9, 1)))


def Marquise():
    """Petit toit de porche sur deux grandes consoles taillées, avec ses ardoises moussues, sa rive courbe et son tympan d'acanthe."""
    t = Toile("Marquise", 36)
    h = lambda x: 3.08 - .52 * np.abs(x) + .070 * x * x + .20 * np.maximum(0, np.abs(x) - 1.0) ** 2
    y0, y1, X = -1.14, -.27, 1.66
    for s in (-1, 1):
        x = s * 1.12
        poutre(t, (x, -.36, .30), (x, -.36, 2.340), .20, .13, "Charpente", (0, -1, 0), .018, 1.1, use=.5, sale=.12)     # pilastre
        bloc(t, (x, -.365, .150), (.285, .215, .315), "CalcaireUse", None, .016, .010, .012, .10, .5, .35)                  # dé de pierre, pour garder le bois au sec
        for z, l, hh in ((2.24, .26, .07), (2.32, .30, .07)):
            bloc(t, (x, -.37, z), (l, .19, hh), "Charpente", None, .016, .008, .002, .06, .7, .2, fil=0)
        console(t, (x, -.41, 2.320), (0, -1, 0), .64, .84, .17)
        poutre(t, (x, -.26, 2.405), (x, y0 + .03, 2.405), .18, .15, "Charpente", (0, 0, 1), .016, 1., use=.5)
        bloc(t, (x, y0 + .02, 2.405), (.22, .06, .20), "Charpente", None, .020, .006, .002, .05, .7, fil=2)
        for z in (1.50, 2.08):
            cheville(t, (x, -.428, z), (0, -1, 0), .015, .014)
    w, zb = PORTE[0] / 2 + .05, PORTE[1]                                                         # linteau cintré : il cache les coins hauts du vantail
    k = np.linspace(-1, 1, 15)
    for s in (-1, 1):                                                                            # feuillures : elles couvrent le jeu du vantail
        poutre(t, (s * (PORTE[0] / 2 + .012), -.120, .0), (s * (PORTE[0] / 2 + .012), -.120, PORTE[1] + .02), .085, .034, "Charpente", (0, -1, 0), .006, .7, fente=False, use=.45, sale=.2)
    poutre(t, (-w, -.115, PORTE[1] + .012), (w, -.115, PORTE[1] + .012), .090, .050, "Charpente", (0, -1, 0), .006, .7, fente=False, use=.35, sale=.35)     # battée du haut : la lampe ne file plus par-dessus le vantail
    for dy, bas, e in ((-.335, .150, .07), (-.295, .125, .05)):
        arc = np.stack([k * w, np.full(15, dy), zb - bas * np.abs(k) ** 2.1 - .012], 1)
        haut_ = np.stack([k * w, np.full(15, dy), np.full(15, zb + .14)], 1)
        A = np.stack([arc + vec(0, -e / 2, 0), haut_ + vec(0, -e / 2, 0), haut_ + vec(0, e / 2, 0), arc + vec(0, e / 2, 0)], 1)[:, ::-1]
        t.peau(A, "Charpente", use=.55, sale=.2, lisse=False)
    poutre(t, (-1.22, y0 + .11, 2.400), (1.22, y0 + .11, 2.400), .15, .16, "Charpente", (0, 0, 1), .016, 1., fleche=.05, use=.5)
    # Fronton taillé à jour dans un chêne plus clair : une palmette, deux rinceaux d'acanthe de chaque côté, un cordon de perles au pied.
    yt, taille = y0 + .030, "Sculpture"
    for s in (-1, 1):
        _acanthe(t, (s * .395, yt, 2.622), s, .122, matiere=taille)
        _acanthe(t, (s * .745, yt + .004, 2.578), -s, .080, matiere=taille)
        _acanthe(t, (s * 1.010, yt + .006, 2.545), s, .052, matiere=taille)
        tube(t, courbe([(s * .07, yt, 2.520), (s * .24, yt - .006, 2.498), (s * .50, yt, 2.512), (s * .64, yt - .004, 2.500), (s * .90, yt, 2.508), (s * 1.16, yt + .004, 2.492)], 8), np.linspace(1.1, .6, 41), taille, plat=(.030, .034), haut=(0, -1, 0), use=.9, sale=.3)
        tube(t, courbe([(s * .515, yt + .002, 2.600), (s * .575, yt - .012, 2.650), (s * .640, yt, 2.640)], 8), np.linspace(.8, .35, 17), taille, plat=(.034, .030), haut=(0, -1, 0), use=.9, sale=.3)
    for k in range(-4, 5):
        a = k * .33
        l = .305 - .018 * abs(k) ** 1.25
        d = vec(sin(a), 0, cos(a))
        p = vec(0, yt - .012, 2.520)
        bout_ = p + d * l + vec(.016 * np.sign(k), .008, -.010 * abs(k))                                                  # la pointe se recourbe
        tube(t, [p + d * .03, p + d * l * .42 + vec(0, -.022, 0), p + d * l * .80 + vec(0, -.014, 0), p + d * l * .95 + vec(0, -.002, 0), bout_], [.42, .92, .95, .62, .25], taille, plat=(.060, .044), haut=(0, -1, 0), use=.95, sale=.25)
        tube(t, [p + d * .06 + vec(0, -.018, 0), p + d * l * .72 + vec(0, -.030, 0)], [.0045, .0022], taille, 6, use=1.)                # sa nervure
    tour(t, [(.0, 0), (.056, .004), (.060, .024), (.046, .030), (.040, .044), (.022, .058), (.0, .062)], (0, yt - .010, 2.535), taille, 18, R=repere((0, -1, 0)).T, use=.9)
    for x in np.arange(-1.14, 1.15, .060):
        tour(t, [(0, -.011), (.0105, -.004), (.0105, .004), (0, .011)], (x, y0 + .030, 2.4805 - .0035 * abs(x)), taille, 9, use=.95)
    xs = np.linspace(0, X, 200)
    zs = h(xs)
    S = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xs), np.diff(zs)))])
    def sur(s, sens, e):
        s = np.clip(s, .006, S[-1] - .006)
        x, z = np.interp(s, S, xs), np.interp(s, S, zs)
        dx, dz = np.interp(s + .005, S, xs) - np.interp(s - .005, S, xs), np.interp(s + .005, S, zs) - np.interp(s - .005, S, zs)
        n = np.hypot(dx, dz)
        dx, dz = dx / n, dz / n
        return (sens * (x - dz * e), z + dx * e), (sens * dx, dz), (-sens * dz, dx)
    couverture = []
    for sens in (-1, 1):
        for y in np.linspace(y0 + .06, y1 - .03, 5):
            s = np.linspace(.01, S[-1] - .01, 9)
            (x, z), _, _ = sur(s, sens, -.055)
            axe = np.stack([x, np.full_like(x, y), z], 1)
            poutre(t, axe[0], axe[-1], .06, .07, "Charpente", (0, 0, 1), .008, .8, fente=False, axe=axe, use=.35)
        for i in range(10):
            (x, z), _, nn = sur((i + .5) * S[-1] / 10, sens, -.010)
            planche(t, (x, y0 + .02, z), (x, y1, z), S[-1] / 10 - .004, .020, "Solive", (nn[0], 0, nn[1]), .4, .6, .003, .15, .06)
        s = np.linspace(0, S[-1], 14)
        for e, w, hh, d in ((-.100, .065, .20, 0), (-.022, .10, .045, -.010), (-.205, .085, .032, -.006)):
            (x, z), _, _ = sur(s, sens, e)
            axe = np.stack([x, np.full_like(x, y0 + d), z], 1)
            poutre(t, axe[0], axe[-1], w, hh, "Charpente", (0, 0, 1), .008, .7, fente=False, axe=axe, use=.5)
        s, rang, depuis = S[-1] + .03, 0, len(t.P)
        while s > .08:
            p = .115
            haut = max(s - p * 2.2, 0)
            (_, _), d, n = sur((s + haut) / 2, sens, 0)
            (x, z), _, _ = sur(haut, sens, .010)
            R = np.array([np.cross((d[0], 0, d[1]), (n[0], 0, n[1])), (d[0], 0, d[1]), (n[0], 0, n[1])])
            bord = y0 - .11 + t.h(-.010, .010)
            for k in (1, 2):                                                                       # la rive feuilletée, comme au grand toit
                corps._pose_ardoise(t, x - n[0] * .013 * k, bord + .085 + .004 * k, z - n[1] * .013 * k, R, .17, s - haut - t.h(.0, .03), .5 + .4 * s / S[-1], 0., t.h(.012, .015), .013 / p, .5)
            y = bord - (.07 if rang % 2 else 0)
            while y < y1 - .02:
                l = min(t.h(.13, .19), y1 + .01 - y)
                if l > .06:
                    a, b = max(y, bord), y + l
                    corps._pose_ardoise(t, x, (a + b) / 2, z, R, b - a - .005, s - haut, .5 + .4 * s / S[-1], .5 * np.exp(-(y1 - b) / .12), t.h(.011, .015), .013 / p, np.exp(-(a - bord) / .15), rang < 2)
                y += l
            s, rang = s - p, rang + 1
        couverture += t.P[depuis:]
    depuis = len(t.P)
    planche(t, (0, y0 - .10, 3.120), (0, y1, 3.120), .15, .016, "Plomb", (0, 0, 1), .8, .1, .004, .4, .3, bout="Plomb")
    for s in (-1, 1):
        planche(t, (s * .075, y0 - .098, 3.095), (s * .075, y1, 3.095), .10, .010, "Plomb", (s * .5, 0, 1), .8, .1, .003, .4, .3, bout="Plomb")
    for q in couverture + t.P[depuis:]:                                                             # le même rouleau que le grand toit, en petit
        u = np.clip((X + .04 - np.abs(q[:, 0])) / .7, 0, 1)
        q[:, 2] += .15 * (1 - (1 - np.clip((q[:, 1] - y0 - .03) / .26, 0, 1)) ** 2) * u * u * (3 - 2 * u)
    poutre(t, (0, y0 - .06, 2.835), (0, y0 - .06, 3.180), .14, .15, "Charpente", (0, -1, 0), .018, 1., use=.55)              # poinçon et pomme de pierre
    bloc(t, (0, y0 - .06, 3.200), (.21, .21, .05), "Charpente", None, .012, .006, .002, .06, .7, fil=0)
    tour(t, [(.055, 0), (.060, .02), (.040, .04), (.062, .075), (.078, .115), (.066, .16), (.034, .20), (.0, .235)], (0, y0 - .05, 3.220), "CalcaireUse", 20, use=.5, sale=.45, ondule=.03)
    t.volume((0, (y0 + y1) / 2, 2.84), (3.1, y1 - y0, .34))
    for s in (-1, 1):
        t.volume((s * 1.12, -.37, 1.17), (.22, .16, 2.34)), t.volume((s * 1.12, (y0 - .41) / 2, 2.360), (.20, -.41 - y0, .24))
        t.ancre("lanterne_gauche" if s < 0 else "lanterne_droite", (s * 1.50, -.285, 1.98))
    t.ancre("enseigne", (2.02, -.325, 2.60))
    return t


def Gouttieres():
    """Gouttières demi-rondes de cuivre patiné sous les deux égouts, crochets de fer, coude et descente vers le tonneau. La façade reste nue."""
    t = Toile("Gouttieres", 37)
    (xe, ze), _, _ = pente(LONG, 1, 0)
    xg, zg, r = xe + .058, ze - .060, .072
    a = np.linspace(pi, TAU, 11)
    forme = [(cos(x) * r, sin(x) * r) for x in a] + [(r + .006, .010), (r - .002, .014)] + [(cos(x) * (r - .004), sin(x) * (r - .004) + .002) for x in a[::-1]] + [(-r - .004, .008)]
    forme = np.array(forme)
    for s, depart in ((-1, 1.05), (1, CROISEE + TRAVERSE.rive + .16)):
        niveau = lambda y: zg + (ARRIERE - y) * .005                                       # l'eau court vers le fond
        Y = np.linspace(depart, ARRIERE + .02, 30)
        chute = niveau(Y) - zg
        A = np.stack([np.stack([s * (xg + forme[:, 0]), np.full(len(forme), y), zg + c + forme[:, 1]], 1) for y, c in zip(Y, chute)])
        if s < 0:
            A = A[:, ::-1]
        t.peau(A[:, ::-1], "Cuivre", use=.25, sale=np.clip(.42 + .5 * nuage(A.reshape(-1, 3), 2.3, 4, 3), 0, 1))
        for y in (depart + .01, ARRIERE - .02):
            c = niveau(y)
            demi = np.array([(s * (xg + cos(x) * r), y, c + sin(x) * r) for x in a])
            bloc(t, demi.mean(0) + vec(0, 0, .018), (.13, .006, .055), "Cuivre", None, .002, 0, .001, .04, .3, .5)
        for y in np.arange(depart + .25, ARRIERE, .82):
            c = niveau(y)
            l = [(s * (xe - .16), y, ze + .02)] + [(s * (xg + cos(x) * (r + .004)), y, c + sin(x) * (r + .004)) for x in a] + [(s * (xg + r - .01), y, c + .022)]
            tube(t, l, 1, "Fer", plat=(.020, .005), haut=(0, 1, 0), use=.4, sale=.3)
        # Descente : entonnoir, coude jusqu'au mur, colliers, bec.
        y = P - .78
        mur = M + E + .06
        haut = [(s * xg, y, zg - .06), (s * xg, y, zg - .16), (s * (xg - .10), y + .10, zg - .30), (s * (mur + .06), y + .52, zg - .52), (s * (mur + .02), y + .62, zg - .64)]
        pied = (s * (mur + .02), y + .62, .78 if s > 0 else SOL + .25)
        bec = [(pied[0], pied[1], pied[2] - .05), (pied[0] + s * .04, pied[1], pied[2] - .13), (pied[0] + s * .16, pied[1], pied[2] - .19)]
        ligne = np.concatenate([courbe(haut, 6), [(pied[0], pied[1], z) for z in np.linspace(zg - .9, pied[2] + .1, 6)], courbe(bec, 5)])
        rr = np.full(len(ligne), .036)
        rr[0], rr[1] = .055, .048
        tube(t, ligne, rr, "Cuivre", 18, use=.3, sale=.45)
        for z in np.linspace(pied[2] + .25, zg - 1.0, 3):
            b = np.linspace(0, TAU, 21)[:-1]
            tube(t, [(pied[0] + cos(x) * .041, pied[1] + sin(x) * .041, z) for x in b], 1, "Fer", plat=(.006, .022), haut=(0, 0, 1), ferme=True, sale=.4)
            tube(t, [(pied[0] - s * .03, pied[1], z), (s * (M + E - .03), pied[1], z)], .007, "Fer", 8)
    return t


# -- foyer ---------------------------------------------------------------------------------------------
def Foyer():
    """Cheminée de la salle : âtre noirci, jambages de pierre, linteau de chêne, hotte d'enduit qui monte dans le comble."""
    t = Toile("Foyer", 38)
    x, fond, avant = FOYER, P - .02, 6.86
    suie = lambda q: np.clip(1.15 - np.hypot((q[:, 0] - x) / .9, (q[:, 2] - .25) / 1.35) + .3 * nuage(q, 4, 3, 2), .1, 1)
    k = dict(eclat=.014, arrondi=.014, relief=.006, maille=.075, use=.5)
    z, r = 0., 0
    while z < 1.14:                                                                               # jambages en pierre de taille
        h = .19
        for s in (-1, 1):
            if r % 2:
                bloc(t, (x + s * .84, avant + .19, z + h / 2), (.38, .37, h - .008), "PierreFoyer", tourne((0, 0, 1), t.h(-.01, .01)), sale=lambda q: suie(q) * .5, **k)
                bloc(t, (x + s * .84, avant + .57, z + h / 2), (.37, .37, h - .008), "PierreFoyer", sale=suie, **k)
            else:
                bloc(t, (x + s * .84, avant + .29, z + h / 2), (.37, .57, h - .008), "PierreFoyer", tourne((0, 0, 1), t.h(-.01, .01)), sale=lambda q: suie(q) * .5, **k)
                bloc(t, (x + s * .84, avant + .67, z + h / 2), (.36, .17, h - .008), "PierreFoyer", sale=suie, **k)
        assise(t, x - .68, x + .68, fond - .05, z, z + h, .10, "PierreFoyer", -1, (.18, .34), .01, sale=suie, **k)
        z, r = z + h, r + 1
    bloc(t, (x, fond - .02, .62), (1.5, .05, 1.28), "Mortier", None, .003, 0, .002, .3, 0, 1.)
    bloc(t, (x, fond - .055, .50), (.72, .028, .62), "Fer", None, .008, .002, .002, .05, .5, .55)     # plaque de fonte à l'étoile
    compas(t, (x, fond - .071, .52), .20, ((1, 0, 0), (0, 0, 1)), (0, -1, 0), ("Fer", "Fer"), .012)
    for i in range(5):                                                                            # sole et dalle d'avant-foyer
        for j, (y0, y1) in enumerate(((6.02, 6.44), (6.44, 6.90), (6.90, P - .03))):
            a = x - 1.16 + i * .464 + (.0 if j % 2 else .05)
            b = a + .464 if i < 4 else x + 1.16
            a = x - 1.16 if i == 0 else a
            bloc(t, ((a + b) / 2, (y0 + y1) / 2, .012), (b - a - .007, y1 - y0 - .007, .075), "PierreFoyer", None, .010, .010, .003, .08, .6, lambda q: np.clip(suie(q) * 1.1 - .25 + .5 * np.clip((q[:, 1] - 6.7) / .4, 0, 1), 0, 1))
    planche(t, (x - 1.18, 6.00, .016), (x + 1.18, 6.00, .016), .05, .07, "ChenePatine", (0, 0, 1), .7, .3, .008, .7)
    poutre(t, (x - 1.20, avant + .14, 1.275), (x + 1.20, avant + .14, 1.275), .30, .27, "Charpente", (0, 0, 1), .022, 1.3, sale=.22, use=.55)
    compas(t, (x, avant - .018, 1.275), .085, ((1, 0, 0), (0, 0, 1)), (0, -1, 0), ("Laiton", "Cuivre"), .006)
    for s in (-1, 1):                                                                            # corbeaux sous le linteau
        q = [vec(x + s * .84, avant + .05, 1.00), vec(x + s * .84, avant - .03, 1.07), vec(x + s * .84, avant - .07, 1.135)]
        poutre(t, q[0], q[-1], .20, .10, "PierreFoyer", (0, -1, 0), .016, .8, fente=False, axe=courbe(q, 4), bout="PierreFoyer", use=.5, sale=.2)
    planche(t, (x - 1.30, avant + .07, 1.438), (x + 1.30, avant + .07, 1.438), .40, .05, "ChenePatine", (0, 0, 1), 1., .2, .010, .7, .08)
    planche(t, (x - 1.25, avant - .10, 1.400), (x + 1.25, avant - .10, 1.400), .035, .03, "ChenePatine", (0, -1, 0), .5, .3, .008, .6, .1)
    # Hotte : un tronc de pyramide aux angles adoucis, lissé à la main.
    Z = np.concatenate([np.linspace(1.46, 3.05, 12), np.linspace(3.2, 5.15, 11)])
    an = []
    for z in Z:
        k_ = np.clip((z - 1.46) / 1.5, 0, 1)
        k_ = k_ * k_ * (3 - 2 * k_)
        demi, prof = 1.08 - .58 * k_, .70 - .02 * k_
        y0 = P - .01 - prof
        c = .05
        tour_ = []
        for u in np.linspace(-demi + c, demi - c, 9):
            tour_.append((x + u, y0))
        for v in np.linspace(y0 + c, P - .012, 6):
            tour_.append((x + demi, v))
        tour_.append((x + demi - .02, P - .004)), tour_.append((x - demi + .02, P - .004))
        for v in np.linspace(P - .012, y0 + c, 6):
            tour_.append((x - demi, v))
        an.append([(a, b, z) for a, b in tour_])
    an = np.array(an)
    an[..., 2] = np.minimum(an[..., 2], toit(an[..., 0]) - .035)                                  # elle s'arrête sous le voligeage
    an[..., :2] += (nuage(an, 1.6, 7, 3)[..., None] * .012)
    t.peau(an, "EnduitChaud", sale=np.clip(.75 - (an[..., 2] - 1.46) * 1.1 + .4 * nuage(an, 3, 9, 3), .05, .85).ravel(), use=0)
    for s in (-1, 1):
        t.volume((x + s * .87, avant + .38, .6), (.44, .76, 1.2))
    t.volume((x, fond - .05, .6), (1.4, .14, 1.2)), t.volume((x, avant + .30, 2.1), (2.3, .74, 1.7)), t.volume((x, avant + .40, 3.6), (1.15, .76, 1.4))
    t.volume((x, 6.82, .02), (2.34, 1.60, .06))
    # Une bûche allumée n'est pas un passage : la gueule du foyer est fermée aux joueurs.
    t.volume((x, 7.10, .45), (1.3, .50, .9))
    t.ancre("foyer", (x, 7.14, .05)), t.ancre("cremaillere", (x, 7.12, 1.13)), t.ancre("manteau_0", (x - .95, avant + .02, 1.463)), t.ancre("manteau_1", (x - .32, avant + .02, 1.463))
    t.ancre("manteau_2", (x + .36, avant + .02, 1.463)), t.ancre("manteau_3", (x + .95, avant + .02, 1.463)), t.ancre("au_dessus", (x, avant + .065, 2.15))
    return t


def Poele():
    """Poêle de pierre de l'entrée : socle qui sert de banc chaud, gueule voûtée tournée vers la porte, tablette, et sa colonne qui file au toit."""
    t = Toile("Poele", 47)
    cx, cy, lx, ly = POELE
    x1, e = cx + lx / 2, .24                                                                     # la face du feu regarde la porte d'entrée
    zg, demi, naiss = .34, .26, .66                                                               # gueule : seuil, demi-largeur, naissance de la voûte
    clef = naiss + demi
    k = dict(eclat=.016, arrondi=.018, relief=.007, maille=.075, use=.5)
    suie = lambda q: np.clip(1.05 - np.hypot((q[:, 1] - cy) / .55, (q[:, 2] - .80) / .55) + .3 * nuage(q, 4, 3, 2), .08, 1)
    def face_du_feu(z0, z1, r):
        """Assise de la face percée : les pierres s'arrêtent à la voûte."""
        zm = (z0 + z1) / 2
        trou = 0 if zm < zg else demi + .13 if zm < naiss else sqrt(max(0, (demi + .13) ** 2 - (zm - naiss) ** 2))
        a, b = (cy - ly / 2 + (0 if r % 2 else e), cy + ly / 2 - (0 if r % 2 else e))
        for p, q in ([(a, cy - trou), (cy + trou, b)] if trou > .05 else [(a, b)]):
            if q - p > .05:
                assise(t, p, q, x1 - e / 2, z0, z1, e, "PierreFoyer", 1, (.20, .42), axe=1, sale=suie, **k)
    z, r = .10, 0
    for s in (-1, 1):                                                                             # socle débordant : on s'y assoit, le dos au chaud
        bloc(t, (cx, cy + s * (ly / 4 + .04), .05), (lx + .20, ly / 2 + .075, .13), "PierreFoyer", None, .022, .014, .006, .09, .65, .25)
    while z < 3.34:
        h = t.h(.17, .24) if z > 1.25 else .20
        for s in (-1, 1):
            a, b = (cx - lx / 2 + (e if r % 2 else 0), x1 - (e if r % 2 else 0))
            assise(t, a, b, cy + s * (ly - e) / 2, z, z + h, e, "PierreFoyer", s, (.22, .48), sale=.12, **k)
        assise(t, cy - ly / 2 + (0 if r % 2 else e), cy + ly / 2 - (0 if r % 2 else e), cx - (lx - e) / 2, z, z + h, e, "PierreFoyer", -1, (.22, .44), axe=1, sale=.15, **k)
        face_du_feu(z, z + h, r)
        z, r = z + h, r + 1
    bloc(t, (cx, cy, (1.16 + z) / 2), (lx - .10, ly - .10, z - 1.16), "Mortier", None, .004, 0, .003, .3, 0, .35)   # blocage de la colonne, au-dessus du feu
    bloc(t, (cx, cy, .20), (lx - .10, ly - .10, .27), "Mortier", None, .004, 0, .003, .12, 0, .9)                    # sole
    bloc(t, (cx - lx / 2 + .18, cy, .74), (.06, ly - .30, .90), "Mortier", None, .004, 0, .004, .12, 0, 1.)          # contrecœur
    for s in (-1, 1):
        bloc(t, (cx, cy + s * (ly / 2 - .17), .74), (lx - .30, .06, .90), "Mortier", None, .004, 0, .004, .12, 0, 1.)
    for i in range(7):                                                                            # claveaux de la voûte, la clef dépasse
        o = pi * (i + .5) / 7
        R = np.stack([vec(1, 0, 0), vec(0, sin(o), -cos(o)), vec(0, cos(o), sin(o))], 1)
        fort = .03 if i == 3 else 0
        bloc(t, (x1 - e / 2 + .012 + fort / 2, cy + cos(o) * (demi + .07), naiss + sin(o) * (demi + .07 + fort / 2)), (e + fort, pi * (demi + .07) / 7 - .010, .14 + fort), "PierreFoyer", R, .012, .010, .005, .06, .6, suie)
    o = np.linspace(0, pi, 15)                                                                    # garnissage de mortier : aucun jour entre la voûte et les assises
    dedans_ = np.cos(o) * (demi + .03), naiss + np.sin(o) * (demi + .03)
    large = (demi + .24) / np.maximum(np.abs(np.cos(o)), np.abs(np.sin(o)))
    dehors_ = np.cos(o) * large, naiss + np.sin(o) * large
    A = np.stack([np.stack([np.full(15, x), cy + u, v], 1) for x, (u, v) in ((x1 - .07, dedans_), (x1 - .07, dehors_), (x1 - .20, dehors_), (x1 - .20, dedans_))], 1)
    t.peau(A, "Mortier", bouts=(True, True), use=.1, sale=.75, lisse=False)
    compas(t, (x1 + .047, cy, naiss + demi + .085), .045, ((0, 1, 0), (0, 0, 1)), (1, 0, 0), ("Laiton", "Cuivre"), .005)
    for s in (-1, 1):                                                                            # jambages, puis grille basse qui retient les braises
        bloc(t, (x1 - e / 2 + .010, cy + s * (demi + .065), (zg + naiss) / 2), (e, .13, naiss - zg - .008), "PierreFoyer", None, .014, .012, .005, .07, .6, suie)
    for zz in (zg + .05, zg + .13):
        tube(t, [(x1 - .05, cy - demi, zz), (x1 - .05, cy + demi, zz)], .008, "Fer", 8, sale=.5)
    for i in range(7):
        y = cy - demi + .04 + i * (2 * demi - .08) / 6
        tube(t, [(x1 - .05, y, zg), (x1 - .05, y, zg + .17)], .006, "Fer", 8, sale=.5)
        tour(t, [(.0, 0), (.010, .006), (.006, .016), (.0, .030)], (x1 - .05, y, zg + .165), "Fer", 8, sale=.3)
    bloc(t, (cx, cy, 1.335), (lx + .16, ly + .16, .065), "CalcaireUse", None, .014, .012, .003, .08, .65, .15)      # tablette : on y pose une lampe, une tasse, un souvenir
    bloc(t, (cx, cy, 1.290), (lx + .08, ly + .08, .040), "PierreFoyer", None, .010, .008, .003, .08, .5, .15)
    p = vec(cx - .34, cy - ly / 2, 2.12)                                                                 # crochet de la lanterne, côté fenêtre
    tube(t, courbe([p + vec(0, .03, 0), p + vec(0, -.24, .05), p + vec(0, -.32, .02), p + vec(0, -.32, -.03), p + vec(0, -.29, -.045)], 6), .008, "Fer", 10)
    bloc(t, p + vec(0, -.006, 0), (.06, .012, .11), "Fer", None, .004, .002, .001, .03, .5, .3)
    t.ancre("foyer", (x1 - .30, cy, zg + .005)), t.ancre("crochet", p + vec(0, -.315, -.035))
    for i, q in enumerate(((x1 + .03, cy - .27), (x1 + .03, cy + .28))):
        t.ancre(f"tablette_{i}", (*q, 1.368))
    t.volume((cx, cy, .70), (lx + .03, ly + .03, 1.40)), t.volume((cx, cy, .05), (lx + .20, ly + .15, .13)), t.volume((cx, cy, 2.35), (lx + .03, ly + .03, 2.0))
    return t


# -- sols et lambris --------------------------------------------------------------------------------------
def lames(t, x0, x1, y0, y1, z, ep, axe, trous=(), matiere="Plancher", larges=(.13, .21), longs=(1.3, 3.1), passage=None):
    """Lames de longueurs et largeurs inégales, clouées, un peu creusées là où l'on marche."""
    a, b = (x0, x1) if axe == 1 else (y0, y1)
    c, d = (y0, y1) if axe == 1 else (x0, x1)
    u = a
    while u < b - 1e-6:
        w = min(t.h(*larges), b - u)
        if b - u - w < .07:
            w = b - u
        v = c - t.h(0, 1.4)
        while v < d - 1e-6:
            l = t.h(*longs)
            p, q = max(v, c), min(v + l, d)
            if d - q < .25:
                q = d
            v = q if q == d else v + l
            morceaux = [(p, q)]
            for (tx0, tx1, ty0, ty1) in trous:
                ta, tb, tc, td = (tx0, tx1, ty0, ty1) if axe == 1 else (ty0, ty1, tx0, tx1)
                if u + w > ta + .01 and u < tb - .01:
                    morceaux = [m for p_, q_ in morceaux for m in ((p_, min(q_, tc)), (max(p_, td), q_)) if m[1] - m[0] > .03]
            for p_, q_ in morceaux:
                m = u + w / 2
                A, B = ((m, p_ + .001, z - ep / 2), (m, q_ - .001, z - ep / 2)) if axe == 1 else ((p_ + .001, m, z - ep / 2), (q_ - .001, m, z - ep / 2))
                use = .35
                if passage is not None:
                    use = passage((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
                dz = t.h(-.0015, .0015)
                planche(t, vec(A) + vec(0, 0, dz), vec(B) + vec(0, 0, dz), w - .003, ep, matiere, (0, 0, 1), .45, .34, .0035, use, .14)
                for bout in (.03, None, -.03):
                    e = (p_ + .03) if bout == .03 else (q_ - .03) if bout else None
                    if e is not None and q_ - p_ > .2:
                        for f in (-.28, .28):
                            clou(t, (m + f * w, e, z + dz) if axe == 1 else (e, m + f * w, z + dz), (0, 0, 1), .0045)
        u += w
    return t


def Plancher():
    t = Toile("Plancher", 39)
    chemin = lambda x, y: .30 + .65 * np.exp(-(x / .8) ** 2) * (y < 4.5) + .4 * np.exp(-((y - 5.2) / .7) ** 2)
    lames(t, -M, M, 0, P, 0, .032, 1, [(FOYER - 1.19, FOYER + 1.19, 5.98, P)], passage=chemin)
    bois, haut = lambda m: m == "Plancher", (0, 0, 1)
    peint(t, ride(sentier([(0, .2, 0), (-.06, 2.0, 0), (-.9, 4.1, 0), (FOYER + .1, 5.9, 0)], .34), .10, 2.3, 4), .11, .86, .12, .26, bois, haut)     # de la porte au feu, mille fois par an
    peint(t, ride(sentier([(-.1, 1.5, 0), (-2.6, 1.0, 0), (-4.2, .8, 0)], .24), .09, 2.3, 7), .12, .78, .12, .22, bois, haut)                          # et jusqu'à l'escalier
    peint(t, ride(boule((.05, .22, 0), (.62, .34, .2)), .08, 5, 2), .07, .55, .70, .22, bois, haut)                                                  # la boue des bottes, derrière le seuil
    peau = Peau(t, bois, ((-M, 0, -.01), (M, P, .02)))
    for k in range(30):                                                                                                                              # braises sautées du foyer, hors du tapis
        x = FOYER + t.h(1.24, 1.62) * (1 if k % 3 else -1) + (t.h(-.1, .35) if k % 3 else t.h(-.3, .05))
        peau.tache((x, 5.96 - t.h(0, 1) ** 1.6 * .8, 0), haut, t.h(.0035, .012), 1., 0., 1., k, .55, 2, 9)
    for cx, cy, a0 in ((1.72, 2.62, 1.4), (3.02, 2.95, -1.7), (2.10, 2.02, .1), (2.62, 3.52, 3.2)):                                                  # les chaises que l'on tire en se levant
        for d in (-.2, .2):
            for k in range(4):
                a, o = a0 + t.h(-.16, .16), vec(cx, cy, 0) + vec(-sin(a0), cos(a0), 0) * (d + t.h(-.02, .02))
                peau.griffe(o, o - vec(cos(a), sin(a), 0) * t.h(.08, .30), haut, t.h(.0012, .0028))
    bloc(t, (0, P / 2, -.10), (L + .1, P + .1, .12), "Suie", None, .003, 0, 0, 1., 0, .8)
    t.volume((0, P / 2, -.12), (L + .6, P + .6, .24))
    return t


def Lambris():
    """Soubassement de panneaux à cadres le long des murs, cimaise, et plinthe qui a vu des bottes."""
    t = Toile("Lambris", 40)
    H = .93
    def pan(mur, u0, u1, h=H):
        d = -E / 2 - .012
        g = np.sign(u1 - u0)
        n = max(1, int(round(abs(u1 - u0) / .62)))
        planche(t, mur(u0, .065, d - .012), mur(u1, .065, d - .012), .13, .026, "ChenePatine", -mur.n, .5, .3, .006, .6, .28)
        planche(t, mur(u0, h - .035, d - .010), mur(u1, h - .035, d - .010), .075, .024, "ChenePatine", -mur.n, .5, .3, .005, .5, .1)
        planche(t, mur(u0, h + .012, d - .018), mur(u1, h + .012, d - .018), .055, .024, "ChenePatine", (0, 0, 1), .5, .3, .007, .65, .08)
        for i in range(n + 1):
            u = u0 + (u1 - u0) * i / n
            u += g * (.04 if i == 0 else -.04 if i == n else 0)
            planche(t, mur(u, .12, d - .009), mur(u, h - .07, d - .009), .078, .022, "ChenePatine", -mur.n, .5, .3, .005, .45, .12)
        for i in range(n):
            a, b = u0 + (u1 - u0) * (i + .5) / n, abs(u1 - u0) / n - .07
            planche(t, mur(a, .12, d - .001), mur(a, h - .06, d - .001), b, .012, "Chene", -mur.n, .4, .3, .002, .15, .16)
            planche(t, mur(a, .175, d - .007), mur(a, h - .115, d - .007), b - .10, .012, "Chene", -mur.n, .4, .3, .005, .35, .05)
    pan(DROITE, .03, P - .03), pan(GAUCHE, -.03, -P + .03)
    for s in (-1, 1):
        pan(FACADE, s * .98, s * 2.44), pan(FACADE, s * 4.03, s * (M - .03)), pan(FACADE, s * 2.48, s * 3.98, BAIE[1] - .06)
    for a, b, h in ((-M + .03, -4.03, H), (-3.98, -2.48, BAIE[1] - .06), (-2.44, -.70, H)):
        pan(DOS, a, b, h)
    pan(DOS, 2.98, 3.98, BAIE[1] - .06), pan(DOS, 4.03, M - .03)
    # Encadrement de la porte, vu de la salle.
    for s in (-1, 1):
        planche(t, (s * .80, .010, 0), (s * .80, .010, 2.42), .15, .034, "ChenePatine", (0, 1, 0), .6, .25, .008, .6, .1)
    planche(t, (-.93, .014, 2.43), (.93, .014, 2.43), .18, .042, "ChenePatine", (0, 1, 0), .7, .25, .010, .5, .1)
    compas(t, (0, .037, 2.43), .07, ((-1, 0, 0), (0, 0, 1)), (0, 1, 0), ("Laiton", "Laiton"), .005)
    return t


# -- étage -----------------------------------------------------------------------------------------------------
PALIER = (-1.70, -.80, 3.65)              # x gauche, x droite, y avant du palier d'arrivée


def Mezzanine():
    """Le comble aménagé, acheté plus tard par le joueur : sommier, solives, plancher et palier suspendu au faîtage."""
    t = Toile("Mezzanine", 41)
    poutre(t, (-M + .02, BORD + .11, 2.555), (M - .02, BORD + .11, 2.555), .22, .26, "Charpente", (0, 0, 1), .020, 1.2, use=.5, sale=.05)
    poutre(t, (1.45, BORD + .11, 0), (1.45, BORD + .11, 2.43), .18, .18, "Charpente", (0, -1, 0), .020, 1.1, use=.6, sale=.08)
    bloc(t, (1.45, BORD + .11, .06), (.28, .28, .13), "CalcaireUse", None, .018, .012, .003, .07, .5, .1)
    for s in (-1, 1):
        a, b = vec(1.45 + s * .08, BORD + .11, 1.86), vec(1.45 + s * .66, BORD + .11, 2.44)
        poutre(t, a, b, .11, .12, "Charpente", (0, 0, 1), .014, 1., axe=courbe([a, vec(1.45 + s * .17, BORD + .11, 2.24), b], 8), use=.5)
    for i, x in enumerate(np.linspace(-M + .30, M - .30, 17)):
        y1 = P - .01
        if abs(x - FOYER) < .62:
            y1 = 6.90
        poutre(t, (x, BORD + .16, 2.625), (x, y1, 2.625), .10, .14, "Solive", (0, 0, 1), .012, 1., use=.3, sale=.05)
    poutre(t, (FOYER - .68, 6.86, 2.625), (FOYER + .68, 6.86, 2.625), .10, .14, "Solive", (0, 0, 1), .012, 1.)
    lames(t, -M, M, BORD, P, ETAGE, .045, 0, [(FOYER - .53, FOYER + .53, 6.88, P)], "Plancher", (.15, .23), (1.6, 3.4))
    a, b, y = PALIER
    for x in (a + .05, (a + b) / 2, b - .05):
        poutre(t, (x, y + .06, 2.60), (x, BORD + .02, 2.60), .10, .15, "Solive", (0, 0, 1), .012, 1., use=.35)
    poutre(t, (a - .02, y + .05, 2.60), (b + .05, y + .05, 2.60), .11, .17, "Charpente", (0, 0, 1), .014, 1., use=.5)
    lames(t, a, b, y, BORD, ETAGE, .045, 1, (), "Plancher", (.15, .23), (1.6, 3.4))
    t.volume((0, (BORD + P) / 2, 2.60), (L, P - BORD, .30)), t.volume(((a + b) / 2, (y + BORD) / 2, 2.63), (b - a, BORD - y + .1, .24)), t.volume((1.45, BORD + .11, 1.3), (.24, .24, 2.6))
    t.ancre("solive_0", (-3.6, 5.3, 2.55)), t.ancre("solive_1", (-2.9, 5.9, 2.55)), t.ancre("solive_2", (-4.1, 6.4, 2.55)), t.ancre("lanterne_0", (1.45, BORD - .05, 2.05)), t.ancre("lanterne_1", (.2, 5.9, 2.55))
    return t


PAS, GIRON1, GIRON2 = ETAGE / 14, .25, .27


def marche(t, a, b, z, prof, avance, matiere="Plancher"):
    """Marche épaisse à nez rond, creusée au milieu par les pas. a et b : bouts du nez ; `avance` : sens de la montée."""
    a, b, v = vec(*a, z), vec(*b, z), vec(*avance, 0)
    c = (a + b) / 2 + v * (prof / 2 - .03)
    u = unit(b - a)
    R = np.stack([u, unit(np.cross((0, 0, 1), u)), vec(0, 0, 1)], 1)
    long = np.linalg.norm(b - a)
    def creuse(p):
        p = p.copy()
        p[:, 2] -= np.where(p[:, 2] > 0, .011 * np.exp(-(p[:, 0] / .17) ** 2) * np.clip(.35 - p[:, 1] / prof, .1, 1), 0)      # le pied mord le nez, au milieu
        return p
    bloc(t, c - vec(0, 0, .022), (long, prof, .044), matiere, R, .010, .003, .0015, .10, .85, .06, fil=0, deforme=creuse)


def Escalier():
    """Escalier de meunier en deux volées, limons entaillés, placard sous la volée. 14 marches de 19,6 cm."""
    t = Toile("Escalier", 42)
    xg, xd = -M + .012, -3.87
    y0 = PALIER[2] - 4 * GIRON1
    for i in range(4):                                                                            # première volée, vers le fond
        y, z = y0 + i * GIRON1, PAS * (i + 1)
        marche(t, (xg + .03, y), (xd - .02, y), z, GIRON1 + .035, (0, 1))
        planche(t, ((xg), y + .018, z - PAS / 2 - .02), (xd - .02, y + .018, z - PAS / 2 - .02), PAS - .04, .02, "Chene", (0, -1, 0), .4, .4, .003, .4, .2)
    zp = PAS * 5
    planche(t, (xg, PALIER[2] + .018, zp - PAS / 2 - .02), (xd - .02, PALIER[2] + .018, zp - PAS / 2 - .02), PAS - .04, .02, "Chene", (0, -1, 0), .4, .4, .003, .4, .2)
    lames(t, xg, xd + .0, PALIER[2] - .02, BORD - .005, zp, .044, 0, (), "Plancher", (.16, .22), (2, 3))
    for i in range(8):                                                                            # seconde volée, vers le milieu de la salle
        x, z = xd + i * GIRON2, zp + PAS * (i + 1)
        marche(t, (x, BORD - .02), (x, PALIER[2] + .03), z, GIRON2 + .035, (1, 0))
        planche(t, (x + .018, PALIER[2] + .03, z - PAS / 2 - .02), (x + .018, BORD - .02, z - PAS / 2 - .02), PAS - .04, .02, "Chene", (-1, 0, 0), .4, .4, .003, .4, .2)
    planche(t, (PALIER[0] + .008, PALIER[2] + .03, ETAGE - PAS / 2 - .045), (PALIER[0] + .008, BORD - .02, ETAGE - PAS / 2 - .045), PAS - .03, .02, "Chene", (-1, 0, 0), .4, .4, .003, .4, .2)
    # Limons.
    def limon(a, b, h=.27, e=.05, n=(0, -1, 0)):
        poutre(t, a, b, e if abs(n[2]) > .5 else h, e, "ChenePatine", n, .009, .7, fente=False, use=.5, sale=.08)
    limon((xd - .005, y0 - .10, .02), (xd - .005, PALIER[2] + .02, zp - .10), n=(1, 0, 0))
    for y in (PALIER[2] + .005, BORD - .03):
        limon((xd - .04, y, zp - .06), (PALIER[0] + .01, y, ETAGE - .10), n=(0, -1, 0))
    for x, y, z in ((xd - .04, PALIER[2] + .04, 0), (xg + .05, PALIER[2] + .04, 0), (xd - .04, BORD - .06, 0), (xg + .05, BORD - .06, 0)):
        poutre(t, (x, y, z), (x, y, zp - .04), .09, .09, "ChenePatine", (0, -1, 0), .010, .8, fente=False, use=.5, sale=.15)
    # Placard sous la volée : planches verticales jusqu'à deux mètres de dégagement, porte avec ses ferrures.
    fin = xd + (2.03 + .30 - zp) / PAS * GIRON2
    def cloison(y, n):
        x = xd - .0
        while x < fin - .02:
            w = min(t.h(.13, .19), fin - x)
            sous = lambda q: zp + (q - xd) / GIRON2 * PAS - .15
            if sous(x + w / 2) > .3:
                planche(t, (x + w / 2, y, .01), (x + w / 2, y, min(sous(x), 2.6)), w - .004, .024, "Chene", (0, n, 0), .6, .25, .004, .4, .16)
            x += w
    cloison(PALIER[2] + .022, -1), cloison(BORD - .045, 1)
    y = PALIER[2] + .03
    while y < BORD - .06:
        w = min(t.h(.13, .19), BORD - .05 - y)
        planche(t, (fin - .012, y + w / 2, .01), (fin - .012, y + w / 2, 2.10), w - .004, .024, "Chene", (1, 0, 0), .6, .25, .004, .4, .16)
        y += w
    for z in (.35, 1.65):
        planche(t, (fin + .012, PALIER[2] + .07, z), (fin + .012, BORD - .09, z), .10, .024, "ChenePatine", (1, 0, 0), .6, .3, .006, .5, .1)
        tube(t, [(fin + .027, BORD - .07, z), (fin + .027, BORD - .45, z)], 1, "Fer", plat=(.034, .006), haut=(1, 0, 0), use=.5, sale=.2)
        for d in (.12, .26, .4):
            clou(t, (fin + .030, BORD - .07 - d, z), (1, 0, 0), .008)
    tour(t, [(.012, 0), (.010, .02), (.020, .035), (.018, .05), (0, .055)], (fin + .01, PALIER[2] + .16, 1.05), "Laiton", 16, R=repere((1, 0, 0)).T)
    # Flanc de la première volée, le long du bureau.
    yy = y0 + .0
    while yy < PALIER[2]:
        w = min(t.h(.12, .17), PALIER[2] - yy)
        h = max(.1, (yy - y0) / GIRON1 * PAS + .06)
        planche(t, (xd - .035, yy + w / 2, .01), (xd - .035, yy + w / 2, h), w - .004, .022, "Chene", (1, 0, 0), .5, .25, .004, .4, .2)
        yy += w
    while yy < BORD:
        w = min(t.h(.12, .17), BORD - yy)
        yy += w
    # Collisions : deux rampes sous le nez des marches et un volume plein dessous.
    a1, a2 = atan2(PAS, GIRON1), atan2(PAS, GIRON2)
    l1, l2 = hypot(5 * PAS, 5 * GIRON1), hypot(9 * PAS, 9 * GIRON2)
    larg = xd - xg
    t.volume(((xg + xd) / 2, y0 - GIRON1 / 2 + 5 * GIRON1 / 2 - .25 * GIRON1 + .05 * sin(a1), 5 * PAS / 2 - .05 * cos(a1)), (larg, l1, .10), 0, 0, a1)
    t.volume(((xg + xd) / 2, (PALIER[2] + BORD) / 2, zp / 2), (larg, BORD - PALIER[2], zp))
    t.volume((xd - GIRON2 / 2 + 9 * GIRON2 / 2 + .05 * sin(a2), (PALIER[2] + BORD) / 2, zp + 9 * PAS / 2 - .05 * cos(a2)), (l2, BORD - PALIER[2], .10), 0, -a2, 0)
    for i in range(1, 4):
        t.volume(((xg + xd) / 2, y0 + (i + .5) * GIRON1, PAS * i / 2), (larg, GIRON1, PAS * i))
    for i in range(3):                                                                            # dessous du second jet, fermé jusqu'au placard
        x0_, x1_ = xd + (fin - xd) * i / 3, xd + (fin - xd) * (i + 1) / 3
        h = zp + (x0_ - xd) / GIRON2 * PAS - .05
        t.volume(((x0_ + x1_) / 2, (PALIER[2] + BORD) / 2, h / 2), (x1_ - x0_, BORD - PALIER[2], h))
    return t


def balustre(t, p, h, r=.021, matiere="ChenePatine"):
    k = h / .78
    pr = [(r * .95, 0), (r * .95, .07), (r * .6, .085), (r * 1.15, .10), (r * .62, .118), (r * .85, .16), (r * 1.25, .26), (r * .95, .37), (r * .6, .45), (r * 1.1, .468), (r * .6, .486), (r * .78, .60), (r * .55, .67), (r * .95, .69), (r * .95, .78)]
    tour(t, [(a, b * k) for a, b in pr], p, matiere, 12, use=np.repeat([.3, .5, .2, .8, .2, .3, .6, .4, .2, .8, .2, .3, .2, .5, .3], 12))


def poteau(t, x, y, z0, z1, l=.10):
    """Poteau de départ : fût chanfreiné, capuchon, bouton de sauge tourné et nervuré."""
    poutre(t, (x, y, z0), (x, y, z1), l, l, "ChenePatine", (0, -1, 0), .012, .6, fente=False, use=.6, sale=.06)
    bloc(t, (x, y, z1 + .012), (l + .035, l + .035, .03), "ChenePatine", None, .009, .002, .001, .04, .8)
    tour(t, [(.030, 0), (.022, .012), (.036, .030), (.046, .060), (.040, .095), (.022, .130), (.006, .155), (0, .16)], (x, y, z1 + .026), "ChenePatine", 20, use=.7)
    for k in range(5):
        a = k * TAU / 5
        q = [(x + cos(a) * r, y + sin(a) * r, z1 + .026 + h) for r, h in ((.030, .006), (.048, .035), (.053, .062), (.046, .095), (.026, .130))]
        tube(t, courbe(q, 3), np.interp(np.linspace(0, 1, 13), [0, .5, 1], [.5, 1, .4]), "ChenePatine", plat=(.022, .010), haut=(cos(a), sin(a), .2), use=.8)


def GardeCorps():
    t = Toile("GardeCorps", 43)
    xg, xd = -M + .012, -3.87
    zp = PAS * 5
    a, b, y = PALIER
    H = .92

    def travee(p, q, z_p=0, pas=.125):
        """Main courante moulurée, lisse basse et balustres entre deux points du nez des marches."""
        p, q = vec(p), vec(q)
        d = q - p
        long = hypot(d[0], d[1])
        cote = unit(np.cross(d, (0, 0, 1)))
        for dz, w, h_ in ((H, .062, .030), (H - .028, .040, .030)):
            poutre(t, p + vec(0, 0, dz), q + vec(0, 0, dz), w, h_, "ChenePatine", np.cross(cote, unit(d)), .011, .35, fente=False, use=.95 if dz == H else .4, sale=.82 if dz == H else 0.)     # la main l'a noirci et lustré
        poutre(t, p + vec(0, 0, .075), q + vec(0, 0, .075), .050, .040, "ChenePatine", np.cross(cote, unit(d)), .008, .4, fente=False, use=.4)
        n = max(1, int(round(long / pas)))
        for i in range(n):
            s = (i + .5) / n
            balustre(t, p + d * s + vec(0, 0, .088), H - .13)
        # Des boîtes debout, une par tronçon : une seule boîte penchée avançait son coin de 29 cm au-dessus du palier, et le héros n'y passait plus.
        k = max(1, int(np.ceil(abs(d[2]) / .25)))
        for i in range(k):
            b0, b1 = p + d * i / k, p + d * (i + 1) / k
            bas, haut = min(b0[2], b1[2]), max(b0[2], b1[2]) + H + .06
            t.volume(((b0[0] + b1[0]) / 2, (b0[1] + b1[1]) / 2, (bas + haut) / 2), (long / k, .07, haut - bas), atan2(d[1], d[0]))
    y0 = y - 4 * GIRON1
    poteau(t, xd - .045, y0 - .05, 0, 1.06), poteau(t, xd - .045, y + .05, zp - .2, zp + 1.06), poteau(t, a - .0, y + .05, ETAGE - .30, ETAGE + 1.02)
    travee((xd - .045, y0 - .0, PAS * .9), (xd - .045, y + .0, zp - PAS * .1))
    travee((xd + .01, y + .05, zp + PAS * .55), (a - .05, y + .05, ETAGE - PAS * .15))
    # Le poteau d'angle du palier monte jusqu'aux arbalétriers et porte le palier.
    haut = float(toit(b + .04)) - .40
    poutre(t, (b + .04, y + .05, ETAGE - .32), (b + .04, y + .05, haut), .12, .12, "Charpente", (0, -1, 0), .015, 1., use=.6)
    for z in (ETAGE - .12, haut - .12):
        for f in (-1, 1):
            cheville(t, (b + .04, y + .05 + f * .062, z), (0, f, 0), .012, .012)
    travee((a + .05, y + .05, ETAGE), (b - .02, y + .05, ETAGE)), travee((b + .04, y + .11, ETAGE), (b + .04, BORD - .02, ETAGE))
    poteau(t, b + .04, BORD + .03, ETAGE - .02, ETAGE + 1.02)
    for x0, x1 in ((b + .10, 1.45), (1.55, M - .06)):
        travee((x0, BORD + .03, ETAGE), (x1, BORD + .03, ETAGE))
    poteau(t, 1.50, BORD + .03, ETAGE - .02, ETAGE + 1.02), poteau(t, a + .0, BORD + .03, ETAGE - .02, ETAGE + 1.02)
    travee((-M + .06, BORD + .03, ETAGE), (a - .05, BORD + .03, ETAGE))
    return t


def Fumee():
    """Trois voiles croisés qui montent des mitres. La matière y fait défiler les volutes ; `use` = hauteur, pour le vent."""
    t = Toile("Fumee", 44)
    for k in range(3):
        a = k * pi / 3
        s = np.linspace(0, 1, 15)
        larg = .10 + .62 * s ** .8
        pts, uv = [], []
        for v, l in zip(s, larg):
            for u in np.linspace(-1, 1, 7):
                r = u * l
                pts.append((cos(a) * r + .9 * v ** 1.6, sin(a) * r + .18 * sin(3 * v) * v, 4.2 * v)), uv.append(((u + 1) / 2, v))
        pts, uv = np.array(pts), np.array(uv)
        i, j = np.meshgrid(np.arange(14), np.arange(6), indexing="ij")
        i, j = i.ravel(), j.ravel()
        f = np.stack([i * 7 + j, i * 7 + j + 1, (i + 1) * 7 + j + 1, (i + 1) * 7 + j], 1)
        t.pose(pts, f, uv[f], "Fumee", uv[:, 1], np.abs(uv[:, 0] * 2 - 1), k / 3)
    return t


def Ponton():
    """Terrasse de bois devant la maison : lames usées, cloutées, un peu soulevées, avec leurs cernes d'eau. Dessus à la hauteur du quai."""
    t = Toile("Ponton", 45)
    y, larg = -.60 + .215, .215                                               # la première lame passe sous la pierre du soubassement
    while y > -9.2:
        x = -8.4 + t.h(-1.6, 0)
        while x < 8.4:
            l = t.h(2.4, 4.2)
            dz = t.h(-.004, .004)
            planche(t, (x, y, SOL - .022 + dz), (x + l - .008, y + t.h(-.002, .002), SOL - .022 + dz + t.h(-.003, .003)), larg - .010, .045, "Ponton", (0, 0, 1), 1.1, .30, .006, .55, .18)
            for u in (.07, l * .5, l - .08):
                for v in (-.06, .06):
                    clou(t, (x + u, y + v, SOL + dz), (0, 0, 1), .0085)
            x += l
        y -= larg
    for y in np.arange(-.9, -9.2, -1.6):
        poutre(t, (-8.6, y, SOL - .13), (8.6, y, SOL - .13), .16, .16, "Charpente", (0, 0, 1), .012, .6, pas=.9, fente=False)
    t.volume((0, -4.9, SOL - .05), (17.2, 8.9, .10))
    return t


PIECES = {n: f for n, f in globals().items() if callable(f) and n[:1].isupper() and n not in ("Mur", "Toile")}
