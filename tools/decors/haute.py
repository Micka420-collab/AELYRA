"""Version haute : le relief peint devient de la vraie matière.

Le modèle courant tient dans quelques milliers de triangles : ses fils de corde, ses coups de ciseau et ses cernes ne
sont que des normales, et la silhouette reste lisse. Nanite affiche des millions de triangles sans surcoût visible ;
on lui donne donc, pour les objets rigides, une peau redécoupée où tout cela existe :

1. chaque arête trop longue se coupe en deux, et le nouveau point suit la courbure (triangles PN) : plus de pans ;
2. chaque point avance ou recule du relief peint sur sa planche, la même image qui a servi à la normale ;
3. près des arêtes usées, des éclats partent : du bois, de la pierre, de l'émail ;
4. les cordages perdent des fibres ;
5. ce qui est plat se simplifie ensuite, à trois dixièmes de millimètre près.

Les normales restent celles de la peau lisse : la texture porte déjà le détail, l'ajouter ici le compterait deux fois.
Deux points confondus bougent toujours ensemble : aucune fente ne s'ouvre, même entre deux pièces de texture.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numba
import numpy as np

from .formes import AO, BORD, MATIERES, MOUSSE, TEINTE, Maille, joint, masques, nettoie, unit
from .usure import BOIS, BORNE, CUIVRE, ECAILLE, EMAIL, PEINT, PIERRE, cle, classe, coupe, cotes, noms_zones, zones

#            finesse (m), profondeur des éclats (m), largeur mordue (m), taille des éclats (m)
ECLATS = {BOIS: (0.0030, 0.010, 0.022), PEINT: (0.0026, 0.010, 0.020), PIERRE: (0.0085, 0.024, 0.045), BORNE: (0.0085, 0.024, 0.045), EMAIL: (0.0018, 0.005, 0.012), ECAILLE: (0.0022, 0.008, 0.016), CUIVRE: (0.0008, 0.010, 0.035)}
PLATES = ("lueur", "vitre", "flamme", "papier", "etiquette", "filet")            # rien à soulever : verre, feu, papier, mailles découpées


def finesse(planche, zone):
    """Côté des triangles, en mètres, pour que le relief de la zone se lise."""
    if planche == "Vivant" or zone.startswith(PLATES):
        return 0.030
    if planche == "Etoffe":
        return 0.0028 if zone.startswith(("corde", "bout")) else 0.0016 if zone.startswith("filin") else 0.0075
    return {"Bois": 0.0042, "Metal": 0.0050}.get(planche, 0.0045 if zone.startswith(("bloc", "osier", "liege", "ecorce")) else 0.0065)


@dataclass
class Reliefs:
    """Les hauteurs peintes des cinq planches, en mètres au-dessus de la peau."""
    cartes: dict

    @staticmethod
    def lit(dossier) -> "Reliefs":
        return Reliefs({p: np.load(Path(dossier) / f"T_Decor_{p}_Relief.npy").astype(np.float32) * 1e-3 for p in MATIERES})

    def hauteur(self, m: Maille, mat) -> np.ndarray:
        r = np.zeros(len(m.v))
        for i, p in enumerate(MATIERES):
            k = np.flatnonzero(mat == i)
            if len(k):
                c = self.cartes[p]
                n = len(c)
                x, y = m.uv[k, 0] * n - 0.5, (1 - m.uv[k, 1]) * n - 0.5
                r[k] = _bilineaire(c, x, y)
        return r


@numba.njit(cache=True, fastmath=True)
def _bilineaire(c, x, y):
    n = c.shape[0]
    r = np.empty(len(x))
    for k in range(len(x)):
        i, j = int(np.floor(y[k])), int(np.floor(x[k]))
        a, b = y[k] - i, x[k] - j
        i0, i1, j0, j1 = i % n, (i + 1) % n, j % n, (j + 1) % n
        r[k] = (1 - a) * ((1 - b) * c[i0, j0] + b * c[i0, j1]) + a * ((1 - b) * c[i1, j0] + b * c[i1, j1])
    return r


@numba.njit(cache=True)
def bruit3(p, g):
    """Bruit de valeur en trois dimensions, de -1 à 1, lisse ; `p` en mailles du bruit."""
    r = np.empty(len(p))
    for k in range(len(p)):
        i0, i1, i2 = np.floor(p[k, 0]), np.floor(p[k, 1]), np.floor(p[k, 2])
        f0, f1, f2 = p[k, 0] - i0, p[k, 1] - i1, p[k, 2] - i2
        f0, f1, f2 = f0 * f0 * (3 - 2 * f0), f1 * f1 * (3 - 2 * f1), f2 * f2 * (3 - 2 * f2)
        s = 0.0
        for a in range(2):
            for b in range(2):
                for c in range(2):
                    h = (int(i0) + a) * 73856093 ^ (int(i1) + b) * 19349663 ^ (int(i2) + c) * 83492791 ^ g * 2654435761
                    h = (h ^ (h >> 13)) * 1274126177
                    h = (h ^ (h >> 16)) & 0xFFFFFF
                    s += h / 0xFFFFFF * (f0 if a else 1 - f0) * (f1 if b else 1 - f1) * (f2 if c else 1 - f2)
        r[k] = 2 * s - 1
    return r


def lieux(m: Maille):
    """Numéro du lieu de chaque sommet. L'endroit et l'envers d'une même toile restent deux lieux."""
    q = np.round(m.v / 1e-5).astype(np.int64)
    u, premier, w = np.unique(cle(*q.T), return_index=True, return_inverse=True)
    dos = np.einsum("ij,ij->i", m.n, m.n[premier[w]]) < -0.35
    return np.unique(w * 2 + dos, return_inverse=True)[1]


def _moyenne(w, x):
    n = np.maximum(np.bincount(w), 1)
    return np.stack([np.bincount(w, x[:, k]) / n for k in range(x.shape[1])], 1)[w]


def _par_sommet(m, valeurs, defaut=0):
    r = np.full(len(m.v), defaut, np.asarray(valeurs).dtype)
    r[m.t.ravel()] = np.repeat(valeurs, 3)
    return r


def redecoupe(m: Maille, cible, tours=9) -> Maille:
    """Coupe toute arête plus longue que `cible` (mètres, une valeur par triangle) ; les nouveaux points suivent la courbure."""
    for _ in range(tours):
        i, j = cotes(m)
        c = _par_sommet(m, cible, 1.0)
        w = lieux(m)
        a, b = np.minimum(w[i], w[j]), np.maximum(w[i], w[j])
        _, e = np.unique(a.astype(np.int64) * (int(w.max()) + 1) + b, return_inverse=True)      # la même arête vue de deux pièces
        fin = np.full(int(e.max()) + 1, 1.0)
        np.minimum.at(fin, e, np.minimum(c[i], c[j]))
        d = m.v[j] - m.v[i]
        lon = np.linalg.norm(d, axis=1)
        k = lon > fin[e] * 1.35
        if not k.any():
            break
        ni, nj = m.n[i], m.n[j]
        o = -(np.einsum("ij,ij->i", d, ni)[:, None] * ni - np.einsum("ij,ij->i", d, nj)[:, None] * nj) / 8
        o = _moyenne(e, o)
        g = np.linalg.norm(o, axis=1)
        o *= np.minimum(1.0, 0.13 * lon / np.maximum(g, 1e-12))[:, None]
        t0 = len(m.t)
        x = 0.5 * (m.v[i] + m.v[j]) + o
        # `coupe` range ses triangles par cas : on retrouve la cible de chacun par la pièce et la matière
        m2 = coupe(replace(m, p=np.arange(t0)), i[k], j[k], v=x[k])
        cible = np.asarray(cible)[m2.p]
        m = replace(m2, p=m.p[m2.p])
    return m


def _echelle(m: Maille) -> np.ndarray:
    """Mètres réels pour un mètre de texture, à chaque sommet."""
    from .matieres import planches
    cote = np.array([planches()[n].cote for n in MATIERES])[m.m]
    a, b, c = (m.uv[m.t[:, k]] * cote[:, None] for k in range(3))
    au = 0.5 * np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0])
    f = np.sqrt(m.aires / np.maximum(au, 1e-12))
    s, n = np.zeros(len(m.v)), np.zeros(len(m.v))
    for k in range(3):
        np.add.at(s, m.t[:, k], np.minimum(f, 4.0) * m.aires)
        np.add.at(n, m.t[:, k], m.aires)
    return s / np.maximum(n, 1e-15)


def poils(m: Maille, z, graine=0, par_m2=1500) -> Maille:
    """Fibres échappées des cordages : de petits brins courbes, plus fins qu'un cheveu de chanvre."""
    nz = noms_zones()
    corde = np.array([p == "Etoffe" and n.startswith("corde") for p, n in nz])[z]
    if not corde.any():
        return Maille.vide()
    r = np.random.default_rng(graine)
    q = np.flatnonzero(corde)
    a = m.aires[q]
    n = min(int(a.sum() * par_m2), 6000)
    f = r.choice(q, n, p=a / a.sum())
    b = r.dirichlet((1, 1, 1), n)
    P = np.einsum("ij,ijk->ik", b, m.v[m.t[f]])
    N = unit(np.einsum("ij,ijk->ik", b, m.n[m.t[f]]))
    UV = np.einsum("ij,ijk->ik", b, m.uv[m.t[f]])
    C = np.einsum("ij,ijk->ik", b, m.c[m.t[f]])
    d = unit(np.cross(N, r.normal(size=(n, 3))))
    L = r.uniform(0.004, 0.013, n)[:, None]
    lar = r.uniform(0.00012, 0.00022, n)[:, None]
    e = unit(np.cross(N, d))
    v, c = [], []
    for t, h in ((0.0, -0.0004), (0.45, 0.24), (1.0, 0.42)):
        x = P + d * L * t + N * (h * L * r.uniform(0.6, 1.4, (n, 1)) if t else h)
        w = lar * (1 - 0.75 * t)
        v += [x - e * w, x + e * w]
    V = np.stack(v, 1)
    k = np.arange(n)[:, None, None] * 6
    T = (np.array([(0, 1, 3), (0, 3, 2), (2, 3, 5), (2, 5, 4)])[None] + k).reshape(-1, 3)
    c = np.repeat(C[:, None], 6, 1)
    c[..., AO], c[..., BORD] = np.maximum(c[..., AO], 0.75), 1.0
    # la couleur se prend sur un point clair de la bande : le dos d'un toron
    return nettoie(Maille(V.reshape(-1, 3), np.repeat(N[:, None], 6, 1).reshape(-1, 3), np.repeat(UV[:, None], 6, 1).reshape(-1, 2), c.reshape(-1, m.c.shape[1]), T, np.full(len(T), MATIERES.index("Etoffe")), np.full(len(T), int(m.p.max()) + 1)), 1e-12)


def reduit(m: Maille, erreur=0.0003, maxi=None) -> Maille:
    """Simplifie ce qui est plat. Les bords de texture ne bougent pas."""
    from .niveaux import ERREUR_ABSOLUE, _fonction, _taille_texture
    t = np.ascontiguousarray(m.t.ravel(), np.uint32)
    v = np.ascontiguousarray(m.v, np.float32)
    a = np.ascontiguousarray(np.column_stack([m.n, m.uv * _taille_texture(m)[:, None], m.c[:, [AO, MOUSSE, BORD]]]), np.float32)
    grand = max(float(np.ptp(v, axis=0).max()), 1e-6)
    w = np.array([0.0012] * 3 + [0.05] * 2 + [0.0020] * 2 + [0.05], np.float32) / np.float32(grand)
    d = np.zeros(len(t), np.uint32)
    k = _fonction()(d.ctypes.data, t.ctypes.data, len(t), v.ctypes.data, len(v), 12, a.ctypes.data, a.shape[1] * 4, w.ctypes.data, len(w), None, 3 * maxi if maxi else 0, erreur, ERREUR_ABSOLUE, None)
    r = d[:k].reshape(-1, 3).astype(int)
    return replace(m, t=r, m=_par_sommet(m, m.m)[r[:, 0]], p=_par_sommet(m, m.p)[r[:, 0]]).garde(slice(None))


def haute(m: Maille, reliefs: Reliefs, maxi=450_000, erreur=0.0003, garde=None, graine=0, force=1.0, brins=True) -> Maille:
    """Version haute d'un objet cuit. `maxi` : triangles pendant le travail ; `garde` : triangles rendus, au plus."""
    if not len(m.t):
        return m
    nz = noms_zones()
    z = zones(m)
    fin = np.array([finesse(*n) for n in nz])[z]
    # autant de finesse que le nombre de triangles permet
    prevu = (m.aires / (0.43 * fin ** 2)).sum()
    fin = fin * max(1.0, (prevu / maxi) ** 0.5)
    base = m
    m = redecoupe(m, fin)
    mat, zs = _par_sommet(m, m.m), _par_sommet(m, zones(m))
    h = reliefs.hauteur(m, mat) * np.clip(_echelle(m), 0.25, 1.5) * force
    plat = np.array([p == "Vivant" or n.startswith(PLATES) for p, n in nz])[zs]
    h[plat] = 0.0
    kl = np.array([classe(*n) for n in nz])[zs]
    bord = m.c[:, BORD].copy()
    for c, (prof, lar, taille) in ECLATS.items():
        k = np.flatnonzero((kl == c) & (bord < lar * 1.6))
        if not len(k):
            continue
        x = m.v[k] / taille + 17.3 * c
        b = 0.65 * bruit3(x, graine + c) + 0.35 * bruit3(x * 2.7 + 5.1, graine + c + 31)
        pres = np.clip(1.25 - bord[k] / lar, 0, 1)
        e = np.clip((b + 0.55 * pres - 0.42) / 0.20, 0, 1)
        e = e * e * (3 - 2 * e) * pres ** 0.5
        h[k] -= prof * e * (0.7 + 0.5 * bruit3(x * 6.0, graine + 77))
        bord[k] = np.minimum(bord[k], np.maximum(bord[k] * (1 - e), 0))
    w = lieux(m)
    v = m.v + _moyenne(w, m.n * h[:, None])
    c = m.c.copy()
    c[:, BORD] = bord
    m = replace(m, v=v, c=c)
    if erreur:
        m = reduit(m, erreur, garde)
    if brins:
        f = poils(base, z, graine)
        if len(f.t):
            m = joint([m, f])
    return m
