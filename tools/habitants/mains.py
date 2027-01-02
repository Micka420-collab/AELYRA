"""Mains vues de près : ongles, petites peaux, plis des jointures, veines des anciens, crasse du métier.

La photo de peau ne donne que dix pixels par centimètre de main, et ses ongles bavent. Ici chaque détail est calculé sur
la main elle-même, doigt par doigt, à partir de ses os.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter

from .corps import NB_CORPS
from .squelette import RANG, unitaire

DOIGTS = ("thumb", "index", "middle", "ring", "pinky")


def _repere(e, doigt, c):
    """(départ de la dernière phalange, axe, côté, dessus, longueur, demi-largeur, jointures) d'un doigt."""
    os = lambda n: np.asarray(e.repos[RANG[f"{n}_{c}"]], float)
    p1, p2, p3, main = os(doigt + "_01"), os(doigt + "_02"), os(doigt + "_03"), os("hand")
    a = unitaire(p3 - p2)
    rad = unitaire(os("index_01") - os("pinky_01"))             # vers le pouce
    n = unitaire(np.cross(rad, os("middle_01") - main))
    dos = -np.sign((os("thumb_03") - main) @ n) * n
    if doigt == "thumb":
        dos = unitaire(0.45 * dos + rad)
    dos = unitaire(dos - (dos @ a) * a)
    w = e.w[:NB_CORPS, RANG[f"{doigt}_03_{c}"]] > 0.5
    q = e.vb[w] - p3
    cote = np.cross(a, dos)
    bout = (q @ a) > (q @ a).max() - 1.1
    mil = 0.5 * ((q[bout] @ cote).max() + (q[bout] @ cote).min())
    return p3, a, cote, dos, float((q @ a).max()), float(0.5 * np.ptp(q[bout] @ cote)), mil, (p1, p2, p3)


def peint(e, graine):
    """Renvoie `f(X, N, plein, lit, c, rel, rug)` : retouche couleur, relief et rugosité de l'image dépliée."""
    pr, age = e.r.get("peau", {}), e.r["corps"].get("age", .5)
    sale = pr.get("ongles", 0.25 if e.r["carrure"] == "enfant" else 0.12)
    enfant = e.r["carrure"] == "enfant"
    fort = float(np.clip((age - 0.5) / 0.4, 0, 1)) * (0.6 + 0.4 * e.r["corps"].get("sexe", 0)) + 0.25 * (e.r["corps"].get("muscle", .5) > .62)

    def f(X, N, plein, lit, c, rel, rug):
        w = e.w[:NB_CORPS]
        g = np.random.default_rng(graine + 3)
        H, W = plein.shape
        flou = None
        for cote_ in "lr":
            main = lit(w[:, [RANG[f"hand_{cote_}"]] + [RANG[f"{d}_0{k}_{cote_}"] for d in DOIGTS for k in (1, 2, 3)]].sum(1)) > 0.45
            if (main & plein).sum() < 400:
                continue
            i, j = np.nonzero(main & plein)
            y0, y1, x0, x1 = max(i.min() - 4, 0), i.max() + 5, max(j.min() - 4, 0), j.max() + 5
            z = np.s_[y0:y1, x0:x1]
            if flou is None:
                poids = gaussian_filter(plein.astype(float), 9) + 1e-3
                flou = np.dstack([gaussian_filter(c[..., k] * plein, 9) / poids for k in range(3)])
            m, x, n, col, r_, ru = main[z] & plein[z], X[z], N[z], c[z], rel[z], rug[z]
            moy = np.median(c[main & plein], axis=0)
            for d in DOIGTS:
                o, a, cote, dos, L, demi, mil, jo = _repere(e, d, cote_)
                doigt = m & (lit(w[:, [RANG[f"{d}_0{k}_{cote_}"] for k in (1, 2, 3)]].sum(1))[z] > 0.5)
                q = x - o
                s, h, up = q @ a, q @ cote - mil, n @ dos
                # jointures : trois plis en travers, un peu de rouge
                for p in jo[1:]:
                    u = (x - p) @ a
                    k = doigt * np.exp(-(u / 0.34) ** 2) * np.clip(up * 1.6, 0, 1)
                    onde = np.clip(np.cos(2 * np.pi * u / 0.17 + 1.3 * np.sin(h * 3 + g.uniform(0, 6))), 0, 1) ** 3
                    creux = k * onde * (0.35 if enfant else 0.7 + 0.5 * fort)
                    r_ -= 0.075 * creux
                    col *= 1 - creux[..., None] * np.array([0.10, 0.17, 0.19])
                    col *= 1 - (0.5 * k)[..., None] * np.array([0.0, 0.10, 0.10])
                # l'ongle : une plaque arrondie, posée dans sa gouttière
                la, lo = 0.74 * demi, 0.86 * min(1.12 * demi * 2 * 0.62, 1.25)
                zone = doigt & (s > L - 2.5 * lo - 0.3) & (up > 0.0)
                k = np.clip(gaussian_filter(zone.astype(float), 2.0) * 1.15, 0, 1)[..., None]
                grain = col - np.dstack([gaussian_filter(col[..., i], 1.6) for i in range(3)])
                col += k * (0.45 * flou[z] + 0.55 * moy + 0.6 * grain - col)            # efface l'ongle flou de la photo, garde son grain
                r_ *= 1 - 0.9 * k[..., 0]
                v = (s - (L - 0.10 - lo / 2)) / (lo / 2)                       # -1 à la racine, 1 au bord libre
                u = h / (la * (1 - 0.10 * np.clip(v, 0, 1)))
                rond = (np.abs(u) ** 3.2 + np.abs(v) ** 3.6) ** (1 / 3.4)     # 1 sur le contour
                px = 1.0 / max(float(np.median(np.abs(np.gradient(rond, axis=1))[zone])) if zone.any() else 1.0, 1e-4)
                vu = zone * np.clip(up * 2.2, 0, 1)
                plaque = vu * np.clip((1 - rond) * px * 0.9 + 0.5, 0, 1)
                bord = vu * np.exp(-((rond - 1.06) / 0.10) ** 2)
                teint = 0.42 * moy * [1.05, 1.0, 1.0] + 0.58 * np.array([.66, .43, .36]) * min(1.0, 0.55 + 1.3 * moy.mean())
                lune = np.clip(1 - ((u / 0.75) ** 2 + ((v + 1.0) / 0.42) ** 2), 0, 1)
                libre = np.clip((v - 0.80) * 9, 0, 1)
                ton = teint + (np.array([.80, .68, .60]) * (0.6 + 0.4 * min(moy.mean() * 2.5, 1)) - teint) * np.clip(0.45 * lune + 0.75 * libre, 0, 1)[..., None]
                ton = ton * (1 + 0.05 * np.cos(u * 21 + 1.0))[..., None]
                noir = np.clip(sale * (1.35 * np.clip((v - 0.84) * 9, 0, 1) + 0.9 * np.clip((rond - 0.90) * 9, 0, 1)), 0, 0.92)[..., None]
                ton = ton * (1 - noir) + np.array([.030, .024, .018]) * noir
                col += plaque[..., None] * (ton - col)
                k = np.clip(bord * (0.42 + 0.9 * sale), 0, 0.85)[..., None]
                col += k * (col * [0.62, 0.45, 0.42] * (1 - 0.6 * sale) - col)
                r_ += 0.055 * plaque - 0.05 * bord
                ru += plaque * (0.34 + 0.25 * sale - ru)
            # veines et tendons du dos de la main
            if fort > 0.1:
                os = lambda b: np.asarray(e.repos[RANG[f"{b}_{cote_}"]], float)
                dos = _repere(e, "middle", cote_)[3]
                k0 = m * np.clip(n @ dos * 1.8 - 0.3, 0, 1) * (lit(w[:, RANG[f"hand_{cote_}"]])[z] > 0.5)
                for b0, b1 in (("index", "middle"), ("middle", "ring"), ("ring", "pinky"), ("index", "index")):
                    t = np.linspace(0, 1, 30)[:, None]
                    p0, p1 = 0.5 * (os(b0 + "_01") + os(b1 + "_01")), os("hand") + g.uniform(-0.9, 0.9) * _repere(e, "middle", cote_)[2]
                    l = p0 * (1 - t) + p1 * t + (0.34 * np.sin(2 * np.pi * t * g.uniform(0.8, 1.5) + g.uniform(0, 6))) * _repere(e, "middle", cote_)[2]
                    y, xx = np.nonzero(k0 > 0.02)
                    if not len(y):
                        continue
                    pts = x[y, xx]
                    w_ = pts[:, None] - l[None]
                    w_ -= (w_ @ dos)[..., None] * dos
                    dist = np.linalg.norm(w_, axis=-1).min(1)
                    veine = np.zeros(m.shape)
                    veine[y, xx] = np.exp(-(dist / 0.16) ** 2) * k0[y, xx]
                    r_ += 0.17 * min(fort, 1.0) * veine
                    col *= 1 - (0.75 * min(fort, 1.0) * veine)[..., None] * np.array([0.26, 0.13, 0.03])
        return c, rel, rug

    return f
