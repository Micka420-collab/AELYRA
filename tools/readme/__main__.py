"""Vérifie la page d'accueil, ou remet à jour ce qui peut l'être sans choix humain.

    python -m tools.readme              dit tout ce qui ne va pas, et échoue s'il y a quelque chose
    python -m tools.readme --corrige    met à jour les nombres, le lien vers le commentaire caché et les empreintes

Un jeu plus grand que sa page n'est pas une faute : c'est dit, sans échouer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

from . import faits
from .page import CONTROLES, DOSSIER, RACINE, Page


def corrige() -> None:
    page = Page.lire()
    texte = faits.corrige(page, faits.Donnees())
    if cache := page.secret():
        texte = re.sub(r"(README\.md\?plain=1#)L\d+-L\d+", rf"\g<1>L{cache[0]}-L{cache[1]}", texte)
    (RACINE / "README.md").write_text(texte, encoding="utf-8", newline="\n")
    for nom, fiche in page.provenance["fichiers"].items():
        chemin = RACINE / DOSSIER / nom
        if chemin.exists():
            donnees = chemin.read_bytes()
            fiche.update(octets=len(donnees), sha256=hashlib.sha256(donnees).hexdigest())
    (RACINE / DOSSIER / "provenance.json").write_text(
        json.dumps(page.provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def annonce(ligne: int, texte: str) -> str:
    """Une remarque : sur GitHub, elle s'affiche dans la PR, à côté de la ligne, sans croix rouge."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return f"~ ligne {ligne} : {texte}"
    for signe, code in (("%", "%25"), ("\r", "%0D"), ("\n", "%0A")):
        texte = texte.replace(signe, code)
    return f"::notice file=README.md,line={ligne},title=Le jeu a grandi::{texte}. python -m tools.readme --corrige"


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--corrige", action="store_true")
    if options.parse_args().corrige:
        corrige()
    page, donnees = Page.lire(), faits.Donnees()
    problemes = [p for controle in CONTROLES for p in controle(page)] + faits.controles(page, donnees)
    for probleme in problemes:
        print("-", probleme)
    for ligne, texte in faits.retards(page, donnees):
        print(annonce(ligne, texte))
    if not problemes:
        print(f"Page d'accueil en ordre : {page.poids(False) / 1e6:.1f} Mo sur ordinateur, {page.poids(True) / 1e6:.1f} Mo sur téléphone.")
    return bool(problemes)


if __name__ == "__main__":
    sys.exit(main())
