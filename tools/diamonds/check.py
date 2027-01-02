"""Vérifie les diamants et leurs frontières avec le jeu : python -m tools.diamonds.check"""
from collections import Counter
import json
import re
import sys
import unicodedata

from ..combat.reference import Reference
from ..estate.world import Refused
from .catalog import DATA, ENGRAVING_MAX, ROOT, STATES, VOW_MAX, Catalog, dump, reached
from .vows import PARTS, clock

DESIGN = ROOT / "design"
# Ce qu'un objet de la vitrine ne dit jamais de lui. Il est rare et il se mérite : ces mots-là sont permis, pas ceux-ci.
FORBIDDEN = {
    "une puissance": "puissance puissant puissante dégât dégâts vitesse bonus critique critiques portée soin soins soigne protège protection armure résistance attaque attaques statistique statistiques invincible imbattable endurance expérience butin",
    "un hasard": "loterie tirage aléatoire chance chances surprise pochette",
    "une urgence": "bientôt vite offre promo promotion solde rabais stock limité limitée exclusif exclusive collector",
}
# Signes réservés à ce qui ne se gagne qu'en jeu, sous le nom que leur donne `evolution.json`. Un diamant s'achète aussi : aucun objet de la vitrine ne les porte.
RESERVED = {
    "molt_plates": r"\bmues?\b",
    "glowing_thread": r"\b(fils?|coutures?|surpiqûres?|broderies?|brodée?s?|points?|motifs?)\b[^.]*\b(lumineux|lumineuses?|lumière|lueurs?|luit|luisent|luisant|brille|brillent|éclaire|éclairent|scintille|scintillent)\b",
    "knotted_cord": r"\b(cordelettes?|cordes?|cordons?|ficelles?)\b[^.]*\b(nœuds?|nouée?s?|ceinture|ceinturon)\b",
    "odd_button": r"\bboutons?\b|\bboutonnières?\b",
    "city_patches": r"\b(pièces?|écussons?|carrés?|morceaux?)\b[^.]*\b(manches?|bras)\b",
    "wet_steps": r"\b(pas|traces?|empreintes?|semelles?)\b[^.]*\b(mouillée?s?|humides?|trempée?s?|flaques?)\b",
    "titles": r"\btitres?\b|\bsous (le|ton|son) nom\b",
}


def plain(text):
    """Minuscules, sans accents ni ponctuation : deux écritures du même nom se ressemblent enfin."""
    flat = unicodedata.normalize("NFKD", text.casefold().replace("œ", "oe").replace("æ", "ae"))
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in flat if not unicodedata.combining(c))))


def names(design=DESIGN):
    """Tous les noms et identifiants des autres données du jeu."""
    out = {}

    def walk(value, file):
        if type(value) is dict:
            for key in ("id", "name"):
                if type(value.get(key)) is str:
                    out.setdefault(plain(value[key]), file)
            for part in value.values():
                walk(part, file)
        elif type(value) is list:
            for part in value:
                walk(part, file)
    for file in sorted((design / "data").rglob("*.json")):
        if file != design / "data" / DATA.name:
            walk(json.loads(file.read_text("utf-8")), file.name)
    return out


def problems(c, ref=None, design=DESIGN):
    """Fautes des données, puis tout ce qui les ferait contredire le jeu. Vide si tout va bien."""
    ref, bad, raw = ref or Reference.load(), [], c.raw

    def ok(cond, text):
        if not cond:
            bad.append(text)

    # -- les paroles
    parts = {x["id"]: x["text"] for x in raw["parts"]}
    ok(set(parts) == set(PARTS), "il faut un texte pour chaque partie que le serveur sait constater")
    made = Counter(frozenset(w["parts"]) for w in c.words.values())
    ok(max(made.values()) == 1, "deux paroles demandent la même chose")
    ok(len({plain(w["name"]) for w in c.words.values()}) == len(c.words), "deux paroles portent le même nom")
    for i, w in c.words.items():
        ok(len(set(w["parts"])) == len(w["parts"]) and not {"alone", "one_less"} <= set(w["parts"]), i + " : parties en double ou contraires")
        ok(("{temps}" in w["text"]) == ("in_time" in w["parts"]), i + " : le temps se dit dans le texte, et seulement s’il compte")
        ok(len(w["text"].replace("{temps}", clock(3599))) <= VOW_MAX, i + " : texte trop long une fois le temps écrit")
        ok(any(c.pays[d].get(i) for d in c.pays), i + " : aucune porte ne la propose")
    least = [b["least_percent"] for b in raw["bands"]]
    gems = [b["diamonds"] for b in raw["bands"]]
    ok(least == sorted(set(least), reverse=True) and least[-1] == 0, "les paliers descendent jusqu’à zéro")
    ok(gems[0] == gems[-1] == 0 and gems[1:-1] == sorted(gems[1:-1]) and min(gems[1:-1], default=0) > 0, "trop facile ou jamais réussi ne rapporte rien ; entre les deux, plus c’est dur, plus cela rapporte")

    # -- les portes
    ok(set(c.doors) == set(ref.dungeons), "chaque donjon a sa porte ici, et rien d’autre")
    for d in set(c.doors) & set(ref.dungeons):
        row, name = c.doors[d], ref.dungeons[d]["name"]
        ok(set(row["success"]) == set(c.words), d + " : il manque la réussite d’une parole")
        for i, (expert, usual) in row["success"].items():
            ok(expert + 15 >= usual, "%s : « %s » serait plus facile aux joueurs ordinaires" % (d, c.words[i]["name"]) if i in c.words else d + " : parole inconnue")
        for i in c.pays[d]:
            ok(len("%s · %s" % (c.words[i]["name"], name)) <= ENGRAVING_MAX, "%s, %s : gravure trop longue" % (d, i))
        ok(any(not c.words[i]["weekly"] for i in c.pays[d]), d + " : aucune parole à donner avant que les semaines passent")

    # -- les semaines : une nouveauté par semaine pendant un an, jamais la même deux fois, jamais deux fois de suite au même endroit
    ok(len(c.weeks) == 52 and len(set(c.weeks)) == 52, "il faut cinquante-deux semaines différentes")
    for at, (door, word) in enumerate(c.weeks):
        ok(c.words.get(word, {}).get("weekly") and c.pays.get(door, {}).get(word), "semaine %d : rien à y gagner" % (at + 1))
        last = {d for d, _ in c.weeks[max(0, at - 2):at]}
        ok(door not in last, "semaine %d : encore la même porte" % (at + 1))
        left = [ref.dungeons[d]["recommended_level"] for d, row in c.pays.items() for i in row if d in ref.dungeons and d not in last and c.words[i]["weekly"] and (d, i) not in c.weeks[:at]]
        ok(door not in ref.dungeons or ref.dungeons[door]["recommended_level"] <= max(min(left, default=0), reached(at)), "semaine %d : presque personne n’a encore le niveau de cette porte" % (at + 1))

    # -- la vitrine
    zone = next((z for z in json.loads((design / "data" / "zones.json").read_text("utf-8"))["records"] if z["id"] == c.place["zone_id"]), None)
    ok(zone is not None and zone["risk"] == "safe", "la vitrine se tient dans un lieu sûr")
    taken, endings = names(design), tuple(plain(f["ending"]) for f in json.loads((design / "data" / "name_origins.json").read_text("utf-8"))["rules"]["families"])
    ok(len({plain(x["name"]) for x in c.objects.values()}) == len(c.objects), "deux objets portent le même nom")
    for i, x in (*c.objects.items(), (c.place["id"], c.place)):
        for said in (i, x["name"]):
            ok(plain(said) not in taken, "%s : « %s » existe déjà dans %s" % (i, said, taken.get(plain(said))))
        ok(not any(word.endswith(endings) for word in plain(x["name"]).split()), "%s : « %s » se termine comme un nom de personnage" % (i, x["name"]))
    evolution = design / "data" / "evolution.json"                       # un signe ajouté là-bas doit l'être ici, sinon il pourrait s'acheter
    ok(not evolution.exists() or {s["id"] for s in json.loads(evolution.read_text("utf-8"))["signs"]} == set(RESERVED), "les signes réservés ne sont plus ceux de evolution.json")
    for i, x in c.objects.items():
        texts = [x["name"], x["text"], x["does"], *x["traits"]]
        for what, words in FORBIDDEN.items():
            found = [w for w in words.split() if any(w in re.findall(r"[a-zà-öø-ÿœ]+", t.casefold()) for t in texts)]
            ok(not found, "%s : promet %s (« %s »)" % (i, what, ", ".join(found)))
        for sign, pattern in RESERVED.items():
            ok(not any(re.search(pattern, t.casefold()) for t in texts), "%s : porte un signe réservé à ce qui se gagne en jeu (%s)" % (i, sign))
        ok(len(x["traits"]) >= 3 and len(x["rejected"]) >= 2, i + " : il faut trois traits d’AELYRA et deux pistes écartées")
        ok(STATES.index(x["state"]) < STATES.index("mesh_draft") or {"source", "rights_review"} <= set(x), i + " : un modèle existe, il faut dire d’où il vient et où en est la relecture de ses droits")
        ok("source" not in x or (ROOT / x["source"]).exists(), i + " : « source » ne mène à rien")
        ok(x["state"] != "approved" or x.get("rights_review") == "done", i + " : approuvé sans que ses droits aient été relus")
    # Tout ce qui est en vitrine doit pouvoir se gagner en jouant, sans rien payer et sans attendre une année de plus.
    stock = sum(n for d, row in c.pays.items() for i, n in row.items() if not c.words[i]["weekly"] or (d, i) in c.weeks)      # pas `c.stock()` : une semaine fausse y lèverait une erreur, au lieu d’être dite plus haut
    ok(sum(x["price"] for x in c.objects.values()) <= stock, "la vitrine coûte plus que tous les diamants que le jeu peut donner (%d)" % stock)
    ok(c.open == (raw["status"] == "open"), "la vitrine est ouverte ou fermée, pas les deux")
    ok(not c.open or any(x["state"] == "approved" for x in c.objects.values()), "une vitrine ouverte a quelque chose à montrer")
    return bad


def main():
    try:
        text = DATA.read_text("utf-8")
        c = Catalog.load()
        bad = problems(c) + ([] if dump(c.raw) == text else ["le fichier n’est pas écrit comme `catalog.dump` l’écrit : relance measure --write, ou remets une fiche par ligne"])
    except (Refused, KeyError, OSError, ValueError) as error:
        bad = ["données illisibles : %s" % (error or repr(error))]
    if bad:
        print("\n".join("ERREUR : " + x for x in bad))
        return 1
    always, weekly = c.stock()
    print("OK : %d portes, %d paroles, %d diamants à gagner dès l’ouverture et %d au fil des semaines ; %d objets pour %d diamants, %d en vente, vitrine %s." % (
        len(c.doors), len(c.words), always, weekly, len(c.objects), sum(x["price"] for x in c.objects.values()), sum(map(c.on_sale, c.objects)), "ouverte" if c.open else "fermée"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
