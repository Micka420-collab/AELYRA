"""Joueurs artificiels pour les simulations.

Ils ne passent que par les intentions du moteur, comme un client. `skill` va de 0
à 1 : part des attaques annoncées qu'ils lisent à temps, et rapidité de leurs
choix. Ce ne sont pas des joueurs réels : leurs résultats comparent des réglages,
ils ne prédisent pas un taux de réussite en jeu.
"""
from .engine import Rng, gap, unit_vector

INTERRUPT = {"blade": "ab_sword_5", "axe": "ab_axe_5", "staff": "ab_staff_5", "necromancer": "ab_bell_5", "bow": "ab_bow_5"}
MELEE = ("blade", "axe")
ROTATION = {
    "blade": ("ab_sword_8", "ab_sword_2", "ab_voie_kwang_l", "ab_sword_4", "ab_sword_6", "ab_sword_1"),
    "axe": ("ab_axe_8", "ab_axe_2", "ab_voie_kwang_l", "ab_axe_4", "ab_axe_6", "ab_axe_1"),
    "staff": ("ab_voie_voyageur_l", "ab_staff_6", "ab_staff_1"),
    "necromancer": ("ab_bell_3", "ab_bell_8", "ab_bell_2", "ab_voie_yin_l", "ab_bell_7", "ab_bell_6", "ab_bell_1"),
    "bow": ("ab_bow_8", "ab_bow_6", "ab_voie_yin_l", "ab_bow_7", "ab_bow_2", "ab_bow_3", "ab_bow_1"),
}
VOIE = {"blade": "kwang", "axe": "kwang", "staff": "voyageur", "necromancer": "yin", "bow": "yin"}


class Bot:
    def __init__(self, fight, unit, skill, seed, duel=False):
        self.f, self.u, self.skill, self.duel = fight, unit, skill, duel
        self.cls = unit.stats["class_id"]
        self.rng = Rng(seed * 7919 + unit.uid * 104729 + 1)
        self.seen, self.next_think = {}, 0.0

    def can(self, ability_id):
        return self.f.ready(self.u, ability_id) is None

    def use(self, ability_id, target=None, point=None):
        return self.can(ability_id) and self.f.cast(self.u.uid, ability_id, target.uid if target else None, point)[0]

    def reads(self, foe):
        """Décide une fois par geste adverse si ce joueur l'a lu."""
        key = (foe.uid, foe.action["id"], foe.action["start"])
        if key not in self.seen:
            self.seen[key] = self.rng.next() < self.skill
        return self.seen[key]

    def defend(self, foes):
        f, u = self.f, self.u
        for foe in foes:
            act = foe.action
            if not act or not self.reads(foe):
                continue
            left = act["end"] - f.now
            if act["ability"].get("interruptible") and f.now - act["start"] >= .35:
                stop = INTERRUPT[self.cls]
                if stop in u.stats["abilities"] and self.use(stop, foe):
                    return True
            if act["ability"]["shape"]["type"] in ("everyone", "ally") or left > .3:
                continue
            if u not in f._reach(foe, act):
                continue
            if self.cls == "blade" and self.use("ab_sword_3", None, (foe.x, foe.y)):
                return True
            away = unit_vector(u.x - foe.x, u.y - foe.y)
            side = (-away[1], away[0]) if self.rng.next() < .5 else (away[1], -away[0])
            if f.dodge(u.uid, *side)[0]:
                return True
        return False

    def support(self, friends, fallen, foes):
        u = self.u
        low = min(friends, key=lambda a: a.hp / a.hp_max)
        if u.hp < .4 * u.hp_max:
            if self.f.potion(u.uid)[0]:
                return True
            if u.stats["voie"] == "kwang" and self.use("ab_voie_kwang_x"):
                return True
            if self.cls == "axe" and (self.use("ab_axe_7") or self.use("ab_axe_3")):
                return True
        if self.cls == "blade" and foes and any(gap(u, f) < 7 for f in foes) and self.use("ab_sword_7"):
            return True
        if self.cls == "axe" and u.hp < .75 * u.hp_max and self.use("ab_axe_3"):
            return True
        if self.cls == "bow" and u.shield <= 0 and u.hp < .9 * u.hp_max and self.use("ab_bow_4"):
            return True
        if self.cls != "staff":
            return False
        if fallen and self.use("ab_staff_8", fallen[0]):
            return True
        ratio = low.hp / low.hp_max
        hurt = sum(a.hp < .75 * a.hp_max for a in friends)
        return (hurt >= 2 and self.use("ab_staff_7")) or (ratio < .7 and self.use("ab_staff_2", low)) or \
               (ratio < .85 and low.shield <= 0 and self.use("ab_staff_3", low)) or \
               (ratio < .5 and u.gauge >= 5 and self.use("ab_staff_8", low))

    def think(self):
        f, u = self.f, self.u
        if not u.alive or f.now < self.next_think:
            return
        self.next_think = f.now + .1 + .15 * (1 - self.skill)
        foes = sorted((x for x in f.foes(u) if self.duel or x.team != u.team), key=lambda x: (x.hp, x.uid))
        if not foes:
            return
        if self.defend(foes):
            return
        everyone = [x for x in f.units.values() if x.kind == "player" and x.team == u.team]
        friends, fallen = [x for x in everyone if x.alive], [x for x in everyone if not x.alive]
        if self.support(friends, fallen, foes):
            return
        # Les renforts d'abord, sauf hors de portée de mêlée.
        small = [x for x in foes if not x.boss]
        target = min(small, key=lambda x: (x.hp + 25 * gap(u, x), x.uid)) if small else foes[0]
        dist = gap(u, target)
        self.walk(target, dist, foes)
        if (target.stats.get("trait") or {}).get("type") == "door":
            return                  # on ne le frappe pas : on attend son appel pour y répondre
        again = target.last_hit.get(u.uid, (None,))[0] if (target.stats.get("trait") or {}).get("type") == "echo" and self.skill > .6 else None
        for ability_id in ROTATION[self.cls]:
            ab = u.stats["abilities"].get(ability_id)
            if ab is None or ability_id == again or not self.can(ability_id):
                continue
            shape = ab["shape"]["type"]
            if ability_id == "ab_bell_7" and sum(x.owner == u.uid and x.alive for x in f.units.values()) < 2:
                continue
            if ability_id == "ab_bell_3" and u.gauge < 5 and sum(x.owner == u.uid and x.alive for x in f.units.values()) >= 2:
                continue
            if ability_id == "ab_bell_2" and target.has("rot"):
                continue
            if ability_id == "ab_bell_8" and dist > 5:
                continue
            reach = ab["shape"].get("radius_m", 0) if shape == "around" else ab["range_m"]
            if shape != "self" and dist - target.radius > reach:
                continue
            if self.use(ability_id, None if shape == "self" else target):
                return

    def walk(self, target, dist, foes):
        f, u = self.f, self.u
        to = unit_vector(target.x - u.x, target.y - u.y)
        if self.cls in MELEE:
            f.move(u.uid, *(to if dist > u.radius + target.radius + .9 else (0, 0)))
            return
        chaser = min(foes, key=lambda x: gap(u, x))
        if gap(u, chaser) < 4 and not u.action:
            # Recule en longeant le bord, sans rester coincé contre lui.
            away = unit_vector(u.x - chaser.x, u.y - chaser.y)
            edge = f.arena and (u.x ** 2 + u.y ** 2) ** .5 > f.arena - 2
            f.move(u.uid, *((-away[1], away[0]) if edge else away))
        elif dist > 9.5:
            f.move(u.uid, *to)
        else:
            f.move(u.uid, 0, 0)


def spend_points(ref, class_id, level):
    """Répartition simple : monte les techniques les plus utilisées, dans l'ordre."""
    cls = ref.classes[class_id]
    known = [a for a in cls["abilities"] if ref.abilities[a]["min_level"] <= level]
    order = [known[0]] + known[:0:-1]
    ranks, left = {}, ref.points(level)
    cost = ref.combat["ranks"]["point_cost"]
    for target in (3, 5):
        for a in order:
            while ranks.get(a, 1) < target and cost[ranks.get(a, 1)] <= left:
                left -= cost[ranks.get(a, 1)]
                ranks[a] = ranks.get(a, 1) + 1
    return ranks, {a: ref.abilities[a]["mutations"][0]["id"] for a, r in ranks.items() if r >= 3}


def gear_for(ref, class_id, rarity, level=None):
    """Meilleure pièce de la rareté demandée dans chaque emplacement, au niveau du personnage."""
    gear, top = {}, {}
    level = ref.combat["base"]["level_max"] if level is None else level
    for item_id, row in ref.equipment.items():
        item = ref.items[item_id]
        if row["class_id"] not in (None, class_id) or item["rarity"] != rarity or row["slot"] == "offhand" or item["min_level"] > level:
            continue
        if row["item_level"] >= top.get(row["slot"], 0):
            gear[row["slot"]], top[row["slot"]] = item_id, row["item_level"]
    if class_id == "blade" and rarity != "common":
        gear["offhand"] = "molt_shield"
    return gear


def build(ref, class_id, level, rarity):
    ranks, mutations = spend_points(ref, class_id, level)
    return {"class_id": class_id, "voie": VOIE[class_id], "level": level, "gear": gear_for(ref, class_id, rarity, level),
            "ranks": ranks, "mutations": mutations}


def make(ref, class_id, level, rarity):
    return ref.character(**build(ref, class_id, level, rarity))
