"""La mise en scène : de vraies prises de son, de vrais instruments et une partition, posés sur une même ligne de temps.

Une scène est faite de bus (nature, bêtes, voix, musique, grave…). Chaque son y entre à un instant, à un niveau mesuré
et à une place dans l'espace. Les bus restent séparés jusqu'au bout : le jeu les recevra séparés, lui aussi.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import os
from pathlib import Path

import numpy as np
from scipy.signal import oaconvolve

from . import droits
from .moteur.base import SR, courbe, db, filtre, filtrer, fondu, lire, reechantillonner
from .moteur.espace import placer
from .moteur.instruments import banques
from .moteur.mesure import rapport, sonie, sonie_courte
from .moteur.mixage import cellules_spectre, gain_compresseur, gain_limiteur
from .partition import Morceau
from .rendu import AVANT, additionner, pistes, regler


def dossier_prises() -> Path:
    """Dossier des vraies prises de son (variable AELYRA_PRISES)."""
    return Path(os.environ.get('AELYRA_PRISES', Path.home() / '.cache' / 'aelyra' / 'prises'))


@lru_cache(maxsize=24)
def _charger(chemin: str) -> np.ndarray:
    import soundfile as sf
    x, sr = sf.read(chemin, always_2d=True)
    x = x[:, :2] if x.shape[1] >= 2 else np.repeat(x, 2, axis=1)
    return reechantillonner(x, sr).astype(np.float32)


def charger(nom: str | Path, depuis: float = 0.0, duree: float | None = None, vitesse: float = 1.0) -> np.ndarray:
    """Un extrait d'enregistrement, en stéréo à 48 kHz. `vitesse` 0,5 : deux fois plus lent, une octave plus bas, une bête plus grande."""
    chemin = Path(nom) if Path(nom).is_absolute() else dossier_prises() / nom
    droits.noter(chemin)
    x = _charger(str(chemin))
    a = int(depuis * SR)
    b = len(x) if duree is None else min(len(x), a + int(np.ceil(duree * vitesse * SR)) + 2)
    x = np.asarray(x[a:b], np.float64)
    if vitesse != 1.0:
        x = lire(x, np.arange(int(len(x) / vitesse)) * vitesse, vitesse)
    return x if duree is None else x[:int(duree * SR)]


def fort(x: np.ndarray) -> float:
    """Niveau d'un son à son passage le plus fort : sur trois secondes s'il dure, sur 400 ms s'il est bref."""
    bloc = 3.0 if len(x) > 4 * SR else 0.4
    return float(sonie_courte(np.pad(x, ((0, max(0, int(bloc * SR) + 1 - len(x))), (0, 0))), SR, bloc, 0.05).max())


def convoluer(x: np.ndarray, reponse: np.ndarray, envoi: float = -12.0, coupe: float = 120.0, retard: float = 0.0) -> np.ndarray:
    """Ajoute la réverbération d'un vrai lieu, enregistrée sur place. `envoi` : niveau de la salle par rapport au son sec, en dB."""
    r = np.asarray(reponse, np.float64)
    r = r / np.sqrt((r ** 2).sum(0).mean() + 1e-20)
    y = np.stack([oaconvolve(x[:, c], r[:, c]) for c in (0, 1)], 1)
    y = filtrer(y, filtre('haut', coupe)) * float(db(envoi))
    k = int(retard * SR)
    z = np.zeros((k + len(y), 2))
    z[k:] = y
    z[:len(x)] += x
    return z


@lru_cache(maxsize=8)
def chapelle(place: str = 'S3-Do_R12') -> np.ndarray:
    """L'écho d'une vraie chapelle gothique, mesuré sur place (banque « chapelle », CC BY 4.0, crédit obligatoire).

    S1-Do_R1 : une voix proche. S1-Do_R19 : la nef vue du bas-côté. S3-… : un chœur en tribune, l'écho domine.
    """
    import soundfile as sf
    x, sr = sf.read(banques() / 'chapelle' / f'{place}.wav', always_2d=True)
    w, devant, cote = x[:, 0], x[:, 1], x[:, 2]                      # quatre canaux mesurés au même point (W, X, Y, Z)
    y = np.stack([0.707 * w + 0.5 * (0.574 * devant + 0.819 * cote), 0.707 * w + 0.5 * (0.574 * devant - 0.819 * cote)], 1)
    y = reechantillonner(y, sr)
    e = np.abs(y).max(1)
    a = max(0, int(np.argmax(e > 0.08 * e.max())) - 48)              # sans le temps de vol
    y = y[a:a + int(6.0 * SR)]
    y[-SR:] *= fondu(SR)[::-1][:, None]
    return y


class Scene:
    """Une scène sonore de durée fixe."""

    def __init__(self, nom: str, titre: str, duree: float, *, traine: float = 3.0):
        self.nom, self.titre, self.duree = nom, titre, duree
        self.n = int((duree + traine) * SR)
        self.bus: dict[str, np.ndarray] = {}
        self.sources: list[dict] = []     # ce qui a servi, pour le critique
        self.banques: set[str] = set()    # d'où viennent les instruments et les salles mesurées
        self._marque = droits.marque()

    def _bus(self, nom: str) -> np.ndarray:
        return self.bus.setdefault(nom, np.zeros((self.n, 2)))

    def poser(self, bus: str, x: np.ndarray, t: float, niveau: float | None = None, *, place: tuple[float, float] | None = None, salle: str = 'vallee',
              envoi: float = 0.0, sec: float = 0.0, largeur: float = 1.0, egal: tuple = (), gestes: tuple | None = None,
              fondus: tuple[float, float] = (0.01, 0.2), reponse: np.ndarray | None = None, note: str = '') -> 'Scene':
        """Pose un son à l'instant `t`. `niveau` : sonie de son passage le plus fort. `gestes` : points (seconde dans le son, dB)."""
        x = np.asarray(x, np.float64)
        x = np.stack([x, x], 1) if x.ndim == 1 else x.copy()
        if egal:
            x = filtrer(x, *[filtre(g, f, q, gain) for g, f, q, gain in egal])
        a, b = (min(int(v * SR), len(x) // 2) for v in fondus)
        if a:
            x[:a] *= fondu(a)[:, None]
        if b:
            x[-b:] *= fondu(b)[::-1][:, None]
        if place is not None:
            x = placer(x, salle, place, envoi, sec, largeur)
        if reponse is not None:
            x = convoluer(x, reponse, envoi)
        if niveau is not None:
            x *= float(db(niveau - fort(x)))
        if gestes:
            x *= db(courbe(gestes, np.arange(len(x)) / SR))[:, None]
        y, i = self._bus(bus), int(t * SR)
        if i < 0:
            x, i = x[-i:], 0
        k = min(len(x), self.n - i)
        if k > 0:
            y[i:i + k] += x[:k]
        self.sources.append({'bus': bus, 't': round(t, 2), 'duree': round(len(x) / SR, 2), 'niveau': niveau, 'note': note})
        return self

    def prise(self, bus: str, nom: str, t: float, niveau: float, *, depuis: float = 0.0, duree: float | None = None, vitesse: float = 1.0, **k) -> 'Scene':
        """Pose un vrai enregistrement."""
        return self.poser(bus, charger(nom, depuis, duree, vitesse), t, niveau, note=k.pop('note', '') or f'{nom} ({depuis:g} s, vitesse {vitesse:g})', **k)

    def musique(self, m: Morceau, t: float = 0.0, niveau: float = -18.0, *, processus: int | None = 2, gains: dict[str, float] | None = None) -> dict:
        """Rend une partition, règle ses pupitres, et pose chaque couche dans son bus « musique.couche ». Rend gains et audibilité."""
        rendues = pistes(m, processus)
        self.banques |= droits.des_instruments(p.jeu.instrument for p in m.pupitres)
        g, audible = regler(m, rendues)
        g = {k: v + (gains or {}).get(k, 0.0) for k, v in g.items()}
        couches = additionner(m, rendues, g)
        total = sum(couches.values())
        k = float(db(niveau - sonie(total)))
        for nom, y in couches.items():
            x, i = y * k, int((t - (0.0 if m.boucle else AVANT)) * SR)
            if i < 0:
                x, i = x[-i:], 0
            q = min(len(x), self.n - i)
            self._bus(f'musique.{nom}')[i:i + q] += x[:q]
        self.sources.append({'bus': 'musique', 't': t, 'duree': round(m.duree, 2), 'niveau': niveau, 'note': m.titre})
        return {'gains': g, 'audible': audible}

    def credits(self) -> list[dict]:
        """Qui remercier pour ce qu'on entend ici. Échoue si un son n'a pas de fiche de droits."""
        return droits.credits(self.banques | set(droits.ouverts(self._marque)))

    def geste(self, bus: str, *points: tuple[float, float]) -> 'Scene':
        """La main sur le fader d'un bus (ou de tous ceux qui commencent par ce nom) : points (seconde, dB)."""
        g = db(courbe(points, np.arange(self.n) / SR))[:, None]
        for k in self.bus:
            if k == bus or k.startswith(bus + '.'):
                self.bus[k] = self.bus[k] * g
        return self

    def resonner(self, bus: str, place: str = 'S3-Do_R12', envoi: float = -6.0, coupe: float = 140.0) -> 'Scene':
        """Met un bus dans l'écho mesuré de la chapelle, en plus de sa propre salle."""
        self.bus[bus] = convoluer(self.bus[bus], chapelle(place), envoi, coupe)[:self.n]
        self.banques.add('chapelle')
        self.sources.append({'bus': bus, 't': 0.0, 'duree': round(self.n / SR, 2), 'niveau': envoi, 'note': 'réverbération mesurée, chapelle Saint-Nicolas (Zerwas et Kayku, CC BY 4.0)'})
        return self

    def ceder(self, bus: str, devant: str, profondeur: float = 4.0, seuil: float = -30.0) -> 'Scene':
        """`bus` baisse un peu quand `devant` parle, puis revient : on entend toujours ce qui compte."""
        cle = sum(v for k, v in self.bus.items() if k == devant or k.startswith(devant + '.'))
        s = sonie_courte(cle, SR, 0.4, 0.05)
        r = np.clip((s - seuil) / 10, 0, 1) * -profondeur
        k = np.hanning(21)
        r = np.convolve(np.pad(r, 10, mode='edge'), k / k.sum(), 'valid')
        g = db(np.interp(np.arange(self.n) / SR, np.arange(len(r)) * 0.05 + 0.2, r))[:, None]
        for q in self.bus:
            if q == bus or q.startswith(bus + '.'):
                self.bus[q] = self.bus[q] * g
        return self

    def somme(self, *bus: str) -> np.ndarray:
        """Le mélange des bus nommés (tous si rien n'est nommé)."""
        choisis = [v for k, v in self.bus.items() if not bus or any(k == b or k.startswith(b + '.') for b in bus)]
        return np.sum(choisis, axis=0) if choisis else np.zeros((self.n, 2))

    def maitriser(self, cible: float = -16.0, plafond: float = -1.0, *, naissance: float = 0.15, extinction: float = 3.0, force: float = 0.45) -> tuple[list, np.ndarray]:
        """Le dernier réglage, calculé une fois sur l'ensemble : les filtres, puis un gain par échantillon (fondus, colle légère, crête tenue)."""
        x = self.somme()
        graves = filtre('haut', 24, 0.7)
        cellules = [graves, *cellules_spectre(filtrer(x, graves), force, 3.0)]
        y = filtrer(x, *cellules)
        g = np.ones(len(y))
        a, b = int(naissance * SR), int(extinction * SR)
        g[:a] *= fondu(a)
        g[-b:] *= fondu(b)[::-1]
        g *= float(db(cible - sonie(y * g[:, None])))
        g *= gain_compresseur(y * g[:, None], -15.0, 1.4, 0.040, 0.35, 10.0)
        for _ in range(3):
            g *= float(db(cible - sonie(y * g[:, None])))
            g *= gain_limiteur(y * g[:, None], plafond)
            if abs(sonie(y * g[:, None]) - cible) < 0.15:
                break
        return cellules, g

    def finir(self, cible: float = -16.0, plafond: float = -1.0, **k) -> np.ndarray:
        """Version d'écoute : équilibre général, colle très légère, sonie visée, crête tenue."""
        cellules, g = self.maitriser(cible, plafond, **k)
        return filtrer(self.somme(), *cellules) * g[:, None]

    def couches(self, groupes: dict[str, tuple[str, ...]], cible: float = -16.0, plafond: float = -1.0, **k) -> dict[str, np.ndarray]:
        """La même version, en couches pour le jeu : chacune reçoit les mêmes filtres et le même gain, donc leur somme est la version d'écoute."""
        ranges = [b for noms in groupes.values() for b in noms]
        if sorted(ranges) != sorted(self.bus):
            raise ValueError(f'{self.nom} : bus oubliés ou rangés deux fois : {sorted(set(ranges) ^ set(self.bus))}')
        cellules, g = self.maitriser(cible, plafond, **k)
        with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as bassin:
            filtrees = bassin.map(lambda noms: filtrer(np.sum([self.bus[b] for b in noms], axis=0), *cellules) * g[:, None], groupes.values())
        return dict(zip(groupes, filtrees))

    def rapport(self, y: np.ndarray | None = None) -> dict:
        """Mesures de l'ensemble et sonie de chaque bus, seconde par tranche de cinq secondes."""
        x = self.somme() if y is None else y
        pas = 5
        c = sonie_courte(x, SR, 3.0, 0.5)
        r = rapport(x)
        r['bus_lufs'] = {k: round(sonie(v), 1) for k, v in self.bus.items()}
        r['courbe_lufs'] = [round(float(v), 1) for v in c[::pas * 2]]
        return r
