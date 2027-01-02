"""Les bibliothèques Rust que le serveur emploie, et ce que leur licence permet.

python3 -m server.licences            écrit server/LICENCES.md
python3 -m server.licences --check    échoue si cette page a vieilli, ou si une licence n'est pas dans la liste acceptée

Toutes les licences acceptées permettent un usage commercial et demandent au plus de garder leur texte et le nom des auteurs.
"""
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PAGE = HERE / "LICENCES.md"
ACCEPTED = {"MIT", "MIT-0", "Apache-2.0", "Apache-2.0 WITH LLVM-exception", "ISC", "BSD-3-Clause", "Unicode-3.0", "Unlicense", "CC0-1.0"}


def accepted(text):
    """« OR » : une seule suffit. « AND » : toutes. Ce qui ne se lit pas est refusé."""
    words, at = re.findall(r"[()]|[^\s()]+(?: WITH \S+)?", (text or "").replace("/", " OR ").strip()), 0

    def some(link, part):
        nonlocal at
        seen = [part()]
        while at < len(words) and words[at] == link:
            at += 1
            seen.append(part())
        return seen

    def one():
        nonlocal at
        word, at = words[at] if at < len(words) else "", at + 1
        if word != "(":
            return word in ACCEPTED
        inside, at = any_of(), at + 1
        return inside

    def any_of():
        return any(some("OR", lambda: all(some("AND", one))))

    return any_of() and at == len(words)


def packages():
    """(nom, version, licence, dans le programme livré) pour notre seule plateforme, Linux sur x86-64."""
    d = json.loads(subprocess.run(["cargo", "metadata", "--format-version", "1", "--locked", "--filter-platform", "x86_64-unknown-linux-gnu"], cwd=HERE, check=True, capture_output=True).stdout)
    nodes, packs, ours = {n["id"]: n for n in d["resolve"]["nodes"]}, {p["id"]: p for p in d["packages"]}, set(d["workspace_members"])
    todo, inside = [i for i in ours if packs[i]["name"] == "aelyra-realmd"], set()
    while todo:
        i = todo.pop()
        if i not in inside:
            inside.add(i)
            todo += [dep["pkg"] for dep in nodes[i]["deps"] if any(k["kind"] is None for k in dep["dep_kinds"])]
    return sorted((packs[i]["name"], packs[i]["version"], packs[i]["license"], i in inside) for i in nodes if i not in ours)


def page(rows):
    def table(rows):
        return "\n".join(["| Bibliothèque | Version | Licence |", "|---|---|---|", *("| [%s](https://crates.io/crates/%s/%s) | %s | %s |" % (n, n, v, v, lic) for n, v, lic, _ in rows)])
    live, rest = [r for r in rows if r[3]], [r for r in rows if not r[3]]
    return """# Bibliothèques tierces du serveur

Écrit par `python3 -m server.licences`, à partir de `server/Cargo.lock`. Ne pas corriger à la main.

Le grand livre (Python) et les liens réseau (C++) n'en emploient aucune : seulement ce que leurs langages fournissent. Toutes ces licences permettent un usage commercial. Elles demandent de garder leur texte et le nom des auteurs avec le programme, si un jour il est donné à quelqu'un : aujourd'hui il ne tourne que sur nos machines.

## Dans le programme livré, `aelyra-realmd` : %d

%s

## Seulement pour construire, essayer ou simuler : %d

%s
""" % (len(live), table(live), len(rest), table(rest))


def main(check):
    rows = packages()
    refused = [r[:3] for r in rows if not accepted(r[2])]
    if refused:
        sys.exit("Licence à examiner avant tout usage : %s" % refused)
    text = page(rows)
    if not check:
        PAGE.write_text(text, "utf-8")
    elif not PAGE.exists() or PAGE.read_text("utf-8") != text:
        sys.exit("server/LICENCES.md a vieilli : python3 -m server.licences")
    print("%d bibliothèques, toutes sous une licence acceptée" % len(rows))


if __name__ == "__main__":
    main("--check" in sys.argv[1:])
