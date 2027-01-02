"""Oréa | Maison Sauge 07. Motifs dessinés par le calcul : bois de bout, feuille, émail, tapis, tenture, carte et page.

Rien n'est copié : chaque image naît d'une graine et de formules. Trois cartes par motif, comme les jeux téléchargés :
Couleur (sRGB), Normale (DirectX, vert vers le bas) et ORM (ombre, rugosité, métal)."""
import json
from math import pi
from pathlib import Path
import struct
import sys
import zlib

import numpy as np

from toile import TAU, nuage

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
    """Glaçure : coulures, tressaillage fin et points de cuisson."""
    x, y = grille(n)
    coule = tuile(x, y, 3, 2)
    a = np.minimum(np.abs(tuile(x, y, 14, 3, 2)), np.abs(tuile(x, y, 15, 4, 2)))
    trait = 1 - rond(a, .0, .03)
    point = rond(tuile(x, y, 60, 6, 1), .62, .8)
    clair = .55 + .2 * coule - .16 * trait - .2 * point
    return np.repeat(clair[..., None], 3, 2), normale(.5 * coule - .4 * trait - point, 1.1, n), np.stack([1 - .2 * trait, .35 + .35 * trait + .2 * coule, x * 0], -1)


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


def ecrit(chemin, image):
    """PNG RVB 8 bits, sans bibliothèque : Blender n'apporte pas Pillow."""
    p = (np.clip(image, 0, 1) * 255 + .5).astype(np.uint8)
    h, l, _ = p.shape
    def morceau(nom, d):
        return struct.pack(">I", len(d)) + nom + d + struct.pack(">I", zlib.crc32(nom + d))
    lignes = np.concatenate([np.zeros((h, 1), np.uint8), p.reshape(h, -1)], 1).tobytes()
    chemin.write_bytes(b"\x89PNG\r\n\x1a\n" + morceau(b"IHDR", struct.pack(">IIBBBBB", l, h, 8, 2, 0, 0, 0)) + morceau(b"IDAT", zlib.compress(lignes, 6)) + morceau(b"IEND", b""))


def peins(dossier):
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    for nom, fiche in json.loads((ICI / "matieres.json").read_text("utf-8"))["peints"].items():
        cartes = globals()[nom](fiche["pixels"])
        for carte, image in zip(("Couleur", "Normale", "ORM"), cartes):
            ecrit(dossier / f"T_Sauge07_{nom}_{carte}.png", image)
    return dossier


if __name__ == "__main__":
    print(peins(sys.argv[1]))
