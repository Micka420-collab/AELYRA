"""Le Quai des Marées, après la fête. Oréa ne marche plus, et la musique garde sa place au pas qui manque.

Le calme : l'air de la fête, deux fois plus lent, comme on s'en souvient. Les cordes gonflent toutes les huit secondes vers un pas
qui ne vient pas, et le premier temps qui suit reste vide. Le violon du quai a des trous : il laisse deux phrases à quelqu'un
d'autre, et s'arrête au milieu de la dernière. Au centre, un violoncelle chante le serment entier, pour lui seul.

La nuit, tout le monde est rentré. Une femme fredonne l'air à une fenêtre, et la harpe compte les lanternes.

Le passage : toutes les deux heures, une autre ville vient se poser au bout du Môle. Sa corne dit ré sur la mer. Un blanc. Le phare
répond sol. Le violon reconnaît l'air et va chercher les autres ; en seize secondes la fête du premier soir est revenue, de plus en
plus vite, puis l'orchestre et tout le quai avec elle. Et dans le trou de l'air, là où plus rien ne tombait, un pied tombe.
"""
from __future__ import annotations

import numpy as np

from ...moteur import rue  # noqa: F401  (déclare le quai, le tambour sur cadre, les mains et les planches)
from ...moteur.base import filtre, filtrer
from ...partition import DESCEND, MONTE, PLAT, Pupitre
from ...scene import Scene
from ..arrivee import AIR, GRAND, PLACE
from ..matiere import charger, charnu, le_pas, melanger, normer, son
from ..outils import Cadre
from . import Zone

VENUE = ((0.0, 0.10), (0.45, 1.0), (1.0, 0.75))
LIE = ((0.0, 0.80), (0.5, 1.0), (1.0, 0.85))
MEURT = ((0.0, 0.85), (0.25, 1.0), (1.0, 0.10))

GRILLE = """
    Dsus2 | Dsus2 | G | G | C | C | Am7 | Am7 | C9 | C | G/B | G/B | G | Am7 | Dsus2 | Dsus2 |
    Dsus2 | Dsus2 | C | C | Am7 | Am7 | G/B | G | C | C | Em7 | Em7 | Am7 | C9 | Dsus4 | D5 |
    Em7 | Em7 | C | C | G/B | G/B | Am7 | Am7 | C | C | G | G | Am7 | G/B | Dsus2 | Dsus2"""
PAS = 4                                          # mesures de deux secondes : la place d'un pas, toutes les huit secondes
VIDES = tuple((12 * k, 12 * k + 1) for k in range(12))      # le premier temps de chaque pas qui ne vient pas, en temps de la partition

VIOLON = dict(egal=(('cloche', 420, 0.8, 1.0), ('cloche', 2900, 0.9, -1.5)), options={'vibrato': (14.0, 5.0, 0.35)})
FLUTE = dict(egal=(('cloche', 900, 0.7, 2.0), ('cloche', 3200, 0.8, -1.5), ('plateau_haut', 7000, 0.7, -3.0)))


def respirer(p: Pupitre, bas: float = 0.62, *arcs: tuple[float, float]) -> Pupitre:
    """L'archet pousse vers le pas qui manque, puis lâche. `arcs` : la force générale, par mesure."""
    arcs = arcs or ((1, 1.0), (49, 1.0))
    force = lambda m: float(np.interp(m, [a for a, _ in arcs], [b for _, b in arcs]))
    points = []
    for k in range(12):
        d = 1 + PAS * k
        points += [(d, bas * force(d)), (d + 2.4, 0.86 * force(d + 2.4)), (d + 3.9, force(d + 3.9))]
    return p.nuances(*points) or p


def calme() -> Cadre:
    m = Cadre('orea_quai_calme', 'Le quai, après la fête', 90, GRILLE, mesure=3, notes='Quarante-huit mesures : douze pas d’Oréa, aucun ne tombe.')
    arc = ((1, 0.80), (16, 0.85), (20, 1.0), (30, 1.12), (33, 0.90), (44, 0.80), (49, 0.78))

    # -- Le fond : il respire au rythme d'une marche qui s'est arrêtée ---------------------------------------------------
    b = respirer(m.voix('contrebasses', 'contrebasses', 'fond', 'basse', effectif=2), 0.70, *arc)
    m.nappe(b, 0.40, voix=1, centre=38, forme=LIE, haut=45)
    c = respirer(m.voix('violoncelles', 'violoncelles', 'fond', 'nappe', effectif=2), 0.62, *arc)
    m.nappe(c, 0.40, voix=2, centre=52, forme=LIE)
    a = respirer(m.voix('altos', 'altos', 'fond', 'nappe', effectif=2), 0.58, *arc)
    m.nappe(a, 0.38, voix=2, centre=62, forme=LIE)
    v = respirer(m.voix('violons, le ciel', 'violons', 'fond', 'lueur', effectif=2, envoi=2), 0.55, *arc)
    v.tient(1.5, 7, ['A5', 'E6'], 0.28, forme=VENUE)
    m.nappe(v, 0.34, voix=2, centre=76, mesures=(19, 32), forme=LIE)
    h = m.voix('harpe', 'harpe', 'fond', 'marche', envoi=3, justesse=2)
    h.nuances((1, 0.9), (17, 1.0), (30, 1.1), (33, 0.9), (48, 0.8))
    for k, n in enumerate(('D2', 'A2', 'D3', 'E3', 'A3', 'E4')):       # après le vide, la lumière revient quand même
        h.tient(1 + (1 + 0.12 * k) / 3, 5, [n], 0.46 - 0.02 * k, forme=PLAT)
    m.arpege(h, '- - 0 - 2 - 3 - 4 - 3 -', 0.40, pas=0.5, centre=43, tenue=4.0, mesures=(3, 16), accent=6, silences=VIDES)
    m.arpege(h, '- - 0 2 3 4 5 - 4 - 3 -', 0.42, pas=0.5, centre=43, tenue=3.4, mesures=(17, 32), accent=6, silences=VIDES)
    m.arpege(h, '- - 0 - 2 - 3 - 4 - 3 -', 0.38, pas=0.5, centre=43, tenue=4.0, mesures=(33, 46), accent=6, silences=VIDES)
    ou = respirer(m.voix('hommes, bouche presque fermée', 'hommes_ou', 'fond', 'nappe', envoi=2), 0.60, *arc)
    m.nappe(ou, 0.46, voix=2, centre=52, mesures=(17, 34), forme=LIE)

    # -- La vie du quai : le luth cherche l'air, des doigts sur une peau ----------------------------------------------------
    lu = m.voix('luth', 'luth', 'vie', 'marche', place=PLACE['luth'], salle='quai', placement=0.010, justesse=2)
    lu.nuances((1, 0.9), (17, 0.75), (33, 1.0), (46, 0.85))
    m.arpege(lu, '- - 2+3 - 4 - 0 2 3 4 3 2', 0.44, pas=0.5, centre=46, tenue=2.6, mesures=(3, 16), accent=6, silences=VIDES)
    m.arpege(lu, '0 - 2 - 3 - 0 - 3 - 2 -', 0.38, pas=0.5, centre=46, tenue=3.2, mesures=(19, 32), accent=6, silences=VIDES)
    m.arpege(lu, '- - 2+3 - 4 - 0 2 3 4 3 2', 0.44, pas=0.5, centre=46, tenue=2.6, mesures=(33, 46), accent=6, silences=VIDES)
    pz = m.voix('violoncelles pincés', 'violoncelles_pizz', 'vie', 'basse', effectif=2, placement=0.012)
    m.basses(pz, '- | x.. | x.. | x..'.replace('-', '...'), 0.42, centre=43, mesures=(5, 16)); m.basses(pz, '... | x.. | x.. | x..', 0.40, centre=43, mesures=(33, 44))
    doigts = m.voix('tambour sur cadre, les doigts', 'cadre_clair', 'vie', 'lueur', place=PLACE['cadre'], salle='quai', placement=0.012)
    paume = m.voix('tambour sur cadre, la paume', 'cadre_grave', 'vie', 'marche', place=PLACE['cadre'], salle='quai', placement=0.010, egal=(('cloche', 95, 0.8, 4.0),))
    for debut, fin in ((5, 16), (33, 44)):
        m.tambour(doigts, '..-.-. | ..x.-. | ..-.-. | ..x.--', 0.34, note=55, mesures=(debut, fin))
        m.tambour(paume, '...... | x..... | ...... | x.....', 0.40, note=52, mesures=(debut, fin))

    # -- L'air : le violon demande, la flûte répond, et il reste des trous ------------------------------------------------
    vi = m.voix('violon du quai', 'viele', 'chant', 'chant', place=(1.5, 4.0), envoi=2, **VIOLON)
    fl = m.voix('flûte', 'flute_vive', 'chant', 'chant', place=(-1.6, 4.6), envoi=3, **FLUTE)
    vi.chante(3, 'G4:1.5 A4:.5_ B4:1_ | D5:2_ B4:1_ |', 0.50, phrase=0.16)
    fl.chante(5, 'E5:1.5 D5:.5_ C5:1_ | G5:2_ E5:1_ |', 0.48, phrase=0.16)
    vi.chante(7, 'A4:1.5 C5:.5_ B4:1_ | A4:2_ E4:1_ | G4:2.5_ -:.5 |', 0.50, phrase=0.16)
    fl.chante(9, '-:1 C6:1.5 B5:.5_ | G5:1_ E5:2_ |', 0.48, phrase=0.16)
    # Mesures 11 et 12 : la phrase du violon n'y est pas. Le luth garde l'accord ouvert, au cas où.
    fl.chante(13, 'D6:1.5 B5:1.5_ | A5:2_ G5:.5_ E5:.5_ | D5:1 E5:.5_ D5:.5_ A4:1_ | D5:2.5_ -:.5 |', 0.46, phrase=0.16)
    vi.chante(13, 'B4:1.5 G4:1.5_ | C5:2_ B4:.5_ G4:.5_ | A4:2.5_ -:.5 |', 0.42, phrase=0.16)
    ce = m.voix('violoncelle seul', 'violoncelle_seul', 'chant', 'chant', place=(0.6, 3.6), envoi=3)
    ce.nuances((17, 0.95), (24, 1.05), (29, 1.1), (32, 0.9))
    ce.chante(17, """D4:3 | -:3 | G4:3 | E4:2.5_ -:.5 | A4:3 | C5:3_ | B4:3_ | D5:2.5_ -:.5 |
                     E5:2 D5:1_ | C5:1_ G4:2_ | B4:2 G4:1_ | E4:2.5_ -:.5 | A4:1 C5:2_ | E5:2_ D5:1_ | G4:2 A4:1_ | D4:2.5_ -:.5 |""", 0.60, octave=-1, phrase=0.18)
    fl.chante(27, '-:1 B5:1 D6:1_ | B5:1_ G5:2_ | -:1 E5:1 G5:1_ | C6:1.5 B5:.5_ G5:1_ | A5:3_ |', 0.38, phrase=0.16)
    vi.chante(33, 'G4:1 B4:1_ E5:1_ | D5:2_ B4:1_ | C5:1.5 D5:.5_ E5:1_ | G5:2_ E5:1_ | D5:1.5 B4:.5_ G4:1_ | B4:2.5_ -:.5 |', 0.50, phrase=0.16)
    fl.chante(39, '-:1 A5:1 C6:1_ | B5:1 A5:1_ E5:1_ | G5:1.5 E5:.5_ C5:1_ | E5:1 G5:1_ C6:1_ | B5:2_ G5:1_ | D5:2.5_ -:.5 |', 0.44, phrase=0.16)
    vi.chante(45, 'A4:1 B4:.5_ C5:.5_ E5:1_ | D5:1 B4:.5_ D5:.5_ B4:.5_ -:.5 |', 0.46, phrase=0.06)     # il s'arrête au milieu du geste

    # -- La nuit : une fenêtre ---------------------------------------------------------------------------------------
    f = m.voix('une femme, à sa fenêtre', 'soliste_ou', 'nuit', 'chant', place=(-1.2, 7.0), envoi=3)
    f.chante(3, 'G4:2 B4:1_ | D5:2.5_ -:.5 | E5:2 D5:1_ | C5:2.5_ -:.5 | A4:1.5 C5:.5_ B4:1_ | A4:2.5_ -:.5 |', 0.48, phrase=0.18)
    f.chante(19, 'G4:3 | E4:2.5_ -:.5 | A4:3 | C5:2.5_ -:.5 | B4:3 | D5:2.5_ -:.5 | E5:2 D5:1_ | C5:1 G4:1.5_ -:.5 |', 0.50, phrase=0.18)
    f.chante(37, 'D5:2 B4:1_ | G4:2.5_ -:.5 | A4:2 C5:1_ | E5:2.5_ -:.5 | G4:2 C5:1_ | E5:1.5_ D5:1_ -:.5 | B4:2_ G4:1_ | D5:2.5_ -:.5 |', 0.46, phrase=0.18)
    hn = m.voix('harpe de nuit', 'harpe', 'nuit', 'reponse', place=(-5.0, 9.0), envoi=4, justesse=2)
    for mes, n in ((2.67, 'A4'), (8.67, 'E5'), (10, 'G4'), (11.33, 'D5'), (12, 'B4'), (14, 'C5'), (15.33, 'A4'), (18, 'E5'), (28, 'B4'), (29.33, 'E5'), (30, 'G5'), (32, 'A4'), (34, 'B4'), (35.33, 'G4'), (46, 'D5'), (47.33, 'A4'), (48, 'E4')):
        hn.tient(mes, 3, [n], 0.40, forme=PLAT)
    respirer(m.voix('femmes, le halo', 'femmes_ou', 'nuit', 'lueur', envoi=3), 0.5).accords(9, 'C9:3 | C:3 | G/B:6 | G:3 | Am7:3 | Dsus2:5.5', 0.38, voix=2, centre=67, forme=LIE)

    # -- L'ombre : quelque chose monte sur les planches --------------------------------------------------------------------
    m.nappe(m.voix("cors dans l'ombre", 'cor', 'ombre', 'nappe', justesse=5), 0.36, voix=2, centre=50, forme=((0.0, 0.20), (0.5, 1.0), (1.0, 0.20)))
    m.ostinato(m.voix("pouls de l'ombre", 'violoncelles_spic', 'ombre', 'marche', placement=0.006), 'x..x.x|x...x.', '0 0 1', 0.40, centre=43)
    m.tambour(m.voix('peau sourde', 'grande_peau', 'ombre', 'frappe', envoi=2), 'o..... | ...... | o..... | ....-.', 0.46)

    # Après la semaine 43, la note de Halmyre vient dans la place vide.
    hal = m.voix('la note de Halmyre', 'femmes_ou', 'tierce', 'reponse', envoi=3)
    for mes in (1, 17, 47):
        hal.tient(mes, 5, ['F#4'], 0.40, forme=VENUE)
    return m


# ---------------------------------------------------------------------------------------------------------------------
# Le passage. Trois trous dans l'air, trois pas : loin, près, ici.

LOIN, PRES, ICI = 9, 25, 41
GRILLE_PASSAGE = ('Dsus2 | Dsus2 | Dsus2 | Dsus2 | G/B | G/B | C | C:1 G/B:2 | D5 | D5 | '
                  'G | G | C | C | Am7 | Am7 | C | C | G/B | G/B | G | Am7 | D5 | D5 | '
                  + GRAND + ' | - | - | G/B | C9 | Am7 | G/B | Dsus2 | Dsus2')
TEMPO = [(1, 90), (10, 90), (13, 100), (23, 168), (25, 180), (40.95, 180), (41, 84), (43, 78), (46, 72), (49, 66)]
RETOUCHES = {'violon du quai': 1.5, 'flûte': 1.0, 'violon, la fin de l’air': 2.0, 'tout le quai chante': 1.0, 'violons': 2.5,
             'tuba': -5.0, 'cors': -2.0, 'altos': -1.5, 'contrebasses': 1.0, 'violoncelles, la course': -3.5, 'grosse caisse de l’orchestre': -1.5}
POSE = ((0.0, 0.92), (0.30, 1.0), (1.0, 0.72))
ENFLE = ((0.0, 0.50), (0.75, 1.0), (1.0, 1.05))


def une_ville_accoste() -> Cadre:
    m = Cadre('orea_quai_accoste', 'Une ville accoste', TEMPO, GRILLE_PASSAGE, mesure=3, boucle=False, sonie=-16.0, salle='nef')
    _le_soir(m)
    _la_bande(m)
    _l_orchestre(m)
    _le_choeur(m)
    _la_fin(m)
    return m


def _le_soir(m: Cadre) -> None:
    """Un accord large sous la corne, puis plus rien : le blanc du serment. Le phare répond et la lumière tourne."""
    for nom, instrument, notes, role in (('contrebasses, soir', 'contrebasses', ['D2'], 'basse'), ('violoncelles, soir', 'violoncelles', ['D3', 'A3'], 'nappe'),
                                         ('altos, soir', 'altos', ['D4', 'E4'], 'nappe'), ('violons, soir', 'violons', ['A5', 'E6'], 'lueur')):
        p = m.voix(nom, instrument, 'soir', role, effectif=2, envoi=1)
        p.nuances((1, 0.9), (5, 0.8), (9, 1.0), (11, 0.8), (25, 0.9))
        p.tient(1.35, 7, notes, 0.42, forme=((0.0, 0.05), (0.35, 1.0), (1.0, 0.06)))
        if role != 'lueur':
            p.accords(5, 'G/B:6 | C:3 | C:1 G/B:2 | D5:5', 0.42, voix=len(notes), centre={'contrebasses': 38, 'violoncelles': 52}.get(instrument, 62), forme=VENUE)
        else:
            p.accords(7, 'C:3 | C:1 G/B:2 | D5:5', 0.36, voix=2, centre=76, forme=VENUE)
    h = m.voix('harpe', 'harpe', 'soir', 'marche', envoi=2, justesse=2)
    for k, n in enumerate(('G2', 'D3', 'G3', 'B3', 'D4', 'G4')):
        h.tient(5 + k * 0.12 / 3, 5.2 if n == 'B3' else 7, [n], 0.48 - 0.02 * k, forme=PLAT)
    m.arpege(h, '0 2 3 4 3 2', 0.42, pas=0.5, centre=43, tenue=3.0, mesures=(7, 10), accent=6)
    m.arpege(h, '0 1 2 3 4 5 6 5 4 3 2 1', 0.48, pas=0.25, centre=43, mesures=(19, 40), accent=12, silences=((72, 75),))


def _la_bande(m: Cadre) -> None:
    """Le violon d'abord, puis tous ceux du premier soir, un par phrase : la fête revient en seize secondes."""
    vi = m.voix('violon du quai', 'viele', 'bande', 'chant', place=PLACE['violon'], salle='quai', egal=VIOLON['egal'])
    fl = m.voix('flûte', 'flute_vive', 'bande', 'chant', place=PLACE['flute'], salle='quai', **FLUTE)
    lu = m.voix('luth', 'luth', 'bande', 'marche', place=PLACE['luth'], salle='quai', placement=0.006, justesse=2)
    paume = m.voix('tambour sur cadre, la paume', 'cadre_grave', 'bande', 'marche', place=PLACE['cadre'], salle='quai', placement=0.006, egal=(('cloche', 95, 0.8, 4.0),))
    doigts = m.voix('tambour sur cadre, les doigts', 'cadre_clair', 'bande', 'lueur', place=PLACE['cadre'], salle='quai', placement=0.006)
    caisse = m.voix('grosse caisse de la bande', 'grosse_caisse', 'bande', 'frappe', place=PLACE['caisse'], salle='quai')
    pieds = m.voix('la foule, des pieds', 'planches', 'bande', 'frappe', place=PLACE['foule'], salle='quai', largeur=1.0)
    mains = m.voix('la foule, des mains', 'mains', 'bande', 'lueur', place=PLACE['foule'], salle='quai', largeur=1.0)
    for p in (vi, fl):
        p.nuances((7, 0.80), (11, 0.85), (20, 1.0), (25, 1.1), (39, 1.25), (41, 1.3))
    # Il entend les deux cornes et trouve la suite tout seul : mi, la, do, si, ré.
    vi.chante(7, 'E4:2 A4:1_ | C5:1 B4:2_ | D5:3_ |', 0.52, phrase=0.14)
    dire = lambda p, mes, bloc, facon, nuance: p.chante(mes, AIR[bloc][facon], nuance, phrase=0.13)
    for p, mes, bloc, facon, nuance in ((vi, 11, 'V1', 0, 0.52), (fl, 13, 'F1', 0, 0.54), (vi, 15, 'V2', 0, 0.58), (fl, 17, 'F2', 0, 0.60), (vi, 19, 'V3', 1, 0.64), (fl, 21, 'Tf', 1, 0.66), (vi, 21, 'Tv', 1, 0.66),
                                        (fl, 23, 'appel', 1, 0.70), (vi, 27, 'V1', 1, 0.74), (fl, 29, 'F1', 1, 0.74), (vi, 31, 'V2', 1, 0.74), (fl, 33, 'F2', 1, 0.76), (vi, 35, 'V3', 1, 0.76), (fl, 37, 'Tf', 1, 0.78),
                                        (vi, 37, 'Tv', 1, 0.78)):
        dire(p, mes, bloc, facon, nuance)
    for p, octave in ((vi, 0), (fl, 0)):
        p.chante(39, 'D5:.5> E5:.5_ D5:1> B4:.5 A4:.5_ | D5:1> E5:.5 G5:.5_ A5:.5 B5:.5_ |', 0.80, octave=octave, phrase=0.0)
    lu.nuances((9, 0.8), (11, 0.9), (25, 1.15), (41, 1.25))
    m.arpege(lu, '0 - 2 - 3 2', 0.42, pas=0.5, centre=46, tenue=3.0, mesures=(10, 14), accent=6)
    m.arpege(lu, '0 - 2+3 - 2+3 - 0 2 3 4 3 2', 0.50, pas=0.5, centre=46, tenue=2.4, mesures=(15, 40), accent=6)
    pouce, bord = 'X..... | X...o. | X..... | X..o.. | X..... | X...o. | X..o.. | X.o.o.', '..x.x. | ..x.-x | ..x.x. | ..x.x- | ..x.x. | ..x.-x | ..x.x. | .-x-x-'
    for p in (paume, doigts, caisse):
        p.nuances((15, 0.6), (19, 0.9), (25, 1.15), (41, 1.3))
    m.tambour(doigts, '..x.-.', 0.40, note=55, mesures=(15, 18)); m.tambour(doigts, bord, 0.48, note=55, mesures=(19, 40))
    m.tambour(paume, 'X.....', 0.46, note=52, mesures=(17, 18)); m.tambour(paume, pouce, 0.54, note=52, mesures=(19, 40))
    m.tambour(caisse, 'X | - | o | - | x | - | o | -', 0.50, note='C2', mesures=(19, 24)); m.tambour(caisse, 'X | - | o | - | x | - | o | -', 0.56, note='C2', mesures=(25, 40))
    m.tambour(mains, '.xx', 0.46, mesures=(21, 24)); m.tambour(pieds, 'X.. | x..', 0.68, mesures=(25, 26)); m.tambour(mains, '.xx', 0.56, mesures=(25, 39)); m.tambour(mains, 'xxx', 0.62, mesures=(40, 40))
    m.tambour(pieds, 'X..', 0.58, mesures=(37, 40))


def _l_orchestre(m: Cadre) -> None:
    """Il monte sous la bande sans qu'on le remarque, puis il est partout. Le serment passe aux cors, chaque note deux mesures."""
    vagues = ((11, 0.45), (18, 0.62), (24.9, 1.05), (25, 1.15), (28, 1.0), (32.9, 1.12), (33, 1.10), (40.95, 1.35), (41, 1.35))
    nappes = (('contrebasses', 'contrebasses', 'basse', 1, 38, 11), ('violoncelles', 'violoncelles', 'nappe', 2, 52, 11), ('altos', 'altos', 'nappe', 2, 62, 13), ('seconds violons', 'violons2', 'nappe', 2, 69, 17))
    for nom, instrument, role, voix, centre, debut in nappes:
        p = m.voix(nom, instrument, 'orchestre', role, effectif=2)
        p.nuances(*vagues)
        m.nappe(p, 0.56, voix=voix, centre=centre, mesures=(debut, 40), **({'haut': 45} if voix == 1 else {}))
    ligne = 'G4:6 | E4:6_ | A4:6_ | C5:6_ | B4:6_ | D5:6_ |'
    cors = m.voix('cors', 'cor', 'orchestre', 'reponse', effectif=3, justesse=5, envoi=2)
    cors.nuances((11, 0.75), (20, 0.9), (25, 1.15), (33, 1.15), (41, 1.35))
    cors.chante(13, 'E4:6 | A4:6_ | C5:6_ | B4:6_ |', 0.52, octave=-1, phrase=0.16).tient(25, 6, ['D3', 'A3'], 0.76, forme=DESCEND, vif=True)
    cors.chante(27, ligne, 0.78, octave=-1, phrase=0.14).tient(39, 6, ['G3', 'D4'], 0.86, forme=MONTE)
    hauts = m.voix('violons', 'violons', 'orchestre', 'reponse', effectif=3, envoi=1)
    hauts.nuances((25, 1.0), (33, 1.1), (41, 1.3))
    hauts.chante(27, ligne, 0.78, octave=1, phrase=0.16).tient(39, 6, ['B5', 'D6'], 0.80, forme=MONTE)
    tp = m.voix('trompettes', 'trompette', 'orchestre', 'reponse', effectif=2, justesse=5, envoi=3)
    tp.nuances((25, 1.0), (33, 1.0), (41, 1.3))
    tp.tient(25, 2.5, ['D5', 'A4'], 0.74, forme=DESCEND, vif=True).chante(33, 'C5:6 | B4:6_ | D5:6_ |', 0.72, phrase=0.14).tient(39, 6, ['G4', 'D5'], 0.84, forme=MONTE)
    tb = m.voix('trombones', 'trombone', 'orchestre', 'nappe', effectif=2, envoi=1)
    tu = m.voix('tuba', 'tuba', 'orchestre', 'basse', envoi=1)
    for p in (tb, tu):
        p.nuances((19, 0.5), (25, 1.15), (28, 0.90), (33, 1.05), (40.9, 1.35), (41, 1.35))
    m.nappe(tb, 0.62, voix=2, centre=55, mesures=(21, 40)); m.nappe(tu, 0.60, voix=1, centre=38, haut=45, mesures=(23, 40))
    ti = m.voix('timbales', 'timbales', 'orchestre', 'frappe', envoi=1)
    for mes, note, nuance in ((25, 'D3', 0.94), (27, 'G2', 0.66), (29, 'E3', 0.64), (31, 'A2', 0.66), (33, 'C3', 0.86), (35, 'B2', 0.66), (37, 'C3', 0.72), (39, 'B2', 0.78), (40, 'C3', 0.84)):
        ti.tient(mes, 3, [note], nuance, forme=PLAT, vif=True)
    ro = m.voix('timbales, roulement', 'timbales_roulement', 'orchestre', 'lueur', envoi=1)
    ro.tient(22, 8.7, ['A2'], 0.62, forme=((0.0, 0.12), (1.0, 1.0))).tient(39, 5.8, ['D3'], 0.72, forme=((0.0, 0.25), (1.0, 1.0)))
    gr = m.voix('grosse caisse de l’orchestre', 'grosse_caisse', 'orchestre', 'frappe', effectif=2, place=(-1.0, 14.0), envoi=2)
    gr.tient(25, 3, ['C2'], 0.95, forme=PLAT, vif=True).tient(33, 3, ['C2'], 0.76, forme=PLAT, vif=True)
    cy = m.voix('cymbale qui monte', 'cymbale_montee', 'orchestre', 'lueur', envoi=1)
    cy.tient(22.6, 7.1, ['C4'], 0.60, forme=MONTE)
    m.voix('cymbale', 'cymbale', 'orchestre', 'lueur', envoi=1).tient(25, 9, ['C4'], 0.72, forme=PLAT, vif=True)
    spic = m.voix('violoncelles, la course', 'violoncelles_spic', 'orchestre', 'marche', effectif=2, placement=0.008)
    spic.nuances((17, 0.55), (24, 1.0), (25, 1.0), (41, 1.2))
    m.ostinato(spic, 'x.xxx. | x.x.xx', '0 2 1 2 0 1', 0.50, centre=45, tenue=0.9, mesures=(17, 24)); m.ostinato(spic, 'X.xxx. | x.x.xx', '0 2 1 2 0 1', 0.56, centre=45, tenue=0.9, mesures=(25, 32))


def _le_choeur(m: Cadre) -> None:
    """Ceux qui courent vers le Môle chantent en courant."""
    ho = m.voix('ceux du quai, bouche fermée', 'hommes_ou', 'choeur', 'nappe', envoi=1)
    ho.nuances((15, 0.6), (24.9, 1.0), (25, 1.0))
    m.nappe(ho, 0.54, voix=2, centre=52, mesures=(15, 24))
    a = m.voix('tout le quai chante', 'grand_choeur_a', 'choeur', 'chant', envoi=2)
    a.nuances((25, 1.0), (33, 1.08), (41, 1.3))
    a.tient(25, 6, ['D4', 'A4'], 0.78, forme=((0.0, 1.0), (0.3, 0.80), (1.0, 0.70)), vif=True)
    a.chante(27, 'G4:6 | E4:6_ | A4:6_ | C5:6_ | B4:6_ | D5:6_ |', 0.84, phrase=0.16).tient(39, 5.9, ['G4', 'D5'], 0.90, forme=MONTE)
    b = m.voix('tout le quai, plus bas', 'hommes', 'choeur', 'nappe', envoi=2)
    b.nuances((25, 1.0), (33, 1.08), (41, 1.3))
    m.nappe(b, 0.74, voix=2, centre=55, mesures=(25, 40))


def _la_fin(m: Cadre) -> None:
    """La ville s'est posée. Le violon finit enfin l'air qu'il laissait ouvert."""
    vi = m.voix('violon, la fin de l’air', 'viele', 'fin', 'chant', place=PLACE['violon'], salle='quai', envoi=2, **VIOLON)
    vi.chante(44, '-:1 E5:1.5 D5:.5_ | C5:1_ A4:1_ C5:1_ | B4:1.5 G4:.5_ A4:1_ | D5:5_ -:1 |', 0.52, phrase=0.12)
    for nom, instrument, role, voix, centre, effectif in (('contrebasses, à la fin', 'contrebasses', 'basse', 1, 38, 2), ('violoncelles, à la fin', 'violoncelles', 'nappe', 2, 52, 2), ('altos, à la fin', 'altos', 'nappe', 2, 62, 2),
                                                           ('violons, à la fin', 'violons', 'lueur', 2, 76, 2), ('femmes, à la fin', 'femmes_ou', 'nappe', 2, 69, 1), ('hommes, à la fin', 'hommes_ou', 'nappe', 2, 52, 1)):
        p = m.voix(nom, instrument, 'fin', role, effectif=effectif, envoi=2)
        p.nuances((43, 0.45), (44.5, 1.0), (47, 0.95), (49, 0.7))
        p.accords(43, 'G/B:3 | C9:3 | Am7:3 | G/B:3', 0.44, voix=voix, centre=centre, forme=LIE).tient(47, 5.6, {1: ['D2'], 2: {38: ['D2'], 52: ['D3', 'A3'], 62: ['D4', 'E4'], 76: ['A5', 'D6'], 69: ['D4', 'A4']}.get(centre)}[voix], 0.42, forme=MEURT)
    h = m.voix('harpe, à la fin', 'harpe', 'fin', 'marche', envoi=3, justesse=2)
    for k, n in enumerate(('D2', 'A2', 'D3', 'A3', 'D4', 'E4', 'A4')):
        h.tient(47 + k * 0.13 / 3, 6, [n], 0.46 - 0.02 * k, forme=PLAT)


CORNE, PHARE, PRES_DU_BORD = ('originaux/betes/cornes/aporee_38137_43620__17092603092.mp3', 'originaux/betes/cornes/aporee_33206_38180__LPfoghorn.mp3', 'originaux/betes/cornes/bsd_806021.wav')


def une_ville_se_pose(rng: np.random.Generator) -> np.ndarray:
    """Le pied au bout du Môle : la roche, le fond de la mer qui cède, et un grondement qui s'en va sous l'eau (un vrai lac gelé qui se fend)."""
    fond = charnu(charger(son('effets/grave_04.wav'), vitesse=0.44), 1.6, 90)
    sous_l_eau = charger(son('scenes/masse_gemit_05.wav'), vitesse=0.55)
    roule = filtrer(charger('geant/tonnerre_roule.flac', vitesse=0.80), filtre('bas', 420, 0.7), filtre('haut', 34, 0.7))
    attaque = lambda x: x[max(0, int(np.argmax(np.abs(x).max(1) > 0.25 * np.abs(x).max())) - 240):]       # les trois chocs n'en font qu'un
    return normer(melanger(7.0, (0.0, 0.0, le_pas(rng)), (0.004, -1.5, attaque(fond)), (0.012, -3.0, attaque(sous_l_eau)), (0.25, -17.0, roule)))


def passage(processus: int = 2) -> Scene:
    """Une minute et quart : deux cornes, la fête qui revient, un pied, et un violon qui finit sa phrase."""
    rng = np.random.default_rng(41)
    m = une_ville_accoste()
    s = Scene('orea_quai_passage', 'Une ville accoste', m.seconde(47 * 3) + 2.0, traine=3.0)
    s.reglages = s.musique(m, 0.0, -17.0, processus=processus, gains=RETOUCHES)
    ici = lambda mesure: m.seconde((mesure - 1) * 3)
    s.resonner('musique.choeur', 'S3-Do_R12', -9.0)

    # La corne de l'autre ville, sur la mer : un ré. On arrive au milieu de son souffle.
    s.prise('corne', son(CORNE), 0.0, -24.0, depuis=86.2, duree=9.5, vitesse=1.0126, place=(7.0, 40.0), envoi=5, fondus=(0.35, 2.2), egal=(('haut', 120, 0.7, 0), ('bas', 3800, 0.7, 0)), note='corne de brume de Seahouses, sur la mer (david m)')
    # Un blanc, puis le phare d'Oréa : un sol. Les deux cornes viennent de dire le début du serment.
    s.prise('phare', son(PHARE), ici(5) - 0.15, -24.0, depuis=75.2, duree=5.6, vitesse=0.7825, place=(-9.0, 26.0), envoi=5, fondus=(0.10, 1.8), egal=(('haut', 200, 0.7, 0), ('bas', 3000, 0.7, 0)), note='corne de brume du cap Lizard (chase_lynn)')
    # Trois trous, trois pas. Le dernier est celui du monde : le jeu cale la pièce dessus.
    for mes, niveau, place in ((LOIN, -34.0, (9.0, 60.0)), (PRES, -24.0, (4.0, 24.0))):
        s.poser('pieds', le_pas(rng), ici(mes), niveau, place=place, envoi=5 if mes == LOIN else 3, fondus=(0.001, 1.0), egal=(('haut', 40, 0.7, 0), ('bas', 1600, 0.7, 0)), note='chute de roche ralentie (northern87)')
    s.geste('musique', (0.0, 0.0), (ici(PRES) - 0.09, 0.0), (ici(PRES) - 0.03, -40.0), (ici(PRES) - 0.005, 0.0), (ici(ICI) - 0.085, 0.0), (ici(ICI) - 0.03, -70.0), (ici(ICI) + 1.0, -70.0), (ici(ICI) + 1.4, 0.0))
    s.poser('pieds', une_ville_se_pose(rng), ici(ICI), -12.0, place=(0.0, 7.0), envoi=4, fondus=(0.001, 1.5), egal=(('haut', 32, 0.7, 0), ('bas', 1900, 0.7, 0)), note='roche, fond de la mer, glace d’un lac (enregistrements ralentis)')
    # Le quai répond : les planches, les mâts, puis l'eau que le pied a chassée.
    for dt, nom, niveau, x in ((0.34, 'port/S_Astra_Bois_Corde_02.wav', -33.0, -2.5), (0.95, 'port/S_Astra_Bois_Corde_06.wav', -35.0, 3.0), (1.70, 'effets/bois_tord_02.wav', -37.0, -4.0)):
        s.prise('quai', son(nom), ici(ICI) + dt, niveau, vitesse=0.72, place=(x, 5.0), envoi=3, egal=(('haut', 120, 0.7, 0), ('bas', 4200, 0.7, 0)), note='le quai de bois travaille')
    s.prise('quai', son('port/S_Astra_Greement.wav'), ici(ICI) + 0.5, -34.0, depuis=3.6, duree=4.0, place=(5.0, 9.0), envoi=3, fondus=(0.05, 2.2), egal=(('haut', 250, 0.7, 0), ('bas', 4500, 0.7, 0)), note='les drisses battent contre les mâts')
    s.prise('quai', son('port/S_Astra_Ressac_Quai.wav'), ici(ICI) + 0.55, -25.0, depuis=27.5, duree=6.0, vitesse=0.62, fondus=(0.4, 2.5), egal=(('haut', 60, 0.7, 0), ('bas', 3200, 0.7, 0)),
            gestes=((0.0, -26.0), (1.1, -4.0), (1.7, 0.0), (3.0, -5.0), (6.0, -14.0), (9.6, -34.0)), note='la mer, chassée par le pied, monte sur le quai')
    # Il est là : la corne, juste au-dessus de nous, une octave plus bas que celle de la mer.
    s.prise('geant', son(PRES_DU_BORD), ici(41.95), -20.5, depuis=6.1, duree=9.4, vitesse=0.5694, place=(1.0, 18.0), envoi=5, fondus=(0.9, 2.6), egal=(('haut', 45, 0.7, 0), ('bas', 1700, 0.7, 0)), note='corne d’un navire de la mer du Nord, ralentie (richwise)')
    # Des gens, pour de vrai : ils courent vers le Môle.
    s.prise('foule', son('ambiances/foule_marche_01.wav'), ici(42.6), -33.0, depuis=20.0, duree=s.duree - ici(42.6), fondus=(5.0, 5.0), egal=(('haut', 180, 0.7, 0), ('bas', 4200, 0.7, 0)), note='la foule d’un marché (RorySmith)')
    for bus in s.bus:
        grave = 42 if bus in ('musique.orchestre', 'pieds') else 34
        filtres = [filtre('haut', grave, 0.7), filtre('haut', grave, 0.7)]
        if bus.startswith('musique.'):
            filtres.append(filtre('plateau_haut', 2000, 0.7, 3.5))
        s.bus[bus] = filtrer(s.bus[bus], *filtres)
    return s


def pied() -> float:
    """L'instant du troisième pas, seul dans le trou de l'air. Le jeu lance la pièce pour que le dernier pas de la ville tombe là."""
    return une_ville_accoste().seconde((ICI - 1) * 3)


ZONE = Zone('orea_quai', 'Quai des Marées', ('orea_quay',), calme, passage, pied, (une_ville_accoste,),
            couches={'soir': ('musique.soir', 'musique.fin'), 'bande': ('musique.bande',), 'orchestre': ('musique.orchestre',), 'choeur': ('musique.choeur',),
                     'monde': ('corne', 'phare', 'foule', 'quai'), 'geant': ('pieds', 'geant')},
            fin=dict(naissance=0.05, extinction=3.0, force=0.30),
            bete='la corne d’une ville sur la mer', moment='une ville vient se poser au bout du Môle, et la fête revient')
