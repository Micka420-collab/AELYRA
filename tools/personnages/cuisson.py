# SPDX-License-Identifier: GPL-3.0-or-later
"""Cuisson analytique : le maillage léger est déplié, puis chaque pixel interroge la pièce d'origine.

Aucune projection approximative d'un modèle dense sur un modèle léger : une plaque connaît sa forme exacte
en tout point (u, v), une pièce organique est retrouvée par un seul lancer de rayon.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from numba import njit, prange
from scipy.ndimage import distance_transform_edt

from .maillage import croix2, unitaire
from .pieces import Leger, Piece


# ---- rangement des îlots ----------------------------------------------------------------------------
@dataclass
class Tranche:
    """Une pièce dans un jeu de textures : ses sommets légers et leur place dans l'image."""
    piece: Piece
    leger: Leger
    uv: np.ndarray            # (n, 2) dans [0, 1], origine en bas à gauche
    affines: np.ndarray       # (îlots, 2, 3) : plan (cm) -> uv


@dataclass
class Jeu:
    nom: str
    tranches: list[Tranche] = field(default_factory=list)
    texels_par_cm: float = 0.0
    remplissage: float = 0.0


DENSITE_ZONE = (1.0, 0.85, 0.50)   # face visible, chant, revers


def range_ilots(nom, pieces, marge=1.5, qualite=1.0, cache=None) -> Jeu:
    """Place tous les îlots d'un jeu de textures dans un carré, sans jamais les étirer.

    `cache` : dossier où garder le résultat, retrouvé tant que les îlots n'ont pas changé.
    """
    import hashlib
    from .rangement import range_carre
    legers = [p.leger(qualite) for p in pieces]
    ilots, qui = [], []
    for i, (p, l) in enumerate(zip(pieces, legers)):
        for k in range(int(l.ilot.max()) + 1):
            m = l.ilot == k
            d = p.densite * DENSITE_ZONE[int(l.zone[m][0])]
            rang = np.full(len(l.v), -1)
            rang[m] = np.arange(m.sum())
            ilots.append((l.plan[m] * d, rang[l.t[m[l.t[:, 0]]]]))
            qui.append((i, k, m, d))
    h = hashlib.sha256(f"{marge}".encode())
    for a, t in ilots:
        h.update(np.round(a, 4).astype(np.float32).tobytes())
        h.update(t.astype(np.int32).tobytes())
    f = None if cache is None else cache / f"uv_{nom}_{h.hexdigest()[:16]}.npz"
    if f is not None and f.exists():
        z = np.load(f)
        mats, taux = list(z["mats"]), float(z["taux"])
    else:
        mats, taux = range_carre(ilots, marge)
        if f is not None:
            np.savez(f, mats=np.array(mats), taux=taux)
    j = Jeu(nom, texels_par_cm=float(np.hypot(*mats[0][:, 0])), remplissage=taux)
    for p, l in zip(pieces, legers):
        j.tranches.append(Tranche(p, l, np.zeros((len(l.v), 2)), np.zeros((int(l.ilot.max()) + 1, 2, 3))))
    for (i, k, m, d), a in zip(qui, mats):
        a = a * [d, d, 1.0]
        x = j.tranches[i]
        x.affines[k] = a
        x.uv[m] = x.leger.plan[m] @ a[:, :2].T + a[:, 2]
    if min(x.uv.min() for x in j.tranches) < 0 or max(x.uv.max() for x in j.tranches) > 1:
        raise RuntimeError(f"un îlot du jeu {nom} dépasse de l'image")
    return j


# ---- balayage des triangles dans l'image ----------------------------------------------------------------
@njit(cache=True)
def _balaye(uv, t, taille, tri, bar, debord):
    """Chaque pixel reçoit son triangle ; `debord` pixels de marge au bord des îlots."""
    n = 0
    dist = np.full((taille, taille), 1e9)
    for k in range(len(t)):
        x0, y0 = uv[t[k, 0], 0] * taille - 0.5, uv[t[k, 0], 1] * taille - 0.5
        x1, y1 = uv[t[k, 1], 0] * taille - 0.5, uv[t[k, 1], 1] * taille - 0.5
        x2, y2 = uv[t[k, 2], 0] * taille - 0.5, uv[t[k, 2], 1] * taille - 0.5
        a = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(a) < 1e-9:
            continue
        l0 = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 / abs(a)
        l1 = ((x0 - x2) ** 2 + (y0 - y2) ** 2) ** 0.5 / abs(a)
        l2 = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 / abs(a)
        for i in range(max(0, int(np.floor(min(y0, y1, y2) - debord))), min(taille, int(np.ceil(max(y0, y1, y2) + debord)) + 1)):
            for j in range(max(0, int(np.floor(min(x0, x1, x2) - debord))), min(taille, int(np.ceil(max(x0, x1, x2) + debord)) + 1)):
                b0 = ((x1 - j) * (y2 - i) - (x2 - j) * (y1 - i)) / a
                b1 = ((x2 - j) * (y0 - i) - (x0 - j) * (y2 - i)) / a
                b2 = 1.0 - b0 - b1
                e = max(0.0, -b0 / l0, -b1 / l1, -b2 / l2)    # pixels hors du triangle
                if e <= debord and e < dist[i, j]:
                    if tri[i, j] < 0:
                        n += 1
                    dist[i, j] = e
                    tri[i, j] = k
                    bar[i, j, 0], bar[i, j, 1], bar[i, j, 2] = b0, b1, b2
    return n


@dataclass
class Pixels:
    """Les pixels couverts par une tranche, dans l'ordre de `ij`."""
    ij: np.ndarray
    tri: np.ndarray
    bar: np.ndarray


def balaye(jeu: Jeu, taille: int, debord=1.0):
    """Numéro de triangle et barycentriques par pixel, toutes tranches confondues (lignes comptées depuis le bas)."""
    uv = np.concatenate([x.uv for x in jeu.tranches])
    dec = np.cumsum([0] + [len(x.uv) for x in jeu.tranches])
    t = np.concatenate([x.leger.t + d for x, d in zip(jeu.tranches, dec)])
    tri = np.full((taille, taille), -1, np.int64)
    bar = np.zeros((taille, taille, 3))
    _balaye(uv, t, taille, tri, bar, debord)
    r = []
    dt = np.cumsum([0] + [len(x.leger.t) for x in jeu.tranches])
    for i in range(len(jeu.tranches)):
        m = (tri >= dt[i]) & (tri < dt[i + 1])
        ij = np.argwhere(m)
        r.append(Pixels(ij, tri[m] - dt[i], bar[m]))
    return r, tri >= 0


# ---- base tangente de référence (MikkTSpace, comme Unreal) -------------------------------------------------
def tangentes(v, n, t, uv):
    """Tangente et signe par coin de triangle, calculés par Blender avec l'algorithme commun aux moteurs."""
    import bpy
    me = bpy.data.meshes.new("tmp_tan")
    me.from_pydata(np.asarray(v, float).tolist(), [], np.asarray(t).tolist())
    c = me.uv_layers.new(name="UV")
    c.data.foreach_set("uv", np.asarray(uv, np.float32)[t.ravel()].ravel())
    me.normals_split_custom_set_from_vertices(np.asarray(n, float).tolist())
    me.calc_tangents(uvmap="UV")
    k = len(me.loops)
    a, s = np.empty(k * 3, np.float32), np.empty(k, np.float32)
    me.loops.foreach_get("tangent", a)
    me.loops.foreach_get("bitangent_sign", s)
    ordre = np.empty(k, np.int32)
    me.loops.foreach_get("vertex_index", ordre)
    if len(me.polygons) != len(t) or not np.array_equal(ordre, np.asarray(t).ravel()):
        raise RuntimeError("Blender a réordonné les triangles")
    bpy.data.meshes.remove(me)
    return a.reshape(-1, 3, 3).astype(float), s.reshape(-1, 3).astype(float)


def vers_tangent(nw, n, tg, sg):
    """Normale du monde vers l'espace tangent, sans renormaliser la base, comme le nuanceur du moteur."""
    b = sg[:, None] * np.cross(n, tg)
    m = np.stack([tg, b, n], -1)                 # colonnes T, B, N
    det = np.linalg.det(m)
    r = np.where((np.abs(det) > 1e-6)[:, None], np.linalg.solve(np.where((np.abs(det) > 1e-6)[:, None, None], m, np.eye(3)), nw[..., None])[..., 0], [[0, 0, 1.0]])
    r = unitaire(r)
    r[:, 2] = np.maximum(r[:, 2], 0.02)
    return unitaire(r)


# ---- occlusion ambiante ---------------------------------------------------------------------------------------
_SCENE = {}


def _travail_occlusion(a):
    cle, i0, i1, rayons, portee, graine = a
    from .rayons import Tireur
    sc = _SCENE[cle]
    if "tireur" not in sc:
        sc["tireur"] = Tireur(sc["v"], sc["t"])
    p, n = sc["p"][i0:i1], sc["n"][i0:i1]
    rng = np.random.default_rng(graine + i0)
    t1 = unitaire(np.cross(n, np.where(np.abs(n[:, 2:3]) < 0.9, [[0, 0, 1.0]], [[1.0, 0, 0]])))
    t2 = np.cross(n, t1)
    dec = rng.random((len(p), 2))
    somme = np.zeros(len(p))
    or_ = 0.6180339887498949
    for k in range(rayons):
        a_ = np.mod((k + 0.5) / rayons + dec[:, 0], 1.0)
        b_ = np.mod(k * or_ + dec[:, 1], 1.0) * 2 * np.pi
        r = np.sqrt(a_)
        z = np.sqrt(np.maximum(1 - a_, 1e-4))
        d = (r * np.cos(b_))[:, None] * t1 + (r * np.sin(b_))[:, None] * t2 + z[:, None] * n
        tri, _, loin = sc["tireur"].tire(p, d, portee)
        # une surface lointaine assombrit moins qu'une surface proche
        somme += np.where(tri >= 0, np.clip(1 - (loin / portee), 0, 1) ** 0.75, 0.0)
    return i0, 1 - somme / rayons


def occlusion(v, t, p, n, rayons=48, portee=16.0, decalage=0.16, processus=4, graine=3):
    """Part de ciel visible depuis chaque point, 0 à 1. Résultat identique d'une exécution à l'autre."""
    import multiprocessing as mp
    cle = len(_SCENE)
    _SCENE[cle] = {"v": v, "t": t, "p": p + n * decalage, "n": n}
    pas = 20000
    lots = [(cle, i, min(i + pas, len(p)), rayons, portee, graine) for i in range(0, len(p), pas)]
    r = np.ones(len(p))
    with mp.get_context("fork").Pool(processus) as pool:
        for i0, x in pool.imap_unordered(_travail_occlusion, lots):
            r[i0:i0 + len(x)] = x
    del _SCENE[cle]
    return r


# ---- images -----------------------------------------------------------------------------------------------------
def etale(img, plein, marge=12):
    """Prolonge les bords des îlots pour que les mipmaps ne tirent pas le fond."""
    d, (i, j) = distance_transform_edt(~plein, return_indices=True)
    r = img.copy()
    m = ~plein & (d <= marge * 3)
    r[m] = img[i[m], j[m]]
    loin = ~plein & ~m
    if loin.any():
        r[loin] = np.median(img[plein], axis=0)
    return r


def flou(x, plein, sigma):
    """Flou gaussien qui ignore les pixels hors îlot."""
    from scipy.ndimage import gaussian_filter
    w = gaussian_filter(plein.astype(np.float32), sigma)
    if x.ndim == 2:
        return np.where(plein, gaussian_filter(np.where(plein, x, 0).astype(np.float32), sigma) / np.maximum(w, 1e-4), 0)
    return np.stack([flou(x[..., k], plein, sigma) for k in range(x.shape[2])], -1)


def moitie(x):
    """Moyenne 2 x 2 (suréchantillonnage)."""
    return 0.25 * (x[::2, ::2] + x[1::2, ::2] + x[::2, 1::2] + x[1::2, 1::2])


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def octets(x):
    return (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)


# ---- normales et courbure lues dans l'image ------------------------------------------------------------------------
@njit(parallel=True, cache=True)
def _normales_image(P, ide, signe, lisse_, fixe, pas):
    """Normale vraie par différences entre pixels voisins du même îlot ; repli sur la normale lisse."""
    h, l = ide.shape
    r = lisse_.copy()
    for i in prange(h):
        for j in range(l):
            k = ide[i, j]
            if k < 0 or fixe[i, j]:
                continue
            a = np.zeros(3)
            b = np.zeros(3)
            na = nb = 0
            for s in (-1, 1):
                if 0 <= j + s < l and ide[i, j + s] == k and not fixe[i, j + s]:
                    na += 1
                    for c in range(3):
                        a[c] += s * (P[i, j + s, c] - P[i, j, c])
                if 0 <= i + s < h and ide[i + s, j] == k and not fixe[i + s, j]:
                    nb += 1
                    for c in range(3):
                        b[c] += s * (P[i + s, j, c] - P[i, j, c])
            if na == 0 or nb == 0:
                continue
            la = (a[0] ** 2 + a[1] ** 2 + a[2] ** 2) ** 0.5 / na
            lb = (b[0] ** 2 + b[1] ** 2 + b[2] ** 2) ** 0.5 / nb
            if la > 9 * pas or lb > 9 * pas:
                continue
            x, y, z = a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]
            n = (x * x + y * y + z * z) ** 0.5
            if n < 1e-12:
                continue
            s_ = signe[i, j] / n
            x, y, z = x * s_, y * s_, z * s_
            if x * lisse_[i, j, 0] + y * lisse_[i, j, 1] + z * lisse_[i, j, 2] < 0.12:
                continue
            r[i, j, 0], r[i, j, 1], r[i, j, 2] = x, y, z
    return r


@njit(parallel=True, cache=True)
def _courbure(P, N, ide):
    """Courbure moyenne signée (1/cm), positive sur les arêtes saillantes."""
    h, l = ide.shape
    r = np.zeros((h, l), np.float32)
    for i in prange(1, h - 1):
        for j in range(1, l - 1):
            k = ide[i, j]
            if k < 0:
                continue
            s, m = 0.0, 0
            for di, dj in ((0, 1), (1, 0)):
                if ide[i + di, j + dj] == k and ide[i - di, j - dj] == k:
                    d2 = nd = 0.0
                    for c in range(3):
                        dp = P[i + di, j + dj, c] - P[i - di, j - dj, c]
                        nd += dp * (N[i + di, j + dj, c] - N[i - di, j - dj, c])
                        d2 += dp * dp
                    if d2 > 1e-12:
                        s += nd / d2
                        m += 1
            if m:
                r[i, j] = s / m
    return r


@njit(parallel=True, cache=True)
def _en_tangent(nw, n, tg, sg):
    """Normale du monde vers l'espace tangent avec la base T, B, N non renormalisée du moteur."""
    m = len(nw)
    r = np.zeros((m, 3), np.float32)
    for i in prange(m):
        t0, t1, t2 = tg[i]
        n0, n1, n2 = n[i]
        b0, b1, b2 = sg[i] * (n1 * t2 - n2 * t1), sg[i] * (n2 * t0 - n0 * t2), sg[i] * (n0 * t1 - n1 * t0)
        w0, w1, w2 = nw[i]
        det = t0 * (b1 * n2 - b2 * n1) + t1 * (b2 * n0 - b0 * n2) + t2 * (b0 * n1 - b1 * n0)
        if abs(det) < 1e-9:
            r[i, 2] = 1.0
            continue
        x = (w0 * (b1 * n2 - b2 * n1) + w1 * (b2 * n0 - b0 * n2) + w2 * (b0 * n1 - b1 * n0)) / det
        y = (w0 * (n1 * t2 - n2 * t1) + w1 * (n2 * t0 - n0 * t2) + w2 * (n0 * t1 - n1 * t0)) / det
        z = (w0 * (t1 * b2 - t2 * b1) + w1 * (t2 * b0 - t0 * b2) + w2 * (t0 * b1 - t1 * b0)) / det
        k = (x * x + y * y + z * z) ** 0.5
        if not k > 1e-9:
            r[i, 2] = 1.0
            continue
        x, y, z = x / k, y / k, z / k
        if z < 0.03:                       # une normale ne peut pas passer derrière la surface
            q = ((1 - 0.03 ** 2) / max(x * x + y * y, 1e-12)) ** 0.5
            x, y, z = x * q, y * q, 0.03
        r[i, 0], r[i, 1], r[i, 2] = x, y, z
    return r


# ---- cuisson d'un jeu de textures ------------------------------------------------------------------------------------
def cuit(jeu: Jeu, scenes: dict, taille=2048, sur=2, pas_occlusion=4, rayons=48, graine=7, journal=None):
    """Renvoie les images finales (lignes du haut vers le bas) : couleur + alpha, normale DirectX, occlusion/rugosité/métal."""
    import cv2

    from .bruits import lisse
    from .matieres import Contexte, peint
    n = taille * sur
    dire = journal or (lambda *_: None)
    pixels, plein = balaye(jeu, n, debord=1.5)
    pos, nl, nt = (np.zeros((n, n, 3), np.float32) for _ in range(3))
    ide = np.full((n, n), -1, np.int32)
    signe = np.zeros((n, n), np.float32)
    fixe = np.zeros((n, n), bool)
    masques, k0 = [], 0
    for x, q in zip(jeu.tranches, pixels):
        l = x.leger
        t = l.t[q.tri]
        i, j = q.ij.T
        P, N, m, f = x.piece.releve(l, q.tri, q.bar)
        pos[i, j], nl[i, j], fixe[i, j] = P, N, f
        nt[i, j] = (l.n[t] * q.bar[..., None]).sum(1)
        ide[i, j] = k0 + l.ilot[t[:, 0]]
        a = croix2(x.uv[l.t[:, 1]] - x.uv[l.t[:, 0]], x.uv[l.t[:, 2]] - x.uv[l.t[:, 0]])
        signe[i, j] = np.sign(a)[q.tri]
        masques.append({k: v.astype(np.float32) for k, v in m.items()})
        k0 += int(l.ilot.max()) + 1
    dire("relief relevé")
    pas = 1.0 / (jeu.texels_par_cm * n)
    nv = _normales_image(pos, ide, signe, nl, fixe, pas)
    # courbure fine (usure des arêtes) puis large (plis, volumes)
    fin = _courbure(pos, unitaire(flou(nv, plein, 0.9 * sur) + 1e-9).astype(np.float32), ide)
    fin = flou(fin, plein, 0.6 * sur)
    large = _courbure(pos, unitaire(flou(nv, plein, 6.0 * sur) + 1e-9).astype(np.float32), ide)
    large = flou(large, plein, 3.0 * sur)
    dire("normales et courbure")
    # occlusion, à résolution réduite
    s = pas_occlusion
    petit = np.ones((n // s, n // s), np.float32)
    couvert = np.zeros((n // s, n // s), bool)
    dec = s // 2
    par_scene: dict[str, list] = {}
    for x, q in zip(jeu.tranches, pixels):
        g = (q.ij[:, 0] % s == dec) & (q.ij[:, 1] % s == dec)
        par_scene.setdefault(getattr(x.piece, "scene", "tout"), []).append(q.ij[g])
    for cle, lots in par_scene.items():
        ij = np.concatenate(lots)
        v, t = scenes[cle]
        a = occlusion(v, t, pos[ij[:, 0], ij[:, 1]].astype(float), unitaire(nl[ij[:, 0], ij[:, 1]].astype(float)), rayons=rayons, graine=graine)
        petit[ij[:, 0] // s, ij[:, 1] // s] = a
        couvert[ij[:, 0] // s, ij[:, 1] // s] = True
    petit = flou(petit, couvert, 0.8)
    petit = etale(petit, couvert, 6)
    ao = np.clip(cv2.resize(petit, (n, n), interpolation=cv2.INTER_LINEAR), 0, 1)
    dire("occlusion")
    base, orm = np.zeros((n, n, 4), np.float32), np.zeros((n, n, 3), np.float32)
    ntg = np.zeros((n, n, 3), np.float32)
    for r, (x, q, m) in enumerate(zip(jeu.tranches, pixels, masques)):
        l = x.leger
        t = l.t[q.tri]
        i, j = q.ij.T
        c = Contexte(pos[i, j].astype(float), nv[i, j].astype(float), ao[i, j].astype(float), lisse(fin[i, j], 0.9, 4.5), lisse(-fin[i, j], 0.7, 3.8),
                     np.clip(large[i, j] * 1.6, -1, 1).astype(float), m, l.zone[t[:, 0]], graine + 100 * r)
        b, ru, me, al = peint(x.piece.matiere, c, x.piece.rivets())
        if not (np.isfinite(b).all() and np.isfinite(ru).all() and np.isfinite(al).all()):
            raise RuntimeError(f"{x.piece.nom} : couleur invalide")
        # léger assombrissement des recoins et du bas du corps : guide l'œil vers le visage et la braise
        b = b * (0.72 + 0.28 * c.ao)[:, None]
        base[i, j, :3], base[i, j, 3] = b, al
        orm[i, j] = np.column_stack([c.ao, ru, me])
        tg, sg = tangentes(l.v, l.n, l.t, x.uv)
        tp = (tg[q.tri] * q.bar[..., None]).sum(1)
        ntg[i, j] = _en_tangent(c.N, nt[i, j].astype(float), tp, sg[q.tri, 0])
        if not np.isfinite(ntg[i, j]).all():
            raise RuntimeError(f"{x.piece.nom} : {(~np.isfinite(ntg[i, j]).all(1)).sum()} normales invalides (N {(~np.isfinite(c.N).all(1)).sum()}, "
                               f"T {(~np.isfinite(tp).all(1)).sum()}, P {(~np.isfinite(c.P).all(1)).sum()})")
    dire("matières")
    base, orm, ntg = etale(base, plein, 8 * sur), etale(orm, plein, 8 * sur), etale(ntg, plein, 8 * sur)
    ntg[~plein & (np.abs(ntg).sum(-1) == 0)] = (0, 0, 1)
    while sur > 1:
        base, orm, ntg = moitie(base), moitie(orm), moitie(ntg)
        sur //= 2
    # une normale moyennée raccourcit : ce relief perdu devient de la rugosité
    lon = np.linalg.norm(ntg, axis=-1)
    orm[..., 1] = np.sqrt(np.clip(orm[..., 1] ** 2 + 0.35 * np.clip(1 - lon, 0, 0.5), 0, 1))
    ntg = ntg / np.maximum(lon, 1e-6)[..., None]
    im_n = np.stack([ntg[..., 0], -ntg[..., 1], ntg[..., 2]], -1) * 0.5 + 0.5      # vert vers le bas : convention DirectX
    im_b = np.concatenate([srgb(base[..., :3]), base[..., 3:]], -1)
    return {"BC": octets(im_b)[::-1], "N": octets(im_n)[::-1], "ORM": octets(orm)[::-1]}


__all__ = ["cuit", "Jeu", "Tranche", "Pixels", "range_ilots", "balaye", "tangentes", "vers_tangent", "occlusion", "etale", "flou", "moitie", "srgb", "octets", "prange"]
