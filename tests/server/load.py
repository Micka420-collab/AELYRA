"""Essais de charge : les vrais programmes sur cette machine, et des joueurs simulés qui passent par toutes les portes.

    python3 -m tests.server.load mixte --players 200 --zones 2 --seconds 60

Scènes : `mixte` (combat, ville, voyages), `foule` (tous au même endroit), `croisement` (deux villes-titans se tendent la main),
`ruee` (tout le monde se connecte d'un coup), `bruit` (mixte, plus des clients qui inondent le serveur).
Construire d'abord : `cargo build --release` dans server/, puis l'hôte de zone (native/host/Makefile). AELYRA_BIN et AELYRA_ZONE
désignent ces programmes. Les joueurs simulés tournent sur la même machine et lui prennent du temps : ces chiffres sont prudents.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import resource
import subprocess
import sys
import time

from .rig import BIN, Rig

CROWDS = {
    "mixte": lambda n: [("adventurer", n - n // 5 - n // 10, ""), ("citizen", n // 5, ""), ("traveler", n // 10, "")],
    "foule": lambda n: [("crowd", n, "")],
    "croisement": lambda n: [("crossing", n - n // 2, "ostrelle"), ("crossing", n // 2, "cindre")],
    "ruee": lambda n: [("citizen", n, "")],
    "bruit": lambda n: [("adventurer", n - n // 5 - n // 20, ""), ("citizen", n // 5, ""), ("noisy", n // 20, "")],
}
TICKS = os.sysconf("SC_CLK_TCK")


def used(pid):
    """Secondes de processeur et mégaoctets d'un programme."""
    with open("/proc/%d/stat" % pid) as f:
        row = f.read().rpartition(")")[2].split()
    return (int(row[11]) + int(row[12])) / TICKS, int(row[21]) * resource.getpagesize() / 1e6


def rows(rig, name, kind):
    out = []
    for line in rig.log(name).splitlines():
        if line.startswith("{") and '"%s"' % kind in line:
            out.append(json.loads(line))
    return out


def run(scene, players, zones, seconds, slots=8, beasts=300, ramp=40.0, cuts=0.1, seed=1, change=(), first=1, spread=True):
    # Tout le monde vient ici de la même adresse : la limite par adresse se mesure à part.
    with Rig(change=(*change, ('"per_address": 64, "new_per_s": 4, "new_burst": 80', '"per_address": 20000, "new_per_s": 1000, "new_burst": 5000')) if spread else change) as rig:
        rig.add_ledger()
        names = ["z%d" % (i + 1) for i in range(zones)]
        for name in names:
            rig.add_zone(name, slots, beasts=beasts)
        rig.start("realm")
        rig.until(rig.health)
        rig.start("livre", *names)
        rig.until(lambda: rig.health() == "ouvert")
        crowd = [{"role": r, "count": n, "city": c} for r, n, c in CROWDS[scene](players) if n]
        path = rig.write("bots.json", {"players": "127.0.0.1:%d" % rig.players, "issuer": "issuer.key", "seconds": seconds, "ramp_per_s": ramp, "cut_per_min": cuts,
                                       "seed": seed, "first": first, "crowd": crowd})
        before, start = {n: used(p.pid)[0] for n, p in rig.running.items()}, time.monotonic()
        bots = subprocess.run([BIN / "aelyra-bots", path], capture_output=True, text=True, timeout=seconds + 120)
        span = time.monotonic() - start
        if bots.returncode:
            raise RuntimeError(bots.stderr[-2000:])
        out = {"scene": scene, "machine": "%d cœurs, %s" % (os.cpu_count(), platform.release()), **json.loads(bots.stdout)}
        out["programs"] = {n: {"cpu": round((used(p.pid)[0] - before[n]) / span, 3), "mb": round(used(p.pid)[1])} for n, p in rig.running.items()}
        m = rig.measures()
        out["realm"] = {k: m.get("aelyra_" + k, 0) for k in ("messages_in_total", "messages_out_total", "bytes_out_total", "transfers_total", "acts_total", "facts_total", "late_total", "lost_total",
                                                            "stale_total", "flooded_total", "malformed_total", "overflowed_total", "chat_dropped_total", "broken_total", "resets_total")}
        worked, count = m.get("aelyra_handle_seconds_sum", 0), m.get("aelyra_handle_seconds_count", 0)
        out["realm"]["handle_us"] = round(1e6 * worked / max(count, 1), 2)
        out["realm"]["queue_ms"] = {q: bucket(m, "aelyra_queue_seconds", float(q)) for q in ("0.5", "0.99")}
        out["zones"] = {n: [{k: r[k] for k in ("players", "bodies", "p50_ms", "p95_ms", "p99_ms", "worst_ms", "late", "out_kbit_s", "kills", "owed")} for r in rows(rig, n, "mesure")][-4:] for n in names}
        out["faults"] = [r["text"] for n in names for r in rows(rig, n, "défaut")][:20]
        rig.stop("livre")
        out["audit"] = (rows(rig, "livre", "fin") or [{"audit": "pas de fin"}])[-1]["audit"]
        out["ledger"] = {k: v for r in rows(rig, "livre", "mesure") for k, v in r.items() if k in ("busy", "worst_ms", "acts", "facts", "asks", "refused", "errors")}
    return out


def bucket(m, name, q):
    """Borne haute, en millisecondes, sous laquelle tombe cette part des mesures."""
    rows_ = sorted((float("inf") if le == "+Inf" else float(le), v) for le, v in ((re.search(r'le="([^"]+)"', k)[1], v) for k, v in m.items() if k.startswith(name + "_bucket")))
    total = rows_[-1][1] if rows_ else 0
    return next((round(le * 1000, 3) for le, v in rows_ if total and v >= q * total), None)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("scene", choices=CROWDS)
    for name, kind, value in (("players", int, 100), ("zones", int, 2), ("seconds", float, 45), ("slots", int, 8), ("beasts", int, 300), ("ramp", float, 40), ("cuts", float, .1), ("seed", int, 1)):
        a.add_argument("--" + name, type=kind, default=value)
    result = run(**vars(a.parse_args()))
    print(json.dumps(result, ensure_ascii=False, indent=1))
    sys.exit(1 if result["broken"] or result["audit"] or result["faults"] else 0)
