"""AELYRA • images de l'Atelier : les quatre humeurs de la matière et les cinq coutures de trempe.

Les humeurs se lisent comme le temps qu'il fait : une eau qui dort, une brise, un plein soleil, un orage. Chacune a sa silhouette,
pour se reconnaître sans sa couleur. Les coutures sont de vrais fils dans l'acier, et chacune raconte son geste : la marée de Faufiline,
le midi d'Horodatin, les onze nœuds de Tiendebout, l'unique coup d'Enclumine, les deux fils de Tasselise.

    python atelier.py --kit <dossier du kit> --sortie DOSSIER
    python atelier.py --kit … --sortie DOSSIER --livrer DESTINATION

Provenance : création originale, procédurale, sans ressource tierce.
"""
import math
import sys

import numpy as np

import pieces
from pieces import astre, cerner, cercle, dorer, fil, fuseau, galber, lisse, planche, plaque, tige
from traces import arrondi

# Lumière de chaque fil : la gaine, puis le cœur, presque blanc.
FILS = dict(marine=((40, 168, 214), (214, 248, 255)), noon_gold=((255, 190, 60), (255, 250, 222)), pale_hemp=((214, 190, 130), (255, 246, 220)), ember=((255, 92, 24), (255, 238, 184)),
            twin_pearl=((226, 120, 232), (255, 222, 255)))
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


def point(x0, y0, x1, y1, r):
    """Un point de couture : il sort d'un trou, passe sur l'acier et replonge."""
    return [(x0, y0), ((2 * x0 + x1) / 3, (2 * y0 + y1) / 3), ((x0 + 2 * x1) / 3, (y0 + 2 * y1) / 3), (x1, y1)], ((0, r * .5), (.22, r), (.78, r), (1, r * .5))


def maree():
    """Points devant, posés sur une houle : la lame a passé une marée dans l'eau."""
    y = lambda x: MILIEU + 2.5 * math.sin((x - CENTRE) / 40 * 2 * math.pi)
    return [point(x, y(x), x + 8.4, y(x + 8.4), 1.2) for x in CENTRE - 4.2 + 12 * np.arange(-5.5, 6)]


def midi():
    """Une ligne droite et ses heures : la plus haute est au milieu, et n'a pas d'ombre."""
    heures = [point(CENTRE + 10.4 * k, MILIEU - 4.2 + .36 * abs(k), CENTRE + 10.4 * k, MILIEU + 4.2 - .36 * abs(k), .95) for k in range(-6, 7) if k]
    return [([(9, MILIEU), (56, MILIEU), (104, MILIEU), (151, MILIEU)], ((0, .2), (.5, 1.), (1, .2))), *heures]


def noeuds():
    """Onze nœuds, comptés à voix haute."""
    return [CENTRE + 12.6 * k for k in range(-5, 6)]


def tours():
    """Un nœud : quatre tours serrés, et le tonneau qu'ils font."""
    return [([(x + d - .5, MILIEU - h), (x + d - .17, MILIEU - h / 3), (x + d + .17, MILIEU + h / 3), (x + d + .5, MILIEU + h)], ((0, .6), (.2, .92), (.8, .92), (1, .6)))
            for x in noeuds() for d, h in ((-2.55, 2.7), (-.85, 3.5), (.85, 3.5), (2.55, 2.7))]


def corde():
    x = np.arange(8., 152.2, .8)
    return [([(u, MILIEU + .9 * math.sin((u - CENTRE) * 1.3 + p)) for u in x], ((0, .3), (.02, .95), (.98, .95), (1, .3))) for p in (0, math.pi)]


def eclair():
    """Un seul coup : il entre au milieu et court dans la lame jusqu'aux deux bouts."""
    alea, out = np.random.default_rng(12), []
    for sens in (-1, 1):
        ligne = [(float(CENTRE), float(MILIEU))]
        while 11 < ligne[-1][0] < 149:
            x, y = ligne[-1]
            ligne.append((x + sens * alea.uniform(3.4, 6.6), float(np.clip(MILIEU + (-1) ** len(ligne) * alea.uniform(.5, 2.8) * (1 - abs(x - CENTRE) / 95), 5, 15))))
        out.append((ligne, ((0, 2.1), (.35, 1.1), (1, .12))))
        for k in (2, 5, 8, 11):
            x, y = ligne[k]
            haut = -1 if y < MILIEU else 1
            out.append(([(x, y), (x + sens * 3., y + haut * 1.5), (x + sens * 5., y + haut * 3.4)], ((0, .75), (1, .08))))
    return out


PAS = 23.4                                                        # d'une perle à l'autre


def brin(sens):
    """Un des deux fils : ils se croisent, et ne se lâchent plus."""
    x = np.arange(CENTRE - 3 * PAS, CENTRE + 3 * PAS + .1, 1.17)
    return [([(u, MILIEU + sens * 3.9 * math.sin((u - CENTRE) / PAS * math.pi)) for u in x], 1.1)]


def perles():
    return [(CENTRE + PAS * k, 3.1 if k == 0 else 2.1) for k in range(-3, 4)]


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


def trous(a, traits, r=1.1):
    for q, _ in traits:
        for x, y in (q[0], q[-1]):
            a.gemme(x, y, r, a.laque, z=-.35)


@couture("marine", maree, briller(*FILS["marine"], maree))
def marine(a, clair):
    trous(a, maree())
    for q, r in maree():
        a.tube(q, r, clair, z=.7, pas=.5, hauteur=((0, -1.2), (.25, .5), (.75, .5), (1, -1.2)))


@couture("noon_gold", midi, briller(*FILS["noon_gold"], midi, sauf=((CENTRE, MILIEU, 5.4),)), lueur(CENTRE, MILIEU, 3., 3., (255, 250, 224), .75), lueur(CENTRE, MILIEU, 15, 8, (255, 206, 96), .3, DEDANS))
def or_de_midi(a, clair):
    for q, r in midi():
        a.tube(q, r, clair, z=.7 if q[0][1] != MILIEU else .2, pas=.5)
    trous(a, midi()[1:], .9)
    astre(a, CENTRE, MILIEU, (6.6, 4.9) * 6, 3.2, z=1.4, pente=50)
    a.gemme(CENTRE, MILIEU, 2.5, lumineux("Midi", (255, 236, 180), .6, .2), z=1.6)


@couture("pale_hemp", lambda: corde() + tours(), briller(*FILS["pale_hemp"], corde, halo=.75, vif=.12))
def chanvre_pale(a, _):
    chanvre = lumineux("Chanvre", (206, 178, 122), .07, .75)
    for k, (q, r) in enumerate(corde()):
        a.tube(q, r, chanvre, z=.7, pas=.35, hauteur=tuple((i / 240, .6 * math.cos((8. + 144 * i / 240 - CENTRE) * 1.3 + k * math.pi)) for i in range(241)))
    for q, r in tours():
        a.tube(q, r, chanvre, z=1.1, pas=.35, hauteur=((0, -1.6), (.14, .1), (.32, 1.3), (.5, 1.75), (.68, 1.3), (.86, .1), (1, -1.6)))


@couture("ember", eclair, briller(*FILS["ember"], eclair, halo=1.15), lueur(CENTRE, MILIEU, 4.2, 3.2, (255, 238, 190), .8, DEDANS), lueur(CENTRE, MILIEU, 17, 7, (255, 120, 40), .3, DEDANS))
def braise(a, clair):
    for q, r in eclair():
        a.tube(q, r, clair, z=.1, pas=.5)


@couture("twin_pearl", lambda: [(q, ((0, w), (1, w))) for s in (1, -1) for q, w in brin(s)] + [([(x - r, MILIEU), (x + r, MILIEU)], ((0, .2), (.5, r), (1, .2))) for x, r in perles()], briller((255, 226, 190), (255, 252, 240), lambda: brin(-1), halo=.5, vif=.8, sauf=[(x, MILIEU, r) for x, r in perles()]),
         briller(*FILS["twin_pearl"], lambda: brin(1), halo=.8, vif=.85, sauf=[(x, MILIEU, r) for x, r in perles()]))
def perle_double(a, clair):
    from orfevre import matiere
    for s, m in ((1, clair), (-1, lumineux("Autre", (250, 236, 214), .7))):
        (q, r), = brin(s)
        a.tube(q, r, m, z=.9, pas=.5, hauteur=tuple((i / 120, .7 * s * math.cos((i / 20 - 3) * math.pi)) for i in range(121)))
    perle = matiere("Perle", **{"Base Color": (.93, .84, .90, 1.), "Roughness": .16, "Emission Color": (1., .86, .95, 1.), "Emission Strength": .16, "Coat Weight": 1., "Coat Roughness": .03, "Subsurface Weight": .4, "Subsurface Radius": (2., 1.4, 1.6), "Subsurface Scale": .8})[0]
    for x, r in perles():
        a.gemme(x, MILIEU, r, perle, z=2.2)


if __name__ == "__main__":
    if "--seules" not in sys.argv:
        sys.argv += ["--seules", ",".join(AJOUTS)]
    pieces.principal()
