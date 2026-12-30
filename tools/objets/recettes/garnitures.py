"""Aliments isolés : poisson, tranche, champignon, navet, oignon, baies, bougie, sac. Les plats et les ingrédients s'en servent."""
from __future__ import annotations

import math

import numpy as np

from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import sculpte as Q
from ..atelier import vivres as C
from ..atelier.bruits import bosses, cretes, fbm, lisse
from .communs import TAU


def monte(o, nom, morceaux, place):
    """Ajoute une liste de (suffixe, maillage, matière, options) après une transformation commune."""
    for suf, m, mat, k in morceaux:
        if m is not None:
            o.ajoute(nom + suf, place(m), mat, **k)


def place(x=0, y=0, z=0, rx=0, ry=0, rz=0, k=1.0):
    def f(m):
        if k != 1.0:
            m.taille(k)
        return m.tourne("x", rx).tourne("y", ry).tourne("z", rz).bouge(x, y, z)
    return f


def sardine(long=13.0, courbe=0.0, graine=0, grille=0.0, gueule=0.0):
    """Sardine du quai. La tête est vers +X, le dos vers +Z."""
    U = np.array([0, 0.04, 0.10, 0.20, 0.33, 0.48, 0.64, 0.78, 0.88, 0.94, 1.0])
    H = np.array([0.02, 0.30, 0.52, 0.78, 0.95, 1.0, 0.86, 0.58, 0.32, 0.22, 0.20]) * long * 0.105
    L = np.array([0.02, 0.34, 0.56, 0.78, 0.90, 0.92, 0.76, 0.46, 0.22, 0.12, 0.08]) * long * 0.068
    from scipy.interpolate import PchipInterpolator as P
    fh, fl = P(U, H), P(U, L)
    axe = lambda u: np.stack([(0.5 - u) * long, courbe * long * (4 * (u - 0.5) ** 2 - 1) * 0.12, 0 * u], -1)

    def f(u, v):
        a = v * TAU
        c = axe(u)
        s, q = np.sin(a), np.cos(a)
        y = fl(u) * np.sign(s) * np.abs(s) ** 0.9
        z = fh(u) * np.sign(q) * np.abs(q) ** 0.92 * np.where(q < 0, 1.08, 0.94)
        if F.fin():
            o_ = lisse(u, 0.205, 0.215) * lisse(u, 0.245, 0.225) * lisse(np.abs(q), 0.92, 0.6)
            y = y * (1 - 0.10 * o_) + np.sign(s) * 0.02 * lisse(u, 0.21, 0.20) * lisse(np.abs(q), 0.95, 0.5)
        return c + np.stack([0 * u, y, z], -1)

    nu, nv = (220, 96) if F.fin() else (10, 8)
    m = F.nappe(f, nu, nv, ferme_v=True, uv=(long, 0.42 * long))
    if (m.normales() * (m.v - axe(m.att["u"]))).sum() < 0:
        m.retourne()
    a = m.att["v"] * TAU
    m.att["h"] = np.cos(a)
    m.att["ecailles"] = lisse(m.att["u"], 0.23, 0.27) * lisse(m.att["u"], 0.95, 0.85) * lisse(np.cos(a), -0.98, -0.7)
    r = [("", m, ("sardine" + ("_grillee" if grille else ""), C.poisson, dict(graine=graine, ecaille=0.034 * long, grille=grille)), dict(vif=70))]

    def nag(p0, p1, l0, l1, ech, ep=0.05, n=9):
        """Nageoire : un éventail entre l'arête p0-p1 et ses bouts décalés de l0 et l1."""
        p0, p1, l0, l1 = (np.asarray(x, float) * long for x in (p0, p1, l0, l1))
        def g(u, v):
            b = p0 + (p1 - p0) * v[..., None]
            d = l0 + (l1 - l0) * v[..., None]
            e = 1 - ech * np.sin(np.pi * v) + 0.05 * np.sin(v * 46)
            q = b + d * (u * e)[..., None]
            q[..., 1] += 0.012 * long * np.sin(v * 40) * u * (1 if F.fin() else 0)
            return q
        w = F.nappe(g, 24 if F.fin() else 3, 60 if F.fin() else 4)
        w.att["h"] = np.full(len(w.v), 0.35)
        return F.epaissit(w, ep)
    nm = ("nageoire", C.poisson, dict(graine=graine + 1, ecaille=9.0, dos=(0.09, 0.12, 0.13), flanc=(0.30, 0.34, 0.34), ventre=(0.4, 0.42, 0.4)))
    dy = courbe * 0.0
    r.append(("_queue", nag((-0.485, dy, 0.018), (-0.485, dy, -0.018), (-0.13, 0, 0.105), (-0.13, 0, -0.105), 0.55), nm, dict(vif=80)))
    r.append(("_dorsale", nag((0.05, -0.1 * courbe, 0.095), (-0.10, -0.1 * courbe, 0.088), (-0.05, 0, 0.055), (-0.05, 0, 0.020), 0.1), nm, dict(vif=80)))
    r.append(("_ventrale", nag((-0.18, -0.08 * courbe, -0.078), (-0.30, -0.05 * courbe, -0.055), (-0.04, 0, -0.035), (-0.04, 0, -0.018), 0.1), nm, dict(vif=80)))
    for s in (-1, 1):
        r.append((f"_pect{s}", nag((0.27, s * 0.052 - 0.07 * courbe, -0.035), (0.24, s * 0.052 - 0.07 * courbe, -0.055), (-0.10, s * 0.03, -0.02), (-0.08, s * 0.03, -0.045), 0.1), nm, dict(vif=80)))
        c = np.array([0.424 * long, s * 0.0405 * long - 0.02 * courbe * long, 0.014 * long])
        r.append((f"_oeil{s}", F.boule((0.0175 * long, 0.008 * long, 0.0175 * long), centre=tuple(c)), ("oeil_blanc" if grille else "oeil_or", M.uni, dict(couleur=(0.72, 0.68, 0.58) if grille else (0.62, 0.52, 0.22), rug=0.16)), dict(vif=80)))
        r.append((f"_pupille{s}", F.boule((0.0095 * long, 0.005 * long, 0.0095 * long), centre=tuple(c + [0.0005 * long, s * 0.0055 * long, 0])), ("pupille", M.uni, dict(couleur=(0.006, 0.006, 0.008), rug=0.08)), dict(vif=80)))
    return r


def champignon(r=2.6, h=4.6, graine=0, trous=True, penche=8, clair=(0.54, 0.205, 0.058), sombre=(0.225, 0.066, 0.018)):
    """Champignon siffleur : trois trous ronds dans le chapeau, comme une flûte."""
    g = np.random.default_rng(graine)
    pied = F.tour([(0, 0), (0.42 * r, 0.05, "v"), (0.50 * r, 0.25), (0.34 * r, 0.45 * h), (0.30 * r, 0.80 * h), (0.40 * r, h), (0, h)], section=lambda a: 1 + 0.05 * np.sin(2 * a + graine), relief=lambda t, s, q, z: 0.05 * fbm(np.stack([np.cos(t) * 2, np.sin(t) * 2, z * 0.2], -1), 0.5, 3, graine) + 0.03 * fbm(np.stack([q * np.cos(t), q * np.sin(t), z], -1), 0.4, 3, graine + 1))
    te = [(0, 0.72 * r), (0.45 * r, 0.64 * r), (0.82 * r, 0.40 * r), (1.0 * r, 0.05 * r), (0.96 * r, -0.10 * r), (0.80 * r, -0.05 * r), (0.40 * r, 0.05 * r), (0, 0.10 * r)][::-1]
    lam = lambda t, s, q, z: np.where(z < 0.06 * r, 0.035 * r * np.sign(np.sin(t * 52)) * np.abs(np.sin(t * 52)) ** 0.5 * lisse(q, 0.36 * r, 0.5 * r) * lisse(q, 0.95 * r, 0.85 * r), 0.035 * r * fbm(np.stack([q * np.cos(t), q * np.sin(t), z], -1), 0.5 * r, 4, graine + 2))
    ch = F.tour(te, section=lambda a: 1 + 0.04 * np.sin(2 * a + graine) + 0.03 * np.sin(3 * a + 1.3 * graine), relief=lam)
    tr = np.zeros(len(ch.v))
    for a, d in ((-0.5, 0.52), (0.35, 0.55), (1.15, 0.50)):
        c = np.array([d * r * math.cos(a), d * r * math.sin(a)])
        q = np.hypot(ch.v[:, 0] - c[0], ch.v[:, 1] - c[1])
        k = (ch.v[:, 2] > 0.15 * r)
        tr = np.maximum(tr, lisse(q, 0.165 * r, 0.115 * r) * k)
        ch.v[:, 2] += (0.06 * r * np.exp(-((q - 0.19 * r) / (0.05 * r)) ** 2) * k) if F.fin() else 0
    ch.v[:, 2] -= 0.30 * r * tr
    ch.att["trou"] = tr
    ch.bouge(0, 0, h - 0.04 * r)
    for m in (pied, ch):
        m.tourne("y", penche)
    return [("_pied", pied, ("pied_champignon", C.legume, dict(clair=(0.84, 0.74, 0.56), sombre=(0.52, 0.40, 0.25), graine=graine, rayures=0.7, luisant=0.1)), dict(vif=60)),
            ("_chapeau", ch, ("chapeau_champignon", chapeau, dict(clair=clair, sombre=sombre, graine=graine)), dict(vif=60))]


def chapeau(g, clair, sombre, graine=0):
    p = g.pos()
    dessous = (g.normale().z * -1.0).lisse(0.15, 0.5)
    v = g.bruit(p, 1.2, 4, 0.55, 0.5, graine)
    c = g.mel(sombre, clair, (v * 0.8 + (g.att("courb") - 0.5) * 0.6 + 0.10).borne(0.25, 0.80))
    s = g.cellules(p, 0.55).lisse(0.17, 0.10) * g.bruit(p, 0.9, 2, 0.5, 0, graine + 3).lisse(0.42, 0.58)
    c = g.mel(c, (0.88, 0.76, 0.56), s * 0.8)
    c = g.mel(c, (0.72, 0.58, 0.38), dessous)
    c = g.mel(c, (0.020, 0.010, 0.006), g.att("trou").lisse(0.35, 0.9))
    c = g.mel(c, (0.05, 0.022, 0.010), M.crasse(g, p, graine, 0.38, 0.5) * 0.7)
    return dict(couleur=c, rug=0.36, relief=s * 0.02 + (v - 0.5) * 0.02, sss=0.35, sss_rayon=0.2, sss_teinte=(1.0, 0.5, 0.25), vernis=0.5, vernis_rug=0.16)


def navet(r=2.8, graine=0, fanes=3, clair=(0.90, 0.84, 0.70), violet=(0.33, 0.070, 0.20), roti=0.0):
    """Navet de Lauze : blanc à la racine, violet au collet, une petite tête de fanes."""
    pr = [(0, -1.75 * r), (0.035 * r, -1.55 * r), (0.09 * r, -1.20 * r), (0.40 * r, -0.80 * r), (0.90 * r, -0.30 * r), (1.0 * r, 0.12 * r), (0.80 * r, 0.52 * r), (0.35 * r, 0.68 * r), (0.16 * r, 0.62 * r), (0, 0.62 * r)]
    m = F.tour(pr, section=lambda a: 1 + 0.03 * np.sin(2 * a + graine) + 0.02 * np.sin(5 * a), relief=lambda t, s, q, z: 0.03 * r * fbm(np.stack([q * np.cos(t), q * np.sin(t), z], -1), 0.6 * r, 4, graine) - 0.012 * r * np.abs(np.sin(z * 7 / r + 0.6 * np.sin(t * 2))) ** 8)
    m.deforme(lambda p: p + np.stack([0.14 * r * np.minimum(0, p[:, 2] / r + 0.8) ** 2 * np.sign(1), 0 * p[:, 0], 0 * p[:, 0]], 1))
    r_ = [("", m, ("navet_lauze" + str(roti), peau_navet, dict(clair=clair, violet=violet, graine=graine, haut=0.62 * r, bas=-0.35 * r, roti=roti)), dict(vif=70))]
    g = np.random.default_rng(graine)
    for k in range(fanes):
        a = TAU * k / max(1, fanes) + g.uniform(-0.3, 0.3)
        l = r * g.uniform(1.4, 2.1)
        d = np.array([math.cos(a), math.sin(a), 0])
        tige = F.courbe([d * 0.10 * r + [0, 0, 0.60 * r], d * 0.28 * r + [0, 0, 0.60 * r + 0.45 * l], d * 0.62 * r + [0, 0, 0.60 * r + 0.85 * l]], 40)
        r_.append((f"_tige{k}", F.tube(tige, lambda t: 0.075 * r * (1 - 0.45 * t), n=None if F.fin() else 4), ("tige_navet", C.legume, dict(clair=(0.52, 0.50, 0.24), sombre=(0.34, 0.11, 0.17), graine=2)), dict(vif=70)))
        e = tige[-1]
        t = tige[-1] - tige[-4]
        t = t / np.linalg.norm(t)
        def f(u, v, k=k):
            s = 2 * v - 1
            w = 0.42 * r * np.sin(np.pi * np.clip(u, 0.01, 0.99) ** 0.8) ** 0.7 * (1 + 0.20 * np.sin(u * 22 + k) * np.abs(s))
            return np.stack([s * w, u * 1.25 * r, 0.30 * r * np.abs(s) ** 1.5 * w / r * 1.5 - 0.42 * r * u ** 2 + 0.05 * r * np.sin(u * 16) * np.abs(s)], -1)
        fe = F.epaissit(F.nappe(f, 60 if F.fin() else 5, 30 if F.fin() else 4), 0.035 * r)
        R = np.stack([np.cross(t, d) / max(1e-6, np.linalg.norm(np.cross(t, d))), t, np.cross(np.cross(t, d) / max(1e-6, np.linalg.norm(np.cross(t, d))), t)], 1)
        fe.matrice(R, tige[-7])
        r_.append((f"_fane{k}", fe, ("fane", M.feuille, dict(clair=(0.24, 0.36, 0.055), sombre=(0.055, 0.125, 0.018))), dict(vif=80)))
    return r_


def peau_navet(g, clair, violet, graine=0, haut=1.0, bas=-1.0, roti=0.0):
    p = g.pos()
    if roti:  # au four, le blanc devient doré et le violet tourne au brun
        m_ = lambda a, b: tuple(x + (y - x) * roti for x, y in zip(a, b))
        clair, violet = m_(clair, (0.60, 0.255, 0.060)), m_(violet, (0.190, 0.034, 0.030))
    s = C.legume(g, clair=clair, sombre=tuple(x * 0.62 for x in clair), graine=graine, rayures=0.25, luisant=0.7 + 0.3 * roti, roti=roti)
    n = g.att("s") + (g.bruit(p, 0.8, 4, 0.6, 0.5, graine + 9) - 0.5) * 0.22
    v = n.lisse(0.52, 0.72)
    s["couleur"] = g.mel(s["couleur"], g.mel(violet, tuple(min(1, x * 1.8) for x in violet), g.bruit(p, 0.5, 4, 0.6, 0, graine + 10)), v * (0.92 - 0.35 * roti))
    return s


def oignon(r=2.3, graine=0, clair=(0.70, 0.265, 0.050), sombre=(0.33, 0.082, 0.014)):
    pr = [(0, -0.82 * r), (0.25 * r, -0.80 * r), (0.72 * r, -0.55 * r), (1.0 * r, 0.0), (0.82 * r, 0.52 * r), (0.38 * r, 0.92 * r), (0.17 * r, 1.30 * r), (0.13 * r, 1.75 * r), (0, 1.78 * r)]
    m = F.tour(pr, section=lambda a: 1 + 0.03 * np.sin(2 * a + graine), relief=lambda t, s, q, z: 0.016 * r * np.sin(t * 17 + 0.7 * np.sin(z)) * lisse(q, 0.1 * r, 0.7 * r) + 0.02 * r * fbm(np.stack([q * np.cos(t), q * np.sin(t), z], -1), 0.6 * r, 3, graine))
    r_ = [("", m, ("pelure", pelure, dict(clair=clair, sombre=sombre, graine=graine)), dict(vif=70))]
    if F.fin():
        g = np.random.default_rng(graine)
        ra = [F.tube(F.courbe([(0.10 * r * math.cos(a), 0.10 * r * math.sin(a), -0.80 * r), (0.22 * r * math.cos(a), 0.22 * r * math.sin(a), -0.95 * r), (g.uniform(0.15, 0.42) * r * math.cos(a + 0.4), g.uniform(0.15, 0.42) * r * math.sin(a + 0.4), -g.uniform(1.0, 1.25) * r)], 14), lambda t: 0.022 * r * (1 - 0.7 * t), n=5) for a in g.uniform(0, TAU, 26)]
        r_.append(("_racines", F.reunit(ra), ("racines_seches", M.corde, dict(clair=(0.46, 0.33, 0.18), sombre=(0.19, 0.12, 0.055))), dict(vif=80)))
    return r_


def pelure(g, clair, sombre, graine=0):
    """Pelure d'oignon : veines dans le sens de la pousse, papier qui s'écaille par endroits."""
    p = g.pos()
    a, s = g.att("angle"), g.att("s")
    v = (a * 17.0 + g.bruit(p, 0.9, 3, 0.5, 0, graine) * 3.0).sin() * 0.5 + 0.5
    n = g.bruit(p, 0.9, 4, 0.6, 0.6, graine + 1)
    c = g.mel(sombre, clair, (n * 0.6 + v * 0.35 + 0.05).borne(0.22, 0.80))
    c = g.mel(c, tuple(x * 0.45 for x in sombre), v.lisse(0.90, 1.0) * 0.55)
    e = (g.bruit(p * (1, 1, 0.5), 1.1, 5, 0.62, 0.8, graine + 4) + (g.att("courb") - 0.5) * 0.4).lisse(0.585, 0.60)
    c = g.mel(c, (0.92, 0.66, 0.36), e * 0.85)
    c = g.mel(c, (0.48, 0.33, 0.17), s.lisse(0.80, 0.95) * 0.8)
    c = g.mel(c, (0.07, 0.030, 0.012), M.crasse(g, p, graine, 0.38, 0.5) * 0.65)
    return dict(couleur=c, rug=0.30, relief=v * 0.010 + e * -0.02, sss=0.25, sss_rayon=0.15, sss_teinte=(1.0, 0.5, 0.2), vernis=0.7, vernis_rug=0.14)


def tranche(larg=9.0, haut_=7.4, ep=1.7, graine=0):
    """Tranche de pain couchée dans le plan XY : croûte autour, mie au milieu."""
    a, b = larg / 2, haut_ / 2

    def bord(p):
        x, y = p[..., 0], p[..., 1]
        haut2 = Q.longueur(np.stack([x / (a * 1.02), (y - 0.12 * b) / (b * 0.92)], -1))
        dome = (haut2 - 1) * min(a, b) * 0.95
        bas = Q.pave(np.stack([x, y, 0 * x], -1), (0, -0.42 * b, 0), (2 * a * 0.90, b * 1.05, 5), 0.8)
        return Q.union(dome, bas, 0.6) + 0.10 * fbm(np.stack([x, y, x * 0 + graine], -1), 2.0, 3, graine)

    d = lambda p: Q.inter(bord(p), np.abs(p[..., 2]) - ep / 2, 0.16)
    b0, b1 = (-a - 0.6, -b - 0.8, -ep / 2 - 0.3), (a + 0.6, b + 0.8, ep / 2 + 0.3)
    mie = Q.volume(lambda p: Q.inter(bord(p) + 0.26, np.abs(p[..., 2]) - ep / 2, 0.10), b0, b1, pas=0.075)
    if F.fin():
        from ..atelier.bruits import cellules
        c1, _, _ = cellules(mie.v + 0.35 * np.stack([fbm(mie.v, 0.9, 2, 3), fbm(mie.v, 0.9, 2, 4), 0 * mie.v[:, 0]], 1), 0.72, graine)
        m_ = lisse(fbm(mie.v, 2.0, 2, graine + 5), -0.15, 0.35)
        mie.gonfle(-0.22 * lisse(c1, 0.34, 0.10) * m_ - 0.03 * fbm(mie.v, 0.3, 3, 2))
    cr = Q.volume(lambda p: np.maximum(d(p), -(bord(p) + 0.30)), b0, b1, pas=0.075, relief=lambda p: 0.04 * fbm(p, 0.8, 4, graine))
    return [("_mie", mie, ("mie", C.mie, dict(graine=graine, trous=0.42)), dict(vif=60)),
            ("_croute", cr, ("croute_tranche", C.croute, dict(graine=graine, z=(-9, 9), cuit=0.46, farine=0.12)), dict(vif=60))]


def bougie(r=0.9, h=3.6, graine=0, clair=(0.86, 0.72, 0.48), sombre=(0.60, 0.42, 0.22), force=5.0):
    ci = F.tour([(0, 0), (r, 0, "v"), (r, 0.80 * h), (0.92 * r, h), (0.72 * r, 0.99 * h), (0.42 * r, 0.92 * h), (0, 0.90 * h)], relief=lambda t, s, q, z: 0.16 * r * np.maximum(0, np.sin(t * 3 + 1 + graine) * np.sin(t * 5)) ** 0.8 * lisse(z, h * (0.2 + 0.25 * (np.sin(t * 2 + graine) + 1)), 0.98 * h) * (q > 0.75 * r) + 0.02 * r * fbm(np.stack([q * np.cos(t), q * np.sin(t), z], -1), 0.6 * r, 3, graine))
    me = F.tube(F.courbe([(0, 0, 0.90 * h), (0.03, 0, h + 0.18 * r), (0.12 * r, 0.03, h + 0.48 * r)], 30), 0.065 * r)
    fl = F.tour([(0, 0), (0.24 * r, 0.20 * r), (0.32 * r, 0.58 * r), (0.21 * r, 1.08 * r), (0.07 * r, 1.62 * r), (0, 1.8 * r)])
    fl.v[:, 0] += 0.07 * r * np.sin(fl.v[:, 2] / r * 2.0)
    return [("", ci, ("cire_bougie", M.cire, dict(clair=clair, sombre=sombre, graine=3)), dict(vif=70)),
            ("_meche", me, ("meche", M.uni, dict(couleur=(0.012, 0.010, 0.009), rug=0.9)), {}),
            ("_flamme", fl.bouge(0.10 * r, 0.02, h + 0.22 * r), ("flamme", M.lumiere, dict(couleur=(1.0, 0.36, 0.03), coeur=(1.0, 0.74, 0.30), force=force)), dict(vif=80, flotte=True))]


def sac(r=4.2, h=8.6, graine=0, matiere=None, col=1.5, ouvert=False, larg=1.0, plis=9):
    """Sac de toile rebondi, froncé au col. Renvoie le maillage et la paroi qui sert à poser une corde."""
    pr = [(0, 0.10), (0.62 * r, 0.02), (0.93 * r, 0.10 * h), (1.0 * r, 0.30 * h), (0.93 * r, 0.52 * h), (0.70 * r, 0.70 * h), (col, 0.80 * h), (col * 0.98, 0.83 * h), (col * 1.75, 0.92 * h), (col * 1.95, 0.99 * h)]
    if not ouvert:
        pr += [(col * 1.80, 1.0 * h), (col * 1.35, 0.93 * h), (0, 0.88 * h)]

    def rel(t, s, q, z):
        x = np.stack([q * np.cos(t), q * np.sin(t), z], -1)
        fr = np.abs(np.sin(t * plis + 0.8 * np.sin(t * 2 + graine) + 0.25 * z)) ** 0.7 - 0.5
        k = np.exp(-((z - 0.82 * h) / (0.20 * h)) ** 2)
        vagues = 0.10 * r * cretes(x * (1, 1, 0.6), 0.75 * r, 3, graine) * lisse(z, 0, 0.2 * h)
        return 0.17 * r * fr * k + 0.45 * vagues + 0.025 * r * fbm(x, 0.35 * r, 4, graine + 2)
    m = F.tour(pr, section=lambda a: larg * 0 + 1 + 0.035 * np.sin(2 * a + graine) + 0.025 * np.sin(3 * a + 2 * graine) + 0.02 * np.sin(4 * a), relief=rel)
    from .communs import Paroi
    return m, Paroi([(x[0], x[1]) for x in pr[:8]])
