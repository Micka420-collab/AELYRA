"""Joue le Royaume devant le grand livre : heure, présences, demandes et faits. Chaque message passe par le contrat, comme en vrai."""
from tools.estate.world import Rules

from server.ledger.books import COMMANDS, CRIES, HOUR, NEWS, Books
from server.wire import Contract

CONTRACT, RULES = Contract(), Rules.load()
OPENED = 1_798_675_200_000                         # 2026-12-31 00:00 UTC
SECRET = b"secret d'essai, sans valeur........."


class Desk:
    def __init__(self, hours=1.0, seed=5, **more):
        self.logs, self.seen, self.n, self.facts = [], [], 0, 0
        self.b = Books(CONTRACT, RULES, seed, SECRET, log=lambda kind, **row: self.logs.append((kind, row)), **more)
        self.game, self.w = self.b.game, self.b.w
        self.now = OPENED + int(hours * HOUR)
        self.hello()
        self.b.trusted = True                      # comme si quelqu'un était déjà passé : avant, un livre ne fait qu'attendre

    # -- fil ------------------------------------------------------------------
    def tell(self, name, /, **m):
        self.b.hear(*CONTRACT.decode("ledger_down", CONTRACT.encode("ledger_down", name, m)))
        out = [CONTRACT.decode("ledger_up", raw) for raw in self.b.drain()]
        self.seen += out
        assert all(m["kind"] in (NEWS if name == "tell" else CRIES) for name, m in out if name in ("tell", "cry")), "genre de nouvelle absent de server/APPELS.md"
        return out

    def hello(self):
        return self.tell("hello", contract=CONTRACT.hash, server_ms=self.now, opened_ms=OPENED, birth=self.now << 20)

    def wait(self, hours=0.0, seconds=0.0):
        self.now += int(hours * HOUR + seconds * 1000)
        return self.tell("clock", server_ms=self.now)

    def did(self, out):
        rows = [m for name, m in out if name == "did"]
        assert len(rows) == 1 and rows[0]["n"] == self.n, out
        return rows[0]["ok"], rows[0]["result"], rows[0]["why"]

    def act(self, who, command, *args, key=None, recall=False):
        self.n += 1
        return self.did(self.tell("act", n=self.n, who=who, key=key or self.key(), command=command, args=list(args), recall=recall))

    def agree(self, dungeon, *people):
        """Chaque équipier accepte ce donjon, là où les règles le demandent."""
        for who in people:
            if "dungeon.ready" in COMMANDS:
                self.good(self.act(who, "dungeon.ready", dungeon))

    def ask(self, who, view, *args):
        self.n += 1
        return self.did(self.tell("ask", n=self.n, who=who, view=view, args=list(args)))

    def fact(self, who, kind, *args, id=None):
        self.n += 1
        out = self.tell("fact", n=self.n, id=self.id() if id is None else id, who=who, kind=kind, args=list(args))
        self.last = out
        return self.did(out)

    def key(self):
        return "%d:k%d" % (self.day(), self.n)

    def id(self, zone="z1", boot="abc", day=None):
        self.facts += 1
        n, text = self.facts, ""
        while n:
            n, d = divmod(n, 36)
            text = "0123456789abcdefghijklmnopqrstuvwxyz"[d] + text
        return "%d:f:%s:%s:%s" % (self.day() if day is None else day, zone, boot, text)

    def day(self):
        return int(self.w.now // 24)

    # -- raccourcis ---------------------------------------------------------------
    @staticmethod
    def hero(who, school="blade"):
        return {"name": who[2:].title(), "body": school, "school": school, "voie": "kwang", "look": b"", "level": 1, "seen": None}

    def known(self, who, account=None, school="blade"):
        """Un personnage que le Royaume connaissait avant que ce livre naisse."""
        return self.tell("known", who=who, account="compte de " + who if account is None else account, hero=self.hero(who, school))

    def place(self, who, region="", run="", out=False):
        return self.tell("place", who=who, region=region, run=run, out=out)

    def deed(self, account, command, *args, key=None):
        """Une demande qui parle des personnages du compte."""
        return self.act("@" + account, command, *args, key=key)

    def join(self, *people, class_id="blade", level=30, zone="orea_quay", gold=0, region="orea"):
        """Des personnes connectées, présentes dans une zone, avec une bourse."""
        for who in people:
            self.known(who, school=class_id)
            self.w.levels[who] = level             # le niveau se tient ici : aucune zone ne peut le donner
            self.tell("online", who=who)
            self.place(who, region)
            self.good(self.fact(who, "sheet", class_id, level))
            self.good(self.fact(who, "zone", zone, True))
            if gold:
                self.w.grant(who, gold)

    @staticmethod
    def good(answer):
        assert answer[0], answer
        return answer[1]
