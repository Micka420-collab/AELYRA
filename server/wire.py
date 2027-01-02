"""Messages entre services : lecture et écriture strictes, guidées par `contract.json`.

Un message est une étiquette d'un octet, puis ses champs dans l'ordre, en petit-boutiste.
Il n'existe qu'une seule façon d'écrire une valeur : ce qui se lit se réécrit octet pour octet.
Toute longueur est vérifiée avant d'être crue ; un octet de trop fait refuser le message.
"""
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import struct

SOURCE = Path(__file__).with_name("contract.json")
DEPTH, NODES, TEXT, KEY = 8, 4096, 4096, 64       # bornes d'une valeur libre
FIXED = {"u8": "<B", "u16": "<H", "u32": "<I", "u64": "<Q", "i64": "<q", "f32": "<f", "f64": "<d"}


class Bad(ValueError):
    """Message illisible : jamais réparé, toujours refusé."""


def need(ok, why):
    if not ok:
        raise Bad(why)


def _cut(buf, at, n):
    need(at + n <= len(buf), "tronqué")
    return buf[at:at + n], at + n


def _size(limit):
    """Largeur du compteur d'une suite : un octet si elle tient dans 255, sinon deux."""
    return struct.Struct("<B" if limit < 256 else "<H")


def _fixed(kind):
    s = struct.Struct(FIXED[kind])
    real = kind[0] == "f"

    def put(out, v):
        need(type(v) in (int, float) if real else type(v) is int, kind)
        need(not real or isfinite(v), "nombre non fini")
        try:
            out += s.pack(v)
        except (struct.error, OverflowError):
            raise Bad(kind) from None

    def get(buf, at):
        need(at + s.size <= len(buf), "tronqué")
        v = s.unpack_from(buf, at)[0]
        need(not real or isfinite(v), "nombre non fini")
        return v, at + s.size
    return put, get


def _bool():
    def put(out, v):
        need(type(v) is bool, "bool")
        out.append(v)

    def get(buf, at):
        need(at < len(buf) and buf[at] < 2, "bool")
        return buf[at] == 1, at + 1
    return put, get


def _bytes(limit, text):
    count = _size(limit)

    def put(out, v):
        if text:
            need(type(v) is str, "texte")
            try:
                v = v.encode()
            except UnicodeEncodeError:
                raise Bad("texte") from None
        need(isinstance(v, (bytes, bytearray)) and len(v) <= limit, "trop long")
        out += count.pack(len(v))
        out += v

    def get(buf, at):
        head, at = _cut(buf, at, count.size)
        n = count.unpack(head)[0]
        need(n <= limit, "trop long")
        v, at = _cut(buf, at, n)
        if not text:
            return bytes(v), at
        try:
            return bytes(v).decode(), at
        except UnicodeDecodeError:
            raise Bad("texte") from None
    return put, get


def _raw(n):
    def put(out, v):
        need(isinstance(v, (bytes, bytearray)) and len(v) == n, "taille fixe")
        out += v

    def get(buf, at):
        v, at = _cut(buf, at, n)
        return bytes(v), at
    return put, get


def _list(limit, inner):
    count, (put1, get1) = _size(limit), inner

    def put(out, v):
        need(type(v) in (list, tuple) and len(v) <= limit, "liste")
        out += count.pack(len(v))
        for x in v:
            put1(out, x)

    def get(buf, at):
        head, at = _cut(buf, at, count.size)
        n = count.unpack(head)[0]
        need(n <= limit, "liste")
        rows = []
        for _ in range(n):
            x, at = get1(buf, at)
            rows.append(x)
        return rows, at
    return put, get


def _opt(inner):
    put1, get1 = inner

    def put(out, v):
        out.append(v is not None)
        if v is not None:
            put1(out, v)

    def get(buf, at):
        need(at < len(buf) and buf[at] < 2, "option")
        return get1(buf, at + 1) if buf[at] else (None, at + 1)
    return put, get


def _enum(names):
    index = {n: i for i, n in enumerate(names)}

    def put(out, v):
        need(v in index, "choix inconnu")
        out.append(index[v])

    def get(buf, at):
        need(at < len(buf) and buf[at] < len(names), "choix inconnu")
        return names[buf[at]], at + 1
    return put, get


def _put_varint(out, v):
    v = (v << 1) ^ (v >> 63)                      # les petits nombres, négatifs compris, tiennent sur un octet
    while v > 127:
        out.append(v & 127 | 128)
        v >>= 7
    out.append(v)


def _get_varint(buf, at):
    v = shift = 0
    while True:
        need(at < len(buf) and shift < 70, "entier")
        b = buf[at]
        at += 1
        v |= (b & 127) << shift
        if b < 128:
            break
        shift += 7
    need((b or not shift) and v < 1 << 64, "entier")  # une seule écriture possible
    return (v >> 1) ^ -(v & 1), at


def _value():
    """Valeur libre : nul, booléen, entier, réel, texte, liste ou table, en profondeur et en nombre bornés."""
    text_put, text_get = _bytes(TEXT, True)
    key_put, key_get = _bytes(KEY, True)

    def put(out, v, depth=0, left=None):
        left = left or [NODES]
        left[0] -= 1
        need(left[0] >= 0 and depth <= DEPTH, "valeur trop grande")
        if v is None:
            out.append(0)
        elif type(v) is bool:
            out.append(2 if v else 1)
        elif type(v) is int:
            need(-1 << 63 <= v < 1 << 63, "entier")
            out.append(3)
            _put_varint(out, v)
        elif type(v) is float:
            need(isfinite(v), "nombre non fini")
            out.append(4)
            out += struct.pack("<d", v)
        elif type(v) is str:
            out.append(5)
            text_put(out, v)
        elif type(v) in (list, tuple):
            out.append(6)
            need(len(v) <= NODES, "liste")
            out += struct.pack("<H", len(v))
            for x in v:
                put(out, x, depth + 1, left)
        elif type(v) is dict:
            out.append(7)
            need(len(v) <= NODES, "table")
            out += struct.pack("<H", len(v))
            for k, x in v.items():
                key_put(out, k)
                put(out, x, depth + 1, left)
        else:
            raise Bad("valeur")

    def get(buf, at, depth=0, left=None):
        left = left or [NODES]
        left[0] -= 1
        need(left[0] >= 0 and depth <= DEPTH, "valeur trop grande")
        need(at < len(buf), "tronqué")
        tag = buf[at]
        at += 1
        if tag < 3:
            return (None, False, True)[tag], at
        if tag == 3:
            return _get_varint(buf, at)
        if tag == 4:
            raw, at = _cut(buf, at, 8)
            v = struct.unpack("<d", raw)[0]
            need(isfinite(v), "nombre non fini")
            return v, at
        if tag == 5:
            return text_get(buf, at)
        need(tag < 8, "valeur")
        head, at = _cut(buf, at, 2)
        n = struct.unpack("<H", head)[0]
        need(n <= left[0], "valeur trop grande")
        if tag == 6:
            rows = []
            for _ in range(n):
                x, at = get(buf, at, depth + 1, left)
                rows.append(x)
            return rows, at
        table = {}
        for _ in range(n):
            k, at = key_get(buf, at)
            need(k not in table, "clé en double")
            table[k], at = get(buf, at, depth + 1, left)
        return table, at
    return put, get


class Contract:
    def __init__(self, source=SOURCE):
        raw = json.loads(Path(source).read_text("utf-8"))
        self.raw = raw
        # L'empreinte ne couvre que ce qui change les octets : corriger une note ne casse rien.
        shape = [raw["version"], raw.get("bounds"), raw["enums"], raw["structs"], {g: v["messages"] for g, v in raw["groups"].items()}]
        self.hash = int.from_bytes(sha256(json.dumps(shape, separators=(",", ":")).encode()).digest()[:8], "little")
        self.types = {}
        self.groups = {}
        for group, row in raw["groups"].items():
            by_name, by_tag = {}, []
            for tag, (name, fields) in enumerate(row["messages"].items()):
                put, get = self._record(fields)
                by_name[name] = (tag, put)
                by_tag.append((name, get))
            self.groups[group] = (by_name, by_tag)

    def codec(self, kind):
        if kind not in self.types:
            self.types[kind] = self._build(kind)
        return self.types[kind]

    def _build(self, kind):
        head, _, rest = kind.partition(":")
        if head in FIXED:
            return _fixed(head)
        if head == "bool":
            return _bool()
        if head in ("str", "bytes"):
            return _bytes(int(rest), head == "str")
        if head == "raw":
            return _raw(int(rest))
        if head == "list":
            limit, _, inner = rest.partition(":")
            return _list(int(limit), self.codec(inner))
        if head == "opt":
            return _opt(self.codec(rest))
        if head == "value":
            return _value()
        if head in self.raw["enums"]:
            return _enum(self.raw["enums"][head])
        return self._record(self.raw["structs"][head])

    def _record(self, fields):
        rows = [(name, *self.codec(kind)) for name, kind in fields]

        def put(out, v):
            need(type(v) is dict and len(v) == len(rows), "champs")
            for name, put1, _ in rows:
                need(name in v, "champ manquant : " + name)
                put1(out, v[name])

        def get(buf, at):
            v = {}
            for name, _, get1 in rows:
                v[name], at = get1(buf, at)
            return v, at
        return put, get

    def encode(self, group, name, fields=None):
        tag, put = self.groups[group][0][name]
        out = bytearray([tag])
        put(out, fields or {})
        return bytes(out)

    def decode(self, group, data):
        rows = self.groups[group][1]
        need(0 < len(data) and data[0] < len(rows), "message inconnu")
        name, get = rows[data[0]]
        fields, at = get(data, 1)
        need(at == len(data), "octets en trop")
        return name, fields
