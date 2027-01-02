"""Remplit le mode d'emploi d'Ostrelle lointaine avec les vrais chiffres des manifestes, à côté des fichiers livrés.

    python -m tools.titans.unreal.lisez_moi DOSSIER

Refuse d'écrire s'il manque un fichier annoncé, si une empreinte diffère ou si un repère n'a pas sa valeur."""
from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import sys

from ..corps.lointain import empreinte

ICI = Path(__file__).resolve().parent
MODELE = ICI / "LISEZ-MOI-ostrelle-lointaine.md"


def remplir(dossier: Path) -> str:
    manifestes = [json.loads((dossier / n).read_text(encoding="utf-8")) for n in ("corps.json", "corps_pas.json", "ville.json")]
    fichiers = [f for m in manifestes for f in m["fichiers"]]
    for f in fichiers:
        if empreinte(dossier / f["fichier"]) != f["sha256"]:             # le dossier partagé ajoute un bloc aux PNG : l'empreinte l'ignore, pas la taille
            raise SystemExit(f"{f['fichier']} : ce n'est pas le fichier annoncé")
    mots = {re.sub(r"^SM_AEL_OST_Loin_|\.fbx$", "", f["fichier"]): f"{f['triangles']:,}".replace(",", " ") for f in fichiers if f["fichier"].endswith(".fbx")}
    ville = manifestes[2]
    hauts = [f["max_cm"][2] / 100 for f in ville["fichiers"] if "max_cm" in f]
    mots |= {"SOMMET": f"{max(hauts):.0f}", "CADRANS": str(len(ville["reperes"]["cadran"]))}
    return re.sub(r"@(\w+)@", lambda m: mots[m[1]], MODELE.read_text(encoding="utf-8"))


def main():
    dossier = Path(sys.argv[1])
    (dossier / "LISEZ-MOI.md").write_text(remplir(dossier), encoding="utf-8")
    for n in ("aiguilles.hlsl", "importe_lointain.py"):
        shutil.copyfile(ICI / n, dossier / n)
    print(dossier / "LISEZ-MOI.md")


if __name__ == "__main__":
    main()
