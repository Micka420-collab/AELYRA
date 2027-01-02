"""Sculpte le mannequin d'essai et ses armes à partir de formules, sans aucun modèle importé.

    pip install numpy scikit-image fast-simplification
    python tools/vfx/mannequin.py sortie.json

Le mannequin sert à juger les gestes et les effets hors d'Unreal. Ce n'est pas un personnage du jeu.
Repère d'Unreal en mètres : X devant, Y à droite, Z en haut. Les os portent les noms du squelette de
Manny, mais toutes les proportions viennent d'ici : rien n'est lu ni copié d'un contenu d'Epic.
"""
import base64
import json
from pathlib import Path
import sys

import fast_simplification
import numpy as np
from skimage.measure import marching_cubes

S = np.sqrt(.5)
SQUELETTE = json.loads((Path(__file__).resolve().parents[2] / "design/vfx/squelette.json").read_text("utf-8"))
REPOS = SQUELETTE["repos"]  # articulations au repos, bras à 45°
OS = list(REPOS)
J = {k: np.array(v, float) for k, v in REPOS.items()}
DOIGTS = {c: J["hand_" + c] + np.array([0, s * S, -S]) * .09 for c, s in (("r", 1), ("l", -1))}
MATIERES = {"etoffe": 0, "plaque": 1, "laiton": 2, "lame": 3, "bois": 4, "coeur": 5, "cuir": 6}


# ---- formules de distance
def longueur(v):
    return np.sqrt((v * v).sum(-1))


def cone(p, a, b, ra, rb):
    ba = b - a
    t = np.clip(((p - a) @ ba) / (ba @ ba), 0, 1)
    return longueur(p - a - t[..., None] * ba) - (ra + (rb - ra) * t)


def ellipsoide(p, c, r):
    q, r = p - np.asarray(c, float), np.asarray(r, float)
    k0, k1 = longueur(q / r), longueur(q / (r * r))
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def boite(p, c, d, r):
    q = np.abs(p - np.asarray(c, float)) - np.asarray(d, float)
    return longueur(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - r


def fondre(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * .25


def creuser(a, b, k):
    return -fondre(-a, b, k)


def le_long(p, a, b):
    ba = b - a
    return ((p - a) @ ba) / (ba @ ba)


# ---- corps
def tronc(p):
    d = ellipsoide(p, (.0, 0, .985), (.115, .152, .105))
    d = fondre(d, ellipsoide(p, (.004, 0, 1.12), (.095, .125, .13)), .06)
    d = fondre(d, ellipsoide(p, (.004, 0, 1.33), (.118, .162, .155)), .07)
    d = fondre(d, cone(p, np.array([-.012, -.12, 1.475]), np.array([-.012, .12, 1.475]), .055, .055), .08)
    d = fondre(d, cone(p, np.array([-.014, 0, 1.48]), np.array([.0, 0, 1.63]), .058, .05), .05)
    return fondre(d, ellipsoide(p, (.012, 0, 1.715), (.092, .074, .118)), .03)


def membre_bras(p, c):
    e, k, m, f = J["upperarm_" + c], J["lowerarm_" + c], J["hand_" + c], DOIGTS[c]
    d = cone(p, e, k, .056, .043)
    d = fondre(d, ellipsoide(p, e + (k - e) * .38, (.05, .055, .075)), .05)
    d = fondre(d, cone(p, k, m, .045, .03), .02)
    d = fondre(d, ellipsoide(p, k + (m - k) * .3, (.046, .05, .07)), .04)
    return fondre(d, ellipsoide(p, m + (f - m) * .72, (.042, .046, .05)), .025)


def membre_jambe(p, c):
    h, g, a, o = J["thigh_" + c], J["calf_" + c], J["foot_" + c], J["ball_" + c]
    d = cone(p, h, g, .088, .058)
    d = fondre(d, cone(p, g, a, .056, .04), .03)
    d = fondre(d, ellipsoide(p, g + (a - g) * .3 - np.array([.018, 0, 0]), (.052, .052, .11)), .05)
    pied = cone(p, a + np.array([-.02, 0, -.035]), o + np.array([.03, 0, .012]), .042, .036)
    pied = np.maximum(pied, -p[..., 2])
    return fondre(d, pied, .04)


def corps(p):
    d = tronc(p)
    for c in "rl":
        d = fondre(d, membre_bras(p, c), .045)
        d = fondre(d, membre_jambe(p, c), .05)
    return d


# ---- pièces d'armure : la peau décalée, découpée, rainurée comme une pierre feuilletée
def rainures(h, pas, creux, large=.0022):
    t = np.abs((h / pas) % 1 - .5) * pas
    return creux * np.exp(-(t / large) ** 2)


def coque(d, ep):
    return np.maximum(d - ep, -(d - ep + .011))


def plastron(p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    d = tronc(p) - .02
    courbe = z - .10 * np.abs(y) - .06 * np.abs(x)
    d = d + rainures(courbe, .046, .005)
    d = np.maximum(d, 1.185 + .42 * np.abs(y) * (x > -9) - z)
    d = np.maximum(d, z - (1.475 - .55 * np.maximum(.09 - np.abs(y), 0) * (x > 0)))
    d = np.maximum(d, np.abs(y) - .150)
    couture = np.abs(y + .012 * np.sin(z * 30)) - .0035
    return creuser(d, np.where(x > 0, couture, 1.), .006)


def spalliere(p, c, n):
    e, s = J["upperarm_" + c], 1 if c == "r" else -1
    r = .098 - .010 * n
    o = e + np.array([.004, s * (.012 + .021 * n), .018 - .040 * n])
    d = ellipsoide(p, o, (r * .98, r * .86, r * .80))
    q = p - o
    d = np.maximum(d, -(ellipsoide(p, o + np.array([0, -s * .010, -.012]), (r * .98, r * .86, r * .80))))
    bas = -q[..., 2] - .030 + .12 * s * q[..., 1] + .8 * q[..., 0] ** 2
    return np.maximum(d, bas)


def brassard(p, c):
    k, m = J["lowerarm_" + c], J["hand_" + c]
    t = le_long(p, k, m)
    d = membre_bras(p, c) - .013 - .008 * np.clip(.35 - t, 0, 1)
    d = d + rainures(t * .26, .038, .004)
    return np.maximum(d, np.maximum(.16 - t, t - .90) * .26)


def jambiere(p, c):
    g, a = J["calf_" + c], J["foot_" + c]
    t = le_long(p, g, a)
    x = p[..., 0] - g[0]
    d = membre_jambe(p, c) - .013
    d = d + rainures(t * .42 - .25 * np.abs(p[..., 1] - g[1]), .055, .004)
    d = np.maximum(d, np.maximum(.10 - .4 * np.maximum(x, 0) - t, t - .86) * .42)
    return np.maximum(d, -x - .035)


def genouillere(p, c):
    g = J["calf_" + c] + np.array([.045, 0, .012])
    d = ellipsoide(p, g, (.040, .056, .070))
    d = np.maximum(d, -(p[..., 0] - g[0]) - .004)
    return d + rainures(p[..., 2] - .3 * np.abs(p[..., 1] - g[1]), .034, .003)


def cuissarde(p, c):
    h, g = J["thigh_" + c], J["calf_" + c]
    s = 1 if c == "r" else -1
    t = le_long(p, h, g)
    d = membre_jambe(p, c) - .015
    d = d + rainures(t * .44 + .10 * s * (p[..., 1] - h[1]), .062, .004)
    d = np.maximum(d, np.maximum(.20 - t, t - .70 + .8 * np.maximum(-(p[..., 0]), 0)) * .44)
    return np.maximum(d, -(s * (p[..., 1] - h[1]) + .55 * p[..., 0]) - .012)


def masque(p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    d = ellipsoide(p, (.014, 0, 1.720), (.106, .087, .132))
    d = fondre(d, ellipsoide(p, (.075, 0, 1.660), (.040, .034, .055)), .04)
    d = fondre(d, cone(p, np.array([.06, 0, 1.845]), np.array([-.115, 0, 1.800]), .013, .020), .035)
    d = np.maximum(d, 1.612 - .35 * np.maximum(-x, 0) + .12 * np.abs(y) - z)
    fente = np.maximum(np.abs(z - 1.722 + .22 * np.abs(y)) - .0085, np.abs(y) - .066)
    d = creuser(d, np.where(x > .03, fente, 1.), .008)
    seam = np.abs(y) - .0022
    return creuser(d, np.where((z > 1.735) & (x > -.02), seam, 1.), .006)


def oeil(p):
    d = ellipsoide(p, (.012, 0, 1.722), (.094, .074, .10))
    z = p[..., 2] - 1.722 + .22 * np.abs(p[..., 1])
    return np.maximum(np.maximum(d, np.abs(z) - .007), .03 - p[..., 0])


def ceinture(p):
    z = p[..., 2]
    d = tronc(p) - .017
    return np.maximum(d, np.abs(z - 1.035 + .10 * np.abs(p[..., 0])) - .026)


def boucle(p):
    q = p - np.array([.128, 0, 1.025])
    r = np.sqrt(q[..., 1] ** 2 + q[..., 2] ** 2)
    a = np.arctan2(q[..., 2], q[..., 1])
    d = np.sqrt((r - .034) ** 2 + q[..., 0] ** 2) - .0075
    return np.where(np.abs(a - .7) < .22, np.maximum(d, .004), d)  # anneau interrompu


def poing(p, c):
    m, f = J["hand_" + c], DOIGTS[c]
    return ellipsoide(p, m + (f - m) * .72, (.050, .053, .056)) + rainures(p[..., 0], .021, .004, .003)


# ---- armes, dans le repère de la prise : Z le long de la lame, X vers le tranchant
def suture_lame(p):
    """WPN-001 : lame bifide, vide central, poignée asymétrique."""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    cambre = .055 * np.sin(np.clip((z - .12) / 1.0, 0, 1) * 1.5) ** 2
    u = x + cambre
    large = np.interp(z, [.10, .20, .70, 1.0, 1.16], [.030, .040, .036, .030, .004])
    bord = np.abs(u) - large
    vide = np.maximum(np.abs(u - .004) - np.interp(z, [.20, .32, .92, 1.16], [.0, .0085, .0125, .020]), .22 - z)
    ep = np.interp(np.abs(u) / np.maximum(large, 1e-3), [0, .45, 1], [.0075, .0065, .0006])
    d = np.maximum(np.maximum(bord, np.abs(y) - ep), np.maximum(.09 - z, z - 1.16))
    return np.maximum(d, -vide)


def suture_coeur(p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    u = x + .055 * np.sin(np.clip((z - .12) / 1.0, 0, 1) * 1.5) ** 2 - .004
    return np.maximum(np.sqrt(u * u + y * y) - .0032, np.maximum(.20 - z, z - 1.02))


def suture_garde(p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    a = cone(p, np.array([-.052, 0, .072]), np.array([.092, 0, .112]), .011, .007)
    a = fondre(a, cone(p, np.array([.092, 0, .112]), np.array([.104, 0, .165]), .007, .004), .012)
    a = fondre(a, ellipsoide(p, (0, 0, .088), (.034, .017, .028)), .015)
    return np.minimum(a, ellipsoide(p, (-.006, 0, -.158), (.019, .015, .026)))


def suture_poignee(p):
    d = cone(p, np.array([0, 0, .075]), np.array([-.006, 0, -.145]), .0145, .0135)
    return d + rainures(p[..., 2] + p[..., 0] * .6, .017, .0025, .003)


def disque(x, z, cx, cz, r):
    return np.hypot(x - cx, z - cz) - r


def strate_silhouette(x, z):
    """Contour de la hache, vue de côté : un grand croissant d'ardoise, corne haute aiguë, barbe longue, et trois éclats partis du bord."""
    d = disque(x, z, -.045, .765, .375)
    d = np.maximum(d, -disque(x, z, .105, 1.150, .205))
    d = np.maximum(d, -disque(x, z, .095, .395, .185))
    d = np.maximum(d, np.maximum(-x - .032, np.abs(z - .77) - .062 - .95 * np.clip(x + .03, 0, .4) ** .8))
    for cx, cz, r in ((.330, .868, .017), (.343, .705, .011), (.298, .600, .013)):  # ébréchures : la pierre a servi
        d = np.maximum(d, -disque(x, z, cx, cz, r))
    return d


def strate_terrasse(x, z):
    """Distance au tranchant, déformée : le bord de chaque couche est une cassure, pas un arc."""
    a = np.arctan2(z - .765, x + .045)
    return .375 - np.hypot(x + .045, z - .765) + .0070 * np.sin(a * 11 + .6) + .0045 * np.sin(a * 27 + 2) + .0026 * np.sin(a * 63)


MARCHES = ((.030, .0050), (.062, .0092), (.104, .0136), (.158, .0182), (.215, .0230))  # à partir d'où, et demi-épaisseur : cinq couches


def strate_lame(p):
    """Le tranchant : un biseau poli, seule partie brillante."""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    e = .375 - np.hypot(x + .045, z - .765)
    return np.maximum(np.maximum(strate_silhouette(x, z), e - .040), np.abs(y) - np.interp(e, [0, .010, .040], [.0005, .0022, .0048]))


def strate_plaque(p):
    """Les couches : chacune recouvre la précédente et s'arrête en cassure. Une rainure à chaque marche laisse voir l'ambre."""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    e, d = strate_terrasse(x, z), strate_silhouette(x, z)
    rendu = np.full(x.shape, 9.)
    for k, (debut, demi) in enumerate(MARCHES):
        ici = np.abs(y) - demi + .0011 * np.sin(z * 71 + k * 5) * np.sin(x * 53 + z * 19)
        rendu = np.minimum(rendu, np.maximum(ici, debut + .0045 - e))
        if k:  # la couche d'en dessous s'arrête un peu avant : la rainure
            rendu = np.where((e > debut) & (e < debut + .0045), np.maximum(rendu, np.abs(y) - MARCHES[k - 1][1] + .0050), rendu)
    return np.maximum(rendu, d + .0015)


def strate_coeur(p):
    """L'ambre entre les couches : il n'affleure que dans les rainures."""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    e, rendu = strate_terrasse(x, z), np.full(x.shape, 9.)
    for k in range(1, len(MARCHES)):
        debut, demi = MARCHES[k][0], MARCHES[k - 1][1]
        rendu = np.minimum(rendu, np.maximum(np.abs(e - debut - .0022) - .0034, np.abs(y) - demi - .0006))
    return np.maximum(rendu, strate_silhouette(x, z) + .004)


def strate_manche(p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    q = np.stack([x + .018 * np.sin(z * 2.6 + .4), y, z], -1)
    d = cone(q, np.array([0, 0, -.62]), np.array([0, 0, 1.0]), .0185, .0165)
    return d + rainures(z, .11, .0012, .01)


def strate_ferrures(p):
    d = boite(p, (-.075, 0, .77), (.050, .026, .058), .008)  # contrepoids : un marteau court
    d = np.maximum(d, -(p[..., 0] + .055 + .4 * np.abs(p[..., 2] - .77)) - .055)
    for z in (.50, 1.0, -.60, -.30, .10):
        q = p - np.array([-.018 * np.sin(z * 2.6 + .4), 0, z])
        d = np.minimum(d, np.maximum(np.hypot(q[..., 0], q[..., 1]) - .0245, np.abs(q[..., 2]) - .016))
    return d


def strate_cuir(p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    q = np.stack([x + .018 * np.sin(z * 2.6 + .4), y, z], -1)
    d = np.minimum(cone(q, np.array([0, 0, -.52]), np.array([0, 0, -.36]), .0215, .0215), cone(q, np.array([0, 0, -.12]), np.array([0, 0, .08]), .0215, .0215))
    return d + rainures(z + x * .7, .019, .0028, .003)


def echo_hampe(p):
    """WPN-003 : tête ouverte, noyau suspendu, trois branches qui ne se touchent pas."""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    q = np.stack([x + .012 * np.sin(z * 4.1), y + .010 * np.cos(z * 3.3), z], -1)
    d = cone(q, np.array([0, 0, -.76]), np.array([0, 0, .70]), .0135, .0190)
    a = np.arctan2(q[..., 1], q[..., 0])
    d = d + .0022 * np.sin(a * 3 + z * 26)
    for k in range(3):
        t = k * 2.094 + .5
        u = np.array([np.cos(t), np.sin(t), 0])
        haut = (1.06, 1.00, .94)[k]
        pts = [np.array([0, 0, .66]) + u * .012, np.array([0, 0, .75]) + u * .085, np.array([0, 0, .87]) + u * .125, np.array([0, 0, haut]) + u * (.075 if k else .055)]
        for i in range(3):
            d = fondre(d, cone(p, pts[i], pts[i + 1], .0155 - .0035 * i, .0125 - .0040 * i), .022)
    return d


def echo_noyau(p):
    d = ellipsoide(p, (0, 0, .90), (.040, .040, .062))
    d = np.maximum(d, np.abs(p[..., 0]) * .8 + np.abs(p[..., 1]) * .6 + np.abs(p[..., 2] - .90) * .62 - .040)
    for k in range(3):
        t = k * 2.094 + 1.55
        d = np.minimum(d, ellipsoide(p, (np.cos(t) * .072, np.sin(t) * .072, .84 + .055 * k), (.007, .007, .017)))
    return d


def echo_bagues(p):
    d = np.full(p.shape[:-1], 9.)
    for z, r, h in ((.655, .027, .020), (.60, .023, .006), (-.70, .020, .050), (.20, .0215, .010), (-.24, .0215, .010)):
        q = np.stack([p[..., 0] + .012 * np.sin(z * 4.1), p[..., 1] + .010 * np.cos(z * 3.3), p[..., 2]], -1)
        d = np.minimum(d, np.maximum(np.hypot(q[..., 0], q[..., 1]) - r, np.abs(q[..., 2] - z) - h))
    return d


def noms_cloche(p):
    """WPN-004 : cloche fendue, lèvre inégale, trois lignes d'écriture creusées dans le bronze."""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    r, a = np.hypot(x, y), np.arctan2(y, x)
    t = np.clip((z - .085) / .215, 0, 1)
    profil = .050 + .030 * t + .052 * t ** 5
    d = np.abs(r - profil) - np.interp(t, [0, .8, 1], [.0060, .0050, .0085])
    d = np.maximum(d, np.maximum(.085 - z, z - .300 - .006 * np.sin(a * 3 + 1)))
    d = fondre(d, np.maximum(ellipsoide(p, (0, 0, .088), (.054, .054, .020)), .070 - z), .008)
    ecrit = .0035 * (np.sin(a * 23 + np.sin(a * 7) * 3) > -.1) * np.exp(-((np.abs(((z - .125) / .042) % 1 - .5) - .0) / .23) ** 2) * (z > .12) * (z < .25)
    fente = np.maximum(np.abs(a - .55 - .10 * np.sin(z * 60)) * r - .0028, .19 - z)
    return np.maximum(d + ecrit * (r > profil), -fente)


def noms_poignee(p):
    d = cone(p, np.array([0, 0, -.075]), np.array([0, 0, .060]), .0165, .0145)
    d = d + rainures(p[..., 2] + p[..., 1] * .5, .018, .0026, .003)
    return d


def noms_ferrures(p):
    d = np.minimum(ellipsoide(p, (0, 0, .068), (.026, .026, .012)), ellipsoide(p, (0, 0, -.088), (.022, .022, .014)))
    q = p - np.array([0, 0, -.118])
    anneau = np.hypot(np.hypot(q[..., 0], q[..., 2]) - .021, q[..., 1]) - .0045
    return np.minimum(d, anneau)


def noms_battant(p):
    d = cone(p, np.array([0, 0, .10]), np.array([.012, .006, .235]), .0032, .0040)
    return fondre(d, ellipsoide(p, (.014, .007, .258), (.020, .020, .027)), .01)


def nervure_axe(z):
    """Courbe de l'arc : les branches reculent, puis leurs bouts repartent vers la cible."""
    k = np.abs(z)
    return -.30 * np.clip((k - .07) / .73, 0, 1) ** 1.35 + .16 * np.clip((k - .60) / .22, 0, 1) ** 1.8


def nervures_bois(p):
    """WPN-005 : bois vivant en segments articulés, une nervure maîtresse sur le dos."""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    k = np.abs(z)
    u = x - nervure_axe(z)
    e = np.interp(k, [0, .10, .30, .60, .80, .84], [.021, .019, .023, .016, .009, .002])
    l = np.interp(k, [0, .10, .30, .60, .80, .84], [.017, .015, .020, .014, .008, .002])
    noeud = .0055 * np.exp(-((((k - .10) / .15) % 1 - .5) / .13) ** 2) * (k > .10) * (k < .78)
    d = (np.hypot(u / (e + noeud), y / (l + noeud * .7)) - 1) * np.minimum(e, l)
    d = d + rainures(k + .35 * u, .15, .006, .006) * (k > .12)
    feuille = np.maximum(np.hypot((u - .030) / .032, (k - .36) / .075) - 1, np.abs(y) / .004 - 1) * .004
    return np.minimum(np.maximum(d, k - .84), feuille)


def nervures_seve(p):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    k = np.abs(z)
    u = x - nervure_axe(z) - np.interp(k, [0, .10, .30, .60, .80], [.021, .019, .0235, .0165, .009])
    return np.maximum(np.hypot(u, y + .004 * np.sin(z * 31)) - .0036, np.maximum(.10 - k, k - .80))


def nervures_poignee(p):
    d = cone(p, np.array([0, 0, -.075]), np.array([0, 0, .075]), .0225, .0225)
    return d + rainures(p[..., 2] + p[..., 1] * .5, .017, .0026, .003)


def nervures_bouts(p):
    d = np.full(p.shape[:-1], 9.)
    for z in (-.80, .80, -.095, .095):
        r = .013 if abs(z) > .5 else .027
        d = np.minimum(d, ellipsoide(p, (float(nervure_axe(np.array(z))), 0, z), (r, r * .9, .014)))
    return d


def mailler(f, bas, haut, pas, garde):
    bas, haut = np.array(bas, float), np.array(haut, float)
    n = np.maximum(((haut - bas) / pas).astype(int) + 1, 4)
    axes = [bas[i] + np.arange(n[i]) * pas for i in range(3)]
    champ = np.empty(n, np.float32)
    for i, x in enumerate(axes[0]):  # par tranches : la mémoire reste petite
        g = np.stack(np.meshgrid([x], axes[1], axes[2], indexing="ij"), -1)
        champ[i] = f(g)[0]
    v, t, _, _ = marching_cubes(champ, 0.)
    v = v * pas + bas
    if garde < 1:  # moins de triangles, puis retour exact sur la forme : la silhouette ne bouge pas
        v, t = fast_simplification.simplify(v.astype(np.float32), t.astype(np.int32), target_reduction=1 - garde)
        v = v.astype(float)
    e = pas * .6
    grad = np.stack([f(v + np.eye(3)[i] * e) - f(v - np.eye(3)[i] * e) for i in range(3)], -1)
    nrm = grad / np.maximum(longueur(grad), 1e-9)[:, None]
    # Sens des triangles : la normale géométrique suit la normale du champ.
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    if (np.cross(b - a, c - a) * nrm[t[:, 0]]).sum(-1).mean() < 0:
        t = t[:, ::-1]
    return v, nrm, t


def occlusion(v, n, f):
    """Ombre des creux, cuite dans chaque point."""
    o = np.zeros(len(v))
    for i, h in enumerate((.012, .03, .06, .11)):
        o += np.clip(h - f(v + n * h), 0, h) / h * .5 ** i
    return np.clip(1 - .62 * o, .12, 1)


# ---- poids du squelette
SEGMENTS = {"pelvis": ("pelvis", "spine_01"), "spine_01": ("spine_01", "spine_02"), "spine_02": ("spine_02", "spine_03"), "spine_03": ("spine_03", "neck_01"), "neck_01": ("neck_01", "head")}
for c in "rl":
    SEGMENTS |= {f"clavicle_{c}": (f"clavicle_{c}", f"upperarm_{c}"), f"upperarm_{c}": (f"upperarm_{c}", f"lowerarm_{c}"), f"lowerarm_{c}": (f"lowerarm_{c}", f"hand_{c}"),
                 f"thigh_{c}": (f"thigh_{c}", f"calf_{c}"), f"calf_{c}": (f"calf_{c}", f"foot_{c}"), f"foot_{c}": (f"foot_{c}", f"ball_{c}")}


def poids(v):
    d = np.full((len(v), len(OS)), 9.)
    for i, o in enumerate(OS):
        if o in SEGMENTS:
            a, b = (J[x] for x in SEGMENTS[o])
            d[:, i] = cone(v, a, b, 0, 0)
        elif o == "head":
            d[:, i] = cone(v, J["head"], J["head"] + np.array([0, 0, .2]), 0, 0)
        elif o.startswith("hand"):
            d[:, i] = cone(v, J[o], DOIGTS[o[-1]], 0, 0)
        else:
            d[:, i] = cone(v, J[o], J[o] + np.array([.08, 0, 0]), 0, 0)
    y = v[:, 1]
    for i, o in enumerate(OS):  # aucun poids d'un côté du corps à l'autre
        if o.endswith("_r"):
            d[:, i] += np.clip(.012 - y, 0, 1) * 20
        if o.endswith("_l"):
            d[:, i] += np.clip(y + .012, 0, 1) * 20
    w = np.clip(1 - (d - d.min(1, keepdims=True)) / .062, 0, 1) ** 2
    ordre = np.argsort(-w, 1)[:, :4]
    q = np.take_along_axis(w, ordre, 1)
    return ordre, q / q.sum(1, keepdims=True)


def rigide(n, *paires):
    i, w = np.zeros((n, 4), int), np.zeros((n, 4))
    for k, (o, x) in enumerate(paires):
        i[:, k], w[:, k] = OS.index(o), x
    return i, w


def paquet(pieces):
    """Assemble des pièces (v, n, t, matière, occlusion, os, poids) en un maillage quantifié."""
    v = np.concatenate([q[0] for q in pieces])
    n = np.concatenate([q[1] for q in pieces])
    base, tri = 0, []
    for q in pieces:
        tri.append(q[2] + base)
        base += len(q[0])
    t = np.concatenate(tri)
    m = np.concatenate([np.full(len(q[0]), MATIERES[q[3]]) for q in pieces])
    ao = np.concatenate([q[4] for q in pieces])
    os_ = np.concatenate([q[5] for q in pieces])
    w = np.concatenate([q[6] for q in pieces])
    c = lambda a: base64.b64encode(a.tobytes()).decode()  # noqa: E731
    wq = np.round(w * 255).astype(int)
    wq[:, 0] += 255 - wq.sum(1)
    return {"sommets": len(v), "triangles": len(t),
            "p": c(np.round(v * 8191.75).astype("<i2")), "n": c(np.round(n * 127).astype("i1")), "t": c(t.astype("<u4")),
            "m": c(np.stack([m, np.round(ao * 255)], 1).astype("u1")), "o": c(os_.astype("u1")), "w": c(wq.astype("u1"))}


def piece(f, bas, haut, pas, matiere, attache=None, ao=None, garde=.15):
    v, n, t = mailler(f, bas, haut, pas, garde)
    o = occlusion(v, n, ao or f)
    i, w = poids(v) if attache is None else rigide(len(v), *attache)
    return v, n, t, matiere, o, i, w


def mannequin(pas=.0105):
    fin = pas * .62
    tout = lambda p: corps(p)  # noqa: E731
    q = [piece(corps, (-.20, -.70, -.02), (.24, .70, 1.86), pas, "etoffe"),
         piece(plastron, (-.18, -.19, 1.10), (.18, .19, 1.56), fin, "plaque", (("spine_03", .82), ("spine_02", .18)), lambda p: np.minimum(plastron(p), tout(p))),
         piece(masque, (-.16, -.11, 1.55), (.16, .11, 1.90), fin * .8, "plaque", (("head", 1),)),
         piece(oeil, (.0, -.10, 1.67), (.13, .10, 1.76), fin * .6, "coeur", (("head", 1),)),
         piece(ceinture, (-.18, -.20, .96), (.18, .20, 1.09), fin, "cuir", (("pelvis", .75), ("spine_01", .25))),
         piece(boucle, (.10, -.06, .97), (.16, .06, 1.08), fin * .6, "laiton", (("pelvis", .75), ("spine_01", .25)))]
    for c in "rl":
        s = 1 if c == "r" else -1
        lim = lambda a, b: ((a[0], min(s * a[1], s * b[1]), a[2]), (b[0], max(s * a[1], s * b[1]), b[2]))  # noqa: E731
        for k in range(3):
            b, h = lim((-.13, .05, 1.28), (.13, .36, 1.62))
            q.append(piece(lambda p, k=k: spalliere(p, c, k), b, h, fin, "plaque", (("clavicle_" + c, .55 - .2 * k), ("upperarm_" + c, .45 + .2 * k))))
        b, h = lim((-.09, .34, 1.02), (.09, .66, 1.36))
        q.append(piece(lambda p: brassard(p, c), b, h, fin, "plaque", (("lowerarm_" + c, 1),)))
        b, h = lim((-.09, .50, .98), (.09, .72, 1.16))
        q.append(piece(lambda p: poing(p, c), b, h, fin, "cuir", (("hand_" + c, 1),)))
        b, h = lim((-.13, .0, .08), (.13, .22, .56))
        q.append(piece(lambda p: jambiere(p, c), b, h, fin, "plaque", (("calf_" + c, 1),)))
        b, h = lim((.0, .02, .42), (.14, .20, .62))
        q.append(piece(lambda p: genouillere(p, c), b, h, fin, "laiton", (("calf_" + c, .55), ("thigh_" + c, .45))))
        b, h = lim((-.14, .0, .56), (.16, .26, .92))
        q.append(piece(lambda p: cuissarde(p, c), b, h, fin, "plaque", (("thigh_" + c, 1),)))
    return paquet(q)


def arme(*pieces):
    """Une arme : pièces (formule, bas, haut, pas, matière) dans le repère de la main qui la tient."""
    return paquet([piece(f, b, h, p, m, (("hand_r", 1),)) for f, b, h, p, m in pieces])


ARMES = {
    "epee": lambda: arme((suture_lame, (-.13, -.014, .07), (.08, .014, 1.19), .0032, "lame"), (suture_coeur, (-.08, -.01, .18), (.04, .01, 1.05), .002, "coeur"),
                         (suture_garde, (-.08, -.03, -.20), (.13, .03, .19), .0036, "laiton"), (suture_poignee, (-.03, -.03, -.17), (.03, .03, .10), .003, "cuir")),
    "hache": lambda: arme((strate_plaque, (-.05, -.027, .38), (.35, .027, 1.13), .0021, "plaque"), (strate_lame, (.05, -.007, .38), (.35, .007, 1.13), .0017, "lame"), (strate_coeur, (-.05, -.022, .38), (.35, .022, 1.13), .0019, "coeur"),
                          (strate_manche, (-.05, -.03, -.66), (.05, .03, 1.04), .005, "bois"), (strate_ferrures, (-.16, -.05, -.65), (.05, .05, 1.04), .0045, "laiton"), (strate_cuir, (-.05, -.03, -.56), (.05, .03, .12), .0036, "cuir")),
    "baton": lambda: arme((echo_hampe, (-.16, -.16, -.79), (.16, .16, 1.09), .0050, "bois"), (echo_noyau, (-.09, -.09, .80), (.09, .09, .99), .0036, "coeur"), (echo_bagues, (-.05, -.05, -.77), (.05, .05, .69), .0042, "laiton")),
    "cloche": lambda: arme((noms_cloche, (-.15, -.15, .05), (.15, .15, .32), .0033, "laiton"), (noms_poignee, (-.03, -.03, -.09), (.03, .03, .07), .003, "bois"),
                           (noms_ferrures, (-.035, -.035, -.15), (.035, .035, .085), .003, "laiton"), (noms_battant, (-.03, -.03, .09), (.04, .04, .295), .003, "coeur")),
    "arc": lambda: arme((nervures_bois, (-.36, -.035, -.86), (.10, .035, .86), .0042, "bois"), (nervures_seve, (-.33, -.012, -.82), (.06, .012, .82), .0030, "coeur"),
                        (nervures_poignee, (-.03, -.03, -.09), (.03, .03, .09), .003, "cuir"), (nervures_bouts, (-.22, -.03, -.83), (.04, .03, .83), .0034, "laiton")),
}


# ---- décor et éclats
def pierre_levee(graine, h, l, e):
    """Pierre dressée en feuillets, bord ébréché, pied évasé."""
    r = np.random.default_rng(graine)
    d = r.uniform(-1, 1, (14, 3))
    coupes = [(np.array([np.cos(a), np.sin(a), t]) / np.hypot(1, t), c) for a, t, c in zip(r.uniform(0, 6.283, 6), r.uniform(.2, .9, 6), r.uniform(.72, 1.0, 6))]

    def f(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        t = z / h
        pli = sum(q[0] * .035 * np.sin(z * (1.5 + 3 * abs(q[1])) + x * 2.1 * q[2] + y * 1.7 * q[1] + 6 * q[2]) for q in d[:6])
        feuillet = np.floor((y + pli * .5) / .075) * .075
        biais = .10 * np.sin(feuillet * 47 + graine) + .14 * np.sin(feuillet * 19 + 2 * graine)
        q = np.stack([x + .10 * np.sin(t * 2.6 + graine), y + pli * .4, z - h / 2], -1)
        g = np.maximum(np.maximum(np.abs(q[..., 0]) - l * (1.05 - .28 * t) - biais * .35, np.abs(q[..., 1]) - e * (1.1 - .3 * t)), np.abs(q[..., 2] - biais * .5) - h / 2 - biais * .5)
        for n, c in coupes:
            g = np.maximum(g, (q / np.array([l, e * 1.6, h * .5])) @ n * l * .6 - c * l * .62)
        return g + rainures(y + pli * .5, .075, .012, .006)

    return f


def eclats(nombre=40, graine=5):
    """Plaques de pierre brisées, toutes différentes, réunies en un seul maillage."""
    from scipy.spatial import ConvexHull, HalfspaceIntersection
    r = np.random.default_rng(graine)
    uv, p, n, par = [], [], [], 32
    for k in range(nombre):
        long, large, haut = 1, r.uniform(.45, .85), r.uniform(.16, .42)
        demi = [np.array([*(s * np.eye(3)[i]), -c]) for i, c in enumerate((long, large, haut)) for s in (-1, 1)]
        for _ in range(7):
            v = r.normal(size=3) * (1, 1, .45)
            v /= np.linalg.norm(v)
            demi.append(np.array([*v, -r.uniform(.42, .78) * abs(v) @ (long, large, haut)]))
        pts = HalfspaceIntersection(np.array(demi), np.zeros(3)).intersections
        t = ConvexHull(pts)
        tri = [pts[s] if np.cross(pts[s[1]] - pts[s[0]], pts[s[2]] - pts[s[0]]) @ e[:3] > 0 else pts[s[::-1]] for s, e in zip(t.simplices, t.equations)][:par]
        for i in range(par):
            q = tri[i] if i < len(tri) else np.zeros((3, 3))
            m = np.cross(q[1] - q[0], q[2] - q[0])
            m = m / (np.linalg.norm(m) or 1)
            for s in q:
                p += [round(float(x), 4) for x in s]
                n += [round(float(x), 3) for x in m]
                uv += [0, 0, k, 0]
    return {"p": p, "n": n, "uv": uv, "t": list(range(len(p) // 3)), "par": par * 3}


def contour(r, n, demi_x, demi_y, creux=.80):
    """Un bord de pierre cassée, vu de dessus : n points autour du centre, aucun angle droit."""
    a = (np.arange(n) + r.uniform(-.30, .30, n)) / n * 2 * np.pi + r.uniform(0, 1)
    return np.stack([np.cos(a) * demi_x, np.sin(a) * demi_y], 1) * r.uniform(creux, 1.08, n)[:, None]


def feuille(bas, haut, z0, z1, pente=(0, 0)):
    """Un feuillet de pierre : deux contours l'un sur l'autre, un dessus, un dessous, des flancs."""
    n = len(bas)
    b, h = [(x, y, z0) for x, y in bas], [(x, y, z1 + x * pente[0] + y * pente[1]) for x, y in haut]
    tri = [(h[0], h[i], h[i + 1]) for i in range(1, n - 1)] + [(b[0], b[i + 1], b[i]) for i in range(1, n - 1)]
    for i in range(n):
        j = (i + 1) % n
        tri += [(b[i], b[j], h[j]), (b[i], h[j], h[i])]
    return tri


def assembler(blocs):
    """Des blocs du même nombre de triangles, à la suite : l'aperçu et Unreal n'en dessinent que les premiers voulus."""
    par, p, n, uv = max(map(len, blocs)), [], [], []
    for k, tri in enumerate(blocs):
        for i in range(par):
            q = np.array(tri[i], float) if i < len(tri) else np.zeros((3, 3))
            m = np.cross(q[1] - q[0], q[2] - q[0])
            m = m / (np.linalg.norm(m) or 1)
            for s in q:
                p += [round(float(x), 4) for x in s]
                n += [round(float(x), 3) for x in m]
                uv += [0, 0, k, 0]
    return {"p": p, "n": n, "uv": uv, "t": list(range(len(p) // 3)), "par": par * 3}


def piles(nombre=24, graine=17, etages=7):
    """Colonnes de pierre feuilletée, de -.5 à .5 en hauteur : des étages décalés, épais ou minces, sommet brisé en biais."""
    r, blocs = np.random.default_rng(graine), []
    for _ in range(nombre):
        socle, tri = contour(r, 7, 1, r.uniform(.62, .92)), []
        ep = r.uniform(.45, 1.5, etages)
        z = np.concatenate([[0], np.cumsum(ep / ep.sum())]) - .5
        biais = r.uniform(-.16, .16, 2)
        for e in range(etages):
            tete = max(e - etages + 3, 0)  # les deux derniers étages se rétrécissent : la cassure
            c = socle * r.uniform(.84, 1.10) * (1 - .17 * tete) * r.uniform(.94, 1.06, 7)[:, None] + r.normal(0, .045 + .05 * tete, 2)
            tri += feuille(c, c * r.uniform(.94, 1.0), z[e], z[e + 1] - .004, biais * (.25 + .5 * tete) if e == etages - 1 else (0, 0))
        blocs.append(tri)
    return assembler(blocs)


def schistes(nombre=24, graine=31):
    """Lames d'ardoise dressées, de -.5 à .5 en hauteur : quatre feuilles serrées le long de X, hautes et basses, brisées en pointe."""
    r, blocs = np.random.default_rng(graine), []
    for _ in range(nombre):
        tri, pointe = [], r.uniform(-.30, .30)
        ep = r.uniform(.6, 1.6, 4)
        x = np.concatenate([[0], np.cumsum(ep / ep.sum())]) - .5
        hauts = np.sort(r.uniform(.42, .92, 4))[[0, 2, 3, 1] if r.random() < .5 else [1, 3, 2, 0]]
        hauts *= 1 / hauts.max()
        for e, h in enumerate(hauts):
            l, cime = r.uniform(.36, .50) * (.70 + .30 * h), pointe + r.uniform(-.16, .16)
            c = np.array([(-l, 0), (l * r.uniform(.8, 1), 0), (l * r.uniform(.9, 1.1), r.uniform(.25, .45)), (l * r.uniform(.6, .95), r.uniform(.55, .74)), (cime + r.uniform(.05, .16), r.uniform(.80, .92)),
                          (cime, 1), (cime - r.uniform(.06, .14), r.uniform(.84, .95)), (-l * r.uniform(.45, .85), r.uniform(.60, .80)), (-l * r.uniform(.9, 1.1), r.uniform(.28, .50))])
            c = np.stack([c[:, 0], c[:, 1] * h - .5], 1)
            milieu = np.array([0, h * .45 - .5])
            for a, b, z0, z1 in ((c, milieu + (c - milieu) * .95, x[e] + .008, x[e + 1] - .008),):  # un biseau : l'arête prend la lumière
                bas, haut = [(z0, *q) for q in a], [(z1, *q) for q in b]
                for i in range(len(c)):
                    j = (i + 1) % len(c)
                    tri += [((z1, *milieu), haut[i], haut[j]), ((z0, *milieu), bas[j], bas[i]), (bas[i], bas[j], haut[j]), (bas[i], haut[j], haut[i])]
        blocs.append(tri)
    return assembler(blocs)


def feuillets(nombre=32, graine=23):
    """Plaques minces faites de quatre feuillets décalés, au bord déchiqueté : des écailles qui se lèvent derrière la hache."""
    r, blocs = np.random.default_rng(graine), []
    for _ in range(nombre):
        socle, tri = contour(r, 9, 1, r.uniform(.44, .74), .64), []
        ep, recul = r.uniform(.035, .085, 4), r.uniform(.07, .19)
        z = np.concatenate([[0], np.cumsum(ep)]) - ep.sum() / 2
        for e in range(4):
            c = (socle * (1 - .10 * e) + np.array([-recul * e, r.normal(0, .06)])) * r.uniform(.90, 1.08, 9)[:, None]
            tri += feuille(c, c * r.uniform(.90, .98), z[e], z[e + 1] - .006)
        blocs.append(tri)
    return assembler(blocs)


def cristaux(nombre=24, graine=9):
    """Aiguilles à six pans, pointues d'un seul côté : elles poussent du sol pour le givre."""
    r = np.random.default_rng(graine)
    p, n, uv, par = [], [], [], 24
    for k in range(nombre):
        a = np.sort(r.uniform(-.16, .16, 6) + np.arange(6) / 6) * 2 * np.pi
        bas = np.stack([np.cos(a) * r.uniform(.36, .5, 6), np.sin(a) * r.uniform(.36, .5, 6), np.full(6, -.5)], 1)
        haut = bas * (.62, .62, 0) + np.stack([np.zeros(6), np.zeros(6), r.uniform(.05, .28, 6)], 1)
        pointe = np.array([*r.uniform(-.10, .10, 2), .5])
        tri = []
        for i in range(6):
            j = (i + 1) % 6
            tri += [(bas[i], bas[j], haut[j]), (bas[i], haut[j], haut[i]), (haut[i], haut[j], pointe)]
        tri += [(bas[0], bas[i + 1], bas[i]) for i in range(1, 5)]
        for i in range(par):
            q = np.array(tri[i]) if i < len(tri) else np.zeros((3, 3))
            m = np.cross(q[1] - q[0], q[2] - q[0])
            m = m / (np.linalg.norm(m) or 1)
            for s in q:
                p += [round(float(x), 4) for x in s]
                n += [round(float(x), 3) for x in m]
                uv += [0, 0, k, 0]
    return {"p": p, "n": n, "uv": uv, "t": list(range(len(p) // 3)), "par": par * 3}


def main(sortie):
    rendu = {"os": OS, "repos": REPOS, "armes": SQUELETTE["armes"], "matieres": MATIERES, "eclats": eclats(), "cristaux": cristaux(), "piles": piles(), "schistes": schistes(), "feuillets": feuillets(), "mannequin": mannequin()}
    for nom, faire in ARMES.items():
        rendu[nom] = faire()
    for nom, g, h, l, e in (("pierre", 3, 3.4, .62, .22), ("pierre2", 11, 2.3, .85, .30)):
        rendu[nom] = paquet([piece(pierre_levee(g, h, l, e), (-l * 1.6, -e * 2.4, -.1), (l * 1.6, e * 2.4, h + .3), .034, "plaque", (("pelvis", 1),), garde=.14)])
    Path(sortie).write_text(json.dumps(rendu, separators=(",", ":")), "utf-8")
    for k in ("mannequin", *ARMES, "pierre", "pierre2"):
        print(k, rendu[k]["sommets"], "sommets,", rendu[k]["triangles"], "triangles")
    print("taille", Path(sortie).stat().st_size // 1024, "Ko")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
