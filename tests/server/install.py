"""Le paquet du jeu sur un vrai systemd : installé, livré, joué, mis à jour pendant la partie, puis abîmé exprès.

    sudo env AELYRA_ESSAI=1 AELYRA_BIN=… AELYRA_ZONE=… python3 -m tests.server.install <archive.tar.gz> [--players 40] [--seconds 75]

Rien n'est imité : preparer.sh, aelyra-livrer, aelyra-cles-jeu, les comptes et les unités de deploy/proxmox travaillent tels quels.
Ils écrivent dans /etc, /opt, /usr/local et /var/lib : seulement sur une machine jetable, et jamais deux fois. Les joueurs sont simulés et l'hôte
de zone est celui des essais, sans Unreal ; il passe par un relais chiffré, parce qu'il ne parle pas TLS lui-même.
AELYRA_BIN et AELYRA_ZONE désignent les joueurs simulés et l'hôte de zone.
"""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request

from .load import CROWDS, machine, used
from .rig import BIN, ROOT, ZONE

REALM, LEDGER = UNITS = ("aelyra-royaume.service", "aelyra-livre.service")
KEYS = Path("/etc/aelyra/royaume/keys")


def sh(*args, code=0):
    r = subprocess.run(list(map(str, args)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    assert r.returncode == code, "%s : code %d\n%s" % (" ".join(map(str, args)), r.returncode, r.stdout[-3000:])
    return r.stdout.strip()


def measures():
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open("http://127.0.0.1:7103/mesures", timeout=2) as r:
            return {n: float(v) for n, _, v in (line.rpartition(" ") for line in r.read().decode().splitlines() if line and line[0] != "#")}
    except OSError:
        return {}


def ready(m=None):
    m = measures() if m is None else m
    return m.get("aelyra_awake") == 1 and m.get("aelyra_ledger_up") == 1


def until(what, seconds, why):
    start = time.monotonic()
    while not what():
        assert time.monotonic() < start + seconds, why + "\n" + sh("journalctl", "--no-pager", "-n", "40", "-o", "cat", "-u", REALM, "-u", LEDGER)
        time.sleep(.05)
    return time.monotonic() - start


def pid(unit):
    return int(sh("systemctl", "show", "-p", "MainPID", "--value", unit))


def variant(archive, folder, commit, change=lambda d: None):
    """Une autre version de la même archive : un autre commit, et ce que `change` lui fait."""
    d = folder / commit
    with tarfile.open(archive) as t:
        t.extractall(d, filter="data")
    card = json.loads((d / "livraison.json").read_text())
    (d / "livraison.json").write_text(json.dumps({**card, "commit": commit * 40}))
    change(d)
    out = folder / (commit + ".tar.gz")
    with tarfile.open(out, "w:gz") as t:
        t.add(d, ".")
    return out


def deliver(archive, code=0):
    start = time.monotonic()
    said = sh("aelyra-livrer", archive, hashlib.sha256(Path(archive).read_bytes()).hexdigest(), code=code)
    return said.splitlines()[-1], time.monotonic() - start


def version():
    return json.loads(sh("aelyra-livrer", "--version"))["commit"]


def here(players):
    """Tout le monde est relié, et tout le monde a son corps dans le monde."""
    m = measures()
    return min(m.get("aelyra_clients", 0), sum(v for k, v in m.items() if k.startswith("aelyra_people{"))) >= players


class Relay(threading.Thread):
    """Un port en clair sur la machine, relié au port chiffré du Royaume avec le certificat que l'installation a posé."""

    def __init__(self):
        super().__init__(daemon=True)
        self.trust, self.port, self.open = ssl.create_default_context(cafile="/etc/aelyra/ca.pem"), 0, threading.Event()
        self.start()
        self.open.wait(10)

    def run(self):
        async def main():
            door = await asyncio.start_server(self.carry, "127.0.0.1", 0)
            self.port = door.sockets[0].getsockname()[1]
            self.open.set()
            await door.serve_forever()
        asyncio.run(main())

    async def carry(self, near, back):
        async def pour(a, b):
            try:
                while data := await a.read(1 << 16):
                    b.write(data)
                    await b.drain()
            except OSError:
                pass
            b.close()
        try:
            far, forth = await asyncio.open_connection("127.0.0.1", 7102, ssl=self.trust, server_hostname="aelyra-jeu")
        except OSError:
            return back.close()
        await asyncio.gather(pour(near, forth), pour(far, back))


class Play:
    """Un hôte de zone et des joueurs simulés, qui entrent par les mêmes ports et les mêmes contrôles que de vrais joueurs."""

    def __init__(self, folder, players, seconds):
        key = folder / "keys" / "zone-essai.key"
        key.parent.mkdir(mode=0o700)
        sh("/opt/aelyra/jeu/actuel/bin/aelyra-realmd", "cle", key)
        sh("install", "-o", "aelyra-royaume", "-g", "aelyra-royaume", "-m", "0600", key, KEYS / key.name)
        (folder / "zone.json").write_text(json.dumps({"realm": Relay().port, "id": "essai", "keys": "keys", "design": str(ROOT / "design/data"), "port": 7201, "slots": 14, "regions": [], "beasts": 300,
                                                      "sky": False, "arsenal": True}))
        self.log = open(folder / "zone.log", "w+")
        self.zone = subprocess.Popen([ZONE, folder / "zone.json"], stdout=self.log, stderr=self.log)
        until(lambda: measures().get('aelyra_zone_layers{zone="essai"}'), 30, "la zone n'ouvre rien")
        crowd = [{"role": r, "count": n, "city": c} for r, n, c in CROWDS["mixte"](players) if n]
        (folder / "bots.json").write_text(json.dumps({"players": "127.0.0.1:7101", "issuer": "/etc/aelyra/comptes/essai.key", "ca": "/etc/aelyra/ca.pem", "name": "aelyra-jeu", "seconds": seconds,
                                                      "ramp_per_s": 20, "seed": 7, "crowd": crowd}))
        self.bots = subprocess.Popen([BIN / "aelyra-bots", folder / "bots.json"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def end(self, seconds):
        said, wrong = self.bots.communicate(timeout=seconds + 60)
        assert self.bots.returncode == 0, wrong[-2000:]
        self.zone.terminate()
        assert self.zone.wait(30) == 0, "la zone s'est mal arrêtée"
        self.log.seek(0)
        faults = [line for line in self.log if '"défaut"' in line]
        return {**json.loads(said), "faults": faults}


def main(archive, players, seconds):
    def say(what, *more):
        print("✓", what, *more, flush=True)
    there = [str(d) for d in (Path("/etc/aelyra"), Path("/opt/aelyra")) if d.exists()]
    if there or not os.environ.get("AELYRA_ESSAI"):        # un vrai serveur ne doit jamais servir à cet essai : il y tuerait le jeu
        sys.exit("Refus : %s. Cet essai se joue sur une machine jetable, avec AELYRA_ESSAI=1." % ("cette machine porte déjà AELYRA" if there else "rien ne dit que cette machine est jetable"))
    with tempfile.TemporaryDirectory(prefix="aelyra-paquet-") as d:
        folder = Path(d)
        sh("bash", ROOT / "deploy/proxmox/invites/preparer.sh", "jeu", "--appliquer")
        say("machine préparée :", machine())
        said, took = deliver(archive)
        assert ready() and "En service" in said, said
        first = version()
        say("première livraison : « %s » en %.1f s" % (said, took))
        sheltered = {u: Path("/proc/%d/status" % pid(u)).read_text() for u in UNITS}
        assert all("NoNewPrivs:\t1" in s and "Seccomp:\t2" in s and "CapEff:\t0000000000000000" in s and "Uid:\t0\t" not in s for s in sheltered.values()), sheltered
        say("chaque programme tourne sous son compte, sans pouvoir, derrière le filtre de systemd")

        play = Play(folder, players, seconds)
        until(lambda: here(players), 30, "tout le monde n'est pas entré")
        say("%d joueurs simulés en jeu, par les ports chiffrés" % players)
        said, took = deliver(variant(archive, folder, "b"))
        assert "En service" in said, said
        back = until(lambda: here(players), 60, "tout le monde n'est pas revenu")
        say("mise à jour pendant la partie : en place en %.1f s, tout le monde de retour %.1f s plus tard" % (took, back))
        # La panne même que ce lot a trouvée : un dossier de règles oublié dans le paquet.
        said, took = deliver(variant(archive, folder, "c", lambda d: shutil.rmtree(d / "tools/diamonds")), code=1)
        assert "retour à l’ancienne, qui tourne" in said, said
        until(lambda: here(players), 60, "tout le monde n'est pas revenu")
        say("version incomplète : « %s » en %.1f s" % (said, took))
        said = sh("aelyra-livrer", "--retour").splitlines()[-1]
        assert version() == first, said
        say("retour demandé à la version d'avant : « %s »" % said)
        for unit in UNITS:
            sh("kill", "-9", pid(unit))
            took = until(ready, 30, unit + " ne revient pas")
            say("%s tué net : de retour en %.1f s" % (unit, took))
        until(lambda: here(players), 60, "tout le monde n'est pas revenu")
        end = play.end(seconds)
        assert not end["broken"] and not end["faults"], (end["broken"][:5], end["faults"][:5])
        say("fin de la partie : aucune promesse rompue ; attentes en ms (moitié, 95 sur cent)", {k: (w["p50"], w["p95"]) for k, w in end["waits_ms"].items()})
        print("  mémoire : Royaume %.0f Mo, grand livre %.0f Mo" % tuple(used(pid(u))[1] for u in UNITS))
        start = time.monotonic()
        sh("systemctl", "stop", *reversed(UNITS))
        took = time.monotonic() - start
        assert all(sh("systemctl", "show", "-p", "Result", "--value", u) == "success" for u in UNITS)
        assert all(sh("systemctl", "is-enabled", u) == "enabled" for u in UNITS), "une machine qui redémarre ne relancerait pas le jeu"
        say("arrêt propre en %.1f s, et le jeu repartira avec la machine" % took)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("archive")
    p.add_argument("--players", type=int, default=40)
    p.add_argument("--seconds", type=float, default=75)
    a = p.parse_args()
    sys.exit(main(Path(a.archive).resolve(), a.players, a.seconds))
