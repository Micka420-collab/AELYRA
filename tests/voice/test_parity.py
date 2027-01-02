"""Les mêmes parties, jouées par les règles (tools/estate/voice.py) et par le relais vocal (server/crates/voice).

Python tire des parties au hasard, note qui doit entendre qui, et le relais les rejoue à partir des messages du contrat.
Les deux doivent désigner les mêmes voix, au même volume. Le programme se construit avec `cargo build --examples`.
"""
from collections import Counter
import json
import os
from pathlib import Path
from random import Random
import struct
import subprocess
import unittest

from server.wire import Contract
from tools.estate.game import Game
from tools.estate.voice import opened
from tools.estate.world import Refused, Rules

ROOT = Path(__file__).resolve().parents[2]
REPLAY = Path(os.environ.get("AELYRA_BIN", ROOT / "server" / "target" / "debug")) / "examples" / "rejoue"
C, RULES = Contract(), Rules.load()
CHANNELS = RULES.voice["rules"]["channels"]
ZONES = ("orea_refuge", "star_ridge", "halmyre_roofs", "echo_arena")
AHEAD, HOUR = 1_000_000, 3_600_000                 # l'heure du Royaume n'est pas celle du relais
OPUS = bytes([0x48]) * 40
HELD = {"On ne crie pas ici": "place", "Reprends ton souffle": "breath", "Ta voix est coupée pour le moment": "silenced", "Active d’abord la voix": "nowhere",
        "La voix n’est pas disponible sur ce compte": "closed", "Tu n’as pas de groupe": "alone", "Tu n’as pas de guilde": "alone"}


class Person:
    def __init__(self, who, account, seat, epoch):
        self.who, self.account, self.seat, self.epoch = who, account, seat, epoch
        self.scene, self.open, self.at = 1, tuple(CHANNELS), 0
        self.press = None                          # (mode, canal) tant que la touche est tenue


class Match:
    """Une partie écrite des deux côtés à la fois."""

    def __init__(self, seed, people, accounts):
        """Moins de comptes que de personnes : les premiers en ont deux."""
        self.r, self.g, self.t = Random(seed), Game(RULES, seed=seed), 10_000
        self.v, self.lines, self.want = self.g.voice, [], []
        self.v.allowed = lambda who: self.people[who].open
        self.g.trails.account = lambda who: "a:%d" % self.people[who].account
        self.count, self.fenced = 0, set()
        self.say("realm", C.encode("voice_down", "hello", {"contract": C.hash, "server_ms": self.t + AHEAD, "proof": bytes(32)}))
        self.say("realm", C.encode("voice_down", "post", {"seat": 1, "key": bytes(32)}))
        self.people = {}
        for i in range(people):
            who = "c:p%02d" % i
            self.people[who] = Person(who, 7000 + i % accounts, 100 + i, self.next())
            self.g.world.levels[who] = 10
            self.g.truces.entered[who] = ("star_ridge", 0)
            self.do(self.v.set_voice, who, True, False)
            self.tell(who)
        self.clock()

    def do(self, rule, *args):
        return self.g.world.apply(rule, *args)

    def folk(self, who):
        """Tous les personnages de ce compte."""
        return [x for x, p in self.people.items() if p.account == self.people[who].account]

    def next(self):
        self.count += 1
        return self.count

    def clock(self):
        self.g.world.now = (self.t + AHEAD) / HOUR

    def say(self, *words):
        self.lines.append(" ".join([str(self.t), *(w.hex() if type(w) is bytes else str(w) for w in words)]))

    # -- ce que dirait le Royaume --------------------------------------------------------------------
    def tell(self, who):
        p, v, tr = self.people[who], self.v, self.g.truces
        ms, me = lambda hour: 0 if hour is None else round(hour * HOUR), v.account(who)
        listed = lambda table: sorted({self.people[x].account for x in table.get(me, ())})
        ties = {"party": tr.party_of.get(who) or 0, "leads": False, "guild": self.g.guilds.of.get(who) or "", "party_open_ms": ms(tr.open.get((who, "party"))),
                "guild_open_ms": ms(tr.open.get((who, "guild"))), "voice": True}
        self.say("realm", C.encode("voice_down", "person", {
            "seat": p.seat, "key": bytes([p.seat % 256]) * 32, "who": who, "account": p.account, "open": {c: c in p.open for c in CHANNELS}, "ties": ties, "foes": bool(v.foes.get(who)),
            "silent_ms": ms(v.silenced.get(me, 0)), "post": 1 if p.scene else 0, "epoch": p.epoch, "scene": p.scene, "zone": tr.entered[who][0],
            "muted": listed(v.muted), "blocked": listed(v.blocked)}))
        self.say("talk", p.seat, C.encode("talk_up", "pulse", {"t": 0, "token": 0, "ears": 7}))

    def travel(self, who, zone, scene):
        """Une nouvelle époque, donc aucune position tant que la zone n'a rien dit."""
        p = self.people[who]
        self.g.truces.entered[who] = (zone, 0)
        self.v.place.pop(who, None)
        p.scene, p.epoch = scene, self.next()
        if p.press and p.press[1] == "near":
            self.release(who)
        self.tell(who)

    # -- ce que dirait la zone -----------------------------------------------------------------------
    def move(self, rows, sees):
        spots = []
        for who, spot in rows.items():
            p = self.people[who]
            if p.scene:
                self.v.place[who] = (p.scene, *spot)
                spots.append({"epoch": p.epoch, "x": spot[0], "y": spot[1], "z": spot[2]})
        for i in range(0, len(spots), 56):
            self.say("post", 1, C.encode("post_up", "spots", {"sees": sees, "rows": spots[i:i + 56]}))

    def fence(self, walls):
        """Ce que la zone répondra quand le relais demandera combien de murs séparent deux personnes."""
        epochs = {who: p.epoch for who, p in self.people.items()}
        for pair, n in walls.items():
            a, b = sorted(epochs[who] for who in pair)
            if (a, b) not in self.fenced:
                self.fenced.add((a, b))
                self.say("walls", a, b, n)

    # -- ce que dirait son jeu -----------------------------------------------------------------------
    def press(self, who, mode, channel):
        p = self.people[who]
        self.release(who)
        try:
            self.do(self.v.talk, who, mode, channel)
            p.press, why = (mode, channel), "free"
        except Refused as e:
            why = HELD[str(e)]
        if self.r.random() < .5:                   # la touche prévient avant le premier mot : rien n'y change, ni le droit, ni qui entend
            self.say("talk", p.seat, C.encode("talk_up", "sound", {"at": (p.at + 1) % 65536, "channel": channel, "mode": mode, "end": False, "opus": b"", "before": b""}))
        self.slice(who, mode, channel)
        return why

    def release(self, who):
        p = self.people[who]
        if p.press:
            self.slice(who, *p.press, end=True)
            p.press = None
        self.do(self.v.hush, who)

    def slice(self, who, mode, channel, end=False):
        p = self.people[who]
        p.at = (p.at + 1) % 65536
        self.say("talk", p.seat, C.encode("talk_up", "sound", {"at": p.at, "channel": channel, "mode": mode, "end": end, "opus": OPUS, "before": b""}))

    def hold(self):
        for who, p in self.people.items():
            if p.press:
                self.slice(who, *p.press)

    # -- le temps, puis la comparaison ---------------------------------------------------------------
    def wait(self, ms):
        while ms > 0:
            step = min(ms, 200)
            self.t += step
            ms -= step
            self.clock()
            for who, p in self.people.items():     # un cri trop long se relâche : tenir la touche n'en commence pas un autre
                talk = self.v.talking.get(who)
                if p.press and p.press[0] == "shout" and talk and talk[0] == "shout" and self.g.world.now - talk[1] > 5 / 3600:
                    self.release(who)
            self.hold()

    def compare(self, held):
        """Tous les changements de ce pas sont dits : une tournée, les murs, une autre tournée.

        Rien ne doit expirer pendant ces 25 millisecondes : le relais juge une tranche quand elle arrive, Python quand il répond."""
        soon = lambda: [h * HOUR - self.t - AHEAD for h in (*self.v.silenced.values(), *self.g.truces.open.values(), *(at + 5 / 3600 for mode, at in self.v.talking.values() if mode == "shout"))]
        while any(-1 <= ms <= 26 for ms in soon()):
            self.wait(30)
        self.hold()
        self.g.world.now = (self.t + 25 + AHEAD) / HOUR
        listeners = [who for who in self.people if self.v.on.get(who)]
        rows = {who: {s: (self.v.channel.get(s, "near"), g) for s, g in mix} for who, mix in self.v.mixes(listeners).items()}
        for _ in range(2):
            self.t += 12
            self.say("tick")
        self.t += 1
        self.say("mix")
        self.want.append((rows, held))
        self.clock()


def world(seed):
    """Onze personnes : assez peu pour que chaque voix compte, et tout ce qui peut changer change."""
    m, wall = Match(seed, 11, 7), {}
    r, v, tr = m.r, m.v, m.g.truces
    v.walls = lambda a, b: wall[frozenset((a, b))]
    names = list(m.people)
    for i, a in enumerate(names):
        for b in names[:i]:
            wall[frozenset((a, b))] = r.choice((0, 0, 0, 1, 1, 2, 4))
    m.fence(wall)
    spot = lambda: (r.randrange(-80, 80) / 8, r.randrange(-80, 80) / 8, r.choice((0, 0, r.randrange(0, 60) / 8)))
    m.move({who: spot() for who in names}, True)
    for _ in range(90):
        held = {}
        for _ in range(r.randrange(1, 5)):
            who, other = r.sample(names, 2)
            now, act = m.g.world.now, r.randrange(12)
            if act < 2 and other in m.folk(who):
                continue
            if act == 0:
                m.do(v.set_mute, who, other, r.random() < .4)
            elif act == 1:
                m.do(v.set_block, who, other, r.random() < .3)
            elif act == 2:
                tr.set_party(who, r.choice((None, 5, 5, 6)))
            elif act == 3:
                m.g.guilds.of.pop(who, None)
                m.g.guilds.of.update({who: g for g in (r.choice(("", "g1", "g1", "g2")),) if g})
            elif act == 4:
                scope = r.choice(("party", "guild"))
                tr.open.pop((who, scope), None)
                if r.random() < .7:
                    tr.open[who, scope] = now + r.randrange(-900, 3000) / HOUR
            elif act == 5:
                m.do(v.set_voice, who, True, r.random() < .5)
            elif act == 6:
                v.silenced[v.account(who)] = now + r.randrange(0, 2000) / HOUR
            elif act == 7:
                m.travel(who, r.choice(ZONES), r.choice((0, 1, 1, 1, 1, 2)))
                continue
            elif act == 8:
                m.people[who].open = opened(v.r, r.choice((None, 9, 14, 15, 40, 40, 40)), r.choice(((), ("party",), ("party", "guild"), CHANNELS)))
            else:
                continue
            for x in m.folk(who):
                m.tell(x)
        m.fence(wall)
        for who in names:                          # un canal quitté ou fermé arrête la phrase ; le relais le fait, la touche reste tenue
            p = m.people[who]
            if p.press and (p.press[1] not in p.open or p.press[1] != "near" and v.circle(who, p.press[1]) is None):
                m.release(who)
        m.move({who: spot() for who in names if r.random() < .8 or who not in v.place}, True)
        for who in r.sample(names, 4):
            if r.random() < .35:
                m.release(who)
            else:
                held[who] = m.press(who, r.choice(("whisper", "speech", "speech", "shout")), r.choice(("near", "near", "near", "party", "guild")))
        m.compare(held)
        gap = r.choice((30, 90, 210, 700, 2300, 9000))
        m.wait(gap + r.randrange(7))
        m.move({who: v.place[who][1:] for who in names if who in v.place}, True)
    return m


def crowd(seed):
    """Cinquante personnes serrées : douze voix au plus, et celles qu'on entend déjà gardent un peu d'avance.

    Une guilde bavarde en fait partie : ses voix et celles du groupe laissent quatre places à celles d'autour."""
    m = Match(seed, 50, 40)
    r, v, names = m.r, m.v, list(m.people)
    for who in names[:8]:
        m.g.truces.set_party(who, 5)
    for who in names[:22]:
        m.g.guilds.of[who] = "g1"
    for who in names:
        v.blocked[v.account(who)] = frozenset(r.sample([x for x in names if x not in m.folk(who)], 2))
    for who in names:
        m.tell(who)
    at = {who: [r.uniform(-9, 9), r.uniform(-9, 9), 0.0] for who in names}
    m.move(at, False)
    m.wait(40)
    for i, who in enumerate(names):
        m.press(who, r.choice(("whisper", "speech", "speech")), "party" if 0 < i < 5 else "guild" if 5 <= i < 18 else "near")
        m.wait(12)                                 # chacun commence à son heure : l'ordre des voix en dépend, des deux côtés
        m.say("tick")
        v.mixes(names)
    for _ in range(40):
        m.wait(210)
        m.say("tick")
        for spot in at.values():                   # des pas courts : les voix voisines échangent souvent leur rang
            for k in (0, 1):
                spot[k] = struct.unpack("f", struct.pack("f", max(-9, min(9, spot[k] + r.uniform(-.5, .5)))))[0]
        m.move(at, False)
        m.compare({})
    return m


@unittest.skipUnless(REPLAY.exists(), "le relais n’est pas construit : cargo build --examples")
class ParityTest(unittest.TestCase):
    def replay(self, matches):
        lines = "\n".join(line for m in matches for line in m.lines) + "\n"
        run = subprocess.run([REPLAY], input=lines, capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        rows = [json.loads(line) for line in run.stdout.splitlines()]
        wants = [(n, step, *want) for n, m in enumerate(matches) for step, want in enumerate(m.want)]
        self.assertEqual(len(rows), len(wants))
        seen = Counter()
        for got, (n, step, want, held) in zip(rows, wants):
            for who, mix in want.items():
                here = {s: (channel, gain) for s, channel, gain in got[who]["mix"]}
                self.assertEqual({s: c for s, (c, _) in here.items()}, {s: c for s, (c, _) in mix.items()}, (n, step, who))
                for s, (channel, gain) in mix.items():
                    self.assertAlmostEqual(here[s][1], gain, delta=1.0001e-4, msg=(n, step, who, s))
                    seen[channel] += 1
                seen["pleine"] += len(mix) == 12
                seen["bavarde"] += sum(c != "near" for c, _ in mix.values()) == 8 and len(mix) == 12
            for who, why in held.items():
                self.assertEqual(got[who]["held"], why, (n, step, who))
                seen[why] += 1
        return seen

    def test_the_same_world(self):
        seen = self.replay([world(seed) for seed in range(100)])
        self.assertGreater(seen["near"], 10_000)
        for why in ("party", "guild", "free", "place", "breath", "silenced", "nowhere", "closed", "alone"):
            self.assertGreater(seen[why], 100, why)

    def test_the_same_crowd(self):
        seen = self.replay([crowd(100 + seed) for seed in range(10)])
        self.assertGreater(seen["pleine"], 10_000, "la foule doit dépasser douze voix")
        self.assertGreater(seen["bavarde"], 5_000, "groupe et guilde doivent remplir leurs huit places")


if __name__ == "__main__":
    unittest.main()
