"""Le jeu des cinq héros sur l'écran de choix : ce que fait chacun à sa halte, comment il vous voit, se lève et jure.

Chaque héros a un métier, et son geste d'attente est ce métier. Oréa marche derrière : toutes les huit secondes son pied se pose, et le
geste l'attend. Le Bretteur pique quand le filet retombe ; la Brise-Strate ne lève pas la tête ; la Tisse-Écho compte ; le Nécromancien
lève sa plume ; l'Archère attrape une graine.

Un geste est une fonction du temps qui rend (pose, objets) pour tools/scenes/acteur.py. Les durées viennent de design/scenes/haltes.json.
Repère du héros, en mètres : X vers la caméra, Y à sa droite, Z en haut, sol à zéro, l'origine entre ses pieds une fois choisi.
Les attentes durent vingt-quatre secondes, trois pas d'Oréa, et se bouclent sans couture : le pied tombe à 1, 9 et 17 s, comme dans la musique.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acteur import Acteur, axe_angle, cloche, doux, rampe, suite, unit  # noqa: E402
from gestes import rx, ry, rz  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
FICHE = RACINE / "design/scenes/haltes.json"
HAUT = np.array([0, 0, 1.])
TOUR, PAS, PREMIER = 24., 8., 1.
JOUEUR = np.array([5.5, 0, 1.58])            # où se tient le regard du joueur, à peu près
# La prise d'une arme dans la main qui la porte : (doigts, paume, pouce). Relevé commun du projet, voir docs/scenes/HALTES.md.
POINTE, FIL = np.array([.601, -.126, .789]), np.array([.807, .021, -.590])
PRISE = np.array([.0753, .0263, -.0044])


def v(*q):
    return np.array(q, float)


def houle(t, g, rangs=(3, 7, 11), tour=TOUR):
    """Petit balancement qui revient exactement à son départ au bout d'un tour : trois valeurs entre -1 et 1."""
    a = 2 * math.pi * t / tour
    return np.array([sum(math.sin(a * n + g * (1.7 * n + 2.3 * k)) * w for n, w in zip(rangs, (.55, .30, .15))) for k in range(3)])


def boucle(t, cles, tour=TOUR):
    """suite(), sur un tour qui se referme : la dernière clé rejoint la première."""
    t = t % tour
    c = [(a % tour, x) for a, x in cles]
    c.sort(key=lambda q: q[0])
    return suite(t, [(c[-1][0] - tour, c[-1][1]), *c, (c[0][0] + tour, c[0][1])])


def eclat(t, a, monte, tombe):
    """Un coup bref : monte vite, retombe doucement."""
    return 0. if t < a else doux((t - a) / monte) if t < a + monte else math.exp(-(t - a - monte) / tombe)


def regarde(t, cles, oeil=.08, tete=.38, tour=None):
    """L'œil saute, la tête suit. Rend (point pour l'œil, point pour la tête)."""
    if tour:
        t = t % tour
        cles = [(cles[-1][0] - tour, cles[-1][1]), *cles]
    k = max([i for i, (a, _) in enumerate(cles) if a <= t], default=0)
    but = np.asarray(cles[k][1], float)
    if k == 0:
        return but, but
    avant, d = np.asarray(cles[k - 1][1], float), t - cles[k][0]
    return avant + (but - avant) * doux(d / oeil), avant + (but - avant) * doux((d - .06) / tete)


def mele(a, b, k):
    """Mélange de deux buts de main."""
    if k <= 0 or b is None:
        return a
    if k >= 1 or a is None:
        return b
    d = {"p": a["p"] + (b["p"] - a["p"]) * k}
    for q in ("doigts", "paume", "pouce", "coude"):
        if q in a and q in b:
            d[q] = unit(unit(np.asarray(a[q], float)) * (1 - k) + unit(np.asarray(b[q], float)) * k)
    return d


class Halte:
    """Un héros chez lui. a : son corps (Acteur). Toutes les places dites « du corps » suivent sa taille."""

    def __init__(self, a: Acteur, fiche=None):
        self.a, self.e = a, a.taille / 1.75
        self.f = json.loads(FICHE.read_text("utf-8")) if fiche is None else fiche

    # -- l'horloge
    @staticmethod
    def pied(t):
        """(rang du dernier pas d'Oréa, secondes écoulées depuis)."""
        k = math.floor((t - PREMIER) / PAS)
        return k, t - PREMIER - k * PAS

    # -- le corps
    def c(self, x, y, z, cap=0., ici=(0, 0, 0)):
        """Un point du corps debout : devant, à droite, en haut."""
        return np.asarray(ici, float) + rz(cap) @ (v(x, y, z) * self.e)

    def debout(self, t, g, cap=0., ici=(0, 0, 0), ecart=.11, avance=0., secousse=.3, tour=TOUR, appui=0., souffle=6):
        """Debout et vivant : le souffle, le poids d'une jambe sur l'autre, le pas d'Oréa dans les genoux. Les pieds ne glissent pas."""
        r, (_, s) = houle(t, g, tour=tour), self.pied(t)
        choc = secousse * (cloche(s, .05, .18, .22, .80) if tour == TOUR else 0.)
        R, ici = rz(cap), np.asarray(ici, float)
        p = {"ici": ici, "cap": cap, "graine": g, "souffle": t * souffle / tour, "bassin": v(.006 * r[0], .012 * r[1] + appui, -.008 - .034 * choc - .35 * abs(appui)),
             "tour": v(1.2 * r[2], 1.0 * choc, -appui * 60), "buste": v(1.5 * r[1], 2 + .8 * r[0] + 2.2 * choc, .6 * r[2] + appui * 40), "tete": v(0, 0, 1.2 * r[2])}
        for n, k in (("d", 1), ("g", -1)):
            p["pied_" + n] = {"p": ici + R @ (v(avance * -k, k * ecart, 0) * self.e), "cap": cap + k * 11, "talon": 0.}
        return p

    def va(self, p, n, t, a, b, de, vers, haut=.07):
        """Un pied qui se lève et se repose ailleurs, entre deux instants. de, vers : (point, cap)."""
        k, u = rampe(t, a, b), min(max((t - a) / (b - a), 0), 1)
        p["pied_" + n] = {"p": np.asarray(de[0], float) + (np.asarray(vers[0], float) - np.asarray(de[0], float)) * k + HAUT * haut * math.sin(math.pi * u) ** 2, "cap": de[1] + (vers[1] - de[1]) * k, "talon": 26 * cloche(u, 0, .25, .45, .8)}

    def pend(self, cote, t=0., g=0., devant=0., ecarte=0., plie=0.):
        """Un bras au repos, un rien plié. Il n'est jamais raide."""
        s = 1 if cote == "d" else -1
        r = houle(t, g + (3 if s > 0 else 5))
        return lambda cap, ici: {"p": self.c(.07 + devant + .006 * r[0], s * (.255 + ecarte), .80 + plie, cap, ici), "doigts": rz(cap) @ v(.20 + plie, s * .04, -1), "paume": rz(cap) @ v(-.15, -s, 0), "coude": rz(cap) @ v(-.9, s * .45, -.1)}

    # -- l'arme
    def arme(self, centre, pointe, fil, coude=None):
        """La main droite d'après l'arme. centre : milieu de la prise ; pointe, fil : où vont le bout et le tranchant. Rend (but, matrice)."""
        W = repere(pointe, fil)
        H = W @ DANS_LA_MAIN.T                                  # axes de la main : -doigts, paume, pouce
        doigts, paume, pouce = -H[:, 0], H[:, 1], H[:, 2]
        rm = self.a.main("r", doigts=doigts, paume=paume)
        poignet = np.asarray(centre, float) - (doigts * PRISE[0] + paume * PRISE[1] + pouce * PRISE[2]) * self.e
        but = {"p": poignet + rm @ (self.a.mains["r"][1] - self.a.j["hand_r"]), "r": rm}
        if coude is not None:
            but["coude"] = np.asarray(coude, float)
        return but, np.column_stack([W, centre])

    def face(self, p):
        """La tête telle qu'elle sera : rend une fonction (avant, droite, haut) → point du monde, pour qu'une main trouve la bouche ou l'oreille."""
        r, x, _ = self.a.jouer({k: q for k, q in p.items() if k not in ("d", "g")})
        return lambda a, b, c: x["head"] + r["head"] @ (v(a, b, c) * self.e)


def repere(pointe, fil):
    """Axes d'une arme en colonnes : X le tranchant, Z la pointe."""
    z = unit(np.asarray(pointe, float))
    x = np.asarray(fil, float)
    x = unit(x - z * (x @ z))
    return np.stack([x, np.cross(z, x), z], 1)


def trace(t, cles):
    """Un trajet de main : il passe par chaque clé sans s'y arrêter. Une clé à trois valeurs (instant, point, 0) est un arrêt."""
    if t <= cles[0][0]:
        return np.asarray(cles[0][1], float)
    if t >= cles[-1][0]:
        return np.asarray(cles[-1][1], float)
    i = next(i for i in range(len(cles) - 1) if t < cles[i + 1][0])

    def pente(k):
        if len(cles[k]) > 2 or k in (0, len(cles) - 1):
            return 0.
        a, b, c = cles[k - 1], cles[k], cles[k + 1]
        u, w = (np.asarray(b[1], float) - a[1]) / (b[0] - a[0]), (np.asarray(c[1], float) - b[1]) / (c[0] - b[0])
        return (u * (c[0] - b[0]) + w * (b[0] - a[0])) / (c[0] - a[0])
    a, b = cles[i], cles[i + 1]
    d = b[0] - a[0]
    u = (t - a[0]) / d
    return np.asarray(a[1], float) * (2 * u ** 3 - 3 * u * u + 1) + pente(i) * d * (u ** 3 - 2 * u * u + u) + np.asarray(b[1], float) * (3 * u * u - 2 * u ** 3) + pente(i + 1) * d * (u ** 3 - u * u)


def tourne(t, cles):
    """Une direction qui passe de clé en clé en tournant, sans jamais raccourcir."""
    return unit(trace(t, [(c[0], unit(np.asarray(c[1], float)), *c[2:]) for c in cles]))


DANS_LA_MAIN = repere(POINTE * [-1, 1, 1], FIL * [-1, 1, 1])


# ---------------------------------------------------------------------------------------------- le Bretteur des Plis
class Bretteur(Halte):
    """Il recoud un filet. Il regarde le pli, il attend que le filet retombe, il pique une seule fois."""
    nom, garde, arme_ = "blade", "garde_epee", "epee"
    CAP, ICI = -50., v(-.12, .04, 0)
    PLANTEE = v(-.06, .47, 0)                              # l'épée attend, piquée dans le sable, à portée de main

    def __init__(self, a, fiche=None):
        super().__init__(a, fiche)
        R = rz(self.CAP)
        self.d, self.w = R[:, 0], R[:, 1]                  # vers le filet ; vers sa droite, donc vers le joueur
        self.S = self.ICI + (self.d * .47 - self.w * .09) * self.e + HAUT * 1.25 * self.e
        self.pommeau = self.PLANTEE + HAUT * 1.075

    @staticmethod
    def gonfle(s):
        """Le filet, après le pied : il se gonfle à 0,2 s, retombe à 1,3 s, et dépasse un peu."""
        return cloche(s, .2, .70, 1.0, 1.50) - .16 * cloche(s, 1.38, 1.62, 1.7, 2.3)

    def point(self, t):
        """La maille qu'il recoud, là où le filet l'emmène."""
        _, s = self.pied(t)
        b = self.gonfle(s)
        return self.S + self.d * .075 * b + HAUT * .018 * b

    def epee(self):
        return np.column_stack([repere(v(.05, .03, -1), v(0, 1, 0)), self.PLANTEE + HAUT * .945])

    def _coudre(self, t, p, S):
        """La main droite au fil des huit secondes : viser, piquer, tirer le fil loin, serrer deux fois, revenir."""
        k, s = self.pied(t)
        d, w = self.d, self.w
        A, B, C = S - d * .085 + w * .02 + HAUT * .015, S + d * .03 + w * .005, self.S - d * .26 + w * .47 + HAUT * (.17 + .05 * ((k % 3) == 1))
        main = trace(s, [(0, A, 0), (1.32, A - d * .018, 0), (1.44, B, 0), (1.72, B + w * .035 - HAUT * .01), (2.05, S - d * .07 + w * .12 + HAUT * .04), (3.20, C, 0), (3.38, C + w * .035, 0), (3.52, C + w * .01, 0), (3.72, C + w * .045, 0),
                         (4.30, C - w * .03, 0), (5.5, S - d * .15 + w * .13 + HAUT * .05), (6.5, A, 0), (8, A, 0)])
        tremble = cloche(s, 6.4, 6.9, 7.9, 8.) + cloche(s, 0, .02, 1.2, 1.32)
        main = main + (w * math.sin(t * 9.4) + HAUT * math.sin(t * 7.1 + 1)) * .0016 * tremble
        tire = rampe(s, 1.8, 3.0) * (1 - rampe(s, 4.4, 5.9))
        vise = unit(d * .86 - w * .30 + HAUT * .12)
        fil = unit(S - C)
        p["d"] = {"p": main, "doigts": unit(vise * (1 - tire) + unit(fil * .55 + HAUT * .55 + w * .35) * tire), "paume": unit((-HAUT * .65 - w * .6) * (1 - tire) + (-HAUT * .5 - d * .1 - w * .7) * tire), "coude": unit(w * .8 - HAUT * .55 - d * .25)}
        p["main_d"] = "plume"
        return s, k, tire, main

    def _tenir(self, p, S, mou=0.):
        """La main gauche pince la lisière, sous la maille."""
        d, w = self.d, self.w
        p["g"] = {"p": S + w * .03 - HAUT * .135 - d * .012, "doigts": unit(d * .62 + HAUT * .62 + w * .30), "paume": unit(w * .75 + d * .35 - HAUT * .25), "coude": unit(-w * .75 - HAUT * .75 - d * .15)}
        p["main_g"] = "pince"

    def _aiguille(self, p, t, S, lisse=False):
        """La navette et son fil. Rend les objets : le fil va du chas à la maille, et se tend quand on tire."""
        r, x, _ = self.a.jouer(p)
        m, creux = self.a.mains["r"]
        R = r["hand_r"] @ m
        o = x["hand_r"] + r["hand_r"] @ (creux - self.a.j["hand_r"]) + (R[:, 0] * .062 + R[:, 1] * .022 + R[:, 2] * .012) * self.e
        z = unit(R[:, 0] * .92 + R[:, 1] * .25)
        chas = o - z * .05
        l = np.linalg.norm(chas - S)
        creuse = .05 + .30 * (1 - min(l / .52, 1)) ** 1.5
        u = np.linspace(0, 1, 14)[:, None]
        fil = S + (chas - S) * u - HAUT * creuse * 4 * u * (1 - u)
        return {"aiguille": ("monde", "navette", np.column_stack([repere(z, R[:, 1]), o])), "fil": ("ligne", .0014, fil), "arme": ("monde", "epee", self.epee())}

    def attente(self, t):
        S = self.point(t)
        p = self.debout(t, 2.1, self.CAP, self.ICI, .10, .03, .55)
        s, k, tire, main = self._coudre(t, p, S)
        k %= 3
        self._tenir(p, S)
        d, w = self.d, self.w
        p["buste"] = p["buste"] + v(13 * tire - 3, 7 + 4 * cloche(s, 6.2, 7.0, 8.2, 8.3) + 4 * cloche(s, -.2, 0, 1.3, 2.0) - 5 * tire, 3 * tire)
        p["bassin"] = p["bassin"] + v(0, .012 * tire, 0)
        f = self.face(p)
        if k == 1:                                          # le dos du poignet passe sur le front
            q = cloche(s, 4.35, 4.95, 5.35, 5.95)
            front = f(.118, .02, .135)
            p["d"] = mele(p["d"], {"p": front + w * .05 + HAUT * .02, "doigts": unit(-w * .75 + HAUT * .35 - d * .25), "paume": unit(d * .6 - HAUT * .7), "coude": unit(w * .9 - HAUT * .1)}, q)
            p["tete"] = p["tete"] + v(0, -6 * q, -7 * q)
        if k == 2:                                          # le nœud se serre à deux mains, d'un coup sec
            q = cloche(s, 4.2, 4.75, 5.55, 6.15)
            e = .05 + .075 * cloche(s, 5.0, 5.14, 5.2, 5.5)
            p["d"] = mele(p["d"], {"p": S + w * (.05 + e) + HAUT * .03 - d * .05, "doigts": unit(d * .5 - w * .7 + HAUT * .3), "paume": unit(-HAUT * .8 - d * .3), "coude": unit(w * .9 - HAUT * .4)}, q)
            p["g"] = mele(p["g"], {"p": S - w * (.02 + e) - HAUT * .03 - d * .045, "doigts": unit(d * .5 + w * .7 + HAUT * .3), "paume": unit(-HAUT * .8 - d * .3), "coude": unit(-w * .9 - HAUT * .4)}, q)
            p["effort"] = .5 + .5 * cloche(s, 4.95, 5.1, 5.25, 5.6)
        loin = self.S - d * .05 + w * .42 + HAUT * .15
        p["oeil"], p["regard"] = regarde(s, [(-9, S), (1.9, main), (3.0, loin), (3.9, S), *([(4.5, self.S + v(-9, -3, 3.2)), (5.7, S)] if k == 1 else [])])
        p["sourcils"] = .25 * cloche(s, 6.3, 7, 8.2, 8.3) + .25 * cloche(s, -.1, 0, 1.3, 1.6)
        p["yeux"] = .18 * cloche(s, .1, .8, 1.3, 1.6)
        p["bouche"] = .06
        p["sourire"] = .22 * cloche(s, 1.5, 1.9, 3.2, 4.4)
        return p, self._aiguille(p, t, S)

    def _appuye(self, t, cap=-8., ici=(-.04, 0, 0), secousse=.3):
        """Au repos, face au joueur, la main sur le pommeau de l'épée piquée."""
        p = self.debout(t, 2.1, cap, ici, .13, .05, secousse, appui=.022)
        p["d"] = {"p": self.pommeau + HAUT * .012, "doigts": v(.72, -.62, -.30), "paume": v(.05, .05, -1), "coude": v(-.55, .8, -.35)}
        p["main_d"] = "verre"
        g = self.pend("g", t, 2.1, .02, .03, .03)
        p["g"] = g(cap, np.asarray(ici, float))
        p["main_g"] = "repos"
        p["buste"] = p["buste"] + v(5, -2, 2)
        p["oeil"] = p["regard"] = JOUEUR
        return p

    def pose(self, t):
        """Une fois choisi : il attend, et l'épée tire un peu vers la mer. La main la retient à chaque pas."""
        p = self._appuye(t)
        k, s = self.pied(t)
        tire = cloche(s, .25, .7, 1.1, 2.4)
        p["d"]["p"] = p["d"]["p"] + v(-.012, -.006, 0) * tire
        p["main_d"] = ("verre", "anse", tire * .8)
        mer = v(-7, -4.5, 1.2)
        cles = [(0, JOUEUR), (9.5, self.pommeau), (11.2, mer), (13.4, JOUEUR), (17.5, self.pommeau), (18.6, JOUEUR)]
        p["oeil"], p["regard"] = regarde(t, cles, tour=TOUR)
        p["sourire"] = .18 * cloche(t % TOUR, 13.6, 14.4, 16.5, 17.5) + .12
        W = self.epee()
        W[:, 3] += v(-.006, -.003, 0) * tire
        return p, {"arme": ("monde", "epee", W)}

    def regard(self, t):
        """Il coupe le fil avec les dents, pique l'aiguille au revers, et alors seulement vous regarde."""
        S, d, w = self.S, self.d, self.w
        k = rampe(t, .85, 1.55)
        cap = self.CAP + (-8 - self.CAP) * k
        ici = self.ICI + (v(-.04, 0, 0) - self.ICI) * k
        p = self.debout(t, 2.1, cap, ici, .13, .05, .3, appui=.022 * k)
        pr = self.debout(t, 2.1, self.CAP, self.ICI, .10, .03, .3)
        ap = self._appuye(t)
        for n, a, b in (("g", .80, 1.15), ("d", 1.15, 1.55)):
            self.va(p, n, t, a, b, (pr["pied_" + n]["p"], pr["pied_" + n]["cap"]), (ap["pied_" + n]["p"], ap["pied_" + n]["cap"]), .05)
        p["buste"] = p["buste"] + v(-3 + 8 * k, 7 - 9 * k, 2 * k) + v(0, 9, 0) * cloche(t, .05, .38, .58, .95)
        cou = cloche(t, .05, .34, .62, .9)
        p["tete"] = p["tete"] + v(-7 * cloche(t, .44, .50, .54, .8), 0, 9 * cou - 7 * cloche(t, .47, .53, .6, .85))
        camera = JOUEUR
        p["oeil"], p["regard"] = regarde(t, [(-9, S), (.12, S - d * .25), (.66, camera)], .07, .5)
        f = self.face(p)
        bouche = f(.125, .012, .02)
        prise_d = {"p": bouche + w * .075 + d * .03 + HAUT * .0, "doigts": unit(-w * .7 + d * .1 + HAUT * .55), "paume": unit(-d * .8 - HAUT * .3), "coude": unit(w * .75 - HAUT * .6)}
        prise_g = {"p": bouche - w * .09 + d * .06 - HAUT * .07, "doigts": unit(w * .5 - d * .3 + HAUT * .7), "paume": unit(-d * .7 + w * .5), "coude": unit(-w * .7 - HAUT * .75)}
        sc = math.sin(0)
        A = {"p": S - d * .085 + w * .02, "doigts": unit(d * .86 - w * .30 + HAUT * .12), "paume": unit(-HAUT * .65 - w * .6), "coude": unit(w * .8 - HAUT * .55 - d * .25)}
        sec = w * .07 * cloche(t, .47, .54, .62, .9) + HAUT * sc
        q = dict(p)
        self._tenir(q, S)
        revers = self.c(.145, -.085, 1.335, cap, ici)
        pique = {"p": revers + rz(cap) @ v(.055, .03, .0), "doigts": rz(cap) @ v(-.35, -.85, .25), "paume": rz(cap) @ v(-.8, .1, -.45), "coude": rz(cap) @ v(-.1, .95, -.35)}
        a = mele(A, {**prise_d, "p": prise_d["p"] + sec}, rampe(t, 0, .40))
        a = mele(a, pique, rampe(t, .66, 1.02))
        p["d"] = mele(a, ap["d"], rampe(t, 1.28, 1.85))
        p["main_d"] = ("plume", "verre", rampe(t, 1.28, 1.7))
        g = mele(q["g"], prise_g, rampe(t, 0, .36))
        p["g"] = mele(g, ap["g"], rampe(t, .62, 1.35))
        p["main_g"] = ("pince", "repos", rampe(t, .6, 1.0))
        p["bouche"] = .55 * cloche(t, .25, .40, .47, .54)
        p["effort"] = .5 + .5 * cloche(t, .42, .5, .55, .7)
        p["sourire"] = .42 * rampe(t, .95, 1.5)
        p["sourcils"] = .30 * cloche(t, .66, .85, 1.3, 1.9)
        o = self._aiguille(p, t, S) if t < 1.06 else {"arme": ("monde", "epee", self.epee())}
        if t >= .53:
            o.pop("fil", None)
        return p, o

    def choisi(self, t):
        """La main glisse sur la poignée, l'épée sort du sable, fait un tour complet à côté de lui et vient se cacher derrière la hanche."""
        k = rampe(t, .30, .95)
        p = self._appuye(t, secousse=0)
        fl = cloche(t, 0, .18, .30, .62)
        bas = rampe(t, .85, 1.25)
        p["bassin"] = p["bassin"] + v(.02 * fl, .03 * fl, -.065 * fl - .10 * bas)
        p["buste"] = p["buste"] + v(10 * fl - 26 * cloche(t, .30, .55, .70, 1.05) + 12 * bas, 9 * fl + 8 * bas, 7 * fl)
        for n, a, b, ou in (("g", .52, .86, (v(.34, -.12, 0) * self.e, -4)), ("d", .78, 1.10, (v(-.30, .20, 0) * self.e, 50))):
            q = p["pied_" + n]
            self.va(p, n, t, a, b, (q["p"], q["cap"]), ou, .07)
        e = self.e
        centre = trace(t, [(0, self.epee()[:, 3], 0), (.26, self.epee()[:, 3] + v(.0, 0, -.01), 0), (.46, v(.08, .44, 1.30)), (.66, v(.22, .46, 1.38)), (.88, v(.10, .45, 1.26)), (1.12, v(-.045, .318, 1.057) * e, 0), (1.6, v(-.045, .318, 1.057) * e, 0)])
        pointe = tourne(t, [(0, v(.05, .03, -1), 0), (.30, v(.05, .03, -1), 0), (.50, v(.75, .10, -.60)), (.62, v(.85, .05, .55)), (.74, v(.10, .10, 1.)), (.88, v(-.85, .25, .45)), (1.12, v(-.807, .429, -.407), 0), (1.6, v(-.807, .429, -.407), 0)])
        cote = unit(trace(t, [(0, v(0, 1, 0), 0), (.45, v(.3, 1, .2)), (.62, v(-.5, 0, .9)), (.74, v(-1, 0, .1)), (.88, v(-.45, 0, -.85)), (1.12, v(.3, .2, -.9), 0)]))
        but, W = self.arme(centre, pointe, cote, v(-.5, .8, -.4))
        ap = p["d"]
        g = rampe(t, 0, .20)
        if g < 1:
            but = {"p": ap["p"] + (but["p"] - ap["p"]) * g, "doigts": unit(unit(ap["doigts"]) * (1 - g) + v(.45, -.75, -.45) * g), "paume": unit(ap["paume"] * (1 - g) + v(-.2, -.6, -.6) * g), "coude": v(-.55, .8, -.35)}
        p["d"], p["main_d"] = but, ("verre", "poing", g)
        # le pan gauche du manteau s'enroule sur l'avant-bras : la main part en arrière, passe devant, s'arrête ouverte
        pend = p["g"]
        R = rz(0)
        gauche = trace(t, [(0, pend["p"], 0), (.35, self.c(-.12, -.34, .92)), (.62, self.c(.26, -.42, 1.22)), (.85, self.c(.47, -.02, 1.30)), (1.15, self.c(.384, -.096, 1.247), 0), (1.6, self.c(.384, -.096, 1.247), 0)])
        q = rampe(t, .30, .80)
        p["g"] = {"p": gauche, "doigts": unit(unit(pend["doigts"]) * (1 - q) + v(.55, .35, .75) * q), "paume": unit(unit(pend["paume"]) * (1 - q) + v(.8, .1, -.45) * q), "coude": unit(v(-.5, -.85, -.35))}
        p["main_g"] = ("repos", "ouverte", q)
        p["oeil"] = p["regard"] = JOUEUR
        p["effort"] = .5 + .5 * cloche(t, .28, .45, .8, 1.1)
        p["sourcils"] = .5 * rampe(t, .2, .5)
        p["sourire"] = .30 * rampe(t, 1.1, 1.5)
        if g < 1:
            W = self.epee()
        return p, {"arme": ("monde", "epee", W)}

    def histoire(self, t):
        """Il montre la couture, point par point. Puis il ouvre la main : la lame tourne toute seule vers la mer."""
        p = self._appuye(t, secousse=0)
        leve = rampe(t, .25, .95)
        pose = rampe(t, 5.35, 5.95)
        k = leve * (1 - pose)
        p["bassin"] = p["bassin"] + v(0, -.02 * k, 0)
        e = self.e
        bal = .30                                              # la lame tient en équilibre à trente centimètres de la prise
        az = -66 - 62 * rampe(t, 3.45, 4.15) - 62 * .22 * math.exp(-max(t - 4.15, 0) * 1.6) * math.sin(max(t - 4.15, 0) * 7.5) * (t > 4.15)
        dirl = rz(az) @ v(1, 0, 0) + HAUT * .05
        appui = self.c(.37, -.10, 1.17)
        centre0 = appui - unit(dirl) * bal
        plat = np.cross(unit(dirl), HAUT)                      # le plat de la lame regarde le ciel et le joueur
        fil = unit(plat + HAUT * .55 * (1 - rampe(t, 3.0, 3.4)))
        W0 = self.epee()
        centre = W0[:, 3] + (centre0 - W0[:, 3]) * k + HAUT * .05 * math.sin(math.pi * k)
        pointe = unit(unit(W0[:, 2]) * (1 - k) + unit(dirl) * k + v(.35, 0, .0) * math.sin(math.pi * k))
        but, W = self.arme(centre, pointe, unit(W0[:, 0] * (1 - k) + fil * k), v(-.35, .9, -.45))
        ap = p["d"]
        g = rampe(t, 0, .22) * (1 - rampe(t, 5.75, 6.0))
        libre = cloche(t, 3.12, 3.45, 4.75, 5.15)            # la main droite lâche
        if libre > 0:
            but = {"p": but["p"] + (self.c(.34, .24, 1.05) - but["p"]) * libre, "doigts": unit(v(.6, -.5, .25)), "paume": unit(v(.1, -.6, .75)), "coude": v(-.35, .9, -.45)} if libre > .5 else {**but, "p": but["p"] + (self.c(.34, .24, 1.05) - but["p"]) * libre}
        if g < 1:
            but = {"p": ap["p"] + (but["p"] - ap["p"]) * g, **({"r": but["r"]} if g > .5 and "r" in but else {"doigts": ap["doigts"], "paume": ap["paume"]}), "coude": v(-.45, .85, -.4)}
        p["d"], p["main_d"] = but, ("poing", "ouverte", libre) if g >= 1 else ("verre", "poing", g)
        # la main gauche suit les points de laiton, puis s'arrête où la lame s'équilibre
        le_long = suite(t, [(0, .52), (1.05, .52), (2.55, .80), (2.95, bal), (9, bal)])
        sous = W[:, 3] + unit(pointe) * le_long - HAUT * .012
        porte = {"p": sous - HAUT * .004, "doigts": unit(v(.55, .75, .12)), "paume": HAUT + v(.05, .05, 0), "coude": v(-.35, -.9, -.45)}
        p["g"] = mele(p["g"], porte, rampe(t, .45, 1.0) * (1 - rampe(t, 5.3, 5.8)))
        p["main_g"] = ("repos", "plate", rampe(t, .5, .95) * (1 - rampe(t, 5.3, 5.8)))
        bout = W[:, 3] + unit(pointe) * 1.0
        p["oeil"], p["regard"] = regarde(t, [(-9, JOUEUR), (.30, W[:, 3] + unit(pointe) * .5), (.9, sous), (2.9, sous), (3.55, bout), (4.35, v(-6, -6, 1.5)), (5.0, JOUEUR)], .08, .42)
        p["buste"] = p["buste"] + v(-9 * k - 10 * cloche(t, 3.9, 4.5, 4.9, 5.4), 7 * k, 0)
        p["sourire"] = .25 * cloche(t, 1.0, 1.5, 2.4, 3.1) + .15 * rampe(t, 5.0, 5.5)
        p["inquiet"] = .45 * cloche(t, 3.7, 4.2, 4.8, 5.3)
        p["sourcils"] = .4 * cloche(t, 3.5, 3.9, 4.5, 5.1)
        if t < .22 or t > 5.95:
            W = W0
        return p, {"arme": ("monde", "epee", W)}

    def nommer(self, t):
        """Il essaie le nom tout bas, le trouve bon, et hoche la tête."""
        p = self._appuye(t, secousse=0)
        bas = self.c(.9, -.55, 1.15)
        p["oeil"], p["regard"] = regarde(t, [(-9, JOUEUR), (.05, bas), (.72, JOUEUR)], .07, .4)
        p["tete"] = p["tete"] + v(0, 7 * cloche(t, 1.34, 1.52, 1.56, 1.86), 4 * cloche(t, .1, .5, .8, 1.3))
        p["bouche"] = .42 * (cloche(t, .78, .86, .90, 1.0) + cloche(t, 1.0, 1.08, 1.13, 1.24))
        p["sourire"] = .48 * rampe(t, 1.30, 1.75) + .1
        p["sourcils"] = .25 * cloche(t, .68, .85, 1.2, 1.6)
        return p, {"arme": ("monde", "epee", self.epee())}

    def serment(self, t):
        """La lame droite devant le visage ; deux doigts montent le long des points ; puis il se tourne vers Oréa qui marche."""
        p = self._appuye(t, secousse=0)
        k = rampe(t, .15, .70)
        fin = rampe(t, 1.75, 2.15)
        tourne_ = rampe(t, 2.0, 3.05)
        cap = -8 - 152 * tourne_
        ici = v(-.04, 0, 0)
        e, R = self.e, rz(cap)
        if tourne_ > 0:
            d = p["pied_d"], p["pied_g"]
            q = self.debout(t, 2.1, -160, ici, .13, .05, 0)
            p2 = self.debout(t, 2.1, cap, ici, .13, .05, 0, appui=.022 * (1 - tourne_))
            for z in ("ici", "cap", "bassin", "tour"):
                p[z] = p2[z]
            p["pied_g"], p["pied_d"] = d[1], d[0]
            self.va(p, "g", t, 2.02, 2.42, (d[1]["p"], d[1]["cap"]), (q["pied_g"]["p"], -150), .05)
            self.va(p, "d", t, 2.45, 2.92, (d[0]["p"], d[0]["cap"]), (q["pied_d"]["p"], -150), .05)
        W0 = self.epee()
        salut = self.c(.31, .03, 1.20, cap, ici)
        bas = self.c(.10, .36, .84, cap, ici)
        centre = trace(t, [(0, W0[:, 3], 0), (.15, W0[:, 3], 0), (.42, v(.22, .38, 1.16)), (.72, salut, 0), (1.72, salut, 0), (2.15, bas, 0), (3.2, bas, 0)])
        haut = v(-.02, .0, 1.)
        pointe = tourne(t, [(0, W0[:, 2], 0), (.15, W0[:, 2], 0), (.34, v(.95, -.15, -.35)), (.50, v(.80, -.10, .65)), (.74, haut, 0), (1.72, haut, 0), (1.95, R @ v(.9, -.1, .45)), (2.25, R @ v(.45, .25, -.85), 0), (3.2, R @ v(.45, .25, -.85), 0)])
        cote = unit(trace(t, [(0, v(0, 1, 0), 0), (.45, v(.2, 1, 0)), (.74, v(.15, 1, 0), 0), (1.72, v(.15, 1, 0), 0), (2.2, R @ v(.8, 0, .5), 0)]))
        but, W = self.arme(centre, pointe, cote, R @ v(-.35, .85, -.5))
        ap = p["d"]
        g = rampe(t, 0, .16)
        if g < 1:
            but = {"p": ap["p"] + (but["p"] - ap["p"]) * g, "doigts": ap["doigts"], "paume": ap["paume"], "coude": ap["coude"]}
            W = W0
        p["d"], p["main_d"] = but, ("verre", "poing", g)
        monte = suite(t, [(0, .16), (.85, .16), (1.55, .52), (3.2, .52)])
        doigt = W[:, 3] + unit(pointe) * monte + R @ v(.02, -.045, 0)
        p["g"] = mele(self.pend("g", t, 2.1, .02, .03, .03)(cap, ici), {"p": doigt + R @ v(-.01, -.03, -.07), "doigts": R @ v(.10, .30, .95), "paume": R @ v(-.35, .9, 0), "coude": R @ v(-.2, -.9, -.45)}, cloche(t, .35, .85, 1.55, 2.1))
        p["main_g"] = ("repos", "pointe", cloche(t, .4, .8, 1.6, 2.0))
        orea = v(-26, -2.6, 8.)
        p["oeil"], p["regard"] = regarde(t, [(-9, JOUEUR), (.85, doigt), (1.60, JOUEUR), (2.02, orea)], .08, .45)
        p["tete"] = p["tete"] + v(0, 9 * cloche(t, 1.6, 1.78, 1.9, 2.15), 0)
        p["yeux"] = cloche(t, .55, .68, .80, .95)
        p["sourcils"] = .45 * cloche(t, .6, .9, 1.7, 2.2)
        return p, {"arme": ("monde", "epee", W)}
