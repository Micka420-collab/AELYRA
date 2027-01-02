"""La matière : de vraies prises de son taillées pour devenir une chaîne de Titan, un cœur, un pas, une enclume.

Rien n'est calculé ici. On ralentit, on coupe, on ajoute les harmoniques qui font exister un grave sur un petit haut-parleur.
Chaque fonction rend un son nu ; la scène lui donne sa place, sa salle et son niveau.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter
from scipy.signal import istft, stft

from ..moteur.base import SR, db, filtre, filtrer, fondu
from ..scene import charger, dossier_prises


def son(nom: str) -> Path:
    """Une prise d'origine, dans le dossier des sons (variable AELYRA_SONS), à défaut dans celui des prises nettoyées."""
    base = Path(os.environ.get('AELYRA_SONS', dossier_prises()))
    chemin = base / nom if (base / nom).exists() else dossier_prises() / Path(nom).name
    if not chemin.exists():
        raise FileNotFoundError(f'{nom} : enregistrement absent (variable AELYRA_SONS)')
    return chemin


def nettoyer(x: np.ndarray, bruit: np.ndarray, force: float = 2.0, plancher: float = -26.0) -> np.ndarray:
    """Retire le bruit de fond d'une prise, d'après un passage où l'on n'entend que lui."""
    n, pas = 2048, 512
    sortie = []
    for c in range(x.shape[1]):
        _, _, b = stft(bruit[:, c], SR, nperseg=n, noverlap=n - pas)
        _, _, z = stft(x[:, c], SR, nperseg=n, noverlap=n - pas)
        fond = np.sqrt((np.abs(b) ** 2).mean(1))[:, None]
        g = uniform_filter(np.clip(1 - (force * fond / (np.abs(z) + 1e-12)) ** 2, 0, 1), (3, 5))
        _, y = istft(z * np.maximum(g, db(plancher)), SR, nperseg=n, noverlap=n - pas)
        sortie.append(np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)])
    return np.stack(sortie, 1)


def charnu(x: np.ndarray, dose: float = 0.6, bas: float = 110.0) -> np.ndarray:
    """Donne à un choc grave les harmoniques qui le font exister sur un petit haut-parleur, sans l'aigrir."""
    g = filtrer(x, filtre('bas', bas, 0.7))
    s = np.tanh(3.0 * g / (np.abs(g).max() + 1e-12)) * np.abs(g).max()
    return x + dose * filtrer(s, filtre('haut', bas * 1.1, 0.7), filtre('bas', 420, 0.7))


def normer(x: np.ndarray) -> np.ndarray:
    return x / (np.abs(x).max() + 1e-12)


def melanger(duree: float, *couches: tuple[float, float, np.ndarray]) -> np.ndarray:
    """Pose des sons nus sur une même ligne : (seconde, décibels sous la crête, son)."""
    y = np.zeros((int(duree * SR), 2))
    for t, niveau, x in couches:
        i = int(t * SR)
        k = min(len(x), len(y) - i)
        if k > 0:
            y[i:i + k] += normer(x[:k]) * float(db(niveau))
    return y


def le_pas(rng: np.random.Generator) -> np.ndarray:
    """La terre qui reçoit un pied de Titan : une vraie chute de roche, ralentie de moitié, sans son claquement."""
    x = charger(son(f'effets/pierre_chute_{int(rng.choice((1, 4, 6, 8))):02d}.wav'), vitesse=0.50 + 0.06 * rng.random())
    x = charnu(filtrer(x, filtre('bas', 1500, 0.7), filtre('bas', 2300, 0.7)), 1.0, 105)
    y = np.zeros((int(2.8 * SR), 2))
    k = min(len(x), len(y))
    y[:k] = x[:k]
    n = int(0.014 * SR)
    y[:n] *= (np.linspace(0, 1, n) ** 1.5)[:, None]          # le poids arrive, il ne claque pas
    return np.tanh(2.0 * y / np.abs(y).max())


def le_coeur(rng: np.random.Generator, vitesse: float = 0.62) -> np.ndarray:
    """Le cœur d'un Titan : un vrai battement au stéthoscope, ralenti, doublé plus haut pour qu'on l'entende partout."""
    x = charger(son(f'scenes/coeur_battement_{int(rng.integers(1, 4)):02d}.wav'), vitesse=vitesse)
    x = charnu(np.pad(x, ((0, int(0.3 * SR)), (0, 0))), 2.2, 95)
    return normer(filtrer(x, filtre('bas', 900, 0.7)))


def un_maillon(rng: np.random.Generator, taille: float = 1.0) -> np.ndarray:
    """Un maillon qui retombe sur un autre : une chaîne fine et une cornière d'acier, ralenties trois ou quatre fois. Plus `taille` est grand, plus il pèse."""
    v = (0.24 + 0.10 * rng.random()) / taille
    fin = filtrer(charger(son(f'effets/maille_{int(rng.integers(1, 7)):02d}.wav'), vitesse=v), filtre('haut', 90, 0.7), filtre('bas', 1900, 0.7))
    lourd = filtrer(charger(son(f'effets/armure_chute_{int(rng.choice((3, 4))):02d}.wav'), vitesse=0.42 * (0.9 + 0.2 * rng.random()) / taille), filtre('bas', 1500, 0.7))
    return normer(melanger(2.2, (0.0, -7.0, fin), (0.10 / taille + 0.03 * rng.random(), 0.0, lourd)))


def la_chaine(rng: np.random.Generator, duree: float, maillons: int, elan: float = 1.8, taille: float = 1.0) -> np.ndarray:
    """Une grande chaîne qui se met à filer : les maillons tombent de plus en plus vite, de plus en plus fort."""
    u = np.arange(maillons) / maillons
    t = duree * (1 - (1 - u) ** elan)
    return normer(melanger(duree + 2.2, *[(float(a), float(-13 + 13 * k) + rng.uniform(-1.5, 1.5), un_maillon(rng, taille)) for a, k in zip(t, u)]))


def l_enclume(note_hz: float = 220.0, quelle: int = 1) -> np.ndarray:
    """Une enclume de cent kilos, ralentie jusqu'à devenir une cloche de fer. La première chante la et do quand on la descend de la bonne façon."""
    propre = {1: 1639.9, 2: 1518.9, 3: 2185.5}[quelle]
    x = charger(son(f'effets/enclume_{quelle:02d}.wav'), vitesse=note_hz / propre)
    x = filtrer(x, filtre('bas', min(9 * note_hz, 5200), 0.7))
    n = int(0.004 * SR)
    x[:n] *= fondu(n)[:, None]
    return normer(x)


def le_bourdon(vitesse: float = 0.48, duree: float = 10.0) -> np.ndarray:
    """Le bourdon d'une vraie cathédrale, descendu d'une octave : la grave, do, mi. Une cloche grande comme une maison."""
    x = charger(son('scenes/bourdon_01.wav'), duree=duree, vitesse=vitesse)
    n = int(1.5 * SR)
    x[-n:] *= fondu(n)[::-1][:, None]
    return normer(x)


def la_roche(rng: np.random.Generator, vitesse: float = 0.6) -> np.ndarray:
    """Un bloc qui tombe : le claquement d'une pierre, le poids d'une autre."""
    sec = filtrer(charger(son(f'effets/roche_casse_{int(rng.integers(1, 4)):02d}.wav'), vitesse=vitesse), filtre('bas', 2600, 0.7))
    poids = charnu(charger(son('effets/grave_04.wav'), vitesse=vitesse * 1.1), 1.4, 100)
    return normer(melanger(3.0, (0.0, -3.0, sec), (0.0, 0.0, poids)))


# -- Le quai d'Oréa, la nuit de la voile ------------------------------------------------------------------------------------

def _creuser(x: np.ndarray, *hz: float) -> np.ndarray:
    """Retire quelques partiels d'une cloche, sans toucher au coup."""
    return filtrer(x, *[filtre('cloche', f, 14.0, -34.0) for f in hz], *[filtre('cloche', f, 30.0, -20.0) for f in hz])


def _mourir(x: np.ndarray, demi: float) -> np.ndarray:
    """Le son perd la moitié de sa force toutes les `demi` secondes, en plus de sa propre fin."""
    return x * (0.5 ** (np.arange(len(x)) / SR / demi))[:, None]


def la_cloche_de_re(duree: float = 4.0) -> np.ndarray:
    """Le bourdon de Saint-Étienne descendu sur ré. On lui retire sa tierce mineure et ce qui n'est pas ré ou la : aucune cloche du monde ne sonne sa tierce."""
    x = charger(son('scenes/bourdon_01.wav'), duree=duree, vitesse=0.6406)
    return normer(_creuser(x, 173.5, 231.8, 380.1, 391.3, 496.9, 773.0, 951.6))


def un_coup(rang: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """L'un des douze. On croit entendre une cloche ; dessous, un peu plus fort à chaque fois, quelqu'un frappe du bois. Rend (la cloche, ce qui est dessous).

    L'éclat ne dure qu'un dixième de seconde : le coup est net, puis il reste rond, comme à travers de l'eau et des planches.
    """
    x = filtrer(_mourir(la_cloche_de_re(), 0.55), filtre('haut', 60, 0.7))
    rond = filtrer(x, filtre('bas', 950, 0.7), filtre('bas', 950, 0.7))
    eclat = filtrer(x, filtre('haut', 950, 0.7), filtre('bas', 3600, 0.7)) * np.exp(-np.arange(len(x)) / SR / 0.075)[:, None]
    bois = filtrer(charger(son(f'port/S_Astra_Reception_Bois_0{int(rng.integers(1, 4))}.wav'), vitesse=0.60), filtre('haut', 70, 0.7), filtre('bas', 2400, 0.7))
    dessous = filtrer(charnu(charger(son('effets/grave_04.wav'), vitesse=0.9), 1.6, 110), filtre('bas', 700, 0.7))
    return (normer(melanger(4.0, (0.0, 0.0, rond + 1.3 * eclat), (0.0, -10.0, bois))),
            normer(melanger(1.6, (0.0, 0.0, dessous), (0.0, -4.0 + 0.25 * rang, filtrer(bois, filtre('bas', 900, 0.7))))))


def le_treizieme(rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Le même bourdon, un étage plus bas, sur fa dièse, la note de Halmyre. Ses propres partiels disent fa dièse et la : avec le ré de la flûte, le monde a enfin sa tierce,
    une seconde. Ce n'est plus une cloche : c'est un poing contre la coque. Rend (le coup, ce qui est dessous)."""
    grand = filtrer(_creuser(charger(son('scenes/bourdon_01.wav'), duree=11.0, vitesse=0.4036), 236.7, 241.6, 246.5, 273.1, 313.1, 487.0, 599.5), filtre('bas', 1700, 0.7))
    double = filtrer(_creuser(charger(son('scenes/bourdon_01.wav'), duree=8.0, vitesse=0.807), 478.9, 493.0, 549.0, 625.9, 973.8), filtre('bas', 1900, 0.7))
    bois = filtrer(charger(son('port/S_Astra_Reception_Bois_02.wav'), vitesse=0.42), filtre('bas', 1600, 0.7))
    arbre = filtrer(charger(son('effets/grave_03.wav'), depuis=0.461, vitesse=0.50), filtre('bas', 1300, 0.7))
    fond = charnu(charger(son('effets/grave_04.wav'), vitesse=0.55), 2.0, 110)
    coup = melanger(11.0, (0.0, 0.0, _mourir(grand, 1.9)), (0.0, -10.0, _mourir(double, 1.5)), (0.0, -5.0, bois))
    return normer(coup), normer(melanger(4.0, (0.0, 0.0, fond), (0.0, -2.0, arbre), (0.05, -9.0, bois)))


def le_pas_dorea(rng: np.random.Generator) -> np.ndarray:
    """Le pied de la ville où l'on habite : rond, sans violence, en deux temps comme un cœur. On ne l'entend plus, jusqu'à ce qu'il manque."""
    def pied(v: float) -> np.ndarray:
        fond = filtrer(charnu(charger(son('effets/grave_04.wav'), vitesse=v), 2.2, 105), filtre('bas', 420, 0.7))
        arbre = filtrer(charger(son('effets/grave_03.wav'), depuis=0.459, vitesse=0.9 * v), filtre('bas', 800, 0.7))
        x = melanger(2.4, (0.0, 0.0, fond), (0.0, -5.0, arbre))
        n = int(0.020 * SR)
        x[:n] *= (np.linspace(0, 1, n) ** 1.3)[:, None]
        return x
    qui = int(rng.integers(1, 7))
    bois = filtrer(charger(son(f'scenes/masse_gemit_{qui:02d}.wav'), vitesse=0.80), filtre('haut', 160, 0.7), filtre('bas', 1500, 0.7))
    bois = bois[:int(2.2 * SR)]
    n = int(0.8 * SR)
    bois[-n:] *= fondu(n)[::-1][:, None]
    return normer(melanger(4.0, (0.0, 0.0, pied(0.62)), (0.34, -6.5, pied(0.70)), (0.10, -13.0, bois)))
