"""Les fiches de mission, et les règles qui les rendent crédibles.

Une mission, un fichier de `docs/coordination/missions`. Un état ne se déclare pas, il s'appuie sur des preuves que ce
module rouvre à chaque passage : la phrase citée est dans la page, le contrôle est vert dans le relevé de GitHub, le
journal d'Unreal dit « Réussi ».
"""
from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
import json
from pathlib import Path
import re

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = RACINE / "docs/coordination"

# Du plus fragile au plus solide : l'état d'un ensemble est celui de son maillon le plus faible.
ETATS = ("Bloqué", "Non commencé", "En développement", "Implémenté mais non testé", "Testé avec limitations", "Validé")
BLOQUE, RIEN, EN_COURS, SANS_ESSAI, LIMITE, VALIDE = ETATS

PRIORITES = {
    1: "Carte, environnement et photoréalisme",
    2: "Les cinq personnages",
    3: "Animations, déplacements et combats",
    4: "Histoire, scènes animées et monde vivant",
    5: "Donjons, monstres, objets et économie",
    6: "Multijoueur, infrastructure et optimisation",
}

CHAMPS = {  # nom : (type, obligatoire)
    "mission": (str, True), "priorite": (int, True), "responsable": (str, True), "etat": (str, True),
    "visible": (bool, True), "preuves": (list, False), "limites": (list, False), "branche": (str, False),
    "ailleurs": (str, False), "annonce": (list, False), "suite": (list, False), "dossiers": (list, False),
    "bloque_par": (str, False),
}

# Ce qu'un dépôt public ne doit jamais montrer. Ce dossier parle de machines et de personnes : on regarde à chaque fois.
PRIVE = {
    "clé privée": r"-----BEGIN [A-Z ]*PRIVATE KEY",
    "jeton": r"\b(gh[pousr]_\w{30,}|github_pat_\w{30,}|sk-[\w-]{20,}|xox[baprs]-[\w-]{10,}|AKIA[0-9A-Z]{16}|tskey-\w+|PVEAPIToken)",
    "mot de passe": r"(?i)\b(mdp|mot de passe|password|passwd)\b\s*[:=]\s*\S",
    "adresse de machine": r"\b(10\.\d{1,3}|192\.168|172\.(1[6-9]|2\d|3[01])|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7]))(\.\d{1,3}){2}\b",
    "adresse électronique": r"[\w.+-]+@[\w-]+\.\w{2,}",
    "dossier personnel": r"(?i)([a-z]:\\users\\|/home/\w|/users/\w|/mnt/)",
    "identifiant de conversation": r"\b(cmsg|cse|session|chan)_\w{8,}",
}


@dataclass(frozen=True)
class Mission:
    cle: str
    mission: str = ""
    priorite: int = 0
    responsable: str = ""
    etat: str = RIEN
    visible: bool = False            # se voit ou s'entend en jeu : seul un essai dans le moteur compte alors
    preuves: list = field(default_factory=list)
    limites: list = field(default_factory=list)
    branche: str = ""                # où se trouve le travail qui n'est pas encore dans main
    ailleurs: str = ""               # même question, quand il n'est pas encore sur GitHub
    annonce: list = field(default_factory=list)  # ce que le responsable annonce, que le dépôt ne prouve pas encore
    suite: list = field(default_factory=list)
    dossiers: list = field(default_factory=list)
    bloque_par: str = ""


def prives(texte: str) -> Iterator[str]:
    yield from (nom for nom, motif in PRIVE.items() if re.search(motif, texte))


def lis(chemin: Path) -> tuple[Mission, list[str]]:
    """La fiche, et ce que sa forme a de faux. Une faute de frappe dans un nom de champ ne passe pas."""
    cle, fautes = chemin.stem, []
    try:
        brut = json.loads(chemin.read_text(encoding="utf-8"))
    except ValueError as erreur:
        return Mission(cle), [f"{cle} : JSON illisible, {erreur}"]
    if not isinstance(brut, dict):
        return Mission(cle), [f"{cle} : une fiche est un objet JSON"]
    for nom in brut.keys() - CHAMPS.keys():
        fautes.append(f"{cle} : champ inconnu « {nom} »")
    for nom, (genre, oblige) in CHAMPS.items():
        if nom not in brut:
            if oblige:
                fautes.append(f"{cle} : il manque « {nom} »")
        elif type(brut[nom]) is not genre or (oblige and brut[nom] in ("", [])):
            fautes.append(f"{cle} : « {nom} » est vide ou n'est pas du bon type")
        elif genre is list and nom != "preuves" and not all(isinstance(x, str) and x.strip() for x in brut[nom]):
            fautes.append(f"{cle} : « {nom} » ne contient que des phrases")
    if not all(isinstance(p, dict) for p in brut.get("preuves") or []):
        fautes.append(f"{cle} : chaque preuve est un objet JSON")
    return (Mission(cle), fautes) if fautes else (Mission(cle, **brut), [])


def missions(dossier: Path = DOSSIER / "missions") -> tuple[list[Mission], list[str]]:
    lues = [lis(chemin) for chemin in sorted(dossier.glob("*.json"))]
    bonnes = [m for m, fautes in lues if not fautes]
    return sorted(bonnes, key=lambda m: (m.priorite, m.cle)), [f for _, fautes in lues for f in fautes]


def table(nom: str) -> dict:
    chemin = DOSSIER / nom
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}


def plat(texte: str) -> str:
    """Le même texte, sans les retours à la ligne ni les marques de mise en forme."""
    return re.sub(r"\s+", " ", re.sub(r"[*`]", "", texte))


def jour(date: str) -> str:
    mois = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
    annee, numero, quantieme = date[:10].split("-")
    return f"{'1er' if quantieme == '01' else int(quantieme)} {mois[int(numero) - 1]} {annee}"


def compte(n: int, mot: str) -> str:
    return f"{n:,} {mot}{'s' * (n > 1)}".replace(",", " ")


def preuve(p: dict, releve: dict, racine: Path = RACINE) -> tuple[str, str]:
    """Ce que la preuve montre, puis ce qui lui manque pour valoir quelque chose (rien, si elle tient)."""
    match p:
        case {"controle": str(nom), **reste} if not reste:
            etat = releve.get("controles", {}).get(nom)
            if not etat:
                return nom, f"le contrôle « {nom} » n'a pas de passage sur main dans le relevé"
            essais = compte(etat["essais"], "essai") if etat["essais"] else "contrôle"
            return f"[{essais} au vert]({etat['lien']})", "" if etat["resultat"] == "success" else f"le contrôle « {nom} » est rouge sur main"
        case {"moteur": str(chemin), "le": str(date), **reste} if not reste:
            try:
                journal = json.loads((racine / chemin).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return chemin, f"le journal {chemin} est absent ou illisible"
            points = [v for v in journal.values() if isinstance(v, list)]
            dit = f"[{compte(len(points[0]) if points else 0, 'contrôle')} dans l'éditeur Unreal](../../{chemin}), le {jour(date)}"
            return dit, "" if journal.get("statut") == "Réussi" and points else f"le journal {chemin} ne dit pas « Réussi »"
        case {"page": str(chemin), "dit": str(phrase), **reste} if not reste:
            page = racine / chemin
            la = page.is_file() and plat(phrase) in plat(page.read_text(encoding="utf-8"))
            return f"« {plat(phrase)} » ([{Path(chemin).name}](../../{chemin}))", "" if la else f"{chemin} ne dit pas, ou plus : « {phrase} »"
        case {"relecture": int(numero), "par": str(qui), **reste} if not reste:
            return f"[PR {numero}](https://github.com/Micka420-collab/AELYRA/pull/{numero}), relue par « {qui} »", ""
    return str(p), f"preuve d'une forme inconnue : {p}"


def regles(m: Mission, releve: dict, racine: Path = RACINE) -> Iterator[str]:
    """Ce que l'état d'une mission exige, et qui manque."""
    if m.etat not in ETATS:
        yield f"état inconnu « {m.etat} »"
    if m.priorite not in PRIORITES:
        yield f"priorité inconnue {m.priorite}"
    for p in m.preuves:
        if manque := preuve(p, releve, racine)[1]:
            yield manque
    for dossier in m.dossiers:
        if (m.etat in (SANS_ESSAI, LIMITE, VALIDE) or not m.branche) and not (racine / dossier).exists():
            yield f"{dossier} n'est pas dans main"
    if (b := releve.get("branches", {}).get(m.branche)) and not b["avance"]:
        yield f"la branche {m.branche} est déjà dans main : retirer « branche », et revoir l'état"

    moteur = [p for p in m.preuves if "moteur" in p]
    essais = moteur if m.visible else moteur + [p for p in m.preuves if "controle" in p]
    if m.etat == RIEN and (m.preuves or m.branche):
        yield "une mission non commencée n'a ni preuve ni branche"
    if m.etat == EN_COURS and not (m.branche or m.ailleurs):
        yield "dire où est le travail : « branche », ou « ailleurs » s'il n'est pas sur GitHub"
    if m.etat == SANS_ESSAI and (essais or not m.dossiers):
        yield "implémenté mais non testé : nommer ses dossiers, et aucun essai qui compte"
    if m.etat in (LIMITE, VALIDE) and not essais:
        yield ("se voit en jeu : sans journal du moteur, c'est au mieux « Implémenté mais non testé »" if m.visible
               else "testé, mais par quoi ? Il faut un contrôle de GitHub ou un journal du moteur")
    if m.etat == LIMITE and not m.limites:
        yield "des limitations, mais aucune n'est écrite"
    if m.etat == VALIDE and m.limites:
        yield "validé avec des limites ouvertes : c'est « Testé avec limitations »"
    if m.etat == VALIDE and not any(p.get("par") not in (None, m.responsable) for p in m.preuves):
        yield "validé sans la relecture de quelqu'un d'autre"
    if m.etat != VALIDE and not m.suite:
        yield "aucune prochaine action"
    if (m.etat == BLOQUE) != bool(m.bloque_par):
        yield "« bloque_par » va avec l'état « Bloqué », et seulement avec lui"


def controle(toutes: list[Mission], releve: dict, jalon: dict, racine: Path = RACINE) -> list[str]:
    fautes = [f"{m.cle} : {faute}" for m in toutes for faute in regles(m, releve, racine)]
    maitres: dict[str, str] = {}
    for m in toutes:
        for dossier in m.dossiers:
            if (maitre := maitres.setdefault(dossier.rstrip("/"), m.cle)) != m.cle:
                fautes.append(f"{m.cle} : {dossier} appartient déjà à {maitre}")
    connues = {m.cle for m in toutes}
    for attendu in jalon.get("attendus", []):
        for cle in attendu["missions"]:
            if cle not in connues:
                fautes.append(f"jalon, « {attendu['attendu']} » : la mission {cle} n'existe pas")
    return fautes


def qui(chemin: str, toutes: list[Mission]) -> Mission | None:
    """À qui demander avant de toucher à un fichier : le dossier le plus précis l'emporte."""
    parts = Path(chemin.strip("/")).parts
    for longueur in range(len(parts), 0, -1):
        ici = "/".join(parts[:longueur])
        for m in toutes:
            if ici in (d.rstrip("/") for d in m.dossiers):
                return m
    return None
