"""Instruments échantillonnés : on mesure chaque enregistrement, on l'accorde, on le met en boucle.

Aucun enregistrement n'est dans le dépôt. `sources.json` dit d'où ils viennent, sous quelle licence, et
l'empreinte de chaque archive ; `aelyra_son.py banques` les prépare dans un dossier hors du dépôt.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
import os
from pathlib import Path
import re

import numpy as np
from scipy.signal import correlate, sosfilt, sosfiltfilt

from .base import SR, db, filtre, fondu
from .mesure import ponderation_k
from .sf2 import Banque

DEMI = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def banques() -> Path:
    return Path(os.environ.get('AELYRA_BANQUES', Path.home() / '.cache' / 'aelyra' / 'banques'))


@dataclass
class Region:
    """Un enregistrement prêt à jouer."""
    son: np.ndarray            # (n, 2), débute à l'attaque
    sr: float
    hauteur: float             # note MIDI réelle, mesurée, avec ses centièmes
    boucle: tuple[int, int] | None
    attaque: float             # secondes entre le début et le moment où l'oreille situe la note
    niveau: float              # valeur efficace pondérée K de la partie utile
    touches: tuple[int, int] = (0, 127)


@dataclass
class Instrument:
    nom: str
    couches: list[list[Region]]  # de la nuance la plus douce à la plus forte
    tenu: bool = True
    relache: float = 0.25
    brillance: float = 0.0       # ouverture du timbre entre pianissimo et fortissimo, en octaves
    dynamique: float = 24.0      # écart en dB entre les deux
    licence: str = ''
    source: str = ''
    reserve: int = 2             # nombre d'enregistrements voisins utilisables pour varier
    extra: dict = field(default_factory=dict)


# -- Préparation d'un enregistrement ----------------------------------------------------------

def mesurer_hauteur(x: np.ndarray, sr: float, attendue: float, large: float = 0.9) -> tuple[float, float]:
    """Hauteur réelle près de la note annoncée, par autocorrélation. Renvoie (note, confiance)."""
    a = min(int(0.30 * sr), len(x) // 4)
    seg = x[a:a + int(0.8 * sr)]
    if len(seg) < 2048:
        seg = x[:4096]
    seg = seg - seg.mean()
    m = len(seg)
    N = 1 << int(np.ceil(np.log2(2 * m)))
    fen = np.hanning(m)
    ac = np.fft.irfft(np.abs(np.fft.rfft(seg * fen, N)) ** 2, N)[:m]
    w = np.fft.irfft(np.abs(np.fft.rfft(fen, N)) ** 2, N)[:m]
    ac = ac / np.maximum(w, 1e-6 * w[0])
    if ac[0] <= 0:
        return attendue, 0.0
    ac = ac / ac[0]
    # On suit plusieurs périodes pour gagner en précision, sans jamais quitter le voisinage annoncé.
    f = 440 * 2 ** ((attendue - 69) / 12)
    meilleur = (attendue, 0.0)
    for multiple in (1, 2, 4, 8):
        t0 = multiple * sr / f
        l0, l1 = int(t0 * 2 ** (-large / 12 / multiple ** 0.5)), int(np.ceil(t0 * 2 ** (large / 12 / multiple ** 0.5))) + 1
        if l1 >= m // 2 or l0 < 2:
            break
        i = l0 + int(np.argmax(ac[l0:l1]))
        if not 0 < i < m - 1:
            break
        y0, y1, y2 = ac[i - 1], ac[i], ac[i + 1]
        d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) != 0 else 0.0
        h = 69 + 12 * np.log2(multiple * sr / (i + d) / 440)
        if y1 < 0.5 or (meilleur[1] and abs(h - meilleur[0]) > 0.25):
            break
        meilleur = (h, float(y1))
        f = 440 * 2 ** ((h - 69) / 12)
    return meilleur


def _enveloppe(m: np.ndarray, sr: float, fen: float = 0.010) -> np.ndarray:
    n = max(1, int(fen * sr))
    c = np.concatenate([[0.0], np.cumsum(m ** 2)])
    k = np.arange(len(m))
    a, b = np.maximum(k - n // 2, 0), np.minimum(k + n // 2 + 1, len(m))
    return np.sqrt((c[b] - c[a]) / (b - a))


def fabriquer_boucle(x: np.ndarray, sr: float, debut: int, fin: int, fondu_s: float = 0.35) -> tuple[np.ndarray, tuple[int, int]]:
    """Cherche le point de retour le plus ressemblant, puis fond la fin dans le début de la boucle."""
    w = int(fondu_s * sr)
    if fin - debut < 3 * w:
        w = max(256, (fin - debut) // 4)
    b0 = debut + w
    m = x.mean(1)
    cible = m[fin - w:fin]
    jeu = min(int(0.03 * sr), b0 - w)
    zone = m[b0 - w - jeu:b0 + jeu]
    c = correlate(zone, cible, 'valid', method='fft')
    e = np.concatenate([[0.0], np.cumsum(zone ** 2)])
    norme = np.sqrt((e[w:w + len(c)] - e[:len(c)]) * (cible ** 2).sum()) + 1e-12
    k = int(np.argmax(c / norme))
    r = float(np.clip(c[k] / norme[k], 0, 1))
    b0 = b0 - jeu + k
    monte = fondu(w)
    # Loi de fondu à puissance constante, corrigée par la ressemblance mesurée des deux passages.
    a, b = 1 - monte, monte
    g = 1.0 / np.sqrt(np.maximum(a * a + b * b + 2 * r * a * b, 1e-6))
    y = x[:fin].copy()
    y[fin - w:fin] = (x[fin - w:fin] * (a * g)[:, None]) + (x[b0 - w:b0] * (b * g)[:, None])
    garde = y[b0:b0 + 64]
    return np.concatenate([y, garde]), (b0, fin)


def efficace(x: np.ndarray, sr: float, bloc: float | None = None) -> float:
    """Valeur efficace pondérée K ; avec `bloc`, celle du passage le plus fort de cette durée."""
    k = (sosfilt(ponderation_k(sr), x, axis=0) ** 2).mean(1)
    n = int((bloc or 0) * sr)
    if not n or len(k) <= n:
        return float(np.sqrt(k.mean()) + 1e-9)
    c = np.concatenate([[0.0], np.cumsum(k)])
    return float(np.sqrt((c[n:] - c[:-n]).max() / n) + 1e-9)


def preparer(x: np.ndarray, sr: float, note: float, *, tenu: bool, boucle: tuple[int, int] | None = None,
             touches: tuple[int, int] = (0, 127), accord: bool = True, coupe_grave: float = 28.0) -> Region:
    x = np.asarray(x, np.float64)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    if coupe_grave and len(x) > 4096 and boucle is None:
        x = sosfiltfilt(filtre('haut', coupe_grave, sr=sr), x, axis=0)
    m = x.mean(1)
    env = _enveloppe(m, sr)
    crete = env[:int(6 * sr)].max()
    seuil = np.argmax(env > crete * (0.02 if tenu else 0.01))
    debut = max(0, int(seuil - 0.004 * sr))
    if boucle is not None:
        boucle = (boucle[0] - debut, boucle[1] - debut)
    x = x[debut:].copy()
    env = env[debut:]
    n = min(int(0.002 * sr), len(x) // 8)
    x[:n] *= fondu(n)[:, None]
    hauteur = note
    if accord:
        h, conf = mesurer_hauteur(x.mean(1), sr, note)
        # Un son pincé et bref se mesure mal : on ne le corrige que si la mesure est nette et vraisemblable.
        if conf > (0.6 if tenu else 0.9) and abs(h - note) < (0.9 if tenu else 0.35):
            hauteur = h
    if tenu:
        ref = np.median(env[int(0.35 * sr):max(int(0.6 * sr), min(len(env), int(2.5 * sr)))])
        attaque = float(np.argmax(env > 0.5 * ref) / sr)
        if boucle is None:
            utile = np.flatnonzero(env > 0.45 * ref)
            fin = int(utile[-1]) if len(utile) else len(x)
            # On s'arrête avant l'extinction, là où le musicien tient encore la note.
            fin = min(fin - int(0.10 * sr), len(x) - 65)
            deb = int(max(0.55 * sr, 0.28 * fin))
            if fin - deb > int(0.6 * sr):
                x, boucle = fabriquer_boucle(x, sr, deb, fin)
        else:
            garde = x[boucle[0]:boucle[0] + 64]
            x = np.concatenate([x[:boucle[1]], garde])
        zone = x[int(0.25 * sr):int(2.5 * sr)]
    else:
        attaque = float(np.argmax(env > 0.5 * env[:int(0.2 * sr)].max()) / sr)
        zone = x
        q = min(int(0.05 * sr), len(x) // 4)
        x[-q:] *= fondu(q)[::-1][:, None]
    niveau = efficace(zone, sr, None if tenu else 0.35)
    return Region(x.astype(np.float32), float(sr), float(hauteur), boucle, attaque, niveau, touches)


# -- Lecture des sources ----------------------------------------------------------------------

def _lire_fichier(p: Path) -> tuple[np.ndarray, float]:
    import soundfile as sf
    x, sr = sf.read(str(p), always_2d=True, dtype='float64')
    return x[:, :2] if x.shape[1] >= 2 else np.repeat(x, 2, 1), sr


def _note_de_nom(nom: str, decalage: int) -> int | None:
    m = re.search(r'(?:^|_)([A-G])(#|s)?(-?\d)(?=[_.\-]|$)', nom)
    if not m:
        return None
    return DEMI[m[1]] + (1 if m[2] else 0) + 12 * (int(m[3]) + 1) + decalage


def _dossier(chemin: str, motif: str, *, tenu: bool, decalage: int = 12, couche=lambda nom: 0, garde=lambda nom: True,
             note=None, accord: bool = True) -> list[list[Region]]:
    """Un dossier d'enregistrements. Les noms VSCO comptent une octave plus bas que la norme : d'où +12."""
    rangs: dict[int, list[Region]] = {}
    base = banques() / chemin
    for p in sorted(base.glob(motif)):
        if not garde(p.name):
            continue
        n = note(p.name) if note else _note_de_nom(p.stem, decalage)
        if n is None:
            continue
        x, sr = _lire_fichier(p)
        rangs.setdefault(couche(p.name), []).append(preparer(x, sr, n, tenu=tenu, accord=accord))
    if not rangs:
        raise FileNotFoundError(f'aucun enregistrement dans {base} ({motif})')
    return [sorted(rangs[k], key=lambda r: r.hauteur) for k in sorted(rangs)]


@lru_cache(maxsize=1)
def _sf2() -> Banque:
    return Banque(banques() / 'sf2' / 'MuseScore_General_Full.sf2')


def _sf2_regions(banque: int, numero: int, *, tenu: bool, motif: str = '', couche=lambda nom: 0, accord: bool = True) -> list[list[Region]]:
    b = _sf2()
    zones = [z for z in b.prereglage(banque, numero).zones if re.search(motif, z.nom)]
    rangs: dict[int, list[Region]] = {}
    faits = set()
    for z in zones:
        cle = (z.debut, z.fin, round(z.racine, 2), z.touches)
        if cle in faits or z.cote == 2:
            continue
        faits.add(cle)
        x = b.son(z)
        if z.cote == 4:  # voie gauche : on cherche la droite de même plage
            droites = [d for d in zones if d.cote == 2 and d.touches == z.touches and d.velocites == z.velocites
                       and re.sub(r'R$', '', d.nom) == re.sub(r'L$', '', z.nom)]
            y = b.son(droites[0]) if droites else x
            n = min(len(x), len(y))
            x = np.stack([x[:n], y[:n]], 1)
        rangs.setdefault(couche(z.nom), []).append(
            preparer(x, z.frequence, z.racine, tenu=tenu, boucle=z.boucle if tenu else None, touches=z.touches, accord=accord))
    if not rangs:
        raise FileNotFoundError(f'préréglage {banque}:{numero} sans échantillon ({motif})')
    return [sorted(rangs[k], key=lambda r: r.hauteur) for k in sorted(rangs)]


_v = lambda *forts: (lambda nom: next((i for i, f in enumerate(forts) if f in nom), len(forts)))
_nuance = lambda nom: int(re.search(r'_v(\d)', nom)[1])

CC0, MIT = 'CC0-1.0', 'MIT'
VSCO = 'vsco/VSCO-2-CE'

# Chaque instrument : (fabrique des couches, réglages). Rien n'est lu tant qu'on ne le demande pas.
CATALOGUE = {
    # Cordes
    'violons': (lambda: _dossier(f'{VSCO}/Strings/Violin Section/susVib', '*.wav', tenu=True, couche=_nuance),
                dict(relache=0.30, brillance=0.9, licence=CC0, source='vsco')),
    'violons2': (lambda: _sf2_regions(25, 49, tenu=True, couche=_nuance),
                 dict(relache=0.32, brillance=0.9, licence=MIT, source='musescore')),
    'altos': (lambda: _sf2_regions(30, 49, tenu=True, couche=_nuance),
              dict(relache=0.32, brillance=0.9, licence=MIT, source='musescore')),
    'violoncelles': (lambda: _dossier(f'{VSCO}/Strings/Cello Section/susvib', '*.wav', tenu=True, couche=_nuance,
                                      garde=lambda n: 'E1_v1_2' not in n),
                     dict(relache=0.35, brillance=0.8, licence=CC0, source='vsco')),
    'contrebasses': (lambda: _sf2_regions(50, 49, tenu=True, couche=_nuance),
                     dict(relache=0.40, brillance=0.8, licence=MIT, source='musescore')),
    'violons_trem': (lambda: _sf2_regions(20, 44, tenu=True), dict(relache=0.25, brillance=1.2, licence=MIT, source='musescore')),
    'altos_trem': (lambda: _sf2_regions(30, 44, tenu=True), dict(relache=0.25, brillance=1.2, licence=MIT, source='musescore')),
    'violoncelles_trem': (lambda: _sf2_regions(40, 44, tenu=True), dict(relache=0.25, brillance=1.2, licence=MIT, source='musescore')),
    'contrebasses_trem': (lambda: _sf2_regions(50, 44, tenu=True), dict(relache=0.3, brillance=1.0, licence=MIT, source='musescore')),
    'violoncelles_spic': (lambda: _dossier(f'{VSCO}/Strings/Cello Section/spic', '*.wav', tenu=False, couche=_nuance),
                          dict(tenu=False, relache=0.18, brillance=0.8, licence=CC0, source='vsco', reserve=3)),
    'violons_pizz': (lambda: _sf2_regions(20, 45, tenu=False), dict(tenu=False, relache=0.4, brillance=0.8, licence=MIT, source='musescore', reserve=3)),
    'altos_pizz': (lambda: _sf2_regions(30, 45, tenu=False), dict(tenu=False, relache=0.4, brillance=0.8, licence=MIT, source='musescore', reserve=3)),
    'violoncelles_pizz': (lambda: _sf2_regions(40, 45, tenu=False), dict(tenu=False, relache=0.5, brillance=0.8, licence=MIT, source='musescore', reserve=3)),
    'contrebasses_pizz': (lambda: _sf2_regions(50, 45, tenu=False), dict(tenu=False, relache=0.6, brillance=0.6, licence=MIT, source='musescore', reserve=2)),
    'violon_seul': (lambda: _sf2_regions(0, 40, tenu=True), dict(relache=0.18, brillance=1.0, licence=MIT, source='musescore', reserve=1)),
    # Vents
    'cor': (lambda: _dossier(f'{VSCO}/Brass/F Horn/sus', '*.wav', tenu=True, couche=lambda n: min(3, _nuance(n)),
                             garde=lambda n: not re.search(r'_(A0|C1)_', n)),
            dict(relache=0.22, brillance=1.4, licence=CC0, source='vsco')),
    'trombone': (lambda: _dossier(f'{VSCO}/Brass/Tenor Trombone/sus', '*.wav', tenu=True, couche=_nuance),
                 dict(relache=0.20, brillance=1.2, licence=CC0, source='vsco')),
    'tuba': (lambda: _dossier(f'{VSCO}/Brass/Tuba/sus', '*.wav', tenu=True, couche=_nuance),
             dict(relache=0.22, brillance=1.0, licence=CC0, source='vsco')),
    'trompette': (lambda: _dossier('mini/samples/trumpet', '*.mp3', tenu=True, decalage=0), dict(relache=0.16, brillance=1.8, licence=CC0, source='mini')),
    'flute': (lambda: _dossier('mini/samples/flute', '*.mp3', tenu=True, decalage=0), dict(relache=0.15, brillance=0.8, licence=CC0, source='mini', reserve=1)),
    'hautbois': (lambda: _dossier('mini/samples/oboe', '*.mp3', tenu=True, decalage=0), dict(relache=0.14, brillance=0.8, licence=CC0, source='mini', reserve=1)),
    'clarinette': (lambda: _dossier('mini/samples/clarinet', '*.mp3', tenu=True, decalage=0), dict(relache=0.14, brillance=0.9, licence=CC0, source='mini', reserve=1)),
    'basson': (lambda: _dossier('mini/samples/bassoon', '*.mp3', tenu=True, decalage=0), dict(relache=0.14, brillance=0.8, licence=CC0, source='mini', reserve=1)),
    'cor_anglais': (lambda: _sf2_regions(0, 69, tenu=True), dict(relache=0.16, brillance=0.8, licence=MIT, source='musescore', reserve=1)),
    'flute_a_bec': (lambda: _sf2_regions(0, 74, tenu=True), dict(relache=0.12, brillance=0.6, licence=MIT, source='musescore', reserve=1)),
    'ocarina': (lambda: _sf2_regions(0, 79, tenu=True), dict(relache=0.12, brillance=0.6, licence=MIT, source='musescore', reserve=1)),
    'shakuhachi': (lambda: _sf2_regions(0, 77, tenu=True), dict(relache=0.18, brillance=0.8, licence=MIT, source='musescore', reserve=1)),
    'cornemuse': (lambda: _sf2_regions(0, 109, tenu=True), dict(relache=0.10, brillance=0.3, dynamique=10, licence=MIT, source='musescore', reserve=1)),
    'accordeon': (lambda: _sf2_regions(0, 21, tenu=True), dict(relache=0.12, brillance=0.7, licence=MIT, source='musescore', reserve=1)),
    'orgue': (lambda: _sf2_regions(0, 19, tenu=True), dict(relache=0.35, brillance=0.5, dynamique=12, licence=MIT, source='musescore', reserve=1)),
    # Voix
    'choeur_ah': (lambda: _sf2_regions(0, 52, tenu=True), dict(relache=0.45, brillance=1.0, licence=MIT, source='musescore')),
    'choeur_ou': (lambda: _sf2_regions(0, 53, tenu=True), dict(relache=0.45, brillance=0.6, licence=MIT, source='musescore')),
    # Cordes pincées, claviers, lames
    'harpe': (lambda: _dossier('mini/samples/harp', '*.mp3', tenu=False, decalage=0), dict(tenu=False, relache=0.9, brillance=1.2, licence=CC0, source='mini')),
    'piano': (lambda: _dossier(f'{VSCO}/Keys/Upright Piano', '*.wav', tenu=False,
                               note=lambda n: 21 + 2 * int(n[-7:-4]), garde=lambda n: int(n[-7:-4]) <= 38),
              dict(tenu=False, relache=0.35, brillance=2.0, licence=CC0, source='vsco', reserve=1)),
    'luth': (lambda: _sf2_regions(0, 24, tenu=False), dict(tenu=False, relache=0.25, brillance=1.2, licence=MIT, source='musescore')),
    'tympanon': (lambda: _sf2_regions(0, 15, tenu=False), dict(tenu=False, relache=0.5, brillance=1.0, licence=MIT, source='musescore')),
    'marimba': (lambda: _dossier('mini/samples/marimba', '*.mp3', tenu=False, decalage=0), dict(tenu=False, relache=0.4, brillance=1.0, licence=CC0, source='mini')),
    'glockenspiel': (lambda: _dossier('mini/samples/glockenspiel', '*.mp3', tenu=False, decalage=0, accord=False), dict(tenu=False, relache=0.8, brillance=0.6, licence=CC0, source='mini')),
    # Percussions
    'timbales': (lambda: _dossier('mini/samples/timpani', '*.mp3', tenu=False, decalage=0, accord=False), dict(tenu=False, relache=0.8, brillance=1.4, licence=CC0, source='mini')),
    'timbales_roulement': (lambda: _dossier('mini/samples/timpaniRoll', '*.mp3', tenu=True, decalage=0, accord=False), dict(relache=0.5, brillance=1.4, licence=CC0, source='mini')),
    'grosse_caisse': (lambda: _dossier(f'{VSCO}/VSCO 1 Percussion/drums/bass', '*.wav', tenu=False, note=lambda n: 36, accord=False,
                                       couche=lambda n: 0 if '_mp_' in n else 1),
                      dict(tenu=False, relache=1.5, brillance=1.2, licence=CC0, source='vsco', reserve=3)),
    'cymbale': (lambda: _dossier('mini/samples/cymbal', 'crash*.mp3', tenu=False, note=lambda n: 60, accord=False), dict(tenu=False, relache=2.0, brillance=1.0, licence=CC0, source='mini')),
    'cymbale_montee': (lambda: _dossier('mini/samples/cymbal', 'swell*.mp3', tenu=False, note=lambda n: 60, accord=False), dict(tenu=False, relache=1.0, brillance=0.5, licence=CC0, source='mini', reserve=1)),
    'caisse_claire': (lambda: _dossier('mini/samples/snare', '*.mp3', tenu=False, note=lambda n: 60, accord=False), dict(tenu=False, relache=0.4, brillance=1.4, licence=CC0, source='mini')),
    'triangle': (lambda: _dossier('mini/samples/triangle', 'hit*.mp3', tenu=False, note=lambda n: 60, accord=False), dict(tenu=False, relache=1.5, brillance=0.4, licence=CC0, source='mini')),
    'bois': (lambda: _dossier('mini/samples/woodblock', '*.mp3', tenu=False, note=lambda n: 60, accord=False), dict(tenu=False, relache=0.3, brillance=1.0, licence=CC0, source='mini')),
    'taiko': (lambda: _sf2_regions(0, 116, tenu=False, accord=False), dict(tenu=False, relache=1.0, brillance=1.4, licence=MIT, source='musescore', reserve=1)),
}


@lru_cache(maxsize=None)
def instrument(nom: str) -> Instrument:
    fabrique, reglages = CATALOGUE[nom]
    return Instrument(nom, fabrique(), **reglages)
