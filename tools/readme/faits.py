"""Ce que la page d'accueil affirme sur le jeu, comparé à `design/data`.

Un chiffre de la page n'est jamais une promesse en l'air : il est compté ici, dans les données du jeu.
La page peut en dire moins que le jeu, jamais plus : une recette ajoutée ne bloque personne, une recette retirée se voit.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Callable, Iterator
import unicodedata

from tools.world.ronde import Ronde

from .page import RACINE, Page

LETTRES = ("zéro", "une", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", "onze", "douze",
           "treize", "quatorze", "quinze", "seize")


class Donnees:
    """Les tables de `design/data`, lues à la demande."""

    def __init__(self, racine: Path = RACINE):
        self.dossier, self._lues = racine / "design/data", {}

    def __getitem__(self, nom: str) -> dict:
        if nom not in self._lues:
            self._lues[nom] = json.loads((self.dossier / f"{nom}.json").read_text(encoding="utf-8"))
        return self._lues[nom]

    def fiches(self, nom: str, **criteres) -> list[dict]:
        return [f for f in self[nom]["records"] if all(f.get(c) == v for c, v in criteres.items())]

    def textes(self, nom: str) -> str:
        """Tout le texte d'une table, avec les mots du lexique."""
        texte = json.dumps(self[nom], ensure_ascii=False)
        for jeton, mot in self["lexicon"]["tokens"].items():
            texte = texte.replace("{" + jeton + "}", mot)
        return simple(texte)

    def villes(self) -> set[str]:
        """Les villes où l'on peut avoir une maison, un enclos et le quartier général de sa guilde."""
        maisons = {f["zone_id"] for f in self.fiches("estate_plots", type="house")}
        guildes = {f["zone_id"] for f in self.fiches("estate_plots", type="guild_hq")}
        return maisons & guildes

    def souches(self) -> int:
        return self["mounts"]["rules"]["strains"]["per_family"]


def simple(texte: str) -> str:
    """Espaces insécables ramenées à des espaces simples : la page et les données ne mettent pas les mêmes."""
    return re.sub(r"[ \u00a0\u202f]+", " ", texte)


def lu(mot: str) -> int | None:
    """Le nombre que dit un mot de la page, en chiffres ou en lettres."""
    mot = mot.lower()
    return int(mot) if mot.isdecimal() else LETTRES.index(mot) if mot in LETTRES else None


def adresse(texte: str) -> str:
    """Le texte tel qu'un nom de fichier le porterait : sans accent, sans majuscule, avec des tirets."""
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower())


@dataclass(frozen=True)
class Nombre:
    """Un nombre de la page : la phrase où il se trouve, et la façon de le compter.

    `exact` : trop petit, il tromperait autant que trop grand. Une région dangereuse que la page tait, par exemple.
    """
    motif: str
    compte: Callable[[Donnees], int]
    exact: bool = False

    def ecrit(self, valeur: int, modele: str) -> str:
        if modele.isdigit():
            return str(valeur)
        mot = LETTRES[valeur] if valeur < len(LETTRES) else str(valeur)
        return mot.capitalize() if modele[0].isupper() else mot


NOMBRES = (
    Nombre(r"\*\*(\w+) ruines\*\*, et une pierre gravée dans chacune", lambda d: sum(bool(f["stele"]) for f in d.fiches("ruins"))),
    Nombre(r"\*\*(\w+) montures\*\*", lambda d: len(d.fiches("mounts", role="mount"))),
    Nombre(r"\*\*(\w+) régions\.\*\*", lambda d: len(d.fiches("zones"))),
    Nombre(r"que dans (\w+) d’entre elles, et seulement si tu as dit oui", lambda d: sum(f["risk"] in ("opt_in_pvp", "arena") for f in d.fiches("zones")), exact=True),
    Nombre(r"dans l’une des (\w+) villes", lambda d: len(d.villes())),
    Nombre(r"\*\*(\w+) recettes\*\*", lambda d: len(d.fiches("recipes"))),
    Nombre(r"\*\*(\w+) robes par espèce\.\*\*", lambda d: d.souches() * (d.souches() + 1) // 2),
    Nombre(r"\*\*(\w+) donjons\.\*\*", lambda d: len(d.fiches("dungeons"))),
    Nombre(r"(\w+) te laissent entrer sans compagnie", lambda d: len(d.fiches("dungeons", solo_policy="allowed_unscaled"))),
    Nombre(r"le combat des (\w+) classes", lambda d: len(d.fiches("classes"))),
    Nombre(r"(\w+) quêtes, \w+ missions", lambda d: len(d.fiches("quests"))),
    Nombre(r"quêtes, (\w+) missions", lambda d: len(d.fiches("missions"))),
    Nombre(r"missions, (\w+) donjons", lambda d: len(d.fiches("dungeons"))),
    Nombre(r"et (\w+) votes où tout le serveur", lambda d: len(d.fiches("server_choices"))),
    Nombre(r"## (\w+) villes marchent encore", lambda d: d["titans"]["rules"]["walkers"], exact=True),
)

# Une ligne du tableau des classes : l'arme, le nom, puis ce qu'on dit d'elle.
CLASSE = re.compile(r'<tr><td[^>]*><img [^>]*alt="([^"]+)"></td><td><b>([^<]+)</b><br>([^<]+)</td></tr>')

# La phrase sur les minutes, selon le décalage de l'heure locale. Aucun pays n'en a d'autre aujourd'hui.
PLAGES = {
    0: r"si les minutes sont entre (\d+) et (\d+), deux passerelles sont posées en ce moment",
    30: r"décalée de trente minutes, comme en Inde ou aux Marquises, c’est entre (\d+) et (\d+)",
    45: r"Au Népal, entre (\d+) et (\d+)",
}

# Mot pour mot dans les données, ponctuation comprise.
CITATIONS = {
    "quest_scripts/ch1_still_night": (
        "Avant la musique, une question que je pose à tous.", "Qu’est-ce que tu faisais, avant de monter sur le dos d’un Titan ?",
        "« Je dessinais des chemins. »", "« Je réparais ce que les autres jettent. »", "« Je veillais pendant que les autres dormaient. »",
        "Alors regarde bien celui d’ici. Il change de place chaque matin.", "Une ville qui marche a toujours besoin de gens éveillés."),
    "crossings": ("Au milieu de la passerelle, un banc à deux places. Un monsieur d’Ostrelle y retrouve une dame d’Aumelin. Dix minutes, toutes les deux heures.",),
}
# Ce que la page dit avec ses mots, et ce que les données doivent encore dire pour que ce soit vrai.
APPUIS = (
    ("marche depuis huit cents ans", "quest_scripts/ch1_still_night", "Il n’a pas manqué un seul pas en huit cents ans."),
    ("une voile de trois cents lanternes", "quest_scripts/ch1_still_night", "Trois cents lanternes"),
    ("Les bois du Cerf-Carillon tintent près d’un passage secret", "mounts", "Ses bois tintent près d’un passage secret."),
    ("Le Grand Lièvre des Plis saute deux fois plus haut", "mounts", "Saute deux fois plus haut que les autres."),
    ("Le Griffon des courants plane depuis les hauteurs", "mounts", "Plane depuis un point haut"),
    ("Certaines n’existent pas à l’état sauvage", "mounts", "Les souches cinq et six n’existent pas dans la nature."),
    ("Aucune ne meurt, jamais", "breeding", "Aucun animal ne meurt"),
)


def _lectures(page: Page, donnees: Donnees) -> Iterator[tuple[Nombre, re.Match | None, int]]:
    """Chaque nombre attendu, l'endroit de la page qui le dit s'il n'y en a qu'un, et ce que comptent les données."""
    for n in NOMBRES:
        trouves = list(re.finditer(n.motif, page.texte))
        yield n, trouves[0] if len(trouves) == 1 else None, n.compte(donnees)


def nombres(page: Page, donnees: Donnees) -> list[str]:
    """Ce que la page promet en trop, et ce qu'elle a cessé de dire."""
    out = []
    for n, ici, juste in _lectures(page, donnees):
        dit = lu(ici[1]) if ici else None
        if dit is None:
            out.append(f"la page doit dire une fois, et une seule : {n.motif}")
        elif dit > juste or (n.exact and dit != juste):
            out.append(f"la page dit « {ici[1]} », design/data en compte {juste} : {ici[0]}")
    return out


def retards(page: Page, donnees: Donnees) -> list[tuple[int, str]]:
    """Ce que le jeu a de plus que la page, et la ligne à reprendre. Rien n'y est faux, donc rien n'est bloqué."""
    out = []
    for n, ici, juste in _lectures(page, donnees):
        dit = lu(ici[1]) if ici else None
        if dit is not None and dit < juste and not n.exact:
            out.append((page.ligne(ici.start()), f"la page dit « {ici[1]} », le jeu en compte {juste} : {ici[0]}"))
    lignes = {m[2]: page.ligne(m.start()) for m in CLASSE.finditer(page.texte)}
    return out + [(max(lignes.values(), default=1), f"le tableau des classes ne montre pas encore : {classe['name']}")
                  for classe in donnees.fiches("classes") if classe["name"] not in lignes]


def corrige(page: Page, donnees: Donnees) -> str:
    """Le texte de la page, avec les nombres que donnent les données."""
    texte = page.texte
    for n in NOMBRES:
        for m in re.finditer(n.motif, texte):
            texte = texte[:m.start(1)] + n.ecrit(n.compte(donnees), m[1]) + texte[m.end(1):]
            break
    return texte


def citations(page: Page, donnees: Donnees) -> list[str]:
    mots, out = page.mots(), []
    for table, phrases in CITATIONS.items():
        for phrase in phrases:
            out += [f"« {phrase} » n'est plus {ou}" for ou, texte in (("sur la page", mots), (f"dans {table}", donnees.textes(table))) if phrase not in texte]
    for dit, table, appui in APPUIS:
        out += [f"« {phrase} » n'est plus {ou}" for phrase, ou, texte in ((dit, "sur la page", mots), (appui, f"dans {table}", donnees.textes(table))) if phrase not in texte]
    return out


def tableaux(page: Page, donnees: Donnees, ronde: Ronde) -> list[str]:
    """Les classes et les villes que la page montre existent, avec la phrase que leur donnent les données."""
    out, mots = [], page.mots()
    dites = {c["name"]: simple(c["description"]) for c in donnees.fiches("classes")}
    lignes = CLASSE.findall(page.texte)
    if not lignes or len(lignes) != len(re.findall(r"<td[^>]*><img ", page.texte)):
        out.append("le tableau des classes ne se lit plus : une icône, un nom, une phrase par ligne")
    for arme, nom, phrase in lignes:
        if simple(f"{arme}. {phrase}") != dites.get(nom):
            out.append(f"{nom} : la page dit « {arme}. {phrase} », design/data dit « {dites.get(nom)} »")
    for marcheur in ronde.walkers:
        titan = next(t for t in donnees.fiches("titans") if t["id"].endswith(marcheur.city.removeprefix("city_")))
        if simple(f"{titan['name']} {titan['market']}") not in mots:
            out.append(f"le tableau des villes doit dire : {titan['name']}, {titan['market']}")
    return out


def plages(page: Page) -> dict[int, tuple[int, int]]:
    """Pour chaque décalage de l'heure locale, les minutes entre lesquelles la page promet deux passerelles."""
    mots = page.mots()
    return {decalage: (int(m[1]), int(m[2])) for decalage, motif in PLAGES.items() if (m := re.search(motif, mots))}


def rendez_vous(page: Page, ronde: Ronde) -> list[str]:
    """L'horloge : quatre heures, deux passerelles par heure, dix minutes et demie, et la phrase sur les minutes.

    La minute qu'on lit à Bombay ou à Katmandou n'est pas celle de Paris : la page donne donc trois plages.
    """
    mots, out = page.mots(), []
    tour = 4 * 3600
    rencontres = ronde.meetings(0, tour)
    if ronde.lap != tour or "Elles font le tour d’Oréa en quatre heures" not in mots:
        out.append(f"la page dit quatre heures, la Ronde fait {ronde.lap / 3600:g} h")
    if any(abs(m.end - m.start - 630) > .5 for m in rencontres) or "tu as dix minutes et demie" not in mots:
        out.append("la page dit dix minutes et demie, une passerelle ne reste plus ce temps-là")
    dites = plages(page)
    if set(dites) != set(PLAGES):
        return out + ["la page ne dit plus à quelles minutes regarder, ici, en Inde et au Népal"]
    for decalage, plage in dites.items():
        voulue = tuple(minute + decalage for minute in dites[0])
        if plage != voulue:
            out.append(f"là où l'heure est décalée de {decalage} minutes, la page dit {plage} et non {voulue}")
    debut, fin = dites[0][0] * 60, dites[0][1] * 60 + 59
    for heure in range(4):
        for instant in range(heure * 3600 + debut, heure * 3600 + fin + 1, 7):
            if sum(m.start <= instant <= m.end for m in rencontres) != 2:
                return out + [f"à {instant // 3600} h {instant // 60 % 60}, il n'y a pas deux passerelles comme la page le dit"]
    cadran = (page.racine / "docs/readme/ronde.svg").read_text(encoding="utf-8")
    durees = {float(d) for d in re.findall(r'dur="([\d.]+)s"', cadran)}
    if durees != {tour / 360} or "Une seconde ici, six minutes dans le jeu." not in mots:
        out.append(f"une seconde du cadran ne vaut plus six minutes : {durees}")
    return out


def secrets(page: Page, donnees: Donnees, ronde: Ronde) -> list[str]:
    """Aucun personnage nommé, et seulement les villes que l'on voit marcher.

    Dans une phrase, un nom se reconnaît à sa majuscule : un personnage nommé « Ocre » ne doit pas bloquer la page
    parce qu'elle parle d'un manteau ocre. Dans une adresse ou un nom de fichier, la casse et les accents ne comptent pas.
    """
    visibles = {donnees["titans"]["rules"]["still"].removeprefix("titan_")} | {w.city.removeprefix("city_") for w in ronde.walkers}
    noms = {f["name"] for f in donnees.fiches("npcs")} | {f["name"] for f in donnees.fiches("names")}
    noms |= {t["name"] for t in donnees.fiches("titans") if t["id"].removeprefix("titan_") not in visibles}
    noms |= {v["quai_key"] for v in donnees["classes"]["voies"]}
    adresses = adresse(" ".join([f for i in page.images for f in i.fichiers()] + [lien for lien, _ in page.liens]))
    return [f"la page dévoile « {nom} »" for nom in sorted(noms)
            if re.search(rf"\b{re.escape(nom)}\b", page.texte) or re.search(rf"\b{re.escape(adresse(nom))}\b", adresses)]


def controles(page: Page, donnees: Donnees | None = None) -> list[str]:
    donnees, ronde = donnees or Donnees(page.racine), Ronde.load()
    return (nombres(page, donnees) + citations(page, donnees) + tableaux(page, donnees, ronde)
            + rendez_vous(page, ronde) + secrets(page, donnees, ronde))
