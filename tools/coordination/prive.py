"""Rien de privé dans le dépôt : il est public, et ce qui y est poussé une fois ne se reprend pas.

Ce contrôle lit tout le dossier, puis chaque commit que `main` n'a pas encore, messages compris : un jeton retiré
au commit suivant reste lisible dans l'historique. Sur GitHub, il lit aussi le titre et la description de la pull
request. Il ne cherche que des formes sûres, pour ne jamais gêner sans raison. Un mot de passe seul n'a pas de forme :
il ne se voit qu'à côté de son nom, ou dans une commande. Ailleurs, seule l'attention de qui écrit le tient dehors.

Il dit où, jamais quoi : le journal de la CI est public lui aussi.

    python -m tools.coordination.prive
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

JETON = (r"\b(gh[pousr]_\w{30,}|github_pat_\w{30,}|glpat-[\w-]{20,}|sk-[\w-]{20,}|[rs]k_live_\w{16,}|whsec_[\w+/]{20,}|xox[abeoprs]-[\w-]{10,}|(AKIA|ASIA)[0-9A-Z]{16}|AIza[\w-]{35}"
         r"|ya29\.[\w-]{20,}|GOCSPX-[\w-]{20,}|hf_\w{30,}|npm_\w{36}|pypi-[\w-]{50,}|sbp_[0-9a-f]{40}|shp(at|ca|pa|ss)_[0-9a-f]{32}|dop_v1_[0-9a-f]{64}|SG\.[\w-]{22}\.[\w-]{43}"
         r"|tskey-\w+|PVEAPIToken=\S+=[0-9a-f-]{36}|eyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{10,}|discord(app)?\.com/api/webhooks/\d+/[\w-]{20,}|[MNO][\w-]{23,27}\.[\w-]{6}\.[\w-]{27,})")
# Un mot de passe seul n'a pas de forme : il se voit à ce qui l'entoure. ANNONCE le nomme. MOT lui ressemble, avec des lettres et des chiffres,
# et n'est ni une variable, ni un appel, ni un chemin, ni une adresse, ni le nom d'une méthode de chiffrement.
ANNONCE, ENTRE, SIGNE = r"\b(mots? de passe|mdp|password|passwd|passphrase)", r"[\s*`\"'«]", r"[^\s`\"'|»)]"
MOT = (rf"(?![$/~.-]|\w+://|argon|bcrypt|scrypt|pbkdf|sha-?\d|md5|aes|wpa\d|base64|ed25519)"
       rf"(?={SIGNE}*\d)(?={SIGNE}*[a-z])(?!{SIGNE}*[<{{(\[]){SIGNE}{{6,}}+")
ECRIT = "(?i)" + "|".join((
    r"(password|passwd|passphrase|mot_de_passe|mdp)\w{0,30}[\"']?\s*[:=]\s*(?P<bord>[\"'])(?![$<{%*])[^\"'\s]{6,}(?P=bord)",     # entre guillemets, dans du code
    r"(?m-i:^\s*(export |- )?[A-Z_]*(PASSWORD|PASSWD|MDP)(=|: )[^\s\"'$<{(*]{6,})",                                            # sans guillemets, comme dans un fichier .env
    rf"{ANNONCE}{ENTRE}{{0,6}}(est\b|[:|]){ENTRE}{{0,6}}{MOT}",                                                                # dans une phrase, une liste, un tableau
    rf"{ANNONCE}\s*=\s*{MOT}(?<!,)(?!\))",                                                                                   # dans un réglage ; devant « , » ou « ) », c'est l'argument d'un appel
    rf"{ANNONCE}{ENTRE}{{1,6}}(?!\w+=)(?={SIGNE}{{8}})(?=\S*\d\S*[a-z]|\S*[!@#%&]){MOT}",                                      # sans signe entre les deux : s'il ne peut guère être autre chose
    r"\bsshpass\s+-p\s*[\"']?[^\s\"'$<{]",
    r"\bcurl\b[^\n|;]*\s(-u|--user)(?!-)[ =]*[\"']?[^\s:\"']+:[^\s\"'$<{]",
    r"(-(ci)?password[ =]|/pass:|ConvertTo-SecureString\s+(-String\s+)?|net use[^\n]*(/user:|\\\\)\S+\s+|smbclient[^\n]*-U\s*\S+%|mysql[^\n]*\s-p"
    rf"|(plink|pscp|psftp)[^\n]*\s-pw\s+|openssl passwd[^\n]*\s)[\"']?{MOT}",                                                  # donné à une commande
    rf"(chpasswd\s*<<<\s*[^\s:]{{1,64}}:|(?m:^)[ \t]*root:(?=[^\s:]+(\s|$))){MOT}",                                             # « qui:mot », pour chpasswd
    rf"(echo|printf)\s+(-\w+\s+)?([^\s:]{{1,64}}:)?+[\"']?{MOT}[\"']?\s*\|[^\n]*(chpasswd|smbpasswd|sudo -S)",                     # le même, ou un mot seul, passé par un tube
))
# Sans l'un de ces mots, rien de tout cela ne peut se trouver : les chercher d'abord épargne la lecture du reste du dépôt, neuf textes sur dix.
INDICES = ("passw", "passphrase", "de passe", "de_passe", "mdp", "/pass:", "sshpass", "securestring", "net use", "smbclient", "mysql", "plink", "pscp", "psftp", "curl", "root:", "sudo")
FORMES = {
    "clé privée": (r"-----BEGIN [A-Z ]*PRIVATE KEY( BLOCK)?-----(\s|\\[nr]|[\"',+]|(Proc-Type|DEK-Info|Version|Comment): [^\n\\]*+)*[A-Za-z0-9+/]{40}"
                   r"|(?i:\b(private|preshared)_?key)[\"']?\s*[=:]\s*[\"']?[A-Za-z0-9+/]{43}="),                              # la seconde est celle de WireGuard
    "jeton": JETON,
    "mot de passe écrit": ECRIT,
    "lien avec mot de passe": r"://[^\s/:@\"'<>{}$]+:[^\s/:@\"'<>{}$]{4,}@[\w-]",
    "adresse d'une machine": (r"(?i)(?<!\w)(?<!\d\.)(?!\d\.\d\.)(\d{1,3}\.){3}\d{1,3}(?!\w|\.\d)|(?<![\w:])(f[cd][0-9a-f]{2}|fe80|[23][0-9a-f]{3}):[0-9a-f:]*[0-9a-f:](?![\w:])"
                              r"|(?<![\w:-])[0-9a-f]{2}([:-][0-9a-f]{2}){5}(?![\w:-])|(?<![\w-])[\w-]{1,63}\.[\w-]{1,63}\.ts\.net\b"),                  # IPv4, sauf ce qui ressemble à une version (4.0.3.7), IPv6, carte réseau, Tailscale
    "dossier personnel": r"(?i)(\b[a-z]:|/[a-z])[\\/]+Users[\\/]+(?!(nom|quelqu'un|public|default|user|username|utilisateur|runneradmin)\b)[^\\/\s\"'`<>|:*?%${]+",
    "courriel personnel": r"(?i)(?<![\w.+-])[\w.+-]{1,64}@(gmail|googlemail|hotmail|outlook|live|yahoo|icloud|proton|protonmail|gmx|orange|free|sfr|laposte|wanadoo|bbox)\.[a-z]{2,3}\b",
}
FICHIER = r"(?i)(\.env(\.(local|production))?|id_(rsa|dsa|ecdsa|ed25519)|\.(pem|key|p12|pfx|ppk|kdbx|jks|keystore))$"     # son nom suffit : chiffré ou non, il n'a rien à faire ici
# Adresses inventées, dans des essais et des exemples. Une nouvelle se prend dans 192.0.2.0/24, réservé à cet usage ; déjà poussée, elle s'ajoute ici et la relecture juge.
EXEMPLES = {"10.0.0.2", "10.0.0.4", "10.0.0.5", "10.0.0.12", "100.64.0.10", "100.101.2.3", "192.168.1.4", "192.168.1.20", "192.168.50.10", "100.128.0.1",
            "fe80::1", "fd7a:115c:a1e0::1", "fd7a:115c:a1e0::10", "fd7a:115c:a1e1::10", "vm.abc.ts.net", "NOM_DE_LA_VM.exemple.ts.net"}
LIBRES = [ipaddress.ip_network(r) for r in ("0.0.0.0/8", "127.0.0.0/8", "169.254.0.0/16", "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "224.0.0.0/3", "2001:db8::/32")]


def machine(vu: str) -> bool:
    """Cette adresse désigne-t-elle une machine ? Ni un réseau entier, ni un masque, ni un exemple, ni une heure ou une version qui lui ressemble."""
    if vu in EXEMPLES or vu.endswith((".0", "::")) or vu.lower() in ("00:00:00:00:00:00", "ff:ff:ff:ff:ff:ff"):
        return False
    if vu.lower().endswith(".ts.net") or re.fullmatch(r"(..[:-]){5}..", vu):
        return True
    try:
        adresse = ipaddress.ip_address(vu)
    except ValueError:
        return False
    return not any(adresse in reseau for reseau in LIBRES)


def cherche(brut: str | bytes, fichier: str = "") -> Iterator[tuple[int, str]]:
    """La ligne et la sorte de ce qui n'a rien à faire ici. Jamais le texte trouvé."""
    if re.search(FICHIER, fichier):
        yield 1, "fichier de clés"
    textes, formes = [brut], FORMES
    if isinstance(brut, bytes):
        textes = [brut.decode("utf-16" if brut[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "replace")]      # en UTF-16, ce qu'écrit « > » dans PowerShell
        if "\0" in textes[0][:8000]:                                                                 # une image, un son : seule une forme longue ne s'y lit pas par hasard
            textes.append(textes[0].replace("\0", ""))                                               # et s'y écrit parfois sur deux octets par lettre
            formes = {nom: FORMES[nom] for nom in ("clé privée", "jeton")}
    for texte in textes:
        bas = texte.lower()
        for nom, motif in formes.items():
            if nom == "mot de passe écrit" and not any(mot in bas for mot in INDICES):
                continue
            for vu in re.finditer(motif, texte):
                if nom != "adresse d'une machine" or machine(vu[0]):
                    yield texte.count("\n", 0, vu.start()) + 1, nom


def octets(*demande: str) -> bytes:
    return subprocess.run(["git", "-c", "core.quotepath=off", *demande], capture_output=True, check=True).stdout


def git(*demande: str) -> str:
    return octets(*demande).decode("utf-8", "replace")


def dossier(racine: Path) -> Iterator[tuple[str, str, bytes]]:
    """Chaque fichier que git connaît ou pourrait prendre, même hors de tout commit : sa place, son nom, son contenu."""
    for nom in sorted(set(git("-C", str(racine), "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")) - {""}):
        chemin = racine / nom
        if chemin.is_file() and not chemin.is_symlink():
            yield nom, nom, chemin.read_bytes()


def commits(racine: Path, depuis: str = "origin/main") -> Iterator[tuple[str, str, str | bytes]]:
    """Pour chaque commit que `depuis` n'a pas : son message, puis ce qu'il ajoute à chaque fichier. Ce que git ne montre pas se lit en entier."""
    journal = git("-C", str(racine), "log", "-p", "-U0", "--no-color", "--no-ext-diff", "--no-textconv", "--diff-merges=remerge", "--format=%x00%h%n%B%x00", f"{depuis}..HEAD")
    morceaux = journal.split("\0")[1:]
    for entete, ajouts in zip(morceaux[::2], morceaux[1::2]):
        commit, _, message = entete.partition("\n")
        yield f"commit {commit}, son message", "", message
        for fichier in re.split(r"^diff --git ", ajouts, flags=re.M)[1:]:
            nom = re.search(r"^(?:\+\+\+ b/(.*?)\t?|Binary files .* and b/(.*) differ)$", fichier, re.M)
            if nom and nom[2]:
                yield f"commit {commit}, {nom[2]}", nom[2], octets("-C", str(racine), "cat-file", "blob", f"{commit}:{nom[2]}")
            elif nom:                                                                              # sinon, le commit ne fait que le supprimer
                yield f"commit {commit}, {nom[1]}", nom[1], "\n".join(ligne[1:] for ligne in fichier[nom.end():].split("\n") if ligne.startswith("+"))


def annonces(racine: Path) -> Iterator[tuple[str, str, str]]:
    """Ce qui se publie hors des commits : le message de chaque étiquette et, sur GitHub, le titre et la description de la pull request."""
    for etiquette in git("-C", str(racine), "for-each-ref", "refs/tags", "--format=%(objecttype)%00%(refname:short)%00%(contents)%00%00").split("\0\0\n")[:-1]:
        sorte, nom, message = etiquette.split("\0")
        if sorte == "tag":                                                                         # une étiquette simple n'a pas de message à elle
            yield f"étiquette {nom}, son message", "", message
    if evenement := os.environ.get("GITHUB_EVENT_PATH"):
        demande = json.loads(Path(evenement).read_text("utf-8")).get("pull_request") or {}
        yield "pull request, son titre", "", demande.get("title") or ""
        yield "pull request, sa description", "", demande.get("body") or ""


def main(racine: Path = Path(".")) -> int:
    trouves = {}
    for ou, fichier, brut in dossier(racine):
        for ligne, nom in cherche(brut, fichier):
            trouves.setdefault((ou, nom), f"{ou}:{ligne}")
    for ou, fichier, brut in (*commits(racine), *annonces(racine)):
        for _, nom in cherche(brut, fichier):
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
