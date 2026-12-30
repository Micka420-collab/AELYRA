# SPDX-License-Identifier: GPL-3.0-or-later
"""Monte en Blender tout ou partie d'un donjon assemblé : mêmes maillages, mêmes matières, mêmes lumières que la livraison."""
from __future__ import annotations

import numpy as np

from . import rendu as B
from .ambiances import ambiance

PLAFONDS = ("voute_", "nervure_", "clef", "arc_couloir", "suspension", "_fuseau_", "_oculus", "tympan", "voute_percee", "puits_echelle", "paroi_haute", "chaines_pendantes", "jour_", "roche_")
PROFILS = {"faible": 0, "moyen": 1, "eleve": 2, "ultra": 3}


def voisins(D, lieu, pas=1):
    """Le lieu et ceux qu'une ouverture relie à lui, jusqu'à `pas` ouvertures."""
    liens = {}
    for l in D.plan.liens:
        if l.chemin:
            c = f"c{l.id}"
            for p in (l.a, l.b):
                liens.setdefault(c, set()).add(f"p{p}")
                liens.setdefault(f"p{p}", set()).add(c)
    vus, bord = {lieu}, {lieu}
    for _ in range(pas):
        bord = {v for b in bord for v in liens.get(b, ())} - vus
        vus |= bord
    return vus


def niveau(d, taille=1.0):
    """Niveau de détail d'un module vu à `d` mètres, pour les images : près = tout."""
    return 0 if d < 16 else 1 if d < 34 else 2 if d < 70 else 3


def pose_lieux(D, lieux, dossier, oeil=None, sauf=(), profil="ultra", detail=None, lumieres=True, roles=None, coupe=None, sans_ombre=False):
    """Pose les instances des lieux demandés. `roles` : {rôle: matrice} pour montrer une porte ouverte ou un levier baissé."""
    import bpy
    cache, n = {}, 0
    for q in D.poses:
        if q.lieu not in lieux or any(s in q.module for s in sauf):
            continue
        m = q.m
        if roles and q.role in roles:
            if roles[q.role] is None:
                continue
            m = m @ roles[q.role]
        d = detail if detail is not None else niveau(np.linalg.norm(m[:3, 3] - oeil)) if oeil is not None else 1
        cle = (q.module, d)
        if cle not in cache:
            ma = D.modules[q.module].maille(d)
            if coupe:
                ma = coupe(q.module, ma)
            cache[cle] = B.en_blender(f"{q.module}_{d}", ma, dossier) if ma is not None and ma.triangles else None
        if cache[cle] is None:
            continue
        o = B.objet(q.module, cache[cle], m, *q.vie[:3], seve_=q.vie[3])
        if q.module.startswith("jour_"):                     # le ciel éclaire la vue, pas la pièce : son projecteur passe au travers
            o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
        n += 1
    k = 0
    if lumieres:
        for l in D.lumieres:
            if l.lieu in lieux and l.priorite <= PROFILS[profil]:
                o = B.lampe(l.genre, l.p, l.watts, l.couleur, l.rayon, l.vers, l.angle, l.fondu, l.appoint)
                k += 1
    tris = sum(len(o.data.polygons) for o in bpy.context.scene.objects if o.type == "MESH")
    return dict(instances=n, lumieres=k, triangles=tris, modules=len(cache))


def atmosphere(D, centre, taille, densite=None, fond=None):
    a = ambiance(D.plan.theme)
    B.ciel(a.fond if fond is None else fond, 1.0)
    if densite != 0:
        B.brume(centre, taille, a.densite if densite is None else densite, a.brume)
