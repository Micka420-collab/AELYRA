"""Lit l'essentiel d'une image sans la décoder : taille, durées, reprise en boucle, description du flux.

Rien à installer. Ces lecteurs ne servent qu'à vérifier les fichiers de la page d'accueil.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import struct
from typing import Iterator
import xml.etree.ElementTree as ET

# Boîtes qui en contiennent d'autres, et le nombre d'octets à sauter avant la première.
PARENTS = {b"moov": 0, b"trak": 0, b"mdia": 0, b"minf": 0, b"stbl": 0, b"edts": 0,
           b"iprp": 0, b"ipco": 0, b"meta": 4, b"stsd": 8, b"av01": 78}
SVG_INTERDITS = {"script", "foreignObject", "iframe", "a"}


def boites(donnees: bytes, debut: int = 0, fin: int | None = None) -> Iterator[tuple[bytes, int, int]]:
    """Toutes les boîtes du conteneur, imbriquées comprises : nom, début et fin du contenu."""
    fin = len(donnees) if fin is None else fin
    while debut + 8 <= fin:
        taille, nom = struct.unpack_from(">I4s", donnees, debut)
        entete = 8
        if taille == 1:
            taille, entete = struct.unpack_from(">Q", donnees, debut + 8)[0], 16
        elif taille == 0:
            taille = fin - debut
        if taille < entete or debut + taille > fin:
            raise ValueError(f"boîte {nom!r} abîmée")
        yield nom, debut + entete, debut + taille
        if nom in PARENTS:
            yield from boites(donnees, debut + entete + PARENTS[nom], debut + taille)
        debut += taille


@dataclass(frozen=True)
class Animation:
    largeur: int
    hauteur: int
    durees: tuple[float, ...]           # en secondes, image par image
    boucle: bool
    descriptions: tuple[bytes, ...]     # les boîtes av1C : sans elles, un navigateur refuse le fichier

    @property
    def lisible(self) -> bool:
        return len(self.descriptions) == 2 and all(len(d) >= 4 and d[0] == 0x81 for d in self.descriptions)


def avif(donnees: bytes) -> Animation:
    """Une image AVIF animée, telle qu'un navigateur la comprend."""
    if donnees[4:8] != b"ftyp" or b"avis" not in donnees[8:struct.unpack_from(">I", donnees)[0]]:
        raise ValueError("ce fichier n'est pas une image AVIF animée")
    taille, echelle, durees, boucle, descriptions = (0, 0), 0, [], True, []
    for nom, debut, _fin in boites(donnees):
        if nom == b"av01":
            taille = struct.unpack_from(">HH", donnees, debut + 24)
        elif nom == b"av1C":
            descriptions.append(donnees[debut:_fin])
        elif nom == b"mdhd":
            echelle = struct.unpack_from(">I", donnees, debut + (20 if donnees[debut] else 12))[0]
        elif nom == b"stts":
            for i in range(struct.unpack_from(">I", donnees, debut + 4)[0]):
                nombre, duree = struct.unpack_from(">II", donnees, debut + 8 + 8 * i)
                durees += [duree / echelle] * nombre
        elif nom == b"elst":
            boucle = bool(donnees[debut + 3] & 1)
    return Animation(*taille, tuple(durees), boucle, tuple(descriptions))


def webp(donnees: bytes) -> tuple[int, int]:
    """Largeur et hauteur d'une image WebP."""
    if donnees[:4] != b"RIFF" or donnees[8:12] != b"WEBP":
        raise ValueError("ce fichier n'est pas une image WebP")
    genre = donnees[12:16]
    if genre == b"VP8X":
        return 1 + int.from_bytes(donnees[24:27], "little"), 1 + int.from_bytes(donnees[27:30], "little")
    if genre == b"VP8L":
        bits = int.from_bytes(donnees[21:25], "little")
        return 1 + (bits & 0x3FFF), 1 + (bits >> 14 & 0x3FFF)
    largeur, hauteur = struct.unpack_from("<HH", donnees, 26)
    return largeur & 0x3FFF, hauteur & 0x3FFF


def svg(texte: str) -> tuple[tuple[float, float], list[str]]:
    """Taille d'un dessin SVG, et ce qu'il ne devrait pas contenir : code, lien, appel vers l'extérieur."""
    racine = ET.fromstring(texte)
    problemes = []
    for balise in racine.iter():
        nom = balise.tag.rpartition("}")[2]
        if nom in SVG_INTERDITS:
            problemes.append(f"balise {nom}")
        for cle, valeur in balise.attrib.items():
            cle = cle.rpartition("}")[2]
            if cle.startswith("on"):
                problemes.append(f"attribut {cle}")
            if cle == "href" and not valeur.startswith(("#", "data:image/")):
                problemes.append(f"appel vers {valeur[:60]}")
            if re.search(r"url\((?!#)", valeur):
                problemes.append(f"appel dans {cle}")
    if racine.find("{*}title") is None:
        problemes.append("pas de titre")
    _, _, largeur, hauteur = map(float, racine.attrib["viewBox"].split())
    return (largeur, hauteur), problemes


def taille(chemin: Path) -> tuple[float, float]:
    """Largeur et hauteur, quel que soit le format."""
    if chemin.suffix == ".svg":
        return svg(chemin.read_text(encoding="utf-8"))[0]
    if chemin.suffix == ".avif":
        image = avif(chemin.read_bytes())
        return image.largeur, image.hauteur
    return webp(chemin.read_bytes())
