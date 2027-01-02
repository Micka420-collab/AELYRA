"""Les cinq planches partagées par tous les décors, et leur mise en images.

    python -m decors.matieres --sortie DOSSIER --taille 2048

Cinq planches pour un quartier entier : c'est ce qui garde le détail d'une image 4K sans remplir la mémoire de la
carte graphique. Bois et Terre gardent une lueur dans l'alpha, Etoffe une opacité.
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .planche import MARGE, Planche

ARDOISES = ("ardoise1", "ardoise2")


def planches() -> dict:
    b = Planche("Bois", 3.0)
    for n, h in (("large1", 0.24), ("large2", 0.23), ("moyen1", 0.17), ("moyen2", 0.17), ("moyen3", 0.16), ("moyen4", 0.15),
                 ("etroit1", 0.10), ("etroit2", 0.10), ("etroit3", 0.085), ("peint1", 0.17), ("peint2", 0.17),
                 ("equarri1", 0.15), ("equarri2", 0.14), ("chant1", 0.045), ("chant2", 0.040), ("chant3", 0.045), ("fut1", 0.40)):
        b.bande(n, h)
    for n, l, h in (("bout_rond1", 0.20, 0.20), ("bout_rond2", 0.14, 0.14), ("bout_carre1", 0.16, 0.16), ("bout_plat1", 0.26, 0.055), ("bout_plat2", 0.22, 0.05)):
        b.piece(n, l, h)
    b.bande("frise_b1", 0.080)
    m = Planche("Metal", 1.5)
    for n, h in (("feuillard_c1", 0.050), ("feuillard_c2", 0.070), ("feuillard_f1", 0.050), ("feuillard_f2", 0.034), ("jonc_c1", 0.060), ("jonc_f1", 0.060),
                 ("tole_c1", 0.200), ("tole_f1", 0.160), ("fonte_c1", 0.200)):
        m.bande(n, h)
    for n, l, h in (("embleme", 0.30, 0.30), ("ecaille_c1", 0.30, 0.30), ("ecaille_c2", 0.24, 0.24), ("tete_c1", 0.03, 0.03), ("tete_c2", 0.03, 0.03), ("tete_f1", 0.03, 0.03), ("tete_f2", 0.03, 0.03), ("medaillon_c1", 0.13, 0.13), ("plaque_c1", 0.24, 0.14), ("tete_r1", 0.03, 0.03), ("tete_r2", 0.03, 0.03)):
        m.piece(n, l, h)
    for n, h in (("frise_c1", 0.055), ("frise_c2", 0.030), ("tole_n1", 0.120)):
        m.bande(n, h)
    e = Planche("Etoffe", 1.5)
    for n, h in (("corde1", 0.122), ("corde2", 0.080), ("corde3", 0.080), ("toron1", 0.080), ("filin1", 0.042), ("indigo1", 0.250), ("ivoire1", 0.250), ("garance1", 0.170), ("jute1", 0.120), ("filet1", 0.100), ("cuir1", 0.050)):
        e.bande(n, h)
    for n, l, h in (("bout_corde1", 0.05, 0.05), ("bout_corde2", 0.05, 0.05), ("broderie1", 1.30, 0.030)):
        e.piece(n, l, h)
    t = Planche("Terre", 2.4)
    for n, h in (("bloc1", 0.50), ("bloc2", 0.30), ("seve1", 0.10), ("osier1", 0.16), ("liege1", 0.06), ("cire1", 0.05), ("ecorce1", 0.08)):
        t.bande(n, h)
    for n, l, h in (("vernis_vert", 0.56, 0.42), ("vernis_bleu", 0.56, 0.42), ("terre_cuite", 0.56, 0.42), ("ecaille1", 0.42, 0.42), ("vitre1", 0.25, 0.40),
                    ("ecaille2", 0.36, 0.36), ("ecaille3", 0.30, 0.36), ("poisson1", 0.22, 0.32), ("coquille1", 0.22, 0.32), ("lueur1", 0.22, 0.32), ("flamme1", 0.22, 0.32),
                    ("ardoise1", 0.36, 0.26), ("ardoise2", 0.36, 0.26), ("papier1", 0.20, 0.27), ("papier2", 0.20, 0.27), ("papier3", 0.32, 0.26), ("papier4", 0.14, 0.19), ("etiquette1", 0.085, 0.045),
                    ("carreau1", 0.13, 0.13), ("carreau2", 0.13, 0.13), ("carreau3", 0.13, 0.13), ("carreau4", 0.13, 0.13), ("sel1", 0.30, 0.26), ("frise_p1", 0.54, 0.115)):
        t.piece(n, l, h)
    w = Planche("Vivant", 1.5)
    for n, l, h in (("mousse_pend1", 0.34, 0.44), ("mousse_pend2", 0.34, 0.44), ("algue1", 0.17, 0.44), ("algue2", 0.17, 0.44), ("coulure_c", 0.16, 0.44), ("coulure_f", 0.16, 0.44),
                    ("feuilles_sol", 0.42, 0.42), ("fissures", 0.42, 0.42), ("flaque", 0.42, 0.42), ("pas_mouille", 0.105, 0.26),
                    ("marelle", 0.92, 0.30), ("coquillages", 0.30, 0.22), ("ecailles_poisson", 0.24, 0.22),
                    ("feuille1", 0.10, 0.10), ("feuille2", 0.10, 0.10), ("feuille3", 0.10, 0.10), ("mot_lisane", 0.22, 0.055), ("mot_neria", 0.20, 0.05), ("mot_pas_touche", 0.21, 0.075),
                    ("mot_odrel", 0.105, 0.045), ("mot_kb", 0.105, 0.055), ("mot_celes", 0.095, 0.045),
                    ("caisse_disparue", 0.26, 0.19), ("toile_araignee", 0.16, 0.16), ("graisse", 0.24, 0.12), ("feuille4", 0.10, 0.10), ("feuille5", 0.10, 0.10), ("plume", 0.045, 0.17), ("fiente", 0.10, 0.12),
                    ("pattes", 0.12, 0.07), ("cire_gouttes", 0.12, 0.07), ("rond_tasse", 0.085, 0.085), ("pied_nu", 0.075, 0.16)):
        w.piece(n, l, h)
    j = Planche("Jardin", 1.6)
    for n, h in (("humus1", 0.320), ("mousse1", 0.180), ("granit1", 0.200), ("tige1", 0.024), ("tige2", 0.020), ("baguette1", 0.060), ("baguette2", 0.060)):
        j.bande(n, h)
    for n, l, h in (("lame1", 0.62, 0.045), ("lame2", 0.62, 0.045), ("spathe1", 0.16, 0.045), ("etamine1", 0.14, 0.010),
                    ("lame3", 0.62, 0.045), ("lame4", 0.62, 0.045), ("bouton1", 0.15, 0.045), ("bouton2", 0.15, 0.045),
                    ("lis1", 0.62, 0.030), ("lis2", 0.62, 0.030), ("crete1", 0.10, 0.030), ("paille1", 0.62, 0.028), ("brin1", 0.62, 0.014), ("brin2", 0.62, 0.014),
                    ("sepale1", 0.20, 0.160), ("sepale2", 0.20, 0.160), ("petale1", 0.18, 0.150), ("petale2", 0.18, 0.150), ("tepale1", 0.20, 0.080), ("tepale2", 0.20, 0.080), ("tepale3", 0.20, 0.080), ("fane1", 0.18, 0.090), ("fane2", 0.18, 0.090)):
        j.piece(n, l, h)
    j.bande("gres1", 0.220)
    return {p.nom: p for p in (b, m, e, t, w, j)}


FERMES = {"humus1", "mousse1", "granit1", "gres1", "tige1", "tige2", "baguette1", "baguette2", "bloc1", "bloc2", "fut1", "jonc_c1", "jonc_f1", "corde1", "corde2", "corde3", "toron1", "filin1", "jute1", "filet1"}   # zones qui font un tour complet


def peintre(nom):
    """Pour chaque zone : la fonction qui la peint et ses réglages."""
    from . import bois as B, dessins as D, etoffe as E, metal as M, pierre as P, vegetal as G, vivant as V
    from .peinture import coul
    f = {
        "large1": (B.face, 11, dict(coeur=0.45, gris=0.30, noeuds=2, branches=((0.62, 0.134, 0.066), (2.17, 0.100, 0.074)))), "large2": (B.face, 12, dict(coeur=1.25, gris=0.42, noeuds=2)),
        "moyen1": (B.face, 13, dict(coeur=0.35, gris=0.30, noeuds=3)), "moyen2": (B.face, 14, dict(coeur=-0.35, gris=0.70, noeuds=2)),
        "moyen3": (B.face, 15, dict(coeur=0.65, gris=0.50, noeuds=4, ton=0.86)), "moyen4": (B.face, 16, dict(coeur=1.5, gris=0.25, noeuds=2, teinte=(1.08, 0.93, 0.82))),
        "etroit1": (B.face, 17, dict(coeur=0.5, gris=0.40, noeuds=2, n_fentes=16)), "etroit2": (B.face, 18, dict(coeur=-0.8, gris=0.65, noeuds=1, n_fentes=16)),
        "etroit3": (B.face, 19, dict(coeur=1.4, gris=0.30, noeuds=2, n_fentes=14, ton=0.84)),
        "peint1": (B.face, 20, dict(coeur=0.6, gris=0.55, noeuds=2, peinture=(0.026, 0.038, 0.074), ecaille=0.20)),
        "peint2": (B.face, 21, dict(coeur=1.2, gris=0.55, noeuds=2, peinture=(0.420, 0.360, 0.245), ecaille=0.24)),
        "equarri1": (B.face, 22, dict(coeur=0.5, gris=0.48, noeuds=3, taille_main=1.7, n_fentes=34, ton=0.82)), "equarri2": (B.face, 23, dict(coeur=1.1, gris=0.58, noeuds=3, taille_main=1.6, n_fentes=34, ton=0.78)),
        "chant1": (B.face, 24, dict(coeur=0.5, gris=0.5, noeuds=1, n_fentes=10, taille_main=0.2)), "chant2": (B.face, 25, dict(coeur=2.0, gris=0.4, noeuds=0, n_fentes=8, taille_main=0.2, ton=0.9)),
        "chant3": (B.face, 26, dict(coeur=-1.0, gris=0.6, noeuds=1, n_fentes=10, taille_main=0.2)),
        "fut1": (B.fut, 27, dict(gris=0.52, ton=0.92)),
        "bout_rond1": (B.bout, 28, dict(rond=True)), "bout_rond2": (B.bout, 29, dict(rond=True, gris=0.7)), "bout_carre1": (B.bout, 30, dict(rond=False)),
        "bout_plat1": (B.bout, 31, dict(rond=False)), "bout_plat2": (B.bout, 32, dict(rond=False, gris=0.7)),
        "feuillard_c1": (M.feuillard, 41, {}), "feuillard_c2": (M.feuillard, 42, {}), "feuillard_f1": (M.feuillard, 43, dict(sorte="fer")), "feuillard_f2": (M.feuillard, 44, dict(sorte="fer")),
        "jonc_c1": (M.jonc, 45, {}), "jonc_f1": (M.jonc, 46, dict(sorte="fer")), "tole_c1": (M.tole, 47, {}), "tole_f1": (M.tole, 48, dict(sorte="fer")), "tole_n1": (M.noirci, 50, {}), "fonte_c1": (M.fonte, 49, {}),
        "embleme": (M.embleme, 50, {}), "ecaille_c1": (M.ecaille_battue, 51, {}), "ecaille_c2": (M.ecaille_battue, 52, dict(patine=0.45)),
        "tete_c1": (M.tete, 53, {}), "tete_c2": (M.tete, 54, {}), "tete_f1": (M.tete, 55, dict(sorte="fer")), "tete_f2": (M.tete, 56, dict(sorte="fer")), "tete_r1": (M.tete_rongee, 57, {}), "tete_r2": (M.tete_rongee, 58, {}),
        "frise_c1": (M.frise, 57, {}), "frise_c2": (M.frise, 58, dict(dessin="godrons")), "medaillon_c1": (M.medaillon, 59, {}),
        "plaque_c1": (M.plaque, 60, dict(lignes=(("Rendez au quai", 0.026, 0.046, 0.022), ("ce que la marée", 0.026, 0.080, 0.022), ("vous a prêté.", 0.026, 0.114, 0.022)))),
        "frise_b1": (B.face, 157, dict(coeur=0.7, gris=0.45, noeuds=2, peinture=(0.022, 0.034, 0.070), ecaille=0.16, taille_main=0.15, motif=B.frise_marees)), "sel1": (P.sel, 158, {}), "frise_p1": (P.calcaire, 159, dict(ton=0.96, taille=0.25, use=0.35, trous=0.3, fissure=0.0, sculpte=P.frise_vagues)),
        "corde1": (E.corde, 61, dict(tours=11, gris=0.15)), "corde2": (E.corde, 62, dict(tours=17, gris=0.62, vert=0.30, ton=0.88)), "corde3": (E.corde, 63, dict(tours=17, gris=0.2, goudron=0.80)),
        "toron1": (E.toron, 161, {}),
        "bout_corde1": (E.bout, 143, {}), "bout_corde2": (E.bout, 155, dict(ton=0.30)), "broderie1": (E.broderie, 156, {}), "filin1": (E.corde, 64, dict(tours=30, torons=3, brins=4, gris=0.85)),
        "indigo1": (E.toile, 65, dict(couleur=E.INDIGO, couture=True)), "ivoire1": (E.toile, 66, dict(couleur=E.IVOIRE, couture=True, sel=0.1, sale=0.42)),
        "garance1": (E.toile, 67, dict(couleur=E.GARANCE, couture=True)), "jute1": (E.toile, 68, dict(couleur=E.JUTE, fil=0.0030, sel=0.15, sale=0.45, plis=0.6)),
        "filet1": (E.filet, 69, {}), "cuir1": (E.cuir, 70, {}),
        "bloc1": (P.calcaire, 81, {}), "bloc2": (P.calcaire, 82, dict(ton=0.90, eclate=1.0, taille=0.45, use=0.25, trous=0.6)), "seve1": (P.seve, 84, {}),
        "osier1": (P.osier, 85, {}), "liege1": (P.liege, 86, {}),
        "vernis_vert": (P.vernis, 87, dict(email=coul(0.070, 0.150, 0.112))), "vernis_bleu": (P.vernis, 88, dict(email=coul(0.024, 0.036, 0.088), second=coul(0.500, 0.420, 0.285))),
        "terre_cuite": (P.vernis, 89, dict(email=coul(0.300, 0.120, 0.028), bas=0.72, craquele=0.2)),
        "ecaille1": (P.ecaille, 90, {}), "ecaille2": (P.ecaille, 91, {}), "ecaille3": (P.ecaille, 92, {}), "poisson1": (V.poisson, 93, {}), "coquille1": (V.coquille, 94, {}), "lueur1": (P.lueur, 131, {}), "vitre1": (P.vitre, 160, {}), "flamme1": (P.flamme, 132, {}),
        "ardoise1": (P.ardoise, 95, dict(craie=D.ardoise_poisson)), "ardoise2": (P.ardoise, 96, dict(craie=D.ardoise_compte)),
        "mousse_pend1": (V.mousse_pend, 101, {}), "mousse_pend2": (V.mousse_pend, 102, dict(n=110)), "algue1": (V.algues, 103, {}), "algue2": (V.algues, 104, dict(sortes=("ruban", "fils", "vesicule", "ruban"))),
        "coulure_c": (V.coulure, 105, {}), "coulure_f": (V.coulure, 106, dict(teinte="fer")), "feuilles_sol": (V.feuilles_sol, 107, {}), "fissures": (V.fissures, 108, {}), "flaque": (V.flaque, 109, {}),
        "coquillages": (V.coquillages, 110, {}), "ecailles_poisson": (V.ecailles_poisson, 111, {}), "pas_mouille": (V.pas_mouille, 112, {}),
        "feuille1": (V.feuille, 113, dict(ton=0)), "feuille2": (V.feuille, 114, dict(ton=1)), "feuille3": (V.feuille, 115, dict(ton=2)), "feuille4": (V.feuille, 144, dict(ton=1, etat="dechiree")), "feuille5": (V.feuille, 145, dict(ton=2, etat="squelette")),
        "caisse_disparue": (V.caisse_disparue, 146, {}), "toile_araignee": (V.toile_araignee, 147, {}), "graisse": (V.graisse, 148, {}), "plume": (V.plume, 149, {}), "fiente": (V.fiente, 150, {}),
        "pattes": (V.pattes, 151, {}), "cire_gouttes": (V.cire_gouttes, 152, {}), "rond_tasse": (V.rond_tasse, 153, {}), "pied_nu": (V.pied_nu, 154, {}), "marelle": (V.craie, 116, dict(dessin=lambda t: V.marelle)),
        "mot_lisane": (V.gravure, 117, dict(lignes=(("Lisane et", 0.012, 0.042, 0.026, 1.0), ("moi", 0.156, 0.043, 0.026, 0.12)))),
        "mot_neria": (V.gravure, 118, dict(lignes=(("Sauf à Néria.", 0.010, 0.036, 0.020, 0.9),))), "mot_pas_touche": (V.craie, 119, dict(dessin=lambda t: V.pas_touche)),
        "mot_odrel": (V.gravure, 120, dict(lignes=(("Odrel", 0.012, 0.034, 0.024, 1.0),))), "mot_kb": (V.gravure, 121, dict(lignes=(("K", 0.016, 0.044, 0.032, 0.8), ("B", 0.062, 0.044, 0.033, 1.6)))),
        "mot_celes": (V.gravure, 122, dict(lignes=(("Céles", 0.010, 0.034, 0.022, 0.9),), gras=0.0016)),
        "papier1": (P.papier, 97, dict(encre=lambda t: D.avis(t, 1))), "papier2": (P.papier, 98, dict(encre=lambda t: D.avis(t, 2))),
        "papier3": (P.papier, 133, dict(peint=D.affiche_fete)), "papier4": (P.papier, 134, dict(encre=D.avis_grave, cachet=(0.100, 0.155, 0.017), rature=0.85)), "etiquette1": (P.papier, 135, dict(encre=D.etiquette, ton=0.9)),
        **{f"carreau{k + 1}": (P.carreau, 136 + k, dict(trace=lambda t, k=k: D.faience(t, k))) for k in range(4)}, "cire1": (P.cire, 141, {}), "ecorce1": (P.ecorce, 142, {}),
        "baguette1": (G.baguette, 175, {}), "baguette2": (G.baguette, 176, dict(sombre=G.BRUN_S, clair=G.BRUN_C, ecorce=0.34)),
        "humus1": (G.humus, 170, {}), "mousse1": (G.mousse, 171, {}), "granit1": (G.granit, 172, {}), "gres1": (G.gres, 176, {}), "tige1": (G.tige, 173, dict(rouge=0.35)), "tige2": (G.tige, 174, dict(sombre=G.LIS_S, clair=G.LIS_C)),
        **{f"lame{k + 1}": (G.lame, 175 + k, G.cire_de_feuille(a)) for k, a in enumerate((0.10, 0.45, 0.80, 0.28))}, "lis1": (G.lame, 179, G.LIS | dict(age=0.25)), "lis2": (G.lame, 180, G.LIS | dict(age=0.70)),
        "paille1": (G.paille, 181, {}), "brin1": (G.lame, 182, G.DUNE | dict(age=0.35)), "brin2": (G.lame, 183, G.DUNE | dict(age=0.95)), "spathe1": (G.spathe, 184, {}), "etamine1": (G.etamine, 185, {}),
        "bouton1": (G.bouton, 186, {}), "bouton2": (G.bouton, 187, G.OCRE), "crete1": (G.crete, 188, {}), "sepale1": (G.sepale, 189, {}), "sepale2": (G.sepale, 190, dict(ton=0.16)), "petale1": (G.petale, 191, {}), "petale2": (G.petale, 192, dict(ton=0.14)),
        "tepale1": (G.tepale, 193, {}), "tepale2": (G.tepale, 194, dict(ton=0.12, gorge=0.8)), "tepale3": (G.tepale, 195, dict(ton=-0.12)), "fane1": (G.fane, 196, {}), "fane2": (G.fane, 197, G.OCRE_FANE),
    }
    return f[nom]


def peint(planche: str, zone: str, taille: int):
    """Peint une zone et rend ses trois morceaux d'image et son relief en millimètres, avec leur place."""
    from .peinture import normale, octets, srgb
    p = planches()[planche]
    f, graine, k = peintre(zone)
    ferme = zone in FERMES
    t = p.toile(zone, taille, graine, ferme)
    k = {a: (b(t) if callable(b) else b) for a, b in k.items()}
    c = f(t, graine, **k)
    o = c.ombre if c.ombre is not None else np.ones_like(c.relief)
    n = normale(c.relief, t.densite, ferme)
    n[..., 1] *= -1.0                                         # convention DirectX : le vert descend
    plein = lambda a: np.broadcast_to(np.asarray(a, np.float32), c.relief.shape)
    bc = np.dstack([octets(srgb(c.couleur * (0.72 + 0.28 * o)[..., None])), octets(plein(c.alpha))])
    no = octets(n * 0.5 + 0.5)
    orm = octets(np.dstack([o, plein(c.rugosite), plein(c.metal)]))
    # le relief se compte depuis la peau de la pièce : le modèle de base passe là où la matière est haute
    rel = ((c.relief - np.percentile(c.relief[::4, ::4], 80)) * 1000).astype(np.float16)
    z = p.zones[zone]
    d = taille / p.cote
    if ferme:                                                 # la marge d'une zone qui se referme, c'est l'autre bord
        m = round(MARGE * d)
        bc, no, orm, rel = (np.concatenate([a[-m:], a, a[:m]]) for a in (bc, no, orm, rel))
    x, y = (0 if z.file else round((z.x - MARGE) * d)), round((z.y - MARGE) * d)
    return x, y, bc, no, orm, rel


def _un_fil():
    """Chaque ouvrier peint sur un seul fil : ils sont déjà un par cœur."""
    import numba
    numba.set_num_threads(1)


def produit(sortie: Path, taille: int, noms=None, coeurs=None, zones=None):
    """Peint les planches demandées en parallèle et écrit Couleur, Normale (DirectX) et ORM en PNG.

    Le relief, en millimètres, part dans un fichier .npy à côté : il sert à la version haute (`haute.py`), jamais au jeu.
    """
    import cv2
    sortie.mkdir(parents=True, exist_ok=True)
    pl = planches()
    noms = noms or list(pl)
    taches = [(p, z) for p in noms for z in pl[p].zones if not zones or z in zones]
    taches.sort(key=lambda q: -pl[q[0]].zones[q[1]].h * pl[q[0]].zones[q[1]].l * (taille / pl[q[0]].cote) ** 2)
    toiles = {}
    for p in noms:
        f = [sortie / f"T_Decor_{p}_{s}.png" for s in ("Couleur", "Normale", "ORM")]
        if zones and all(q.exists() for q in f):              # reprise : on ne repeint que quelques zones
            a, b, c = (cv2.imread(str(q), cv2.IMREAD_UNCHANGED) for q in f)
            r = sortie / f"T_Decor_{p}_Relief.npy"
            toiles[p] = [cv2.cvtColor(a, cv2.COLOR_BGRA2RGBA), b[..., ::-1].copy(), c[..., ::-1].copy(), np.load(r) if r.exists() else np.zeros((taille, taille), np.float16)]
        else:
            toiles[p] = [np.zeros((taille, taille, 4), np.uint8), np.full((taille, taille, 3), (128, 128, 255), np.uint8), np.full((taille, taille, 3), (255, 200, 0), np.uint8), np.zeros((taille, taille), np.float16)]
    with ProcessPoolExecutor(coeurs or os.cpu_count(), initializer=_un_fil) as ex:
        for (p, z), (x, y, *im) in zip(taches, ex.map(peint, *zip(*[(a, b, taille) for a, b in taches]))):
            for cible, a in zip(toiles[p], im):
                h, l = min(a.shape[0], taille - y), min(a.shape[1], taille - x)
                cible[y:y + h, x:x + l] = a[:h, :l]
    for p, (bc, no, orm, rel) in toiles.items():
        np.save(sortie / f"T_Decor_{p}_Relief.npy", rel)
        cv2.imwrite(str(sortie / f"T_Decor_{p}_Couleur.png"), cv2.cvtColor(bc, cv2.COLOR_RGBA2BGRA))
        cv2.imwrite(str(sortie / f"T_Decor_{p}_Normale.png"), no[..., ::-1])
        cv2.imwrite(str(sortie / f"T_Decor_{p}_ORM.png"), orm[..., ::-1])
    (sortie / "matieres.json").write_text(json.dumps({p.nom: {"cote_m": p.cote, "zones": {z.nom: [z.x, z.y, z.l, z.h, z.file] for z in p.zones.values()}} for p in pl.values()}, ensure_ascii=False, indent=1))


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--sortie", type=Path, required=True)
    a.add_argument("--taille", type=int, default=2048, choices=(512, 1024, 2048, 4096))
    a.add_argument("--planche", action="append", choices=tuple(planches()))
    a.add_argument("--zone", action="append")
    q = a.parse_args(argv)
    produit(q.sortie, q.taille, q.planche, zones=q.zone)
    from .grain import ecrit
    ecrit(q.sortie, 1024 if q.taille >= 2048 else q.taille // 2)


if __name__ == "__main__":
    main()
