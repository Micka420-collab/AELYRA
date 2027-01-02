"""Pièces partagées par plusieurs objets : bouchons, cordelettes, étiquettes, pastilles, cires, cerclages."""
from __future__ import annotations

import math

import numpy as np

from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier.bruits import bosses, cretes, fbm, lisse
from ..atelier.motifs import lit

TAU = 2 * math.pi


class Paroi:
    """Paroi extérieure d'un récipient tourné : donne un point, une normale et un rayon à la hauteur voulue."""

    def __init__(s, points, section=None):
        with F.niveau("sculpture", F._etat["taille"]):
            p, _ = F.profil(points)
        s.p, s.l, s.section = p, F.longueur(p), section

    def a_hauteur(s, z, haut=True):
        """Abscisse le long du profil où la paroi passe à la hauteur z (la plus haute par défaut)."""
        d = s.p[:, 1] - z
        i = np.flatnonzero((d[:-1] <= 0) & (d[1:] > 0) | (d[:-1] > 0) & (d[1:] <= 0))
        if not len(i):
            return float(s.l[int(np.argmin(np.abs(d)))])
        i = i[-1] if haut else i[0]
        t = d[i] / (d[i] - d[i + 1])
        return float(s.l[i] + t * (s.l[i + 1] - s.l[i]))

    def rayon(s, z):
        return float(np.interp(s.a_hauteur(z), s.l, s.p[:, 0]))

    def point(s, angle, l, dehors=0.0):
        """Point de la paroi, décalé vers l'extérieur. Au-delà des bouts, la paroi continue tout droit."""
        angle, l = np.broadcast_arrays(np.asarray(angle, float), np.asarray(l, float))
        e = 1e-3 * s.l[-1]
        c = np.clip(l, e, s.l[-1] - e)
        r, z = np.interp(c, s.l, s.p[:, 0]), np.interp(c, s.l, s.p[:, 1])
        dr = np.interp(c + e, s.l, s.p[:, 0]) - np.interp(c - e, s.l, s.p[:, 0])
        dz = np.interp(c + e, s.l, s.p[:, 1]) - np.interp(c - e, s.l, s.p[:, 1])
        n = np.hypot(dr, dz) + 1e-12
        r, z = r + (l - c) * dr / n, z + (l - c) * dz / n
        nr, nz = dz / n, -dr / n
        k = s.section(angle) if s.section else 1.0
        rr = r * k + nr * dehors
        return np.stack([rr * np.cos(angle), rr * np.sin(angle), z + nz * dehors], -1)

    def normale(s, angle, l):
        n = s.point(angle, l, 1.0) - s.point(angle, l, 0.0)
        return n / np.linalg.norm(n, axis=-1, keepdims=True)


def pastille(o, paroi, z, angle, rayon, motif, matiere, nom="pastille", epais=None, coule=True):
    """Pastille de verre ou de cire pressée sur la paroi, avec la marque de l'usage en relief."""
    e = epais or rayon * 0.22
    l = paroi.a_hauteur(z)
    n = paroi.normale(angle, l)
    up = paroi.point(angle, l + 0.05) - paroi.point(angle, l - 0.05)
    up = up if up[2] > 0 else -up
    up /= np.linalg.norm(up)
    d = np.cross(up, n)
    bord = [(0, e), (rayon * 0.66, e), (rayon * 0.74, e * 1.05), (rayon * 0.86, e * 1.50), (rayon * 0.99, e * 1.05), (rayon * 1.02, e * 0.2), (rayon * 0.9, -e * 0.9, "v"), (0, -e * 0.9)][::-1]

    def f(ang, s, r, h):
        x, y = r * np.cos(ang), r * np.sin(ang)
        k = lit(motif, y / (rayon * 0.80), x / (rayon * 0.80)) * e * 0.62 * (r < rayon * 0.74)
        return np.where(h > e * 0.5, k + 0.05 * e * fbm(np.stack([x, y, h], -1), rayon * 0.4, 3, 5), 0)

    irr = (lambda a: 1 + 0.045 * np.sin(a * 2 + 0.6) + 0.035 * np.sin(a * 3 + 2.1)) if coule else None
    m = F.tour(bord, section=irr, relief=f, n=None if F.fin() else max(8, F.cotes(rayon)))
    # la pastille épouse la paroi : on plie le disque sur la surface
    x, y, h = m.v[:, 0].copy(), m.v[:, 1].copy(), m.v[:, 2].copy()
    ray = max(1e-3, float(np.interp(l, paroi.l, paroi.p[:, 0])))
    # x du disque = haut de la pastille, y = côté
    q = paroi.point(angle + y / ray, l + x, 0.0)
    nn = paroi.normale(angle + y / ray, l + x)
    m.v = q + nn * h[:, None]
    if np.dot(np.cross(up, d), n) < 0:
        pass
    a = m.normales()
    if ((a * nn).sum(1) * (h > 0)).sum() < 0:
        m.retourne()
    return o.ajoute(nom, m, matiere, vif=60)


def cordelette(o, paroi, z, rayon, tours=3, graine=0, nom="cordelette", matiere=None, noeud=0.0, bouts=(2.2, 2.8), pas=1.9, poils=0.10, serre=0.86):
    """Ficelle enroulée autour d'un col, nœud plat et deux brins qui pendent."""
    g = np.random.default_rng(graine)
    mat = matiere or ("ficelle", M.corde, {})
    r0 = paroi.rayon(z) + rayon * serre
    n = 60 * tours
    a = noeud + np.linspace(0, TAU * tours, n)
    t = np.linspace(-0.5, 0.5, n)
    zz = z + t * rayon * pas * tours + 0.18 * rayon * np.sin(a * 3 + graine) + 0.12 * rayon * np.sin(a * 5.3)
    rr = np.array([paroi.rayon(h) for h in zz]) + rayon * serre + 0.05 * rayon * np.sin(a * 4.1)
    c = np.stack([rr * np.cos(a), rr * np.sin(a), zz], 1)
    o.ajoute(nom, F.corde(F.reechantillonne(c, 500), rayon, poils=poils, graine=graine), mat)
    # nœud : une boucle courte devant, puis deux bouts qui tombent
    u = np.array([math.cos(noeud), math.sin(noeud), 0])
    w = np.array([-u[1], u[0], 0])
    k = np.array([0, 0, 1.0])
    p = u * (r0 + rayon * 0.9) + k * z
    b = rayon
    boucle = [p - w * 2.6 * b - k * 1.0 * b, p - w * 1.0 * b + k * 0.7 * b + u * 0.7 * b, p + w * 1.0 * b + k * 1.1 * b + u * 1.3 * b, p + w * 1.5 * b - k * 0.4 * b + u * 1.2 * b,
              p + w * 0.2 * b - k * 1.2 * b + u * 1.0 * b, p - w * 1.2 * b - k * 0.5 * b + u * 1.7 * b, p - w * 0.5 * b + k * 1.0 * b + u * 1.6 * b, p + w * 2.4 * b + k * 0.2 * b + u * 0.4 * b]
    o.ajoute(nom + "_noeud", F.corde(F.courbe(boucle, 160), rayon * 0.98, poils=poils, graine=graine + 1), mat)
    for i, (s, l) in enumerate(((-1, bouts[0]), (1, bouts[1]))):
        if l <= 0:
            continue
        pts = [p + w * s * 0.6 * b + u * 1.0 * b]
        d = w * s * 0.75 + u * 0.55 - k * 0.2
        q = pts[0].copy()
        for j in range(5):
            q = q + d * l / 5
            h = max(paroi.p[:, 1].min(), q[2])
            rq, rp = np.hypot(q[0], q[1]), paroi.rayon(h) + rayon * 1.05
            if rq < rp:
                q[:2] *= rp / rq
            pts.append(q.copy())
            d = d * 0.62 + np.array([0, 0, -0.62]) + w * g.uniform(-0.12, 0.12)
        c = F.courbe(pts, 120)
        o.ajoute(f"{nom}_bout{i}", F.corde(c, rayon * 0.92, poils=poils, graine=graine + 2 + i), mat)
        if F.fin():  # bout effiloché
            t_ = (c[-1] - c[-6]) / np.linalg.norm(c[-1] - c[-6])
            r = []
            for _ in range(16):
                v = t_ + g.normal(0, 0.45, 3)
                l_ = rayon * g.uniform(1.2, 3.0)
                s_ = np.linspace(0, 1, 6)[:, None]
                r.append(F.tube(c[-1] + g.normal(0, rayon * 0.35, 3) + s_ * l_ * v + s_ ** 2 * np.array([0, 0, -0.5 * l_]), lambda y: rayon * 0.075 * (1 - 0.6 * y), n=5))
            o.ajoute(f"{nom}_frange{i}", F.reunit(r), mat)


def bouchon(o, z0, r_bas, r_haut, haut, graine=0, nom="bouchon", matiere=None, penche=2.0):
    """Bouchon de liège taillé au couteau, un peu de travers."""
    def f(a, s, r, z):
        p = np.stack([r * np.cos(a), r * np.sin(a), z], -1)
        k = fbm(p, 0.45 * r_haut, 4, graine) * 0.035 * r_haut
        ec = lisse(cretes(p, 0.38 * r_haut, 4, graine + 3), 0.52, 0.80) * 0.10 * r_haut
        return k - ec
    c = 0.13 * r_haut
    pan = lambda a: 1 + 0.018 * np.sin(a * 3 + graine) + 0.012 * np.sin(a * 7 + 1.3 * graine)
    m = F.tour([(0, 0), (r_bas - c, 0, "v"), (r_bas, c, "v"), (r_haut, haut - c, "v"), (r_haut - c * 1.1, haut, "v"), (0, haut * 1.012)], section=pan, relief=f)
    m.tourne("y", penche).bouge(0, 0, z0)
    return o.ajoute(nom, m, matiere or ("liege", M.liege, dict(graine=graine)), vif=50)


def cachet_cire(o, paroi, z_haut, r_bouchon, z_bouchon, couleur, graine=0, nom="cire", coulures=7, longueur=1.6, epais=0.13):
    """Bouchon trempé dans la cire : une coiffe et des coulures inégales sur le col."""
    g = np.random.default_rng(graine)
    k = np.arange(coulures)
    ang = (k + g.uniform(-0.28, 0.28, coulures)) * TAU / coulures
    lon = longueur * g.uniform(0.25, 1.0, coulures)
    larg = g.uniform(0.30, 0.52, coulures) * TAU / coulures
    # chemin : centre du dessus, bord du bouchon, puis paroi du col vers le bas
    zt = z_bouchon
    haut = [(0, zt + epais * 0.8), (r_bouchon * 0.7, zt + epais * 0.85), (r_bouchon * 1.0, zt + epais * 0.3), (r_bouchon + epais * 0.75, zt - epais * 1.2)]
    zs = np.linspace(z_haut, z_haut - longueur * 1.15, 24)
    bas = [(paroi.rayon(h), h) for h in zs]
    p = F.courbe(np.array(haut + bas), 260)
    L = F.longueur(p)
    base = L[int(np.argmin(np.abs(p[:, 1] - (z_haut - 0.12 * longueur))))]

    def bout(a):
        d = np.abs((a[..., None] - ang + math.pi) % TAU - math.pi) / larg
        return base + (lon * np.exp(-d ** 2.4)).max(-1) + 0.10 * longueur * np.sin(a * 3 + graine)

    def f(u, v):
        a = v * TAU
        l = u * np.minimum(bout(a), L[-1])
        r, z = np.interp(l, L, p[:, 0]), np.interp(l, L, p[:, 1])
        i = np.clip(np.searchsorted(L, l), 1, len(L) - 1)
        dr, dz = p[i, 0] - p[i - 1, 0], p[i, 1] - p[i - 1, 1]
        n = np.hypot(dr, dz) + 1e-9
        nr, nz = -dz / n, dr / n
        rest = (np.minimum(bout(a), L[-1]) - l)
        d = np.abs((a[..., None] - ang + math.pi) % TAU - math.pi) / larg
        goutte = 1 + 0.75 * np.exp(-((rest - 0.16) / 0.16) ** 2) * np.exp(-d.min(-1) ** 2 * 1.3)
        t = epais * goutte * np.sqrt(np.clip(1 - (1 - np.clip(rest / (epais * 1.3), 0, 1)) ** 2, 0, 1))
        x = np.stack([r * np.cos(a), r * np.sin(a), z], -1)
        if F.fin():
            t = t * (1 + 0.16 * bosses(x, 0.45, 2, graine))
        rr = r + nr * t
        return np.stack([rr * np.cos(a), rr * np.sin(a), z + nz * t], -1)

    nv = 260 if F.fin() else max(8, 2 * F.cotes(r_bouchon))
    nu = 150 if F.fin() else (9 if nv >= 14 else 6)
    m = F.nappe(f, nu, nv, ferme_v=True).retourne()
    if (m.normales()[:, 2] * (m.v[:, 2] > zt)).sum() < 0:
        m.retourne()
    cl, so = couleur
    return o.ajoute(nom, m, ("cire", M.cire, dict(clair=cl, sombre=so, graine=graine)), vif=80)


def cerclage(o, paroi, z, larg, epais, graine=0, nom="cerclage", ouvert=16.0, angle=2.2, matiere=None, bord=0.3):
    """Cercle de cuivre jamais fermé tout à fait : les deux bouts se recouvrent sans se toucher."""
    l0 = paroi.a_hauteur(z)
    op = math.radians(ouvert)

    def f(u, v):
        a = angle + op / 2 + v * (TAU - op)
        x = u * 2 - 1
        prof = np.sqrt(np.clip(1 - np.abs(x) ** 3.5, 0, 1))
        k = (0.35 + 0.65 * prof) * epais
        return paroi.point(a, l0 + x * larg / 2, k)

    nu = 26 if F.fin() else 3
    nv = 420 if F.fin() else max(7, F.cotes(paroi.rayon(z)))
    m = F.nappe(f, nu, nv)
    if ((m.normales()[:, :2] * m.v[:, :2]).sum(1)).mean() < 0:
        m.retourne()
    if F.fin():
        p = m.v
        m.gonfle(min(0.024, 0.18 * epais) * fbm(p, larg * 0.8, 3, graine) - min(0.018, 0.14 * epais) * lisse(cretes(p, larg * 0.5, 3, graine + 1), 0.62, 0.9))
    return o.ajoute(nom, m, matiere or ("cuivre", M.cuivre, dict(graine=graine)), vif=50)


def etiquette(o, paroi, z, angle, larg, haut, dessin, graine=0, nom="etiquette", decolle=0.35, matiere=None):
    """Papier collé sur la paroi, un coin qui se décolle, bords mangés."""
    l0 = paroi.a_hauteur(z)
    ray = paroi.rayon(z)

    def f(u, v):
        x, y = (u - 0.5) * larg, (v - 0.5) * haut
        if F.fin():
            b = 0.045 * larg
            x = x + b * fbm(np.stack([y, x * 0 + graine, np.sign(u - 0.5)], -1), 0.5, 4, graine) * lisse(np.abs(u - 0.5), 0.40, 0.5)
            y = y + b * fbm(np.stack([x, y * 0 + graine, np.sign(v - 0.5) * 3], -1), 0.5, 4, graine + 1) * lisse(np.abs(v - 0.5), 0.40, 0.5)
        c = lisse(u + v, 1.62, 2.0) * decolle + lisse((1 - u) + (1 - v), 1.74, 2.0) * decolle * 0.45
        h = 0.018 + c
        if F.fin():
            h = h + 0.012 * (1 + fbm(np.stack([x, y, x * 0], -1), 0.8, 3, graine + 2))
        return paroi.point(angle + x / ray, l0 + y, h)

    m = F.nappe(f, 90 if F.fin() else 5, 90 if F.fin() else 4)
    nn = m.normales()
    if ((nn[:, :2] * m.v[:, :2]).sum(1)).mean() < 0:
        m.retourne()
    d = np.stack([m.att["u"], m.att["v"]], 1)
    return o.ajoute(nom, m, matiere or ("papier", M.papier, dict(image=dessin, graine=graine)), dessin=d, vif=80)


def verre_et_liquide(points, epais, niveau_liquide, fond=1.6, col=0.7):
    """Profil fermé d'un récipient en verre épais, et profil du liquide qui le remplit jusqu'à `niveau_liquide`."""
    with F.niveau("sculpture", F._etat["taille"]):
        p, coin = F.profil(points)
    dr, dz = np.gradient(p[:, 0]), np.gradient(p[:, 1])
    n = np.hypot(dr, dz) + 1e-12
    nr, nz = dz / n, -dr / n
    h = (p[:, 1] - p[:, 1].min()) / np.ptp(p[:, 1])
    e = epais * (1 + (fond - 1) * np.exp(-h * 9) + (col - 1) * lisse(h, 0.55, 0.9))
    q = np.stack([np.maximum(p[:, 0] - nr * e, 0), p[:, 1] - nz * e], 1)
    k = (q[:, 0] > 1e-4) | (np.arange(len(q)) == 0)
    # garde un profil intérieur qui monte sans revenir en arrière
    q = q[k]
    i0 = int(np.argmin(q[:, 1] + 1e3 * (q[:, 0] > 0.35 * p[:, 0].max())))
    q = q[i0:]
    q[0, 0] = 0.0
    dedans = q[::-1]
    verre = np.concatenate([p, dedans])
    vifs = np.concatenate([coin, np.zeros(len(dedans), bool)])
    vifs[len(p) - 1] = vifs[-1] = True
    j = q[:, 1] < niveau_liquide
    li = q[: int(np.argmax(~j)) if (~j).any() else len(q)]
    li = np.stack([np.maximum(li[:, 0] + 0.012 * epais * 10 * 0.12, 0), li[:, 1]], 1)
    li[0, 0] = 0.0
    r = li[-1, 0]
    men = np.stack([r - np.linspace(0, 0.10 * r, 6)[1:], niveau_liquide - 0.0 * r - 0.045 * r * (1 - np.exp(-np.linspace(0, 3, 6)[1:]))], 1)
    li = np.concatenate([li, men, [[0.0, men[-1, 1]]]])
    vl = np.zeros(len(li), bool)
    vl[[0, -1]] = True
    vl[len(li) - len(men) - 2] = True
    return (verre, vifs), (li, vl), q


# ---- flacons ------------------------------------------------------------------------------------------------
VERRE_CLAIR = (0.955, 0.985, 0.965)


def main_levee(graine=0, k=1.0):
    """Section d'un verre soufflé à la main."""
    return lambda a: 1 + k * (0.012 * np.sin(a * 2 + 0.7 + graine) + 0.008 * np.sin(a * 3 + 2.0 + 1.7 * graine))


def verre_tourne(v, creux, **forme):
    """Le verre tourné. Sur la sculpture, `interieur` marque la paroi du dedans, que le modèle de jeu ne garde pas."""
    m = F.tour(v, **forme)
    if F.fin():
        u = F.longueur(v[0])
        m.att["interieur"] = (m.att["s"] > u[len(u) - len(creux) - 1] / u[-1] + 1e-6) * 1.0
    return m


def fiole(o, ext, epais, plein, liquide, verre=None, graine=0, section=None, melange=None, nom="", fond=1.6, bulle=True):
    """Flacon tourné et son liquide. `liquide` et `verre` complètent les réglages des matières. Renvoie la paroi."""
    sec = section or main_levee(graine)
    v, l, creux = verre_et_liquide(ext, epais, plein, fond)
    if not F.fin():
        with F.niveau("sculpture", F._etat["taille"]):
            p, c = F.profil(ext)
        c = c.copy()
        c[-1] = True
        v = (np.concatenate([p, [[max(0.0, p[-1, 0] - epais), p[-1, 1] - 0.02]]]), np.concatenate([c, [True]]))
    mv = dict(teinte=VERRE_CLAIR, graine=graine + 1, onde=1.4, sale=0.7)
    mv.update(verre or {})
    o.ajoute("verre" + nom, verre_tourne(v, creux, section=sec, melange=melange), ("verre" + nom + str(graine), M.verre, mv), clair=True, vif=60)
    z0 = min(p[1] for p in ext)
    ml = dict(absorbe=0.30, diffuse=0.05, trouble=0.7, graine=graine + 3, zmin=z0 + epais, zmax=plein, fond=0.4)
    ml.update(liquide)
    o.ajoute("liquide" + nom, F.tour(l, section=sec, melange=melange), ("liquide" + nom + str(graine), M.liquide, ml), clair=True, flotte=True, vif=60)
    if bulle and F.fin():
        g = np.random.default_rng(graine + 9)
        q = Paroi(ext, sec)
        r = q.rayon(plein) - epais - 0.12
        b = []
        for _ in range(24):
            a, k = g.uniform(0, TAU), g.uniform(0.25, 1.0) ** 0.5 * r
            b.append(F.boule(float(g.uniform(0.04, 0.13)), centre=(k * math.cos(a), k * math.sin(a), plein + g.uniform(-0.10, 0.06)), densite=0.4))
        o.ajoute("bulles" + nom, F.reunit(b), ("bulle", M.verre, dict(teinte=tuple(0.55 + 0.45 * x for x in ml["teinte"]), onde=0, sale=0)), clair=True)
    return Paroi(ext, sec)


def fiole_libre(o, dist, epais, plein, bas, haut, liquide, verre=None, graine=0, nom="", ouvertures=(), pas=None, incline=None):
    """Flacon de forme libre donné par une distance : plusieurs cols, une corne, un nœud.

    `ouvertures` : liste de (centre, direction, rayon) où le col est ouvert. `incline(p)` remplace la hauteur du liquide.
    """
    from ..atelier import sculpte as Q
    pas = pas or 0.075
    perce = [(np.asarray(c, float), np.asarray(d, float) / np.linalg.norm(d), r) for c, d, r in ouvertures]

    def dehors(p):
        d = dist(p)
        for c, n, r in perce:
            loin = np.linalg.norm(p - c, axis=-1) < r * 2.2
            d = np.where(loin, np.maximum(d, (p - c) @ n), d)
        return d

    def dedans(p):
        return dist(p) + epais * (1 + 0.5 * np.exp(-(p[..., 2] - bas[2]) * 0.9))

    ferme = lambda p: np.maximum(dehors(p), -dedans(p))
    if F.fin():
        m = Q.volume(ferme, bas, haut, pas=pas, lissage=2)
        m.att["interieur"] = (dist(m.v) < -0.5 * epais) * 1.0
    else:
        m = Q.volume(dehors, bas, haut, pas=0.22)
    mv = dict(teinte=VERRE_CLAIR, graine=graine + 1, onde=1.0, sale=0.7)
    mv.update(verre or {})
    o.ajoute("verre" + nom, m, ("verre" + nom + str(graine), M.verre, mv), clair=True, vif=60)
    niveau_ = incline or (lambda p: p[..., 2] - plein)
    liq = lambda p: Q.inter(dedans(p) - 0.018, niveau_(p), 0.02)
    ml = dict(absorbe=0.30, diffuse=0.05, trouble=0.7, graine=graine + 3, zmin=bas[2] + epais, zmax=plein, fond=0.4)
    ml.update(liquide)
    o.ajoute("liquide" + nom, Q.volume(liq, bas, haut, pas=pas if F.fin() else 0.22, lissage=2), ("liquide" + nom + str(graine), M.liquide, ml), clair=True, flotte=True, vif=60)


def anneau(o, chemin, larg, epais, matiere, nom, graine=0, haut=(0, 0, 1), ferme=True):
    """Jonc plat posé le long d'une courbe fermée ou non."""
    m = F.tube(chemin, larg / 2, ferme=ferme, section=F.carre(4), aplati=epais / larg, haut=haut)
    if F.fin():
        m.gonfle(0.10 * epais * fbm(m.v, larg * 0.9, 3, graine))
    return o.ajoute(nom, m, matiere, vif=50)


def coiffe_toile(o, cle, paroi, z_col, r_col, z_haut, dim, matiere, graine=0, nom="coiffe", serre=0.12, maille=0.24, epais=0.06, pas=360):
    """Carré de toile posé sur un col et serré par une ficelle : il fronce tout seul."""
    from ..atelier import tissu as T
    prof = paroi.p

    def corps(p):
        r = np.hypot(p[..., 0], p[..., 1])
        return np.maximum(r - np.interp(p[..., 2], *_monotone(prof)), p[..., 2] - z_haut) * 0.8

    def guide(p, t):
        k = min(1.0, max(0.0, (t - 0.25) / 0.35))
        if k > 0:
            r = np.hypot(p[..., 0], p[..., 1])
            w = np.exp(-((p[..., 2] - z_col) / 0.42) ** 2) * k
            cible = np.minimum(r, r_col + serre)
            f = 1 + w * (cible / np.maximum(r, 1e-6) - 1)
            p[..., 0] *= f
            p[..., 1] *= f
        return p

    gr = T.tombe(cle, lambda u, v: np.stack([(u - 0.5) * dim[0], (v - 0.5) * dim[1], np.full_like(u, z_haut + 0.25)], -1), dim, corps, maille=maille, pas=pas, plis=0.05, guide=guide, ecart=epais * 0.8, froisse=0.10, graine=graine, sol=0.0)
    return o.ajoute(nom, T.etoffe(gr, dim, epais, ourlet=0.07), matiere, vif=80)


def _monotone(prof):
    """Rayon en fonction de la hauteur, enveloppe extérieure du profil."""
    z = np.linspace(prof[:, 1].min(), prof[:, 1].max(), 240)
    r = np.array([prof[np.abs(prof[:, 1] - h) < 0.12, 0].max(initial=0.0) for h in z])
    return z, r


def montant(points, larg, epais, n=60):
    """Montant de la famille « Nervure » : effilé, à peine courbe, avec une arête au milieu."""
    c = F.courbe(points, n)
    return F.tube(c, lambda t: larg / 2 * (1 - 0.32 * np.abs(2 * t - 1) ** 2.2), section=lambda a: 1 + 0.16 * np.exp(-(((a + math.pi) % TAU - math.pi) / 0.30) ** 2), aplati=epais / larg)
