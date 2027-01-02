"""Les pages des métiers, de la garde-robe, des maisons et des diamants. Même règle que `views` : chacune ne parle que de qui la
demande, ou de ce que tout le monde peut voir.

Les règles comptent en heures du jeu et nomment les gens par leur numéro. Ici, une heure devient un instant en millisecondes, et un
numéro prend son nom.
"""
from bisect import bisect_left, insort
from collections import defaultdict
from itertools import chain, islice

from tools.combat import temper
from tools.estate.world import Refused, need

from .views import view

MOMENTS = {"at": "at_ms", "until": "until_ms", "ends_at": "ends_ms", "alone": "alone_ms"}      # heure du jeu -> instant


def dated(b, v):
    """La même page, ses heures changées en instants."""
    if isinstance(v, dict):
        return {MOMENTS.get(key, key): b._ms(x) if key in MOMENTS and (x is None or type(x) in (int, float)) else dated(b, x) for key, x in v.items()}
    return [dated(b, x) for x in v] if isinstance(v, (list, tuple)) else v


def asked(job):
    """Ce que dit la règle, ou rien et la raison."""
    try:
        return job(), ""
    except Refused as e:
        return None, str(e)


# -- métiers, comptoirs, commandes --------------------------------------------------------------
class Wanted:
    """Commandes ouvertes, rangées par métier puis par urgence : en lire une page ne relit pas celles de toute la ville."""

    def __init__(self, orders):
        self.o = orders
        self.by, self.to, self.known = defaultdict(list), defaultdict(set), {}

    def touch(self, oid):
        """Remet cette commande à sa place après un changement."""
        old, row = self.known.pop(oid, None), self.o.open.get(oid)
        if old:
            trade, until, to = old
            for kind in (None, trade):
                rows = self.by[kind]
                del rows[bisect_left(rows, (until, oid))]
            self.to[to].discard(oid)
            if not self.to[to]:
                del self.to[to]
        if row and row["qty"]:
            trade, until, to = self.o.trade(row), row["until"], self.o.account(row["to"]) if "to" in row else None
            for kind in (None, trade):
                insort(self.by[kind], (until, oid))
            self.to[to].add(oid)
            self.known[oid] = trade, until, to

    def page(self, who, trade, first, count):
        """Les mêmes lignes que `Orders.board`, dans le même ordre : celles qui attendent cette personne, puis les plus pressées."""
        o, mine, now = self.o, self.o.account(who), self.o.w.now
        yours = sorted((o.open[oid]["until"], oid) for oid in self.to.get(mine, ()) if trade in (None, self.known[oid][0]) and now < o.open[oid]["until"] and o.awaits(who, o.open[oid]))
        rows = self.by.get(trade, ())
        late = {oid for _, oid in yours}
        rest = (oid for _, oid in islice(rows, bisect_left(rows, (now, "~")), None) if oid not in late and o.open[oid]["account"] != mine)
        return [o._shown(who, oid, o.open[oid], oid in late) for oid in islice(chain((oid for _, oid in yours), rest), first, first + count)]


def _sign(b, card):
    return {**card, "name": b.name(card["who"])}


@view("trades")
def trades(b, who):
    """Son enseigne, l'ouvrage en cours, et ce que ses mains peuvent encore faire aujourd'hui."""
    g = b.game
    return {**_sign(b, g.signs.card(who)), "carried": g.signs.carried(who), "work": g.careful.view(who), "works_left": g.careful.left(who)}


@view("sign", "w")
def sign(b, who, other):
    """L'enseigne de quelqu'un : elle est faite pour être lue."""
    need(other in b.roster.cards, "Personnage inconnu")
    return _sign(b, b.game.signs.card(other))


@view("signs")
def signs(b, who):
    """Les enseignes pendues au comptoir de cette ville."""
    city = b.game.cities.here(who)
    return {"city": city, "rows": b.lately("signs " + city, 10, lambda: [_sign(b, card) for card in b.game.signs.board(city)])}


@view("work", "s")
def work(b, who, recipe_id):
    """Avant de commencer un ouvrage soigné : ce qu'il demande, et le nombre de gestes qu'on aura ici."""
    g = b.game
    recipe, _ = g.workshop.ready(who, recipe_id, 1)
    return {"need": g.careful.r["form_by_skill"][recipe["min_skill"] - 1], "hold": g.careful.hold(who, recipe), "yields": g.workshop.yields(who, recipe), "left": g.careful.left(who)}


@view("forge", "s")
def forge(b, who, item_id):
    """La trempe suivante de cette pièce, avec tout ce qu'elle demande, et ce qu'on tirerait à la démonter."""
    f = b.game.forge
    step, why = asked(lambda: f.step(who, item_id))
    base = temper.split(item_id)[0]
    return {"next": step, "why": why, "threads": f.threads(item_id) if item_id in b.w.rules.items and base in f.gear and base not in f.kept else None}


@view("stalls")
def stalls(b, who):
    """Trocs et demandes du jour, au comptoir de cette ville et de celle qu'elle croise. Ce que chacun donne se lit dans la table."""
    g, account = b.game, b.pseudonym(who)
    s, here = g.stalls, g.cities.here(who)
    helped, week = s._today(account)[1], int(b.w.now // 168)
    return [{"city": city, "rows": list(s.today(city)), "left": s.left(who, city), "helped": {oid: n for oid, n in helped.items() if s.city_of[oid] == city}, "esteem": s.esteem.get((account, city), 0),
             "rank": s.rank(who, city), "fee_pct": s.fee_pct(who, city), "gift": bool(s._best(who, city, "gift", False)) and s.gifts.get((account, city)) != week} for city in s.r["cities"] if g.cities.touching(here, city)]


@view("lost")
def lost(b, who):
    """Procédés perdus : ce que l'on a trouvé, ses derniers essais, et ce que les maîtres pourront enseigner."""
    g, account = b.game, b.pseudonym(who)
    found, rows = g.lost, []
    for pid in found.rows:
        first = g.workshop.firsts.get("lost:" + pid)
        rows.append({"id": pid, "known": (account, pid) in found.known, "tries": [{"order": order, "placed": placed, "strayed": strayed} for order, placed, strayed in found.notes.get((account, pid), ())],
                     "first": first and b.name(first[0]), "taught_ms": b._ms(first[1] + found.r["teach_after_days"] * 24) if first else 0})
    return {"left": found.left(who), "rows": rows}


@view("orders", "/oi")
def orders(b, who, trade=None, page=0):
    """Les commandes des autres, toutes ou celles d'un métier. `why` : ce qui empêche de livrer celle-ci."""
    need(0 <= page < 50, "Page inconnue")          # chaque page relit celles d'avant
    size = b.game.orders.r["board_rows"]
    rows = b.wanted.page(who, trade, page * size, size)
    return {"page": page, "last": len(rows) < size, "rows": dated(b, rows)}


@view("orders.mine")
def orders_mine(b, who):
    """Ses propres commandes, et ce qui attend déjà au comptoir."""
    rows = dated(b, b.game.orders.ours(who))
    return {"most": b.game.orders.r["open_max"], "rows": [{**row, "to": row["to"] and {"who": row["to"], "name": b.name(row["to"])}} for row in rows]}


# -- niveau, titres, tenues ----------------------------------------------------------------------
@view("growth")
def growth(b, who):
    """Où en est cette personne : points, plaques, exploits, titres."""
    return dated(b, b.game.evolution.page(who))


@view("wardrobe")
def wardrobe(b, who):
    return dated(b, b.game.outfits.page(who))


@view("person", "w")
def person(b, who, other):
    """Ce que tout le monde voit de quelqu'un, et que les zones montrent déjà."""
    need(other in b.roster.cards, "Personnage inconnu")
    card = b.roster.cards[other]
    return {"who": other, "name": card["name"], "hero": card["body"], "school": card["school"], "voie": card["voie"], **b._face(other)}


@view("moments", "/iii")
def moments(b, who, *played):
    """Petites scènes à jouer au prochain endroit calme. L'écran redonne `mark` quand il les a jouées : elles ne reviendront plus."""
    e = b.game.evolution
    _, now = e.moments(who)
    if len(played) == len(now) and all(0 <= n <= most for n, most in zip(played, now)) and not b.stopped:
        e.witness(who, tuple(max(pair) for pair in zip(played, e.played.get(who, (0, 0, 0)))))
    scenes, mark = e.moments(who)
    return {"scenes": scenes, "mark": mark}


# -- maisons vivantes ------------------------------------------------------------------------------
@view("front", "s")
def front(b, who, eid):
    """Ce qu'un passant voit d'une façade."""
    k = b.game.keepsakes
    stage = k.growth(eid)
    e = b.game.estates.owned[eid]
    return {"id": eid, "plot": e.plot, "offer": e.offer, "name": e.name, "growth": stage}


@view("home", "s")
def home(b, who, eid):
    """Une maison telle que la voit qui a le droit d'y entrer. Le journal ne va qu'aux gens de la maison : la règle y veille."""
    out = dated(b, b.game.keepsakes.showcase(who, eid))
    for row in chain(out["book"], out["notches"], out["journal"] or ()):
        row["name"] = b.name(row["who"])
    for row in chain.from_iterable(out["rooms"].values()):
        row["by_name"] = b.name(row["by"]) if row["by"] else ""
    return {**out, "host": out["guild"] or b.name(out["owner"])}


@view("keepsakes")
def keepsakes(b, who):
    """Tout ce que cette personne peut exposer."""
    k = b.game.keepsakes
    return [{"proof": proof, "at_ms": b._ms(at), **k.label(proof)} for proof, at in sorted(k.facts(who).items())]


# -- diamants ------------------------------------------------------------------------------------------
def _names(b, rows):
    return [{**row, "names": [b.name(p) for p in row["names"]]} for row in rows]


@view("purse")
def purse(b, who):
    """Diamants gagnés, achetés, et ceux qui sèchent encore."""
    page = dated(b, b.desk.bourse(who))
    return {**page, "gems": _names(b, page["gems"])}


@view("showcase")
def showcase(b, who):
    return dated(b, b.desk.window(who))


@view("words")
def words(b, who):
    """Paroles tenues et à tenir. `open` : on peut en donner en ce moment."""
    page = dated(b, b.desk.words(who))
    return {**page, "open": b.oaths, "words": _names(b, page["words"])}


@view("oath", "s")
def oath(b, who, dungeon_id):
    """Devant un donjon : ce que ce groupe-ci peut promettre."""
    page = dated(b, b.desk.door(who, dungeon_id))
    return {**page, "open": b.oaths, "words": page["words"] if b.oaths else [], "party": [{**p, "name": b.name(p["who"])} for p in page["party"]]}


@view("watching")
def watching(b, who):
    """Pendant l'expédition : chaque partie de la parole, tenue jusqu'ici ou rompue."""
    return dated(b, b.desk.watching(who))
