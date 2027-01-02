"""Le semis d'Ostrelle : où pousse chaque plante, dans la ville et sur les flancs du Titan.

    semer(champ, plan) -> [(actif, (x, y, z), lacet en degrés, échelle, '#RRVVBB'), ...]

`plan` est l'élément Ostrelle de `villes.json`. `champ(x, y) -> (z, normale)` donne la carapace hors de la ville ; il peut
accepter des tableaux ou seulement des nombres, et rendre None ou NaN là où il n'y a plus de carapace. Tout ce qui sort est
dans le repère de Blender : x vers la tête, y vers bâbord, origine au centre de la grand-place, lacet autour de z, une
façade à lacet nul regarde -Y. En ville z est celui du plan (0, ou 12 sur la terrasse) ; sur les flancs, celui de `champ`.

La ville est lue en champs de distance : ce qui est interdit (rues, parvis, seuils, guichets, terrains, rive, rampes) et ce
qui est déjà pris. Une plante n'est posée que là où toute son emprise tient. Les sentiers et les carrés de potager sont ceux
du paveur (`sol.py`) : les pas japonais restent dégagés, les légumes poussent dans la terre retournée. Une fois haies et buissons
en place, on refait le tour des portes : s'il le faut, on en retire quelques-uns pour que toutes restent accessibles à pied.

Les flancs sont lus en relief : la forêt tient les replats et les coutures entre les écailles, où la terre s'accumule ; les
dômes restent nus ; une pente raide ne porte rien. Un arbre à l'abri d'une écaille monte, un arbre au vent se couche. Chaque pied
est descendu jusqu'à ce que le sol le touche tout autour ; là où cela ne suffit pas, rien ne pousse.

Chaque espèce a son propre tirage : en retoucher une ne déplace pas les autres.
"""
from __future__ import annotations

from functools import lru_cache
import json
import math
import warnings

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

from .sol_plan import RIVE, Plan, distance_rectangle

TAU = 2 * math.pi
GRAINE = 1207

# Encombrement des houppiers à l'échelle 1 : centre (x, y) et rayon, mesurés sur les actifs.
HOUPPIERS = {"SM_AEL_Erable_A": (0.3, -0.4, 4.5), "SM_AEL_Erable_B": (-1.8, -0.2, 4.4), "SM_AEL_Erable_C": (-0.1, -0.1, 4.5), "SM_AEL_Erable_D": (-0.2, -0.1, 2.5)}
ERABLES = tuple(HOUPPIERS)
ROUGES = ("#FFFFFF", "#FFFFFF", "#FFF2DC", "#F6DAD4", "#FFE8D2", "#E8C8C4")        # la teinte se multiplie : elle ne fait qu'assombrir
VERTS = ("#FFFFFF", "#F2F6E4", "#E4EEDC", "#FFF8DC", "#DCE8E0")
SOMBRES = ("#FFFFFF", "#E2ECEC", "#C6D8D8", "#F4F0CC", "#B4C8C0", "#E6EEC8", "#D8D4B4")        # du bleu d'ombre à l'olive
MOUSSES = ("#FFFFFF", "#ECF2D4", "#DCE8CC", "#FFF4CC")
CORPS = 0.50                                  # un promeneur : son rayon, un peu compté large
CORNICHE = 0.66                               # les lianes de la terrasse pendent à cette distance du nu du mur : la corniche déborde de 0,48 m, les contreforts de 0,79
# Les maisons sont modelées sur 9 x 7,75 m, et leurs murs du bas sont en retrait : du centre au nu des côtés et du dos, mesuré par
# rayons sur maisons_*.py. A, C et F n'ont pas de lierre au dos : retraits, fenêtres, côtes du Titan.
EMPRISE = (9.0, 7.75)
COTES = {"D2": 4.29}                          # partout ailleurs 4,40
BORNES = {"A2": (2.45, 3.2), "H2": (9.0, 2.3), "H3": (9.0, 2.3)}                       # où finit le mur de côté, en hauteur et vers la rue : caisse en retrait, porche d'angle
DOS = {"B2": 3.24, "B3": 3.24, "D2": 3.44, "D3": 3.29, "E2": 3.29, "E3": 3.29, "G2": 3.39, "G3": 3.39, "H2": 3.39, "H3": 3.39}
UNIQUES = ((8.54, 7.42), (8.16, 7.78), (9.29, 7.97), (9.19, 8.06), (8.86, 8.41))      # l'auberge, le comptoir, les logements, les guildes, la halle : leur emprise exacte (maisons_place.py)


# ------------------------------------------------------------------------------------------------ hasard, bruit, distances
def _alea(k: int):
    return np.random.default_rng((GRAINE, k))


def _bruit(P, maille, graine=0):
    """Bruit de valeur entre 0 et 1, fonction pure de la position."""
    q = np.asarray(P, float) / maille
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)

    def h(a, b):
        x = (a * 73856093) ^ (b * 19349663) ^ (graine * 83492791 + 9176)
        x = ((x ^ (x >> 13)) & 0x7FFFFFFF) * 1274126177 & 0x7FFFFFFF
        return ((x ^ (x >> 16)) & 0xFFFF) / 65535.0
    a, b, u, v = i[..., 0], i[..., 1], f[..., 0], f[..., 1]
    return (h(a, b) * (1 - u) + h(a + 1, b) * u) * (1 - v) + (h(a, b + 1) * (1 - u) + h(a + 1, b + 1) * u) * v


def _nuage(P, maille, graine=0):
    return 0.58 * _bruit(P, maille, graine) + 0.28 * _bruit(P, maille * 0.47, graine + 1) + 0.14 * _bruit(P, maille * 0.21, graine + 2)


def _doux(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def poisson(alea, P, r):
    """Disque de Poisson parmi des points proposés : les indices gardés. `r` est un rayon, ou un rayon par point ; deux
    points gardés sont toujours plus éloignés que le plus petit de leurs deux rayons."""
    P = np.asarray(P, float).reshape(-1, 2)
    if not len(P):
        return np.zeros(0, int)
    voisins = cKDTree(P).query_ball_point(P, r)
    libre, garde = np.ones(len(P), bool), []
    for i in alea.permutation(len(P)):
        if libre[i]:
            garde.append(i)
            libre[voisins[i]] = False
    return np.sort(np.array(garde, int))


def _trame(alea, x0, x1, y0, y1, pas):
    """Une grille tremblée : les candidats du disque de Poisson."""
    X, Y = np.meshgrid(np.arange(x0, x1, pas), np.arange(y0, y1, pas), indexing="ij")
    P = np.stack([X.ravel(), Y.ravel()], 1)
    return P + alea.uniform(0, pas, P.shape)


def _raffiner(q, pas):
    q = np.asarray(q, float)
    out = [q[:1]]
    for a, b in zip(q[:-1], q[1:]):
        n = max(1, int(math.ceil(np.hypot(*(b - a)) / pas)))
        out.append(a + (b - a) * (np.arange(1, n + 1) / n)[:, None])
    return np.vstack(out)


class Recolte(list):
    """La liste rendue, arrondie au millimètre pour que deux semis donnent le même octet."""

    def poser(self, actif, P, z, lacet=0.0, echelle=1.0, teinte="#FFFFFF"):
        self.append((actif, (round(float(P[0]), 3), round(float(P[1]), 3), round(float(z), 3)), round((float(lacet) + 180) % 360 - 180, 1), round(float(echelle), 3), teinte))

    def lot(self, actif, P, z, lacets, echelles, teintes):
        for p, h, a, e, t in zip(P, z, lacets, echelles, teintes):
            self.poser(actif, p, h, a, e, t)


def _tirer(alea, choix, n, poids=None):
    return [choix[i] for i in alea.choice(len(choix), n, p=poids)]


# ------------------------------------------------------------------------------------------------ la ville
@lru_cache(maxsize=2)
def _jardins_du_paveur(cle: str):
    """Les sentiers, les carrés et les clairières de `sol.py`, si c'est bien ce plan qu'il a pavé."""
    try:
        from .sol import releve
        r = releve()
        if json.dumps(r.p.ville, sort_keys=True) == cle:
            return [np.asarray(s, float) for s in r.sentiers], [(np.asarray(c, float), float(l), float(w)) for c, l, w in r.potagers], [np.asarray(c, float) for c in r.centres]
        cause = "le sol pavé est celui d'un autre plan"
    except (ImportError, AttributeError, OSError) as e:
        cause = f"{type(e).__name__} : {e}"
    warnings.warn(f"semis sans les jardins du paveur ({cause}) : ni sentiers dégagés, ni carrés de potager")
    return [], [], []


def _genres(plan: dict):
    """Le genre de chaque maison, de A2 à H3, selon la règle de `maisons.choisir` : de lui dépendent ses murs et sa porte de service.
    Rien ("") pour les cinq de la grand-place, refaites sur mesure."""
    out = []
    for q in (q for q in plan["pieces"] if q["part"] == "house"):
        l, p, h = q["size_m"]
        unique = math.hypot(*q["p"][:2]) < 60 and any(abs(l - a) + abs(p - b) < 0.011 for a, b in UNIQUES)
        out.append("" if unique else "ABCDEFGH"[q.get("variant", 0) // 2 % 8] + ("2" if h < 7.75 else "3"))
    return out


def assise(parcelle):
    """Une maison sur sa parcelle : son centre et ses deux échelles. L'échelle est celle de `maisons.choisir`, bornée à 5 % ; la façade
    reste sur la rue, l'écart se perd côté jardin. À reprendre tel quel à l'assemblage : le lierre compte dessus."""
    kx, ky = (min(1.05, max(0.95, a / b)) for a, b in zip((parcelle.l, parcelle.p), EMPRISE))
    return parcelle.c + parcelle.devant * (parcelle.p - EMPRISE[1] * ky) / 2, kx, ky


class Interdits:
    """Le plan en champs de distance signée, au demi-mètre : ce qu'une plante ne touche jamais. Ne change pas pendant le semis."""

    PAS = 0.5

    def __init__(self, plan: dict):
        self.p = p = Plan(plan)
        hx, hy = plan["half_m"]
        self.x0, self.y0 = -hx - 6.0, -hy - 6.0
        X, Y = np.meshgrid(np.arange(self.x0, hx + 6.01, self.PAS), np.arange(self.y0, hy + 6.01, self.PAS), indexing="ij")
        G = self.G = np.stack([X, Y], -1)
        x1, y1 = p.terrasse[1], p.terrasse[3]
        haut = p.en_haut(G)
        pied = np.where(haut, 99.0, np.hypot(np.maximum(G[..., 0] - x1, 0), np.maximum(np.abs(G[..., 1]) - y1, 0)))      # du mur de la terrasse, vu d'en bas
        bord = np.where(haut, np.minimum(x1 - G[..., 0], y1 - np.abs(G[..., 1])), 99.0)                                     # de sa corniche, vue d'en haut
        rampes = np.full(G.shape[:2], 99.0)
        for a, b, l, _ in p.rampes:
            c, d = (a + b) / 2, a - b
            rampes = np.minimum(rampes, distance_rectangle(G, c, np.hypot(*d) + 9.0, l + 4.0, math.atan2(d[1], d[0])))
        quais = np.minimum(np.hypot(G[..., 0], G[..., 1] + 150) - 16, np.hypot(G[..., 0] + 30, G[..., 1] - 150) - 12)
        monuments = np.min([np.hypot(*np.moveaxis(G - c, -1, 0)) - r - 2.0 for c, r in p.monuments], 0)
        self.trottoir = p.trottoir(G)                                                                                       # négatif sur une rue, une place, un parvis
        self.passage = np.minimum.reduce([self.trottoir, p.rive(G) - RIVE - 0.2, pied - 2.7, bord - 2.4, rampes, quais, monuments])
        genres = _genres(plan)
        self.murs = self._rectangles([(h.c, h.l, h.p, h.angle) for h in p.maisons] + [(c, EMPRISE[0] * kx, EMPRISE[1] * ky, h.angle) for h, g in zip(p.maisons, genres) if g for c, kx, ky in [assise(h)]])
        objets = self._rectangles([(np.array([q["p"][0], -q["p"][1]], float), max(q["size_m"][0], 0.1), max(q["size_m"][1], 0.1), -math.radians(q["yaw_deg"])) for q in p.pieces])
        rampe = np.min([distance_rectangle(G, (a + b) / 2, np.hypot(*(a - b)) + 2.0, l, math.atan2(*(a - b)[::-1])) for a, b, l, _ in p.rampes] or [np.full(G.shape[:2], 99.0)], 0)
        self.dur = np.minimum.reduce([self.murs, objets, np.where(rampe < 0, 99.0, np.minimum(pied, bord)), p.rive(G)])         # ce qui arrête un promeneur, plantes non comprises
        gardes = [(h.seuil + h.devant * 1.6, 2.4, 3.2, h.angle) for h in p.maisons]                                        # devant chaque porte
        gardes += [(h.c - h.devant * (h.p / 2 + 0.85) - h.droite * {"2": 1.25, "3": -1.25, "": 0.0}[g[1:]], 2.9 if g else h.l, 1.9, h.angle) for h, g in zip(p.maisons, genres)]      # derrière, la porte de service
        gardes += [(t.c + t.devant * 1.5, t.l + 2.0, t.p + 5.0, t.angle) for t in p.terrains]
        gardes += [(g.c + g.devant * 1.4, 8.0, 6.6, g.angle) for g in p.guichets]
        for q in p.pieces:
            m, l, w = np.array([q["p"][0], -q["p"][1]], float), q["size_m"][0], q["size_m"][1]
            a = -math.radians(q["yaw_deg"])
            if q["part"] == "bench":                                                                                       # on s'assoit : deux mètres libres devant
                gardes.append((m + 0.8 * np.array([math.sin(a), -math.cos(a)]), l + 0.8, w + 2.4, a))
            else:
                gardes.append((m, max(l, 0.4) + 1.2, max(w, 0.4) + 1.2, a))
        self.gardes = self._rectangles(gardes)
        self.libre = np.minimum.reduce([self.passage, self.murs, self.gardes])

    def _rectangles(self, liste, portee=8.0):
        """Distance signée au plus proche des rectangles (centre, longueur, profondeur, angle), bornée à `portee`."""
        out = np.full(self.G.shape[:2], portee)
        for c, l, w, a in liste:
            r = math.hypot(l, w) / 2 + portee
            i0, j0 = np.maximum(((np.asarray(c) - r - (self.x0, self.y0)) / self.PAS).astype(int), 0)
            i1, j1 = ((np.asarray(c) + r - (self.x0, self.y0)) / self.PAS).astype(int) + 2
            out[i0:i1, j0:j1] = np.minimum(out[i0:i1, j0:j1], distance_rectangle(self.G[i0:i1, j0:j1], np.asarray(c, float), l, w, a))
        return out


@lru_cache(maxsize=2)
def _interdits(cle: str) -> Interdits:
    return Interdits(json.loads(cle))


def _emprise(P, c, l, w, angle):
    """Distance signée à un disque (rayon `l`, pas de `w`) ou à un rectangle."""
    return np.hypot(P[..., 0] - c[0], P[..., 1] - c[1]) - l if w is None else distance_rectangle(P, c, l, w, angle)


class Ville:
    """Le jardinier au travail : les interdits du plan, les jardins du paveur, et ce qui est déjà pris."""

    FIN = 0.25

    def __init__(self, plan: dict):
        cle = json.dumps(plan, sort_keys=True)
        f = self.fixe = _interdits(cle)
        self.plan, self.p, self.PAS, self.x0, self.y0 = plan, f.p, f.PAS, f.x0, f.y0
        self.trottoir, self.passage, self.murs, self.gardes, self.libre = f.trottoir, f.passage, f.murs, f.gardes, f.libre
        self.sentiers, self.carres, self.clairieres = _jardins_du_paveur(cle)
        # Ce qui pousse déjà, au quart de mètre.
        n = [int((s - 1) * self.PAS / self.FIN) + 1 for s in f.libre.shape]
        self.pris, self.prises, self.mobiles = np.full(n, 99.0), [], []                                                    # `mobiles` : ce qu'on peut retirer, (rang dans la récolte, première prise, combien)
        self._pas = cKDTree(np.vstack([_raffiner(s, 0.2) for s in self.sentiers])) if self.sentiers else None
        self.troncs = np.array([[t["p"][0], -t["p"][1]] for t in plan["trees"]], float).reshape(-1, 2)
        self.tailles = np.array([t["scale"] for t in plan["trees"]], float)
        for c, e in zip(self.troncs, self.tailles):
            self.prendre(c, 0.40 * e, dur=True)
        self._arbres = cKDTree(self.troncs) if len(self.troncs) else None

    # ---------------------------------------------------------- champs
    def lire(self, champ, P):
        """Lecture bilinéaire d'un champ, au demi-mètre ou au quart de mètre selon sa taille. Un point, ou des points."""
        P = np.asarray(P, float)
        q = (P.reshape(-1, 2) - (self.x0, self.y0)) / (self.FIN if champ.shape == self.pris.shape else self.PAS)
        return ndimage.map_coordinates(champ, q.T, order=1, mode="nearest").reshape(P.shape[:-1])

    def sentier(self, P):
        P = np.asarray(P, float)
        return np.full(P.shape[:-1], 99.0) if self._pas is None else self._pas.query(P, workers=1)[0]

    def tronc(self, P):
        P = np.asarray(P, float)
        return np.full(P.shape[:-1], 99.0) if self._arbres is None else self._arbres.query(P, workers=1)[0]

    def z(self, P):
        return self.p.z(np.asarray(P, float))

    def prendre(self, c, l, w=None, angle=0.0, dur=False):
        """Réserve un disque (rayon `l`) ou un rectangle (l, w). `dur` : on s'y cogne."""
        self.prises.append((np.asarray(c, float), l, w, angle, dur))
        self._creuser(self.pris, *self.prises[-1][:4])

    def _creuser(self, champ, c, l, w, angle):
        r = (l if w is None else math.hypot(l, w) / 2) + 3.0
        i0, j0 = np.maximum(np.ceil((c - r - (self.x0, self.y0)) / self.FIN).astype(int), 0)
        i1, j1 = np.minimum(np.floor((c + r - (self.x0, self.y0)) / self.FIN).astype(int) + 1, self.pris.shape)
        if i1 <= i0 or j1 <= j0:
            return
        P = np.stack(np.meshgrid(self.x0 + np.arange(i0, i1) * self.FIN, self.y0 + np.arange(j0, j1) * self.FIN, indexing="ij"), -1)
        champ[i0:i1, j0:j1] = np.minimum(champ[i0:i1, j0:j1], _emprise(P, c, l, w, angle))

    @staticmethod
    def pourtour(c, l, w, angle, pas=0.4):
        n, m = max(1, int(math.ceil(l / pas))), max(1, int(math.ceil(w / pas)))
        s, t = np.linspace(-l / 2, l / 2, n + 1), np.linspace(-w / 2, w / 2, m + 1)
        q = np.concatenate([np.stack([s, 0 * s - w / 2], 1), np.stack([s, 0 * s + w / 2], 1), np.stack([0 * t - l / 2, t], 1), np.stack([0 * t + l / 2, t], 1), [[0.0, 0.0]]])
        ca, sa = math.cos(angle), math.sin(angle)
        return np.asarray(c, float) + q @ np.array([[ca, sa], [-sa, ca]])

    def tient(self, c, l, w, angle, interdit=0.1, jeu=0.2, sentier=0.9, tronc=0.8):
        """Toute l'emprise tient-elle ? Marges : aux interdits, à ce qui pousse, à l'axe des sentiers, aux troncs."""
        q = self.pourtour(c, l, w, angle)
        return bool(self.lire(self.libre, q).min() > interdit and self.lire(self.pris, q).min() > jeu and self.sentier(q).min() > sentier and self.tronc(q).min() > tronc)


def _erables(v: Ville, out: Recolte):
    """Les érables du plan, à leur place, leur lacet et leur échelle. Le port se choisit d'après la place : ce qui toucherait
    un mur est écarté, et l'arbre penché n'est pris que là où il se couche sous le vent de la marche (-X)."""
    a = _alea(1)
    precedents = []
    for t in v.plan["trees"]:
        c, z, e = np.array([t["p"][0], -t["p"][1]], float), float(t["p"][2]), float(t["scale"])
        lacet = -float(t["yaw_deg"])
        ca, sa = math.cos(math.radians(lacet)), math.sin(math.radians(lacet))
        notes = []
        for nom, (hx, hy, r) in HOUPPIERS.items():
            q = c + e * np.array([hx * ca - hy * sa, hx * sa + hy * ca])
            place = float(v.lire(v.murs, q)) - r * e
            note = min(place, 0.25) * 3.0 + a.uniform(0, 0.9)
            if nom.endswith("D"):
                note += 0.20 if e < 0.66 else -0.45                                   # le jeune arbre
            if nom.endswith("B"):
                note += 0.55 if ca > math.cos(math.radians(55)) else -4.0              # penché vers -X local : sous le vent si le lacet est petit
            note -= 0.45 * sum(n == nom for q0, n in precedents if np.hypot(*(q0 - c)) < 16)
            notes.append(note)
        nom = ERABLES[int(np.argmax(notes))]
        precedents.append((c, nom))
        k = int((0.72 * _nuage(c, 60.0, 5) + 0.28 * a.random()) * 1.35 * len(ROUGES)) % len(ROUGES)
        out.poser(nom, c, z, lacet, e, ROUGES[k])


def _carres(v: Ville, out: Recolte):
    """Les carrés du paveur : des légumes pour la plupart, des fleurs à couper, quelques friches."""
    a = _alea(2)
    genres = []
    for c, l, w in v.carres:
        genre = _tirer(a, ("potager", "fleurs", "friche"), 1, (0.62, 0.26, 0.12))[0]
        debout = w > l                                                                # le grand côté suit y
        L, W = (w, l) if debout else (l, w)
        z = float(v.z(c))
        vers = np.array([[0, -1], [0, 1]]) if not debout else np.array([[1, 0], [-1, 0]])
        face = int(np.argmin(v.sentier(c + vers * (W / 2 + 0.5))))                     # le côté des choux regarde le sentier
        lacet = ((0, 180) if not debout else (90, 270))[face]
        u, n = (np.array([0.0, 1.0]), np.array([-1.0, 0.0])) if debout else (np.array([1.0, 0.0]), np.array([0.0, 1.0]))
        if genre == "friche" and min(L, W) < 2.2:
            genre = "fleurs"
        if genre != "friche":
            pl, pw, actif = (3.0, 2.0, "SM_AEL_Potager") if genre == "potager" else (2.15, 1.5, "SM_AEL_Massif_Fleurs")
            nl, nw = max(1, int((L - 0.1) / pl)), max(1, int((W - 0.1) / pw))
            e = min((L - 0.16) / (nl * pl), (W - 0.16) / (nw * pw), 1.18)
            for i in range(nl):
                for j in range(nw):
                    q = c + u * (i - (nl - 1) / 2) * (L - 0.16) / nl + n * (j - (nw - 1) / 2) * (W - 0.16) / nw
                    out.poser(actif, q, z, lacet + (180 if genre == "fleurs" and a.random() < 0.5 else 0), e, _tirer(a, VERTS, 1)[0])
                    if genre == "potager":
                        v.prendre(q, pl * e, pw * e, math.radians(lacet), dur=True)
        else:
            for q in c + (a.random((int(L * W * 0.5), 2)) - 0.5) * (np.array([l, w]) - 0.9):
                actif = "SM_AEL_Fougere" if a.random() < 0.25 else "SM_AEL_Herbe_Touffe"
                out.poser(actif, q, z, a.uniform(-180, 180), a.uniform(0.7, 1.1), _tirer(a, VERTS, 1)[0])
        v.prendre(c, l, w)
        genres.append(genre)
    return genres


def _haies(v: Ville, out: Recolte, genres):
    """Trois sortes de haies : le long des rues entre deux maisons, entre deux jardins, derrière un potager."""
    from skimage.measure import find_contours
    a = _alea(3)

    def module(c, angle, e=1.0):
        out.poser("SM_AEL_Haie", c, float(v.z(c)), math.degrees(angle), e, _tirer(a, VERTS, 1)[0])
        v.prendre(c, 2.0 * e, 0.60 * e, angle, dur=True)
        v.mobiles.append((len(out) - 1, len(v.prises) - 1, 1))

    # Le long des rues : une clôture vive ou fleurie, ouverte au droit des sentiers et tous les dix mètres.
    seuil = 0.74
    for ligne in find_contours(v.trottoir, seuil):
        q = _raffiner(ligne * v.PAS + (v.x0, v.y0), 0.25)
        if len(q) < 10:
            continue
        rue = v.trottoir                                                              # la ligne suit la rue : on ne juge ici que le reste
        ok = (v.lire(np.minimum(v.passage, 9.0), q) > 0.45) & (v.lire(v.murs, q) > 0.42) & (v.lire(v.gardes, q) > 0.40) & (v.lire(v.pris, q) > 0.5) & (v.sentier(q) > 1.30) & (v.tronc(q) > 1.0)
        i, serie, style, but = 0, 0, None, 5
        while i + 9 < len(q):
            pas = 9 if style == "fleurs" else 8
            if not ok[i:i + pas + 1].all():
                i, style = i + 1, None
                continue
            if style is None:
                t = float(_nuage(q[i], 34.0, 11)) + a.uniform(-0.12, 0.12)
                style, serie, but = "haie" if t > 0.44 else "fleurs" if t > 0.32 else "rien", 0, int(a.integers(4, 7))
            s, e = q[i], q[min(i + pas, len(q) - 1)]
            corde = float(np.hypot(*(e - s)))
            if corde < 1.75 or style == "rien":                                       # un angle trop vif, ou une vue qu'on laisse ouverte
                i += pas if style == "rien" else 2
                continue
            c, angle = (s + e) / 2, math.atan2(*(e - s)[::-1])
            dehors = np.array([math.sin(angle), -math.cos(angle)])
            if v.lire(rue, c + dehors * 0.5) > v.lire(rue, c - dehors * 0.5):            # la façade regarde la rue
                angle += math.pi
            if style == "haie":
                module(c, angle, min(1.0, corde / 2.0))
            else:
                out.poser("SM_AEL_Massif_Fleurs", c + a.uniform(-0.05, 0.05, 2), float(v.z(c)), math.degrees(angle), a.uniform(0.86, 0.98), _tirer(a, VERTS, 1)[0])
                v.prendre(c, 2.0, 1.2, angle)
            i, serie = i + pas, serie + 1
            if serie >= but:
                i, serie, but = i + 8, 0, int(a.integers(4, 7))

    # Entre deux jardins : du coin de la maison vers le cœur de l'îlot.
    lignes = []
    for h in v.p.maisons:
        fond = -h.devant
        for cote in (-1, 1):
            if a.random() > 0.62:
                continue
            depart = h.c + h.droite * cote * (h.l / 2 - 0.1) + fond * (h.p / 2 + 0.35)
            if any(np.hypot(*(depart - k)) < 2.6 for k in lignes):
                continue
            angle = h.angle + math.pi / 2
            for k in range(int(a.integers(1, 4))):
                c = depart + fond * (1.02 + 2.0 * k)
                if not v.tient(c, 1.86, 0.6, angle, interdit=0.12, jeu=0.30 if k == 0 else 0.0, sentier=1.15, tronc=1.0):
                    break
                module(c, angle + (math.pi if a.random() < 0.5 else 0))
                if k == 0:
                    lignes.append(depart)

    # Derrière un potager : du côté que le sentier ne longe pas.
    for (c, l, w), genre in zip(v.carres, genres):
        if genre == "friche" or a.random() < 0.25:
            continue
        cotes = [(np.array([0.0, s * (w / 2 + 0.62)]), l, 0.0) for s in (-1, 1)] + [(np.array([s * (l / 2 + 0.62), 0.0]), w, math.pi / 2) for s in (-1, 1)]
        cotes.sort(key=lambda k: -float(v.sentier(c + k[0])))
        for d, long, angle in cotes[: 1 + int(a.random() < 0.4)]:
            n = max(1, round(long / 2.0))
            u = np.array([math.cos(angle), math.sin(angle)])
            for i in range(n):
                q = c + d + u * (i - (n - 1) / 2) * 2.0
                if v.tient(q, 1.7, 0.56, angle, interdit=0.3, jeu=0.02, sentier=1.15, tronc=1.0):
                    module(q, angle)


def _buissons(v: Ville, out: Recolte):
    """Au pied des murs du jardin, puis en fourrés dans les grands vides."""
    lire = v.lire
    hx, hy = v.plan["half_m"]
    a = _alea(4)
    P = _trame(a, -hx, hx, -hy, hy, 0.8)
    P = P[(lire(v.passage, P) > 1.08) & (lire(v.gardes, P) > 1.0) & (lire(v.murs, P) > 0.75)]          # la couronne aussi reste hors du trottoir
    mur, pris, sentier, tronc = lire(v.murs, P), lire(v.pris, P), v.sentier(P), v.tronc(P)
    clair = cKDTree(v.clairieres).query(P)[0] if v.clairieres else np.full(len(P), 99.0)
    pied = (mur > 0.95) & (mur < 1.5) & (_nuage(P, 13.0, 21) > 0.50)
    fourre = (mur > 2.2) & (_nuage(P, 19.0, 23) > 0.60)
    ok = (pied | fourre) & (pris > 1.05) & (sentier > 1.75) & (tronc > 1.6) & (clair > 2.8)
    P, pied = P[ok], pied[ok]
    k = poisson(a, P, np.where(pied, 2.7, 1.75))
    P, pied = P[k], pied[k]
    for q, mural in zip(P, pied):
        fleuri = a.random() < (0.35 if mural else 0.55)
        e = a.uniform(0.62, 0.95) if mural else a.uniform(0.7, 1.12)
        out.poser("SM_AEL_Buisson_" + "AB"[int(fleuri)], q, float(v.z(q)) - 0.02, a.uniform(-180, 180), e, _tirer(a, VERTS, 1)[0])
        v.prendre(q, 0.25 * e, dur=True)
        v.prendre(q, 0.95 * e)
        v.mobiles.append((len(out) - 1, len(v.prises) - 2, 2))


def _passages(v: Ville, out: Recolte):
    """Un jardin reste un lieu où l'on va : quand des haies et des buissons enferment une porte, ceux qui la séparent du reste de la
    ville par le plus court chemin s'en vont. La plante la plus traversée d'abord, et rien de plus qu'il ne faut."""
    from skimage.graph import MCP
    pas, forme = v.FIN, v.pris.shape
    G = np.stack(np.meshgrid(v.x0 + np.arange(forme[0]) * pas, v.y0 + np.arange(forme[1]) * pas, indexing="ij"), -1)
    rang = lambda q: tuple(np.clip(np.round((np.asarray(q, float) - (v.x0, v.y0)) / pas).astype(int), 2, np.array(forme) - 3))
    # Ce qu'on peut retirer (la première prise d'une plante est son corps), et tout le reste.
    corps = {i: j for i, j, _ in v.mobiles}
    fixes, mobiles = v.lire(v.fixe.dur, G), np.full(forme, 99.0)
    siens = set(corps.values())
    for j, (c, l, w, angle, dur) in enumerate(v.prises):
        if dur:
            v._creuser(mobiles if j in siens else fixes, c, l, w, angle)
    centre = rang((0.0, 20.0))                                                        # la grand-place, d'où part tout le monde

    def atteint(sol):
        zones, _ = ndimage.label(sol)
        return zones == zones[centre] if zones[centre] else np.zeros(forme, bool)
    nu = fixes > CORPS
    sans, avec = atteint(nu), atteint(nu & (mobiles > CORPS))
    cotes = {"2": (1.25,), "3": (-1.25,), "": (1.6, -1.6)}
    buts = [h.seuil + h.devant * 1.3 for h in v.p.maisons] + [h.c - h.devant * (h.p / 2 + 0.85) - h.droite * x for h, g in zip(v.p.maisons, _genres(v.plan)) for x in cotes[g[1:]]]
    buts += [t.seuil + t.devant * 1.6 for t in v.p.terrains] + [g.c + g.devant * 2.4 for g in v.p.guichets]
    partis = set()
    for but in buts:
        i, j = rang(but)
        pres = np.argwhere(sans[i - 2:i + 3, j - 2:j + 3])
        if not len(pres) or avec[i - 2:i + 3, j - 2:j + 3].any():
            continue
        i0, j0 = max(i - 64, 0), max(j - 64, 0)
        w = (slice(i0, i + 65), slice(j0, j + 65))
        depart = pres[np.argmin(np.hypot(*(pres - 2).T))] + (i - 2 - i0, j - 2 - j0)
        autour = [k for k in corps if k not in partis and np.hypot(*(v.prises[corps[k]][0] - but)) < 26]
        for _ in range(8):
            gene = {k: _emprise(G[w], *v.prises[corps[k]][:4]) <= CORPS for k in autour}
            plein = np.any(list(gene.values()), 0) if gene else np.zeros(nu[w].shape, bool)
            m = MCP(np.where(nu[w], np.where(plein, 40.0, 1.0), 1e7))
            cout = np.where(avec[w], m.find_costs([tuple(depart)])[0], np.inf)
            bout = np.unravel_index(int(np.argmin(cout)), cout.shape)
            if not cout[bout] < 1e7:                                                      # aucune issue dans les parages : on n'arrache rien pour rien
                break
            chemin = tuple(np.array(m.traceback(bout)).T)
            if not plein[chemin].any():
                break
            coupable = max(autour, key=lambda k: (int(gene[k][chemin].sum()), -k))
            partis.add(coupable)
            autour.remove(coupable)
    if partis:
        perdues = {j + n for i, j, k in v.mobiles if i in partis for n in range(k)}
        v.prises = [q for j, q in enumerate(v.prises) if j not in perdues]
        v.pris[:] = 99.0
        for q in v.prises:
            v._creuser(v.pris, *q[:4])
        out[:] = [o for i, o in enumerate(out) if i not in partis]
    v.mobiles = []                                                                     # les rangs ne valent plus rien
    return len(partis)


def _sous_bois(v: Ville, out: Recolte):
    """Massifs, fougères, mousse et herbe des cœurs d'îlot."""
    lire = v.lire
    hx, hy = v.plan["half_m"]
    # Massifs : le long des sentiers, tournés vers celui qui passe.
    a = _alea(5)
    C, T = [], []
    for s in v.sentiers:
        q = _raffiner(s, 0.5)
        if len(q) < 4:
            continue
        t = np.gradient(q, axis=0)
        t /= np.hypot(*t.T)[:, None] + 1e-9
        for cote in (-1, 1):
            C.append(q + np.stack([-t[:, 1], t[:, 0]], 1) * cote * 1.55)
            T.append(np.arctan2(t[:, 1], t[:, 0]) + (0 if cote > 0 else math.pi))
    if C:
        C, T = np.vstack(C), np.concatenate(T)
        ok = (lire(v.libre, C) > 0.85) & (lire(v.pris, C) > 0.75) & (v.sentier(C) > 1.45) & (v.tronc(C) > 1.5) & (_nuage(C, 16.0, 31) > 0.47)
        C, T = C[ok], T[ok]
        k = poisson(a, C, 3.1)
        for q, t in zip(C[k], T[k]):
            if v.tient(q, 1.9, 1.2, t, interdit=0.1, jeu=0.05, sentier=0.78):
                e = a.uniform(0.75, 0.98)
                out.poser("SM_AEL_Massif_Fleurs", q, float(v.z(q)), math.degrees(t) + a.uniform(-6, 6), e, _tirer(a, VERTS, 1)[0])
                v.prendre(q, 2.0 * e, 1.3 * e, t)

    # Fougères : à l'ombre des murs, des troncs et des fourrés.
    a = _alea(6)
    P = _trame(a, -hx, hx, -hy, hy, 0.5)
    P = P[(lire(v.passage, P) > 0.62) & (lire(v.gardes, P) > 0.55) & (lire(v.murs, P) > 0.45)]
    mur, pris, sentier, tronc = lire(v.murs, P), lire(v.pris, P), v.sentier(P), v.tronc(P)
    ombre = np.maximum.reduce([1 - _doux(0.7, 1.7, mur), 1 - _doux(0.9, 2.4, tronc), 0.8 * (1 - _doux(0.3, 1.0, pris))])
    ok = (pris > 0.28) & (sentier > 0.95) & (tronc > 0.7) & (a.random(len(P)) < 0.62 * ombre * _doux(0.46, 0.66, _nuage(P, 9.0, 41)))
    P = P[ok]
    P = P[poisson(a, P, 0.85)]
    n = len(P)
    out.lot("SM_AEL_Fougere", P, v.z(P), a.uniform(-180, 180, n), a.uniform(0.55, 1.05, n), _tirer(a, VERTS, n))
    for q in P:
        v.prendre(q, 0.35)

    # Mousse : au pied de la terrasse, autour de l'os qui affleure, contre les troncs.
    a = _alea(7)
    anneaux = [(c, 0.95 * e, 1.5 * e) for c, e in zip(v.troncs, v.tailles)]
    try:
        from .sol_titan import emplacements
        anneaux += [(np.asarray(c, float), t[0] * 0.9, t[0] + 0.7) for genre, c, _, t in emplacements() if genre == "roche"] if v.carres else []
    except (ImportError, AttributeError):
        pass
    C = np.array([c + r * np.array([math.cos(t), math.sin(t)]) for c, r0, r1 in anneaux for t, r in zip(a.uniform(0, TAU, 9), a.uniform(r0, r1, 9))]).reshape(-1, 2)
    P = _trame(a, -hx, hx, -hy, hy, 1.6)
    C = np.vstack([C, P[_nuage(P, 11.0, 51) > 0.72]])
    C = C[(lire(v.libre, C) > 0.35) & (lire(v.pris, C) > 0.12) & (v.sentier(C) > 0.8)]
    C = C[poisson(a, C, 1.5)]
    for q in C:
        e = a.uniform(0.15, 0.34)
        out.poser("SM_AEL_Mousse_Coussin", q, float(v.z(q)) - 0.01, a.uniform(-180, 180), e, _tirer(a, MOUSSES, 1)[0])
        v.prendre(q, 1.3 * e)

    # Herbe : haute au pied de ce qui ne se fauche pas, en taches dans les prés, rase près des pas.
    a = _alea(8)
    P = _trame(a, -hx, hx, -hy, hy, 0.55)
    P = P[lire(v.libre, P) > 0.34]
    mur, pris, sentier, tronc = lire(v.murs, P), lire(v.pris, P), v.sentier(P), v.tronc(P)
    lisiere = np.maximum.reduce([1 - _doux(0.35, 1.0, mur), 1 - _doux(0.5, 1.4, tronc), 1 - _doux(0.15, 0.8, pris), 0.7 * (1 - _doux(0.6, 1.0, sentier))])
    pre = _doux(0.50, 0.70, _nuage(P, 14.0, 61))
    ok = (pris > 0.10) & (sentier > 0.55) & (tronc > 0.45) & (a.random(len(P)) < np.maximum(0.42 * lisiere, 0.60 * pre) + 0.02)
    P, pre = P[ok], pre[ok]
    k = poisson(a, P, 0.8)
    P, pre = P[k], pre[k]
    n = len(P)
    out.lot("SM_AEL_Herbe_Touffe", P, v.z(P), a.uniform(-180, 180, n), a.uniform(0.5, 0.85, n) + 0.35 * pre, _tirer(a, VERTS, n))


def _grimpants(v: Ville, out: Recolte):
    """Le lierre des maisons, sur leurs murs aveugles, et les lianes qui tombent de la terrasse."""
    a = _alea(9)
    pose = lambda c, n, d, x, z, e: out.poser("SM_AEL_Lierre_Mur", c + n * (d + 0.02) + np.array([-n[1], n[0]]) * x, float(v.z(c)) - z, math.degrees(math.atan2(n[0], -n[1])), e, _tirer(a, VERTS, 1)[0])

    def ouvert(c, n, bord, x, demi=1.0):
        """A-t-on de l'air devant ce mur ? Ni voisin à toucher, ni trottoir, ni seuil."""
        q = c + n * (bord + 0.5) + np.array([-n[1], n[0]]) * (x + demi * np.array([-1.0, 0.0, 1.0]))[:, None]
        return v.lire(v.murs, q).min() > 0.45 and v.lire(v.trottoir, q).min() > 0.1 and v.lire(v.gardes, q).min() > 0.05

    for h, genre in zip(v.p.maisons, _genres(v.plan)):
        if genre[:1] in ("", "F"):                                                     # sur mesure, ou en retrait derrière les côtes du Titan : rien n'y tiendrait
            continue
        c, kx, ky = assise(h)
        cote, flanc = COTES.get(genre, 4.40) * kx, max(EMPRISE[0] * kx, h.l) / 2
        haut, avant = BORNES.get(genre, (9.0, 3.2))
        for n, rue in ((h.droite, -1), (-h.droite, 1)):                                # les côtés : tout le rez-de-chaussée y est aveugle ; `rue` : le sens du mur qui va vers la rue
            e = a.uniform(0.80, 0.98)
            x = rue * min(a.uniform(-1.3, 1.3), avant - 1.3 * e) * ky
            if a.random() > 0.62 or not ouvert(c, n, flanc, x):
                continue
            pose(c, n, cote, x, max(a.uniform(0.0, 0.5), 3.0 * e - haut), e)
            if a.random() < 0.6:
                e2 = a.uniform(0.55, 0.85)
                x2 = x - math.copysign(1.05 * (e + e2) * a.uniform(0.85, 1.0), x)
                if rue * x2 < (avant - 1.3 * e2) * ky and ouvert(c, n, flanc, x2):
                    pose(c, n, cote, x2, max(a.uniform(0.0, 0.6), 3.0 * e2 - haut), e2)
        x = (3.5 if genre[1] == "2" else -3.5) * kx                                    # le dos : l'angle libre, au-delà de la porte de service
        if genre in DOS and a.random() < 0.34 and ouvert(h.c, -h.devant, max(h.p / 2, EMPRISE[1] * ky - h.p / 2), x, 0.68):
            pose(c, -h.devant, DOS[genre] * ky + 0.07, x, a.uniform(0.0, 0.25), a.uniform(0.58, 0.66))      # devant le soubassement, qui dépasse du mur

    # La terrasse : des lianes par paquets, devant la corniche et ses contreforts, assez courtes pour laisser lire les arcades.
    a = _alea(10)
    x1, y0, y1 = v.p.terrasse[1:]
    n_ = float(v.plan["power"])
    x0 = -v.plan["half_m"][0] * (1 - (y1 / v.plan["half_m"][1]) ** n_) ** (1 / n_) + 4.0
    faces = [(np.array([x1, y0]), np.array([x1, y1]), np.array([1.0, 0.0])), (np.array([x0, y0]), np.array([x1, y0]), np.array([0.0, -1.0])), (np.array([x1, y1]), np.array([x0, y1]), np.array([0.0, 1.0]))]
    for A, B, n in faces:
        long = float(np.hypot(*(B - A)))
        u = (B - A) / long
        lacet = math.degrees(math.atan2(n[0], -n[1]))
        s = 3.0
        while s < long - 3.0:
            c = A + u * s
            t = float(_nuage(c + n * 9, 24.0, 71))
            e = a.uniform(0.40, 0.62)
            rampe = abs(n[0]) > 0.5 and any(abs(c[1] - (p0 + p1)[1] / 2) < l / 2 + 3.4 * e + 0.8 for p0, p1, l, _ in v.p.rampes)
            if t > 0.50 and not rampe:
                out.poser("SM_AEL_Rideau_Lianes", c + n * (CORNICHE + a.uniform(-0.06, 0.06)), v.p.z_haut + 0.02, lacet + a.uniform(-3, 3), e, _tirer(a, VERTS, 1)[0])
                s += 6.1 * e * a.uniform(0.92, 1.35)
            else:
                s += 1.8


def _ville(plan: dict, out: Recolte) -> Ville:
    v = Ville(plan)
    _erables(v, out)
    genres = _carres(v, out)
    _haies(v, out, genres)
    _buissons(v, out)
    _passages(v, out)
    _sous_bois(v, out)
    _grimpants(v, out)
    return v


# ------------------------------------------------------------------------------------------------ les flancs
def _sonde(champ):
    """`champ` ramené à une seule forme : des points (n, 2) entrent, hauteurs (n) et normales (n, 3) sortent, NaN dans le vide."""
    def un(x, y):
        r = champ(float(x), float(y))
        if r is None or r[0] is None or not np.isfinite(r[0]):
            return (math.nan,) * 4
        return (float(r[0]), *(float(k) for k in r[1]))

    def plusieurs(P):
        z, n = champ(P[:, 0], P[:, 1])
        z, n = np.asarray(z, float), np.asarray(n, float)
        if z.shape != (len(P),) or n.shape != (len(P), 3):
            raise ValueError("champ ne rend pas des tableaux")
        return z, n
    essai = np.array([[-300.0, 20.0], [300.0, -35.0], [-250.0, 60.0]])
    try:
        plusieurs(essai)
        tableau = True
    except Exception:                          # un champ écrit pour des nombres peut échouer de bien des façons : on l'appelle alors point par point
        tableau = False

    def lire(P):
        P = np.asarray(P, float)
        forme, P = P.shape[:-1], P.reshape(-1, 2)
        if tableau:
            z, n = plusieurs(P)
        else:
            r = np.array([un(*p) for p in P]).reshape(-1, 4)
            z, n = r[:, 0], r[:, 1:]
        n = np.where(np.isfinite(z)[:, None], n, np.nan)
        return z.reshape(forme), n.reshape(*forme, 3)
    return lire


class Flanc:
    """Le relief de la carapace hors de la ville, au pas de deux mètres."""

    PAS = 2.0
    X0, X1, Y0, Y1 = -560.0, 548.0, -220.0, 220.0
    MARGE = 1.8                                # largeur laissée au parapet, du bord de la ville au premier brin

    def __init__(self, champ, plan):
        self.plan, self.champ = plan, _sonde(champ)
        X, Y = np.meshgrid(np.arange(self.X0, self.X1 + 0.1, self.PAS), np.arange(self.Y0, self.Y1 + 0.1, self.PAS), indexing="ij")
        G = self.G = np.stack([X, Y], -1)
        Z, N = self.champ(G)
        self.Z = Z
        plein = np.isfinite(Z)
        self.dehors = self.hors_ville(G)
        self.sol = plein & (self.dehors > self.MARGE) & ~self.reserve(G)
        flou = lambda s: ndimage.gaussian_filter(np.where(plein, Z, 0.0), s) / np.maximum(ndimage.gaussian_filter(plein.astype(float), s), 1e-6)
        z1 = flou(0.8)
        gx, gy = np.gradient(z1, self.PAS)
        fine = np.degrees(np.arccos(np.clip(np.where(plein, N[..., 2], 1.0), -1, 1)))
        self.pente = np.maximum(np.degrees(np.arctan(np.hypot(gx, gy))), 0.75 * ndimage.gaussian_filter(np.where(plein, fine, 90.0), 0.7))
        self.pente_autour = ndimage.maximum_filter(self.pente, size=3)                                     # un tronc veut deux mètres de replat autour de lui
        self.creux = np.where(plein, flou(4.5) - Z, 0.0)                                                   # positif dans une couture, négatif sur un dôme
        self.bord = ndimage.distance_transform_edt(plein) * self.PAS                                       # distance au vide
        # L'abri : à quel angle le relief monte du côté d'où vient le vent de la marche (+X).
        h = np.where(plein, Z, -1e3)
        abri = np.full(Z.shape, -9.0)
        for d in (8, 14, 22, 34, 50, 70):
            k = int(d / self.PAS)
            am = np.full(Z.shape, -1e3)
            am[:-k] = h[k:]
            abri = np.maximum(abri, (am - h) / d)
        self.abri = _doux(-0.05, 0.45, abri)
        # La crête qui domine la ville porte toujours des arbres : c'est elle qu'on voit au bout des rues.
        crete = np.where(h > 8.0, 1 - _doux(14.0, 46.0, self.dehors), 0.0)
        self.bosquet = _doux(0.37, 0.55, _nuage(G, 52.0, 101) + 0.11 * np.clip(self.creux / 2.5, -1, 1) + 0.05 * (self.abri - 0.4) + 0.16 * crete)
        self.replat = 1 - _doux(21.0, 42.0, 0.5 * (self.pente_autour + self.pente))
        self.dens = np.where(self.sol, self.bosquet * self.replat, 0.0)

    def hors_ville(self, P):
        """Distance signée au bord du plateau de la ville, positive dehors (premier ordre)."""
        (a, b), n = self.plan["half_m"], float(self.plan["power"])
        u, w = np.abs(P[..., 0]) / a, np.abs(P[..., 1]) / b
        f = np.maximum((u ** n + w ** n) ** (1 / n), 1e-3)
        return (f - 1) / np.maximum(np.hypot((u / f) ** (n - 1) / a, (w / f) ** (n - 1) / b), 1e-9)

    def asseoir(self, P, z, e, anneaux, fond, n=12, appuis=None):
        """Enfonce des plantes jusqu'à ce que le sol touche leur pourtour. `anneaux` : (rayon, jour permis), à l'échelle 1 ; `fond` : de
        combien on peut les enfoncer. `appuis` : pour chacune, des points précis (x, y, z, jour permis) déjà tournés à son lacet ; un jour
        négatif oblige (ce point doit être en terre), un jour positif fait seulement descendre la plante.
        Rend leur nouvelle hauteur, et lesquelles tiennent : les autres montreraient leur dessous."""
        t = np.arange(n) / n * TAU
        U = np.stack([np.cos(t), np.sin(t)], 1)
        oblige = np.zeros(len(P))
        for r, permis in anneaux:
            bas = np.nan_to_num(self.champ(P[:, None] + U[None] * (r * e)[:, None, None])[0], nan=-1e3)
            oblige = np.maximum(oblige, (z - bas.min(1, initial=1e3)) / e - permis)
        jour = oblige
        if appuis is not None and len(P):
            sol = np.nan_to_num(self.champ(P[:, None] + appuis[..., :2] * e[:, None, None])[0], nan=-1e3)
            j = (z[:, None] - sol) / e[:, None] + appuis[..., 2] - appuis[..., 3]
            jour, oblige = np.maximum(jour, j.max(1)), np.maximum(oblige, np.where(appuis[..., 3] < 0, j, 0).max(1))
        return z - e * np.minimum(jour, fond), oblige < fond + 0.12

    def reserve(self, P):
        """Ce qui part de la ville et traverse la carapace : le ponton, la barque, la porte de tête."""
        q, (bx, by), (dx, dy) = self.plan["pier"], self.plan["berth"][:2], self.plan["door"][:2]
        return ((np.abs(P[..., 0]) < q["width_m"] / 2 + 5) & (P[..., 1] < -q["root_m"] + 14)) | (np.hypot(P[..., 0] - bx, P[..., 1] + by) < 30) | ((np.abs(P[..., 1] + dy) < 10) & (np.abs(P[..., 0] - dx) < 34))

    def lire(self, champ, P):
        P = np.asarray(P, float)
        q = (P.reshape(-1, 2) - (self.X0, self.Y0)) / self.PAS
        return ndimage.map_coordinates(champ, q.T, order=1, mode="nearest").reshape(P.shape[:-1])

    def trame(self, a, pas):
        P = _trame(a, self.X0, self.X1, self.Y0, self.Y1, pas)
        return P[(self.lire(self.sol.astype(float), P) > 0.99) & (self.hors_ville(P) > self.MARGE)]


def _foret(f: Flanc, out: Recolte):
    """L'arbre de dos, par milliers. Le drapeau suit le vent de la marche : lacet nul, à quelques degrés près."""
    from .verdure_arbres import appuis                                                    # ici seulement : la ville se sème sans la forge
    a = _alea(20)
    P = f.trame(a, 2.0)
    d = f.lire(f.dens, P)
    ok = (d > 0.06) & (a.random(len(P)) < _doux(0.02, 0.5, d)) & (f.lire(f.bord, P) > 3.0)
    P, d = P[ok], d[ok]
    k = poisson(a, P, 3.7 + 3.4 * (1 - d))
    P, d = P[k], d[k]
    z, n = f.champ(P)
    raide = np.sqrt(np.maximum(1 - n[:, 2] ** 2, 0)) / np.maximum(n[:, 2], 1e-3)
    ok = np.isfinite(z) & (raide < math.tan(math.radians(43)))
    P, d, z, raide = P[ok], d[ok], z[ok], raide[ok]
    abri = f.lire(f.abri, P)
    m = len(P)
    e = np.clip(0.48 + 0.24 * abri + 0.20 * d + a.normal(0, 0.11, m), 0.36, 1.08)
    e = np.where(a.random(m) < 0.05 * d, np.minimum(e * 1.35, 1.25), e)                  # quelques anciens dépassent
    u = a.random(m)
    couche = np.clip(0.52 - 0.55 * abri - 0.25 * d, 0.06, 0.6)                          # au vent, l'arbre couché ; à l'abri, la flèche
    port = np.where(u < couche, 1, np.where(u < couche + (1 - couche) * (0.30 + 0.35 * abri), 2, 0))
    e = np.where(port == 1, np.minimum(e * 1.05, 0.95), e)
    lacet = 9 * (2 * _nuage(P, 130.0, 111) - 1) * 1.6 + a.uniform(-4, 4, m)
    lacet = np.clip(lacet, -13, 13)
    ton = 0.55 * _nuage(P, 70.0, 113) + 0.45 * a.random(m)                                # un bosquet a sa couleur, un arbre aussi
    teintes = [SOMBRES[int(i)] for i in np.clip((ton - 0.12) / 0.76 * len(SOMBRES), 0, len(SOMBRES) - 1)]
    T = [appuis(n) for n in "ABC"]
    T = np.stack([t[np.arange(max(map(len, T))) % len(t)] for t in T])[port]
    c, s = np.cos(np.radians(lacet))[:, None], np.sin(np.radians(lacet))[:, None]
    T[..., 0], T[..., 1] = c * T[..., 0] - s * T[..., 1], s * T[..., 0] + c * T[..., 1]
    z, tient = f.asseoir(P, z - e * (0.08 + 0.55 * raide), e, ((0.75, 0.26),), 0.32, appuis=T)     # ni jour sous le collet, ni racine en l'air ; plus bas, le collet disparaîtrait
    for i in np.flatnonzero(tient):
        out.poser("SM_AEL_Vent_" + "ABC"[port[i]], P[i], z[i], lacet[i], e[i], teintes[i])
    return P[tient]


def _tapis(f: Flanc, out: Recolte, arbres):
    """Ce qui pousse sous les arbres, à leur lisière et dans les clairières."""
    troncs = cKDTree(arbres) if len(arbres) else None
    tronc = lambda P: troncs.query(P)[0] if troncs is not None else np.full(len(P), 99.0)

    def poser(k, actif, pas, rayon, chance, echelle, teintes, enfonce, pente, anneaux, fond, gabarit=0.0):
        """`chance(P, pente, tronc)` : la probabilité. `anneaux` et `fond` : voir `Flanc.asseoir`. `gabarit` : demi-largeur d'une plante
        plate, dont le bord bas ne doit pas décoller de plus de 16 cm ; là où il faudrait la réduire à moins de la moitié, on n'en pose pas."""
        a = _alea(k)
        P = f.trame(a, pas)
        s, t = f.lire(f.pente, P), tronc(P)
        ok = (s < pente) & (a.random(len(P)) < chance(P, s, t)) & (t > 0.9) & (f.lire(f.bord, P) > 1.6)
        P = P[ok]
        P = P[poisson(a, P, rayon)]
        z, n = f.champ(P)
        g = np.sqrt(np.maximum(1 - n[:, 2] ** 2, 0)) / np.maximum(n[:, 2], 1e-3)
        ok = np.isfinite(z) & (g < math.tan(math.radians(pente + 4)))
        P, z, g = P[ok], z[ok], g[ok]
        m = len(P)
        e = a.uniform(*echelle, m)
        if gabarit:
            large = 0.16 / np.maximum(gabarit * g, 1e-6)
            ok = large > 0.5 * e
            P, z, g, e, m = P[ok], z[ok], g[ok], np.minimum(e, large)[ok], int(ok.sum())
        lacets, tons = a.uniform(-180, 180, m), _tirer(a, teintes, m)
        z, tient = f.asseoir(P, z - e * enfonce * g - 0.01, e, anneaux, fond, 8)
        i = np.flatnonzero(tient)
        out.lot(actif, P[i], z[i], lacets[i], e[i], [tons[j] for j in i])
    dens = lambda P: f.lire(f.dens, P)
    bosquet = lambda P: f.lire(f.bosquet, P)
    creux = lambda P: f.lire(f.creux, P)
    for i, actif in enumerate(("SM_AEL_Buisson_A", "SM_AEL_Buisson_B")):                 # la lisière
        poser(21 + i, actif, 2.4, 3.4, lambda P, s, t, i=i: (0.55, 0.38)[i] * _doux(0.05, 0.25, dens(P)) * (1 - _doux(0.55, 0.95, dens(P))) * _doux(1.4, 2.4, t), (0.75, 1.35), SOMBRES if i == 0 else VERTS, 0.5, 30, ((0.55, 0.02), (0.85, 0.05)), 0.45)
    poser(23, "SM_AEL_Fougere", 1.5, 1.7, lambda P, s, t: 0.55 * _doux(0.15, 0.6, dens(P)) * (1 - _doux(3.0, 7.0, t)) * _doux(0.38, 0.6, _nuage(P, 12.0, 121)), (0.8, 1.6), SOMBRES, 0.35, 34, ((0.25, 0.02),), 0.25)
    poser(24, "SM_AEL_Mousse_Coussin", 2.6, 3.6, lambda P, s, t: 0.62 * _doux(-0.2, 1.4, creux(P)) * _doux(0.34, 0.58, _nuage(P, 21.0, 131)) + 0.05, (0.35, 1.25), MOUSSES, 0.4, 26, ((0.8, 0.02), (1.25, 0.08)), 0.2, 1.4)
    poser(25, "SM_AEL_Herbe_Touffe", 1.5, 1.55, lambda P, s, t: (1 - 0.75 * bosquet(P)) * _doux(0.44, 0.66, _nuage(P, 17.0, 141)) * (1 - _doux(18, 34, s)) * 0.85, (0.8, 1.7), VERTS, 0.4, 32, ((0.25, 0.08),), 0.2)


def _levres(f: Flanc, out: Recolte):
    """Rideaux de lianes et cascades, là où la carapace s'arrête net. On cherche sur la trame, puis on marche jusqu'à la lèvre."""
    a = _alea(26)
    P, z0 = f.G[f.sol], f.Z[f.sol]
    angles = np.arange(16) / 16 * TAU
    D = np.stack([np.cos(angles), np.sin(angles)], 1)
    vide = np.where(np.isfinite(f.Z), f.Z, -500.0)
    lit = lambda Q: f.lire(vide, Q)
    chute = np.stack([z0 - lit(P + 4.4 * d) for d in D], 1)
    k = np.argmax(chute, 1)
    d = D[k]
    ok = (chute[np.arange(len(P)), k] > 7.4) & (lit(P - 3.5 * d) - z0 > -4.5) & (lit(P - 7.0 * d) - z0 > -7.0)      # du sol derrière : ni une lame, ni une dent
    P, d = P[ok], d[ok]
    if not len(P):
        return
    # La lèvre : sur la ligne qui va vers le vide, le point le plus avancé, sans descendre de plus d'un mètre, d'où un rideau pend librement.
    pas, n = 0.25, 26
    haut = lambda Q: np.nan_to_num(f.champ(Q)[0], nan=-500.0)
    z = haut(P[:, None] + d[:, None] * (np.arange(n + 8) * pas)[None, :, None])
    libre = z[:, :n] - np.max([z[:, j:n + j] for j in range(3, 9)], 0)
    juge = np.minimum(libre, 14.0)
    bon = (juge > 7.4) & (juge >= 0.85 * juge.max(1, keepdims=True))
    ok = bon.any(1)
    P, d, z, libre, bon = P[ok], d[ok], z[ok, :n], libre[ok], bon[ok]
    ligne = np.arange(len(P))
    bon &= z >= z[ligne, np.argmax(bon, 1)][:, None] - 1.0
    i = n - 1 - np.argmax(bon[:, ::-1], 1)
    P, zl, libre = P + d * (i * pas)[:, None], z[ligne, i], libre[ligne, i]
    v = np.stack([-d[:, 1], d[:, 0]], 1)
    cote = lambda large, recul: haut(P[:, None] + v[:, None] * np.array(large)[None, :, None] - d[:, None] * recul)
    droit = np.abs(cote([-2.2, 2.2], 0.6) - zl[:, None]).max(1) < 4.0                                                 # la même lèvre de part et d'autre
    ville = f.hors_ville(P + 6.0 * d) < 0                                                                             # elle regarde la ville : le rideau s'arrête au-dessus des têtes
    libre = np.where(ville, np.minimum(libre, zl - 2.6), libre)
    marche = (haut(P - 1.6 * d) - zl < 1.9) & (haut(P - 3.4 * d) - zl < 3.4)                                          # un vrai rebord : sur une paroi ronde, un rideau aurait l'air collé
    # Derrière une lèvre, le sol continue et s'étend au moins d'un côté. Une épine dorsale retombe tout autour : rien n'y pousse.
    terre = (haut(P - 8.0 * d) - zl > -4.0) & (haut(P - 12.0 * d) - zl > -6.0) & (cote([-5.0, 5.0], 5.0).max(1) - zl > -4.0)
    ok = droit & marche & terre & (libre > 7.2) & (f.hors_ville(P) > 0.9) & ~f.reserve(P)
    P, d, v, zl, libre, ville = P[ok], d[ok], v[ok], zl[ok], libre[ok], ville[ok]
    if not len(P):
        return
    lacets = np.degrees(np.arctan2(d[:, 0], -d[:, 1]))

    # Les cascades : là où une couture débouche au-dessus de quarante mètres de vide, loin des yeux de la ville.
    bords = cote([-9.0, -6.0, 6.0, 9.0], 1.0)
    fond = np.where(bords > -400, bords, zl[:, None]).mean(1) - zl
    bx, by = f.plan["berth"][:2]
    gene = (np.hypot(P[:, 0] - bx, P[:, 1] + by) < 60) | ((np.abs(P[:, 0]) < 45) & (P[:, 1] < -100)) | ((np.abs(P[:, 0]) > 470) & (np.abs(P[:, 1]) < 60))      # la barque, le ponton, le cou et la queue
    seche = gene | ville | (libre < 42) | (fond < 0.2) | (f.hors_ville(P) < 6)
    choisies = []
    for i in np.argsort(-fond, kind="stable"):
        if not seche[i] and all(np.hypot(*(P[i] - P[j])) > 95 for j in choisies) and sum(P[i][1] * P[j][1] > 0 for j in choisies) < 4:
            choisies.append(i)
    for i in choisies:
        out.poser("SM_AEL_Cascade", P[i], zl[i] - 0.05, lacets[i], a.uniform(0.92, 1.0), "#FFFFFF")

    # Les rideaux, par franges : un bruit lent dit où le bord en porte.
    ok = (_nuage(P, 38.0, 151) + 0.10 * np.clip(fond, -1, 1) + 0.10 * ville > 0.40) & (a.random(len(P)) < 0.9)
    if choisies:
        ok &= cKDTree(P[choisies]).query(P)[0] > 6.5
    P, zl, libre, lacets = P[ok], zl[ok], libre[ok], lacets[ok]
    for i in poisson(a, P, 6.4):
        e = min(a.uniform(0.75, 1.15), (libre[i] - 0.6) / 13.2)
        if e >= 0.50:
            out.poser("SM_AEL_Rideau_Lianes", P[i], zl[i] - 0.08, lacets[i] + a.uniform(-5, 5), e, _tirer(a, VERTS, 1)[0])


def semer(champ, plan) -> list:
    """Garnit la ville et les flancs. Rend [(actif, (x, y, z), lacet en degrés, échelle, '#RRVVBB'), ...], toujours la même
    liste pour le même plan et la même carapace. Les 187 érables du plan viennent d'abord, dans l'ordre du plan."""
    out = Recolte()
    _ville(plan, out)
    f = Flanc(champ, plan)
    _tapis(f, out, _foret(f, out))
    _levres(f, out)
    return list(out)
