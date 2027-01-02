"""Le fil du grand livre, contre un faux Royaume qui ment, se tait ou découpe ses messages n'importe comment."""
from base64 import b64encode
from hashlib import sha1
import os
from pathlib import Path
import socket
import struct
import tempfile
import threading
import unittest

from server.ledger.link import MESSAGE, REALM, SERVICE, Lost, dial, prove, read_secret
from server.wire import Contract

C, KEY = Contract(), bytes(range(32))
GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def frame(body, first=0x82, mask=False):
    n = len(body)
    head = struct.pack("!BB", first, n) if n < 126 else struct.pack("!BBH", first, 126, n) if n < 1 << 16 else struct.pack("!BBQ", first, 127, n)
    return bytes((head[0], head[1] | (0x80 if mask else 0))) + head[2:] + (b"\0\0\0\0" if mask else b"") + body


class FakeRealm(threading.Thread):
    """Une seule connexion. `script(self)` joue la suite de la conversation."""

    def __init__(self, script, key=KEY, accept=None):
        super().__init__(daemon=True)
        self.door = socket.create_server(("127.0.0.1", 0))
        self.port, self.script, self.key, self.accept, self.heard, self.error = self.door.getsockname()[1], script, key, accept, [], None
        self.start()

    def run(self):
        try:
            self.sock, _ = self.door.accept()
            self.sock.settimeout(5)
            self.buf = b""
            while b"\r\n\r\n" not in self.buf:
                self.buf += self.sock.recv(4096)
            head, _, self.buf = self.buf.partition(b"\r\n\r\n")
            key = next(line.split(b": ")[1] for line in head.split(b"\r\n") if line.startswith(b"Sec-WebSocket-Key"))
            reply = self.accept or b64encode(sha1(key + GUID).digest())
            self.sock.sendall(b"HTTP/1.1 101 Switching Protocols\r\nupgrade: websocket\r\nConnection: Upgrade\r\nSec-Websocket-Accept: " + reply + b"\r\n\r\n")
            self.script(self)
        except OSError as e:
            self.error = e
        finally:
            self.sock.close()
            self.door.close()

    def take(self, n):
        while len(self.buf) < n:
            data = self.sock.recv(1 << 16)
            if not data:
                raise ConnectionError("fini")
            self.buf += data
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def hear(self):
        """Une trame du client. Elle doit être masquée."""
        first, size = self.take(2)
        assert size & 0x80, "un client masque toujours"
        size &= 127
        size = int.from_bytes(self.take(2 if size == 126 else 8), "big") if size > 125 else size
        mask = self.take(4)
        return first, bytes(b ^ mask[i % 4] for i, b in enumerate(self.take(size)))

    def greet(self, extra=b""):
        nonce = os.urandom(32)
        self.sock.sendall(frame(C.encode("gate", "challenge", {"nonce": nonce})))
        first, raw = self.hear()
        _, proof = C.decode("gate", raw)
        good = proof["mac"] == prove(KEY, SERVICE, 1, proof["id"], nonce, proof["nonce"]) and proof["role"] == "ledger" and first == 0x82
        assert good
        self.sock.sendall(frame(C.encode("gate", "accept", {"mac": prove(self.key, REALM, 1, proof["id"], nonce, proof["nonce"])})) + extra)


def call(realm, key=KEY):
    return dial(C, "127.0.0.1", realm.port, "livre", key, wait=5)


class Link(unittest.TestCase):
    def test_preuve_dans_les_deux_sens(self):
        clock = C.encode("ledger_down", "clock", {"server_ms": 5})
        realm = FakeRealm(lambda r: r.greet(frame(clock)))
        line, rows = call(realm)
        self.assertEqual(rows or line.hear(), [clock], "un message collé à la réponse n'est pas perdu")
        line.close()
        realm.join()

        def forged(r):
            r.greet()
        with self.assertRaisesRegex(Lost, "notre Royaume"):
            call(FakeRealm(forged, key=bytes(32)))

        def deaf(r):
            r.sock.sendall(frame(C.encode("gate", "challenge", {"nonce": bytes(32)})))
            r.hear()
        with self.assertRaises(Lost):
            call(FakeRealm(deaf))
        with self.assertRaisesRegex(Lost, "WebSocket"):
            call(FakeRealm(lambda r: None, accept=b"AAAA"))
        with self.assertRaises(Lost):
            dial(C, "192.0.2.1", 1, "livre", KEY)        # adresse extérieure sans certificat : refusée avant tout envoi

    def test_messages_decoupes_et_de_toutes_tailles(self):
        sizes = [0, 1, 125, 126, 127, 65535, 65536, 300_000]
        bodies = [os.urandom(n) for n in sizes]

        def script(r):
            r.greet()
            stream = b"".join(frame(b) for b in bodies)
            for at in range(0, len(stream), 70_001):
                r.sock.sendall(stream[at:at + 70_001])
            r.sock.sendall(frame(b"abc", 0x02) + frame(b"salut", 0x89) + frame(b"def", 0x00) + frame(b"ghi", 0x80))    # en trois morceaux, un « ping » au milieu
            r.heard = [r.hear() for _ in range(1 + len(bodies))]
        realm = FakeRealm(script)
        line, got = call(realm)
        while len(got) < len(bodies) + 1:
            got += line.hear()
        self.assertEqual(got, [*bodies, b"abcdefghi"])
        line.send(bodies)
        realm.join(10)
        self.assertEqual(realm.heard, [(0x8A, b"salut"), *((0x82, b) for b in bodies)])
        line.close()

    def test_les_derniers_mots_avant_l_adieu(self):
        """« Un livre plus récent tient déjà la banque », suivi aussitôt de la fin : la raison doit être lue."""
        away = C.encode("ledger_down", "away", {"why": "plus récent"})
        realm = FakeRealm(lambda r: r.greet(frame(away) + frame(b"", 0x88)))
        line, rows = call(realm)
        self.assertEqual(rows or line.hear(), [away])
        with self.assertRaisesRegex(Lost, "fermée"):
            line.hear()
        line.close()
        realm.join()

    def test_trames_interdites(self):
        for name, bad in {"texte": frame(b"x", 0x81), "masquée": frame(b"x", mask=True), "extension": frame(b"x", 0xC2), "suite sans début": frame(b"x", 0x80), "deux débuts": frame(b"x", 0x02) + frame(b"y", 0x82),
                          "énorme": struct.pack("!BBQ", 0x82, 127, MESSAGE + 1), "énorme en morceaux": frame(bytes(MESSAGE), 0x02) + frame(b"y", 0x80), "fin": frame(b"", 0x88), "contrôle coupé": frame(b"x", 0x09)}.items():
            realm = FakeRealm(lambda r: r.greet(bad))
            with self.assertRaises(Lost, msg=name):
                line, rows = call(realm)
                while not rows:
                    rows = line.hear()
            realm.join()

    def test_cle_lisible_par_tous(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger-livre.key"
            path.write_text(KEY.hex())
            path.chmod(0o600)
            self.assertEqual(read_secret(path), KEY)
            path.chmod(0o640)
            with self.assertRaisesRegex(PermissionError, "chmod 600"):
                read_secret(path)
            path.chmod(0o600)
            for text in ("zz", "00", ""):
                path.write_text(text)
                with self.assertRaises(ValueError):
                    read_secret(path)


if __name__ == "__main__":
    unittest.main()
