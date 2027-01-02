"""Cloches à main du Passeur de noms. Prise à l'origine, bouche à 30 cm, le battant tient la lumière."""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import sculpte as Q
from ..atelier.bruits import cellules, cretes, fbm, lisse
from ..atelier.motifs import lit
from .communs import TAU
from .forge import AMBRE, BRAISE, CORDE, CU, CU_V, CUIR_BLEU, CUIR_NOIR, FER, IV, NACRE, acier, fusee, lum, nacre_mat, ovale, queue, reperes, virole

VERS = (0.940, 0.342, 0.0)
VUE = dict(az=-70, el=6, pose=[("y", 203), (VERS, -31)], force=1.05)
OR = ("or_pale", M.orfevre, dict(graine=5))
BRONZE = ("bronze_cloche", M.bronze, dict(graine=3, oxy=0.45))
FIL_ROUGE = ("fil_rouge", M.corde, dict(graine=8, clair=(0.62, 0.050, 0.030), sombre=(0.200, 0.012, 0.010)))
#       couronne ............................................................................ lèvre
CORPS = [(0, 8.4), (2.6, 8.5), (4.5, 9.4), (5.35, 11.4), (5.75, 14.5), (6.15, 18.5), (6.9, 22.6), (8.3, 26.2), (9.9, 28.9), (10.5, 30.0, "v")]


def rayon(z, corps=CORPS):
    a = np.array([p[:2] for p in corps[1:]])
    return np.interp(z, a[:, 1], a[:, 0])


def robe(corps=CORPS, ep=0.75, relief=None, levre=0.0):
    """Paroi de cloche : le dehors, la lèvre, puis le dedans, en une seule surface fermée."""
    ext = [tuple(p) for p in corps]
    x, z = ext[-1][:2]
    inte = [(x - ep * 1.25, z + levre, "v")] + [(max(0.0, p[0] - ep * (1.0 if p[0] > 5 else 0.9)), p[1] + ep * (0.5 if p[1] > 12 else 1.0)) for p in ext[-2:1:-1]] + [(0, ext[0][1] + ep * 1.4)]
    return F.tour(ext + inte, relief=relief)


def dehors(r, z, corps=CORPS, ep=0.75):
    """Vrai sur la face extérieure seulement : la gravure ne traverse pas."""
    return r > rayon(z, corps) - ep * 0.45


def grain(graine=0, force=1.0):
    return lambda t, s, r, z: force * (0.045 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 1.6, 4, graine) - 0.035 * (1 - np.clip(cellules(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 1.5, graine + 1)[0] / 0.95, 0, 1) ** 2))


def anse(o, genre="bois", matiere=None, r=1.5, pommeau=FER, garde=FER, graine=0, bas=-7.0, haut=7.0, nom="prise", pr=None):
    """Poignée, pommeau et bague de garde."""
    fusee(o, bas, haut, r, genre, matiere, graine=graine, nom=nom, galbe=0.16, pas=1.7, k=0.88)
    queue(o, bas - 2.9, bas + 0.4, r * 1.42, 0.92, pommeau, "pommeau", profil=pr)
    if garde:
        o.ajoute("garde", F.tour([(0, haut - 0.3), (1.65, haut - 0.3, "v"), (2.3, haut + 0.25), (2.35, haut + 0.8), (1.75, haut + 1.3), (2.2, haut + 1.9, "v"), (0, haut + 2.0)]), garde, vif=40)


def battant(o, matiere, r=1.75, x=0.0, y=0.0, z=26.8, tige=FER, forme=None, nom="battant"):
    """Tige et marteau, livrés à part : les gestes les font balancer autour de leur attache."""
    a = np.array([0, 0, 10.4])
    b = np.array([x, y, z])
    o.ajoute("tige", F.tube(np.linspace(a, b, 20), 0.34), tige, vif=60, flotte=True)
    m = forme or F.tour([(0, -r * 1.05), (r * 0.62, -r * 0.92), (r, -r * 0.20), (r * 0.94, r * 0.38), (r * 0.45, r * 0.95), (0, r * 1.02)])
    o.ajoute(nom, m.matrice(F.vers(b - a), b), matiere, vif=60, flotte=True)
    return b


def fin_cloche(o, foyer=(0, 0, 26.8), **k):
    k.setdefault("axe_flottant", dict(piece="battant", avec=["tige", "cage"], centre=[0, 0, 10.4], axe=[0, 1, 0], genre="balance"))
    reperes(o, lame_talon=(0, 0, 8), lame_pointe=(0, 0, 30), foyer=foyer, **k)


def ecritures(t, r, z, z0, pas, n, graine=0, larg=0.30, prof=0.16, vides=0.30):
    """Rangs d'écriture sans lettre lisible : un trait qui monte, qui descend, qui s'interrompt entre deux noms."""
    k = np.round((z - z0) / pas)
    ok = (k >= 0) & (k < n)
    s = t * r
    y = (z - z0 - k * pas) - 0.20 * np.sin(s * 5.2 + k * 2.3) - 0.13 * np.sin(s * 11.0 + k * 4.1 + graine)
    mot = np.sin(s * 1.15 + k * 5.7 + graine) + 0.5 * np.sin(s * 2.7 + k * 3.1)
    return -prof * np.exp(-(y / (larg * 0.42)) ** 2) * ok * lisse(mot, -1 + vides * 2, -1 + vides * 2 + 0.25)


# ---- commun ---------------------------------------------------------------------------------------------------------
@recette("name_bell", 41.0, **VUE)
def name_bell(o):
    """Cloche des Noms : commune. Bronze coulé au quai, manche de bois. Trois rangs de noms, et un quatrième sur un papier.

    De loin, c'est le grand papier clair au bout d'un fil rouge qui la distingue des autres cloches."""
    g = grain(3)
    rel = lambda t, s, r, z: g(t, s, r, z) + dehors(r, z) * (ecritures(t, r, z, 15.4, 1.9, 3, 2) + 0.20 * np.exp(-((z - 12.6) / 0.24) ** 2) + 0.24 * np.exp(-((z - 24.4) / 0.28) ** 2) + 0.16 * np.exp(-((z - 25.5) / 0.20) ** 2))
    o.ajoute("robe", robe(relief=rel), BRONZE, vif=40)
    anse(o, "bois", ("manche_bois", M.bois, dict(graine=7, clair=(0.27, 0.150, 0.072), sombre=(0.085, 0.042, 0.020))), pommeau=FER, garde=FER, graine=3)
    battant(o, FER, 1.7, 1.3, -0.9, 27.4)
    # le papier noué à la garde
    def papier(u, v):
        x = 8.6 + 1.7 * v + 0.45 * np.sin(v * 4.0) - (u - 0.5) * 7.2
        return np.stack([x, -5.9 - 1.5 * v + 0.70 * np.sin(u * 3.2 + v * 2.4), 9.6 + 13.2 * v + 0.9 * (u - 0.5)], -1)
    m = F.nappe(papier, 40 if F.fin() else 2, 90 if F.fin() else 5)
    o.ajoute("papier", F.epaissit(m, 0.07), ("papier_nom", M.papier, dict(graine=4, clair=(0.80, 0.71, 0.53), sombre=(0.50, 0.38, 0.22))), vif=70)
    li = []
    for k in range(3):
        v = 0.42 + 0.15 * k
        u = np.linspace(0.16, 0.84 - 0.16 * k, 60)
        q = papier(u, np.full(60, v) + 0.022 * np.sin(u * 46 + k) + 0.014 * np.sin(u * 91))
        li.append(F.tube(q + np.array([0, -0.08, 0]), 0.17, aplati=0.6))
    if F.fin():                                       # au jeu, l'encre est dans la texture du papier
        o.ajoute("encre", F.reunit(li), ("encre_nom", M.uni, dict(couleur=(0.030, 0.018, 0.016), rug=0.7)), vif=80)
    t = np.linspace(0, TAU * 2, 160)
    o.ajoute("ficelle", F.corde(np.stack([2.45 * np.cos(t), 2.3 * np.sin(t), 7.55 + 0.9 * t / t[-1]], 1), 0.36, poils=0.05), FIL_ROUGE, vif=70)
    o.ajoute("ficelle_pend", F.corde(F.courbe([(1.3, -2.1, 8.0), (5.0, -4.9, 7.6), (8.6, -5.9, 10.3)], 50), 0.30, poils=0.05), FIL_ROUGE, vif=70)
    o.ajoute("ficelle_bouts", F.reunit([F.corde(F.courbe(c, 40), 0.27, poils=0.05) for c in ([(-0.6, -2.5, 8.1), (-2.6, -4.0, 10.6), (-3.2, -5.3, 14.2)], [(-0.4, -2.5, 8.2), (-1.0, -4.4, 9.9), (-1.1, -5.6, 12.0)])]), FIL_ROUGE, vif=70)
    fin_cloche(o, foyer=(1.3, -0.9, 27.4))


# ---- peu commun ------------------------------------------------------------------------------------------------------
def balane(r, g):
    """Balane : un petit cône à côtes, ouvert au sommet."""
    m = F.tour([(r, 0, "v"), (r * 0.80, r * 0.45), (r * 0.54, r * 0.86, "v"), (r * 0.42, r * 0.80), (r * 0.30, r * 0.30, "v"), (0, r * 0.25)], relief=lambda t, s, rr, zz: 0.11 * r * np.abs(np.sin(t * 3.5)) ** 0.5 * (s < 0.62) - 0.05 * r)
    return m.tourne("z", g.uniform(0, 90))


@recette("drowned_bell", 41.0, **VUE)
def drowned_bell(o):
    """Cloche noyée : peu commune. Remontée au filet. Elle sonne encore l'eau avant de sonner l'air."""
    g0 = grain(8, 1.4)
    fente = lambda t, r, z: np.exp(-(((t + math.pi / 2 + 0.35 + 0.05 * np.sin(z * 1.9) + 0.03 * np.sin(z * 4.7) + math.pi) % TAU - math.pi) * r / 0.24) ** 2) * lisse(z, 21.5, 24.0)
    rel = lambda t, s, r, z: g0(t, s, r, z) + dehors(r, z) * (0.24 * np.exp(-((z - 12.4) / 0.30) ** 2) + 0.20 * np.exp(-((z - 23.6) / 0.30) ** 2) - 0.10 * lisse(fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 2.2, 5, 11), 0.10, 0.34)) - 0.55 * fente(t, r, z)
    o.ajoute("robe", robe(relief=rel, ep=0.85), ("bronze_noye", M.bronze, dict(graine=9, oxy=1.15)), vif=40)
    anse(o, "corde", CORDE, r=1.55, pommeau=CU, garde=None, graine=5)
    o.ajoute("garde", F.tour([(0, 6.6), (2.0, 6.7, "v"), (2.6, 7.4), (2.5, 8.3), (1.9, 9.0), (0, 9.2)]), ("bronze_noye", M.bronze, dict(graine=9, oxy=1.15)), vif=40)
    # cercle de cuivre
    o.ajoute("cercle", F.tour([(rayon(20.0) - 0.2, 19.2, "v"), (rayon(19.4) + 0.42, 19.2, "v"), (rayon(20.6) + 0.46, 20.9, "v"), (rayon(20.6) - 0.2, 20.9, "v")], relief=lambda t, s, r, z: 0.05 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.8, 3, 3), ferme=True), CU, vif=40)
    # colonie de balanes, du côté qui touchait le fond
    g = np.random.default_rng(4)
    ba = []
    n = 26 if F.fin() or F.ecart() < 0.2 else 9
    for k in range(n):
        t = -math.pi / 2 + 0.75 + g.normal(0, 0.34)
        z = float(np.clip(g.normal(25.0, 2.0), 21.4, 29.0))
        r = float(rayon(z))
        p = float(rayon(z + 0.4) - rayon(z - 0.4)) / 0.8
        nn = np.array([math.cos(t), math.sin(t), -p])
        s = g.uniform(0.55, 1.30) * (1.25 if k < 4 else 1.0)
        ba.append(balane(s, g).matrice(F.vers(nn), (r * math.cos(t) * 0.985, r * math.sin(t) * 0.985, z)))
    o.ajoute("balanes", F.reunit(ba), ("balane", M.ivoire, dict(graine=8, clair=(0.62, 0.60, 0.54), sombre=(0.30, 0.27, 0.235))), vif=40)
    # algues : elles partent de la couronne et collent à la robe
    al = []
    for k, (t0, L, w) in enumerate(((-2.35, 17.0, 1.15), (-1.95, 13.0, 0.95), (-2.75, 21.0, 0.95), (-1.42, 9.0, 0.75), (-0.30, 15.0, 1.05), (1.4, 16.0, 1.0))):
        def algue(u, v, t0=t0, L=L, w=w, k=k):
            z = 9.6 + L * v
            t = t0 + 0.16 * np.sin(v * 7 + k) + (2 * u - 1) * w / np.maximum(4.0, rayon(z)) * np.sin(np.pi * np.clip(0.10 + v * 0.90, 0, 1)) ** 0.5
            r = rayon(np.minimum(z, 29.8)) + 0.24 + 0.26 * np.abs(np.sin(v * 9 + k + u * 2)) + 0.9 * lisse(z, 28.5, 32.0)
            return np.stack([r * np.cos(t), r * np.sin(t), z], -1)
        al.append(F.epaissit(F.nappe(algue, 16 if F.fin() else 2, 90 if F.fin() else 5), 0.10))
    o.ajoute("algues", F.reunit(al), ("algue_brune", M.feuille, dict(clair=(0.110, 0.135, 0.030), sombre=(0.030, 0.040, 0.012), luisant=0.8, graine=3)), vif=60)
    battant(o, ("fer_ronge", M.fer, dict(graine=4, rouille=1.0)), 1.8, 1.5, -0.8, 27.4, tige=("fer_ronge", M.fer, dict(graine=4, rouille=1.0)))
    fin_cloche(o, foyer=(1.5, -0.8, 27.4))


# ---- rare ---------------------------------------------------------------------------------------------------------------
@recette("registry_bell", 42.0, **VUE)
def registry_bell(o):
    """Cloche du Registre : rare. Réglée comme une page : une ligne par jour. Le pommeau est un tampon, et une ligne n'est pas encore sèche."""
    g0 = grain(12, 0.6)

    def rel(t, s, r, z):
        x = (t % (TAU / 6)) / (TAU / 6)                  # six colonnes
        lig = np.abs(((z - 13.0) / 1.32) % 1 - 0.5) * 1.32
        corps = lisse(z, 12.6, 13.0) * lisse(z, 27.0, 26.6)
        e = -0.20 * np.exp(-(lig / 0.085) ** 2) - 0.26 * np.exp(-((np.minimum(x, 1 - x) * TAU / 6 * r) / 0.12) ** 2)
        k = np.floor((z - 13.0) / 1.32)
        jour = 0.16 * np.exp(-((x - 0.13) * TAU / 6 * r / 0.26) ** 4) * (lig > 0.22)
        noms = np.sin(x * 34 + k * 2.1) + 0.6 * np.sin(x * 71 + k * 4.0)
        trait = -0.13 * np.exp(-((((z - 13.0) / 1.32) % 1 - 0.5) * 1.32 * 0 + (((z - 13.0) / 1.32) % 1 - 0.0 - 0.52) * 1.32 - 0.16 * np.sin(x * 60 + k)) ** 2 / 0.022) * (x > 0.24) * (x < 0.60 + 0.28 * np.sin(k * 3.7 + np.floor(t / (TAU / 6)) * 1.9)) * (noms > -0.9)
        return g0(t, s, r, z) + dehors(r, z) * ((e + jour * 0 + trait) * corps + 0.22 * np.exp(-((z - 11.9) / 0.26) ** 2) + 0.26 * np.exp(-((z - 27.7) / 0.30) ** 2))
    o.ajoute("robe", robe(relief=rel), ("bronze_registre", M.cuivre, dict(graine=9, oxy=0.95, use=1.0)), vif=40)
    # le manche de tampon : bois tourné, grosse tête, sceau dessous
    bois = ("bois_tampon", M.bois, dict(graine=5, clair=(0.120, 0.055, 0.032), sombre=(0.036, 0.015, 0.011), huile=0.6))
    o.ajoute("prise", F.tour([(0, -6.4), (1.45, -6.4, "v"), (1.55, -5.2), (1.28, -3.4), (1.42, 0.0), (1.60, 3.2), (1.45, 5.6), (1.95, 6.6), (2.0, 7.2, "v"), (0, 7.3)], section=ovale(0.90), relief=lambda t, s, r, z: 0.02 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z * 0.3], -1), 0.8, 4, 3)), bois, vif=50)
    o.ajoute("tampon", F.tour([(0, -10.4), (2.35, -10.4, "v"), (2.6, -10.1), (2.65, -9.2), (2.2, -8.4), (1.75, -7.4), (1.6, -6.3, "v"), (0, -6.2)], relief=lambda t, s, r, z: 0.16 * lit("embleme", r * np.cos(t) / 2.1, r * np.sin(t) / 2.1) * (z < -10.25) * (r < 2.15)), CU_V, vif=40)
    o.ajoute("garde", F.tour([(0, 6.9), (2.2, 6.9, "v"), (2.75, 7.5), (2.3, 8.2, "v"), (3.0, 8.9, "v"), (0, 9.0)]), CU_V, vif=40)
    # la ligne du jour : un fil de lumière dans la réglure
    z = 13.0 + 1.32 * 8
    a = np.linspace(-math.pi / 2 - 1.25, -math.pi / 2 + 1.05, 160)
    r = float(rayon(z)) + 0.02
    o.ajoute("ligne_du_jour", F.tube(np.stack([r * np.cos(a), r * np.sin(a), 0 * a + z], 1), lambda t: 0.27 * np.clip(np.minimum(t, 1 - t) * 14, 0.15, 1) ** 0.6, aplati=1.1), lum("ligne_du_jour", NACRE, 2.6), vif=80)
    battant(o, CU_V, 1.7, 1.3, -0.9, 27.6, tige=CU_V)
    fin_cloche(o, foyer=(1.3, -0.9, 27.6), lueur=NACRE["couleur"])


@recette("soot_bell", 41.0, **VUE)
def soot_bell(o):
    """Cloche de Suie : rare. Personne ne l'a nettoyée : les traces de doigts sont celles de la dernière équipe."""
    g0 = grain(15, 0.9)
    # quatre doigts et un pouce, posés de biais
    doigts = [(-math.pi / 2 - 0.52 + 0.27 * k, 18.4 + 1.0 * math.sin(k * 1.3 + 0.5), 0.72, 2.9 - 0.25 * abs(k - 1.4)) for k in range(4)] + [(-math.pi / 2 + 0.74, 22.8, 0.86, 2.2)]

    def marque(t, r, z):
        m = np.zeros_like(z)
        for a, zz, l, h in doigts:
            x = ((t - a + math.pi) % TAU - math.pi) * r
            x = x - 0.20 * (z - zz)
            d = np.hypot(x / l, np.maximum(np.abs(z - zz) - h, 0) / l)
            m = np.maximum(m, lisse(d, 1.12, 0.72))
        return m
    rel = lambda t, s, r, z: g0(t, s, r, z) + dehors(r, z) * (0.24 * np.exp(-((z - 12.4) / 0.28) ** 2) + 0.24 * np.exp(-((z - 26.0) / 0.30) ** 2) - 0.10 * marque(t, r, z) + 0.05 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.5, 4, 5) * (1 - marque(t, r, z)))
    m = robe(relief=rel)
    t = np.arctan2(m.v[:, 1], m.v[:, 0])
    r = np.hypot(m.v[:, 0], m.v[:, 1])
    m.att["doigts"] = marque(t, r, m.v[:, 2]) * dehors(r, m.v[:, 2])
    dedans = 1.0 - dehors(r, m.v[:, 2])                # la lèvre couve encore, et le dedans rougit vers la bouche
    m.att["chaud"] = np.clip(lisse(m.v[:, 2], 20.5, 29.6) * dedans + lisse(m.v[:, 2], 28.0, 29.5) * (1 - dedans), 0, 1)
    o.ajoute("robe", m, ("suie", _suie, dict(graine=6)), vif=40)
    anse(o, "cuir", CUIR_NOIR, pommeau=CU_V, garde=CU_V, graine=6)
    # couronne ébréchée de tuyau et braise au battant
    o.ajoute("cercle", F.tour([(rayon(15.0) - 0.2, 13.9, "v"), (rayon(14.0) + 0.40, 13.9, "v"), (rayon(15.2) + 0.42, 15.4, "v"), (rayon(15.2) - 0.2, 15.4, "v")], ferme=True), CU_V, vif=40)
    b = battant(o, lum("braise_battant", BRAISE, 4.2), 2.0, 1.4, -1.0, 27.6, tige=FER)
    g = np.random.default_rng(3)
    o.ajoute("cage", F.reunit([F.tube(F.courbe([b + [2.2 * math.cos(a) * 0.3, 2.2 * math.sin(a) * 0.3, -2.4], b + [2.2 * math.cos(a), 2.2 * math.sin(a), -0.2], b + [2.2 * math.cos(a) * 0.35, 2.2 * math.sin(a) * 0.35, 2.3]], 40), 0.26, n=None if F.fin() else 3) for a in np.linspace(0, TAU, 5, endpoint=False)]), FER, vif=60, flotte=True)
    o.ajoute("etincelles", F.reunit([F.boule(g.uniform(0.13, 0.26), centre=b + np.array([g.uniform(-4.5, 4.5), g.uniform(-3.5, 1.0), g.uniform(3.0, 7.5)]), densite=0.4) for _ in range(9 if F.fin() else 0)]), lum("braise_battant", BRAISE, 4.2), vif=80, flotte=True)
    fin_cloche(o, foyer=tuple(b), lueur=BRAISE["couleur"])


def _suie(g, graine=0):
    p = g.pos()
    b = M.cuivre(g, graine, 0.25, 0.0, 0.9)
    v = g.bruit(p, 0.9, 6, 0.65, 0.4, graine + 4)
    k = (g.att("doigts") * 1.15 + (v - 0.5) * 0.9 + M.usure(g, p, graine, 0.60, 0.16) * 0.45).lisse(0.50, 0.85)
    s = g.mel((0.010, 0.009, 0.010), (0.052, 0.046, 0.043), g.bruit(p * (1, 1, 0.35), 0.7, 5, 0.65, 0.3, graine + 5))
    c = g.att("chaud")
    d = g.cellules(p + g.bruit3(p, 1.1, 2, graine) * 0.5, 1.35, "DISTANCE_TO_EDGE")      # la suie s'écaille en plaques, le rouge se voit dans les fentes
    f = (d.lisse(0.11, 0.0) * 0.85 + v.lisse(0.48, 0.70) * 0.45).borne(0, 1)
    return dict(couleur=g.mel(s, b["couleur"], k), rug=g.mel(0.93, b["rug"], k), metal=g.mel(0.0, b["metal"], k), relief=g.mel((v - 0.5) * 0.05, b["relief"], k),
                lueur=g.mel((1.0, 0.045, 0.0), (1.0, 0.22, 0.008), f * c), force=c * c * (0.22 + f * 1.9))


# ---- épique --------------------------------------------------------------------------------------------------------------
@recette("hollow_toll", 42.0, **VUE)
def hollow_toll(o):
    """Glas creux : épique. Rien que les côtes. Le son se débrouille sans la cloche."""
    corps = [(2.6, 8.8), (4.7, 9.8), (5.8, 12.0), (6.4, 16.0), (6.9, 20.0), (7.9, 24.0), (9.6, 27.6), (11.2, 30.6)]
    c = np.array(corps)
    n = 11
    for k in range(n):
        a = TAU * k / n - 0.02
        L = len(c) - (2 if k == 8 else 0)
        q = F.courbe(np.stack([c[:L, 0] * math.cos(a), c[:L, 0] * math.sin(a), c[:L, 1]], 1), 160)
        m = F.tube(q, lambda t, k=k: (0.74 + 0.20 * np.exp(-((t - 0.06) / 0.05) ** 2) + 0.16 * np.exp(-((t - 1.0) / 0.05) ** 2)) * (1 - 0.30 * t ** 2.2) * np.clip((1 - t) * 18 + 0.45, 0, 1) ** 0.5, aplati=1.35, haut=(math.cos(a), math.sin(a), 0.0), section=None if F.fin() else None)
        o.ajoute(f"cote{k}", m, IV, vif=60)
    # deux cercles rompus : l'ivoire est enchâssé, les bouts ne se touchent pas
    for j, (z, e, op, tour, mt) in enumerate(((13.0, 0.58, 0.0, 0.0, CU_V), (21.0, 0.46, 0.0, 0.35, CU_V), (30.0, 0.86, 0.66, 0.18, IV))):
        r = float(np.interp(z, c[:, 1], c[:, 0])) + (0.55 if j < 2 else 0.0)
        t = np.linspace(-math.pi / 2 + tour + op / 2, -math.pi / 2 + tour + TAU - op / 2, 240, endpoint=op > 0)
        o.ajoute(f"cercle{j}", F.tube(np.stack([r * np.cos(t), r * np.sin(t), 0 * t + z], 1), e, ferme=op == 0, aplati=0.6, haut=(0, 0, 1)), mt, vif=60)
        if op:
            for s in (0, -1):
                o.ajoute(f"embout{j}{s}", F.boule(1.20, centre=(r * math.cos(t[s]), r * math.sin(t[s]), z)), CU_V, vif=60)
    anse(o, "cuir", CUIR_BLEU, pommeau=IV, garde=None, graine=7, pr=[(0, 0), (0.70, 0.04), (1.0, 0.30), (0.95, 0.62), (0.66, 0.86, "v"), (0.70, 1.0, "v"), (0, 1.0)])
    o.ajoute("garde", F.tour([(0, 6.8), (1.9, 6.8, "v"), (2.7, 7.5), (3.3, 8.6), (3.1, 9.7), (2.0, 10.3), (0, 10.5)], relief=lambda t, s, r, z: 0.12 * np.cos(9 * t) * lisse(r, 1.8, 2.8)), IV, vif=40)
    b = battant(o, lum("battant_creux", NACRE, 4.4), 2.05, 0.9, -0.7, 23.0, tige=("fil_ivoire", M.ivoire, dict(graine=5)), forme=F.tour([(0, -4.4), (0.9, -2.9), (2.1, -0.5), (2.5, 1.1), (1.7, 2.8), (0, 3.4)]))
    fin_cloche(o, foyer=tuple(b), lueur=NACRE["couleur"])


@recette("thousand_toll", 42.0, **VUE)
def thousand_toll(o):
    """Glas des Mille : épique. Mille clochettes de seuil cousues en une. Chacune donne sa note ; ensemble, c'est un murmure."""
    corps = [(0, 8.4), (2.2, 8.5), (3.9, 9.6), (4.7, 12.0), (5.2, 16.0), (5.9, 20.0), (7.0, 24.0), (8.4, 27.4), (8.8, 28.4, "v")]
    o.ajoute("ame", robe(corps, 0.6), ("ame_sombre", M.fer, dict(graine=3, rouille=0.3)), vif=40)
    mats = [("clochette_bronze", M.bronze, dict(graine=3, oxy=0.35)), ("clochette_verte", M.cuivre, dict(graine=6, oxy=1.0)), ("clochette_cuivre", M.cuivre, dict(graine=8, oxy=0.10)), ("clochette_ivoire", M.ivoire, dict(graine=5)), ("clochette_fer", M.fer, dict(graine=4, rouille=0.55))]
    lots = {k: [] for k in range(len(mats))}
    vive = None
    g = np.random.default_rng(11)
    rangs = [(10.9, 7), (14.0, 9), (17.1, 10), (20.2, 11), (23.3, 13), (26.4, 15)]
    if not F.fin() and F.ecart() >= 0.2:
        rangs = [(z, max(5, n - 4)) for z, n in rangs[::2]]
    for j, (z, n) in enumerate(rangs):
        for k in range(n):
            a = TAU * (k + 0.5 * (j % 2)) / n + g.normal(0, 0.03)
            r = float(rayon(z, corps))
            s = (0.80 + 0.055 * j) * g.uniform(0.90, 1.10) * (1.0 if len(rangs) > 3 else 1.6)
            pente = 0.45 + g.normal(0, 0.07)
            nn = np.array([math.cos(a) * math.sin(pente), math.sin(a) * math.sin(pente), math.cos(pente)])
            c = F.tour([(0, -0.55), (0.55, -0.45), (0.85, 0.0), (1.02, 1.2), (1.42, 2.35), (1.75, 2.85, "v"), (1.48, 2.85, "v"), (0.95, 1.6), (0, 1.2)] if F.fin() else [(0.25, -0.5), (0.92, 0.5), (1.72, 2.85, "v"), (0, 1.8)], relief=(lambda t, s_, rr, zz: 0.06 * np.exp(-((zz - 0.4) / 0.10) ** 2) + 0.05 * np.exp(-((zz - 2.0) / 0.09) ** 2)))
            m = c.taille(s).matrice(F.vers(nn), (r * math.cos(a) * 0.99, r * math.sin(a) * 0.99, z - 0.8))
            face = abs(((a + math.pi / 2 + 0.25 + math.pi) % TAU) - math.pi) < 0.22 and j == min(3, len(rangs) - 1)
            if face and vive is None:
                vive = m
            else:
                lots[int(g.choice(5, p=(0.30, 0.26, 0.20, 0.10, 0.14)))].append(m)
    for k, l in lots.items():
        if l:
            o.ajoute(f"clochettes{k}", F.reunit(l), mats[k], vif=40)
    if vive is not None:
        o.ajoute("clochette_vive", vive, lum("clochette_vive", NACRE, 2.2), vif=60)
    o.ajoute("levre", F.tour([(8.1, 27.9, "v"), (9.5, 28.2, "v"), (10.1, 29.6), (9.8, 30.2, "v"), (8.9, 30.0, "v")], ferme=True, relief=lambda t, s, r, z: 0.09 * np.cos(15 * t) * (r > 9)), IV, vif=40)
    anse(o, "corde", CORDE, pommeau=IV, garde=None, graine=8)
    o.ajoute("garde", F.tour([(0, 6.7), (2.2, 6.8, "v"), (3.0, 7.6), (2.6, 8.6), (3.4, 9.3, "v"), (0, 9.6)]), CU_V, vif=40)
    b = battant(o, lum("murmure", NACRE, 2.8), 1.6, 1.2, -0.9, 28.0, tige=FER)
    fin_cloche(o, foyer=tuple(b), lueur=NACRE["couleur"])


# ---- légendaire --------------------------------------------------------------------------------------------------------
def coque(corps, a0, a1, ep, bord=None, nu=None, nv=None):
    """Paroi ouverte entre deux angles : sert de cloche fendue. `bord(v)` rogne l'ouverture selon la hauteur."""
    c = np.array([p[:2] for p in corps if p[0] > 0.4], float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    s /= s[-1]
    from scipy.interpolate import PchipInterpolator
    fr, fz = PchipInterpolator(s, c[:, 0]), PchipInterpolator(s, c[:, 1])

    def f(u, v, d=0.0):
        e = bord(v) if bord else 0.0
        t = a0 + e + (a1 - a0 - 2 * e) * u
        r = fr(v) + d
        return np.stack([r * np.cos(t), r * np.sin(t), fz(v)], -1)
    nu = nu or (260 if F.fin() else (15 if F.ecart() < 0.2 else 9))
    nv = nv or (170 if F.fin() else (8 if F.ecart() < 0.2 else 6))
    return f, F.nappe(f, nu, nv)


@recette("last_name", 43.0, **VUE)
def last_name(o):
    """Le Dernier Nom : légendaire. La robe s'est ouverte pour laisser sortir un nom. L'étiquette flotte encore où le battant devrait être."""
    corps = [(2.4, 8.7), (4.5, 9.5), (5.5, 11.6), (6.0, 15.0), (6.5, 19.0), (7.4, 23.0), (9.0, 26.6), (10.9, 29.6), (11.5, 30.6)]
    ouv = -math.pi / 2 + 0.10
    bord = lambda v: 0.20 + 0.92 * v ** 1.35 + 0.07 * np.sin(v * 19) * v
    f, m = coque(corps, ouv, ouv + TAU, 0.6, bord)
    if (m.normales()[:, :2] * m.v[:, :2]).sum(1).mean() < 0:
        m.retourne()
    ext = m.copie()
    if F.fin():
        t = np.arctan2(ext.v[:, 1], ext.v[:, 0])
        r = np.hypot(ext.v[:, 0], ext.v[:, 1])
        z = ext.v[:, 2]
        ext.gonfle(0.04 * fbm(ext.v, 1.5, 4, 4) + ecritures(t, r, z, 13.2, 1.55, 7, 5, 0.26, 0.13, 0.22) + 0.18 * np.exp(-((z - 11.6) / 0.22) ** 2))
    o.ajoute("robe", ext, ("bronze_nuit", acier, dict(graine=7, fil=0.01, rouille=0.0, use=0.6, plat=((0.022, 0.024, 0.036), (0.070, 0.070, 0.092)), vif=(0.40, 0.36, 0.30))), vif=40)
    # le dedans est de nacre
    c2 = [(p[0] - 0.62, p[1] + 0.25 * (k == 0)) for k, p in enumerate(corps)]
    _, n = coque(c2, ouv, ouv + TAU, 0.6, bord)
    if (n.normales()[:, :2] * n.v[:, :2]).sum(1).mean() > 0:
        n.retourne()
    o.ajoute("dedans", n, ("nacre_dedans", nacre_mat, dict(graine=6)), vif=40)
    # la bordure d'or pâle suit la déchirure et la lèvre
    v = np.linspace(0.02, 1, 90)
    a = f(np.zeros(90), v, -0.31)
    b = f(np.linspace(0, 1, 300), np.ones(300), -0.31)
    c = f(np.ones(90), v[::-1], -0.31)
    q = np.concatenate([a[:-1], b, c[1:]])
    o.ajoute("bordure", F.tube(q, lambda t: 0.50 * np.clip(np.minimum(t, 1 - t) * 30, 0.35, 1), tol=0.05 if not F.fin() else None), OR, vif=60)
    # trois lignes de marée, d'or, autour de la robe
    for k, vv in enumerate((0.70, 0.76, 0.82)):
        u = np.linspace(0.02 + 0.035 * k, 0.98 - 0.02 * k, 260)
        o.ajoute(f"maree{k}", F.tube(f(u, vv + 0.010 * np.sin(u * 40 + k), 0.07), 0.17 - 0.03 * k), OR, vif=60)
    fusee(o, -7.0, 7.0, 1.5, "cuir", CUIR_BLEU, graine=9, nom="prise", galbe=0.16, pas=1.7, k=0.88)
    queue(o, -10.4, -6.6, 2.15, 0.92, OR, "pommeau", profil=[(0, 0), (0.30, 0.04), (0.55, 0.22), (1.0, 0.52), (0.86, 0.80), (0.68, 0.90, "v"), (0.72, 1.0, "v"), (0, 1.0)])
    o.ajoute("garde", F.tour([(0, 6.7), (1.9, 6.7, "v"), (2.7, 7.3), (2.2, 8.0), (3.0, 8.8), (2.6, 9.4, "v"), (0, 9.5)]), OR, vif=40)
    # l'étiquette : une petite plaque arrondie, percée, qui porte un seul nom
    et = Q.volume(lambda p: Q.moins(Q.inter(Q.pave(p, (0, 0, 0), (0.62, 4.4, 6.6), 0.30), Q.cylindre(p, (0, 0, -0.6), 4.35, 2.0, 0.0, 0), 0.10), Q.cylindre(p, (0, 0, -2.35), 0.55, 2.0, 0.0, 0), 0.05), (-0.5, -2.4, -3.6), (0.5, 2.4, 3.6), pas=0.09, relief=lambda p: -0.13 * np.exp(-((p[..., 2] - 0.55 - 0.32 * np.sin(p[..., 1] * 5.0) - 0.16 * np.sin(p[..., 1] * 9.7)) / 0.17) ** 2) * (np.abs(p[..., 1]) < 1.55)) if F.fin() else F.pave((0.6, 4.4, 6.6), 0.25)
    p0 = np.array([0.6, -3.6, 23.4])
    o.ajoute("nom", et.taille(1.32).tourne("z", -72).tourne("x", 8).bouge(*p0), lum("nom_vif", AMBRE, 2.4), vif=60, flotte=True)
    g = np.random.default_rng(2)
    o.ajoute("poussiere", F.reunit([F.boule(g.uniform(0.12, 0.24), centre=p0 + np.array([g.normal(0, 2.4), g.normal(-1.0, 1.2), g.normal(1.0, 4.2)]), densite=0.4) for _ in range(12 if F.fin() else 0)]), lum("nom_vif", AMBRE, 2.4), vif=80, flotte=True)
    fin_cloche(o, foyer=tuple(p0), lueur=AMBRE["couleur"], axe_flottant=dict(piece="nom", centre=[float(x) for x in p0], axe=[0, 0, 1], genre="flotte"))


TRAINE = -0.25              # côté où pend la traîne du voile, en radians


@recette("first_absent", 43.0, **VUE)
def first_absent(o):
    """Le Premier Absent : légendaire. Un voile posé sur une cloche. Le voile est devenu pierre, la cloche n'est plus dessous."""
    corps = np.array([(0.05, 11.4), (2.3, 11.55), (4.5, 12.7), (5.6, 15.0), (6.1, 18.2), (6.7, 21.8), (7.8, 25.4), (9.3, 28.7), (10.1, 30.6)])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(corps, axis=0), axis=1))])
    s /= s[-1]
    from scipy.interpolate import PchipInterpolator
    fr, fz = PchipInterpolator(s, corps[:, 0]), PchipInterpolator(s, corps[:, 1])

    def voile(u, v, d=0.0):
        t = u * TAU
        w = lisse(v, 0.16, 1.0)
        tw = t + 0.20 * np.sin(2 * t + 0.7) + 0.10 * np.sin(5 * t)
        pli = np.abs(np.sin(tw * 4.5 + 0.35 * np.sin(v * 5))) ** 0.65 - 0.55
        pli2 = np.abs(np.sin(tw * 9.0 + 1.2 + 0.9 * v)) ** 0.8 - 0.5
        r = fr(v) + w * (2.55 * pli + 0.55 * pli2) + d
        z = fz(v) + w ** 3 * (1.1 * np.sin(3 * t + 0.4) + 0.7 * np.sin(5 * t + 2.0) + 0.5 * pli)
        a = (t - TRAINE + math.pi) % TAU - math.pi     # le voile traîne d'un côté, comme si l'on venait de le tirer
        q = np.exp(-(a / 0.80) ** 2) * lisse(v, 0.45, 1.0) ** 2
        r, z = r + 2.6 * q, z + 7.2 * q
        return np.stack([r * np.cos(t), r * np.sin(t), z], -1)
    nu, nv = (900, 260) if F.fin() else ((40, 9) if F.ecart() < 0.2 else (22, 7))
    m = F.nappe(voile, nu, nv, ferme_u=True)
    if (m.normales()[:, :2] * m.v[:, :2]).sum(1).mean() < 0:
        m.retourne()
    m = F.epaissit(m, 0.30)
    if F.fin():
        m.gonfle(0.035 * fbm(m.v, 1.0, 5, 3) - 0.05 * lisse(cretes(m.v * (1, 1, 0.4), 2.4, 4, 5), 0.70, 0.90))
    o.ajoute("voile", m, ("voile_pierre", _voile, dict(graine=4)), vif=50)
    # l'ourlet : trois lignes de marée d'or pâle
    for k, v in enumerate((0.905, 0.940, 0.975)):
        u = np.linspace(0, 1, 700, endpoint=False)
        o.ajoute(f"ourlet{k}", F.tube(voile(u, np.full(700, v), 0.20), 0.15 - 0.02 * k, ferme=True, tol=0.10 if not F.fin() else None, n=None if F.fin() else 3), OR, vif=60)
    # rien ne porte le voile : la poignée s'arrête avant, un souffle éclaire l'intervalle
    fusee(o, -7.0, 5.4, 1.5, "cuir", CUIR_NOIR, graine=10, nom="prise", galbe=0.16, pas=1.7, k=0.88)
    queue(o, -10.2, -6.6, 2.1, 0.92, OR, "pommeau")
    o.ajoute("garde", F.tour([(0, 5.0), (1.8, 5.0, "v"), (2.6, 5.6), (2.9, 6.5), (2.5, 6.9, "v"), (2.1, 6.4), (0, 6.2)], relief=lambda t, s, r, z: 0.10 * np.cos(6 * t) * (r > 2.0)), OR, vif=40)
    o.ajoute("souffle", F.tour([(0, 6.9), (0.9, 7.3), (1.75, 8.5), (1.35, 9.8), (0.45, 10.7), (0, 10.95)]), lum("absent", NACRE, 2.8), vif=80, flotte=True)
    # et la place du battant : une petite clarté, sans tige
    o.ajoute("place_vide", F.tour([(0, -2.6), (0.55, -1.6), (1.35, 0.0), (1.55, 0.9), (1.05, 1.9), (0, 2.3)]).bouge(0.6, -0.8, 25.4), lum("absent", NACRE, 2.8), vif=80, flotte=True)
    fin_cloche(o, foyer=(0.6, -0.8, 25.4), lueur=NACRE["couleur"], axe_flottant=dict(piece="voile", centre=[0, 0, 11.4], axe=[0, 0, 1]))


def _voile(g, graine=0):
    """Tissu changé en pierre : la trame se voit encore, les plis sont salis de gris bleu."""
    p = g.pos()
    v = g.bruit(p, 2.4, 6, 0.6, 0.6, graine)
    c = g.mel((0.20, 0.215, 0.255), (0.52, 0.515, 0.505), (v * 1.05 + g.att("occ") * 0.35 - 0.20).borne(0, 1))
    f = g.bruit(p, 1.2, 2, 0.5, 0, graine + 2)
    ve = (((p.x * 0.6 + p.z * 0.8 + g.bruit3(p, 3.0, 4, graine + 1).x * 6.0) * 0.55).sin().abs()).lisse(0.10, 0.0) * f.lisse(0.40, 0.60)
    c = g.mel(c, (0.17, 0.19, 0.24), ve * 0.55)
    c = g.mel(c, (0.060, 0.070, 0.095), M.crasse(g, p, graine, 0.42, 0.50) * 0.85)
    tr = ((p.z * 34.0).sin() * 0.5 + 0.5) * 0.004 + ((g.att("u") * 1400.0).sin() * 0.5 + 0.5) * 0.004
    return dict(couleur=c, rug=0.55, sss=0.12, sss_rayon=0.25, relief=(v - 0.5) * 0.05 + tr, vernis=0.15, vernis_rug=0.35)
