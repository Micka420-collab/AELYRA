"""La ligne : une vraie voix, ou un vrai archet, enregistrés sur quelques notes, qui chantent n'importe quelle phrase.

Un échantillonneur rejoue des notes l'une après l'autre : on entend les coutures. Ici la phrase entière est tissée d'un
seul fil, période après période (méthode PSOLA). Chaque période vient de l'enregistrement, donc le timbre, les formants
et le grain restent ceux de la personne ; seuls la hauteur, le vibrato, la nuance et la voyelle suivent la partition.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path

import numpy as np
from scipy.signal import butter, hilbert, sosfiltfilt

from .base import SR, bruit_lent, courbe, db, filtre, filtrer, fondu, frequence, hasard, njit, passe_bas_variable, reechantillonner
from .instruments import banques, efficace
from .jeu import NIVEAU, Jeu, Note
from .manieres import FEMMES, HOMMES, MANIERES, Maniere

PAS = 48   # un point de commande par milliseconde


# -- Les enregistrements ------------------------------------------------------------------------

@dataclass(frozen=True)
class Tenue:
    """Une note tenue enregistrée, découpée en périodes."""
    son: np.ndarray        # mono, à niveau constant
    marques: np.ndarray    # position de chaque période, en échantillons fractionnaires
    periodes: np.ndarray   # durée de chaque période
    hauteur: float
    debut: int             # première et dernière période du cœur de la note
    fin: int


def _periodes(x: np.ndarray, f0: float) -> tuple[np.ndarray, np.ndarray]:
    """Suit la phase du fondamental : un point par tour, au centième d'échantillon près."""
    sos = butter(3, [0.62 * f0, 1.45 * f0], 'bandpass', fs=SR, output='sos')
    phase = np.unwrap(np.angle(hilbert(sosfiltfilt(sos, x))))
    phase = np.maximum.accumulate(phase)
    k = np.arange(np.ceil(phase[0] / (2 * np.pi)) + 1, np.floor(phase[-1] / (2 * np.pi)) - 1)
    m = np.interp(2 * np.pi * k, phase, np.arange(len(x)))
    # La fenêtre se pose là où la période a le plus d'énergie : le découpage ne coupe jamais une attaque de glotte.
    t = SR / f0
    e = np.convolve(x ** 2, np.hanning(max(5, int(t / 4)) | 1), 'same')
    decalages = np.arange(0, 1, 1 / 24) * t
    force = [np.interp(m[4:-4] + d, np.arange(len(x)), e).mean() for d in decalages]
    m = m + decalages[int(np.argmax(force))]
    return m, np.gradient(m)


def preparer_tenue(x: np.ndarray, hauteur: float, coeur: tuple[float, float] = (0.45, 0.35)) -> Tenue:
    """`coeur` : secondes laissées de côté au début et à la fin, le temps que le son se pose."""
    x = np.asarray(x, np.float64)
    f0 = float(frequence(hauteur))
    m, p = _periodes(x, f0)
    # Le niveau est rendu constant : la nuance appartient à la partition.
    n = int(4 * SR / f0) | 1
    env = np.sqrt(np.convolve(x ** 2, np.hanning(n) / np.hanning(n).sum(), 'same')) + 1e-6
    env = np.maximum(env, np.percentile(env, 60) * 0.2)
    y = x / env
    a, b = int(np.searchsorted(m, coeur[0] * SR)), int(np.searchsorted(m, len(x) - coeur[1] * SR))
    if b - a < 40:
        a, b = int(len(m) * 0.2), int(len(m) * 0.85)
    # Les périodes mal suivies (respiration, raclement) sont écartées.
    ref = float(np.median(p[a:b]))
    while a < b - 40 and abs(p[a] / ref - 1) > 0.04:
        a += 1
    while b > a + 40 and abs(p[b - 1] / ref - 1) > 0.04:
        b -= 1
    y = y / efficace(np.stack([y, y], 1)[int(m[a]):int(m[b - 1])], SR)
    return Tenue(np.pad(y, 8192).astype(np.float32), m + 8192, p, hauteur, a, b - 1)


@dataclass(frozen=True)
class Interprete:
    """Une personne : ses notes tenues, par couleur (voyelle pour une voix, archet doux ou appuyé pour une corde)."""
    nom: str
    couleurs: dict[str, tuple[Tenue, ...]]


PREPARATION = 1   # à augmenter quand `preparer_tenue` change : les notes déjà préparées sont alors refaites


def _tenue(base: Path, e: dict) -> Tenue:
    """Une ligne de tenues.json, préparée une fois pour toutes dans `<famille>/.pretes/`."""
    import soundfile as sf
    source = base / e['fichier']
    etat = source.stat()
    cle = hashlib.sha256(json.dumps([PREPARATION, SR, etat.st_size, e], sort_keys=True).encode()).hexdigest()[:24]
    prete = base / '.pretes' / f'{cle}.npz'
    if prete.is_file():
        with np.load(prete) as z:
            return Tenue(z['son'], z['marques'], z['periodes'], float(z['hauteur']), int(z['debut']), int(z['fin']))
    x, sr = sf.read(source, always_2d=True)
    x = reechantillonner(x.mean(1), sr)
    if 'extrait_s' in e and e.get('couper'):
        x = x[int(e['extrait_s'][0] * SR):int(e['extrait_s'][1] * SR)]
    t = preparer_tenue(x, float(e['midi']), tuple(e.get('coeur', (0.45, 0.35))))
    prete.parent.mkdir(exist_ok=True)
    provisoire = prete.with_name(f'{cle}.{os.getpid()}.tmp.npz')
    np.savez(provisoire, son=t.son, marques=t.marques, periodes=t.periodes, hauteur=t.hauteur, debut=t.debut, fin=t.fin)
    provisoire.replace(prete)
    return t


@lru_cache(maxsize=None)
def interpretes(famille: str, couleurs: tuple[str, ...] = (), noms: tuple[str, ...] = ()) -> tuple[Interprete, ...]:
    """Lit `<banques>/<famille>/tenues.json` : une ligne par note {fichier, qui, couleur, midi}. Ne charge que ce qui est demandé."""
    base = banques() / famille
    qui: dict[str, dict[str, list[Tenue]]] = {}
    for e in json.loads((base / 'tenues.json').read_text(encoding='utf-8')):
        if (not couleurs or e['couleur'] in couleurs) and (not noms or e['qui'] in noms):
            qui.setdefault(e['qui'], {}).setdefault(e['couleur'], []).append(_tenue(base, e))
    return tuple(Interprete(n, {c: tuple(sorted(t, key=lambda r: r.hauteur)) for c, t in v.items()}) for n, v in sorted(qui.items()))


# -- Le tissage ---------------------------------------------------------------------------------

@njit(cache=True, nogil=True, fastmath=True)
def _tisser(y, debut, fin, periode, gain, poids, src, m_pos, m_per, r_a, r_b, taille, sauts, pos, sens):
    """Pose une période après l'autre. `poids` (commande, région) : la part de chaque enregistrement."""
    p = debut
    k = 0
    n_ctrl = periode.shape[0]
    n_reg = poids.shape[1]
    total = y.shape[0]
    while p < fin:
        c = p / 48.0
        i = int(c)
        if i >= n_ctrl - 1:
            break
        u = c - i
        T = periode[i] * (1 - u) + periode[i + 1] * u
        g = gain[i] * (1 - u) + gain[i + 1] * u
        saut = sauts[k % sauts.shape[0]]
        for r in range(n_reg):
            w = poids[i, r] * (1 - u) + poids[i + 1, r] * u
            if w > 0.002 and g > 1e-6:
                j = int(pos[r])
                q = m_pos[j]
                Ta = m_per[j]
                W = Ta / taille
                a = g * w * np.sqrt(T / Ta)
                n0 = int(np.ceil(p - W))
                n1 = int(np.floor(p + W))
                if n0 < 0:
                    n0 = 0
                if n1 > total - 1:
                    n1 = total - 1
                for n in range(n0, n1 + 1):
                    d = n - p
                    s = q + d * taille
                    e = int(np.floor(s))
                    f = s - e
                    x0 = src[e - 1]
                    x1 = src[e]
                    x2 = src[e + 1]
                    x3 = src[e + 2]
                    v = x1 + 0.5 * f * ((x2 - x0) + f * ((2 * x0 - 5 * x1 + 4 * x2 - x3) + f * (3 * x1 - x0 - 3 * x2 + x3)))
                    y[n] += a * 0.5 * (1.0 + np.cos(np.pi * d / W)) * v
                # On avance dans l'enregistrement à sa vitesse naturelle, en faisant demi-tour au bout.
                pos[r] += sens[r] * (T / Ta + saut)
                if pos[r] >= r_b[r]:
                    pos[r] = 2 * r_b[r] - pos[r] - 1
                    sens[r] = -1.0
                if pos[r] <= r_a[r]:
                    pos[r] = 2 * r_a[r] - pos[r] + 1
                    sens[r] = 1.0
                if pos[r] < r_a[r] or pos[r] > r_b[r]:
                    pos[r] = 0.5 * (r_a[r] + r_b[r])
        k += 1
        p += T
    return p


def fils(notes: list[Note]) -> list[list[Note]]:
    """Sépare un pupitre en voix : chaque note suit celle dont elle vient, ou ouvre un nouveau fil."""
    ouverts: list[list[Note]] = []
    for n in sorted(notes, key=lambda n: (n.debut, n.hauteur)):
        libres = [f for f in ouverts if f[-1].debut + f[-1].duree <= n.debut + 0.03]
        suite = [f for f in libres if n.liee and n.depuis is not None and abs(f[-1].hauteur - n.depuis) < 0.1 and n.debut - f[-1].debut - f[-1].duree < 0.06]
        if not suite:
            suite = sorted((f for f in libres), key=lambda f: abs(f[-1].hauteur - n.hauteur))[:1]
        if suite:
            suite[0].append(n)
        else:
            ouverts.append([n])
    return ouverts


def _adoucir(x: np.ndarray, ms: float) -> np.ndarray:
    k = np.hanning(int(ms) | 1)
    return np.convolve(np.pad(x, len(k) // 2, mode='edge'), k / k.sum(), 'valid')


def _commandes(fil: list[Note], j: Jeu, m: Maniere, n_ctrl: int, rng: np.random.Generator) -> dict[str, np.ndarray]:
    """Hauteur, force et couleur de la ligne, milliseconde par milliseconde."""
    t = np.arange(n_ctrl) / 1000.0
    hauteur = np.full(n_ctrl, fil[0].hauteur + j.transposer)
    ecart = np.zeros(n_ctrl)
    nuance = np.zeros(n_ctrl)
    porte = np.zeros(n_ctrl)
    creux = np.zeros(n_ctrl)
    vib = np.zeros(n_ctrl)
    prof, vit, ret = m.vibrato
    retard = float(np.clip(rng.normal(0, j.placement), -0.03, 0.03))
    for i, n in enumerate(fil):
        a, b = n.debut + retard, n.debut + n.duree + retard
        h = n.hauteur + j.transposer
        avant = fil[i - 1] if i else None
        lie = bool(avant is not None and n.liee and n.debut - avant.debut - avant.duree < 0.06)
        apres = fil[i + 1] if i + 1 < len(fil) else None
        suivi = bool(apres is not None and apres.liee and apres.debut - n.debut - n.duree < 0.06)
        k = t >= a - 0.2
        if lie:
            saut = h - (avant.hauteur + j.transposer)
            d = float(np.clip((m.glisse[0] + m.glisse[1] * abs(saut)) * rng.uniform(0.8, 1.25), 0.03, 0.30))
            u = np.clip((t - (a - 0.55 * d)) / d, 0, 1)
            hauteur = np.where(t >= a - 0.55 * d, (h - saut) + saut * u * u * (3 - 2 * u), hauteur)
            z = np.maximum(t - a - 0.4 * d, 0)
            ecart += np.where(z > 0, np.sign(saut) * min(abs(saut), 7) * 1.7 * np.exp(-z / 0.07) * np.sin(z * 2 * np.pi * 4.2), 0)   # on dépasse un peu, puis on se pose
            creux += -1.6 * np.exp(-0.5 * ((t - a) / 0.045) ** 2)
        else:
            hauteur = np.where(k, h, hauteur)
            ecart += np.where(t >= a - 0.05, m.prise * rng.uniform(0.6, 1.3) * np.exp(-np.maximum(t - a, 0) / 0.055), 0)
        corps = (t >= a - (0.0 if lie else 0.02)) & (t < b)
        u = np.clip((t - a) / max(n.duree, 1e-3), 0, 1)
        nuance = np.where(corps, n.nuance * courbe(n.forme, u), np.where(t >= b, 0.0 if not suivi else nuance, nuance))
        ouvre = np.ones(n_ctrl) if lie else np.clip((t - a + 0.02) / (0.05 if n.vif else m.attaque), 0, 1)
        ferme = np.where(t < b, 1.0, 0.0) if suivi else np.where(t < b, 1.0, np.clip(1 - (t - b) / m.relache, 0, 1))
        e = ouvre * ouvre * (3 - 2 * ouvre) * ferme * ferme * (t >= a - 0.02)
        porte = np.maximum(porte, e)
        if not suivi:   # la nuance reste celle de la fin de la note pendant qu'elle s'éteint
            nuance = np.where((t >= b) & (t < b + m.relache + 0.05), n.nuance * float(courbe(n.forme, np.array([1.0]))[0]), nuance)
        v = np.clip((t - a - ret * rng.uniform(0.8, 1.25)) / 0.55, 0, 1) * (t < b + m.relache)
        vib = np.where(t >= a, v * min(1.0, 0.55 + n.duree / 4), vib)
    phase = np.cumsum(vit * rng.uniform(0.94, 1.06) * (1 + 0.05 * bruit_lent(n_ctrl, 1.1, rng, 1000))) / 1000
    onde = np.sin(2 * np.pi * phase + rng.uniform(0, 6.28))
    ecart = ecart + prof * rng.uniform(0.8, 1.2) * _adoucir(vib, 120) * onde
    ecart = ecart + 4.5 * bruit_lent(n_ctrl, 0.9, rng, 1000) + 1.8 * bruit_lent(n_ctrl, 0.10, rng, 1000)
    nuance = np.clip(_adoucir(nuance, 70), 0.0, 1.0)
    force = db(-m.dynamique * (1 - nuance) + _adoucir(creux, 30) + 0.7 * _adoucir(vib, 120) * onde + 0.5 * bruit_lent(n_ctrl, 0.6, rng, 1000)) * porte
    return {'hauteur': hauteur, 'ecart': ecart, 'nuance': nuance, 'force': force}


def _un_fil(fil: list[Note], j: Jeu, m: Maniere, qui: Interprete, longueur: int, rng: np.random.Generator, stature: float, accord: float) -> np.ndarray:
    """Une personne chante un fil entier."""
    n_ctrl = longueur // PAS + 2
    c = _commandes(fil, j, m, n_ctrl, rng)
    regions, couleur_de = [], []
    for ic, nom in enumerate(m.couleurs):
        for r in qui.couleurs[nom]:
            regions.append(r)
            couleur_de.append(ic)
    # Pour chaque couleur, l'enregistrement dont la hauteur est la plus proche ; le passage de l'un à l'autre est fondu.
    poids = np.zeros((n_ctrl, len(regions)))
    if len(m.couleurs) == 2:
        bas, haut = m.ouverture or (0.35, 0.8)
        o = np.clip((c['nuance'] - bas) / (haut - bas), 0, 1)
        part = [1 - o, o]
    else:
        part = [np.ones(n_ctrl)]
    for ic in range(len(m.couleurs)):
        ks = [k for k in range(len(regions)) if couleur_de[k] == ic]
        hs = np.array([regions[k].hauteur for k in ks])
        choix = np.argmin(np.abs(c['hauteur'][:, None] - hs[None, :] - 0.25), axis=1)
        for q, k in enumerate(ks):
            poids[:, k] = _adoucir((choix == q).astype(float), 90) * part[ic]
    decal, marques, periodes, sons, ra, rb = 0, [], [], [], [], []
    base = 0
    for r in regions:
        sons.append(r.son)
        marques.append(r.marques + decal)
        periodes.append(r.periodes)
        ra.append(base + r.debut)
        rb.append(base + r.fin)
        decal += len(r.son)
        base += len(r.marques)
    ra, rb = np.array(ra, np.float64), np.array(rb, np.float64)
    f = frequence(c['hauteur'] + (c['ecart'] + accord) / 100.0)
    y = np.zeros(longueur)
    pos = ra + rng.random(len(ra)) * (rb - ra)
    sens = rng.choice(np.array([-1.0, 1.0]), len(ra))
    _tisser(y, max(0.0, (fil[0].debut - 0.1) * SR), float(longueur), SR / f, c['force'], poids, np.concatenate(sons).astype(np.float64), np.concatenate(marques),
            np.concatenate(periodes), ra, rb, float(np.exp(stature)), rng.normal(0, 0.18, 4096), pos, sens)
    # Doux, le timbre se ferme ; fort, il s'ouvre.
    t = np.arange(longueur)
    coupe = m.brillance[0] * (m.brillance[1] / m.brillance[0]) ** np.interp(t, np.arange(n_ctrl) * PAS, c['nuance'])
    y = passe_bas_variable(y, coupe)
    bas = float(frequence(min(n.hauteur for n in fil) + j.transposer)) * m.grave
    return filtrer(y, filtre('haut', bas), filtre('haut', bas))


def chanter(notes: list[Note], j: Jeu, longueur: float, cle: str) -> np.ndarray:
    """Rend un pupitre de lignes, en stéréo, sans salle. Même contrat que `jeu.jouer`."""
    m = MANIERES[j.instrument]
    reglages = {k: v for k, v in j.options.items() if k in Maniere.__dataclass_fields__}
    if reglages:
        m = replace(m, **reglages)
    if m.partage is not None:
        # Un chœur entier : deux pupitres, chacun avec ses gens et ses notes.
        n = int(longueur * SR)
        piste = np.zeros((n, 2))
        for nom, gens, part in (('femmes', FEMMES, [x for x in notes if x.hauteur + j.transposer >= m.partage]), ('hommes', HOMMES, [x for x in notes if x.hauteur + j.transposer < m.partage])):
            if part:
                piste += _pupitre(part, j, replace(m, qui=tuple(q for q in gens if q in m.qui), partage=None), longueur, f'{cle}/{nom}')
        return piste
    return _pupitre(notes, j, m, longueur, cle)


def _pupitre(notes: list[Note], j: Jeu, m: Maniere, longueur: float, cle: str) -> np.ndarray:
    tous = [i for i in interpretes(m.famille, m.couleurs, m.qui) if all(c in i.couleurs for c in m.couleurs)]
    if not tous:
        raise ValueError(f'{j.instrument} : aucun interprète pour {m.couleurs} dans {m.famille}')
    n = int(longueur * SR)
    piste = np.zeros((n, 2))
    if not notes:
        return piste
    effectif = m.effectif * j.effectif
    for rang, fil in enumerate(fils(notes)):
        a = max(0.0, fil[0].debut - 0.5)
        b = min(longueur, max(x.debut + x.duree for x in fil) + m.relache + 0.4)
        decale = [Note(x.debut - a, x.duree, x.hauteur, x.nuance, x.liee, x.forme, x.vif, x.depuis, x.options) for x in fil]
        for k in range(effectif):
            rng = hasard(cle, j.instrument, rang, k)
            qui = tous[k % len(tous)]
            stature = m.taille[0] + (0.0 if effectif == 1 else float(np.clip(rng.normal(0, m.taille[1]), -2 * m.taille[1], 2 * m.taille[1])))
            accord = float(rng.normal(0, 2.0 if effectif == 1 else max(j.justesse, 5.0)))
            jk = Jeu(j.instrument, placement=j.placement + (0.0 if effectif == 1 else 0.016), transposer=j.transposer)
            y = _un_fil(decale, jk, m, qui, int((b - a) * SR), rng, stature, accord)
            pan = np.pi / 4 if effectif == 1 else np.pi / 4 * (1 + m.largeur * (2 * ((k * 0.6180339887 + 0.31 * rang) % 1.0) - 1))
            i = int(a * SR)
            piste[i:i + len(y)] += y[:, None] * np.array([np.cos(pan), np.sin(pan)]) * 2 ** 0.5 / effectif ** 0.5
    if m.voile:
        piste = filtrer(piste, filtre('cloche', 2700, 0.7, -m.voile), filtre('plateau_haut', 4200, 0.7, -m.voile))
    return piste * NIVEAU * float(db(j.gain))


__all__ = ['MANIERES', 'Maniere', 'chanter', 'fils', 'interpretes', 'preparer_tenue']
