"""Recale le corps libre de droits sur le squelette du jeu et calcule ses poids de déformation."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter1d

from .base_humaine import NB_CORPS, BaseHumaine
from .squelette import Squelette

COTES = ("l", "r")
DOIGTS = ("thumb", "index", "middle", "ring", "pinky")
# (hauteur, profondeur du milieu du tronc) en centimètres, repère de l'atelier
MILIEU = ((84, -1.2), (90, -1.25), (96, -1.5), (102, -2.2), (108, -3.0), (114, -3.4), (120, -3.0), (126, -2.0),
          (132, -1.3), (138, -0.6), (144, -0.2), (150, 0.2), (156, -1.6), (162, -2.8), (168, -2.9), (180, -2.9))


def rotation_entre(a, b) -> np.ndarray:
    """Plus petite rotation qui amène la direction a sur la direction b."""
    a = np.asarray(a, float) / np.linalg.norm(a)
    b = np.asarray(b, float) / np.linalg.norm(b)
    v, c = np.cross(a, b), float(a @ b)
    if c < -0.999999:
        raise ValueError("directions opposées : rotation ambiguë")
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1.0 + c)


def rotation_axe(axe, angle) -> np.ndarray:
    x, y, z = np.asarray(axe, float) / np.linalg.norm(axe)
    c, s = np.cos(angle), np.sin(angle)
    return np.array([
        [c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
        [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
        [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)],
    ])


def kabsch(a, b) -> np.ndarray:
    """Rotation qui superpose au mieux le nuage a sur le nuage b (points correspondants)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    u, _, vt = np.linalg.svd((a - a.mean(0)).T @ (b - b.mean(0)))
    d = np.sign(np.linalg.det(vt.T @ u.T))
    return vt.T @ np.diag([1, 1, d]) @ u.T


class Affine:
    def __init__(self, m, src, dst):
        self.m, self.src, self.dst = np.asarray(m, float), np.asarray(src, float), np.asarray(dst, float)

    def __call__(self, p):
        return (p - self.src) @ self.m.T + self.dst


def segment(src0, src1, dst0, dst1, lateral, avant=None) -> Affine:
    """Transforme le segment source en segment cible : rotation, étirement le long de l'os, largeur choisie."""
    avant = np.eye(3) if avant is None else avant
    ds, dd = np.subtract(src1, src0), np.subtract(dst1, dst0)
    r = rotation_entre(avant @ ds, dd) @ avant
    axe = dd / np.linalg.norm(dd)
    k = np.linalg.norm(dd) / np.linalg.norm(ds)
    etire = lateral * np.eye(3) + (k - lateral) * np.outer(axe, axe)
    return Affine(etire @ r, src0, dst0)


class CorpsRecale:
    """Sommets du corps dans la pose de référence du jeu, avec les poids sur les os du jeu."""

    def __init__(self, base: BaseHumaine, squelette: Squelette, reglages: dict[str, float], carrure: float = 1.0):
        self.base, self.sq = base, squelette
        v = base.morphologie(reglages)
        j = base.articulations(v)
        noms, w = base.matrice_poids()
        self.noms_source, self.w_source = noms, w
        rang = {n: i for i, n in enumerate(noms)}
        m = squelette
        hs = (j["thigh_l"][0] + j["thigh_r"][0]) / 2
        hd = (m["thigh_l"] + m["thigh_r"]) / 2
        e = (m["neck_01"][2] - hd[2]) / (j["neck_01"][0][2] - hs[2])
        self.echelle = e

        def global_(p):
            return (np.asarray(p) - hs) * e + hd

        # Tronc : on ne décale que par tranches horizontales, pour ne jamais cisailler le volume.
        # Chaque tranche est centrée en profondeur sur MILIEU, mesuré sur le mannequin du jeu.
        q0 = global_(v[:NB_CORPS])
        centre = np.abs(q0[:, 0]) < 4.0
        zs = np.arange(84.0, 180.0, 4.0)
        milieu = []
        for z in zs:
            s = centre & (np.abs(q0[:, 2] - z) < 2.5)
            milieu.append((q0[s, 1].min() + q0[s, 1].max()) / 2 if s.sum() > 3 else np.nan)
        milieu = np.array(milieu)
        ok = np.isfinite(milieu)
        decal = np.interp(zs, *zip(*MILIEU)) - np.interp(zs, zs[ok], milieu[ok])
        decal = gaussian_filter1d(decal, 1.2, mode="nearest")
        epaule = m["upperarm_l"][0] / global_(j["upperarm_l"][0])[0]

        def tronc(p):
            q = global_(p)
            z = q[:, 2]
            r = q.copy()
            r[:, 0] *= np.interp(z, [96, 122, 138, 146, 152, 160], [0.95, 1.0, epaule, epaule, 1.02, 1.0])
            r[:, 1] += np.interp(z, zs, decal)
            r[:, 2] += np.interp(z, [93.5, 120, 143, 153, 161, 170], [0.0, 0.3, 1.0, 1.3, 2.0, 2.0])
            return r

        t = {n: tronc for n in ("Root", "pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head",
                                "clavicle_l", "clavicle_r")}
        larg = e * carrure
        for c in COTES:
            t[f"upperarm_{c}"] = segment(*j[f"upperarm_{c}"], m[f"upperarm_{c}"], m[f"lowerarm_{c}"], larg)
            t[f"lowerarm_{c}"] = segment(*j[f"lowerarm_{c}"], m[f"lowerarm_{c}"], m[f"hand_{c}"], larg)
            pts_s = [j[f"hand_{c}"][0]] + [j[f"{d}_01_{c}"][0] for d in DOIGTS[1:]]
            pts_d = [m[f"hand_{c}"]] + [m[f"{d}_01_{c}"] for d in DOIGTS[1:]]
            rm = kabsch(pts_s, pts_d)
            em = (np.linalg.norm(np.subtract(pts_d[2], pts_d[0])) / np.linalg.norm(np.subtract(pts_s[2], pts_s[0])))
            t[f"hand_{c}"] = Affine(rm * em, pts_s[0], pts_d[0])
            for d in DOIGTS:
                for k in (1, 2, 3):
                    s0, s1 = j[f"{d}_0{k}_{c}"]
                    d0 = m[f"{d}_0{k}_{c}"]
                    if k < 3:
                        d1 = m[f"{d}_0{k + 1}_{c}"]
                    else:
                        avant = m[f"{d}_03_{c}"] - m[f"{d}_02_{c}"]
                        d1 = d0 + avant / np.linalg.norm(avant) * np.linalg.norm(s1 - s0) * em
                    t[f"{d}_0{k}_{c}"] = segment(s0, s1, d0, d1, em, rm)
            t[f"thigh_{c}"] = segment(*j[f"thigh_{c}"], m[f"thigh_{c}"], m[f"calf_{c}"], larg)
            t[f"calf_{c}"] = segment(*j[f"calf_{c}"], m[f"calf_{c}"], m[f"foot_{c}"], larg)
            t[f"foot_{c}"] = segment(*j[f"foot_{c}"], m[f"foot_{c}"], m[f"ball_{c}"], e)
            s0, s1 = j[f"ball_{c}"]
            bout = m[f"ball_{c}"] + np.array([0.1 if c == "l" else -0.1, -1.0, 0.0]) * np.linalg.norm(s1 - s0) * e
            t[f"ball_{c}"] = segment(s0, s1, m[f"ball_{c}"], bout, e)
        sortie = np.zeros_like(v)
        for n, k in rang.items():
            actif = w[:, k] > 0
            if actif.any():
                sortie[actif] += w[actif, k:k + 1] * t[n](v[actif])
        orphelins = w.sum(1) < 1e-6
        sortie[orphelins] = tronc(v[orphelins])
        self.v_tout = sortie
        self.v = sortie[:NB_CORPS]
        self.f = base.f[base.f.max(1) < NB_CORPS]
        self.fuv = base.fuv[base.f.max(1) < NB_CORPS]
        self.uv = base.vt
        self.poids = self._poids_du_jeu()

    # ---- poids ----------------------------------------------------------------------------
    def _poids_du_jeu(self) -> dict[str, np.ndarray]:
        """Répartit les poids d'origine sur les os du jeu, os de torsion et colonne en cinq compris."""
        rang = {n: i for i, n in enumerate(self.noms_source)}
        w, v, m = self.w_source, self.v_tout, self.sq
        r: dict[str, np.ndarray] = {}

        def ajoute(nom, val):
            r[nom] = r.get(nom, 0) + val

        axe = w[:, [rang[n] for n in ("Root", "pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head") if n in rang]].sum(1)
        chaine = ("pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head")
        z = np.array([m[n][2] for n in chaine])
        z[0] = 90.0  # le bassin tient tout ce qui est sous la taille
        for n, p in zip(chaine, partage(v[:, 2], z, largeur=0.42)):
            ajoute(n, axe * p)
        for c in COTES:
            ajoute(f"clavicle_{c}", w[:, rang[f"clavicle_{c}"]])
            for os_, suite, torsions in (
                ("upperarm", "lowerarm", ("upperarm_{}", "upperarm_twist_01_{}", "upperarm_twist_02_{}")),
                ("lowerarm", "hand", ("lowerarm_{}", "lowerarm_twist_02_{}", "lowerarm_twist_01_{}")),
                ("thigh", "calf", ("thigh_{}", "thigh_twist_01_{}", "thigh_twist_02_{}")),
                ("calf", "foot", ("calf_{}", "calf_twist_02_{}", "calf_twist_01_{}")),
            ):
                total = w[:, rang[f"{os_}_{c}"]]
                a, b = m[f"{os_}_{c}"], m[f"{suite}_{c}"]
                s = (v - a) @ (b - a) / ((b - a) @ (b - a))
                for n, p in zip(torsions, partage(s, np.array([0.0, 1 / 3, 2 / 3]), largeur=0.5)):
                    ajoute(n.format(c), total * p)
            for n in ("hand", "foot", "ball"):
                ajoute(f"{n}_{c}", w[:, rang[f"{n}_{c}"]])
            for d in DOIGTS:
                for k in (1, 2, 3):
                    ajoute(f"{d}_0{k}_{c}", w[:, rang[f"{d}_0{k}_{c}"]])
        s = sum(r.values())
        return {n: np.where(s > 0, p / np.maximum(s, 1e-9), 0) for n, p in r.items()}


def partage(x, noeuds, largeur=0.5):
    """Partition de l'unité : chaque nœud règne après lui, avec une transition douce autour de chaque frontière.

    `largeur` est la part de l'intervalle voisin occupée par la transition.
    """
    x = np.asarray(x, float)
    n = len(noeuds)
    seuils = []
    for k in range(1, n):
        ecart = noeuds[k] - noeuds[k - 1]
        t = np.clip((x - (noeuds[k] - largeur * ecart)) / (2 * largeur * ecart), 0, 1)
        seuils.append(t * t * (3 - 2 * t))
    r = []
    for k in range(n):
        p = np.ones_like(x)
        if k > 0:
            p = p * seuils[k - 1]
        if k < n - 1:
            p = p * (1 - seuils[k])
        r.append(p)
    s = sum(r)
    return [p / np.maximum(s, 1e-9) for p in r]
