"""Les combats ordinaires, un par famille de lieux. Quatre couches : pouls, combat, chant, peril."""
from __future__ import annotations

from ..partition import DESCEND, MONTE, PLAT
from ..theorie import basse
from .outils import Cadre

ENFLE = ((0.0, 0.60), (0.65, 1.0), (1.0, 1.0))
POSE = ((0.0, 0.92), (0.30, 1.0), (1.0, 0.72))


def combat_terre() -> Cadre:
    """La forêt au galop : tout avance par trois, comme des sabots, et le cor appelle comme le cerf des Sentiers d'Ambre."""
    m = Cadre('combat_terre', 'Combat, terres et forêts', 116, """
        Am | Am | G/B | C | Dsus4 | Dsus2 | Em7 | Asus4 |
        Dsus2 | D5 | G6 | C6 | Am7 | C | G/B | Dsus4 |
        Em7 | C | G | Dsus4 | Am7 | C | Gsus4:2 G:2 | Asus4 |
        C | G/B | Am7 | Em7 | C | Dsus4 | Esus4 | Esus4:1 -:3""", salle='nef',
              notes="On court dans les bois. Le cor appelle, on lui répond, puis le serment à pleine voix, et son blanc où tout s'arrête.")
    vides = {10, 32}                                                  # le blanc du serment, et le souffle avant de repartir
    court = [k for k in range(1, 33) if k not in vides]

    # -- Le pouls : il suffit à lui seul quand une bête vous a vu. Un cor, un violoncelle, et des sabots au loin. ----------------------
    b = m.voix('contrebasses', 'contrebasses', 'pouls', 'basse', effectif=2)
    b.nuances((1, 0.9), (9, 1.0), (17, 1.0), (31, 1.15))
    m.nappe(b, 0.56, voix=1, centre=36, forme=POSE, haut=48)
    ou = m.voix('hommes, bouche presque fermée', 'hommes_ou', 'pouls', 'nappe', envoi=2)
    ou.nuances((1, 0.85), (9, 0.95), (17, 1.0), (31, 1.15))
    m.nappe(ou, 0.50, voix=2, centre=53, forme=ENFLE)
    a = m.voix('altos', 'altos', 'pouls', 'nappe', effectif=2)
    a.nuances((1, 0.8), (9, 0.95), (17, 1.0), (31, 1.15))
    m.nappe(a, 0.44, voix=2, centre=61, forme=ENFLE)
    sabots = m.voix('sabots', 'taiko', 'pouls', 'marche', effectif=2, envoi=2)
    terre = m.voix('la terre', 'grande_peau', 'pouls', 'frappe', envoi=3)
    for k in court:
        m.tambour(sabots, 'X.ox.oX.ox.o' if k % 2 else 'X.ox.oX.oxoo', 0.46, note='C4', mesures=(k, k))
        m.tambour(terre, 'X...........', 0.44, mesures=(k, k))
    for k in vides:
        terre.tient(k, 3, ['D2'], 0.66, forme=PLAT, vif=True)
    cor = m.voix('cor seul', 'cor', 'pouls', 'chant', justesse=2, place=(-1.6, 6.5), envoi=2)
    cor.chante(1, """A3:.5> E4:3.5_ | -:1 D4:1 C4:2_ | B3:.5> G4:3.5_ | E4:2 C4:2_ | D4:.5> A4:3.5_ | -:1 E4:1 D4:2_ | G4:2 E4:1_ B3:1_ | E4:.5> A4:3.5_ |
        D4:3_ -:1 | -:4 | B3:2 E4:2_ | G3:2 C4:2_ | E4:3 C4:1_ | E4:2 C4:2_ | D4:3 B3:1_ | A3:.5> D4:3.5_ |""", 0.68, phrase=0.12)
    vc = m.voix('violoncelle seul', 'violoncelle_seul', 'pouls', 'chant', place=(1.4, 4.0), envoi=2)
    vc.chante(17, """B3:2 G3:2_ | C4:3 E4:1_ | D4:2 B3:2_ | D3:.5> A3:3.5_ | C4:2 E4:2_ | G4:3 E4:1_ | C4:2 B3:2_ | E3:.5> A3:3.5_ |
        E4:2 G4:2_ | D4:3 B3:1_ | C4:2 E4:2_ | D4:2 B3:2_ | E4:4_ | D4:2 A3:2_ | B3:4_ |""", 0.70, phrase=0.16)
    cor.chante(32, '-:1 E4:.5> A4:2.5_ |', 0.76, phrase=0.0)               # tout s'est tu : il rappelle, et la harde repart

    # -- Le combat : de vrais archets au galop, les grandes peaux, trois cors qui poussent. Les trombones attendent le péril. ------------
    sp = m.voix('violoncelles, au galop', 'violoncelles', 'combat', 'marche', effectif=2, placement=0.006)
    tr = m.voix('altos, au galop', 'altos_trem', 'combat', 'lueur', effectif=2)
    gt = m.voix('grands tambours', 'grande_peau', 'combat', 'frappe', effectif=2, envoi=3)
    tk = m.voix('tambour sur cadre, les doigts', 'cadre_clair', 'combat', 'marche', envoi=3, place=(3.0, 8.0), placement=0.006)
    ti = m.voix('timbales', 'timbales', 'combat', 'marche', envoi=2)
    ro = m.voix('timbales, roulement', 'timbales_roulement', 'combat', 'frappe', envoi=2)
    for k in court:
        m.ostinato(sp, 'X.xX.xX.xXxx' if k % 2 else 'X.xX.xXxxX.x', '0 2 0 2 1 2 0 1 2', 0.58, centre=50, tenue=1.0, mesures=(k, k))
        m.tambour(gt, 'X.....X..x..' if k % 2 else 'X.....X.xx.x', 0.66, mesures=(k, k))
        m.tambour(tk, 'x.xX.xx.xX.x' if k % 4 else 'x.xX.xXxxXxx', 0.54, note='C4', mesures=(k, k))
        g = basse(m._accord_a((k - 1) * 4), 43)
        ti.tient(k, 1, [g], 0.64, forme=PLAT, vif=True).tient(k + 0.5, 0.5, [g], 0.50, forme=PLAT, vif=True)
    for k in (8, 16, 24, 31):
        ro.tient(k + 0.5, 1.95, ['A2' if k != 31 else 'E2'], 0.60, forme=MONTE)
    m.nappe(tr, 0.48, voix=2, centre=66, forme=ENFLE)
    tb = m.voix('trombones', 'trombone', 'peril', 'nappe', effectif=2, envoi=1)
    tc = m.voix('cors, au galop', 'cor', 'combat', 'nappe', effectif=3, justesse=6, envoi=2)
    for t, d, sym in m.grille:
        if sym != '-':
            tc.accords(t / 4 + 1, f'{sym}:{d}', 0.70 if t < 96 else 0.80, voix=3, centre=57, forme=POSE, lie=False)
            tb.accords(t / 4 + 1, f'{sym}:{d}', 0.70 if t < 96 else 0.80, voix=2, centre=50, forme=POSE, lie=False)

    # -- Le chant : quand on tient tête. Le serment des mesures 9 à 16, son blanc compris, puis une réponse qui monte. ---------------------
    c3 = m.voix('trois cors', 'cor', 'chant', 'chant', effectif=3, justesse=6, envoi=2)
    ch = m.voix('le chœur chante', 'grand_choeur_a', 'chant', 'reponse', envoi=2)
    tp = m.voix('trompettes', 'trompette', 'chant', 'chant', effectif=2, justesse=4, envoi=2)
    serment = 'D4:3> -:1 | -:4 | G4:2> E4:2_ | E4:1 G4:1_ A4:2_ | C5:3> A4:1_ | C5:2 G4:2_ | B4:2> G4:1_ B4:1_ | D5:4_ |'
    c3.chante(5, 'D4:.5> A4:3.5_ | -:1 E4:1 D4:2_ | G4:2 E4:1_ G4:1_ | E4:.5> A4:3.5_ |' + serment, 0.80, phrase=0.08)
    ch.chante(9, 'D4:3> -:1 | -:4 | G4:4> | E4:2 A4:2_ | C5:4> | C5:2 G4:2_ | B4:4> | D5:4_ |', 0.80, phrase=0.08)
    monte = 'E5:1.5> D5:.5_ B4:2_ | C5:1.5> E5:.5_ G5:2_ | G5:1 D5:1_ B4:2_ | A4:1 D5:3_ | C5:1.5> B4:.5_ A4:1_ E5:1_ | E5:2 G5:2_ | D5:3> B4:1_ | E4:.5> A4:3.5_ |'
    tp.chante(17, monte, 0.78, phrase=0.08)
    c3.chante(17, 'B4:2> G4:2_ | E4:2 C5:2_ | B4:2> G4:2_ | D4:1 A4:3_ | A4:2> C5:2_ | G4:2 C5:2_ | C5:2> B4:2_ | A4:4_ |', 0.76, phrase=0.08)
    tp.chante(25, 'G5:2> E5:2_ | D5:1 G5:3_ | A5:2> G5:1_ E5:1_ | B5:2> G5:2_ | C6:3> G5:1_ | A5:2 D5:2_ | B5:1.5> A5:.5_ E5:2_ | E5:1! -:3 |', 0.84, phrase=0.08)
    c3.chante(25, 'E4:2> G4:2_ | G4:4_ | C5:2> A4:2_ | G4:2> B4:2_ | C5:4> | A4:2 D5:2_ | B4:4> | E4:1! -:3 |', 0.82, phrase=0.08)
    ch.chante(25, 'C5:4> | B4:2 D5:2_ | E5:4> | D5:2 B4:2_ | E5:4> | D5:4> | B4:4> | E4:1! -:3 |', 0.84, phrase=0.10)

    # -- Le péril : on va tomber. Les violons courent, tout le chœur tient, les cymbales claquent. -------------------------------------------
    co = m.voix('violons, la course', 'violons', 'peril', 'marche', effectif=2, placement=0.006)
    for k in court:
        m.ostinato(co, 'xxxxxxxxxxxx' if k % 2 == 0 else 'x.xxxxx.xxxx', '3 4 5 6 5 4 5 6 7 6 5 4' if k % 2 == 0 else '3 4 5 6 5 3 4 5 6 5', 0.50, centre=57, tenue=1.05, mesures=(k, k))
    gc = m.voix('tout le chœur', 'grand_choeur', 'peril', 'nappe', envoi=2)
    m.nappe(gc, 0.74, voix=4, centre=64, forme=ENFLE)
    m.nappe(m.voix('tuba', 'tuba', 'peril', 'basse', envoi=1), 0.66, voix=1, centre=36, forme=POSE, haut=47)
    cy = m.voix('cymbales', 'cymbale', 'peril', 'lueur', envoi=3)
    for k in (1, 9, 17, 25):
        cy.tient(k, 6, ['C4'], 0.68, forme=PLAT, vif=True)
    return m


def combat_cendre() -> Cadre:
    m = Cadre('combat_cendre', 'Combat, forges et cendres', 100, """
        Am | Am | Em | Am | Am | C | G/B:2 Em:2 | Am | C | G | Am | Em | C | G/B | Asus4 | Am | Am | Em7 | C:2 G/B:2 | Am | C | Dsus4 | Em7 | Asus4""",
              notes="Plus lourd et plus lent : la forge de Cindre et son hoquet, avec des trombones qui poussent par en dessous.")
    m.basses(m.voix('grondement', 'contrebasses_trem', 'pouls', 'basse'), 'x', 0.48, centre=33)
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'pouls', 'marche', effectif=2, placement=0.006), 'X.x.xx.xX.x.x.xx|X.x.xx.xX.x...xx', '0 0 1 0 2 0 0 1 2', 0.52, centre=45, tenue=0.9)
    m.tambour(m.voix('cœur', 'grande_peau', 'pouls', 'frappe', envoi=2), 'x..o....x.......', 0.54)
    m.tambour(m.voix('marteau-pilon', 'timbales', 'combat', 'frappe', envoi=1), 'X.......X.......|X.......X.......|X.......X.......|X.........X.x...', 0.66, note='A2')
    m.tambour(m.voix('enclumes', 'fer', 'combat', 'marche', envoi=2), 'x..x..x.x..x..x.|x..x..x.x..x..x.|x..x..x.x..x..x.|x..x......xxx.x.', 0.60, note='A3', duree=0.4)
    m.tambour(m.voix('taikos', 'taiko', 'combat', 'marche', envoi=1), '..x.x...x.x..xx.|..x.x...x.x..xx.|..x.x...x.x..xx.|..x.x.....xxxx..', 0.54, note='C4')
    m.ostinato(m.voix('trombones', 'trombone', 'combat', 'nappe', envoi=1), 'X.....x.X.......|x.......x...x...', '2 1 2 1', 0.60, centre=40, tenue=2.5)
    m.basses(m.voix('tuba', 'tuba', 'combat', 'basse'), 'X.......x.......', 0.58, centre=33, tenue=0.8)
    c = m.voix('cors', 'cor', 'chant', 'chant', effectif=2, justesse=5, envoi=1)
    c.chante(5, """A3:1.5 C4:.5_ E4:2_ | E4:1 D4:1_ C4:2_ | D4:2 B3:2_ | C4:3_ A3:1_ | E4:1.5 E4:.5 G4:2_ | D4:1 B3:1_ G3:2_ | C4:1.5 B3:.5_ A3:2_ | B3:4_ |""", 0.70, phrase=0.12)
    r = m.voix('trompettes', 'trompette', 'chant', 'chant', effectif=2, justesse=4, envoi=1)
    r.chante(13, 'G4:1.5 A4:.5_ C5:2_ | B4:1 A4:1_ G4:2_ | E4:2 D4:2_ | C4:4_ | A4:1.5 C5:.5_ E5:2_ | D5:1 B4:1_ G4:2_ | C5:2 D5:2_ | C5:3_ A4:1_ |', 0.68, phrase=0.12)
    c.chante(21, 'E4:2 G4:2_ | A4:2 G4:2_ | E4:1 G4:1_ B4:2_ | A4:4_ |', 0.72, phrase=0.12)
    m.nappe(m.voix('voix', 'grand_choeur', 'peril', 'nappe', envoi=2), 0.56, voix=3, centre=60)
    m.ostinato(m.voix('altos, fièvre', 'altos_trem', 'peril', 'marche'), 'x...x...', '3 4', 0.52, centre=52, tenue=3.6)
    m.nappe(m.voix('métal frotté', 'metal', 'peril', 'lueur', envoi=1), 0.44, voix=1, centre=64)
    m.tambour(m.voix('caisses', 'caisse_claire', 'peril', 'marche', envoi=1), 'x.xxx.x.x.xxx.xx', 0.50, note='C4', duree=0.4)
    m.tambour(m.voix('cymbales', 'cymbale', 'peril', 'lueur', envoi=2), 'x...|....|....|....', 0.70, note='C4', duree=5)
    return m


def combat_abysse() -> Cadre:
    m = Cadre('combat_abysse', 'Combat, sous la mer et sous la terre', 180, """
        Dsus2 | Dsus2 | Am7 | Am7 | C | G/B | Dsus4 | Dsus2 | Em7 | Em7 | C | Am7 | G/B | Dsus4 |
        Am7 | C | Em7 | G/B | C | Am7 | Dsus4 | Dsus2 | Em7 | C | Am7 | Dsus4 | C | Dsus2""",
              mesure=7, salle='flanc', notes="Des mesures de sept, comme les coups de Halmyre : il y a toujours un temps de trop, et c'est lui qui frappe.")
    m.basses(m.voix('grondement', 'contrebasses_trem', 'pouls', 'basse'), 'x', 0.48, centre=36)
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'pouls', 'marche', effectif=2, placement=0.006), 'X.x.x.X', '0 2 1 3', 0.52, centre=45, tenue=0.9)
    m.tambour(m.voix('cœur', 'grande_peau', 'pouls', 'frappe', envoi=2), 'X..x.o.', 0.54)
    m.tambour(m.voix('le coup de trop', 'coup', 'combat', 'frappe', envoi=2), '.......|......X', 0.66, note='D2', duree=3.0)
    m.tambour(m.voix('taikos', 'taiko', 'combat', 'marche', envoi=1), 'X.x.o.xx.x.xxx', 0.54, note='C4')
    m.basses(m.voix('contrebasses', 'contrebasses', 'combat', 'basse'), 'X..x.x.', 0.54, centre=36, tenue=0.8)
    m.nappe(m.voix('voix graves', 'grand_choeur', 'combat', 'nappe', envoi=2), 0.52, voix=2, centre=50)
    m.nappe(m.voix('cloche rouillée', 'cloche_rouillee', 'combat', 'lueur', envoi=3), 0.50, voix=1, centre=57, mesures=(1, 28))
    c = m.voix('cors', 'cor', 'chant', 'chant', effectif=2, justesse=5, envoi=2)
    c.chante(5, 'E4:3 G4:3_ -:1 | D4:3 B3:3_ -:1 | A3:3 D4:3_ -:1 | E4:6_ -:1 | G4:3 E4:3_ -:1 | B3:3 E4:3_ -:1 | C4:3 G4:3_ -:1 | A4:6_ -:1 |', 0.68, phrase=0.12)
    v = m.voix('voix', 'grand_choeur_a', 'chant', 'chant', envoi=2, options={'effectif': 9})
    v.chante(15, 'A4:3 C5:2_ B4:1_ -:1 | G4:3 E4:3_ -:1 | B4:3 D5:2_ B4:1_ -:1 | G4:6_ -:1 | E5:3 D5:2_ C5:1_ -:1 | A4:3 C5:3_ -:1 | D5:6_ -:1 | A4:6_ -:1 |', 0.64, phrase=0.12)
    c.chante(23, 'E4:3 G4:3_ -:1 | G4:3 E4:3_ -:1 | A4:3 G4:2_ E4:1_ -:1 | D4:6_ -:1 | E4:3 C4:3_ -:1 | D4:6_ -:1 |', 0.70, phrase=0.12)
    m.ostinato(m.voix('violons', 'violons_trem', 'peril', 'marche', effectif=2), 'x..x.x.', '4 5 6', 0.52, centre=57, tenue=2.0)
    m.tambour(m.voix('timbales', 'timbales', 'peril', 'marche', envoi=1), 'X.xxx.x', 0.58, note='D3', duree=0.8)
    m.nappe(m.voix('trombones', 'trombone', 'peril', 'nappe', envoi=1), 0.56, voix=3, centre=52)
    m.tambour(m.voix('cymbales', 'cymbale', 'peril', 'lueur', envoi=2), 'x......|.......|.......|.......', 0.70, note='C4', duree=6)
    return m


def combat_crete() -> Cadre:
    m = Cadre('combat_crete', 'Combat, crêtes et plein vent', 240, """
        Em7 | Em7 | C | C | G/B | G/B | Dsus4 | Dsus4 | Em7 | Em7 | C | C | Am7 | Am7 | Dsus4 | Dsus2 |
        C | C | G/B | G/B | Am7 | Am7 | Em7 | Em7 | C | C | G/B | G/B | Am7 | C | Dsus4 | Dsus4 | Em7 | C | G/B | Dsus4 | Em7 | C | Dsus4 | Dsus2""",
              mesure=6, notes="Six croches qui galopent. Rien sous les pieds, alors tout est dans les cordes et dans le vent.")
    m.basses(m.voix('grondement', 'contrebasses_trem', 'pouls', 'basse'), 'x', 0.46, centre=38)
    m.ostinato(m.voix('altos, galop', 'violoncelles_spic', 'pouls', 'marche', effectif=2, placement=0.006), 'X.xx.x', '0 2 1 3', 0.50, centre=50, tenue=0.9)
    m.tambour(m.voix('peau tendue', 'peau', 'pouls', 'frappe', envoi=1), 'x..o..', 0.52, note='D2')
    m.ostinato(m.voix('violons, galop', 'violons_pizz', 'combat', 'marche'), 'xxxxxx', '2 3 4 5 4 3', 0.50, centre=57, tenue=0.9)
    m.tambour(m.voix('grands tambours', 'grande_peau', 'combat', 'frappe', envoi=2), 'X..x..|X..x.x', 0.62)
    m.tambour(m.voix('petites peaux', 'petite_peau', 'combat', 'marche'), 'o.xo.x|o.xoxx', 0.50, note='A3', duree=0.5)
    m.basses(m.voix('contrebasses', 'contrebasses', 'combat', 'basse'), 'X..x..', 0.54, centre=38, tenue=0.7)
    m.nappe(m.voix('altos', 'altos', 'combat', 'nappe'), 0.46, voix=2, centre=59)
    v = m.voix('violons', 'violons', 'chant', 'chant', effectif=2)
    v.chante(9, """E5:3 B4:3_ | G5:4 E5:2_ | E5:3 C5:3_ | G4:6_ | A4:3 C5:3_ | E5:4 G5:2_ | A5:6_ | A5:3~ -:3 |
        G5:3 E5:3_ | C5:4 E5:2_ | D5:3 B4:3_ | G4:6_ | C5:3 E5:3_ | A5:4 G5:2_ | E5:6_ | -:6 |""", 0.66, phrase=0.14)
    c = m.voix('cors', 'cor', 'chant', 'chant', effectif=2, justesse=5, envoi=1)
    c.chante(25, 'E4:3> G4:3 | C4:6_ | D4:3> G4:3 | B3:6_ | A3:3 C4:3_ | E4:3 G4:3_ | A4:6_ | G4:3 D4:3_ | E4:3> B4:3 | G4:6_ | D4:3 G4:3_ | A4:6_ | B4:3> G4:3 | E4:3 C4:3_ | D4:6_ | D4:6~ |', 0.70, phrase=0.12)
    m.nappe(m.voix('violons aigus', 'violons_trem', 'peril', 'nappe'), 0.52, voix=2, centre=79)
    m.nappe(m.voix('voix', 'grand_choeur', 'peril', 'nappe', envoi=2), 0.54, voix=3, centre=65)
    m.tambour(m.voix('timbales', 'timbales', 'peril', 'marche', envoi=1), 'X.xx.x|X.xxxx', 0.58, note='D3', duree=0.8)
    m.tambour(m.voix('cymbales', 'cymbale', 'peril', 'lueur', envoi=2), 'x.....|......|......|......|......|......|......|......', 0.70, note='C4', duree=8)
    return m


def combat_duel() -> Cadre:
    m = Cadre('combat_duel', "Duel, l'arène et la Suture", 96, """
        Dsus2 | Dsus2 | Dsus2 | C | Dsus2 | Dsus2 | Am7 | Dsus4 | Dsus2 | Dsus2 | C | Em7 | Am7 | C | Dsus4 | Dsus2 |
        Em7 | Em7 | C | C | Am7 | G/B | Dsus4 | Dsus2""",
              notes="Entre joueurs : aucun camp n'a raison, la musique ne choisit pas. Des peaux, des os, deux instruments qui se provoquent.")
    m.basses(m.voix('bourdon', 'contrebasses', 'pouls', 'basse'), 'x', 0.42, centre=38)
    m.tambour(m.voix('cœur', 'grande_peau', 'pouls', 'frappe', envoi=2), 'x.o.....x.o.....', 0.52)
    m.tambour(m.voix('os', 'bois', 'pouls', 'marche', envoi=1), '..x...x.|..x..xx.', 0.46, note='C4', duree=0.3)
    m.tambour(m.voix('taiko de gauche', 'taiko', 'combat', 'frappe', place=(-6.0, 9.0), envoi=1), 'X..x..x.........|X..x..x...x.....', 0.62, note='C4')
    m.tambour(m.voix('taiko de droite', 'taiko', 'combat', 'frappe', place=(6.0, 9.0), envoi=1), '........X..x..x.|........X..x.xxx', 0.62, note='E4')
    m.ostinato(m.voix('violoncelles', 'violoncelles_spic', 'combat', 'marche', effectif=2), 'X.xx..x.x.xx.x..', '0 0 1 0 2 0 1', 0.50, centre=45)
    m.tambour(m.voix('petites peaux', 'petite_peau', 'combat', 'marche'), 'o.x.o.xxo.x.o.xo', 0.46, note='A3', duree=0.4)
    g = m.voix('violoncelle', 'violoncelles', 'chant', 'chant', place=(-4.0, 6.0))
    d = m.voix('violon', 'violon_seul', 'chant', 'chant', place=(4.0, 6.0))
    # L'un avance, l'autre répond ; jamais ensemble, sauf à la fin.
    g.chante(5, 'D3:.5> D3:.5 A3:1 G3:1 E3:1 | D3:3 -:1 |', 0.68, phrase=0.10, detache=0.9)
    d.chante(7, 'A4:.5> A4:.5 E5:1 C5:1 G4:1 | A4:3 -:1 |', 0.66, phrase=0.10, detache=0.9)
    g.chante(9, 'A3:1> G3:.5 E3:.5 D3:2 | E3:1 G3:1 A3:2 |', 0.68, phrase=0.10, detache=0.9)
    d.chante(11, 'G5:1> E5:.5 D5:.5 C5:2 | D5:1 B4:1 E5:2 |', 0.66, phrase=0.10, detache=0.9)
    g.chante(13, 'C4:1 A3:1 G3:1 E3:1 | G3:2 C4:2_ | D4:4_ | D4:3~ -:1 |', 0.70, phrase=0.12)
    d.chante(15, '-:2 A5:2 | E5:3 -:1 |', 0.64)
    g.chante(17, 'B3:2 G3:2_ | E3:4_ | C4:2 E4:2_ | G3:4_ | A3:2 C4:2_ | B3:2 D4:2_ | D4:4_ | A3:4_ |', 0.68, phrase=0.12)
    d.chante(17, 'E5:2 G5:2_ | B5:4_ | G5:2 E5:2_ | C5:4_ | E5:2 A5:2_ | G5:2 D5:2_ | A5:4_ | E5:4_ |', 0.64, phrase=0.12)
    m.tambour(m.voix('timbales', 'timbales', 'peril', 'marche', envoi=1), 'X.x.xx.xX.x.xxxx', 0.60, note='D3', duree=0.7)
    m.nappe(m.voix('altos', 'altos_trem', 'peril', 'nappe'), 0.52, voix=2, centre=58)
    m.nappe(m.voix('trombones', 'trombone', 'peril', 'nappe', envoi=1), 0.54, voix=2, centre=48, forme=MONTE)
    m.tambour(m.voix('cymbales', 'cymbale', 'peril', 'lueur', envoi=2), 'x...|....|....|....', 0.66, note='C4', duree=5)
    return m


COMBATS = (combat_terre, combat_cendre, combat_abysse, combat_crete, combat_duel)
