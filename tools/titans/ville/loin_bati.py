"""Bâtir une ville vue de loin : murs, arcades, maisons, halles à cadran, arbres, en quadrilatères posés sur la planche.

Tout se trace dans un repère local en mètres, façade vers −y, z vers le haut, chaque face dans le sens direct vue du dehors.
Un `Bati` garde, par quadrilatère : quatre points, leurs places dans une bande de la planche (mètres), la lumière et la mousse.

    b = maison(3, "longue")
    ville.poser(b, x, y, z, lacet, teintes)
"""
from __future__ import annotations

import math

import numpy as np

from .loin_planche import BANDES, CASE, LONG, LUMIERES, SOLS

UTILE = 14.0                                                            # la hauteur d'une bande sans ses marges
Z = (0.0, 0.0, 1.0)


class Bati:
    def __init__(self):
        self.p, self.uv, self.b, self.a, self.n = [], [], [], [], []
        self.lots = []                                                   # des pièces déjà figées, posées ailleurs

    # ------------------------------------------------------------ le trait
    def quad(self, p, uv, bande, lum=0.0, mousse=0.0, n=None):
        """p : 4 points (3 se ferment tout seuls) ; uv : 4 couples en mètres (le long de la bande, au-dessus de son pied)."""
        if len(p) == 3:
            p, uv = (*p, p[2]), (*uv, uv[2])
            n = None if n is None else (*n, n[2])
        self.p.append(p), self.uv.append(uv), self.b.append(BANDES[bande]), self.a.append((lum, mousse)), self.n.append(n)

    def fige(self) -> dict:
        """Les tableaux de la pièce : P (q,4,3), N (q,4,3), U (q,4,2) en mètres, B (q), A (q,2)."""
        lots = list(self.lots)
        if self.p:
            P = np.asarray(self.p, np.float64)
            n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) + np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 0])
            N = np.repeat((n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12))[:, None], 4, 1)
            for i, q in enumerate(self.n):
                if q is not None:
                    N[i] = q
            lots.append({"P": P, "N": N, "U": np.asarray(self.uv, np.float64), "B": np.asarray(self.b, np.int8), "A": np.asarray(self.a, np.float32)})
        return {k: np.concatenate([l[k] for l in lots]) for k in ("P", "N", "U", "B", "A")} if lots else None

    def poser(self, piece, x=0.0, y=0.0, z=0.0, lacet=0.0, teintes=None, eteindre=None, echelle=1.0):
        """Pose une pièce (Bati ou tableaux). teintes : {bande: décalage en cases} ; lacet en degrés ; eteindre : part de fenêtres éteintes."""
        t = piece.fige() if isinstance(piece, Bati) else piece
        if t is None:
            return
        c, s = math.cos(math.radians(lacet)), math.sin(math.radians(lacet))
        R = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1.0]])
        U, A = t["U"], t["A"]
        if teintes:
            d = np.zeros(len(BANDES))
            for k, v in teintes.items():
                d[BANDES[k]] = CASE * v
            U = U.copy()
            U[..., 0] = (U[..., 0] + d[t["B"]][:, None])
        if eteindre is not None and (A[:, 0] > 0).any():
            A = A.copy()
            alea = np.random.default_rng(abs(hash((round(x, 1), round(y, 1), round(z, 1)))) % 2 ** 32)
            A[:, 0] *= np.where(alea.random(len(A)) < eteindre, 0.0, 1.0)
        self.lots.append({"P": t["P"] * echelle @ R + (x, y, z), "N": t["N"] @ R, "U": U, "B": t["B"], "A": A})

    # ------------------------------------------------------------ les solides
    def pave(self, x0, x1, y0, y1, z0, z1, bande, case=0, faces="nsewh", zt=0.0, mousse=0.0, dessus=None):
        """Un pavé droit. faces : n (+y), s (−y), e (+x), w (−x), h dessus, b dessous. dessus : (bande, case) du dessus."""
        for f in faces:
            if f == "h":
                bb, cc = dessus or (bande, case)
                dalle(self, x0, x1, y0, y1, z1, bb, cc, mousse)
            elif f == "b":
                self.quad([(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], [(CASE * case + 1 + u, v) for u, v in ((0, 1), (4, 1), (4, 4), (0, 4))], bande)
            else:
                o, u, l = {"s": ((x0, y0), (1, 0), x1 - x0), "n": ((x1, y1), (-1, 0), x1 - x0), "e": ((x1, y0), (0, 1), y1 - y0), "w": ((x0, y1), (0, -1), y1 - y0)}[f]
                Face(self, (*o, 0.0), u).pan(0, l, z0, z1, bande, case, zt=zt, mousse=mousse)


def dalle(b: Bati, x0, x1, y0, y1, z, bande="sol", case=0, mousse=0.0, pas=CASE - 2):
    """Un sol plat, découpé pour rester dans sa case."""
    nx, ny = max(1, math.ceil((x1 - x0) / pas)), max(1, math.ceil((y1 - y0) / UTILE))
    dx, dy, c = (x1 - x0) / nx, (y1 - y0) / ny, CASE * case + 1
    for i in range(nx):
        for j in range(ny):
            a, d = x0 + i * dx, y0 + j * dy
            b.quad([(a, d, z), (a + dx, d, z), (a + dx, d + dy, z), (a, d + dy, z)], [(c, 0), (c + dx, 0), (c + dx, dy), (c, dy)], bande, mousse=mousse)


class Face:
    """Un plan vertical : origine en bas à gauche vue du dehors, u vers la droite, n vers le dehors."""

    def __init__(self, b: Bati, o, u):
        q = math.hypot(u[0], u[1])
        self.b, self.o, self.u = b, o, (u[0] / q, u[1] / q)
        self.n = (self.u[1], -self.u[0])

    def pt(self, x, z, d=0.0):
        return (self.o[0] + self.u[0] * x + self.n[0] * d, self.o[1] + self.u[1] * x + self.n[1] * d, self.o[2] + z)

    def pan(self, x0, x1, z0, z1, bande, case=0, d=0.0, zt=None, lum=0.0, mousse=0.0, xt=None):
        """Un rectangle plein. zt : hauteur dans la bande du bord bas (par défaut z0). Découpé si la bande est trop courte."""
        if x1 - x0 < 1e-3 or z1 - z0 < 1e-3:
            return
        continu = bande == "muraille"
        nz = max(1, math.ceil((z1 - z0) / UTILE - 1e-6))
        nx = 1 if continu else max(1, math.ceil((x1 - x0) / UTILE - 1e-6))
        dz, dx = (z1 - z0) / nz, (x1 - x0) / nx
        zt = min(z0, UTILE - dz) if zt is None and z0 > 0 else max(0.0, min(zt or 0.0, UTILE - dz))
        for i in range(nx):
            a = x0 + i * dx
            xa = (a if xt is None else xt + i * dx) if continu else CASE * case + 1 + (0 if nx > 1 else min(max(0, a % UTILE), UTILE - dx))
            for j in range(nz):
                c, t = z0 + j * dz, (zt if nz == 1 else 0.0)
                self.b.quad([self.pt(a, c, d), self.pt(a + dx, c, d), self.pt(a + dx, c + dz, d), self.pt(a, c + dz, d)],
                            [(xa, t), (xa + dx, t), (xa + dx, t + dz), (xa, t + dz)], bande, lum, mousse)

    def poly(self, pts, bande, case=0, lum=0.0, mousse=0.0, zt=0.0):
        """Trois ou quatre points (x, z[, d]), dans le sens direct vu du dehors."""
        q = [p if len(p) == 3 else (*p, 0.0) for p in pts]
        bas = min(p[1] for p in q)
        g = min(p[0] for p in q)
        c = 0 if bande == "muraille" else CASE * case + 1 - g + min(max(0, g % UTILE), 4)
        self.b.quad([self.pt(*p) for p in q], [(c + p[0], min(UTILE, zt + p[1] - bas)) for p in q], bande, lum, mousse)

    def bloc(self, x0, x1, z0, z1, d0, d1, bande, case=0, faces="fgdh", mousse=0.0):
        """Un pavé qui sort du mur, de d0 à d1. faces : f devant, g gauche, d droite, h dessus, b dessous."""
        c = CASE * case + 1 if bande != "muraille" else x0
        e, l, h = d1 - d0, x1 - x0, z1 - z0
        t = lambda *v: [(c + min(u, UTILE), min(w, UTILE)) for u, w in v]
        if "f" in faces:
            self.pan(x0, x1, z0, z1, bande, case, d1, zt=min(z0 % UTILE, max(0, UTILE - h)), mousse=mousse)
        if "g" in faces:
            self.b.quad([self.pt(x0, z0, d0), self.pt(x0, z0, d1), self.pt(x0, z1, d1), self.pt(x0, z1, d0)], t((0, 0), (e, 0), (e, h), (0, h)), bande)
        if "d" in faces:
            self.b.quad([self.pt(x1, z0, d1), self.pt(x1, z0, d0), self.pt(x1, z1, d0), self.pt(x1, z1, d1)], t((0, 0), (e, 0), (e, h), (0, h)), bande)
        if "h" in faces:
            self.b.quad([self.pt(x0, z1, d1), self.pt(x1, z1, d1), self.pt(x1, z1, d0), self.pt(x0, z1, d0)], t((0, 6), (l, 6), (l, 6 + e), (0, 6 + e)), bande, mousse=mousse)
        if "b" in faces:
            self.b.quad([self.pt(x0, z0, d0), self.pt(x1, z0, d0), self.pt(x1, z0, d1), self.pt(x0, z0, d1)], t((0, 6), (l, 6), (l, 6 + e), (0, 6 + e)), bande)

    def lueur(self, x0, x1, z0, z1, d, genre, lum):
        """Un rectangle de la bande des lumières : la case entière."""
        c = CASE * LUMIERES[genre]
        self.b.quad([self.pt(x0, z0, d), self.pt(x1, z0, d), self.pt(x1, z1, d), self.pt(x0, z1, d)],
                    [(c + .25, -.75), (c + 15.75, -.75), (c + 15.75, 14.75), (c + .25, 14.75)], "lumiere", lum)

    def fenetre(self, xc, z, l, h, genre="carreaux", lum=0.0, d=0.0, bois=0, appui=True):
        e = 0.13
        self.bloc(xc - l / 2 - e, xc + l / 2 + e, z - e, z + h + e, d, d + 0.14, "bois", bois)
        self.lueur(xc - l / 2, xc + l / 2, z, z + h, d + 0.17, genre, lum)
        if appui:
            self.bloc(xc - l / 2 - .3, xc + l / 2 + .3, z - .34, z - .16, d, d + .34, "pierre", 1, "fgdh")

    def arc(self, x0, x1, z0, z1, l, naissance, prof, bande="muraille", case=0, fond="bois", fond_case=3, pointe=0.35, n=6, lum=0.0, genre="verriere", mousse=0.0):
        """Une baie en arc dans un pan de mur : jambages, voussure, tableau, fond en retrait (éclairé si lum)."""
        xc, r = (x0 + x1) / 2, l / 2
        xa, xb = xc - r, xc + r
        R = r * (1 + pointe)                                             # deux arcs, centrés au-delà de l'axe : plus pointu si pointe grandit
        demi = []
        fin = math.acos(max(-1, (R - r) / R))
        for i in range(n + 1):
            a = fin * i / n
            demi.append((xa + R - R * math.cos(a), naissance + R * math.sin(a)))
        courbe = demi + [(2 * xc - x, z) for x, z in reversed(demi[:-1])]
        cle = courbe[n][1]
        z1 = max(z1, cle + 0.4)
        k = dict(mousse=mousse)
        self.pan(x0, xa, z0, naissance, bande, case, **k), self.pan(xb, x1, z0, naissance, bande, case, **k)
        self.pan(x0, xa, naissance, z1, bande, case, **k), self.pan(xb, x1, naissance, z1, bande, case, **k)
        t = (naissance - z0) % UTILE if z1 - z0 <= UTILE else 0
        for (a, za), (c, zc) in zip(courbe, courbe[1:]):
            self.poly([(a, za), (c, zc), (c, z1), (a, z1)], bande, case, zt=min(t, 6), **k)
            self.b.quad([self.pt(a, za, 0), self.pt(a, za, -prof), self.pt(c, zc, -prof), self.pt(c, zc, 0)], [(1, 1), (1, 1 + prof), (2.5, 1 + prof), (2.5, 1)], "pierre")
        for x, s in ((xa, 1), (xb, -1)):
            q = [self.pt(x, z0, 0), self.pt(x, z0, -prof), self.pt(x, naissance, -prof), self.pt(x, naissance, 0)]
            self.b.quad(q if s < 0 else [q[1], q[0], q[3], q[2]], [(1, 0), (1 + prof, 0), (1 + prof, min(12, naissance - z0)), (1, min(12, naissance - z0))], "pierre")
        if lum > 0:
            self.lueur(xa, xb, z0, cle, -prof, genre, lum)
        else:
            self.pan(xa, xb, z0, cle, fond, fond_case, d=-prof, zt=0)
        return cle


# ================================================================ toits
def toit(b: Bati, w, d, z, h, debord=0.8, genre="croupe", case=0, mur=("colombage", 0), ep=0.3, faitage=True):
    """Un toit d'ardoise sur un rectangle centré. croupe : quatre pans ; batiere : faîte selon x, deux pignons ; proue : faîte selon y."""
    if genre == "proue":
        c = Bati()
        toit(c, d, w, z, h, debord, "batiere", case, mur, ep, faitage)
        b.poser(c, lacet=90)
        return
    W, D, zb = w / 2 + debord, d / 2 + debord, z - 0.35
    f = 0.30                                                             # le coyau : le bas du pan s'adoucit
    yc, zc = D * (1 - f) , z + h * 0.20
    zf = z + h
    u = CASE * case + 1
    r = max(0.0, (w - d) / 2) if genre == "croupe" else W
    rc = r + (W - r) * (1 - f) if genre == "croupe" else W
    p1, p2 = math.hypot(D - yc, zc - zb), math.hypot(yc, zf - zc)
    k = min(1.0, UTILE / (p1 + p2))
    l = lambda x: u + min(UTILE, x)
    for s in (1, -1):                                                    # les deux longs pans : vers −y puis vers +y
        P = lambda x, y, zz: (s * x, s * y, zz)
        b.quad([P(-W, -D, zb), P(W, -D, zb), P(rc, -yc, zc), P(-rc, -yc, zc)], [(u, 0), (l(2 * W), 0), (l(W + rc), p1 * k), (l(W - rc), p1 * k)], "ardoise")
        b.quad([P(-rc, -yc, zc), P(rc, -yc, zc), P(r, 0, zf), P(-r, 0, zf)], [(l(W - rc), p1 * k), (l(W + rc), p1 * k), (l(W + r), (p1 + p2) * k), (l(W - r), (p1 + p2) * k)], "ardoise")
        if genre == "croupe":
            b.quad([P(W, -D, zb), P(W, D, zb), P(rc, yc, zc), P(rc, -yc, zc)], [(u, 0), (l(2 * D), 0), (l(D + yc), p1 * k), (l(D - yc), p1 * k)], "ardoise")
            b.quad([P(rc, -yc, zc), P(rc, yc, zc), P(r, 0, zf)], [(l(D - yc), p1 * k), (l(D + yc), p1 * k), (l(D), (p1 + p2) * k)], "ardoise")
        else:                                                            # pignon, en retrait du débord
            x, y = w / 2, d / 2
            zp = zc + (zf - zc) * max(0, 1 - y / yc) if y < yc else zb + (zc - zb) * (D - y) / (D - yc)
            m, c = mur
            g = CASE * c + 1 if m != "muraille" else 0
            b.quad([P(x, -y, z - .4), P(x, y, z - .4), P(x, y, zp), P(x, -y, zp)], [(g, 0), (g + d, 0), (g + d, zp - z + .4), (g, zp - z + .4)], m)
            haut = [(y, zp), (min(y, yc), max(zp, zc)), (0, zf)]
            b.quad([P(x, -haut[1][0], haut[1][1]), P(x, haut[1][0], haut[1][1]), P(x, 0, zf)], [(g, 1), (g + 2 * haut[1][0], 1), (g + haut[1][0], min(UTILE, 1 + zf - haut[1][1]))], m)
            if y > yc:
                b.quad([P(x, -y, zp), P(x, y, zp), P(x, yc, zc), P(x, -yc, zc)], [(g, 0), (g + 2 * y, 0), (g + y + yc, zc - zp), (g + y - yc, zc - zp)], m)
            for q0, q1 in (((-D, zb), (-yc, zc)), ((-yc, zc), (0, zf)), ((0, zf), (yc, zc)), ((yc, zc), (D, zb))):      # planche de rive
                b.quad([P(W, q0[0], q0[1] - ep), P(W, q1[0], q1[1] - ep), P(W, q1[0], q1[1]), P(W, q0[0], q0[1])], [(1, 0), (4, 0), (4, ep), (1, ep)], "bois")
                if q0[0] < 0:
                    b.quad([P(W, q0[0], q0[1] - ep), P(w / 2, q0[0], q0[1] - ep), P(w / 2, q1[0], q1[1] - ep), P(W, q1[0], q1[1] - ep)], [(1, 0), (2, 0), (2, 3), (1, 3)], "bois")
                else:
                    b.quad([P(W, q1[0], q1[1] - ep), P(W, q0[0], q0[1] - ep), P(w / 2, q0[0], q0[1] - ep), P(w / 2, q1[0], q1[1] - ep)], [(1, 0), (2, 0), (2, 3), (1, 3)], "bois")
    b.pave(-W, W, -D, D, zb - ep, zb, "bois", 1, "nsewb" if genre == "croupe" else "nsb")
    if faitage:
        b.pave(-r - .05, r + .05, -.16, .16, zf - .15, zf + .22, "ardoise", 3, "nsewh")
        for x in (-r, r):
            fleuron(b, x, 0, zf, 1.5)


def fleuron(b: Bati, x, y, z, h=1.6, e=0.16):
    """Un épi de faîtage en laiton : quatre faces."""
    c = CASE * LUMIERES["laiton"] + 4
    coin = [(x + e, y - e, z), (x + e, y + e, z), (x - e, y + e, z), (x - e, y - e, z)]
    for k in range(4):
        b.quad([coin[k], coin[(k + 1) % 4], (x, y, z + h)], [(c, 2), (c + .4, 2), (c + .2, 4)], "lumiere")


def fleche(b: Bati, n, r, z, h, debord=0.6, case=0, phase=None, coyau=True):
    """Un toit en pointe sur un polygone à n côtés."""
    ph = math.pi / n if phase is None else phase
    R = (r + debord) / math.cos(math.pi / n)
    prof = [(R, z - .3), (R * .62, z + h * .24), (0, z + h)] if coyau else [(R, z - .3), (0, z + h)]
    pt = lambda q, i, zz: (q * math.cos(ph + math.tau * i / n), q * math.sin(ph + math.tau * i / n), zz)
    u, v = CASE * case + 1, 0.0
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        p = min(UTILE - v, math.hypot(r0 - r1, z1 - z0))
        for i in range(n):
            a = min(UTILE, 2 * r0 * math.sin(math.pi / n))
            q = min(a, 2 * r1 * math.sin(math.pi / n))
            pts, uv = [pt(r0, i, z0), pt(r0, i + 1, z0), pt(r1, i + 1, z1), pt(r1, i, z1)], [(u, v), (u + a, v), (u + (a + q) / 2, v + p), (u + (a - q) / 2, v + p)]
            b.quad(pts[:3] if r1 == 0 else pts, uv[:3] if r1 == 0 else uv, "ardoise")
        v += p
    for i in range(n):
        b.quad([pt(0, 0, z - .3), pt(R, i + 1, z - .3), pt(R, i, z - .3)], [(2, 2), (4, 2), (4, 4)], "bois")
    fleuron(b, 0, 0, z + h - .5, 2.4)


def tour_ronde(b: Bati, r, z0, z1, n=12, bande="pierre", case=0, x=0.0, y=0.0, ceinture=()):
    ph = math.pi / n
    R = r / math.cos(ph)
    for i in range(n):
        a0, a1 = ph + math.tau * i / n, ph + math.tau * (i + 1) / n
        f = Face(b, (x + R * math.cos(a0), y + R * math.sin(a0), 0.0), (math.cos(a1) - math.cos(a0), math.sin(a1) - math.sin(a0)))
        l = 2 * R * math.sin(ph)
        f.pan(0, l, z0, z1, bande, case, xt=i * l, zt=0)
        for zc, e, h in ceinture:
            f.bloc(-.05, l + .05, zc, zc + h, 0, e, "pierre", 1, "fhb")


# ================================================================ maisons
def _rangee(f: Face, l, z, n, lf, hf, alea, p=0.55, genre=None, bois=0, d=0.0, marge=0.9):
    """n fenêtres sur une largeur l."""
    for i in range(n):
        x = marge + (l - 2 * marge) * (i + .5) / n
        f.fenetre(x, z, lf, hf, genre or ("carreaux" if (i * 7 + int(z * 3)) % 3 else "vantaux"), float(alea.uniform(.45, 1)) if alea.random() < p else 0.0, d, bois, appui=False)


def _faces(b, w, d, x=0.0, y=0.0):
    return (Face(b, (x - w / 2, y - d / 2, 0), (1, 0)), w), (Face(b, (x + w / 2, y - d / 2, 0), (0, 1)), d), (Face(b, (x + w / 2, y + d / 2, 0), (-1, 0)), w), (Face(b, (x - w / 2, y + d / 2, 0), (0, -1)), d)


def _cheminee(b, x, y, z0, z1, e=0.55):
    b.pave(x - e, x + e, y - e, y + e, z0, z1, "pierre", 3, "nsewh")
    b.pave(x - e - .15, x + e + .15, y - e - .15, y + e + .15, z1 - .5, z1 - .25, "pierre", 6, "nsewhb")
    for s in (-.25, .25):
        b.pave(x + s - .16, x + s + .16, y - .16, y + .16, z1, z1 + .55, "pierre", 4, "nsewh")


def _lucarne(b, x, y, z, l, h, alea, case=0):
    """Une petite fenêtre de toit, façade vers −y."""
    c = Bati()
    for f, e in _faces(c, l, 2.4, 0, 1.2)[:2] + _faces(c, l, 2.4, 0, 1.2)[3:]:
        f.pan(0, e, 0, h, "colombage", 1, zt=.3)
    _faces(c, l, 2.4, 0, 1.2)[0][0].fenetre(l / 2, .35, l - .75, h - .6, "vantaux", float(alea.uniform(.5, 1)) if alea.random() < .6 else 0, appui=False)
    t = Bati()
    toit(t, l, 2.4, h, 1.1, .35, "proue", case, faitage=False, ep=.14)
    c.poser(t, 0, 1.2)
    b.poser(c, x, y, z)


def maison(graine, genre="longue", p=0.55) -> dict:
    """Une maison, façade vers −y, pied à z 0, enfoncée de 2 m pour s'asseoir sur un sol inégal."""
    al = np.random.default_rng(graine)
    b, pied, ar = Bati(), -2.0, int(al.integers(8))
    bois = int(al.integers(4))
    if genre == "ronde":
        r, h = float(al.uniform(2.8, 3.6)), float(al.uniform(13, 21))
        tour_ronde(b, r, pied, h, 12, "pierre", int(al.integers(3)), ceinture=((3.4, .22, .35), (h - 3.6, .28, .4)))
        for k in range(int(h // 3.4)):
            a = math.pi * 1.5 + (k % 3 - 1) * math.tau / 12
            f = Face(b, (r * math.cos(a) + .5 * math.sin(a), r * math.sin(a) - .5 * math.cos(a), 0), (-math.sin(a), math.cos(a)))
            f.fenetre(.5, 1.4 + 3.3 * k, .8, 1.5, "haute", float(al.uniform(.5, 1)) if al.random() < p else 0, .06, bois, False)
        fleche(b, 12, r, h, float(al.uniform(6.5, 9)), .55, ar)
        return b.fige()
    if genre == "haute":
        w, d, n = float(al.uniform(6.4, 8.2)), float(al.uniform(6.8, 8)), int(al.integers(4, 6))
        h = 3.3 + 3 * (n - 1)
        bande, c = ("crepi", "colombage", "pierre")[int(al.integers(3))], int(al.integers(8))
        for k, (f, l) in enumerate(_faces(b, w, d)):
            f.pan(0, l, pied, 3.3, "pierre", int(al.integers(3)), zt=0)
            f.pan(0, l, 3.3, h - 3, bande, c, zt=.3)
            f.pan(0, l, h - 3, h, "bois", bois, zt=5)
            f.bloc(-.1, l + .1, 3.15, 3.45, 0, .22, "pierre", 6, "fhb"), f.bloc(-.1, l + .1, h - 3.15, h - 2.85, 0, .25, "bois", bois, "fhb")
            m = max(2, int(l / 2.3))
            for e in range(n):
                z = .9 if e == 0 else 3.3 + 3 * (e - 1) + .8
                if e == n - 1:
                    _rangee(f, l, z - .1, int(l / 1.35), 1.0, 1.75, al, min(1, p * 1.35), "vantaux", bois, marge=.35)
                elif k != 2 or al.random() < .4:
                    _rangee(f, l, z, m, 1.0, 1.55, al, p, None, bois)
        toit(b, w, d, h, float(al.uniform(4.2, 6)), .95, "croupe", ar) if al.random() < .6 else toit(b, w, d, h, 5.0, .8, "proue", ar, ("colombage", c))
        _cheminee(b, w * .28, d * .2, h + 1, h + 5.6)
        return b.fige()
    if genre == "pignon":
        w, d, n = float(al.uniform(7.2, 9)), float(al.uniform(8.5, 10.5)), int(al.integers(2, 4))
        h, c = 3.3 + 2.9 * (n - 1), int(al.integers(8))
        for k, (f, l) in enumerate(_faces(b, w, d)):
            f.pan(0, l, pied, 3.3, "pierre", int(al.integers(3)), zt=0)
            s = .35 if k == 0 else 0
            f.pan(0, l, 3.3, h, "colombage", c, d=s, zt=.3)
            if s:
                f.bloc(0, l, 3.1, 3.3, 0, s + .1, "bois", bois, "fgdb")
                f.bloc(0, l, 3.3, h, 0, s, "colombage", c, "gd")
            if k != 2:
                for e in range(n):
                    _rangee(f, l, .9 if e == 0 else 4.1 + 2.9 * (e - 1), int(l / (2.2 if k == 0 else 2.9)), 1.15, 1.6, al, p, None, bois, d=s if e else 0)
        toit(b, w + .3, d + .4, h, float(al.uniform(5, 6.4)), .8, "proue", ar, ("colombage", c))
        f = Face(b, (-w / 2, -d / 2 - .2, 0), (1, 0))
        f.fenetre(w / 2, h + .7, 1.3, 1.7, "vantaux", .9 if al.random() < .8 else 0, .1, bois, False)
        _cheminee(b, -w * .25, d * .22, h + 1, h + 6)
        return b.fige()
    if genre == "galerie":
        w, d = float(al.uniform(11, 14)), float(al.uniform(7, 8.4))
        c = int(al.integers(8))
        for k, (f, l) in enumerate(_faces(b, w, d)):
            if k == 0:
                m = max(3, int(l / 2.7))
                f.pan(0, l, pied, 0.05, "pierre", 2)
                for i in range(m):
                    f.arc(l * i / m, l * (i + 1) / m, 0, 3.7, l / m - .75, 2.0, 1.6, "pierre", 1, pointe=.15, n=4, lum=float(al.uniform(.5, 1)) if al.random() < .7 else 0, genre="verriere")
            else:
                f.pan(0, l, pied, 3.7, "pierre", 1, zt=0)
            f.pan(0, l, 3.7, 6.7, "crepi", c, zt=3)
            f.bloc(-.1, l + .1, 3.6, 3.9, 0, .25, "pierre", 6, "fhb")
            if k != 2:
                _rangee(f, l, 4.5, int(l / 1.75), 1.05, 1.5, al, p, None, bois, marge=.5)
        toit(b, w, d, 6.7, float(al.uniform(3.8, 4.8)), 1.0, "croupe", ar)
        for x in (-w * .24, w * .2):
            _lucarne(b, x, -d / 2 + .9, 7.2, 1.7, 1.8, al, ar)
        _cheminee(b, w * .1, d * .12, 9, 12.4)
        return b.fige()
    # longue : pierre en bas, étage de bois qui avance, ligne de fenêtres, quatre pans
    w, d = float(al.uniform(10.5, 14)), float(al.uniform(7, 8.6))
    c, av = int(al.integers(8)), .45
    for k, (f, l) in enumerate(_faces(b, w, d)):
        f.pan(0, l, pied, 3.3, "pierre", int(al.integers(4)), zt=0)
        if k != 2:
            _rangee(f, l, .8, int(l / 2.9), 1.35, 1.7, al, p, "haute", bois)
    for k, (f, l) in enumerate(_faces(b, w + 2 * av, d + 2 * av)):
        f.pan(0, l, 3.3, 6.4, "colombage", c, zt=3.05)
        f.bloc(-.05, l + .05, 3.1, 3.35, -.5, .08, "bois", bois, "fb")
        if k != 2:
            _rangee(f, l, 4.1, int(l / 1.6), 1.0, 1.6, al, min(1, p * 1.2), None, bois, marge=.45)
    b.pave(-w / 2 - av, w / 2 + av, -d / 2 - av, d / 2 + av, 3.3, 6.4, "bois", bois, "b")
    toit(b, w + 2 * av, d + 2 * av, 6.4, float(al.uniform(3.9, 5)), 1.0, "croupe", ar)
    if al.random() < .7:
        _lucarne(b, float(al.uniform(-.2, .2)) * w, -d / 2 + .2, 6.9, 2.0, 1.9, al, ar)
    _cheminee(b, -w * .2, d * .1, 9, 12.4)
    return b.fige()


def palais(graine, w=52.0, d=14.0, etages=4, ht=9.0, p=0.5, bouts="tours") -> dict:
    """Un long corps de logis, façade vers −y : arcades au pied, étages de fenêtres, grand toit d'ardoise à lucarnes, tours ou avant-corps aux bouts."""
    al, b = np.random.default_rng(graine), Bati()
    he, rez = 3.9, 5.4
    h = rez + he * (etages - 1)
    c, ar, bois, bande = int(al.integers(8)), int(al.integers(8)), int(al.integers(4)), ("pierre", "crepi", "colombage")[int(al.integers(3))]
    for k, (f, l) in enumerate(_faces(b, w, d)):
        f.pan(0, l, -3, 0.0, "muraille", zt=0)
        n = max(2, round(l / 4.4))
        for i in range(n):
            if k == 2:
                f.pan(l * i / n, l * (i + 1) / n, 0, rez, "muraille", zt=2)
            else:
                f.arc(l * i / n, l * (i + 1) / n, 0, rez, l / n - 1.3, 2.5, 1.7, "muraille", lum=float(al.uniform(.4, 1)) if al.random() < .5 else 0, genre="verriere", pointe=.2, n=4)
        f.pan(0, l, rez, h, bande if k != 2 else "crepi", c, zt=3.0)
        for z in (rez - .1, *(rez + he * (e + 1) - .2 for e in range(etages - 2)), h - .4):
            f.bloc(-.2, l + .2, z, z + .38, 0, .32, "pierre", 1, "fhb")
        if k != 2:
            m = max(2, round(l / 2.5))
            for e in range(etages - 1):
                haute = al.random() < .35
                for i in range(m):
                    lum = float(al.uniform(.35, 1)) if al.random() < p else 0.0
                    f.lueur(l * (i + .5) / m - .62, l * (i + .5) / m + .62, rez + he * e + .9, rez + he * e + 3.15, .07, "haute" if haute else "carreaux", lum)
            for i in range(0, n + 1, 3):
                f.bloc(l * i / n - .35, l * i / n + .35, rez, h - .4, 0, .4, bande, c, "fgd")
    toit(b, w, d, h, ht, 1.1, "croupe", ar)
    for s in (-1, 1):
        m = max(1, int(w / 9))
        for i in range(m):
            q = Bati()
            _lucarne(q, 0, 0, 0, 2.6, 2.5, al, ar)
            b.poser(q, s * (w * (i + .5) / m - w / 2) * .82, -s * (d / 2 - .5) if s > 0 else (d / 2 - .5), h + .7, 0 if s > 0 else 180)
    for i in range(max(1, int(w / 16))):
        _cheminee(b, w * ((i + .5) / max(1, int(w / 16)) - .5) * .8, d * .12, h + ht * .4, h + ht + 1.8, .8)
    for s in (-1, 1):
        if bouts == "tours":
            q, r = Bati(), d * .26
            tour_ronde(q, r, -3, h + 3.4, 10, "pierre", int(al.integers(3)), ceinture=((rez, .25, .4), (h + .4, .3, .45)))
            for e in range(etages):
                a = -math.pi / 2
                f = Face(q, (-.55, -r - .05, 0), (1, 0))
                f.fenetre(.55, 1.6 + he * e, .9, 2.0, "haute", float(al.uniform(.5, 1)) if al.random() < .7 else 0, .06, bois, False)
            fleche(q, 10, r, h + 3.4, d * .72, .5, ar)
            b.poser(q, s * (w / 2 - .4), -d / 2 + .6)
        elif bouts == "pignons":
            q, l = Bati(), d * .78
            for k, (f, e) in enumerate(_faces(q, l, d * .5)):
                f.pan(0, e, -3, h + 1.5, bande, c, zt=0)
                if k == 0:
                    for z in range(etages):
                        for x in (.28, .72):
                            f.lueur(e * x - .7, e * x + .7, 1.2 + he * z, 3.6 + he * z, .07, "haute", float(al.uniform(.5, 1)) if al.random() < .7 else 0)
            toit(q, l, d * .5, h + 1.5, ht * .85, .8, "proue", ar, (bande, c))
            b.poser(q, s * (w / 2 - l / 2 + .5), -d / 2)
    return b.fige()


def dome(graine, a, c, h, cotes=14, rangs=9) -> dict:
    """Une écaille nue de la vieille carapace qui perce entre les maisons : calotte moussue, côtes creuses."""
    al, b = np.random.default_rng(graine), Bati()
    k = al.uniform(.94, 1.05, (rangs + 1, cotes))
    def pt(j, i, e=1.0):
        t, f = math.pi / 2 * j / rangs, math.tau * i / cotes
        r = math.cos(t) ** .8 * (k[j, i % cotes] if j < rangs else 1) * e
        return (a * r * math.cos(f), c * r * math.sin(f), h * math.sin(t) ** 1.1 * e - 6 * (j == 0))
    for j in range(rangs):
        for i in range(cotes):
            mousse = float(np.clip(.35 + .5 * j / rangs + al.uniform(-.25, .2), 0, 1))
            bande, cc = ("sol", SOLS["mousse"]) if mousse > .62 else ("muraille", 0)
            g, d = i + .06, i + .94
            def au(j, x):
                i0 = int(math.floor(x)); t = x - i0
                p, q = pt(j, i0), pt(j, i0 + 1)
                n = 1 + .035 * math.sin(math.pi * t)
                return tuple((p[m] * (1 - t) + q[m] * t) * n for m in range(3))
            for x0, x1 in ((g, i + .5), (i + .5, d)):
                P = [au(j, x0), au(j, x1), au(j + 1, x1), au(j + 1, x0)]
                u = CASE * cc + 1 + 6 * (x0 - i)
                b.quad(P, [(u, 1), (u + 5, 1), (u + 5, 9), (u, 9)], bande, mousse=mousse)
            P = [tuple(v * .97 for v in au(j, i)), au(j, g), au(j + 1, g), tuple(v * .97 for v in au(j + 1, i))]
            b.quad(P, [(1, 0), (2, 0), (2, 6), (1, 6)], "muraille", mousse=.3)
            P = [au(j, i + .94), tuple(v * .97 for v in au(j, i + 1)), tuple(v * .97 for v in au(j + 1, i + 1)), au(j + 1, i + .94)]
            b.quad(P, [(1, 0), (2, 0), (2, 6), (1, 6)], "muraille", mousse=.3)
    return b.fige()


# ================================================================ murs de soutènement
def module(f: Face, l, z0, z1, genre, al, parapet=True, mousse=0.0):
    """Une travée de muraille, de z0 (au plus bas) à z1."""
    h = z1 - z0
    xt = float(al.uniform(0, LONG - 20))
    if genre == "arc" and h > 7:
        g = min(l - 2.4, h * .62)
        etages = 2 if h > 24 else 1
        pas_z = h / etages
        for e in range(etages):
            a, c = z0 + e * pas_z, z0 + (e + 1) * pas_z
            lum = float(al.uniform(.25, .8)) if al.random() < .25 else 0
            n = max(a + 1, c - 1.8 - g * .78)
            f.arc(0, l, a, c, g, n, 2.6, "muraille", fond="muraille", lum=lum, mousse=mousse)
            if e:
                f.bloc(0, l, a - .35, a + .35, 0, .5, "pierre", 1, "fhb")
    elif genre == "jumelles" and h > 9:
        for s in (0, 1):
            f.arc(l * s / 2, l * (s + 1) / 2, z0, z1, l / 2 - 1.7, z1 - 1.8 - (l / 2 - 1.7) * .78, 2.0, "muraille", fond="muraille", lum=float(al.uniform(.3, .9)) if al.random() < .3 else 0, mousse=mousse)
    else:
        f.pan(0, l, z0, z1, "muraille", xt=xt, zt=0, mousse=mousse)
        if genre == "percee" and h > 6:
            for r in range(int((h - 3) // 4.2)):
                for i in range(int(al.integers(1, 4))):
                    f.fenetre(l * (i + 1) / 4 + .1, z1 - 4 - 4.2 * r, .9, 1.7, "haute", float(al.uniform(.5, 1)) if al.random() < .55 else 0, 0, 3, False)
    if genre != "nu":                                                    # contrefort à gauche, en deux ressauts
        e, t = .8, z1 - 1.6
        f.bloc(-e, e, z0, t - h * .35, 0, 1.7, "muraille", 0, "fgdh"), f.bloc(-e * .8, e * .8, t - h * .35, t, 0, 1.1, "muraille", 0, "fgdh")
    f.bloc(0, l, z1 - .95, z1 - .45, 0, .55, "pierre", 1, "fhb"), f.bloc(0, l, z1 - .45, z1, 0, .30, "pierre", 1, "fb")
    if parapet:
        f.bloc(0, l, z1, z1 + 1.05, -.45, .0, "pierre", 2, "fh")
        q = Face(f.b, f.pt(l, 0, -.45), (-f.u[0], -f.u[1]))
        q.pan(0, l, z1, z1 + 1.05, "pierre", 2, zt=1)
        for i in range(int(l / 2.4)):
            f.bloc(.5 + 2.4 * i, 1.7 + 2.4 * i, z1 + 1.05, z1 + 1.65, -.45, .0, "pierre", 2, "fgdh")


def muraille(b: Bati, o, u, l, zbas, z1, al, poids=(3, 2, 2, 2), pas=10.5, parapet=True, mousse=0.0, sauf=()):
    """Un long mur : `zbas` est une hauteur ou une fonction de la distance. sauf : intervalles laissés vides."""
    n = max(1, round(l / pas))
    q = math.hypot(*u)
    ux, uy = u[0] / q, u[1] / q
    genres, w = ("arc", "jumelles", "percee", "plein"), np.asarray(poids, float)
    for i in range(n):
        a, m = l * i / n, l / n
        if any(a + m > s0 and a < s1 for s0, s1 in sauf):
            continue
        z0 = min(zbas(a + m * t) for t in (0, .5, 1)) if callable(zbas) else zbas
        if z1 - z0 < 1:
            continue
        module(Face(b, (o[0] + ux * a, o[1] + uy * a, 0.0), (ux, uy)), m, z0, z1, genres[int(al.choice(4, p=w / w.sum()))], al, parapet, mousse)


COTES = {"n": (0, 1), "s": (0, -1), "e": (1, 0), "w": (-1, 0)}


def bord(r, cote):
    """Origine, direction et longueur du côté d'un rectangle (x0, x1, y0, y1), vu du dehors."""
    x0, x1, y0, y1 = r
    return {"n": ((x1, y1), (-1, 0), x1 - x0), "s": ((x0, y0), (1, 0), x1 - x0), "e": ((x1, y0), (0, 1), y1 - y0), "w": ((x0, y1), (0, -1), y1 - y0)}[cote]


def plateau(b: Bati, r, z0, z1, al, cotes="nsew", poids=(3, 2, 2, 2), sol="pave", sauf=None, mousse=0.0, pas=10.5):
    for c in cotes:
        o, u, l = bord(r, c)
        muraille(b, o, u, l, z0, z1, al, poids, pas, sauf=(sauf or {}).get(c, ()), mousse=mousse)
    dalle(b, *r, z1, "sol", SOLS[sol], mousse)


def escalier(b: Bati, o, u, l, z0, z1, large=3.2, pied=None):
    """Une rampe d'escalier le long d'un mur : monte de z0 à z1 sur la longueur l, en saillie de `large`."""
    f = Face(b, (*o, 0.0), u)
    n = max(4, int(l / 3))
    zb = z0 - 3 if pied is None else pied
    for i in range(n):
        a, c = l * i / n, l * (i + 1) / n
        za, zc = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
        b.quad([f.pt(a, zb, large), f.pt(c, zb, large), f.pt(c, zc + 1, large), f.pt(a, za + 1, large)], [(a, 0), (c, 0), (c, min(UTILE, zc + 1 - zb)), (a, min(UTILE, za + 1 - zb))], "muraille")
        b.quad([f.pt(a, za, large - .4), f.pt(c, zc, large - .4), f.pt(c, zc, 0), f.pt(a, za, 0)], [(1, 1), (4, 1), (4, 4), (1, 4)], "sol")
        b.quad([f.pt(a, za + 1, large), f.pt(c, zc + 1, large), f.pt(c, zc + 1, large - .4), f.pt(a, za + 1, large - .4)], [(1, 1), (4, 1), (4, 1.4), (1, 1.4)], "pierre")
        b.quad([f.pt(c, zc, large - .4), f.pt(a, za, large - .4), f.pt(a, za + 1, large - .4), f.pt(c, zc + 1, large - .4)], [(1, 1), (4, 1), (4, 2), (1, 2)], "pierre")
    f.b.quad([f.pt(l, zb, large), f.pt(l, zb, 0), f.pt(l, z1 + 1, 0), f.pt(l, z1 + 1, large)], [(0, 0), (large, 0), (large, min(UTILE, z1 + 1 - zb)), (0, min(UTILE, z1 + 1 - zb))], "muraille")
    f.b.quad([f.pt(0, zb, 0), f.pt(0, zb, large), f.pt(0, z0 + 1, large), f.pt(0, z0 + 1, 0)], [(0, 0), (large, 0), (large, min(UTILE, z0 + 1 - zb)), (0, min(UTILE, z0 + 1 - zb))], "muraille")


def pont(b: Bati, a, c, z, large=5.0, arches=3, ep=2.2, fleche_=4.5):
    """Un pont droit de a vers c, à la hauteur z, sur des arches pendues (sans piles)."""
    dx, dy = c[0] - a[0], c[1] - a[1]
    l = math.hypot(dx, dy)
    u = (dx / l, dy / l)
    n = (u[1], -u[0])
    for s in (1, -1):
        o = (a[0] + n[0] * large / 2, a[1] + n[1] * large / 2, 0) if s > 0 else (c[0] - n[0] * large / 2, c[1] - n[1] * large / 2, 0)
        f = Face(b, o, u if s > 0 else (-u[0], -u[1]))
        m = l / arches
        for k in range(arches):
            pts = [(m * k + m * i / 8, z - ep - fleche_ * (1 - math.sqrt(max(0, 1 - (2 * i / 8 - 1) ** 2)))) for i in range(9)]
            for p, q in zip(pts, pts[1:]):
                f.poly([p, q, (q[0], z + 1), (p[0], z + 1)], "muraille")
                if s > 0:
                    b.quad([f.pt(p[0], p[1], -large), f.pt(q[0], q[1], -large), f.pt(q[0], q[1], 0), f.pt(p[0], p[1], 0)], [(1, 1), (3, 1), (3, 5), (1, 5)], "pierre")
        f.bloc(0, l, z - .2, z + .2, 0, .35, "pierre", 1, "fhb")
    f = Face(b, (a[0] + n[0] * large / 2, a[1] + n[1] * large / 2, 0), u)
    b.quad([f.pt(0, z), f.pt(l, z), f.pt(l, z, -large), f.pt(0, z, -large)], [(1, 1), (14, 1), (14, 6), (1, 6)], "sol")


# ================================================================ cadrans et halles
def cadran(f: Face, xc, zc, r, d=0.0, lum=1.0, chiffres=True, n=32):
    """Un cadran monumental : anneau de laiton en relief, disque éclairé."""
    c = CASE * LUMIERES["cadran" if chiffres else "cadran_nu"] + 8
    q = lambda a, k, e: f.pt(xc + r * k * math.sin(a), zc + r * k * math.cos(a), d + e)
    L = CASE * LUMIERES["laiton"] + 2
    for i in range(n):
        a, g = math.tau * i / n, math.tau * (i + 1) / n                  # a vers g tourne dans le sens des aiguilles : on trace g puis a
        m = lambda t, k: (c + 7.35 * k * math.sin(t), 7 + 7.35 * k * math.cos(t))
        f.b.quad([q(0, 0, .25), q(g, 1, .25), q(a, 1, .25)], [m(0, 0), m(g, 1), m(a, 1)], "lumiere", lum)
        for (k0, e0), (k1, e1), bande in (((1.0, .25), (1.02, .9), "l"), ((1.02, .9), (1.12, .9), "l"), ((1.12, .9), (1.16, 0), "p")):
            uv = [(L, 2), (L + 2, 2), (L + 2, 3), (L, 3)] if bande == "l" else [(1, 1), (3, 1), (3, 2), (1, 2)]
            f.b.quad([q(a, k0, e0), q(g, k0, e0), q(g, k1, e1), q(a, k1, e1)], uv, "lumiere" if bande == "l" else "pierre")


def halle(w, d, h, ht, r, graine=0, zc=None, portail=True, case=0, pied=-3.0, tourelles=True, travees=None) -> dict:
    """Une halle de pierre, pignon vers −y, un cadran de rayon r, toit en proue, contreforts et hautes baies."""
    al, b = np.random.default_rng(graine), Bati()
    c = int(al.integers(3))
    for k, (f, l) in enumerate(_faces(b, w, d)):
        if k in (0, 2):
            zc_ = zc if zc is not None else h - r * .55
            lp = min(w * .42, 11)
            hp = min(lp * 1.25, (zc_ - r * 1.3) * .8)
            if portail and hp > 4:
                f.pan(0, (w - lp - 3) / 2, pied, h, "muraille", zt=0), f.pan((w + lp + 3) / 2, w, pied, h, "muraille", zt=0)
                sup = f.arc((w - lp - 3) / 2, (w + lp + 3) / 2, 0, h, lp, hp * .55, 2.2, "muraille", lum=.95 if k == 0 else .5, genre="verriere", pointe=.3)
                f.pan((w - lp - 3) / 2, (w + lp + 3) / 2, pied, 0, "muraille", zt=0)
                for i in range(7):
                    f.fenetre(w / 2 + (i - 3) * lp / 6, sup + 1.0, .85, 2.2, "haute", float(al.uniform(.6, 1)), 0, 3, False)
            else:
                f.pan(0, w, pied, h, "muraille", zt=0)
            cadran(f, w / 2, zc_, r, 0.05, 1.0)
            for s in (w * .12, w * .88):
                for z in np.arange(4, h - 5, 6.5):
                    f.fenetre(s, z, 1.1, 3.4, "haute", float(al.uniform(.4, 1)) if al.random() < .7 else 0, 0, 3)
        else:
            t = travees or max(3, round(l / 6.5))
            for i in range(t):
                a, m = l * i / t, l / t
                f.arc(a, a + m, h * .18, h, m - 3.0, h * .62, 1.0, "muraille", lum=float(al.uniform(.35, .9)) if al.random() < .75 else .0001, genre="haute", pointe=.5)
                f.pan(a, a + m, pied, h * .18, "muraille", zt=0)
                f.bloc(a - .7, a + .7, pied, h * .8, 0, 2.0, "muraille", 0, "fgdh"), f.bloc(a - .5, a + .5, h * .8, h * .93, 0, 1.2, "pierre", 1, "fgdh")
        for z, e, q in ((h * .18, .35, .45), (h - .7, .6, .7)):
            f.bloc(-.3, l + .3, z, z + q, 0, e, "pierre", 1, "fgdhb")
    toit(b, w, d, h, ht, .9, "proue", case, ("muraille", 0), ep=.5)
    if tourelles:
        for sx in (-1, 1):
            for sy in (-1, 1):
                q = Bati()
                rr = w * .075
                tour_ronde(q, rr, pied, h + 2.5, 8, "pierre", c, ceinture=((h * .5, .3, .5), (h - .6, .4, .7)))
                fleche(q, 8, rr, h + 2.5, w * .30, .35, case)
                b.poser(q, sx * w / 2, sy * d / 2)
    return b.fige()


def beffroi(w, h, hf, r, graine=0, case=0, pied=-3.0, quatre=True) -> dict:
    """Une tour carrée à horloge : base de pierre, chambre des cloches ajourée, flèche."""
    al, b = np.random.default_rng(graine), Bati()
    zc = h - r - 1.6 - h * .13
    for k, (f, l) in enumerate(_faces(b, w, w)):
        f.pan(0, l, pied, h * .87, "pierre", int(al.integers(3)), zt=0)
        for e in (0, l):
            f.bloc(e - .8, e + .8, pied, h * .87, 0, .45, "muraille", 0, "fgd")
        m = 3
        for i in range(m):
            f.arc(l * i / m, l * (i + 1) / m, h * .87, h, l / m - .9, h * .87 + (h * .13) * .45, 1.1, "pierre", 1, lum=.5 if al.random() < .6 else .0001, genre="lanterne", pointe=.3, n=4)
        for z, e, q in ((h * .87 - .5, .55, .7), (h - .5, .7, .8), (zc - r - 2.2, .3, .5)):
            f.bloc(-.45, l + .45, z, z + q, 0, e, "pierre", 1, "fgdhb")
        if quatre or k == 0:
            cadran(f, l / 2, zc, r, .05, 1.0)
        for z in np.arange(2, zc - r - 5, 5.5):
            f.fenetre(l / 2, z, 1.1, 3.0, "haute", float(al.uniform(.4, 1)) if al.random() < .7 else 0, 0, 3)
    fleche(b, 4, w / 2, h, hf, .9, case)
    for sx in (-1, 1):
        for sy in (-1, 1):
            q = Bati()
            q.pave(-.7, .7, -.7, .7, h - .5, h + 2.2, "pierre", 1, "nsewh")
            fleche(q, 4, .7, h + 2.2, 3.6, .2, case, coyau=False)
            b.poser(q, sx * w / 2, sy * w / 2)
    return b.fige()


# ================================================================ vivant
def boule(b: Bati, c, r, graine, case, n=8, m=5, aplati=.8, centre=None, relief=.20):
    """Une touffe de feuillage : sphère bosselée, normales ouvertes depuis le cœur de l'arbre."""
    al = np.random.default_rng(graine)
    k = al.uniform(1 - relief, 1 + relief, (m + 1, n))
    k[0], k[-1] = k[0].mean(), k[-1].mean()
    centre = np.asarray(centre if centre is not None else c, float)
    P = np.array([[(c[0] + r * k[j, i % n] * math.sin(math.pi * j / m) * math.cos(math.tau * i / n + .4 * j), c[1] + r * k[j, i % n] * math.sin(math.pi * j / m) * math.sin(math.tau * i / n + .4 * j),
                   c[2] - r * aplati * k[j, i % n] * math.cos(math.pi * j / m)) for i in range(n + 1)] for j in range(m + 1)])
    N = P - centre + (0, 0, r * .25)
    N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
    u0, v0 = CASE * case + 1 + float(al.uniform(0, 5)), float(al.uniform(0, 5))
    for j in range(m):
        for i in range(n):
            q = ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))
            b.quad([tuple(P[x]) for x in q], [(u0 + r * .9 * (x[1] / n) * 3, v0 + r * .9 * (x[0] / m) * 1.6) for x in q], "sol", 0, .0, [tuple(N[x]) for x in q])


def arbre(graine, h=9.0, essence="erable") -> dict:
    al, b = np.random.default_rng(graine), Bati()
    case = SOLS[essence]
    if essence == "pin":                                                 # un pin d'altitude : étages de branches, tronc nu
        b.pave(-.25, .25, -.25, .25, -2, h * .8, "bois", 3, "nsew")
        for i in range(4):
            z, r = h * (.34 + .17 * i), h * (.24 - .045 * i)
            boule(b, (al.uniform(-.1, .1) * r, al.uniform(-.1, .1) * r, z), r, graine * 7 + i, case, 7, 4, .55, (0, 0, h * .3), .28)
        return b.fige()
    b.pave(-.3, .3, -.3, .3, -2, h * .5, "bois", 3, "nsew")
    coeur = (0, 0, h * .58)
    for i in range(5):
        a, q = math.tau * (i / 5 + al.uniform(-.06, .06)), h * .21 if i else 0
        boule(b, (q * math.cos(a), q * math.sin(a), h * (.60 + .16 * (i == 0) + al.uniform(-.07, .07))), h * al.uniform(.20, .27), graine * 7 + i, case, 7, 4, .78, coeur, .26)
    return b.fige()


def liane(graine, h, l=1.6) -> dict:
    """Un rideau de lianes qui pend de z 0 à −h : lames croisées, deux faces, bords déchirés."""
    al, b = np.random.default_rng(graine), Bati()
    n = max(3, int(h / 3.5))
    for t in range(3):
        a, l0 = math.pi * t / 3 + al.uniform(-.2, .2), l * al.uniform(.6, 1.1)
        c, s, x = math.cos(a), math.sin(a), al.uniform(-.4, .4)
        L = [l0 * (1 - i / n) ** .7 * al.uniform(.6, 1.2) * .5 for i in range(n + 1)]
        L[-1] = .05
        for i in range(n):
            z0, z1 = -h * i / n, -h * (i + 1) / n
            p = [(x + c * -L[i + 1], s * -L[i + 1], z1), (x + c * L[i + 1], s * L[i + 1], z1), (x + c * L[i], s * L[i], z0), (x - c * L[i], -s * L[i], z0)]
            uv = [(CASE * SOLS["liane"] + 2 + k, 2 + (i * 2.5) % 8 + q) for k, q in ((0, 0), (2, 0), (2, 2.5), (0, 2.5))]
            b.quad(p, uv, "sol"), b.quad(p[::-1], uv[::-1], "sol")
    return b.fige()


def banniere(h=7.0, l=1.6, case="toile") -> dict:
    b = Bati()
    b.pave(-.09, .09, -.09, .09, 0, h + 1.5, "bois", 3, "nsew")
    c = CASE * SOLS[case] + 2
    for i in range(3):
        x0, x1 = .1 + l * i, .1 + l * (i + 1)
        y0, y1 = .25 * math.sin(i * 1.3), .25 * math.sin((i + 1) * 1.3)
        z0, z1 = h - .15 * i, h - .15 * (i + 1)
        p = [(x0, y0, z0 - 1.5 + .25 * i), (x1, y1, z1 - 1.5 + .25 * (i + 1)), (x1, y1, z1), (x0, y0, z0)]
        uv = [(c + x0, 2), (c + x1, 2), (c + x1, 4), (c + x0, 4)]
        b.quad(p, uv, "sol"), b.quad(p[::-1], uv[::-1], "sol")
    return b.fige()


# ================================================================ vers les triangles
def triangles(t: dict) -> dict:
    """Tableaux par coin : P, N (m,3,3), UV (m,3,2), A (m,2) lumière et mousse, B bande. Les triangles nuls disparaissent."""
    q = np.concatenate([np.arange(len(t["P"]))] * 2)
    k = np.repeat([[0, 1, 2], [0, 2, 3]], len(t["P"]), 0)
    P = t["P"][q[:, None], k]
    ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 1e-6
    q, k = q[ok], k[ok]
    U = t["U"][q[:, None], k]
    b = t["B"][q].astype(int)
    uv = np.stack([U[..., 0] / LONG, 1 - (16 * (b[:, None] + 1) - 1 - U[..., 1]) / LONG], -1)
    return {"P": t["P"][q[:, None], k], "N": t["N"][q[:, None], k], "UV": uv, "A": t["A"][q], "B": b}
