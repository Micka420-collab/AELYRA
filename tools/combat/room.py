"""Règle propre à une salle de donjon. Sans règle, le combat est exactement celui de toujours.

Chaque règle se lit dans `dungeons.json` (`rule` d'une rencontre). Trois servent au premier donjon :

- `hush` : le lieu fait du bruit, puis se tait. Qui marche pendant le silence est entendu, et quelqu'un vient.
- `lamp` : une lampe à porter. Les bêtes proches frappent moins fort, et celles qu'on laisse tranquilles s'arrêtent.
  Qui la porte n'attaque pas.
- `sweep` : une chaîne se tend à rythme fixe et fauche une bande de la salle, bêtes comprises.

Cinq sont des rendez-vous, annoncés `warn_s` avant leur heure :

- `haven` : des abris s'ouvrent, chacun pour quelques personnes. Qui reste dehors est touché.
- `gather` : se tenir près de quelqu'un, ou loin de tous. N'existe pas pour une personne entrée seule.
- `posts` : tenir plusieurs endroits à la même heure. Réussi, les créatures chancellent ; manqué, tout le monde est touché.
- `call` : un nom est appelé. Quelqu'un d'autre salue cette personne (`who: other`), ou elle refuse elle-même (`self`).
- `replay` : le lieu rejoue où les gens se tenaient `ago_s` plus tôt. Il ne faut plus y être.

Cinq durent tout le combat :

- `tide` : un courant emporte ce qui bouge. Qui ne marche pas s'ancre. Le mur, en aval, fait mal.
- `shrink` : la salle rétrécit tant que certaines créatures écrivent. Les frapper les interrompt.
- `tremor` : pendant que le lieu respire, trop de coups le font trembler.
- `chase` : une coulée suit la dernière personne qui a couru, et brûle tout ce qu'elle touche.
- `refrain` : la même technique `times` fois de suite, sans souffler `rest_s`, et elle revient sur qui l'a lancée.

Le lieu n'est pas une unité : il ne se vise pas, ne se soigne pas et ne compte pas dans l'issue du combat.
"""
import math

from .engine import Unit, gap

PLACE = {"hp": 1, "power": 0, "armor": 0}
TIMED = ("sweep", "haven", "gather", "posts", "call", "replay")
NEEDS_WALLS = ("tide", "shrink")
BITE = 10                                  # en pas : un mal continu mord deux fois par seconde


class Room:
    def __init__(self, fight, rule, hp=1.0, power=1.0, hall=None):
        """`hp` et `power` : mêmes réglages de groupe que les créatures de la rencontre. `hall` : rayon de la salle."""
        self.f, self.rule, self.type, self.hp, self.power = fight, rule, rule["type"], hp, power
        self.place = Unit(0, -1, "place", PLACE, 0, 0)
        self.hall = hall
        self.round = 0                                   # tours déjà annoncés
        if self.type == "hush":
            self.quiet, self.calls, self.told = False, 0, False
            self.steps, self.was = {}, {}
        elif self.type == "lamp":
            self.x, self.y = float(rule["at"][0]), float(rule["at"][1])
            self.carrier, self.left = None, rule["burn_s"]
        elif self.type in TIMED:
            self.at, self.angle = None, 0
            self.marks, self.named, self.answered, self.mode, self.seen = [], None, False, None, []
        elif self.type == "tide":
            self.flow, self.angle = False, 0
        elif self.type == "shrink":
            self.radius, self.state = hall, "open"
        elif self.type == "tremor":
            self.deep, self.shook, self.blows, self.last = False, False, 0, {}
        elif self.type == "chase":
            self.x, self.y = float(rule["at"][0]), float(rule["at"][1])
            self.runner = None
        elif self.type == "refrain":
            self.last = {}

    # -- questions du moteur -------------------------------------------------
    def edge(self):
        """Rayon où l'on peut se tenir."""
        return self.radius if self.type == "shrink" else self.f.arena

    def busy(self, unit):
        """Cette personne a-t-elle les mains prises ?"""
        return self.type == "lamp" and self.carrier == unit.uid

    def lit(self, unit):
        """Cette bête est-elle dans la lumière ? Un boss n'y est pas sensible."""
        if self.type != "lamp" or self.carrier is None or unit.kind != "creature" or unit.boss:
            return False
        return math.sqrt((unit.x - self.x) ** 2 + (unit.y - self.y) ** 2) - unit.radius <= self.rule["calm_m"]

    def calm(self, unit):
        """Dans la lumière, et personne ne l'a frappée depuis peu : elle ne commence aucun geste et ne marche plus."""
        return self.lit(unit) and self.f.now - unit.hurt_at >= self.rule["wake_s"]

    # -- demande d'un joueur -------------------------------------------------
    def carry(self, unit, on):
        if self.type != "lamp":
            return False, "rien à prendre"
        if not on:
            if self.carrier != unit.uid:
                return False, "mains vides"
            self._drop()
            return True, "ok"
        if self.carrier is not None:
            return False, "déjà prise"
        if self.left <= 0:
            return False, "éteinte"
        if unit.has("stun") or unit.action or unit.dash:
            return False, "occupé"
        if math.sqrt((unit.x - self.x) ** 2 + (unit.y - self.y) ** 2) > self.rule["reach_m"]:
            return False, "hors de portée"
        self.carrier = unit.uid
        self.f.emit("lamp", uid=unit.uid, state="taken", left=round(self.left, 2))
        return True, "ok"

    def _drop(self, state="dropped"):
        uid, self.carrier = self.carrier, None
        self.f.emit("lamp", uid=uid, state=state, left=round(self.left, 2))

    # -- pas de simulation ---------------------------------------------------
    def step(self):
        """Appelé à la fin de chaque pas, quand tout le monde a bougé."""
        getattr(self, "_" + self.type)()

    def _strike(self, hit, part):
        """Le lieu touche ces personnes d'une part de leur vie, sans jamais devenir une cible."""
        for u in hit:
            if u.alive and not u.has("invulnerable"):
                self.f._damage(self.place, u, part * self.power * u.hp_max, dot=True, via="room")

    def _people(self):
        return [u for u in self.f.units.values() if u.alive and u.kind == "player"]

    def _hush(self):
        f, r = self.f, self.rule
        turn = r["loud_s"] + r["quiet_s"]
        into = f.now - turn * math.floor(f.now / turn + 1e-9)
        quiet = into >= r["loud_s"] - 1e-9
        if quiet != self.quiet:
            self.quiet = quiet
            self.told = False
            self.steps.clear()
            f.emit("hush" if quiet else "loud", uid=0, duration=r["quiet_s"] if quiet else r["loud_s"])
        listening = quiet and into >= r["loud_s"] + r["grace_s"] - 1e-9
        for u in self._people():
            old, self.was[u.uid] = self.was.get(u.uid), (u.x, u.y)
            if not listening or self.told or old is None or f.now < u.shoved_until:      # être projeté ne compte pas comme un pas
                continue
            self.steps[u.uid] = self.steps.get(u.uid, 0.0) + math.sqrt((u.x - old[0]) ** 2 + (u.y - old[1]) ** 2)
            if self.steps[u.uid] > r["steps_m"]:
                self.told = True
                f.emit("heard", uid=u.uid)
                if self.calls < r["calls"]["max"]:
                    self.calls += 1
                    x, y = r["calls"]["at"]
                    f.add_creature(f.ref.creature(r["calls"]["creature_id"], hp_mult=self.hp, power_mult=self.power), x, y).threat[u.uid] = 1.0

    def _lamp(self):
        if self.carrier is None:
            return
        u = self.f.units[self.carrier]
        if not u.alive or u.has("stun"):
            self._drop()
            return
        self.x, self.y = u.x, u.y
        self.left -= self.f.dt
        if self.left <= 1e-9:
            self.left = 0.0
            self._drop("out")

    def _appointment(self, announce, strike):
        """Rendez-vous réguliers : annoncés `warn_s` avant, tenus à l'heure. L'annonce rend faux si ce tour n'a pas lieu."""
        f, r = self.f, self.rule
        if self.at is None:
            due = r["first_s"] + self.round * r["period_s"]
            if f.now >= due - r["warn_s"] - 1e-9:
                turn, self.round = self.round, self.round + 1
                if announce(turn, round(due, 3)) is not False:
                    self.at = due
        elif f.now >= self.at - 1e-9:
            self.at = None
            strike()

    def _alone(self):
        """Entrée seule : une règle qui demande quelqu'un d'autre ne la concerne pas. Une personne à terre compte encore."""
        return sum(u.kind == "player" and not u.gone for u in self.f.units.values()) < 2

    def _sweep(self):
        f, r = self.f, self.rule

        def announce(turn, at):
            self.angle = r["angles_deg"][turn % len(r["angles_deg"])]
            f.emit("chain", uid=0, angle=self.angle, width=r["width_m"], at=at)

        def strike():
            hit = [u for u in list(f.units.values()) if u.alive and self.inside(u) and not u.has("invulnerable")]
            f.emit("sweep", uid=0, angle=self.angle, targets=[u.uid for u in hit])
            for u in hit:
                if u.boss:                               # trop lourd pour tomber : il perd l'équilibre, et le geste qu'il préparait
                    f._poise(u, r["boss_poise"])
                    continue
                part = r["player_hp"] * self.power if u.kind == "player" else r["creature_hp"]
                f._damage(self.place, u, part * u.hp_max, dot=True, via="room")
                u.threat.pop(0, None)
        self._appointment(announce, strike)

    def _haven(self):
        f, r = self.f, self.rule

        def announce(turn, at):
            self.marks = [r["spots"][(turn + i) % len(r["spots"])] for i in range(r["open"])]
            f.emit("haven", uid=0, spots=self.marks, at=at)

        def strike():
            people, safe = self._people(), set()
            for x, y in self.marks:
                near = sorted((math.sqrt((u.x - x) ** 2 + (u.y - y) ** 2), u.uid) for u in people if u.uid not in safe)
                safe.update(uid for d, uid in near[:r["holds"]] if d <= r["radius_m"])
            self.marks = []
            self._out([u for u in people if u.uid not in safe])
        self._appointment(announce, strike)

    def _out(self, hit):
        self.f.emit("struck", uid=0, targets=[u.uid for u in hit])
        self._strike(hit, self.rule["player_hp"])

    def _gather(self):
        f, r = self.f, self.rule

        def announce(turn, at):
            if self._alone():
                return False
            self.mode = r["modes"][turn % len(r["modes"])]
            f.emit("gather", uid=0, mode=self.mode, at=at)

        def strike():
            people = self._people()
            # Rester près d'une personne tombée compte : on ne punit pas qui a perdu les siens.
            others = [o for o in f.units.values() if o.kind == "player" and not o.gone] if self.mode == "near" else people
            close = {u.uid for u in people for o in others if o is not u and gap(u, o) <= r["radius_m"]}
            self._out([u for u in people if (u.uid in close) != (self.mode == "near")])
        self._appointment(announce, strike)

    def _posts(self):
        f, r = self.f, self.rule

        def announce(turn, at):
            self.marks = r["spots"][:max(1, min(len(r["spots"]), len(self._people())))]
            f.emit("posts", uid=0, spots=self.marks, at=at)

        def strike():
            people = self._people()
            kept = sum(any(math.sqrt((u.x - x) ** 2 + (u.y - y) ** 2) <= r["radius_m"] for u in people) for x, y in self.marks)
            done, self.marks = kept == len(self.marks), []
            if not done:
                return self._out(people)
            f.emit("kept", uid=0)
            for u in list(f.units.values()):
                if u.alive and u.kind == "creature":
                    f._poise(u, r["boss_poise"] if u.boss else u.stats["poise_max"])
        self._appointment(announce, strike)

    def _call(self):
        f, r = self.f, self.rule

        def announce(turn, at):
            people = self._people()
            if len(people) < (2 if r["who"] == "other" else 1):         # sans personne pour répondre, aucun nom n'est appelé
                return False
            u = people[turn % len(people)]
            self.named, self.answered = u.uid, False
            f.emit("named", uid=u.uid, at=at)
            if r["sleep"]:
                f._cancel(u)
                f._status(self.place, u, "stun", 1, r["warn_s"])

        def strike():
            u, self.named = f.units[self.named], None
            if u.alive and not self.answered:
                self._out([u])
        self._appointment(announce, strike)

    def hailed(self, unit, target):
        """Quelqu'un salue une personne : « answered » si le lieu attendait cela, « none » si ce n'est que de la politesse."""
        if self.type != "call" or self.named != target.uid or self.answered or (unit is target) != (self.rule["who"] == "self"):
            return "none"
        self.answered = True
        target.statuses.pop("stun", None)
        self.f._heal(unit, target, self.rule["heal_hp"] * target.hp_max)
        return "answered"

    def _replay(self):
        f, r = self.f, self.rule
        if f.tick % BITE == 0:                               # le lieu regarde deux fois par seconde
            self.seen = [row for row in self.seen if row[0] > f.now - r["ago_s"] - 1] + [(f.now, [(u.x, u.y) for u in self._people()])]

        def announce(turn, at):
            self.marks = next((spots for when, spots in reversed(self.seen) if when <= f.now - r["ago_s"] + 1e-9), [])
            if not self.marks:
                return False
            f.emit("replay", uid=0, spots=self.marks, at=at)

        def strike():
            hit = [u for u in self._people() if any(math.sqrt((u.x - x) ** 2 + (u.y - y) ** 2) <= r["radius_m"] for x, y in self.marks)]
            self.marks = []
            self._out(hit)
        self._appointment(announce, strike)

    def _tide(self):
        f, r = self.f, self.rule
        turn = r["slack_s"] + r["flow_s"]
        n = math.floor(f.now / turn + 1e-9)
        flow = f.now - turn * n >= r["slack_s"] - 1e-9
        if flow != self.flow:
            self.flow = flow
            self.angle = r["angles_deg"][int(n) % len(r["angles_deg"])]
            f.emit("flow" if flow else "slack", uid=0, angle=self.angle, duration=r["flow_s"] if flow else r["slack_s"])
        if not flow:
            return
        dx, dy = math.cos(math.radians(self.angle)), math.sin(math.radians(self.angle))
        for u in list(f.units.values()):
            if not u.alive or u.boss:
                continue
            still = u.kind == "player" and u.wish == (0.0, 0.0) and not u.dash
            pull = r["speed_mps"] * (r["brace"] if still else 1) * f.dt
            u.x, u.y = u.x + dx * pull, u.y + dy * pull
            f._keep(u)
            if u.kind == "player" and f.tick % BITE == 0 and u.x * dx + u.y * dy >= self.hall - r["edge_m"]:
                self._strike([u], r["edge_hp"] / 2)

    def _shrink(self):
        f, r = self.f, self.rule
        pens = [u for u in f.units.values() if u.alive and u.kind == "creature" and u.stats["creature_id"] in r["feeders"]]
        state = "open" if not pens else "closing" if any(f.now - u.hurt_at >= r["wake_s"] for u in pens) else "held"
        if state != self.state:
            self.state = state
            f.emit("wall", uid=0, state=state, radius=round(self.radius, 2))
        if state == "closing":
            self.radius = max(r["to_m"], self.radius - r["rate_mps"] * f.dt)
        elif state == "open":
            self.radius = min(self.hall, self.radius + 2 * r["rate_mps"] * f.dt)
        for u in list(f.units.values()):
            if u.alive and math.sqrt(u.x ** 2 + u.y ** 2) > self.radius:
                f._keep(u)
                if u.kind == "player" and state == "closing" and f.tick % BITE == 0:
                    self._strike([u], r["pinch_hp"] / 2)

    def _tremor(self):
        f, r = self.f, self.rule
        turn = r["calm_s"] + r["breath_s"]
        deep = f.now - turn * math.floor(f.now / turn + 1e-9) >= r["calm_s"] - 1e-9
        if deep != self.deep:
            self.deep, self.shook, self.blows = deep, False, 0
            f.emit("breath" if deep else "calm", uid=0, duration=r["breath_s"] if deep else r["calm_s"], most=self.most())

    def most(self):
        """Coups que le lieu supporte pendant une respiration."""
        return self.rule["blows"] * sum(u.kind == "player" and not u.gone for u in self.f.units.values())

    def landed(self, unit, ability_id, amount):
        """Une personne vient de toucher une créature."""
        f = self.f
        if unit.kind != "player" or self.type not in ("tremor", "refrain"):
            return
        before, at, times = self.last.get(unit.uid, (None, -99.0, 0))
        if at == f.now:                                      # un même geste peut toucher plusieurs cibles
            return
        times = times + 1 if before == ability_id and f.now - at < self.rule.get("rest_s", 0) - 1e-9 else 1
        self.last[unit.uid] = (ability_id, f.now, times)
        if self.type == "refrain":
            if times >= self.rule["times"] and amount > 0:
                f.emit("refrain", uid=unit.uid, ability=ability_id)
                f._damage(self.place, unit, min(amount * self.rule["ratio"], self.rule["most_hp"] * unit.hp_max), dot=True, via="room")
        elif self.deep and not self.shook:
            self.blows += 1
            if self.blows > self.most():
                self.shook = True                            # une seule secousse par respiration
                f.emit("quake", uid=0)
                self._out(self._people())

    def ran(self, unit):
        """Une personne vient de courir ou de bondir."""
        if self.type == "chase" and unit.kind == "player" and self.runner != unit.uid:
            self.runner = unit.uid
            self.f.emit("chase", uid=unit.uid)

    def _chase(self):
        f, r = self.f, self.rule
        u = f.units.get(self.runner)
        if u and u.alive:
            dist = math.sqrt((u.x - self.x) ** 2 + (u.y - self.y) ** 2)
            step = min(dist, r["speed_mps"] * f.dt)
            if dist > 1e-9:
                self.x, self.y = self.x + (u.x - self.x) * step / dist, self.y + (u.y - self.y) * step / dist
        if f.tick % BITE:
            return
        for u in list(f.units.values()):
            if u.alive and not u.boss and u.kind != "summon" and math.sqrt((u.x - self.x) ** 2 + (u.y - self.y) ** 2) - u.radius <= r["radius_m"]:
                if u.kind == "player":
                    self._strike([u], r["player_hp"] / 2)
                else:
                    f._damage(self.place, u, r["creature_hp"] / 2 * u.hp_max, dot=True, via="room")
                    u.threat.pop(0, None)

    def _refrain(self):
        """Rien à chaque pas : tout se joue dans `landed`."""

    def inside(self, unit, margin=0.0):
        """Cette unité dépasse-t-elle dans la bande que la chaîne va faucher ?"""
        a = math.radians(self.angle)
        return abs(unit.x * math.sin(a) - unit.y * math.cos(a)) <= self.rule["width_m"] / 2 + unit.radius + margin
