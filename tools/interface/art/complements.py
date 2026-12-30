"""AELYRA • pièces ajoutées après le premier assemblage : boussole de la carte, point de chemin, voile du monde.

À quoi il sert : complète `pieces.py`, avec les mêmes outils, les mêmes options et le même manifeste.

    python complements.py --kit <dossier du kit> --sortie DOSSIER
    python complements.py --kit … --sortie DOSSIER --livrer DESTINATION

Provenance : création originale, procédurale, sans ressource tierce.
"""
import math
import sys

import numpy as np

import pieces
from pieces import cercle, dorer, encrer, fil, laque, lisse, planche, rose

AJOUTS = ("BoussoleCarte", "FiletTitre", "Point", "Voile")


# ================================================================ Boussole du journal
def _cadran(t, m):
    """Cadran d'eau profonde : ondes concentriques à peine visibles, lueur de jade sous la rose."""
    r = np.sqrt((t.x - 80) ** 2 + (t.y - 80) ** 2)
    t.eclairer((58, 150, 138), np.exp(-(r / 30) ** 2) * .34 * m)
    for k, rayon in enumerate((20, 28.5, 36)):
        t.eclairer((96, 190, 180), np.exp(-((r - rayon) / .55) ** 2) * (.16 - .03 * k) * m)
    t.poser((2, 8, 11), lisse(r, 40, 52) * .5 * m)


POINTS = ((80, 21), (139, 80), (80, 139), (21, 80))

@planche("BoussoleCarte", (0, 0, 160, 160), (1024, 1024),
         fonds=(laque(cercle(80, 80, 52), dict(haut=(5, 24, 30), bas=(8, 42, 46), reflet=(70, 150, 146)), alpha=.97, grain=.5, chant=.5, decor=_cadran),),
         ombre=.8, visible=(6, 6, 148, 148), apres=(dorer(),))
def boussole_carte(a):
    a.anneau(80, 80, 53., 2.6, z=1.6)
    a.anneau(80, 80, 57.4, 1.1, a.bronze, z=.6)
    a.anneau(80, 80, 49.4, .8, a.or_pale, z=1.8)
    a.anneau(80, 80, 33., .36, a.bronze, z=.4)
    for k in range(48):
        if k % 12 in (11, 0, 1):
            continue                                       # la place des lettres
        u = math.radians(k * 7.5)
        r0 = 43.4 if k % 6 == 0 else 45.6
        a.tube([(80 + r0 * math.cos(u), 80 + r0 * math.sin(u)), (80 + 48 * math.cos(u), 80 + 48 * math.sin(u))], .55 if k % 6 == 0 else .32, a.bronze, z=.5)
    # Écume entre les lettres : quatre paires de volutes qui serrent l'anneau.
    for k in range(4):
        u = math.radians(45 + 90 * k)
        def arc(r, d0, d1, n=14):
            return [(80 + (r + 3.2 * math.sin(math.pi * i / n)) * math.cos(u + math.radians(d0 + (d1 - d0) * i / n)),
                     80 + (r + 3.2 * math.sin(math.pi * i / n)) * math.sin(u + math.radians(d0 + (d1 - d0) * i / n))) for i in range(n + 1)]
        fil(a, arc(57.6, -27, 3), ((0, .12), (.6, 1.3), (1., .12)), z=1.)
        fil(a, arc(57.6, 27, -3), ((0, .12), (.6, 1.3), (1., .12)), a.or_pale, z=1.2)
        a.losange(80 + 62.6 * math.cos(u), 80 + 62.6 * math.sin(u), 1.9, 1.9, a.or_pale, z=1.6)
    for x, y in POINTS:
        a.surface(cercle(x, y, 11.8), a.onde[0], z=3.4, epaisseur=.6, biseau=.3)      # cache l'anneau sous la lettre
        a.anneau(x, y, 12.4, 1.7, z=4.)
        a.anneau(x, y, 10.4, .5, a.or_pale, z=4.)
    rose(a, 80, 80, 45, z=3., est=1.)
    a.gemme(80, 80, 3.4, a.jade_clair, z=11.)


# ================================================================ Filet centré sous un titre, à la plume
def _demi(f):
    return [([(f(7), 10), (f(70), 10), (f(142), 10)], ((0, .15), (.5, 1.), (1., 1.3))),
            ([(f(134), 6.8), (f(141), 10), (f(134), 13.2)], ((0, .3), (.5, .9), (1., .3)))]

@planche("FiletTitre", (0, 0, 320, 20), (1024, 64), peinte=True, ombre=0., visible=(6, 2, 308, 16), marge=.5,
         fonds=(dict(peintre=encrer([*_demi(lambda x: x), *_demi(lambda x: 320 - x), ([(160, 2.8), (167.2, 10), (160, 17.2), (152.8, 10), (160, 2.8)], 1.25)],
                                    [[(160, 6.9), (163.1, 10), (160, 13.1), (156.9, 10)]], teinte=(104, 66, 34), force=.96)),),
         apres=(lambda t: t.c.__setitem__((..., 3), t.c[..., 3] * lisse(t.x, 4, 90) * lisse(320 - t.x, 4, 90)),))
def filet_titre(a): pass


# ================================================================ Chemin et voile
def _point(t):
    r = np.sqrt((t.x - 16) ** 2 + (t.y - 16) ** 2)
    t.poser((4, 40, 36), (1 - lisse(r, 4.6, 8.4)) * .55)       # se lit sur le bois clair comme sur l'eau
    t.poser((86, 236, 200), np.exp(-(r / 6.2) ** 2) * .55)
    t.poser((122, 250, 216), 1 - lisse(r, 4.1, 4.9))
    t.poser((236, 255, 249), 1 - lisse(r, 2.0, 3.0))

@planche("Point", (0, 0, 32, 32), (128, 128), peinte=True, ombre=0., marge=1., visible=(11, 11, 10, 10), apres=(_point,))
def point(a): pass


def _voile(t):
    """Assombrit le monde derrière un écran : le centre reste lisible, les bords plongent dans la nuit d'Oréa."""
    r = np.sqrt(((t.x - 480) / 560) ** 2 + ((t.y - 262) / 330) ** 2)
    grain = np.random.default_rng(5).random(r.shape, np.float32) - .5
    t.c[..., :3] = np.array((4, 12, 17), np.float32) / 255
    t.c[..., 3] = np.clip(.56 + .34 * lisse(r, .25, 1.35) + grain * 1.6 / 255, 0, 1)

@planche("Voile", (0, 0, 960, 540), (960, 540), peinte=True, ombre=0., marge=0., apres=(_voile,))
def voile(a): pass


if __name__ == "__main__":
    if "--seules" not in sys.argv:
        sys.argv += ["--seules", ",".join(AJOUTS)]
    pieces.principal()
