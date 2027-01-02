"""Les maisons d'Ostrelle, la ville-gare posée sur le dos d'un Titan : le catalogue, et le choix d'une maison pour une place du plan.

Seize maisons courantes : huit caractères (A à H), chacun à deux et à trois niveaux, sur 9,0 x 7,75 m.
    A Le Wagon, B Le Pignon à l'heure, C La Consigne, D L'Aiguilleur, E La Coque, F La Côte, G L'Atelier d'horloger, H Le Dortoir.
Cinq maisons uniques de la grand-place, à l'emprise exacte de celles qu'elles remplacent, et les deux maisons des joueurs.

Toutes ont la façade vers -Y, la porte en x = 0 et le sol à z = 0. Le code est réparti selon ce qu'il dessine :
    maisons_outils.py            la forge d'une maison, murs, toits, baies, bois, traces de vie
    maisons_pieces.py            casiers, tourelles, sémaphores, coques, côtes, engrenages, alcôves
    maisons_caracteres.py        les caractères A à E
    maisons_caracteres_suite.py  les caractères F à H
    maisons_place.py             l'Auberge, le Comptoir, les Logements, les Guildes, la Halle
    maisons_joueurs.py           la Maison du Quai Neuf et la Maison des Horaires

Contrôle : python -m tools.titans.ville.maisons [noms...]        Export : --export DOSSIER
"""
from __future__ import annotations

from ..commun.actif import Actif, main
from .maisons_caracteres import aiguilleur, consigne, coque, pignon, wagon
from .maisons_caracteres_suite import dortoir, horloger, os_du_titan
from .maisons_joueurs import maison_des_horaires, quai_neuf
from .maisons_place import auberge, comptoir, guildes, halle, logements

EMPRISE = (9.0, 7.75)                                            # largeur et profondeur des maisons courantes, en mètres
CARACTERES = {
    "A": (wagon, "Le Wagon"), "B": (pignon, "Le Pignon à l'heure"), "C": (consigne, "La Consigne"), "D": (aiguilleur, "L'Aiguilleur"),
    "E": (coque, "La Coque"), "F": (os_du_titan, "La Côte"), "G": (horloger, "L'Atelier d'horloger"), "H": (dortoir, "Le Dortoir des caravaniers"),
}
UNIQUES = {
    "Auberge": (auberge, "L'Auberge du Quart d'heure"), "Comptoir": (comptoir, "Le Comptoir des Marées"), "Logements": (logements, "Bureau des logements"),
    "Guildes": (guildes, "Registre des guildes"), "Halle": (halle, "Marché de l'Heure"),
}
JOUEURS = {"Quai_Neuf": (quai_neuf, "Maison du Quai Neuf"), "Horaires": (maison_des_horaires, "Maison des Horaires")}

CATALOGUE = {f"SM_AEL_OST_Maison_{lettre}{n}": Actif(lambda d, faire=faire, n=n: faire(d, n), 18000, note=f"{titre}, {n} niveaux")
             for lettre, (faire, titre) in CARACTERES.items() for n in (2, 3)}
CATALOGUE |= {f"SM_AEL_OST_{nom}": Actif(faire, 30000, note=titre) for nom, (faire, titre) in UNIQUES.items()}
CATALOGUE |= {f"SM_AEL_OST_{nom}": Actif(faire, 35000, note=titre) for nom, (faire, titre) in JOUEURS.items()}


def choisir(piece) -> tuple[str, float, float]:
    """Pour une maison du plan, le nom de l'actif et son échelle en x et en y.

    `piece` porte `variant` (0, 2, … 14 : le caractère) et `size_m` (largeur, profondeur, hauteur des murs). L'échelle reste entre
    0,95 et 1,05 : au-delà les portes et les fenêtres se déformeraient ; c'est à l'assemblage d'aligner la façade sur la rue."""
    largeur, profondeur, hauteur = piece["size_m"]
    lettre = "ABCDEFGH"[int(piece["variant"]) // 2 % 8]
    borner = lambda e: min(1.05, max(0.95, e))
    return f"SM_AEL_OST_Maison_{lettre}{2 if hauteur < 7.75 else 3}", borner(largeur / EMPRISE[0]), borner(profondeur / EMPRISE[1])


if __name__ == "__main__":
    raise SystemExit(main(CATALOGUE))
