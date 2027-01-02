"""Les sons de la hache : de la vraie pierre d'abord.

Blocs lâchés, falaise de carrière, tir de mine, canon, bâtons qui fendent l'air : les prises de design/vfx/prises.json
portent le son, le calcul ne fait que l'attaque, le poids et ce qui suit la fiche. Sa signature est l'effeuillage : la
terre s'ouvre couche après couche, des craquements secs de plus en plus serrés, jamais un tintement.

Repère et règles : ceux de sons.py. Les instants viennent de design/vfx/coupes.json (où passe le fer) et des mêmes lois
que matieres/formes.hlsl (quand une ardoise retombe) ; ils ne sont recopiés nulle part.
"""
from functools import lru_cache
import json

import numpy as np

import gestes
from sons import LAMES, air, appuis, armure, caillou, chutes, clic, craquements, craquer, frappe, hasard3, pas, racler, traine

ORIGINE = (0., 0., 0.)
SECS, FALAISE, SOURDS = (0, 1, 2), (3, 4, 5), (6, 7)  # « roche_casse » : claquements secs, éclats de falaise, gros blocs longs
MINE, CANON, ARBRE, BLOC = range(4)  # « grave »
COUP = ((0, 1), (.08, .80), (.20, .34), (.45, .14), (1., .07), (2.4, .02))  # un grand choc : il lâche vite, le lieu garde le reste
COULE = ((0, .15), (.10, .55), (.30, 1), (.60, .50), (1.1, .20), (2.5, .04))  # l'éboulement qui suit : il vient après le coup, puis s'épuise
ENFLE = ((0, .03), (.30, .16), (.50, .50), (.64, 1), (.74, 1))  # ce qui monte avant le grand coup


# ---- ce que dit l'image
@lru_cache(maxsize=16)
def coupe(technique, nom=None):
    toutes = json.loads((gestes.RACINE / "design/vfx/coupes.json").read_text("utf-8"))["gestes"][technique]
    return next(c for c in toutes if nom in (None, c["nom"]))


def passage_du_fer(technique, parts, nom=None):
    """Quand et où passe le fer, pour des parts 0..1 de la coupe."""
    c = coupe(technique, nom)
    t, a = np.array(c["tete"]).T
    x, y, z, w = c["tour"]
    angle = c["angle"] + c["ouverture"] * np.asarray(parts, float)
    p = np.stack([np.cos(angle), np.sin(angle), 0 * angle], -1) * c["rayon"]
    u = np.array([x, y, z])
    return np.interp(parts, a, t), p + 2 * np.cross(u, np.cross(u, p) + w * p) + c["centre"]


def ardoises(n, taille, attente, etale, sol, leve, graine, total=None):
    """Quand touchent le sol les ardoises levées par le fer, leur rang 0..1 et leur taille : forme_feuillet (formes.hlsl)."""
    i, s, r = np.arange(n, dtype=np.float32), np.float32(graine), np.float32
    h, g = hasard3(i * r(5.91) + s * r(61.)), hasard3(i * r(2.37) + s * r(43.) + r(7.))
    rang = (i + .15 + .7 * h[:, 0]) / (total or n)
    ventre = np.clip(np.clip(rang, 0, 1) ** .95 * np.clip(1 - rang, 0, 1) ** .32 * 1.78, 0, 1)
    grandes = taille * (.62 + .50 * g[:, 0]) * (.46 + .54 * ventre) * np.where(i % 2 < 1, 1, .62)
    haut = np.maximum(sol + leve * (.25 + .75 * g[:, 2]), .02)
    return sorted((float(a), float(b), float(c)) for a, b, c in zip(attente + rang * etale + .06 * g[:, 2] + np.sqrt(haut / 6.6), rang, grandes))


def dressees(n, rayon, tenue, etale, graine, recul=0.):
    """Quand s'effondrent les lames d'une couronne, leur place et leur hauteur 0..1 : forme_dalle, motif 2 (formes.hlsl)."""
    i, s, r = np.arange(n, dtype=np.float32), np.float32(graine), np.float32
    h, g = hasard3(i * r(5.91) + s * r(61.)), hasard3(i * r(2.37) + s * r(43.) + r(7.))
    a = 6.2831853 * (i + .15 + .7 * h[:, 0]) / n
    return sorted((float(t), (float(np.cos(b) * rayon), float(np.sin(b) * rayon), 0.), float(k))
                  for t, b, k in zip(tenue * (.8 + .4 * g[:, 0]) + h[:, 0] * etale + .16, a, .45 + .55 * g[:, 1]))


# ---- briques de pierre
def feuille(s, quand, force, lieu, ton=1.):
    """Une couche d'ardoise qui se décolle : un craquement sec, sans coup sourd ni note."""
    s.prise("roche_casse", quand, force, lieu, 1.5 * ton, bas=260, haut=9500, duree=.060, numero=SECS)
    s.prise("bois_fend", quand + .001, force * .55, lieu, 1.25 * ton, bas=420, haut=8000, duree=.045)
    s.poser(craquer(s.rng, 900, 7500, ((0, 1, .0022), (.004, .6, .003), (.009, .4, .003))), quand, force * .28, lieu)


def effeuiller(s, instants, lieux, force=1., grave=1.25, aigu=.80):
    """La signature de la hache : les couches de la terre s'ouvrent l'une après l'autre, de plus en plus lourdes."""
    n = len(instants)
    for i, (t, l) in enumerate(zip(instants, lieux)):
        a = i / max(n - 1, 1)
        feuille(s, max(float(t), 0), force * (.35 + .65 * a) * s.rng.uniform(.75, 1.1), l, grave + (aigu - grave) * a)


def ardoise_posee(s, quand, taille, force, lieu):
    """Une lame de pierre qui retombe à plat : plus elle est grande, plus elle est basse et longue."""
    ton = float(np.clip((.26 / taille) ** .55, .55, 1.9))
    s.prise("pierre_chute", quand, force, lieu, ton, bas=70 + 40 * ton, duree=min(.10 + .55 * taille, .55))
    s.prise("roche_casse", quand + .002, force * .38, lieu, ton * 1.3, bas=300, haut=8000, duree=.05, numero=SECS)
    s.poser(caillou(s.rng, max(taille, .10)), quand, force * .22, lieu)


def bloc(s, quand, force, lieu, ton, duree):
    """Un gros bloc qui touche : la prise ralentie, et dessous le poids de la pierre."""
    s.prise("pierre_chute", quand, force, lieu, ton, bas=36, duree=duree)
    s.poser(frappe(130 * ton, 58 * ton, .055, .02, 1.5), quand, force * .30, lieu)
    s.poser(caillou(s.rng, .28 / ton), quand + .002, force * .22, lieu)


def coup_de_pierre(s, poids, l=ORIGINE, sec=1.):
    """Le fer entre dans la roche : claquement, cassure, bloc qui prend le choc, gravier. poids : 1 pour un coup ordinaire."""
    r, k = s.rng, poids ** -.35
    s.poser(clic(4600 * s.ton, .0003), 0, .55 * sec, l)
    s.prise("roche_casse", 0, 1.15, l, .96 * k * s.ton, bas=42, duree=.26 * poids, numero=SECS)
    s.prise("roche_casse", .004, .62 * sec, l, 1.05 * k, bas=180, duree=.20 * poids, numero=(4, 5), calee="fort")
    s.prise("bois_fend", 0, .85 * sec, l, .62 * k, bas=95, haut=6500, duree=.20 * poids)
    s.prise("grave", 0, .72, l, 1.35 * k, bas=34, haut=2600, duree=.24 * poids, numero=BLOC, calee="fort")
    s.poser(frappe(185 * s.ton, 66 * k, .050 * poids, .016, 2.), 0, .62 * poids, l)
    s.poser(craquer(r, 1500, 9000), .001, .42 * sec, l)
    s.prise("eboulis", .022, .30 * poids ** .5, l, 1.2 * k, bas=320, duree=.34 * poids, numero=0, de=1.38)
    s.prise("gravier", .030, .30 * poids ** .5, l, 1.05 * k, bas=500, duree=.36 * poids, calee="fort")
    s.poser(craquements(r, .22 * poids, ((0, 900), (.06, 420), (.22, 40)), ((0, .5), (.02, 1), (.22, .1)), ((0, 3200), (.22, 5200)), 1.6, .0008, 2., s.k), .004, .22, l)


def effort(s, quand, force, ton=.8):
    """Le corps derrière l'arme : cuir qui travaille, manteau qui claque."""
    s.prise("cuir_tord", quand, .30 * force, (0, .1, 1.2), ton, bas=180, duree=.16, calee="fort")
    s.prise("cape", quand + .02, .42 * force, (0, 0, 1.), ton, bas=85, duree=.20, calee="fort")


def fauchage(s, technique, sommet, force=1., nom=None, ton=.62, montee=.13):
    """L'air lourd d'un fer large : trois vrais bâtons ralentis, dont le sommet tombe quand le fer va le plus vite."""
    _, p = passage_du_fer(technique, (.35, .55, .75), nom)
    onde = ((-montee, 0), (-montee * .5, .16), (-montee * .2, .55), (0, 1), (.045, .60), (.11, .18), (.20, 0))
    s.prise("souffle", sommet, 1.15 * force, p[1], ton, bas=48, haut=3200, numero=(0, 1, 2), calee="pic", enveloppe=onde)
    s.prise("souffle", sommet - .012, .70 * force, p[0], ton * 1.35, bas=110, haut=5200, numero=(5, 6, 7), calee="pic", enveloppe=onde)
    s.prise("souffle", sommet + .010, .45 * force, p[2], ton * .80, bas=40, haut=900, numero=3, calee="pic", enveloppe=onde)


# ---- Coup de Strate
def geste_strate(s):
    air(s, "ab_axe_1", .40, LAMES["hache"], .42)
    fauchage(s, "ab_axe_1", .128)
    effort(s, .02, .8)
    effeuiller(s, *passage_du_fer("ab_axe_1", np.linspace(.06, .42, 6)), .42)
    appuis(s, "ab_axe_1", .40)


def impact_strate(s):
    coup_de_pierre(s, 1.)
    armure(s, .012, .30, (0, .2, 0), 3, .06, .85)
    traine(s, .30, .06)


def retombe_strate(s):
    """Les écailles restées en l'air se posent dans l'ordre du coup."""
    for t, rang, taille in ardoises(26, .33, .30, .42, .80, .22, .12):
        _, p = passage_du_fer("ab_axe_1", (rang,))
        ardoise_posee(s, t, taille, .9 * (taille / .3) ** .8 * s.rng.uniform(.7, 1.1), p[0] * (1.15, 1.15, 0))
    s.prise("eboulis", .10, .30, (1.4, 0, 0), 1.25, bas=420, duree=.8, numero=3, de=1.45)


# ---- Bond de faille
def geste_bond(s):
    """Le sol se cabre sous le pied d'appel, puis la hache tombe de haut."""
    pas(s, 0, 1.2, (0, .1, 0), 1.3)
    s.prise("roche_casse", 0, .75, (0, 0, 0), .85, bas=55, duree=.20, numero=SECS)
    s.prise("eboulis", .010, .36, (-.4, 0, 0), 1.35, bas=300, duree=.32, numero=1)
    effort(s, .015, 1.1, .74)
    air(s, "ab_axe_4", .36, LAMES["hache"], .42)
    fauchage(s, "ab_axe_4", .225, 1.15, None, .58, .20)


def sol_bond(s):
    """La hache et le corps arrivent ensemble : une couronne d'ardoise se dresse sur deux mètres et demi. Origine : le centre de la zone."""
    l = np.zeros(3)
    coup_de_pierre(s, 1.35, l)
    s.prise("grave", 0, .80, l, 1.05, bas=30, duree=.70, numero=CANON, calee="fort", enveloppe=COUP)
    s.poser(frappe(112, 40, .12, .045, 2.2, .9), .001, .66, l)
    a = np.linspace(0, 2 * np.pi, 9)[:-1] + .3
    effeuiller(s, .006 + .010 * np.arange(8), l + np.stack([1.9 * np.cos(a * 3), 1.9 * np.sin(a * 3), 0 * a + .3], -1), .60, 1.15, .72)
    for c in (-1, 1):
        s.prise("roche_casse", .016 + .010 * c, .60, l + (.4, 1.7 * c, 0), .74, bas=60, duree=.32, numero=FALAISE)
    s.prise("eboulis", .050, .30, l, .92, bas=130, duree=1.35, numero=0, de=1.38, enveloppe=COULE)
    traine(s, .55, .09)


def retombe_bond(s):
    for t, p, haut in dressees(16, 1.75, .42, .05, .18):
        ardoise_posee(s, t, .24 + .30 * haut, .75 * haut * s.rng.uniform(.7, 1.1), p)
    for t, p, taille, v, rang in chutes((((2., 8., 1.05, .9), 12., .15, .04, 30, .6, 0.),)):
        ardoise_posee(s, t, max(taille, .05), .55 * min((taille / .12) ** .9 * (v / 5), 1.4), p)


# ---- Éboulement
def geste_eboulement(s):
    """Le fer laboure la dalle, puis arrache la terre vers l'avant."""
    air(s, "ab_axe_6", .80, LAMES["hache"], .34)
    effort(s, .12, .7, .7)
    s.prise("eboulis", .05, .26, (.6, 0, 0), .60, bas=60, haut=900, duree=.50, numero=2, de=1.2)  # le sol tremble déjà
    l = passage_du_fer("ab_axe_6", (.25,))[1][0] * (1, 1, 0)
    racler(s, .44, .17, ((0, .3), (.06, 1), (.17, .9)), .55, l)
    s.prise("eboulis", .44, .85, l, 1.7, bas=380, duree=.18, numero=3, de=1.42)
    s.prise("roche_casse", .455, .60, l, 1.1, bas=160, duree=.15, numero=(4, 5), calee="fort")
    fauchage(s, "ab_axe_6", .588, 1.05, None, .60, .15)
    effeuiller(s, np.linspace(.500, .592, 6), passage_du_fer("ab_axe_6", np.linspace(.05, .42, 6))[1], .55, 1.3, .9)
    appuis(s, "ab_axe_6", .45)


def tranchee(s):
    """La terre s'ouvre devant le héros et court jusqu'à huit mètres : chaque lame qui se dresse est plus loin et plus lourde."""
    r = s.rng
    coup_de_pierre(s, 1.3, (1.3, 0, 0))
    s.prise("grave", .004, .90, (2.6, 0, 0), 1.10, bas=30, duree=1.5, numero=MINE, calee="fort", enveloppe=COUP)
    s.poser(frappe(104, 36, .14, .05, 2., 1.0), .002, .60, (2., 0, 0))
    for i in range(12):
        a = (i + .5) / 12
        l = (1.45 + 6.3 * a, (1 if i % 2 else -1) * 1.15, .2)
        t = .24 * a * r.uniform(.94, 1.06)
        s.prise("roche_casse", t, .80 + .45 * a, l, 1.12 - .46 * a, bas=60, duree=.22 + .25 * a, numero=SECS + (4, 5))
        feuille(s, t + .012, .50, l, 1.15 - .4 * a)
        if i % 3 == 1:
            bloc(s, t + .02, .60, l, .70 - .15 * a, .45)
    s.prise("roche_casse", .20, .62, (6.5, 0, 0), .72, bas=55, duree=.70, numero=SOURDS)
    s.prise("eboulis", .10, .34, (4.2, -.6, 0), .88, bas=110, duree=2.0, numero=0, de=1.38, enveloppe=COULE)
    s.prise("eboulis", .22, .22, (6., .8, 0), 1.05, bas=200, duree=1.5, numero=3, de=1.42, enveloppe=COULE)
    traine(s, .9, .10)


def retombe_tranchee(s):
    r = s.rng
    for i in range(14):  # les rives se couchent, du héros vers le fond
        a = (i + r.random()) / 14
        t = .24 * a + .62 * r.uniform(.8, 1.2) + .16
        ardoise_posee(s, t, .30 + .35 * a, .75 * r.uniform(.6, 1.1), (1.5 + 6.2 * a, (1 if i % 2 else -1) * 1.25, 0))
    for k in range(5):
        for t, p, taille, v, rang in chutes((((2., 8.5, .95, .8), 12., .16, .04, 10, k * .19 + .05, 1.3 + 6.4 * (k + .5) / 5),)):
            if taille > .05:
                ardoise_posee(s, t + .02 + .04 * k, taille, .50 * min((taille / .12) ** .9 * (v / 5), 1.4), p)


# ---- Éclat de la Fracture
def appel_fracture(s):
    """Un tour de hache, et tout ce qui est au sol se met à monter : un éboulement joué à l'envers, qui s'arrête net."""
    air(s, "ab_axe_8", 1.0, LAMES["hache"], .28)
    fauchage(s, "ab_axe_8", .420, .70, "tour", .56, .18)
    effort(s, .22, .9, .7)
    effeuiller(s, *passage_du_fer("ab_axe_8", np.linspace(.05, .95, 14), "tour"), .50, 1.35, .85)
    s.prise("eboulis", .32, 1.05, (.8, 0, .6), .84, bas=90, duree=.625, numero=0, de=1.38, envers=True, enveloppe=ENFLE)
    s.prise("eboulis", .30, .60, (-.8, .5, .8), 1.15, bas=260, duree=.65, numero=3, de=1.42, envers=True, enveloppe=ENFLE)
    s.prise("grave", .22, 1.0, (0, 0, 0), .95, bas=28, duree=.735, numero=MINE, envers=True, enveloppe=ENFLE)
    s.prise("bol_chante", .22, .62, (0, 0, -.5), .56, bas=34, haut=1300, duree=.735, numero=4, calee=False, de=1.9, enveloppe=ENFLE)  # la terre gémit
    s.poser(craquements(s.rng, .62, ((0, 30), (.5, 420), (.62, 900)), ((0, .1), (.55, 1), (.62, .8)), ((0, 700), (.62, 2600)), 1.8, .0011, 2., s.k), .33, .34, (0, 0, .5))
    fauchage(s, "ab_axe_8", .955, .90, "chute", .74, .10)
    appuis(s, "ab_axe_8", .45)


def impact_fracture(s):
    """Le sol cède d'un coup sur cinq mètres. Canon, tir de mine et trois blocs lâchés ensemble, sur un grave qui descend ;
    puis presque rien : il faut ce vide pour entendre ensuite les dalles tomber une à une."""
    r, l = s.rng, np.array([.9, 0, 0])
    s.poser(clic(3800, .0004), 0, .9, l)
    coup_de_pierre(s, 1.6, l, 1.15)
    s.prise("grave", 0, 1.25, l, .86, bas=28, duree=.95, numero=CANON, calee="fort", enveloppe=COUP)
    s.prise("grave", .006, 1.15, l, .92, bas=26, duree=2.4, numero=MINE, calee="fort", enveloppe=COUP)
    s.poser(frappe(98, 30, .20, .085, 2.4, 1.5), .001, 1.0, l)
    for i, (c, d) in enumerate(((0, .0), (-1, .013), (1, .024))):
        s.prise("roche_casse", d, 1.05, l + (.5, 1.6 * c, 0), .62 - .05 * i, bas=36, duree=.42, numero=i)
        s.prise("bois_fend", d + .004, .62, l + (.3, 1.2 * c, .2), .46 + .04 * i, bas=85, haut=5200, duree=.34)
    s.prise("enclume", 0, .22, (.9, 0, .4), .24, bas=80, haut=1500, duree=.30, numero=2)  # la masse du fer, sans son chant
    a = np.linspace(0, 2 * np.pi, 11)[:-1]
    for i, b in enumerate(a):  # la cassure court jusqu'au bord
        q = 1.2 + 3.8 * i / 9
        feuille(s, .010 + .024 * i, .95, (q * np.cos(b * 3 + .4), q * np.sin(b * 3 + .4), 0), 1.05 - .045 * i)
    traine(s, 1.2, .10)


def effondrement(s):
    """Dalle après dalle, le sol descend, du héros vers le bord ; l'éboulement continue dessous."""
    r = s.rng
    s.prise("eboulis", .10, .42, (2.4, -.8, -.5), .72, bas=55, duree=2.3, numero=0, de=1.30, enveloppe=COULE)
    s.prise("eboulis", .16, .26, (-1.6, 1.8, -.5), .84, bas=80, duree=1.8, numero=3, de=1.38, enveloppe=COULE)
    for i, t in enumerate((.13, .20, .255, .31, .36, .43, .49, .58, .69, .83)):  # le rythme se lit : serré au bord, puis de plus en plus espacé
        a = i / 9
        q, b = 1.6 + 3.6 * a, i * 2.4
        bloc(s, t + r.uniform(0, .02), (1.15 - .45 * a) * r.uniform(.85, 1.05), (q * np.cos(b), q * np.sin(b), -.4), .70 - .24 * a, .34 + .20 * a)
    for d, n, x, y in ((.20, 6, 2.6, 1.6), (.52, 7, -2.2, -1.4)):
        s.prise("roche_casse", d, .60, (x, y, -.5), .66, bas=42, duree=.90, numero=n)


def gravats_fracture(s):
    """Chaque pierre lancée sonne quand elle touche, à une hauteur qui suit sa taille."""
    for t, p, taille, v, rang in chutes((((3., 11., 1.05, 2.6), 12., .20, .12, 40, .6, 0.), ((2.5, 7., .8, 3.6), 11., .44, .14, 14, .15, 0.))):
        if taille > .055:
            ardoise_posee(s, t, taille, .85 * min((taille / .2) ** .9 * (v / 5) ** 1.1, 1.6), p)
    s.poser(craquements(s.rng, 2.4, ((0, 0), (.3, 0), (.6, 110), (1.3, 60), (2.4, 4)), ((0, .4), (.6, 1), (2.4, .2)), ((0, 2400), (2.4, 4200)), 1.7, .0009, 1.9, s.k), 0, .26, (0, 0, 0))


def retombe_fracture(s):
    """La grande couronne se couche lame après lame, puis le sol se referme d'un coup sourd."""
    for t, p, haut in dressees(20, 4.5, 1.0, .07, .83) + dressees(15, 2.6, .75, .06, .48):
        bloc(s, .12 + t, .80 * haut * s.rng.uniform(.7, 1.1), p, .78 - .26 * haut, .35 + .4 * haut)
    s.prise("roche_casse", 1.20, .60, (3.2, -2., 0), .60, bas=45, duree=1.4, numero=SOURDS)
    s.prise("eboulis", 1.05, .34, (-2., 1., 0), 1.05, bas=160, duree=1.4, numero=0, de=1.75, enveloppe=COULE)
    s.prise("grave", 2.28, .50, (1., 0, -.3), .80, bas=30, haut=900, duree=.60, numero=BLOC, calee="fort")
    s.poser(frappe(90, 38, .10, .03, 1.7), 2.28, .30, (1., 0, -.3))
    s.prise("bol_chante", .10, .22, (0, 0, -1.), .44, bas=30, haut=700, duree=2.4, numero=4, calee=False, de=4.2, enveloppe=((0, 0), (.5, 1), (1.4, .6), (2.4, 0)))


RECETTES = {
    "ab_axe_1_geste": geste_strate, "ab_axe_1_impact": impact_strate, "ab_axe_1_retombe": retombe_strate,
    "ab_axe_4_geste": geste_bond, "ab_axe_4_sol": sol_bond, "ab_axe_4_retombe": retombe_bond, "ab_axe_4_impact": lambda s: coup_de_pierre(s, .72),
    "ab_axe_6_geste": geste_eboulement, "ab_axe_6_tranchee": tranchee, "ab_axe_6_retombe": retombe_tranchee, "ab_axe_6_impact": lambda s: coup_de_pierre(s, 1.15),
    "ab_axe_8_appel": appel_fracture, "ab_axe_8_impact": impact_fracture, "ab_axe_8_effondrement": effondrement, "ab_axe_8_gravats": gravats_fracture,
    "ab_axe_8_retombe": retombe_fracture,
}
