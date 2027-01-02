"""Les cinq haltes de la route d'Oréa : ce qu'on entend autour de chaque héros, et ce qui répond au pas du Titan.

Toutes vivent sur l'horloge de la musique du choix : douze pas de huit secondes, le premier une seconde après le début, et la boucle se
referme sans couture. Rien n'y
souffle sans arrêt : chaque lieu a son silence, trois ou quatre choses rares, et une seule chose qui répond au pas.

Ce qui répond est accordé : le bois d'un flotteur, un caillou, une goutte, un verre tombent sur ré, mi, sol ou la. Ces quatre notes vont avec
tous les accords de la musique du choix ; le lieu joue donc avec l'orchestre, sans que personne ne l'ait demandé.

Deux secrets s'entendent sans se dire. Sur la grande table de la noce, les verres tintent du premier au dernier, et le deuxième
se tait toujours : c'est la place de la note que le monde a oubliée. Et le rire du puits est une prise que le joueur réentendra.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from ..moteur import rue  # noqa: F401  (déclare la salle « quai »)
from ..moteur.base import SR, filtre, filtrer
from ..moteur.mixage import limiter
from ..partition import DESCEND, MONTE, PLAT, SOUFFLET
from ..scene import Scene, charger, fort
from .choix import PIED
from .matiere import charnu, le_pas, le_pas_dorea, melanger, normer, son
from .outils import Cadre

PAS, TOURS = 8.0, 12
DUREE, TRAINE = PAS * TOURS, 12.0
PIEDS = tuple(PIED + PAS * k for k in range(TOURS))      # les mêmes que dans la musique : une note, puis le pied dans le blanc

# Les huit verres de la table, du plus proche au plus lointain. Le deuxième ne tinte jamais.
VERRES = (587.33, None, 783.99, 659.26, 880.00, 1046.50, 987.77, 1174.66)
MUET = 2
AU_DESSUS = PIEDS[6]        # aux Éboulis, le pied de ce pas-là passe juste au-dessus
RIRE = PIEDS[7] + 5.3     # aux Puits, longtemps après le huitième pas
CORNE = PIEDS[8] + 2.0    # au Col, une corne répond de très loin, une fois le blanc de la musique refermé


def tapis(x: np.ndarray, *cellules: np.ndarray, raccord: float = 4.0) -> np.ndarray:
    """Un fond long d'un tour exactement. Les reprises, et la boucle, passent par un fondu à puissance égale.

    Les filtres passent avant : posés après, ils repartiraient de zéro à chaque tour et la couture s'entendrait."""
    n, r = int(DUREE * SR), int(raccord * SR)
    x = filtrer(x, *cellules)[SR // 4:] if cellules else x
    if len(x) < 3 * r:
        raise ValueError(f'fond trop court : {len(x) / SR:.1f} s pour un raccord de {raccord:g} s')
    y, monte = np.zeros((n + r, 2)), np.sin(np.linspace(0, np.pi / 2, r))[:, None]
    i = 0
    while i < n:
        bout = x[:n + r - i].copy()
        bout[:r] *= monte
        bout[-r:] *= monte[::-1]
        y[i:i + len(bout)] += bout
        i += len(bout) - r
    y[:r] += y[n:]
    return y[:n]


def refermer(x: np.ndarray) -> np.ndarray:
    """La fin d'un son qui dépasse le tour revient à son début : la boucle ne coupe aucune résonance."""
    n = int(DUREE * SR)
    y = x[:n].copy()
    y[:len(x) - n] += x[n:]
    return y


def pas_lointain(rng: np.random.Generator, coupe: float) -> np.ndarray:
    return filtrer(le_pas_dorea(rng), filtre('bas', coupe, 0.7), filtre('bas', coupe * 1.5, 0.7), filtre('haut', 38, 0.7))


def feutrer(x: np.ndarray, crete: float = 17.0) -> np.ndarray:
    """Un petit choc sans sa pointe : elle ne dépasse plus sa propre sonie que de `crete` décibels. Un caillou s'entend, il ne pique pas."""
    return limiter(x, fort(x) + crete, avance=0.002, relache=0.03)


@lru_cache(maxsize=None)
def _partiel(nom: str) -> float:
    """La note qu'on entend dans un petit choc : son partiel le plus fort, dans le quart de seconde qui suit l'attaque (Hz)."""
    x = charger(son(nom)).mean(1)
    i = int(np.argmax(np.abs(x)))
    y = x[i:i + SR // 4]
    s = np.abs(np.fft.rfft(y * np.hanning(2 * len(y))[len(y):], 1 << 16))
    f = np.fft.rfftfreq(1 << 16, 1 / SR)
    entre = (f > 180) & (f < 4200)
    return float(f[entre][np.argmax(s[entre])])


def accorde(nom: str, vitesse: float, dose: float = 7.0) -> np.ndarray:
    """Un petit choc mis sur la note la plus proche parmi ré, mi, sol et la ; `dose` : de combien son partiel sort du bruit (dB)."""
    demi = 12 * np.log2(_partiel(nom) * vitesse / 440.0) + 69
    juste = min((h for h in range(24, 120) if h % 12 in (2, 4, 7, 9)), key=lambda h: abs(h - demi))
    hz = 440.0 * 2 ** ((juste - 69) / 12)
    return filtrer(charger(son(nom), vitesse=hz / _partiel(nom)), filtre('cloche', hz, 9.0, dose))


def _au_hasard(rng: np.random.Generator, famille: str, nombre: int) -> str:
    return f'{famille}_{int(rng.integers(1, nombre + 1)):02d}.wav'


# -- La Halte des Filets : le soir, la mer, des filets rouges qui se gonflent et retombent ensemble --------------------------------

def _filets_fond(s: Scene, rng: np.random.Generator) -> None:
    mer = tapis(charger(son('haltes/mouettes_ressac_01.wav')), filtre('haut', 180, 0.7), filtre('bas', 5200, 0.7), filtre('cloche', 900, 0.6, -4.0))
    s.poser('fond', mer, 0.0, -41.0, fondus=(0, 0), note='mouettes et ressac du cap Blanc-Nez')
    # Une lampe pend à un piquet, à hauteur de main. Personne ne la tient.
    for t in (12.6, 44.1, 78.4):
        s.prise('rare', son(_au_hasard(rng, 'effets/maille', 6)), t, -43.0, vitesse=0.55, place=(2.6, 4.0), salle='vallee', envoi=-3, egal=(('haut', 300, 0.7, 0), ('bas', 3800, 0.7, 0)), note='l’anse de la lampe')


def _filets(s: Scene, rng: np.random.Generator, k: int, t: float) -> None:
    s.prise('reponse', son(_au_hasard(rng, 'interface/tissu', 8)), t + 0.18 + 0.10 * rng.random(), -46.0, vitesse=0.40 + 0.06 * rng.random(), place=(float(rng.uniform(-3, 3)), 7.0), envoi=0, fondus=(0.5, 0.5),
            egal=(('haut', 220, 0.7, 0), ('bas', 2000, 0.7, 0)), note='les filets se gonflent')
    bas = t + 1.32 + 0.12 * rng.random()
    s.prise('reponse', son(_au_hasard(rng, 'interface/etoffe_claque', 3)), bas, -43.0, vitesse=0.50 + 0.06 * rng.random(), place=(0.0, 6.0), envoi=1, egal=(('haut', 110, 0.7, 0), ('bas', 1800, 0.7, 0)), note='ils retombent ensemble')
    if k % 3 == 1:
        s.prise('reponse', son(_au_hasard(rng, 'craquements/tension', 5)), bas + 0.06, -46.0, vitesse=0.80, place=(-2.0, 6.0), envoi=1, egal=(('haut', 180, 0.7, 0), ('bas', 2400, 0.7, 0)), note='la corde reprend la charge')
    for i in range(int(rng.integers(3, 6))):       # les flotteurs de bois se touchent
        s.poser('reponse', feutrer(accorde(_au_hasard(rng, 'interface/bois_pose', 9), 0.8 + 0.7 * rng.random(), 10.0)), bas + 0.05 + 0.16 * i + 0.09 * rng.random(), -41.0 - 1.5 * i, place=(float(rng.uniform(-6, 6)), 7.0), envoi=3,
                egal=(('haut', 180, 0.7, 0), ('bas', 3400, 0.7, 0)), fondus=(0.002, 0.05), note='les flotteurs de bois')


# -- La Halte des Éboulis : plein midi, la poussière, des cailloux qui sautent d'un doigt ------------------------------------------

def _eboulis_fond(s: Scene, rng: np.random.Generator) -> None:
    chaleur = tapis(charger('nuit_insectes_fins_01.flac'), filtre('bas', 5600, 0.7))
    s.poser('fond', chaleur, 0.0, -53.0, fondus=(0, 0), note='des insectes, dans la chaleur')
    for t, depuis in ((20.5, 1.0), (69.0, 2.0)):
        s.prise('fond', 'coup_de_vent_02.flac', t, -47.0, depuis=depuis, duree=10.0, fondus=(2.5, 3.5), egal=(('haut', 120, 0.7, 0), ('bas', 1500, 0.7, 0)), note='l’air chaud remonte la pente')
    for t in (13.4, 37.2, 76.8):
        s.prise('rare', son(_au_hasard(rng, 'effets/gravier', 4)), t, -47.0, vitesse=0.8, place=(float(rng.uniform(-6, 6)), 9.0), envoi=2, egal=(('haut', 250, 0.7, 0), ('bas', 3600, 0.7, 0)), note='un filet de gravier')
    s.prise('rare', son('haltes/goutte_citerne_02.wav'), 30.7, -45.0, duree=1.4, place=(1.5, 3.0), envoi=-4, fondus=(0.002, 0.8), egal=(('haut', 400, 0.7, 0),), note='une goutte, dans le bloc ouvert plein d’eau')


def _cailloux(s: Scene, rng: np.random.Generator, k: int, t: float) -> None:
    plus = 5.0 if t == AU_DESSUS else 0.0
    sauter = lambda dt, x, niveau, v, note: s.poser('reponse', feutrer(filtrer(accorde(_au_hasard(rng, 'haltes/cailloux', 7), v), filtre('haut', 160, 0.7), filtre('bas', 4600, 0.7), filtre('cloche', 2600, 0.9, -3.0))),
                                                    t + dt, niveau + plus, place=(x, 3.5), envoi=-2, fondus=(0.002, 0.05), note=note)
    for i in range(int(rng.integers(3, 6)) + (3 if plus else 0)):
        dt, x = 0.07 + 0.30 * rng.random() ** 1.5, float(rng.uniform(-4, 4))
        sauter(dt, x, -36.0 + rng.uniform(-3, 0), 0.68 + 0.30 * rng.random(), 'les cailloux sautent')
        if rng.random() < 0.6:
            sauter(dt + 0.28 + 0.25 * rng.random(), x + 0.4, -44.0, 0.90 + 0.25 * rng.random(), 'et se reposent ailleurs')
    if plus:
        s.prise('pas', 'coup_de_vent_01.flac', t - 2.6, -30.0, depuis=0.5, duree=6.5, fondus=(1.8, 3.0), egal=(('haut', 45, 0.7, 0), ('bas', 420, 0.7, 0)), note='l’air poussé par un pied grand comme une place')


def _pied_au_dessus(rng: np.random.Generator) -> np.ndarray:
    lourd = charnu(charger(son('effets/grave_04.wav'), vitesse=0.50), 1.4, 95)
    return normer(melanger(4.0, (0.0, -2.0, le_pas(rng)), (0.0, 0.0, le_pas_dorea(rng)), (0.0, -4.0, lourd)))


# -- La Halte des Puits : l'aube, la brume, un seul rond dans l'eau, et un rire longtemps après ------------------------------------

def _puits_fond(s: Scene, rng: np.random.Generator) -> None:
    s.poser('fond', tapis(charger('aube_oiseaux_reves.flac'), filtre('haut', 500, 0.7), filtre('bas', 3000, 0.7)), 0.0, -45.0, fondus=(0, 0), note='les oiseaux de l’aube, ralentis, dans la brume')
    for t, n, x in ((5.4, 2, -1.0), (22.3, 4, 1.5), (35.9, 2, 0.5), (53.2, 4, -1.5), (84.6, 2, 1.0)):
        s.prise('rare', son(f'haltes/goutte_citerne_{n:02d}.wav'), t, -43.0, place=(x, 4.0), envoi=-6, fondus=(0.002, 2.0), egal=(('haut', 200, 0.7, 0), ('bas', 4500, 0.7, 0)), note='une goutte, au fond du puits')
    s.prise('rire', son('haltes/rire_puits_02.wav'), RIRE, -35.0, vitesse=0.94, place=(0.8, 4.0), envoi=-6, fondus=(0.01, 2.0), egal=(('haut', 220, 0.7, 0), ('bas', 3200, 0.7, 0)), note='un rire remonte du puits')


def _rond(s: Scene, rng: np.random.Generator, k: int, t: float) -> None:
    # Le son met du temps à descendre : l'eau répond un peu après le pied. Trois hauteurs, pour que ce ne soit jamais la même goutte.
    s.poser('reponse', accorde('haltes/goutte_citerne_01.wav', (0.76, 0.86, 0.64)[k % 3]), t + 0.95, -38.0, place=(0.0, 4.0), envoi=-6, fondus=(0.01, 3.0), gestes=((0, 0), (0.8, 0), (3.5, -14), (6, -30)),
            egal=(('haut', 190, 0.7, 0), ('bas', 2400, 0.7, 0)), note='un seul rond, parti du milieu')


# -- La Halte de la Noce : la nuit, des bougies, et les verres d'une table que personne n'a servie ----------------------------------

def _noce_fond(s: Scene, rng: np.random.Generator) -> None:
    s.poser('fond', tapis(charger('nuit_grillon_02_doux.flac'), filtre('haut', 900, 0.7), filtre('bas', 4200, 0.7)), 0.0, -48.0, fondus=(0, 0), note='deux grillons, chacun de son côté')
    for t in (18.7, 51.9, 74.2):
        s.prise('rare', son(_au_hasard(rng, 'interface/tissu', 8)), t, -44.0, vitesse=0.40, place=(float(rng.uniform(-4, 4)), 5.0), envoi=0, fondus=(0.3, 0.6), egal=(('haut', 150, 0.7, 0), ('bas', 2200, 0.7, 0)), note='la nappe se soulève')


def un_verre(hz: float, rang: int, rng: np.random.Generator) -> np.ndarray:
    """Un vrai verre de cristal, plus grand qu'à table : il sonne une octave plus bas, longtemps, et son bord ne claque pas."""
    propre = {1: 1319.0, 2: 1340.0, 3: 1319.0, 4: 1319.0, 5: 1340.0, 6: 1319.0}
    n = (1, 3, 4, 6)[int(rng.integers(0, 4))]
    x = filtrer(charger(son(f'haltes/verre_{n:02d}.wav'), vitesse=hz / propre[n]), filtre('bas', min(6.2 * hz, 5200), 0.7), filtre('haut', 0.7 * hz, 0.7))
    bord = int(0.004 * SR)
    x[:bord] *= (np.linspace(0, 1, bord) ** 2)[:, None]
    return normer(x)


def _verres(s: Scene, rng: np.random.Generator, k: int, t: float) -> None:
    jusqu_a = 8 if k % 4 == 0 else int(rng.integers(3, 7))      # le pied n'est pas toujours aussi fort : la vague s'arrête parfois en chemin
    for i, hz in enumerate(VERRES[:jusqu_a]):
        if hz is not None:
            s.poser('reponse', un_verre(hz, i, rng), t + 0.40 + 0.105 * i + 0.012 * rng.random(), -43.0 - 0.7 * i, place=(-4.0 + 1.15 * i, 3.0 + 0.55 * i), envoi=2, fondus=(0.001, 0.8), note='les verres tintent, du premier au dernier')


# -- Le Col des Cornes : le matin, le grand vent, des graines d'érable qui montent le long de la falaise ---------------------------

def _col_fond(s: Scene, rng: np.random.Generator) -> None:
    s.poser('fond', tapis(charger(son('ambiances/vent_cimes.wav')), filtre('haut', 90, 0.7), filtre('bas', 700, 0.7)), 0.0, -46.0, fondus=(0, 0), note='le vent, loin au-dessous')
    for t, nom, x in ((3.2, 'coup_de_vent_01', -3.0), (29.5, 'coup_de_vent_02', 3.0), (57.6, 'coup_de_vent_01', 2.0), (80.3, 'coup_de_vent_02', -2.0)):
        s.prise('fond', f'{nom}.flac', t, -38.0, fondus=(1.5, 3.0), egal=(('haut', 140, 0.7, 0), ('bas', 3000, 0.7, 0)), gestes=((0, 0), (20, 0)), note='une rafale')
    s.prise('rare', son('originaux/betes/cornes/aporee_38137_43620__17092603092.mp3'), CORNE, -45.0, depuis=84.0, duree=7.0, vitesse=1.0126, place=(9.0, 60.0), envoi=6, fondus=(0.8, 2.5), egal=(('haut', 160, 0.7, 0), ('bas', 1300, 0.7, 0)), note='une corne, très loin (david m)')


def _graines(s: Scene, rng: np.random.Generator, k: int, t: float) -> None:
    s.prise('reponse', son(_au_hasard(rng, 'haltes/feuilles', 5)), t + 0.30, -49.0, vitesse=0.85, place=(-3.0, 4.0), envoi=-2, fondus=(0.25, 0.5), egal=(('haut', 300, 0.7, 0), ('bas', 3200, 0.7, 0)), note='les graines se soulèvent')
    for i in range(3 + int(rng.integers(0, 3))):       # chacune part un peu plus haut et un peu plus loin que la précédente
        u = i / 5
        s.prise('reponse', son(_au_hasard(rng, 'haltes/volette', 4)), t + 0.55 + 0.26 * i + 0.08 * rng.random(), -45.0 - 1.2 * i, vitesse=0.75 + 0.45 * u, place=(-3.5 + 7.5 * u, 3.0 + 4.0 * u), envoi=-1, fondus=(0.08, 0.5),
                egal=(('haut', 220, 0.7, 0), ('bas', 4200, 0.7, 0)), note='elles montent le long de la falaise')


@dataclass(frozen=True)
class Halte:
    hero: str
    stop: str
    titre: str
    repond: str
    fond: Callable[[Scene, np.random.Generator], None]
    reponse: Callable[[Scene, np.random.Generator, int, float], None]
    pied: tuple[float, float, tuple[float, float]]          # coupe-bas du pas dans l'air (Hz), niveau, place
    rares: dict[str, float]


HALTES = {h.hero: h for h in (
    Halte('blade', 'stop_nets', 'La Halte des Filets', 'les filets se gonflent, puis retombent tous ensemble', _filets_fond, _filets, (480.0, -40.0, (6.0, 40.0)), {}),
    Halte('axe', 'stop_scree', 'La Halte des Éboulis', 'les cailloux sautent d’un doigt et se reposent ailleurs', _eboulis_fond, _cailloux, (1300.0, -32.0, (0.0, 14.0)), {'pied_au_dessus_s': AU_DESSUS}),
    Halte('staff', 'stop_wells', 'La Halte des Puits', 'l’eau du puits fait un seul rond', _puits_fond, _rond, (280.0, -42.0, (-4.0, 60.0)), {'rire_s': RIRE}),
    Halte('necromancer', 'stop_wedding', 'La Halte de la Noce', 'les verres tintent, du premier au dernier', _noce_fond, _verres, (330.0, -40.0, (5.0, 60.0)), {'verre_muet': MUET}),
    Halte('bow', 'stop_pass', 'Le Col des Cornes', 'des graines d’érable montent, puis le vent les reprend', _col_fond, _graines, (420.0, -38.0, (2.0, 50.0)), {'corne_s': CORNE}),
)}


def halte(hero: str) -> Scene:
    """Un tour complet de la halte : « fond », « rare », « pas », « reponse » (et « rire » aux Puits), chacun sur sa piste, déjà refermé."""
    h, rng = HALTES[hero], np.random.default_rng([8, list(HALTES).index(hero)])
    s = Scene(f'halte_{hero}', h.titre, DUREE, traine=TRAINE)
    h.fond(s, rng)
    coupe, niveau, place = h.pied
    for k, t in enumerate(PIEDS):
        pied = filtrer(_pied_au_dessus(rng), filtre('bas', coupe, 0.7)) if hero == 'axe' else pas_lointain(rng, coupe)
        s.poser('pas', pied, t, niveau + (6.0 if hero == 'axe' and t == AU_DESSUS else float(rng.uniform(-1.0, 0.5))), place=place, envoi=3, fondus=(0.001, 0.8), note='le pas d’Oréa')
        h.reponse(s, rng, k, t)
    for k in s.bus:
        s.bus[k] = refermer(s.bus[k])
    return s


def une_reponse(hero: str, variante: int) -> Scene:
    """Le pas et ce qui lui répond, une seule fois : pour un moteur qui préfère déclencher lui-même. Le pied est à l'instant zéro."""
    h, rng = HALTES[hero], np.random.default_rng([9, list(HALTES).index(hero), variante])
    s = Scene(f'halte_{hero}_reponse_{variante:02d}', h.titre, 6.5, traine=0.5)
    h.reponse(s, rng, 0 if variante == 1 else variante, 0.0)
    return s


# -- L'entrée : la route, deux personnes qui marchent, et quelqu'un qui siffle faux ------------------------------------------------

ENTREE = 2 * PAS - PIED   # la musique du choix part là ; son premier pied est le troisième pas de la route


def le_sifflet() -> Cadre:
    """L'air de la fête de ce soir, sifflé de mémoire, puis l'air de la route. Une mesure dure une seconde : on marche au pas d'Oréa.

    La fin du premier se perd ; un souffle, et le second part une seconde avant le pied. Une note, un blanc, la suite : l'orchestre la finit.
    La musique du choix commence à la quinzième seconde, sur l'accord qu'on entend déjà."""
    m = Cadre('haltes_sifflet', 'Quelqu’un siffle en marchant', 180, 'D5 | D5 | C | C | Am7 | Am7 | Am7 | D5 | D5 | G | Em7 | Am7 | C | G/B | Dsus2', mesure=3, boucle=False, salle='vallee', sonie=-28.0)
    ici = {'place': (-4.5, 6.0), 'envoi': 1}
    v = m.voix('quelqu’un siffle', 'siffleur', 'siffle', 'chant', **ici)
    v.chante(3, 'E5:1.5> D5:.5_ C5:.5 D5:.5_ | E5:1> G5:1 E5:1 | A4:1> C5:.5 B4:.5_ A4:1 | A4:1.5_ -:1.5 |', 0.52, octave=1, phrase=0.10)
    v.chante(8, 'D5:2.4 -:.6 | -:3 | G5:2.5 -:.5 | E5:2.5 -:.5 | A5:2.2 -:.8 |', 0.58, octave=1, phrase=0.12)
    m.voix('dans le blanc', 'siffleur', 'tierce', -3.0, **ici).chante(9, '-:.6 F#5:1.1 -:1.3 |', 0.36, octave=1)      # tout le monde laisse un trou ici
    b = m.voix('contrebasses', 'contrebasses', 'orchestre', 'basse', effectif=2, envoi=2)
    m.nappe(b, 0.40, voix=1, centre=40, mesures=(10, 15), forme=SOUFFLET, haut=48)
    for nom, instrument, centre, voix, nuance in (('violoncelles', 'violoncelles', 50, 2, 0.42), ('hommes, bouche fermée', 'hommes_ou', 53, 2, 0.42)):
        p = m.voix(nom, instrument, 'orchestre', 'nappe', effectif=2, envoi=2)
        m.nappe(p, nuance, voix=voix, centre=centre, mesures=(10, 15), forme=SOUFFLET)
        p.nuances((10, 0.45), (12, 0.75), (14, 1.1), (15, 1.05))
    b.nuances((10, 0.5), (12, 0.8), (14, 1.05), (15, 1.0))
    m.voix('violons, le ciel', 'violons', 'orchestre', 'lueur', effectif=2, envoi=3).tient(11, 6, ['E5'], 0.30, forme=MONTE).tient(13, 9, ['G5', 'D6'], 0.34, forme=DESCEND)
    for nom, instrument, octave, role in (('altos', 'altos', 0, 'chant'), ('violoncelle', 'violoncelle_seul', -1, 'reponse'), ('des voix', 'femmes_ou', 0, 'reponse')):
        m.voix(nom, instrument, 'orchestre', role, effectif=2 if nom == 'altos' else 1, envoi=3).chante(13, 'C5:3 | B4:3_ | D5:3_ |', 0.60, octave=octave, phrase=0.10)
    return m


def l_entree(processus: int = 2) -> Scene:
    """Deux jours de marche, deux sacs. On siffle à gauche, hors du cadre : c'est la première voix du jeu."""
    rng = np.random.default_rng(13)
    s = Scene('haltes_entree', 'Deux jours de marche', ENTREE + 1.5, traine=2.0)
    s.musique(le_sifflet(), 0.0, -30.0, processus=processus, gains={'quelqu’un siffle': 4.0, 'dans le blanc': 4.0})
    # À gauche, on marche exactement sur l'air. Le héros, lui, a son propre pas.
    for qui, x, dist, cadence, retard, v, niveau in (('le héros', 0.6, 2.2, 0.535, 0.31, 0.94, -44.0), ('à gauche', -4.0, 5.5, 0.500, 0.0, 1.06, -47.0)):
        for i in range(int((ENTREE + 0.9 - retard) / cadence)):
            t = retard + i * cadence + 0.012 * rng.standard_normal() + 0.02
            s.prise('marche', son(_au_hasard(rng, 'scenes/pas_terre', 4)), t, niveau + rng.uniform(-1.5, 1.0), vitesse=v * (0.95 + 0.1 * rng.random()), place=(x + (0.12 if i % 2 else -0.12), dist), envoi=-3, fondus=(0.001, 0.08),
                    egal=(('haut', 70, 0.7, 0), ('bas', 3200, 0.7, 0)), note=f'les pas, {qui}')
            if i % 4 == 0:
                s.prise('marche', son(_au_hasard(rng, 'interface/cuir_craque', 5)), t + 0.08, niveau - 8.0 + rng.uniform(-2, 1), vitesse=0.85, place=(x, dist), envoi=-4, egal=(('haut', 200, 0.7, 0), ('bas', 3600, 0.7, 0)), note='les sacs')
    for t in (0.0, PAS):        # le troisième pas est celui de la musique
        s.poser('pas', pas_lointain(rng, 380.0), t, -36.0, place=(2.0, 50.0), envoi=3, fondus=(0.001, 0.8), note='le pas d’Oréa')
    return s


def reperes() -> dict:
    """Ce que l'écran doit savoir pour caler une image sur un son."""
    return {
        'horloge': {'pas_s': PAS, 'premier_pas_s': PIED, 'duree_boucle_s': DUREE, 'pieds_s': list(PIEDS), 'lancer': 'avec les couches de la musique du choix, au même instant : une seconde avant que le pied se pose'},
        'haltes': {h.hero: {'stop_id': h.stop, 'titre': h.titre, 'repond': h.repond, **h.rares} for h in HALTES.values()},
        'entree': {'pieds_s': [0.0, PAS], 'siffle_s': [[2.0, 5.5], [7.0, 11.8]], 'la_musique_du_choix_part_a_s': ENTREE, 'troisieme_pas_s': 2 * PAS,
                   'regle': 'ouvrir l’écran sur un pas ; on siffle à gauche, hors du cadre, et on ne montre jamais cette personne ; si le joueur passe, lancer la musique du choix une seconde avant le pas suivant'},
        'rire': {'prise': 'haltes/rire_02.wav', 'regle': 'la même prise que le rire de la semaine 16, jamais une autre'},
        'verres': {'notes_hz': list(VERRES), 'regle': 'le deuxième verre ne tinte jamais ; ne pas l’animer non plus'},
    }
