"""Ce que les mains tiennent, et ce que dit le visage : la même règle pour l'aperçu et pour Unreal.

Un objet suit le creux de la main, pas le poignet : il se place d'après les doigts, la paume et le pouce.
Repère : x est, y sud, z en haut, planches à zéro, en mètres.
"""
import math

import numpy as np

from acteur import axe_angle, rampe, rz

HAUT = np.array([0, 0, 1.])
EXPRESSIONS = ("yeux", "sourcils", "sourire", "effort", "bouche", "inquiet")


def axes(z, x):
    """Trois axes en colonnes : z donné, x au plus près de la direction demandée."""
    z = np.asarray(z, float) / np.linalg.norm(z)
    y = np.cross(z, x)
    y = y / np.linalg.norm(y)
    return np.stack([np.cross(y, z), y, z], 1)


def main(acteur, r, x, cote):
    """Creux d'une main, et ses trois directions : doigts, paume, pouce. cote : « d » ou « g »."""
    q = "r" if cote == "d" else "l"
    m, creux = acteur.mains[q]
    o = x["hand_" + q] + r["hand_" + q] @ (creux - acteur.j["hand_" + q])
    return (o, *(r["hand_" + q] @ m).T)


def graine(t, fin):
    """Ouverture de la lanterne de graine, de 1 à 0 : elle se referme quand on l'a oubliée."""
    return 1 - rampe(t, fin + 22.7, fin + 24.3)


def pli(t):
    """Force du pli que quatre doigts laissent dans la manche gauche du héros."""
    return rampe(t, 52.6, 53.2) * (1 - rampe(t, 101.0, 103.4))


def placer(scene, acteur, r, x, objet, t):
    """(modèle, rotation 3 × 3, place) d'un objet tenu, d'après ce que le rôle en dit : (où, quoi, matrice éventuelle)."""
    ou, quoi, *mm = objet
    if ou == "monde":
        a = np.asarray(mm[0], float)
        return quoi, a[:, :3], a[:, 3]
    if ou == "ceinture":
        o, doigts, paume, pouce = x["pelvis"] + r["pelvis"] @ np.array([.02, .24, -.02]), None, None, None
    else:
        o, doigts, paume, pouce = main(acteur, r, x, ou)
    if quoi == "lanterne_perluise":                      # au bout de son anse, elle balance avec le pas
        return quoi, axe_angle(np.array([0, 1., 0]), float(scene.m.balance(t, .27))), o
    if quoi == "lanterne_graine":
        y = np.cross(paume, doigts)
        return quoi, np.stack([np.cross(y, paume), y, paume], 1), o + paume * .052 + doigts * .01
    if quoi == "chope":
        return quoi, axes(pouce, doigts), o + paume * .038
    if quoi == "mailloche":
        return quoi, axes(pouce, doigts), o
    if quoi == "pain":
        return quoi, axes(paume, pouce), o + paume * .028
    if quoi == "papier":
        return quoi, axes(HAUT * .8 + paume * .4, doigts), o + paume * .055 + HAUT * .01
    if quoi == "piece_main":
        return "piece", axes(HAUT * .6 + paume * .4, doigts), o + doigts * .075 + paume * .015
    raise KeyError(quoi)


def poses(scene, t):
    """Les objets que personne ne tient plus après l'arrêt : (clé, modèle, rotation, place)."""
    if t < scene.fin:
        return []
    r = scene.r
    x, y, s = *r["violon"][:2], t - scene.fin
    k = 1 - math.exp(-s / 2.6)
    q, m = r["registre"], r["marmite"]
    lacet = lambda d: axe_angle(HAUT, d)
    return [("violon", "violon", lacet(200), np.array([x + .20, y + .12, .545])), ("archet", "archet", lacet(168), np.array([x + .16, y - .10, .512])),
            ("louche", "louche", axes((.34, -.12, .93), (1., 0, 0)), m + [.06, .05, .60]),
            ("plume", "plume", lacet(40 + 25 * k) @ axes((1., .1, .02), axe_angle(np.array([1., 0, 0]), 900 * k) @ np.array([0, 1., 0])), q + [.10 + .16 * k, .02 + .05 * k, .813])]


def falots(scene):
    """Ce qui reste posé par terre du début à la fin : [(nom, modèle, axes, place)]. Le falot de chaque équipe, au bout de sa corde."""
    return [("falot_" + c["voie"], "falot_" + c["voie"], rz(c["falot"][2]), scene.cordes[c["voie"]].e + np.array([c["falot"][0], -c["falot"][1], 0.])) for c in scene.f["cordes"] if "falot" in c]


FLAMME_FALOT = np.array([0, 0, .165])


def visage(p, t, fin):
    """Les six expressions, de 0 à 1. Chacun cligne des yeux à son rythme ; personne dans les deux secondes qui suivent l'arrêt."""
    g = p.get("graine", 1.)
    cli = (t + g * 3.7) % (3.1 + 1.9 * abs(math.sin(g * 2.3)))
    return {"yeux": max(p.get("yeux", 0.), 1 - abs(cli - .09) / .09 if cli < .18 and not fin < t < fin + 2.2 else 0.), "sourcils": p.get("sourcils", 0.), "sourire": p.get("sourire", 0.),
            "effort": min(max(p.get("effort", .5) - .6, 0), 1) * .8, "bouche": p.get("bouche", 0.), "inquiet": p.get("inquiet", 0.)}


def equipes(scene, t):
    """{rôle: voie de la corde qu'il tire}. Le héros et Vadrille tirent avec leur guide jusqu'à ce que la voile soit étarquée."""
    d = {}
    for v in scene.cordes:
        noms = [c["nom"] for c in scene.f["cordes"] if c["voie"] == v] + [q for q in scene.roles if q.startswith(f"équipier {v} ")] + (["Fournaubin"] if v == "kwang" else [])
        d.update({q: v for q in noms + (["héros", "Vadrille"] if v == scene.suivi and t < 33.2 else [])})
    return d


def prises(acteur, p, r, x):
    """Où les mains d'un équipier serrent la corde."""
    f = []
    for cote in "dg":
        m = p.get("main_" + cote, "")
        if m == "corde" or (not isinstance(m, str) and m[0 if m[2] < .5 else 1] == "corde"):
            f.append(main(acteur, r, x, cote)[0])
    return f


def corde(scene, voie, mains, t):
    """Points d'une drisse, de la poulie à son bout : elle passe dans les mains qui la tiennent, même quand elle tombe."""
    co = scene.cordes[voie]
    mou = rampe(t, scene.fin + .02, scene.fin + .9)
    mains = sorted(mains, key=lambda p: -((p - co.e) @ co.a)) or [co.a_(s, mou) for s in np.arange(co.premier, .5, -1.1)]
    p = [co.p.astype(float)]
    for k, m in enumerate(mains):
        l = np.linalg.norm(m - p[-1])
        a, n = p[-1], 15 if k == 0 else 7
        u = np.linspace(0, 1, n)[1:]
        q = a + (m - a) * u[:, None] - HAUT * (((.006 * l * l if mou == 0 else 0) + mou * (.62 if k == 0 else .22) * min(l, 1.6)) * 4 * u * (1 - u))[:, None]
        q[:, 2] = np.maximum(q[:, 2], .022)
        p.extend(q)
    d = p[-1]
    for a, z, w in ((.10, .84, 0), (.24, .55, .01), (.34, .24, .03), (.50, .035, .05), (.85, .02, .13), (1.3, .02, .02), (1.7, .02, -.14), (1.5, .03, -.36), (1.05, .03, -.30), (.9, .04, -.05), (1.25, .05, .10)):
        p.append(np.array([d[0], d[1], 0]) - co.a * a + co.cote * w + HAUT * max(d[2] * z if z > .2 else z, .02))
    return np.array(p)


DRISSES = (("mat", "kwang", 31.6, 0), ("pic", "voyageur", 30.8, 1))      # la gorge et le pic : leur équipe, la hauteur de leur poulie au grand mât, leur bout de vergue


def luit(ouverte):
    """Ce qu'il sort de lumière d'une lanterne en accordéon : un trait quand elle est à plat, tout quand elle est tendue."""
    return .05 + .95 * np.clip((np.asarray(ouverte) - .13) / .87, 0, 1) ** 1.5


def fil(a, b, n, creux, ecart=0.):
    """Une corde qui pèse : n points de a à b, creux mètres de ventre au milieu, et l'écart de sa vibration."""
    u = np.linspace(0, 1, n)[:, None]
    return a + (b - a) * u + 4 * u * (1 - u) * (ecart - HAUT * creux)


def fremir(marche, t, creux):
    """Une corde tendue vibre après chaque pas d'Oréa, et plus longtemps après celui qui manque. Sa note tient à son creux : une demie racine de g sur huit fois le creux."""
    fini = marche.arret is not None and t >= marche.arret
    s = t - marche.arret if fini else marche.age(t)
    fort, dure = (.10, 1.7) if fini else (.03, .6)
    a = 2 * math.pi * .5 * math.sqrt(9.81 / (8 * creux)) * s
    return fort * math.exp(-s / dure) * np.array([-math.sin(a), 0, .5 * math.sin(1.07 * a)])


def greement(scene, pic, t):
    """Les deux drisses, du quai au grand mât puis à la vergue : (nom, points). pic : les deux bouts de la vergue. L'écoute, elle, est calculée avec la voile."""
    f = []
    for nom, voie, haut, bout in DRISSES:
        tire, dure = scene.tire[voie]
        k = max([min(rampe(t, d, d + .25), 1 - rampe(t, d + dure - .3, d + dure + .4)) for d in tire])
        creux = (.33 if t < tire[-1] + dure else .22) - .13 * k * (t < tire[-1] + dure)
        tete = scene.r["mat"] + np.array([.34, .22, haut])
        for bas, a, b, n in (("bas", scene.r["poulie_" + voie], tete, 13), ("haut", tete, pic[bout], 9)):
            long_ = np.linalg.norm(b - a) / 38
            f.append((f"drisse_{nom}_{bas}", fil(a, b, n, creux * long_ ** 2, fremir(scene.m, t, creux * long_ ** 2) * long_)))
    return f


def cargue(pic, c, n=24):
    """La boucle qui serre ce qui reste du paquet. c : centre, demi-largeur, demi-hauteur. Rend ses axes, et sa ligne fermée."""
    a = (pic[1] - pic[0]) * [1, 1, 0]
    a /= np.linalg.norm(a)
    e = np.cross(a, HAUT)
    w = np.linspace(0, 2 * math.pi, n + 1)[:, None]
    return np.stack([a, -e, HAUT], 1), c[:3] - e * np.cos(w) * c[3] + HAUT * np.sin(w) * c[4]
