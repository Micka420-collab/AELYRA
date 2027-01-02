"""Gabarits de la simulation des étoffes, mesurés sur les habitants habillés : forme vraie des jambes, tombé des vêtements longs.

Une capsule posée sur l'os laisse ressortir le mollet, qui est tout entier derrière lui ; une jupe moyenne laisse ressortir
la jambe de celles qui portent plus étroit. `gabarits.json` garde donc, pour chaque carrure :

- `jambe` : par os (cuisse, mollet, pied), des stations [part de l'os, x, y, z, rayon] du côté gauche, en centimètres ;
- `pantalon` : la même chose chez les personnes aux jambes les plus fortes, pour qu'une jambe n'entre pas dans l'autre ;
- `tronc` : buste habillé, tranches [hauteur, y, demi-largeur, devant, derrière] ; `tete` : centre depuis l'os, demi-axes ;
  `bras` : rayon de l'avant-bras et de sa manche, du coude au poignet ;
- `nappe` : rayon des jupes et des manteaux plutôt étroits, de la taille à l'ourlet (une ligne par rang) et du devant au dos ;
- `ampleur` : ce que les plus larges y ajoutent.

    python -m tools.habitants.gabarits --corps <mpfb2> --makehuman <paquets CC0>
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

from .squelette import ETOFFE_TOURS, NOMS, RANG

FICHIER = Path(__file__).with_name("gabarits.json")
COLONNES, RANGS = 32, 15                                # la nappe simulée
ANGLES = np.linspace(0, np.pi, 9)                       # du devant au dos
ETROIT, LARGE = 15, 80                                  # une jupe étroite suivie de trop loin traverse, une jupe large suivie d'un peu loin ne se voit pas
STATIONS = (0.10, 0.30, 0.50, 0.70, 0.95)
SUITE = {"thigh": "calf", "calf": "foot"}
ETOFFES = np.array([n.startswith("etoffe") for n in NOMS])


def niveaux(p):
    """Hauteurs des rangs de la nappe au repos, de l'attache à l'ourlet d'une jupe longue."""
    return np.linspace(p[RANG["etoffe_0_0"]][2], 8.5, RANGS)


def bassin_capsules(gab, p):
    """Les hanches habillées : deux fuseaux verticaux portés par le bassin, [[bas], [haut], [rayon, 0, 0]]."""
    t = np.array(gab["tronc"][:4])
    l, av, ar = t[:, 2].max(), t[:, 3].mean(), t[:, 4].max()
    r = 0.5 * (min(av, 0.85 * l) + ar)
    bas = p[RANG["thigh_l"]][2] - 0.045 * p[RANG["head"]][2] + r            # rien sous le pli des fesses : assis, il toucherait le banc
    return np.array([[[s * (l - r), t[0, 1] + ar - r, bas], [s * (l - r), t[0, 1] + ar - r, max(bas, t[3, 0]) + 1.0], [r, 0, 0]] for s in (1, -1)])


def porte_long(h) -> bool:
    return int((h.morceaux["etoffe"].w[:, ETOFFES].sum(1) > 0.5).sum()) >= 50


def tombe(h):
    """Rayon du vêtement long (rangs, angles) autour de l'axe des chaînes ; nan là où il est ouvert ou trop court."""
    p, m = h.carrure.repos, h.morceaux["etoffe"]
    v = m.v[m.w[:, ETOFFES].sum(1) > 0.02]
    c = np.mean([p[RANG[f"etoffe_{k}_0"]][:2] for k in range(ETOFFE_TOURS)], 0)
    az, ra = np.abs(np.arctan2(v[:, 0] - c[0], c[1] - v[:, 1])), np.linalg.norm(v[:, :2] - c, axis=1)
    e = np.full((RANGS, len(ANGLES)), np.nan)
    for i, z in enumerate(niveaux(p)):
        for j, a in enumerate(ANGLES):
            s = (np.abs(az - a) < 0.2) & (np.abs(v[:, 2] - z) < 3.5)
            if s.sum() > 3:
                e[i, j] = np.median(ra[s])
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


def _hors_bras(m):
    bras = [i for i, n in enumerate(NOMS) if n.split("_")[0] in ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "prise")]
    return m.w[:, bras].sum(1) < 0.05


def tronc(h, n=11):
    """Tranches du buste habillé, du haut des cuisses aux épaules, autour de l'axe du bassin ; les pans y comptent, pas les jambes."""
    p = h.carrure.repos
    zs = np.linspace(0.5 * (p[RANG["thigh_l"]][2] + p[RANG["etoffe_0_1"]][2]), p[RANG["neck_01"]][2] - 2, n)
    y = p[RANG["pelvis"]][1]
    cuisse = [RANG["thigh_l"], RANG["thigh_r"]]
    v = np.concatenate([m.v[_hors_bras(m) & (m.w[:, RANG["head"]] < 0.3) & (m.w[:, cuisse].sum(1) < 0.7)] for m in (h.morceaux["peau"], h.morceaux["etoffe"])])
    r = np.full((n, 5), np.nan)
    for i, z in enumerate(zs):
        s = v[np.abs(v[:, 2] - z) < 2.5]
        if len(s) > 12:
            r[i] = [z, y, np.percentile(np.abs(s[:, 0]), 98), y - np.percentile(s[:, 1], 2), np.percentile(s[:, 1], 98) - y]
    return r


def tete(h):
    m = h.morceaux["peau"]
    i = RANG["head"]
    v = m.v[m.w[:, i] > 0.9]
    a, b = np.percentile(v, 1, axis=0), np.percentile(v, 99, axis=0)
    return np.concatenate([0.5 * (a + b) - h.carrure.repos[i], 0.5 * (b - a) * 1.06])


def bras(h, n=6):
    """Rayon de l'avant-bras et de sa manche à `n` parts du coude au poignet."""
    p = h.carrure.repos
    a, b = p[RANG["lowerarm_l"]], p[RANG["hand_l"]]
    i = [RANG["lowerarm_l"], RANG["lowerarm_twist_01_l"]]
    v = np.concatenate([m.v[m.w[:, i].sum(1) > 0.6] for m in (h.morceaux["peau"], h.morceaux["etoffe"])])
    u = b - a
    t = ((v - a) @ u) / (u @ u)
    d = np.linalg.norm(v - a - t[:, None] * u, axis=1)
    return np.array([np.percentile(d[np.abs(t - c) < 0.1], 80) if (np.abs(t - c) < 0.1).sum() > 8 else np.nan for c in np.linspace(0, 1, n)])


def _part(x, q):
    x = np.array(x, float)
    return np.percentile(x[np.isfinite(x)], q) if np.isfinite(x).any() else np.nan


def _stations(boites, q):
    """Fuseaux centrés sur la jambe : [part, x, y, 0, rayon], au percentile `q` des personnes."""
    j = {}
    for o in SUITE:
        b = np.stack([x[o] for x in boites])
        bas, haut = np.nanpercentile(b, 100 - q, axis=0), np.nanpercentile(b, q, axis=0)
        g, dr, av, ar = bas[:, 0], haut[:, 1], bas[:, 2], haut[:, 3]
        r = 0.25 * (dr - g + ar - av)
        j[o] = [[c, 0.5 * (g[n] + dr[n]), 0.5 * (av[n] + ar[n]), 0.0, r[n]] for n, c in enumerate(STATIONS) if np.isfinite(r[n])]
    return j


def mesure(habitants) -> dict:
    """Ce que partagent les personnes qui portent un vêtement long, rendu symétrique : plutôt les jupes étroites et les jambes fortes."""
    T: dict[str, list] = {}
    taille: dict[str, float] = {}
    B: dict[str, list] = {}
    for h in habitants:
        B.setdefault(h.carrure.nom, []).append((tronc(h), tete(h), bras(h), {o: jambe(h, o) for o in SUITE}))
        if porte_long(h):
            T.setdefault(h.carrure.nom, []).append((tombe(h), {o: jambe(h, o) for o in SUITE}, pied(h)))
            taille[h.carrure.nom] = abs(h.carrure.repos[RANG["thigh_l"]][0])
    d = {}
    for car, L in sorted(T.items(), key=lambda x: -len(x[1])):
        e, large = (np.array([[_part([x[0][i, k] for x in L], q) for k in range(len(ANGLES))] for i in range(RANGS)]) for q in (ETROIT, LARGE))
        j, larges = _stations([x[1] for x in L], 75), _stations([x[3] for x in B[car]], 85)
        j["foot"] = larges["foot"] = np.median(np.stack([x[2] for x in L]), 0).tolist()
        ref = next(iter(d), None)                       # une carrure sans vêtement aussi long reprend la mieux mesurée, à sa taille
        for i in range(RANGS):
            vu = np.isfinite(e[i])
            if vu.sum() > 3:
                e[i], large[i] = (np.interp(ANGLES, ANGLES[vu], x[i, vu]) for x in (e, large))
            else:
                k = taille[car] / taille[ref]
                e[i] = np.array(d[ref]["nappe"][i]) * k
                large[i] = e[i] + np.array(d[ref]["ampleur"][i]) * k
        e, large = (gaussian_filter1d(gaussian_filter1d(x, 0.8, axis=0, mode="nearest"), 0.6, axis=1, mode="mirror") for x in (e, large))
        d[car] = {"personnes": len(L), "nappe": np.round(e, 1).tolist(), "ampleur": np.round(np.maximum(large - e, 0), 1).tolist(),
                  "tronc": np.round([[_part([x[0][i, c] for x in B[car]], 50 if c < 2 else 80) for c in range(5)] for i in range(len(B[car][0][0]))], 1).tolist(),
                  "tete": np.round(np.median([x[1] for x in B[car]], 0), 1).tolist(), "bras": np.round([_part([x[2][i] for x in B[car]], 65) for i in range(6)], 1).tolist(),
                  "jambe": {o: np.round(v, 2).tolist() for o, v in j.items()}, "pantalon": {o: np.round(v, 2).tolist() for o, v in larges.items()}}
    return d


def ecrit(d, chemin=FICHIER):
    l = ["{"]
    for i, (car, x) in enumerate(d.items()):
        l.append(f' "{car}": {{"personnes": {x["personnes"]}, \n  "nappe": {json.dumps(x["nappe"])},\n  "ampleur": {json.dumps(x["ampleur"])},')
        l.append(f'  "tronc": {json.dumps(x["tronc"])},\n  "tete": {json.dumps(x["tete"])}, "bras": {json.dumps(x["bras"])},')
        for k in ("jambe", "pantalon"):
            l.append(f'  "{k}": {{' + ",\n   ".join(f'"{o}": {json.dumps(v)}' for o, v in x[k].items()) + "}" + ("," if k == "jambe" else "}," if i < len(d) - 1 else "}"))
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
