"""La ceinture du couseur et ce qu'elle porte : bobine, étui à aiguilles, dé, fourreau ; plus les fibules de la cape."""
from __future__ import annotations

import numpy as np
from personnages.bruits import cretes, fbm, lisse
from personnages.maillage import Contour, Maillage, Surface, SurfaceGrille, courbe, tube_uv, unitaire
from personnages.organiques import Organique
from personnages.pieces import Plaque
from personnages.reliefs import frise
from scipy.ndimage import gaussian_filter1d

from . import teintures


# ---- bande qui suit un vêtement déjà tombé ---------------------------------------------------------------------------
class Tour:
    """Tour d'une ceinture sur un maillage : des rayons horizontaux, tendus d'une bosse à l'autre, à hauteur variable."""

    def __init__(self, v, f, hauteur, centre=(0, 0), penche=0.0, n=240, jeu=.05, etale=2.2, devant=0.0, loin=27.0):
        from personnages.attaches import tendu
        from personnages.rayons import Tireur

        T = Tireur(v, f)
        a = np.linspace(0, 2 * np.pi, n, endpoint=False)
        d = np.column_stack([np.sin(a), -np.cos(a), 0 * a])
        r = []
        for dz in np.linspace(-etale, etale, 5):
            z = hauteur + dz + penche * np.sin(a) + devant * np.cos(a)
            o = np.column_stack([np.full(n, centre[0]), np.full(n, centre[1]), z])
            # de dehors vers l'axe : le premier tissu rencontré est celui du dessus
            i, _, q = T.tire(o + d * loin, -d)
            r.append(np.where(i < 0, 0, loin - q))
        r = np.array(r)
        self.r = np.array([tendu(x) for x in r])
        self.a, self.centre = a, np.asarray(centre, float)
        self.hauteur, self.penche, self.devant, self.etale, self.jeu = hauteur, penche, devant, etale, jeu
        m = self.r.max(0) * .55 + self.r.mean(0) * .45
        self.m = gaussian_filter1d(m, 2, mode="wrap")
        p = self.point(a, 0 * a, 0)
        l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([p, p[:1]]), axis=0), axis=1))]
        self.l, self.total = l, float(l[-1])

    def angle(self, u):
        k = np.floor(np.asarray(u) / self.total)
        return np.interp(np.asarray(u) - k * self.total, self.l, np.r_[self.a, 2 * np.pi]) + 2 * np.pi * k

    def abscisse(self, a):
        k = np.floor(np.asarray(a) / (2 * np.pi))
        return np.interp(np.asarray(a) - 2 * np.pi * k, np.r_[self.a, 2 * np.pi], self.l) + self.total * k

    def point(self, a, v, e):
        """`v` en travers vers le haut, `e` écart vers le dehors."""
        b = np.mod(a, 2 * np.pi)
        r = np.interp(b, np.r_[self.a, 2 * np.pi], np.r_[self.m, self.m[0]]) + self.jeu + e
        z = self.hauteur + self.penche * np.sin(b) + self.devant * np.cos(b) + v
        return np.column_stack([self.centre[0] + r * np.sin(b), self.centre[1] - r * np.cos(b), z])


def bande(nom, tour: Tour, debut, fin, large, matiere, relief, epaisseur=.34, leve=None, pointe=0.0, **kw):
    """Ceinture de l'angle `debut` à `fin` (radians) ; `leve(u)` écarte la bande quand elle repasse sur elle-même."""
    u0, u1 = float(tour.abscisse(debut)), float(tour.abscisse(fin))
    s = np.linspace(u0 - 1, u1 + 1, max(60, int((u1 - u0) / .6)))
    w = np.linspace(-large / 2 - .5, large / 2 + .5, 7)
    U, W = np.meshgrid(s, w, indexing="ij")
    e = epaisseur / 2 + (0 if leve is None else leve(U.ravel()))
    P = tour.point(tour.angle(U.ravel()), W.ravel(), e).reshape(len(s), len(w), 3)
    S = SurfaceGrille(P, s[0], w[0], s[1] - s[0], w[1] - w[0], retourne=True)
    p, _, _, n = S.repere(np.array([.5 * (u0 + u1)]), np.zeros(1))
    if (n[0] * (p[0] - [*tour.centre, tour.hauteur])).sum() < 0:
        S = SurfaceGrille(P, s[0], w[0], s[1] - s[0], w[1] - w[0], retourne=False)
    x = np.linspace(u0, u1 - pointe, max(4, int((u1 - u0) / .8)))
    m = large / 2
    bout = np.array([[u1 - .45 * pointe, -m * .80], [u1, -m * .18], [u1, m * .18], [u1 - .45 * pointe, m * .80]]) if pointe else np.zeros((0, 2))
    c = np.vstack([np.column_stack([x, 0 * x - m]), bout, np.column_stack([x[::-1], 0 * x + m])])
    k = dict(arrondi=.10, pas_bord=1.1, pas_int=60.0, tol_bord=.05, levre=0.0, jeu="objets", densite=1.3)
    k.update(kw)
    return Plaque(nom, S, Contour(c), matiere, relief, epaisseur=epaisseur, **k)


def relief_ceinture(large, trous=None, frise_=True, graine=0):
    m = large / 2

    def f(u, v, d, s, p):
        bord = np.abs(np.abs(v) - m)
        sillon = np.exp(-((bord - .42) / .06) ** 2) + .8 * np.exp(-((bord - .62) / .05) ** 2)
        fil = np.exp(-((bord - .42) / .07) ** 2) * lisse(np.abs(np.mod(u, .52) - .26), .19, .14)
        travers = cretes(np.column_stack([u, v * .2, 0 * u]), .7, 3, 501 + graine)
        h = .03 * fbm(p, 2.0, 3, 502 + graine) + .014 * cretes(p, .5, 3, 503 + graine) - .035 * sillon + .05 * fil - .02 * np.abs(travers)
        grave = 0 * u
        if frise_:
            g = frise(u, v, 2.6, large * .34, 504 + graine, .30)
            grave = np.asarray(g[0] if isinstance(g, tuple) else g, float)
            grave = np.clip(grave, 0, 1) * lisse(bord, .75, .95)
            h = h - .055 * grave
        m_ = {"couture": fil, "creux": np.clip(.6 * sillon + .8 * grave, 0, 1), "plis": .4 * np.abs(travers)}
        if trous is not None:
            e = np.min([np.hypot(u - t, v) for t in trous], axis=0)
            tr = lisse(e, .20, .13)
            h = h - .22 * tr + .03 * np.exp(-((e - .30) / .07) ** 2)
            m_["creux"] = np.maximum(m_["creux"], tr)
        return h, m_

    return f


# ---- objets tournés ----------------------------------------------------------------------------------------------------
def tourne(nom, profil, matiere, relief=None, cotes=64, leger=12, jeu="objets", densite=2.0, bouts=True, pas=.03, rangs=None, attributs=None):
    """Solide de révolution autour de z, dans son propre repère. `profil` : (rayon, z) du bas vers le haut."""
    q = np.array(profil, float)
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]

    def fait(nc, s):
        r, z = np.interp(s, l, q[:, 0]), np.interp(s, l, q[:, 1])
        w = np.linspace(0, 2 * np.pi, nc + 1)
        R, W = np.meshgrid(r, w, indexing="ij")
        Z = np.repeat(z[:, None], nc + 1, 1)
        v = np.stack([R * np.cos(W), R * np.sin(W), Z], -1).reshape(-1, 3)
        i = np.arange(len(s) * (nc + 1)).reshape(len(s), nc + 1)
        g = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
        t = np.concatenate([g[:, [0, 1, 2]], g[:, [0, 2, 3]]])
        a = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)
        t = t[a > 1e-9]
        uv = np.stack([W * max(r.max(), .1), np.repeat(s[:, None], nc + 1, 1)], -1).reshape(-1, 2)
        att = {"tour": W.ravel(), "long": np.repeat(s, nc + 1), "z": Z.ravel(), "r": R.ravel()}
        return v, t, uv, att

    fin = fait(cotes, np.unique(np.r_[np.arange(0, l[-1], pas), l]))
    bas = fait(leger, l if rangs is None else np.interp(rangs, np.linspace(0, 1, len(l)), l))
    return Organique(nom, matiere, Maillage(fin[0], fin[1], fin[3]), bas[0], bas[1], bas[2][bas[1]], relief, None, jeu=jeu, densite=densite)


class Pose:
    """Une pièce modelée dans son repère, posée une fois : rotation puis place."""

    def __init__(self, piece, rotation, place, nom=None):
        self.source, self.M, self.o = piece, np.asarray(rotation, float), np.asarray(place, float)
        self.nom, self.matiere, self.jeu, self.densite, self.poids = nom or piece.nom, piece.matiere, piece.jeu, piece.densite, piece.poids
        self.scene = getattr(piece, "scene", "tout")

    def rivets(self):
        return None

    def dense(self, pas=.15):
        m = self.source.dense(pas).copie()
        m.v = m.v @ self.M.T + self.o
        return m

    def leger(self, qualite=1.0):
        import dataclasses

        l = self.source.leger(qualite)
        return dataclasses.replace(l, v=l.v @ self.M.T + self.o, n=l.n @ self.M.T)

    def releve(self, l, tri, bar):
        import dataclasses

        q = dataclasses.replace(l, v=(l.v - self.o) @ self.M, n=l.n @ self.M)
        P, N, m, f = self.source.releve(q, tri, bar)
        return P @ self.M.T + self.o, N @ self.M.T, m, f


BOBINE = ((0, -3.3), (1.38, -3.3), (1.46, -3.2), (1.46, -2.86), (1.36, -2.74), (.92, -2.62), (.86, -2.4), (.86, 2.4), (.92, 2.62), (1.36, 2.74), (1.46, 2.86), (1.46, 3.2), (1.38, 3.3), (0, 3.3))
FIL = ((.84, -2.55), (1.10, -2.35), (1.20, -1.2), (1.24, 0.1), (1.19, 1.3), (1.08, 2.35), (.84, 2.55))
ETUI = ((0, -4.7), (.16, -4.68), (.30, -4.45), (.42, -3.6), (.47, -1.5), (.47, 1.9), (.56, 1.98), (.58, 2.2), (.56, 2.42), (.48, 2.5), (.47, 3.9), (.40, 4.25), (.20, 4.42), (0, 4.45))
DE = ((.93, 0), (1.0, .05), (1.03, .22), (.98, .36), (.97, .5), (.90, 1.5), (.80, 2.0), (.58, 2.28), (.25, 2.38), (0, 2.40))


def relief_bois(p, n, att):
    veine = cretes(np.column_stack([p[:, 0] * 1.4, p[:, 1] * 1.4, p[:, 2] * .22]), .6, 3, 511)
    tour = np.sin(att["long"] * 24)
    return .012 * veine + .005 * tour + .006 * fbm(p, .3, 2, 512), {"veine": .5 + .5 * veine}


def relief_fil(p, n, att):
    """Fil de suture enroulé : spires serrées, légèrement croisées."""
    x = att["z"] / .105 + att["tour"] / (2 * np.pi) + .35 * np.sin(att["tour"] * 2 + att["z"])
    f = np.sqrt(np.maximum(1 - (2 * (x - np.floor(x)) - 1) ** 2, 0))
    k = np.floor(x)
    return .030 * f + .02 * fbm(p, .9, 2, 513), {"fil": f, "ton": np.modf(np.abs(np.sin(k * 91.7) * 4375.5))[0]}


def relief_laiton(p, n, att):
    z = att["z"]
    anneaux = sum(np.exp(-((z - c) / .05) ** 2) for c in (-3.2, -1.6, -1.3, .6, .9, 3.1))
    return -.035 * np.clip(anneaux, 0, 1) + .008 * fbm(p, .5, 3, 514), {"creux": np.clip(anneaux, 0, 1)}


def relief_de(p, n, att):
    """Dé à coudre : rangs d'alvéoles, et un anneau rompu gravé au bord."""
    s, w = att["long"], att["tour"]
    rang = np.floor(s / .17)
    nb = np.maximum(np.round(2 * np.pi * np.maximum(att["r"], .1) / .17), 1)
    y = s / .17 - rang - .5
    x = np.mod(w / (2 * np.pi) * nb + .5 * (rang % 2), 1) - .5
    trou = lisse(np.hypot(x, y), .36, .20) * lisse(s, .62, .70)
    return -.045 * trou + .006 * fbm(p, .4, 3, 515), {"creux": trou}


def objets_couseur():
    """Chaque objet dans son repère, une seule fois."""
    return {
        "bobine": tourne("bobine", BOBINE, teintures.bois_tourne, relief_bois, leger=14),
        "fil": tourne("bobine_fil", FIL, teintures.fil_suture, relief_fil, leger=12),
        "etui": tourne("etui_aiguilles", ETUI, teintures.laiton, relief_laiton, leger=10),
        "de": tourne("de_a_coudre", DE, teintures.laiton, relief_de, leger=14, densite=2.4),
    }


def boucle_carree(large, nom="boucle_ceinture"):
    """Boucle de laiton : cadre arrondi et rompu, traverse, ardillon. Repère : x le long de la ceinture, z dehors."""
    a, b, r = 1.75, large / 2 + .55, .24
    t = np.linspace(0, 2 * np.pi, 97)[:-1]
    sup = lambda c, e: np.sign(c) * np.abs(c) ** e
    cadre = np.column_stack([a * sup(np.cos(t), .55), b * sup(np.sin(t), .55), .18 + 0 * t])
    cadre = courbe(cadre, .08)
    # la boucle est rompue du côté de la pointe : l'anneau d'Oréa
    g = np.arctan2(cadre[:, 1] / b, cadre[:, 0] / a)
    o = np.argsort(np.mod(g - .62, 2 * np.pi))
    cadre = cadre[o][5:-5]
    bar = np.array([[-.15, -b + .1, .05], [-.15, b - .1, .05]])
    ard = courbe(np.array([[-.30, 0, .16], [.2, 0, .46], [1.2, 0, .48], [a + .32, 0, .42]]), .08, ferme=False)
    V, T, U, LV, LT, LU = [], [], [], [], [], []
    k = lk = 0
    y = 0.0
    for c, ray, cot, lc in ((cadre, r * (1 + .30 * np.exp(-((np.linspace(-1, 1, len(cadre)) ** 2 - .94) / .05) ** 2)), 20, 6), (courbe(bar, .2, ferme=False), .15, 14, 5), (ard, np.linspace(.20, .09, len(ard)), 14, 5)):
        ray = np.broadcast_to(ray, len(c))
        v, f, uv = tube_uv(c, ray, cot, haut0=(0, 0, 1))
        V.append(v), T.append(f + k), U.append(uv)
        k += len(v)
        pas = np.linspace(0, len(c) - 1, max(3, min(34, int(np.linalg.norm(np.diff(c, axis=0), axis=1).sum() / .55)))).round().astype(int)
        v, f, uv = tube_uv(c[pas], ray[pas] * 1.06, lc, haut0=(0, 0, 1))
        uv = uv - uv.min(0) + [0, y]
        y = uv[:, 1].max() + .25
        LV.append(v), LT.append(f + lk), LU.append(uv)
        lk += len(v)
    lv, lt, lu = np.concatenate(LV), np.concatenate(LT), np.concatenate(LU)

    def relief(p, n, att):
        return .012 * fbm(p, .8, 3, 521) + .008 * cretes(p, .35, 3, 522), {"creux": 0 * p[:, 0]}

    return Organique(nom, teintures.laiton, Maillage(np.concatenate(V), np.concatenate(T)), lv, lt, lu[lt], relief, None, jeu="objets", densite=2.0)


def fibule(nom="fibule", rayon=2.7, graine=0):
    """Agrafe de bronze verdi : un disque où tournent des plis gravés autour d'un anneau ouvert."""
    bombe = lambda x, y: .75 * (1 - (np.hypot(x, y) / rayon) ** 2)
    S = Surface(lambda u, v: np.stack([np.asarray(u, float), np.asarray(v, float), bombe(np.asarray(u, float), np.asarray(v, float))], -1))
    w = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    rr = rayon * (1 + .022 * np.sin(3 * w + graine) + .012 * np.sin(7 * w))
    c = Contour(np.column_stack([rr * np.cos(w), rr * np.sin(w)]))

    def relief(u, v, d, s, p):
        r, a = np.hypot(u, v), np.arctan2(v, u)
        # plis en spirale : la signature des Plis
        x = np.mod(7 * (a + .55 * r) / (2 * np.pi) + .2, 1)
        pli = np.where(x < .72, x / .72, (1 - x) / .28)
        bande = lisse(r, .95, 1.1) * lisse(r, rayon * .86, rayon * .80)
        listel = np.exp(-((r - rayon * .90) / .10) ** 2)
        anneau = np.exp(-((r - .62) / .13) ** 2) * lisse(np.abs(np.mod(a - .9 + np.pi, 2 * np.pi) - np.pi), .35, .55)
        h = .16 * pli * bande + .13 * listel + .17 * anneau + .012 * fbm(p, .7, 3, 531 + graine) + .01 * cretes(p, .4, 3, 532 + graine)
        return h, {"creux": np.clip(bande * (1 - pli) * .8 + np.exp(-((r - .88) / .10) ** 2), 0, 1), "dos": np.clip(listel + anneau + bande * lisse(pli, .8, 1), 0, 1)}

    return Plaque(nom, S, c, teintures.vert_de_gris, relief, epaisseur=.34, arrondi=.10, pas_bord=.8, pas_int=.8, tol_bord=.03, levre=.5, jeu="objets", densite=2.2)


# ---- ce qui pend de la ceinture ------------------------------------------------------------------------------------------
class Plomb:
    """Fil à plomb devant la jupe : part de la ceinture, tombe droit, et s'appuie sur l'étoffe là où elle dépasse."""

    def __init__(self, tour: Tour, v, f, a, bas, demi=1.3, ecart=.22):
        from personnages.rayons import Tireur

        self.tour, self.a = tour, float(a)
        self.d = np.array([np.sin(a), -np.cos(a), 0.0])
        self.t = np.array([np.cos(a), np.sin(a), 0.0])
        self.c = np.array([*tour.centre, 0.0])
        p = tour.point(np.array([a]), np.zeros(1), np.zeros(1))[0]
        self.r0, self.z0 = float((p - self.c) @ self.d), float(p[2])
        T = Tireur(v, f)
        self.z = np.arange(self.z0 - 2.6, bas - .01, -.25)
        r = []
        for u in np.linspace(-demi, demi, 5):
            o = self.c + self.d * 60 + self.t * u + np.outer(self.z, [0, 0, 1.0])
            i, _, q = T.tire(o, np.tile(-self.d, (len(self.z), 1)))
            r.append(np.where(i < 0, 0, 60 - q))
        r = np.maximum(np.max(r, 0) + ecart, self.r0 + .62)
        self.r = gaussian_filter1d(np.maximum.accumulate(r), 2.5, mode="nearest") + .04

    def rayon(self, z):
        return np.interp(-np.asarray(z), -self.z, self.r)

    def lieu(self, r, z, u=0.0):
        r, z, u = np.broadcast_arrays(np.asarray(r, float), np.asarray(z, float), np.asarray(u, float))
        return self.c + r[..., None] * self.d + u[..., None] * self.t + z[..., None] * [0, 0, 1.0]


def patte(nom, plomb: Plomb, large, demi, bas, matiere, relief, epaisseur=.22, pointe=0.0, sur=0.0, **kw):
    """Lanière passée par-dessus la ceinture (de largeur `large`), puis tombant le long du fil à plomb jusqu'à `bas`."""
    r0, zt = plomb.r0, plomb.z0 + large / 2
    k = np.array([(r0 - .02, zt - .9), (r0 + .02, zt + .05), (r0 + .28, zt + .34), (r0 + .56, zt + .05), (r0 + .60, zt - .8), (r0 + .60, zt - large + .2)])
    z = np.arange(zt - large - .6, bas - 1.2, -.5)
    k = courbe(np.vstack([k, np.column_stack([plomb.rayon(z), z])]), .25, ferme=False)
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(k, axis=0), axis=1))]
    tg = np.gradient(k, axis=0)
    n = np.column_stack([-tg[:, 1], tg[:, 0]]) / np.linalg.norm(tg, axis=1)[:, None]
    n *= np.sign((n * [1, .15])[-1].sum())
    k = k + n * sur
    fin = float(np.interp(-bas, -k[len(k) // 3:, 1], l[len(k) // 3:]))
    u = np.linspace(-demi - .5, demi + .5, 9)
    V, U = np.meshgrid(np.arange(0, l[-1], .25), u, indexing="ij")
    P = plomb.lieu(np.interp(V, l, k[:, 0]), np.interp(V, l, k[:, 1]), U)
    S = SurfaceGrille(P, 0.0, u[0], .25, u[1] - u[0])
    q = S.repere(np.array([fin * .8]), np.zeros(1))[3][0]
    if q @ plomb.d < 0:
        S = SurfaceGrille(P, 0.0, u[0], .25, u[1] - u[0], retourne=True)
    x = np.linspace(.2, fin - pointe, max(4, int(fin / .9)))
    bout = np.array([[fin - .25 * pointe, -demi * .55], [fin, 0], [fin - .25 * pointe, demi * .55]]) if pointe else np.zeros((0, 2))
    c = np.vstack([np.column_stack([x, 0 * x - demi]), bout, np.column_stack([x[::-1], 0 * x + demi])])
    o = dict(arrondi=.07, pas_bord=1.2, pas_int=60.0, tol_bord=.05, levre=0.0, jeu="objets", densite=1.3)
    o.update(kw)
    return Plaque(nom, S, Contour(c), matiere, relief, epaisseur=epaisseur, **o), S, fin


def relief_laniere(demi, graine=0):
    def f(u, v, d, s, p):
        bord = demi - np.abs(v)
        sillon = np.exp(-((bord - .24) / .045) ** 2)
        fil = sillon * lisse(np.abs(np.mod(u, .40) - .20), .15, .11)
        travers = cretes(np.column_stack([u, v * .2, 0 * u]), .6, 3, 541 + graine)
        h = .02 * fbm(p, 1.6, 3, 542 + graine) + .010 * cretes(p, .4, 3, 543 + graine) - .03 * sillon + .04 * fil - .015 * np.abs(travers)
        return h, {"couture": fil, "creux": .6 * sillon, "plis": .4 * np.abs(travers)}
    return f


def bout_pendant(tunique, tour, a, large, bas=82.5):
    """Le bout de la ceinture, repassé dessous puis rabattu, et sa pointe ferrée de laiton."""
    P = Plomb(tour, *tunique, a, bas - 1.5)
    c, S, fin = patte("ceinture_bout", P, large, 1.32, bas, teintures.cuir_revers, relief_laniere(1.32), pointe=1.5)
    m = 1.44
    k = np.array([[fin - 5.6, -m], [fin - 1.2, -m * .86], [fin - .1, -m * .34], [fin + .35, 0], [fin - .1, m * .34], [fin - 1.2, m * .86], [fin - 5.6, m], [fin - 4.9, m * .45], [fin - 5.3, 0], [fin - 4.9, -m * .45]])
    k = np.vstack([np.linspace(k[i], k[(i + 1) % len(k)], 7)[:-1] for i in range(len(k))])

    def relief(u, v, d, s, p):
        x = np.abs(v) / m
        g = np.exp(-((d - .34) / .07) ** 2)
        nerf = np.exp(-(x / .16) ** 2) * lisse(d, .4, .8)
        return .05 * nerf - .05 * g + .012 * fbm(p, .7, 3, 551) + .008 * cretes(p, .3, 3, 552), {"creux": g}

    return {"ceinture_bout": c, "ferret": Plaque("ferret", S, Contour(k), teintures.laiton, relief, epaisseur=.42, arrondi=.10, pas_bord=.9, pas_int=1.4, tol_bord=.03, revers="plein", jeu="objets", densite=1.8)}


def anneau(nom, rayon, gros, matiere=None, cotes=(28, 9)):
    """Anneau de laiton, dans le plan (x, z) de son repère : il pend d'une patte."""
    V = []
    for n, m in ((72, 16), cotes[:1] + (6,)):
        a = np.linspace(0, 2 * np.pi, n + 1)
        c = np.column_stack([rayon * np.cos(a), 0 * a, rayon * np.sin(a)])
        V.append(tube_uv(c, np.full(n + 1, gros * (1.0 if m > 6 else 1.08)), m, bouts=False, haut0=(0, 1, 0)))
    (v, t, _), (lv, lt, lu) = V
    return Organique(nom, matiere or teintures.laiton, Maillage(v, t), lv, lt, (lu - lu.min(0))[lt],
                     lambda p, n, att: (.010 * fbm(p, .5, 3, 561), {"creux": 0 * p[:, 0]}), None, jeu="objets", densite=2.0)


def pendu(nom, O, tour, a, bas, tunique, penche=0.0):
    """Un outil pendu par un anneau à une patte de cuir. `bas` : de l'axe de la ceinture au milieu de l'outil."""
    demi = {"bobine": 3.3, "etui": 4.7}[nom]
    gros = {"bobine": 1.46, "etui": .60}[nom]
    P = Plomb(tour, *tunique, a, tour.hauteur - bas - demi - 3, demi=gros, ecart=.22)
    r_an = .62
    z = P.z0 - bas
    haut = z + demi + .35  # bas de l'anneau
    bande, _, _ = patte(nom + "_patte", P, 4.0, .48, haut + r_an * 1.35, teintures.cuir_revers, relief_laniere(.48, 3), epaisseur=.17)
    base = np.column_stack([P.t, P.d, [0, 0, 1.0]])
    base = base if np.linalg.det(base) > 0 else base * [-1, 1, 1]
    r = float(P.rayon(np.linspace(z - demi, z + demi, 20)).max()) + gros - .14
    an = P.lieu(.5 * (float(P.rayon(haut + r_an)) + r) + .05, haut + r_an)
    s = {nom + "_patte": bande, nom + "_anneau": Pose(anneau(nom + "_anneau", r_an, .11), base, an)}
    c, k = np.cos(penche), np.sin(penche)
    tourne_ = base @ np.array([[c, 0, k], [0, 1, 0], [-k, 0, c]])
    s[nom] = Pose(O[nom], tourne_, P.lieu(r, z))
    if nom == "bobine":
        s["fil"] = Pose(O["fil"], tourne_, P.lieu(r, z))
    return s


__all__ = ["Tour", "bande", "relief_ceinture", "tourne", "Pose", "objets_couseur", "boucle_carree", "fibule", "unitaire", "Plomb", "patte", "bout_pendant", "pendu", "anneau", "lisse"]
