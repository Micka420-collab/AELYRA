"""Écrit les données d'essai des écrans : le catalogue, puis un fichier par écran.

    python -m tools.interface.donnees DOSSIER [--voie Yin|Kwang|Voyageur] [--images DOSSIER_DES_IMAGES]

Elles servent au test natif et à la page d'essai. Sans `--images`, chaque carte est un repère carré de 100 m : les cartes
et leurs repères sont donc testés sans les images, qui ne sont pas dans le dépôt.

Chaque écran a son module dans tools/interface/essais, qui définit `ECRAN` et `build(lieux, voie)`.
"""
import argparse
import importlib
import json
from pathlib import Path

from tools.interface import catalogue, partie
from tools.story.data import table

SCREENS = tuple(sorted(p.stem for p in (Path(__file__).parent / "essais").glob("[a-z]*.py")))
SQUARE = {"m": [.01, 0, .5, 0, -.01, .5], "meters": 100.0}


class Places:
    """Cartes et lieux nommés. Le jeu donnera les vraies positions ; ici un but tombe sur un lieu de sa zone, toujours le même."""

    def __init__(self, images=None):
        self.maps, self.known = {}, {}
        if images is None:
            for k, zone in enumerate(sorted(table("zones"))):
                self.maps[zone] = {"image": f"Cartes/{zone}", **SQUARE}
                self.known[zone] = [{"x": -30.0 + 12 * (i % 5), "y": 20.0 - 9 * (i % 6)} for i in range(k % 7 + 3)]
            return
        folder = Path(images) / "textures"
        for path in (folder / "cartes.json", folder / "T_UI_Carte_orea_quay.json"):
            if path.exists():
                self.read(json.loads(path.read_text("utf-8")))

    def read(self, sheet):
        for zone, c in (sheet["cartes"] if "cartes" in sheet else {"orea_quay": sheet}).items():
            self.maps[zone], self.known[zone] = c["maps"], c["lieux"]

    def find(self, zone, who):
        known = self.known.get(zone) or []
        if not known:
            return None
        p = next((p for p in known if who and who in p.get("pour", ())), None) or known[sum(map(ord, who or zone)) % len(known)]
        return [p["x"], p["y"]]


def build(places, voie="Yin"):
    """Nom de fichier → contenu."""
    out = {"catalogue": catalogue.build(places.maps), "Commun": partie.purse(partie.shared())}
    for stem in SCREENS:
        module = importlib.import_module(f"tools.interface.essais.{stem}")
        out[module.ECRAN] = module.build(places, voie)
    return out


def write(folder, files):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, value in files.items():
        (folder / f"{name}.json").write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), "utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("dossier")
    p.add_argument("--voie", default="Yin", choices=("Yin", "Kwang", "Voyageur"))
    p.add_argument("--images")
    o = p.parse_args()
    files = build(Places(o.images), o.voie)
    write(o.dossier, files)
    print(f"{o.dossier} : " + ", ".join(files))


if __name__ == "__main__":
    main()
