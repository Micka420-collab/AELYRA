"""Les vrais programmes, démarrés dans un dossier temporaire et reliés entre eux sur la machine elle-même.

Chaque programme peut être tué net (`kill`) puis relancé (`start`) : c'est ce qui arrive un jour en production.
`AELYRA_BIN` donne le dossier des programmes Rust déjà construits, sinon `server/target/debug` ; `AELYRA_ZONE` donne l'hôte
de zone d'essai, sinon `native/host/build/zone_host` ; `AELYRA_RULES` donne les tables de son moteur de règles, quand il
vient d'une autre branche, sinon `design/data`.
"""
from contextlib import suppress
import hmac
import json
import math
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

from server.ledger.link import Socket
from server.wire import Contract

ROOT = Path(__file__).resolve().parents[2]
BIN = Path(os.environ.get("AELYRA_BIN", ROOT / "server" / "target" / "debug"))
ZONE = Path(os.environ.get("AELYRA_ZONE", ROOT / "native" / "host" / "build" / "zone_host"))
RULES = Path(os.environ.get("AELYRA_RULES", ROOT / "design" / "data"))
C, PLAY = Contract(), Contract(ROOT / "tests" / "net" / "play.json")


def free_port():
    with socket.create_server(("127.0.0.1", 0)) as s:
        return s.getsockname()[1]


class Rig:
    def __init__(self, design=ROOT / "design" / "data", change=()):
        """`change` : remplacements dans network.json, pour raccourcir un délai le temps d'un essai."""
        self.dir = Path(tempfile.mkdtemp(prefix="aelyra-banc-"))
        self.keys = self.dir / "keys"
        self.keys.mkdir(mode=0o700)
        self.design = design
        if change:
            self.design = self.dir / "design"
            shutil.copytree(design, self.design)
            text = (design / "network.json").read_text("utf-8")
            for old, new in change:
                assert text.count(old) == 1, old
                text = text.replace(old, new)
            (self.design / "network.json").write_text(text, "utf-8")
        self.running, self.how, self.passports = {}, {}, {}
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

    def add_ledger(self, name="livre"):
        self.realmd("cle", self.keys / ("ledger-%s.key" % name))
        path = self.write(name + ".json", {"realm": "127.0.0.1:%d" % self.services, "id": name, "keys": "keys", "design": str(self.design)})
        self.how[name] = [sys.executable, "-m", "server.ledger", path]

    def add_zone(self, name="z1", slots=8, regions=(), beasts=300, level=1):
        self.realmd("cle", self.keys / ("zone-%s.key" % name))
        path = self.write(name + ".json", {"realm": self.services, "id": name, "keys": "keys", "design": str(self.design), "rules": str(RULES), "port": free_port(), "slots": slots,
                                           "regions": list(regions), "beasts": beasts, "level": level})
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
        return p.wait(20)

    def close(self):
        for name in list(self.running):
            with suppress(Exception):
                self.kill(name)
        shutil.rmtree(self.dir, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def log(self, name):
        with suppress(FileNotFoundError):
            return (self.dir / (name + ".log")).read_text("utf-8", "replace")
        return ""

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

    def http(self, path):
        with socket.create_connection(("127.0.0.1", self.admin), 2) as s:
            s.sendall(b"GET " + path.encode() + b" HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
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
            self.passports[n] = bytes.fromhex(self.realmd("passeport", self.dir / "issuer.key", "compte %d" % n, "c:p%d" % n, "Joueur %d" % n, "12"))
        return self.passports[n]

    def player(self, n=1):
        return self.until(lambda: Player(self.players, self.passport(n)))


class Player:
    """Un joueur, côté Royaume seulement : ce que son jeu envoie et reçoit par la WebSocket."""

    def __init__(self, port, passport):
        self.line, self.seen, self.n = Socket("127.0.0.1", port, wait=10), [], 0
        self.send("hello", contract=C.hash, passport=passport)
        self.me = self.hear("welcome")

    def send(self, name, **fields):
        self.line.send((C.encode("client_up", name, fields),))

    def hear(self, name, seconds=20, **want):
        """Le prochain message de ce genre. Les autres restent dans `seen`."""
        end = time.monotonic() + seconds
        while True:
            for i, (kind, m) in enumerate(self.seen):
                if kind == name and all(m[k] == v for k, v in want.items()):
                    return self.seen.pop(i)[1]
            if time.monotonic() > end:
                raise AssertionError("%s jamais reçu : %r" % (name, self.seen[-5:]))
            self.line.sock.settimeout(max(.01, end - time.monotonic()))
            with suppress(TimeoutError):
                self.seen += [C.decode("client_down", raw) for raw in self.line.hear()]

    def enter(self, seconds=30, class_id="blade"):
        """Demande une place, puis rejoint le serveur de zone avec le ticket reçu."""
        self.send("enter")
        return self.follow(seconds, class_id)

    def follow(self, seconds=30, class_id="blade"):
        self.game = Game(self.hear("seat", seconds), class_id)
        self.hear("placed", seconds)
        return self.game

    def travel(self, door, seconds=30):
        """Marche jusqu'à une porte et la passe. Rend la raison d'un refus, ou rien."""
        g = self.game
        at = next((d for d in g.at["doors"] if d["id"] == door), None)
        if at:
            g.walk_to(at["x"], at["y"], 2)
        ok = g.ask("door", door)
        if ok is not None:
            return ok[2]
        self.follow(seconds)
        return None

    def day(self):
        return (self.me["server_ms"] - self.me["opened_ms"]) // 86_400_000

    def act(self, command, *args, key=None):
        """Comme le vrai jeu : la même clé tant qu'il n'y a pas de réponse, même quand le Royaume dit de recommencer."""
        self.n += 1
        key = key or "%d:%x%s" % (self.day(), self.n, os.urandom(4).hex())
        while True:
            self.send("act", key=key, command=command, args=list(args))
            while True:
                for i, (kind, m) in enumerate(self.seen):
                    if kind in ("done", "again") and m["key"] == key:
                        break
                else:
                    self.seen += [C.decode("client_down", raw) for raw in self.line.hear()]
                    continue
                kind, m = self.seen.pop(i)
                break
            if kind == "done":
                return m["ok"], m["result"], m["why"]
            time.sleep(m["wait_ms"] / 1000)

    def ask(self, view, *args):
        self.n += 1
        self.send("ask", n=self.n, view=view, args=list(args))
        m = self.hear("answer", n=self.n)
        return m["ok"], m["result"], m["why"]

    def close(self):
        self.line.close()


class Game:
    """Le même joueur, côté serveur de zone : son ticket, puis des datagrammes."""

    def __init__(self, seat, class_id="blade"):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.connect((seat["address"], seat["port"]))
        self.sock.settimeout(.25)
        self.seq, self.n, self.state, self.told, self.out, self.seat = 0, 0, None, {}, None, seat
        nonce = os.urandom(16)
        self.hello = PLAY.encode("play_up", "enter", {"ticket": seat["ticket"], "nonce": nonce, "class_id": class_id,
                                                      "mac": hmac.digest(seat["key"], b"aelyra/1 partie." + seat["ticket"] + nonce, "sha256")})
        self.at = None
        end = time.monotonic() + 10
        while self.at is None:
            assert time.monotonic() < end and self.out is None, self.out
            self.sock.send(self.hello)
            self.pump()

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
        with suppress(ConnectionRefusedError):
            self.sock.send(PLAY.encode("play_up", name, {"token": self.at["token"], **fields}))

    def move(self, dx, dy):
        self.seq += 1
        self.up("move", seq=self.seq, dx=dx, dy=dy, sprint=False)

    def walk_to(self, x, y, near=2.0, seconds=60):
        end = time.monotonic() + seconds
        while time.monotonic() < end and self.out is None:
            self.pump()
            if self.state:
                dx, dy = x - self.state["x"], y - self.state["y"]
                if math.hypot(dx, dy) <= near:
                    break
                self.move(dx, dy)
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

    def fight(self, seconds=30, until=lambda g: False):
        """S'approche de la créature la plus proche et frappe, jusqu'à la condition donnée."""
        end = time.monotonic() + seconds
        while time.monotonic() < end and self.out is None and not until(self):
            self.pump()
            if not self.state:
                continue
            if not self.state["hp"]:
                self.up("ask", n=0, verb="rise", args=[])
                continue
            me = self.state
            foes = [b for b in me["seen"] if b["kin"] == "beast" and b["hp"]]
            if not foes:
                self.move(1, .2)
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
