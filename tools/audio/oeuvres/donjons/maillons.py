"""Les Maillons d'Oréa : la relève n'est jamais venue.

Sous les trappes du quai, des gardes de cendre font toujours leur ronde autour de la chaîne. Personne ne leur a dit qu'ils
pouvaient rentrer. Tout le donjon tient dans une question de deux notes, une quarte qui monte : « Relève ? »

Le Casque rouge compte ses coups : Un, Deux, Trois. Sa musique est donc à trois temps, un tambour à droite, un à gauche, un
droit devant, et toutes les quatre mesures les tambours se taisent pour laisser la question en l'air. Rien n'y répond, sauf
l'équipe : quand elle joue vraiment ensemble, le chœur chante le serment, et le serment dit mot pour mot ce que le garde attend
depuis huit cents ans. « Attends. Nous descendrons, chacune à son tour, tenir la porte avec toi. »
"""
from __future__ import annotations

import numpy as np

from ...moteur.base import SR, filtre, filtrer
from ...partition import DESCEND, MONTE, PLAT
from ...scene import Scene, charger
from ...theorie import basse
from ..matiere import l_enclume, la_chaine, la_roche, le_bourdon, le_coeur, melanger, normer, son, un_maillon
from ..outils import Cadre
from . import Donjon, Gardien

ENFLE = ((0.0, 0.60), (0.65, 1.0), (1.0, 1.0))
POSE = ((0.0, 0.92), (0.30, 1.0), (1.0, 0.72))
VENUE = ((0.0, 0.05), (0.40, 1.0), (1.0, 0.75))
S_ETEINT = ((0.0, 0.9), (0.2, 1.0), (1.0, 0.10))
FRAPPE = ((0.0, 1.0), (0.22, 0.72), (1.0, 0.35))


# -- L'annonce d'entrée ----------------------------------------------------------------------------------------------------

def _entree() -> Cadre:
    m = Cadre('maillons_entree', "Les Maillons d'Oréa", 60, 'Dsus2 | Dsus2 | Dsus2 | Dsus2', boucle=False, salle='nef')
    # Ce qui monte du trou, sous la trappe.
    m.voix('timbales, roulement', 'timbales_roulement', 'fond', 'frappe', envoi=2).tient(1.05, 1.72, ['A2'], 0.74, forme=MONTE)
    m.voix('contrebasses qui montent', 'contrebasses_trem', 'fond', 'basse').tient(1, 1.9, ['D2'], 0.62, forme=MONTE)
    m.voix('violoncelles qui montent', 'violoncelles_trem', 'fond', 'nappe').tient(1, 1.9, ['A2', 'D3'], 0.58, forme=MONTE)
    m.voix('hommes, dans le noir', 'hommes_ou', 'fond', 'nappe', envoi=3).tient(1, 1.9, ['D3', 'A3'], 0.60, forme=MONTE)
    # Le coup : le nom s'écrit.
    for nom, instrument, notes, duree, nuance, effectif in (
            ('grande peau', 'grande_peau', ['D2'], 3, 1.0, 2), ('grosse caisse', 'grosse_caisse', ['C2'], 3, 0.95, 2), ('taikos', 'taiko', ['C4'], 2, 0.95, 2)):
        m.voix(nom, instrument, 'coup', 'frappe', effectif=effectif, envoi=3).tient(1.5, duree, notes, nuance, forme=PLAT, vif=True)
    m.voix('trombones', 'trombone', 'coup', 'nappe', effectif=2, envoi=2).tient(1.5, 3.4, ['D3', 'A3', 'D4'], 0.88, forme=DESCEND, vif=True)
    m.voix('tuba', 'tuba', 'coup', 'basse', envoi=2).tient(1.5, 3.6, ['D2'], 0.88, forme=DESCEND, vif=True)
    m.voix('contrebasses', 'contrebasses', 'coup', 'basse', effectif=2, envoi=1).tient(1.5, 5.5, ['D2'], 0.78, forme=DESCEND, vif=True)
    m.voix('violoncelles', 'violoncelles', 'coup', 'nappe', effectif=2, envoi=1).tient(1.5, 5.5, ['D3', 'A3'], 0.70, forme=DESCEND, vif=True)
    m.voix('hommes', 'hommes', 'coup', 'nappe', envoi=2).tient(1.5, 4.6, ['D3', 'A3', 'D4'], 0.92, forme=DESCEND, vif=True)
    m.voix('femmes', 'femmes_a', 'coup', 'nappe', envoi=3).tient(1.5, 4.2, ['A4', 'D5'], 0.74, forme=DESCEND, vif=True)
    # L'appel : la première note du serment, son blanc, puis deux notes qui restent en l'air.
    m.voix('cors', 'cor', 'appel', 'chant', effectif=3, justesse=6, envoi=2).chante(1.5, 'D4:1> -:1 G4:1.5> E4:2.5_', 0.86, phrase=0.0)
    # Il fait sa ronde : à droite, à gauche, droit devant.
    for nom, x, t in (('à droite', 6.5, 5.0), ('à gauche', -6.5, 5.6), ('droit devant', 0.0, 6.6)):
        m.voix(f'taiko {nom}', 'taiko', 'ronde', 'frappe', effectif=2, place=(x, 9.0), envoi=4).tient(1 + t / 4, 1.5, ['C4'], 0.92, forme=PLAT, vif=True)
        m.voix(f'grande peau {nom}', 'grande_peau', 'ronde', 'frappe', place=(x, 10.0), envoi=4).tient(1 + t / 4, 1.5, ['D2'], 0.80, forme=PLAT, vif=True)
    # « Relève ? » Une seule voix, très loin au fond du puits. Personne ne répond.
    m.voix('le garde', 'soliste_homme', 'garde', 'chant', place=(0.0, 13.0), envoi=5).chante(1 + 8.1 / 4, 'A3:.9 D4:3.2_', 0.70, phrase=0.0)
    return m


def entree(processus: int = 2) -> Scene:
    """Douze secondes : la trappe, le cœur d'un Titan, sa chaîne qui file, le nom du donjon, trois coups, une question."""
    rng = np.random.default_rng(1318)
    s = Scene('maillons_entree', "Les Maillons d'Oréa", 13.0, traine=2.0)
    s.reglages = s.musique(_entree(), 0.0, -17.0, processus=processus)
    s.resonner('musique.garde', 'S3-Do_R12', -3.0)
    # On part de presque rien : la porte n'est énorme que si le trou, avant elle, est noir.
    s.geste('musique.fond', (0, -20), (0.9, -12), (1.80, -2)).geste('musique.garde', (0, -9)).geste('musique.ronde', (0, -5)).geste('musique.appel', (0, 1.5))
    s.geste('musique.coup', (0, 2.5), (2.9, 1.5), (4.2, -1.5))
    # La carapace gémit, le cœur bat, la chaîne se met à filer.
    s.prise('carapace', son('scenes/masse_gemit_02.wav'), 0.0, -30.0, vitesse=0.84, place=(-3.0, 9.0), envoi=5, fondus=(0.25, 0.8), egal=(('haut', 50, 0.7, 0), ('bas', 1500, 0.7, 0)), note='un grand arbre gémit, micro collé au tronc')
    for t, n in ((0.12, -29.0), (1.08, -26.0), (7.45, -29.0), (8.6, -31.0), (9.85, -33.0), (11.2, -36.0), (12.7, -40.0)):
        s.poser('coeur', le_coeur(rng), t, n, place=(0.0, 6.0), envoi=1, fondus=(0.002, 0.2), note='un cœur au stéthoscope, ralenti')
    s.poser('chaine', la_chaine(rng, 1.35, 9), 0.42, -23.0, place=(4.0, 8.0), envoi=3, fondus=(0.002, 0.6), egal=(('haut', 70, 0.7, 0), ('bas', 2600, 0.7, 0)), note='une chaîne et des cornières d’acier, ralenties')
    # Le coup.
    s.poser('coup', la_roche(rng, 0.62), 2.0, -12.5, place=(0.0, 7.0), envoi=3, fondus=(0.001, 0.8), egal=(('haut', 36, 0.7, 0),), note='deux blocs de pierre lâchés')
    s.poser('cloche', le_bourdon(0.48, 9.5), 1.995, -23.0, place=(-5.0, 16.0), envoi=3, fondus=(0.001, 2.0), egal=(('haut', 48, 0.7, 0), ('bas', 2400, 0.7, 0)), note='le bourdon de Saint-Étienne, une octave plus bas')
    # Un, deux, trois : l'arme du garde sur la pierre.
    for x, t, n in ((6.5, 5.0, -22.5), (-6.5, 5.6, -22.5), (0.0, 6.6, -21.0)):
        fer = melanger(3.2, (0.0, -13.0, l_enclume(220.0)), (0.0, 0.0, la_roche(rng, 0.78)), (0.012, -15.0, l_enclume(110.0)))
        s.poser('ronde', fer, t, n, place=(x, 8.0), envoi=4, fondus=(0.001, 1.0), egal=(('haut', 45, 0.7, 0), ('bas', 3000, 0.7, 0)), note='enclume et pierre, ralenties')
    # La chaîne se balance encore quand il a parlé.
    for t, x, n in ((9.4, 5.0, -33.0), (10.3, 3.0, -37.0), (11.6, 5.5, -36.0)):
        s.poser('chaine', un_maillon(rng, 1.25), t, n, place=(x, 12.0), envoi=6, fondus=(0.004, 0.8), egal=(('haut', 80, 0.7, 0), ('bas', 1500, 0.7, 0)), note='un maillon qui retombe')
    # Tout se tait un dixième de seconde avant le coup : c'est ce trou qui le rend énorme.
    for bus in ('musique.fond', 'chaine', 'carapace', 'coeur'):
        s.geste(bus, (0, 0), (1.80, 0), (1.885, -26), (1.99, -26), (2.02, -6), (2.6, 0))
    return eclaircir(s)


# -- Le Casque rouge ----------------------------------------------------------------------------------------------------------

def casque_rouge() -> Cadre:
    m = Cadre('heaume_rouge', 'Le Casque rouge', 108, """
        Am | Am/G | C/E | Dsus4 | Am | G/B | C | Dsus4 |
        Em7 | G | Am7 | Asus4 | C | G/B | Am7 | Esus4 |
        C | G/B | Am | Em7 | C | D5 | Em7 | Asus4 |
        C | G/B | Am | G | C | D5 | Esus4 | - |
        Dsus2 | Dsus2 | G | C/E | Am7 | C | G/B | D5 |
        Em7 | C | G/B | Am7 | C | G/B | Asus4 | Dsus4""", mesure=3, salle='nef',
              notes="Un, deux, trois, puis « Relève ? ». La ronde d'un garde que personne ne relève.")
    vides = {4, 8, 12, 16, 24, 32}                                    # les mesures où il attend une réponse : les tambours se taisent
    marche = [k for k in range(1, 49) if k not in vides]

    # -- Phase 1 : il fait sa ronde. La basse, trois tambours, des hommes bouche fermée, et un cor seul qui demande. ----------------
    b = m.voix('contrebasses', 'contrebasses', 'phase1', 'basse', effectif=2)
    c = m.voix('violoncelles, basse', 'violoncelles', 'phase1', 'nappe', effectif=2)
    for p, centre, nuance in ((b, 38, 0.58), (c, 50, 0.50)):
        p.nuances((1, 0.85), (15, 1.0), (17, 0.95), (31, 1.1), (33, 1.05), (48, 1.05))
        m.nappe(p, nuance, voix=1 if p is b else 2, centre=centre if p is b else 53, forme=ENFLE, haut=50 if p is b else 127)
    for nom, x, temps in (('à droite', 6.5, 0), ('à gauche', -6.5, 1), ('droit devant', 0.0, 2)):
        t = m.voix(nom, 'taiko', 'phase1', 'frappe', effectif=2, place=(x, 8.0), envoi=2)
        for k in marche:
            t.tient(k + temps / 3, 1, ['C4'], (0.66, 0.60, 0.74)[temps] + (0.05 if k % 4 == 3 else 0), forme=PLAT, vif=True)
    gp = m.voix('son pied', 'grande_peau', 'phase1', 'frappe', envoi=3)
    for k in range(1, 49):
        if k == 32:
            gp.tient(32.0, 2, ['D2'], 0.42, forme=PLAT, vif=True).tient(32 + 1 / 9, 2, ['D2'], 0.32, forme=PLAT, vif=True)      # un cœur, seul
        elif k in vides or k % 2 == 1:
            gp.tient(k, 2, ['D2'], 0.62 if k in vides else 0.56, forme=PLAT, vif=True)
    a = m.voix('altos', 'altos', 'phase1', 'nappe', effectif=2)
    a.nuances((1, 0.8), (16, 1.0), (17, 0.9), (31, 1.1), (33, 1.0))
    m.nappe(a, 0.46, voix=2, centre=62, forme=ENFLE)
    ou = m.voix('hommes, bouche presque fermée', 'hommes_ou', 'phase1', 'nappe', envoi=2)
    ou.nuances((1, 0.85), (15, 1.0), (17, 0.9), (31, 1.15), (33, 1.0), (48, 1.1))
    m.nappe(ou, 0.52, voix=2, centre=52, forme=ENFLE)
    cor = m.voix('cor seul', 'cor', 'phase1', 'chant', justesse=2, place=(-1.6, 6.5), envoi=2)
    ronde = 'A3:2 C4:1_ | E4:2 D4:1_ | C4:1 E4:1_ G4:1_ | A3:.5> D4:2.5_ | A3:2 C4:1_ | D4:2 B3:1_ | E4:1 G4:1_ E4:1_ | D4:.5> G4:2.5_ |'
    reponse = 'B4:2 G4:1_ | D4:2 G4:1_ | C5:1.5 B4:.5_ A4:1_ | E4:.5> A4:2.5_ | G4:2 E4:1_ | D4:1 G4:1_ B4:1_ | C5:2 A4:1_ | E4:.5> A4:2.5_ |'
    cor.chante(1, ronde + reponse, 0.66, phrase=0.12)
    # Au milieu, le violoncelle se souvient de quelqu'un.
    vc = m.voix('violoncelle seul', 'violoncelle_seul', 'phase1', 'chant', place=(1.4, 4.0), envoi=2)
    vc.chante(17, 'E4:2 D4:1_ | D4:1 B3:1_ G3:1_ | C4:2 A3:1_ | B3:1 G3:1_ E3:1_ | G3:1 C4:1_ E4:1_ | D4:2 A3:1_ | B3:3_ | E3:.5> A3:2.5_ |', 0.66, phrase=0.18)
    vc.chante(25, 'E4:2 G4:1_ | D4:2 B3:1_ | C4:1 D4:1_ E4:1_ | D4:3_ | E4:1.5 D4:.5_ C4:1_ | D4:1 A4:2_ | E4:3_ |', 0.72, phrase=0.18)
    cor.chante(33, 'D4:2 E4:1_ | A3:3_ | G3:1 B3:1_ D4:1_ | E4:3_ | A3:1 C4:1_ E4:1_ | G4:2 E4:1_ | D4:3_ | A3:.5> D4:2.5_ |', 0.68, phrase=0.12)
    cor.chante(41, 'B3:2 D4:1_ | E4:2 G4:1_ | D4:2 B3:1_ | C4:2 A3:1_ | E4:2 C4:1_ | D4:1 G4:1_ B4:1_ | E4:.5> A4:2.5_ | A4:.5> D5:2.5_ |', 0.74, phrase=0.12)

    # -- Phase 2 : la chaîne se tend. Des croches qui poussent, des trombones qui grondent, la question à trois cors. ------------------
    sp = m.voix('violoncelles, au pas', 'violoncelles_spic', 'phase2', 'marche', effectif=2, placement=0.006)
    al = m.voix('altos, au pas', 'altos_trem', 'phase2', 'lueur', effectif=2)
    tb = m.voix('trombones', 'trombone', 'phase2', 'nappe', effectif=2, envoi=1)
    ti = m.voix('timbales', 'timbales', 'phase2', 'marche', envoi=1)
    ro = m.voix('timbales, roulement', 'timbales_roulement', 'phase2', 'frappe', envoi=2)
    cc = m.voix('caisse de ronde', 'caisse_claire', 'phase2', 'marche', envoi=2, egal=(('bas', 5200, 0.7, 0), ('cloche', 220, 0.8, 1.5)))
    for k in marche:
        m.ostinato(sp, 'X.xxx.' if k % 2 else 'X.xxxx', '0 1 2 0 2 1', 0.60, centre=45, tenue=0.95, mesures=(k, k))
        m.tambour(cc, 'x.....xx..x.' if k % 2 else 'x..x..xxx.xx', 0.42, note='C4', mesures=(k, k), duree=0.4)
        accordee = m._accord_a((k - 1) * 3)
        g = basse(accordee, 43)
        ti.tient(k, 1, [g], 0.66, forme=PLAT, vif=True).tient(k + 2 / 3, 0.5, [g], 0.52, forme=PLAT, vif=True)
    for k in sorted(vides - {32}):
        ro.tient(k + 1 / 3, 1.95, ['A2'], 0.62, forme=MONTE)
    m.nappe(al, 0.50, voix=2, centre=66, forme=ENFLE)
    for t, d, sym in m.grille:
        if sym != '-':
            tb.accords(t / 3 + 1, f'{sym}:{d}', 0.72 if t < 96 else 0.80, voix=3, centre=50, forme=ENFLE if int(t / 3) % 4 == 3 else POSE, lie=False)
    cors = m.voix('trois cors', 'cor', 'phase2', 'reponse', effectif=3, justesse=6, envoi=1)
    cors.chante(1, ronde + reponse, 0.72, phrase=0.08)
    cors.chante(17, 'G4:3> | G4:1 B4:1_ D5:1_ | C5:3_ | B4:3_ | C5:2 G4:1_ | A4:3_ | B4:1 G4:1_ E4:1_ | E4:.5> A4:2.5_ |', 0.72, phrase=0.08)
    cors.chante(25, 'G4:3> | G4:1 B4:1_ D5:1_ | C5:3_ | B4:3_ | C5:2 E5:1_ | D5:3_ | B4:.5> E5:2.5_ |', 0.78, phrase=0.08)
    cors.chante(41, 'B3:2 D4:1_ | E4:2 G4:1_ | D4:2 B3:1_ | C4:2 A3:1_ | E4:2 C4:1_ | D4:1 G4:1_ B4:1_ | E4:.5> A4:2.5_ | A4:.5> D5:2.5_ |', 0.80, phrase=0.08)

    # -- Phase 3 : il récite le règlement de plus en plus vite. Tout le chœur, les trompettes, les cordes qui courent. ----------------
    ch = m.voix('tout le chœur', 'grand_choeur', 'phase3', 'nappe', envoi=2)
    ch.nuances((1, 0.9), (15, 1.0), (31, 1.15), (33, 1.05), (48, 1.15))
    m.nappe(ch, 0.76, voix=4, centre=63, forme=ENFLE)
    co = m.voix('violons, la course', 'violons', 'phase3', 'marche', effectif=2, placement=0.006)
    for k in marche:
        m.ostinato(co, 'x.xxxx' if k % 2 else 'xxxxxx', '3 4 5 6 5 4' if k % 4 != 3 else '4 5 6 7 6 5', 0.52, centre=57, tenue=1.05, mesures=(k, k))
    tr = m.voix('trompettes', 'trompette', 'phase3', 'chant', effectif=2, justesse=4, envoi=2)
    tr.chante(5, 'A4:2> C5:1_ | D5:2 B4:1_ | E5:1> G5:1_ E5:1_ | D5:.5> G5:2.5_ |', 0.76, phrase=0.06)
    tr.chante(13, 'G4:2> E4:1_ | D5:1 G5:1_ B5:1_ | C6:2> A5:1_ | E5:.5> A5:2.5_ |', 0.78, phrase=0.06)
    tr.chante(17, 'E5:2> D5:1_ | D5:1 B4:1_ G4:1_ | C5:2 A4:1_ | B4:1 G4:1_ E4:1_ | G4:1 C5:1_ E5:1_ | D5:2> A4:1_ | B4:3_ | E4:.5> A4:2.5_ |', 0.78, phrase=0.06)
    tr.chante(25, 'E5:2> G5:1_ | D5:2 B4:1_ | C5:1 D5:1_ E5:1_ | D5:3_ | E5:1.5> D5:.5_ C5:1_ | D5:1 A5:2_ | B4:.5> E5:2.5_ |', 0.84, phrase=0.06)
    tr.chante(45, 'E5:2> C5:1_ | D5:1 G5:1_ B5:1_ | E5:.5> A5:2.5_ | A5:.5> D6:2.5_ |', 0.84, phrase=0.06)
    gt = m.voix('grands tambours', 'grande_peau', 'phase3', 'frappe', effectif=2, envoi=3)
    tk = m.voix('taikos, la foule', 'taiko', 'phase3', 'marche', effectif=2, envoi=2)
    for k in marche:
        m.tambour(gt, 'X..x..' if k % 2 else 'X..x.x', 0.72, mesures=(k, k))
        m.tambour(tk, 'X.oxo.' if k % 2 else 'X.oxxx', 0.56, note='C4', mesures=(k, k))
    tu = m.voix('tuba', 'tuba', 'phase3', 'basse', envoi=1)
    m.nappe(tu, 0.70, voix=1, centre=36, forme=POSE, haut=47)
    cy = m.voix('cymbales', 'cymbale', 'phase3', 'lueur', envoi=3)
    for k in (1, 17, 33):
        cy.tient(k, 6, ['C4'], 0.70, forme=PLAT, vif=True)
    cm = m.voix('cymbale qui monte', 'cymbale_montee', 'phase3', 'lueur', envoi=2)
    for k in (16, 32):
        cm.tient(k + 1 / 6, 2.45, ['C4'], 0.58, forme=MONTE)

    # -- L'équipe : quand les joueurs jouent ensemble, le serment lui répond. Une note par mesure, le blanc compris. --------------------
    se = m.voix('le serment', 'grand_choeur_a', 'chant', 'chant', envoi=2)
    haut = m.voix('femmes, au-dessus', 'femmes_a', 'chant', 'reponse', envoi=3)
    h3 = m.voix('cors du serment', 'cor', 'chant', 'reponse', effectif=3, justesse=6, envoi=2)
    se.chante(5, 'E4:3 | D4:3_ | G4:3_ | A4:3_ | B4:3 | D5:3_ | C5:3_ | A4:3_ | G4:3 | B4:3_ | C5:3_ | B4:3_ |', 0.70, phrase=0.14)
    haut.chante(17, 'G4:3 | B4:3_ | C5:3_ | B4:3_ | E5:3 | D5:3_ | E5:3_ | D5:3_ | E5:3 | D5:3_ | E5:3_ | G5:3_ | G5:3 | A5:3_ | A5:3_ |', 0.72, phrase=0.14)
    for p, n in ((se, 0.92), (h3, 0.86)):
        p.chante(33, 'D4:3> | -:3 | G4:3> | E4:3_ | A4:3> | C5:3_ | B4:3> | D5:3_ |', n, phrase=0.08)
    haut.chante(33, 'D5:3> | -:3 | G5:3> | E5:3_ | A5:3> | C6:3_ | B5:3> | D6:3_ |', 0.80, phrase=0.08)
    se.chante(41, 'B4:3 | G4:3_ | B4:3_ | C5:3_ | E5:3 | D5:3_ | A4:3> | D5:3> |', 0.82, phrase=0.10)
    h3.chante(47, 'A4:.5> E4:2.5_ | D5:.5> A4:2.5_ |', 0.80, phrase=0.0)       # la quarte redescend : on lui a répondu
    return m


def eclaircir(s: Scene, dose: float = 5.0) -> Scene:
    """De l'air sur ce qui chante, et rien d'inutile sous le ré le plus grave."""
    for bus in s.bus:
        if bus.startswith('musique.'):
            s.bus[bus] = filtrer(s.bus[bus], filtre('haut', 36, 0.7), filtre('plateau_haut', 2000, 0.7, dose))
    return s


def _leve() -> Cadre:
    m = Cadre('maillons_leve', 'Il se lève', 108, 'Am | Am | Am:1 G/B:1 C:1 | Esus4', mesure=3, boucle=False, salle='nef')
    m.voix('contrebasses', 'contrebasses', 'fond', 'basse', effectif=2).tient(1, 5.6, ['A1'], 0.60, forme=VENUE).tient(4, 2.8, ['E2'], 0.80, forme=MONTE)
    m.voix('violoncelles', 'violoncelles', 'fond', 'nappe', effectif=2).tient(1, 5.6, ['A2', 'E3'], 0.44, forme=VENUE).tient(4, 2.8, ['E3', 'B3'], 0.74, forme=MONTE)
    m.voix('hommes, dans le noir', 'hommes_ou', 'fond', 'nappe', envoi=3).tient(1, 5.6, ['A2', 'E3'], 0.50, forme=VENUE)
    # « Relève ? », tout seul.
    m.voix('le garde', 'soliste_homme', 'garde', 'chant', place=(0.0, 9.0), envoi=4).chante(1.6667, 'A3:.6 D4:3.2_', 0.74, phrase=0.0)
    # Un. Deux. Trois. Personne ne répond : il lève son arme.
    t3 = m.voix('taikos', 'taiko', 'coups', 'frappe', effectif=2, envoi=2)
    gp = m.voix('grande peau', 'grande_peau', 'coups', 'frappe', effectif=2, envoi=3)
    tb = m.voix('trombones', 'trombone', 'coups', 'nappe', effectif=2, envoi=2)
    tu = m.voix('tuba', 'tuba', 'coups', 'basse', envoi=1)
    ho = m.voix('hommes', 'hommes', 'coups', 'nappe', envoi=2)
    gp.tient(1, 2, ['D2'], 0.92, forme=PLAT, vif=True)
    for k, (notes, g) in enumerate(((['A2', 'E3', 'A3'], 'A1'), (['B2', 'G3', 'B3'], 'B1'), (['C3', 'G3', 'C4'], 'C2'))):
        t, n = 3 + k / 3, 0.78 + 0.08 * k
        t3.tient(t, 1, ['C4'], n, forme=PLAT, vif=True)
        gp.tient(t, 1.5, ['D2'], n, forme=PLAT, vif=True)
        tb.tient(t, 0.8, notes, n, forme=FRAPPE, vif=True)
        tu.tient(t, 0.8, [g], n, forme=FRAPPE, vif=True)
        ho.tient(t, 0.8, notes, n, forme=FRAPPE, vif=True)
    # Et tout monte d'un seul souffle jusqu'à sa musique.
    m.voix('timbales, roulement', 'timbales_roulement', 'fond', 'frappe', envoi=2).tient(4, 2.9, ['E2'], 0.84, forme=MONTE)
    m.voix('cymbale qui monte', 'cymbale_montee', 'fond', 'lueur', envoi=2).tient(4, 2.9, ['C4'], 0.60, forme=MONTE)
    m.voix('trois cors', 'cor', 'fond', 'reponse', effectif=3, justesse=6, envoi=1).chante(4, 'E4:.5> A4:2.4_', 0.88, phrase=0.0, forme=MONTE)
    m.voix('tout le chœur', 'grand_choeur', 'fond', 'nappe', envoi=2).tient(4, 2.85, ['E3', 'B3', 'E4', 'A4'], 0.84, forme=MONTE)
    return m


def leve(processus: int = 2) -> Scene:
    """Il se lève : six secondes et demie, au tempo de sa musique, qui entre à la mesure cinq."""
    rng = np.random.default_rng(2)
    m = _leve()
    s = Scene('maillons_leve', 'Le Casque rouge se lève', m.duree, traine=2.0)
    s.reglages = s.musique(m, 0.0, -18.0, processus=processus)
    s.resonner('musique.garde', 'S3-Do_R12', -4.0)
    s.geste('musique.fond', (0, -8), (4.9, -6), (5.0, -7), (6.6, 1.5)).geste('musique.garde', (0, -4))
    s.poser('coup', la_roche(rng, 0.7), 0.0, -18.0, place=(0.0, 7.0), envoi=3, fondus=(0.001, 0.8), egal=(('haut', 40, 0.7, 0),), note='un bloc de pierre lâché')
    s.poser('chaine', la_chaine(rng, 1.1, 6, 1.3, 1.15), 0.35, -26.0, place=(5.0, 9.0), envoi=4, fondus=(0.002, 0.8), egal=(('haut', 70, 0.7, 0), ('bas', 2400, 0.7, 0)), note='la chaîne se tend')
    s.prise('carapace', son('scenes/masse_gemit_01.wav'), 2.0, -31.0, vitesse=0.9, place=(-4.0, 10.0), envoi=5, fondus=(0.4, 0.5), egal=(('haut', 50, 0.7, 0), ('bas', 1500, 0.7, 0)), note='un grand arbre gémit')
    return eclaircir(s)


ELAN = 1.05                               # le temps de reprendre son souffle, puis le coup


def _mue() -> Cadre:
    """Rien que des peaux : ce coup tombe sur n'importe quel accord de la ronde."""
    m = Cadre('maillons_mue', 'Il change de garde', 108, '- | - | -', mesure=3, boucle=False, salle='nef')
    for nom, instrument, notes, effectif, nuance in (('grande peau', 'grande_peau', ['D2'], 2, 1.0), ('grosse caisse', 'grosse_caisse', ['C2'], 2, 0.95), ('taikos', 'taiko', ['C4'], 3, 0.95)):
        m.voix(nom, instrument, 'coup', 'frappe', effectif=effectif, envoi=3).tient(1, 3, notes, nuance, forme=PLAT, vif=True)
    # Il se remet en place : à droite, à gauche, droit devant, mais plus vite qu'avant.
    for nom, x, t in (('à droite', 6.0, 1.0), ('à gauche', -6.0, 1.5), ('droit devant', 0.0, 2.0)):
        m.voix(f'taiko {nom}', 'taiko', 'ronde', 'frappe', effectif=2, place=(x, 8.0), envoi=3).tient(2 + (t - 1.0) / 3, 1.5, ['C4'], 0.86, forme=PLAT, vif=True)
    return m


def mue(processus: int = 2) -> Scene:
    """Il change de phase : la chaîne se tend, l'air manque, tout casse d'un coup, et il se remet en garde plus vite."""
    rng = np.random.default_rng(31)
    s = Scene('maillons_mue', 'Le Casque rouge change de garde', ELAN + 3.6, traine=1.8)
    s.reglages = s.musique(_mue(), ELAN, -17.0, processus=processus)
    s.geste('musique.ronde', (0, -3))
    # L'élan : une chaîne qui file à l'envers, donc qui se tend, et un tronc qui plie. Puis cent millisecondes de rien.
    tendre = la_chaine(rng, 1.0, 8, 1.5, 1.2)[::-1]
    tendre = tendre[-int((ELAN - 0.10) * SR):]
    s.poser('elan', normer(tendre), 0.0, -23.0, place=(3.0, 7.0), envoi=2, fondus=(0.35, 0.03), egal=(('haut', 70, 0.7, 0), ('bas', 2800, 0.7, 0)), note='une chaîne ralentie, à l’envers')
    s.prise('elan', son('scenes/masse_gemit_03.wav'), 0.0, -25.0, vitesse=1.1, place=(-3.0, 7.0), envoi=2, duree=ELAN - 0.10, fondus=(0.40, 0.03), egal=(('haut', 60, 0.7, 0), ('bas', 1800, 0.7, 0)), note='un grand arbre plie')
    # Le coup : la pierre, l'acier, puis les maillons qui retombent.
    s.poser('coup', la_roche(rng, 0.66), ELAN, -13.0, place=(0.0, 6.0), envoi=2, fondus=(0.001, 0.6), egal=(('haut', 38, 0.7, 0),), note='deux blocs de pierre lâchés')
    acier = melanger(3.0, (0.0, 0.0, charger(son('effets/armure_chute_01.wav'), vitesse=0.62)), (0.10, -4.0, un_maillon(rng, 1.0)), (0.55, -8.0, un_maillon(rng, 1.1)), (1.10, -12.0, un_maillon(rng, 1.2)))
    s.poser('acier', normer(acier), ELAN + 0.02, -20.0, place=(1.5, 6.0), envoi=2, fondus=(0.001, 0.8), egal=(('haut', 90, 0.7, 0), ('bas', 3200, 0.7, 0)), note='une armure et des maillons, ralentis')
    return s


def _fin() -> Cadre:
    m = Cadre('maillons_fin', 'Relève', 60, 'D5 | Am7 | G/B | D5', boucle=False, salle='nef')
    # Le dernier coup, puis plus rien.
    for nom, instrument, notes, nuance, role in (('grande peau', 'grande_peau', ['D2'], 1.0, 'frappe'), ('taikos', 'taiko', ['C4'], 0.95, 'frappe')):
        m.voix(nom, instrument, 'coup', role, effectif=2, envoi=3).tient(1, 3, notes, nuance, forme=PLAT, vif=True)
    m.voix('trombones', 'trombone', 'coup', 'nappe', effectif=2, envoi=2).tient(1, 1.2, ['D3', 'A3', 'D4'], 0.92, forme=FRAPPE, vif=True)
    m.voix('contrebasses, coup', 'contrebasses', 'coup', 'basse', effectif=2).tient(1, 1.2, ['D2'], 0.86, forme=FRAPPE, vif=True)
    m.voix('hommes, cri', 'hommes', 'coup', 'nappe', envoi=2).tient(1, 1.1, ['D3', 'A3', 'D4'], 0.92, forme=FRAPPE, vif=True)
    # « Relève. » La même quarte, qui redescend : cette fois, quelqu'un a répondu.
    m.voix('le garde', 'soliste_homme', 'chant', 'chant', place=(0.4, 6.0), envoi=3).chante(1.75, 'D4:1 A3:3.4_', 0.66, phrase=0.0)
    ou = m.voix('hommes, tout bas', 'hommes_ou', 'chant', 'nappe', envoi=2)
    ou.tient(2.25, 3.2, ['A2', 'E3'], 0.52, forme=VENUE).tient(3, 4, ['B2', 'D3', 'G3'], 0.58, forme=POSE).tient(4, 5.5, ['D3', 'A3'], 0.60, forme=S_ETEINT)
    fo = m.voix('femmes, tout bas', 'femmes_ou', 'chant', 'nappe', envoi=3)
    fo.tient(3, 4, ['G4', 'B4'], 0.52, forme=VENUE).tient(4, 5.5, ['A4', 'E5'], 0.56, forme=S_ETEINT)
    al = m.voix('altos', 'altos', 'chant', 'nappe', effectif=2)
    al.tient(2.25, 3.2, ['C4', 'E4'], 0.42, forme=VENUE).tient(3, 4, ['B3', 'D4'], 0.46, forme=POSE).tient(4, 5.5, ['A3', 'E4'], 0.46, forme=S_ETEINT)
    cb = m.voix('contrebasses', 'contrebasses', 'chant', 'basse', effectif=2)
    cb.tient(2.25, 3.2, ['A1'], 0.50, forme=VENUE).tient(3, 4, ['B1'], 0.52, forme=POSE).tient(4, 5.5, ['D2'], 0.54, forme=S_ETEINT)
    # Les derniers mots du serment : « la porte, avec toi ».
    m.voix('cor seul', 'cor', 'chant', 'chant', justesse=2, place=(-1.6, 6.5), envoi=3).chante(3, 'G4:1.5 B4:2.5_ | D5:5.2_', 0.62, phrase=0.0)
    return m


def fin(processus: int = 2) -> Scene:
    """Il tombe, sa chaîne retombe, et quelqu'un lui dit enfin le mot qu'il attendait."""
    rng = np.random.default_rng(5)
    s = Scene('maillons_fin', 'Relève', 16.6, traine=2.0)
    s.reglages = s.musique(_fin(), 0.0, -19.0, processus=processus)
    s.resonner('musique.chant', 'S3-Do_R12', -9.0)
    s.geste('musique.chant', (0, -9), (8.0, -8), (12.0, -5), (16.0, -7))
    s.poser('coup', la_roche(rng, 0.6), 0.0, -16.0, place=(0.0, 6.0), envoi=3, fondus=(0.001, 0.8), egal=(('haut', 38, 0.7, 0),), note='un bloc de pierre lâché')
    armure = melanger(4.5, (0.0, 0.0, charger(son('effets/armure_chute_01.wav'), vitesse=0.46)), (0.55, -5.0, charger(son('effets/armure_chute_02.wav'), vitesse=0.42)), (1.25, -9.0, un_maillon(rng, 1.1)), (1.9, -14.0, un_maillon(rng, 1.3)))
    s.poser('armure', normer(armure), 0.62, -23.0, place=(0.5, 5.0), envoi=4, fondus=(0.002, 1.0), egal=(('haut', 70, 0.7, 0), ('bas', 2600, 0.7, 0)), note='des pièces d’acier jetées au sol, ralenties')
    s.poser('cloche', le_bourdon(0.48, 9.5), 8.0, -30.0, place=(-4.0, 24.0), envoi=5, fondus=(0.02, 2.5), egal=(('haut', 48, 0.7, 0), ('bas', 1600, 0.7, 0)), note='le bourdon de Saint-Étienne, une octave plus bas')
    return eclaircir(s, 4.0)


CREDITS = (
    ('la carapace qui gémit', 'voir la fiche de scenes/masse_gemit', 'Domaine public (PDM 1.0)', 'sons/scenes/catalogue.json'),
    ('le bourdon', 'voir la fiche de scenes/bourdon_01', 'Domaine public (PDM 1.0)', 'sons/scenes/catalogue.json'),
    ('chœurs et voix seule', 'VocalSet : Julia Wilkins, Prem Seetharaman, Alison Wahl, Bryan Pardo', 'CC BY 4.0, crédit obligatoire', 'https://zenodo.org/records/1193957'),
    ('écho de la chapelle Saint-Nicolas, Aix-la-Chapelle', 'Martin Zerwas et Selin Kayku', 'CC BY 4.0, crédit obligatoire', 'https://doi.org/10.5281/zenodo.20428705'),
)

DONJON = Donjon('maillons', "Les Maillons d'Oréa", 'dg_underways', entree, 2.0,
                (Gardien('heaume_rouge', 'Le Casque rouge', 'red_helm', casque_rouge, leve, mue, ELAN, fin),), CREDITS)
