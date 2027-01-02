"""L'arrivée à Oréa : qui est là, où, et ce que chacun fait à chaque instant.

Une fonction par rôle : l'heure entre, la pose et les objets tenus sortent. Rien n'est retenu d'une image à l'autre : on peut
donc regarder n'importe quel instant, et cuire le même jeu pour l'essai hors d'Unreal et pour les corps du jeu.
Le texte de référence est celui du fil de l'histoire. Règle qui passe avant les autres : à 80 secondes, sept personnes cessent
d'être là, et rien ne le souligne. Personne ne s'en aperçoit.

Repère des fonctions : mètres, X est, Y sud, Z en haut, planches à zéro. Cap : 0 est, 90 sud, 180 ouest, -90 nord.
"""
from bisect import bisect_right
import json
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pas  # noqa: E402
from acteur import axe_angle, bras_bas, cloche, doux, fondre, lacet, rampe, regards, remous, rz, suite, unit  # noqa: E402
import foule  # noqa: E402
from lieu import Lieu  # noqa: E402
from titan import Titan  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
FICHE = RACINE / "design/scenes/arrivee_voile.json"
MUSIQUE = RACINE / "design/scenes/arrivee_musique.json"
HAUT = np.array([0, 0, 1.])
OUEST = np.array([-1., 0, 0])
TEMPS_PAR_PAS = 24          # trois temps par seconde, un pas toutes les huit secondes


def U(v, sol):
    """Du repère de la fiche (x est, y nord) à celui des gestes (x est, y sud, zéro sur les planches)."""
    return np.array([v[0], -v[1], (v[2] if len(v) > 2 else sol) - sol], float)


class Corde:
    """Une drisse : elle sort d'une poulie au ras des planches et passe dans les mains de la file."""
    HAUTEUR = 1.0

    def __init__(self, poulie, bout, premier):
        """premier : à combien de mètres du bout se tient la main la plus proche de la poulie."""
        self.p, self.e = poulie, bout * [1, 1, 0]
        self.a = unit((poulie - bout) * [1, 1, 0])
        self.long = float(np.linalg.norm((poulie - bout)[:2]))
        self.premier = min(premier, self.long - 1.9)         # la corde a toujours deux mètres pour descendre à sa poulie
        self.cap = lacet(self.a)
        self.cote = np.array([-self.a[1], self.a[0], 0])      # à droite de qui regarde la poulie

    def a_(self, s, mou=0.):
        """Point de la corde à s mètres du bout. mou : de 0, tendue, à 1, lâchée."""
        k = np.clip((s - self.premier) / (self.long - self.premier), 0, 1)
        z = self.HAUTEUR * (1 - k) + self.p[2] * k - mou * (.16 + .5 * math.sin(math.pi * k) * self.HAUTEUR * (1 - k))
        return self.e + self.a * s + HAUT * max(z, .03)


class Partition:
    """Les instants où les mains touchent l'instrument : ils viennent de la musique elle-même, pas d'un rythme supposé."""

    def __init__(self, f):
        self.f = f
        self.allers, x, sens = [], .15, 1
        for t, d, _, neuf in f["violon"]:              # une note détachée change le sens de l'archet, une note liée le prolonge
            if neuf or not self.allers:
                if self.allers and t - self.allers[-1][1] > .3:
                    x, sens = (.15, 1) if x > .5 else (.85, -1)          # un silence : il reprend l'archet au talon ou à la pointe
                self.allers.append([t, t + d, x, x])
            a = self.allers[-1]
            a[1] = t + d
            a[3] = x = min(max(a[2] + sens * min(.14 + .62 * (a[1] - a[0]), .8), .05), .95)
            suivante = next((q for q in f["violon"] if q[0] > t + 1e-6), None)
            if suivante and suivante[3]:
                sens = -1 if x > a[2] else 1
        self.debuts = [a[0] for a in self.allers]

    def archet(self, t):
        """Place du point de contact (0 au talon, 1 à la pointe), et hauteur au-dessus de la corde (0 : posé)."""
        i = bisect_right(self.debuts, t) - 1
        if i < 0:
            return .15, 1 - rampe(t, self.debuts[0] - .5, self.debuts[0] - .03)
        a, b, x, y = self.allers[i]
        if t <= b or i + 1 == len(self.allers):
            return x + (y - x) * min((t - a) / max(b - a, 1e-3), 1.), 0.
        c, _, z, _ = self.allers[i + 1]
        return y + (z - y) * doux((t - b) / (c - b)), doux((t - b) / .2) * doux((c - t) / .2) * (c - b > .3)

    def note(self, piste, t):
        """Le numéro de la note qui sonne, et depuis quand ; rien dans un silence."""
        q = self.f[piste]
        i = bisect_right([n[0] for n in q], t) - 1
        return (q[i][2], t - q[i][0]) if i >= 0 and t < q[i][0] + q[i][1] + .05 else (None, 0.)

    def coup(self, piste, t):
        """(secondes depuis le dernier coup, secondes avant le prochain, rang du dernier)."""
        q = self.f[piste]
        if q and isinstance(q[0], list):
            q = [n[0] for n in q]
        i = bisect_right(q, t) - 1
        return (t - q[i] if i >= 0 else 99., q[i + 1] - t if i + 1 < len(q) else 99., i)

    def frappe(self, piste, t, avant=.16, retour=.24):
        """1 quand la main touche, 0 quand elle est loin."""
        a, b, _ = self.coup(piste, t)
        return max(1 - doux(a / retour), 1 - doux(b / avant))

    def actif(self, piste, t):
        a, b, _ = self.coup(piste, t)
        return 1 - rampe(min(a, b), .40, .85)


class Scene:
    def __init__(self, fiche=None, suivi="kwang"):
        self.f = fiche or json.loads(FICHE.read_text("utf-8"))
        self.fin = self.f["arret"]
        self.m = pas.Marche(self.fin)
        self.titan = Titan(self.f, self.m)
        self.part = Partition(json.loads(MUSIQUE.read_text("utf-8")))
        self.mer = self.f["mer"] - self.f["sol"]      # la mer, comptée depuis les planches
        self.r = {k: U(v, self.f["sol"]) for k, v in self.f["reperes"].items()}
        self.suivi = suivi
        self.lieu = Lieu()
        self.cordes = {c["voie"]: Corde(self.r["poulie_" + c["voie"]], self.r["bout_" + c["voie"]], 9.3 if c["voie"] == suivi else 7.6) for c in self.f["cordes"]}
        self.tire = {c["voie"]: (c["tire"], c["dure"]) for c in self.f["cordes"]}
        c = self.f["voile"]["coins"]
        self.coins = {k: [(q[0], U(q[1:], self.f["sol"])) for q in v] for k, v in c.items()}
        self.coups = [self.f["coups"]["premier"] + self.f["coups"]["ecart"] * i for i in range(self.f["coups"]["nombre"])] + [self.fin]
        self.ecrans = [(self.r[e["repere"]] * [1, 1, 0] + np.array(e["place"]) * [1, -1, 1], e["cap"], e["taille"]) for e in self.f["disparus"].get("ecrans", ())]      # ce qui cache une place au moment où elle se vide
        self.roles = distribution(self)

    # -- ce que tout le monde partage
    def voile(self, t, k=.5):
        """Un point de la voile que l'on regarde : il monte avec elle."""
        g, p = suite(t, self.coins["gorge"]), suite(t, self.coins["pic"])
        m = (g + p) / 2
        b = suite(t, [(0, 1.), (24, 3.), (33, 9.), (48, 9.), (80, 9.), (82, 7.)])
        return m - HAUT * b * k + np.array([0, 0, 1.0]) * (t < 8)

    def vie(self, t, g, ici, cap, oreen=True, calme=1.):
        """Le fond du jeu : respirer, passer d'une jambe à l'autre, avaler le pas."""
        fige = 1 - .85 * rampe(t, self.fin + 1.0, self.fin + 2.2) * (1 - .45 * rampe(t, 91, 97))
        n = remous(t, g) * calme * fige
        k = self.m.genoux(t, 0. if oreen else .65) * (1 if oreen else .8)
        ici = np.asarray(ici, float)
        return {"ici": ici.copy(), "cap": cap, "bassin": np.array([.010 * n[0], .020 * n[1], -.014 - .034 * k]), "tour": np.array([1.6 * n[2], 2.0 * k, 1.1 * n[1]]),
                "buste": np.array([2.2 * n[2], 1.5 + 3.0 * k, -.9 * n[1]]), "souffle": t * (.24 + .03 * math.sin(g)) + g * .37, "effort": .5,
                "ballant": (18 * n[0], 10 * n[1]), "graine": g, "_pas": [np.zeros(3), np.zeros(3)], "_ecart": .0, "_avance": .0,
                "sourire": (.36 + .24 * math.sin(g * 1.9)) * (1 - rampe(t, self.fin + .15, self.fin + 1.1)) if oreen else 0., "inquiet": .7 * rampe(t, self.fin + 1.4, self.fin + 4.)}

    def compte(self, p, t, g, depuis=0):
        """Il compte les coups tout haut, à partir du rang « depuis » ; au douzième il crie ; au treizième la bouche reste ouverte."""
        d = .05 * (.5 + .5 * math.sin(g * 6.1))
        b = 0.
        for k, c in enumerate(self.coups[:11]):
            if k >= depuis:
                b = max(b, cloche(t - c - d, .06, .15, .27, .44) * (.55 + .25 * math.sin(k * 2.7 + g)))
        cri = rampe(t, self.coups[11] + .10 + d, self.coups[11] + .32 + d) * (1 - .78 * rampe(t, self.fin + .05, self.fin + .5)) * (1 - rampe(t, self.fin + 3.2 + 9 * d, self.fin + 4.4 + 9 * d))
        p["bouche"] = max(b, cri * (.82 + .12 * math.sin(t * 9 + g) * (t < self.fin)))
        return p

    def parle(self, p, t, ligne):
        """La bouche suit la réplique : des syllabes tant que la phrase est à l'écran, un silence entre deux phrases."""
        for l in self.f["lignes"]:
            if l["ligne"] != ligne:
                continue
            debuts = [a for a, _ in l["phrases"]] + [max(b for _, b in l["phrases"])]
            for a, b in zip(debuts, debuts[1:]):
                fin = min(b, a + 3.4) - .35
                if a + .05 < t < fin:
                    u = t - a
                    k = min(1, (u - .05) / .12, (fin - t) / .15)
                    p["bouche"] = max(p.get("bouche", 0.), k * (.10 + .34 * abs(math.sin(u * 7.3 + .6 * math.sin(u * 3.1))) * (.65 + .35 * math.sin(u * 2.3 + 1))))
        return p

    def pieds(self, p, ecart=0., avance=0., ouvre=9.):
        """Pose les deux pieds au sol sous la personne. avance : le droit devant, le gauche derrière."""
        c = rz(p["cap"])
        for nom, s, i in (("pied_d", 1, 0), ("pied_g", -1, 1)):
            if nom not in p:
                p[nom] = {"p": p["_sol"] + c @ np.array([.045 + s * avance, s * (.105 + ecart), 0]) + p["_pas"][i], "cap": p["cap"] + s * ouvre}
        return p

    def trebuche(self, p, t, g, force=1., mains=True, pas=None):
        """Le treizième coup : le sol s'arrête, les gens continuent vers l'ouest, se rattrapent d'un pas, et se figent. pas : en mètres, si la place compte."""
        p["_sol"] = p["ici"].copy()
        s = t - self.fin - .03 - .05 * (.5 + .5 * math.sin(g * 7.7))
        if s <= 0:
            return p
        if pas is not None:
            force = pas / .32
        a = (.30 + .12 * math.sin(g * 3.1)) * force if pas is None else pas
        va = a * (1 - math.exp(-s / .20))
        penche = 13 * force * (math.sin(min(s / .30, 1) * math.pi / 2) if s < .30 else math.cos(min((s - .30) / .75, 1) * math.pi / 2)) - 2.5 * force * cloche(s, .9, 1.25, 1.3, 2.0)
        c = math.radians(p["cap"])
        av, dr = -math.cos(c), math.sin(c)
        p["ici"] = p["ici"] + OUEST * va
        p["bassin"] = p["bassin"] + np.array([0, 0, -.055 * force * cloche(s, .05, .32, .45, 1.15)])
        p["tour"] = p["tour"] + np.array([0, av, dr]) * penche * .45
        p["buste"] = p["buste"] + np.array([0, av, dr]) * penche
        premier = 0 if math.sin(g * 5.3) > 0 else 1
        for i, (x0, x1, q) in ((premier, (.07, .36, 1.12)), (1 - premier, (.40, .80, .92))):
            k = rampe(s, x0, x1)
            p["_pas"][i] = p["_pas"][i] + OUEST * a * q * k + HAUT * .075 * force * math.sin(math.pi * k)
        if mains:
            self.bras_ouverts(p, t, g, force)
        return p

    def bras_ouverts(self, p, t, g, force=1., libres="dg"):
        """Les mains libres s'écartent pour rattraper l'équilibre, en partant de ce qu'elles faisaient."""
        s = t - self.fin - .03 - .05 * (.5 + .5 * math.sin(g * 7.7))
        k = cloche(s, .03, .26, .50, 1.7) * force
        if k <= .01:
            return p
        r, e = rz(p["cap"]), p.get("_taille", 1.)
        for nom, sg in (("d", 1), ("g", -1)):
            if nom in libres:
                haut = np.array([.22 + .10 * math.sin(g * 2 + sg), sg * .56, 1.06 + .08 * math.sin(g * 4.1 + sg)])
                p[nom] = fondre(p.get(nom) or bras_bas(p["ici"], r, sg, e), {"p": p["ici"] + r @ (haut * e), "doigts": r @ np.array([.7, sg * .7, -.1]), "paume": r @ np.array([.1, -sg * .3, -.9]), "coude": r @ np.array([-.8, sg * .6, -.3])}, k)
                f = p.get("main_" + nom, "repos")
                p["main_" + nom] = (f if isinstance(f, str) else f[0 if f[2] < .5 else 1], "ouverte", min(k * 1.4, 1))
        return p

    def apres(self, t, g, face):
        """Les regards une fois Oréa arrêtée : les planches, puis les voisins, puis une lanterne qui ne balance plus."""
        f = self.fin
        d = .5 * abs(math.sin(g * 9.1))
        sol = face + np.array([0, 0, -1.3]) + OUEST * .9
        a = math.sin(g * 4.7) * 70
        voisin = face + rz(a) @ np.array([2.2, 0, -.1])
        autre = face + rz(a * -.7 + 30) @ np.array([2.4, .0, .0])
        lampe = face + np.array([-2.2, math.sin(g) * 1.2, 1.3])
        return [(f + .15, sol), (f + 1.6 + d, voisin), (f + 3.9 + d * 1.7, autre), (f + 6.6 + d, lampe), (f + 12.5 + d * 2, voisin), (f + 17.2 + d, self.voile(f + 17, .7)), (f + 24 + d, sol)]

    def voir(self, p, t, cles):
        p["oeil"], p["regard"] = regards(t, sorted(cles, key=lambda q: q[0]))
        return p


# ---- la corde
def prise(corde, s, cote, cap_r, mou=0., ecart=np.zeros(3)):
    """Une main sur la corde : pouce vers la poulie, paume tournée vers le haut et vers la corde."""
    p = corde.a_(s, mou)
    vers = corde.a_(s + .1, mou) - corde.a_(s - .1, mou)
    dedans = cap_r @ np.array([0, -cote, 0])
    return {"p": p + ecart, "pouce": unit(vers) + dedans * .30 + HAUT * .10, "paume": dedans * .72 + HAUT * .62, "coude": cap_r @ np.array([-.55, cote * .75, -.55])}


def tireur(sc, t, g, voie, s, rang, cote, oreen=True, taille=1., libre=None, doux_=False):
    """Un équipier de la file. s : mètres depuis le bout de la corde ; cote : 1 à droite de la corde, -1 à gauche."""
    co = sc.cordes[voie]
    cap = co.cap - cote * 14
    lieu = co.e + co.a * s + co.cote * cote * .27
    p = sc.vie(t, g, lieu, cap, oreen)
    r = rz(cap)
    dep, dure = sc.tire[voie]
    decal = {1: 0., -1: 0.}
    leve = {1: 0., -1: 0.}
    force, tir = 0., 0.
    mene = -cote                     # la main la plus avancée est celle du côté de la corde
    for d in dep:
        u = t - d - .025 * rang
        if -.55 < u < dure + .8:
            force = max(force, rampe(u, -.55, 0) * (1 - rampe(u, dure, dure + .8)))
        if 0 <= u < dure:
            n, x = divmod(u, 1.) if dure > 2 else (0, u / dure * .62)
            if doux_:                # Toumandre ne donne pas d'à-coups : il tire avec elle
                tir = .5 - .5 * math.cos(2 * math.pi * x)
                decal = {1: -.34 * tir, -1: -.34 * tir}
            elif x < .62:
                tir = doux(x / .62)
                decal = {1: -.38 * tir, -1: -.38 * tir}
            else:
                tir = 1 - doux((x - .62) / .38)
                for c, a, b in ((mene, .62, .82), (-mene, .78, .99)):
                    k = doux((x - a) / (b - a))
                    decal[c] = -.38 * (1 - k)
                    leve[c] = math.sin(math.pi * k)
    if rang > 2:
        sc.compte(p, t, g, 5 + rang % 3)
    f = sc.fin
    mou = rampe(t, f + .02, f + .9)
    tient = rampe(t, 33, 36)
    effort = force * (1 - mou)
    # c'est le poids du corps qui tire : penché vers la corde au départ, couché en arrière à la fin
    p["bassin"] = p["bassin"] + (np.array([-.05, -cote * .01, -.030]) + effort * np.array([.10 - .17 * tir, 0, -.050 - .035 * tir])) * (1 - .5 * tient) * (1 - mou)
    p["buste"] = p["buste"] + (np.array([0, -3., 0]) + effort * np.array([cote * 7 * tir, 15 - 27 * tir, 0])) * (1 - .6 * tient) * (1 - mou)
    p["effort"] = .5 + 1.2 * effort
    if not doux_ and tir > 0:        # ils crient sur chaque coup, tous ensemble ; Toumandre, lui, respire
        p["bouche"] = max(p.get("bouche", 0.), (.50 + .14 * math.sin(g * 5.3)) * tir ** .5 * effort)
    sc.trebuche(p, t, g, .8, mains=False)
    sc.pieds(p, .05, (.20 if cote < 0 else -.20), 12)
    for c, nom in ((1, "d"), (-1, "g")):
        base = (.36 if doux_ else .40) if c == mene else .10
        q = prise(co, s + base * taille + decal[c], c, r, 0., HAUT * .075 * leve[c] + r @ np.array([0, c * .03, 0]) * leve[c])
        if mou > 0:                  # la corde molle reste dans les mains, et c'est elle qui suit
            q = fondre(q, {**q, "p": p["ici"] + r @ np.array([.31 if c == mene else .15, -cote * .17, .90 + .05 * (c == mene)]) * taille}, mou)
        p[nom] = q
        p["main_" + nom] = ("corde", "ouverte", .75 * leve[c])
    face = lieu + HAUT * 1.55
    haut = [(-9, co.a_(s + 3)), (-4, lieu + co.a * 9 + HAUT * 2.2), (1.2 + g % 1, face + co.a * 3 - HAUT * .25), (5.2 + g % 1, sc.voile(8)), (7.6, co.a_(s + 1.5)), (9.5 + g % 1, sc.voile(13, .3)), (13.3, sc.voile(14, .2)), (15.7, co.a_(s + 1.5)), (17.3 + g % 1.5, sc.voile(20, .4)), (21.5, sc.voile(22)),
            (23.7, co.a_(s + 1.5)), (25.6 + g % 1.5, sc.voile(28)), (31.9, sc.voile(33)), (39 + 3 * (g % 1), face + rz(g * 50) @ np.array([3, 0, 0])), (44 + 3 * (g % 1), sc.voile(48, .2)), (55.9 + .4 * (g % 1), sc.r["cloche_refuge"] + [0, 0, .5]), (58.5 + g % 2, sc.voile(60, .6)), (68.3 + g % 2, sc.voile(60)), (76 + g % 2, sc.voile(60, .3))]
    sc.voir(p, t, haut + sc.apres(t, g, p["ici"] + HAUT * 1.5))
    return p, {}


def enfant(sc, t, g, lieu, cap, i):
    p = sc.vie(t, g, lieu, cap, True, 1.5)
    sc.compte(p, t, g)
    p["_taille"] = .62
    r = rz(cap)
    sc.trebuche(p, t, g, .7)
    saut = 0.
    # le huitième coup : huit pieds ensemble
    for quand, qui in ((70.0, True), (40.0, i < 2), (32.0, i != 2), (88.0, i == 1)):
        if qui:
            s = t - quand
            if -.62 < s <= 0:
                k = (s + .62) / .62
                if k < .38:
                    p["bassin"] = p["bassin"] + np.array([0, 0, -.13 * math.sin(math.pi * k / .38)])
                else:
                    q = (k - .38) / .62
                    saut = .17 * 4 * q * (1 - q)
            elif 0 < s < .5:
                p["bassin"] = p["bassin"] + np.array([0, 0, -.10 * math.exp(-s / .12) * math.cos(s * 9)])
    p["ici"] = p["ici"] + HAUT * saut
    p["_pas"] = [q + HAUT * saut for q in p["_pas"]]
    sc.pieds(p, .01)
    u = p["ici"]
    if i == 0 and t < sc.fin:                # celui qui compte les pas sur ses doigts
        n = min(int(max(t - 4, 0) // 8), 4)
        k = rampe(t, 15.2, 15.9) * (1 - rampe(t, 21, 22))
        if k > 0:
            p["g"] = fondre({"p": u + r @ np.array([.07, -.17, .52]), "doigts": r @ np.array([.2, 0, -1]), "paume": r @ np.array([0, 1, 0])}, {"p": u + r @ np.array([.22, -.06, .78]), "doigts": r @ np.array([.3, .15, .9]), "paume": r @ np.array([-.9, .2, .3])}, k)
            p["d"] = fondre({"p": u + r @ np.array([.07, .17, .52]), "doigts": r @ np.array([.2, 0, -1]), "paume": r @ np.array([0, -1, 0])}, {"p": u + r @ np.array([.22 + .012 * math.sin(t * 9), .05, .84 + .01 * n]), "doigts": r @ np.array([.25, -.9, .25]), "paume": r @ np.array([-.3, -.2, -.9])}, k)
            p["main_g"], p["main_d"] = ("repos", "ouverte", k), ("repos", "pointe", k)
    elif i == 2 and t < 30:
        k = cloche(t, 16.4, 17.1, 18.6, 19.6)
        if k > 0:
            v = unit(sc.voile(t) - (u + HAUT * .85))
            p["d"] = fondre({"p": u + r @ np.array([.07, .17, .52]), "doigts": r @ np.array([.2, 0, -1]), "paume": r @ np.array([0, -1, 0])}, {"p": u + HAUT * .84 + r @ np.array([0, .1, 0]) + v * .30, "doigts": v, "paume": np.cross(v, r @ np.array([0, 1, .3])) * -1}, k)
            p["main_d"] = ("repos", "pointe", k)
    face = lieu + HAUT * .98
    ami = lieu + rz(90 * i + 30) @ np.array([.8, 0, .9])
    doigts = u + r @ np.array([.22, -.06, .88])
    cles = [(-9, ami), (5.6, sc.voile(8)), (15.4, doigts) if i == 0 else (15.9 + .3 * i, sc.voile(18, .6)), (20 + i, ami), (24.5, sc.voile(28)), (36 + i, ami), (44, sc.voile(48)), (56.2, sc.r["cloche_refuge"]), (59 + i, ami), (69.2, lieu + r @ np.array([.5, 0, .1])), (70.3 + .1 * i, ami), (74 + i, sc.voile(60))]
    fin = sc.apres(t, g, face)
    if i == 1:
        fin = [q for q in fin if q[0] < 84] + [(86.9, lieu + OUEST * .5), (88.35, ami), (90.5, lieu + OUEST * .4), (93, sc.voile(90))]
    sc.voir(p, t, cles + fin)
    return p, {}


# ---- musiciens
def assis(p, lieu, r, haut, j, avance=.42):
    """Sur un tabouret : bassin posé, cuisses à plat."""
    p["ici"] = lieu.copy()
    p["_sol"] = lieu.copy()
    p["siege"] = haut
    for nom, s in (("pied_d", 1), ("pied_g", -1)):
        p[nom] = {"p": lieu + r @ np.array([avance + .05 * s * j, s * .17, 0]), "cap": p["cap"] + s * 14}


def musicien(sc, t, g, lieu, cap, quoi):
    p = sc.vie(t, g, lieu, cap)
    r = rz(cap)
    f, m = sc.fin, sc.part
    joue = t < f
    temps = t / pas.PERIODE * TEMPS_PAR_PAS
    elan = 1 + .25 * rampe(t, 24, 33) + .5 * rampe(t, 72, 79)
    swing = math.sin(2 * math.pi * temps / 6)            # une mesure à trois temps à gauche, une à droite
    if joue:
        p["buste"] = p["buste"] + np.array([4 * swing, 2.2 * math.cos(2 * math.pi * temps / 3), 2 * swing]) * elan
        p["bassin"] = p["bassin"] + np.array([0, .018 * swing, -.012 * (.5 + .5 * math.cos(2 * math.pi * temps / 3))])
    objets = {}
    if quoi != "violon":
        sc.trebuche(p, t, g, .7, mains=False)
        sc.pieds(p, .04, .06)
        if quoi != "flute":
            sc.compte(p, t, g, 7)
    u = p["ici"]
    doigte = lambda n, q: .5 + .5 * math.sin(n * q) if n is not None else .3
    if quoi == "violon":
        # il joue en regardant une place vide, au bord de l'eau
        assis(p, lieu, r, .50, 1)
        ou, leve = m.archet(min(t, f - .001))
        ep = lieu + r @ np.array([.11, -.17, 1.07])
        manche = unit(r @ np.array([.60, -.66, .12]))
        corde_ = ep + manche * .20 + HAUT * .05
        archet = unit(r @ np.array([.62, .58, -.20 - .10 * math.sin(temps * .23)]))
        n, age = m.note("violon", t)
        trille = .014 * math.sin(2 * math.pi * 5.6 * t) * rampe(age, .15, .4)
        p["g"] = {"p": ep + manche * (.47 + trille) + HAUT * -.015, "pouce": manche * .2 + HAUT * .9, "paume": r @ unit(np.array([-.55, .55, .5])), "coude": r @ np.array([.1, -.2, -1])}
        p["main_g"] = ("violon", "verre", .55 * doigte(n, 2.1))
        talon = corde_ + archet * (.07 + .52 * ou) + HAUT * .05 * leve
        p["d"] = {"p": talon + HAUT * .035, "doigts": unit(archet * -.35 + r @ np.array([.45, -.35, -.35])), "paume": -HAUT + archet * -.2, "coude": r @ np.array([-.2, .8, -.35])}
        p["main_d"] = "plume"
        objets["violon"] = ("monde", "violon", np.column_stack([np.stack([manche, np.cross(HAUT, manche), np.cross(manche, np.cross(HAUT, manche))], 1), ep]))
        objets["archet"] = ("monde", "archet", np.column_stack([np.stack([-archet, np.cross(HAUT, -archet), np.cross(-archet, np.cross(HAUT, -archet))], 1), talon]))
        p["buste"] = p["buste"] + np.array([-8 + 5 * (ou - .5), 4, -4. + 4 * (ou - .5)])
        p["tete"] = np.array([-6, 9, -12.])
        place = sc.r["faufiline"] + np.array([.75, 0, .5])
        sc.voir(p, t, [(-9, lieu + r @ np.array([3, -1, 1.])), (12, sc.r["faufiline"] + [0, 0, 1.0]), (15, lieu + r @ np.array([3, 0, .9])), (33, sc.voile(33)), (38, lieu + r @ np.array([3, 1, 1.0])), (57.4, place), (59.3, sc.r["faufiline"] + [0, 0, 1.]), (62, place)])
        return p, objets
    if quoi == "flute":
        n, age = m.note("flute", t)
        bouche = u + r @ np.array([.16, 0, 1.47]) * p.get("_taille", 1)
        baisse = rampe(t, f + 1.4, f + 3.2) * (1 - rampe(t, 102.8, 104.6))      # seule, elle reprend la première
        bouche = bouche + r @ np.array([.08, .03, -.34]) * baisse
        axe = unit(r @ np.array([.75, .30, -.55 - .25 * baisse]))
        for nom, s, d in (("g", -1, .17), ("d", 1, .30)):
            p[nom] = {"p": bouche + axe * d - HAUT * .02, "doigts": r @ np.array([.25, -s * .9, .1]), "paume": r @ np.array([-.55, 0, .55]), "coude": r @ np.array([-.1, s * .9, -.6])}
            p["main_" + nom] = ("violon", "ouverte", .45 * doigte(n, 2.6 + s))
        objets["flute"] = ("monde", "flute", np.column_stack([np.stack([axe, np.cross(HAUT, axe), np.cross(axe, np.cross(HAUT, axe))], 1), bouche]))
    elif quoi == "luth":
        corps_ = u + r @ np.array([.20, .10, 1.02])
        manche = unit(r @ np.array([.15, -.85, .38]))
        a, b, i = m.coup("luth", t)
        geste = (1 if i % 2 else -1) * math.sin(math.pi * a / (a + b)) if a < 1.5 and b < 1.5 else 0
        p["g"] = {"p": corps_ + manche * (.50 - .05 * (int(t // 2) % 3)), "pouce": HAUT + manche * .2, "paume": r @ np.array([-.8, .1, .5]), "coude": r @ np.array([0, -.5, -1])}
        p["d"] = {"p": corps_ + r @ np.array([.075, .03, .03]) + HAUT * .040 * geste, "doigts": r @ np.array([.1, -.8, -.5]), "paume": r @ np.array([-1, 0, 0]), "coude": r @ np.array([-.2, 1, -.2])}
        k = rampe(t, f + .02, f + .09)   # la main à plat éteint les cordes
        p["main_d"] = ("pince", "plate", k)
        p["main_g"] = ("violon", "verre", .5 * doigte(int(t // 2), 2.4))
        objets["luth"] = ("monde", "luth", np.column_stack([np.stack([manche, np.cross(r @ np.array([1., 0, 0]), manche) * -1, r @ np.array([1., 0, 0])], 1), corps_]))
    else:                              # grosse caisse, tambour sur cadre
        gros = quoi == "caisse"
        o = u + r @ (np.array([.36, 0, .98]) if gros else np.array([.26, -.16, 1.15]))
        if gros:                       # à 80, la mailloche est en l'air, et elle y reste
            recul = 1 - m.frappe("caisse", t, .22, .34) if joue else 1 - .55 * rampe(t, 92, 96)
        else:
            recul = 1 - m.frappe("tambour", t, .13, .20) * (1 if t < f + 1 else 0)
        p["d"] = {"p": o + r @ np.array([-.02, .30, .10]) + r @ np.array([-.10, .22, .24]) * recul, "pouce": r @ unit(np.array([.35, -.9 + .5 * recul, .2 + .8 * recul])), "paume": r @ np.array([-.3, -.3, -.9]), "coude": r @ np.array([-.5, 1, -.5])}
        p["main_d"] = "poing" if gros else "plate"
        p["g"] = {"p": o + r @ (np.array([.02, -.33, .12]) if gros else np.array([0., -.10, -.17])), "doigts": r @ np.array([.3, .8, .3]), "paume": r @ np.array([.2, .6, .8]), "coude": r @ np.array([-.3, -1, -.5])}
        p["main_g"] = "anse" if gros else ("anse", "paume", .5 * m.frappe("doigts", t, .06, .10))
        objets["tambour"] = ("monde", "caisse" if gros else "tambour", np.column_stack([r, o]))
        if gros:
            objets["mailloche"] = ("d", "mailloche")
    cles = [(-9, lieu + r @ np.array([4., 0, 1.])), (4 + g % 3, lieu + r @ np.array([2., math.sin(g), 1.2])), (8.5, sc.voile(12)), (15 + g % 2, lieu + r @ np.array([2., -math.sin(g), 1.3])), (25, sc.voile(29)), (32.2, sc.voile(33)), (41 + g % 2, lieu + r @ np.array([2., 1, 1.3])), (50, sc.voile(50, .3)), (58 + g % 2, lieu + r @ np.array([2., -1, 1.3])), (66 + g % 3, sc.voile(60)), (75, lieu + r @ np.array([3., 0, 1.4]))]
    sc.voir(p, t, cles + sc.apres(t, g, u + HAUT * 1.5))
    return p, objets


# ---- portraits
def seuillan(sc, t, g, lieu, cap):
    p = sc.vie(t, g, lieu, cap)
    r = rz(cap)
    sc.trebuche(p, t, g, .6, mains=False)
    sc.pieds(p, .04, .02)
    u = p["ici"]
    for nom, s in (("d", 1), ("g", -1)):
        p[nom] = {"p": u + r @ np.array([.27, s * .09, 1.15]), "doigts": r @ np.array([.25, -s * .9, .1]), "paume": r @ np.array([-.25, 0, .95]), "coude": r @ np.array([-.3, s, -.6])}
        p["main_" + nom] = "paume"
    sc.parle(p, t, "l04")
    ami = sc.cordes["kwang"].a_(5.7) + HAUT * .55
    droite = u + r @ np.array([.55, 1.3, 1.55])
    non = 7 * math.sin(2 * math.pi * 1.5 * (t - 20.5)) * cloche(t, 20.4, 20.7, 21.4, 21.9)
    p["tete"] = np.array([non, 0, 3 * cloche(t, 20.3, 20.8, 21.8, 22.4)])
    if t > sc.fin:
        # « Pourquoi personne ne bouge ? » : il le demande à la place qu'il garde à sa droite
        k = cloche(t, 94.6, 95.2, 100.2, 101.2)
        p["buste"] = p["buste"] + np.array([16 * k, 0, 0])
    sc.voir(p, t, [(-9, droite), (3, sc.voile(8)), (9, ami), (14, sc.voile(18)), (19.9, ami), (22.6, sc.voile(25)), (31, sc.voile(33)), (37, ami), (46, sc.voile(48)), (56.3, sc.r["cloche_refuge"]), (60, sc.voile(60)), (65.6, ami), (69, sc.voile(60)), (76, ami), (80.2, lieu + OUEST * 1.2), (82.1, sc.voile(82, .2)), (86, lieu + OUEST * 2 + HAUT * .6), (93.8, lieu + OUEST * 6 + HAUT * 1.4), (96.3, droite), (100.4, lieu + r @ np.array([.3, .2, 1.0]))])
    return p, {"manteau": ("monde", "manteau", np.column_stack([r, u + r @ np.array([.27, 0, 1.17])]))}


def faufiline(sc, t, g, lieu, cap):
    """Assise au bord de l'eau, un casse-croûte dans chaque main, une place gardée à côté d'elle."""
    p = sc.vie(t, g, lieu, cap)
    r = rz(cap)
    assis(p, lieu, r, .42, 0, .46)
    for nom, s in (("d", 1), ("g", -1)):
        p[nom] = {"p": lieu + r @ np.array([.33, s * .17, .68 + .03 * math.sin(t * .6 + s)]), "pouce": r @ np.array([.2, -s * .5, .8]), "paume": r @ np.array([-.1, -s * .9, .35]), "coude": r @ np.array([-.4, s, -.5])}
        p["main_" + nom] = "verre"
    viol = sc.r["violon"] + HAUT * 1.2
    place = lieu + r @ np.array([.1, .75, .5])
    sc.voir(p, t, [(-9, viol), (6, sc.voile(8)), (12, viol), (24, sc.voile(29)), (36, viol), (44, sc.voile(48)), (57, viol), (64, sc.voile(60)), (74, viol), (80.3, lieu + r @ np.array([.4, 0, .4])), (83, place), (87, lieu + r @ np.array([.33, .17, .7])), (91, lieu + r @ np.array([.33, -.17, .7])), (95, place)])
    return p, {"pain_d": ("d", "pain"), "pain_g": ("g", "pain")}


def versatout(sc, t, g, lieu, cap):
    """Il refuse l'argent de tout le monde, du bout du doigt."""
    p = sc.vie(t, g, lieu, cap)
    r = rz(cap)
    sc.trebuche(p, t, g, .6)
    sc.pieds(p, .03)
    sc.compte(p, t, g, 3)
    k = rampe(t, 55.4, 56.2) * (1 - rampe(t, 58.3, 59))
    pousse = doux((t - 56.5) / .8) * (1 - rampe(t, 58.3, 59))
    piece = lieu + r @ np.array([.62 + .17 * pousse, .13, 1.018])
    u = p["ici"]
    repos_d = {"p": u + r @ np.array([.42, .34, 1.045]), "doigts": r @ np.array([.95, -.2, 0]), "paume": -HAUT, "coude": r @ np.array([-.3, 1, .1])}
    p["d"] = fondre(repos_d, {"p": piece + r @ np.array([-.115, .015, .055]), "doigts": r @ np.array([.92, -.05, -.38]), "paume": r @ np.array([-.3, 0, -1]), "coude": r @ np.array([-.3, .9, .2])}, k)
    p["main_d"] = ("plate", "pointe", k)
    p["g"] = {"p": u + r @ np.array([.40, -.36, 1.045]), "doigts": r @ np.array([.9, .3, 0]), "paume": -HAUT, "coude": r @ np.array([-.3, -1, .1])}
    p["main_g"] = "plate"
    accoude = rampe(t, 54.6, 55.9) * (1 - rampe(t, 58.4, 59.6))
    p["buste"] = p["buste"] + np.array([0, 9 + 31 * accoude, 0])
    p["bassin"] = p["bassin"] + r @ np.array([-.17, 0, -.05]) * accoude
    client = lieu + r @ np.array([1.35, -.35, 1.45])
    p["tete"] = np.array([6 * math.sin(2 * math.pi * 1.3 * t) * cloche(t, 57.1, 57.4, 58.2, 58.6), 0, 4 * k])
    sc.voir(p, t, [(-9, client), (9, sc.voile(14)), (20, client), (32, sc.voile(33)), (40, client), (55.0, piece), (55.9, client), (62, sc.voile(60)), (70, client)])
    return p, {"piece": ("monde", "piece", np.column_stack([r, piece]))}


def client(sc, t, g, lieu, cap, i):
    """Trois pièces tendues. Après le coup, plus personne pour les refuser, et aucun ne sait à qui il la tendait."""
    p = sc.vie(t, g, lieu, cap, i != 1)
    r = rz(cap)
    sc.trebuche(p, t, g, .7, mains=False)
    sc.pieds(p, .02)
    sc.compte(p, t, g, 4 + i)
    u = p["ici"]
    k = rampe(t, 54 + i * .6, 55 + i * .6) * (1 - .55 * rampe(t, 94 + i * 1.3, 98 + i * 1.3))
    bas = {"p": u + r @ np.array([.10, .24, .82]), "doigts": r @ np.array([.3, 0, -1]), "paume": r @ np.array([0, -1, 0])}
    p["d"] = fondre(bas, {"p": u + r @ np.array([.50, .06, 1.13 + .02 * math.sin(t + i)]), "doigts": r @ np.array([.9, -.15, .12]), "paume": r @ np.array([0, -.15, 1.]), "coude": r @ np.array([-.3, .7, -.7])}, k)
    p["main_d"] = ("repos", "pince", k)
    patron = sc.r["comptoir"] + np.array([.55, 0, 1.55])
    vide = patron + np.array([0, 0, -.05])
    sc.voir(p, t, [(-9, patron), (8 + i, sc.voile(12)), (15 + i, patron), (24 + i, sc.voile(29)), (37, patron), (47, sc.voile(48)), (54 + i * .3, patron), (68 + i, sc.voile(60)), (74, patron), (80.2, lieu + OUEST * .8), (82 + .6 * i, u + r @ np.array([.5, .06, 1.13])), (85.5 + i, vide), (90 + i, u + r @ np.array([.5, .06, 1.13])), (95 + i, u + r @ np.array([.2, 1.5 - 1.5 * i, 1.4]))])
    return p, {"piece": ("d", "piece_main")}


def ecuelline(sc, t, g, lieu, cap):
    """La louche plonge au troisième coup, remonte, sert."""
    p = sc.vie(t, g, lieu, cap)
    r = rz(cap)
    sc.trebuche(p, t, g, .6)
    sc.pieds(p, .03)
    pot = sc.r["marmite"] + HAUT * .86
    v = (t - 60) / 4 % 1 if t < sc.fin else 0
    plonge = cloche(v, .86, .98, 1.0, 1.01) + (1 - rampe(v, .12, .28)) * (v < .5)
    sert = cloche(v, .34, .50, .62, .80)
    n = int((t - 60) // 4)
    az = math.radians((96, -150)[n % 2])
    bol = pot + np.array([math.cos(az), math.sin(az), 0]) * .52 + HAUT * .10
    cuil = pot + np.array([.02, .05, .10 - .20 * plonge]) + (bol - pot) * sert + HAUT * .16 * math.sin(math.pi * min(v / .5, 1)) * (v < .5)
    main = cuil + HAUT * .36 + unit(lieu + HAUT * 1.1 - pot) * .16
    p["d"] = {"p": main, "pouce": unit(main - cuil), "paume": r @ np.array([-.1, -.8, -.5]), "coude": r @ np.array([-.4, .9, -.3])}
    p["main_d"] = "poing"
    p["g"] = {"p": pot + r @ np.array([-.30, -.24, .03]), "doigts": r @ np.array([.7, .5, -.2]), "paume": r @ np.array([.3, .2, -1]), "coude": r @ np.array([-.4, -1, -.3])}
    p["main_g"] = "anse"
    gauche = sert * (n % 2)              # un bol sur deux se tend à sa gauche : elle tourne les épaules, et la louche suit
    p["buste"] = p["buste"] + np.array([-34 * gauche, 13 + 5 * gauche, 0])
    p["bassin"] = p["bassin"] + np.array([.02, -.05, 0]) * gauche
    ax = unit(main - cuil)
    sc.voir(p, t, [(-9, pot), (9, sc.voile(14)), (18, pot), (28, sc.voile(30)), (36, pot), (59.5, pot), (61.3, bol + HAUT * .5), (63, pot), (70, sc.voile(60)), (75, pot)])
    x = np.cross(ax, [0, 1., 0])
    return p, {"louche": ("monde", "louche", np.column_stack([np.stack([x / np.linalg.norm(x), np.cross(ax, x / np.linalg.norm(x)), ax], 1), cuil]))}


def bol_tendu(sc, t, g, lieu, cap, i):
    p = sc.vie(t, g, lieu, cap, i % 3 != 0)
    r = rz(cap)
    sc.trebuche(p, t, g, .55, mains=False)
    sc.pieds(p, .02)
    sc.compte(p, t, g, 5 + i % 3)
    u = p["ici"]
    bas = .30 * rampe(t, 95 + i * 1.1, 99 + i * 1.1)
    c = u + r @ np.array([.43 - .10 * bas, 0, 1.00 - .35 * bas])
    for nom, s in (("d", 1), ("g", -1)):
        p[nom] = {"p": c + r @ np.array([-.01, s * .075, -.01]), "doigts": r @ np.array([.85, -s * .35, .1]), "paume": r @ np.array([-.1, -s * .75, .65]), "coude": r @ np.array([-.5, s, -.6])}
        p["main_" + nom] = "paume"
    pot = sc.r["marmite"] + HAUT * .9
    elle = pot + np.array([-.55, .6, .65])
    sc.voir(p, t, [(-9, pot), (7 + i, sc.voile(12)), (16 + i, elle), (26, sc.voile(30)), (37 + i, pot), (48, sc.voile(50)), (58 + .3 * i, pot), (66 + i, elle), (74 + i * .5, sc.voile(60)), (80.2, c), (83 + .5 * i, pot), (87 + .7 * i, elle * [1, 1, .75]), (91.5 + .6 * i, c), (96 + i, u + r @ np.array([.4, 1.2 if i % 2 else -1.2, 1.3]))])
    return p, {"bol": ("monde", "bol", np.column_stack([r, c]))}


def indelebelle(sc, t, g, lieu, cap):
    """Elle finit une ligne, souffle dessus, et montre la faute du bout de la plume."""
    p = sc.vie(t, g, lieu, cap)
    r = rz(cap)
    assis(p, lieu, r, .62, 1, .40)
    page = sc.r["registre"] + np.array([.04, .10, .80])
    ecrit = 1 - rampe(t, 63.0, 63.25)
    montre = rampe(t, 63.45, 63.8)
    plume = page + np.array([.14 - .05 * ((t * .5) % 1) * 2, -.02, .012]) + np.array([math.sin(t * 15) * .004, math.cos(t * 19) * .004, .004 * abs(math.sin(t * 11))]) * ecrit + np.array([-.16, .05, .03]) * montre + HAUT * .05 * (1 - ecrit) * (1 - montre)
    p["d"] = {"p": plume + np.array([.02, -.10, .055]), "doigts": unit(np.array([-.25, .85, -.42])), "paume": np.array([-.5, -.2, -.9]), "coude": r @ np.array([-.3, .9, -.2])}
    p["main_d"] = "plume"
    p["g"] = {"p": page + np.array([.30, -.16, .03]), "doigts": np.array([-.4, .9, -.1]), "paume": -HAUT, "coude": r @ np.array([-.2, -1, 0])}
    p["main_g"] = "plate"
    p["buste"] = p["buste"] + np.array([0, 26 + 7 * cloche(t, 63.0, 63.2, 63.5, 63.8), 0])
    elle = page + np.array([-.22, -.42, .42])
    sc.voir(p, t, [(-9, plume), (30, sc.voile(31)), (38, plume), (63.5, elle), (66, plume)])
    return p, {"plume": ("monde", "plume", np.column_stack([np.stack([[1, 0, 0], unit(np.array([0, .8, .45])), unit(np.array([0, -.45, .8]))], 1), plume]))}


def perluise(sc, t, g, lieu, cap):
    p = sc.vie(t, g, lieu, cap)
    r = rz(cap)
    assis(p, lieu, r, .46, 0, .38)
    page = sc.r["registre"] + np.array([.04, .10, .80])
    for nom, s in (("d", 1), ("g", -1)):
        p[nom] = {"p": page + r @ np.array([-.10, s * .24, .03]), "doigts": r @ np.array([.9, -s * .35, 0]), "paume": -HAUT, "coude": r @ np.array([-.3, s, 0])}
        p["main_" + nom] = "plate"
    p["buste"] = p["buste"] + np.array([0, 16, 0])
    sc.voir(p, t, [(-9, page), (26, sc.voile(30)), (36, page), (63.6, page + [-.05, 0, 0]), (68, sc.voile(60)), (76, page), (80.4, page), (83, sc.r["registre"] + np.array([.5, -.9, .9])), (88, page + [.1, 0, 0])])
    return p, {}


def lisse(sc, t, g, lieu, cap, i):
    """Contrelise et Bastingale se disputent à voix basse au-dessus de deux tasses."""
    p = sc.vie(t, g, lieu, cap)
    r = rz(cap)
    sc.trebuche(p, t, g, .5, mains=False)
    sc.pieds(p, .03)
    u = p["ici"]
    parle = (t / 3.2 + .5 * i) % 1 < .55
    a = .5 + .5 * math.sin(2 * math.pi * 1.1 * t + 2 * i)
    o = 1 if parle and t < sc.fin else .25
    s = 1 if i == 0 else -1
    hd, hg = ("d", "g") if i == 0 else ("g", "d")
    p[hd] = {"p": u + r @ np.array([.44, s * .10, 1.24 + .09 * a * o]), "doigts": r @ np.array([.75, -s * .25, .35 - .5 * a * o]), "paume": r @ np.array([-.1, -s * .5, .7 - 1.0 * a]), "coude": r @ np.array([-.3, s, -.5])}
    p["main_" + hd] = ("paume", "ouverte", a * o)
    p[hg] = {"p": u + r @ np.array([.42, -s * .30, 1.10]), "doigts": r @ np.array([.9, s * .2, -.15]), "paume": -HAUT, "coude": r @ np.array([-.3, -s, -.3])}
    p["main_" + hg] = "anse"
    autre = u + np.array([1.0 if i == 0 else -1.0, -.2, 1.5])
    sc.voir(p, t, [(-9, autre), (10 + i, sc.voile(14)), (18, autre), (28, sc.voile(31)), (38 + i, autre), (48, sc.voile(50)), (55 + i, autre), (70 + i, sc.voile(60)), (76, autre), (80.3, lieu + [0, -.5, 1.05]), (84, autre), (89, lieu + [0, -.6, 1.05])])
    return p, {}


def lampyrelle(sc, t, g, lieu, cap):
    """La gardienne du feu, au pied de sa voile, le raban de la toile dans les mains. Après l'arrêt elle se tourne vers le quai, le dos à la mer ; elle parle ; puis elle regarde derrière elle."""
    cap = cap + 118 * rampe(t, 88, 92) - 62 * rampe(t, 113.3, 115.2)
    p = sc.vie(t, g, lieu, cap)
    r = rz(cap)
    sc.trebuche(p, t, g, .6, mains=False)
    sc.pieds(p, .03, .05)
    u = p["ici"]
    for nom, s in (("d", 1), ("g", -1)):
        p[nom] = {"p": u + r @ np.array([.34, s * .07 + .03, 1.06 + .11 * s]), "pouce": r @ np.array([.1, 0, 1]), "paume": r @ np.array([-.2, -s, .1]), "coude": r @ np.array([-.4, s * .9, -.6])}
        p["main_" + nom] = "corde"
    sc.parle(p, t, "l09")
    foule_ = u + np.array([14., -6., 1.45])
    sc.voir(p, t, [(-9, sc.r["pile"] + [0, 0, 1.2]), (7.6, sc.voile(8)), (13, sc.cordes["kwang"].e + HAUT * 1.5), (16.2, sc.voile(17)), (24, sc.voile(25)), (33, sc.cordes["kwang"].e + HAUT * 1.5), (44, sc.voile(44)), (56.4, sc.r["cloche_refuge"]), (64, sc.voile(60)),
                   (80.3, lieu + OUEST), (82, sc.voile(82)), (91, foule_), (107, u + r @ np.array([.34, 0, 1.0])), (110.6, foule_), (113.55, sc.titan.oeil)])
    return p, {"corde": ("monde", "corde_morte", np.column_stack([r, u + r @ np.array([.36, .03, 1.06])]))}


# ---- les trois guides
AIGUILLE = (104.7, 106.5)       # elle tourne déjà quand l'image arrive, et montre le large quand il le dit


def boussole(p, t, f, taille, objets, k=0., cote=-1):
    """La boussole d'Arpemonde, pendue à son cou par un lacet qui ne s'allonge pas ; k : il l'a prise dans sa main et la regarde. Rend ses axes et son centre."""
    (a, R), (b, _) = foule.epaule(p, 1, taille), foule.epaule(p, -1, taille)
    cou = (a + b) / 2 + R @ np.array([.045, 0, .030])
    r = rz(p["cap"])
    pend = unit(R @ np.array([.30, 0, -.95]))
    tenue = unit(p["ici"] + r @ np.array([.31, -.06 * cote, 1.17]) * [1, 1, taille] - cou)
    d = unit(pend + (tenue - pend) * k)
    anneau = cou + d * .39                                   # le lacet reste tendu, pendu comme tenu
    z = unit(R[:, 0] + HAUT * .12 + (unit(HAUT - r[:, 0] * .42) - R[:, 0] - HAUT * .12) * k)
    y = -d
    y = unit(y - z * (y @ z))
    B = np.stack([np.cross(y, z), y, z], 1)
    c = anneau - B @ np.array([0, .047, .002])
    # l'aiguille tremble à chaque pas du Titan ; après lui, plus rien ne la tient
    t0, t1 = AIGUILLE
    az = 180 + 9 * math.exp(-(t % pas.PERIODE) / .9) * math.sin(t * 15) * (t < f) - 450 * rampe(t, t0, t1)
    if t > t1:
        az += 16 * math.exp(-(t - t1) * 1.5) * math.sin((t - t1) * 6.4)
    v = np.array([math.cos(math.radians(az)), math.sin(math.radians(az)), 0])
    x = y + (v - y) * min(k * 1.6, 1)
    x = unit(x - z * (x @ z))
    l = R[:, 1] - d * (R[:, 1] @ d)
    objets["boussole"] = ("monde", "boussole", np.column_stack([B, c]))
    objets["aiguille"] = ("monde", "aiguille", np.column_stack([np.stack([x, np.cross(z, x), z], 1), c]))
    objets["cordon"] = ("monde", "cordon", np.column_stack([np.stack([unit(l), np.cross(-d, unit(l)), -d], 1), anneau]))
    return np.column_stack([B, c])


def guide(sc, t, g, voie, s, cote, taille):
    suivi = voie == sc.suivi
    p, objets = tireur(sc, t, g, voie, s, 0, cote, True, taille, doux_=voie == "kwang")
    co = sc.cordes[voie]
    f = sc.fin
    r = rz(p["cap"])
    u = p["ici"]
    if suivi and t < 7.6:              # sa main par-dessus les deux autres : attends
        k = rampe(t, -2, -1.2) * (1 - rampe(t, 6.2, 7.4))
        c, nom = (-cote, "g" if cote > 0 else "d")
        q = co.a_(1.845)
        p["buste"] = p["buste"] + np.array([0, 7 * k, 0])
        au_heros = co.cote * -cote         # la main passe par-dessus : paume sur les phalanges du héros, doigts qui redescendent de son côté
        p[nom] = fondre(p[nom], {"p": q + HAUT * .050 + au_heros * .006, "doigts": unit(au_heros * .80 + co.a * .52 - HAUT * .30), "paume": unit(-HAUT + au_heros * -.22), "coude": r @ np.array([-.4, c * .8, -.2])}, k)
        p["main_" + nom] = ("corde", "couvre", k)
    if voie == "yin" and t < 31:       # un doigt levé, les yeux fermés : il écoute le vent
        k = max(cloche(t, d, d + .6, d + 5.5, d + 6.4) for d in (1., 9.5, 17.5, 24.5))
        nom, c = ("d", 1) if (cote < 0) != (suivi and t < 8) else ("g", -1)      # au début, sa main droite est sur celle du héros
        p[nom] = fondre(p[nom], {"p": u + r @ np.array([.30, c * (.13 if suivi and t < 8 else .26), 1.62]), "doigts": r @ np.array([.05, c * .05, 1]), "paume": r @ np.array([1, 0, 0]), "coude": r @ np.array([.1, c * .6, -1])}, k)
        p["main_" + nom] = ("corde", "pointe", k)
        p["yeux"] = k
        p["tete"] = np.array([0, -8 * k, 5 * k])
    if t <= f:
        if voie == "voyageur":
            boussole(p, t, f, taille, objets)
        return p, objets
    sc.parle(p, t, {"kwang": "l06", "yin": "l07", "voyageur": "l08"}[voie])
    if voie == "kwang":                # il s'agenouille, la main à plat sur les planches : il écoute dessous
        k = rampe(t, f + 2.6, f + 5.0)
        if k > 0:
            p["bassin"] = p["bassin"] * (1 - k) + np.array([-.02, .01, -.54 * taille]) * k
            p["tour"] = p["tour"] + np.array([0, 9 * k, 0])
            p["buste"] = p["buste"] * (1 - k) + np.array([-16, 47, 15]) * k
            av = p["pied_g"]["p"] * 1.
            ar = p["pied_d"]["p"] * 1.
            d = r[:, 0]
            m = (av + ar) / 2
            p["pied_g"] = {"p": av + (m + d * .30 + r[:, 1] * -.15 - av) * k * [1, 1, 1] + HAUT * .05 * math.sin(math.pi * k), "cap": p["cap"] - 6}
            p["pied_d"] = {"p": ar + (m - d * .40 + r[:, 1] * .13 - ar) * k, "cap": p["cap"] + 4, "talon": 62 * k}
            kk = rampe(t, f + 3.8, f + 5.6)
            sol = m * [1, 1, 0] + d * .42 + r[:, 1] * .19
            p["d"] = fondre(p["d"], {"p": sol + HAUT * (.022 + .35 * (1 - kk)), "doigts": d + r[:, 1] * .15, "paume": -HAUT, "coude": r[:, 1] - d * .3 + HAUT * .1}, k)
            p["main_d"] = ("corde", "plate", k)
            p["g"] = fondre(p["g"], {"p": m + d * .25 + r[:, 1] * -.13 + HAUT * .595 * taille, "doigts": d + HAUT * -.22, "paume": -HAUT - d * .2, "coude": r @ np.array([-.2, -1, 0])}, k)
            p["main_g"] = ("corde", "paume", k)
            sc.voir(p, t, [(f + .15, co.a_(s + 2)), (f + 2.4, m + d * .6), (f + 9, sol + d * .1), (f + 25.2, sol + d * .2), (f + 27.4, m + d * 4 + HAUT * 1.2), (f + 30.4, sol)])
    elif voie == "yin":                # ses rubans ne montrent plus rien
        k = rampe(t, f + 3, f + 4.6)
        p["g" if cote > 0 else "d"] = fondre(p["g" if cote > 0 else "d"], {"p": u + r @ np.array([.34, -.12 * cote, 1.22]), "doigts": r @ np.array([.5, 0, .8]), "paume": r @ np.array([-.8, 0, .4]), "coude": r @ np.array([-.3, -cote, -.6])}, k)
        sc.voir(p, t, [(f + .15, co.a_(s + 2)), (f + 2.6, u + r @ np.array([.34, -.12 * cote, 1.2])), (f + 25.7, u + r @ np.array([2, 0, 1.6])), (f + 27.8, u + r @ np.array([1.1, .1, 0])), (f + 29.1, u + r @ np.array([2.4, .5, 1.6]))])
    else:                              # la boussole fait un tour complet, puis montre le large
        k = rampe(t, f + 3, f + 4.6)
        nom = "g" if cote > 0 else "d"
        sc.voir(p, t, [(f + .15, co.a_(s + 2)), (f + 2.8, u + r @ np.array([.30, -.06 * cote, 1.2])), (f + 26.9, np.array([-140, 60., 0])), (f + 29.9, u + r @ np.array([.30, -.06 * cote, 1.2]))])
        M = boussole(p, t, f, taille, objets, k, cote)
        p[nom] = fondre(p[nom], {"p": M[:, 3] - M[:, 2] * .023 - r @ np.array([.031, -.006 * cote, 0]), "doigts": r @ np.array([.72, .30 * cote, .12]), "paume": M[:, 2], "coude": r @ np.array([-.3, -cote, -.6])}, k)
        p["main_" + nom] = ("corde", "coupe", k)
    return p, objets


# ---- le héros et Vadrille
# De la corde à la rambarde, sans passer à travers une corde, quelqu'un ou le treuil : chacun longe la sienne jusqu'à son bout,
# enjambe ce qui en traîne, descend devant les musiciens, puis passe entre le violon et le treuil et tourne derrière lui.
ROUTE = [(-129.45, 3.3), (-129.45, 8.2), (-128.9, 9.05), (-127.5, 9.1), (-126.9, 10.9), (-126.5, 13.3)]
TOUR = {"kwang": ({"héros": [(-132.3, -.75), (-130.6, -.5), (-129.6, 1.0)], "Vadrille": [(-133.2, 2.3), (-131.2, 2.5)]}, 0),      # puis à partir de quel point de la route
        "yin": ({"héros": [(-131.6, 5.55), (-130.3, 5.6)], "Vadrille": [(-133.0, 7.25), (-131.4, 7.3), (-130.2, 7.3)]}, 1),
        "voyageur": ({"héros": [(-131.8, 8.4), (-130.5, 8.45)], "Vadrille": [(-133.5, 9.64), (-132.0, 9.64), (-131.0, 9.35), (-130.3, 9.1)]}, 2)}
ALLURE = 1.62               # m/s : ils se dépêchent, sans courir


def trajet(sc, qui, depart, arrivee, fin):
    """Le chemin de sa place sur la corde à la rambarde, et l'heure où il part pour y être à « fin »."""
    tours, rang = TOUR[sc.suivi]
    pts = np.array([depart[:2], *tours[qui], *ROUTE[rang:], arrivee[:2]], float)
    return pts, max(33.2, fin - float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()) / ALLURE)


def marcher(sc, p, t, chemin, t0, t1, pas_=.68):
    """Un trajet à pied : la place, le cap et les deux pieds qui se posent vraiment."""
    pts = np.array(chemin, float)
    lg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    n = max(2, round(lg[-1] / pas_))

    def ou(s):
        s = np.clip(s, 0, lg[-1])
        q = np.array([np.interp(s, lg, pts[:, k]) for k in range(2)])
        a, b = (np.array([np.interp(np.clip(s + e, 0, lg[-1]), lg, pts[:, k]) for k in range(2)]) for e in (-.5, .5))
        return q, b - a

    u = np.clip((t - t0) / (t1 - t0), 0, 1)
    k = u * n
    s = lg[-1] * u
    q, d = ou(s)
    cap = lacet(np.array([*d, 0]))
    p["ici"] = np.array([*q, float(np.mean([sc.lieu.sol(q[1] + e) for e in (-.3, -.15, 0, .15, .3)]))])      # le pas du dallage se franchit en une enjambée
    p["cap"] = cap
    r = rz(cap)
    i = int(k)
    x = k - i
    for nom, c, pair in (("pied_d", 1, 0), ("pied_g", -1, 1)):
        if i % 2 == pair:             # ce pied-ci vole
            a, b, vol = max(i - .5, 0), min(i + 1.5, n), doux(x)
        else:
            a = b = min(i + .5, n) if i else 0
            vol = 0
        sa, sb = lg[-1] * a / n, lg[-1] * b / n
        qa, qb = ou(sa)[0], ou(sb)[0]
        ca, cb = lacet(np.array([*ou(sa)[1], 0])), lacet(np.array([*ou(sb)[1], 0]))
        la = ca + ((cb - ca + 180) % 360 - 180) * vol
        m = np.array([*(qa + (qb - qa) * vol), .10 * math.sin(math.pi * vol)]) + rz(la) @ np.array([.10, c * .085, 0])
        m[2] += float(sc.lieu.sol(m[1]))
        recule = np.clip((k - b + .5) if vol == 0 else 0, 0, 1)
        p[nom] = {"p": m, "cap": la + c * 6, "talon": 34 * max(0, recule - .35) / .65 if vol == 0 else 30 * (1 - vol) ** 2}
    p["bassin"] = p["bassin"] + np.array([.03, .025 * math.sin(math.pi * k) * (1 if i % 2 else 1), -.035 + .022 * math.cos(2 * math.pi * x)])
    p["tour"] = p["tour"] + np.array([6 * math.cos(math.pi * k), 2, 0])
    p["buste"] = p["buste"] + np.array([-7 * math.cos(math.pi * k), 4, 0])
    p["ballant"] = (16 * math.cos(math.pi * k), 0)
    p["_sol"] = p["ici"].copy()
    return p


def lanterne_main(p, nom, ou, r, c):
    """Une lanterne portée par son anse : la main en crochet, la lanterne pend."""
    p[nom] = {"p": ou, "doigts": r @ np.array([.25, -c * .15, -1]), "paume": r @ np.array([-.2, -c, 0]), "coude": r @ np.array([-.6, c * .7, -.6])}
    p["main_" + nom] = "anse"


BRAS_TENU = np.array([.06, .55, 1.50])     # où la manche est tenue, depuis les pieds du héros : devant, à gauche, en haut


def heros(sc, t, g, s, cote):
    co = sc.cordes[sc.suivi]
    f = sc.fin
    place = sc.r["rambarde"]
    if t < 33.2:
        p, o = tireur(sc, t, g, sc.suivi, s, 2, cote, False)
        k = 1 - rampe(t, 6.6, 7.4)     # les trois mains serrées l'une contre l'autre
        for nom, q in (("g", 1.855), ("d", 1.74)):
            p[nom] = fondre(p[nom], prise(co, q, -1 if nom == "g" else 1, rz(p["cap"])), k)
        o["lanterne"] = ("ceinture", "lanterne_perluise")
        p["_bretteur"] = 1
        return p, o
    depart = co.e + co.a * s + co.cote * cote * .27
    if t < 46.0:
        p = sc.vie(t, g, depart, 180, False)
        chemin, part = trajet(sc, "héros", depart, place + [.02, 0, 0], 45.6)
        marcher(sc, p, t, chemin, part, 45.6)
        k = rampe(t, 44.9, 45.9)
        if k > 0:
            p["cap"] = p["cap"] + ((180 - p["cap"] + 180) % 360 - 180) * k
            p = {**p, "pied_d": None, "pied_g": None} if k >= 1 else p
        r = rz(p["cap"])
        lanterne_main(p, "d", p["ici"] + r @ np.array([.10, .30, .80]), r, 1)
        sc.voir(p, t, [(0, sc.voile(33)), (35, p["ici"] + r @ np.array([3, 0, 1.4])), (40, sc.voile(40)), (43, p["ici"] + r @ np.array([2, -.5, 1.3]))])
        return p, {"lanterne": ("d", "lanterne_perluise")}
    p = sc.vie(t, g, place, 180, False)
    r = rz(180)
    G, D = np.array([0., 1., 0]), np.array([0., -1., 0])       # sa gauche est au sud, du côté de l'eau
    force = rampe(t, 53.6, 55.4) * (t < f)
    tire = force * (1 + .25 * math.sin(t * 2.3) * math.sin(t * .9))
    p["tour"] = p["tour"] + np.array([0, 0, 2.2 * tire])        # il fait contrepoids
    p["buste"] = p["buste"] + np.array([0, 0, 5.5 * tire])
    p["bassin"] = p["bassin"] + np.array([0, .035 * tire, -.012 * tire])
    sc.trebuche(p, t, g, .62, mains=False)
    sc.pieds(p, .05, .03)
    u = p["ici"]
    # la main droite porte la lanterne de Perluise ; à la fin, les deux montent sous les yeux
    vue = rampe(t, 99.6, 101.6)
    bas = u + r @ np.array([.12, .30, .82])
    lanterne_main(p, "d", bas + (u + r @ np.array([.40, .15, 1.16]) - bas) * vue, r, 1)
    o = {"lanterne": ("d", "lanterne_perluise")}
    # la main gauche
    attente = {"p": u + r @ np.array([.10, -.26, .80]), "doigts": r @ np.array([.2, 0, -1]), "paume": r @ np.array([0, 1, 0]), "coude": r @ np.array([-.8, -.5, 0])}
    offre = {"p": u + r @ np.array([.40, -.15, 1.03]), "doigts": r @ np.array([.85, .15, .1]), "paume": r @ np.array([0, .1, 1]), "coude": r @ np.array([-.4, -.9, -.6])}
    tenue = {"p": u + r @ np.array([.20, -.62, 1.44]) + np.array([0, .03, .02]) * tire, "doigts": unit(r @ np.array([.35, -.75, .1])), "paume": r @ np.array([.1, .15, 1]), "coude": r @ np.array([-.5, -.2, -.9])}
    allege = {"p": u + r @ np.array([.24, -.56, 1.60]), "doigts": unit(r @ np.array([.45, -.65, .25])), "paume": r @ np.array([0, .15, 1]), "coude": r @ np.array([-.5, -.3, -.9])}
    retombe = {"p": u + r @ np.array([.30, -.27, 1.08]), "doigts": r @ np.array([.85, .05, .05]), "paume": r @ np.array([0, .1, 1]), "coude": r @ np.array([-.4, -.9, -.6])}
    yeux = {"p": u + r @ np.array([.42, -.14, 1.16]), "doigts": r @ np.array([.85, .2, .1]), "paume": r @ np.array([0, .05, 1]), "coude": r @ np.array([-.4, -.9, -.6])}
    q = fondre(attente, offre, rampe(t, 47.6, 48.9))
    q = fondre(q, tenue, rampe(t, 52.6, 55.2))
    q = fondre(q, allege, rampe(t, f + .04, f + .55))          # plus rien ne tire : le bras monte tout seul
    q = fondre(q, retombe, rampe(t, f + 2.2, f + 6.0))
    q = fondre(q, yeux, vue)
    p["g"] = q
    p["main_g"] = ("ouverte", "verre", rampe(t, 50.3, 51.4))
    if t > 49.6:
        o["graine"] = ("g", "lanterne_graine")
    vad = place + np.array([.0, 1.35, 1.9])
    mains_ = u + r @ np.array([.42, 0, 1.12])
    sc.voir(p, t, [(0, sc.voile(46)), (47.4, place + np.array([-.55, .55, 1.5])), (49.4, offre["p"]), (52.2, place + np.array([-.3, .9, 1.7])), (56.3, sc.voile(56, .4)), (62, vad), (66, sc.voile(60)), (71.6, vad), (74.6, sc.voile(60, .4)),
                   (80.12, u + r @ np.array([1.2, 0, .1])), (81.8, sc.voile(82, .6)), (90.6, u + r @ np.array([5, .5, 1.2])), (93.9, sc.r["seuillan"] + HAUT * 1.5), (97.0, sc.voile(97, .6)), (99.5, mains_ + r @ np.array([0, -.2, 0])), (102.1, mains_ + r @ np.array([0, .16, -.05])), (103.1, mains_ + r @ np.array([0, -.15, 0]))])
    return p, o


def vadrille(sc, t, g, s, cote):
    """Vadrille tient la manche jusqu'à la dernière seconde. Après, ce rôle n'existe plus."""
    co = sc.cordes[sc.suivi]
    place = sc.r["rambarde"]
    if t < 33.2:
        p, o = tireur(sc, t, g, sc.suivi, s, 1, cote, False)
        tete = co.e + co.a * (s - 1.1) + HAUT * 1.5
        k = 1 - rampe(t, 6.6, 7.4)
        p["g"] = fondre(p["g"], prise(co, 1.99, -1, rz(p["cap"])), k)
        if 3.8 < t < 8:                # se retourne, sourcils levés : prêt ?
            k = cloche(t, 4.3, 4.9, 6.6, 7.3)
            p["buste"] = p["buste"] + np.array([-cote * 24 * k, 0, 0]) * -1
            p["sourcils"] = k
            sc.voir(p, t, [(0, co.a_(s + 2)), (4.25, tete), (6.9, co.a_(s + 1.5))])
        if 21.4 < t < 24:              # lit son nom, et sourit
            nom = sc.voile(t, .9)
            sc.voir(p, t, [(0, co.a_(s + 2)), (21.5, nom + [0, 1.5, 0]), (22.3, nom), (22.9, nom + [0, -1.5, 0]), (23.5, nom)])
            p["sourire"] = rampe(t, 22.7, 23.4)
        return p, o
    depart = co.e + co.a * s + co.cote * cote * .27
    if t < 46.0:
        p = sc.vie(t, g, depart, 180, False)
        chemin, part = trajet(sc, "Vadrille", depart, place + [-.62, .40, 0], 45.2)
        marcher(sc, p, t, chemin, part, 45.2)
        r = rz(p["cap"])
        p["g"] = {"p": p["ici"] + r @ np.array([.28, -.16, 1.12]), "pouce": r @ np.array([0, 0, 1]), "paume": r @ np.array([-.3, 1, 0]), "coude": r @ np.array([-.5, -.8, -.6])}
        p["main_g"] = "verre"
        sc.voir(p, t, [(0, sc.voile(33)), (36, p["ici"] + r @ np.array([3, 1, 1.4])), (41, sc.voile(41))])
        return p, {"papier": ("g", "papier")}
    # à la rambarde : donne la graine, prend la manche, grimpe, se penche au-dessus de l'eau
    bar = place + np.array([.05, .87, .525])             # le pied sur la lisse du bas, le genou contre celle du haut
    sol = place + np.array([-.62, .40, 0])
    k1, k2 = rampe(t, 53.0, 53.8), rampe(t, 53.2, 54.3)
    monte = np.array([rampe(t, 53.0, 54.0), rampe(t, 53.9, 55.2), rampe(t, 53.1, 54.4)])      # d'abord hors du poteau, puis plus haut que la lisse, ensuite seulement par-dessus
    penche = rampe(t, 54.8, 56.0) * (1 + .10 * math.sin(t * 2.3) * math.sin(t * .9))
    cap = suite(t, [(45.2, 20.), (46.5, 15.), (53.2, 15.), (54.8, 92.)]).item()
    p = sc.vie(t, g, sol + (bar + np.array([0, -.235, 0]) - sol) * monte, cap, False)
    p["_sol"] = p["ici"].copy()
    r = rz(cap)
    for nom, c, k, d in (("pied_d", 1, k2, -.16), ("pied_g", -1, k1, .16)):
        a = sol + r @ np.array([.045, c * .11, 0])
        b = bar + np.array([d, 0, 0])
        p[nom] = {"p": a + (b - a) * k + HAUT * .16 * math.sin(math.pi * k), "cap": cap}
    p["bassin"] = p["bassin"] + np.array([.10, 0, -.02]) * penche
    p["tour"] = p["tour"] + np.array([0, 9 * penche, 0])
    p["buste"] = p["buste"] + np.array([10 * penche, 25 * penche, 0])
    h = place
    rh = rz(180)
    paume_h = h + rh @ np.array([.40, -.15, 1.03])
    # la main droite : apporte la lanterne-graine, referme les doigts du héros, puis prend la manche
    donne = {"p": paume_h + np.array([-.10, .02, .075]), "doigts": np.array([.95, -.1, -.15]), "paume": np.array([0, .1, -1.]), "coude": r @ np.array([-.4, .8, -.5])}
    poche = {"p": p["ici"] + r @ np.array([.26, .10, 1.00]), "doigts": r @ np.array([.4, -.2, -.8]), "paume": r @ np.array([-.3, -1, 0]), "coude": r @ np.array([-.6, .6, -.6])}
    manche = {"p": h + rh @ np.array([.14, -.52, 1.44]) + np.array([0, 0, .035]), "doigts": np.array([-.25, -.85, -.35]), "paume": np.array([0, .1, -1.]), "coude": np.array([.3, .2, 1.])}
    q = fondre(poche, donne, rampe(t, 48.2, 49.5))
    q = fondre(q, manche, rampe(t, 51.9, 52.8))
    p["d"] = q
    p["main_d"] = ("pince", "corde", rampe(t, 52.3, 52.9)) if t > 51.4 else ("pince", "paume", rampe(t, 50.4, 51.0))
    p["g"] = {"p": p["ici"] + r @ (np.array([.26, -.22, 1.12]) + np.array([.10, -.32, .30]) * penche), "pouce": HAUT, "paume": r @ np.array([-.3, 1, 0]), "coude": r @ np.array([-.2, -1, -.5])}
    p["main_g"] = "verre"
    visage = h + HAUT * 1.55
    sc.voir(p, t, [(0, visage), (48.3, paume_h), (51.2, visage), (52.5, bar), (55.3, sc.voile(56, .6)), (61, visage), (63, sc.voile(60, .7)), (71.8, visage), (73.6, sc.voile(60, .5))])
    p["sourire"] = .7
    sc.parle(p, t, "l10")
    o = {"papier": ("g", "papier")}
    if 47.8 < t <= 49.6:
        o["graine"] = ("d", "lanterne_graine")
    return p, o


# ---- qui joue quoi
def distribution(sc):
    """nom du rôle → (corps, fonction, instant où il cesse d'être là). Les corps sont décrits dans apercu/corps_arrivee.py."""
    R, r = {}, sc.r
    fin = {d["nom"]: sc.f["disparus"]["instant"] for d in sc.f["disparus"]["qui"]}

    def role(nom, corps, f, *a):
        R[nom] = (corps, lambda t, _f=f, _a=a: _f(sc, t, *_a), fin.get(nom))

    def regarde(nom, corps, g, q):
        role(nom, corps, foule.spectateur, g, q)
        R[nom][1].debout = lambda t: foule.debout(sc, t, g, q)      # son corps sans ses bras : ce que ses voisins ont besoin de savoir
        R[nom][1].place = q["lieu"]

    graine = iter(np.arange(1, 200) * 1.618)
    tailles = {"kwang": 1.12, "yin": 1., "voyageur": 1.03}
    noms = {"kwang": "Toumandre", "yin": "Voltebrise", "voyageur": "Arpemonde"}
    for voie in ("kwang", "yin", "voyageur"):
        suivi = voie == sc.suivi
        role(noms[voie], noms[voie], guide, next(graine), voie, 1.28 if suivi else 1.45, -1, tailles[voie])
        if suivi:
            role("héros", "héros", heros, next(graine), 1.5, 1)
            role("Vadrille", "Vadrille", vadrille, next(graine), 2.10, -1)
        for k, s in enumerate((4.2, 5.05, 5.9, 6.75) if suivi else (3.05, 3.9, 4.75, 5.6)):
            nom = "Fournaubin" if voie == "kwang" and k == 1 else f"équipier {voie} {k + 1}"
            role(nom, "Fournaubin" if nom == "Fournaubin" else f"foule {(k * 3 + len(voie)) % 12}", fournaubin if nom == "Fournaubin" else tireur, next(graine), voie, s, k + 1, 1 if k % 2 == 0 else -1)
    for quoi, y, corps in (("caisse", -2.25, "foule 2"), ("luth", -1.10, "foule 7"), ("flute", 0., "foule 4"), ("tambour", 1.10, "foule 9"), ("violon", r["violon"][1] - r["musiciens"][1], "Tardemain")):
        role("Tardemain" if quoi == "violon" else f"musicien {quoi}", corps, musicien, next(graine), r["musiciens"] + [0, y, 0], 180, quoi)
    for i, (x, y) in enumerate(((-.30, -.28), (.34, -.36), (.42, .34), (-.34, .40))):
        role(f"enfant {i + 1}", f"enfant {i + 1}", enfant, next(graine), r["treuil"] + [x, y, 0], 180 + 14 * (i - 1.5), i)
    role("Seuillan", "Seuillan", seuillan, next(graine), r["seuillan"], 180)
    role("Faufiline", "Faufiline", faufiline, next(graine), r["faufiline"], 190)
    c = r["comptoir"]
    role("Versatout", "Versatout", versatout, next(graine), c + [.55, 0, 0], 180)
    regarde("Renversine", "Renversine", next(graine), {"lieu": c + [.72, -1.2, 0], "cap": 176, "oreen": True, "geste": "verre"})
    for i, (x, y) in enumerate(((-.78, -.85), (-.86, .75), (-.95, 1.5))):
        role(f"client {i + 1}", f"foule {(3 * i + 1) % 12}", client, next(graine), c + [x, y, 0], lacet(np.array([1.3, -y * .8, 0])), i)
    m = r["marmite"]
    role("Écuelline", "Écuelline", ecuelline, next(graine), m + [-.49, .30, 0], lacet(np.array([.60, -.36, 0])))
    for i, az in enumerate((-152, -104, -42, 25, 64, 106)):      # vue du héros, l'étal de l'herboriste cache toute la marmite : la place d'Écuelline se vide sans qu'on le voie
        d = np.array([math.cos(math.radians(az)), math.sin(math.radians(az)), 0])
        role(f"bol {i + 1}", f"foule {(3, 8, 1, 0, 11, 4)[i]}", bol_tendu, next(graine), m + d * 1.02, az + 180, i)
    q = r["registre"]
    role("Perluise", "Perluise", perluise, next(graine), q + [-.22, -.52, 0], 90)
    role("Indélébelle", "Indélébelle", indelebelle, next(graine), q + [.42, -.62, 0], 112)
    li = r["lisse"] * [1, 1, 0]                       # elles sont à bord du Passe-Houle, amarré : de l'autre côté de la lisse
    role("Contrelise", "Contrelise", lisse, next(graine), li + [-.38, .58, 0], -82, 0)
    role("Bastingale", "Bastingale", lisse, next(graine), li + [.42, .58, 0], -98, 1)
    role("Lampyrelle", "Lampyrelle", lampyrelle, next(graine), r["lampyrelle"], -148)
    for nom, corps, q in foule.place(sc.lieu):
        regarde(nom, corps, next(graine), q)
    role("petite", "enfant 5", foule.perchee, next(graine), "foule 10")
    return R


def fournaubin(sc, t, g, voie, s, rang, cote):
    """Il tire en riant, sans son manteau, et fait signe à Seuillan d'une main."""
    p, o = tireur(sc, t, g, voie, s, rang, cote)
    r = rz(p["cap"])
    k = cloche(t, 65.7, 66.2, 67.6, 68.2)
    ami = sc.r["seuillan"] + HAUT * 1.5
    if k > 0:
        nom, c = ("g", -1)
        a = math.sin(2 * math.pi * 2.1 * t)
        v = unit((ami - p["ici"]) * [1, 1, 0])
        p[nom] = fondre(p[nom], {"p": p["ici"] + r @ np.array([.05, c * .42, 1.78]) + np.cross(HAUT, v) * .09 * a, "doigts": HAUT + np.cross(HAUT, v) * .35 * a, "paume": v, "coude": r @ np.array([0, c, -.6])}, k)
        p["main_" + nom] = ("corde", "ouverte", k)
        p["buste"] = p["buste"] + np.array([-26 * k, 0, 0])
    sc.voir(p, t, [(0, sc.cordes[voie].a_(s + 2)), (17.6, ami), (19.4, sc.voile(20)), (24, sc.voile(30)), (36.5, ami), (40, sc.voile(40)), (65.7, ami), (68.2, sc.voile(60)), (76.5, ami), (78.5, sc.voile(60))])
    p["sourire"] = max(cloche(t, 17.8, 18.2, 20, 21), k)
    return p, o
