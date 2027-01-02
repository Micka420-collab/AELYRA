# SPDX-License-Identifier: GPL-3.0-or-later
"""Ce que les monuments d'Ostrelle ont en commun : l'os soudé, la patine, et un vocabulaire de pierre, de bois et de laiton.

Le kit donne les maisons ; ici, on trouve ce qui sert aux grandes pièces. Trois outils surtout :

- `Os` et `ossature` : des os balayés le long de courbes, soudés entre eux sans couture, avec leurs gorges et leurs anneaux ;
- `finir` : la dernière main (matières rabattues, creux assombris, teintes nuancées, mousse), appelée une fois par pièce ;
- les ornements qui signent la ville : la queue enroulée (`volute`), la vague qui s'arrête (`vagues`), l'anneau inégal (`anneau`).
"""
from __future__ import annotations

import math

import bpy  # noqa: F401 : mathutils, dont `Forge.prisme` a besoin, n'existe qu'une fois bpy chargé
import numpy as np

from ..commun import kit
from ..commun.forge import TAU, Forge, arc, bezier, lineaire, lisser, unitaire
from ..commun.kit import CARRE, CHANFREIN, FACADE, OSTRELLE, etoile
from ..commun.matieres import MATIERES

S = OSTRELLE
BLEU = "#9FB0C4"          # la pierre bleue des soubassements
NUIT = "#7F90A6"          # la même, plus sombre, pour les strates en retrait
IVOIRE = "#FFFFFF"
BRONZE = "#8A6A4C"        # laiton assombri : cloches, battants, chapeaux de lanterne
VERT = "#7FA694"          # laiton verdi
OS, OS_TEINTE, OS_FIL = "carapace", "#FFFFFF", 48.0 / 5.0      # l'ivoire du Titan : la même matière que sa carapace, dix fois plus serrée, le fil en long


OS_ANNEAUX = True          # les saisons font le tour de l'os : en long, la même texture se lisait comme du bois


# ================================================================================================ l'os
class Os:
    """Un os élancé : une section balayée le long d'une courbe, avec sa torsion, ses deux gorges et ses anneaux de croissance.

    `a` et `b` : demi-largeur et demi-épaisseur en chaque point ; `angle` : torsion en degrés, mesurée depuis `cap`.
    `gorge` : profondeur du sillon qui court sur les plats, en part de l'épaisseur. `vif` : 1 = ellipse, au-delà la section
    s'amincit aux deux bords, comme une lame. `anneaux` : relief des anneaux de croissance, en mètres. `stries` : relief des
    cannelures qui naissent et meurent le long du fil, en part du rayon. `noeuds` : [(t, relief, longueur)], les bourrelets."""

    def __init__(self, points, a, b=None, angle=0.0, cap=(1.0, 0, 0), gorge=0.0, vif=1.0, anneaux=0.0, n=160, stries=0.0, noeuds=()):
        from scipy.spatial import cKDTree
        p = np.asarray(points, float)
        m = len(p)
        a = np.broadcast_to(np.asarray(a, float), m)
        b = a * 0.7 if b is None else np.broadcast_to(np.asarray(b, float), m)
        g = np.broadcast_to(np.asarray(angle, float), m)
        c = lisser(p, n)
        # Où tombent les points donnés sur la courbe lissée : c'est là que les rayons sont ceux qu'on a demandés.
        ou = [0]
        for q in p[1:-1]:
            k = ou[-1] + int(np.argmin(np.linalg.norm(c[ou[-1]:] - q, axis=1)))
            ou.append(min(max(k, ou[-1] + 1), n - 2))
        ou.append(n - 1)
        inter = lambda q: np.interp(np.arange(n), ou, q)
        self.s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
        self.c, self.a, self.b, self.gorge, self.vif, self.anneaux = c, inter(a), inter(b), gorge, vif, anneaux
        self.stries, self.noeuds, self.graine = stries, noeuds, int(abs(float(p[0].sum())) * 997) % 9973
        d = np.empty_like(c)
        d[1:-1], d[0], d[-1] = c[2:] - c[:-2], c[1] - c[0], c[-1] - c[-2]
        self.t = unitaire(d)
        # Repère transporté le long de la courbe, puis tourné de l'angle voulu : la torsion est celle qu'on demande, rien de plus.
        v, us = np.asarray(cap, float), []
        for k in range(n):
            v = unitaire(v - self.t[k] * np.dot(v, self.t[k]))
            us.append(v)
        u = np.array(us)
        w = np.cross(self.t, u)
        ang = np.radians(inter(g))[:, None]
        self.u, self.v = u * np.cos(ang) + w * np.sin(ang), w * np.cos(ang) - u * np.sin(ang)
        self.arbre = cKDTree(c)

    def _onde(self, s):
        return self.anneaux * (np.sin(s * 2.6 + 0.8 * np.sin(s * 0.83)) + 0.5 * np.sin(s * 6.1 + 2.0))

    def _cannelures(self, s, f):
        """Des sillons et des arêtes qui courent dans le fil, dérivent un peu, et s'effacent : ce qui fait lire un os, pas un tuyau."""
        r = np.random.default_rng(self.graine)
        out = np.zeros((len(s), len(f)))
        fin = min(1.0, max(0.62, 20 / len(f)))            # plus il y a de côtés, plus les sillons peuvent être étroits
        for k in range(15):
            f0, derive, l = r.uniform(0, TAU), r.uniform(-0.07, 0.07), r.uniform(0.24, 0.42) * fin
            s0, ls = r.uniform(0, self.s[-1]), r.uniform(0.10, 0.30) * self.s[-1]
            d = (f[None] - f0 - derive * (s[:, None] - s0) + math.pi) % TAU - math.pi
            out += (0.75 if k % 3 == 0 else -1.0) * np.exp(-(d / l) ** 2 - ((s[:, None] - s0) / ls) ** 2)
        return out

    def rayon(self, i, d):
        """Du centre à la peau, au point i de la courbe, dans la direction `d` (ramenée dans la section)."""
        f = np.linspace(0, TAU, 181)
        x, y = np.cos(f), np.sin(f)
        q = np.stack([self.a[i] * x, self.b[i] * np.sign(y) * np.abs(y) ** self.vif], 1)
        v = np.array([np.dot(d, self.u[i]), np.dot(d, self.v[i])])
        return float(np.linalg.norm(q[int(np.argmax(unitaire(q) @ unitaire(v)))]))

    def distance(self, p):
        """Distance approchée à l'os, négative dedans : une ellipse suffit, la gorge et les anneaux n'y comptent pas."""
        i = self.arbre.query(p)[1]
        d = p - self.c[i]
        u, v, w = np.sum(d * self.u[i], 1), np.sum(d * self.v[i], 1), np.sum(d * self.t[i], 1)
        a, b = self.a[i], self.b[i]
        k0, k1 = np.hypot(u / a, v / b), np.hypot(u / a ** 2, v / b ** 2)
        e = np.where(k0 < 1e-6, -np.minimum(a, b), k0 * (k0 - 1) / np.maximum(k1, 1e-9))
        bout = np.where(i == 0, -w, np.where(i == len(self.c) - 1, w, -1e9))
        return np.where(bout > 0, np.hypot(np.maximum(e, 0), bout), e)

    def peau(self, nl, nt, serre=None):
        """La surface : anneaux P[nl+1, nt, 3] et UV en mètres, le fil le long de U. `nl` : nombre d'anneaux, ou la liste de leurs places
        entre 0 et 1. `serre` : fonction t -> t, pour serrer les anneaux."""
        t = np.asarray(nl, float) if np.ndim(nl) else np.linspace(0, 1, nl + 1)
        t = t if serre is None else serre(t)
        s = t * self.s[-1]
        q = lambda x: np.stack([np.interp(s, self.s, x[:, k]) for k in range(3)], 1) if x.ndim == 2 else np.interp(s, self.s, x)
        c, u, v, a, b = q(self.c), unitaire(q(self.u)), unitaire(q(self.v)), q(self.a), q(self.b)
        f = np.arange(nt) / nt * TAU
        x, y = np.cos(f), np.sin(f)
        y = np.sign(y) * np.abs(y) ** self.vif * (1 - self.gorge * np.exp(-(x / 0.40) ** 2))
        r = 1 + (self._onde(s) / np.maximum(a, 0.2) if self.anneaux else 0 * s)
        for ou, relief, large in self.noeuds:          # pente douce dessous, ressaut dessus : une corne qui a poussé par saisons
            q = (s - ou * self.s[-1]) / large
            r = r + relief * np.exp(-np.where(q < 0, q, q / 0.42) ** 2)
        r = r[:, None] * (1 + self.stries * self._cannelures(s, f)) if self.stries else np.repeat(r[:, None], nt, 1)
        P = c[:, None] + u[:, None] * (x[None] * a[:, None] * r)[..., None] + v[:, None] * (y[None] * b[:, None] * r)[..., None]
        tour = np.concatenate([[0], np.cumsum(np.hypot(np.diff(np.append(x, x[0])), np.diff(np.append(y, y[0]))))])
        UV = np.stack(np.broadcast_arrays(s[:, None], tour[None] * float(np.mean((a + b) / 2))), -1)
        # La patine : l'ivoire reste clair sur les arêtes et se tanne au fond des sillons et sous les bourrelets.
        creux = 0.55 * self.gorge * np.exp(-(x[None] / 0.32) ** 2) + np.zeros((len(s), nt))
        if self.stries:
            creux = creux + 0.62 * np.clip(-self._cannelures(s, f), 0, 1.2)
        for ou, relief, large in self.noeuds:
            q = (s - ou * self.s[-1]) / large
            creux = creux + 0.55 * np.exp(-((q - 0.55) / 0.30) ** 2)[:, None]
        if nt >= 10:
            # Le fil : des fibres plus sombres, qui vont et viennent, et des saisons plus ou moins marquées d'un anneau à l'autre.
            h = np.random.default_rng(self.graine + 5)
            ph = h.uniform(0, TAU, (2, nt))
            creux = creux + 0.12 * h.uniform(0, 1, nt)[None] * (0.5 + 0.5 * np.sin(s[:, None] * 0.55 + ph[0]) * np.cos(s[:, None] * 0.23 + ph[1]))
            creux = creux + 0.08 * h.uniform(0, 1, len(s))[:, None] ** 2
        self.creux = np.clip(creux, 0, 1)
        return P, UV


def fondre(a, b, k):
    """Réunion douce de deux distances."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def ossature(f: Forge, os_, finesse, k=0.7, garde=None, teinte=None, matiere=OS, serre=None, sol=None):
    """Plusieurs os soudés. Chacun garde son maillage, propre et couché dans le fil ; là où deux os se touchent, les sommets glissent
    sur leur surface commune et la soudure s'arrondit. Les faces avalées par un autre os disparaissent.
    `finesse` : [(anneaux, côtés)] par os. `garde(P)` : faux là où la maçonnerie cache la face. `sol` : hauteur où couper l'os."""
    f.matiere(matiere, teinte or OS_TEINTE)
    for j, (o, (nl, nt)) in enumerate(zip(os_, finesse)):
        P, UV = o.peau(nl, nt, serre)
        if OS_ANNEAUX:
            # Les saisons font le tour de l'os, comme sur une corne : la carte tourne d'un quart, et se replie en miroir pour cacher sa couture.
            demi = UV[:, -1:, 1] / 2
            UV = np.stack([(demi - np.abs(UV[..., 1] - demi)) * OS_FIL * 0.8, UV[..., 0] * OS_FIL * 0.75], -1) + (j * 0.37, j * 0.61)
        else:
            UV = UV * (OS_FIL, OS_FIL * 1.6) + (j * 0.37, j * 0.61)
        forme = P.shape
        autres = [q for i, q in enumerate(os_) if i != j]
        avale = np.zeros(forme[:2], bool)
        if autres and k > 0:
            def champ(p):
                e = o.distance(p)
                for q in autres:
                    e = fondre(e, q.distance(p), k)
                return e
            x = P.reshape(-1, 3)
            d = np.min([q.distance(x) for q in autres], 0)
            avale = (d < -0.34 * k).reshape(forme[:2])
            pres = np.nonzero((d < k) & (d > -0.34 * k))[0]
            if len(pres):
                y, moi = x[pres].copy(), o.distance(x[pres])
                for _ in range(3):
                    g = np.stack([(champ(y + e) - champ(y - e)) / 0.06 for e in np.eye(3) * 0.03], 1)
                    # On vise la surface commune, décalée comme l'était le sommet : gorge et anneaux survivent à la soudure.
                    y = y - g * np.clip((champ(y) - moi) / np.maximum(0.25, np.sum(g * g, 1)), -k, k)[:, None]
                poids = np.clip(np.minimum(1 - d[pres] / k, 1 + d[pres] / (0.34 * k)), 0, 1)
                poids = (poids * poids * (3 - 2 * poids))[:, None]
                x = x.copy()
                x[pres] = x[pres] * (1 - poids) + y * poids
                P = x.reshape(forme)
        if sol is not None:
            P[..., 2] = np.maximum(P[..., 2], sol)
        suiv = np.roll(P, -1, axis=1)
        # Normales lissées : moyenne des faces voisines, pondérée par leur aire.
        A, B, C, D = P[:-1], suiv[:-1], suiv[1:], P[1:]
        nf = np.cross(C - A, D - B)
        N = np.zeros(forme)
        for bloc, (di, dj) in ((nf, (0, 0)), (nf, (0, 1)), (nf, (1, 1)), (nf, (1, 0))):
            np.add.at(N, (np.arange(forme[0] - 1)[:, None] + di, (np.arange(forme[1])[None] + dj) % forme[1]), bloc)
        N = unitaire(N)
        Ns, av = np.roll(N, -1, axis=1), np.roll(avale, -1, axis=1)
        Q = np.stack([A, B, C, D], 2).reshape(-1, 4, 3)
        NN = np.stack([N[:-1], Ns[:-1], Ns[1:], N[1:]], 2).reshape(-1, 4, 3)
        c = np.append(o.creux, o.creux[:, :1], axis=1)[..., None]
        c = f._teinte * (1 - c * (1 - np.array([0.66, 0.53, 0.38])))
        K = np.stack([c[:-1, :-1], c[:-1, 1:], c[1:, 1:], c[1:, :-1]], 2).reshape(-1, 4, 3)
        T = np.stack([UV[:-1, :-1], UV[:-1, 1:], UV[1:, 1:], UV[1:, :-1]], 2).reshape(-1, 4, 2)
        ok = ~(avale[:-1] & av[:-1] & av[1:] & avale[1:]).reshape(-1)
        ok &= np.linalg.norm(nf.reshape(-1, 3), axis=1) > 1e-7
        if garde is not None:
            ok &= garde(Q.mean(1))
        f.poser(Q[ok], NN[ok], T[ok], teinte=K[ok])
        # Le bout, s'il n'est ni pointu ni caché.
        for i, sens in ((0, -1), (-1, 1)):
            r = P[i]
            if np.linalg.norm(r - r.mean(0), axis=1).max() > 0.04 and not avale[i].all() and (garde is None or garde(r.mean(0)[None])[0]) and (sol is None or r[:, 2].max() > sol + 0.02):
                r = r if sens > 0 else r[::-1]
                f.polygone(r)


# ================================================================================================ la patine
def _bruit(p, echelle, graine=0):
    """Un bruit doux entre -1 et 1, sans table : quelques ondes de directions et de phases fixes."""
    r = np.random.default_rng(7000 + graine)
    out = np.zeros(p.shape[:-1])
    for k in range(7):
        d = unitaire(r.normal(size=3)) * r.uniform(0.7, 1.9) / echelle
        out += np.sin(p @ d * TAU + r.uniform(0, TAU) + 1.3 * np.sin(p @ (d[[1, 2, 0]] * 0.6) * TAU))
    return np.clip(out / 3.6, -1, 1)


SANS_OMBRE = {"verre_chaud", "ambre", "jade", "seve", "enseignes", "eau"}
PIERRES = {"calcaire_taille", "calcaire_lisse", "crepi", "dalle", "pave"}
SANS_MOUSSE = SANS_OMBRE | {"laiton", "cuivre_patine", "toile", "feuillage", "verre_froid", "fer_noir", "corde"}


# Au loin, quatre matières suffisent : la pierre, la tuile, le verre éclairé, les enseignes. Les autres s'y rabattent ; la teinte est le
# rapport des couleurs moyennes, mesuré sur les textures, pour que rien ne change de ton au passage d'un niveau à l'autre.
LOIN = {"calcaire_taille": ("calcaire_lisse", "#F6F3EA"), "bois_sombre": ("calcaire_lisse", "#684532"), "laiton": ("calcaire_lisse", "#DFB160"),
        "dalle": ("calcaire_lisse", "#EDECE9"), "pave": ("calcaire_lisse", "#CECBD0"), "carapace": ("calcaire_lisse", "#DEDBD3"),
        "corne": ("calcaire_lisse", "#ABA08F"), "bois_clair": ("calcaire_lisse", "#AE8F75"), "fer_noir": ("calcaire_lisse", "#383A49"),
        "crepi": "calcaire_lisse", "cuivre_patine": ("calcaire_lisse", "#76BEC3"), "tuile": "tuile_rang", "ambre": ("verre_chaud", "#FFD38A"),
        "verre_froid": "verre_chaud", "eau": ("calcaire_lisse", "#4E8A8C"), "feuillage": ("calcaire_lisse", "#436B5E")}


# Ces matières ont un haut et un bas : les assises sont couchées, les coulures descendent.
A_PLOMB = {"calcaire_taille", "cuivre_patine", "crepi", "tuile_rang"}


def redresser(f: Forge):
    """Remet d'aplomb la pierre de taille et le cuivre : une boîte plus haute que large, l'intrados d'un arc ou un tube qui monte
    portent leur U debout, et la maçonnerie s'y lit couchée sur le côté. On tourne d'un quart, par lot entier : les assises restent
    continues d'une face à la suivante. C'est une rotation et non un échange : le relief garde son sens."""
    for i, (p, n, uv, c, m) in enumerate(f.lots):
        if f.noms[m] not in A_PLOMB:
            continue
        a, b = p[:, 1] - p[:, 0], p[:, -1] - p[:, 0]
        nn = np.cross(a, b)
        l = np.linalg.norm(nn, axis=1)
        aa, ab, bb = (a * a).sum(1), (a * b).sum(1), (b * b).sum(1)
        det = aa * bb - ab * ab
        # Le poids d'une face : sa surface, et sa pente. À plat, il n'y a ni haut ni bas.
        ok = (l > 1e-9) & (det > 1e-14)
        poids = np.where(ok, l * (0.5 if p.shape[1] == 3 else 1.0), 0.0)
        nz = np.where(ok, nn[:, 2] / np.maximum(l, 1e-12), 1.0)
        poids = poids * np.sqrt(np.clip(1 - nz * nz, 0, 1)) * (np.abs(nz) < 0.92)
        det = np.where(ok, det, 1.0)
        x, y = (bb * a[:, 2] - ab * b[:, 2]) / det, (aa * b[:, 2] - ab * a[:, 2]) / det
        monte = x[:, None] * (uv[:, 1] - uv[:, 0]) + y[:, None] * (uv[:, -1] - uv[:, 0])      # ce que U et V gagnent en montant
        du, dv = (np.abs(monte) * poids[:, None]).sum(0)
        if du > 1.15 * dv and du > 0:
            s = 1.0 if (monte[:, 0] * poids).sum() > 0 else -1.0
            f.lots[i] = (p, n, np.stack([-s * uv[..., 1], s * uv[..., 0]], -1), c, m)


def fusionner(f: Forge):
    """Réunit les lots de même matière et de même nombre de côtés : des milliers de petits tableaux deviennent quelques grands."""
    groupes = {}
    for p, n, uv, c, m in f.lots:
        groupes.setdefault((m, p.shape[1]), []).append((p, n, uv, c))
    f.lots = [(*(np.concatenate([l[i] for l in g]) for i in range(4)), m) for (m, _), g in groupes.items()]


def finir(f: Forge, table=None, mousse=0.0, ombre=1.0, sol=True, variation=0.07, humide=1.6, garder=(), loin=1.0, lueur=1.0, passage=None):
    """La dernière main : matières rabattues, creux assombris, teintes nuancées, mousse au pied et dans les angles.
    Aux niveaux 2 et 3, les matières se rabattent sur quatre (`LOIN`), sauf celles qu'on veut `garder`.
    `loin` et `lueur` assombrissent la pierre et le verre éclairé : les moulures, les barreaux et les rayonnages qui ont disparu
    faisaient de l'ombre, et le ton ne doit pas sauter au changement de niveau.
    `passage(x, y, z)` : de 0 à 1, combien on marche là. La mousse recule sous les pas ; sur le plat, elle ne fait que des taches
    (dans la matière, 0,15 suffit pour qu'elle commence à couvrir une dalle, 0,30 la couvre toute).

    Les creux se lisent dans une grille d'occupation floutée à trois échelles : là où la matière est plus dense qu'un simple mur,
    la lumière du ciel entre moins. C'est rapide, sans tirage au hasard, et cela suit la pièce à tous les niveaux de détail."""
    from scipy.ndimage import gaussian_filter, map_coordinates
    redresser(f)
    fusionner(f)
    if table:
        rabattre(f, table)
    if loin != 1.0:
        for i, (p, nn, uv, c, m) in enumerate(f.lots):
            if f.noms[m] in PIERRES:
                f.lots[i] = (p, nn, uv, c * (loin, loin, loin, 1.0), m)
    if f.detail >= 2:
        rabattre(f, {k: v for k, v in LOIN.items() if k not in garder})
    elif f.detail == 1 and "tuile_rang" in f.noms:
        rabattre(f, {"tuile": "tuile_rang"})
    if f.detail >= 3:
        ombre *= 0.7
    tri = np.concatenate([l[0][:, [0, j, j + 1]] for l in f.lots for j in range(1, l[0].shape[1] - 1)])
    mini, maxi = tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0)
    h = max(0.22, float((maxi - mini).max()) / 170)
    marge = 14
    orig = mini - marge * h
    dim = np.ceil((maxi - mini) / h).astype(int) + 2 * marge + 1
    aire = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    n = np.clip(np.ceil(aire / (h * h * 0.45)), 1, 4000).astype(int)
    qui = np.repeat(np.arange(len(tri)), n)
    k = np.arange(len(qui))
    u, v = (0.5 + k * 0.7548776662466927) % 1, (0.5 + k * 0.5698402909980532) % 1
    pli = u + v > 1
    u, v = np.where(pli, 1 - u, u), np.where(pli, 1 - v, v)
    q = tri[qui, 0] + (tri[qui, 1] - tri[qui, 0]) * u[:, None] + (tri[qui, 2] - tri[qui, 0]) * v[:, None]
    O = np.zeros(dim, np.float32)
    O[tuple(np.floor((q - orig) / h).astype(int).T)] = 1
    if sol:
        k0 = int(np.floor((0.0 - orig[2]) / h))
        if 0 <= k0 < dim[2]:
            O[:, :, k0] = 1
    flous = []
    for s in (0.55, 1.5, 3.4):
        sg = max(s, 1.3 * h)
        flous.append((sg, gaussian_filter(O, sg / h, mode="nearest", truncate=2.6), h / (math.sqrt(TAU) * sg) * math.exp(-0.5)))
    for i, (p, nn, uv, c, m) in enumerate(f.lots):
        nom = f.noms[m]
        c = c.copy()
        if nom == "tuile_rang":
            c[..., :3] *= 0.80          # de près, les écailles se font de l'ombre ; une surface lisse doit partir plus sombre
        x = p.reshape(-1, 3)
        noir = np.zeros(len(x))
        for (s, g, plan), poids in zip(flous, (0.30, 0.42, 0.28)):
            y = (x + nn.reshape(-1, 3) * s - orig) / h - 0.5
            noir += poids * np.clip(map_coordinates(g, y.T, order=1, mode="nearest") / plan - 1.15, 0, 2.2) / 2.2
        noir = noir.reshape(p.shape[:2])
        if nom in ("verre_chaud", "ambre"):
            c[..., :3] *= lueur
        if nom not in SANS_OMBRE:
            c[..., :3] *= np.clip(1 - 0.95 * ombre * noir, 0.30, 1)[..., None]
            if variation:
                a, b = _bruit(p, 5.0, 1), _bruit(p, 1.7, 2)
                c[..., :3] *= 1 + variation * (0.7 * a + 0.5 * b)[..., None]
                c[..., 0] *= 1 + 0.03 * a
                c[..., 2] *= 1 - 0.03 * a
        if mousse and nom not in SANS_MOUSSE:
            pied = np.exp(-np.maximum(0, p[..., 2]) / humide)
            nord = 0.5 + 0.5 * np.clip(nn @ np.array([-0.5, 0.75, 0.3]), -1, 1)
            v = mousse * (0.55 * pied + 0.55 * noir + 0.25 * nord) * (0.75 + 0.6 * _bruit(p, 2.4, 3))
            plat = np.clip((nn[..., 2] - 0.86) / 0.07, 0, 1)
            v = v * (1 - plat) + plat * np.minimum(0.62 * v, 0.09 + 0.20 * np.clip(noir + 0.5 * _bruit(p, 1.3, 4), 0, 1))
            if passage is not None:
                v = v * (1 - 0.92 * np.clip(passage(p[..., 0], p[..., 1], p[..., 2]), 0, 1))
            c[..., 3] = np.clip(c[..., 3] + v, 0, 1)
        c[..., :3] = np.clip(c[..., :3], 0, 1)
        f.lots[i] = (p, nn, uv, c, m)
    return coudre(f)


def coudre(f: Forge):
    """Refait en triangles les faces dont deux coins tombent au même point une fois le maillage soudé (0,2 mm, comme `Forge.tableaux`).
    Une seule de ces faces, et Blender tourne sans fin en posant les normales : l'exportation ne rend jamais la main.
    Au passage, une normale nulle prend celle de sa face."""
    lots = []
    for p, n, uv, c, m in f.lots:
        k = p.shape[1]
        cle = np.round(p * 5000).astype(np.int64)
        i, j = np.triu_indices(k, 1)
        double = (cle[:, i] == cle[:, j]).all(-1).any(1)
        if double.any():
            t = np.array([(0, a, a + 1) for a in range(1, k - 1)])
            q = cle[double][:, t].reshape(-1, 3, 3)
            bon = ~np.logical_or.reduce([(q[:, a] == q[:, b]).all(1) for a, b in ((0, 1), (1, 2), (0, 2))])
            if bon.any():
                lots.append((*(x[double][:, t].reshape(-1, 3, x.shape[-1])[bon] for x in (p, n, uv, c)), m))
            p, n, uv, c = (x[~double] for x in (p, n, uv, c))
        if len(p):
            lots.append((p, n, uv, c, m))
    f.lots = []
    for p, n, uv, c, m in lots:
        vide = np.linalg.norm(n, axis=-1) < 0.5
        if vide.any():
            q = np.roll(p, -1, axis=1) - p[:, :1]
            g = unitaire(np.cross(p - p[:, :1], q).sum(1))
            n = np.where(vide[..., None], np.broadcast_to(g[:, None], n.shape), n)
        f.lots.append((p, n, uv, c, m))
    # Deux faces au même endroit, tournées du même côté : une de trop.
    vues = set()
    for i, (p, n, uv, c, m) in enumerate(f.lots):
        cle = np.sort(np.ascontiguousarray(np.round(p * 5000).astype(np.int64)).view([("", np.int64)] * 3)[..., 0], axis=1)
        sens = np.round(unitaire(n.sum(1))).astype(np.int64)
        neuf = np.ones(len(p), bool)
        for j, q in enumerate(zip(map(bytes, cle), map(bytes, sens))):
            neuf[j] = q not in vues
            vues.add(q)
        if not neuf.all():
            f.lots[i] = (p[neuf], n[neuf], uv[neuf], c[neuf], m)
    f.lots = [l for l in f.lots if len(l[0])]
    return f


def rabattre(f: Forge, table: dict):
    """Remplace des matières par d'autres : {"fer_noir": ("laiton", "#4A4440")}. Les UV gardent leur taille en mètres."""
    lots = []
    for p, n, uv, c, m in f.lots:
        nom = f.noms[m]
        if nom in table:
            autre, t = table[nom] if isinstance(table[nom], tuple) else (table[nom], None)
            k = np.ones(3) if t is None else lineaire(t)
            c = c.copy()
            c[..., :3] = np.clip(c[..., :3] * k, 0, 1)
            if not MATIERES[nom].get("atlas"):
                uv = uv * (MATIERES[nom]["taille_m"] / MATIERES[autre]["taille_m"])
            nom = autre
        lots.append((p, n, uv, c, nom))
    f.noms = []
    f.lots = []
    for p, n, uv, c, nom in lots:
        if nom not in f.noms:
            f.noms.append(nom)
        f.lots.append((p, n, uv, c, f.noms.index(nom)))
    f._mat = 0
    return f


def pan_loin(f: Forge, pan, nu, nv, teinte=None, e=0.12, dessous="#A89080", centre=None, matiere="tuile_rang", doublure="bois_sombre"):
    """Un pan de toit vu de loin : le dessus et le dessous sur la même grille, pour que l'un ne perce jamais l'autre.
    `centre` : le point que la surface entoure, si elle n'est pas tournée vers le ciel."""
    u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij")
    p = np.stack(np.broadcast_arrays(*pan(u, v)), -1).astype(float)
    n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))
    n = np.where(np.linalg.norm(n, axis=-1, keepdims=True) < 1e-9, 0.0, unitaire(n))
    vers = np.broadcast_to((0, 0, 1.0), p.shape) if centre is None else p - np.asarray(centre, float)
    n = np.where(np.sum(n * vers, -1, keepdims=True) < 0, -n, n)
    lu, lv = np.linalg.norm(np.diff(p, axis=0), axis=-1).sum(0).max(), np.linalg.norm(np.diff(p, axis=1), axis=-1).sum(1).max()
    t = np.stack([u * lu, -v * lv], -1)
    q = lambda a: np.stack([a[:-1, :-1], a[:-1, 1:], a[1:, 1:], a[1:, :-1]], 2).reshape(-1, 4, a.shape[-1])
    N, T, V = q(n), q(t), q(vers).mean(1)
    for P, sens, m, c in ((q(p), 1, matiere, teinte), (q(p - n * e), -1, doublure, dessous)):
        if dessous is None and sens < 0:
            continue
        g = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) + np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 0])
        inv = np.sum(g * V, 1) * sens < 0
        g = unitaire(np.where(inv[:, None], -g, g))[:, None]
        M = N * sens
        M = np.where(np.sum(M * g, -1, keepdims=True) < 0.05, g, M)      # au bord d'un pli ou à une pointe, la normale de la face
        P, U = P.copy(), T.copy()
        P[inv], M[inv], U[inv] = P[inv][:, ::-1], M[inv][:, ::-1], U[inv][:, ::-1]
        f.matiere(m, c)
        f.poser(P, M, U)


def ecailles(f: Forge, pan, colonnes, rangs, vers, **k):
    """`Forge.couverture`, pour un pan qui ne regarde pas le ciel. Là-bas, dehors veut dire « z positif » : sur un pan presque vertical,
    la normale bascule d'un coin à l'autre et l'écaille se tord. On pose donc le pan dans un repère dont le z suit `vers`."""
    z = unitaire(np.asarray(vers, float))
    x = unitaire(np.cross((0.0, 1.0, 0.0) if abs(z[1]) < 0.8 else (1.0, 0, 0), z))
    base = np.stack([x, np.cross(z, x), z], 1)
    with f.repere(base=base):
        f.couverture(lambda u, v: tuple(np.moveaxis(np.stack(np.broadcast_arrays(*pan(u, v)), -1) @ base, -1, 0)), colonnes, rangs, **k)


def rentrer(pan, d):
    """La même surface, `d` mètres plus bas selon sa normale : le voligeage, sous les écailles, qui bouche le jour entre elles."""
    def dedans(u, v):
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        p = lambda a, b: np.stack(np.broadcast_arrays(*pan(np.clip(a, 0, 1), np.clip(b, 0, 1))), -1).astype(float)
        e = 2e-3
        n = np.cross(p(u + e, v) - p(u - e, v), p(u, v + e) - p(u, v - e))
        n = np.where(np.linalg.norm(n, axis=-1, keepdims=True) < 1e-12, (0, 0, 1.0), unitaire(n))
        n = np.where(n[..., 2:3] < 0, -n, n)
        return tuple(np.moveaxis(p(u, v) - n * d, -1, 0))
    return dedans


def grain(f: Forge, depuis, k=OS_FIL, decale=(0.0, 0.0), anneaux=False):
    """Resserre la texture `k` fois sur tout ce qui a été posé depuis le lot `depuis`, et la décale pour que deux pièces voisines diffèrent.
    `anneaux` : tourne la carte d'un quart, pour que les saisons fassent le tour d'un os au lieu de courir en long."""
    for i in range(depuis, len(f.lots)):
        p, n, uv, c, m = f.lots[i]
        f.lots[i] = (p, n, (uv[..., ::-1] if anneaux else uv) * k + decale, c, m)


def fil_debout(f: Forge, depuis):
    """Couche le fil du bois à la verticale pour tout ce qui a été posé depuis le lot `depuis` : une planche se tient debout."""
    for i in range(depuis, len(f.lots)):
        p, n, uv, c, m = f.lots[i]
        f.lots[i] = (p, n, uv[..., ::-1], c, m)


# ================================================================================================ vocabulaire des monuments
def cycle(f: Forge, *valeurs):
    """La valeur du niveau courant ; la dernière sert pour tous les suivants."""
    return valeurs[min(f.detail, len(valeurs) - 1)]


def fanal(f: Forge, p, h=0.8, attache=0.0, nom="Lumiere"):
    """La lanterne des monuments : celle du kit, réduite à trois matières (nacre, laiton, bois). `attache` : longueur de la chaîne."""
    r = h * 0.34
    pans = 6 if f.detail < 2 else 4
    with f.repere(p):
        f.prise(f"{nom}_{sum(k.startswith(nom) for k in f.prises):02d}", (0, 0, h * 0.42))
        if f.detail >= 2:
            f.matiere("verre_chaud")
            f.tour([(r, 0.05 * h), (r, 0.72 * h)], pans, facettes=True)
            f.matiere("laiton", BRONZE)
            f.tour([(r * 1.3, 0.70 * h), (0, 1.02 * h)], pans, facettes=True)
            return
        f.matiere("verre_chaud")
        f.tour([(r * 0.80, 0.10 * h), (r * 0.92, 0.70 * h)], pans, facettes=True)
        f.matiere("laiton", BRONZE)
        f.tour([(r * 0.98, 0.69 * h), (r * 1.32, 0.735 * h), (r * 0.74, 0.83 * h), (r * 0.30, 0.94 * h), (r * 0.17, 1.0 * h), (0, 1.05 * h)] if f.detail == 0 else [(r * 1.32, 0.71 * h), (r * 0.5, 0.88 * h), (0, 1.03 * h)], pans, facettes=True)
        f.tour([(0, -0.05 * h), (r * 0.42, 0.0), (r * 0.98, 0.035 * h), (r * 0.98, 0.09 * h), (r * 0.80, 0.115 * h)] if f.detail == 0 else [(0, 0), (r * 0.95, 0.08 * h)], pans, facettes=True)
        if f.detail == 0:
            f.matiere("bois_sombre")
            for k in range(6):
                a = TAU * k / 6
                c, s = math.cos(a), math.sin(a)
                f.poutre((c * r * 0.83, s * r * 0.83, 0.09 * h), (c * r * 0.95, s * r * 0.95, 0.71 * h), 0.055 * h, 0.05 * h, 0, dessus=(c, s, 0))
            f.tour([(r * 0.90, 0.40 * h), (r * 0.94, 0.41 * h), (r * 0.94, 0.43 * h), (r * 0.90, 0.44 * h)], 6, facettes=True)
        if attache:
            f.matiere("laiton", BRONZE)
            f.tube([(0, 0, 1.02 * h), (0, 0, 1.02 * h + attache)], 0.018 if f.detail == 0 else 0.03, 4, bouts=False)


def grande_lanterne(f: Forge, p, h=1.9, nom="Lumiere", pans=8, base=True):
    """La lanterne des grands lieux : un ventre de nacre entre huit nervures, deux ceintures, un chapeau en coquille. `p` : dessous."""
    r = 0.36 * h
    pans = pans if f.detail < 2 else 4
    cotes = round(pans * (1 + 0.75 * f.detail)) if f.detail == 1 else pans      # `tour` allège de lui-même : au niveau 1, les pans doivent suivre les nervures
    ventre = [(r * 0.62, 0.10 * h), (r * 0.90, 0.30 * h), (r * 0.95, 0.48 * h), (r * 0.80, 0.70 * h)]
    with f.repere(p):
        f.prise(f"{nom}_{sum(k.startswith(nom) for k in f.prises):02d}", (0, 0, h * 0.42))
        f.matiere("verre_chaud")
        f.tour(ventre if f.detail == 0 else [ventre[0], ventre[2], ventre[3]], cotes, facettes=True)
        f.matiere("laiton", BRONZE)
        chapeau = [(r * 0.80, 0.70 * h), (r * 1.34, 0.73 * h), (r * 1.18, 0.765 * h), (r * 0.72, 0.845 * h), (r * 0.36, 0.90 * h), (r * 0.17, 0.96 * h), (r * 0.22, 1.0 * h), (0, 1.04 * h)]
        f.tour(chapeau if f.detail == 0 else [chapeau[1], chapeau[3], chapeau[7]], cotes, facettes=True)
        if f.detail < 2:
            f.tour([(r * 1.34, 0.73 * h), (r * 0.80, 0.70 * h)][::-1], cotes, facettes=True)
        if base:
            f.tour([(0, -0.10 * h), (r * 0.18, -0.06 * h), (r * 0.14, -0.02 * h), (r * 0.60, 0.035 * h), (r * 0.74, 0.075 * h), (r * 0.62, 0.10 * h)] if f.detail == 0 else [(0, -0.05 * h), (r * 0.70, 0.07 * h), (r * 0.62, 0.10 * h)], cotes, facettes=True)
        if f.detail < 2:                                        # au niveau 1 aussi : sans ses nervures, la lanterne s'éclaircit d'un coup
            for k in range(pans):
                a = TAU * k / pans
                c, s = math.cos(a), math.sin(a)
                f.tube([(c * q * 1.01, s * q * 1.01, z) for q, z in (ventre if f.detail == 0 else ventre[::2] + ventre[3:])], 0.020 * h, 4 if f.detail == 0 else 3, bouts=False, haut=(c, s, 0))
        if f.detail == 0:
            for q, z in ((r * 0.965, 0.47 * h), (r * 0.87, 0.60 * h)):
                f.tour([(q - 0.004 * h, z - 0.012 * h), (q + 0.018 * h, z - 0.008 * h), (q + 0.018 * h, z + 0.008 * h), (q - 0.004 * h, z + 0.012 * h)], cotes, facettes=True)


def bras(f: Forge, p, longueur=0.6, h=0.7, nom="Lumiere"):
    """Un bras de bronze en crosse, qui sort du mur en `p` vers -Y, et sa lanterne."""
    p = np.asarray(p, float)
    bout = p + (0, -longueur, 0.10)
    if f.detail < 2:
        f.matiere("laiton", BRONZE)
        q = [p + (0, 0, -0.42), p + (0, -longueur * 0.42, -0.10), p + (0, -longueur * 0.86, 0.24), p + (0, -longueur * 1.12, 0.17), p + (0, -longueur, 0.04)]
        f.tube(q, [0.045, 0.036, 0.028, 0.022, 0.014], 5, lisse=cycle(f, 11, 9), bouts=False)
        f.boite(p + (0, -0.02, -0.40), (0.16, 0.06, 0.30), 0.015)
    fanal(f, bout - (0, 0, h * 1.14), h, 0.0 if f.detail else h * 0.10, nom)


def volute(f: Forge, p, r=0.5, tours=1.4, e=0.10, base=None, matiere=OS, teinte=None, n=26, sens=1, debut=0.0, l=None):
    """La queue enroulée d'Ostrelle : une spirale qui s'amincit, dans le plan de la façade, centrée en `p`."""
    n = max(8, int(n / (1 + f.detail)))
    t = np.linspace(0, 1, n)
    a = math.radians(debut) + sens * t * tours * TAU
    q = r * (1 - 0.86 * t)
    b = FACADE if base is None else np.asarray(base, float)
    x = np.stack([q * np.cos(a), q * np.sin(a), 0 * t], 1) @ b.T + np.asarray(p, float)
    f.matiere(matiere, teinte or (OS_TEINTE if matiere == OS else None))
    ra = e * (1 - 0.62 * t)
    i0 = len(f.lots)
    f.tube(x, np.stack([ra * (l or 1.0), ra], 1), cycle(f, 7, 5, 4), haut=b[:, 2], bouts=True)
    if matiere == OS:
        grain(f, i0, OS_FIL * 0.8, anneaux=OS_ANNEAUX)


def vagues(f: Forge, x0, x1, z, h=0.5, relief=0.07, matiere="calcaire_lisse", teinte=None, pas=None):
    """Une frise de vagues en relief sur la façade, de x0 à x1. Elle s'arrête net là où on l'arrête."""
    if f.detail >= 2:
        return
    f.matiere(matiere, teinte)
    n = max(1, round((x1 - x0) / (pas or h * 1.25)))
    l = (x1 - x0) / n
    m = cycle(f, 9, 5)
    # Une lame qui se courbe : dos rond, creux, pointe.
    dos = bezier((0, 0, 0), (0.35, 0.05, 0), (0.42, 0.98, 0), (0.86, 1.0, 0), m)[:, :2]
    bec = bezier((0.86, 1.0, 0), (1.10, 0.98, 0), (1.12, 0.62, 0), (0.92, 0.56, 0), max(3, m // 2))[1:, :2]
    creux = bezier((0.92, 0.56, 0), (0.70, 0.62, 0), (0.72, 0.10, 0), (1.0, 0.0, 0), max(4, m - 2))[1:, :2]
    forme = np.vstack([dos, bec, creux]) * (l * 0.98, h)
    for k in range(n):
        f.prisme(forme + (x0 + k * l, 0), 0, relief, base=FACADE, centre=(0, 0, z), sans=("bas",))


def claveaux(f: Forge, l, h, voussure, n=11, haut=0.46, relief=0.10, prof=0.30, teintes=(BLEU, "#B7C3D0", NUIT), cle=IVOIRE, matiere="calcaire_lisse", dent=0.10):
    """L'arc appareillé d'une baie : un claveau sur deux déborde, la clef porte une étoile. Posé sur la façade, baie en x = 0."""
    if f.detail >= 2:
        return
    w, fl = l / 2, voussure * l / 2
    r = (w * w + fl * fl) / (2 * fl)
    a = math.degrees(math.asin(min(1.0, w / r)))
    zc = h - r
    bords = np.linspace(90 + a, 90 - a, n + 1)
    for k in range(n):
        a0, a1 = bords[k] - 0.4, bords[k + 1] + 0.4
        milieu = k == n // 2
        ext = r + haut + (0.24 if milieu else dent * (k % 2)) + f.alea.uniform(-0.015, 0.015)
        m = 3 if f.detail == 0 else 2
        q = arc(0, zc, r, a0, a1, m) + arc(0, zc, ext, a1, a0, m)
        f.matiere(matiere, cle if milieu else teintes[k % len(teintes)])
        f.prisme(q, -prof, relief + (0.09 if milieu else 0.03 * (k % 2)), 0.02, base=FACADE, sans=("bas",))
    if f.detail == 0:
        etoile(f, (0, -relief - 0.10, h + haut * 0.62), haut * 0.40, 8, 0.045)


def assises(f: Forge, x, z0, z1, l=0.62, prof=0.12, pas=0.52, teintes=(BLEU, "#B4C0CE", NUIT), matiere="calcaire_lisse", cote=0, recul=0.0):
    """Une chaîne d'angle : pierres longues et courtes en alternance, centrées en x, légèrement déboîtées."""
    if f.detail >= 2:
        return
    n = max(1, round((z1 - z0) / pas))
    e = (z1 - z0) / n
    for k in range(n):
        court = k % 2
        ll = l * (0.74 if court else 1.0)
        p = prof * (0.75 if court else 1.0) + f.alea.uniform(-0.012, 0.012)
        f.matiere(matiere, teintes[int(f.alea.integers(0, len(teintes)))])
        f.boite((x + cote * (l - ll) / 2, recul - p / 2, z0 + e * (k + 0.5)), (ll, p, e - 0.012), 0.022, fil="x", sans=("+y",))


def anneau(f: Forge, centre, r, e, base=None, n=40, cotes=5, excentre=(0.0, 0.0), matiere="laiton", teinte=None, plat=1.0, gradue=0):
    """Un cercle de laiton, épais d'un côté et mince de l'autre : jamais deux anneaux concentriques égaux."""
    n = max(10, int(n / (1 + 0.8 * f.detail)))
    a = np.arange(n + 1) / n * TAU
    b = np.eye(3) if base is None else np.asarray(base, float)
    p = np.stack([r * np.cos(a) + excentre[0], r * np.sin(a) + excentre[1], 0 * a], 1) @ b.T + np.asarray(centre, float)
    k = e * (1 + 0.45 * np.cos(a - 0.8))
    f.matiere(matiere, teinte)
    f.tube(p, np.stack([k * plat, k], 1), cotes, haut=b[:, 2], bouts=False)
    if gradue and f.detail == 0:
        for j in range(gradue):
            t = TAU * j / gradue
            q = np.array([r * math.cos(t) + excentre[0], r * math.sin(t) + excentre[1], 0]) @ b.T + np.asarray(centre, float)
            d = np.array([math.cos(t), math.sin(t), 0]) @ b.T
            f.poutre(q - d * e * 1.2, q + d * e * (3.4 if j % 3 == 0 else 2.2), e * 0.9, e * 0.7, 0, dessus=b[:, 2])


def contour_ferme(h, w, z=0.0, k=0.0):
    """Le tour d'un octogone à pans coupés, h : distance des grandes faces, w : leur demi-longueur. Part du milieu de la façade,
    tourne dans le sens direct : `kit.moulure` a donc son dehors à droite. `k` déborde l'ensemble."""
    h, w = h + k, w + k * 0.414
    p = [(0, -h), (w, -h), (h, -w), (h, w), (w, h), (-w, h), (-h, w), (-h, -w), (-w, -h), (0, -h)]
    return np.array([(x, y, z) for x, y in p], float)


def octogone(h, w, k=0.0):
    return contour_ferme(h, w, 0, k)[1:-1, :2]


def embrasure(f: Forge, contour, prof, matiere="calcaire_taille", teinte=NUIT, ombre=0.75, centre=None, avant=0.0):
    """Les joues d'une ouverture : le contour (x, z) poussé de `avant` jusqu'à `prof` dans le mur. On les voit du dedans."""
    q = np.asarray(contour, float)
    q = np.vstack([q, q[:1]])
    c = q[:-1].mean(0) if centre is None else np.asarray(centre, float)
    n = len(q) - 1
    a, b = np.full(n, avant), np.full(n, prof)
    P = np.stack([np.column_stack([q[:-1, 0], a, q[:-1, 1]]), np.column_stack([q[1:, 0], a, q[1:, 1]]), np.column_stack([q[1:, 0], b, q[1:, 1]]), np.column_stack([q[:-1, 0], b, q[:-1, 1]])], 1)
    m = np.cross(P[:, 1] - P[:, 0], P[:, 3] - P[:, 0])
    m = m / np.maximum(1e-9, np.linalg.norm(m, axis=1))[:, None]
    vers = np.column_stack([c[0] - P.mean(1)[:, 0], 0 * a, c[1] - P.mean(1)[:, 2]])
    inv = np.sum(m * vers, 1) < 0
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    T = np.stack([np.column_stack([s[:-1], a]), np.column_stack([s[1:], a]), np.column_stack([s[1:], b]), np.column_stack([s[:-1], b])], 1)
    P[inv], T[inv], m[inv] = P[inv][:, ::-1], T[inv][:, ::-1], -m[inv]
    f.matiere(matiere, teinte, ombre=ombre)
    f.poser(P, np.repeat(m[:, None], 4, 1), T)
    f._ombre = 1.0


def paves(f: Forge, centres, tailles, teintes=None, faces=("-y", "+z", "-x", "+x"), tours=None):
    """Beaucoup de petites boîtes posées d'un coup, sans chanfrein : des livres sur une étagère, des modillons.
    `teintes` : une couleur par boîte. `tours` : inclinaison de chacune dans le plan de la façade, en radians."""
    c, h = np.asarray(centres, float).reshape(-1, 3), np.asarray(tailles, float).reshape(-1, 3) / 2
    n = len(c)
    if not n:
        return
    co, si = (np.ones(n), np.zeros(n)) if tours is None else (np.cos(tours), np.sin(tours))
    P, N, T, K = [], [], [], []
    for nom in faces:
        k, s = "xyz".index(nom[1]), 1 if nom[0] == "+" else -1
        i, j = [(1, 2), (2, 0), (0, 1)][k]
        coins = [(-1, -1), (1, -1), (1, 1), (-1, 1)][::s]
        q = np.zeros((n, 4, 3))
        q[:, :, k] = s * h[:, k:k + 1]
        for m, (x, y) in enumerate(coins):
            q[:, m, i], q[:, m, j] = x * h[:, i], y * h[:, j]
        v = np.zeros((n, 4, 3))
        v[:, :, k] = s
        T.append(np.stack([q[..., 2] if k != 2 else q[..., 0], q[..., i if i != 2 else j]], -1) + (np.arange(n) * 0.37 % 3)[:, None, None])
        P.append(np.stack([q[..., 0] * co[:, None] - q[..., 2] * si[:, None], q[..., 1], q[..., 0] * si[:, None] + q[..., 2] * co[:, None]], -1) + c[:, None])
        N.append(np.stack([v[..., 0] * co[:, None] - v[..., 2] * si[:, None], v[..., 1], v[..., 0] * si[:, None] + v[..., 2] * co[:, None]], -1))
        K.append(np.repeat((np.ones((n, 3)) if teintes is None else np.asarray(teintes, float))[:, None], 4, 1))
    f.poser(np.concatenate(P), np.concatenate(N), np.concatenate(T), teinte=np.concatenate(K))


def bandeau(f: Forge, h, w, z, ht=0.25, avance=0.15, matiere="calcaire_lisse", teinte=None):
    """Une moulure qui ceinture l'octogone, face extérieure en h + avance, centrée à la hauteur z."""
    kit.moulure(f, contour_ferme(h, w, z), ht, avance, matiere, teinte)


def rambarde(f: Forge, points, h=1.0, pas=1.9, bois=None, jour=0.20, epais=0.10, ferme=False, boutons=True, lisse_basse=True):
    """Une rambarde légère : main courante d'une pièce, balustres plats, poteaux à bouton de laiton. Le long d'une ligne brisée."""
    p = np.asarray(points, float)
    z = np.array([0, 0, 1.0])
    f.matiere("bois_sombre", bois or S.bois[1])
    if f.detail >= 3:
        return
    f.tube(p + z * h, [(epais * 0.75, epais * 0.45)] * len(p), section=CARRE if f.detail else CHANFREIN, seuil=30, bouts=not ferme)
    if f.detail >= 2:
        f.tube(p + z * h * 0.45, [(0.03, h * 0.30)] * len(p), section=CARRE, bouts=False)
        return
    if lisse_basse:
        f.tube(p + z * h * 0.15, [(epais * 0.35, epais * 0.30)] * len(p), section=CARRE, bouts=False)
    coins = []
    for a, b in zip(p[:-1], p[1:]):
        lo = float(np.linalg.norm(b - a))
        if lo < 0.05:
            continue
        n = max(1, round(lo / pas))
        base = kit._axe(b - a)
        coins += [(a + (b - a) * k / n, base) for k in range(n)]
        if f.detail == 0:
            m = max(1, round(lo / jour))
            q = a + (b - a) * ((np.arange(m) + 0.5) / m)[:, None]
            # Balustres : quatre faces, sans bouts, posés d'un coup.
            e, l = 0.018, 0.030
            for nn, uu, ll, ee in ((base[:, 1], base[:, 0], l, e), (-base[:, 1], -base[:, 0], l, e), (base[:, 0], -base[:, 1], e, l), (-base[:, 0], base[:, 1], e, l)):
                g, d = q + nn * ee + uu * ll, q + nn * ee - uu * ll
                P = np.stack([g + z * h * 0.15, d + z * h * 0.15, d + z * h * 0.97, g + z * h * 0.97], 1)
                if np.dot(np.cross(P[0, 1] - P[0, 0], P[0, 2] - P[0, 0]), nn) < 0:
                    P = P[:, ::-1]
                f.poser(P, np.broadcast_to(nn, P.shape), np.broadcast_to(np.array([(0, 0), (0, 0.06), (0.8, 0.06), (0.8, 0)]), (m, 4, 2)))
    if not ferme:
        coins.append((p[-1], kit._axe(p[-1] - p[-2])))
    for q, base in coins:
        f.matiere("bois_sombre", bois or S.bois[1])
        f.boite(q + z * h * 0.55, (0.13, 0.13, h * 1.10), 0.016, fil="z", base=base, sans=("-z",))
        if boutons and f.detail == 0:
            f.matiere("laiton")
            f.tour([(0.078, 0), (0.078, 0.02), (0.034, 0.05), (0.058, 0.10), (0, 0.155)], 6, q + z * h * 1.10)


def raser(f: Forge, z=0.0):
    """Coupe au sol ce qui s'enfonce de quelques centimètres : les bouts de tablette et de muret pris dans la pente."""
    for lot in f.lots:
        np.maximum(lot[0][..., 2], z, out=lot[0][..., 2])


def limon(f: Forge, points, e, h, bouts=True):
    """Une planche debout qui suit une ligne, même en vis : demi-épaisseur `e` à plat, demi-hauteur `h` toujours verticale."""
    p = np.asarray(points, float)
    t = np.gradient(p, axis=0)
    n = unitaire(np.column_stack([t[:, 1], -t[:, 0], 0 * t[:, 0]]))
    z = np.array([0, 0, 1.0])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]) + float(f.alea.uniform(0, 3))
    A, B, C, D = p + n * e - z * h, p + n * e + z * h, p - n * e + z * h, p - n * e - z * h
    for a, b, m, l in ((A, B, n, 2 * h), (B, C, np.broadcast_to(z, n.shape), 2 * e), (C, D, -n, 2 * h), (D, A, np.broadcast_to(-z, n.shape), 2 * e)):
        P, N = np.stack([a[:-1], a[1:], b[1:], b[:-1]], 1), np.stack([m[:-1], m[1:], m[1:], m[:-1]], 1)
        T = np.stack([np.column_stack([s[:-1], 0 * s[1:]]), np.column_stack([s[1:], 0 * s[1:]]), np.column_stack([s[1:], 0 * s[1:] + l]), np.column_stack([s[:-1], 0 * s[1:] + l])], 1)
        if np.sum(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) * N[:, 0]) < 0:
            P, N, T = P[:, ::-1], N[:, ::-1], T[:, ::-1]
        f.poser(P, N, T)
    if bouts:
        for k, sens in ((0, -1), (-1, 1)):
            q = np.array([A[k], B[k], C[k], D[k]])
            f.polygone(q if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), t[k]) * sens > 0 else q[::-1])


def plaques(f: Forge, hasard, bas, haut, x0, x1, y=0.0, fond=0.10, ep=(0.10, 0.22), long=1.75, clair="#FFFFFF", k=OS_FIL * 0.55, maille=0.34, rangs=5, lame=0.0, matiere=OS):
    """Un lit de carapace sur la façade y = `y`, entre les lignes `bas(x)` et `haut(x)` : des plaques bombées, la lèvre du bas plus épaisse,
    jamais dans le même plan. Leurs bords plongent de `fond` dans le mur : les joints se ferment tout seuls.
    `lame` : 0 = coussin ; 1 = feuillet, la lèvre franche en bas et le haut qui rentre sous le lit suivant."""
    large = x1 - x0
    m = max(1, round(large / long + hasard.uniform(-0.3, 0.3)))
    c = np.linspace(x0, x1, m + 1)
    c[1:-1] += hasard.uniform(-0.22, 0.22, max(0, m - 1)) * large / m
    for a0, a1 in zip(c[:-1], c[1:]):
        e, pente, tordu = hasard.uniform(*ep), hasard.uniform(0.5, 1.1), hasard.uniform(-0.05, 0.05)
        chute = hasard.uniform(-0.035, 0.035)
        n = cycle(f, max(4, round((a1 - a0) / maille)), 3)

        def plaque(a, v):
            w = v ** (1 + 0.9 * lame)
            if lame:                                          # la première et la dernière maille n'ont que trois centimètres : un joint franc
                g = 0.03 / (a1 - a0)
                a = np.interp(a, (0, 1 / n, 1 - 1 / n, 1), (0, g, 1 - g, 1))
            x = a0 + (a1 - a0) * a
            z0, z1 = bas(x) + chute * lame * (1 - w), haut(x) + 0.06 * lame
            coussin = np.clip((1 - np.abs(2 * a - 1) ** 9) * (1 - np.abs(2 * w - 1) ** 7), 0, 1) ** 0.45 * (1 + pente * (0.5 - w))
            feuillet = np.clip(1 - np.abs(2 * a - 1) ** 30, 0, 1) ** 0.5 * np.clip(w / 0.05, 0, 1) ** 0.5 * (1.25 - 1.15 * w ** 0.8)
            g = coussin * (1 - lame) + feuillet * lame
            return x, y + fond - (fond + e + tordu * (2 * a - 1)) * g, z0 + (z1 - z0) * w
        d = 1 + f.detail
        i0 = len(f.lots)
        f.matiere(matiere, tuple(lineaire(clair) * hasard.uniform(0.86, 1.0) * (1, hasard.uniform(0.98, 1.0), hasard.uniform(0.95, 1.0))))
        f.nappe(plaque, n * d, cycle(f, rangs, 3) * d)
        grain(f, i0, k, hasard.uniform(0, 1, 2))


def coquille(f: Forge, hasard, bas, haut, x0, x1, y=0.0, fond=0.05, ep=(0.14, 0.24), lobe=(0.44, 0.82), clair="#FFFFFF", k=OS_FIL * 0.45, grains=4, long=2.0, matiere=OS):
    """Un lit de carapace vu par la tranche, entre les lignes `bas(x)` et `haut(x)` : une seule peau à la lèvre festonnée, un lobe par saison,
    comme le bord d'un bénitier. Le haut rentre sous le lit suivant. Au niveau 1, un lobe n'a plus qu'une pointe ; plus loin, de simples feuillets."""
    if f.detail >= 2:
        return plaques(f, hasard, bas, haut, x0, x1, y, fond, ep, long, clair=clair, k=k, maille=0.5, rangs=5, lame=1.0, matiere=matiere)
    c = [0.0]
    while c[-1] < x1 - x0 - lobe[0] * 0.5:
        c.append(c[-1] + hasard.uniform(*lobe))
    c = x0 + np.array(c) * (x1 - x0) / c[-1]
    m, g = len(c) - 1, grains if f.detail == 0 else 2
    a = np.linspace(0, 1, g + 1)[None]
    x = c[:-1, None] + np.diff(c)[:, None] * a
    rond = np.sin(np.pi * a) ** 0.75
    e = hasard.uniform(*ep, (m, 1))
    creux = 0.55 * ep[0]
    avant = creux + (e - creux) * rond                         # ce que la lèvre avance
    z0 = bas(x) + 0.05 - (0.06 + hasard.uniform(-0.03, 0.05, (m, 1))) * rond
    z1 = haut(x) + 0.05
    # Quatre lignes : le pied contre le mur, l'arête de la lèvre, le ventre, le haut qui rentre.
    profil = ((0.0, 0.0), (0.02, 1.0), (0.42, 0.80), (1.0, 0.12)) if f.detail == 0 else ((0.0, 0.0), (0.02, 1.0), (1.0, 0.12))
    P = np.stack([np.stack([x, y + fond - (fond + avant) * q, z0 + (z1 - z0) * w], -1) for w, q in profil], 2)      # lobe, grain, ligne
    L = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P[0, g // 2], axis=0), axis=1))])
    UV = np.stack(np.broadcast_arrays(x[:, :, None], L), -1) * k + hasard.uniform(0, 1, 2)
    ton = lineaire(clair) * hasard.uniform(0.84, 1.0, (m, 1)) * np.column_stack([np.ones(m), hasard.uniform(0.98, 1.0, m), hasard.uniform(0.94, 1.0, m)])
    K = ton[:, None, None] * (np.array([0.62, 1.0, 0.94, 0.66] if f.detail == 0 else [0.62, 1.0, 0.70])[None, None, :, None] * (0.80 + 0.20 * rond)[..., None, None])
    K = np.broadcast_to(K, P.shape)
    f.matiere(matiere)
    carre = lambda A, r: np.stack([A[:, :-1, r], A[:, 1:, r], A[:, 1:, r + 1], A[:, :-1, r + 1]], 2)
    faces = lambda r: np.cross(P[:, 1:, r + 1] - P[:, :-1, r], P[:, :-1, r + 1] - P[:, 1:, r])
    rangs = len(profil) - 1
    F = [faces(r) for r in range(rangs)]                       # une arête franche à la lèvre, un pli à chaque joint, lisse ailleurs
    F = [n * np.where(n[..., 1:2] > 0, -1, 1) if r else n * np.where(n[..., 2:3] > 0, -1, 1) for r, n in enumerate(F)]
    def sommets(n):
        z = np.zeros((m, 1, 3))
        return np.concatenate([z, n], 1) + np.concatenate([n, z], 1)
    ventre = [sommets(F[1]), sommets(F[1]) + sommets(F[-1]), sommets(F[-1])]
    normales = {0: (sommets(F[0]), sommets(F[0])), 1: (ventre[0], ventre[1]), 2: (ventre[1], ventre[2])}
    for r in range(rangs):
        n0, n1 = (unitaire(v) for v in normales[r])
        N = np.stack([n0[:, :-1], n0[:, 1:], n1[:, 1:], n1[:, :-1]], 2)
        f.poser(carre(P, r).reshape(-1, 4, 3), N.reshape(-1, 4, 3), carre(UV, r).reshape(-1, 4, 2), teinte=carre(K, r).reshape(-1, 4, 3))
    f.matiere(matiere, clair)
    for b, ordre in ((P[0, 0], 1), (P[-1, -1], -1)):           # les deux tranches
        q = np.array([*b, (b[-1][0], y + fond, b[-1][2])])
        f.polygone(q[::ordre])


def pierres(f: Forge, hasard, x0, x1, z0, z1, avant, long=1.0, teintes=(BLEU, "#B4C0CE", NUIT, "#A7B2BC"), ivoire=0.2, jeu=0.03, biseau=0.024, fond=0.12, matiere="calcaire_lisse", incline=0.0):
    """Un rang de pierres sur la façade, de x0 à x1 : longueurs inégales, chacune un peu plus ou un peu moins avancée que `avant`.
    `incline` : ce que le haut de la pierre recule, pour un mur qui prend du fruit."""
    large = x1 - x0
    m = max(1, round(large / long))
    c = np.linspace(x0, x1, m + 1)
    c[1:-1] += hasard.uniform(-0.26, 0.26, max(0, m - 1)) * large / m
    for a, b in zip(c[:-1], c[1:]):
        t = "#FFFFFF" if hasard.random() < ivoire else teintes[int(hasard.integers(len(teintes)))]
        f.matiere(matiere, t)
        e = avant + hasard.uniform(-jeu, jeu)
        q = [(a + 0.006, z0 + 0.006), (b - 0.006, z0 + 0.006), (b - 0.006, z1 - 0.006), (a + 0.006, z1 - 0.006)]
        if incline:
            with f.courbe(lambda p, z0=z0, h=z1 - z0: p + np.stack([0 * p[:, 0], incline * (p[:, 2] - z0) / h * (p[:, 1] < fond * 0.5), 0 * p[:, 0]], 1)):
                f.prisme(q, -fond, e, biseau, base=FACADE, sans=("bas",))
        else:
            f.prisme(q, -fond, e, biseau, base=FACADE, sans=("bas",))


def collier(f: Forge, os_: Os, t, large=0.16, marge=0.05, n=14, teinte=None):
    """Un collier de laiton serré autour d'un os, à la fraction t de sa longueur. Il épouse la peau, bourrelets compris, et enjambe les gorges."""
    if f.detail >= 2:
        return
    n = n if f.detail == 0 else max(10, round(n * 0.7))
    d = large / 2 / os_.s[-1]
    P, _ = os_.peau([max(0.0, t - d), min(1.0, t + d)], n)
    c = P.mean(1, keepdims=True)
    r = np.linalg.norm(P - c, axis=2)
    r = np.maximum(r, (np.roll(r, 1, 1) + np.roll(r, -1, 1)) / 2) + marge
    P = c + unitaire(P - c) * r[..., None]
    P = np.concatenate([P, P[:, :1]], 1)
    g, h = P
    w = unitaire(c[1, 0] - c[0, 0])
    tour = np.gradient((g + h) / 2, axis=0)
    tour[0] = tour[-1] = (g[1] + h[1] - g[-2] - h[-2]) / 4
    dehors = unitaire(np.cross(tour, w))
    dehors = np.where(np.sum(dehors * ((g + h) / 2 - c.mean(0)), 1, keepdims=True) < 0, -dehors, dehors)
    f.matiere("laiton", teinte)
    Q, N, T = [], [], []
    e = marge + 0.03
    for (p0, p1, n0) in ((g, h, dehors), (h, h - dehors * e, np.broadcast_to(w, h.shape)), (g - dehors * e, g, np.broadcast_to(-w, g.shape))):
        for k in range(n):
            q = np.array([p0[k], p0[k + 1], p1[k + 1], p1[k]])
            m = np.array([n0[k], n0[k + 1], n0[k + 1], n0[k]])
            if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), m[0]) < 0:
                q, m = q[::-1], m[::-1]
            Q.append(q), N.append(m), T.append([(k * 0.2, 0), (k * 0.2 + 0.2, 0), (k * 0.2 + 0.2, 0.16), (k * 0.2, 0.16)])
    f.poser(np.array(Q), np.array(N), np.array(T))
    if f.detail == 0:
        for k in range(0, n, 2):
            f.tour([(0.045, 0), (0.03, 0.03), (0, 0.04)], 5, (g[k] + h[k]) / 2, base=_vers(dehors[k]))


def _vers(z):
    """Une base directe dont la troisième colonne est `z`."""
    z = unitaire(z)
    x = unitaire(np.cross((0.0, 0, 1) if abs(z[2]) < 0.9 else (1.0, 0, 0), z))
    return np.stack([x, np.cross(z, x), z], 1)
