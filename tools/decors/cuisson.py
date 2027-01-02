"""Cuisson des masques de sommets : l'ombre des creux et la mousse, une fois l'objet monté et posé au sol."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .formes import AO, DEPOT, MATIERES, MOUSSE, Maille, unit
from .usure import classes, feuillage, marque, noms_zones, zones


def _sphere(n, graine):
    """Directions réparties en cosinus autour de +Z."""
    r = np.random.default_rng(graine)
    i = np.arange(n) + 0.5
    ph = np.pi * (1 + 5 ** 0.5) * i + r.uniform(0, 6.28)
    s = np.sqrt(i / n)
    return np.column_stack([s * np.cos(ph), s * np.sin(ph), np.sqrt(1 - i / n)])


def occlusion(m: Maille, rayons=72, portee=0.7, sol=0.0, graine=0) -> np.ndarray:
    """Part du ciel que chaque sommet voit, de 0 à 1. `sol` : hauteur du sol, ou None pour un objet pendu."""
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene
    plante = feuillage(m)
    v, t = m.v, m.t[_pleins(m) | plante]
    if sol is not None:
        c, g = 0.5 * (v.min(0) + v.max(0)), 4 + np.ptp(v, axis=0).max()
        q = np.array([(c[0] - g, c[1] - g, sol), (c[0] + g, c[1] - g, sol), (c[0] + g, c[1] + g, sol), (c[0] - g, c[1] + g, sol)])
        t = np.concatenate([t, np.array([[0, 1, 2], [0, 2, 3]]) + len(v)])
        v = np.concatenate([v, q])
    sc = EmbreeScene()
    _garde = TriangleMesh(sc, v.astype(np.float32), t.astype(np.int32))
    d = _sphere(rayons, graine)
    def cote(ou, n):
        return _voile(sc, m.v[ou], n, d, portee)
    r = cote(slice(None), m.n)
    if plante.any():                                          # une feuille se voit des deux côtés, et laisse filer un peu de jour
        k = np.unique(m.t[plante])
        r[k] = 0.72 * 0.5 * (r[k] + cote(k, -m.n[k]))
    return np.clip(1 - r, 0, 1)


def _voile(sc, v, n, d, portee):
    """Part du ciel cachée à chaque point : ce qui est tout près compte plus que ce qui est au bout de la portée."""
    rayons = len(d)
    a = np.where(np.abs(n[:, 2:]) < 0.9, [[0.0, 0, 1]], [[1.0, 0, 0]])
    x = unit(np.cross(a, n))
    y = np.cross(n, x)
    r = np.zeros(len(n))
    lot = max(1, 2_000_000 // len(n))
    for i in range(0, rayons, lot):
        e = d[i:i + lot]
        D = (e[:, None, :1] * x + e[:, None, 1:2] * y + e[:, None, 2:] * n).reshape(-1, 3).astype(np.float32)
        O = np.tile(v + 0.0025 * n, (len(e), 1)).astype(np.float32)
        q = sc.run(np.ascontiguousarray(O), np.ascontiguousarray(D), np.full(len(O), portee, np.float32), output=True)
        f = np.where(q["primID"] >= 0, 1 - np.clip(q["tfar"] / portee, 0, 1) ** 0.7, 0.0)
        r += f.reshape(len(e), -1).sum(0)
    return r / rayons


def _pleins(m: Maille):
    """Un filet, une feuille ou une algue laissent passer la lumière : ils ne font pas d'ombre franche."""
    from .matieres import planches
    vif = m.m == MATIERES.index("Vivant")
    vif |= luit(m) | feuillage(m)
    e = m.m == MATIERES.index("Etoffe")
    if not e.any():
        return ~vif
    pl = planches()["Etoffe"]
    z = pl.zones["filet1"]
    y = (1 - m.uv[m.t].mean(1)[:, 1]) * pl.cote
    return ~vif & ~(e & (y > z.y - 0.002) & (y < z.y + z.h + 0.002))


def luit(m: Maille) -> np.ndarray:
    """Triangles qui éclairent par eux-mêmes : flamme, face du dedans d'une vitre. Rien ne les assombrit, ils ne cachent rien."""
    from .matieres import planches
    r = m.m == MATIERES.index("Terre")
    if not r.any():
        return r
    pl = planches()["Terre"]
    q = m.uv[m.t].mean(1)
    x, y = q[:, 0] * pl.cote, (1 - q[:, 1]) * pl.cote
    dedans = np.zeros(len(r), bool)
    for nom in ("lueur1", "flamme1"):
        z = pl.zones[nom]
        dedans |= (x > z.x) & (x < z.x + z.l) & (y > z.y) & (y < z.y + z.h)
    return r & dedans


def mousse(m: Maille, humide: float, graine=0, haut=0.55) -> np.ndarray:
    """Où la mousse s'installe : au pied, sur ce qui regarde le ciel, dans les creux, plutôt au nord (+Y)."""
    if humide <= 0:
        return np.zeros(len(m.v))
    r = np.random.default_rng(graine)
    v, n = m.v, m.n
    ph, k = r.uniform(0, 6.28, (4, 3)), r.normal(0, 1, (4, 3)) * np.array([[3], [6], [11], [17]])
    b = sum(np.sin(v @ k[i] + ph[i, 0]) * f for i, f in enumerate((0.5, 0.3, 0.2, 0.12)))
    bas = np.exp(-np.maximum(v[:, 2], 0) / (0.16 + 0.35 * humide))
    ciel = np.clip(n[:, 2], 0, 1) ** 1.5
    creux = 1 - m.c[:, AO]
    g = 0.62 * bas + 0.34 * ciel * np.exp(-np.maximum(v[:, 2], 0) / (haut * 3)) + 0.45 * creux + 0.12 * n[:, 1] + 0.22 * b
    return np.clip((g - 0.78 + 0.50 * humide) * 1.15, 0, 1)


def cuit(m: Maille, humide=0.0, sol=0.0, rayons=72, portee=0.7, graine=0) -> Maille:
    m = marque(m)
    c = m.c.copy()
    deja = c[:, AO].copy()
    c[:, AO] = occlusion(m, rayons, portee, sol, graine) * deja
    feu = np.unique(m.t[luit(m)])
    c[feu, AO] = deja[feu]
    m = replace(m, c=c)
    c = c.copy()
    noms, z = noms_zones(), zones(m)
    corde = np.zeros(len(m.v), bool)
    corde[m.t[np.array([p == "Etoffe" and n.startswith(("corde", "toron", "filin", "filet")) for p, n in noms])[z]]] = True
    vit = np.where(corde, 0.25, 1.0) * np.clip(1 - 3 * np.abs(c[:, DEPOT]), 0, 1)      # elle ne prend ni où l'on touche, ni sous le sel ou la graisse ; un cordage en service ne lui en laisse pas le temps
    c[:, MOUSSE] = np.maximum(c[:, MOUSSE], mousse(m, humide, graine) * vit)
    terre = (m.m == MATIERES.index("Jardin")) & (classes(m) < 0)
    c[np.unique(m.t[terre]), MOUSSE] = 0.0                    # ni une feuille, ni la terre, ni la mousse elle-même
    return replace(m, c=c)
