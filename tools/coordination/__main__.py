"""L'état de production : des fiches, et la preuve de ce qu'elles disent.

    python -m tools.coordination                dit ce qui ne tient pas, et échoue s'il y a quelque chose
    python -m tools.coordination --ecrire       refait les pages à partir des fiches
    python -m tools.coordination --releve       demande d'abord à GitHub où en sont main, les contrôles et les branches
    python -m tools.coordination --qui CHEMIN   dit à quelle mission appartient un fichier

Une page en retard sur sa fiche n'est pas une faute : c'est dit, sans échouer. Une PR ne touche donc qu'à sa fiche, et deux
PR ne se disputent jamais la même page.
"""
from __future__ import annotations

import argparse
import os
import sys

from . import fiches, pages, releve


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--ecrire", action="store_true")
    options.add_argument("--releve", action="store_true")
    options.add_argument("--qui", metavar="CHEMIN")
    choix = options.parse_args()
    toutes, problemes = fiches.missions()
    if choix.qui:
        m = fiches.qui(choix.qui, toutes)
        print(f"{m.mission}, responsable : « {m.responsable} »" if m else "Aucune mission ne tient ce fichier.")
        return 0
    if choix.releve:
        releve.ecris({m.branche for m in toutes if m.branche})
    constat = fiches.table("releve.json")
    jalon = fiches.table("jalon.json")
    problemes += fiches.controle(toutes, constat, jalon)
    textes = {} if problemes else pages.pages(toutes, constat, jalon, fiches.table("roles.json"))
    if choix.ecrire or choix.releve:
        pages.ecris(textes)
    problemes += [f"{chemin.name} contient quelque chose de privé ({nom}), et le dépôt est public"
                  for chemin in sorted(fiches.DOSSIER.rglob("*")) if chemin.is_file() for nom in fiches.prives(chemin.read_text(encoding="utf-8"))]
    for probleme in problemes:
        print("-", probleme)
    if problemes:
        return 1
    if en_retard := pages.en_retard(textes):
        texte = f"Pages en retard sur leurs fiches : {', '.join(en_retard)}. python -m tools.coordination --ecrire"
        print(f"::notice title=État de production::{texte}" if os.environ.get("GITHUB_ACTIONS") == "true" else f"~ {texte}")
    print(f"État de production en ordre : {fiches.compte(len(toutes), 'mission')}, relevé du {fiches.jour(constat['date'])}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
