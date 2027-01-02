"""Contrôles d'un objet et des fichiers livrés. Chacun attrape un défaut qui se verrait ou coûterait en jeu."""
from __future__ import annotations

import numpy as np

from .formes import DEPOT, MATIERES, VENT, Maille
from .usure import classes, feuillage


def sain(m: Maille) -> list[str]:
    """Ce qui ferait refuser un maillage par le moteur, ou le ferait mal s'éclairer."""
    e = []
    for nom, a in (("sommets", m.v), ("normales", m.n), ("textures", m.uv), ("masques", m.c)):
        if not np.isfinite(a).all():
            e.append(f"{nom} : valeur infinie ou absente")
    if e:
        return e
    if len(m.t) and (m.t.min() < 0 or m.t.max() >= len(m.v)):
        return ["triangle vers un sommet absent"]
    l = np.linalg.norm(m.n, axis=1)
    if np.abs(l - 1).max(initial=0) > 1e-3:
        e.append(f"normale de longueur {l.min():.3f} à {l.max():.3f}")
    bas = np.where(np.arange(m.c.shape[1]) == DEPOT, -1.0, 0.0)          # un dépôt va de la graisse, -1, au sel, +1
    faux = ((m.c < bas - 1e-6) | (m.c > 1 + 1e-6)).any(0)
    if faux.any():
        e.append(f"masque hors de ses bornes : colonnes {np.flatnonzero(faux).tolist()}")
    q = m.v[m.t]
    g = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    if (np.linalg.norm(g, axis=1) < 1e-10).any():
        e.append("triangle sans surface")
    if (np.einsum("ij,ij->i", g, m.n[m.t].sum(1)) < -1e-6 * np.linalg.norm(g, axis=1)).any():
        e.append("triangle tourné à l'envers de ses normales")
    k, s = classes(m), np.full(len(m.v), -9)
    s[m.t.ravel()] = np.repeat(k, 3)
    if (s[m.t] != k[:, None]).any():
        e.append("sommet partagé par deux classes d'usure")
    seuls = len(m.v) - len(np.unique(m.t))
    if seuls:
        e.append(f"{seuls} sommets sans triangle")
    return e


def finesse(m: Maille) -> np.ndarray:
    """Finesse de la texture sur chaque triangle, en part de celle prévue par sa planche : 1 partout serait parfait."""
    from .matieres import planches
    cote = np.array([planches()[n].cote for n in MATIERES])
    q, w = m.v[m.t], m.uv[m.t]
    a = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1)
    d1, d2 = w[:, 1] - w[:, 0], w[:, 2] - w[:, 0]
    b = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) * cote[m.m] ** 2
    return np.sqrt(b / np.maximum(a, 1e-14))


def decroches(m: Maille, jeu=0.004, permis=0.05, graine=1) -> list[tuple]:
    """Pièces qui se touchent au repos et que le vent sépare : (pièce, pièce, écart de souplesse, point).

    Un écart de 0,05 vaut un centimètre à pleine force (`sortie.AMPLITUDE_VENT`) : au-delà, l'anneau quitte sa toile.
    Deux feuilles qui se croisent ne sont pas attachées l'une à l'autre : elles ne comptent pas.
    """
    from scipy.spatial import cKDTree
    if not (m.c[:, VENT] > permis).any():
        return []
    r = np.random.default_rng(graine)
    n = np.clip(np.ceil(m.aires / 1.0e-4), 1, 400).astype(int)                # un point par centimètre carré
    k = np.repeat(np.arange(len(m.t)), n)
    b = r.dirichlet((1, 1, 1), len(k))
    x = np.concatenate([np.einsum("ij,ijk->ik", b, m.v[m.t[k]]), m.v[m.t].reshape(-1, 3)])
    w = np.concatenate([np.einsum("ij,ij->i", b, m.c[m.t[k], VENT]), m.c[m.t, VENT].ravel()])
    p = np.concatenate([m.p[k], np.repeat(m.p, 3)])
    vif = np.zeros(int(m.p.max()) + 1, bool)
    vif[m.p[(m.m == MATIERES.index("Vivant")) | feuillage(m)]] = True
    a = cKDTree(x)
    pire = {}
    for i, j in _voisins(a, w, jeu):
        e = abs(w[i] - w[j])
        if p[i] != p[j] and e > permis and not (vif[p[i]] and vif[p[j]]):
            q = (min(p[i], p[j]), max(p[i], p[j]))
            if e > pire.get(q, (0,))[0]:
                pire[q] = (float(e), x[i].round(3).tolist())
    return [(int(a_), int(b_), round(e, 3), o) for (a_, b_), (e, o) in sorted(pire.items(), key=lambda c: -c[1][0])]


def _voisins(a, w, jeu):
    """Paires proches dont l'un des deux points bouge : inutile de comparer deux planches immobiles."""
    mobiles = np.nonzero(w > 0.02)[0]
    for i, v in zip(mobiles, a.query_ball_point(a.data[mobiles], jeu)):
        for j in v:
            yield i, j
