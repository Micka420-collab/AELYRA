"""La nuit sur la vraie carte d'Oréa : le vrai serveur de zone, le vrai terrain et des joueurs artificiels.

    python -m tools.night.orea                     # les promesses de la nuit : une demi-minute, une fois compilé
    python -m tools.night.orea mesure 4            # les tableaux de docs/production/NUIT.md, quatre parties par case
    python -m tools.night.orea sentiers 4          # un seul tableau : assauts, sentiers ou foule
    python -m tools.night.orea --compiler clang++ --sanitize

Le programme est tests/night/orea_night.cpp. Il se compile ici, avec la carte, le combat, l'histoire et la zone.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from tools.combat import balance
from tools.combat.bots import build
from tools.combat.simulate import ref
from tools.world.build import CORE, FLAGS, ROOT, SOURCE, compile_all, write_tables

from .lab import CLASSES, gear

LEVELS = range(1, 31)          # jusqu'aux bêtes les plus fortes de la carte


def rules() -> list[Path]:
    """Le serveur de zone et ce dont il dépend, sans leurs essais. Un fichier ajouté là-bas se compile ici sans qu'on y pense."""
    return sorted(p for part in ("combat", "story", "zone") for p in (ROOT / "native" / part).glob("*.cpp") if p.stem != "bench" and not p.stem.endswith("_test"))


def heroes() -> dict:
    """Ce que portent et savent faire les joueurs artificiels : ceux du banc de combat, à chaque niveau."""
    return {name: {level: build(ref(), name, level, gear(level), balance.sewn((name,))[0]) for level in LEVELS} for name in CLASSES}


def prepare(folder: Path, compiler: str = "c++", sanitize: bool = False) -> list[str]:
    """Écrit les fichiers que le programme lit, le compile, et rend la commande qui le lance."""
    write_tables(folder / "tables.json")
    (folder / "joueurs.json").write_text(json.dumps(heroes(), ensure_ascii=False), "utf-8")
    extra = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-g"] if sanitize else []
    sources = [SOURCE / f"{name}.cpp" for name in CORE] + rules() + [ROOT / "tests/night/orea_night.cpp"]
    compile_all([compiler, *FLAGS, *extra, "-pthread", f"-I{ROOT / 'native'}"], sources, {folder / "orea_night": set()}, [compiler, *extra, "-pthread"])
    return [str(folder / "orea_night"), str(ROOT / "design/data"), str(folder / "tables.json"), str(folder / "joueurs.json")]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", nargs="?", default="", choices=("", "mesure", "assauts", "sentiers", "foule"))
    p.add_argument("rounds", nargs="?", type=int, default=1, help="parties par case")
    p.add_argument("--compiler", default="c++")
    p.add_argument("--sanitize", action="store_true", help="sous contrôle de la mémoire et des comportements indéfinis")
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        return subprocess.run([*prepare(Path(tmp), a.compiler, a.sanitize), *([a.mode, str(a.rounds)] if a.mode else [])]).returncode


if __name__ == "__main__":
    sys.exit(main())
