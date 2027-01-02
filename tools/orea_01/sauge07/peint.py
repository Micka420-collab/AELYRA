"""Oréa | Maison Sauge 07. Motifs dessinés par le calcul : bois de bout, feuille, émail, tapis, tenture, carte, page et patine.

S'y ajoutent ce que toutes les matières partagent : la patine, et un menu par famille (trame, fibre, grain…), lu à cinquante centimètres.
Rien n'est copié : chaque image naît d'une graine et de formules. Trois cartes par motif, comme les jeux téléchargés :
Couleur (sRGB), Normale (DirectX, vert vers le bas) et ORM (ombre, rugosité, métal)."""
import hashlib
import json
from math import pi
from pathlib import Path
import struct
import sys
import zlib

import numpy as np

from toile import TAU, Hasard, _brasse, nuage

ICI = Path(__file__).resolve().parent
IVOIRE, AMBRE, SAUGE, INDIGO, BRUN = (np.array(c, float) / 255 for c in ((214, 200, 170), (190, 124, 52), (104, 124, 96), (48, 60, 92), (74, 50, 34)))


def grille(n):
    a = (np.arange(n) + .5) / n
    return np.meshgrid(a, a)


def rond(x, a, b):
    """Passage doux de 0 à 1 entre a et b."""
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def tuile(x, y, echelle, graine, octaves=4):
    """Bruit sans couture : quatre copies décalées, fondues d'un bord à l'autre."""
    def n(a, b):
        return nuage(np.stack([a * echelle, b * echelle, a * 0], -1), 1., graine, octaves)
    k, m = rond(x, 0, 1), rond(y, 0, 1)
    v = (n(x, y) * (1 - k) + n(x - 1, y) * k) * (1 - m) + (n(x, y - 1) * (1 - k) + n(x - 1, y - 1) * k) * m
    return v / np.sqrt(((1 - k) ** 2 + k ** 2) * ((1 - m) ** 2 + m ** 2))


def normale(h, force, n):
    """Relief vers normale, bords recollés."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * force * n / 1024
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * force * n / 1024
    v = np.stack([-dx, -dy, np.ones_like(h)], -1)
    return v / np.linalg.norm(v, axis=-1, keepdims=True) * .5 + .5


def melange(a, b, k):
    return a * (1 - k[..., None]) + b * k[..., None]


def bout(n):
    """Cernes, rayons et fentes de séchage autour du cœur, au centre de l'image."""
    x, y = grille(n)
    u, v = (x - .5) * .5, (y - .5) * .5                                     # mètres
    a, r = np.arctan2(v, u), np.hypot(u, v)
    r2 = r * (1 + .07 * np.sin(2 * a + .6) + .04 * np.sin(3 * a + 2)) + .004 * nuage(np.stack([u, v, u * 0], -1), 14, 3, 3)
    cerne = (r2 / .0052) % 1
    tard = rond(cerne, .55, .95) * (1 - rond(cerne, .96, 1.))
    pas = np.floor(r2 / .0052)
    large = np.modf(np.abs(np.sin(pas * 12.9898) * 43758.5453))[0]
    rayon = nuage(np.stack([a * 26, r * 9, a * 0], -1), 1, 9, 2)
    fente = np.zeros_like(r)
    for k, (c, l) in enumerate(((.4, .22), (1.9, .13), (2.9, .19), (4.1, .1), (5.2, .21))):
        d = np.abs(np.angle(np.exp(1j * (a - c - .12 * nuage(np.stack([r, r * 0, r * 0], -1), 22, k, 2))))) * r
        fente = np.maximum(fente, (1 - rond(d, .0004, .0022)) * rond(r, .012, .04) * (1 - rond(r, l * .8, l)))
    coeur = 1 - rond(r, .03, .09)
    clair = .62 - .26 * tard * (.6 + .6 * large) + .07 * rayon - .14 * coeur
    clair = clair * (1 - .82 * fente)
    c = clair[..., None] * np.array([1., .86, .7])
    h = -.5 * tard - 2.6 * fente + .25 * rayon
    return c, normale(h, 2.2, n), np.stack([1 - .7 * fente, .84 - .1 * tard + 0 * r, r * 0], -1)


def feuille(n):
    """Nervure centrale, nervures secondaires en chevron, limbe marbré. v va du pétiole à la pointe."""
    x, y = grille(n)
    y = 1 - y                                                               # bas de l'image = pétiole
    d = np.abs(x - .5) * 2
    milieu = 1 - rond(d, .015, .06)
    ch = ((y * 9 - d * 2.6) % 1)
    second = (1 - rond(np.abs(ch - .5), .03, .11)) * (1 - rond(d, .7, .95))
    fin = nuage(np.stack([x * 26, y * 26, x * 0], -1), 1, 5, 3)
    tache = nuage(np.stack([x * 4, y * 4, x * 0 + 3], -1), 1, 8, 4)
    clair = .52 + .2 * milieu + .1 * second + .08 * fin + .16 * tache - .1 * rond(d, .6, 1)
    c = clair[..., None] * np.stack([.95 + .12 * tache, np.ones_like(x), .82 - .1 * tache], -1)
    return c, normale(-1.1 * milieu - .6 * second + .25 * fin, 3, n), np.stack([1 - .15 * milieu, .62 - .12 * tache, x * 0], -1)


def email(n):
    """Glaçure : elle a coulé à la cuisson, plus mince sur les bosses. Aucun trou : le tressaillage vient du menu."""
    x, y = grille(n)
    coule = tuile(x, y, 3, 2)
    fond = tuile(x, y, 9, 3, 3)
    clair = .55 + .2 * coule + .07 * fond
    return np.repeat(clair[..., None], 3, 2), normale(.5 * coule + .12 * fond, 1.1, n), np.stack([1 + 0 * x, .35 + .2 * coule + .1 * fond, x * 0], -1)


def tissage(x, y, fils):
    """Ombre de chaque point noué ou tissé."""
    a, b = (x * fils) % 1, (y * fils) % 1
    return (np.sin(a * pi) * np.sin(b * pi)) ** .5


def etoile(u, v, branches, r0, r1):
    """Distance à une étoile de compas : négative dedans."""
    a, r = np.arctan2(u, v), np.hypot(u, v)
    s = np.abs(((a / TAU * branches + .5) % 1) - .5) * 2
    return r - (r1 + (r0 - r1) * rond(s, 0, 1) ** .5)


def tapis(n):
    """Tapis noué : compas d'Oréa, vagues et frise de feuilles. L'usure suit le passage."""
    x, y = grille(n)
    noeuds = 224
    qx, qy = (np.floor(x * noeuds) + .5) / noeuds, (np.floor(y * noeuds) + .5) / noeuds
    u, v = qx - .5, qy - .5
    bord = np.minimum(np.minimum(qx, 1 - qx), np.minimum(qy, 1 - qy))
    c = np.broadcast_to(INDIGO, (n, n, 3)).copy()
    def met(masque, teinte):
        c[masque] = teinte
    r = np.hypot(u, v)
    onde = np.sin((qx + .25 * np.sin(qy * TAU * 2)) * TAU * 11)
    met((np.abs(onde) < .16) & (r > .27), INDIGO * 1.45)
    met(r < .262, IVOIRE), met(r < .25, SAUGE), met(r < .212, IVOIRE * .92)
    met(etoile(u, v, 8, .07, .2) < 0, AMBRE)
    met(etoile(u * .707 + v * .707, v * .707 - u * .707, 4, .045, .2) < 0, BRUN)
    met(etoile(u, v, 4, .04, .205) < 0, INDIGO), met(r < .03, AMBRE)
    for sx in (-1, 1):                                                      # feuilles de sauge aux quatre coins
        for sy in (-1, 1):
            for k in range(5):
                a = .25 + k * .33
                cu, cv = u - sx * (.33 - .02 * k), v - sy * (.33 - .05 * (2 - k) * .2)
                p, q = cu * np.cos(a * sx) + cv * np.sin(a * sx), -cu * np.sin(a * sx) + cv * np.cos(a * sx)
                met((p / .07) ** 2 + (q / .017) ** 2 < 1, SAUGE * 1.15 if k % 2 else IVOIRE)
    met(bord < .088, IVOIRE), met(bord < .08, BRUN)
    s = np.where(np.minimum(qx, 1 - qx) < np.minimum(qy, 1 - qy), qy, qx)
    dent = np.abs(((s * 22) % 1) - .5) * 2
    met((bord < .072) & (bord > .016) & (dent * .056 > np.abs(bord - .044) * 2), AMBRE)
    met(bord < .012, INDIGO * .8)
    fil = nuage(np.stack([qx * 180, qy * 7, qx * 0], -1), 1, 2, 2) * .1 + nuage(np.stack([qx * 5, qy * 90, qx * 0], -1), 1, 3, 2) * .12
    passage = rond(nuage(np.stack([x * 3, y * 3, x * 0], -1), 1, 12, 4), .05, .55)
    c = c * (1 + fil[..., None])
    c = melange(c, IVOIRE * .8, .34 * passage)
    t = tissage(x, y, noeuds)
    c = c * (.62 + .42 * t[..., None])
    return c, normale(t * .5 - .3 * passage, 1.6, n), np.stack([.7 + .3 * t, .93 + 0 * x, x * 0], -1)


def tenture(n):
    """Tenture tissée : le Titan qui porte Oréa passe sous une lune. Dessin propre au projet."""
    x, y = grille(n)
    fils = 300
    x1, y1 = (np.floor(x * fils) + .5) / fils, 1 - (np.floor(y * fils) + .5) / fils
    c = melange(np.broadcast_to(INDIGO * .8, (n, n, 3)), np.broadcast_to(INDIGO * 1.35 + .04, (n, n, 3)), rond(y1, .9, .2))
    def met(m, t):
        c[m] = t
    for k in range(70):                                                     # étoiles
        h = np.modf(np.abs(np.sin(np.array([k, k + .37, k + .71]) * 127.1) * 43758.5453))[0]
        met((np.abs(x1 - h[0]) + np.abs(y1 - .52 - h[1] * .4)) < .0035 + .003 * h[2], IVOIRE)
    met(np.hypot(x1 - .7, y1 - .76) < .1, AMBRE * 1.1), met(np.hypot(x1 - .735, y1 - .785) < .088, INDIGO * .95)
    mont = .36 + .05 * np.sin(x1 * 9) + .03 * np.sin(x1 * 23 + 1)
    met(y1 < mont, SAUGE * .55), met(y1 < mont - .07 + .02 * np.sin(x1 * 31), SAUGE * .8)
    dos = .5 - 2.2 * (x1 - .46) ** 2 + .012 * np.sin(x1 * 60)              # le dos du Titan, une île qui marche
    corps = (y1 < dos) & (y1 > .3 + 1.2 * (x1 - .46) ** 2) & (np.abs(x1 - .46) < .27)
    met(corps, BRUN * 1.25), met(corps & (y1 > dos - .035), SAUGE * 1.2)
    for px in (.27, .38, .55, .65):
        met((np.abs(x1 - px - .012 * np.sin(y1 * 30)) < .028) & (y1 < .37) & (y1 > .15), BRUN * 1.1)
    met(((x1 - .745) / .075) ** 2 + ((y1 - .42) / .05) ** 2 < 1, BRUN * 1.35), met(np.hypot(x1 - .775, y1 - .435) < .008, AMBRE * 1.3)
    for k, (tx, th) in enumerate(((.36, .1), (.41, .15), (.47, .2), (.52, .13), (.57, .09))):
        pied = .5 - 2.2 * (tx - .46) ** 2
        met((np.abs(x1 - tx) < .017) & (y1 > pied - .01) & (y1 < pied + th * .6), IVOIRE * .9)
        met((np.abs(x1 - tx) < .026 * np.clip((pied + th - y1) / (th * .4), 0, 1)) & (y1 >= pied + th * .6), INDIGO * 1.9)
        met((np.abs(x1 - tx) < .005) & (np.abs(y1 - pied - th * .35) < .01), AMBRE * 1.25)
    vague = .17 + .012 * np.sin(x1 * 50)
    met(y1 < vague, INDIGO * 1.5), met((y1 < vague) & (np.sin(x1 * 50 + y1 * 160) > .75), IVOIRE * .85)
    bord = np.minimum(np.minimum(x1, 1 - x1), np.minimum(y1, 1 - y1))
    met(bord < .055, BRUN), met((bord < .047) & (bord > .012) & (((x1 + y1) * 26) % 1 < .5), AMBRE), met(bord < .008, IVOIRE)
    t = tissage(x, y, fils)
    c = c * (.68 + .36 * t[..., None]) * (1 + .12 * nuage(np.stack([x * 200, y * 6, x * 0], -1), 1, 4, 2))[..., None]
    fane = rond(tuile(x, y, 2, 9), -.3, .7)
    c = melange(c, c.mean(-1, keepdims=True) * np.array([1.06, 1., .88]), .3 * fane)
    return c, normale(t * .5, 1.5, n), np.stack([.75 + .25 * t, .92 + 0 * x, x * 0], -1)


def papier(x, y, graine):
    f = nuage(np.stack([x * 60, y * 60, x * 0], -1), 1, graine, 3)
    t = nuage(np.stack([x * 3, y * 3, x * 0], -1), 1, graine + 5, 4)
    bord = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))
    brun = (1 - rond(bord + .02 * t, 0, .09)) * .6 + .3 * rond(t, .2, .8)
    c = melange(np.broadcast_to(np.array([.83, .74, .57]), x.shape + (3,)), np.broadcast_to(np.array([.5, .36, .2]), x.shape + (3,)), np.clip(brun, 0, 1))
    return c * (1 + .06 * f)[..., None], f, t


def carte(n):
    """Carte d'exploration : côtes, courbes de relief, routes pointillées, rose des vents. Aucun texte lisible."""
    x, y = grille(n)
    c, f, t = papier(x, y, 21)
    encre = np.array([.2, .13, .08])
    relief = nuage(np.stack([x * 3.2, y * 3.2, x * 0 + .5], -1), 1, 33, 5) + .25 - 1.1 * np.hypot(x - .5, y - .5) ** 1.5
    bord = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))
    dans = bord > .07
    g = np.hypot(*np.gradient(relief)) + 1e-6
    def trait(valeur, niveau, large):
        return (1 - rond(np.abs(valeur - niveau) / g * 1024 / n, large * .5, large * 1.2)) * dans
    c = melange(c, np.broadcast_to(SAUGE * .9 + .1, c.shape), .25 * rond(relief, 0, .06) * dans)
    c = melange(c, np.broadcast_to(INDIGO + .2, c.shape), .22 * (1 - rond(relief, -.05, .0)) * dans)
    e = trait(relief, 0, 2.6)
    for k, niv in enumerate((-.03, -.06)):
        e = np.maximum(e, trait(relief, niv, 1.1) * .5)
    for niv in np.arange(.06, .6, .055):
        e = np.maximum(e, trait(relief, niv, 1.) * .45)
    ligne = y - (.52 + .13 * np.sin(x * 7) + .05 * np.sin(x * 19))
    e = np.maximum(e, (1 - rond(np.abs(ligne), .0016, .0036)) * ((x * 44) % 1 < .6) * (x > .18) * (x < .8))
    u, v = x - .82, .82 - y
    rose = etoile(u, v, 8, .018, .05) < 0
    e = np.maximum(e, np.maximum(rose * .8, (np.abs(np.hypot(u, v) - .066) < .002) * 1.))
    e = np.maximum(e, ((np.abs(bord - .05) < .002) | (np.abs(bord - .058) < .0008)) * 1.)
    c = melange(c, np.broadcast_to(encre, c.shape), e * .85)
    for px, py in ((.3, .46), (.52, .58), (.66, .44), (.44, .3)):
        d = np.hypot(x - px, y - py)
        c = melange(c, np.broadcast_to(np.array([.55, .12, .08]), c.shape), (1 - rond(d, .007, .01)) * .9)
    pli = (1 - rond(np.minimum(np.abs(x - .5), np.minimum(np.abs(x - .25), np.abs(x - .75))), 0, .004)) + (1 - rond(np.abs(y - .5), 0, .004))
    c = c * (1 - .16 * np.clip(pli, 0, 1))[..., None]
    return c, normale(.2 * f - .8 * np.clip(pli, 0, 1), 1.2, n), np.stack([1 + 0 * x, .9 + 0 * x, x * 0], -1)


def page(n):
    """Page de journal : lignes d'écriture illisibles, croquis de feuille, lettrine."""
    x, y = grille(n)
    c, f, t = papier(x, y, 41)
    encre = np.zeros_like(x)
    for k in range(17):
        y0 = .12 + k * .046
        if 2 <= k <= 11:
            fin = .46
        else:
            fin = .9 - .22 * ((k * 7) % 5 == 0) - .05 * ((k * 3) % 4) / 3
        plume = nuage(np.stack([x * 90, x * 0 + k * 3.7, x * 0], -1), 1, 60 + k, 2)
        mot = nuage(np.stack([x * 17, x * 0 + k * 5.1, x * 0], -1), 1, 90 + k, 1) > -.42
        encre = np.maximum(encre, (1 - rond(np.abs(y - y0 - .0105 * plume), .0012, .0032)) * mot * (x > .1) * (x < fin))
    u, v = (x - .7) / .16, (y - .43) / .2
    limbe = np.abs(np.abs(u) - .55 * np.sqrt(np.clip(1 - v * v, 0, 1))) * (np.abs(v) < 1) + (np.abs(v) >= 1)
    encre = np.maximum(encre, (1 - rond(limbe, .02, .06)) * .8)
    encre = np.maximum(encre, ((np.abs(u) < .03) & (np.abs(v) < 1.15)) * .8)
    encre = np.maximum(encre, ((np.abs(((v * 5 - np.abs(u) * 2) % 1) - .5) < .07) & (np.abs(u) < .5 * np.sqrt(np.clip(1 - v * v, 0, 1)))) * .5)
    c = melange(c, np.broadcast_to(np.array([.17, .12, .1]), c.shape), np.clip(encre, 0, 1) * .8)
    return c, normale(.3 * f, 1, n), np.stack([1 + 0 * x, .9 + 0 * x, x * 0], -1)


def fumee(n):
    """Volutes sans couture, lues deux fois par la matière de fumée."""
    x, y = grille(n)
    g = tuile(x + .06 * tuile(x, y, 4, 3), y, 5, 11, 5) * .5 + .5
    return np.repeat(np.clip(g, 0, 1)[..., None], 3, 2), np.broadcast_to(np.array([.5, .5, 1.]), (n, n, 3)), np.broadcast_to(np.array([1., 1., 0.]), (n, n, 3))


def brouillard(n, graine, pente, bas, haut, etire=1.):
    """Bruit sans couture, bâti en fréquences : de `bas` à `haut` motifs par image. Chaque valeur de 0 à 1 y tient autant de place qu'une autre,
    si bien qu'un seuil à .3 couvre trois dixièmes de la surface. `etire` : combien de fois le motif est plus long que large, de haut en bas."""
    i, j = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    blanc = (_brasse(i * 73856093 ^ (j + 1) * 19349663 ^ (graine + 1) * 83492791) >> np.uint64(40)).astype(float) / float(1 << 24)
    f = np.hypot(np.fft.fftfreq(n)[:, None] * etire, np.fft.rfftfreq(n)[None]) * n
    bande = np.where(f > 0, np.maximum(f, 1e-9) ** -pente, 0) * rond(f, bas * .5, bas) * (1 - rond(f, haut, haut * 1.5))
    g = np.fft.irfft2(np.fft.rfft2(blanc) * bande, s=(n, n))
    rang = np.empty(n * n)
    rang[np.argsort(g, None, kind="stable")] = np.arange(n * n)
    return (rang / (n * n - 1)).reshape(n, n)


def patine(n):
    """Ce que les années laissent partout, en une image de 80 cm : le relief des rayures et des coups (rouge, vert), les éclats (bleu), les taches (alpha).

    Une rayure se reconnaît à sa pente : inutile de la dessiner deux fois. C'est cette image qui empêche un meuble d'avoir l'air neuf."""
    h = Hasard(907)
    rayure, creux, bord = np.zeros((n, n)), np.zeros((n, n)), np.zeros((n, n))

    def fenetre(x, y, r):
        """Les cases autour d'un point, en pixels, d'un bord à l'autre de l'image."""
        i, j = np.arange(int(y - r) - 1, int(y + r) + 2), np.arange(int(x - r) - 1, int(x + r) + 2)
        return np.ix_(i % n, j % n), j[None] - x, i[:, None] - y
    k = n / 800                                                               # pixels par millimètre
    for m in range(560):                                                      # rayures : un trait fin, un peu courbe, qui s'efface aux deux bouts
        long, large, fort = h(6, 30) if h() < .7 else h(30, 130), h(.28, .6), h(.25, 1) ** 1.6
        a, courbe = (h(-.22, .22) + pi / 2 if h() < .5 else h(0, pi)), h(-.002, .002)
        if m % 9 == 0:
            ou, sens = (h(0, n), h(0, n)), a                                  # un même frottement laisse plusieurs traits voisins
        elif m % 9 < 4:
            ou, a = (ou[0] + h(-9, 9) * k, ou[1] + h(-9, 9) * k), sens + h(-.06, .06)
        else:
            ou = h(0, n), h(0, n)
        c, dx, dy = fenetre(*ou, long * k / 2)
        u, v = (dx * np.cos(a) + dy * np.sin(a)) / k, (dy * np.cos(a) - dx * np.sin(a)) / k
        v = v - courbe * u * u
        s = np.clip(1 - np.abs(u) / (long / 2), 0, 1)
        trait = fort * (1 - rond(np.abs(v), large * .35, large * (.6 + s))) * rond(s, 0, .35)
        rayure[c] = np.maximum(rayure[c], trait)
    for m in range(110):                                                      # coups : une cuvette et son bourrelet
        r, fort = h(.8, 2.0) if h() < .8 else h(2.0, 5.5), h(.2, .8)
        a, plat = h(0, pi), h(.45, 1)
        c, dx, dy = fenetre(h(0, n), h(0, n), r * k * 1.7)
        d = np.hypot(dx * np.cos(a) + dy * np.sin(a), (dy * np.cos(a) - dx * np.sin(a)) / plat) / (r * k)
        d = d * (1 + .28 * np.sin(2 * np.arctan2(dy, dx) + m) + .16 * np.sin(5 * np.arctan2(dy, dx) + 2.3 * m))          # un coup n'est jamais rond
        creux[c] = np.maximum(creux[c], fort * (1 - rond(d, .25, 1)))
        bord[c] = np.maximum(bord[c], fort * rond(d, .8, 1) * (1 - rond(d, 1, 1.5)))
    eclat, tache = brouillard(n, 11, 1.25, 3, 420), brouillard(n, 13, 1.9, 2, 60)
    tache = np.clip(tache * .86 + .14 * eclat, 0, 1)
    pente = normale(.55 * rayure + 1.5 * creux - .35 * bord, -2.6, n)
    return np.concatenate([pente[..., :2], eclat[..., None], tache[..., None]], -1)


# -- le menu : ce que l'on voit à cinquante centimètres, le même pour toute une famille de matières ------------------------
def cellules(n, m, graine, jeu=.9):
    """Pavage irrégulier sans couture, m × m cellules. Rend la distance au cœur, celle au bord voisin (en cellules) et un tirage par cellule."""
    x, y = grille(n)
    x, y = x * m, y * m
    i, j = np.floor(y).astype(int), np.floor(x).astype(int)
    hash_ = lambda a, b, k: (_brasse((a % m) * 7919 + (b % m) * 104729 + (graine + 1) * 15485863 + k * 32452843) >> np.uint64(40)).astype(float) / float(1 << 24)
    d1, d2, qui = np.full(x.shape, 9.), np.full(x.shape, 9.), np.zeros(x.shape)
    for da in (-1, 0, 1):
        for db in (-1, 0, 1):
            a, b = i + da, j + db
            d = np.hypot(a + .5 + jeu * (hash_(a, b, 0) - .5) - y, b + .5 + jeu * (hash_(a, b, 1) - .5) - x)
            pres = d < d1
            d2 = np.where(pres, d1, np.minimum(d2, d))
            d1, qui = np.where(pres, d, d1), np.where(pres, hash_(a, b, 2), qui)
    return d1, d2 - d1, qui


def _tire(i, graine):
    return (_brasse(np.asarray(i) * 7919 + graine * 104729 + 13) >> np.uint64(40)).astype(float) / float(1 << 24)


def _menu(h, force, clair, n):
    """Relief (rouge, vert) et clarté (bleu, .5 au repos)."""
    clair = np.clip(.5 + clair - clair.mean(), 0, 1)
    return np.concatenate([normale(h, force, n)[..., :2], clair[..., None]], -1)


def trame(n, fils=(60, 50), rond_=.55, duvet=.10):
    """Armure toile, neuf fils au centimètre : assez gros pour se voir à un mètre. Les fils n'ont ni la même grosseur ni la même teinte, et un sur quinze est bouchonneux."""
    x, y = grille(n)
    vague = brouillard(n, 31, 1.6, 3, 30) - .5, brouillard(n, 32, 1.6, 3, 30) - .5
    X, Y = x * fils[0] + vague[0] * .8, y * fils[1] + vague[1] * .8
    i, j = np.floor(X).astype(int), np.floor(Y).astype(int)
    a, b = X - i, Y - j
    gros_i, gros_j = .78 + .22 * _tire(i % fils[0], 1) + .16 * rond(brouillard(n, 33, .8, 4, 120, 9.), .88, .97), .78 + .22 * _tire(j % fils[1], 2) + .16 * rond(brouillard(n, 34, .8, 4, 120, 1 / 9), .88, .97)
    fil = lambda c, g: np.sqrt(np.clip(1 - ((2 * c - 1) / np.minimum(g, 1)) ** 2, 0, 1))
    dessus = (i + j) % 2 == 0
    epais = [(_tire(c % f, 8 + k) > .93) * (.35 + .65 * rond(brouillard(n, 36 + k, .9, 3, 60, e), .4, .7)) for k, (c, f, e) in enumerate(((i, fils[0], 9.), (j, fils[1], 1 / 9)))]
    gros_i, gros_j = np.maximum(gros_i, epais[0]), np.maximum(gros_j, epais[1])
    chaine = (1 + .45 * epais[0]) * fil(a, gros_i) * np.where(dessus, rond_ + (1 - rond_) * np.sin(pi * b), .30 * (1 - np.sin(pi * b)))
    lisse = (1 + .45 * epais[1]) * fil(b, gros_j) * np.where(dessus, .30 * (1 - np.sin(pi * a)), rond_ + (1 - rond_) * np.sin(pi * a))
    h = np.maximum(chaine, lisse)
    fibre = brouillard(n, 35, .3, 150, 480) - .5
    teinte = np.where(chaine > lisse, _tire(i % fils[0], 3), _tire(j % fils[1], 4)) - .5
    toron = np.sin(np.where(chaine > lisse, a * 7 + b * 5, b * 7 + a * 5)) * h                # chaque fil est lui-même retors
    return _menu(h + .10 * toron + duvet * fibre, 3.6, .44 * h + .06 * toron + .26 * teinte + .09 * np.maximum(*epais) + duvet * 1.6 * fibre, n)


def laine(n):
    """Gros fils retors et feutrés : 6 au centimètre, avec leur torsion et leur duvet."""
    x, y = grille(n)
    m = 76
    X, Y = x * m + 1.1 * (brouillard(n, 41, 1.5, 3, 24) - .5), y * m + 1.1 * (brouillard(n, 42, 1.5, 3, 24) - .5)
    i, j = np.floor(X).astype(int), np.floor(Y).astype(int)
    a, b = X - i, Y - j
    dessus = (i + j) % 2 == 0
    brin = np.where(dessus, np.sin(pi * a) * (.5 + .5 * np.sin(pi * b)), np.sin(pi * b) * (.5 + .5 * np.sin(pi * a)))
    tors = np.sin(np.where(dessus, a * 5 + b * 11, b * 5 + a * 11))
    poil = brouillard(n, 43, .35, 80, 420) - .5
    return _menu(brin + .16 * tors * brin + .55 * poil, 2.4, .34 * brin + .10 * tors * brin + .34 * poil + .16 * (_tire(np.where(dessus, i % m, j % m + 500), 5) - .5), n)


def fibre(n):
    """Bois brossé par les années : veines en relief, pores en tirets, fentes fines. Le fil monte avec v."""
    veine, fin = brouillard(n, 51, .9, 6, 300, 26.) - .5, brouillard(n, 52, .25, 90, 480, 11.) - .5
    pore = rond(brouillard(n, 53, .1, 60, 300, 13.), .93, .985)
    fente = rond(brouillard(n, 54, .9, 8, 130, 40.), .988, .999)
    return _menu(1.1 * veine + .8 * fin - 1.3 * pore - 2.0 * fente, 1.35, .42 * veine + .36 * fin - .26 * pore - .34 * fente, n)


def grain(n):
    """Pierre de près : cristaux, piqûres, arêtes de taille."""
    gros, fin = brouillard(n, 61, 1.1, 4, 420) - .5, brouillard(n, 62, .2, 110, 480) - .5
    trou = rond(brouillard(n, 63, .5, 20, 160), .93, .985)
    d, bord, qui = cellules(n, 110, 64)
    return _menu(1.5 * gros + .7 * fin - 1.6 * trou + .5 * (qui - .5) * rond(bord, 0, .25), 1.7, .30 * gros + .30 * fin - .34 * trou + .16 * (qui - .5), n)


def sable(n):
    """Enduit à la chaux : grains de sable, coups de taloche, fendilles."""
    taloche, grains = brouillard(n, 71, 1.5, 3, 90, .35) - .5, brouillard(n, 72, .1, 70, 330) - .5
    d, bord, qui = cellules(n, 9, 73)
    fend = (1 - rond(bord + .05 * (brouillard(n, 74, .8, 10, 200) - .5), .004, .022)) * rond(brouillard(n, 75, 1.8, 2, 12), .72, .86)
    saillant = rond(grains, .26, .46)
    return _menu(1.6 * taloche + .9 * grains + .8 * saillant - .7 * fend, 1.3, .10 * taloche + .26 * grains + .08 * saillant - .12 * fend, n)


def martele(n):
    """Métal battu : une cuvette par coup de marteau, et la brosse qui l'a nettoyé depuis."""
    d, bord, qui = cellules(n, 9, 81, .8)
    brosse, piqure = brouillard(n, 82, .2, 60, 480, .08) - .5, rond(brouillard(n, 83, .7, 20, 260), .955, .99)
    return _menu(2.4 * d ** 2 + .22 * brosse - 1.1 * piqure, 1.6, .30 * brosse - .30 * piqure + .10 * rond(d, .3, .8) + .10 * (qui - .5), n)


def affute(n):
    """Acier passé à la pierre : des raies fines et serrées, toutes dans le même sens, et quelques-unes plus franches qui s'en écartent un peu. Le fil monte avec v."""
    fin, moyen = brouillard(n, 111, .15, 120, 500, 40.) - .5, brouillard(n, 112, .6, 30, 300, 24.) - .5
    franc = rond(brouillard(n, 113, .3, 60, 300, 60.), .90, .985)
    x, y = grille(n)
    biais = rond(np.sin(TAU * (x * 23 + y * 2 + .35 * (brouillard(n, 114, 1.6, 2, 12) - .5))), .9965, 1) * rond(brouillard(n, 115, 1.2, 3, 30), .62, .8)
    piqure = rond(brouillard(n, 116, .8, 30, 300), .988, .999)
    return _menu(.55 * fin + .45 * moyen - 1.1 * franc - 1.3 * biais - .9 * piqure, 1.1, .34 * fin + .22 * moyen + .20 * franc + .16 * biais - .34 * piqure, n)


def mie(n):
    """Mie de pain : des alvéoles de toutes tailles, aux parois minces et luisantes."""
    h = np.zeros((n, n))
    for m, graine, fort in ((7, 121, 1.), (17, 122, .7), (44, 123, .42), (90, 124, .2)):
        d, bord, qui = cellules(n, m, graine)
        h = np.maximum(h, fort * (qui > .45) * (1 - rond(d, .10 + .22 * qui, .34 + .22 * qui)))
    fin = brouillard(n, 125, .5, 60, 480) - .5
    return _menu(-1.6 * h + .35 * fin, 2.2, -.42 * h + .16 * fin, n)


def croute(n):
    """Croûte de pain : cloquée, craquelée en séchant, farine restée dans les creux."""
    d, bord, qui = cellules(n, 15, 131)
    fend = (1 - rond(bord + .07 * (brouillard(n, 132, .8, 10, 200) - .5), .0, .035)) * rond(brouillard(n, 133, 1.5, 2, 16), .45, .7)
    cloque, fin = brouillard(n, 134, 1.3, 8, 90) - .5, brouillard(n, 135, .3, 90, 460) - .5
    farine = rond(brouillard(n, 136, .8, 4, 200), .62, .82)
    return _menu(1.5 * cloque + .45 * fin - .8 * fend, 1.7, .22 * cloque + .22 * fin - .22 * fend + .30 * farine, n)


def torsade(n):
    """Jonc ou chanvre tordu : des brins couchés en biais, chacun rond, sec et fendillé. Le brin monte avec v."""
    x, y = grille(n)
    vague = brouillard(n, 101, 1.4, 4, 60) - .5
    s = x * 9 + y * 14 + .9 * vague
    brin, bombe = np.floor(s), np.abs(np.sin(pi * s))
    fil = brouillard(n, 102, .35, 40, 420) - .5
    strie = np.sin(TAU * (s * 7 + 1.2 * fil)) * .5
    return _menu(1.5 * bombe ** .6 + .18 * strie + .5 * fil, 1.5, .34 * (bombe ** .5 - .6) + .10 * strie + .40 * fil + .24 * (_tire(brin % 23, 7) - .5), n)


def fleur(n):
    """Fleur du cuir : petites écailles inégales, pores, rides où la peau plie."""
    d, bord, qui = cellules(n, 62, 91)
    ride = np.abs(brouillard(n, 92, 1.2, 3, 60) - .5)
    creux, sillon = 1 - rond(bord, .02, .30), 1 - rond(ride, .0, .030)
    fin = brouillard(n, 93, .3, 120, 480) - .5
    return _menu(-1.0 * creux - 1.5 * sillon + .25 * (qui - .5) + .2 * fin, 1.9, -.26 * creux - .30 * sillon + .14 * (qui - .5) + .14 * fin, n)


def craquele(n):
    """Glaçure tressaillée : un réseau de cheveux bruns sous une surface lisse. Aucun trou."""
    d, bord, qui = cellules(n, 13, 95)
    d2, bord2, _ = cellules(n, 31, 96)
    vague = .05 * (brouillard(n, 97, .9, 12, 200) - .5)
    large = rond(brouillard(n, 98, 1.8, 2, 10), .25, .5)
    trait = np.maximum((1 - rond(bord + vague, .002, .016)) * large, .55 * (1 - rond(bord2 + vague, .002, .030)) * (1 - large))
    return _menu(.5 * (brouillard(n, 99, 2., 2, 14) - .5) - .25 * trait, .8, -.34 * trait + .05 * (brouillard(n, 94, .6, 20, 300) - .5), n)


def pulpe(n):
    """Papier chiffon : fibres mêlées, nuages de pâte."""
    a, b = brouillard(n, 85, .5, 30, 400, 5.) - .5, brouillard(n, 86, .5, 30, 400, .2) - .5
    return _menu(a + b, .9, .16 * (a + b) + .08 * (brouillard(n, 87, 1.6, 3, 40) - .5), n)


def ecrit(chemin, image):
    """PNG 8 bits, trois ou quatre canaux, sans bibliothèque : Blender n'apporte pas Pillow."""
    p = (np.clip(image, 0, 1) * 255 + .5).astype(np.uint8)
    h, l, c = p.shape
    def morceau(nom, d):
        return struct.pack(">I", len(d)) + nom + d + struct.pack(">I", zlib.crc32(nom + d))
    lignes = np.concatenate([np.zeros((h, 1), np.uint8), p.reshape(h, -1)], 1).tobytes()
    chemin.write_bytes(b"\x89PNG\r\n\x1a\n" + morceau(b"IHDR", struct.pack(">IIBBBBB", l, h, 8, 6 if c == 4 else 2, 0, 0, 0)) + morceau(b"IDAT", zlib.compress(lignes, 6)) + morceau(b"IEND", b""))


def recette():
    """L'empreinte de ce qui dessine les images : ce fichier et ses réglages. Elle change, les images se refont."""
    table = json.loads((ICI / "matieres.json").read_text("utf-8"))
    texte = Path(__file__).read_text("utf-8") + json.dumps({k: table[k] for k in ("peints", "patine", "menus")}, sort_keys=True)
    return hashlib.sha256(texte.encode()).hexdigest()


def a_jour(dossier):
    """Vrai si les images du dossier viennent bien de cette recette."""
    marque = Path(dossier) / "recette.txt"
    return marque.exists() and marque.read_text("utf-8").strip() == recette()


def peins(dossier):
    dossier, table = Path(dossier), json.loads((ICI / "matieres.json").read_text("utf-8"))
    dossier.mkdir(parents=True, exist_ok=True)
    for nom, fiche in table["peints"].items():
        for carte, image in zip(("Couleur", "Normale", "ORM"), globals()[nom](fiche["pixels"])):
            ecrit(dossier / f"T_Sauge07_{nom}_{carte}.png", image)
    ecrit(dossier / "T_Sauge07_patine_Usure.png", patine(table["patine"]["pixels"]))
    for nom, fiche in table["menus"].items():
        ecrit(dossier / f"T_Sauge07_{nom}_Menu.png", globals()[nom](fiche["pixels"]))
    (dossier / "recette.txt").write_text(recette(), "utf-8")
    return dossier


if __name__ == "__main__":
    print(peins(sys.argv[1]))
