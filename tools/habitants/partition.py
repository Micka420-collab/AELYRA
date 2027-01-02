"""Écrit la journée des habitants dans le fichier que lit le jeu, puis la relit avec le code du jeu pour la contrôler.

    python -m tools.habitants.partition --positions Positions-quai.json --sortie tools/orea_01/runtime   [--releve Sol-quai.json] [--profils Élevé]

Le fichier ne contient que des nombres : chemins, heures, rangs de gestes. Aucune donnée de capture de mouvement n'y entre.
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import unicodedata
import zlib
from pathlib import Path

import numpy as np

from .gestuelle import Gestuelle
from .journee import DEBUT, JOUR, Journee, charge
from .terrain import Terrain

RUNTIME = Path(__file__).parents[1] / "orea_01" / "runtime"
ECART = 0.02                            # en mètres, entre la marche prévue et la marche jouée
DEGRE = 0.02 / 12                       # douze degrés de cap comptent comme deux centimètres
ORIGINE = (-145.0, -2.0, 78.0)
CAISSE = (0.56, 0.40, 0.34)             # longueur, largeur, hauteur d'une caisse du port, en mètres


def _sol(T: Terrain, x, y):
    """Hauteur du pont sous ces points ; un trou du relevé prend la hauteur la plus proche."""
    if not hasattr(T, "_plein"):
        from scipy.ndimage import distance_transform_edt
        S = T.sol.copy()
        _, (j, i) = distance_transform_edt(~np.isfinite(S), return_indices=True)
        T._plein = S[j, i]
    j = np.clip(np.rint((np.asarray(y) - T.y0) / T.pas).astype(int), 0, T.h - 1)
    i = np.clip(np.rint((np.asarray(x) - T.x0) / T.pas).astype(int), 0, T.w - 1)
    return T._plein[j, i]


def _base(u, n):
    """Poids de chaque point de la courbe du jeu (Catmull-Rom à pas égaux, bouts répétés) aux instants u, comptés en pas."""
    u = np.clip(u, 0, n - 1e-9)
    k = u.astype(int)
    f = u - k
    W = np.stack([-.5 * f**3 + f**2 - .5 * f, 1.5 * f**3 - 2.5 * f**2 + 1, -1.5 * f**3 + 2 * f**2 + .5 * f, .5 * f**3 - .5 * f**2], 1)
    B = np.zeros((len(u), n + 1))
    for c in range(4):
        np.add.at(B, (np.arange(len(u)), np.clip(k + c - 1, 0, n)), W[:, c])
    return B


def _courbe(M):
    """Le moins de points possible pour que la courbe du jeu suive la marche prévue à deux centimètres près. Les deux bouts sont exacts."""
    t, X = M[:, 0], np.column_stack([M[:, 1], M[:, 2], np.degrees(np.unwrap(np.radians(M[:, 3]))) * DEGRE])
    duree = t[-1] - t[0]
    for pas in (1.0, 0.8, 0.65, 0.5, 0.4, 0.3, 0.2, 0.15):
        n = max(int(np.ceil(duree / pas)), 1)
        B = _base((t - t[0]) / duree * n, n)
        P = np.empty((n + 1, 3))
        P[0], P[-1] = X[0], X[-1]
        if n > 1:
            P[1:-1] = np.linalg.lstsq(B[:, 1:-1], X - B[:, :1] * P[0] - B[:, -1:] * P[-1], rcond=None)[0]
        if np.abs(B @ P - X).max() < ECART:
            break
    return P / (1, 1, DEGRE)


def _deltas(P):
    """Des entiers, chacun compté depuis le précédent : le fichier est plus court et se relit tel quel."""
    Q = np.rint(P).astype(int)
    return np.concatenate([Q[:1], np.diff(Q, axis=0)]).ravel().tolist()


def ecrit(J: Journee, G: Gestuelle, variante="fete", profil="Épique") -> dict:
    T = J.terrain
    noms = sorted({g[1] for L in G.jeux for j in L for g in j.gestes})
    mines = sorted({h[1] for L in G.jeux for j in L for h in j.humeurs})
    objets = sorted({o[1] for L in G.jeux for j in L for o in j.objets if o[1]} | {"caisse"})
    gens = []
    for i, L in enumerate(G.jeux):
        A = []
        for j in L:
            a = j.acte
            if a.t1 - a.t0 < 0.02:
                continue
            t0, t1 = round(a.t0 * 100), round(a.t1 * 100)
            if a.quoi == "marche":
                x, y, c = _courbe(a.trace).T
            else:
                x0, y0 = J._pied(i, a.place)
                x, y, c = np.array([x0]), np.array([y0]), np.array([a.place.cap])
            P = np.column_stack([(x - ORIGINE[0]) * 100, (y - ORIGINE[1]) * 100, (_sol(T, x, y) - ORIGINE[2]) * 100, c * 10])
            e = lambda t: max(round(t * 100) - t0, 0)
            r = []
            for t, v in j.regards:
                r.append([e(t), 0] if v is None else [e(t), 1, v[1]] if v[0] == "p" else [e(t), 2, *(round((a_ - o) * 100) for a_, o in zip(v[1:], ORIGINE))])
            A.append([0 if a.quoi == "marche" else 1, t0, t1, [[e(t), noms.index(n), round(al * 1000), round(d * 100)] for t, n, al, d in j.gestes], _deltas(P), r,
                      [[e(t), mines.index(n)] for t, n in j.humeurs], [[e(t), objets.index(n) if n else -1] for t, n in j.objets]])
        gens.append({"id": J.gens[i].id, "rayon": round(J.gens[i].rayon * 100), "actes": A})
    libre = np.clip(np.rint(T.libre / 0.05), 0, 255).astype(np.uint8)
    return {"version": 1, "variante": variante, "profil": profil, "debut": int(DEBUT), "origine": ORIGINE, "gestes": noms, "mines": mines, "objets": objets, "gens": gens, "caisses": _caisses(J),
            "sol": {"x": T.x0, "y": T.y0, "pas": T.pas, "l": T.w, "h": T.h, "libre": base64.b64encode(zlib.compress(libre.tobytes(), 9)).decode()}}


def _caisses(J: Journee):
    """Chaque caisse : où elle est posée, ou qui la porte, et depuis quand. [heure, rang du porteur ou -1, [x, y, z, cap]]"""
    R = []
    for n, c in enumerate(J.caisses):
        L = []
        for t, ou, qui in c["suite"]:
            if ou == "main":
                L.append([round(t * 100), qui, []])
                continue
            reserve = J.lieux.piles[ou]["reserve"]
            x, y, cap = reserve[qui % len(reserve)]
            z = float(_sol(J.terrain, x, y)) + CAISSE[2] * (qui // len(reserve))
            L.append([round(t * 100), -1, [round(x, 3), round(y, 3), round(z, 3), round(cap + 7 * ((n * 5) % 7 - 3), 1)]])
        R.append(L)
    return R


def controle(d: dict, J: Journee) -> dict:
    """Relit le fichier avec le code du jeu, à dix images par seconde : personne ne se touche, rien ne saute, chacun est où l'on a prévu."""
    sys.path.insert(0, str(RUNTIME))
    from orea_partition import Partition, geste, regard
    P = Partition(json.loads(json.dumps(d)))
    n, T = len(P.ids), np.arange(DEBUT, DEBUT + JOUR, 0.1)
    X = np.full((len(T), n, 4), np.nan)
    V = np.zeros((len(T), n))
    for i in range(n):
        for k, t in enumerate(T):
            a = P.acte(i, t)
            if a is not None:
                x, y, _, c, v = a.lieu(t)
                X[k, i], V[k, i] = (x, y, 0, c), v
                geste(a, t), regard(a, t)
    R = np.array(P.rayons)
    mini, ou = np.inf, None
    for a in range(0, len(T), 2000):
        Q = X[a:a + 2000]
        D = np.hypot(Q[:, :, None, 0] - Q[:, None, :, 0], Q[:, :, None, 1] - Q[:, None, :, 1]) - (R[:, None] + R[None])
        D[:, np.arange(n), np.arange(n)] = np.nan
        if np.isfinite(D).any() and np.nanmin(D) < mini:
            mini = float(np.nanmin(D))
            k, i, j = np.unravel_index(np.nanargmin(D), D.shape)
            ou = (round(float(T[a + k]), 1), P.ids[i], P.ids[j])
    saut = np.hypot(*np.moveaxis(np.diff(X[..., :2], axis=0), 2, 0))
    tour = np.abs((np.diff(X[..., 3], axis=0) + 180) % 360 - 180)
    k = int((720 - DEBUT) * 10)
    hx, hy = J.lieux.d["depart_du_heros"]["pos"]
    b = J.lieux.d["bande_du_heros"]
    with np.errstate(invalid="ignore"):
        dans = (X[..., 1] > b["y"][0]) & (X[..., 1] < b["y"][1]) & (X[..., 0] > b["x"][0]) & (X[..., 0] < b["x"][1])
    return {"personnes": n, "ecart_mini_m": round(mini, 3), "ecart_mini_ou": ou, "pas_le_plus_long_m": round(float(np.nanmax(saut)), 3), "tour_le_plus_vif_deg": round(float(np.nanmax(tour)), 1),
            "a_midi": {"presents": int(np.isfinite(X[k, :, 0]).sum()), "marchent": int((V[k] > 0.3).sum()), "plus_proche_du_heros_m": round(float(np.nanmin(np.hypot(X[k:k + 300, :, 0] - hx, X[k:k + 300, :, 1] - hy))), 2)},
            "dans_la_bande_du_heros": round(float(np.nansum(dans) / np.isfinite(X[..., 0]).sum()), 3),
            "par_heure": {f"{(4 + h) % 24} h": [round(float(np.isfinite(X[h * 600:(h + 1) * 600, :, 0]).sum(1).mean()), 1), round(float((V[h * 600:(h + 1) * 600] > 0.3).sum(1).mean()), 1)] for h in range(24)}, "soucis": J.soucis}


def nom_de_fichier(profil, variante="fete"):
    p = unicodedata.normalize("NFD", profil.lower()).encode("ascii", "ignore").decode()
    return f"orea_foule_{variante}_{p}.json"


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--positions")
    p.add_argument("--releve")
    p.add_argument("--sortie", required=True)
    p.add_argument("--profils", default="Faible,Moyen,Élevé,Épique")
    p.add_argument("--graine", type=int, default=1301)
    a = p.parse_args()
    if a.releve:
        T = Terrain.du_releve(a.releve)
    elif a.positions:
        T = Terrain.des_positions(a.positions)
    else:
        p.error("il faut --releve (mesuré dans Unreal) ou --positions (estimé)")
    prog, mal = charge("programmes.json"), 0
    for profil in a.profils.split(","):
        ids = set(prog["profils"]["rang"][:prog["profils"][profil]])
        J = Journee(T, ids, a.graine).joue()
        d = ecrit(J, Gestuelle(J).joue(), "fete", profil)
        r = controle(d, J)
        f = Path(a.sortie) / nom_de_fichier(profil)
        f.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        mal += r["ecart_mini_m"] < -0.06 or r["pas_le_plus_long_m"] > 0.45
        print(profil, f"{f.stat().st_size / 1024:.0f} Ko", json.dumps({k: v for k, v in r.items() if k != "par_heure"}, ensure_ascii=False))
        print("   présents et marcheurs :", "  ".join(f"{h} {x[0]:.0f}/{x[1]:.0f}" for h, x in r["par_heure"].items()))
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(main())
