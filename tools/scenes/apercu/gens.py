"""Figurants d'essai : des gens de tout âge, habillés, pour répéter une scène hors d'Unreal.

Le corps vient du maillage libre (CC0) MakeHuman / MPFB2, comme dans tools/personnages ; rien n'en est recopié dans le dépôt.
Les vêtements sont taillés ici, dans les surfaces d'aide du même maillage. Ces figurants ne vont pas dans le jeu : ils
tiennent la place des vrais personnages pendant qu'on règle les gestes, les regards et les cadres.

Repère : X devant, Y à droite, Z en haut, mètres (celui d'Unreal). Les os portent les noms de Manny.
"""
from __future__ import annotations

import itertools
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from personnages.base_humaine import NB_CORPS, BaseHumaine  # noqa: E402

DOIGTS = ("thumb", "index", "middle", "ring", "pinky")
OS = ["pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head"] + [f"{n}_{c}" for c in "rl" for n in (
    "clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf", "foot", "ball")] + [f"{d}_0{k}_{c}" for c in "rl" for d in DOIGTS for k in (1, 2, 3)]
PARENT = {"spine_01": "pelvis", "spine_02": "spine_01", "spine_03": "spine_02", "neck_01": "spine_03", "head": "neck_01"}
for _c in "rl":
    PARENT |= {f"clavicle_{_c}": "spine_03", f"upperarm_{_c}": f"clavicle_{_c}", f"lowerarm_{_c}": f"upperarm_{_c}", f"hand_{_c}": f"lowerarm_{_c}",
               f"thigh_{_c}": "pelvis", f"calf_{_c}": f"thigh_{_c}", f"foot_{_c}": f"calf_{_c}", f"ball_{_c}": f"foot_{_c}"}
    for _d in DOIGTS:
        PARENT |= {f"{_d}_01_{_c}": f"hand_{_c}", f"{_d}_02_{_c}": f"{_d}_01_{_c}", f"{_d}_03_{_c}": f"{_d}_02_{_c}"}


def _tiers(x, noms, milieu=.5):
    """Répartit une valeur de 0 à 1 entre trois cibles : bas, milieu, haut."""
    return {noms[0]: max(0, 1 - x / milieu), noms[1]: 1 - abs(x - milieu) / (milieu if x < milieu else 1 - milieu), noms[2]: max(0, (x - milieu) / (1 - milieu))}


class Atelier:
    def __init__(self, dossier):
        self.b = BaseHumaine(dossier)
        self.noms_os, w = self.b.matrice_poids()
        self.w = np.stack([w[:, self.noms_os.index(o)] if o in self.noms_os else np.zeros(len(w)) for o in OS], 1)
        racine = w[:, self.noms_os.index("Root")] if "Root" in self.noms_os else 0
        self.w[:, 0] += racine
        self.cibles = {}

    def cible(self, nom):
        if nom not in self.cibles:
            i, d = self.b.cible(nom)
            self.cibles[nom] = i, d.reshape(-1, 3)
        return self.cibles[nom]

    def macro(self, sexe=.5, age=30, muscle=.5, poids=.5, taille=.5, peau=(.2, .2, .6), ideal=.5):
        """Dosage des grandes cibles de MakeHuman. age en années."""
        pts = [(1, "baby"), (12, "child"), (25, "young"), (90, "old")]
        ages = {}
        for (a, na), (b, nb) in zip(pts, pts[1:]):
            if a <= age <= b:
                k = (age - a) / (b - a)
                ages = {na: 1 - k, nb: k}
        genre = {"female": 1 - sexe, "male": sexe}
        mu = _tiers(muscle, ("minmuscle", "averagemuscle", "maxmuscle"))
        po = _tiers(poids, ("minweight", "averageweight", "maxweight"))
        ta = {"minheight": max(0, 1 - 2 * taille), "maxheight": max(0, 2 * taille - 1)}
        pr = {"uncommonproportions": max(0, 1 - 2 * ideal), "idealproportions": max(0, 2 * ideal - 1)}
        d = {}
        for (g, a), (e, b) in itertools.product(genre.items(), ages.items()):
            for r, k in zip(("african", "asian", "caucasian"), peau):
                d[f"macrodetails/{r}-{g}-{e}"] = a * b * k
            for (m, x), (p, y) in itertools.product(mu.items(), po.items()):
                f = a * b * x * y
                d[f"macrodetails/universal-{g}-{e}-{m}-{p}"] = f
                for h, z in ta.items():
                    d[f"macrodetails/height/{g}-{e}-{m}-{p}-{h}"] = f * z
                for h, z in pr.items():
                    d[f"macrodetails/proportions/{g}-{e}-{m}-{p}-{h}"] = f * z
        return {k: v for k, v in d.items() if v > 1e-4}

    def corps(self, traits=None, **macro):
        """Sommets (X devant, Y à droite, Z en haut, mètres, semelles à zéro) et place des articulations."""
        v = self.b.v_source.copy()
        for nom, f in {**self.macro(**macro), **(traits or {})}.items():
            try:
                i, d = self.cible(nom)
            except FileNotFoundError:
                if nom.startswith("macrodetails"):
                    continue
                raise
            np.add.at(v, i, d * f)
        atelier = np.column_stack([v[:, 0], -v[:, 2], v[:, 1]]) * 10
        art = self.b.articulations(atelier)
        g = lambda p: np.stack([-p[..., 1], -p[..., 0], p[..., 2]], -1) / 100  # noqa: E731
        p = g(atelier)
        sol = p[:NB_CORPS, 2].min()
        p[:, 2] -= sol
        j = {o: g(art[o][0]) - [0, 0, sol] for o in OS}
        bouts = {o: g(art[o][1]) - [0, 0, sol] for o in OS}
        return p, j, bouts


def triangles(f):
    return np.concatenate([f[:, [0, 2, 1]], f[:, [0, 3, 2]]])  # le passage de main droite à main gauche retourne les faces


def normales(v, t):
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    r = np.zeros_like(v)
    for k in range(3):
        np.add.at(r, t[:, k], n)
    return r / (np.linalg.norm(r, axis=1, keepdims=True) + 1e-12)


def extraire(v, w, f, garde):
    """Le morceau de maillage dont les faces sont gardées."""
    f = f[garde]
    u, inv = np.unique(f, return_inverse=True)
    return v[u], w[u], inv.reshape(f.shape), u


def voisins(f, n):
    import scipy.sparse as sp
    a = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 3]], f[:, [3, 0]]])
    m = sp.coo_matrix((np.ones(len(a) * 2), (np.r_[a[:, 0], a[:, 1]], np.r_[a[:, 1], a[:, 0]])), (n, n)).tocsr()
    m.data[:] = 1
    return m


def lisser(v, f, tours, force=.5, fixe=None):
    m = voisins(f, len(v))
    d = np.asarray(m.sum(1)).ravel()[:, None]
    v = v.copy()
    for _ in range(tours):
        q = m @ v / d
        q = v + (q - v) * force
        if fixe is not None:
            q[fixe] = v[fixe]
        v = q
    return v


def subdiviser(f, n, *att):
    """Une subdivision de Catmull-Clark simple : arrondit la surface et transporte les attributs."""
    a = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 3]], f[:, [3, 0]]]), 1)
    ar, inv, nb = np.unique(a, axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    na, nf = len(ar), len(f)
    e = inv.reshape(4, nf).T
    fa = np.zeros((na, 2), int) - 1
    for k in range(4):
        for q, c in enumerate(e[:, k]):
            fa[c, 0 if fa[c, 0] < 0 else 1] = q
    bord = nb == 1
    r = []
    val = np.bincount(ar.ravel(), minlength=n).astype(float)
    vf = np.bincount(f.ravel(), minlength=n).astype(float)
    sur = np.zeros(n, bool)
    sur[ar[bord].ravel()] = True
    for x in att:
        x = x if x.ndim == 2 else x[:, None]
        cf = x[f].mean(1)
        mi = x[ar].mean(1)
        pe = np.where(bord[:, None], mi, (x[ar].sum(1) + cf[fa[:, 0]] + cf[np.maximum(fa[:, 1], 0)]) / 4)
        sf, sm, sb = np.zeros_like(x), np.zeros_like(x), np.zeros_like(x)
        for k in range(4):
            np.add.at(sf, f[:, k], cf)
        for k in range(2):
            np.add.at(sm, ar[:, k], mi)
            np.add.at(sb, ar[bord][:, k], mi[bord])
        m = np.maximum(val, 1)[:, None]
        pv = (sf / np.maximum(vf, 1)[:, None] + 2 * sm / m + (m - 3) * x) / m
        pv = np.where(sur[:, None], (sb + 2 * x) / 4, pv)
        r.append(np.concatenate([pv, pe, cf]))
    f2 = np.concatenate([np.stack([f[:, k], n + e[:, k], np.arange(nf) + n + na, n + e[:, (k + 3) % 4]], 1) for k in range(4)])
    return f2, r


# ---- vêtements
PEAU, TOILE, LAINE, CUIR, CHEVEU, OEIL, MARQUE = range(7)


def bruit(p, graine=0):
    """Bruit lisse à trois dimensions, entre -1 et 1."""
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)
    r = 0
    for c in itertools.product((0, 1), repeat=3):
        q = i + c
        h = (q[:, 0] * 73856093 ^ q[:, 1] * 19349663 ^ q[:, 2] * 83492791 ^ graine * 2654435761) & 0xffffffff
        h = ((h ^ h >> 13) * 1274126177) & 0xffffffff
        h = ((h ^ h >> 16) & 0xffff) / 32767.5 - 1
        r = r + h * np.prod(np.where(np.array(c) == 1, f, 1 - f), axis=1)
    return r


class Gens:
    """Une personne habillée : maillage, poids, couleurs, matières."""

    def __init__(self, atelier, traits=None, hauteur=None, **macro):
        self.a = atelier
        self.p, self.j, self.bouts = atelier.corps(traits, **macro)
        if hauteur:
            e = hauteur / self.p[:NB_CORPS, 2].max()
            self.p = self.p * e
            self.j = {k: v * e for k, v in self.j.items()}
            self.bouts = {k: v * e for k, v in self.bouts.items()}
        self.h = self.p[:NB_CORPS, 2].max()
        self.f = atelier.b.f
        g = atelier.b.groupes
        self.corps = np.zeros(len(self.f), bool)
        self.corps[g["body"]] = True
        self.fc = self.p[self.f].mean(1)                       # centre de chaque face
        self.fw = atelier.w[self.f].mean(1)
        self.morceaux = []

    def zone(self, *debuts):
        k = [i for i, o in enumerate(OS) if o.startswith(debuts)]
        return self.fw[:, k].sum(1)

    def long_de(self, a, b, p):
        """Où l'on est entre deux articulations : 0 à la première, 1 à la seconde."""
        d = self.j[b] - self.j[a]
        return (p - self.j[a]) @ d / (d @ d)

    def ajouter(self, v, w, f, mat, couleur, gonfle=0., lisse=0, niveaux=0, plis=0., fixe=True, creux=None, grain=0, droit=(), arrondi=True):
        """droit : plans [point, normale, portée] sur lesquels les bords du tissu s'alignent, comme un ourlet."""
        bord = None
        if fixe:
            a = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 3]], f[:, [3, 0]]]), 1)
            ar, nb = np.unique(a, axis=0, return_counts=True)
            a = ar[nb == 1]
            bord = np.unique(a)
            v = v.copy()
            for _ in range(8 if arrondi else 0):              # un bord coupé à travers les mailles est en dents de scie : on l'arrondit
                q = np.zeros((len(v), 4))
                for i, k in ((0, 1), (1, 0)):
                    for c in range(3):
                        q[:, c] += np.bincount(a[:, i], v[a[:, k], c], len(v))
                    q[:, 3] += np.bincount(a[:, i], minlength=len(v))
                v[bord] = .5 * v[bord] + .5 * q[bord, :3] / q[bord, 3:]
            if droit:                       # chaque sommet du bord rejoint l'ourlet le plus proche
                d = np.array([q[1] / np.linalg.norm(q[1]) for q in droit])
                e = np.einsum("nkj,kj->nk", v[bord][:, None] - np.array([q[0] for q in droit]), d)
                loin = np.abs(e) / np.array([q[2] for q in droit])
                k = loin.argmin(1)
                u = np.arange(len(bord))
                ok = loin[u, k] < 1
                v[bord[ok]] -= e[u, k][ok][:, None] * d[k[ok]]
        if lisse:
            v = lisser(v, f, lisse, .5, bord)
        n = normales(v, triangles(f))
        e = gonfle(v) if callable(gonfle) else np.full(len(v), float(gonfle))
        v = v + n * e[:, None]
        for _ in range(niveaux):
            f, (v, w) = subdiviser(f, len(v), v, w)
        if plis:
            n = normales(v, triangles(f))
            q = bruit(v * [22, 22, 7] + 5, grain) + .5 * bruit(v * [48, 48, 13] + 9, grain + 1)
            v = v + n * (q * plis)[:, None]
        if creux is not None:
            v = creux(v)
        n = normales(v, triangles(f))
        c = couleur(v) if callable(couleur) else np.tile(np.array(couleur, float), (len(v), 1))
        self.morceaux.append((v, n, w, triangles(f), c, np.full(len(v), mat)))

    # -- la peau qui se voit
    def peau(self, teinte, bras=0., jambes=False, pieds=False, sourcils=(.12, .08, .05)):
        """bras : part de l'avant-bras nue, 0 au poignet, 1 au coude, 2 à mi-bras."""
        tete = (self.zone("head") > .5) | (self.zone("neck_01") > .35)
        main = self.zone("hand", *DOIGTS) > .3
        g = tete | main
        for c in "rl":
            av, ha = self.zone(f"lowerarm_{c}"), self.zone(f"upperarm_{c}")
            if bras:
                g |= (av > .4) & (self.long_de(f"lowerarm_{c}", f"hand_{c}", self.fc) > 1 - min(bras, 1) - .04)
            if bras > 1:
                g |= ((ha > .4) | (av > .4)) & (self.long_de(f"upperarm_{c}", f"lowerarm_{c}", self.fc) > 2 - bras - .05)
        if pieds:
            g |= self.zone("foot", "ball") > .2
        if jambes:
            g |= self.zone("calf", "foot", "ball") > .4
        g &= self.corps
        v, w, f, u = extraire(self.p, self.a.w, self.f, g)
        t = np.array(teinte, float)
        levres = self._pres("mouth-eversion", u)
        yeux = []
        for cote in ("helper-l-eye", "helper-r-eye"):
            q = self.p[np.unique(self.f[self.a.b.groupes[cote]])]
            yeux.append(((q.min(0) + q.max(0)) / 2, np.ptp(q[:, 0]) / 2))

        def teint(x):
            c = np.tile(t, (len(x), 1))
            z = x[:, 2] / self.h
            rouge = np.exp(-((z - .935) / .018) ** 2) * (x[:, 0] > .06 * self.h / 1.7)
            c *= 1 + .05 * bruit(x * 90)[:, None]
            c = c * (1 - .25 * rouge[:, None]) + t * [1.15, .78, .72] * .25 * rouge[:, None]
            c = c * (1 - levres[:, None]) + t * [.90, .60, .55] * levres[:, None]
            for o, rayon in yeux:                 # le bord des paupières, puis l'arc des sourcils
                e = rayon / .0164
                d = np.linalg.norm(x - o, axis=1) / rayon
                c *= 1 - (.62 * np.exp(-((d - 1.03) / .055) ** 2) * (x[:, 0] > o[0]))[:, None] * np.where(x[:, 2] > o[2] - .002, 1, .45)[:, None]
                y, z = (x[:, 1] - o[1]) * np.sign(o[1]) / e, (x[:, 2] - o[2]) / e
                arc = .0230 + .0045 * (1 - ((y - .006) / .020) ** 2)
                k = np.exp(-((z - arc) / (.0042 - .05 * np.clip(y - .008, 0, .02))) ** 2) * np.clip((y + .021) / .006, 0, 1) * np.clip((.027 - y) / .006, 0, 1) * (x[:, 0] > o[0] - .012 * e)
                c = c * (1 - .82 * k[:, None]) + np.array(sourcils) * .82 * k[:, None]
            return c
        self.ajouter(v, w, f, PEAU, teint, arrondi=False)
        self.tete = (len(self.morceaux) - 1, u)
        for c, cote in (("l", "helper-l-eye"), ("r", "helper-r-eye")):
            v, w, f, u = extraire(self.p, self.a.w, self.f, np.isin(np.arange(len(self.f)), self.a.b.groupes[cote]))
            centre = (v.min(0) + v.max(0)) / 2
            self.j[f"oeil_{c}"] = centre
            self.ajouter(v, w, f, OEIL, lambda x: np.tile([.85, .82, .78], (len(x), 1)), arrondi=False)
            self.morceaux[-1] = self.morceaux[-1] + (f"oeil_{c}",)

    def fougere(self, teinte, cote="r", graine=52, face=(-.3, .82, .5)):
        """Une marque de foudre sur l'avant-bras : une fougère, pas un dessin. Chaque branche est une bandelette posée sur la peau, à un
        tiers de millimètre ; elle suit ses poids, donc elle plie avec le bras. face : le côté du bras qui la porte, devant, dehors, haut."""
        from scipy.spatial import cKDTree
        g = np.random.default_rng(graine)
        s = 1 if cote == "r" else -1
        o, e = self.j[f"hand_{cote}"], self.j[f"lowerarm_{cote}"]
        L = np.linalg.norm(e - o)
        d = (e - o) / L
        n0 = np.array(face, float) * [1, s, 1]
        n0 -= d * (n0 @ d)
        n0 /= np.linalg.norm(n0)
        b0 = np.cross(d, n0)
        v, n, w, t, *_ = self.morceaux[self.tete[0]]
        q = v - o
        u, a = q @ d, np.arctan2(q @ b0, q @ n0)
        k = np.flatnonzero((u > -.04) & (u < L + .03) & (np.hypot(q @ b0, q @ n0) < .085))
        rayon = np.median(np.hypot(q @ b0, q @ n0)[k])
        plat = np.stack([u, a * rayon], 1)                     # la peau déroulée : le long du bras, autour du bras
        tr = t[np.isin(t, k).all(1) & (np.ptp(a[t], axis=1) < 1.5)]
        arbre = cKDTree(plat[tr].mean(1))

        def poser(z):
            """Le point exact de la peau sous un point du plan : le triangle qui le contient, et ses trois poids."""
            r_i, r_c, ecart = np.zeros((len(z), 3), int), np.zeros((len(z), 3)), np.full(len(z), -np.inf)
            for i in arbre.query(z, k=16)[1].T:
                p = plat[tr[i]]
                e1, e2, h = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0], z - p[:, 0]
                det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
                det = np.where(np.abs(det) < 1e-12, 1e-12, det)
                b, c = (h[:, 0] * e2[:, 1] - h[:, 1] * e2[:, 0]) / det, (e1[:, 0] * h[:, 1] - e1[:, 1] * h[:, 0]) / det
                q3 = np.stack([1 - b - c, b, c], 1)
                mieux = q3.min(1) > ecart
                r_i[mieux], r_c[mieux], ecart[mieux] = tr[i][mieux], q3[mieux], q3.min(1)[mieux]
            r_c = np.clip(r_c, 0, 1)
            return r_i, r_c / r_c.sum(1, keepdims=True)
        branches = []

        def pousse(x, y, cap, long_, large, niveau):
            """Une branche : elle ondule, s'affine, et lance ses filles des deux côtés, plus longues près du bas."""
            m = max(int(long_ / .0016), 3)
            pas, courbe = long_ / m, g.normal(0, .35)
            p = [(x, y)]
            for i in range(m):                     # la tige file droit vers le coude ; les palmes se courbent vers elle
                cap = .03 + .20 * math.sin(4.2 * i / m) + g.normal(0, .06) if niveau == 0 else cap + courbe / m - .35 * math.sin(cap) / m + g.normal(0, .15)
                x, y = x + pas * math.cos(cap), y + pas * math.sin(cap)
                p.append((x, y))
                f = (i + 1) / m
                ecart = (.0080, .0034, .0020)[min(niveau, 2)]
                if niveau < 3 and int((i + 1) * pas / ecart) > int(i * pas / ecart) and f < .96:
                    forme = (1 - f) ** .72 * min(1, .45 + f * 5) if niveau == 0 else 1 - f
                    cote_ = 1 if int((i + 1) * pas / ecart) % 2 else -1
                    l = (.050, .0150, .0045)[niveau] * forme * g.uniform(.72, 1.15)
                    if l > .0016:
                        pousse(x, y, cap + cote_ * g.uniform(.72, .98), l, large * .56 * (.6 + .4 * forme), niveau + 1)
            branches.append((np.array(p), large))
        pousse(.022, .0, .03, L * .80, .0036, 0)
        V, N, W, T = [], [], [], []
        base = 0
        for p, large in branches:
            tang = np.gradient(p, axis=0)
            tang /= np.linalg.norm(tang, axis=1, keepdims=True) + 1e-12
            lat = np.stack([-tang[:, 1], tang[:, 0]], 1)
            l = large * (1 - .72 * np.linspace(0, 1, len(p)))[:, None] * .5
            z = np.stack([p + lat * l, p - lat * l], 1).reshape(-1, 2)
            i, c = poser(z)
            nn = (n[i] * c[..., None]).sum(1)
            nn /= np.linalg.norm(nn, axis=1, keepdims=True)
            V.append((v[i] * c[..., None]).sum(1) + nn * .00033)
            N.append(nn)
            W.append((w[i] * c[..., None]).sum(1))
            m = np.arange(len(p) - 1)[:, None] * 2 + base
            T.append(np.concatenate([m + [0, 1, 3], m + [0, 3, 2]]))
            base += len(z)
        V, N, W, T = np.concatenate(V), np.concatenate(N), np.concatenate(W), np.concatenate(T)
        x = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
        dos = (x * N[T[:, 0]]).sum(1) < 0
        T[dos] = T[dos][:, ::-1]
        c = np.array(teinte, float) * (1 + .10 * bruit(V * 160)[:, None])
        self.morceaux.append((V, N, W, T, c, np.full(len(V), MARQUE)))

    def _pres(self, cible, u):
        """Force d'une petite cible d'expression en chaque sommet : sert à repérer les lèvres."""
        i, d = self.a.cible(f"expression/units/caucasian/{cible}")
        m = np.zeros(len(self.p))
        m[i] = np.linalg.norm(d, axis=1)
        return np.clip(m[u] / (m.max() + 1e-9) * 1.6 - .5, 0, 1)

    # -- le linge
    def haut(self, couleur, mat=TOILE, manches=1., ample=.016, lisse=34, col=.35, plis=.004, bas=None, graine=0, niveaux=1):
        """Chemise ou tunique. manches : 0 sans, 1 au coude, 2 au poignet. bas : hauteur où elle s'arrête, « taille » sous une ceinture."""
        if bas == "taille":
            bas = self.j["spine_01"][2] + .03 * self.h / 1.7
        tronc = self.zone("spine", "clavicle", "pelvis", "thigh") + self.zone("neck_01")
        g = (tronc > .5) & (self.zone("neck_01") < col) & (self.fc[:, 2] > (bas if bas else self.j["pelvis"][2] - .09 * self.h / 1.7)) & (self.zone("thigh") < .6)
        for c in "rl":
            ha, av = self.zone(f"upperarm_{c}"), self.zone(f"lowerarm_{c}")
            k1, k2 = self.long_de(f"upperarm_{c}", f"lowerarm_{c}", self.fc), self.long_de(f"lowerarm_{c}", f"hand_{c}", self.fc)
            g |= (ha + self.zone(f"clavicle_{c}") > .45) & (k1 < min(manches, 1.)) if manches > 0 else ha > 2
            if manches > 1:
                g |= ((av > .4) | (ha > .4)) & (k2 < manches - 1) & (self.zone(f"hand_{c}") < .5)
        g &= self.corps & (self.zone("head") < .2)
        v, w, f, _ = extraire(self.p, self.a.w, self.f, g)
        taille = self.j["spine_01"][2] + .05 * self.h / 1.7

        def gonfle(x):
            return ample * (1 + .5 * np.clip((np.abs(x[:, 1]) - .2) / .2, 0, 1)) * (1 - .45 * np.exp(-((x[:, 2] - taille) / .035) ** 2))
        Z = np.array([0, 0, 1.])
        droit = [(np.array([0, 0, bas or self.j["pelvis"][2] - .09 * self.h / 1.7]), Z, .03), (self.j["neck_01"] + [0, 0, .016 * self.h / 1.7], np.array([-.42, 0, 1.]), .055)]
        for c in "rl":
            a, b, m = (self.j[f"{n}_{c}"] for n in ("upperarm", "lowerarm", "hand"))
            droit.append((b + (m - b) * (manches - 1), m - b, .05) if manches > 1 else (a + (b - a) * manches, b - a, .05))
        u = self.h / 1.75
        torse = (v[:, 2] > self.j["spine_01"][2] + .06 * u) & (v[:, 2] < self.j["neck_01"][2] - .07 * u) & (np.abs(v[:, 1]) < .21 * u)
        v = self._unir(v, torse & (v[:, 0] > self.j["spine_03"][0] + .02), .045 * u)
        v = lisser(v, f, 20, .6, ~torse)
        self.ajouter(v, w, f, mat, couleur, gonfle, lisse, niveaux, plis, fixe=True, grain=graine, droit=droit)
        return taille

    @staticmethod
    def _unir(v, devant, sigma):
        """Sous une chemise, l'avant du buste est une surface simple : on y garde la courbe, pas le détail."""
        i = np.where(devant)[0]
        pas = .012
        case = np.round(v[i][:, 1:] / pas).astype(int)
        u, inv = np.unique(case, axis=0, return_inverse=True)
        inv = inv.ravel()
        x = np.bincount(inv, v[i, 0]) / np.bincount(inv)
        d2 = ((u[:, None] - u[None]) ** 2).sum(-1) * pas * pas
        w = np.exp(-d2 / (2 * sigma * sigma))
        x = (w @ x) / w.sum(1)
        v = v.copy()
        bord = np.clip((4.6 * sigma - np.abs(v[i, 1])) / sigma, 0, 1)
        v[i, 0] = v[i, 0] * (1 - bord) + x[inv] * bord
        return v

    def jupe(self, couleur, long_, mat=TOILE, ample=1., plis=.012, fente=None, graine=0, haut=.0):
        """Bas de tunique, robe ou pan de manteau, taillé dans la jupe d'aide. long_ : hauteur du bord, en part de la taille."""
        g = np.isin(np.arange(len(self.f)), self.a.b.groupes["helper-skirt"]) & (self.fc[:, 2] > long_ * self.h)
        if fente:
            az = np.degrees(np.arctan2(self.fc[:, 1], self.fc[:, 0]))
            g &= np.abs(az) > fente
        v, w, f, _ = extraire(self.p, self.a.w, self.f, g)
        z0 = v[:, 2].max()
        axe = self.j["pelvis"]
        d = v - axe
        k = np.clip((z0 - v[:, 2]) / (.5 * self.h), 0, 1)[:, None]
        v = v + d * [1, 1, 0] * (.04 + haut + (ample - 1) * k)

        def creux(x):
            az = np.arctan2(x[:, 1] - axe[1], x[:, 0] - axe[0])
            bas_ = np.clip((z0 - x[:, 2]) / (.35 * self.h), 0, 1)
            q = np.sin(az * 9 + 2.2 * np.sin(az * 2 + graine) + graine) + .6 * np.sin(az * 17 + graine * 2.1)
            r = x - axe
            r[:, 2] = 0
            r /= np.linalg.norm(r, axis=1, keepdims=True) + 1e-9
            return x + r * (q * plis * bas_)[:, None]
        self.ajouter(v, w, f, mat, couleur, 0, 2, 2, 0, creux=creux, grain=graine)

    def pantalon(self, couleur, mat=TOILE, ample=.022, bas=.11, plis=.005, graine=3, sous=None):
        """sous : hauteur, en part de la taille, du bord de la tunique qui le couvre ; au-dessus, il n'est pas dessiné."""
        g = self.corps & (self.zone("thigh", "calf", "pelvis", "foot") > .45) & (self.fc[:, 2] > bas * self.h) & (self.fc[:, 2] < ((sous + .01) * self.h if sous else self.j["spine_01"][2] + .03)) & (self.zone("hand", *DOIGTS, "lowerarm") < .1)
        v, w, f, _ = extraire(self.p, self.a.w, self.f, g)
        genou = self.j["calf_r"][2]
        self.ajouter(v, w, f, mat, couleur, lambda x: ample * (.75 + .6 * np.exp(-((x[:, 2] - genou * .75) / (.35 * genou)) ** 2)), 8, 1, plis, grain=graine, droit=[(np.array([0, 0, bas * self.h]), np.array([0, 0, 1.]), .03)])

    def bottes(self, couleur, haut=.2):
        """Deux formes de bottier : la tige suit le mollet, le pied est une forme lisse à semelle plate."""
        u = self.h / 1.75
        for c, s in (("r", 1), ("l", -1)):
            che, mol, ori, bout = self.j[f"foot_{c}"], self.j[f"calf_{c}"], self.j[f"ball_{c}"], self.bouts[f"ball_{c}"]
            ang = math.atan2(ori[1] - che[1], ori[0] - che[0])
            d, t = np.array([math.cos(ang), math.sin(ang), 0]), np.array([-math.sin(ang), math.cos(ang), 0])
            talon, pointe = che - d * .062 * u, bout + d * .018 * u
            talon[2] = pointe[2] = 0
            lon = np.linalg.norm(pointe - talon)
            n, rangs, os_ = 20, [], []
            az = np.arange(n) / n * 2 * np.pi
            # la tige, du haut jusqu'à la cheville
            for k in np.linspace(0, 1, 9):
                z = haut * self.h * (1 - k) + .05 * u * k
                e = np.clip((z - che[2]) / (mol[2] - che[2]), 0, 1)
                o = che + (mol - che) * e
                r = np.interp(z, [.05 * u, .11 * u, .20 * u, .34 * u], [.050 * u, .050 * u, .062 * u, .070 * u]) + .004 * math.sin(k * 26)
                rangs.append(np.stack([o[0] + d[0] * np.cos(az) * r * 1.06 + t[0] * np.sin(az) * r, o[1] + d[1] * np.cos(az) * r * 1.06 + t[1] * np.sin(az) * r, np.full(n, z)], 1))
                os_.append({f"calf_{c}": min(1, max(0, (z - .07 * u) / (.07 * u))), f"foot_{c}": 1 - min(1, max(0, (z - .07 * u) / (.07 * u)))})
            self._tube(rangs, os_, couleur)
            rangs, os_ = [], []
            # le pied, du talon à la pointe : section plate dessous, ronde dessus
            for k in np.r_[0, .03, .09, .18, .30, .42, .55, .68, .80, .90, .96, 1]:
                o = talon + (pointe - talon) * k
                la = np.interp(k, [0, .05, .2, .42, .68, .85, .96, 1], [.012, .030, .037, .036, .049, .044, .026, .008]) * u
                hh = np.interp(k, [0, .05, .2, .34, .5, .68, .85, .96, 1], [.030, .075, .095, .100, .078, .058, .046, .034, .016]) * u
                dev = np.interp(k, [0, .4, .7, 1], [0, .002, .006, .004]) * u * s
                co, si = np.cos(az), np.sin(az)
                z = np.where(si > 0, .018 * u + np.abs(si) ** .8 * (hh - .018 * u), .018 * u * (1 + np.maximum(si * 3, -1)))
                x = np.sign(co) * np.abs(co) ** .8 * la + dev
                rangs.append(np.stack([o[0] + t[0] * x, o[1] + t[1] * x, z], 1))
                q = np.clip((k - .62) / .12, 0, 1)
                os_.append({f"foot_{c}": 1 - q, f"ball_{c}": q})
            self._tube(rangs, os_, couleur, bouts=True)

    def _tube(self, rangs, os_, couleur, mat=CUIR, bouts=False):
        n = len(rangs[0])
        v = np.concatenate(rangs)
        w = np.zeros((len(v), len(OS)))
        for k, q in enumerate(os_):
            for o, x in q.items():
                w[k * n:(k + 1) * n, OS.index(o)] = x
        f = np.array([[k * n + i, (k + 1) * n + i, (k + 1) * n + (i + 1) % n, k * n + (i + 1) % n] for k in range(len(rangs) - 1) for i in range(n)])
        t = triangles(f)
        c = v.reshape(-1, n, 3).mean((0, 1))
        no = normales(v, t)
        if ((v - c) * no).sum() < 0:
            t, no = t[:, ::-1], -no
        self.morceaux.append((v, no, w, t, np.tile(np.array(couleur, float), (len(v), 1)), np.full(len(v), mat)))

    def ceinture(self, couleur, z, large=.045, ample=.03, mat=CUIR):
        g = self.corps & (np.abs(self.fc[:, 2] - z) < large) & (self.zone("spine", "pelvis", "thigh") > .6) & (self.zone("lowerarm", "hand", *DOIGTS, "upperarm") < .1)
        v, w, f, _ = extraire(self.p, self.a.w, self.f, g)
        Z = np.array([0, 0, 1.])
        w = np.zeros_like(w)                  # un cuir ne se tord pas avec la taille : il suit le bassin et le bas du dos, d'un bloc
        w[:, OS.index("pelvis")], w[:, OS.index("spine_01")] = .5, .5
        self.ajouter(v, w, f, mat, couleur, ample + .003, 6, 1, 0, droit=[(np.array([0, 0, z - large]), Z, .07), (np.array([0, 0, z + large]), Z, .07)])

    def tablier(self, couleur, long_, z):
        """Un pan devant, noué à la taille."""
        az = np.degrees(np.arctan2(self.fc[:, 1], self.fc[:, 0]))
        g = np.isin(np.arange(len(self.f)), self.a.b.groupes["helper-skirt"]) & (self.fc[:, 2] > long_ * self.h) & (np.abs(az) < 52)
        v, w, f, _ = extraire(self.p, self.a.w, self.f, g)
        axe = self.j["pelvis"]
        v = axe + (v - axe) * [1.10, 1.04, 1] + [.018, 0, 0]
        self.ajouter(v, w, f, TOILE, couleur, 0, 3, 2, .003, grain=11)

    def echarpe(self, couleur):
        """Deux tours de laine autour du cou."""
        u = self.h / 1.7
        cou, t = self.j["neck_01"], self.j["head"]
        for k in range(2):
            c = cou + (t - cou) * (.34 + .34 * k) + [.012 * u, 0, -.004]
            az = np.arange(28) / 28 * 2 * np.pi
            R, e = (.082 - .010 * k) * u, (.030 - .003 * k) * u
            rangs = [np.stack([c[0] + np.cos(az) * (R + e * math.cos(b)) * 1.05, c[1] + np.sin(az) * (R + e * math.cos(b)), c[2] + e * math.sin(b) * 1.2 - .022 * u * np.cos(az) * (1 - .4 * k) + .005 * np.sin(az * 5 + k + b)], 1) for b in np.linspace(0, 2 * np.pi, 11)]
            self._tube(rangs, [{"spine_03": .45 - .3 * k, "neck_01": .55, "head": .3 * k}] * 11, couleur, LAINE)

    def cheveux(self, couleur, genre="courts", ample=.019, graine=0):
        """courts : calotte ; longs : la chevelure d'aide ; foulard et bonnet : la même calotte, lissée."""
        t = self.j["head"]
        haut = self.p[:NB_CORPS, 2].max()
        u = self.h / 1.7 * (1 if self.h > 1.3 else 1.25)
        c = self.fc - [t[0] + .0 * u, 0, haut - .105 * u]
        if genre == "longs":
            self.cheveux(couleur, "courts", .016, graine)
            g = np.isin(np.arange(len(self.f)), self.a.b.groupes["helper-hair"])
            g &= self.fc[:, 2] > self.j["neck_01"][2] - .015 * u
            g &= ~((self.fc[:, 0] > t[0] + .035 * u) & (np.abs(self.fc[:, 1]) < .068 * u) & (c[:, 2] < .05 * u))
            v, w, f, _ = extraire(self.p, self.a.w, self.f, g)
            self.ajouter(v, w, f, CHEVEU, couleur, .002, 0, 3, .006, grain=graine)
            return
        front = {"courts": .052, "bonnet": .040, "foulard": .035, "capuche": .03}[genre]
        bas = {"courts": -.055, "bonnet": -.005, "foulard": -.10, "capuche": -.13}[genre]
        pente = (c[:, 0] + .02 * u) / (.10 * u)                       # 1 devant, -1 derrière
        if genre == "courts":                                          # la ligne descend sur les tempes, jusque devant l'oreille
            q = np.clip((np.abs(c[:, 1]) / u - .046) / .018, 0, 1)
            front = front - .062 * q * q * (3 - 2 * q)
        g = self.corps & (self.zone("head", "neck_01") > .5) & (c[:, 2] > u * np.where(pente > .15, front, bas + (front - bas) * np.clip((pente + .12) / .42, 0, 1)))
        v, w, f, _ = extraire(self.p, self.a.w, self.f, g)
        mat = {"courts": CHEVEU, "bonnet": LAINE, "foulard": TOILE, "capuche": LAINE}[genre]
        self.ajouter(v, w, f, mat, couleur, ample * (1 if genre == "courts" else 1.3), 4 if genre == "courts" else 8, 2, .007 if genre == "courts" else .004, grain=graine)

    def fini(self):
        """Assemble : positions, normales, quatre os par sommet, couleurs, matières, triangles."""
        noms = OS + ["oeil_l", "oeil_r"]
        P, N, I, W, C, M, T, n = [], [], [], [], [], [], [], 0
        self.depart = []
        for m in self.morceaux:
            v, no, w, t, c, mat = m[:6]
            self.depart.append(n)
            if len(m) > 6:
                i4 = np.tile([noms.index(m[6]), 0, 0, 0], (len(v), 1))
                w4 = np.tile([1., 0, 0, 0], (len(v), 1))
            else:
                i4 = np.argsort(-w, 1)[:, :4]
                w4 = np.take_along_axis(w, i4, 1)
                w4 = w4 / np.maximum(w4.sum(1, keepdims=True), 1e-9)
            P.append(v), N.append(no), I.append(i4), W.append(w4), C.append(c), M.append(mat), T.append(t + n)
            n += len(v)
        return dict(v=np.concatenate(P).astype(np.float32), n=np.concatenate(N).astype(np.float32), i=np.concatenate(I).astype(np.uint8), w=np.concatenate(W).astype(np.float32),
                    c=np.clip(np.concatenate(C), 0, 1).astype(np.float32), m=np.concatenate(M).astype(np.uint8), t=np.concatenate(T).astype(np.uint32), j={k: self.j[k] for k in noms})
