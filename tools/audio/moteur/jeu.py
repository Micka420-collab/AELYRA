"""Le jeu : transforme des notes écrites en sons, avec les gestes d'un musicien."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .base import SR, ajouter, bruit_lent, courbe, db, filtre, filtrer, fondu, hasard, lire, passe_bas_variable
from .instruments import Instrument, Region, efficace, instrument
from .synthese import CALCULES

NIVEAU = 0.10  # valeur efficace visée pour une note tenue, forte, avant place et mixage


@dataclass
class Note:
    debut: float            # secondes
    duree: float            # secondes
    hauteur: float          # note MIDI
    nuance: float           # 0 à 1
    liee: bool = False      # jouée sans réattaque depuis la précédente
    forme: tuple = ((0.0, 1.0), (1.0, 1.0))   # évolution de la nuance dans la note
    vif: bool = False       # attaque nette, pour les traits et les accents
    depuis: float | None = None   # hauteur d'où glisse une note liée
    options: dict = field(default_factory=dict)


@dataclass
class Jeu:
    """Façon de jouer d'un pupitre."""
    instrument: str
    effectif: int = 1             # copies décalées : épaisseur d'un pupitre
    justesse: float = 4.0         # dispersion en centièmes de demi-ton
    placement: float = 0.010      # dispersion en secondes
    vibrato: tuple[float, float, float] = (0.0, 5.2, 0.35)   # profondeur en centièmes, vitesse, retard
    transposer: float = 0.0
    gain: float = 0.0
    relache: float | None = None
    options: dict = field(default_factory=dict)


def _choisir(couche: list[Region], h: float, rng: np.random.Generator, reserve: int, ecart: int = 0) -> Region:
    """L'enregistrement le plus proche ; parfois son voisin, pour qu'une répétition ne soit pas une copie."""
    ordre = sorted(range(len(couche)), key=lambda i: (abs(couche[i].hauteur - h), i))
    proches = [i for i in ordre[:max(1, reserve) + ecart] if abs(couche[i].hauteur - h) < 5.5] or ordre[:1]
    if ecart and len(proches) > ecart:
        return couche[proches[ecart]]
    poids = np.array([1.0 / (1.0 + abs(couche[i].hauteur - h)) for i in proches])
    return couche[proches[int(rng.choice(len(proches), p=poids / poids.sum()))]]


def _positions(r: Region, vitesse: np.ndarray, depart: float) -> np.ndarray:
    p = depart + np.concatenate([[0.0], np.cumsum(vitesse[:-1])])
    if r.boucle:
        a, b = r.boucle
        p = np.where(p >= b, a + (p - a) % (b - a), p)
    return p


def _jouer_enregistre(i: Instrument, n: Note, j: Jeu, rng: np.random.Generator, copie: int) -> tuple[np.ndarray, float]:
    """Rend (son, avance) : l'avance place l'oreille sur le temps malgré la lenteur de l'attaque."""
    h = n.hauteur + j.transposer
    relache = j.relache if j.relache is not None else i.relache
    if i.tenu:
        duree = n.duree + relache * 2.2
    else:
        duree = min(n.duree + relache * 2.2, 14.0)
    d0 = n.nuance
    k = len(i.couches)
    ctrl = np.linspace(0, duree, max(8, int(duree * 100)))
    d = np.clip(d0 * courbe(n.forme, ctrl / max(n.duree, 1e-3)), 0.0, 1.0)
    rang = np.clip(d, 0, 1) * (k - 1)
    actives = [c for c in range(k) if np.any(np.abs(rang - c) < 1)]
    if i.reserve == 1 and len(actives) > 1:  # un seul musicien : pas deux enregistrements à la fois
        actives = [int(round(float(np.median(rang))))]
    ecart_c = rng.normal(0, j.justesse) + (0 if j.effectif == 1 else 2.5 * (copie - (j.effectif - 1) / 2))
    m = int(duree * SR)
    t = np.arange(m) / SR
    cents = np.full(m, ecart_c)
    if i.tenu:
        cents = cents + 2.0 * bruit_lent(m, 0.7, rng)
    prof, vit, ret = j.vibrato
    if prof and i.tenu:
        cents = cents + prof * np.clip((t - ret) / 0.5, 0, 1) * np.sin(2 * np.pi * (vit * t + 0.05 * bruit_lent(m, 0.8, rng)) + rng.uniform(0, 1))
    if n.liee and n.depuis is not None:
        cents = cents + np.clip(n.depuis - n.hauteur, -5, 5) * 100 * 0.6 * np.exp(-t / 0.022)
    total = np.zeros((m, 2))
    avance = 0.0
    for c in actives:
        r = _choisir(i.couches[c], h, rng, i.reserve, ecart=min(copie, 2) if j.effectif > 1 else 0)
        base = 2 ** ((h - r.hauteur) / 12) * r.sr / SR
        depart = 0.0
        if i.tenu:
            if n.liee:
                depart = (r.attaque + 0.16 + 0.10 * rng.random()) * r.sr
            elif n.vif:
                depart = max(0.0, r.attaque - 0.030) * r.sr
            else:
                depart = max(0.0, r.attaque - 0.16) * r.sr
            avance = max(avance, 0.045 if n.liee else min(r.attaque, 0.030 if n.vif else 0.16) * 0.8)
        else:
            avance = max(avance, min(r.attaque, 0.05))
        limite = (r.boucle[1] if r.boucle else len(r.son)) - 2
        depart = min(depart, 0.5 * limite)
        vitesse = base * 2 ** (cents / 1200)
        p = _positions(r, vitesse, depart)
        x = lire(r.son, p, base)
        poids = np.clip(1 - np.abs(rang - c), 0, 1) if len(actives) > 1 else np.ones_like(rang)
        poids = np.sin(poids * np.pi / 2)
        total += x * (np.interp(t, ctrl, poids) * NIVEAU / r.niveau)[:, None]
    # Le gain suit la nuance ; les enregistrements, ramenés au même niveau, n'apportent que le timbre.
    total *= db(np.interp(t, ctrl, -i.dynamique * (1 - d)))[:, None]
    if i.brillance:
        # Doux, le timbre se ferme ; fort, il s'ouvre. La coupure suit aussi la hauteur jouée.
        f = 440 * 2 ** ((h - 69) / 12)
        haute = np.clip(max(4200.0, f * 10.0) * 2 ** (i.brillance * 2.4 * np.interp(t, ctrl, d)), 800, 21000)
        total = passe_bas_variable(total, haute)
    if i.tenu:  # sous la note il n'y a que le bruit de la salle d'enregistrement
        total = filtrer(total, filtre('haut', 0.62 * 440 * 2 ** ((h - 69) / 12)))
    # Attaque et extinction.
    e = np.ones(m)
    q = int((0.075 if n.liee else 0.004 if (n.vif or not i.tenu) else 0.030) * SR)
    e[:q] = fondu(q)
    fin = int(n.duree * SR)
    if fin < m:
        e[fin:] *= np.exp(-(np.arange(m - fin) / SR) / (relache * 0.42))
    z = min(m, int(0.02 * SR))
    e[-z:] *= fondu(z)[::-1]
    return total * e[:, None], avance


def jouer(notes: list[Note], j: Jeu, longueur: float, cle: str) -> np.ndarray:
    """Rend un pupitre complet, stéréo, sans salle. `cle` fixe le hasard."""
    piste = np.zeros((int(longueur * SR), 2))
    calcule = CALCULES.get(j.instrument)
    i = None if calcule else instrument(j.instrument)
    for rang, n in enumerate(notes):
        for copie in range(j.effectif):
            rng = hasard(cle, j.instrument, rang, copie, round(n.debut, 4), n.hauteur)
            dt = rng.normal(0, j.placement) + (0 if j.effectif == 1 else rng.uniform(0, 0.012) * copie)
            if n.liee:
                dt *= 0.4
            if calcule:
                f, reglages, _, dynamique = calcule
                nuance = float(np.clip(n.nuance, 0.02, 1))
                x = f(n.hauteur + j.transposer + rng.normal(0, j.justesse) / 100, n.duree, nuance, rng, **{**reglages, **j.options, **n.options})
                # Même règle que pour les enregistrements : la nuance fixe le niveau, le calcul ne donne que le timbre.
                x = x * (NIVEAU * float(db(-dynamique * (1 - nuance))) / efficace(x, SR, 0.35))
                if n.forme != Note.forme:
                    u = np.arange(len(x)) / SR / max(n.duree, 1e-3)
                    x = x * db(-20 * (1 - courbe(n.forme, u)))[:, None]
                avance = 0.0
            else:
                x, avance = _jouer_enregistre(i, n, j, rng, copie)
            ajouter(piste, x / j.effectif ** 0.5, int(round((n.debut + dt - avance) * SR)))
    return piste * float(db(j.gain))
