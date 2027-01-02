"""Une journée sur le quai : qui est où, à quelle seconde, par quel chemin.

La journée est écrite d'avance, pas tirée au hasard pendant la partie : à toute heure, la place de chacun ne dépend que du temps.
On peut donc reprendre au milieu, tout vérifier avant de livrer, et deux joueurs voient la même chose.

Chacun suit ses envies du moment (`programmes.json`), choisit une place (`lieux.json`), cherche un chemin, et ne part que si
personne ne sera sur sa route. Les envies à plusieurs (causer, jouer, danser, faire la queue) emmènent ceux qui sont libres.
Ce que les gens font de leurs mains et de leurs yeux vient ensuite (`gestuelle.py`), puis l'écriture du fichier (`partition.py`).
"""
from __future__ import annotations

import heapq
import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from numba import njit

from .terrain import Terrain

ICI = Path(__file__).parent
JOUR, DEBUT = 1440.0, 240.0             # une journée en secondes réelles ; elle est écrite de 4 h à 4 h
DT, FIN = 0.25, 0.05                    # pas de la table des présences, pas du calcul d'une marche
RAYON = {"homme": 0.31, "femme": 0.30, "enfant": 0.23}
MARGE = 130.0                           # au-delà de minuit passé, de quoi finir ce qui est commencé
ASSEOIR = 0.9                           # le temps de s'asseoir ou de se lever
MUSIQUE = ((11.95, 12.85), (15.05, 16.45), (19.97, 24.0))
AISE = 0.05                              # ce qu'on laisse en plus entre deux épaules qui se croisent
AMPLE = {"danser": 0.40, "conte": 0.10, "causer": 0.06}   # en mètres : on passe plus au large de qui danse, mime ou raconte
ACCUEIL = (700.0, 790.0, 2.7)           # à midi, le héros apparaît au milieu de la rue : personne ne s'y tient


def charge(nom: str) -> dict:
    return json.loads((ICI / nom).read_text(encoding="utf-8"))


def ecart(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0


@njit(cache=True)
def _avance(P, cap0, cap1, v, dt):
    """Marche le long de P. Une ligne (x, y, cap) toutes les dt secondes : départ et arrêt progressifs, le corps pivote avant d'avancer."""
    n = len(P)
    S = np.zeros(n)
    for k in range(1, n):
        S[k] = S[k - 1] + math.hypot(P[k, 0] - P[k - 1, 0], P[k, 1] - P[k - 1, 1])
    L = S[-1]
    nmax = int((L / max(v, 0.1) * 5 + 25) / dt)
    R = np.empty((nmax, 3))
    s, cap, vit, a, m, acc = 0.0, cap0, 0.0, 0, 0, v / 0.40
    while m < nmax:
        while a < n - 2 and S[a + 1] <= s:
            a += 1
        q = min((s - S[a]) / max(S[a + 1] - S[a], 1e-9), 1.0)
        x, y = P[a, 0] + q * (P[a + 1, 0] - P[a, 0]), P[a, 1] + q * (P[a + 1, 1] - P[a, 1])
        R[m, 0], R[m, 1], R[m, 2] = x, y, cap
        m += 1
        reste = L - s
        if reste < 1e-4 and abs((cap1 - cap + 180.0) % 360.0 - 180.0) < 0.6:
            break
        vise = cap1
        if reste > 0.04:                                       # le regard des pieds porte 35 cm plus loin
            l, b = min(s + 0.35, L), a
            while b < n - 2 and S[b + 1] <= l:
                b += 1
            w = min((l - S[b]) / max(S[b + 1] - S[b], 1e-9), 1.0)
            X, Y = P[b, 0] + w * (P[b + 1, 0] - P[b, 0]), P[b, 1] + w * (P[b + 1, 1] - P[b, 1])
            vise = math.degrees(math.atan2(Y - y, X - x))
            if reste < 0.8:                                    # les derniers pas tournent déjà vers la place
                e = (cap1 - vise + 180.0) % 360.0 - 180.0
                if abs(e) < 120.0:
                    vise += e * (1.0 - reste / 0.8) ** 2
        e = (vise - cap + 180.0) % 360.0 - 180.0
        cap += math.copysign(max(min(abs(e) * 6.0, 230.0) * dt, min(abs(e), 12.0 * dt)), e)
        vv = v * max(0.12, math.cos(math.radians(min(abs(e), 90.0))))
        vv = min(vv, math.sqrt(1.6 * acc * reste) + 0.06)
        vit += min(max(vv - vit, -1.6 * acc * dt), acc * dt)
        s = min(L, s + vit * dt)
    return R[:m]


@njit(cache=True)
def _premier(Q, ampleur, x, y, seuil, marge, passe):
    """La première image où quelqu'un s'approche trop du marcheur, et qui. Entre deux images chacun avance tout droit :
    un enfant qui court fait un demi-mètre, et l'on se toucherait sans qu'aucune image ne le dise."""
    for k in range(len(x)):
        for q in range(Q.shape[1]):
            if passe[q]:
                continue
            ax, ay = Q[k, q, 0] - x[k], Q[k, q, 1] - y[k]
            if ax != ax:
                continue
            d = ax * ax + ay * ay
            if k + 1 < len(x):
                bx, by = Q[k + 1, q, 0] - x[k + 1] - ax, Q[k + 1, q, 1] - y[k + 1] - ay
                n = bx * bx + by * by
                if n > 1e-12:                                  # faux aussi pour un absent
                    s = -(ax * bx + ay * by) / n
                    if 0 < s < 1:
                        d = min(d, (ax + s * bx) ** 2 + (ay + s * by) ** 2)
            if d < (seuil[q] + ampleur[k, q] + marge[k]) ** 2:
                return k, q
    return -1, -1


@dataclass
class Place:
    x: float
    y: float
    cap: float
    lieu: str
    rang: int = 0
    acces: tuple | None = None          # d'où l'on gagne sa place tout droit, quand elle est derrière un étal
    siege: float | None = None          # hauteur du siège, en cm

    @property
    def nom(self):
        return f"{self.lieu}#{self.rang}"


@dataclass
class Acte:
    """Une marche (`trace` : lignes t, x, y, cap) ou un séjour à une place."""
    quoi: str
    t0: float
    t1: float
    place: Place | None = None
    trace: np.ndarray | None = None
    envie: str = ""
    groupe: int | None = None
    role: str = ""
    allure: str = "marche"              # le geste de marche
    vitesse: float = 1.0                # en m/s
    objet: str | None = None
    avec: list = field(default_factory=list)


@dataclass
class Personne:
    id: str
    rang: int
    carrure: str
    taille: float
    rayon: float
    jupe: bool
    allure: str
    v: float
    course: float
    blocs: list
    nuit: str | None
    amis: list
    ancien: bool = False
    x: float = math.nan
    y: float = math.nan
    cap: float = 0.0
    place: Place | None = None
    hors: bool = True
    libre: float = DEBUT
    derniere: str = ""
    porte: int | None = None
    ronde: dict = field(default_factory=dict)


class Lieux:
    """Les places, suivies de leur repère : si la carte bouge une maison, ses places bougent avec elle."""

    def __init__(self, d: dict, objets: dict | None = None):
        self.d, self.objets = d, objets or {}
        self.etals, self.cercles, self.lisses, self.sieges, self.postes, self.piles = {}, {}, {}, {}, {}, {}
        for n, e in d["etals"].items():
            x, y, c = self._place(e, e["tient"])
            r = math.radians(c)
            self.etals[n] = {"tient": Place(x, y, c, f"etal:{n}", 0, (x - 2.3 * math.cos(r), y - 2.3 * math.sin(r))),
                             "clients": [Place(*self._place(e, p), f"client:{n}", k) for k, p in enumerate(e["clients"])], "ouvre": e["ouvre"]}
        for n, e in d["cercles"].items():
            x, y, c = self._place(e, [*e["centre"], 0.0])
            L = []
            for k in range(e["places"]):
                a = math.radians(c + 360.0 * (k + 0.25) / e["places"])
                L.append(Place(x + e["rayon"] * math.cos(a), y + e["rayon"] * math.sin(a), ecart(math.degrees(a) + 180.0), f"cercle:{n}", k))
            self.cercles[n] = L
        for n, e in d["lisses"].items():
            (x0, y0), (x1, y1) = e["de"], e["a"]
            m = int(math.hypot(x1 - x0, y1 - y0) / e["pas"]) + 1
            self.lisses[n] = [Place(x0 + (x1 - x0) * k / max(m - 1, 1), y0 + (y1 - y0) * k / max(m - 1, 1), e["cap"], f"lisse:{n}", k) for k in range(m)]
        for n, e in d["sieges"].items():
            self.sieges[n] = [Place(*self._place(e, p), f"siege:{n}", k, None, e["hauteur"]) for k, p in enumerate(e["places"])]
        for n, e in d["postes"].items():
            self.postes[n] = [Place(*self._place(e, p), f"poste:{n}", k) for k, p in enumerate(e["places"])]
        for n, e in d["piles"].items():
            self.piles[n] = {"places": [Place(*self._place(e, p), f"pile:{n}", k) for k, p in enumerate(e["places"])],
                             "reserve": [self._place(e, [*p, 0.0]) for p in e["reserve"]], "hauteur": e["hauteur"]}
        self.pistes = [[Place(*q, f"piste:{k}", j) for j, q in enumerate(p)] for k, p in enumerate(d["pistes"]["places"])]
        self.sorties = {n: [Place(*p, f"sortie:{n}", k) for k, p in enumerate(e["places"])] for n, e in d["sorties"].items()}
        self.rondes = d["rondes"]
        m = d.get("meubles", {})
        self.meubles = [tuple(v) for g in ("a_nous", "annonces") for v in m.get(g, {}).values()]
        self.cour = [tuple(p) for p in d["cour_de_jeu"]]
        a = d["arcs"]["musique"]
        self.arc = []
        for r, a0, a1 in a["rangs"]:
            m = max(int(math.radians(a1 - a0) * r / a["pas"]), 1)
            for k in range(m + 1):
                b = math.radians(a0 + (a1 - a0) * k / m)
                self.arc.append(Place(a["centre"][0] + r * math.cos(b), a["centre"][1] + r * math.sin(b), ecart(math.degrees(b) + 180.0), "arc:musique", len(self.arc)))

    def _place(self, e, p):
        x, y, c = p
        o = self.objets.get(e.get("ancre"))
        if o is None:
            return float(x), float(y), float(c)
        x0, y0, c0 = self.d["ancres"][e["ancre"]]
        r = math.radians(o["cap"] - c0)
        dx, dy = x - x0, y - y0
        return o["position"][0] + dx * math.cos(r) - dy * math.sin(r), o["position"][1] + dx * math.sin(r) + dy * math.cos(r), ecart(c + o["cap"] - c0)


class Journee:
    def __init__(self, terrain: Terrain, ids=None, graine=1301, lieux=None, programmes=None, fiches=None, mesures=None):
        self.hasard = random.Random(graine)
        self.prog = programmes or charge("programmes.json")
        self.mes = mesures or charge("mesures_gestes.json")
        self.lieux = Lieux(lieux or charge("lieux.json"), getattr(terrain, "objets", None))
        self.terrain = terrain.encombre(self.lieux.meubles)
        H = {h["id"]: h for h in (fiches or charge("habitants.json"))["habitants"]}
        ids = [i for i in self.prog["profils"]["rang"] if ids is None or i in ids]
        self.gens = [self._personne(k, H[i]) for k, i in enumerate(ids)]
        self.n = len(self.gens)
        self.rang = {p.id: k for k, p in enumerate(self.gens)}
        self.N = int((JOUR + MARGE) / DT) + 1
        self.pos = np.full((self.N, self.n + 1, 2), np.nan)     # la dernière colonne est le héros qui arrive
        self.ampleur = np.zeros((self.N, self.n + 1), np.float32)   # la place que prennent les bras de qui danse, en plus de ses épaules
        self.rayons = np.array([p.rayon for p in self.gens] + [ACCUEIL[2]])
        hx, hy = self.lieux.d["depart_du_heros"]["pos"]
        self.pos[self._k(ACCUEIL[0]):self._k(ACCUEIL[1]), self.n] = hx, hy
        b = self.lieux.d["bande_du_heros"]
        self.bande = (b["y"][0], b["y"][1], b["poids"])
        self.actes: list[list[Acte]] = [[] for _ in self.gens]
        self.groupes: dict[int, dict] = {}
        self.file: list[dict] = []
        self.soucis: list[tuple] = []
        self.caisses = self._caisses()
        self._memo: dict = {}

    def _personne(self, k, h) -> Personne:
        g = self.prog["gens"][h["id"]]
        m = self.mes[h["carrure"]]
        geste, f = g.get("allure", ["marche", 1.0])
        pieces = {x["piece"] for x in h["tenue"]}
        pas = random.Random(h["id"]).uniform(1.06, 1.18) if geste not in ("marche_vieux",) else 1.0
        return Personne(h["id"], k, h["carrure"], h["taille"], RAYON[h["carrure"]] + 0.02 * bool(pieces & {"robe", "jupe"}), bool(pieces & {"robe", "jupe"}), geste,
                        m[geste]["vitesse"] / 100 * h["taille"] * f * pas, m["court"]["vitesse"] / 100 * h["taille"], g["blocs"], g.get("nuit"), g["amis"], h["corps"].get("age", 0.5) > 0.78)

    def _caisses(self):
        """Dix caisses, d'abord au treuil ; chacune garde la suite de ses places."""
        L = []
        for x, y, c in self.lieux.piles["treuil"]["reserve"]:
            for e in range(self.lieux.piles["treuil"]["hauteur"]):
                L.append({"pile": "treuil", "case": len(L), "depuis": DEBUT - 1000.0, "suite": [(DEBUT, "treuil", len(L))]})
        return L

    # ---- la table des présences
    @staticmethod
    def _k(t):
        return max(int(math.ceil((t - DEBUT) / DT - 1e-6)), 0)

    def _tient(self, i, t, x, y):
        """À partir de t, et jusqu'à nouvel ordre, la personne est là."""
        self.pos[self._k(t):, i] = x, y

    def _inscrit(self, i, t, M):
        k0, k1 = self._k(t), min(self._k(t + (len(M) - 1) * FIN), self.N - 1)
        T = DEBUT + np.arange(k0, k1 + 1) * DT - t
        h = np.arange(len(M)) * FIN
        self.pos[k0:k1 + 1, i, 0], self.pos[k0:k1 + 1, i, 1] = np.interp(T, h, M[:, 0]), np.interp(T, h, M[:, 1])
        self.pos[k1 + 1:, i] = M[-1, :2]

    def _pres(self, i, x, y, t0, t1, marge=0.02, sauf=()):
        """Qui passe trop près de ce point entre t0 et t1 : la première seconde où cela arrive, ou rien."""
        k0, k1 = self._k(t0), min(self._k(t1) + 1, self.N)
        n = k1 - k0
        if n <= 0:
            return None
        passe = np.zeros(self.n + 1, bool)
        passe[[i, *sauf]] = True
        k, _ = _premier(self.pos[k0:k1], self.ampleur[k0:k1], np.full(n, float(x)), np.full(n, float(y)), self.rayons + self.gens[i].rayon, np.full(n, float(marge)), passe)
        return None if k < 0 else DEBUT + (k0 + k) * DT

    def _heurt(self, i, t, M, sauf=(), large=0.0):
        k0, k1 = self._k(t), min(self._k(t + (len(M) - 1) * FIN), self.N - 1)
        T = DEBUT + np.arange(k0, k1 + 1) * DT - t
        h = np.arange(len(M)) * FIN
        x, y = np.interp(T, h, M[:, 0]), np.interp(T, h, M[:, 1])
        passe = np.zeros(self.n + 1, bool)
        passe[[i, *sauf]] = True
        bout = np.minimum(np.arange(len(x)), np.arange(len(x))[::-1]) * DT       # en chemin, une main de plus ; au départ et à l'arrivée, l'épaule suffit
        k, q = _premier(self.pos[k0:k1 + 1], self.ampleur[k0:k1 + 1], x, y, self.rayons + self.gens[i].rayon, np.maximum(large, AISE * np.clip(bout - 0.5, 0, 1)), passe)
        return None if k < 0 else (float(self.pos[k0 + k, q, 0]), float(self.pos[k0 + k, q, 1]), q, float(self.ampleur[k0 + k, q]))

    def _tranquille(self, i, t1, sauf=()):
        """Personne ne traversera la place occupée d'ici à t1."""
        a, p = self.actes[i][-1], self.gens[i]
        return self._pres(i, p.x, p.y, a.t0, t1, 0.0, sauf) is None

    def _arretes(self, i, t0, t1, sauf=()):
        """Ceux qui ne bougent pas pendant ce temps-là : on les contourne."""
        k0, k1 = self._k(t0), min(self._k(t1) + 1, self.N)
        Q = self.pos[k0:k1]
        r = []
        for q in range(self.n + 1):
            if q == i or q in sauf:
                continue
            c = Q[:, q]
            la = np.isfinite(c[:, 0])
            if not la.any():
                continue
            c = c[la]
            if np.ptp(c[:, 0]) < 0.05 and np.ptp(c[:, 1]) < 0.05:
                r.append((c[0, 0], c[0, 1], self.rayons[q] + float(self.ampleur[k0:k1, q].max()) + self.gens[i].rayon + 0.05))
        return r

    # ---- aller quelque part
    def _pied(self, i, place: Place):
        """Où l'on se tient debout pour occuper la place : devant le siège, pour une place assise."""
        if place.siege is None:
            return place.x, place.y
        d = self.mes[self.gens[i].carrure]["assis" if place.siege < 55 else "assis_parle"]["pieds"] / 100 * self.gens[i].taille
        r = math.radians(place.cap)
        return place.x + d * math.cos(r), place.y + d * math.sin(r)

    def _porte_de(self, i, place: Place | None, x, y):
        """Le point d'où part ou arrive la marche libre : l'accès, si la place est derrière un étal."""
        if place is not None and place.acces is not None:
            return self.terrain.proche(*place.acces, 2.0) or place.acces
        if self.terrain.distance(x, y) > 0:
            return x, y
        return self.terrain.proche(x, y, 1.6) or (x, y)

    def _trajet(self, i, place: Place, t0, v, murs=(), sauf=()):
        p = self.gens[i]
        bx, by = self._pied(i, place)
        if p.place is not None and p.place.nom == place.nom:
            return np.array([[p.x, p.y], [bx, by]])
        a, b = self._porte_de(i, p.place, p.x, p.y), self._porte_de(i, place, bx, by)
        duree = math.hypot(bx - p.x, by - p.y) / v * 1.35 + 4.0
        P = self.terrain.chemin(a, b, self._arretes(i, t0, t0 + duree, sauf) + [m[:3] for m in murs if math.isinf(m[3])], [m for m in murs if not math.isinf(m[3])], self.bande)
        if P is None:
            return None
        L = [P]
        if math.hypot(a[0] - p.x, a[1] - p.y) > 0.05:
            L.insert(0, np.array([[p.x, p.y]]))
        if math.hypot(b[0] - bx, b[1] - by) > 0.05:
            L.append(np.array([[bx, by]]))
        return np.concatenate(L)

    def _va(self, i, t, place: Place, v=None, sauf=(), retards=(0, 1.0, 2.0, 3.5, 5.0, 7.0, 10.0, 14.0), large=0.0):
        """Le départ et la marche jusqu'à la place, sans toucher personne ; rien si c'est impossible."""
        p = self.gens[i]
        v = v or p.v
        for r in retards:
            t0 = t + r
            if r and not p.hors and self._pres(i, p.x, p.y, t, t0, 0.0, sauf):
                return None
            murs = []
            for _ in range(4):
                P = self._trajet(i, place, t0, v, murs, sauf)
                if P is None:
                    break
                M = _avance(P, p.cap, place.cap, v, FIN)
                h = self._heurt(i, t0, M, sauf, large)
                if h is None:
                    return t0, M
                murs.append((h[0], h[1], self.rayons[h[2]] + h[3] + p.rayon + 0.12, math.inf if math.hypot(h[0] - p.x, h[1] - p.y) > 0.8 else 4.0))
        return None

    def _entre(self, i, t):
        """La personne arrive sur le quai : elle apparaît à une sortie libre."""
        p = self.gens[i]
        L = self.lieux.sorties["ouest" if p.rang % 2 else "est"] + self.lieux.sorties["est" if p.rang % 2 else "ouest"]
        for s in L:
            if self._pres(i, s.x, s.y, t, t + 3.0, 0.3) is None:
                p.x, p.y, p.cap, p.place = s.x, s.y, s.cap, s
                return True
        return False

    def _pose(self, i, t, place: Place, duree, envie, groupe=None, role="", jusque=None, allure=None, v=None, objet=None, sauf=(), calme=None, large=0.0, objet_la=None):
        """Va à la place et y reste. Rend l'heure d'arrivée, ou rien si la place ou la route ne sont pas libres."""
        p = self.gens[i]
        garde = (p.x, p.y, p.cap, p.place)
        if p.hors and not self._entre(i, t):
            return None
        px, py = self._pied(i, place)
        meme = p.place is not None and p.place.nom == place.nom
        if meme:
            t0, M = t, None
            arrivee = t
        else:
            r = self._va(i, t, place, v, sauf, large=large)
            if r is None:
                p.x, p.y, p.cap, p.place = garde
                return None
            t0, M = r
            arrivee = t0 + (len(M) - 1) * FIN
        fin = max(arrivee + duree, arrivee + 1.0) if jusque is None else max(jusque, arrivee + 1.0)
        if self._promise(i, place, arrivee, sauf) or self._pres(i, px, py, arrivee, min(fin, arrivee + (calme or 1e9)) + 4.0, 0.0, sauf) is not None:
            p.x, p.y, p.cap, p.place = garde
            return None
        entrait = p.hors
        if M is not None:
            depart = p.place
            if not entrait and t0 > t:
                self._reste_encore(i, t, t0)
            if entrait:
                self.pos[self._k(t0):, i] = np.nan
            self._inscrit(i, t0, M)
            self.actes[i].append(Acte("marche", t0, arrivee, place, np.column_stack([t0 + np.arange(len(M)) * FIN, M]), envie, groupe, role, allure or p.allure, v or p.v, objet))
            self.actes[i][-1].avec = [depart]
        p.hors = False
        p.x, p.y, p.cap, p.place = px, py, place.cap, place
        self._tient(i, arrivee, px, py)
        self.ampleur[self._k(arrivee):, i] = 0.0
        self.ampleur[self._k(arrivee):self._k(fin), i] = AMPLE.get(envie, 0.0)
        self.actes[i].append(Acte("reste", arrivee, fin, place, None, envie, groupe, role, objet=objet_la))
        p.libre = fin
        p.derniere = envie
        return arrivee

    def _promise(self, i, place, arrivee, sauf=()):
        """Quelqu'un marche déjà vers cette place, ou l'occupe encore : la prendre « en attendant » enferme les deux, l'un sur le siège, l'autre devant."""
        for j, L in enumerate(self.actes):
            if j != i and j not in sauf and L and L[-1].place is not None and L[-1].place.nom == place.nom and L[-1].t1 > arrivee - 2.0:
                return True
        return False

    def _reste_encore(self, i, t, t1):
        a = self.actes[i][-1] if self.actes[i] else None
        if a is not None and a.quoi == "reste":
            a.t1 = t1

    def _prolonge(self, i, t1):
        """Repousse la fin du séjour en cours."""
        a = self.actes[i][-1]
        a.t1 = self.gens[i].libre = t1
        self.ampleur[self._k(a.t0):, i] = 0.0
        self.ampleur[self._k(a.t0):self._k(t1), i] = AMPLE.get(a.envie, 0.0)

    # ---- se souvenir, pour défaire ce qui n'aboutit pas
    def _photo(self, L):
        return [(j, self.pos[:, j].copy(), self.ampleur[:, j].copy(), {k: v for k, v in self.gens[j].__dict__.items() if k != "ronde"}, dict(self.gens[j].ronde), len(self.actes[j]), self.actes[j][-1].t1 if self.actes[j] else None) for j in L]

    def _defait(self, photo):
        for j, q, a, d, r, m, t1 in photo:
            self.pos[:, j], self.ampleur[:, j] = q, a
            self.gens[j].__dict__.update(d)
            self.gens[j].ronde = r
            del self.actes[j][m:]
            if self.actes[j]:
                self.actes[j][-1].t1 = t1

    # ---- envies
    def bloc(self, i, t):
        h = t / 60.0
        for h0, h1, e in self.gens[i].blocs:
            if h0 - 1e-6 <= h < h1 - 1e-6:
                if isinstance(e, str):
                    e = self.prog["humeurs"].get(e, {e: 1.0})
                return h0 * 60, h1 * 60, e
        return 1680.0, 1680.0 + MARGE, {"chez_soi": 1.0}

    def _veut(self, i, t, nom):
        return any(k.partition(":")[0] == nom for k in self.bloc(i, t)[2])

    def joue(self):
        for i, p in enumerate(self.gens):
            if p.nuit:                                         # celui qui veille est déjà à son poste quand la journée commence
                s = self._places_de(p.nuit)[0]
                p.hors, p.x, p.y, p.cap, p.place, p.libre = False, s.x, s.y, s.cap, s, DEBUT + 20
                self._tient(i, DEBUT, s.x, s.y)
                self.actes[i].append(Acte("reste", DEBUT, p.libre, s, None, p.nuit))
        tas = [(p.libre, i) for i, p in enumerate(self.gens)]
        heapq.heapify(tas)
        while tas:
            t, i = heapq.heappop(tas)
            if abs(t - self.gens[i].libre) > 1e-9 or t >= DEBUT + JOUR - 1e-6:
                continue
            avant = [p.libre for p in self.gens]
            if not self._decide(i, t):
                self._patiente(i, t)
            for j, p in enumerate(self.gens):
                if p.libre != avant[j]:
                    heapq.heappush(tas, (p.libre, j))
        self._ferme()
        return self

    def _decide(self, i, t):
        p = self.gens[i]
        h0, h1, envies = self.bloc(i, t)
        L = []
        for e, poids in envies.items():
            if e == p.derniere and len(envies) > 1:
                poids *= 0.45
            L.append((-math.log(max(self.hasard.random(), 1e-12)) / poids, e))
        for _, e in sorted(L):
            nom, _, arg = e.partition(":")
            if getattr(self, "_" + nom)(i, t, arg, h1, e):
                return True
        return False

    def _patiente(self, i, t, d=2.5):
        p = self.gens[i]
        if p.hors:
            p.libre = t + d
            return
        q = self._pres(i, p.x, p.y, t, t + d + 1.0, 0.0)
        if q is not None and not self._ecarte(i, t):
            self.soucis.append((round(t, 1), p.id, p.place.nom if p.place else "", "quelqu'un passe trop près"))
        if p.libre <= t:
            self._prolonge(i, t + d)

    def _ecarte(self, i, t):
        """On gêne : on fait un pas de côté vers un endroit tranquille."""
        p = self.gens[i]
        for r in (0.9, 1.4, 2.0, 3.0):
            for a in self.hasard.sample(range(0, 360, 30), 12):
                x, y = p.x + r * math.cos(math.radians(a)), p.y + r * math.sin(math.radians(a))
                if self.terrain.distance(x, y) > 0.1 and self._pres(i, x, y, t, t + 9.0, 0.05) is None:
                    if self._pose(i, t, Place(x, y, p.cap, "ecart", int(t * 4)), 2.5, "flaner"):
                        return True
        return False

    def _places_de(self, e):
        nom, _, arg = e.partition(":")
        if nom == "poste" or nom == "musique":
            return self.lieux.postes[arg if nom == "poste" else "musique_" + arg]
        return self.lieux.sieges[arg]

    def _essaie(self, i, t, places, duree, envie, n=4, loin=14.0, **k):
        """Parmi ces places, une des plus proches ; le hasard évite que tout le monde prenne la même."""
        p = self.gens[i]
        x, y = (p.x, p.y) if not p.hors else (-145.0, -4.0)
        L = sorted(places, key=lambda s: math.hypot(s.x - x, s.y - y) + self.hasard.random() * loin)
        for s in L[:n]:
            d = self.hasard.uniform(*duree)
            if self._pose(i, t, s, d, envie, **k) is not None:
                return True
        return False

    def _chez_soi(self, i, t, arg, h1, e):
        p = self.gens[i]
        retour = min(h1 + self.hasard.uniform(0, 20), DEBUT + JOUR)
        if p.hors:
            p.libre = retour
            return True
        cote = ["ouest", "est"] if p.x < -142 else ["est", "ouest"]
        for s in [q for c in cote for q in self.lieux.sorties[c]]:
            if self._pose(i, t, s, 1.0, "chez_soi", calme=1.0) is not None:
                a = self.actes[i].pop()
                p.hors, p.libre, p.place = True, max(retour, a.t0 + 5), None
                self.pos[self._k(a.t0 + 1.2):, i] = np.nan      # la place reste prise le temps que la personne ait disparu
                return True
        return False

    def _etal(self, i, t, arg, h1, e):
        s = self.lieux.etals[arg]["tient"]
        return self._pose(i, t, s, 0, e, jusque=min(t + self.hasard.uniform(50, 110), h1 + self.hasard.uniform(0, 10)), calme=5.0) is not None

    def _tenu(self, arg, t):
        """L'étal est-il tenu à cette heure ?"""
        for p in self.gens:
            if p.place is not None and p.place.lieu == "etal:" + arg and not p.hors and self.bloc(p.rang, t)[2].get("etal:" + arg):
                return p
        return None

    def _acheter(self, i, t, arg, h1, e):
        L = [arg] if arg else list(self.lieux.etals)
        places = [s for n in L if (v := self._tenu(n, t + 15)) is not None and v.rang != i for s in self.lieux.etals[n]["clients"]]
        return self._essaie(i, t, places, (15, 32), "acheter", n=3)

    def _poste(self, i, t, arg, h1, e):
        L = list(self.lieux.postes[arg])
        fixe = len(L) == 1 or len(self.bloc(i, t)[2]) == 1
        d = (45, 100) if fixe else (28, 65)
        p = self.gens[i]
        if p.place is not None and len(L) > 1 and p.place.lieu == "poste:" + arg and self.hasard.random() < 0.7:
            L = [s for s in L if s.nom != p.place.nom]
        if fixe:
            return any(self._pose(i, t, s, 0, e, jusque=min(t + self.hasard.uniform(*d), max(h1, t + 3) + (0 if h1 >= 1680 else self.hasard.uniform(0, 8))), calme=5.0) is not None for s in L)
        return self._essaie(i, t, L, d, e)

    def _siege(self, i, t, arg, h1, e):
        L = self.lieux.sieges[arg] if arg else self.lieux.sieges["margelle"] + self.lieux.sieges["banc_parvis"] + self.lieux.sieges["banc_mer"]
        fixe = arg.startswith("tabouret")
        return self._essaie(i, t, L, (70, 140) if fixe else (45, 110), e if fixe else "siege", loin=8.0)

    def _mer(self, i, t, arg, h1, e):
        L = self.lieux.lisses[arg] if arg else [s for l in self.lieux.lisses.values() for s in l]
        return self._essaie(i, t, L, (25, 60), "mer", n=3, loin=10.0)

    def _flaner(self, i, t, arg, h1, e):
        return self._essaie(i, t, self.lieux.postes["flanerie"], (6, 15), "flaner", n=3, loin=30.0)

    def _vitrine(self, i, t, arg, h1, e):
        return self._essaie(i, t, self.lieux.postes["vitrine"], (9, 20), "vitrine", n=3, loin=20.0)

    def _ecouter(self, i, t, arg, h1, e):
        if not any(a * 60 <= t + 8 and t + 25 < b * 60 for a, b in MUSIQUE):
            return False
        return self._essaie(i, t, self.lieux.arc, (35, 85), "ecouter", n=5, loin=5.0)

    def _musique(self, i, t, arg, h1, e):
        s = self._places_de(e)[0] if arg != "violon" else self.lieux.sieges["tabouret_violon"][0]
        return self._pose(i, t, s, 0, e, jusque=h1 + self.hasard.uniform(0, 6), calme=5.0) is not None

    def _ronde(self, i, t, arg, h1, e, geste=None):
        p, L = self.gens[i], self.lieux.rondes[arg]
        k = p.ronde.get(arg, 0)
        for d in range(len(L)):
            x, y = L[(k + d) % len(L)]
            x1, y1 = L[(k + d + 1) % len(L)]
            s = Place(x, y, math.degrees(math.atan2(y1 - y, x1 - x)) + self.hasard.uniform(-70, 70), f"ronde:{arg}", (k + d) % len(L))
            if self._pose(i, t, s, self.hasard.uniform(5, 11) if geste is None else 9.0, e) is not None:
                p.ronde = {**p.ronde, arg: (k + d + 1) % len(L)}
                return True
        return False

    def _lanternes(self, i, t, arg, h1, e):
        return self._ronde(i, t, "lanternes", h1, e, "accroche")

    # ---- à plusieurs
    def _libres(self, i, t, nom, dans=20.0):
        """Qui peut se joindre à moi dans les secondes qui viennent, les amis d'abord, puis les plus proches."""
        p = self.gens[i]
        x, y = (p.x, p.y) if not p.hors else (-145.0, -4.0)
        L = []
        for j, q in enumerate(self.gens):
            if j == i or q.hors or not (t <= q.libre <= t + dans) or not self._veut(j, q.libre, nom) or self.bloc(j, q.libre)[1] < q.libre + 15:
                continue
            L.append((math.hypot(q.x - x, q.y - y) - 14.0 * (q.id in p.amis or p.id in q.amis) + 5 * self.hasard.random(), j))
        return [j for d, j in sorted(L) if d < 32.0]

    def _causer(self, i, t, arg, h1, e, lieux=None, conte=False):
        # un groupe parle déjà, et il reste une place : on s'approche
        p = self.gens[i]
        if not conte:
            for g in self.hasard.sample(list(self.groupes), min(len(self.groupes), 400)):
                G = self.groupes[g]
                if G["type"] != "causer" or not (t < G["fin"] - 22) or G["debut"] > t + 30 or (arg and G["lieu"] != arg) or (not p.hors and math.hypot(G["x"] - p.x, G["y"] - p.y) > 22):
                    continue
                pris = {self.gens[j].place.rang for j in G["membres"] if self.gens[j].place is not None}
                for s in self.lieux.cercles[G["lieu"]]:
                    if s.rang not in pris and self._pose(i, t, s, 0, e, g, "ecoute", jusque=G["fin"] + self.hasard.uniform(0, 5)) is not None:
                        G["membres"].append(i)
                        return True
        voulus = self._libres(i, t, "causer" if not conte else "conte")
        if not voulus:
            return False
        x, y = (p.x, p.y) if not p.hors else (-145.0, -4.0)
        C = [arg] if arg else sorted(self.lieux.cercles, key=lambda c: math.hypot(self.lieux.cercles[c][0].x - x, self.lieux.cercles[c][0].y - y) + 12 * self.hasard.random())[:3]
        for c in C:
            S = self.lieux.cercles[c]
            if any(G["lieu"] == c and G["fin"] > t for G in self.groupes.values() if G["type"] == "causer"):
                continue
            k = self.hasard.choice((2, 2, 3, 3, 4))
            photo = self._photo([i, *voulus])
            g, membres, arrivees = len(self.groupes) + 1, [], []
            reste = list(S)
            for j in [i, *voulus]:
                q = self.gens[j]
                reste.sort(key=lambda s: math.hypot(s.x - (q.x if not q.hors else x), s.y - (q.y if not q.hors else y)))
                for s in reste[:2]:
                    a = self._pose(j, max(t, q.libre) if j != i else t, s, 30.0, e, g, "")
                    if a is not None:
                        membres.append(j)
                        arrivees.append(a)
                        reste.remove(s)
                        break
                if len(membres) >= min(k, len(S)):
                    break
                if not membres:
                    break
            if len(membres) < 2 or max(arrivees) - min(arrivees) > 24:
                self._defait(photo)
                continue
            debut = max(arrivees)
            fin = debut + self.hasard.uniform(24, 62)
            for j in membres:                                  # personne ne doit passer au milieu d'eux
                q = self.gens[j]
                h = self._pres(j, q.x, q.y, debut, fin + 6, 0.0, [m for m in membres if m != j])
                if h is not None:
                    fin = min(fin, h - 7)
            if fin < debut + 10:
                self._defait(photo)
                continue
            for j in membres:
                self._prolonge(j, fin + self.hasard.uniform(0, 5))
            self.groupes[g] = {"type": "causer", "lieu": c, "membres": membres, "debut": debut, "fin": fin, "x": float(np.mean([self.gens[j].x for j in membres])), "y": float(np.mean([self.gens[j].y for j in membres]))}
            return True
        return False

    def _conte(self, i, t, arg, h1, e):
        """Une personne âgée raconte, près du puits ; les enfants s'assoient par terre autour d'elle."""
        L = [j for j in self._libres(i, t, "conte", 30.0)]
        vieux = [j for j in [i, *L] if self.gens[j].carrure != "enfant"]
        petits = [j for j in [i, *L] if self.gens[j].carrure == "enfant"]
        if not vieux or not petits or any(G["type"] == "conte" and G["fin"] > t for G in self.groupes.values()):
            return False
        v, c = vieux[0], self.lieux.d["cercles"]["puits"]["centre"]
        photo = self._photo([v, *petits])
        g, A, M = len(self.groupes) + 1, [], []
        cap = 200.0
        for k, j in enumerate([v, *petits[:4]]):
            a = math.radians(cap + 180 + (k - 1 - (min(len(petits), 4) - 1) / 2) * 48) if k else math.radians(cap)
            r = 0.15 if not k else 1.35
            s = Place(c[0] + r * math.cos(a), c[1] + r * math.sin(a), ecart(math.degrees(a) + 180.0) if k else ecart(cap + 180.0), "conte:puits", k)
            b = self._pose(j, max(t, self.gens[j].libre), s, 40.0, "conte", g, "conte" if not k else "ecoute_assis")
            if b is not None:
                M.append(j)
                A.append(b)
            elif not k:
                break
        if len(M) < 3 or max(A) - min(A) > 30 or M[0] != v:
            self._defait(photo)
            return False
        fin = max(A) + self.hasard.uniform(38, 66)
        for j in M:
            h = self._pres(j, self.gens[j].x, self.gens[j].y, max(A), fin + 6, 0.0, [m for m in M if m != j])
            fin = fin if h is None else min(fin, h - 7)
        if fin < max(A) + 15:
            self._defait(photo)
            return False
        for j in M:
            self._prolonge(j, fin + self.hasard.uniform(0, 4))
        self.groupes[g] = {"type": "conte", "lieu": "puits", "membres": M, "debut": max(A), "fin": fin, "x": c[0], "y": c[1]}
        return True

    def _danser(self, i, t, arg, h1, e):
        if not any(a * 60 <= t + 5 and t + 30 < b * 60 for a, b in MUSIQUE):
            return False
        for j in self._libres(i, t, "danser", 15.0)[:3]:
            for P in self.hasard.sample(self.lieux.pistes, len(self.lieux.pistes)):
                photo = self._photo([i, j])
                g = len(self.groupes) + 1
                a = self._pose(i, t, P[0], 30.0, "danser", g, "danse")
                b = a is not None and self._pose(j, max(t, self.gens[j].libre), P[1], 30.0, "danser", g, "danse")
                if a is None or not b or abs(a - b) > 15:
                    self._defait(photo)
                    continue
                fin = max(a, b) + self.hasard.uniform(24, 60)
                while fin > max(a, b) + 12 and not (self._tranquille(i, fin, (j,)) and self._tranquille(j, fin, (i,))):
                    fin -= 6
                for m in (i, j):
                    self._prolonge(m, fin)
                self.groupes[g] = {"type": "danser", "lieu": P[0].lieu, "membres": [i, j], "debut": max(a, b), "fin": fin, "x": (P[0].x + P[1].x) / 2, "y": (P[0].y + P[1].y) / 2}
                return True
        return False

    def _jouer(self, i, t, arg, h1, e):
        """Se courir après : les suivants prennent le même chemin, une seconde derrière."""
        L = [j for j in self._libres(i, t, "jouer", 16.0) if self.gens[j].carrure == "enfant"][:3]
        if not L or self.gens[i].hors:
            return False
        p = self.gens[i]
        photo = self._photo([i, *L])
        for _ in range(3):
            # on se retrouve
            x, y = min(self.lieux.cour, key=lambda c: math.hypot(c[0] - p.x, c[1] - p.y) + 9 * self.hasard.random())
            g, M, A = len(self.groupes) + 1, [], []
            for k, j in enumerate([i, *L]):
                a = math.radians(70 + 110 * k)
                s = Place(x + (0.75 * math.cos(a) if k else 0), y + (0.75 * math.sin(a) if k else 0), ecart(math.degrees(a) + 180 if k else 70.0), "jeu", int(t * 4) + k)
                b = self._pose(j, max(t, self.gens[j].libre), s, 2.0, "jouer", g, "rassemble", calme=3.0)
                if b is not None:
                    M.append(j)
                    A.append(b)
            if len(M) >= 2 and max(A) - min(A) < 18:
                quand, tours = max(A) + self.hasard.uniform(1.5, 3.0), 0
                while tours < 4 and quand < h1 and not any(self._pres(j, self.gens[j].x, self.gens[j].y, self.gens[j].libre - 2.0, quand + 3.0, 0.0, M) for j in M):
                    r = self._course(M, quand, g)
                    if not r:
                        break
                    fin, tours = r, tours + 1
                    if self.hasard.random() < 0.25:
                        break
                    quand = max(self.gens[j].libre for j in M)
                    M = M[1:] + M[:1]                          # à qui le tour de mener
                if tours:
                    self.groupes[g] = {"type": "jouer", "lieu": "cour", "membres": sorted(M), "debut": min(A), "fin": fin, "x": x, "y": y}
                    return True
            self._defait(photo)
        return False

    def _course(self, M, t, g):
        v = min(self.gens[j].course for j in M) * 1.02
        tete = self.gens[M[0]]
        for _ in range(4):
            pts, c = [(tete.x, tete.y)], list(self.lieux.cour)
            for _k in range(self.hasard.choice((3, 4, 5))):
                def note(q):                                   # ni trop près ni trop loin, et jamais demi-tour sur ceux qui suivent
                    dx, dy = q[0] - pts[-1][0], q[1] - pts[-1][1]
                    n = abs(math.hypot(dx, dy) - 9) + 7 * self.hasard.random()
                    if len(pts) > 1:
                        ex, ey = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
                        n += 30 * (dx * ex + dy * ey < 0.1 * math.hypot(dx, dy) * math.hypot(ex, ey))
                    return n
                c = [q for q in c if math.hypot(q[0] - pts[-1][0], q[1] - pts[-1][1]) > 2.5]
                if not c:
                    break
                pts.append(min(c, key=note))
                c.remove(pts[-1])
            la, murs = self._arretes(M[0], t, t + 32, M[1:]), []
            for _e in range(6):                                # quelqu'un traverse : on passe plus au large
                R = self._file_de(M, t, pts, la + murs, v)
                if not isinstance(R, tuple):
                    break
                murs.append(R)
            if not R or isinstance(R, tuple) or not self._ensemble(R, t):
                continue
            fins = [t0 + (len(W) - 1) * FIN for _, t0, W in R]
            if any(self._pres(j, W[-1, 0], W[-1, 1], f, f + 12, 0.0, M) is not None for (j, _, W), f in zip(R, fins)):
                continue
            for (j, t0, W), f in zip(R, fins):
                q = self.gens[j]
                self._prolonge(j, t0)
                self._inscrit(j, t0, W)
                s = Place(W[-1, 0], W[-1, 1], W[-1, 2], "souffle", int(f * 4))
                self.actes[j].append(Acte("marche", t0, f, s, np.column_stack([t0 + np.arange(len(W)) * FIN, W]), "jouer", g, "court", "court", v))
                q.x, q.y, q.cap, q.place = s.x, s.y, s.cap, s
                self._tient(j, f, s.x, s.y)
                self.actes[j].append(Acte("reste", f, max(fins) + self.hasard.uniform(5, 11), s, None, "jouer", g, "souffle"))
                q.libre, q.derniere = self.actes[j][-1].t1, "jouer"
            return max(fins)
        return None

    def _file_de(self, M, t, pts, murs, v):
        """La course de chacun sur ce parcours ; si quelqu'un est sur la route, où il est, pour passer au large."""
        B = []
        for a, b in zip(pts, pts[1:]):
            q = self.terrain.chemin(a, b, murs, (), self.bande, 0.0)
            if q is None:
                return None
            B.append(q if not B else q[1:])
        P = _arrondit(np.concatenate(B))
        S = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
        R = []
        for k, j in enumerate(M):
            q, Q = self.gens[j], P
            if k:                                              # rejoint le chemin à un mètre et demi, s'arrête plus tôt que celui de devant
                Q = np.concatenate([[[q.x, q.y]], P[int(np.searchsorted(S, 1.6)):int(np.searchsorted(S, S[-1] - 1.15 * k))]])
            if len(Q) < 6:
                return None
            cap = math.degrees(math.atan2(*(Q[-1] - Q[-4])[::-1])) + (165 if not k else 0)
            W, t0 = _avance(np.ascontiguousarray(Q), q.cap, cap, v, FIN), t + 0.95 * k
            h = self._heurt(j, t0, W, M, 0.04)
            if h is not None:
                return h[0], h[1], self.rayons[h[2]] + h[3] + q.rayon + 0.25
            R.append((j, t0, W))
        return R

    def _ensemble(self, R, t):
        """Ceux qui courent à la file ne se rentrent pas dedans non plus, du rassemblement à l'arrêt."""
        T = np.arange(t, max(t0 + len(W) * FIN for _, t0, W in R) + 0.1, 0.1)
        X = [np.column_stack([np.interp(T, t0 + np.arange(len(W)) * FIN, W[:, c]) for c in (0, 1)]) for _, t0, W in R]
        return all(np.hypot(*(X[a] - X[b]).T).min() > self.gens[R[a][0]].rayon + self.gens[R[b][0]].rayon for a in range(len(R)) for b in range(a))

    # ---- la soupe : on fait la queue, on est servi, on va manger plus loin
    def _soupe(self, i, t, arg, h1, e):
        cuisine = next((p for p in self.gens if p.place is not None and p.place.lieu == "poste:marmite" and not p.hors), None)
        if cuisine is None or not self.bloc(cuisine.rang, t + 60)[2].get("poste:marmite") or cuisine.rang == i:
            return False
        F = self.lieux.d["files"]["soupe"]
        x, y, _ = F["places"][0]
        place = lambda k: Place(*F["places"][k], "file:soupe", k)
        photo = self._photo([i])
        self.file = [f for f in self.file if f["fin"] > t - 5]
        for rang in range(len(F["places"])):
            if len([f for f in self.file if f["fin"] > t]) < rang:
                break
            a = self._pose(i, t, place(rang), 2.0, "soupe", role="queue", calme=1.0)
            if a is None:
                continue
            devant = [f for f in sorted(self.file, key=lambda f: f["fin"]) if f["fin"] + 0.9 + 0.45 * rang > a]
            if len(devant) != rang or any(f["la"] > a - 1.0 for f in devant):      # personne ne double
                self._defait(photo)
                continue
            ok, p = True, self.gens[i]
            for m, f in enumerate(devant):                     # quand la tête s'en va, chacun avance d'un pas, l'un après l'autre
                quand = max(f["fin"] + 1.1 + 0.45 * (rang - m - 1), p.libre)
                if not self._tranquille(i, quand):
                    ok = False
                    break
                self._prolonge(i, quand)
                if self._pose(i, quand, place(rang - m - 1), 1.0, "soupe", role="queue", calme=0.5, large=-0.06) is None:
                    ok = False
                    break
            if not ok:
                self._defait(photo)
                continue
            servi = p.libre + F["sert"] * self.hasard.uniform(0.85, 1.15)
            if not self._tranquille(i, servi):
                self._defait(photo)
                continue
            self.actes[i][-1].role = "servi"
            self._prolonge(i, servi)
            L = self.lieux.sieges["banc_mer"] + self.lieux.sieges["banc_parvis"]
            for s in self.hasard.sample(L, len(L)) + sorted(self.lieux.postes["flanerie"] + self.lieux.lisses["mer_milieu"] + self.lieux.lisses["mer_est"], key=lambda s: math.hypot(s.x - x, s.y - y) + 5 * self.hasard.random())[:6]:
                if self._pose(i, servi, s, self.hasard.uniform(26, 46), "soupe", role="mange", objet="ecuelle", objet_la="ecuelle") is not None:
                    self.file.append({"i": i, "la": a, "fin": servi})
                    return True
            self._defait(photo)
            return False
        return False

    # ---- les caisses : du treuil aux boutiques, et les vides au retour
    def _porter(self, i, t, arg, h1, e):
        p = self.gens[i]
        pleines = [c for c in self.caisses if c["pile"] == "treuil"]
        vides = [c for c in self.caisses if c["pile"] != "treuil" and c["depuis"] < t - 110]
        piles = self.lieux.piles
        sens = [("treuil", n) for n in self.hasard.sample([n for n in piles if n != "treuil"], len(piles) - 1)] if pleines and (not vides or self.hasard.random() < 0.6) else [(c["pile"], "treuil") for c in sorted(vides, key=lambda c: c["depuis"])]
        for de, a in sens[:4]:
            # au pied de la pile libre la plus basse ; et l'on ne prend que celle du dessus, une fois qu'elle est vraiment là
            case = len([c for c in self.caisses if c["pile"] == a])
            pile = [c for c in self.caisses if c["pile"] == de]
            if not pile or case >= piles[a]["hauteur"] * len(piles[a]["reserve"]):
                continue
            c = max(pile, key=lambda c: c["case"])
            if c["depuis"] > t or any(q["pile"] == a and q["depuis"] > t for q in self.caisses):
                continue
            photo = self._photo([i])
            for s in self.hasard.sample(piles[de]["places"], len(piles[de]["places"])):
                b = self._pose(i, t, s, 2.6, "porter", role="prend")
                if b is not None:
                    break
            else:
                continue
            m = self.mes[p.carrure]["marche_porte"]["vitesse"] / 100 * p.taille * 1.04
            for s in piles[a]["places"]:
                d = self._pose(i, p.libre, s, 2.6, "porter", role="depose", allure="marche_porte", v=m, objet="caisse", large=0.12)
                if d is not None:
                    break
            else:
                self._defait(photo)
                continue
            c["pile"], c["case"], c["depuis"] = a, case, d + 1.3
            c["suite"] += [(b + 1.3, "main", i), (d + 1.3, a, case)]
            return True
        return False

    def _ferme(self):
        """À 4 h, chacun est revenu où la journée commence."""
        fin = DEBUT + JOUR
        for i, p in enumerate(self.gens):
            A = self.actes[i]
            while A and A[-1].t0 >= fin:
                A.pop()
            if A and A[-1].t1 > fin:
                A[-1].t1 = fin
            if p.nuit and (not A or A[-1].envie != p.nuit):
                self.soucis.append((1680.0, p.id, "", "n'a pas repris sa veille"))
            if not p.nuit and A and A[-1].t1 >= fin - 1e-6:
                self.soucis.append((1680.0, p.id, "", "encore sur le quai à 4 h"))

    # ---- mesures
    def releve(self):
        """Présents, marcheurs et distances, pour juger la journée sans la regarder."""
        K = int(JOUR / DT)
        Q = self.pos[:K, :self.n]
        la = np.isfinite(Q[..., 0])
        V = np.hypot(*np.moveaxis(np.diff(Q, axis=0), 2, 0)) / DT
        D = np.hypot(Q[:, :, None, 0] - Q[:, None, :, 0], Q[:, :, None, 1] - Q[:, None, :, 1]) if self.n <= 40 else None
        R = self.rayons[:self.n][:, None] + self.rayons[:self.n][None]
        D[:, np.arange(self.n), np.arange(self.n)] = np.nan
        with np.errstate(invalid="ignore"):
            mal = D < R - 0.07
        heures = [(int(4 + h), float(la[int(h * 240):int((h + 1) * 240)].sum(1).mean()), float((V[int(h * 240):int((h + 1) * 240)] > 0.25).sum(1).mean())) for h in range(24)]
        return {"heures": heures, "ecart_mini": float(np.nanmin(D - R)), "frolements": int(mal.any((1, 2)).sum()), "ou": [(round(DEBUT + k * DT, 2), self.gens[a].id, self.gens[b].id) for k, a, b in np.argwhere(mal) if a < b][:12], "soucis": self.soucis}


def _arrondit(P, tours=40):
    """Un enfant qui court coupe les angles."""
    Q = P.copy()
    for _ in range(tours):
        Q[1:-1] += 0.4 * (0.5 * (Q[:-2] + Q[2:]) - Q[1:-1])
    return 0.5 * P + 0.5 * Q
