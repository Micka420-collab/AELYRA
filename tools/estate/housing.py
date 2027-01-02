"""Domaines : maisons, maison commune, quartier général et enclos.

Les terrains sont instanciés : aucun n'est jamais épuisé, personne ne paie de
loyer et rien n'est saisi. Une maison appartient à une ville : elle voyage avec
son titan et attend son propriétaire. On peut en avoir une par ville. Un aménagement est accepté en entier ou refusé.
"""
from math import cos, hypot, radians, sin

from .herd import Pen
from .world import need

LAYOUT_MAX = 100
WALKER, GRID = .25, .2           # demi-largeur d'une personne et pas du quadrillage, en mètres


class Estate:
    def __init__(self, eid, plot, offer, owner, paid, now):
        self.id, self.plot, self.offer, self.owner, self.paid = eid, plot, offer, owner, paid
        self.access = "private"
        self.friends = frozenset()
        self.rooms = {}             # pièce -> {"walls", "floors", "layout"}
        # Ce que la maison garde, tenu par Keepsakes : nom, emménagement, souvenirs exposés, livre d'or, encoches et journal.
        self.name, self.at, self.shown, self.book, self.notches = None, now, {}, (), ()
        self.journal, self.firsts = (("settled", now, None, None),), ()      # firsts : premières fois déjà passées, même effacées du journal


def angle(yaw):
    """Entre 0 et 360, au millième. Un angle déjà normalisé revient identique : l'écran renvoie ceux qu'il a lus.

    L'arrondi passe avant le tour, comme dans l'écran (furnish.cpp) et dans la page d'essai : sinon un angle négatif au demi-millième donne deux plans."""
    return round(round(yaw, 3) % 360, 3) % 360


def corners(x, z, w, d, yaw):
    c, s = cos(radians(yaw)), sin(radians(yaw))
    return [(x + u * w / 2 * c - v * d / 2 * s, z + u * w / 2 * s + v * d / 2 * c) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def overlap(p, q, eps=1e-6):
    """Axes séparateurs entre deux rectangles tournés."""
    for shape in (p, q):
        for i in range(2):
            ax, az = shape[i + 1][0] - shape[i][0], shape[i + 1][1] - shape[i][1]
            pp, qq = ([ax * x + az * z for x, z in s] for s in (p, q))
            if max(pp) <= min(qq) + eps or max(qq) <= min(pp) + eps:
                return False
    return True


def way_in(half_w, half_d, door, solid):
    """Vrai si une personne passée par la porte atteint au moins la moitié du sol libre."""
    nx, nz = int((half_w - WALKER) * 2 / GRID) + 1, int((half_d - WALKER) * 2 / GRID) + 1
    at = lambda i, k: (WALKER - half_w + i * GRID, WALKER - half_d + k * GRID)
    free = {(i, k) for i in range(nx) for k in range(nz)}
    for a, b, _, d in solid:                       # chaque meuble, grossi de la largeur d'une personne
        w, h = hypot(b[0] - a[0], b[1] - a[1]), hypot(d[0] - a[0], d[1] - a[1])
        ux, uz, vx, vz = (b[0] - a[0]) / w, (b[1] - a[1]) / w, (d[0] - a[0]) / h, (d[1] - a[1]) / h
        def under(cell):
            x, z = at(*cell)
            x, z = x - a[0], z - a[1]
            return -WALKER < x * ux + z * uz < w + WALKER and -WALKER < x * vx + z * vz < h + WALKER
        cx, cz, r = a[0] + (b[0] - a[0] + d[0] - a[0]) / 2, a[1] + (b[1] - a[1] + d[1] - a[1]) / 2, hypot(w, h) / 2 + 2 * WALKER
        spans = [range(max(0, int((c - r + half - WALKER) / GRID)), min(n, int((c + r + half - WALKER) / GRID) + 2)) for c, half, n in ((cx, half_w, nx), (cz, half_d, nz))]
        free.difference_update([cell for i in spans[0] for k in spans[1] if (cell := (i, k)) in free and under(cell)])
    todo = [cell for cell in free if abs(at(*cell)[0]) <= door["width_m"] / 2 and at(*cell)[1] <= door["clear_m"] - half_d]
    seen = set(todo)
    while todo:
        i, k = todo.pop()
        for cell in ((i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)):
            if cell in free and cell not in seen:
                seen.add(cell)
                todo.append(cell)
    return len(seen) * 2 >= len(free)


class Estates:
    def __init__(self, world, guilds, herd, cities):
        self.w, self.guilds, self.herd, self.cities, self.r = world, guilds, herd, cities, world.rules.estate
        self.owned = {}
        self.spend = world.pay                     # posé par la caisse de la boutique : une finition se paie aussi en or de style
        self.keepsakes = None                      # posé par Keepsakes
        self.blocked = lambda a, b: False          # posé par Game : l'une de ces deux personnes a bloqué l'autre
        guilds.estates = herd.estates = self

    # -- droits ---------------------------------------------------------------
    def may(self, who, e, permission):
        return e.owner == who or (e.owner.startswith("g:") and self.guilds.allowed(who, permission, e.owner[2:]))

    def mine(self, actor, eid, permission):
        e = self.owned.get(eid)
        need(e is not None, "Domaine inconnu")
        need(self.may(actor, e, permission), "Tu n’as pas ce droit ici")
        self.w.touch(e)
        return e

    def can_enter(self, who, eid):
        """Décidé par le serveur à la porte, selon le choix du propriétaire.

        Un blocage ferme la porte, dans un sens comme dans l'autre : lire, signer et graver passent tous par ici, donc rien ne le trahit."""
        e = self.owned.get(eid)
        if e is None:
            return False
        if self.may(who, e, "enter"):
            return True
        if any(self.blocked(who, k) for k in self._keepers(e)):
            return False
        if e.access == "public":
            return True
        if e.access == "friends":
            return who in e.friends
        if e.access == "guild":
            gid = self.guilds.of.get(who)
            return gid is not None and gid == (e.owner[2:] if e.owner.startswith("g:") else self.guilds.of.get(e.owner))
        return False

    def _keepers(self, e):
        """Qui tient la porte : le propriétaire ou, pour une guilde, les personnes qui bâtissent."""
        if not e.owner.startswith("g:"):
            return (e.owner,)
        gid = e.owner[2:]
        return [p for p in self.guilds.guilds[gid].ranks if self.guilds.allowed(p, "build", gid)]

    def set_access(self, actor, eid, access):
        need(access in self.r["access"], "Choix inconnu")
        self.mine(actor, eid, "build").access = access

    def set_friend(self, actor, eid, who, on):
        e = self.mine(actor, eid, "build")
        need(who.startswith("c:"), "Personnage inconnu")
        e.friends = e.friends | {who} if on else e.friends - {who}
        need(len(e.friends) <= self.r["friends_max"], "Ta liste est pleine")

    # -- achat --------------------------------------------------------------------
    def buy(self, actor, plot_id, seen=None):
        plot = self.w.rules.plots.get(plot_id)
        need(plot is not None, "Terrain inconnu")
        offer = self.w.rules.offers[plot["offer"]]
        kind, owner, price = offer["kind"], actor, offer["price_gold"]
        city = self.cities.of_zone.get(plot["zone_id"])
        self.cities.outside(actor)
        need(city is None or self.cities.of(actor) == city, "Rends-toi d’abord dans cette ville")
        if kind.startswith("guild") or offer.get("owner") == "guild":
            owner = self.guilds.require(actor, "build").holder
        same = [e for e in self.owned.values() if e.owner == owner and self.w.rules.offers[e.offer]["kind"] == kind]
        if kind == "pen":
            limit = self.r["pen_max_per_owner"][offer["owner"]]
        elif kind == "house":
            # L'alcôve gratuite ne compte pas avec la maison achetée.
            same = [e for e in same if (e.offer == "nook") == (offer["id"] == "nook")]
            limit = self.r["own_max"]["nook" if offer["id"] == "nook" else "house"]
            if offer["id"] != "nook":
                need(all(self.city(e) != city for e in same), "Tu as déjà une maison dans cette ville")
                price = self.house_price(offer, len(same))
        else:
            limit = self.r["own_max"][kind]
        need(len(same) < limit, "Tu possèdes déjà ce type de domaine")
        need(seen in (None, price), "Le prix a changé")
        self._pay(actor, owner, price, "estate_buy")
        e = Estate(self.w.serial("e"), plot_id, offer["id"], owner, price, self.w.now)
        for room in offer.get("rooms", ()):
            if room["price_gold"] == 0:
                e.rooms[room["id"]] = self._bare()
        self.w.assign(self.owned, e.id, e)
        if kind == "pen":
            self.w.assign(self.herd.pens, e.id, Pen(e.id, self.w.now))
        if kind == "guild_hq":
            self.w.put(self.guilds.guilds[owner[2:]], "hq", e.id)
        return e.id

    def _pay(self, actor, owner, gold, why):
        if owner.startswith("g:"):                 # bâtir avec le trésor entame la même limite qu'un retrait
            self.guilds.spend(actor, self.guilds.guilds[owner[2:]], gold)
        self.w.pay(owner, None, gold, why)

    def city(self, e):
        return self.cities.of_zone.get(self.w.rules.plots[e.plot]["zone_id"])

    def furnished(self, owner, city, item_id):
        """Vrai si cette personne a posé ce meuble chez elle, dans cette ville."""
        return any(e.owner == owner and self.city(e) == city and any(row[0] == item_id for room in e.rooms.values() for row in room["layout"]) for e in self.owned.values())

    def house_price(self, offer, owned):
        """Chaque maison de plus coûte plus cher : la première reste à la portée de tous."""
        steps = self.r["extra_house_mult"]
        return offer["price_gold"] * steps[min(owned, len(steps) - 1)]

    def _bare(self):
        return {"walls": self.r["styles"]["walls"][0]["id"], "floors": self.r["styles"]["floors"][0]["id"], "layout": ()}

    def upgrade(self, actor, eid, seen=None):
        """Agrandit sur place : meubles, animaux et victoires restent là. `seen` : le prix lu à l'écran."""
        e = self.mine(actor, eid, "build")
        after = next((o for o in self.w.rules.offers.values() if o.get("upgrade_from") == e.offer), None)
        need(after is not None, "Ce domaine a déjà sa plus grande taille")
        need(seen in (None, after["price_gold"]), "Le prix a changé")
        self._pay(actor, e.owner, after["price_gold"], "estate_upgrade")
        e.offer, e.paid = after["id"], e.paid + after["price_gold"]
        return e.offer

    def add_room(self, actor, eid, room_id, seen=None):
        """Ajoute une pièce. `seen` : le prix lu à l'écran."""
        e = self.mine(actor, eid, "build")
        room = self._room(e, room_id)
        need(room_id not in e.rooms, "Cette pièce existe déjà")
        need(seen in (None, room["price_gold"]), "Le prix a changé")
        self._pay(actor, e.owner, room["price_gold"], "estate_room")
        e.paid += room["price_gold"]
        e.rooms[room_id] = self._bare()
        self.keepsakes.built(e, room_id)

    def _room(self, e, room_id):
        room = next((r for r in self.w.rules.offers[e.offer].get("rooms", ()) if r["id"] == room_id), None)
        need(room is not None, "Pièce inconnue")
        return room

    def sell(self, actor, eid):
        """Rend le terrain contre une part du prix. Les meubles reviennent au propriétaire."""
        e = self.mine(actor, eid, "promote")
        need(e.offer != "nook", "L’alcôve est à toi pour toujours")
        need(not self.herd.inside(eid), "Déplace d’abord les animaux")
        for room in e.rooms.values():
            for item_id, *_ in room["layout"]:
                self.w.move(None, e.owner, item_id, 1, "unfurnish")
        self.w.pay(None, e.owner, int(e.paid * self.r["refund_ratio"]), "estate_sell")
        self.w.assign(self.owned, eid, None)
        if eid in self.herd.pens:
            for item_id in self.herd.unused(eid):
                self.w.move(None, e.owner, item_id, 1, "unfurnish")
            self.w.assign(self.herd.pens, eid, None)
        if e.owner.startswith("g:"):
            g = self.guilds.guilds[e.owner[2:]]
            if g.hq == eid:
                self.w.put(g, "hq", None)
                self.w.put(g, "display", ())      # les victoires restent inscrites

    # -- décoration ---------------------------------------------------------------
    def style(self, actor, eid, room_id, part, style_id):
        e = self.mine(actor, eid, "decorate")
        need(room_id in e.rooms and part in ("walls", "floors"), "Pièce inconnue")
        row = next((s for s in self.r["styles"][part] if s["id"] == style_id), None)
        need(row is not None, "Finition inconnue")
        if e.rooms[room_id][part] != style_id:
            self.spend(actor, None, row["price_gold"], "estate_style")
            e.rooms[room_id] = {**e.rooms[room_id], part: style_id}

    def check_layout(self, room, layout):
        """Rend l'aménagement normalisé, ou refuse en disant pourquoi."""
        need(type(layout) in (list, tuple) and len(layout) <= min(LAYOUT_MAX, room["furniture_max"]), "Trop de meubles pour cette pièce")
        half_w, half_d, door = room["width_m"] / 2, room["depth_m"] / 2, self.r["door"]
        doorway = corners(0, -half_d + door["clear_m"] / 2, door["width_m"], door["clear_m"], 0)
        built = [(name, corners(x, z, w, d, 0)) for name, x, z, w, d in room.get("fixed", ())]      # ce que les murs tiennent : cheminée, escalier
        out, solid, rugs = [], [], []
        for row in layout:
            need(type(row) in (list, tuple) and len(row) == 4 and type(row[0]) is str and
                 all(type(v) in (int, float) and abs(v) <= 1000 for v in row[1:]), "Aménagement illisible")
            item_id, x, z, yaw = row[0], *(round(float(v), 3) for v in row[1:3]), angle(float(row[3]))
            piece = self.w.rules.furniture.get(item_id)
            need(piece is not None, "Ce n’est pas un meuble")
            name, box = self.w.rules.items[item_id]["name"], corners(x, z, piece["w"], piece["d"], yaw)
            need(all(abs(px) <= half_w + 1e-6 and abs(pz) <= half_d + 1e-6 for px, pz in box), name + " dépasse du mur")
            hit = next((what for what, other in built if overlap(box, other)), None)                # même un tapis : on n'en pose pas dans le feu
            need(hit is None, f"{name} touche {hit}")
            layer = rugs if piece["rug"] else solid
            need(not any(overlap(box, other) for other in layer), name + " touche un autre meuble")
            need(piece["rug"] or not overlap(box, doorway), name + " bloque la porte")
            layer.append(box)
            out.append((item_id, x, z, yaw))
        need(way_in(half_w, half_d, door, [*solid, *(other for _, other in built)]), "On ne pourrait plus entrer dans la pièce")
        return tuple(out)

    def furnish(self, actor, eid, room_id, layout, seen=None):
        """Remplace tout l'aménagement d'une pièce.

        Les meubles ajoutés sortent du sac du propriétaire (ou du coffre de
        guilde) et ceux qui sont retirés y retournent. `seen` : l'aménagement
        d'où part le brouillon. S'il n'est plus en place, une autre personne
        vient de changer la pièce, et son travail ne doit pas disparaître.
        """
        e = self.mine(actor, eid, "decorate")
        need(room_id in e.rooms, "Cette pièce n’est pas construite")
        need(seen is None or [*map(tuple, seen)] == [*map(tuple, e.rooms[room_id]["layout"])], "La salle a changé")
        new = self.check_layout(self._room(e, room_id), layout)
        change = {}
        for rows, sign in ((new, 1), (e.rooms[room_id]["layout"], -1)):
            for item_id, *_ in rows:
                change[item_id] = change.get(item_id, 0) + sign
        for item_id, n in sorted(change.items()):
            if n:
                self.w.move(*((e.owner, None) if n > 0 else (None, e.owner)), item_id, abs(n), "furnish")
        self.keepsakes.refurnished(e, room_id, new)
        e.rooms[room_id] = {**e.rooms[room_id], "layout": new}
