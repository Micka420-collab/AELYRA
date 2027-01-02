"""Contrôle des pièces qui se traversent, flottent, percent une toile ou clignotent, sur un donjon ou une entrée tout montés.

Le calcul appartient à l'outil de relecture commun du projet (`montage.py`, essayé par `essai_montage.py`). Ce fichier lui traduit nos poses : il dit
ce qui porte, ce qui pend, ce qui coule, et pour chaque rencontre voulue, pourquoi elle l'est. Rien n'est excusé sans raison écrite ici.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import numpy as np

OUTIL = Path(os.environ.get("AELYRA_MONTAGE", "/mnt/project-files/revue-details/outils"))
# ce qui porte : les pièces s'y posent, s'y appuient ou s'y scellent
PORTE = ("sol", "mur", "voute", "nervure", "cote", "arc_", "chambranle", "fuseau", "oculus", "medaillon", "embrasure", "baie", "gouffre", "roche", "paroi", "rebord", "volee", "tournant", "pilier",
         "cercle", "socle", "puits", "clef", "vantail", "cadran", "caniveau", "dalle_de_faction", "traces", "pied_de_mur", "gravats")
COULE = ("cascade", "eau", "jour_", "embruns", "poste_lueur", "flaque")
FLUIDES = ("Eau", "Cascade", "Jour", "Seve", "Lampe", "Braise")


def genre(nom):
    nu = re.sub(r"^[a-z]+\d+_", "", nom)                    # « gardien9_mur_0 » est un mur
    return "fluide" if nu.startswith(COULE) else "structure" if nu.startswith(PORTE) else "objet"


def outil():
    if not (OUTIL / "montage.py").is_file():
        raise FileNotFoundError(f"montage.py est introuvable dans {OUTIL} ; indiquez son dossier dans AELYRA_MONTAGE")
    if str(OUTIL) not in sys.path:
        sys.path.insert(0, str(OUTIL))
    import montage
    return montage


def poses(D, lieux=None, detail=1, absents=True, sauf=()):
    """Les poses d'un donjon assemblé, pour l'outil. `lieux` : "p20", "c12"… ; tout sinon."""
    M = outil()
    caches = {x.id for x in D.mobiles if x.course.get("avant") is False} if absents else set()
    maille, sortie = {}, []
    for q in D.poses:
        if (lieux is not None and q.lieu not in lieux) or q.role in caches or any(s in q.module for s in sauf):
            continue
        if q.module not in maille:
            maille[q.module] = D.modules[q.module].maille(detail)
        m = maille[q.module]
        if m is None or not m.triangles:
            continue
        sortie.append(M.Pose.de_maille(q.module, m, q.m, genre(q.module)))
    return sortie


def controle(P, sol=None, travaux=4):
    """(constats des objets, constats de la scène)"""
    return outil().controle_tout(P, travaux=travaux, sol=sol, fluides=FLUIDES)
