"""Revente d'une apparence achetée, d'un joueur à un autre, contre de l'or du jeu.

Une pièce achetée est liée à son compte : elle n'entre dans aucun sac, ne tombe pas à la mort et ne se prend pas. La vendre ici est
la seule façon qu'elle change de mains, et personne d'autre que son propriétaire ne peut le faire. Le vendeur est payé en or de style,
qui ne paie que de l'apparence et du décor : vendre ce qu'on a acheté en euros ne donne ni équipement, ni avance.

Deux livres sont tenus à part : les pièces dans la boutique, l'or dans le jeu (`till.py`). Ce que la boutique décide est noté ici, dans
`outbox`, avec un bon dont le numéro ne sert qu'une fois ; le jeu l'exécute ensuite. Après une panne, on redemande : rien ne se fait deux fois.
"""
from bisect import insort
from collections import Counter
from dataclasses import dataclass

from .catalog import DAY, need
from .words import first_day, gold as written, iso, many, number, parts, spell, style as in_style

# En vente ; réservée, le jeu cherche l'or ; vendue, mais réversible ; conclue ; arrêtée sans être conclue.
OPEN, TAKEN, KEPT, SOLD, UNDONE = "open", "taken", "kept", "sold", "undone"
LIVE = (OPEN, TAKEN, KEPT)
CLOSED_TEXT = "La revente n’est pas ouverte"
SELLER = {OPEN: "En vente", TAKEN: "En cours d’achat", KEPT: "Vendue : %s arrivent le %s", SOLD: "Vendue : %s reçus"}
BUYER = {TAKEN: "En cours d’achat", KEPT: "À toi. La vente devient définitive le %s", SOLD: "Achat conclu"}
WHY = {
    "cancelled": "Retirée de la vente", "stolen": "Annulée : un des deux comptes a dit « Ce n’était pas moi »",
    "order": "Annulée : l’achat d’origine a été remboursé ou contesté", "frozen": "Retirée : un paiement du vendeur est contesté",
    "seized": "Reprise : l’achat d’origine de cette pièce a été annulé",
    "lost": "Annulée : une panne du jeu a effacé cet achat, et son prix n’y était plus",
}


def copy_of(order_id, piece):
    """Nom d'un exemplaire : la commande dont il sort, et la pièce."""
    return order_id + ":" + piece


def piece_of(copy):
    return copy.partition(":")[2]


@dataclass
class Deed:
    """Exemplaire venu d'un autre joueur."""
    owner: str
    at: int                                # depuis quand il est à ce compte
    hands: int                             # propriétaires depuis l'atelier, celui-ci compris


@dataclass
class Sale:
    number: int
    copy: str
    seller: str                            # compte
    payee: str                             # personnage qui recevra l'or
    gold: int                              # prix demandé
    fee: int                               # part détruite, telle que le vendeur l'a vue
    at: int
    phase: str = OPEN
    slip: str | None = None                # numéro du dernier bon d'achat, tiré au hasard : il ne peut pas resservir
    buyer: str | None = None
    payer: str | None = None               # personnage qui paie
    style: int | None = None               # part qu'il a payée en or de style, une fois l'or pris
    since: int | None = None               # heure de l'achat
    until: int | None = None               # jusqu'à quand il peut être annulé
    ended: int | None = None
    why: str | None = None

    @property
    def id(self):
        return "v%d" % self.number

    @property
    def piece(self):
        return piece_of(self.copy)

    @property
    def net(self):
        return self.gold - self.fee

    @property
    def ref(self):
        """Le bon de cet achat, tel que le jeu le connaît. Les numéros de vente repartent si la boutique revient à une copie plus ancienne ; le hasard, non."""
        return "%s.%s" % (self.id, self.slip)


class Resale:
    def __init__(self, store, till=None):
        self.s, self.till = store, till
        self.sales, self.serial = {}, 0    # vente -> Sale
        self.deeds = {}                    # exemplaire -> Deed, seulement s'il a déjà changé de mains
        self.past = {}                     # pièce -> dernières ventes conclues (heure de l'achat, or)
        self.outbox = {}                   # bon -> geste demandé au jeu, pas encore confirmé
        self.stuck = {}                    # bon -> erreur du dernier essai : à montrer à une personne si elle dure
        # Index : ils se recalculent tous.
        self.of, self.held = {}, {}        # compte -> ses ventes et ses achats ; compte -> exemplaires venus d'autres joueurs
        self.board = {}                    # pièce -> ventes ouvertes (or, numéro), la moins chère puis la plus ancienne d'abord
        self.away, self.kept = {}, {}      # exemplaire -> vente en cours ; ventes encore réversibles

    @property
    def r(self):
        return self.s.rules["resale"]

    @property
    def open(self):
        return self.s.open and self.till is not None

    # -- ce que le reste de la boutique demande -------------------------------------------------
    def bought(self, account, *phases):
        """Pièces achetées à un joueur et pas encore définitives."""
        return [x.piece for x in self._mine(account) if x.buyer == account and x.phase in phases]

    def moved(self, o):
        """Pièces de cette commande déjà en vente, ou parties chez quelqu'un d'autre."""
        return [p for p in o.pieces if copy_of(o.id, p) in self.away or copy_of(o.id, p) in self.deeds]

    def recall(self, o):
        """La commande se ferme : ses exemplaires en vente, ou vendus et encore réversibles, reviennent et partent avec elle.

        Un exemplaire dont la vente est conclue reste à son acheteur, qui l'a payé de bonne foi. Rend l'or que l'acheteur d'origine en a tiré."""
        gone, gains = [], {}
        for copy in (copy_of(o.id, p) for p in o.pieces):
            if copy in self.deeds:
                gone.append(copy)
            elif copy in self.away:
                self._undo(self.sales[self.away[copy]], "order")
        if gone:                                           # relu dans le journal : la vente elle-même a pu être oubliée depuis
            for _, kind, *row in self.s.log:
                if kind == "resale_sold" and row[1] in gone:
                    gains.setdefault(row[1], row[3])
        return sum(gains.values())

    def freeze(self, account):
        """Un paiement est contesté : ce compte ne vend plus rien, et l'or de ses ventes récentes attend la décision d'une personne."""
        for x in self._mine(account):
            if x.phase == OPEN and x.seller == account:
                self._undo(x, "frozen")

    # -- prix ---------------------------------------------------------------------------------
    def usual(self, piece):
        """Prix habituel : celui du milieu des dernières ventes conclues. Rien tant qu'elles sont trop peu nombreuses.

        Un compte ne peut vendre une même pièce qu'une fois dans cette période : chaque vente est donc celle d'un vendeur différent."""
        rows = sorted(amount for at, amount in self.past.get(piece, ()) if at > self.s.now - self.r["window_days"] * DAY)
        return rows[(len(rows) - 1) // 2] if len(rows) >= self.r["usual_sales_min"] else None

    def bounds(self, piece):
        """Prix le plus bas et le plus haut que l'on peut demander aujourd'hui. Au moins 2 or : il en reste une fois les frais pris."""
        usual, spread = self.usual(piece), self.r["spread"]
        return (max(2, usual // spread), usual * spread) if usual else tuple(self.r["first_prices_gold"][self.s.catalog.products[piece]["kind"]])

    def fee(self, amount):
        return (amount * self.r["fee_percent"] + 99) // 100

    def _recent(self, account, role):
        """Ventes, ou achats, de ce compte pendant la période. Ce qui a été annulé ne compte pas."""
        since = self.s.now - self.r["window_days"] * DAY
        return [x for x in self._mine(account) if getattr(x, role) == account and (x.phase in LIVE or x.phase == SOLD and x.since > since)]

    def _gains(self, account):
        """Or que ce compte tire, ou tirera, de ses ventes de la période."""
        return sum(x.net for x in self._recent(account, "seller"))

    # -- ce qui empêche ------------------------------------------------------------------------
    def _bar(self, account):
        """Ce qui empêche ce compte d'acheter comme de vendre."""
        a = self.s._account(account)
        if not self.open:
            return CLOSED_TEXT
        if a.frozen:
            return "Un paiement de ce compte est contesté : la revente attend une décision"
        if self.s.now < a.resale_from:
            return "Tu as annulé des ventes : la revente se rouvre le %s" % first_day(a.resale_from)
        return None

    def _seller_bar(self, account):
        if (bar := self._bar(account)):
            return bar
        if self.s._account(account).adult is not True:
            return "Vendre est réservé aux adultes"
        return "Tu as déjà %s sur %d jours" % (many(self.r["sales_max"], "vente"), self.r["window_days"]) if len(self._recent(account, "seller")) >= self.r["sales_max"] else None

    def _buyer_bar(self, account):
        return self._bar(account) or ("Tu as déjà %s sur %d jours" % (many(self.r["purchases_max"], "achat"), self.r["window_days"]) if len(self._recent(account, "buyer")) >= self.r["purchases_max"] else None)

    def _copy_bar(self, copy, at):
        """Ce qui empêche de vendre cet exemplaire-là."""
        order = self.s.orders[copy.partition(":")[0]]
        if copy in self.away:
            return "Cette pièce est déjà en vente"
        if copy not in self.deeds and order.review:
            return "Une personne vérifie le paiement de cette pièce"
        ready = at + self.r["hold_days"] * DAY
        return "Cette pièce se revend à partir du %s" % first_day(ready) if self.s.now < ready else None

    # -- vendre -------------------------------------------------------------------------------
    def sell(self, account, piece, amount, net):
        """Met une pièce en vente. `net` est ce que l'écran a promis au vendeur : si les frais ont changé, rien ne se passe."""
        self._need(self._seller_bar(account))
        found = [(c, at) for c, at in self.s.copies(account).items() if piece_of(c) == piece]
        need(found, "Cette pièce n’est pas à toi")
        (copy, at), (low, high) = found[0], self.bounds(piece)
        self._need(self._copy_bar(copy, at))
        need(low <= amount <= high, "Pour cette pièce, le prix va de %s à %s" % (written(low), written(high)))
        need(net == amount - self.fee(amount), "Les frais ont changé")
        need(not self._gains(account) or self._gains(account) + net <= self.r["gold_max"], "Avec tes autres ventes, cela ferait plus de %s sur %d jours" % (in_style(self.r["gold_max"]), self.r["window_days"]))
        who = self.s.wardrobe.calm(account)
        self._need(self.till.bar(who))
        self.s.change(self, serial=self.serial + 1)
        x = Sale(self.serial, copy, account, who, amount, amount - net, self.s.now)
        self.s.assign(self.sales, x.id, x)
        self._add(self.of, account, x.id)
        self.s.assign(self.away, copy, x.id)
        self._show(x)
        self.s.write("resale_list", x.id, copy, account, who, amount, x.fee)
        return self._row(x, account)

    def cancel(self, account, sale_id):
        """Reprend une pièce que personne n'a encore achetée."""
        x = self.sales.get(sale_id)
        need(x is not None and x.seller == account, "Vente inconnue")               # même réponse si elle est à quelqu'un d'autre
        need(x.phase == OPEN, "Cette vente est déjà conclue ou arrêtée")
        self._undo(x, "cancelled")
        return self._row(x, account)

    # -- acheter ------------------------------------------------------------------------------
    def _offers(self, account, piece):
        """Offres faites à ce compte, la meilleure d'abord : la moins chère, puis la plus ancienne.

        Celles d'un compte qui n'a plus le droit de vendre, ou d'une pièce dont le paiement est vérifié, attendent sans être montrées."""
        rows = (self.sales["v%d" % number] for _, number in self.board.get(piece, ()))
        return [x for x in rows if x.seller != account and self.s._account(x.seller).adult is True and not self._doubt(x)]

    def reserve(self, account, piece, amount):
        """Achète l'offre la moins chère, au prix lu à l'écran. La pièce est réservée ici ; l'or est pris juste après, par `flush`.

        Personne ne choisit son vendeur, donc personne ne choisit à qui donner son or."""
        self._need(self._buyer_bar(account))
        need(piece not in self.s._taken(account), "Tu as déjà cette pièce, ou ta commande est en cours")
        x = next(iter(self._offers(account, piece)), None)
        need(x is not None, "Personne ne vend cette pièce")
        need(x.gold == amount, "Le prix a changé")
        who = self.s.wardrobe.calm(account)
        self._need(self.till.bar(who, amount))
        self._hide(x)
        self.s.change(x, phase=TAKEN, slip=str(self.s._bits(64)), buyer=account, payer=who, since=self.s.now, until=self.s.now + self.r["protect_days"] * DAY)
        self._add(self.of, account, x.id)
        self._ask(x.ref, "take", who, x.payee, amount, x.copy)
        self.s.write("resale_take", x.id, x.ref, account, who)
        return x.id

    def outcome(self, account, sale_id):
        """Réponse à un achat, une fois l'or cherché. La même demande renvoyée plus tard rend l'état du moment."""
        x = self.sales.get(sale_id)
        need(x is not None and x.buyer == account, "L’achat n’a pas abouti : rien n’a été payé")
        return self._row(x, account)

    # -- se protéger -------------------------------------------------------------------------
    def recover(self, account):
        """« Ce n'était pas moi » : annule tout ce qui est encore réversible, comme vendeur et comme acheteur, puis ferme la revente du compte.

        La fermeture double à chaque fois : c'est un secours, pas une façon d'emprunter une pièce."""
        rows, a = [x for x in self._mine(account) if x.phase in LIVE], self.s._account(account)
        need(rows, "Aucune vente ni aucun achat récent à annuler")
        for x in rows:
            self._undo(x, "stolen")
        self.s.change(a, resale_from=self.s.now + self.r["block_days"] * DAY * 2 ** min(a.recovered, 4), recovered=a.recovered + 1)
        self.s.write("resale_recover", account, len(rows), a.resale_from)
        return {"undone": [self._row(x, account) for x in rows], "text": self._bar(account)}

    # -- étapes ---------------------------------------------------------------------------------
    @staticmethod
    def _need(bar):
        need(not bar, bar)

    def _mine(self, account):
        return [self.sales[i] for i in self.of.get(account, ())]

    def _add(self, table, key, value):
        self.s.assign(table, key, (*table.get(key, ()), value))

    def _drop(self, table, key, value):
        self.s.assign(table, key, tuple(v for v in table[key] if v != value) or None)

    def _show(self, x):
        rows = list(self.board.get(x.piece, ()))
        insort(rows, (x.gold, x.number))
        self.s.assign(self.board, x.piece, tuple(rows))

    def _hide(self, x):
        self._drop(self.board, x.piece, (x.gold, x.number))

    def _ask(self, ref, step, *facts):
        """Note un geste à demander au jeu, dans la même transaction que la décision. `flush` le transmet."""
        self.s.assign(self.outbox, ref, (step, *facts))

    def _end(self, x, phase, why=None):
        if x.phase == OPEN:
            self._hide(x)
        self.s.assign(self.kept, x.id, None)
        self.s.assign(self.away, x.copy, None)
        self.s.change(x, phase=phase, ended=self.s.now, why=why)

    def _undo(self, x, why):
        """Arrête une vente. L'exemplaire n'avait pas quitté son propriétaire ; l'or de l'acheteur, s'il a été pris, lui revient."""
        if x.phase == KEPT:
            self._ask(x.ref, "back")
        self._end(x, UNDONE, why)
        self.s.write("resale_undo", x.id, why)

    def _settle(self, x):
        """Les sept jours sont passés : l'exemplaire change de propriétaire, et l'or part vers le vendeur, devenu or de style."""
        old = self.deeds.get(x.copy)
        if old:
            self._drop(self.held, old.owner, x.copy)
        self.s.assign(self.deeds, x.copy, Deed(x.buyer, x.since, (old.hands if old else 1) + 1))
        self._add(self.held, x.buyer, x.copy)
        self.s.assign(self.past, x.piece, (*self.past.get(x.piece, ()), (x.since, x.gold))[-self.r["usual_sales_max"]:])
        self._end(x, SOLD)
        self._ask(x.ref, "pay", x.net)
        self.s.write("resale_sold", x.id, x.copy, x.buyer, x.net, x.fee)

    def _doubt(self, x):
        """Vrai tant qu'une personne doit décider : l'or attend, et l'acheteur garde la pièce."""
        order = self.s.orders[x.copy.partition(":")[0]]
        return bool(self.s._account(x.seller).frozen or x.copy not in self.deeds and order.review)

    def tick(self):
        """À chaque battement, après l'horloge : conclut les ventes dont le délai est passé, puis transmet au jeu ce qui attend."""
        due = [x for x in map(self.sales.get, self.kept) if self.s.now >= x.until and not self._doubt(x)]
        for x in due:
            self.s.apply(self._settle, x)
        self.flush()

    def flush(self):
        """Transmet au jeu ce qui a été décidé ici. Une panne au milieu ne perd rien : la demande reste notée, et le jeu ne la fait qu'une fois."""
        for ref in list(self.outbox):
            try:
                while ref in self.outbox:                  # une réponse peut demander un second geste
                    step, *facts = self.outbox[ref]
                    self.s.apply(self._heard, ref, step, getattr(self.till, step)(ref, *facts))
            except Exception as error:                     # une demande en panne n'arrête pas les autres ; elle sera refaite au prochain battement
                self.stuck[ref] = "%s : %r" % (step, error)
        self.stuck = {ref: why for ref, why in self.stuck.items() if ref in self.outbox}

    def replay(self):
        """À chaque démarrage du serveur du jeu, avant d'y laisser entrer quelqu'un : après une panne, il a pu revenir seul à une copie plus ancienne.

        Chaque geste qu'il a oublié lui est redemandé, du plus ancien au plus récent, car l'or d'une vente a pu payer la suivante. Ce qu'il sait déjà ne bouge pas."""
        def ask():
            late = []
            for x in self.sales.values():
                slip = self.till.slips.get(x.ref)
                if slip is None and x.phase in (KEPT, SOLD):
                    late.append((x.since, x.number, x.ref, "take", x.payer, x.payee, x.gold, x.copy))
                elif slip is None and self.outbox.get(x.ref) == ("back",):                    # dans cette copie, cet or n'a jamais quitté l'acheteur
                    self.s.assign(self.outbox, x.ref, None)
                elif slip and slip.state == "taken" and x.phase in (SOLD, UNDONE):
                    late.append((x.ended, x.number, x.ref, *(("pay", x.net) if x.phase == SOLD else ("back",))))
            for _, _, ref, *step in sorted(late):
                self.s.assign(self.outbox, ref, None)      # un geste qui attendait déjà reprend sa place dans l'ordre
                self._ask(ref, *step)
        self.s.apply(ask)
        self.flush()

    def _heard(self, ref, step, answer):
        """Réponse du jeu. À « take », c'est la part payée en or de style, ou rien s'il a refusé ; aux deux autres gestes, oui ou non."""
        done = answer is not None if step == "take" else answer
        if not done and step != "take":
            raise RuntimeError("le jeu a refusé un geste déjà décidé")
        self.s.assign(self.outbox, ref, None)
        self.s.write("resale_gold", ref, step, answer)
        if step != "take":
            return
        x = self.sales[ref.partition(".")[0]]
        if x.phase in (TAKEN, KEPT) and done:              # une vente déjà réservée n'arrive ici que par `replay`
            self.s.change(x, phase=KEPT, style=answer)
            self.s.assign(self.kept, x.id, True)
        elif x.phase == TAKEN:                             # l'or n'y était plus : la pièce revient en vente, à sa place
            self._drop(self.of, x.buyer, x.id)
            self.s.change(x, phase=OPEN, buyer=None, payer=None, since=None, until=None)
            self._show(x)
        elif x.phase == KEPT:                              # le jeu a oublié cet achat et ne peut plus le refaire : chacun garde ce qu'il avait avant
            self._end(x, UNDONE, "lost")
            self.s.write("resale_undo", x.id, "lost")
        elif x.phase == SOLD and not done:                 # l'exemplaire a déjà changé de propriétaire pour de bon : une personne décide
            raise RuntimeError("le jeu n’a plus l’or de cette vente conclue")
        elif done:                                         # conclue : l'or repris part chez le vendeur. Arrêtée pendant qu'on cherchait l'or : il revient
            self.s.change(x, style=answer)
            self._ask(ref, *(("pay", x.net) if x.phase == SOLD else ("back",)))

    # -- montrer au joueur -------------------------------------------------------------------------
    def _row(self, x, account):
        """Une vente vue par son vendeur ou par son acheteur. Aucun des deux n'apprend qui est l'autre."""
        sold, day = account == x.seller, first_day(x.until) if x.until else None
        text = WHY[x.why] if x.phase == UNDONE or x.why and not sold else (SELLER if sold else BUYER)[x.phase]
        facts = ((in_style(x.net), day) if sold else day) if x.phase == KEPT else in_style(x.net) if sold and x.phase == SOLD else ()
        return {"sale": x.id, "id": x.piece, "name": self.s.catalog.products[x.piece]["name"], "role": "seller" if sold else "buyer", "gold": x.gold, "price": written(x.gold),
                "net": x.net if sold else None, "gain": in_style(x.net) if sold else None, "paid": None if sold or x.style is None else parts(x.style, x.gold - x.style), "state": x.phase, "status": text % facts if facts else text, "at": iso(x.at if sold else x.since), "until": iso(x.until) if x.phase == KEPT else None}

    def _origin(self, copy):
        """Histoire d'un exemplaire, sans nom de personne : d'où il vient, depuis quand, et combien de mains."""
        deed, order = self.deeds.get(copy), self.s.orders[copy.partition(":")[0]]
        return {"made": spell(order.given_at), "hands": deed.hands if deed else 1}

    def browse(self, account):
        """Le marché : une ligne par pièce, avec l'offre que ce compte aurait."""
        if not self.open:
            return {"open": False, "text": CLOSED_TEXT}
        who, shop, taken, till = self.s.wardrobe.playing.get(account), self.s.catalog, self.s._taken(account), self.till
        rows = [(piece, offers) for piece in sorted(self.board) if (offers := self._offers(account, piece))]
        purse = till.split(who, till.purse(who)) if who else None
        return {
            "open": True, "text": self.r["text"], "purse": sum(purse) if purse else None, "style": purse[0] if purse else None,
            "purse_text": parts(*purse) or "Rien au Comptoir" if purse else "Entre en jeu pour voir ton or",
            "bar": self._buyer_bar(account), "left": max(0, self.r["purchases_max"] - len(self._recent(account, "buyer"))),
            "offers": [{"id": p, "kind": shop.products[p]["kind"], "class": shop.products[p].get("class"), "name": shop.products[p]["name"], "look": shop.products[p]["look"], "detail": shop.products[p]["detail"],
                        "gold": x.gold, "price": written(x.gold), "count": len(offers), "usual": written(self.usual(p)) if self.usual(p) else None, "owned": p in taken,
                        "pays": parts(*till.split(who, x.gold)) if who else None, "bar": till.bar(who, x.gold) if who else None, **self._origin(x.copy)}
                       for p, offers in rows for x in offers[:1]],
        }

    def mine(self, account):
        """« Mes ventes » : ce qui peut se vendre et à quel prix, ce qui est en cours, et le geste de secours."""
        shop, bar, who = self.s.catalog, self._seller_bar(account), self.s.wardrobe.playing.get(account)
        mine = self.till.style(who) if self.till and who else None            # hors du jeu, la boutique ne connaît pas l'or : elle ne dit pas zéro

        def row(copy, at):
            piece = piece_of(copy)
            low, high = self.bounds(piece)
            return {"id": piece, "name": shop.products[piece]["name"], "bar": bar or self._copy_bar(copy, at), "low": low, "high": high, "range": "De %s à %s" % (written(low), written(high)),
                    "usual": written(self.usual(piece)) if self.usual(piece) else None, **self._origin(copy)}
        sales = [self._row(x, account) for x in reversed(self._mine(account))]
        limits = "Sur %d jours : %s sur %d, et %s sur %s. Une pièce plus chère se vend seule." % (
            self.r["window_days"], many(len(self._recent(account, "seller")), "vente"), self.r["sales_max"], in_style(self._gains(account)), number(self.r["gold_max"]))
        return {"open": self.open, "text": self.r["text"], "bar": bar, "limits": limits, "style": mine, "style_text": "Entre en jeu pour voir ton or de style" if mine is None else in_style(mine), "fee_percent": self.r["fee_percent"], "protect_days": self.r["protect_days"],
                "pieces": [row(c, at) for c, at in sorted(self.s.copies(account).items(), key=lambda pair: piece_of(pair[0]))], "sales": sales, "recover": any(s["state"] in LIVE for s in sales)}

    # -- pour l'équipe --------------------------------------------------------------------------------
    def history(self, copy):
        """Chaque propriétaire d'un exemplaire et l'heure où il l'est devenu, relus dans le journal. Personne, à la fin, si l'équipe l'a repris."""
        order, rows = self.s.orders[copy.partition(":")[0]], (row for row in self.s.log if row[1] in ("resale_sold", "resale_seize") and copy in row[2:4])
        return [(order.given_at, order.account)] + [(row[0], row[4] if row[1] == "resale_sold" else None) for row in rows]

    def seize(self, copy):
        """Reprend un exemplaire déjà revendu dont l'achat d'origine a été annulé : le vendeur et l'acheteur étaient la même personne, avec une carte volée.

        C'est une décision, jamais une règle : un acheteur de bonne foi garde sa pièce. Aucun or ne bouge."""
        deed = self.deeds.get(copy)
        need(deed is not None and self.s.orders[copy.partition(":")[0]].closed_at is not None, "Cet exemplaire ne se reprend pas")
        if copy in self.away:
            self._undo(self.sales[self.away[copy]], "order")
        self._drop(self.held, deed.owner, copy)
        self.s.assign(self.deeds, copy, None)
        for x in self._mine(deed.owner):
            if x.copy == copy and x.buyer == deed.owner and x.phase == SOLD:
                self.s.change(x, why="seized")
        self.s.write("resale_seize", copy, deed.owner)

    def strays(self):
        """Bons que le jeu a servis pour un achat que cette boutique ne connaît pas : elle a été remise, seule, à une copie plus ancienne que lui."""
        known = {row[2 if row[1] == "resale_stray" else 3] for row in self.s.log if row[1] in ("resale_take", "resale_stray")}
        return {ref: slip for ref, slip in (self.till.slips if self.till else {}).items() if slip.state in ("taken", "paid") and ref not in known}

    def gifts(self):
        """Ventes de la période dont l'acheteur et le vendeur se paient aussi autrement : à montrer à une personne, voir `till.py`."""
        return self.till.gifts(self.r["window_days"]) if self.till else {}

    def settle_stray(self, ref):
        """Une personne a lu ce bon. L'or qui attendait encore revient à l'acheteur ; celui qui est déjà parti chez le vendeur ne bouge pas."""
        if self.strays()[ref].state == "taken":
            self._ask(ref, "back")
        self.s.write("resale_stray", ref)

    def give_up(self, ref):
        """Une personne renonce à un geste que le jeu ne peut plus faire, parce qu'il n'a pas cet or. S'il en gardait, il faudrait le verser ou le rendre."""
        slip = self.till.slips.get(ref)
        need(ref in self.stuck and (slip is None or slip.state == "refused"), "Rien à solder")
        self.s.assign(self.outbox, ref, None)
        self.s.write("resale_lost", ref)

    # -- entretien et preuve --------------------------------------------------------------------------
    def forget(self, limit):
        """Oublie les ventes finies avant cette heure. L'exemplaire et son propriétaire, eux, restent."""
        limit = min(limit, self.s.now - self.r["window_days"] * DAY)
        self.sales = {i: x for i, x in self.sales.items() if x.ended is None or x.ended >= limit or x.ref in self.outbox}
        self.of = {a: rows for a, old in self.of.items() if (rows := tuple(i for i in old if i in self.sales))}
        self.past = {p: rows for p, old in self.past.items() if (rows := tuple(row for row in old if row[0] >= limit))}

    def _index(self):
        """Tous les index, refaits à partir des ventes et des propriétaires."""
        of, held, board, away, kept = {}, {}, {}, {}, {}
        for copy, deed in self.deeds.items():
            held.setdefault(deed.owner, set()).add(copy)
        for x in self.sales.values():
            for account in filter(None, {x.seller, x.buyer}):
                of.setdefault(account, set()).add(x.id)
            if x.phase == OPEN:
                board.setdefault(x.piece, []).append((x.gold, x.number))
            if x.phase in LIVE:
                away.setdefault(x.copy, []).append(x.id)
            if x.phase == KEPT:
                kept[x.id] = True
        return of, held, {p: tuple(sorted(rows)) for p, rows in board.items()}, away, kept

    def audit(self):
        """Invariants de la revente : un exemplaire a un seul propriétaire et une seule vente, et l'or qui attend est celui des ventes réversibles."""
        made, owner, hands, lost = set(), {}, Counter(), set()
        for _, kind, subject, *facts in self.s.log:
            if kind == "give":
                made |= {copy_of(subject, p) for p in facts[0]}
            elif kind == "resale_sold":
                owner[facts[0]] = facts[1]
                hands[facts[0]] += 1
            elif kind == "resale_seize":
                del owner[subject]
            elif kind == "resale_lost":
                lost.add(subject)
        now = {a: set(rows) for a, rows in self.of.items()}, {a: set(rows) for a, rows in self.held.items()}, self.board, {c: [i] for c, i in self.away.items()}, self.kept
        live = [x for x in self.sales.values() if x.phase in LIVE]
        people = {*self.s.by_account, *self.held, *self.of}
        waiting = {x.ref: x.gold for x in live if x.phase == KEPT}
        escrow = {} if self.till is None else {ref: amount for ref, amount in self.till.escrow().items() if ref not in self.outbox}        # un geste demandé peut être fait ou non : il est à part
        facts = {
            "propriétaires différents du journal": {c: (d.owner, d.hands) for c, d in self.deeds.items()} == {c: (a, hands[c] + 1) for c, a in owner.items()},
            "exemplaire jamais sorti de la boutique": set(self.deeds) <= made,
            "index faux": now == self._index(),
            "pièce vendue par un autre que son propriétaire": all(x.copy in self.s.copies(x.seller) for x in live),
            "même pièce deux fois sur un compte": all(max(Counter(self.s.pieces(a)).values(), default=1) == 1 for a in people),
            "vente sans prix, sans frais ou sans acheteur": all(0 < x.fee < x.gold and (x.phase == OPEN) == (x.buyer is None) for x in live),
            "or en attente différent des ventes": escrow == waiting,
            "vente conclue que le jeu n'a pas payée": self.till is None or all(x.ref in self.till.slips and self.till.slips[x.ref].state == "paid" for x in self.sales.values() if x.phase == SOLD and x.ref not in self.outbox and x.ref not in lost),
            "achat payé dans le jeu et inconnu ici": not self.strays(),
        }
        return ["revente : " + text for text, fine in facts.items() if not fine] + ([] if self.till is None else self.till.audit())
