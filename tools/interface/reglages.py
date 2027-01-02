"""La table des réglages, design/interface/tables/reglages.json : lecture, vérification et valeurs possibles.

    python -m tools.interface.reglages      vérifie la table

Elle décrit chaque réglage une seule fois, pour le C++, la fiche et la page d'essai. Ce sont des préférences de l'appareil :
le serveur n'en sait rien. `Hote` tient le rôle du jeu, pour comparer la page d'essai à une seconde écriture des mêmes règles.
"""
import json
from functools import lru_cache
from pathlib import Path

from tools.story.data import table as records

PATH = Path(__file__).resolve().parents[2] / "design" / "interface" / "tables" / "reglages.json"
KINDS = {"choix", "reglette", "bascule"}
ZONES = {"image": 2, "liste": 2, "commandes": 2}           # colonnes de chaque forme d'onglet
ROWS = {"image": (6, 5), "liste": (3, 3), "commandes": (14, 16)}


class TableError(ValueError):
    pass


@lru_cache(maxsize=1)
def load():
    t = json.loads(PATH.read_text("utf-8"))
    check(t)
    return t


def choices(t, row):
    """Valeurs écrites dans la table ; None si la machine ou une réglette en décide."""
    if row["genre"] == "bascule":
        return ["oui", "non"]
    if row["genre"] == "reglette":
        return [str(v) for v in range(row["min"], row["max"] + 1, row["pas"])]
    if row["valeurs"] == "niveaux":
        return [n["id"] for n in t["niveaux"]]
    return None if row["valeurs"] == "machine" else [v["id"] for v in row["valeurs"]]


def keys(t, kind):
    """Touches permises pour « touche » ou « bouton », combinaisons comprises."""
    k = t["touches"]
    if kind == "touche":
        return {**k["clavier"], **k["souris"]}
    return {**k["manette"], **{f"{a}+{b}": f"{x} + {y}" for a, x in k["combinaison"].items() for b, y in k["manette"].items()}}


def layout(t, tab):
    """Lignes d'un onglet, colonne par colonne : [(groupe, [lignes])]."""
    rows = t["actions"] if tab == "commandes" else t["reglages"]
    form = next(o["forme"] for o in t["onglets"] if o["id"] == tab)
    return [[(g, [r for r in rows if r["groupe"] == g["id"]]) for g in t["groupes"] if g["onglet"] == tab and g["colonne"] == c] for c in range(ZONES[form])]


def need(ok, text):
    if not ok:
        raise TableError(text)


def check(t):
    need(t["schema_version"] == 1, "version inconnue")
    need(len(t["niveaux"]) == 5 and [n["id"] for n in t["niveaux"]] == list("01234"), "cinq profils, de 0 à 4")
    groups = {g["id"]: g for g in t["groupes"]}
    tabs = {o["id"]: o for o in t["onglets"]}
    need(len(groups) == len(t["groupes"]) and len(tabs) == 5, "groupe ou onglet en double")
    seen = {t["profil"]["cle"]}
    need(t["profil"]["defaut"] in "01234", "profil de départ inconnu")
    for r in t["reglages"]:
        where = f"réglage {r['cle']}"
        need(r["cle"] not in seen and "." not in r["cle"], f"{where} : clé en double ou réservée")
        seen.add(r["cle"])
        need(r["groupe"] in groups and groups[r["groupe"]]["onglet"] != "commandes", f"{where} : groupe inconnu")
        need(r["genre"] in KINDS and r["nom"] and r["aide"] and isinstance(r["unreal"], list), f"{where} : genre, nom, aide ou unreal")
        known = choices(t, r)
        need(known is None or r["defaut"] in known, f"{where} : valeur de départ impossible")
        need(set(r.get("precisions", {})) <= set(known or ()), f"{where} : précision sur une valeur inconnue")
        need(known is None or len(known) > 1 or r.get("seul"), f"{where} : une seule valeur, sans dire pourquoi")
    rows = {r["cle"]: r for r in t["reglages"]}
    for r in t["reglages"]:
        if d := r.get("depend"):
            need(d["cle"] in rows and d["cle"] != r["cle"] and d["raison"] and isinstance(d["bloque"], bool), f"réglage {r['cle']} : dépendance")
            need(set(d.get("valeurs", d.get("sauf", ()))) <= set(choices(t, rows[d["cle"]])) and ("valeurs" in d) != ("sauf" in d), f"réglage {r['cle']} : valeurs de la dépendance")
    ids = [a["id"] for a in t["actions"]]
    need(len(set(ids)) == len(ids), "action en double")
    for kind in ("touche", "bouton"):
        used, known = {}, keys(t, kind)
        for a in t["actions"]:
            need(a["groupe"] in groups and groups[a["groupe"]]["onglet"] == "commandes", f"action {a['id']} : groupe inconnu")
            key = a[kind]
            need(not key or key in known, f"action {a['id']} : {kind} inconnue {key}")
            need(not key or key not in used, f"{kind} {key} donnée à {a['id']} et à {used.get(key)}")
            need(not (kind == "bouton" and key and "bouton_fixe" in a), f"action {a['id']} : bouton fixe et bouton choisi")
            used[key] = a["id"]
    azerty, board = t["touches"]["azerty"], t["touches"]["clavier"]
    need(sorted(board[k] for k in azerty.values() if k in board) == list("0123456789") and not set(azerty) & set(keys(t, "touche")), "azerty : chaque chiffre une fois, sous un autre nom")
    need(not set(t["touches"]["annuler"]) & (set(keys(t, "touche")) | set(keys(t, "bouton"))), "une touche qui annule ne peut pas servir")
    for tab in tabs.values():
        for column, limit in zip(layout(t, tab["id"]), ROWS[tab["forme"]]):
            count = sum(len(r) for _, r in column)
            need(1 <= count <= limit, f"onglet {tab['id']} : {count} lignes dans une colonne de {limit}")
            need(tab["forme"] == "commandes" or len(column) == 1, f"onglet {tab['id']} : un groupe par colonne")
    need(t["exemple"]["personnage"] in records("npcs"), "personnage de l'exemple inconnu")


def owner(t, key):
    """Action dont c'est la touche de départ. Un « & » d'AZERTY est le chiffre 1."""
    name = t["touches"]["azerty"].get(key, key)
    return next((a["id"] for a in t["actions"] if name and a["touche"] == name), "")


def defaults(t, machine):
    """Valeurs de départ sur cette machine. Un niveau impossible descend au plus haut possible."""
    out = {t["profil"]["cle"]: t["profil"]["defaut"]}
    for r in t["reglages"]:
        v = machine["native"] if r["defaut"] == "machine" else r["defaut"]
        if r.get("valeurs") == "niveaux":
            banned = machine["impossible"].get(r["cle"], {})
            v = max((n for n in "01234" if n <= v and n not in banned), default=v)
        out[r["cle"]] = v
    for a in t["actions"]:
        out[f"touche.{a['id']}"], out[f"bouton.{a['id']}"] = a["touche"], a["bouton"]
    return out


class Refus(Exception):
    pass


class Hote:
    """Ce que fait le jeu d'une demande : appliquer, garder, ou essayer sans garder. Une raison donnée à la valeur vide ferme tout le réglage."""

    def __init__(self, t, machine, saved=()):
        self.t, self.machine = t, machine
        self.kept = defaults(t, machine)                       # écrit sur le disque
        for key, value in dict(saved).items():                 # un fichier abîmé laisse les valeurs de départ
            if self.possible(key, value) and not self.reason(key, value):
                self.kept[key] = value
        self.live = dict(self.kept)                            # en vigueur

    def reason(self, key, value):
        banned = self.machine["impossible"].get(key, {})
        return banned.get("") or banned.get(value)

    def possible(self, key, value):
        kind, _, action = key.partition(".")
        if action:
            row = next((a for a in self.t["actions"] if a["id"] == action), None)
            return row is not None and kind in ("touche", "bouton") and not (kind == "bouton" and "bouton_fixe" in row) and (not value or value in keys(self.t, kind))
        if key == self.t["profil"]["cle"]:
            return value in list("01234")
        row = next((r for r in self.t["reglages"] if r["cle"] == key), None)
        return row is not None and value in (self.machine["resolutions"] if row.get("valeurs") == "machine" else choices(self.t, row))

    def do(self, verb, key, value):
        if not self.possible(key, value):
            raise Refus(self.machine["inconnu"])
        if reason := self.reason(key, value):
            raise Refus(reason)
        self.live[key] = value
        if verb == "regler":
            self.kept[key] = value


if __name__ == "__main__":
    t = load()
    print(f"{len(t['reglages'])} réglages, {len(t['actions'])} actions, {len(keys(t, 'touche'))} touches, {len(keys(t, 'bouton'))} boutons et combinaisons")
