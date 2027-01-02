"""Le reviens-vite « La Ponctuelle », et l'embarcadère où elle accoste.

La barque est une cosse. Sa coque est bordée à clins comme une graine côtelée, sa quille est un long os clair qui se finit en
volute à la proue, et ce sont ses lanternes qui la portent : elles ne pendent pas aux vergues, elles tirent dessus, chacune au bout
de sa ficelle, comme autant de petits ballons d'air chaud. Le mât ne fait que les guider ; les haubans, tendus vers le bas, tiennent
la coque sous la grappe.

Repère : +X vers la proue, pont à z = 0, pivot au centre du pont. Le passeur tient la barre à l'arrière. On embarque par les deux
bords, au milieu, dans une coupée large de 1,80 m ; à Ostrelle, c'est le bord +Y qui regarde le quai.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import Forge, cercle, lineaire, lisser, rotation, unitaire
from .quais_outils import *  # noqa: F401,F403

# ------------------------------------------------------------------------------------------------ les lignes d'eau
X0, X1 = -6.35, 6.10                               # de l'étambot à l'étrave
COUPEE = 0.92                                      # demi-largeur de la coupée
#           part   demi-bau  plat-bord  quille
_LIGNES = np.array([
    (0.00, 0.05, 2.05, 1.30), (0.07, 0.62, 1.66, 0.20), (0.17, 1.30, 1.28, -0.78), (0.32, 1.95, 1.02, -1.52), (0.48, 2.24, 0.95, -1.82),
    (0.63, 2.14, 1.03, -1.72), (0.76, 1.70, 1.30, -1.24), (0.88, 0.96, 1.84, -0.30), (0.95, 0.42, 2.36, 0.72), (1.00, 0.05, 2.86, 1.72)])
_L = lisser(_LIGNES, 200)
_FI = 1.13 * PI / 2                                # la section dépasse le quart de tour : le haut de la coque rentre un peu
_P = 1.12


def _ligne(t, k):
    return np.interp(t, _L[:, 0], _L[:, k])


def _part(x):
    return (np.asarray(x, float) - X0) / (X1 - X0)


def _s_de(t, z):
    """Où la coque passe la hauteur z, à la part t : 0 = la quille, 1 = le plat-bord."""
    zs, zk = _ligne(t, 2), _ligne(t, 3)
    return np.arccos(np.clip((zs - np.asarray(z, float)) / (zs - zk), 0, 1) ** (1 / _P)) / _FI


def _coque(t, s, h=0.0):
    """Un point du bord +Y. `h` : décalage vers le dehors, en mètres."""
    t, s = np.broadcast_arrays(np.asarray(t, float), np.asarray(s, float))
    b, zs, zk = _ligne(t, 1), _ligne(t, 2), _ligne(t, 3)

    def yz(q):
        a = q * _FI
        c = np.cos(a)
        return b * np.sin(a), zs - (zs - zk) * np.sign(c) * np.abs(c) ** _P
    y, z = yz(s)
    if np.ndim(h) or h:
        (y0, z0), (y1, z1) = yz(s - 0.01), yz(s + 0.01)
        dy, dz = y1 - y0, z1 - z0
        n = np.maximum(np.hypot(dy, dz), 1e-6)
        y, z = y + dz / n * h, z - dy / n * h
    return X0 + (X1 - X0) * t, y, z


def _bord(t, z, h=0.0):
    """La demi-largeur de la coque à la hauteur z."""
    return _coque(t, _s_de(t, z), h)[1]


def _miroir(f: Forge):
    """Les deux bords : ce qu'on y pose est modelé à +Y."""
    for s in (1, -1):
        with f.repere((0, 0, 0), 0, (1, s, 1)):
            yield s


VIRURES = 9
COUPE_S = 6 / VIRURES                              # les trois dernières virures s'ouvrent à la coupée
TA, TB = float(_part(-COUPEE)), float(_part(COUPEE))


def _coque_bordee(f: Forge):
    d = f.detail
    teintes = np.random.default_rng(5).uniform(0.74, 1.0, VIRURES + 1)
    n = 24
    for s in _miroir(f):
        if d >= 2:
            _coque_de_loin(f)
            continue
        for k in range(VIRURES):
            s0, s1 = k / VIRURES, (k + 1) / VIRURES
            peinte = k == VIRURES - 1
            f.matiere("toile" if peinte else "bois_sombre", INDIGO if peinte else lineaire("#FFF0E2") * teintes[k])
            for a, b in ((0.0, TA), (TB, 1.0)) if k >= 6 else ((0.0, 1.0),):
                m = max(4, round(n * (b - a)))
                f.nappe(lambda u, v: _coque(b + (a - b) * u, s0 + (s1 - s0) * v, 0.05 * (1 - v)), m, 1)
                if k:
                    f.nappe(lambda u, v: _coque(b + (a - b) * u, s0, 0.05 * v), m, 1)          # le chant du clin
        # Le dedans de la cosse : il part de dessous le pont, pour qu'aucun jour ne reste au pied, et se ferme aux deux bouts.
        f.matiere("bois_clair", "#D6CEC6")
        for a, b in ((0.004, TA), (TB, 0.992)):
            f.nappe(lambda u, v: _coque(a + (b - a) * u, _s_de(a + (b - a) * u, -0.15) * (1 - v) + v, -0.06), 12, 2)
        # L'étambot et l'étrave : chaque bord ferme sa moitié, derrière la quille.
        f.matiere("bois_sombre", BOIS)
        for t, k in ((0.0, 1), (1.0, 0)):
            f.nappe(lambda u, v: (X0 + (X1 - X0) * t + 0 * u, _coque(t, v, 0.05 * (1 - v % (1 / VIRURES) * VIRURES))[1] * abs(k - u), _coque(t, v)[2]), 1, 4)
        # Les deux joues de la coupée ferment l'épaisseur du bordé.
        for t, k in ((TA, 1), (TB, -1)):
            f.matiere(MAT_OS, OS)
            x, y, z = _coque(t, np.linspace(COUPE_S, 1, 4), -0.005)
            f.tube(np.stack([x + 0 * y, y, z], 1), [(0.075, 0.095), (0.07, 0.09), (0.065, 0.085), (0.06, 0.08)], 6, haut=(1, 0, 0), seuil=80)
            bouton(f, (float(x[-1]), float(y[-1]) - 0.01, float(z[-1]) + 0.03), 0.085)
        f.matiere("laiton", LAITON)
        x, y, z = _coque(np.linspace(TA, TB, 4), _s_de(np.linspace(TA, TB, 4), 0.02), 0.02)
        f.tube(np.stack([x, y - 0.03, z], 1), [(0.11, 0.035)] * 4, section=kit.CARRE, seuil=30)


PANS = np.array([0.0, 0.125, 0.25, 0.345, TA, TB, 0.70, 0.86, 1.0])          # où se coupent les pans de la coque, de loin


def _coque_de_loin(f: Forge):
    """Un bord de la coque, de loin : huit pans de la poupe à la proue, trois rangs de la quille au plat-bord, et le dernier s'ouvre à la
    coupée : cette encoche se voit dans le ciel avant tout le reste. Le dehors, le dedans et le plat-bord ont les mêmes sommets."""
    d, T = f.detail, PANS

    def pans(i, j, s, h, rangs, dedans=False):
        t = lambda u: np.interp(u if dedans else 1 - u, np.linspace(0, 1, j - i + 1), T[i:j + 1])
        f.nappe(lambda u, v: _coque(t(u), s(t(u), v), h(v) if callable(h) else h), (j - i) * (1 + d), rangs * (1 + d))
    bois, haut = ("bois_sombre", "#E8D4C4"), lambda t, v: COUPE_S + (1 - COUPE_S) * v
    f.matiere(*bois)
    pans(0, 8, lambda t, v: COUPE_S * v, 0.02, 2)
    if d == 3:                                                 # le pont est trop simple pour cacher la cale : on lui donne tout son envers
        f.matiere("bois_clair", "#D6CEC6")
        pans(0, 8, lambda t, v: COUPE_S * v, -0.12, 2, True)
    for i, j in ((0, 4), (5, 8)):
        f.matiere(*bois)
        pans(i, j, haut, 0.02, 1)
        f.matiere("tuile", INDIGO)
        pans(i, j, lambda t, v: 0.87 + 0.13 * v, 0.07, 1)
        f.matiere("bois_clair", "#D6CEC6")
        pans(i, j, haut if d == 3 else lambda t, v: _s_de(t, -0.15) * (1 - v) + v, -0.12, 1, True)
        f.matiere("bois_sombre", BOIS)
        pans(i, j, lambda t, v: 1.0 + 0 * v, lambda v: -0.13 + 0.20 * v, 1, True)          # le plat-bord
    # La coupée : ses deux joues d'os, et le seuil qui va du bordé au pont.
    for t, k in ((TA, 1), (TB, -1)):
        f.matiere(MAT_OS, OS)
        q = [np.array(_coque(t, a, h), float) for a, h in ((COUPE_S, 0.08), (COUPE_S, -0.13), (1.0, -0.13), (1.0, 0.08))]
        f.polygone(q if k > 0 else q[::-1])
        if d == 2:
            f.nappe(lambda u, v, t=t, k=k: _coque(t - k * 0.007 + 0.007 * (1 - 2 * u), haut(t, v), 0.08), 1, 1)
    f.matiere("laiton", LAITON)
    f.polygone([np.array(_coque(t, COUPE_S, 0.03), float) - (0, e, 0) for t, e in ((TA, 0.6), (TB, 0.6), (TB, 0.0), (TA, 0.0))])
    if d == 2:                                                 # les quatre paires de côtes qui embrassent la coque, à plat
        f.matiere(MAT_OS, OS)
        for t0, dt in COTES:
            f.nappe(lambda u, v, t0=t0, dt=dt: _coque(t0 + dt * v ** 2 + 0.006 * (1 - 2 * u), v, 0.05 + 0.05 * v), 1, 9)


COTES = ((0.17, -0.030), (0.30, -0.018), (0.70, 0.018), (0.82, 0.030))          # les côtes du dehors : leur place à la quille, et de combien elles fuient


def _plat_bord(f: Forge):
    """Le plat-bord, sa main courante de laiton, et les têtes de membrures qui la portent."""
    d = f.detail
    if d >= 2:
        return
    for s in _miroir(f):
        for a, b in ((0.006, TA - 0.004), (TB + 0.004, 0.985)):
            t = np.linspace(a, b, 13 if d == 0 else 6)
            x, y, z = _coque(t, 1.0, -0.01)
            f.matiere("bois_sombre", BOIS)
            f.tube(np.stack([x, y, z + 0.03], 1), [(0.10, 0.045)] * len(t), section=kit.CHANFREIN if d == 0 else kit.CARRE, seuil=30)
        # Les membrures : de l'os clair, courbé comme la coque, du pont au plat-bord.
        f.matiere(MAT_OS, OS)
        for t in np.concatenate([np.linspace(0.13, TA - 0.055, 5), np.linspace(TB + 0.055, 0.88, 5)])[:: 1 if d == 0 else 2]:
            q = np.linspace(_s_de(t, 0.0), 1.0, 4 if d == 0 else 3)
            x, y, z = _coque(np.full(len(q), t), q, -0.09)
            f.tube(np.stack([x, y, z], 1), [(0.045, 0.05)] * len(q), 5, haut=(1, 0, 0), bouts=False)


def _pont(f: Forge):
    """Le pont : des planches de proue en poupe, un anneau de laiton au pied du mât, le caillebotis du passeur."""
    d = f.detail
    t = np.linspace(0.075, 0.905, (15, 9, 6, 4)[d])
    y = _bord(t, 0.0, -0.05 if d < 2 else -0.16)
    x = X0 + (X1 - X0) * t
    f.matiere("bois_clair", "#D9DCDF")
    if d == 0:
        # Chaque planche suit le fil, et s'arrête où la coque se resserre.
        w = 0.29
        for k in range(-8, 8):
            a, b = k * w, (k + 1) * w
            m = max(abs(a), abs(b))
            dedans = x[y >= m - 0.10]
            if len(dedans) < 2:
                continue
            xs = np.linspace(X0 + 0.5, X1 - 0.8, 80)
            ys = np.interp(xs, x, y, left=0, right=0)
            ok = xs[ys >= min(abs(a), abs(b)) + 0.02]
            if len(ok) < 2:
                continue
            q = np.linspace(ok[0], ok[-1], 9)
            lim = np.interp(q, x, y, left=0, right=0)
            lo, hi = np.clip(np.full(9, a + 0.008), -lim, lim), np.clip(np.full(9, b - 0.008), -lim, lim)
            c = f._teinte * f.alea.uniform(0.80, 1.0)
            for i in range(8):
                P = np.array([[(q[i], lo[i], 0), (q[i + 1], lo[i + 1], 0), (q[i + 1], hi[i + 1], 0), (q[i], hi[i], 0)]])
                if abs(hi[i] - lo[i]) + abs(hi[i + 1] - lo[i + 1]) > 0.02:
                    f.poser(P, np.tile((0, 0, 1.0), (1, 4, 1)), P[..., :2] + (0, k * 0.37), teinte=np.tile(c, (1, 4, 1)))
    else:
        f.nappe(lambda u, v: (np.interp(u, (0, 1), (x[0], x[-1])), (2 * v - 1) * np.interp(np.interp(u, (0, 1), (x[0], x[-1])), x, y), 0 * u), (0, 16, 15, 12)[d], 1)
    if d >= 2:
        return
    f.matiere("bois_sombre", "#7D7470")                                  # l'ombre entre les planches
    f.nappe(lambda u, v: (np.interp(u, (0, 1), (x[0], x[-1])), (2 * v - 1) * np.interp(np.interp(u, (0, 1), (x[0], x[-1])), x, y), 0 * u - 0.012), 14, 1)


def _spirale(n=40):
    """La volute de proue : elle prolonge la quille sans changer de main, en se serrant, et laisse un oeil pour la lanterne."""
    c = np.array([5.28, 3.62])
    a = np.linspace(math.radians(-46), math.radians(-46 + 560), n)
    r = 1.10 * np.exp(-0.128 * (a - a[0]))
    return np.stack([c[0] + r * np.cos(a), 0 * a, c[1] + r * np.sin(a)], 1), c


def _quille(f: Forge) -> tuple[Os, np.ndarray]:
    """La quille : un seul os, de l'étambot à l'oeil de la volute."""
    d = f.detail
    t = np.linspace(0.0, 0.985, 16)
    x, _, z = _coque(t, 0.0)
    corps = np.stack([x + 0.0, 0 * x, z - 0.07], 1)
    vol, oeil = _spirale()
    queue = np.array([(-7.25, 0, 3.30), (-7.02, 0, 2.62), (-6.62, 0, 1.92)])
    pts = np.concatenate([queue, corps[1:], vol[1::3]])
    n = len(pts)
    r = np.interp(np.arange(n), (0, 2, 4, 10, 18, 20, n - 1), (0.05, 0.11, 0.15, 0.20, 0.19, 0.20, 0.055))
    o = Os(pts, r, 0.72, haut=(-0.8, 0, -0.6), crete=0.16)
    if d < 3:
        coude = float(o.t[np.argmax((o.q[:, 0] > 5.2) & (o.q[:, 2] > 2.4))])          # où la quille devient volute
        o.poser(f, 0, coude, 9 if d == 0 else 6, 0.55 if d < 2 else 0.6, bouts=(True, False))
        o.poser(f, coude, 1, 9 if d == 0 else 6, 0.17 if d < 2 else 0.22, bouts=(False, True))
    else:
        # Au dernier niveau, la quille suit les mêmes points que la coque : elle ne rentre pas dedans.
        f.matiere(MAT_OS, OS)
        t = np.append(PANS[1:8], 0.985)
        x, _, z = _coque(t, 0.0)
        i = np.array([0, 2, *(2 + t / 0.985 * 15), 19, 21, 23, 25, 28])
        q = np.concatenate([queue[[0, 2]], np.stack([x, 0 * x, z - 0.07], 1), pts[[19, 21, 23, 25, 28]]])
        f.tube(q, np.interp(i, np.arange(n), r) * 1.2, 3, bouts=False)
    for x in (-6.3, 6.05) if d < 2 else ():
        a = o.a(0, x) if x < 0 else float(np.interp(1.72, o.q[o.q[:, 0] > 5.2][:60, 2], o.t[o.q[:, 0] > 5.2][:60]))
        o.collier(f, a, 0.30, 0.05, 9)
    if d < 2:
        # Quatre paires de côtes embrassent la coque par le dehors.
        for s in _miroir(f):
            for t0, dt in COTES:
                q = np.linspace(0.0, 0.985, 9 if d == 0 else 5)
                xx, yy, zz = _coque(t0 + dt * q ** 2, q, 0.075)
                f.matiere(MAT_OS, OS)
                f.tube(np.stack([xx, yy, zz], 1), np.interp(q, (0, 0.5, 1), (0.10, 0.075, 0.045)), 6, haut=(1, 0, 0), bouts=False)
                bouton(f, (float(xx[-1]), float(yy[-1]) - 0.03, float(zz[-1]) + 0.02), 0.06)
    return o, oeil


def _hublots(f: Forge):
    """Des hublots ronds, sous le pont : la cale où dort le passeur est éclairée."""
    d = f.detail
    if d >= 3:
        return
    for s in _miroir(f):
        for t in (0.235, 0.365, 0.625, 0.755):
            en = lambda a, b: np.array([float(v) for v in _coque(t + a, _s_de(t, -0.52) + b, 0.045)])
            x, y, z = en(0, 0)
            n = unitaire(np.cross(en(0, 0.02) - en(0, -0.02), en(0.02, 0) - en(-0.02, 0)))          # il épouse la coque, qui fuit vers les bouts
            n = n if n[1] > 0 else -n
            b = base_vers(n, (1, 0, 0))
            m = 10 if d == 0 else 6
            f.matiere("verre_chaud")
            f.polygone([np.array([x, y, z]) + b @ np.array([0.20 * math.cos(a), 0.20 * math.sin(a), 0.03]) for a in np.arange(m) / m * TAU])
            if d == 0:
                f.matiere("laiton", LAITON)
                f.tour([(0.27, -0.03), (0.27, 0.05), (0.215, 0.075), (0.185, 0.03)], m, (x, y, z), base=b, seuil=60)


# ------------------------------------------------------------------------------------------------ la voile
MAT = np.array([(1.30, 0, 0.0), (1.12, 0, 3.0), (0.92, 0, 6.0), (0.66, 0, 9.25)])
VERGUES = ((3.42, 1.95, 1.20, 5, 0.36), (4.60, 2.62, 1.85, 7, 0.38), (5.82, 2.78, 2.00, 7, 0.39), (7.02, 2.28, 1.55, 6, 0.37), (8.12, 1.36, 0.80, 4, 0.34))
PAPIERS = ("#FFB46A", "#FFC27C", "#FFD193", "#FFE0AF", "#FFEFD2")          # l'ambre en bas, la crème en haut : l'air y est plus chaud


def _vergue(k, y):
    """Une vergue est un arc : ses bouts fuient vers l'arrière et se relèvent. La voile se gonfle vers l'avant."""
    z, w, g, _, _ = VERGUES[k]
    xm = float(np.interp(z, MAT[:, 2], MAT[:, 0]))
    q = (np.asarray(y, float) / w) ** 2
    return np.stack([xm + 0.20 - g * q, np.asarray(y, float) * 1.0, z + 0.26 * q], -1)


def _voile(f: Forge):
    """La grappe : vingt-neuf lanternes de papier sur cinq vergues, chacune au bout de sa ficelle, qui tirent vers le haut."""
    d = f.detail
    f.matiere("bois_sombre", BOIS)
    if d < 3:
        f.tube(MAT, [0.15, 0.13, 0.105, 0.06], 9 if d == 0 else 6, lisse=9)
    for k, (z, w, g, n, r) in enumerate(VERGUES):
        if d < 3:
            f.matiere("bois_sombre", BOIS)
            y = np.linspace(-w, w, (11, 7, 5)[d])
            f.tube(_vergue(k, y), np.interp(np.abs(y) / w, (0, 1), (0.062, 0.030)), 6 if d < 2 else 4)
            if d == 0:
                f.matiere("laiton", LAITON)
                for s in (-1, 1):
                    f.tour([(0.035, 0), (0.06, 0.03), (0.05, 0.10), (0, 0.14)], 6, _vergue(k, s * w), base=base_vers((-0.3, s, 0.2)))
                f.tour([(0.19, -0.07), (0.21, 0), (0.19, 0.07)], 9, (float(np.interp(z, MAT[:, 2], MAT[:, 0])), 0, z), seuil=80)
        for i in range(n):
            y = (i - (n - 1) / 2) * 2 * w * 0.94 / n
            p = _vergue(k, y)
            rr = r * (1.0 if (i + k) % 2 else 0.90)
            h = rr * 2.05
            c = p + (0, 0, 0.17 + 0.05 * ((i * 7 + k * 3) % 5) / 4 + h / 2)
            teinte = "#FF9C7E" if (i, k) in ((1, 1), (4, 2), (4, 3)) else PAPIERS[min(4, k + (i + k) % 2)]
            if d < 2:
                f.matiere("corde", "#F2E3C4")
                f.tube([p, c - (0, 0, h / 2 - 0.02)], 0.012, 3, bouts=False)
            _papier(f, c, rr, h, teinte)
    if d == 3:
        f.matiere("bois_sombre", BOIS)
        f.tube(MAT[[0, 3]], [0.16, 0.10], 3, bouts=False)
    f.prise("Lumiere_Voile", (0.9, 0, 6.4))
    f.prise("Lumiere_Voile_Haut", (0.8, 0, 8.4))
    # Les étais : deux files de petites lanternes, de la pomme du mât à la volute et à l'étambot.
    haut = MAT[-1] + (0, 0, -0.15)
    for b, n, creux in (((5.24, 0, 4.57), 7, 0.85), ((-7.20, 0, 3.36), 8, 1.05)):
        b = np.array(b, float)
        if d < 3:
            cable(f, haut, b, 0.016, creux, 4, 11, matiere="corde", teinte="#F2E3C4")
        m = (n, n, n // 2, 2)[d]                                             # de loin, elles se regroupent sans perdre leur lumière
        for k in range(m):
            t = (k + 0.9) / m * 0.94
            q = haut + (b - haut) * t - np.array([0, 0, creux * fleche_en(f, t, 11)])
            _papier(f, q + (0, 0, 0.165), 0.165 if k % 2 else 0.195, 0.34, PAPIERS[4 - k % 3], petite=True, poids=n / m)
    if d < 2:
        # Les haubans : des bouts de vergue vers le plat-bord, sans passer devant la coupée.
        for s in _miroir(f):
            for k, t in ((0, 0.60), (1, 0.365), (1, 0.66), (2, 0.33), (3, 0.70)):
                x, y, z = _coque(t, 1.0, 0.0)
                cable(f, _vergue(k, VERGUES[k][1] * 0.985), (float(x), float(y), float(z) + 0.04), 0.014, cotes=3, matiere="corde", teinte="#F2E3C4")
            for k in range(4):
                cable(f, _vergue(k, VERGUES[k][1] * 0.97), _vergue(k + 1, VERGUES[k + 1][1] * 0.97), 0.011, cotes=3, matiere="corde", teinte="#F2E3C4")
        # La pomme du mât et sa flamme.
        f.matiere("laiton", LAITON)
        f.tour([(0.045, -0.075), (0.09, -0.06), (0.13, 0.0), (0.07, 0.08), (0.12, 0.20), (0.05, 0.36), (0, 0.62)], 8 if d == 0 else 5, MAT[-1])
    f.matiere("toile", INDIGO)
    q = MAT[-1] + (0, 0, 0.34)
    for s, c in ((0.0, INDIGO), (0.5, CREME)):
        f._teinte = lineaire(c)
        f.nappe(lambda u, v: (q[0] - 0.05 - 1.7 * u, 0.16 * np.sin(5 * u) * u, q[2] + (s + 0.5 * v - 0.5) * 0.34 * (1 - 0.86 * u) - 0.10 * u ** 2), 6 if d < 3 else 4, 1, recto_verso=True)


def _papier(f: Forge, p, r, h, teinte, petite=False, poids=1.0):
    """Une lanterne de papier : un ventre plissé, une bouche sombre en bas, une bague en haut. `poids` : combien elle en remplace, de loin."""
    d = f.detail
    z = h / 2
    ventre = [(0, -z), (0.38 * r, -z), (0.90 * r, -0.5 * z), (r, 0.05 * z), (0.86 * r, 0.6 * z), (0, z)]
    aire = aire_tour(ventre, 7 if petite else 10) * poids
    if d >= 2:
        return lueur(f, p, aire, teinte, z / r)
    f.matiere("verre_chaud", teinte)
    if d == 0 and not petite:
        v = np.linspace(-1, 1, 10)                      # des plis serrés : un cercle sur deux rentre un peu
        pr = [(r * (0.36 + 0.64 * math.cos(x * 1.32) ** 0.8) * (1.012 if i % 2 else 0.968), x * z) for i, x in enumerate(v)]
        f.tour([(0, -z), *pr], 10, p, seuil=16)                        # la bouche est fermée : on regarde toujours la barque d'en bas
        f.matiere("laiton", BRONZE)
        f.tour([(0.36 * r, -0.03), (0.48 * r, -0.04), (pr[0][0], 0)], 10, np.asarray(p) + (0, 0, -z), seuil=60)          # d'en bas : un anneau, et la lumière au milieu
        f.tour([(pr[-1][0], 0), (pr[-1][0] * 0.87, 0.055), (0, 0.10)], 10, np.asarray(p) + (0, 0, z), seuil=60)          # la bague part de la bouche même du papier
    elif d == 0:
        f.tour(ventre, 7, p, seuil=70)
    else:
        papier_moyen(f, p, r, z, aire, not petite)


# ------------------------------------------------------------------------------------------------ les ailerons, la barre, la vie à bord
def _eventail_os(f: Forge, pivot, rayons, teintes=(INDIGO, CREME), r0=0.055, creux=0.16, cintre=(0, 0, 0)):
    """Un aileron : des baleines d'os qui partent d'un moyeu, et une toile cousue entre elles, échancrée au bord. `rayons` : les bouts."""
    d = f.detail
    p, q = np.asarray(pivot, float), np.asarray(rayons, float)
    n = len(q)
    fl = np.asarray(cintre, float)

    def bal(i, v):
        """Le long d'une baleine (i peut être entre deux) : v = 0 au moyeu, 1 au bout."""
        a, b = int(min(n - 2, math.floor(i))), i - int(min(n - 2, math.floor(i)))
        e = q[a] * (1 - b) + q[a + 1] * b
        return p + (e - p) * v[..., None] + fl * (4 * v * (1 - v))[..., None]
    f.matiere("toile")
    if d == 3:
        for i in range(n - 1):
            f._teinte = lineaire(teintes[i % 2])
            f.polygone([p, q[i], q[i + 1]])
        return
    for i in range(n - 1):
        f._teinte = lineaire(teintes[i % 2])

        def gore(u, v, i=i):
            w = 0.07 + 0.93 * v * (1 - creux * 4 * u * (1 - u))
            a = p + (q[i] - p) * w[..., None] + fl * (4 * w * (1 - w))[..., None]
            b = p + (q[i + 1] - p) * w[..., None] + fl * (4 * w * (1 - w))[..., None]
            r = a * (1 - u[..., None]) + b * u[..., None]
            return r[..., 0], r[..., 1], r[..., 2]
        f.nappe(gore, 2 if d == 2 else 4, 4 if d == 0 else 2, recto_verso=True)          # au niveau 1, deux mailles : le bord garde son échancrure
    if d < 2:
        f.matiere(MAT_OS, OS)
        for i in range(n):
            v = np.linspace(0, 1.03, 6 if d == 0 else 3)
            f.tube(bal(float(i), v), np.interp(v, (0, 1), (r0, r0 * 0.35)), 5)


def _gouverne(f: Forge):
    """Les deux ailerons, l'éventail du gouvernail et la barre qui le mène."""
    d = f.detail
    for s in _miroir(f):
        t = float(_part(-2.35))
        x, y, z = (float(v) for v in _coque(t, _s_de(t, -0.55), 0.02))
        p = np.array([x, y - 0.05, z])
        a = np.radians((14, -8, -30, -52, -74))
        l = (1.95, 2.42, 2.55, 2.38, 1.95)
        r = [p + (math.sin(k) * m, math.cos(k) * m, -0.42 * math.cos(k) * m * 0.55) for k, m in zip(a, l)]
        _eventail_os(f, p, r, cintre=(0, 0, 0.20))
        if d < 2:
            f.matiere("laiton", LAITON)
            f.tour([(0, -0.10), (0.20, -0.08), (0.23, 0.04), (0.13, 0.12), (0, 0.15)], 10 if d == 0 else 6, p + (0, 0.03, 0), base=base_vers((0, 1, -0.2), (1, 0, 0)))
    p = np.array([-6.52, 0, 1.52])
    a = np.radians((-158, -138, -118, -98, -78))
    r = [p + (math.cos(k) * m, 0, math.sin(k) * m) for k, m in zip(a, (1.65, 1.95, 2.0, 1.85, 1.45))]
    _eventail_os(f, p, r, (CREME, INDIGO))
    if d < 2:
        f.matiere("laiton", LAITON)
        f.tour([(0, -0.20), (0.17, -0.18), (0.17, 0.18), (0, 0.20)], 10 if d == 0 else 6, p, base=base_vers((0, 1, 0), (1, 0, 0)))
        f.matiere("bois_sombre", BOIS)
        f.tube([p + (0.05, 0, 0.05), (-6.05, 0, 2.02), (-5.2, 0, 1.72), (-4.55, 0.0, 1.42)], [0.085, 0.07, 0.055, 0.04], 7, lisse=9)
        bouton(f, (-4.52, 0, 1.36), 0.07)
    f.prise("Barre", (-4.55, 0, 1.42))


def _bord_habite(f: Forge):
    """Les bancs des passagers, la dunette et le banc du passeur, un coffre, des cordages, la cloche et l'horloge du mât."""
    d = f.detail
    # Les bancs suivent la coque.
    for s in _miroir(f):
        for a, b in ((0.235, TA - 0.045), (TB + 0.05, 0.80)):
            t = lambda u: a + (b - a) * u
            f.matiere("bois_clair", "#E6DCD2")
            f.nappe(lambda u, v: (X0 + (X1 - X0) * t(u), _bord(t(u), 0.45, -0.07) - 0.50 * (1 - v), 0.45 + 0 * u), 7, 1)
            if d >= 3:
                continue
            f.matiere("bois_sombre", BOIS)
            f.nappe(lambda u, v: (X0 + (X1 - X0) * t(1 - u), _bord(t(1 - u), 0.45, -0.07) - 0.50, 0.34 + 0.11 * v), 7, 1, recto_verso=d < 2)
            if d < 2:
                for u in (0.12, 0.5, 0.88) if d == 0 else (0.12, 0.88):
                    x = X0 + (X1 - X0) * t(u)
                    y = float(_bord(t(u), 0.45, -0.07)) - 0.42
                    f.matiere(MAT_OS, OS)
                    f.tube([(x, y, 0), (x, y + 0.07, 0.20), (x, y - 0.01, 0.40)], [0.055, 0.042, 0.06], 5, bouts=False)
            if d == 0:
                for u, c in ((0.20, INDIGO), (0.50, "#B8674C"), (0.80, CREME)):
                    x = X0 + (X1 - X0) * t(u)
                    y = float(_bord(t(u), 0.45, -0.07)) - 0.24
                    f.matiere("toile", c)
                    f.boite((x, y, 0.50), (0.46, 0.38, 0.11), 0.045, base=kit._axe(unitaire(np.array([1.0, (float(_bord(t(u) + 0.02, 0.45)) - float(_bord(t(u) - 0.02, 0.45))) / (0.04 * (X1 - X0)), 0]))))
    # La dunette, une marche, et le banc du passeur, qui épouse l'étambot.
    t0, t1 = 0.085, 0.215
    zd = 0.46
    f.matiere("bois_clair", "#D9DCDF")
    f.nappe(lambda u, v: (X0 + (X1 - X0) * (t0 + (t1 - t0) * u), (2 * v - 1) * _bord(t0 + (t1 - t0) * u, zd, -0.06), zd + 0 * u), 5, 1)
    x1 = X0 + (X1 - X0) * t1
    y1 = float(_bord(t1, zd, -0.06))
    f.matiere("bois_sombre", BOIS)
    f.boite((x1 - 0.03, 0, zd / 2), (0.08, 2 * y1 - 0.05, zd + 0.02), 0, sans=("-z", "-x", "+y", "-y"))
    if d < 2:
        f.boite((x1 + 0.16, 0, 0.23), (0.32, 0.95, 0.07), 0.01 if d == 0 else 0)
        for s in (-1, 1):
            f.boite((x1 + 0.16, s * 0.42, 0.10), (0.26, 0.06, 0.20), 0, sans=("-z", "+z"))
        # Le banc : une conque de bois, un coussin, un dossier de lattes qui ferme la poupe.
        f.matiere("bois_sombre", BOIS)
        f.boite((-5.02, 0, zd + 0.44), (0.46, 1.30, 0.07), 0.02 if d == 0 else 0)
        for s in (-1, 1):
            f.boite((-5.02, s * 0.50, zd + 0.20), (0.36, 0.07, 0.40), 0, sans=("-z", "+z"))
        n = 7 if d == 0 else 4
        for k in range(n):
            y = (k - (n - 1) / 2) * 1.24 / n
            h = 0.62 - 0.45 * y * y
            f.tube([(-5.24, y, zd + 0.46), (-5.33, y * 1.04, zd + 0.46 + h * 0.6), (-5.46, y * 1.10, zd + 0.46 + h)], [(0.07 if d == 0 else 0.13, 0.02)] * 3, section=kit.CARRE, haut=(1, 0, 0), bouts=False)
        f.matiere("toile", "#B8674C")
        f.boite((-5.01, 0, zd + 0.51), (0.40, 1.10, 0.10), 0.04 if d == 0 else 0)
    if d < 2:
        # Au pied du mât : une collerette de laiton, un râtelier de cordages, l'horloge qui fait la fierté du passeur.
        f.matiere("laiton", LAITON)
        f.tour([(0.34, 0.0), (0.33, 0.05), (0.21, 0.10), (0.17, 0.30)], 10 if d == 0 else 6, MAT[0])
        m = np.array([float(np.interp(1.95, MAT[:, 2], MAT[:, 0])), 0, 1.95])
        b = base_vers((-1, 0, 0), (0, -1, 0))
        f.tour([(0, -0.10), (0.27, -0.09), (0.31, 0.0), (0.30, 0.05), (0.255, 0.075), (0.25, 0.045)], 14 if d == 0 else 8, m - (0.20, 0, 0), base=b, seuil=45)
        f.matiere("enseignes")
        c, k = kit.case("cadran"), 14 if d == 0 else 8
        e = [(math.cos(a), math.sin(a)) for a in np.arange(k) / k * TAU]
        f.polygone([m - (0.20, 0, 0) + b @ np.array([0.25 * x, 0.25 * y, 0.05]) for x, y in e], [((c[0] + c[2]) / 2 + (c[2] - c[0]) * 0.46 * x, (c[1] + c[3]) / 2 + (c[3] - c[1]) * 0.46 * y) for x, y in e])
        f.matiere("bois_sombre", "#3A3440")
        for a, l, w in ((112, 0.13, 0.026), (38, 0.19, 0.018)):
            a = math.radians(a)
            f.tube([m - (0.20, 0, 0) + b @ np.array([0, 0, 0.062]), m - (0.20, 0, 0) + b @ np.array([math.cos(a) * l, math.sin(a) * l, 0.062])], [(w, 0.008), (w * 0.4, 0.008)], 4)
    if d == 0:
        coffre = (3.62, 0.0, 0)
        malle(f, coffre, 1.0, 90, "#B98A72", 0.50)
        sac(f, (3.45, 0.80, 0), 0.24, 0.52, "#D9C6A0")
        for p, r in (((-3.35, 1.05, 0.03), 0.24), ((4.25, -0.45, 0.03), 0.22)):          # des glènes de corde
            f.matiere("corde", "#F2E3C4")
            f.tube([(p[0] + r * (1 - 0.012 * k) * math.cos(k * 0.72), p[1] + r * (1 - 0.012 * k) * math.sin(k * 0.72), p[2] + 0.005 * k) for k in range(26)], 0.028, 5)
    # La cloche de la barque pend à une petite crosse, au-dessus de la dunette.
    if d < 2:
        p = np.array([x1 - 0.12, -y1 + 0.06, 0.95])
        f.matiere(MAT_OS, OS)
        f.tube([p, p + (0.0, 0.02, 0.75), p + (0.05, 0.16, 1.12), p + (0.06, 0.38, 1.10)], [0.055, 0.045, 0.035, 0.02], 6, lisse=8)
        f.matiere("laiton", LAITON)
        f.tour([(0, -0.15), (0.10, -0.24), (0.12, -0.24), (0.085, -0.17), (0.075, -0.10), (0.05, -0.02), (0.015, 0.0)], 10 if d == 0 else 6, p + (0.06, 0.37, 1.095), seuil=50)


def reviens_vite(d: int) -> Forge:
    f = Forge("SM_AEL_OST_Reviens_Vite", d, 91)
    _coque_bordee(f)
    _pont(f)
    _plat_bord(f)
    _, oeil = _quille(f)
    _hublots(f)
    _voile(f)
    _gouverne(f)
    _bord_habite(f)
    # L'oeil de la proue est une lanterne ; une autre pend à l'étambot.
    _papier(f, (oeil[0], 0, oeil[1]), 0.30, 0.52, "#FFE7BE", petite=d > 0)
    f.prise("Lumiere_Proue", (oeil[0], 0, oeil[1]))
    fanal(f, (-7.24, 0, 2.52), 0.50, "Lumiere_Poupe", chaine=0.26)
    if d < 2:
        # L'enseigne du passeur, de chaque côté de l'étrave.
        for s in (1, -1):
            t = 0.845
            x, y, z = (float(v) for v in _coque(t, 0.80, 0.085))
            x1, y1, _ = (float(v) for v in _coque(t + 0.02, 0.80, 0.085))
            fil = unitaire(np.array([x1 - x, s * (y1 - y), 0]))
            droite = -fil if s > 0 else fil
            b = np.stack([droite, np.cross((0, 0, 1.0), droite), (0, 0, 1.0)], 1)
            f.matiere("enseignes")
            f.carton((x, s * (y + 0.05), z), 0.66, 0.66, kit.case("reviens_vite"), base=b)
            f.matiere("bois_sombre", BOIS)
            f.boite((x, s * (y + 0.02), z), (0.72, 0.045, 0.72), 0, base=b)
    f.prise("Coupee_Babord", (0, float(_bord(0.51, 0.02)), 0))
    f.prise("Coupee_Tribord", (0, -float(_bord(0.51, 0.02)), 0))
    f.prise("Passeur", (-4.62, 0, 0.46))
    for k, (x, y) in enumerate(((-2.6, 1.35), (-2.6, -1.35), (2.7, 1.30), (2.7, -1.30))):
        f.prise(f"Assise_{k + 1}", (x, y, 0.45))
    _volumes_barque(f)
    return finir(f, {"dalle": MAT_OS})


# ------------------------------------------------------------------------------------------------ l'embarcadère
QUAI_L, QUAI_P, SEUIL = 12.0, 20.0, 2.05           # largeur, longueur, et les deux mètres posés sur le sol de la ville
PLANCHE = 5.95                                     # du bout du quai au pont de la barque


def _console(x, k=1.0) -> Os:
    """Une des trois consoles : elle sort de sous la ville et file, en s'amincissant, jusqu'au bord du quai."""
    return Os([(x * 0.62, -0.9, -8.4 * k), (x * 0.74, -4.0, -5.7 * k), (x * 0.88, -8.4, -3.25 * k), (x, -13.4, -1.65), (x, -18.0, -0.86), (x, -19.6, -0.74)], [0.95, 0.72, 0.56, 0.44, 0.32, 0.22], 0.74,
              haut=(0, 0, 1), crete=0.12, noeuds=((0.02, 0.16, 0.9), (0.56, 0.12, 0.7)))


def _phare(f: Forge, x):
    """Un phare du quai : un cou d'os de sept mètres, une grande lanterne à six pans, et derrière elle une coquille de laiton qui renvoie la lumière au large."""
    d = f.detail
    s = 1 if x > 0 else -1
    p = np.array([x, -18.7, 0.0])
    o = Os([p, p + (0.10 * s, 0.30, 1.9), p + (0.16 * s, 0.62, 4.2), p + (0.02 * s, 0.55, 6.4), p + (-0.40 * s, 0.02, 7.95), p + (-0.86 * s, -0.55, 8.30), p + (-1.16 * s, -0.86, 7.95)], [0.42, 0.27, 0.21, 0.18, 0.14, 0.10, 0.06], 0.85,
           haut=(0, 1, 0), noeuds=((0.02, 0.16, 0.4),))
    o.poser(f, cotes=10, pas=0.6)
    b = p + (-0.92 * s, -0.62, 5.62)
    c = b + (0, 0, 0.88)
    f.prise(f"Phare_{'G' if s < 0 else 'D'}", c)
    if d < 3:
        o.collier(f, 0.045, 0.46, 0.05, 10)
        o.collier(f, 0.62, 0.22, 0.035, 9)
    f.matiere("verre_chaud", lineaire("#FFE9BC") * (1 if d == 0 else 0.85))
    f.tour([(0.0, 0.18)] * (d >= 2) + [(0.46, 0.18), (0.56, 1.22)], 6, b, facettes=True)
    # La coquille : neuf côtes de laiton en éventail, derrière la flamme, du côté de la ville.
    v = unitaire(np.array([-0.30 * s, -1.0, 0.06]))
    q = base_vers(v, (1, 0, 0))
    m = (7, 5, 5, 2)[d]

    def vasque(w, u):
        a, lobe = (u - 0.5) * PI * 1.30 + PI / 2, np.abs(np.sin(u * m * PI))
        r = 1.18 * w * (1 - 0.10 * w * (1 - lobe)) if d < 2 else 1.12 * w
        z = -0.66 + 0.46 * w ** 2 + 0.055 * lobe * w
        P = c[:, None, None] + q[:, 0:1, None] * (r * np.cos(a)) + q[:, 1:2, None] * (r * np.sin(a) - 0.46) + q[:, 2:3, None] * z
        return P[0], P[1], P[2]
    f.matiere("laiton", LAITON)
    f.nappe(vasque, (3, 2, 1, 1)[d], (4 * m, 2 * m, 12, 12)[d], recto_verso=True)
    f.matiere("laiton", LAITON if d < 2 else BRONZE)
    if d >= 2:
        f.tour([(0.76, 1.20), (0.10, 1.95)], 6, b, facettes=True)
        return
    f.tour([(0, -0.16), (0.20, -0.06), (0.60, 0.08), (0.62, 0.17), (0.46, 0.20)], 6, b, facettes=True)
    f.tour([(0.58, 1.20), (0.82, 1.27), (0.56, 1.45), (0.20, 1.66), (0.17, 1.80), (0.07, 1.90), (0.09, 2.02), (0, 2.12)], 6, b, facettes=True)
    f.tube([b + (0, 0, 2.05), o.en(0.985)], 0.028, 5)
    if d == 0:
        f.matiere("bois_sombre", BOIS)
        for k in range(6):
            a = TAU * k / 6
            f.tube([b + (0.465 * math.cos(a), 0.465 * math.sin(a), 0.16), b + (0.565 * math.cos(a), 0.565 * math.sin(a), 1.24)], 0.032, 4, bouts=False)
        f.tour([(0.50, 0.66), (0.545, 0.70), (0.52, 0.74)], 6, b, facettes=True)


def _porte_quai(f: Forge, y=-2.75):
    """L'entrée du quai : deux défenses qui se rejoignent, l'enseigne des passeurs à leur rencontre."""
    d = f.detail
    for s in _miroir_x(f):
        o = Os([(5.15, y, 0.0), (5.45, y, 2.0), (4.75, y, 4.1), (2.95, y, 5.45), (0.95, y, 5.95), (0.10, y, 6.42)], [0.34, 0.27, 0.23, 0.18, 0.13, 0.05], 0.85, haut=(0, 1, 0), noeuds=((0.02, 0.16, 0.4),))
        o.poser(f, cotes=9, pas=0.7)
        if d < 3:
            o.collier(f, 0.05, 0.36, 0.045, 9)
            o.collier(f, 0.60, 0.20, 0.035, 9, simple=True)
        fanal(f, o.en(0.47) + (-0.35, 0, -1.15), 0.62, chaine=0.64)
        f.volume((5.3, y, 1.8), (0.7, 0.6, 3.6))
    if d >= 3:
        return
    if d == 2:
        return enseigne_de_loin(f, "reviens_vite", (0, y, 4.92), (1.42, 0.10, 1.42), 1.30, (-1, 1))
    f.matiere("bois_sombre", BOIS)
    f.boite((0, y, 4.92), (1.42, 0.10, 1.42), 0.02 if d == 0 else 0)
    if d < 2:
        for x in (-0.5, 0.5):
            cable(f, (x, y, 5.62), (x, y, 6.17), 0.02, cotes=4)
        f.matiere("enseignes")
        for b in (kit.FACADE, np.diag([-1.0, -1.0, 1.0]) @ kit.FACADE):
            f.carton(np.array([0, y, 4.92]) + b[:, 2] * 0.054, 1.30, 1.30, kit.case("reviens_vite"), base=np.stack([b[:, 0], -b[:, 2], b[:, 1]], 1))


def _miroir_x(f: Forge):
    for s in (1, -1):
        with f.repere((0, 0, 0), 0, (s, 1, 1)):
            yield s


def _defense(f: Forge, p, vers=(0, 0, 0), r=0.24, h=0.85):
    """Une défense de corde : un gros noeud en fuseau, pendu au bord. `vers` : le point du quai où elle est nouée."""
    d = f.detail
    if d >= 3:
        return
    f.matiere("corde", "#F2E3C4")
    k = 6 if d == 0 else 1
    pr = [(0.05, -h / 2)]
    for i in range(k):
        for q, j in ((0.5, 1.06), (1.0, 0.97)) if d == 0 else ((0.5, 1.0),):
            t = (i + q) / k
            pr.append((r * j * math.sin(PI * (0.10 + 0.80 * t)) ** 0.6, -h / 2 + h * t))
    pr.append((0.05, h / 2))
    f.tour(pr, 9 if d == 0 else 5, p, seuil=80)
    if d < 2:
        cable(f, np.asarray(p) + (0, 0, h / 2 - 0.02), vers, 0.025, cotes=4, matiere="corde", teinte="#F2E3C4")


def _bollard(f: Forge, p):
    d = f.detail
    if d >= 3:
        return
    f.matiere(MAT_OS, OS)
    f.tour([(0.27, 0), (0.24, 0.08), (0.16, 0.22), (0.15, 0.46), (0.24, 0.58), (0.25, 0.66), (0.14, 0.74), (0, 0.76)] if d == 0 else [(0.24, 0), (0.15, 0.3), (0.25, 0.62), (0, 0.76)], 10 if d == 0 else 6, p, seuil=60)
    if d == 0:
        f.matiere("corde", "#F2E3C4")
        a = np.linspace(0, 3.2 * TAU, 34)
        f.tube(np.stack([p[0] + 0.19 * np.cos(a), p[1] + 0.19 * np.sin(a), 0.24 + a / TAU * 0.058], 1), 0.030, 5)
    f.volume(np.asarray(p, float) + (0, 0, 0.38), (0.5, 0.5, 0.76))


def embarcadere(d: int) -> Forge:
    """Le quai de la barque. Ses deux premiers mètres se posent sur le sol de la ville : c'est un seuil de pierre, à 2 cm."""
    f = Forge("SM_AEL_OST_Embarcadere", d, 92)
    l, p = QUAI_L / 2, QUAI_P
    # Le tablier : un cadre de dalles, et des planches en travers.
    if d < 2:
        f.matiere("dalle", "#DDD6CA")
        lames(f, [(-l + 12 * i / 6, -l + 12 * (i + 1) / 6, -SEUIL * (j + 1) / 2, -SEUIL * j / 2) for i in range(6) for j in range(2)], 0.02, joint=0.02 if d == 0 else 0)
        f.matiere("bois_sombre", BOIS)
        f.polygone([(-l, 0, 0), (l, 0, 0), (l, -SEUIL, 0), (-l, -SEUIL, 0)])                       # l'envers du seuil, pour qui vole dessous
        n = round((p - 1.0 - SEUIL) / (0.33 if d == 0 else 1.6))
        w = (p - 1.0 - SEUIL) / n
        f.matiere("bois_clair", "#D9DCDF")
        r = []
        for k in range(n):
            y = -SEUIL - w * (k + 1)
            c = [-l + 1.0, *([-1.9, 2.1] if k % 2 else [-3.2, 0.4, 3.4]), l - 1.0] if d == 0 else [-l + 1.0, l - 1.0]
            r += [(a, b, y, y + w) for a, b in zip(c[:-1], c[1:])]
        lames(f, r, 0.0, joint=0.014 if d == 0 else 0)
        f.matiere("dalle", "#DDD6CA")
        m = 9 if d == 0 else 3
        for s in (-1, 1):
            lames(f, [(min(s * l, s * (l - 1.0)), max(s * l, s * (l - 1.0)), -SEUIL - (p - SEUIL) * (k + 1) / m, -SEUIL - (p - SEUIL) * k / m) for k in range(m)], 0.004, joint=0.02 if d == 0 else 0)
        lames(f, [(-l + 1.0 + 10 * k / 5, -l + 1.0 + 10 * (k + 1) / 5, -p, -p + 1.0) for k in range(5)], 0.004, joint=0.02 if d == 0 else 0)
        f.matiere("laiton", LAITON)
        f.boite((0, -p + 1.02, 0.008), (9.93, 0.07, 0.016), 0, sans=("-z",))
        f.boite((0, -SEUIL - 0.03, 0.014), (12.0, 0.08, 0.028), 0, sans=("-z",))
        for s in (-1, 1):
            f.boite((s * (l - 1.0), -(p + SEUIL) / 2 + 0.5, 0.008), (0.07, p - SEUIL - 1.0, 0.016), 0, sans=("-z",))
        rosace(f, (0, -11.2, INCRUSTE[1]), 2.0)
    else:
        aplat = lambda x0, x1, y0, y1, z=0.0: f.polygone([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)])
        f.matiere("bois_clair", "#D9DCDF")
        aplat(-l + 1.0, l - 1.0, -p + 1.0, -SEUIL)
        f.matiere("dalle", "#DDD6CA")
        aplat(-l, l, -SEUIL, 0, 0.02)
        aplat(-l, l, -p, -p + 1.0)
        for s in (-1, 1):
            aplat(*sorted((s * l, s * (l - 1.0))), -p + 1.0, -SEUIL)
        f.matiere("bois_sombre", BOIS)
        f.boite((0, -(p + SEUIL) / 2, -0.19), (QUAI_L, p - SEUIL, 0.38), 0, sans=("+z",))
        f.polygone([(-l, 0, 0), (l, 0, 0), (l, -SEUIL, 0), (-l, -SEUIL, 0)])                       # l'envers du seuil
    # Dessous : le cadre de bois, les traverses, les trois consoles.
    f.matiere("bois_sombre", BOIS)
    if d < 2:
        f.boite((0, -(p + SEUIL) / 2 + 0.02, -0.20), (QUAI_L - 0.02, p - SEUIL + 0.0, 0.36), 0)          # son dessus fait l'ombre entre les planches
        for y in np.linspace(-3.6, -19.2, 9 if d == 0 else 5):
            f.poutre((-l + 0.05, y, -0.50), (l - 0.05, y, -0.50), 0.20, 0.26, 0)
    for x in (-4.3, 0.0, 4.3):
        o = _console(x, 1.0 if x else 1.18)
        o.poser(f, cotes=11 if d == 0 else 7, pas=1.2)
        if d < 3:
            o.collier(f, 0.09, 0.7, 0.07, 11)
        if d < 2:
            o.collier(f, 0.58, 0.40, 0.055, 10)
            for t in (0.36, 0.72):                       # des côtes courtes reprennent chacune la traverse la plus proche
                y = min(np.linspace(-3.6, -19.2, 5), key=lambda y: abs(y - o.en(t)[1]))
                q = o.en(o.a(1, y))
                for s in (-1, 1):
                    e = Os([q, q + (s * 0.75, 0.05, (-0.56 - q[2]) * 0.45), (q[0] + s * 1.55, q[1], -0.56)], [0.20, 0.13, 0.08], 0.8, haut=(0, 1, 0))
                    e.poser(f, cotes=7, pas=0.7, bouts=False)
    if d < 2:
        for s in (-1, 1):
            cable(f, _console(s * 4.3).en(0.10), _console(0.0, 1.18).en(0.62), 0.05, cotes=5)
            cable(f, _console(0.0, 1.18).en(0.10), _console(s * 4.3).en(0.62), 0.05, cotes=5)
    # Les bords : la rambarde, ouverte au bout ; des bollards, des défenses de corde.
    for s in (-1, 1):
        x = s * (l - 0.13)
        rambarde(f, (x, -0.35, 0.02), (x, -p + 0.14, 0), fin=False)
        rambarde(f, (x, -p + 0.14, 0), (s * 3.05, -p + 0.14, 0), pas=1.4, retrait=0.085)
        f.volume((x, -p / 2, 0.55), (0.14, p, 1.1))
        f.volume((s * (l + 3.05) / 2, -p + 0.14, 0.55), (l - 3.05, 0.14, 1.1))
        for y in (-19.05, -14.0) if d < 3 else ():
            _bollard(f, (s * (2.55 if y < -18 else 5.25), y, 0))
        for y in (-16.4, -12.6, -8.8):
            _defense(f, (s * (l + 0.24), y, -0.62), (s * (l - 0.03), y, -0.05))
    for x in (-5.0, -2.5, 0.0, 2.5, 5.0):
        _defense(f, (x, -p - 0.27, -0.68), (x, -p + 0.03, -0.05), 0.27, 0.95)
    for s in (-1, 1):
        _phare(f, s * 5.0)
        f.volume((s * 5.0, -18.7, 2.6), (0.9, 0.9, 5.2))
    _porte_quai(f)
    # La vie du quai : on attend à gauche, on charge à droite.
    abri(f, (-4.55, -7.6, 0), 90, 4.2, 1.8)
    grue(f, (4.75, -10.8, 0), 0, h=4.9, porte=3.6)
    if d < 2:
        with tirage(f, 41):
            caisse(f, (4.75, -8.55, 0), (0.95, 0.8, 0.7), 12)
            caisse(f, (4.95, -7.65, 0), (0.7, 0.7, 0.6), -20)
            malle(f, (4.70, -8.6, 0.70), 0.8, 20)
            sac(f, (4.25, -7.75, 0), 0.28, 0.6, matiere="corde", teinte="#F2E3C4")
            tonneau(f, (4.9, -13.0, 0))
            malle(f, (-3.55, -10.6, 0), 0.95, 74, "#8FA3B4")
    for s in (-1, 1):                                  # sous le bout du quai, des lanternes de papier disent où est le bord
        for x in (1.4, 3.6):
            if d < 2:
                cable(f, (s * x, -p + 0.30, -0.36), (s * x, -p + 0.30, -0.80), 0.014, cotes=3)
            lampion(f, (s * x, -p + 0.30, -1.10), 0.24, 0.50, "#FFD9A2" if x < 2 else "#FFEBC8", nom="Lumiere_Bord")
    f.volume((0, -p / 2, -0.25), (QUAI_L, p, 0.50))
    f.prise("Planche", (0, -p, 0))
    f.prise("Amarre_G", (-2.55, -19.05, 0.45))
    f.prise("Amarre_D", (2.55, -19.05, 0.45))
    return finir(f, {"dalle": MAT_OS} if len(f.noms) > 8 else None)


def planche_bord(d: int) -> Forge:
    """La planche d'embarquement : deux longerons d'os cambrés, des lattes, deux cordes. Pivot au bord du quai, elle file vers -Y."""
    f = Forge("SM_AEL_OST_Embarcadere_Planche", d, 93)
    l, w = PLANCHE, 0.86
    z = lambda y: 0.18 * np.sin(PI * np.clip(-np.asarray(y, float) / l, 0, 1)) + 0.0
    f.matiere("bois_clair", "#D9DCDF")
    if d < 2:
        n = 26 if d == 0 else 9
        for k in range(n):
            y0, y1 = -l * k / n, -l * (k + 1) / n
            c = f._teinte
            f._teinte = c * float(f.alea.uniform(0.82, 1.0) if d == 0 else 0.88)
            m = (y0 + y1) / 2
            p = math.atan2(float(z(y1) - z(y0)), y1 - y0)
            f.boite((0, m, float(z(m)) - 0.02), (2 * w, l / n - 0.02, 0.045), 0, base=rotation("x", p + PI if abs(p) > PI / 2 else p))
            f._teinte = c
            if d == 0 and k % 3 == 1:
                f.matiere("bois_sombre", BOIS)
                f.boite((0, m, float(z(m)) + 0.022), (2 * w - 0.3, 0.045, 0.03), 0, base=rotation("x", p + PI if abs(p) > PI / 2 else p), sans=("-z",))
                f.matiere("bois_clair", "#D9DCDF")
    else:
        f._teinte = f._teinte * 0.88
        f.boite((0, -l / 2, 0.05), (2 * w, l, 0.12), 0)
    y = np.linspace(-0.05, -l + 0.02, (9, 5, 3, 2)[d])
    if d < 3:
        f.matiere(MAT_OS, OS)
        for s in (-1, 1):
            f.tube(np.stack([0 * y + s * (w - 0.06), y, z(y) - 0.112], 1), [(0.05, 0.085)] * len(y), 6, bouts=d < 2)
    if d < 2:
        ys = np.linspace(-0.25, -l + 0.30, 5 if d == 0 else 3)
        for s in (-1, 1):
            f.matiere(MAT_OS, OS)
            for v in ys:
                f.tube([(s * (w + 0.0), v, float(z(v)) - 0.10), (s * (w + 0.09), v, float(z(v)) + 0.45), (s * (w + 0.04), v, float(z(v)) + 1.02)], [0.035, 0.032, 0.026], 5, bouts=False)
            for h, r in ((1.0, 0.022), (0.55, 0.014)):
                f.matiere("corde", "#F2E3C4")
                pts = []
                for a, b in zip(ys[:-1], ys[1:]):
                    pts += [(s * (w + 0.055), a, float(z(a)) + h), (s * (w + 0.055), (a + b) / 2, float(z((a + b) / 2)) + h - 0.06)]
                f.tube([*pts, (s * (w + 0.055), ys[-1], float(z(ys[-1])) + h)], r, 5, bouts=False)
        f.matiere("laiton", LAITON)
        for v in (-0.03, -l + 0.03):
            f.boite((0, v, 0.0), (2 * w + 0.06, 0.09, 0.05), 0)
        for s in (-1, 1):
            f.tube([(s * 0.55, -l + 0.05, -0.02), (s * 0.55, -l - 0.12, -0.04), (s * 0.55, -l - 0.14, -0.20)], 0.03, 5)
    else:                                                  # de loin, les mains courantes ne sont plus que deux traits
        f.matiere("corde", "#F2E3C4")
        for s in (-1, 1):
            x = s * (w + 0.055)
            for a, b in ((-0.05, -l / 2), (-l / 2, -l + 0.05)) if d == 2 else ((-0.05, -l + 0.05),):
                q = [(x, a, float(z(a)) + 0.96), (x, b, float(z(b)) + 0.96), (x, b, float(z(b)) + 1.02), (x, a, float(z(a)) + 1.02)]
                f.polygone(q)
                f.polygone([(u + 0.004, v, h) for u, v, h in q[::-1]])
    f.prise("Bord", (0, -l, 0))
    for a, b in ((0, 0.5), (0.5, 1.0)):
        y0, y1 = -l * a, -l * b
        f.volume_convexe([(s * w, v, float(z(v)) + h) for s in (-1, 1) for v in (y0, y1) for h in (-0.12, 0.0)])
    for s in (-1, 1):
        f.volume((s * (w + 0.06), -l / 2, 0.62), (0.08, l, 1.1))
    return finir(f)


def _volumes_barque(f: Forge):
    for a, b in ((-5.2, -3.4), (-3.4, 0.0), (0.0, 3.2), (3.2, 4.7)):
        t = _part(np.array([a, b]))
        y = _bord(t, 0.0, 0.0)
        f.volume_convexe([(x, s * v, z) for x, v in zip((a, b), y) for s in (-1, 1) for z in (-0.12, 0.0)])
    f.volume_convexe([(x, s * float(_bord(float(_part(x)), 0.46)), z) for x in (-5.4, X0 + (X1 - X0) * 0.215) for s in (-1, 1) for z in (0.30, 0.46)])
    for s in (-1, 1):
        for a, b in ((0.06, 0.18), (0.18, 0.30), (0.30, TA), (TB, 0.70), (0.70, 0.82), (0.82, 0.94)):
            pts = []
            for t in (a, b):
                zs = float(_ligne(t, 2))
                x, y, _ = (float(v) for v in _coque(t, 1.0, 0.0))
                yb = float(_bord(t, 0.0))
                pts += [(x, s * v, z) for v, z in ((yb + 0.08, -0.05), (yb - 0.05, -0.05), (y + 0.06, zs + 0.06), (y - 0.08, zs + 0.06))]
            f.volume_convexe(pts)
    # Les oeuvres vives, en quatre tranches : d'un seul tenant, l'enveloppe convexe d'une coque relevée aux deux bouts comblerait le pont.
    x, y, z = _coque(np.array([0.05, 0.2, 0.42, 0.62, 0.8, 0.93]), 0.55, 0.02)
    q = np.minimum(_ligne(_part(x), 3) - 0.1, -0.20)
    for i in range(1, 4):
        f.volume_convexe([(x[k], s * y[k], min(z[k], -0.14)) for k in (i, i + 1) for s in (-1, 1)] + [(x[k], s * 0.12, q[k]) for k in (i, i + 1) for s in (-1, 1)] + [(x[k], s * y[k] * 0.9, -0.13) for k in (i, i + 1) for s in (-1, 1)])
    f.volume((1.22, 0, 1.6), (0.36, 0.36, 3.2))
    f.volume((-5.05, 0, 0.72), (0.5, 1.3, 0.5))
