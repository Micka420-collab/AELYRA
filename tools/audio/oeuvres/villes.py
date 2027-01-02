"""Les villes-titans. Chacune a sa note dans le serment, et surtout sa démarche : le rythme vient du corps qui la porte."""
from __future__ import annotations

from .outils import Cadre, serment_dans
from .regions import VAGUE


def ostrelle() -> Cadre:
    m = Cadre('ostrelle', 'Ostrelle, six heures douze', 120, """
        G | G | C | G | Em | Am7 | C:2 Dsus4:2 | G | G | G | C | G | Em | Am7 | C:2 Dsus4:2 | G |
        C | G/B | Am7 | Em | C | G/B | Am7:2 Dsus4:2 | G | C | G/B | Am7 | Em | C | G/B | Am7:2 Dsus4:2 | G |
        Em | C | G | Dsus4 | Em | C | Asus4:2 Am:2 | Dsus4""",
              salle='veillee', sonie=-17.0, notes="Un pas égal à la seconde, des horloges partout, et la chanson à boire qui a survécu à tout le monde.")
    m.nappe(m.voix('accordéon', 'accordeon', 'fond', 'nappe'), 0.36, voix=3, centre=62)
    m.basses(m.voix('le pas, à la seconde', 'contrebasses_pizz', 'fond', 'basse'), 'x.x.', 0.50, tenue=0.7, quinte='2')
    m.tambour(m.voix('horloge', 'bois', 'vie', 'marche', envoi=1), 'xoxo', 0.42, note='C4', duree=0.3)
    m.tambour(m.voix('talon', 'peau', 'vie', 'marche'), 'x...x...|x...x.o.', 0.44, note='D2', duree=0.5)
    m.arpege(m.voix('tympanon', 'tympanon', 'vie', 'marche'), '- 3 2 4 - 3 5 4', 0.38, centre=50, tenue=1.2)
    m.ostinato(m.voix('altos pincés', 'altos_pizz', 'vie', 'marche'), '..x...x.', '2 3', 0.40, centre=50)
    A = """G4:1 B4:1 D5:1 B4:1 | D5:1.5 E5:.5_ D5:2 | E5:1 G5:1 E5:1 C5:1 | D5:1.5 C5:.5_ B4:2 | E5:1 E5:1 G5:1 E5:1 | C5:1 E5:1 A4:2 | G4:1 C5:1 A4:1 D5:1 | G4:3 -:1 |"""
    B = """E5:1.5 D5:.5_ C5:1 E5:1 | D5:1.5 C5:.5_ B4:1 G4:1 | A4:1 C5:1 E5:1 A5:1 | G5:3 -:1 | E5:1.5 D5:.5_ C5:1 G5:1 | D5:1 B4:1 G4:1 B4:1 | C5:1 A4:1 D5:1 C5:1 | B4:1 G4:3 |"""
    c = m.voix('clarinette', 'clarinette', 'chant', 'chant', sec=0.1)
    v = m.voix('violon', 'violon_seul', 'chant', 'chant', sec=0.1)
    c.chante(1, A, 0.54, phrase=0.10, detache=0.92)
    v.chante(9, A, 0.54, phrase=0.10, detache=0.92)
    c.chante(17, B, 0.56, phrase=0.12, detache=0.92)
    v.chante(25, B, 0.58, phrase=0.12, detache=0.92, octave=0)
    c.chante(25, """C5:3 G4:1_ | B4:2 G4:2_ | A4:2 C5:2_ | B4:3 -:1 | C5:3 E5:1_ | D5:2 B4:2_ | A4:2 A4:2 | G4:4 |""", 0.42, phrase=0.10)
    b = m.voix('basson, le vieux couplet', 'basson', 'chant', 'chant')
    b.chante(33, 'E3:2 G3:1 E3:1 | C3:2 E3:2 | G3:1.5 A3:.5_ B3:2 | A3:3 -:1 | E3:2 G3:1 B3:1 | C4:2 G3:2 | A3:1 D3:1 E3:1 C3:1 | D3:3 -:1 |', 0.52, phrase=0.10, detache=0.92)
    k = m.voix('six heures douze', 'cloche', 'vie', 'lueur', envoi=2, options={'tenue': 4.0})
    for i in range(6):   # la seule horloge juste : six coups, une fois par boucle
        k.tient(33 + i * 0.5, 2, ['G5'], 0.40)
    m.tierce('violon_seul', 0.40, note='F#5')
    return m


def tessane() -> Cadre:
    m = Cadre('tessane', 'Tessane, la table du soir', 60, """
        Em7 | Em7 | C | C | G/B | Am7 | Em7 | Am7:2 G/B:2 | Em7 | C:2 Am7:2 | G/B | C | Dsus4 | Em7 | Dsus2 | Em7 | C | G/B | Am7 | Em""",
              salle='veillee', sonie=-19.0, notes="Chacune à son tour : la mélodie passe de main en main, une note par convive. Personne ne joue deux fois de suite.")
    m.nappe(m.voix('altos', 'altos', 'fond', 'nappe', envoi=3), 0.24, voix=2, centre=55)
    m.basses(m.voix('contrebasses', 'contrebasses', 'fond', 'basse', envoi=2), 'x', 0.30, centre=40)
    m.nappe(m.voix('verre', 'verre', 'fond', 'lueur', envoi=5), 0.24, voix=1, centre=76, forme=VAGUE)
    m.arpege(m.voix('harpe', 'harpe', 'vie', 'marche', envoi=3), '0 - - 2 - - 3 -', 0.36, centre=43, tenue=3.0)
    # La tablée : chaque convive a son instrument et ne dit qu'une note.
    ligne = """E5:2 | D5:1 B4:1 | G4:2 | E5:2 | G5:3 | E5:1 | D5:2 | B4:2 | C5:2 | E5:2 | B4:4 | A4:2 | D5:2 | E5:1 G5:1 | E5:2 | C5:2 | A4:2 |
        B4:2 | D5:2 | G5:2 | E5:2 | A5:2 | D5:2 | E5:3 | G5:1 | E5:4"""
    noms = ['ocarina', 'piano', 'violon_seul', 'filament', 'clarinette', 'harpe', 'soliste', 'luth', 'cor_anglais', 'flute_a_bec']
    convives = [m.voix(f'convive {i + 1}', n, 'chant', 'chant', envoi=2, place=((-4.5, -3.2, -2.0, -0.8, 0.2, 1.2, 2.2, 3.2, 4.2, 5.0)[i], 5.0 + 0.4 * (i % 3)))
                for i, n in enumerate(noms)]
    t, i = 4.0, 0
    for mot in ligne.replace('|', ' ').split():
        h, _, d = mot.partition(':')
        convives[(i * 7) % 10].tient(t / 4 + 1, float(d) * 1.25, [h], 0.46)
        t, i = t + float(d), i + 1
    s = m.voix('le souffle, une fois', 'souffle', 'fond', 'lueur', salle='flanc', envoi=2)
    s.tient(17, 15, ['E2'], 0.46)
    m.tierce('soliste', 0.40, note='F#4')
    return m


def cindre() -> Cadre:
    m = Cadre('cindre', 'Cindre, la file', 96, """
        Am | Am | C:2 G/B:2 | Am | Am | Em | C:2 Dsus4:2 | Am | Am | Am | C:2 G/B:2 | Am | Em | G | C:2 Asus4:2 | Am |
        C | G | Dsus4 | Am | C | G/B | Em | Asus4 | Am | Am | C:2 G/B:2 | Am | Em | C | Dsus2 | Am""",
              notes="La forge donne la mesure, le titan tousse, tout s'arrête un temps, puis tout repart : chacun attend son tour.")
    m.nappe(m.voix('violoncelles', 'violoncelles', 'fond', 'nappe'), 0.34, voix=2, centre=48)
    m.nappe(m.voix('altos', 'altos', 'fond', 'nappe'), 0.30, voix=2, centre=58)
    m.basses(m.voix('contrebasses pincées', 'contrebasses_pizz', 'fond', 'basse'), 'x..x..x.|x..x..x.|x..x..x.|x.x...x.', 0.50, centre=33, tenue=0.7, quinte='6')
    # Le hoquet : à la quatrième mesure, le deuxième temps et demi se vide, puis la forge rattrape.
    m.tambour(m.voix('enclume', 'fer', 'vie', 'marche', envoi=2), 'x..x..x.x..x..x.|x..x..x.x..x..x.|x..x..x.x..x..x.|x..x......xxx.x.', 0.46, note='A3', duree=0.4)
    m.tambour(m.voix('marteau', 'timbales', 'vie', 'marche', envoi=1), 'X.......x.......|X.......x.......|X.......x.......|X.........x.x...', 0.46, note='A2', duree=0.8)
    m.tambour(m.voix('soufflet', 'caisse_claire', 'vie', 'lueur', envoi=2), '....x.......x...|....x.......x...|....x.......x...|....o.......x.oo', 0.30, note='C4', duree=0.4)
    m.ostinato(m.voix('violoncelles, forge', 'violoncelles_spic', 'vie', 'marche'), 'x.xx.x.x|x.xx.x.x|x.xx.x.x|x.x..xxx', '0 2 0 1 2', 0.42, centre=45)
    b = m.voix('basson', 'basson', 'chant', 'chant')
    b.chante(1, """A2:1.5 C3:.5 E3:1 D3:1 | C3:1.5 B2:.5 A2:2 | G2:1 C3:1 D3:1 B2:1 | A2:3 -:1 | A2:1.5 C3:.5 E3:1 A3:1 | G3:1.5 E3:.5 B2:2 | C3:1 E3:1 D3:1 G2:1 | A2:3 -:1 |""",
             0.54, octave=1, detache=0.85, phrase=0.10)
    t = m.voix('trombone', 'trombone', 'chant', 'chant', envoi=1)
    t.chante(9, """A3:2 E4:2 | D4:1.5 C4:.5_ A3:2 | G3:2 B3:2 | A3:4 | B3:2 E4:2 | D4:1.5 B3:.5_ G3:2 | C4:2 D4:2 | A3:4 |""", 0.50, phrase=0.12, detache=0.95)
    c = m.voix('cors', 'cor', 'chant', 'chant', effectif=2, envoi=1)
    c.chante(17, """E4:3 D4:1_ | D4:2 B3:2_ | G3:2 A3:2_ | C4:4_ | E4:3 G4:1_ | D4:3 B3:1_ | G3:2 B3:2_ | D4:2 E4:2_ | C4:4_ | -:4 |""", 0.52, phrase=0.14)
    b.chante(27, 'G2:1 C3:1 D3:1 B2:1 | A2:3 -:1 | E3:1.5 G3:.5 B3:1 G3:1 | E3:1.5 D3:.5 C3:2 | D3:1 E3:1 A3:1 E3:1 | A2:3 -:1 |', 0.54, octave=1, detache=0.85, phrase=0.10)
    m.tierce('grand_choeur_ou', 0.36, note='F#4')
    return m


def vesperine() -> Cadre:
    m = Cadre('vesperine', 'Vesperine, celle qui tient', 72, """
        C | C | Em7 | Em7 | Am7 | Am7 | G | G | C | C | Em7 | G/B | Am7 | C | Dsus4 | Dsus2 |
        Am7 | Am7 | C | C | G/B | G/B | Em7 | Em7 | C | G/B | Am7 | Em7 | C | Dsus4 | C | C""",
              mesure=3, notes="Un pas léger, un pas lourd : la boiterie est devenue une danse. Les notes sont tenues plus longtemps qu'il ne faudrait.")
    m.nappe(m.voix('altos', 'altos', 'fond', 'nappe'), 0.34, voix=2, centre=55)
    m.nappe(m.voix('seconds violons', 'violons2', 'fond', 'nappe'), 0.32, voix=2, centre=65)
    m.basses(m.voix('contrebasses', 'contrebasses', 'fond', 'basse'), 'x', 0.36)
    # Boiter : le premier pas à peine posé, le second qui tombe, un peu en retard.
    m.tambour(m.voix('un pas léger, un pas lourd', 'grande_peau', 'vie', 'marche', envoi=3), 'o..X..|......', 0.42)
    m.basses(m.voix('contrebasses pincées', 'contrebasses_pizz', 'vie', 'basse'), 'o..x..', 0.48, tenue=0.8, quinte='3')
    m.arpege(m.voix('harpe', 'harpe', 'vie', 'marche', envoi=2), '0 3 4 2 4 5', 0.40, centre=45)
    v = m.voix('violon', 'violon_seul', 'chant', 'chant', place=(-1.4, 5.0), envoi=2)
    v.chante(1, """G4:1 C5:2_ | C5:3~ | B4:1 E5:2_ | E5:3~ | C5:1 G5:2_ | E5:2 C5:1_ | D5:3_ | -:3 | G4:1 C5:2_ | E5:3_ | D5:1 G5:2_ | B5:2 G5:1_ | A5:3_ | G5:1 E5:2_ | D5:3_ | -:3 |""",
             0.52, phrase=0.18)
    f = m.voix('flûte', 'flute', 'chant', 'chant', envoi=2)
    f.chante(17, """E5:1 A5:2_ | G5:1 E5:2_ | C5:1 G5:2_ | E5:3_ | D5:1 B5:2_ | G5:1 D5:2_ | E5:3_ | B4:3_ |""", 0.48, phrase=0.16)
    w = m.voix('violoncelles', 'violoncelles', 'chant', 'chant')
    w.chante(25, """G3:1 E4:2_ | D4:1 B3:2_ | C4:1 A3:2_ | B3:1 E4:2_ | G4:3_ | A4:1 G4:2_ | E4:3_ | C4:3_ |""", 0.54, phrase=0.18)
    m.tierce('violons', 0.34, note='F#5')
    return m


def halmyre() -> Cadre:
    m = Cadre('halmyre', 'Halmyre, sous la note', 60, """
        Dsus2 | Dsus2:3 Dsus4:4 | Am9 | Am9 | Cmaj7 | G6 | Dsus4 | Dsus2 | Em7 | Em7 | C9 | Dsus2:3 Dsus4:4""",
              mesure=7, salle='flanc', notes="Un coup de plus que la marée : des mesures de sept. Les voix tournent autour d'une note qu'elles ne disent pas, la leur.")
    m.nappe(m.voix('voix sous la mer', 'grand_choeur_ou', 'fond', 'nappe', envoi=3), 0.32, voix=3, centre=60)
    m.basses(m.voix('contrebasses', 'contrebasses', 'fond', 'basse', envoi=1), 'x', 0.36, centre=36)
    m.nappe(m.voix('verre', 'verre', 'fond', 'lueur', envoi=4), 0.26, voix=1, centre=78, forme=VAGUE)
    m.arpege(m.voix('harpe noyée', 'harpe', 'vie', 'marche', envoi=5, egal=(('bas', 1600, 0.7, 0),)), '0 2 3 2 4 3 2', 0.42, pas=1.0, centre=43, tenue=2.5, accent=7)
    r = m.voix('cloche rouillée', 'cloche_rouillee', 'vie', 'marche', envoi=4)
    for k, h in ((1, 'D4'), (3, 'A3'), (5, 'G4'), (7, 'D4'), (9, 'E4'), (11, 'C4')):
        r.tient(k, 6, [h], 0.42)
    # Six vagues, puis le septième temps : le coup.
    m.tambour(m.voix('le coup de trop', 'coup', 'vie', 'frappe', envoi=2), '......x', 0.52, note='D2', duree=3.0)
    v = m.voix('voix', 'grand_choeur_ou', 'chant', 'chant', envoi=4, options={'effectif': 4})
    # Mi, sol, mi, sol : la note qui manque est exactement entre les deux.
    v.chante(2, 'E4:3 G4:3_ -:1 | E4:3 A4:3_ -:1 | G4:2 E4:4_ -:1 | -:7 | G4:3 E4:3_ -:1 | G4:3 A4:3_ -:1 | E4:6_ -:1 | -:7 | E4:3 G4:3_ -:1 | E4:2 G4:1_ E4:3_ -:1 |', 0.46, phrase=0.14)
    m.tierce('grand_choeur_ou', 0.44, note='F#4')
    return m


def aumelin() -> Cadre:
    m = Cadre('aumelin', 'Aumelin, les deux clochers', 75, """
        D5:2 C:2 | Am:2 Gsus4:1 G:1 | Dsus4 | G/B | Am7 | C | Dsus4 | D5 | D5:2 C:2 | Am:2 Gsus4:1 G:1 | Dsus4 | G/B | Am7 | C | Dsus4 | D5 |
        G | Em7 | C | Am7 | G/B | C | Dsus4 | D5""",
              notes="Le titan marche par deux. Deux clochers se répondent d'un temps : la première note du gros tombe dans le blanc du petit.")
    m.nappe(m.voix('orgue', 'orgue', 'fond', 'nappe', envoi=2), 0.34, voix=3, centre=58)
    m.nappe(m.voix('voix', 'grand_choeur', 'fond', 'nappe', envoi=2), 0.30, voix=2, centre=65)
    m.basses(m.voix('contrebasses', 'contrebasses', 'fond', 'basse'), 'x', 0.36)
    m.tambour(m.voix('deux pas', 'grande_peau', 'vie', 'marche', envoi=3), 'xo......|........', 0.44)
    m.arpege(m.voix('marimba', 'marimba', 'vie', 'marche', envoi=1), '0 0 3 3 2 2 4 4', 0.40, centre=50, tenue=1.2)
    m.ostinato(m.voix('altos pincés', 'altos_pizz', 'vie', 'marche'), '..xx..xx', '2 2 3 3', 0.38, centre=52, mesures=(9, 24))
    un = m.voix('petit clocher', 'cloche', 'chant', 'chant', place=(-9.0, 16.0), envoi=3, options={'tenue': 5.0})
    deux = m.voix('gros clocher', 'cloche', 'chant', 'chant', place=(9.0, 16.0), envoi=3, options={'tenue': 5.0})
    for k in (1, 9):
        un.chante(k, 'D4:1 -:1 G4:1 E4:1 | A4:1 C5:1 B4:1 D5:1 |', 0.48, detache=2.5)
        deux.chante(k, '-:1 D4:1 -:1 G4:1 | E4:1 A4:1 C5:1 B4:1 | D5:4 |', 0.48, octave=-1, detache=2.5)   # à l'octave : jamais si contre do
    h, k = m.voix('hautbois', 'hautbois', 'chant', 'chant', place=(-3.0, 9.0)), m.voix('clarinette', 'clarinette', 'chant', 'chant', place=(3.0, 9.0))
    # Tout se dit deux fois, à un temps d'écart, jusqu'à ce que les deux tombent d'accord.
    h.chante(17, 'D5:2 B4:1 G4:1_ | E5:2 D5:1_ B4:1_ | C5:2 E5:2_ | A4:2 C5:2_ | D5:2 G5:2_ | E5:2 C5:2_ | D5:4_ | D5:4 |', 0.50, phrase=0.14)
    k.chante(17, '-:1 D5:2 B4:1_ | G4:1 E5:2 D5:1_ | -:1 C5:2 E5:1_ | -:1 A4:2 C5:1_ | -:1 D5:2 G5:1_ | -:1 E5:2 C5:1_ | A4:4_ | D5:4 |', 0.46, phrase=0.14)
    m.tierce('grand_choeur_ou', 0.40, note='F#4')
    return m


VILLES = (ostrelle, tessane, cindre, vesperine, halmyre, aumelin)
