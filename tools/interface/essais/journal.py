"""Le journal, sur toute l'histoire jouée par le moteur de quêtes de référence."""
from ..parcours import play

ECRAN = "Journal"
FIRST = "q_quay_murmurs"


def hero(places):
    """Personnage et chemin d'essai : le jeu donnera la vraie position et le vrai chemin."""
    goal = places.find("orea_quay", "") or [0.0, 0.0]
    known = places.known.get("orea_quay") or []
    start = next(([p["x"], p["y"]] for p in known if p.get("depart")), [goal[0] - 24.0, goal[1] - 10.0])
    return {"zone": "orea_quay", "x": start[0], "y": start[1], "yaw": 0.6}


def build(places, voie):
    start, moments, _ = play(voie, places=places.find)
    begin = next(i + 1 for i, m in enumerate(moments) if m["quetes"][0]["id"] == FIRST and len(m["quetes"][0].get("steps", ())) > 1)
    who = hero(places)
    goal = next(q for q in moments[begin - 1]["quetes"] if q["id"] == FIRST).get("at")       # absent si la carte n'existe pas
    path = places.known.get("orea_quay_chemin") or ([[who["x"], who["y"]], [(who["x"] + goal[0]) / 2, who["y"]], goal] if goal else [])
    return {"depart": start, "moments": moments, "debut": begin, "suivie": FIRST, "heros": who, "chemin": path}
