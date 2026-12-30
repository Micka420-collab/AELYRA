"""Butin personnel tiré par le serveur, en mémoire uniquement."""
from .reference import RuleError


class LootLedger:
    """Un tirage par joueur et par créature vaincue, jamais deux.

    `pity` compte les échecs du palier protégé : après N échecs, le tirage
    suivant est garanti. Le compteur revient à zéro à chaque réussite.
    """

    def __init__(self, ref, rng):
        self.ref, self.rng = ref, rng
        self.claims, self.failures = {}, {}

    def _pick(self, entries):
        total = sum(e["weight"] for e in entries)
        mark = self.rng.next() * total
        for e in entries:
            mark -= e["weight"]
            if mark < 0:
                return e
        return entries[-1]

    def _usable(self, item_id, class_id):
        row = self.ref.equipment.get(item_id)
        return row is None or row["class_id"] in (None, class_id)

    def claim(self, instance, character, creature_id, class_id, loot_mult=1.0):
        """Rend (or, [(objet, quantité)]). Rejouer la même demande rend le même butin."""
        if class_id not in self.ref.classes:
            raise RuleError("Classe inconnue")
        table = self.ref.loot_by_creature.get(creature_id)
        if table is None:
            raise RuleError("Créature sans butin")
        key = (instance, character)
        if key in self.claims:
            if self.claims[key][0] != creature_id:
                raise RuleError("Instance déjà réclamée pour une autre créature")
            return self.claims[key][1]
        gold = table["gold_min"] + int(self.rng.next() * (table["gold_max"] - table["gold_min"] + 1))
        found, pity = [], table.get("pity")
        smart = self.ref.raw["loot_tables"]["rules"]["smart_loot_own_class"]
        for roll in table["rolls"]:
            guarded = bool(pity) and pity["roll_id"] == roll["id"]
            missed = self.failures.get((character, table["id"]), 0)
            # La variante rare change les chances, jamais au-delà d'un tirage par ligne.
            hit = self.rng.next() < min(1.0, roll["chance"] * loot_mult) or (guarded and missed >= pity["after_failures"])
            if guarded:
                self.failures[(character, table["id"])] = 0 if hit else missed + 1
            if not hit:
                continue
            entries = roll["entries"]
            if self.rng.next() < smart:
                entries = [e for e in entries if self._usable(e["item_id"], class_id)] or entries
            e = self._pick(entries)
            qty = e["min_qty"] + int(self.rng.next() * (e["max_qty"] - e["min_qty"] + 1))
            found.append((e["item_id"], qty))
        self.claims[key] = (creature_id, (gold, tuple(found)))
        return self.claims[key][1]


def pick_variant(ref, rng, creature_id):
    rows = ref.creature_combat[creature_id]["variants"]
    if not rows:
        return "base"
    mark = rng.next() * sum(v["weight"] for v in rows)
    for v in rows:
        mark -= v["weight"]
        if mark < 0:
            return v["id"]
    return rows[0]["id"]
