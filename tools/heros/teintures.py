"""Les matières des cinq héros : laine, matelassé, cuirs, toile, laiton, vert-de-gris, corde, nacre."""
from __future__ import annotations

import numpy as np
from personnages.bruits import lisse
from personnages.matieres import Couche, melange, salit


def _cuir(c, fonce, clair, use, rug=.62, patine=.35):
    """Cuir ciré : plus clair où ça frotte, sombre et gras dans les plis, fils de lin aux coutures."""
    ample = .5 + .8 * c.bruit(3.2, 4, 1)
    fin = .5 + .7 * c.bruit(.55, 3, 2)
    k = Couche(c, melange(fonce, clair, .30 * ample + .45 * fin), rug + .10 * (fin - .5), 0.0)
    k.pose(patine * lisse(c.bosse, -.1, .6) * (.4 + .6 * ample), use, rug - .10)
    k.pose(.55 * np.clip(c.vif, 0, 1) * (.5 + .5 * fin), use, rug - .06)
    k.pose(.55 * np.clip(np.maximum(c["plis"], .8 * c["creux"]), 0, 1), np.asarray(fonce) * .5, rug + .12)
    grain = lisse(c.rides(.11, 2, 5), .25, .75)
    k.multiplie(1 - .16 * grain)
    k.pose(.92 * c["couture"], (.34, .26, .16), .85)
    return salit(k, .55, (.012, .008, .005))


def cuir_brun(c, rivets=None):
    k = _cuir(c, (.030, .0125, .0065), (.098, .042, .019), (.190, .092, .043))
    # bout et talon plus frottés, poussière au ras du sol
    k.pose(.30 * c["bout"] * lisse(c.bruit(1.1, 4, 7), -.1, .5), (.17, .085, .042), .58)
    sol = lisse(c["z"] + 1.2 * c.bruit(1.6, 4, 9), 5.5, 1.2) * (c["z"] > -5)
    return k.pose(.42 * sol, (.150, .118, .082), .95)


def cuir_revers(c, rivets=None):
    return _cuir(c, (.036, .0155, .008), (.112, .050, .023), (.215, .108, .052), .66, .45)


def cuir_semelle(c, rivets=None):
    k = _cuir(c, (.022, .0125, .008), (.060, .034, .020), (.120, .074, .044), .80, .25)
    k.pose(.35 * lisse(c["z"] + .5 * c.bruit(1.2, 3, 9), 1.6, .2), (.150, .118, .082), .97)
    return k


def cuir_bouilli(c, rivets=None):
    """Cuir durci à la cire : presque noir dans les creux, lustré sur les bosses."""
    k = _cuir(c, (.034, .017, .009), (.120, .062, .030), (.240, .135, .070), .46, .55)
    return k


__all__ = ["cuir_brun", "cuir_revers", "cuir_semelle", "cuir_bouilli"]


def laiton(c, rivets=None):
    """Laiton porté : jaune vif sur les arêtes, brun dans les creux."""
    a = .5 + .8 * c.bruit(1.1, 4, 1)
    k = Couche(c, melange((.40, .235, .070), (.60, .40, .145), a), .34 + .12 * a, 1.0)
    k.pose(.75 * np.clip(np.maximum(c["creux"], c.creux), 0, 1), (.060, .034, .014), .70, .35)
    k.pose(.55 * np.clip(c.vif, 0, 1), (.78, .56, .24), .24, 1.0)
    return salit(k, .5, (.030, .019, .010))


def vert_de_gris(c, rivets=None):
    """Bronze verdi : la patine tient dans les creux, le métal reparaît sur les reliefs touchés."""
    a = .5 + .8 * c.bruit(.9, 4, 1)
    k = Couche(c, melange((.045, .150, .098), (.120, .310, .215), a), .78, .05)
    k.pose(.5 * lisse(c.rides(.5, 3, 2), .2, .8), (.190, .400, .300), .88, 0)
    k.pose(.85 * np.clip(c["creux"] + c.creux, 0, 1), (.016, .052, .036), .92, 0)
    k.pose(.70 * np.clip(c["dos"] * lisse(a, .25, .8) + .5 * c.vif, 0, 1), (.330, .200, .075), .36, 1.0)
    return k


def bois_tourne(c, rivets=None):
    v = c["veine"]
    k = Couche(c, melange((.190, .098, .044), (.370, .225, .115), v * .7 + .3 * (.5 + .8 * c.bruit(1.6, 3, 1))), .58, 0.0)
    k.pose(.45 * np.clip(c.vif, 0, 1), (.46, .30, .165), .46)
    return salit(k, .8, (.040, .021, .010))


def fil_suture(c, rivets=None):
    k = Couche(c, melange((.50, .42, .30), (.74, .66, .51), .35 + .4 * c["ton"] + .25 * c["fil"]), .88, 0.0)
    k.pose(.55 * lisse(c["fil"], .55, .05), (.25, .19, .12), .95)
    return k


__all__ += ["laiton", "vert_de_gris", "bois_tourne", "fil_suture"]


def _trame(c, u, v, pas, force):
    """Armure toile : fils croisés, à `pas` centimètres."""
    x, y = u / pas, v / pas
    i, j = np.floor(x), np.floor(y)
    dessus = np.mod(i + j, 2)
    fx, fy = np.sqrt(np.maximum(1 - (2 * (x - i) - 1) ** 2, 0)), np.sqrt(np.maximum(1 - (2 * (y - j) - 1) ** 2, 0))
    f = np.where(dessus > .5, fx, fy)
    ton = np.modf(np.abs(np.sin(np.where(dessus > .5, i * 12.9, j * 78.2)) * 43758.5))[0]
    return 1 + force * ((f - .7) + .5 * (ton - .5))


def toile_ecrue(c, rivets=None):
    """Toile de voile pliée : écrue, crasse aux bords et dans les plis."""
    a = .5 + .8 * c.bruit(2.4, 4, 1)
    k = Couche(c, melange((.235, .190, .130), (.400, .335, .240), a), .92, 0.0)
    if "trame_u" in c.m:
        k.multiplie(_trame(c, c["trame_u"], c["trame_v"], .11, .35))
    k.pose(.45 * c["plis"], (.110, .082, .052), .95)
    k.pose(.50 * c["bord"] * (.4 + .6 * a), (.120, .090, .058), .96)
    return salit(k, .7, (.040, .028, .018))


_bouilli_nu = cuir_bouilli


def cuir_bouilli(c, rivets=None):  # noqa: F811
    """Cuir durci à la cire, et ses clous de laiton."""
    k = _bouilli_nu(c, rivets)
    t = c["clou"]
    k.pose(t, (.50, .31, .105), .36, 1.0)
    return k.pose(t * np.clip(c.creux, 0, 1), (.07, .04, .018), .7, .3)


__all__ += ["toile_ecrue"]


def toile_sombre(c, rivets=None):
    """Toile des bandelettes : la même encre que la tunique, plus délavée, blanchie sur les plis."""
    a = .5 + .8 * c.bruit(2.6, 4, 2)
    k = Couche(c, melange((.020, .030, .034), (.050, .066, .070), a), .90, 0.0)
    if "trame_u" in c.m:
        k.multiplie(_trame(c, c["trame_u"], c["trame_v"], .12, .40))
    k.pose(.45 * c["plis"], (.012, .017, .019), .95)
    k.pose(.40 * c["bord"] * (.3 + .7 * a) + .30 * np.clip(c.vif, 0, 1), (.120, .135, .130), .93)
    return salit(k, .5, (.040, .030, .020))


__all__ += ["toile_sombre"]


def corde_lin(c, rivets=None):
    """Corde de lin cirée : claire sur les torons, brune au fond des sillons, usée au passage des œillets."""
    a = c.bruit(1.8, 3, 1)
    k = Couche(c, melange((.235, .180, .115), (.520, .430, .300), .50 + .5 * a + .30 * (c["fil"] - .5)), .86, 0.0)
    k.pose(.70 * lisse(c["toron"], .55, .10) * (c["toron"] != 0), (.090, .060, .034), .95)
    k.pose(.8 * lisse(c["entre"], .55, .95), (.050, .034, .020), .95)
    return salit(k, .55, (.050, .036, .022))


def nacre(c, rivets=None):
    """Cordon de nacre : soie tressée d'éclats de coquille, blanc chaud, rose et vert d'eau selon le fil."""
    a = .5 + .7 * c.bruit(2.2, 3, 3)
    b = np.clip(.5 + 1.1 * c.bruit(.9, 2, 4), 0, 1)
    teinte = melange((.700, .640, .550), (.800, .760, .690), np.clip(a, 0, 1))
    teinte = teinte * (1 - .30 * b[:, None]) + .30 * b[:, None] * melange((.780, .610, .590), (.580, .720, .660), np.clip(.5 + 1.4 * c.bruit(.55, 2, 5), 0, 1))
    k = Couche(c, teinte, .42, 0.0)
    eclat = lisse(c["hasard"], .62, .80) * lisse(c["fil"], .30, .75)
    k.pose(.85 * eclat, (.86, .82, .76), .16)
    k.pose(.62 * lisse(c["toron"], .50, .08) * (c["toron"] != 0), (.300, .240, .180), .80)
    return salit(k, .18, (.120, .095, .070))


__all__ += ["corde_lin", "nacre"]
