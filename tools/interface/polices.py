"""Ajoute aux polices l'espace fine insécable (U+202F) que le français demande et qu'Alegreya n'a pas.

    python -m tools.interface.polices DOSSIER_DES_POLICES      écrit design/interface/polices ; demande fontTools

Sans elle, Unreal dessinerait un carré dans « 12 500 or » ou « 20 % ». Le caractère reprend le dessin vide de l'espace fine
(U+2009), déjà dans la police : aucune lettre ne change. La licence SIL OFL 1.1 permet cette modification, et Alegreya ne
réserve pas son nom.
"""
from pathlib import Path
import shutil
import sys

OUT = Path(__file__).resolve().parents[2] / "design" / "interface" / "polices"
FACES = ("Medium", "Bold", "Italic", "BoldItalic")
THIN, NARROW = 0x2009, 0x202F


def main(folder):
    from fontTools.ttLib import TTFont
    OUT.mkdir(parents=True, exist_ok=True)
    for face in FACES:
        font = TTFont(folder / f"Alegreya-{face}.ttf", recalcTimestamp=False)
        for table in font["cmap"].tables:
            if table.isUnicode() and THIN in table.cmap:
                table.cmap[NARROW] = table.cmap[THIN]
        font.save(OUT / f"Alegreya-{face}.ttf")
    shutil.copyfile(folder / "OFL-Alegreya.txt", OUT / "OFL-Alegreya.txt")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]))
