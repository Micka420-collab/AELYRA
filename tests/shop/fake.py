"""Faux prestataire et boutique ouverte, pour les tests seulement. Rien d'ici ne sert dans le jeu."""
from contextlib import contextmanager
from copy import deepcopy
import json
from random import Random
from unittest import TestCase
from unittest.mock import patch

from tools.estate.game import Game
from tools.estate.world import Rules, World
from tools.shop.catalog import Catalog, DATA, DAY, Refused, strict_json
from tools.shop.ledger import Ledger
from tools.shop.payment import Gate, REVERSED, sign
from tools.shop.store import Store
from tools.shop.till import Till

KEY = bytes(range(7, 47))                  # clé de test, sans valeur : la vraie viendra du coffre du serveur
SELLER = {"name": "Vendeur d'essai", "address": "1 rue de l'Essai, 00000 Nulle-Part", "contact": "essai@example.invalid", "mediator": "https://example.invalid"}
START = 1_798_761_600                      # 1er janvier 2027, minuit, heure universelle
RAW = strict_json(DATA.read_bytes())
# Prix et délais fixés pour les tests : changer un prix de la vraie gamme ne doit pas les casser.
PRICES = {"weapon": 400, "outfit": 900, "mount": 800, "house": 300, "effect": 300}
NUMBERS = {
    "bundle_percent": 85, "bundle_min_pieces": 2, "quote_min": 10, "order_min": 30, "orders_per_day_max": 10, "withdrawal_days": 14, "withdrawal_margin_days": 5,
    "refund_max_days": 14, "cap_choices_cents": [1000, 2000, 5000, 10000], "cap_raise_delay_h": 72, "minor_cap_max_cents": 3000, "terms_version": "essai 1", "passing_days_min": 28,
}
RESALE = {
    "hold_days": 30, "protect_days": 7, "block_days": 30, "fee_percent": 10, "sales_max": 4, "gold_max": 2000, "purchases_max": 8, "window_days": 30, "usual_sales_min": 8, "usual_sales_max": 20, "spread": 3,
    "first_prices_gold": {"weapon": [90, 1500], "outfit": [200, 3000], "mount": [200, 3000], "house": [60, 900], "effect": [60, 900]},
}
GAME_RULES = Rules.load()                  # lues une fois : le jeu ne les modifie pas
PASSING = {"from": "2027-01-01", "until": "2027-02-14"}
BUY, ME, OTHER = "Commande avec obligation de paiement", "a:moi", "a:autre"


def opened(change=None):
    """Copie du vrai catalogue, ouverte et approuvée comme elle le serait un jour. Le fichier, lui, reste fermé."""
    raw = deepcopy(RAW)
    raw.update(open=True, status="for_sale")
    raw["rules"].update(deepcopy(NUMBERS))
    raw["rules"]["resale"].update(deepcopy(RESALE))
    for kind in raw["kinds"]:
        kind["price_cents"] = PRICES[kind["id"]]
    for row in raw["before_opening"]:
        row["done"] = True
    for p in raw["products"]:
        p.update(state="approved", source="tools/shop/catalog.py", rights_review="done", **({"passing": dict(PASSING)} if "passing" in p else {}))
    if change:
        change(raw)
    return raw


OPEN = Catalog(opened())
SHUT = Catalog(opened(lambda raw: raw.update(open=False, status="proposal_not_for_sale")))


class FakeProvider:
    """Tient ses propres comptes, signe ses messages, et peut les perdre, les répéter ou les livrer en désordre."""

    def __init__(self, key=KEY):
        self.key, self.rows, self.serial = key, {}, 0

    def start(self, bill):
        self.rows[bill["order"]] = {"order": bill["order"], "state": "Init", "cents": bill["cents"], "refunded_cents": 0, "currency": bill["currency"]}

    def move(self, order, state, **changes):
        """Change l'état d'une transaction et rend l'événement, sans l'envoyer."""
        row = self.rows[order]
        row["state"] = state
        if state in REVERSED:
            row["refunded_cents"] = row["cents"]
        row.update(changes)
        self.serial += 1
        return {"event": "evt_%08d" % self.serial, **row}

    def kept(self, order):
        """Argent gardé par le prestataire pour cette commande : la vérité à laquelle la boutique est comparée."""
        row = self.rows[order]
        return row["cents"] - row["refunded_cents"] if row["state"] in ("Succeeded", "PartialRefund") else 0

    def seal(self, event, now):
        body = json.dumps(event).encode()
        return str(now), sign(self.key, str(now), body), body

    def report(self, orders=None):
        return [dict(row) for i, row in self.rows.items() if orders is None or i in orders]


class Desk:
    """Boutique d'essai et gestes courants."""

    def __init__(self, catalog=OPEN, seed=1, now=START, **options):
        self.bits = Random(seed).getrandbits
        self.store = Store(catalog, now, **{"gate": Gate(KEY), "seller": SELLER, "bits": self.bits, **options})
        self.provider, self.n = FakeProvider(), 0
        self.store.facts(ME, adult=True)
        self.store.facts(OTHER, adult=True)

    def do(self, command, *args, who=ME, key=None):
        self.n += 1
        return self.store.do(key or "%d:%d" % (self.store.now // DAY, self.n), who, command, *args)

    def wait(self, seconds=0, days=0):
        self.store.clock(self.store.now + seconds + days * DAY)

    def order(self, item, who=ME, waiver=None):
        """Devis puis commande ; la transaction s'ouvre chez le faux prestataire."""
        q = self.do("shop.quote", item, who=who)
        o = self.do("shop.order", q["quote"], q["label"], q["terms"], *([] if waiver is None else [waiver]), who=who)["order"]
        self.provider.start(self.store.bill(o))
        return o

    def tell(self, order, state, **changes):
        return self.store.notify(*self.provider.seal(self.provider.move(order, state, **changes), self.store.now))

    def buy(self, item, who=ME, waiver=None):
        order = self.order(item, who, waiver)
        self.tell(order, "Succeeded")
        return order

    def give_up(self, order, who=ME):
        self.do("shop.withdraw", order, who=who)
        return self.do("shop.confirm", order, who=who)

    def decide(self, decision, subject):
        self.store.decide("support", decision, subject, "essai")

    def pay_back(self):
        """Le service de paiement exécute les remboursements qui n'attendent personne."""
        rows = [r for r in self.store.refunds() if not r["review"]]
        for r in rows:
            self.tell(r["order"], "Refunded")
        return len(rows)


class Stall(Desk):
    """La même boutique, reliée à une vraie partie : la banque, le grand livre et leurs règles sont ceux du jeu."""

    def __init__(self, catalog=OPEN, seed=1, **options):
        self.game = Game(GAME_RULES, seed=seed)
        self.w, self.till = self.game.world, Till(self.game.bank, self.game.estates)
        super().__init__(catalog, seed, till=self.till, **options)
        self.resale = self.store.resale
        self.join(ME, "c:moi")
        self.join(OTHER, "c:autre")

    def join(self, who, character, level=30, gold=2000, adult=True):
        """Quelqu'un entre en jeu, avec de l'or au Comptoir."""
        self.store.facts(who, adult=adult)
        self.w.levels[character] = level
        self.w.grant("b:" + character, gold=gold)
        self.store.wardrobe.enter(who, character, "blade")
        return who

    def wait(self, seconds=0, days=0):
        self.w.advance(seconds / 3600 + days * 24)
        super().wait(seconds, days)

    def copy_game(self):
        """Copie du jeu, comme son serveur en garde une : grand livre, banque, maisons et caisse de la revente."""
        return deepcopy((self.game, self.till))

    def restart_game(self, old, replay=True):
        """Le jeu tombe en panne et repart seul de cette copie. La boutique, elle, garde tout ce qui s'est passé depuis."""
        now = self.w.now
        self.game, self.till = deepcopy(old)
        self.w, self.resale.till = self.game.world, self.till
        self.w.advance(now - self.w.now)
        if replay:
            self.resale.replay()

    def gold(self, who=ME):
        """Tout ce qui peut payer une apparence : l'or de style et celui du Comptoir."""
        return self.till.purse(self.store.wardrobe.playing[who])

    def style(self, who=ME):
        return self.till.style(self.store.wardrobe.playing[who])

    def play(self, command, *args, character="c:moi", key=None):
        """Demande faite au jeu, et non à la boutique."""
        self.n += 1
        return self.game.do(key or "%d:j%d" % (self.w.now // 24, self.n), character, command, *args)

    def owns(self, item, who=ME):
        """Achète une pièce dans la boutique et attend qu'elle puisse se revendre."""
        order = self.buy(item, who)
        self.wait(days=31)
        return order

    def sell(self, item, amount=450, who=ME):
        return self.do("resale.sell", item, amount, amount - self.resale.fee(amount), who=who)["sale"]

    def take(self, item, amount=450, who=OTHER, key=None):
        return self.do("resale.buy", item, amount, who=who, key=key)


@contextmanager
def breaking(fails=None):
    """Compte les écritures de la boutique et du jeu. Celle du rang `fails` échoue juste après avoir écrit."""
    count = [0]

    def weak(real):
        def write(*args, **options):
            real(*args, **options)
            count[0] += 1
            if count[0] == fails:
                raise MemoryError
        return write
    with patch.multiple(Ledger, **{name: weak(getattr(Ledger, name)) for name in ("assign", "change", "write")}), patch.multiple(World, **{name: weak(getattr(World, name)) for name in ("pay", "assign")}):
        yield count


def again(action, *args, **options):
    """Comme un client après une coupure : il redemande la même chose. Un refus est une réponse."""
    for _ in range(3):
        try:
            return action(*args, **options)
        except MemoryError:
            pass
        except Refused as refusal:
            return str(refusal)


class Case(TestCase):
    """Un adulte avec 100 € de plafond, face à une boutique ouverte. Chaque test finit par un audit."""
    desk = Desk

    def setUp(self):
        self.d = self.desk()
        self.s = self.d.store
        self.d.do("shop.cap", 10000)

    def tearDown(self):
        self.assertEqual(self.s.audit(), [])

    def refused(self, action, *args, text="", **options):
        with self.assertRaises(Refused) as caught:
            action(*args, **options)
        self.assertIn(text, str(caught.exception))

    def no(self, command, *args, text="", who=ME):
        """La demande est refusée, avec ce motif, et rien n'a bougé."""
        before = self.s.head(), self.s.looks(who), deepcopy(self.s.orders)
        self.refused(self.d.do, command, *args, who=who, text=text)
        self.assertEqual((self.s.head(), self.s.looks(who), self.s.orders), before)
