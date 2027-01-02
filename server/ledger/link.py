"""Le fil vers le Royaume : un WebSocket écrit avec la seule bibliothèque standard.

Chacun prouve à l'autre qu'il connaît la clé, sans jamais l'envoyer (voir `keys.rs`). Une coupure ne perd rien : les
réponses en route sont jetées, le Royaume redemande avec les mêmes clés, et le livre se souvient de ce qu'il a fait.
"""
from base64 import b64encode
from hashlib import sha1
import hmac
from ipaddress import ip_address
import json
import os
from pathlib import Path
import socket
import ssl
import struct

from ..wire import SOURCE, Bad

SILENCE_S = 15                                     # le Royaume donne l'heure chaque seconde : au-delà, il est parti
MESSAGE = json.loads(SOURCE.read_text("utf-8"))["bounds"]["service_message"]
SERVICE, REALM = b"aelyra/1 service\0", b"aelyra/1 realm..\0"


class Lost(ConnectionError):
    """Le fil est coupé, ou l'autre bout n'est pas le Royaume."""


def read_secret(path):
    """Clé en hexadécimal. Comme SSH, refuse un fichier que d'autres comptes de la machine peuvent lire. Un secret remis par systemd
    (LoadCredential) est lisible par le groupe du service, et par lui seul : son dossier est à nous."""
    path, lent = Path(path), os.environ.get("CREDENTIALS_DIRECTORY")
    mine = lent and Path(os.path.realpath(path)).is_relative_to(os.path.realpath(lent))
    if path.stat().st_mode & (0o037 if mine else 0o077):
        raise PermissionError("%s : lisible par d’autres comptes. Fais « chmod 600 »" % path)
    try:
        key = bytes.fromhex(path.read_text("ascii").strip())
    except ValueError:
        raise ValueError("%s : clé illisible" % path) from None
    if len(key) != 32:
        raise ValueError("%s : il faut 32 octets" % path)
    return key


def prove(key, side, role, name, challenge, nonce):
    """`challenge` vient du Royaume, `nonce` du service ; chaque sens a son étiquette."""
    return hmac.new(key, side + bytes((role, len(name))) + name.encode() + challenge + nonce, "sha256").digest()


class Socket:
    """Le côté client d'un WebSocket : messages binaires entiers, dans l'ordre."""

    def __init__(self, host, port, ca=None, name=None, wait=SILENCE_S):
        if ca is None and not ip_address(host).is_loopback:
            raise Lost("%s est à l’extérieur : donne « ca », le certificat qui signe celui du Royaume" % host)
        self.sock = socket.create_connection((host, port), wait)
        try:
            self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            if ca is not None:
                tls = ssl.create_default_context(cafile=str(ca))
                tls.minimum_version = ssl.TLSVersion.TLSv1_3
                self.sock = tls.wrap_socket(self.sock, server_hostname=name or host)
            self.buf, self.part = self._upgrade(), None
        except BaseException:
            self.sock.close()
            raise

    def _upgrade(self):
        key = b64encode(os.urandom(16))
        self.sock.sendall(b"GET / HTTP/1.1\r\nHost: aelyra\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: " + key + b"\r\n\r\n")
        head = bytearray()
        while b"\r\n\r\n" not in head:
            if len(head) > 8192:
                raise Lost("réponse trop longue")
            head += self._recv()
        head, _, rest = bytes(head).partition(b"\r\n\r\n")
        first, *lines = head.split(b"\r\n")
        fields = {k.strip().lower(): v.strip() for k, _, v in (line.partition(b":") for line in lines)}
        want = b64encode(sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
        if first.split(b" ")[1:2] != [b"101"] or fields.get(b"sec-websocket-accept") != want:
            raise Lost("ce n’est pas un WebSocket")
        return bytearray(rest)

    def _recv(self):
        data = self.sock.recv(1 << 18)
        if not data:
            raise Lost("connexion fermée")
        return data

    def hear(self):
        """Attend, puis rend tous les messages entiers déjà reçus."""
        while True:
            out = self._cut()
            if out:
                return out
            self.buf += self._recv()

    def _cut(self):
        buf, at, out = self.buf, 0, []
        while len(buf) - at >= 2:
            first, size = buf[at], buf[at + 1]
            start = at + 2
            if first & 0x70 or size & 0x80:
                raise Lost("trame invalide")       # ni extension, ni masque : un serveur n'en met jamais
            if size > 125:
                wide = 2 if size == 126 else 8
                if len(buf) < start + wide:
                    break
                size = int.from_bytes(buf[start:start + wide], "big")
                start += wide
            if size > MESSAGE:
                raise Lost("message trop gros")
            if len(buf) < start + size:
                break
            body, kind, last = bytes(buf[start:start + size]), first & 15, first & 0x80
            if out and kind == 8:
                break                              # ce qui précède l'adieu compte encore : c'est là qu'on dit pourquoi
            at = start + size
            if kind > 7:
                if not last or size > 125 or kind == 8:
                    raise Lost("connexion fermée")
                if kind == 9:
                    self._send((body,), 0x8A)
                continue
            if kind == 1 or (kind == 0) == (self.part is None):
                raise Lost("trame inattendue")
            self.part = body if self.part is None else self.part + body
            if len(self.part) > MESSAGE:
                raise Lost("message trop gros")
            if last:
                out.append(self.part)
                self.part = None
        del buf[:at]
        return out

    def send(self, messages):
        self._send(messages, 0x82)

    def _send(self, messages, first):
        """Une seule écriture pour tout le lot. Un client masque ce qu'il envoie."""
        out, masks = bytearray(), os.urandom(4 * len(messages))
        for i, m in enumerate(messages):
            n, mask = len(m), masks[4 * i:4 * i + 4]
            out += struct.pack("!BB", first, 0x80 | n) if n < 126 else struct.pack("!BBH", first, 0xFE, n) if n < 1 << 16 else struct.pack("!BBQ", first, 0xFF, n)
            out += mask
            out += (int.from_bytes(m, "little") ^ int.from_bytes((mask * (n // 4 + 1))[:n], "little")).to_bytes(n, "little")
        self.sock.sendall(out)

    def close(self):
        try:
            self._send((struct.pack("!H", 1000),), 0x88)
        except OSError:
            pass                                   # déjà parti
        self.sock.close()


def dial(contract, host, port, name, key, ca=None, host_name=None, wait=SILENCE_S):
    """Ouvre le fil. Ne rend rien tant que le Royaume n'a pas prouvé qu'il connaît la clé, lui aussi."""
    line, role = Socket(host, port, ca, host_name, wait), contract.raw["enums"]["Role"].index("ledger")
    try:
        def one(want):
            rows = line.hear()
            kind, fields = contract.decode("gate", rows[0])
            if kind != want:
                raise Lost("clé refusée")
            return fields, rows[1:]
        challenge, nonce = one("challenge")[0]["nonce"], os.urandom(32)
        line.send((contract.encode("gate", "proof", {"role": "ledger", "id": name, "nonce": nonce, "mac": prove(key, SERVICE, role, name, challenge, nonce)}),))
        accept, rest = one("accept")
        if not hmac.compare_digest(accept["mac"], prove(key, REALM, role, name, challenge, nonce)):
            raise Lost("ce n’est pas notre Royaume")
        return line, rest                          # les premiers messages ont pu arriver avec la réponse
    except Bad as e:
        line.close()
        raise Lost(str(e)) from None
    except BaseException:
        line.close()
        raise
