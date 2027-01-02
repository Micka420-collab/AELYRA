"""« Tout est vert » : le seul contrôle qu'exige la protection de main.

GitHub ne sait exiger que des noms de contrôles. Or les nôtres changent, plusieurs séries partagent les mêmes, et certaines
ne se lancent que si leurs dossiers changent : exigées une à une, elles laisseraient passer une croix rouge, ou bloqueraient
une pull request sans fin. Ce contrôle attend donc tous les autres passages du même commit, et n'est vert que s'ils le sont.

    python -m tools.coordination.garde COMMIT [RÉSULTAT...]

Il vit au bout de la série la plus longue, et reçoit d'elle le résultat des travaux qui l'ont précédé. Lancé dès le départ,
il occuperait une machine pendant toute son attente, et GitHub n'en prête que vingt à la fois.
"""
from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys
import time

from .fiches import RACINE
from .releve import gh

FLUX = RACINE / ".github/workflows"
NOM = "Tout est vert"
BONS = {"success", "skipped", "neutral"}
PATIENCE, PAUSE = 45 * 60, 30


def sans_filtre(texte: str) -> bool:
    """Cette série se lance-t-elle pour toute pull request, quels que soient les fichiers changés ?"""
    if not (trouve := re.search(r"^[\"']?on[\"']?:(.*(?:\n(?:[ \t#].*)?)*)", texte, re.M)):
        return True             # illisible : mieux vaut attendre son passage que l'oublier
    bloc = trouve[1]
    if en_ligne := bloc.split("\n", 1)[0].split("#")[0].strip():
        return "pull_request" in re.findall(r"\w+", en_ligne)
    declencheur = re.search(r"^( +)pull_request:(.*(?:\n(?:\1 +.*| *#.*| *)$)*)", bloc, re.M)
    return bool(declencheur) and not re.search(r"\b(paths|branches)(-ignore)?\b *:", declencheur[2])


def series(dossier: Path = FLUX) -> tuple[str, set[str]]:
    """La série où vit ce contrôle, et les autres qui doivent toutes avoir un passage : une série que GitHub n'a pas encore
    lancée n'est pas une série verte."""
    textes = {f".github/workflows/{f.name}": f.read_text(encoding="utf-8") for f in sorted(dossier.glob("*.y*ml"))}
    ici, = [cle for cle, texte in textes.items() if f"\n    name: {NOM}\n" in texte]
    return ici, {cle for cle, texte in textes.items() if cle != ici and sans_filtre(texte)}


def verdict(passages: list[dict], ici: str, attendues: set[str]) -> tuple[str, list[str]]:
    """« rouge » dès qu'un passage a échoué, « attente » tant qu'il en manque un, « vert » sinon. Et ce qui l'explique."""
    derniers = {}
    for p in sorted(passages, key=lambda p: (p["run_number"], p["run_attempt"])):
        if p["event"] in ("push", "pull_request") and (cle := (p["path"].split("@")[0], p["event"])) != (ici, "pull_request"):
            derniers[cle] = p           # relancé, un passage remplace le précédent
    finis = [p for p in derniers.values() if p["status"] == "completed"]
    if rouges := [f"{p['name']} ({p['event']}) : {p['conclusion']}, {p['html_url']}" for p in finis if p["conclusion"] not in BONS]:
        return "rouge", sorted(rouges)
    manquent = [f"{p['name']} ({p['event']}) : {p['status']}" for p in derniers.values() if p["status"] != "completed"]
    manquent += [f"{chemin} : pas encore lancé" for chemin in attendues if (chemin, "pull_request") not in derniers]
    return ("attente", sorted(manquent)) if manquent else ("vert", sorted({p["name"] for p in finis}))


def surveille(commit: str, ici: str, attendues: set[str], patience: float = PATIENCE) -> tuple[str, list[str]]:
    """Attend la fin des autres passages. Sans réponse à temps, ce n'est pas vert."""
    fin, dernier = time.monotonic() + patience, ("attente", ["GitHub n'a pas encore répondu"])
    while True:
        try:
            dernier = verdict(gh(f"actions/runs?head_sha={commit}&per_page=100")["workflow_runs"], ici, attendues)
        except (subprocess.SubprocessError, ValueError, KeyError) as erreur:
            print(f"GitHub n'a pas répondu ({type(erreur).__name__}), je redemande.", flush=True)
        if dernier[0] != "attente":
            return dernier
        if time.monotonic() >= fin:
            return "rouge", [f"toujours pas fini : {ligne}" for ligne in dernier[1]]
        print(f"En attente : {' ; '.join(dernier[1])}", flush=True)
        time.sleep(PAUSE)


def main() -> int:
    if len(sys.argv) < 2 or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sys.argv[1]):
        print(__doc__)
        return 2
    ici, autres = series()
    if mauvais := sorted(set(sys.argv[2:]) - BONS):
        couleur, lignes = "rouge", [f"un autre travail de {ici} : {', '.join(mauvais)}"]
    else:
        couleur, lignes = surveille(sys.argv[1], ici, autres)
    if couleur == "vert":
        print(f"Tout est vert : {', '.join(lignes)}.")
        return 0
    for ligne in lignes:
        print(f"::error title=Pas vert::{ligne}")
    print(f"Une fois le contrôle réparé ou relancé, relancer aussi « {NOM} ».")
    return 1


if __name__ == "__main__":
    sys.exit(main())
