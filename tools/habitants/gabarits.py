"""Gabarits de la simulation des étoffes, mesurés sur les habitants habillés : forme vraie des jambes, tombé des vêtements longs.

Les jambes d'une capsule posée sur l'os laissent ressortir le mollet, qui est tout entier derrière lui ; et les chaînes d'os
s'évasent en cône alors que les jupes tombent droit. `gabarits.json` garde donc, pour chaque carrure :

- `jambe` : par os (cuisse, mollet, pied), des stations [part de l'os, x, y, z, rayon] du côté gauche, en centimètres ;
- `retrait` : de combien le tissu est en dedans de sa chaîne, aux angles 0 (devant), 45, 90, 135 et 180°, une ligne par rang.

    python -m tools.habitants.gabarits --corps <mpfb2> --makehuman <paquets CC0>
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .squelette import ETOFFE_RANGS, ETOFFE_TOURS, NOMS, RANG

FICHIER = Path(__file__).with_name("gabarits.json")
BOUT = 1.55                                             # la dernière chaîne est prolongée jusqu'à l'ourlet d'une jupe longue
ETROIT = 85                                             # une jupe étroite suivie de trop près traverse, une jupe large suivie d'un peu loin ne se voit pas
STATIONS = (0.10, 0.30, 0.50, 0.70, 0.95)
SUITE = {"thigh": "calf", "calf": "foot"}
ETOFFES = np.array([n.startswith("etoffe") for n in NOMS])


def chaines(p):
    """Attaches et bouts des chaînes au repos : (K, 4, 3)."""
    b = np.array([[p[RANG[f"etoffe_{k}_{r}"]] for r in range(ETOFFE_RANGS)] for k in range(ETOFFE_TOURS)])
    return np.concatenate([b, (b[:, 2] + (b[:, 2] - b[:, 1]) * BOUT)[:, None]], 1)


def porte_long(h) -> bool:
    return int((h.morceaux["etoffe"].w[:, ETOFFES].sum(1) > 0.5).sum()) >= 50


def tombe(h):
    """Retrait du tissu (K, 3) sous chaque bout de chaîne ; nan là où le vêtement est ouvert ou trop court."""
    p, m = h.carrure.repos, h.morceaux["etoffe"]
    v = m.v[m.w[:, ETOFFES].sum(1) > 0.5]
    q = chaines(p)
    c = q[:, 0, :2].mean(0)
    az, ra = np.arctan2(v[:, 0] - c[0], c[1] - v[:, 1]), np.linalg.norm(v[:, :2] - c, axis=1)
    e = np.full((ETOFFE_TOURS, 3), np.nan)
    for k in range(ETOFFE_TOURS):
        for r in range(1, 4):
            a = np.arctan2(q[k, r, 0] - c[0], c[1] - q[k, r, 1])
            s = (np.abs((az - a + np.pi) % (2 * np.pi) - np.pi) < 0.2) & (np.abs(v[:, 2] - q[k, r, 2]) < 5)
            if s.sum() > 2:
                e[k, r - 1] = np.linalg.norm(q[k, r, :2] - c) - np.median(ra[s])
    return e


def jambe(h, os):
    """Boîte de la jambe habillée à chaque station : (n, 4) dedans, dehors, devant, derrière, autour de l'os gauche."""
    p = h.carrure.repos
    i, j = RANG[f"{os}_l"], RANG[f"{SUITE[os]}_l"]
    u = p[j] - p[i]
    v = np.concatenate([m.v[(m.w[:, i] > 0.45) & (m.w[:, ETOFFES].sum(1) < 0.02) & (m.v[:, 0] > 0)] for m in (h.morceaux["peau"], h.morceaux["etoffe"])])
    t = ((v - p[i]) @ u) / (u @ u)
    sortie = np.full((len(STATIONS), 4), np.nan)
    for n, c in enumerate(STATIONS):
        s = np.abs(t - c) < 0.05
        if s.sum() >= 12:
            d = v[s] - p[i] - t[s][:, None] * u
            sortie[n] = [*np.percentile(d[:, 0], [1, 99]), *np.percentile(d[:, 1], [1, 99])]
    return sortie


def pied(h):
    """Talon et pointe de la chaussure : [0, x, y, z, rayon] depuis la cheville gauche."""
    p = h.carrure.repos
    c, b = RANG["foot_l"], RANG["ball_l"]
    v = np.concatenate([m.v[(m.w[:, c] + m.w[:, b] > 0.6) & (m.v[:, 0] > 0)] for m in (h.morceaux["peau"], h.morceaux["etoffe"])]) - p[c]
    bas, haut = v[:, 2].min(), min(v[:, 2].max(), 4.0)
    r = 0.5 * np.ptp(np.percentile(v[:, 0], [3, 97]))
    milieu = float(np.median(v[:, 0]))
    arriere, avant = np.percentile(v[:, 1], [99, 1])
    r = min(r, 0.42 * (haut - bas) + 1.0)
    return np.array([[0, milieu, arriere - r, bas + r, r], [0, milieu, avant + r, bas + r, r]])


def _part(x, q):
    x = np.array(x, float)
    return np.percentile(x[np.isfinite(x)], q) if np.isfinite(x).any() else np.nan


def mesure(habitants) -> dict:
    """Ce que partagent les personnes qui portent un vêtement long, rendu symétrique : plutôt les jupes étroites et les jambes fortes."""
    T: dict[str, list] = {}
    taille: dict[str, float] = {}
    for h in habitants:
        if porte_long(h):
            T.setdefault(h.carrure.nom, []).append((tombe(h), {o: jambe(h, o) for o in SUITE}, pied(h)))
            taille[h.carrure.nom] = abs(h.carrure.repos[RANG["thigh_l"]][0])
    d = {}
    for car, L in sorted(T.items(), key=lambda x: -len(x[1])):
        e = np.stack([_part([x[0][k, r] for x in L for k in (a, -a)], ETROIT) for r in range(3) for a in range(5)]).reshape(3, 5)
        j = {}
        for o in SUITE:
            b = np.stack([x[1][o] for x in L])
            bas, haut = np.nanpercentile(b, 25, axis=0), np.nanpercentile(b, 75, axis=0)
            g, dr, av, ar = bas[:, 0], haut[:, 1], bas[:, 2], haut[:, 3]
            r = 0.25 * (dr - g + ar - av)
            j[o] = [[c, 0.5 * (g[n] + dr[n]), 0.5 * (av[n] + ar[n]), 0.0, r[n]] for n, c in enumerate(STATIONS) if np.isfinite(r[n])]
        j["foot"] = np.median(np.stack([x[2] for x in L]), 0).tolist()
        ref = next(iter(d), None)                       # une carrure sans vêtement aussi long reprend la mieux mesurée, à sa taille
        for r in range(3):
            vu = np.isfinite(e[r])
            if vu.any():
                e[r] = np.interp(np.arange(5), np.flatnonzero(vu), e[r, vu])
            else:
                e[r] = np.array(d[ref]["retrait"][r]) * taille[car] / taille[ref]
        d[car] = {"personnes": len(L), "retrait": np.round(e, 1).tolist(), "jambe": {o: np.round(v, 2).tolist() for o, v in j.items()}}
    return d


def ecrit(d, chemin=FICHIER):
    l = ["{"]
    for i, (car, x) in enumerate(d.items()):
        l.append(f' "{car}": {{"personnes": {x["personnes"]}, "retrait": {json.dumps(x["retrait"])},')
        l.append('  "jambe": {' + ",\n   ".join(f'"{o}": {json.dumps(v)}' for o, v in x["jambe"].items()) + "}}" + ("," if i < len(d) - 1 else ""))
    Path(chemin).write_text("\n".join(l + ["}"]) + "\n", encoding="utf-8")


def lit_gabarits(chemin=FICHIER) -> dict:
    return json.loads(Path(chemin).read_text(encoding="utf-8"))


def main():
    from .habitant import Atelier, fabrique
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--corps", required=True)
    a.add_argument("--makehuman", required=True)
    a = a.parse_args()
    at = Atelier(a.corps, a.makehuman)
    fiches = json.loads(Path(__file__).with_name("habitants.json").read_text(encoding="utf-8"))["habitants"]
    ecrit(mesure(fabrique(at, r, journal=print) for r in fiches))


if __name__ == "__main__":
    main()
