"""La livraison au jeu : des WAV 16 bits à 48 kHz qui partent tous de l'instant zéro, leurs repères, une notice et les crédits.

Les pistes d'une scène s'additionnent sans rien régler. Une piste s'arrête après son dernier son audible : ce qui suit est du silence.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import soundfile as sf

from . import droits
from .moteur.base import SR, db, fondu
from .moteur.mesure import crete_vraie, raccord, sonie, sonie_courte
from .partition import Morceau
from .produire import CRETE, FORT, MAITRE, Boucle, boucler, decouper, gain_au_plus_fort
from .rendu import SEC, additionner, ecrire, melanger, pistes
from .scene import Scene

AU_METRE = -20.0    # sonie des cinq musiciens ensemble, à un mètre : le jeu l'affaiblit ensuite avec la distance


def rogner(x: np.ndarray, seuil: float = -84.0) -> np.ndarray:
    """Coupe après le dernier son qu'un fichier de 16 bits peut porter."""
    fort = np.flatnonzero(np.abs(x).max(1) > float(db(seuil)))
    fin = min(len(x), (int(fort[-1]) if len(fort) else 0) + SR // 4)
    y = np.array(x[:fin])
    n = min(SR // 10, len(y))
    y[len(y) - n:] *= fondu(n)[::-1][:, None]
    return y


def musiciens(m: Morceau, b: Boucle, couches: tuple[str, ...], cible: float = AU_METRE, processus: int = 4) -> dict[str, np.ndarray]:
    """Chaque musicien seul, en mono et sans salle, pour qu'on tourne autour de lui. Leurs forces gardent l'équilibre de la boucle."""
    choisis = {p.nom for p in m.pupitres if p.couche in couches}
    for p in m.pupitres:
        if p.nom in choisis:
            p.salle = SEC
    nus = additionner(m, pistes(m, processus, choisis), b.gains)
    seuls = {k: nus[k].mean(1)[:, None] * float(db(b.mesures['couches_lufs'][k] - sonie(nus[k].mean(1)[:, None]))) for k in couches}
    g = float(db(cible - sonie(melanger(seuls))))
    return {k: v * g for k, v in seuls.items()}


def _fiche_musicien(x: np.ndarray) -> dict:
    r = raccord(x)
    return {'sonie_lufs': round(sonie(x), 1), 'crete_dbtp': round(crete_vraie(x), 1), 'raccord_saut': round(r['saut'], 2)}


def credits(dossier: Path) -> str:
    """La notice des crédits d'un dossier livré, tirée de ses fiches : elle ne peut pas oublier un son."""
    lignes = {c['titre'] + c.get('page', ''): c for f in sorted(dossier.glob('fiche_*.json')) for c in json.loads(f.read_text(encoding='utf-8')).get('credits', ())}
    return '# Crédits\n\n' + droits.texte(sorted(lignes.values(), key=lambda c: (not c['obligatoire'], c['auteur'], c['titre']))) + '\n\nMusique et mise en son : AELYRA, tous droits réservés.\n'


def choix(dossier: Path, processus: int = 4) -> dict:
    """Le choix du héros : une couche par héros, un salut, et un départ en deux temps pour que le jeu réponde tout de suite au joueur."""
    from .oeuvres import choix as c
    b = boucler(c.ecoles(), 'choix', processus)
    for k, v in b.couches.items():
        ecrire(dossier / 'boucle' / f'choix_du_heros_{k}.wav', v, 16)
    ecrire(dossier / 'ecoute' / 'choix_du_heros.flac', b.tout(), 24)
    fiches = {'boucle': {**b.mesures, 'credits': b.credits}, 'saluts': {}, 'departs': {}}
    for h in c.HEROS:
        s = c.salut(h, processus)
        x = s.finir(MAITRE['salut'], CRETE, naissance=0.004, extinction=1.6, force=0.30)
        x = x * gain_au_plus_fort(x, FORT['salut'])
        ecrire(dossier / 'saluts' / f'choix_{h}_salut.wav', rogner(x), 16)
        fiches['saluts'][h] = _fiche_geste(x, s)
        s = c.depart(h, processus)
        deux = s.couches(c.DEUX_TEMPS, -16.0, CRETE, naissance=0.004, extinction=1.6, force=0.30)
        x = melanger(deux)
        g = gain_au_plus_fort(x, FORT['depart'])
        pied = int(c.PIED * SR)
        ecrire(dossier / 'departs' / f'choix_{h}_depart_appel.wav', rogner(deux['appel'] * g), 16)
        ecrire(dossier / 'departs' / f'choix_{h}_depart_suite.wav', rogner(deux['suite'][pied:] * g), 16)
        ecrire(dossier / 'ecoute' / f'choix_{h}_depart.flac', x * g, 24)
        fiches['departs'][h] = _fiche_geste(x * g, s) | {'avant_le_pied': round(float(np.abs(deux['suite'][:pied]).max() * g), 6)}
    credits_ = {c['titre'] + c.get('page', ''): c for f in (*fiches['saluts'].values(), *fiches['departs'].values()) for c in f.pop('credits')}
    fiches['gestes'] = {'saluts': fiches.pop('saluts'), 'departs': fiches.pop('departs'), 'credits': list(credits_.values())}
    _notices(dossier, fiches, c.reperes())
    return fiches


def haltes(dossier: Path, processus: int = 4, heros: tuple[str, ...] = (), musique: Path | None = None) -> dict:
    """Les cinq lieux du choix : un fond et ce qui répond au pas, sur la même horloge que la musique. `musique` : le dossier des couches, pour l'écoute."""
    from .oeuvres import haltes as h
    fiches = {}
    for hero in heros or tuple(h.HALTES):
        s = h.halte(hero)
        pistes_ = {'fond': s.somme('fond', 'rare', 'rire'), 'pas_reponse': s.somme('pas', 'reponse')}
        for k, v in pistes_.items():
            ecrire(dossier / f'halte_{hero}_{k}.wav', v, 16)
        seules = []
        for k in range(1, 5):
            u = h.une_reponse(hero, k)
            ecrire(dossier / 'reponses' / f'halte_{hero}_reponse_{k:02d}.wav', rogner(u.bus['reponse']), 16)
            seules += u.credits()
        x = melanger(pistes_)
        if musique and (musique / f'choix_du_heros_{hero}.wav').exists():
            x = x + sum(sf.read(musique / f'choix_du_heros_{k}.wav')[0] for k in ('fond', hero))
        ecrire(dossier / 'ecoute' / f'halte_{hero}.flac', x, 24)
        fiches[hero] = {'duree_s': len(pistes_['fond']) / SR, 'pistes_lufs': {k: round(sonie(v), 1) for k, v in pistes_.items()}, 'raccord_saut': round(max(raccord(v)['saut'] for v in pistes_.values()), 2),
                        'crete_dbtp': round(crete_vraie(melanger(pistes_)), 1), 'credits': list({c['titre'] + c.get('page', ''): c for c in (*s.credits(), *seules)}.values())}
    if not heros:
        s = h.l_entree(processus)
        for k, v in {'siffle': s.somme('musique.siffle', 'musique.tierce'), 'orchestre': s.somme('musique.orchestre'), 'marche': s.somme('marche', 'pas')}.items():
            ecrire(dossier / f'entree_{k}.wav', rogner(v), 16)
        ecrire(dossier / 'ecoute' / 'entree.flac', s.somme(*s.bus), 24)
        fiches['entree'] = _fiche_geste(s.somme(*s.bus), s)
    _notices(dossier, fiches, h.reperes())
    return fiches


def _fiche_geste(x: np.ndarray, s: Scene) -> dict:
    c = sonie_courte(x, SR, 0.4, 0.05)
    return {'duree_s': round(len(x) / SR, 3), 'fort_lufs': round(float(c.max()), 1), 'crete_dbtp': round(crete_vraie(x), 1), 'credits': s.credits()}


def _notices(dossier: Path, fiches: dict, reperes: dict) -> None:
    """Les fiches, les crédits qui en sortent, et les repères que le jeu lit."""
    for k, f in fiches.items():
        (dossier / f'fiche_{k}.json').write_text(json.dumps(f, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    (dossier / 'CREDITS.md').write_text(credits(dossier), encoding='utf-8')
    (dossier / 'reperes.json').write_text(json.dumps(reperes, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


def arrivee(dossier: Path, processus: int = 4, *, quoi: str = 'tout') -> dict:
    """La voile, les douze coups, le treizième, et la fête d'avant. `quoi` : scene, fete ou tout."""
    from .oeuvres import arrivee as a
    from .oeuvres.matiere import le_pas_dorea
    fiches = {}
    if quoi in ('scene', 'tout'):
        s = a.scene(processus)
        groupes = s.couches(a.PISTES, -22.5, -1.0, naissance=0.01, extinction=1.5, force=0.25)
        x = melanger(groupes)
        for k, v in groupes.items():
            ecrire(dossier / 'scene' / f'arrivee_scene_{k}.wav', rogner(v), 16)
        ecrire(dossier / 'ecoute' / 'arrivee_scene.flac', x, 24)
        c = sonie_courte(x, SR, 0.4, 0.1)
        fiches['scene'] = {'duree_s': round(len(x) / SR, 3), 'sonie_lufs': round(sonie(x), 2), 'crete_dbtp': round(crete_vraie(x), 2), 'fort_lufs': round(float(c.max()), 1), 'plus_fort_a_s': round(float(np.argmax(c)) * 0.1 + 0.2, 1),
                           'pistes_lufs': {k: round(sonie(v), 1) for k, v in groupes.items()}, 'credits': s.credits()}
        pas = Scene('arrivee_pas', "Le pied d'Oréa", 4.0, traine=1.5)
        for k in range(4):
            pas.bus.clear()
            pas.poser('pas', le_pas_dorea(np.random.default_rng(700 + k)), 0.0, -26.0, place=(-7.0, 12.0), envoi=2, fondus=(0.002, 0.6))
            ecrire(dossier / 'pas' / f'arrivee_pas_dorea_{k + 1:02d}.wav', rogner(pas.bus['pas']), 16)
        fiches['pas'] = {'sonie_400ms_lufs': -26.0, 'credits': pas.credits()}
    if quoi in ('fete', 'tout'):
        m = a.fete()
        b = boucler(m, 'fete', processus)
        for k, v in b.couches.items():
            ecrire(dossier / 'fete' / f'arrivee_fete_{k}.wav', v, 16)
        ecrire(dossier / 'ecoute' / 'arrivee_fete.flac', b.tout(), 24)
        seuls = musiciens(m, b, ('flute', 'violon', 'luth', 'cadre', 'caisse'), processus=processus)
        for k, v in seuls.items():
            ecrire(dossier / 'musiciens' / f'arrivee_musicien_{k}.wav', v, 16)
        fiches['fete'] = {**b.mesures, 'credits': b.credits}
        fiches['musiciens'] = {k: _fiche_musicien(v) for k, v in seuls.items()}
    _notices(dossier, fiches, a.reperes())
    return fiches


__all__ = ['arrivee', 'choix', 'haltes', 'musiciens', 'rogner', 'decouper', 'droits']
