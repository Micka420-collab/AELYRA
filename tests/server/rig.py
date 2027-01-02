"""Les vrais programmes, démarrés dans un dossier temporaire et reliés entre eux sur la machine elle-même.

Chaque programme peut être tué net (`kill`) puis relancé (`start`) : c'est ce qui arrive un jour en production.
`AELYRA_BIN` donne le dossier des programmes Rust déjà construits, sinon `server/target/debug` ; `AELYRA_ZONE` donne l'hôte
de zone d'essai, sinon `native/host/build/zone_host`.
"""
from collections import deque
from contextlib import suppress
import hmac
import itertools
import json
import math
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

from server.ledger.link import Lost, Socket
from server.wire import Contract
from tools.world.ronde import Ronde

ROOT = Path(__file__).resolve().parents[2]
BIN = Path(os.environ.get("AELYRA_BIN", ROOT / "server" / "target" / "debug"))
ZONE = Path(os.environ.get("AELYRA_ZONE", ROOT / "native" / "host" / "build" / "zone_host"))
C, PLAY = Contract(), Contract(ROOT / "tests" / "net" / "play.json")


class Refused(AssertionError):
    """Ce ticket ne vaut rien ici, ou ne vaut plus rien."""


def name(n):
    """Un pseudo par joueur, que personne ne confondra avec un autre."""
    n = n * 40503 % 65536
    return "".join("ba ce du fo ga he ju ko me na pe ru sa to va ze".split()[n >> 4 * i & 15] for i in range(4)).capitalize()


PORTS = itertools.count(20000 + os.getpid() % 250 * 50)      # sous la plage où le système pioche : deux essais lancés ensemble ne se volent rien


def free_port():
    """Un port libre en TCP et en UDP, et que rien d'autre ne prendra avant que le programme ne l'ouvre."""
    for port in PORTS:
        with suppress(OSError), socket.create_server(("127.0.0.1", port)), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.bind(("127.0.0.1", port))
            return port


class Cable(threading.Thread):
    """Un fil entre deux programmes, que l'essai peut couper sans tuer personne. Coupé, il se tait : rien ne se ferme, rien n'arrive."""

    def __init__(self, port):
        super().__init__(daemon=True)
        self.to, self.whole, self.door = port, True, socket.create_server(("127.0.0.1", 0))
        self.port = self.door.getsockname()[1]
        self.start()

    def run(self):
        with suppress(OSError):
            while True:
                near, _ = self.door.accept()
                far = None
                while far is None:
                    with suppress(ConnectionRefusedError):
                        far = socket.create_connection(("127.0.0.1", self.to))
                for a, b in ((near, far), (far, near)):
                    threading.Thread(target=self.carry, args=(a, b), daemon=True).start()

    def carry(self, a, b):
        with suppress(OSError):
            while data := a.recv(1 << 16):
                while not self.whole:
                    time.sleep(.005)
                b.sendall(data)
        while not self.whole:
            time.sleep(.005)
        for s in (a, b):
            with suppress(OSError):
                s.shutdown(socket.SHUT_RDWR)
            s.close()


class Rig:
    def __init__(self, design=ROOT / "design" / "data", change=(), hands_in=None):
        """`change` : remplacements dans network.json, pour raccourcir un délai le temps d'un essai.
        `hands_in` : Ostrelle et Cindre se tendront la main dans ce nombre de secondes, le reste de la Ronde ne change pas."""
        self.dir = Path(tempfile.mkdtemp(prefix="aelyra-banc-"))
        self.keys = self.dir / "keys"
        self.keys.mkdir(mode=0o700)
        self.design = design
        if change or hands_in is not None:
            self.design = self.dir / "design"
            shutil.copytree(design, self.design)
            text = (design / "network.json").read_text("utf-8")
            for old, new in change:
                assert text.count(old) == 1, old
                text = text.replace(old, new)
            (self.design / "network.json").write_text(text, "utf-8")
        if hands_in is not None:
            path = self.design / "world" / "ronde.json"
            ronde, now = json.loads(path.read_text("utf-8")), time.time()
            ronde["clock"]["start_offset_min"] = 0
            ronde["clock"]["start_offset_min"] = (Ronde(ronde).next_meeting("city_ostrelle", "city_cindre", now + 3600).start - now - hands_in) / 60
            path.write_text(json.dumps(ronde), "utf-8")
        self.running, self.how, self.passports, self.cables = {}, {}, {}, {}
        self.players, self.services, self.admin = (free_port() for _ in range(3))
        self.realmd("emetteur", self.dir / "issuer.key", self.dir / "passports.pub")
        here = "127.0.0.1:%d"
        self.write("realm.json", {"design": str(self.design), "data": "data", "keys": "keys", "passports": "passports.pub", "admin": here % self.admin,
                                  "players": {"address": here % self.players}, "services": {"address": here % self.services}})
        self.how["realm"] = [BIN / "aelyra-realmd", self.dir / "realm.json"]

    def realmd(self, *args):
        return subprocess.run([BIN / "aelyra-realmd", *map(str, args)], check=True, capture_output=True, text=True, timeout=20).stdout.strip()

    def write(self, name, settings):
        (self.dir / name).write_text(json.dumps(settings), "utf-8")
        return self.dir / name

    def add_ledger(self, name="livre", program="server.ledger", apart=False, args=()):
        """`apart` : avec son propre dossier de clés, comme sur une autre machine. Un seul grand livre tourne par dossier."""
        key, keys = self.keys / ("ledger-%s.key" % name), "keys"
        self.realmd("cle", key)
        if apart:
            keys += "-" + name
            (self.dir / keys).mkdir(mode=0o700)
            shutil.copy(key, self.dir / keys)
        path = self.write(name + ".json", {"realm": "127.0.0.1:%d" % self.services, "id": name, "keys": keys, "design": str(self.design)})
        self.how[name] = [sys.executable, "-m", program, path, *args]

    def add_zone(self, name="z1", slots=8, regions=(), beasts=300, cable=False, sky=False, arsenal=True):
        """`sky` : la nuit tombe, et les bêtes y sont plus dures ; un essai n'en veut pas par surprise. `arsenal` : chacun reçoit
        l'arme de départ de chaque école."""
        self.realmd("cle", self.keys / ("zone-%s.key" % name))
        if cable:
            self.cables[name] = Cable(self.services)
        path = self.write(name + ".json", {"realm": self.cables[name].port if cable else self.services, "id": name, "keys": "keys", "design": str(self.design), "port": free_port(), "slots": slots,
                                           "regions": list(regions), "beasts": beasts, "sky": sky, "arsenal": arsenal})
        self.how[name] = [ZONE, path]

    # -- vie et mort d'un programme ----------------------------------------------------------
    def start(self, *names):
        for name in names:
            log = open(self.dir / (name + ".log"), "ab")
            self.running[name] = subprocess.Popen(list(map(str, self.how[name])), cwd=ROOT, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
            log.close()

    def kill(self, name):
        """Comme une coupure de courant : le programme n'a le temps de rien écrire."""
        p = self.running.pop(name)
        p.kill()
        p.wait(10)

    def stop(self, name):
        p = self.running.pop(name)
        p.terminate()
        return p.wait(30)

    def close(self):
        for cable in self.cables.values():
            cable.door.close()
        for name in list(self.running):
            with suppress(Exception):
                self.kill(name)
        if not os.environ.get("AELYRA_KEEP"):      # garder les journaux d'un essai qui échoue
            shutil.rmtree(self.dir, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def log(self, name):
        with suppress(FileNotFoundError):
            return (self.dir / (name + ".log")).read_text("utf-8", "replace")
        return ""

    def rows(self, name, kind):
        """Les lignes de ce genre dans le journal d'un programme."""
        return [json.loads(line) for line in self.log(name).splitlines() if line.startswith("{") and '"%s"' % kind in line]

    def until(self, what, seconds=20):
        end = time.monotonic() + seconds
        while True:
            with suppress(OSError):
                value = what()
                if value:
                    return value
            for name, p in self.running.items():
                if p.poll() is not None:
                    raise AssertionError("%s s'est arrêté (%s) : %s" % (name, p.returncode, self.log(name)[-2000:]))
            if time.monotonic() > end:
                raise AssertionError("trop long : " + "\n".join("[%s] %s" % (n, self.log(n)[-1500:]) for n in self.how))
            time.sleep(.02)

    def http(self, path, order=None, token=None):
        """Une page de la porte d'administration, ou un ordre de l'équipe."""
        with socket.create_connection(("127.0.0.1", self.admin), 2) as s:
            head, body = "GET %s HTTP/1.1\r\n" % path, b""
            if order is not None:
                body = json.dumps(order).encode()
                head = "POST %s HTTP/1.1\r\nAuthorization: Bearer %s\r\nContent-Length: %d\r\n" % (path, token or (self.keys / "admin.key").read_text().strip(), len(body))
            s.sendall(head.encode() + b"Host: localhost\r\nConnection: close\r\n\r\n" + body)
            raw = b""
            while data := s.recv(65536):
                raw += data
        return raw.partition(b"\r\n\r\n")[2].decode()

    def health(self):
        return self.http("/sante").strip()

    def measures(self):
        """Les mesures du Royaume, lues comme Prometheus les lirait."""
        rows = (line.rpartition(" ") for line in self.http("/mesures").splitlines() if line and line[0] != "#")
        return {name: float(value) for name, _, value in rows}

    # -- joueurs -------------------------------------------------------------------------------
    def passport(self, n):
        if n not in self.passports:
            self.passports[n] = bytes.fromhex(self.realmd("passeport", self.dir / "issuer.key", "compte-%d" % n, "12"))
        return self.passports[n]

    def player(self, n=1):
        return self.until(lambda: Player(self.players, self.passport(n), n))


class Player:
    """Un joueur, côté Royaume seulement : ce que son jeu envoie et reçoit par la WebSocket."""

    def __init__(self, port, passport, number=1):
        self.port, self.passport, self.number, self.n, self.acts, self.game, self.who = port, passport, number, 0, {}, None, None
        self.open, self.pen = True, threading.Lock()
        self.connect()
        threading.Thread(target=self.beat, daemon=True).start()

    def beat(self):
        """Un jeu ouvert parle toujours au Royaume, même quand l'essai regarde ailleurs."""
        while self.open:
            time.sleep(10)
            with suppress(OSError, Lost):
                self.send("ping", t=0)

    def connect(self):
        """Comme le vrai jeu : dit qui il joue avant tout le reste, puis renvoie la même clé pour ce qui attendait une réponse."""
        self.line, self.seen = Socket("127.0.0.1", self.port, wait=10), deque(maxlen=5000)
        self.send("hello", contract=C.hash, passport=self.passport)
        self.me = self.hear("welcome")
        if self.game:
            self.send("enter", who=self.who)
        for key, act in self.acts.items():
            self.send("act", key=key, **act)

    def back(self, rig):
        """Après une coupure : le même passeport, dès que le Royaume répond."""
        self.line.close()
        rig.until(lambda: self.connect() or True)
        return self

    def send(self, name, **fields):
        with self.pen:
            self.line.send((C.encode("client_up", name, fields),))

    def read(self, until):
        """Range dans `seen` ce qui arrive avant cette heure."""
        self.line.sock.settimeout(max(.01, until - time.monotonic()))
        with suppress(TimeoutError):
            self.seen += [C.decode("client_down", raw) for raw in self.line.hear()]

    def take(self, *names, **want):
        """Le plus ancien message déjà reçu de l'un de ces genres, ou rien."""
        for i, (kind, m) in enumerate(self.seen):
            if kind in names and all(m[k] == v for k, v in want.items()):
                del self.seen[i]
                return kind, m
        return None

    def hear(self, name, seconds=20, **want):
        """Le prochain message de ce genre. Les autres restent dans `seen`."""
        end = time.monotonic() + seconds
        while not (found := self.take(name, **want)):
            if time.monotonic() > end:
                raise AssertionError("%s jamais reçu : %r" % (name, list(self.seen)[-5:]))
            self.read(end)
        return found[1]

    def born(self, school, voie):
        """Le personnage de ce compte, ou un nouveau s'il n'en a pas encore."""
        mine = self.ask("heroes")[1]["heroes"]
        if mine:
            return mine[0]["id"]
        ok, result, why = self.act("hero.create", name(self.number), school, voie, "")
        assert ok, why
        return result["hero"]["id"]

    def enter(self, seconds=30, school="blade", voie="kwang"):
        """Choisit son personnage, puis rejoint le serveur de zone avec le ticket reçu."""
        self.who = self.who or self.born(school, voie)
        self.send("enter", who=self.who)
        self.hear("playing", seconds, who=self.who)
        return self.follow(seconds)

    def follow(self, seconds=30):
        """Rejoint la dernière place donnée. Un ticket plus ancien ne vaut plus rien : la zone le refuse, et l'on attend le suivant."""
        end = time.monotonic() + seconds
        while True:
            seat = self.hear("seat", max(.1, end - time.monotonic()))
            while newer := self.take("seat"):
                seat = newer[1]
            try:
                self.game = Game(seat)
                break
            except Refused:
                if time.monotonic() > end:
                    raise
        self.hear("placed", seconds)
        return self.game

    def party(self, act, other):
        self.send("party", act=act, who=other)

    def travel(self, door, seconds=90):
        """Marche jusqu'à une porte et la passe. Rend la raison d'un refus, ou rien. Une créature qui s'accroche fait attendre, une
        région qui dormait aussi."""
        g, end = self.game, time.monotonic() + seconds
        at = next((d for d in g.at["doors"] if d["id"] == door), None)
        while True:
            if at:
                g.walk_to(at["x"], at["y"], 2)
            no = g.ask("door", door)
            if no is None:
                self.follow(30)
                return None
            if not (no[2] in ("Tu te bats encore.", "Encore un instant.") or "s’éveille" in no[2]) or time.monotonic() > end:
                return no[2]
            g.fight(.5, reach=6)

    def day(self):
        return (self.me["server_ms"] - self.me["opened_ms"]) // 86_400_000

    def fire(self, command, *args):
        """Envoie une demande sans attendre. Elle garde sa clé jusqu'à sa réponse, coupure ou non."""
        self.n += 1
        key = "%d:%x%s" % (self.day(), self.n, os.urandom(4).hex())
        self.acts[key] = {"command": command, "args": list(args)}
        self.send("act", key=key, **self.acts[key])
        return key

    def answers(self, keys, seconds=30):
        """Ces réponses, dans l'ordre. Comme le vrai jeu, renvoie la même clé quand le Royaume dit de recommencer."""
        end, due, got = time.monotonic() + seconds, {}, {}
        while len(got) < len(keys):
            while found := self.take("done", "again"):
                kind, m = found
                if kind == "done":
                    got[m["key"]] = (m["ok"], m["result"], m["why"])
                    self.acts.pop(m["key"], None)
                else:
                    due[m["key"]] = time.monotonic() + m["wait_ms"] / 1000
            for key in [k for k, at in due.items() if at <= time.monotonic()]:
                del due[key]
                if key in self.acts:
                    self.send("act", key=key, **self.acts[key])
            if len(got) < len(keys):
                assert time.monotonic() < end, "sans réponse : %r" % [k for k in keys if k not in got]
                self.read(min([end, *due.values()]))
        return [got[k] for k in keys]

    def act(self, command, *args):
        return self.answers([self.fire(command, *args)])[0]

    def ask(self, view, *args):
        self.n += 1
        self.send("ask", n=self.n, view=view, args=list(args))
        m = self.hear("answer", n=self.n)
        return m["ok"], m["result"], m["why"]

    def close(self):
        """Quitte le jeu : son serveur de zone d'abord, le Royaume ensuite."""
        self.open = False
        if self.game:
            self.game.close()
        self.line.close()


class Game:
    """Le même joueur, côté serveur de zone : son ticket, puis des datagrammes."""

    def __init__(self, seat):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.connect((seat["address"], seat["port"]))
        self.sock.settimeout(.25)
        self.seq, self.n, self.state, self.told, self.out, self.seat = 0, 0, None, {}, None, seat
        nonce = os.urandom(16)
        self.hello = PLAY.encode("play_up", "enter", {"ticket": seat["ticket"], "nonce": nonce,
                                                      "mac": hmac.digest(seat["key"], b"aelyra/1 partie." + seat["ticket"] + nonce, "sha256")})
        self.at, self.going = None, (0, 0, False)
        end = time.monotonic() + 10
        while self.at is None:
            if self.out is not None:
                raise Refused(self.out)
            assert time.monotonic() < end, "la zone ne répond pas"
            with suppress(OSError):
                self.sock.send(self.hello)
            self.pump()
        threading.Thread(target=self.beat, daemon=True).start()

    def beat(self):
        """Un jeu ouvert envoie toujours quelque chose, même quand l'essai regarde ailleurs."""
        while self.out is None and self.sock.fileno() >= 0:
            self.move(*self.going)
            time.sleep(.5)

    def pump(self):
        """Attend un datagramme, puis lit tous ceux qui sont déjà là."""
        with suppress(TimeoutError, ConnectionRefusedError):
            data = self.sock.recv(2048)
            self.sock.setblocking(False)
            with suppress(BlockingIOError, ConnectionRefusedError):
                while True:
                    self.read(data)
                    data = self.sock.recv(2048)
        self.sock.settimeout(.25)

    def read(self, data):
        kind, m = PLAY.decode("play_down", data)
        if kind == "state":
            self.state = m
        elif kind == "inside":
            self.at = m
        elif kind == "told":
            self.told[m["n"]] = (m["ok"], m["result"], m["why"])
        else:
            self.out = m["why"]

    def up(self, name, **fields):
        with suppress(OSError):                    # serveur mort, ou partie déjà quittée
            self.sock.send(PLAY.encode("play_up", name, {"token": self.at["token"], **fields}))

    def move(self, dx, dy, sprint=False):
        self.going = dx, dy, sprint
        self.seq += 1
        self.up("move", seq=self.seq, dx=dx, dy=dy, sprint=sprint)

    def walk_to(self, x, y, near=2.0, seconds=60):
        end = time.monotonic() + seconds
        while time.monotonic() < end and self.out is None:
            self.pump()
            if self.state:
                dx, dy = x - self.state["x"], y - self.state["y"]
                if math.hypot(dx, dy) <= near:
                    break
                self.move(dx, dy, math.hypot(dx, dy) > near + 4)
        self.move(0, 0)

    def ask(self, verb, *args, seconds=15):
        """La réponse de la zone, ou rien si la personne a changé de serveur entre-temps."""
        self.n += 1
        end = time.monotonic() + seconds
        while self.n not in self.told:
            if self.out is not None:
                return None
            assert time.monotonic() < end, "la zone ne répond pas à " + verb
            self.up("ask", n=self.n, verb=verb, args=list(args))
            self.pump()
        return self.told.pop(self.n)

    def fight(self, seconds=30, until=lambda g: False, reach=None):
        """S'approche de la créature la plus proche et frappe, jusqu'à la condition donnée. Avec `reach`, ne s'en prend qu'à celles
        qui sont plus près que cela, et ne va chercher personne."""
        end = time.monotonic() + seconds
        while time.monotonic() < end and self.out is None and not until(self):
            self.pump()
            if not self.state:
                continue
            if not self.state["hp"]:
                self.ask("rise")
                continue
            me = self.state
            foes = [b for b in me["seen"] if b["kin"] == "beast" and b["hp"] and (reach is None or math.hypot(b["x"] - me["x"], b["y"] - me["y"]) <= reach)]
            if not foes:
                self.move(*((1, .2) if reach is None else (0, 0)))
                continue
            foe = min(foes, key=lambda b: math.hypot(b["x"] - me["x"], b["y"] - me["y"]))
            dx, dy = foe["x"] - me["x"], foe["y"] - me["y"]
            self.move(*((dx, dy) if math.hypot(dx, dy) > 1.8 else (0, 0)))
            for slot in range(4):
                self.up("cast", slot=slot, target=foe["id"])

    def close(self, politely=True):
        if politely:
            self.up("bye")
        self.sock.close()
