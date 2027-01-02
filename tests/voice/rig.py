"""Le banc de `tests/server`, avec la voix : le vrai relais, et de vrais joueurs de voix.

`AELYRA_VOICE` donne le joueur de voix construit par `make -C native/voice`, sinon `native/voice/build/voice_client`.
Le reste vient de `tests/server/rig.py`.
"""
from collections import deque
import json
import os
from pathlib import Path
import subprocess
import threading
import time

from tests.server import rig
from tests.server.rig import BIN, ROOT, ZONE, free_port

CLIENT = Path(os.environ.get("AELYRA_VOICE", ROOT / "native" / "voice" / "build" / "voice_client"))
MISSING = [str(p) for p in (BIN / "aelyra-realmd", BIN / "aelyra-voiced", ZONE, CLIENT) if not p.exists()]
assert not MISSING or "AELYRA_VOICE" not in os.environ, "programmes annoncés mais absents : " + ", ".join(MISSING)    # jamais un essai sauté en silence
ALL = "near,party,guild"


def now():
    """L'heure des joueurs de voix : celle de la machine, en millisecondes."""
    return time.monotonic() * 1000


class Rig(rig.Rig):
    def add_zone(self, name="z1", walls=(), **how):
        """`walls` : la place, sur x, de murs droits en travers de la carte."""
        super().add_zone(name, **how)
        path = self.how[name][1]
        path.write_text(json.dumps({**json.loads(path.read_text("utf-8")), "walls": list(walls)}), "utf-8")

    def add_voice(self, name="voix"):
        self.realmd("cle", self.keys / ("voice-%s.key" % name))
        self.relay, self.watch = free_port(), free_port()
        here = "127.0.0.1:%d"
        path = self.write(name + ".json", {"realm": here % self.services, "name": "localhost", "id": name, "keys": "keys", "design": str(self.design),
                                           "listen": here % self.relay, "address": here % self.relay, "admin": here % self.watch})
        self.how[name] = [BIN / "aelyra-voiced", path]

    def permit(self, n, channels=ALL, hours=12):
        """Ce que signera un jour le service des comptes : les canaux ouverts à ce compte, jamais son âge."""
        return bytes.fromhex(self.realmd("permis", self.dir / "issuer.key", "compte-%d" % n, channels, hours))

    def voice_page(self, path):
        """Santé ou mesures du relais."""
        admin, self.admin = self.admin, self.watch
        try:
            return self.http(path)
        finally:
            self.admin = admin

    def voice_measures(self):
        rows = (line.rpartition(" ") for line in self.voice_page("/mesures").splitlines() if line and line[0] != "#")
        return {name: float(value) for name, _, value in rows}

    def talker(self, player=None, n=1, **how):
        t = Talker(**how)
        if player:
            t.open(self.seat(player, n))
        return t

    def seat(self, player, n, channels=ALL):
        """La personne ouvre sa voix : le réglage au grand livre, puis son permis au Royaume. Rend sa place chez le relais."""
        ok, _, why = player.act("voice.set", True, False)
        assert ok, why
        player.send("voice", permit=self.permit(n, channels))
        return player.hear("voice")


class Talker:
    """Un joueur de voix : le code du jeu (native/voice), un micro de synthèse, et un casque qui compte ce qu'il entend."""

    def __init__(self, hertz=120, seek=(), network=None, wav=None, record=None):
        self.p = subprocess.Popen([CLIENT], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.states, self.sounds, self.errors, self.hertz = deque(maxlen=20000), [], [], hertz
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        self.say("voice", hertz=hertz, size=.15)
        if seek:
            self.say("seek", hertz=list(seek))
        if network:
            self.say("network", **network)
        if wav:
            self.say("wav", path=str(wav))
        if record:
            self.say("record", path=str(record))

    def _read(self):
        for line in self.p.stdout:
            row = json.loads(line)
            {"state": self.states, "sound": self.sounds}.get(row["kind"], self.errors).append(row)

    def say(self, do, **fields):
        self.p.stdin.write(json.dumps({"do": do, **fields}) + "\n")
        self.p.stdin.flush()

    def open(self, seat):
        self.say("open", seat=seat["seat"], key=seat["key"].hex(), address=seat["address"], port=seat["port"])
        self.until(lambda s: s["link"] == "ready")

    def press(self, channel="near", mode="speech", held=True):
        self.say("press", channel=channel, mode=mode, held=held)

    @property
    def state(self):
        return self.states[-1]

    def until(self, what, seconds=10):
        """Le premier état qui convient, à partir de maintenant."""
        end, start = time.monotonic() + seconds, now()
        while True:
            assert not self.errors, self.errors
            assert self.p.poll() is None, "le joueur de voix s'est arrêté"
            for s in reversed(self.states.copy()):
                if s["at"] < start - 100:
                    break
                if what(s):
                    return s
            assert time.monotonic() < end, "jamais vu : %r" % (self.states and self.states[-1])
            time.sleep(.02)

    def fresh(self, seconds=.5):
        """Un état mesuré après ce délai : le casque a oublié ce qu'il entendait avant."""
        time.sleep(seconds)
        start = now()
        return self.until(lambda s: s["at"] >= start)

    def speaker(self, who, state=None):
        return next((s for s in (state or self.state)["speakers"] if s["who"] == who), None)

    def talking(self, state=None):
        """Qui parle en ce moment dans son casque."""
        return {s["who"] for s in (state or self.state)["speakers"] if s["talking"]}

    def close(self):
        if self.p.poll() is None:
            self.say("quit")
        code = self.p.wait(10)
        self.reader.join(5)
        for pipe in (self.p.stdin, self.p.stdout):
            pipe.close()
        return code
