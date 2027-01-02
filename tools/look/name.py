"""Pseudo d'un personnage : mise au propre et règles. Référence de `native/look/name`, bibliothèque standard seulement.

Ce sont les règles du serveur, qui les refait toujours : l'écran s'en sert pour répondre pendant la frappe, sans attendre le réseau.
Le serveur seul sait si un nom est pris, réservé ou refusé.

    python -m tools.look.name cases         écrit tests/look/names.json, rejoué par le C++
"""
from __future__ import annotations

import json
import random
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "tests" / "look" / "names.json"
LOW, HIGH = 3, 20
SPACES = "\t\n\v\f\r \u0085\u00a0\u1680" + "".join(map(chr, range(0x2000, 0x200B))) + "\u2028\u2029\u202f\u205f\u3000"


def letter(c: str) -> bool:
    return "A" <= c <= "Z" or "a" <= c <= "z" or ("\u00c0" <= c <= "\u017f" and c not in "×÷ŉ")


def tidy(name: str) -> str:
    """La forme retenue, celle que tout le monde verra."""
    name = unicodedata.normalize("NFC", name)
    name = " ".join("".join(" " if c in SPACES else c for c in name).split(" ")).strip()
    while "  " in name:
        name = name.replace("  ", " ")
    first = name[:1].upper()
    return ((first if len(first) == 1 else name[:1]) + name[1:]).replace("’", "'").replace("Ð", "Đ")


def flaw(name: str) -> str:
    """Ce qui empêche un nom déjà mis au propre, ou rien. Du plus gênant au moins gênant pendant la frappe."""
    if any(not letter(c) and c not in "0123456789 '-" for c in name):
        return "sign"
    if name and not letter(name[0]):
        return "first"
    if any(a in " '-" and b in " '-" for a, b in zip(name, name[1:])):
        return "twice"
    if len(name) > HIGH:
        return "long"
    if len(name) < LOW:
        return "short"
    if name[-1] in " '-":
        return "end"
    return "letters" if sum(map(letter, name)) < 3 else ""


def skeleton(name: str) -> str:
    """Deux noms trop proches ont le même squelette : accents, majuscules, séparateurs et signes qui se confondent n'y sont plus."""
    out = ""
    for c in unicodedata.normalize("NFD", name.lower()):
        if not unicodedata.combining(c) and c not in " '-":
            out += {"æ": "ae", "œ": "oe", "ß": "ss", "ĳ": "ij", "ø": "o", "ł": "l", "đ": "d", "ð": "d", "ħ": "h", "ŧ": "t", "þ": "th", "ŋ": "n", "ĸ": "k", "ı": "i", "ſ": "s", "ŀ": "l"}.get(c, c)
    out = out.replace("rn", "m").replace("vv", "w")
    return out.translate(str.maketrans("01l5", "oiis"))


def cases(seed: int = 7, count: int = 400) -> list[dict]:
    dice = random.Random(seed)
    names = ["", " ", "A", "Ab", "Abc", "abc", "  nérissane  ", "Ne\u0301rissane", "N\u0065\u0301r", "É", "é", "éa", "Éa1", "a12", "ab1", "abc1", "1abc", "'abc", "-abc", "L’Arpente", "L'Arpente",
             "Anne-Lise", "Anne--Lise", "Anne- Lise", "Anne  Lise", "Anne\u00a0Lise", "Anne\u202fLise", "Anne\tLise", "Lise-", "Lise'", "Lise ", "Ðorian", "ðorian", "đorian", "ßel", "Straße", "ŉabc", "ab×c", "ab÷c",
             "Abcdefghijklmnopqrst", "Abcdefghijklmnopqrstu", "Abcdefghijklmnopqrs-", "е́лена", "Лена", "Abc!", "Abc.", "Ab_c", "Ab😀c", "Abc\u200b", "\u212bsa", "\u212ael", "a\u0323bc", "a\u0301\u0301bc", "c\u0327\u0301ab", "ĳsbrand",
             "ſelen", "ÿsa", "ıris", "ŀuna", "Œdile", "Rnara", "Mara", "Vvill", "Will", "Il1", "Ili", "S0rn", "5orn", "Łódź", "Łódz", "æon", "aeon", "\ufffd", "a\u0000bc", "Abc\u0301", "Z\u030cofi", "o\u0308pal", "u\u030bna", "a\u030aland"]
    signs = "abcdefghijklmnoprstuvz" * 3 + "ABCDEZ" + "éèêëàâçîïôûüÿœæñøłđ" + " '-’\u00a0" * 3 + "0159" + "\u0301\u0308\u0327" + "!_×я😀"
    names += ["".join(dice.choice(signs) for _ in range(dice.randint(1, 23))) for _ in range(count)]
    rows = []
    for name in names:
        clean = tidy(name)
        rows.append({"name": name, "tidy": clean, "flaw": flaw(clean), "skeleton": "" if flaw(clean) else skeleton(clean)})
    return rows


def main() -> None:
    if sys.argv[1:] != ["cases"]:
        sys.exit(__doc__)
    CASES.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in cases()) + "\n]\n", "utf-8")
    print(f"{CASES.relative_to(ROOT)} écrit")


if __name__ == "__main__":
    main()
