"""Les lieux : pour chaque zone, des lits qui bouclent et des détails que le jeu sème autour du joueur.

Un lieu a deux lits au moins, de durées premières entre elles : leur superposition ne se répète pas avant plusieurs
dizaines de minutes. Les détails sont des sons brefs, en plusieurs variantes, posés au hasard dans l'espace par le
moteur du jeu. Ce qui a une hauteur prend les six notes du monde : l'ambiance reste juste sous n'importe quelle
musique d'AELYRA.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np

from .moteur import nature as N
from .moteur.base import SR, bruit_lent, db, filtre, filtrer, hasard
from .moteur.equilibre import energies
from .moteur.espace import placer
from .moteur.mixage import limiter
from .moteur.mesure import sonie, sonie_courte
from .theorie import hauteur

FONDU = 4.0   # secondes de recouvrement au point de boucle


@dataclass(frozen=True)
class Lit:
    """Un fond continu. `quand` : jour, nuit ou toujours. `suit` nomme le réglage du jeu qui le fait monter."""
    nom: str
    son: Callable[[int, np.random.Generator], np.ndarray]
    duree: float
    gain: float = 0.0
    quand: str = 'toujours'
    suit: str = ''


@dataclass(frozen=True)
class Detail:
    """Un son bref, semé par le jeu : intervalle en secondes, distance en mètres, hauteur au-dessus du sol.

    `saillance` dit de combien de décibels il doit dépasser le fond, dans ses propres bandes, à sa distance moyenne :
    0, on le devine ; 6, on l'entend ; 12, il attire l'oreille. Le niveau réel en est déduit par la mesure.
    """
    nom: str
    son: Callable[[np.random.Generator], np.ndarray]
    intervalle: tuple[float, float]
    distance: tuple[float, float]
    saillance: float = 6.0
    variantes: int = 5
    altitude: tuple[float, float] = (0.0, 2.0)
    quand: str = 'toujours'


@dataclass(frozen=True)
class Moment:
    """Le frisson du lieu. De temps en temps tout retient son souffle, puis quelque chose de grand passe.

    `geste` : ce que font les lits pendant ce temps, en couples (seconde, décibels). Le jeu ne le lance qu'au calme,
    quand la musique laisse sa mélodie de côté. `saillance` : décibels au-dessus du fond, au plus fort.
    """
    nom: str
    son: Callable[[np.random.Generator], np.ndarray]
    intervalle: tuple[float, float]
    geste: tuple[tuple[float, float], ...] = ((0.0, 0.0),)
    saillance: float = 7.0
    variantes: int = 4
    quand: str = 'toujours'


@dataclass(frozen=True)
class Ambiance:
    id: str
    titre: str
    zones: tuple[str, ...]
    lits: tuple[Lit, ...]
    details: tuple[Detail, ...] = ()
    moments: tuple[Moment, ...] = ()
    salle: str = 'vallee'
    sonie: float = -30.0     # niveau du lieu dans le jeu, musique coupée
    recit: str = ''


def lit(a: Ambiance, l: Lit) -> np.ndarray:
    """Rend un lit, refermé sur lui-même, au niveau de référence."""
    n = int(round(l.duree * SR))
    x = l.son(n + int(FONDU * SR), hasard('lit', a.id, l.nom))
    return N.boucler(x, FONDU)[:n]


def moment(a: Ambiance, m: Moment, k: int) -> np.ndarray:
    """Un moment, avec sa salle : il est déjà mis en scène, le jeu le joue tel quel autour du joueur."""
    return placer(m.son(hasard('moment', a.id, m.nom, k)), a.salle, (0.0, 14.0), envoi=5.0, largeur=1.0)


def variante(a: Ambiance, d: Detail, k: int) -> np.ndarray:
    return d.son(hasard('detail', a.id, d.nom, k))


def _affaiblissement(r: float) -> float:
    """Perte en dB avec la distance, à partir de quatre mètres : cinq décibels à chaque doublement."""
    return -16.6 * float(np.log10(max(r, 4.0) / 4.0))


def _poser(a: Ambiance, x: np.ndarray, r: float, angle: float) -> np.ndarray:
    return placer(x, a.salle, (round(r * np.sin(angle), 1), round(max(1.0, r * np.cos(angle)), 1)), envoi=2.0 + 0.06 * min(r, 60))


def fond(a: Ambiance, duree: float, cle: str = 'ecoute', heure: str = 'jour') -> np.ndarray:
    n = int(duree * SR)
    y = np.zeros((n, 2))
    for l in a.lits:
        if l.quand in ('toujours', heure):
            x = lit(a, l)
            depart = int(hasard('depart', a.id, l.nom, cle).integers(0, len(x)))
            y += np.take(x, np.arange(depart, depart + n), axis=0, mode='wrap') * float(db(l.gain))
    return y


def niveaux(a: Ambiance, lits: np.ndarray, heure: str = 'jour') -> dict[str, float]:
    """Gain de chaque détail, en dB à quatre mètres, pour qu'il ressorte du fond comme sa fiche le demande."""
    e = energies(lits).mean(0)
    sortie = {}
    for d in a.details:
        if d.quand not in ('toujours', heure):
            continue
        r = float(np.sqrt(max(d.distance[0], 1.0) * d.distance[1]))
        mesures = []
        for k in range(min(3, d.variantes)):
            x = _poser(a, variante(a, d, k), r, 0.3)
            f = energies(x).max(0)
            ecarts = np.sort(10 * np.log10((f + 1e-12) / (e + 1e-12))[f > f.max() * 1e-2])[::-1]
            mesures.append(float(ecarts[:2].mean()))
        sortie[d.nom] = round(d.saillance - float(np.mean(mesures)) - _affaiblissement(r), 1)
    return sortie


def tableau(a: Ambiance, duree: float, cle: str = 'ecoute', heure: str = 'jour', cible: float | None = None) -> np.ndarray:
    """Ce que le joueur entendra : les lits qui tournent, les détails semés comme le fera le jeu."""
    n = int(duree * SR)
    y = fond(a, duree, cle, heure)
    gains = niveaux(a, y, heure)
    calme = sonie(y)
    grands = np.zeros_like(y)
    t = np.arange(n) / SR
    for m in a.moments:
        if m.quand not in ('toujours', heure):
            continue
        rng = hasard('moments', a.id, m.nom, cle)
        t0, k = float(rng.uniform(0.35, 0.5)) * m.intervalle[0], int(rng.integers(0, m.variantes))
        while t0 < duree - 10:
            x = moment(a, m, k)
            x = x * float(db(calme + m.saillance - sonie_courte(x, SR, 0.4, 0.1).max()))
            i = int(t0 * SR)
            j = min(len(x), n - i)
            grands[i:i + j] += x[:j]
            y *= db(np.interp(t - t0, [p[0] for p in m.geste], [p[1] for p in m.geste]))[:, None]
            t0, k = t0 + float(rng.uniform(*m.intervalle)), (k + 1) % m.variantes
    for d in a.details:
        if d.nom not in gains:
            continue
        rng = hasard('semis', a.id, d.nom, cle)
        t = float(rng.uniform(0.2, 1.0)) * d.intervalle[0]
        avant = -1
        while t < duree - 0.5:
            k = int(rng.integers(0, d.variantes))
            if k == avant and d.variantes > 1:
                k = (k + 1) % d.variantes
            avant = k
            r, angle = float(rng.uniform(*d.distance)), float(rng.uniform(-1.25, 1.25))
            x = _poser(a, variante(a, d, k), r, angle)
            i = int(t * SR)
            m = min(len(x), n - i)
            y[i:i + m] += x[:m] * float(db(gains[d.nom] + _affaiblissement(r) + rng.uniform(-2.5, 1.5)))
            t += float(rng.uniform(*d.intervalle))
    y += grands
    b = int(1.5 * SR)
    y[:b] *= np.linspace(0, 1, b)[:, None] ** 2
    y[-b:] *= np.linspace(1, 0, b)[:, None] ** 2
    y *= float(db((a.sonie if cible is None else cible) - sonie(y)))
    return limiter(y, -3.0)


# -- Petites fabriques communes ----------------------------------------------------------------

def _h(*noms: str) -> tuple[int, ...]:
    return tuple(hauteur(x) for x in noms)


def _vent(lenteur=8.0, contraste=0.9, bas=0.15, haut=0.9, **k):
    return lambda n, r: N.vent(n, r, force=bas + (haut - bas) * N.rafales(n, r, lenteur, contraste), **k)


def _feuilles(lenteur=7.0, contraste=0.9, bas=0.12, haut=0.95, **k):
    return lambda n, r: N.feuillage(n, r, force=bas + (haut - bas) * N.rafales(n, r, lenteur, contraste), **k)


def _tinte(notes, matiere='ambre', tenue=0.12, dur=0.5):
    from .moteur.base import frequence
    return lambda r: N.frappe(r, float(frequence(r.choice(notes))), tenue=tenue * r.uniform(0.8, 1.3), matiere=matiere, dur=dur)


def _ensemble(*parts: tuple[float, float, np.ndarray]) -> np.ndarray:
    """Superpose des sons : (instant, niveau, son)."""
    n = max(int(t * SR) + len(x) for t, _, x in parts)
    y = np.zeros((n, 2))
    for t, g, x in parts:
        i = int(t * SR)
        y[i:i + len(x)] += g * x
    return y


def _egal(son, *cellules):
    return lambda *a: filtrer(son(*a), *cellules)


# -- Les lieux --------------------------------------------------------------------------------

AMBIANCES: dict[str, Ambiance] = {}


def _lieu(a: Ambiance) -> Ambiance:
    if a.id in AMBIANCES:
        raise ValueError(f'ambiance en double : {a.id}')
    AMBIANCES[a.id] = a
    return a


def _cor_lointain(*phrases):
    """Un cor de veille, à des centaines de mètres : on ne voit pas qui souffle."""
    from .moteur.jeu import Jeu, Note, jouer

    def son(r):
        notes, t = [], 0.1
        for h, d in phrases[int(r.integers(0, len(phrases)))]:
            if h is not None:
                notes.append(Note(t, d * 1.02, h, 0.62, liee=bool(notes) and t > 0.2 and notes[-1].debut + notes[-1].duree > t - 0.05,
                                  forme=((0.0, 0.35), (0.35, 1.0), (1.0, 0.55)), depuis=notes[-1].hauteur if notes else None))
            t += d
        x = jouer(notes, Jeu('cor', effectif=2, justesse=5, vibrato=(3, 4.8, 0.6)), t + 2.5, f'cor/{int(r.integers(0, 1 << 30))}')
        return N._norme_crete(filtrer(x, filtre('bas', 1500), filtre('haut', 110)), 0.4)
    return son


_lieu(Ambiance(
    'sentiers_ambre', "Sentiers d'Ambre", ('amber_paths',),
    (Lit('feuillage', _feuilles(8.0, 1.7, 0.03, 1.0, seches=0.35, densite=230), 47.0, 0.0, suit='vent'),
     Lit('vent', _vent(9.0, 1.1, 0.12, 0.8, grave=0.55, aigu=0.7), 61.0, -7.0, suit='vent'),
     Lit('vent_qui_chante', lambda n, r: N.sifflement(n, r, _h('D4', 'A4', 'E5'), force=N.rafales(n, r, 10.0, 1.3) ** 1.5, qualite=46.0), 59.0, -17.0, suit='vent'),
     Lit('terre', lambda n, r: N.bourdon(n, r, _h('D2', 'A2', 'D3'), souffle=0.04) * (0.35 + 0.65 * N.rafales(n, r, 11.0, 1.2))[:, None], 53.0, -9.0, suit='nuit')),
    (Detail('patineur_d_ambre', lambda r: N.chant_de_plaque(r, loin=r.uniform(1.3, 2.6), aigu=r.uniform(900, 1500)), (13, 32), (18, 60), 9.0, 7, (0, 1)),
     Detail('sylvarque', lambda r: N.brame(r, *[(_h('D3', 'A3', 'G3'), (0.9, 1.7, 1.3)), (_h('A2', 'E3'), (1.0, 2.1)), (_h('E3', 'B3', 'A3'), (0.7, 1.2, 1.8))][int(r.integers(0, 3))],
                                           reponse=r.uniform(4.2, 6.0)), (40, 80), (50, 120), 11.0, 5, (1, 3)),
     Detail('cor_de_veille', _cor_lointain(((50, 1.6), (None, 0.8), (55, 1.2), (52, 3.0)), ((57, 1.4), (62, 3.6)), ((50, 1.4), (57, 1.4), (55, 3.4))), (55, 120), (150, 320), 10.0, 4, (6, 20)),
     Detail('phalene_de_seve', lambda r: N.ailes(r, r.uniform(1.8, 3.4), r.uniform(17, 24), r.uniform(150, 230)), (16, 40), (2, 9), 5.0, 5, (1, 3)),
     Detail('ambrier_qui_travaille', lambda r: N.grincement(r, r.uniform(1.2, 2.6), grave=r.uniform(75, 130), lent=9, vite=34), (14, 40), (6, 25), 7.0, 6, (2, 8))),
    (Moment('les_troncs_chantent', lambda r: _ensemble(
        (0.0, 1.0, N.chant_des_troncs(r, [(((48, 55, 60, 64, 67), 4.5), ((50, 57, 62, 64, 69), 7.5)), (((43, 50, 59, 62, 67), 4.5), ((45, 52, 60, 64, 69), 7.5)),
                                          (((45, 52, 60, 64, 67), 3.6), ((43, 50, 59, 62, 67), 3.6), ((50, 57, 62, 64, 69), 7.0))][int(r.integers(0, 3))])),
        (2.2, 0.75, N.rafale_passante(r, 9.5, sens=int(r.choice([-1, 1]))))),
        (40, 72), ((-2.5, 0.0), (-0.8, -8.0), (1.8, -8.5), (6.0, 1.5), (9.0, 2.0), (14.0, 0.0)), 10.0, 4),),
    'vallee', -29.0,
    "Une route sûre et tiède. Quand le vent entre dans les grands troncs creux, la forêt retient son souffle, puis elle chante. L'ambre des clairières crie comme un lac gelé, un Sylvarque appelle, un autre répond de bien plus loin."))
