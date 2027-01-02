"""Refait les textures : `python -m tools.titans.textures [matieres...] [--cote 1024] [--planches]`."""
from __future__ import annotations

import importlib
import sys
import time

FAMILLES = ("pierre", "toits", "bois", "metaux", "souples", "lumiere", "sols", "titans", "enseignes")


def main(args):
    voulus = [a for a in args if not a.startswith("--")]
    n = int(args[args.index("--cote") + 1]) if "--cote" in args else None
    voulus = [v for v in voulus if not v.isdigit()]
    debut, faits = time.time(), []
    for famille in FAMILLES:
        try:
            serie = importlib.import_module(f"{__package__}.{famille}").SERIE
        except ModuleNotFoundError as e:
            if not str(e.name).endswith(famille):
                raise
            continue
        for nom, fait in serie.items():
            if voulus and nom not in voulus and famille not in voulus:
                continue
            fait(n) if n else fait()
            faits.append(nom)
            if "--planches" in args:
                from .planches import planche
                print("   ", planche(nom), flush=True)
    print(f"{len(faits)} matières en {time.time() - debut:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
