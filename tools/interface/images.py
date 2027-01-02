"""Ce que le jeu lit en plus des fiches : la liste des images et le catalogue des objets, des lieux et des personnages.

    python -m tools.interface.images --kit DOSSIER_DU_KIT --images DOSSIER_DES_IMAGES      écrit images.json et catalogue.json
    python -m tools.interface.images --verifier                                            les compare aux fiches, au C++ et aux données

images.json donne, pour chaque image, sa texture, sa taille en points, ses marges d'étirement et la part utile du fichier.
catalogue.json reprend design/data ; seules les cartes, peintes avec les images, y ajoutent leurs repères.

Les PNG ne sont pas dans le dépôt : ils vivent dans le dossier partagé, puis dans le projet Unreal. Le fichier écrit est lu
par UAelyraEcrans, par tools/interface/unreal/importer.py et par la page d'essai. Une image peut être livrée en plus haute
définition sans rien changer ici : sa taille à l'écran est en points de maquette.
"""
import argparse
import json
from pathlib import Path
import re

from tools.combat import temper
from tools.interface import catalogue, fiche, trame

ROOT = Path(__file__).resolve().parents[2]
SHEET = ROOT / "design" / "interface" / "images.json"
CATALOG = SHEET.with_name("catalogue.json")
NATIVE = ROOT / "native" / "interface"
TABLES = SHEET.with_name("tables")
KEY = re.compile(r'"((?:UI|Cartes|Icones|Animaux)/\w+)"')
# Marges d'étirement des cadres du kit, données par le fil Unreal : gauche, haut, droite, bas, en fraction de l'image.
KIT_SLICES = {"Cadre": [.25, .25, .25, .25], "Avis": [.42, 0, .42, 0], "Touche": [.4, .4, .4, .4]}
FILES = {"UI": "T_UI_{}.png", "Cartes": "T_UI_Carte_{}.png", "Icones": "{}.png", "Animaux": "{}.png"}
PLACE = ("id", "nom", "type", "zone", "vers", "objet")                    # ce qu'une carte dit d'un lieu, en plus de sa place
ASSETS = {"UI": "T_UI_{}", "Cartes": "T_UI_Carte_{}", "Icones": "T_UI_Icone_{}", "Animaux": "T_UI_Animal_{}"}


def wanted(sheets=None, catalog=None, files=None):
    """Toutes les images qu'une fiche, une table, le C++ ou une donnée peut demander."""
    sheets = sheets or [fiche.load(s) for s in fiche.SCREENS]
    catalog = catalog or catalogue.build({})
    keys = {f"Icones/{temper.split(i['id'])[0]}" for i in catalog["items"]} | {"Icones/or"}      # une pièce trempée garde l'image de la pièce
    keys |= {f"Animaux/{r['id']}" for r in json.loads((ROOT / "design" / "data" / "mounts.json").read_text("utf-8"))["records"]}
    keys |= trame.images(catalog["talents"]["trees"])
    for sheet in sheets:
        for w, _ in fiche.walk(sheet["root"]):
            keys |= {w.get("image")} | {s.get("image") for s in w.get("styles", {}).values()}
    for path in [*NATIVE.glob("*.cpp"), *TABLES.glob("*.json")]:       # les tables (réglages…) nomment aussi leurs images
        keys |= set(KEY.findall(path.read_text("utf-8")))
    for value in (files or {}).values():
        keys |= set(KEY.findall(json.dumps(value)))
    return sorted(k for k in keys if k and not k.endswith("_"))        # « UI/Signe_ » est un début de nom, que le C++ complète (trame.images)


def finishes():
    """Échantillons de murs et de sols : la demeure les demande par ses données. Ils entrent dans la liste dès qu'ils sont peints."""
    styles = json.loads((ROOT / "design" / "data" / "estate.json").read_text("utf-8"))["styles"]
    return {f"UI/{image}_{s['id']}" for part, image in (("walls", "Mur"), ("floors", "Sol")) for s in styles[part]}


def sheet(folder):
    path = Path(folder) / "manifeste.json"
    return json.loads(path.read_text("utf-8")) if path.exists() else {}


def maps(folder):
    """Cartes peintes et ce qu'elles couvrent : {zone: {"uv", "maps", "lieux", "plan"}}, en mètres et dans les axes d'Unreal (y vers le sud).

    `lieux` garde tous les lieux peints, y compris ceux des zones voisines. `plan` dit ce que l'on sait du repère : son nom, le nord
    (absent d'un repère sans points cardinaux), s'il est à l'échelle, et sur la carte d'Oréa le centre et le tour de chaque zone.
    """
    out, folder = {}, Path(folder)
    zones = folder / "cartes.json"
    if zones.exists():
        for zone, c in json.loads(zones.read_text("utf-8"))["cartes"].items():
            (w, h), (x0, y0, x1, y1) = c["taille"], c["utile"]
            (a, b, u), (d, e, v) = c["transformation"]["matrice"]
            m = [a / (x1 - x0), b / (x1 - x0), (u - x0) / (x1 - x0), d / (y1 - y0), e / (y1 - y0), (v - y0) / (y1 - y0)]
            places = [{**{k: p[k] for k in PLACE if p.get(k) is not None}, "x": p["m"][0], "y": p["m"][1]} for p in c["lieux"]]
            frame = c["repere"]
            plan = {"repere": frame["nom"], "nord": 0.0 if "est" in frame["axes"] else None, "releve": c["releve"], "echelle": frame["nom"] != "local"}
            if "zones" in c:
                det = a * e - b * d
                back = lambda p: [round((e * (p[0] - u) - b * (p[1] - v)) / det, 1), round((a * (p[1] - v) - d * (p[0] - u)) / det, 1)]
                plan["zones"] = {z["id"]: {"centre": back(z["centre_px"]), "tour": [[back(p) for p in ring] for ring in z["contours_px"]]} for z in c["zones"]}
            out[zone] = {"uv": [x0 / w, y0 / h, x1 / w, y1 / h], "maps": {"image": f"Cartes/{zone}", "m": m, "meters": c["echelle"]["largeur_utile_m"]}, "lieux": places, "plan": plan}
    quay = folder / "T_UI_Carte_orea_quay.json"
    if quay.exists():
        c = json.loads(quay.read_text("utf-8"))
        (w, h), part, t = c["taille"], c["partie_utile"], c["unreal_vers_pixels"]
        x0, y0, l, t2 = part["x"], part["y"], part["largeur"], part["hauteur"]
        m = [t["a"] * 100 / l, t["b"] * 100 / l, (t["c"] - x0) / l, t["d"] * 100 / t2, t["e"] * 100 / t2, (t["f"] - y0) / t2]
        # Ce relevé compte y vers le nord ; le jeu le compte vers le sud.
        places = [{"id": f"quai_{i:02}", "nom": p["nom"], "type": "", "objet": p.get("objet", ""), "zone": "orea_quay", "x": p["x"], "y": -p["y"]} for i, p in enumerate(c["lieux"]) if p.get("visible", True)]
        out["orea_quay"] = {"uv": [x0 / w, y0 / h, (x0 + l) / w, (y0 + t2) / h], "maps": {"image": "Cartes/orea_quay", "m": m, "meters": l / (t["a"] * 100)}, "lieux": places,
                            "plan": {"repere": "quai", "nord": c.get("nord", {}).get("degres_sens_horaire_depuis_le_haut", 0.0), "releve": True, "echelle": True}}
    for c in out.values():
        c["maps"]["m"] = [round(v, 9) for v in c["maps"]["m"]]
        c["maps"]["meters"] = round(c["maps"]["meters"], 3)
        c["uv"] = [round(v, 6) for v in c["uv"]]
    return out


class Images:
    """Trouve chaque image dans les dossiers d'art : ceux de l'interface d'abord, le kit du fil Unreal ensuite."""

    def __init__(self, kit, images):
        images, kit = Path(images), Path(kit)
        self.folders = {"UI": [images / "textures", kit / "textures"], "Cartes": [images / "textures"], "Icones": [images / "icones"], "Animaux": [images / "animaux"]}
        self.sheets = {f: sheet(f) for f in self.folders["UI"]}
        self.maps = maps(images / "textures")

    def file(self, key):
        group, name = key.split("/", 1)
        return next((f / FILES[group].format(name) for f in self.folders[group] if (f / FILES[group].format(name)).exists()), None)

    def row(self, key):
        """Fiche d'une image, ou None si le fichier manque."""
        from PIL import Image
        path = self.file(key)
        if path is None:
            return None
        group, name = key.split("/", 1)
        with Image.open(path) as im:
            size = [im.width / 2, im.height / 2]
        row = {"asset": ASSETS[group].format(name), "size": size}
        if group == "UI":
            info = self.sheets.get(path.parent, {}).get(name, {})
            row["size"] = info.get("utile") or size
            slices = info.get("tranches") or KIT_SLICES.get(name)
            if slices:
                row["slices"] = slices
            if info.get("visible"):                       # la case d'une fiche est la partie visible ; ombres et lueurs débordent
                x, y, w, h = info["visible"]
                row["bleed"] = [round(v, 3) for v in (x, y, row["size"][0] - x - w, row["size"][1] - y - h)]
            if info.get("cadre"):
                used = [info["utile"][0] / info["cadre"][2], info["utile"][1] / info["cadre"][3]]
                if min(used) < .9999:
                    row["uv"] = [0, 0, round(used[0], 6), round(used[1], 6)]
        elif name in self.maps and self.maps[name]["uv"] != [0, 0, 1, 1]:
            row["uv"] = self.maps[name]["uv"]
        return row


def build(source, keys):
    found, lost = {}, []
    for key in keys:
        row = source.row(key)
        if row:
            found[key] = row
        else:
            lost.append(key)
    return found, lost


def render(found):
    rows = ",\n".join(f"    {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(found.items()))
    return ('{\n  "schema_version": 1,\n  "notes": "Écrit par tools/interface/images.py. size : points de maquette. slices : gauche, haut, droite, bas, en fraction. '
            'bleed : ce que l’ombre et la lueur débordent de la case, en points. '
            'uv : part utile du fichier.",\n  "images": {\n' + rows + "\n  }\n}\n")


def check(text=None):
    """Images demandées mais absentes de la liste, et images listées dont personne ne se sert."""
    listed = set(json.loads(text or SHEET.read_text("utf-8"))["images"])
    asked = set(wanted())
    return sorted(asked - listed), sorted(k for k in listed - asked - finishes() if not k.startswith("Cartes/"))


def catalog_text(maps):
    """Une ligne par objet : une donnée changée se lit d'un coup d'œil dans l'historique."""
    data = catalogue.build(maps)
    parts = []
    for key, value in data.items():
        if isinstance(value, list):
            body = "[\n" + ",\n".join("    " + json.dumps(v, ensure_ascii=False) for v in value) + "\n  ]"
        else:
            body = "{" + ("\n" + ",\n".join(f"    {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}" for k, v in value.items()) + "\n  " if value else "") + "}"
        parts.append(f"  {json.dumps(key)}: {body}")
    return "{\n" + ",\n".join(parts) + "\n}\n"


def stale():
    """Vrai si catalogue.json ne reflète plus design/data."""
    text = CATALOG.read_text("utf-8")
    return text != catalog_text(json.loads(text)["maps"])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kit")
    p.add_argument("--images")
    p.add_argument("--verifier", action="store_true")
    o = p.parse_args()
    if o.verifier:
        lost, idle = check()
        old = stale()
        print(f"images absentes : {lost or 'aucune'}\nimages sans usage : {idle or 'aucune'}\ncatalogue : {'à refaire' if old else 'à jour'}")
        raise SystemExit(1 if lost or old else 0)
    if not o.kit or not o.images:
        p.error("--kit et --images sont nécessaires pour écrire la liste")
    source = Images(o.kit, o.images)
    found, lost = build(source, sorted(set(wanted()) | finishes() | {f"Cartes/{z}" for z in source.maps}))
    SHEET.write_text(render(found), "utf-8")
    CATALOG.write_text(catalog_text({z: m["maps"] for z, m in source.maps.items()}), "utf-8")
    print(f"{SHEET.relative_to(ROOT)} : {len(found)} images" + (f", absentes : {', '.join(lost)}" if lost else ""))


if __name__ == "__main__":
    main()
