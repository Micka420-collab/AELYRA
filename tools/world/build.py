"""Réunit les tables du dépôt et compile le générateur de monde.

    python -m tools.world.build tables sortie.json
    python -m tools.world.build native sortie [--sanitize] [--compiler clang++] [--bounds essai]
        --bounds : assemble aussi l'essai de la porte du navigateur, tests/world/api_bounds.cpp
    pip install ziglang==0.17.1 && python -m tools.world.build wasm sortie.wasm
    python -m tools.world.build preview dossier [--three three-0.180.0.tgz] [--engine moteur.wasm] [--night]
        --night : la page s'ouvre à la tombée de la nuit, devant une meute
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "design/data"
SOURCE = ROOT / "native/world"
TABLES = {
    "recipe": "world/orea.json", "population": "world/population.json", "finds": "world/finds.json", "names": "world/names.json",
    "flora": "world/flora.json", "biomes": "world/biomes.json", "mannequins": "world/mannequins.json",
    "zones": "zones.json", "creatures": "creatures.json", "combat": "creature_combat.json", "mounts": "mounts.json",
    "plots": "estate_plots.json", "items": "items.json", "dungeons": "dungeons.json", "dungeon_stories": "dungeon_stories.json",
    "ruins": "ruins.json", "ronde": "world/ronde.json", "cities": "world/cities.json", "land": "world/land.json",
    "upper_city": "world/upper_city.json", "night": "night.json",
}
CORE = ("anatomy", "hull", "terrain", "recipe", "world", "content", "night", "builds", "dungeon", "flora", "surface", "kit", "kit_city", "quarter", "beast", "export", "ronde", "city", "land", "halts", "land_io")
FLAGS = ["-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-fno-exceptions", "-fno-rtti", "-ffp-contract=off"]
EXPORTS = (
    "aw_alloc aw_free aw_begin aw_error aw_stage_name aw_stage aw_describe aw_text_size aw_height aw_slope aw_zone aw_level aw_chunk "
    "aw_chunk_geometry aw_chunk_matter aw_chunk_edge aw_chunk_walk aw_grid aw_forest aw_litter aw_plants aw_plants_data aw_leaf aw_floats aw_mesh_plant aw_mesh_ruin aw_mesh_town "
    "aw_mesh_crossing aw_mesh_fence aw_mesh_arch aw_mesh_gate aw_mesh_door aw_mesh_find aw_mesh_node aw_mesh_beast aw_dungeon "
    "aw_mesh_dungeon aw_mesh_pos aw_mesh_nrm aw_mesh_uv aw_mesh_sway aw_mesh_rgba aw_mesh_mat aw_mesh_idx aw_mesh_idx_count aw_mesh_bark "
    "aw_closed aw_finds aw_ints aw_watch aw_prowling aw_mood aw_prowlers aw_solids aw_floors aw_hull aw_hull_geometry aw_hull_matter aw_hull_idx aw_hull_idx_count aw_beards aw_eyes").split()

# three.js (licence MIT) n'est pas copié dans le dépôt : il vient du registre npm, et son empreinte est vérifiée.
THREE = {
    "url": "https://registry.npmjs.org/three/-/three-0.180.0.tgz",
    "sha512": "a3eab2700319ae1f93b04d351aa594c5420a47500bd12f29abbcc3918390c3c1aa7d7f1bf15a022985281db8625f98feee1afc5ecb870d553afa09102502a0f7",
    "files": {"package/build/three.module.min.js": "lib/three.module.min.js", "package/build/three.core.min.js": "lib/three.core.min.js", "package/LICENSE": "lib/three.LICENSE.txt"},
}

# La même page, ouverte la nuit : ce qui change dans index.html.
NIGHT = {
    'data-theme="light">': 'data-theme="light" data-depart="nuit">',
    "<title>Carte d'Oréa</title>": "<title>La nuit d'Oréa</title>",
    'content="Aperçu 3D explorable de la carte du jeu AELYRA, l\'île-Titan Oréa.': 'content="La nuit tombe sur Oréa, l\'île-Titan du jeu AELYRA : aperçu 3D des meutes de monstres qui sortent, marchent et suivent le visiteur.',
}


def tables() -> dict:
    return {name: json.loads((DATA / path).read_text("utf-8")) for name, path in TABLES.items()}


def write_tables(target: Path) -> None:
    Path(target).write_text(json.dumps(tables(), ensure_ascii=False, separators=(",", ":")), "utf-8")


def compile_all(command: list[str], sources: list[Path], products: dict[Path, set[str]], link: list[str]) -> None:
    """Compile chaque fichier une seule fois, en parallèle, puis assemble chaque programme sans les fichiers qu'il écarte."""
    with tempfile.TemporaryDirectory() as tmp:
        jobs = [(source, Path(tmp) / (source.stem + ".o")) for source in sources]
        jobs = [(source, obj, subprocess.Popen([*command, "-c", str(source), "-o", str(obj)])) for source, obj in jobs]
        failed = [source.name for source, _, job in jobs if job.wait()]
        if failed:
            raise SystemExit("compilation refusée : " + ", ".join(failed))
        for target, without in products.items():
            subprocess.run([*link, *(str(obj) for source, obj, _ in jobs if source.stem not in without), "-o", str(target)], check=True)


def native(target: Path, sanitize: bool = False, compiler: str = "c++", bounds: Path | None = None) -> None:
    extra = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-g"] if sanitize else []
    sources, products = [SOURCE / f"{n}.cpp" for n in (*CORE, "main")], {Path(target): set()}
    if bounds:
        sources += [SOURCE / "web_api.cpp", ROOT / "tests/world/api_bounds.cpp"]
        products = {Path(target): {"web_api", "api_bounds"}, Path(bounds): {"main"}}
    compile_all([compiler, *FLAGS, *extra], sources, products, [compiler, *extra])


def wasm(target: Path) -> None:
    zig = [sys.executable, "-m", "ziglang", "c++", "-target", "wasm32-wasi"]
    compile_all([*zig, *FLAGS], [SOURCE / f"{n}.cpp" for n in (*CORE, "web_api")], {Path(target): set()},
                [*zig, "-O2", "-s", "-mexec-model=reactor", *(f"-Wl,--export={e}" for e in EXPORTS)])


def three_js(archive: Path | None) -> dict[str, bytes]:
    """Les trois fichiers utiles de three.js. L'archive n'est jamais décompressée sur le disque."""
    data = Path(archive).read_bytes() if archive else urllib.request.urlopen(THREE["url"], timeout=60).read()
    if hashlib.sha512(data).hexdigest() != THREE["sha512"]:
        raise SystemExit("three.js refusé : l'empreinte de l'archive n'est pas celle attendue")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        return {target: tar.extractfile(name).read() for name, target in THREE["files"].items()}


def preview(target: Path, archive: Path | None = None, engine: Path | None = None, night: bool = False) -> None:
    """Assemble l'aperçu : une page, ses modules, le générateur et les tables. Aucun appel réseau à l'exécution."""
    target = Path(target)
    if target.exists() and any(target.iterdir()) and not (target / "engine.js").exists():
        raise SystemExit(f"{target} n'est pas un ancien aperçu : je ne l'écrase pas")
    libraries = three_js(archive)
    with tempfile.TemporaryDirectory() as tmp:
        if engine is None:
            engine = Path(tmp) / "engine.wasm"
            wasm(engine)
        code = base64.b64encode(Path(engine).read_bytes()).decode("ascii")
    if target.exists():
        shutil.rmtree(target)
    (target / "lib").mkdir(parents=True)
    for source in sorted((SOURCE / "preview").iterdir()):
        if source.suffix in (".html", ".css", ".js"):
            shutil.copyfile(source, target / source.name)
    if night:
        page = (target / "index.html").read_text("utf-8")
        for old, new in NIGHT.items():
            if page.count(old) != 1:
                raise SystemExit(f"index.html a changé, la page de nuit ne sait plus où écrire : {old}")
            page = page.replace(old, new)
        (target / "index.html").write_text(page, "utf-8")
    for name, data in libraries.items():
        (target / name).write_bytes(data)
    text = json.dumps(tables(), ensure_ascii=False, separators=(",", ":"))
    (target / "engine.js").write_text(f"// Produit par tools/world/build.py : générateur C++ compilé et tables du dépôt.\nexport const engine = \"{code}\";\nexport const tables = {json.dumps(text, ensure_ascii=False)};\n", "utf-8")


def option(argv: list[str], name: str) -> Path | None:
    return Path(argv[argv.index(name) + 1]) if name in argv else None


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in ("tables", "native", "wasm", "preview"):
        print(__doc__)
        return 2
    target = Path(argv[1])
    if argv[0] == "preview":
        preview(target, option(argv, "--three"), option(argv, "--engine"), "--night" in argv[2:])
        print(f"{target} : {sum(f.stat().st_size for f in target.rglob('*') if f.is_file()) // 1024} Ko")
        return 0
    if argv[0] == "tables":
        write_tables(target)
    elif argv[0] == "native":
        native(target, "--sanitize" in argv[2:], str(option(argv, "--compiler") or "c++"), option(argv, "--bounds"))
    else:
        wasm(target)
    print(f"{target} : {target.stat().st_size // 1024} Ko")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
