"""Assemblage : du plan du générateur aux modules posés, aux lumières et aux repères de jeu.

Le plan dit où sont les pièces, les couloirs et leurs hauteurs ; ce module choisit quel morceau du jeu de construction va où.
Il n'invente aucune règle de jeu : portes, clés, leviers, combats et raccourcis sont ceux du générateur.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import kit as K, kit_arene as A, kit_chaine as H, kit_equipe as E, kit_etendards as Q, kit_garnison as W, kit_portes as P, kit_recit as R, kit_traces as X, kit_vie as V, regles as G
from .ambiances import ambiance
from .enveloppe import coule
from .formes import alea, pose
from .plan import COTES, Plan, nord

PIECE, COULOIR, RAMPE, CASE, RIVE = K.PIECE, K.COULOIR, K.RAMPE, K.CASE, K.RIVE
VANTAIL_Y = 0.34                           # les vantaux glissent au milieu de l'épaisseur de l'encadrement
MARCHE = 0.17                              # hauteur de marche des modules ; la pose l'étire à la hauteur exacte
HAUTEUR_JOUEUR = 1.80


@dataclass
class Module:
    nom: str
    fabrique: object
    args: tuple
    options: dict

    def maille(self, d=0):
        return self.fabrique(*self.args, d=d, **self.options)


@dataclass
class Pose:
    module: str
    m: np.ndarray
    lieu: str
    vie: tuple                             # patine, humide, cendre, sève
    role: str = ""                         # identifiant du mobile auquel la pièce appartient, sinon vide


@dataclass
class Lumiere:
    genre: str                             # POINT, SPOT, AREA
    p: tuple
    watts: float
    couleur: tuple
    rayon: float
    lieu: str
    vers: tuple | None = None
    angle: float = 60.0
    fondu: float = 0.6
    portee: float = 9.0
    priorite: int = 1                      # 0 toujours, 1 dès « moyen », 2 dès « élevé », 3 « ultra » et « cinématique »
    ombre: bool = False
    appoint: bool = False                  # débouche les ombres : ni reflet ni ombre portée
    reflet: float = 1.0                    # 0 pour un projecteur de scène : on voit ce qu'il éclaire, jamais lui dans une flaque
    role: str = ""                         # mobile dont elle suit l'état : une lampe éteinte n'éclaire pas


@dataclass
class Mobile:
    """Ce qui bouge quand le jeu le demande : la pièce reste une instance ordinaire, le jeu lui donne sa course."""
    id: str
    genre: str                             # battants, herse, rideau, plaque, bras, couvercle, chaine
    lieu: str
    lien: int | None
    condition: str                         # cle:0, levier:1, combat:2, secret, usage, victoire, treize_mesures, personne_presente, poste_tenu, lampe_posee, danger, toujours
    course: dict = field(default_factory=dict)


@dataclass
class Repere:
    genre: str
    nom: str
    p: tuple
    lacet: float
    lieu: str
    donnees: dict = field(default_factory=dict)


@dataclass
class Donjon:
    plan: Plan
    modules: dict = field(default_factory=dict)
    poses: list = field(default_factory=list)
    lumieres: list = field(default_factory=list)
    mobiles: list = field(default_factory=list)
    reperes: list = field(default_factory=list)
    lieux: dict = field(default_factory=dict)      # "p4" ou "c12" -> description
    volumes: list = field(default_factory=list)
    ligne_eau: float | None = None                 # hauteur de la dernière crue, dans le monde : la matière maîtresse y met le sel et l'algue

    # ---- outils ----
    def module(self, nom, fabrique, *args, **options):
        if nom not in self.modules:
            self.modules[nom] = Module(nom, fabrique, args, options)
        return nom

    def met(self, nom, m, lieu, role="", **vie):
        self.poses.append(Pose(nom, np.asarray(m, float), lieu, self.vie(lieu, m, **vie), role))

    def vie(self, lieu, m, **force):
        """Âge de la pièce posée : la profondeur décide, le lieu corrige, le hasard nuance."""
        x, y, z = np.asarray(m)[:3, 3]
        a = ambiance(self.plan.theme)
        v = dict(a.vie(z))
        v.update({k: w for k, w in a.lieux.get(self.nom_lieu(lieu), {}).get("vie", {}).items()})
        g = alea(int(abs(x) * 100), int(abs(y) * 100), int(abs(z) * 100), 3).normal(0, 0.055, 3)
        r = [float(np.clip(v[k] + g[i], 0, 1)) for i, k in enumerate(("patine", "humide", "cendre"))]
        r.append(v.get("seve", 1.0))
        for i, k in enumerate(("patine", "humide", "cendre", "seve")):
            if k in force:
                r[i] = force[k]
        return tuple(round(t, 3) for t in r)

    def nom_lieu(self, lieu):
        """Nom lisible d'une pièce pour l'ambiance : la scène, sinon le genre."""
        if lieu[0] != "p":
            return "couloir"
        p = self.plan.pieces[int(lieu[1:])]
        return p.scene or (f"arene_{p.rencontre}" if p.genre == "arena" else "gardien" if p.genre == "boss" else p.genre)

    def lampe(self, genre, p, watts, couleur=None, rayon=0.11, lieu="", **o):
        c = couleur or ambiance(self.plan.theme).lampe
        self.lumieres.append(Lumiere(genre, tuple(float(x) for x in p), watts, tuple(c), rayon, lieu, **o))

    def repere(self, genre, nom, p, lacet, lieu, **donnees):
        self.reperes.append(Repere(genre, nom, tuple(round(float(x), 3) for x in p), round(float(lacet) % 360, 2), lieu, donnees))


def lacet_de(n):
    """Rotation d'un module de bord dont l'extérieur (+Y) regarde n."""
    return float(np.degrees(np.arctan2(n[1], n[0])) - 90)


def bord(plan, case, d, z):
    """Milieu du bord d'une case et repère de module. `d` : direction du générateur vers l'extérieur."""
    n = nord(d)
    x, y, _ = plan.centre(case)
    return pose(x + n[0] * RIVE, y + n[1] * RIVE, z, lacet_de(n))


def assemble(plan: Plan) -> Donjon:
    D = Donjon(plan)
    portes = {(o.case, o.vers): (o, l) for l in plan.liens for o in l.portes}
    for p in plan.pieces:
        lieu = f"p{p.id}"
        D.lieux[lieu] = dict(genre=p.genre, nom=p.nom_scene or "", z=p.z, cases=len(p.cases))
        if p.ronde:
            _ronde(D, p, lieu, portes)
        else:
            _rectangle(D, p, lieu, portes)
    for l in plan.liens:
        if l.chemin:
            D.lieux[f"c{l.id}"] = dict(genre=l.genre, nom="", z=max(m.z0 for m in l.marches), cases=len(l.chemin))
            _couloir(D, l)
    _combats(D)
    coule(D)
    return D


# ---- portes et raccourcis ------------------------------------------------------------------------------------------------
def _porte(D, o, l, z):
    """Encadrement d'une ouverture et ce qui la ferme. Le vantail est du côté de la pièce de départ, comme dans le générateur."""
    lieu = f"p{o.piece}"
    g = bord(D.plan, o.case, o.vers, z)
    r = alea(D.plan.graine, l.id, o.bout, 11)
    if l.genre == "secret" and o.bout == 0:
        D.met(D.module("chambranle_secret", P.chambranle, 0, secret=True), g, lieu)
        D.met(D.module("plaque_secrete", R.plaque_secrete), g @ pose(0, 0.06, 0), lieu, role=f"secret{l.id}")
        D.mobiles.append(Mobile(f"secret{l.id}", "plaque", lieu, l.id, "secret", dict(recule_m=0.35, glisse_m=2.95, duree_s=2.6)))
        D.repere("secret", "Une écaille qui sonne creux", (g @ [0, -1.0, 1.2, 1])[:3], lacet_de(nord(o.vers)), lieu, lien=l.id)
        return
    v = int(r.integers(3))
    D.met(D.module(f"chambranle_{v}", P.chambranle, v), g, lieu)
    if o.bout:
        return
    if l.genre == "key":
        ident = f"porte{l.id}"
        for gauche, x in ((True, -P.DEMI), (False, P.DEMI)):
            D.met(D.module("battant_gauche" if gauche else "battant_droit", P.battant, gauche), g @ pose(x, VANTAIL_Y, 0), lieu, role=ident)
        D.mobiles.append(Mobile(ident, "battants", lieu, l.id, f"cle:{l.arg}", dict(angle_deg=96, vers="couloir", duree_s=1.8)))
    elif l.genre == "lever":
        ident = f"herse{l.id}"
        D.met(D.module("herse", P.herse), g @ pose(0, VANTAIL_Y, 0), lieu, role=ident)
        D.mobiles.append(Mobile(ident, "herse", lieu, l.id, f"levier:{l.arg}", dict(monte_m=3.45, duree_s=3.2)))
    elif l.genre == "cleared":
        ident = f"rideau{l.id}"
        D.met(D.module("rideau", P.rideau), g @ pose(0, VANTAIL_Y, 0), lieu, role=ident)
        D.mobiles.append(Mobile(ident, "rideau", lieu, l.id, f"combat:{l.arg}", dict(tombe_m=3.7, duree_s=0.9)))
    elif l.genre in ("low_tide", "high_tide"):
        ident = f"vanne{l.id}"
        D.met(D.module("herse", P.herse), g @ pose(0, VANTAIL_Y, 0), lieu, role=ident)
        D.mobiles.append(Mobile(ident, "herse", lieu, l.id, "maree:basse" if l.genre == "low_tide" else "maree:haute", dict(monte_m=3.45, duree_s=3.2)))


def _bords(plan, p):
    """Bords extérieurs d'une pièce : (case, direction)."""
    return [(c, d) for c in sorted(p.cases) for d in COTES if (c[0] + d[0], c[1] + d[1]) not in p.cases]


def _place_monte_charge(plan, p, prises, loin_de):
    """Bord le plus commode pour une cabine : dehors, une case vide et deux voisines vides ; loin des portes."""
    mieux, note = None, -1e9
    for c, d in _bords(plan, p):
        if (c, d) in prises:
            continue
        o, t = (c[0] + d[0], c[1] + d[1]), (d[1], d[0])
        if not all(plan.libre((o[0] + k * t[0], o[1] + k * t[1])) for k in (-1, 0, 1)):
            continue
        e = min([4.0] + [abs(c[0] - q[0]) + abs(c[1] - q[1]) + (d != f) for q, f in loin_de])
        if e > note:
            mieux, note = (c, d), e
    return mieux


# ---- pièces rectangulaires -------------------------------------------------------------------------------------------------------
def _rectangle(D, p, lieu, portes):
    plan, z = D.plan, p.z
    r = alea(plan.graine, p.id, 1)
    scene = p.scene
    trou = {(p.x + 1, p.y + 1), (p.x + 1, p.y + 2)} if scene == "shaft" else set()
    perce = (p.x + p.l // 2, p.y + p.h // 2) if scene == "ladder" else None
    pris = {}                              # bord -> nom du module spécial, déjà posé
    for (c, d), (o, l) in portes.items():
        if o.piece == p.id:
            _porte(D, o, l, z)
            pris[c, d] = "porte"
    for l in plan.liens:                   # monte-charge
        if l.genre in ("lift", "shortcut") and p.id in (l.a, l.b) and not l.chemin:
            q = _place_monte_charge(plan, p, pris, [k for k, v in pris.items()])
            if q is None:
                raise ValueError(f"aucun mur libre pour le monte-charge {l.id} dans la pièce {p.id}")
            g = bord(plan, *q, z)
            D.met(D.module("chambranle_0", P.chambranle, 0), g, lieu)
            D.met(D.module("cabine", R.cabine), g, lieu, role=f"monte{l.id}_{p.id}")
            autre = l.b if p.id == l.a else l.a
            D.mobiles.append(Mobile(f"monte{l.id}_{p.id}", "cabine", lieu, l.id, "usage" if p.id == l.b else f"ouvert_depuis:{l.b}", dict(vers_piece=autre, duree_s=4.0)))
            D.repere("monte_charge", "Monte-charge des ancriers", (g @ [0, 1.8, 0, 1])[:3], lacet_de(nord(q[1])) + 180, lieu, lien=l.id, vers=autre)
            D.lampe("POINT", (g @ [0.75, 1.8, 3.1, 1])[:3], 40, lieu=lieu, priorite=2, portee=6)
            pris[q] = "cabine"
    _scene_murs(D, p, lieu, pris)
    # cases
    for c in sorted(p.cases):
        x, y, _ = plan.centre(c, z)
        if c in trou:
            continue
        D.met(D.module(f"sol_{(v := int(r.integers(4)))}", K.sol, v), pose(x, y, z, 90 * int(r.integers(4))), lieu)
        if c == perce:
            D.met(D.module("voute_percee", R.voute_percee), pose(x, y, z), lieu)
        else:
            D.met(D.module(f"voute_piece_{(v := int(r.integers(3)))}", K.voute, PIECE, v), pose(x, y, z, 90 * int(r.integers(4))), lieu)
    # murs
    for c, d in _bords(plan, p):
        if (c, d) not in pris:
            v = int(r.integers(4))
            D.met(D.module(f"mur_piece_{v}", K.mur, PIECE, v), bord(plan, c, d, z), lieu)
    # côtes aux noeuds du pourtour, nervures sur toutes les lignes, clefs aux croisées
    a0 = plan.point(p.x, p.y, z)
    noeud = lambda i, j: (a0[0] + i * CASE, a0[1] - j * CASE, z)
    a, ici = ambiance(plan.theme), D.nom_lieu(lieu)
    cx, cy, _ = plan.centre_piece(p.id)
    D.lampe("POINT", (cx, cy, z + 2.5), a.regle(ici, "appoint_piece_w") * p.l * p.h, a.regle(ici, "appoint"), 1.1, lieu, priorite=0, portee=3 + 2.6 * max(p.l, p.h), appoint=True)
    for i in range(p.l + 1):
        for j in range(p.h + 1):
            x, y, _ = noeud(i, j)
            bx, by = (-1 if i == 0 else 1 if i == p.l else 0), (1 if j == 0 else -1 if j == p.h else 0)
            if bx and by:
                D.met(D.module("cote_piece", K.cote, PIECE), pose(x - bx * 0.03, y - by * 0.03, z, lacet_de((bx, by))), lieu)
            elif bx or by:
                g = pose(x, y, z, lacet_de((bx, by)))
                D.met(D.module("cote_piece", K.cote, PIECE), g, lieu)
                if (i + j) % 2:
                    D.met(D.module("applique", K.applique), g, lieu)
                    D.lampe("POINT", (g @ [0, -0.70, 2.02, 1])[:3], a.regle(ici, "applique_w"), lieu=lieu, priorite=1 + ((i + j) // 2) % 2, portee=8)
            elif trou:
                continue
            else:
                D.met(D.module("clef", K.clef), pose(x, y, z, 45 * int(r.integers(8))), lieu)
                D.lampe("POINT", (x, y, z + 2.92), a.regle(ici, "clef_w"), lieu=lieu, priorite=0 if (i + j) % 2 == 0 or p.l * p.h <= 6 else 1, ombre=(i, j) == (p.l // 2, p.h // 2), portee=10)
    bout = lambda i, j, k: (i, j) if k == 0 else None
    for i in range(p.l):
        for j in range(p.h + 1):
            if {(p.x + i, p.y + j - 1), (p.x + i, p.y + j)} <= trou:
                continue
            x, y, _ = noeud(i + 0.5, j)
            D.met(D.module("nervure_piece", K.nervure, PIECE), pose(x, y, z), lieu)
    for i in range(p.l + 1):
        for j in range(p.h):
            if {(p.x + i - 1, p.y + j), (p.x + i, p.y + j)} <= trou:
                continue
            x, y, _ = noeud(i, j + 0.5)
            D.met(D.module("nervure_piece", K.nervure, PIECE), pose(x, y, z, 90), lieu)
    _scene_objets(D, p, lieu, pris, trou)


def _libres(plan, p, pris):
    return [b for b in _bords(plan, p) if b not in pris]


def _face(plan, p, pris, d, k=None):
    """Bords libres d'un côté de la pièce, du plus proche du milieu au plus loin."""
    m = np.array([p.x + (p.l - 1) / 2, p.y + (p.h - 1) / 2])
    t = np.array([abs(d[1]), abs(d[0])])
    return sorted((b for b in _libres(plan, p, pris) if b[1] == d), key=lambda b: (abs((np.array(b[0]) - m) @ t), b[0]))


# ---- ce que raconte chaque pièce ------------------------------------------------------------------------------------------------------
def _scene_murs(D, p, lieu, pris):
    """Murs spéciaux, avant le remplissage."""
    plan, z = D.plan, p.z
    if p.scene == "refectory":
        for b in _face(plan, p, pris, (0, 1))[:1]:           # au sud, face à qui entre
            D.met(D.module("mur_craie", R.mur_craie), bord(plan, *b, z), lieu)
            pris[b] = "craie"
            g = bord(plan, *b, z)
            D.repere("texte", "Une croix par oublié", (g @ [0, -1.2, 1.4, 1])[:3], lacet_de(nord(b[1])), lieu, scene="refectory", ligne=1)
            D.lampe("SPOT", (g @ [0, -2.6, 3.4, 1])[:3], 260, lieu=lieu, vers=tuple((g @ [0, 0, 1.6, 1])[:3]), angle=70, priorite=2, portee=6)


def _contre(D, plan, b, z, recul=0.0, cote=0.0):
    return bord(plan, *b, z) @ pose(cote, -recul, 0)


def _scene_objets(D, p, lieu, pris, trou):
    plan, z = D.plan, p.z
    r = alea(plan.graine, p.id, 2)
    cx, cy, _ = plan.centre_piece(p.id)
    vers = lambda b: lacet_de(nord(b[1])) + 180                # regard vers l'intérieur
    libre = _libres(plan, p, pris)
    if p.genre == "entrance":
        D.met(D.module("puits_echelle", R.puits_echelle), pose(cx, cy, z, 180), lieu)
        D.lampe("SPOT", (cx + 1.6, cy + 0.6, z + 16.5), 46000, (1.0, 0.90, 0.76), 0.35, lieu, vers=(cx - 0.35, cy - 0.10, z), angle=15, fondu=0.5, portee=24, priorite=0, ombre=True)
        _ciel(D, (cx, cy, z + 14.55), 2.6, lieu, (1.0, 0.78, 0.62), 1.3)                     # le soir du quai
        for k in range(8):
            a = 2 * np.pi * k / 8
            D.repere("depart", f"Départ {k + 1}", (cx + 1.5 * np.cos(a) * (1 + 0.6 * (k % 2)), cy - 0.6 + 1.5 * np.sin(a) * (1 + 0.4 * (k % 2)), z), np.degrees(a), lieu, rang=k)
        D.repere("texte", "L'échelle des pêcheurs", (cx, cy - 1.2, z + 1.6), 90, lieu, scene="ladder", ligne=0)
        D.repere("sortie", "Retour au quai", (cx, cy - 1.0, z), 90, lieu)
    if p.cle is not None:
        D.met(D.module("socle", R.socle), pose(cx, cy, z, 20), lieu)
        D.repere("cle", "Clé des ancriers", (cx, cy, z + 1.08), 0, lieu, numero=p.cle)
        D.lampe("SPOT", (cx + 1.2, cy - 1.4, z + 4.6), 420, lieu=lieu, vers=(cx, cy, z + 1.0), angle=34, priorite=1, ombre=True, portee=7)
    if p.levier is not None:
        b = _loin_des_portes(plan, p, pris, libre)
        g = _contre(D, plan, b, z, 0.95)
        D.met(D.module("levier_socle", R.levier_socle), g, lieu)
        D.met(D.module("levier_bras", R.levier_bras), g @ pose(0, 0, 0.70, roulis=-35), lieu, role=f"levier{p.levier}")
        D.mobiles.append(Mobile(f"levier{p.levier}", "bras", lieu, None, "usage", dict(angle_deg=70, duree_s=0.9)))
        D.repere("levier", "Treuil de herse", (g @ [0, -0.8, 0, 1])[:3], vers(b) + 180, lieu, numero=p.levier)
    if p.repos:
        # à l'écart du chemin : dans l'angle le plus loin des portes
        x, y = _coin_calme(plan, p, pris, 1.55)
        D.met(D.module("foyer", R.foyer), pose(x, y, z, r.uniform(0, 360)), lieu)
        D.lampe("POINT", (x, y, z + 1.35), 170, (1.0, 0.36, 0.12), 0.22, lieu, priorite=0, ombre=True, portee=9)
        D.repere("repos", "Foyer des ancriers", (x, y, z), 0, lieu)
    if p.genre in ("cache", "secret"):
        b = _loin_des_portes(plan, p, pris, libre)
        g = _contre(D, plan, b, z, 0.80)
        D.met(D.module("coffre", R.coffre), g, lieu, role=f"coffre{p.id}")
        D.mobiles.append(Mobile(f"coffre{p.id}", "couvercle", lieu, None, "usage", dict(angle_deg=104, duree_s=1.1)))
        D.repere("coffre", "Coffre des ancriers", (g @ [0, -0.9, 0, 1])[:3], vers(b) + 180, lieu, gardien=any(l.genre == "cleared" and l.b == p.id and plan.pieces[l.a].genre == "boss" for l in plan.liens), cache=p.genre == "secret")
        D.lampe("SPOT", (g @ [0.6, -1.9, 3.4, 1])[:3], 200, lieu=lieu, vers=tuple((g @ [0, 0, 0.5, 1])[:3]), angle=44, priorite=1, portee=6)
        pris[b] = "coffre"
        garde = next((o for o in plan.portes_de(p.id) if o.bout == 1 and plan.liens[o.lien].genre == "cleared" and plan.pieces[plan.liens[o.lien].a].genre == "boss"), None)
        if garde is not None and "Casque rouge" in plan.gardien:      # derrière la porte qu'il défend : un couvert, un seul, et le tabouret qui regarde la porte
            q = np.array(plan.centre(garde.case)[:2])
            face = lambda b: (np.array(plan.centre(b[0])[:2]) - q) @ np.array(nord(b[1]), float) - 3.0 * abs(np.cross((*(np.array(plan.centre(b[0])[:2]) - q), 0.0), (*nord(b[1]), 0.0))[2]) - 4.0 * (np.array(nord(b[1])) @ -np.array(nord(garde.vers)) < 0.5)
            b = max((x for x in _libres(plan, p, pris)), key=face)
            g = _contre(D, plan, b, z, 1.55) @ pose(0, 0, 0, 180)
            D.met(D.module("table_seule", W.table_seule), g, lieu, patine=0.10, humide=0.10, cendre=0.12)
            D.lampe("SPOT", (g @ [0.9, -0.8, 3.2, 1])[:3], 120, lieu=lieu, vers=tuple((g @ [0, 0, 0.75, 1])[:3]), angle=34, priorite=1, portee=5)
            pris[b] = "table"
    if p.scene == "round":
        _corps_de_garde(D, p, lieu, pris, r)
    if p.scene == "refectory":
        _refectoire(D, p, lieu, pris, r)
    if p.scene == "shaft":
        _puits(D, p, lieu, trou)
    if p.genre == "lore":
        b = _loin_des_portes(plan, p, pris, libre)
        g = bord(plan, *b, z)
        if p.l * p.h >= 9:                                   # la salle des sonneurs : la plaque de cuivre où l'on frappait les heures
            D.met(D.module("gong", R.gong), g @ pose(0, -0.42, 1.95), lieu)
            D.repere("texte", "La plaque des sonneurs", (g @ [0, -1.6, 1.6, 1])[:3], vers(b) + 180, lieu, scene="lore")
        else:
            D.met(D.module("pieu_casque_0", R.pieu_casque, 0), g @ pose(-0.7, 0, 0), lieu)
            D.met(D.module("pieu_casque_1", R.pieu_casque, 1), g @ pose(0.7, 0, 0), lieu)
            D.repere("texte", "Personne ne leur a sonné la pause", (g @ [0, -1.6, 1.2, 1])[:3], vers(b) + 180, lieu, scene="lore")
        pris[b] = "recit"
    # tentures et gravats : jamais devant une porte, jamais sur le chemin
    reste = [b for b in _libres(plan, p, pris)]
    r.shuffle(reste)
    for k, b in enumerate(reste[: max(1, len(reste) // 4)]):
        v = int(r.integers(3))
        if p.scene != "refectory":
            D.met(D.module(f"tenture_{v}", R.tenture, 1.5, 3.2, v), bord(plan, *b, z) @ pose(r.uniform(-0.3, 0.3), -0.02, 3.72), lieu)
    _mousse(D, plan, p, lieu, reste, r)
    if len(reste) > 3:
        b = reste[-1]
        D.met(D.module("gravats_0", K.gravats, 0), _contre(D, plan, b, z, 0.45, r.uniform(-0.5, 0.5)) @ pose(e=(1.0, 0.55, 0.9)), lieu)


def _ciel(D, p, rayon, lieu, couleur, force):
    """Le jour au bout d'un puits. Les trois valeurs d'âge de l'instance portent sa couleur."""
    D.met(D.module(f"jour_{round(rayon * 10):02d}", V.jour, rayon), pose(*p), lieu, patine=couleur[0], humide=couleur[1], cendre=couleur[2], seve=force)


def _mousse(D, plan, p, lieu, reste, r):
    """La mousse suit l'eau : rien au sec, un mur sur deux au plus profond."""
    vie = D.vie(lieu, pose(*plan.centre_piece(p.id)))
    for b in reste:
        part = np.clip((vie[1] - 0.22) * 1.15, 0, 0.62) * (0.4 if vie[2] > 0.3 else 1.0)
        if r.uniform() < part:
            v = int(r.integers(4))
            D.met(D.module(f"mousse_pend_{v}", V.mousse_pend, (1.3, 1.9, 2.5, 1.6)[v], v), bord(plan, *b, p.z) @ pose(r.uniform(-0.7, 0.7), -0.10, r.uniform(2.35, 2.62)), lieu)
        if r.uniform() < part * 0.8:
            v = int(r.integers(2))
            D.met(D.module(f"mousse_touffe_{v}", V.mousse_touffe, v), bord(plan, *b, p.z) @ pose(r.uniform(-1.3, 1.3), -0.16, 0.0, r.uniform(-15, 15)), lieu)


def _loin_des_portes(plan, p, pris, libre):
    ouv = [np.array(c) + 0.5 * np.array(d) for (c, d), v in pris.items() if v in ("porte", "cabine")]
    return max(libre, key=lambda b: (round(min(np.linalg.norm(np.array(b[0]) + 0.5 * np.array(b[1]) - q) for q in ouv), 3), b))


def _coin_calme(plan, p, pris, m):
    ouv = [np.array(plan.centre(c)[:2]) + RIVE * np.array(nord(d)) for (c, d), v in pris.items() if v in ("porte", "cabine")]
    x0, y1, _ = plan.point(p.x, p.y)
    x1, y0, _ = plan.point(p.x + p.l, p.y + p.h)
    return max(((x, y) for x in (x0 + m, x1 - m) for y in (y0 + m, y1 - m)), key=lambda q: min(np.linalg.norm(np.array(q) - o) for o in ouv))


def _corps_de_garde(D, p, lieu, pris, r):
    """La ronde de cendre : douze pieux, douze casques, par quatre. Ce sont ceux qu'on a relevés ; les autres marchent encore."""
    plan, z = D.plan, p.z
    murs = sorted(_libres(plan, p, pris), key=lambda b: (b[1], b[0]))
    pas = [b for b in murs if b[1] in ((-1, 0), (1, 0))][:3] or murs[:3]
    for k, b in enumerate(pas):
        for i in range(4):
            v = (k + i) % 3
            D.met(D.module(f"pieu_casque_{v}", R.pieu_casque, v), bord(plan, *b, z) @ pose(-1.2 + 0.8 * i, 0, 0), lieu)
        pris[b] = "pieux"
    x, y, _ = plan.centre_piece(p.id)
    D.repere("texte", "La ronde de cendre", (x, y, z + 1.6), 0, lieu, scene="round", ligne=0)
    D.repere("ronde", "Ils vont par quatre", (x, y, z), 0, lieu, gardes=4)


def _refectoire(D, p, lieu, pris, r):
    """Trente places, vingt-neuf capes. La seule lumière vive est sur la table et dans l'âtre ; le reste de la salle attend dans l'ombre."""
    plan, z = D.plan, p.z
    x, y, _ = plan.centre_piece(p.id)
    y -= 2.0                                                 # la table est au sud, le passage au nord ; deux clefs pendantes tombent juste au-dessus
    D.met(D.module("table", R.table), pose(x, y, z), lieu)
    D.met(D.module("mot_si", R.mot_si), pose(x - 3.05, y - 0.12, z + 0.56), lieu)
    D.repere("texte", "Si", (x - 3.05, y - 1.0, z + 0.55), 90, lieu, scene="refectory", cache=True)
    D.repere("texte", "Trente places", (x, y + 1.9, z + 1.4), 270, lieu, scene="refectory", ligne=0)
    D.repere("objet", "Lampe à poser sur la table", (x + 0.4, y, z + 0.84), 0, lieu, modele="lampe_table", role="calme_les_gardes")
    D.met(D.module("lampe_table", R.lampe_table), pose(x + 0.4, y, z + 0.838, 20), lieu, role="lampe_table", patine=0.15, seve=1.0)
    D.mobiles.append(Mobile("lampe_table", "pose", lieu, None, "lampe_posee", dict(secondes=0.4)))
    D.lampe("POINT", (x + 0.4, y, z + 1.02), 130, (1.0, 0.60, 0.26), 0.09, lieu, priorite=0, ombre=True, portee=8, role="lampe_table")
    libres = [b for d in ((1, 0), (-1, 0), (0, -1)) for b in _face(plan, p, pris, d)]
    if libres:                                               # l'âtre, à un bout de la table
        b = libres[0]
        g = bord(plan, *b, z)
        D.met(D.module("atre", R.atre), g, lieu, patine=0.22, humide=0.05, cendre=0.22)
        D.lampe("POINT", (g @ [0, -0.72, 0.86, 1])[:3], 300, (1.0, 0.32, 0.06), 0.28, lieu, priorite=0, ombre=True, portee=9, role="feu")
        D.mobiles.append(Mobile("feu", "vacille", lieu, None, "toujours", dict(ampleur=0.22, periode_s=0.9)))
        D.repere("son", "feu_de_bois", (g @ [0, -0.7, 0.5, 1])[:3], 0, lieu)
        pris[b] = "atre"
    murs = [b for b in _libres(plan, p, pris)][:6]
    for k, b in enumerate(murs):                             # trente patères, une seule vide
        D.met(D.module(f"capes_{k}" if k == len(murs) - 1 else f"capes_{k % 3}", R.capes, k if k == len(murs) - 1 else k % 3, 3 if k == len(murs) - 1 else None), bord(plan, *b, z), lieu, patine=0.2, humide=0.12, cendre=0.12)
        pris[b] = "capes"


def _puits(D, p, lieu, trou):
    """Le puits : la galerie tourne autour de deux cases ouvertes ; la chaîne d'Oréa y descend de la ville à la mer."""
    plan, z = D.plan, p.z
    a = ambiance(plan.theme)
    for c in sorted(trou):
        for d in COTES:
            q = (c[0] + d[0], c[1] + d[1])
            if q in trou:
                continue
            g = bord(plan, c, d, z) @ pose(lacet=180)          # +Y vers le vide
            v = (c[1] + 2 * d[0] + d[1]) % 2
            D.met(D.module(f"margelle_{v}", R.margelle, v=v), g, lieu)
            D.met(D.module(f"paroi_basse_{v}", R.paroi_puits, v), g, lieu)
            D.met(D.module(f"paroi_haute_{v}", R.paroi_puits, v, haut=True), g, lieu)
            D.volumes.append(dict(genre="barriere", nom="Margelle", lieu=lieu, p=[float(t) for t in (g @ [0, -0.10, 1.7, 1])[:3]], lacet=lacet_de(nord(d)), taille_m=[CASE, 0.46, 3.4]))
        x, y, _ = plan.centre(c, z)
        D.met(D.module("eau_puits", R.eau_puits), pose(x, y, z - 25.6), lieu)
    x0, y1, _ = plan.point(p.x + 1, p.y + 1)
    centre = np.array([x0 + 2.0, y1 - 4.0])
    for i in range(2):
        for j in range(3):
            q = np.array([x0 + 4 * i, y1 - 4 * j])
            n = np.array([1 - 2 * i, 0.0]) if j == 1 else np.array([1 - 2 * i, (j - 1) * 1.0])     # vers le vide
            g = pose(q[0], q[1], z, lacet_de(n))
            D.met(D.module("colonne", R.colonne), g, lieu)
            D.lampe("POINT", (g @ [0, 0.82, 1.98, 1])[:3], 120, lieu=lieu, priorite=1 if (i + j) % 2 else 2, portee=10)
    D.met(D.module("grande_chaine", R.grande_chaine, 20), pose(centre[0], centre[1], z - 1.0), lieu, role="chaine")
    D.mobiles.append(Mobile("chaine", "chaine", lieu, None, "treize_mesures", dict(balancement_deg=3.2, tension_s=1.4)))
    for g, dx, v in ((1, -0.65, 0), (-1, 0.55, 1)):         # deux cascades, au nord et au sud : elles tombent de la ville jusqu'à la mer
        D.met(D.module(f"cascade_puits_{v}", V.cascade, 1.5 - 0.3 * v, 46.4, 0.50, v), pose(centre[0] + dx, centre[1] + g * 3.72, z + 20.8, 0 if g > 0 else 180), lieu, seve=1.0)
        for h, w in ((2.2, 620), (-5.0, 900)):              # l'eau éclaire ce qui l'entoure
            D.lampe("POINT", (centre[0] + dx, centre[1] + g * 2.6, z + h), w, (0.12, 0.86, 0.82), 0.7, lieu, priorite=1 if h > 0 else 2, portee=9, appoint=True)
    _ciel(D, (centre[0], centre[1], z + 23.9), 4.7, lieu, a.ciel, 0.9)
    D.volumes.append(dict(genre="chute", nom="Repêché par la marée", lieu=lieu, p=[float(centre[0]), float(centre[1]), z - 13.0], lacet=0.0, taille_m=[4.4, 8.4, 20.0], retour=[float(centre[0] - 4.0), float(centre[1]), z + 0.1]))
    D.volumes.append(dict(genre="danger", nom="La chaîne se tend", lieu=lieu, p=[*centre, z + 1.5], rayon_m=1.55, hauteur_m=5.0, mesures=13))
    D.lampe("AREA", (centre[0], centre[1], z - 24.0), 26000, (0.10, 0.80, 0.74), 5.5, lieu, vers=(centre[0], centre[1], z), priorite=0, portee=28)
    D.lampe("AREA", (centre[0], centre[1], z - 6.5), 1500, (0.12, 0.82, 0.76), 4.0, lieu, vers=(centre[0], centre[1], z), priorite=1, portee=12)
    D.lampe("SPOT", (centre[0] + 0.3, centre[1], z + 27.0), 60000, (0.78, 0.93, 1.0), 0.8, lieu, vers=(centre[0], centre[1], z - 6), angle=22, priorite=0, ombre=True, portee=45)
    for g in (-1, 1):                                        # deux faisceaux, cachés au-dessus des arcs, détachent la chaîne du noir
        D.lampe("SPOT", (centre[0] + 1.6 * g, centre[1] + 3.4 * g, z + 7.2), 1700, (0.70, 0.93, 1.0), 0.25, lieu, vers=(centre[0], centre[1], z + 1.4), angle=46, priorite=1, ombre=g > 0, portee=12)
    D.repere("texte", "Le puits de la chaîne", (centre[0] - 3.4, centre[1], z + 1.6), 0, lieu, scene="shaft", ligne=0)


# ---- couloirs ------------------------------------------------------------------------------------------------------------------------------
def _couloir(D, l):
    plan, lieu = D.plan, f"c{l.id}"
    r = alea(plan.graine, l.id, 5)
    a = ambiance(plan.theme)
    n = len(l.marches)
    bas = [min(m.z0, m.z1) for m in l.marches]
    haut = [max(m.z0, m.z1) for m in l.marches]
    for i, m in enumerate(l.marches):
        if m.chute:
            haut[i] = l.marches[i - 1].z1 if i else plan.pieces[l.a].z
    za, zb = plan.pieces[l.a].z, plan.pieces[l.b].z
    for i, m in enumerate(l.marches):
        x, y, _ = plan.centre(m.case)
        e, s = np.array(nord(m.entree), float), np.array(nord(m.sortie), float)
        dz, b, h = haut[i] - bas[i], bas[i], haut[i]
        # sol
        if m.marches == 0:
            v = int(r.integers(4))
            D.met(D.module(f"sol_{v}", K.sol, v), pose(x, y, b, 90 * int(r.integers(4))), lieu)
        else:
            monte = m.z1 > m.z0
            de, vers = (e, s) if monte else (-s, -e)
            k = m.marches
            ez = abs(m.z1 - m.z0) / k / MARCHE
            if m.tourne:
                droite = de[0] * vers[1] - de[1] * vers[0] < 0
                D.met(D.module(f"tournant_{k:02d}{'d' if droite else 'g'}", K.tournant, k, MARCHE, droite=bool(droite)), pose(x, y, b, lacet_de(de), e=(1, 1, ez)), lieu)
            else:
                D.met(D.module(f"volee_{k:02d}", K.volee, k, MARCHE), pose(x, y, b, lacet_de(de), e=(1, 1, ez)), lieu)
        # murs : les côtés où l'on ne passe pas
        raide = dz > 0.30
        for d in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            q = np.array(d, float)
            if np.allclose(q, -e) or np.allclose(q, s):
                continue
            v = int(r.integers(3))
            nom = D.module(f"mur_rampe_{v}", K.mur, RAMPE, v) if raide else D.module(f"mur_couloir_{v}", K.mur, COULOIR, v)
            D.met(nom, pose(x + q[0] * RIVE, y + q[1] * RIVE, b, lacet_de(q)), lieu)
        v = int(r.integers(3))
        D.met(D.module(f"voute_couloir_{v}", K.voute, COULOIR, v), pose(x, y, h, 90 * int(r.integers(4))), lieu)
        if m.tourne:
            ci, co = s - e, e - s
            D.met(D.module("pilier_long" if raide else "pilier", K_pilier, bool(raide)), pose(x + ci[0] * RIVE, y + ci[1] * RIVE, b, lacet_de(ci)), lieu)
            zs = K.GABARIT[COULOIR][0]
            D.met(D.module("cote_couloir", K.cote, COULOIR), pose(x + co[0] * RIVE * 0.985, y + co[1] * RIVE * 0.985, b, lacet_de(co / np.sqrt(2)), e=(1, 1, (zs + dz) / zs)), lieu)
        if m.chute:                                          # le bord du saut, à l'entrée de la case basse
            D.met(D.module("rebord", K.rebord, 2.5), pose(x - e[0] * RIVE, y - e[1] * RIVE, h, lacet_de(e), e=(1, 1, dz / 2.5)), lieu)
            D.repere("saut", "Sans retour", (x - e[0] * 2.6, y - e[1] * 2.6, h), np.degrees(np.arctan2(e[1], e[0])), lieu, hauteur=round(dz, 2))
        # raccord avec la case suivante
        if i + 1 < n:
            bx, by = x + s[0] * RIVE, y + s[1] * RIVE
            seuil = min(haut[i], haut[i + 1])
            D.met(D.module("arc_couloir", K.arc_couloir), pose(bx, by, seuil, lacet_de(s)), lieu)
            if abs(haut[i] - haut[i + 1]) > 0.05:
                n2 = -s if haut[i] > haut[i + 1] else s          # -Y regarde la case à la voûte haute
                D.met(D.module("tympan", P.tympan), pose(bx, by, seuil, lacet_de(-n2)), lieu)
            if i % 2 == 0 or n <= 3:
                t = K.sommet(COULOIR)
                D.met(D.module("suspension", K.lampe_seve), pose(bx, by, seuil + t - 0.22), lieu)
                D.lampe("POINT", (bx, by, seuil + t - 0.66), a.couloir_w, lieu=lieu, priorite=0 if n <= 3 else 1, portee=8, ombre=n <= 3)
        # raccord avec les portes : la voûte de la case peut être plus haute que l'encadrement
        for bout, zp, d in ((0, za, -e), (n - 1, zb, s)):
            if i == bout and h - zp > 0.05:
                g = pose(x + d[0] * RIVE, y + d[1] * RIVE, zp, lacet_de(d))
                D.met(D.module("tympan", P.tympan), g @ pose(0, -P.EPAIS - 0.05, 0), lieu)
    for i in range(0, n, 2):                                 # un peu de froid entre deux lampes
        x, y, _ = plan.centre(l.marches[i].case)
        D.lampe("POINT", (x, y, haut[i] + 1.9), 1.6 * a.appoint_piece_w, a.appoint, 0.8, lieu, priorite=2, portee=7, appoint=True)
    if n == 1:
        x, y, _ = plan.centre(l.marches[0].case)
        t = haut[0] + K.sommet(COULOIR)
        D.met(D.module("suspension", K.lampe_seve), pose(x, y, t - 0.05), lieu)
        D.lampe("POINT", (x, y, t - 0.50), a.couloir_w, lieu=lieu, priorite=0, portee=8, ombre=True)
    for o in l.portes:
        if plan.pieces[o.piece].ronde:
            continue                                         # l'arène pose elle-même ses portes


K_pilier = P.pilier


# ---- arènes --------------------------------------------------------------------------------------------------------------------------------------
def _ronde(D, p, lieu, portes):
    plan, z, C, boss = D.plan, p.z, p.l, p.genre == "boss"
    a, ici = ambiance(plan.theme), D.nom_lieu(lieu)
    cx, cy, _ = plan.centre_piece(p.id)
    rm = A.rayon_mur(C)
    tete = f"{'gardien' if boss else 'arene'}{C}"
    r = alea(plan.graine, p.id, 7)
    combat = G.combat(p.combat) if boss else None
    portees = G.portees(combat.creatures[0], combat.rayon) if boss else []
    bord_vide = _cote_du_vide(plan, p) if boss else None
    garde = _axe_chaine(plan, p) if boss else None          # la chaîne de garde coupe le sol en deux : les dalles s'arrêtent à sa rigole
    for k in range(360 // A.SECTEUR):
        v, tour = k % 2, A.SECTEUR * k + (garde % A.SECTEUR if garde is not None else 0)
        options = dict(portees=tuple(q.rayon for q in portees), matiere="Ardoise") if portees else {}      # chez un gardien, de l'ardoise : les cercles d'ivoire et de cuivre s'y lisent de partout
        bord = None if garde is None else next((x for x in (0, A.SECTEUR) if abs((tour + x - garde + 90) % 180 - 90) < 1e-6), None)
        dalles = (X.polit, A.sol_arene) if garde is not None else (A.sol_arene,)      # usé par les rondes, là où il y en a
        if bord is None:
            n = D.module(f"{tete}_sol_{v}", *dalles, C, v, **options)
        else:
            n = D.module(f"{tete}_sol_{v}_rigole_{bord}", H.ouvre, *dalles, C, v, angle=float(bord), **options)
        # les embruns du gouffre mouillent le sol de ce côté ; ailleurs, l'eau reste au creux des dalles
        embrun = max(0.0, np.cos(np.radians(tour + A.SECTEUR / 2) - bord_vide)) if boss and bord_vide is not None else 0.0
        D.met(n, pose(cx, cy, z, tour), lieu, **(dict(patine=0.12, humide=round(0.47 + 0.36 * embrun, 3), cendre=0.10) if boss else {}))
    occ = []
    miennes = [(o, l) for (c, d), (o, l) in portes.items() if o.piece == p.id]
    entree = None
    for o, l in miennes:
        n = np.array(nord(o.vers), float)
        yaw = lacet_de(n)
        lat = np.array([np.cos(np.radians(yaw)), np.sin(np.radians(yaw))])
        q = np.array(plan.centre(o.case)[:2]) + n * RIVE
        dec = float((q - (cx, cy)) @ lat) / CASE
        av = float((q - (cx, cy)) @ n)
        if abs(dec - round(dec)) > 1e-6 and abs(dec * 2 - round(dec * 2)) > 1e-6 or abs(av - C * RIVE) > 1e-6:
            raise ValueError(f"porte d'arène hors de l'axe : pièce {p.id}, lien {l.id}, décalage {dec:.2f}, avancée {av:.2f} m")
        dec = round(dec)
        g = pose(q[0], q[1], z, yaw)
        D.met(D.module(f"{tete}_embrasure_{'m' if dec < 0 else 'p'}{abs(dec)}", A.embrasure, C, boss, dec), g, lieu)
        _porte(D, o, l, z)
        a0 = np.arctan2(n[1], n[0])
        u, v = A.demi_angle(C, dec)
        occ.append((a0 - v, a0 - u))
        if o.bout == 1 and entree is None:
            entree = q
    vers = float(np.degrees(np.arctan2(*(np.array([cx, cy]) - entree)[::-1]))) if entree is not None else 0.0
    if garde is None:
        D.met(D.module(f"{tete}_medaillon", A.medaillon, C, **(dict(matiere="Ardoise") if portees else {})), pose(cx, cy, z, vers), lieu)
    else:                                                   # l'anneau rompu l'est une fois de plus : la chaîne passe au milieu
        D.met(D.module(f"{tete}_medaillon", H.ouvre, A.medaillon, C, matiere="Ardoise", angle=round(garde - vers, 3)), pose(cx, cy, z, vers), lieu)
    occ = sorted((u % (2 * np.pi), u % (2 * np.pi) + (v - u)) for u, v in occ)
    baies = bord_vide
    quartiers = _quartiers(plan, p, miennes, baies) if boss else {}
    nus = [quartiers[q.cote] for q in E.REPERES.get(plan.gardien, ()) if q.cote == "reste" and q.cote in quartiers]    # travée laissée nue pour un repère
    cotes, travees, portails = [], [], []
    for i, (u, v) in enumerate(occ):
        w = occ[(i + 1) % len(occ)][0] + (2 * np.pi if i == len(occ) - 1 else 0)
        n = max(1, round((w - v) * rm / A.TRAVEE))
        pas = (w - v) / n
        cotes += [(v + pas * k, True) for k in range(n + 1)]
        travees += [(v + pas * (k + 0.5), pas, k) for k in range(n)]
        portails.append(((u + v) / 2, v - u))
    vide = lambda t: baies is not None and _ecart(t, baies) < np.radians(38)
    par_ou = lambda t, pas: next((s for s in (0, 180) if garde is not None and _ecart(t, np.radians(garde + s)) < pas / 2), None)      # la chaîne de garde sort par cette travée
    usages = _usages(plan, p, miennes, [t for t, *_ in travees], [vide(t) or par_ou(t, pas) is not None or any(_ecart(t, x) < 0.6 * pas for x in nus) for t, pas, _ in travees])
    chevet = next((t for k, (t, _, _) in enumerate(travees) if any(u == "treizieme" for u, _ in usages.get(k, []))), None) if boss else None
    cassee = None if chevet is None else min((t for t, _ in cotes), key=lambda t: _ecart(t, chevet - 0.5 * pas))      # la côte recousue veille à la tête du lit du treizième
    cote_v = lambda t: 0 if not boss else 2 if cassee is not None and _ecart(t, cassee) < 0.01 else int(baies is not None and np.sin(t - baies) < 0)      # la gouttière de toutes les côtes regarde le gouffre
    voisins, rang = _suite(r, 32, 4), {}
    for i, (t, pas, k) in enumerate(travees):
        ap, e, yaw = rm * np.cos(pas / 2), 2 * rm * np.sin(pas / 2) / A.TRAVEE, np.degrees(t) - 90
        g, h = pose(cx + ap * np.cos(t), cy + ap * np.sin(t), z, yaw, e=(e, 1, 1)), pose(cx + ap * np.cos(t), cy + ap * np.sin(t), z, yaw)
        sort = par_ou(t, pas)
        x = 0.0 if sort is None else ap * np.tan(t - np.radians(garde + sort))
        ici_ = usages.get(i, [])
        noms = {u for u, _ in ici_}
        if vide(t):
            if sort is None:
                D.met(D.module(f"{tete}_baie_{k % 2}", A.baie, C, v=k % 2), g, lieu)
            else:
                D.met(D.module(f"{tete}_baie_chaine", A.baie, C, v=1, passage=round(x / e, 3)), g, lieu)
                D.met(D.module("chaumard", H.chaumard), h @ pose(x, 0, 0), lieu, patine=0.2, humide=0.5)
            D.volumes.append(dict(genre="barriere", nom="Garde-corps", lieu=lieu, p=[*(g @ [0, 0.2, 1.5, 1])[:3]], lacet=yaw, taille_m=[A.TRAVEE * e, 0.3, 3.0]))
        elif sort is not None:
            D.met(D.module(f"{tete}_mur_chaine", H.mur_perce, C, boss, 0, tirage=7, x=round(x / e, 3)), g, lieu)
            D.met(D.module("ecubier", H.ecubier), h @ pose(x, 0, 0), lieu, patine=0.25, humide=0.45)
        elif "treizieme" in noms:
            D.met(D.module(f"{tete}_mur_blanchi", Q.mur_blanchi, C), g, lieu)
        else:                                               # deux travées voisines n'ont jamais les mêmes pierres
            genre = (0, 1, 3, 0, 2, 1)[int(r.integers(6))] if not boss else (0, 3, 0, 1)[int(r.integers(4))]
            if noms or any(_ecart(t, x) < 0.6 * pas for x in nus):
                genre = 0
            rang[genre] = rang.get(genre, -1) + 1
            tirage = rang[genre] % (4 if genre == 0 else 2)
            D.met(D.module(f"{tete}_mur_{genre}" + (f"_{tirage}" if tirage else ""), A.mur_arene, C, boss, genre, **(dict(tirage=tirage) if tirage else {})), g, lieu)
            if genre == 1:
                D.lampe("POINT", (g @ [0, 0.03, 2.12, 1])[:3], 75, lieu=lieu, priorite=3, portee=6)
        for usage, j in ici_:
            _habille(D, p, lieu, usage, j, g, h, (cote_v(t + pas / 2), cote_v(t - pas / 2)))
    for i, (t, large) in enumerate(sorted([(t % (2 * np.pi), pas) for t, pas, _ in travees] + [(t % (2 * np.pi), l) for t, l in portails])):
        v, m = voisins[i % len(voisins)], bool(r.integers(2))
        n = D.module(f"{tete}_fuseau_{v}" + ("m" if m else ""), A.fuseau, C, boss, v, **(dict(miroir=True) if m else {}))
        D.met(n, pose(cx + rm * np.cos(t), cy + rm * np.sin(t), z, np.degrees(t) - 90, e=(2 * np.sin(large / 2) * rm / A.TRAVEE, 1, 1)), lieu, **(dict(seve=0.42) if boss else {}))
    lampe = A.lampe_cote(C, boss)
    recits = [t for k, (t, _, _) in enumerate(travees) if {u for u, _ in usages.get(k, [])} & {"releve", "reglement", "treizieme", "lit", "atelier", "ratelier"}]
    if boss:
        D.ligne_eau = z + A.CRUE
    for i, (t, _) in enumerate(cotes):
        g = pose(cx + rm * np.cos(t), cy + rm * np.sin(t), z, np.degrees(t) - 90)
        v = cote_v(t)
        # chez le gardien, le vent du gouffre a soufflé les lampes qui le bordent ; ailleurs on n'entretient que celles qui servent, et une de loin en loin
        allumee = not recits or (not (baies is not None and _ecart(t, baies) < np.radians(44)) and (i % 4 == 0 or min(_ecart(t, x) for x in recits) < 0.62 * A.TRAVEE / rm))
        D.met(D.module(f"{tete}_cote" + (f"_{v}" if v else ""), A.cote_arene, C, boss, **(dict(v=v) if v else {})), g, lieu, **(dict(patine=0.20, humide=0.24, cendre=0.05) if boss else {}), **({} if allumee else dict(seve=0.0)))      # l'os reste pâle : il doit se lire sous les lampes
        if allumee:
            D.lampe("POINT", (g @ [*lampe, 1])[:3], a.regle(ici, "arene_w"), a.regle(ici, "lampe"), lieu=lieu, rayon=0.17, priorite=1 if i % 4 == 0 else 2 if i % 2 == 0 else 3, portee=14)
    D.met(D.module(f"{tete}_oculus", A.oculus, C, boss), pose(cx, cy, z), lieu)
    zn, zh, _ = A.gabarit(C, boss)
    j = a.jour_gardien if boss else a.regle(ici, "jour_arene")
    px, py = j.get("penche", (0.0, 0.0))                   # le rayon passe par le milieu de l'oculus : ce qu'il penche en haut, il le rend au sol
    D.lampe("SPOT", (cx + px, cy + py, z + zh + 8.0), j["watts"], j["couleur"], 0.5, lieu, vers=(cx - px * zh / 8.0, cy - py * zh / 8.0, z) if boss else (cx + 1.0, cy + 0.4, z), angle=j.get("angle", 30), fondu=j.get("fondu", 0.6), priorite=0, ombre=True, portee=zh + 14)
    _ciel(D, (cx, cy, z + zh + 8.92), A.gabarit(C, boss)[2] + 0.32, lieu, j["couleur"], 1.0)
    D.lampe("AREA", (cx, cy, z + zh - 2.0), a.regle(ici, "appoint_w"), a.appoint, 10.0, lieu, vers=(cx, cy, z), priorite=0, portee=zh + 6)
    _scene_arene(D, p, lieu, miennes, baies, cotes, rm)
    if garde is not None:
        _chaine_de_garde(D, lieu, (cx, cy, z), garde)
    if boss:
        _salle_equipe(D, p, lieu, quartiers, cotes, rm, combat, portees)
    if garde is not None:
        _marques(D, lieu, (cx, cy, z), garde, quartiers, portees, rm)


def _suite(r, n, m):
    """`n` numéros parmi `m`, en rond, sans deux voisins pareils."""
    x = [int(r.integers(m))]
    while len(x) < n:
        v = int(r.integers(m))
        if v != x[-1] and (len(x) < n - 1 or v != x[0]):
            x.append(v)
    return x


def _usages(plan, p, portes, caps, pris):
    """Ce que raconte chaque travée de l'anneau : {numéro: [(usage, rang), ...]}. `pris` : travées déjà occupées."""
    c = np.array(plan.centre_piece(p.id)[:2])
    libres = [i for i, x in enumerate(pris) if not x]
    cap = lambda o: float(np.arctan2(*(np.array(plan.centre(o.case)[:2]) + RIVE * np.array(nord(o.vers)) - c)[::-1]))
    r = {}
    if p.genre == "boss" and "Casque rouge" in plan.gardien:      # de part et d'autre de la porte qu'il garde : la relève à sa droite, puis les douze rangs, et la place du treizième
        o = next((o for o, _ in portes if o.bout == 0), None)
        if o is None:
            return {}
        tour = lambda s: sorted(libres, key=lambda i: (s * (caps[i] - cap(o))) % (2 * np.pi))
        d, g = tour(1)[:5], tour(-1)[:3]
        r = {d[0]: [("releve", 0)], d[4]: [("treizieme", 0)], **{i: [("etendards", k)] for k, i in enumerate(d[1:4] + g)}}
        r[g[0]].append(("reglement", 0))                    # sous le premier rang, là où l'on attend que la porte s'ouvre
        # la garnison : le lit contre la place du treizième, le râtelier à l'entrée, l'atelier près de la bouche de la chaîne
        reste = [i for i in libres if i not in r]
        pres = lambda a: sorted(reste, key=lambda i: _ecart(caps[i], a))
        def prend(a, usage):
            i = pres(a)[0]
            reste.remove(i)
            r[i] = [(usage, 0)]
        prend(caps[d[4]], "lit")
        e = next((o for o, _ in portes if o.bout == 1), None)
        if e is not None:
            prend(cap(e), "ratelier")
        axe = _axe_chaine(plan, p)
        if axe is not None:
            prend(np.radians(axe + 180) + (0.21 if e is None or np.sin(cap(e) - np.radians(axe + 180)) < 0 else -0.21), "atelier")
        for k, i in enumerate(sorted(reste, key=lambda i: caps[i])[::2]):
            r[i] = [("pied", k % 4)]
    elif p.genre == "arena":
        f = plan_faction(p)
        if f == "guard":
            r = {i: [("guet", k % 3)] for k, i in enumerate(libres[::3])}
        elif f == "ringer":
            r = {i: [("gong", 0)] for i in libres[1::5]}
    return r


def _habille(D, p, lieu, usage, k, g, h, os=(0, 0)):
    """Pose ce que porte une travée. `g` suit l'étirement du mur, `h` garde l'échelle un ; `os` : les deux côtes qui la bordent, côté -X puis +X."""
    C, large = p.l, round(float(np.linalg.norm(g[:3, 0])), 4)
    if usage == "etendards":
        D.met(D.module(f"etendards_{k}", Q.etendards, C, k, os=os, large=large), h, lieu, patine=0.05, humide=0.10, cendre=0.08)
    elif usage == "guet":
        D.met(D.module(f"banniere_guet_{k}", Q.banniere_guet, C, k), g, lieu, patine=0.05, cendre=0.10)
    elif usage == "gong":
        D.met(D.module("gong", R.gong), h @ pose(0, -0.30, 3.7), lieu)
    elif usage == "releve":
        D.met(D.module("tableau_releve", W.tableau_releve), h, lieu, patine=0.06, humide=0.12, cendre=0.10)
        for nom, pendu in (("jeton_pose", False), ("jeton_pendu", True)):       # après la victoire, le treizième jeton est au crochet
            D.met(D.module(nom, W.jeton_treize, pendu), h, lieu, role=nom, patine=0.0, humide=0.0, cendre=0.0)
            D.mobiles.append(Mobile(nom, "apparition", lieu, None, "victoire", dict(avant=not pendu, apres=pendu)))
        D.repere("texte", "Relève ?", (h @ [0, -1.8, 1.5, 1])[:3], np.degrees(np.arctan2(h[1, 0], h[0, 0])) + 90, lieu, scene="boss")
        D.lampe("SPOT", (h @ [0.8, -2.6, 4.2, 1])[:3], 240, lieu=lieu, vers=tuple((h @ [0, 0, 1.6, 1])[:3]), angle=62, fondu=1.0, priorite=1, portee=8)
    elif usage == "reglement":
        D.met(D.module("reglement", W.reglement), h, lieu, patine=0.06, humide=0.16, cendre=0.04)
        D.repere("texte", "Ordre du compte", (h @ [0, -1.5, 1.6, 1])[:3], np.degrees(np.arctan2(h[1, 0], h[0, 0])) + 90, lieu, scene="boss")
    elif usage in ("lit", "ratelier", "atelier"):
        D.met(D.module(*{"lit": ("lit_de_veille", W.lit_de_veille), "ratelier": ("ratelier", W.ratelier), "atelier": ("atelier_chaine", W.atelier_chaine)}[usage]), h, lieu, patine=0.10, humide=0.18, cendre=0.10)
    elif usage == "pied":
        D.met(D.module(f"pied_de_mur_{k}", W.pied_de_mur, k), h, lieu, patine=0.15, humide=0.30, cendre=0.16)
    elif usage == "treizieme":                              # la place est prête depuis toujours ; le rang est hissé quand la relève est prise
        D.met(D.module("place_vide", Q.place_vide, C, os=os, large=large), h, lieu, patine=0.05, cendre=0.10)
        D.met(D.module("garcettes", Q.garcettes, C, os=os, large=large), h, lieu, role="treizieme_pliee", patine=0.05, cendre=0.10)
        D.met(D.module("banniere_pliee", Q.banniere_pliee), h @ pose(0.05, -0.85, 0, 8), lieu, role="treizieme_pliee", patine=0.03, cendre=0.0)
        D.met(D.module("etendard_treize", Q.etendard_treize, C, os=os, large=large), h, lieu, role="treizieme_hissee", patine=0.0, humide=0.05, cendre=0.0)
        D.mobiles.append(Mobile("treizieme_pliee", "apparition", lieu, None, "victoire", dict(avant=True, apres=False)))
        D.mobiles.append(Mobile("treizieme_hissee", "hisse", lieu, None, "victoire", dict(avant=False, apres=True, course_m=Q.LONG, secondes=6.0)))


def _axe_chaine(plan, p):
    """Direction de la chaîne de garde, du mur vers le vide, en degrés de l'atelier. Elle est fixée avec les règles du combat : 31 degrés à gauche de qui entre."""
    if "Casque rouge" not in plan.gardien:
        return None
    o = next(o for o in plan.portes_de(p.id) if o.bout == 1)
    q = np.array(plan.centre(o.case)[:2]) + RIVE * np.array(nord(o.vers))
    c = np.array(plan.centre_piece(p.id)[:2])
    return round(float(np.degrees(np.arctan2(*(c - q)[::-1]))) - H.AXE, 3) % 360


def _chaine_de_garde(D, lieu, centre, axe):
    """La rigole, la chaîne, et ce que le jeu doit savoir pour la tendre."""
    cx, cy, z = centre
    g = pose(cx, cy, z, axe)
    l, x0 = H.MUR + H.VIDE_X + 0.05, -H.MUR
    n = round(l)
    for i in range(n):
        D.met(D.module(f"caniveau_{i % 3}", H.caniveau, i % 3), g @ pose(x0 + l * (i + 0.5) / n, 0, 0, e=(l / n, 1, 1)), lieu, patine=0.16, humide=0.75, cendre=0.10)
    D.met(D.module("chaine_garde", H.chaine_garde), g, lieu, role="chaine_garde", patine=0.20, humide=0.5)
    D.mobiles.append(Mobile("chaine_garde", "chaine", lieu, None, "treize_mesures", dict(tendue_m=H.TENDUE, repos_m=H.REPOS, fouet_m=1.5, annonce_s=2.5, retour_s=0.8, longueur_m=round(l, 3), bande_m=3.0)))
    D.repere("chaine_garde", "La chaîne se tend", (cx, cy, z + H.TENDUE), axe, lieu, bande_m=3.0, annonce_s=2.5, longueur_m=round(l, 3))


def _marques(D, lieu, centre, garde, quartiers, portees, rm):
    """Les traces du sol, posées sur ce qui est vraiment au sol : dalles, médaillon et cadrans sont interrogés tels qu'ils sont placés."""
    cx, cy, z = centre
    g = pose(cx, cy, z, garde)
    inv = np.linalg.inv(g)
    pieces = tuple((D.modules[q.module], inv @ q.m) for q in D.poses if q.lieu == lieu and ("_sol_" in q.module or "medaillon" in q.module or q.module.startswith(("cadran_", "poste_")) and q.module != "poste_lueur"))
    cap = lambda k: float(quartiers[k] - np.radians(garde))
    sur = lambda f: min((q.rayon for q in portees if q.forme == f), default=None)
    cercles = (sur("cone") or portees[0].rayon, sur("around") or portees[-1].rayon, max(q.rayon for q in portees))
    n = D.module(f"traces_{lieu}", X.traces, pieces, cap("entree"), cap("sortie"), tuple(cap(k) for k in ("baie", "reste")), cercles, H.DEMI + 0.01)
    D.met(n, g, lieu, patine=0.0, humide=0.18, cendre=0.0)
    a, rf = quartiers["sortie"], rm - 0.46 - X.FACTION[1]   # sa place, et celle de la relève, sur le seuil de la porte
    D.met(D.module("dalle_de_faction", X.dalle_de_faction), pose(cx + rf * np.cos(a), cy + rf * np.sin(a), z, np.degrees(a) - 90), lieu, patine=0.04, humide=0.22, cendre=0.04)


def _ecart(a, b):
    """Angle entre deux directions, sans signe."""
    return abs(float(np.angle(np.exp(1j * (a - b)))))


def _quartiers(plan, p, portes, baies):
    """Les quatre côtés de la salle du gardien, en radians : par où l'on entre, la porte qu'il garde, le vide, et le mur qui reste."""
    c = np.array(plan.centre_piece(p.id)[:2])
    ou = lambda o: float(np.arctan2(*(np.array(plan.centre(o.case)[:2]) + RIVE * np.array(nord(o.vers)) - c)[::-1]))
    q = {}
    for o, l in portes:
        q.setdefault("entree" if o.bout == 1 else "sortie", ou(o))
    e = q.setdefault("entree", q.get("sortie", 0.0) + np.pi)
    q.setdefault("sortie", e + np.pi)
    q["baie"] = baies if baies is not None else e - np.pi / 2
    pris = sorted(q[k] % (2 * np.pi) for k in ("entree", "sortie", "baie"))
    vides = [(v - u, (u + v) / 2) for u, v in zip(pris, pris[1:] + [pris[0] + 2 * np.pi])]
    q["reste"] = max(vides)[1]                              # au milieu du plus grand pan de mur nu
    return q


def _salle_equipe(D, p, lieu, quartiers, cotes, rm, combat, portees):
    """Ce qui sert à jouer ensemble : les distances au sol, un poste par personne, un repère géant par quartier."""
    plan, z, C = D.plan, p.z, p.l
    cx, cy, _ = plan.centre_piece(p.id)
    a0, garde = quartiers["entree"], _axe_chaine(plan, p)
    for q in portees:
        n = f"cadran_{q.rayon:g}_{q.rang}".replace(".", "p")
        n = D.module(n, E.cadran, q.rayon, q.rang) if garde is None else D.module(n, H.ouvre, E.cadran, q.rayon, q.rang, angle=round(garde - float(np.degrees(a0)), 3))
        D.met(n, pose(cx, cy, z, np.degrees(a0)), lieu, patine=0.06, cendre=0.06)
        D.repere("portee", q.nom, (cx, cy, z), np.degrees(a0), lieu, rayon_m=q.rayon, sur_m=round(q.rayon + G.CORPS, 3), rang=q.rang, forme=q.forme)
    reperes = E.REPERES.get(plan.gardien, ())
    rp = G.rayon_postes(combat.creatures[0], combat.rayon)
    for k, q in enumerate(reperes):
        a = quartiers[q.cote]
        x, y = cx + rp * np.cos(a), cy + rp * np.sin(a)
        lacet = np.degrees(a) - 90                          # vu du centre, le signe est à l'endroit
        D.met(D.module(f"poste_{q.signe}", E.poste, q.signe), pose(x, y, z, lacet), lieu, patine=0.06, cendre=0.06)
        D.met(D.module("poste_lueur", E.poste_lueur), pose(x, y, z, lacet), lieu, role=f"poste_{k}", seve=0.55)
        D.repere("poste", q.mot, (x, y, z), lacet + 90, lieu, rang=k, signe=q.signe, rayon_m=G.RAYON_POSTE, couleur=list(q.couleur))
        D.mobiles.append(Mobile(f"poste_{k}", "lueur", lieu, None, "poste_tenu", dict(parametre="seve", repos=0.55, tenu=2.2, secondes=0.25)))
        g = pose(cx + rm * np.cos(a), cy + rm * np.sin(a), z, lacet)
        fait = {"lampe": _repere_lampe, "chaine": _repere_chaine, "casque": _repere_casque, "ancre": _repere_ancre}[q.signe](D, g, lieu, q, cotes, (cx, cy, z, rm, a))
        D.repere("repere_geant", q.mot, (g @ [*fait, 1])[:3], lacet - 90, lieu, rang=k, signe=q.signe, couleur=list(q.couleur), son=q.son)


def _repere_lampe(D, g, lieu, q, cotes, salle):
    h = E.LANTERNE_H
    D.met(D.module("lanterne_geante", E.lanterne_geante), g @ pose(0, 0, h), lieu, patine=0.3, seve=0.8)
    f = E.LANTERNE + (0, 0, h)
    D.lampe("POINT", (g @ [f[0], f[1] - 1.9, f[2] - 0.9, 1])[:3], 410, q.couleur, 0.55, lieu, priorite=0, portee=22, reflet=0.2)
    return f


def _repere_chaine(D, g, lieu, q, cotes, salle):
    return np.array([1.3, A.devant_gouffre(D.plan.pieces[int(lieu[1:])].l) - salle[3], 4.0])      # la grande chaîne, devant ses eaux


def _repere_casque(D, g, lieu, q, cotes, salle):
    cx, cy, z, rm, a = salle
    D.met(D.module("enseigne_casque", E.enseigne_casque), g, lieu, patine=0.12, cendre=0.05, seve=1.0)
    c = E.CASQUE
    D.lampe("SPOT", (g @ [2.4, -8.6, 3.6, 1])[:3], 1250, (1.0, 0.80, 0.62), 0.35, lieu, vers=tuple((g @ [0, c[1], c[2], 1])[:3]), angle=40, priorite=0, portee=14, reflet=0.0)
    D.lampe("POINT", (g @ [*E.FENTE, 1])[:3], 260, (1.0, 0.16, 0.05), 0.12, lieu, priorite=1, portee=9, reflet=0.3)
    D.lampe("AREA", (g @ [0, -5.0, 9.5, 1])[:3], 85, (1.0, 0.13, 0.05), 5.0, lieu, vers=tuple((g @ [0, 0, 3.0, 1])[:3]), priorite=1, portee=14, reflet=0.0)
    return E.CASQUE


def _repere_ancre(D, g, lieu, q, cotes, salle):
    cx, cy, z, rm, a = salle
    m = min((t for t, _ in _milieux(cotes, rm)), key=lambda t: _ecart(t, a))
    h = pose(cx + rm * np.cos(m), cy + rm * np.sin(m), z, np.degrees(m) - 90)
    D.met(D.module("ancre_murale", E.ancre_murale), h, lieu, patine=0.35)
    for x, z0, w, c in ((-4.6, 1.0, 1100, q.couleur), (4.2, 8.6, 1300, (0.42, 0.72, 1.0))):    # deux lumières rasantes : la silhouette d'abord
        D.lampe("SPOT", (h @ [x, -4.4, z0, 1])[:3], w, c, 0.3, lieu, vers=tuple((h @ [0, -0.6, 4.4, 1])[:3]), angle=74, priorite=1, portee=13, reflet=0.0)
    return (np.linalg.inv(g) @ h @ [*E.ANCRE, 1])[:3]


def _cote_du_vide(plan, p):
    """Côté de l'arène du gardien où rien n'est bâti sur au moins six cases : la baie s'ouvre là."""
    mieux, large = None, 5
    for d in COTES:
        libre = 0
        for k in range(1, 12):
            q = [(p.x - k, p.y + j) if d == (-1, 0) else (p.x + p.l - 1 + k, p.y + j) if d == (1, 0) else (p.x + j, p.y - k) if d == (0, -1) else (p.x + j, p.y + p.h - 1 + k) for j in range(p.l)]
            if not all(plan.libre(c) for c in q):
                break
            libre = k
        if any(o.vers == d for o in plan.portes_de(p.id)):
            continue
        if libre > large:
            mieux, large = d, libre
    return None if mieux is None else float(np.arctan2(*nord(mieux)[::-1]))


def _scene_arene(D, p, lieu, portes, baies, cotes, rm):
    plan, z, C = D.plan, p.z, p.l
    cx, cy, _ = plan.centre_piece(p.id)
    if plan.theme and p.genre == "boss" and baies is not None:
        D.met(D.module("gouffre", A.gouffre, C), pose(cx, cy, z, np.degrees(baies) - 90), lieu, patine=0.40, humide=1.0, cendre=0.0, seve=0.8)      # la paroi ruisselle : sombre, elle laisse la lumière aux cascades
        u = np.array([np.cos(baies), np.sin(baies)])
        gb = pose(cx, cy, z, np.degrees(baies) - 90)
        D.met(D.module("corniche_gouffre", A.corniche_gouffre, C), gb, lieu, patine=0.35, humide=0.6)
        for i, q in enumerate(A.lampes_corniche(C)):
            D.lampe("POINT", (gb @ [*q, 1])[:3], 420, (1.0, 0.50, 0.16), 0.14, lieu, priorite=1 if i in (1, 3) else 2, portee=9)
        for v, (al, haut, l) in enumerate(((-0.60, 19.0, 2.6), (0.24, 23.0, 1.7), (0.80, 15.0, 3.4))):    # les mêmes eaux que sur l'image d'Oréa
            x, y, n = A.sur_gouffre(C, al)
            D.met(D.module(f"cascade_gouffre_{v}", V.cascade, l, haut + 25.0, 0.8, 4 + v), gb @ pose(x, y, haut, lacet_de(n)), lieu, seve=1.0)
        D.met(D.module("chaine_gouffre", A.chaine_gouffre), gb @ pose(-1.3, A.devant_gouffre(C), 0, lacet=24, roulis=6), lieu, role="chaine_gouffre", patine=0.42, humide=0.5)
        D.mobiles.append(Mobile("chaine_gouffre", "chaine", lieu, None, "treize_mesures", dict(balancement_deg=1.6, tension_s=1.4)))
        ou = lambda r_, h_: (*(np.array([cx, cy]) + u * (rm + r_)), z + h_)
        D.lampe("AREA", ou(12, 13.0), 11000, (0.30, 0.80, 0.90), 13.0, lieu, vers=(cx - u[0] * 2, cy - u[1] * 2, z + 1.5), priorite=0, portee=40)
        D.lampe("AREA", ou(13, -17.0), 1500, (0.10, 0.60, 0.62), 14.0, lieu, vers=ou(17, 6), priorite=1, portee=38)
        D.lampe("AREA", ou(15, 25.0), 4200, (0.56, 0.88, 0.95), 9.0, lieu, vers=ou(18, 0.0), priorite=0, portee=44)      # le jour entre par le haut du gouffre et se perd en descendant
        D.repere("brume", "gouffre", ou(17.5, -26.0), np.degrees(baies), lieu, couleur=[0.34, 0.62, 0.66], taille_m=[11.0, 54.0, 52.0], densite=0.020, appui=8.0)      # l'air du vide, derrière la chaîne : elle s'y découpe en noir
    if p.genre == "arena" and "link" in str(p.combat):
        D.met(D.module("chaines_pendantes", R.chaines_pendantes), pose(cx, cy, z + A.gabarit(C)[1] - 0.6), lieu)


def plan_faction(p):
    """Qui tient cette arène, d'après le nom de sa rencontre."""
    n = str(p.combat)
    return "guard" if "stairs" in n or "guard" in n else "ringer" if "ringer" in n else "link" if "link" in n else ""


def _milieux(cotes, rm):
    """Milieu de chaque travée pleine, d'après les côtes qui la bordent."""
    a = sorted(t % (2 * np.pi) for t, _ in cotes)
    for u, v in zip(a, a[1:] + [a[0] + 2 * np.pi]):
        if 0.7 < (v - u) * rm / A.TRAVEE < 1.3:
            yield (u + v) / 2, v - u


# ---- combats ----------------------------------------------------------------------------------------------------------------------------------------
def _combats(D):
    """Repère de combat de chaque arène : l'axe des X du moteur va de la porte d'entrée vers le centre."""
    plan = D.plan
    for p in plan.pieces:
        if not p.ronde:
            continue
        cx, cy, _ = plan.centre_piece(p.id)
        e = next((o for o in plan.portes_de(p.id) if o.bout == 1), None) or plan.portes_de(p.id)[0]
        q = np.array(plan.centre(e.case)[:2]) + RIVE * np.array(nord(e.vers))
        yaw = float(np.degrees(np.arctan2(cy - q[1], cx - q[0])))
        D.repere("combat", p.combat or "", (cx, cy, p.z), yaw, f"p{p.id}", rencontre=p.rencontre, gardien=p.genre == "boss", rayon_libre_m=round(float(A.rayon_libre(p.l)), 3))
