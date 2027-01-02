"""Rien de privé dans le dépôt : il est public, et ce qui y est poussé une fois ne se reprend pas.

Ce contrôle lit tout le dossier, puis chaque commit que `main` n'a pas encore, messages compris : un jeton retiré
au commit suivant reste lisible dans l'historique. Il ne cherche que des formes sûres, pour ne jamais gêner sans
raison. Un mot de passe n'a pas de forme : rien ici ne le reconnaîtra, seule l'attention de qui écrit le tient dehors.

Il dit où, jamais quoi : le journal de la CI est public lui aussi.

    python -m tools.coordination.prive
"""
from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

JETON = (r"\b(gh[pousr]_\w{30,}|github_pat_\w{30,}|sk-[\w-]{20,}|[rs]k_live_\w{16,}|whsec_[\w+/]{20,}|xox[abeoprs]-[\w-]{10,}|(AKIA|ASIA)[0-9A-Z]{16}|AIza[\w-]{35}"
         r"|tskey-\w+|PVEAPIToken=\S+=[0-9a-f-]{36}|eyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{10,}|discord(app)?\.com/api/webhooks/\d+/[\w-]{20,})")
FORMES = {
    "clé privée": r"-----BEGIN [A-Z ]*PRIVATE KEY-----(\s|\\[nr]|[\"',+])*[A-Za-z0-9+/]{40}",
    "jeton": JETON,
    "lien avec mot de passe": r"://[^\s/:@\"'<>{}$]+:[^\s/:@\"'<>{}$]{4,}@[\w-]",
    "adresse d'une machine": r"(?<!\w)(?<!\d\.)(10\.\d{1,3}|192\.168|172\.(1[6-9]|2\d|3[01])|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7]))(\.\d{1,3}){2}(?!\w|\.\d)",
    "courriel personnel": r"(?i)[\w.+-]+@(gmail|googlemail|hotmail|outlook|live|yahoo|icloud|proton|protonmail|gmx|orange|free|sfr|laposte|wanadoo|bbox)\.[a-z]{2,3}\b",
}
FICHIER = r"(?i)(\.env(\.(local|production))?|id_(rsa|dsa|ecdsa|ed25519)|\.(pem|key|p12|pfx|ppk|kdbx|jks|keystore))$"     # son nom suffit : chiffré ou non, il n'a rien à faire ici
# Adresses inventées, dans des essais et des exemples. Une nouvelle se prend dans 192.0.2.0/24, réservé à cet usage ; déjà poussée, elle s'ajoute ici et la relecture juge.
EXEMPLES = {"10.0.0.2", "10.0.0.3", "10.0.0.4", "10.0.0.5", "10.0.0.12", "100.64.0.10", "100.101.2.3", "192.168.1.4", "192.168.1.20", "192.168.50.10"}


def cherche(texte: str, fichier: str = "") -> Iterator[tuple[int, str]]:
    """La ligne et la sorte de ce qui n'a rien à faire ici. Jamais le texte trouvé."""
    if re.search(FICHIER, fichier):
        yield 1, "fichier de clés"
    for nom, motif in FORMES.items():
        for vu in re.finditer(motif, texte):
            if vu[0] not in EXEMPLES and not vu[0].endswith(".0"):                                  # « .0 » nomme un réseau entier
                yield texte.count("\n", 0, vu.start()) + 1, nom


def git(*demande: str) -> str:
    return subprocess.run(["git", "-c", "core.quotepath=off", *demande], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout


def dossier(racine: Path) -> Iterator[tuple[str, str, str]]:
    """Chaque fichier que git connaît ou pourrait prendre, même hors de tout commit : sa place, son nom, son texte."""
    for nom in sorted(set(git("-C", str(racine), "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")) - {""}):
        chemin = racine / nom
        if chemin.is_file() and not chemin.is_symlink():
            brut = chemin.read_bytes()
            yield nom, nom, "" if b"\0" in brut[:8000] else brut.decode("utf-8", "replace")


def commits(racine: Path, depuis: str = "origin/main") -> Iterator[tuple[str, str, str]]:
    """Pour chaque commit que `depuis` n'a pas : son message, puis ce qu'il ajoute à chaque fichier."""
    journal = git("-C", str(racine), "log", "-p", "-U0", "--no-color", "--no-ext-diff", "--no-textconv", "--diff-merges=remerge", "--format=%x00%h%n%B%x00", f"{depuis}..HEAD")
    morceaux = journal.split("\0")[1:]
    for entete, ajouts in zip(morceaux[::2], morceaux[1::2]):
        commit, _, message = entete.partition("\n")
        yield f"commit {commit}, son message", "", message
        for fichier in re.split(r"^diff --git ", ajouts, flags=re.M)[1:]:
            nom = re.search(r"^(?:\+\+\+ b/(.*?)\t?|Binary files .* and b/(.*) differ)$", fichier, re.M)
            if nom:                                                                                # sinon, le commit ne fait que le supprimer
                yield f"commit {commit}, {nom[1] or nom[2]}", nom[1] or nom[2], "\n".join(ligne[1:] for ligne in fichier[nom.end():].split("\n") if ligne.startswith("+"))


def main(racine: Path = Path(".")) -> int:
    trouves = {}
    for ou, fichier, texte in dossier(racine):
        for ligne, nom in cherche(texte, fichier):
            trouves.setdefault((ou, nom), f"{ou}:{ligne}")
    for ou, fichier, texte in commits(racine):
        for _, nom in cherche(texte, fichier):
            trouves.setdefault((ou, nom), ou)
    for (_, nom), place in trouves.items():
        print(f"{place} : {nom}")
    if trouves:
        print("Le dépôt est public. Ce qui est déjà poussé est à considérer comme lu : changer d'abord la clé ou le jeton, l'enlever ensuite.")
        return 1
    print("Rien de privé, ni dans le dossier, ni dans les commits que main n'a pas encore.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
