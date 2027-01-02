"""Les zones vivantes. Chacune a un calme en boucle, une bête, et un grand moment que le monde déclenche.

Le calme ne s'impose pas : il joue, puis laisse la place à la nature. Le grand moment (`passage`) est rare : un Titan passe, une
porte s'ouvre, une bête se montre. Il ne se répète jamais dans l'heure.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class Zone:
    nom: str
    titre: str
    zones: tuple[str, ...]                      # identifiants de design/data/zones.json
    calme: Callable                             # rend un Cadre en boucle, couches fond, vie, chant, ombre, tierce
    passage: Callable                           # rend une Scene : le grand moment, en bus
    pied: Callable[[], float]                   # seconde du passage que le jeu cale sur l'événement (le pied qui tombe)
    couches: dict[str, tuple[str, ...]]         # les couches du passage : nom, bus réunis. « geant » se place dans le monde, les autres non
    fin: dict = field(default_factory=dict)     # réglages de Scene.finir propres à la pièce
    credits: tuple = ()                         # (ce que c'est, auteur, licence, adresse) des enregistrements du passage
    bete: str = ''
    moment: str = ''


def toutes() -> dict[str, Zone]:
    """Toutes les zones écrites, par nom : chaque module de ce dossier en déclare une, ZONE."""
    noms = sorted(p.stem for p in Path(__file__).parent.glob('*.py') if not p.stem.startswith('_'))   # « _nom » : une zone en cours d'écriture
    return {z.nom: z for z in (import_module(f'{__name__}.{n}').ZONE for n in noms)}
