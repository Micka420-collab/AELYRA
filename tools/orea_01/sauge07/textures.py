"""Oréa | Maison Sauge 07. Télécharge les textures Poly Haven (CC0) hors du dépôt et vérifie chaque octet.

    python textures.py DOSSIER            vérifie contre les reçus du dépôt, télécharge ce qui manque
    python textures.py DOSSIER --recus    après relecture à l'œil : écrit les reçus d'un jeu nouveau

Les fichiers ne vont jamais dans le dépôt : seuls restent la source, la licence, la taille et l'empreinte SHA-256.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ICI = Path(__file__).resolve().parent
RECUS = ICI.parents[2] / "assets" / "library" / "orea" / "sources-maison-sauge.json"
CARTES = {"Couleur": "Diffuse", "Normale": "nor_dx", "ORM": "arm"}
HOTES = {"api.polyhaven.com", "dl.polyhaven.org"}
LIMITE = 32 * 1024 * 1024
TAILLES = {2048: "2k", 1024: "1k"}


def prend(url, limite):
    """Lit une adresse de la liste, jamais plus d'octets que prévu, jamais après une redirection ailleurs."""
    def permis(u):
        v = urlparse(u)
        if v.scheme != "https" or v.netloc not in HOTES:
            raise ValueError("Hôte hors liste : " + u)
    permis(url)
    for essai in range(4):
        try:
            with urlopen(Request(url, headers={"User-Agent": "AELYRA-Maison-Sauge/1.0 (outil de fabrication, telechargement ponctuel)"}), timeout=60) as flux:
                permis(flux.url)
                octets = flux.read(limite + 1)
            if len(octets) > limite:
                raise ValueError("Fichier plus gros que prévu : " + url)
            return octets
        except OSError:
            if essai == 3:
                raise
            time.sleep(2 ** essai)


def pose(chemin, octets):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    part = chemin.with_name(chemin.name + ".part")
    part.write_bytes(octets)
    os.replace(part, chemin)


def jeux():
    return json.loads((ICI / "matieres.json").read_text("utf-8"))["jeux"]


def nom(jeu, carte):
    return f"T_Sauge07_{jeu}_{carte}.jpg"


def recus():
    return json.loads(RECUS.read_text("utf-8")) if RECUS.exists() else []


def verifie(octets, attendu, chemin):
    if len(octets) != attendu["bytes"] or hashlib.sha256(octets).hexdigest() != attendu["sha256"]:
        raise ValueError("Empreinte différente du reçu : " + str(chemin))


def assure(dossier):
    """Rend le dossier complet, ou s'arrête. Un fichier présent mais faux n'est pas remplacé en silence."""
    dossier = Path(dossier)
    connus = {r["id"]: r for r in recus()}
    manque = set(jeux()) - set(connus)
    if manque:
        raise ValueError("Jeu sans reçu : " + ", ".join(sorted(manque)))
    for jeu in jeux():
        for f in connus[jeu]["files"]:
            chemin = dossier / f["name"]
            if chemin.exists():
                verifie(chemin.read_bytes(), f, chemin)
            else:
                octets = prend(f["url"], f["bytes"])
                verifie(octets, f, chemin)
                pose(chemin, octets)
    return dossier


def note(dossier):
    """Écrit les reçus des jeux nouveaux. Ceux qui existent déjà ne bougent pas."""
    from PIL import Image
    dossier, table = Path(dossier), {r["id"]: r for r in recus()}
    for jeu, fiche in jeux().items():
        if jeu in table:
            continue
        api = json.loads(prend("https://api.polyhaven.com/files/" + jeu, 4 * 1024 * 1024))
        cartes, fichiers = dict(CARTES, **({"Masque": "Mask"} if fiche.get("masque") else {})), []
        for carte, source in cartes.items():
            f = api[source][TAILLES[fiche["pixels"]]]["jpg"]
            octets = prend(f["url"], LIMITE)
            if len(octets) != f["size"] or hashlib.md5(octets, usedforsecurity=False).hexdigest() != f["md5"]:
                raise ValueError("Livraison abîmée : " + f["url"])
            chemin = dossier / nom(jeu, carte)
            pose(chemin, octets)
            with Image.open(chemin) as image:
                image.load()
                if min(image.size) != fiche["pixels"] or max(image.size) > 1.5 * fiche["pixels"]:
                    raise ValueError(f"{chemin.name} : {image.size}")
                pixels = list(image.size)
            fichiers.append({"name": chemin.name, "url": f["url"], "bytes": len(octets), "sha256": hashlib.sha256(octets).hexdigest(), "pixels": pixels})
        table[jeu] = {"id": jeu, "credit": "Poly Haven, " + fiche["auteurs"], "license": "CC0-1.0", "source": "https://polyhaven.com/a/" + jeu,
                      "terms": "https://polyhaven.com/license", "category": "Textures & Materials", "files": fichiers}
        print(jeu, sum(f["bytes"] for f in fichiers))
    RECUS.write_text(json.dumps([table[j] for j in jeux()], ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    if "--recus" in sys.argv[2:]:
        note(sys.argv[1])
    print(assure(sys.argv[1]))
