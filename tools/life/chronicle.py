"""La chronique du monde : ce que les habitants décident, et ce que cela change pour tous les joueurs.

Le serveur la fait avancer d'un pas par heure du ciel (une minute réelle). Elle vit sans aucun joueur : on bâtit, on répare les
routes, les caravanes tournent, les réserves montent et baissent, une fête se prépare, un nid s'enhardit. Un joueur peut aider,
jamais commander : chaque aide est plafonnée, comptée une seule fois, et ne rapporte qu'un merci.

Rien que des nombres entiers et des tirages liés à un fait précis (tools/combat/dice.py) : le même secret et les mêmes aides
redonnent la même histoire, au bit près, ici et dans native/life/chronicle.cpp. Les traces de tests/life comparent les deux.
"""
from hashlib import sha256
import json

from tools.combat.dice import Dice

MINUTE = 1000                                      # millisecondes : une minute du ciel dure une seconde
HOUR = 60 * MINUTE
DAY = 24
UNIT = 2400                                        # une unité de marchandise, en grains
OPEN = 1 << 60
STAGES = 4


class LifeError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise LifeError(message)


def clamp(v, low, high):
    return low if v < low else high if v > high else v


class Chronicle:
    def __init__(self, rules, places, geography, secret, tick):
        self.rules, self.secret = rules, secret if isinstance(secret, bytes) else str(secret).encode()
        self.goods = [g["id"] for g in places["goods"]]
        self.caps = [g["cap"] for g in places["goods"]]
        self.families = [rules["prices"]["families"].index(g["price_family"]) for g in places["goods"]]
        self.works = {w["id"]: w for w in rules["records"]}
        rows = {r["id"]: r for r in places["records"]}
        self.places, self.index = [], {}
        for s in geography["settlements"]:
            r = rows[s["id"]]
            self.index[s["id"]] = len(self.places)
            self.places.append({
                "id": s["id"], "kind": r["kind"], "zone": s["zone"], "exposed": r.get("exposed", 0), "people": s["people"], "builders": s["builders"], "guards": s["guards"],
                "makes": [r["makes"].get(g, 0) for g in self.goods], "needs": [r["needs"].get(g, 0) for g in self.goods],
                "lots": [(a, b) for a, b in s["lots"]], "stalls": list(s["stalls"]), "gates": [(a, b.split("|")) for a, b in s["gates"]],
                "ring": next((a for a, b in s["rings"] if b == "dance"), None)})
        self.roads = [dict(id=r["id"], a=self.index[r["a"]], b=self.index[r["b"]], length=r["length"], ticks=0, main=r["main"], camps=[c[0] for c in r["camps"]]) for r in geography["roads"]]
        for f in rules["ferries"]:
            if f["a"] in self.index and f["b"] in self.index:
                self.roads.append(dict(id=f["id"], a=self.index[f["a"]], b=self.index[f["b"]], length=0, ticks=f["ticks"], main=True, camps=[]))
        self.tick = tick
        self.head = sha256(b"aelyra|chronicle").hexdigest()
        self.journal, self.entries, self.serial = [], 0, 0
        n = len(self.places)
        mood = rules["mood"]["start"]
        # État : tout ce qui bouge est ici, et nulle part ailleurs.
        self.stock = [[min(self.caps[g], p["needs"][g] * 4 + p["makes"][g]) * UNIT for g in range(len(self.goods))] for p in self.places]
        self.mood = [mood] * n
        self.price = [[10000] * len(rules["prices"]["families"]) for _ in range(n)]
        self.sky = [[0, 0] for _ in range(n)]       # le temps qu'il fait, et celui qui vient
        self.sites = [[] for _ in range(n)]
        self.built = [[] for _ in range(n)]
        self.feast = [None] * n
        first = tick // DAY
        low, high = rules["feasts"]["every_days"]
        self.feast_day = [first + 1 + self.dice("feast_start", i).whole(high) for i in range(n)]
        self.shut = [[] for _ in range(n)]          # étals abîmés : [étal, jusqu'à]
        self.raid = [None] * n
        self.raid_rest = [0] * n
        self.wear = [10 + self.dice("wear_start", i).whole(30) if r["length"] else 0 for i, r in enumerate(self.roads)]
        self.closed = [False] * len(self.roads)
        self.patrol = [0] * len(self.roads)         # patrouillée jusqu'à ce pas
        self.nests = [1 if r["camps"] else 0 for r in self.roads]
        self.convoys = []
        for i, c in enumerate(rules["caravans"]["records"]):
            at = self.index.get(c["home"], i % n)
            self.convoys.append({"id": c["id"], "at": at, "last": at, "road": -1, "from": tick, "until": tick + 2 + i, "held": 0, "load": [0] * len(self.goods), "people": rules["caravans"]["people"][0] + self.dice("crew", i).whole(rules["caravans"]["people"][1] - rules["caravans"]["people"][0] + 1), "offers": []})
        self.facts = [[] for _ in range(n)]         # [numéro, quoi, de, à, endroit, force]
        # Aides : jamais dans la sauvegarde, elles s'oublient au redémarrage. Seul leur effet reste.
        self.helped, self.keys, self.key_order = {}, set(), []

    # ---- Outils ----------------------------------------------------------------------------------------------------------
    def dice(self, *label):
        return Whole(Dice(self.secret, "|".join(str(x) for x in ("life",) + label)))

    def note(self, kind, place, *args):
        """Une ligne du journal. Chaque ligne scelle les précédentes : on ne réécrit pas l'histoire."""
        line = "%d|%s|%s|%s" % (self.tick, kind, self.places[place]["id"] if place >= 0 else "-", ",".join(str(a) for a in args))
        self.head = sha256((self.head + "\n" + line).encode()).hexdigest()
        self.entries += 1
        self.journal.append(line)
        del self.journal[:-self.rules["limits"]["journal"]]

    def fact(self, place, what, start, until, spot, amount=1):
        self.serial += 1
        self.facts[place].append([self.serial, what, start, until, spot, amount])
        return self.serial

    def close_fact(self, place, number, until):
        for f in self.facts[place]:
            if f[0] == number:
                f[3] = max(f[2] + 1000, min(f[3], until))

    @property
    def now(self):
        return self.tick * HOUR

    def hour(self):
        return self.tick % DAY

    def days(self, place, g):
        """Réserves, en dixièmes de jour."""
        n = self.places[place]["needs"][g]
        return 1000 if not n else self.stock[place][g] * 10 // (n * UNIT)

    def take(self, place, needs):
        """Prend des matériaux si tout est là ; sinon ne touche à rien."""
        items = [(self.goods.index(g), n) for g, n in needs.items()]
        if any(self.stock[place][g] < n * UNIT for g, n in items):
            return False
        for g, n in items:
            self.stock[place][g] -= n * UNIT
        return True

    def missing(self, place, needs):
        return {g: n - self.stock[place][self.goods.index(g)] // UNIT for g, n in needs.items() if self.stock[place][self.goods.index(g)] < n * UNIT}

    def add(self, place, g, grains):
        self.stock[place][g] = clamp(self.stock[place][g] + grains, 0, self.caps[g] * UNIT)

    def gate(self, place, road):
        for spot, names in self.places[place]["gates"]:
            if self.roads[road]["id"] in names:
                return spot
        return self.places[place]["gates"][0][0] if self.places[place]["gates"] else ""

    def joined(self, without):
        """Tous les lieux restent-ils reliés si cette route ferme aussi ?"""
        seen, stack = {0}, [0]
        while stack:
            at = stack.pop()
            for i, r in enumerate(self.roads):
                if i == without or self.closed[i] or at not in (r["a"], r["b"]):
                    continue
                other = r["b"] if r["a"] == at else r["a"]
                if other not in seen:
                    seen.add(other)
                    stack.append(other)
        return len(seen) == len(self.places)

    # ---- Une heure du ciel -------------------------------------------------------------------------------------------------
    def advance(self, tick):
        """Rattrape l'heure du serveur, dans une limite : au-delà, on note le trou et l'on repart d'ici."""
        need(tick >= self.tick, "La chronique ne remonte pas le temps.")
        most = self.rules["limits"]["catch_up_ticks"]
        if tick - self.tick > most:
            skipped = tick - self.tick - most
            self.skip(skipped)
        while self.tick < tick:
            self.step()

    def skip(self, ticks):
        """Un trop long sommeil : tout glisse d'autant, sans qu'il se soit rien passé."""
        self.tick += ticks
        ms = ticks * HOUR
        for i in range(len(self.places)):
            for s in self.sites[i]:
                s["from"] += ticks
            for b in self.built[i]:
                b["from"] += ticks
                b["until"] += ticks
            for s in self.shut[i]:
                s[1] += ticks
            if self.feast[i]:
                self.feast[i][1] += ticks
                self.feast[i][2] += ticks
            if self.raid[i]:
                self.raid[i][0] += ticks
            self.raid_rest[i] += ticks
            self.feast_day[i] += ticks // DAY
            for f in self.facts[i]:
                f[2] += ms
                if f[3] < OPEN:
                    f[3] += ms
        self.patrol = [p + ticks if p else 0 for p in self.patrol]
        for c in self.convoys:
            c["from"] += ticks
            c["until"] += ticks
        self.note("sleep", -1, ticks)

    def step(self):
        """Joue l'heure qui commence, puis passe à la suivante."""
        h = self.hour()
        if h % 6 == 3:
            self.weather()
        self.produce(h)
        for i in range(len(self.places)):
            self.finish_feast(i)
            self.finish_raid(i)
        self.wild(h)
        self.build(h)
        self.travel(h)
        if h == 3:
            self.moods()
        if h == 4:
            self.decay()
        if h == 5:
            self.market()
            self.patrols()
        if h == self.rules["days"]["council"]:
            for i in range(len(self.places)):
                self.council(i)
        self.forget()
        self.tick += 1

    # ---- Le ciel ---------------------------------------------------------------------------------------------------------
    def weather(self):
        after = self.rules["weather"]["after"]
        zones = {}
        for i, p in enumerate(self.places):
            now, coming = self.sky[i]
            if p["zone"] not in zones:
                roll, level = self.dice("sky", self.tick, p["zone"]).whole(10000), 0
                for level, share in enumerate(after[coming]):
                    if roll < share:
                        break
                    roll -= share
                zones[p["zone"]] = level
            self.sky[i] = [coming, zones[p["zone"]]]
            if coming:
                d = self.dice("rain", self.tick, p["zone"])
                start = self.now + (5 + d.whole(85)) * MINUTE
                until = self.now + 6 * HOUR - (10 + d.whole(110)) * MINUTE
                self.fact(i, "rain", start, until, "", coming)
                if coming != now:
                    self.note("sky", i, coming)
        for k, r in enumerate(self.roads):
            if r["length"] and max(self.sky[r["a"]][0], self.sky[r["b"]][0]) == 3:
                self.wear[k] = min(100, self.wear[k] + self.rules["roads"]["wear_storm"])
                self.maybe_close(k)

    def maybe_close(self, k):
        r = self.roads[k]
        if self.wear[k] >= self.rules["roads"]["close_at"] and not self.closed[k] and r["length"] and self.joined(k):
            self.closed[k] = True
            self.note("road_closed", r["a"], r["id"])

    # ---- Produire et consommer ----------------------------------------------------------------------------------------------
    def produce(self, h):
        d, mood = self.rules["days"], self.rules["mood"]
        for i, p in enumerate(self.places):
            sky = self.sky[i][0]
            f = 10000 + (self.mood[i] - mood["rest"]) * mood["production_bp_per_point"]
            f = f * (d["storm_production_percent"] if sky == 3 else d["rain_production_percent"] if sky == 2 else 100) // 100
            feast = self.feast[i] and self.feast[i][1] <= self.tick < self.feast[i][2]
            if feast:
                f = f * d["feast_production_percent"] // 100
            grown = sum(self.works[b["work"]].get("food", 0) for b in self.built[i])
            guests = 100 + sum(self.works[b["work"]].get("people", 0) for b in self.built[i]) * 100 // max(1, p["people"])
            for g in range(len(self.goods)):
                makes = p["makes"][g] + (grown if self.goods[g] == "food" else 0)
                eats = p["needs"][g] * guests
                if feast and self.goods[g] == "food":
                    eats = eats * (100 + self.rules["feasts"]["food_cost_percent"]) // 100
                self.add(i, g, makes * f // 100 - eats)

    def moods(self):
        m = self.rules["mood"]
        for i in range(len(self.places)):
            rest = min(85, m["rest"] + sum(self.works[b["work"]].get("mood", 0) for b in self.built[i]))
            step = 2 if self.mood[i] < rest else -2 if self.mood[i] > rest + 1 else 0
            if self.stock[i][self.goods.index("food")] == 0:
                step += m["hunger"]
            if self.sky[i][0] == 3:
                step += m["storm"]
            self.mood[i] = clamp(self.mood[i] + step, 0, 100)

    def market(self):
        r = self.rules["prices"]
        for i in range(len(self.places)):
            for f in range(len(r["families"])):
                mine = [g for g in range(len(self.goods)) if self.families[g] == f and self.places[i]["needs"][g]]
                if not mine:
                    continue
                days = sum(min(self.days(i, g), r["full_days"] * 10) for g in mine) // len(mine)
                even, full = r["even_days"] * 10, r["full_days"] * 10
                aim = r["high_bp"] - (r["high_bp"] - 10000) * days // even if days < even else 10000 - (10000 - r["low_bp"]) * (days - even) // (full - even)
                aim -= 60 * sum(1 for b in self.built[i] if b["work"] == "stall")
                aim = clamp(aim, r["low_bp"], r["high_bp"])
                was = self.price[i][f]
                self.price[i][f] = clamp(aim, was - r["step_bp"], was + r["step_bp"])
                if was < 11500 <= self.price[i][f]:
                    self.note("scarce", i, r["families"][f])
                elif was > 9000 >= self.price[i][f]:
                    self.note("plenty", i, r["families"][f])

    # ---- Bâtir ------------------------------------------------------------------------------------------------------------
    def council(self, i):
        """Chaque soir, la ville regarde ce qui lui manque et décide de la suite."""
        lim, p = self.rules["limits"], self.places[i]
        if self.tick // DAY >= self.feast_day[i]:
            self.plan_feast(i)
        for k, r in enumerate(self.roads):
            # La route qui part d'ici, si personne ne s'en occupe déjà.
            if r["length"] and i in (r["a"], r["b"]) and self.wear[k] >= self.rules["roads"]["mend_at"] and not any(s["work"] == "road" and s["lot"] == r["id"] for q in self.sites for s in q):
                if not any(s["work"] == "road" for s in self.sites[i]) and self.keen(i, k):
                    self.open_site(i, "road", r["id"], self.wear[k] * 2 // 3, self.rules["roads"]["mend_needs"], self.gate(i, k))
        used = {b["lot"] for b in self.built[i]} | {s["lot"] for s in self.sites[i]}
        if len(used) * 100 >= len(p["lots"]) * lim["lots_used_percent"]:
            return
        for size, most in (("major", lim["major_per_place"]), ("minor", lim["minor_per_place"])):
            if sum(1 for s in self.sites[i] if s["size"] == size) >= most:
                continue
            best = None
            for w in self.rules["records"]:
                if w["kind"] != size:
                    continue
                free = [a for a, b in p["lots"] if b == w["lot"] and a not in used]
                if not free:
                    continue
                score = self.want(i, w)
                if score > 0 and (best is None or score > best[0]):
                    best = (score, w, free)
            if best and best[0] >= 40:
                lot = best[2][self.dice("lot", self.tick, i, size).whole(len(best[2]))]
                self.open_site(i, best[1]["id"], lot, best[1]["points"], best[1]["needs"], lot)
                used.add(lot)

    def keen(self, i, k):
        """Des deux villes que joint une route, celle qui a de quoi la réparer, sinon la première."""
        r = self.roads[k]
        other = r["b"] if r["a"] == i else r["a"]
        needs = self.rules["roads"]["mend_needs"]
        return not self.missing(i, needs) or (i == r["a"] and bool(self.missing(other, needs)))

    def want(self, i, w):
        count = sum(1 for b in self.built[i] if b["work"] == w["id"])
        noise = self.dice("want", self.tick, i, w["id"]).whole(45)
        if w["id"] == "house":
            return 0 if count >= self.rules["limits"]["houses_max"] or self.mood[i] < 50 or self.days(i, 0) < 20 else 40 + self.mood[i] - count * 14 + noise - 20
        base = 34 - count * 9
        if w["id"] == "bench":
            base += (70 - self.mood[i]) // 2
        elif w["id"] == "lamp":
            base += 14 * self.places[i]["exposed"]
        elif w["id"] == "garden":
            base += 40 - self.days(i, 0)
        elif w["id"] == "stall":
            base += (max(self.price[i]) - 10000) // 60
        elif w["id"] == "mast":
            base += 16 + 22 * self.places[i]["exposed"] - count * 14
        return base + noise

    def open_site(self, i, work, lot, points, needs, spot):
        self.serial += 1
        size = "road" if work == "road" else self.works[work]["kind"]
        begin = self.now + (DAY + self.rules["days"]["work_from"] - self.hour()) * HOUR - 20 * MINUTE    # demain matin, à l'embauche
        s = {"id": self.serial, "work": work, "lot": lot, "size": size, "points": points, "done": 0, "given": 0, "paid": 0, "stage": 0, "from": self.tick, "fact": 0}
        s["fact"] = self.fact(i, "crew" if work == "road" else "site", begin, OPEN, spot, 1)
        self.sites[i].append(s)
        self.note("site_opened", i, work, lot)

    def site_needs(self, s):
        return self.rules["roads"]["mend_needs"] if s["work"] == "road" else self.works[s["work"]]["needs"]

    def quarter(self, s):
        """Les matériaux d'une étape : un quart, arrondi vers le haut à la première."""
        return {g: n // STAGES + (1 if s["paid"] < n % STAGES else 0) for g, n in self.site_needs(s).items()}

    def build(self, h):
        d = self.rules["days"]
        for i, p in enumerate(self.places):
            if not self.sites[i] or not d["work_from"] <= h < d["work_until"] or h == 12:
                continue
            sky = self.sky[i][0]
            hands = p["builders"] * (0 if sky == 3 else 60 if sky == 2 else 100)
            if self.feast[i] and self.feast[i][1] <= self.tick < self.feast[i][2]:
                hands = hands * 40 // 100
            share = {"major": 60, "minor": 25, "road": 40}
            total = sum(share[s["size"]] for s in self.sites[i])
            for s in list(self.sites[i]):
                if self.tick < s["from"] + DAY + d["work_from"] - s["from"] % DAY:
                    continue
                # Une étape ne commence que ses matériaux en main : le chantier attend, et le demande.
                if s["paid"] < STAGES and s["done"] >= s["points"] * s["paid"] // STAGES:
                    if not self.take(i, self.quarter(s)):
                        continue
                    s["paid"] += 1
                effort = hands * share[s["size"]] // total // 100
                self.work_on(i, s, max(1, effort) if hands else 0)

    def work_on(self, i, s, points):
        s["done"] = min(s["done"] + points, s["points"] * s["paid"] // STAGES)
        while s["stage"] < STAGES and s["done"] >= s["points"] * (s["stage"] + 1) // STAGES:
            s["stage"] += 1
            if s["stage"] < STAGES:
                self.note("site_stage", i, s["work"], s["lot"], s["stage"])
        if s["done"] >= s["points"]:
            self.complete(i, s)

    def complete(self, i, s):
        self.sites[i].remove(s)
        end = self.now + (20 + self.dice("end", s["id"]).whole(35)) * MINUTE
        self.close_fact(i, s["fact"], end)
        self.mood[i] = min(100, self.mood[i] + self.rules["mood"]["work_done"])
        if s["work"] == "road":
            for k, r in enumerate(self.roads):
                if r["id"] == s["lot"]:
                    self.wear[k] = self.rules["roads"]["mend_done"]
                    if self.closed[k]:
                        self.closed[k] = False
                        self.note("road_open", i, r["id"])
            self.note("road_mended", i, s["lot"], s["given"])
            return
        lasts = self.works[s["work"]]["lasts_days"]
        until = self.tick + (lasts + self.dice("lasts", s["id"]).whole(lasts // 3 + 1)) * DAY
        number = self.fact(i, "built", end, OPEN, s["lot"], 1)
        self.built[i].append({"id": s["id"], "work": s["work"], "lot": s["lot"], "from": self.tick, "until": until, "fact": number})
        self.note("built", i, s["work"], s["lot"], s["given"])

    def decay(self):
        """Rien ne dure toujours : ce qui a fait son temps est démonté, et la ville change de visage."""
        for i in range(len(self.places)):
            for b in [b for b in self.built[i] if b["until"] <= self.tick]:
                self.built[i].remove(b)
                self.close_fact(i, b["fact"], self.now + 90 * MINUTE)
                for g, n in self.works[b["work"]]["needs"].items():
                    self.add(i, self.goods.index(g), n * UNIT * 30 // 100)
                self.note("taken_down", i, b["work"], b["lot"])
        for k, r in enumerate(self.roads):
            if r["length"]:
                self.wear[k] = min(100, self.wear[k] + self.rules["roads"]["wear_per_day"])
                self.maybe_close(k)

    # ---- Fêter ------------------------------------------------------------------------------------------------------------
    def plan_feast(self, i):
        f, p = self.rules["feasts"], self.places[i]
        if self.feast[i] or not p["ring"]:
            return
        if self.mood[i] < f["mood_at"] or self.days(i, 0) * 1000 < f["food_days_bp"]:
            self.feast_day[i] = self.tick // DAY + 2     # pas le cœur à la fête, ou pas de quoi : on en reparle
            return
        theirs = [r for r in f["records"] if p["kind"] in r["kinds"]]
        d = self.dice("feast", self.tick, i)
        theme = theirs[d.whole(len(theirs))]["id"]
        day = self.tick - self.hour() + DAY
        self.feast[i] = [theme, day + f["from_hour"], day + f["until_hour"]]
        self.fact(i, "feast", (day + f["from_hour"]) * HOUR, (day + f["until_hour"]) * HOUR, p["ring"], 1)
        low, high = f["every_days"]
        self.feast_day[i] = self.tick // DAY + low + d.whole(high - low + 1)
        self.note("feast_planned", i, theme)

    def finish_feast(self, i):
        f = self.feast[i]
        if f and self.tick == f[1]:
            self.note("feast", i, f[0])
        if f and self.tick >= f[2]:
            self.mood[i] = min(100, self.mood[i] + self.rules["feasts"]["mood"])
            self.feast[i] = None

    # ---- Le dehors : nids, patrouilles, alertes -------------------------------------------------------------------------------
    def wild(self, h):
        n = self.rules["nests"]
        for k, r in enumerate(self.roads):
            if not r["camps"]:
                continue
            if h % 6 == 3:
                d = self.dice("nest", self.tick, k)
                watched = self.patrol[k] > self.tick
                if watched and self.nests[k] and d.whole(10000) < n["calm_bp"]:
                    self.nests[k] -= 1
                    self.note("nest_calm", r["a"], r["id"], self.nests[k])
                elif not watched and self.nests[k] < 3 and d.whole(10000) < (n["grow_night_bp"] if h in (21, 3) else n["grow_bp"]):
                    self.nests[k] += 1
                    if self.nests[k] == 3:
                        self.note("nest_bold", r["a"], r["id"])
            if h >= 21 or h <= self.rules["limits"]["raid_last_hour"]:
                for i in (r["a"], r["b"]):
                    self.maybe_raid(i, k)

    def maybe_raid(self, i, k):
        p, lim = self.places[i], self.rules["limits"]
        if not p["exposed"] or self.raid[i] or self.tick < self.raid_rest[i] or sum(1 for x in self.raid if x) >= lim["raids_at_once"]:
            return
        d = self.dice("raid", self.tick, i, k)
        guard = sum(self.works[b["work"]].get("safety", 0) for b in self.built[i])
        chance = self.rules["nests"]["raid_bp"][self.nests[k]] * p["exposed"] // 2
        if d.whole(10000) >= max(0, chance - guard * 60):
            return
        start = self.now + (8 + d.whole(20)) * MINUTE
        until = min(start + (55 + d.whole(45)) * MINUTE, (self.tick - self.hour() + (DAY if self.hour() >= 3 else 0)) * HOUR + 140 * MINUTE)
        self.fact(i, "alarm", start, until, self.gate(i, k), self.nests[k])
        self.raid[i] = [(until + HOUR - 1) // HOUR, k, d.whole(6), d.whole(6)]
        self.raid_rest[i] = self.tick + lim["raid_rest_ticks"]
        self.note("alarm", i, self.roads[k]["id"])

    def finish_raid(self, i):
        raid = self.raid[i]
        if not raid or self.tick < raid[0]:
            return
        self.raid[i] = None
        k, p = raid[1], self.places[i]
        force = p["guards"] + self.mood[i] // 25 + sum(self.works[b["work"]].get("safety", 0) for b in self.built[i]) + raid[2]
        if force >= self.nests[k] * 4 + raid[3]:
            self.nests[k] = 0
            self.note("repelled", i, self.roads[k]["id"])
            return
        # Une nuit perdue a des bornes : un étal abîmé, une route creusée, de l'humeur en moins. Jamais un service essentiel.
        self.nests[k] = max(0, self.nests[k] - 1)
        self.mood[i] = max(0, self.mood[i] + self.rules["mood"]["raid"])
        self.wear[k] = min(100, self.wear[k] + 15)
        free = [s for s in p["stalls"] if all(s != x[0] for x in self.shut[i])]
        if len(free) > 2:
            stall = free[self.dice("broken", self.tick, i).whole(len(free))]
            until = self.tick + self.rules["limits"]["shut_ticks"]
            self.shut[i].append([stall, until])
            self.fact(i, "shut", self.now, until * HOUR, stall, 1)
            self.note("damage", i, stall)
        else:
            self.note("damage", i, "-")

    def patrols(self):
        """À l'aube, la garde va voir la route qui l'inquiète le plus."""
        n = self.rules["nests"]
        for i, p in enumerate(self.places):
            mine = [k for k, r in enumerate(self.roads) if r["camps"] and i in (r["a"], r["b"]) and self.nests[k] >= n["patrol_at"] and self.patrol[k] <= self.tick]
            if not mine or p["guards"] < 4 or self.sky[i][0] == 3:
                continue
            k = max(mine, key=lambda x: (self.nests[x], -x))
            self.patrol[k] = self.tick + n["patrol_ticks"]
            self.fact(i, "patrol", self.now + 50 * MINUTE, (self.tick + n["patrol_ticks"]) * HOUR, self.gate(i, k), n["patrol_people"])
            self.note("patrol", i, self.roads[k]["id"])

    # ---- Les caravanes ------------------------------------------------------------------------------------------------------
    def travel(self, h):
        r = self.rules["caravans"]
        for n, c in enumerate(self.convoys):
            if c["road"] < 0:
                if self.tick >= c["until"] and r["leave_hours"][0] <= h <= r["leave_hours"][1]:
                    self.depart(n, c)
                continue
            k = c["road"]
            if c["held"]:
                c["held"] -= 1
                c["until"] += 1
                if c["held"] == 0:                  # la garde a fini par arriver : une part du chargement est perdue
                    c["load"] = [x * (100 - r["lost_percent"]) // 100 for x in c["load"]]
                    self.nests[k] = max(0, self.nests[k] - 1)
                    self.note("caravan_free", c["at"], c["id"], 0)
                continue
            if self.tick >= c["until"]:
                self.arrive(c)
                continue
            if not self.roads[k]["main"] and self.patrol[k] <= self.tick and not c.get("spared") and self.dice("ambush", self.tick, n).whole(10000) < r["ambush_bp"][self.nests[k]]:
                c["held"], c["spared"] = r["held_ticks"], 1
                self.note("caravan_held", c["at"], c["id"], self.roads[k]["id"])

    def road_ticks(self, k):
        r = self.roads[k]
        if not r["length"]:
            return r["ticks"]
        t = (r["length"] + self.rules["roads"]["speed_m_per_tick"] - 1) // self.rules["roads"]["speed_m_per_tick"]
        return t * 3 // 2 if self.wear[k] >= self.rules["roads"]["slow_at"] else t

    def wanted(self, i, g):
        """Ce que la ville aimerait avoir en réserve : quelques jours d'avance, et de quoi finir ses chantiers."""
        n = self.places[i]["needs"][g] * self.rules["caravans"]["want_days"]
        for s in self.sites[i]:
            n += self.site_needs(s).get(self.goods[g], 0) * (STAGES - s["paid"]) // STAGES
        return min(n, self.caps[g])

    def calls(self):
        """L'appel de chaque lieu, de 0 à 50, pour chaque marchandise.

        Un manque s'entend de ville en ville en s'affaiblissant : le quai charge pour Cindre ce dont lui-même n'a pas besoin.
        """
        coming = [[0] * len(self.goods) for _ in self.places]
        for c in self.convoys:
            if c["road"] >= 0:
                for g, q in enumerate(c["load"]):
                    coming[c["at"]][g] += q
        out, fade = [], self.rules["caravans"]["call_fade"]
        for i in range(len(self.places)):
            out.append([])
            for g in range(len(self.goods)):
                want = self.wanted(i, g) * UNIT
                lack = want - self.stock[i][g] - coming[i][g] * UNIT
                out[i].append(0 if lack <= 0 else (lack * 50 + want - 1) // want)
        for _ in range(4):
            for k, r in enumerate(self.roads):
                if self.closed[k]:
                    continue
                for x, y in ((r["a"], r["b"]), (r["b"], r["a"])):
                    for g in range(len(self.goods)):
                        out[x][g] = max(out[x][g], out[y][g] - fade)
        return out, coming

    def pickup(self, i, call):
        """Ce qu'un attelage vide gagnerait à venir charger ici : le surplus que les voisins réclament."""
        r, total = self.rules["caravans"], 0
        for g in range(len(self.goods)):
            spare = min(r["load_per_good"], self.stock[i][g] // UNIT - self.places[i]["needs"][g] * r["keep_days"])
            if spare > 0:
                gap = max([call[x["b"] if x["a"] == i else x["a"]][g] - call[i][g] for k, x in enumerate(self.roads) if i in (x["a"], x["b"]) and not self.closed[k]] + [0])
                total += spare * gap
        return total

    def depart(self, n, c):
        """Où aller ? Là où ce que l'on a ici manque le plus, et où il y a de quoi repartir chargé."""
        r, a = self.rules["caravans"], c["at"]
        call, coming = self.calls()
        best = None
        for k, road in enumerate(self.roads):
            if self.closed[k] or a not in (road["a"], road["b"]):
                continue
            b = road["b"] if road["a"] == a else road["a"]
            if max(self.sky[a][0], self.sky[b][0]) == 3:
                continue
            load, room, score = [0] * len(self.goods), r["load"], 0
            for g in sorted(range(len(self.goods)), key=lambda g: (-call[b][g], g)):
                if call[b][g] <= call[a][g]:
                    continue
                spare = self.stock[a][g] // UNIT - self.places[a]["needs"][g] * r["keep_days"]
                space = self.caps[g] - self.stock[b][g] // UNIT - coming[b][g]
                qty = min(room, r["load_per_good"], spare, space)
                if qty <= 0:
                    continue
                load[g], room = qty, room - qty
                score += qty * call[b][g]
            score += self.pickup(b, call) // 2 + self.dice("way", self.tick, n, k).whole(400) - (600 if b == c["last"] else 0)
            if best is None or score > best[0]:
                best = (score, k, b, load)
        if best is None:
            c["until"] = self.tick + 3              # tempête, ou plus une route ouverte : on attend
            return
        _, k, b, load = best
        for g, q in enumerate(load):
            self.stock[a][g] -= q * UNIT
        self.close_fact(a, c.get("fact", 0), self.now + 25 * MINUTE)
        c.update(road=k, last=a, at=b, until=self.tick + self.road_ticks(k) + 1, load=load, offers=[])
        c["from"] = self.tick
        c["spared"] = 0
        self.wear[k] = min(100, self.wear[k] + (self.rules["roads"]["wear_convoy"] if self.roads[k]["length"] else 0))
        self.note("caravan_left", a, c["id"], self.places[b]["id"], self.roads[k]["id"])

    def arrive(self, c):
        r, b = self.rules["caravans"], c["at"]
        d = self.dice("stay", self.tick, c["id"])
        for g, q in enumerate(c["load"]):
            self.add(b, g, q * UNIT)
        low, high = r["stay_ticks"]
        stay = low + d.whole(high - low + 1)
        pool = list(r["offers"])
        c["offers"] = [pool.pop(d.whole(len(pool))) for _ in range(min(r["offers_per_stop"], len(pool)))]
        gate = self.gate(b, c["road"])
        total = sum(c["load"])
        c.update(road=-1, until=self.tick + stay, load=[0] * len(self.goods))
        c["from"] = self.tick
        # Le départ se décidera sur place : le fait reste ouvert, avec une borne pour ne jamais dormir ici plus d'un jour.
        c["fact"] = self.fact(b, "caravan", self.now + (3 + d.whole(12)) * MINUTE, OPEN, gate, c["people"])
        self.note("caravan_in", b, c["id"], total)

    def forget(self):
        """Les faits passés ne servent plus qu'aux journées encore affichées."""
        old = self.now - self.rules["limits"]["facts_days"] * DAY * HOUR
        for i in range(len(self.places)):
            self.facts[i] = [f for f in self.facts[i] if f[3] > old]
            self.shut[i] = [s for s in self.shut[i] if s[1] > self.tick]

    # ---- Ce que les joueurs peuvent faire --------------------------------------------------------------------------------------
    def requests(self):
        """Les demandes affichées aux joueurs. Toutes se règlent aussi sans eux."""
        out = []
        for i in range(len(self.places)):
            for s in self.sites[i]:
                cap = s["points"] * self.rules["help"]["players_percent"] // 100
                if s["given"] < cap:
                    out.append(("mend" if s["work"] == "road" else "bring", i, s["lot"], s["given"], cap))
        for k, r in enumerate(self.roads):
            if r["camps"] and self.nests[k] >= 2:
                out.append(("repel", r["a"], r["id"], 0, 1))
        for c in self.convoys:
            if c["held"]:
                out.append(("rescue", c["at"], c["id"], 0, 1))
        oil = self.goods.index("oil")
        for i in range(len(self.places)):
            if self.days(i, oil) < 5:
                out.append(("light", i, "oil", 0, 1))
        return out[:self.rules["limits"]["requests_max"]]

    def help(self, account, key, kind, place, target):
        """Une aide constatée par le serveur de zone. Rend les points retenus ; zéro si le plafond est atteint."""
        h = self.rules["help"]
        need(isinstance(account, str) and 0 < len(account) <= 64 and isinstance(key, str) and 0 < len(key) <= 64, "Demande illisible.")
        need(kind in h["kinds"], "Ce coup de main n’existe pas.")
        need(place in self.index, "Ce lieu n’existe pas.")
        token = (account, key)
        if token in self.keys:
            return 0                                # la même demande, reçue deux fois
        i, today = self.index[place], self.tick // (DAY * 60)
        day, used, by = self.helped.get(account, (today, 0, {}))
        if day != today:
            used, by = 0, {}
        need(used < h["per_account_day"], "Assez pour aujourd’hui : laisse-leur un peu d’ouvrage.")
        points = h["points"][kind]
        got = 0
        if kind in ("bring", "mend"):
            site = next((s for s in self.sites[i] if s["lot"] == target and (s["work"] == "road") == (kind == "mend")), None)
            need(site is not None, "Ce chantier est fini.")
            mine = by.get(site["id"], 0)
            got = min(points, site["points"] * h["players_percent"] // 100 - site["given"], max(points, site["points"] * h["share_percent"] // 100) - mine)
            if got <= 0:
                return 0
            site["given"] += got
            by[site["id"]] = mine + got
            # Celui qui apporte de quoi bâtir débloque l'étape en attente.
            if site["paid"] < STAGES and site["done"] >= site["points"] * site["paid"] // STAGES:
                site["paid"] += 1
            self.work_on(i, site, got)
        elif kind == "repel":
            k = next((k for k, r in enumerate(self.roads) if r["id"] == target and r["camps"] and i in (r["a"], r["b"])), None)
            need(k is not None and self.nests[k] >= 1, "Le nid est calme.")
            self.nests[k] -= 1
            self.patrol[k] = max(self.patrol[k], self.tick + 4)
            got = points
            self.note("nest_beaten", i, target, self.nests[k])
        elif kind == "rescue":
            c = next((c for c in self.convoys if c["id"] == target and c["held"]), None)
            need(c is not None, "Cette caravane roule déjà.")
            c["held"] = 0
            got = points
            self.note("caravan_free", c["at"], c["id"], 1)
        else:
            oil = self.goods.index("oil")
            need(self.days(i, oil) < 5, "Les lampes ont de quoi brûler.")
            self.add(i, oil, points * UNIT)
            got = points
        self.keys.add(token)
        self.key_order.append(token)
        while len(self.key_order) > h["keys_kept"]:
            self.keys.discard(self.key_order.pop(0))
        self.helped[account] = (today, used + 1, by)
        if len(self.helped) > h["keys_kept"]:
            self.helped = {a: v for a, v in self.helped.items() if v[0] == today}
        return got

    # ---- Ce que le jeu en reçoit -----------------------------------------------------------------------------------------------
    def effects(self):
        """La liste fermée de ce que la chronique change dans le jeu."""
        n, r = self.rules["nests"], self.rules["roads"]
        out = {"tick": self.tick, "paths": {}, "camps": {}, "places": {}}
        for k, road in enumerate(self.roads):
            if road["length"]:
                out["paths"][road["id"]] = {"state": "closed" if self.closed[k] else "slow" if self.wear[k] >= r["slow_at"] else "open", "wear": self.wear[k], "patrolled": self.patrol[k] > self.tick}
            for c in road["camps"]:
                out["camps"][c] = max(out["camps"].get(c, -1), n["strength"][self.nests[k]])
        for i, p in enumerate(self.places):
            out["places"][p["id"]] = {
                "price_bp": dict(zip(self.rules["prices"]["families"], self.price[i])), "sky": self.sky[i][0], "sky_next": self.sky[i][1], "mood": self.mood[i],
                "sites": [[s["work"], s["lot"], s["stage"], s["done"], s["points"], s["given"]] for s in self.sites[i]],
                "built": [[b["work"], b["lot"]] for b in self.built[i]], "shut": [s[0] for s in self.shut[i]],
                "offers": [o for c in self.convoys if c["at"] == i and c["road"] < 0 for o in c["offers"]], "facts": self.facts[i]}
        out["caravans"] = [[c["id"], self.places[c["last"]]["id"], self.places[c["at"]]["id"], self.roads[c["road"]]["id"] if c["road"] >= 0 else "", c["from"], c["until"], c["held"]] for c in self.convoys]
        return out

    # ---- Se souvenir --------------------------------------------------------------------------------------------------------
    STATE = ("tick", "head", "entries", "serial", "stock", "mood", "price", "sky", "sites", "built", "feast", "feast_day", "shut", "raid", "raid_rest", "wear", "closed", "patrol", "nests", "convoys", "facts")

    def snapshot(self):
        """L'état du monde, sans un seul nom de joueur."""
        return json.dumps({k: getattr(self, k) for k in self.STATE}, sort_keys=True, separators=(",", ":"))

    def restore(self, text):
        state = json.loads(text)
        need(isinstance(state, dict) and set(state) == set(self.STATE) and len(state["stock"]) == len(self.places) and len(state["wear"]) == len(self.roads), "Sauvegarde d’un autre monde.")
        for k in self.STATE:
            setattr(self, k, state[k])
        self.journal, self.helped, self.keys, self.key_order = [], {}, set(), []
        self.audit()

    def digest(self):
        """Une empreinte de tout l'état, la même ici et en C++."""
        o = [self.tick, self.entries, self.serial]
        for i in range(len(self.places)):
            o += self.stock[i] + [self.mood[i]] + self.price[i] + self.sky[i] + [self.feast_day[i], self.raid_rest[i]]
            for s in self.sites[i]:
                o += [s["id"], s["points"], s["done"], s["given"], s["paid"], s["stage"], s["from"]]
            for b in self.built[i]:
                o += [b["id"], b["from"], b["until"]]
            for f in self.facts[i]:
                o += [f[0], f[2], f[3], f[5]]
        o += self.wear + [int(c) for c in self.closed] + self.patrol + self.nests
        for c in self.convoys:
            o += [c["at"], c["last"], c["road"], c["from"], c["until"], c["held"], c["people"]] + c["load"]
        return sha256((self.head + "|" + ",".join(str(x) for x in o)).encode()).hexdigest()

    def audit(self):
        """Ce qui doit rester vrai à chaque heure, quoi qu'il arrive."""
        lim, pr = self.rules["limits"], self.rules["prices"]
        need(self.joined(-1), "Un lieu est coupé du monde.")
        for i, p in enumerate(self.places):
            need(all(0 <= s <= self.caps[g] * UNIT for g, s in enumerate(self.stock[i])), "Une réserve sort de ses bornes.")
            need(all(pr["low_bp"] <= x <= pr["high_bp"] for x in self.price[i]), "Un prix sort de ses bornes.")
            need(0 <= self.mood[i] <= 100, "Une humeur sort de ses bornes.")
            sizes = [s["size"] for s in self.sites[i]]
            need(sizes.count("major") <= lim["major_per_place"] and sizes.count("minor") <= lim["minor_per_place"] and sizes.count("road") <= 1, "Trop de chantiers au même endroit.")
            lots = [b["lot"] for b in self.built[i]] + [s["lot"] for s in self.sites[i]]
            need(len(lots) == len(set(lots)), "Deux ouvrages sur le même terrain.")
            need(all(0 <= s["done"] < s["points"] and 0 <= s["given"] <= s["points"] * self.rules["help"]["players_percent"] // 100 for s in self.sites[i]), "Un chantier déborde.")
            need(len(self.shut[i]) <= 2 or len(self.shut[i]) < len(p["stalls"]) - 2, "Trop d’étals fermés.")
            need(p["exposed"] or not self.raid[i], "Une ville protégée est en alerte.")
        need(sum(1 for r in self.raid if r) <= lim["raids_at_once"], "Deux alertes à la fois.")
        need(all(0 <= n <= 3 for n in self.nests) and all(0 <= w <= 100 for w in self.wear), "Un nid ou une route sort de ses bornes.")
        need(all(not (self.closed[k] and r["length"] == 0) for k, r in enumerate(self.roads)), "Un bac ne ferme pas.")


class Whole:
    """Tirages entiers : les trente-deux premiers bits d'un tirage du serveur, sans jamais passer par une division réelle."""

    def __init__(self, dice):
        self.d = dice

    def whole(self, n):
        return (int(self.d.next() * 2 ** 53) >> 21) * n >> 32


def load(root, geography, secret, tick):
    """Ouvre une chronique avec les tables du dépôt."""
    data = root / "design" / "data"
    read = lambda name: json.loads((data / name).read_text(encoding="utf-8"))
    return Chronicle(read("life_rules.json"), read("life_places.json"), geography, secret, tick)
