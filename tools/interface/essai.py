"""Assemble la page d'essai des écrans : moteur C++ en WebAssembly, fiches, données et images.

    pip install ziglang==0.17.1 pillow fonttools brotli
    python -m tools.interface.essai SORTIE --kit /mnt/project-files/unreal-claude/interface --images /mnt/project-files/interface

La page est un aperçu, pas le jeu. Les images ne sont pas dans le dépôt : `--kit` désigne les cadres du fil Unreal et
`--images` ceux de cet écran. Une image absente s'affiche en pointillé et figure dans le compte rendu.
"""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from tools.interface import donnees, fiche
from tools.interface.images import Images, wanted

ROOT = Path(__file__).resolve().parents[2]
NATIVE, PAGE = ROOT / "native" / "interface", ROOT / "native" / "interface" / "preview"
EXPORTS = tuple(re.findall(r"^(?:\w+\*? )+\*?((?:aw|ui)_\w+)\(", (NATIVE / "web_api.cpp").read_text("utf-8"), re.M))
ORDER = ("journal", "inventaire", "demeure", "domaines", "marche", "atelier", "banque", "montures", "guilde", "carte", "reglages")   # ordre des boutons de la page
FACES = (("Alegreya-Medium", 500, "normal"), ("Alegreya-Italic", 500, "italic"), ("Alegreya-Bold", 700, "normal"), ("Alegreya-BoldItalic", 700, "italic"))
RULES = ROOT / "tools" / "estate" / "etabli" / "regles.js"     # les règles d'artisanat de « L'Établi des titans », que l'essai de l'Atelier rejoue aussi
CELL = 144                                                 # côté d'une icône dans la planche de la page
LETTERS = "".join(map(chr, [*range(0x20, 0x7F), *range(0xA0, 0x180)])) + "‘’“”«»–—…•·×−œŒ\u202f\u2009↑↓←→"


def sources():
    return [*sorted(NATIVE.glob("*.cpp")), ROOT / "native" / "zone" / "craft.cpp"]      # le livre de l'artisanat est celui du serveur


def compile_wasm(target):
    """Lance la compilation et rend le processus : elle avance pendant qu'on écrit les données et les images."""
    return subprocess.Popen([sys.executable, "-m", "ziglang", "c++", "-target", "wasm32-wasi", "-std=c++17", "-O2", "-s", "-fno-exceptions", "-fno-rtti",
                    "-ffp-contract=off", "-mexec-model=reactor", "-I", str(ROOT / "native"), *(f"-Wl,--export={e}" for e in EXPORTS), *map(str, sources()), "-o", str(target)])


class Art:
    """Convertit les images du jeu en images de page : partie utile seulement, format léger."""

    def __init__(self, out, kit, images):
        self.out, self.done, self.lost, self.cells, self.source = Path(out) / "img", {}, [], {}, Images(kit, images)
        self.out.mkdir(parents=True, exist_ok=True)

    def add(self, key):
        from PIL import Image
        if key in self.done or key in self.lost:
            return
        row = self.source.row(key)
        if row is None:
            self.lost.append(key)
            return
        group, name = key.split("/", 1)
        with Image.open(self.source.file(key)) as file:
            im = file.convert("RGBA")
        x0, y0, x1, y1 = row.get("uv", (0, 0, 1, 1))
        im = im.crop((round(im.width * x0), round(im.height * y0), round(im.width * x1), round(im.height * y1)))
        icon = group == "Icones" or name.startswith("ICO_")
        limit = 2048 if name in ("Livre", "Table", "monde") else 1024 if group == "Cartes" else CELL if icon else 512 if group == "Animaux" else 900
        if max(im.size) > limit:
            k = limit / max(im.size)
            im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        if icon and im.size == (CELL, CELL):
            self.cells.setdefault("icones" if group == "Icones" else "symboles", {})[key] = im
            return
        path = self.out / (key.replace("/", "-") + ".webp")
        im.save(path, "WEBP", quality=88, method=5, exact=False)
        self.done[key] = {"url": f"img/{path.name}", **{k: row[k] for k in ("size", "slices", "bleed") if k in row}}

    def pack(self):
        """Range les icônes par planches : une image à charger au lieu de centaines."""
        from PIL import Image
        for name, cells in self.cells.items():
            step, wide = CELL + 4, max(1, round(len(cells) ** .5))
            W, H = wide * step, -(-len(cells) // wide) * step
            sheet = Image.new("RGBA", (W, H))
            for k, key in enumerate(sorted(cells)):
                x, y = k % wide * step + 2, k // wide * step + 2
                sheet.paste(cells[key], (x, y))
                self.done[key] = {"url": f"img/{name}.webp", "size": self.source.row(key)["size"], "cell": [x, y, CELL, CELL, W, H]}
            sheet.save(self.out / f"{name}.webp", "WEBP", quality=88, method=5)


def fonts(out, kit, images):
    from fontTools import subset
    css = []
    for name, weight, style in FACES:
        options = subset.Options(flavor="woff2", layout_features=["kern", "liga", "mark"])
        font = subset.load_font(str(ROOT / "design" / "interface" / "polices" / f"{name}.ttf"), options)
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
    with tempfile.TemporaryDirectory() as tmp:
        wasm = Path(tmp) / "ecrans.wasm"
        compiler = compile_wasm(wasm)
        sheets = {s["screen"]: s for s in map(fiche.load, fiche.SCREENS)}
        files = donnees.build(donnees.Places(images))
        donnees.write(out / "donnees", files)
        art = Art(out, kit, images)
        with ThreadPoolExecutor(3) as pool:                # Pillow travaille hors du verrou de Python
            list(pool.map(art.add, wanted(sheets.values(), files["catalogue"], files)))
        art.pack()
        if compiler.wait():
            raise SystemExit("moteur : compilation en échec")
        binary = wasm.read_bytes()
    (out / "moteur.js").write_text(f'// native/interface compilé en WebAssembly par tools/interface/essai.py\nexport const wasm = "{base64.b64encode(binary).decode()}";\n', "utf-8")
    for name, value in (("fiches.json", sheets), ("art.json", {"images": art.done})):
        (out / name).write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), "utf-8")
    fonts(out, kit, images)
    for f in ("index.html", "style.css", "ecran.js", "essai.js", "serveur.js"):
        shutil.copy(PAGE / f, out / f)
    shutil.copytree(PAGE / "essais", out / "essais")
    head, _, names = RULES.read_text("utf-8").rpartition("module.exports = ")
    (out / "etabli.js").write_text(head.rpartition("if (typeof module")[0] + f"export {names.strip()}\n", "utf-8")       # dans la page, un module ; dans le dépôt, preview/etabli.js le lit tel quel
    known = [n for n in ORDER if (PAGE / "essais" / f"{n}.js").exists()]
    (out / "essais.js").write_text("".join(f'import {n} from "./essais/{n}.js";\n' for n in known) + f"export const essais = [{', '.join(known)}];\n", "utf-8")
    total = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"{out} : {total // 1024} Ko, moteur {len(binary) // 1024} Ko, {len(art.done)} images, écrans : {', '.join(known)}")
    if art.lost:
        print(f"Images absentes ({len(art.lost)}) : " + ", ".join(sorted(art.lost)))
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
