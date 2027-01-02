"""AELYRA • images de l'Atelier : les quatre humeurs de la matière et les cinq coutures de trempe.

Les humeurs se lisent comme le temps qu'il fait : une eau qui dort, une brise, un plein soleil, un orage. Chacune a sa silhouette,
pour se reconnaître sans sa couleur. Les coutures sont de vrais fils dans l'acier : le point, les mesures et la couleur de chacune
viennent de coutures.py, et ce sont ceux que les armes portent une fois trempées.

    python atelier.py --kit <dossier du kit> --sortie DOSSIER
    python atelier.py --kit … --sortie DOSSIER --livrer DESTINATION

Provenance : création originale, procédurale, sans ressource tierce.
"""
import math
import sys

import numpy as np

import pieces
from pieces import astre, cerner, cercle, dorer, fil, fuseau, galber, lisse, planche, plaque, tige
from coutures import PALIERS, PAS, RUBAN, ecran, nacre, point as maille
from traces import arrondi


def coeur(teinte):
    """Au milieu du fil, la lumière blanchit."""
    return tuple(round(c + (255 - c) * .72) for c in teinte)


# Lumière de chaque fil : la gaine, puis le cœur, presque blanc.
FILS = {nom: (ecran(couleur), coeur(ecran(couleur))) for nom, _, couleur, _ in PALIERS}
SECONDE = ecran(PALIERS[-1][3])
AJOUTS = (*(f"Humeur_{h}" for h in ("calm", "supple", "bright", "sulky")), *(f"Couture_{f}" for f in FILS))


def lumineux(nom, teinte, force, rugueux=.42):
    """Une matière qui garde son volume et porte sa propre lumière."""
    from orfevre import matiere
    c = tuple((v / 255) ** 2.2 for v in teinte)
    return matiere(nom, **{"Base Color": (*c, 1.), "Roughness": rugueux, "Emission Color": (*c, 1.), "Emission Strength": force, "Coat Weight": .3, "Coat Roughness": .12})[0]


def lueur(x, y, rx, ry, teinte, force, dans=None):
    """Un reflet doux, peint après le rendu."""
    def f(t):
        t.eclairer(teinte, np.exp(-((t.x - x) / rx) ** 2 - ((t.y - y) / ry) ** 2) * force * (t.masque(dans) if dans else 1.))
    return f


# ================================================================ Les humeurs, cadre de 64 points
def humeur(nom, *retouches):
    return planche(f"Humeur_{nom}", (0, 0, 64, 64), (256, 256), ombre=.42, marge=1., apres=(galber(1.1, .8), dorer(.85, 1.08, 1.14), *retouches, cerner(.85, .80)))


EAU = [(x, y) for x, y in cercle(32, 33, 22.6, 120) if y >= 34.4]


@humeur("calm", lueur(32, 38.6, 3.4, 4.2, (206, 255, 240), .5, EAU), lueur(32, 47, 15, 3.2, (120, 232, 206), .22, EAU))
def calme(a):
    """Une eau qui dort dans sa vasque, une goutte au-dessus, pas une ride."""
    plaque(a, [(x, y) for x, y in cercle(32, 33, 23.4, 120) if y >= 33] + [(8.6, 33)], a.onde[2], z=.1, ep=1.2, biseau=.7)
    a.anneau(32, 33, 24, 1.9, z=1.4)
    a.anneau(32, 33, 21.4, .45, a.or_pale, z=.9)
    tige(a, 8.5, 33, 55.5, 33, ((0, .5), (.5, 1.3), (1, .5)), a.or_pale, z=2.2)
    for y, l in ((40.6, 14.5), (46., 9.)):
        tige(a, 32 - l, y, 32 + l, y, fuseau(.8, .1), a.onde[3], z=1.3)
    plaque(a, "M32 11.6 C 34.6 16.8 37.6 19.8 37.6 23.4 C 37.6 26.8 35 29 32 29 C 29 29 26.4 26.8 26.4 23.4 C 26.4 19.8 29.4 16.8 32 11.6 Z", a.jade_clair, z=1.2, ep=1.6, biseau=1.9, lisse_=4)


@humeur("supple")
def souple(a):
    """Une brise qui s'enroule : trois souffles, du plus long au plus court."""
    fil(a, "M5 33 L 46 33 C 57 33 60.5 24 55.6 19.4 C 51 15.2 44 18 44.6 24 C 45 27.4 49 28.6 51 26.2", ((0, .5), (.25, 2.3), (.72, 2.5), (1, .7)), a.or_icone, z=2.2)
    fil(a, "M11 24 L 30 24 C 38.6 24 41 16.6 37 12.8 C 33.4 9.4 27.6 11.6 28 16.4 C 28.4 19 31.4 20 33 18.2", ((0, .4), (.3, 1.9), (.72, 2.), (1, .6)), a.or_icone, z=1.4)
    fil(a, "M9 42.5 L 38 42.5 C 47 42.5 49.6 50 45.4 54 C 41.6 57.4 35.8 55 36.4 50.2 C 36.8 47.6 39.8 46.8 41.4 48.6", ((0, .4), (.3, 1.9), (.72, 2.), (1, .6)), a.or_icone, z=1.4)
    for d in ("M14 28.5 L 38 28.5", "M18 37.8 L 42 37.8"):
        fil(a, d, fuseau(1., .1), a.jade_vif, z=1.)
    for x, y, r in ((51.4, 24., 2.5), (33.6, 15.6, 1.5), (41.6, 51.4, 1.5)):
        a.gemme(x, y, r, a.jade_vif, z=3.)


@humeur("bright", lueur(29.4, 29., 5., 5., (255, 253, 242), .6), lueur(32, 32, 15, 15, (255, 236, 180), .16))
def claire(a):
    """Plein soleil : rien ne se cache, et surtout pas un défaut."""
    astre(a, 32, 32, (28.5, 21.5) * 8, 16.6, z=.6, pente=52)
    a.surface(cercle(32, 32, 14.4), a.or_grave, z=3.4, epaisseur=1.2, biseau=.4)
    a.anneau(32, 32, 14.4, 1.7, z=4.2)
    a.gemme(32, 32, 11.6, lumineux("Clarte", (255, 214, 140), .16, .14), z=-1.6)


@humeur("sulky")
def tetue(a):
    """Un nuage qui boude : il tourne le dos, et garde son éclair pour lui."""
    from orfevre import matiere
    orage = matiere("Orage", **{"Base Color": (.085, .046, .205, 1.), "Roughness": .40, "Coat Weight": .5, "Coat Roughness": .22, "Specular IOR Level": .5})[0]
    nuage = "M17 43 C 7.6 43 4.4 31.6 13 28.4 C 11.4 18.6 21.4 12.4 28.4 17.6 C 33 8.4 47.4 10.4 48 21.6 C 57.4 21 61.6 31.8 55.6 37.8 C 53.8 41.6 50.4 43 46.6 43 Z"
    plaque(a, nuage, orage, z=.2, ep=2., biseau=2.2)
    for x, y, r in ((15.8, 35., 7.2), (23.8, 26.2, 8.4), (39.2, 23.6, 9.8), (50., 31.4, 7.6), (32., 34.6, 8.2)):      # le ventre du nuage, lobe par lobe
        a.gemme(x, y, r, orage, z=2.6).scale = (1, 1, .32)
    fil(a, nuage, 1.5, z=2.3, ferme=True)
    fil(a, "M20 36.6 C 15.6 36 14.4 32 17.6 30.6 C 21 29.4 23.4 32.6 21.4 34.6", fuseau(1.1, .3), a.or_pale, z=5.8)
    fil(a, "M28.6 26 C 29.4 19.6 38.4 18 41.4 23.4 C 43.4 27.6 38.4 30.6 36 27.8", fuseau(1.25, .3), a.or_pale, z=6.4)
    plaque(a, "M38.5 35 L 26.6 49 L 32.6 49 L 27.8 60 L 42.4 45.4 L 35.8 45.4 L 42.2 35 Z", a.or_pale, z=6.2, ep=1.8, biseau=1.1)


# ================================================================ Les coutures : une lame damassée dans son liseré d'or, un fil de lumière
LARGE, HAUT, MILIEU, CENTRE = 160, 20, 10, 80
BANDE = arrondi(2.6, 2.4, 157.4, 17.6, 3.)
DEDANS = arrondi(3.4, 3.2, 156.6, 16.8, 2.4)


def acier(a):
    from orfevre import _usure, matiere
    m, p = matiere("Acier", Metallic=1., Roughness=.34)
    _usure(m, p, (.115, .150, .172), (.018, .026, .032), 5., .4, .06, bombe=.5)
    return m


def damas(traits, graine):
    """Les veines d'un acier replié cent fois : claires et sombres, jamais droites, et seulement là où l'acier est nu."""
    def f(t):
        t.g = graine                                              # chaque lame a les siennes
        u = t.bruit(30, 5) + .45 * t.bruit(12, 6) + t.y * .03
        nu = t.masque(DEDANS) * (1 - np.clip(t.flou(t.pinceaux(traits()), .25) * 1.6, 0, 1))
        t.c[..., :3] *= (1 + .17 * np.sin(u * 2 * math.pi * 7.5) * nu * (.55 + .9 * np.clip(t.bruit(22, 7), 0, 1)))[..., None]
    return f


CM = 5.2                                                          # points d'écran pour un centimètre d'arme
COTE = 4                                                          # points cousus de part et d'autre du milieu : neuf en tout
BOUTS = ((0, .5), (.16, 1.), (.84, 1.), (1, .5))                  # un fil se pince là où il entre dans l'acier


def rangee(palier):
    """La rangée entière, en points d'écran : chaque brin avec son épaisseur, puis les perles."""
    brins, perles = maille(palier)
    ou = lambda k, x, y: (CENTRE + (k * PAS + x) * CM, MILIEU - y * CM)
    places = range(-COTE, COTE + 1)
    fils = [([ou(k, *q) for q in courbe], r * CM) for k in places for courbe, r in brins]
    if palier == 4:                                               # le premier sommet du chevron n'a pas de voisin pour le barrer
        fils.append(([ou(-COTE - 1, *q) for q in brins[-1][0]], brins[-1][1] * CM))
    return fils, [(*ou(k, x, y), r * CM) for k in places for x, y, r in perles]


def fils(palier):
    return [(q, tuple((t, r * e) for t, e in BOUTS)) for q, r in rangee(palier)[0]]


def depasser(q, r):
    """Le même brin, un peu plus long : ses deux bouts plongent dans les trous."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = q[0], q[1], q[-2], q[-1]
    m, n = r / math.hypot(x1 - x0, y1 - y0), r / math.hypot(x3 - x2, y3 - y2)
    return [(x0 - (x1 - x0) * m, y0 - (y1 - y0) * m), *q[1:-1], (x3 + (x3 - x2) * n, y3 + (y3 - y2) * n)]


def tordu(q, r, phase, tours=2.5):
    """Un des deux torons d'une ficelle qui suit le segment `q`."""
    (x0, y0), (x1, y1) = q
    l, n = math.hypot(x1 - x0, y1 - y0), 36
    nx, ny = (y0 - y1) / l, (x1 - x0) / l
    onde = [r * .46 * math.sin(math.tau * tours * i / n + phase) for i in range(n + 1)]
    return [(x0 + (x1 - x0) * i / n + nx * o, y0 + (y1 - y0) * i / n + ny * o) for i, o in enumerate(onde)]


def teintes(palier=5):
    """La broderie, coupée là où la nacre change de teinte : (les fils, les perles) de la première, puis de la seconde."""
    dit = lambda x: nacre((x - CENTRE) / CM + RUBAN * 1.5)        # une teinte au milieu, l'autre aux deux bouts
    out = [([], []), ([], [])]
    brins, perles = rangee(palier)
    for q, r in brins:
        for bon in (True, False):
            bout = []
            for p in [*q, None]:
                if p and dit(p[0]) == bon:
                    bout.append(p)
                elif bout:
                    if len(bout) > 1:
                        out[not bon][0].append((bout, r))
                    bout = []
    for x, y, r in perles:
        out[dit(x)][1].append((x, y, r))
    return out


def briller(gaine, coeur, traits, halo=1., vif=1., sauf=()):
    """La lueur du fil sur l'acier, puis le cœur de lumière. `sauf` : ce qui passe devant le fil, et garde sa matière."""
    def f(t):
        lignes = [(q, r if isinstance(r, tuple) else ((0, r), (1, r))) for q, r in traits()]
        fils, fins = t.pinceaux(lignes), t.pinceaux([(q, tuple((p, r * .46) for p, r in cles)) for q, cles in lignes])
        bande, devant = t.masque(DEDANS), np.ones_like(fils)
        for x, y, r in sauf:
            devant = np.minimum(devant, 1 - t.masque(cercle(x, y, r)))
        loin, pres = t.flou(fils, 2.8), t.flou(fils, .9)
        t.eclairer(gaine, np.clip(loin / max(1e-4, float(loin.max())) * .5 * halo, 0, 1) * bande * devant)
        t.eclairer(gaine, np.clip(pres * .7 * vif, 0, 1) * bande * devant)
        t.eclairer(coeur, np.clip(t.flou(fins, .28) * vif, 0, 1) * devant)
    return f


def couture(nom, dessus, *lumieres):
    """`dessus` : les traits qui couvrent l'acier."""
    def poser(f):
        def dessin(a):
            a.surface(BANDE, acier(a), z=-1.4, epaisseur=1.4, biseau=.6)
            fil(a, BANDE, .72, a.or_, z=.2, ferme=True)
            f(a, lumineux("Fil", FILS[nom][0], .8))
        return planche(f"Couture_{nom}", (0, 0, LARGE, HAUT), (LARGE * 32 // 10, HAUT * 32 // 10), ombre=.45, marge=.8, apres=(damas(dessus, 7 + list(FILS).index(nom)), *lumieres, cerner(.5, .55)))(dessin)
    return poser


def trouer(a, lieux, r=1.):
    for x, y in lieux:
        a.gemme(x, y, r, a.laque, z=-.35)


@couture("marine", lambda: fils(1), briller(*FILS["marine"], lambda: fils(1)))
def marine(a, clair):
    """Point devant : il sort, il rentre, et laisse passer l'eau entre deux."""
    for q, r in rangee(1)[0]:
        q = depasser([q[0], ((2 * q[0][0] + q[1][0]) / 3, q[0][1]), ((q[0][0] + 2 * q[1][0]) / 3, q[1][1]), q[1]], r)
        trouer(a, (q[0], q[-1]), 1.2)
        a.tube(q, tuple((t, r * e) for t, e in BOUTS), clair, z=.7, pas=.5, hauteur=((0, -1.3), (.24, .5), (.76, .5), (1, -1.3)))


@couture("noon_gold", lambda: fils(2), briller(*FILS["noon_gold"], lambda: fils(2), halo=.8, vif=.8))
def or_de_midi(a, clair):
    """Point arrière : chacun revient toucher le précédent, et la ligne ne s'arrête plus."""
    trouer(a, [(CENTRE + (k + .5) * PAS * CM, MILIEU) for k in range(-COTE - 1, COTE + 1)], 1.5)
    for q, r in rangee(2)[0]:
        a.tube(depasser(q, r * .7), tuple((t, r * e) for t, e in ((0, .45), (.14, .95), (.5, 1.), (.86, .95), (1, .45))), clair, z=.9, pas=.5, hauteur=((0, -1.5), (.2, .4), (.8, .4), (1, -1.5)))


@couture("pale_hemp", lambda: fils(3), briller(*FILS["pale_hemp"], lambda: fils(3), halo=.55, vif=.34))
def chanvre_pale(a, _):
    """Point de croix, en ficelle : le second brin passe toujours par-dessus le premier."""
    chanvre = lumineux("Chanvre", (226, 205, 158), .16, .7)
    for i, (q, r) in enumerate(rangee(3)[0]):
        dessus = i % 2
        trouer(a, q, 1.15)
        for phase in (0, math.pi):
            a.tube(tordu(q, r, phase), tuple((t, r * .72 * e) for t, e in BOUTS), chanvre, z=.8, pas=.3,
                   hauteur=tuple((k / 36, (-1.2 if k in (0, 36) else min(k, 36 - k) / 18 * (2.1 if dessus else .5)) + r * .46 * math.cos(math.tau * 2.5 * k / 36 + phase)) for k in range(37)))


@couture("ember", lambda: fils(4), briller(*FILS["ember"], lambda: fils(4), halo=1.05, vif=.9))
def braise(a, clair):
    """Point de chevron : la ligne se brise à chaque coup, et chaque sommet est barré."""
    for q, r in rangee(4)[0]:
        plat = q[0][1] == q[1][1]
        if plat:
            trouer(a, q, 1.1)
        a.tube(depasser(q, r * .6) if plat else q, tuple((t, r * e) for t, e in (BOUTS if plat else ((0, .9), (1, .9)))), clair, z=1.5 if plat else .5, pas=.5, hauteur=((0, -1.6), (.25, .2), (.75, .2), (1, -1.6)) if plat else None)


def une_teinte(i):
    return briller(*(FILS["twin_pearl"] if not i else (SECONDE, coeur(SECONDE))), lambda: [(q, r) for q, r in teintes()[i][0]], halo=.75, vif=.85, sauf=[p for t in teintes() for p in t[1]])


@couture("twin_pearl", lambda: [(q, r) for t in teintes() for q, r in t[0]] + [([(x - r, y), (x + r, y)], ((0, .2), (.5, r), (1, .2))) for t in teintes() for x, y, r in t[1]], une_teinte(0), une_teinte(1))
def perle_double(a, clair):
    """Broderie perlée : deux fils qui s'enlacent, et dans chaque boucle une perle de l'autre teinte."""
    from orfevre import matiere
    for (brins, perles), couleur, corps in zip(teintes(), (FILS["twin_pearl"][0], SECONDE), (clair, lumineux("Autre", SECONDE, .8))):
        for q, r in brins:
            haut = 1 if q[len(q) // 2][1] < MILIEU else -1
            a.tube(q, r, corps, z=.8, pas=.4, hauteur=tuple((i / 12, .5 * haut * math.cos(math.pi * i / 6)) for i in range(13)))
        nacree = tuple((c / 255 * .72 + .28) ** 2.2 for c in couleur)
        perle = matiere(f"Perle_{couleur[0]}", **{"Base Color": (*nacree, 1.), "Roughness": .15, "Emission Color": (*nacree, 1.), "Emission Strength": .28, "Coat Weight": 1., "Coat Roughness": .03, "Subsurface Weight": .3, "Subsurface Radius": (1.4, 1.2, 1.4), "Subsurface Scale": .5})[0]
        for x, y, r in perles:
            a.gemme(x, y, r, perle, z=1.7)


if __name__ == "__main__":
    if "--seules" not in sys.argv:
        sys.argv += ["--seules", ",".join(AJOUTS)]
    pieces.principal()
