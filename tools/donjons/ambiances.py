"""L'ambiance de chaque donjon : lumière, brume, âge des murs. Les modules sont communs, l'ambiance ne l'est pas.

`vie(z)` donne patine, humidité et cendre à une profondeur ; `lieux` corrige une pièce par son nom de scène.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class Ambiance:
    nom: str
    paliers: tuple                         # (profondeur, patine, humide, cendre), de haut en bas
    lampe: tuple = (1.0, 0.82, 0.60)
    applique_w: float = 70.0
    clef_w: float = 120.0
    couloir_w: float = 110.0
    arene_w: float = 1500.0
    appoint: tuple = (0.26, 0.70, 0.92)    # lumière froide qui débouche les ombres, sans reflet ni ombre
    ciel: tuple = (0.55, 0.78, 1.0)        # ce qu'on voit au bout des puits
    appoint_w: float = 900.0
    appoint_piece_w: float = 26.0          # par case de pièce ou de couloir
    fond: tuple = (0.030, 0.075, 0.090)    # lumière d'ambiance
    brume: tuple = (0.55, 0.80, 0.82)
    densite: float = 0.006
    jour_arene: dict = field(default_factory=lambda: dict(watts=70000, couleur=(1.0, 0.93, 0.80)))
    jour_gardien: dict = field(default_factory=lambda: dict(watts=26000, couleur=(0.72, 0.92, 1.0)))
    lieux: dict = field(default_factory=dict)

    def vie(self, z):
        p = sorted(self.paliers)
        h = [q[0] for q in p]
        return {k: float(np.interp(z, h, [q[i + 1] for q in p])) for i, k in enumerate(("patine", "humide", "cendre"))}


    def regle(self, lieu, cle):
        """Valeur propre à une pièce, sinon celle du donjon."""
        return self.lieux.get(lieu, {}).get(cle, getattr(self, cle))


# Les Maillons d'Oréa. Trois étages : le quai respire encore le jour, les côtes sentent la lampe, la chaîne sent la mer.
MAILLONS = Ambiance(
    nom="Les Maillons d'Oréa",
    paliers=((0.0, 0.22, 0.40, 0.04), (-7.0, 0.32, 0.42, 0.10), (-13.0, 0.42, 0.34, 0.26), (-20.0, 0.46, 0.44, 0.14), (-25.0, 0.56, 0.72, 0.04), (-33.0, 0.60, 0.80, 0.10)),
    lieux={
        "ladder": dict(clef_w=46.0, applique_w=40.0, appoint_piece_w=20.0),
        "refectory": dict(vie=dict(patine=0.24, humide=0.14, cendre=0.10), clef_w=44.0, applique_w=34.0),
        "round": dict(vie=dict(cendre=0.42), clef_w=90.0, applique_w=60.0),
        "shaft": dict(vie=dict(patine=0.62, humide=0.80, cendre=0.0), appoint_piece_w=44.0, appoint=(0.14, 0.74, 0.80)),
        "gardien": dict(vie=dict(patine=0.46, humide=0.55, cendre=0.34)),
        # quatre combats, quatre lumières : le jour du quai, la lampe, la mer, puis la relève
        "arene_0": dict(vie=dict(cendre=0.36), jour_arene=dict(watts=90000, couleur=(1.0, 0.92, 0.78))),
        "arene_1": dict(vie=dict(humide=0.40, patine=0.34), jour_arene=dict(watts=30000, couleur=(1.0, 0.78, 0.50)), arene_w=2100.0, appoint_w=500.0),
        "arene_2": dict(vie=dict(humide=0.85, patine=0.70), jour_arene=dict(watts=80000, couleur=(0.42, 0.95, 0.92)), arene_w=800.0, appoint_w=1500.0),
    },
)

PAR_THEME = {"underways": MAILLONS}


def ambiance(theme):
    return PAR_THEME.get(theme, MAILLONS)
