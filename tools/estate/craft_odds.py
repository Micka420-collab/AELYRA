"""Chances exactes de l'ouvrage soigné : python -m tools.estate.craft_odds

Aucun tirage ici. Tous les ouvrages possibles sont parcourus, avec la fonction même du
jeu (`careful.gesture`), et le meilleur geste est choisi à chaque fois. On lit donc ce
que donne une personne qui ne se trompe jamais : personne ne peut faire mieux.
"""
from functools import lru_cache
import sys

from .careful import GESTURES, gesture
from .world import Rules

WORTH = (0, 1, 2.2, 4)                             # ce que vaut chaque rang pour qui joue : monter compte de plus en plus


def odds(r, trade, need, hold, worth=WORTH):
    """Chance de chaque rang, du plus simple au chef-d'œuvre, en jouant au mieux."""
    top = r["grades"][-1]["care"]
    moods = {m["id"]: m for m in r["moods"]}
    share = lambda rows: tuple((m["id"], m["weight"] / sum(x["weight"] for x in rows)) for m in rows)
    free, good = share(r["moods"]), share([m for m in r["moods"] if m["id"] in r["restful"]])
    one = (((None, 1.0),))

    @lru_cache(maxsize=None)
    def best(hold, form, care, mood, after, last, signed):
        if hold <= 0:
            rank = sum(care >= g["care"] for g in r["grades"][1:]) if form >= need else 0
            return worth[rank], tuple(float(i == rank) for i in range(len(worth)))
        found = None
        for act in GESTURES:
            if act == "sign" and signed:
                continue
            h, f, c, l, s, fresh, rested = gesture(r, trade, (hold, form, care, moods[mood], last, signed), act)
            value, chances = 0.0, [0.0] * len(worth)
            for m, p in good if fresh else one:
                for n, q in good if rested else free:
                    v, d = best(h, min(f, need), min(c, top), m or after, n, l, s)      # au-delà des seuils, plus rien ne change
                    value += p * q * v
                    for i, x in enumerate(d):
                        chances[i] += p * q * x
            if found is None or value > found[0]:
                found = value, tuple(chances)
        return found
    out = [0.0] * len(worth)
    for m, p in free:
        for n, q in free:
            for i, x in enumerate(best(hold, 0, 0, m, n, "", False)[1]):
                out[i] += p * q * x
    return out


def main():
    r = Rules.load().crafts["work"]
    names = [g["name"] for g in r["grades"]]
    print("%-10s %-7s %-6s %-6s %s" % ("métier", "recette", "forme", "tenue", "  ".join("%13s" % n for n in names)))
    for level, need in enumerate(r["form_by_skill"], 1):
        if len(sys.argv) > 1 and str(level) not in sys.argv[1:]:
            continue
        alone = min(r["hold_max"], r["hold"] + sum(level >= x for x in r["hold_at_skill"]))
        for hold in sorted({alone, r["hold_max"]}):
            for trade in r["signatures"]:
                print("%-10s %-7d %-6d %-6d %s" % (trade, level, need, hold, "  ".join("%11.0f %%" % (100 * x) for x in odds(r, trade, need, hold))), flush=True)


if __name__ == "__main__":
    main()
