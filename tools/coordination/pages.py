"""Les pages que l'on lit, écrites à partir des fiches et du relevé. On modifie une fiche, jamais une page."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from pathlib import Path

from .fiches import DOSSIER, ETATS, PRIORITES, Mission, compte, jour, preuve

DEPOT = "https://github.com/Micka420-collab/AELYRA"
ENTETE = "<!-- Écrite par `python -m tools.coordination --ecrire`. Modifier la fiche d'une mission, dans `missions`, jamais cette page. -->\n\n"


def tableau(titres: Iterable[str], lignes: Iterable[Iterable[str]]) -> str:
    rang = lambda cases: "| " + " | ".join(str(case).replace("|", "\\|") for case in cases) + " |"
    titres = list(titres)
    return "\n".join([rang(titres), "|" + "---|" * len(titres), *map(rang, lignes)]) + "\n"


def par_priorite(toutes: list[Mission], ecrit: Callable[[list[Mission]], str]) -> str:
    """Un chapitre par priorité, dans l'ordre où le travail doit avancer."""
    groupes = ((nom, [m for m in toutes if m.priorite == n]) for n, nom in PRIORITES.items())
    return "\n".join(f"## {nom}\n\n{ecrit(groupe)}" for nom, groupe in groupes if groupe)


def chantier(m: Mission, releve: dict) -> str:
    """Où trouver le travail qui n'est pas encore dans main."""
    if not m.branche:
        return m.ailleurs
    if not (b := releve["branches"].get(m.branche)):
        return f"`{m.branche}`, absente de GitHub"
    reste = f", {compte(b['retard'], 'commit')} de retard sur main" * bool(b["retard"]) + ", **en conflit avec main**" * b.get("conflit", False)
    if "pr" not in b:
        return f"[branche]({DEPOT}/tree/{m.branche}) à `{b['commit']}`, {compte(b['avance'], 'commit')} d'avance, sans pull request{reste}"
    return f"[PR {b['pr']}]({DEPOT}/pull/{b['pr']}) à `{b['commit']}`, {compte(b['fichiers'], 'fichier')}, contrôles {b['controles']}{reste}"


def resume(toutes: list[Mission], releve: dict) -> str:
    verts = sum(c["resultat"] == "success" for c in releve["controles"].values())
    etats = Counter(m.etat for m in toutes)
    return (f"Relevé du {jour(releve['date'])} à {releve['date'][11:16].replace(':', ' h ')} UTC. `main` est à `{releve['main']}` : "
            f"{compte(verts, 'série')} de contrôles sur {len(releve['controles'])} au vert, {compte(sum(c['essais'] for c in releve['controles'].values()), 'essai')}.\n\n"
            f"{compte(len(toutes), 'mission')} : " + ", ".join(f"{etats[e]} « {e} »" for e in reversed(ETATS) if etats[e]) + ".\n")


def etat(toutes: list[Mission], releve: dict, jalon: dict) -> str:
    """PROJECT_STATE.md"""
    par_cle = {m.cle: m for m in toutes}
    attendus = []
    for attendu in jalon["attendus"]:
        faible = min((par_cle[c] for c in attendu["missions"]), key=lambda m: ETATS.index(m.etat))
        attendus.append((attendu["attendu"], faible.etat, faible.mission, (faible.suite or [""])[0]))
    lignes = lambda groupe: tableau(("Mission", "État", "Preuves dans main"), ((m.mission, m.etat, "<br>".join(preuve(p, releve)[0] for p in m.preuves)) for m in groupe))
    return ("# Où en est AELYRA\n\n" + resume(toutes, releve) + f"\n## {jalon['titre']}\n\n"
            "Un attendu n'est jamais plus avancé que la mission la plus en retard dont il dépend.\n\n"
            + tableau(("Attendu", "État", "Ce qui le retient", "La prochaine action"), attendus)
            + "\nCe qui se voit ou s'entend en jeu ne compte comme testé qu'avec un journal du moteur. Les essais joués hors du moteur sont cités quand même. "
              "Qui travaille à quoi, et où : [AGENT_REGISTRY.md](AGENT_REGISTRY.md).\n\n"
            + par_priorite(toutes, lignes))


def puces(toutes: list[Mission], champ: str) -> str:
    """Un champ des fiches, mission par mission."""
    return "\n".join(f"**{m.mission}** ({m.responsable})\n" + "".join(f"- {x}\n" for x in getattr(m, champ)) for m in toutes if getattr(m, champ))


def registre(toutes: list[Mission], releve: dict, roles: dict) -> str:
    """AGENT_REGISTRY.md"""
    dossiers = sorted(((d, m.mission) for m in toutes for d in m.dossiers))
    texte = ("# Qui fait quoi\n\n" + tableau(("Rôle commun", "Responsable"), roles.items()) + "\n## Missions\n\n"
             + tableau(("Mission", "Responsable", "Travail en cours"), ((m.mission, m.responsable, chantier(m, releve)) for m in toutes))
             + "\n## À qui est chaque dossier\n\nPrévenir la mission avant d'y toucher. `python -m tools.coordination --qui chemin` répond pour un fichier précis.\n\n"
             + tableau(("Dossier", "Mission"), ((f"`{d}`", mission) for d, mission in dossiers))
             + "\n## Annoncé, pas encore prouvé\n\nCe que les responsables disent avoir fait, hors de `main`. Rien ici ne compte comme un résultat.\n\n" + puces(toutes, "annonce"))
    if releve["sans_fiche"]:
        texte += "\n## Pull requests sans mission\n\n" + "".join(f"- [PR {n}]({DEPOT}/pull/{n})\n" for n in releve["sans_fiche"])
    return texte


def essais(toutes: list[Mission], releve: dict) -> str:
    """TEST_RESULTS.md"""
    github = ((f"[{nom}]({c['lien']})", "vert" if c["resultat"] == "success" else "**rouge**", c["essais"] or "", c["sautes"] or "", f"`{c['commit']}`", jour(c["date"]))
              for nom, c in releve["controles"].items())
    moteur = [(m.mission, preuve(p, releve)[0]) for m in toutes for p in m.preuves if "moteur" in p]
    return ("# Ce que les essais ont dit\n\nRien n'est recopié à la main : les nombres viennent des journaux de GitHub, pour `main`, et chaque ligne mène au sien.\n\n"
            + tableau(("Contrôle de GitHub", "Résultat", "Essais", "Sautés", "Commit", "Date"), github)
            + "\n## Dans Unreal\n\n" + tableau(("Mission", "Journal"), moteur)
            + "\nLes missions absentes de ce second tableau n'ont aucun essai dans le moteur dont le journal soit dans le dépôt.\n")


def pages(toutes: list[Mission], releve: dict, jalon: dict, roles: dict) -> dict[str, str]:
    """Chaque page, et son texte."""
    return {nom: ENTETE + texte for nom, texte in {
        "PROJECT_STATE.md": etat(toutes, releve, jalon),
        "AGENT_REGISTRY.md": registre(toutes, releve, roles),
        "NEXT_ACTIONS.md": "# Prochaines actions\n\nDans chaque mission, la première action passe avant la suivante.\n\n"
                           + par_priorite(toutes, lambda groupe: puces(groupe, "suite")),
        "KNOWN_ISSUES.md": "# Limites et défauts connus\n\nUne limite ne quitte cette page que corrigée, avec sa preuve.\n\n"
                           + par_priorite([m for m in toutes if m.limites], lambda groupe: puces(groupe, "limites")),
        "TEST_RESULTS.md": essais(toutes, releve),
    }.items()}


def en_retard(textes: dict[str, str], dossier: Path = DOSSIER) -> list[str]:
    return [nom for nom, texte in textes.items() if not (dossier / nom).exists() or (dossier / nom).read_text(encoding="utf-8") != texte]


def ecris(textes: dict[str, str], dossier: Path = DOSSIER) -> None:
    for nom, texte in textes.items():
        (dossier / nom).write_text(texte, encoding="utf-8", newline="\n")
