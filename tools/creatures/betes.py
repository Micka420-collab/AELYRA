"""Registre des bêtes : ce que la chaîne de production doit savoir de chacune, âge par âge.

Une bête se décrit une seule fois ici ; `produire.py`, les contrôles et l'import dans Unreal n'en connaissent aucune par
son nom. Chaque champ est une fonction de l'âge : rien n'est calculé tant qu'on ne le demande pas.

Tous les âges d'une espèce partagent un seul squelette, mêmes os et même hiérarchie, posés ailleurs : ils sortent à leur
vraie taille et le jeu ne les agrandit pas une seconde fois. Un boss ou une créature de salle n'a pas d'âge : un seul
modèle, rangé sous l'âge vide « ».
"""
from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass, field

from . import regles as R

# tailles convenues avec les règles de combat ; la portée et le rayon des attaques suivent la même taille
TAILLES = {"young": 0.6, "adult": 1.0, "elder": 1.4, "doyen": 1.8}


@dataclass(frozen=True)
class Age:
    id: str                                              # identifiant des règles, vide pour une bête sans âge
    nom: str
    taille: float
    triangles: int                                       # budget du modèle le plus fin


@dataclass(frozen=True)
class Surcouche:
    """Une apparence rare posée par-dessus la peau, là où le masque le permet : petites images qui se répètent."""
    nom: str
    trame: str                                           # petite image de `trames.py`, qui porte aussi son échelle
    seuil: float                                         # 0 : partout ; 1 : nulle part
    force: float = 1.0
    irise: float = 0.0                                   # change de couleur quand on tourne autour


@dataclass(frozen=True)
class Bete:
    id: str                                              # identifiant dans design/data/creatures.json
    fichier: str                                         # nom porté par tous les fichiers
    prefixe: str                                         # nom de son montage : début du nom de ses matières
    ages: dict[str, Age]
    ossature: Callable                                   # (âge) -> squelette
    recettes: Callable                                   # (âge) -> nom de pièce : Recette
    monte: Callable                                      # (âge, processus, dossier) -> Montage
    peintres: Callable                                   # (âge) -> nom de matière : fonction qui la peint
    gestes: Callable                                     # (âge) -> nom : Geste
    prises: Callable                                     # (âge) -> nom : Prise
    bouts: Callable = lambda age: {}                     # (âge) -> os porteur : point qui touche le sol
    libres: tuple = ("racine", "corps")                  # os qui quittent leur place sur leur parent
    course: str = "course"                               # geste qui suit la vitesse des règles
    parts: tuple = (0.45, 0.17, 0.05)                    # triangles des niveaux 1 à 3, en part du premier
    sans: tuple = ((), (), ())                           # pièces qu'on ne voit plus à chaque niveau, débuts de noms
    soin: dict = field(default_factory=dict)             # début de nom de pièce : part de l'erreur permise, pour ce que l'oeil cherche d'abord
    livrees: Callable = lambda age: {}                   # (âge) -> identifiant : teinte.Livree ; « base » est celle de la peinture
    teintes: Callable = lambda age: {}                   # (âge) -> zone : [(module, nom)], les couleurs que les livrées remplacent
    surcouches: dict = field(default_factory=dict)       # variante dans creature_combat.json : Surcouche
    lueur: float = 5.0                                   # éclat d'une texture dont l'alpha vaut 1
    grain: float = 0.6                                   # force du relief fin répété sur toute la peau
    ombre_cm: float = 16.0                               # distance au-delà de laquelle une pièce n'en assombrit plus une autre

    def __post_init__(self):
        if not self.ages or any(k != a.id for k, a in self.ages.items()):
            raise ValueError(f"{self.id} : ses âges sont mal rangés")
        if not self.fichier.isalnum() or not self.fichier.isascii():
            raise ValueError(f"{self.fichier!r} ne peut pas servir de nom de fichier")

    def _suffixe(self, age: str) -> str:
        if age not in self.ages:
            raise KeyError(f"{self.id} n'a pas d'âge {age!r}, il a : {', '.join(self.ages) or 'aucun'}")
        return f"{self.fichier}_{age.capitalize()}" if age else self.fichier

    def maillage(self, age: str) -> str:
        return f"SK_{self._suffixe(age)}"

    def texture(self, age: str, genre: str) -> str:
        return f"T_{self._suffixe(age)}_{genre}"

    def animation(self, age: str, geste: str) -> str:
        return f"A_{self._suffixe(age)}_{geste}"

    @property
    def matiere(self) -> str:
        """Nom de l'emplacement de matière dans les fichiers, le même à tous les âges."""
        return f"M_{self.fichier}"

    def regle(self, age: str = "adult") -> R.Creature:
        """La fiche des règles à la taille de cet âge."""
        return R.lit(self.id).a_taille(self.ages[age].taille)


# ---- passerelles : un module qui ne connaît pas encore les âges ne sait faire que l'adulte ---------------------------------
def _selon_age(f: Callable, age: str, *a, **k):
    if "age" in inspect.signature(f).parameters:
        return f(*a, age=age, **k)
    if age not in ("", "adult"):
        raise ValueError(f"{f.__module__}.{f.__name__} ne connaît que l'adulte, pas {age!r}")
    return f(*a, **k)


# ---- le Crabe de quille ----------------------------------------------------------------------------------------------------
# une barque renversée devenue crabe : chaque âge est un bateau plus grand, avec son histoire
CRABE_AGES = {a.id: a for a in (
    Age("young", "Canot", TAILLES["young"], 18000), Age("adult", "Barque", TAILLES["adult"], 18000),
    Age("elder", "Chaloupe", TAILLES["elder"], 24000), Age("doyen", "Épave", TAILLES["doyen"], 30000))}


def _crabe_ages() -> dict[str, Age]:
    """Les âges que l'atelier sait déjà modeler, dans l'ordre."""
    from . import crabe
    return {k: CRABE_AGES[k] for k in getattr(crabe, "AGES", ("adult",))}


def _crabe_monte(age, processus=4, dossier=None):
    from . import crabe
    return _selon_age(crabe.monte, age, processus=processus, dossier=dossier)


def _crabe_ossature(age):
    from . import crabe
    return _selon_age(crabe.ossature, age)


def _crabe_recettes(age):
    from . import crabe
    return _selon_age(crabe.recettes, age)


def _crabe_peintres(age):
    from . import crabe_peau as K
    return dict(K.matieres(age)) if hasattr(K, "matieres") else dict(K.MATIERES)


def _crabe_gestes(age):
    from . import crabe_gestes as G
    if hasattr(G, "gestes"):
        return dict(G.gestes(age))
    b = _selon_age(G.Crabe, age)
    return {g.nom: g for g in (f(b) for f in G.GESTES)}


def _crabe_bouts(age):
    from . import crabe_gestes as G
    if hasattr(G, "bouts"):
        return dict(G.bouts(age))
    return {n: p * CRABE_AGES[age].taille for n, p in G.BOUTS.items()}


def _crabe_prises(age):
    from .crabe_prises import prises
    return prises(age, CRABE_AGES[age].taille)


def _crabe_livrees(age):
    from . import crabe_peau as K
    return dict(K.livrees(age)) if hasattr(K, "livrees") else {}


def _crabe():
    from . import crabe_gestes as G
    return Bete(
        "keel_crab", "CrabeDeQuille", "crabe", _crabe_ages(), _crabe_ossature, _crabe_recettes, _crabe_monte, _crabe_peintres, _crabe_gestes, _crabe_prises,
        bouts=_crabe_bouts, libres=G.LIBRES, livrees=_crabe_livrees,
        # les balanes restent jusqu'au deuxième niveau : ces points blancs se voient de loin ; au troisième, ils font moins d'un pixel
        sans=((), (), ("balane", "bernique", "goemon", "mandibule", "feuillard")), soin={"tete": 0.7, "oeil": 0.5},
        surcouches={"pearl": Surcouche("nacré", "Nacre", 0.45, irise=0.35), "moss": Surcouche("moussu", "Mousse", 0.40)})


_FABRIQUES: dict[str, Callable[[], Bete]] = {"keel_crab": _crabe}
_FAITES: dict[str, Bete] = {}


def noms() -> list[str]:
    return list(_FABRIQUES)


def bete(identifiant: str) -> Bete:
    if identifiant not in _FABRIQUES:
        raise KeyError(f"bête inconnue : {identifiant} ; connues : {', '.join(noms())}")
    if identifiant not in _FAITES:
        _FAITES[identifiant] = _FABRIQUES[identifiant]()
    return _FAITES[identifiant]


def inscrit(b: Bete) -> Bete:
    """Ajoute une bête au registre. Une espèce ne s'inscrit qu'une fois."""
    if b.id in _FABRIQUES:
        raise ValueError(f"{b.id} est déjà dans le registre")
    _FABRIQUES[b.id] = lambda: b
    return b


def retire(identifiant: str):
    _FABRIQUES.pop(identifiant, None)
    _FAITES.pop(identifiant, None)
