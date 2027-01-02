"""Tremper et démonter : une pièce s'améliore de ville en ville, ou se défait pour en nourrir une autre.

Cinq trempes, une par ville de titan, dans l'ordre. Rien ne rate et rien ne
casse : on paie, on donne ses matières, la pièce passe au palier suivant. La
règle de combat est dans tools/combat/temper.py.
"""
from ..combat import temper
from .world import need, whole


class Forge:
    def __init__(self, world, cities, truces, workshop, kept):
        self.w, self.cities, self.truces, self.workshop = world, cities, truces, workshop
        self.r, self.undoing, self.law = world.rules.crafts["temper"], world.rules.crafts["undo"], world.rules.equipment["temper"]
        self.gear = {e["id"]: e for e in world.rules.equipment["records"]}
        self.kept = frozenset(kept)                # pièces du premier jour : données à tout le monde, donc jamais démontées
        self.account = lambda who: who             # posé par Game : personnage -> compte
        self.fee_pct = lambda who, city: 100       # posé par Game : part demandée par le maître, selon l'estime de sa ville

    def step(self, who, item_id):
        """Le palier suivant et tout ce qu'il demande, à montrer avant de payer."""
        base, tier = temper.split(item_id)
        row, item = self.gear.get(base), self.w.rules.items.get(item_id) if type(item_id) is str else None
        need(row is not None and item is not None, "Cette pièce ne se trempe pas")
        need(tier < temper.most(self.law, item), "Cette pièce ne supporte pas une trempe de plus")
        t = self.r["tiers"][tier]
        asked = {t["component"]: 1, "loose_thread": t["threads"]}
        if t["beats"]:
            asked[next(b["item"] for b in self.r["beats"] if row["item_level"] <= b["item_level"])] = t["beats"]
        both = self.r["together"]["fee_pct"] if t["tier"] == self.r["together"]["tier"] and self.together(who, t["city"]) else 100
        fee = -(-temper.fee(self.law, row["item_level"], tier + 1) * both * self.fee_pct(who, t["city"]) // 10000)      # arrondi au-dessus
        return {"item": temper.name(base, tier + 1), "tier": tier + 1, "city": t["city"], "npc": t["npc"], "fee": fee, "asks": asked, "last": tier + 1 == temper.most(self.law, item)}

    def together(self, who, city):
        """Vrai si quelqu'un d'autre du groupe est dans cette ville. Un second personnage du même compte ne compte pas."""
        party = self.truces.party_of.get(who)
        return party is not None and any(p == party and self.account(x) != self.account(who) and self.cities.of(x) == city and not self.cities.busy(x) for x, p in self.truces.party_of.items())

    def temper(self, actor, item_id, fee):
        """Passe une pièce du sac au palier suivant, au prix que le joueur a vu."""
        here, step = self.cities.here(actor), self.step(actor, item_id)
        need(self.cities.touching(here, step["city"]), "Cette trempe se fait à " + self.cities.r[step["city"]]["name"])
        need(fee == step["fee"], "Le prix a changé")
        for asked, qty in step["asks"].items():
            self.w.move(actor, None, asked, qty, "temper")
        self.w.pay(actor, None, fee, "temper_fee")
        self.w.move(actor, None, item_id, 1, "temper")
        self.w.move(None, actor, step["item"], 1, "temper")
        if step["last"]:
            self.workshop.engrave("temper:" + temper.split(item_id)[0], actor)
        return step["item"]

    def threads(self, item_id):
        """Fils rendus par une pièce : selon sa rareté, plus une part de ceux de ses trempes."""
        base, tier = temper.split(item_id)
        put = sum(t["threads"] for t in self.r["tiers"][:tier])
        return self.undoing["threads"][self.w.rules.items[base]["rarity"]] + put * self.undoing["tempered_back_pct"] // 100

    def undo(self, actor, item_id, count):
        self.cities.here(actor)
        base = temper.split(item_id)[0]
        need(base in self.gear and item_id in self.w.rules.items, "Cette pièce ne se démonte pas")
        need(base not in self.kept, "Elle t’a vu commencer : elle ne se démonte pas")
        self.w.move(actor, None, item_id, whole(count, 1, 50), "undo")
        got = self.threads(item_id) * count
        self.w.move(None, actor, "loose_thread", got, "undo")
        return got
