"""Ce qui pend d'un Titan vu de loin : mousse sous la mâchoire, le cou, le ventre, la queue, et le long du bord de la carapace.

Des mèches effilées, réunies en paquets inégaux avec des trous, plantées là où la peau regarde vers le bas. Une seule matière :
la planche de la ville, case « liane » ou « mousse ». Rien n'appelle Blender.

    m = pendre(corps)     -> {"P" (n,3), "T" (m,3), "N" (m,3,3), "UV" (m,3,2), "C" (n,4)}
"""
from __future__ import annotations

import math

import numpy as np

from ..ville.loin_planche import BANDES, CASE, LONG, SOLS

# pièce, où (x0, x1), jusqu'à quelle hauteur, normale au plus (z), paquets, longueurs, étalement
ZONES = {"ostrelle": (
    ("dos", (-560, 430), 345, -.30, 420, (9, 42), 2.4),                  # la frange du bord
    ("dos", (430, 560), 420, -.20, 130, (16, 62), 2.8),                  # le rideau de la nuque
    ("corps", (560, 800), 420, -.25, 120, (10, 40), 1.8),                # mâchoire et joues
    ("corps", (400, 560), 400, -.30, 130, (12, 46), 2.2),                # gorge et cou
    ("corps", (-430, 400), 205, -.62, 200, (8, 36), 2.4),                # ventre
    ("corps", (-800, -560), 340, -.35, 90, (8, 30), 1.6),                # queue
    ("plaques", (-800, 800), 400, -.35, 150, (5, 20), 1.4))}             # genoux, cornes, plaques
COTES, RANGS = 3, 6


def _bruit(p, graine, maille):
    """Un bruit de valeurs sans texture : lisse, de moyenne nulle, même valeur pour un même lieu."""
    q = p / maille
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)
    def h(a):
        n = (a[..., 0] * 73856093) ^ (a[..., 1] * 19349663) ^ (a[..., 2] * 83492791) ^ (graine * 2654435761)
        n = (n ^ (n >> 13)) * 1274126177 & 0x7FFFFFFF
        return (n ^ (n >> 16)) % 65536 / 32768 - 1
    r = 0.0
    for c in range(8):
        d = np.array([c & 1, c >> 1 & 1, c >> 2 & 1])
        r = r + h(i + d) * np.prod(np.where(d, f, 1 - f), -1)
    return r


def planter(m: dict, zone, al):
    """Des points d'attache tirés au hasard sur les triangles qui regardent vers le bas : positions et normales."""
    _, (x0, x1), zmax, nz, n, _, _ = zone
    P, T = m["P"], m["T"]
    c = P[T].mean(1)
    g = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    aire = np.linalg.norm(g, axis=1)
    g = g / np.maximum(aire, 1e-9)[:, None]
    poids = aire * (g[:, 2] < nz) * (c[:, 0] > x0) * (c[:, 0] < x1) * (c[:, 2] < zmax) * (c[:, 2] > 60)
    poids = poids * np.clip(_bruit(c, 7, 46.0) * 1.6 + .55, 0, 1)        # des touffes et des trous
    if poids.sum() <= 0:
        return np.zeros((0, 3)), np.zeros((0, 3))
    t = al.choice(len(T), n, p=poids / poids.sum())
    u = al.dirichlet((1, 1, 1), n)
    return np.einsum("ij,ijk->ik", u, P[T[t]]), g[t]


def pendre(corps: dict, titan="ostrelle", graine=3, vent=(-.35, .10)) -> dict:
    al = np.random.default_rng(graine)
    racines, longueurs, rayons, teintes = [], [], [], []
    for zone in ZONES[titan]:
        p, n = planter(corps[zone[0]], zone, al)
        if not len(p):
            continue
        l0, l1 = zone[5]
        l = l0 + (l1 - l0) * al.beta(1.3, 2.8, len(p))
        k = al.integers(4, 9, len(p))                                    # mèches par paquet
        i = np.repeat(np.arange(len(p)), k)
        d = al.normal(0, zone[6], (len(i), 3)) * (1, 1, .25)
        d -= n[i] * (d * n[i]).sum(1, keepdims=True)                      # on reste sur la peau
        racines.append(p[i] + d - n[i] * .5)
        longueurs.append(l[i] * al.uniform(.35, 1.05, len(i)))
        rayons.append(np.clip(l[i] * .036, .32, 1.3) * al.uniform(.6, 1.35, len(i)))
        teintes.append(np.repeat(al.random(len(p)) < .30, k))
    R, L, r0, clair = np.concatenate(racines), np.concatenate(longueurs), np.concatenate(rayons), np.concatenate(teintes)
    s, t = len(R), np.linspace(0, 1, RANGS + 1)
    onde, ph = al.uniform(.15, .5, (s, 2)), al.uniform(0, math.tau, (s, 2))
    axe = np.zeros((s, RANGS + 1, 3))
    axe[..., 2] = -L[:, None] * t
    for k in (0, 1):
        axe[..., k] = L[:, None] * vent[k] * .32 * t ** 2 + onde[:, k, None] * r0[:, None] * 2 * np.sin(5 * t + ph[:, k, None]) * t
    enfle = al.uniform(.72, 1.28, (s, RANGS + 1))                        # des épaississements : ce n'est pas une corde
    rayon = r0[:, None] * np.clip(1 - t, 0, 1) ** .75 * enfle * (.55 + .45 * np.minimum(1, t * 6))
    a = al.uniform(0, math.tau, s)[:, None, None] + math.tau * np.arange(COTES) / COTES + .5 * np.arange(RANGS + 1)[None, :, None]
    dehors = np.stack([np.cos(a), np.sin(a), np.full_like(a, .25)], -1)
    P = R[:, None, None] + axe[:, :, None] + dehors * (1, 1, 0) * rayon[..., None, None]
    N = dehors / np.linalg.norm(dehors, axis=-1, keepdims=True)
    nv = (RANGS + 1) * COTES
    j, c = np.meshgrid(np.arange(RANGS), np.arange(COTES), indexing="ij")
    j, c = j.ravel(), c.ravel()
    e = (c + 1) % COTES
    q = np.stack([(j + 1) * COTES + c, (j + 1) * COTES + e, j * COTES + e, j * COTES + c], 1)
    tri = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    rang = np.concatenate([np.stack([j + 1, j + 1, j], 1), np.stack([j + 1, j, j], 1)])
    col = np.concatenate([np.stack([c, c + 1, c + 1], 1), np.stack([c, c + 1, c], 1)])
    T = (tri[None] + nv * np.arange(s)[:, None, None]).reshape(-1, 3)
    case = np.where(clair, SOLS["mousse"], SOLS["liane"]) * CASE
    u = (case + 2 + al.uniform(0, 8, s))[:, None, None] + col[None] * 1.1
    v = 1.0 + (L[:, None, None] * rang[None] / RANGS * .55)
    v = np.minimum(v, 13.5)
    b = BANDES["sol"]
    UV = np.stack([u / LONG, 1 - (16 * (b + 1) - 1 - v) / LONG], -1).reshape(-1, 3, 2)
    C = np.zeros((s, RANGS + 1, COTES, 4))
    C[..., 0] = (.20 + .34 * t)[None, :, None]                           # sombre à la racine
    C[..., 1] = 1
    C[..., 2] = np.clip((120 - P[..., 2]) / 120, 0, 1) * .6 + .15 * t[None, :, None]
    P, N, C = P.reshape(-1, 3), N.reshape(-1, 3), C.reshape(-1, 4)
    ok = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) > 1e-7
    return {"P": P, "T": T[ok], "N": N[T[ok]], "UV": UV[ok], "C": C}
