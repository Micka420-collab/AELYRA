"""Les cinq points des trempes, en courbes : ceux que la matière coud sur les armes, prêts à poser en volume.

`tools/objets/atelier/couture.py` donne la distance au fil, pour la carte graphique. Ici, c'est le fil lui-même : même forme, mêmes
mesures en centimètres, même couleur. Qui regarde sa lame reconnaît la carte de l'Atelier, et l'inverse. Un essai compare les deux
dessins, point par point : tests/interface/test_coutures.py.
"""
import math

PAS = 3.0                       # longueur d'un point, en centimètres
LACET = .98                     # écart des deux fils de la broderie
RUBAN = 12.0                    # longueur d'une teinte de nacre

# Palier : le fil du jeu de données, son point, sa couleur de lumière et, pour la nacre, la seconde.
PALIERS = (("marine", "point devant", (.02, .20, .95), None), ("noon_gold", "point arrière", (1., .42, .015), None), ("pale_hemp", "point de croix", (.95, .86, .62), None),
           ("ember", "point de chevron", (1., .07, .003), None), ("twin_pearl", "broderie perlée", (.04, .80, .85), (.95, .12, .62)))
FILS = tuple(p[0] for p in PALIERS)


def ecran(couleur):
    """Une lumière, telle qu'un écran la montre : de 0 à 255."""
    return tuple(round(255 * (12.92 * c if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055)) for c in couleur)


def point(palier):
    """Un point, centré en zéro : ses brins, du dessous vers le dessus, (courbe, demi-épaisseur), puis ses perles, (x, y, rayon)."""
    if palier == 1:                                          # devant : il sort, il rentre
        return [([(-.70, 0), (.70, 0)], .23)], []
    if palier == 2:                                          # arrière : chacun revient toucher le précédent, comme un cordon
        return [([(-1.115, -.237), (1.115, .237)], .33)], []
    if palier == 3:                                          # de croix : le second passe toujours par-dessus
        return [([(-LACET, -LACET), (LACET, LACET)], .20), ([(-LACET, LACET), (LACET, -LACET)], .20)], []
    if palier == 4:                                          # de chevron : une ligne brisée, barrée à chaque sommet
        return [([(-PAS / 2, -.84), (0, .84)], .19), ([(0, .84), (PAS / 2, -.84)], .19), ([(-.40, .84), (.40, .84)], .19), ([(PAS / 2 - .40, -.84), (PAS / 2 + .40, -.84)], .19)], []
    return [([(x, s * LACET * math.sin(math.tau * x / PAS)) for x in (PAS * (k / 24 - .5) for k in range(25))], .15) for s in (1, -1)], [(-PAS / 4, 0, .36), (PAS / 4, 0, .36)]


def nacre(x):
    """Laquelle des deux teintes prend la nacre à cet endroit du fil : vrai pour la première. Une perle prend toujours l'autre."""
    return math.sin(math.pi * x / RUBAN) >= 0
