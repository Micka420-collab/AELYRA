"""Ce que le paquet du jeu emporte pour le grand livre : ses programmes, ceux des règles qu'il appelle, et rien d'autre.

python3 -m server.parcel    un fichier par ligne, depuis la racine du dépôt

La liste se lit dans les `import`, même ceux placés au milieu d'une fonction. Une règle de plus entre donc seule dans le paquet,
et un atelier d'images ou de mesure qui n'est appelé par personne reste dehors.
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START = "server/ledger/__main__.py"


def called(path, root):
    """Les modules nommés par ce fichier, du plus long au plus court : « from a.b import c » nomme peut-être a.b.c."""
    package = path.relative_to(root).parts[:-1]
    for node in ast.walk(ast.parse(path.read_bytes(), str(path))):
        if isinstance(node, ast.Import):
            yield from (tuple(a.name.split(".")) for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = package[:len(package) - node.level + 1] if node.level else ()
            base += tuple((node.module or "").split(".")) if node.module else ()
            yield base
            yield from (base + (a.name,) for a in node.names)


def needs(start=START, root=ROOT):
    todo, seen = [root / start], set()
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        for name in called(path, root):
            # Importer a.b.c lit d'abord a/__init__.py, puis a/b/__init__.py.
            for n in range(1, len(name) + 1):
                here = root.joinpath(*name[:n])
                todo += [p for p in (here / "__init__.py", here.with_suffix(".py")) if p.is_file()]
    for path in list(seen):
        seen |= {d / "__init__.py" for d in path.parents if d != root and root in d.parents and (d / "__init__.py").is_file()}
    return sorted(str(p.relative_to(root)) for p in seen)


if __name__ == "__main__":
    print("\n".join(needs()))
