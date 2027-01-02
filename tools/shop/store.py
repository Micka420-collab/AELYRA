"""Boutique : devis, commandes, paiements confirmés, rétractations et remboursements.

Le client n'envoie que des identifiants : chaque prix est calculé ici. Une
apparence se déduit des commandes payées, si bien qu'aucune ne peut exister sans
la sienne ; seule une revente à un autre joueur la fait changer de compte, voir
`resale.py`. Se rétracter, lire un reçu et porter ce qu'on a restent possibles
quand la boutique est fermée.
"""
from copy import deepcopy
from dataclasses import dataclass
from operator import attrgetter
from secrets import randbits

from .catalog import DAY, need, shape, total
from .ledger import ACCOUNT, Ledger, moment
from .payment import AMOUNT_MAX, FACT, RANK, REVERSED, coherent, gaps, money
from .resale import KEPT, Resale, TAKEN, copy_of, piece_of
from .wardrobe import Wardrobe
from .words import euros, iso, last_day, price, style

# Attend l'argent ; donne ses pièces ; attend une personne ; ne donnera plus rien.
WAITING, LIVE, HELD, CLOSED = "waiting", "live", "held", "closed"
STATUS = {
    WAITING: "En attente du paiement", LIVE: "Payée", HELD: "Une personne vérifie ce paiement",
    "expired": "Pas payée à temps", "failed": "Paiement refusé", "withdrawn": "Tu y as renoncé",
    "refunded": "Remboursée", "disputed": "Paiement contesté auprès de la banque", "cancelled": "Annulée par la boutique",
}
PARENT = "La boutique demande l’accord d’un parent"

# La seule liste de demandes qu'un client peut faire : méthode, une lettre par argument, écrit ou lit seulement, et parfois la méthode qui répond une fois tout écrit.
# s texte, i entier, b booléen, l liste de textes. Les lettres après « / » sont facultatives.
COMMANDS = {
    "shop.browse": ("browse", "", False), "shop.owned": ("owned", "", False), "shop.receipt": ("receipt", "s", False),
    "shop.cap": ("set_cap", "i", True), "shop.quote": ("quote", "s", True), "shop.order": ("order", "sss/l", True),
    "shop.withdraw": ("withdraw", "s", True), "shop.confirm": ("confirm", "s", True),
    "shop.wear": ("wardrobe.wear", "s", True), "shop.remove": ("wardrobe.remove", "s", True), "shop.base_looks": ("wardrobe.base_looks", "b", True),
    "resale.browse": ("resale.browse", "", False), "resale.mine": ("resale.mine", "", False), "resale.sell": ("resale.sell", "sii", True), "resale.cancel": ("resale.cancel", "s", True),
    "resale.buy": ("resale.reserve", "si", True, "resale.outcome"), "resale.recover": ("resale.recover", "", True),
}
CHECKS = {
    "s": lambda v: type(v) is str and 0 < len(v) <= 120, "i": lambda v: type(v) is int, "b": lambda v: type(v) is bool,
    "l": lambda v: type(v) in (list, tuple) and len(v) <= 4 and all(map(CHECKS["s"], v)),
}
DECISIONS = {"accept": "_accept", "cancel": "_cancel", "write_off": "_write_off", "thaw": "_thaw", "seize": "resale.seize"}         # réservées à une personne, jamais à un client


def one_line(value):
    return type(value) is str and 3 <= len(value) <= 200 and value.isprintable()


@dataclass
class Account:
    adult: bool | None = None              # None : âge inconnu, traité comme celui d'un mineur
    parent: bool = False
    parent_cap: int | None = None
    cap: int | None = None                 # None : jamais choisi, donc aucun achat
    later: tuple | None = None             # hausse demandée : (plafond, heure où elle prendra effet)
    frozen: str | None = None              # commande contestée qui a suspendu les achats
    returned: tuple = ()                   # pièces déjà rendues par une rétractation
    resale_from: int = 0                   # la revente est fermée jusque-là, après « Ce n'était pas moi »
    recovered: int = 0                     # combien de fois ce geste a servi


@dataclass
class Quote:
    id: str
    offer: tuple
    expires: int


@dataclass
class Order:
    id: str
    account: str
    item: str
    name: str
    lines: tuple                           # (pièce, nom, prix seule), tels que vendus
    percent: int
    cents: int
    currency: str
    created: int
    expires: int
    label: str                             # texte du bouton sur lequel le joueur a appuyé
    terms: str                             # version des conditions qu'il a acceptées
    allowed_by: str                        # « adult » ou « parent » : qui pouvait décider de cet achat
    waiver: tuple                          # les deux phrases par lesquelles il a renoncé à la rétractation, ou rien
    limit: int                             # plafond et dépenses du mois à cet instant
    before: int
    state: str = "Init"                    # dernier état annoncé par le prestataire
    said: tuple = (0, 0)                   # rang et montant rendu annoncés : ils ne font que monter
    phase: str = WAITING
    received: int = 0
    refunded: int = 0
    paid_at: int | None = None
    given_at: int | None = None            # le délai pour changer d'avis part d'ici
    heard_at: int = 0                      # dernière nouvelle du prestataire
    asked_at: int | None = None            # premier geste de rétractation
    closed_at: int | None = None
    why: str | None = None                 # ce qui a clos la commande
    owed: int = 0                          # somme due au joueur quand elle s'est close
    review: str | None = None              # ce qu'une personne doit vérifier
    accepted: bool = False                 # montant reconnu par une personne

    @property
    def pieces(self):
        return tuple(piece for piece, _, _ in self.lines)

    @property
    def names(self):
        return [name for _, name, _ in self.lines]

    @property
    def month(self):
        return iso(self.created)[:7]

    @property
    def due(self):
        """Argent à rendre : une commande close ne garde rien."""
        return self.received - self.refunded if self.phase == CLOSED else 0


class Store(Ledger):
    def __init__(self, catalog, now=0, gate=None, seller=None, bits=randbits, till=None):
        """`gate` porte les clés du prestataire et `seller` l'identité du vendeur : ni l'un ni l'autre n'est dans le dépôt.

        `till` est la caisse tenue par le jeu. Sans elle, rien ne se revend."""
        super().__init__(now)
        need(not catalog.faults, "Catalogue refusé : " + "; ".join(catalog.faults[:3]))
        if seller is not None:
            shape(seller, {"name": one_line, "address": one_line, "contact": one_line, "mediator": one_line}, "vendeur")
        self.catalog, self.gate, self.seller, self._bits = catalog, gate, seller, bits
        self.accounts, self.quotes, self.orders = {}, {}, {}
        self.by_account = {}               # compte -> numéros de ses commandes : un simple index, qui se recalcule
        self.events = {}                   # notification -> (contenu, heure)
        self.strays = {}                   # paiements annoncés pour une commande inconnue
        self.promised = {}                 # pièce de passage -> ses dates, dès qu'elle a été en vente
        self.wardrobe, self.resale = Wardrobe(catalog, self.looks), Resale(self, till)
        self.apply(self.write, "catalog", catalog.mark)

    @property
    def rules(self):
        return self.catalog.rules

    @property
    def open(self):
        return self.catalog.open and self.gate is not None and self.seller is not None

    def do(self, key, account, command, *args):
        """Porte d'entrée des clients : demande connue, bien formée, puis exécutée une seule fois."""
        need(type(command) is str and command in COMMANDS, "Demande inconnue")
        name, form, writes, *answer = COMMANDS[command]
        least, letters = len(form.partition("/")[0]), form.replace("/", "")
        need(least <= len(args) <= len(letters) and all(CHECKS[c](v) for c, v in zip(letters, args)), "Demande mal formée")
        action = attrgetter(name)(self)
        if writes:
            result = self.run(key, account, action, *args)
            self.resale.flush()                                                    # l'or décidé ici part tout de suite ; une panne ne perd rien
            return attrgetter(answer[0])(self)(account, result) if answer else result
        need(type(account) is str and ACCOUNT.fullmatch(account), "Compte invalide")
        return deepcopy(action(account, *args))

    # -- faits du serveur ----------------------------------------------------------
    def clock(self, now):
        """Avance l'heure. Une commande qui n'est pas payée à temps se ferme ici, et une revente devient définitive."""
        need(moment(now) and self.now <= now, "Heure invalide")

        def move():
            self.change(self, now=now)
            for o in self.orders.values():
                if o.phase == WAITING and now >= o.expires:
                    self._close(o, "expired")
        self.apply(move)
        self.resale.tick()

    def facts(self, account, adult=None, parent=False, parent_cap=None):
        """Ce que sait le service des comptes. Ce qu'il ignore n'est jamais supposé : un âge inconnu est celui d'un mineur."""
        need(type(account) is str and ACCOUNT.fullmatch(account), "Compte invalide")
        need(type(adult) in (bool, type(None)) and type(parent) is bool, "Fait invalide")
        need(parent_cap is None or type(parent_cap) is int and 0 <= parent_cap <= AMOUNT_MAX, "Fait invalide")
        self.apply(lambda: self.change(self._account(account), adult=adult, parent=parent, parent_cap=parent_cap))        # rien au journal : l'âge n'a pas à y rester

    def renew(self, catalog):
        """Nouvelle version de la gamme. Une pièce vendue ne disparaît pas : elle peut seulement être retirée de la vente.

        Une pièce de passage déjà mise en vente garde ses dates pour toujours : ni plus tôt, ni plus tard, ni une seconde fois,
        même si la boutique a fermé entre-temps."""
        need(not catalog.faults, "Catalogue refusé : " + "; ".join(catalog.faults[:3]))
        old, promised = self.catalog.products, dict(self.promised)
        for piece in old:
            dates = self.catalog.dates(piece)
            if self.catalog.open and dates and self.now >= dates[0]:
                promised[piece] = old[piece]["passing"]
        for piece, dates in promised.items():
            need(catalog.products.get(piece, {}).get("passing") == dates, piece + " : ses dates ont été annoncées, elles ne changent plus")
        for piece in sorted({p for o in self.orders.values() if o.phase != CLOSED for p in o.pieces} | {piece_of(c) for c in self.resale.deeds} | {x.piece for x in self.resale.sales.values()}):
            new = catalog.products.get(piece, {})
            need(all(new.get(k) == old[piece].get(k) for k in ("kind", "class", "moment")), piece + " : déjà vendue, elle ne peut ni disparaître ni changer de sorte")
        self.apply(self.write, "catalog", catalog.mark)
        self.catalog = self.wardrobe.catalog = catalog
        self.quotes, self.promised = {}, promised

    # -- comptes ----------------------------------------------------------------------
    def _account(self, account):
        return self.accounts.setdefault(account, Account())

    def _mine(self, account):
        return [self.orders[i] for i in self.by_account.get(account, ())]

    def _own(self, account, order_id):
        o = self.orders.get(order_id)
        need(o is not None and o.account == account, "Commande inconnue")      # même réponse si elle est à quelqu'un d'autre
        return o

    def copies(self, account):
        """Exemplaires de ce compte, et depuis quand : ceux de ses commandes payées qu'il n'a pas revendus, et ceux que d'autres joueurs lui ont vendus."""
        sold = self.resale.deeds
        first = {copy_of(o.id, p): o.given_at for o in self._mine(account) if o.phase == LIVE for p in o.pieces}
        return {c: at for c, at in first.items() if c not in sold} | {c: sold[c].at for c in self.resale.held.get(account, ())}

    def pieces(self, account):
        """Toutes les pièces que ce compte a, vend ou attend. Jamais deux fois la même."""
        waiting = [p for o in self._mine(account) if o.phase in (WAITING, HELD) for p in o.pieces]
        return waiting + [piece_of(c) for c in self.copies(account)] + self.resale.bought(account, TAKEN, KEPT)

    def _taken(self, account):
        return set(self.pieces(account))

    def looks(self, account):
        """Apparences possédées : tout ce que le serveur de jeu saura de la boutique.

        Une pièce mise en vente n'en fait plus partie. Une pièce achetée à un joueur en fait partie tout de suite."""
        return sorted([piece_of(c) for c in self.copies(account) if c not in self.resale.away] + self.resale.bought(account, KEPT))

    def _cap(self, a):
        """Plafond choisi, hausse comprise si son délai est passé. Rien tant qu'il n'a pas été choisi."""
        return a.later[0] if a.later and self.now >= a.later[1] else a.cap or 0

    def _limit(self, a):
        """Ce qui borne vraiment un mois : le choix du joueur et, pour un mineur, la règle et le plafond du parent."""
        bounds = [] if a.adult is True else [self.rules["minor_cap_max_cents"]] + ([] if a.parent_cap is None else [a.parent_cap])
        return min([self._cap(a), *bounds])

    def _spent(self, account, month):
        """Payé ou en cours ce mois-là. Un remboursement libère le plafond quand le prestataire l'a confirmé, pas avant."""
        return sum((max(o.cents, o.received) if o.phase in (WAITING, HELD) else o.received) - o.refunded for o in self._mine(account) if o.month == month)

    def _buyer(self, account):
        a = self._account(account)
        need(self.open, self.catalog.labels["closed"])
        need(a.adult is True or a.parent, PARENT)
        need(not a.frozen, "Les achats de ce compte sont suspendus : un paiement est contesté")
        need(self._cap(a) > 0, "Choisis d’abord combien tu veux dépenser au plus chaque mois")
        need(self._limit(a) > 0, "Un parent a fermé les achats de ce compte")
        return a

    def set_cap(self, account, cents):
        """Plafond du mois. Le baisser agit tout de suite ; le relever attend, même après l'avoir mis à zéro."""
        a = self._account(account)
        need(self.open or cents == 0, self.catalog.labels["closed"])
        need(cents == 0 or cents in self.rules["cap_choices_cents"], "Choisis un des plafonds proposés")
        need(a.adult is True or a.parent or cents == 0, PARENT)
        need(a.adult is True or cents <= self.rules["minor_cap_max_cents"], "Pour ce compte, le plafond va jusqu’à " + euros(self.rules["minor_cap_max_cents"]))
        now = self._cap(a)
        if a.cap is None or cents <= now:
            self.change(a, cap=cents, later=None)
        else:
            self.change(a, cap=now, later=(cents, self.now + self.rules["cap_raise_delay_h"] * 3600))
        self.write("cap", account, a.cap, a.later)
        return self._budget(account)

    def _budget(self, account):
        a = self._account(account)
        limit, spent = self._limit(a), self._spent(account, iso(self.now)[:7])
        waits = a.later and self.now < a.later[1]
        return {"cap_cents": self._cap(a), "limit_cents": limit, "spent_cents": spent, "left_cents": max(0, limit - spent),
                "raise_cents": a.later[0] if waits else None, "raise_at": iso(a.later[1]) if waits else None}

    # -- acheter ----------------------------------------------------------------------
    def browse(self, account):
        """Vitrine. Fermée, ou sans l'accord d'un parent pour un mineur, elle ne montre rien."""
        a = self._account(account)
        if not self.open or not (a.adult is True or a.parent):
            return {"open": False, "text": PARENT if self.open else self.catalog.labels["closed"]}
        shop, owned, taken = self.catalog, set(self.looks(account)), self._taken(account)
        worn = set(self.wardrobe.shown(self.wardrobe.playing.get(account)).values())
        sets = [b for b in shop.bundles if shop.on_sale(b, self.now) and len(set(shop.parts(b)) - taken) >= self.rules["bundle_min_pieces"]]
        return {
            "open": True, "text": self.rules["text"], "currency": self.rules["currency"], "budget": self._budget(account),
            "cap_choices": [c for c in self.rules["cap_choices_cents"] if a.adult is True or c <= self.rules["minor_cap_max_cents"]],
            "products": [{"id": i, "workshop": p["workshop"], "kind": p["kind"], "class": p.get("class"), "name": p["name"], "look": p["look"], "detail": p["detail"],
                          "cents": shop.price(i), "price": price(shop.price(i)), "owned": i in owned, "pending": i in taken - owned, "worn": i in worn,
                          "passing": shop.labels["passing"] % last_day(shop.dates(i)[1]) if "passing" in p else None}
                         for i, p in shop.products.items() if shop.on_sale(i, self.now)],
            "bundles": [{"id": b, "name": o.name, "pieces": [line[0] for line in o.lines], "cents": o.cents, "price": price(o.cents)} for b in sets for o in [shop.offer(b, taken, self.now)]],
        }

    def _waiver(self, account, offer):
        """Phrases à accepter pour racheter une pièce déjà rendue. Sinon rien : le droit de changer d'avis ne se perd pas par défaut."""
        again = {piece for piece, _, _ in offer.lines} & set(self._account(account).returned)
        return (self.catalog.labels["waiver_now"], self.catalog.labels["waiver_lost"]) if again else ()

    def _legal(self, offer, waiver):
        """Phrases à montrer telles quelles au-dessus du bouton de commande."""
        return ["Prix total, TVA comprise : %s." % euros(offer.cents), "Vendu par %(name)s, %(address)s. Contact : %(contact)s. Médiateur : %(mediator)s." % self.seller,
                "Cet achat est définitif : tu as déjà rendu une de ces pièces." if waiver else "Tu as %d jours pour changer d’avis, même après avoir porté la pièce." % self.rules["withdrawal_days"]]

    def quote(self, account, item):
        """Devis : le seul endroit où un prix se calcule. Un devis remplace le précédent."""
        self._buyer(account)
        offer = self.catalog.offer(item, self._taken(account), self.now)
        waiver = self._waiver(account, offer)
        q = Quote(str(self._bits(64)), offer, self.now + self.rules["quote_min"] * 60)
        self.assign(self.quotes, account, q)
        return {
            "quote": q.id, "item": item, "name": offer.name, "lines": [{"id": i, "name": n, "cents": c, "price": price(c)} for i, n, c in offer.lines],
            "cents": offer.cents, "price": price(offer.cents), "legal": self._legal(offer, waiver), "currency": self.rules["currency"], "vat_included": self.rules["vat_included"], "expires": iso(q.expires), "label": self.catalog.labels["order"],
            "terms": self.rules["terms_version"], "waiver": list(waiver), "withdrawal_days": 0 if waiver else self.rules["withdrawal_days"], "seller": dict(self.seller), "budget": self._budget(account),
        }

    def order(self, account, quote_id, label, terms, waiver=()):
        """Commande. Le client renvoie le devis, le texte du bouton et la version des conditions qu'il a montrés : rien d'autre."""
        a, q, rules = self._buyer(account), self.quotes.get(account), self.rules
        need(q is not None and q.id == quote_id, "Devis inconnu")
        need(self.now < q.expires, "Ce devis a expiré, demandes-en un autre")
        need(q.offer == self.catalog.offer(q.offer.item, self._taken(account), self.now), "Ce devis n’est plus juste, demandes-en un autre")
        need(label == self.catalog.labels["order"], "Le bouton de commande n’est pas le bon : rien n’est commandé")
        need(terms == rules["terms_version"], "Les conditions de vente ont changé : relis-les avant de commander")
        need(tuple(waiver) == self._waiver(account, q.offer), "Les accords donnés ne sont pas ceux qui sont demandés")
        need(sum(o.created // DAY == self.now // DAY for o in self._mine(account)) < rules["orders_per_day_max"], "Trop de commandes aujourd’hui")
        limit, before = self._limit(a), self._spent(account, iso(self.now)[:7])
        need(before + q.offer.cents <= limit, "Il te reste %s sur le plafond de ce mois" % euros(max(0, limit - before)))
        order_id = str(self._bits(64))
        while order_id == "0" or order_id in self.orders or order_id in self.strays:
            order_id = str(self._bits(64))
        o = Order(order_id, account, *q.offer, rules["currency"], self.now, self.now + rules["order_min"] * 60, label, terms, "adult" if a.adult is True else "parent", tuple(waiver), limit, before)
        self.assign(self.orders, order_id, o)
        self.assign(self.by_account, account, (*self.by_account.get(account, ()), order_id))
        self.assign(self.quotes, account, None)
        self.write("order", o.id, account, o.item, o.lines, o.cents, label, terms, o.waiver)
        return {"order": o.id, "cents": o.cents, "currency": o.currency, "expires": iso(o.expires)}

    def bill(self, order_id):
        """Ce que le service de paiement transmet au prestataire, une seule transaction par numéro de commande. Une commande close ne se paie plus."""
        o = self.orders.get(order_id)
        need(o is not None and o.phase == WAITING, "Cette commande n’attend pas de paiement")
        return {"order": o.id, "item": o.item, "name": o.name, "cents": o.cents, "currency": o.currency, "expires": o.expires}

    # -- ce que dit le prestataire ------------------------------------------------------
    def notify(self, stamp, signature, body):
        """Notification reçue. Le détail d'un refus est pour nos journaux, pas pour l'expéditeur."""
        need(self.gate is not None, "Aucun prestataire de paiement")
        event = self.gate.read(stamp, signature, body, self.now)

        def once():
            print_ = tuple(sorted(event.items()))
            if event["event"] in self.events:
                need(self.events[event["event"]][0] == print_, "Notification déjà reçue avec un autre contenu")
                return "seen"
            self.assign(self.events, event["event"], (print_, self.now))
            return self._learn(event)
        return self.apply(once)

    def _learn(self, fact):
        """Applique un état annoncé. Déjà dépassé, il ne change rien ; inexact, il attend une personne et ne donne rien."""
        o, said = self.orders.get(fact["order"]), (RANK[fact["state"]], fact["refunded_cents"])
        if o is None:
            known = {k: fact[k] for k in FACT}
            if self.strays.get(fact["order"]) == known:
                return "ignored"
            self.assign(self.strays, fact["order"], known)
            self.write("stray", fact["order"], *known.values())
            return "unknown"
        if said <= o.said:
            return "ignored"
        back = o.refunded
        self._book(o, fact, said)
        if o.state in REVERSED:
            self._reversed(o, back)
        elif o.state == "Failed":
            if o.phase != CLOSED:
                self._close(o, "failed")
        else:
            self._agreed(o)
        return "review" if o.review else "applied"

    def _book(self, o, fact, said):
        """Note l'état et l'argent. Un montant ou une monnaie inexacts sont signalés, et rien de ce qu'on savait n'est oublié."""
        ours = fact["currency"] == o.currency
        exact = ours and fact["cents"] == o.cents and coherent(fact)
        received, refunded = money(fact) if ours else (0, 0)
        if not exact:
            received, refunded = max(received, o.received), max(refunded, o.refunded)
            self._flag(o, "le prestataire annonce %d %s et %d rendus" % (fact["cents"], fact["currency"], fact["refunded_cents"]))
        self.change(o, state=fact["state"], said=said, received=received, refunded=refunded, heard_at=self.now, paid_at=o.paid_at or (self.now if received else None))
        self.write("state", o.id, o.state, received, refunded)

    def _reversed(self, o, back):
        """L'argent est reparti : les pièces aussi. Une contestation suspend en plus les achats du compte."""
        if o.state != "Refunded":
            a = self._account(o.account)
            self.change(a, frozen=a.frozen or o.id)
            self.write("freeze", o.account, o.id)
            self.resale.freeze(o.account)
            if back:
                self._flag(o, "contestée alors qu’elle était déjà remboursée")
        if o.phase != CLOSED:
            self._close(o, "refunded" if o.state == "Refunded" else "disputed")

    def _agreed(self, o):
        """Accord donné, argent reçu ou rendu en partie. Un doute, quel qu'il soit, attend une personne."""
        if o.state == "PartialRefund":
            self._flag(o, "remboursement partiel décidé hors de la boutique")
        elif o.state == "Succeeded" and self._account(o.account).frozen:
            self._flag(o, "payée pendant que les achats du compte étaient suspendus")
        if o.phase == CLOSED:
            self.change(o, owed=max(o.owed, o.due))                                # payée trop tard : rien n'est donné, tout est à rendre
        elif o.phase == WAITING and o.review:
            self.change(o, phase=HELD)
        elif o.phase == WAITING and o.state == "Succeeded":
            self._give(o)
        elif o.phase == WAITING:
            self.change(o, expires=max(o.expires, self.now + self.rules["order_min"] * 60))           # accord donné : on laisse le temps d'encaisser

    def _flag(self, o, text):
        self.change(o, review=text if not o.review else o.review if text in o.review else o.review + " ; " + text)

    def _give(self, o):
        self.change(o, phase=LIVE, given_at=self.now)
        self.write("give", o.id, o.pieces)

    def _close(self, o, why):
        """La commande ne donne plus rien. Ce qui a été payé et pas encore rendu devient dû."""
        if o.phase == LIVE:
            self.write("take", o.id, o.pieces)
            gained = self.resale.recall(o)
            if gained:
                self._flag(o, "déjà revendue pour %s" % style(gained))
        self.change(o, phase=CLOSED, closed_at=self.now, why=why, owed=o.received - o.refunded)
        self.write("close", o.id, why, o.owed)

    def reconcile(self, report, since, until):
        """Relevé que ce serveur demande chaque jour au prestataire : il rattrape les messages perdus, puis rend les écarts à examiner.

        `until` est l'heure du relevé : ce qu'on a appris depuis sera comparé au suivant."""
        need(type(report) is list and type(since) is int and type(until) is int and since < until, "Relevé illisible")
        for fact in report:
            shape(fact, FACT, "relevé")
        listed = {fact["order"] for fact in report}
        need(len(listed) == len(report), "Commande en double dans le relevé")

        def compare():
            later = {o.id for o in self.orders.values() if o.heard_at >= until}
            for fact in report:
                self._learn(fact)
            ours = [{"order": o.id, "state": o.state, "cents": o.cents, "refunded_cents": o.refunded, "currency": o.currency}
                    for o in self.orders.values() if o.id in listed or since <= o.created < until]
            rows = [(i, text) for i, text in gaps(ours, report) if i not in later]
            for order_id, text in rows:
                if order_id in self.orders:
                    self._flag(self.orders[order_id], text)
            self.write("report", since, until, len(report), len(rows))
            return rows
        return self.apply(compare)

    # -- renoncer ------------------------------------------------------------------------
    def _until(self, o):
        """Fin du dernier jour pour changer d'avis. La marge couvre les week-ends, les jours fériés et les fuseaux horaires."""
        return ((o.given_at or o.created) // DAY + self.rules["withdrawal_days"] + self.rules["withdrawal_margin_days"] + 1) * DAY

    def _bar(self, o):
        """Ce qui empêche de renoncer à cette commande. Tant qu'elle n'a rien donné, rien ne l'empêche."""
        if o.phase == CLOSED:
            return "Cette commande est déjà close"
        if o.phase == LIVE and self.resale.moved(o):
            return "Une pièce de cette commande est en vente, ou déjà revendue"
        if o.phase == LIVE and o.waiver:
            return "Tu as demandé cette pièce tout de suite, en renonçant à changer d’avis"
        return "Le délai pour changer d’avis est passé" if o.phase == LIVE and self.now >= self._until(o) else None

    def _may_leave(self, o):
        bar = self._bar(o)
        need(not bar, bar)

    def withdraw(self, account, order_id):
        """« Renoncer au contrat ici » : dit ce qui sera rendu et ce qui partira. Rien ne change encore."""
        o = self._own(account, order_id)
        self._may_leave(o)
        if o.asked_at is None:
            self.change(o, asked_at=self.now)
        return {"order": o.id, "pieces": o.names, "refund_cents": o.received - o.refunded, "currency": o.currency, "confirm": self.catalog.labels["withdraw_confirm"]}

    def confirm(self, account, order_id):
        """« Confirmer la rétractation » : toute la commande, tout de suite, même si la pièce a été portée. Rend l'accusé de réception."""
        o = self._own(account, order_id)
        if o.why != "withdrawn":
            self._may_leave(o)
            need(o.asked_at is not None, "Commence par « %s »" % self.catalog.labels["withdraw"])
            if o.phase == LIVE:
                a = self._account(account)
                self.change(a, returned=tuple(sorted({*a.returned, *o.pieces})))
            self._close(o, "withdrawn")
        return {"text": "Ta rétractation est enregistrée", "order": o.id, "at": iso(o.closed_at), "pieces": o.names, "refund_cents": o.owed, "currency": o.currency,
                "refund_before": iso(self._refund_before(o)) if o.owed else None}

    # -- rendre l'argent --------------------------------------------------------------------
    def _refund_before(self, o):
        return max(o.closed_at, o.paid_at or 0) + self.rules["refund_max_days"] * DAY

    def refunds(self):
        """Remboursements à demander au prestataire, le plus pressé d'abord. Seule sa confirmation solde la commande.

        `key` ne change pas tant que rien n'a été rendu : redemander ne paie pas deux fois. Une ligne dont `review` est rempli attend une personne."""
        rows = sorted((self._refund_before(o), o.id, o) for o in self.orders.values() if o.due)
        return [{"order": o.id, "key": "refund-%s-%d" % (o.id, o.refunded), "cents": o.due, "currency": o.currency, "before": iso(limit), "late": self.now > limit, "review": o.review} for limit, _, o in rows]

    # -- décisions d'une personne ---------------------------------------------------------------
    def to_review(self):
        """Tout ce qui attend une personne : commandes, paiements inconnus, comptes suspendus, gestes que le jeu n'a pas pu faire, bons que la boutique ne connaît pas.

        `gifts` n'attend rien : ce sont des ventes à regarder, parce que l'acheteur a aussi donné de l'or au vendeur."""
        return {"orders": {o.id: o.review for o in self.orders.values() if o.review}, "strays": deepcopy(self.strays), "frozen": {i: a.frozen for i, a in self.accounts.items() if a.frozen},
                "stuck": dict(self.resale.stuck), "slips": {ref: slip._asdict() for ref, slip in self.resale.strays().items()}, "gifts": self.resale.gifts()}

    def decide(self, who, decision, subject, why):
        """Décision d'une personne, signée d'un rôle et motivée. Le journal la garde ; il ne contient aucun nom."""
        need(type(decision) is str and decision in DECISIONS and one_line(who) and one_line(why), "Décision inconnue ou sans motif")

        def act():
            attrgetter(DECISIONS[decision])(self)(subject)
            self.write("decide", subject, decision, who, why)
        self.apply(act)
        self.resale.flush()

    def _accept(self, order_id):
        """Vérification faite : la commande retenue donne ses pièces, l'alerte s'efface."""
        if order_id in self.strays:
            return self.assign(self.strays, order_id, None)
        if order_id in self.resale.strays():
            return self.resale.settle_stray(order_id)
        o = self.orders.get(order_id)
        need(o is not None and o.review, "Rien à vérifier")
        if o.phase == HELD:
            need(o.received > o.refunded, "Aucun argent reçu : rien à donner")
            self._give(o)
        self.change(o, review=None, accepted=True)

    def _cancel(self, order_id):
        """Défaut, achat d'un mineur, paiement douteux : les pièces partent, tout l'argent est dû.

        Si l'une d'elles a déjà rapporté de l'or, le remboursement attend une seconde décision : l'alerte dit combien."""
        o = self.orders.get(order_id)
        need(o is not None and o.phase != CLOSED, "Rien à annuler")
        self.change(o, review=None)
        self._close(o, "cancelled")

    def _write_off(self, order_id):
        """L'argent est déjà revenu au joueur par un autre chemin : il n'est pas rendu une seconde fois. Ou le jeu a perdu l'or d'une vente : on cesse de le lui demander."""
        if order_id in self.resale.outbox:
            return self.resale.give_up(order_id)
        o = self.orders.get(order_id)
        need(o is not None and o.due and o.review, "Rien à solder")
        self.change(o, refunded=o.received, review=None)
        self.write("state", o.id, o.state, o.received, o.refunded)

    def _thaw(self, account):
        """Contestation réglée : le compte peut de nouveau acheter."""
        a = self._account(account)
        need(a.frozen, "Ce compte n’est pas suspendu")
        self.change(a, frozen=None)

    # -- montrer au joueur ------------------------------------------------------------------------
    def _status(self, o):
        return STATUS[o.why or o.phase] + (" ; %s te sont rendus" % euros(o.due) if o.due else "")

    def owned(self, account):
        """« Mes achats » : apparences, commandes et bouton de rétractation tant qu'il est ouvert."""
        def row(o):
            free, until = not self._bar(o), self._until(o)
            timed = free and o.phase == LIVE
            return {"order": o.id, "at": iso(o.created), "name": o.name, "pieces": o.names, "cents": o.cents, "price": price(o.cents), "currency": o.currency,
                    "resold": [n for p, n, _ in o.lines if copy_of(o.id, p) in self.resale.deeds],
                    "state": o.why or o.phase, "status": self._status(o), "withdraw": self.catalog.labels["withdraw"] if free else None, "withdraw_asked": free and o.asked_at is not None,
                    "withdraw_before": iso(until) if timed else None, "withdraw_text": "Tu peux changer d’avis jusqu’au %s inclus." % last_day(until) if timed else None}
        return {"looks": self.looks(account), "orders": [row(o) for o in self._mine(account)]}

    def receipt(self, account, order_id):
        """Reçu : ce qui a été vendu, par qui, à quel prix, sur quel bouton, à quelles conditions et avec quels droits."""
        o = self._own(account, order_id)
        return {
            "order": o.id, "at": iso(o.created), "seller": dict(self.seller or {}), "name": o.name, "lines": [{"id": i, "name": n, "cents": c} for i, n, c in o.lines],
            "cents": o.cents, "currency": o.currency, "vat_included": True, "label": o.label, "terms": o.terms, "status": self._status(o),
            "paid_at": iso(o.paid_at) if o.paid_at else None, "withdraw_before": iso(self._until(o)) if o.given_at and not o.waiver else None, "waiver": list(o.waiver),
            "withdrawn_at": iso(o.closed_at) if o.why == "withdrawn" else None, "refunded_cents": o.refunded, "due_cents": o.due,
        }

    # -- entretien et preuve ---------------------------------------------------------------------------
    def forget(self, days=60):
        """Oublie, une fois par jour, les demandes de plus de trois jours, puis les notifications et les commandes jamais payées de plus de `days` jours."""
        need(type(days) is int and days >= 30, "Trop tôt pour oublier")
        limit = self.now - days * DAY
        self.oldest_day = max(self.oldest_day, self.now // DAY - 3)
        self.done = {day: rows for day, rows in self.done.items() if day >= self.oldest_day}
        self.events = {i: e for i, e in self.events.items() if e[1] >= limit}
        self.orders = {i: o for i, o in self.orders.items() if o.phase != CLOSED or o.received or o.review or o.closed_at >= limit}
        self.by_account = self._index()
        self.resale.forget(limit)

    def _index(self):
        table = {}
        for o in self.orders.values():
            table[o.account] = (*table.get(o.account, ()), o.id)
        return table

    def audit(self):
        """Invariants de la boutique, refaits à partir du journal. Vide si tout est juste."""
        bad, books, given, taken = [] if self.sealed() else ["journal modifié après coup"], {}, {}, set()
        for _, kind, subject, *facts in self.log:
            if kind == "state":
                books[subject] = tuple(facts[1:])
            elif kind == "give":
                given[subject] = facts[0]
            elif kind == "take":
                del given[subject]
        bad += ["%s : argent ou pièces sans commande" % i for i in {**books, **given} if i not in self.orders and (i in given or any(books[i]))]
        bad += [] if self.by_account == self._index() else ["index des commandes faux"]
        for o in self.orders.values():
            pieces = {(o.account, p) for p in o.pieces if copy_of(o.id, p) not in self.resale.deeds} if o.phase != CLOSED else set()
            returned = set(self._account(o.account).returned)
            facts = {
                "prix faux": o.cents == total([c for _, _, c in o.lines], o.percent) > 0,
                "argent différent du journal": books.get(o.id, (0, 0)) == (o.received, o.refunded) and 0 <= o.refunded <= o.received,
                "pièces différentes du journal": given.get(o.id) == (o.pieces if o.phase == LIVE else None),
                "pièces données sans paiement": o.phase != LIVE or o.state in ("Succeeded", "PartialRefund") and o.received > o.refunded and (o.received == o.cents or o.accepted or bool(o.review)),
                "commande en attente hors délai ou déjà payée": o.phase != WAITING or o.received == 0 and o.state in ("Init", "Approved") and self.now < o.expires,
                "commande retenue sans raison": o.phase != HELD or bool(o.review),
                "commande close sans motif": (o.phase == CLOSED) == (o.why in STATUS) == (o.closed_at is not None),
                "plafond dépassé": o.before + o.cents <= o.limit,
                "pièce achetée deux fois": not pieces & taken,
                "droit de rétractation perdu sans accord": len(o.waiver) in (0, 2) and (not o.waiver or bool(returned & set(o.pieces))),
                "bouton, conditions ou accord absents": bool(o.label and o.terms) and o.allowed_by in ("adult", "parent"),
            }
            taken |= pieces
            bad += ["%s : %s" % (o.id, text) for text, fine in facts.items() if not fine]
        return bad if self.by_account != self._index() else bad + self.resale.audit()             # la revente se lit à travers cet index
