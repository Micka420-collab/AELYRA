"""Images des objets : python -m tools.objets.images icones --ids heal_draught,rib_bread --sortie dossier

Chaque objet est construit, éclairé puis rendu avec Cycles. Les rendus bruts restent à côté pour refaire l'icône sans recalculer.
"""
from __future__ import annotations

import argparse
import importlib
import pkgutil
import time
from pathlib import Path

import numpy as np


def charge():
    """Importe toutes les recettes et renvoie leur table."""
    from . import recettes as R
    for m in pkgutil.iter_modules(R.__path__):
        importlib.import_module(f"{R.__name__}.{m.name}")
    return R.RECETTES


def rend(id, sortie, taille=560, echantillons=64, az=None, el=None, zoom=1.0, vise=None, fils=0, niveau="sculpture", exposition=None, part=0.93, trapu=True, lueurs=None):
    """Rend un objet seul sur fond transparent. `trapu` raccourcit les manches et les lames, comme sur une icône. Renvoie un résumé."""
    from .atelier import formes as F
    from .atelier import scene as S
    from .recettes import RECETTES, fabrique
    t = time.time()
    S.neuf()
    with F.trapu(RECETTES[id]["vue"].get("trapu", 1.0) if trapu else 1.0):
        o = fabrique(id, niveau)
    S.mesure(o)
    v = o.vue
    R = S.orientation(v)
    S.pose(o, R=R)
    az, el = v.get("az", 24) if az is None else az, v.get("el", 14) if el is None else el
    c, r = S.cadre(o, az, el, part=part, R=R)
    a, b = o.bornes()
    S.monde()
    S.eclaire(c, r, az, v.get("force", 1.0))
    S.carte(c, r, az, el, v.get("carte", 0.42))
    S.camera(c, r / zoom, az, el, vise=vise)
    S.regle_cycles(echantillons, (taille, taille), fils=fils)
    S.tire(sortie, v.get("expo", 0.0) if exposition is None else exposition, lueurs=lueurs)
    return dict(id=id, triangles=o.triangles, dimensions=[round(float(x), 1) for x in b - a], secondes=round(time.time() - t, 1))


def _donnees():
    """Nom, catégorie et rareté de chaque objet : les données du jeu, puis les objets décidés dont les règles arrivent."""
    import json
    racine = Path(__file__).resolve().parents[2]
    lit = lambda f: {x["id"]: x for x in json.loads((racine / f).read_text("utf-8"))["records"]}
    return {**lit("design/objets/attente.json"), **lit("design/data/items.json")}


def modele(id, dossier, cote=None, fils=0, echantillons=6, donnees=None):
    """Sculpture, modèle du jeu, cuisson et fichiers pour Unreal. Renvoie la fiche de l'objet.

    Le modèle du jeu est le plus fin qui tient dans son budget. S'il ne ressemble plus à la sculpture, rien n'est écrit."""
    from .atelier import controle as K
    from .atelier import cuisson as C
    from .atelier import export as X
    from .atelier import scene as S
    from .recettes import RECETTES, fabrique
    x = (donnees or _donnees()).get(id, {})
    genre = x.get("category", "")
    cote = cote or K.cote(genre, x.get("rarity", "common"))
    haut = fabrique(id, "sculpture")
    S.mesure(haut)
    bas, souple = K.au_budget(id, RECETTES[id]["vue"].get("budget") or K.BUDGETS.get(genre))
    faux = K.pieces_infideles(haut, bas, K.TOLERANCE)
    if faux:
        raise RuntimeError(f"{id} : le modèle du jeu s'écarte de la sculpture : {faux}")
    b, tex, infos = C.cuit(haut, bas, cote, echantillons=echantillons, fils=fils, famille=RECETTES[id]["fn"].__module__.rsplit(".", 1)[-1] if genre == "weapon" else "")
    if infos["rates"] > K.RATES:
        raise RuntimeError(f"{id} : {infos['rates']:.0%} des texels ne trouvent pas la sculpture")
    infos["souplesse"] = souple
    f = X.ecrit(id, x, b, tex, bas, infos, dossier)
    return dict(id=id, triangles=f["triangles"], cote=cote, pixels_par_cm=f["pixels_par_cm"], souplesse=souple, **infos["secondes"], rates=infos["rates"], maillages=[m["nom"] for m in f["maillages"]])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("quoi", choices=["icones", "modeles", "liste"])
    p.add_argument("--ids", default="")
    p.add_argument("--sortie", default="icones")
    p.add_argument("--taille", type=int, default=560)
    p.add_argument("--echantillons", type=int, default=64)
    p.add_argument("--cote", type=int, default=0, help="côté des textures cuites, en pixels ; 0 : selon la catégorie et la rareté")
    p.add_argument("--fils", type=int, default=0)
    p.add_argument("--part", default="0/1", help="k/n : ne traite qu'un objet sur n, pour lancer plusieurs fenêtres")
    p.add_argument("--manquants", action="store_true", help="passe les icônes déjà présentes")
    a = p.parse_args(argv)
    t = charge()
    ids = [i for i in a.ids.split(",") if i] or sorted(t)
    if a.quoi == "liste":
        print("\n".join(ids))
        return 0
    inconnus = [i for i in ids if i not in t]
    if inconnus:
        p.error("Sans recette : " + ", ".join(inconnus))
    k, n = map(int, a.part.split("/"))
    d = Path(a.sortie)
    if a.quoi == "modeles":
        refus = []
        for i in ids[k::n]:
            if a.manquants and (d / i / f"{i}.json").exists():
                continue
            try:
                print(modele(i, d, a.cote or None, a.fils), flush=True)
            except (RuntimeError, ValueError) as e:       # un objet refusé n'arrête pas les suivants
                refus.append(f"{i} : {str(e).removeprefix(f'{i} : ')}")
                print("REFUSÉ", refus[-1], flush=True)
        if refus:
            print(f"{len(refus)} modèle(s) refusé(s), rien n'est écrit pour eux :", *refus, sep="\n", flush=True)
        return 1 if refus else 0
    (d / "bruts").mkdir(parents=True, exist_ok=True)
    from .atelier import icone as I
    for i in ids[k::n]:
        if a.manquants and (d / f"{i}.png").exists():
            continue
        brut, feu = d / "bruts" / f"{i}.png", d / "bruts" / f"{i}.npy"
        r = rend(i, brut, a.taille, a.echantillons, fils=a.fils, lueurs=feu)
        I.ecrit(d / f"{i}.png", I.icone(I.lit(brut), lueur=np.load(feu)))
        print(r, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
