"""Écrit les données d'essai des écrans : le catalogue, puis un fichier par écran.

    python -m tools.interface.donnees DOSSIER [--voie Yin|Kwang|Voyageur] [--images DOSSIER_DES_IMAGES]

Elles servent au test natif et à la page d'essai. Sans `--images`, chaque carte est un repère carré : 100 m de côté, ou la vraie
place du lieu quand design/data/world la donne. Les cartes et leurs repères sont donc testés sans les images, qui ne sont pas dans le dépôt.

Chaque écran a son module dans tools/interface/essais, qui définit `ECRAN` et `build(lieux, voie)`.
"""
import argparse
import importlib
import json
from pathlib import Path

from tools.interface import catalogue, images as images_module, partie
from tools.story.data import DATA, table

SCREENS = tuple(sorted(p.stem for p in (Path(__file__).parent / "essais").glob("[a-z]*.py")))
SQUARE = {"m": [.01, 0, .5, 0, -.01, .5], "meters": 100.0}
WORLD, ROUTE = "monde", "titan_furrow"          # la carte d'Oréa entière, et celle de la Ronde


def window(x, y, side):
    """Carte carrée de `side` mètres autour d'un point, y vers le sud."""
    return {"m": [1 / side, 0, .5 - x / side, 0, 1 / side, .5 - y / side], "meters": float(side)}


class Places:
    """Cartes et lieux nommés. Le jeu donnera les vraies positions ; ici un but tombe sur un lieu de sa zone, toujours le même.

    `maps` : relevés des cartes, pour le catalogue. `known` : lieux de chaque zone, dans le repère de sa carte. `plans` : ce que
    l'on sait du repère lui-même (nom, nord, échelle) et, pour la carte d'Oréa, le tour de chaque zone.
    """

    def __init__(self, images=None):
        self.maps, self.known, self.plans = {}, {}, {}
        if images is None:
            self.squares()
            return
        for zone, c in images_module.maps(Path(images) / "textures").items():
            self.maps[zone], self.known[zone], self.plans[zone] = c["maps"], c["lieux"], c["plan"]

    def squares(self):
        orea, ronde = (json.loads((DATA / "world" / f"{n}.json").read_text("utf-8")) for n in ("orea", "ronde"))
        frames = {WORLD: ("monde", window(0, 0, orea["size_m"])), ROUTE: ("ronde", window(0, 0, ronde["map"]["size_m"]))}
        for z in orea["zones"]:
            points = [a[:2] for a in z["anchors"]] + [(p["x"], p["y"]) for p in orea["places"] if p["zone"] == z["id"]] + [g["near"] for g in orea["gates"] if g["zone"] == z["id"]]
            xs, ys = zip(*points)
            side = max(max(xs) - min(xs), max(ys) - min(ys)) + z["reach_m"]
            frames[z["id"]] = ("monde", window((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, side))
        for k, zone in enumerate([*sorted(table("zones")), WORLD]):
            name, square = frames.get(zone, ("local", SQUARE))
            m = square["m"]
            self.maps[zone] = {"image": f"Cartes/{zone}", **square}
            self.plans[zone] = {"repere": name, "nord": 0.0, "echelle": True, "releve": zone in frames}
            spots = [(.2 + .12 * (i % 5), .3 + .09 * (i % 6)) for i in range(k % 7 + 3)]
            self.known[zone] = [{"x": round((u - m[2]) / m[0], 3), "y": round((v - m[5]) / m[4], 3)} for u, v in spots]

    def find(self, zone, who):
        known = [p for p in self.known.get(zone) or [] if p.get("zone", zone) == zone]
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
