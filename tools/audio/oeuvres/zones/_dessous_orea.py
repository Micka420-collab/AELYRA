"""Dessous d'Oréa : dans la carapace, tout contre le cœur.

Le calme : on descend sous le quai, la pierre est tiède, et elle bat. Un violoncelle marche sur ce cœur et chante déjà, au ralenti,
la musique du Casque rouge : la même ronde, la même question de deux notes. Un cor la repose de très loin. Personne ne répond.
"""
from __future__ import annotations

from ...partition import MONTE, PLAT
from ..outils import Cadre

VENUE = ((0.0, 0.05), (0.40, 1.0), (1.0, 0.75))
ENFLE = ((0.0, 0.55), (0.6, 1.0), (1.0, 0.85))
MEURT = ((0.0, 0.85), (0.20, 1.0), (1.0, 0.08))
VAGUE = ((0.0, 0.20), (0.5, 1.0), (1.0, 0.20))


def calme() -> Cadre:
    m = Cadre('dessous_orea_calme', "Dessous d'Oréa, le calme", 72, """
        Am | Am | Am/G | Am/G | C/E | C/E | Dsus4 | Dsus4 |
        Am | G/B | C | Dsus4 | Em7 | C | G/B | Asus4 |
        C | G/B | Am | Em7 | C | Dsus4 | Esus4 | - """, salle='nef', notes='La carapace est tiède et elle bat.')

    # -- Le fond : le cœur, des cordes très graves, des hommes bouche presque fermée -------------------------------------
    coeur = m.voix('le cœur', 'grande_peau', 'fond', 'frappe', effectif=2, envoi=3, egal=(('bas', 900, 0.7, 0), ('cloche', 130, 0.8, 3.0)))
    for k in range(1, 25):
        coeur.tient(k, 2, ['D2'], 0.56, forme=PLAT, vif=True).tient(k + 0.36 / 4, 2, ['D2'], 0.40, forme=PLAT, vif=True)
    b = m.voix('contrebasses', 'contrebasses', 'fond', 'basse', effectif=2)
    b.nuances((1, 0.8), (9, 0.9), (17, 1.0), (22, 1.1), (23, 0.8))
    m.nappe(b, 0.46, voix=1, centre=35, forme=ENFLE, haut=43)
    c = m.voix('violoncelles', 'violoncelles', 'fond', 'nappe', effectif=2)
    c.nuances((1, 0.8), (9, 0.9), (17, 1.0), (22, 1.1), (23, 0.8))
    m.nappe(c, 0.40, voix=2, centre=50, forme=ENFLE)
    ou = m.voix('hommes, bouche presque fermée', 'hommes_ou', 'fond', 'nappe', envoi=3)
    ou.nuances((1, 0.9), (9, 0.85), (17, 1.0), (22, 1.15), (23, 0.8))
    m.nappe(ou, 0.50, voix=2, centre=53, forme=VENUE)
    a = m.voix('altos', 'altos', 'fond', 'nappe', effectif=2)
    a.nuances((1, 0.7), (9, 0.8), (17, 1.0), (22, 1.1), (23, 0.7))
    m.nappe(a, 0.36, voix=2, centre=62, mesures=(5, 23), forme=VENUE)

    # -- La vie : la harpe descend les barreaux de l'échelle, une clarinette grave se retourne ------------------------------
    h = m.voix('harpe', 'harpe', 'vie', 'marche', envoi=3, justesse=2)
    m.arpege(h, '5 4 3 2 1 - - -', 0.42, pas=0.5, centre=40, mesures=(2, 7))
    m.arpege(h, '4 3 2 1 2 3 - -', 0.40, pas=0.5, centre=43, mesures=(9, 15))
    m.arpege(h, '5 4 3 2 1 2 3 4', 0.42, pas=0.5, centre=43, mesures=(17, 22))
    cl = m.voix('clarinette', 'clarinette', 'vie', 'reponse', envoi=3, justesse=2)
    cl.chante(11, 'G3:2 C4:2_ | A3:3_ -:1 | -:1 E4:2 D4:1_ | C4:3_ G3:1_ | B3:3_ -:1 |', 0.42, phrase=0.12)
    fe = m.voix('femmes, au fond du puits', 'femmes_ou', 'vie', 'lueur', place=(0.0, 22.0), envoi=5)
    fe.tient(17, 7, ['G4', 'E5'], 0.46, forme=VAGUE).tient(19, 7, ['A4', 'E5'], 0.46, forme=VAGUE).tient(21, 7, ['G4', 'D5'], 0.50, forme=VAGUE)

    # -- L'air : la ronde du garde, presque arrêtée ---------------------------------------------------------------------------
    v = m.voix('violoncelle seul', 'violoncelle_seul', 'chant', 'chant', place=(1.0, 3.4), envoi=3)
    v.chante(3, 'A2:3 C3:1_ | E3:3 D3:1_ | C3:2 E3:2_ | G3:3 E3:1_ | -:.5 A2:.5> D3:3_ | D3:2~ -:2 |', 0.62, phrase=0.18)
    v.chante(17, 'E3:3 G3:1_ | D3:2 B2:2_ | C3:3 D3:1_ | E3:2 B2:2_ | C3:2 E3:2_ | -:.5 A2:.5> D3:3_ | E3:3.5_ -:.5 |', 0.66, phrase=0.20)
    cor = m.voix('un cor, très loin', 'cor', 'chant', 'chant', justesse=2, place=(-7.0, 30.0), salle='vallee', envoi=5)
    cor.chante(9, 'A3:3 C4:1_ | D4:2 B3:2_ | E4:3 C4:1_ | -:.5 A3:.5> D4:3_ | B3:3 D4:1_ | C4:2 E4:2_ | D4:3 B3:1_ | -:.5 E4:.5> A4:3_ |', 0.58, phrase=0.14)

    # -- L'ombre : quelque chose fait sa ronde, tout près ---------------------------------------------------------------------------
    m.basses(m.voix('grondement', 'contrebasses_trem', 'ombre', 'basse'), 'x', 0.42, centre=33)
    m.ostinato(m.voix("pouls de l'ombre", 'violoncelles_spic', 'ombre', 'marche', placement=0.006), 'x..x..x.|x..x..xx', '0 1 0', 0.42, centre=43)
    m.tambour(m.voix('son pas', 'taiko', 'ombre', 'frappe', envoi=3, place=(5.0, 12.0)), '..o...x.|..o...xo', 0.46, note='C4')
    m.nappe(m.voix("trombones dans l'ombre", 'trombone', 'ombre', 'nappe', envoi=2), 0.38, voix=2, centre=46, forme=VAGUE)

    # Après la semaine 43, la note de Halmyre.
    m.voix('la note de Halmyre', 'femmes_ou', 'tierce', 'reponse', envoi=4).tient(7, 7, ['F#4'], 0.40, forme=VENUE).tient(22, 4, ['F#4'], 0.40, forme=MEURT)
    return m
