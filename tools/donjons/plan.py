"""Lecture du plan d'un donjon, tel que le générateur l'écrit dans world.json.

Le générateur compte en cases de 4 m, X vers l'est et Y vers le sud. L'atelier travaille en mètres, X vers l'est et
Y vers le nord, origine au centre de la pièce d'entrée, comme `dungeon_origin`. Rien n'est ajouté au plan : ce module
ne fait que le lire, choisir l'emplacement exact des portes et répartir les marches.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

CASE = 4.0
COTES = ((1, 0), (0, 1), (-1, 0), (0, -1))
CONTREMARCHE = 0.17                       # hauteur visée d'une marche
CONFORT, MAXIMUM = {False: 12, True: 7}, {False: 20, True: 13}      # marches par case : droite, puis tournante


class PlanRefuse(ValueError):
    """Le plan ne peut pas être bâti : le message dit où et pourquoi."""


@dataclass
class Piece:
    id: int
    genre: str
    x: int
    y: int
    l: int
    h: int
    z: float
    rencontre: int | None = None
    combat: str | None = None
    scene: str | None = None
    nom_scene: str | None = None
    cle: int | None = None
    levier: int | None = None
    repos: bool = False
    maree: bool = False
    cases: frozenset = frozenset()

    @property
    def ronde(self):
        return self.genre in ("arena", "boss")


@dataclass
class Porte:
    """Une ouverture entre une pièce et un couloir, au bord de deux cases."""
    piece: int
    case: tuple                            # case de la pièce
    vers: tuple                            # direction, de la pièce vers le couloir
    lien: int
    bout: int                              # 0 : le lien commence ici, 1 : il finit ici


@dataclass
class Marche:
    """Une case de couloir : d'où l'on vient, où l'on va, et ce que le sol fait entre les deux."""
    case: tuple
    entree: tuple                          # direction du pas qui y mène
    sortie: tuple
    z0: float
    z1: float
    marches: int = 0
    chute: bool = False                    # le vide commence à l'entrée de cette case

    @property
    def tourne(self):
        return self.entree != self.sortie


@dataclass
class Lien:
    id: int
    a: int
    b: int
    genre: str
    arg: int | None
    chemin: list
    portes: list = field(default_factory=list)
    marches: list = field(default_factory=list)


@dataclass
class Plan:
    id: str
    nom: str
    gardien: str
    theme: str
    variante: str
    graine: int
    l: int
    h: int
    depart: int
    gardien_final: int
    pieces: list
    liens: list
    cases: dict                            # (x, y) -> ("p", i) ou ("c", lien, rang)
    origine: tuple = (0.0, 0.0, 0.0)

    def point(self, x, y, z=0.0):
        """Coin nord-ouest de la case (x, y), en mètres d'atelier. Ajouter 0,5 pour le centre."""
        return ((x - self.origine[0]) * CASE, -(y - self.origine[1]) * CASE, z)

    def centre(self, case, z=0.0):
        return self.point(case[0] + 0.5, case[1] + 0.5, z)

    def centre_piece(self, i):
        p = self.pieces[i]
        return self.point(p.x + p.l / 2, p.y + p.h / 2, p.z)

    def portes_de(self, i):
        return [o for l in self.liens for o in l.portes if o.piece == i]

    def libre(self, case):
        return case not in self.cases


def nord(d):
    """Direction du générateur (Y au sud) vers l'atelier (Y au nord)."""
    return (d[0], -d[1])


def dans_rond(l, h, i, j):
    """La même règle que `inside_round` du générateur."""
    return (i + 0.5 - l / 2) ** 2 + (j + 0.5 - h / 2) ** 2 <= (l / 2) ** 2 + 0.3


def lis(chemin, id_, variante=None):
    d = json.loads(Path(chemin).read_text(encoding="utf-8")) if not isinstance(chemin, dict) else chemin
    for x in d["dungeons"]:
        if x["id"] == id_ and (variante is None or x.get("variant", x.get("face", "")) == variante):
            return construit(x)
    raise PlanRefuse(f"donjon absent de l'export : {id_} {variante or ''}")


def construit(x):
    if x["cell_m"] != CASE:
        raise PlanRefuse(f"cases de {x['cell_m']} m, le jeu de construction est fait pour {CASE}")
    pieces, cases = [], {}
    for i, r in enumerate(x["rooms"]):
        px, py, l, h = r["at"]
        rond = r["kind"] in ("arena", "boss")
        c = frozenset((px + a, py + b) for a in range(l) for b in range(h) if not rond or dans_rond(l, h, a, b))
        p = Piece(i, r["kind"], px, py, l, h, float(r["z"]), r.get("encounter"), r.get("fight"), r.get("scene"), r.get("scene_name"), r.get("key"), r.get("lever"),
                  bool(r.get("checkpoint")), bool(r.get("tide_switch")), c)
        pieces.append(p)
        for k in c:
            if k in cases:
                raise PlanRefuse(f"les pièces {cases[k][1]} et {i} se chevauchent en {k}")
            cases[k] = ("p", i)
    liens = []
    for i, k in enumerate(x["links"]):
        q = k["path"]
        ch = [(q[j], q[j + 1]) for j in range(0, len(q), 2)]
        liens.append(Lien(i, k["a"], k["b"], k["kind"], k.get("arg"), ch))
        for n, c in enumerate(ch):
            if c in cases:
                raise PlanRefuse(f"le couloir {i} traverse {cases[c]} en {c}")
            cases[c] = ("c", i, n)
    e = pieces[x["start"]]
    p = Plan(x["id"], x["name"], x.get("keeper", ""), x["theme"], x.get("variant", x.get("face", "")) or "", int(x["seed"]), *x["size"], x["start"], x["boss"], pieces, liens, cases,
             (e.x + e.l / 2, e.y + e.h / 2, 0.0))
    for l in liens:
        if l.chemin:
            _portes(p, l)
            _marches(p, l)
    return p


def _pas(a, b):
    return (b[0] - a[0], b[1] - a[1])


def _portes(p, l):
    """Entre deux cases de pièce possibles, l'ouverture se place dans l'axe du couloir."""
    for bout, (piece, k, suite) in enumerate(((l.a, 0, 1), (l.b, -1, -2))):
        c = l.chemin[k]
        choix = [(c[0] - d[0], c[1] - d[1]) for d in COTES if (c[0] - d[0], c[1] - d[1]) in p.pieces[piece].cases]
        if not choix:
            raise PlanRefuse(f"le couloir {l.id} ne touche pas la pièce {piece}")
        if len(choix) > 1 and len(l.chemin) > 1:
            axe = _pas(c, l.chemin[suite])
            droit = [q for q in choix if _pas(q, c) == axe]
            choix = droit or choix
        l.portes.append(Porte(piece, choix[0], _pas(choix[0], c), l.id, bout))


def _marches(p, l):
    """Répartit le dénivelé : de vrais escaliers au milieu du couloir, des paliers près des portes et dans les angles."""
    za, zb = p.pieces[l.a].z, p.pieces[l.b].z
    ch = [l.portes[0].case, *l.chemin, l.portes[1].case]
    cases = [Marche(ch[i], _pas(ch[i - 1], ch[i]), _pas(ch[i], ch[i + 1]), za, za) for i in range(1, len(ch) - 1)]
    n = len(cases)
    if l.genre == "drop":
        # un saut : on marche au niveau de départ jusqu'à la dernière case, puis on tombe
        if za - zb < 1.2:
            raise PlanRefuse(f"le saut {l.id} ne descend que de {za - zb:.2f} m")
        cases[-1].z0 = cases[-1].z1 = zb
        cases[-1].chute = True
        l.marches = cases
        return
    dz = zb - za
    total = max(1, round(abs(dz) / CONTREMARCHE)) if abs(dz) > 0.02 else 0
    part = [0] * n
    # ordre de remplissage : cases droites loin des portes, puis près des portes, puis les angles
    milieu = (n - 1) / 2
    ordre = sorted(range(n), key=lambda i: (cases[i].tourne, n > 2 and i in (0, n - 1), abs(i - milieu), i))
    reste = total
    for plafond in (CONFORT, MAXIMUM):
        for i in ordre:
            k = min(reste, plafond[cases[i].tourne] - part[i])
            part[i] += k
            reste -= k
    if reste:
        raise PlanRefuse(f"le couloir {l.id} est trop raide : {abs(dz):.2f} m en {n} cases")
    # lisse : deux cases d'escalier voisines du même genre se partagent les marches
    for _ in range(n):
        for i in range(n - 1):
            if part[i] and part[i + 1] and cases[i].tourne == cases[i + 1].tourne and abs(part[i] - part[i + 1]) > 1:
                s = part[i] + part[i + 1]
                part[i], part[i + 1] = s // 2, s - s // 2
    z, u = za, dz / total if total else 0.0
    for c, k in zip(cases, part):
        c.z0, c.z1, c.marches = z, z + k * u, k
        z = c.z1
    l.marches = cases
