"""`python3 -m server.ledger réglages.json` : tient le grand livre jusqu'à ce qu'on lui dise d'arrêter.

Réglages : {"realm": "127.0.0.1:7102", "id": "livre", "keys": "keys"}, et pour un Royaume sur une autre machine « ca »
(certificat qui signe le sien) et « name » (nom écrit dans ce certificat). « words » : fichier des noms refusés aux joueurs, à
garder hors du dépôt. Les chemins partent du dossier du fichier.
"""
import fcntl
import gc
from hashlib import sha256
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

ALLOWED = {"realm", "id", "keys", "ca", "name", "design", "words"}
PAST = 16                                          # naissances gardées : le contrat n'en porte pas plus


def settings(path):
    path = Path(path)
    raw = json.loads(path.read_text("utf-8"))
    if not {"realm", "id", "keys"} <= set(raw) <= ALLOWED:
        raise ValueError("%s : il faut realm, id et keys ; permis : %s" % (path, ", ".join(sorted(ALLOWED))))
    host, _, port = raw["realm"].rpartition(":")
    return {"host": host.strip("[]"), "port": int(port), "id": raw["id"], "keys": path.parent / raw["keys"], "ca": raw.get("ca") and path.parent / raw["ca"],
            "name": raw.get("name"), "design": path.parent / raw["design"] if "design" in raw else DATA, "words": raw.get("words") and path.parent / raw["words"]}


def draw_secret(folder):
    """Secret des tirages. Créé une fois, gardé ensuite : le changer rendrait invérifiables les tirages déjà annoncés."""
    path = folder / "books.key"
    try:
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            f.write(os.urandom(32).hex())
    except FileExistsError:
        pass
    return read_secret(path)


def machine():
    """Ce qui distingue cette machine d'une autre, copie comprise : un clone garde l'identifiant du système, pas l'adresse de sa carte réseau."""
    cards = sorted(p.read_text("ascii").strip() for p in Path("/sys/class/net").glob("*/address") if p.parent.name != "lo")
    try:
        system = Path("/etc/machine-id").read_text("ascii").strip()
    except OSError:
        system = ""
    # Sans identifiant, aucune machine ne se reconnaît, pas même celle-ci : le Royaume attendra que l'ancien livre se taise assez longtemps.
    return sha256("|".join(("aelyra", system or os.urandom(16).hex(), *cards)).encode()).hexdigest()[:32]


class Births:
    """Un seul grand livre par dossier de clés. Chaque naissance se note à côté du verrou : qui le tient sait que les précédents sont
    morts, et le Royaume peut lui confier la banque sans attendre. Une note venue d'une autre machine ne prouve rien."""

    def __init__(self, folder):
        self.file = os.fdopen(os.open(folder / "books.births", os.O_RDWR | os.O_CREAT, 0o600), "r+", encoding="ascii")
        try:
            fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.file.close()
            raise SystemExit("%s : un autre grand livre tourne déjà avec ces clés" % folder) from None
        mark, _, rows = self.file.read().partition("\n")
        self.mark = machine()
        self.past = [int(row) for row in rows.split() if row.isdigit()][-PAST:] if mark == self.mark else []

    def note(self, birth):
        self.past = [*self.past, birth][-PAST:]
        self.file.seek(0)
        self.file.truncate()
        self.file.write("\n".join((self.mark, *map(str, self.past))) + "\n")
        self.file.flush()
        os.fsync(self.file.fileno())


class Silences:
    """Voix coupées, d'une vie du livre à l'autre : {compte sous pseudonyme: heure de fin en ms}. Voir `voices.py`."""

    def __init__(self, folder):
        self.path, self.rows, self.bad = folder / "books.silences", {}, ""
        try:
            rows = json.loads(self.path.read_text("ascii"))
            if type(rows) is not dict or any(type(at) is not int for at in rows.values()):
                raise ValueError("ce n’est pas une table d’heures")
            self.rows = rows
        except FileNotFoundError:
            pass
        except ValueError as e:                    # le jeu démarre quand même, et l'équipe redira ses décisions
            self.bad = str(e)
            self.path.replace(self.path.with_suffix(".silences.bad"))

    def write(self, rows):
        """Entier ou pas du tout : une coupure de courant laisse l'ancien fichier."""
        new = self.path.with_suffix(".silences.new")
        with os.fdopen(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="ascii") as f:
            json.dump(rows, f)
            f.flush()
            os.fsync(f.fileno())
        new.replace(self.path)
        folder = os.open(self.path.parent, os.O_RDONLY)
        try:
            os.fsync(folder)
        finally:
            os.close(folder)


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
    births = Births(s["keys"])
    refused = s["words"].read_text("utf-8").splitlines() if s["words"] else ()
    kept = Silences(s["keys"])
    books = Books(Contract(), secret=draw_secret(s["keys"]), folder=s["design"], log=log, past=births.past, born=births.note, refused=refused, silent=kept.rows, keep=kept.write)
    gc.collect()
    gc.freeze()                                    # les règles ne bougent plus : inutile de les reparcourir à chaque ménage
    gc.set_threshold(50_000, 20, 50)
    words = books.roster.words
    log("prêt", reserved=len(words.names) + len(words.words), refused=len(words.whole) + len(words.parts))
    if not refused:
        log("attention", why="aucun fichier de noms refusés (« words ») : seuls les noms réservés le sont")
    if kept.bad:
        log("attention", why="books.silences est illisible, mis de côté : les voix que l’équipe avait coupées sont à redire", error=kept.bad)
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
            if books.away:                         # un autre livre tient la banque. S'il n'a jamais servi, le nôtre attend sa chance
                what, why, books.away, wait, born = "renvoyé", books.away, "", 60 if books.trusted else 5, time.monotonic()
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
