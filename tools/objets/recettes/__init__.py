"""Une fonction par objet, enregistrée sous l'identifiant des données du jeu."""
from __future__ import annotations

RECETTES: dict[str, dict] = {}


def recette(id, taille, **vue):
    """Enregistre une recette. `taille` : plus grande dimension réelle en centimètres. `vue` : azimut et hauteur de caméra."""
    def f(fn):
        if id in RECETTES:
            raise ValueError(f"{id} est décrit deux fois")
        RECETTES[id] = dict(id=id, taille=float(taille), vue=vue, fn=fn)
        return fn
    return f


def fabrique(id, niveau="sculpture", souple=1.0):
    """Construit l'objet au niveau demandé. Toutes les pièces gardent leur nom d'un niveau à l'autre."""
    from ..atelier import formes as F
    from ..atelier.scene import Objet
    r = RECETTES[id]
    with F.niveau(niveau, r["taille"], souple):
        o = Objet(id, vue=dict(r["vue"]))
        r["fn"](o)
    return o
