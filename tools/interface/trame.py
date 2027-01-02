"""La Trame à l'écran : où pend chaque point, et par où passe chaque cordon.

La fiche de l'écran (`ecrans/competences.py`) et les images des cordons (`art/metier.py`) lisent ces mêmes nombres, en points
d'écran : un cordon tombe donc toujours au milieu de ses deux points. Les cinq arbres de design/data/talents.json ont la même
forme, et l'ordre de leurs points est celui des places : `tests/interface/test_competences.py` le vérifie.
"""
CENTRES = (310, 586, 862)                                    # milieu de chaque branche
ECART = 60                                                   # un point à gauche du milieu, l'autre à droite
ETAGES = (302, 371, 440, 509, 622, 704)
LIENS = ((0, 1, 448, 560), (1, 2, 724, 560), (0, 2, 586, 560))   # coutures : leurs deux branches, et leur place
SOIES = ("Or", "Corail", "Azur")
POUTRE = (100, 66, 912, 190)                                 # l'arme couchée ; ses trois brins finissent sur les étiquettes
ETIQUETTE = (224, 32)                                        # haut et hauteur des noms de branche
PAR_BRANCHE = 10
POINTS = PAR_BRANCHE * 3 + 3
MARGE = 12                                                   # autour d'un cordon, dans son image


def place(rang):
    """Milieu du point de ce rang."""
    if rang >= PAR_BRANCHE * 3:
        return LIENS[rang - PAR_BRANCHE * 3][2:]
    branche, i = divmod(rang, PAR_BRANCHE)
    if i >= 8:
        return CENTRES[branche], ETAGES[i - 4]
    return CENTRES[branche] + (ECART if i % 2 else -ECART), ETAGES[i // 2]


def _chute(x0, y0, x1, y1, k=.62):
    """Un cordon qui pend : il part et arrive d'aplomb."""
    return (x0, y0), (x0, y0 + k * (y1 - y0)), (x1, y1 - k * (y1 - y0)), (x1, y1)


def _miroir(trace):
    return tuple((-x, y) for x, y in trace)


_DEPART = ETIQUETTE[0] + ETIQUETTE[1] - 4
_PAS = ETAGES[1] - ETAGES[0]
# Tracés en quatre points (une courbe de Bézier), depuis le milieu de la branche à la hauteur du point d'en haut ; ceux des coutures, depuis la couture.
FORMES = {
    "Entree_g": _chute(-16, 0, -ECART, ETAGES[0] - _DEPART),
    "Croix_g": _chute(-ECART, 0, ECART, _PAS),
    "Ferme_g": _chute(-ECART, 0, -5, ETAGES[4] - ETAGES[3]),
    "Couture_g": _chute(CENTRES[0] + ECART - LIENS[0][2], ETAGES[3] - LIENS[0][3], -7, 0),
    "Long_g": ((CENTRES[0] - LIENS[2][2], ETAGES[4] - LIENS[2][3]), (-186, 96), (-72, 74), (-10, 12)),
}
FORMES.update({k[:-1] + "d": _miroir(v) for k, v in list(FORMES.items())})
FORMES["Poids"] = ((0, 0), (0, 30), (0, 56), (0, ETAGES[5] - ETAGES[4]))


def courbe(forme, n=48):
    """Le tracé d'un cordon, point par point."""
    a, b, c, d = FORMES[forme]
    return [tuple((1 - t) ** 3 * p + 3 * (1 - t) ** 2 * t * q + 3 * (1 - t) * t * t * r + t ** 3 * s for p, q, r, s in zip(a, b, c, d)) for t in (i / n for i in range(n + 1))]


def cadre(forme):
    """Coin et taille de l'image d'un cordon, depuis la même origine que son tracé."""
    x, y = zip(*courbe(forme))
    x0, y0 = int(min(x) // 1) - MARGE, int(min(y) // 1) - MARGE
    return x0, y0, int(max(x) // 1) + 1 + MARGE - x0, int(max(y) // 1) + 1 + MARGE - y0


def cordons(rang):
    """Cordons qui mènent à un point : (forme, origine x, origine y, branche qui lui donne sa couleur)."""
    if rang >= PAR_BRANCHE * 3:
        gauche, droite, x, y = LIENS[rang - PAR_BRANCHE * 3]
        forme = "Couture" if droite - gauche == 1 else "Long"
        return [(forme + "_g", x, y, gauche), (forme + "_d", x, y, droite)]
    branche, i = divmod(rang, PAR_BRANCHE)
    x = CENTRES[branche]
    if i < 2:
        return [("Entree_" + "gd"[i], x, _DEPART, branche)]
    if i < 8:                                                # le point de gauche est tenu par celui de droite, et l'inverse : les cordons se croisent
        return [("Croix_" + "dg"[i % 2], x, ETAGES[i // 2 - 1], branche)]
    return [("Ferme_g", x, ETAGES[3], branche), ("Ferme_d", x, ETAGES[3], branche)] if i == 8 else [("Poids", x, ETAGES[4], branche)]


def images(arbres):
    """Images dont l'écran compose le nom : la forme d'un point et son état, le signe d'une compétence, l'arme d'une école."""
    etats = ("Clos", "Ouvert")
    out = {f"UI/Medaillon_{forme}_{e}" for forme in ("Rond", "Losange", "Sceau") for e in (*etats, *SOIES)}
    out |= {f"UI/Medaillon_Noeud_{e}" for e in (*etats, *(SOIES[a] + SOIES[b] for a, b, *_ in LIENS))} | {f"UI/Perle_{e}" for e in ("Vide", *SOIES)}
    for classe, arbre in arbres.items():
        out |= {f"UI/Metier_{classe}"} | {f"UI/Signe_{n['sign']}{e}" for n in arbre["nodes"] for e in ("", "_Creux")}
    return out
