"""Les quinze gardiens de donjon. La façon de se battre de chacun est écrite dans sa musique.

Couches : phase1 (tout le combat), phase2 (à mi-combat), phase3 (la fin), chant (la mélodie, que le jeu fait entrer et sortir).
Rien ici n'annonce un coup : la musique suit le combat, elle ne donne pas la solution.
"""
from __future__ import annotations

from ..partition import DESCEND, MONTE, PLAT
from .outils import Cadre
from .regions import VAGUE


def veilleur_oubli() -> Cadre:
    m = Cadre('veilleur_oubli', "Veilleur d'Oubli", 72, """
        Am7 | C | G/B | Em7 | C | Dsus4 | Am7 | C | G/B | Em7 | C | Dsus4 | Am7 | C | G/B | Em7 | C | Dsus4 | Am7 | C | G/B | Dsus2 | C | Dsus4""",
              salle='galerie', notes="La même phrase quatre fois. À chaque fois, un instrument a disparu et personne n'en parle. À la dernière, on les nomme, et tous reviennent.")
    m.nappe(m.voix('voix murmurées', 'grand_choeur_ou', 'phase1', 'nappe', envoi=3), 0.38, voix=3, centre=60)
    m.basses(m.voix('contrebasses', 'contrebasses', 'phase1', 'basse'), 'X...x...', 0.46, centre=36, tenue=0.9)
    m.tambour(m.voix('la consigne', 'bois', 'phase1', 'marche', envoi=2), 'x.o.x.o.', 0.42, note='C4', duree=0.3)
    # Ce qu'il efface, dans l'ordre : la harpe (la porte), les altos (un bruit), le piano (un allié).
    for nom, instr, motif, centre, bouts in (('la porte', 'harpe', '0 2 3 4 3 2 3 2', 45, ((1, 6), (19, 24))), ('un bruit', 'altos_pizz', '- 3 - 2 - 4 - 3', 50, ((1, 12), (19, 24))),
                                             ('un allié', 'piano', '4 - 3 - 5 - 4 -', 52, ((1, 18), (19, 24)))):
        p = m.voix(nom, instr, 'phase1', 'marche', envoi=2)
        for b in bouts:
            m.arpege(p, motif, 0.46, centre=centre, mesures=b)
    m.tambour(m.voix('peau sourde', 'grande_peau', 'phase2', 'frappe', envoi=3), 'X.....x.|X...x...', 0.56)
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'phase2', 'marche', effectif=2), 'X.x.x.xxX.x.x.x.', '0 2 1 0 3 2', 0.50, centre=45)
    m.nappe(m.voix('altos, inquiets', 'altos_trem', 'phase2', 'nappe'), 0.44, voix=2, centre=57)
    m.ostinato(m.voix('violons', 'violons_trem', 'phase3', 'marche', effectif=2), 'x.xxx.x.', '4 5 6 5 4 3', 0.52, centre=57, tenue=1.0)
    m.nappe(m.voix('cuivres', 'trombone', 'phase3', 'nappe', envoi=2), 0.54, voix=3, centre=50, forme=VAGUE)
    m.tambour(m.voix('timbales', 'timbales', 'phase3', 'marche', envoi=2), 'X..x..x.X..x.xxx', 0.56, note='D3', duree=0.8)
    v = m.voix('violoncelle', 'violoncelles', 'chant', 'chant', place=(1.5, 5.5), envoi=1)
    v.chante(1, 'E4:2 C4:1_ A3:1_ | G3:3 C4:1_ | D4:2 B3:2_ | E4:4_ | G4:2 E4:1_ C4:1_ | D4:4_ |', 0.56, phrase=0.16)
    h = m.voix('cor anglais', 'cor_anglais', 'chant', 'chant', envoi=1)
    h.chante(7, 'E4:2 C4:1_ A3:1_ | G4:3 E4:1_ | D4:2 B3:2_ | E4:4_ | G4:2 E4:1_ C4:1_ | D4:4_ |', 0.52, phrase=0.16)
    v.chante(13, 'E4:2 C4:1_ -:1 | G3:3 -:1 | D4:2 -:2 | E4:3_ -:1 | G4:2 -:2 | D4:2 -:2 |', 0.52, phrase=0.10)   # la phrase se troue
    # Un mot, trois fois.
    u = m.voix('le mot', 'violons', 'chant', 'chant', effectif=2)
    u.chante(19, 'E5:1> D5:1 A4:2_ | E5:1> D5:1 G4:2_ | D5:1> G5:1 B4:2_ | E5:1> D5:1 A5:2_ | G5:2 E5:2_ | D5:4_ |', 0.64, phrase=0.14)
    v.chante(19, 'C4:2 E4:2_ | E4:2 C4:2_ | B3:2 D4:2_ | A3:2 E4:2_ | C4:2 G4:2_ | A3:4_ |', 0.54, phrase=0.14)
    return m


def mille_visages() -> Cadre:
    m = Cadre('mille_visages', 'Gardien des Mille Visages', 120, """
        Dsus2 | Dsus2 | C | C | Am7 | Am7 | G/B | Dsus4 | Em7 | Em7 | C | C | G/B | Am7 | Dsus4 | Dsus2 |
        Em7 | C | G/B | Am7 | C | G/B | Dsus4 | Dsus4 | Am7 | C | Em7 | Dsus4""",
              mesure=5, notes="Un registre qui compte jusqu'à cinq et ne tombe jamais juste. Chaque mesure, le même motif revient avec un autre visage.")
    m.basses(m.voix('contrebasses', 'contrebasses', 'phase1', 'basse'), 'X.x.x.X.x.', 0.54, centre=38, tenue=0.7)
    m.ostinato(m.voix('violoncelles, le compte', 'violoncelles_spic', 'phase1', 'marche', effectif=2, placement=0.006), 'X.x.x.X.xx', '0 1 2 0 3 2', 0.54, centre=45)
    m.tambour(m.voix('taikos', 'taiko', 'phase1', 'frappe', envoi=1), 'X..x..X.x.', 0.58, note='C4')
    m.tambour(m.voix('horloge', 'bois', 'phase1', 'lueur', envoi=2), 'xoooo', 0.40, note='C4', duree=0.3)
    # L'appel : sept visages, un seul motif.
    noms = ('trompette', 'hautbois', 'cor', 'clarinette', 'violon_seul', 'trombone', 'flute')
    octaves = (0, 0, -1, 0, 0, -1, 1)
    faces = [m.voix(f'visage {i + 1}', n, 'phase2', 'reponse', envoi=2, place=((-6.0, 4.0, -2.0, 6.0, 0.0, 2.5, -4.5)[i], 9.0)) for i, n in enumerate(noms)]
    motifs = {'Dsus2': 'A4:.5 D5:.5 E5:1 -:3', 'C': 'G4:.5 C5:.5 E5:1 -:3', 'Am7': 'A4:.5 C5:.5 E5:1 -:3', 'G/B': 'G4:.5 B4:.5 D5:1 -:3', 'Dsus4': 'A4:.5 D5:.5 G5:1 -:3', 'Em7': 'G4:.5 B4:.5 E5:1 -:3'}
    for b in range(28):
        i = (b * 3) % 7
        faces[i].chante(b + 1, motifs[m._accord_a(b * 5)] + ' |', 0.62, octave=octaves[i], phrase=0.0, detache=0.95)
    m.tambour(m.voix('grands tambours', 'grande_peau', 'phase2', 'frappe', envoi=2), 'X....X..x.', 0.62)
    m.ostinato(m.voix('altos', 'altos_trem', 'phase2', 'nappe'), 'x....x....', '3 4', 0.48, centre=50, tenue=4.6)
    m.ostinato(m.voix('violons', 'violons_trem', 'phase3', 'marche', effectif=2), 'xxxxxxxxxx', '4 5 6 5 4 5 7 6 5 4', 0.54, centre=57, tenue=1.0)
    m.nappe(m.voix('tous les noms', 'grand_choeur', 'phase3', 'nappe', envoi=2), 0.60, voix=4, centre=62)
    m.tambour(m.voix('timbales', 'timbales', 'phase3', 'marche', envoi=1), 'X.xxx.X.xx', 0.60, note='D3', duree=0.8)
    m.tambour(m.voix('cymbales', 'cymbale', 'phase3', 'lueur', envoi=2), 'x....|.....|.....|.....', 0.72, note='C4', duree=6)
    c = m.voix('cors', 'cor', 'chant', 'chant', effectif=2, justesse=5, envoi=1)
    c.chante(1, 'D4:3 A3:2_ | E4:5_ | G4:3 E4:2_ | C4:5_ | A3:3 C4:2_ | E4:3 G4:2_ | D4:5_ | D4:4 -:1 |', 0.68, phrase=0.12)
    t = m.voix('trompettes', 'trompette', 'chant', 'chant', effectif=2, justesse=4, envoi=1)
    t.chante(9, 'E5:3 B4:2_ | D5:3 G4:2_ | C5:3 E5:2_ | G4:5_ | B4:3 D5:2_ | E5:3 C5:2_ | D5:5_ | A4:4 -:1 |', 0.68, phrase=0.12)
    c.chante(17, 'G4:3 B3:2_ | E4:5_ | D4:3 G4:2_ | E4:5_ | G4:3 C4:2_ | B3:3 D4:2_ | A4:5_ | G4:5_ | E4:3 C4:2_ | E4:3 G4:2_ | B3:3 E4:2_ | D4:4 -:1 |', 0.70, phrase=0.12)
    t.chante(21, 'E5:3 G4:2_ | D5:3 B4:2_ | D5:5_ | A4:5_ | C5:3 E5:2_ | G5:3 E5:2_ | D5:3 B4:2_ | A4:4 -:1 |', 0.68, phrase=0.12)
    return m


def gardien_chaine() -> Cadre:
    tour = 'Dsus2 | C | G/B | Am7 | G | Am7 | C | Asus4'
    m = Cadre('gardien_chaine', 'Le Gardien de la chaîne', 90, ' | '.join([tour] * 4), mesure=3,
              notes="Une passacaille : huit maillons de basse, toujours les mêmes. Au-dessus, des prénoms qu'on appelle, une voix haute, une voix basse.")
    m.basses(m.voix('les maillons', 'contrebasses', 'phase1', 'basse'), 'X.....', 0.56, centre=36)
    m.basses(m.voix('les maillons, violoncelles', 'violoncelles', 'phase1', 'marche'), 'X...x.', 0.48, centre=48, tenue=0.95)
    m.tambour(m.voix('fer', 'fer', 'phase1', 'marche', envoi=2), 'x..o..|..x...', 0.50, note='A3', duree=0.5)
    m.tambour(m.voix('la chaîne tombe', 'grande_peau', 'phase1', 'frappe', envoi=3), 'X.....|....x.', 0.56)
    haute = m.voix('« Jeanne »', 'grand_choeur_a', 'phase1', 'reponse', place=(-5.0, 10.0), envoi=2, options={'effectif': 3})
    basse_ = m.voix('« Pol »', 'grand_choeur_o', 'phase1', 'reponse', place=(5.0, 10.0), envoi=2, options={'effectif': 3})
    for k in range(0, 32, 8):
        haute.chante(k + 1, '-:1 A4:.5 E4:1.5_ | -:3 | -:1 G4:.5 D4:1.5_ | -:3 | -:1 B4:.5 G4:1.5_ | -:3 | -:1 G4:.5 E4:1.5_ | -:3 |', 0.46, phrase=0.0)
        basse_.chante(k + 1, '-:3 | -:1 C4:1.5 -:.5 | -:3 | -:1 A3:1.5 -:.5 | -:3 | -:1 E4:1.5 -:.5 | -:3 | -:1 D4:1.5 -:.5 |', 0.46, phrase=0.0)
    m.arpege(m.voix('violons, course', 'violons_pizz', 'phase2', 'marche'), '2 3 4 5 4 3', 0.48, centre=52, tenue=0.9, accent=2)
    m.tambour(m.voix('taikos', 'taiko', 'phase2', 'marche', envoi=1), 'X..x.x|X..xxx', 0.56, note='C4')
    m.nappe(m.voix('altos', 'altos_trem', 'phase2', 'nappe'), 0.46, voix=2, centre=57)
    m.nappe(m.voix('trombones', 'trombone', 'phase3', 'nappe', envoi=1), 0.58, voix=3, centre=50)
    m.tambour(m.voix('timbales', 'timbales', 'phase3', 'marche', envoi=1), 'X.xx.x', 0.58, note='D3', duree=0.8)
    m.nappe(m.voix('quatre cents voix', 'grand_choeur', 'phase3', 'nappe', envoi=2), 0.60, voix=4, centre=64)
    c = m.voix('cors', 'cor', 'chant', 'chant', effectif=2, justesse=5, envoi=1)
    c.chante(1, 'A3:2 D4:1_ | E4:3_ | D4:2 B3:1_ | C4:3_ | B3:2 D4:1_ | E4:2 C4:1_ | G4:3_ | E4:3_ |', 0.64, phrase=0.14)
    v = m.voix('violons', 'violons', 'chant', 'chant', effectif=2)
    v.chante(9, 'E5:1.5 D5:.5_ A4:1_ | G4:2 C5:1_ | B4:1.5 D5:.5_ G5:1_ | E5:3_ | D5:1.5 B4:.5_ G4:1_ | C5:2 E5:1_ | G5:3_ | E5:3_ |', 0.60, phrase=0.14)
    c.chante(17, 'D4:1 E4:1_ A4:1_ | G4:3_ | G4:1 D4:1_ B3:1_ | E4:3_ | D4:1 G4:1_ B4:1_ | A4:3_ | G4:2 E4:1_ | D4:3_ |', 0.66, phrase=0.14)
    v.chante(25, 'A5:2 E5:1_ | G5:3_ | D5:2 G5:1_ | E5:2 C5:1_ | B5:2 G5:1_ | E5:3_ | E5:2 G5:1_ | A5:3_ |', 0.64, phrase=0.14)
    c.chante(25, 'D4:3 | E4:3_ | D4:3_ | C4:3_ | D4:3_ | E4:3_ | C4:3_ | D4:3_ |', 0.60, phrase=0.10)
    return m


def mere_de_la_pente() -> Cadre:
    m = Cadre('mere_de_la_pente', 'La Mère de la Pente', 180, """
        Am7 | Am7 | Em7 | Em7 | C | G/B | Dsus4 | Dsus2 | Am7 | C | G/B | Em7 | C | Dsus4 | Am7 | Am7 |
        C | C | G/B | G/B | Am7 | Am7 | Em7 | Em7 | C | G/B | Am7 | Em7 | C | Dsus4""",
              mesure=6, salle='flanc', notes="Tout descend, comme une salle qui penche. La mélodie, elle, est une berceuse : elle ne se bat que pour des œufs.")
    m.basses(m.voix('contrebasses', 'contrebasses', 'phase1', 'basse'), 'X.....', 0.52, centre=36)
    m.arpege(m.voix('la pente', 'violoncelles_spic', 'phase1', 'marche', effectif=2), '5 4 3 2 1 0', 0.50, pas=1.0, centre=45, tenue=0.9, accent=3)
    m.tambour(m.voix('pas lourds', 'grande_peau', 'phase1', 'frappe', envoi=3), 'X..o..|x.....', 0.58)
    m.nappe(m.voix('altos', 'altos', 'phase1', 'nappe'), 0.42, voix=2, centre=55)
    m.arpege(m.voix('la pente, violons', 'violons_trem', 'phase2', 'marche', effectif=2), '7 6 5 4 3 2', 0.50, pas=1.0, centre=52, tenue=1.0, accent=3)
    m.tambour(m.voix('taikos', 'taiko', 'phase2', 'frappe', envoi=1), 'X..x.x|X..xxx', 0.58, note='C4')
    g = m.voix('le sol glisse', 'trombone', 'phase2', 'reponse', envoi=1)
    for k in range(4, 31, 4):   # quatre notes qui tombent d'un degré à l'autre
        s = m._accord_a((k - 1) * 6)
        e = [h for h in m.echelle(s, 45) if h < 70][:5]
        for i, h in enumerate(reversed(e[1:5])):
            g.tient(k + i / 4, 1.5, [h], 0.60, forme=DESCEND)
    m.nappe(m.voix('voix', 'grand_choeur', 'phase3', 'nappe', envoi=2), 0.58, voix=3, centre=62)
    m.tambour(m.voix('timbales', 'timbales', 'phase3', 'marche', envoi=1), 'X.xxxx|X.xx.x', 0.60, note='A2', duree=0.8)
    m.ostinato(m.voix('trompettes', 'trompette', 'phase3', 'marche', envoi=1), 'X..x..', '4 3', 0.60, centre=48, tenue=1.8)
    c = m.voix('cor anglais, la berceuse', 'cor_anglais', 'chant', 'chant', envoi=1)
    c.chante(1, 'E4:4 C4:2_ | A3:4_ C4:2_ | B3:4 E4:2_ | D4:6_ | E4:4 G4:2_ | D4:4_ B3:2_ | A3:4 D4:2_ | E4:6_ |', 0.56, phrase=0.16)
    c.chante(9, 'E4:4 C4:2_ | G4:4_ E4:2_ | D4:4 G4:2_ | E4:6_ | G4:4 E4:2_ | D4:4_ A3:2_ | C4:6_ | -:6 |', 0.58, phrase=0.16)
    v = m.voix('violons', 'violons', 'chant', 'chant', effectif=2)
    v.chante(17, 'E5:4 C5:2_ | G5:4_ E5:2_ | D5:4 B4:2_ | G5:6_ | A5:4 E5:2_ | C5:4_ E5:2_ | B4:4 E5:2_ | D5:6_ | G5:4 E5:2_ | D5:4_ G5:2_ | E5:4 C5:2_ | B4:6_ | C5:4 E5:2_ | D5:6_ |', 0.60, phrase=0.16)
    return m


def portier_du_sas() -> Cadre:
    m = Cadre('portier_du_sas', 'Le Portier du sas', 80, """
        Dsus2 | Dsus2 | Am7 | Am7 | C | C | Em7 | Dsus4 | Dsus2 | G/B | Am7 | C | Em7 | Em7 | C | G/B | Am7 | C | Dsus4 | Dsus2""",
              salle='flanc', notes="Un scaphandre vide respire toujours. Il ferme : chaque porte tombe sur le premier temps, et ce qui sonnait s'arrête net.")
    s = m.voix('le scaphandre', 'souffle', 'phase1', 'lueur', envoi=1)
    for k in range(1, 21):
        s.tient(k, 1.8, ['A3'], 0.46)
        s.tient(k + 0.5, 1.6, ['D3'], 0.38)
    m.tambour(m.voix('les portes', 'coup', 'phase1', 'frappe', envoi=2), 'X...|....|X...|..x.', 0.62, note='D2', duree=3.0)
    m.basses(m.voix('contrebasses', 'contrebasses', 'phase1', 'basse'), 'X.xx....', 0.54, centre=36, tenue=0.7)
    m.ostinato(m.voix('tuba', 'tuba', 'phase1', 'marche', envoi=1), 'X.....x.', '0 0', 0.56, centre=38, tenue=1.2)
    m.arpege(m.voix('bulles', 'marimba', 'phase1', 'lueur', envoi=4), '- - - 5 - 6 - - - - 7 - - - - -', 0.36, centre=50, tenue=0.9)
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'phase2', 'marche', effectif=2), 'X.xxX.xxX.xx....', '0 1 2 0 2 1', 0.54, centre=45)
    m.tambour(m.voix('verrous', 'timbales', 'phase2', 'frappe', envoi=1), 'X.......X.x.....', 0.62, note='D3')
    m.tambour(m.voix('écrous', 'fer', 'phase2', 'lueur', envoi=2), '..x..x....x..x..', 0.50, note='D4', duree=0.4)
    m.nappe(m.voix('trombones', 'trombone', 'phase2', 'nappe', envoi=1), 0.56, voix=2, centre=47, forme=DESCEND)
    m.ostinato(m.voix('violons', 'violons_trem', 'phase3', 'marche', effectif=2), 'x.xxx.x.x.xx....', '4 5 6 5', 0.54, centre=57, tenue=1.0)
    m.tambour(m.voix('taikos', 'taiko', 'phase3', 'marche', envoi=1), 'X.xxX.xxX.xxxxxx', 0.58, note='C4')
    m.nappe(m.voix('voix', 'grand_choeur', 'phase3', 'nappe', envoi=2), 0.56, voix=3, centre=57)
    c = m.voix('cors', 'cor', 'chant', 'chant', effectif=2, justesse=5, envoi=2)
    c.chante(3, 'E4:2 C4:1_ A3:1_ | E4:3_ -:1 | G4:2 E4:1_ C4:1_ | G4:3_ -:1 | B3:2 D4:1_ G4:1_ | A4:3_ -:1 |', 0.66, phrase=0.14)
    v = m.voix('voix, plus haut', 'grand_choeur_o', 'chant', 'chant', envoi=3, options={'effectif': 7})
    v.chante(9, 'A4:2 D5:2_ | B4:2 G4:2_ | E4:2 A4:2_ | G4:4_ | B4:2 E5:2_ | D5:2 B4:2_ | C5:2 G4:2_ | D5:4_ | C5:2 A4:2_ | E4:2 G4:2_ | A4:4_ | A4:3 -:1 |', 0.60, phrase=0.14)
    return m


def choeur_noye() -> Cadre:
    m = Cadre('choeur_noye', 'Le Chœur noyé', 75, ' | '.join(['Am7 | C:2 G/B:2'] * 11 + ['Am7 | Dsus4']),
              salle='vallee', notes="Un canon à trois entrées, quatre fois : douze voix. La chanson va vers sa fin, hésite, et recommence. Sa dernière note n'est jamais dans la boucle : c'est la victoire qui la donne.")
    # Trois segments de deux mesures qui vont ensemble : la même mélodie s'accompagne elle-même.
    segments = ('A4:3 G4:1_ | E4:2 D4:2_ |', 'C5:2 D5:1_ C5:1_ | G4:4_ |', 'E5:3 C5:1_ | C5:2 B4:2_ |')
    groupes = (('hautes', 'grand_choeur_a', 'phase1', 0, ((-5.0, 12.0), (0.0, 13.0), (5.0, 12.0)), 0.50), ('graves', 'grand_choeur_o', 'phase1', -1, ((-7.0, 14.0), (1.5, 15.0), (7.0, 14.0)), 0.50),
               ('claires', 'grand_choeur', 'phase2', 1, ((-4.0, 18.0), (0.5, 19.0), (4.0, 18.0)), 0.46), ('toutes proches', 'soliste', 'phase3', 0, ((-2.5, 5.0), (0.0, 4.5), (2.5, 5.0)), 0.52))
    for nom, instr, couche, octave, places, nuance in groupes:
        for v in range(3):
            qui = ('soliste', 'soliste_ou', 'soliste_autre')[v] if instr == 'soliste' else instr   # trois personnes, pas trois fois la même
            p = m.voix(f'{nom} {v + 1}', qui, couche, 'reponse' if couche == 'phase1' else 'nappe', place=places[v], envoi=3, options={} if instr == 'soliste' else {'effectif': 3})
            for k in range(11):   # la douzième fois, les voix se taisent l'une après l'autre
                p.chante(1 + 2 * k, segments[(k - v) % 3], nuance, octave=octave, phrase=0.10)
    fin = m.voix('la dernière', 'soliste', 'phase1', 'chant', place=(0.0, 4.5), envoi=3)
    fin.chante(23, 'C5:2 D5:1_ C5:1_ | G4:3_ -:1 |', 0.46, phrase=0.10)
    m.basses(m.voix('contrebasses', 'contrebasses', 'phase1', 'basse'), 'x', 0.44, centre=36)
    r = m.voix('cloche rouillée', 'cloche_rouillee', 'phase1', 'lueur', envoi=4)
    for k in range(1, 24, 6):
        r.tient(k, 7, ['A3'], 0.46)
    m.tambour(m.voix('la marée', 'grande_peau', 'phase2', 'frappe', envoi=3), 'X...x...|X...x.x.', 0.58)
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'phase2', 'marche', effectif=2), 'X.x.x.x.X.x.x.xx', '0 1 2 3 2 1', 0.52, centre=45)
    m.tambour(m.voix('trois fois le même coup', 'taiko', 'phase2', 'marche', envoi=1), 'X.......x.......|....X.......x...', 0.56, note='C4')
    m.ostinato(m.voix('violons', 'violons_trem', 'phase3', 'marche', effectif=2), 'x.x.', '4 5 6 5', 0.52, centre=57, tenue=1.8)
    m.tambour(m.voix('timbales', 'timbales', 'phase3', 'marche', envoi=2), 'X..xx..xX..xx.xx', 0.58, note='A2', duree=0.8)
    m.nappe(m.voix('trombones', 'trombone', 'phase3', 'nappe', envoi=1), 0.56, voix=2, centre=48)
    c = m.voix('cors', 'cor', 'chant', 'chant', effectif=2, justesse=5, envoi=2)
    c.chante(7, 'A3:4 | C4:2 D4:2_ | E4:4_ | G4:2 D4:2_ | C4:4_ | E4:2 D4:2_ |', 0.64, phrase=0.12)
    c.chante(15, 'E4:4 | G4:2 G4:2 | A4:4_ | G4:2 D4:2_ | E4:4_ | C4:2 B3:2_ |', 0.68, phrase=0.12)
    return m


def habit_vide() -> Cadre:
    m = Cadre('habit_vide', "L'Habit vide", 120, """
        Am | Am | Em7 | Em7 | C | C | Dsus4 | Asus4 | Am | Am | C | G/B | C | Am7 | Dsus4 | Asus4 |
        C | C | G/B | G/B | Am7 | Am7 | Em7 | Em7 | C | G/B | Am7 | Em7 | C | Dsus4 | Asus4 | Asus4 | Am | Em7 | C | G/B | Am7 | C | Dsus4 | Asus4""",
              mesure=3, salle='veillee', notes="Une valse de salle à manger, très polie. Elle tourne autour de sa fin sans jamais la jouer : personne ne se lève de table.")
    m.basses(m.voix('contrebasse', 'contrebasses_pizz', 'phase1', 'basse'), 'X..', 0.54, centre=38)
    m.ostinato(m.voix('altos pincés', 'altos_pizz', 'phase1', 'marche'), '.xx', '2 3', 0.46, centre=50)
    m.nappe(m.voix('accordéon', 'accordeon', 'phase1', 'nappe'), 0.38, voix=3, centre=60)
    m.tambour(m.voix('couverts', 'bois', 'phase1', 'lueur', envoi=1), '..o|...|.o.|...', 0.42, note='A4', duree=0.3)
    p = m.voix('piano', 'piano', 'phase1', 'reponse', envoi=1)
    p.chante(1, 'E5:1. A5:1. E5:1. | C5:3 | D5:1. G5:1. D5:1. | B4:3 | E5:1. G5:1. E5:1. | C5:3 | A4:1. D5:1. G5:1. | E5:3 |', 0.44, phrase=0.10)
    p.chante(17, 'G5:1. E5:1. C5:1. | E5:3 | D5:1. B4:1. G4:1. | D5:3 | E5:1. C5:1. A4:1. | C5:3 | B4:1. E5:1. G5:1. | E5:3 |', 0.44, phrase=0.10)
    m.tambour(m.voix('la chaise', 'metal', 'phase2', 'lueur', envoi=1), '...|...|...|x..', 0.44, note='A4', duree=1.6)
    m.tambour(m.voix('talons', 'grande_peau', 'phase2', 'frappe', envoi=2), 'X..|x..', 0.58)
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'phase2', 'marche', effectif=2), 'X.xxxx', '0 2 3 2 1', 0.52, centre=45)
    m.ostinato(m.voix('cors', 'cor', 'phase2', 'nappe'), '.xx', '2 2', 0.50, centre=45, tenue=0.7)
    m.ostinato(m.voix('violons', 'violons_trem', 'phase3', 'marche', effectif=2), 'xxxxxx', '4 5 6 7 6 5', 0.54, centre=57, tenue=1.0)
    m.tambour(m.voix('timbales', 'timbales', 'phase3', 'marche', envoi=1), 'X.xxxx|X.x.x.', 0.58, note='A2', duree=0.7)
    m.ostinato(m.voix('trombones', 'trombone', 'phase3', 'nappe', envoi=1), 'X..x..', '1 2', 0.60, centre=40, tenue=1.8)
    m.nappe(m.voix('la tablée', 'grand_choeur', 'phase3', 'nappe', envoi=2), 0.54, voix=3, centre=62)
    c = m.voix('clarinette', 'clarinette', 'chant', 'chant', envoi=1)
    c.chante(1, 'E4:2 A4:1_ | C5:3_ | B4:2 G4:1_ | E4:3_ | G4:2 C5:1_ | E5:3_ | D5:2 A4:1_ | B4:2_ E4:1_ |', 0.58, phrase=0.14)
    c.chante(9, 'E4:2 A4:1_ | C5:2_ E5:1_ | G5:2 E5:1_ | D5:3_ | C5:2 G4:1_ | A4:3_ | D5:2 G4:1_ | A4:3_ |', 0.58, phrase=0.14)
    v = m.voix('violon', 'violon_seul', 'chant', 'chant', envoi=1)
    v.chante(17, 'G5:2 E5:1_ | C5:3_ | D5:2 G5:1_ | B4:3_ | A4:2 E5:1_ | C5:3_ | B4:2 D5:1_ | E5:3_ | G5:2 C5:1_ | D5:3_ | E5:2 A4:1_ | G4:3_ | C5:2 E5:1_ | D5:2 A5:1_ | E5:3_ | E5:3~ |', 0.60, phrase=0.16)
    c.chante(33, 'E4:2 A4:1_ | B4:2 G4:1_ | C5:2 E5:1_ | D5:3_ | C5:2 A4:1_ | G4:2 C5:1_ | D5:2 A4:1_ | B4:2_ E4:1_ |', 0.60, phrase=0.14)
    v.chante(33, 'C5:3 | E5:3_ | G5:3_ | B4:2 D5:1_ | E5:3_ | E5:2 G5:1_ | A5:3_ | E5:3_ |', 0.56, phrase=0.10)
    return m


def rature() -> Cadre:
    m = Cadre('rature', 'La Rature', 90, """
        Am7 | C | G/B | Em7 | C | Am7 | Dsus4 | Dsus2 | Dsus4 | Asus4 | Dsus2 | Dsus4 | Asus4 | Dsus2 | Dsus4 | Asus4 |
        D5 | A5 | D5 | A5 | D5 | A5 | C:2 G/B:2 | Dsus4""",
              salle='galerie', notes="Il raye des mots, la musique perd des notes : six, puis quatre, puis trois. Aux deux dernières mesures, on les crie ensemble et tout revient.")
    m.basses(m.voix('contrebasses', 'contrebasses', 'phase1', 'basse'), 'X..x..x.', 0.52, centre=38, tenue=0.8)
    m.ostinato(m.voix('la plume', 'violons_pizz', 'phase1', 'marche'), 'x.xxx.xx', '3 4 5 4 3 2', 0.46, centre=52)
    m.tambour(m.voix('la plume gratte', 'bois', 'phase1', 'lueur', envoi=2), 'o.-o..o-', 0.40, note='C4', duree=0.3)
    m.nappe(m.voix('altos', 'altos', 'phase1', 'nappe', envoi=1), 0.40, voix=2, centre=56)
    t = m.voix('la rature', 'violoncelles_trem', 'phase1', 'reponse', envoi=1)
    for k in (8, 16, 22):   # un grand trait sec, puis des notes en moins
        t.tient(k + 0.5, 2, ['A2', 'E3'], 0.62, forme=MONTE)
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'phase2', 'marche', effectif=2), 'X.xxx.xxX.xxx.x.', '0 1 2 0 1 0 2', 0.52, centre=45)
    m.tambour(m.voix('tampon', 'grande_peau', 'phase2', 'frappe', envoi=2), 'X.......X..x....', 0.62)
    m.tambour(m.voix('taikos', 'taiko', 'phase2', 'marche', envoi=1), '....x.x.....x.xx', 0.54, note='C4')
    m.nappe(m.voix('trombones', 'trombone', 'phase3', 'nappe', envoi=1), 0.56, voix=2, centre=50)
    m.ostinato(m.voix('violons', 'violons_trem', 'phase3', 'marche', effectif=2), 'x.x.', '4 5 6 5', 0.54, centre=57, tenue=1.8)
    m.tambour(m.voix('timbales', 'timbales', 'phase3', 'marche', envoi=1), 'X.xxX.x.X.xxX.xx', 0.58, note='D3', duree=0.8)
    m.nappe(m.voix('voix', 'grand_choeur', 'phase3', 'nappe', envoi=2), 0.54, voix=3, centre=62)
    h = m.voix('hautbois', 'hautbois', 'chant', 'chant', envoi=1)
    h.chante(1, 'E5:1.5 D5:.5_ C5:1_ B4:1_ | G4:2 E5:2_ | D5:1.5 C5:.5_ B4:1_ G4:1_ | E5:3 -:1 | G5:1.5 E5:.5_ D5:1_ C5:1_ | A4:2 C5:2_ | D5:4_ | -:4 |', 0.56, phrase=0.14)
    h.chante(9, 'G5:1.5 E5:.5_ D5:1_ A4:1_ | D5:2 E5:2_ | A5:1.5 G5:.5_ E5:1_ D5:1_ | G5:3 -:1 | E5:1.5 D5:.5_ A4:2_ | E5:2 A5:2_ | D5:4_ | -:4 |', 0.56, phrase=0.14)
    v = m.voix('violoncelle', 'violoncelles', 'chant', 'chant', place=(1.0, 5.0), envoi=1)
    v.chante(17, 'D4:3 A3:1_ | E4:4_ | A3:3 D4:1_ | E4:4_ | A4:2 D4:2_ | E4:3 -:1 |', 0.60, phrase=0.14)
    c = m.voix('ensemble', 'trompette', 'chant', 'chant', effectif=2, envoi=1)
    c.chante(23, 'C5:1> E5:1> D5:1> B4:1> | G5:2> A4:1 -:1 |', 0.74, phrase=0.0)
    return m


def noeud_de_rouille() -> Cadre:
    m = Cadre('noeud_de_rouille', 'Nœud de rouille', 60, """
        Am | Am | Em | Em | C | C | G/B | Am | Am | Am | C | G/B | Am7 | Em7 | Dsus4 | Asus4 | C | G/B | Am | Asus4""",
              salle='flanc', notes="Il pousse quand on ne regarde pas. Chaque nappe enfle dans le dos de la précédente ; aucune n'a de début qu'on puisse montrer du doigt.")
    m.nappe(m.voix('ça pousse', 'violoncelles_trem', 'phase1', 'nappe'), 0.52, voix=2, centre=43, forme=MONTE)
    b = m.voix('contrebasses', 'contrebasses', 'phase1', 'basse')
    m.basses(b, 'x', 0.52, centre=33)
    r = m.voix('la rouille', 'cloche_rouillee', 'phase1', 'reponse', envoi=3)
    for k, h in ((1, 'A3'), (4, 'E4'), (7, 'D4'), (10, 'A3'), (13, 'E4'), (16, 'D4'), (19, 'A3')):
        r.tient(k + 0.5, 6, [h], 0.52)
    m.nappe(m.voix('métal frotté', 'metal', 'phase1', 'lueur', envoi=1), 0.46, voix=1, centre=57, forme=VAGUE)
    m.tambour(m.voix('un cœur', 'grande_peau', 'phase1', 'frappe', envoi=3), 'X.x.....', 0.54)
    m.tambour(m.voix('limes', 'caisse_claire', 'phase2', 'lueur', envoi=2), '..x.xx....x.x.x.', 0.40, note='C4', duree=0.4)
    m.tambour(m.voix('taikos', 'taiko', 'phase2', 'frappe', envoi=1), 'X..x..x.x..x....|X..x..x.x..xx.xx', 0.58, note='C4')
    m.ostinato(m.voix('trombones', 'trombone', 'phase2', 'marche', envoi=1), 'X...x...', '1 2', 0.60, centre=36, tenue=1.8)
    m.nappe(m.voix('altos', 'altos_trem', 'phase2', 'nappe'), 0.50, voix=2, centre=55, forme=MONTE)
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'phase3', 'marche', effectif=2), 'XxxXxxXxxXxx', '0 1 2 0 2 1', 0.56, centre=45)
    m.nappe(m.voix('voix', 'grand_choeur', 'phase3', 'nappe', envoi=2), 0.58, voix=4, centre=58, forme=MONTE)
    m.tambour(m.voix('timbales', 'timbales', 'phase3', 'marche', envoi=1), 'X..x..X..xxx', 0.60, note='A2', duree=0.8)
    f = m.voix('basson, premier couplet', 'basson', 'chant', 'chant', envoi=1)
    f.chante(3, 'E3:2 G3:1_ B3:1_ | B3:3_ A3:.5_ G3:.5_ | G3:2 E3:2_ | C3:4_ | D3:2 G3:2_ | A3:4_ |', 0.60, phrase=0.16)
    c = m.voix('cors, second couplet', 'cor', 'chant', 'chant', effectif=2, envoi=1)
    c.chante(11, 'E4:2 G4:2_ | D4:3 B3:1_ | C4:2 E4:2_ | G4:3 E4:1_ | D4:4_ | E4:4_ | G4:2 E4:2_ | D4:2 B3:2_ | C4:4_ | -:4 |', 0.64, phrase=0.16)
    return m


def armure_de_coulee() -> Cadre:
    m = Cadre('armure_de_coulee', "L'Armure de coulée", 100, """
        Am | Am:2 Dsus4:2 | Em | Am | C | G | Am | Asus4 | Am | C | G/B | Am | Em7 | C | Dsus4 | Asus4 | C | G | Am | Em | C | G/B | Dsus4 | Asus4""",
              notes="Les gestes du métier, toujours dans le même ordre : ouvrir la vanne de gauche, fermer celle de droite, taper deux fois sur le tuyau.")
    m.tambour(m.voix('vanne de gauche', 'metal', 'phase1', 'reponse', place=(-8.0, 8.0), envoi=1), 'x...', 0.52, note='A3', duree=0.9)
    m.tambour(m.voix('vanne de droite', 'metal', 'phase1', 'reponse', place=(8.0, 8.0), envoi=1), '.x..', 0.52, note='E3', duree=0.9)
    m.tambour(m.voix('deux coups sur le tuyau', 'fer', 'phase1', 'marche', place=(0.0, 6.0), envoi=2, options={'tenue': 0.7}), '....xx..', 0.62, note='E4', duree=0.5)
    m.tambour(m.voix('le pilon', 'timbales', 'phase1', 'frappe', envoi=1), 'X.....X.', 0.62, note='A2')
    m.basses(m.voix('contrebasses', 'contrebasses', 'phase1', 'basse'), 'X..x..x.', 0.54, centre=33, tenue=0.8)
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'phase1', 'marche', effectif=2), 'X.x.xx.x', '0 1 0 2 1', 0.52, centre=45)
    m.tambour(m.voix('taikos', 'taiko', 'phase2', 'marche', envoi=1), 'X.xx..x.X.xx..xx', 0.56, note='C4')
    m.ostinato(m.voix('trombones', 'trombone', 'phase2', 'nappe', envoi=1), 'X..x..X.', '1 2 1', 0.60, centre=40, tenue=1.8)
    m.tambour(m.voix('grands tambours', 'grande_peau', 'phase2', 'frappe', envoi=2), 'X...x...|X...x.x.', 0.62)
    m.ostinato(m.voix('altos, étincelles', 'altos_trem', 'phase3', 'marche', effectif=2), 'x.x.', '4 5 6 5', 0.54, centre=50, tenue=1.8)
    m.nappe(m.voix('voix', 'grand_choeur', 'phase3', 'nappe', envoi=2), 0.58, voix=3, centre=57)
    m.tambour(m.voix('toutes les enclumes', 'fer', 'phase3', 'marche', place=(3.0, 9.0), envoi=2), 'x.xxx.xx', 0.60, note='A3', duree=0.4)
    m.tambour(m.voix('caisses', 'caisse_claire', 'phase3', 'marche', envoi=1), 'x.xxx.xxx.xxxxxx', 0.50, note='C4', duree=0.4)
    c = m.voix('cors', 'cor', 'chant', 'chant', effectif=2, justesse=5, envoi=1)
    c.chante(1, 'A3:1 A3:.5 C4:.5 E4:2_ | A3:1 A3:.5 C4:.5 D4:2_ | B3:1 E4:1 G4:1.5_ E4:.5_ | A3:3 -:1 | C4:1 C4:.5 E4:.5 G4:2_ | D4:1 B3:1 G3:2_ | C4:1 E4:1 D4:1_ C4:1_ | A3:3 -:1 |', 0.68, phrase=0.10)
    t = m.voix('trompettes', 'trompette', 'chant', 'chant', effectif=2, justesse=4, envoi=1)
    t.chante(9, 'E4:1 E4:.5 A4:.5 C5:2_ | G4:1 C5:1 E5:2_ | D5:1.5 B4:.5_ G4:2_ | A4:3 -:1 | B4:1 E5:1 D5:2_ | C5:1 E5:1 G4:2_ | A4:2 D5:2_ | E5:3 -:1 |', 0.68, phrase=0.10)
    c.chante(17, 'E4:2 G4:2_ | D4:2 B3:2_ | C4:2 E4:2_ | G4:2 E4:2_ | G4:1 E4:1 C4:2_ | D4:1 G4:1 B3:2_ | D4:2 A4:2_ | E4:3 -:1 |', 0.70, phrase=0.12)
    t.chante(21, 'G4:1 C5:1 E5:2_ | D5:1 B4:1 D5:2_ | G5:2 D5:2_ | E5:3 -:1 |', 0.70, phrase=0.12)
    return m


def derniere_veilleuse() -> Cadre:
    phrase = 'Dsus2 | C | G/B | Am7 | C | Em7 | Dsus4 | Dsus2'
    m = Cadre('derniere_veilleuse', 'La Dernière Veilleuse', 96, ' | '.join([phrase, 'Em7 | C | G/B | Dsus2 | Am7 | C | Dsus4 | Dsus2', phrase, 'C | G/B | Am7 | Em7 | C | G/B | Asus4 | Asus4',
                                                                          'Dsus2 | Em7 | C | G/B | Am7 | C | Dsus4 | Dsus4', phrase]),
              mesure=2, salle='flanc', notes="Un pas en avant, un pas en arrière, jamais trois. La boucle dure une minute : trois tours font les trois minutes de son épreuve.")
    m.basses(m.voix('un pas en avant', 'contrebasses_pizz', 'phase1', 'basse'), 'X.', 0.56, centre=38)
    m.ostinato(m.voix('un pas en arrière', 'altos_pizz', 'phase1', 'marche'), '.x', '2', 0.48, centre=50)
    m.tambour(m.voix('la lance', 'bois', 'phase1', 'marche', envoi=3), 'x...|....', 0.48, note='C4', duree=0.4)
    m.nappe(m.voix('altos', 'altos', 'phase1', 'nappe', envoi=1), 0.38, voix=2, centre=57)
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'phase2', 'marche', effectif=2), 'X.xxX.x.', '0 1 2 0 2', 0.50, centre=45)
    m.tambour(m.voix('peaux', 'grande_peau', 'phase2', 'frappe', envoi=2), 'X...x...', 0.58)
    m.tambour(m.voix('taikos', 'taiko', 'phase2', 'marche', envoi=1), '..x.xx..', 0.52, note='C4')
    m.ostinato(m.voix('violons', 'violons_trem', 'phase3', 'marche', effectif=2), 'x.x.', '4 5', 0.52, centre=57, tenue=1.0)
    m.nappe(m.voix('les anciennes veilleuses', 'grand_choeur_o', 'phase3', 'nappe', envoi=3, options={'effectif': 7}), 0.54, voix=3, centre=62)
    m.tambour(m.voix('timbales', 'timbales', 'phase3', 'marche', envoi=1), 'X.xxX.xx', 0.56, note='D3', duree=0.7)
    c = m.voix('cor', 'cor', 'chant', 'chant', envoi=1)
    c.chante(1, 'D4:1.5 E4:.5_ | G4:2_ | D4:1 B3:1_ | C4:2_ | E4:1 G4:1_ | B3:2_ | D4:2_ | A3:2_ |', 0.62, phrase=0.14)
    v = m.voix('violon', 'violon_seul', 'chant', 'chant', envoi=1)
    v.chante(9, 'B4:1.5 D5:.5_ | E5:2_ | D5:1 G5:1_ | E5:2_ | C5:1 A4:1_ | G4:2_ | A4:1 D5:1_ | E5:2_ |', 0.58, phrase=0.16)
    c.chante(17, 'D4:1.5 E4:.5_ | G4:2_ | D4:1 B3:1_ | E4:2_ | G4:1 C5:1_ | B4:2_ | A4:2_ | A4:2~ |', 0.64, phrase=0.14)
    v.chante(25, 'G5:1.5 E5:.5_ | D5:2_ | C5:1 E5:1_ | G5:2_ | E5:1.5 C5:.5_ | B4:2_ | E5:2_ | D5:2_ |', 0.60, phrase=0.16)
    k = m.voix('violoncelle', 'violoncelles', 'chant', 'chant', place=(1.5, 5.5))
    k.chante(33, 'A3:1.5 D4:.5_ | E4:1 G4:1_ | E4:1 C4:1_ | D4:2_ | E4:1 A4:1_ | G4:2_ | D4:2_ | D4:2~ |', 0.60, phrase=0.16)
    c.chante(41, 'D4:1.5 E4:.5_ | G4:2_ | G4:1 D4:1_ | E4:2_ | C4:1 G4:1_ | G4:1 E4:1_ | D4:2_ | D4:2~ |', 0.66, phrase=0.14)
    v.chante(41, 'A4:2 | C5:2_ | B4:1 D5:1_ | C5:2_ | E5:2_ | B4:1 E5:1_ | G5:1 D5:1_ | E5:2_ |', 0.56, phrase=0.12)
    return m


def gardien_du_pont() -> Cadre:
    m = Cadre('gardien_du_pont', 'Le Gardien du pont', 120, """
        Dsus4 | Dsus4 | Asus4 | Asus4 | Dsus2 | C | G/B | Am7 | C | G/B | Am7 | Dsus4 | Dsus2 | C | G | Asus4 |
        Em7 | C | G/B | Dsus4 | Am7 | C | Dsus4 | Dsus4 | Dsus2 | C | G/B | Am7 | C | G/B | Dsus4 | Dsus4""",
              salle='vallee', notes="Du grand théâtre au-dessus du vide : un cri d'opéra, puis trois notes polies pour la dame qui passe. À chaque reprise, une planche manque dans le rythme.")
    # Le grand cri.
    r = m.voix('roulement', 'timbales_roulement', 'phase1', 'frappe', envoi=2)
    for k in (1, 23, 31):
        r.tient(k, 7.5, ['D3'], 0.66, forme=MONTE if k > 1 else DESCEND)
    m.tambour(m.voix('cymbales', 'cymbale', 'phase1', 'lueur', envoi=2), 'x...|....|....|....|....|....|....|....', 0.72, note='C4', duree=7)
    # Les planches : il en manque une de plus toutes les huit mesures.
    planches = 'xxxxxxxx|' * 8 + 'xxxxx.xx|' * 8 + 'xx.xx.xx|' * 8 + 'xx.xx.x.|' * 8
    m.ostinato(m.voix('les planches', 'marimba', 'phase1', 'marche', envoi=1), planches.rstrip('|'), '1 2 3 2 4 3 2 3', 0.48, centre=45, tenue=1.0)
    m.basses(m.voix('contrebasses', 'contrebasses', 'phase1', 'basse'), 'X...x...', 0.52, centre=38, tenue=0.7)
    m.ostinato(m.voix('altos', 'altos_pizz', 'phase1', 'marche'), '.x.x', '2 3', 0.46, centre=50)
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'phase2', 'marche', effectif=2), 'X.xxX.xxX.xxX.x.', '0 2 1 0 3 2', 0.52, centre=45)
    m.tambour(m.voix('grands tambours', 'grande_peau', 'phase2', 'frappe', envoi=2), 'X.....x.|X...x...', 0.62)
    m.nappe(m.voix('cordes au vent', 'altos_trem', 'phase2', 'nappe', envoi=2), 0.46, voix=2, centre=60, forme=VAGUE)
    m.ostinato(m.voix('violons', 'violons_trem', 'phase3', 'marche', effectif=2), 'x.x.', '4 5 6 7', 0.54, centre=57, tenue=1.8)
    m.tambour(m.voix('taikos', 'taiko', 'phase3', 'marche', envoi=1), 'X.xxX.xxX.xxXxxx', 0.56, note='C4')
    m.nappe(m.voix('le public', 'grand_choeur', 'phase3', 'nappe', envoi=3), 0.58, voix=4, centre=62)
    t = m.voix('trombones', 'trombone', 'chant', 'chant', effectif=2, justesse=5, envoi=2)
    # « Il est tombé ! Tout est tombé ! »
    t.chante(1, 'D4:.5> D4:.5> D4:2> A3:1_ | -:4 | E4:.5> E4:.5> E4:2> A3:1_ | -:4 |', 0.72, phrase=0.0)
    f = m.voix('« bonjour madame »', 'basson', 'chant', 'chant', sec=0.1)
    f.chante(2, '-:1 A3:.5. D4:.5. E4:1. -:1 |', 0.50, phrase=0.0)
    f.chante(4, '-:1 D4:.5. E4:.5. A3:1. -:1 |', 0.50, phrase=0.0)
    c = m.voix('cors', 'cor', 'chant', 'chant', effectif=2, justesse=5, envoi=1)
    c.chante(5, 'A3:2 D4:2_ | E4:3 G4:1_ | D4:2 B3:2_ | C4:4_ | G4:2 E4:2_ | D4:3 G4:1_ | E4:2 C4:2_ | D4:4_ |', 0.68, phrase=0.14)
    v = m.voix('violons, grand air', 'violons', 'chant', 'chant', effectif=2)
    v.chante(13, 'A4:1 D5:1_ E5:2_ | G5:3 E5:1_ | D5:2 B4:2_ | E5:4_ | G5:2 B4:2_ | C5:3 E5:1_ | D5:2 G5:2_ | A5:4_ | E5:2 C5:2_ | G5:3 E5:1_ | D5:4_ | -:4 |', 0.62, phrase=0.16)
    t.chante(23, 'D4:.5> D4:.5> D4:2> A3:1_ | -:4 |', 0.74, phrase=0.0)
    f.chante(24, '-:1 A3:.5. D4:.5. G4:1. -:1 |', 0.50, phrase=0.0)
    c.chante(25, 'A3:2 D4:2_ | E4:3 G4:1_ | G4:2 D4:2_ | E4:4_ | G4:2 C4:2_ | B3:2 D4:2_ | A4:4_ | A4:3~ -:1 |', 0.70, phrase=0.14)
    v.chante(25, 'E5:4 | G5:4_ | D5:2 G5:2_ | A5:4_ | E5:2 G5:2_ | D5:4_ | G5:4_ | A5:3_ -:1 |', 0.62, phrase=0.12)
    return m


def echo_de_la_balise() -> Cadre:
    m = Cadre('echo_de_la_balise', "L'Écho de la balise", 90, """
        Am7 | Am7 | C | C | G/B | G/B | Dsus4 | Dsus4 | Em7 | Em7 | C | C | Am7 | Am7 | Dsus2 | Dsus2 | C | G/B | Am7 | Em7 | C | G/B | Dsus4 | Dsus4""",
              salle='vallee', notes="« Tout va bien », dit-il. Tout ce qui sonne à gauche revient à droite un temps plus tard, plus fort. Seul le violon ne se répète jamais : l'écho ne sait pas lui répondre.")
    m.basses(m.voix('contrebasses', 'contrebasses', 'phase1', 'basse'), 'X..x....', 0.52, centre=36, tenue=0.9)
    m.nappe(m.voix('voix', 'grand_choeur_ou', 'phase1', 'nappe', envoi=4), 0.42, voix=3, centre=60)
    b = m.voix('trois brefs, un long', 'timbales', 'phase1', 'frappe', envoi=3)
    for k in range(1, 25, 2):
        for t, d in ((0, 0.4), (0.5, 0.4), (1.0, 0.4), (1.5, 2.0)):
            b.tient(k + t / 4, d, ['A2'], 0.60 if d > 1 else 0.50, forme=PLAT, vif=True)

    def avec_echo(nom, instr, couche, role, mesure, texte, nuance, octave=0, retard=1.0):
        g = m.voix(nom, instr, couche, role, place=(-7.0, 8.0), envoi=2)
        d = m.voix(f'{nom}, écho', instr, couche, role, place=(7.0, 10.0), envoi=3)
        g.chante(mesure, texte, nuance, octave=octave, phrase=0.0)
        d.chante(mesure, texte, min(0.95, nuance + 0.12), octave=octave, phrase=0.0)
        for e in d.evenements:
            e.debut += retard

    # Chaque appel tient dans deux temps : la réponse a la place de tomber juste après.
    avec_echo('le phare', 'trompette', 'phase1', 'reponse', 1,
              'E5:.5 E5:.5 -:3 | -:4 | G4:.5 G4:.5 -:3 | -:4 | D5:.5 D5:.5 -:3 | -:4 | A4:.5 A4:.5 -:3 | -:4 | B4:.5 B4:.5 -:3 | -:4 | G4:.5 G4:.5 -:3 | -:4 | C5:.5 C5:.5 -:3 | -:4 | E5:.5 E5:.5 -:3 | -:4 |', 0.56)
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'phase2', 'marche', effectif=2, place=(-5.0, 7.0)), 'X.xx....X.xx....', '0 2 1 0 3 2', 0.52, centre=45)
    m.ostinato(m.voix('violoncelles, écho', 'violoncelles_spic', 'phase2', 'marche', effectif=2, place=(5.0, 9.0), envoi=2), '....X.xx....X.xx', '0 2 1 0 3 2', 0.62, centre=45)
    m.tambour(m.voix('coup', 'taiko', 'phase2', 'frappe', place=(-6.0, 9.0), envoi=1), 'X.......x.......', 0.56, note='C4')
    m.tambour(m.voix('coup, écho', 'taiko', 'phase2', 'frappe', place=(6.0, 11.0), envoi=2), '....X.......x...', 0.68, note='C4')
    m.ostinato(m.voix('violons', 'violons_trem', 'phase3', 'marche', effectif=2, place=(-4.0, 7.0)), 'x.x...x.x...x.x.', '4 5 6 5', 0.52, centre=57, tenue=1.0)
    m.ostinato(m.voix('altos, écho', 'altos_trem', 'phase3', 'marche', effectif=2, place=(4.0, 8.0), envoi=2), '...x.x...x.x...x', '4 5 6 5', 0.58, centre=50, tenue=1.0)
    m.nappe(m.voix('trombones', 'trombone', 'phase3', 'nappe', envoi=2), 0.56, voix=3, centre=50, forme=VAGUE)
    m.tambour(m.voix('timbales, fin', 'timbales', 'phase3', 'marche', envoi=2), 'X.xxX.xxX.xxXxxx', 0.56, note='D3', duree=0.7)
    v = m.voix('le violon', 'violon_seul', 'chant', 'chant', place=(0.0, 4.5), envoi=2)
    v.chante(3, 'G4:1.5 C5:.5_ E5:2_ | D5:1 C5:1_ G4:2_ | B4:2.5 D5:.5_ G5:1_ | E5:1 D5:1_ B4:2_ | A4:1 G4:1_ D5:2_ | D5:3 -:1 |', 0.60, phrase=0.18)
    v.chante(9, 'E5:.5 G5:1.5_ B5:2_ | A5:1 G5:.5_ E5:2.5_ | C5:2 E5:1_ G5:1_ | D5:1.5 E5:.5_ C5:2_ | A4:1 C5:.5_ E5:.5_ A5:2_ | G5:3 E5:1_ | D5:1 E5:1_ A5:2_ | A4:3 -:1 |', 0.62, phrase=0.18)
    v.chante(17, 'G5:3 E5:1_ | D5:1 B4:1_ G5:2_ | A5:2.5 G5:.5_ E5:1_ | B4:1 E5:1_ G5:2_ | C6:2 G5:2_ | B5:1.5 A5:.5_ G5:2_ | A5:4_ | D5:3_ -:1 |', 0.66, phrase=0.18)
    return m


def premier_coup() -> Cadre:
    m = Cadre('premier_coup', 'Le Coup sans réponse', 100, """
        D5 | D5 | A5 | A5 | D5 | D5 | A5 | A5 | Bm | Bm | G | G | Em7 | Em7 | Asus4 | A5 | D | Bm | G | A5 | D/F# | G | Em7 | Asus4 |
        D | G | D/F# | A5 | Bm | G | Asus4 | A5""",
              salle='flanc', revelee=True, notes="Il frappe, on répond : son rythme d'abord, sa voix ensuite, son nom à la fin. C'est la première musique de combat où la note de Halmyre est là : ce gardien vient après la révélation.")
    k = m.voix('il frappe', 'coup', 'phase1', 'coup', place=(0.0, 14.0), envoi=2)
    g = m.voix('il frappe, bois', 'grande_peau', 'phase1', 'frappe', place=(0.0, 12.0), envoi=3)
    for b in range(1, 33, 2):   # trois coups. Un silence. La réponse, de notre côté de la porte.
        for t in (0, 1, 2):
            k.tient(b + t / 4, 2.5, ['D2'], 0.62)
            g.tient(b + t / 4, 1, ['D2'], 0.70, forme=PLAT, vif=True)
    r = m.voix('on répond', 'petite_peau', 'phase1', 'marche', place=(0.0, 5.0), envoi=1)
    for b in range(2, 33, 2):
        for t in (0, 1, 2):
            r.tient(b + t / 4, 0.6, ['A3'], 0.62, forme=PLAT, vif=True)
    m.basses(m.voix('contrebasses', 'contrebasses', 'phase1', 'basse'), 'X...x...', 0.52, centre=38, tenue=0.9)
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'phase1', 'marche', effectif=2), 'X.xxx.xxX.xxx.x.', '0 1 0 2 1 0', 0.50, centre=45)
    m.tambour(m.voix('quatre mille poings', 'taiko', 'phase2', 'frappe', envoi=1), '................|X...X...X.xxxxxx', 0.62, note='C4')
    m.nappe(m.voix('altos', 'altos_trem', 'phase2', 'nappe'), 0.48, voix=2, centre=57)
    m.ostinato(m.voix('trombones', 'trombone', 'phase2', 'nappe', envoi=1), 'X..x..x.', '1 2 1', 0.60, centre=40, tenue=1.6)
    m.ostinato(m.voix('violons', 'violons_trem', 'phase3', 'marche', effectif=2), 'x.x.', '4 5 6 5', 0.54, centre=57, tenue=1.8)
    m.tambour(m.voix('timbales', 'timbales', 'phase3', 'marche', envoi=1), 'X.xxX.xxX.xxX.xx', 0.58, note='D3', duree=0.7)
    m.nappe(m.voix('tout le couloir', 'grand_choeur', 'phase3', 'nappe', envoi=2), 0.60, voix=4, centre=62)
    c = m.voix('cors', 'cor', 'chant', 'chant', effectif=2, justesse=5, envoi=1)
    # Son rythme.
    c.chante(2, 'D4:1> D4:1> D4:1> -:1 | -:4 | E4:1> E4:1> E4:1> -:1 | -:4 | A3:1> A3:1> A3:1> -:1 | -:4 | E4:1> E4:1> E4:1> -:1 |', 0.66, phrase=0.0)
    # Sa voix.
    v = m.voix('sa voix', 'grand_choeur_a', 'chant', 'chant', envoi=2, options={'effectif': 7})
    v.chante(9, 'B4:2 D5:2_ | F#5:3_ -:1 | D5:2 B4:2_ | G4:3_ -:1 | G4:2 B4:2_ | E5:3_ -:1 | D5:2 E5:2_ | A4:3_ -:1 |', 0.62, phrase=0.12)
    # Son nom : les huit temps, sans blanc.
    t = m.voix('son nom', 'trompette', 'chant', 'chant', effectif=2, justesse=4, envoi=1)
    t.chante(17, 'D4:2> F#4:2> | F#4:2 B4:2_ | G4:2> B4:2 | E4:2> A4:2 | A4:2 D5:2_ | B4:2> D5:2 | B4:2> E5:2 | D5:4_ |', 0.72, phrase=0.12, octave=0)
    c.chante(25, 'D4:1> F#4:1> A4:2_ | G4:1> B4:1> D4:2 | F#4:2 A4:2_ | E4:4_ | F#4:2 D4:2_ | G4:2 B3:2_ | D4:2 E4:2_ | A3:4_ |', 0.72, phrase=0.10)
    v.chante(25, 'A4:2 D5:2_ | B4:2 G4:2_ | A4:2 F#5:2_ | E5:4_ | D5:2 F#5:2_ | D5:2 B4:2_ | E5:2 D5:2_ | E5:4_ |', 0.66, phrase=0.12)
    return m


BOSS = (veilleur_oubli, mille_visages, gardien_chaine, mere_de_la_pente, portier_du_sas, choeur_noye, habit_vide, rature,
        noeud_de_rouille, armure_de_coulee, derniere_veilleuse, gardien_du_pont, echo_de_la_balise, premier_coup)
