"""Sentiers d'Ambre : fin du jour sous les grands pins, juste avant l'orage.

Le calme : même pas, même ré, même mélodie que « Le géant passe », mais toute petite.

Le joueur se promène avec l'air dans l'oreille sans le savoir : une flûte en pose la question, un cor le joue pour lui seul,
un violoncelle le continue. Quand le géant passe, c'est cet air-là que tout l'orchestre reprend.

Le passage : quelque chose d'immense marche derrière les arbres, et c'est l'orchestre qui le porte. Un cerf appelle, un cor lui
répond sur sa note et trouve une mélodie. Une mesure vaut un pas : sous la mélodie la basse descend vers lui, puis remonte marche
après marche. Quand il est au-dessus de nous, tout l'orchestre dit la tête du serment, et c'est son pied qui tombe dans le blanc.
L'accord attendu n'arrive pas : une autre lumière s'ouvre, plus large. Puis plus rien que la salle et l'orage qui roule au loin, et
le cor, seul, qui se souvient. Les vraies prises sont des solistes : chacune parle dans un trou, aucune ne fait tapis.
"""
from __future__ import annotations

import numpy as np

from ...moteur.base import SR, filtre, filtrer
from ...partition import MONTE, PLAT
from ...scene import Scene
from ...theorie import accord, basse
from ..matiere import le_pas
from ..outils import Cadre
from . import Zone

ECLOT = ((0.0, 0.25), (0.22, 1.0), (1.0, 0.72))
VENUE = ((0.0, 0.05), (0.40, 1.0), (1.0, 0.75))
VAGUE = ((0.0, 0.20), (0.5, 1.0), (1.0, 0.20))
MEURT = ((0.0, 0.85), (0.20, 1.0), (1.0, 0.10))


def calme() -> Cadre:
    m = Cadre('sentiers_ambre_calme', "Sentiers d'Ambre, le calme", 84, """
        Dsus2 | Dsus2 | G/B | Am7 | C | G/B | Dsus2 | Dsus2 |
        D5 | G/B | Am7 | G | Em7 | C | Gsus4:2 G:2 | Dsus2 |
        Em7 | C | G/B | Am7 | C | Em7 | Dsus4 | D5 |
        Dsus2 | G/B | Am7 | C:2 G:2 | Dsus2 | Dsus2 | Dsus2 | - """, notes='Le soir sous les grands pins, avant que quoi que ce soit ne marche.')

    # -- Le fond : des cordes qui respirent, des hommes bouche presque fermée, un ciel très haut ----------------------------
    b = m.voix('contrebasses', 'contrebasses', 'fond', 'basse', effectif=2)
    b.nuances((1, 0.85), (9, 0.9), (17, 1.0), (22, 1.1), (25, 0.75), (31, 0.6))
    m.nappe(b, 0.40, voix=1, centre=38, mesures=(1, 24), forme=VENUE, haut=45)
    b.tient(25, 4, ['D2'], 0.38, forme=VENUE).tient(26, 4, ['B1'], 0.38, forme=VENUE).tient(27, 4, ['A1'], 0.38, forme=VENUE).tient(28, 2, ['C2'], 0.38).tient(28.5, 2, ['G1'], 0.36).tient(29, 9, ['D2'], 0.40, forme=MEURT)
    c = m.voix('violoncelles', 'violoncelles', 'fond', 'nappe', effectif=2)
    c.nuances((1, 0.9), (9, 0.85), (17, 1.0), (22, 1.15), (25, 0.75), (31, 0.6))
    m.nappe(c, 0.40, voix=2, centre=52, mesures=(1, 24), forme=VENUE)
    c.accords(25, 'Dsus2:4 | G/B:4 | Am7:4 | C:2 G:2 |', 0.36, voix=2, centre=52, forme=VENUE).tient(29, 9, ['D3', 'A3'], 0.38, forme=MEURT)
    a = m.voix('altos', 'altos', 'fond', 'nappe', effectif=2)
    a.nuances((1, 0.9), (9, 0.8), (17, 1.0), (22, 1.2), (25, 0.7), (31, 0.6))
    m.nappe(a, 0.38, voix=2, centre=63, mesures=(1, 24), forme=VENUE)
    a.tient(25, 8, ['D4', 'E4'], 0.34, forme=VENUE).tient(29, 8, ['D4', 'E4'], 0.34, forme=MEURT)
    ciel = m.voix('violons, le ciel', 'violons', 'fond', 'lueur', effectif=2, envoi=2)
    ciel.tient(1.25, 7, ['A5', 'E6'], 0.32, forme=ECLOT).tient(7, 7, ['A5', 'E6'], 0.28, forme=ECLOT)
    ciel.accords(17, 'Em7:4 | C:4 | G/B:4 | Am7:4 | C:4 | Em7:4 | Dsus4:4 | D5:3', 0.34, voix=2, centre=76, forme=VENUE)
    ciel.nuances((1, 1.0), (16, 0.6), (19, 0.8), (22, 1.35), (24, 0.8), (29, 1.0))
    ciel.tient(29.25, 7, ['A5', 'E6'], 0.28, forme=MEURT)
    ou = m.voix('hommes, bouche presque fermée', 'hommes_ou', 'fond', 'nappe', envoi=2)
    ou.nuances((1, 0.9), (17, 0.9), (22, 1.15), (29, 0.8))
    ou.tient(1.25, 7, ['D3', 'A3'], 0.46, forme=VENUE).tient(7, 7, ['D3', 'A3'], 0.42, forme=VENUE)
    ou.accords(17, 'Em7:4 | C:4 | G/B:4 | Am7:4 | C:4 | Em7:4 | Dsus4:4 | D5:3', 0.46, voix=2, centre=53, forme=VENUE)
    ou.tient(29.25, 7, ['D3', 'A3'], 0.42, forme=MEURT)

    # -- La vie : la harpe marche, une clarinette et un basson passent -----------------------------------------------------
    h = m.voix('harpe', 'harpe', 'vie', 'marche', envoi=2, justesse=2)
    h.nuances((1, 0.9), (9, 0.95), (17, 0.85), (22, 1.1), (25, 0.85))
    for k, n in enumerate(('D2', 'A2', 'D3', 'E3', 'A3', 'D4', 'E4')):
        h.tient(1 + k * 0.11 / 4, 6, [n], 0.46 - 0.02 * k, forme=PLAT)
        h.tient(29 + k * 0.13 / 4, 9, [n], 0.42 - 0.02 * k, forme=PLAT)
    m.arpege(h, '0 1 2 3 4 3 2 1', 0.42, pas=0.5, centre=43, mesures=(3, 6))
    m.arpege(h, '0 2 3 4 5 4 3 2', 0.44, pas=0.5, centre=43, mesures=(9, 15))
    h.tient(16, 5, ['D2', 'A2', 'E3'], 0.40, forme=PLAT)
    m.arpege(h, '0 - 2 - 4 - 3 -', 0.40, pas=0.5, centre=43, mesures=(17, 23))
    m.arpege(h, '0 1 2 3 4 3 2 1', 0.38, pas=0.5, centre=43, mesures=(25, 28))
    cl = m.voix('clarinette', 'clarinette', 'vie', 'reponse', envoi=3, justesse=2)
    cl.chante(11, 'C4:2 E4:2_ | D4:3_ -:1 | -:2 G4:1 B4:1_ | G4:2_ E4:2_ | D4:4_ |', 0.42, phrase=0.12)
    cl.chante(25, '-:2 E4:1 G4:1_ | A4:3_ G4:1_ | E4:4_ |', 0.40, phrase=0.12)

    # -- L'air : la flûte le demande, le cor le joue pour lui seul, le violoncelle le continue ------------------------------
    f = m.voix('flûte', 'flute', 'chant', 'chant', envoi=3, justesse=2)
    f.chante(3, 'D5:3 E5:1_ | G5:2 E5:2_ | C5:1.5 D5:.5_ E5:2_ | D5:2 B4:2_ | A4:5_ -:3 |', 0.50, phrase=0.12)
    f.chante(26, 'D5:3 E5:1_ | G5:2 E5:2_ | C5:2 B4:2_ | A4:6_ -:2 |', 0.44, phrase=0.12)
    cor = m.voix('cor seul', 'cor', 'chant', 'chant', justesse=2, place=(-1.6, 8.0), envoi=3)
    cor.chante(8, '-:3 A3:1 | D4:3_ E4:1_ | G4:2_ D4:2_ | E4:1.5 C4:.5_ A3:2_ | B3:3_ A3:1 | G3:2 B3:1_ D4:1_ | E4:1.5 G4:.5_ C4:2_ | D4:2 B3:2_ | A3:4_ |', 0.52, phrase=0.14)
    v = m.voix('violoncelle seul', 'violoncelle_seul', 'chant', 'chant', place=(1.0, 3.2), envoi=3)
    v.chante(17, 'B3:3 D4:1_ | E4:3 G4:1_ | D4:2 B3:2_ | C4:3 A3:1_ | E4:1.5 G4:.5_ C5:2_ | B4:3 G4:1_ | A4:2 G4:2_ | D4:4_ |', 0.62, phrase=0.20)

    # -- L'ombre : la même forêt, quand quelque chose chasse ---------------------------------------------------------------
    m.basses(m.voix('grondement', 'contrebasses_trem', 'ombre', 'basse'), 'x', 0.40, centre=38)
    m.ostinato(m.voix("pouls de l'ombre", 'violoncelles_spic', 'ombre', 'marche', placement=0.006), 'x...x...|x...x.x.', '0', 0.38, centre=43)
    m.tambour(m.voix('peau sourde', 'grande_peau', 'ombre', 'frappe', envoi=2), 'o.......|o.....-.', 0.46)
    m.nappe(m.voix("cors dans l'ombre", 'cor', 'ombre', 'nappe', justesse=5), 0.36, voix=2, centre=50, forme=VAGUE)

    # Après la semaine 43, la note de Halmyre.
    m.voix('la note de Halmyre', 'femmes_ou', 'tierce', 'reponse', envoi=3).tient(1, 7, ['F#4'], 0.40, forme=VENUE).tient(9, 4, ['F#4'], 0.40, forme=VENUE).tient(29, 8, ['F#4'], 0.36, forme=MEURT)
    return m


# -------------------------------------------------------------------------------------------------------------
# Le passage.

# Mesures 1 et 2 : le soir, l'appel. 3 à 6 : la mélodie du cor. 7 à 10 : il marche. 11 à 14 : le serment.
# 15 à 17 : au-dessus de nous, le serment recommence une octave plus haut et s'arrête net au milieu. 18 à 20 : un cor seul le finit.
GRILLE = ('Dsus2 | Dsus2 | D5 | G/B | Am7 | G | '
          'D5 | Em7:2 G:2 | Am7 | G/B:2 C:2 | '
          'D5:2 -:2 | G:2 Em:2 | Am:2 C:2 | G/B | '
          'C9 | G/B:2 C:2 | D5:2 -:2 | -:1 Am7:2 G/B:1 | G/B:1 Dsus2:3 | Dsus2')
TEMPO = [(1, 84), (7, 86), (10.5, 84), (13.5, 82), (14.75, 72), (15, 76), (17.25, 73), (17.5, 76), (19.25, 70)]
# Les pas : (mesure, force). Loin et rares, puis un par mesure ; dans le blanc du serment, le sien, tout seul.
PIEDS = ((3, 0.34), (5, 0.42), (7, 0.56), (8, 0.58), (9, 0.64), (10, 0.68), (11, 0.80), (11.5, 1.0), (12, 0.76), (13, 0.80), (14, 0.84), (15, 1.0), (16, 0.90), (17, 1.0))

# La main du mixeur, par-dessus l'équilibre calculé (dB).
RETOUCHES = {'cor seul': 2.0, 'flûte': 1.0, 'cors': 2.0, 'trompettes': 1.0, 'premiers violons': 1.0, 'femmes, au sommet': 2.0, 'un cor seul, à la fin': 2.0, 'cuivres graves, l’appui': 2.0}

ENFLE = ((0.0, 0.50), (0.75, 1.0), (1.0, 1.05))
POSE = ((0.0, 0.92), (0.30, 1.0), (1.0, 0.72))
S_ETEINT = ((0.0, 0.85), (0.25, 1.0), (1.0, 0.12))


def le_geant() -> Cadre:
    m = Cadre('geant2', 'Le géant passe', TEMPO, GRILLE, boucle=False, sonie=-16.0, salle='nef')

    # -- La mélodie : un cor seul, puis tous. Elle part de la note du cerf, monte, et retombe chaque fois sur une marche différente. --
    seul = m.voix('cor seul', 'cor', 'melodie', 'chant', effectif=1, justesse=2, place=(-1.6, 7.0), envoi=2)
    seul.nuances((2, 0.92), (4, 1.0), (6, 0.95))
    seul.chante(2, '-:3 A3:1 | D4:3_ E4:1_ | G4:2_ D4:2_ | E4:1.5 C4:.5_ A3:2_ | B3:3_ A3:1 |', 0.62, phrase=0.10)
    cors = m.voix('cors', 'cor', 'melodie', 'chant', effectif=3, justesse=6, envoi=1)
    cors.nuances((7, 0.92), (9, 1.0), (10.9, 1.1), (11, 1.1), (14, 1.12), (15, 1.2), (17.5, 1.2))
    cors.chante(7, 'D4:3_ E4:1_ | G4:2_ B4:2_ | C5:1.5 B4:.5_ A4:2_ | G4:1 A4:1_ C5:2_ |', 0.72, phrase=0.06)
    cors.chante(11, 'D4:2> -:2 | G4:2> E4:2_ | A4:2> C5:2_ | B4:4> |', 0.88, phrase=0.04)
    cors.chante(15, 'D5:4> | B4:2> C5:2_ | D5:2! -:2 |', 0.94, phrase=0.0)
    trompettes = m.voix('trompettes', 'trompette', 'melodie', 'reponse', effectif=2, justesse=5, envoi=3)
    trompettes.chante(11, 'D4:2> -:2 | G4:2> E4:2_ | A4:2> C5:2_ | B4:4> |', 0.72, phrase=0.04)
    trompettes.chante(15, 'D5:4> | G5:2> E5:2_ | A5:2! -:2 |', 0.86, phrase=0.0)
    # Les violons prennent le chant une octave au-dessus quand la marche s'ouvre.
    v1 = m.voix('premiers violons', 'violons', 'melodie', 'reponse', effectif=2)
    v1.nuances((8, 0.75), (10.9, 1.1), (11, 1.05), (14, 1.12), (15, 1.2), (17.5, 1.2))
    v1.chante(8, 'G4:2 B4:2_ | C5:1.5 B4:.5_ A4:2_ | B4:1 D5:1_ E5:2_ |', 0.60, octave=1, phrase=0.03)
    v1.chante(11, 'D5:2> -:2 | G5:2> E5:2_ | A5:2> C6:2_ | B5:4> |', 0.76, phrase=0.03)
    v1.chante(15, 'D6:4> | G6:2> E6:2_ | A6:2! -:2 |', 0.88, phrase=0.0)

    # Une flûte se glisse dans sa mélodie, une octave plus haut : le petit, en face de l'immense.
    flute = m.voix('flûte', 'flute', 'melodie', 'reponse', justesse=2, envoi=3)
    flute.chante(5, 'E5:1.5 C5:.5_ A4:2_ | B4:3_ A4:1 | D5:3_ E5:1_ | G5:2_ B5:2_ | C6:1.5 B5:.5_ A5:2_ | B5:4_ |', 0.54, phrase=0.10)
    ciel = m.voix('violons, le ciel', 'violons', 'soir', 'lueur', effectif=2, envoi=2)
    ciel.tient(1.25, 7, ['A5', 'E6'], 0.34, forme=ECLOT).tient(3, 16, ['A5'], 0.30, forme=((0, .7), (.5, 1), (1, .5)))
    ciel.tient(19.25, 6, ['A5', 'E6'], 0.24, forme=VENUE)

    # -- Le soir : un accord large qui éclot, sa harpe, des cors très loin ---------------------------------------
    m.voix('contrebasses, soir', 'contrebasses', 'soir', 'basse').tient(1, 8, ['D2'], 0.50, forme=ECLOT)
    b = m.voix('violoncelles, soir', 'violoncelles', 'soir', 'nappe', effectif=2)
    b.tient(1, 8, ['D3', 'A3'], 0.46, forme=ECLOT)
    a = m.voix('altos', 'altos', 'soir', 'nappe', effectif=2)
    a.nuances((1, 1.0), (3, 0.9), (7, 0.95), (10.9, 1.15), (11, 1.1), (17.5, 1.2))
    a.tient(1, 8, ['D4', 'E4'], 0.44, forme=ECLOT)
    v2 = m.voix('seconds violons', 'violons2', 'soir', 'nappe', effectif=2)
    v2.nuances((1, 1.0), (3, 0.8), (7, 0.9), (10.9, 1.15), (11, 1.1), (17.5, 1.2))
    v2.tient(1, 8, ['A4', 'E5'], 0.42, forme=ECLOT)
    loin = m.voix('cors, très loin', 'cor', 'soir', 'nappe', effectif=2, justesse=6, place=(-9.0, 34.0), salle='vallee', envoi=4)
    loin.tient(1, 5, ['D3', 'A3'], 0.52, forme=ECLOT)
    harpe = m.voix('harpe', 'harpe', 'soir', 'marche', envoi=2, justesse=2)
    for k, n in enumerate(('D2', 'A2', 'D3', 'E3', 'A3', 'D4', 'E4')):
        harpe.tient(1 + k * 0.11 / 4, 7, [n], 0.52 - 0.02 * k, forme=PLAT)
    m.arpege(harpe, '0 1 2 3 4 3 2 1', 0.46, pas=0.5, centre=43, mesures=(3, 6))
    m.arpege(harpe, '0 2 3 4 5 4 3 2', 0.52, pas=0.5, centre=43, mesures=(7, 9))

    # -- La marche ----------------------------------------------------------------------------------------------
    arco = m.voix('contrebasses', 'contrebasses', 'marche', 'basse', effectif=2)
    arco.nuances((3, 0.62), (6, 0.70), (7, 0.82), (10.9, 1.1), (11, 1.05), (15, 1.2))
    celli = m.voix('violoncelles, basse', 'violoncelles', 'marche', 'nappe', effectif=2)
    celli.nuances((3, 0.65), (6, 0.72), (7, 0.80), (10.9, 1.1), (11, 1.0), (15, 1.2))
    tuba = m.voix('tuba', 'tuba', 'marche', 'basse', envoi=1)
    tuba.nuances((9, 0.7), (10.9, 1.0), (15, 1.15))
    trombones = m.voix('trombones', 'trombone', 'marche', 'nappe', effectif=2, envoi=1)
    trombones.nuances((8, 0.55), (10.9, 1.0), (11, 1.0), (14, 1.0), (15, 1.15))
    trem = m.voix('altos, frémissement', 'altos_trem', 'marche', 'lueur', effectif=2)
    trem.nuances((9, 0.5), (10.9, 1.1), (11, 1.0), (15, 1.2))
    for t, d, s in m.grille:
        mes = t / 4 + 1
        if s == '-' or not 3 <= mes < 17.5:
            continue
        g = basse(s, 33 if mes < 7 else 45 if 8 <= mes < 11 else 38)     # la basse descend vers lui (ré, si, la, sol), puis remonte marche après marche
        arco.tient(mes, d, [g], 0.60, forme=ENFLE if mes >= 7 else POSE)
        dessus = min((h for h in range(g + 15, g + 22) if h % 12 in accord(s)[0]), key=lambda h: abs(h - g - 19))     # la quinte, ou la note de l'accord la plus proche
        celli.tient(mes, d, [g + 12] if mes < 7 else [g + 12, dessus], 0.50, forme=ENFLE if mes >= 7 else POSE)
        a.accords(mes, f'{s}:{d}', 0.46 if mes < 7 else 0.56, voix=2, centre=60, forme=POSE if mes < 7 else ENFLE)
        v2.accords(mes, f'{s}:{d}', 0.42 if mes < 7 else 0.54, voix=2, centre=67 if mes < 11 else 71, forme=POSE if mes < 7 else ENFLE)
        if mes >= 9:
            tuba.tient(mes, d * 0.96, [g if g < 45 else g - 12], 0.62, forme=ENFLE)
            trem.accords(mes, f'{s}:{d}', 0.56, voix=2, centre=64, forme=ENFLE, lie=False)
        if mes >= 8:
            trombones.accords(mes, f'{s}:{d}', 0.66 if mes < 11 else 0.86, voix=3, centre=51, forme=ENFLE if mes < 15 else PLAT, lie=False)
    # Le motif de marche se tait juste avant chaque pas : c'est ce trou qui donne son poids au pied.
    pas = m.voix('violoncelles, marche', 'violoncelles_spic', 'marche', 'marche', effectif=2, placement=0.008)
    pas.nuances((7, 0.72), (10.8, 1.1), (12, 1.0), (14.8, 1.15))
    m.ostinato(pas, 'X.xxX.x.', '0 1 2 0 1 2', 0.56, centre=45, tenue=0.95, mesures=(7, 10))
    m.ostinato(pas, 'X.xxX.x.', '0 1 2 0 1 2', 0.62, centre=45, tenue=0.95, mesures=(12, 14))

    # -- Les hommes, presque bouche fermée, puis ouverts ; les femmes n'entrent qu'au sommet -----------------------
    ou = m.voix('hommes, bouche presque fermée', 'hommes_ou', 'choeur', 'nappe', place=(0.0, 13.0), envoi=1)
    ou.nuances((1, 0.9), (3, 0.75), (6, 0.85), (7, 0.9), (10.9, 1.1))
    ou.tient(1.25, 7, ['D3', 'A3'], 0.50, forme=VENUE)
    ou.accords(3, 'D5:4 | G/B:4 | Am7:4 | G:4', 0.46, voix=2, centre=52, forme=POSE)
    hommes = m.voix('hommes', 'hommes', 'choeur', 'nappe', place=(0.0, 13.0), envoi=1)
    hommes.nuances((7, 0.72), (10.9, 1.0), (11, 1.0), (14.9, 1.1), (15, 1.15), (17.5, 1.2))
    hommes.accords(7, 'D5:4 | Em7:2 G:2 | Am7:4 | G/B:2 C:2', 0.64, voix=3, centre=53, forme=ENFLE)
    hommes.accords(11, 'D5:2', 0.84, voix=3, centre=53, forme=PLAT)
    hommes.accords(12, 'G:2 Em:2 | Am:2 C:2 | G/B:4', 0.80, voix=3, centre=55, forme=ENFLE)
    hommes.accords(15, 'C9:4 | G/B:2 C:2 | D5:2', 0.90, voix=3, centre=56, forme=PLAT)
    femmes = m.voix('femmes, au sommet', 'femmes_a', 'choeur', 'nappe', place=(0.0, 12.0), envoi=2)
    femmes.accords(14.5, 'G/B:2', 0.55, voix=2, centre=71, forme=MONTE)
    femmes.accords(15, 'C9:4 | G/B:2 C:2 | D5:2', 0.90, voix=3, centre=76, forme=PLAT)

    # -- Le pas : la peau et les timbales, rondes ---------------------------------------------------------------------
    rond = (('bas', 1700, 0.7, 0),)
    peau = m.voix('grande peau', 'grande_peau', 'pas', 'frappe', effectif=2, envoi=3, egal=(('cloche', 90, 0.8, 2.0),) + rond)
    terre = m.voix('grosse caisse', 'grosse_caisse', 'pas', 'frappe', effectif=2, envoi=2, egal=(('cloche', 110, 0.8, 2.0),) + rond)
    timb = m.voix('timbales', 'timbales', 'pas', 'marche', envoi=2, egal=rond)
    for mes, n in PIEDS:
        peau.tient(mes, 2, ['D2'], n, forme=PLAT, vif=True)
        terre.tient(mes, 2, ['C2'], n - 0.05, forme=PLAT, vif=True)
        if mes >= 7:
            timb.tient(mes, 2, [{8: 'E2', 9: 'A2', 10: 'B2', 12: 'G2', 13: 'A2', 14: 'B2', 15: 'C3'}.get(mes, 'D2')], n * 0.8, forme=PLAT, vif=True)
    # Sur un petit haut-parleur, c'est le médium qui dit le poids : cuivres graves et piano appuient avec le pied, puis lâchent.
    lache = ((0.0, 1.0), (0.25, 0.62), (1.0, 0.10))
    appui = m.voix('cuivres graves, l’appui', 'trombone', 'pas', 'frappe', effectif=2, envoi=2)
    piano = m.voix('piano grave', 'piano', 'pas', 'frappe', place=(-2.0, 9.0), envoi=3, egal=(('bas', 2600, 0.7, 0),))
    for mes, n in PIEDS:
        duree, s = next((d, s) for t, d, s in m.grille if abs(t / 4 + 1 - mes) < 0.01)
        g = 38 if s == '-' else basse(s, 38)
        piano.tient(mes, min(3, duree), [g, g - 12] if g > 33 else [g, g + 12], min(0.98, n + 0.06), forme=PLAT, vif=True)
        if mes >= 7:
            appui.tient(mes, 1.4, [g, g + 12], min(0.98, n + 0.06), forme=lache, vif=True)
    couverts = m.voix('tambours couverts', 'taiko', 'pas', 'marche', effectif=2, envoi=3, egal=(('bas', 1100, 0.7, 0), ('cloche', 240, 0.8, -1.5)))
    couverts.nuances((8, 0.65), (10.9, 1.1), (12, 0.95), (14.9, 1.15))
    m.tambour(couverts, 'x..o.... | x..o..o.', 0.52, note='C4', mesures=(8, 10))
    m.tambour(couverts, 'X..oX.o.', 0.60, note='C4', mesures=(12, 14))
    roule = m.voix('timbales, roulement', 'timbales_roulement', 'pas', 'marche', envoi=2, egal=rond)
    roule.tient(10, 3.7, ['A2'], 0.62, forme=MONTE).tient(14, 3.8, ['B2'], 0.80, forme=MONTE)

    # -- Il est passé : le serment s'était arrêté au milieu ; un cor seul le finit -----------------------------------------
    fin = m.voix('un cor seul, à la fin', 'cor', 'fin', 'chant', effectif=1, justesse=2, place=(-1.6, 7.0), envoi=4)
    fin.chante(18.25, 'C4:2 B3:2_ D4:6_', 0.58, phrase=0.08)
    for nom, instrument, role, nuance, notes in (('altos, ce qui reste', 'altos', 'nappe', 0.38, (['A3', 'E4'], ['G3', 'D4'], ['A3', 'E4'])), ('violoncelles, ce qui reste', 'violoncelles', 'nappe', 0.38, (['A2'], ['B2'], ['D3'])),
                                                 ('contrebasses, ce qui reste', 'contrebasses', 'basse', 0.42, (['A1'], ['B1'], ['D2'])), ('hommes, ce qui reste', 'hommes_ou', 'nappe', 0.42, (['A2', 'E3'], ['B2', 'D3'], ['D3', 'A3']))):
        q = m.voix(nom, instrument, 'choeur' if 'hommes' in nom else 'fin', role, effectif=1 if 'hommes' in nom else 2, envoi=2)
        for mes, d, n, f in ((18.25, 2, notes[0], VENUE), (18.75, 2, notes[1], POSE), (19.25, 6.5, notes[2], S_ETEINT)):
            q.tient(mes, d, n, nuance, forme=f)
    return m


# ---------------------------------------------------------------------------------------------------------------------
# Les solistes venus du dehors. Un par trou, jamais deux à la fois.

CREDITS = (
    ('brame du cerf d’Europe : l’appel, la voix du géant, l’adieu', 'Bojan Marusic', 'Domaine public (PDM 1.0)', 'https://archive.org/details/aporee_51101_58332'),
    ('le tronc qui gémit', 'Peter Cusack', 'Domaine public (PDM 1.0)', 'https://archive.org/details/aporee_54309_62138'),
    ('le tonnerre du sommet, un seul coup qui roule jusqu’à la fin', 'National Park Service', 'Domaine public', 'https://www.nps.gov/subjects/sound/sounds-thunder.htm'),
    ('le tonnerre lointain du début', 'Jennifer Jerrett, National Park Service', 'Domaine public', 'https://www.nps.gov/yell/learn/photosmultimedia/sounds-thunder.htm'),
    ('la rafale dans les pins', 'Peter Comley, National Park Service', 'Domaine public', 'https://www.nps.gov/yell/learn/photosmultimedia/sounds-soundscapes.htm'),
    ('la roche dans le pas', 'northern87', 'CC0 1.0', 'https://freesound.org/s/369981/'),
    ('les premières gouttes, prises dans une grotte', 'Bojan Marusic', 'Domaine public (PDM 1.0)', 'https://archive.org/details/aporee_51905_59274'),
    ('chœurs d’hommes et de femmes', 'VocalSet : Julia Wilkins, Prem Seetharaman, Alison Wahl, Bryan Pardo', 'CC BY 4.0, crédit obligatoire', 'https://zenodo.org/records/1193957'),
    ('écho de la chapelle Saint-Nicolas, Aix-la-Chapelle', 'Martin Zerwas et Selin Kayku', 'CC BY 4.0, crédit obligatoire', 'https://doi.org/10.5281/zenodo.20428705'),
)


def lever_le_pied(s: Scene, m: Cadre) -> None:
    """L'orchestre retient son souffle juste avant chaque pas : c'est ce creux qui donne son poids au pied, même sur un petit haut-parleur."""
    for bus, part in (('musique.marche', 1.0), ('musique.choeur', 0.8), ('musique.soir', 0.8), ('musique.pas', 1.0), ('musique.melodie', 0.45)):
        creux = np.zeros(len(s.bus[bus]))
        t = np.arange(len(creux)) / SR
        for mes, n in PIEDS:
            if mes >= 7 and mes != 11.5:                       # dans le blanc du serment, l'orchestre s'est déjà tu
                creux = np.minimum(creux, np.interp(t - m.seconde((mes - 1) * 4), (-0.30, -0.10, -0.035, 0.0), (0.0, 1.0, 1.0, 0.0)) * -(2.0 + 5.0 * n) * part)
        s.bus[bus] = s.bus[bus] * (10 ** (creux / 20))[:, None]


def passage(processus: int = 2) -> Scene:
    """« Le géant passe », la pièce que l'équipe a gardée : une minute, du brame au silence."""
    rng = np.random.default_rng(1977)
    m = le_geant()
    s = Scene('direction-geant', 'Le géant passe', 57.6, traine=2.4)
    s.reglages = s.musique(m, 0.0, -17.0, processus=processus, gains=RETOUCHES)
    ici = lambda mesure: m.seconde((mesure - 1) * 4)
    s.resonner('musique.choeur', 'S3-Do_R12', -8.0)

    # L'appel : un cerf d'Europe, un tiers plus lent. Sa note est un la : le cor la prend.
    cerf = 'geant/cerf_long.flac'
    s.prise('appel', cerf, 0.70, -22.5, vitesse=0.667, place=(8.0, 22.0), envoi=4, fondus=(0.10, 0.5), egal=(('haut', 130, 0.7, 0), ('bas', 3200, 0.7, 0)), note='brame du cerf d’Europe (Bojan Marusic)')
    # Tout au fond, l'orage dit une fois qu'il est là.
    s.prise('orage', 'tonnerre_02_court_moins4.flac', 4.4, -33.0, fondus=(1.2, 3.0), egal=(('haut', 45, 0.7, 0), ('bas', 900, 0.7, 0)), note='tonnerre lointain (NPS/Jennifer Jerrett)')
    # Pendant que le cor tient sa note, il répond : le même animal, plus de deux fois plus lent, sur ré. Un tronc plie.
    s.prise('geant', cerf, ici(6.12), -23.0, depuis=1.55, vitesse=0.4587, place=(-13.0, 38.0), envoi=6, fondus=(0.45, 1.0), egal=(('haut', 62, 0.7, 0), ('bas', 1800, 0.7, 0)), note='la voix du géant (Bojan Marusic)')
    s.prise('bois', 'geant/tronc_chante_1.flac', ici(4.5), -31.0, vitesse=0.5, place=(11.0, 18.0), envoi=5, fondus=(0.25, 0.8), egal=(('haut', 65, 0.7, 0), ('bas', 1100, 0.7, 0)), note='tronc qui grince, ralenti (Peter Cusack)')

    # Le pied : l'orchestre le frappe, la terre lui répond.
    for mes, n in PIEDS:
        s.poser('pieds', le_pas(rng), ici(mes), -44.0 + 18.0 * n, place=(5.0 * (1 - n) * (1 if mes < 11 else -1), 7.0 + 40.0 * (1 - n)), envoi=2 + 4 * (1 - n), fondus=(0.001, 0.8), egal=(('haut', 48, 0.7, 0), ('bas', 1400, 0.7, 0)), note='chute de roche ralentie (northern87)')

    # Le vent ne se lève qu'une fois, et c'est lui qui nous pousse dans le serment ; il tombe dans le blanc.
    s.prise('vent', 'coup_de_vent_03_pins.flac', ici(10.0) - 1.2, -31.0, fondus=(1.8, 1.0), duree=ici(11.5) - ici(10.0) + 1.2, egal=(('haut', 140, 0.7, 0), ('bas', 3600, 0.6, 0)), gestes=((0, -10), (2.4, -4), (4.3, 0), (5.4, -8)), note='pins sous la rafale (NPS/Peter Comley)')

    # Au sommet, un seul coup de tonnerre. Il roule encore quand l'orchestre s'est tu, et il s'éloigne jusqu'à la fin.
    s.prise('orage', 'geant/tonnerre_roule.flac', ici(15) - 1.9, -27.0, duree=19.0, fondus=(0.2, 5.0), egal=(('haut', 42, 0.7, 0), ('cloche', 190, 0.7, 2.0)),
            gestes=((0, -4), (1.9, 0), (4.0, 0), (8.5, 0), (10.5, -4), (13.0, -12), (19.0, -20)), note='un seul coup de tonnerre (National Park Service)')

    # Il est passé : quelques gouttes, et le premier appel, très loin. Personne ne répond ; le cor l'a déjà fait.
    for i, t in enumerate((1.6, 3.1, 4.6, 5.3, 6.6)):
        s.prise('pluie', 'gouttes_feuilles_planche.flac', ici(18.25) + t, rng.uniform(-48, -45), depuis=i + 0.2, duree=0.45, vitesse=rng.uniform(0.42, 0.55), place=(rng.uniform(-8, 8), rng.uniform(4, 9)), envoi=4,
                fondus=(0.006, 0.2), egal=(('bas', 1300, 0.7, 0), ('bas', 2000, 0.7, 0)), note='premières gouttes, ralenties (Bojan Marusic)')
    s.prise('adieu', 'geant/cerf_lointain.flac', ici(19.25) + 1.8, -29.0, depuis=0.25, vitesse=0.75, place=(-16.0, 60.0), envoi=6, fondus=(0.25, 1.2), egal=(('haut', 170, 0.7, 0), ('bas', 2400, 0.7, 0)), note='le brame, au loin (Bojan Marusic)')
    lever_le_pied(s, m)
    # De l'air sur ce qui chante, et rien d'inutile sous le ré le plus grave.
    for bus in s.bus:
        grave = 42 if bus == 'musique.pas' else 36
        filtres = [filtre('haut', grave, 0.7), filtre('haut', grave, 0.7)]
        if bus in ('musique.melodie', 'musique.soir', 'musique.marche', 'musique.choeur', 'musique.fin'):
            filtres.append(filtre('plateau_haut', 2000, 0.7, 5.5))
        s.bus[bus] = filtrer(s.bus[bus], *filtres)
    return s


def pied() -> float:
    """L'instant où tombe le pied, seul, dans le blanc du serment. Le jeu fait commencer la pièce pour qu'un vrai pas de Titan tombe là."""
    return le_geant().seconde((11.5 - 1) * 4)


ZONE = Zone('sentiers_ambre', "Sentiers d'Ambre", ('amber_paths',), calme, passage, pied,
            couches={'soir': ('musique.soir', 'musique.fin'), 'orchestre': ('musique.melodie', 'musique.marche', 'musique.pas'), 'choeur': ('musique.choeur',),
                     'monde': ('appel', 'orage', 'bois', 'vent', 'pluie', 'adieu'), 'geant': ('pieds', 'geant')},
            fin=dict(naissance=0.02, extinction=2.2, force=0.30), credits=CREDITS,
            bete="un cerf d'Europe", moment='un Titan passe au-dessus des pins, et son pied tombe dans le silence')
