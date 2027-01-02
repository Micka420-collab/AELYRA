"""Les trois personnages que l'on suit, et les cinq que l'on joue.

Le joueur est l'un des cinq héros, avec son propre passé. Sa voie dit seulement qui « tient sa corde » : Toumandre,
Voltebrise ou Arpemonde, trois habitants d'Oréa. Leur Ordre, leur famille et leur serment sont à eux. Ce contrôle refuse
une scène qui prendrait le joueur pour l'un des trois, une scène de voie d'où son guide serait absent, et une étape qui
parlerait à une voie sans rien dire aux deux autres.
"""
import re

from . import texts
from .data import VOIES
from .explore import check

THEIRS = ("ordre|famille|ancêtres?|aïeule?s?|grand-mère|maîtres?|maîtresse|doyenne|serment|boussole|garde|lame|épée|fouet|manteau|lignée|clan|école|"
          "élèves|recrues|sœurs|frères|métier")
TAKEN_FOR = re.compile(rf"\b(?:ton|ta|tes|votre|vos) (?:propres? |vieil |vieille |vieux )?(?:{THEIRS})\b|\bchez toi\b|\b(?:des|les|aux) tiens\b", re.I)
# Une épée, une hache, un bâton, une cloche ou un arc : l'histoire ne sait pas laquelle le joueur porte, elle dit « ton arme ».
WEAPON = re.compile(r"\b(?:ton|ta|tes|votre|vos) (?:épée|lame|hache|arc|flèche|carquois|bâton|cloche|fouet|dague|marteau|bouclier)s?\b", re.I)
# On change de guide quand on veut : aucune phrase d'une voie ne suppose qu'on suit celui-là depuis le premier soir.
SHARED = re.compile(r"\b(?:je t’avais|tu m’avais|toute l’année|l’année dernière|depuis un an)\b", re.I)
TOLD = ("dungeons", "missions", "meetings", "ruins", "titans", "crossings", "quests")  # les tables qu'un joueur lit, en plus des scripts
FOUNDER = {"line": 90, "story": 420, "style": 160, "place": 48, "oath": 110, "titan": texts.MAX_LINE, "step": texts.MAX_LINE, "trace": texts.MAX_LINE}
HOURS = ("dawn", "morning", "noon", "sunset", "night")


def name(data, voie):
    return data["npcs"][data["voies"][voie]["npc_id"]]["name"]


def check_voies(data):
    """Une voie, un guide : un habitant de l'histoire, sous le même nom partout."""
    check(set(data["voies"]) == set(VOIES), "Voies : il en faut trois, une par guide")
    guides = [v["npc_id"] for v in data["voies"].values()]
    check(len(set(guides)) == len(VOIES) and set(guides) <= set(data["npcs"]), "Voies : chaque voie a son guide, un habitant à lui seul")
    for voie, row in data["voies"].items():
        check(row["hero_name"] == name(data, voie), f"Voies : {row['hero_name']} n'a pas le même nom que sa fiche")


def reserved(script):
    """Textes qu'une seule voie lit, avec leur clé et la voie : la quête entière, une étape, ou une réplique."""
    only = (script["when"] or {}).get("voie")
    texts_of = [("summary", script["summary"], only)] + [(f"journal.{n:02d}", x["text"], only or (x["when"] or {}).get("voie")) for n, x in enumerate(script["summary_after"], 1)]
    for step in script["steps"]:
        mine = only or (step["when"] or {}).get("voie")
        texts_of.append((f'{step["id"]}.objective', step["objective"], mine))
        texts_of += [(f'{step["id"]}.{x["id"]}', x["text"], mine or (x["when"] or {}).get("voie")) for x in step["dialogue"]]
        for option in step["options"]:
            at, own = f'{step["id"]}.{option["id"]}', mine or (option["when"] or {}).get("voie")
            texts_of.append((f"{at}.label", option["label"], own))
            texts_of += [(f'{at}.{x["id"]}', x["text"], own or (x["when"] or {}).get("voie")) for x in option["reply"]]
    return [(f'{script["id"]}.{key}', text, voies) for key, text, voies in texts_of if voies]


def heard(step):
    return {x["speaker"] for x in [*step["dialogue"], *(x for o in step["options"] for x in o["reply"])]}


def check_scenes(data):
    """Rend le nombre de textes réservés à une voie."""
    found = 0
    for qid, script in data["scripts"].items():
        rows = reserved(script)
        found += len(rows)
        for key, text, _ in rows:
            check(not (hit := TAKEN_FOR.search(text)), f"{key} : « {hit and hit.group(0)} » prend le joueur pour l'un des trois guides")
            check(not (hit := SHARED.search(text)), f"{key} : « {hit and hit.group(0)} » suppose qu'on suit ce guide depuis le début, et l'on peut en changer")
        whole = (script["when"] or {}).get("voie")
        for step in script["steps"]:
            where, mine = f'{qid}.{step["id"]}', whole or (step["when"] or {}).get("voie")
            if mine and not whole:
                guide = data["voies"][mine[0]]["npc_id"]
                check(len(mine) == 1 and guide in heard(step), f"{where} : une étape de voie se joue avec son guide, {name(data, mine[0])}")
            alone = [x for x in step["dialogue"] if len((x["when"] or {}).get("voie", ())) == 1]
            for x in alone:
                voie = x["when"]["voie"][0]
                check(x["speaker"] == data["voies"][voie]["npc_id"] or name(data, voie) in x["text"], f'{where}.{x["id"]} : {name(data, voie)} n\'y parle pas, et personne ne le nomme')
            spoken = {x["when"]["voie"][0] for x in alone}
            check(mine or spoken in (set(), set(VOIES)), f"{where} : cette étape parle à {sorted(spoken)}, et pas aux autres voies")
        if whole:
            guide, steps = data["voies"][whole[0]]["npc_id"], script["steps"]
            check(name(data, whole[0]) in script["summary"], f"{qid} : le résumé ne dit pas avec qui on la vit")
            check(guide in heard(steps[0]), f"{qid} : {name(data, whole[0])} n'est pas là au début")
            for step in steps:
                if step["options"]:
                    check(guide in {x["speaker"] for x in step["dialogue"]}, f'{qid}.{step["id"]} : {name(data, whole[0])} ne dit pas pourquoi c\'est au joueur de choisir')
                    for o in step["options"]:
                        check(guide in {x["speaker"] for x in o["reply"]}, f'{qid}.{step["id"]}.{o["id"]} : {name(data, whole[0])} ne répond rien')
    for ruin in data["ruins"].values():
        for x in ruin["sense"]:
            found += 1
            check(not (hit := TAKEN_FOR.search(x["text"])), f'{ruin["id"]}.{x["id"]} : « {hit and hit.group(0)} » prend le joueur pour l\'un des trois guides')
    return found


def check_weapons(data):
    """Le joueur est l'un des cinq : aucune phrase ne lui met dans la main l'arme d'un seul d'entre eux."""
    told = [*texts.strings(data["scripts"]).items(), *((key, text) for name in TOLD for row in data[name].values() for key, text, *_ in texts.written(row, row["id"]))]
    for key, text in told:
        check(not (hit := WEAPON.search(text)), f"{key} : « {hit and hit.group(0)} » suppose l'arme du joueur, qui peut être l'un des cinq héros")


def check_founders(data, tokens):
    """Textes du choix du personnage : ce que l'écran peut montrer, et rien qui dise trop tôt le secret de l'année. Rend leur nombre."""
    book = data["founders"]
    heroes, ring = book["records"], data["round"]
    stops = {s["id"]: s["name"] for s in [*ring["stations"], *ring["halts"]["outer"], *ring["halts"]["inner"]]}
    check([r["id"] for r in heroes] == list(data["classes"]), "Choix du personnage : cinq héros, un par classe, dans le même ordre")
    check([(v["id"], v["npc_id"]) for v in book["voies"]] == [(v["id"], v["npc_id"]) for v in data["voies"].values()], "Choix du personnage : les guides ne sont pas ceux des voies")
    shown = [("screen.title", book["screen"]["voie"]["title"], 48), ("screen.hint", book["screen"]["voie"]["hint"], 200), ("screen.enter", book["screen"]["enter"], 240)]
    for row in heroes:
        check(set(row) == {"id", "stop_id", "hour", *FOUNDER} and row["hour"] in HOURS, f'{row["id"]} : champ inconnu, manquant, ou heure inconnue')
        check(stops.get(row["stop_id"], "?").removeprefix("Le ") in row["place"], f'{row["id"]} : la halte de la Ronde et le lieu affiché ne sont pas les mêmes')
        check(not re.search(r"\d", row["style"]), f'{row["id"]} : un chiffre dans la façon de se battre vieillira avec l\'équilibrage')
        shown += [(f'{row["id"]}.{k}', row[k], limit) for k, limit in FOUNDER.items()]
    shown += [(f'{v["id"]}.{k}', v[k], FOUNDER[k]) for v in book["voies"] for k in ("line", "story")]
    for key, text, limit in shown:
        texts.check_text(key, text, tokens, limit)
        check(not (hit := texts.GENDERED.search(text) or texts.NEUTRAL_SEEN.search(text)), f"{key} : accord qui suppose un genre, « {hit and hit.group(0)} »")
        check("treiz" not in text.lower(), f"{key} : ce nombre-là est le secret de l'année")
    return len(shown)


def check_guides(data, tokens):
    check_voies(data)
    check_weapons(data)
    return check_scenes(data) + check_founders(data, tokens)
