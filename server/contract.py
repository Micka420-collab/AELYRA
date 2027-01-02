"""Produit le code Rust et C++ du contrat, et les messages témoins que les trois langages doivent lire pareil.

    python -m server.contract            écrit les fichiers
    python -m server.contract --check    échoue si un fichier ne correspond plus au contrat
"""
from random import Random
import json
from pathlib import Path
import sys

from .wire import FIXED, Bad, Contract

ROOT = Path(__file__).resolve().parents[1]
RUST = ROOT / "server/crates/wire/src/contract.rs"
CPP = ROOT / "native/net/contract.h"
WITNESS = ROOT / "tests/net/witness.txt"
# Messages de jeu du banc d'essai : mêmes outils, mais rien de commun avec le contrat des services.
PLAY = ROOT / "tests/net/play.json"
PLAY_RUST = ROOT / "server/crates/bots/src/play.rs"
PLAY_CPP = ROOT / "native/host/play.h"
BANNER = "// Produit par `python -m server.contract` à partir de %s. Ne pas modifier à la main.\n"

SCALAR_RS = {"u8": "u8", "u16": "u16", "u32": "u32", "u64": "u64", "i64": "i64", "f32": "f32", "f64": "f64", "bool": "bool"}
SCALAR_CC = {"u8": "uint8_t", "u16": "uint16_t", "u32": "uint32_t", "u64": "uint64_t", "i64": "int64_t", "f32": "float", "f64": "double", "bool": "bool"}


def camel(name):
    return "".join(p.capitalize() for p in name.split("_"))


# -- Rust -------------------------------------------------------------------------
def rust_type(kind):
    head, _, rest = kind.partition(":")
    if head in SCALAR_RS:
        return SCALAR_RS[head]
    if head == "str":
        return "String"
    if head == "bytes":
        return "Vec<u8>"
    if head == "raw":
        return "[u8; %s]" % rest
    if head == "list":
        return "Vec<%s>" % rust_type(rest.partition(":")[2])
    if head == "opt":
        return "Option<%s>" % rust_type(rest)
    return "Value" if head == "value" else kind


def rust_put(kind, v):
    """`v` est une expression qui désigne une référence."""
    head, _, rest = kind.partition(":")
    place = v.removeprefix("&")
    if head in ("str", "bytes"):
        return "put_%s(o, %s, %s)?;" % (head, v, rest)
    if head == "raw":
        return "o.extend_from_slice(%s);" % v
    if head == "list":
        limit, _, inner = rest.partition(":")
        return "put_len(o, %s.len(), %s)?; for x in %s { %s }" % (place, limit, v, rust_put(inner, "x"))
    if head == "opt":
        return "match %s { None => o.push(0), Some(x) => { o.push(1); %s } }" % (v, rust_put(rest, "x"))
    return "%s.put(o)?;" % place


def rust_get(kind):
    head, _, rest = kind.partition(":")
    if head in ("str", "bytes"):
        return "r.%s(%s)?" % (head, rest)
    if head == "raw":
        return "r.raw()?"
    if head == "list":
        limit, _, inner = rest.partition(":")
        return "{ let n = r.len(%s)?; let mut v = Vec::with_capacity(n.min(64)); for _ in 0..n { v.push(%s); } v }" % (limit, rust_get(inner))
    if head == "opt":
        return "if bool::get(r)? { Some(%s) } else { None }" % rust_get(rest)
    return "%s::get(r)?" % rust_type(kind)


def rust(c, source, bench=False):
    raw, out = c.raw, [BANNER % source, "use aelyra_wire::*;\n" if bench else "use crate::*;\n\n"]
    if not bench:
        out.append("pub const VERSION: u32 = %d;\n/// Empreinte du contrat : deux programmes qui ne parlent pas la même version se le disent d’emblée.\npub const CONTRACT: u64 = 0x%016x;\n" % (raw["version"], c.hash))
        out += ["pub const %s: usize = %d;\n" % (name.upper(), v) for name, v in raw["bounds"].items()]
    for name, items in raw["enums"].items():
        out.append("\n#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]\npub enum %s { %s }\n" % (name, ", ".join(map(camel, items))))
        out.append("impl %s {\n    pub const ALL: [Self; %d] = [%s];\n" % (name, len(items), ", ".join("Self::" + camel(i) for i in items)))
        out.append("    pub fn name(self) -> &'static str { [%s][self as usize] }\n}\n" % ", ".join('"%s"' % i for i in items))
        out.append("impl Wire for %s {\n    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> { o.push(*self as u8); Ok(()) }\n" % name)
        out.append("    fn get(r: &mut Reader) -> Result<Self, Bad> { Self::ALL.get(r.u8()? as usize).copied().ok_or(Bad::Choice) }\n}\n")
    chosen = set(raw["enums"])  # une énumération, ou une structure qui en contient une, n'a pas de valeur par défaut
    loose = {"f32", "f64", "value"}                # et ce qui contient un nombre à virgule ne se compare pas exactement
    for name, fields in raw["structs"].items():
        eq = ", Eq"
        if loose & {k.split(":")[-1] for _, k in fields}:
            loose.add(name)
            eq = ""
        if chosen & {k.split(":")[-1] for _, k in fields}:
            chosen.add(name)
        else:
            eq += ", Default"
        out.append("\n#[derive(Clone, Debug, PartialEq%s)]\npub struct %s { %s }\n" % (eq, name, ", ".join("pub %s: %s" % (n, rust_type(k)) for n, k in fields)))
        out.append("impl Wire for %s {\n    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {\n" % name)
        out += ["        %s\n" % rust_put(k, "&self." + n) for n, k in fields]
        out.append("        Ok(())\n    }\n    fn get(r: &mut Reader) -> Result<Self, Bad> {\n        Ok(Self {\n")
        out += ["            %s: %s,\n" % (n, rust_get(k)) for n, k in fields]
        out.append("        })\n    }\n}\n")
    for group, row in raw["groups"].items():
        kind, messages = camel(group), row["messages"]
        out.append("\n/// %s\n#[allow(clippy::large_enum_variant)] // un message vit le temps d'être lu : une boîte de plus coûterait davantage\n#[derive(Clone, Debug, PartialEq)]\npub enum %s {\n" % (row["notes"], kind))
        for m, fields in messages.items():
            out.append("    %s%s,\n" % (camel(m), " { %s }" % ", ".join("%s: %s" % (n, rust_type(k)) for n, k in fields) if fields else ""))
        out.append("}\nimpl %s {\n    pub fn name(&self) -> &'static str {\n        match self {\n" % kind)
        out += ['            Self::%s%s => "%s",\n' % (camel(m), " { .. }" if f else "", m) for m, f in messages.items()]
        out.append("        }\n    }\n}\nimpl Wire for %s {\n    fn put(&self, o: &mut Vec<u8>) -> Result<(), Bad> {\n        match self {\n" % kind)
        for tag, (m, fields) in enumerate(messages.items()):
            if fields:
                out.append("            Self::%s { %s } => {\n                o.push(%d);\n" % (camel(m), ", ".join(n for n, _ in fields), tag))
                out += ["                %s\n" % rust_put(k, n) for n, k in fields]
                out.append("            }\n")
            else:
                out.append("            Self::%s => o.push(%d),\n" % (camel(m), tag))
        out.append("        }\n        Ok(())\n    }\n    fn get(r: &mut Reader) -> Result<Self, Bad> {\n        Ok(match r.u8()? {\n")
        for tag, (m, fields) in enumerate(messages.items()):
            body = " { %s }" % ", ".join("%s: %s" % (n, rust_get(k)) for n, k in fields) if fields else ""
            out.append("            %d => Self::%s%s,\n" % (tag, camel(m), body))
        out.append("            _ => return Err(Bad::Choice),\n        })\n    }\n}\n")
    return "".join(out)


# -- C++ --------------------------------------------------------------------------
def cc_type(kind, shadow=()):
    """`shadow` : les messages du groupe. Dans leur espace de noms, ils cachent la structure qui porte le même nom."""
    head, _, rest = kind.partition(":")
    if head in SCALAR_CC:
        return SCALAR_CC[head]
    if head in ("str", "bytes"):
        return "std::string"
    if head == "raw":
        return "std::array<uint8_t, %s>" % rest
    if head == "list":
        return "std::vector<%s>" % cc_type(rest.partition(":")[2], shadow)
    if head == "opt":
        return "std::optional<%s>" % cc_type(rest, shadow)
    return "Value" if head == "value" else "net::" + kind if kind in shadow else kind


def cc_default(kind, enums):
    head = kind.partition(":")[0]
    if head == "bool":
        return " = false"
    if head in SCALAR_CC:
        return " = 0"
    return " = {}" if head == "raw" or kind in enums else ""


def cc_put(kind, v):
    head, _, rest = kind.partition(":")
    if head in ("str", "bytes"):
        return "w.%s(%s, %s);" % ("text" if head == "str" else "bytes", v, rest)
    if head == "raw":
        return "w.raw(%s);" % v
    if head == "list":
        limit, _, inner = rest.partition(":")
        return "w.count(%s.size(), %s); for (auto& x : %s) { %s }" % (v, limit, v, cc_put(inner, "x"))
    if head == "opt":
        return "w.put(bool(%s)); if (%s) { %s }" % (v, v, cc_put(rest, "(*%s)" % v))
    return ("w.put(%s);" if head in SCALAR_CC or head == "value" else "put(w, %s);") % v


def cc_get(kind, v):
    head, _, rest = kind.partition(":")
    if head in ("str", "bytes"):
        return "r.%s(%s, %s);" % ("text" if head == "str" else "bytes", v, rest)
    if head == "raw":
        return "r.raw(%s);" % v
    if head == "list":
        limit, _, inner = rest.partition(":")
        return "for (size_t n = r.count(%s); n && r.ok; --n) { %s.emplace_back(); %s }" % (limit, v, cc_get(inner, "%s.back()" % v))
    if head == "opt":
        return "{ bool has = false; r.get(has); if (has && r.ok) { %s.emplace(); %s } }" % (v, cc_get(rest, "(*%s)" % v))
    return ("r.get(%s);" if head in SCALAR_CC or head == "value" else "get(r, %s);") % v


def cpp(c, source, bench=False):
    raw, out = c.raw, [BANNER % source, "#pragma once\n#include <array>\n#include <cstdint>\n#include <optional>\n#include <string>\n#include <string_view>\n#include <vector>\n\n"]
    out.append('#include "%s"\n\nnamespace aelyra::net {\n%s' % ("../net/contract.h" if bench else "wire.h", "" if bench else "\n"))
    if not bench:
        out.append("constexpr uint32_t kVersion = %d;\nconstexpr uint64_t kContract = 0x%016xull;\n" % (raw["version"], c.hash))
        out += ["constexpr size_t k%s = %d;\n" % (camel(name), v) for name, v in raw["bounds"].items()]
    for name, items in raw["enums"].items():
        out.append("\nenum class %s : uint8_t { %s };\n" % (name, ", ".join(map(camel, items))))
        out.append("inline void put(Writer& w, %s v) { w.put(uint8_t(v)); }\n" % name)
        out.append("inline void get(Reader& r, %s& v) { uint8_t n = 0; r.get(n); if (n >= %d) r.fail(); else v = %s(n); }\n" % (name, len(items), name))

    def record(name, fields, tag=None, shadow=()):
        rows = "".join(" %s %s%s;" % (cc_type(k, shadow), n, cc_default(k, raw["enums"])) for n, k in fields)
        head = " static constexpr uint8_t kTag = %d;" % tag if tag is not None else ""
        out.append("\nstruct %s {%s%s };\n" % (name, head, rows))
        unused = "" if fields else "[[maybe_unused]] "
        out.append("inline void put(%sWriter& w, %sconst %s& m) { %s }\n" % (unused, unused, name, " ".join(cc_put(k, "m." + n) for n, k in fields)))
        out.append("inline void get(%sReader& r, %s%s& m) { %s }\n" % (unused, unused, name, " ".join(cc_get(k, "m." + n) for n, k in fields)))

    for name, fields in raw["structs"].items():
        record(name, fields)
    for group, row in raw["groups"].items():
        out.append("\n// %s\nnamespace %s {\n" % (row["notes"], group))
        names = {camel(m) for m in row["messages"]}
        for tag, (m, fields) in enumerate(row["messages"].items()):
            record(camel(m), fields, tag, names)
        out.append("\n// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.\n")
        out.append("template <class H> bool decode(std::string_view bytes, H&& h) {\n    Reader r(bytes);\n    uint8_t tag = 0;\n    r.get(tag);\n    if (!r.ok) return false;\n    switch (tag) {\n")
        for m in row["messages"]:
            out.append("        case %s::kTag: { %s m; get(r, m); if (!r.done()) return false; h(m); return true; }\n" % (camel(m), camel(m)))
        out.append("        default: return false;\n    }\n}\n}  // namespace %s\n" % group)
    if not bench:
        out.append("\n// Écrit un message. Rend une chaîne vide si un champ dépasse sa borne.\ntemplate <class M> std::string encode(const M& m) {\n    Writer w;\n    w.put(M::kTag);\n    put(w, m);\n    return w.ok ? std::move(w.out) : std::string();\n}\n")
    out.append("\n}  // namespace aelyra::net\n")
    return "".join(out)


# -- messages témoins ---------------------------------------------------------------
class Maker:
    """Fabrique des messages au hasard, avec un goût pour les bornes."""

    def __init__(self, contract, seed):
        self.c, self.r = contract, Random(seed)

    def size(self, limit):
        return self.r.choice([0, 1, limit, self.r.randint(0, min(limit, 40))]) if limit <= 300 else self.r.randint(0, 40)

    def text(self, limit):
        out = ""
        while len(out) < self.size(limit):
            out += self.r.choice("abcdefghijklmnopqrstuvwxyz0123456789:_éàœ’ Λ龍🐚")
        while len(out.encode()) > limit:
            out = out[:-1]
        return out

    def value(self, depth=0):
        pick = self.r.randint(0, 7 if depth < 3 else 5)
        if pick < 3:
            return (None, False, True)[pick]
        if pick == 3:
            return self.r.choice([0, 1, -1, 63, 64, -64, -65, 2 ** 53, 2 ** 63 - 1, -2 ** 63, self.r.randint(-10 ** 9, 10 ** 9)])
        if pick == 4:
            return self.r.choice([0.0, 0.5, -1.25, 1e-9, 1.7976931348623157e308, self.r.random()])
        if pick == 5:
            return self.text(60)
        if pick == 6:
            return [self.value(depth + 1) for _ in range(self.r.randint(0, 4))]
        return {self.text(12) + str(i): self.value(depth + 1) for i in range(self.r.randint(0, 3))}

    def make(self, kind):
        head, _, rest = kind.partition(":")
        r = self.r
        if head in ("f32", "f64"):
            return r.choice([0.0, 1.0, -0.5, 2.0 ** 20, r.randint(-4000, 4000) / 8])
        if head in FIXED:
            low, high = (-2 ** 63, 2 ** 63 - 1) if head == "i64" else (0, 2 ** int(head[1:]) - 1)
            return r.choice([low, high, r.randint(low, high), r.randint(max(low, 0), min(high, 1000))])
        if head == "bool":
            return r.random() < .5
        if head == "str":
            return self.text(int(rest))
        if head == "bytes":
            return r.randbytes(self.size(int(rest)))
        if head == "raw":
            return r.randbytes(int(rest))
        if head == "list":
            limit, _, inner = rest.partition(":")
            return [self.make(inner) for _ in range(r.choice([0, 1, min(int(limit), 3)]))]
        if head == "opt":
            return self.make(rest) if r.random() < .5 else None
        if head == "value":
            return self.value()
        if head in self.c.raw["enums"]:
            return r.choice(self.c.raw["enums"][head])
        return {n: self.make(k) for n, k in self.c.raw["structs"][head]}


def witness(c, seed=813, each=3):
    """Une ligne par message : « ok » s'il doit être lu puis réécrit à l'identique, « non » s'il doit être refusé."""
    maker, out = Maker(c, seed), []
    for group, row in c.raw["groups"].items():
        for name, fields in row["messages"].items():
            for _ in range(each):
                data = c.encode(group, name, {n: maker.make(k) for n, k in fields})
                out.append((group, "ok", data))
                for broken in (data[:-1], data + b"\0", *(bytes(b ^ (1 << maker.r.randrange(8)) if i == at else b for i, b in enumerate(data)) for at in maker.r.choices(range(len(data)), k=3))):
                    try:
                        name2, again = c.decode(group, broken)
                        ok = c.encode(group, name2, again) == broken
                        assert ok, "le contrat a deux écritures pour une même valeur"
                    except Bad:
                        ok = False
                    if broken:
                        out.append((group, "ok" if ok else "non", broken))
    return "".join("%s %s %s\n" % (g, k, d.hex()) for g, k, d in out)


def outputs(c=None):
    c, play = c or Contract(), Contract(PLAY)
    here, there = "server/contract.json", str(PLAY.relative_to(ROOT))
    return {RUST: rust(c, here), CPP: cpp(c, here), WITNESS: witness(c), PLAY_RUST: rust(play, there, True), PLAY_CPP: cpp(play, there, True)}


def main(argv):
    stale = []
    for path, text in outputs().items():
        if "--check" in argv:
            if not path.exists() or path.read_text("utf-8") != text:
                stale.append(str(path.relative_to(ROOT)))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, "utf-8")
            print("écrit", path.relative_to(ROOT), len(text))
    if stale:
        print("À reproduire avec `python -m server.contract` :", ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
