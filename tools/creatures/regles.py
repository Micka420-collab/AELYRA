"""Les règles de combat vues par l'animation : ce que le serveur décide, en centimètres et en secondes.

Une bête ne choisit ni sa portée, ni l'instant où elle touche, ni sa vitesse : elle montre ce que les tables du jeu
disent. `accorde` compare un geste à sa règle ; si l'une change sans l'autre, le geste est refusé et le message dit
quoi régler. Les tables sont celles du serveur (`design/data`), jamais une copie.

Comment le serveur mesure un coup (`tools/combat/engine.py`, `_reach`) : la distance va du centre de la bête au bord de
la cible, l'attaque tombe `cast_s` après son annonce, puis la bête se remet pendant `recover_s`.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

DONNEES = Path(__file__).resolve().parents[2] / "design" / "data"
M = 100.0                                                # un mètre des règles, en centimètres
VISEES = ("cone", "line", "target")                      # formes où la bête doit atteindre sa cible du bout de son coup
COURT, LONG = 0.05, 0.10                                 # part de la portée : un coup visible peut arriver un peu avant, ou dépasser un peu
SOL = 0.05                                               # part du rayon de l'onde : un poing resté plus haut n'a pas frappé le sol


@dataclass(frozen=True)
class Attaque:
    """Une attaque du serveur. Une forme sans angle, sans rayon ou sans largeur garde zéro."""
    id: str
    nom: str
    annonce: str
    preparation: float                                   # secondes avant que le coup porte
    retour: float                                        # secondes pour se remettre
    recharge: float
    portee: float                                        # centimètres, du centre de la bête au bord de la cible
    forme: str
    angle: float = 0.0                                   # ouverture totale d'un cône, en degrés
    rayon: float = 0.0                                   # onde ou zone, en centimètres
    largeur: float = 0.0                                 # couloir d'une ligne, en centimètres
    au_sol: bool = True                                  # un joueur en l'air l'évite

    @property
    def duree(self) -> float:
        return self.preparation + self.retour


@dataclass(frozen=True)
class Creature:
    id: str
    nom: str
    longueur: float                                      # centimètres
    triangles: int                                       # budget du modèle le plus fin
    texture_max: int                                     # pixels, réglage normal du jeu
    zone: str
    rayon: float = 0.0                                   # encombrement au sol ; zéro si la créature ne se bat pas
    vitesse: float = 0.0                                 # centimètres par seconde
    boss: bool = False
    attaques: dict[str, Attaque] = field(default_factory=dict)
    variantes: dict[str, dict] = field(default_factory=dict)

    def a_taille(self, taille: float) -> "Creature":
        """La même bête à une autre taille : ses longueurs suivent, ses durées et sa vitesse sont à la table de dire."""
        if not 0.1 <= taille <= 10:
            raise ValueError(f"taille {taille} hors de toute mesure")
        k = float(taille)
        return replace(self, longueur=self.longueur * k, rayon=self.rayon * k,
                       attaques={i: replace(a, portee=a.portee * k, rayon=a.rayon * k, largeur=a.largeur * k) for i, a in self.attaques.items()})


@lru_cache(maxsize=8)
def _table(chemin: Path) -> dict[str, dict]:
    r = {}
    for x in json.loads(chemin.read_text(encoding="utf-8"))["records"]:
        if x["id"] in r:
            raise ValueError(f"{chemin.name} : {x['id']} est écrit deux fois")
        r[x["id"]] = x
    return r


def _attaque(a: dict) -> Attaque:
    f = a["shape"]
    return Attaque(a["id"], a["name"], a["telegraph"], float(a["cast_s"]), float(a["recover_s"]), float(a["cooldown_s"]), a["range_m"] * M, f["type"],
                   float(f.get("angle_deg", 0)), f.get("radius_m", 0) * M, f.get("width_m", 0) * M, bool(a.get("ground", False)))


def lit(identifiant: str, dossier: Path = DONNEES) -> Creature:
    """Une créature et ses attaques. Une créature paisible n'a pas de fiche de combat : ni attaque, ni vitesse."""
    dossier = Path(dossier)
    try:
        c = _table(dossier / "creatures.json")[identifiant]
    except KeyError:
        raise KeyError(f"{identifiant} n'est pas dans creatures.json") from None
    r = Creature(c["id"], c["name"], c["length_m"] * M, int(c["triangle_budget"]), int(c["texture_max_px"]), c["zone_id"])
    k = _table(dossier / "creature_combat.json").get(identifiant)
    if k is None:
        return r
    return replace(r, rayon=k["radius_m"] * M, vitesse=k["speed_mps"] * M, boss=bool(k["boss"]), attaques={a["id"]: _attaque(a) for a in k["attacks"]},
                   variantes={v["id"]: v for v in k["variants"]})


# ---- l'accord entre un geste et sa règle ----------------------------------------------------------------------------------
def _s(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".").replace(".", ",") + " s"


def controle_marques(g) -> list[str]:
    """Ce que le jeu lira du geste tient debout : contacts sur une image, passage tranchant, élan et lueur dans l'ordre."""
    r, fin = [], g.duree + 1e-6
    for c in g.contacts:
        try:
            g.image(c)
        except ValueError:
            r.append(f"le contact à {_s(c)} ne tombe pas sur une image ({g.cadence} par seconde)")
    if list(g.contacts) != sorted(set(g.contacts)):
        r.append(f"les contacts {g.contacts} ne se suivent pas")
    if g.contacts and not g.frappe:
        r.append("aucun point d'accroche ne frappe (Geste.frappe)")
    if g.fenetre is not None:
        a, b = g.fenetre
        if not 0 <= a < b <= fin:
            r.append(f"le passage tranchant {g.fenetre} sort du geste")
        elif not g.contacts or not a <= g.contacts[-1] <= b:
            r.append(f"le passage tranchant {g.fenetre} ne contient pas le dernier contact")
        elif len(g.contacts) > 1 and a <= g.contacts[-2]:
            r.append(f"le passage tranchant commence avant le coup d'avertissement de {_s(g.contacts[-2])}")
    if g.bond is not None:
        a, b, long = g.bond
        if not 0 <= a < b <= fin or long <= 0:
            r.append(f"l'élan {g.bond} doit aller d'un départ à une arrivée, sur une longueur positive")
        elif g.contacts and b > g.contacts[-1] + 1e-6:
            r.append(f"l'élan arrive à {_s(b)}, après le contact à {_s(g.contacts[-1])}")
        # le jeu avance la bête pendant ce temps : un pied resté posé raclerait le sol
        i, j = math.ceil(a * g.cadence - 1e-6), math.floor(b * g.cadence + 1e-6)
        poses = [o for o, x in g.appuis.items() if any(x[i:j])]
        if poses:
            r.append(f"pendant l'élan, {', '.join(poses)} reste au sol et glisserait")
    if g.lueur:
        t = [x[0] for x in g.lueur]
        if t != sorted(set(t)) or t[0] < 0 or t[-1] > fin:
            r.append("les clés de la lueur ne se suivent pas, ou sortent du geste")
        if min(x[1] for x in g.lueur) < 0:
            r.append("la lueur ne peut pas être négative")
        if g.boucle and abs(g.lueur[0][1] - g.lueur[-1][1]) > 1e-9:
            r.append("la lueur d'une boucle doit finir comme elle commence")
    return r


def ecarts(g, a: Attaque, frappes: dict[str, list]) -> list[str]:
    """Tout ce qui sépare un geste d'attaque de sa règle, en français. Liste vide : ils sont d'accord.

    `frappes` : pour chaque point d'accroche qui frappe, sa place (x, y, z) au dernier contact, la bête étant à l'origine
    et regardant vers +X, avant l'élan.
    """
    r = controle_marques(g)
    if g.nom != a.id:
        r.append(f"il s'appelle {g.nom}, le serveur attend {a.id}")
    if not g.contacts:
        return r + ["il ne dit pas quand il touche (Geste.contacts)"]
    if abs(g.contacts[-1] - a.preparation) > 1e-6:
        r.append(f"il touche à {_s(g.contacts[-1])}, la règle frappe à {_s(a.preparation)} (cast_s)")
    if abs(g.duree - a.duree) > 1e-6:
        r.append(f"il dure {_s(g.duree)}, la règle compte {_s(a.duree)} (cast_s + recover_s)")
    if g.boucle:
        r.append("une attaque ne boucle pas")
    if not frappes:
        return r
    elan = g.bond[2] if g.bond is not None else 0.0
    if a.forme in VISEES:
        loin, qui = max((math.hypot(p[0] + elan, p[1]), n) for n, p in frappes.items())
        x, y = frappes[qui][0] + elan, frappes[qui][1]
        if loin < a.portee * (1 - COURT):
            r.append(f"{qui} arrive à {loin:.0f} cm du centre, la règle touche jusqu'à {a.portee:.0f} cm : il manque environ {a.portee - loin:.0f} cm d'élan (Geste.bond)")
        elif loin > a.portee * (1 + LONG):
            r.append(f"{qui} arrive à {loin:.0f} cm du centre, bien plus loin que les {a.portee:.0f} cm de la règle : le coup traverserait des cibles sans les toucher")
        if a.forme == "cone" and abs(math.degrees(math.atan2(y, x))) > a.angle / 2:
            r.append(f"{qui} frappe à {math.degrees(math.atan2(y, x)):.0f} degrés de l'axe, hors du cône de {a.angle:.0f} degrés")
        if a.forme == "line" and abs(y) > a.largeur / 2:
            r.append(f"{qui} frappe à {abs(y):.0f} cm de l'axe, hors du couloir de {a.largeur:.0f} cm")
    elif a.forme == "around" and a.au_sol:
        # l'onde part du sol : le jeu la dessine au rayon de la règle, encore faut-il que quelque chose le frappe
        bas, qui = min((p[2], n) for n, p in frappes.items())
        if bas > SOL * a.rayon:
            r.append(f"{qui} reste à {bas:.0f} cm du sol, l'onde de {a.rayon:.0f} cm n'a rien qui la lève")
    return r


def accorde(g, a: Attaque, frappes: dict[str, list]) -> dict:
    """Lève une erreur si le geste ne montre pas la règle. Renvoie ce que le jeu et les effets doivent en savoir."""
    e = ecarts(g, a, frappes)
    if e:
        raise ValueError(f"{a.nom} ({a.id}) et son geste ne sont plus d'accord : " + " ; ".join(e))
    return dict(attaque=a.id, contact_s=a.preparation, duree_s=round(a.duree, 6), portee_cm=round(a.portee, 3), forme=a.forme, onde_cm=round(a.rayon, 3) if a.forme == "around" else 0.0)


def accorde_course(g, c: Creature) -> dict:
    """La course suit la vitesse du serveur : sans cela, les pattes glissent."""
    e = controle_marques(g)
    if not g.boucle:
        e.append("elle ne boucle pas")
    if abs(g.vitesse - c.vitesse) > 0.5:
        e.append(f"ses pas vont avec {g.vitesse:.0f} cm/s, la règle dit {c.vitesse:.0f} cm/s (speed_mps)")
    if e:
        raise ValueError(f"{c.nom}, {g.nom} : " + " ; ".join(e))
    return dict(vitesse_cm_s=g.vitesse, cadence_min=round(min([v["speed_mult"] for v in c.variantes.values()] or [1.0]), 3),
                cadence_max=round(max([v["speed_mult"] for v in c.variantes.values()] or [1.0]), 3))
