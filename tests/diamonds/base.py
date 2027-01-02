"""Ce que partagent les essais des diamants : un vrai jeu, une vitrine ouverte pour l'essai, et des donjons joués par un serveur de zone."""
import copy

from tests.estate.test_estate import A, B, C
from tests.estate.test_rarity import REF, Rare
from tools.combat.bots import make
from tools.diamonds.catalog import DATA, Catalog, strict_json
from tools.diamonds.desk import Desk
from tools.estate.world import Refused

D, E, F = "c:dan", "c:eve", "c:fay"
HOUSE, BREACH = "dg_absent_house", "dg_breach"
SHOP = "vesperine"
S = 1 / 3600
REAL = strict_json(DATA.read_text("utf-8"))
# Une réussite choisie pour l'essai : ce que rapporte une parole ne doit pas dépendre ici des mesures du jour.
PAYS = {1: [90, 60], 2: [80, 40], 3: [60, 30], 4: [50, 20], 6: [30, 10], 8: [14, 4]}
BANDS = [(85, 0), (70, 1), (55, 2), (40, 3), (28, 4), (15, 6), (5, 8), (0, 0)]
SUCCESS = {"one_breath": PAYS[2], "all_standing": PAYS[3], "closed_flask": PAYS[1], "empty_chair": PAYS[1], "before_relief": PAYS[3], "alone": PAYS[6], "word_of_honor": PAYS[8]}
LIMITS = {"full": 400, "less": 600}


def raw(**changes):
    """Les vraies données, avec une vitrine ouverte, des difficultés fixées et ce que l'essai change."""
    out = copy.deepcopy(REAL)
    out.update(open=True, status="open", bands=[{"least_percent": a, "diamonds": b} for a, b in BANDS])
    for x in out["objects"]:
        x["state"] = "approved"
    for row in out["doors"]:
        row.update(strength_percent=90, in_time_s=dict(LIMITS), success={w["id"]: list(SUCCESS.get(w["id"], PAYS[4])) for w in out["words"]})
    for key, value in changes.items():
        out[key] = {**out[key], **value} if type(value) is dict else value
    return out


class Diamonds(Rare):
    """Six personnes qui ont déjà fini les donjons, devant la Maison de l'hôte."""
    def setUp(self):
        super().setUp()
        self.classes = {A: "blade", B: "staff", C: "bow", D: "axe", E: "staff", F: "necromancer"}
        for who in (D, E, F):
            self.w.levels[who] = 20
            self.w.grant(who, 20000)
            self.w.apply(self.g.hunt.served, who)
        self.x.sheet = lambda who: make(REF, self.classes[who], 14, "rare")
        self.d = Desk(self.g, Catalog(raw()))
        self.p, self.v_, self.s = self.d.purse, self.d.vows, self.d.showcase
        for who in self.classes:
            self.x.cleared[who] = frozenset(REF.dungeons)
            self.g.truces.enter(who, REF.dungeons[HOUSE]["entrance_zone_ids"][0], confirmed=True)

    def tearDown(self):
        self.assertEqual(self.d.audit(), [])
        super().tearDown()

    def photo(self):
        rows = lambda o, *names: tuple(repr(sorted(getattr(o, n).items(), key=repr)) for n in names)
        return super().photo() + rows(self.p, "lots", "of", "vouchers") + rows(self.v_, "given", "held", "feats", "record") + rows(self.s, "owned", "returned", "with_lot") + \
            (self.v_.news, self.v_.decisions, repr(sorted((a, h) for a, h in self.v_.full_at.items() if h > self.w.now)))

    # -- au comptoir --------------------------------------------------------------------
    def ask(self, who, command, *args):
        self.n += 1
        return self.d.do("%d:g%d" % (self.w.now // 24, self.n), who, command, *args)

    def never(self, who, command, *args, text=None):
        """La demande est refusée et ne laisse aucune trace."""
        before = self.photo()
        with self.assertRaises(Refused) as caught:
            self.ask(who, command, *args)
        self.assertEqual(before, self.photo(), command)
        if text:
            self.assertIn(text, str(caught.exception))

    def refused(self, text, fn, *args, **kw):
        """Un fait du serveur impossible : refusé, sans trace."""
        before = self.photo()
        with self.assertRaises(Refused) as caught:
            self.w.apply(lambda: fn(*args, **kw))
        self.assertEqual(before, self.photo())
        self.assertIn(text, str(caught.exception))

    # -- devant la porte -----------------------------------------------------------------
    def group(self, *who, door=HOUSE):
        for p in self.classes:                                    # les groupes d'avant sont défaits
            self.g.truces.set_party(p, None)
        for p in who:
            self.g.truces.enter(p, REF.dungeons[door]["entrance_zone_ids"][0], confirmed=True)
            self.g.truces.set_party(p, "p" + who[0] if len(who) > 1 else None)

    def swear(self, word, *who, door=HOUSE):
        """Tout le groupe donne la même parole, puis entre."""
        self.group(*who, door=door)
        for p in who[1:]:
            self.do(p, "dungeon.ready", door, word)
        return self.do(who[0], "dungeon.enter", door, False, word)

    def fight(self, rid, won=True, seconds=60, **tally):
        """Un combat joué dehors. `tally` : c_ana=(chutes, fioles) ; zéro pour qui n'est pas cité, None pour un serveur de zone qui ne dit rien."""
        got = self.w.apply(self.x.begin, rid, True)
        said = {"c:" + k[2:]: v for k, v in tally.items()}
        rows = {p: said.get(p, (0, 0)) for p in self.x.runs[rid].present}
        return self.w.apply(lambda: self.x.settle(rid, got["fight"], won, seconds, {}, None if None in said.values() else rows, got["oath"]))

    def finish(self, rid, **kw):
        while self.x.runs[rid].over is None:
            self.fight(rid, **kw)
        return self.x.runs[rid]

    def waste(self, word, *who, door=HOUSE):
        """Une parole donnée, un combat, et tout le monde sort : elle est perdue."""
        self.fight(self.swear(word, *who, door=door))
        for p in who:
            self.do(p, "dungeon.leave")

    def keep(self, word, *who, door=HOUSE, dry=True):
        """Une parole tenue, du début à la fin. Rend l'exploit."""
        rid = self.swear(word, *who, door=door)
        self.finish(rid, seconds=10)
        if dry:
            self.w.advance(self.d.c.rules["dry_h"])
        return next(reversed(self.v_.feats))

    def gems(self, who):
        b = self.p.balance(self.d.account(who))
        return b["earned"], b["bought"], sum(n for _, n in b["drying"])

    def rich(self, who, earned=0, bought=0):
        """Des diamants pour l'essai : des bons payés, ou des paroles tenues."""
        if bought:
            self.n += 1
            self.w.apply(self.p.credit, "bon-%d" % self.n, who, bought)
        doors = [d for d in self.d.c.doors if (who, d, "word_of_honor") not in self.v_.held and REF.dungeons[d]["group_min"] == 1 and self.x.rooms(d) is not None]
        mates = [p for p in self.classes if p != who]
        while sum(self.gems(who)[::2]) < earned:
            self.w.advance(24)
            door = doors.pop()
            self.keep("word_of_honor", who, *mates[:REF.dungeons[door]["group_target"] - 1], door=door, dry=False)
        if earned:
            self.w.advance(self.d.c.rules["dry_h"])

    def at_shop(self, *who):
        for p in who:
            self.g.truces.set_party(p, None)
            self.g.truces.enter(p, SHOP)
