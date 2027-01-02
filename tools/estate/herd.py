"""Élevage : apprivoiser, soigner, nourrir, faire évoluer et reproduire.

Chaque animal porte deux souches (sa robe) et deux allèles par aptitude. Un
petit reçoit une copie au hasard de chaque parent, comme en génétique réelle. Il
hérite aussi parfois d'une empreinte : un souvenir vécu par ses parents.
"""
from .guild import clean_name
from .world import need, whole

DAY = 24


class Book:
    """Qui possède quoi, et qui loge où. Évite de parcourir tous les animaux du serveur à chaque soin.

    Une annulation peut y laisser une ligne périmée : chaque lecture revérifie l'animal lui-même."""

    def __init__(self):
        self.rows = {"owner": {}, "pen": {}}

    def __deepcopy__(self, memo):
        return self                                  # la photo d'un animal ne copie pas le registre

    def write(self, a, field, old, new):
        rows = self.rows[field]
        if old in rows:
            rows[old].pop(a.id, None)
            if not rows[old]:
                del rows[old]
        if new is not None:
            rows.setdefault(new, {})[a.id] = None

    def ids(self, field, key):
        return tuple(self.rows[field].get(key, ()))


class Animal:
    def __init__(self, book, aid, family, sex, owner, now, coat, genes, parents=(None, None), marks=(), generation=1, inbreeding=0.0):
        self._book, self._owner, self._pen = book, None, None
        self.id, self.family, self.sex, self.owner = aid, family, sex, owner
        self.name = None
        self.born, self.at = now, now
        self.coat, self.genes = coat, genes          # (souche, souche), {aptitude: (allèle, allèle)}
        self.parents, self.generation, self.inbreeding = parents, generation, inbreeding
        self.marks = dict(marks)                     # empreinte -> « lived » ou « ancestral »
        self.deeds = {}
        self.gauges, self.growth, self.xp = {}, 0.0, 0
        self.form, self.ancestral = None, None       # forme évoluée ; voie dont les parents gardent la mémoire
        self.gear = {}
        self.away = False                            # attend au relais que son maître lui fasse une place ; le temps s'y arrête
        self.litters, self.ready = 0, 0.0
        self.pregnancy = None                        # (heure de naissance, [petits préparés])
        self.cared = (0, 0)                          # (jour, soins donnés)
        self.product = 0.0
        self.listed = None
        self.stud = None                             # prix demandé pour une saillie, None si refusée
        self.skin = None                             # apparence portée, sans aucun effet
        self.bound = False                           # lié à son maître : ni vente, ni saillie payée
        self.unique = None                           # monture unique du serveur

    @property
    def owner(self):
        return self._owner

    @owner.setter
    def owner(self, who):
        self._book.write(self, "owner", self._owner, who)
        self._owner = who

    @property
    def pen(self):
        return self._pen

    @pen.setter
    def pen(self, pid):
        self._book.write(self, "pen", self._pen, pid)
        self._pen = pid

    def restored(self):
        """Après une annulation, l'animal retrouve ses lignes du registre."""
        self._book.write(self, "owner", None, self._owner)
        self._book.write(self, "pen", None, self._pen)


class Pen:
    def __init__(self, estate, now):
        self.estate, self.at = estate, now
        self.objects = {}                            # numéro -> (objet, heures de vie restantes)


class Herd:
    def __init__(self, world, guilds):
        self.w, self.guilds = world, guilds
        self.r, self.m = world.rules.breeding["rules"], world.rules.mounts["rules"]
        self.animals, self.pens, self.tries = {}, {}, {}
        self.book = Book()
        self.pedigree = {}                           # conservé même après un relâcher
        self.estates = None                          # posé par Estates
        self.gained = lambda who, family: None       # posé par Keepsakes : un animal entre chez quelqu'un

    # -- lecture ---------------------------------------------------------------
    def of(self, owner):
        """Animaux de cette personne ou de cette guilde."""
        return [a for a in map(self.animals.get, self.book.ids("owner", owner)) if a is not None and a.owner == owner]

    def inside(self, pid):
        """Animaux logés dans cet enclos."""
        return [a for a in map(self.animals.get, self.book.ids("pen", pid)) if a is not None and a.pen == pid]

    def waiting(self, owner):
        return any(a.away for a in self.of(owner))

    def family(self, a):
        return self.w.rules.families[a.family]

    def adult(self, a):
        return a.growth >= self.family(a)["growth_h"]

    def level(self, a):
        """Niveau atteint : il faut xp_square × n² points pour le niveau n."""
        return min(self.m["level_max"], max(1, int((a.xp / self.m["xp_square"]) ** .5)))

    def robe(self, a):
        """Nom et couleurs de la robe."""
        rows = [s for s in self.family(a)["strains"] if s["id"] in a.coat]
        return {"name": " et ".join(s["name"] for s in rows), "colors": [s["color"] for s in rows], "pure": len(rows) == 1}

    def aptitude(self, a, key):
        """Part du bonus maximal, de 0 à 1, consanguinité comprise."""
        return sum(a.genes[key]) / 2 / self.r["allele_max"] * (1 - a.inbreeding)

    def ride_stats(self, a):
        """Statistiques de voyage. Aucune ne sert au combat."""
        base = self.family(a)["ride"]
        if base is None:
            return None
        bonus = {}
        for apt in self.r["aptitudes"]:
            k = apt["id"]
            extra = sum(self.w.rules.gear[g]["effects"].get(k, 0) for g in a.gear.values())
            if a.form:
                form = self.w.rules.forms[a.form]
                extra += form["bonus"] if form["aptitude"] == k else 0
            bonus[k] = min(self.m["bonus_cap"], self.aptitude(a, k) * self.r["aptitude_bonus_max"] + extra)
        breath = 1.0
        for mark in a.marks:
            breath *= self.w.rules.marks[mark]["effect"].get("breath_mult", 1)
        return {"speed_mult": round(1 + (base["speed_mult"] - 1) * (1 + bonus["pace"]), 4), "breath_s": round(base["breath_s"] * (1 + bonus["breath"]) * breath, 2),
                "cargo_slots": int(base["cargo_slots"] * (1 + bonus["burden"]) + 1e-9), "calm": round(bonus["calm"], 4)}

    # -- parenté -----------------------------------------------------------------
    def kinship(self, x, y):
        """Coefficient de parenté : 0,5 pour soi-même, 0,25 entre frères et sœurs."""
        memo, depth = {}, self.r["breed"]["pedigree_depth"]

        def go(a, b, left):
            if a is None or b is None or left < 0:
                return 0.0
            key = (a, b, left) if a <= b else (b, a, left)
            if key not in memo:
                (am, af, born_a), (bm, bf, born_b) = self.pedigree[a], self.pedigree[b]
                if a == b:
                    memo[key] = .5 * (1 + go(am, af, left - 1))
                elif born_a > born_b:       # on remonte toujours par le plus jeune
                    memo[key] = .5 * (go(am, b, left - 1) + go(af, b, left - 1))
                else:
                    memo[key] = .5 * (go(a, bm, left - 1) + go(a, bf, left - 1))
            return memo[key]
        return go(x, y, depth * 2)

    # -- droits et temps ----------------------------------------------------------
    def mine(self, actor, aid, permission="pens", away=False):
        a = self.animals.get(aid)
        need(a is not None, "Animal inconnu")
        need(a.owner == actor or (a.owner.startswith("g:") and self.guilds.allowed(actor, permission, a.owner[2:])), "Cet animal n’est pas à toi")
        need(a.listed is None, "Cet animal est en vente")
        need(away or not a.away, "Il t’attend au relais : fais-lui d’abord une place à l’écurie ou dans un enclos")
        self.w.touch(a)
        self.settle(a)
        return a

    def _stretches(self, pen, hours):
        """Découpe le temps écoulé à chaque objet qui s'use : entre deux, tout change à vitesse constante."""
        out = []
        for end in (*sorted({life for _, life in pen.objects.values() if 0 < life < hours}), hours):
            rates = {}
            for item_id, life in pen.objects.values():
                if life >= end:
                    row = self.w.rules.objects[item_id]
                    rates[row["gauge"]] = rates.get(row["gauge"], 0) + row["per_h"]
            out.append((self.w.now - (hours - end), rates))
        return out

    def settle(self, a):
        """Amène un animal, et tout son enclos, à l'heure présente."""
        if a.away:
            a.at = self.w.now
        elif a.pen is not None and a.pen in self.pens:
            pen = self.pens[a.pen]
            hours = self.w.now - pen.at
            if hours <= 0:
                return
            stretches = self._stretches(pen, hours)
            for x in self.inside(a.pen):
                if x is not a:
                    self.w.touch(x)
                for end, rates in stretches:
                    self._pass_time(x, rates, end)
            self.w.touch(pen)
            pen.objects = {n: (item, max(0, life - hours)) for n, (item, life) in pen.objects.items()}
            pen.at = self.w.now
        else:
            self._pass_time(a, {}, self.w.now)

    def _pass_time(self, a, rates, until):
        """Fait vivre un animal jusqu'à cette heure, à vitesse constante. Le regarder mille fois ou une seule donne le même animal."""
        hours = until - a.at
        if hours <= 0:
            return
        old, limit = a.gauges["satiety"], self.r["hungry_below"]
        spark = 1.0
        for mark in a.marks:
            spark *= self.w.rules.marks[mark]["effect"].get("spark_mult", 1)
        for key, g in self.r["gauges"].items():
            slope = g["per_h"] * (.5 if key == "rest" and not a.pen else 1) + rates.get(key, 0) * (spark if key == "spark" else 1)
            a.gauges[key] = min(100.0, max(min(g["floor"], a.gauges[key]), a.gauges[key] + slope * hours))
            if key == "satiety":                   # heures passées au-dessus du seuil de faim, comptées depuis l'appétit d'avant
                cross = min(hours, max(0.0, (limit - old) / slope)) if slope else hours
                fed = (hours if old >= limit else 0.0) if not slope else cross if slope < 0 else hours - cross
        before, full = a.growth, self.family(a)["growth_h"]
        a.growth += fed + (hours - fed) * self.r["hungry_growth_mult"]
        if a.pen:                                  # seul le temps vécu adulte produit
            p = self.family(a)["product"]
            a.product = min(p["store_max"], a.product + max(0.0, a.growth - max(before, full)) / p["every_h"])
        a.at = until

    def _room(self, owner):
        """Places libres à l'écurie de départ, qui n'accélère rien."""
        used = sum(self.family(a)["places"] for a in self.of(owner) if a.pen is None and a.listed is None and not a.away)
        return self.r["stable_places"] - used

    def _pen_room(self, pid):
        used = sum(self.family(a)["places"] for a in self.inside(pid))
        return self.w.rules.offers[self.estates.owned[pid].offer]["places"] - used

    # -- naissance --------------------------------------------------------------
    def _new(self, family, owner, coat, genes, parents=(None, None), marks=(), generation=1, inbreeding=0.0, sex=None):
        sex = sex or ("F" if self.w.rng.next() < .5 else "M")
        a = Animal(self.book, self.w.serial("a"), family, sex, owner, self.w.now, coat, genes, parents, marks, generation, inbreeding)
        a.gauges = {k: float(g["start"]) for k, g in self.r["gauges"].items()}
        self.w.assign(self.pedigree, a.id, (*parents, len(self.pedigree)))
        self.w.assign(self.animals, a.id, a)
        self.gained(owner, family)
        return a

    def _pick(self, rows, weight):
        mark = self.w.rng.next() * sum(weight(r) for r in rows)
        for r in rows:
            mark -= weight(r)
            if mark < 0:
                return r
        return rows[-1]

    def wild(self, family_id, owner):
        """Animal sauvage tiré par le serveur."""
        low, high = 1, 5 if family_id != "current_glider" else 4
        strains = self.w.rules.families[family_id]["strains"]
        coat = tuple(self._pick(strains, lambda s: s["wild_weight"])["id"] for _ in range(2))
        genes = {a["id"]: tuple(low + int(self.w.rng.next() * (high - low + 1)) for _ in range(2)) for a in self.r["aptitudes"]}
        a = self._new(family_id, owner, coat, genes)
        a.growth = float(self.w.rules.families[family_id]["growth_h"])
        return a

    def tame(self, actor, family_id, lure):
        """Une tentative d'apprivoisement. Rend l'identifiant, ou None si l'animal s'éloigne."""
        fam, row = self.w.rules.families.get(family_id), self.w.rules.lures.get(lure)
        need(fam is not None and row is not None, "Demande inconnue")
        need(self.w.levels.get(actor, 1) >= fam["tame"]["min_level"], "Niveau insuffisant pour approcher cet animal")
        need(self._room(actor) >= fam["places"], "Ton écurie est pleine")
        need(not self.waiting(actor), "Un animal t’attend au relais : accueille-le d’abord")
        today = int(self.w.now // DAY)
        day, done = self.tries.get(actor, (today, 0))
        done = done if day == today else 0
        need(done < self.r["tame"]["attempts_per_day"], "Les animaux se méfient de toi aujourd’hui")
        self.w.move(actor, None, lure, 1, "tame")
        self.w.assign(self.tries, actor, (today, done + 1))
        if self.w.rng.next() >= min(.95, fam["tame"]["base"] + row["bonus"]):
            return None
        return self.wild(family_id, actor).id

    # -- soins -----------------------------------------------------------------
    def rename(self, actor, aid, name):
        self.mine(actor, aid).name = clean_name(name, 2, 20)

    def care(self, actor, aid):
        a = self.mine(actor, aid)
        day, done = a.cared
        today = int(self.w.now // DAY)
        done = done if day == today else 0
        need(done < self.r["care"]["per_day"], "Cet animal a eu assez de soins aujourd’hui")
        a.cared = (today, done + 1)
        self._gain(a, trust=self.r["care"]["trust"], spark=self.r["care"]["spark"])
        a.xp += self.m["xp"]["care"]

    def _gain(self, a, **add):
        for mark in a.marks:
            if "trust" in add:
                add["trust"] *= self.w.rules.marks[mark]["effect"].get("trust_mult", 1)
        for key, value in add.items():
            a.gauges[key] = min(100.0, max(0.0, a.gauges[key] + value))

    def feed(self, actor, aid, item_id):
        a, row = self.mine(actor, aid), self.w.rules.feeds.get(item_id)
        need(row is not None, "Cet animal ne mange pas cela")
        need(row.get("any_diet") or item_id in self.family(a)["diet"], "Ce n’est pas son régime")
        need(a.gauges["satiety"] <= 95, "Il n’a plus faim")
        self.w.move(actor, None, item_id, 1, "feed")
        self._gain(a, satiety=row["satiety"], trust=row["trust"])
        if row.get("any_diet"):
            a.xp += self.m["xp"]["feast"]

    def collect(self, actor, aid):
        """Récolte sans blesser : laine, plumes, plaques tombées."""
        a = self.mine(actor, aid)
        qty = int(a.product + 1e-9)
        need(qty >= 1, "Rien à récolter pour l’instant")
        self.w.move(None, a.owner, self.family(a)["product"]["item_id"], qty, "animal_product")
        a.product -= qty
        return qty

    # -- voyages, déclarés par le serveur -----------------------------------------
    def can_ride(self, actor, aid, companion=False):
        a = self.mine(actor, aid)
        need(companion or self.family(a)["ride"] is not None, "Cet animal t’accompagne, il ne se monte pas")
        need(self.adult(a), "Il est encore trop jeune")
        need(a.gauges["trust"] >= self.r["ride"]["trust"], "Il ne te fait pas encore assez confiance")
        need(a.gauges["rest"] > 0, "Il a besoin de repos")
        need(a.pregnancy is None, "Elle attend un petit")
        return a

    def rode(self, actor, aid, hours):
        """Voyage fait ensemble, monté ou suivi par un compagnon."""
        a = self.can_ride(actor, aid, companion=True)
        need(type(hours) in (int, float) and 0 < hours <= 12, "Durée invalide")
        cost = self.r["ride"]["rest_per_h"]
        for mark in a.marks:
            cost *= self.w.rules.marks[mark]["effect"].get("rest_cost_mult", 1)
        self._gain(a, rest=-cost * hours, spark=self.r["ride"]["spark_per_h"] * hours)
        a.xp += int(self.m["xp"]["ride_h"] * hours)

    def lived(self, aid, deed, count=1):
        """Souvenir vécu avec son maître. Rend l'empreinte gagnée, s'il y en a une."""
        a = self.animals[aid]
        self.w.touch(a)
        need(any(m["deed"] == deed for m in self.w.rules.marks.values()) and count > 0, "Souvenir inconnu")
        a.deeds[deed] = a.deeds.get(deed, 0) + count
        a.xp += self.m["xp"]["deed"]
        for m in self.w.rules.marks.values():
            lived = sum(v == "lived" for v in a.marks.values())
            if m["deed"] == deed and a.deeds[deed] >= m["count"] and a.marks.get(m["id"]) != "lived" and lived < self.r["marks"]["max"]:
                a.marks[m["id"]] = "lived"
                return m["id"]
        return None

    # -- évolution et équipement -------------------------------------------------
    def evolve(self, actor, aid, branch):
        """La Mue : premier palier au choix, second dans la même voie."""
        a, rule = self.mine(actor, aid), self.m["evolution"]
        now = self.w.rules.forms.get(a.form)
        tier = now["tier"] + 1 if now else 1
        need(tier <= 2, "Il a déjà achevé sa Mue")
        need(branch in ("a", "b") and (now is None or now["branch"] == branch), "Il a déjà choisi son autre voie")
        need(self.adult(a), "Il est encore trop jeune")
        level = rule["levels"][tier - 1] - (rule["ancestral_level_cut"] if a.ancestral == branch else 0)
        need(self.level(a) >= level, "Il doit atteindre le niveau %d" % level)
        need(a.gauges["trust"] >= rule["trust"], "Il ne te fait pas encore assez confiance")
        form = next(f for f in self.family(a)["forms"] if f["branch"] == branch and f["tier"] == tier)
        self.w.move(actor, None, rule["items"][tier - 1].format(element=form["element"]), 1, "evolve")
        a.form = form["id"]
        return a.form

    def revert(self, actor, aid):
        a = self.mine(actor, aid)
        need(a.form is not None, "Il a déjà sa forme de naissance")
        self.w.move(actor, None, self.m["evolution"]["revert_item"], 1, "revert")
        a.form = None

    def equip(self, actor, aid, item_id):
        a, row = self.mine(actor, aid), self.w.rules.gear.get(item_id)
        need(row is not None and self.family(a)["ride"] is not None, "Cet objet ne lui va pas")
        need(self.level(a) >= self.w.rules.items[item_id]["min_level"], "Son niveau est insuffisant")
        self.w.move(actor, None, item_id, 1, "mount_equip")
        self.unequip(actor, aid, row["slot"])
        a.gear[row["slot"]] = item_id

    def unequip(self, actor, aid, slot):
        a = self.mine(actor, aid)
        old = a.gear.pop(slot, None)
        if old:
            self.w.move(None, a.owner, old, 1, "mount_equip")   # l'équipement suit le propriétaire de l'animal

    def dress(self, actor, aid, skin_id):
        """Met une apparence. L'ancienne revient au propriétaire ; aucune statistique ne change."""
        a, row = self.mine(actor, aid), self.w.rules.skins.get(skin_id)
        need(row is not None and (row["families"] == "all" or a.family in row["families"]), "Cette apparence ne lui va pas")
        need(self.adult(a), "Il est encore trop jeune")
        # Une apparence liée ne doit pas passer à une guilde par le dos d'un animal commun.
        need(a.owner == actor, "Seul un animal à toi peut porter une apparence")
        self.w.move(actor, None, skin_id, 1, "skin")
        self.undress(actor, aid)
        a.skin = skin_id

    def undress(self, actor, aid):
        a = self.mine(actor, aid)
        if a.skin:
            self.w.move(None, a.owner, a.skin, 1, "skin")
            a.skin = None

    def follow(self, owner, family_id, coat, name):
        """Monture liée, donnée par l'histoire ou par une piste. Décidé par le serveur."""
        need(self._room(owner) >= self.w.rules.families[family_id]["places"], "Fais d’abord de la place à l’écurie")
        mid = (1 + self.r["allele_max"]) // 2
        a = self._new(family_id, owner, tuple(coat), {k["id"]: (mid, mid) for k in self.r["aptitudes"]})
        a.growth, a.name, a.bound = float(self.w.rules.families[family_id]["growth_h"]), name, True
        a.gauges["trust"] = 100.0
        return a

    # -- enclos -----------------------------------------------------------------
    def _pen(self, actor, pid):
        e = self.estates.owned.get(pid)
        need(e is not None and pid in self.pens, "Enclos inconnu")
        need(self.estates.may(actor, e, "pens"), "Cet enclos n’est pas à toi")
        return e, self.pens[pid]

    def settle_pen(self, pid):
        here = next(iter(self.inside(pid)), None)
        if here:
            self.w.touch(here)
            self.settle(here)
        else:
            self.w.put(self.pens[pid], "at", self.w.now)       # un enclos vide n'use pas ses objets

    def stable(self, actor, aid, pid):
        """Déplace un animal vers un enclos, ou vers l'écurie si `pid` est None."""
        a = self.mine(actor, aid, away=True)
        if pid is None:
            need(a.owner == actor, "Un animal de guilde reste à l’enclos")
            need(self._room(actor) >= self.family(a)["places"], "Ton écurie est pleine")
        else:
            e, _ = self._pen(actor, pid)
            need(not a.owner.startswith("g:") or e.owner == a.owner, "Un animal de guilde reste chez sa guilde")
            self.settle_pen(pid)
            need(a.pen != pid, "Il y est déjà")
            need(self._pen_room(pid) >= self.family(a)["places"], "Cet enclos est plein")
        a.pen, a.away = pid, False

    def sent_away(self, holder, who):
        """Une personne quitte sa guilde : ses animaux sortent des enclos communs et l'attendent au relais, sans prendre la place de personne."""
        for a in self.of(who):
            if a.pen is not None and self.estates.owned[a.pen].owner == holder:
                self.w.touch(a)
                self.settle(a)
                a.pen, a.stud, a.away = None, None, True

    def place_object(self, actor, pid, item_id):
        e, pen = self._pen(actor, pid)
        need(item_id in self.w.rules.objects, "Cet objet ne sert pas dans un enclos")
        self.settle_pen(pid)
        self.w.touch(pen)
        pen.objects = {n: row for n, row in pen.objects.items() if row[1] > 0}   # les objets usés laissent leur place
        need(len(pen.objects) < self.w.rules.offers[e.offer]["objects_max"], "Il n’y a plus de place pour un objet")
        self.w.move(actor, None, item_id, 1, "pen_object")
        n = self.w.serial("o")
        pen.objects[n] = (item_id, float(self.w.rules.objects[item_id]["life_h"]))
        return n

    def _left(self, pid):
        """Objets posés et heures qu'il leur reste, sans rien changer. Un enclos vide n'use pas les siens."""
        pen = self.pens[pid]
        gone = self.w.now - pen.at if self.inside(pid) else 0
        return [(item_id, life - gone) for item_id, life in pen.objects.values() if life > gone]

    def objects_left(self, pid):
        """Places prises par des objets encore utiles : ce que l'écran compte."""
        return len(self._left(pid))

    def unused(self, pid):
        """Objets posés qui n'ont encore jamais servi."""
        return [item_id for item_id, life in self._left(pid) if life >= self.w.rules.objects[item_id]["life_h"]]

    # -- reproduction -------------------------------------------------------------
    def _fertile(self, a, sex):
        b = self.r["breed"]
        need(a.sex == sex, "Il faut une femelle et un mâle")
        need(self.adult(a) and self.level(a) >= self.m["breed_min_level"], "Ils doivent être adultes et de niveau %d" % self.m["breed_min_level"])
        need(a.pregnancy is None, "Elle attend déjà un petit")
        need(a.litters < self.family(a)["litters_max"], "Il a déjà donné toutes ses portées")
        need(self.w.now >= a.ready, "Il doit se reposer avant une nouvelle portée")
        for key in ("satiety", "rest", "trust", "spark"):
            need(a.gauges[key] >= b[key], "%s insuffisant : %d sur %d" % (self.r["gauges"][key]["name"], a.gauges[key], b[key]))

    def offer_stud(self, actor, aid, price):
        """Propose un mâle aux éleveurs du serveur, ou le retire si `price` est None."""
        a = self.mine(actor, aid, "promote")
        need(a.sex == "M", "Seul un mâle peut être proposé")
        need(not a.bound, "Il t’a suivi dans l’histoire : ses saillies ne se vendent pas")
        a.stud = None if price is None else whole(price)

    def _stud(self, father_id, price):
        a = self.animals.get(father_id)
        need(a is not None and a.listed is None and a.stud is not None, "Ce mâle n’est pas proposé")
        need(a.stud == price, "Le prix de la saillie a changé")
        self.w.touch(a)
        self.settle(a)
        return a

    def breed(self, actor, mother_id, father_id, pollen=False, stud_price=None):
        """Accouple deux animaux du même enclos, ou paie la saillie d'un mâle proposé.

        Les petits reviennent toujours au propriétaire de la mère.
        """
        m = self.mine(actor, mother_id)
        f = self.mine(actor, father_id) if stud_price is None else self._stud(father_id, stud_price)
        b, strains = self.r["breed"], self.m["strains"]
        need(m.family == f.family, "Ils sont d’espèces différentes")
        need(m.pen is not None, "La femelle doit être dans un enclos")
        self._pen(actor, m.pen)                    # un rang retiré ferme aussi la porte aux portées
        need(stud_price is not None or m.pen == f.pen, "Ils doivent partager un enclos")
        self._fertile(m, "F")
        self._fertile(f, "M")
        kin = self.kinship(m.id, f.id)
        need(kin <= b["kinship_max"], "Ils sont trop proches parents")
        need(type(pollen) is bool, "Demande invalide")
        self.w.pay(actor, None, b["fee_gold"], "breed_fee")
        if stud_price is not None:
            self.w.pay(actor, f.owner, stud_price, "stud_fee")
        if pollen:
            self.w.move(actor, None, strains["pollen_item"], 1, "breed_pollen")
        young = [self._conceive(m, f, kin, pollen) for _ in range(2 if self.w.rng.next() < b["twin_chance"] else 1)]
        m.pregnancy = (self.w.now + self.family(m)["gestation_h"], young)
        for a in (m, f):
            a.litters += 1
            a.ready = self.w.now + b["cooldown_h"]
            self._gain(a, **{k: -v for k, v in b["cost"].items()})
        return m.pregnancy[0]

    def _conceive(self, m, f, kin, pollen):
        rng, b, rules = self.w.rng, self.r["breed"], self.m["strains"]
        side = lambda pair: pair[int(rng.next() * 2)]
        coat = [side(m.coat), side(f.coat)]
        rank = {s["id"]: i for i, s in enumerate(self.family(m)["strains"], 1)}
        known = {rank[s] for s in (*m.coat, *f.coat)}
        for w in rules["awakenings"]:
            # Une souche nouvelle peut s'éveiller quand les parents réunissent les deux requises.
            if set(w["needs"]) <= known and rng.next() < w["chance"] * (rules["pollen_mult"] if pollen else 1):
                coat[int(rng.next() * 2)] = self.family(m)["strains"][w["strain"] - 1]["id"]
        genes = {}
        for apt in m.genes:
            pair = []
            for parent in (m, f):
                g = side(parent.genes[apt])
                if rng.next() < b["mutation_chance"]:
                    g += 1 if rng.next() < b["mutation_up"] else -1
                pair.append(min(self.r["allele_max"], max(1, g)))
            genes[apt] = tuple(pair)
        marks = {}
        for mark in sorted(set(m.marks) | set(f.marks)):
            if len(marks) < self.r["marks"]["inherited_max"] and rng.next() < self.r["marks"]["inherit_chance"]:
                marks[mark] = "ancestral"
        fm, ff = self.w.rules.forms.get(m.form), self.w.rules.forms.get(f.form)
        return {"coat": tuple(coat), "genes": genes, "marks": marks, "bound": m.bound or f.bound, "parents": (m.id, f.id), "inbreeding": kin,
                "generation": 1 + max(m.generation, f.generation), "ancestral": fm["branch"] if fm and ff and fm["branch"] == ff["branch"] else None}

    def birth(self, actor, mother_id):
        """Accueille les petits. Sans place libre, la naissance attend sans rien perdre."""
        m = self.mine(actor, mother_id)
        need(m.pregnancy is not None and self.w.now >= m.pregnancy[0], "Ce n’est pas encore l’heure")
        size = self.family(m)["places"] * len(m.pregnancy[1])
        need((self._pen_room(m.pen) if m.pen else self._room(m.owner)) >= size, "Fais d’abord de la place")
        out = []
        for y in m.pregnancy[1]:
            a = self._new(m.family, m.owner, y["coat"], y["genes"], y["parents"], y["marks"], y["generation"], y["inbreeding"])
            a.ancestral, a.pen, a.bound = y["ancestral"], m.pen, y["bound"]
            out.append(a.id)
        m.pregnancy = None
        self.w.fact(actor, "birth", m.family)
        return out

    def release(self, actor, aid):
        """Rend l'animal à la nature. Rien n'est gagné, pour que personne n'en fasse un commerce."""
        a = self.mine(actor, aid, "promote", away=True)
        need(a.unique is None, "Il n’y en a qu’un sur ce serveur : il reste avec toi")
        need(not a.gear and a.skin is None and a.pregnancy is None, "Retire d’abord son équipement et attends les naissances")
        a.pen = None
        self.book.write(a, "owner", a.owner, None)     # l'annulation, s'il y en a une, rétablit les deux lignes
        self.w.assign(self.animals, aid, None)

    def certificate(self, aid):
        """Tout ce qu'un acheteur doit savoir avant de payer."""
        a = self.animals[aid]
        return {"id": aid, "family": a.family, "sex": a.sex, "robe": self.robe(a)["name"], "level": self.level(a), "adult": self.adult(a), "form": a.form, "skin": a.skin, "bound": a.bound, "unique": a.unique, "generation": a.generation,
                "genes": dict(a.genes), "marks": dict(a.marks), "litters_left": self.family(a)["litters_max"] - a.litters, "parents": a.parents, "inbreeding": round(a.inbreeding, 4), "ride": self.ride_stats(a)}
