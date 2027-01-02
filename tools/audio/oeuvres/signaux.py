"""Les signaux : ce que la musique dit en quelques secondes. Annonces de donjon, victoires, quêtes, butin, mort.

Tous tiennent sur ré et la : ils se posent sur n'importe quelle musique du jeu sans jurer. Les annonces de donjon ont
toutes le même squelette (une aspiration, un coup, l'appel du serment et son blanc), puis le visage du lieu.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from ..moteur import nature as N
from ..partition import DESCEND, MONTE, PLAT
from .outils import Cadre


@dataclass
class Signal:
    morceau: Cadre
    usage: str
    # Bruits du lieu posés par-dessus : (seconde, décibels par rapport au plus fort de la musique, son).
    bruits: tuple = field(default_factory=tuple)
    sonie: float = -18.0          # au plus fort, sur 400 ms
    couche: str | None = None     # couche à part, que le jeu ajoute ou non


SIGNAUX: dict[str, Callable[[], Signal]] = {}


def _signal(f):
    SIGNAUX[f.__name__] = f
    return f


def _cadre(nom, titre, tempo, grille, **k) -> Cadre:
    return Cadre(nom, titre, tempo, grille, boucle=False, **k)


# -- Donjons : l'annonce d'entrée ---------------------------------------------------------------

def _seuil(nom: str, titre: str, *, raid: bool = False, revelee: bool = False, salle: str = 'nef') -> Cadre:
    """Le squelette commun, à soixante battements par minute : deux secondes d'aspiration, le coup, puis l'appel."""
    m = _cadre(nom, titre, 60, 'Dsus2 | Dsus2 | D5' if not revelee else 'Dsus2 | Dsus2 | D', salle=salle, revelee=revelee, sonie=-14.0)
    # L'aspiration : tout monte vers la porte.
    m.voix('timbales qui montent', 'timbales_roulement', 'fond', 'frappe', envoi=2).tient(1, 2.0, ['D3'], 0.78, forme=MONTE)
    m.voix('cymbale qui monte', 'cymbale_montee', 'fond', 'lueur', envoi=2).tient(1, 2.0, ['C4'], 0.62, forme=MONTE)
    m.voix('cordes graves', 'contrebasses_trem', 'fond', 'basse').tient(1, 2.0, ['D2'], 0.70, forme=MONTE).tient(1.5, 6.0, ['D2'], 0.62, forme=DESCEND, vif=True)
    m.voix('violoncelles', 'violoncelles_trem', 'fond', 'nappe').tient(1, 2.0, ['A2', 'D3'], 0.62, forme=MONTE).tient(1.5, 5.0, ['D3', 'A3'], 0.56, forme=DESCEND, vif=True)
    # Le coup.
    m.voix('la porte', 'coup', 'fond', 'coup', envoi=3).tient(1.5, 4, ['D2'], 0.95)
    m.voix('grands tambours', 'grande_peau', 'fond', 'frappe', effectif=2, envoi=3).tient(1.5, 3, ['D2'], 0.98, forme=PLAT, vif=True)
    m.voix('taikos', 'taiko', 'fond', 'frappe', effectif=2, envoi=2).tient(1.5, 2, ['C4'], 0.95, forme=PLAT, vif=True)
    m.voix('cymbale', 'cymbale', 'fond', 'lueur', envoi=3).tient(1.5, 6, ['C4'], 0.80, forme=PLAT, vif=True)
    m.voix('trombones', 'trombone', 'fond', 'nappe', effectif=2, envoi=2).tient(1.5, 3.2, ['D3', 'A3', 'D4'], 0.86, forme=DESCEND, vif=True)
    m.voix('tuba', 'tuba', 'fond', 'basse', envoi=2).tient(1.5, 3.4, ['D2'], 0.86, forme=DESCEND, vif=True)
    # L'appel : la première note du serment, son blanc, puis deux notes qui restent en l'air.
    c = m.voix('cors', 'cor', 'fond', 'chant', effectif=3, justesse=6, envoi=2)
    # Partout, le blanc de Halmyre. Dans le seul donjon d'après la semaine 43, la note qui manquait est là.
    c.chante(1, '-:2 D4:1> F#4:1_ | G4:1.5> E4:2.5_ |' if revelee else '-:2 D4:1> -:1 | G4:1.5> E4:2.5_ |', 0.84, phrase=0.0)
    if raid:
        m.voix('trompettes', 'trompette', 'fond', 'chant', effectif=2, justesse=4, envoi=2).chante(1, '-:2 A4:1> -:1 | D5:1.5> B4:2.5_ |', 0.80, phrase=0.0)
    v = m.voix('voix', 'grand_choeur', 'fond', 'nappe', envoi=3)
    v.tient(1, 2.0, ['A3', 'D4'], 0.50, forme=MONTE).tient(1.5, 5.5, ['D3', 'A3', 'D4', 'A4'], 0.80, forme=DESCEND)
    return m


def _donjon(nom, titre, usage, bruits=(), **k):
    def poser(visage):
        def fabrique() -> Signal:
            m = _seuil(nom, titre, **k)
            visage(m)
            return Signal(m, usage, tuple(bruits), -13.0)
        fabrique.__name__ = nom
        return _signal(fabrique)
    return poser


@_donjon('annonce_murmures', 'La Galerie des Murmures', "Entrée du donjon dg_memory_gallery", ((0.0, -13.0, lambda r: N.pages(8 * N.SR, r, force=N.rafales(8 * N.SR, r, 1.6, 1.6))),), salle='galerie')
def _murmures(m):
    m.voix('piano, à l\'envers', 'piano', 'fond', 'reponse', envoi=4).chante(2, 'D5:.5 B4:.5 C5:.5 A4:.5 E4:.5 G4:.5 -:.5 D4:.5 |', 0.60, detache=1.8, phrase=0.0)
    m.voix('murmures', 'grand_choeur_ou', 'fond', 'nappe', envoi=5).tient(1.75, 6, ['E4', 'A4'], 0.60)


@_donjon('annonce_mille_noms', 'La Nuit des Mille Noms', "Entrée du raid dg_thousand_names", raid=True)
def _mille_noms(m):
    for i, (instr, h) in enumerate((('hautbois', 'A4'), ('clarinette', 'D5'), ('violon_seul', 'E5'), ('flute', 'A5'))):
        m.voix(f'visage {i + 1}', instr, 'fond', 'reponse', place=((-6, 6, -3, 3)[i], 8.0), envoi=3).tient(1.75 + i * 0.125, 0.9, [h], 0.72, vif=True)
    m.voix('tous les noms', 'grand_choeur_a', 'fond', 'nappe', envoi=3, options={'effectif': 12}).tient(2, 5, ['D4', 'A4', 'D5', 'E5'], 0.78, forme=MONTE)
    m.voix('second coup', 'grande_peau', 'fond', 'frappe', effectif=2, envoi=3).tient(2, 2, ['D2'], 0.95, forme=PLAT, vif=True).tient(2.75, 2, ['D2'], 1.0, forme=PLAT, vif=True)


@_donjon('annonce_vannes', 'Sous les Vannes-Basses', "Entrée du donjon dg_low_sluices", ((0.0, -10.0, lambda r: N.ressac(9 * N.SR, r, periode=4.2)),), salle='flanc')
def _vannes(m):
    m.voix('cloche rouillée', 'cloche_rouillee', 'fond', 'reponse', envoi=4).tient(1.75, 5, ['D4'], 0.66).tient(2.5, 5, ['A3'], 0.60)
    m.voix('voix noyées', 'grand_choeur', 'fond', 'nappe', envoi=5, options={'effectif': 6}).tient(1.875, 5, ['C4', 'E4', 'G4'], 0.60)


@_donjon('annonce_maison', "La Maison de l'hôte", "Entrée du donjon dg_absent_house", ((4.6, -14.0, lambda r: N.grincement(r, 1.1, grave=190, lent=16, vite=60)),), salle='veillee')
def _maison(m):
    m.voix('une valse, derrière la porte', 'piano', 'fond', 'reponse', envoi=3, egal=(('bas', 1800, 0.7, 0),)).chante(2, 'A3:.33 [E4,C5]:.33 [E4,C5]:.34 G3:.33 [E4,B4]:.33 [E4,B4]:.34 A3:.33 [E4,C5]:.33 [E4,A4]:1.34 |', 0.58, phrase=0.0)


@_donjon('annonce_greffe', 'Le Greffe des Serments', "Entrée du donjon dg_oath_registry", salle='galerie')
def _greffe(m):
    m.voix('la rature', 'violoncelles_trem', 'fond', 'reponse', envoi=2).tient(1.75, 0.9, ['A2', 'E3'], 0.90, forme=MONTE, vif=True)
    m.voix('le tampon', 'grande_peau', 'fond', 'frappe', envoi=2).tient(2, 1, ['A2'], 0.95, forme=PLAT, vif=True)
    m.voix('la plume', 'violons_pizz', 'fond', 'marche', envoi=2).chante(2, '-:1 E5:.25 D5:.25 A4:.25 E4:.25 D4:.5 -:1.5 |', 0.66, phrase=0.0)


@_donjon('annonce_ancre', "L'Ancre rouillée", "Entrée du donjon dg_rusted_anchor", ((2.6, -9.0, lambda r: N.grincement(r, 3.2, grave=48, lent=5, vite=17, matiere='metal')),), salle='flanc')
def _ancre(m):
    m.voix('cloche rouillée', 'cloche_rouillee', 'fond', 'reponse', envoi=4).tient(1.875, 5, ['A3'], 0.72)
    m.voix('trombones, dans le dos', 'trombone', 'fond', 'nappe', envoi=3).tient(2, 5, ['A2', 'E3'], 0.74, forme=MONTE)


@_donjon('annonce_fourneau', 'Le Haut-Fourneau muet', "Entrée du donjon dg_mute_furnace", ((1.7, -8.0, lambda r: N.feu(6 * N.SR, r, vif=0.9)),))
def _fourneau(m):
    e = m.voix('enclumes', 'fer', 'fond', 'frappe', effectif=2, envoi=3, options={'tenue': 0.8})
    for t in (1.75, 1.875, 2.0, 2.25, 2.375, 2.5):
        e.tient(t, 1, ['A3'], 0.86 if t in (2.0, 2.5) else 0.72, forme=PLAT, vif=True)


@_donjon('annonce_veilles', 'Le Couloir des veilles', "Entrée du donjon dg_halmyre_gate", salle='flanc')
def _veilles(m):
    m.voix('la lance', 'bois', 'fond', 'frappe', envoi=5).tient(1.75, 1, ['D4'], 0.95, forme=PLAT, vif=True).tient(2, 1, ['D4'], 0.85, forme=PLAT, vif=True)
    m.voix('une veilleuse', 'soliste', 'fond', 'reponse', envoi=3).tient(2.25, 3.5, ['A4'], 0.70, forme=MONTE)


@_donjon('annonce_pont', 'Le Pont qui crie', "Entrée du donjon dg_cut_bridge", ((0.0, -11.0, lambda r: N.vent(10 * N.SR, r, force=0.2 + 0.8 * N.rafales(10 * N.SR, r, 3.0, 1.2), aigu=1.4)),
                                                                                        (3.6, -14.0, lambda r: N.grincement(r, 2.4, grave=90, lent=8, vite=30, matiere='corde'))), salle='vallee')
def _pont(m):
    m.voix('le grand cri', 'trombone', 'fond', 'reponse', effectif=2, envoi=5, place=(3.0, 30.0)).chante(2, '-:1 D4:.33> D4:.33> E4:1.34> A3:1_ |', 0.84, phrase=0.0)


@_donjon('annonce_phare', 'Le Phare mort', "Entrée du donjon dg_dead_beacon", ((0.0, -12.0, lambda r: N.sifflement(10 * N.SR, r, (62, 69), force=0.3 + 0.7 * N.rafales(10 * N.SR, r, 3.0, 1.0))),), salle='vallee')
def _phare(m):
    b = m.voix('trois brefs, un long', 'timbales', 'fond', 'reponse', envoi=5)
    d = m.voix('leur écho', 'timbales', 'fond', 'reponse', place=(9.0, 24.0), envoi=7)
    for t, l in ((1.75, 0.3), (1.8125, 0.3), (1.875, 0.3), (1.9375, 2.5)):
        b.tient(t, l, ['A2'], 0.82, forme=PLAT, vif=True)
        d.tient(t + 0.25, l, ['A2'], 0.90, forme=PLAT, vif=True)


@_donjon('annonce_breche', "Le Couloir d'en face", "Entrée du donjon dg_breach, après la semaine 43 : la note de Halmyre y est", revelee=True, salle='flanc')
def _breche(m):
    k = m.voix('on frappe', 'coup', 'fond', 'frappe', place=(0.0, 16.0), envoi=4)
    r = m.voix('on répond', 'petite_peau', 'fond', 'reponse', place=(0.0, 4.0), envoi=1)
    for i in range(3):
        k.tient(1.75 + i / 12, 2, ['D2'], 0.85)
        r.tient(2.25 + i / 12, 0.6, ['A3'], 0.85, forme=PLAT, vif=True)


@_signal
def annonce_danger() -> Signal:
    m = _cadre('annonce_danger', 'Trop fort pour toi', 60, 'D5 | D5 | D5', salle='flanc')
    # Do contre si, tout en bas : le seul frottement permis, réservé au danger.
    m.voix('menace', 'contrebasses_trem', 'peril', 'basse', envoi=2).tient(1.5, 7, ['C2'], 0.72, forme=MONTE)
    m.voix('menace, contre', 'violoncelles_trem', 'peril', 'nappe', envoi=2).tient(1.625, 6.5, ['B2'], 0.70, forme=MONTE)
    m.voix('métal', 'metal', 'peril', 'lueur', envoi=2).tient(1.75, 5.5, ['A3'], 0.62, forme=MONTE)
    k = m.voix('un cœur', 'grande_peau', 'peril', 'frappe', envoi=3)
    for t in (2, 2.09, 2.5, 2.59, 3, 3.09):
        k.tient(t, 1, ['D2'], 0.80 if round(t % 0.5, 2) == 0 else 0.62, forme=PLAT, vif=True)
    return Signal(m, "S'ajoute à l'annonce quand le groupe est sous le niveau conseillé", (), -17.0, 'peril')


# -- Donjons : pendant et après --------------------------------------------------------------------

@_signal
def victoire_boss() -> Signal:
    m = _cadre('victoire_boss', 'Le gardien est vaincu', 90, 'C:2 G/B:2 | Am7:2 C:2 | D5 | D5')
    c = m.voix('cors', 'cor', 'fond', 'chant', effectif=3, justesse=6, envoi=2)
    c.chante(1, 'G4:1> E4:1_ G4:1> B4:1_ | C5:1.5> A4:.5_ G4:1_ C5:1_ | D5:6_', 0.82, phrase=0.10)
    m.voix('trompettes', 'trompette', 'fond', 'chant', effectif=2, justesse=4, envoi=2).chante(1, '-:4 | E5:1.5> C5:.5_ E5:1_ G5:1_ | A5:6_', 0.80, phrase=0.10)
    m.voix('trombones', 'trombone', 'fond', 'nappe', effectif=2, envoi=2).accords(1, 'C:2 G/B:2 | Am7:2 C:2 | D5:6', 0.76, voix=3, centre=52)
    m.basses(m.voix('contrebasses', 'contrebasses', 'fond', 'basse'), 'X...', 0.66, centre=38)
    m.nappe(m.voix('violons', 'violons_trem', 'fond', 'nappe', effectif=2), 0.62, voix=3, centre=72)
    m.nappe(m.voix('voix', 'grand_choeur', 'fond', 'nappe', envoi=3), 0.76, voix=4, centre=64)
    t = m.voix('timbales', 'timbales', 'fond', 'frappe', envoi=2)
    t.chante(1, 'D3:1! -:2 A2:.5! A2:.5! | A2:1! -:1 A2:.5! A2:.5! D3:.5! D3:.5! | D3:2! -:2 |', 0.80, phrase=0.0)
    m.voix('grands tambours', 'grande_peau', 'fond', 'frappe', effectif=2, envoi=3).tient(1, 2, ['D2'], 0.86, forme=PLAT, vif=True).tient(3, 3, ['D2'], 1.0, forme=PLAT, vif=True)
    m.voix('cymbale', 'cymbale', 'fond', 'lueur', envoi=3).tient(3, 6, ['C4'], 0.86, forme=PLAT, vif=True)
    m.voix('cloche sans tierce', 'cloche', 'fond', 'reponse', envoi=4).tient(3, 6, ['D4'], 0.62)
    return Signal(m, "Fin d'un combat de boss gagné", (), -14.0)


@_signal
def premiere_victoire() -> Signal:
    """La toute première équipe du serveur à finir un donjon : une fanfare qu'on n'entend qu'une fois dans une vie de joueur."""
    m = _cadre('premiere_victoire', 'Les premiers', 100, 'D5 | Dsus2 | C | G/B:2 Am7:2 | C:2 Dsus4:2 | Dsus2 | C | G/B:2 C:2 | D5 | D5', sonie=-13.0,
               notes="Un silence de victoire, un roulement, puis tout l'orchestre. Le serment entier, blanc compris, en réponse des cloches.")
    m.voix('roulement', 'timbales_roulement', 'fond', 'frappe', envoi=2).tient(1, 4, ['D3'], 0.86, forme=MONTE).tient(8.5, 2, ['A2'], 0.86, forme=MONTE)
    m.voix('cymbale qui monte', 'cymbale_montee', 'fond', 'lueur', envoi=2).tient(1, 4, ['C4'], 0.70, forme=MONTE).tient(8.5, 2, ['C4'], 0.76, forme=MONTE)
    t = m.voix('trompettes', 'trompette', 'fond', 'chant', effectif=3, justesse=4, envoi=2)
    t.chante(1, '-:2 A4:.5! A4:.5! A4:1> |', 0.80, phrase=0.0)
    t.chante(2, 'D5:3> A4:.5! D5:.5! | E5:1.5> D5:.5_ C5:1_ G4:1_ | B4:1> D5:1_ E5:1> C5:1_ | G5:1.5> E5:.5_ D5:1> G5:1_ | A5:3> A4:.5! D5:.5! | G5:1.5> E5:.5_ C5:1> E5:1_ | D5:1> G5:1_ G5:1> E5:1_ | A5:7>', 0.86, phrase=0.10)
    c = m.voix('cors', 'cor', 'fond', 'reponse', effectif=3, justesse=6, envoi=2)
    c.chante(1, '-:3 D4:.5! D4:.5! |', 0.80, phrase=0.0)
    c.chante(2, 'D4:2> A4:2_ | G4:2> E4:2_ | D4:1> G4:1_ A4:1> E4:1_ | E4:2> A4:2_ | D4:1> E4:1_ A4:2_ | G4:2> C5:2_ | B4:2> C5:2_ | D5:7>', 0.84, phrase=0.10)
    m.voix('trombones', 'trombone', 'fond', 'nappe', effectif=2, envoi=2).accords(2, 'Dsus2:4 | C:4 | G/B:2 Am7:2 | C:2 Dsus4:2 | Dsus2:4 | C:4 | G/B:2 C:2 | D5:4 | D5:3', 0.80, voix=3, centre=52)
    m.basses(m.voix('tuba', 'tuba', 'fond', 'basse', envoi=1), 'X.x.', 0.74, centre=38, mesures=(2, 8))
    m.basses(m.voix('contrebasses', 'contrebasses', 'fond', 'basse', effectif=2), 'X...', 0.74, centre=38, mesures=(2, 10))
    m.ostinato(m.voix('violons, envol', 'violons_trem', 'fond', 'marche', effectif=2), 'x.x.x.x.', '4 5 6 7 6 5', 0.68, centre=57, tenue=1.6, mesures=(2, 9))
    m.nappe(m.voix('voix', 'grand_choeur', 'fond', 'nappe', envoi=3), 0.80, voix=4, centre=66, mesures=(2, 10))
    m.voix('voix hautes', 'grand_choeur_a', 'fond', 'nappe', envoi=3, options={'effectif': 12}).chante(6, 'A4:4 | C5:4_ | B4:2 C5:2_ | D5:7_', 0.78, phrase=0.10)
    m.tambour(m.voix('taikos', 'taiko', 'fond', 'marche', effectif=2, envoi=2), 'X..xX.x.X..xX.xx', 0.74, note='C4', mesures=(2, 8))
    m.tambour(m.voix('grands tambours', 'grande_peau', 'fond', 'frappe', effectif=2, envoi=3), 'X.......X.......', 0.82, mesures=(2, 9))
    m.tambour(m.voix('timbales', 'timbales', 'fond', 'frappe', envoi=2), 'X...X.xx', 0.78, note='D3', mesures=(2, 8))
    b = m.voix('cymbales', 'cymbale', 'fond', 'lueur', envoi=3)
    for k in (2, 6, 9):
        b.tient(k, 6, ['C4'], 0.88, forme=PLAT, vif=True)
    # Les cloches rendent le serment, blanc compris.
    m.voix('cloches sans tierce', 'cloche', 'fond', 'reponse', envoi=4, options={'tenue': 5.0}).chante(9, 'D4:.5 -:.5 G4:.5 E4:.5 A4:.5 C5:.5 B4:.5 D5:.5 |', 0.62, detache=3.0, phrase=0.0)
    return Signal(m, "Pour l'équipe qui finit un donjon avant tout le serveur", (), -12.0)


@_signal
def premiere_victoire_au_loin() -> Signal:
    m = _cadre('premiere_victoire_au_loin', 'On les a entendus', 75, 'Dsus2 | C:2 Dsus4:2 | D5', salle='vallee')
    m.voix('cors, au loin', 'cor', 'fond', 'chant', effectif=3, place=(-8.0, 60.0), envoi=5).chante(1, 'D4:1 -:1 G4:1> A4:1_ | C5:1.5> G4:.5_ A4:1_ D5:1_ | D5:3~ -:1 |', 0.70, phrase=0.10)
    m.voix('cloche, au loin', 'cloche', 'fond', 'reponse', place=(8.0, 50.0), envoi=5).tient(1, 5, ['D4'], 0.62).tient(3, 6, ['D4'], 0.66)
    m.voix('voix, au loin', 'grand_choeur', 'fond', 'nappe', place=(0.0, 60.0), envoi=5).accords(1, 'Dsus2:4 | C:2 Dsus4:2 | D5:3', 0.56, voix=3, centre=62, forme=MONTE)
    m.voix('tambour, au loin', 'grande_peau', 'fond', 'frappe', place=(0.0, 60.0), envoi=5).tient(1, 2, ['D2'], 0.70, forme=PLAT, vif=True).tient(3, 2, ['D2'], 0.80, forme=PLAT, vif=True)
    return Signal(m, "Tout le serveur, quand une équipe finit un donjon la première", (), -22.0)


@_signal
def defaite() -> Signal:
    m = _cadre('defaite', 'On reviendra', 60, 'Dsus2 | Am', salle='flanc')
    m.voix('coup', 'coup', 'fond', 'frappe', envoi=3).tient(1, 4, ['D2'], 0.86)
    m.voix('violoncelles', 'violoncelles', 'fond', 'chant', effectif=2, envoi=2).chante(1, 'D4:1 C4:1_ A3:2_ | E3:4_ |', 0.66, phrase=0.14)
    m.voix('contrebasses', 'contrebasses', 'fond', 'basse', envoi=1).tient(1, 4, ['D2'], 0.60).tient(2, 4, ['A1'], 0.56, forme=DESCEND)
    m.voix('voix', 'grand_choeur_ou', 'fond', 'nappe', envoi=4).tient(1.5, 6, ['E4', 'A4'], 0.46, forme=DESCEND)
    return Signal(m, "Toute l'équipe est tombée", (), -20.0)


# -- Le reste du jeu ---------------------------------------------------------------------------------

@_signal
def quete_acceptee() -> Signal:
    m = _cadre('quete_acceptee', 'Promis', 96, 'Dsus2')
    m.voix('luth', 'luth', 'fond', 'marche', envoi=1).chante(1, 'D4:.25 A4:.25 D5:.5 -:3 |', 0.62, detache=4, phrase=0.0)
    m.voix('cor', 'cor', 'fond', 'chant', envoi=2).tient(1.125, 2.6, ['D4'], 0.50, forme=DESCEND)
    m.voix('altos', 'altos', 'fond', 'nappe', envoi=1).tient(1, 3.2, ['A3', 'E4'], 0.40, forme=DESCEND)
    m.voix('peau', 'peau', 'fond', 'frappe', envoi=2).tient(1.125, 1, ['D2'], 0.56, forme=PLAT, vif=True)
    return Signal(m, 'Une quête est acceptée', (), -24.0)


@_signal
def quete_terminee() -> Signal:
    m = _cadre('quete_terminee', 'Tenu', 96, 'C:2 G/B:2 | D5')
    m.voix('cors', 'cor', 'fond', 'chant', effectif=2, envoi=2).chante(1, 'G4:1 E4:.5_ G4:.5_ B4:1> D5:1_ | D5:3~ -:1 |', 0.66, phrase=0.10)
    m.voix('harpe', 'harpe', 'fond', 'marche', envoi=2).chante(1, 'C4:.25 E4:.25 G4:.25 C5:.25 E5:1 D4:.25 G4:.25 B4:.25 D5:.25 G5:1 | D5:.5 A5:3.5 |', 0.54, detache=3, phrase=0.0)
    m.voix('altos', 'altos', 'fond', 'nappe').accords(1, 'C:2 G/B:2 | D5:3', 0.48, voix=2, centre=57)
    m.voix('contrebasses', 'contrebasses', 'fond', 'basse').tient(1, 2, ['C2'], 0.52).tient(1.5, 2, ['B1'], 0.52).tient(2, 3, ['D2'], 0.56, forme=DESCEND)
    m.voix('voix', 'grand_choeur', 'fond', 'nappe', envoi=3).tient(1.5, 2, ['D4', 'G4'], 0.46, forme=MONTE).tient(2, 3.2, ['D4', 'A4'], 0.56, forme=DESCEND)
    m.voix('tambour', 'grande_peau', 'fond', 'frappe', envoi=2).tient(2, 2, ['D2'], 0.62, forme=PLAT, vif=True)
    return Signal(m, 'Une quête est rendue', (), -21.0)


@_signal
def niveau_gagne() -> Signal:
    m = _cadre('niveau_gagne', 'Plus grand', 100, 'Am7:2 C:2 | D5 | D5')
    m.voix('trompettes', 'trompette', 'fond', 'chant', effectif=2, envoi=2).chante(1, 'E4:.5! A4:.5! C5:1> D5:.5! E5:.5! G5:1> | A5:4_ |', 0.74, phrase=0.0)
    m.voix('cors', 'cor', 'fond', 'reponse', effectif=2, envoi=2).chante(1, 'A3:1> E4:1_ G4:1> C5:1_ | D5:4_ |', 0.74, phrase=0.0)
    m.voix('voix', 'grand_choeur', 'fond', 'nappe', envoi=3).tient(1, 4, ['E4', 'A4'], 0.60, forme=MONTE).tient(2, 5, ['D4', 'A4', 'D5'], 0.72, forme=DESCEND)
    m.voix('contrebasses', 'contrebasses', 'fond', 'basse').tient(1, 2, ['A1'], 0.62).tient(1.5, 2, ['C2'], 0.62).tient(2, 5, ['D2'], 0.68, forme=DESCEND)
    m.voix('timbales', 'timbales', 'fond', 'frappe', envoi=2).chante(1, 'A2:1! -:1 A2:.5! A2:.5! D3:.5! D3:.5! | D3:3! -:1 |', 0.74, phrase=0.0)
    m.voix('grand tambour', 'grande_peau', 'fond', 'frappe', effectif=2, envoi=3).tient(2, 2, ['D2'], 0.92, forme=PLAT, vif=True)
    m.voix('cymbale', 'cymbale', 'fond', 'lueur', envoi=3).tient(2, 5, ['C4'], 0.72, forme=PLAT, vif=True)
    return Signal(m, 'Un niveau est gagné', (), -17.0)


@_signal
def zone_decouverte() -> Signal:
    m = _cadre('zone_decouverte', 'On ne connaissait pas', 72, 'Cmaj7 | Dsus2', salle='vallee')
    m.voix('flûte', 'flute', 'fond', 'chant', envoi=3).chante(1, '-:1 E5:1 G5:1_ B5:1_ | A5:3_ -:1 |', 0.54, phrase=0.14)
    m.voix('altos', 'altos', 'fond', 'nappe', envoi=1).accords(1, 'C:4 | Dsus2:4', 0.44, voix=2, centre=57)
    m.voix('voix', 'grand_choeur_ou', 'fond', 'nappe', envoi=4).accords(1, 'C:4 | Dsus2:4', 0.48, voix=3, centre=64, forme=MONTE)
    m.voix('contrebasses', 'contrebasses', 'fond', 'basse').tient(1, 4, ['C2'], 0.46).tient(2, 4, ['D2'], 0.50, forme=DESCEND)
    m.voix('harpe', 'harpe', 'fond', 'marche', envoi=3).chante(1, 'C3:.5 G3:.5 E4:.5 G4:.5 C5:2 | D3:.5 A3:.5 E4:.5 A4:.5 D5:2 |', 0.50, detache=3, phrase=0.0)
    return Signal(m, 'Un lieu apparaît pour la première fois', (), -22.0)


@_signal
def butin_rare() -> Signal:
    m = _cadre('butin_rare', 'Tiens donc', 90, 'Dsus2 | D5')
    m.voix('filament', 'filament', 'fond', 'chant', envoi=3).chante(1, 'D4:.25 E4:.25 A4:.5 D5:3 |', 0.66, detache=3, phrase=0.0)
    m.voix('voix', 'grand_choeur', 'fond', 'nappe', envoi=3, options={'effectif': 8}).tient(1, 4, ['D4', 'A4'], 0.56, forme=MONTE)
    m.voix('violoncelles', 'violoncelles', 'fond', 'basse').tient(1, 4, ['D3', 'A3'], 0.48, forme=MONTE)
    m.voix('peau', 'grande_peau', 'fond', 'frappe', envoi=3).tient(1.25, 2, ['D2'], 0.66, forme=PLAT, vif=True)
    return Signal(m, 'Un objet rare', (), -21.0)


@_signal
def butin_tres_rare() -> Signal:
    """Un objet qu'on n'espérait plus : la salle se tait, puis s'ouvre."""
    m = _cadre('butin_tres_rare', "Il n'y en a qu'un", 72, 'C | Dsus2 | D5')
    m.voix('aspiration', 'cymbale_montee', 'fond', 'lueur', envoi=2).tient(1, 3.6, ['C4'], 0.62, forme=MONTE)
    m.voix('voix', 'grand_choeur', 'fond', 'nappe', envoi=3).tient(1, 4, ['G3', 'C4', 'E4', 'G4'], 0.66, forme=MONTE).tient(2, 6, ['A3', 'D4', 'E4', 'A4'], 0.86, forme=DESCEND)
    m.voix('voix hautes', 'grand_choeur_a', 'fond', 'chant', envoi=3, options={'effectif': 12}).chante(1, '-:2 E5:1 G5:1_ | A5:5_', 0.70, phrase=0.0)
    m.voix('cors', 'cor', 'fond', 'reponse', effectif=3, envoi=2).chante(1, 'G3:2 C4:1_ G4:1_ | D4:1> -:1 A4:3>', 0.78, phrase=0.0)
    m.voix('trombones', 'trombone', 'fond', 'nappe', effectif=2, envoi=2).tient(2, 5, ['D3', 'A3'], 0.78, forme=DESCEND, vif=True)
    m.voix('contrebasses', 'contrebasses_trem', 'fond', 'basse').tient(1, 4, ['C2'], 0.66, forme=MONTE).tient(2, 6, ['D2'], 0.70, forme=DESCEND, vif=True)
    m.voix('grand tambour', 'grande_peau', 'fond', 'coup', effectif=2, envoi=3).tient(2, 3, ['D2'], 0.98, forme=PLAT, vif=True)
    m.voix('filament', 'filament', 'fond', 'reponse', envoi=3).chante(2, '-:1 D4:.33 A4:.33 D5:.34 E5:2 |', 0.70, detache=3, phrase=0.0)
    return Signal(m, 'Un objet très rare, celui des premiers vainqueurs compris', (), -15.0)


@_signal
def mort() -> Signal:
    m = _cadre('mort', 'La lampe baisse', 60, 'Dsus2 | Am', salle='galerie')
    m.voix('filament', 'filament', 'fond', 'chant', envoi=4).chante(1, 'D4:1 -:1 A3:2 |', 0.60, detache=2, phrase=0.0)
    m.voix('contrebasses', 'contrebasses', 'fond', 'basse', envoi=1).tient(1, 5, ['D2'], 0.56, forme=DESCEND)
    m.voix('voix', 'grand_choeur_ou', 'fond', 'nappe', envoi=5, options={'effectif': 6}).tient(1.25, 5, ['A3', 'E4'], 0.44, forme=DESCEND)
    m.voix('coup', 'coup', 'fond', 'frappe', envoi=3).tient(1, 3, ['D2'], 0.62)
    return Signal(m, 'Le joueur tombe', (), -22.0)


@_signal
def releve() -> Signal:
    m = _cadre('releve', "Quelqu'un te relève", 72, 'Am7 | Dsus2')
    m.voix('voix', 'grand_choeur', 'fond', 'nappe', envoi=3, options={'effectif': 8}).tient(1, 4, ['A3', 'E4', 'G4'], 0.54, forme=MONTE).tient(2, 3, ['A3', 'D4', 'A4'], 0.60, forme=DESCEND)
    m.voix('violon', 'violon_seul', 'fond', 'chant', envoi=2).chante(1, 'A3:1 C4:1_ E4:1_ G4:1_ | A4:3_ -:1 |', 0.60, phrase=0.14)
    m.voix('violoncelles', 'violoncelles', 'fond', 'basse').tient(1, 4, ['A2'], 0.52, forme=MONTE).tient(2, 3, ['D3'], 0.54, forme=DESCEND)
    m.voix('cœur', 'grande_peau', 'fond', 'frappe', envoi=3).tient(1.5, 1, ['D2'], 0.56, forme=PLAT, vif=True).tient(1.59, 1, ['D2'], 0.44, forme=PLAT, vif=True).tient(2, 1, ['D2'], 0.70, forme=PLAT, vif=True)
    return Signal(m, 'Le joueur est relevé', (), -21.0)


@_signal
def vote_ouvert() -> Signal:
    m = _cadre('vote_ouvert', 'La ville demande', 72, 'Dsus4 | Dsus2')
    b = m.voix('cloche sans tierce', 'cloche', 'fond', 'chant', envoi=4)
    b.tient(1, 4, ['D4'], 0.66).tient(1.5, 4, ['G4'], 0.60).tient(2, 5, ['A4'], 0.62)
    m.voix('murmure', 'grand_choeur_ou', 'fond', 'nappe', envoi=4).tient(1, 7, ['D4', 'A4'], 0.46)
    m.voix('altos', 'altos_trem', 'fond', 'nappe').tient(1, 7, ['A3', 'E4'], 0.40, forme=MONTE)
    return Signal(m, 'Un vote de ville commence', (), -22.0)


@_signal
def vote_clos() -> Signal:
    m = _cadre('vote_clos', 'La ville a répondu', 72, 'C:2 G/B:2 | D5 | D5')
    m.voix('voix', 'grand_choeur', 'fond', 'chant', envoi=3).accords(1, 'C:2 G/B:2 | D5:5', 0.66, voix=4, centre=64)
    b = m.voix('cloche sans tierce', 'cloche', 'fond', 'reponse', envoi=4)
    b.tient(1, 4, ['G4'], 0.60).tient(1.5, 4, ['B4'], 0.56).tient(2, 6, ['D4'], 0.70)
    m.voix('orgue', 'orgue', 'fond', 'nappe', envoi=2).accords(1, 'C:2 G/B:2 | D5:5', 0.56, voix=3, centre=55)
    m.voix('tambour', 'grande_peau', 'fond', 'frappe', effectif=2, envoi=3).tient(2, 2, ['D2'], 0.80, forme=PLAT, vif=True)
    return Signal(m, 'Le résultat du vote', (), -19.0)


@_signal
def monture_obtenue() -> Signal:
    m = _cadre('monture_obtenue', 'Elle a choisi', 180, 'Dsus2 | C | G/B | D5 | D5', mesure=6)
    m.voix('cor', 'cor', 'fond', 'chant', effectif=2, envoi=2).chante(1, 'D4:2> A4:1_ D5:3_ | E5:2 C5:1_ G4:3_ | B4:2 D5:1_ G4:3_ | A4:6_ | A4:5~ -:1 |', 0.70, phrase=0.12)
    m.ostinato(m.voix('violoncelles, galop', 'violoncelles_spic', 'fond', 'marche', effectif=2), 'X.xx.x', '0 2 1 3', 0.56, centre=50, mesures=(1, 4))
    m.tambour(m.voix('sabots', 'petite_peau', 'fond', 'frappe', envoi=1), 'X.xx.x', 0.56, note='A3', duree=0.4, mesures=(1, 4))
    m.voix('altos', 'altos', 'fond', 'nappe').accords(1, 'Dsus2:6 | C:6 | G/B:6 | D5:6 | D5:5', 0.48, voix=2, centre=58)
    m.voix('tambour', 'grande_peau', 'fond', 'frappe', envoi=3).tient(4, 3, ['D2'], 0.80, forme=PLAT, vif=True)
    return Signal(m, 'Une monture rejoint le joueur', (), -20.0)


@_signal
def groupe_forme() -> Signal:
    m = _cadre('groupe_forme', 'Ensemble', 96, 'Dsus2 | D5')
    for i, (instr, h) in enumerate((('luth', 'D4'), ('violon_seul', 'A4'), ('clarinette', 'E4'), ('cor', 'D4'))):
        m.voix(instr, instr, 'fond', 'chant', place=((-4, -1.5, 1.5, 4)[i], 6.0), envoi=2).tient(1 + i * 0.125, 4 - i * 0.5, [h], 0.58, forme=DESCEND, vif=True)
    m.voix('altos', 'altos', 'fond', 'nappe').tient(1.5, 3.5, ['A3', 'D4'], 0.42, forme=DESCEND)
    return Signal(m, 'Un groupe se forme', (), -23.0)


@_signal
def duel_annonce() -> Signal:
    m = _cadre('duel_annonce', 'Saluez', 96, 'Dsus2 | D5')
    for nom, x, t in (('taiko de gauche', -6.0, 1.0), ('taiko de droite', 6.0, 1.25)):
        m.voix(nom, 'taiko', 'fond', 'frappe', effectif=2, place=(x, 8.0), envoi=2).tient(t, 1, ['C4'], 0.86, forme=PLAT, vif=True).tient(2, 1, ['C4'], 0.92, forme=PLAT, vif=True)
    m.voix('os', 'bois', 'fond', 'marche', envoi=2).chante(1, '-:2 C4:.5! C4:.5! C4:.5! C4:.5! |', 0.70, phrase=0.0)
    m.voix('cors', 'cor', 'fond', 'chant', effectif=2, envoi=2).tient(2, 3, ['D3', 'A3', 'D4'], 0.80, forme=DESCEND, vif=True)
    m.voix('métal', 'metal', 'fond', 'lueur', envoi=1).tient(1, 4, ['D4'], 0.56, forme=MONTE)
    return Signal(m, 'Un duel est accepté', (), -17.0)


@_signal
def evenement_du_monde() -> Signal:
    m = _cadre('evenement_du_monde', 'Quelque chose arrive', 60, 'Dsus2 | C | D5', salle='vallee')
    m.voix('cors, partout', 'cor', 'fond', 'chant', effectif=3, justesse=7, place=(-6.0, 30.0), envoi=5).chante(1, 'D3:2> A3:2_ | G3:2> C4:2_ | D4:3_ -:1 |', 0.82, phrase=0.0)
    m.voix('trombones, la réponse', 'trombone', 'fond', 'reponse', effectif=2, place=(9.0, 40.0), envoi=6).chante(1, '-:4 | E3:2> G3:2_ | A3:3_ -:1 |', 0.80, phrase=0.0)
    m.voix('terre', 'timbales_roulement', 'fond', 'frappe', envoi=3).tient(1, 8, ['D3'], 0.66, forme=MONTE)
    m.voix('contrebasses', 'contrebasses_trem', 'fond', 'basse', envoi=1).tient(1, 4, ['D2'], 0.62).tient(2, 4, ['C2'], 0.66).tient(3, 4, ['D2'], 0.70, forme=DESCEND)
    m.voix('tambours', 'grande_peau', 'fond', 'frappe', effectif=2, envoi=4).tient(1, 2, ['D2'], 0.80, forme=PLAT, vif=True).tient(3, 3, ['D2'], 0.96, forme=PLAT, vif=True)
    return Signal(m, 'Un événement mondial commence', (), -16.0)
