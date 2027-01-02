"""Règles de construction : classes, rangs, mutations et équipement.

Aucune dépendance à Unreal ni au disque, sauf `Reference.load`. Les données
viennent de design/data et ne sont jamais modifiées après lecture.
"""
import copy

from . import temper

# Champs qui grandissent avec le rang d'une technique.
SCALED = ("pct", "damage_pct", "heal_pct")
SCALED_STATUS = ("bleed", "rot", "burn", "regen")
TABLES = ("items", "abilities", "creatures", "classes", "equipment", "creature_combat",
          "loot_tables", "dungeons", "recipes", "talents")
SLOTS = ("weapon", "chest", "feet", "offhand")


class RuleError(ValueError):
    """Demande refusée : la construction demandée n'est pas permise."""


def _effect(effects, key):
    for row in effects:
        if key in (row.get("status") if row["type"] == "status" else None, row["type"]):
            return row
    raise RuleError("Effet absent : " + key)


def apply_mods(ability, mods):
    """Applique une liste {path, op, value} sur une copie de la technique."""
    out = copy.deepcopy(ability)
    for mod in mods:
        path, op, value = mod["path"].split("."), mod["op"], copy.deepcopy(mod["value"])
        if op == "append":
            if path != ["effects"]:
                raise RuleError("append ne vise que effects")
            out["effects"].append(value)
            continue
        if path[0] == "effects":
            if len(path) != 3:
                raise RuleError("Chemin d'effet invalide : " + mod["path"])
            holder, field = _effect(out["effects"], path[1]), path[2]
        elif len(path) == 2:
            holder, field = out[path[0]], path[1]
        else:
            holder, field = out, path[0]
        if op == "set":
            holder[field] = value
        elif field not in holder:
            raise RuleError("Champ absent : " + mod["path"])
        elif op == "mul":
            holder[field] = holder[field] * value
        elif op == "add":
            holder[field] = holder[field] + value
        else:
            raise RuleError("Opération inconnue : " + str(op))
    return out


def scale(ability, factor):
    out = copy.deepcopy(ability)
    out["power_pct"] = out["power_pct"] * factor
    for row in out["effects"]:
        for field in SCALED:
            if field in row:
                row[field] = row[field] * factor
        if row["type"] == "status" and row["status"] in SCALED_STATUS:
            row["value"] = row["value"] * factor
    return out


class Reference:
    def __init__(self, tables, combat):
        self.combat = combat
        self.raw = tables
        for name in TABLES:
            rows = tables[name]["records"]
            index = {r["id"]: r for r in rows}
            if len(index) != len(rows):
                raise RuleError(name + " : identifiant en double")
            setattr(self, name, index)
        from .talents import Trame                  # ici, car talents.py a lui-même besoin de ce module
        self.trame = Trame(tables["talents"])
        self.voies = {v["id"]: v for v in tables["classes"]["voies"]}
        self.ages = {a["id"]: a for a in tables["creature_combat"]["ages"]["records"]}
        self.loot_by_creature = {r["creature_id"]: r for r in self.loot_tables.values()}

    @classmethod
    def load(cls, folder=None):
        import json
        from pathlib import Path
        base = Path(folder) if folder else Path(__file__).resolve().parents[2] / "design" / "data"

        def read(name):
            return json.loads((base / (name + ".json")).read_text(encoding="utf-8"))
        return cls({n: read(n) for n in TABLES}, read("combat"))

    # -- progression -------------------------------------------------------
    def curve(self, level):
        return 1 + self.combat["base"]["level_growth"] * (level - 1)

    def answer(self, level):
        """Ce que les créatures gagnent parce que les personnages ont une Trame : rien au début, puis un peu par niveau."""
        rule = self.combat["answer"]
        more = max(0, level - rule["after_level"])
        return 1 + rule["hp_per_level"] * more, 1 + rule["power_per_level"] * more

    def points(self, level):
        return self.combat["ranks"]["points_per_level"] * (level - 1)

    def spent(self, ranks):
        cost = self.combat["ranks"]["point_cost"]
        return sum(sum(cost[:r]) for r in ranks.values())

    def ability(self, ability_id, rank=1, mutation=None, extra=()):
        """Technique au rang demandé, avec sa mutation et l'effet d'une arme légendaire."""
        raw, rules = self.abilities[ability_id], self.combat["ranks"]
        if type(rank) is not int or not 1 <= rank <= rules["max"]:
            raise RuleError("Rang invalide")
        out = scale(raw, 1 + rules["power_per_rank"] * (rank - 1))
        if mutation is not None:
            if rank < rules["mutation_ranks"][0]:
                raise RuleError("La mutation demande le rang %d" % rules["mutation_ranks"][0])
            row = next((m for m in raw["mutations"] if m["id"] == mutation), None)
            if row is None:
                raise RuleError("Mutation inconnue")
            out = apply_mods(out, row["mods"])
        return apply_mods(out, extra)

    # -- donjons -----------------------------------------------------------
    def versions(self, dungeon_id):
        """Issue d'un choix de serveur -> rencontres et fin du donjon. Une seule version, nommée None, si le donjon ne dépend de rien."""
        d = self.dungeons[dungeon_id]
        main, by = {k: d[k] for k in ("encounters", "boss_outcome", "boss_outcome_text")}, d.get("versions")
        return {by["default"]: main, **by["others"]} if by else {None: main}

    def encounters(self, dungeon_id, outcome=None):
        rows = self.versions(dungeon_id)
        by = self.dungeons[dungeon_id].get("versions")
        key = (outcome or by["default"]) if by else None
        if key not in rows:
            raise RuleError("Version de donjon inconnue")
        return rows[key]["encounters"]

    # -- personnage --------------------------------------------------------
    def group_scaling(self, dungeon_id, size):
        """Vie et puissance des créatures selon la taille du groupe à l'entrée : dernière ligne atteinte."""
        rows = self.combat["group_scaling"][self.dungeons[dungeon_id]["scaling"]["table"]]
        row = next((r for r in reversed(rows) if r["size"] <= size), rows[0])
        return row["hp"], row["power"]

    def starter_gear(self, class_id):
        return {"weapon": self.classes[class_id]["starter_weapon"], "chest": "travel_cloak", "feet": "woven_boots"}

    def character(self, class_id, voie=None, level=1, gear=None, ranks=None, mutations=None, talents=None):
        """Valide une construction et rend ses statistiques. Lève RuleError si elle triche."""
        if class_id not in self.classes:
            raise RuleError("Classe inconnue")
        if voie is not None and voie not in self.voies:
            raise RuleError("Voie inconnue")
        base = self.combat["base"]
        if type(level) is not int or not 1 <= level <= base["level_max"]:
            raise RuleError("Niveau invalide")
        from .talents import dress, technique
        cls = self.classes[class_id]
        gear = dict(self.starter_gear(class_id) if gear is None else gear)
        ranks, mutations = dict(ranks or {}), dict(mutations or {})
        eq = self.raw["equipment"]
        weapon_part, armor_part, extra = 0.0, 0.0, {}
        for slot, item_id in gear.items():
            base_id, tier = temper.split(item_id)
            row = self.equipment.get(base_id)
            if slot not in SLOTS or row is None or row["slot"] != slot or tier > temper.most(eq["temper"], self.items[base_id]):
                raise RuleError("Emplacement invalide : " + str(item_id))
            if row["class_id"] not in (None, class_id):
                raise RuleError("Cette pièce appartient à une autre classe")
            item = self.items[base_id]
            if item["min_level"] > level:
                raise RuleError("Niveau insuffisant pour " + item["name"])
            value = self.curve(row["item_level"]) * eq["rarity_mult"][item["rarity"]] * eq["slot_weight"][slot] * temper.gain(eq["temper"], tier)
            if slot == "weapon":
                weapon_part = value
            else:
                armor_part += value
            if "legendary_effect" in row:
                extra[row["legendary_effect"]["ability_id"]] = row["legendary_effect"]["mods"]
        if "weapon" not in gear:
            raise RuleError("Une arme de classe est nécessaire")
        if not set(ranks) <= set(cls["abilities"]) or not set(mutations) <= set(cls["abilities"]):
            raise RuleError("Technique d'une autre classe")
        woven = None
        if talents is not None:
            sewn = self.trame.decode(class_id, talents)
            self.trame.check(class_id, level, sewn)
            woven = self.trame.weave(class_id, sewn)
        abilities = {}
        for ability_id in cls["abilities"]:
            if self.abilities[ability_id]["min_level"] > level:
                if ability_id in ranks or ability_id in mutations:
                    raise RuleError("Technique pas encore apprise")
                continue
            abilities[ability_id] = self.ability(ability_id, ranks.get(ability_id, 1),
                                                 mutations.get(ability_id), extra.get(ability_id, ()))
            if woven:
                abilities[ability_id] = technique(abilities[ability_id], woven)
        if self.spent(ranks) > self.points(level):
            raise RuleError("Points de technique insuffisants")
        own = self.curve(level)
        speed = cls["speed_mps"]
        if voie is not None:
            v = self.voies[voie]
            speed *= v["speed_mult"]
            abilities[v["x"]["id"]], abilities[v["l"]["id"]] = copy.deepcopy(v["x"]), copy.deepcopy(v["l"])
        share_p, share_h = base["own_share_power"], base["own_share_hp"]
        sheet = {
            "class_id": class_id, "voie": voie, "level": level, "learned": {"ranks": ranks, "mutations": mutations},
            "hp": base["hp"] * cls["hp_mult"] * (share_h * own + (1 - share_h) * armor_part),
            "power": base["power"] * cls["power_mult"] * (share_p * own + (1 - share_p) * weapon_part),
            "armor": cls["armor"], "speed": speed, "endurance_max": self.combat["endurance"]["max"], "gauge_max": cls["gauge"]["max"],
            "protection": cls["roles"][0] == "protection", "sturdy": "protection" in cls["roles"], "abilities": abilities,
        }
        return dress(sheet, woven) if woven else sheet

    def creature(self, creature_id, variant="base", level=None, hp_mult=1.0, power_mult=1.0, age="adult"):
        row, fight = self.creatures[creature_id], self.creature_combat.get(creature_id)
        if fight is None:
            raise RuleError("Créature sans fiche de combat")
        found = next((v for v in fight["variants"] if v["id"] == variant), None)
        if found is None and variant != "base":
            raise RuleError("Variante inconnue")
        old = self.ages.get(age)
        if old is None or fight["boss"] and age != "adult":
            raise RuleError("Âge inconnu")
        size, level = old["size"], max(1, (level or row["level"]) + old["level"])
        v = found or {"hp_mult": 1, "power_mult": 1, "speed_mult": 1, "name": row["name"]}
        grow = self.curve(level)
        tougher, stronger = self.answer(level)
        trait = fight.get("trait")
        if trait and "ratio" in trait:
            trait = {**trait, "ratio": trait["ratio"] * power_mult}      # le mode récit adoucit aussi l'écho
        return {
            "creature_id": creature_id, "variant": variant, "age": age, "size": size, "name": old["name"].format(name=v["name"]), "level": level,
            "hp": fight["hp"] * grow * v["hp_mult"] * old["hp_mult"] * hp_mult * tougher,
            "power": fight["power"] * grow * v["power_mult"] * old["power_mult"] * power_mult * stronger,
            "armor": fight["armor"], "speed": fight["speed_mps"] * v["speed_mult"] * old["speed_mult"], "radius": fight["radius_m"] * size,
            "poise_max": fight["poise_max"] * old["poise_mult"], "aggro": fight["aggro_m"], "leash": fight["leash_m"],
            "boss": fight["boss"], "enrage": fight["enrage"], "affinity_taken": fight["affinity_taken"], "phases": fight["phases"], "trait": trait,
            "neutral": row["disposition"] == "neutral",
            "abilities": {a["id"]: self._sized(a, size, old["cast_mult"]) for a in fight["attacks"]},
        }

    def _sized(self, attack, size, cast):
        """Un coup à la mesure de la créature : portée de corps à corps, largeur et rayon au sol, temps de préparation."""
        out = copy.deepcopy(attack)
        out["cast_s"] *= cast
        if out["range_m"] <= self.raw["creature_combat"]["ages"]["melee_m"]:
            out["range_m"] *= size
        for key in ("width_m", "radius_m"):
            if key in out["shape"]:
                out["shape"][key] *= size
        return out
