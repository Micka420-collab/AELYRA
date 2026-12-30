"""Lettres en relief : le contour des polices du projet (licence OFL) devient un maillage.

Rien n'est dessiné en image : une inscription reste nette à dix centimètres, et chaque donjon écrit son nom sans texture de plus.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
POLICES = RACINE / "tools/orea_01/interface/polices"
TITRE, TEXTE, ITALIQUE, GRAS = "Cinzel-SemiBold.ttf", "Alegreya-Medium.ttf", "Alegreya-Italic.ttf", "Alegreya-Bold.ttf"


@lru_cache
def _police(nom):
    from fontTools.ttLib import TTFont
    p = TTFont(POLICES / nom, lazy=True)
    return p, p.getGlyphSet(), p.getBestCmap(), p["head"].unitsPerEm, p["OS/2"].sCapHeight or p["head"].unitsPerEm * 0.7


@lru_cache(maxsize=4096)
def _decoupe(nom, caractere, pas):
    return triangule(glyphe(nom, caractere, pas)[0])


@lru_cache(maxsize=4096)
def glyphe(nom, caractere, pas):
    """Contours d'un caractère, en hauteurs de capitale, et sa chasse. `pas` : segments par courbe."""
    from fontTools.pens.basePen import decomposeQuadraticSegment
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    _, jeu, table, _, cap = _police(nom)
    if ord(caractere) not in table:
        raise ValueError(f"« {caractere} » manque dans {nom}")
    g = jeu[table[ord(caractere)]]
    plume = DecomposingRecordingPen(jeu)
    g.draw(plume)
    anneaux, a = [], []
    for geste, pts in plume.value:
        if geste == "moveTo":
            a = [pts[0]]
        elif geste == "lineTo":
            a.append(pts[0])
        elif geste == "qCurveTo":
            for c, b in decomposeQuadraticSegment(pts):
                p0 = np.array(a[-1], float)
                for t in np.arange(1, pas + 1) / pas:
                    a.append(tuple((1 - t) ** 2 * p0 + 2 * t * (1 - t) * np.array(c) + t * t * np.array(b)))
        elif geste == "curveTo":
            p0, p1, p2, p3 = (np.array(x, float) for x in (a[-1], *pts))
            for t in np.arange(1, pas + 1) / pas:
                a.append(tuple((1 - t) ** 3 * p0 + 3 * t * (1 - t) ** 2 * p1 + 3 * t * t * (1 - t) * p2 + t ** 3 * p3))
        elif geste in ("closePath", "endPath"):
            q = np.array(a, float) / cap
            q = q[np.linalg.norm(q - np.roll(q, 1, 0), axis=1) > 1e-5]
            if len(q) >= 3:
                anneaux.append(q)
    return anneaux, g.width / cap


def aire(p):
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum())


def _tours(q, anneaux):
    """Nombre de tours des contours autour du point q : zéro veut dire dehors, comme dans la règle des polices."""
    n = 0
    for p in anneaux:
        a, b = p, np.roll(p, -1, 0)
        cote = (b[:, 0] - a[:, 0]) * (q[1] - a[:, 1]) - (q[0] - a[:, 0]) * (b[:, 1] - a[:, 1])
        n += int(((a[:, 1] <= q[1]) & (b[:, 1] > q[1]) & (cote > 0)).sum()) - int(((a[:, 1] > q[1]) & (b[:, 1] <= q[1]) & (cote < 0)).sum())
    return n


def forme(anneaux):
    """Réunit des contours qui peuvent se chevaucher, trous compris, en une seule surface propre."""
    import shapely
    from shapely.geometry import LinearRing
    traits = shapely.union_all([LinearRing(a) for a in anneaux], grid_size=1e-6)
    faces = [f for f in shapely.get_parts(shapely.polygonize([traits])) if f.area > 1e-10]
    pleines = [f for f in faces if _tours(np.array(f.representative_point().coords[0]), anneaux)]
    return shapely.union_all(pleines, grid_size=1e-6)


def triangule(anneaux):
    """Sommets, triangles tournés vers le haut, et contours orientés (dehors dans le sens direct, trous dans l'autre)."""
    import shapely
    from shapely.geometry.polygon import orient
    g = forme(anneaux)
    P = []
    for p in shapely.get_parts(g):
        p = orient(p, 1.0)
        P += [np.array(r.coords)[:-1] for r in (p.exterior, *p.interiors)]
    V = np.concatenate(P)
    rang = {tuple(np.round(v, 6)): i for i, v in enumerate(V)}
    T = []
    for t in shapely.get_parts(shapely.constrained_delaunay_triangles(g)):
        i = [rang[tuple(np.round(v, 6))] for v in np.array(t.exterior.coords)[:3]]
        a, b, c = V[i]
        T.append(i if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0 else i[::-1])
    return V, np.array(T, int).reshape(-1, 3), P


def quadrille(anneaux, pas):
    """La même forme, coupée par une grille de côté `pas` : posée sur une toile, elle en suit les plis. Rend sommets et triangles tournés vers le haut."""
    import shapely
    g = forme(anneaux)
    x0, y0, x1, y1 = g.bounds
    X, Y = (a.ravel() for a in np.meshgrid(np.arange(x0, x1, pas), np.arange(y0, y1, pas)))
    q = [np.array(t.exterior.coords)[:3] for m in shapely.intersection(g, shapely.box(X, Y, X + pas, Y + pas)) for f in shapely.get_parts(m) if f.geom_type == "Polygon" and f.area > 1e-9 for t in shapely.get_parts(shapely.constrained_delaunay_triangles(f))]
    V, i = np.unique(np.round(np.concatenate(q), 6), axis=0, return_inverse=True)
    T = i.reshape(-1, 3)
    a, b, c = (V[T[:, k]] for k in range(3))
    sens = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    T[sens < 0] = T[sens < 0][:, ::-1]
    return V, T[np.abs(sens) > 1e-10]


def largeur(phrase, police=TITRE, haut=0.3, espace=0.0):
    return haut * sum(glyphe(police, c, 1)[1] + espace for c in phrase) - haut * espace if phrase else 0.0


def releve(m, anneaux, carte, epais, matiere, c, tuile=1.0, fond=-0.01, d=0, fait=None):
    """Une forme plate à contours quelconques, sortie de la surface de `epais`. La face est légèrement bombée par ses normales.
    `fait` : une découpe déjà calculée. `fond` None : la face seule, à plat."""
    from .formes import _normale_carte, accorde
    V, T, P = fait or triangule(anneaux)
    k = len(V)
    haut = carte(np.column_stack([V, np.full(k, epais)]))
    nz = _normale_carte(carte, V, epais)
    dehors, i = np.zeros((k, 2)), 0
    for a in P:
        e = np.roll(a, -1, 0) - np.roll(a, 1, 0)
        e = np.column_stack([e[:, 1], -e[:, 0]])
        dehors[i:i + len(a)] = e / np.linalg.norm(e, axis=1, keepdims=True).clip(1e-12)
        i += len(a)
    pas = 1e-3
    ho = carte(np.column_stack([V + dehors * pas, np.full(k, epais)])) - haut
    ho /= np.linalg.norm(ho, axis=1, keepdims=True).clip(1e-12)
    n = nz + 0.42 * ho
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    m.ajoute(haut, accorde(haut, T, nz), V / tuile, matiere, n=n, c=np.tile(c, (k, 1)))
    if d < 3 and fond is not None and epais - fond > 1e-4:                      # les flancs
        bas = carte(np.column_stack([V, np.full(k, fond)]))
        t, i = [], 0
        for a in P:
            j = np.arange(len(a)) + i
            s = np.roll(j, -1)
            t += [x for u, w in zip(j, s) for x in ((u, w, k + w), (u, k + w, k + u))]
            i += len(a)
        p = np.concatenate([haut, bas])
        nn = np.concatenate([ho, ho])
        m.ajoute(p, accorde(p, t, nn), np.concatenate([V, V + (0, 0.05)]) / tuile, matiere, n=nn, c=np.tile(np.asarray(c, float) * (1, 1, 0.6, 0.55), (2 * k, 1)))
    return m


def texte(m, phrase, carte, haut=0.3, police=TITRE, epais=0.02, matiere="Seve", c=(0.5, 0.0, 0.7, 1.0), d=0, espace=0.04, x=0.0, y=0.0, cale=0.5):
    """Écrit une ligne. `carte` : (le long, vers le haut, vers dehors) en mètres. `cale` : 0 à gauche, 0,5 centrée, 1 à droite. La hauteur est celle des capitales."""
    if d >= 3:
        return m
    pas = (3 if haut > 0.2 else 2, 2 if haut > 0.2 else 1, 1)[d]    # une petite lettre se contente de courbes plus simples
    x = x - cale * largeur(phrase, police, haut, espace)
    for ch in phrase:
        an, chasse = glyphe(police, ch, pas)
        if an:
            V, T, P = _decoupe(police, ch, pas)
            releve(m, None, carte, epais, matiere, c, d=d, fait=(V * haut + (x, y), T, [a * haut + (x, y) for a in P]))
        x += haut * (chasse + espace)
    return m
