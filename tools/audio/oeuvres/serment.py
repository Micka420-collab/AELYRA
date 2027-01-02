"""« Le Serment », thème principal d'AELYRA.

Une note, un blanc, six notes. Le thème garde le blanc de Halmyre partout où il passe : l'orchestre s'arrête, et
c'est la ville engloutie qui frappe à la place de sa note.
"""
from __future__ import annotations

from ..moteur.jeu import Jeu
from ..partition import DESCEND, MONTE, PLAT, SOUFFLET, Morceau
from ..theorie import basse, nom

# L'orchestre, vu de la salle : (mètres à droite, mètres de distance).
PLACES = {
    'violons': (-4.8, 7.0), 'violons2': (-2.2, 8.0), 'altos': (2.0, 8.0), 'violoncelles': (4.6, 7.2), 'contrebasses': (6.4, 10.0),
    'flute': (-1.2, 10.5), 'hautbois': (0.8, 10.5), 'cor_anglais': (0.8, 9.5), 'clarinette': (-1.2, 11.5), 'basson': (1.4, 11.5),
    'cor': (-4.0, 13.0), 'trompette': (1.6, 14.0), 'trombone': (3.8, 14.0), 'tuba': (5.6, 14.0),
    'voix_hautes': (-2.4, 16.0), 'voix_basses': (2.6, 16.5), 'harpe': (-6.4, 9.5), 'timbales': (2.0, 15.5), 'tambours': (0.0, 14.0),
    'cymbales': (-3.0, 16.0), 'cloches': (-7.0, 13.0), 'proche': (0.0, 4.5),
}


def arpege(p, mesure, symbole, temps, nuance, motif=(0, 1, 2, 3, 4, 3, 2, 1), pas=0.5, centre=50, octave_max=2):
    """Accord brisé, montant puis redescendant, à partir de la basse."""
    from ..theorie import accord
    classes, b = accord(symbole)
    b0 = basse(symbole, centre)
    echelle = [b0] + [h for h in range(b0 + 5, b0 + 12 * octave_max + 5) if h % 12 in classes]
    for k in range(int(round(temps / pas))):
        h = echelle[min(motif[k % len(motif)], len(echelle) - 1)]
        accent = 0.06 if k % 4 == 0 else 0.0
        p.tient(mesure + k * pas / p.morceau.mesure, pas * 2.2, [h], nuance + accent, forme=PLAT)


def serment() -> Morceau:
    m = Morceau('serment', 'Le Serment', [(1, 74), (8, 76), (24, 78), (28, 84), (36, 84), (37, 78), (52, 76), (53, 68), (60, 60)], 60,
                sonie=-16.0, notes='Thème principal')
    P = PLACES

    # -- Le souffle : mesures 1 à 8 ---------------------------------------------------------------
    souffle = m.pupitre('souffle du titan', 'souffle', 'fond', (0.0, 10.0), salle='flanc', envoi=2, role='lueur')
    souffle.tient(1, 8, ['D2'], 0.62).tient(3, 8, ['D2'], 0.50).tient(5, 8, ['D2'], 0.55).tient(7, 8, ['D2'], 0.40)
    souffle.tient(53, 8, ['D2'], 0.45).tient(57, 12, ['D2'], 0.55)

    verre = m.pupitre('verre', 'verre', 'fond', (-3.0, 12.0), envoi=4, role='lueur')
    verre.tient(1.5, 10, ['A5'], 0.42, options={'attaque': 2.5}).tient(2.5, 6, ['D6'], 0.30, options={'attaque': 2.0})
    verre.tient(5, 8, ['E5', 'B5'], 0.34, options={'attaque': 1.8}).tient(7, 8, ['D5', 'A5'], 0.36, options={'attaque': 1.5})
    verre.tient(57, 10, ['A5', 'D6'], 0.36, options={'attaque': 2.0})

    filament = m.pupitre('filament', Jeu('filament', justesse=1.5, placement=0.004), 'chant', P['proche'], envoi=3, role='chant')
    filament.chante(3, 'D4 - G4 E4 | A4 C5 B4 D5 |', 0.70, phrase=0.14)
    filament.chante(5, 'D5:2 -:2', 0.34)
    # Coda : la comptine revient seule, plus lente, telle que la chantent les enfants.
    filament.chante(55, 'D4 - G4 E4 | A4 C5 B4 D5 |', 0.62, phrase=0.14)
    filament.tient(57, 6, ['D4'], 0.40).tient(57.02, 6, ['A4'], 0.36)

    enfants = m.pupitre('voix lointaines', Jeu('voix_ou', justesse=6, options={'effectif': 5, 'attaque': 0.14, 'relache': 0.5, 'vibrato': 0.5}),
                        'chant', (-1.0, 11.0), envoi=5, egal=(('haut', 200, 0.7, 0), ('plateau_haut', 3000, 0.7, 3)), role='reponse')
    enfants.chante(6, 'D5 - G5 E5 | A5 C6 B5 D6:2 -:3 |', 0.42)

    # -- La marche : mesures 9 à 24 ---------------------------------------------------------------
    grille_a = 'Dsus2:4 | C:2 Em:2 | Am7:2 C:2 | G/B:2 Dsus4:2 | G:2 Em:2 | Am:4 | C:2 G/B:1 Am7:1 | Asus4:2 Am:2 |'
    grille_a2 = 'Dsus2:4 | C:2 Em:2 | Am7:2 C:2 | G/B:2 D5:2 | C:2 G/B:2 | Am7:2 Em:2 | C:2 Asus2:2 | Dsus4:2 Dsus2:2 |'

    theme_grave = 'D4:2 -:2 | G4:1.5 A4:.5_ E4:2_ | A4:1.5 B4:.5_ C5:2_ | B4:1 G4:1_ D5:2_ |'
    reponse = 'D5:1.5 C5:.5_ B4:1_ G4:1_ | A4:3 E4:1_ | G4:1.5 A4:.5_ B4:1_ C5:1_ | A4:4_ |'
    celli = m.pupitre('violoncelles, chant', Jeu('violoncelles', effectif=2, vibrato=(5, 5.1, 0.4)), 'chant', P['violoncelles'],
                      egal=(('cloche', 320, 0.9, -1.5), ('cloche', 2400, 0.8, 2.0)), role='chant')
    celli.nuances((9, 0.9), (13, 1.0), (17, 0.8), (24, 0.95))
    celli.chante(9, theme_grave + ' ' + reponse, 0.60)
    cor_anglais = m.pupitre('cor anglais', Jeu('cor_anglais', justesse=2, vibrato=(13, 5.0, 0.45)), 'chant', P['cor_anglais'], envoi=1, role='reponse')
    cor_anglais.chante(9, theme_grave + ' ' + reponse, 0.52, phrase=0.16)

    chant_haut = 'D5:2 -:2 | G5:1.5 A5:.5_ E5:2_ | A5:1.5 B5:.5_ C6:2_ | B5:1 G5:1_ D6:2_ |'
    reponse_haut = 'E6:1.5 D6:.5_ B5:1_ G5:1_ | C6:1.5 B5:.5_ A5:1_ E5:1_ | A5:1.5 G5:.5_ E5:2_ | D5:4_ |'
    v1 = m.pupitre('premiers violons', Jeu('violons', effectif=2, vibrato=(4, 5.4, 0.4)), 'chant', P['violons'],
                   egal=(('plateau_haut', 7500, 0.7, -2.0),), role='chant')
    v1.nuances((17, 0.85), (20, 1.0), (24, 0.85), (25, 0.8), (33, 0.9), (36.9, 1.2), (37, 1.15), (52, 1.2), (53, 0.8))
    v1.chante(17, chant_haut + ' ' + reponse_haut, 0.58)
    flute = m.pupitre('flûte', Jeu('flute', justesse=2, vibrato=(14, 5.3, 0.3)), 'chant', P['flute'], envoi=2, role='reponse')
    flute.chante(17, chant_haut + ' ' + reponse_haut, 0.50, phrase=0.16)

    # Contrechant des violoncelles : il ne parle que quand la mélodie se pose, jamais dans le blanc.
    contre = m.pupitre('violoncelles, contrechant', Jeu('violoncelles', effectif=1, vibrato=(5, 5.0, 0.4)), 'fond', P['violoncelles'], role='reponse')
    contre.chante(18, '-:2 G3:1 B3:1_ | C4:2_ E4:1_ G4:1_ | D4:2_ A3:2_ | -:2 D4:1 B3:1_ | A3:2_ G3:1_ B3:1_ | C4:2_ B3:2_ | A3:4_ |', 0.42)

    altos = m.pupitre('altos, nappe', Jeu('altos', effectif=1), 'fond', P['altos'], egal=(('cloche', 350, 0.8, -2.0),), role='nappe')
    v2 = m.pupitre('seconds violons, nappe', Jeu('violons2', effectif=1), 'fond', P['violons2'], egal=(('plateau_haut', 6000, 0.7, -2.0),), role='nappe')
    altos.nuances((6, 0.25), (9, 0.85), (13, 1.0), (17, 0.8), (24, 1.0), (52, 1.0))
    v2.nuances((6, 0.25), (9, 0.85), (13, 1.0), (17, 0.8), (24, 1.0), (52, 1.0))
    altos.accords(6, 'Dsus2:12', 0.42, voix=2, centre=56, forme=MONTE)
    v2.accords(7, 'Dsus2:8', 0.38, voix=2, centre=66, forme=MONTE)
    altos.accords(9, grille_a + grille_a2, 0.40, voix=2, centre=55)
    v2.accords(9, grille_a + grille_a2, 0.37, voix=2, centre=65)

    basses = m.pupitre('contrebasses', Jeu('contrebasses', effectif=1), 'fond', P['contrebasses'], egal=(('cloche', 180, 0.8, -1.5),), role='basse')
    basses.nuances((4, 0.3), (9, 0.8), (24, 1.0), (25, 0.9), (36, 1.15), (52, 1.15))
    basses.tient(4.5, 18, ['D2'], 0.42, forme=MONTE)
    t = 9.0
    for mot in (grille_a + grille_a2).replace('|', ' ').split():
        s, d = mot.split(':')
        basses.tient(t, float(d), [nom(basse(s, 38))], 0.44)
        t += float(d) / 4

    harpe = m.pupitre('harpe', Jeu('harpe', justesse=2, placement=0.006), 'marche', P['harpe'], envoi=2, role='marche')
    t = 9.0
    for k, mot in enumerate((grille_a + grille_a2).replace('|', ' ').split()):
        s, d = mot.split(':')
        # Dans les deux mesures qui portent le blanc, la harpe se tait aussi au troisième temps.
        if t in (9.0, 17.0):
            arpege(harpe, t, s, 2, 0.50, centre=45)
        else:
            arpege(harpe, t, s, float(d), 0.46, centre=45)
        t += float(d) / 4

    cors = m.pupitre('cors', Jeu('cor', effectif=2, justesse=5), 'chant', P['cor'], envoi=1, egal=(('cloche', 500, 0.8, -1.0),), role='chant')
    cors.nuances((5, 0.6), (13, 0.8), (24, 0.9), (25, 1.0), (33, 1.05), (36, 1.15), (37, 1.15), (52, 1.15))
    cors.chante(5, 'D3:2 -:2 | G3:2 E3:2_ |', 0.34)
    cors.accords(13, 'G:2 Em:2 | Am:4 | C:2 G/B:1 Am7:1 | Asus4:2 Am:2', 0.33, voix=2, centre=55)
    cors.accords(21, 'C:2 G/B:2 | Am7:2 Em:2 | C:2 Asus2:2 | Dsus4:2 Dsus2:2', 0.38, voix=2, centre=57)

    # -- L'envol : mesures 25 à 36 ----------------------------------------------------------------
    cors.chante(25, 'G3:1 D4:3_ | E4:1 D4:1_ B3:2_ | C4:1 G4:3_ | E4:1.5 D4:.5_ A3:2_ | G3:1 D4:3_ | E4:1 G4:1_ E4:1_ D4:1_ | C4:2 E4:2_ | D4:4_ |', 0.68)
    v1.chante(29, 'G4:1 D5:3_ | E5:1 G5:1_ E5:1_ D5:1_ | C5:2 E5:2_ | D5:4_ |', 0.58, octave=0)
    v1.chante(33, 'A4:1 C5:1_ B4:1_ D5:1_ | C5:1 E5:1_ D5:1_ G5:1_ | E5:1 G5:1_ A5:1_ C6:1_ | B5:4_ |', 0.68)
    grille_b = 'G:4 | Em:4 | C:4 | Am7:4 | G/B:4 | C:4 | Am:4 | Dsus4:4 | Am:2 G/B:2 | C:2 G:2 | Em:2 Am:2 | Em7:4 |'
    altos_trem = m.pupitre('altos, trémolo', Jeu('altos_trem', effectif=1), 'marche', P['altos'], role='nappe')
    altos_trem.nuances((25, 0.6), (33, 0.9), (36.9, 1.2))
    altos_trem.accords(25, grille_b, 0.48, voix=2, centre=58, lie=False)
    v2.accords(25, grille_b, 0.42, voix=2, centre=67)
    voix_h = m.pupitre('voix hautes', Jeu('choeur_ah', effectif=1, justesse=6), 'eclat', P['voix_hautes'], envoi=2, role='nappe')
    voix_s = m.pupitre('voix hautes, corps', Jeu('voix_ou_a', justesse=5, options={'effectif': 9}), 'eclat', P['voix_hautes'], envoi=2, role='lueur')
    voix_b = m.pupitre('voix basses', Jeu('choeur_ah', effectif=1, justesse=6), 'eclat', P['voix_basses'], envoi=2, role='nappe')
    for v, c in ((voix_h, 67), (voix_s, 67), (voix_b, 52)):
        v.nuances((25, 0.55), (32, 0.8), (36.9, 1.2), (37, 1.1), (44, 1.0), (49, 1.15), (52.9, 1.2))
        v.accords(27, 'C:4 | Am7:4 | G/B:4 | C:4 | Am:4 | Dsus4:4 | Am:2 G/B:2 | C:2 G:2 | Em:2 Am:2 | Em7:4 |', 0.46, voix=3 if c > 60 else 2, centre=c)

    ostinato = m.pupitre('violoncelles, marche', Jeu('violoncelles_spic', effectif=2, placement=0.007), 'marche', (4.0, 7.5),
                         egal=(('cloche', 250, 0.8, -2.0), ('cloche', 3000, 0.8, 2.5)), role='marche')
    ostinato.nuances((25, 0.7), (33, 0.95), (36.9, 1.2), (37, 1.0), (52, 1.1))
    harpe.nuances((9, 1), (24, 1), (25, 1.1), (36, 1.2))
    t = 25.0
    for mot in grille_b.replace('|', ' ').split():
        s, d = mot.split(':')
        g = basse(s, 43)
        q = g + 7 if (g + 7) % 12 in (0, 2, 4, 7, 9, 11) else g + 12
        for k in range(int(float(d) * 2)):
            accent = {0: 0.16, 3: 0.09, 6: 0.09}.get(k % 8, 0.0)
            ostinato.tient(t + k / 8, 0.42, [(g, q, g + 12, g, q, g + 12, q, g + 12)[k % 8]], 0.50 + accent, forme=PLAT)
        basses.tient(t, float(d), [nom(basse(s, 36))], 0.52)
        arpege(harpe, t, s, float(d), 0.42, motif=(0, 1, 2, 3, 4, 5, 6, 5, 4, 3, 2, 3, 4, 3, 2, 1), pas=0.25, centre=50)
        t += float(d) / 4

    pas = m.pupitre('le pas du titan', Jeu('grande_peau', justesse=0, placement=0.004), 'marche', P['tambours'], envoi=3,
                    egal=(('cloche', 60, 0.8, 1.5), ('cloche', 260, 0.9, -3.0)), role='frappe')
    caisse = m.pupitre('grosse caisse', Jeu('grosse_caisse', justesse=0, placement=0.004), 'marche', P['timbales'], envoi=2, role='marche')
    # Le titan marche : un pas lourd, un pas plus léger. Il ralentit avant le blanc.
    for b in range(25, 37):
        n = 0.42 + 0.030 * (b - 25)
        pas.tient(b, 1, ['D2'], n + 0.10, forme=PLAT).tient(b + 0.5, 1, ['G2'], n - 0.06, forme=PLAT)
        if b >= 33:
            pas.tient(b + 0.75, 1, ['A2'], n - 0.10, forme=PLAT)
            caisse.tient(b, 2, ['C2'], n + 0.05, forme=PLAT)
    roul = m.pupitre('roulement de timbales', Jeu('timbales_roulement', justesse=0), 'marche', P['timbales'], envoi=2, role='marche')
    roul.tient(35, 8, ['A2'], 0.72, forme=((0, 0.12), (0.7, 0.6), (1, 1.15)))
    monte = m.pupitre('cymbale qui monte', Jeu('cymbale_montee', justesse=0), 'marche', P['cymbales'], envoi=2, role='marche')
    # Le sommet de l'enregistrement est à 3,6 s : on le pose sur le premier temps du serment.
    for cible, n in ((9, 0.42), (37, 0.95), (45, 0.70)):
        s = m.seconde((cible - 1) * 4) - 3.55
        monte.tient(1 + _temps(m, s) / 4, 5, ['C4'], n, forme=PLAT)

    # -- Le serment : mesures 37 à 52 -------------------------------------------------------------
    serment_blanches = 'D5:2> -:2 | G5:2> E5:2 | A5:2> C6:2 | B5:2> D6:2 |'
    grille_c = 'D5:2 -:2 | G:2 Em:2 | Am:2 C:2 | G/B:2 D5:2 |'
    grille_c2 = 'Dsus2:2 G/B:2 | C:2 Em7:2 | Am7:2 C:2 | G:2 Dsus4:2 |'
    grille_c3 = 'Em:2 C:2 | Am7:2 G/B:2 | C:2 Em:2 | Am:2 Asus4:2 |'
    grille_c4 = 'D5:2 -:2 | G:2 Em:2 | Am:2 C:2 | G/B:2 Dsus2:2 |'
    trompettes = m.pupitre('trompettes', Jeu('trompette', effectif=2, justesse=4), 'chant', P['trompette'], envoi=1,
                           egal=(('cloche', 1100, 0.9, -1.0), ('plateau_haut', 6000, 0.7, -2.0)), role='chant')
    trompettes.chante(37, serment_blanches, 0.80, octave=0)
    v1.chante(37, serment_blanches, 0.80)
    # Deuxième énoncé : le canon des deux clochers d'Aumelin. La seconde voix entre d'un temps en retard,
    # et sa première note tombe exactement dans le blanc de la première.
    v1.chante(41, serment_blanches, 0.76)
    trompettes.chante(41, 'D5:2> -:2 | G5:2 E5:2_ | A5:2 C6:2_ | B5:2 D6:2_ |', 0.70)
    cors.chante(37, 'D4:2> -:2 | G4:2> E4:2 | A3:2> C4:2 | B3:2> D4:2 |', 0.78)
    cors.chante(41, '-:2 D4:2> | -:2 G4:2> | E4:2 A3:2> | A3:1~ C4:1_ B3:2_ | D4:4_ |', 0.80)
    # Relance.
    v1.chante(45, 'E5:1 G5:1_ E6:2_ | C6:1 E6:1_ D6:2_ | G5:1 C6:1_ B5:2_ | A5:1 B5:1_ C6:1_ D6:1_ |', 0.78)
    cors.chante(46, 'E4:2 D4:2_ | C4:2 B3:2_ | C4:2 A3:2_ |', 0.70)
    trompettes.chante(47, 'G5:2 E5:2_ | A5:2 D5:2_ |', 0.62)
    # Troisième énoncé, tout l'orchestre.
    v1.chante(49, serment_blanches.replace('D6:2 |', 'D6:6 |'), 0.88)
    trompettes.chante(49, serment_blanches.replace('D6:2 |', 'D6:6 |'), 0.88)
    cors.chante(49, 'D4:2> -:2 | G4:2> E4:2 | A3:2> C4:2 | B3:2> D4:6 |', 0.88)

    trombones = m.pupitre('trombones', Jeu('trombone', effectif=1, justesse=4), 'eclat', P['trombone'], envoi=1, egal=(('cloche', 300, 0.8, -2.0),), role='nappe')
    tuba = m.pupitre('tuba', Jeu('tuba', justesse=3), 'eclat', P['tuba'], envoi=1, egal=(('cloche', 160, 0.8, -2.0),), role='basse')
    for i, g in enumerate((grille_c, grille_c2, grille_c3, grille_c4)):
        b = 37 + 4 * i
        n = (0.80, 0.72, 0.74, 0.88)[i]
        trombones.accords(b, g, n, voix=3, centre=53, lie=False)
        altos.accords(b, g, n - 0.12, voix=2, centre=60, lie=False)
        v2.accords(b, g, n - 0.10, voix=2, centre=70, lie=False)
        for v, c in ((voix_h, 70), (voix_s, 70), (voix_b, 53)):
            v.accords(b, g, n - 0.10, voix=3 if c > 60 else 2, centre=c, lie=False)
        t = float(b)
        for mot in g.replace('|', ' ').split():
            s, d = mot.split(':')
            if s != '-':
                tuba.tient(t, float(d), [nom(basse(s, 36))], n - 0.05)
                basses.tient(t, float(d), [nom(basse(s, 36))], n - 0.12)
                g0 = basse(s, 43)
                for k in range(int(float(d) * 2)):
                    ostinato.tient(t + k / 8, 0.40, [g0 if k % 2 == 0 else g0 + 12], n - 0.14 + (0.12 if k == 0 else 0), forme=PLAT)
                arpege(harpe, t, s, float(d), 0.50, motif=(0, 2, 3, 4, 5, 6, 5, 4), pas=0.25, centre=50)
            t += float(d) / 4

    timbales = m.pupitre('timbales', Jeu('timbales', justesse=0, placement=0.005), 'marche', P['timbales'], envoi=2, role='marche')
    cymbale = m.pupitre('cymbales', Jeu('cymbale', justesse=0), 'marche', P['cymbales'], envoi=2, role='lueur')
    for b, n in ((37, 0.95), (45, 0.85), (49, 1.0)):
        cymbale.tient(b, 6, ['C4'], n, forme=PLAT)
    for b in range(37, 53):
        blanc = b in (37, 49)
        n = 0.80 if b < 45 else 0.86 if b < 49 else 0.95
        pas.tient(b, 1, ['D2'], n, forme=PLAT)
        caisse.tient(b, 2, ['C2'], n - 0.05, forme=PLAT)
        timbales.tient(b, 1.5, ['D3' if b % 4 != 2 else 'E3'], n - 0.12, forme=PLAT)
        if not blanc and b != 52:
            pas.tient(b + 0.5, 1, ['G2'], n - 0.12, forme=PLAT)
            pas.tient(b + 0.75, 1, ['A2'], n - 0.22, forme=PLAT)
            if b % 2 == 0:
                pas.tient(b + 0.875, 1, ['A2'], n - 0.26, forme=PLAT)
    roul.tient(47.5, 6, ['A2'], 0.66, forme=((0, 0.10), (0.6, 0.5), (1, 1.15)))

    # -- Le blanc. Halmyre frappe à la place de sa note, et rien d'autre ne sonne. ------------------
    coup = m.pupitre('le coup de Halmyre', Jeu('coup', justesse=0, placement=0.0), 'chant', (0.0, 9.0), salle='flanc', envoi=2, role='coup')
    for b, n in ((4.0 - 0.75, 0.0), (37.5, 0.80), (49.5, 0.86)):
        if n:
            coup.tient(b, 4, ['D2'], n, forme=PLAT)
    # Et quand la chanson est finie, un dernier coup que personne n'attendait : le treizième.
    coup.tient(58.5, 6, ['D2'], 0.62, forme=PLAT)

    # -- Coda : mesures 53 à 60 -------------------------------------------------------------------
    altos.accords(54, 'Dsus2:12', 0.34, voix=2, centre=57, forme=((0, 0.2), (0.4, 1), (1, 0.25)))
    basses.tient(54, 14, ['D2'], 0.36, forme=((0, 0.2), (0.4, 1), (1, 0.2)))
    cloche = m.pupitre('cloche sans tierce', Jeu('cloche', justesse=1), 'chant', P['cloches'], envoi=4, role='reponse')
    cloche.tient(9, 4, ['D4'], 0.40).tient(17, 4, ['D4'], 0.36).tient(25, 4, ['G4'], 0.36).tient(53, 6, ['D4'], 0.42)
    return m


def _temps(m: Morceau, seconde: float) -> float:
    """L'inverse de `seconde` : le temps musical qui tombe à un instant donné."""
    import numpy as np
    return float(np.interp(seconde, m._s, m._t))
