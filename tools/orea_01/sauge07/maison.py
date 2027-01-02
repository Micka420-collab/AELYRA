"""Oréa | Maison Sauge 07. Le plan de pose : quelles pièces, où, et dans quel état. Sans Blender.

`FIXES` : le bâti, posé à l'origine. `POSES` : [pièce, x, y, z, lacet en degrés, groupe]. Un groupe s'allume ou s'éteint d'un bloc :
« Mezzanine » est un achat du joueur, « Lierre » suit l'âge de la maison, « Exemple » montre une décoration possible."""
import importlib
from functools import lru_cache
from math import degrees

import corps
from corps import BAIE, BAIES, FACADE, PORTE

FIXES = {
    "corps": ["Murs", "Fondation", "Marches", "Colombages", "Charpente", "Rives", "Ardoises", "Cheminee"],
    "ouvrages": ["Fenetres", "Rosace", "Marquise", "Gouttieres", "Foyer", "Plancher", "Lambris"],
}
ETAGE = {"ouvrages": ["Mezzanine", "Escalier", "GardeCorps"]}
MODULES = ("corps", "ouvrages", "mobilier", "etoffes", "jardin", "souvenirs")


def _volets():
    out = []
    larg, bas, haut = BAIE
    for mur, c in BAIES:
        for s in (-1, 1):
            # Gonds sur le montant de la baie ; volet ouvert, à plat contre le mur, légèrement en biais.
            u = (c if mur is FACADE else -c) + s * (larg / 2 + .035)
            p = mur(u, bas + .01, .205)
            base = 0 if mur is FACADE else 180
            out.append(["Volet" if s > 0 else "VoletMiroir", *p.round(4).tolist(), base - s * 5, "Bati"])
    return out


POSES = [["Porte", -PORTE[0] / 2 + .01, -.05, 0, 0, "Bati"]] + _volets()

EN_PLUS = ["Fumee", "Ponton"]                        # pièces livrées mais posées par le jeu


@lru_cache(maxsize=None)
def toile(nom):
    for m in MODULES:
        try:
            module = importlib.import_module(m)
        except ModuleNotFoundError as e:
            if e.name != m:
                raise
            continue
        f = getattr(module, "PIECES", {}).get(nom) or (getattr(module, nom, None) if m in ("corps", "ouvrages") else None)
        if f:
            return f()
    raise KeyError("Pièce inconnue : " + nom)
