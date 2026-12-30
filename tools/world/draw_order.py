"""Cherche les tirages au sort dont l'ordre dépend du compilateur.

En C++, l'ordre d'évaluation des arguments d'un appel n'est pas fixé, ni celui des opérandes de « + ».
Deux tirages dans le même appel donnent donc deux mondes différents selon le compilateur : c'est arrivé
entre g++ (serveur) et clang (navigateur). Entre accolades, l'ordre est garanti.

    python -m tools.world.draw_order
"""
from __future__ import annotations

from pathlib import Path
import re

SOURCE = Path(__file__).resolve().parents[2] / "native/world"
DRAW = re.compile(r"\b(?:rng|r|leaf|g\.rng|m\.rng)\.(?:u|range|below|chance|next|normal)\(|\b(?:wander|rubble|pier|slab|wall|courses)\(")
KEYWORDS = {"if", "for", "while", "switch", "return", "sizeof", "do", "else", "case"}
OPEN, CLOSE = "([{", ")]}"


def strip(code: str) -> str:
    """Efface commentaires et chaînes en gardant les numéros de ligne."""
    def blank(m: re.Match) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))
    return re.sub(r"//[^\n]*|/\*.*?\*/|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])'", blank, code, flags=re.S)


def split(text: str, separators: str) -> list[str]:
    """Coupe au premier niveau d'imbrication."""
    parts, depth, start, i = [], 0, 0, 0
    while i < len(text):
        c = text[i]
        if c in OPEN:
            depth += 1
        elif c in CLOSE:
            depth -= 1
        elif depth == 0:
            hit = next((s for s in separators.split() if text.startswith(s, i)), None)
            if hit:
                parts.append(text[start:i])
                i += len(hit)
                start = i
                continue
        i += 1
    parts.append(text[start:])
    return parts


def unordered(expression: str) -> bool:
    """Deux opérandes d'un même calcul tirent-ils au sort ?"""
    for piece in split(expression, "? : && || , ; ="):
        operands = split(piece, "+ - * / % | ^ << >> < >")
        if sum(bool(DRAW.search(o)) for o in operands) > 1:
            return True
    return False


def problems(path: Path) -> list[tuple[int, str]]:
    code = strip(path.read_text("utf-8"))
    found = {}
    stack = []
    for i, c in enumerate(code):
        if c in OPEN:
            stack.append(i)
        elif c in CLOSE and stack:
            start = stack.pop()
            inside = code[start + 1:i]
            line = code.count("\n", 0, start) + 1
            if code[start] != "(" or not DRAW.search(inside):
                continue
            name = re.search(r"([A-Za-z_]\w*)\s*$", code[:start])
            word = name.group(1) if name else ""
            if word not in KEYWORDS and word and sum(bool(DRAW.search(a)) for a in split(inside, ",")) > 1:
                found[line] = code.split("\n")[line - 1].strip()
            elif word not in KEYWORDS and unordered(inside):
                found[line] = code.split("\n")[line - 1].strip()
    # Expressions hors parenthèses : instructions entières.
    offset = 0
    for statement in re.split(r"[;{}]", code):
        if DRAW.search(statement) and unordered(statement):
            line = code.count("\n", 0, offset + len(statement)) + 1
            found.setdefault(line, code.split("\n")[line - 1].strip())
        offset += len(statement) + 1
    return sorted(found.items())


def main() -> int:
    bad = 0
    for path in sorted(SOURCE.glob("*.cpp")) + sorted(SOURCE.glob("*.h")):
        for line, text in problems(path):
            print(f"{path.name}:{line}: {text[:200]}")
            bad += 1
    print("ordre des tirages : " + (f"{bad} ligne(s) à corriger" if bad else "fixé partout"))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
