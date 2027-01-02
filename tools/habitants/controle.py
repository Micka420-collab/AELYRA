"""Personne ne traverse personne, ni ses propres habits : compte les triangles qui se coupent pendant un geste.

On compare les parties d'une même personne qui n'ont pas à se toucher (jambes et jupe, mains et jupe, avant-bras et buste,
une jambe et l'autre). Ce qui se coupe déjà dans la pose de repos est une couture voulue et ne compte pas.

    python -m tools.habitants.controle <dossier des habitants .pkl> <dossier des clips .pkl> [--ids a,b] [--gestes x,y] [--images 8]
"""
from __future__ import annotations

import argparse
import pickle
from pathlib import Path

import numpy as np
from numba import njit

from .squelette import NOMS, RANG, Ossature, quatre

GROUPES = {
    "jambe_l": ("thigh_l", "calf_l", "foot_l", "ball_l"), "jambe_r": ("thigh_r", "calf_r", "foot_r", "ball_r"),
    "main_l": ("hand_l",), "main_r": ("hand_r",), "avant_bras_l": ("lowerarm_l",), "avant_bras_r": ("lowerarm_r",),
}
PAIRES = (("jambes", "pan"), ("mains", "pan"), ("avant_bras", "pan"), ("mains", "tronc"), ("avant_bras", "tronc"), ("jambe_l", "jambe_r"), ("mains", "jambes"), ("mains", "tete"))


@njit(cache=True, fastmath=True)
def _perce(p, q, a, b, c):
    """Le segment p-q traverse-t-il le triangle a-b-c ?"""
    d, e1, e2 = q - p, b - a, c - a
    hx, hy, hz = d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0]
    det = e1[0] * hx + e1[1] * hy + e1[2] * hz
    if -1e-9 < det < 1e-9:
        return False
    s = p - a
    u = (s[0] * hx + s[1] * hy + s[2] * hz) / det
    if u < 0.0 or u > 1.0:
        return False
    kx, ky, kz = s[1] * e1[2] - s[2] * e1[1], s[2] * e1[0] - s[0] * e1[2], s[0] * e1[1] - s[1] * e1[0]
    v = (d[0] * kx + d[1] * ky + d[2] * kz) / det
    if v < 0.0 or u + v > 1.0:
        return False
    t = (e2[0] * kx + e2[1] * ky + e2[2] * kz) / det
    return 0.0 <= t <= 1.0


@njit(cache=True)
def _coupes(A, loA, hiA, B, loB, hiB):
    """Triangles de A (n, 3, 3) qui coupent un triangle de B, rangé par bas croissant."""
    out = np.zeros(len(A), np.bool_)
    haut = 0.0
    for j in range(len(B)):
        haut = max(haut, hiB[j, 2] - loB[j, 2])
    bas = loB[:, 2]
    for i in range(len(A)):
        for j in range(np.searchsorted(bas, loA[i, 2] - haut), len(B)):
            if loB[j, 2] > hiA[i, 2]:
                break
            if hiB[j, 2] < loA[i, 2] or hiB[j, 0] < loA[i, 0] or loB[j, 0] > hiA[i, 0] or hiB[j, 1] < loA[i, 1] or loB[j, 1] > hiA[i, 1]:
                continue
            a, b = A[i], B[j]
            for k in range(3):
                if _perce(a[k], a[(k + 1) % 3], b[0], b[1], b[2]) or _perce(b[k], b[(k + 1) % 3], a[0], a[1], a[2]):
                    out[i] = True
                    break
            if out[i]:
                break
    return out


@njit(cache=True, fastmath=True)
def _dehors(O, V, B, loB, hiB):
    """De combien chaque point V dépasse du tissu B, en venant de l'axe O du membre (0 : il est resté dessous)."""
    out = np.zeros(len(V))
    haut = 0.0
    for j in range(len(B)):
        haut = max(haut, hiB[j, 2] - loB[j, 2])
    bas = loB[:, 2]
    for i in range(len(V)):
        o, d = O[i], V[i] - O[i]
        n = (d[0] * d[0] + d[1] * d[1] + d[2] * d[2]) ** 0.5
        lx, hx, ly, hy, lz, hz = min(o[0], V[i, 0]), max(o[0], V[i, 0]), min(o[1], V[i, 1]), max(o[1], V[i, 1]), min(o[2], V[i, 2]), max(o[2], V[i, 2])
        for j in range(np.searchsorted(bas, lz - haut), len(B)):
            if loB[j, 2] > hz:
                break
            if hiB[j, 2] < lz or hiB[j, 0] < lx or loB[j, 0] > hx or hiB[j, 1] < ly or loB[j, 1] > hy:
                continue
            a, e1, e2 = B[j, 0], B[j, 1] - B[j, 0], B[j, 2] - B[j, 0]
            px, py, pz = d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0]
            det = e1[0] * px + e1[1] * py + e1[2] * pz
            if -1e-9 < det < 1e-9:
                continue
            sx, sy, sz = o[0] - a[0], o[1] - a[1], o[2] - a[2]
            u = (sx * px + sy * py + sz * pz) / det
            if u < 0.0 or u > 1.0:
                continue
            qx, qy, qz = sy * e1[2] - sz * e1[1], sz * e1[0] - sx * e1[2], sx * e1[1] - sy * e1[0]
            w = (d[0] * qx + d[1] * qy + d[2] * qz) / det
            if w < 0.0 or u + w > 1.0:
                continue
            k = (e2[0] * qx + e2[1] * qy + e2[2] * qz) / det
            if 0.0 <= k <= 1.0:
                out[i] = max(out[i], (1.0 - k) * n)
    return out


def coupes(A, B):
    """Masque des triangles de A (n, 3, 3) traversés par B."""
    if not len(A) or not len(B):
        return np.zeros(len(A), bool)
    A, B = np.ascontiguousarray(A, float), np.ascontiguousarray(B, float)
    B = B[np.argsort(B[:, :, 2].min(1), kind="stable")]
    return _coupes(A, A.min(1), A.max(1), B, B.min(1), B.max(1))


def aire(T):
    return 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)


class Controle:
    """Une personne prête à être contrôlée : ses triangles rangés par partie du corps."""

    def __init__(self, h):
        self.h = h
        self.os = Ossature(h.carrure.repos)
        self.v, self.iw, self.parts = [], [], {}
        E = np.array([n.startswith("etoffe") for n in NOMS])
        T = [i for i, n in enumerate(NOMS) if n in ("pelvis", "spine_01", "spine_02", "spine_03")]
        base = 0
        for k in ("peau", "etoffe"):
            m = h.morceaux[k]
            w = m.w / np.maximum(m.w.sum(1, keepdims=True), 1e-9)
            pan = w[:, E].sum(1)
            mains = {s: w[:, [i for i, n in enumerate(NOMS) if n.endswith("_" + s) and (n.startswith("hand") or n.split("_")[0] in ("thumb", "index", "middle", "ring", "pinky"))]].sum(1) for s in "lr"}
            libre = pan < 0.02
            g = {"pan": pan > 0.3, "tronc": (w[:, T].sum(1) > 0.9) & libre, "tete": w[:, RANG["head"]] > 0.9}
            for nom, os in GROUPES.items():
                p = mains[nom[-1]] if nom.startswith("main") else w[:, [RANG[o] for o in os]].sum(1)
                g[nom] = (p > 0.85) & libre
            for nom, s in g.items():
                t = m.t[s[m.t].all(1)]
                self.parts.setdefault(nom, []).append(t + base)
            self.v.append(m.v)
            self.iw.append(quatre(m.w))
            base += len(m.v)
        self.parts = {k: np.concatenate(v) for k, v in self.parts.items()}
        for k, (a, b) in {"jambes": ("jambe_l", "jambe_r"), "mains": ("main_l", "main_r"), "avant_bras": ("avant_bras_l", "avant_bras_r")}.items():
            self.parts[k] = np.concatenate([self.parts[a], self.parts[b]])
        self.v = np.concatenate(self.v).astype(float)
        self.i, self.w = (np.concatenate([x[j] for x in self.iw]) for j in (0, 1))
        self.repos = self._coupe(self.v)
        # chaque point de jambe, le segment d'os dont il dépend, et ce qui dépasse déjà au repos
        self.pj = np.unique(self.parts["jambes"])
        t = self.v[self.parts["jambes"]]
        self.aj = np.bincount(self.parts["jambes"].ravel(), np.repeat(aire(t) / 3, 3), len(self.v))[self.pj]
        p = self.os.repos
        S = [(RANG[f"{a}_{c}"], p[RANG[f"{a}_{c}"]], p[RANG[f"{b}_{c}"]]) for c in "lr" for a, b in (("thigh", "calf"), ("calf", "foot"), ("foot", "ball"))]
        q = self.v[self.pj]
        proj = []
        for o, a, b in S:
            k = np.clip((q - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            proj.append(a + k[:, None] * (b - a))
        d = np.stack([np.linalg.norm(q - x, axis=1) for x in proj])
        m = d.argmin(0)
        self.oj, self.cj = np.array([s[0] for s in S])[m], np.stack(proj)[m, np.arange(len(q))]
        self.dj = self._depasse(self.v, self.cj)

    def _coupe(self, v):
        r = {}
        for a, b in PAIRES:
            A, B = v[self.parts[a]], v[self.parts[b]]
            r[a, b] = coupes(B, A) if b == "pan" else coupes(A, B)
        return r

    def _depasse(self, v, axe):
        B = v[self.parts["pan"]]
        if not len(B) or not len(self.pj):
            return np.zeros(len(self.pj))
        B = B[np.argsort(B[:, :, 2].min(1), kind="stable")]
        return _dehors(np.ascontiguousarray(axe), np.ascontiguousarray(v[self.pj]), np.ascontiguousarray(B), B.min(1), B.max(1))

    def jambes(self, rot, bassin, etoffe=None):
        """Jambe visible à travers une jupe ou un manteau : (aire en cm², profondeur la pire en cm, points, dépassement)."""
        v = self.pose(rot, bassin, etoffe)
        P = self.os.place(rot, bassin, etoffe)
        axe = np.einsum("nij,nj->ni", rot[self.oj], self.cj - self.os.repos[self.oj]) + P[self.oj]
        d = np.where(self.dj > 0.1, 0.0, self._depasse(v, axe))
        return float(self.aj[d > 0.2].sum()), float(d.max(initial=0.0)), v, d

    def pose(self, rot, bassin, etoffe=None):
        return self.os.peau(self.v, self.i, self.w, rot, self.os.place(rot, bassin, etoffe))

    def image(self, rot, bassin, etoffe=None):
        """Aire traversée (cm²) par paire de parties, coutures du repos déduites."""
        v = self.pose(rot, bassin, etoffe)
        r = {}
        for (a, b), m in self._coupe(v).items():
            m = m & ~self.repos[a, b]
            t = self.parts[b if b == "pan" else a][m]
            r[a, b] = float(aire(v[t]).sum()) if len(t) else 0.0
        return r

    def clip(self, c, images=8):
        """(aire moyenne, pire aire, image la pire) par paire sur quelques images du geste."""
        f = np.unique(np.linspace(0, len(c.rot) - 1, images).astype(int))
        L = [self.image(c.rot[k], c.bassin[k], None if c.etoffe is None else c.etoffe[k]) for k in f]
        return {p: (float(np.mean([x[p] for x in L])), *max(((x[p], int(k)) for x, k in zip(L, f)), key=lambda y: y[0])) for p in PAIRES}


def _un(a):
    fichier, clips, gestes, images = a
    c = Controle(pickle.loads(Path(fichier).read_bytes()))
    car, r = c.h.carrure.nom, {}
    for f in sorted(Path(clips).glob(f"{car}_*.pkl")):
        nom = f.stem[len(car) + 1:]
        k = pickle.loads(f.read_bytes())
        if (not gestes or nom in gestes) and not k.marques.get("additif"):
            r[nom] = c.clip(k, images)
    return c.h.id, r


def main():
    from multiprocessing import get_context

    from .controle import _un                           # le vrai module, pas __main__ : son code compilé se garde d'une fois à l'autre
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("habitants")
    a.add_argument("clips")
    a.add_argument("--ids", default="")
    a.add_argument("--gestes", default="")
    a.add_argument("--images", type=int, default=8)
    a.add_argument("--seuil", type=float, default=6.0, help="aire traversée (cm²) au-delà de laquelle un geste est signalé")
    a.add_argument("--processus", type=int, default=4)
    a = a.parse_args()
    ids = [x for x in a.ids.split(",") if x]
    L = [(str(f), a.clips, [x for x in a.gestes.split(",") if x], a.images) for f in sorted(Path(a.habitants).glob("*.pkl")) if not ids or f.stem in ids]
    T: dict = {}
    with get_context("spawn").Pool(min(a.processus, len(L))) as p:
        for i, r in p.imap_unordered(_un, L):
            for nom, x in r.items():
                for paire, (moy, pire, f) in x.items():
                    T.setdefault(paire, []).append((pire, moy, i, nom, f))
    for paire, l in T.items():
        l.sort(reverse=True)
        mauvais = [x for x in l if x[0] > a.seuil]
        print(f"{paire[0]} / {paire[1]} : {len(mauvais)} sur {len(l)} au-delà de {a.seuil:g} cm², moyenne {np.mean([x[1] for x in l]):.2f} cm²")
        for pire, moy, i, nom, f in mauvais[:8]:
            print(f"    {pire:6.1f} cm² (moyenne {moy:5.1f})  {i} {nom} image {f}")


if __name__ == "__main__":
    main()
