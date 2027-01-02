"""Tire du rapport des essais automatiques d'Unreal le journal que lit l'état de production.

Unreal écrit son rapport avec `-ReportExportPath=<dossier>`. Il pèse lourd et cite
des chemins de la machine : le journal n'en garde que le nom de chaque essai, son
résultat, et les mesures que l'essai a dites lui-même. Ces phrases peuvent citer un
fichier du PC : il n'en reste que le nom, car ce journal est public.

    python -m tools.unreal.journal C:/rapport/index.json logs/orea/Plugin-Aelyra.json --commit 1a2b3c4d
"""
import argparse
import json
import re
from pathlib import Path


CHEMIN = re.compile(r"""(?:\b[A-Za-z]:[\\/]|\\\\|(?<![\w./:])/(?=(?:home|Users|mnt|root|tmp)/))(?:[^\\/:*?"'<>|\r\n\]]*[\\/])*[^\\/:*?"'<>|\s\])]*""")


def sans_chemin(phrase: str) -> str:
    """Le fichier sans ses dossiers : ils nomment la machine et la personne qui s'en sert."""
    def nom(trouve):
        bouts = re.split(r"[\\/]", trouve[0])
        return bouts[-1] if "." in bouts[-1] else "…"                       # un dossier seul peut être le nom de quelqu'un
    return CHEMIN.sub(nom, phrase)


def resume(rapport: dict, commit: str) -> dict:
    """« Réussi » seulement si tous les essais ont tourné jusqu'au bout sans une erreur."""
    if not re.fullmatch(r"[0-9a-f]{7,64}", commit):
        raise ValueError(f"commit attendu, « {commit} » reçu")
    essais = sorted(rapport["tests"], key=lambda e: e["fullTestPath"])
    if len({e["fullTestPath"] for e in essais}) != len(essais):
        raise ValueError("un essai figure deux fois")
    dits = {e["fullTestPath"]: [x["event"] for x in e["entries"] if not x["event"].get("context")] for e in essais}
    manques = [e["fullTestPath"] for e in essais if e["state"] != "Success" or e["errors"]]
    compte = rapport["succeeded"] + rapport["succeededWithWarnings"]
    entier = bool(essais) and not manques and compte == len(essais) and not (rapport["failed"] or rapport["notRun"] or rapport["inProcess"])
    return {
        "statut": "Réussi" if entier else "Échoué",
        "moteur": "Unreal 5.9, essais automatiques de l'éditeur, sans image",
        "commit": commit,
        "contrôles": [e["fullTestPath"] for e in essais if e["fullTestPath"] not in manques],
        "échecs": [{"essai": nom, "dit": [sans_chemin(x["message"]) for x in dits[nom] if x["type"] == "Error"]} for nom in manques],
        "mesures": [f"{nom} : {sans_chemin(x['message'])}" for nom, suite in dits.items() for x in suite if x["type"] == "Info"],
    }


def main(mots=None) -> int:
    lit = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lit.add_argument("rapport", type=Path)
    lit.add_argument("journal", type=Path)
    lit.add_argument("--commit", required=True)
    args = lit.parse_args(mots)
    journal = resume(json.loads(args.rapport.read_text(encoding="utf-8-sig")), args.commit)
    args.journal.parent.mkdir(parents=True, exist_ok=True)
    args.journal.write_text(json.dumps(journal, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{journal['statut']} : {len(journal['contrôles'])} essais réussis, {len(journal['échecs'])} échecs, {len(journal['mesures'])} mesures")
    return 0 if journal["statut"] == "Réussi" else 1


if __name__ == "__main__":
    raise SystemExit(main())
