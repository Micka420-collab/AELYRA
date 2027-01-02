"""La ligne qui danse : le même tissage que `ligne.py`, mais chaque note a son coup de langue ou son coup d'archet.

`ligne.py` chante : tout s'y enchaîne, un air vif y deviendrait flou. Ici la note suivante commence à l'heure, le son
s'ouvre et se ferme entre deux coups, les doigts changent de note en quelques millièmes de seconde, et l'attaque a un grain.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .base import SR, bruit_lent, courbe, db, filtre, filtrer, frequence, hasard, passe_bas_variable
from .jeu import NIVEAU, Jeu, Note
from .ligne import PAS, Interprete, _adoucir, _tisser, fils, interpretes
from .manieres import MANIERES, Articulee


def _heures(fil: list[Note], placement: float, rng: np.random.Generator) -> list[tuple[float, float, bool, bool]]:
    """(début, fin, enchaînée à la précédente, enchaînée à la suivante), avec les petits écarts d'une vraie main."""
    debuts = []
    for n in fil:
        debuts.append(n.debut + float(np.clip(rng.normal(0, placement), -0.014, 0.014)) * (0.5 if n.liee else 1.0))
    sortie = []
    for i, n in enumerate(fil):
        suit = i + 1 < len(fil) and fil[i + 1].debut - n.debut - n.duree < 0.05
        vient = i > 0 and n.debut - fil[i - 1].debut - fil[i - 1].duree < 0.05
        fin = debuts[i + 1] if suit else debuts[i] + n.duree
        sortie.append((debuts[i], max(fin, debuts[i] + 0.02), vient, suit))
    return sortie


def _commandes(fil: list[Note], j: Jeu, m: Articulee, n_ctrl: int, rng: np.random.Generator) -> dict[str, np.ndarray]:
    """Hauteur, force, éclat de la ligne, millième par millième, et l'heure de chaque attaque."""
    t = np.arange(n_ctrl) / 1000.0
    hauteur = np.full(n_ctrl, float(fil[0].hauteur + j.transposer))
    ecart, nuance, porte, vib, eclat = (np.zeros(n_ctrl) for _ in range(5))
    heures = _heures(fil, j.placement, rng)
    attaques: list[tuple[float, float]] = []      # (heure, nuance) des notes qui ont un coup de langue ou d'archet
    bas = float(db(m.fond))
    prof, _, ret = m.vibrato
    for i, n in enumerate(fil):
        a, b, vient, suit = heures[i]
        h = n.hauteur + j.transposer
        lie = vient and n.liee
        detache_apres = suit and not fil[i + 1].liee
        z = slice(max(0, int((a - 0.12) * 1000)), min(n_ctrl, int((b + m.relache + 0.15) * 1000)))
        s = t[z]
        # La hauteur : un doigt qui tombe, ou un archet qui repart pendant le creux.
        if lie:
            d = m.doigt[0] + m.doigt[1] * abs(h - (fil[i - 1].hauteur + j.transposer))
            u = np.clip((s - a) / d + 0.5, 0, 1)
            h0 = fil[i - 1].hauteur + j.transposer
            k = int(z.start)
            hauteur[k:] = h
            hauteur[z] = h0 + (h - h0) * u * u * (3 - 2 * u)
        else:
            hauteur[max(0, int((a - 0.35 * m.detache) * 1000)) if vient else z.start:] = h
            ecart[z] += np.where(s >= a - 0.01, m.prise * rng.uniform(0.5, 1.4) * np.exp(-np.maximum(s - a, 0) / 0.030), 0)
        ecart[z] += np.where((s >= a) & (s < b), rng.normal(0, m.justesse) * (1 - 0.6 * min(1.0, n.duree)), 0)
        if 'chute' in n.options:   # (centièmes, secondes) : le souffle manque, la note s'affaisse avant de se taire
            cents, temps = n.options['chute']
            ecart[z] -= cents * np.clip((s - b + temps) / temps, 0, 1.15) ** 2
        # Le souffle ou l'archet : la nuance de la partition, et un accent qui s'ouvre puis retombe.
        u = np.clip((s - a) / max(b - a, 1e-3), 0, 1)
        corps = (s >= a - 0.02) & (s < b)
        nuance[z] = np.where(corps, n.nuance * courbe(n.forme, u), nuance[z])
        if not suit:
            nuance[z] = np.where(s >= b, n.nuance * float(courbe(n.forme, np.array([1.0]))[0]), nuance[z])
        # La porte : elle se ferme juste avant une note détachée, jamais avant une note liée.
        if lie:
            e = np.where(s >= a, 1.0, 0.0)
        else:
            dur = m.coup if (n.vif or vient) else m.attaque
            o = np.clip((s - a + 0.3 * dur) / dur, 0, 1)
            e = (bas if vient else 0.0) + (1 - (bas if vient else 0.0)) * o * o * (3 - 2 * o)
            e = np.where(s >= a - (0.3 * dur if not vient else 0.0), e, 0.0)
            attaques.append((a, n.nuance * (1.0 if n.vif else 0.75)))
            eclat[z] += np.where(s >= a, (1.0 if n.vif else 0.55) * np.exp(-np.maximum(s - a, 0) / 0.045), 0)
        if detache_apres:
            f = np.clip((b - s) / m.detache, 0, 1)
            e = e * (bas + (1 - bas) * f * f * (3 - 2 * f))
        elif not suit:
            r = np.clip((s - b) / m.relache, 0, 1)
            e = e * (1 - r * r * (3 - 2 * r)) if m.relache else np.where(s < b, e, 0.0)
        e = np.where(s < b, e, 0.0) if suit else e
        porte[z] = np.maximum(porte[z], e)
        if b - a > 0.28:
            vib[z] = np.maximum(vib[z], np.clip((s - a - ret * rng.uniform(0.85, 1.2)) / 0.35, 0, 1) * (s < b + m.relache) * min(1.0, 0.35 + (b - a) / 1.6))
    vit = m.vibrato[1]
    phase = np.cumsum(vit * rng.uniform(0.95, 1.05) * (1 + 0.05 * bruit_lent(n_ctrl, 1.1, rng, 1000))) / 1000
    onde = np.sin(2 * np.pi * phase + rng.uniform(0, 6.28))
    v = _adoucir(vib, 60)
    ecart = _adoucir(ecart, 8) + prof * rng.uniform(0.85, 1.15) * v * onde + 3.0 * bruit_lent(n_ctrl, 0.9, rng, 1000)
    nuance = np.clip(_adoucir(nuance, 20), 0.0, 1.0)
    force = db(-m.dynamique * (1 - nuance) + 1.5 * eclat + m.souffle * v * onde + 0.5 * bruit_lent(n_ctrl, 0.7, rng, 1000)) * _adoucir(porte, 5)
    return {'hauteur': hauteur, 'ecart': ecart, 'nuance': nuance, 'force': force, 'eclat': eclat, 'attaques': attaques}


def _grain(attaques: list[tuple[float, float]], m: Articulee, hauteur: np.ndarray, n: int, rng: np.random.Generator) -> np.ndarray:
    """Le crin qui accroche, l'air qui siffle au bord du trou : un souffle très bref au début de chaque coup."""
    niveau, duree, rang = m.grain
    y = np.zeros(n)
    k = int(3.5 * duree * SR)
    u = np.arange(k) / SR
    for a, force in attaques:
        i = int((a - 0.2 * duree) * SR)
        if i < 0 or i + k > n:
            continue
        f = float(np.clip(frequence(hauteur[min(len(hauteur) - 1, int(a * 1000) + 5)]) * rang, 700, 7000))
        b = filtrer(np.repeat(rng.standard_normal(k)[:, None], 2, 1), filtre('bande', f, 0.9))[:, 0]
        b *= np.clip(u / (0.25 * duree), 0, 1) * np.exp(-np.maximum(u - 0.25 * duree, 0) / (0.5 * duree))
        y[i:i + k] += b / (np.sqrt((b ** 2).max()) + 1e-9) * float(db(niveau - m.dynamique * 0.7 * (1 - force)))
    return y


def _un_fil(fil: list[Note], j: Jeu, m: Articulee, qui: Interprete, longueur: int, rng: np.random.Generator, stature: float, accord: float) -> np.ndarray:
    """Une personne joue un fil entier."""
    n_ctrl = longueur // PAS + 2
    c = _commandes(fil, j, m, n_ctrl, rng)
    regions = [(r, ic) for ic, nom in enumerate(m.couleurs) for r in qui.couleurs[nom]]
    if len(m.couleurs) == 2:
        bas, haut = m.ouverture or (0.35, 0.8)
        o = np.clip((c['nuance'] + 0.12 * c['eclat'] - bas) / (haut - bas), 0, 1)
        part = [1 - o, o]
    else:
        part = [np.ones(n_ctrl)]
    poids = np.zeros((n_ctrl, len(regions)))
    for ic in range(len(m.couleurs)):
        ks = [k for k, (_, q) in enumerate(regions) if q == ic]
        hs = np.array([regions[k][0].hauteur for k in ks])
        # Une note deux fois jouée prend parfois l'enregistrement voisin : deux coups d'archet ne sont jamais jumeaux.
        choix = np.argmin(np.abs(c['hauteur'][:, None] - hs[None, :] - 0.2), axis=1)
        for q, k in enumerate(ks):
            poids[:, k] = _adoucir((choix == q).astype(float), 16) * part[ic]
    decal = base = 0
    marques, ra, rb = [], [], []
    for r, _ in regions:
        marques.append(r.marques + decal)
        ra.append(base + r.debut)
        rb.append(base + r.fin)
        decal += len(r.son)
        base += len(r.marques)
    ra, rb = np.array(ra, np.float64), np.array(rb, np.float64)
    y = np.zeros(longueur)
    _tisser(y, max(0.0, (fil[0].debut - 0.1) * SR), float(longueur), SR / frequence(c['hauteur'] + (c['ecart'] + accord) / 100.0), c['force'], poids,
            np.concatenate([r.son for r, _ in regions]).astype(np.float64), np.concatenate(marques), np.concatenate([r.periodes for r, _ in regions]),
            ra, rb, float(np.exp(stature)), rng.normal(0, 0.18, 4096), ra + rng.random(len(ra)) * (rb - ra), rng.choice(np.array([-1.0, 1.0]), len(ra)))
    t = np.arange(longueur)
    vif = np.interp(t, np.arange(n_ctrl) * PAS, np.clip(c['nuance'] + 0.16 * c['eclat'], 0, 1))
    y = passe_bas_variable(y, m.brillance[0] * (m.brillance[1] / m.brillance[0]) ** vif)
    if m.grain[0] > -80:
        y = y + _grain(c['attaques'], m, c['hauteur'], longueur, rng)
    bas = float(frequence(min(n.hauteur for n in fil) + j.transposer)) * m.grave
    return filtrer(y, filtre('haut', bas), filtre('haut', bas))


def articuler(notes: list[Note], j: Jeu, longueur: float, cle: str) -> np.ndarray:
    """Rend un pupitre articulé, en stéréo, sans salle. Même contrat que `jeu.jouer` et `ligne.chanter`."""
    m = MANIERES[j.instrument]
    reglages = {k: v for k, v in j.options.items() if k in Articulee.__dataclass_fields__}
    if reglages:
        m = replace(m, **reglages)
    tous = [i for i in interpretes(m.famille, m.couleurs, m.qui) if all(c in i.couleurs for c in m.couleurs)]
    if not tous:
        raise ValueError(f'{j.instrument} : aucun interprète pour {m.couleurs} dans {m.famille}')
    piste = np.zeros((int(longueur * SR), 2))
    effectif = m.effectif * j.effectif
    for rang, fil in enumerate(fils(notes) if notes else []):
        a = max(0.0, fil[0].debut - 0.5)
        b = min(longueur, max(x.debut + x.duree for x in fil) + m.relache + 0.4)
        decale = [replace(x, debut=x.debut - a) for x in fil]
        for k in range(effectif):
            rng = hasard(cle, j.instrument, rang, k)
            stature = m.taille[0] + (0.0 if effectif == 1 else float(np.clip(rng.normal(0, m.taille[1]), -2 * m.taille[1], 2 * m.taille[1])))
            accord = float(rng.normal(0, 1.5 if effectif == 1 else max(j.justesse, 5.0)))
            jk = replace(j, placement=j.placement + (0.0 if effectif == 1 else 0.006))
            y = _un_fil(decale, jk, m, tous[k % len(tous)], int((b - a) * SR), rng, stature, accord)
            pan = np.pi / 4 if effectif == 1 else np.pi / 4 * (1 + m.largeur * (2 * ((k * 0.6180339887 + 0.31 * rang) % 1.0) - 1))
            i = int(a * SR)
            y = y[:max(0, len(piste) - i)]
            piste[i:i + len(y)] += y[:, None] * np.array([np.cos(pan), np.sin(pan)]) * 2 ** 0.5 / effectif ** 0.5
    return piste * NIVEAU * float(db(j.gain))


__all__ = ['articuler']
