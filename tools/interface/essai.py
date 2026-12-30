"""Assemble la page d'essai des écrans : moteur C++ en WebAssembly, fiches, données et images.

    pip install ziglang==0.17.1 pillow fonttools brotli
    python -m tools.interface.essai SORTIE --kit /mnt/project-files/unreal-claude/interface --images /mnt/project-files/interface

La page est un aperçu, pas le jeu. Les images ne sont pas dans le dépôt : `--kit` désigne les cadres du fil Unreal et
`--images` ceux de cet écran. Une image absente s'affiche en pointillé et figure dans le compte rendu.
"""
import argparse
import base64
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from tools.interface import donnees, fiche

ROOT = Path(__file__).resolve().parents[2]
NATIVE, PAGE = ROOT / "native" / "interface", ROOT / "native" / "interface" / "preview"
EXPORTS = tuple(re.findall(r"^(?:\w+\*? )+\*?((?:aw|ui)_\w+)\(", (NATIVE / "web_api.cpp").read_text("utf-8"), re.M))
ORDER = ("journal", "inventaire", "demeure", "marche", "banque", "montures", "guilde", "carte", "reglages")   # ordre des boutons de la page
FACES = (("Alegreya-Medium", 500, "normal"), ("Alegreya-Italic", 500, "italic"), ("Alegreya-Bold", 700, "normal"))
# Marges d'étirement des cadres du kit, données par le fil Unreal : gauche, haut, droite, bas, en fraction de l'image.
KIT_SLICES = {"Cadre": [.25, .25, .25, .25], "Avis": [.42, 0, .42, 0], "Touche": [.4, .4, .4, .4]}
LETTERS = "".join(map(chr, [*range(0x20, 0x7F), *range(0xA0, 0x180)])) + "‘’“”«»–—…•·×−œŒ\u202f\u2009↑↓←→"


def sources():
    return sorted(NATIVE.glob("*.cpp"))


def compile_wasm(target):
    subprocess.run([sys.executable, "-m", "ziglang", "c++", "-target", "wasm32-wasi", "-std=c++17", "-O2", "-s", "-fno-exceptions", "-fno-rtti",
                    "-ffp-contract=off", "-mexec-model=reactor", *(f"-Wl,--export={e}" for e in EXPORTS), *map(str, sources()), "-o", str(target)], check=True)


class Art:
    """Convertit les images du jeu en images de page : partie utile seulement, format léger."""

    def __init__(self, out, kit, images):
        self.out, self.done, self.lost = Path(out) / "img", {}, []
        self.folders = {"UI": [Path(images) / "textures", Path(kit) / "textures"], "Cartes": [Path(images) / "textures"], "Icones": [Path(images) / "icones"], "Animaux": [Path(images) / "animaux"]}
        self.sheets = {}
        for f in self.folders["UI"]:
            m = f / "manifeste.json"
            self.sheets[f] = json.loads(m.read_text("utf-8")) if m.exists() else {}

    def add(self, key):
        from PIL import Image
        if key in self.done or key in self.lost:
            return
        group, name = key.split("/", 1)
        file = {"UI": f"T_UI_{name}.png", "Cartes": f"T_UI_Carte_{name}.png", "Icones": f"{name}.png", "Animaux": f"{name}.png"}[group]
        folder = next((f for f in self.folders[group] if (f / file).exists()), None)
        if folder is None:
            self.lost.append(key)
            return
        im = Image.open(folder / file).convert("RGBA")
        info = self.sheets.get(folder, {}).get(name, {}) if group == "UI" else {}
        size = info.get("utile") or [im.width / 2, im.height / 2]
        if info.get("cadre"):
            fx, fy = info["utile"][0] / info["cadre"][2], info["utile"][1] / info["cadre"][3]
            im = im.crop((0, 0, round(im.width * fx), round(im.height * fy)))
        elif group == "Cartes" and name != "monde":
            im = im.crop((0, 0, round(im.height * 0.925), im.height))
        limit = 2048 if name in ("Livre", "Table") else 1024 if group == "Cartes" else 160 if group == "Icones" else 512 if group == "Animaux" else 900
        if max(im.size) > limit:
            k = limit / max(im.size)
            im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        self.out.mkdir(parents=True, exist_ok=True)
        path = self.out / (key.replace("/", "-") + ".webp")
        im.save(path, "WEBP", quality=88, method=5, exact=False)
        self.done[key] = {"url": f"img/{path.name}", "size": size}
        slices = info.get("tranches") or (KIT_SLICES.get(name) if group == "UI" else None)
        if slices:
            self.done[key]["slices"] = slices


def wanted(sheets, files):
    """Toutes les images qu'une fiche, le C++ ou une donnée peut demander."""
    keys = {f"Icones/{i['id']}" for i in files["catalogue"]["items"]} | {"Icones/or"}
    keys |= {f"Animaux/{r['id']}" for r in json.loads((ROOT / "design" / "data" / "mounts.json").read_text("utf-8"))["records"]}
    for sheet in sheets.values():
        for w, _ in fiche.walk(sheet["root"]):
            keys |= {w.get("image")} | {s.get("image") for s in w.get("styles", {}).values()}
    for path in NATIVE.glob("*.cpp"):
        keys |= set(re.findall(r'"((?:UI|Cartes|Icones|Animaux)/\w+)"', path.read_text("utf-8")))
    for value in files.values():
        keys |= set(re.findall(r'"((?:UI|Cartes|Icones|Animaux)/\w+)"', json.dumps(value)))
    return sorted(k for k in keys if k)


def fonts(out, kit):
    from fontTools import subset
    css = []
    for name, weight, style in FACES:
        options = subset.Options(flavor="woff2", layout_features=["kern", "liga", "mark"])
        font = subset.load_font(str(Path(kit) / "polices" / f"{name}.ttf"), options)
        cut = subset.Subsetter(options)
        cut.populate(text=LETTERS)
        cut.subset(font)
        buffer = io.BytesIO()
        subset.save_font(font, buffer, options)
        data = base64.b64encode(buffer.getvalue()).decode()
        css.append(f'@font-face {{ font-family: Alegreya; font-weight: {weight}; font-style: {style}; font-display: block; src: url(data:font/woff2;base64,{data}) format("woff2"); }}')
    (out / "polices.css").write_text("/* Alegreya, Huerta Tipográfica, licence SIL Open Font License 1.1. */\n" + "\n".join(css) + "\n", "utf-8")


def build(out, kit, images):
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    sheets = {s["screen"]: s for s in map(fiche.load, fiche.SCREENS)}
    files = donnees.build(donnees.Places(images))
    donnees.write(out / "donnees", files)
    art = Art(out, kit, images)
    for key in wanted(sheets, files):
        art.add(key)
    with tempfile.TemporaryDirectory() as tmp:
        wasm = Path(tmp) / "ecrans.wasm"
        compile_wasm(wasm)
        binary = wasm.read_bytes()
    (out / "moteur.js").write_text(f'// native/interface compilé en WebAssembly par tools/interface/essai.py\nexport const wasm = "{base64.b64encode(binary).decode()}";\n', "utf-8")
    for name, value in (("fiches.json", sheets), ("art.json", {"images": art.done})):
        (out / name).write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), "utf-8")
    fonts(out, kit)
    for f in ("index.html", "style.css", "ecran.js", "essai.js"):
        shutil.copy(PAGE / f, out / f)
    shutil.copytree(PAGE / "essais", out / "essais")
    known = [n for n in ORDER if (PAGE / "essais" / f"{n}.js").exists()]
    (out / "essais.js").write_text("".join(f'import {n} from "./essais/{n}.js";\n' for n in known) + f"export const essais = [{', '.join(known)}];\n", "utf-8")
    total = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"{out} : {total // 1024} Ko, moteur {len(binary) // 1024} Ko, {len(art.done)} images, écrans : {', '.join(known)}")
    if art.lost:
        print(f"Images absentes ({len(art.lost)}) : " + ", ".join(art.lost))
    return art.lost


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("sortie")
    p.add_argument("--kit", required=True)
    p.add_argument("--images", required=True)
    p.add_argument("--complet", action="store_true", help="échoue si une image manque")
    o = p.parse_args()
    lost = build(o.sortie, o.kit, o.images)
    if lost and o.complet:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
