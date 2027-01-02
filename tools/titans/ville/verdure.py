"""Ce qui pousse sur Ostrelle : les érables des rues, les jardins, la forêt suspendue des flancs.

Un arbre se construit en trois temps. Le bois d'abord : des points d'appel remplissent des nuages (les étages du houppier),
les branches vont vers eux et se partagent la place ; les rayons suivent la loi des sections, r^g = somme des r^g des filles.
Le feuillage ensuite : des cartes de l'atlas, bombées, accrochées aux brindilles, avec des normales qui visent hors du
houppier, pour une lumière douce et volumique. Les niveaux enfin : les mêmes bouquets, moins nombreux et plus larges, choisis
de proche en proche pour que la silhouette ne bouge pas.

    python -m tools.titans.ville.verdure            # contrôle tout
    semer(champ, plan)                              # garnit la ville et les flancs

Vent. Trois mouvements, que le matériau lit sans rien ajouter au maillage :
  tronc    : tout l'arbre penche ; amplitude = (hauteur / hauteur de l'arbre)², autour de l'origine de l'objet ;
  branche  : le rameau se balance ; amplitude = quatrième canal du sommet des cartes (0 près du bois, 1 au bord) ;
  feuille  : le limbe frémit ; amplitude = quatrième canal, fréquence haute, phase tirée de la position.
Sur la matière `feuillage`, qui ne porte pas de mousse, le quatrième canal du sommet est donc ce poids du vent.

Tranche. Une carte vue exactement de profil n'est plus qu'un trait : que le matériau l'estompe quand la normale de la face
(pas celle du sommet, qui est celle du houppier) devient perpendiculaire au regard, sous 0,15 environ.

Assemblage. Le lierre est posé contre les vrais murs : il faut placer chaque maison comme `verdure_semis.assise` le dit, à
l'échelle de `maisons.choisir`, la façade sur la rue et l'écart côté jardin.
"""
from __future__ import annotations

from ..commun.actif import main
from .verdure_arbres import CATALOGUE as ARBRES
from .verdure_jardin import CATALOGUE as JARDINS
from .verdure_semis import semer

__all__ = ["CATALOGUE", "semer"]

CATALOGUE = {**ARBRES, **JARDINS}


if __name__ == "__main__":
    raise SystemExit(main(CATALOGUE))
