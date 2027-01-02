"""La partie d'essai commune aux écrans : un petit monde joué par le serveur de référence, tools/estate.

Tout passe par `Game.do`, donc par les vraies règles : un écran ne peut pas montrer un état que le jeu refuserait.
Les personnages sont inventés. La même graine donne toujours le même monde ; `build()` en rend un neuf à chaque appel,
pour que les essais puissent le modifier.
"""
from contextlib import contextmanager
from functools import lru_cache

from tools.estate.game import COMMANDS, Game
from tools.estate.world import MAX_AMOUNT

ME = "c:Nérissane"
LEVELS = {"Nérissane": 14, "Ondine": 22, "Taro": 17, "Séléné": 12, "Bastorin": 9, "Mirène": 19, "Corentin": 11, "Halcyon": 24, "Lulune": 8, "Osmane": 16,
          "Perle-Rousse": 13, "Vadim": 21, "Écume": 10, "Tamaris": 15, "Jorne": 7, "Aliénor des Digues": 18}
GUILD = ("Nérissane", "Ondine", "Taro", "Séléné", "Bastorin", "Mirène", "Corentin", "Halcyon", "Lulune", "Osmane", "Perle-Rousse")
PARTY = ("Nérissane", "Ondine", "Taro", "Séléné")
GIFTS = {"Séléné": 35, "Mirène": 120, "Halcyon": 400, "Osmane": 60}          # or déposé au trésor en arrivant dans la guilde
AROUND = {"Nérissane": (0, 0), "Ondine": (1.2, 1), "Taro": (-5, 4), "Écume": (-2, -8), "Vadim": (7, -3), "Aliénor des Digues": (6, 5), "Jorne": (7, 8)}   # sur le quai, en mètres
BAG = (("tide_axe", 1), ("tide_axe_t2", 1), ("loose_thread", 14), ("noon_wax", 2), ("beat_faint", 1), ("ore_fragment", 64), ("living_fiber", 112), ("amber_sap", 37), ("jade_shard", 9), ("echo_shard", 4), ("heal_draught", 14), ("clean_water", 20),
       ("rib_bread", 6), ("quay_stew", 3), ("storm_tea", 2), ("repair_kit", 3), ("ash_antidote", 5), ("calm_lure", 4), ("song_lure", 1), ("amber_mash", 18), ("current_grain", 7),
       ("lichen_bale", 9), ("hearth_feast", 2), ("saddle_keel", 1), ("bags_caravan", 1), ("charm_calm", 1), ("wind_charm", 1), ("thirteenth_tide_pearl", 1), ("keel_plate", 21),
       ("quay_map", 1), ("molt_canteen", 1), ("pen_trough", 1), ("memory_thread", 6), ("cinder_core", 12))


class Partie:
    """Le monde, et de quoi y agir sans répéter les clés de demande."""

    def __init__(self, seed=7):
        self.game = Game(seed=seed, secret=b"partie d'essai, aucun secret ici")
        self.n, self.far = 0, 1000

    def do(self, who, command, *args):
        self.n += 1
        return self.game.do(f"{int(self.game.world.now // 24)}:essai{self.n}", f"c:{who}", command, *args)

    def give(self, who, gold=0, items=()):
        self.game.world.grant(f"c:{who}", gold, [i for i in items if i[0] in self.game.world.rules.items])

    @contextmanager
    def apart(self):
        """Des identifiants numérotés dès 1001 : ce qui se passe ici ne décale aucun numéro des autres écrans."""
        w = self.game.world
        serial, w._serial = w._serial, self.far
        yield
        self.far, w._serial = w._serial, serial


def build(seed=7):
    p = Partie(seed)
    g, w = p.game, p.game.world
    w.advance(24 * 28 + 15)
    w.levels.update({f"c:{n}": lv for n, lv in LEVELS.items()})
    for name, lv in LEVELS.items():
        p.give(name, 400 + 90 * lv)
    furniture = [r["id"] for r in w.rules.estate["furniture"]]
    wearable = [r["id"] for r in w.rules.items.values() if r["category"] in ("weapon", "armor") and r["min_level"] <= 16 and r["tradable"] and "tier" not in r]
    p.give("Nérissane", 1310, [*BAG, *((i, 1 + k % 3) for k, i in enumerate(furniture)), *((i, 1) for i in wearable[::4])])
    for k, name in enumerate(LEVELS):
        p.give(name, 0, [(i, 1) for i in wearable[k::7]] + [("ore_fragment", 90), ("jade_shard", 6), ("amber_sap", 40), ("echo_shard", 5), ("heal_draught", 12), (furniture[k % len(furniture)], 2)])
    if w.gold[ME] < 3000:
        p.give("Nérissane", 3000 - w.gold[ME])
    w.apply(g.bank.keep, ME)                                   # première connexion de la semaine

    with p.apart():
        lineage(p)
    guild(p)
    homes(p)
    herd(p)
    bank(p)
    market(p)
    w.apply(g.hunt.wear, ME, 2.5, 1)
    g.truces.enter(ME, "orea_quay")
    counter(p)
    crafters(p)
    w.advance(5.5)
    w.apply(g.bank.deliver)
    today(p)
    voices(p)
    p.do("Ondine", "guild.ask", 1200)                          # en dernier : aucun autre identifiant ne change
    if bad := w.audit():
        raise RuntimeError("Partie d'essai incohérente : " + ", ".join(bad))
    return p


def guild(p):
    g, w = p.game, p.game.world
    gid = p.do("Ondine", "guild.create", "Les Lanternes du Quai")
    p.give("Ondine", 9000)
    p.do("Ondine", "guild.deposit_gold", 8200)
    bosses = [r["id"] for r in w.rules.creatures.values() if r["disposition"] in ("boss", "raid")][:5]
    for n, name in enumerate(GUILD):
        if name != "Ondine":
            w.advance(7)
            p.do("Ondine", "guild.invite", f"c:{name}")
            p.do(name, "guild.accept", gid)
        if name in GIFTS:
            p.do(name, "guild.deposit_gold", GIFTS[name])
        k = n - 3                                              # une victoire dès que ses quatre personnes sont là
        for again in range(1 + k % 3 if 0 <= k < len(bosses) else 0):
            w.apply(g.guilds.record_victory, f"essai-{bosses[k]}-{again}", bosses[k], [f"c:{m}" for m in GUILD[k:k + 4]], 412.0 - 21 * again + 37 * k)
    p.do("Ondine", "estate.buy", "plot_orea_refuge_guild_hq_01")
    for name, rank in (("Nérissane", "officer"), ("Halcyon", "officer"), ("Taro", "member"), ("Mirène", "member"), ("Séléné", "member"), ("Osmane", "member"), ("Corentin", "member")):
        p.do("Ondine", "guild.promote", f"c:{name}", rank)
    w.advance(w.rules.economy["bank"]["guild_two_keys"]["rank_age_h"])          # un rang signe après trois jours
    p.do("Nérissane", "guild.invite", "c:Tamaris")
    p.do("Taro", "guild.deposit_item", "ore_fragment", 40)
    p.do("Mirène", "guild.deposit_item", "jade_shard", 4)
    p.do("Halcyon", "guild.ask", 900)
    p.do("Halcyon", "guild.take", "ore_fragment", 12)
    p.do("Ondine", "guild.exhibit", bosses[:2])
    for name in PARTY:
        g.truces.set_party(f"c:{name}", "p1")


def voices(p):
    """Le soir sur le quai. Trois voix se sont tues, trois autres parlent. Positions et écoute sont tenues par le serveur vocal."""
    g, w = p.game, p.game.world
    for name, (x, y) in AROUND.items():
        g.truces.enter(f"c:{name}", "orea_quay")
        p.do(name, "voice.set", True, False)
        g.voice.place[f"c:{name}"] = ("quai", x, y)
    before = ("Vadim", "Aliénor des Digues", "Jorne")
    for name in before:
        p.do(name, "voice.talk", "speech")
    g.voice.mix(ME)
    w.advance(40 / 3600)
    for name in before:
        p.do(name, "voice.hush")
    for name, mode in (("Ondine", "whisper"), ("Taro", "speech"), ("Écume", "speech")):
        p.do(name, "voice.talk", mode)
    g.voice.mix(ME)
    p.do("Nérissane", "voice.mute", "c:Vadim", True)


def homes(p):
    p.do("Nérissane", "estate.buy", "plot_orea_refuge_house_01")
    house = p.do("Nérissane", "estate.buy", "plot_orea_quay_house_01")
    first = next(iter(p.game.estates.owned[house].rooms))
    # Un salon : bibliothèque et four contre le mur du fond, le fauteuil sur son tapis, la table près de l'entrée.
    p.do("Nérissane", "estate.furnish", house, first, [["sun_rug", .25, .25, 0], ["astral_chair", .25, .5, 195], ["table_coral", -1.5, -1, 15], ["salt_bookcase", -1.25, 3.567, 180],
                                                 ["hearth_oven", 1.25, 3.317, 180], ["tide_harp", -3.25, 2.5, 225], ["quay_lantern", 1.75, 0, 0]])
    p.do("Nérissane", "estate.access", house, "friends")
    p.do("Nérissane", "estate.friend", house, "c:Séléné", True)


def beast(p, who, family, name, sex, xp, gauges, coat=None):
    """Un animal adulte rencontré autrefois. `gauges` : appétit, repos, confiance, éveil."""
    g = p.game

    def born():
        a = g.herd.wild(family, f"c:{who}")
        a.name, a.sex, a.xp = name, sex, xp
        a.gauges.update(zip(("satiety", "rest", "trust", "spark"), map(float, gauges)))
        if coat:
            a.coat = tuple(f"{family}_s{n}" for n in coat)
        return a
    return p.game.world.apply(born)


def lineage(p):
    """Douze jours d'élevage, avant la guilde : deux générations de bêtes de caravane, la seconde avec une saillie payée à Halcyon."""
    g, w = p.game, p.game.world
    end, r = w.now + 24 * 12, w.rules.breeding["rules"]
    pen = p.do("Nérissane", "estate.buy", "plot_flank_pastures_pen_01")
    p.give("Nérissane", w.rules.offers["pen_medium"]["price_gold"], [("pen_trough", 1), ("pen_course", 1), ("amber_mash", 4)])
    p.do("Nérissane", "estate.upgrade", pen)
    for thing in ("pen_trough", "pen_course"):
        p.do("Nérissane", "pen.object", pen, thing)

    def birth(mother, father, name, sex, *stud):
        p.give("Nérissane", r["breed"]["fee_gold"] + sum(stud[1:]))
        p.do("Nérissane", "animal.breed", mother.id, father.id, *stud)
        w.advance(g.herd.family(mother)["gestation_h"])
        young = g.herd.animals[p.do("Nérissane", "animal.birth", mother.id)[0]]
        p.do("Nérissane", "animal.name", young.id, name)
        young.sex = sex                                        # fixé, pour que l'histoire tienne quel que soit le tirage
        for day in range(4):                                   # quatre jours de soins : adulte, confiant et de niveau 5
            for _ in range(r["care"]["per_day"]):
                p.do("Nérissane", "animal.care", young.id)
            if day % 2:
                p.do("Nérissane", "animal.feed", young.id, "amber_mash")
            w.advance(24)
        return young

    mother = beast(p, "Nérissane", "caravan_beast", "Brindille", "F", 900, (88, 90, 95, 86), (1, 2))
    father = beast(p, "Nérissane", "caravan_beast", "Ressac", "M", 5200, (81, 82, 84, 80), (3, 1))
    for a, deed in ((father, "storm_crossed"), (mother, "festival_days")):
        w.apply(g.herd.lived, a.id, deed, next(m["count"] for m in w.rules.marks.values() if m["deed"] == deed))
        p.do("Nérissane", "animal.move", a.id, pen)
    first = birth(mother, father, "Tison", "F")
    stud = beast(p, "Halcyon", "caravan_beast", "Gros-Temps", "M", 3100, (90, 95, 92, 88), (4, 2))
    p.do("Halcyon", "animal.stud", stud.id, 45)
    birth(first, stud, "Mousse", "M", False, 45)
    w.advance(end - w.now)


def herd(p):
    """L'élevage de Nérissane aujourd'hui : une naissance qui vient, un couple prêt, d'autres qui ne le sont pas, et les mâles des voisins."""
    g, w = p.game, p.game.world
    pens = [next(e.id for e in g.estates.owned.values() if e.owner == ME and w.rules.offers[e.offer]["kind"] == "pen")]
    p.give("Nérissane", w.rules.offers["pen_small"]["price_gold"] + w.rules.offers["pen_medium"]["price_gold"] + w.rules.breeding["rules"]["breed"]["fee_gold"],
           [(i, 1) for i in ("molt_shard_storm", "molt_shard_stone", "first_skin", "pen_shelter", "pen_course", "saddle_woven", "bags_fiber", "skin_sunday", "skin_links")] + [("lineage_pollen", 2)])
    pens.append(p.do("Nérissane", "estate.buy", "plot_orea_heights_pen_01"))
    p.do("Nérissane", "estate.upgrade", pens[1])
    with p.apart():
        p.do("Nérissane", "pen.object", pens[1], "pen_course")
    known = {a.name: a for a in g.herd.animals.values() if a.owner == ME}
    for name in ("Brindille", "Ressac"):
        def ready():
            w.touch(a)
            g.herd.settle(a)
            a.gauges.update(satiety=88.0, rest=90.0, spark=86.0)
        a = known[name]
        w.apply(ready)
    p.do("Nérissane", "animal.evolve", known["Ressac"].id, "a")
    for thing in ("saddle_woven", "bags_fiber"):
        p.do("Nérissane", "animal.equip", known["Ressac"].id, thing)
    p.do("Nérissane", "animal.breed", known["Brindille"].id, known["Ressac"].id)
    p.do("Nérissane", "animal.stud", known["Ressac"].id, 40)
    p.do("Nérissane", "animal.move", known["Mousse"].id, pens[1])
    for name, family, sex, xp, gauges, coat, pen in (("Cannelle", "fold_hare", "F", 14000, (95, 90, 91, 78), (3, 2), 1), ("Virgule", "fold_hare", "M", 1700, (93, 86, 80, 74), (1, 4), 1),
                                                     ("Zénith", "current_glider", "F", 2300, (84, 77, 74, 41), (2, 3), 1), ("Vieux-Port", "sylvarque", "M", 26000, (92, 77, 90, 81), None, None),
                                                     ("Orage", "sylvarque", "F", 400, (60, 40, 33, 52), None, None), ("Praline", "amber_skater", "M", 2600, (78, 85, 72, 66), None, None)):
        a = beast(p, "Nérissane", family, name, sex, xp, gauges, coat)
        if pen is not None:
            p.do("Nérissane", "animal.move", a.id, pens[pen])
    with p.apart():
        beast(p, "Nérissane", "mist_gull", "Ponton", "F", 90, (71, 80, 52, 20))
        for who, family, name, xp, gauges, coat, price in (("Mirène", "fold_hare", "Zigzag", 2900, (96, 92, 88, 90), (4, 4), 60), ("Vadim", "sylvarque", "Ronce", 4400, (91, 88, 95, 83), (3, 1), 85),
                                                           ("Osmane", "current_glider", "Contrevent", 6100, (90, 94, 81, 84), (4, 1), 220)):
            p.do(who, "animal.stud", beast(p, who, family, name, "M", xp, gauges, coat).id, price)


def bank(p):
    w = p.game.world
    p.do("Nérissane", "bank.deposit", 1450)
    w.apply(p.game.bank.keep, ME)                              # une semaine a passé pendant la vie de la guilde
    vid = p.do("Nérissane", "coffer.open", "me", "Réserve du quai")
    p.do("Nérissane", "coffer.put", vid, "ore_fragment", 40)
    p.do("Nérissane", "coffer.put", vid, "keel_plate", 12)
    p.do("Nérissane", "coffer.share", vid, "c:Séléné", "put")
    p.do("Ondine", "coffer.open", "guild", "Coffre commun")
    shared = next(c.id for c in p.game.bank.coffers.values() if c.owner.startswith("g:"))
    p.do("Taro", "coffer.put", shared, "amber_sap", 25)
    for name, gold in (("Taro", 120), ("Ondine", 640)):
        p.do(name, "bank.deposit", 800)
        p.do(name, "bank.send", ME, gold, p.game.bank.fee(gold), "loot_share")
    w.advance(2)
    w.apply(p.game.bank.deliver)
    p.do("Nérissane", "bank.send", "c:Bastorin", 75, p.game.bank.fee(75), "gift")


def counter(p):
    """La veille au soir : un envoi vers quelqu'un de nouveau, un autre repris, des coffres prêtés, une personne qui a bloqué Nérissane."""
    b = p.game.bank
    p.do("Vadim", "voice.block", ME, True)
    p.do("Nérissane", "bank.send", "c:Mirène", 120, b.fee(120), "craft_order")
    p.do("Nérissane", "bank.cancel", p.do("Nérissane", "bank.send", "c:Ondine", 40, b.fee(40), "debt"))
    p.do("Halcyon", "bank.deposit", 700)
    p.do("Halcyon", "bank.send", ME, 300, b.fee(300), "guild_help")
    shared = next(c.id for c in b.coffers.values() if c.owner.startswith("g:"))
    for who, item, qty in (("Osmane", "ore_fragment", 40), ("Halcyon", "heal_draught", 5), ("Ondine", "jade_shard", 3)):
        p.do(who, "coffer.put", shared, item, qty)
    lent = p.do("Taro", "coffer.open", "me", "Cale de Taro")
    for item, qty in (("ore_fragment", 24), ("echo_shard", 2)):
        p.do("Taro", "coffer.put", lent, item, qty)
    p.do("Taro", "coffer.share", lent, ME, "take")
    shown = p.do("Mirène", "coffer.open", "me", "Vitrine de Mirène")
    p.do("Mirène", "coffer.put", shown, "jade_shard", 1)
    p.do("Mirène", "coffer.share", shown, ME, "look")


def crafters(p):
    """La veille, à l'atelier : des gens connus ont gravé leur nom, et le carnet de Nérissane garde trois essais qui n'ont rien donné."""
    g, w = p.game, p.game.world

    def past():
        for trade, n in (("forge", 22), ("alchemy", 25), ("woodwork", 6)):
            w.assign(g.workshop.made, (ME, trade), g.workshop.made.get((ME, trade), 0) + n)
        for days, feat, who in ((41, "lost:lost_tide", "Halcyon"), (33, "master:r_heal", "Ondine"), (12, "temper:tide_axe", "Taro"), (5, "master:r_quay_stew", "Mirène")):
            w.assign(g.workshop.firsts, feat, (f"c:{who}", w.now - 24 * days))
        w.assign(g.lost.known, (g.lost.account("c:Halcyon"), "lost_tide"), w.now - 24 * 41)
    w.apply(past)
    for order in (("clean_water", "kelp_ribbon", "ash_salt", "amber_sap"), ("quay_sardine", "clean_water", "kelp_ribbon", "lamp_petals"), ("keel_plate", "sluice_onion", "clean_water", "ash_salt")):
        p.give("Nérissane", 0, [(i, 1) for i in order])
        p.do("Nérissane", "lost.try", "lost_tide", list(order))


def today(p):
    """Ce matin : un envoi vers quelqu'un de déjà servi, un retrait, un emprunt au coffre commun."""
    b = p.game.bank
    p.do("Nérissane", "bank.send", "c:Bastorin", 60, b.fee(60), "gift")
    p.do("Nérissane", "bank.withdraw", 150)
    p.do("Nérissane", "coffer.take", next(c.id for c in b.coffers.values() if c.owner.startswith("g:")), "ore_fragment", 12)


def market(p):
    g, w = p.game, p.game.world
    zones = {c["id"]: c["zone_ids"][0] for c in w.rules.estate["cities"]}
    for k, name in enumerate(LEVELS):
        if name == "Nérissane":
            continue
        g.truces.enter(f"c:{name}", list(zones.values())[k % len(zones)])
        for j, ((holder, item_id), qty) in enumerate(sorted(w.items.items())):
            item = w.rules.items[item_id]
            if holder != f"c:{name}" or not item["tradable"] or qty < 1 or j % 2:
                continue
            count = max(1, qty // 2)
            p.do(name, "market.sell_item", item_id, count, max(1, round((item["npc_reference_gold"] or 30) * count * (.8 + (k * 7 + j) % 9 / 10))))
            w.advance(.3)
    p.do("Nérissane", "market.sell_item", "amber_sap", 12, 40)
    p.do("Nérissane", "market.sell_item", "cinder_core", 6, 66)
    animals_for_sale(p)
    trades(p)


def animals_for_sale(p):
    """Cinq animaux d'éleveurs voisins, dont un qui a mué, un marqué par ses voyages et un compagnon qui ne se monte pas."""
    g, w = p.game, p.game.world
    for name, family, called, xp, price, mark, form in (("Halcyon", "sylvarque", "Roselin", 2100, 940, "storm_crossed", "a"), ("Vadim", "caravan_beast", "Dune", 700, 260, None, None),
                                                        ("Mirène", "fold_hare", None, 40, 310, None, None), ("Écume", "mist_gull", "Goutte", 160, 85, "festival_days", None),
                                                        ("Osmane", "sylvarque", "Vent-d’Est", 3600, 1180, "km_travelled", None)):
        def born():
            a = g.herd.wild(family, f"c:{name}")
            a.name, a.xp = called, xp
            a.gauges["trust"] = 90.0
            return a
        a = w.apply(born)
        if mark:
            rule = next(m for m in w.rules.marks.values() if m["deed"] == mark)
            w.apply(g.herd.lived, a.id, mark, rule["count"])
        if form:
            first = next(f for f in w.rules.families[family]["forms"] if f["branch"] == form and f["tier"] == 1)
            p.give(name, 0, [(w.rules.mounts["rules"]["evolution"]["items"][0].format(element=first["element"]), 1)])
            p.do(name, "animal.evolve", a.id, form)
        p.do(name, "market.sell_animal", a.id, price)
        w.advance(.4)


def trades(p):
    """Trois ventes de Nérissane trouvent preneur, elle rend service au port et passe un peu de temps à l'établi."""
    g, w = p.game, p.game.world
    w.apply(g.hunt.served, ME)
    for buyer, item, qty, price in (("Taro", "ore_fragment", 14, 36), ("Tamaris", "keel_plate", 3, 42), ("Mirène", "jade_shard", 4, 31)):
        lid = p.do("Nérissane", "market.sell_item", item, qty, price)
        p.do(buyer, "market.buy", lid, price, g.cities.courier(f"c:{buyer}", g.market.open[lid]))
    for recipe, count in (("r_heal", 6), ("r_ration", 2)):
        p.give("Nérissane", 0, [(row["item_id"], row["qty"] * count) for row in w.rules.recipes[recipe]["inputs"]])
        p.do("Nérissane", "craft.make", recipe, count)


@lru_cache(maxsize=1)
def shared():
    """Le même monde pour tous les écrans de la page. À lire seulement."""
    return build()


def purse(p):
    """Ce que tous les écrans savent de la personne : or, compte, niveau, sac. Donné à la page sous le nom « Commun »."""
    w, b, e = p.game.world, p.game.bank, p.game.evolution
    day, gold, week, total = b.sent.get(ME, (0, 0, 0, 0))
    until = b.guarded.get(ME, 0)
    shut = until == float("inf")
    return {"nom": ME[2:], "niveau": w.levels[ME], "or": w.gold[ME], "compte": w.gold[p.game.bank.account(ME)], "ville": p.game.cities.of(ME), "heure": round(w.now * 3600),
            # Limite d'envoi, verrou et ventes conclues dont l'or arrive demain : plusieurs écrans les lisent et les changent.
            "envoye": {"jour": day, "or": gold, "semaine": week, "total": total}, "verrou": {"ferme": shut, "ouverture": 0 if shut else round(until * 3600)},
            "ventes": [{"id": s, "de": x["from"][2:], "or": x["gold"], "arrivee": round(x["due"] * 3600)} for s in b.routes.get(ME, ()) if (x := b.pending[s])["motive"] == "sale"],
            "formes": {verb: form for verb, (_, _, form) in COMMANDS.items()}, "maximum": MAX_AMOUNT,          # pour le serveur de la page
            # Une recette réussie pour la première fois rapporte des points, et le niveau suit : les écrans voient la même montée que le serveur.
            "progression": {"points": e.points_of(ME), "recettes": sorted(e.done(ME, "recipe")), "gain": e.gains["recipe"]["points"], "carre": e.x["rules"]["square"], "dernier": e.x["rules"]["cap_level"]},
            "sac": {i: n for (who, i), n in sorted(w.items.items()) if who == ME and n}}
