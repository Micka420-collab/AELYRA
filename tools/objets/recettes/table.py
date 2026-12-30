"""Vaisselle, linge et garnitures partagés par les plats."""
from __future__ import annotations

import math

import numpy as np

from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import sculpte as Q
from ..atelier import tissu as T
from ..atelier import vivres as C
from ..atelier.bruits import bosses, cretes, fbm, lisse
from .communs import Paroi, TAU, verre_et_liquide


def tourne_main(k=0.012, graine=0):
    """Section d'une pièce tournée à la main : jamais tout à fait ronde."""
    return lambda a: 1 + k * np.sin(a * 2 + 0.7 + graine) + k * 0.6 * np.sin(a * 3 + 2.0 + graine * 1.7)


def recipient(o, ext, epais, matiere, plein=None, contenu=None, nom="bol", section=None, relief=None, houle=0.0, graine=0, fond=1.3, col=0.75, bombe=0.0):
    """Récipient ouvert et la surface de ce qu'il contient, à la hauteur `plein`. Renvoie la paroi, l'intérieur et la section."""
    sec = section or tourne_main(graine=graine)
    mur, _, ded = verre_et_liquide(ext, epais, 1e9, fond, col)
    o.ajoute(nom, F.tour(mur, section=sec, relief=relief), matiere, vif=60)
    if plein is not None and contenu:
        o.ajoute(nom + "_plein", surface(ded, plein, sec, houle, graine, bombe), contenu, vif=80)
    return Paroi(ext, sec), ded, sec


def surface(ded, z, section, houle=0.0, graine=0, bombe=0.0):
    """Dessus d'un liquide ou d'une préparation, avec le ménisque contre la paroi."""
    r = float(np.interp(z, ded[:, 1], ded[:, 0])) + 0.03
    p = [(r, z + 0.05 * r ** 0.5), (r - 0.10 * r ** 0.5, z + 0.004), (r * 0.6, z - 0.012 + bombe * 0.6), (0, z - 0.012 + bombe)]
    m = F.tour(p, section=section, relief=(lambda a, s, rr, zz: houle * fbm(np.stack([rr * np.cos(a), rr * np.sin(a), zz * 0], -1), r * 0.35, 3, graine) * lisse(rr, r, r * 0.8)) if houle else None)
    return m


def cuillere(o, pointe, manche, matiere, nom="cuillere", long=17.0, larg=3.6, creux=0.75, epais=0.26, haut=(0, 0, 1), courbe=0.9, bout=1.0, graine=0):
    """Cuillère posée de `pointe` (bout du cuilleron) vers `manche` (bout du manche)."""
    a, b = np.asarray(pointe, float), np.asarray(manche, float)
    R = F.vers(b - a, haut)
    x, y, z = R[:, 2], np.cross(R[:, 2], -R[:, 1]), None
    z = np.cross(x, y)
    if z @ np.asarray(haut, float) < 0:
        y, z = -y, -z
    L = np.linalg.norm(b - a)

    def larg_(u):
        t = u * L / larg
        c = np.sqrt(np.clip(1 - ((t - 0.66) / 0.66) ** 2, 0, 1)) ** 0.85
        manche_ = 0.17 + 0.05 * bout * lisse(u, 0.75, 1.0)
        k = lisse(t, 0.95, 1.45)
        return larg / 2 * (c * (1 - k) + 2 * manche_ * k) + 0.02

    def f(u, v):
        w = larg_(u)
        s = 2 * v - 1
        t = u * L / larg
        prof = creux * np.exp(-((t - 0.62) / 0.52) ** 4)
        cam = courbe * np.sin(np.clip((u - 0.18) / 0.82, 0, 1) * math.pi) * 0.9
        manche_ = lisse(t, 1.05, 1.5)
        h = cam + prof * (np.abs(s) ** 2.4 - 1) * (1 - manche_) - manche_ * 0.12 * s ** 2
        bord = np.sqrt(np.clip(1 - np.clip(1 - 2 * u * L / 0.35, 0, 1) ** 2, 0, 1))
        bord2 = np.sqrt(np.clip(1 - np.clip(1 - 2 * (1 - u) * L / 0.5, 0, 1) ** 2, 0, 1))
        w = w * np.minimum(1, 0.25 + 0.75 * bord) * np.minimum(1, 0.35 + 0.65 * bord2)
        return a + (u * L)[..., None] * x + (s * w)[..., None] * y + h[..., None] * z

    m = F.epaissit(F.nappe(f, 170 if F.fin() else 13, 48 if F.fin() else 5), epais)
    if F.fin():
        m = Q._arrondi(m, 3)
        m.gonfle(lambda p: 0.018 * fbm(p, 0.9, 3, graine) - 0.02 * lisse(cretes(p * (1, 1, 1), 1.4, 3, graine + 2), 0.55, 0.85))
    return o.ajoute(nom, m, matiere, vif=60)


def planche(o, dim, matiere=None, z=0.0, coins=2.2, trou=True, nom="planche", graine=0, axe="x"):
    """Planche à découper usée, bords mangés, un trou pour la pendre."""
    L, W, H = dim

    def f(p):
        q = p - np.array([0, 0, z - H / 2])
        d = Q.pave(q, (0, 0, 0), (L, W, H + 4), coins)
        d = np.maximum(d, np.abs(q[..., 2]) - H / 2)
        d = -Q.union(-d, Q.cylindre(q, (L / 2 - 1.6, 0, 0), 0.55, H * 3), 0.15) if trou else d
        return Q.inter(d, np.abs(q[..., 2]) - H / 2, 0.28)
    m = Q.volume(f, (-L / 2 - 0.4, -W / 2 - 0.4, z - H - 0.3), (L / 2 + 0.4, W / 2 + 0.4, z + 0.3), pas=0.16 if F.fin() else 0.5, relief=lambda p: 0.05 * fbm(p * (0.25, 1, 1), 1.3, 4, graine) - 0.07 * lisse(cretes(p * (0.12, 1, 1), 1.0, 3, graine + 1), 0.62, 0.9))
    return o.ajoute(nom, m, matiere or ("bois_planche", M.bois, dict(sens=axe, graine=graine, cerne=0.42)), vif=45)


def linge(o, cle, dim, obstacle, centre=(0, 0), angle=0.0, z=2.5, matiere=None, nom="linge", epais=0.07, sol=0.0, froisse=0.5, serre=0.0, maille=0.34, pas=420, plis=0.10, guide=None, tombe=True, graine=0):
    """Carré de toile qui tombe sur le plat ou sous lui. `serre` rapproche les bords pour faire naître des plis."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))

    def depart(u, v):
        x, y = (u - 0.5) * dim[0], (v - 0.5) * dim[1]
        return np.stack([centre[0] + c * x - s * y, centre[1] + s * x + c * y, np.full_like(u, z)], -1)

    def g(p, t):
        if serre and t < 0.6:
            k = 1 - serre * 0.0045
            b = np.zeros(p.shape[:2], bool)
            b[0], b[-1], b[:, 0], b[:, -1] = True, True, True, True
            p[b, :2] = (p[b, :2] - centre) * k + centre
        return guide(p, t) if guide else p

    gr = T.tombe(cle, depart, dim, obstacle, maille=maille, pas=pas, plis=plis, sol=sol, froisse=froisse, guide=g, ecart=epais * 0.75, graine=graine)
    m = T.etoffe(gr, dim, epais, ourlet=0.05)
    return o.ajoute(nom, m, matiere or ("lin", M.toile, dict(graine=graine)), vif=80)


def herbes(o, points, normales=None, nom="herbes", taille=0.7, graine=0, couleur=((0.16, 0.30, 0.035), (0.045, 0.110, 0.012))):
    """Feuilles ciselées posées sur le plat. Présentes à tous les niveaux seulement si elles se voient."""
    g = np.random.default_rng(graine)
    r = []
    for k, p in enumerate(points):
        t = taille * g.uniform(0.6, 1.25)
        l = t * g.uniform(0.35, 0.6)

        def f(u, v):
            s = 2 * v - 1
            w = l * np.sin(np.pi * np.clip(u, 0.02, 0.98)) ** 0.7
            return np.stack([(u - 0.5) * t * 2, s * w, 0.18 * t * np.sin(u * 3) + 0.25 * np.abs(s) * w], -1)
        m = F.nappe(f, 14 if F.fin() else 3, 9 if F.fin() else 3)
        m.tourne("x", g.uniform(-18, 18)).tourne("y", g.uniform(-14, 14)).tourne("z", g.uniform(0, 360)).bouge(*p)
        r.append(F.epaissit(m, 0.03) if F.fin() else m)
    return o.ajoute(nom, F.reunit(r), ("herbe", M.feuille, dict(clair=couleur[0], sombre=couleur[1])), vif=80)


def entailles(segments, largeur, x, y):
    """Coups de lame dans une pâte. Renvoie (creux, lèvre, ouverture) aux points (x, y)."""
    creux = np.zeros_like(x)
    levre = np.zeros_like(x)
    ouvert = np.zeros_like(x)
    for (x0, y0), (x1, y1), k in segments:
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        t = ((x - x0) * dx + (y - y0) * dy) / L2
        tt = np.clip(t, 0, 1)
        d = np.hypot(x - x0 - tt * dx, y - y0 - tt * dy)
        s = ((x - x0) * dy - (y - y0) * dx) / math.sqrt(L2)
        w = largeur * k * np.sqrt(np.clip(4 * tt * (1 - tt), 0.02, 1)) ** 0.8
        e = np.exp(-(d / w) ** 2.6)
        creux = np.maximum(creux, e)
        levre = np.maximum(levre, np.exp(-((s - w * 1.15) / (w * 0.42)) ** 2) * (t > 0.04) * (t < 0.96) * np.sqrt(np.clip(4 * tt * (1 - tt), 0, 1)))
        ouvert = np.maximum(ouvert, lisse(d, w * 1.02, w * 0.72))
    return creux, levre, ouvert


def miche(o, dim, segments, largeur=0.8, z=0.0, nom="pain", graine=0, matiere=None, plat=0.32, levee=0.42, fosse=0.40, relief=0.10, forme=None, pas=None):
    """Pain à croûte. `segments` : liste de ((x0, y0), (x1, y1), force) en centimètres, vue de dessus."""
    a, b, c = (x / 2 for x in dim)
    zc = z + c * (1 - plat)

    def f(p):
        q = p.copy()
        q[..., 2] = np.where(q[..., 2] < zc, zc - (zc - q[..., 2]) * 1.0, q[..., 2])
        d = forme(q, zc) if forme else Q.ellipse(q, (0, 0, zc), (a, b, c))
        d = d + 0.05 * c * np.sin(q[..., 0] * 1.1 + graine) * np.cos(q[..., 1] * 0.9)
        return Q.inter(d, z - q[..., 2], 0.5)

    m = Q.volume(f, (-a - 0.8, -b - 0.8, z - 0.4), (a + 0.8, b + 0.8, z + 2 * c + 0.8), pas=pas or 0.0052 * max(dim))
    n = m.normales()
    cr, le, ou = entailles(segments, largeur, m.v[:, 0], m.v[:, 1])
    dessus = lisse(n[:, 2], 0.05, 0.40)
    h = (levee * le - fosse * cr) * dessus
    if F.fin():
        h = h + relief * (0.65 * fbm(m.v, 1.7, 4, graine) + 0.35 * bosses(m.v, 0.8, 3, graine + 3)) * (1 - ou * 0.5)
    m.gonfle(h)
    m.att["ouvert"] = ou * dessus
    Q.boite(m)
    return o.ajoute(nom, m, matiere or ("croute", C.croute, dict(graine=graine, z=(z, z + 2 * c))), vif=70)


def douves(o, nom, n, rayon, haut, ep, matiere, encoches=(), pas=0.095, joint=0.025, graine=0):
    """Fût de bois à douves : `rayon(z)` donne le galbe. Hors sculpture, une seule paroi tournée porte les joints dans sa texture."""
    TAU = math.tau
    if not F.fin():
        zs = np.linspace(0, haut, 5)
        ext = [(float(rayon(z)), float(z), "v") for z in zs]
        inte = [(float(rayon(z)) - ep, float(max(z, 0.6)), "v") for z in zs[::-1]]
        o.ajoute(nom, F.tour(ext + inte), matiere(0), vif=45)
        return
    for k in range(n):
        am = TAU * (k + 0.5) / n
        ca, sa = math.cos(am), math.sin(am)
        t = math.tan(math.pi / n)
        R = max(float(rayon(z)) for z in np.linspace(0, haut, 7))

        def f(p, k=k, ca=ca, sa=sa):
            r, z = np.hypot(p[..., 0], p[..., 1]), p[..., 2]
            ray = rayon(np.clip(z, 0, haut))
            d = Q.inter(r - ray, ray - ep - r, 0.10)
            x, y = p[..., 0] * ca + p[..., 1] * sa, -p[..., 0] * sa + p[..., 1] * ca
            d = Q.inter(d, np.abs(y) - (t * x - joint), 0.16)
            h = haut + 0.10 * math.sin(k * 2.4 + graine)
            d = Q.inter(d, np.maximum(-z, z - h), 0.18)
            if k in encoches:
                d = Q.moins(d, Q.pave(np.stack([x - ray, y, z], -1), (0, 0, haut - 1.0), (0.5, 0.75, 0.42), 0.08), 0.05)
            return d
        c = (R - ep / 2) * np.array([ca, sa])
        w = R * t + 0.6 + ep * 0.6 + (R - min(float(rayon(z)) for z in np.linspace(0, haut, 7)))
        m = Q.volume(f, (c[0] - w, c[1] - w, -0.2), (c[0] + w, c[1] + w, haut + 0.4), pas=pas, relief=lambda p, k=k: 0.05 * fbm(p * (1, 1, 0.12), 0.45, 4, k + graine) - 0.05 * lisse(cretes(p * (1, 1, 0.1), 0.7, 3, k + 2), 0.60, 0.9))
        o.ajoute(f"{nom}{k}", m, matiere(k % 4), vif=45)
