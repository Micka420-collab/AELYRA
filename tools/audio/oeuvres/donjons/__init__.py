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
    partitions: tuple[Callable, ...] = ()    # celles de leve, mue et fin, dans cet ordre


@dataclass(frozen=True)
class Donjon:
    nom: str
    titre: str
    donjon: str                          # identifiant dans design/data/dungeons.json
    entree: Callable                     # -> Scene
    coup: float                          # la seconde où le nom du donjon s'écrit à l'écran
    gardiens: tuple[Gardien, ...] = ()
    partitions: tuple[Callable, ...] = ()    # celle de l'entrée

    def scenes(self):
        """Chaque scène du donjon : (identifiant, mise en scène, ses partitions, à quoi elle sert)."""
        yield self.partitions[0]().nom, self.entree, self.partitions, f"L'annonce d'entrée ; le nom s'écrit à {self.coup:g} s."
        for g in self.gardiens:
            for quoi, usage, partition in zip(('leve', 'mue', 'fin'), ('se lève ; sa musique entre à la dernière seconde', 'change de phase', 'tombe'), g.partitions):
                if getattr(g, quoi):
                    yield partition().nom, getattr(g, quoi), (partition,), f'{g.titre} {usage}.'


def tous() -> dict[str, Donjon]:
    """Chaque module du dossier déclare un DONJON."""
    return {d.nom: d for d in (import_module(f'{__name__}.{m.name}').DONJON for m in pkgutil.iter_modules(__path__) if not m.name.startswith('_'))}
