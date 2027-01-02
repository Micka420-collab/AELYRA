"""Un petit lot de faux maîtres : deux couches qui bouclent, un signal d'une seule couche et une scène de neuf pistes. Une seconde de son en tout."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from audio.moteur.base import SR  # noqa: E402

BOUCLE, SIGNAL, SCENE = 30011, 12000, 5000                  # une boucle dont la longueur ne tombe sur aucun bloc
CREDIT = {'titre': 'Une scie dans le vent', 'auteur': 'Quelqu\'un', 'licence': 'CC-BY-4.0', 'page': 'https://exemple.test/scie', 'obligatoire': True, 'sert': ['scie']}
PISTES = [f'piste{i}' for i in range(9)]
TABLE = {'schema_version': 1, 'echantillons_par_seconde': SR, 'marge': 4096, 'pieces': [
    {'id': 'pre_calme', 'genre': 'exploration', 'duree_s': BOUCLE / SR, 'echantillons': BOUCLE, 'couches': {'fond': 'pre_calme_fond', 'chant': 'pre_calme_chant'}},
    {'id': 'gong', 'genre': 'signal', 'duree_s': 0.25, 'coup_s': 0.1, 'couches': {'tout': 'gong'}},
    {'id': 'grande_scene', 'genre': 'scene', 'duree_s': SCENE / SR, 'coup_s': 0.0, 'couches': {p: f'grande_scene_{p}' for p in PISTES}},
]}


def son(images: int, graine: int, fort: float = 0.3) -> np.ndarray:
    """Un son où aucun échantillon ne ressemble à son voisin : un décalage d'un seul se voit."""
    return np.random.default_rng(graine).uniform(-fort, fort, (images, 2))


def maitres(ou: Path) -> Path:
    """Les maîtres et leurs fiches, rangés comme un rendu les laisse : la boucle en 24 bits, le reste en 16."""
    for d in ('pre', 'pre/ecoute', 'scene'):
        (ou / d).mkdir(parents=True, exist_ok=True)
    for i, couche in enumerate(('fond', 'chant')):
        sf.write(str(ou / f'pre/pre_calme_{couche}.wav'), son(BOUCLE, i), SR, subtype='PCM_24')
    x = son(SIGNAL, 7)
    x[:4096] *= 1e-6                                                                     # un début presque muet
    sf.write(str(ou / 'pre/gong.flac'), x, SR, subtype='PCM_16')
    sf.write(str(ou / 'pre/ecoute/pre_calme_fond.wav'), son(100, 9), SR)                 # une version d'écoute : jamais un maître
    for i, p in enumerate(PISTES):
        sf.write(str(ou / f'scene/grande_scene_{p}.wav'), son(SCENE, 20 + i, 0.001 if i == 4 else 0.3), SR, subtype='PCM_16')        # la cinquième murmure
    for f, titre in (('pre/pre_calme', 'Le pré'), ('pre/gong', 'Le gong'), ('scene/grande_scene', 'La grande scène')):
        (ou / f'{f}.json').write_text(json.dumps({'titre': titre, 'credits': [CREDIT]}), encoding='utf-8')
    (ou / 'table.json').write_text(json.dumps(TABLE), encoding='utf-8')
    return ou


def etiqueter(f: Path, taille: int = 5800) -> None:
    """Ce que le dossier partagé fait à un FLAC : une étiquette ID3 de quelques kilo-octets, collée devant."""
    n = bytes(taille >> d & 127 for d in (21, 14, 7, 0))
    f.write_bytes(b'ID3\x04\x00\x00' + n + b'GEOB' + bytes(taille - 4) + f.read_bytes())
