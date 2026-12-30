"""`python3 -m server.ledger réglages.json` : tient le grand livre jusqu'à ce qu'on lui dise d'arrêter.

Réglages : {"realm": "127.0.0.1:7102", "id": "livre", "keys": "keys"}, et pour un Royaume sur une autre machine « ca »
(certificat qui signe le sien) et « name » (nom écrit dans ce certificat). Les chemins partent du dossier du fichier.
"""
import gc
import json
import os
from pathlib import Path
import random
import signal
import sys
import time

from ..wire import Bad, Contract
from .books import DATA, Books
from .link import dial, read_secret

ALLOWED = {"realm", "id", "keys", "ca", "name", "design"}


def settings(path):
    path = Path(path)
    raw = json.loads(path.read_text("utf-8"))
    if not {"realm", "id", "keys"} <= set(raw) <= ALLOWED:
        raise ValueError("%s : il faut realm, id et keys ; permis : %s" % (path, ", ".join(sorted(ALLOWED))))
    host, _, port = raw["realm"].rpartition(":")
    return {"host": host.strip("[]"), "port": int(port), "id": raw["id"], "keys": path.parent / raw["keys"], "ca": raw.get("ca") and path.parent / raw["ca"],
            "name": raw.get("name"), "design": path.parent / raw["design"] if "design" in raw else DATA}


def draw_secret(folder):
    """Secret des tirages. Créé une fois, gardé ensuite : le changer rendrait invérifiables les tirages déjà annoncés."""
    path = folder / "books.key"
    try:
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            f.write(os.urandom(32).hex())
    except FileExistsError:
        pass
    return read_secret(path)


def log(kind, **row):
    print(json.dumps({"t": round(time.time(), 3), "kind": kind, **row}, ensure_ascii=False, default=str), flush=True)


class Meter:
    """Où passe le temps. Une ligne par minute."""

    def __init__(self, books):
        self.b, self.since, self.busy, self.worst, self.rows = books, time.monotonic(), 0.0, 0.0, 0

    def add(self, seconds, rows):
        self.busy, self.worst, self.rows = self.busy + seconds, max(self.worst, seconds), self.rows + rows
        now = time.monotonic()
        if now - self.since >= 60:
            self.tell(now)

    def tell(self, now=None):
        span = (now or time.monotonic()) - self.since
        log("mesure", seconds=round(span, 1), messages=self.rows, busy=round(self.busy / max(span, 1e-9), 4), worst_ms=round(self.worst * 1000, 1), journal=len(self.b.w.log), **self.b.count)
        self.__init__(self.b)


def talk(line, rows, books, meter, stop):
    decode = books.c.decode
    while not stop:
        start = time.perf_counter()
        for raw in rows:
            books.hear(*decode("ledger_down", raw))
        out = books.drain()
        spent = time.perf_counter() - start
        if out:
            line.send(out)
        meter.add(spent, len(rows))
        rows = line.hear()


def main(path):
    s, stop = settings(path), []
    for sign in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sign, lambda *_: stop.append(True))
    books = Books(Contract(), seed=int.from_bytes(os.urandom(8), "little"), secret=draw_secret(s["keys"]), folder=s["design"], log=log)
    gc.collect()
    gc.freeze()                                    # les règles ne bougent plus : inutile de les reparcourir à chaque ménage
    gc.set_threshold(50_000, 20, 50)
    log("prêt", boot=books.boot)
    wait, meter = 0.25, Meter(books)
    while not stop:
        born = time.monotonic()
        try:
            line, rows = dial(books.c, s["host"], s["port"], s["id"], read_secret(s["keys"] / ("ledger-%s.key" % s["id"])), s["ca"], s["name"])
        except (OSError, ValueError) as e:
            what, why = "pas de Royaume", e
        else:
            log("relié")
            what, why = "lien perdu", ""
            try:
                talk(line, rows, books, meter, stop)
            except (OSError, Bad) as e:
                why = e
            line.close()
            books.drain()                          # ces réponses n'ont plus de destinataire : le Royaume redemandera
            if books.away:                         # un livre plus récent tient la banque : celui-ci reste de côté, sans insister
                what, why, books.away, wait, born = "renvoyé", books.away, "", 60, time.monotonic()
        if stop:
            break
        # Un lien qui n'a pas tenu ne remet pas l'attente à zéro : un contrat différent, ou un grand livre plus récent
        # déjà en place, nous ferait sinon rappeler sans arrêt.
        wait = 0.25 if time.monotonic() - born > 60 else wait
        log(what, why=str(why) or type(why).__name__, retry_s=round(wait, 2))
        until = time.monotonic() + wait * random.uniform(.8, 1.2)
        while not stop and time.monotonic() < until:
            time.sleep(.1)
        wait = min(8, wait * 2)
    meter.tell()
    log("fin", audit=books.w.audit())              # vide quand chaque pièce d'or et chaque objet se retrouve dans le journal


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage : python3 -m server.ledger réglages.json")
    main(sys.argv[1])
