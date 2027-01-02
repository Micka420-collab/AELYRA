"""Le relais vocal face à une foule : ce qu'il coûte, et ce qu'il fait attendre.

    python3 -m tests.voice.load [scène…]          sans rien, toutes les scènes, l'une après l'autre

Ce fichier joue le Royaume : il donne à chacun sa place. `server/crates/voiced/examples/foule.rs` joue les jeux et les serveurs de
zone, avec de vrais paquets scellés, un port par personne. Le vrai relais tourne à part : son processeur et sa mémoire se lisent
dans /proc, son débit et ses refus dans ses propres mesures.

Tout tient sur une seule machine. Les retards sont donc ceux du relais et du système, sans Internet ; la foule prend elle aussi sa
part de processeur. Les personnes ne bougent pas et parlent sans s'arrêter : c'est plus dur que la vie.

Une chose à construire avant : `cargo build --release --locked -p aelyra-voiced --bins --examples`, dans `server/`.
"""
from base64 import b64encode
from hashlib import sha1
import json
import os
from pathlib import Path
from resource import RLIMIT_NOFILE, getrlimit, setrlimit
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from urllib.request import urlopen

from server.ledger.link import REALM, SERVICE, prove
from server.wire import Contract
from tests.server.rig import ROOT, free_port
from tests.server.test_link import GUID, frame

C, HEAR_MAX, REACH, CROWD = Contract(), 12, 16, 100      # CROWD : ce que tient un lieu, design/data/network.json, layers.hard
BIN = Path(os.environ.get("AELYRA_BIN", ROOT / "server" / "target" / "release"))      # une mesure du programme livré, pas de celui des essais
TICK = os.sysconf("SC_CLK_TCK")


class Realm(threading.Thread):
    """Un Royaume qui ne sait que saluer le relais, lui donner des places, et rester en vie."""

    def __init__(self, key):
        super().__init__(daemon=True)
        self.door, self.key, self.ready, self.lock = socket.create_server(("127.0.0.1", 0)), key, threading.Event(), threading.Lock()
        self.port = self.door.getsockname()[1]
        self.start()

    def take(self, n):
        while len(self.buf) < n:
            data = self.sock.recv(1 << 16)
            if not data:
                raise ConnectionError("le relais a raccroché")
            self.buf += data
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def hear(self, group):
        size = self.take(2)[1] & 127
        size = int.from_bytes(self.take(2), "big") if size == 126 else size
        mask = self.take(4)
        return C.decode(group, bytes(b ^ mask[i % 4] for i, b in enumerate(self.take(size))))

    def say(self, group, name, **fields):
        with self.lock:
            self.sock.sendall(frame(C.encode(group, name, fields)))

    def run(self):
        with self.door:
            self.sock, _ = self.door.accept()
        with self.sock:
            self.talk()

    def talk(self):
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.buf = b""
        while b"\r\n\r\n" not in self.buf:
            self.buf += self.sock.recv(4096)
        head, _, self.buf = self.buf.partition(b"\r\n\r\n")
        asked = next(line.split(b": ")[1] for line in head.split(b"\r\n") if line.lower().startswith(b"sec-websocket-key"))
        self.sock.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: "
                          + b64encode(sha1(asked + GUID).digest()) + b"\r\n\r\n")
        nonce = os.urandom(32)
        self.say("gate", "challenge", nonce=nonce)
        _, proof = self.hear("gate")
        assert proof["role"] == "voice" and proof["mac"] == prove(self.key, SERVICE, 2, proof["id"], nonce, proof["nonce"])
        self.say("gate", "accept", mac=prove(self.key, REALM, 2, proof["id"], nonce, proof["nonce"]))
        self.say("voice_down", "hello", contract=C.hash, server_ms=int(time.time() * 1000), proof=os.urandom(32))
        assert self.hear("voice_up")[0] == "here"
        self.ready.set()
        try:
            while True:
                name, beat = self.hear("voice_up")
                if name == "beat":
                    self.say("voice_down", "beat", n=beat["n"], server_ms=int(time.time() * 1000))
        except OSError:
            pass


def person(realm, n, x, y, talks, channel, party, zone="star_ridge"):
    """Une place chez le Royaume, et la même pour la foule. Chaque lieu a cent personnes au plus, et son serveur de zone."""
    row, post = {"seat": 1000 + n, "key": os.urandom(32), "epoch": 1 + n}, n // CROWD
    realm.say("voice_down", "person", **row, who="c:%d" % n, account=n, open={"near": True, "party": True, "guild": True}, foes=False, silent_ms=0, post=post + 1,
              ties={"party": party, "leads": False, "guild": "", "party_open_ms": 0, "guild_open_ms": 0, "voice": True}, scene=1 + post, zone=zone,
              muted=[], blocked=[])
    return {**row, "key": row["key"].hex(), "post": post, "x": x, "y": y, "talks": talks, "channel": channel}


def gathered(people, talkers):
    """Tout le monde tient sur une place de dix mètres : chacun est à portée de tous."""
    side = int(people ** .5) + 1
    return [(n % side * 10 / side, n // side * 10 / side, n * talkers % people < talkers, "near", 0) for n in range(people)]


def groups(people, size, talkers, channel):
    """Des groupes de `size`, à cent mètres les uns des autres. `talkers` y parlent à la fois."""
    return [(n // size % 30 * 100 + n % size, n // size // 30 * 100, n % size < talkers, channel, 1 + n // size) for n in range(people)]


SCENES = {
    # nom : (ce que c'est, personnes, faux paquets par seconde)
    "place": ("100 personnes sur une place, 20 parlent à la fois", lambda: gathered(100, 20), 0),
    "groupes-100": ("100 personnes par groupes de 5, une sur cinq parle", lambda: groups(100, 5, 1, "party"), 0),
    "groupes-200": ("200 personnes par groupes de 5, une sur cinq parle", lambda: groups(200, 5, 1, "party"), 0),
    "groupes-500": ("500 personnes par groupes de 5, une sur cinq parle", lambda: groups(500, 5, 1, "party"), 0),
    "ville-500": ("500 personnes par cercles de 10, deux sur dix parlent autour d'elles", lambda: groups(500, 10, 2, "near"), 0),
    "monde-2000": ("2 000 personnes par cercles de 10 dans vingt lieux, deux sur dix parlent autour d'elles", lambda: groups(2000, 10, 2, "near"), 0),
    "attaque": ("200 personnes par groupes de 5, et 20 000 faux paquets par seconde", lambda: groups(200, 5, 1, "party"), 20000),
}


def voices(rows):
    """Combien de voix chacun doit entendre, d'après les règles : c'est ce qui dit s'il en manque."""
    count, talkers = 0, [(m, row) for m, row in enumerate(rows) if row[2]]
    for n, (x, y, _, channel, party) in enumerate(rows):
        near = sum(m != n and talks and other == channel and (party == p if channel == "party" else (x - a) ** 2 + (y - b) ** 2 < .9 * REACH ** 2)
                   for m, (a, b, talks, other, p) in talkers)
        count += min(near, HEAR_MAX)
    return count


def burnt(pid):
    """Secondes de processeur, puis mémoire occupée et la plus grande atteinte, en Mio."""
    fields = Path("/proc/%d/stat" % pid).read_text().rpartition(") ")[2].split()
    status = dict(line.split(":", 1) for line in Path("/proc/%d/status" % pid).read_text().splitlines() if ":" in line)
    return (int(fields[11]) + int(fields[12])) / TICK, int(status["VmRSS"].split()[0]) / 1024, int(status["VmHWM"].split()[0]) / 1024


def dropped():
    """Paquets que le noyau a jetés faute de place, pour toute la machine."""
    names, values = (line.split()[1:] for line in Path("/proc/net/snmp").read_text().splitlines() if line.startswith("Udp:"))
    row = dict(zip(names, map(int, values)))
    return row["RcvbufErrors"] + row["SndbufErrors"]


def play(name, seconds=11):
    what, scene, junk = SCENES[name]
    rows = scene()
    with tempfile.TemporaryDirectory(prefix="aelyra-foule-") as d:
        d, key = Path(d), os.urandom(32)
        realm, relay, watch = Realm(key), free_port(), free_port()
        (d / "keys").mkdir()
        (d / "keys" / "voice-voix.key").touch(0o600)
        (d / "keys" / "voice-voix.key").write_text(key.hex())
        here = "127.0.0.1:%d"
        (d / "voix.json").write_text(json.dumps({"realm": here % realm.port, "name": "localhost", "id": "voix", "keys": "keys", "listen": here % relay,
                                                 "design": str(ROOT / "design" / "data"), "address": here % relay, "admin": here % watch}), "utf-8")

        def measures():
            with urlopen("http://%s/mesures" % (here % watch), timeout=5) as page:
                lines = (line.rpartition(" ") for line in page.read().decode().splitlines() if line[0] != "#")
            return {key.removeprefix("aelyra_voice_"): float(value) for key, _, value in lines}

        with open(d / "voix.log", "w") as log, subprocess.Popen([BIN / "aelyra-voiced", d / "voix.json"], stderr=log) as daemon:
            crowd = None
            try:
                assert realm.ready.wait(10), (d / "voix.log").read_text()
                time.sleep(.3)
                empty = burnt(daemon.pid)[1]
                posts = [{"seat": 1 + n, "key": os.urandom(32)} for n in range((len(rows) + CROWD - 1) // CROWD)]
                for post in posts:
                    realm.say("voice_down", "post", **post)
                people = [person(realm, n, *row) for n, row in enumerate(rows)]
                crowd = subprocess.Popen([BIN / "examples" / "foule"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
                crowd.stdin.write(json.dumps({"relay": here % relay, "seconds": seconds, "junk": junk, "people": people,
                                              "posts": [{"seat": p["seat"], "key": p["key"].hex()} for p in posts]}))
                crowd.stdin.close()
                assert crowd.stdout.readline(), "la foule n'est pas entrée"
                time.sleep(1.8)                                       # la zone a parlé, les voix ont commencé
                before, start, lost = burnt(daemon.pid), time.monotonic(), dropped()
                first = measures()
                time.sleep(seconds - 1.8)
                after, last, wall = burnt(daemon.pid), measures(), time.monotonic() - start
                lost = dropped() - lost
                out = json.loads(crowd.stdout.readline())
                assert crowd.wait(10) == 0
                crowd.stdout.close()
            finally:
                if crowd and crowd.poll() is None:
                    crowd.kill()
                daemon.terminate()
                daemon.wait(5)
                realm.join(5)
    rate = {key: (last[key] - first[key]) / wall for key in last}
    want = voices(rows) * 50 * (seconds - 1)
    return {
        "scene": what, "people": len(rows), "talking": sum(r[2] for r in rows), "voices": round(voices(rows) / len(rows), 2), "cpu": (after[0] - before[0]) / wall,
        "memory_mib": round(after[1], 1), "empty_mib": round(empty, 1), "up_mbit_s": rate["bytes_out"] * 8 / 1e6 + rate["packets_out"] * 28 * 8 / 1e6,
        "down_mbit_s": rate["bytes_in"] * 8 / 1e6 + rate["packets_in"] * 28 * 8 / 1e6, "packets_out_s": rate["packets_out"], "packets_in_s": rate["packets_in"],
        "missing": 1 - out["clips"] / want, "unsent": last["unsent"], "kernel_lost": lost,
        "refused_s": round(sum(v for key, v in rate.items() if key.startswith("refused"))), **out,
    }


def main():
    hard = getrlimit(RLIMIT_NOFILE)[1]
    setrlimit(RLIMIT_NOFILE, (min(hard, 1 << 14), hard))              # un port par personne
    for name in sys.argv[1:] or SCENES:
        r = play(name)
        print("%s\n  processeur %.1f %% d'un cœur, mémoire %.1f Mio (%.1f à vide)\n  envoie %.1f Mb/s et %.0f paquets/s, reçoit %.1f Mb/s et %.0f paquets/s ; "
              "%.1f voix par personne\n  retard ajouté : %.1f ms une fois sur deux, %.1f ms au plus 99 fois sur 100, %.1f ms au pire ; voix perdues %.3f %%, "
              "%d paquets non pris, %d jetés par le système, %d refusés par seconde" % (
                  r["scene"], r["cpu"] * 100, r["memory_mib"], r["empty_mib"], r["up_mbit_s"], r["packets_out_s"], r["down_mbit_s"], r["packets_in_s"], r["voices"],
                  r["p50_ms"], r["p99_ms"], r["worst_ms"], r["missing"] * 100, r["unsent"], r["kernel_lost"], r["refused_s"]), flush=True)
        if os.environ.get("AELYRA_KEEP"):
            print("  " + json.dumps(r, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
