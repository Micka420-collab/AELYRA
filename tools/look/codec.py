"""Apparence d'un personnage en quelques octets. Référence de `native/look`, bibliothèque standard seulement.

`design/data/looks.json` dit les réglages. Le premier octet porte la version, puis chaque réglage a le sien, à son rang `place` :
0 « comme à l'origine », n la n-ième valeur ou le n-ième cran. Les zéros de la fin ne s'écrivent pas ; aucun octet : le héros d'origine.

Deux noms commandent. `hero`, le fondateur choisi à la création, pour les pages qui suivent la personne ; `school`, l'école d'arme du
moment, pour la tenue. Changer d'école garde donc le visage, et `reschool` rend la tenue d'origine.

    python -m tools.look.codec cases        écrit tests/look/cases.json, rejoué par le C++ et par le serveur
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "design" / "data" / "looks.json"
CASES = ROOT / "tests" / "look" / "cases.json"
VERSION, PLACES, MAX_BYTES = 1, 62, 64


class Looks:
    def __init__(self, data: dict | None = None):
        data = data or json.loads(DATA.read_text("utf-8"))
        self.data, self.heroes = data, data["heroes"]
        follows = {p["id"]: p["follows"] for p in data["pages"]}
        self.at = {s["place"]: s for s in data["settings"]}
        self.by_id = {s["id"]: s for s in data["settings"]}
        self.outfit = {n for n, s in self.at.items() if follows[s["page"]] == "school"}
        if not all(1 <= n <= PLACES for n in self.at) or len(self.at) != len(data["settings"]):
            raise ValueError("rangs des réglages")

    def owner(self, place: int, hero: str, school: str) -> dict:
        return self.heroes[school if place in self.outfit else hero]

    def count(self, setting: dict) -> int:
        return setting["steps"] if setting["kind"] == "slide" else len(setting["values"])

    def allowed(self, setting: dict, value: int, hero: str, school: str) -> bool:
        """0 est toujours permis. Le reste, dans les bornes et selon qui commande cette page."""
        if value == 0:
            return True
        owner = self.owner(setting["place"], hero, school)
        if not 1 <= value <= self.count(setting) or setting["id"] in owner["without"]:
            return False
        only = owner["only"].get(setting["id"])
        return only is None or setting["values"][value - 1]["id"] in only

    def start(self, setting: dict, hero: str, school: str) -> int:
        """La valeur d'origine, comptée comme dans un octet ; 0 quand elle suit un autre réglage (`like`)."""
        value = self.owner(setting["place"], hero, school)["default"].get(setting["id"])
        if value is None:
            return 0
        return value if setting["kind"] == "slide" else [v["id"] for v in setting["values"]].index(value) + 1

    def valid(self, hero: str, school: str, look: bytes) -> bool:
        if hero not in self.heroes or school not in self.heroes:
            return False
        if not look:
            return True
        if not 2 <= len(look) <= PLACES + 1 or look[0] != VERSION or look[-1] == 0:
            return False
        return all(value == 0 or (place in self.at and self.allowed(self.at[place], value, hero, school)) for place, value in enumerate(look[1:], 1))

    def write(self, hero: str, school: str, chosen: dict[str, int]) -> bytes:
        """Les octets d'un choix {réglage: valeur}. Une valeur d'origine s'écrit 0 : une apparence n'a qu'une écriture."""
        row = bytearray([VERSION] + [0] * PLACES)
        for name, value in chosen.items():
            setting = self.by_id[name]
            if not self.allowed(setting, value, hero, school):
                raise ValueError(f"{name} : {value}")
            row[setting["place"]] = 0 if value == self.start(setting, hero, school) else value
        return self.trim(row)

    def reschool(self, look: bytes) -> bytes:
        """L'école change : la tenue revient à celle d'origine, la personne ne bouge pas."""
        return self.trim(bytearray(0 if place in self.outfit else value for place, value in enumerate(look)))

    @staticmethod
    def trim(row: bytearray) -> bytes:
        while row and (row[-1] == 0 or len(row) == 1):
            row.pop()
        return bytes(row)


def from_hex(text: str) -> bytes | None:
    """Hexadécimal minuscule, sans rien d'autre ; None si ce n'en est pas."""
    if not isinstance(text, str) or len(text) % 2 or len(text) > 2 * MAX_BYTES or set(text) - set("0123456789abcdef"):
        return None
    return bytes.fromhex(text)


def cases(looks: Looks, seed: int = 11, count: int = 220) -> list[dict]:
    """Cas acceptés et refusés, toujours les mêmes : bornes de chaque réglage, puis apparences au hasard abîmées une fois sur deux."""
    dice, names, rows = random.Random(seed), list(looks.heroes), []

    def case(hero, school, look, why):
        rows.append({"why": why, "hero": hero, "school": school, "look": look.hex(), "ok": looks.valid(hero, school, look), "reschool": looks.reschool(look).hex() if looks.valid(hero, school, look) else None})

    def one(place, value):
        return looks.trim(bytearray([VERSION] + [0] * (place - 1) + [value])) if value else bytes([VERSION] + [0] * place)

    for hero in names:
        case(hero, hero, b"", "héros d'origine")
    case("nobody", names[0], b"", "héros inconnu"), case(names[0], "nobody", b"", "école inconnue"), case("", "", b"", "aucun nom")
    first = min(looks.at)
    for look, why in ((bytes([VERSION]), "version seule"), (bytes([0]), "rien qu'un zéro"), (bytes([VERSION + 1, 1]), "version future"), (bytes([0, 1]), "sans version"), (one(first, 0), "zéro final"),
                      (bytes([VERSION] + [0] * PLACES + [1]), "trop long"), (bytes([VERSION] + [0] * 200 + [1]), "beaucoup trop long")):
        case(names[0], names[0], look, why)
    for place in range(1, PLACES + 1):
        if place not in looks.at:
            case(names[0], names[0], one(place, 1), f"rang {place}, libre")
            continue
        setting = looks.at[place]
        most = looks.count(setting)
        for value, why in ((1, "première valeur"), (most, "dernière valeur"), (most + 1, "après la dernière"), (255, "255")):
            if value <= 255:
                case(names[place % len(names)], names[place % len(names)], one(place, value), f"{setting['id']}, {why}")
    for n in range(count):
        hero, school = dice.choice(names), dice.choice(names)
        row = bytearray([VERSION] + [0] * PLACES)
        for setting in dice.sample(list(looks.at.values()), dice.randint(1, len(looks.at))):
            row[setting["place"]] = dice.choice([v for v in range(1, looks.count(setting) + 1) if looks.allowed(setting, v, hero, school)] or [0])
        look = bytearray(looks.trim(row))
        if n % 2 and look:
            look[dice.randrange(len(look))] = dice.randrange(256)
        case(hero, school, bytes(look), "au hasard")
    return rows


def main() -> None:
    if sys.argv[1:] != ["cases"]:
        sys.exit(__doc__)
    CASES.parent.mkdir(parents=True, exist_ok=True)
    CASES.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in cases(Looks())) + "\n]\n", "utf-8")
    print(f"{CASES.relative_to(ROOT)} écrit")


if __name__ == "__main__":
    main()
