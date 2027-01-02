"""Règles pures : aucune ne garde d'état, et aucun nombre du jeu n'est écrit ici, ils viennent des tables."""
from math import isqrt


# -- niveaux --------------------------------------------------------------------
def needed(x, level):
    """Points à réunir en tout pour atteindre ce niveau."""
    return x["rules"]["square"] * (level - 1) ** 2


def level_of(x, points):
    return min(x["rules"]["cap_level"], 1 + isqrt(points // x["rules"]["square"]))


def lift(x, mains):
    """Points que garantit la fin de chaque quête principale. `mains` : (quête, niveau demandé), dans l'ordre de l'année.

    Finir une quête porte au moins au niveau de la suivante. Une marche plus haute se prépare de loin :
    la part qui revient à chaque quête ne dépasse jamais `lift_max`."""
    out, best = {}, 0
    for i, (qid, _) in enumerate(mains):
        best = max([best] + [needed(x, level) - k * x["rules"]["lift_max"] for k, (_, level) in enumerate(mains[i + 1:])])
        out[qid] = best
    return out


def too_easy(x, level, against):
    """Vrai si l'on dépasse de trop loin ce que l'on vient de vaincre."""
    return level - against > x["rules"]["gap_levels"]


# -- ce qui pousse et ce qui se compte ------------------------------------------
def reached(rows, key, value):
    """Dernière ligne dont le seuil `key` est atteint. Les lignes vont du plus petit seuil au plus grand."""
    return [row for row in rows if row[key] <= value][-1]


def ripe(opened, hours):
    """Heure où chaque plaque sera entière. Une seule pousse à la fois, dans l'ordre où elles s'ouvrent."""
    out, free = [], float("-inf")
    for at in opened:
        free = max(at, free) + hours
        out.append(free)
    return out


def growth(opened, now, hours):
    """Plaques entières, puis part de celle qui pousse, ou None."""
    ends = ripe(opened, hours)
    full = sum(end <= now for end in ends)
    return full, None if full == len(ends) else max(0.0, 1 - (ends[full] - now) / hours)


def have(source, done, groups):
    """Où l'on en est, sans dépasser ce qui est demandé. `done` : les identifiants déjà faits, ou un nombre."""
    if type(done) is not int:
        ids = groups.get(source["ids"], source["ids"]) if type(source["ids"]) is str else source["ids"]
        done = len(done) if ids == "all" else sum(one.partition(":")[0] in ids for one in done)      # « e_03:64 » : la fête, puis le jour
    return min(done, source["count"])
