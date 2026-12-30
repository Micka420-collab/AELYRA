"""Écrit le livret lisible du chapitre un à partir des données.

    python -m tools.story.render           met à jour docs/narration/CHAPITRE_01.md
    python -m tools.story.render --check   échoue si le livret n'est plus à jour
"""
import sys

from . import engine
from .check import load

TARGET = engine.ROOT / "docs" / "narration" / "CHAPITRE_01.md"
SECTIONS = (("main", "Quêtes principales"), ("side", "Quêtes secondaires"), ("exploration", "Exploration"))
LEAN = {"none": "sans camp", "oathkeepers": "proche des Gardiens", "abyss_heirs": "proche des Héritiers",
        "unbound": "proche des Affranchis"}


def render(data):
    quests, items, npcs, zones = (data[k] for k in ("quests", "items", "npcs", "zones"))
    marks = {f: o["label"].strip("« »") for s in data["scripts"].values() for st in s["steps"]
             for o in st["options"] for f in o["sets"]}

    def say(text):
        return text.format(**data["lexicon"]["tokens"])

    def when(cond):
        if not cond:
            return ""
        parts = list(cond.get("voie", ())) + [LEAN[x] for x in cond.get("lean", ())]
        parts += [f"après « {marks[f]} »" if f != "estran_known" else "après « Treize noms »" for f in cond.get("flag", ())]
        parts += [f"sauf après « {marks[f]} »" for f in cond.get("not_flag", ())]
        return " ou ".join(parts)

    def line(x, indent=""):
        who = "*Récit*" if x["speaker"] == "narrator" else f'**{npcs[x["speaker"]]["name"].split()[0]}**'
        cond = f' *({when(x["when"])})*' if x["when"] else ""
        return f'{indent}- {who}{cond} : {say(x["text"])}'

    def names(ids):
        return ", ".join(items[i]["name"] + (f" × {ids.count(i)}" if ids.count(i) > 1 else "") for i in dict.fromkeys(ids))

    out = ["# Chapitre un : la Nuit immobile", "",
           "Ce livret est produit par `python -m tools.story.render` depuis `design/data/quest_scripts.json` et `quests.json`. "
           "Corriger les données, puis relancer la commande. Les textes sont écrits, la mise en jeu dans Unreal reste à faire.", ""]
    for journal, title in SECTIONS:
        out += [f"## {title}", ""]
        for qid, script in data["scripts"].items():
            if script["journal"] != journal:
                continue
            row = quests[qid]
            need = ", ".join(quests[r]["title"] for r in row["requires"]) or "aucune"
            out += [f'### {row["title"]}', "", say(script["summary"]), "",
                    f'- **Donnée par** : {npcs[row["npc_id"]]["name"]}, {zones[row["zone_id"]]["name"]}',
                    f'- **Conditions** : niveau {row["min_level"]}, quête précédente : {need}',
                    f'- **Récompenses** : {row["reward_gold"]} or, {names(row["reward_items"])}']
            for v in script["reward_variants"]:
                out.append(f'- **En plus, {when(v["when"])}** : {names(v["items"])}')
            out += [f'- **Secours** : {script["fallback"]}', f'- **En cas d’échec** : {script["failure"]}', ""]
            for n, step in enumerate(script["steps"], 1):
                extra = [f'× {step["count"]}'] if step["count"] > 1 else []
                extra += [when(step["when"])] if step["when"] else []
                extra += [step["scene_moment"]] if step["scene_moment"] else []
                extra += ["risque annoncé"] if step["risk_notice"] else []
                extra += ["absent du journal"] if step["journal_hidden"] else []
                out += [f'**{n}. {step["objective"]}**' + (f' ({", ".join(extra)})' if extra else ""), ""]
                out += [line(x) for x in step["dialogue"]]
                for o in step["options"]:
                    lean = f' *({LEAN[o["lean"]]})*' if o["lean"] else ""
                    cond = f' *({when(o["when"])})*' if o["when"] else ""
                    out.append(f'- ➤ **{o["label"]}**{cond}{lean}')
                    out += [line(x, "  ") for x in o["reply"]]
                out.append("")
    return "\n".join(out).rstrip() + "\n"


if __name__ == "__main__":
    text = render(load())
    if "--check" in sys.argv[1:]:
        if not TARGET.exists() or TARGET.read_text(encoding="utf-8") != text:
            sys.exit("Livret périmé : lancer python -m tools.story.render")
        print("OK : livret à jour.")
    else:
        TARGET.write_text(text, encoding="utf-8", newline="\n")
        print(f"Écrit : {TARGET.relative_to(engine.ROOT)}")
