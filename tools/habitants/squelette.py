"""Squelette des habitants : le nôtre, du bassin aux doigts, avec des os d'étoffe pour les jupes et les pans.

Aucune donnée d'Epic : les articulations viennent du corps CC0. Les noms suivent l'usage d'Unreal pour
que ses outils (visée de tête, cinématique inverse) les reconnaissent.

Toutes les orientations de repos sont alignées sur le monde : la rotation d'un os est donc directement
celle que subit la peau. Trois carrures existent (homme, femme, enfant) ; les corps d'une même carrure
partagent exactement le même squelette, donc les mêmes gestes.
"""
from __future__ import annotations

import numpy as np

from .corps import NB_CORPS, Base, Corps, Silhouette

DOIGTS = ("thumb", "index", "middle", "ring", "pinky")
ETOFFE_TOURS, ETOFFE_RANGS = 8, 3          # huit chaînes autour de la taille, trois os chacune


def _liste():
    o = [("root", None), ("pelvis", "root"), ("spine_01", "pelvis"), ("spine_02", "spine_01"), ("spine_03", "spine_02"),
         ("neck_01", "spine_03"), ("head", "neck_01")]
    for c in "lr":
        o += [(f"clavicle_{c}", "spine_03"), (f"upperarm_{c}", f"clavicle_{c}"), (f"upperarm_twist_01_{c}", f"upperarm_{c}"),
              (f"lowerarm_{c}", f"upperarm_{c}"), (f"lowerarm_twist_01_{c}", f"lowerarm_{c}"), (f"hand_{c}", f"lowerarm_{c}")]
        for d in DOIGTS:
            o += [(f"{d}_01_{c}", f"hand_{c}"), (f"{d}_02_{c}", f"{d}_01_{c}"), (f"{d}_03_{c}", f"{d}_02_{c}")]
        o.append((f"prise_{c}", f"hand_{c}"))
        o += [(f"thigh_{c}", "pelvis"), (f"calf_{c}", f"thigh_{c}"), (f"foot_{c}", f"calf_{c}"), (f"ball_{c}", f"foot_{c}")]
    for k in range(ETOFFE_TOURS):
        for r in range(ETOFFE_RANGS):
            o.append((f"etoffe_{k}_{r}", "pelvis" if r == 0 else f"etoffe_{k}_{r - 1}"))
    return o


OS = _liste()
NOMS = [n for n, _ in OS]
RANG = {n: i for i, n in enumerate(NOMS)}
PARENTS = np.array([-1 if p is None else RANG[p] for _, p in OS])
CORPS = [n for n in NOMS if not n.startswith(("etoffe", "prise")) and "twist" not in n]

CARRURES = {
    "homme": Silhouette(1.0, age=0.5, taille=0.515, proportions=0.6),
    "femme": Silhouette(0.0, age=0.5, taille=0.54, proportions=0.6),
    "enfant": Silhouette(0.5, age=0.19, taille=0.49),
}


# ---- rotations ---------------------------------------------------------------------------------
def unitaire(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


def rot_axe(axe, angle):
    """Rotation de `angle` radians autour de `axe` (une matrice)."""
    x, y, z = unitaire(axe)
    c, s = np.cos(angle), np.sin(angle)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + s * k + (1 - c) * (k @ k)


def rot_entre(a, b):
    """Plus courte rotation qui amène la direction a sur b."""
    a, b = unitaire(a), unitaire(b)
    v, c = np.cross(a, b), float(a @ b)
    if c < -0.999999:
        p = unitaire(np.cross(a, [1, 0, 0] if abs(a[0]) < 0.9 else [0, 1, 0]))
        return 2 * np.outer(p, p) - np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def rots_axe(axes, angles):
    """`rot_axe` pour n axes (unitaires) et n angles."""
    a = np.asarray(axes, float)
    z = np.zeros(len(a))
    k = np.stack([np.stack([z, -a[:, 2], a[:, 1]], -1), np.stack([a[:, 2], z, -a[:, 0]], -1), np.stack([-a[:, 1], a[:, 0], z], -1)], -2)
    return np.eye(3) + np.sin(angles)[:, None, None] * k + (1 - np.cos(angles))[:, None, None] * (k @ k)


def rots_entre(a, b):
    """`rot_entre` pour n couples de directions."""
    a, b = unitaire(a), unitaire(b)
    a, b = np.broadcast_arrays(a, b)
    v, c = np.cross(a, b), (a * b).sum(1)
    z = np.zeros(len(a))
    k = np.stack([np.stack([z, -v[:, 2], v[:, 1]], -1), np.stack([v[:, 2], z, -v[:, 0]], -1), np.stack([-v[:, 1], v[:, 0], z], -1)], -2)
    r = np.eye(3) + k + (k @ k) / np.maximum(1 + c, 1e-9)[:, None, None]
    for i in np.nonzero(c < -0.99999)[0]:
        r[i] = rot_entre(a[i], b[i])
    return r


class Ossature:
    """Positions de repos des articulations (cm) et déformation de la peau."""

    def __init__(self, repos: np.ndarray):
        self.repos = np.asarray(repos, float)
        self.parents = PARENTS

    def place(self, rot: np.ndarray, bassin: np.ndarray | None = None, etoffe: np.ndarray | None = None) -> np.ndarray:
        """Positions des articulations pour des rotations globales `rot` (n, 3, 3) ; `bassin` : position du pelvis ;
        `etoffe` (24, 3) : place des os d'étoffe quand ils suivent une simulation."""
        p = np.empty_like(self.repos)
        for i, q in enumerate(self.parents):
            if q < 0:
                p[i] = self.repos[i]
            else:
                p[i] = p[q] + rot[q] @ (self.repos[i] - self.repos[q])
            if i == 1 and bassin is not None:
                p[i] = bassin
        if etoffe is not None:
            p[ETOFFE] = etoffe
        return p

    def peau(self, v, indices, poids, rot, pos) -> np.ndarray:
        """Déformation linéaire : `indices` et `poids` (n, k)."""
        d = pos - np.einsum("nij,nj->ni", rot, self.repos)
        r = np.zeros_like(v)
        for k in range(indices.shape[1]):
            i, w = indices[:, k], poids[:, k:k + 1]
            r += w * (np.einsum("nij,nj->ni", rot[i], v) + d[i])
        return r


def herite(rot_locales: dict[str, np.ndarray]) -> np.ndarray:
    """Rotations globales : chaque os suit son parent, puis ajoute la rotation (globale) donnée."""
    r = np.empty((len(NOMS), 3, 3))
    for i, (n, _) in enumerate(OS):
        q = PARENTS[i]
        base = np.eye(3) if q < 0 else r[q]
        r[i] = rot_locales.get(n, np.eye(3)) @ base
    return r


# ---- poids de la peau ------------------------------------------------------------------------------
def poids_corps(base: Base, repos: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Poids CC0 de MakeHuman, plus les os de torsion : la main tourne sans essorer l'avant-bras."""
    noms, w0 = base.matrice_poids()
    w = np.zeros((len(v), len(NOMS)))
    for k, n in enumerate(noms):
        w[:, RANG["root" if n == "Root" else n]] += w0[:, k]
    for c in "lr":
        for os, fin, tor, sens in (("lowerarm", "hand", "lowerarm_twist_01", 1), ("upperarm", "lowerarm", "upperarm_twist_01", -1)):
            a, b = repos[RANG[f"{os}_{c}"]], repos[RANG[f"{fin}_{c}"]]
            t = np.clip(((v - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
            part = np.clip((t - 0.25) / 0.75, 0, 1) if sens > 0 else np.clip((0.75 - t) / 0.75, 0, 1)
            i, j = RANG[f"{os}_{c}"], RANG[f"{tor}_{c}"]
            w[:, j] = w[:, i] * part
            w[:, i] *= 1 - part
    return w


ETOFFE = [RANG[f"etoffe_{k}_{r}"] for k in range(ETOFFE_TOURS) for r in range(ETOFFE_RANGS)]


def poids_pans(repos, x):
    """Poids (n, 24) d'un vêtement long sur les os d'étoffe, et leur somme (n,) : 0 à la taille, 1 sous les hanches."""
    z = [repos[RANG[f"etoffe_0_{j}"]][2] for j in range(ETOFFE_RANGS)]
    a = np.mod(np.arctan2(x[:, 0], repos[RANG["pelvis"]][1] - x[:, 1]), 2 * np.pi) / (2 * np.pi / ETOFFE_TOURS)
    i0 = np.floor(a).astype(int) % ETOFFE_TOURS
    s = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))
    fr = s(a - np.floor(a))
    prise = s((z[0] + 1.0 - x[:, 2]) / 11.0)
    b1, b2 = s((z[1] + 6.0 - x[:, 2]) / 12.0), s((z[2] + 5.0 - x[:, 2]) / 10.0)
    rangs = np.column_stack([1 - b1, b1 * (1 - b2), b1 * b2]) * prise[:, None]
    w, q = np.zeros((len(x), ETOFFE_TOURS * ETOFFE_RANGS)), np.arange(len(x))
    for j in range(ETOFFE_RANGS):
        w[q, i0 * ETOFFE_RANGS + j] += (1 - fr) * rangs[:, j]
        w[q, (i0 + 1) % ETOFFE_TOURS * ETOFFE_RANGS + j] += fr * rangs[:, j]
    return w, prise


def quatre(w: np.ndarray, n: int = 4):
    """Garde les `n` plus forts poids, remet la somme à 1."""
    i = np.argsort(-w, axis=1)[:, :n]
    p = np.take_along_axis(w, i, 1)
    p[p < 0.008] = 0
    s = p.sum(1, keepdims=True)
    vide = s[:, 0] < 1e-6
    p[vide, 0] = 1.0
    i[vide, 0] = RANG["pelvis"]
    return i, p / np.where(s < 1e-6, 1.0, s)


def paumes(p: np.ndarray):
    """Par main : (vers les doigts, vers l'index, vers l'intérieur de la paume) ; et l'axe sur lequel chaque doigt se ferme."""
    paume, axes = {}, {}
    for c in "lr":
        m = p[RANG[f"hand_{c}"]]
        d = unitaire(p[RANG[f"middle_01_{c}"]] - m)
        lat = p[RANG[f"index_01_{c}"]] - p[RANG[f"pinky_01_{c}"]]
        n = unitaire(np.cross(d, lat))
        courbe = p[RANG[f"middle_03_{c}"]] - p[RANG[f"middle_01_{c}"]]
        pouce = p[RANG[f"thumb_03_{c}"]] - m
        if (courbe @ n) + 0.5 * (pouce @ n) < 0:
            n = -n
        paume[c] = (d, unitaire(lat - (lat @ d) * d), n)
        for f in DOIGTS:
            df = unitaire(p[RANG[f"{f}_03_{c}"]] - p[RANG[f"{f}_01_{c}"]])
            axes[f"{f}_{c}"] = unitaire(np.cross(df, n if f != "thumb" else unitaire(0.35 * n - 0.95 * paume[c][1])))
    return paume, axes


def ramasse(repos, v, w) -> np.ndarray:
    """Place de chaque point (cm) sur quelqu'un de ramassé : assis, dos rond, coudes pliés, doigts fermés, orteils levés, étoffe au vent.

    Un maillage qu'on allège doit garder sa forme ici aussi : une jambe de pantalon, droite au repos, se réduisait à des planches de la cuisse au mollet."""
    x = np.array([1.0, 0.0, 0.0])
    r = {f"spine_0{k}": rot_axe(x, 0.2) for k in (1, 2, 3)}
    for c in "lr":
        r |= {f"{n}_{c}": rot_axe(x, a) for n, a in (("thigh", -1.45), ("calf", 1.5), ("ball", -0.6), ("upperarm", -0.9), ("lowerarm", -1.4), ("hand", 0.5))}
    for k in range(ETOFFE_TOURS):
        t = 2 * np.pi * k / ETOFFE_TOURS
        r |= {f"etoffe_{k}_{j}": rot_axe([-np.cos(t), -np.sin(t), 0.0], a) for j, a in enumerate((0.7, 0.4, -1.0))}
    r, o = herite(r), Ossature(repos)
    for cle, ax in paumes(o.repos)[1].items():
        f, c = cle.split("_")
        for j in (1, 2, 3):
            r[RANG[f"{f}_0{j}_{c}"]] = r[RANG[f"hand_{c}"]] @ rot_axe(ax, (0.45 if f == "thumb" else 1.0) * j)
    i, p = quatre(w)
    return o.peau(np.asarray(v, float), i, p, r, o.place(r))


# ---- pose de repos ---------------------------------------------------------------------------------
def _articulations(corps: Corps) -> np.ndarray:
    """Une position par os, dans la pose d'origine du corps CC0 (bras écartés, coudes pliés)."""
    p = np.zeros((len(NOMS), 3))
    o = corps.os
    for n in NOMS:
        if n in o:
            p[RANG[n]] = o[n][0]
    for c in "lr":
        p[RANG[f"upperarm_twist_01_{c}"]] = o[f"upperarm_{c}"][0]
        p[RANG[f"lowerarm_twist_01_{c}"]] = 0.5 * (o[f"lowerarm_{c}"][0] + o[f"hand_{c}"][0])
        paume = 0.5 * (o[f"index_01_{c}"][0] + o[f"ring_01_{c}"][0])
        p[RANG[f"prise_{c}"]] = paume
    # les vertèbres CC0 longent le dos : on les ramène au milieu du tronc, là où le corps plie
    return p


def _pose_naturelle(p: np.ndarray) -> np.ndarray:
    """Rotations qui font passer de la pose d'origine à une attente naturelle : bras bas, coudes souples, pieds rapprochés."""
    r = {}
    for c, s in (("l", 1.0), ("r", -1.0)):
        e, k, m, d = (p[RANG[f"{n}_{c}"]] for n in ("upperarm", "lowerarm", "hand", "middle_01"))
        bas = np.array([s * np.cos(np.radians(54)), 0.0, -np.sin(np.radians(54))])
        r1 = rot_entre(k - e, bas)
        r[f"upperarm_{c}"] = r1
        avant = unitaire(np.array([s * 0.42, -0.26, -0.87]))
        r2 = rot_entre(r1 @ (m - k), avant)
        r[f"lowerarm_{c}"] = r2
        r3 = rot_entre(r2 @ r1 @ (d - m), unitaire(np.array([s * 0.30, -0.30, -0.90])))
        r[f"hand_{c}"] = r3
        h, g, f = (p[RANG[f"{n}_{c}"]] for n in ("thigh", "calf", "foot"))
        r4 = rot_entre(f - h, unitaire(np.array([s * 0.035, (f - h)[1] / np.linalg.norm(f - h), -1.0])))
        r[f"thigh_{c}"] = r4
        r[f"foot_{c}"] = r4.T                          # la semelle reste à plat
    return herite(r)


class Carrure:
    """Le squelette commun à tous les hommes, toutes les femmes ou tous les enfants."""

    def __init__(self, base: Base, nom: str):
        self.nom = nom
        corps = Corps(base, CARRURES[nom])
        p = _articulations(corps)
        rot = _pose_naturelle(p)
        pos = Ossature(p).place(rot)
        v = Ossature(p).peau(corps.v, *quatre(poids_corps(base, p, corps.v)), rot, pos)
        pos[1:, 2] -= v[:NB_CORPS, 2].min()
        self._etoffe(pos)
        self.ossature = Ossature(pos)
        self.hauteur = float(v[:NB_CORPS, 2].max() - v[:NB_CORPS, 2].min())

    @property
    def repos(self) -> np.ndarray:
        return self.ossature.repos

    def _etoffe(self, pos: np.ndarray):
        """Huit chaînes en éventail, de la taille au mollet : l'os k regarde vers l'angle k × 45° (0 = devant)."""
        b, g = pos[RANG["pelvis"]], 0.5 * (pos[RANG["calf_l"]] + pos[RANG["calf_r"]])
        cheville = pos[RANG["foot_l"]][2]
        z = [b[2] + 0.04 * b[2], 0.5 * (b[2] + g[2]), g[2] - 0.05 * (g[2] - cheville)]
        larg = abs(pos[RANG["thigh_l"]][0])
        for k in range(ETOFFE_TOURS):
            a = 2 * np.pi * k / ETOFFE_TOURS
            for r in range(ETOFFE_RANGS):
                rayon = larg * (1.25 + 0.55 * r)
                pos[RANG[f"etoffe_{k}_{r}"]] = [rayon * np.sin(a), b[1] - 0.85 * rayon * np.cos(a), z[r]]

    def habille(self, base: Base, corps: Corps):
        """Amène un corps quelconque sur le squelette commun : sommets (tout le maillage), poids denses.

        Chaque os est tourné puis étiré pour rejoindre le sien : deux hommes de gabarits différents finissent avec
        les mêmes articulations, donc les mêmes gestes, sans que leurs pieds glissent.
        """
        p = _articulations(corps)
        rot = _pose_naturelle(p)
        w = poids_corps(base, p, corps.v)
        w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
        vide = w.sum(1) < 0.5
        w[vide, RANG["pelvis"]] = 1.0
        cible = self.repos
        enfant = {}
        for i, q in enumerate(PARENTS):
            n = NOMS[i]
            if q >= 0 and not n.startswith(("etoffe", "prise")) and "twist" not in n:
                enfant.setdefault(q, []).append(i)
        r = np.zeros_like(corps.v)
        for i, n in enumerate(NOMS):
            if w[:, i].max() < 1e-6:
                continue
            ref = RANG[n.replace("_twist_01", "")] if "twist" in n else i
            a0, a1 = p[ref], cible[ref]
            m = rot[ref]
            fils = enfant.get(ref, [])
            suite = {"pelvis": "spine_01", "spine_03": "neck_01", "hand_l": "middle_01_l", "hand_r": "middle_01_r"}.get(NOMS[ref])
            f = RANG[suite] if suite else (fils[0] if fils else None)
            if f is not None:
                d0, d1 = rot[ref] @ (p[f] - a0), cible[f] - a1
                l0, l1 = np.linalg.norm(d0), np.linalg.norm(d1)
                m = rot_entre(d0, d1) @ rot[ref]
                u = unitaire(d1)
                m = (np.eye(3) + (l1 / l0 - 1) * np.outer(u, u)) @ m
            r += w[:, i:i + 1] * ((corps.v - a0) @ m.T + a1)
        r[:, 2] -= r[:NB_CORPS, 2].min()
        return r, w
