"""Des gestes humains enregistrés aux habitants d'Oréa.

Entrée : fichiers GLB (squelette seul) des prises CMU et 100STYLE ; sortie : rotations globales par os et
position du bassin, à 30 images par seconde, dans le repère des habitants (cm, Z en haut, face à -Y).
Les prises brutes ne sont jamais versées au dépôt ; `provenance.json` cite chaque source.
"""
from __future__ import annotations

import json
import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from numba import njit
from scipy.ndimage import gaussian_filter1d

from .gabarits import chaines, lit_gabarits
from .squelette import DOIGTS, ETOFFE_RANGS, ETOFFE_TOURS, NOMS, PARENTS, RANG, Carrure, Ossature, rot_axe, rot_entre, rots_axe, rots_entre, unitaire

IPS = 30
GABARITS = lit_gabarits()
C = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])         # glTF (Y en haut, face à +Z) vers Oréa
N = len(NOMS)

# os d'Oréa → articulation d'origine dont il prend la rotation
SUIT = {"pelvis": "root", "spine_01": "lowerback", "spine_02": "upperback", "spine_03": "thorax", "neck_01": "lowerneck", "head": "head"}
for _c in "lr":
    SUIT.update({f"clavicle_{_c}": f"{_c}clavicle", f"upperarm_{_c}": f"{_c}humerus", f"lowerarm_{_c}": f"{_c}radius", f"hand_{_c}": f"{_c}hand",
                 f"thigh_{_c}": f"{_c}femur", f"calf_{_c}": f"{_c}tibia", f"foot_{_c}": f"{_c}foot", f"ball_{_c}": f"{_c}toes"})

# les prises 100STYLE nomment autrement les mêmes articulations
AUTRES_NOMS = {"Hips": ("root",), "Chest": ("lowerback",), "Chest2": ("upperback",), "Chest4": ("thorax",), "Neck": ("lowerneck", "upperneck"), "Head": ("head",)}
for _c, _n in (("l", "Left"), ("r", "Right")):
    AUTRES_NOMS.update({f"{_n}Collar": (f"{_c}clavicle",), f"{_n}Shoulder": (f"{_c}humerus",), f"{_n}Elbow": (f"{_c}radius",), f"{_n}Wrist": (f"{_c}wrist",), f"{_n}Wrist_end": (f"{_c}hand",),
                        f"{_n}Hip": (f"{_c}femur",), f"{_n}Knee": (f"{_c}tibia",), f"{_n}Ankle": (f"{_c}foot",), f"{_n}Toe": (f"{_c}toes",)})

# flexion des trois phalanges (degrés), du pouce à l'auriculaire
MAINS = {
    "repos": ((8, 10, 12), (14, 22, 12), (20, 27, 15), (24, 30, 17), (27, 33, 19)),
    "plat": ((0, 2, 4), (3, 5, 3), (3, 5, 3), (4, 6, 4), (6, 7, 5)),
    "prise": ((26, 30, 30), (58, 72, 40), (62, 76, 42), (64, 78, 44), (64, 76, 44)),
    "poing": ((30, 38, 42), (78, 92, 55), (80, 94, 56), (80, 94, 56), (80, 92, 56)),
    "anse": ((18, 24, 20), (42, 58, 30), (46, 60, 32), (48, 62, 34), (50, 62, 34)),
    "pince": ((24, 26, 18), (48, 46, 18), (44, 50, 24), (38, 46, 26), (34, 42, 26)),
    "pointe": ((28, 34, 36), (4, 6, 4), (70, 84, 48), (74, 86, 50), (74, 86, 50)),
    "ouverte": ((-6, 4, 6), (6, 10, 6), (8, 12, 8), (10, 14, 9), (12, 16, 10)),
}


# ---- lecture ------------------------------------------------------------------------------------------------
def _quat_mat(q):
    x, y, z, w = (q / np.linalg.norm(q, axis=-1, keepdims=True))[..., :].swapaxes(0, -1) if q.ndim == 1 else np.moveaxis(q / np.linalg.norm(q, axis=-1, keepdims=True), -1, 0)
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
                     np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                     np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


def quaternion(m):
    """Matrices (..., 3, 3) → quaternions (x, y, z, w)."""
    m = np.asarray(m, float)
    t = np.stack([1 + m[..., 0, 0] - m[..., 1, 1] - m[..., 2, 2], 1 - m[..., 0, 0] + m[..., 1, 1] - m[..., 2, 2],
                  1 - m[..., 0, 0] - m[..., 1, 1] + m[..., 2, 2], 1 + m[..., 0, 0] + m[..., 1, 1] + m[..., 2, 2]], -1)
    k = np.argmax(t, -1)
    a, b, c = m[..., 2, 1], m[..., 0, 2], m[..., 1, 0]
    d, e, f = m[..., 1, 2], m[..., 2, 0], m[..., 0, 1]
    q = np.stack([np.stack([t[..., 0], c + f, b + e, a - d], -1), np.stack([c + f, t[..., 1], a + d, b - e], -1),
                  np.stack([b + e, a + d, t[..., 2], c - f], -1), np.stack([a - d, b - e, c - f, t[..., 3]], -1)], -2)
    q = np.take_along_axis(q, k[..., None, None], -2)[..., 0, :]
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def melange(a, b, w):
    """Mélange de rotations (..., 3, 3) : w = 0 rend a, 1 rend b."""
    p, q = quaternion(a), quaternion(b)
    q = np.where((p * q).sum(-1, keepdims=True) < 0, -q, q)
    w = np.broadcast_to(np.asarray(w, float), p.shape[:-1])[..., None]
    return _quat_mat(p * (1 - w) + q * w)


@dataclass
class Prise:
    """Une prise : rotations globales (F, J, 3, 3) et positions des articulations (F, J, 3) en centimètres, repère d'Oréa."""
    nom: str
    rot: np.ndarray
    pos: np.ndarray
    repos: np.ndarray
    rang: dict[str, int]


def lit(chemin) -> Prise:
    b = Path(chemin).read_bytes()
    magie, version, _ = struct.unpack("<4sII", b[:12])
    if magie != b"glTF" or version != 2:
        raise ValueError("ce n'est pas un GLB 2")
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    d = 20 + n
    bin_ = b[d + 8:d + 8 + struct.unpack("<I", b[d:d + 4])[0]]

    def acc(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        k = {"SCALAR": 1, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
        if a["componentType"] != 5126 or v.get("byteStride"):
            raise ValueError("accesseur inattendu")
        o = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(bin_, "<f4", a["count"] * k, o).reshape(-1, k).astype(float)

    nd = j["nodes"]
    pere = [-1] * len(nd)
    for i, x in enumerate(nd):
        for c in x.get("children", []):
            pere[c] = i
        if x.get("rotation", [0, 0, 0, 1]) != [0, 0, 0, 1]:
            raise ValueError("repos tourné")
    an = j["animations"][0]
    t = acc(an["samplers"][0]["input"])[:, 0]
    F = int(round((t[-1] - t[0]) * IPS)) + 1
    ou = t[0] + np.arange(F) / IPS
    k = np.clip(np.searchsorted(t, ou, side="right") - 1, 0, len(t) - 2)
    w = np.clip((ou - t[k]) / (t[k + 1] - t[k]), 0, 1)
    rl, tl = {}, {}
    for c in an["channels"]:
        v = acc(an["samplers"][c["sampler"]]["output"])
        a, b_ = v[k], v[k + 1]
        if c["target"]["path"] == "rotation":
            b_ = np.where((a * b_).sum(1, keepdims=True) < 0, -b_, b_)
            rl[c["target"]["node"]] = _quat_mat(a * (1 - w)[:, None] + b_ * w[:, None])
        elif c["target"]["path"] == "translation":
            tl[c["target"]["node"]] = a * (1 - w)[:, None] + b_ * w[:, None]
    J = len(nd)
    R, P, rep = np.zeros((F, J, 3, 3)), np.zeros((F, J, 3)), np.zeros((J, 3))
    for i in range(J):
        loc = np.array(nd[i].get("translation", [0, 0, 0]), float)
        r = rl.get(i, np.broadcast_to(np.eye(3), (F, 3, 3)))
        o = tl.get(i, np.broadcast_to(loc, (F, 3)))
        if pere[i] < 0:
            R[:, i], P[:, i], rep[i] = r, o, loc
        else:
            q = pere[i]
            R[:, i] = R[:, q] @ r
            P[:, i] = P[:, q] + np.einsum("fij,fj->fi", R[:, q], o)
            rep[i] = rep[q] + loc
    rang = {}
    for i, x in enumerate(nd):
        for m in AUTRES_NOMS.get(x.get("name"), (x.get("name"),)):
            rang[m] = i
    return Prise(Path(chemin).stem, C @ R @ C.T, 100 * P @ C.T, 100 * rep @ C.T, rang)


# ---- reprise sur un habitant -----------------------------------------------------------------------------------
@dataclass
class Clip:
    """Un geste prêt pour le jeu. `vitesse` : cm/s vers l'avant quand le geste avance (le corps, lui, reste sur place)."""
    nom: str
    rot: np.ndarray               # (F, N, 3, 3) globales
    bassin: np.ndarray            # (F, 3)
    boucle: bool = True
    vitesse: float = 0.0
    source: str = ""
    marques: dict = field(default_factory=dict)

    @property
    def duree(self):
        return (len(self.rot) - (0 if self.boucle else 1)) / IPS


class Reprise:
    """Pose les prises sur une carrure : alignement des poses de repos, puis pieds posés au sol."""

    def __init__(self, car: Carrure):
        self.car, self.p = car, car.repos
        self.os = Ossature(car.repos)
        p = self.p
        self.hanche = 0.5 * (p[RANG["thigh_l"]] + p[RANG["thigh_r"]]) - p[RANG["pelvis"]]
        self.paume, self.axes = {}, {}
        for c in "lr":
            m = p[RANG[f"hand_{c}"]]
            d = unitaire(p[RANG[f"middle_01_{c}"]] - m)
            lat = p[RANG[f"index_01_{c}"]] - p[RANG[f"pinky_01_{c}"]]
            n = unitaire(np.cross(d, lat))
            courbe = p[RANG[f"middle_03_{c}"]] - p[RANG[f"middle_01_{c}"]]
            pouce = p[RANG[f"thumb_03_{c}"]] - m
            if (courbe @ n) + 0.5 * (pouce @ n) < 0:
                n = -n
            self.paume[c] = (d, unitaire(lat - (lat @ d) * d), n)
            for f in DOIGTS:
                a, b = p[RANG[f"{f}_01_{c}"]], p[RANG[f"{f}_03_{c}"]]
                df = unitaire(b - a)
                cible = n if f != "thumb" else unitaire(0.35 * n - 0.95 * self.paume[c][1])
                self.axes[f"{f}_{c}"] = unitaire(np.cross(df, cible))
        # points de la semelle dans le repère du pied : talon, pointe, deux bords
        self.semelle = {}
        for c in "lr":
            f, b = p[RANG[f"foot_{c}"]], p[RANG[f"ball_{c}"]]
            av = unitaire((b - f) * [1, 1, 0])
            self.semelle[c] = np.array([[*(f - 4.5 * av)[:2], 0.0], [*(b)[:2], 0.0], [*(b + 6.0 * av)[:2], 0.0]])

    def _alignements(self, s: Prise):
        """Rotation qui amène chaque os d'Oréa de sa pose de repos à celle de la prise (bras en croix)."""
        q = {n: np.eye(3) for n in SUIT}
        p, r, k = self.p, s.repos, s.rang
        dir_s = lambda a, b: unitaire(r[k[b]] - r[k[a]])
        for c in "lr":
            u = rot_entre(p[RANG[f"lowerarm_{c}"]] - p[RANG[f"upperarm_{c}"]], dir_s(f"{c}humerus", f"{c}radius"))
            v = rot_entre(u @ (p[RANG[f"hand_{c}"]] - p[RANG[f"lowerarm_{c}"]]), dir_s(f"{c}radius", f"{c}wrist")) @ u
            d, lat, _ = self.paume[c]
            h = rot_entre(v @ d, dir_s(f"{c}wrist", f"{c}hand")) @ v
            axe = dir_s(f"{c}wrist", f"{c}hand")
            l = h @ lat
            av = np.array([0, -1.0, 0])
            av = unitaire(av - (av @ axe) * axe)
            ang = np.arctan2(np.cross(l, av) @ axe, l @ av)
            h = rot_axe(axe, ang) @ h
            # la paume tourne avec l'avant-bras : on lui rend les deux tiers de la torsion
            q[f"upperarm_{c}"] = u
            q[f"lowerarm_{c}"] = rot_axe(dir_s(f"{c}radius", f"{c}wrist"), 0.66 * ang) @ v
            q[f"hand_{c}"] = h
            g = rot_entre(p[RANG[f"calf_{c}"]] - p[RANG[f"thigh_{c}"]], dir_s(f"{c}femur", f"{c}tibia"))
            q[f"thigh_{c}"] = g
            q[f"calf_{c}"] = rot_entre(g @ (p[RANG[f"foot_{c}"]] - p[RANG[f"calf_{c}"]]), dir_s(f"{c}tibia", f"{c}foot")) @ g
        return q

    def reprend(self, s: Prise, t0=0.0, t1=None, miroir=False):
        """Rotations globales et bassin, sans retouche. Le sol de la prise est ramené à 0."""
        a, b = int(round(t0 * IPS)), len(s.rot) if t1 is None else min(len(s.rot), int(round(t1 * IPS)) + 1)
        q = self._alignements(s)
        F = b - a
        R = np.broadcast_to(np.eye(3), (F, N, 3, 3)).copy()
        for n, j in SUIT.items():
            R[:, RANG[n]] = s.rot[a:b, s.rang[j]] @ q[n]
        # le cou partage la courbure entre les deux vertèbres de la prise
        R[:, RANG["neck_01"]] = melange(R[:, RANG["neck_01"]], s.rot[a:b, s.rang["upperneck"]], 0.5)
        k = s.rang
        lj = lambda m, n: np.linalg.norm(s.repos[k[m]] - s.repos[k[n]])
        js = np.mean([lj(f"{c}femur", f"{c}tibia") + lj(f"{c}tibia", f"{c}foot") for c in "lr"])
        jo = np.mean([np.linalg.norm(self.p[RANG[f"thigh_{c}"]] - self.p[RANG[f"calf_{c}"]]) + np.linalg.norm(self.p[RANG[f"calf_{c}"]] - self.p[RANG[f"foot_{c}"]]) for c in "lr"])
        ech = jo / js
        # sol : hauteur de cheville la plus basse de la prise
        chev = np.percentile(np.minimum(s.pos[:, k["lfoot"], 2], s.pos[:, k["rfoot"], 2]), 6)
        han = 0.5 * (s.pos[a:b, k["lfemur"]] + s.pos[a:b, k["rfemur"]])
        han = (han - [0, 0, chev]) * ech + [0, 0, self.p[RANG["foot_l"]][2]]
        bassin = han - np.einsum("fij,j->fi", R[:, RANG["pelvis"]], self.hanche)
        if miroir:
            R, bassin = self._miroir(R, bassin)
        return R, bassin

    def _miroir(self, R, b):
        M = np.diag([-1.0, 1, 1])
        ech = np.array([RANG[n[:-2] + {"_l": "_r", "_r": "_l"}[n[-2:]]] if n[-2:] in ("_l", "_r") else i for i, n in enumerate(NOMS)])
        # les poses de repos gauche et droite sont symétriques : la réflexion suffit
        return (M @ R @ M)[:, ech], b * [-1, 1, 1]

    # ---- pieds -----------------------------------------------------------------------------------------------
    def place(self, R, bassin):
        """Positions (F, N, 3) de toutes les articulations."""
        p = np.zeros((len(R), N, 3))
        for i, q in enumerate(PARENTS):
            if q < 0:
                p[:, i] = self.p[i]
            elif i == 1:
                p[:, i] = bassin
            else:
                p[:, i] = p[:, q] + np.einsum("fij,j->fi", R[:, q], self.p[i] - self.p[q])
        return p

    def _semelles(self, R, P, c):
        i, j = RANG[f"foot_{c}"], RANG[f"ball_{c}"]
        s = self.semelle[c]
        t = P[:, i] + np.einsum("fij,j->fi", R[:, i], s[0] - self.p[i])
        b = P[:, i] + np.einsum("fij,j->fi", R[:, i], s[1] - self.p[i])
        o = P[:, j] + np.einsum("fij,j->fi", R[:, j], s[2] - self.p[j])
        return np.stack([t, b, o], 1)

    def _redresse(self, R, bassin, boucle):
        """La semelle de la prise penche souvent de quelques degrés : on l'aplatit d'après ses moments d'appui."""
        P = self.place(R, bassin)
        for c in "lr":
            i, j = RANG[f"foot_{c}"], RANG[f"ball_{c}"]
            v = np.linalg.norm(np.gradient(P[:, i], axis=0), axis=1) * IPS
            z = P[:, i, 2]
            pose = (v < max(12.0, np.percentile(v, 25))) & (z < np.percentile(z, 30) + 2.0)
            if pose.sum() < 3:
                continue
            haut = unitaire(np.median(R[pose, i, :, 2], axis=0))
            loc = np.median(np.einsum("fji,j->fi", R[pose, i], haut), axis=0)          # le haut, vu du pied
            k = rot_entre(loc, [0, 0, 1.0])                                             # correction dans le repère du pied
            R[:, i] = R[:, i] @ k.T
            penche = np.median(R[pose, i, :, 2], axis=0)
            monde = rot_entre(penche, [0, 0, 1.0])
            if np.degrees(np.arccos(np.clip(unitaire(penche)[2], -1, 1))) < 28:
                R[:, i] = np.einsum("ij,fjk->fik", monde, R[:, i])
            # orteils : mêmes corrections, puis jamais plus bas que le pied
            rel = np.einsum("fji,fjk->fik", R[:, i], R[:, j])
            med = np.median(quaternion(rel[pose]), axis=0)
            R[:, j] = R[:, i] @ np.einsum("fij,jk->fik", rel, _quat_mat(med).T)
        return R

    def pose_pieds(self, R, bassin, boucle=True, appuis=None, force=1.0):
        """Verrouille les appuis : plus de patinage, semelles au ras du sol. Renvoie (R, bassin, appuis)."""
        R = self._redresse(R.copy(), bassin, boucle)
        bassin = bassin.copy()
        P = self.place(R, bassin)
        S = {c: self._semelles(R, P, c) for c in "lr"}
        # d'abord le bassin : le pied d'appui le plus bas touche le sol
        bas = np.minimum(S["l"][..., 2].min(1), S["r"][..., 2].min(1))
        m = "wrap" if boucle else "nearest"
        sol = gaussian_filter1d(np.minimum(bas, gaussian_filter1d(bas, 4, mode=m) + 0.8), 2.0, mode=m)
        bassin[:, 2] -= sol
        P = self.place(R, bassin)
        res = {}
        for c in "lr":
            i = RANG[f"foot_{c}"]
            s = self._semelles(R, P, c)
            mid = s[:, :2].mean(1)
            v = np.linalg.norm((np.roll(mid, -1, 0) - np.roll(mid, 1, 0))[:, :2] * IPS / 2, axis=1)
            if not boucle:
                v[0], v[-1] = v[1], v[-2]
            seuil = 26.0
            contact = (v < seuil) & (s[..., 2].min(1) < 2.6)
            if appuis is not None:
                contact = appuis[c]
            contact = _ferme(contact, 3, boucle)
            cible, poids = _verrous(mid[:, :2], contact, boucle)
            d = np.zeros((len(R), 3))
            d[:, :2] = (cible - mid[:, :2]) * poids[:, None] * force
            zmin = s[..., 2].min(1)
            d[:, 2] = -zmin * poids - np.minimum(zmin * (1 - poids), 0.0)
            d[:, 2] = np.maximum(gaussian_filter1d(d[:, 2], 1.0, mode=m), -np.minimum(zmin, 0))
            self._jambe(R, P, c, P[:, i] + d)
            res[c] = contact
        return R, bassin, res

    def resserre(self, R, bassin, ecart):
        """Rapproche des pieds trop écartés (une jupe ne s'ouvre pas sans fin) et redresse le bassin d'autant."""
        R, bassin = R.copy(), bassin.copy()
        P = self.place(R, bassin)
        F = {c: P[:, RANG[f"foot_{c}"]].copy() for c in "lr"}
        d = F["l"] - F["r"]
        l = np.linalg.norm(d[:, :2], axis=1)
        k = np.minimum(1.0, (ecart + 0.25 * np.maximum(l - ecart, 0)) / np.maximum(l, 1e-6))
        if (k > 0.999).all():
            return R, bassin
        m = 0.5 * (F["l"] + F["r"])
        N_, monte = {}, []
        for c, s in (("l", 0.5), ("r", -0.5)):
            n = F[c].copy()
            n[:, :2] = m[:, :2] + s * d[:, :2] * k[:, None]
            H = P[:, RANG[f"thigh_{c}"]]
            avant, h = np.linalg.norm(F[c] - H, axis=1), np.linalg.norm((n - H)[:, :2], axis=1)
            monte.append(np.sqrt(np.maximum(avant ** 2 - h ** 2, 1.0)) - (H[:, 2] - n[:, 2]))
            N_[c] = n
        bassin[:, 2] += gaussian_filter1d(np.maximum(np.minimum(*monte), 0), 3.0, mode="nearest")
        Q = self.place(R, bassin)
        for c in "lr":
            self._jambe(R, Q, c, N_[c])
        return R, bassin

    def _jambe(self, R, P, c, but):
        """Cinématique inverse à deux os ; le genou garde son plan. R est modifié, le pied garde son orientation."""
        h, g, f = RANG[f"thigh_{c}"], RANG[f"calf_{c}"], RANG[f"foot_{c}"]
        a, b = np.linalg.norm(self.p[g] - self.p[h]), np.linalg.norm(self.p[f] - self.p[g])
        H = P[:, h]
        d = but - H
        l = np.linalg.norm(d, axis=1)
        lim = (a + b) * 0.9985
        d = d * np.minimum(1, lim / l)[:, None]
        l = np.minimum(l, lim)
        u = unitaire(d)
        genou = P[:, g] - H
        av = np.einsum("fij,j->fi", R[:, RANG["pelvis"]], np.array([0, -1.0, 0]))
        plan = genou - (genou * u).sum(1, keepdims=True) * u + 0.6 * (av - (av * u).sum(1, keepdims=True) * u)
        w = unitaire(plan)
        co = np.clip((a * a + l * l - b * b) / (2 * a * l), -1, 1)
        G = H + (a * co)[:, None] * u + (a * np.sqrt(1 - co ** 2))[:, None] * w
        Fp = H + d
        R[:, h] = rots_entre(P[:, g] - P[:, h], G - H) @ R[:, h]
        R[:, g] = rots_entre(P[:, f] - P[:, g], Fp - G) @ R[:, g]

    # ---- mains, torsion, étoffe -----------------------------------------------------------------------------------
    def mains(self, R, gauche="repos", droite="repos", graine=0):
        """Doigts : pose choisie, avec un souffle de vie (ils ne sont jamais tout à fait immobiles)."""
        g = np.random.default_rng(graine)
        t = np.arange(len(R)) / len(R) * 2 * np.pi
        for c, pose in (("l", gauche), ("r", droite)):
            r_main = R[:, RANG[f"hand_{c}"]]
            for f, angs in zip(DOIGTS, MAINS[pose]):
                vie = 1 + 0.10 * np.sin(t * g.integers(1, 3) + g.uniform(0, 6)) if pose in ("repos", "ouverte") else np.ones(len(R))
                cum = np.zeros(len(R))
                for k, a in enumerate(angs):
                    cum = cum + np.radians(a) * vie
                    ax = self.axes[f"{f}_{c}"]
                    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
                    m = np.eye(3) + np.sin(cum)[:, None, None] * K + (1 - np.cos(cum))[:, None, None] * (K @ K)
                    R[:, RANG[f"{f}_0{k + 1}_{c}"]] = r_main @ m
            R[:, RANG[f"prise_{c}"]] = r_main
        return R

    def torsions(self, R):
        """Répartit la rotation du poignet et de l'épaule sur les os de torsion."""
        for c in "lr":
            for os, tor, fin, ref in (("lowerarm", "lowerarm_twist_01", "hand", "lowerarm"), ("upperarm", "upperarm_twist_01", "lowerarm", "clavicle")):
                i, j = RANG[f"{os}_{c}"], RANG[f"{tor}_{c}"]
                axe0 = unitaire(self.p[RANG[f"{fin}_{c}"]] - self.p[i])
                axe = np.einsum("fij,j->fi", R[:, i], axe0)
                autre = R[:, RANG[f"{ref}_{c}"]] if os == "upperarm" else R[:, RANG[f"{fin}_{c}"]]
                # torsion de `autre` par rapport à l'os, autour de son axe
                rel = np.einsum("fij,fkj->fik", autre, R[:, i])
                q = quaternion(rel)
                s = (q[:, :3] * axe).sum(1)
                ang = 2 * np.arctan2(s, q[:, 3])
                ang = (ang + np.pi) % (2 * np.pi) - np.pi
                ang = np.clip(ang, -1.9, 1.9) * (0.5 if os == "lowerarm" else 0.55)
                R[:, j] = rots_axe(axe, ang) @ R[:, i]
        return R


def _ferme(m, n, boucle):
    """Supprime les trous et les appuis plus courts que n images."""
    m = np.asarray(m, bool)
    if m.all() or not m.any():
        return m
    d = 3 * len(m) if boucle else len(m)
    x = np.tile(m, 3) if boucle else m.copy()
    for val in (False, True):
        k = 0
        while k < d:
            e = k
            while e < d and x[e] == x[k]:
                e += 1
            if x[k] == val and e - k < n and k > 0 and e < d:
                x[k:e] = not val
            k = e
    return x[len(m):2 * len(m)] if boucle else x


def _verrous(xy, contact, boucle, fondu=3):
    """Position verrouillée et poids par image : chaque appui garde sa place moyenne, avec une entrée et une sortie douces."""
    F = len(xy)
    k = np.arange(3 * F) % F if boucle else np.arange(F)
    c, p = contact[k], xy[k]
    cible, w = p.copy(), np.zeros(len(k))
    i = 0
    while i < len(k):
        if not c[i]:
            i += 1
            continue
        e = i
        while e < len(k) and c[e]:
            e += 1
        m = p[i:e].mean(0)
        for j in range(max(0, i - fondu), min(len(k), e + fondu)):
            q = 1.0 if i <= j < e else 1 - (i - j if j < i else j - e + 1) / (fondu + 1)
            q = q * q * (3 - 2 * q)
            if q >= w[j]:
                w[j], cible[j] = q, m
        i = e
    s = slice(F, 2 * F) if boucle else slice(0, F)
    return cible[s], w[s]


# ---- boucles et trajectoires -------------------------------------------------------------------------------------------
def oriente(R, b, vers=None):
    """Tourne le geste pour qu'il regarde -Y (ou avance vers -Y si `vers` est la direction de marche)."""
    if vers is None:
        f = R[:, RANG["pelvis"]] @ np.array([0, -1.0, 0])
        vers = f.mean(0)
    a = np.arctan2(vers[0], -vers[1])                           # angle depuis -Y
    m = rot_axe([0, 0, 1], -a)
    return m @ R, b @ m.T


def boucle(R, b, duree=None, fondu=12, avance=False, marge=1.0):
    """Cherche le meilleur raccord et fond la fin dans le début. Renvoie (R, b, vitesse, début)."""
    F = len(R)
    os = [RANG[n] for n in ("pelvis", "spine_03", "head", "upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r", "thigh_l", "thigh_r", "calf_l", "calf_r")]
    q = quaternion(R[:, os])
    dq = np.gradient(quaternion(R[:, os]) * np.sign((q * np.roll(q, 1, 0)).sum(-1, keepdims=True) + 1e-9), axis=0)
    n = int(round(duree * IPS)) if duree else None
    meilleur = None
    for i in range(fondu, F - 15):
        fins = range(i + int(0.75 * n), min(F, i + int(1.25 * n))) if n and avance else ([i + n] if n else range(i + int(0.6 * (F - fondu)), F))
        for e in fins:
            if e >= F:
                break
            d = (1 - np.abs((q[i] * q[e]).sum(-1))).sum() * 60 + 220 * np.abs(dq[i] - dq[e]).sum() / 4
            d += abs(b[i, 2] - b[e, 2]) * 0.4 + (0 if avance else 0.05 * np.linalg.norm(b[i, :2] - b[e, :2]))
            d -= 0.004 * (e - i) * marge
            if meilleur is None or d < meilleur[0]:
                meilleur = d, i, e
    if meilleur is None:
        raise ValueError(f"prise trop courte pour une boucle de {duree} s : {F / IPS:.1f} s")
    _, i, e = meilleur
    v = np.zeros(3)
    if avance:
        v[:2] = (b[e, :2] - b[i, :2]) / (e - i)
    R2, b2 = R[i:e].copy(), b[i:e] - np.arange(e - i)[:, None] * v
    for k in range(fondu):                                      # les dernières images glissent vers celles d'avant le début
        w = (k + 1) / (fondu + 1)
        w = w * w * (3 - 2 * w)
        j, a = e - i - fondu + k, i - fondu + k
        R2[j] = melange(R2[j], R[a], w)
        b2[j] = b2[j] * (1 - w) + (b[a] + fondu * v * 0 - (a - i) * v) * w
    return R2, b2, float(np.linalg.norm(v) * IPS), i / IPS


FIN = 4                                                         # points tenus par côté de carreau


# ---- étoffes qui suivent la marche ------------------------------------------------------------------------------------------
@njit(cache=True, fastmath=True)
def _pousse(px, py, pz, a, b, ra, rb, marge):
    """Correction qui sort le point du fuseau a-b, de rayon `ra` à `rb`."""
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    l = ux * ux + uy * uy + uz * uz
    t = ((px - a[0]) * ux + (py - a[1]) * uy + (pz - a[2]) * uz) / l if l > 1e-9 else 0.0
    t = min(max(t, 0.0), 1.0)
    dx, dy, dz = px - a[0] - t * ux, py - a[1] - t * uy, pz - a[2] - t * uz
    n = (dx * dx + dy * dy + dz * dz) ** 0.5
    r = ra + (rb - ra) * t + marge
    if n >= r or n < 1e-6:
        return 0.0, 0.0, 0.0
    k = (r - n) / n
    return dx * k, dy * k, dz * k


@njit(cache=True, fastmath=True)
def _chaines(lim, L, ecarts, capA, capB, ray, marges, sous, air, raide, amorti, sol):
    """Huit chaînes : `lim` (F, K, R+1, 3) est la pose portée par le bassin, son rang 0 l'attache ; `ray` (M, 2) les
    rayons des jambes, `marges` (K, R, FIN, FIN, M) ce que chaque point du tissu garde en plus. Renvoie (F, K, R+1, 3)."""
    F, K, R1, M = lim.shape[0], lim.shape[1], lim.shape[2], capA.shape[1]
    x, v, prec = lim[0].copy(), np.zeros((K, R1, 3)), np.zeros((K, R1, 3))
    a, b = np.zeros((M, 3)), np.zeros((M, 3))
    out = np.zeros((F, K, R1, 3))
    dt = 1.0 / (30 * sous)
    for f in range(F):
        f0 = f - 1 if f else 0
        for s in range(sous):
            w = (s + 1) / sous
            for m in range(M):
                for e in range(3):
                    a[m, e] = capA[f0, m, e] * (1 - w) + capA[f, m, e] * w
                    b[m, e] = capB[f0, m, e] * (1 - w) + capB[f, m, e] * w
            for k in range(K):
                for r in range(R1):
                    for e in range(3):
                        prec[k, r, e] = x[k, r, e]
                        c = lim[f0, k, r, e] * (1 - w) + lim[f, k, r, e] * w
                        if r == 0:
                            x[k, r, e] = c
                            continue
                        v[k, r, e] = (v[k, r, e] + (air[e] - (981.0 if e == 2 else 0.0)) * dt) * amorti
                        x[k, r, e] += v[k, r, e] * dt
                        x[k, r, e] += (c - x[k, r, e]) * raide[r]
            for it in range(12):
                for k in range(K):
                    for r in range(1, R1):
                        dx, dy, dz = x[k, r, 0] - x[k, r - 1, 0], x[k, r, 1] - x[k, r - 1, 1], x[k, r, 2] - x[k, r - 1, 2]
                        n = (dx * dx + dy * dy + dz * dz) ** 0.5 + 1e-9
                        q = (n - L[k, r - 1]) / n
                        g = 1.0 if r == 1 else 0.6
                        x[k, r, 0] -= g * q * dx; x[k, r, 1] -= g * q * dy; x[k, r, 2] -= g * q * dz
                        if r > 1:
                            x[k, r - 1, 0] += 0.4 * q * dx; x[k, r - 1, 1] += 0.4 * q * dy; x[k, r - 1, 2] += 0.4 * q * dz
                for r in range(1, R1):
                    for k in range(K):
                        k2 = (k + 1) % K
                        dx, dy, dz = x[k2, r, 0] - x[k, r, 0], x[k2, r, 1] - x[k, r, 1], x[k2, r, 2] - x[k, r, 2]
                        n = (dx * dx + dy * dy + dz * dz) ** 0.5 + 1e-9
                        e_ = ecarts[k, r]
                        q = 0.0
                        ouvre = 1.22 if r == 1 else (1.45 if r == 2 else 1.75)      # les plis s'ouvrent, surtout vers l'ourlet
                        if n > ouvre * e_:
                            q = 0.30 * (n - ouvre * e_) / n
                        elif n < 0.72 * e_:
                            q = 0.30 * (n - 0.72 * e_) / n
                        x[k, r, 0] += q * dx; x[k, r, 1] += q * dy; x[k, r, 2] += q * dz
                        x[k2, r, 0] -= q * dx; x[k2, r, 1] -= q * dy; x[k2, r, 2] -= q * dz
                # chaque carreau de tissu est tenu hors des jambes en seize points, pas seulement aux attaches
                for r in range(1, R1):
                    for k in range(K):
                        k2 = (k + 1) % K
                        for i in range(FIN):
                            h = i / FIN
                            for j in range(1, FIN + 1):
                                g = j / FIN
                                p00, p01, p10, p11 = (1 - h) * (1 - g), h * (1 - g), (1 - h) * g, h * g
                                px = p00 * x[k, r - 1, 0] + p01 * x[k2, r - 1, 0] + p10 * x[k, r, 0] + p11 * x[k2, r, 0]
                                py = p00 * x[k, r - 1, 1] + p01 * x[k2, r - 1, 1] + p10 * x[k, r, 1] + p11 * x[k2, r, 1]
                                pz = p00 * x[k, r - 1, 2] + p01 * x[k2, r - 1, 2] + p10 * x[k, r, 2] + p11 * x[k2, r, 2]
                                libre = p10 * p10 + p11 * p11 + (p00 * p00 + p01 * p01 if r > 1 else 0.0)
                                for m in range(M):
                                    cx, cy, cz = _pousse(px, py, pz, a[m], b[m], ray[m, 0], ray[m, 1], marges[k, r - 1, i, j - 1, m])
                                    if cx == 0.0 and cy == 0.0 and cz == 0.0:
                                        continue
                                    cx /= libre; cy /= libre; cz /= libre
                                    x[k, r, 0] += p10 * cx; x[k, r, 1] += p10 * cy; x[k, r, 2] += p10 * cz
                                    x[k2, r, 0] += p11 * cx; x[k2, r, 1] += p11 * cy; x[k2, r, 2] += p11 * cz
                                    if r > 1:
                                        x[k, r - 1, 0] += p00 * cx; x[k, r - 1, 1] += p00 * cy; x[k, r - 1, 2] += p00 * cz
                                        x[k2, r - 1, 0] += p01 * cx; x[k2, r - 1, 1] += p01 * cy; x[k2, r - 1, 2] += p01 * cz
                                    px = p00 * x[k, r - 1, 0] + p01 * x[k2, r - 1, 0] + p10 * x[k, r, 0] + p11 * x[k2, r, 0]
                                    py = p00 * x[k, r - 1, 1] + p01 * x[k2, r - 1, 1] + p10 * x[k, r, 1] + p11 * x[k2, r, 1]
                                    pz = p00 * x[k, r - 1, 2] + p01 * x[k2, r - 1, 2] + p10 * x[k, r, 2] + p11 * x[k2, r, 2]
                        if x[k, r, 2] < sol:
                            x[k, r, 2] = sol
            for k in range(K):
                for r in range(1, R1):
                    n = 0.0
                    for e in range(3):
                        v[k, r, e] = (x[k, r, e] - prec[k, r, e]) / dt
                        n += v[k, r, e] ** 2
                    n = n ** 0.5
                    if n > 420.0:
                        for e in range(3):
                            v[k, r, e] *= 420.0 / n
        for k in range(K):
            for r in range(R1):
                for e in range(3):
                    out[f, k, r, e] = x[k, r, e]
    return out


def _jambes(rep, gab, R, P):
    """Volumes des jambes habillées, segment par segment : bouts (F, M, 3), rayons (M, 2) ; les mêmes au repos."""
    p = rep.p
    A, B, r, A0, B0 = [], [], [], [], []
    for c, s in (("l", 1.0), ("r", -1.0)):
        for os, suite in (("thigh", "calf"), ("calf", "foot"), ("foot", None)):
            i = RANG[f"{os}_{c}"]
            u = p[RANG[f"{suite}_{c}"]] - p[i] if suite else np.zeros(3)
            st = np.array(gab["jambe"][os])
            q = st[:, :1] * u + st[:, 1:4] * [s, 1, 1]
            for k in range(len(q) - 1):
                for L, L0, x in ((A, A0, q[k]), (B, B0, q[k + 1])):
                    L.append(P[:, i] + R[:, i] @ x)
                    L0.append(p[i] + x)
                r.append(st[[k, k + 1], 4])
    return np.stack(A, 1), np.stack(B, 1), np.array(r), np.array(A0), np.array(B0)


def etoffes(rep: Reprise, R, bassin, boucle=True, vitesse=0.0, marge=1.8, tours=3):
    """Os d'étoffe : huit chaînes lestées qui tombent, suivent le bassin et contournent les jambes.

    On simule l'anneau où le tissu tombe vraiment (`gabarits.json`), puis chaque os vise son bout d'anneau."""
    p = rep.p
    P = rep.place(R, bassin)
    F = len(R)
    pel = RANG["pelvis"]
    gab = GABARITS[rep.car.nom]
    bases = chaines(p)                                                                  # (K, 4, 3)
    rep0 = bases.copy()
    axe = bases[:, 0, :2].mean(0)
    retrait = np.array(gab["retrait"])[:, [0, 1, 2, 3, 4, 3, 2, 1]].T                     # (K, 3)
    rep0[:, 1:, :2] -= unitaire(rep0[:, 1:, :2] - axe) * retrait[..., None]
    L = np.linalg.norm(np.diff(rep0, axis=1), axis=2)
    ec = np.linalg.norm(rep0 - np.roll(rep0, -1, 0), axis=2)
    lim = bassin[:, None, None] + np.einsum("fij,krj->fkri", R[:, pel], rep0 - p[pel])
    # avant la première image, les jambes quittent la pose de repos : sinon celle qui est déjà loin commence hors de la jupe
    pre = 30
    R0 = np.repeat(R[:1], pre, 0)
    w = np.linspace(0, 1, pre)
    for c in "lr":
        for n in ("thigh", "calf", "foot", "ball"):
            i = RANG[f"{n}_{c}"]
            R0[:, i] = melange(np.repeat(R[:1, pel], pre, 0), R0[:, i], w * w * (3 - 2 * w))
    P0 = rep.place(R0, np.repeat(bassin[:1], pre, 0))
    capA, capB, ray, A0, B0 = _jambes(rep, gab, np.concatenate([R0, R]), np.concatenate([P0, P]))
    # au repos, aucune jambe ne pousse le tissu : chaque point garde en mémoire de combien il en est trop près
    h = np.arange(FIN)[:, None, None] / FIN
    g = np.arange(1, FIN + 1)[:, None] / FIN
    d = np.roll(rep0, -1, 0)
    points = (1 - g) * ((1 - h) * rep0[:, :-1, None, None] + h * d[:, :-1, None, None]) + g * ((1 - h) * rep0[:, 1:, None, None] + h * d[:, 1:, None, None])
    u = B0 - A0
    s = np.clip(((points[..., None, :] - A0) * u).sum(-1) / (u * u).sum(-1), 0, 1)
    jeu = np.linalg.norm(points[..., None, :] - A0 - s[..., None] * u, axis=-1) - (ray[:, 0] + (ray[:, 1] - ray[:, 0]) * s)
    marges = np.minimum(marge, jeu - 0.1)
    t = tours if boucle else 1
    suite = lambda avant, a: np.ascontiguousarray(np.concatenate([avant] + ([a] * t if boucle else [np.repeat(a[:1], 20, 0), a])))
    x = _chaines(suite(np.repeat(lim[:1], pre, 0), lim), L, ec, suite(capA[:pre], capA[pre:]), suite(capB[:pre], capB[pre:]), ray, marges, 8,
                 np.array([0.0, 0.9 * vitesse, 0.0]), np.array([1.0, 0.030, 0.010, 0.006]), 0.982, 1.0)
    x = x[-F:]
    if boucle:                                                  # dernier petit raccord
        n = min(6, F // 3)
        ecart = x[0] - (2 * x[-1] - x[-2])
        for k in range(n):
            x[F - n + k] += ecart * ((k + 1) / (n + 1)) ** 2 * 0.5
    for k in range(ETOFFE_TOURS):
        joint = bassin + R[:, pel] @ (bases[k, 0] - p[pel])
        for r in range(ETOFFE_RANGS):
            i = RANG[f"etoffe_{k}_{r}"]
            R[:, i] = rots_entre(R[:, pel] @ (rep0[k, r + 1] - bases[k, r]), x[:, k, r + 1] - joint) @ R[:, pel]
            joint = joint + R[:, i] @ (bases[k, r + 1] - bases[k, r])
    return R


# ---- du catalogue au clip ------------------------------------------------------------------------------------------------------
HAUT = [i for i, n in enumerate(NOMS) if n.split("_")[0] in ("spine", "neck", "head", "clavicle", "upperarm", "lowerarm", "hand", "prise", *DOIGTS)]
BRAS = [i for i in HAUT if NOMS[i].split("_")[0] not in ("spine", "neck", "head")]


def troncon(s: Prise, duree: float):
    """Le moment de la prise où l'on avance le plus droit, de face, d'un pas régulier et à pleine allure : (début, fin) en secondes."""
    n = min(int(duree * IPS), len(s.pos) - 2)
    p = gaussian_filter1d(s.pos[:, s.rang["root"], :2], 6, axis=0)
    v = np.gradient(p, axis=0) * IPS
    m = np.linalg.norm(v, axis=1)
    face = gaussian_filter1d((s.rot[:, s.rang["root"]] @ np.array([0, -1.0, 0]))[:, :2], 6, axis=0)
    de_face = (unitaire(face) * v).sum(1) / np.maximum(m, 1e-6)
    pleine = np.percentile(m, 85)
    meilleur = None
    for i in range(0, max(1, len(p) - n), 2):
        q = slice(i, i + n)
        d = p[i + n] - p[i]
        l = np.linalg.norm(np.diff(p[q], axis=0), axis=1).sum()
        note = (1 - np.linalg.norm(d) / max(l, 1e-6)) * 30 + m[q].std() / max(m[q].mean(), 1.0) * 2
        note += 12 * (1 - de_face[q].mean()) + 14 * abs(1 - m[q].mean() / max(pleine, 1.0))
        if meilleur is None or note < meilleur[0]:
            meilleur = note, i
    return meilleur[1] / IPS, meilleur[1] / IPS + n / IPS


BUSTE = [(RANG["spine_01"], 0.4), (RANG["spine_02"], 0.7), (RANG["spine_03"], 1.0), (RANG["neck_01"], 1.0), (RANG["head"], 1.0)]


def _autour(v):
    """Axe de hanche à hanche (vers la gauche) d'une direction, image par image."""
    h = unitaire(v * [1, 1, 0])
    return np.stack([-h[:, 1], h[:, 0], np.zeros(len(h))], -1)


def maintien(R, regard=None, buste=None):
    """Corrige le port moyen sans toucher au mouvement : `regard` et `buste` en degrés (0 = regard à l'horizon, buste droit)."""
    avant = np.array([0, -1.0, 0])
    if buste is not None:
        haut = unitaire(R[:, RANG["spine_03"], :, 2])
        av = unitaire((R[:, RANG["spine_03"]] @ avant) * [1, 1, 0])
        pench = np.degrees(np.arctan2((haut * av).sum(1), haut[:, 2])).mean()
        axe = _autour(av)
        bras = [i for i in BRAS if NOMS[i].split("_")[0] != "clavicle"]
        for i, k in BUSTE + [(RANG[f"clavicle_{c}"], 1.0) for c in "lr"] + [(i, 0.35) for i in bras]:
            R[:, i] = rots_axe(axe, np.full(len(R), np.radians(buste - pench) * k)) @ R[:, i]
    if regard is not None:
        f = R[:, RANG["head"]] @ avant
        ang = np.radians(regard - np.degrees(np.arcsin(np.clip(f[:, 2], -1, 1))).mean())
        for i, k in ((RANG["neck_01"], 0.45), (RANG["head"], 1.0)):
            g = R[:, i] @ avant
            R[:, i] = rots_axe(_autour(g), np.full(len(R), -ang * k)) @ R[:, i]
    return R


def compose(Rb, bb, Rh, os=HAUT, souple=0.5):
    """Jambes d'un geste, buste ou bras d'un autre. Le plus court est joué en boucle."""
    F = len(Rb)
    k = np.arange(F) % len(Rh)
    R = Rb.copy()
    f = lambda r: np.arctan2((r[:, RANG["pelvis"]] @ np.array([0, -1.0, 0]))[:, 0], -(r[:, RANG["pelvis"]] @ np.array([0, -1.0, 0]))[:, 1])
    a = np.unwrap(f(Rb)) - np.unwrap(f(Rh))[k]
    c, s = np.cos(a), np.sin(a)
    z = np.zeros_like(a)
    Y = np.stack([np.stack([c, -s, z], -1), np.stack([s, c, z], -1), np.stack([z, z, z + 1], -1)], -2)
    for i in os:
        r = Y @ Rh[k, i]
        R[:, i] = melange(Rb[:, i], r, souple) if NOMS[i] == "spine_01" else r
    return R, bb


class Atelier:
    """Fabrique les clips d'une carrure à partir des fiches de `gestes.json`."""

    def __init__(self, rep: Reprise, prises):
        self.rep, self.dossier, self._p = rep, Path(prises), {}

    def prise(self, nom) -> Prise:
        if nom not in self._p:
            self._p[nom] = lit(self.dossier / f"{nom}.glb")
        return self._p[nom]

    def brut(self, g: dict):
        s = self.prise(g["prise"])
        genre = g.get("genre", "boucle")
        de, a = g.get("de"), g.get("a")
        if de is None:
            de, a = troncon(s, g.get("fenetre", 4.5)) if genre == "avance" else (1.0, len(s.rot) / IPS - 1.0)
        R, b = self.rep.reprend(s, de, a, g.get("miroir", False))
        return R, b

    def fait(self, g: dict) -> Clip:
        genre = g.get("genre", "boucle")
        if genre == "additif":
            return self._ecart(g)
        R, b = self.brut(g)
        if genre == "avance":
            R, b = oriente(R, b, b[-1] - b[0])
        elif g.get("face") == "debut":
            f = (R[:10, RANG["pelvis"]] @ np.array([0, -1.0, 0])).mean(0)
            R, b = oriente(R, b, f)
        else:
            R, b = oriente(R, b)
        v = 0.0
        if genre != "une_fois":
            R, b, v, _ = boucle(R, b, duree=g.get("duree"), fondu=g.get("fondu", 8 if genre == "avance" else 14), avance=genre == "avance")
        boucle_ = genre != "une_fois"
        if "haut" in g:                                        # le buste ou les bras d'un autre geste
            h = dict(g["haut"])
            Rh, bh = oriente(*self.brut(h))
            if h.get("fige"):
                Rh = np.repeat(Rh[len(Rh) // 2][None], 2, 0)
            else:
                Rh, bh, _, _ = boucle(Rh, bh, duree=len(R) / IPS if h.get("cale") else h.get("duree"), fondu=14)
            R, b = compose(R, b, Rh, BRAS if h.get("bras_seuls") else HAUT)
        R = maintien(R, g.get("regard", -2 if genre == "avance" else None), g.get("buste"))
        if genre != "avance" and not g.get("assis") and self.rep.car.nom == "femme":
            R, b = self.rep.resserre(R, b, 30.0 * self.rep.car.hauteur / 165)
        b = b - [*b[:, :2].mean(0), 0] if genre != "une_fois" else b - [*b[0, :2], 0]
        if genre == "avance":
            R, b = self._appuis_avance(R, b, v)
        elif not g.get("assis"):
            R, b, _ = self.rep.pose_pieds(R, b, boucle_)
        else:
            R, b = self._assis(R, b, g["assis"], boucle_)
        m = g.get("mains", ["repos", "repos"])
        R = self.rep.mains(R, m[0], m[1], graine=len(R))
        R = self.rep.torsions(R)
        R = etoffes(self.rep, R, b, boucle_, v)
        return Clip(g["nom"], R, b, boucle_, v, g["prise"])

    def _ecart(self, g):
        """Un mouvement à ajouter à n'importe quel geste debout : le creux des genoux, le buste qui part, les bras qui s'ouvrent.

        Les pieds ne bougent pas ; la première image est la pose neutre, l'écart se mesure depuis elle."""
        R, b = self.brut(g)
        R, b = oriente(R[:1], b[:1])
        F = int(round(g["duree"] * IPS)) + 1
        R, b = np.repeat(R, F, 0), np.repeat(b - [*b[0, :2], 0], F, 0)
        R, b, _ = self.rep.pose_pieds(R, b, False)
        P = self.rep.place(R, b)
        t = np.arange(F) / IPS

        def courbe(nom):
            x = np.array(g.get(nom, [[0, 0], [1, 0]]), float)
            k = np.clip(np.searchsorted(x[:, 0], t, side="right") - 1, 0, len(x) - 2)
            w = np.clip((t - x[k, 0]) / (x[k + 1, 0] - x[k, 0]), 0, 1)
            return x[k, 1] + (x[k + 1, 1] - x[k, 1]) * w * w * (3 - 2 * w)
        b[:, 2] -= courbe("creux") * self.rep.car.hauteur / 172
        penche, ouvre = np.radians(courbe("penche")), np.radians(courbe("ouvre"))
        gauche = np.broadcast_to([1.0, 0, 0], (F, 3))            # l'axe des hanches : un angle positif jette le buste en avant
        for i, k in ((RANG["spine_01"], 0.35), (RANG["spine_02"], 0.7), (RANG["spine_03"], 1.0), (RANG["neck_01"], 0.6), (RANG["head"], 0.15)):
            R[:, i] = rots_axe(gauche, penche * k) @ R[:, i]
        for c, s in (("l", 1.0), ("r", -1.0)):
            R[:, RANG[f"clavicle_{c}"]] = rots_axe(gauche, penche) @ R[:, RANG[f"clavicle_{c}"]]
            for n, k in (("upperarm", 1.0), ("lowerarm", 1.25), ("hand", 1.1)):
                R[:, RANG[f"{n}_{c}"]] = rots_axe(np.broadcast_to([0, -1.0, 0], (F, 3)), s * ouvre * k) @ R[:, RANG[f"{n}_{c}"]]
        for c in "lr":
            Q = self.rep.place(R, b)
            self.rep._jambe(R, Q, c, P[:, RANG[f"foot_{c}"]])
        m = g.get("mains", ["repos", "repos"])
        R = self.rep.torsions(self.rep.mains(R, m[0], m[1], graine=1))
        for c in "lr":                                          # des doigts immobiles : leur souffle appartient au geste de dessous
            for f in DOIGTS:
                for k in (1, 2, 3):
                    i = RANG[f"{f}_0{k}_{c}"]
                    R[:, i] = R[:, RANG[f"hand_{c}"]] @ (R[0, RANG[f"hand_{c}"]].T @ R[0, i])
        for k in range(ETOFFE_TOURS):
            for r in range(ETOFFE_RANGS):
                R[:, RANG[f"etoffe_{k}_{r}"]] = R[:, RANG["pelvis"]]
        return Clip(g["nom"], R, b, False, 0.0, g["prise"], {"additif": True})

    def _appuis_avance(self, R, b, v):
        """En marchant sur place, un pied posé recule exactement à la vitesse du sol."""
        F = len(R)
        sol = np.zeros((F, 3))
        sol[:, 1] = -np.arange(F) * v / IPS                      # on rend au corps son avancée
        R3, b3 = np.concatenate([R] * 3), np.concatenate([b + sol + [0, -k * F * v / IPS, 0] for k in range(3)])
        R3, b3, _ = self.rep.pose_pieds(R3, b3, False)
        s = slice(F, 2 * F)
        return R3[s], b3[s] - sol - [0, -F * v / IPS, 0]

    def _assis(self, R, b, hauteur, boucle_):
        """Assis : le bassin à la bonne hauteur de siège, puis les pieds au sol."""
        P = self.rep.place(R, b)
        fesse = b[:, 2] - 9.5 * self.rep.car.hauteur / 172
        b = b + [0, 0, hauteur - float(np.median(fesse))]
        R, b2, _ = self.rep.pose_pieds(R, b, boucle_)
        # pose_pieds descend le bassin si les pieds ne touchent pas : on garde la hauteur du siège
        P = self.rep.place(R, b)
        for c in "lr":
            s = self.rep._semelles(R, P, c)
            d = np.zeros((len(R), 3))
            d[:, 2] = -s[..., 2].min(1)
            i = RANG[f"foot_{c}"]
            self.rep._jambe(R, P, c, P[:, i] + d)
        return R, b
