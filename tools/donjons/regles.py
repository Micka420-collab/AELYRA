"""Ce que les données de combat imposent au décor : distances, nombre de joueurs, qui se bat où. Lu, jamais recopié."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
CORPS = 0.40                               # rayon d'un joueur dans le moteur de combat (Stats::radius)


@lru_cache
def lis(nom):
    return json.loads((RACINE / f"design/data/{nom}.json").read_text(encoding="utf-8"))["records"]


def fiche(nom, id_):
    r = next((x for x in lis(nom) if x["id"] == id_), None)
    if r is None:
        raise KeyError(f"{id_} manque dans {nom}.json")
    return r


def donjon(id_):
    return fiche("dungeons", id_)


def recit(id_):
    return fiche("dungeon_stories", id_)


def heraut(id_, secours=()):
    """Les trois phrases de l'annonce : deux toujours dites, la dernière seulement quand le danger est grand. `secours` : avant que dungeons.json les porte."""
    h = donjon(id_).get("herald")
    return (*h["lines"], h["last"]) if h else tuple(secours)


def rencontres(id_):
    """Combats d'un donjon : {identifiant: [créatures]}."""
    return {e["id"]: [s["creature_id"] for s in e["spawn"] for _ in range(s["count"])] for e in donjon(id_)["encounters"]}


@dataclass(frozen=True)
class Combat:
    id: str
    donjon: str
    rayon: float                           # disque de combat
    creatures: tuple                       # le gardien d'abord
    groupe: tuple                          # (seul, conseillé, plus grand)


@lru_cache
def combat(id_):
    for d in lis("dungeons"):
        for e in d["encounters"]:
            if e["id"] == id_:
                return Combat(id_, d["id"], float(d["arena_radius_m"]), tuple(s["creature_id"] for s in e["spawn"] for _ in range(s["count"])), (d["group_min"], d["group_target"], d["group_max"]))
    raise KeyError(f"combat {id_} absent de dungeons.json")


@dataclass(frozen=True)
class Portee:
    """Une attaque mesurée depuis le corps du gardien. `rayon` : au-delà, plus `CORPS`, elle ne touche plus."""
    nom: str
    rang: int                              # place dans la fiche, à partir de 1 : ce que le gardien compte à voix haute
    forme: str                             # cone, line, around
    rayon: float


def portees(creature, limite):
    """Attaques centrées sur le gardien et plus courtes que la salle, de la plus proche à la plus lointaine."""
    r = []
    for i, a in enumerate(fiche("creature_combat", creature)["attacks"], 1):
        f = a["shape"]["type"]
        d = a["shape"].get("radius_m") if f == "around" else a["range_m"] if f in ("cone", "line") else None
        if d and d + CORPS < limite - 0.5:
            r.append(Portee(a["name"], i, f, float(d)))
    r.sort(key=lambda p: (p.rayon, p.rang))
    sorties = []
    for p in r:                                            # deux attaques à moins de 60 cm d'écart partagent le même cercle, le plus grand
        if sorties and p.rayon - sorties[-1].rayon < 0.6:
            sorties.pop()
        sorties.append(p)
    return sorties


def cercle_par_joueur(creature):
    """Plus grand cercle posé sous chaque joueur, ou 0 : deux postes tenus ne doivent pas se toucher."""
    return max([a["shape"].get("radius_m", 0) for a in fiche("creature_combat", creature)["attacks"] if a["shape"]["type"] == "circle_each"] or [0])


def rayon_postes(creature, limite):
    """Où poser les postes : hors de l'onde centrée sur le gardien, à portée du soigneur, loin du bord."""
    ondes = [p.rayon for p in portees(creature, limite) if p.forme == "around"] or [0]
    return max(9.5, max(ondes) + CORPS + RAYON_POSTE + 0.15)


RAYON_POSTE = 1.05                         # le cercle d'un poste : la place d'une personne et de son arme
