"""Niveaux de détail : les mêmes sommets, les mêmes textures, de moins en moins de triangles.

Quatre idées, dans cet ordre :

1. ce que personne ne peut voir s'en va : l'intérieur des caisses, les faces collées, les tenons (rayons lancés de
   chaque triangle, sans compter le sol : une caisse empilée garde son dessous) ;
2. chaque niveau garde une partie des sommets du modèle complet (meshoptimizer, licence MIT) : normales, UV et masques
   restent exacts, et rien ne glisse quand le jeu change de niveau. L'erreur permise se compte en millimètres, la même
   pour tout l'objet, et tient dans un pixel en 1080p à la distance où le niveau s'affiche ;
3. le relief d'une pièce plus fine qu'un pixel ne se voit pas : sa normale compte alors moins que sa place ;
4. la silhouette tranche. Chaque niveau est comparé au modèle complet sous huit angles, à la taille qu'il aura à
   l'écran ; si trop de pixels changent, l'erreur permise baisse et on recommence.

L'appel direct à la bibliothèque vient de l'atelier des personnages (tools/personnages/niveaux.py) : le paquet Python
0.2.30 oublie les types de la fonction qui tient compte des normales.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numba
import numpy as np

from .formes import AO, BORD, MATIERES, MOUSSE, Maille, joint, nettoie, unit
from .usure import feuillage

ERREUR_ABSOLUE, ELAGUE = 1 << 2, 1 << 3
PIXEL = 2.0 / 1920          # largeur d'un pixel à un mètre : écran 1080p, champ de 90 degrés
VIF = MATIERES.index("Vivant")
USE = 0.030                 # mètres : au-delà de cette distance à l'arête, plus aucune matière ne s'use


@dataclass(frozen=True)
class Niveau:
    metres: float            # distance d'où ce niveau s'affiche
    erreur: float            # écart permis, en mètres
    normale: float           # mètres d'écart comptés pour une normale tournée d'un radian
    glisse: float            # mètres d'écart comptés pour un mètre de texture déplacée
    ombre: float             # mètres d'écart comptés pour un masque passé de 0 à 1
    vue: float               # part du dehors qu'un triangle doit voir pour rester
    silhouette: float = 0.0  # part des pixels de la silhouette qui peuvent changer
    tapis: float = 1.0       # part des feuilles, algues et brins isolés que le niveau garde


NIVEAUX = (
    Niveau(0.0, 0.0005, 0.0085, 0.05, 0.010, 0.0),
    Niveau(7.0, 0.0060, 0.0220, 0.10, 0.030, 0.012, 0.045, 0.62),
    Niveau(18.0, 0.0180, 0.0400, 0.14, 0.060, 0.045, 0.110, 0.34),
)


def _fonction():
    """`meshopt_simplifyWithAttributes`, avec ses types."""
    import ctypes as C
    from meshoptimizer._loader import lib
    f = lib.meshopt_simplifyWithAttributes
    n, p = C.c_size_t, C.c_void_p
    f.argtypes = [p, p, n, p, n, n, p, n, p, n, p, n, C.c_float, C.c_uint, p]
    f.restype = n
    return f


def _taille_texture(m: Maille) -> np.ndarray:
    """Mètres couverts par un tour de texture, pour chaque sommet."""
    from .matieres import planches
    metres = np.array([planches()[n].cote for n in MATIERES])
    r = np.ones(len(m.v))
    r[m.t.ravel()] = np.repeat(metres[m.m], 3)
    return r


def _scene(m: Maille):
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene
    from .cuisson import _pleins
    sc = EmbreeScene()
    t = m.t[_pleins(m)]
    if len(t):
        TriangleMesh(sc, m.v.astype(np.float32), t.astype(np.int32))
    return sc, len(t)


def expose(m: Maille, rayons=56, graine=3) -> np.ndarray:
    """Part du dehors que voit chaque triangle, de 0 (enfermé) à 1. Une étoffe se voit des deux côtés."""
    from .cuisson import _sphere
    sc, plein = _scene(m)
    r = np.ones(len(m.t))
    if not plein:
        return r
    q = m.v[m.t]
    c = q.mean(1)
    g = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    n = unit(g)
    x = unit(np.cross(np.where(np.abs(n[:, 2:]) < 0.9, [[0.0, 0, 1]], [[1.0, 0, 0]]), n))
    y = np.cross(n, x)
    d = _sphere(rayons, graine)
    libre = np.zeros(len(m.t))
    points = np.concatenate([c[:, None], c[:, None] + 0.80 * (q - c[:, None])], 1)            # le milieu et trois points près des coins
    double = np.isin(m.m, [MATIERES.index("Etoffe"), VIF]) | feuillage(m)
    for sens in (1.0, -1.0):
        qui = np.arange(len(m.t)) if sens > 0 else np.nonzero(double)[0]
        if not len(qui):
            continue
        z = sens * n[qui]
        D = (d[:, None, :1] * x[qui] + d[:, None, 1:2] * y[qui] + d[:, None, 2:] * z).astype(np.float32)
        vu = np.zeros(len(qui))
        for k in range(4):
            O = np.broadcast_to(points[qui, k] + 0.0006 * z, D.shape).astype(np.float32)
            h = sc.run(np.ascontiguousarray(O.reshape(-1, 3)), np.ascontiguousarray(D.reshape(-1, 3)), np.full(D.shape[0] * D.shape[1], 50.0, np.float32))
            vu += (h.reshape(D.shape[:2]) < 0).sum(0)
        libre[qui] = np.maximum(libre[qui], vu / (4 * rayons))
    return libre


def epaisseur(m: Maille) -> np.ndarray:
    """Épaisseur de chaque pièce, en mètres : ce qu'un rayon traverse en partant de la surface vers l'intérieur."""
    sc, plein = _scene(m)
    e = np.full(len(m.v), 9.0, np.float32)
    if plein:
        h = sc.run(np.ascontiguousarray((m.v - 0.0004 * m.n).astype(np.float32)), np.ascontiguousarray((-m.n).astype(np.float32)), np.full(len(m.v), 9.0, np.float32), output=True)
        e = np.where(h["primID"] >= 0, h["tfar"], 9.0)
    r = np.zeros(int(m.p.max()) + 1)
    sp = np.zeros(len(m.v), int)
    sp[m.t.ravel()] = np.repeat(m.p, 3)
    o = np.lexsort((e, sp))
    u, i, k = np.unique(sp[o], return_index=True, return_counts=True)
    r[u] = e[o][i + k // 2]
    return r


def _reduit(m: Maille, niveau: Niveau, erreur: float, normale: float, glisse: float) -> Maille:
    """Retire des triangles tant que l'écart reste sous `erreur`."""
    if len(m.t) < 3:
        return m
    t = np.ascontiguousarray(m.t.ravel(), np.uint32)
    v = m.v
    if niveau.metres:
        # endroit et envers d'une étoffe, joue et bout d'une planche : trois peaux au même point bloquent la
        # bibliothèque. De loin, chacune se simplifie de son côté, décalée d'un cheveu pour ne pas être recollée.
        k, n = _brins(m)
        d = np.zeros((len(v), 3))
        d[m.t.ravel()] = np.repeat(np.random.default_rng(n).uniform(-2e-5, 2e-5, (n, 3))[k], 3, 0)
        v = v + d
    v = np.ascontiguousarray(v, np.float32)
    # de près, la bande usée d'une arête tient à ses sommets : elle compte comme un masque. De loin, elle n'est plus dessinée.
    use = np.clip(m.c[:, BORD] / USE, 0, 1) if not niveau.metres else np.ones(len(m.v))
    a = np.ascontiguousarray(np.column_stack([m.n, m.uv * _taille_texture(m)[:, None], m.c[:, [AO, MOUSSE]], use]), np.float32)
    grand = max(float(np.ptp(v, axis=0).max()), 1e-6)
    w = np.array([normale] * 3 + [glisse] * 2 + [niveau.ombre] * 2 + [0.0040], np.float32) / np.float32(grand)
    d = np.zeros(len(t), np.uint32)
    options = ERREUR_ABSOLUE | (ELAGUE if niveau.metres else 0)
    k = _fonction()(d.ctypes.data, t.ctypes.data, len(t), v.ctypes.data, len(v), 12, a.ctypes.data, a.shape[1] * 4, w.ctypes.data, len(w),
                    None, 0, erreur, options, None)
    r = d[:k].reshape(-1, 3).astype(int)
    q = m.v[r]
    r = r[np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) > 2e-9]
    if not len(r):              # tout est plus petit que l'erreur : la silhouette dira si on peut s'en passer
        return Maille.vide()
    # la bibliothèque ne passe jamais d'une pièce à l'autre : un sommet suffit pour retrouver la matière et la pièce
    mat, piece = np.zeros(len(m.v), int), np.zeros(len(m.v), int)
    mat[m.t.ravel()], piece[m.t.ravel()] = np.repeat(m.m, 3), np.repeat(m.p, 3)
    return replace(m, t=r, m=mat[r[:, 0]], p=piece[r[:, 0]]).garde(slice(None))


def simplifie(m: Maille, niveau: Niveau, erreur=None, ep=None) -> Maille:
    """Un niveau à erreur donnée. Les pièces plus fines que quelques pixels perdent leur relief avant leur place."""
    if not len(m.t):
        return m
    erreur = niveau.erreur if erreur is None else erreur
    px = niveau.metres * PIXEL
    if not px:
        return _reduit(m, niveau, erreur, niveau.normale, niveau.glisse)
    ep = epaisseur(m) if ep is None else ep
    e = ep[m.p] / px
    r = []
    for bas, haut, f in ((0, 2.0, 0.08), (2.0, 5.0, 0.22), (5.0, 1e9, 1.0)):
        k = (e >= bas) & (e < haut)
        if k.any():
            r.append(_reduit(m.garde(k), niveau, erreur, niveau.normale * f, niveau.glisse * max(f, 0.3)))
    return joint(r, False)


@numba.njit(cache=True, fastmath=True)
def _remplit(p, t, n):
    """Pixels dont le centre tombe dans un triangle, quel que soit son sens."""
    r = np.zeros((n, n), np.uint8)
    for k in range(len(t)):
        ax, ay = p[t[k, 0]]
        bx, by = p[t[k, 1]]
        cx, cy = p[t[k, 2]]
        d = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if d == 0:
            continue
        if d < 0:
            bx, by, cx, cy = cx, cy, bx, by
        x0, x1 = max(0, int(np.ceil(min(ax, bx, cx) - 0.5))), min(n - 1, int(np.floor(max(ax, bx, cx) - 0.5)))
        y0, y1 = max(0, int(np.ceil(min(ay, by, cy) - 0.5))), min(n - 1, int(np.floor(max(ay, by, cy) - 0.5)))
        for j in range(y0, y1 + 1):
            y = j + 0.5
            for i in range(x0, x1 + 1):
                x = i + 0.5
                if (bx - ax) * (y - ay) >= (by - ay) * (x - ax) and (cx - bx) * (y - by) >= (cy - by) * (x - bx) and (ax - cx) * (y - cy) >= (ay - cy) * (x - cx):
                    r[j, i] = 1
    return r


def silhouettes(m: Maille, pixel: float, vues=8, cadre=None, fin=4) -> np.ndarray:
    """Part de chaque pixel que l'objet couvre, vu de loin sous plusieurs angles. Un pixel couvre `pixel` mètres."""
    bas, haut = cadre if cadre is not None else m.boite()
    c, R = (bas + haut) / 2, np.linalg.norm(haut - bas) / 2 + 2 * pixel
    n = int(np.ceil(2 * R / pixel)) + 2
    r = np.zeros((vues, n, n), np.float32)
    t = m.t.astype(np.int64)
    for k in range(vues):
        a, h = 2 * np.pi * (k + 0.37) / vues, np.radians((6, 24)[k % 2])
        droite = np.array([-np.sin(a), np.cos(a), 0.0])
        monte = np.cross([np.cos(a) * np.cos(h), np.sin(a) * np.cos(h), np.sin(h)], droite)
        p = ((m.v - c) @ np.stack([droite, -monte], 1) / pixel + n / 2) * fin
        r[k] = _remplit(p, t, n * fin).reshape(n, fin, n, fin).mean((1, 3))
    return r


def ecart(a: np.ndarray, b: np.ndarray) -> float:
    """Part de la silhouette qui change, sous le pire angle. Un contour qui glisse de moins d'un pixel ne compte pas.

    Quarante pixels s'ajoutent au total : sur un objet minuscule à l'écran, trois pixels qui changent ne se voient pas.
    """
    from scipy.ndimage import maximum_filter
    pire = 0.0
    for x, y in zip(a, b):
        change = np.maximum(x - maximum_filter(y, 3), 0).sum() + np.maximum(y - maximum_filter(x, 3), 0).sum()
        pire = max(pire, float(change) / (float(x.sum()) + 40.0))
    return pire


def _brins(m: Maille):
    """Numéro du morceau d'un seul tenant auquel appartient chaque triangle, et nombre de morceaux."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    e = np.concatenate([m.t[:, [0, 1]], m.t[:, [1, 2]]])
    n, c = connected_components(coo_matrix((np.ones(len(e)), e.T), shape=(len(m.v),) * 2), directed=False)
    u, k = np.unique(c[m.t[:, 0]], return_inverse=True)
    return k, len(u)


def eclaircit(m: Maille, part: float, graine=0) -> Maille:
    """Feuilles et algues : on retire des brins entiers et on élargit les autres, la masse vue de loin reste la même."""
    if not len(m.t):
        return m
    k, n = _brins(m)
    if n < 8 or part >= 1:
        return m
    reste = np.sort(np.random.default_rng(graine).permutation(n)[:max(6, round(n * part))])
    f = min(1.9, (n / len(reste)) ** 0.5)
    v = m.v.copy()
    plante = feuillage(m)
    for i in reste:
        s = np.unique(m.t[k == i])
        p = v[s]
        if plante[np.argmax(k == i)]:            # une feuille garde sa courbe : elle s'élargit autour de sa nervure, rang par rang
            _, rang = np.unique(np.round(m.uv[s, 0], 5), return_inverse=True)
            milieu = np.stack([np.bincount(rang, p[:, a]) for a in range(3)], 1) / np.bincount(rang)[:, None]
            v[s] = milieu[rang] + (p - milieu[rang]) * f
            continue
        haut, large = np.ptp(p[:, 2]), np.ptp(p[:, :2], axis=0).max()
        if haut < 0.35 * large:                  # couché au sol : il grandit autour de son milieu
            v[s] = p.mean(0) + (p - p.mean(0)) * f
        else:                                    # pendu : il s'élargit seulement, et son attache ne bouge pas
            o = p[p[:, 2] >= p[:, 2].max() - 0.12 * haut].mean(0)
            v[s] = o + (p - o) * [f, f, 1.0]
    return replace(m, v=v).garde(np.isin(k, reste))


def decline(m: Maille, graine=0, details=None) -> list[Maille]:
    """Les trois niveaux d'un objet, du plus fin au plus simple. `details` reçoit l'erreur et l'écart retenus."""
    vu = expose(m)
    base = nettoie(simplifie(m.garde(vu > 0), NIVEAUX[0]) if (vu > 0).any() else m)
    r = [base]
    vu = expose(base)
    for n in NIVEAUX[1:]:
        px = n.metres * PIXEL
        vif = (base.m == VIF) | feuillage(base)
        solide, brins = base.garde(~vif & (vu >= n.vue)), base.garde(vif)
        cadre = base.boite()
        erreur, e = n.erreur, 0.0
        if len(solide.t):
            avant, ep = silhouettes(base.garde(~vif), px, cadre=cadre), epaisseur(solide)
            for _ in range(9):
                q = simplifie(solide, n, erreur, ep)
                e = ecart(avant, silhouettes(q, px, cadre=cadre))
                if e <= n.silhouette:
                    break
                erreur *= 0.72
        else:
            q = solide
        r.append(nettoie(joint([q, simplifie(eclaircit(brins, n.tapis, graine), n)])).masque(BORD, 1.0))
        if details is not None:
            details.append(dict(metres=n.metres, erreur_mm=round(erreur * 1000, 2), silhouette=round(e, 4)))
    return r
