"""Compile le moteur C++ en WebAssembly et assemble une page autonome.

    pip install ziglang==0.17.1
    python native/arena/build.py sortie.html
"""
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
EXPORTS = ("aw_alloc", "aw_free", "aw_text", "aw_table", "aw_load", "aw_begin", "aw_player", "aw_creature", "aw_move",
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


def main(target):
    ref = Reference.load()
    with tempfile.TemporaryDirectory() as tmp:
        wasm = Path(tmp) / "arena.wasm"
        compile_wasm(wasm)
        binary = wasm.read_bytes()
    data = {t: json.loads((ROOT / f"design/data/{t}.json").read_text("utf-8")) for t in TABLES}
    data["dungeons"] = json.loads((ROOT / "design/data/dungeons.json").read_text("utf-8"))
    data["presets"] = presets(ref)
    # « < » est échappé pour qu'aucun texte des données ne puisse fermer le script.
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = (ROOT / "native/arena/arena.html").read_text("utf-8")
    page = page.replace("/*DATA*/null", blob, 1).replace("/*WASM*/", base64.b64encode(binary).decode(), 1)
    Path(target).write_text(page, "utf-8")
    print(f"{target} : page {len(page) // 1024} Ko, moteur {len(binary) // 1024} Ko")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
