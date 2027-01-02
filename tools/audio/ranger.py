"""Range les musiques comme le jeu les lit : un fichier par couche, nommé par design/audio/musiques.json, avec ses droits.

Rien n'est rendu ici. On part des maîtres, et chaque fichier est confronté à la table que lit le chef d'orchestre : une boucle
plus courte d'un échantillon, un son sans fiche ou un nom en double est refusé, et rien n'est écrit.

Chaque son porte MARGE échantillons de plus, avant et après lui. Pour une boucle, c'est sa propre fin, puis son propre début ;
pour le reste, du silence. Un son compressé se décode mal tout au bord du fichier et juste après un saut : ces erreurs tombent
alors dans la marge, que les platines ne jouent jamais. Les pistes d'une scène animée, lues d'un trait par Sequencer, n'en ont pas.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
from typing import Iterable
import zlib

import numpy as np
import soundfile as sf

from . import droits
from .moteur.base import SR
from .tables import FICHIER, MARGE

BLOC = 4096                                 # un silence se juge par blocs de cette taille
AILLEURS = ('ecoute', 'musiciens', 'pas', 'reponses')   # dans les dossiers des maîtres, ce qui n'est pas une couche
FICHES = {'arrivee_fete': 'fiche_fete', 'arrivee_scene': 'fiche_scene', 'choix_du_heros': 'fiche_boucle'}


class Refuse(ValueError):
    """Un maître qui ne ressemble pas à ce que le jeu attend."""


def trouver(dossiers: Iterable[Path]) -> dict[str, Path]:
    """Chaque maître par son nom. Deux fichiers du même nom : rien ne dirait lequel est le bon, donc refus."""
    r: dict[str, Path] = {}
    for d in dossiers:
        for f in sorted(Path(d).rglob('*')):
            if f.suffix not in ('.wav', '.flac') or set(f.relative_to(d).parts[:-1]) & set(AILLEURS):
                continue
            if f.stem in r:
                raise Refuse(f'{f.stem} : deux maîtres du même nom, {r[f.stem].parent.name} et {f.parent.name}')
            r[f.stem] = f
    return r


def carte(piece: str, maitre: Path) -> dict:
    """La fiche que le rendu a laissée à côté du maître : elle nomme ceux à qui l'on doit les sons."""
    noms = (piece, FICHES.get(piece) or ('fiche_gestes' if piece.startswith('choix_') else 'fiche_' + piece.split('_', 1)[-1]))
    for f in (d / f'{n}.json' for d in (maitre.parent, maitre.parent.parent) for n in noms):
        if f.is_file():
            c = json.loads(f.read_text(encoding='utf-8'))
            if c.get('credits'):
                return c
    raise Refuse(f'{piece} : aucune fiche avec ses crédits, donc aucun droit connu')


def controler(nom: str, maitre: Path, piece: dict) -> str:
    """Ce qui ne va pas dans un maître, lu sur sa seule en-tête ; une phrase vide s'il convient."""
    i, s = sf.info(str(maitre)), piece['duree_s']
    if (i.samplerate, i.channels) != (SR, 2):
        return f'{nom} : {i.samplerate} Hz et {i.channels} voies, il faut {SR} et 2'
    if 'echantillons' in piece:
        return '' if i.frames == piece['echantillons'] else f"{nom} : {i.frames} échantillons, la table en veut {piece['echantillons']}"
    # Le son d'une salle dure après la dernière note ; une piste seule, elle, peut finir bien avant les autres.
    debut = piece.get('coup_s', 0.0) if len(piece['couches']) == 1 else 0.0
    return '' if debut < i.frames / SR <= s + 12 else f'{nom} : {i.frames / SR:.2f} s pour une pièce de {s} s'


def seize(maitre: Path) -> np.ndarray:
    """Le son en 16 bits. Un maître déjà en 16 bits passe tel quel ; les autres reçoivent un bruit de dispersion, jamais le même d'un fichier à l'autre."""
    if sf.info(str(maitre)).subtype == 'PCM_16':
        return taire(sf.read(str(maitre), dtype='int16', always_2d=True)[0])
    x = sf.read(str(maitre), dtype='float64', always_2d=True)[0]
    h = np.random.default_rng(zlib.crc32(maitre.stem.encode()))
    return taire(np.clip(np.rint(x * 32768 + h.random(x.shape) - h.random(x.shape)), -32768, 32767).astype(np.int16))


def taire(y: np.ndarray) -> np.ndarray:
    """Un bloc où rien ne dépasse le bruit de dispersion redevient un vrai silence : il ne pèse plus rien, ni sur le disque ni au décodage."""
    y = np.array(y)
    for a in range(0, len(y), BLOC):
        if np.abs(y[a:a + BLOC].astype(np.int32)).max(initial=0) <= 1:
            y[a:a + BLOC] = 0
    return y


def border(y: np.ndarray, boucle: bool, marge: int = MARGE) -> np.ndarray:
    """Le son et ses deux marges : pour une boucle, lire le fichier en passant par elles ou en revenant au début donne le même son."""
    if boucle:
        return np.concatenate([y[len(y) - marge:], y, y[:marge]])
    vide = np.zeros((marge, y.shape[1]), y.dtype)
    return np.concatenate([vide, y, vide])


def _ecrire(nom: str, maitre: str, vers: str, boucle: bool, marge: int) -> dict:
    """Un fichier, de bout en bout. À part pour tourner dans plusieurs processus."""
    y = seize(Path(maitre))
    z = border(y, boucle, marge)
    f = Path(vers) / f'{nom}.flac'
    sf.write(str(f), z, SR, subtype='PCM_16')
    return {'images': len(y), 'marge': marge, 'boucle': boucle, 'crete': int(np.abs(y.astype(np.int32)).max()), 'sha256': hashlib.sha256(f.read_bytes()).hexdigest(), 'md5_son': hashlib.md5(z.astype('<i2').tobytes()).hexdigest()}


def ranger(dossiers: Iterable[Path], vers: Path, processus: int = 4, table: Path = FICHIER) -> dict:
    """Tout le lot : les sons, Musiques.json pour l'import dans Unreal, et les crédits."""
    maitres, vers = trouver(dossiers), Path(vers)
    pieces = json.loads(Path(table).read_text(encoding='utf-8'))['pieces']
    fautes = [controler(n, maitres[n], p) if n in maitres else f'{n} : aucun maître' for p in pieces for n in p['couches'].values()]
    if any(fautes):
        raise Refuse('\n'.join(f for f in fautes if f))
    cartes = {p['id']: carte(p['id'], maitres[next(iter(p['couches'].values()))]) for p in pieces}
    (vers / 'Sons').mkdir(parents=True, exist_ok=True)
    sons, attentes = {}, {}
    with ProcessPoolExecutor(processus) as foule:
        for p in pieces:
            marge = 0 if len(p['couches']) > 8 else MARGE       # au-delà de huit couches, le chef ne la joue pas : c'est une scène animée
            for couche, nom in p['couches'].items():
                sons[nom] = {'piece': p['id'], 'genre': p['genre'], 'couche': couche}
                attentes[nom] = foule.submit(_ecrire, nom, str(maitres[nom]), str(vers / 'Sons'), 'echantillons' in p, marge)
        for nom, a in attentes.items():
            sons[nom] |= a.result()
    tous = {c['titre'] + c.get('page', ''): c for f in cartes.values() for c in f['credits']}
    notice = droits.texte(sorted(tous.values(), key=lambda c: (not c['obligatoire'], c['auteur'], c['titre'])))
    (vers / 'CREDITS.md').write_text('# Crédits\n\n' + notice + '\n\nMusique et mise en son : AELYRA, tous droits réservés.\n', encoding='utf-8')
    lot = {'schema_version': 1, 'note': 'Écrit par « python tools/audio/aelyra_son.py ranger », lu par tools/audio/unreal/musiques.py. Ne rien y changer à la main.',
           'echantillons_par_seconde': SR, 'pieces': {p['id']: {'titre': cartes[p['id']].get('titre', p['id']), 'credits': sorted({c['titre'] for c in cartes[p['id']]['credits']})} for p in pieces}, 'sons': sons}
    (vers / 'Musiques.json').write_text(json.dumps(lot, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return lot


__all__ = ['ranger', 'trouver', 'carte', 'controler', 'seize', 'taire', 'border', 'Refuse']
