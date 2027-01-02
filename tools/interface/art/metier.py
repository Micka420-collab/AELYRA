# SPDX-License-Identifier: GPL-3.0-or-later
"""AELYRA • le métier de la Trame : cordons de soie, médaillons, étiquettes et signes gravés de l'écran des compétences.

À quoi il sert : complète `pieces.py`, avec les mêmes outils, les mêmes options et le même manifeste. Les armes qui servent de
poutre sont dans `poutres.py`. Les tracés des cordons viennent de `tools/interface/trame.py`, comme les places de la fiche.

    python metier.py --kit <dossier du kit> --sortie DOSSIER [--seules …] [--echelle .5 --qualite 24]
    python metier.py --kit … --sortie DOSSIER --planche IMAGE.png      # planche contact aux tailles réelles
    python metier.py --kit … --sortie DOSSIER --verifier               # tailles, bords, lisibilité des signes en petit
    python metier.py --kit … --sortie DOSSIER --livrer DESTINATION     # copie et manifeste

Un point se lit à sa forme avant sa couleur : rond pour un point à trois rangs, losange pour un motif, nœud pour une couture,
grand sceau pour un maître-point. Fermé, il est terni ; ouvert, son or brille ; cousu, il est émaillé à la couleur de sa branche.
Chaque signe existe deux fois : incrusté d'or pour la laque sombre, gravé en creux pour l'émail.

Provenance : création originale, procédurale, sans ressource tierce.
"""
import argparse
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import pieces
from pieces import cerner, cercle, chemin, dorer, fil, laque, lisse, pinceau, planche, plaque, ternir

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.interface import trame  # noqa: E402

ETATS = ("Nue", *trame.SOIES)


# ================================================================ Outils de l'atelier
CLEF = np.array((-.52, -.62, .59), np.float32)


def brin(a, p, rayons, mat, ferme=False):
    """Fil qui monte et descend : `p` = points (x, y, z), en points de maquette."""
    import bpy
    c = bpy.data.curves.new("Brin", "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.use_fill_caps = "3D", 1., 4, True
    s = c.splines.new("POLY")
    s.points.add(len(p) - 1)
    for o, (x, y, z), r in zip(s.points, p, np.broadcast_to(rayons, len(p))):
        o.co, o.radius = (x, -y, z, 1.), max(.03, float(r))
    s.use_cyclic_u = ferme
    s.use_smooth = True
    return a._objet("Brin", c, mat)


def corde(a, trace, hauteur, rayon, mats, pas=7., torons=3, ferme=False, z=0., tours=None):
    """Cordage commis : des torons tournent autour du tracé, un tour tous les `pas` points ou `tours` en tout."""
    p = np.column_stack((np.asarray(trace, float), np.broadcast_to(hauteur, len(trace)) + z))
    p = p[:-1] if ferme else p
    d = np.roll(p, -1, 0) - np.roll(p, 1, 0) if ferme else np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    cote = np.stack((-d[:, 1], d[:, 0], np.zeros(len(d))), 1)
    cote /= np.linalg.norm(cote, axis=1, keepdims=True)
    dessus = np.cross(d, cote)
    s = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))))
    s /= s[-1] + np.linalg.norm(p[0] - p[-1]) * ferme if ferme else s[-1]
    tours = tours or round(np.linalg.norm(np.diff(p, axis=0), axis=1).sum() / pas)
    for i in range(torons):
        u = 2 * math.pi * (tours * s + i / torons)
        brin(a, p + rayon * .50 * (np.cos(u)[:, None] * cote + np.sin(u)[:, None] * dessus), rayon * .56, mats[i % len(mats)], ferme)


def rampe(l, tons):
    """Teinte peinte selon la lumière : `tons` = ((lumière, (r, v, b)), …)."""
    return np.stack([np.interp(l, [p for p, _ in tons], [c[i] / 255 for _, c in tons]) for i in range(3)], -1).astype(np.float32)


def eclairage(t, h):
    """Lumière reçue (0 à 1) et éclat vif d'un relief donné en points de hauteur."""
    gy, gx = np.gradient(h * t.e)
    n = 1 / np.sqrt(gx * gx + gy * gy + 1)
    l = (-gx * CLEF[0] - gy * CLEF[1] + CLEF[2]) * n
    demi = CLEF + np.array((0, 0, 1), np.float32)
    demi /= np.linalg.norm(demi)
    s = np.clip((-gx * demi[0] - gy * demi[1] + demi[2]) * n, 0, 1)
    return np.clip(.5 + .5 * l, 0, 1) ** 1.5, s


def email(nom, c, rug=.22, sss=.2):
    from orfevre import matiere
    return matiere(nom, **{"Base Color": (*c, 1.), "Roughness": rug, "Coat Weight": .6, "Coat Roughness": .08, "Specular IOR Level": .4,
                           "Subsurface Weight": sss, "Subsurface Radius": (2.4, 1., .8), "Subsurface Scale": 1.2})[0]


# ================================================================ Soies
SOIES = {  # deux tons et le fil clair qui court entre eux
    "Or": ((.86, .43, .060), (.58, .24, .026), (1., .66, .22)),
    "Corail": ((.72, .080, .034), (.40, .030, .015), (.94, .23, .12)),
    "Azur": ((.060, .27, .58), (.022, .12, .33), (.20, .52, .84)),
    "Nue": ((.088, .084, .070), (.050, .050, .044), (.140, .130, .104)),          # du chanvre que personne n'a encore teint
}


def _soie(nom, c, eclat=.3):
    from orfevre import matiere
    return matiere(nom, **{"Base Color": (*c, 1.), "Roughness": .46, "Specular IOR Level": eclat, "Sheen Weight": .45, "Sheen Roughness": .35,
                           "Anisotropic": .5})[0]


def soies(a, nom):
    a_, b_, c_ = (_soie(f"Soie{nom}{i}", c, .12 if nom == "Nue" else .42) for i, c in enumerate(SOIES[nom]))
    return [a_, b_, a_, c_]


def duvet(a, trace, rayon, mat, graine, combien):
    """Quelques fibres échappées : un cordon de soie n'est jamais net."""
    g = np.random.default_rng(graine)
    p = np.asarray(trace)
    for _ in range(combien):
        i = int(g.integers(4, len(p) - 6))
        d = p[i + 4] - p[i]
        d = d / (np.linalg.norm(d) or 1)
        n = np.array((-d[1], d[0])) * g.choice((-1, 1))
        o = p[i] + n * rayon * .8
        l, h = g.uniform(3., 7.), g.uniform(.8, 2.6)
        a.tube([tuple(o), tuple(o + d * l * .5 + n * h), tuple(o + d * l + n * h * .4)], ((0., .24), (.5, .20), (1., .06)), mat, z=1., pas=.8)


def _cordon(forme, etat):
    x, y, l, h = trame.cadre(forme)
    epais = {"Couture": 2.7, "Long": 2.5}.get(forme.split("_")[0], 3.3) * (.86 if etat == "Nue" else 1.)

    @planche(f"Soie_{forme}_{etat}", (x, y, l, h), (l * 2, h * 2), ombre=.55, marge=2., apres=(cerner(.7, .7, (3, 6, 8)),))
    def dessin(a):
        trace = pieces.repartir(trame.courbe(forme, 96), .5)
        m = soies(a, etat)
        corde(a, trace, 1.5, epais, m, pas=8.5, torons=4)
        duvet(a, trace, epais, m[0], sum(map(ord, forme)), 3 + len(trace) // 40)


def _faufil(forme):
    """Point de bâti : un fil clair passé à grands points. Sa couleur vient de la fiche."""
    x, y, l, h = trame.cadre(forme)

    @planche(f"Faufil_{forme}", (x, y, l, h), (l * 2, h * 2), ombre=.5, marge=2., apres=(cerner(.7, .85, (3, 6, 8)),))
    def dessin(a):
        trace = pieces.repartir(trame.courbe(forme, 96), .5)
        m = [_soie("Bati", (.86, .84, .78), .5), _soie("BatiSombre", (.60, .58, .54), .4)]
        long, vide, k = 17, 9, 7
        while k + long < len(trace) - 4:
            q = trace[k:k + long]
            u = np.linspace(0, math.pi, len(q))
            corde(a, q, 1.1 + 1.5 * np.sin(u) ** .5, 1.75, m, pas=5., torons=2)
            k += long + vide


for _f in trame.FORMES:
    cote = _f.endswith("_d")
    teintes = {"Couture": trame.SOIES[1:] if cote else trame.SOIES[:2], "Long": ("Azur",) if cote else ("Or",)}.get(_f.split("_")[0], trame.SOIES)
    for _e in ("Nue", *teintes):
        _cordon(_f, _e)
    _faufil(_f)

# ================================================================ Médaillons
EMAUX = {
    "Or": dict(haut=(120, 62, 8), bas=(232, 158, 44), reflet=(255, 240, 186)),
    "Corail": dict(haut=(104, 18, 16), bas=(224, 82, 54), reflet=(255, 210, 184)),
    "Azur": dict(haut=(10, 50, 108), bas=(54, 146, 214), reflet=(200, 240, 255)),
    "Ouvert": dict(haut=(5, 17, 23), bas=(10, 40, 46), reflet=(96, 160, 158)),
    "Clos": dict(haut=(8, 15, 19), bas=(13, 24, 29), reflet=(46, 66, 70)),
}
M = 32.


def guilloche(cx, cy, r, reflet, rayons=40, calme=.34):
    """Le métal gravé au tour, que l'émail laisse voir : des rayons ondés, deux éventails de lumière, et le milieu tranquille sous le signe."""
    def f(t, m):
        dx, dy = t.x - cx, t.y - cy
        d, u = np.hypot(dx, dy) / r, np.arctan2(dy, dx)
        k = lisse(d, calme, .78) * m
        onde = np.sin(rayons * u + 2.2 * np.sin(d * r * .62))
        eventail = np.clip(np.cos(2 * (u + 1.0)), 0, 1) ** 2.4
        t.c[..., :3] = np.clip(t.c[..., :3] * (1 + .17 * onde * k)[..., None], 0, 1)
        t.eclairer(reflet, np.clip(eventail * k * (.26 + .12 * onde), 0, 1))
    return f


def _bain(contour, etat, moitie=None):
    """Le fond d'un médaillon : laque sombre, ou émail bombé sur guilloché, où la lumière descend."""
    vif = etat in trame.SOIES
    d = laque(contour, EMAUX[etat], alpha=1., grain=.16 if vif else .34, chant=.72 if vif else .5, profondeur=3.2, lustre=.26 if vif else .10,
              foyer=(M, M + 12, 17, 12, .26) if vif else None, decor=guilloche(M, M, 24., EMAUX[etat]["reflet"]) if vif else None)
    if moitie is None:
        return d
    peindre = d["peintre"]

    def couper(t):
        avant = t.c.copy()
        peindre(t)
        k = lisse(t.x - M + .22 * (t.y - M), -.5, .5)                  # les deux émaux se rejoignent sur une ligne penchée
        k = k if moitie else 1 - k
        t.c[...] = avant + (t.c - avant) * k[..., None]
    return dict(peintre=couper)


def piquer(a, points, mat, l=1.5, r=.42, z=1.2):
    """Petits points de couture, un sur chaque position, dans le sens du bord."""
    n = len(points)
    for i, (x, y) in enumerate(points):
        (p, q), (u, v) = points[i - 1], points[(i + 1) % n]
        d = math.hypot(u - p, v - q) or 1
        dx, dy = (u - p) / d * l, (v - q) / d * l
        a.tube([(x - dx, y - dy), (x, y), (x + dx, y + dy)], ((0., r * .5), (.5, r), (1., r * .5)), mat, z=z, pas=.6)


def _finir(etat):
    return (ternir(.50, .58), cerner(.8, .8)) if etat == "Clos" else (dorer(.80, 1.06, 1.12), cerner(.8, .85))


def _rayer(graine, force=.20, n=26):
    """Usure : des rayures fines sur le métal, prises par la lumière, et l'or qui s'en va sur les bords."""
    def f(t):
        g = np.random.default_rng(graine)
        x0, y0, l, h = t.cadre
        lignes = []
        for _ in range(n):
            x, y, a, d = x0 + g.uniform(.1, .9) * l, y0 + g.uniform(.1, .9) * h, g.uniform(0, math.pi), g.uniform(1.5, l * .11)
            lignes.append([(x, y), (x + d * math.cos(a), y + d * math.sin(a))])
        m = t.trait(lignes, .32) * (t.or_ if t.or_ is not None else 1)
        t.eclairer((255, 244, 214), np.clip(np.roll(m, (1, 1), (0, 1)), 0, 1) * force)
        t.c[..., :3] *= (1 - m * force * 1.6)[..., None]
        use = lisse(t.bruit(3.2, 5), .60, .80) * (t.or_ if t.or_ is not None else 1)
        t.c[..., :3] *= (1 - use * .34)[..., None]
    return f


def _medaillon(forme, etats, cadre=64, visible=None, **k):
    def deco(dessin):
        for etat in etats:
            vif = etat not in ("Clos", "Ouvert")
            planche(f"Medaillon_{forme}_{etat}", (0, 0, cadre, cadre), (int(cadre * 2.5),) * 2, ombre=.75, marge=1., visible=visible, fonds=k["fonds"](etat),
                    brut=None if etat in ("Clos",) else f"Medaillon_{forme}_Clos", apres=(*_finir(etat), _rayer(len(forme) * 7)), )(dessin)
            pieces.PIECES[f"Medaillon_{forme}_{etat}"]["vif"] = vif
        return dessin
    return deco


SIMPLES = ("Clos", "Ouvert", *trame.SOIES)


@_medaillon("Rond", SIMPLES, visible=(6, 6, 52, 52), fonds=lambda e: (_bain(cercle(M, M, 21.6), e),))
def rond(a):
    # Un bouton de col : l'anneau d'or, son filet, et vingt points de couture.
    a.anneau(M, M, 23.2, 2.3, a.or_, z=.6)
    a.anneau(M, M, 20.4, .55, a.or_pale, z=1.)
    for y in (6.6, 57.4):                                     # les deux œillets où passe le cordon
        a.anneau(M, y, 2.5, 1., a.or_ombre, z=-.4)
    piquer(a, cercle(M, M, 17.9, 20)[:-1], a.or_pale)


def _carre(r, creux=1.2, n=10):
    """Losange aux côtés à peine rentrés."""
    s = [(M, M - r), (M + r, M), (M, M + r), (M - r, M), (M, M - r)]
    q = []
    for (x0, y0), (x1, y1) in zip(s, s[1:]):
        for i in range(n):
            t = i / n
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            d = math.hypot(x - M, y - M) or 1
            k = 1 - creux * math.sin(math.pi * t) / d
            q.append((M + (x - M) * k, M + (y - M) * k))
    return q + q[:1]


@_medaillon("Losange", SIMPLES, visible=(4, 4, 56, 56), fonds=lambda e: (_bain(_carre(25.6), e),))
def losange(a):
    a.tube(_carre(26.2), 2.1, a.or_, z=.6, ferme=True, pas=.9)
    a.tube(_carre(22.6), .5, a.or_pale, z=1., ferme=True, pas=.9)
    piquer(a, pieces.repartir(_carre(19.4), 5.5)[:-1], a.or_pale, l=1.5)
    for x, y in ((M, 4.6), (59.4, M), (M, 59.4), (4.6, M)):    # une perle à chaque pointe
        a.gemme(x, y, 3., a.or_pale, z=1.4)
        a.anneau(x, y, 3.3, .6, a.or_ombre, z=.8)


COUPLES = {"OrCorail": ("Or", "Corail"), "CorailAzur": ("Corail", "Azur"), "OrAzur": ("Or", "Azur")}


def _coussin(r, p=3.2, n=72):
    """Carré rond, posé sur la pointe des angles."""
    q = []
    for i in range(n):
        u = 2 * math.pi * i / n
        c, s = math.cos(u), math.sin(u)
        k = r / (abs(c) ** p + abs(s) ** p) ** (1 / p)
        q.append((M + k * c, M + k * s))
    return q + q[:1]


@_medaillon("Noeud", ("Clos", "Ouvert", *COUPLES), visible=(8, 8, 48, 48),
            fonds=lambda e: (_bain(_coussin(18.4), e),) if e not in COUPLES else (_bain(_coussin(18.4), COUPLES[e][0], 0), _bain(_coussin(18.4), COUPLES[e][1], 1)))
def noeud(a):
    # Un nœud carré : deux ganses se tiennent par les angles.
    corde(a, np.array(pieces.repartir(_coussin(19.8), .5)), 1.2, 2.7, [a.or_, a.or_pale, a.or_ombre], pas=8.5, ferme=True)
    for sx, sy in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
        x, y = M + sx * 17.2, M + sy * 17.2
        b = [(x - sx * 4.4, y - sy * .4), (x + sx * 1.5, y - sy * 3.6), (x + sx * 5.2, y + sy * 1.2), (x + sx * 1.2, y + sy * 5.2), (x - sx * 3.6, y + sy * 1.5), (x - sx * .4, y - sy * 4.4)]
        corde(a, np.array(pieces.repartir(chemin("M%f %f C %f %f %f %f %f %f C %f %f %f %f %f %f" % (*b[0], *b[1], x + sx * 6, y - sy * 2, *b[2], x + sx * 5, y + sy * 5, *b[4], *b[5])), .5)), 2.6, 1.7, [a.or_pale, a.or_],
              pas=6.)


S = 58.


def _festons(r, n=20, creux=2.1):
    return [(S + (r + creux * math.cos(n * u)) * math.cos(u), S + (r + creux * math.cos(n * u)) * math.sin(u)) for u in (2 * math.pi * i / 360 for i in range(361))]


def _bain_sceau(etat):
    vif = etat in trame.SOIES
    return laque(cercle(S, S, 33.5, 160), EMAUX[etat], alpha=1., grain=.18 if vif else .34, chant=.8 if vif else .5, profondeur=5., lustre=.30 if vif else .10,
                 foyer=(S, S + 19, 30, 20, .30) if vif else (S, S, 30, 30, .10), decor=guilloche(S, S, 33.5, EMAUX[etat]["reflet"], 64) if vif else None)


@_medaillon("Sceau", SIMPLES, cadre=116, visible=(10, 10, 96, 96), fonds=lambda e: (_bain_sceau(e),))
def sceau(a):
    # Le poids du métier : un disque festonné, lourd, percé en haut ; c'est lui qui tend tout le cordon.
    plaque(a, [_festons(44.6), cercle(S, S, 34.4, 120)], a.or_icone, z=0., ep=3.4, biseau=2.2)
    a.anneau(S, S, 41.2, .8, a.or_pale, z=2.9)
    corde(a, np.array(pieces.repartir(cercle(S, S, 37.6, 160), .5)), 3., 1.75, [a.or_, a.or_ombre, a.or_pale], pas=6.4, ferme=True)
    a.anneau(S, S, 34., 1.3, a.or_pale, z=2.6)
    for i in range(20):                                       # un clou dans chaque feston
        u = 2 * math.pi * i / 20
        a.gemme(S + 44.4 * math.cos(u), S + 44.4 * math.sin(u), 1.25, a.or_pale, z=2.8)
    a.anneau(S, 10.4, 4.4, 1.7, a.or_ombre, z=.2)
    piquer(a, cercle(S, S, 30.2, 34)[:-1], a.or_pale, l=1.7, r=.5, z=1.)


def _batir(forme, points, r=1.25, cadre=64, visible=None):
    """Ce qui attend d'être validé : de grands points de bâti par-dessus l'anneau, en attendant la soie.

    `points` : le milieu de chacun, son sens en degrés et sa demi-longueur ; la main qui les a faits n'est pas une machine."""
    @planche(f"Medaillon_{forme}_Bati", (0, 0, cadre, cadre), (int(cadre * 2.5),) * 2, ombre=.95, marge=1., visible=visible, apres=(cerner(.8, .95, (3, 6, 8)),))
    def dessin(a):
        m, g = [_soie("Bati", (.86, .84, .78), .5), _soie("BatiSombre", (.60, .58, .54), .4)], np.random.default_rng(len(forme) * 11)
        for x, y, angle, l in points:
            u, l = math.radians(angle + g.uniform(-11, 11)), l * g.uniform(.9, 1.1)
            s = np.linspace(-l, l, 24)
            corde(a, np.stack([x + s * math.cos(u), y + s * math.sin(u)], 1), 1.4 + 3.4 * np.sqrt(np.clip(1 - (s / l) ** 2, 0, 1)), r, m, pas=3.6, torons=2)


def _rayons(c, r, angles, l):
    return [(c + r * math.cos(math.radians(u)), c + r * math.sin(math.radians(u)), u, l) for u in angles]


_batir("Rond", _rayons(M, 23., (-154, -112, -68, -26, 14, 166), 6.4), visible=(6, 6, 52, 52))                    # le bas est pris par les perles des rangs
_batir("Losange", [(M + sx * d, M + sy * (26.2 - d) * .96, math.degrees(math.atan2(sy, sx)), 6.) for sx in (-1, 1) for sy in (-1, 1) for d in (9., 17.)], visible=(4, 4, 56, 56))
_batir("Noeud", [(M + a * 19.8, M + b * 7.5, 0 if a > 0 else 180, 6.) for a in (-1, 1) for b in (-1, 1)] + [(M + b * 7.5, M + a * 19.8, 90 * a, 6.) for a in (-1, 1) for b in (-1, 1)], visible=(8, 8, 48, 48))
_batir("Sceau", _rayons(S, 38.4, range(15, 375, 30), 8.6), r=1.5, cadre=116, visible=(10, 10, 96, 96))


# ================================================================ Rangs, étiquettes, choix
def _perle(etat):
    teinte = {"Vide": dict(haut=(3, 8, 11), bas=(9, 19, 24), reflet=(44, 66, 70)), **EMAUX}[etat]
    vif = etat != "Vide"

    def reflet(t):
        if vif:
            t.poser((255, 255, 250), np.exp(-(((t.x - 6.6) / 1.15) ** 2 + ((t.y - 6.1) / .85) ** 2)) * .9)
    planche(f"Perle_{etat}", (0, 0, 16, 16), (48, 48), ombre=.8, marge=.5, visible=(3, 3, 10, 10), brut=None if etat == "Vide" else "Perle_Vide",
            fonds=(laque(cercle(8, 8, 4.2), teinte, alpha=1., grain=.1, chant=.8, profondeur=1.1, lustre=.2),),
            apres=(*((dorer(.8, 1.1, 1.1),) if vif else (ternir(.5, .7),)), dict(f=reflet)["f"], cerner(.5, .85)))(lambda a: a.anneau(8, 8, 4.4, .8, a.or_, z=.4))


for _e in ("Vide", *trame.SOIES):
    _perle(_e)

L, H = 168, 48
TEINTURES = {  # le fond du bain, l'étoffe, et la couleur partie là où le pli frotte
    "Or": ((66, 33, 8), (160, 100, 27), (222, 172, 88)),
    "Corail": ((58, 11, 11), (148, 38, 27), (214, 112, 86)),
    "Azur": ((10, 30, 60), (34, 86, 138), (112, 170, 208)),
}


def _ruban(etat):
    """Étoffe teinte à la cuve : armure de toile aux fils inégaux, couleur partie sur les plis, fil d'or couché le long des lisières, frange nouée."""
    fond, etoffe, usee = (np.array(c, np.float32) / 255 for c in TEINTURES[etat])
    or_clair, or_brun = np.array((1., .86, .55), np.float32), np.array((.40, .22, .06), np.float32)

    def f(t):
        g = np.random.default_rng(sum(map(ord, etat)))
        bas = [(x, 37.2 + g.uniform(-.45, .45)) for x in np.linspace(156, 12, 37)]
        m = t.masque([(12, 10), (156, 10), *bas, (12, 10)])
        # La frange : quatre fils de chaîne par nœud, qui se resserrent puis s'ouvrent.
        fils, noeuds = [], []
        for x in np.arange(13.6, 155.4, 3.15):
            noeuds.append([(x - .45, 38.3), (x + .45, 38.5)])
            fils += [[(x + d, 36.8), (x + d * .25, 38.3), (x + d * 1.1 + g.uniform(-.3, .3), 42. + g.uniform(-.9, .5))] for d in (-1.05, 0., 1.05)]
        frange, nouee = t.trait(fils, .95), t.trait(noeuds, 1.7)
        t.poser(tuple(255 * (etoffe * .72 + usee * .20)), np.clip(frange * 1.3, 0, 1))
        t.poser(tuple(255 * (etoffe * .45 + usee * .55)), nouee)
        # L'armure : un fil dessus, un fil dessous, et chaque fil a sa grosseur.
        pas = 1.15
        i, j = np.floor(t.x / pas).astype(int), np.floor(t.y / pas).astype(int)
        fx, fy = t.x / pas - i, t.y / pas - j
        chaine, duite = g.uniform(.80, 1.14, 400)[np.clip(i, 0, 399)], g.uniform(.74, 1.18, 400)[np.clip(j, 0, 399)]
        dessus = (i + j) % 2 == 0
        fibre = np.where(dessus, np.sin(math.pi * fx) ** .6 * chaine, np.sin(math.pi * fy) ** .6 * duite * .92)
        v, u = np.clip((t.y - 10) / 27.5, 0, 1), np.clip((t.x - 12) / 144, 0, 1)
        creux = sum(p * np.exp(-((u - c) / w) ** 2) for c, w, p in ((.036, .018, .62), (.115, .030, .22), (.885, .030, .22), (.964, .018, .62)))
        crete = sum(p * np.exp(-((u - c) / w) ** 2) for c, w, p in ((.072, .014, 1.), (.928, .014, 1.), (.160, .030, .30), (.840, .030, .30)))
        jour = (.50 + .50 * np.clip(np.sin(math.pi * (v * .86 + .14)), 0, 1) ** .8) * (1 - creux) + .14 * crete
        c = fond + (etoffe - fond) * np.clip(jour * (.62 + .46 * fibre), 0, 1.25)[..., None]
        partie = np.clip(crete * .55 + lisse(t.bruit(11, 3), .60, .86) * .30 + np.exp(-((t.y - 36.6) / 1.1) ** 2) * .45, 0, 1) * (.55 + .45 * fibre)
        c = c + (usee - c) * np.clip(partie, 0, .8)[..., None]
        c = c * (1 - .26 * lisse(t.bruit(26, 9), .40, .95))[..., None]                       # une auréole de thé
        c = c * (1 - .55 * np.exp(-((t.y - 10.6) / 2.2) ** 2))[..., None]                   # l'ombre de la tringle
        # Le fil d'or couché : un brin rond, tenu par un point tous les trois pas, qui porte son ombre sur l'étoffe.
        for y in (14.0, 33.6):
            k = (t.x - 12) % 3.1 / 3.1
            brin = np.exp(-((t.y - y) / (.62 - .20 * (np.abs(k - .5) > .40))) ** 2)
            c = c * (1 - .55 * np.exp(-((t.y - y - .85) / .7) ** 2))[..., None]
            or_ = or_brun + (or_clair - or_brun) * np.clip(.20 + .95 * np.sin(math.pi * k) - (t.y - y) * .45, 0, 1)[..., None]
            c = c + (or_ - c) * np.clip(brin * 1.25, 0, 1)[..., None]
        t.poser(np.clip(c, 0, 1), m)
    return dict(peintre=f)


for _e in trame.SOIES:
    @planche(f"Etiquette_{_e}", (0, 0, L, H), (L * 5 // 2, H * 5 // 2), ombre=.7, marge=1., visible=(9, 6, 150, 34), fonds=(_ruban(_e),), texte=(20, 14, 128, 20),
             apres=(dorer(.8, 1.06, 1.1), cerner(.8, .8), _rayer(5, .25, 14)))
    def etiquette(a):
        fil(a, [(8, 9), (84, 9), (160, 9)], ((0., 1.7), (.5, 1.9), (1., 1.7)), a.or_, z=2.)
        for x in (7, 161):
            a.gemme(x, 9, 3.2, a.or_pale, z=2.2)
        for x in (38, 84, 130):                               # les passants qui tiennent le ruban
            a.anneau(x, 9, 2.3, .8, a.or_ombre, z=3.)


def _eteindre(cx, cy, dedans, dehors):
    """La lueur meurt avant le bord de l'image : aucun carré ne se devine autour."""
    def f(t):
        t.c[..., 3] *= 1 - lisse(np.hypot(t.x - cx, t.y - cy), dedans, dehors)
    return f


@planche("Medaillon_Choix", (0, 0, 96, 96), (240, 240), ombre=0., marge=2., peinte=True, visible=(18, 18, 60, 60),
         apres=(pieces.neon(cercle(48, 48, 30), 1.9, dedans=.16), pieces.halo(cercle(48, 48, 30), couches=((2.2, .75), (6.5, .42)), ep=2.2), _eteindre(48, 48, 34, 47)))
def choix(a):
    pass


# ================================================================ Signes gravés
_OR = pieces._OR


def b(d, *w):
    """Un trait de burin : son tracé, puis sa largeur, seule ou en profil."""
    return chemin(d, 18) if isinstance(d, str) else d, (w[0] if len(w) == 1 else tuple((i / (len(w) - 1), v) for i, v in enumerate(w)))


def pivoter(points, angle, cx=M, cy=M):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    q = chemin(points, 18) if isinstance(points, str) else points
    return [(cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c) for x, y in q]


def retourner(points):
    return [(64 - x, y) for x, y in (chemin(points, 18) if isinstance(points, str) else points)]


def _silhouette(t, traits, pleins, creux, vides):
    m = np.zeros((t.t[1], t.t[0]), np.float32)
    for q in pleins:
        m = np.maximum(m, t.masque(chemin(q, 18) if isinstance(q, str) else q))
    for q in vides:
        m = m * (1 - t.masque(chemin(q, 18) if isinstance(q, str) else q))
    for p, w in creux:                                        # les traits réservés passent avant les traits pleins
        m = m * (1 - t.masque(pinceau(p, w, .6)))
    for p, w in traits:
        m = np.maximum(m, t.masque(pinceau(p, w, .6)))
    return m


def _relief(t, m, large, haut):
    """Plat au milieu, bord taillé net : la marche du burin."""
    d = np.clip(t.flou(m, large) * 2 - 1, 0, 1)
    return haut * lisse(d, 0., .62)


def _ebrecher(t, m, g, combien=7):
    """Petites brèches sur le contour : l'outil a sauté, le métal a reçu des coups."""
    ys, xs = np.nonzero((m > .3) & (m < .7))
    if not len(xs):
        return m
    for k in g.integers(0, len(xs), combien):
        x, y, r = t.x[0, xs[k]], t.y[ys[k], 0], g.uniform(.45, 1.)
        m = m * lisse(((t.x - x) ** 2 + (t.y - y) ** 2) / (r * r), .45, 1.25)
    return m


def _brosse(t, g, angle=.30, grain=5.):
    """Fines traces de polissage, toutes dans le même sens."""
    u = (t.x * math.sin(angle) + t.y * math.cos(angle)) * grain + 40
    return np.interp(u, np.arange(600), g.uniform(-1, 1, 600)).astype(np.float32)


def _incruste(forme):
    """Or posé dans la laque : arêtes vives, dessus poli et rayé, patine au fond, creux sombre tout autour."""
    def f(t):
        m = forme(t)
        g = np.random.default_rng(int(m.sum() * 1e4 / m.size) + 3)
        m = _ebrecher(t, m, g)
        dedans = np.clip(t.flou(m, 1.2) * 2 - 1, 0, 1)
        h = _relief(t, m, 1.5, 2.3) + .16 * (t.bruit(7., 2) - .5) + .05 * _brosse(t, g)
        l, s = eclairage(t, h)
        l = np.clip(l * 1.22 - .17 + .17 * (1 - t.y / 32) * dedans, 0, 1)
        c = rampe(l, _OR)
        patine = lisse(t.bruit(2.6, 4) * .6 + t.bruit(9., 6) * .4, .52, .82) * dedans
        c = c * (1 - patine[..., None] * np.array((.20, .26, .36), np.float32))
        arete = np.clip(m - t.flou(m, .5), 0, 1) * np.clip(1.15 - (t.x + t.y) / 74, 0, 1)            # le bord frotté brille, du côté de la lampe
        c = c + (np.array((1., .97, .86), np.float32) - c) * np.clip(arete * 1.5, 0, .85)[..., None]
        raies = t.trait([[(x, y), (x + d * math.cos(a), y + d * math.sin(a))] for x, y, a, d in zip(g.uniform(4, 60, 22), g.uniform(4, 60, 22), g.normal(.9, .5, 22), g.uniform(4, 13, 22))], .26)
        c = c * (1 - .40 * raies)[..., None] + (np.roll(raies, (1, 1), (0, 1)) * .24)[..., None]
        c = c + (1 - c) * (np.clip(s ** 46, 0, 1) * .62)[..., None]
        t.poser(np.clip(c, 0, 1), m)
        t.dessous((2, 5, 7), np.clip(t.flou(m, 1.15) * 2.9, 0, 1) * .86)
    return f


def _glisser(m, e):
    """Le même masque, décalé de `e` pixels vers le bas et la droite (vers le haut et la gauche si `e` est négatif), sans rien ramener de l'autre bord."""
    q, a, z = np.zeros_like(m), slice(max(e, 0), m.shape[0] + min(e, 0)), slice(max(-e, 0), m.shape[0] + min(-e, 0))
    q[a, a] = m[z, z]
    return q


def _grave(forme):
    """Creusé dans l'émail : l'ombre tombe du bord haut, le bord bas prend la lumière, l'encre reste au fond."""
    def f(t):
        m = _ebrecher(t, forme(t), np.random.default_rng(5), 5)
        h = -_relief(t, m, 1.5, 2.8) + .16 * (t.bruit(2.2, 3) - .5) * m
        l, _ = eclairage(t, h)
        c = rampe(np.clip(l * 1.05 - .04, 0, 1), ((0., (1, 1, 2)), (.34, (5, 4, 6)), (.55, (15, 12, 14)), (.78, (58, 43, 37)), (1., (255, 236, 206))))
        e = max(1, int(round(1.5 * t.e)))
        portee = np.clip(t.flou(np.clip(m - _glisser(m, e), 0, 1), .8) * 1.5, 0, 1)        # le bord haut porte son ombre au fond du trait
        t.poser(c * (1 - .8 * portee)[..., None], m * (.84 + .16 * portee))
        e = max(1, int(round(.75 * t.e)))
        levre = np.clip(_glisser(m, e) - m, 0, 1)
        arete = np.clip(_glisser(m, -e) - m, 0, 1)
        t.dessous((255, 250, 232), np.clip(t.flou(levre, .28), 0, 1) * .80)
        t.dessous((10, 4, 4), np.clip(t.flou(arete, .5) * 1.3, 0, 1) * .55)
    return f


SIGNES = {}


def signe(nom, traits=(), pleins=(), creux=(), vides=(), maitre=False):
    SIGNES[nom] = maitre
    forme = lambda t: _silhouette(t, traits, pleins, creux, vides)
    for suite, f in (("", _incruste(forme)), ("_Creux", _grave(forme))):
        planche(f"Signe_{nom}{suite}", (0, 0, 64, 64), (224, 224) if maitre else (160, 160), ombre=0., marge=.5, peinte=True, apres=(f,))(lambda a: None)


signe("Coeur", pleins=["M32 57 C 14 44 7 33 7 22.5 C 7 13 14 8 21 8 C 26.5 8 30.4 11.4 32 16 C 33.6 11.4 37.5 8 43 8 C 50 8 57 13 57 22.5 C 57 33 50 44 32 57 Z"],
      creux=[b("M15 25 C 14.4 19 17.4 15.6 22 15.4", 1., 3.6, 1.)])
signe("Bouclier", pleins=["M32 5 C 40 10.6 48 12 56 12 C 57.4 33 50 50 32 60 C 14 50 6.6 33 8 12 C 16 12 24 10.6 32 5 Z"], creux=[b("M32 13 L 32 51", 2.6, 3.4, 1.4), b("M14 27 L 50 27", 2., 3.4, 2.)])
signe("Lame", pleins=["M59 5 L 56 20 L 28.6 47.4 L 16.6 35.4 L 44 8 Z"], traits=[b("M10.4 32.6 L 31.4 53.6", 3., 6.4, 3.), b("M20 44 L 9 55", 6.4)], vides=[cercle(7.6, 56.4, 0.1)], creux=[b("M50 14 L 26 38", .8, 2.8, 2.2)])
signe("Etoile", pleins=["M32 2 C 33.6 20 37 27 42 29 C 47 30.6 54 31.2 62 32 C 54 32.8 47 33.4 42 35 C 37 37 33.6 44 32 62 C 30.4 44 27 37 22 35 C 17 33.4 10 32.8 2 32 C 10 31.2 17 30.6 22 29 C 27 27 30.4 20 32 2 Z",
                        pivoter("M32 14 L 35.6 28.4 L 50 32 L 35.6 35.6 L 32 50 L 28.4 35.6 L 14 32 L 28.4 28.4 Z", 45)], vides=[cercle(32, 32, 3.1)])
signe("Sablier", pleins=["M15 11 L 49 11 C 49 25 38.6 28.6 36.4 32 C 38.6 35.4 49 39 49 53 L 15 53 C 15 39 25.4 35.4 27.6 32 C 25.4 28.6 15 25 15 11 Z"], traits=[b("M10 7.6 L 54 7.6", 6.), b("M10 56.4 L 54 56.4", 6.)],
      vides=["M20.6 14.6 L 43.4 14.6 C 42.6 18.4 40.8 20.8 38.8 22.6 L 25.2 22.6 C 23.2 20.8 21.4 18.4 20.6 14.6 Z", "M32 37 C 34 39.6 40 41.6 42 46.4 L 22 46.4 C 24 41.6 30 39.6 32 37 Z"])
signe("Souffle", traits=[b("M4 23 L 37 23 C 48 23 49 9 38.6 8.6 C 32 8.4 30.4 15 35 17", 1.6, 5.2, 5.4, 4.8, 2.), b("M4 33.6 L 49 33.6 C 62 33.6 62 50.4 50 50 C 43.4 49.8 42.4 42.8 47.6 41", 1.6, 5.2, 5.4, 4.8, 2.),
                         b("M9 44 L 28 44 C 37.6 44 37 57.4 28 57 C 23 56.8 22 51.6 25.6 50", 1.6, 5., 4.8, 2.)])
signe("Oeil", traits=[b("M3.6 32 C 13 17 23 11.4 32 11.4 C 41 11.4 51 17 60.4 32", 2., 5.6, 6., 5.6, 2.), b("M3.6 32 C 13 47 23 52.6 32 52.6 C 41 52.6 51 47 60.4 32", 2., 4., 4.4, 4., 2.)], pleins=[cercle(32, 32, 10.4)],
      vides=[cercle(28.6, 28.6, 3.1)])
signe("Goutte", pleins=["M32 3 C 38.4 17 51.6 27.4 51.6 41.6 C 51.6 52.6 43 60.4 32 60.4 C 21 60.4 12.4 52.6 12.4 41.6 C 12.4 27.4 25.6 17 32 3 Z"], creux=[b("M20 41 C 20 47.6 23.6 52 29 53.4", 1.2, 4., 1.2)])
signe("Feuille", pleins=["M9 55 C 2.4 30 18 8 58 5 C 59.6 42 38 62 14.6 53 C 20 41 29 31 41 22.6 C 27 29 15.6 40 9 55 Z"], traits=[b("M13 50 C 10.6 54 8 58 4.4 61", 3.6, 3.)],
      creux=[b("M28.6 33 C 33 33.4 37.6 33 42 31.4", 2.2, .6), b("M22 39.6 C 26 41.4 31 41.8 35.6 41", 2.2, .6), b("M33 28 C 32.6 23.6 33.6 19 36 15", 2.2, .6)])
signe("Echo", pleins=[cercle(11.6, 32, 6.6)], traits=[b([(11.6 + r * math.cos(math.radians(a)), 32 + r * math.sin(math.radians(a))) for a in range(-52, 53, 4)], 1.6, w, w, 1.6) for r, w in ((17, 5.), (30, 5.4), (43.4, 5.8))])
signe("Fuseau", pleins=["M32 10 C 44 13 49 22 49 29 C 49 36 45 41 39 43.4 L 25 43.4 C 19 41 15 36 15 29 C 15 22 20 13 32 10 Z"], traits=[b("M32 2 L 32 12", 2.2, 4.6), b("M32 42 L 32 62", 4.6, 1.8), b("M13 49.6 L 51 49.6", 4., 6.4, 4.)],
      creux=[b("M17 20 C 27 26 39 26 47 20", 2.4), b("M14 29 C 26 35.6 40 35.6 50 29", 2.4), b("M17 38 C 27 43 39 43 47 38", 2.2)])
signe("Marteau", pleins=[pivoter("M8 9 L 17 7 L 17 11 L 47 11 L 47 7 L 56 9 L 56 30 L 47 32 L 47 28 L 17 28 L 17 32 L 8 30 Z", -24)], traits=[b(pivoter("M32 27 L 32 63", -24), 7., 6.)],
      creux=[b(pivoter("M19.6 7 L 19.6 32", -24), 2.4), b(pivoter("M44.4 7 L 44.4 32", -24), 2.4)])
_ovale = lambda x, y, r0, r1, d, f: pivoter([(x + r0 * math.cos(math.radians(a)), y + r1 * math.sin(math.radians(a))) for a in range(d, f + 1, 6)], 45, x, y)
signe("Maillon", pleins=[_ovale(22, 22, 20, 12.6, 0, 360)], vides=[_ovale(22, 22, 12.6, 5.6, 0, 360)], creux=[b(_ovale(42, 42, 16.4, 9.2, 196, 246), 11.)],
      traits=[b(_ovale(42, 42, 16.4, 9.2, -148, 156), 7.)])
signe("Cercle", pleins=[cercle(32, 32, 5.6)], traits=[b(cercle(32, 32, 14.6, 60), 4.4), *(b([(32 + 26 * math.cos(math.radians(a)), 32 + 26 * math.sin(math.radians(a))) for a in range(q - 33, q + 34, 3)], 1.8, 5.6, 1.8) for q in (0, 90, 180, 270))])
signe("Cloche", pleins=["M32 8 C 45 8 47.4 19 47.6 30 C 47.8 40 51.6 44.6 57 50 L 7 50 C 12.4 44.6 16.2 40 16.4 30 C 16.6 19 19 8 32 8 Z", cercle(32, 55.6, 6.)], traits=[b("M32 3 L 32 10", 6.)], creux=[b("M16 40.6 L 48 40.6", 2.8), b("M25 17 C 23 22 22.6 28 22.6 33", 1., 3., 1.)])
signe("Faux", pleins=["M50 5.6 C 30 -1 9 9 3 33 C 15 18.6 29 15.4 45.6 19 Z"], traits=[b("M50.6 3.4 L 23 61", 5.2, 5.8), b("M35 35 L 45 39.6", 5., 4.)])
signe("Croc", pleins=["M5 9 C 13 6 24 8 28.6 14.6 C 31 24 27 44 15.6 59 C 18 42 13 27 5 9 Z", retourner("M5 9 C 13 6 24 8 28.6 14.6 C 31 24 27 44 15.6 59 C 18 42 13 27 5 9 Z")],
      creux=[b("M12 13 C 18 15 21.6 20 22 29", 1., 3., 1.), b(retourner("M12 13 C 18 15 21.6 20 22 29"), 1., 3., 1.)])
signe("Fleche", pleins=["M61 3 L 54.6 31 L 33 9.4 Z"], traits=[b("M13 51 L 46 18", 5.2), b("M21 43 L 9.6 41", 4.6, 1.8), b("M21 43 L 23 54.4", 4.6, 1.8), b("M13 51 L 3.4 49", 4.6, 1.8), b("M13 51 L 15 60.6", 4.6, 1.8)])
signe("Marque", traits=[b("M32 7 L 57 32 L 32 57 L 7 32 L 32 7", 5.4)], pleins=[cercle(32, 32, 6.6)], creux=[b("M32 0 L 32 14", 3.), b("M32 50 L 32 64", 3.), b("M0 32 L 14 32", 3.), b("M50 32 L 64 32", 3.)])

# Les quinze maîtres-points : un signe chacun, sur la classe et la branche qui le portent.
_ecailles = [b("M%g %g C %g %g %g %g %g %g" % (x - 6.6, y, x - 5.6, y + 7.6, x + 5.6, y + 7.6, x + 6.6, y), 1.6, 3., 1.6) for y, r in ((19, (18.8, 32, 45.2)), (29.4, (25.4, 38.6)), (38.6, (32,))) for x in r]
signe("blade_ward", pleins=["M32 3 C 41 9 50 11 58.6 10.6 C 60 34 52 51 32 61.6 C 12 51 4 34 5.4 10.6 C 14 11 23 9 32 3 Z"], creux=_ecailles, maitre=True)
signe("blade_edge", pleins=["M62 2 C 58 15 45 30 28 46 C 25 48.6 20.6 48.6 18 46 C 15.4 43.4 15.6 39 18 36 C 34 19 49 6 62 2 Z"], vides=["M29.6 31.6 L 32.6 34.6 L 24.6 42.6 C 22.6 44 20 41.4 21.4 39.4 Z"],
      traits=[b("M23 41 C 14 50.6 3.4 48.6 4.6 39 C 5.8 30 15.6 32.6 13.4 43 C 10.4 56.6 21.6 63 33 59 C 43 55.4 49 47 60 52.6", 1.6, 4.4, 4.6, 4.6, 4.2, 1.6)], maitre=True)
_pli = "M33 3 C 52 2.4 62.6 17 60.4 35.6 C 55.6 24.6 47 19 38.6 20.6 C 29.6 22.4 27 31 31.6 38 C 19.6 35.6 12.6 24.6 16.6 14.4 C 19.4 7.4 25.4 3.4 33 3 Z"
_ourlet = "M27 10.6 C 39 8.4 49 13 54 22.6"
signe("blade_feint", pleins=[_pli, pivoter(_pli, 180)], creux=[b(_ourlet, 1., 2.8, 1.), b(pivoter(_ourlet, 180), 1., 2.8, 1.)], maitre=True)
signe("axe_husk", pleins=["M2.6 56 L 21.6 20 L 29 30.4 L 41 7 L 61.4 56 Z"], creux=[b("M14.6 39 L 23 35.6 L 32 41 L 41.6 34.6 L 51.6 39", 2.8), b("M9 50 L 20 46.6 L 32 51 L 44 45.6 L 56 50", 2.8), b("M35.4 22.6 L 41 26 L 47 22.6", 2.6)], maitre=True)
signe("axe_rift", pleins=[cercle(32, 32, 28.4)], creux=[b("M37.6 0 L 27 21 L 39 30.6 L 25 43.6 L 33 64", 5., 4.4, 4.4, 5.), b("M39 30.6 L 64 21", 3., 4.6), b("M27 21 L 2 14.6", 2.8, 4.4), b("M25 43.6 L 0 47", 2.8, 4.4), b("M39 30.6 L 56 50", 2.4, 4.)], maitre=True)
signe("axe_slide", pleins=["M27 61.6 C 18.6 61.6 16 52 19.6 44 C 22.6 37 19 32 20 26 C 22 17 45 17.4 46.6 27 C 47.8 35 41.6 39 42.6 46.4 C 43.6 56 36 61.6 27 61.6 Z", cercle(18, 14.6, 5.2), cercle(28.2, 9.4, 5.2), cercle(39, 9.2, 5.), cercle(48.6, 13.6, 4.4)],
      creux=[b("M23.4 52 C 28 54.4 33.6 53.8 37.6 50.6", 1.2, 2.6, 1.2)],
      traits=[b("M48 50 L 55 46.6 L 62 49", 4., 3., 1.), b("M47 57.6 L 53.6 60.6", 3.6, 1.), b("M13.6 48 L 8 43.6 L 1.6 45", 4., 3., 1.), b("M14 56.6 L 6 60.4", 3.6, 1.)], maitre=True)
signe("staff_sap", pleins=[cercle(32, 17, 13.6), cercle(16.6, 27, 11.6), cercle(47.4, 27, 11.6), "M26 34 L 38 34 C 36 46 38 53 46 60.6 C 40 59 36 58 32 61.6 C 28 58 24 59 18 60.6 C 26 53 28 46 26 34 Z"],
      vides=["M%g %g C %g %g %g %g %g %g C %g %g %g %g %g %g Z" % (x, y - 5.6, x + 4.6, y + .6, x + 4, y + 5.4, x, y + 5.4, x - 4, y + 5.4, x - 4.6, y + .6, x, y - 5.6) for x, y in ((32, 14), (16, 26.6), (48, 26.6), (32, 28.6))], maitre=True)
signe("staff_veil", pleins=["M5 10 C 20 20 44 20 59 10 C 57.6 24 58.6 40 62 52.6 C 56.6 50 52.6 52 50 58 C 45.6 51.6 40.6 51.6 37.6 59.6 C 33.6 52 28 52 24.6 60 C 21.6 52.6 17 51.6 12.6 57 C 9.6 52 6 50.6 2 52.6 C 5.4 40 6.4 24 5 10 Z", cercle(6.6, 8, 5.), cercle(57.4, 8, 5.)],
      creux=[b("M17 21 C 18 32 17 42 13.6 51", 1., 3., 1.4), b("M27.6 23 C 28.4 34 27.6 44 24.8 53", 1., 3., 1.4), b("M38 23 C 37.8 34 37.6 44 37.4 53", 1., 3., 1.4), b("M48 20.6 C 47 31 48 42 50.4 51", 1., 3., 1.4)], maitre=True)
signe("staff_echo", traits=[b("M22 4 L 22 23 C 22 38.6 42 38.6 42 23 L 42 4", 6.2), b("M32 34 L 32 61", 6.2, 7.2),
      *(b([(32 + sens * r * math.cos(math.radians(a)), 19 + r * math.sin(math.radians(a))) for a in range(-o, o + 1, 4)], 1.4, 4.4, 1.4) for sens in (-1, 1) for r, o in ((20, 34), (28.4, 42)))], maitre=True)
signe("necromancer_called", pleins=["M5 19 L 15.6 6 L 37.4 6 L 48 19 L 48 59 L 5 59 Z"], vides=[cercle(26.5, 15.4, 4.)], creux=[b("M13 28.6 C 20 26.4 26 30.6 40 28", 2.4, 3.8, 2.), b("M13 38 C 22 35.6 27 40.4 40 37.6", 2.4, 3.8, 2.), b("M13 48 C 24 45.6 34 50 50 47.4", 2.4, 4.6, 5.)],
      traits=[b("M50.6 47.4 C 55 46.6 58.6 46.8 63 47.8", 4.6, 3.6, 1.2)], maitre=True)
signe("necromancer_erasure", traits=[*(b("M%g 9 C %g 24 %g 40 %g 55" % (x, x - 1.4, x + 1.4, x - .6), 2.4, 6., 5.4, 2.) for x in (13, 25.4, 37.8, 50.2)), b("M2.6 47.6 C 20 40 42 26 61.4 13.6", 2., 7., 2.)], maitre=True)
signe("necromancer_knell", pleins=["M32 20 C 42.6 20 44.6 29 44.8 37 C 45 44 48 47.6 52.4 52 L 11.6 52 C 16 47.6 19 44 19.2 37 C 19.4 29 21.4 20 32 20 Z", cercle(32, 56.8, 5.)], creux=[b("M18 45 L 46 45", 2.6)],
      traits=[b(pivoter([(32, 14.4), (32, 1.6)], a, 32, 36), 5., 1.6) for a in (-64, -32, 0, 32, 64)], maitre=True)
signe("bow_shaft", traits=[b("M3 37 C 13 23 23 18 32 18 C 41 18 51 23 61 37", 2., 5.4, 6., 5.4, 2.), b("M3 37 C 13 50 23 55 32 55 C 41 55 51 50 61 37", 2., 4., 4.4, 4., 2.), *(b(pivoter([(32, 12), (32, 2)], a, 32, 50), 4.6, 1.6) for a in (-38, -13, 13, 38))],
      pleins=["M32 22.4 L 41 38 L 32 50.6 L 23 38 Z"], creux=[b("M32 29 L 32 44", 1., 2.8, 1.)], maitre=True)
_trait = "M32 2 L 39 15.6 L 34.2 14 L 34.2 45 L 38.6 49.6 L 38.6 59.6 L 32 54 L 25.4 59.6 L 25.4 49.6 L 29.8 45 L 29.8 14 L 25 15.6 Z"
signe("bow_volley", pleins=[_trait, *(pivoter([(x, y + 3) for x, y in chemin(_trait, 18)], a, 32, 104) for a in (-17.5, 17.5))], maitre=True)
signe("bow_drift", traits=[b("M2.6 42 C 18 49.6 33 46 41.6 35.6 C 50 25 44.6 10.6 32 10.6 C 21 10.6 16.4 22 23.6 28.4 C 28.4 32.4 35.6 29.6 34.6 23.6", 1.6, 6., 6.6, 6., 5.4, 1.8), b("M6 53 C 27 60.4 48 52 56.6 33", 1.6, 5.4, 1.6), b("M52 24 C 52 15 47.6 7.6 41 4", 1.4, 4.4, 1.4)],
      pleins=[cercle(56.6, 52.6, 4.)], maitre=True)
AJOUTS = tuple(n for n, p in pieces.PIECES.items() if n.startswith(("Soie_", "Faufil_", "Medaillon_", "Perle_", "Etiquette_", "Signe_")))


# ================================================================ Contrôles
def planche_contact(dossier, sortie, colonnes=14, fond=(11, 28, 35)):
    """Toutes les pièces, à la taille de l'écran (2 pixels par point), sur la laque ; les signes aussi à 28 points."""
    ims = [(n, Image.open(Path(dossier) / f"T_UI_{n}.png").convert("RGBA")) for n in AJOUTS if (Path(dossier) / f"T_UI_{n}.png").exists()]
    larg, x, y, haut, places = 1900, 10, 10, 0, []
    for n, im in ims:
        l, h = pieces.PIECES[n]["cadre"][2:]
        k = (56, 56) if n.startswith("Signe") else (int(l * 2), int(h * 2))
        im = im.resize(k, Image.LANCZOS)
        if x + k[0] > larg:
            x, y, haut = 10, y + haut + 8, 0
        places.append((im, x, y, n))
        x, haut = x + k[0] + 8, max(haut, k[1])
    feuille = Image.new("RGBA", (larg, y + haut + 10), (*fond, 255))
    for im, x, y, n in places:
        if n.endswith("_Creux"):
            feuille.paste((206, 120, 60, 255), (x, y, x + im.width, y + im.height))
        feuille.alpha_composite(im, (x, y))
    feuille.convert("RGB").save(sortie)


def verifier(dossier):
    """Chaque image a sa taille et rien ne touche son bord ; chaque signe garde, à 28 points, assez de contraste et une silhouette à lui."""
    fautes, petits = [], {}
    for n in AJOUTS:
        f = Path(dossier) / f"T_UI_{n}.png"
        if not f.exists():
            fautes.append(n + " : absente")
            continue
        im = Image.open(f).convert("RGBA")
        if im.size != tuple(pieces.PIECES[n]["sortie"]):
            fautes.append(f"{n} : {im.size}")
        a = np.asarray(im, np.float32) / 255
        if max(a[0, :, 3].max(), a[-1, :, 3].max(), a[:, 0, 3].max(), a[:, -1, 3].max()) > .02:
            fautes.append(n + " : touche le bord")
        if n.startswith("Signe_"):
            fond = np.array((224, 120, 66) if n.endswith("_Creux") else (9, 28, 34), np.float32) / 255
            p = np.asarray(im.resize((28, 28), Image.LANCZOS), np.float32) / 255
            lum = lambda c: (np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4) * (.2126, .7152, .0722)).sum(-1)
            vu = lum(p[..., :3] * p[..., 3:] + fond * (1 - p[..., 3:]))
            m = np.asarray(Image.fromarray((_masque(n) * 255).astype(np.uint8)).resize((28, 28), Image.LANCZOS), np.float32) / 255
            clair, sombre = np.median(vu[m > .8]), float(lum(fond))
            rapport = (max(clair, sombre) + .05) / (min(clair, sombre) + .05)
            if rapport < 3:
                fautes.append(f"{n} : contraste {rapport:.1f} à 28 points")
            if not n.endswith("_Creux"):
                petits[n] = m
    noms = list(petits)
    for i, p in enumerate(noms):
        for q in noms[i + 1:]:
            x, y = petits[p], petits[q]
            if np.minimum(x, y).sum() / np.maximum(x, y).sum() > .80:
                fautes.append(f"{p} et {q} se ressemblent")
    return fautes


def _masque(nom):
    """Silhouette d'un signe, sans ses ombres."""
    retenu = {}
    p = pieces.PIECES[nom]
    t = pieces.Toile(np.zeros((224, 224, 4), np.float32), p["cadre"], (224, 224), 7, None)
    garder, globals()["_silhouette"] = _silhouette, lambda *a: retenu.setdefault("m", garder(*a))
    try:
        p["apres"][0](t)
    finally:
        globals()["_silhouette"] = garder
    return retenu["m"]


def principal():
    q = argparse.ArgumentParser(add_help=False)
    q.add_argument("--sortie", default="")
    q.add_argument("--planche", default="")
    q.add_argument("--verifier", action="store_true")
    o, _ = q.parse_known_args()
    if o.planche:
        planche_contact(o.sortie, o.planche)
    if o.verifier:
        fautes = verifier(o.sortie)
        print("\n".join(fautes) if fautes else "aucun défaut")
        sys.exit(1 if fautes else 0)
    if not o.planche:
        if "--seules" not in sys.argv:
            sys.argv += ["--seules", ",".join(AJOUTS)]
        pieces.principal()


if __name__ == "__main__":
    principal()
