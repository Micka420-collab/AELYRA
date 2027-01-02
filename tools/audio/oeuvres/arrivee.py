"""L'arrivée à Oréa : la fête des trois cents lanternes, douze coups, un treizième.

Une mesure vaut une seconde, et le pied d'Oréa se pose toutes les huit mesures. L'air de la fête est le serment lui-même, dansé :
toutes les deux mesures il en touche une note, et il se tait là où la note de Halmyre manque. Dans ce trou, le quai frappe du pied
et le Titan pose le sien. La flûte demande, le violon répond ; la foule croit que c'est un jeu.

Au treizième coup, le pied ne vient pas. À sa place, dans le trou, quelqu'un frappe d'en dessous, et la note qu'on entend est celle
que toute la musique évite. Le violon s'arrête au milieu d'un geste. Plus tard la flûte reprend l'air, et s'arrête au même endroit.
"""
from __future__ import annotations

import numpy as np

from ..moteur import rue  # noqa: F401  (déclare le quai, le tambour sur cadre, les mains et les planches)
from ..partition import DESCEND, MONTE, PLAT, SOUFFLET, Pupitre
from ..scene import Scene
from .matiere import le_pas_dorea, le_treizieme, son, un_coup
from .outils import Cadre

TEMPO, PAS = 180, 8                      # une mesure à trois temps dure une seconde ; le pied tombe toutes les huit
COUPS = tuple(56.0 + 2.0 * k for k in range(12))
TREIZIEME = 80.0
DUREE = 120.0                            # la scène entière, jusqu'au titre

# Seize mesures. La première est celle du trou, donc du pied.
DANSE = 'D5 | D5 | G | G | C | C | Am7 | Am7 | C | C | G/B | G/B | G | Am7 | D5 | D5'
TENDRE = 'G/B | G/B | C | C | Am7 | Am7 | Dsus4 | Dsus4 | C | C | Em7 | Em7 | C9 | C9 | Dsus4 | D5'
GRAND = 'D5 | D5 | G | G | Em | Em | Am | Am | C | C | G/B | G/B | C9 | C9 | G/B | C'

# Deux mesures par note du serment. F : la flûte demande ; V : le violon répond ; l'appel finit l'air et le relance.
AIR = {
    'V1': ('G4:1> A4:.5 B4:.5_ D5:1 | B4:1> A4:.5 B4:.5_ G4:1 |', 'G4:.5> B4:.5_ A4:.5 B4:.5_ D5:1> | B4:.5> D5:.5_ B4:.5 A4:.5_ G4:1 |'),
    'F1': ('E5:1.5> D5:.5_ C5:.5 D5:.5_ | E5:1> G5:1 E5:1 |', 'E5:.5> G5:.5_ E5:.5 D5:.5_ C5:.5 D5:.5_ | E5:1> G5:1.5> E5:.5_ |'),
    'V2': ('A4:1> C5:.5 B4:.5_ A4:1 | E4:1> G4:1 A4:1 |', 'A4:.5> B4:.5_ C5:.5 B4:.5_ A4:1> | E4:.5> G4:.5_ A4:.5 B4:.5_ A4:1 |'),
    'F2': ('C6:1.5> B5:.5_ A5:.5 G5:.5_ | E5:1> G5:1 C6:1 |', 'C6:1> D6:.5 C6:.5_ A5:.5 G5:.5_ | E5:.5> G5:.5_ A5:1> C6:1 |'),
    'V3': ('B4:1> D5:.5 C5:.5_ B4:1 | G4:1> A4:1 B4:1 |', 'B4:.5> C5:.5_ D5:.5 C5:.5_ B4:1> | G4:.5> A4:.5_ B4:.5 A4:.5_ B4:1 |'),
    'Tf': ('D6:1.5> B5:1.5> | A5:1> B5:.5 A5:.5_ E5:1 |', 'D6:1> B5:.5 D6:.5_ B5:.5 A5:.5_ | G5:.5> A5:.5_ B5:.5 A5:.5_ E5:1 |'),
    'Tv': ('D5:1.5> B4:1.5> | A4:1> G4:.5 A4:.5_ E4:1 |', 'D5:1> B4:.5 D5:.5_ B4:.5 A4:.5_ | G4:.5> A4:.5_ B4:.5 A4:.5_ E4:1 |'),
    'appel': ('D5:1> E5:.5 D5:.5_ B4:.5 A4:.5_ | D5:2.5> -:.5 |', 'D5:.5> E5:.5_ D5:1> B4:.5 A4:.5_ | D5:2.5> -:.5 |'),
}
PLACE = {'flute': (-1.5, 3.4), 'violon': (1.7, 3.6), 'luth': (-0.3, 4.0), 'cadre': (0.8, 4.8), 'caisse': (2.6, 6.0), 'foule': (0.0, 9.0)}


# -- La bande : cinq musiciens sur des tabourets -----------------------------------------------------------------

def bande(m: Cadre) -> dict[str, Pupitre]:
    """Les cinq musiciens du quai, et la foule autour. Chacun a sa couche : le jeu peut les placer un par un."""
    v = {}
    v['flute'] = m.voix('flûte', 'flute_vive', 'flute', 'chant', place=PLACE['flute'], salle='quai', egal=(('cloche', 900, 0.7, 2.0), ('cloche', 3200, 0.8, -1.5), ('plateau_haut', 7000, 0.7, -3.0)))
    v['violon'] = m.voix('violon', 'viele', 'violon', 'chant', place=PLACE['violon'], salle='quai', egal=(('cloche', 420, 0.8, 1.0), ('cloche', 2900, 0.9, -1.5)))
    v['luth'] = m.voix('luth', 'luth', 'luth', 'marche', place=PLACE['luth'], salle='quai', placement=0.006, justesse=2)
    v['cadre'] = m.voix('tambour sur cadre, la paume', 'cadre_grave', 'cadre', 'marche', place=PLACE['cadre'], salle='quai', placement=0.006, egal=(('cloche', 95, 0.8, 4.0),))
    v['bord'] = m.voix('tambour sur cadre, les doigts', 'cadre_clair', 'cadre', 'lueur', place=PLACE['cadre'], salle='quai', placement=0.006)
    v['caisse'] = m.voix('grosse caisse', 'grosse_caisse', 'caisse', 'frappe', place=PLACE['caisse'], salle='quai')
    v['pieds'] = m.voix('la foule, des pieds', 'planches', 'foule', 'frappe', place=PLACE['foule'], salle='quai', largeur=1.0)
    v['mains'] = m.voix('la foule, des mains', 'mains', 'foule', 'lueur', place=PLACE['foule'], salle='quai', largeur=1.0)
    return v


def tour(v: dict[str, Pupitre], depart: int, facon: dict[str, int] | int = 0, *, qui: str = 'VF', force: float = 1.0, sans: tuple = ()) -> None:
    """Un tour de l'air. `depart` : numéro de la mesure du trou, celle où tombe le pied."""
    f = (lambda k: facon) if isinstance(facon, int) else (lambda k: facon.get(k, 0))
    for bloc, mes in (('V1', 2), ('F1', 4), ('V2', 6), ('F2', 8), ('V3', 10), ('Tf', 12), ('Tv', 12), ('appel', 14)):
        if bloc in sans:
            continue
        qui_joue = 'F' if bloc in ('F1', 'F2', 'Tf', 'appel') else 'V'
        if qui_joue in qui:
            p = v['flute' if qui_joue == 'F' else 'violon']
            p.chante(depart + mes, AIR[bloc][f(bloc)], (0.60 if qui_joue == 'F' else 0.62) * force, phrase=0.12)


def rythme(m: Cadre, v: dict[str, Pupitre], depart: int, mesures: int = 16, *, cadre: float = 0.52, caisse: float = 0.50, mains: float = 0.0, luth: float = 0.50, trou: bool = True) -> None:
    """Ce qui fait danser. Le motif revient toutes les huit mesures, comme le pas : les gestes des musiciens tournent en huit secondes."""
    fin = depart + mesures - 1
    if luth:
        m.arpege(v['luth'], '0 - 2+3 - 2+3 - 0 2 3 4 3 2', luth, pas=0.5, centre=46, tenue=2.4, mesures=(depart, fin), accent=6)
    if cadre:
        m.tambour(v['cadre'], 'X..... | X...o. | X..... | X..o.. | X..... | X...o. | X..o.. | X.o.o.', cadre, note=52, mesures=(depart, fin))
        m.tambour(v['bord'], '..x.x. | ..x.-x | ..x.x. | ..x.x- | ..x.x. | ..x.-x | ..x.x. | .-x-x-', cadre - 0.06, note=55, mesures=(depart, fin))
    if caisse:
        m.tambour(v['caisse'], 'X | - | o | - | x | - | o | -', caisse, note='C2', mesures=(depart, fin))
    for d in range(depart, fin + 1, 16):
        if trou:   # dans le trou, tout le quai
            m.tambour(v['pieds'], 'X.. | x..', 0.62, mesures=(d, d + 1))
            m.tambour(v['mains'], '.xx | .xx', 0.56, mesures=(d, d + 1))
    if mains:
        for d in range(depart, fin + 1, 16):
            m.tambour(v['mains'], '.xx', mains, mesures=(d + 2, min(fin, d + 15)))


# -- La boucle de la fête, pendant qu'on traverse le quai ---------------------------------------------------------

VAGUE = ((0.0, 0.55), (0.80, 1.0), (1.0, 0.95))


def fete() -> Cadre:
    """Quatre-vingt-seize mesures : douze pas d'Oréa. Le jeu la lance sur un pas ; elle reste alors posée sur lui pour toujours."""
    m = Cadre('arrivee_fete', 'La fête des trois cents lanternes', TEMPO, ' | '.join((DANSE, DANSE, TENDRE, TENDRE, DANSE, DANSE)), mesure=3, notes='Le quai d’Oréa, le soir de la voile.')
    v = bande(m)
    tour(v, 1)
    tour(v, 17, {'F1': 1, 'V2': 1, 'F2': 1, 'Tv': 1})
    tour(v, 65, {'V1': 1, 'V2': 1, 'V3': 1, 'Tf': 1, 'Tv': 1}, force=1.08)
    tour(v, 81, {'F1': 1, 'F2': 0, 'appel': 1}, force=0.92)
    rythme(m, v, 1, 32, mains=0.0)
    rythme(m, v, 33, 32, cadre=0.40, caisse=0.40, luth=0.46, trou=False)
    rythme(m, v, 65, 16, mains=0.44, cadre=0.58, caisse=0.58, luth=0.54)
    rythme(m, v, 81, 16, cadre=0.44, caisse=0.44)
    serment_lent(m, v)
    lit(m)
    return m


def serment_lent(m: Cadre, v: dict[str, Pupitre]) -> None:
    """Au milieu de la fête, le serment en valeurs longues, sous l'accord qui change : chaque note y devient la quinte de ce qui la porte."""
    grave = 'D4:6 | | -:6 | | G4:6 | | E4:6_ | | A4:6_ | | C5:6 | | B4:6_ | | D5:6_ | |'.replace('| |', '|')
    celli = m.voix('violoncelle', 'violoncelle_seul', 'orchestre', 'chant', place=(1.0, 4.5), envoi=2)
    celli.chante(31, grave, 0.60, octave=-1, phrase=0.16)
    cors = m.voix('cors', 'cor', 'orchestre', 'reponse', effectif=2, justesse=5, envoi=2)
    cors.chante(47, grave, 0.52, octave=-1, phrase=0.12)
    choeur = m.voix('le quai fredonne', 'grand_choeur_ou', 'choeur', 'reponse', envoi=2)
    choeur.chante(47, grave, 0.56, octave=0, phrase=0.12)
    # Par-dessus, le violon et la flûte brodent, chacun son tour, sans jamais couvrir.
    v['violon'].chante(35, 'E4:1 G4:.5_ C5:.5_ E5:1_ | D5:1 C5:.5_ G4:.5_ E4:1_ | C5:1 A4:.5_ G4:.5_ E4:1_ | G4:1 A4:.5_ C5:.5_ A4:1_ | '
                           'A4:1 D5:.5_ E5:.5_ D5:1_ | A4:1 G4:1_ A4:1_ | G4:1 C5:.5_ D5:.5_ E5:1_ | D5:1 C5:1_ G4:1_ | '
                           'B4:1 D5:.5_ E5:.5_ D5:1_ | B4:1 G4:1_ E4:1_ | G4:1 C5:.5_ D5:.5_ E5:1_ | D5:1 C5:1_ G4:1_ | A4:1 G4:1_ E4:1_ | D4:2.5 -:.5 |', 0.44, phrase=0.16)
    v['flute'].chante(51, 'G5:1.5 E5:.5_ D5:.5_ C5:.5_ | E5:3_ | C5:1 E5:1_ G5:1_ | A5:2_ G5:1_ | A5:1.5 G5:.5_ E5:.5_ D5:.5_ | E5:1 D5:2_ | '
                          'G5:1.5 E5:.5_ D5:.5_ C5:.5_ | E5:1 G5:1_ C6:1_ | B5:2 G5:1_ | E5:1 G5:1_ B5:1_ | C6:1 B5:.5_ G5:.5_ E5:1_ | G5:1 E5:1_ D5:1_ | A5:1 G5:.5_ E5:.5_ D5:1_ | D5:2.5 -:.5 |', 0.46, phrase=0.16)


def lit(m: Cadre) -> None:
    """L'orchestre, derrière la bande : il gonfle vers chaque pas et se vide après. C'est le Titan qui le fait respirer."""
    b = m.voix('contrebasses', 'contrebasses', 'orchestre', 'basse', effectif=2)
    c = m.voix('violoncelles', 'violoncelles', 'orchestre', 'nappe', effectif=2)
    a = m.voix('altos', 'altos', 'orchestre', 'nappe', effectif=2)
    ciel = m.voix('violons, le ciel', 'violons', 'orchestre', 'lueur', effectif=2, envoi=2)
    for p in (b, c, a, ciel):
        points = []
        for k in range(12):
            d = 1 + 8 * k
            haut = 1.0 if 33 <= d < 65 else 0.82
            points += [(d, haut), (d + 2.5, 0.58 * haut), (d + 7.9, haut)]
        p.nuances(*points, (97, 0.82))
    m.nappe(b, 0.44, voix=1, centre=38, forme=SOUFFLET, haut=45)
    m.nappe(c, 0.38, voix=2, centre=52)
    m.nappe(a, 0.36, voix=2, centre=62)
    m.nappe(ciel, 0.34, voix=2, centre=76, mesures=(33, 64))
    h = m.voix('harpe', 'harpe', 'orchestre', 'lueur', envoi=2, justesse=2)
    m.arpege(h, '0 1 2 3 4 3', 0.42, pas=0.5, centre=43, mesures=(33, 64))


# -- La scène : la voile, les douze coups, le treizième ------------------------------------------------------------------------
# Une mesure vaut une seconde : la mesure 33 commence à l'instant 32, quand la toile claque.

GRILLE = ' | '.join((DANSE, DANSE, GRAND, 'D5 | D5 | C | C | Am7 | Am7 | Dsus4 | Dsus4 | C | C | G/B | G/B | G | Am7 | D5 | D5', DANSE, '- | - | - | -'))


def la_voile() -> Cadre:
    """De 0 à 80 : on attend, on hisse, la voile se remplit ; puis deux secondes à Vadrille, huit portraits, et toute la joie du quai qui monte vers un pas qui ne viendra pas."""
    m = Cadre('arrivee_voile', 'La voile', TEMPO, GRILLE, mesure=3, boucle=False, notes='La mesure 81 est le treizième coup. Rien de ce qui est écrit ne doit l’annoncer.')
    v = bande(m)
    les_cinq(m, v)
    la_foule(m, v)
    l_orchestre(m)
    le_choeur(m)
    return m


def les_cinq(m: Cadre, v: dict[str, Pupitre]) -> None:
    f, a, lu, cg, cc, gc = (v[k] for k in ('flute', 'violon', 'luth', 'cadre', 'bord', 'caisse'))
    jouer = lambda p, mes, bloc, facon, nuance, **k: p.chante(mes, AIR[bloc][facon], nuance, phrase=0.14, **k)
    # 0 à 8 : tout le monde attend qu'Oréa respire. Le luth seul, puis le violon, puis la flûte, à mi-voix.
    jouer(a, 3, 'V1', 0, 0.40); jouer(f, 5, 'F1', 0, 0.44); jouer(a, 7, 'V2', 0, 0.56)
    # 8 à 32 : trois tractions. La danse part avec la première.
    for mes, bloc, facon, nuance in ((9, 'F2', 0, 0.60), (13, 'Tf', 0, 0.62), (15, 'appel', 0, 0.62), (21, 'F1', 1, 0.62), (25, 'F2', 1, 0.64), (29, 'Tf', 1, 0.66), (31, 'appel', 1, 0.68)):
        jouer(f, mes, bloc, facon, nuance)
    for mes, bloc, facon, nuance in ((11, 'V3', 0, 0.62), (13, 'Tv', 0, 0.60), (19, 'V1', 1, 0.64), (23, 'V2', 1, 0.64), (27, 'V3', 1, 0.66), (29, 'Tv', 1, 0.66)):
        jouer(a, mes, bloc, facon, nuance)
    # 32 à 48 : la voile. Ils jouent pour trois cents lanternes.
    for p, suite in ((a, ((35, 'V1', 1), (39, 'V2', 1), (43, 'V3', 1), (45, 'Tv', 1))), (f, ((37, 'F1', 1), (41, 'F2', 1), (45, 'Tf', 1), (47, 'appel', 0)))):
        for mes, bloc, facon in suite:
            jouer(p, mes, bloc, facon, 0.74)
    # 48 à 56 : deux secondes, dit Vadrille. Ils jouent plus bas, et plus près.
    jouer(a, 51, 'V1', 0, 0.40); jouer(f, 53, 'F1', 0, 0.40); jouer(a, 55, 'V2', 0, 0.42)
    # 56 à 72 : huit portraits. Un geste par coup, et de l'air autour.
    jouer(f, 57, 'F2', 0, 0.42)
    a.chante(59, 'B4:.5> D5:.5_ E5:.5_ D5:.5_ B4:1_ | G4:.5> A4:.5_ B4:1.5> -:.5 |', 0.74, phrase=0.10)      # Tardemain, à lui tout seul
    jouer(f, 61, 'Tf', 0, 0.42); jouer(f, 63, 'appel', 0, 0.44); jouer(a, 67, 'V1', 0, 0.50); jouer(a, 71, 'V2', 0, 0.56)
    # 72 à 80 : tout le quai compte avec eux.
    jouer(f, 73, 'F2', 1, 0.66); jouer(a, 75, 'V3', 1, 0.70); jouer(f, 77, 'Tf', 1, 0.76); jouer(a, 77, 'Tv', 1, 0.74)
    f.chante(79, 'D5:.5> E5:.5_ D5:1> B4:.5 A4:.5_ |', 0.80, phrase=0.0)
    f.tient(80, 7.5, ['D5'], 0.86, forme=((0.0, 0.94), (0.42, 1.0), (1.0, 0.16)), options={'chute': (190.0, 1.25)})        # le souffle retombe une seconde et demie après le coup
    # Le violon court vers un ré qu'il n'atteindra pas. La note est coupée au milieu de l'archet.
    a.chante(79, 'D5:1> B4:.5 D5:.5_ B4:.5 A4:.5_ |', 0.74, phrase=0.0)
    coupe = m.voix('violon, le dernier trait', 'viele', 'violon', None, place=PLACE['violon'], salle='quai', placement=0.0, options={'relache': 0.006}, egal=a.egal)
    coupe.chante(80, 'D4:.5> E4:.5_ G4:.5_ A4:.5_ B4:.5_ C5:.5_ |', 0.80, phrase=0.0, forme=PLAT)

    # Le luth.
    m.arpege(lu, '0 - 2 - 3 -', 0.40, pas=0.5, centre=46, tenue=3.2, mesures=(1, 8), accent=6)
    lu.nuances((1, 0.95), (6, 1.0), (9, 1.1), (33, 1.2), (48, 1.15), (49, 0.95), (72, 1.0), (73, 1.1), (81, 1.35))
    m.arpege(lu, '0 - 2+3 - 2+3 - 0 2 3 4 3 2', 0.48, pas=0.5, centre=46, tenue=2.4, mesures=(9, 48), accent=6)
    m.arpege(lu, '0 - 2 - 3 2', 0.40, pas=0.5, centre=46, tenue=3.0, mesures=(49, 58), accent=6)
    lu.tient(59, 5.5, ['B2', 'G3', 'D4'], 0.42, forme=PLAT)                                               # il regarde l'autre jouer
    m.arpege(lu, '0 - 2 - 3 2', 0.40, pas=0.5, centre=46, tenue=3.0, mesures=(61, 64), accent=6)
    lu.tient(65, 5.5, ['D3', 'A3', 'D4'], 0.44, forme=PLAT)
    m.arpege(lu, '0 - 2 - 3 2', 0.40, pas=0.5, centre=46, tenue=3.0, mesures=(67, 68), accent=6)
    lu.tient(69, 3, ['C3', 'G3'], 0.36, forme=PLAT).tient(70, 3, ['E4'], 0.34, forme=PLAT)                # la cloche : il ne souligne rien
    m.arpege(lu, '0 - 2 - 3 2', 0.44, pas=0.5, centre=46, tenue=3.0, mesures=(71, 72), accent=6)
    m.arpege(lu, '0 - 2+3 - 2+3 - 0 2 3 4 3 2', 0.52, pas=0.5, centre=46, tenue=2.4, mesures=(73, 79), accent=6)
    plat = m.voix('luth, la main à plat', 'luth', 'luth', None, place=PLACE['luth'], salle='quai', placement=0.003, justesse=2, relache=0.02)
    plat.tient(80, 1.9, ['D3', 'A3', 'D4'], 0.66, forme=PLAT, vif=True).tient(80 + 2 / 3, 1.28, ['D3', 'A3', 'D4', 'A4'], 0.74, forme=PLAT, vif=True)    # étouffé à 80,09

    # Le tambour sur cadre, puis la grosse caisse.
    pouce, doigts = 'X..... | X...o. | X..... | X..o.. | X..... | X...o. | X..o.. | X.o.o.', '..x.x. | ..x.-x | ..x.x. | ..x.x- | ..x.x. | ..x.-x | ..x.x. | .-x-x-'
    cg.nuances((1, 0.5), (7, 0.6), (9, 1.0), (33, 1.25), (48, 1.15), (49, 0.62), (72, 0.75), (73, 1.0), (81, 1.35), (82, 1.35))
    cc.nuances((1, 0.5), (7, 0.55), (9, 1.0), (33, 1.25), (48, 1.15), (49, 0.62), (72, 0.75), (73, 1.0), (81, 1.35), (82, 1.35))
    m.tambour(cg, 'X..... | X.o.o.', 0.50, note='D3', mesures=(7, 8))
    m.tambour(cc, '..x.x. | .xxxxx', 0.44, note='A4', mesures=(7, 8))
    m.tambour(cg, pouce, 0.52, note='D3', mesures=(9, 48)); m.tambour(cc, doigts, 0.46, note='A4', mesures=(9, 48))
    m.tambour(cg, 'X..... | ...o..', 0.48, note='D3', mesures=(49, 58)); m.tambour(cg, 'X..... | ...o..', 0.48, note='D3', mesures=(61, 64))
    m.tambour(cg, 'X..... | ...o..', 0.48, note='D3', mesures=(67, 68)); m.tambour(cg, 'X.x.x. | X.x.xx', 0.50, note='D3', mesures=(71, 72))
    m.tambour(cg, pouce, 0.54, note='D3', mesures=(73, 80)); m.tambour(cc, doigts, 0.48, note='A4', mesures=(73, 80))
    trop = m.voix('deux coups de trop', 'cadre_grave', 'cadre', None, place=PLACE['cadre'], salle='quai', placement=0.0, egal=cg.egal)
    trop.tient(81 + 1 / 3, 1, ['D3'], 0.80, forme=PLAT, vif=True).tient(81 + 2 / 3, 1, ['D3'], 0.62, forme=PLAT, vif=True)    # il n'a pas vu
    gc.nuances((1, 1.0), (9, 1.0), (33, 1.3), (48, 1.2), (73, 1.0), (80, 1.4))
    m.tambour(gc, 'X | - | o | - | x | - | o | -', 0.50, note='C2', mesures=(9, 48))
    m.tambour(gc, 'X | - | x | - | X | - | X | x.X', 0.54, note='C2', mesures=(73, 80))                    # la mailloche est en l'air quand le coup tombe


def la_foule(m: Cadre, v: dict[str, Pupitre]) -> None:
    pieds, mains = v['pieds'], v['mains']
    for k, nuance in ((17, 0.60), (33, 0.72)):
        m.tambour(pieds, 'X.. | x..', nuance, mesures=(k, k + 1)); m.tambour(mains, '.xx | .xx', nuance - 0.06, mesures=(k, k + 1))
    m.tambour(mains, '.xx', 0.50, mesures=(41, 46))
    mains.nuances((1, 1.0), (72, 0.9), (75, 1.0), (80, 1.35)); m.tambour(mains, '.xx', 0.52, mesures=(75, 79)); m.tambour(mains, 'xxx', 0.60, mesures=(80, 80))
    m.tambour(pieds, 'X..', 0.58, mesures=(77, 80))


def l_orchestre(m: Cadre) -> None:
    """Personne ne le voit : c'est l'air du soir, et la marche. Il gonfle vers chaque pas, puis se vide."""
    cb = m.voix('contrebasses', 'contrebasses', 'orchestre', 'basse', effectif=2)
    vc = m.voix('violoncelles', 'violoncelles', 'orchestre', 'nappe', effectif=2)
    al = m.voix('altos', 'altos', 'orchestre', 'nappe', effectif=2)
    vagues = [(1, 0.50), (3, 0.40), (8.8, 0.66), (11, 0.50), (16.8, 0.74), (19, 0.58), (24.8, 0.84), (27, 0.70), (32.85, 1.10), (33, 1.25), (36, 1.15), (40.8, 1.30), (43, 1.20), (46, 1.20),
              (48.8, 0.80), (50, 0.36), (56.8, 0.40), (64.8, 0.34), (70, 0.30), (72.8, 0.56), (76, 0.80), (80, 1.20), (81, 1.35)]
    for p in (cb, vc, al):
        p.nuances(*vagues)
    m.nappe(cb, 0.58, voix=1, centre=38, haut=45, mesures=(1, 80)); m.nappe(vc, 0.52, voix=2, centre=52, mesures=(1, 80)); m.nappe(al, 0.50, voix=2, centre=62, mesures=(9, 80))
    # Le ciel s'ouvre : des violons qui tremblent, de plus en plus haut, jusqu'à la toile qui claque.
    tr = m.voix('violons qui tremblent', 'violons_trem', 'orchestre', 'lueur', effectif=2, envoi=1)
    tr.nuances((17, 0.5), (24, 0.7), (25, 0.7), (32.9, 1.3), (33, 0.0), (72, 0.0), (73, 0.45), (80, 1.25), (81, 1.35))
    m.nappe(tr, 0.56, voix=2, centre=74, mesures=(17, 24)); m.nappe(tr, 0.60, voix=2, centre=79, mesures=(25, 32)); m.nappe(tr, 0.60, voix=2, centre=76, mesures=(73, 76)); m.nappe(tr, 0.64, voix=2, centre=81, mesures=(77, 80))
    # Le serment, en valeurs longues, derrière la danse : chacune de ses notes dure deux mesures, et la deuxième manque.
    ligne = 'G4:6 | | E4:6_ | | A4:6_ | | C5:6_ | | B4:6_ | | D5:6_ | |'.replace('| |', '|')
    cors = m.voix('cors', 'cor', 'orchestre', 'reponse', effectif=3, justesse=5, envoi=2)
    cors.nuances((1, 0.9), (19, 0.9), (31, 1.05), (33, 1.2), (47, 1.2), (48.9, 0.7), (73, 0.8), (81, 1.35))
    cors.chante(15, 'D4:6 |', 0.48, octave=-1).chante(19, ligne, 0.58, octave=-1, phrase=0.16).tient(33, 6, ['D3', 'A3'], 0.72, forme=DESCEND, vif=True)
    cors.chante(35, ligne.replace('D5:6_ |', 'D5:12_ | | |').replace('| | |', '|'), 0.74, octave=-1, phrase=0.14)
    cors.chante(73, 'E4:6 | G4:6_ | D5:6_ |', 0.60, octave=-1, phrase=0.10).tient(79, 6, ['A3', 'D4'], 0.80, forme=MONTE)
    hauts = m.voix('violons', 'violons', 'orchestre', 'reponse', effectif=3, envoi=1)
    hauts.nuances((33, 1.0), (40, 1.1), (47, 1.15), (48.9, 0.5))
    hauts.chante(35, ligne.replace('D5:6_ |', 'D5:12_ | | |').replace('| | |', '|'), 0.74, octave=1, phrase=0.16)
    seconds = m.voix('violons, la voix du milieu', 'violons2', 'orchestre', 'nappe', effectif=2)
    seconds.nuances((33, 1.0), (47, 1.1), (48.9, 0.5)); m.nappe(seconds, 0.62, voix=2, centre=69, mesures=(33, 48))
    tb = m.voix('trombones', 'trombone', 'orchestre', 'nappe', effectif=2, envoi=1)
    tu = m.voix('tuba', 'tuba', 'orchestre', 'basse', envoi=1)
    tb.nuances((33, 1.1), (36, 0.85), (40.8, 1.05), (46, 1.0), (48.9, 0.5), (77, 0.6), (81, 1.3)); tu.nuances((33, 1.1), (36, 0.85), (40.8, 1.05), (46, 1.0), (48.9, 0.5), (77, 0.6), (81, 1.3))
    m.nappe(tb, 0.66, voix=2, centre=55, mesures=(33, 48)); m.nappe(tu, 0.62, voix=1, centre=38, haut=45, mesures=(33, 48)); m.nappe(tb, 0.60, voix=2, centre=57, mesures=(77, 80)); m.nappe(tu, 0.58, voix=1, centre=38, haut=45, mesures=(77, 80))
    ti = m.voix('timbales', 'timbales', 'orchestre', 'frappe', envoi=1)
    for mes, note, nuance in ((33, 'D3', 0.92), (35, 'G2', 0.66), (37, 'E3', 0.62), (39, 'A2', 0.66), (41, 'C3', 0.84), (43, 'B2', 0.62), (45, 'C3', 0.66), (47, 'B2', 0.60), (77, 'G2', 0.66), (78, 'A2', 0.70), (79, 'D3', 0.84)):
        ti.tient(mes, 3, [note], nuance, forme=PLAT, vif=True)
    ro = m.voix('timbales, roulement', 'timbales_roulement', 'orchestre', 'lueur', envoi=1)
    ro.tient(30, 8.7, ['A2'], 0.62, forme=((0.0, 0.15), (1.0, 1.0))).tient(79, 6, ['D3'], 0.70, forme=((0.0, 0.25), (1.0, 1.0)))
    gr = m.voix('grosse caisse de l’orchestre', 'grosse_caisse', 'orchestre', 'frappe', effectif=2, place=(-1.0, 14.0), envoi=2)
    gr.tient(33, 3, ['C2'], 0.95, forme=PLAT, vif=True).tient(41, 3, ['C2'], 0.72, forme=PLAT, vif=True)
    cy = m.voix('cymbale qui monte', 'cymbale_montee', 'orchestre', 'lueur', envoi=1)
    cy.tient(30.6, 7.1, ['C4'], 0.60, forme=MONTE).tient(78.6, 7.1, ['C4'], 0.62, forme=MONTE)
    ec = m.voix('cymbale', 'cymbale', 'orchestre', 'lueur', envoi=1)
    ec.tient(33, 9, ['C4'], 0.70, forme=PLAT, vif=True)
    h = m.voix('harpe', 'harpe', 'orchestre', 'lueur', envoi=2, justesse=2)
    h.nuances((17, 0.6), (25, 0.8), (33, 1.25), (47, 1.2), (49, 0.8), (57, 0.6), (73, 0.7), (81, 1.2))
    m.arpege(h, '0 1 2 3 4 5 6 5 4 3 2 1', 0.50, pas=0.25, centre=43, mesures=(25, 48), accent=12)
    m.arpege(h, '0 2 3 4 3 2', 0.40, pas=0.5, centre=43, mesures=(49, 56), accent=6); m.arpege(h, '0 1 2 3 4 5 6 5 4 3 2 1', 0.50, pas=0.25, centre=43, mesures=(73, 80), accent=12)


def le_choeur(m: Cadre) -> None:
    """Ceux qui tirent soufflent ensemble ; quand la voile se remplit, le quai entier chante le serment sans le savoir."""
    ho = m.voix('ceux qui tirent', 'hommes_ou', 'choeur', 'nappe', envoi=1)
    for mes, notes, nuance in ((9, ['G2', 'D3'], 0.56), (17, ['D3', 'A3'], 0.62), (25, ['G2', 'D3', 'G3'], 0.68)):
        ho.tient(mes, 15, notes, nuance, forme=((0.0, 0.35), (0.25, 1.0), (0.70, 0.85), (1.0, 0.10)))
    ou = m.voix('le quai fredonne', 'femmes_ou', 'choeur', 'reponse', envoi=2)
    ou.chante(19, 'G4:6 | E4:6_ | A4:6_ | C5:6_ | B4:6_ | D5:5.6_ -:.4 |', 0.56, phrase=0.16)
    a = m.voix('le quai chante', 'grand_choeur_a', 'choeur', 'chant', envoi=2)
    a.nuances((33, 1.0), (40, 1.05), (47, 1.1), (48.9, 0.55), (73, 0.7), (81, 1.3))
    a.tient(33, 6, ['D4', 'A4'], 0.74, forme=((0.0, 1.0), (0.3, 0.80), (1.0, 0.70)), vif=True)
    a.chante(35, 'G4:6 | E4:6_ | A4:6_ | C5:6_ | B4:6_ | D5:12_ |', 0.82, phrase=0.16)
    b = m.voix('le quai chante, plus bas', 'hommes', 'choeur', 'nappe', envoi=2)
    b.nuances((33, 1.0), (47, 1.1), (48.9, 0.55)); m.nappe(b, 0.72, voix=2, centre=55, mesures=(33, 48))
    o = m.voix('tout le quai', 'grand_choeur', 'choeur', 'nappe', envoi=2)
    o.nuances((75, 0.42), (77, 0.62), (80, 1.1), (81, 1.3)); m.nappe(o, 0.72, voix=4, centre=62, mesures=(75, 80))


def la_flute_seule() -> Cadre:
    """De 105 à 114 : le flûtiste reprend l'air, plus lentement. Il laisse deux fois la place de quelqu'un, sans savoir pourquoi, et s'arrête où l'air s'arrêtait."""
    m = Cadre('arrivee_flute', 'L’air, avec ses trous', 120, '- | - | - | - | - | - | -', mesure=3, boucle=False)
    f = m.voix('la flûte, seule', 'flute_vive', 'flute', 'chant', place=(-2.6, 7.5), salle='quai', envoi=2, options={'vibrato': (15.0, 4.8, 0.30), 'detache': 0.045}, egal=(('cloche', 900, 0.7, 2.0), ('plateau_haut', 6500, 0.7, -4.0)))
    f.chante(1, 'C6:1.5 B5:.5_ A5:.5 G5:.5_ | E5:1 G5:1 C6:1_ |', 0.44, phrase=0.16)
    f.chante(5, 'D5:1 E5:.5 D5:.5_ B4:.5 A4:.5_ |', 0.42, phrase=0.10)
    f.tient(6, 4.2, ['D5'], 0.42, forme=((0.0, 0.9), (0.35, 1.0), (1.0, 0.05)), options={'chute': (40.0, 0.9), 'relache': 0.3})
    return m


def le_titre() -> Cadre:
    """Sous « La Nuit immobile » : la note d'Oréa, tenue, sans rien au-dessus."""
    m = Cadre('arrivee_titre', 'La Nuit immobile', 60, '- | -', boucle=False, salle='nef')
    b = m.voix('contrebasses, une seule note', 'contrebasses', 'titre', 'basse', effectif=3, envoi=2)
    b.tient(1, 5.6, ['D2'], 0.34, forme=((0.0, 0.05), (0.45, 1.0), (1.0, 0.35)))
    c = m.voix('violoncelles, sa quinte', 'violoncelles', 'titre', 'nappe', effectif=2, envoi=2)
    c.tient(1.25, 4.6, ['D3', 'A3'], 0.24, forme=((0.0, 0.05), (0.5, 1.0), (1.0, 0.25)))
    return m


PAS_DOREA = tuple(range(0, 80, PAS))          # aucun à 80 : c'est le sujet
PISTES = {'flute': ('musique.flute', 'souffle'), 'violon': ('musique.violon',), 'luth': ('musique.luth',), 'tambour': ('musique.cadre',), 'grosse_caisse': ('musique.caisse',), 'mains': ('musique.foule',),
          'orchestre': ('musique.orchestre',), 'choeur': ('musique.choeur',), 'coups': ('coups',), 'dessous': ('dessous',), 'pas': ('pas',), 'titre': ('musique.titre',)}


def scene(processus: int = 4) -> Scene:
    """Deux minutes, d'un pas d'Oréa au titre."""
    rng = np.random.default_rng(80)
    s = Scene('arrivee', 'La voile, les douze coups, et le treizième', DUREE, traine=2.5)
    s.reglages = s.musique(la_voile(), 0.0, -19.0, processus=processus)
    # Deux secondes rien qu'à Tardemain ; et toute la joie du quai pour les derniers coups.
    s.geste('musique.violon', (0, 0), (57.9, 0), (58.1, 4.0), (59.9, 4.0), (60.2, 0))
    s.geste('musique', (0, 0), (74, 0), (78, 2.5), (TREIZIEME, 3.5), (TREIZIEME + 3, 3.5))
    s.geste('musique.flute', (0, 0), (79.85, 0), (80.05, 6.5), (82, 6.5), (83, 0)).geste('musique.cadre', (0, 0), (80.2, 0), (80.3, 3), (82, 3), (83, 0))    # on les entend s'arrêter
    for t in PAS_DOREA:
        s.poser('pas', le_pas_dorea(rng), t, -29.0, place=(-7.0, 12.0), envoi=2, fondus=(0.002, 0.6), note='le pied d’Oréa')
    for k, t in enumerate(COUPS, 1):
        cloche, dessous = un_coup(k, rng)
        s.poser('coups', cloche, t, -26.5 + 0.15 * k, place=(0.5, 9.0), envoi=1, fondus=(0.001, 0.8), note=f'coup {k}')
        s.poser('dessous', dessous, t, -29.0 + 0.55 * k, place=(0.0, 7.0), envoi=0, fondus=(0.001, 0.3), note=f'sous le coup {k}')
    cloche, dessous = le_treizieme(rng)
    s.poser('coups', cloche, TREIZIEME, -13.5, place=(0.0, 6.0), envoi=2, fondus=(0.001, 4.0), note='le treizième')
    s.poser('dessous', dessous, TREIZIEME, -14.0, place=(0.0, 5.0), envoi=1, fondus=(0.001, 1.0), note='sous le treizième')
    # Chaque coup se fait de la place ; l'orchestre et les voix n'ont pas de corps : ils cessent avec le monde.
    s.ceder('musique', 'coups', 4.0, -28.0)
    for bus in ('musique.orchestre', 'musique.choeur'):
        s.geste(bus, (0, 0), (31.84, 0), (31.93, -24), (31.985, -24), (32.0, 0))                          # un souffle retenu, et la toile claque
        s.geste(bus, (0, 0), (TREIZIEME - 0.01, 0), (TREIZIEME + 0.10, -18), (TREIZIEME + 0.40, -70))
    s.geste('musique.foule', (0, 0), (TREIZIEME, 0), (TREIZIEME + 0.25, -60))
    # Le silence. Puis un homme reprend son souffle.
    s.musique(la_flute_seule(), 105.0, -27.0, processus=processus)
    for t, n in ((104.35, -43.0), (110.35, -44.0)):
        s.prise('souffle', son('scenes/souffle_inspire_01.wav'), t, n, place=(-2.6, 7.5), salle='quai', fondus=(0.05, 0.15), egal=(('haut', 250, 0.7, 0), ('bas', 6000, 0.7, 0)), note='le flûtiste respire')
    s.musique(le_titre(), 116.0, -33.0, processus=processus)
    return s


# -- Les repères, pour la mise en scène et pour les gestes des musiciens -------------------------------------------------------------

def _silences(temps: list[tuple[float, float]], debut: float, fin: float, minimum: float = 0.9) -> list[list[float]]:
    """Là où l'instrument se tait assez longtemps pour qu'on voie le musicien respirer, boire ou regarder ailleurs."""
    sortie, t = [], debut
    for a, b in sorted(temps):
        if a - t >= minimum:
            sortie.append([round(t, 3), round(a, 3)])
        t = max(t, b)
    if fin - t >= minimum:
        sortie.append([round(t, 3), round(fin, 3)])
    return sortie


def _gestes(m: Cadre, decalage: float = 0.0, fin: float | None = None) -> dict:
    """Ce que font les mains, lu dans la partition : chaque coup, chaque archet, chaque souffle, en secondes."""
    fin = m.duree if fin is None else fin
    notes = lambda *noms: sorted((e for p in m.pupitres if p.nom in noms for e in p.evenements), key=lambda e: (e.debut, e.hauteur))
    t = lambda e: round(m.seconde(e.debut) + decalage, 3)
    coups = lambda *noms: sorted({(t(e), round(float(min(1.0, e.nuance)), 2)) for e in notes(*noms)})
    sortie = {}
    for cle, noms in (('flute', ('flûte', 'la flûte, seule')), ('violon', ('violon', 'violon, le dernier trait'))):
        ns = notes(*noms)
        if ns:
            sortie[cle] = {'notes': [[t(e), round(m.seconde(e.debut + e.duree) - m.seconde(e.debut), 3), e.hauteur, round(float(min(1.0, e.nuance)), 2), 'liee' if e.liee else 'detachee'] for e in ns],
                           'attaques': [t(e) for e in ns if not e.liee], 'silences': _silences([(t(e), t(e) + m.seconde(e.debut + e.duree) - m.seconde(e.debut)) for e in ns], decalage, fin)}
    for cle, noms in (('luth', ('luth', 'luth, la main à plat')), ('tambour_paume', ('tambour sur cadre, la paume', 'deux coups de trop')), ('tambour_doigts', ('tambour sur cadre, les doigts',)),
                      ('grosse_caisse', ('grosse caisse',)), ('pieds', ('la foule, des pieds',)), ('mains', ('la foule, des mains',))):
        c = coups(*noms)
        if c:
            sortie[cle] = {'coups': [list(x) for x in c]}
    return sortie


def reperes() -> dict:
    """Tout ce qu'il faut pour placer une image ou un geste sur cette musique. Les heures sont celles de la partition ; une main s'en écarte d'un centième de seconde au plus."""
    fete_, voile = fete(), la_voile()
    return {
        'schema_version': 1, 'unite': 'seconde',
        'fete': {'fichiers': 'arrivee_fete_*.wav', 'boucle_s': round(fete_.duree, 3), 'temps_par_minute': TEMPO, 'temps_par_mesure': 3, 'mesure_s': 1.0,
                 'depart': "sur un pas d'Oréa ; douze pas plus tard la boucle se referme, et elle reste posée sur sa marche",
                 'pas': list(range(0, 96, PAS)), 'trous': list(range(0, 96, 16)), 'motif_des_tambours_s': PAS, 'gestes': _gestes(fete_)},
        'scene': {'fichiers': 'arrivee_scene_*.wav', 'duree_s': DUREE, 'temps_par_minute': TEMPO, 'temps_par_mesure': 3, 'mesure_s': 1.0,
                  'pas': list(PAS_DOREA), 'pas_absent': TREIZIEME, 'tractions': [[8, 13], [16, 21], [24, 29]], 'la_toile_claque': 32.0, 'la_voile_est_pleine': 48.0,
                  'trous': [0, 16, 32, 48, 64, 80], 'coups': [*COUPS, TREIZIEME], 'violon_seul': [58.0, 60.0], 'joie_au_plus_haut': [78.0, 80.0],
                  'arrets': {'violon': 80.0, 'grosse_caisse': 80.0, 'luth': 80.09, 'tambour_coups_de_trop': [80.333, 80.667], 'flute': 81.5}, 'silence': [81.5, 104.3],
                  'flute_seule': [105.0, 114.1], 'trou_du_violon': [108.0, 111.0], 'titre': [116.0, 121.6],
                  'gestes': _gestes(voile, fin=TREIZIEME), 'gestes_flute_seule': _gestes(la_flute_seule(), 105.0, 114.1)},
    }
