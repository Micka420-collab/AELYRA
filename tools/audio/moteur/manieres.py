"""Les manières de jouer une ligne : qui chante ou joue, sur quelles notes enregistrées, avec quel souffle et quel vibrato.

À part du moteur (ligne.py) : ajouter une manière ne fait pas rejouer les pupitres déjà rendus.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Maniere:
    """Comment la ligne se conduit : souffle, glissés, vibrato, ouverture."""
    famille: str
    couleurs: tuple[str, ...]                        # une seule : fixe ; deux : de la première (doux) à la seconde (fort)
    qui: tuple[str, ...] = ()                        # vide : tout le monde, à tour de rôle
    effectif: int = 1
    attaque: float = 0.16
    relache: float = 0.40
    glisse: tuple[float, float] = (0.085, 0.011)     # durée de base, et par demi-ton
    vibrato: tuple[float, float, float] = (34.0, 5.4, 0.55)   # centièmes, tours par seconde, retard
    prise: float = -45.0                             # d'où l'on attrape la première note, en centièmes
    dynamique: float = 22.0
    brillance: tuple[float, float] = (1700.0, 11000.0)
    ouverture: tuple[float, float] | None = None     # nuances entre lesquelles la voix passe de la première à la seconde couleur
    taille: tuple[float, float] = (0.0, 0.035)       # stature de chacun : décalage des formants, moyenne et dispersion
    largeur: float = 0.38
    grave: float = 0.6                               # coupe-bas, en fraction de la note
    partage: float | None = None                     # note qui sépare les hommes (dessous) des femmes (dessus), pour un chœur entier
    voile: float = 0.0                               # dB retirés à l'éclat (au-dessus de 2 kHz) : à plusieurs, il s'accumule et devient un souffle


@dataclass(frozen=True)
class Articulee(Maniere):
    """Une ligne qui danse (articule.py) : chaque note détachée a son coup de langue ou son coup d'archet."""
    detache: float = 0.028                           # le vide entre deux notes détachées, en secondes
    fond: float = -14.0                              # jusqu'où le son tombe dans ce vide, en dB
    coup: float = 0.018                              # montée d'une note détachée
    doigt: tuple[float, float] = (0.016, 0.001)      # passage d'une note liée à l'autre : durée de base, et par demi-ton
    justesse: float = 3.5                            # écart de chaque note, en centièmes : une main n'est pas un clavier
    souffle: float = 0.6                             # le vibrato s'entend aussi dans la force, en dB
    grain: tuple[float, float, float] = (-26.0, 0.020, 4.0)   # bruit du coup : niveau, durée, rang de l'harmonique autour duquel il souffle


# Les voix qui se fondent : timbre sombre, note droite, peu de souffle (mesuré sur les notes tenues de chacun).
FEMMES = ('f2', 'f3', 'f4', 'f5', 'f6', 'f7', 'f8', 'f9')
HOMMES = ('m2', 'm3', 'm5', 'm6', 'm7', 'm8', 'm9')

MANIERES: dict[str, Maniere] = {
    # Une femme seule. Elle ouvre la bouche quand la phrase grandit. Choisies parmi neuf : un vibrato étroit, un son pur dans l'aigu.
    'soliste': Maniere('choeur', ('ou_pp', 'a'), ('f1',), ouverture=(0.36, 0.66), vibrato=(16.0, 5.1, 0.7)),
    'soliste_ou': Maniere('choeur', ('ou_pp', 'ou_messa'), ('f6',), ouverture=(0.40, 0.80), vibrato=(18.0, 5.2, 0.6)),
    'soliste_autre': Maniere('choeur', ('ou_messa', 'a_forte'), ('f2',), ouverture=(0.42, 0.80), vibrato=(20.0, 5.6, 0.6)),
    'soliste_homme': Maniere('choeur', ('ou_pp', 'a'), ('m6',), ouverture=(0.40, 0.75), vibrato=(16.0, 5.0, 0.7)),
    # Des femmes ensemble : huit personnes, à chacune sa stature, son retard, son vibrato.
    'femmes': Maniere('choeur', ('ou', 'a'), FEMMES, effectif=12, attaque=0.30, relache=0.60, ouverture=(0.40, 0.75), vibrato=(20.0, 5.4, 0.6), prise=-30.0, largeur=0.85, taille=(0.0, 0.03), voile=4.0),
    'femmes_ou': Maniere('choeur', ('ou',), FEMMES, effectif=12, attaque=0.35, relache=0.70, vibrato=(16.0, 5.3, 0.7), prise=-25.0, largeur=0.85, taille=(0.0, 0.03), voile=2.0),
    'femmes_a': Maniere('choeur', ('a',), FEMMES, effectif=12, attaque=0.28, relache=0.60, vibrato=(22.0, 5.5, 0.6), prise=-30.0, largeur=0.85, taille=(0.0, 0.03), voile=4.0),
    # Des hommes ensemble, sept personnes : de fa2 à la4.
    'hommes': Maniere('choeur', ('ou', 'a'), HOMMES, effectif=12, attaque=0.32, relache=0.60, ouverture=(0.40, 0.75), vibrato=(18.0, 5.1, 0.7), prise=-30.0, largeur=0.80, taille=(-0.02, 0.03), voile=4.0),
    'hommes_ou': Maniere('choeur', ('ou',), HOMMES, effectif=12, attaque=0.36, relache=0.70, vibrato=(14.0, 5.0, 0.8), prise=-25.0, largeur=0.80, taille=(-0.02, 0.03), voile=2.0),
    'hommes_a': Maniere('choeur', ('a',), HOMMES, effectif=12, attaque=0.30, relache=0.60, vibrato=(20.0, 5.2, 0.7), prise=-30.0, largeur=0.80, taille=(-0.02, 0.03), voile=4.0),
    # Un archet : il mord, glisse court, vibre serré et plus tôt qu'une voix.
    'violoncelle_seul': Maniere('violoncelle', ('mf_lisse',), ('violoncelle_iowa',), attaque=0.15, relache=0.40, glisse=(0.065, 0.0090), vibrato=(24.0, 5.4, 0.32), prise=-12.0, dynamique=17.0, brillance=(2500.0, 17000.0),
                                taille=(0.0, 0.0), grave=0.72),
    # Les deux qui se répondent à la fête d'Oréa. Une flûte : la langue, puis l'air ; les doigts changent de note d'un coup.
    'flute_vive': Articulee('flute', ('droit',), ('flute',), attaque=0.055, relache=0.10, vibrato=(13.0, 5.2, 0.26), prise=-14.0, dynamique=15.0, brillance=(2600.0, 13000.0),
                            taille=(0.0, 0.0), grave=0.72, detache=0.026, fond=-24.0, coup=0.016, doigt=(0.010, 0.0004), justesse=3.0, souffle=1.0, grain=(-25.0, 0.020, 3.0)),
    # Une flûte à bec : le souffle entre tout de suite, la langue est douce, l'air siffle un peu au bord du biseau.
    'bec_vif': Articulee('bec', ('droit',), ('bec_alto',), attaque=0.045, relache=0.08, vibrato=(10.0, 4.9, 0.34), prise=-20.0, dynamique=10.0, brillance=(3200.0, 12000.0),
                         taille=(0.0, 0.0), grave=0.72, detache=0.030, fond=-26.0, coup=0.014, doigt=(0.009, 0.0004), justesse=3.5, souffle=0.8, grain=(-24.0, 0.022, 3.0)),
    # Une vièle : l'archet change de sens, la corde ne se tait jamais tout à fait.
    'viele': Articulee('viele', ('mf_lisse',), ('alto_iowa',), attaque=0.070, relache=0.14, vibrato=(17.0, 5.6, 0.20), prise=-16.0, dynamique=15.0, brillance=(2600.0, 16000.0),
                       taille=(0.0, 0.0), grave=0.72, detache=0.024, fond=-10.0, coup=0.020, doigt=(0.020, 0.0015), justesse=4.0, souffle=0.6, grain=(-27.0, 0.024, 5.0)),
    # Quelqu'un qui siffle en marchant, un peu faux. Il glisse d'une note à l'autre, et l'attrape toujours par en dessous.
    'siffleur': Articulee('siffle', ('droit',), ('siffle',), attaque=0.045, relache=0.09, vibrato=(20.0, 5.8, 0.30), prise=-70.0, dynamique=9.0, brillance=(3600.0, 12000.0),
                          taille=(0.0, 0.0), grave=0.72, detache=0.045, fond=-34.0, coup=0.024, doigt=(0.048, 0.004), justesse=24.0, souffle=1.6, grain=(-32.0, 0.024, 2.0)),
    # Le chœur entier : quinze personnes, chaque note va aux hommes ou aux femmes selon sa hauteur.
    'grand_choeur': Maniere('choeur', ('ou', 'a'), FEMMES + HOMMES, effectif=12, attaque=0.30, relache=0.60, ouverture=(0.40, 0.75), vibrato=(20.0, 5.3, 0.6), prise=-30.0, largeur=0.85, taille=(0.0, 0.03), partage=59.5, voile=4.0),
    'grand_choeur_ou': Maniere('choeur', ('ou',), FEMMES + HOMMES, effectif=12, attaque=0.35, relache=0.70, vibrato=(16.0, 5.2, 0.7), prise=-25.0, largeur=0.85, taille=(0.0, 0.03), partage=59.5, voile=2.0),
    'grand_choeur_o': Maniere('choeur', ('ou', 'o'), FEMMES + HOMMES, effectif=12, attaque=0.30, relache=0.60, ouverture=(0.30, 0.60), vibrato=(18.0, 5.2, 0.7), prise=-30.0, largeur=0.85, taille=(0.0, 0.03), partage=59.5, voile=3.0),
    'grand_choeur_a': Maniere('choeur', ('a',), FEMMES + HOMMES, effectif=12, attaque=0.26, relache=0.60, vibrato=(22.0, 5.4, 0.6), prise=-30.0, largeur=0.85, taille=(0.0, 0.03), partage=59.5, voile=4.0),
}
