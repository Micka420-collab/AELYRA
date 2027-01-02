"""Ceux qui regardent : une famille, des amis qui trinquent, des voisins venus en couple.

On ne se tient pas à distance égale quand on fait la fête. Chacun appartient à un groupe de deux à quatre et sait où est
l'épaule de son voisin : la main posée dessus suit le corps, même quand le sol s'arrête. Entre les groupes, du vide.
À 80 secondes, les amis tombent les uns dans les bras des autres : c'est à cela que l'on voit que le quai n'avance plus.

Même repère que arrivee.py : mètres, x est, y sud, z en haut ; cap 0 est, 90 sud, 180 ouest.
"""
import math

import numpy as np

from acteur import bras_bas, cloche, doux, fondre, rampe, rz, unit
from gestes import rx, ry

HAUT = np.array([0, 0, 1.])

# nom : (x, y, cap, vient d'Oréa, geste, réglages). Les corps suivent le numéro, comme avant : voir place().
#   tourne (quand, cap) : il se retourne vers ses amis ; epaule (qui, son côté, ma main) ; pas : ce que l'arrêt lui fait parcourir, en mètres
GROUPES = {
    "la famille, contre la rambarde": {
        "foule 10": (-136.95, 14.95, 180, True, "porte", {"pas": .26}),
        "foule 9": (-136.60, 14.45, 184, True, "soutient", {"qui": "foule 10", "pas": .25})},
    "les quatre amis": {
        "foule 6": (-134.21, 14.13, 182, True, "rattrape", {"qui": "foule 8", "tourne": (49.2, -34), "pas": .07}),
        "foule 16": (-134.65, 13.86, 190, False, "verre", {"tourne": (50.1, -6), "pas": .30}),
        "foule 8": (-133.38, 13.72, 158, True, "tombe", {"qui": "foule 6", "pas": .60, "houle": 1.}),
        "foule 7": (-133.68, 13.17, 166, False, "epaule", {"epaule": ("foule 8", 1, "g"), "verre": True, "pas": .34, "houle": 1.})},
    "trois voisins, côté rue": {
        "foule 1": (-138.05, -1.50, 198, True, "bravo", {}),
        "foule 2": (-137.95, -2.13, 190, True, "epaule", {"epaule": ("foule 1", 1, "g")}),
        "foule 3": (-137.52, -2.66, 202, False, "verre", {"murmure": ("foule 2", 1.)})},
    "un couple, côté rue": {
        "foule 4": (-134.95, -2.52, 196, True, "epaule", {"epaule": ("foule 5", 1, "g")}),
        "foule 5": (-134.90, -1.94, 200, True, "bras", {"penche": ("foule 4", 9.)})},
    "derrière les musiciens": {
        "foule 11": (-126.35, 6.10, 178, True, "verre", {}),
        "foule 12": (-126.20, 6.72, 184, False, "epaule", {"epaule": ("foule 11", -1, "d")}),
        "foule 13": (-125.72, 7.22, 188, True, "montre", {"murmure": ("foule 12", -1.)})},
    "deux, à l'écart": {
        "foule 14": (-125.35, 9.55, 178, True, "bras", {}),
        "foule 15": (-124.95, 10.08, 184, True, "verre", {})},
}


def place(quai):
    """Chaque spectateur, dans l'ordre de son numéro : (nom, corps, réglages)."""
    tous = {n: q for g in GROUPES.values() for n, q in g.items()}
    for i in range(len(tous)):
        n = f"foule {i + 1}"
        x, y, cap, oreen, geste, plus = tous[n]
        yield n, f"foule {(7 * i + 2) % 12}", {"lieu": np.array([x, y, float(quai.sol(y))]), "cap": cap, "oreen": oreen, "geste": geste, **plus}


# ---- le corps, avant les bras
def debout(sc, t, g, q):
    """Où est la personne, comment elle se tient, et où sont ses pieds."""
    cap, demi = q["cap"], None
    if "tourne" in q:
        t0, a = q["tourne"]
        d = (a - cap + 180) % 360 - 180
        u = (t - t0) / 1.9
        if u > 0:
            demi = (u, cap, d) if u < 1 else None
            cap = cap + d * doux(u)
    p = sc.vie(t, g, q["lieu"], cap, q["oreen"])
    sc.compte(p, t, g, 4 if q["oreen"] else 7)
    r = rz(cap)
    sc.trebuche(p, t, g, mains=False, pas=q.get("pas"))
    f = sc.fin
    if q.get("houle") and t < f + .5:          # bras dessus, bras dessous, ils se balancent ensemble
        k = q["houle"] * rampe(t, 9, 11) * (1 - rampe(t, f - 1.6, f - .4)) * math.sin(math.pi * t + .3)
        p["bassin"] = p["bassin"] + np.array([0, .035 * k, 0])
        p["buste"] = p["buste"] + np.array([0, 0, 3.4 * k])
    # la danse du quai : le pied, puis deux fois les mains, sur les temps de la musique
    if math.sin(g * 11.3) > -.45 and t < f and not demi and q["geste"] not in ("porte", "soutient"):
        a, b, _ = sc.part.coup("pieds", t)
        k = cloche(-b, -.40, -.17, -.09, 0.)
        if k > 0:
            p["_pas"][0] = p["_pas"][0] + HAUT * .17 * k + r @ np.array([.05, 0, 0]) * k
            p["bassin"] = p["bassin"] + np.array([0, -.03, .0]) * k
        elif a < .25:
            p["bassin"] = p["bassin"] + np.array([0, 0, -.022]) * (1 - a / .25)
    elif q["geste"] == "porte" and t < f:       # il fléchit avec le Titan : la petite rit
        a, b, _ = sc.part.coup("pieds", t)
        p["bassin"] = p["bassin"] + np.array([0, 0, -.030]) * (math.exp(-a / .16) + cloche(-b, -.30, -.10, -.04, 0.))
    if "penche" in q:
        qui, k = q["penche"]
        c = 1 if (r[:, 1] @ (sc.roles[qui][1].place - q["lieu"])) > 0 else -1
        p["tete"] = np.array([0, 0, c * k * rampe(t, 12, 16) * (1 - rampe(t, f, f + .4))])
        p["buste"] = p["buste"] + np.array([0, 0, c * k * .25])
    if "murmure" in q:                          # un mot à l'oreille, de temps en temps
        k = max(cloche(t, d + g % 3, d + .7 + g % 3, d + 2.6 + g % 3, d + 3.4 + g % 3) for d in (10., 28., 43., 62.))
        if t < f:
            p["buste"] = p["buste"] + np.array([-q["murmure"][1] * 18 * k, 5 * k, -q["murmure"][1] * 7 * k])
            p["_murmure"] = k
    if demi:                                    # quatre petits pas : les hanches mènent, les pieds suivent
        u, c0, d = demi
        for nom, s, pas_ in (("pied_d", 1, ((.02, .30), (.50, .78))), ("pied_g", -1, ((.26, .54), (.74, 1.)))):
            k = [doux((u - a) / (b - a)) for a, b in pas_]
            c = c0 + d * (k[0] + k[1]) / 2
            leve = sum(math.sin(math.pi * x) for x in k)
            p[nom] = {"p": p["_sol"] + rz(c) @ np.array([.045, s * .125, 0]) + HAUT * .055 * leve, "cap": c + s * 9}
    else:
        sc.pieds(p, .02 + .03 * abs(math.sin(g)), .05 * math.sin(g * 2.2) if "tourne" not in q else 0.)
    return p


def epaule(p, cote, e=.96):
    """Le dessus d'une épaule (1 la droite, -1 la gauche) et le repère du torse, lus dans la pose, sans calculer le corps entier."""
    c = rz(p["cap"])
    b, h = np.asarray(p["buste"], float), np.asarray(p["tour"], float)
    demi, haut = (rz(v[0]) @ ry(v[1]) @ rx(v[2]) for v in ((b + h) / 2, b))
    o = p["ici"] + c @ (np.asarray(p["bassin"], float) * e) + HAUT * .965 * e
    return o + c @ demi @ np.array([0, 0, .27 * e]) + c @ haut @ np.array([.0, cote * .165 * e, .205 * e]), c @ haut


def voisin(sc, nom, t):
    """Le corps d'un autre, sans ses bras : deux amis peuvent se tenir l'un l'autre sans se courir après."""
    return sc.roles[nom][1].debout(t)


# ---- les bras
def spectateur(sc, t, g, q):
    """Quelqu'un de la foule : il lève les yeux, frappe du pied avec le Titan, applaudit, compte les coups, tient les siens."""
    p = debout(sc, t, g, q)
    geste, cap, f = q["geste"], p["cap"], sc.fin
    r, u, libres, objets = rz(cap), p["ici"], "dg", {}
    bas = lambda nom: p.get(nom) or bras_bas(u, r, 1 if nom == "d" else -1)
    montre = cloche(t, 25.5 + g % 2, 26.3 + g % 2, 29 + g % 2, 30 + g % 2) if geste == "montre" else 0
    if montre > 0:
        v = unit(sc.voile(t, .4) - (u + HAUT * 1.45))
        p["d"] = fondre(bas("d"), {"p": epaule(p, 1)[0] + v * .56, "doigts": v, "paume": np.cross(v, r @ np.array([0, 1, .6])) * -1}, montre)
        p["main_d"] = ("repos", "pointe", montre)
    occupe = {"verre": "dg", "porte": "dg", "soutient": "g", "epaule": "dg" if q.get("verre") else q.get("epaule", (0, 0, ""))[2], "bras": "dg"}.get(geste, "")
    if not occupe and t < f + 3:
        bat = sc.part.actif("mains", min(t, f)) * (1 - rampe(t, f + .9, f + 2.8))
        o = 1 - sc.part.frappe("mains", min(t, f) + .012 * math.sin(g * 17), .15, .19)
        for nom, s in (("d", 1), ("g", -1)) if bat > 0 else ():
            p[nom] = fondre(bas(nom), {"p": u + r @ np.array([.34, s * (.016 + .13 * o), 1.20 + .05 * math.sin(g * 5) + .03 * s]), "doigts": r @ np.array([.75, -s * .15, .75]), "paume": r @ np.array([0, -s, .1]), "coude": r @ np.array([-.3, s * .8, -.7])}, bat)
            p["main_" + nom] = ("repos", "plate", bat)
    if geste == "verre" or q.get("verre"):
        bois = cloche(t, 41 + g % 4, 42 + g % 4, 43 + g % 4, 44 + g % 4)
        trinque = max(cloche(t, 33.2 + g % 1, 33.9 + g % 1, 35 + g % 1, 36 + g % 1), cloche(t, 77.9, 78.4, 79.4, f + .2))      # au douzième coup, tous les verres se lèvent
        secoue = cloche(t, f + .05, f + .22, f + .34, f + .9)
        but = np.array([.30, .20, 1.06]) + np.array([-.08, -.10, .36]) * bois + np.array([.12, .06, .42]) * trinque + np.array([.10, .10, .02]) * secoue
        p["d"] = {"p": u + r @ but, "pouce": r @ unit(np.array([-.45 * bois + .55 * secoue, .35 * secoue, 1.])), "paume": r @ np.array([0, -1, 0]), "coude": r @ np.array([-.5, .6, -.8])}
        p["main_d"] = "verre"
        objets["chope"] = ("d", "chope")
        libres = "g"
    if geste == "epaule":                       # la main sur l'épaule de l'autre ; le sol s'arrête, elle la perd, puis s'y raccroche
        qui, cote, nom = q["epaule"]
        lui = voisin(sc, qui, t)
        e, R = epaule(lui, cote)
        s = 1 if nom == "d" else -1
        mienne, _ = epaule(p, s)
        v = unit(e - mienne)
        k = rampe(t, 8.5 + g % 1, 9.6 + g % 1) * (1 - .9 * cloche(t, f + .08, f + .26, f + .40, f + .85)) * (1 - rampe(t, 101, 104))
        p[nom] = fondre(bas(nom), {"p": e + R @ np.array([-.03, -cote * .02, .035]), "doigts": v * [1, 1, .2] - HAUT * .18 + R[:, 0] * .35, "paume": -HAUT + v * .12, "coude": r @ np.array([-.45, s * .35, -.85])}, k)
        p["main_" + nom] = ("repos", "paume", k)
        libres = "".join(c for c in libres if c != nom)
    elif geste == "bras":                       # les bras croisés, à cause du froid ; il les ouvre pour applaudir la voile
        k = (1 - sc.part.actif("mains", min(t, f)) * .0) * (1 - cloche(t, 38.5, 39.3, 42, 43)) * (1 - rampe(t, f + .05, f + .25))
        for nom, s, z in (("d", 1, 1.17), ("g", -1, 1.11)):
            p[nom] = fondre(bas(nom), {"p": u + r @ np.array([.215 + .02 * s, -s * .125, z]), "doigts": r @ np.array([.12, -s, .16]), "paume": r @ np.array([-1, 0, .1]), "coude": r @ np.array([-.1, s, -.55])}, k)
            p["main_" + nom] = ("ouverte", "repos", k)
    elif geste == "porte":                      # la petite sur les épaules : il lui tient les chevilles et ne les lâche pas
        for nom, s in (("d", 1), ("g", -1)):
            p[nom] = {"p": cheville(p, s) + r @ np.array([.030, s * .012, .055]), "doigts": r @ np.array([.25, -s * .95, .15]), "paume": r @ np.array([-1., -s * .15, 0]), "coude": r @ np.array([-.1, s * .7, -.8])}
            p["main_" + nom] = "anse"
        libres = ""
        p["tete"] = np.array([0, 5., 0])
    elif geste == "soutient":                   # une main dans le dos de la petite ; quand le sol s'arrête, les deux
        lui = voisin(sc, q["qui"], t)
        dos, R = nuque(lui)
        k = rampe(t, 11, 12.4) * (1 - cloche(t, 38.6, 39.3, 42, 43))
        p["g"] = fondre(bas("g"), {"p": dos + R @ np.array([-.135, .03, .13]), "doigts": R @ np.array([.25, -.5, .85]), "paume": R @ np.array([1, 0, 0]), "coude": r @ np.array([-.6, -.3, -.7])}, k)
        p["main_g"] = ("repos", "paume", k)
        k = rampe(t, f + .16, f + .46) * (1 - rampe(t, 99, 102))
        p["buste"] = p["buste"] + np.array([-34, 4, 0]) * k        # il se tourne vers elle : la main droite passe devant
        p["d"] = fondre(bas("d"), {"p": dos + R @ np.array([.02, .135, .17]), "doigts": R @ np.array([.55, -.3, .75]), "paume": R @ np.array([.1, -1, 0]), "coude": r @ np.array([-.2, .8, -.6])}, k)
        p["main_d"] = ("ouverte", "paume", k)
        libres = ""
    elif geste in ("tombe", "rattrape"):        # il lui tombe dessus ; l'autre le rattrape sous les bras ; ils restent ainsi tout le silence
        lui = voisin(sc, q["qui"], t)
        k = rampe(t, f + .10, f + (.44 if geste == "tombe" else .40)) * (1 - rampe(t, 96.5, 99.5))
        if t < f:                               # avant : à chaque coup compté, un poing en l'air ; au douzième, les deux bras
            for nom, s in (("d", 1), ("g", -1)):
                c = max((cloche(t - x, -.10, .12, .34, .74) for i, x in enumerate(sc.coups[:11]) if i >= 4 and (s < 0) == (geste == "tombe")), default=0.)
                c = max(c, cloche(t, 77.9, 78.3 + .05 * s, 79.5, f + .2))
                if c > 0:
                    p[nom] = fondre(bas(nom), {"p": u + r @ np.array([.16, s * .30, 1.93]), "doigts": r @ np.array([.1, 0, 1]), "paume": r @ np.array([.4, -s, 0]), "coude": r @ np.array([.3, s * .8, -.5])}, c)
                    p["main_" + nom] = ("repos", "poing", c)
        for nom, s in (("d", 1), ("g", -1)):    # face à face : ma droite est à sa gauche
            e, R = epaule(lui, -s)
            if geste == "tombe":
                but = {"p": e + R @ np.array([.02, -s * .02, .04]), "doigts": r @ np.array([.85, -s * .1, .25]), "paume": r @ np.array([.25, 0, -1]), "coude": r @ np.array([-.2, s * .8, -.6])}
            else:
                but = {"p": e + R @ np.array([.0, -s * .085, -.20]), "doigts": r @ np.array([.95, -s * .2, .25]), "paume": r @ np.array([.1, -s, 0]), "coude": r @ np.array([-.4, s * .5, -.8])}
            p[nom] = fondre(bas(nom), but, k)
            p["main_" + nom] = ("ouverte", "anse", k) if t >= f else p.get("main_" + nom, "repos")
        libres = ""
    sc.bras_ouverts(p, t, g, 1., libres)
    regarder(sc, p, t, g, q, r)
    return p, objets


def regarder(sc, p, t, g, q, r):
    u = p["ici"]
    face = q["lieu"] + HAUT * 1.55
    cote = r @ np.array([2., 1.4 * math.sin(g * 3), 0])
    qui = q.get("qui") or q.get("epaule", q.get("murmure", q.get("penche", (None,))))[0]
    if qui:                                     # on regarde les siens plus souvent que les autres
        cote = (sc.roles[qui][1].place - q["lieu"]) * [1, 1, 0]
    cles = [(-9, face + r @ np.array([4., 0, 0])), (2 + 2 * (g % 1), face + cote), (6.2 + g % 1, sc.voile(8)), (10 + g % 1, sc.voile(13, .5)), (14 + g % 1, face + cote), (16.6 + g % 1, sc.voile(21, .5)), (22 + g % 1, face + cote * -1 + r @ np.array([3., 0, 0])), (24.6 + g % 1, sc.voile(29)), (32.1, sc.voile(33)),
            (40 + 3 * (g % 1), face + cote), (45 + 2 * (g % 1), sc.voile(48, .3)), (56 + .5 * (g % 1), sc.r["cloche_refuge"] + [0, 0, .4]), (58.4 + g % 2, face + cote), (61 + g % 3, sc.voile(60, .6)), (68 + g % 3, face + cote), (72.5 + g % 2, sc.voile(60, .4)), (78 + g % 1.5, sc.voile(60, .2))]
    if "tourne" in q:                           # il s'est retourné : la voile est dans son dos, il regarde ses amis
        cles = [c for c in cles if c[0] < q["tourne"][0]] + [(q["tourne"][0] - .2, face + cote), (56.1, sc.r["cloche_refuge"] + [0, 0, .4]), (58.2 + g % 1, face + cote), (66 + g % 2, face + r @ np.array([3, 1.5, .3])), (70.5 + g % 1, face + cote)]
    apres = sc.apres(t, g, u + HAUT * 1.5)
    if qui and q["geste"] in ("tombe", "rattrape", "soutient"):
        lui = sc.roles[qui][1].place + HAUT * (1.9 if q["geste"] == "soutient" else 1.55)
        apres = [(sc.fin + .22, lui), (sc.fin + 2.4, apres[0][1]), (sc.fin + 4.4, lui)] + apres[3:]
    sc.voir(p, t, cles + apres)
    if p.get("_murmure", 0) > 0 and qui:
        p["bouche"] = max(p.get("bouche", 0.), p["_murmure"] * (.10 + .20 * abs(math.sin(t * 7.1 + .5 * math.sin(t * 3)))))


# ---- la petite, sur les épaules
def nuque(p):
    (a, R), (b, _) = epaule(p, 1), epaule(p, -1)
    return (a + b) / 2, R


def cheville(p, s):
    """Où pendent les pieds de la petite, contre la poitrine de celui qui la porte."""
    o, R = nuque(p)
    c = rz(p["cap"])
    return o + R @ np.array([.165, s * .105, -.30]) + c @ np.array([.0, 0, -.02])


def perchee(sc, t, g, qui):
    """Elle voit mieux que tout le monde. Au douzième coup elle lève les bras ; au treizième elle s'accroche à ses cheveux."""
    lui = voisin(sc, qui, t)
    f = sc.fin
    o, R = nuque(lui)
    cap = lui["cap"]
    r = rz(cap)
    e = .58
    p = sc.vie(t, g, o * [1, 1, 0], cap, True, 1.2)
    sc.compte(p, t, g, 2)
    p["_taille"] = e
    p["bassin"] = np.array([0., 0, 0])
    s = t - f - .12
    penche = 20 * cloche(s, 0, .26, .36, 1.3) if s > 0 else 0.
    va = math.cos(math.radians(cap)) * -1
    p["ici"] = o * [1, 1, 0] + R[:, 0] * -.055
    p["_sol"] = p["ici"].copy()
    p["siege"] = o[2] - .01
    p["tour"] = np.array([0, lui["buste"][1] * .6, lui["buste"][2] * .8])
    p["buste"] = p["buste"] * .6 + np.array([0, lui["buste"][1] * .5 + va * penche, lui["buste"][2] * .6])
    for nom, c in (("pied_d", 1), ("pied_g", -1)):
        bat = .03 * max(0, math.sin(math.pi * 1.5 * t + c)) * (t < f) * (t < 30)
        p[nom] = {"p": cheville(lui, c) + r @ np.array([bat, 0, -.045]), "cap": cap + c * 12, "talon": 0}
    leve = max(cloche(t, 9.2, 9.8, 12.8, 13.6), cloche(t, 32.6, 33.3, 37.5, 38.4), cloche(t, 77.9, 78.25, f + .05, f + .30))
    montre = cloche(t, 24.6, 25.3, 28.4, 29.2)
    tete = o + R @ np.array([.085, 0, .235])
    for nom, c in (("d", 1), ("g", -1)):
        pose = {"p": tete + R @ np.array([.045, c * .065, .045]), "doigts": R @ np.array([.55, -c * .75, .1]), "paume": R @ np.array([-.45, -c * .35, -.8]), "coude": r @ np.array([-.2, c * .9, -.3])}
        bravo = {"p": o + HAUT * (.86 + .03 * math.sin(t * 6.3 + c)) + r @ np.array([.04, c * (.17 + .04 * math.sin(t * 6.3)), 0]), "doigts": HAUT + r @ np.array([.1, c * .25, 0]), "paume": r @ np.array([1, -c * .3, 0]), "coude": r @ np.array([.1, c, -.4])}
        k, forme = leve, "ouverte"
        if c == 1 and montre > 0:
            v = unit(sc.voile(t, .4) - (o + HAUT * .42))
            bravo, k, forme = {"p": o + HAUT * .40 + r @ np.array([0, .10, 0]) + v * .30, "doigts": v, "paume": np.cross(v, r @ np.array([0, 1, .3])) * -1}, montre, "pointe"
        p[nom] = fondre(pose, bravo, k)
        p["main_" + nom] = ("paume", forme, k)
    p["sourire"] = max(p["sourire"], .8 * max(leve, montre) * (t < f))
    face = o + HAUT * .62
    bas = o + R @ np.array([.3, 0, .1])
    cles = [(-9, sc.voile(8)), (5 + g % 1, bas), (7.4, sc.voile(12, .3)), (20, face + r @ np.array([2, -1.4, -.5])), (23.8, sc.voile(28, .3)), (41, face + r @ np.array([2, 1.5, -.4])), (46, sc.voile(48, .3)), (56.3, sc.r["cloche_refuge"] + [0, 0, .5]), (59, sc.voile(60, .4)), (67, face + r @ np.array([2, 1.5, -.6])), (70.5, sc.voile(60, .3))]
    sc.voir(p, t, cles + [(f + .16, bas)] + sc.apres(t, g, face)[1:])
    return p, {}
