"""Écrit le livret de la garde-robe et recalcule la table `lift` à partir des données.

    python -m tools.evolution.render           met à jour docs/narration/GARDE_ROBE.md et experience.json
    python -m tools.evolution.render --check   échoue si l'un des deux n'est plus à jour
"""
import sys

from ..story.data import DATA, dumps, read
from ..story.render import FOLDER, Reader
from ..interface.catalogue import RARITIES
from . import check
from . import rules as R

TARGET, TABLE = FOLDER / "GARDE_ROBE.md", DATA / "experience.json"
NOTICE = ("Ce livret est produit par `python -m tools.evolution.render` depuis `design/data`. Corriger les données, puis relancer la commande. Les règles tournent dans le modèle du "
          "serveur, `tools/estate`. Les modèles 3D, les écrans et la mise en jeu dans Unreal restent à faire. Il dévoile tout.")
# Comment dire ce qu'il faut faire : quand la source nomme ce qu'elle veut, puis quand elle le compte.
FACTS = {"quest": ("finir %s", ""), "vote": ("donner sa voix au vote %s", "donner sa voix à %s"), "dungeon": ("finir %s à pleine difficulté", "finir %s différents à pleine difficulté"),
         "alone": ("finir %s sans personne avec soi", "finir %s différents sans personne avec soi"), "event": ("passer %s à %s", ""), "ruin": ("", "lire %s"), "mission": ("", "rendre %s différentes"),
         "crossing": ("", "être là à %s différentes"), "birth": ("", "veiller la naissance de %s différentes"), "recipe": ("", "réussir %s différentes"), "work": ("", "faire graver son nom sur %s")}
SIDES = {"front": "face", "side": "côté", "back": "dos"}


class Wardrobe(Reader):
    """Le lecteur de l'histoire, avec les mots des plaques et des tenues."""

    def __init__(self, data):
        super().__init__(data)
        self.e, self.o, self.x = data["evolution"], data["outfits"], data["experience"]
        self.pieces = {p["id"]: p for p in self.o["pieces"]}
        self.prints, self.signs = ({row["id"]: row for row in self.o[k]} for k in ("prints", "signs"))
        self.titles = {t["id"]: t for t in self.e["titles"]}

    def noticed(self, row):
        return [self.line({"when": None, **x}) for x in row["noticed"]]

    def names(self, kind, ids):
        """Noms de ce qu'il faut avoir fait, en français."""
        d = self.data
        name = {"quest": lambda i: d["quests"][i]["title"], "vote": lambda i: d["choices"][i]["title"], "event": lambda i: d["events"][i]["name"]}.get(kind, lambda i: self.say(d["dungeons"][i]["title"]))
        return " ou ".join("« %s »" % self.say(name(i)) for i in ids)

    def source(self, row):
        """Comment une tenue se gagne, en une ligne."""
        s = row["source"]
        if s["kind"] == "sewn":
            goods = ", ".join("%s × %d" % (self.data["items"][i["item_id"]]["name"], i["qty"]) for i in s["items"])
            return f'à faire coudre par {self.npc(s["npc"])} : {goods} et {s["gold"]} or, après « {self.data["quests"][s["quest"]]["title"]} »'
        (named, counted), many = FACTS[s["kind"]], f'{s["count"]} {self.o["rules"]["units"][s["kind"]][s["count"] > 1]}'
        if type(s["ids"]) is not list:
            return counted % many
        which = self.names(s["kind"], s["ids"])
        return named % ((many, which) if s["kind"] == "event" else which)


def number(n):
    """Un nombre comme on l'écrit en français : 1 500, 3,5."""
    return f"{n:,}".replace(",", " ").replace(".", ",")


def size(row):
    return " × ".join(number(row["size_cm"][k]) for k in ("height", "width", "depth")) + " cm"


def small(text):
    """Une phrase reprise au milieu d'une autre."""
    return text[0].lower() + text[1:].rstrip(".")


def level_pages(r):
    rules, cap = r.x["rules"], r.x["rules"]["cap_level"]
    opened = {p["level"]: p["name"] for p in r.e["plates"]}
    out = ["## Monter de niveau", "", rules["text"] + " " + rules["curve_text"], "", "| Niveau | Points en tout | Plaque qui s'ouvre |", "|---:|---:|---|"]
    out += [f"| {n} | {number(R.needed(r.x, n))} | {opened.get(n, '')} |" for n in range(1, cap + 1)]
    out += ["", rules["cap_text"], "", "| Ce que l'on fait | Première fois | Ensuite | Limite |", "|---|---:|---:|---|"]
    for g in r.x["gains"]:
        limit = f'{g["per_day"]} par jour' if g.get("per_day") else f'{g["per_week"]} par semaine' if g.get("per_week") else ""
        out.append(f'| {g["text"]} | {g["points"]} | {g.get("again", 0)} | {limit} |')
    skipped = " et ".join(f'« {r.data["quests"][q]["title"]} »' for q in rules["lift_exceptions"])
    return [*out, "", rules["gap_text"], "", rules["lift_text"] + f" {rules['lift_exceptions_text']} Ce sont {skipped}.", "",
            "Ne rapportent jamais rien : " + ", ".join(rules["never_from"]) + ".", ""]


def plate_pages(r):
    rules, see = r.e["rules"], r.e["rules"]["readable"]
    out = ["## Les neuf plaques", "", rules["grow_text"] + " " + rules["in_front"], "",
           "Trois tailles pendant la pousse : " + ", ".join(f'{g["name"].lower()} ({round(g["scale"] * 100)} %)' for g in rules["growth"]) + ". "
           f'Chaque plaque se distingue encore à {see["at_m"]} mètres sur un écran de {see["screen_px"]} lignes, face, dos ou côté.', "", rules["words_text"], "",
           "Plaques et tenues se taillent sur les cinq héros que l'on joue : " + ", ".join(r.data["heroes"].values()) + ".", ""]
    for p in r.e["plates"]:
        titan = r.data["titans"][p["titan_id"]] if p["titan_id"] else None
        area = ", ".join(f"{SIDES[k]} {v}" for k, v in p["target_cm2"].items())
        out += [f'### Niveau {p["level"]} : {p["name"]}', "", r.say(p["text"]), "",
                f'- **Vient de** : {titan["name"] + ", dont le mot est « " + r.say(titan["word"]) + " »" if titan else "personne d’autre que toi"} `{p["id"]}`',
                f'- **Place** : {r.say(p["place"])}', f'- **Forme** : {r.say(p["draws"])}', *(f"- {r.say(t)}" for t in p["traits"]),
                f'- **Avec la tenue de l\'école** : {r.say(p["fits"])}',
                f'- **Modèle** : {size(p)}, {number(p["triangles"])} triangles, {", ".join(p["materials"])}, `{p["colors"]["main"]}` et `{p["colors"]["trim"]}`. Surface visible en cm² : {area}.',
                f'- **Écarté** : {r.say(p["rejected"])}', *r.noticed(p), ""]
    out += ["### Sous les plaques, la tenue de ton école", "", "La coupe et la couleur de chaque école restent les mêmes : on reconnaît un Brise-Strate à trente mètres. Ce sont l'usure, les reprises et la broderie qui changent, trois fois.", ""]
    for s in r.e["stages"]:
        parts = ", ".join(f"{k} : {v}" for k, v in s["parts"].items())
        out += [f'- **{s["name"]}**, dès le niveau {s["from_level"]}. {r.say(s["text"])} {s["draws"]} ({parts}.)']
    return [*out, ""]


def thread_pages(r):
    e = r.e
    out = ["## Le fil des exploits", "", e["light"]["place"] + " " + e["light"]["without_color"], "", "| Exploits | Fil | Point | Plaques remplies | Lumière |", "|---:|---|---|---:|---|"]
    out += [f'| {k["feats"]} | **{k["name"]}** `{k["color"]}` | {k["stitch"]} | {k["inlay_percent"]} % | {(k["light"] or {"text": "aucune"})["text"]} |' for k in e["ranks"]]
    out += ["", *(f'- {k["name"]} : {k["text"]}' for k in e["ranks"]), "", *(x for k in e["ranks"] for x in r.noticed(k)), "",
            "En combat, la lumière ne bouge plus. Pendant une scène d'histoire, elle s'éteint. Rien n'est jamais dessiné au sol : le sol appartient aux dangers.", "",
            "| Exploit | Ce qu'il faut faire | Rareté | Titre |", "|---|---|---|---|"]
    out += [f'| {f["name"]} | {f["hint"]} | {RARITIES[f["rarity"]]} | {r.titles[f["title_id"]]["name"]} |' for f in e["feats"]]
    c = e["champion"]
    return [*out, "", "### Pleine mer", "", " ".join((c["text"], c["tie"], c["empty"])), "", c["steps"]["draws"] + " " + c["steps"]["why"], ""]


def age_pages(r):
    e, k = r.e, r.e["knots"]
    out = ["## L'ancienneté", "", " ".join((k["text"], k["first_text"], k["place"])), "", e["rules"]["finished_text"], "", "| Nœuds | Nom | |", "|---:|---|---|"]
    out += [f'| {a["knots"]} | **{a["name"]}** | {a["text"]} |' for a in e["ages"]] + ["", *(x for a in e["ages"] for x in r.noticed(a)), ""]
    out += ["## Les pièces des villes", "", e["patches"]["text"] + " " + e["patches"]["place"], "", "| Ville | Signe | Couleurs | Comment |", "|---|---|---|---|"]
    for p in e["patches"]["records"]:
        s = p["source"]
        how = f'terminer {r.names("quest", s["ids"])}' if s["kind"] == "quest" else "finir quelque chose à : " + ", ".join(r.data["zones"][z]["name"] for z in s["ids"])
        out.append(f'| {r.data["titans"][p["titan_id"]]["name"]} | {r.signs[p["sign"]]["draws"]} | `{p["main"]}` `{p["trim"]}` | {how} |')
    out += ["", "## Les titres", "", "Un seul se porte à la fois, sous le nom. On peut aussi n'en montrer aucun.", "", "| Titre | Rareté | Comment | |", "|---|---|---|---|"]
    order = list(RARITIES)
    return out + [f'| **{t["name"]}** | {RARITIES[t["rarity"]]} | {t["hint"]} | {t["text"]} |' for t in sorted(e["titles"], key=lambda t: order.index(t["rarity"]))] + [""]


def moment_pages(r):
    rules = r.e["moment_rules"]
    out = ["## Les quatre petites scènes", "", rules["wait"] + " Chacune se passe d'une touche. Jamais " + ", ni ".join(rules["never"]) + ".", ""]
    for m in r.e["moments"]:
        out += [f'- **Quand {m["when"]}** ({m["seconds"]} s, vue à {m["seen_within_m"]} m) `{m["id"]}`. {r.say(m["text"])} *Son : {r.say(m["sound"])}*']
    return [*out, ""]


FROM = {"neck": "du cou", "shoulder": "de l'épaule"}
TO = {"belt": "à la ceinture", "thigh": "à mi-cuisse", "knee": "au genou", "calf": "au mollet"}
CAPE = {"replaces": "Prend la place de la cape de l'école.", "sewn": "Cousue à la cape de l'école, qui reste."}


def moves(piece, rules):
    """Comment une pièce bouge sans rien traverser."""
    k = piece["contact"]
    if k["moves"] == "still":
        return [f'- **Contact** : ne bouge pas seule. {k["text"]}']
    if k["moves"] == "hangs":
        return [f'- **Contact** : balance de {k["swing_deg"]} degrés au plus. {k["text"]}']
    hem = next(b["cm"] for b in rules["body"] if b["id"] == k["from"]) - piece["size_cm"]["height"]
    return [f'- **Contact** : étoffe qui flotte, {FROM[k["from"]]} {TO[k["to"]]}, l\'ourlet à {number(hem)} cm du sol. {CAPE[k["cape"]]}',
            f'- **Jambes** : {k["legs"]}', f'- **Banc et selle** : {k["seat"]}', f'- **Bras et arme** : {k["arms"]}']


def contact_pages(r):
    c = r.o["rules"]["contact"]
    return ["### Rien ne traverse rien", "", c["text"] + " Sur une image arrêtée, un millimètre de trop est un défaut, pas un détail.", "",
            *(f"- {c[k]}" for k in ("one_cloth", "pinned", "one_per_place", "cord")),
            "- Du plus près du corps au plus loin : " + ", ".join(c["over"]) + ".",
            f'- Une étoffe touche ' + ", ".join(c["touches"]) + f' : elle glisse dessus, à {c["gap_mm"]["cloth"]} mm. Une pièce rigide garde {c["gap_mm"]["rigid"]} mm.',
            f'- Un ourlet reste à {c["hem_min_cm"]} cm du sol au moins. Ce qui pend balance de {c["swing_max_deg"]} degrés au plus.',
            "- À essayer image par image : " + ", ".join(m["name"] for m in c["moves"]) + ". " + c["tried_on"], "",
            f'Hauteurs sur le squelette commun, {c["height_cm"]} cm debout. Cou, hanche, genou et cheville sont des os, les autres repères sont placés entre eux : ' + ", ".join(f'{b["name"]} {b["cm"]}' for b in c["body"]) + f'. Statut : {c["status"]}.', ""]


def outfit_pages(r):
    o, rules = r.o, r.o["rules"]
    mend = rules["mend"]
    out = ["## Les tenues", "", rules["text"] + " " + rules["lost_text"], "",
           mend["text"] + " Tarif : " + " ; ".join(f'{RARITIES[k].lower()}, {mend["gold"][k]} or et {mend["days"][k]} jours' for k in mend["gold"]) + ". " + rules["mark"]["draws"] + " " + rules["mark"]["text"], "",
           f'**{rules["button"]["name"]}.** {rules["button"]["before"]} Après « {r.data["quests"][rules["button"]["quest"]]["title"]} » : {rules["button"]["after"]} Il change de matière selon l\'année où la tenue a été gagnée : '
           + ", ".join(rules["button"]["materials_by_year"]) + ".", "", *contact_pages(r), "### Les pièces", ""]
    for p in o["pieces"]:
        lit = ", éclaire" if p["glow"] else ""
        out += [f'**{p["name"]}** `{p["id"]}`. {p["use"]}', "", f'- **Place** : {p["place"]}', *(f"- {t}" for t in p["traits"]), *moves(p, rules["contact"]),
                f'- **Modèle** : {size(p)}, {number(p["triangles"])} triangles au plus, {", ".join(p["materials"])}, {p["wear"]}{lit}', f'- **D\'après** : {p["inspired_by"]}', f'- **Écarté** : {p["rejected"]}', ""]
    out += ["### Les tenues, une par une", ""]
    for group, title in rules["groups"].items():
        out += [f"#### {title}", ""]
        for row in (x for x in o["records"] if x["group"] == group):
            out += [f'**{row["name"]}** `{row["id"]}`, {RARITIES[row["rarity"]].lower()}. {r.say(row["text"])}', "",
                    f'- **Se gagne** : {r.source(row)}, dès la semaine {row["opens_week"]}' + (", la première année seulement" if row.get("first_year_only") else ""),
                    f'- **Dans l\'armoire, avant** : {r.say(row["hint"])}', f'- **Pièces** : {", ".join(r.pieces[p]["name"].lower() for p in row["pieces"])}']
            for x in row["looks"]:
                extra = [f'lumière `{x["glow"]}`'] if x.get("glow") else []
                extra += [f'signe : {small(r.signs[x["sign"]]["draws"])}'] if x.get("sign") else []
                extra += ["les quatre motifs des votes, dans l'ordre" if x["print"] == "bands" else f'motif : {small(r.prints[x["print"]]["draws"])}'] if x.get("print") else []
                extra += [r.when(x["when"])] if x.get("when") else []
                out.append(f'- *{x["name"]}* : `{x["main"]}` et `{x["trim"]}`' + "".join(f", {e}" for e in extra))
            out += [*r.noticed(row), ""]
    out += ["### Les souvenirs du trousseau", "", "Un par donjon fini sans personne avec soi.", ""]
    return out + [f'- {r.say(r.data["dungeons"][k["dungeon_id"]]["title"])} : **{k["name"].lower()}**. {k["draws"]}' for k in o["keepsakes"]]


def booklet(data):
    r = Wardrobe(data)
    found = {"molt_plates": "monter de niveau, puis attendre", "glowing_thread": "les donjons, seul ou à plusieurs", "knotted_cord": "être là trois jours par marée", "odd_button": "gagner une tenue la première année",
             "city_patches": "rendre service dans chaque ville", "wet_steps": "finir sans aide plus de donjons que tout le monde", "titles": "quêtes, voyages, savoir-faire, exploits"}
    out = ["# La Mue : plaques, fil, nœuds et tenues", "", NOTICE, "", f'**{r.e["rules"]["name"]}.** {r.e["rules"]["text"]} Rien de tout cela ne change une statistique, ne s\'achète, ne se tire au sort ni ne s\'échange.', "",
           "## Ce que l'on voit sur quelqu'un", "", "| Signe | Ce qu'il dit | Comment on l'obtient |", "|---|---|---|"]
    out += [f'| {s["draws"]} | {s["says"]} | {found[s["id"]]} |' for s in r.e["signs"]]
    out += ["", "La boutique payante ne vend aucun de ces signes, ni rien qui y ressemble. Tomber ne retire rien de ce tableau : seule la tenue portée peut rester sur place.", ""]
    for part in (level_pages, plate_pages, thread_pages, age_pages, moment_pages, outfit_pages):
        out += part(r)
    return ("\n".join(out).rstrip() + "\n").replace("'", "’")


def files(data):
    """Chaque fichier produit, et le texte qu'il doit avoir."""
    table = read(TABLE)
    table["lift"] = data["experience"]["lift"] = check.lift_table(data)
    return {TABLE: dumps(table), TARGET: booklet(data)}


if __name__ == "__main__":
    stale = []
    for path, text in files(check.load()).items():
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            stale.append(path.name)
            if "--check" not in sys.argv[1:]:
                path.write_text(text, encoding="utf-8", newline="\n")
    if stale and "--check" in sys.argv[1:]:
        sys.exit(f'Périmé, lancer python -m tools.evolution.render : {", ".join(stale)}')
    print(f'OK : livret et table à jour{", réécrits : " + ", ".join(stale) if stale else ""}.')
