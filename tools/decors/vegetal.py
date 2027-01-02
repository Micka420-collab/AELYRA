"""La planche Jardin : feuilles, pétales, tiges, terre, mousse et pierre de bordure.

Une feuille y est peinte à plat, de l'attache (x = 0) à la pointe ; ses deux bords sont ceux de la zone. C'est la maille
qui lui donne sa forme : aucun trou, aucune transparence découpée. Les pétales sont peints au double de leur taille, un
joueur s'en approche davantage. L'alpha dit ce que la lumière traverse : un pétale beaucoup, une tige à peine, la terre rien.
"""
from __future__ import annotations

import math

import numpy as np

from .bruits import Toile, lisse, mele
from .peinture import coul, creux, flou, saillie
from .pierre import calcaire
from .planche import Champs

# iris : feuille bleutée, comme cirée ; lis : vert plus jaune ; paille : feuille de l'an passé
IRIS_S, IRIS_C = coul(0.020, 0.034, 0.015), coul(0.070, 0.098, 0.045)
LIS_S, LIS_C = coul(0.026, 0.042, 0.010), coul(0.094, 0.124, 0.034)
DUNE_S, DUNE_C = coul(0.050, 0.062, 0.034), coul(0.150, 0.160, 0.098)
PAILLE_S, PAILLE_C = coul(0.105, 0.068, 0.030), coul(0.330, 0.250, 0.135)
BRUN = coul(0.046, 0.025, 0.013)
BLANC_VERT = coul(0.205, 0.215, 0.105)
VIOLET_S, VIOLET_C = coul(0.026, 0.012, 0.060), coul(0.100, 0.062, 0.205)
BLOND_S, BLOND_C = coul(0.150, 0.082, 0.036), coul(0.440, 0.290, 0.150)              # osier pelé, séché au soleil
BRUN_S, BRUN_C = coul(0.062, 0.031, 0.015), coul(0.210, 0.115, 0.054)
OCRE_S, OCRE_C = coul(0.245, 0.165, 0.070), coul(0.520, 0.420, 0.245)


def _repere(t: Toile):
    """Le long de la feuille (0 à l'attache, 1 à la pointe) et en travers (-1 à 1)."""
    return t.x / t.longueur, 2 * t.y / t.largeur - 1


def lame(t: Toile, graine: int, sombre=IRIS_S, clair=IRIS_C, age=0.3, gouttiere=0.0, cire=0.35, base=0.16) -> Champs:
    """Feuille en lanière. `age` : ce qui jaunit depuis la pointe ; `gouttiere` : nervure du milieu ; `cire` : voile bleuté."""
    u, s = _repere(t)
    fil = t.fbm((0.55, 0.0021), 3, 1, 0.62)
    fin = t.fbm((0.30, 0.0008), 2, 2)
    travers = t.fbm((0.0022, 0.0060), 2, 3)
    large = t.fbm((0.16, 0.030), 3, 4)
    relief = 0.00016 * fil + 0.00007 * fin + 0.00003 * travers
    if gouttiere:
        relief -= gouttiere * 0.0009 * np.exp(-(s / 0.10) ** 2)
    c = mele(sombre, clair, np.clip(0.50 + 0.42 * fil + 0.22 * fin + 0.30 * large + 0.08 * travers, 0, 1))
    c = mele(c, BLANC_VERT, 0.85 * (1 - lisse(u + 0.035 * fil, 0.2 * base, base)))
    c = mele(c, clair * 1.5 + 0.012, 0.55 * lisse(np.abs(s), 0.90, 0.985))                     # un bord translucide, plus clair
    if gouttiere:
        c = mele(c, clair * 1.35, 0.45 * np.exp(-(s / 0.07) ** 2))
    bleu = cire * lisse(t.fbm((0.09, 0.020), 3, 5), -0.55, 0.50)
    c = mele(c, c.mean(-1, keepdims=True) * coul(0.98, 1.10, 1.02) * 1.35, 0.55 * bleu)
    # la pointe et les bords sèchent les premiers, par langues qui suivent les fibres
    front = u + 0.10 * fil + 0.05 * large + 0.10 * np.abs(s) ** 3
    jaune, sec = lisse(front, 1.02 - 0.46 * age, 1.10 - 0.26 * age), lisse(front, 1.06 - 0.20 * age, 1.10 - 0.16 * age)
    c = mele(c, mele(PAILLE_S, PAILLE_C, np.clip(0.55 + 0.5 * fil, 0, 1)) * coul(1.0, 1.05, 0.75), 0.80 * jaune)
    c = mele(c, mele(BRUN, PAILLE_S, np.clip(0.45 + 0.5 * fin, 0, 1)), 0.92 * sec)
    # taches de rouille, allongées, cernées de jaune
    f1, _, ident = t.cellules((0.040, 0.0110), 6, 0.95)
    f1 = f1 * (1 + 0.55 * travers + 0.35 * fil) / (0.35 + 0.90 * ((ident * 53) % 1))           # de toutes les tailles
    vraie = (ident > 1.0 - 0.10 * (0.3 + age)) * lisse(u, 0.15, 0.55)
    halo, tache = vraie * (1 - lisse(f1, 0.05, 0.30)), vraie * (1 - lisse(f1, 0.03, 0.14))
    c = mele(mele(c, PAILLE_S * coul(1.0, 1.1, 0.6), 0.40 * halo), BRUN, 0.80 * tache)
    sec = np.maximum(sec, tache)
    alpha = np.clip(0.62 - 0.16 * fil - 0.20 * sec - 0.25 * (1 - lisse(u, 0.0, base)), 0.12, 0.85)
    rug = np.clip(0.44 + 0.08 * travers + 0.06 * fil + 0.34 * np.maximum(sec, 0.6 * jaune), 0.3, 0.95)
    return Champs(relief, c, rug, 0.0, alpha, 1 - 0.18 * lisse(-fil, 0.1, 0.8))


def paille(t: Toile, graine: int) -> Champs:
    """Feuille morte de l'an passé : paille fendue, plissée, tachée de gris."""
    u, s = _repere(t)
    fil, pli = t.fbm((0.40, 0.0018), 3, 1, 0.65), t.cretes((0.30, 0.008), 3, 2)
    c = mele(PAILLE_S, PAILLE_C, np.clip(0.48 + 0.55 * fil + 0.20 * pli, 0, 1))
    c = mele(c, coul(0.145, 0.128, 0.100), 0.55 * lisse(t.fbm((0.10, 0.02), 4, 3), -0.05, 0.55))
    c = mele(c, BRUN, 0.80 * lisse(t.fbm((0.05, 0.010), 4, 4) + 0.5 * u, 0.50, 0.85))
    return Champs(0.00032 * fil + 0.0006 * pli, c, np.full_like(u, 0.86), 0.0, np.clip(0.42 - 0.2 * pli, 0.1, 0.6), 1 - 0.35 * lisse(-pli, -0.3, 0.6))


def baguette(t: Toile, graine: int, sombre=BLOND_S, clair=BLOND_C, ecorce=0.0) -> Champs:
    """Tour complet d'un brin d'osier, peint au double de sa taille : stries dans le sens du brin, un noeud tous les six à douze
    centimètres, jamais au même endroit du tour, et l'écorce qui pèle en lanières. `ecorce` : ce qu'il en reste."""
    r = np.random.default_rng(graine)
    fil, fin = t.fbm((0.80, 0.0040), 3, 1, 0.62), t.fbm((0.34, 0.0017), 2, 2)
    large, tache = t.fbm((0.30, 0.06), 3, 3), t.fbm((0.060, 0.016), 3, 4)
    cote = lisse(t.cretes((0.60, 0.0085), 3, 7), 0.55, 0.95)                                    # en séchant, le brin s'est strié de long
    n = round(t.l / 0.185)
    oeil, bague, renfle = (np.zeros_like(t.x) for _ in range(3))
    for k in range(n):
        dx = (t.x - (k + 0.5 + r.uniform(-0.32, 0.32)) * t.l / n + t.l / 2) % t.l - t.l / 2
        dy = (t.y - r.uniform(0, t.h) + t.h / 2) % t.h - t.h / 2
        tour = dx - 0.0045 * np.cos(2 * np.pi * dy / t.h) - 0.0012 * fil
        oeil = np.maximum(oeil, 1 - lisse(np.hypot(dx / 0.0080, dy / 0.0055) + 0.10 * fin, 0.60, 1.05))
        bague = np.maximum(bague, np.exp(-(tour / 0.0024) ** 2) * (0.55 + 0.45 * np.cos(np.pi * dy / t.h)))
        renfle = np.maximum(renfle, np.exp(-(dx / 0.014) ** 2) * (0.6 + 0.4 * np.cos(2 * np.pi * dy / t.h)))
    c = mele(sombre, clair, np.clip(0.55 + 0.27 * fil + 0.15 * fin + 0.34 * large, 0, 1))
    c = c * (1 - 0.40 * cote)[..., None]
    c = mele(c, sombre * 0.55, 0.50 * lisse(tache + 0.45 * large, 0.40, 0.90))                 # l'eau et les mains
    champ = t.fbm((0.48, 0.015), 4, 5) + 0.10 * fin + ecorce - 0.5 * renfle
    peau, leve = lisse(champ, 0.50, 0.55), np.exp(-((champ - 0.50) / 0.035) ** 2)               # le bord d'une lanière se relève et s'éclaircit
    c = mele(c, coul(0.056, 0.030, 0.016) * (1 + 0.45 * fil + 0.2 * tache)[..., None], 0.90 * peau)
    c = mele(c, clair * 1.20, 0.50 * leve * (1 - peau))
    c = mele(mele(c, clair * 1.15, 0.40 * renfle * (1 - bague)), BRUN * 0.75, np.clip(0.62 * bague + 0.90 * oeil, 0, 0.92))
    relief = 0.00022 * fil + 0.00006 * fin - 0.00030 * cote + 0.00034 * peau + 0.00018 * leve + 0.00085 * renfle - 0.00045 * bague - 0.00060 * oeil
    rug = np.clip(0.56 + 0.10 * fil + 0.22 * peau + 0.12 * cote + 0.08 * tache, 0.40, 0.94)
    return Champs(relief, c, rug, 0.0, 0.0, 1 - 0.50 * np.maximum(oeil, np.maximum(0.7 * cote, 0.8 * bague)))


def tige(t: Toile, graine: int, sombre=IRIS_S, clair=IRIS_C, rouge=0.0) -> Champs:
    """Tour complet d'une tige : côtes fines, lumière claire, parfois rougie."""
    cotes = np.sin(2 * np.pi * 9 * t.y / t.h + 0.7 * t.fbm((0.25, 0.01), 2, 1))
    fil, large = t.fbm((0.30, 0.0018), 3, 2), t.fbm((0.11, 0.012), 3, 3)
    c = mele(sombre, clair * 1.15, np.clip(0.55 + 0.18 * cotes + 0.30 * fil + 0.25 * large, 0, 1))
    if rouge:
        c = mele(c, coul(0.095, 0.040, 0.030), rouge * lisse(t.fbm((0.14, 0.016), 3, 4), -0.1, 0.6))
    return Champs(0.00010 * cotes + 0.00008 * fil, c, np.clip(0.48 + 0.10 * fil, 0.3, 0.8), 0.0, 0.10, None)


def _eventail(t: Toile, graine: int, fines=0.0026, serre=0.34):
    """Nervures d'un pétale : elles partent de l'attache et s'écartent ; leur finesse reste la même partout."""
    u, s = _repere(t)
    ouvre = serre + (1 - serre) * np.tanh(2.3 * u)
    y = s * ouvre * t.largeur / 2 + 0.0030 * t.fbm((0.09, 0.03), 2, 90 + graine)
    grosses = t.cretes((0.30, 2.6 * fines), 2, 91 + graine, y=y)
    petites = t.cretes((0.16, fines), 2, 92 + graine, y=y)
    return u, s, lisse(grosses, 0.45, 0.95), lisse(petites, 0.30, 0.95)


def sepale(t: Toile, graine: int, ton=0.0) -> Champs:
    """Pétale tombant de l'iris : velours violet, gorge blanche striée, barbe jaune."""
    u, s, gros, fin = _eventail(t, graine)
    nuage = t.fbm(0.045, 4, 3)
    bord = lisse(np.abs(s), 0.62, 1.0)
    c = mele(VIOLET_S, VIOLET_C, np.clip(0.42 + 0.30 * nuage + 0.42 * bord + 0.20 * lisse(u, 0.55, 1.0) + ton, 0, 1))
    c = c * (1 - 0.46 * gros - 0.22 * fin)[..., None]
    c = mele(c, VIOLET_C * 1.30 + 0.010, 0.45 * lisse(np.abs(s), 0.90, 0.99))
    gorge = lisse(0.47 - u - 0.30 * np.abs(s) ** 1.5 + 0.06 * nuage, 0.0, 0.16)
    clair = mele(coul(0.560, 0.500, 0.330), coul(0.560, 0.520, 0.520), lisse(u, 0.08, 0.36))
    c = mele(c, clair, 0.90 * gorge * (1 - 0.88 * np.maximum(gros, 0.7 * fin * lisse(u, 0.16, 0.34))))
    poils = t.fbm((0.0060, 0.0016), 2, 7)
    barbe = lisse(0.52 - u, 0.0, 0.10) * (1 - lisse(np.abs(s) * (1 + 0.25 * poils), 0.055, 0.115))
    c = mele(c, mele(coul(0.300, 0.140, 0.018), coul(0.640, 0.400, 0.075), np.clip(0.55 + 0.6 * poils, 0, 1)), barbe)
    frise = bord * np.sin(2 * np.pi * (u * 5.5 + 0.6 * t.fbm(0.08, 2, 8)))
    relief = 0.00035 * nuage + 0.00042 * (gros + 0.5 * fin) + 0.0016 * frise + barbe * (0.0022 + 0.0011 * poils)
    return Champs(relief, c, np.clip(0.74 - 0.10 * bord + 0.12 * barbe, 0, 1), 0.0, np.clip(0.60 + 0.15 * bord - 0.25 * gros - 0.5 * barbe, 0.05, 0.85), 1 - 0.20 * gros)


def petale(t: Toile, graine: int, ton=0.0) -> Champs:
    """Pétale dressé de l'iris : plus clair, plus mince, brun à l'attache."""
    u, s, gros, fin = _eventail(t, graine, 0.0030, 0.28)
    nuage = t.fbm(0.055, 4, 3)
    c = mele(VIOLET_S * 1.7, VIOLET_C * 1.18 + 0.004, np.clip(0.55 + 0.30 * nuage + 0.25 * lisse(np.abs(s), 0.4, 1.0) + ton, 0, 1))
    c = c * (1 - 0.30 * gros - 0.16 * fin)[..., None]
    attache = lisse(0.30 - u + 0.05 * nuage, 0.0, 0.22)
    c = mele(c, mele(coul(0.330, 0.250, 0.110), coul(0.085, 0.035, 0.045), np.maximum(gros, 0.8 * fin)), 0.85 * attache)
    bord = lisse(np.abs(s), 0.60, 1.0)
    frise = bord * np.sin(2 * np.pi * (u * 6.5 + 0.7 * t.fbm(0.08, 2, 8)))
    return Champs(0.0004 * nuage + 0.00036 * (gros + 0.5 * fin) + 0.0018 * frise, c, np.full_like(u, 0.66), 0.0, np.clip(0.74 - 0.26 * gros - 0.2 * attache, 0.1, 0.9), 1 - 0.15 * gros)


def crete(t: Toile, graine: int) -> Champs:
    """Style de l'iris : une petite langue pâle posée sur la barbe."""
    u, s, gros, fin = _eventail(t, graine, 0.0022, 0.5)
    c = mele(VIOLET_C * 1.15, coul(0.300, 0.230, 0.330), np.clip(0.45 + 0.4 * (1 - np.abs(s)) + 0.3 * t.fbm(0.03, 3, 3), 0, 1))
    c = mele(c, coul(0.420, 0.350, 0.190), 0.7 * lisse(0.35 - u, 0.0, 0.3)) * (1 - 0.25 * gros)[..., None]
    return Champs(0.0004 * gros + 0.0008 * (1 - s * s), c, np.full_like(u, 0.66), 0.0, np.clip(0.60 - 0.2 * gros, 0.1, 0.9), None)


def tepale(t: Toile, graine: int, ton=0.0, gorge=1.0) -> Champs:
    """Tépale du lis des quais : ocre pâle, trait clair au milieu, gorge brune qui s'éteint par les nervures."""
    u, s, gros, fin = _eventail(t, graine, 0.0032, 0.40)
    nuage = t.fbm(0.060, 4, 3)
    bord = lisse(np.abs(s), 0.55, 1.0)
    c = mele(OCRE_S, OCRE_C, np.clip(0.60 + 0.28 * nuage + 0.28 * bord + 0.12 * u + ton, 0, 1))
    c = c * (1 - 0.20 * gros - 0.12 * fin)[..., None]
    c = mele(c, OCRE_C * 1.18 + 0.02, 0.55 * np.exp(-(s / 0.075) ** 2) * lisse(u, 0.18, 0.40))
    fond = lisse(0.40 - u - 0.10 * np.abs(s) + 0.16 * (gros - 0.35) + 0.04 * nuage, 0.0, 0.14)
    c = mele(c, coul(0.120, 0.042, 0.016), 0.84 * gorge * fond)
    c = mele(c, coul(0.330, 0.270, 0.060), 0.90 * lisse(0.15 - u, 0.0, 0.10))                  # le fond de la gorge est vert-jaune
    c = mele(c, coul(0.250, 0.130, 0.055), 0.5 * lisse(u + 0.05 * nuage, 0.965, 1.0))
    frise = bord * np.sin(2 * np.pi * (u * 7.0 + 0.8 * t.fbm(0.09, 2, 8)))
    relief = 0.0004 * nuage + 0.00045 * gros + 0.0002 * fin + 0.0016 * frise + 0.0010 * np.exp(-(s / 0.09) ** 2)
    return Champs(relief, c, np.clip(0.58 + 0.06 * nuage, 0, 1), 0.0, np.clip(0.72 - 0.20 * gros - 0.22 * np.exp(-(s / 0.10) ** 2), 0.1, 0.9), 1 - 0.14 * gros)


def fane(t: Toile, graine: int, sombre=coul(0.040, 0.022, 0.034), clair=coul(0.215, 0.150, 0.135)) -> Champs:
    """Pétale passé : papier froissé, sa couleur a viré au brun."""
    u, s = _repere(t)
    pli, fin = t.cretes((0.11, 0.020), 4, 1, 0.55), t.cretes((0.06, 0.008), 3, 2)
    c = mele(sombre, clair, np.clip(0.42 + 0.36 * pli + 0.22 * fin + 0.25 * t.fbm(0.05, 3, 3), 0, 1))
    c = mele(c, PAILLE_S, 0.5 * lisse(t.fbm(0.07, 3, 4) + 0.4 * u, 0.1, 0.7))
    return Champs(0.0022 * pli + 0.0007 * fin, c, np.full_like(u, 0.82), 0.0, np.clip(0.38 - 0.2 * pli, 0.05, 0.6), 1 - 0.45 * lisse(-pli, -0.2, 0.7))


def bouton(t: Toile, graine: int, teinte=VIOLET_C, pointe=VIOLET_S) -> Champs:
    """Bouton encore roulé : la couleur monte en spirale entre les restes de vert. Un tour complet sur la hauteur."""
    u, v = t.x / t.longueur, t.y / t.largeur
    roule = np.sin(2 * np.pi * (3 * v + 1.15 * u) + 0.5 * t.fbm(0.06, 2, 1))
    fil = t.fbm((0.16, 0.0040), 3, 2)
    c = mele(pointe, teinte, np.clip(0.50 + 0.34 * roule + 0.30 * fil, 0, 1))
    c = mele(c, mele(IRIS_S * 1.4, IRIS_C * 1.3, np.clip(0.5 + 0.5 * fil, 0, 1)), 0.92 * lisse(0.42 - u + 0.14 * roule + 0.10 * fil, -0.12, 0.16))
    return Champs(0.0011 * roule + 0.0002 * fil, c, np.full_like(u, 0.58), 0.0, 0.22, 1 - 0.35 * lisse(-roule, 0.3, 1.0))


def spathe(t: Toile, graine: int) -> Champs:
    """Gaine qui enveloppait le bouton : verte à l'attache, papier brun au bord."""
    u, s = _repere(t)
    fil, large = t.fbm((0.22, 0.0030), 3, 1, 0.6), t.fbm(0.04, 3, 2)
    c = mele(IRIS_S * 1.2, IRIS_C * 1.25, np.clip(0.5 + 0.45 * fil, 0, 1))
    sec = lisse(0.75 * u + 0.45 * np.abs(s) ** 2 + 0.16 * large + 0.10 * fil, 0.42, 0.78)
    c = mele(c, mele(PAILLE_S, PAILLE_C, np.clip(0.55 + 0.6 * fil, 0, 1)), sec)
    return Champs(0.0004 * fil + 0.0007 * large, c, mele(np.float32(0.52), np.float32(0.84), sec), 0.0, np.clip(0.28 + 0.34 * sec, 0, 0.7), None)


def etamine(t: Toile, graine: int) -> Champs:
    """Filet puis anthère : ocre clair, brun et poudreux sur le dernier cinquième."""
    u, _ = _repere(t)
    g = t.fbm(0.004, 3, 1)
    a = lisse(u, 0.78, 0.81)
    c = mele(coul(0.430, 0.350, 0.130), mele(coul(0.085, 0.038, 0.014), coul(0.300, 0.150, 0.040), np.clip(0.5 + 0.7 * g, 0, 1)), a)
    return Champs(0.0005 * g * a, c, mele(np.float32(0.50), np.float32(0.95), a), 0.0, 0.25 * (1 - a), None)


def _copeaux(t: Toile, graine: int, n=190):
    """Éclats d'écorce et bouts de paille tombés dans tous les sens : couverture, épaisseur, clarté. La zone se répète des deux côtés."""
    r = np.random.default_rng(graine)
    ny, nx = t.x.shape
    d = t.densite
    plein, haut, ton = (np.zeros((ny, nx), np.float32) for _ in range(3))
    for _ in range(n):
        L = r.uniform(0.004, 0.013) if r.random() < 0.8 else r.uniform(0.014, 0.026)
        l, a = L * r.uniform(0.10, 0.42), r.uniform(0, math.pi)
        k = int(1.2 * L * d) + 2
        cx, cy = r.random() * nx, r.random() * ny
        i, j = np.arange(int(cx) - k, int(cx) + k + 1), np.arange(int(cy) - k, int(cy) + k + 1)
        X, Y = np.meshgrid((i - cx) / d, (j - cy) / d)
        p, q = math.cos(a) * X + math.sin(a) * Y, -math.sin(a) * X + math.cos(a) * Y
        ph = r.uniform(0, 6.28, 4)
        bord = l * (0.72 + 0.16 * np.sin(p / L * 5 + ph[0]) + 0.10 * np.sin(p / L * 13 + ph[1]))
        m = lisse(bord - np.abs(q + 0.18 * l * np.sin(p / L * 2.5 + ph[2])), 0, 1.0 / d) * lisse(0.9 * L - np.abs(p) + 0.1 * L * np.sin(q / l * 4 + ph[3]), 0, 1.0 / d)
        fibre = 0.5 + 0.5 * np.sin(q / l * r.uniform(5, 9) + 0.8 * np.sin(p / L * 4 + ph[2]))
        w = np.ix_(j % ny, i % nx)
        plein[w] = np.maximum(plein[w], m)
        haut[w] = np.where(m > 0.5, 0.0009 + 0.0007 * fibre + r.uniform(0, 0.0012), haut[w])
        ton[w] = np.where(m > 0.5, np.clip(r.uniform(0.05, 0.75) + 0.30 * (fibre - 0.5), 0, 1), ton[w])
    return plein, haut * plein, ton


def humus(t: Toile, graine: int) -> Champs:
    """Terre de bac : mottes, miettes, écorces et racines fines. Se répète dans les deux sens."""
    f = t.ferme_v
    w = 0.006 * t.fbm(0.03, 3, 1)
    relief = 0.0060 * t.fbm(0.085, 4, 2)
    mottes = np.zeros_like(relief)
    for k, (pas, h, part) in enumerate(((0.036, 0.0095, 0.55), (0.017, 0.0055, 0.70), (0.0078, 0.0026, 0.80), (0.0036, 0.0011, 0.9))):
        f1, f2, ident = t.cellules(pas, 10 + k, 0.95, x=t.x + w, y=t.y + 0.7 * w)
        dome = np.sqrt(np.clip(1 - (f1 / (0.34 + 0.30 * ((ident * 17) % 1))) ** 2, 0, 1)) * (ident < part)
        mottes = np.maximum(mottes, h * dome * (0.5 + 0.5 * ((ident * 31) % 1)))
    relief += mottes + 0.0005 * t.fbm(0.0030, 3, 5)
    c = mele(coul(0.0100, 0.0066, 0.0042), coul(0.052, 0.034, 0.021), np.clip(0.35 + 60 * (relief - flou(relief, 0.006 * t.densite, f)) + 0.28 * t.fbm(0.05, 4, 6) + 0.18 * t.fbm(0.004, 3, 7), 0, 1))
    c = mele(c, coul(0.080, 0.056, 0.037), 0.34 * lisse(saillie(relief, t.densite, 0.004, f) + 0.7 * t.fbm(0.06, 3, 8) + 0.5 * t.fbm(0.005, 3, 9), 0.50, 1.30))      # les miettes du dessus ont séché
    ecorce, haut, ton = _copeaux(t, graine)
    c = mele(c, mele(coul(0.030, 0.016, 0.010), coul(0.135, 0.084, 0.048), ton), 0.92 * ecorce)
    relief += haut
    racine = lisse(t.cretes(0.050, 2, 40), 0.965, 0.995) * lisse(t.fbm(0.05, 2, 41), 0.05, 0.3)
    c = mele(c, coul(0.200, 0.140, 0.085), 0.75 * racine)
    relief += 0.0012 * racine
    o = creux(relief, t.densite, (0.0015, 0.005, 0.014), f)
    return Champs(relief, c, np.clip(0.95 - 0.12 * ecorce, 0, 1), 0.0, 0.0, o)


def mousse(t: Toile, graine: int) -> Champs:
    """Coussin de mousse : des milliers de petites étoiles serrées, claires au bout, noires entre elles."""
    f = t.ferme_v
    bosse = t.fbm(0.030, 4, 1)
    relief, clair, dessus = 0.0022 * bosse, np.zeros_like(bosse), np.zeros_like(bosse)
    for k, pas in enumerate((0.0062, 0.0046)):
        w = 0.0012 * t.fbm(0.008, 2, 3 + k)
        x, y = t.x + w, t.y + 0.5 * w
        f1, f2, ident = t.cellules(pas, 5 + k, 0.9, x=x, y=y)
        brins = 0.62 + 0.38 * np.cos(2 * np.pi * (t.fbm(0.0032, 2, 9 + k) * 2.2 + 3.0 * f1))         # les folioles d'une étoile
        h = np.clip(1 - f1 / 0.62, 0, 1) ** 0.7 * brins * (0.55 + 0.45 * ((ident * 13) % 1))
        pris = h > dessus
        dessus, clair = np.where(pris, h, dessus), np.where(pris, ident, clair)
    relief += 0.0030 * dessus
    c = mele(coul(0.0120, 0.0150, 0.0050), coul(0.172, 0.182, 0.054), np.clip(1.30 * dessus + 0.16 * bosse - 0.04, 0, 1))
    c = mele(c, coul(0.262, 0.226, 0.074), 0.55 * (clair > 0.72) * lisse(dessus, 0.45, 0.85))               # pointes dorées
    c = mele(c, coul(0.090, 0.058, 0.026), 0.60 * lisse(t.fbm(0.055, 4, 12), 0.16, 0.50) * lisse(dessus, 0.1, 0.5))   # plaques qui sèchent
    return Champs(relief, c, np.full_like(bosse, 0.93), 0.0, 0.0, np.clip(0.42 + 1.1 * dessus, 0, 1) * (0.9 + 0.1 * creux(relief, t.densite, (0.004, 0.012), f)))


def granit(t: Toile, graine: int) -> Champs:
    """Pierre de bordure : gris bleu, grain serré, taillée à la boucharde, creusée par les pas."""
    f = t.ferme_v
    masse, moyen = t.fbm(0.16, 4, 1), t.fbm(0.030, 4, 2)
    f1, f2, ident = t.cellules(0.0060, 3, 0.95)
    coups = np.clip(1 - f1 / 0.5, 0, 1) ** 1.5 * (ident > 0.35)
    relief = 0.0024 * masse + 0.0011 * moyen - 0.0009 * coups * (0.4 + 0.6 * lisse(moyen, -0.5, 0.4))
    g1, _, sorte = t.cellules(0.0021, 4, 0.95)
    c = mele(coul(0.064, 0.066, 0.072), coul(0.205, 0.205, 0.205), np.clip(0.48 + 0.30 * masse + 0.22 * moyen + 0.55 * (sorte - 0.5), 0, 1))
    c = mele(c, coul(0.030, 0.030, 0.034), 0.65 * (sorte < 0.16) * (1 - lisse(g1, 0.3, 0.55)))               # mica noir
    c = mele(c, coul(0.300, 0.255, 0.225), 0.50 * (sorte > 0.86) * (1 - lisse(g1, 0.3, 0.6)))                # feldspath rosé
    c = mele(c, coul(0.105, 0.086, 0.058), 0.42 * lisse(t.fbm(0.09, 4, 6), 0.05, 0.6))                      # coulures de terre
    fente = lisse(t.cretes(0.22, 3, 7), 0.975, 0.998) * lisse(t.fbm(0.12, 2, 8), 0.0, 0.3)
    relief -= 0.0022 * fente
    o = creux(relief, t.densite, (0.0014, 0.005, 0.014), f)
    c = mele(c, coul(0.022, 0.019, 0.015), np.clip(0.75 * fente + 0.5 * (1 - o), 0, 0.85))
    return Champs(relief, c, np.clip(0.80 + 0.10 * moyen, 0.5, 0.95), 0.0, 0.0, o)


def gres(t: Toile, graine: int) -> Champs:
    """Pierre des jardinières : calcaire de dehors, scié lisse, bruni par la pluie et la poussière du quai, piqué de lichen."""
    s = calcaire(t, graine, taille=0.22, use=0.30, trous=0.55, fissure=0.0011)
    c = s.couleur * coul(0.455, 0.435, 0.400)
    c = c * (1 - 0.34 * lisse(t.fbm((0.20, 0.13), 4, 31), 0.00, 0.60))[..., None]                            # plages brunies
    c = mele(c, coul(0.066, 0.050, 0.031), 0.55 * lisse(t.fbm((0.075, 0.11), 4, 32), 0.22, 0.62))             # taches d'eau, plus hautes que larges
    f1, _, ident = t.cellules(0.030, 33, 0.95)
    d = f1 * (1 + 0.55 * t.fbm(0.010, 3, 34)) / (0.16 + 0.24 * ((ident * 7) % 1))
    pris = (ident > 0.82) * (lisse(d, 1.0, 0.86))
    lichen = mele(coul(0.205, 0.205, 0.160), coul(0.150, 0.135, 0.048), (ident * 31) % 1 > 0.6)
    c = mele(c, lichen * (1 + 0.35 * lisse(d, 0.62, 0.95) - 0.25 * t.fbm(0.004, 2, 35))[..., None], 0.62 * pris)        # rosettes de lichen, pâles au bord
    g = t.fbm(0.0020, 2, 36)
    c = c * (1 + 0.16 * g)[..., None]
    return Champs(s.relief + 0.00018 * pris + 0.00010 * g, c, np.clip(s.rugosite + 0.04, 0.5, 0.97), 0.0, 0.0, s.ombre)


def cire_de_feuille(age: float):
    """Réglage commun aux feuilles d'iris : de la plus jeune à celle qui jaunit."""
    return dict(sombre=IRIS_S, clair=IRIS_C, age=age)


LIS = dict(sombre=LIS_S, clair=LIS_C, gouttiere=1.0, cire=0.10, base=0.12)
DUNE = dict(sombre=DUNE_S, clair=DUNE_C, gouttiere=0.6, cire=0.55, base=0.10)
OCRE = dict(teinte=OCRE_C * 0.9, pointe=OCRE_S * 0.8)
OCRE_FANE = dict(sombre=coul(0.060, 0.030, 0.014), clair=coul(0.330, 0.215, 0.105))
