"""Réglages d'essai : la vraie table, et deux machines pour voir ce que l'hôte peut refuser.

La machine de référence reprend la carte du PC de développement, RTX 3070 Ti 8 Go ; son écran est supposé en 2560 × 1440.
"""
from .. import reglages

ECRAN = "Reglages"
SCREENS = ["1280x720", "1600x900", "1920x1080", "2560x1440"]
# Epic demande au moins une GTX 1070 pour l'éclairage Lumen, employé à partir du niveau Élevé.
LIMITED = "Ta carte graphique ne calcule pas cette lumière."
MACHINES = {
    "reference": {"nom": "PC de référence", "carte": "GeForce RTX 3070 Ti", "memoire_go": 8, "resolutions": SCREENS, "native": "2560x1440", "manette": True, "impossible": {}},
    "modeste": {"nom": "Petit PC", "carte": "GeForce GTX 1050 Ti", "memoire_go": 4, "resolutions": SCREENS[:3], "native": "1920x1080", "manette": False,
                "impossible": {"eclairage": {n: LIMITED for n in "234"}}},
}
UNKNOWN, FULL = "Ce réglage n’existe pas sur cette machine.", "Le réglage n’a pas pu être enregistré."


def machine(name):
    return {**MACHINES[name], "inconnu": UNKNOWN}


def build(places, voie):
    table = reglages.load()
    return {"table": table, "machines": {k: machine(k) for k in MACHINES}, "machine": "reference", "refus": FULL,
            "valeurs": {k: reglages.defaults(table, machine(k)) for k in MACHINES}}
