"""Les notes qu'on entend sans les avoir écrites, et le soin qu'on leur donne.

Une voix qui chante si, bouche ouverte, peut donner plus de force à sa troisième harmonique qu'à tout le reste : l'oreille entend
alors un fa dièse aigu, comme un sifflement, et pas un si. Aucune règle de partition ne le voit. Ce contrôle écoute donc chaque
note rendue, et cherche les harmoniques étrangères à la gamme du monde qui prennent le dessus. Le soin les baisse, le temps de la
note et nulle part ailleurs, jusqu'à ce que la note écrite reprenne sa place.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import sosfilt

from .moteur.base import SR, db, filtre, fondu
from .partition import Morceau, Pupitre
from .theorie import HALMYRE, MONDE, NOMS

HARMONIQUES = 8
SEUIL = 3.0          # dB : l'harmonique contre tout le reste de la note
AUDIBLE = -18.0      # dB : sous ce niveau, le reste de la musique la couvre
AU_PLUS = 14.0       # dB : au-delà, mieux vaut récrire la note
TEL_QUEL = {'serment', 'geant2'}      # « Le Serment » et « Le géant passe », choisis à l'oreille : rien n'y change, pas même un échantillon


def harmoniques(s: np.ndarray, f: float, sr: float = SR) -> np.ndarray:
    """La part de chaque harmonique dans une note, en dB sous le tout."""
    n = 2 * len(s)
    p = np.abs(np.fft.rfft(s * np.hanning(len(s)), n)) ** 2
    hz = np.fft.rfftfreq(n, 1 / sr)
    tout = p[(hz > 0.7 * f) & (hz < 6000)].sum() + 1e-20
    bornes = np.searchsorted(hz, [(0.965 * k * f, 1.035 * k * f) for k in range(1, HARMONIQUES + 1)])
    return 10 * np.log10(np.array([p[a:b].sum() for a, b in bornes]) / tout + 1e-9)


def _seules(p: Pupitre) -> list:
    """Les notes que ce pupitre joue une à une : dans un accord, chaque note couvre les harmoniques des autres."""
    es = sorted(p.evenements, key=lambda e: e.debut)
    return [e for i, e in enumerate(es)
            if not any(min(e.debut + e.duree, o.debut + o.duree) - max(e.debut, o.debut) > 0.3 * e.duree for o in es[max(0, i - 8):i + 9] if o is not e)]


def etrangeres(m: Morceau, p: Pupitre, x: np.ndarray, avant: float = 0.0) -> list[dict]:
    """Les notes de ce pupitre où une harmonique hors de la gamme prend le dessus. `avant` : la marge devant le premier temps."""
    if p.jeu.instrument in m.SANS_HAUTEUR:
        return []
    temps, mono = 60 / m.tempo[0][1], x.mean(1) if x.ndim == 2 else x
    permises = MONDE | ({HALMYRE} if m.revelee or p.couche == 'tierce' else set())
    sortie = []
    for e in _seules(p):
        a, b = (int((avant + (e.debut + q * e.duree) * temps) * SR) for q in (0.12, 0.9))
        s, hauteur = mono[a:b], e.hauteur + p.jeu.transposer
        if len(s) < 0.25 * SR or not np.any(s):
            continue
        f = 440.0 * 2 ** ((hauteur - 69) / 12)
        h = harmoniques(s, f)
        k = int(h.argmax())
        note = round(hauteur + 12 * np.log2(k + 1))
        if k == 0 or (note - m.transposition) % 12 in permises:
            continue
        part = 10 ** (h[k] / 10)
        dessus = float(10 * np.log10(part / max(1 - part, 1e-6)))
        if dessus > SEUIL:
            sortie.append({'debut': avant + e.debut * temps, 'fin': avant + (e.debut + e.duree) * temps, 'a': a, 'b': b, 'f': (k + 1) * f, 'part': part, 'dessus': dessus,
                           'ecrite': f'{NOMS[round(hauteur) % 12]}{round(hauteur) // 12 - 1}', 'entendue': f'{NOMS[note % 12]}{note // 12 - 1}'})
    return sortie


def soigner(m: Morceau, p: Pupitre, x: np.ndarray, avant: float = 0.0) -> np.ndarray:
    """Baisse chaque harmonique étrangère le temps de sa note. Une voix sans défaut ressort telle quelle, au bit près."""
    trouvees = [] if m.nom in TEL_QUEL else etrangeres(m, p, x, avant)
    if not trouvees:
        return x
    y, marge, entre, sort = np.asarray(x, np.float64).copy(), int(0.05 * SR), int(0.03 * SR), int(0.15 * SR)
    for n in trouvees:
        a, b = max(0, int(n['debut'] * SR) - entre), min(len(y), int((n['fin'] + 0.1) * SR) + sort)
        g = max(0, a - marge)
        corrigee = sosfilt(filtre('cloche', n['f'], 5.0, -min(AU_PLUS, n['dessus'] + 3.0)), y[g:b], axis=0)[a - g:]
        w = np.ones(b - a)
        w[:entre] = fondu(entre)
        w[-sort:] = np.minimum(w[-sort:], fondu(sort)[::-1])
        y[a:b] += (corrigee - y[a:b]) * w[:, None]
    return y.astype(x.dtype)


def faussees(m: Morceau, rendues: dict[str, np.ndarray], gains: dict[str, float] | None = None, avant: float = 0.0) -> list[dict]:
    """Ce qui reste à l'oreille une fois tout mélangé, des notes les plus gênantes aux moins gênantes."""
    g = {p.nom: float(db((gains or {}).get(p.nom, 0))) for p in m.pupitres}
    tout = sum(y.mean(1) * g[k] for k, y in rendues.items())
    sortie = []
    for p in m.pupitres:
        if p.nom not in rendues:
            continue
        mono = rendues[p.nom].mean(1) * g[p.nom]
        for n in etrangeres(m, p, mono, avant):
            niveau = float(10 * np.log10(np.mean(mono[n['a']:n['b']] ** 2) * n['part'] / (np.mean(tout[n['a']:n['b']] ** 2) + 1e-20) + 1e-9))
            if niveau > AUDIBLE:
                sortie.append({'voix': p.nom, 'instant_s': round(n['debut'] - avant, 2), 'ecrite': n['ecrite'], 'entendue': n['entendue'],
                               'dessus_db': round(n['dessus'], 1), 'dans_le_tout_db': round(niveau, 1)})
    return sorted(sortie, key=lambda n: -n['dessus_db'] - n['dans_le_tout_db'])
