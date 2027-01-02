"""Les donjons : une annonce qui fait peur, des gardiens qui ont leur musique, une fin qui leur répond.

Chaque donjon a son module et déclare un `DONJON`. Tout part de vraies prises et de vraies voix, comme les zones.
"""
from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
import pkgutil
from typing import Callable


@dataclass(frozen=True)
class Gardien:
    nom: str                             # nom de la musique
    titre: str
    creature: str                        # identifiant dans design/data/creature_combat.json
    boucle: Callable                     # -> Cadre : phase1, phase2, phase3, chant (l'équipe)
    leve: Callable | None = None         # -> Scene : il se lève ; la boucle entre à la dernière seconde écrite
    mue: Callable | None = None          # -> Scene : il change de phase ; le coup tombe sur une barre de mesure, sans hauteur de note
    elan: float = 0.0                    # secondes entre le début de `mue` et son coup
    fin: Callable | None = None          # -> Scene : il tombe, ou il est relevé


@dataclass(frozen=True)
class Donjon:
    nom: str
    titre: str
    donjon: str                          # identifiant dans design/data/dungeons.json
    entree: Callable                     # -> Scene
    coup: float                          # la seconde où le nom du donjon s'écrit à l'écran
    gardiens: tuple[Gardien, ...] = ()
    credits: tuple = ()


def tous() -> dict[str, Donjon]:
    """Chaque module du dossier déclare un DONJON."""
    return {d.nom: d for d in (import_module(f'{__name__}.{m.name}').DONJON for m in pkgutil.iter_modules(__path__) if not m.name.startswith('_'))}
