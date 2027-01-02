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

@lru_cache(maxsize=None)
def _surface(nom, caractere, pas):
    """La lettre comme une surface plane, capitale de hauteur 1, et sa chasse."""
    anneaux, chasse = glyphe(nom, caractere, pas)
    return (forme(anneaux) if anneaux else None), chasse


def surface(phrase, haut=0.1, police=TITRE, espace=0.04, x=0.0, y=0.0, cale=0.5, pas=2):
    """Une ligne entière comme une seule surface, pour la tailler dans une pierre. Mêmes mesures que `texte`."""
    import shapely
    from shapely import affinity
    x = x - cale * largeur(phrase, police, haut, espace)
    g = []
    for ch in phrase:
        s, chasse = _surface(police, ch, pas)
        if s is not None:
            g.append(affinity.affine_transform(s, (haut, 0, 0, haut, x, y)))
        x += haut * (chasse + espace)
    return shapely.union_all(g, grid_size=1e-6)


def _facettes(g, pas=None):
    """Triangles d'une surface trouée, tournés vers le haut. `pas` : coupée d'abord par une grille, pour suivre une pierre courbe ou ondulée."""
    import shapely
    if pas:
        x0, y0, x1, y1 = g.bounds
        X, Y = (a.ravel() for a in np.meshgrid(np.arange(x0, x1, pas), np.arange(y0, y1, pas)))
        shapely.prepare(g)
        g = shapely.intersection(g, shapely.box(X, Y, X + pas, Y + pas))
    f = [p for p in shapely.get_parts(shapely.get_parts(np.atleast_1d(g))) if p.geom_type == "Polygon" and p.area > 1e-10]
    t = shapely.get_parts(shapely.constrained_delaunay_triangles(np.array(f, object)))
    q = shapely.get_coordinates(t).reshape(len(t), 4, 2)[:, :3]
    V, i = np.unique(np.round(q.reshape(-1, 2), 6), axis=0, return_inverse=True)
    T = i.reshape(-1, 3)
    a, b, c = (V[T[:, k]] for k in range(3))
    sens = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    T[sens < 0] = T[sens < 0][:, ::-1]
    return V, T[np.abs(sens) > 1e-11]


def grave(m, contour, creux, carte, prof, matiere, c=(0.5, 0.05, 0.1, 0), pas=0.06, biseau=0.0, fond=-0.05, relief=None, tuile=None, d=0, dec=(0.0, 0.0), tourne=0.0):
    """Une pierre dressée où l'on a taillé des lettres : la face percée, son arête cassée, ses côtés, et pour chaque lettre ses flancs et son fond.

    `contour` : le bord de la pierre ; `creux` : liste de (surface, matière du fond, couleur du fond), et sa profondeur à elle si elle diffère de `prof` ; `relief(q)` : ondulation de la face, en mètres ;
    `c` : une couleur, ou une fonction de la position. Au-delà du premier niveau de détail, la pierre reste pleine et les lettres sont posées à fleur."""
    import shapely
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient
    from .formes import TUILE_M, _normale_carte, _unite, accorde
    tuile = tuile or TUILE_M.get(matiere, 1.0)
    bord = orient(contour if hasattr(contour, "exterior") else Polygon(contour), 1.0)
    relief = relief or (lambda q: np.zeros(len(q)))
    teinte = c if callable(c) else (lambda q: np.tile(c, (len(q), 1)))
    fil = np.array([[np.cos(tourne), np.sin(tourne)], [-np.sin(tourne), np.cos(tourne)]])      # le fil du bois ou le lit de la pierre

    def pose_(V, T, h, mat, co, t_=tuile):
        """Une nappe de la face : ses normales suivent la pierre et son ondulation."""
        e = 2e-3
        P, X, Y = (carte(np.column_stack([q, z])) for q, z in ((V, h(V)), (V + (e, 0), h(V + (e, 0))), (V + (0, e), h(V + (0, e)))))
        n = np.cross(X - P, Y - P)
        n /= np.linalg.norm(n, axis=1, keepdims=True).clip(1e-15)
        nz = _normale_carte(carte, V, 0.0)
        n = np.where((n * nz).sum(1, keepdims=True) < 0, -n, n)
        m.ajoute(P, accorde(P, T, nz), V @ fil / t_ + dec, mat, n=n, c=co)

    if d >= 1:                                              # de loin : une face pleine, les lettres posées un souffle devant
        V, T = _facettes(bord, None if d > 1 else 4 * pas)
        pose_(V, T, relief, matiere, teinte(V))
        plat = V[T].mean(1)                                 # la face ne suit l'ondulation qu'à ses sommets : les lettres passent au-dessus du plus grand écart
        souffle = 0.0010 + np.abs(relief(plat) - relief(V)[T].mean(1)).max()
        for s, mat, co, *_ in creux if d < 3 else ():
            if s.is_empty:
                continue
            V, T = _facettes(s.simplify((0.0, 0.0006, 0.002, 0)[d]), None)
            pose_(V, T, lambda q: relief(q) + souffle, mat, np.tile(co, (len(V), 1)), TUILE_M.get(mat, 1.0))
    else:
        lettres = shapely.union_all([x[0] for x in creux], grid_size=1e-6)
        dedans = bord.buffer(-biseau, join_style="mitre") if biseau else bord
        V, T = _facettes(dedans.difference(lettres), pas)
        pose_(V, T, relief, matiere, teinte(V))
        if biseau:                                          # l'arête cassée
            V, T = _facettes(bord.difference(dedans))
            au_bord = shapely.distance(shapely.points(V), bord.exterior) < 1e-5
            z = np.where(au_bord, -0.75 * biseau, relief(V))
            P, nz = carte(np.column_stack([V, z])), _normale_carte(carte, V, 0.0)
            co = np.array(teinte(V), float)
            co[:, 2] = np.maximum(co[:, 2], 0.55)
            q = shapely.get_coordinates(shapely.line_interpolate_point(bord.exterior, shapely.line_locate_point(bord.exterior, shapely.points(V))))
            g = V - shapely.get_coordinates(shapely.centroid(bord))
            dehors = np.where(au_bord[:, None], g, q - V)
            o = carte(np.column_stack([V + 1e-3 * dehors / np.linalg.norm(dehors, axis=1, keepdims=True).clip(1e-9), z])) - P
            o /= np.linalg.norm(o, axis=1, keepdims=True).clip(1e-12)
            m.ajoute(P, accorde(P, T, nz), V @ fil / tuile + dec, matiere, n=_unite(nz + 0.75 * o), c=co)
        for s, mat, co, *bas in creux:
            if s.is_empty:
                continue
            bas = -(bas[0] if bas else prof)
            V, T = _facettes(s)
            pose_(V, T, lambda q, b=bas: np.full(len(q), b), mat, np.tile(co, (len(V), 1)), TUILE_M.get(mat, 1.0))
            for p in shapely.get_parts(s):                  # les flancs : l'outil a laissé le haut clair, la poussière a fait le bas sombre
                p = orient(p, 1.0)
                for a in (p.exterior, *p.interiors):
                    q = np.array(a.coords)[:-1]
                    _flancs(m, q, carte, relief(q), bas, matiere, teinte(q), tuile, dec, 1)
    a = np.array(bord.exterior.coords)[:-1]
    if d < 3 and fond is not None:
        _flancs(m, a, carte, np.full(len(a), -0.75 * biseau if d == 0 else 0.0) + (0 if biseau and d == 0 else relief(a)), fond, matiere, teinte(a), tuile, dec, -1)
    return m


def _flancs(m, a, carte, haut, bas, matiere, c, tuile, dec, sens):
    """La paroi d'un contour orienté, arête vive : vers le dedans de la surface (1) ou vers le dehors (-1)."""
    from .formes import _unite, accorde
    k = len(a)
    b, j = np.roll(a, -1, 0), (np.arange(k) + 1) % k
    e = b - a
    n2 = sens * np.column_stack([-e[:, 1], e[:, 0]]) / np.linalg.norm(e, axis=1, keepdims=True).clip(1e-12)
    bas = np.full(k, bas)
    P = np.concatenate([carte(np.column_stack([q, z])) for q, z in ((a, haut), (b, haut[j]), (b, bas), (a, bas))])
    n = carte(np.column_stack([a + 1e-3 * n2, haut])) - carte(np.column_stack([a, haut]))
    n = np.tile(_unite(n), (4, 1))
    i = np.arange(k)
    T = np.concatenate([np.stack([i, i + k, i + 2 * k], 1), np.stack([i, i + 2 * k, i + 3 * k], 1)])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(e, axis=1))])
    U = np.concatenate([np.column_stack([x, y]) for x, y in ((s[:-1], haut), (s[1:], haut[j]), (s[1:], bas), (s[:-1], bas))])
    co = np.concatenate([c, c[j], c[j], c]).astype(float)
    co[:2 * k, 2] = np.maximum(co[:2 * k, 2], 0.45)
    co[2 * k:, 1] = np.maximum(co[2 * k:, 1], 0.85)
    m.ajoute(P, accorde(P, T, n), U / tuile + dec, matiere, n=n, c=co)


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
