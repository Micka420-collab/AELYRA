"""Ce qu'un joueur a le droit de lire. Une page inconnue n'existe pas ; chaque page ne parle que de qui la demande.

Un relevé ou une recherche ne parcourt jamais tout le monde : le journal et le marché sont suivis au fur et à mesure,
sinon une personne qui demande sa page en boucle ralentirait toute la ville.
"""
from bisect import bisect_left, insort
from collections import defaultdict, deque
from itertools import islice

from tools.estate.world import Refused, need

PAGE, NAMES = 20, 200                              # lignes par page ; noms par page d'un tirage


class Watched(dict):
    """Une table des règles qui se souvient des lignes touchées depuis la dernière lecture, et de ce qu'elles étaient."""

    def __init__(self, rows):
        super().__init__(rows)
        self.moved = {}

    def __setitem__(self, key, value):
        self.moved.setdefault(key, self.get(key))
        super().__setitem__(key, value)

    def pop(self, key, *default):
        self.moved.setdefault(key, self.get(key))
        return super().pop(key, *default)

    def drain(self):
        """(clé, avant, maintenant) de ce qui a vraiment changé : une transaction défaite remet la même ligne."""
        moved, self.moved = self.moved, {}
        return [(key, old, self.get(key)) for key, old in moved.items() if old is not self.get(key)]


class Follower:
    """Suit le journal du grand livre : les derniers mouvements de chaque compte et de chaque coffre, prêts à lire."""

    def __init__(self, world, keep=50):
        self.w, self.at = world, 0
        self.rows = defaultdict(lambda: deque(maxlen=keep))

    def catch_up(self):
        log = self.w.log
        for row in log[self.at:]:
            if row[1] in ("gold", "item"):
                for holder, sign, other in ((row[2], -1, row[3]), (row[3], 1, row[2])):
                    if holder and holder[:2] in ("b:", "v:"):
                        self.rows[holder].append((row[0], other, row[4] if row[1] == "item" else None, sign * row[-2], row[-1]))
        self.at = len(log)

    def shorter(self, gone):
        """Les plus vieilles lignes viennent de quitter le journal."""
        self.at = max(0, self.at - gone)


class Board:
    """Ventes rangées par marchandise puis par prix : chercher coûte la page demandée, pas le marché entier."""

    def __init__(self, market):
        self.m = market
        self.by, self.of, self.known = defaultdict(list), defaultdict(set), {}

    def touch(self, lid):
        """Remet cette vente à sa place après un changement."""
        old, row = self.known.pop(lid, None), self.m.open.get(lid)
        if old:
            kind, price, owner = old
            rows = self.by[kind]
            del rows[bisect_left(rows, (price, lid))]
            self.of[owner].discard(lid)
        if row:
            kind = row["item"] if "item" in row else "family:" + self.m.herd.animals[row["animal"]].family
            price = row["price"] / row.get("qty", 1)
            insort(self.by[kind], (price, lid))
            self.of[row["owner"]].add(lid)
            self.known[lid] = (kind, price, row["owner"])


VIEWS = {}                                         # page -> (lettres des arguments, méthode)


def view(name, form=""):
    def keep(method):
        VIEWS[name] = (form, method)
        return method
    return keep


def _bag(b, holder):
    return {item_id: qty for item_id in b.w.rules.items if (qty := b.w.count(holder, item_id))}


@view("me")
def me(b, who):
    """Bourse, sac et ce qui change au fil du jour."""
    g, w = b.game, b.w
    meal, until = g.kitchen.active.get(who, (None, 0))
    return {"refuge": g.belt.refuge.get(who) or g.falls.r["default_refuge"], "honors": g.expeditions.firsts.honors(who), "thanks": g.flares.thanks(who), "gold": w.gold.get(who, 0), "bank": w.gold.get(g.bank.account(who), 0), "items": _bag(b, who), "level": w.levels.get(who, 1), "city": g.cities.of(who),
            "guild": g.guilds.of.get(who), "repair": g.hunt.bill(who), "fit": g.hunt.fit(who), "purse_left": g.hunt.left(who), "merchant_left": g.market.purse_left(who),
            "meal": [meal, b._ms(until)] if w.now < until else None, "dungeon": g.expeditions.inside.get(who), "account": b.pseudonym(who),
            "locks": {d: b._ms(h) for d in g.expeditions.ref.dungeons if (h := g.expeditions.locks.get((who, d), 0)) > w.now}}


@view("bank")
def bank(b, who):
    """Compte, envois en route, coffres à soi, de sa guilde et partagés."""
    k = b.game.bank
    b.follower.catch_up()
    coffers = [{"id": c.id, "name": c.name, "stacks": c.stacks, "right": right, "owner": "me" if c.owner == who else "guild" if c.owner.startswith("g:") else b.roster.name(c.owner)}
               for c in k.coffers.values() if (right := k.right(who, c)) is not None]
    return {"gold": b.w.gold.get(k.account(who), 0), "left": k.left(who), "locked": k.locked(who), "opens_ms": 0 if k.locked(who) else b._ms(k.guarded.get(who)), "custody": k.custody_due(who),
            "sent": [{"id": sid, **{f: k.pending[sid][f] for f in ("gold", "fee", "motive")}, "to": b.roster.name(k.pending[sid]["to"]), "due_ms": b._ms(k.pending[sid]["due"])} for sid in k.routes.get(who, ())],
            "moves": [{"at_ms": b._ms(at), "gold": gold, "why": why} for at, _, _, gold, why in reversed(b.follower.rows.get(k.account(who), ()))], "coffers": coffers}


@view("voice")
def voice(b, who):
    """Mes réglages de voix, qui je n'entends plus, et l'heure où ma propre voix revient si elle a été coupée.

    Chaque liste ne montre que les personnages désignés : elle ne dit jamais lesquels ont le même compte. Un personnage supprimé y reste,
    sans nom : il tient lieu de tous ceux de son compte."""
    v, me = b.game.voice, b.pseudonym(who)
    until = v.silenced.get(me, 0)
    named = {name: [[p, b.name(p)] for p in sorted(table.get(me, ()))] for name, table in (("muted", v.muted), ("blocked", v.blocked))}
    return {"on": who in v.on, "foes": who in v.foes, "level": v.r["new_character_level"], **named, "silent_ms": b._ms(until) if until > b.w.now else 0}


@view("coffer", "s")
def coffer(b, who, vid):
    k = b.game.bank
    content = k.content(who, vid)                  # refuse qui n'a pas le droit de regarder
    b.follower.catch_up()
    return {"items": content, "moves": [{"at_ms": b._ms(at), "who": b.roster.name(other), "item": item, "qty": qty} for at, other, item, qty, _ in reversed(b.follower.rows.get("v:" + vid, ())) if item]}


def _listing(b, who, lid):
    m, row = b.game.market, b.game.market.open[lid]
    out = {"id": lid, "price": row["price"], "city": row["city"], "seller": b.roster.name(row["owner"]), "mine": row["owner"] == who, "since_ms": b._ms(row["since"])}
    if b.game.cities.of(who) is not None:
        out["courier"] = b.game.cities.courier(who, row)
    return {**out, "item": row["item"], "qty": row["qty"]} if "item" in row else {**out, "animal": m.herd.certificate(row["animal"])}


@view("market", "s/i")
def market(b, who, kind, page=0):
    """Ventes d'un objet, ou d'une famille d'animaux (« family:nom »), de la moins chère à la plus chère. `course` : ce que les gens
    paient vraiment, quand assez de ventes le disent."""
    need(0 <= page < 1000, "Page inconnue")
    rows = b.board.by.get(kind, [])
    return {"total": len(rows), "page": page, "course": b.game.market.course(kind), "rows": [_listing(b, who, lid) for _, lid in rows[page * PAGE:(page + 1) * PAGE]]}


@view("market.mine")
def market_mine(b, who):
    guild = b.game.guilds.of.get(who)
    lids = sorted(b.board.of.get(who, ())) + (sorted(b.board.of.get("g:" + guild, ())) if guild else [])
    return {"rows": [_listing(b, who, lid) for lid in lids], "fee_bps": b.game.market.fee_bps(who)}


@view("port")
def port(b, who):
    """Ce que vend le marchand de cette ville, à l'unité, et ce qu'il reprend du sac."""
    m, city = b.game.market, b.game.cities.here(who)

    def prices(price, items):
        for item_id in items:
            try:
                yield item_id, price(item_id)
            except Refused:
                pass                               # il n'en a pas, ou n'en veut pas
    return {"city": city, "shop": b.lately("port " + city, 5, lambda: dict(prices(lambda i: m.shop_price(city, i, 1), b.w.rules.items))),
            "buyback": dict(prices(lambda i: m.buyback_price(i, 1), _bag(b, who))), "merchant_left": m.purse_left(who)}


@view("price", "si")
def price(b, who, item_id, qty):
    """Le prix exact d'une quantité : celui que l'écran montre et que la commande redonne."""
    m, city = b.game.market, b.game.cities.here(who)
    out = {}
    for name, ask in (("shop", lambda: m.shop_price(city, item_id, qty)), ("buyback", lambda: m.buyback_price(item_id, qty))):
        try:
            out[name] = ask()
        except Refused:
            out[name] = None
    return out


# -- troc ------------------------------------------------------------------------------
def table(b, who):
    """Son troc en cours et les invitations reçues."""
    t, w = b.game.barter, b.w
    asks = [{"who": a, "name": b.name(a), "until_ms": b._ms(at + t.r["invite_min"] / 60)} for a, (target, at) in t.asked.items() if target == who and w.now - at <= t.r["invite_min"] / 60]
    row, mine = t.tables.get(t.at.get(who)), t.asked.get(who)
    if row is not None:
        other = next(p for p in row["sides"] if p != who)
        side = lambda p: {"goods": dict(row["goods"][p]), "gold": row["gold"][p], "yes": p in row["yes"]}
        row = {"who": other, "name": b.name(other), "version": row["version"], "mine": side(who), "theirs": side(other), "costs": t.costs(who), "until_ms": b._ms(row["since"] + t.r["idle_min"] / 60)}
    return {"table": row, "asks": asks, "asked": mine and mine[0]}


@view("barter")
def barter(b, who):
    return table(b, who)


@view("swaps", "/is")
def swaps(b, who, page=0, item_id=""):
    """Le tableau de troc, le plus récent d'abord ; avec un objet, ce qui le donne ou le cherche."""
    need(0 <= page < 50, "Page inconnue")          # chaque page relit celles d'avant
    t = b.game.barter
    found, here = b.swaps.get(item_id, {}) if item_id else t.board, b.game.cities.of(who) is not None
    rows = islice(((lid, t.board[lid]) for lid in reversed(found) if not t.blocked(who, t.board[lid]["owner"])), page * PAGE, (page + 1) * PAGE)
    return {"total": len(found), "page": page, "fee_bps": t.r["fee_bps"], "posted": t.posted.get(who, 0),
            "rows": [{"id": lid, "city": row["city"], "give": row["give"], "want": row["want"], "seller": b.name(row["owner"]), "mine": row["owner"] == who, "since_ms": b._ms(row["since"]),
                      "courier": b.game.cities.courier(who, row) if here else None} for lid, row in rows]}


# -- tomber, appeler à l'aide, entrer dans un donjon ------------------------------------------
def _risk(b, risk):
    waiting = [{"id": k["id"], k["place"][0]: k["place"][1], "spot": k["place"][2], "goods": dict(k["goods"]), "outfit": k["outfit"], "others": k["others"], "until_ms": b._ms(k["until"])} for k in risk["waiting"]]
    return {**risk, "goods": dict(risk["goods"]), "waiting": waiting}


@view("falls", "s")
def falls(b, who, zone_id):
    """Ce que tomber dans cette zone coûterait, et les baluchons qui attendent déjà."""
    return _risk(b, b.game.falls.risk(who, zone_id))


def call(b, qid):
    """Sa propre fusée, et qui a répondu."""
    c = b.game.flares.calls.get(qid)
    row = lambda p: {"who": p, "name": b.name(p), "level": b.w.levels.get(p, 1), "class": b.sheets.get(p)}
    return c and {**b._flare(qid, c), "answers": [row(p) for p in c["answers"]], "friends": [row(p) for p in c["friends"]]}


@view("sky")
def sky(b, who):
    f = b.game.flares
    return {"flares": [{**row, "name": b.name(row["who"]), "until_ms": b._ms(row["until"])} for row in f.sky(who)], "mine": call(b, f.by.get(who)), "said": f.said.get(who)}


@view("door", "s")
def door(b, who, dungeon_id):
    """Tout ce que montre l'entrée d'un donjon avant d'y entrer : annonce, exigences, danger pour ce groupe-ci, et la stèle."""
    o = b.x.omen(who, dungeon_id)
    stone, alone = o["stone"], o["stone"]["alone"]
    teams = [{**t, "at": b._ms(t["at"]), "names": [b.name(p) for p in t["names"]], "guild": b.guild(t["guild"])} for t in stone["teams"]]
    return {**o, "party": [{**p, "name": b.name(p["who"])} for p in o["party"]], "risk": _risk(b, o["risk"]),
            "stone": {**stone, "teams": teams, "alone": alone and {"at": b._ms(alone[0]), "name": b.name(alone[1])}, "sure_at": b._ms(stone["sure_at"])}}


@view("guild")
def guild(b, who):
    gs = b.game.guilds
    g = gs.guild_of(who)
    need(g is not None, "Tu n’as pas de guilde")
    signs = gs.allowed(who, "withdraw")
    return {"id": g.id, "name": g.name, "rank": g.ranks[who], "rights": gs.rank(who)["permissions"], "capacity": gs.capacity(g), "gold": b.w.gold.get(g.holder, 0), "items": _bag(b, g.holder),
            "members": [{"who": p, "name": b.roster.name(p), "rank": rank, "here": p in b.present} for p, rank in g.ranks.items()],
            "asks": [{"id": rid, "by": b.roster.name(a["by"]), "gold": a["gold"], "until_ms": b._ms(a["until"])} for rid, a in g.asked.items() if a["until"] >= b.w.now] if signs else [],
            "victories": sorted(g.victories), "display": list(g.display)}


@view("hall", "s")
def hall(b, who, gid):
    """Salle des victoires d'une guilde : elle est faite pour être visitée."""
    need(gid in b.game.guilds.guilds, "Guilde inconnue")
    return [{**row, "first": b._ms(row["first"]), "party": [b.roster.name(p) for p in row["party"]]} for row in b.game.guilds.hall(gid)]


@view("animals", "/i")
def animals(b, who, page=0):
    """Animaux à soi et de sa guilde. `waiting` : montures gagnées dans l'histoire, qui attendent une place à l'écurie."""
    need(0 <= page < 1000, "Page inconnue")
    h, guild = b.game.herd, b.game.guilds.of.get(who)
    mine = h.of(who) + (h.of("g:" + guild) if guild else [])
    return {"total": len(mine), "page": page, "waiting": list(b.gifts.get(who, ())),
            "rows": [{**h.certificate(a.id), "name": a.name, "pen": a.pen, "gear": dict(a.gear), "guild": a.owner != who, "listed": a.listed} for a in mine[page * PAGE:(page + 1) * PAGE]]}


@view("estates")
def estates(b, who):
    e, guild = b.game.estates, b.game.guilds.of.get(who)
    return [{"id": x.id, "plot": x.plot, "offer": x.offer, "guild": x.owner != who, "access": x.access, "rooms": sorted(x.rooms)} for x in e.owned.values() if x.owner == who or (guild and x.owner == "g:" + guild)]


@view("house", "ss")
def house(b, who, eid, room):
    """Une pièce telle qu'elle est meublée. La même règle qu'à la porte dit qui peut la voir."""
    e = b.game.estates
    need(eid in e.owned and e.can_enter(who, eid) and room in e.owned[eid].rooms, "Tu ne peux pas entrer ici")
    return e.owned[eid].rooms[room]


@view("town")
def town(b, who):
    """Chantier du mois, port de la fête et votes : les mêmes pour tout le monde, sans montant par personne."""
    g, f = b.game, b.game.feast
    p = g.works.current()
    now = {"story": b.town.public(), "harbour": {"mine": f.steps[:f.boats.get(who, 0)], "left": f.left(who), "lanterns": b.lately("lanterns", 10, lambda: f.harbour()["lanterns"])}}
    if p is not None and p["id"] in g.works.goal:
        now["works"] = {"id": p["id"], "goal": g.works.goal[p["id"]], "raised": g.works.raised.get(p["id"], 0), "mine": g.works.gifts.get((p["id"], who), 0),
                        "share": g.works.share(p["id"]), "wall": b.lately("wall", 60, lambda: [b.roster.name(x) for x in g.works.wall(p["id"])[:200]])}
    return now


@view("trail", "s/i")
def trail(b, who, uid, page=0):
    """Une piste et son tirage, avec la liste de ceux qui l'ont finie : de quoi refaire le tirage chez soi."""
    t = b.game.trails
    need(uid in t.published and 0 <= page < 1000, "Page inconnue")
    return {**b.trail(uid), "page": page, "entrants": list(t.published[uid].get("entrants", ())[page * NAMES:(page + 1) * NAMES])}
