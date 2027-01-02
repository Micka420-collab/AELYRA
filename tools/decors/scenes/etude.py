# SPDX-License-Identifier: GPL-3.0-or-later
"""Un objet du lot dans la lumière du quai : planches, bordure de pierre, pavés, soleil bas et brume. Sert à juger une matière comme le joueur la verra.

    python -m decors.scenes.etude --textures DOSSIER --sortie image.png echoppe:saline [treuil@2.4,-1.2,0,30 ...]
"""
from __future__ import annotations

import argparse
import math
import time
from pathlib import Path

import numpy as np

from .. import rendu as R
from ..catalogue import charge, fabrique
from ..matieres import planches
from ..ornements import Orneur
from . import doublures as D


def lames_du_pont(xs, ys, r, pas=0.279, solive=0.60):
    """Places des lames : des rangs le long de X, coupés droit sur les solives, jamais deux joints voisins l'un à côté de l'autre.

    Rend (variante, rang, x, y, cap)."""
    longues, n = {6: [f"longue_{c}" for c in "abcde"], 4: ["moyenne_a", "moyenne_b"], 2: ["courte"]}, round((xs[1] - xs[0]) / solive)
    places, avant = [], set()
    for j, y in enumerate(np.arange(ys[1] - pas / 2, ys[0], -pas)):
        for _ in range(60):                                                     # un tirage, refait tant qu'un joint tombe à côté d'un joint du rang d'avant
            k, suite = 0, []
            while k < n:
                c = [q for q in (6, 6, 6, 4, 2) if q <= n - k and n - k - q != 1]
                q = int(r.choice(c)) if c else n - k
                suite.append((k, q))
                k += q
            joints = {a for a, _ in suite if a}
            if not joints & avant:
                break
        avant = joints
        places += [(str(r.choice(longues[q])), j, xs[0] + solive * (a + q / 2), float(y), 180 * int(r.integers(2))) for a, q in suite]
    return places


def sol(A, mats, graine=4):
    """Le pont du quai jusqu'à la bordure, puis la rue pavée."""
    r = np.random.default_rng(graine)
    lames = {v: fabrique("lame_pont", v).m for v in charge()["lame_pont"].variantes}
    for v, k, x, y, cap in lames_du_pont((-9.6, 9.6), (-2.17, 2.9), r):
        o = R.objet(f"lame_{v}", lames[v], mats, (x, y, r.normal(0, 0.0012)), cap, pose=False)
        o.rotation_euler[0] = r.normal(0, 0.004)
    b = [A.bloc(0.94, 0.34, 0.30, 0.028, teinte=A.u(), bossue=1.3).masque(1, A.u(0, 0.25)) for _ in range(5)]
    for x in np.arange(-9.6, 9.6, 0.955):
        R.objet("bordure", b[int(r.integers(5))], mats, (x, -2.345 + r.normal(0, 0.005), -0.225 + r.normal(0, 0.006)), 180 * int(r.integers(2)))
    q = [A.bloc(0.395, 0.262, 0.16, 0.022, teinte=A.u(), bossue=1.3).masque(1, A.u(0, 0.30) * (A.u() < 0.5)) for _ in range(12)]
    for j, y in enumerate(np.arange(-2.66, -7.6, -0.274)):
        for x in np.arange(-9.5 + 0.205 * (j % 2), 9.5, 0.408):
            o = R.objet("pave", q[int(r.integers(12))], mats, (x + r.normal(0, 0.004), y + r.normal(0, 0.004), -0.172 + r.normal(0, 0.005)), 180 * int(r.integers(2)) + r.normal(0, 0.8))
            o.rotation_euler[0], o.rotation_euler[1] = r.normal(0, 0.010), r.normal(0, 0.010)
    D.maille("terre", [(-60, -60, -0.10), (60, -60, -0.10), (60, 60, -0.10), (-60, 60, -0.10)], [(0, 1, 2, 3)], D.matiere("joint", (0.030, 0.025, 0.019), 0.95))


def lumiere(hauteur=17.0, cap=-63.0, force=8.5):
    """Soleil du matin, bas et de côté ; `cap` : d'où il vient, 0 = derrière l'objet (+Y), sens horaire vu du ciel."""
    from mathutils import Vector
    h, a = math.radians(hauteur), math.radians(cap)
    v = np.array([math.cos(h) * math.sin(a), math.cos(h) * math.cos(a), math.sin(h)])
    D.ciel_couchant(v, chaud=(1.0, 0.62, 0.34), horizon=(0.66, 0.62, 0.60), milieu=(0.46, 0.52, 0.60), haut=(0.20, 0.30, 0.44), force=0.85)
    o = R.soleil(hauteur, 0, force, (1.0, 0.74, 0.48), 0.9)
    o.rotation_euler = Vector(v).to_track_quat("Z", "Y").to_euler()
    return v


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("objets", nargs="+")
    a.add_argument("--textures", type=Path, required=True)
    a.add_argument("--sortie", type=Path, required=True)
    a.add_argument("--taille", default="1280x860")
    a.add_argument("--echantillons", type=int, default=24)
    a.add_argument("--oeil", default="3.4,-2.5,1.65")
    a.add_argument("--vers", default="0.2,-0.4,1.05")
    a.add_argument("--focale", type=float, default=32)
    a.add_argument("--exposition", type=float, default=0.25)
    a.add_argument("--soleil", default="17,-63")
    a.add_argument("--brume", type=float, default=0.0)
    a.add_argument("--fils", type=int, default=4)
    a.add_argument("--nu", action="store_true", help="sans sol")
    a.add_argument("--gris", action="store_true", help="tout en argile grise : on ne juge plus que la forme")
    a.add_argument("--vue", action="append", default=[], help="nom|œil|vers|focale[|exposition] : plusieurs images d'une même scène, nommées <sortie>-<nom>.png")
    q = a.parse_args(argv)
    v3 = lambda s: tuple(float(x) for x in s.split(","))
    t0 = time.time()
    R.neuf()
    mats = R.materiaux(q.textures)
    import bpy
    sc = bpy.context.scene
    sc.render.threads_mode, sc.render.threads = "FIXED", q.fils
    for i, nom in enumerate(q.objets):
        nom, _, lieu = nom.partition("@")
        cle, _, v = nom.partition(":")
        garnie, v = v.endswith("+"), v.rstrip("+")              # « jardiniere_pierre:grande+ » : plantée
        x, y, z, cap = (*v3(lieu), 0, 0, 0, 0)[:4] if lieu else (0, 0, 0, 0)
        if cle == "tonneau":                                    # doublure : le vrai est à la Maison Sauge
            R.objet(f"tonneau_{i}", D.tonneau(Orneur(planches(), i)), mats, (x, y, z), cap)
            continue
        p = fabrique(cle, v or None)
        R.objet(f"{cle}_{v}_{i}", p.m, mats, (x, y, z), cap, pose=not p.pendu)
        c, s = math.cos(math.radians(cap)), math.sin(math.radians(cap))
        for f in p.feux:
            o = f["position"]
            R.point((x + c * o[0] - s * o[1], y + s * o[0] + c * o[1], z + o[2]), 26 * f["force"], f["couleur"], 0.045)
        if garnie:
            from .jardinieres import places
            for k, a, px, py, pz, pc, e in places(v):
                R.objet(f"{k}_{a}", fabrique(k, a).m if f"{k}_{a}" not in bpy.data.meshes else None, mats, (x + c * px - s * py, y + s * px + c * py, z + pz), cap + pc, e, pose=False)
        print(nom, len(p.m.t), "triangles", flush=True)
    if not q.nu:
        sol(Orneur(planches(), 7), mats)
    lumiere(*v3(q.soleil))
    if q.gris:
        bpy.context.view_layer.material_override = D.matiere("argile", (0.30, 0.30, 0.30), 0.75)
    l, h = map(int, q.taille.split("x"))
    vues = [(x + "|||")[:len(x) + 3].split("|") for x in q.vue] or [["", q.oeil, q.vers, str(q.focale), ""]]
    for nom, oeil, vers, focale, expo, *_ in vues:
        R.camera(v3(oeil), v3(vers), float(focale))
        f = q.sortie if not nom else q.sortie.with_name(f"{q.sortie.stem}-{nom}.png")
        R.tire(f, (l, h), q.echantillons, float(expo) if expo else q.exposition)
        R.halo(f, 0.35)
        if q.brume:
            z = f.with_suffix(".prof.png")
            D.distances(z, (l, h), 120.0)
            D.brume(f, z, f, 120.0, densite=q.brume, depart=6.0)
        print(f"{f.name} {time.time() - t0:.0f} s", flush=True)
    print(f"{time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
