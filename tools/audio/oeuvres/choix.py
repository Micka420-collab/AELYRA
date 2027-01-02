"""Le choix du héros : une seule musique, cinq façons de la jouer.

Cinq personnes attendent, debout, et le Titan marche dessous : une seconde par temps, deux mesures par pas, la même horloge que
la scène de l'arrivée, qui suit. Le fond tient la place. Chaque héros a sa couche : quand le joueur s'arrête sur lui, elle s'ouvre
et c'est le même serment, mais avec sa voix à lui.

Le Bretteur est un violon qui pare et qui répond. Le Brise-Strate dit l'air deux fois plus lentement, avec des trombones et des
carriers. Le Tisse-Écho est une flûte dont chaque note revient trois fois, de plus en plus pâle, sur des lames de bois. Le
Nécromancien est une voix d'homme à qui il manque des notes, et ce sont les oubliés qui les lui rendent, de très loin. L'Archer est
un cor de chasse sur des cordes au galop, et une vièle qui file au-dessus.

Les cinq couches vont ensemble : écrites l'une contre l'autre, elles font un canon où le même air passe à trois vitesses. C'est
la promesse du jeu, un groupe qui se répond. Au deuxième temps des mesures 1 et 17, tout le monde se tait : c'est le blanc.
"""
from __future__ import annotations

import numpy as np

from ..moteur.base import SR
from ..moteur.mesure import sonie_courte
from ..partition import PLAT
from ..produire import gain_au_plus_fort
from ..scene import Scene
from ..theorie import accord, hauteur
from .matiere import le_pas, son
from .outils import Cadre

HEROS = ('blade', 'axe', 'staff', 'necromancer', 'bow')
NOMS = {'blade': 'Bretteur des Plis', 'axe': 'Brise-Strate', 'staff': 'Tisse-Écho', 'necromancer': 'Nécromancien des Noms', 'bow': 'Archer des Courants'}
MESURES = 24
BLANCS = ((1.0, 2.0), (65.0, 66.0))                          # le deuxième temps des mesures 1 et 17
GRILLE = """
    Dsus2 | Am7:2 G/B:2 | C:2 Am7:2 | Em7:2 G:2 | C:2 G/B:2 | Am7:2 C:2 | G:2 Em7:2 | Dsus4:2 Dsus2:2 |
    Em7 | C:2 G:2 | Am7:2 Em7:2 | C:2 Dsus4:2 | G:2 G/B:2 | C:2 Am7:2 | Em7:2 C:2 | G/B:2 Asus4:2 |
    Dsus2 | Am7:2 G/B:2 | C:2 Am7:2 | Em7:2 G:2 | C:2 G:2 | Am7:2 Asus4:2 | Dsus2 | Dsus2"""

VENUE = ((0.0, 0.10), (0.45, 1.0), (1.0, 0.70))
POSE = ((0.0, 0.92), (0.30, 1.0), (1.0, 0.72))
MEURT = ((0.0, 0.85), (0.20, 1.0), (1.0, 0.10))


def _cycle(blanc: str, *autres: str, fin: str = '') -> str:
    """Un motif de seize mesures dont la première garde le blanc ; `fin` remplace la mesure 24, où l'on reprend son souffle."""
    m = [blanc] + [autres[k % len(autres)] for k in range(15)]
    m = [m[k % 16] for k in range(MESURES)]
    if fin:
        m[-1] = fin
    return ' | '.join(m)


def fond(m: Cadre) -> None:
    """Ce qui reste quand on ne regarde personne : des cordes, des hommes très bas, et un piano qui compte les pas."""
    b = m.voix('contrebasses', 'contrebasses', 'fond', 'basse', effectif=2)
    b.nuances((1, 0.9), (9, 0.95), (13, 1.05), (16, 1.0), (17, 1.0), (23, 0.8))
    m.nappe(b, 0.42, voix=1, centre=38, mesures=(1, 22), forme=VENUE, haut=45)
    b.tient(23, 8, ['D2'], 0.40, forme=MEURT)
    c = m.voix('violoncelles', 'violoncelles', 'fond', 'nappe', effectif=2)
    c.nuances((1, 0.85), (9, 0.95), (13, 1.1), (16, 1.0), (17, 0.95), (23, 0.8))
    m.nappe(c, 0.40, voix=2, centre=51, mesures=(1, 22), forme=VENUE)
    c.tient(23, 8, ['D3', 'A3'], 0.38, forme=MEURT)
    a = m.voix('altos', 'altos', 'fond', 'nappe', effectif=2)
    a.nuances((1, 0.8), (9, 0.95), (13, 1.15), (16, 1.0), (17, 0.9), (23, 0.75))
    m.nappe(a, 0.38, voix=2, centre=62, mesures=(1, 22), forme=VENUE)
    a.tient(23, 7.5, ['D4', 'E4'], 0.34, forme=MEURT)
    ciel = m.voix('violons, le ciel', 'violons', 'fond', 'lueur', effectif=2, envoi=2)
    ciel.tient(1.5, 5.5, ['A5', 'E6'], 0.30, forme=VENUE).tient(17.5, 5.5, ['A5', 'E6'], 0.30, forme=VENUE)
    ciel.accords(9, 'Em7:4 | C:2 G:2 | Am7:2 Em7:2 | C:2 Dsus4:2 | G:2 G/B:2 | C:2 Am7:2 |', 0.32, voix=2, centre=76, forme=VENUE)
    ou = m.voix('hommes, bouche presque fermée', 'hommes_ou', 'fond', 'nappe', envoi=2)
    ou.nuances((1, 0.8), (9, 0.95), (14, 1.1), (17, 0.9))
    ou.tient(1.5, 5.5, ['D3', 'A3'], 0.44, forme=VENUE)
    ou.accords(9, 'Em7:4 | C:2 G:2 | Am7:2 Em7:2 | C:2 Dsus4:2 | G:2 G/B:2 | C:2 Am7:2 | Em7:2 C:2 | G/B:2 Asus4:2 |', 0.46, voix=2, centre=52, forme=VENUE)
    ou.tient(23, 7, ['D3', 'A3'], 0.42, forme=MEURT)
    p = m.voix('piano', 'piano', 'fond', 'reponse', envoi=3, justesse=1)
    for mes in (1, 5, 9, 13, 17, 21):
        p.tient(mes, 3.5, ['D3', 'D4'], 0.40, forme=PLAT)
    p.chante(1, '-:2 G4:1 E4:1 | A4:1 C5:1 B4:1 D5:1 |', 0.36)
    p.chante(17, '-:2 G4:1 E4:1 | A4:1 C5:1 B4:1 D5:1 |', 0.36)
    for mes, n in ((3.5, 'C5'), (4, 'B4'), (6, 'E5'), (7.5, 'B4'), (8, 'A4'), (10.5, 'D5'), (11, 'C5'), (12.5, 'A4'), (14.5, 'E5'), (15, 'B4'), (16, 'D5'), (16.5, 'E5'), (19, 'G4'), (20, 'B4'), (22.5, 'D5'), (23.5, 'E5'), (24, 'D5')):
        h = hauteur(n)
        p.tient(mes, m.tenir((mes - 1) * 4, 3, h), [h], 0.34, forme=PLAT)
    m.tambour(m.voix('le pas', 'grande_peau', 'fond', 'frappe', envoi=3), '..o..... | ........', 0.34, mesures=(1, 24))


def bretteur(m: Cadre) -> None:
    """Il lit le coup, le détourne, répond : deux archets face à face, et des mains qui comptent trois, trois, deux."""
    v = m.voix('le Bretteur, violon', 'violon_seul', 'blade', 'chant', place=(-1.6, 3.6), envoi=2, justesse=3)
    v.nuances((1, 0.95), (4, 1.0), (9, 0.95), (12, 1.1), (14, 1.15), (17, 1.0), (20, 1.1), (23, 0.9))
    v.chante(1, """D5:1> -:1 G5:.75 A5:.25_ E5:1_ | A5:.75 B5:.25_ C6:.75 A5:.25_ B5:.5 G5:.5_ D6:1_ | E6:.75> D6:.25_ C6:.5 B5:.25_ A5:.25_ C6:1_ A5:.5 G5:.5_ |
        B5:1.5> G5:.25 A5:.25_ B5:.5 D6:.5_ G5:1_ | E5:.5> G5:.5_ C6:1_ B5:.5 A5:.25_ G5:.25_ D5:1_ | C5:.5 E5:.5_ A5:1_ G5:.5 E5:.5_ C5:1_ |
        B4:.5 D5:.5_ G5:1_ E5:.75 G5:.25_ B5:1_ | A5:2_ G5:.5 E5:.5_ D5:1_ |""", 0.66, phrase=0.05)
    v.chante(9, """E5:.5> B4:.5_ E5:.5 G5:.5_ B5:1.5_ A5:.25 G5:.25_ | G5:.5> E5:.5_ G5:.5 C6:.5_ D6:1_ B5:1_ | A5:.5> E5:.5_ A5:.5 C6:.5_ E6:1_ D6:.5 B5:.5_ |
        C6:.5> G5:.5_ C6:.5 E6:.5_ G6:1_ D6:1_ | B5:.25> C6:.25_ D6:.5_ G6:1_ D6:.25 C6:.25_ B5:.5_ G5:1_ | E6:1> C6:.5 G5:.5_ A5:.5 C6:.5_ E6:1_ |
        B5:1 G5:1_ E5:1 G5:1_ | D6:1.5> B5:.5_ A5:2_ |""", 0.70, phrase=0.05)
    v.chante(17, """D4:1> -:1 G4:.75 A4:.25_ E4:1_ | A4:.75 B4:.25_ C5:.75 A4:.25_ B4:.5 G4:.5_ D5:1_ | E5:.75> D5:.25_ C5:.5 D5:.25_ E5:.25_ A5:1_ G5:.5 E5:.5_ |
        G5:1.5> E5:.25 G5:.25_ B5:1_ D6:1_ | E6:1> D6:.5 C6:.5_ B5:.5 D6:.5_ G5:1_ | A5:.5 C6:.5_ E6:1_ D6:.5 E6:.5_ A5:1_ | A5:.5 E5:.5_ D5:3_ | -:3 A4:.5 C5:.5_ |""", 0.72, phrase=0.05)
    r = m.voix('la riposte, alto', 'viele', 'blade', 'reponse', place=(2.2, 4.4), envoi=2)
    r.chante(3, """-:3 C5:.5 E5:.5_ | G5:.5 E5:.5_ B4:.5_ -:1.5 D5:.5 G5:.5_ | -:2 G4:.5 B4:.5_ D5:1_ | -:2 E4:.5 G4:.5_ C5:1_ | -:2 G4:.5 B4:.5_ E5:1_ | D5:1 E5:.5 G5:.5_ E5:1_ D5:1_ |
        -:2 E4:.5 G4:.5_ B4:1_ | -:2 G4:.5 B4:.5_ D5:1_ | -:2 G4:.5 B4:.5_ E5:1_ | -:2 A4:.5 D5:.5_ G5:1_ | D5:1> B4:.5 G4:.5_ B4:.5 D5:.5_ G5:1_ | G5:1 E5:1_ C5:.5 E5:.5_ A5:1_ |
        G5:1 E5:1_ G4:1 C5:1_ | B4:1 D5:1_ E5:1 D5:1_ |""", 0.56, phrase=0.05)
    r.chante(18, 'E5:1 A5:1_ G5:1 B5:1_ | C5:.5 E5:.5_ G5:1_ E5:1 C5:1_ | B4:1 E5:1_ D5:1 G5:1_ | C5:1 E5:1_ G5:1 D5:1_ | E5:1 C5:1_ D5:1 E5:1_ | D5:2_ A4:2_ |', 0.56, phrase=0.05)
    m.ostinato(m.voix('violoncelles pincés', 'violoncelles_pizz', 'blade', 'marche', envoi=2), _cycle('X...........x.x.', 'X..x..x.X..x..x.', fin='X...............'), '0 2 3 1 2 3', 0.50, centre=43)
    m.ostinato(m.voix('altos pincés', 'altos_pizz', 'blade', 'marche', envoi=2), _cycle('..........x..x..', '..x..x..x..x.xx.', fin='..x.............'), '2 3 4 3 2 4 3', 0.44, centre=50)
    m.tambour(m.voix('des mains', 'mains', 'blade', 'frappe', envoi=2, place=(1.4, 5.0)), _cycle('............x...', '....x.......x.x.', '....x.......x...', fin='................'), 0.50)


def brise_strate(m: Cadre) -> None:
    """L'air deux fois plus lent, et tout le poids au premier temps : on ouvre la montagne à la masse et au coin."""
    LENT = 'D3:2> -:2 | G3:2> E3:2_ | A3:2> C4:2_ | B3:2> D4:2_ |'
    t = m.voix('le Brise-Strate, trombones', 'trombone', 'axe', 'chant', effectif=3, justesse=6, envoi=2)
    t.nuances((1, 1.0), (5, 0.95), (9, 0.9), (13, 1.05), (17, 1.1), (21, 1.0), (23, 0.85))
    t.chante(1, LENT + 'E3:1> G3:1 D3:2 | C3:1> E3:1 G3:2 | D3:1> G3:1 B3:2 | A3:3> -:1 | E3:2> -:1 G3:1 | C3:2> D3:2 | A2:2> E3:2 | G3:2> A3:2 | B3:2> D4:2_ | C4:2> A3:2_ | G3:2> E3:2_ | D3:2> E3:2_ |', 0.74, phrase=0.05)
    t.chante(17, LENT + 'E3:2> D3:2_ | C3:2 D3:2_ | D3:4_ | -:4 |', 0.78, phrase=0.05)
    h = m.voix('les carriers', 'hommes', 'axe', 'reponse', envoi=3)
    h.nuances((1, 0.9), (9, 0.85), (13, 1.05), (17, 1.1), (23, 0.8))
    h.chante(1, LENT + 'G3:2> G3:2_ | E3:2> G3:2_ | G3:2> B3:2_ | A3:3> -:1 | B3:3> -:1 | G3:2> B3:2_ | C4:2> B3:2_ | C4:2> D4:2_ | D4:2> B3:2_ | C4:2> A3:2_ | B3:2> G3:2_ | G3:2> A3:2_ |', 0.64, phrase=0.08)
    h.chante(17, LENT + 'G3:2> B3:2_ | A3:2 A3:2_ | A3:3_ -:1 | -:4 |', 0.68, phrase=0.08)
    m.basses(m.voix('tuba', 'tuba', 'axe', 'basse', envoi=2), 'X.x.', 0.60, centre=36, mesures=(2, 16))
    m.basses(m.voix('tuba, au retour', 'tuba', 'axe', 'basse', envoi=2), 'X.x.', 0.62, centre=36, mesures=(18, 22))
    for nom, mes in (('tuba', 1), ('tuba, au retour', 17)):
        next(p for p in m.pupitres if p.nom == nom).tient(mes, 1, ['D2'], 0.72, forme=PLAT)
    m.ostinato(m.voix('violoncelles, la corde qui tire', 'violoncelles_spic', 'axe', 'marche', effectif=2), _cycle('X...........x.x.', 'X...x.x.X...x.xx', fin='X...............'), '0 0 1 0 0 1 2', 0.52, centre=38)
    m.tambour(m.voix('la masse', 'grande_peau', 'axe', 'frappe', envoi=2), _cycle('X...........x...', 'X.......x.......', 'X.......x.....o.', fin='X...............'), 0.74)
    m.tambour(m.voix('la masse, le bois', 'taiko', 'axe', 'frappe', envoi=2), _cycle('X...............', 'X.......x.....o.', fin='................'), 0.62, note='D3')
    m.tambour(m.voix('le coin', 'planches', 'axe', 'frappe', envoi=3, place=(3.0, 8.0)), _cycle('................', '........X.......', '........X...x...', fin='........x.......'), 0.60)


def tisse_echo(m: Cadre) -> None:
    """Une flûte qui soigne : chaque note lui revient trois fois, de plus en plus pâle, d'un côté puis de l'autre."""
    f = m.voix('le Tisse-Écho, flûte', 'flute', 'staff', 'chant', place=(-0.6, 5.0), envoi=3, justesse=2)
    f.nuances((1, 0.9), (9, 1.0), (13, 1.1), (16, 0.95), (17, 0.95), (19, 1.05), (23, 0.85))
    f.chante(1, """D5:1 -:1 G5:1 E5:1_ | A5:1 C6:1_ B5:1 D6:1_ | D6:.5 C6:.5_ G5:1.5_ -:.5 A5:.5 C6:.5_ | B5:2_ -:1 G5:.5 A5:.5_ | G5:1 E5:1_ D5:1.5_ -:.5 | C5:.5 E5:.5_ A5:1_ G5:1.5_ -:.5 |
        B5:1 A5:.5 G5:.5_ E5:1.5_ -:.5 | G5:.5 A5:.5_ D5:2_ -:1 | B5:2 G5:.5 A5:.5_ B5:1_ | C6:1.5 B5:.5_ D6:1_ -:1 | E6:1.5 C6:.5_ B5:1_ -:1 | G5:.5 C6:.5_ E6:1_ D6:1.5_ -:.5 |
        D6:.5 B5:.5_ G5:1_ B5:.5 D6:.5_ G6:1_ | E6:1 C6:1_ A5:1 C6:1_ | B5:2_ G5:1 E5:1_ | D5:1 G5:1_ A5:1.5_ -:.5 |""", 0.56, phrase=0.12)
    f.chante(17, 'D5:1 -:1 G5:1 E5:1_ | A5:1 C6:1_ B5:1 D6:1_ | E6:2_ C6:1 A5:1_ | B5:1 G5:1_ D6:1.5_ -:.5 | G5:1 C6:1_ B5:1.5_ -:.5 | A5:1 E5:1_ D5:1.5 E5:.5_ | D5:3_ -:1 | -:4 |', 0.56, phrase=0.12)
    lames = [m.voix(f'lames sonores, {k} écho', 'marimba', 'staff', 'reponse', place=(x, 7.0 + 3 * i), envoi=2 + 1.5 * i, justesse=2) for i, (k, x) in enumerate((('premier', 3.4), ('deuxième', -3.6), ('troisième', 1.2)))]
    for e in list(f.evenements):
        for i, p in enumerate(lames):
            t = e.debut + 0.5 * (i + 1)
            s = m._accord_a(t % (MESURES * 4))
            if t < MESURES * 4 and not any(a - 0.01 <= t < b for a, b in BLANCS) and e.hauteur % 12 in accord(s)[0]:
                p.tient(t / 4 + 1, m.tenir(t, 1.5, e.hauteur), [e.hauteur], 0.58 - 0.12 * i, forme=PLAT)
    h = m.voix('harpe', 'harpe', 'staff', 'marche', envoi=2, justesse=2)
    h.nuances((1, 0.9), (9, 1.0), (14, 1.1), (17, 0.95), (23, 0.8))
    m.arpege(h, '0 2 3 4 5 4 3 2', 0.46, pas=0.5, centre=43, mesures=(1, 23), silences=BLANCS)
    h.tient(24, 4, ['D2', 'A2', 'E3', 'A3'], 0.38, forme=PLAT)
    femmes = m.voix('femmes, le halo', 'femmes_ou', 'staff', 'nappe', envoi=3)
    femmes.nuances((2, 0.8), (9, 0.95), (14, 1.1), (18, 0.9), (23, 0.7))
    m.nappe(femmes, 0.42, voix=2, centre=67, mesures=(2, 16), forme=VENUE)
    m.nappe(femmes, 0.42, voix=2, centre=67, mesures=(18, 23), forme=VENUE)
    verre = m.voix('verre', 'verre', 'staff', 'lueur', envoi=4)
    for mes, n in ((1.5, ['A5', 'D6']), (9, ['E5', 'B5']), (13, ['D6']), (17.5, ['A5', 'D6'])):
        verre.tient(mes, 4, n, 0.36, options={'attaque': 1.6})


def necromancien(m: Cadre) -> None:
    """Il chante un nom auquel il manque des lettres. Celle qu'on a oubliée les lui rend, de l'autre côté."""
    h = m.voix('le Nécromancien', 'soliste_homme', 'necromancer', 'chant', place=(0.5, 4.5), envoi=3)
    h.nuances((1, 0.95), (9, 1.0), (14, 1.1), (17, 1.0), (19, 1.05), (23, 0.85))
    h.chante(1, """D3:1 -:1 G3:1 E3:1_ | A3:1 -:1 B3:1 -:1 | -:2 E3:1 A3:1_ | G3:2_ -:2 | E3:1 G3:1_ D3:1.5_ -:.5 | -:2 G3:1 E3:1_ | D3:1 G3:1_ B3:1.5_ -:.5 | A3:2_ -:2 |
        B3:2 G3:1 E3:1_ | G3:1.5_ -:.5 D4:1.5_ -:.5 | C4:1.5 A3:.5_ B3:1.5_ -:.5 | E3:1 G3:1_ A3:1.5_ -:.5 | -:4 | E4:2 C4:1 A3:1_ | B3:1.5_ -:.5 G3:1 E3:1_ | D3:2 E3:1.5_ -:.5 |""", 0.66, phrase=0.16)
    h.chante(17, 'D3:1 -:1 G3:1 E3:1_ | A3:1 -:1 B3:1 -:1 | -:2 C4:1 E4:1_ | D4:2_ -:2 | G3:1 E3:1_ D3:1.5_ -:.5 | C3:2 D3:1.5_ -:.5 | D3:3_ -:1 | -:4 |', 0.66, phrase=0.16)
    f = m.voix("celle qu'on a oubliée", 'soliste_ou', 'necromancer', 'reponse', place=(-2.6, 12.0), envoi=5)
    f.chante(2, '-:1 C5:1 -:1 D5:1 | E5:1.5_ -:2.5 | -:2 D5:1.5_ -:.5 | -:4 | E5:1.5_ -:2.5 | -:4 | -:2 A4:1.5_ -:.5 |', 0.52, phrase=0.14)
    f.chante(13, 'D5:1 G5:1_ D5:1 B4:1_ | C5:1.5_ -:2.5 | -:4 | -:2 A4:1.5_ -:.5 | -:4 | -:1 C5:1 -:1 D5:1 | E5:1.5_ -:2.5 | -:2 G5:1.5_ -:.5 | -:4 | -:4 | -:2 E5:1.5_ -:.5 | A4:2_ -:2 |', 0.52, phrase=0.14)
    c = m.voix('la Cloche des Noms', 'cloche_rouillee', 'necromancer', 'reponse', envoi=4, place=(3.0, 6.0))
    for mes, n in ((1, 'D3'), (5, 'G3'), (9, 'E3'), (13, 'D3'), (17, 'D3'), (21, 'A2')):
        c.tient(mes, 8, [n], 0.44, forme=PLAT)
    b = m.voix('contrebasses, la terre', 'contrebasses', 'necromancer', 'nappe', envoi=2)
    for debut, fin in ((1, 16), (17, 23)):
        m.basses(b, 'x', 0.40, centre=31, mesures=(debut, fin))
    # Un violoncelle, tout près : le seul qui n'ait rien oublié. Il parle quand la voix se tait.
    v = m.voix('violoncelle seul', 'violoncelle_seul', 'necromancer', 'reponse', envoi=3, place=(1.4, 3.6))
    v.nuances((2, 0.9), (9, 1.0), (13, 1.15), (17, 0.95), (20, 1.1), (23, 0.85))
    v.chante(2, '-:1 E3:1_ D3:1 G3:1_ | C3:2_ -:2 | -:2 B2:1 D3:1_ | G3:2_ -:1 B2:1 | C3:2_ -:2 | -:2 G2:1 B2:1_ | -:2 D3:1 A2:1_ | E3:2_ -:1 D3:1 | C3:2_ B2:2_ | A2:2_ G3:2_ | E3:2_ D3:1 A3:1_ | B3:2 D4:1 B3:1_ | G3:2_ E3:2_ | G3:2_ -:1 C4:1 | B3:2_ A3:2_ |', 0.56, phrase=0.14)
    v.chante(18, '-:1 E3:1_ D3:1 G3:1_ | C4:2_ A3:2_ | -:2 B3:1 D4:1_ | E4:2_ D4:2_ | C4:2_ A3:2_ | -:3 A3:1 | D3:3_ -:1 |', 0.58, phrase=0.14)
    m.tambour(m.voix('un cœur', 'grande_peau', 'necromancer', 'frappe', envoi=3), _cycle('................', 'o..-............', fin='................'), 0.44)


def archer(m: Cadre) -> None:
    """Il lit le vent : un cor de chasse qui tient la distance, des cordes pincées au galop, et une vièle qui part comme une flèche."""
    cor = m.voix("l'Archer, cor", 'cor', 'bow', 'chant', place=(-1.8, 6.5), envoi=3, justesse=2)
    cor.nuances((1, 0.9), (4, 1.0), (9, 0.95), (13, 1.15), (16, 0.95), (17, 1.0), (19, 1.1), (23, 0.8))
    cor.chante(1, """D4:1> -:1 G4:1 E4:1_ | A4:1.5 C5:.5_ B4:1 D5:1_ | E5:1.5 D5:.5_ C5:1 A4:1_ | B4:2.5_ -:.5 D4:.5 G4:.5_ | G4:1.5 E4:.5_ D4:2_ | E4:1 A4:1_ G4:1.5_ -:.5 | B4:1.5 A4:.5_ G4:1 E4:1_ | G4:1 A4:1_ D4:1.5_ -:.5 |
        E4:1 G4:1_ B4:2_ | C5:1.5 G4:.5_ D5:2_ | E5:1.5 C5:.5_ B4:1.5_ -:.5 | G4:1 C5:1_ D5:2_ | D5:1 B4:.5 D5:.5_ G5:2_ | E5:2 C5:1 A4:1_ | B4:2 G4:1 E4:1_ | D4:1 G4:1_ A4:1.5_ -:.5 |""", 0.62, phrase=0.10)
    cor.chante(17, 'D4:1> -:1 G4:1 E4:1_ | A4:1.5 C5:.5_ B4:1 D5:1_ | E5:2 C5:1 A4:1_ | G4:1 B4:1_ D5:2_ | E5:1.5 C5:.5_ B4:1 G4:1_ | A4:1 C5:1_ D5:1 A4:1_ | D4:3.5_ -:.5 | -:4 |', 0.64, phrase=0.10)
    v = m.voix('la flèche, vièle', 'viele', 'bow', 'reponse', place=(2.0, 5.0), envoi=3)
    v.chante(2, """-:3 D5:.25 E5:.25_ G5:.5_ | -:2 A5:1 E5:1_ | -:2.5 G5:.25 A5:.25_ B5:.5 D6:.5_ | C6:1_ -:1 B5:1 G5:1_ | -:3 E5:.25 G5:.25_ C6:.5_ | B5:1_ -:1 G5:1 B5:1_ | -:2.5 A5:.25 B5:.25_ D6:.5 E6:.5_ | D6:1.5_ -:2.5 |
        -:2 D5:.5 G5:.5_ B5:1_ | -:2.5 G5:.25 A5:.25_ B5:1_ | -:2 A5:.5 D6:.5_ E6:1_ | D6:1.5 B5:.5_ G5:1 D5:1_ | G5:1 E5:1_ A5:.5 C6:.5_ E6:1_ | D6:1 B5:1_ G5:1_ -:1 | -:2.5 A5:.25 B5:.25_ D6:.5 E6:.5_ |""", 0.52, phrase=0.05)
    v.chante(18, '-:3 D5:.25 E5:.25_ G5:.5_ | C6:1.5 B5:.5_ A5:1 E5:1_ | -:2 G5:.25 A5:.25_ B5:.5_ D6:1_ | C6:1 G5:1_ D6:1 B5:1_ | C6:1 E6:1_ D6:1 A5:1_ | A5:2_ -:2 | -:1.5 A5:.25 B5:.25_ D6:.5 E6:.5_ D6:1_ |', 0.54, phrase=0.05)
    bec = m.voix('flûte à bec, un oiseau', 'bec_vif', 'bow', 'reponse', place=(-1.8, 9.0), envoi=5)
    bec.chante(5, '-:2 B5:.25 D6:.25_ E6:.5_ D6:1_ |', 0.44).chante(13, '-:1 B5:.25 D6:.25_ E6:.5_ D6:1_ -:1 |', 0.46).chante(21, '-:2 B5:.25 D6:.25_ E6:.5_ D6:1_ |', 0.44)
    vent = m.voix('violons, le vent', 'violons_trem', 'bow', 'nappe', envoi=2)
    vent.nuances((2, 0.8), (4, 1.1), (6, 0.85), (8, 1.1), (9, 0.9), (13, 1.25), (16, 0.9), (18, 0.9), (20, 1.2), (23, 0.7))
    m.nappe(vent, 0.34, voix=2, centre=72, mesures=(2, 16), forme=VENUE)
    m.nappe(vent, 0.34, voix=2, centre=72, mesures=(18, 23), forme=VENUE)
    m.ostinato(m.voix('violoncelles au galop', 'violoncelles_spic', 'bow', 'marche', effectif=2, envoi=1), _cycle('X.............xx', 'X.xxX.xxX.xxX.xx', fin='X.xxX...........'), '1 2 3 2 4 3', 0.42, centre=45)
    m.ostinato(m.voix('contrebasses pincées', 'contrebasses_pizz', 'bow', 'basse', envoi=2), _cycle('X...............', 'X.......X.......', 'X.......X.....x.', fin='X...............'), '0 1', 0.50, centre=38)
    m.tambour(m.voix('un tambour à main', 'cadre_clair', 'bow', 'marche', envoi=3, place=(0.4, 7.0)), _cycle('..............xx', '..xx..xx..xx..xx', '..xx..x...xx..xx', fin='................'), 0.34)
    m.tambour(m.voix('un tambour à main, le creux', 'cadre_grave', 'bow', 'frappe', envoi=3, place=(0.4, 7.0)), _cycle('X...............', 'X.......x.......', fin='X...............'), 0.46)


def ecoles() -> Cadre:
    m = Cadre('choix_du_heros', 'Les cinq écoles', 60, GRILLE, notes='La sélection du personnage. Le même air, cinq fois autrement.')
    fond(m)
    for ecrire in (bretteur, brise_strate, tisse_echo, necromancien, archer):
        ecrire(m)
    m.voix('la note de Halmyre', 'femmes_ou', 'tierce', 'reponse', envoi=3).tient(1.5, 5, ['F#4'], 0.40, forme=VENUE).tient(17.5, 5, ['F#4'], 0.40, forme=VENUE).tient(23, 7, ['F#4'], 0.36, forme=MEURT)
    return m


# -- Le salut : deux ou trois secondes quand le regard du joueur s'arrête sur un héros ---------------------------------------
# Rien que ré, la, sol et mi : ces notes tombent justes sur tous les accords de la grille, donc à n'importe quel moment.

ENFLE = ((0.0, 0.50), (0.75, 1.0), (1.0, 1.05))


def _geste(heros: str) -> Cadre:
    m = Cadre(f'choix_{heros}_salut', f'Le salut, {heros}', 120, 'D5 | Dsus2 | Dsus2', boucle=False, salle='nef')
    if heros == 'blade':
        v = m.voix('violon', 'violon_seul', 'salut', 'chant', place=(-1.4, 4.2), envoi=4, justesse=3)
        v.chante(1, 'G4:.25 A4:.25_ D5:.25_ E5:.25_ A5:1.5>_ G5:.5_ A5:1_ | D5:2_ -:2 |', 0.80)
        m.voix('alto', 'viele', 'salut', 'reponse', place=(2.0, 4.4), envoi=4).chante(1, '-:1.5 D5:.25 E5:.25_ G5:1>_ E5:1_ | A4:2_ -:2 |', 0.72)
        for nom, instrument, notes, t, role in (('violons', 'violons', ['D5', 'A5'], 1.0, 'nappe'), ('violoncelles', 'violoncelles', ['D3', 'A3'], 1.0, 'nappe')):
            m.voix(nom, instrument, 'salut', role, effectif=2, envoi=3).tient(1 + t / 4, 4, notes, 0.62, forme=((0.0, 0.5), (0.2, 1.0), (1.0, 0.1)))
        m.voix('violoncelles pincés', 'violoncelles_pizz', 'salut', 'basse', envoi=2).tient(1, 1, ['D3'], 0.70, forme=PLAT, vif=True).tient(1.25, 2, ['D2', 'A2'], 0.74, forme=PLAT, vif=True)
        m.voix('des mains', 'mains', 'salut', 'frappe', envoi=3, place=(1.2, 4.0)).tient(1.25, 1, ['D2'], 0.60, forme=PLAT, vif=True)
    elif heros == 'axe':
        for nom, instrument, notes, effectif, role in (('trombones', 'trombone', ['D3', 'A3', 'D4'], 2, 'chant'), ('tuba', 'tuba', ['D2'], 1, 'basse'), ('les carriers', 'hommes', ['D3', 'A3'], 1, 'reponse')):
            m.voix(nom, instrument, 'salut', role, effectif=effectif, envoi=3).tient(1, 2.6, notes, 0.92, forme=POSE, vif=True)
        for nom, instrument, note in (('la masse', 'grande_peau', 'D2'), ('la masse, le bois', 'taiko', 'D3')):
            m.voix(nom, instrument, 'salut', 'frappe', effectif=2, envoi=3).tient(1, 3, [note], 0.98, forme=PLAT, vif=True)
    elif heros == 'staff':
        h = m.voix('harpe', 'harpe', 'salut', 'reponse', envoi=3, place=(-2.0, 4.0))
        for k, n in enumerate(('D3', 'A3', 'D4', 'E4', 'A4', 'D5')):
            h.tient(1 + k * 0.14 / 4, 6, [n], 0.66, forme=PLAT)
        m.voix('flûte', 'flute', 'salut', 'chant', place=(-0.4, 4.2), envoi=4, justesse=2).chante(1, '-:.5 D5:.5 A5:3_ | A5:1_ -:3 |', 0.70, phrase=0.10)
        for i, (x, t) in enumerate(((3.0, 1.0), (-3.2, 1.75), (0.8, 2.5), (-1.6, 3.25))):
            m.voix(f'écho {i + 1}', 'marimba', 'salut', 'reponse', place=(x, 6.0 + 3 * i), envoi=2 + i).tient(1 + t / 4, 2, ['A5', 'D6'], 0.66 - 0.11 * i, forme=PLAT)
        m.voix('verre', 'verre', 'salut', 'lueur', envoi=5).tient(1.1, 5, ['D6'], 0.40, options={'attaque': 0.5})
    elif heros == 'necromancer':
        m.voix('la Cloche des Noms', 'cloche_rouillee', 'salut', 'chant', envoi=4, place=(0.6, 4.0)).tient(1, 8, ['D3'], 0.66, forme=PLAT)
        m.voix('sa voix', 'soliste_homme', 'salut', 'reponse', envoi=4, place=(0.4, 3.6)).chante(1, '-:1 D3:2.5_ -:.5 |', 0.60)
        m.voix("celle qu'on a oubliée", 'soliste_ou', 'salut', 'reponse', envoi=6, place=(-2.6, 13.0)).chante(1, '-:3 A4:1 | A4:1.5_ -:2.5 |', 0.52, phrase=0.1)
        m.voix('contrebasses', 'contrebasses', 'salut', 'nappe', envoi=3).tient(1, 6, ['D2'], 0.50, forme=MEURT)
        m.voix('violoncelle seul', 'violoncelle_seul', 'salut', 'reponse', envoi=3, place=(1.4, 3.6)).tient(1.5, 4, ['A2'], 0.56, forme=MEURT)
        m.voix('femmes, loin', 'femmes_ou', 'salut', 'nappe', envoi=5).tient(1.5, 4.5, ['D4', 'E4'], 0.46, forme=VENUE)
    else:
        m.voix('violoncelles pincés', 'violoncelles_pizz', 'salut', 'basse', envoi=2).tient(1, 1, ['D3'], 0.62, forme=PLAT, vif=True).tient(1.225, 2, ['D2', 'A2'], 0.76, forme=PLAT, vif=True)
        m.voix('vièle', 'viele', 'salut', 'reponse', place=(1.8, 3.6), envoi=3).chante(1, '-:.9 A4:.2 D5:.2_ E5:.2_ A5:1.5>_ -:1 |', 0.74)
        m.voix('cor', 'cor', 'salut', 'chant', effectif=1, place=(-1.8, 6.0), envoi=4, justesse=2).chante(1, '-:1 A3:.5 D4:2.5_ | D4:1_ -:3 |', 0.74)
    return m


def salut(heros: str, processus: int = 2) -> Scene:
    """Son instrument et sa matière, tout de suite : un geste qu'on reconnaît les yeux fermés."""
    s = Scene(f'choix_{heros}_salut', NOMS[heros], 2.6, traine=1.2)
    s.reglages = s.musique(_geste(heros), 0.0, -19.0, processus=processus)
    haut, doux = ('haut', 90, 0.7, 0), ('plateau_haut', 7000, 0.7, -3)
    if heros == 'blade':
        s.prise('matiere', son('interface/equiper_metal_01.wav'), 0.0, -25.0, place=(1.0, 2.6), envoi=2, fondus=(0.002, 0.3), egal=(haut, doux), note='une lame qu’on saisit')
        s.prise('matiere', son('interface/etoffe_claque_01.wav'), 0.46, -28.0, place=(-1.4, 2.8), envoi=2, fondus=(0.004, 0.2), egal=(haut, doux), note='le pan de son manteau')
    elif heros == 'axe':
        s.prise('matiere', son('effets/roche_casse_03.wav'), 0.0, -20.5, vitesse=0.80, place=(0.6, 3.6), envoi=2, fondus=(0.001, 0.3), egal=(('haut', 60, 0.7, 0), doux), note='un bloc de pierre lâché, l’attaque')
        s.prise('matiere', son('effets/bois_fend_01.wav'), 0.004, -21.0, vitesse=0.84, place=(0.2, 3.2), envoi=2, fondus=(0.001, 0.1), egal=(('haut', 70, 0.7, 0), doux), note='la hache dans le bois')
        s.prise('matiere', son('effets/roche_casse_07.wav'), 0.02, -21.0, vitesse=0.84, place=(0.6, 4.0), envoi=2, fondus=(0.004, 0.5), egal=(('haut', 38, 0.7, 0), doux), note='un bloc de carrière qui se brise, le corps')
        s.prise('matiere', son('effets/gravier_01.wav'), 0.55, -32.0, vitesse=0.9, place=(2.4, 4.5), envoi=2, fondus=(0.01, 0.4), egal=(haut, doux), note='des éclats qui retombent')
    elif heros == 'staff':
        s.prise('matiere', son('scenes/baton_pierre_01.wav'), 0.0, -26.0, place=(0.8, 3.0), envoi=4, fondus=(0.001, 0.3), egal=(haut, doux), note='le bâton posé sur la pierre')
    elif heros == 'necromancer':
        s.prise('matiere', son('scenes/souffle_expire_01.wav'), 0.55, -31.0, vitesse=0.92, place=(0.4, 1.4), envoi=3, duree=1.6, fondus=(0.10, 0.6), egal=(haut, doux), note='un souffle, tout près')
        s.prise('matiere', son('interface/parchemin_02.wav'), 1.15, -34.0, place=(-1.0, 2.0), envoi=3, duree=1.0, fondus=(0.05, 0.4), egal=(haut, doux), note='les rubans de son manteau')
    else:
        s.prise('matiere', son('effets/bois_tord_02.wav'), 0.0, -29.0, place=(0.8, 2.2), envoi=1, duree=0.44, fondus=(0.05, 0.02), egal=(haut, doux), note='le bois de l’arc qui plie')
        s.prise('matiere', son('effets/arc_lache_01.wav'), 0.45, -22.0, place=(0.6, 2.4), envoi=2, fondus=(0.001, 0.25), egal=(haut, doux), note='la corde lâchée')
        s.prise('matiere', son('effets/fleche_touche_01.wav'), 1.25, -33.0, place=(-3.0, 16.0), envoi=5, fondus=(0.001, 0.3), egal=(haut, doux), note='la flèche arrive, loin')
    return s


# -- Le départ : huit secondes, un pas du Titan. Le héros dit la première note, les quatre autres lui en donnent chacun une. --

VOIX = {
    'blade': (('violon', 'violon_seul', 12, dict(place=(-1.6, 3.6), envoi=3, justesse=3)),),
    'axe': (('trombones', 'trombone', -12, dict(effectif=3, justesse=5, envoi=2)), ('les carriers', 'hommes', -12, dict(envoi=3))),
    'staff': (('flûte', 'flute', 12, dict(place=(-0.6, 4.6), envoi=3, justesse=2)), ('lames sonores', 'marimba', 12, dict(place=(3.0, 6.0), envoi=4))),
    'necromancer': (('sa voix', 'soliste_homme', -12, dict(place=(0.5, 4.5), envoi=3)), ('la Cloche des Noms', 'cloche_rouillee', -12, dict(place=(2.6, 6.0), envoi=4))),
    'bow': (('cor', 'cor', 0, dict(place=(-1.8, 6.5), envoi=3, justesse=2)), ('vièle', 'viele', 12, dict(place=(1.8, 4.0), envoi=3))),
}


def _depart(heros: str) -> Cadre:
    m = Cadre(f'choix_{heros}_depart', f'Le départ, {heros}', 60, 'Dsus2 | Am7:2 G/B:1 D5:1 | D5', boucle=False, salle='nef')
    autres = [h for h in HEROS if h != heros]
    partage = {heros: ((0, 'D4', 0.9, 0.80), (6, 'B4', 1.0, 0.90), (7, 'D5', 3.0, 0.98))}
    partage.update({h: ((2 + k, n, 1.6, 0.74 + 0.04 * k), (7, 'D5', 3.0, 0.86)) for k, (h, n) in enumerate(zip(autres, ('G4', 'E4', 'A4', 'C5')))})
    for h, notes in partage.items():
        for nom, instrument, saut, reglages in VOIX[h]:
            suite = m.voix(f'{h}, {nom}', instrument, 'chant', 'chant' if h == heros else 'reponse', **reglages)
            appel = m.voix(f'{h}, {nom}, le premier ré', instrument, 'appel', -3, **reglages) if h == heros else None
            for t, n, d, nuance in notes:
                (suite if t else appel).tient(1 + t / 4, m.tenir(t, d, hauteur(n)), [hauteur(n) + saut], nuance, forme=POSE, vif=t in (0, 7))
    # L'orchestre arrive sous eux, sans prendre leur place, puis tout le monde tombe sur le même ré.
    for nom, instrument, voix, centre, debut in (('contrebasses', 'contrebasses', 1, 38, 1.5), ('violoncelles', 'violoncelles', 2, 51, 1.5), ('altos', 'altos', 2, 62, 1.75), ('violons', 'violons', 2, 72, 2.0)):
        p = m.voix(nom, instrument, 'orchestre', 'basse' if voix == 1 else 'nappe', effectif=2, envoi=1)
        p.nuances((1, 0.55), (1.75, 0.70), (2.5, 1.0), (2.75, 1.25))
        accords = 'Dsus2:2 | Am7:2 G/B:1 D5:1 | D5:2' if debut == 1.5 else 'Dsus2:1 | Am7:2 G/B:1 D5:1 | D5:2' if debut == 1.75 else 'Am7:2 G/B:1 D5:1 | D5:2'
        p.accords(debut, accords.replace('|', ''), 0.66, voix=voix, centre=centre, forme=ENFLE)
    for nom, instrument, notes, effectif, nuance, role in (('le chœur', 'grand_choeur', ['D4', 'A4', 'D5'], 1, 0.94, 'chant'), ('cors', 'cor', ['D4', 'A3'], 2, 0.90, 'nappe'), ('tuba', 'tuba', ['D2'], 1, 0.94, 'basse'),
                                                           ('grande peau', 'grande_peau', ['D2'], 2, 1.0, 'frappe'), ('timbales', 'timbales', ['D2'], 1, 0.94, 'frappe')):
        m.voix(nom, instrument, 'arrivee', role, effectif=effectif, envoi=3).tient(2.75, 2.6, notes, nuance, forme=POSE, vif=True)
    m.voix('le roulement', 'timbales_roulement', 'orchestre', 'nappe', envoi=2).tient(2.25, 1.9, ['D2'], 0.60, forme=((0.0, 0.10), (1.0, 1.0)))
    return m


PIED = 1.0                                                   # le pied du Titan, dans la boucle comme dans le départ : une seconde après le début
DEUX_TEMPS = {'appel': ('musique.appel',), 'suite': ('musique.chant', 'musique.orchestre', 'musique.arrivee', 'pied')}


def depart(heros: str, processus: int = 2) -> Scene:
    """Une note, un blanc, six notes. Dans le blanc, le Titan pose le pied. Huit secondes plus tard, son pas suivant ouvre la scène de l'arrivée.

    Le jeu la joue en deux temps (`DEUX_TEMPS`) : `appel` répond tout de suite au joueur qui jure, `suite` part avec le pas suivant du Titan."""
    s = Scene(f'choix_{heros}_depart', f'{NOMS[heros]} part pour Oréa', 8.0, traine=3.0)
    s.reglages = s.musique(_depart(heros), 0.0, -14.0, processus=processus)
    # Le premier ré répond à un clic : même force pour les cinq, dix décibels sous l'arrivée.
    s.bus['musique.appel'] *= gain_au_plus_fort(s.bus['musique.appel'], float(sonie_courte(s.bus['musique.arrivee'], SR, 0.4, 0.05).max()) - 10.0)
    s.poser('pied', le_pas(np.random.default_rng(7)), PIED, -24.0, place=(0.0, 16.0), envoi=4, fondus=(0.002, 0.8), egal=(('haut', 42, 0.7, 0), ('bas', 1600, 0.7, 0)), note='chute de roche ralentie (northern87)')
    return s


def reperes() -> dict:
    """Ce que l'écran du choix doit savoir, en secondes. Les noms d'instants sont ceux du contrat de la scène : Regard, Choisi, Serment, Quitte."""
    return {
        'horloge': {'tempo': 60, 'pas_s': 8.0, 'premier_pas_s': PIED, 'boucle_s': MESURES * 4.0, 'blancs': [list(b) for b in BLANCS]},
        'couches': {'toujours': ['fond'], **{h: [f'choix_du_heros_{h}.wav'] for h in HEROS}, 'apres_la_semaine_43': ['tierce']},
        'instants': {
            'Regard': {'ouvre': 'la couche du héros regardé', 'en_s': 0.4, 'ferme': 'celle du précédent', 'fermee_en_s': 1.2},
            'Choisi': {'joue': 'choix_<heros>_salut', 'quand': "tout de suite : ses notes tombent justes sur toute la boucle"},
            'Serment': {'joue': 'choix_<heros>_depart_appel', 'quand': 'tout de suite', 'ferme': 'la couche du héros', 'fermee_en_s': 1.0,
                        'puis': 'choix_<heros>_depart_suite', 'lancee_sur': "le prochain pas du Titan, s'il vient au moins une seconde après l'appel, sinon le suivant",
                        'coupe': 'le fond, en 0,1 s, juste avant ce pas'},
            'Quitte': {'ferme': 'la couche du héros', 'fermee_en_s': 1.2}},
        'depart_suite': {'pied_s': 0.0, 'notes_s': {'G4': 1.0, 'E4': 2.0, 'A4': 3.0, 'C5': 4.0, 'B4': 5.0, 'D5': 6.0}, 'tous_ensemble_s': 6.0, 'pas_suivant_s': 8.0,
                         'enchainer': "à 8,0 s le Titan repose le pied : c'est l'instant zéro de la fête ou de la scène de l'arrivée"}}
