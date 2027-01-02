"""Joueurs artificiels pour les simulations.

Ils ne passent que par les intentions du moteur, comme un client. `skill` va de 0
à 1 : part des attaques annoncées qu'ils lisent à temps, et rapidité de leurs
choix. Ce ne sont pas des joueurs réels : leurs résultats comparent des réglages,
ils ne prédisent pas un taux de réussite en jeu.

`human` va de 0 à 1. À 0, les robots se coordonnent sans jamais se gêner. À 1,
ils hésitent entre deux gestes, voient les blessures avec retard, lisent moins
bien une mêlée confuse, coupent la même attaque à deux ou comptent l'un sur
l'autre. En duel, les tireurs gardent aussi leurs distances. Les valeurs
ci-dessous sont des hypothèses, à recaler sur de vraies parties.

`team` dit s'ils répondent ensemble aux coups d'équipe : se rejoindre pour partager,
encaisser à la place des autres, soigner une plaie, briser un rempart. À faux, chacun
joue pour soi : même adresse, même équipement, aucune entraide.
"""
import math

from . import temper
from .engine import SURE_SHAPES, Rng, gap, unit_vector

INTERRUPT = {"blade": "ab_sword_5", "axe": "ab_axe_5", "staff": "ab_staff_5", "necromancer": "ab_bell_5", "bow": "ab_bow_5"}
MELEE = ("blade", "axe")
ROTATION = {
    "blade": ("ab_sword_8", "ab_sword_2", "ab_voie_kwang_l", "ab_sword_4", "ab_sword_6", "ab_sword_1"),
    "axe": ("ab_axe_8", "ab_axe_2", "ab_voie_kwang_l", "ab_axe_4", "ab_axe_6", "ab_axe_1"),
    "staff": ("ab_voie_voyageur_l", "ab_staff_6", "ab_staff_1"),
    "necromancer": ("ab_bell_3", "ab_bell_8", "ab_bell_2", "ab_voie_yin_l", "ab_bell_7", "ab_bell_6", "ab_bell_1"),
    "bow": ("ab_bow_8", "ab_bow_6", "ab_voie_yin_l", "ab_bow_7", "ab_bow_2", "ab_bow_3", "ab_bow_1"),
}
ESCAPE = {"staff": ("ab_staff_4",), "necromancer": ("ab_bell_5", "ab_bell_4"), "bow": ("ab_bow_4",)}
PAUSE_S, PAUSE_UNSKILLED_S = .08, .5            # pause au plus entre deux gestes
SIGHT_S, SIGHT_UNSKILLED_S = .3, .8             # retard avec lequel une blessure est vue
CLUTTER, CLUTTER_MAX = .035, .35                # lecture perdue par combattant de plus à l'écran
TRUST = .8                                      # part des maladroits qui comptent sur un autre pour couper
EARLY = .5                                      # part des maladroits qui esquivent trop tôt
VOIE = {"blade": "kwang", "axe": "kwang", "staff": "voyageur", "necromancer": "yin", "bow": "yin"}


class Bot:
    def __init__(self, fight, unit, skill, seed, duel=False, human=0.0, team=True):
        self.team, self.meet = team, None
        self.f, self.u, self.skill, self.duel, self.human = fight, unit, skill, duel, human
        self.cls = unit.stats["class_id"]
        self.rng = Rng(seed * 7919 + unit.uid * 104729 + 1)
        self.seen, self.next_think = {}, 0.0
        self.done = 0
        self.plans, self.sight, self.looked = {}, {}, -99.0

    def can(self, ability_id):
        return self.f.ready(self.u, ability_id) is None

    def use(self, ability_id, target=None, point=None):
        return self.can(ability_id) and self.f.cast(self.u.uid, ability_id, target.uid if target else None, point)[0]

    def reads(self, foe):
        """Décide une fois par geste adverse si ce joueur l'a lu."""
        key = (foe.uid, foe.action["id"], foe.action["start"])
        if key not in self.seen:
            crowd = sum(x.alive and x.kind != "summon" for x in self.f.units.values()) - 2 if self.human else 0
            self.seen[key] = self.rng.next() < self.skill * (1 - self.human * min(CLUTTER_MAX, CLUTTER * max(0, crowd)))
        return self.seen[key]

    def defend(self, foes):
        f, u = self.f, self.u
        for foe in foes:
            act = foe.action
            if not act or not self.reads(foe):
                continue
            left = act["end"] - f.now
            if act["ability"].get("interruptible") and f.now - act["start"] >= (.35 if not self.human else .2):
                stop = INTERRUPT[self.cls]
                if stop in u.stats["abilities"]:
                    if self.human:
                        self.plan(foe, act, stop)
                    elif self.use(stop, foe):
                        return True
            kind = act["ability"]["shape"]["type"]
            if kind == "brunt" and act["target"] == u.uid and self.team and self.brace(foe, left):
                return True
            if kind in SURE_SHAPES or kind == "ally" or left > (self.early(foe, act) if self.human else .3):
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

    def brace(self, foe, left):
        """Un coup de rempart arrive sur soi : garde au dernier instant, sinon tout ce qui protège."""
        u = self.u
        if self.cls == "blade":
            return left <= .3 and self.use("ab_sword_3", None, (foe.x, foe.y))
        return left <= 1.2 and ((self.cls == "axe" and self.use("ab_axe_3")) or (self.cls == "bow" and u.shield <= 0 and self.use("ab_bow_4")) or
                                (self.cls == "staff" and u.shield <= 0 and self.use("ab_staff_3", u)))

    def orders(self, friends, foes):
        """Répond aux coups d'équipe. Rend la cible à frapper en priorité, ou rien."""
        self.meet = None
        if not self.team:
            return None
        first = None
        for foe in foes:
            act = foe.action
            if not act or act["ability"].get("team_min", 1) < 2 or not self.hears((foe.uid, act["id"], act["start"])):
                continue
            ab, kind = act["ability"], act["ability"]["shape"]["type"]
            if kind == "share":
                mark = self.f.units.get(act["target"])
                if mark and mark.alive:
                    self.meet = (mark, .6 * ab["shape"]["radius_m"])
            if "ward" in ab:
                first = foe
        return first

    def tend(self, friends, foes):
        """Soigneur : une plaie ouverte ou un allié visé par un coup de rempart passent avant tout."""
        if self.cls != "staff" or not self.team:
            return False
        torn = [x for x in friends if x.wounds and self.hears((x.uid, "wound", x.wounds[0][0]))]
        if torn:
            x = min(torn, key=lambda x: (x.wounds[0][0], x.uid))
            if self.use("ab_staff_2", x) or self.use("ab_staff_7") or self.use("ab_staff_3", x) or (self.u.gauge >= 5 and self.use("ab_staff_8", x)):
                return True
        for foe in foes:
            act = foe.action
            if act and act["ability"]["shape"]["type"] == "brunt" and self.hears((foe.uid, act["id"], act["start"])):
                x = self.f.units.get(act["target"])
                if x and x.alive and x.shield <= 0 and self.use("ab_staff_3", x):
                    return True
        return False

    def hears(self, what):
        """Un coup d'équipe s'annonce longtemps, en grand, et l'équipe se parle : on le manque moins qu'un coup ordinaire."""
        key = ("team", *what)
        if key not in self.seen:
            self.seen[key] = self.rng.next() < .5 + .5 * self.skill
        return self.seen[key]

    def plan(self, foe, act, stop):
        """Décide une fois quand couper, sans savoir ce que feront les autres : deux coupures peuvent tomber ensemble, ou aucune."""
        key = (foe.uid, act["id"], act["start"])
        if key in self.plans:
            return
        others = sum(x.alive and x.kind == "player" and x.team == self.u.team for x in self.f.units.values()) - 1
        clumsy = self.human * (1 - self.skill)
        skip = others > 0 and self.rng.next() < clumsy * TRUST
        self.plans[key] = None if skip else (self.f.now + .15 + self.rng.next() * (.25 + 1.2 * clumsy), stop, foe.uid)

    def act_on_plans(self):
        for key, row in self.plans.items():
            if row and self.f.now >= row[0]:
                self.plans[key] = None
                foe = self.f.units.get(row[2])
                # Le geste part même si quelqu'un vient de couper : c'est la coupure gâchée.
                if foe and foe.alive and self.f.now - row[0] < .5 and self.use(row[1], foe):
                    return True
        return False

    def early(self, foe, act):
        key = ("early", foe.uid, act["id"], act["start"])
        if key not in self.seen:
            self.seen[key] = .75 if self.rng.next() < self.human * (1 - self.skill) * EARLY else .3
        return self.seen[key]

    def ratio(self, x):
        """Part de vie de `x`, telle que ce joueur l'a vue la dernière fois."""
        return self.sight.get(x.uid, 1.0) if self.human and x is not self.u else x.hp / x.hp_max

    def look(self, friends):
        if self.human and self.f.now - self.looked >= self.human * (SIGHT_S + SIGHT_UNSKILLED_S * (1 - self.skill)):
            self.looked = self.f.now
            self.sight = {x.uid: x.hp / x.hp_max for x in friends}

    def escape(self, foes):
        """Tireur serré de près : s'échappe, puis reprend ses distances."""
        chaser = min(foes, key=lambda x: gap(self.u, x))
        if gap(self.u, chaser) > 4:
            return False
        away = unit_vector(self.u.x - chaser.x, self.u.y - chaser.y)
        for ability_id in ESCAPE.get(self.cls, ()):
            aimed = ability_id in ("ab_bell_5", "ab_bow_4")
            if ability_id in self.u.stats["abilities"] and self.use(ability_id, chaser if aimed else None, None if aimed else (self.u.x + away[0] * 6, self.u.y + away[1] * 6)):
                return True
        return False

    def sip(self, low, fallen, foes):
        """Boit sa fiole au moment où elle sert, et son remède dès qu'il a quelque chose à soigner."""
        f, u = self.f, self.u
        if u.remedies and f.now >= u.remedy_ready:
            f.potion(u.uid, u.remedy)
        if u.potions < 1 or f.now < u.potion_ready:
            return False
        if u.flask == "sela_dose":
            near = min(fallen, key=lambda x: (gap(u, x), x.uid), default=None)
            return near is not None and f.potion(u.uid, None, near.uid)[0]
        big = any(x.boss for x in foes) and min(gap(u, x) for x in foes) < 10
        life = u.hp / u.hp_max
        when = {"sap_balm": life < .65, "twin_draught": life < .5 or self.ratio(low) < .35, "spring_tide": big, "live_current": big, "shell_brew": life < .6}
        return when.get(u.flask, life < .4) and f.potion(u.uid)[0]

    def support(self, friends, fallen, foes):
        u = self.u
        low = min(friends, key=self.ratio)
        if self.sip(low, fallen, foes):
            return True
        if u.hp < .4 * u.hp_max:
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
        ratio = self.ratio(low)
        hurt = sum(self.ratio(a) < .75 for a in friends)
        if self.human and self.duel:            # seul face à un joueur : attaquer d'abord, se soigner quand ça compte
            return (ratio < .6 and self.use("ab_staff_7")) or (ratio < .5 and self.use("ab_staff_2", low)) or \
                   (ratio < .8 and low.shield <= 0 and self.use("ab_staff_3", low))
        return (hurt >= 2 and self.use("ab_staff_7")) or (ratio < .7 and self.use("ab_staff_2", low)) or \
               (ratio < .85 and low.shield <= 0 and self.use("ab_staff_3", low)) or \
               (ratio < .5 and u.gauge >= 5 and self.use("ab_staff_8", low))

    def think(self):
        f, u = self.f, self.u
        if not u.alive or f.now < self.next_think:
            return
        self.next_think = f.now + .1 + .15 * (1 - self.skill)
        if self.human and u.action is None and u.intents != self.done:
            self.done = u.intents                          # un geste vient de partir : petite pause
            self.next_think += self.human * self.rng.next() * (PAUSE_S + PAUSE_UNSKILLED_S * (1 - self.skill))
        foes = sorted((x for x in f.foes(u) if self.duel or x.team != u.team), key=lambda x: (x.hp, x.uid))
        if not foes:
            return
        if self.human and self.act_on_plans():
            return
        if self.defend(foes):
            return
        if not self.duel and self.manners(foes):
            return
        if self.human and self.duel and self.cls not in MELEE and self.escape(foes):
            return
        everyone = [x for x in f.units.values() if x.kind == "player" and x.team == u.team]
        friends, fallen = [x for x in everyone if x.alive], [x for x in everyone if not x.alive]
        self.look(friends)
        first = None if self.duel else self.orders(friends, foes)
        if not self.duel and self.tend(friends, foes):
            return
        if self.support(friends, fallen, foes):
            return
        # Les renforts d'abord, sauf hors de portée de mêlée.
        small = [x for x in foes if not x.boss]
        if f.room and f.room.type == "shrink" and self.hears(("pens", 0)):      # qui écrit, d'abord
            small = [x for x in small if x.stats.get("creature_id") in f.room.rule["feeders"]] or small
        target = min(small, key=lambda x: (x.hp + 25 * gap(u, x), x.uid)) if small else foes[0]
        target = first or target
        if self.human and self.duel:            # en duel, on vise la personne plutôt que ses échos
            target = min((x for x in foes if x.kind == "player"), key=lambda x: gap(u, x), default=target)
        dist = gap(u, target)
        self.walk(target, dist, foes)
        if f.room and self.place(friends, foes):
            return
        if (target.stats.get("trait") or {}).get("type") == "door":
            return                  # on ne le frappe pas : on attend son appel pour y répondre
        if (target.stats.get("trait") or {}).get("type") == "canon" and self.skill > .6 and target.sung_at >= 0 and f.now >= target.hush_ready:
            return                  # toute l'équipe se tait, le temps qu'il perde sa voix
        again = target.last_hit.get(u.uid, (None,))[0] if (target.stats.get("trait") or {}).get("type") == "echo" and self.skill > .6 else None
        if f.room and f.room.type == "refrain" and self.skill > .6:
            last, at, times = f.room.last.get(u.uid, (None, 0, 0))
            again = last if times + 1 >= f.room.rule["times"] and f.now - at < f.room.rule["rest_s"] else None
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
            if self.human and self.duel and ability_id in ("ab_sword_4", "ab_axe_4") and dist < 3.5:
                continue                    # on garde son bond pour rattraper un tireur
            if self.use(ability_id, None if shape == "self" else target):
                return

    def manners(self, foes):
        """Rend le salut du garde qui le vise, et répond au boss qui attend la relève."""
        f, u = self.f, self.u
        if f.now < u.cooldowns.get("salute", 0):
            return False
        for foe in foes:
            act = foe.action
            want = act["ability"].get("salute") if act else None
            if want is None or not self.reads(foe):
                continue
            if "beside_m" in want:
                if f._beside(u, foe, act, want):
                    return f.salute(u.uid, foe.uid)[0]
                if gap(u, foe) < 8 and not u.action:       # il contourne pour se mettre à côté
                    side = (-act["dir"][1], act["dir"][0])
                    way = 1 if (u.x - foe.x) * side[0] + (u.y - foe.y) * side[1] >= 0 else -1
                    spot = foe.radius + u.radius + 1.5
                    f.move(u.uid, *unit_vector(foe.x + side[0] * way * spot - u.x, foe.y + side[1] * way * spot - u.y))
                    return True
            elif act["target"] == u.uid and not act.get("held") and f.now - act["start"] <= want["window_s"]:
                return f.salute(u.uid, foe.uid)[0]
        return False

    def place(self, friends, foes):
        """Suit la règle de la salle, quand il l'a comprise. Vrai si elle l'occupe tout entier."""
        f, u, room = self.f, self.u, self.f.room
        if room.type == "hush" and room.quiet:
            if self.hears(("hush", math.floor(f.now / (room.rule["loud_s"] + room.rule["quiet_s"])))):
                f.move(u.uid, 0, 0)
        elif room.type == "sweep" and room.at is not None:
            if self.hears(("chain", room.round)) and room.inside(u, .4):
                a = math.radians(room.angle)
                side = 1 if u.x * math.sin(a) - u.y * math.cos(a) >= 0 else -1
                f.move(u.uid, side * math.sin(a), -side * math.cos(a))
        elif room.type == "lamp" and self.team and len(friends) > 1:
            awake = sum(x.kind == "creature" and not x.boss for x in foes)
            mine = "staff" if any(x.stats["class_id"] == "staff" for x in friends) else min(x.stats["class_id"] for x in friends)
            if room.carrier == u.uid:
                if awake < 2:
                    f.carry(u.uid, False)
                    return False
                x, y = sum(z.x for z in foes) / len(foes), sum(z.y for z in foes) / len(foes)
                f.move(u.uid, *(unit_vector(x - u.x, y - u.y) if abs(x - u.x) + abs(y - u.y) > 2.5 else (0, 0)))       # au milieu des bêtes
                return True
            if room.carrier is None and room.left > 2 and awake >= 2 and self.cls == mine and self.hears(("lamp", 0)):
                if gap(u, room) <= room.rule["reach_m"] - .3:
                    return f.carry(u.uid, True)[0]
                f.move(u.uid, *unit_vector(room.x - u.x, room.y - u.y))
        elif room.type in ("haven", "gather", "posts", "call", "replay") and room.at is not None:
            return self.keep_date(friends, room)
        elif room.type == "tide" and room.flow:
            a = math.radians(room.angle)
            down = u.x * math.cos(a) + u.y * math.sin(a)
            if self.hears(("flow", math.floor(f.now / (room.rule["slack_s"] + room.rule["flow_s"])))):       # s'ancrer, ou remonter quand le mur approche
                f.move(u.uid, *((-math.cos(a), -math.sin(a)) if down > room.hall - 3 * room.rule["edge_m"] else (0, 0)))
        elif room.type == "tremor" and room.deep and not room.shook:
            turn = math.floor(f.now / (room.rule["calm_s"] + room.rule["breath_s"]))
            return room.blows >= room.most() - len(friends) and self.hears(("breath", turn))
        elif room.type == "chase" and gap(u, room) < room.rule["radius_m"] + 1.5 and self.hears(("chase", math.floor(f.now / 5))):
            f.move(u.uid, *unit_vector(u.x - room.x, u.y - room.y))
        return False

    def keep_date(self, friends, room):
        """Un rendez-vous de la salle : chacun va où il faut, s'il a compris."""
        f, u, r = self.f, self.u, room.rule
        if not self.hears((room.type, room.round)):
            return False
        rank = [x.uid for x in sorted(friends, key=lambda x: x.uid)].index(u.uid)
        goal, near = None, .6 * r.get("radius_m", 1)
        if room.type == "haven" and rank // r["holds"] < len(room.marks):
            goal = room.marks[rank // r["holds"]]
        elif room.type == "posts" and rank < len(room.marks):
            goal = room.marks[rank]
        elif room.type == "gather" and len(friends) > 1:
            other = friends[0] if room.mode == "near" and friends[0] is not u else min((x for x in friends if x is not u), key=lambda x: (gap(u, x), x.uid))
            if room.mode == "near":
                goal = None if friends[0] is u else (other.x, other.y)
            elif gap(u, other) < r["radius_m"] + 1:
                f.move(u.uid, *(unit_vector(u.x - other.x, u.y - other.y) if gap(u, other) > .1 else (math.cos(rank * 2.1), math.sin(rank * 2.1))))
        elif room.type == "replay":
            for x, y in room.marks:
                if math.sqrt((u.x - x) ** 2 + (u.y - y) ** 2) < r["radius_m"] + .5:
                    away = unit_vector(u.x - x, u.y - y)
                    f.move(u.uid, *(away if away != (0.0, 0.0) else (math.cos(rank * 2.1), math.sin(rank * 2.1))))
                    break
        elif room.type == "call" and not room.answered and f.now >= u.cooldowns.get("salute", 0):
            named = f.units[room.named]
            if (named is u) == (r["who"] == "self"):
                if gap(u, named) < 7:
                    return f.salute(u.uid, named.uid)[0]
                goal = (named.x, named.y)
        if goal:
            far = math.sqrt((u.x - goal[0]) ** 2 + (u.y - goal[1]) ** 2) > near
            f.move(u.uid, *(unit_vector(goal[0] - u.x, goal[1] - u.y) if far else (0, 0)))
        return False

    def walk(self, target, dist, foes):
        f, u = self.f, self.u
        if self.meet:                           # se rejoindre passe avant sa place habituelle
            mark, near = self.meet
            f.move(u.uid, *(unit_vector(mark.x - u.x, mark.y - u.y) if mark is not u and gap(u, mark) > near else (0, 0)))
            return
        to = unit_vector(target.x - u.x, target.y - u.y)
        if self.cls in MELEE:
            f.move(u.uid, *(to if dist > u.radius + target.radius + .9 else (0, 0)))
            return
        chaser = min(foes, key=lambda x: gap(u, x))
        if gap(u, chaser) < (7 if self.human and self.duel else 4) and not u.action:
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


def tempered(ref, gear, tiers):
    """La même tenue, chaque pièce trempée `tiers` fois, ou autant qu'elle le supporte."""
    rules = ref.raw["equipment"]["temper"]
    return {slot: temper.name(i, min(tiers, temper.most(rules, ref.items[i]))) for slot, i in gear.items()}


def build(ref, class_id, level, rarity):
    """`rarity` : « rare », ou « rare+3 » pour la même tenue trempée trois fois."""
    ranks, mutations = spend_points(ref, class_id, level)
    rarity, _, tiers = rarity.partition("+")
    return {"class_id": class_id, "voie": VOIE[class_id], "level": level, "gear": tempered(ref, gear_for(ref, class_id, rarity, level), int(tiers or 0)),
            "ranks": ranks, "mutations": mutations}


def make(ref, class_id, level, rarity):
    return ref.character(**build(ref, class_id, level, rarity))
