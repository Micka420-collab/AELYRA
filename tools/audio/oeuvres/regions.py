"""Les régions : musiques d'exploration, en boucles, dont chaque couche entre et sort selon la situation."""
from __future__ import annotations

from ..partition import DESCEND, PLAT
from ..theorie import basse
from .outils import Cadre, serment_dans

VAGUE = ((0.0, 0.15), (0.5, 1.0), (1.0, 0.15))


def ombre(m: Cadre, *, grave: int = 38, motif: str = 'x...x...|x...x.x.', nuance: float = 0.34, cor: bool = True) -> None:
    """La couche de danger commune : un grondement, un pouls, un cor qui se lève. Elle ne change ni le tempo ni l'harmonie."""
    m.basses(m.voix('grondement', 'contrebasses_trem', 'ombre', 'basse'), 'x', nuance + 0.04, centre=grave)
    m.ostinato(m.voix("pouls de l'ombre", 'violoncelles_spic', 'ombre', 'marche', placement=0.006), motif, '0', nuance, centre=grave + 5)
    m.tambour(m.voix('peau sourde', 'grande_peau', 'ombre', 'frappe', envoi=2), 'o.......|o.....-.', nuance + 0.12)
    if cor:
        m.nappe(m.voix("cors dans l'ombre", 'cor', 'ombre', 'nappe', justesse=5), nuance, voix=2, centre=50, forme=VAGUE)


def sentiers_ambre() -> Cadre:
    m = Cadre('sentiers_ambre', "Sentiers d'Ambre", 80, """
        Dsus2 | G/B | C | G | Dsus2 | Em7 | C | Dsus4 | Dsus2 | G/B | C | Am7 | Em7 | C | Gsus4:2 G:2 | Dsus2 |
        Em7 | C | G | Dsus4 | Em7 | Am7 | C | Dsus4 | Dsus2 | Am7 | G/B | Dsus2 | C | Dsus4 | Dsus2 | Dsus2""",
              notes="Première route du jeu : tiède, sûre, un peu dorée. La flûte pose le blanc du serment sans l'expliquer.")
    m.nappe(m.voix('altos', 'altos', 'fond', 'nappe'), 0.34, voix=2, centre=55)
    m.nappe(m.voix('seconds violons', 'violons2', 'fond', 'nappe'), 0.30, voix=2, centre=65)
    m.basses(m.voix('contrebasses', 'contrebasses', 'fond', 'basse'), 'x', 0.34)
    m.arpege(m.voix('luth', 'luth', 'vie', 'marche', envoi=1), '0 2 3 4 3 2 3 2', 0.42, centre=48)
    m.arpege(m.voix('harpe', 'harpe', 'vie', 'marche', envoi=2), '- - - - 4 5 6 5', 0.36, centre=52, mesures=(9, 32))
    m.basses(m.voix('contrebasses pincées', 'contrebasses_pizz', 'vie', 'basse'), 'x.....o.', 0.44, tenue=0.7, quinte='6')
    m.ostinato(m.voix('violons pincés', 'violons_pizz', 'vie', 'marche'), '..o...o.|..o..oo.', '3 4 5 4', 0.40, centre=57, mesures=(9, 24))
    f = m.voix('flûte', 'flute', 'chant', 'chant', envoi=1)
    f.chante(1, """D5:1 -:1 G5:1 E5:1_ | D5:3_ -:1 | E5:1 G5:1_ A5:1.5_ G5:.5_ | B5:3_ -:1 | A5:1 -:1 B5:1 A5:1_ | G5:1.5 E5:.5_ D5:2_ |
        E5:1 D5:1_ C5:1_ E5:1_ | D5:4_ |""", 0.50, phrase=0.16)
    f.chante(9, """D5:1 -:1 G5:1 E5:1_ | D5:2_ B4:1_ D5:1_ | E5:1 G5:1_ C6:1.5_ B5:.5_ | A5:3_ -:1 | G5:1 -:1 B5:1 A5:1_ | G5:1 E5:1_ G5:2_ |
        C6:1 B5:1_ A5:1_ G5:1_ | A5:4_ |""", 0.54, phrase=0.16)
    h = m.voix('hautbois', 'hautbois', 'chant', 'chant', envoi=1)
    h.chante(17, """B4:1.5 D5:.5_ E5:2_ | G5:1 E5:1_ C5:2_ | D5:1.5 B4:.5_ G4:2_ | A4:3_ -:1 | B4:1.5 D5:.5_ G5:2_ | A5:1 G5:1_ E5:2_ |
        G5:1 E5:1_ D5:1_ C5:1_ | D5:4_ |""", 0.50, phrase=0.16)
    serment_dans(m.voix('filament', 'filament', 'chant', 'chant', envoi=3), 25, 1.0, 0.46)
    ombre(m)
    m.tierce()
    return m


def orea_ville() -> Cadre:
    m = Cadre('orea_ville', 'Oréa, la ville qui attend', 72, """
        Dsus2 | Dsus2 | C | C | G/B | Am7 | Dsus4 | Dsus2 | Em7 | C | G/B | Dsus2 | Am7 | C | Gsus4 | G |
        Dsus2 | Am7 | C | Em7 | G/B | C | Asus4 | Am | C | G/B | Em7 | Am7 | C | Dsus4 | Dsus2 | Dsus2""",
              notes="Le Primordial s'est arrêté : tout l'accompagnement laisse vide le troisième temps, la place du pas qui manque.")
    m.nappe(m.voix('altos', 'altos', 'fond', 'nappe'), 0.36, voix=2, centre=54)
    m.nappe(m.voix('seconds violons', 'violons2', 'fond', 'nappe'), 0.33, voix=2, centre=64)
    m.nappe(m.voix('premiers violons', 'violons', 'fond', 'lueur'), 0.28, voix=1, centre=74, mesures=(9, 24))
    m.basses(m.voix('contrebasses', 'contrebasses', 'fond', 'basse'), 'x...', 0.40, tenue=0.5)
    m.arpege(m.voix('harpe', 'harpe', 'vie', 'marche', envoi=2), '0 2 3 4 - - 4 3', 0.44, centre=45)
    m.basses(m.voix('contrebasses pincées', 'contrebasses_pizz', 'vie', 'basse'), 'x......o', 0.46, tenue=0.8)
    m.tambour(m.voix('le pas, une fois sur deux', 'grande_peau', 'vie', 'marche', envoi=3), 'o...|....', 0.44)
    m.arpege(m.voix('clarinette', 'clarinette', 'vie', 'nappe'), '- - 3 2 - - 2 3', 0.32, centre=55, mesures=(17, 32), tenue=0.9)
    c = m.voix('cor anglais', 'cor_anglais', 'chant', 'chant', envoi=1)
    c.chante(1, """D4:1.5 E4:.5_ A4:2_ | -:1 G4:1 E4:1_ D4:1_ | E4:1.5 G4:.5_ C5:2_ | -:1 B4:1 A4:1_ G4:1_ | B4:1.5 A4:.5_ G4:1_ D4:1_ |
        E4:3_ G4:1_ | A4:4_ | -:4 |""", 0.54, phrase=0.15)
    f = m.voix('flûte', 'flute', 'chant', 'chant', envoi=1)
    f.chante(9, """G4:1 B4:1_ E5:2_ | D5:1 C5:1_ G4:2_ | B4:1 D5:1_ G5:1.5_ E5:.5_ | D5:4_ | C5:1 E5:1_ A5:2_ | G5:1 E5:1_ C5:2_ |
        D5:1.5 C5:.5_ G4:1_ C5:1_ | B4:4_ |""", 0.50, phrase=0.15)
    v = m.voix('violoncelles', 'violoncelles', 'chant', 'chant')
    v.chante(17, """A3:1.5 D4:.5_ E4:2_ | C4:1.5 B3:.5_ A3:2_ | G3:1.5 C4:.5_ E4:2_ | D4:1 B3:1_ G3:2_ | D4:1.5 E4:.5_ G4:2_ | E4:1 D4:1_ C4:2_ |
        D4:2 E4:2_ | C4:4_ |""", 0.54, phrase=0.15)
    c.chante(25, "G4:1.5 A4:.5_ C5:2_ | B4:1 A4:1_ G4:2_ | E4:1.5 G4:.5_ B4:2_ | A4:1 G4:1_ E4:2_ | G4:1 A4:1_ C5:1_ E5:1_ | D5:4_ | -:4 | -:4 |", 0.52, phrase=0.15)
    ombre(m)
    m.tierce()
    return m


def veillee() -> Cadre:
    m = Cadre('veillee', 'La veillée au Refuge', 64, """
        Dsus2 | C | G/B | Am7 | C | Em7 | Dsus4 | Dsus2 | Dsus2 | C | G/B | Em7 | C | Am7 | Gsus4 | G |
        Em7 | Am7 | C | G/B | Em7 | Am7 | Dsus4 | Dsus2 | Dsus2 | Am7 | G/B | Dsus2 | C | Dsus4 | Dsus2 | Dsus2""",
              mesure=3, salle='veillee', sonie=-18.0, notes="Trois musiciens près du feu. À la fin, une enfant chantonne la comptine.")
    m.arpege(m.voix('luth', 'luth', 'fond', 'marche', sec=0.15), '0 2 3 4 3 2', 0.42, centre=48)
    m.nappe(m.voix('altos', 'altos', 'fond', 'nappe'), 0.24, voix=2, centre=55)
    m.basses(m.voix('contrebasse pincée', 'contrebasses_pizz', 'vie', 'basse'), 'x.o', 0.40, tenue=0.8, quinte='2')
    m.arpege(m.voix('tympanon', 'tympanon', 'vie', 'marche'), '- 4 5 - 5 4', 0.30, centre=57, mesures=(9, 24), tenue=1.4)
    f = m.voix('flûte à bec', 'flute_a_bec', 'chant', 'chant')
    f.chante(1, """A4:2 B4:1_ | C5:1.5 B4:.5_ G4:1_ | D5:2 B4:1_ | A4:3_ | G4:1 A4:1_ C5:1_ | B4:2 G4:1_ | A4:3_ | -:3 |
        A4:2 B4:1_ | C5:1.5 D5:.5_ E5:1_ | D5:2 B4:1_ | G4:3_ | E5:1 D5:1_ C5:1_ | A4:2 C5:1_ | D5:1 C5:2_ | B4:3_ |""", 0.50, octave=1, phrase=0.15)
    v = m.voix('violon', 'violon_seul', 'chant', 'chant')
    v.chante(17, """B4:1 E5:2_ | D5:1 C5:2_ | E5:1 D5:1_ C5:1_ | B4:3_ | G4:1 B4:2_ | A4:1 C5:2_ | D5:1.5 C5:.5_ A4:1_ | D5:3_ |""", 0.50, phrase=0.18)
    m.voix('une enfant', 'soliste', 'chant', 'chant', options={'effectif': 1}).chante(
        25, 'D4:1 -:1 G4:1 | E4:1 A4:1 C5:1 | B4:1 D5:2_ |', 0.42, octave=1, phrase=0.12)
    m.tierce('verre')
    return m


def pli_des_graines() -> Cadre:
    m = Cadre('pli_des_graines', 'Le Pli des Graines', 72, """
        C | Em7 | Am7 | G | C | Em7 | Dsus4 | Dsus2 | Am7 | C | G/B | Em7 | Am7 | C | Dsus4 | Dsus2 |
        Cmaj7 | G/B | Am7 | Em7 | Cmaj7 | Am9 | Dsus4 | Dsus2""",
              notes="Vallée humide : des figures qui tombent en tournant, comme les graines, et un ocarina au-dessus de la brume.")
    m.nappe(m.voix('voix lointaines', 'grand_choeur_ou', 'fond', 'nappe', envoi=3), 0.32, voix=3, centre=62, couleur={'Cmaj7': 'C', 'Am9': 'Am7'})
    m.nappe(m.voix('altos', 'altos', 'fond', 'nappe'), 0.30, voix=2, centre=52)
    m.basses(m.voix('contrebasses', 'contrebasses', 'fond', 'basse'), 'x', 0.34)
    m.arpege(m.voix('marimba', 'marimba', 'vie', 'marche', envoi=2), '6 5 4 3 5 4 3 2', 0.40, centre=48, tenue=1.6)
    m.arpege(m.voix('graines de lumière', 'filament_clair', 'vie', 'lueur', envoi=4), '- - - 6 - - - - - - 5 - - - - -', 0.30, centre=50)
    m.arpege(m.voix('harpe', 'harpe', 'vie', 'marche', envoi=2), '0 - 2 - 3 - 4 -', 0.36, centre=43, mesures=(9, 24))
    o = m.voix('ocarina', 'ocarina', 'chant', 'chant', envoi=2)
    o.chante(1, """E5:3 D5:1_ | B4:2 G4:2_ | C5:1.5 B4:.5_ A4:2_ | D5:4_ | E5:2 G5:2_ | B5:1.5 A5:.5_ G5:2_ | A5:4_ | -:4 |""", 0.48, phrase=0.16)
    f = m.voix('shakuhachi', 'shakuhachi', 'chant', 'chant', envoi=2)
    f.chante(9, """A4:2 G4:1_ E4:1_ | G4:2 E4:1_ D4:1_ | B4:3 D5:1_ | E5:4_ | C5:1 E5:1_ A5:2_ | G5:1 E5:1_ D5:1_ C5:1_ | D5:4_ | -:4 |""", 0.46, phrase=0.16)
    o.chante(17, """G5:3 E5:1_ | D5:2 B4:2_ | E5:1.5 C5:.5_ A4:2_ | B4:4_ | G5:1 E5:1_ B5:2_ | A5:1.5 E5:.5_ C5:2_ | D5:4_ | -:4 |""", 0.46, phrase=0.16)
    ombre(m, cor=False)
    m.tierce()
    return m


def ravin_de_cendre() -> Cadre:
    m = Cadre('ravin_de_cendre', 'Le Ravin de Cendre', 60, """
        Am | Am | Em | Em | C | G/B | Am | Asus4:2 Am:2 | Em | C | Am7 | G/B:2 Em:2 | Am | C | Dsus4 | Asus2 | Am | Em | Dsus2 | A5""",
              salle='flanc', notes="Ce qui a brûlé ne parle plus. Un cor, puis un violoncelle, au-dessus d'un sol qui craque.")
    m.nappe(m.voix('violoncelles, nappe', 'violoncelles', 'fond', 'nappe'), 0.32, voix=2, centre=46)
    m.nappe(m.voix('altos', 'altos', 'fond', 'nappe'), 0.28, voix=2, centre=57)
    m.basses(m.voix('contrebasses', 'contrebasses', 'fond', 'basse'), 'x', 0.42, centre=33)
    m.nappe(m.voix('métal frotté', 'metal', 'fond', 'lueur', envoi=2), 0.26, voix=1, centre=57, forme=VAGUE, mesures=(5, 16))
    m.basses(m.voix('piano grave', 'piano', 'vie', 'marche', envoi=2), 'x...|....', 0.44, centre=33, tenue=2.0)
    m.arpege(m.voix('piano, braises', 'piano', 'vie', 'marche', place=(-2.0, 7.0), envoi=3), '- - - 6 - - 5 - - - - - - 7 - -', 0.30, centre=57)
    m.tambour(m.voix('braises', 'bois', 'vie', 'lueur', envoi=2), '....o.....-.....|.......-..o.....|..-.............', 0.34, note='C4', duree=0.3)
    c = m.voix('cor', 'cor', 'chant', 'chant', envoi=1)
    c.chante(1, 'A3:3 C4:1_ | E4:2_ A3:2_ | G3:3 E3:1_ | B3:4_ | E4:3 D4:1_ | D4:2_ B3:2_ | C4:1.5 B3:.5_ A3:2_ | A3:4_ |', 0.50, phrase=0.16)
    v = m.voix('violoncelles, chant', 'violoncelles', 'chant', 'chant', place=(2.0, 5.0))
    v.chante(9, 'E4:3 G4:1_ | E4:2 C4:2_ | A3:2 C4:1_ D4:1_ | D4:2 B3:2_ | C4:3 D4:1_ | E4:3 D4:1_ | D4:2_ G3:2_ | A3:4_ |', 0.54, phrase=0.18)
    ombre(m, grave=33, motif='x...x...|x..x....')
    m.tierce('grand_choeur_ou', 0.34, note='F#4')
    return m


def galerie() -> Cadre:
    m = Cadre('galerie', 'La Galerie des Murmures', 60, """
        Em7 | Am7:2 G/B:2 | G/B:2 Am7:2 | Em7 | Dsus4:2 C:2 | Am:2 G:2 | G:2 Am:2 | C:2 Dsus4:2 | Am7 | C | Em7 | G/B | C | Am7 | Dsus4 | Dsus2 |
        Em7 | C | Am7 | G/B | C | Em7 | Asus4 | Dsus2""",
              salle='galerie', notes="La mémoire se lit dans les deux sens : le piano joue la comptine, puis la rejoue à l'envers. Les accords aussi se lisent dans les deux sens.")
    m.nappe(m.voix('voix murmurées', 'grand_choeur_ou', 'fond', 'nappe', envoi=3), 0.28, voix=2, centre=58)
    m.basses(m.voix('contrebasses', 'contrebasses', 'fond', 'basse'), 'x', 0.32)
    m.nappe(m.voix('verre', 'verre', 'fond', 'lueur', envoi=4), 0.28, voix=1, centre=81, forme=VAGUE)
    m.arpege(m.voix('altos pincés', 'altos_pizz', 'vie', 'marche', envoi=2), '- 2 - 3 - 4 - 3', 0.34, centre=50, mesures=(5, 24))
    m.tambour(m.voix('dalles', 'bois', 'vie', 'lueur', envoi=3), 'o.......|.....-..', 0.32, note='C4', duree=0.3)
    p = m.voix('piano', 'piano', 'chant', 'chant', envoi=2)
    p.chante(1, 'D4:1 -:1 G4:1 E4:1 | A4:1 C5:1 B4:1 D5:1 | D5:1 B4:1 C5:1 A4:1 | E4:1 G4:1 -:1 D4:1 |', 0.46, detache=1.8, phrase=0.14)
    p.chante(5, 'D5:1 -:1 G5:1 E5:1 | A5:1 C6:1 B5:1 D6:1 | D6:1 B5:1 C6:1 A5:1 | E5:1 G5:1 -:1 D5:1 |', 0.34, detache=1.8, phrase=0.14)
    v = m.voix('violoncelle', 'violoncelles', 'chant', 'chant', place=(1.5, 5.0))
    v.chante(9, 'E4:3 D4:1_ | C4:2 G3:2_ | B3:3 D4:1_ | G4:4_ | E4:3 G4:1_ | A4:2 G4:1_ E4:1_ | D4:4_ | -:4 |', 0.46, phrase=0.16)
    p.chante(17, 'B4:2 G4:2 | E4:2 C5:2 | A4:3 C5:1 | B4:4 | G4:2 E4:2 | B3:2 G4:2 | E4:2 D4:2 | D4:4 |', 0.40, detache=1.6)
    ombre(m, cor=False, motif='x.......|x...x...')
    m.tierce('grand_choeur_ou', 0.32, note='F#4')
    return m


def crete_aux_etoiles() -> Cadre:
    m = Cadre('crete_aux_etoiles', 'La Crête aux Étoiles', 64, """
        Dsus2 | Dsus2 | Cmaj7 | Cmaj7 | G6 | G6 | Am9 | Am9 | Em7 | Em7 | C9 | C9 | Am9 | Am9 | Dsus2 | Dsus2 |
        Dsus2 | Dsus4:2 Dsus2:2 | Am9 | Am9:2 Asus4:2 | Cmaj7 | Cmaj7 | Dsus4 | Dsus2""",
              salle='vallee', notes="Trois brefs, un long : le chant des étoiles mortes, si grave qu'on le sent plus qu'on ne l'entend. Au large, une lampe : un si, toujours le même.")
    haut = {'Cmaj7': 'Em', 'Am9': 'Asus2', 'C9': 'C'}   # là-haut, personne ne joue le do contre le si de la lampe
    m.nappe(m.voix('violons aigus', 'violons', 'fond', 'nappe', envoi=4), 0.28, voix=2, centre=81, couleur=haut)
    m.nappe(m.voix('voix lointaines', 'grand_choeur_ou', 'fond', 'nappe', envoi=5), 0.32, voix=3, centre=64, couleur={'Cmaj7': 'C', 'Am9': 'Am7'})
    b = m.voix('les étoiles mortes', 'contrebasses', 'fond', 'basse', effectif=1, envoi=3)
    for k in range(1, 25, 2):   # trois brefs, un long
        h = basse(m._accord_a((k - 1) * 4), 33)
        for t, d in ((0, 0.8), (1, 0.8), (2, 0.8), (3, 4.4)):
            b.tient(k + t / 4, d, [h], 0.46 if d > 1 else 0.40, forme=PLAT if d < 1 else DESCEND)
    m.arpege(m.voix('les étoiles', 'filament_clair', 'vie', 'marche', envoi=5), '5 - - 7 - - 6 - - 8 - - - - - -', 0.34, centre=52, couleur=haut)
    m.arpege(m.voix('harpe', 'harpe', 'vie', 'marche', envoi=4), '0 - 3 - 4 - 6 - 5 - 4 - - - - -', 0.36, centre=50)
    l = m.voix("la lampe d'Iléane", 'verre', 'vie', 'lueur', envoi=5)
    for k in (3, 6, 9, 14, 21):
        l.tient(k + 0.5, 5, ['B5'], 0.34, options={'attaque': 1.2})
    v = m.voix('voix', 'grand_choeur', 'chant', 'chant', envoi=4, options={'effectif': 5})
    v.chante(3, 'E5:3 D5:1_ | B4:4_ | D5:3 G5:1_ | E5:4_ | C5:3 E5:1_ | A5:4_ | G5:3 E5:1_ | D5:4_ | E5:3 G5:1_ | C6:4_ | A5:4_ | -:4 |', 0.44, phrase=0.18)
    f = m.voix('filament', 'filament_clair', 'chant', 'reponse', envoi=4)
    serment_dans(f, 17, 2.0, 0.44)
    ombre(m, cor=False)
    m.tierce('verre', 0.34, note='F#6')
    return m


def vannes_basses() -> Cadre:
    m = Cadre('vannes_basses', 'Les Vannes-Basses', 180, """
        G | Dsus4 | C | G/B | Am7 | Em | C | Dsus4 | G | Dsus4 | C | G/B | Am7 | C | Gsus4 | G |
        Em7 | Em7 | C | C | G/B | G/B | Am7 | Dsus4 | Em7 | Em7 | C | Am7 | C | Dsus4 | G | G | C | G/B | Am7 | G | C | Dsus4 | G | G""",
              mesure=6, notes="Des roues à eau : une figure de six qui ne s'arrête jamais, et une clarinette de bonne humeur.")
    m.nappe(m.voix('altos', 'altos', 'fond', 'nappe'), 0.32, voix=2, centre=55)
    m.nappe(m.voix('accordéon', 'accordeon', 'fond', 'nappe', envoi=1), 0.28, voix=2, centre=62)
    m.basses(m.voix('contrebasses pincées', 'contrebasses_pizz', 'fond', 'basse'), 'x..o..', 0.46, tenue=0.9, quinte='3')
    m.arpege(m.voix('marimba', 'marimba', 'vie', 'marche', envoi=1), '0 2 3 4 3 2', 0.44, pas=1.0, centre=48, tenue=1.5, accent=3)
    m.ostinato(m.voix('violons pincés', 'violons_pizz', 'vie', 'marche'), '..x..x', '3 4', 0.38, centre=57, mesures=(9, 40), tenue=1.0)
    m.tambour(m.voix('aubes de bois', 'bois', 'vie', 'lueur', envoi=1), 'x..o.-', 0.40, note='C4', duree=0.5)
    c = m.voix('clarinette', 'clarinette', 'chant', 'chant', envoi=1)
    c.chante(1, """B4:2 D5:1_ G5:3_ | A5:2 G5:1_ D5:3_ | E5:2 D5:1_ C5:3_ | D5:3 B4:3_ | C5:2 B4:1_ A4:3_ | G4:2 A4:1_ B4:3_ | C5:2 E5:1_ G5:3_ | A5:6_ |
        B4:2 D5:1_ G5:3_ | A5:2 G5:1_ D5:3_ | G5:2 E5:1_ C5:3_ | D5:3 B4:3_ | C5:2 E5:1_ A5:3_ | G5:2 E5:1_ C5:3_ | D5:2 C5:1_ D5:3_ | G4:6_ |""", 0.50, phrase=0.12)
    f = m.voix('flûte', 'flute', 'chant', 'chant', envoi=1)
    f.chante(17, """E5:3 G5:3_ | B5:3 A5:2_ G5:1_ | E5:6_ | -:3 C5:2 E5:1_ | D5:3 G5:3_ | B5:3 D6:3_ | C6:2 B5:1_ A5:3_ | A5:6_ |
        E5:3 G5:3_ | B5:3 A5:2_ G5:1_ | C6:3 G5:3_ | A5:3 E5:3_ | G5:2 E5:1_ C5:3_ | D5:6_ | B4:6_ | -:6 |""", 0.50, phrase=0.14)
    c.chante(33, 'E5:2 D5:1_ C5:3_ | D5:2 C5:1_ B4:3_ | C5:2 B4:1_ A4:3_ | B4:6_ | C5:2 E5:1_ G5:3_ | A5:3 D5:3_ | G5:6_ | -:6 |', 0.50, phrase=0.12)
    ombre(m, motif='x..x..|x..x.x')
    m.tierce('verre')
    return m


def paturages() -> Cadre:
    m = Cadre('paturages', 'Les pâturages de Lauze', 75, """
        Dsus2 | Dsus4 | C | Dsus2 | Dsus2 | G/B | Asus4 | Dsus2 | Dsus2 | Dsus4 | C | G/B | Am7 | C | Dsus4 | Dsus2 |
        G | C | G/B | Am7 | C | G/B | Asus4 | Dsus2""",
              salle='vallee', notes="Un bourdon, un hautbois de berger et sa réponse de l'autre versant.")
    d = m.voix('bourdon', 'cornemuse', 'fond', 'nappe', place=(-3.0, 22.0), envoi=4)
    for k in range(1, 25, 2):
        d.tient(k, 7.6, ['D3', 'A3'], 0.30, forme=PLAT)
    m.nappe(m.voix('altos', 'altos', 'fond', 'nappe'), 0.32, voix=2, centre=57)
    m.basses(m.voix('contrebasses', 'contrebasses', 'fond', 'basse'), 'x', 0.32)
    m.arpege(m.voix('luth', 'luth', 'vie', 'marche'), '0 3 2 4 3 5 4 2', 0.40, centre=50)
    m.arpege(m.voix('sonnailles de bois', 'marimba', 'vie', 'lueur', envoi=3), '- - 3 - - - - - - - - - - 2 - - - 4 - - - - - -', 0.34, centre=50, tenue=1.0)
    m.tambour(m.voix('tambourin', 'petite_peau', 'vie', 'lueur', envoi=1), 'x..o..o.', 0.34, note='A3', duree=0.4)
    h = m.voix('hautbois', 'hautbois', 'chant', 'chant')
    h.chante(1, """D5:1.5 E5:.5_ G5:1_ A5:1_ | G5:1.5 E5:.5_ D5:2_ | E5:1 G5:1_ E5:.5_ D5:.5_ C5:1_ | D5:4_ | A5:1.5 G5:.5_ E5:1_ G5:1_ | D5:1.5 E5:.5_ B4:2_ |
        A4:1 D5:1_ E5:2_ | D5:4_ |""", 0.52, phrase=0.14)
    f = m.voix("flûte, l'autre versant", 'flute', 'chant', 'reponse', place=(6.0, 34.0), envoi=6)
    f.chante(4, '-:2 A5:1 G5:.5_ E5:.5_ | D5:3_ -:1 |', 0.50)
    f.chante(8, '-:2 E5:1 D5:.5_ B4:.5_ | A4:3_ -:1 |', 0.50)
    h.chante(9, """A5:1.5 B5:.5_ A5:1_ G5:1_ | A5:1 G5:1_ E5:2_ | G5:1 E5:1_ C5:1_ E5:1_ | D5:4_ | E5:1.5 G5:.5_ A5:1_ C6:1_ | B5:1 G5:1_ E5:2_ | A5:1 G5:.5_ E5:.5_ D5:2_ | D5:4_ |""", 0.54, phrase=0.14)
    v = m.voix('violoncelles', 'violoncelles', 'chant', 'chant')
    v.chante(17, 'B3:2 D4:2_ | E4:3 G4:1_ | D4:2 B3:2_ | C4:4_ | G3:2 C4:1_ E4:1_ | D4:2 G4:2_ | E4:2 D4:2_ | D4:4_ |', 0.52, phrase=0.16)
    ombre(m)
    m.tierce('grand_choeur_ou', 0.34, note='F#4')
    return m


def sous_les_pas() -> Cadre:
    m = Cadre('sous_les_pas', 'Sous les pas', 60, """
        Dsus2 | Dsus2 | C | C | Am7 | Am7 | Em7 | Em7 | Dsus4 | Dsus2 | Am7 | C | Em7 | C | Asus4 | Am | C | G/B | Dsus4 | Dsus2""",
              salle='flanc', notes="Dans le corps d'un titan ou dans l'empreinte qu'il a laissée : grand, lent, avec quelque chose qui respire.")
    s = m.voix('souffle', 'souffle', 'fond', 'lueur', salle='flanc', envoi=2)
    for k in range(1, 21, 4):
        s.tient(k, 15.5, ['D2'], 0.44)
    m.nappe(m.voix('voix basses', 'grand_choeur', 'fond', 'nappe', envoi=3), 0.32, voix=2, centre=50)
    m.basses(m.voix('contrebasses', 'contrebasses', 'fond', 'basse'), 'x', 0.42, centre=36)
    m.arpege(m.voix('harpe grave', 'harpe', 'vie', 'marche', envoi=3), '0 - 1 - 2 - 1 -', 0.42, centre=38, tenue=2.5)
    m.tambour(m.voix('cœur lent', 'grande_peau', 'vie', 'frappe', envoi=4), 'x.o.....|........', 0.44)
    m.arpege(m.voix('gouttes de corde', 'filament', 'vie', 'lueur', envoi=5), '- - - - - 6 - - - - - - 4 - - -', 0.32, centre=45)
    c = m.voix('voix', 'grand_choeur_o', 'chant', 'chant', envoi=4, options={'effectif': 7})
    c.chante(3, 'E4:3 G4:1_ | E4:4_ | C4:3 E4:1_ | A4:4_ | G4:3 B4:1_ | G4:2_ E4:2_ | D4:4_ | -:4 |', 0.48, phrase=0.18)
    t = m.voix('trombone', 'trombone', 'chant', 'chant', envoi=2)
    t.chante(11, 'A3:3 C4:1_ | E4:2 D4:1_ C4:1_ | B3:3 G3:1_ | C4:4_ | D4:3 E4:1_ | C4:4_ | G3:3 C4:1_ | B3:2 D4:2_ | A3:4_ | -:4 |', 0.44, phrase=0.18)
    ombre(m, motif='x.......|x...x...')
    m.tierce('grand_choeur_ou', 0.34, note='F#4')
    return m


REGIONS = (sentiers_ambre, orea_ville, veillee, pli_des_graines, ravin_de_cendre, galerie, crete_aux_etoiles, vannes_basses, paturages, sous_les_pas)
