"""Une petite bête inventée pour les essais : une goutte à corne sur deux pieds, faite en quelques secondes.

Elle emprunte les règles du Crabe de quille : ses deux attaques, sa vitesse, ses budgets. Elle passe par toute la chaîne,
de la sculpture aux fichiers, sans rien simuler ; seule sa forme est simple.
"""
from __future__ import annotations

import numpy as np

from creatures import betes as B
from creatures import mouvement as Mv
from creatures import regles as R
from creatures import sculpture as S
from creatures.arthropode import Ossature
from creatures.montage import Montage, Recette
from creatures.prises import Prise
from creatures.teinte import Livree

ID = "keel_crab"
CORNE = (18.0, 0.0, 6.0)                                 # dans le repère du corps
PIED = np.array([0.0, 0.0, -6.0])                        # bout du pied dans le repère de sa patte
FLANC, DESSOUS, CORNU = ((0.05, 0.20, 0.18), (0.20, 0.45, 0.40)), ((0.30, 0.25, 0.15), (0.70, 0.62, 0.45)), ((0.08, 0.05, 0.03), (0.35, 0.25, 0.15))
LIVREE = Livree("Peinture", FLANC, DESSOUS, CORNU)
GARANCE = Livree("Garance", ((0.16, 0.02, 0.02), (0.55, 0.10, 0.07)), ((0.20, 0.22, 0.25), (0.55, 0.60, 0.66)), ((0.02, 0.02, 0.03), (0.20, 0.20, 0.24)))


def corps(p):
    return S.fond(S.boule(p, (0, 0, 0), 10), S.capsule(p, (0, 0, 0), CORNE, 4, 1.5), 3)


def patte(p):
    return S.capsule(p, (0, 0, 0.5), (0, 0, -4.5), 2.0, 1.5)


def ossature(age="adult"):
    sq = Ossature("essai").ajoute("racine", None, (0, 0, 0)).ajoute("corps", "racine", (0, 0, 15))
    return sq.ajoute("patte_g", "corps", (0, 6, 6)).ajoute("patte_d", "corps", (0, -6, 6))


def _faces(c, n):
    return (n[:, 1] < 0).astype(int)


def recettes(age="adult"):
    return {"coque": Recette(corps, (-14, -14, -14), (24, 14, 14), 0.8, 500, _faces, "peau", densite=0.6),
            "pied": Recette(patte, (-3, -3, -7), (3, 3, 3.5), 0.4, 80, _faces, "corne")}


def monte(age="adult", processus=1, dossier=None):
    m = Montage("goutte", ossature(age), recettes(age), dossier).realise(processus)
    m.pose("coque", "corps")
    m.pose("pied", ["patte_g", "patte_d"])
    m.ombre_locale("coque", "corps")
    m.ombre_locale("pied", "patte_g", voisins=[("coque", "corps")])
    return m.verifie()


def _peau(c, rivets=None):
    """Un flanc, un dessous plus clair, des arêtes usées et de la crasse : assez pour qu'un masque ait à suivre quelque chose."""
    from personnages.matieres import Couche, melange, salit
    k = Couche(c, melange(*FLANC, 0.5 + 0.8 * c.bruit(6.0, 3, 1)), 0.5, 0.0)
    k.pose(0.9 * (c.haut < -0.2), melange(*DESSOUS, 0.5 + 0.8 * c.bruit(5.0, 3, 2)), 0.6)
    k.pose(0.7 * c.vif, (0.42, 0.38, 0.33), 0.4)
    return salit(k, 0.6).multiplie(0.9 + 0.1 * c.haut)


def _corne(c, rivets=None):
    from personnages.matieres import Couche, melange
    return Couche(c, melange(*CORNU, 0.5 + 0.8 * c.bruit(2.0, 3, 3)), 0.7, 0.0)


def peintres(age="adult"):
    return {"goutte_peau": _peau, "goutte_corne": _corne}


def teintes(age="adult"):
    import sys
    ici = sys.modules[__name__]
    return {"flanc": [(ici, "FLANC")], "dessous": [(ici, "DESSOUS")], "corne": [(ici, "CORNU")]}


def _poses(n, bas=None, nez=None, pieds=None):
    """`bas` : descente du corps ; `nez` : piqué, en degrés ; `pieds` : place du bout de chaque pied, image par image."""
    sq = ossature()
    p, r = Mv.Pantin(sq), []
    for i in range(n):
        m = Mv.pose4(Mv.assiette(0, 0 if nez is None else nez[i], 0), (0, 0, 15 - (0 if bas is None else bas[i])))
        r.append(p.pose(mondes={"corps": m, **({} if pieds is None else {o: Mv.pose4(np.eye(3), x[i] - PIED) for o, x in pieds.items()})}))
    return r


def gestes(age="adult"):
    """Bâtis sur les tables du jeu : si une règle change, ceux-ci suivent, et seule la vraie bête est refusée."""
    c, r = R.lit(ID), {}
    for a in c.attaques.values():
        t = Mv.instants(round(a.duree, 6), 60)
        k = Mv.joue(t, (0, 0), (a.preparation, 1, "claque"), (a.duree, 0))
        prep = (max(a.preparation - 0.25, 0.0), a.preparation)
        lueur = ((0.0, 1.0), (a.preparation, 3.0), (round(a.duree, 6), 1.0))
        if a.forme == "around":
            r[a.id] = Mv.Geste(a.id, _poses(len(t), bas=6 * k, nez=25 * k), 60, contacts=(a.preparation,), frappe=("corne",), lueur=lueur)
        else:
            r[a.id] = Mv.Geste(a.id, _poses(len(t), nez=10 * k), 60, contacts=(a.preparation,), frappe=("corne",), fenetre=(prep[0], a.preparation), lueur=lueur,
                               bond=(*prep, a.portee - 20))
    t = Mv.instants(0.4, 60, boucle=True)
    pieds, appuis = {}, {}
    for o, y, d in (("patte_g", 6.0, 0.0), ("patte_d", -6.0, 0.5)):
        x, z, pose = Mv.pas(t / 0.4 + d, 0.25, c.vitesse * 0.4 * 0.25, 5.0)
        pieds[o], appuis[o] = np.column_stack([x, np.full(len(t), y), z]), pose
    r["course"] = Mv.Geste("course", _poses(len(t), pieds=pieds), 60, boucle=True, vitesse=c.vitesse, appuis=appuis)
    t = Mv.instants(1.0, 30, boucle=True)
    r["attente"] = Mv.Geste("attente", _poses(len(t), bas=0.5 - 0.5 * np.cos(2 * np.pi * t)), 30, boucle=True)
    return r


def prises(age="adult"):
    return {p.nom: p for p in (Prise("corne", "corps", (CORNE[0] + 1.4, 0.0, CORNE[2]), role="bout de la corne"), Prise("dos", "corps", (0, 0, 10.0), role="dos"))}


def bete(**kw):
    return B.Bete(**{**dict(
        id=ID, fichier="Goutte", prefixe="goutte", ages={"adult": B.Age("adult", "Goutte", 1.0, 1000)}, ossature=ossature, recettes=recettes, monte=monte, peintres=peintres,
        gestes=gestes, prises=prises, bouts=lambda age: {"patte_g": PIED, "patte_d": PIED}, libres=("racine", "corps", "patte_g", "patte_d"), parts=(0.45, 0.25, 0.12),
        livrees=lambda age: {"base": LIVREE, "garance": GARANCE}, teintes=teintes, surcouches={"pearl": B.Surcouche("nacré", "Nacre", 0.45, irise=0.35)}), **kw})
