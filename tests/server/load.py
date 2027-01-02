"""Essais de charge : les vrais programmes sur cette machine, et des joueurs simulés qui passent par toutes les portes.

    python3 -m tests.server.load mixte --players 200 --zones 2 --seconds 60

Scènes : `mixte` (combat, ville, voyages), `foule` (tous au même endroit), `croisement` (deux villes-titans se tendent la main),
`ruee` (tout le monde se connecte d'un coup), `bruit` (mixte, plus des clients qui inondent le serveur).
Construire d'abord : `cargo build --release` dans server/, puis l'hôte de zone (native/host/Makefile). AELYRA_BIN et AELYRA_ZONE
désignent ces programmes. Les joueurs simulés tournent sur la même machine et lui prennent du temps : ces chiffres sont prudents.
`--lag 100 --loss .02` : un aller et retour de 100 ms et 2 % de pertes dans chaque sens, faits par les joueurs simulés eux-mêmes.
`--brief` : l'essentiel, en quelques lignes.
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


def machine():
    with open("/proc/cpuinfo") as f:
        model = next((line.partition(":")[2].strip() for line in f if line.startswith("model name")), platform.machine())
    return "%d cœurs, %s, Linux %s" % (os.cpu_count(), model, platform.release())


def run(scene, players, zones, seconds, slots=8, beasts=300, ramp=40.0, cuts=0.1, seed=1, lag=0, jitter=0, loss=0, change=(), first=1, spread=True):
    # Tout le monde vient ici de la même adresse : la limite par adresse se mesure à part.
    with Rig(change=(*change, ('"per_address": 64, "new_per_s": 4, "new_burst": 80', '"per_address": 20000, "new_per_s": 1000, "new_burst": 5000')) if spread else change,
             hands_in=12 + players / ramp if scene == "croisement" else None) as rig:
        rig.add_ledger()
        names = ["z%d" % (i + 1) for i in range(zones)]
        for name in names:
            rig.add_zone(name, slots, beasts=beasts)
        rig.start("realm")
        rig.until(rig.health)
        rig.start("livre", *names)
        rig.until(lambda: rig.health() == "ouvert")
        # Comme un vrai matin : chaque serveur a pris sa part des régions avant que les joueurs n'arrivent.
        rig.until(lambda: zones > 6 or all(rig.measures().get('aelyra_zone_layers{zone="%s"}' % n) for n in names))
        crowd = [{"role": r, "count": n, "city": c} for r, n, c in CROWDS[scene](players) if n]
        path = rig.write("bots.json", {"players": "127.0.0.1:%d" % rig.players, "issuer": "issuer.key", "seconds": seconds, "ramp_per_s": ramp, "cut_per_min": cuts,
                                       "seed": seed, "first": first, "crowd": crowd, "weather": {"lag_ms": lag, "jitter_ms": jitter, "loss": loss}})
        spent = sum(resource.getrusage(resource.RUSAGE_CHILDREN)[:2])
        before, start = {n: used(p.pid)[0] for n, p in rig.running.items()}, time.monotonic()
        bots, memory = subprocess.Popen([BIN / "aelyra-bots", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True), []
        while True:
            try:
                said, wrong = bots.communicate(timeout=max(10, seconds / 40))
                break
            except subprocess.TimeoutExpired:
                # Une longue durée se juge à la pente : un programme qui grossit sans fin finit par tomber.
                memory.append([round(time.monotonic() - start), {n: round(used(p.pid)[1], 1) for n, p in rig.running.items()}])
                if time.monotonic() > start + seconds + 120:
                    bots.kill()
                    raise
        span = time.monotonic() - start
        if bots.returncode:
            raise RuntimeError(wrong[-2000:])
        out = {"scene": scene, "machine": machine(), "set": {"zones": zones, "slots": slots, "beasts": beasts, "cuts_per_min": cuts, "lag_ms": lag, "jitter_ms": jitter, "loss": loss}, **json.loads(said), "memory_mb": memory}
        out["programs"] = {n: {"cpu": round((used(p.pid)[0] - before[n]) / span, 3), "mb": round(used(p.pid)[1])} for n, p in rig.running.items()}
        out["programs"]["joueurs simulés"] = {"cpu": round((sum(resource.getrusage(resource.RUSAGE_CHILDREN)[:2]) - spent) / span, 3), "mb": round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1e3)}
        m = rig.measures()
        out["realm"] = {k: m.get("aelyra_" + k, 0) for k in ("messages_in_total", "messages_out_total", "bytes_out_total", "transfers_total", "acts_total", "facts_total", "late_total", "lost_total",
                                                            "stale_total", "flooded_total", "malformed_total", "overflowed_total", "chat_dropped_total", "broken_total", "resets_total")}
        worked, count = m.get("aelyra_handle_seconds_sum", 0), m.get("aelyra_handle_seconds_count", 0)
        out["realm"]["handle_us"] = round(1e6 * worked / max(count, 1), 2)
        out["realm"]["queue_ms"] = {q: bucket(m, "aelyra_queue_seconds", float(q)) for q in ("0.5", "0.99")}
        out["zones"] = {n: [{k: r[k] for k in ("players", "bodies", "p50_ms", "p95_ms", "p99_ms", "worst_ms", "late", "out_kbit_s", "kills", "owed")} for r in rig.rows(n, "mesure")][-4:] for n in names}
        out["faults"] = [r["text"] for n in names for r in rig.rows(n, "défaut")][:20]
        rig.stop("livre")
        out["audit"] = (rig.rows("livre", "fin") or [{"audit": "pas de fin"}])[-1]["audit"]
        out["ledger"] = {k: v for r in rig.rows("livre", "mesure") for k, v in r.items() if k in ("busy", "worst_ms", "acts", "facts", "asks", "refused", "errors")}
    return out


def bucket(m, name, q):
    """Borne haute, en millisecondes, sous laquelle tombe cette part des mesures."""
    rows_ = sorted((float("inf") if le == "+Inf" else float(le), v) for le, v in ((re.search(r'le="([^"]+)"', k)[1], v) for k, v in m.items() if k.startswith(name + "_bucket")))
    total = rows_[-1][1] if rows_ else 0
    return next((round(le * 1000, 3) for le, v in rows_ if total and v >= q * total), None)


def brief(r):
    """L'essentiel d'un essai : attentes en millisecondes (la moitié, puis 95 sur cent), travail de chaque programme, promesses."""
    rows = ["%s, %d joueurs simulés, %.0f s, %s" % (r["scene"], r["players"], r["seconds"], json.dumps(r["set"])), r["machine"]]
    rows.append("  ".join("%s %s/%s" % (k, w["p50"], w["p95"]) for k, w in r["waits_ms"].items()))
    rows.append("  ".join("%s %.1f %% d'un cœur, %d Mo" % (n, 100 * p["cpu"], p["mb"]) for n, p in r["programs"].items()))
    for n, seen in r["zones"].items():
        if seen:
            z = max(seen, key=lambda z: z["players"])
            rows.append("%s : %d joueurs, %d corps, un pas %s/%s ms, au pire %s, en retard %d, %.0f kbit/s par joueur" % (
                n, z["players"], z["bodies"], z["p50_ms"], z["p95_ms"], z["worst_ms"], sum(s["late"] for s in seen), z["out_kbit_s"] / max(z["players"], 1)))
    if r["seconds"] > 600:
        half = r["memory_mb"][len(r["memory_mb"]) // 2:]
        rows.append("mémoire, de la moitié à la fin : " + "  ".join("%s %.1f puis %.1f Mo" % (n, half[0][1][n], half[-1][1][n]) for n in half[0][1]))
    rows.append("Royaume : %s µs par message, attente %s ms ; grand livre occupé %.1f %%, au pire %s ms" % (r["realm"]["handle_us"], r["realm"]["queue_ms"]["0.99"], 100 * r["ledger"].get("busy", 0), r["ledger"].get("worst_ms")))
    rows.append("  ".join("%s %d" % (k.replace("_total", ""), v) for k, v in r["realm"].items() if k.endswith("_total") and v))
    rows.append("promesses rompues %d, comptes faux %d, défauts %d %s" % (len(r["broken"]), len(r["audit"]), len(r["faults"]), (r["broken"] + r["audit"] + r["faults"])[:3]))
    return "\n".join(rows)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("scene", choices=CROWDS)
    for name, kind, value in (("players", int, 100), ("zones", int, 2), ("seconds", float, 45), ("slots", int, 8), ("beasts", int, 300), ("ramp", float, 40), ("cuts", float, .1), ("seed", int, 1), ("lag", float, 0), ("jitter", float, 0), ("loss", float, 0)):
        a.add_argument("--" + name, type=kind, default=value)
    a.add_argument("--brief", action="store_true")
    a.add_argument("--save", type=Path, help="garde tout le résultat dans ce fichier")
    args = vars(a.parse_args())
    short, save = args.pop("brief"), args.pop("save")
    result = run(**args)
    whole = json.dumps(result, ensure_ascii=False, indent=1)
    if save:
        save.write_text(whole, "utf-8")
    print(brief(result) if short else whole)
    resets = result["realm"]["resets_total"]
    if resets:
        print("%d lien repris parce qu'un serveur se taisait" % resets, file=sys.stderr)
    sys.exit(1 if result["broken"] or result["audit"] or result["faults"] or resets else 0)
