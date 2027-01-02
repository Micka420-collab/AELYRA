"""Petits modèles inventés pour les essais : aucun contenu d'Epic, aucune donnée du jeu."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

# nom : (parent, position en cm dans le repère d'Unreal, quaternion)
SQUELETTE = {
    "racine": (None, (0, 0, 0), (0, 0, 0, 1)),
    "bassin": ("racine", (0, 1.5, 95), (0.5, 0.5, 0.5, 0.5)),
    "buste": ("bassin", (0, 0, 120), (0.48, 0.52, 0.47, 0.5274)),
    "bras": ("buste", (18, -2, 140), (0.1, -0.7, 0.2, 0.6782)),
    "main": ("bras", (45, -4, 118), (-0.3, 0.6, 0.55, 0.4975)),
}


def ecrit_squelette(chemin: Path) -> Path:
    os_ = []
    for n, (parent, p, q) in SQUELETTE.items():
        q = np.array(q, float) / np.linalg.norm(q)
        os_.append(dict(nom=n, parent=parent, **{"global": dict(loc=list(p), quat_xyzw=q.tolist(), scale=[1, 1, 1])}))
    chemin.write_text(json.dumps(dict(maillage="essai", os=os_)))
    return chemin


def boule(rayon, n, centre=(0, 0, 0)):
    """Sphère par méridiens, sans couture : (sommets, triangles tournés vers l'extérieur)."""
    a, b = np.linspace(0, 2 * np.pi, 2 * n, endpoint=False), np.linspace(0, np.pi, n + 1)[1:-1]
    bb, aa = np.meshgrid(b, a, indexing="ij")
    v = np.column_stack([(np.sin(bb) * np.cos(aa)).ravel(), (np.sin(bb) * np.sin(aa)).ravel(), np.cos(bb).ravel()])
    v = np.vstack([v, [0, 0, 1], [0, 0, -1]])
    i = np.arange((n - 1) * 2 * n).reshape(n - 1, 2 * n)
    j = np.roll(i, -1, 1)
    q = np.stack([i[:-1], i[1:], j[1:], j[:-1]], -1).reshape(-1, 4)
    haut, bas = len(v) - 2, len(v) - 1
    t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]], np.column_stack([np.full(2 * n, haut), i[0], j[0]]), np.column_stack([np.full(2 * n, bas), j[-1], i[-1]])])
    return v * rayon + np.asarray(centre, float), t


def personnage(sq):
    """Trois boules en guise de buste, de bras et de boucle, avec deux matières, trois micro-reliefs et des poids mélangés."""
    from personnages import details
    from personnages.assemblage import Assemblage
    noms_os = sq.noms
    parts = [boule(20.0, 28, (0, 0, 100)), boule(7.0, 14, (30, 3, 128)), boule(1.2, 6, (0, -20.5, 100))]
    v = np.concatenate([p for p, _ in parts])
    centres = np.concatenate([np.repeat([c], len(p), 0) for (p, _), c in zip(parts, ((0, 0, 100), (30, 3, 128), (0, -20.5, 100)))])
    n = (v - centres) / np.linalg.norm(v - centres, axis=1, keepdims=True)
    dec = np.cumsum([0] + [len(p) for p, _ in parts])
    t = np.concatenate([q + d for (_, q), d in zip(parts, dec)])
    piece = np.concatenate([np.full(len(q), k) for k, (_, q) in enumerate(parts)])
    uv = 0.02 + 0.96 * (0.5 + 0.5 * n[:, :2]) * [0.5, 1] + np.repeat([[0, 0], [0.5, 0], [0.5, 0]], np.diff(dec), 0) * 0.96
    # le même dessin à l'échelle réelle, tourné de 0, 90 et 225 degrés dans l'image du personnage
    a = np.radians([0, 90, 225])
    affines = np.stack([np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])[..., k] for k in range(3)])
    ilot = np.repeat(np.arange(3), np.diff(dec))
    morceaux = [details.pose((v[ilot == k] @ [[1, 0], [0.3, 0.2], [0, 1]]), np.zeros((ilot == k).sum(), int), affines[k:k + 1], m)
                for k, m in enumerate(("toile", "fer", "cendre"))]
    uv2, couleur = (np.concatenate(x) for x in zip(*morceaux))
    os_ = np.zeros((len(v), 4), int)
    w = np.zeros((len(v), 4))
    buste = np.arange(dec[1])
    k = np.clip((v[buste, 2] - 80) / 40, 0, 1)
    os_[buste, 0], os_[buste, 1] = noms_os.index("bassin"), noms_os.index("buste")
    w[buste, 0], w[buste, 1] = 1 - k, k
    os_[dec[1]:dec[2], 0], w[dec[1]:dec[2], 0] = noms_os.index("bras"), 1
    os_[dec[2]:, 0], w[dec[2]:, 0] = noms_os.index("bassin"), 1
    return Assemblage(v=v, n=n, uv=uv, t=t, matiere=np.array([0, 1, 1])[piece], piece=piece, zone=np.zeros(len(t), int), os=os_, w=w,
                      noms=["buste", "bras", "boucle_1"], jeux=["corps", "armure"], noms_os=noms_os, uv2=uv2, couleur=couleur)
