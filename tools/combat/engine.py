"""Combat autoritaire à pas fixe, sans moteur graphique.

Spécification exécutable du combat d'AELYRA. Les clients envoient des intentions
(`move`, `cast`, `dodge`, `potion`, `salute`, `carry`) ; seul `step` change le monde. À graine et
intentions égales, le résultat est identique. Le module n'emploie ni horloge
système ni hasard du langage. Les cosinus ne servent qu'aux angles fixes des
données. Le module peut ainsi être porté en C++ et comparé trace à trace.

Les distances sont en mètres, les durées en secondes.
"""
import math

DOTS = ("bleed", "rot", "burn")
HARD_CONTROL = ("stun", "root")
ILLS = ("slow", "root", "bleed", "rot", "burn", "weaken", "vulnerable", "fracture")     # ce qu’un remède peut enlever
NEUTRAL = {"dealt": 1, "taken": 1}
MAX_INTENTS_PER_TICK = 8
ALLY_SHAPES = ("ally", "allies_around", "self")
SURE_SHAPES = ("everyone", "share", "brunt", "farthest")        # on n'y échappe pas en esquivant : il faut répondre à plusieurs


class Rng:
    """xorshift32 : même suite en Python, en JavaScript et en C++."""

    def __init__(self, seed):
        self.state = (seed & 0xFFFFFFFF) or 0x9E3779B9

    def next(self):
        x = self.state
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        self.state = x
        return x / 4294967296.0


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def unit_vector(dx, dy):
    n = math.sqrt(dx * dx + dy * dy)
    return (dx / n, dy / n) if n > 1e-9 else (0.0, 0.0)


def gap(a, b):
    return math.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2)


class Status:
    __slots__ = ("kind", "value", "until", "source", "start", "next_tick")

    def __init__(self, kind, value, until, source, start):
        self.kind, self.value, self.until = kind, value, until
        self.source, self.start, self.next_tick = source, start, start + 1.0


class Unit:
    def __init__(self, uid, team, kind, stats, x, y):
        self.uid, self.team, self.kind, self.stats = uid, team, kind, stats
        self.x, self.y = float(x), float(y)
        self.home = (self.x, self.y)
        self.fx, self.fy = (1.0, 0.0) if team == 0 else (-1.0, 0.0)
        self.hp = self.hp_max = float(stats["hp"])
        self.power = float(stats["power"])
        self.radius = stats.get("radius", .4)
        self.alive = True
        self.gone = False           # sortie du combat, et non tombée : aucune technique ne la rappelle
        self.wish = (0.0, 0.0)
        self.endurance = 100.0
        self.spent_at = -99.0
        self.gauge = 0
        self.cooldowns = {}
        self.statuses = {}
        self.wounds = []            # plaies ouvertes : (heure limite, part de vie qui referme, dégâts sinon, source)
        self.shield, self.shield_until = 0.0, 0.0
        self.action = None
        self.busy_until = 0.0
        self.dash = None
        self.landing = None                     # geste d'un bond qui frappera là où il finit
        self.history = {}
        self.guarded_at = -99.0
        self.duel_since = self.duel_last = -99.0  # dernier affrontement entre joueurs
        self.potions, self.potion_ready = 0, 0.0
        self.flask, self.remedy = None, None        # ce que porte la ceinture
        self.remedies, self.remedy_ready = 0, 0.0
        self.poise, self.poise_hit = 0.0, -99.0
        self.falls = self.drinks = 0       # chutes et fioles bues dans ce combat, relevé ou non
        self.staggered_until = 0.0
        self.shoved_until = self.hurt_at = -99.0    # projeté par un autre ; dernier coup reçu
        self.controls = {}
        self.accords = {}
        self.threat = {}
        self.phases = set()
        self.engaged = None
        self.rages = 0
        self.haste = 0.0
        self.last_hit = {}          # écho : dernière technique reçue de chacun
        self.anger = 1.0            # coup frappé à la porte : puissance gagnée à force d'être frappé
        self.links = (stats.get("trait") or {}).get("links", 0)      # chaîne : maillons qui le couvrent encore
        self.echoes = []            # canon : reprises à venir (heure, visé, force)
        self.sung_at, self.hush_ready = -1.0, 0.0
        self.owner = None
        self.caller = None          # créature dont une phase l'a fait venir : elle repart quand celle-ci renonce
        self.expires = None
        self.intents = 0
        self.dealt = self.healed = self.taken = 0.0

    def has(self, kind):
        return kind in self.statuses

    def value(self, kind):
        row = self.statuses.get(kind)
        return row.value if row else 0.0

    @property
    def boss(self):
        return bool(self.stats.get("boss"))


class Combat:
    def __init__(self, ref, seed=1, arena=None, line_of_sight=None):
        self.ref, self.c = ref, ref.combat
        self.rng = Rng(seed)
        self.dt = 1.0 / self.c["tick_hz"]
        self.tick = 0
        self.units, self.zones, self.corpses, self.events = {}, [], [], []
        self.arena = arena
        self.sees = line_of_sight or (lambda a, b: True)
        self.reaches = None                        # (x, y, source, visé) -> bool : un mur arrête-t-il une zone partie de ce point ?
        # versus(uid, uid) -> bool : qui peut blesser qui entre joueurs (tools/estate/truce.py).
        # None : deux équipes s'affrontent, jamais deux coéquipiers.
        self.versus = None
        # friends(uid, uid) -> bool : liés par une équipe ou une guilde, même avec les dégâts alliés activés.
        self.friends = None
        self.room = None                           # règle de la salle, posée par `set_room`
        self._uid = 0
        self._combos = {}

    def set_room(self, rule, hp=1.0, power=1.0, hall=None):
        """Donne sa règle à la salle, avant le premier pas. `rule` : `rule` d'une rencontre, ou None.

        `hall` : rayon de la salle quand l'hôte garde lui-même les murs et que le combat n'a pas d'arène.
        Rend faux, et ne pose rien, pour un courant ou une salle qui rétrécit sans murs connus."""
        from .room import NEEDS_WALLS, Room
        hall = hall or self.arena
        fits = not rule or bool(hall) or rule["type"] not in NEEDS_WALLS
        self.room = Room(self, rule, hp, power, hall) if rule and fits else None
        return fits

    @property
    def now(self):
        return self.tick * self.dt

    def emit(self, kind, **data):
        data["kind"], data["t"] = kind, round(self.now, 3)
        self.events.append(data)

    # -- peuplement --------------------------------------------------------
    def _add(self, team, kind, stats, x, y):
        self._uid += 1
        unit = Unit(self._uid, team, kind, stats, x, y)
        self.units[unit.uid] = unit
        return unit

    def add_player(self, stats, x=0, y=0, potions=1, flask=None, remedy=None):
        """`flask` et `remedy` : fiole et remède choisis avant le combat. Le serveur vérifie qu'ils sont dans le sac."""
        unit = self._add(0, "player", stats, x, y)
        unit.potions, unit.flask = potions, flask or self.c["potion"]["item_id"]
        unit.remedy, unit.remedies = remedy, self.c["potion"]["remedies_per_encounter"] if remedy else 0
        return unit

    def add_creature(self, stats, x=0, y=0, team=1):
        unit = self._add(team, "creature", stats, x, y)
        for a in stats["abilities"].values():
            if a["priority"] > 1:
                unit.cooldowns[a["id"]] = self.now + .4 * a["cooldown_s"]
        self.emit("spawn", uid=unit.uid, creature=stats["creature_id"], variant=stats["variant"])
        return unit

    def _players(self, a, b):
        """Joueurs à qui appartiennent deux unités, ou None si une créature est en jeu."""
        a, b = self.units.get(a.owner) or a, self.units.get(b.owner) or b
        return (a, b) if a.kind == b.kind == "player" else None

    def hurts(self, a, b):
        """Vrai si `a` peut blesser `b`. `versus` décide entre joueurs, jamais contre soi-même."""
        pair = self._players(a, b) if self.versus else None
        if pair is None:
            return a.team != b.team
        return pair[0] is not pair[1] and bool(self.versus(pair[0].uid, pair[1].uid))

    def foes(self, unit):
        return [u for u in self.units.values() if u.alive and self.hurts(unit, u)]

    def party(self, unit):
        """Joueurs entrés contre `unit`, debout ou à terre. Les coups d'équipe n'existent pas contre une personne seule."""
        return sum(u.kind == "player" and u.team != unit.team and not u.gone for u in self.units.values())

    def allies(self, unit):
        return [u for u in self.units.values() if u.alive and self.friendly(unit, u)]

    def friendly(self, a, b):
        """Vrai si `a` peut soigner `b`. Un adversaire n'est jamais soigné, même s'il est joueur comme `a`."""
        if a.team != b.team:
            return False
        pair = self._players(a, b)
        linked = pair and (pair[0] is pair[1] or (self.friends is not None and self.friends(pair[0].uid, pair[1].uid)))
        return bool(linked) or not self.hurts(a, b)

    # -- intentions ---------------------------------------------------------
    def _accept(self, uid):
        unit = self.units.get(uid) if type(uid) is int else None
        if unit is None or unit.kind != "player" or not unit.alive:
            return None
        unit.intents += 1
        return unit if unit.intents <= MAX_INTENTS_PER_TICK else None

    def move(self, uid, dx, dy):
        unit = self._accept(uid)
        if unit is None or not finite(dx) or not finite(dy):
            return False, "refusé"
        if abs(dx) >= 1e6 or abs(dy) >= 1e6:
            return False, "refusé"
        n = math.sqrt(dx * dx + dy * dy)
        unit.wish = (dx / n, dy / n) if n > 1 else (float(dx), float(dy))
        return True, "ok"

    def dodge(self, uid, dx=0, dy=0):
        unit = self._accept(uid)
        if unit is None or not finite(dx) or not finite(dy) or abs(dx) > 1e6 or abs(dy) > 1e6:
            return False, "refusé"
        rule = self.c["dodge"]
        if unit.has("stun") or unit.has("root") or unit.dash:
            return False, "entravé"
        if self.now < unit.cooldowns.get("dodge", 0):
            return False, "recharge"
        if unit.endurance < rule["cost"]:
            return False, "endurance"
        d = unit_vector(dx, dy)
        if d == (0.0, 0.0):
            d = (-unit.fx, -unit.fy)
        self._cancel(unit)  # l'esquive coupe sa propre incantation
        self._spend(unit, rule["cost"])
        unit.cooldowns["dodge"] = self.now + rule["cooldown_s"]
        self._dash(unit, d, rule["distance_m"], rule["duration_s"])
        self._status(unit, unit, "invulnerable", 1, rule["invulnerable_s"])
        self.emit("dodge", uid=unit.uid)
        if self.room:
            self.room.ran(unit)
        return True, "ok"

    def salute(self, uid, target):
        """Salue une créature. Certaines rendent un salut donné à temps, d'autres attendent une réponse : voir `salute` d'une attaque."""
        unit = self._accept(uid)
        foe = self.units.get(target) if type(target) is int else None
        if unit is None or foe is None or not foe.alive or not (foe.kind == "creature" or foe.kind == "player" and self.room and self.room.type == "call"):
            return False, "refusé"
        rule = self.c["salute"]
        if unit.has("stun") or self.now < unit.staggered_until:
            return False, "entravé"
        if unit.action or self.now < unit.busy_until or unit.dash:
            return False, "occupé"
        if self.now < unit.cooldowns.get("salute", 0):
            return False, "recharge"
        if gap(unit, foe) - foe.radius > rule["range_m"]:
            return False, "hors de portée"
        unit.cooldowns["salute"], unit.busy_until = self.now + rule["cooldown_s"], self.now + rule["busy_s"]
        self._face(unit, foe.x - unit.x, foe.y - unit.y)
        answer = self._returned(unit, foe) if foe.kind == "creature" else self.room.hailed(unit, foe)
        self.emit("salute", uid=foe.uid, by=unit.uid, answer=answer)
        return True, answer

    def _returned(self, unit, foe):
        """Ce que le salut change : « held » retient le geste, « relieved » le fait abandonner, « none » n'est que de la politesse."""
        act = foe.action
        want = act["ability"].get("salute") if act else None
        if want is None:
            return "none"
        if "beside_m" in want:                     # à son côté, comme pour la relève : ni devant, ni dans son dos
            if not self._beside(unit, foe, act, want):
                return "none"
            self._cancel(foe, lock=True)
            return "relieved"
        if act.get("held") or self.now - act["start"] > want["window_s"] + 1e-9:
            return "none"
        act["held"], act["end"] = True, act["end"] + want["hold_s"]
        return "held"

    def _beside(self, unit, foe, act, want):
        vx, vy = unit.x - foe.x, unit.y - foe.y
        dist = math.sqrt(vx * vx + vy * vy)
        return dist - foe.radius - unit.radius <= want["beside_m"] and abs(vx * act["dir"][0] + vy * act["dir"][1]) <= .5 * dist

    def carry(self, uid, on=True):
        """Prend ou pose l'objet de la salle, quand elle en a un."""
        unit = self._accept(uid)
        if unit is None or type(on) is not bool:
            return False, "refusé"
        return self.room.carry(unit, on) if self.room else (False, "rien à prendre")

    def potion(self, uid, item_id=None, target=None):
        """Boit la fiole de la ceinture, ou le remède si on le nomme. Rien n'est perdu quand l'effet serait nul."""
        unit = self._accept(uid)
        if unit is None or (item_id is not None and type(item_id) is not str) or (target is not None and type(target) is not int):
            return False, "refusé"
        item_id = unit.flask if item_id is None else item_id
        row = next((r for r in self.c["potion"]["belt"] if r["id"] == item_id), None)
        if row is None or item_id not in (unit.flask, unit.remedy):
            return False, "pas à la ceinture"
        remedy = item_id == unit.remedy
        if (unit.remedies if remedy else unit.potions) < 1 or self.now < (unit.remedy_ready if remedy else unit.potion_ready):
            return False, "recharge"
        who = self.units.get(target)
        why = [self._useless(unit, e, who) for e in row["effects"]]
        if all(why):
            return False, why[-1]
        ready = self.now + self.c["potion"]["cooldown_s"]
        if remedy:
            unit.remedies, unit.remedy_ready = unit.remedies - 1, ready
        else:
            unit.potions, unit.potion_ready = unit.potions - 1, ready
        unit.drinks += 1
        self.emit("drink", uid=unit.uid, item=item_id)
        for e in row["effects"]:
            self._drink(unit, e, who)
        return True, "ok"

    def _ills(self, unit, e):
        return [k for k in e.get("statuses", ILLS) if unit.has(k)]

    def _useless(self, unit, e, who):
        kind = e["type"]
        if kind == "cleanse":
            return None if self._ills(unit, e) else "rien à soigner"
        if kind == "revive":
            ok = who is not None and who.kind == "player" and not who.alive and not who.gone and self.friendly(unit, who)
            return "cible invalide" if not ok else "hors de portée" if gap(unit, who) > e["range_m"] else None
        if kind == "heal" and unit.hp >= unit.hp_max:
            return "vitalité au maximum"
        if kind == "share" and unit.hp >= unit.hp_max and self._sharer(unit, e) is None:
            return "vitalité au maximum"
        return None

    def _sharer(self, unit, e):
        """Équipier blessé le plus proche, à portée de la seconde moitié."""
        near = [u for u in self.allies(unit) if u is not unit and u.kind == "player" and u.hp < u.hp_max and gap(unit, u) <= e["radius_m"]]
        return min(near, key=lambda u: (gap(unit, u), u.uid), default=None)

    def _drink(self, unit, e, who):
        kind = e["type"]
        if kind == "heal":
            self._heal(unit, unit, unit.hp_max * e["ratio"])
        elif kind == "regen":
            self._status(unit, unit, "regen", 100 * unit.hp_max * e["ratio"] / e["duration_s"] / unit.power, e["duration_s"])
        elif kind == "share":
            other = self._sharer(unit, e)
            self._heal(unit, unit, unit.hp_max * (e["alone"] if other is None else e["ratio"]))
            if other is not None:
                self._heal(unit, other, other.hp_max * e["ratio"])
        elif kind == "shield":
            unit.shield = max(unit.shield if unit.shield_until > self.now else 0, unit.hp_max * e["ratio"] * self._recovery(unit))
            unit.shield_until = self.now + e["duration_s"]
        elif kind == "status":
            self._status(unit, unit, e["status"], e["value"], e["duration_s"])
        elif kind == "cleanse":
            for k in self._ills(unit, e):
                unit.statuses.pop(k)
        elif kind == "revive":
            self._raise(unit, who, e["ratio"])

    def cast(self, uid, ability_id, target=None, point=None):
        unit = self._accept(uid)
        if unit is None or type(ability_id) is not str:
            return False, "refusé"
        if point is not None:
            if type(point) not in (tuple, list) or len(point) != 2 or not all(finite(v) and abs(v) < 1e6 for v in point):
                return False, "refusé"
        if target is not None and type(target) is not int:
            return False, "refusé"
        return self._begin(unit, ability_id, target, point)

    # -- lancement ----------------------------------------------------------
    def _ability(self, unit, ability_id):
        """Technique, avec son enchaînement s'il est ouvert."""
        ab = unit.stats["abilities"][ability_id]
        combo = ab.get("combo")
        if combo and any(self.now - unit.history.get(k, -99) <= combo["window_s"] for k in combo["after"]):
            key = (unit.uid, ability_id)
            if key not in self._combos:
                from .reference import apply_mods
                self._combos[key] = apply_mods(ab, combo["mods"])
            return self._combos[key], True
        return ab, False

    def ready(self, unit, ability_id):
        """Raison d'un refus qui ne dépend pas de la cible, sinon None."""
        ab = unit.stats["abilities"].get(ability_id)
        if ab is None:
            return "technique inconnue"
        if unit.has("stun") or self.now < unit.staggered_until:
            return "entravé"
        if unit.action or self.now < unit.busy_until or unit.dash:
            return "occupé"
        if self.now < unit.cooldowns.get(ability_id, 0):
            return "recharge"
        if unit.endurance < ab["resource_cost"]:
            return "endurance"
        if unit.gauge < ab["gauge_cost"]:
            return "jauge"
        if ab.get("requires") == "recent_guard" and self.now - unit.guarded_at > self.c["guard"]["recent_guard_s"]:
            return "garde nécessaire"
        if ab.get("requires") == "echo" and not self._echoes(unit):
            return "aucun écho"
        if unit.has("root") and any(e["type"] in ("dash", "leap") for e in ab["effects"]):
            return "entravé"
        if self.room and self.room.busy(unit) and ab["shape"]["type"] not in ALLY_SHAPES:
            return "mains prises"
        return None

    def _begin(self, unit, ability_id, target_uid, point):
        why = self.ready(unit, ability_id)
        if why:
            return False, why
        ab, chained = self._ability(unit, ability_id)
        shape = ab["shape"]["type"]
        target = self.units.get(target_uid) if target_uid is not None else None
        if target_uid is not None and target is None:
            return False, "cible invalide"
        if shape == "ally":
            target = target or unit
            revives = any(e["type"] == "revive" for e in ab["effects"])
            if not self.friendly(unit, target) or not (target.alive or (revives and target.kind == "player" and not target.gone)):
                return False, "cible invalide"
        elif shape == "target":
            if target is None or not target.alive or not self.hurts(unit, target):
                return False, "cible invalide"
        elif target is not None and not target.alive:
            return False, "cible invalide"
        if target is not None and target is not unit:
            if shape in ("target", "ally", "circle"):
                if gap(unit, target) - target.radius > ab["range_m"]:
                    return False, "hors de portée"
                if not self.sees(unit, target):
                    return False, "cible masquée"
            self._face(unit, target.x - unit.x, target.y - unit.y)
            if point is None or shape == "line":    # une ligne vise la cible choisie, d'où que soit venu le lieu
                point = (target.x, target.y)
        elif point is not None:
            self._face(unit, point[0] - unit.x, point[1] - unit.y)
        if shape == "circle":
            if point is None:
                return False, "cible invalide"
            if math.sqrt((point[0] - unit.x) ** 2 + (point[1] - unit.y) ** 2) > ab["range_m"] + 1:
                return False, "hors de portée"
        marks = None
        if shape == "circle_each":
            marks = [(f.x, f.y) for f in self.foes(unit) if gap(unit, f) <= ab["range_m"]]
        cast_s = ab["cast_s"] / (1 + self._haste(unit))
        action = {"ability": ab, "id": ability_id, "target": target.uid if target else None, "point": point,
                  "dir": (unit.fx, unit.fy), "start": self.now, "end": self.now + cast_s, "marks": marks, "chained": chained}
        if cast_s <= 0:
            self._resolve(unit, action)
        else:
            unit.action = action
            if "ward" in ab:            # un rempart à briser avant la fin du geste
                unit.shield, unit.shield_until = unit.hp_max * ab["ward"], float("inf")
                self.emit("ward", uid=unit.uid, amount=round(unit.shield, 2))
            self.emit("cast", uid=unit.uid, ability=ability_id, duration=round(cast_s, 3))
        return True, "ok"

    def _face(self, unit, dx, dy):
        d = unit_vector(dx, dy)
        if d != (0.0, 0.0):
            unit.fx, unit.fy = d

    def _haste(self, unit):
        return min(self.c["caps"]["haste"], unit.haste + unit.value("haste"))

    def _spend(self, unit, cost):
        if cost:
            unit.endurance -= cost
            unit.spent_at = self.now

    def _cancel(self, unit, lock=False):
        action, unit.action = unit.action, None
        unit.landing = None                 # étourdi, ébranlé ou projeté en l'air : on retombe sans frapper
        if action and "ward" in action["ability"]:
            unit.shield = 0.0               # un rempart tombe avec le geste qu'il couvrait
        if action and lock:
            unit.cooldowns[action["id"]] = max(unit.cooldowns.get(action["id"], 0), self.now + max(
                self.c["interrupt_lock_s"], action["ability"]["cooldown_s"] if unit.kind != "player" else 0))
        return action

    # -- résolution ----------------------------------------------------------
    def _reach(self, unit, action):
        """Unités touchées. Les ennemis visent un lieu fixé au début du geste."""
        ab, shape = action["ability"], action["ability"]["shape"]
        kind, reach = shape["type"], ab["range_m"]
        target = self.units.get(action["target"])
        if kind == "self":
            return [unit]
        if kind == "ally":
            return [target or unit]
        if kind == "allies_around":
            return [u for u in self.allies(unit) if gap(unit, u) <= shape["radius_m"]]
        foes = self.foes(unit)
        clear = self._clear
        if kind == "target":
            slack = 1.0 if unit.kind != "player" else max(1.0, reach * .15)
            return [target] if target and target.alive and gap(unit, target) - target.radius <= reach + slack else []
        if kind == "everyone":
            return [f for f in foes if gap(unit, f) <= reach]
        if kind in ("share", "brunt", "farthest"):
            people = [f for f in foes if f.kind == "player"]
            if kind == "farthest":              # la personne la plus loin du boss, donc rarement celle qui le retient
                return [max(people, key=lambda f: (gap(unit, f), -f.uid))] if people else []
            if target is None or not target.alive:
                return []
            return [target] if kind == "brunt" else [f for f in people if gap(target, f) <= shape["radius_m"]]
        if kind == "around":
            return [f for f in foes if gap(unit, f) - f.radius <= shape["radius_m"] and clear(unit.x, unit.y, unit, f)]
        if kind == "circle":
            px, py = action["point"]
            return [f for f in foes if math.sqrt((f.x - px) ** 2 + (f.y - py) ** 2) - f.radius <= shape["radius_m"] and clear(px, py, unit, f)]
        if kind == "circle_each":
            return [f for f in foes if any(math.sqrt((f.x - px) ** 2 + (f.y - py) ** 2) <= shape["radius_m"] and clear(px, py, unit, f)
                                           for px, py in action["marks"])]
        dx, dy = action["dir"]
        hit = []
        for f in foes:
            vx, vy = f.x - unit.x, f.y - unit.y
            along, dist = vx * dx + vy * dy, math.sqrt(vx * vx + vy * vy)
            if kind == "cone":
                limit = shape.setdefault("_cos", math.cos(math.radians(shape["angle_deg"] / 2)))
                if dist - f.radius <= reach and (dist <= f.radius + unit.radius or along >= limit * dist) and clear(unit.x, unit.y, unit, f):
                    hit.append(f)
            elif kind == "line":
                if -f.radius <= along <= reach + f.radius and abs(vx * dy - vy * dx) <= shape["width_m"] / 2 + f.radius and clear(unit.x, unit.y, unit, f):
                    hit.append(f)
        return hit

    def _echoes(self, unit):
        return [u for u in self.units.values() if u.alive and u.owner == unit.uid]

    def _aim(self, unit, action):
        """La ligne d'un joueur part de là où il est, vers le lieu choisi au début du geste. Celle d'une créature est une
        marque au sol : elle ne tourne jamais après l'annonce."""
        if unit.kind != "player" or action["ability"]["shape"]["type"] != "line" or action["point"] is None:
            return
        vx, vy = action["point"][0] - unit.x, action["point"][1] - unit.y
        if math.sqrt(vx * vx + vy * vy) > unit.radius:      # arrivé sur le lieu visé, il garde la direction du départ
            action["dir"] = unit_vector(vx, vy)

    def _clear(self, x, y, source, target):
        return self.reaches is None or self.reaches(x, y, source, target)

    def _resolve(self, unit, action):
        ab = action["ability"]
        self._aim(unit, action)
        leap = next((e for e in ab["effects"] if e.get("lands")), None)
        targets = [] if leap else self._reach(unit, action)
        idle = ab["shape"]["type"] == "target" and not targets or ab.get("requires") == "echo" and not self._echoes(unit)
        if idle and unit.kind == "player":
            unit.busy_until = self.now + .2
            self.emit("fizzle", uid=unit.uid, ability=action["id"])
            return
        self._spend(unit, ab["resource_cost"])
        unit.cooldowns[action["id"]] = self.now + ab["cooldown_s"]
        unit.busy_until = self.now + ab["recover_s"] / (1 + self._haste(unit))
        unit.gauge = unit.gauge - ab["gauge_cost"] + ab.get("gauge_refund", 0)
        self.emit("ability", uid=unit.uid, ability=action["id"], targets=[t.uid for t in targets], chained=action["chained"])
        unit.history[action["id"]] = self.now
        if leap:                            # le coup attend la fin du bond
            self._effect(unit, action, leap, targets, 0.0, True)
            unit.landing = action
        else:
            self._blow(unit, action, targets)

    def _land(self, unit):
        """Le bond est fini : le coup part de là où il finit vraiment, même raccourci par un mur ou le bord de l'arène."""
        action, unit.landing, unit.dash = unit.landing, None, None
        action["point"] = (unit.x, unit.y)
        targets = self._reach(unit, action)
        self.emit("land", uid=unit.uid, ability=action["id"], targets=[t.uid for t in targets])
        self._blow(unit, action, targets)

    def _blow(self, unit, action, targets):
        ab = action["ability"]
        hostile = ab["shape"]["type"] not in ALLY_SHAPES
        dealt = 0.0
        if hostile:
            boost = 1.0
            if ab["power_pct"] and unit.has("empower"):
                boost += unit.statuses.pop("empower").value
            if ab["shape"]["type"] == "share" and targets:
                # Le coup vaut `power_pct` par personne debout : tous réunis, chacun en prend sa part ; seul, on prend tout.
                boost *= max(1, sum(f.kind == "player" for f in self.foes(unit))) / len(targets)
            if "ward" in ab:
                unit.shield = 0.0
            for t in targets:
                landed, amount = self._strike(unit, t, ab, boost)
                dealt += amount
                if landed:
                    self._on_hit(unit, t, ab)
            if targets:
                unit.gauge += ab["gauge_gain"]
        else:
            unit.gauge += ab["gauge_gain"]
        unit.gauge = min(unit.stats.get("gauge_max", 0), unit.gauge)
        for e in ab["effects"]:
            if not e.get("lands"):
                self._effect(unit, action, e, targets, dealt, hostile)

    def _effect(self, unit, action, e, targets, dealt, hostile):
        kind = e["type"]
        if kind == "status":
            if e["on"] == "self":
                self._status(unit, unit, e["status"], e["value"], e["duration_s"])
            elif e["on"] == "ally" and not hostile:
                for t in targets:
                    self._status(unit, t, e["status"], e["value"], e["duration_s"])
        elif kind == "shield":
            for t in (targets if not hostile else [unit]):
                t.shield = max(t.shield if t.shield_until > self.now else 0, unit.power * e["pct"] / 100 * self._recovery(t))
                t.shield_until = self.now + e["duration_s"]
        elif kind == "heal":
            for t in targets:
                self._heal(unit, t, unit.power * e["pct"] / 100)
        elif kind == "heal_max_hp":
            self._heal(unit, unit, unit.hp_max * e["ratio"])
        elif kind == "group_heal":
            for t in self.allies(unit):
                if gap(unit, t) <= e["radius_m"]:
                    self._heal(unit, t, unit.power * e["pct"] / 100)
        elif kind == "drain":
            self._heal(unit, unit, dealt * e["ratio"])
        elif kind == "revive":
            for t in targets:
                if not t.alive and not t.gone and t.kind == "player":
                    self._raise(unit, t, e["hp_ratio"])
        elif kind == "dash":
            dist = e["distance_m"]
            d = action["dir"] if dist > 0 else (-unit.fx, -unit.fy)
            if hostile is False and dist > 0 and unit.wish != (0.0, 0.0):
                d = unit_vector(*unit.wish)
            target = self.units.get(action["target"])
            if unit.kind != "player" and target:  # une bête s'arrête au contact
                dist = min(dist, max(0, gap(unit, target) - unit.radius - target.radius - .3))
            self._dash(unit, d, abs(dist), .25)
            if self.room:
                self.room.ran(unit)
        elif kind == "leap":
            # Sur une cible, on retombe à son contact, jamais dedans. Sur un lieu, on retombe dessus.
            px, py = action["point"]
            dist, target = math.sqrt((px - unit.x) ** 2 + (py - unit.y) ** 2), self.units.get(action["target"])
            stop = unit.radius + target.radius + .3 if target else 0
            self._dash(unit, unit_vector(px - unit.x, py - unit.y), max(0, dist - stop), .25, still=e.get("lands", False))
            if self.room:
                self.room.ran(unit)
        elif kind == "zone":
            px, py = action["point"] if e["at"] == "target" else (unit.x, unit.y)
            self.zones.append({"x": px, "y": py, "r": e["radius_m"], "until": self.now + e["duration_s"], "next": self.now + e["tick_s"],
                               "source": unit.uid, "follow": e["at"] == "follow", "e": e, "affinity": action["ability"].get("affinity")})
        elif kind == "summon":
            self._summon(unit, e)
        elif kind == "detonate":
            for echo in self._echoes(unit):
                self.emit("burst", x=echo.x, y=echo.y, r=e["radius_m"])
                for f in self.foes(unit):
                    if gap(echo, f) - f.radius <= e["radius_m"] and self._clear(echo.x, echo.y, echo, f):
                        self._damage(unit, f, unit.power * e["pct"] / 100, "echo")
                self._die(echo, None)

    def _raise(self, unit, t, ratio):
        t.alive, t.hp = True, t.hp_max * ratio
        t.statuses.clear()
        t.action = t.dash = t.landing = None
        t.busy_until = self.now
        self.emit("revive", uid=t.uid, by=unit.uid)

    def _summon(self, unit, e):
        mine = self._echoes(unit)
        if len(mine) >= e["max"]:           # le plus près de sa fin s'en va ; à égalité, le plus ancien
            self._die(min(mine, key=lambda u: (u.expires, u.uid)), None)
        bonus = 1.0
        for i, (cx, cy, when) in enumerate(self.corpses):
            if math.sqrt((cx - unit.x) ** 2 + (cy - unit.y) ** 2) <= e["corpse_range_m"]:
                bonus += e["corpse_bonus"]
                del self.corpses[i]
                break
        stats = self.ref.creature(e["creature_id"], level=unit.stats["level"])
        stats["hp"], stats["power"] = unit.hp_max * .5 * bonus, unit.power * .8
        side = 1 if len(mine) % 2 else -1
        echo = self.add_creature(stats, unit.x + unit.fx - side * unit.fy, unit.y + unit.fy + side * unit.fx, unit.team)
        echo.kind, echo.owner, echo.expires = "summon", unit.uid, self.now + e["duration_s"]

    def _strike(self, unit, t, ab, boost):
        """Rend (touché, dégâts). Un geste peut toucher sans blesser."""
        shape = ab["shape"]["type"]
        unavoidable = shape in SURE_SHAPES and shape != "brunt"       # un coup de rempart se pare, sans s'esquiver
        if shape not in SURE_SHAPES:
            if t.has("invulnerable") or (t.has("airborne") and ab.get("ground", False)):
                self.emit("evade", uid=t.uid, source=unit.uid)
                return False, 0.0
        soften = 1.0
        guard = t.statuses.get("guard")
        if guard and not unavoidable:
            v = unit_vector(unit.x - t.x, unit.y - t.y)
            if v[0] * t.fx + v[1] * t.fy >= math.cos(math.radians(self.c["guard"]["front_angle_deg"] / 2)):
                t.guarded_at = self.now
                perfect = self.now - guard.start <= self.c["guard"]["perfect_window_s"] + 1e-9
                self.emit("guard", uid=t.uid, source=unit.uid, perfect=perfect)
                if perfect:
                    self._poise(unit, self.c["guard"]["perfect_poise"])
                    return False, 0.0
                soften = 1 - guard.value
        if shape == "brunt" and t.stats.get("sturdy"):
            soften *= ab["shape"]["hold"]
        if not ab["power_pct"]:
            return True, 0.0
        amount = self._damage(unit, t, unit.power * ab["power_pct"] / 100 * boost * soften, ab.get("affinity"), via=ab["id"])
        self._poise(t, ab.get("poise", 0))
        self._trait(unit, t, ab, amount)
        if self.room and t.kind == "creature":
            self.room.landed(unit, ab["id"], amount)
        return True, amount

    def _trait(self, unit, t, ab, amount):
        """Boss qui ne se battent pas à la force : rendre ce qu'on répète, grandir quand on le frappe, reprendre en canon."""
        own, trait = unit.stats.get("trait"), t.stats.get("trait")
        if own and own["type"] == "canon" and t.kind == "player" and amount > 0:
            unit.echoes += [(self.now + n * own["delay_s"], t.uid, amount * own["repeat"]) for n in (1, 2)]
        if not trait or unit.kind != "player":
            return
        if trait["type"] == "canon":
            t.sung_at = self.now
        elif trait["type"] == "echo":
            before, at = t.last_hit.get(unit.uid, (None, -99.0))
            t.last_hit[unit.uid] = (ab["id"], self.now)
            # Plusieurs coups d'un même geste ne comptent pas comme une répétition.
            if before == ab["id"] and self.now - at > trait["same_cast_s"] and amount > 0:
                self.emit("echo", uid=t.uid, by=unit.uid, ability=ab["id"])
                self._damage(t, unit, amount * trait["ratio"], via="echo")
        elif trait["type"] == "door" and t.anger < trait["anger_max"]:
            t.anger *= trait["anger_per_hit"]
            t.power *= trait["anger_per_hit"]

    def _canon(self, unit):
        """Chœur : chaque coup revient deux fois. Une équipe entière qui se tait éteint les reprises, et le laisse sans voix."""
        trait = unit.stats.get("trait")
        if not trait or trait["type"] != "canon":
            return
        if unit.sung_at >= 0 and self.now - unit.sung_at >= trait["silence_s"]:
            unit.echoes, unit.sung_at = [], -1.0            # il faut chanter de nouveau avant de pouvoir se taire
            if self.now >= unit.hush_ready:
                unit.hush_ready = self.now + trait["every_s"]
                self.emit("hush", uid=unit.uid)
                self._poise(unit, unit.stats["poise_max"])
        due = [row for row in unit.echoes if self.now >= row[0] - 1e-9]
        unit.echoes = [row for row in unit.echoes if self.now < row[0] - 1e-9]
        for _, uid, amount in due:
            t = self.units[uid]
            if t.alive and not t.has("invulnerable"):
                self._damage(unit, t, amount, via="canon")

    def _answer(self, unit, t):
        """Répondre au coup, en coupant son appel : la seule chose qui l'apaise. Rend vrai si c'était la dernière."""
        t.power /= t.anger
        t.anger = 1.0
        t.hp = max(0.0, t.hp - t.hp_max / t.stats["trait"]["answers"])
        self.emit("answer", uid=t.uid, by=unit.uid)
        self._heal(unit, unit, unit.hp_max * t.stats["trait"]["answer_heal"])      # répondre rend son souffle
        if t.hp <= 1e-6 * t.hp_max:
            self._die(t, unit)
            return True
        return False

    def _on_hit(self, unit, t, ab):
        if not t.alive:
            return
        for e in ab["effects"]:
            if e["type"] == "status" and e["on"] == "hit":
                self._status(unit, t, e["status"], e["value"], e["duration_s"])
            elif e["type"] == "wound":
                t.wounds.append((self.now + e["duration_s"], e["close_at"], unit.power * e["pct"] / 100, unit.uid))
                self.emit("wound", uid=t.uid, source=unit.uid, duration=e["duration_s"], close_at=e["close_at"])
            elif e["type"] == "interrupt":
                action = t.action
                if action and (t.kind == "player" or action["ability"].get("interruptible")):
                    self._cancel(t, lock=True)
                    self.emit("interrupt", uid=t.uid, by=unit.uid, ability=action["id"])
                    if (t.stats.get("trait") or {}).get("type") == "door":
                        if self._answer(unit, t):
                            return
                        continue
                    if t.links > 0:                 # un prénom reconnu : la chaîne perd un maillon
                        t.links -= 1
                        self.emit("link", uid=t.uid, by=unit.uid, left=t.links)
                    self._poise(t, 15)
            elif e["type"] == "knockback":
                if t.boss:
                    self._poise(t, self.c["control"]["boss_poise_from_control"])
                else:
                    self._cancel(t)
                    self._dash(t, unit_vector(t.x - unit.x, t.y - unit.y), e["distance_m"], .2)
                    t.shoved_until = self.now + .25
        self._accord(unit, t, ab)

    def _accord(self, unit, t, ab):
        """Un allié exploite l'état posé par un autre : c'est la récompense du groupe."""
        if not ab.get("affinity") or unit.kind != "player":
            return
        for rule in self.c["accords"]:
            state = t.statuses.get(rule["status"])
            if rule["affinity"] != ab["affinity"] or state is None or state.source == unit.uid or not t.alive:
                continue
            if self.now < t.accords.get(rule["id"], 0):
                continue
            t.accords[rule["id"]] = self.now + rule["cooldown_s"]
            self.emit("accord", uid=t.uid, by=unit.uid, accord=rule["id"])
            amount = unit.power * rule["value"] / 100
            if rule["effect"] == "bonus_damage":
                self._damage(unit, t, amount, ab["affinity"])
            elif rule["effect"] == "poise":
                self._poise(t, rule["value"])
            elif rule["effect"] == "heal_weakest":
                self._heal(unit, min(self.allies(unit), key=lambda u: (u.hp / u.hp_max, u.uid)), amount)
            elif rule["effect"] == "chain":
                near = sorted((f for f in self.foes(unit) if f is not t and gap(f, t) <= 6), key=lambda f: (gap(f, t), f.uid))
                for f in near[:2]:
                    self._damage(unit, f, amount, ab["affinity"])

    def _damage(self, unit, t, raw, affinity=None, dot=False, via=None):
        if not t.alive or raw <= 0 or (t.stats.get("trait") or {}).get("type") == "door":
            return 0.0
        caps, amount = self.c["caps"], raw
        crit = False
        if not dot:
            amount *= 1 + self.c["variance"] * (2 * self.rng.next() - 1)
            crit = unit.kind == "player" and self.rng.next() < self.c["crit"]["chance"]
            if crit:
                amount *= self.c["crit"]["mult"]
        amount *= 1 - min(caps["weaken"], unit.value("weaken"))
        if self.room and self.room.lit(unit):
            amount *= 1 - self.room.rule["soften"]
        armor = t.stats["armor"] * (1 - min(1, t.value("fracture")))
        amount *= max(1 - caps["damage_reduction"], 100 / (100 + armor))
        amount *= 1 + min(caps["vulnerable"], t.value("vulnerable"))
        if self.now < t.staggered_until:
            amount *= 1 + self.c["stagger"]["damage_taken"]
        if affinity:
            amount *= t.stats.get("affinity_taken", {}).get(affinity, 1)
        if t.links:
            amount *= 1 - t.stats["trait"]["guard"] * t.links
        pair = self._players(unit, t)
        if pair:  # réglage propre à chaque classe, sans effet contre les créatures
            classes = self.c["versus"].get("classes", {})
            amount *= self.c["versus"]["damage"] * classes.get(pair[0].stats.get("class_id"), NEUTRAL)["dealt"] * classes.get(pair[1].stats.get("class_id"), NEUTRAL)["taken"]
            for u in pair:
                if self.now - u.duel_last > self.c["versus"]["recovery"]["forget_s"]:
                    u.duel_since = self.now
                u.duel_last = self.now
        absorbed = 0.0
        if t.shield > 0 and t.shield_until > self.now:
            absorbed = min(t.shield, amount)
            t.shield -= absorbed
            if t.shield <= 1e-9 and t.action and "ward" in t.action["ability"]:
                self.emit("ward_broken", uid=t.uid, by=unit.uid)
                self._cancel(t, lock=True)
                self._poise(t, t.stats["poise_max"])
        lost = min(t.hp, amount - absorbed)
        t.hp -= lost
        t.taken += lost
        t.hurt_at = self.now
        owner = self.units.get(unit.owner) or unit
        owner.dealt += lost + absorbed
        self.emit("damage", uid=t.uid, source=unit.uid, amount=round(amount, 2), absorbed=round(absorbed, 2), crit=crit, dot=dot, via=via)
        if t.kind == "creature":
            rule = self.c["threat"]
            mult = rule["protection_mult"] if unit.stats.get("protection") else rule["damage"]
            t.threat[unit.uid] = t.threat.get(unit.uid, 0) + (lost + absorbed) * mult
        if unit.has("lifesteal") and not dot:
            self._heal(unit, unit, lost * unit.value("lifesteal"))
        if t.hp <= 1e-9:
            self._die(t, unit)
        return lost + absorbed

    def _recovery(self, t):
        """Part des soins et boucliers reçus : elle baisse quand un affrontement entre joueurs dure. Toujours 1 contre les créatures."""
        rule = self.c["versus"]["recovery"]
        if self.now - t.duel_last > rule["forget_s"]:
            return 1.0
        return max(rule["min"], 1 - rule["loss_per_s"] * max(0, self.now - t.duel_since - rule["after_s"]))

    def _heal(self, unit, t, amount):
        if not t.alive:
            return
        amount *= self._recovery(t)
        gain = min(t.hp_max - t.hp, amount)
        t.hp += gain
        unit.healed += gain
        if gain > 0:
            self.emit("heal", uid=t.uid, source=unit.uid, amount=round(gain, 2))
            for f in self.foes(unit):
                if f.kind == "creature" and f.threat:
                    f.threat[unit.uid] = f.threat.get(unit.uid, 0) + gain * self.c["threat"]["heal"]

    def _poise(self, t, amount):
        limit = t.stats.get("poise_max")
        if not limit or not t.alive or self.now < t.staggered_until or amount <= 0:
            return
        t.poise += amount
        t.poise_hit = self.now
        if t.poise >= limit:
            t.poise = 0.0
            t.staggered_until = self.now + self.c["stagger"]["duration_s"]
            self._cancel(t, lock=True)
            t.dash = None
            self.emit("stagger", uid=t.uid)

    def _status(self, unit, t, kind, value, duration):
        if not t.alive:
            return
        rule = self.c["control"]
        if kind == "taunt" and t.kind != "creature":
            return
        if kind in HARD_CONTROL and self.hurts(unit, t):
            if t.boss and kind in rule["boss_immune"]:
                self._poise(t, rule["boss_poise_from_control"])
                return
            count, last = t.controls.get(kind, (0, -99))
            if self.now - last > rule["diminish_window_s"]:
                count = 0
            duration *= rule["diminish_steps"][min(count, len(rule["diminish_steps"]) - 1)]
            if self._players(unit, t):
                duration *= self.c["versus"]["control"]
            t.controls[kind] = (count + 1, self.now)
            if duration <= 0:
                self.emit("immune", uid=t.uid, status=kind)
                return
            if kind == "stun":
                self._cancel(t, lock=True)
        old, until = t.statuses.get(kind), self.now + duration
        if old and old.value > value and old.until > self.now:
            return  # un effet plus faible ne remplace pas un effet plus fort
        if old and kind in HARD_CONTROL:
            until = max(until, old.until)      # un second étourdissement, plus court, ne libère jamais plus tôt
        row = Status(kind, value, until, unit.uid, self.now)
        if old:
            row.next_tick = min(row.next_tick, old.next_tick)  # renouveler ne retarde pas la prochaine morsure
        t.statuses[kind] = row

    def _dash(self, unit, d, distance, duration, still=False):
        """`still` : un bond de longueur nulle dure autant qu'un autre."""
        if still or distance > 0 and d != (0.0, 0.0):
            unit.dash = {"dx": d[0] * distance / duration, "dy": d[1] * distance / duration, "until": self.now + duration, "left": duration}

    def _die(self, t, killer):
        if not t.alive:
            return
        t.alive, t.hp = False, 0.0
        t.falls += 1
        t.action = t.dash = t.landing = None
        t.statuses.clear()
        t.wounds.clear()
        t.shield = 0.0
        if t.kind == "creature":
            self.corpses.append((t.x, t.y, self.now))
        for u in self.units.values():
            u.threat.pop(t.uid, None)
        self.emit("death", uid=t.uid, by=killer.uid if killer else None)

    def withdraw(self, uid):
        """Fait sortir une unité sans la tuer : ni mort, ni cadavre, ni butin. Personne ne peut la rappeler."""
        gone = self.units.get(uid)
        if gone is None or gone.gone:
            return
        fallen, gone.alive, gone.gone = not gone.alive, False, True
        if fallen:
            return
        gone.action = gone.dash = gone.landing = None
        gone.statuses.clear()
        gone.echoes.clear()
        gone.wounds.clear()
        gone.threat.clear()
        gone.shield = 0.0
        for u in self.units.values():
            u.threat.pop(uid, None)
        self.emit("leave", uid=uid)
        for u in list(self.units.values()):
            if u.alive and u.owner == uid:
                self.withdraw(u.uid)

    # -- créatures ------------------------------------------------------------
    def _choose_target(self, unit):
        taunt = unit.statuses.get("taunt")
        if taunt:
            t = self.units.get(taunt.source)
            if t and t.alive:
                return t
        known = [(v, -k) for k, v in unit.threat.items() if self.units[k].alive]
        if known:
            return self.units[-max(known)[1]]
        if unit.stats["neutral"] and unit.kind == "creature":
            return None
        near = sorted((f for f in self.foes(unit) if f.team != unit.team and gap(unit, f) <= unit.stats["aggro"]), key=lambda f: (gap(unit, f), f.uid))
        if near and unit.kind == "creature":
            unit.threat[near[0].uid] = 1.0
        return near[0] if near else None

    def _think(self, unit):
        if self.now < unit.staggered_until or unit.has("stun") or unit.action or unit.dash:
            unit.wish = (0.0, 0.0)
            return
        for phase in unit.stats["phases"]:
            if phase["id"] not in unit.phases and unit.hp <= unit.hp_max * phase["hp_below"]:
                unit.phases.add(phase["id"])
                unit.power *= phase["power_mult"]
                unit.haste += phase["haste"]
                self.emit("phase", uid=unit.uid, phase=phase["id"], text=phase["text"])
                n = 0
                for row in phase["summon"]:
                    for _ in range(row["count"]):
                        n += 1
                        side = 1 if n % 2 else -1
                        self.add_creature(self.ref.creature(row["creature_id"], power_mult=1), unit.x, unit.y + side * (2 + n // 2), unit.team).caller = unit.uid
        rage = unit.stats["enrage"]
        if unit.threat and unit.engaged is None:
            unit.engaged = self.now
        if rage and unit.engaged is not None and self.now - unit.engaged >= rage["after_s"] + unit.rages * rage["every_s"]:
            unit.rages += 1
            unit.power *= rage["power_mult"]
            self.emit("enrage", uid=unit.uid, stack=unit.rages, text=rage["text"])
        if self.arena is None and unit.kind == "creature" and \
                math.sqrt((unit.x - unit.home[0]) ** 2 + (unit.y - unit.home[1]) ** 2) > unit.stats["leash"]:
            unit.x, unit.y = unit.home
            unit.hp, unit.poise = unit.hp_max, 0.0
            unit.power, unit.haste = float(unit.stats["power"]), 0.0
            unit.phases.clear()
            unit.last_hit.clear()
            unit.anger = 1.0
            unit.engaged, unit.rages = None, 0
            unit.threat.clear()
            unit.statuses.clear()
            self.emit("reset", uid=unit.uid)
            for u in list(self.units.values()):
                if u.alive and u.caller == unit.uid:
                    self.withdraw(u.uid)
            return
        target = self._choose_target(unit)
        if target is not None and self.room and self.room.calm(unit):
            unit.wish = (0.0, 0.0)
            return
        if target is None:
            owner = self.units.get(unit.owner)
            unit.wish = (0.0, 0.0)
            if owner and gap(unit, owner) > 3:
                unit.wish = unit_vector(owner.x - unit.x, owner.y - unit.y)
            return
        dist = gap(unit, target)
        reach = None
        for ab in sorted(unit.stats["abilities"].values(), key=lambda a: (-a["priority"], a["id"])):
            shape = ab["shape"]["type"]
            limit = ab["shape"].get("radius_m", 0) if shape == "around" else ab["range_m"]
            if ab["priority"] == 1:
                reach = limit
            if self.ready(unit, ab["id"]) or ("team_min" in ab and ab["team_min"] > self.party(unit)):
                continue
            goal = target
            if shape == "ally":
                hurt = [u for u in self.allies(unit) if u.hp < .7 * u.hp_max and gap(u, unit) <= limit and u.kind == "creature"]
                if not hurt:
                    continue
                goal = min(hurt, key=lambda u: (u.hp / u.hp_max, u.uid))
            elif dist - target.radius > limit * (.9 if shape != "target" else 1):
                continue
            if self._begin(unit, ab["id"], goal.uid, None)[0]:
                unit.wish = (0.0, 0.0)
                return
        self._face(unit, target.x - unit.x, target.y - unit.y)
        near = max(unit.radius + target.radius + .2, (reach or 2) * .75)
        unit.wish = (unit.fx, unit.fy) if dist > near else (0.0, 0.0)

    # -- pas de simulation ------------------------------------------------------
    def _advance(self, unit):
        dt = self.dt
        if unit.dash:
            # On compte le trajet, pas l'heure : un élan demandé entre deux pas dure autant qu'un élan né pendant un pas.
            if unit.dash["left"] > 1e-9:
                unit.x += unit.dash["dx"] * dt
                unit.y += unit.dash["dy"] * dt
                unit.dash["left"] -= dt
            if unit.dash["left"] <= 1e-9 and not unit.landing:
                unit.dash = None
        elif not (unit.has("stun") or unit.has("root") or self.now < unit.staggered_until):
            speed = unit.stats["speed"] * (1 - min(self.c["caps"]["slow"], unit.value("slow"))) * (1 + unit.value("speed"))
            if unit.action:
                speed *= self.c["cast_move_mult"]
            if unit.wish != (0.0, 0.0):
                unit.x += unit.wish[0] * speed * dt
                unit.y += unit.wish[1] * speed * dt
                if not unit.action:
                    self._face(unit, *unit.wish)
        self._keep(unit)

    def _keep(self, unit):
        """Personne ne sort de l'arène, ni de ce qu'il en reste."""
        edge = self.room.edge() if self.room else self.arena
        if edge:
            n = math.sqrt(unit.x ** 2 + unit.y ** 2)
            if n > edge:
                unit.x, unit.y = unit.x * edge / n, unit.y * edge / n

    def _separate(self):
        crowd = [u for u in self.units.values() if u.alive and u.kind != "player"]
        for i, a in enumerate(crowd):
            for b in crowd[i + 1:]:
                room, d = a.radius + b.radius, gap(a, b)
                if d < room:
                    v = unit_vector(b.x - a.x, b.y - a.y)
                    if v == (0.0, 0.0):
                        v = (0.0, 1.0)
                    push = (room - d) * .25
                    if not a.boss:
                        a.x, a.y = a.x - v[0] * push, a.y - v[1] * push
                    if not b.boss:
                        b.x, b.y = b.x + v[0] * push, b.y + v[1] * push

    def _wounds(self, unit):
        """Une plaie se referme dès que la vie remonte assez. Sinon, elle s'ouvre d'un coup."""
        for row in list(unit.wounds):
            until, close_at, raw, source = row
            if unit.hp >= close_at * unit.hp_max - 1e-9:
                unit.wounds.remove(row)
                self.emit("sewn", uid=unit.uid)
            elif self.now >= until - 1e-9:
                unit.wounds.remove(row)
                self._damage(self.units[source], unit, raw, dot=True, via="wound")
                if not unit.alive:
                    return

    def _upkeep(self, unit):
        for kind in list(unit.statuses):
            row = unit.statuses.get(kind)
            if row is None:
                continue
            if kind in DOTS or kind == "regen":
                if self.now >= row.next_tick - 1e-9 and row.next_tick <= row.until + 1e-9:
                    row.next_tick += 1.0
                    source = self.units.get(row.source) or unit
                    if kind == "regen":
                        self._heal(source, unit, source.power * row.value / 100)
                    else:
                        self._damage(source, unit, source.power * row.value / 100, None, dot=True)
                    if not unit.alive:
                        return
            if self.now >= row.until - 1e-9:
                unit.statuses.pop(kind, None)
        rule = self.c["endurance"]
        if unit.kind == "player" and self.now - unit.spent_at >= rule["regen_delay_s"]:
            unit.endurance = min(rule["max"], unit.endurance + rule["regen_per_s"] * self.dt)
        rule = self.c["stagger"]
        if unit.poise and self.now - unit.poise_hit >= rule["poise_regen_delay_s"]:
            unit.poise = max(0.0, unit.poise - rule["poise_regen_per_s"] * self.dt)
        if unit.expires is not None and self.now >= unit.expires:
            self._die(unit, None)

    def _tick_zones(self):
        for z in list(self.zones):
            source, e = self.units[z["source"]], z["e"]
            if z["follow"]:
                if not source.alive:
                    self.zones.remove(z)
                    continue
                z["x"], z["y"] = source.x, source.y
            if self.now >= z["next"] - 1e-9:
                z["next"] += e["tick_s"]
                for u in list(self.units.values()):
                    if not u.alive or math.sqrt((u.x - z["x"]) ** 2 + (u.y - z["y"]) ** 2) - u.radius > z["r"] or not self._clear(z["x"], z["y"], source, u):
                        continue
                    if self.friendly(source, u) and (e["heal_pct"] or not self.hurts(source, u)):
                        # Un sol qui soigne les siens ne les blesse jamais, même dégâts alliés activés.
                        if e["heal_pct"] and u.kind == "player":
                            self._heal(source, u, source.power * e["heal_pct"] / 100)
                    elif self.hurts(source, u) and not u.has("invulnerable") and not u.has("airborne"):
                        if e["damage_pct"]:
                            self._damage(source, u, source.power * e["damage_pct"] / 100, z["affinity"])
                        if "status" in e:
                            self._status(source, u, e["status"], e["status_value"], e["status_duration_s"])
            if self.now >= z["until"] - 1e-9:
                self.zones.remove(z)

    def step(self):
        """Avance d'un tick et rend les événements produits depuis l'appel précédent."""
        self.tick += 1
        for unit in list(self.units.values()):
            if unit.landing and unit.dash["left"] <= 1e-9:
                self._land(unit)            # avant que les créatures agissent
        for unit in list(self.units.values()):
            if unit.alive and unit.kind != "player":
                self._think(unit)
        for unit in list(self.units.values()):
            if not unit.alive:
                continue
            if unit.action and self.now >= unit.action["end"] - 1e-9:
                action, unit.action = unit.action, None
                self._resolve(unit, action)
            if unit.alive:
                self._advance(unit)
            if unit.alive:
                self._upkeep(unit)
            if unit.alive:
                self._canon(unit)
            if unit.alive and unit.wounds:
                self._wounds(unit)
        self._separate()
        self._tick_zones()
        if self.room:
            self.room.step()
        for unit in self.units.values():
            unit.intents = 0
        self.corpses = [c for c in self.corpses if self.now - c[2] < 30]
        out, self.events = self.events, []
        return out

    def outcome(self):
        if not any(u.alive for u in self.units.values() if u.kind == "player"):
            return "defeat"
        if not any(u.alive for u in self.units.values() if u.kind == "creature"):
            return "victory"
        return None

    def digest(self):
        """Résumé stable de l'état, pour comparer deux exécutions ou deux langages."""
        return [(u.uid, u.alive, round(u.x, 4), round(u.y, 4), round(u.hp, 3), u.gauge) for u in self.units.values()] + [self.rng.state]
