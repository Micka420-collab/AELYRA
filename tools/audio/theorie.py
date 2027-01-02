"""La règle du monde sonore d'AELYRA : huit villes, huit notes, et une note que personne ne joue.

Le serment fait huit temps : une note, un blanc, six notes. Le blanc est la place de Halmyre, engloutie.
Sa note est la tierce de la tonique. Toute la musique du jeu est écrite sans elle : on ne peut donc jamais
dire si le monde est en majeur ou en mineur. Elle revient en semaine 43, et on l'apprend enfin.
"""
from __future__ import annotations

from dataclasses import dataclass
import itertools
import re

DEMI = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
NOMS = ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')
SOLFEGE = {'C': 'do', 'D': 'ré', 'E': 'mi', 'F': 'fa', 'G': 'sol', 'A': 'la', 'B': 'si'}


def hauteur(nom: str) -> int:
    """« D4 » vers 62. Le do central s'écrit C4."""
    m = re.fullmatch(r'([A-G])(#|b)?(-?\d)', nom)
    if not m:
        raise ValueError(f'note illisible : {nom!r}')
    return DEMI[m[1]] + {'#': 1, 'b': -1, None: 0}[m[2]] + 12 * (int(m[3]) + 1)


def nom(h: int) -> str:
    return f'{NOMS[h % 12]}{h // 12 - 1}'


@dataclass(frozen=True)
class Ville:
    """Une ville, sa note dans le serment, son mot, et l'accord bâti sur sa note."""
    id: str
    nom: str
    note: str
    mot: str
    accord: tuple[int, ...]   # classes de hauteur, tonique du monde en ré


# L'ordre est celui de la comptine (docs/narration, chapitres 3 et 8).
SERMENT = (
    Ville('orea', 'Oréa', 'D4', 'attends', (2, 9)),
    Ville('halmyre', 'Halmyre', 'F#4', 'sœur', (2, 6, 9)),
    Ville('ostrelle', 'Ostrelle', 'G4', 'nous descendrons', (7, 11, 2)),
    Ville('tessane', 'Tessane', 'E4', 'chacune', (4, 7, 11)),
    Ville('cindre', 'Cindre', 'A4', 'à son tour', (9, 0, 4)),
    Ville('vesperine', 'Vesperine', 'C5', 'tenir', (0, 4, 7)),
    Ville('ileane', 'Iléane', 'B4', 'la porte', (11, 2, 7)),
    Ville('aumelin', 'Aumelin', 'D5', 'avec toi', (2, 9)),
)
VILLES = {v.id: v for v in SERMENT}
TONIQUE = 2                              # ré
MONDE = frozenset({0, 2, 4, 7, 9, 11})   # do ré mi sol la si : la gamme trouée
HALMYRE = 6                              # fa dièse, la tierce qui manque
TIERCES = frozenset({5, 6})              # fa et fa dièse : aucune des deux n'est permise avant la révélation


def melodie(entiere: bool = False) -> list[str | None]:
    """Les huit temps du serment ; le deuxième est vide tant que Halmyre n'est pas revenue."""
    return [v.note if entiere or v.id != 'halmyre' else None for v in SERMENT]


def interdites(hauteurs, transposition: int = 0) -> list[int]:
    """Hauteurs qui trahiraient la note manquante, ou qui sortent de la gamme du monde."""
    return [h for h in hauteurs if (round(h) - transposition) % 12 not in MONDE]


# Accords utilisables sans la tierce de ré. Le chiffre après la barre est la basse.
ACCORDS = {
    'D5': (2, 9), 'Dsus2': (2, 4, 9), 'Dsus4': (2, 7, 9), 'D7sus': (2, 7, 9, 0), 'D9': (2, 4, 9, 0),
    'C': (0, 4, 7), 'C9': (0, 4, 7, 2), 'C6': (0, 4, 7, 9), 'Cmaj7': (0, 4, 7, 11),
    'G': (7, 11, 2), 'G6': (7, 11, 2, 4), 'G9': (7, 11, 2, 9), 'Gsus4': (7, 0, 2),
    'Em': (4, 7, 11), 'Em7': (4, 7, 11, 2), 'Esus4': (4, 9, 11), 'E5': (4, 11),
    'Am': (9, 0, 4), 'Am7': (9, 0, 4, 7), 'Am9': (9, 0, 4, 11), 'Asus4': (9, 2, 4), 'Asus2': (9, 11, 4), 'A5': (9, 4),
    # Réservés au monde d'après.
    'D': (2, 6, 9), 'D/F#': (2, 6, 9), 'Bm': (11, 2, 6), 'Gmaj7': (7, 11, 2, 6), 'Dadd9': (2, 4, 6, 9),
}


def accord(symbole: str) -> tuple[tuple[int, ...], int]:
    """« G/B » vers (classes de hauteur, classe de la basse)."""
    corps, _, basse = symbole.partition('/')
    classes = ACCORDS[symbole] if symbole in ACCORDS else ACCORDS[corps]
    fondamentale = DEMI[corps[0]] + (1 if corps[1:2] == '#' else 0)
    return classes, (DEMI[basse[0]] + (1 if basse[1:2] == '#' else 0)) if basse else fondamentale


def basse(symbole: str, autour: int) -> int:
    """La basse de l'accord, au plus près d'une hauteur."""
    b = accord(symbole)[1]
    return min((b + 12 * k for k in range(1, 9)), key=lambda h: (abs(h - autour), h))


def disposer(symbole: str, voix: int, centre: float, avant: list[int] | None = None, bas: int = 0, haut: int = 127) -> list[int]:
    """Répartit un accord entre plusieurs voix, au plus près de la position précédente.

    On évite les frottements de demi-ton entre voix voisines, les unissons et les trous de plus d'une octave.
    """
    classes = accord(symbole)[0]
    choix = [h for h in range(int(centre) - 19, int(centre) + 20) if h % 12 in classes and bas <= h <= haut]
    meilleur, cout_min = None, 1e9
    for comb in itertools.combinations(choix, voix):
        ecarts = [b - a for a, b in zip(comb, comb[1:])]
        cout = 1.5 * abs(sum(comb) / voix - centre) + sum(3.0 for e in ecarts if e > 12) + sum(6.0 for e in ecarts if e == 1) \
            + sum(0.8 for e in ecarts if e == 2) + 4.0 * (min(len(classes), voix) - len({h % 12 for h in comb})) \
            + 0.6 * max(0, comb[-1] - comb[0] - 5 * (voix - 1)) + sum(1.2 for e in ecarts if 9 < e <= 12)
        if avant:
            cout += 0.9 * sum(abs(a - b) for a, b in zip(comb, avant)) if len(avant) == voix else 0
        if cout < cout_min:
            meilleur, cout_min = list(comb), cout
    if meilleur is None:
        raise ValueError(f'{symbole} : impossible à disposer en {voix} voix autour de {centre}')
    return meilleur
