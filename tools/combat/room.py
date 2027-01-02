"""Règle propre à une salle de donjon. Sans règle, le combat est exactement celui de toujours.

Trois règles, chacune lue dans `dungeons.json` (`rule` d'une rencontre) :

- `hush` : le lieu fait du bruit, puis se tait. Qui marche pendant le silence est entendu, et quelqu'un vient.
- `lamp` : une lampe à porter. Les bêtes proches frappent moins fort, et celles qu'on laisse tranquilles s'arrêtent.
  Qui la porte n'attaque pas.
- `sweep` : une chaîne se tend à rythme fixe et fauche une bande de la salle, bêtes comprises.

Le lieu n'est pas une unité : il ne se vise pas, ne se soigne pas et ne compte pas dans l'issue du combat.
"""
import math

from .engine import Unit

PLACE = {"hp": 1, "power": 0, "armor": 0}


class Room:
    def __init__(self, fight, rule, hp=1.0, power=1.0):
        """`hp` et `power` : mêmes réglages de groupe que les créatures de la rencontre."""
        self.f, self.rule, self.type, self.hp, self.power = fight, rule, rule["type"], hp, power
        self.place = Unit(0, -1, "place", PLACE, 0, 0)
        self.round = 0                                   # tours déjà annoncés
        if self.type == "hush":
            self.quiet, self.calls, self.told = False, 0, False
            self.steps, self.was = {}, {}
        elif self.type == "lamp":
            self.x, self.y = float(rule["at"][0]), float(rule["at"][1])
            self.carrier, self.left = None, rule["burn_s"]
        elif self.type == "sweep":
            self.at, self.angle = None, 0

    # -- questions du moteur -------------------------------------------------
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

    def _sweep(self):
        f, r = self.f, self.rule
        if self.at is None:
            due = r["first_s"] + self.round * r["period_s"]
            if f.now >= due - r["warn_s"] - 1e-9:
                self.at, self.angle = due, r["angles_deg"][self.round % len(r["angles_deg"])]
                self.round += 1
                f.emit("chain", uid=0, angle=self.angle, width=r["width_m"], at=round(due, 3))
        elif f.now >= self.at - 1e-9:
            self.at = None
            hit = [u for u in list(f.units.values()) if u.alive and self.inside(u) and not u.has("invulnerable")]
            f.emit("sweep", uid=0, angle=self.angle, targets=[u.uid for u in hit])
            for u in hit:
                if u.boss:                               # trop lourd pour tomber : il perd l'équilibre, et le geste qu'il préparait
                    f._poise(u, r["boss_poise"])
                    continue
                part = r["player_hp"] * self.power if u.kind == "player" else r["creature_hp"]
                f._damage(self.place, u, part * u.hp_max, dot=True, via="room")
                u.threat.pop(0, None)

    def inside(self, unit, margin=0.0):
        """Cette unité dépasse-t-elle dans la bande que la chaîne va faucher ?"""
        a = math.radians(self.angle)
        return abs(unit.x * math.sin(a) - unit.y * math.cos(a)) <= self.rule["width_m"] / 2 + unit.radius + margin
