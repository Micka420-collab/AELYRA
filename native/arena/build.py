"""Compile le moteur C++ en WebAssembly et assemble des pages autonomes.

    pip install ziglang==0.17.1
    python native/arena/build.py sortie.html                    # l'arène seule
    python native/arena/build.py --trame dossier [--icones D]   # la Trame (index.html) et l'arène (arene.html)

Les icônes sont des fichiers `<identifiant d'objet>.webp` ou `.png`, gravés dans la page. Sans dossier
d'icônes, la page prend celles de `docs/readme`, et le nom de l'objet quand l'image manque.
"""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.combat.bots import build  # noqa: E402
from tools.combat.reference import Reference  # noqa: E402

TABLES = ("items", "abilities", "creatures", "classes", "equipment", "creature_combat", "talents", "combat")
PRESETS = ((1, None), (5, "uncommon"), (8, "rare"), (10, "epic"), (12, "legendary"), (15, "epic"), (18, "epic"), (20, "legendary"))
EXPORTS = ("aw_alloc", "aw_free", "aw_text", "aw_table", "aw_load", "aw_sheet", "aw_begin", "aw_player", "aw_creature", "aw_move",
           "aw_dodge", "aw_potion", "aw_cast", "aw_step", "aw_abilities", "aw_state")


def compile_wasm(target):
    sources = [ROOT / "native/arena/web_api.cpp", *(ROOT / f"native/combat/{n}.cpp" for n in ("combat", "reference", "talents"))]
    subprocess.run([sys.executable, "-m", "ziglang", "c++", "-target", "wasm32-wasi", "-std=c++17", "-O2", "-s", "-fno-exceptions",
                    "-fno-rtti", "-ffp-contract=off", "-mexec-model=reactor", *(f"-Wl,--export={e}" for e in EXPORTS),
                    *map(str, sources), "-o", str(target)], check=True)


def presets(ref):
    out = {}
    for cls in ref.classes:
        rows = []
        for level, rarity in PRESETS:
            b = build(ref, cls, level, rarity) if rarity else {"class_id": cls, "level": level, "gear": None, "ranks": {}, "mutations": {}}
            ref.character(**b)
            rows.append({"level": level, "rarity": rarity, "gear": b["gear"] or {}, "ranks": b["ranks"], "mutations": b["mutations"]})
        out[cls] = rows
    return out


def figures():
    """Les dessins provisoires de l'arène, repris tels quels par la page de la Trame."""
    page = (ROOT / "native/arena/arena.html").read_text("utf-8")
    start, end = (page.index(mark) for mark in ("// ---- figures", "// ---- fin des figures"))
    return page[start:end]


def icons(ref, rows, folder):
    """Images des armes que la page montre : départ de chaque classe et équipement conseillé."""
    wanted = {c["starter_weapon"] for c in ref.classes.values()} | {i for levels in rows.values() for r in levels for i in r["gear"].values()}
    out = {}
    for item in sorted(wanted):
        places = [Path(folder) / f"{item}.{ext}" for ext in ("webp", "png")] if folder else []
        for path in (*places, ROOT / f"docs/readme/objet-{item.replace('_', '-')}.webp"):
            if path.is_file():
                out[item] = f"data:image/{path.suffix[1:]};base64,{base64.b64encode(path.read_bytes()).decode()}"
                break
    return out


def literal(value):
    """JSON posé dans un script : « < » est échappé pour qu'aucun texte des données ne puisse le fermer."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def fill(name, parts):
    page = (ROOT / "native/arena" / name).read_text("utf-8")
    for mark, text in parts.items():
        if page.count(mark) != 1:
            raise SystemExit(f"{name} : repère {mark} attendu une fois, trouvé {page.count(mark)}")
        page = page.replace(mark, text)
    return page


def main(target=None, trame=None, folder=None):
    ref = Reference.load()
    with tempfile.TemporaryDirectory() as tmp:
        wasm = Path(tmp) / "arena.wasm"
        compile_wasm(wasm)
        binary = wasm.read_bytes()
    data = {t: json.loads((ROOT / f"design/data/{t}.json").read_text("utf-8")) for t in TABLES}
    data["dungeons"] = json.loads((ROOT / "design/data/dungeons.json").read_text("utf-8"))
    data["presets"] = presets(ref)
    engine = base64.b64encode(binary).decode()
    base = {"/*DATA*/null": literal(data), "/*WASM*/": engine}
    pages = {target: fill("arena.html", base)} if target else {}
    if trame:
        home = Path(trame)
        home.mkdir(parents=True, exist_ok=True)
        pages[home / "arene.html"] = fill("arena.html", base)
        pages[home / "index.html"] = fill("trame.html", {"/*FIGURES*/": figures(), "/*ICONS*/{}": literal(icons(ref, data["presets"], folder)),
                                                         "/*ARENA*/''": "'arene.html'", **base})
    for path, page in pages.items():
        Path(path).write_text(page, "utf-8")
        print(f"{path} : page {len(page) // 1024} Ko, moteur {len(binary) // 1024} Ko")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("sortie", nargs="?", help="page de l'arène seule")
    args.add_argument("--trame", metavar="DOSSIER", help="dossier où écrire la Trame et l'arène")
    args.add_argument("--icones", metavar="DOSSIER", help="images des objets")
    given = args.parse_args()
    if not (given.sortie or given.trame):
        args.error("donner une page de sortie, ou --trame et un dossier")
    main(given.sortie, given.trame, given.icones)
