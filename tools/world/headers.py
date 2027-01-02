"""Chaque fichier C++ du générateur inclut lui-même les en-têtes standard dont il se sert.

Un compilateur peut trouver std::sort parce qu'un autre en-tête l'amène par hasard, le suivant non : la même source
passe alors sur une machine et refuse de se construire sur une autre. On suit les inclusions du projet, jamais celles
de la bibliothèque standard.

    python -m tools.world.headers [dossier]
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOME = {
    "algorithm": "sort stable_sort partial_sort nth_element unique min max minmax swap_ranges find find_if reverse lower_bound upper_bound binary_search "
                 "any_of all_of none_of count count_if fill fill_n copy copy_n remove remove_if replace rotate transform min_element max_element equal iter_swap",
    "memory": "unique_ptr shared_ptr make_unique make_shared",
    "string": "string to_string stoi stod getline",
    "vector": "vector",
    "array": "array",
    "map": "map multimap",
    "set": "set multiset",
    "unordered_map": "unordered_map",
    "unordered_set": "unordered_set",
    "functional": "function",
    "initializer_list": "initializer_list",
    "limits": "numeric_limits",
    "cmath": "sqrt floor ceil fabs isfinite isnan round trunc fmod",
    "cstdio": "printf fprintf snprintf fopen fclose fwrite fread fputs fputc remove_file",
    "cstdlib": "malloc free realloc exit strtod strtol strtoull abort getenv",
    "cstring": "memcpy memset memcmp strcmp strlen strstr strchr memmove",
    "utility": "pair move swap forward exchange",
}
# Ces deux en-têtes sont promis par la norme pour tout conteneur : move, pair et swap y sont toujours.
CARRIERS = {"utility": {"vector", "string", "map", "algorithm", "functional", "memory", "array"}}
WHERE = {name: header for header, names in HOME.items() for name in names.split()}


def includes(path: Path, seen: set[Path]) -> set[str]:
    """En-têtes standard vus par ce fichier : les siens et ceux des fichiers du projet qu'il inclut."""
    path = path.resolve()
    if path in seen or not path.exists():
        return set()
    seen.add(path)
    text = path.read_text("utf-8")
    found = set(re.findall(r"^\s*#\s*include\s*<([^>]+)>", text, re.M))
    for other in re.findall(r'^\s*#\s*include\s*"([^"]+)"', text, re.M):
        found |= includes(path.parent / other, seen)
    return found


def missing(path: Path) -> list[str]:
    text = re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', " ", path.read_text("utf-8"), flags=re.S)
    have = includes(path, set())
    lost = []
    for name in sorted(set(re.findall(r"\bstd::([a-z_0-9]+)", text))):
        header = WHERE.get(name)
        if header and header not in have and not CARRIERS.get(header, set()) & have:
            lost.append(f"{path.name} : std::{name} demande <{header}>")
    return lost


def check(folder: Path) -> list[str]:
    return [line for path in sorted(folder.glob("*.cpp")) + sorted(folder.glob("*.h")) for line in missing(path)]


def main(argv: list[str]) -> int:
    lost = check(Path(argv[0]) if argv else ROOT / "native" / "world")
    print("\n".join(lost) if lost else "en-têtes : chaque fichier inclut ce dont il se sert")
    return 1 if lost else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
