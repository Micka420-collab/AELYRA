# SPDX-License-Identifier: GPL-3.0-or-later
"""Les outils de l'artiste des rues : os, cordes, tas de marchandises, chiffres de laiton, patine et ombre cuite.

Ils complètent `forge` et `kit` sans les doubler. Tout ce qui se répète (fruits, pièces, clés, lettres, écailles) passe
par `semer`, qui recopie un petit gabarit en un seul lot numpy ; tout ce qui sort d'un atelier passe par `finir`, qui
pose la salissure du sol et l'ombre dans les creux.
"""
from __future__ import annotations

import bpy  # noqa: F401  (mathutils, dont `Forge.prisme` a besoin, n'existe qu'une fois bpy chargé)

from contextlib import contextmanager
import math

import numpy as np

from ..commun import kit
from ..commun.forge import Forge, lineaire, lisser, rotation, unitaire
from ..commun.matieres import MATIERES

S = kit.OSTRELLE
TAU = 2 * math.pi

# L'os des rues est le calcaire lisse teinté : la matière `corne` est cadrée pour un Titan (24 m par répétition) et ne
# peut pas s'éclaircir, la teinte ne sachant que multiplier. Une seule matière porte ainsi l'os et la pierre bleue.
OS, IVOIRE, IVOIRE_VIEUX = "calcaire_lisse", "#FFF3DC", "#D9C6A2"
BLEUE, BLEUE_CLAIRE = "#8EA3BC", "#B9C7D6"
INDIGO, CREME = S.toiles
BOIS, BOIS_USE = S.bois[0], S.bois[2]

SOL = np.eye(3)                                                    # un dessin posé à plat : (x, y) du dessin = (x, y) du monde
FACE = kit.FACADE                                                  # un dessin posé sur un mur, qui regarde -y
DOS = np.array([[-1.0, 0, 0], [0, 0, 1.0], [0, 1.0, 0]])           # le même, qui regarde +y


# ------------------------------------------------------------------------------------------------ retouches
@contextmanager
def fin(f: Forge, k: float):
    """Tout ce qui est posé dedans porte une texture `k` fois plus serrée ; les atlas, cotés en cases, ne bougent pas."""
    n = len(f.lots)
    yield f
    for i in range(n, len(f.lots)):
        p, nn, uv, c, m = f.lots[i]
        if f.noms[m] not in ("enseignes", "feuillage"):
            f.lots[i] = (p, nn, uv * k, c, m)


@contextmanager
def debout(f: Forge):
    """Le fil du bois file le long de l'axe : échange les deux directions de la texture (douelles, poteaux tournés)."""
    n = len(f.lots)
    yield f
    for i in range(n, len(f.lots)):
        p, nn, uv, c, m = f.lots[i]
        if f.noms[m] not in ("enseignes", "feuillage"):
            f.lots[i] = (p, nn, uv[..., ::-1].copy(), c, m)


@contextmanager
def nuance(f: Forge, fonction):
    """Reteinte tout ce qui est posé dedans : fonction(P[n,3]) rend un facteur RVB, ou (facteur, mousse ajoutée)."""
    n = len(f.lots)
    yield f
    for i in range(n, len(f.lots)):
        p, nn, uv, c, m = f.lots[i]
        r = fonction(p.reshape(-1, 3))
        k, mousse = r if isinstance(r, tuple) else (r, None)
        c = c.copy()
        k = np.asarray(k, float)
        c[..., :3] = np.clip(c[..., :3] * (k.reshape(c.shape[:2] + (-1,)) if k.ndim else k), 0, 1)
        if mousse is not None:
            c[..., 3] = np.clip(c[..., 3] + np.asarray(mousse, float).reshape(c.shape[:2]), 0, 1)
        f.lots[i] = (p, nn, uv, c, m)


def semer(f: Forge, gabarit: Forge, positions, tours=None, echelles=1.0, teintes=None, bases=None, blanc_seul=False):
    """Recopie `gabarit` à chaque position. `tours` : degrés autour de z ; `bases` : rotations (n, 3, 3) ; `teintes` : une
    couleur linéaire par copie, qui multiplie celle du gabarit ; avec `blanc_seul`, les parties déjà teintes (feuilles,
    pédoncules) gardent la leur."""
    q = np.asarray(positions, float).reshape(-1, 3)
    n = len(q)
    if not n or not gabarit.lots:
        return f
    if bases is None:
        a = np.radians(np.broadcast_to(0.0 if tours is None else tours, n))
        c, s, o, u = np.cos(a), np.sin(a), np.zeros(n), np.ones(n)
        bases = np.stack([np.stack([c, -s, o], 1), np.stack([s, c, o], 1), np.stack([o, o, u], 1)], 1)
    bases = np.broadcast_to(np.asarray(bases, float), (n, 3, 3))
    e = np.broadcast_to(np.asarray(echelles, float).reshape((n, -1) if np.ndim(echelles) else (1, 1)), (n, 3))
    t = np.ones((n, 3)) if teintes is None else np.broadcast_to(np.asarray(teintes, float), (n, 3))
    ici = f._mat
    for p, nn, uv, col, m in gabarit.lots:
        k, c = p.shape[:2]
        P = np.einsum("nij,kcnj->nkci", bases, p[:, :, None] * e) + q[:, None, None]
        N = unitaire(np.einsum("nij,kcnj->nkci", bases, nn[:, :, None] / e))
        T = np.broadcast_to(col[None, ..., :3], (n, k, c, 3)) if blanc_seul and col[..., :3].min() < 0.95 else col[None, ..., :3] * t[:, None, None]
        T = T.reshape(n * k, c, 3)
        garde = f._teinte, f._ombre
        f.matiere(gabarit.noms[m])
        f._ombre = 1.0
        f.poser(P.reshape(-1, c, 3), N.reshape(-1, c, 3), np.broadcast_to(uv, (n,) + uv.shape).reshape(-1, c, 2), teinte=T, uv_brut=True)
        f.__dict__.setdefault("semis", {})[len(f.lots) - 1] = n                  # `cuire` ombre chaque copie d'un bloc
        f._teinte, f._ombre = garde
    f._mat = ici
    return f


def teinter(f: Forge, couleurs, n, jeu=0.10):
    """`n` couleurs linéaires tirées dans une liste, chacune un peu plus claire ou plus sombre."""
    c = np.array([lineaire(x) for x in couleurs])
    return np.clip(c[f.alea.integers(0, len(c), n)] * f.alea.uniform(1 - jeu, 1 + jeu, (n, 1)), 0, 1)


# ------------------------------------------------------------------------------------------------ formes
def os_(f: Forge, points, rayons, n=10, lisse=20, plat=0.78, anneaux=0.03, pas=0.16, teinte=IVOIRE, haut=(0, 0, 1), bouts=True):
    """Un os : section un peu plate, renflements de croissance irréguliers, teinte qui vieillit vers les bouts."""
    p = np.asarray(points, float)
    m = max(3, int(lisse / (1 + f.detail)))
    q = lisser(p, m)
    s0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    r = np.interp(s / s[-1], s0 / s0[-1], np.broadcast_to(np.asarray(rayons, float), len(p)))
    if anneaux and f.detail == 0:
        r = r * (1 + anneaux * np.sin(s / pas * TAU) + 0.6 * anneaux * np.sin(s / pas * 2.63 + 1.0))
    f.matiere(OS, teinte)
    f.tube(q, np.stack([r, r * plat], 1), n if f.detail == 0 else max(4, n - 2), haut=haut, bouts=bouts)
    return q


def corde(f: Forge, a, b, fleche=0.2, r=0.012, pas=8, matiere="corde", teinte=None, n=4):
    """Une corde qui pend entre deux points. Rend la courbe."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    k = max(2, int(pas / (1 + f.detail)))
    t = np.linspace(0, 1, k + 1)
    q = a + (b - a) * t[:, None]
    q[:, 2] -= fleche * 4 * t * (1 - t)
    if f.detail < 3:
        f.matiere(matiere, teinte)
        f.tube(q, r, n if f.detail == 0 else 3, bouts=False)
    return q


def collier(f: Forge, p, r, h=0.05, vers=(0, 0, 1), n=10, matiere="laiton", teinte=None, jonc=0.012, plein=False):
    """Un collier de laiton autour d'un mât ou d'un os, avec ses deux joncs. `r` : rayon, ou (rx, ry). `plein` : fermé dessus et
    dessous, quand ce qu'il serre ne le remplit pas."""
    z = unitaire(vers)
    x = unitaire(np.cross((0, 1, 0) if abs(z[1]) < 0.9 else (1, 0, 0), z))
    rx, ry = (r, r) if np.ndim(r) == 0 else r
    f.matiere(matiere, teinte)
    b = np.stack([x, np.cross(z, x), z], 1) @ np.diag((1.0, ry / rx, 1.0))
    prof = [(rx, -h / 2), (rx + jonc, -h / 2 + jonc * 0.6), (rx + jonc * 0.5, -h / 2 + jonc * 1.6), (rx + jonc * 0.5, h / 2 - jonc * 1.6), (rx + jonc, h / 2 - jonc * 0.6), (rx, h / 2)]
    if plein and f.detail == 0:
        prof = [(rx * 0.55, -h / 2), *prof, (rx * 0.55, h / 2)]
    f.tour(prof if f.detail == 0 else [prof[0], (rx + jonc, -h / 4), (rx + jonc, h / 4), prof[-1]], n, p, base=b)


def rouet(f: Forge, centre, r, dents=16, epaisseur=0.03, rayons=5, base=FACE, matiere="laiton", teinte=None, moyeu=0.24, jante=0.72, plat=False):
    """Une roue dentée ajourée. Elle regarde -y par défaut, `centre` sur sa face arrière. `plat` : posée contre un fond, sans dessous."""
    if f.detail >= 3:
        return
    f.matiere(matiere, teinte)
    if f.detail == 2:
        f.prisme([(r * math.cos(a), r * math.sin(a)) for a in np.arange(8) / 8 * TAU], 0, epaisseur, base=base, centre=centre, sans=("bas",))
        return
    if f.detail == 1:
        dents = max(6, dents // 2)
    pts = []
    for k in range(dents):
        a = TAU * k / dents
        w = TAU / dents
        pts += [(r * 0.90 * math.cos(a - w * 0.30), r * 0.90 * math.sin(a - w * 0.30)), (r * math.cos(a - w * 0.16), r * math.sin(a - w * 0.16)),
                (r * math.cos(a + w * 0.16), r * math.sin(a + w * 0.16)), (r * 0.90 * math.cos(a + w * 0.30), r * 0.90 * math.sin(a + w * 0.30))]
    trous = []
    for k in range(rayons if f.detail == 0 else 0):
        a0, a1 = TAU * (k + 0.13) / rayons, TAU * (k + 0.87) / rayons
        t = np.linspace(a0, a1, 5)
        e = 0.10 * TAU / rayons
        trous.append([(r * jante * math.cos(a), r * jante * math.sin(a)) for a in t] +
                     [(r * moyeu * 1.25 * math.cos(a), r * moyeu * 1.25 * math.sin(a)) for a in (a1 - e, a0 + e)])
    f.prisme(pts, 0, epaisseur, 0, trous=trous, base=base, centre=centre, seuil=20, sans=("bas",) if plat else ())
    if f.detail == 0:
        f.tour([(r * moyeu * 0.8, 0), (r * moyeu * 0.8, epaisseur * 1.6), (r * moyeu * 0.3, epaisseur * 2.1), (0, epaisseur * 2.1)], 7 if plat else 10, centre, base=base)


# Les chiffres d'Ostrelle : des traits de laiton, à la main, dans un carré de 0 à 1 (largeur 0,6). Chaque trait est une ligne brisée.
def _rond(cx, cy, rx, ry, a0, a1, n):
    return [(cx + rx * math.cos(math.radians(a)), cy + ry * math.sin(math.radians(a))) for a in np.linspace(a0, a1, n)]


TRAITS = {
    "0": [_rond(0.30, 0.50, 0.26, 0.46, 90, 450, 13)],
    "1": [[(0.10, 0.76), (0.33, 0.96), (0.33, 0.04)], [(0.12, 0.04), (0.54, 0.04)]],
    "2": [_rond(0.30, 0.70, 0.25, 0.26, 165, -35, 8) + [(0.05, 0.04), (0.57, 0.04)]],
    "3": [_rond(0.28, 0.73, 0.23, 0.23, 150, -75, 7) + _rond(0.28, 0.28, 0.27, 0.25, 80, -150, 8)],
    "4": [[(0.42, 0.04), (0.42, 0.96), (0.04, 0.30), (0.58, 0.30)]],
    "5": [[(0.52, 0.96), (0.14, 0.96), (0.11, 0.56)] + _rond(0.29, 0.32, 0.27, 0.28, 120, -145, 9)],
    "6": [[(0.48, 0.94), (0.22, 0.70), (0.06, 0.40)] + _rond(0.30, 0.29, 0.25, 0.25, 160, -170, 11)],
    "7": [[(0.05, 0.96), (0.56, 0.96), (0.22, 0.04)]],
    "8": [_rond(0.30, 0.74, 0.20, 0.21, -90, 270, 11), _rond(0.30, 0.28, 0.26, 0.25, 90, 450, 11)],
    "9": [[(0.12, 0.06), (0.38, 0.30), (0.54, 0.60)] + _rond(0.30, 0.71, 0.25, 0.25, -20, 310, 11)],
    "I": [[(0.15, 0.0), (0.15, 1.0)]], "V": [[(0.02, 1.0), (0.28, 0.0), (0.54, 1.0)]], "X": [[(0.02, 1.0), (0.54, 0.0)], [(0.02, 0.0), (0.54, 1.0)]],
    "-": [[(0.10, 0.50), (0.50, 0.50)]], ".": [[(0.10, 0.02), (0.18, 0.10)]], " ": [],
}
LARGEURS = {"I": 0.30, ".": 0.28, " ": 0.35, "V": 0.56, "X": 0.56}


def ruban(f: Forge, ligne, largeur, base=SOL, centre=(0, 0, 0), z=0.0, ferme=False):
    """Un trait plat le long d'une ligne brisée du dessin, onglets compris : 2 triangles par segment."""
    p = np.asarray(ligne, float)
    if ferme:
        p = np.vstack([p, p[:1]])
    d = unitaire(np.diff(p, axis=0))
    n = np.stack([-d[:, 1], d[:, 0]], 1)
    na, nb = np.vstack([n[-1:] if ferme else n[:1], n]), np.vstack([n, n[:1] if ferme else n[-1:]])
    m = na + nb
    m = m / np.maximum(0.5, np.sum(m * na, 1))[:, None]             # onglet : la largeur reste la même dans les coudes
    g, r = p + m * largeur / 2, p - m * largeur / 2
    q = np.stack([r[:-1], r[1:], g[1:], g[:-1]], 1)
    q = np.concatenate([q, np.full(q.shape[:2] + (1,), z)], 2)
    b = np.asarray(base, float)
    f.poser(q @ b.T + np.asarray(centre, float), np.broadcast_to(b[:, 2], q.shape), q[..., :2])
    return f


def chiffres(f: Forge, texte, centre=(0, 0, 0), h=0.2, base=SOL, graisse=0.12, chasse=0.14, z=0.0, matiere=None, teinte=None):
    """Écrit un nombre, centré, en traits plats. `h` : hauteur. Rend sa largeur."""
    if matiere:
        f.matiere(matiere, teinte)
    larg = [LARGEURS.get(c, 0.60) for c in texte]
    total = sum(larg) + chasse * (len(texte) - 1)
    x = -total / 2
    for c, l in zip(texte, larg):
        for t in TRAITS[c]:
            q = (np.asarray(t, float) + (x, -0.5)) * h
            ferme = len(q) > 3 and np.allclose(q[0], q[-1])
            ruban(f, q[:-1] if ferme else q, graisse * h, base, centre, z, ferme)
        x += l + chasse
    return total * h


def ardoise(f: Forge, p, prix="3", l=0.20, h=0.15, tour=0.0, incline=14.0, pied=True):
    """Une petite ardoise à prix, écrite à la craie. `p` : le milieu de son pied ; elle regarde -y."""
    if f.detail >= 2:
        return
    b = rotation("x", math.radians(-incline))
    with f.repere(p, tour):
        f.matiere("bois_sombre", "#C9A88E")
        f.boite((0, 0.012, h / 2 + 0.01), (l + 0.03, 0.016, h + 0.03), 0, base=b, sans=("-z",) if f.detail == 0 else ("+y", "-z"))
        f.matiere("bois_sombre", "#3B3A40")
        c = b @ np.array([0, -0.0005, 0]) + (0, 0.0, h / 2 + 0.01)
        f.polygone([b @ np.array(q) + c for q in ((-l / 2, 0, -h / 2), (l / 2, 0, -h / 2), (l / 2, 0, h / 2), (-l / 2, 0, h / 2))])
        if f.detail == 0:
            chiffres(f, prix, c + b @ np.array([0, -0.002, 0]), h * 0.62, b @ FACE, 0.13, matiere="toile", teinte="#FFFDF4")


def gabarit(construire, detail=0, graine=5) -> Forge:
    """Un petit modèle à recopier avec `semer`."""
    g = Forge("gabarit", detail, graine)
    construire(g)
    return g


# ------------------------------------------------------------------------------------------------ patine et ombre
_DIRS = None


def _directions(n=20):
    """Directions d'un demi-globe, plus serrées près de la normale : toujours les mêmes, donc rien d'aléatoire."""
    global _DIRS
    if _DIRS is None or len(_DIRS) != n:
        k = np.arange(n) + 0.5
        r, a = np.sqrt(k / n), k * 2.399963
        _DIRS = np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(np.maximum(0.0, 1 - r * r))], 1)
    return _DIRS


def cuire(f: Forge, force=0.55, portee=0.55, maille=None, sol=True):
    """L'ombre des creux, cuite dans la couleur de sommet. L'objet est rangé dans une grille de petits cubes, puis chaque
    sommet regarde autour de lui. Tout est numpy et sans hasard : le même objet donne toujours la même ombre."""
    if not f.lots:
        return f
    mini, maxi = f.boite_englobante()
    c = maille or float(np.clip((maxi - mini).max() / 90, 0.025, 0.30))
    tri = np.concatenate([p[:, [0, j, j + 1]] for p, *_ in f.lots for j in range(1, p.shape[1] - 1)])
    aire = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1) / 2
    long = np.max([np.linalg.norm(tri[:, i] - tri[:, (i + 1) % 3], axis=1) for i in range(3)], 0)
    k = np.minimum(4000, 1 + (aire / (c * c) * 3.0 + long / c * 1.5)).astype(int)
    i = np.repeat(np.arange(len(tri)), k)
    j = np.arange(len(i)) - np.repeat(np.concatenate([[0], np.cumsum(k)[:-1]]), k)
    u, v = (j * 0.7548776662 + 0.31) % 1, (j * 0.5698402910 + 0.17) % 1          # suite à faible discrépance
    plie = u + v > 1
    u, v = np.where(plie, 1 - u, u), np.where(plie, 1 - v, v)
    pts = tri[i, 0] + (tri[i, 1] - tri[i, 0]) * u[:, None] + (tri[i, 2] - tri[i, 0]) * v[:, None]
    base = mini - 2 * c
    dim = np.ceil((maxi - base) / c).astype(int) + 3
    grille = np.zeros(dim, bool)
    g = ((pts - base) / c).astype(int)
    grille[g[:, 0], g[:, 1], g[:, 2]] = True
    P = np.concatenate([l[0].reshape(-1, 3) for l in f.lots])
    N = np.concatenate([l[1].reshape(-1, 3) for l in f.lots])
    M = np.concatenate([np.repeat(l[0].mean(1), l[0].shape[1], 0) for l in f.lots])
    depart = P + (M - P) * np.minimum(0.35, 0.8 * c / np.maximum(1e-6, np.linalg.norm(M - P, axis=1)))[:, None]   # un peu en dedans de la face
    cle = np.round(np.concatenate([depart * 400, N * 12], 1)).astype(np.int64)
    _, un, inv = np.unique(cle, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    p, n = depart[un], unitaire(N[un])
    t1 = unitaire(np.cross(np.where(np.abs(n[:, 2:3]) < 0.9, (0, 0, 1.0), (1.0, 0, 0)), n))
    t2 = np.cross(n, t1)
    pas = c * np.array([1.6, 2.6, 4.0, 6.0, 9.0, 13.0])
    pas = pas[pas <= max(portee, c * 2.7)]
    ombre = np.zeros(len(p))
    for d in _directions():
        w = t1 * d[0] + t2 * d[1] + n * d[2]
        libre = np.ones(len(p), bool)
        for t in pas:
            q = p + n * (0.9 * c) + w * t
            bas = sol & (q[:, 2] < mini[2] + 0.002)
            a = ((q - base) / c).astype(int)
            dedans = np.all((a >= 0) & (a < dim), 1)
            a = np.clip(a, 0, dim - 1)
            touche = libre & (bas | (dedans & grille[a[:, 0], a[:, 1], a[:, 2]]))
            ombre += np.where(touche, np.where(bas, 0.55, 1.0) * (1 - 0.75 * t / pas[-1]), 0)
            libre &= ~touche
    vis = 1 - force * np.clip(ombre / len(_directions()) * 1.5, 0, 1)
    vis = vis[inv]
    # Une surface douce doit avoir une ombre douce : les coins qui partagent leur place et leur normale partagent leur ombre.
    _, tas = np.unique(np.round(np.concatenate([P * 2000, N * 3], 1)).astype(np.int64), axis=0, return_inverse=True)
    tas = tas.reshape(-1)
    vis = (np.bincount(tas, vis) / np.bincount(tas))[tas]
    at = 0
    semis = getattr(f, "semis", {})
    for i, (q, nn, uv, col, m) in enumerate(f.lots):
        k = q.shape[0] * q.shape[1]
        if not _lumineux(f.noms[m]):
            col = col.copy()
            # Une ombre chaude : le rouge s'éteint un peu moins vite que le bleu.
            v = vis[at:at + k].reshape(q.shape[:2] + (1,))
            if semis.get(i, 0) > 1:                                              # un fruit est plus petit que la grille : une seule ombre, qui fonce vers le bas
                e = v.reshape(semis[i], -1)
                moyen = np.broadcast_to(e.mean(1)[:, None], e.shape).reshape(v.shape)
                v = np.clip(moyen * (0.90 + 0.14 * nn[..., 2:3]), 0, 1)
            col[..., :3] *= np.concatenate([v ** 0.92, v, v ** 1.06], 2)
        f.lots[i] = (q, nn, uv, col, m)
        at += k
    return f


def _lumineux(nom):
    return bool(MATIERES[nom].get("emission"))


def salir(f: Forge, haut=0.35, force=0.30, mousse=0.35, teinte=(0.62, 0.55, 0.45)):
    """La salissure qui monte du sol : boue pâle et mousse au pied de tout ce qui reste dehors."""
    t = np.asarray(teinte, float)
    for i, (p, n, uv, c, m) in enumerate(f.lots):
        if _lumineux(f.noms[m]):
            continue
        k = np.exp(-np.maximum(0, p[..., 2:3]) / haut * 2.2)
        c = c.copy()
        c[..., :3] = c[..., :3] * (1 - force * k + force * k * t)
        c[..., 3] = np.clip(c[..., 3] + mousse * k[..., 0] * (0.55 + 0.45 * np.clip(n[..., 2], 0, 1)), 0, 1)
        f.lots[i] = (p, n, uv, c, m)
    return f


def finir(f: Forge, ombre=0.55, portee=0.55, sale=0.35, mousse=0.3, sol=True):
    """La dernière main : salissure du pied, puis ombre des creux."""
    if sale:
        salir(f, sale, mousse=mousse)
    if ombre and f.detail < 3:
        cuire(f, ombre, portee, sol=sol)
    return f


def convexe(f: Forge, points):
    """Collision convexe donnée par ses points."""
    f.volume_convexe(points)


def reunir(f: Forge, table: dict):
    """Aux niveaux lointains, range des matières voisines sous une seule : table {matière : remplaçante}. La couleur moyenne
    de chacune passe dans la teinte, pour que l'objet ne change pas d'aspect quand on s'éloigne. Un métal ne rend que ce
    qu'il reflète : à couleur égale, il est à peu près moitié moins clair au soleil qu'une pierre (0,55 mesuré à l'aperçu)."""
    metal = lambda nom: float(MATIERES[nom].get("metal", 0.0) or 0.0) > 0.5
    noms = list(f.noms)
    for i, (p, n, uv, c, m) in enumerate(f.lots):
        nom = f.noms[m]
        if nom in table:
            but = table[nom]
            if but not in noms:
                noms.append(but)
            k = lineaire(MATIERES[nom]["secours"]) / np.maximum(1e-4, lineaire(MATIERES[but]["secours"]))
            k = k * (0.55 if metal(nom) and not metal(but) else 1 / 0.55 if metal(but) and not metal(nom) else 1.0)
            c = c.copy()
            c[..., :3] = np.clip(c[..., :3] * k, 0, 1)
            f.lots[i] = (p, n, uv, c, noms.index(but))
    f.noms = noms
    utiles = sorted({l[4] for l in f.lots})
    rang = {a: b for b, a in enumerate(utiles)}
    f.lots = [(p, n, uv, c, rang[m]) for p, n, uv, c, m in f.lots]
    f.noms = [noms[a] for a in utiles]
    f._mat = 0
    return f


# ------------------------------------------------------------------------------------------------ égouts des toits d'écailles
def doublure(f: Forge, epais=0.07, teinte="#C9B4A4"):
    """De loin (détails 1 à 3), referme en une dalle le pan que `couverture` vient de poser : le même maillage, retourné et abaissé, et ses
    quatre rives. Deux nappes parallèles ne se percent jamais, et le toit reste plein d'où qu'on le regarde."""
    haut = f.lots[-1][0]
    a, b = haut, np.roll(haut, -1, 1)
    milieu = np.round((a + b) / 2, 4).reshape(-1, 3)
    _, qui, combien = np.unique(milieu, axis=0, return_inverse=True, return_counts=True)
    seule = (combien[qui.ravel()] == 1).reshape(a.shape[:2])                     # une arête qui n'est qu'à une maille est une rive
    a, b, h = a[seule], b[seule], np.array([0, 0, epais])
    P = np.concatenate([haut[:, ::-1] - h, np.stack([a - h, b - h, b, a], 1)])
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    f.matiere("bois_sombre", teinte)
    uv = np.concatenate([haut[:, ::-1, :2], np.stack([np.stack([a[:, 0] + a[:, 1], 0 * a[:, 2]], 1), np.stack([b[:, 0] + b[:, 1], 0 * a[:, 2]], 1), np.stack([b[:, 0] + b[:, 1], 0 * a[:, 2] + epais], 1), np.stack([a[:, 0] + a[:, 1], 0 * a[:, 2] + epais], 1)], 1)])
    c = np.concatenate([np.clip(np.broadcast_to(f._teinte * f._ombre, P.shape), 0, 1), np.full(P.shape[:2] + (1,), f._mousse)], 2)
    f.lots.append((P, np.repeat(unitaire(n)[:, None], 4, 1), uv / MATIERES["bois_sombre"]["taille_m"], c, f._mat))


def sous_toit(f: Forge, surface, cote, nu=4, nv=5, teinte="#C9B4A4"):
    """Le lambris sous un pan d'écailles ; `surface(u, v)` déjà abaissée. Ses rangs se resserrent à l'égout et aux rives, où le toit se
    relève : d'un maillage régulier, les écailles perceraient le bois. À appeler juste après `couverture`."""
    if f.detail:
        return doublure(f, teinte=teinte)
    f.matiere("bois_sombre", teinte)
    kv = lambda v: np.interp(v, np.linspace(0, 1, 6), [0, 0.38, 0.64, 0.80, 0.91, 1])
    ku = (lambda u: np.interp(u, np.linspace(0, 1, 4), [0, 0.17, 0.83, 1])) if nu == 3 else (lambda u: u)
    f.nappe(lambda u, v: surface(ku(u) if cote < 0 else 1 - ku(u), kv(v)), nu, nv)

    def dessus(u, v):                                                            # et son dessus : sans lui, le jour passerait par les joints des écailles
        x, y, z = surface(1 - ku(u) if cote < 0 else ku(u), kv(v))
        return x, y, z + 0.004
    f.nappe(dessus, nu, nv)


def rive(f: Forge, surface, axe=(0, 1.0, 0), n=9, demi=0.046, ep=0.012, matiere="laiton", teinte=None, sort=0.0, monte=-0.004):
    """Le bandeau de l'égout (v = 1) : il ferme le bout du dernier rang d'écailles, dont un joueur, d'en bas, verrait sinon le dessous.
    `axe` : vers le dehors ; `sort` : de combien il s'écarte du bord."""
    u = np.linspace(0, 1, n)
    q = np.stack(np.broadcast_arrays(*surface(u, np.ones(n))), 1).astype(float)
    f.matiere(matiere, teinte)
    f.tube(q + np.asarray(axe, float) * sort + (0, 0, monte), [(ep, demi)] * n, section=kit.CARRE, haut=(0, 0, 1), seuil=30)
