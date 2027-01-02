"""Chute d'un corps rigide sur un sol plat : rebonds, frottement et balancement calculés, jamais dessinés à la main.

Sert à la mort d'une bête à coque et à tout ce qui tombe d'un boss. Même départ, même résultat. Unités : centimètres,
secondes ; la masse vaut 1 et ne compte pas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numba import njit

from .mouvement import GRAVITE, pose4


@dataclass(frozen=True)
class Solide:
    """Un corps : des points de sa peau, son centre de gravité et son inertie (diagonale), dans son propre repère."""
    points: np.ndarray
    centre: np.ndarray
    inertie: np.ndarray

    @classmethod
    def coque(cls, points, centre=None, part=1.0) -> "Solide":
        """Inertie d'une ellipse pleine aux dimensions des points. `part` allège les bords : 1 = plein, 1,6 = creux."""
        p = np.asarray(points, float)
        c = 0.5 * (p.min(0) + p.max(0)) if centre is None else np.asarray(centre, float)
        a, b, h = 0.5 * np.ptp(p, axis=0)
        return cls(p, c, np.diag([b * b + h * h, a * a + h * h, a * a + b * b]) / 5 * part)


@njit(cache=True)
def _integre(p, inertie, x0, r0, v0, w0, duree, dt, cadence, raideur, perte, mu, roule, g):
    """Petits pas, tout en nombres simples : pas un tableau créé dans la boucle."""
    n, np_ = int(round(duree * cadence)) + 1, p.shape[0]
    pas = int(round(1.0 / (cadence * dt)))
    xs, rs, appuis = np.zeros((n, 3)), np.zeros((n, 3, 3)), np.zeros(n)
    ia, ib, ic = inertie[0], inertie[1], inertie[2]
    x, y, z = x0[0], x0[1], x0[2]
    vx, vy, vz = v0[0], v0[1], v0[2]
    r, q = r0.copy(), np.zeros((3, 3))
    # rotation comptée dans les axes du corps, où l'inertie ne change pas
    wa, wb, wc = (r[0, 0] * w0[0] + r[1, 0] * w0[1] + r[2, 0] * w0[2], r[0, 1] * w0[0] + r[1, 1] * w0[1] + r[2, 1] * w0[2],
                  r[0, 2] * w0[0] + r[1, 2] * w0[1] + r[2, 2] * w0[2])
    for i in range(n):
        xs[i, 0], xs[i, 1], xs[i, 2] = x, y, z
        rs[i] = r
        total = 0.0
        for _ in range(pas):
            touche = 0
            for k in range(np_):
                if z + r[2, 0] * p[k, 0] + r[2, 1] * p[k, 1] + r[2, 2] * p[k, 2] < 0:
                    touche += 1
            fx, fy, fz, mx, my, mz, charge = 0.0, 0.0, -g, 0.0, 0.0, 0.0, 0.0
            if touche:
                wx = r[0, 0] * wa + r[0, 1] * wb + r[0, 2] * wc
                wy = r[1, 0] * wa + r[1, 1] * wb + r[1, 2] * wc
                wz = r[2, 0] * wa + r[2, 1] * wb + r[2, 2] * wc
                for k in range(np_):
                    qz = r[2, 0] * p[k, 0] + r[2, 1] * p[k, 1] + r[2, 2] * p[k, 2]
                    h = -(z + qz)
                    if h <= 0:
                        continue
                    qx = r[0, 0] * p[k, 0] + r[0, 1] * p[k, 1] + r[0, 2] * p[k, 2]
                    qy = r[1, 0] * p[k, 0] + r[1, 1] * p[k, 1] + r[1, 2] * p[k, 2]
                    ux, uy, uz = vx + wy * qz - wz * qy, vy + wz * qx - wx * qz, vz + wx * qy - wy * qx
                    nz = (raideur * h - perte * uz * min(1.0, h / 0.4)) / max(touche, 3)
                    if nz <= 0:
                        continue
                    t = mu * nz / max(math.sqrt(ux * ux + uy * uy), 3.0)      # frottement sec, adouci sous 3 cm/s
                    tx, ty = -t * ux, -t * uy
                    fx, fy, fz = fx + tx, fy + ty, fz + nz
                    mx, my, mz = mx + qy * nz - qz * ty, my + qz * tx - qx * nz, mz + qx * ty - qy * tx
                    charge += nz
            total += charge
            vx, vy, vz = vx + dt * fx, vy + dt * fy, vz + dt * fz
            ma = r[0, 0] * mx + r[1, 0] * my + r[2, 0] * mz
            mb = r[0, 1] * mx + r[1, 1] * my + r[2, 1] * mz
            mc = r[0, 2] * mx + r[1, 2] * my + r[2, 2] * mz
            k = 1.0 - min(roule * charge / g * dt, 0.5)
            wa, wb, wc = (k * (wa + dt * (ma - wb * wc * (ic - ib)) / ia), k * (wb + dt * (mb - wc * wa * (ia - ic)) / ib),
                          k * (wc + dt * (mc - wa * wb * (ib - ia)) / ic))
            x, y, z = x + dt * vx, y + dt * vy, z + dt * vz
            a = math.sqrt(wa * wa + wb * wb + wc * wc) * dt
            if a > 1e-12:
                ex, ey, ez, sa, ca = wa * dt / a, wb * dt / a, wc * dt / a, math.sin(a), 1.0 - math.cos(a)
                for j in range(3):                                            # r = r · tour(e, a)
                    l0, l1, l2 = r[j, 0], r[j, 1], r[j, 2]
                    d = l0 * ex + l1 * ey + l2 * ez
                    q[j, 0] = l0 + sa * (l1 * ez - l2 * ey) + ca * (d * ex - l0)
                    q[j, 1] = l1 + sa * (l2 * ex - l0 * ez) + ca * (d * ey - l1)
                    q[j, 2] = l2 + sa * (l0 * ey - l1 * ex) + ca * (d * ez - l2)
                for j in range(3):
                    for l in range(3):
                        r[j, l] = q[j, l]
        # la rotation reste une rotation
        for j in range(3):
            for l in range(j):
                d = r[0, j] * r[0, l] + r[1, j] * r[1, l] + r[2, j] * r[2, l]
                for m in range(3):
                    r[m, j] -= d * r[m, l]
            d = math.sqrt(r[0, j] ** 2 + r[1, j] ** 2 + r[2, j] ** 2)
            for m in range(3):
                r[m, j] /= d
        appuis[i] = total / pas / g
    return xs, rs, appuis


def tombe(s: Solide, depart: np.ndarray, vitesse, rotation, duree, cadence, raideur=60000.0, perte=700.0, mu=0.55, roule=2.2) -> tuple[np.ndarray, np.ndarray]:
    """Lance le corps depuis `depart` (matrice globale) et le suit. `rotation` en degrés par seconde, axes du monde.

    `raideur` et `perte` font le rebond, `mu` le frottement, `roule` l'arrêt du balancement. Renvoie les matrices
    globales, une par image, et la charge au sol, en poids du corps : son plus haut point est l'instant du choc.
    """
    r = np.array(depart[:3, :3], float, order="C")
    x = depart[:3, 3] + r @ s.centre
    xs, rs, charge = _integre(np.ascontiguousarray(s.points - s.centre), np.diag(s.inertie).copy(), x, r, np.asarray(vitesse, float),
                              np.radians(np.asarray(rotation, float)), float(duree), 1 / 9600, int(cadence), raideur, perte, mu, roule, GRAVITE)
    # un corps lâché ne remonte jamais au-dessus de ce que son élan de départ lui permet ; sinon le sol lui a donné de l'énergie
    w = np.radians(np.asarray(rotation, float))
    plafond = x[2] + (np.sum(np.square(vitesse)) + w @ r @ s.inertie @ r.T @ w) / (2 * GRAVITE)
    if not (np.isfinite(xs).all() and np.isfinite(rs).all()) or xs[:, 2].max() > plafond + 1.0:
        raise RuntimeError("la chute a divergé : baisser la raideur")
    return np.stack([pose4(a, b - a @ s.centre) for a, b in zip(rs, xs)]), charge
