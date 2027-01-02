"""Les monuments d'Ostrelle : la Tour de l'Heure, la Salle des Copies, la porte du Greffe, la terrasse haute, l'arche-sœur.

Une seule idée les tient : **tout s'enroule autour d'un os**. L'épine du Titan sort du pavé, la ville s'y accroche et monte en
tournant ; la queue enroulée revient partout, au sommet de la tour comme au pied du grand escalier.

    python -m tools.titans.ville.monuments            # contrôle tout
    python -m tools.titans.ville.monuments Tour       # une pièce

Repère de chaque objet : origine au sol, façade vers -Y. Quatre niveaux de détail écrits à la main : `d` vaut 0 de près, 3 au
bout du monde. Les pièces sont dans `monuments_tour.py` et ses voisins ; ici, le catalogue.
"""
from __future__ import annotations

from ..commun.actif import Actif, main
from .monuments_arche import arche_soeur
from .monuments_escalier import grand_escalier, rampe
from .monuments_porte import porte_greffe
from .monuments_salle import salle_copies
from .monuments_terrasse import angle, mur
from .monuments_tour import aiguille, tour_heure

CATALOGUE = {
    "SM_AEL_OST_Tour_Heure": Actif(tour_heure, budget=90000, note="Prises Aiguilles_1 à _4 : -Y, +Y, +X, -X ; y poser les aiguilles tournées de 0, 180, 90 et -90° autour de Z. Balancier, Cloche et Anneaux sont dans le maillage ; tour_heure(d, mobiles=False) les ôte."),
    "SM_AEL_OST_Tour_Aiguille_Heures": Actif(lambda d: aiguille(d), budget=1200, collision="aucune", note="Pivot au centre du cadran, pointe vers +Z, face vers -Y."),
    "SM_AEL_OST_Tour_Aiguille_Minutes": Actif(lambda d: aiguille(d, True), budget=1200, collision="aucune", note="Pivot au centre du cadran, pointe vers +Z, face vers -Y. Passe devant la petite aiguille."),
    "SM_AEL_OST_Salle_Copies": Actif(salle_copies, budget=70000),
    "SM_AEL_OST_Porte_Greffe": Actif(porte_greffe, budget=45000, note="Prises Trou_1 à _8, de gauche à droite : Oréa, Halmyre (rebouché), Ostrelle, Tessane, Cindre, Vesperine, Iléane, Aumelin. Feu_1 et _2 dans les braseros."),
    "SM_AEL_OST_Mur_Terrasse_A": Actif(lambda d: mur(d, "A"), budget=9000, note="Les arcades. Parement en y = 0, terre derrière ; de x = -4 à x = +4, contrefort à gauche."),
    "SM_AEL_OST_Mur_Terrasse_B": Actif(lambda d: mur(d, "B"), budget=9000, note="La fontaine sèche. Mêmes raccords que A et C."),
    "SM_AEL_OST_Mur_Terrasse_C": Actif(lambda d: mur(d, "C"), budget=9000, note="La plaque agrafée, les hublots, la porte basse, le lierre. Mêmes raccords que A et B."),
    "SM_AEL_OST_Mur_Terrasse_Angle": Actif(angle, budget=9000, note="Origine au centre du pilier. En bout de mur : centre 0,75 m au-delà du bout et 0,55 m derrière le parement (y = +0,55), il ferme la tranche. À un angle : 0,55 m derrière les deux parements."),
    "SM_AEL_OST_Grand_Escalier": Actif(grand_escalier, budget=40000, note="Première marche en y = 0, terrasse en y = 28, z = 12. Collision : une rampe lisse et deux murs."),
    "SM_AEL_OST_Rampe": Actif(rampe, budget=12000, note="Pied en y = 0, terrasse en y = 32, z = 12."),
    "SM_AEL_OST_Arche_Soeur": Actif(arche_soeur, budget=15000, note="Prise Voile au centre de l'ouverture : le voile va du seuil (z = 0,1) à l'intrados, de x = -1,6 à x = 3,3, dans le plan y = 0."),
}

if __name__ == "__main__":
    raise SystemExit(main(CATALOGUE))
