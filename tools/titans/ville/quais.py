"""Les quais d'Ostrelle : tout ce par quoi l'on arrive, et tout ce par quoi l'on part.

Le ponton est un avant-bras, la passerelle articulée est la main : cinq phalanges, une paume, quatre doigts.

Repères. Le ponton, l'embarcadère et la passerelle partent de y = 0 et vont vers -Y, sol à z = 0. La barque, les
caravanes et la draisine avancent vers +X. Les kiosques servent du côté -Y. Le portique est fait pour x = +12 : à x = -12,
on le tourne d'un demi-tour. `IMPLANTATION` donne la place de chaque pièce dans le repère du ponton, `ESCALE` dans celui de
l'embarcadère, `main_tendue` calcule la passerelle pour un dénivelé donné.

    python -m tools.titans.ville.quais                      contrôle et bilan (un morceau de nom suffit à en choisir : Caravane)
    python -m tools.titans.ville.quais --export DOSSIER     écrit aussi les FBX et le manifeste
"""
from __future__ import annotations

import math

import numpy as np

from ..commun.actif import Actif, main
from ..commun.forge import Forge, rotation
from . import quais_barque as B
from . import quais_caravanes as C
from . import quais_kiosques as K
from . import quais_nacelle as N
from . import quais_passerelle as M
from . import quais_ponton as P
from .quais_outils import LARGEUR, LONGUEUR, NACELLE_X, NACELLE_Y

_OST = "SM_AEL_OST_"
_TROIS = "Trois actifs, une seule origine : les poser au même endroit. Coupes à y = -24,5 et -64,5."
# Une petite pièce change de niveau à la même distance que la grande qui la porte ou qu'elle côtoie : sinon, la porte est déjà un aplat quand la
# cabine a encore tous ses barreaux. Ses seuils sont ceux de l'autre, multipliés par le rapport de leurs tailles. La passerelle, elle, est coupée
# en bouts de neuf mètres que l'on a sous les pieds : ils gardent leur filet de corde jusqu'à soixante mètres au lieu de trente-six.
_COMME = {"Ponton_Garde_Bout": 0.17, "Cloche_Quai": 0.11, "Barriere": 0.21, "Passerelle_Segment": 0.6, "Passerelle_Paume": 0.6, "Passerelle_Doigt": 0.14, "Nacelle_Battant": 0.146, "Embarcadere_Planche": 0.21, "Draisine": 0.34, "Butoir": 0.39}
_MAIN = "Pivot à l'articulation d'entrée ; relever de a degrés = tourner de -a autour de X ; débattement ±16°. Pour franchir 90 m avec du dénivelé, étirer chaque pièce selon Y, de 3,6 % au plus : pose_denivele. "

CATALOGUE = {
    _OST + "Ponton_Racine": Actif(P.ponton_racine, 15000, note=_TROIS),
    _OST + "Ponton_Travee": Actif(P.ponton_travee, 26500, note=_TROIS),
    _OST + "Ponton_Tete": Actif(P.ponton_tete, 17000, note=_TROIS),
    _OST + "Ponton_Garde_Bout": Actif(P.garde_bout, 750, note="Ferme le bout du ponton de part et d'autre de la passerelle. Facultatif : sans lui, le bout est libre."),
    _OST + "Cloche_Quai": Actif(P.cloche_quai, 2500, note="Pivot au point d'attache (prise Cloche de Ponton_Tete). Elle balance autour de Y."),
    _OST + "Barriere": Actif(P.barriere, 1500, note="Pivot sur l'axe du bras : prises Barriere_G et Barriere_D du portique, dont les fourchettes la portent. Se lève en tournant autour de Y."),
    _OST + "Passerelle_Segment": Actif(M.segment, 9000, note=_MAIN + "Quatre segments et une paume font 45 m."),
    _OST + "Passerelle_Paume": Actif(M.paume, 12000, note=_MAIN + "Doigts : (position, roulis autour de Y) = " + "; ".join(f"({p[0]:.2f}, {p[1]:.2f}, {p[2]:.2f}) {r:.0f}" for p, r in M.DOIGTS)),
    _OST + "Passerelle_Doigt": Actif(M.doigt, 2500, note="Pivot à la phalange, modelé fermé ; s'ouvre de +50° autour de son X."),
    _OST + "Portique_Nacelle": Actif(N.portique, 9000, note="Origine au bord du ponton, +X vers le vide. Le câble de la cabine est SM_AEL_OST_Cable, étiré entre Crochet et Poulie."),
    _OST + "Nacelle": Actif(N.nacelle, 12000, note="Porte du côté -X. Les battants sont à part (prises Battant_G et Battant_D)."),
    _OST + "Nacelle_Battant": Actif(N.battant, 800, note="Pivot sur les gonds. Battant_G tel quel, Battant_D tourné d'un demi-tour. S'ouvre vers le dedans : -Z pour G, +Z pour D."),
    _OST + "Cable": Actif(N.cable_torsade, 500, note="Un mètre vers +Z, à étirer en Z."),
    _OST + "Embarcadere": Actif(B.embarcadere, 20000, note="Les deux premiers mètres sont un seuil de 2 cm, à poser sur le sol de la ville. Consoles jusqu'à z = -11."),
    _OST + "Embarcadere_Planche": Actif(B.planche_bord, 1500, note="Pivot au bord du quai (prise Planche) ; se relève en tournant autour de X. 5,95 m : du quai au pont de la barque."),
    _OST + "Reviens_Vite": Actif(B.reviens_vite, 30000, note="Proue vers +X, pont à z = 0. On embarque par les deux bords, x de -0,92 à +0,92."),
    _OST + "Caravane_A": Actif(C.caravane_a, 12000, note="Voie de 1,10 m. Marchepied vers -Y."),
    _OST + "Caravane_B": Actif(C.caravane_b, 12000, note="Voie de 1,10 m. Marchepied vers -Y, balcon vers -X."),
    _OST + "Draisine": Actif(C.draisine, 4000, note="Voie de 1,10 m."),
    _OST + "Butoir": Actif(C.butoir, 4000, note="Arrête ce qui vient de -X ; la voie finit à x = -0,95."),
    _OST + "Relais_Courriers": Actif(K.relais_courriers, 12000, note="3,60 x 2,40 m au sol ; on sert du côté -Y."),
    _OST + "Bureau_Reviens_Vite": Actif(K.bureau_reviens_vite, 12000, note="3,60 x 2,40 m au sol ; on sert du côté -Y."),
}
for _nom, _k in _COMME.items():
    CATALOGUE[_OST + _nom].ecrans = (1.0, *(round(e * _k, 4) for e in (0.30, 0.10, 0.03)))


# ------------------------------------------------------------------------------------------------ la mise en place
def _z(tour) -> np.ndarray:
    return rotation("z", math.radians(tour))


def _place(nom, position, base=0.0, echelle=(1, 1, 1)):
    """Une pièce posée : son nom, sa position, sa rotation (degrés autour de z, ou base 3 x 3), son échelle."""
    return _OST + nom, np.asarray(position, float), _z(base) if np.ndim(base) == 0 else np.asarray(base, float), tuple(echelle)


def cable_entre(a, b, grosseur=1.0):
    """Un SM_AEL_OST_Cable tendu de a à b."""
    from .quais_outils import base_vers
    a, b = np.asarray(a, float), np.asarray(b, float)
    return _place("Cable", a, base_vers(b - a), (grosseur, grosseur, float(np.linalg.norm(b - a))))


def nacelle_en_place(cote: int, descente=0.0, ouverte=0.0):
    """La nacelle d'un bord (+1 ou -1), ses deux battants et son câble. `descente` : mètres sous le quai ; `ouverte` : degrés des battants."""
    m = _z(0 if cote > 0 else 180)
    c = np.array([cote * NACELLE_X, NACELLE_Y, -descente])
    g, d_ = np.array([-N.A + 0.05, N.PORTE, 0]), np.array([-N.A + 0.05, -N.PORTE, 0])
    return [_place("Nacelle", c, m), _place("Nacelle_Battant", c + m @ g, m @ _z(ouverte)), _place("Nacelle_Battant", c + m @ d_, m @ _z(180 - ouverte)),
            cable_entre(c + (0, 0, N.CROCHET), (c[0], c[1], N.CLE[2] - 0.55))]


def _barrieres(levees=0.0):
    leve = rotation("y", -math.radians(levees))
    r = []
    for cote in (1, -1):
        m = _z(0 if cote > 0 else 180)
        for s in (1, -1):
            p = np.array([cote * LARGEUR / 2, NACELLE_Y, 0]) + m @ np.array([N.PALIER - 0.32, s * 3.66, 1.02])
            r.append(_place("Barriere", p, m @ _z(-90 * s) @ leve))
    return r


IMPLANTATION = [
    _place("Ponton_Racine", (0, 0, 0)), _place("Ponton_Travee", (0, 0, 0)), _place("Ponton_Tete", (0, 0, 0)),
    _place("Ponton_Garde_Bout", (7.36, -LONGUEUR + 0.14, 0)), _place("Ponton_Garde_Bout", (-7.36, -LONGUEUR + 0.14, 0), 180),
    _place("Cloche_Quai", (9.78, -92.7, 3.22)),
    _place("Portique_Nacelle", (LARGEUR / 2, NACELLE_Y, 0)), _place("Portique_Nacelle", (-LARGEUR / 2, NACELLE_Y, 0), 180),
]
ESCALE = [_place("Embarcadere", (0, 0, 0)), _place("Embarcadere_Planche", (0, -B.QUAI_P, 0)), _place("Reviens_Vite", (0, -B.QUAI_P - 8.0, 0))]


def main_tendue(angles, ouverture=0.0, depart=(0, -LONGUEUR, 0), tour=0.0, haubans=True, etire=1.0):
    """La passerelle : quatre segments, la paume, ses doigts, et les quatre haubans qui la tiennent aux mâts du bout. `angles` et `etire`
    viennent de `quais_passerelle.pose_denivele`, ou de `POSES`."""
    suite = M.chaine(angles, depart, tour, etire)
    r = [(n, p, b, (1, etire, 1)) for n, p, b in suite] + [(n, p, b, (1, 1, 1)) for n, p, b in M.doigts(*suite[-1][1:], ouverture, etire)]
    if haubans:
        m = _z(tour)
        for s in (-1, 1):
            haut = np.asarray(depart, float) + m @ np.array([s * 11.39, -0.44, 10.77])          # les prises Hauban de Ponton_Tete
            for k in (1, 3):
                _, p, b = suite[k]
                r.append(cable_entre(p + b @ np.array([s * 2.64, M.VERTEBRES[2] * etire, 0.5]), haut, 0.8))
    return r


def assembler(places, detail=0, garde=None) -> Forge:
    """Une seule forge de toutes les pièces d'une liste. Pour les images et les contrôles : le jeu, lui, pose des instances."""
    f, garde = Forge("Assemblage", detail, 1), {} if garde is None else garde
    for nom, p, b, e in places:
        if (nom, detail) not in garde:
            garde[nom, detail] = CATALOGUE[nom].construire(detail)
        with f.repere(p, 0, e, b):
            f.ajouter(garde[nom, detail])
    return f


if __name__ == "__main__":
    raise SystemExit(main(CATALOGUE))
