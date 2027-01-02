"""Le plan d'Ostrelle vu par le paveur : distances aux rues, aux places, au bord ; où passent les côtes du Titan.

Repère de Blender : x vers la tête, y vers **bâbord** (l'opposé du plan de `villes.json`), origine au centre de la
grand-place. Tout ce qui lit le plan passe par ici, pour que le signe ne se retourne qu'une fois.

La coupe d'une rue, du milieu vers la façade, est la même partout :

    chaussée pavée, bombée | caniveau 0,35 | bordure 0,20 | trottoir de dalles 1,75 | façades
                           0             0,35           0,55                      2,30    (mètres depuis la chaussée)
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property, lru_cache
import json
import math
import os
from pathlib import Path

import numpy as np

VILLES = Path(os.environ.get("AELYRA_VILLES", "/mnt/project-files/carte/villes/villes.json"))
TAU = 2 * math.pi

RETRAIT = 1.30                      # du bord de la rue du plan au bord de la chaussée
CANIVEAU, BORDURE, FACADE = 0.35, 0.55, 2.30
VOIES, ECART = (-3.6, 3.6), 1.1     # les deux voies de laiton : axes et écart, les mêmes que sur le ponton (quais.py)
RUES_A_VOIES = ("main_line", "pier_street")
RIVE = 3.0                          # bande de pierre le long du parapet
PLACE_R = 27.0                      # rayon de la chaussée de la Place de l'Heure
PLAQUES, R_PLAQUE = (np.array([187.0, 0.0]), np.array([-69.8, 0.0])), 5.1      # au bout de chaque voie, une plaque tournante
COTES_AVENUE = (-72.0, -32.0, 36.75, 76.75, 116.75, 156.75)   # tous les quarante mètres, jamais devant une porte


def lire(ident="city_ostrelle", chemin=None) -> dict:
    villes = json.loads(Path(chemin or VILLES).read_text("utf-8"))
    return next(v for v in villes if v["id"] == ident)


@dataclass(frozen=True)
class Rue:
    nom: str
    largeur: float
    points: np.ndarray              # (n, 2), repère de Blender
    haute: bool = False
    reelle: bool = True             # fausse : un accès ajouté pour rejoindre une rampe

    @property
    def demi(self):                 # demi-largeur de la chaussée
        return self.largeur / 2 - RETRAIT

    def segments(self):
        return list(zip(self.points[:-1], self.points[1:]))


def distance_segment(P, a, b):
    d = b - a
    t = np.clip(((P - a) @ d) / max(1e-12, d @ d), 0, 1)
    q = P - a - t[..., None] * d
    return np.hypot(q[..., 0], q[..., 1])


def union_douce(a, b, k):
    """Réunion de deux distances, avec un congé dans les angles rentrants."""
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k / 4


def rectangle(c, l, p, angle):
    """Coins d'un rectangle, sens direct. `angle` en radians."""
    u, v = np.array([math.cos(angle), math.sin(angle)]), np.array([-math.sin(angle), math.cos(angle)])
    return np.array([c + u * a * l / 2 + v * b * p / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def distance_rectangle(P, c, l, p, angle):
    ca, sa = math.cos(angle), math.sin(angle)
    d = P - c
    x, y = np.abs(d[..., 0] * ca + d[..., 1] * sa) - l / 2, np.abs(-d[..., 0] * sa + d[..., 1] * ca) - p / 2
    return np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0)


@dataclass(frozen=True)
class Boite:
    c: np.ndarray
    l: float                        # le long de la façade
    p: float                        # profondeur
    angle: float                    # radians, repère de Blender : la façade regarde R(angle)·(0, -1)
    z: float = 0.0
    nom: str = ""

    @property
    def devant(self):
        return np.array([math.sin(self.angle), -math.cos(self.angle)])

    @property
    def droite(self):
        return np.array([math.cos(self.angle), math.sin(self.angle)])

    @property
    def seuil(self):
        return self.c + self.devant * self.p / 2

    def distance(self, P):
        return distance_rectangle(P, self.c, self.l, self.p, self.angle)

    def coins(self, marge=0.0):
        return rectangle(self.c, self.l + 2 * marge, self.p + 2 * marge, self.angle)


class Plan:
    def __init__(self, ville: dict):
        self.ville = ville
        m = lambda p: np.array([p[0], -p[1]], float)
        r = ville["upper"]["rect_m"]
        self.z_haut = float(ville["upper"]["z_m"])
        self.terrasse = (float(r[0]), float(r[1]), -float(r[3]), -float(r[2]))          # x0, x1, y0, y1
        self.contour = np.array([m(p) for p in ville["outline"]])[::-1]                   # sens direct
        self.rues = [Rue(s["id"], float(s["width_m"]), np.array([m(p) for p in s["points"]]), self.en_haut(m(s["points"][0]))) for s in ville["streets"]]
        self.places = [(s["id"], m(s["p"]), float(s["r_m"])) for s in ville["squares"]]
        self.rampes = [(m(q["a"]), m(q["b"]), float(q["width_m"]), bool(q["stairs"])) for q in ville["ramps"]]
        boite = lambda p, l, d: Boite(m(p["p"]), float(l), float(d), -math.radians(p["yaw_deg"]), float(p["p"][2]), p.get("id", p.get("part", "")))
        self.maisons = [boite(p, p["size_m"][0], p["size_m"][1]) for p in ville["pieces"] if p["part"] == "house"]
        self.pieces = [p for p in ville["pieces"] if p["part"] != "house"]
        self.lampes = np.array([m(p["p"]) for p in ville["pieces"] if p["part"] == "lamp"])
        self.guichets = [boite(s, 3.6, 2.4) for s in ville["spots"]]
        self.terrains = [boite(s, s["width_m"], s["depth_m"]) for s in ville["plots"]]
        self.genres = [s["type"] for s in ville["plots"]]
        self.arbres = [(m(t["p"]), float(t["scale"])) for t in ville["trees"]]
        self.monuments = [(m(k["p"]), float(k["r_m"])) for k in ville["landmarks"]]
        self._acces()

    # -------------------------------------------------------------- niveaux
    def en_haut(self, P):
        x0, x1, y0, y1 = self.terrasse
        P = np.asarray(P, float)
        return (P[..., 0] < x1) & (P[..., 1] > y0) & (P[..., 1] < y1)

    def z(self, P):
        return np.where(self.en_haut(P), self.z_haut, 0.0)

    def _acces(self):
        """Ce que le plan sous-entend : on rejoint les rampes et l'escalier à pied sec, et chaque guichet a son parvis."""
        X = self.terrasse[1]
        accès = []
        for a, b, l, escalier in self.rampes:
            if escalier:
                accès.append(Rue("palier", l, np.array([(X + 4, b[1]), (-116.0, b[1])]), True, False))
                accès.append(Rue("vers_la_cour", 8.0, np.array([(-116.0, b[1]), (-132.0, b[1])]), True, False))
            else:
                accès.append(Rue("pied_de_rampe", l, np.array([a + (-3, 0), (-60.0, a[1])]), False, False))
                accès.append(Rue("tete_de_rampe", l, np.array([(X + 3, b[1]), (-116.0, b[1])]), True, False))
        self.acces = accès
        self.toutes = self.rues + accès
        self.parvis = []                                          # (centre, longueur, profondeur, angle)
        self.allees = []                                          # (a, b, demi-largeur)
        for g in self.guichets:
            a = g.c + g.devant * 2.2
            if self.trottoir(g.coins(0.5)).min() > 0.5 and self.chaussee(a[None])[0] > FACADE:   # loin de la rue : une allée de dalles l'y mène
                t = np.linspace(0, 40, 401)
                s = self.chaussee(a + g.devant * t[:, None])
                k = np.argmax(s < 0.55) if (s < 0.55).any() else None
                if k:
                    self.allees.append((a, a + g.devant * t[k], 1.5))
        self.parvis += [(g.c + g.devant * 0.7, 6.0, 5.2, g.angle) for g in self.guichets]
        for p in self.pieces:                                     # un banc ou un panneau posé dans l'herbe garde les pieds au sec
            if p["part"] in ("sign", "bench"):
                q = np.array([p["p"][0], -p["p"][1]])
                if self.trottoir(q[None])[0] > -0.5:
                    self.parvis.append((q, 1.9, 1.5, -math.radians(p["yaw_deg"])))

    # -------------------------------------------------------------- distances
    def par_rue(self, P, rues=None):
        """Distance signée à la chaussée de chaque rue : (rues, points)."""
        rues = self.toutes if rues is None else rues
        return np.array([np.min([distance_segment(P, a, b) for a, b in r.segments()], 0) - r.demi for r in rues])

    def chaussee(self, P, conge=1.7):
        """Distance signée à la chaussée, rues et places réunies : négative dessus."""
        d = self.par_rue(P)
        out = d[0]
        for e in d[1:]:
            out = union_douce(out, e, conge)
        for _, c, r in self.places:
            out = union_douce(out, np.hypot(P[..., 0] - c[0], P[..., 1] - c[1]) - (0.93 * r - 0.9), conge)
        return out

    def trottoir(self, P, parvis=True):
        """Distance signée au bord extérieur des trottoirs : le pied des façades. Sans `parvis`, les rues et les places seules."""
        d = self.par_rue(P) - FACADE
        out = d.min(0)
        for _, c, r in self.places:
            out = union_douce(out, np.hypot(P[..., 0] - c[0], P[..., 1] - c[1]) - (r + 1.0), 0.8)
        if not parvis:
            return out
        for c, l, p, a in self.parvis:
            out = union_douce(out, distance_rectangle(P, c, l, p, a), 0.8)
        for a, b, w in self.allees:
            out = union_douce(out, distance_segment(P, a, b) - w, 0.8)
        return out

    def rive(self, P):
        """Distance au bord du plateau, positive dedans. Exacte à moins de six mètres du bord, bornée au-delà."""
        P = np.asarray(P, float)
        hx, hy = self.ville["half_m"]
        n = self.ville["power"]
        u, v = np.abs(P[..., 0]) / hx, np.abs(P[..., 1]) / hy
        r = (u ** n + v ** n) ** (1 / n)
        out = np.where(r < 1, 6.0, -6.0)
        pres = np.abs(1 - r) * hy < 9.0
        if pres.any():
            q = P[pres]
            a, b = self.contour, np.roll(self.contour, -1, axis=0)
            best = np.full(len(q), 1e9)
            for p0, p1 in zip(a, b):
                best = np.minimum(best, distance_segment(q, p0, p1))
            out[pres] = np.clip(np.where(r[pres] < 1, best, -best), -6, 6)
        return out

    def dans_rampe(self, P, marge=0.0):
        x1 = self.terrasse[1]
        out = np.zeros(P.shape[:-1], bool)
        for a, b, l, _ in self.rampes:
            out |= (P[..., 0] > x1 - marge) & (P[..., 0] < a[0] + marge) & (np.abs(P[..., 1] - a[1]) < l / 2 + marge)
        return out

    def dans_ville(self, P):
        return (self.rive(P) > 0) & ~self.dans_rampe(P)

    # -------------------------------------------------------------- carrefours
    @cached_property
    def carrefours(self):
        """(centre, rayon libre, haute) de chaque croisement de deux rues, hors des places."""
        out = []
        for i, r in enumerate(self.rues):
            for s in self.rues[i + 1:]:
                if r.haute != s.haute:
                    continue
                for a, b in r.segments():
                    for c, d in s.segments():
                        u, v = b - a, d - c
                        det = u[0] * v[1] - u[1] * v[0]
                        if abs(det) < 0.5 * np.linalg.norm(u) * np.linalg.norm(v):
                            continue
                        w = c - a
                        t, q = (w[0] * v[1] - w[1] * v[0]) / det, (w[0] * u[1] - w[1] * u[0]) / det
                        if -1e-3 <= t <= 1.001 and -1e-3 <= q <= 1.001:
                            p = a + u * t
                            if all(np.hypot(*(p - k)) > rr + 3 for _, k, rr in self.places) and all(np.hypot(*(p - o[0])) > 4 for o in out):
                                out.append((p, min(r.demi, s.demi), r.haute))
        return out

    # -------------------------------------------------------------- côtes du Titan
    @cached_property
    def _cotes(self):
        return self._poser_cotes()

    def cotes(self):
        """Où l'os enjambe la rue : (nom d'actif, centre, angle), X de l'objet en travers de la rue. Le sol en porte la trace."""
        return [(n, c.copy(), a) for n, c, a in self._cotes]

    def _poser_cotes(self):
        out = [("SM_AEL_OST_Cote_Avenue", np.array([x, 0.0]), math.pi / 2) for x in COTES_AVENUE]
        portes = np.array([h.seuil for h in self.maisons])
        for r in self.rues:
            if not 6 <= r.largeur <= 8:
                continue
            for a, b in r.segments():
                lo = float(np.linalg.norm(b - a))
                if lo < 24:
                    continue
                d = (b - a) / lo
                n = np.array([-d[1], d[0]])
                s = np.arange(10.0, lo - 10.0, 0.25)
                c = a + d * s[:, None]
                note = np.full(len(s), 9.0)
                for sens in (-1, 1):
                    pied = c + n * sens * 4.1
                    for h in self.maisons:
                        note = np.minimum(note, (h.distance(pied) - 0.33) * 40)
                    note = np.minimum(note, np.min(np.hypot(pied[:, None, 0] - portes[None, :, 0], pied[:, None, 1] - portes[None, :, 1]), 1) - 1.35)
                note = np.minimum(note, np.min(np.hypot(c[:, None, 0] - self.lampes[None, :, 0], c[:, None, 1] - self.lampes[None, :, 1]), 1) - 2.4)
                for q, w, haute in self.carrefours:
                    note = np.minimum(note, np.hypot(*(c - q).T) - 9.0)
                for q, _ in self.arbres:
                    note = np.minimum(note, np.hypot(*(c - q).T) - 5.5)
                for g in self.guichets + self.terrains:
                    note = np.minimum(note, (g.distance(c) - 5.0) * 4)
                for _, k, rr in self.places:
                    note = np.minimum(note, np.hypot(*(c - k).T) - rr - 5)
                # Une tous les soixante mètres au plus, là où elle a le plus de place.
                ok = note > 0
                while ok.any():
                    k = int(np.argmax(np.where(ok, np.minimum(note, 1.2) - 0.004 * np.abs((s - 30) % 60 - 30), -1e9)))
                    out.append(("SM_AEL_OST_Cote_Ruelle", c[k].copy(), math.atan2(n[1], n[0])))
                    ok &= np.abs(s - s[k]) > 56
        return out


@lru_cache(maxsize=2)
def plan(ident="city_ostrelle") -> Plan:
    return Plan(lire(ident))
