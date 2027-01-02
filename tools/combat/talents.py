"""La Trame : l'arbre de compétences de chaque classe.

Un personnage gagne un point par niveau et le place hors combat. Ces points ne
sont pas des objets : ils ne tombent pas, ne se vendent pas et ne s'achètent
pas. Un arbre tient dans un patron, une courte suite de chiffres : un rang par
point, dans l'ordre du fichier. C'est la seule forme qu'un client envoie, et le
serveur la relit en entier à chaque fois.

Les données sont dans design/data/talents.json. Trois règles les gardent
lisibles : aucun point ne dépend de la chance, aucun point n'en réveille un
autre, et le texte d'un point est écrit à partir de ses effets, jamais à la
main. Les textes et le contrôle des données sont dans tools/combat/trame.py ;
native/combat/talents.cpp porte ce fichier-ci en C++.
"""
import math

from .reference import RuleError, apply_mods

DIGITS = "0123456789"
KINDS = ("stitch", "motif", "seam", "master")

SHEET = ("hp", "power", "speed", "armor", "endurance_max")      # fiche du personnage : les trois premiers en part, les deux autres en plus
CRAFT = ("healing", "shielding", "poise", "lasting")            # toutes les techniques de la classe
FIGHT = ("endurance_regen", "dodge_cost", "dodge_window", "crit_chance", "crit_power", "perfect_window",
         "threat", "control_taken", "accord", "overflow")       # lues pendant le combat
STATS = SHEET + CRAFT + FIGHT
SIDES = ("dealt", "taken", "mended")
WHENS = ("shielded", "full", "echo", "other_low", "other_far", "other_status")
MOMENTS = ("dodge", "evade", "perfect", "strike", "chain", "spend", "use", "interrupt", "stagger", "kill",
           "crit", "struck", "low", "broken", "mend", "loss")
DEEDS = {"gauge": {"value"}, "endurance": {"value"}, "cooldown": {"ability", "seconds"},
         "damage": {"to", "pct"}, "heal": {"to", "pct"}, "shield": {"to", "pct", "duration_s"},
         "poise": {"to", "value"}, "status": {"to", "status", "value", "duration_s"},
         "zone": {"to", "radius_m", "duration_s", "tick_s", "damage_pct", "heal_pct"}}
SPOTS = ("self", "other", "allies", "weakest", "foes", "around")
WIDE = ("allies", "weakest", "foes", "around")                  # ces destinataires demandent un rayon
WASTING = ("bleed", "rot", "burn")
READY_S = 99                                                    # une remise aussi longue rend la technique prête


class Trame:
    """Les cinq arbres et leurs règles. Aucun état de joueur ici : un patron entre, une réponse sort."""

    def __init__(self, table):
        self.rules = table["rules"]
        self.trees = {tree["class_id"]: tree for tree in table["records"]}
        if len(self.trees) != len(table["records"]):
            raise RuleError("Deux arbres pour une même classe")

    # -- patrons -----------------------------------------------------------
    def tree(self, class_id):
        if class_id not in self.trees:
            raise RuleError("Classe sans Trame")
        return self.trees[class_id]

    def points(self, level):
        """Points gagnés à ce niveau. Le niveau suffit à les recompter : rien d'autre ne les donne ni ne les reprend."""
        return self.rules["points_per_level"] * (level - 1)

    def decode(self, class_id, code):
        """Patron écrit -> un rang par point de l'arbre. Refuse tout ce qui n'est pas un chiffre simple."""
        nodes = self.tree(class_id)["nodes"]
        if type(code) is not str or len(code) > len(nodes) or any(c not in DIGITS for c in code):
            raise RuleError("Patron illisible")
        ranks = [DIGITS.index(c) for c in code] + [0] * (len(nodes) - len(code))
        if any(rank > self.rules["ranks"][node["kind"]] for node, rank in zip(nodes, ranks)):
            raise RuleError("Rang trop haut")
        return ranks

    def encode(self, class_id, ranks):
        """Un rang par point -> patron, sans les zéros de la fin. Accepte aussi {identifiant: rang}."""
        nodes = self.tree(class_id)["nodes"]
        if isinstance(ranks, dict):
            if not set(ranks) <= {n["id"] for n in nodes}:
                raise RuleError("Point d’une autre classe")
            ranks = [ranks.get(n["id"], 0) for n in nodes]
        return "".join(DIGITS[r] for r in ranks).rstrip("0")

    def spent(self, class_id, ranks):
        """Points posés dans chaque branche. Les coutures relient deux branches et ne comptent dans aucune."""
        out = {b["id"]: 0 for b in self.tree(class_id)["branches"]}
        for node, rank in zip(self.tree(class_id)["nodes"], ranks):
            if node["kind"] != "seam":
                out[node["branch"]] += rank
        return out

    def check(self, class_id, level, ranks):
        """Lève RuleError si ce patron n'est pas permis à ce niveau. Le même arbre passe dans n'importe quel ordre de pose."""
        nodes, rules = self.tree(class_id)["nodes"], self.rules
        if sum(ranks) > self.points(level):
            raise RuleError("Points insuffisants")
        if sum(rank for node, rank in zip(nodes, ranks) if node["kind"] == "master") > rules["masters_max"]:
            raise RuleError("Un seul maître-point à la fois")
        spent = self.spent(class_id, ranks)
        for node, rank in zip(nodes, ranks):
            if not rank:
                continue
            seam = node["kind"] == "seam"
            gate = rules["seam"] if seam else rules["strata"][node["stratum"] - 1]
            if level < gate["level"]:
                raise RuleError("Ce point s’ouvre au niveau %d" % gate["level"])
            if seam:
                held = min(spent[b] for b in node["between"])
            else:   # seuls comptent les points des étages d'avant : un étage ne s'ouvre jamais lui-même
                held = sum(r for n, r in zip(nodes, ranks) if n["kind"] != "seam" and n["branch"] == node["branch"] and n["stratum"] < node["stratum"])
            if held < gate["spent"]:
                raise RuleError("Il faut d’abord %d points dans %s" % (gate["spent"], "chacune des deux branches" if seam else "cette branche"))

    def follow(self, class_id, pattern_id, level):
        """Patron conseillé, rempli jusqu'au niveau demandé."""
        tree = self.tree(class_id)
        row = next((p for p in tree["patterns"] if p["id"] == pattern_id), None)
        if row is None:
            raise RuleError("Patron conseillé inconnu")
        ranks = {}
        for node_id in row["path"][:self.points(level)]:
            ranks[node_id] = ranks.get(node_id, 0) + 1
        return self.encode(class_id, ranks)

    def restore(self, class_id, level, version, code):
        """Relit un patron gardé d'une ancienne partie. S'il ne tient plus, tous les points sont rendus : jamais moins."""
        if version == self.tree(class_id)["version"]:
            try:
                ranks = self.decode(class_id, code)
                self.check(class_id, level, ranks)
                return self.encode(class_id, ranks), False
            except RuleError:
                pass
        return "", bool(code)

    # -- effets ------------------------------------------------------------
    def weave(self, class_id, ranks):
        """Réunit les effets des points posés. Rend None quand rien n'est posé : le combat est alors celui d'avant la Trame."""
        if not any(ranks):
            return None
        out = {"code": self.encode(class_id, ranks), "stats": {}, "dealt": [], "taken": [], "mended": [], "on": {}, "mods": {}}
        for node, rank in zip(self.tree(class_id)["nodes"], ranks):
            for e in node["effects"] if rank else ():
                kind = e["type"]
                if kind == "stat":
                    out["stats"][e["stat"]] = out["stats"].get(e["stat"], 0.0) + e["value"] * rank
                elif kind == "mod":
                    row = {"path": e["path"], "op": e["op"], "value": e["value"]}
                    if e["op"] == "pct":
                        row.update(op="mul", value=1 + e["value"] * rank)
                    elif e["op"] == "add":
                        row["value"] = e["value"] * rank
                    out["mods"].setdefault(e["ability"], []).append(row)
                elif kind in SIDES:
                    out[kind].append({"when": e["when"], "status": e.get("status"), "value": e["value"] * rank})
                else:
                    for moment in e["moments"]:
                        out["on"].setdefault(moment, []).append({"id": node["id"], "ability": e.get("ability"), "when": e.get("when"), "status": e.get("status"),
                                                                 "each": e.get("each", 1), "every_s": e["every_s"], "do": e["do"]})
        return out


def craft(ability, stats):
    """Soins, boucliers, ébranlement et dégâts qui durent : le même gain sur toutes les techniques de la classe."""
    heal, ward, poise, lasting = (1 + stats.get(name, 0.0) for name in CRAFT)
    ability["poise"] = ability["poise"] * poise
    for e in ability["effects"]:
        if e["type"] in ("heal", "group_heal"):
            e["pct"] = e["pct"] * heal
        elif e["type"] == "zone":
            e["heal_pct"] = e["heal_pct"] * heal
        elif e["type"] == "shield":
            e["pct"] = e["pct"] * ward
        elif e["type"] == "status" and e["status"] == "regen":
            e["value"] = e["value"] * heal
        elif e["type"] == "status" and e["status"] in WASTING:
            e["value"] = e["value"] * lasting
    return ability


def technique(ability, woven):
    """Technique d'une personne : ses rangs, sa mutation et son arme d'abord, la Trame ensuite."""
    return craft(apply_mods(ability, woven["mods"].get(ability["id"], ())), woven["stats"])


def dress(sheet, woven):
    """Ajoute la Trame à une fiche déjà calculée."""
    stats = woven["stats"]
    for name in SHEET:
        gain = stats.get(name, 0.0)
        sheet[name] = sheet[name] + gain if name in ("armor", "endurance_max") else sheet[name] * (1 + gain)
    sheet["talents"] = {k: woven[k] for k in ("code", "stats", "dealt", "taken", "mended", "on")}
    return sheet


class Sewing:
    """Ce que la Trame change pendant un combat. `Combat` en hérite et l'appelle en une ligne à chaque moment.

    Une unité sans Trame ne passe par aucune de ces règles : ni son résultat ni le tirage ne bougent.
    """
    sewing = False              # vrai pendant qu'un point agit : il n'en réveille pas d'autre

    def _stat(self, unit, name):
        return unit.trame["stats"].get(name, 0.0) if unit.trame else 0.0

    def _holds(self, unit, other, row):
        """Condition d'un point. `other` est la cible, l'attaquant ou l'allié du moment."""
        when = row["when"]
        if when is None:
            return True
        rules = self.loom
        if when == "shielded":
            return unit.shield > 0 and unit.shield_until > self.now
        if when == "full":
            return unit.gauge >= unit.stats.get("gauge_max", 0)
        if when == "echo":
            return any(u.alive and u.owner == unit.uid for u in self.units.values())
        if other is None:
            return False
        if when == "other_low":
            return other.hp <= rules["low"] * other.hp_max
        if when == "other_far":
            return math.sqrt((unit.x - other.x) ** 2 + (unit.y - other.y) ** 2) >= rules["far_m"]
        return other.has(row["status"])

    def _sum(self, unit, other, side):
        """Somme des gains de ce côté dont la condition est remplie, sous le plafond des règles."""
        total = 0.0
        for row in unit.trame[side] if unit.trame else ():
            if self._holds(unit, other, row):
                total += row["value"]
        return min(self.loom["caps"][side], total)

    def _woven(self, unit, t, versus):
        """Dégâts : ce que gagne celui qui frappe, ce qu'évite celui qui reçoit. Entre joueurs, une part seulement."""
        share = self.loom["versus_share"] if versus else 1
        return (1 + share * self._sum(unit, t, "dealt")) * (1 - share * self._sum(t, unit, "taken"))

    def _fire(self, unit, moment, other=None, ability=None):
        """Un moment du combat réveille les points qui l'attendent."""
        if self.sewing or unit is None or not unit.alive or not unit.trame:
            return
        self.sewing = True
        for row in unit.trame["on"].get(moment, ()):
            if row["ability"] not in (None, ability) or self.now < unit.cooldowns.get(row["id"], 0) - 1e-9 or not self._holds(unit, other, row):
                continue
            unit.counts[row["id"]] = unit.counts.get(row["id"], 0) + 1
            if unit.counts[row["id"]] < row["each"]:
                continue
            unit.counts[row["id"]] = 0
            unit.cooldowns[row["id"]] = self.now + row["every_s"]      # avec les recharges des techniques : rien ne l'efface non plus
            self.emit("stitch", uid=unit.uid, node=row["id"])
            for e in row["do"]:
                if unit.alive:                  # un coup rendu peut faire tomber son auteur avant la suite
                    self._deed(unit, other, e, row["id"])
        self.sewing = False

    def _whom(self, unit, other, e):
        to = e["to"]
        if to == "self":
            return [unit]
        if to == "other":
            return [other] if other is not None and other.alive else []
        if to in ("allies", "weakest"):
            near = [u for u in self.allies(unit) if u.kind == "player" and self._within(unit, u, e["radius_m"])]
            return near if to == "allies" else [min(near, key=lambda u: (u.hp / u.hp_max, u.uid))]
        spot = unit if to == "foes" else other
        return [f for f in self.foes(unit) if self._within(spot, f, e["radius_m"] + f.radius) and self._clear(spot.x, spot.y, unit, f)] if spot else []

    @staticmethod
    def _within(a, b, reach):
        return math.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2) <= reach

    def _deed(self, unit, other, e, node_id):
        kind = e["type"]
        if kind == "gauge":
            unit.gauge = min(unit.stats.get("gauge_max", 0), unit.gauge + e["value"])
        elif kind == "endurance":
            unit.endurance = min(unit.stats["endurance_max"], unit.endurance + e["value"])
        elif kind == "cooldown":
            for ability_id in unit.stats["abilities"]:
                if e["ability"] in (None, ability_id) and unit.cooldowns.get(ability_id, 0) > self.now:
                    unit.cooldowns[ability_id] = max(self.now, unit.cooldowns[ability_id] - e["seconds"])
        elif kind == "zone":
            spot = other if e["to"] == "other" and other is not None else unit
            self.zones.append({"x": spot.x, "y": spot.y, "r": e["radius_m"], "until": self.now + e["duration_s"], "next": self.now + e["tick_s"],
                               "source": unit.uid, "follow": False, "e": e, "affinity": None})
        else:
            for t in self._whom(unit, other, e):
                if kind == "damage":
                    self._damage(unit, t, unit.power * e["pct"] / 100, e.get("affinity"), via=node_id)
                elif kind == "poise":
                    self._poise(t, e["value"])
                elif kind == "status":
                    self._status(unit, t, e["status"], e["value"] * self._fair(t), e["duration_s"])
                elif kind == "heal":
                    self._heal(unit, t, unit.power * e["pct"] / 100 * self._fair(t))
                else:
                    self._ward(t, unit.power * e["pct"] / 100 * self._fair(t) * self._recovery(t), e["duration_s"])

    def _fair(self, t):
        """Entre joueurs, ce que donne un point compte pour une part seulement : les coups y portent déjà moins."""
        return self.loom["versus_share"] if self.now - t.duel_last <= self.c["versus"]["recovery"]["forget_s"] else 1

    def _ward(self, t, amount, duration):
        """Bouclier donné par un point. Un plus faible ne remplace pas un plus fort, et ne le prolonge pas non plus."""
        if t.shield_until <= self.now or amount >= t.shield:
            t.shield, t.shield_until = amount, self.now + duration

    # -- moments appelés par le moteur ---------------------------------------
    def _after(self, unit, action, other, dealt):
        """Une technique vient de partir."""
        if dealt > 0:
            self._fire(unit, "strike", other)
        if action["chained"]:
            self._fire(unit, "chain", other)
        if action["ability"]["gauge_cost"] > 0:
            self._fire(unit, "spend", other)
        self._fire(unit, "use", other, action["id"])

    def _felt(self, unit, t, lost, absorbed, crit, dot):
        """Un coup vient de porter."""
        if crit:
            self._fire(unit, "crit", t)
        if absorbed > 0 and t.shield <= 1e-9:
            self._fire(t, "broken", unit)
        if lost > 0:
            if not dot:
                self._fire(t, "struck", unit)
            if t.hp <= self.loom["low"] * t.hp_max:
                self._fire(t, "low", unit)

    def _fell(self, t, killer):
        """Quelqu'un vient de tomber : un écho manque à son maître, une victoire compte pour son auteur."""
        if t.owner is not None:
            self._fire(self.units.get(t.owner), "loss", t)
        if killer is not None and killer is not t:
            self._fire(self.units.get(killer.owner) or killer, "kill", t)

    def _spill(self, unit, t, over):
        """Soin en trop : une part devient un bouclier, jusqu'à un plafond."""
        ratio = self._stat(unit, "overflow")
        if ratio and over > 0 and t.kind == "player":
            rule = self.loom["overflow"]
            self._ward(t, min(rule["cap"] * t.hp_max, over * ratio), rule["duration_s"])
