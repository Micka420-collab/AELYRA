"""Ce que le chef d'orchestre du jeu doit savoir de chaque musique : sa durée, ses barres de mesure, ses couches, l'instant qui compte.

Tout sort des partitions, rien n'est recopié à la main : `aelyra_son.py tables` réécrit design/audio/musiques.json, et un essai
refuse un fichier qui ne leur ressemble plus. Une pièce à refaire n'y est pas : le jeu ne peut donc pas la jouer par erreur. Les
règles, elles, sont écrites à la main dans design/audio/chef.json.
"""
from __future__ import annotations

import json
from pathlib import Path

from .moteur.base import SR
from .oeuvres import arrivee, choix, donjons, haltes, zones
from .produire import A_PART, ORDRE
from .repertoire import Piece, pieces

FICHIER = Path(__file__).resolve().parents[2] / 'design/audio/musiques.json'
EN_BOUCLE = ('exploration', 'ville', 'combat', 'boss', 'fete', 'choix')
MARGE = 4096            # ce que chaque fichier du jeu porte en plus avant et après le son ; voir ranger.py


def _ligne(p: Piece, duree: float, couches: dict[str, str], **plus) -> dict:
    return {'id': p.id, 'genre': p.genre, 'duree_s': round(duree, 4), **plus, 'couches': couches}


def _boucle(p: Piece) -> dict:
    m = p.ecrire()
    temps = 60 / m.tempo[0][1]
    # La durée exacte du fichier : un tour mal compté d'un échantillon s'entendrait au bout d'une heure.
    return _ligne(p, m.duree, {c: f'{m.nom}_{c}' for c in sorted(m.couches(), key=(ORDRE[p.genre] + A_PART).index)}, echantillons=round(m.duree * SR), temps=m.mesures * m.mesure, temps_par_mesure=m.mesure)


def _scenes() -> dict[str, tuple[float, float]]:
    """Pour chaque scène de donjon : sa durée écrite, et l'instant que le jeu attend."""
    r = {}
    for d in donjons.tous().values():
        e = d.partitions[0]()
        r[e.nom] = (e.duree, d.coup)
        for g in d.gardiens:
            leve, mue, fin = (f() for f in g.partitions)
            r[leve.nom] = (leve.duree, leve.duree)      # la boucle entre à la dernière seconde écrite
            r[mue.nom] = (mue.duree, g.elan)
            r[fin.nom] = (fin.duree, 0.0)
    return r


def table() -> dict:
    lieux = {f'{z.nom}_passage': z for z in zones.toutes().values()}
    scenes = _scenes()
    lignes = []
    for p in pieces().values():
        if p.etat == 'a_refaire':
            continue
        if p.genre in EN_BOUCLE:
            lignes.append(_boucle(p))
        elif p.id in lieux:
            z = lieux[p.id]
            lignes.append(_ligne(p, z.partitions[0]().duree, {c: f'{p.id}_{c}' for c in z.couches}, coup_s=round(z.pied(), 4)))
        elif p.id in scenes:
            duree, coup = scenes[p.id]
            lignes.append(_ligne(p, duree, {'tout': p.id}, coup_s=round(coup, 4)))
        elif p.id == 'haltes_entree':
            lignes.append(_ligne(p, p.partitions[0]().duree, {c: f'entree_{c}' for c in ('siffle', 'orchestre', 'marche')}, coup_s=haltes.ENTREE))
        elif p.genre == 'ambiance':
            lignes.append(_ligne(p, haltes.DUREE, {c: f'{p.id}_{c}' for c in ('fond', 'pas_reponse')}, echantillons=int(haltes.DUREE * SR), temps=int(haltes.DUREE), temps_par_mesure=int(haltes.PAS)))
        elif p.id == 'arrivee_scene':
            lignes.append(_ligne(p, arrivee.DUREE, {c: f'{p.id}_{c}' for c in arrivee.PISTES}, coup_s=arrivee.TREIZIEME))
        elif p.id.endswith('_depart'):
            lignes.append(_ligne(p, p.partitions[0]().duree, {c: f'{p.id}_{c}' for c in choix.DEUX_TEMPS}, coup_s=0.0))
        else:                                           # un salut, un signal, le thème : un seul fichier, tout de suite
            m = p.relire()[0]
            lignes.append(_ligne(p, m.duree, {'tout': p.id}, coup_s=0.0))
    return {'schema_version': 1, 'note': 'Écrit par « python tools/audio/aelyra_son.py tables » d’après les partitions. Ne rien y changer à la main.',
            'echantillons_par_seconde': SR, 'marge': MARGE, 'pieces': lignes}


def texte() -> str:
    """Une pièce par ligne : une différence se lit."""
    t = table()
    lignes = ',\n'.join('  ' + json.dumps(x, ensure_ascii=False) for x in t.pop('pieces'))
    tete = ',\n'.join(f' {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}' for k, v in t.items())
    return f'{{\n{tete},\n "pieces": [\n{lignes}\n ]\n}}\n'
