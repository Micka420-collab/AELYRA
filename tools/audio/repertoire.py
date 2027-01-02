"""Le répertoire : chaque musique d'AELYRA, à quoi elle sert, et où elle en est. La seule liste que lisent l'outil et les essais.

`etat` dit la vérité sur chaque pièce :
  validee    Micka l'a écoutée et choisie ;
  a_ecouter  écrite, mesurée, comparée, pas encore écoutée par quelqu'un ;
  a_refaire  première manière, gardée pour ses notes : ne pas la mettre dans le jeu.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache, partial
from typing import Callable

from .oeuvres import arrivee, boss, choix, combats, donjons, haltes, regions, serment, signaux, villes, zones
from .oeuvres.zones import _dessous_orea

ETATS = ('validee', 'a_ecouter', 'a_refaire')
# Gardées par Micka sur la table d'écoute, le 2 janvier 2027. Qui change l'une d'elles à l'oreille la retire d'ici : elle est à réécouter.
# Le soin de justesse.py a aussi touché quelques notes de orea_quai_calme, arrivee_fete, arrivee_scene et choix_necromancer_depart, à plus de 12 dB sous la musique.
GARDEES = {
    'sentiers_ambre_calme', 'orea_quai_calme', 'orea_quai_passage', 'dessous_orea_calme', 'arrivee_fete', 'arrivee_scene', 'haltes_entree',
    *(quoi for h in choix.HEROS for quoi in (f'choix_{h}_salut', f'choix_{h}_depart', f'halte_{h}')),
    'maillons_entree', 'maillons_leve', 'maillons_mue', 'maillons_fin', 'victoire_boss', 'premiere_victoire',
}
# Gardées ce jour-là, changées depuis : la note qui gênait au choix du héros, les instruments du combat en forêt et du Casque rouge.
CHANGEES = {'choix_du_heros', 'combat_terre', 'heaume_rouge'}
GENRES = ('theme', 'exploration', 'ville', 'combat', 'boss', 'fete', 'choix', 'passage', 'signal', 'scene', 'ambiance')


@dataclass(frozen=True)
class Piece:
    id: str
    titre: str
    genre: str
    usage: str
    ecrire: Callable            # rend la partition ; pour un passage ou une scène, rend la mise en scène (elle a besoin des enregistrements)
    etat: str = 'a_ecouter'
    partitions: tuple[Callable, ...] = ()   # les partitions d'une scène, pour les relire sans rien rendre

    def relire(self) -> list:
        """Les partitions de la pièce, sans ouvrir un seul enregistrement."""
        if self.genre == 'signal':
            return [self.ecrire().morceau]
        if self.genre == 'ambiance':      # de vrais sons mis en place, sans une note écrite
            return []
        return [f() for f in self.partitions] if self.partitions else [self.ecrire()]


def _boucle(f: Callable, genre: str, usage: str, etat: str = 'a_ecouter') -> Piece:
    m = f()
    return Piece(m.nom, m.titre, genre, usage, f, etat)


@lru_cache(maxsize=1)
def pieces() -> dict[str, Piece]:
    liste = [Piece('le_serment', 'Le Serment', 'theme', 'Écran titre, et toute la musique du jeu en descend.', serment.serment, 'validee')]
    for z in zones.toutes().values():
        liste.append(Piece(z.calme().nom, z.titre, 'exploration', f'En boucle, par moments, dans {", ".join(z.zones)}.', z.calme))
        liste.append(Piece(f'{z.nom}_passage', z.titre, 'passage', f'Le grand moment : {z.moment}.', z.passage, 'validee' if z.nom == 'sentiers_ambre' else 'a_ecouter', z.partitions))
    liste.append(_boucle(_dessous_orea.calme, 'exploration', "Sous le port, avant d'entrer dans le premier donjon."))
    liste.append(_boucle(arrivee.fete, 'fete', "Le quai d'Oréa, la première fois qu'on y met le pied."))
    liste.append(Piece('arrivee_scene', 'La voile, les douze coups, et le treizième', 'scene', "La première arrivée à Oréa, sur la mise en scène.", arrivee.scene, 'a_ecouter', (arrivee.la_voile, arrivee.la_flute_seule, arrivee.le_titre)))
    liste.append(_boucle(choix.ecoles, 'choix', 'La sélection du personnage : la couche du héros regardé s\'ouvre sur le fond.'))
    liste.append(Piece('haltes_entree', 'Deux jours de marche', 'scene', 'L\'écran des héros s\'ouvre : quelqu\'un siffle en marchant, puis l\'orchestre entre.', haltes.l_entree, 'a_ecouter', (haltes.le_sifflet,)))
    for h, nom in choix.NOMS.items():
        liste.append(Piece(f'choix_{h}_salut', nom, 'scene', 'Le joueur s\'arrête sur ce héros.', partial(choix.salut, h), 'a_ecouter', (partial(choix._geste, h),)))
        halte = haltes.HALTES[h]
        liste.append(Piece(f'halte_{h}', halte.titre, 'ambiance', f'Autour du {nom}, sur la route : au pas d\'Oréa, {halte.repond}.', partial(haltes.halte, h)))
        liste.append(Piece(f'choix_{h}_depart', nom, 'scene', 'Le joueur choisit ce héros et part pour Oréa.', partial(choix.depart, h), 'a_ecouter', (partial(choix._depart, h),)))
    for d in donjons.tous().values():
        for nom, f, parts, quoi in d.scenes():
            liste.append(Piece(nom, d.titre, 'scene', quoi, f, 'a_ecouter', parts))
        for g in d.gardiens:
            liste.append(_boucle(g.boucle, 'boss', f'{g.titre}, {d.titre}.'))
    liste += [_boucle(f, 'combat', 'Combat.', 'a_ecouter' if f is combats.combat_terre else 'a_refaire') for f in combats.COMBATS]
    liste += [_boucle(f, 'boss', 'Gardien de donjon.', 'a_refaire') for f in boss.BOSS]
    liste += [_boucle(f, 'ville', 'Ville-Titan.', 'a_refaire') for f in villes.VILLES]
    liste += [_boucle(f, 'exploration', 'Zone.', 'a_refaire') for f in regions.REGIONS if f is not regions.sentiers_ambre]
    for nom, f in signaux.SIGNAUX.items():
        s = f()
        liste.append(Piece(nom, s.morceau.titre, 'signal', s.usage, f, 'a_refaire' if nom.startswith('annonce_') else 'a_ecouter'))
    doubles = {p.id for p in liste if sum(q.id == p.id for q in liste) > 1}
    if doubles:
        raise ValueError(f'deux pièces du même nom : {sorted(doubles)}')
    inconnues = GARDEES - {p.id for p in liste}
    if inconnues:
        raise ValueError(f'gardées, mais introuvables : {sorted(inconnues)}')
    return {p.id: replace(p, etat='validee') if p.id in GARDEES else p for p in liste}
