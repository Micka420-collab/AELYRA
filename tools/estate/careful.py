"""L'ouvrage soigné : fabriquer geste après geste, en lisant l'humeur de la matière.

L'établi ordinaire (workshop.py) fait vite. Ici, chaque geste donne de la forme ou
du soin selon l'humeur du moment, et l'humeur d'après est toujours visible. Assez
de forme : l'objet tient. Assez de soin : il reste de la matière, ou l'arme sort
déjà trempée une fois. Jamais de perte : au pire, on obtient l'objet ordinaire.

Tout est en nombres entiers et le hasard vient du serveur. Les matières attendent
chez « m:id » pendant l'ouvrage : elles ne sont ni dans le sac, ni détruites.
"""
from ..combat import temper
from .world import need

GESTURES = ("shape", "polish", "rest", "sign")


def gesture(r, trade, state, act):
    """Ce que fait un geste, hasard mis à part. `state` : (tenue, forme, soin, humeur, geste d'avant, signé). `humeur` est la fiche entière.

    Rend la même suite, sans l'humeur, puis deux drapeaux : l'humeur qui vient est-elle remplacée, et sera-t-elle bonne ?
    craft_odds.py joue tous les ouvrages possibles avec cette même fonction : ses tableaux sont donc ceux du jeu."""
    hold, form, care, mood, last, signed = state
    again = r["again"] if last == act else 0
    if act == "shape":
        return hold - 1, form + mood["form"] - again, care, act, signed, False, False
    if act == "polish":
        return hold - 1, form, care + mood["care"] - again, act, signed, False, False
    if act == "rest":
        return hold - 1, form, care, "", signed, False, True
    s = r["signatures"][trade]
    return hold - s["hold"], form + s["form"] + s["mood"] * mood["form"], care + s["care"] + s["mood"] * mood["care"], "", True, s["fresh"], s["fresh"]


class Careful:
    def __init__(self, world, workshop, cities, estates, forge):
        self.w, self.workshop, self.cities, self.estates, self.forge, self.r = world, workshop, cities, estates, forge, world.rules.crafts["work"]
        self.moods = {m["id"]: m for m in self.r["moods"]}
        self.open = {}                             # personnage -> ouvrage en cours
        self.days = {}                             # compte -> (jour, ouvrages commencés)
        self.fame = {}                             # (personnage, métier) -> chefs-d'œuvre
        self.account = lambda who: who             # posés par Game
        self.more = lambda who: 0                  # ouvrages de plus par jour, pour qui s'est fait un nom : voir signs.py

    # -- préparer -------------------------------------------------------------
    def left(self, who):
        """Ouvrages que ce compte peut encore commencer aujourd'hui."""
        day, n = self.days.get(self.account(who), (None, 0))
        return self.r["per_day"] + self.more(who) - (n if day == int(self.w.now // 24) else 0)

    def hold(self, who, recipe):
        """Nombre de gestes : le métier, la bonne ville et son propre établi en donnent davantage."""
        trade, here = recipe["profession"], self.cities.here(who)
        skill = self.workshop.skill(who, trade)
        town = any(self.cities.touching(here, city) and (mine == trade or mine == "together" and self.forge.together(who, city)) for city, mine in self.r["cities"].items())
        more = sum(skill >= step for step in self.r["hold_at_skill"]) + town + self.estates.furnished(who, here, self.r["bench"])
        return min(self.r["hold_max"], self.r["hold"] + more)

    def _mood(self, restful=False):
        rows = [m for m in self.moods.values() if not restful or m["id"] in self.r["restful"]]
        x = self.w.rng.next() * sum(m["weight"] for m in rows)
        for m in rows[:-1]:
            x -= m["weight"]
            if x < 0:
                return m["id"]
        return rows[-1]["id"]

    def start(self, actor, recipe_id, count):
        self.cities.here(actor)
        need(actor not in self.open, "Finis d’abord l’ouvrage commencé")
        recipe, item = self.workshop.ready(actor, recipe_id, count, self.r["batch_max"])
        need(count == 1 or item["stack_limit"] > 1, "Une pièce comme celle-là se fait une par une")
        need(self.left(actor) > 0, "Tes mains ont assez travaillé aujourd’hui. L’établi ordinaire, lui, reste ouvert")
        wid = self.w.serial("o")
        for row in recipe["inputs"]:
            self.w.move(actor, "m:" + wid, row["item_id"], row["qty"] * count, "work")
        self.w.pay(actor, None, recipe["fee_gold"] * count, "craft_fee")
        day, n = self.days.get(self.account(actor), (None, 0))
        self.w.assign(self.days, self.account(actor), (today := int(self.w.now // 24), (n if day == today else 0) + 1))
        self.w.assign(self.open, actor, {"id": wid, "recipe": recipe_id, "count": count, "need": self.r["form_by_skill"][recipe["min_skill"] - 1], "hold": self.hold(actor, recipe),
                                         "form": 0, "care": 0, "mood": self._mood(), "next": self._mood(), "last": "", "signed": False})
        return self.view(actor)

    # -- jouer ----------------------------------------------------------------
    def view(self, who):
        """Ce que l'écran montre. L'humeur d'après la suivante n'existe pas encore : personne ne peut la connaître."""
        return dict(self.open[who]) if who in self.open else None

    def _mine(self, actor):
        self.cities.here(actor)
        need(actor in self.open, "Tu n’as aucun ouvrage en cours")
        return self.open[actor]

    def play(self, actor, act):
        """Un geste. Quand la tenue est à bout, l'ouvrage se termine tout seul et rend ce qu'il a donné."""
        o = self._mine(actor)
        need(act in GESTURES, "Geste inconnu")
        need(act != "sign" or not o["signed"], "Ce geste ne se fait qu’une fois par ouvrage")
        trade = self.w.rules.recipes[o["recipe"]]["profession"]
        hold, form, care, last, signed, fresh, good = gesture(self.r, trade, (o["hold"], o["form"], o["care"], self.moods[o["mood"]], o["last"], o["signed"]), act)
        new = {**o, "hold": hold, "form": form, "care": care, "last": last, "signed": signed, "mood": self._mood(restful=True) if fresh else o["next"], "next": self._mood(restful=good)}
        self.w.assign(self.open, actor, new)
        return self._end(actor, new) if hold <= 0 else self.view(actor)

    def finish(self, actor):
        """Pose l'ouvrage tel qu'il est."""
        return self._end(actor, self._mine(actor))

    def grade(self, o):
        """Rang de l'ouvrage : zéro sans assez de forme, puis un de plus à chaque seuil de soin."""
        return sum(o["care"] >= g["care"] for g in self.r["grades"][1:]) if o["form"] >= o["need"] else 0

    def _end(self, actor, o):
        recipe, rank = self.w.rules.recipes[o["recipe"]], self.grade(o)
        holder, out, trade, count, g = "m:" + o["id"], recipe["output_item"], recipe["profession"], o["count"], self.r["grades"][rank]
        best = rank == len(self.r["grades"]) - 1
        # Une arme ou une armure de maître sort déjà trempée : elle ne rend pas de matière en plus.
        dipped = best and out in self.forge.gear and temper.most(self.forge.law, self.w.rules.items[out]) > 0
        back = {}
        for row in recipe["inputs"]:
            put = row["qty"] * count
            kept = 0 if dipped or row["item_id"] in self.r["never_back"] else put * g["back_pct"] // 100
            if kept:
                back[row["item_id"]] = kept
                self.w.move(holder, actor, row["item_id"], kept, "work_back")
            self.w.move(holder, None, row["item_id"], put - kept, "craft")
        given = temper.name(out, 1) if dipped else out
        qty = self.workshop.yields(actor, recipe) * count
        self.w.move(None, actor, given, qty, "craft")
        self.workshop.practise(actor, recipe, count + g["practice"])
        if best:
            self.w.assign(self.fame, (actor, trade), self.fame.get((actor, trade), 0) + 1)
        first = best and self.workshop.engrave("master:" + o["recipe"], actor)
        self.w.assign(self.open, actor, None)
        return {"done": True, "grade": g["id"], "item": given, "qty": qty, "back": back, "form": o["form"], "care": o["care"], "first": first}
