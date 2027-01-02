"""Corps des habitants : une silhouette décrite en quelques chiffres devient un maillage.

Les formes viennent des cibles CC0 de MakeHuman (voir `tools/personnages/base_humaine.py`). Une
silhouette mélange les cibles « macro » : origine, sexe, âge, muscle, poids, taille, proportions.
Les détails du visage s'ajoutent ensuite, cible par cible.

Repère : centimètres, Z vers le haut, le personnage regarde vers -Y, sa gauche est du côté +X.
Le sol est à z = 0, sous la plante des pieds.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product

import numpy as np

from tools.personnages.base_humaine import NB_CORPS, BaseHumaine


class Base(BaseHumaine):
    """Le corps CC0, avec ses cibles gardées en mémoire : on fabrique des dizaines d'habitants à la suite."""

    def __init__(self, dossier):
        super().__init__(dossier)
        self._cibles: dict[str, tuple[np.ndarray, np.ndarray]] = {}

    def cible(self, nom):
        if nom not in self._cibles:
            i, dep = super().cible(nom)
            self._cibles[nom] = i, dep.reshape(-1, 3)      # quelques cibles livrées sont vides
        return self._cibles[nom]


ORIGINES = ("african", "asian", "caucasian")


@dataclass(frozen=True)
class Silhouette:
    """Tous les réglages vont de 0 à 1. `age` : 0,19 = dix ans, 0,5 = vingt-cinq ans, 1 = quatre-vingt-dix."""

    sexe: float                                   # 0 femme, 1 homme
    age: float = 0.5
    muscle: float = 0.5
    poids: float = 0.5
    taille: float = 0.5
    proportions: float = 0.5
    poitrine: float = 0.5
    fermete: float = 0.5
    origines: tuple[float, float, float] = (1 / 3, 1 / 3, 1 / 3)   # africaine, asiatique, caucasienne
    details: dict[str, float] = field(default_factory=dict)


def _deux(valeur: float, bas: str, milieu: str, haut: str) -> dict[str, float]:
    """Valeur entre 0 et 1 répartie entre trois repères, celui du milieu étant à 0,5."""
    v = min(max(float(valeur), 0.0), 1.0)
    return {bas: 1 - 2 * v, milieu: 2 * v} if v < 0.5 else {milieu: 2 - 2 * v, haut: 2 * v - 1}


def _ages(valeur: float) -> dict[str, float]:
    v, enfant = min(max(float(valeur), 0.0), 1.0), 0.1875
    if v < enfant:
        return {"baby": 1 - v / enfant, "child": v / enfant}
    if v < 0.5:
        t = (v - enfant) / (0.5 - enfant)
        return {"child": 1 - t, "young": t}
    return {"young": 2 - 2 * v, "old": 2 * v - 1}


def cibles(s: Silhouette) -> dict[str, float]:
    """Poids de chaque cible MakeHuman pour cette silhouette. Les détails écrits à la main passent après."""
    sexes = {"female": 1 - s.sexe, "male": s.sexe}
    ages = _ages(s.age)
    muscles = _deux(s.muscle, "minmuscle", "averagemuscle", "maxmuscle")
    poids = _deux(s.poids, "minweight", "averageweight", "maxweight")
    somme = sum(s.origines)
    origines = {n: o / somme for n, o in zip(ORIGINES, s.origines)}
    r: dict[str, float] = {}

    def pose(nom, force):
        if force > 1e-4:
            r[nom] = r.get(nom, 0.0) + force

    for (o, a), (g, b), (e, c) in product(origines.items(), sexes.items(), ages.items()):
        pose(f"macrodetails/{o}-{g}-{e}", a * b * c)
    tailles = _deux(s.taille, "minheight", "", "maxheight")
    mesures = _deux(s.proportions, "uncommonproportions", "", "idealproportions")
    bonnets = _deux(s.poitrine, "mincup", "averagecup", "maxcup")
    tenues = _deux(s.fermete, "minfirmness", "averagefirmness", "maxfirmness")
    for (g, a), (e, b), (m, c), (p, d) in product(sexes.items(), ages.items(), muscles.items(), poids.items()):
        f = a * b * c * d
        pose(f"macrodetails/universal-{g}-{e}-{m}-{p}", f)
        for h, x in tailles.items():
            if h:
                pose(f"macrodetails/height/{g}-{e}-{m}-{p}-{h}", f * x)
        for q, x in mesures.items():
            if q:
                pose(f"macrodetails/proportions/{g}-{e}-{m}-{p}-{q}", f * x)
        if g == "female" and e != "baby":
            for (k, x), (t, y) in product(bonnets.items(), tenues.items()):
                if k != "averagecup" or t != "averagefirmness":
                    pose(f"breast/{g}-{e}-{m}-{p}-{k}-{t}", f * x * y)
    for nom, force in s.details.items():
        for n, x in details(nom, force):
            pose(n, x)
    return r


def details(nom: str, force: float):
    """`nose/hump=+0.4` → la cible qui augmente ; une valeur négative prend la cible opposée.

    Un nom précédé de `lr:` s'applique aux deux côtés du visage.
    """
    paires = (("incr", "decr"), ("up", "down"), ("out", "in"), ("forward", "backward"), ("convex", "concave"), ("uncompress", "compress"))
    if nom.startswith("lr:"):
        dossier, reste = nom[3:].split("/", 1)
        for cote in "lr":
            yield from details(f"{dossier}/{cote}-{reste}", force)
        return
    for plus, moins in paires:
        if nom.endswith("-" + plus):
            yield (nom if force >= 0 else nom[: -len(plus)] + moins), abs(force)
            return
    if force < 0:
        raise ValueError(f"{nom} n'a pas de cible opposée")
    yield nom, force


class Corps:
    """Le corps d'un habitant : sommets, articulations et poids, posés sur le sol."""

    def __init__(self, base: Base, silhouette: Silhouette, expression: dict[str, float] | None = None):
        self.base, self.silhouette = base, silhouette
        reglages = {n: x for n, x in cibles(silhouette).items() if self.existe(n)}
        self.reglages = reglages
        v = base.morphologie(reglages)
        self.sol = float(v[:NB_CORPS, 2].min())
        v[:, 2] -= self.sol
        self.v = v
        self.os = base.articulations(v)
        self.hauteur = float(v[:NB_CORPS, 2].max())
        if expression:
            self.v = v + self.deplacements(expression)

    def existe(self, nom: str) -> bool:
        if (self.base.dossier / "targets" / (nom + ".target.gz")).exists():
            return True
        if nom.startswith("breast/"):       # toutes les combinaisons ne sont pas livrées
            return False
        raise KeyError(f"cible inconnue : {nom}")

    def deplacements(self, unites: dict[str, float]) -> np.ndarray:
        """Décalage (cm) dû à une expression : unités du visage pondérées selon les origines."""
        d = np.zeros_like(self.v)
        somme = sum(self.silhouette.origines)
        for nom, force in unites.items():
            for o, part in zip(ORIGINES, self.silhouette.origines):
                if part <= 0:
                    continue
                i, dep = self.base.cible(f"expression/units/{o}/{nom}")
                dep = np.column_stack([dep[:, 0], -dep[:, 2], dep[:, 1]]) * 10.0
                np.add.at(d, i, dep * (force * part / somme))
        return d
