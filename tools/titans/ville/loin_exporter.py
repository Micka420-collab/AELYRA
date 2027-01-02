"""La ville d'Ostrelle vue du large, prête pour Unreal : assemblage, tri de ce que personne ne voit, masques, FBX, manifeste.

    python -m tools.titans.ville.loin_exporter [--vers DOSSIER] [--graine N]

Même repère que le corps lointain : mètres, tête vers +x, bâbord vers +y, 0 au niveau de la mer. Couleur des sommets : R creux
(0) et arêtes (1), 0,5 au repos ; V mousse ; B humidité ; A fenêtres et cadrans allumés. `calculer` garde son travail dans
build/titans/lointain/ville/ostrelle.npz : les rendus de contrôle s'en servent sans refaire la ville.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import numpy as np

from . import loin_bati as L, loin_envers as LE, loin_ostrelle as V, loin_planche as LP

PONT = 403.7                                                             # le pont de la ville au-dessus de la mer, à l'arrêt du Môle
DIRECTIONS = 96
MATIERES = ("M_AEL_OST_Ville", "M_AEL_OST_Fenetres")
MORCEAUX = (("Haute", lambda c: (c[:, 2] >= PONT + 126) & (np.abs(c[:, 0] + 5) < 222)), ("Basse", lambda c: (c[:, 2] < PONT + 126) & (np.abs(c[:, 0] + 5) < 222)), ("Faubourgs", lambda c: np.abs(c[:, 0] + 5) >= 222))


def hauteurs(P, T, x0=-560.0, y0=-260.0, nx=1121, ny=521):
    """La carapace vue du dessus : sa hauteur au mètre, −1e9 où il n'y a rien."""
    from numba import njit

    @njit(cache=True)
    def remplir(P, T, x0, y0, H):
        for t in range(len(T)):
            a, b, c = P[T[t, 0]], P[T[t, 1]], P[T[t, 2]]
            d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(d) < 1e-9:
                continue
            for i in range(max(0, int(np.ceil(min(a[0], b[0], c[0]) - x0))), min(H.shape[0] - 1, int(np.floor(max(a[0], b[0], c[0]) - x0))) + 1):
                for j in range(max(0, int(np.ceil(min(a[1], b[1], c[1]) - y0))), min(H.shape[1] - 1, int(np.floor(max(a[1], b[1], c[1]) - y0))) + 1):
                    x, y = x0 + i, y0 + j
                    u, v = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / d, ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / d
                    if u >= -1e-6 and v >= -1e-6 and u + v <= 1 + 1e-6:
                        H[i, j] = max(H[i, j], a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2]))
        return H
    return remplir(np.ascontiguousarray(P, np.float64), np.ascontiguousarray(T, np.int64), x0, y0, np.full((nx, ny), -1e9))


def _bin(f, P, N, T):
    n = len(P)
    with open(f, "wb") as o:
        o.write(struct.pack("<2i", n, len(T)))
        o.write(np.ascontiguousarray(P, np.float32).tobytes()), o.write(np.ascontiguousarray(N, np.float32).tobytes())
        o.write(np.zeros(n * 30, np.uint8).tobytes()), o.write(np.ascontiguousarray(T, np.uint32).tobytes())


def voir(tr: dict, dos: dict) -> np.ndarray:
    """La part de ciel vue de chaque coin, de 0 à 1 : des sondes un peu en retrait du bord, à 25 cm de la face."""
    from ..corps import vue
    P, n = tr["P"], len(tr["P"])
    g = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12)
    S, G = P + (P.mean(1, keepdims=True) - P) * .22 + g[:, None] * .25, np.repeat(g[:, None], 3, 1).reshape(-1, 3)
    with tempfile.TemporaryDirectory() as d:
        m, s, c = (f"{d}/{k}.bin" for k in ("ville", "sondes", "dos"))
        _bin(m, P.reshape(-1, 3), G, np.arange(3 * n).reshape(-1, 3)), _bin(s, S.reshape(-1, 3), G, np.zeros((0, 3))), _bin(c, dos["P"], np.zeros_like(dos["P"]), dos["T"])
        subprocess.run([str(vue.outil("vu")), str(DIRECTIONS), "0.5", m, s, c], check=True, capture_output=True)
        vu = np.fromfile(s + ".vu", np.uint16).reshape(-1, 3)
    return np.clip(vu / (DIRECTIONS / 2), 0, 1), vu.max(1) > 0


REVERS = {LP.BANDES[a]: LP.BANDES[b] for a, b in (("sol", "pierre"), ("lumiere", "bois"), ("ardoise", "bois"))}                           # de quoi est fait le dos d'une face


def calculer(dos: dict, graine=5, ecrans=()) -> dict:
    """{"P", "N", "UV", "B", "A", "ciel", "R"} : les triangles que l'on peut voir, dans le repère du Titan. ecrans : le reste de son corps."""
    fige = V.batir(V.Carapace(hauteurs(dos["P"], dos["T"]), PONT), graine)
    tr = L.triangles(fige)
    tr["P"] = tr["P"] + (0, 0, PONT)
    face, envers = (q.max(0) > 0 for q in LE.regarder(tr["P"], np.concatenate([c["P"][c["T"]] for c in (dos, *ecrans)])))
    tr = LE.doubler(tr, np.flatnonzero(envers), revers=REVERS)
    ciel, vu = voir(tr, dos)
    vu |= np.concatenate([face, np.ones(envers.sum(), bool)])            # au fond d'une arche, une face ne voit pas le ciel, mais le quai la voit
    tr = {k: q[vu] for k, q in tr.items()}
    r = fige["R"].copy()
    r[:, 3] += PONT
    return {**tr, "ciel": ciel[vu], "R": r, "batis": np.array(len(vu))}


def masques(tr: dict) -> np.ndarray:
    """(m,3,4) : creux, mousse, humidité, lumière."""
    z, a = tr["P"][..., 2], tr["ciel"]
    C = np.zeros((*z.shape, 4), np.float32)
    C[..., 0] = .5 * np.clip(a / .75, 0, 1) ** .7
    ombre = np.clip(.35 - a, 0, 1)
    C[..., 1] = np.clip(tr["A"][:, 1:2] * .8 + .35 * np.clip((PONT + 90 - z) / 90, 0, 1) + .8 * ombre * (tr["N"][..., 2] < .5), 0, 1) * np.where(tr["B"] == 7, 0, 1)[:, None]
    C[..., 2] = np.clip(.45 * np.clip((PONT + 40 - z) / 60, 0, 1) + ombre, 0, 1)
    C[..., 3] = np.where(tr["B"] == 7, tr["A"][:, 0], 0)[:, None]
    return C


def souder(P):
    """(sommets, indices) : les coins au même millimètre ne font qu'un, sauf au dos d'une face déjà là, qu'un importateur jetterait."""
    q = np.round(P.reshape(-1, 3) * 1000).astype(np.int64)
    _, i, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    V, T = P.reshape(-1, 3)[i], inv.reshape(-1, 3)
    _, premier = np.unique(np.sort(T, 1), axis=0, return_index=True)
    dos = np.setdiff1d(np.arange(len(T)), premier)
    T[dos] = len(V) + np.arange(3 * len(dos)).reshape(-1, 3)
    return np.concatenate([V, P[dos].reshape(-1, 3)]), T


def eparpiller(r: np.ndarray, n: int) -> np.ndarray:
    """Au plus n repères, les plus éloignés les uns des autres ; le plus haut d'abord."""
    if len(r) <= n:
        return r
    pris, d = [int(np.argmax(r[:, 3]))], np.full(len(r), np.inf)
    while len(pris) < n:
        d = np.minimum(d, np.linalg.norm(r[:, 1:4] - r[pris[-1], 1:4], axis=1))
        pris.append(int(np.argmax(d)))
    return r[pris]


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--vers", default=str(LP.SORTIE))
    a.add_argument("--graine", type=int, default=5)
    o = a.parse_args()
    from ..corps import lointain, mousse_pendante
    sortie = Path(o.vers)
    sortie.mkdir(parents=True, exist_ok=True)
    corps, _, _ = lointain.corps_pose()
    tr = calculer(corps["dos"], o.graine, [v for k, v in corps.items() if k != "dos"])
    np.savez(LP.SORTIE / "ostrelle.npz", **tr)
    C, centre, fiches = masques(tr), tr["P"].mean(1), []
    pris = np.zeros(len(centre), bool)
    for nom, dedans in MORCEAUX:
        k = dedans(centre) & ~pris
        pris |= k
        P, T = souder(tr["P"][k])
        libre = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])
        i = np.flatnonzero(k)[libre]
        M = ((tr["B"][i] == 7) & (tr["A"][i, 0] > .02)).astype(np.int32)
        f = lointain.ecrire_fbx(sortie / f"SM_AEL_OST_Loin_Ville_{nom}.fbx", f"SM_AEL_OST_Loin_Ville_{nom}", P, T[libre], tr["N"][i], tr["UV"][i], C[i], MATIERES, M)
        fiches.append(lointain.fiche(f, P, T[libre], MATIERES))
        print(f"  {f.name} : {int(libre.sum())} triangles, {f.stat().st_size / 1e6:.1f} Mo")
    for pose, (_, fin) in lointain.POSES.items():                        # la mousse pend des pattes : une par pose
        m, nom = mousse_pendante.pendre(corps if pose == "arret" else lointain.corps_pose(pose=pose)[0]), f"SM_AEL_OST_Loin_Mousse{fin}"
        f = lointain.ecrire_fbx(sortie / f"{nom}.fbx", nom, m["P"], m["T"], m["N"], m["UV"], m["C"], MATIERES[:1])
        fiches.append(lointain.fiche(f, m["P"], m["T"], MATIERES[:1]))
        print(f"  {f.name} : {len(m['T'])} triangles, {f.stat().st_size / 1e6:.1f} Mo")
    for k in ("BC", "N", "ORM", "eclat"):
        s, d = LP.SORTIE / f"T_AEL_Loin_Ville_{k}.png", sortie / f"T_AEL_Loin_Ville_{k}.png"
        if s != d:
            d.write_bytes(s.read_bytes())
        fiches.append({"fichier": d.name, "octets": d.stat().st_size, "sha256": lointain.empreinte(d), "cote": LP.COTE, "srvb": k == "BC", "normale": k == "N"})
    r = tr["R"]
    reperes = {g: [{"m": [round(float(x), 2) for x in q[1:4]], "vers": [round(float(x), 3) for x in q[4:7]], "rayon_m": round(float(q[7]), 2)} for q in (eparpiller(r[r[:, 0] == i], 16) if g == "fumee" else r[r[:, 0] == i])] for i, g in enumerate(L.REPERES)}
    (sortie / "ville.json").write_text(json.dumps({"titan": "ostrelle", "pont_m": PONT, "graine": o.graine, "triangles_batis": int(tr["batis"]), "fichiers": fiches, "reperes": reperes}, ensure_ascii=False, indent=1))
    print({g: len(v) for g, v in reperes.items()})


if __name__ == "__main__":
    main()
