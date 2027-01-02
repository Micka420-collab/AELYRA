"""Niveaux de détail : mêmes sommets, mêmes textures, mêmes os, de moins en moins de triangles.

Chaque niveau garde une partie des sommets du modèle complet (meshoptimizer, licence MIT) : normales, UV, couleurs et
poids restent donc exacts, et rien ne glisse quand le jeu passe d'un niveau à l'autre. L'erreur permise est la
même partout, en centimètres : une épaule et un doigt s'usent au même rythme à l'écran.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from .assemblage import Assemblage


@dataclass(frozen=True)
class Niveau:
    triangles: int                 # budget
    sans: tuple[str, ...] = ()     # pièces trop petites pour être vues de si loin (débuts de noms)
    zones: tuple[int, ...] = (0, 1, 2, 3)
    normale: float = 1.2           # centimètres d'erreur comptés pour une normale retournée d'un radian
    chaine: int = 0                # 0 : maillons modelés ; k : une plaquette pour k maillons


# niveaux livrés : triangles de la table des créatures pour le premier, puis les fourchettes du document de conception
MENU = ("boucle", "anneau", "lime", "sangle_botte", "jugulaire")
NIVEAUX = (
    Niveau(8000, zones=(0, 1)),        # les revers cousus à un millimètre de la face finiraient par la traverser
    Niveau(3000, MENU, (0,), chaine=1),
    Niveau(1000, MENU + ("sangle", "cordage", "lanterne", "ligne_de_vie", "bandelette", "semelle"), (0,), chaine=2),
)


# part de l'erreur permise : ce que l'oeil cherche d'abord s'use moins vite que le reste
SOIN = {"tete": 0.6, "oeil": 0.2, "casque": 0.7, "lame": 0.6, "main": 0.8, "tabard": 0.8, "chaine": 1.3, "echarpe": 1.2, "bandelette": 1.5}


def _fonction():
    """`meshopt_simplifyWithAttributes`, avec ses types : la version 0.2.30 du paquet Python les oublie."""
    import ctypes as C
    from meshoptimizer._loader import lib
    f = lib.meshopt_simplifyWithAttributes
    n, p = C.c_size_t, C.c_void_p
    f.argtypes = [p, p, n, p, n, n, p, n, p, n, p, n, C.c_float, C.c_uint, p]
    f.restype = n
    return f


ERREUR_ABSOLUE, ELAGUE = 1 << 2, 1 << 3


def simplifie(a: Assemblage, triangles: np.ndarray, erreur: float, normale: float) -> np.ndarray:
    """Indices simplifiés d'une pièce, à `erreur` centimètres près."""
    u, inv = np.unique(a.t[triangles], return_inverse=True)
    t = np.ascontiguousarray(inv.ravel(), np.uint32)
    v, n = np.ascontiguousarray(a.v[u], np.float32), np.ascontiguousarray(a.n[u], np.float32)
    poids = np.full(3, normale / max(float(np.ptp(v, axis=0).max()), 1e-6), np.float32)
    dest = np.zeros(len(t), np.uint32)
    k = _fonction()(dest.ctypes.data, t.ctypes.data, len(t), v.ctypes.data, len(v), 12, n.ctypes.data, 12, poids.ctypes.data, 3,
                    None, 0, erreur, ERREUR_ABSOLUE | ELAGUE, None)
    r = u[dest[:k]].reshape(-1, 3)
    # une couture repliée laisse parfois un triangle sans surface : il ne se voit pas, mais il coûte
    q = a.v[r]
    c = np.stack([np.linalg.norm(q[:, i] - q[:, (i + 1) % 3], axis=1) for i in range(3)], 1).min(1)
    aire = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1)
    return r[(c > 0.002) & (aire > 1e-5)]


def plaquettes(a: Assemblage, nom: str, par: int, clarte=None) -> Assemblage:
    """De loin, un maillon n'est plus qu'un trait : deux triangles suffisent, dans la même texture et sur les mêmes os.

    `clarte(uv)` donne la luminosité de la texture : la plaquette prend alors un endroit sombre, comme le fer
    vu de loin, et pas une tache de rouille.
    """
    i = a.noms.index(nom)
    m = np.nonzero(a.piece == i)[0]
    un = a.garde(a.piece == i)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    # les sommets dédoublés d'une même place sont recollés avant de compter les maillons
    _, k = np.unique(np.round(un.v / 0.004).astype(np.int64), axis=0, return_inverse=True)
    q = k[un.t]
    e = np.concatenate([q[:, [0, 1]], q[:, [1, 2]]])
    n, comp = connected_components(coo_matrix((np.ones(len(e)), e.T), shape=(k.max() + 1,) * 2), directed=False)
    comp = comp[k]
    # un maillon compte deux morceaux, l'anneau et son étai : l'étai rejoint l'anneau le plus proche
    c = np.array([un.v[comp == j].mean(0) for j in range(n)])
    grand = np.bincount(comp) > np.bincount(comp).max() / 2
    g = np.nonzero(grand)[0]
    dehors = c[g].mean(0) * [1, 1, 0]
    v, nn, uv, uv2, couleurs, os_, w = [], [], [], [], [], [], []
    ordre = _suite(c[g])
    for bloc in (ordre[j:j + par] for j in range(0, len(ordre), par)):
        p = np.concatenate([un.v[comp == g[j]] for j in bloc])
        o = p.mean(0)
        _, _, ax = np.linalg.svd(p - o, full_matrices=False)
        l, tr = np.abs((p - o) @ ax.T).max(0)[:2] * [1.0, 0.62]
        z = ax[2] * (1.0 if ax[2] @ ((o - dehors) * [1, 1, 0.2]) >= 0 else -1.0)
        coins = o + np.array([(-l, -tr), (l, -tr), (l, tr), (-l, tr)]) @ ax[:2]
        if np.cross(coins[1] - coins[0], coins[2] - coins[0]) @ z < 0:
            coins = coins[::-1]
        # quatre points au coeur du plus grand triangle du maillon : jamais au bord de l'îlot
        tt = un.t[np.isin(comp[un.t[:, 0]], g[bloc])]
        a_, b_, c_ = un.uv[tt].transpose(1, 0, 2)
        aire = np.abs((b_ - a_)[:, 0] * (c_ - a_)[:, 1] - (b_ - a_)[:, 1] * (c_ - a_)[:, 0])
        if clarte is not None:
            aire = np.where(aire > 0.3 * aire.max(), 1.0 / (0.02 + clarte(un.uv[tt].mean(1))), 0)
        elu = tt[np.argmax(aire)]
        for source, r in ((un.uv, uv), (un.uv2, uv2)):
            u = source[elu]
            r.append(u.mean(0) + 0.5 * (u[[0, 1, 2, 0]] - u.mean(0)))
        v.append(coins); nn.append(np.repeat(z[None], 4, 0)); couleurs.append(np.repeat(un.couleur[elu[:1]], 4, 0))
        s0 = np.nonzero(comp == g[bloc[0]])[0][0]
        os_.append(np.repeat(un.os[s0:s0 + 1], 4, 0)); w.append(np.repeat(un.w[s0:s0 + 1], 4, 0))
    reste = a.garde(a.piece != i)
    k = len(v)
    d = len(reste.v) + 4 * np.arange(k)[:, None, None]
    t = (np.array([[0, 1, 2], [0, 2, 3]]) + d).reshape(-1, 3)
    plein = lambda x: np.full(2 * k, x)
    return replace(reste, v=np.concatenate([reste.v, *v]), n=np.concatenate([reste.n, *nn]), uv=np.concatenate([reste.uv, *uv]),
                   os=np.concatenate([reste.os, *os_]), w=np.concatenate([reste.w, *w]), t=np.concatenate([reste.t, t]),
                   uv2=np.concatenate([reste.uv2, *uv2]), couleur=np.concatenate([reste.couleur, *couleurs]),
                   matiere=np.concatenate([reste.matiere, plein(a.matiere[m[0]])]), piece=np.concatenate([reste.piece, plein(i)]),
                   zone=np.concatenate([reste.zone, plein(0)]))


def _suite(c: np.ndarray) -> np.ndarray:
    """Range des centres de maillons dans l'ordre de la chaîne, de proche en proche."""
    r, libre = [0], set(range(1, len(c)))
    while libre:
        j = min(libre, key=lambda x: float(np.linalg.norm(c[x] - c[r[-1]])))
        r.append(j)
        libre.remove(j)
    return np.array(r)


def reduit(a: Assemblage, r: Niveau, clarte=None, extra=0) -> tuple[Assemblage, float]:
    """Cherche la plus petite erreur commune qui tient le budget. Renvoie le niveau et cette erreur en centimètres.

    `extra` : triangles que le modèle complet compte au-delà du modèle de base, repris ici en proportion.
    """
    budget = r.triangles + round(extra * r.triangles / max(len(a.t) - extra, 1))
    base = a.garde(np.isin(a.zone, r.zones))
    if r.sans:
        base = base.sans(*r.sans)
    fixes = 0
    if r.chaine and "chaine" in base.noms:
        base = plaquettes(base, "chaine", r.chaine, clarte)
        fixes = int((base.piece == base.noms.index("chaine")).sum())
    groupes = []
    for i in np.unique(base.piece):
        m = np.nonzero(base.piece == i)[0]
        soin = next((s for k, s in SOIN.items() if base.noms[i].startswith(k)), 1.0)
        groupes.append((m, soin))

    def essai(e):
        return [base.t[m] if fixes and base.noms[base.piece[m[0]]] == "chaine" else simplifie(base, m, e * s, r.normale) for m, s in groupes]

    bas, haut = 0.005, 12.0
    meilleur = None
    for _ in range(14):
        e = (bas * haut) ** 0.5
        q = essai(e)
        if sum(map(len, q)) > budget:
            bas = e
        else:
            haut, meilleur = e, (q, e)
    if meilleur is None:
        raise RuntimeError(f"budget de {budget} triangles impossible à tenir")
    q, e = meilleur
    pris = [np.full(len(t), m[0]) for t, (m, _) in zip(q, groupes)]
    p = np.concatenate(pris)
    return base.avec(np.concatenate(q), base.matiere[p], base.piece[p], base.zone[p]), e
