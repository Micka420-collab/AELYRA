"""Ce que GitHub dit aujourd'hui de main, de ses contrôles et des branches : `docs/coordination/releve.json`.

Aucun nombre n'est tapé à la main. Le compte des essais est lu dans les journaux des contrôles, sur des machines qui ne
sont pas les nôtres, et chaque ligne garde le lien vers son passage.
"""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import json
import re
import subprocess
from urllib.parse import quote

from .fiches import RACINE

DEPOT = "Micka420-collab/AELYRA"


def gh(chemin: str):
    fini = subprocess.run(["gh", "api", f"repos/{DEPOT}/{chemin}"], capture_output=True, timeout=120, check=True)
    texte = fini.stdout.decode("utf-8", "replace")
    return texte if chemin.endswith("/logs") else json.loads(texte)


def essais(journal: str) -> dict[str, tuple[int, int]]:
    """Pour chaque dossier d'essais : combien ont été joués, et combien sautés.

    GitHub recopie en couleur les commandes d'une étape avant de les lancer : leurs résultats suivent dans le même ordre.
    """
    attente, comptes, ici = deque(), {}, ""
    for ligne in journal.splitlines():
        if (m := re.search(r"-m unittest (.+)", ligne)) and "\x1b[36;1m" in ligne:
            commande = re.sub(r"\x1b\[[0-9;]*m", "", m[1])
            attente.append(d[1] if (d := re.search(r"-s (\S+)", commande)) else commande.strip())
        elif m := re.search(r"\bRan (\d+) tests? in", ligne):
            ici = attente.popleft() if attente else ici
            comptes[ici] = (int(m[1]), 0)
        elif (m := re.search(r"\bOK \(.*?skipped=(\d+)", ligne)) and ici in comptes:
            comptes[ici] = (comptes[ici][0], int(m[1]))
    return comptes


def additionne(comptes: dict[str, tuple[int, int]]) -> tuple[int, int]:
    """Le total, sans recompter un fichier d'essais dont tout le dossier a déjà été joué ailleurs."""
    seuls = [v for cle, v in comptes.items() if not any(cle != autre and cle.startswith(autre + "/") for autre in comptes)]
    return sum(joues for joues, _ in seuls), sum(sautes for _, sautes in seuls)


def controles() -> dict:
    """Le dernier passage de chaque contrôle sur main. Un passage annulé par un suivant ne dit rien : on prend celui d'avant."""
    resultat = {}
    for flux in gh("actions/workflows?per_page=100")["workflows"]:
        passages = gh(f"actions/workflows/{flux['id']}/runs?branch=main&event=push&status=completed&per_page=20")["workflow_runs"]
        p, comptes = next((p for p in passages if p["conclusion"] != "cancelled"), None), {}
        if not p or flux["state"] != "active":
            continue
        for travail in gh(f"actions/runs/{p['id']}/jobs?per_page=100")["jobs"]:
            if travail["conclusion"] == "skipped":
                continue        # un travail sauté n'a pas de journal
            for cle, (joues, sautes) in essais(gh(f"actions/jobs/{travail['id']}/logs")).items():
                comptes[cle] = max(comptes.get(cle, (0, 0)), (joues, sautes))
        joues, sautes = additionne(comptes)
        resultat[flux["name"]] = {"resultat": p["conclusion"], "essais": joues, "sautes": sautes, "commit": p["head_sha"][:12],
                                  "date": p["created_at"], "lien": p["html_url"]}
    return dict(sorted(resultat.items()))


def branche(nom: str, ouvertes: dict) -> dict | None:
    """Où en est une branche, et sa pull request si elle en a une."""
    try:
        tete = gh(f"branches/{quote(nom, safe='')}")["commit"]
    except subprocess.CalledProcessError as erreur:
        if b"HTTP 404" not in erreur.stderr:
            raise           # une panne n'est pas une branche absente
        return None
    ecart = gh(f"compare/main...{quote(nom, safe='')}?per_page=1")
    fiche = {"commit": tete["sha"][:12], "avance": ecart["ahead_by"], "retard": ecart["behind_by"]}
    if ouverte := ouvertes.get(nom):
        pr = gh(f"pulls/{ouverte['number']}")
        passages = gh(f"commits/{tete['sha']}/check-runs?per_page=100")["check_runs"]
        bons = sum(c["conclusion"] in ("success", "skipped", "neutral") for c in passages)
        fiche.update(pr=pr["number"], fichiers=pr["changed_files"], controles=f"{bons} sur {len(passages)}", conflit=pr["mergeable"] is False)
    return fiche


def releve(noms: set[str]) -> dict:
    tete = gh("branches/main")["commit"]
    toutes = gh("pulls?state=open&per_page=100")
    # N'importe qui peut ouvrir une pull request depuis sa copie, sous le nom d'une de nos branches : seules les nôtres comptent.
    ouvertes = {p["head"]["ref"]: p for p in toutes if ((p["head"]["repo"] or {}).get("full_name") or "").lower() == DEPOT.lower()}
    return {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "main": tete["sha"][:12],
        "controles": controles(),
        "branches": {nom: fiche for nom in sorted(noms) if (fiche := branche(nom, ouvertes))},
        "sans_fiche": sorted(p["number"] for p in toutes if p["head"]["ref"] not in noms or p is not ouvertes.get(p["head"]["ref"])),
    }


def ecris(noms: set[str]) -> dict:
    fiche = releve(noms)
    chemin = RACINE / "docs/coordination/releve.json"
    chemin.write_text(json.dumps(fiche, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return fiche
