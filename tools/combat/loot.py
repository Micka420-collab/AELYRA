"""Butin personnel tiré par le serveur, en mémoire uniquement."""
from .dice import Dice
from .reference import RuleError


class LootLedger:
    """Un tirage par joueur et par créature vaincue, jamais deux.

    `pity` compte les échecs du palier protégé : après N échecs, le tirage
    suivant est garanti. Le compteur revient à zéro à chaque réussite.

    Avec des `Dice`, le butin dépend de la rencontre et de la personne, jamais du
    moment : perdre exprès, attendre ou cueillir avant n'y change rien. Un simple
    générateur suffit aux simulations.
    """

    def __init__(self, ref, rng):
        self.ref, self.rng = ref, rng
        self.claims, self.failures = {}, {}
        self.assign = dict.__setitem__             # remplacé par World.assign : une opération annulée rend le butin

    @staticmethod
    def _pick(rng, entries):
        total = sum(e["weight"] for e in entries)
        mark = rng.next() * total
        for e in entries:
            mark -= e["weight"]
            if mark < 0:
                return e
        return entries[-1]

    def _usable(self, item_id, class_id):
        row = self.ref.equipment.get(item_id)
        return row is None or row["class_id"] in (None, class_id)

    def bonus(self, creature_id, variant="base", age="adult"):
        """Ce que l'apparence et l'âge changent au butin et à l'or, ou None si cette créature n'existe pas."""
        fight, old = self.ref.creature_combat.get(creature_id), self.ref.ages.get(age)
        if fight is None or old is None or fight["boss"] and age != "adult":
            return None
        look = next((v["loot_mult"] for v in fight["variants"] if v["id"] == variant), 1 if variant == "base" else None)
        return None if look is None else (look * old["loot_mult"], old["gold_mult"])

    def claim(self, instance, character, creature_id, class_id, loot_mult=1.0, gold_mult=1.0):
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
        rng = self.rng.at("loot|%r" % (key,)) if isinstance(self.rng, Dice) else self.rng
        gold = int((table["gold_min"] + int(rng.next() * (table["gold_max"] - table["gold_min"] + 1))) * gold_mult + .5)
        found, pity = [], table.get("pity")
        smart = self.ref.raw["loot_tables"]["rules"]["smart_loot_own_class"]
        for roll in table["rolls"]:
            guarded = bool(pity) and pity["roll_id"] == roll["id"]
            missed = self.failures.get((character, table["id"]), 0)
            # La variante rare change les chances, jamais au-delà d'un tirage par ligne.
            hit = rng.next() < min(1.0, roll["chance"] * loot_mult) or (guarded and missed >= pity["after_failures"])
            if guarded:
                self.assign(self.failures, (character, table["id"]), 0 if hit else missed + 1)
            if not hit:
                continue
            entries = roll["entries"]
            if rng.next() < smart:
                entries = [e for e in entries if self._usable(e["item_id"], class_id)] or entries
            e = self._pick(rng, entries)
            qty = e["min_qty"] + int(rng.next() * (e["max_qty"] - e["min_qty"] + 1))
            found.append((e["item_id"], qty))
        self.assign(self.claims, key, (creature_id, (gold, tuple(found))))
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


def pick_age(ref, rng, creature_id, level=None, weights=None):
    """Âge d'une créature sauvage. Un boss est toujours adulte, et rien de trop gros n'attaque une personne qui débute.
    `weights` : {âge: poids}, pour la nuit ou un lieu ; un âge absent garde le sien, et un poids nul l'écarte."""
    row, fight = ref.creatures[creature_id], ref.creature_combat.get(creature_id)
    if row["disposition"] == "boss" or fight and fight["boss"]:
        return "adult"
    shy = row["disposition"] != "hostile"
    rows = [a for a in ref.ages.values() if shy or (level or row["level"]) >= a["hostile_from_level"]]
    part = [(weights or {}).get(a["id"], a["weight"]) for a in rows]
    mark = rng.next() * sum(part)
    for a, weight in zip(rows, part):
        mark -= weight
        if mark < 0:
            return a["id"]
    return "adult"
