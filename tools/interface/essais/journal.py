"""Le journal, sur toute l'histoire jouée par le moteur de quêtes de référence."""
import heapq
import math

from ..parcours import play

ECRAN = "Journal"
FIRST = "q_quay_murmurs"

# Allées du quai des Marées, relevées sur la carte peinte : mètres d'Unreal, y vers le sud. Sert à l'essai seulement ; dans le jeu,
# le chemin vient de la navigation d'Unreal.
QUAY = {"jetee": (-164.5, 27.0), "rampe": (-164.5, 15.0), "pont": (-163.5, 7.6), "phare": (-179.0, 7.0), "tour": (-179.5, -1.0),
        "etals": (-152.3, 6.9), "seuil": (-152.2, -0.4), "erables": (-155.6, -2.6), "jardin": (-156.6, -6.6), "milieu": (-142.2, 6.6),
        "place": (-141.6, -0.6), "rose": (-139.1, -3.6), "rue": (-128.0, -1.6), "halle": (-118.4, 7.4), "parvis": (-107.0, 7.6)}
STREETS = ("jetee rampe", "rampe pont", "pont phare", "phare tour", "pont etals", "etals seuil", "seuil erables", "erables jardin",
           "etals milieu", "milieu place", "place rose", "rose rue", "rue halle", "milieu halle", "halle parvis")


def way(start, goal):
    """Plus court chemin par les allées, arrondi aux tournants."""
    links = {name: [] for name in QUAY}
    for street in STREETS:
        a, b = street.split()
        d = math.dist(QUAY[a], QUAY[b])
        links[a].append((b, d))
        links[b].append((a, d))
    first, last = (min(QUAY, key=lambda n: math.dist(QUAY[n], p)) for p in (start, goal))
    heap, done = [(0.0, first, (first,))], set()
    while heap:
        far, name, path = heapq.heappop(heap)
        if name == last:
            break
        if name in done:
            continue
        done.add(name)
        for other, d in links[name]:
            heapq.heappush(heap, (far + d, other, (*path, other)))
    line = [tuple(start), *(QUAY[n] for n in path if math.dist(QUAY[n], start) > 1), tuple(goal)]
    for _ in range(3):                                     # coins adoucis (Chaikin), extrémités gardées
        soft = [line[0]]
        for a, b in zip(line, line[1:]):
            soft += [tuple(.75 * u + .25 * v for u, v in zip(a, b)), tuple(.25 * u + .75 * v for u, v in zip(a, b))]
        line = [*soft, line[-1]]
    return [[round(v, 2) for v in p] for p in line]


def build(places, voie):
    start, moments, _ = play(voie, places=places.find)
    begin = next(i + 1 for i, m in enumerate(moments) if m["quetes"][0]["id"] == FIRST and len(m["quetes"][0].get("steps", ())) > 1)
    goal = next(q for q in moments[begin - 1]["quetes"] if q["id"] == FIRST).get("at")
    painted = any("nom" in p for p in places.known.get("orea_quay", ()))
    goals = sorted({tuple(q["at"]) for m in ({"quetes": start}, *moments) for q in m["quetes"] if q.get("zone") == "orea_quay" and q.get("at")})
    if painted:
        who = {"zone": "orea_quay", "x": QUAY["jetee"][0], "y": QUAY["jetee"][1], "yaw": -math.pi / 2}
        ways = {f"{x:g},{y:g}": way(QUAY["jetee"], (x, y)) for x, y in goals}
    else:                                                  # sans la carte peinte : un repère carré, un chemin coudé
        x, y = goal or (0.0, 0.0)
        who = {"zone": "orea_quay", "x": x - 24.0, "y": y - 10.0, "yaw": 0.6}
        ways = {f"{a:g},{b:g}": [[who["x"], who["y"]], [(who["x"] + a) / 2, who["y"]], [a, b]] for a, b in goals}
    path = ways.get(f"{goal[0]:g},{goal[1]:g}", []) if goal else []
    return {"depart": start, "moments": moments, "debut": begin, "suivie": FIRST, "heros": who, "chemin": path, "chemins": ways}
