"""Images des objets : python -m tools.objets.images icones --ids heal_draught,rib_bread --sortie dossier

Chaque objet est construit, éclairé puis rendu avec Cycles. Les rendus bruts restent à côté pour refaire l'icône sans recalculer.
"""
from __future__ import annotations

import argparse
import importlib
import pkgutil
import time
from pathlib import Path


def charge():
    """Importe toutes les recettes et renvoie leur table."""
    from . import recettes as R
    for m in pkgutil.iter_modules(R.__path__):
        importlib.import_module(f"{R.__name__}.{m.name}")
    return R.RECETTES


def rend(id, sortie, taille=560, echantillons=64, az=None, el=None, zoom=1.0, vise=None, fils=0, niveau="sculpture", exposition=None, part=0.93, trapu=True):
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
    S.tire(sortie, v.get("expo", 0.0) if exposition is None else exposition)
    return dict(id=id, triangles=o.triangles, dimensions=[round(float(x), 1) for x in b - a], secondes=round(time.time() - t, 1))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("quoi", choices=["icones", "liste"])
    p.add_argument("--ids", default="")
    p.add_argument("--sortie", default="icones")
    p.add_argument("--taille", type=int, default=560)
    p.add_argument("--echantillons", type=int, default=64)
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
    (d / "bruts").mkdir(parents=True, exist_ok=True)
    from .atelier import icone as I
    for i in ids[k::n]:
        if a.manquants and (d / f"{i}.png").exists():
            continue
        brut = d / "bruts" / f"{i}.png"
        r = rend(i, brut, a.taille, a.echantillons, fils=a.fils)
        I.ecrit(d / f"{i}.png", I.icone(I.lit(brut)))
        print(r, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
