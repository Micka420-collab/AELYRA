"""Réunit les tables du dépôt et compile le générateur de monde.

    python -m tools.world.build tables sortie.json
    python -m tools.world.build native sortie [--sanitize]
    pip install ziglang==0.17.1 && python -m tools.world.build wasm sortie.wasm
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "design/data"
SOURCE = ROOT / "native/world"
TABLES = {
    "recipe": "world/orea.json", "population": "world/population.json", "finds": "world/finds.json", "names": "world/names.json",
    "flora": "world/flora.json", "biomes": "world/biomes.json", "mannequins": "world/mannequins.json",
    "zones": "zones.json", "creatures": "creatures.json", "combat": "creature_combat.json", "mounts": "mounts.json",
    "plots": "estate_plots.json", "items": "items.json", "dungeons": "dungeons.json",
}
CORE = ("anatomy", "terrain", "recipe", "world", "content", "builds", "dungeon", "flora", "surface", "kit", "beast", "export")
FLAGS = ["-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-fno-exceptions", "-fno-rtti", "-ffp-contract=off"]
EXPORTS = (
    "aw_alloc aw_free aw_begin aw_error aw_stage_name aw_stage aw_describe aw_text_size aw_height aw_slope aw_zone aw_level aw_chunk "
    "aw_chunk_geometry aw_chunk_matter aw_grid aw_plants aw_plants_data aw_leaf aw_floats aw_mesh_plant aw_mesh_ruin aw_mesh_town "
    "aw_mesh_crossing aw_mesh_fence aw_mesh_arch aw_mesh_gate aw_mesh_door aw_mesh_find aw_mesh_node aw_mesh_beast aw_dungeon "
    "aw_mesh_dungeon aw_mesh_pos aw_mesh_nrm aw_mesh_uv aw_mesh_sway aw_mesh_rgba aw_mesh_mat aw_mesh_idx aw_mesh_idx_count aw_mesh_bark "
    "aw_closed aw_finds aw_ints aw_solids aw_floors").split()


def tables() -> dict:
    return {name: json.loads((DATA / path).read_text("utf-8")) for name, path in TABLES.items()}


def write_tables(target: Path) -> None:
    Path(target).write_text(json.dumps(tables(), ensure_ascii=False, separators=(",", ":")), "utf-8")


def compile_all(command: list[str], sources: list[Path], target: Path, link: list[str]) -> None:
    """Compile chaque fichier à part, en parallèle, puis assemble."""
    with tempfile.TemporaryDirectory() as tmp:
        jobs, objects = [], []
        for source in sources:
            obj = Path(tmp) / (source.stem + ".o")
            objects.append(str(obj))
            jobs.append((source, subprocess.Popen([*command, "-c", str(source), "-o", str(obj)])))
        failed = [source.name for source, job in jobs if job.wait()]
        if failed:
            raise SystemExit("compilation refusée : " + ", ".join(failed))
        subprocess.run([*link, *objects, "-o", str(target)], check=True)


def native(target: Path, sanitize: bool = False, compiler: str = "c++") -> None:
    extra = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-g"] if sanitize else []
    compile_all([compiler, *FLAGS, *extra], [SOURCE / f"{n}.cpp" for n in (*CORE, "main")], target, [compiler, *extra])


def wasm(target: Path) -> None:
    zig = [sys.executable, "-m", "ziglang", "c++", "-target", "wasm32-wasi"]
    compile_all([*zig, *FLAGS], [SOURCE / f"{n}.cpp" for n in (*CORE, "web_api")], target,
                [*zig, "-O2", "-s", "-mexec-model=reactor", *(f"-Wl,--export={e}" for e in EXPORTS)])


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in ("tables", "native", "wasm"):
        print(__doc__)
        return 2
    target = Path(argv[1])
    if argv[0] == "tables":
        write_tables(target)
    elif argv[0] == "native":
        native(target, "--sanitize" in argv[2:])
    else:
        wasm(target)
    print(f"{target} : {target.stat().st_size // 1024} Ko")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
