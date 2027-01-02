"""Répétition générale : rejoue ici les contrôles de GitHub, tels que le dépôt les écrit, avant de pousser ou de fusionner.

Deux pull requests vertes chacune peuvent casser main ensemble : GitHub juge une pull request réunie au main du jour de sa
dernière poussée, jamais à celui du jour où elle entre. Et sa file d'attente dure parfois une heure.

    python -m tools.coordination.repetition                  ton dernier commit réuni à main : ce que GitHub en dirait
    python -m tools.coordination.repetition --avec 57 62     réuni en plus à ces pull requests, dans cet ordre
    python -m tools.coordination.repetition --tout           toutes les séries, même celles que le changement ne touche pas
    python -m tools.coordination.repetition --seulement zone-validation personnages:atelier

Les étapes sont lues dans `.github/workflows`, jamais recopiées : une série ajoutée demain sera rejouée sans rien changer ici.
Rien n'est poussé, aucune branche ne bouge : l'essai vit dans un dossier à part, effacé à la fin. Il faut bash, git, PyYAML et
les outils des essais eux-mêmes (g++, clang++, node). Une étape qui installe des paquets du système n'est pas rejouée, et
c'est dit : pour celle-là, seul GitHub répond.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

from .fiches import RACINE
from .garde import NOM

GARDE = Path(tempfile.gettempdir()) / "aelyra-repetition"       # paquets et journaux, gardés d'une fois sur l'autre
SANS_EFFET = ("actions/checkout", "actions/setup-python")       # ce que ces actions préparent existe déjà ici
SYSTEME = re.compile(r"\bapt(-get)? ")
SAUTES = re.compile(r"^(?:OK|FAILED) \(.*?skipped=(\d+)", re.M)   # ce que dit unittest à la fin d'une suite
# GitHub part d'une machine vide : ni jeton ni réglage d'ici ne passe aux essais, seulement de quoi atteindre les paquets
PASSE = re.compile(r"PATH|HOME|USER|LANG|LC_\w+|TZ|TMPDIR|PIP_\w+|SSL_CERT_\w+|\w+_CA_BUNDLE|NODE_EXTRA_CA_CERTS|(https?|no|all)_proxy|(HTTPS?|NO|ALL)_PROXY")
VERT, ROUGE, INCOMPLET = "vert", "ROUGE", "à voir sur GitHub"


class Inconnu(Exception):
    """Une écriture que cet outil ne sait pas rejouer. Il le dit : passer à côté en silence serait mentir."""


@dataclass(frozen=True)
class Travail:
    serie: str
    cle: str
    cas: dict
    etapes: tuple
    env: dict
    minutes: int
    dossier: str = "."

    @property
    def nom(self) -> str:
        variante = self.cas.get("name") or self.cas.get("mode") or ", ".join(map(str, self.cas.values()))
        return f"{self.serie}:{self.cle}" + (f" ({variante[:40]})" if variante else "")


# ------------------------------------------------------------------ lire les séries

def remplace(texte, cas: dict, connus: dict) -> str:
    def valeur(m: re.Match) -> str:
        if (cle := m[1].strip()).startswith("matrix."):
            return str(cas.get(cle[7:], ""))
        if cle not in connus:
            raise Inconnu(f"expression {m[0]}")
        return str(connus[cle])
    return re.sub(r"\$\{\{(.*?)\}\}", valeur, str(texte))


def vrai(condition, cas: dict, racine: Path) -> bool:
    """Les conditions que nos séries emploient, et rien de plus."""
    for bout in re.sub(r"^\$\{\{|\}\}$", "", str(condition).strip()).split("&&"):
        if (bout := bout.strip()) in ("", "always()", "success()", "True", "github.event_name == 'pull_request'"):
            continue
        # La dernière garde ce qui ne se rejoue jamais ici : une étape qui installe quelque chose pour de bon sur la machine.
        if bout in ("failure()", "cancelled()", "False", "github.event_name == 'push'", "runner.environment == 'github-hosted'"):
            return False
        if m := re.fullmatch(r"matrix\.([\w-]+) *(==|!=) *'([^']*)'", bout):
            if (str(cas.get(m[1], "")) == m[3]) != (m[2] == "=="):
                return False
        elif m := re.fullmatch(r"hashFiles\('([^']+)'\) *!= *''", bout):
            if not any(racine.glob(m[1])):
                return False
        else:
            raise Inconnu(f"condition « {bout} »")
    return True


def touche(motifs: list[str], fichiers: set[str]) -> bool:
    """Le filtre `paths` de GitHub : `**` traverse les dossiers, `*` s'arrête à l'un d'eux, et `!` retire ce qui précède."""
    gardes: set[str] = set()
    for motif in motifs:
        if re.search(r"[?+\[\]]", motif):
            raise Inconnu(f"filtre « {motif} »")
        bouts = re.split(r"(\*\*|\*)", motif.removeprefix("!"))
        forme = re.compile("".join({"**": ".*", "*": "[^/]*"}.get(b, re.escape(b)) for b in bouts))
        vus = {f for f in fichiers if forme.fullmatch(f)}
        gardes = gardes - vus if motif.startswith("!") else gardes | vus
    return bool(gardes)


def travaux(racine: Path, fichiers: set[str] | None = None) -> list[Travail]:
    """Ce que GitHub lancerait pour une pull request qui change ces fichiers ; sans liste, tout."""
    import yaml         # ici seulement : le reste du paquet n'en a pas besoin
    trouves = []
    for chemin in sorted((racine / ".github/workflows").glob("*.y*ml")):
        serie = yaml.safe_load(chemin.read_text(encoding="utf-8"))
        quand = serie.get(True, serie.get("on"))                # « on » se lit « vrai » en YAML
        if "pull_request" not in quand:
            continue
        filtre = (quand["pull_request"] or {}) if isinstance(quand, dict) else {}
        if inconnus := set(filtre) - {"paths", "paths-ignore", "branches", "types"}:
            raise Inconnu(f"{chemin.name} : filtre {inconnus}")
        if fichiers is not None and not touche(filtre.get("paths", ["**"]), fichiers):
            continue
        if fichiers is not None and "paths-ignore" in filtre and not touche(["**", *(f"!{p}" for p in filtre["paths-ignore"])], fichiers):
            continue
        for cle, t in serie["jobs"].items():
            if t.get("name") == NOM:
                continue            # il ne juge que les passages de GitHub
            if inconnus := set(t) & {"services", "container", "uses"}:
                raise Inconnu(f"{chemin.name}, {cle} : {inconnus}")
            matrice = (t.get("strategy") or {}).get("matrix") or {}
            if set(matrice) - {"include"} and (len(matrice) > 1 or not isinstance(next(iter(matrice.values())), list)):
                raise Inconnu(f"{chemin.name}, {cle} : matrice croisée")
            cas = matrice.get("include") or [{nom: v} for nom, valeurs in matrice.items() for v in valeurs] or [{}]
            dossier = ((t.get("defaults") or serie.get("defaults") or {}).get("run") or {}).get("working-directory", ".")
            env = {**(serie.get("env") or {}), **(t.get("env") or {})}
            trouves += [Travail(chemin.stem, cle, c, tuple(t["steps"]), env, int(t.get("timeout-minutes", 30)), dossier) for c in cas]
    return trouves


# ------------------------------------------------------------------ rejouer

def python(t: Travail, racine: Path, tmp: Path) -> Path:
    """Le dossier où `python` est celui que la série demande. Une série qui installe des paquets a le sien, comme sur GitHub."""
    version = next((str(e.get("with", {}).get("python-version", "")) for e in t.etapes if "setup-python" in e.get("uses", "")), "")
    if not (trouve := shutil.which(f"python{version}" if version else "python3")):
        raise Inconnu(f"Python {version} n'est pas installé ici")
    if not (paquets := "\n".join(e["run"] for e in t.etapes if "pip install" in e.get("run", ""))):
        (tmp / "python").mkdir()
        for nom in ("python", "python3"):
            (tmp / "python" / nom).symlink_to(trouve)
        return tmp / "python"
    listes = [(racine / f).read_text(encoding="utf-8") for f in re.findall(r"-r +(\S+)", paquets)]
    place = GARDE / "python" / hashlib.sha256(repr((trouve, t.nom, paquets, listes)).encode()).hexdigest()[:16]
    if not (place / "bin/python").exists():
        subprocess.run([trouve, "-m", "venv", "--clear", str(place)], check=True, capture_output=True)
    return place / "bin"


ARRET, LANCES = threading.Event(), set()      # LANCES : le chef de chaque groupe de programmes en cours


def tue(chef: int) -> None:
    """L'étape, et tout ce qu'elle a lancé."""
    try:
        os.killpg(chef, signal.SIGKILL)
    except ProcessLookupError:
        pass                                # elle vient de finir


def arrete(*_) -> None:
    """Arrêtée de l'extérieur, la répétition emporte ce qu'elle a lancé : sans elle, ces compilations gêneraient les autres pour rien."""
    for appel in (signal.SIGTERM, signal.SIGINT):
        signal.signal(appel, signal.SIG_IGN)
    ARRET.set()
    for chef in list(LANCES):
        tue(chef)
    raise SystemExit("Arrêtée, avec tout ce qu'elle avait lancé.")


def lance(texte: str, options: list[str], dossier: Path, env: dict, secondes: float) -> tuple[int, str]:
    p = subprocess.Popen(["bash", "--noprofile", "--norc", *options, "-c", texte], cwd=dossier, env=env, text=True, errors="replace",
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    LANCES.add(p.pid)
    if ARRET.is_set():                      # l'arrêt est tombé entre les deux lignes d'avant
        tue(p.pid)
    try:
        sortie = p.communicate(timeout=secondes)[0]
        return p.returncode, sortie
    except subprocess.TimeoutExpired:
        tue(p.pid)
        return 124, p.communicate()[0] + "\nTrop long : arrêté."
    finally:
        LANCES.discard(p.pid)


def joue(t: Travail, racine: Path) -> tuple[str, list[str]]:
    """Le verdict d'un travail, et ce qui l'explique."""
    if ARRET.is_set():
        return INCOMPLET, ["arrêtée avant lui"]
    dehors, sautes, tmp = [], 0, Path(tempfile.mkdtemp(prefix="aelyra-ci-"))
    try:
        connus = {"runner.temp": tmp, "runner.os": "Linux", "github.run_number": 813, "github.workspace": racine}
        env = {cle: v for cle, v in os.environ.items() if PASSE.fullmatch(cle)}
        env |= {"PATH": f"{python(t, racine, tmp)}:{os.environ['PATH']}", "CI": "true", "GITHUB_ACTIONS": "true", "RUNNER_TEMP": str(tmp),
                "GITHUB_WORKSPACE": str(racine), "GITHUB_RUN_NUMBER": "813", "GITHUB_STEP_SUMMARY": str(tmp / "resume"), "GITHUB_ENV": str(tmp / "env"),
                "PYTHONDONTWRITEBYTECODE": "1"}
        env |= {cle: remplace(v, t.cas, connus) for cle, v in t.env.items()}
        fin = time.monotonic() + 180 * t.minutes        # trois fois le temps de GitHub : ici, les séries partagent la machine
        for e in t.etapes:
            if "run" not in e:
                if not e["uses"].startswith(SANS_EFFET):
                    dehors.append(f"action {e['uses'].split('@')[0]}")
                continue
            if not vrai(e.get("if", ""), t.cas, racine):
                continue
            titre = (e.get("name") or e["run"].strip().splitlines()[0])[:90]
            if SYSTEME.search(e["run"]):
                dehors.append(f"installation du système, et le reste de l'étape « {titre} »")
                continue
            if re.search(r"GITHUB_(PATH|OUTPUT)", e["run"]):
                raise Inconnu(f"étape « {titre} » : GITHUB_PATH ou GITHUB_OUTPUT")
            propre = env | {cle: remplace(v, t.cas, connus) for cle, v in (e.get("env") or {}).items()}
            options = ["-eo", "pipefail"] if e.get("shell") == "bash" else ["-e"]
            code, sortie = lance(remplace(e["run"], t.cas, connus), options, racine / e.get("working-directory", t.dossier), propre, fin - time.monotonic())
            sautes += sum(map(int, SAUTES.findall(sortie)))
            if code:
                journal = GARDE / "journaux" / f"{re.sub(r'[^\w.-]+', '_', t.nom)}.txt"
                journal.parent.mkdir(parents=True, exist_ok=True)
                journal.write_text(sortie, encoding="utf-8")
                if code == 127 and (absent := re.search(r"(\S+): command not found", sortie)):
                    return INCOMPLET, [*dehors, f"{absent[1]} n'est pas installé ici, étape « {titre} »"]
                return ROUGE, [f"étape « {titre} »", *extrait(sortie), f"journal : {journal}"]
            if (tmp / "env").exists():
                env |= dict(ligne.split("=", 1) for ligne in (tmp / "env").read_text(encoding="utf-8").splitlines() if "=" in ligne)
        return (INCOMPLET if dehors else VERT), dehors + [f"{sautes} essais sautés ici : voir pourquoi avant de compter dessus"] * (sautes > 0)
    except Inconnu as erreur:
        return INCOMPLET, [str(erreur)]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def extrait(sortie: str) -> list[str]:
    """Les lignes qui disent la faute ; à défaut, les dernières."""
    lignes = sortie.splitlines()
    fautes = [ligne for ligne in lignes if re.match(r"(FAIL|ERROR|FAILED|ROUGE)\b|\S*(Error|error|erreur)\b.*:", ligne)]
    return [ligne[:200] for ligne in (fautes or lignes)[:8 if fautes else None][-8:]]


# ------------------------------------------------------------------ réunir

def git(*demande: str) -> str:
    fini = subprocess.run(["git", "-C", str(RACINE), *demande], capture_output=True, text=True)
    if fini.returncode:
        raise SystemExit(f"git {demande[0]} : {fini.stderr.strip()}")
    return fini.stdout.strip()


def chez_nous(pull_requests: list[int]) -> None:
    """Le dépôt est public : chacun peut ouvrir une pull request depuis sa propre copie, et la rejouer serait exécuter son code ici."""
    notres = {ligne.split("\t")[0] for ligne in git("ls-remote", "origin", "refs/heads/*").splitlines()}
    for n in pull_requests:
        if git("rev-parse", f"refs/remotes/pr/{n}") not in notres:
            raise SystemExit(f"PR {n} : sa tête n'est celle d'aucune branche de ce dépôt, son code ne sera pas exécuté ici.")


def reunion(pull_requests: list[int]) -> str:
    """Le commit d'essai : main d'aujourd'hui, ton dernier commit, puis ces pull requests. Il n'appartient à aucune branche."""
    git("fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main", *(f"+refs/pull/{n}/head:refs/remotes/pr/{n}" for n in pull_requests))
    chez_nous(pull_requests)
    signature = {f"GIT_{qui}_{quoi}": v for qui in ("AUTHOR", "COMMITTER") for quoi, v in (("NAME", "Répétition"), ("EMAIL", "repetition@invalid"))}
    commit = git("rev-parse", "origin/main")
    for nom, tete in [("ton dernier commit", "HEAD"), *((f"la PR {n}", f"refs/remotes/pr/{n}") for n in pull_requests)]:
        tete = git("rev-parse", tete)
        if subprocess.run(["git", "-C", str(RACINE), "merge-base", "--is-ancestor", tete, commit]).returncode == 0:
            continue
        essai = subprocess.run(["git", "-C", str(RACINE), "merge-tree", "--write-tree", "--name-only", "--no-messages", commit, tete], capture_output=True, text=True)
        arbre, *disputes = essai.stdout.split("\n")
        if essai.returncode:
            raise SystemExit(f"En conflit avec {nom} : {', '.join(filter(None, disputes)) or essai.stderr.strip()}")
        commit = subprocess.run(["git", "-C", str(RACINE), "commit-tree", arbre, "-p", commit, "-p", tete, "-m", f"Essai avec {nom}"],
                                capture_output=True, text=True, check=True, env=os.environ | signature).stdout.strip()
    return commit


def main(demande: list[str] | None = None) -> int:
    options = argparse.ArgumentParser(prog="python -m tools.coordination.repetition", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--avec", type=int, nargs="+", default=[], metavar="PR")
    options.add_argument("--tout", action="store_true")
    options.add_argument("--seulement", nargs="+", default=[], metavar="SÉRIE[:TRAVAIL]")
    options.add_argument("--liste", action="store_true", help="dit ce qui serait joué, sans rien jouer")
    options.add_argument("-j", type=int, default=(os.cpu_count() or 2) // 2, metavar="N", help="travaux joués en même temps ; plusieurs occupent déjà tous les coeurs")
    choix = options.parse_args(demande)
    if oublies := git("status", "--porcelain", "--untracked-files=normal"):
        print(f"Attention, hors de tout commit, donc invisible pour GitHub comme pour cet essai :\n{oublies}")
    commit = reunion(choix.avec)
    dossier = Path(tempfile.mkdtemp(prefix="aelyra-essai-"))
    git("worktree", "add", "-q", "--detach", str(dossier), commit)
    try:
        fichiers = None if choix.tout or choix.seulement else set(git("diff", "--name-only", "-z", "origin/main", commit).split("\0")) - {""}
        prevus = [t for t in travaux(dossier, fichiers) if not choix.seulement or {t.serie, f"{t.serie}:{t.cle}"} & set(choix.seulement)]
        print(f"Contenu {git('rev-parse', commit + '^{tree}')[:12]} : {len(prevus)} travaux à rejouer.", flush=True)
        if choix.liste or not prevus:
            print("\n".join(f"  {t.nom}" for t in prevus))
            return 0
        rendu = verdict(prevus, dossier, max(1, choix.j))
        if laisses := git("-C", str(dossier), "status", "--porcelain", "--untracked-files=all"):
            print(f"Laissé dans le dossier commun : un autre travail a pu passer grâce à ces fichiers, que GitHub ne lui donnerait pas.\n{laisses}")
        return rendu
    finally:
        git("worktree", "remove", "--force", str(dossier))


def verdict(prevus: list[Travail], dossier: Path, ensemble: int) -> int:
    debut, rouges, incomplets = time.monotonic(), [], 0
    with ThreadPoolExecutor(ensemble) as equipe:
        en_cours = {equipe.submit(joue, t, dossier): t for t in prevus}
        for fini in as_completed(en_cours):
            t, (avis, detail) = en_cours[fini], fini.result()
            if avis == ROUGE:
                rouges.append(t)
                print(f"  ?  {t.nom} : rouge une première fois, je le rejouerai seul", flush=True)
                continue
            incomplets += avis == INCOMPLET
            print(f"  {avis}  {t.nom}" + "".join(f"\n        {ligne}" for ligne in detail), flush=True)
    surs = 0
    for t in rouges:            # seul, sans voisin qui lui prenne la machine ou le même fichier
        avis, detail = joue(t, dossier)
        surs += avis == ROUGE
        print(f"  {avis}  {t.nom}, rejoué seul" + "".join(f"\n        {ligne}" for ligne in detail), flush=True)
    print(f"{len(prevus)} travaux en {time.monotonic() - debut:.0f} s : {surs} rouges, {incomplets} à finir de voir sur GitHub, le reste est vert.")
    return 1 if surs else 0


if __name__ == "__main__":
    for appel in (signal.SIGTERM, signal.SIGINT):
        signal.signal(appel, arrete)
    sys.exit(main())
