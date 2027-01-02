"""Prépare les notes tenues des lignes : découpe les vrais enregistrements, mesure leur hauteur, adoucit leur grain.

Les enregistrements ne sont pas dans le dépôt. Ce module écrit, pour chaque famille, `<banques>/<famille>/` : un WAV mono
par note et `tenues.json`, que lit `moteur/ligne.py`. Relancé, il refait exactement les mêmes fichiers.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re

import numpy as np
from scipy.ndimage import map_coordinates, spline_filter1d

from .moteur.base import SR, filtre, filtrer, fondu, reechantillonner
from .moteur.instruments import _note_de_nom, banques, mesurer_hauteur
from .moteur.ligne import _periodes


def dossier_sons() -> Path:
    """Dossier partagé des vrais enregistrements (variable AELYRA_SONS)."""
    return Path(os.environ.get('AELYRA_SONS', Path.home() / '.cache' / 'aelyra' / 'sons'))


def moyenner(x: np.ndarray, hauteur: float, voisines: int = 2) -> np.ndarray:
    """Chaque période devient la moyenne d'elle-même et de ses voisines : la note reste, le grattement s'efface."""
    marques, periodes = _periodes(x, 440 * 2 ** ((hauteur - 69) / 12))
    poids = np.array([voisines + 1 - abs(k) for k in range(-voisines, voisines + 1)], float)
    poids /= poids.sum()
    c, y = spline_filter1d(x, 3), np.zeros(len(x))
    for i in range(voisines, len(marques) - voisines):
        T = periodes[i]
        n = np.arange(max(0, int(np.ceil(marques[i] - T))), min(len(x) - 1, int(marques[i] + T)) + 1)
        d = n - marques[i]
        g = sum(w * map_coordinates(c, [marques[i + k] + d * periodes[i + k] / T], order=3, prefilter=False, mode='constant')
                for w, k in zip(poids, range(-voisines, voisines + 1)))
        y[n] += g * 0.5 * (1 + np.cos(np.pi * d / T))
    return y


def _ecrire(base: Path, nom: str, x: np.ndarray) -> None:
    import soundfile as sf
    base.mkdir(parents=True, exist_ok=True)
    sf.write(str(base / nom), np.clip(x, -1, 1), SR, subtype='PCM_24')


def _propre(x: np.ndarray, sr: float, attendue: float) -> tuple[np.ndarray, float, float]:
    """Mono, 48 kHz, sans le bruit de salle sous la note, crête à 0,7. Rend (son, hauteur mesurée, confiance)."""
    x = np.asarray(x, np.float64)
    x = reechantillonner(x if x.ndim == 1 else x.mean(1), sr)
    f = 440 * 2 ** ((attendue - 69) / 12)
    x = filtrer(np.stack([x, x], 1), filtre('haut', 0.6 * f), filtre('haut', 0.6 * f))[:, 0]
    h, sur = mesurer_hauteur(x, SR, attendue)
    n = int(0.01 * SR)
    x[:n] *= fondu(n)
    x[-n:] *= fondu(n)[::-1]
    return x * (0.7 / np.abs(x).max()), h, sur


def corde_iowa(famille: str, dossier: str, qui: str, *, motif: str = '', bornes: tuple[int, int] = (0, 127), nuances: tuple[str, ...] = ('mf', 'pp'),
               frequence: int = 48000) -> list[dict]:
    """Une corde de l'université de l'Iowa : les notes repérées dans `orchestre-iowa/notes.json`, une par hauteur et par nuance.

    Les fichiers d'alto annoncent 44 100 échantillons par seconde, mais leur do4 n'a ses 261 tours qu'à 96 000 : on donne donc `frequence`.
    """
    import soundfile as sf
    source = dossier_sons() / 'originaux' / 'orchestre-iowa'
    faites: dict[tuple[str, int], dict] = {}
    for e in json.loads((source / 'notes.json').read_text(encoding='utf-8')):
        champs = Path(e['fichier']).name.split('.')
        nuance = next((n for n in nuances if n in champs), None)
        if not e['fichier'].startswith(f'{dossier}/') or nuance is None or motif not in e['fichier'] or not e['sur'] or e['reprise'] or e['duree'] < 2.5 \
                or not bornes[0] <= e['midi'] <= bornes[1] or (nuance, e['midi']) in faites:
            continue
        x, _ = sf.read(str(source / e['fichier']), always_2d=True)
        # `notes.json` compte 48 000 échantillons par seconde ; la vraie vitesse du fichier est `frequence`, quoi qu'en dise l'en-tête.
        son, h, sur = _propre(x[int(e['debut'] * 48000):int(e['fin'] * 48000)], frequence, 69 + 12 * math.log2(e['hz'] / 440))
        if sur < 0.97:
            continue
        faites[nuance, e['midi']] = {'qui': qui, 'midi': round(h, 3), 'coeur': [0.6, 0.7], 'source': e['fichier'], 'extrait_s': [e['debut'], e['fin']], 'nettete': round(sur, 4)}
        _ecrire(banques() / famille, f'{qui}_{nuance}_{e["midi"]}.wav', son)
        _ecrire(banques() / famille, f'{qui}_{nuance}_{e["midi"]}_lisse.wav', moyenner(son, h))
    tenues = [{'fichier': f'{qui}_{n}_{k}{s}.wav', 'couleur': n + s, **e} for (n, k), e in sorted(faites.items()) for s in ('', '_lisse')]
    _liste(famille, tenues)
    return tenues


def vent(famille: str, dossier: str, qui: str, *, base: Path | None = None, motif: str = '*.mp3', octaves: int = 0, couleur: str = 'droit', coeur: tuple[float, float] = (0.45, 0.35)) -> list[dict]:
    """Un vent enregistré note par note : tenu, sans vibrato, c'est la partition qui le fera vibrer. `octaves` : ce que le nom du fichier oublie."""
    import soundfile as sf
    tenues = []
    for p in sorted(((base or banques()) / dossier).glob(motif)):
        x, sr = sf.read(str(p), always_2d=True)
        son, h, sur = _propre(x, sr, _note_de_nom(re.sub(r'([A-G])d(\d)_rr1_Main$', r'\1#\2', p.stem).replace('_rr1_Main', ''), 12 * octaves))
        if sur < 0.94:
            continue
        nom = f'{qui}_{p.stem}.wav'
        _ecrire(banques() / famille, nom, son)
        tenues.append({'fichier': nom, 'qui': qui, 'couleur': couleur, 'midi': round(h, 3), 'coeur': list(coeur), 'source': f'{dossier}/{p.name}', 'nettete': round(sur, 4)})
    _liste(famille, tenues)
    return tenues


SIFFLEES = (('siffle_01', 1.96, 2.40, 'C6'), ('siffle_01', 3.14, 3.46, 'E6'), ('siffle_02', 0.02, 0.39, 'E6'), ('siffle_02', 1.00, 1.50, 'G#6'), ('siffle_02', 2.00, 2.66, 'D#6'),
            ('siffle_03', 2.26, 2.69, 'F#6'), ('siffle_03', 2.82, 3.22, 'G#6'), ('siffle_05', 3.47, 3.95, 'G6'))


def siffle() -> list[dict]:
    """Une vraie personne qui siffle : ses notes tenues, prises dans des airs au hasard (catalogue des haltes)."""
    import soundfile as sf
    tenues = []
    for i, (prise, debut, fin, note) in enumerate(SIFFLEES):
        x, sr = sf.read(str(dossier_sons() / 'haltes' / f'{prise}.wav'), always_2d=True)
        son, h, sur = _propre(x[int(debut * sr):int(fin * sr)], sr, _note_de_nom(note, 0))
        if sur < 0.94:
            continue
        nom = f'siffle_{i}_{note.replace("#", "d")}.wav'
        _ecrire(banques() / 'siffle', nom, son)
        tenues.append({'fichier': nom, 'qui': 'siffle', 'couleur': 'droit', 'midi': round(h, 3), 'coeur': [0.03, 0.03], 'source': f'haltes/{prise}.wav', 'nettete': round(sur, 4)})
    _liste('siffle', tenues)
    return tenues


def _liste(famille: str, tenues: list[dict]) -> None:
    if not tenues:
        raise FileNotFoundError(f'{famille} : aucune note utilisable')
    (banques() / famille / 'tenues.json').write_text(json.dumps(tenues, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


FAMILLES = {
    'viele': lambda: corde_iowa('viele', 'alto', 'alto_iowa', motif='sulG', frequence=96000),
    'flute': lambda: vent('flute', 'mini/samples/flute', 'flute'),
    'bec': lambda: vent('bec', 'originaux/instruments-de-rue/flute_alto', 'bec_alto', base=dossier_sons(), motif='*.wav', octaves=1),
    'siffle': siffle,
}


def main() -> int:
    lecteur = argparse.ArgumentParser(description='Prépare les notes tenues des lignes (viele, flute, bec, siffle).')
    lecteur.add_argument('familles', nargs='*', metavar='famille', help='toutes si rien n\'est nommé : ' + ', '.join(FAMILLES))
    demandees = lecteur.parse_args().familles or list(FAMILLES)
    if inconnues := sorted(set(demandees) - set(FAMILLES)):
        lecteur.error(f'famille inconnue : {", ".join(inconnues)}')
    for nom in demandees:
        notes = FAMILLES[nom]()
        print(f'{nom} : {len(notes)} notes, de {min(n["midi"] for n in notes):.1f} à {max(n["midi"] for n in notes):.1f}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
