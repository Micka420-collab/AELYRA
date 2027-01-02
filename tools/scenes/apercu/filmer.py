"""Filme l'arrivée à Oréa avec le rendu d'essai : les vrais gestes, les vraies caméras, la vraie musique, un décor et des corps de remplacement.

    python tools/scenes/apercu/filmer.py planche <atelier> <sortie.png> <t1> <t2> …  [--large 640] [--passes 1] [--colonnes 3]
    python tools/scenes/apercu/filmer.py film <atelier> <dossier> <début> <fin> <part> <parts> [--large 1280] [--passes 3]

L'atelier, hors du dépôt, contient : gens/corps (corps_arrivee.py), voile/v3.npz (voile.py), ph (textures Poly Haven, CC0), polices/ttf, cc0/mpfb2.
Ces images servent à juger la mise en scène. Elles ne montrent pas le jeu.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import math
import os
from pathlib import Path
import sys
import time

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI.parent), str(ICI)]

import numba as nb  # noqa: E402
import numpy as np  # noqa: E402

import arrivee  # noqa: E402
import cameras  # noqa: E402
import decor as D  # noqa: E402
from large import Large  # noqa: E402
import menus  # noqa: E402
import rendu as R  # noqa: E402
import tenues  # noqa: E402
from acteur import Acteur, matrices, rampe  # noqa: E402

IPS = 24
IRIS = [(.085, .045, .02), (.05, .028, .014), (.10, .085, .035), (.055, .075, .085), (.05, .07, .04)]
HAUT = np.array([0, 0, 1.])
LUEUR = D.LUEUR


def lineaire(c):
    return np.asarray(c, np.float32) ** 2.2


class Figurant:
    """Un corps d'essai : deux finesses, et les expressions du visage de MakeHuman (CC0) sur la plus fine."""

    def __init__(self, dossier, nom, mimiques):
        q = np.load(Path(dossier) / f"{nom.replace(' ', '_')}.npz", allow_pickle=False)
        self.os = [str(o) for o in q["os"]]
        self.j = {o: v.astype(float) for o, v in zip(self.os, q["j"])}
        self.a = Acteur(self.j)
        iris = np.float32(IRIS[int(hashlib.sha256(nom.encode()).hexdigest(), 16) % len(IRIS)])
        self.g = {}
        for f in "pl":
            v, m = q[f + "_v"], q[f + "_m"].astype(np.int64)
            r, c = v.copy(), lineaire(q[f + "_c"])
            peau = (m == R.PEAU) | (m == R.MARQUE)
            c[peau] = q[f + "_c"][peau] ** 1.8
            k = m == R.OEIL
            for cote, s in (("oeil_r", 1), ("oeil_l", -1)):
                u = k & (np.sign(v[:, 1]) == s)
                r[u] -= self.j[cote].astype(np.float32)
            c[k] = iris
            self.g[f] = dict(v=v, n=q[f + "_n"], i=q[f + "_i"].astype(np.int64), w=q[f + "_w"], c=c, m=m, t=q[f + "_t"].astype(np.int64), r=r)
        self.debut, source = int(q["tete_debut"]), q["tete_source"]
        n = len(source)
        t = self.g["p"]["t"]
        self.tt = t[(t >= self.debut).all(1) & (t < self.debut + n).all(1)] - self.debut
        # les cibles sont dessinées sur le corps de référence : on les met à l'échelle de cette tête-ci
        e = np.ptp(self.g["p"]["v"][self.debut:self.debut + n][:, 1]) / mimiques["largeur"](source)
        self.mimique = {k: (d[source] * e).astype(np.float32) for k, d in mimiques["cibles"].items()}

    def pli(self, v, n, g, force):
        """Quatre doigts ont serré la manche gauche : quatre creux en travers de l'avant-bras, un bourrelet entre eux."""
        a, b = self.j["lowerarm_l"], self.j["hand_l"]
        d = (b - a) / np.linalg.norm(b - a)
        k = np.flatnonzero((g["m"] == R.TOILE) & (np.abs((v - a) @ d - .55 * np.linalg.norm(b - a)) < .085) & (np.linalg.norm(np.cross(v - a, d), axis=1) < .12))
        s = (v[k] - a) @ d - .55 * np.linalg.norm(b - a)
        q = v[k] - a - np.outer((v[k] - a) @ d, d)
        q /= np.linalg.norm(q, axis=1, keepdims=True)
        dessus = np.clip(.55 + .75 * q @ np.array([.55, 0, .83]), 0, 1)
        e = sum(np.exp(-((s - c) / .0062) ** 2) for c in (-.033, -.011, .011, .033)) * .0085 - np.exp(-(s / .050) ** 4) * .0025
        de = sum(np.exp(-((s - c) / .0062) ** 2) * (s - c) for c in (-.033, -.011, .011, .033)) * .0085 * 2 / .0062 ** 2
        v, n = v.copy(), n.copy()
        v[k] -= (n[k] * (e * dessus * force)[:, None]).astype(np.float32)
        n[k] -= (d * (de * dessus * force)[:, None]).astype(np.float32)
        n[k] /= np.linalg.norm(n[k], axis=1, keepdims=True)
        return v, n

    def maille(self, M0, M1, fin, visage, pli=0.):
        g = self.g[fin]
        v, n = g["v"], g["n"]
        if pli > .01 and fin == "p":
            v, n = self.pli(v, n, g, pli)
        if fin == "p" and visage:
            d = sum(self.mimique[k] * np.float32(q) for k, q in visage.items() if q > .01)
            if not np.isscalar(d):
                v = v.copy()
                a, b = self.debut, self.debut + len(d)
                v[a:b] += d
                t = self.tt
                p = v[a:b]
                f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
                q = np.zeros_like(p)
                for k in range(3):
                    for c in range(3):
                        q[:, c] += np.bincount(t[:, k], f[:, c], len(p)).astype(np.float32)
                q /= np.linalg.norm(q, axis=1, keepdims=True) + 1e-12
                s = np.sign((q * n[a:b]).sum(1, keepdims=True))
                n = n.copy()
                n[a:b] = q * s
        o = [np.empty((len(v), 3), np.float32) for _ in range(3)]
        R.habiller(v, n, g["i"], g["w"], M0, M1, 0, 1, *o)
        return dict(v0=o[0], v1=o[1], n=o[2], c=g["c"], r=g["r"], m=g["m"], t=g["t"])


def mimiques(mpfb2):
    """Six expressions, tirées des petites cibles de MakeHuman."""
    from gens import NB_CORPS, Atelier
    a = Atelier(mpfb2)
    u = lambda *l: sum((_dense(a, f"expression/units/caucasian/{n}") * k for n, k in l))
    c = {"yeux": u(("eye-left-closure", 1), ("eye-right-closure", 1)), "sourcils": u(("eyebrows-left-up", .9), ("eyebrows-right-up", .9), ("eye-left-opened-up", .4), ("eye-right-opened-up", .4)),
         "sourire": u(("mouth-corner-puller", 1.), ("mouth-part-later", .35), ("eye-left-slit", .35), ("eye-right-slit", .35)), "effort": u(("mouth-compression", .8), ("eyebrows-left-down", .8), ("eyebrows-right-down", .8), ("eye-left-slit", .5), ("eye-right-slit", .5)),
         "bouche": u(("mouth-open", 1.)), "inquiet": u(("eyebrows-left-inner-up", 1.), ("eyebrows-right-inner-up", 1.), ("mouth-depression", .35))}
    ref, *_ = a.corps(None)
    return {"cibles": c, "largeur": lambda s: np.ptp(ref[s][:, 1]), "nb": NB_CORPS}


def _dense(a, nom):
    i, d = a.cible(nom)
    q = np.zeros((int(a.b.f.max()) + 1, 3))
    q[i[i < len(q)]] = (np.stack([d[:, 2], -d[:, 0], d[:, 1]], 1) / 10)[i < len(q)]      # de leur repère au nôtre, en mètres
    return q


class Plateau:
    def __init__(self, atelier, large=1280, suivi="kwang"):
        at = self.at = Path(atelier)
        self.sc = arrivee.Scene(suivi=suivi)
        self.mi = mimiques(at / "cc0" / "mpfb2")
        self._corps = {}
        self.cad = cameras.Cadreur(self.sc, lambda n: self.corps(n).a)
        z = np.load(at / "voile" / "v4.npz")
        self.v = {k: z[k] for k in ("toile", "lanterne", "ouverte", "accroche", "pic", "patron", "places", "ecoute", "cargues", "colonnes")}
        W, H = large, int(round(large / 2.388 / 2)) * 2
        tex = [(at / "ph" / n / "Diffuse.jpg", at / "ph" / n / "Rough.jpg", at / "ph" / n / "nor_gl.jpg") for n in ("medieval_wood", "mossy_cobblestone", "medieval_blocks_02", "roof_slates_02")]
        self.im = R.Image3(R.textures(tex), self._encre(), W, H)
        f, ville, self.lampes = D.quai(self.sc, at / "quai" / "quai_vrai.npz")
        self.large = Large(self.at, self.sc)
        self.lampes = np.concatenate([self.lampes, self.large.lampes(), [[*(ou + tenues.FLAMME_FALOT), 4.6, *(LUEUR * 1.5), .05] for *_, ou in tenues.falots(self.sc)]])
        self.im.decor(f + self.large.fixe(), ville)
        self.eau = np.flatnonzero(self.im.fixe["m"] == R.EAU)
        self.objets = {k: v for k, v in D.objets_fixes().items()}
        self.lan, self.chev, self.fer, self.anse = D.lanterne_papier(), D.cheville(), D.lanterne_fer(.30, .095), D.anse()
        acteur = lambda n: self.corps(n).a
        self.bouffees, self.gouttes, self.rubans = menus.Bouffees(self.sc, acteur), menus.gouttes(self.sc), self._rubans(acteur)
        self.formes = [menus.ruban(l) for _, l in menus.RUBANS], menus.noue(.0335), menus.noue(.0435), menus.larme(1.)
        self.duvet = {v: menus.duvet(45., graine=7 + i) for i, v in enumerate(self.sc.cordes)}
        self._toile()

    def corps(self, nom):
        if nom not in self._corps:
            self._corps[nom] = Figurant(self.at / "gens" / "corps", nom, self.mi)
        return self._corps[nom]

    # -- les petites choses
    def _rubans(self, acteur):
        """La simulation des rubans coûte une minute : on la garde à côté de celle de la voile."""
        corps, jeu, _ = self.sc.roles["Voltebrise"]
        code = inspect.getsource(menus.Rubans).encode() + repr([jeu(t)[0][c] for t in np.arange(0, self.sc.f["duree"], .73) for c in ("ici", "cap", "d", "g", "pied_d", "pied_g", "buste")]).encode()
        f = self.at / "voile" / f"rubans_{hashlib.sha256(code).hexdigest()[:10]}.npz"
        if not f.exists():
            r = menus.Rubans(self.sc, acteur)
            np.savez(f.with_suffix(".part.npz"), p=r.p.astype(np.float32), R=r.R.astype(np.float32), bande=r.bande.astype(np.float32))
            os.replace(f.with_suffix(".part.npz"), f)
        r = menus.Rubans.__new__(menus.Rubans)
        z = np.load(f)
        r.p, r.R, r.bande = z["p"].astype(float), z["R"].astype(float), z["bande"].astype(float)
        return r

    def petites(self, t, t1, oeil, drisses):
        """Rubans, gouttes, et les brins qui dépassent du chanvre quand on le voit de près."""
        f = []
        if np.linalg.norm(self.rubans.a(t)[0][0, 0] - oeil) < 14:
            (p, B), (q, C) = self.rubans.a(t), self.rubans.a(t1)
            for i, (v, n, c, tr, s) in enumerate(self.formes[0]):
                l = np.linspace(0, menus.RUBANS[i][1], menus.NOEUDS)
                k = np.clip(np.searchsorted(l, s, "right") - 1, 0, menus.NOEUDS - 2)
                u = np.clip((s - l[k]) / (l[k + 1] - l[k]), 0, 1)[:, None]
                peau = lambda p, B: sum(w * (np.einsum("nij,nj->ni", B[i][j], v - np.column_stack([l[j], 0 * s, 0 * s])) + p[i][j]) for j, w in ((k, 1 - u), (k + 1, u)))
                f.append(dict(v0=peau(p, B).astype(np.float32), v1=peau(q, C).astype(np.float32), n=np.einsum("nij,nj->ni", B[i][k], n).astype(np.float32), c=c.astype(np.float32), r=v.astype(np.float32), m=np.int64(R.TOILE), t=tr))
            b = self.rubans.bande[min(int(t * menus.IPS), len(self.rubans.bande) - 1)]
            for i, M in enumerate(b):
                v, n, c, tr = self.formes[1 if i < 2 else 2]
                f.append(D.placer(D.maille(v, n, c, R.TOILE, tr), M[:, 3], R=M[:, :3]))
        for g in self.gouttes:
            (p, e), (q, _) = menus.goutte(g, t), menus.goutte(g, t1)
            if e > 0 and np.linalg.norm(p - oeil) < 5:
                v, n, tr = self.formes[3]
                v = v * g[4] * e
                f.append(dict(v0=(v + p).astype(np.float32), v1=(v + (q if q[2] > g[3] else p)).astype(np.float32), n=n.astype(np.float32), c=np.tile(np.float32([.62, .70, .78]), (len(v), 1)), r=v.astype(np.float32), m=np.int64(R.METAL), t=tr))
        for v, c in zip(self.sc.cordes, drisses):
            if np.linalg.norm(c - oeil, axis=1).min() > 2.6:
                continue
            s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
            d = self.duvet[v]
            d = d[d[:, 0] < s[-1]]
            p = np.stack([np.interp(d[:, 0], s, c[:, k]) for k in range(3)], 1)
            d, p = d[(k := np.linalg.norm(p - oeil, axis=1) < 2.6)], p[k]
            T = np.stack([np.interp(d[:, 0] + .01, s, c[:, k]) - np.interp(d[:, 0] - .01, s, c[:, k]) for k in range(3)], 1)
            T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
            Y = np.cross(HAUT, T)
            Y /= np.linalg.norm(Y, axis=1, keepdims=True) + 1e-9
            b, n, tr = menus.brins(d, p, np.stack([T, Y, np.cross(T, Y)], -1))
            f.append(D.maille(b, n, (.46, .36, .22), R.TOILE, tr))
        return f

    # -- la voile
    def _encre(self):
        """Deux calques sur la toile : l'encre des noms, et la lumière que chaque lanterne pose autour d'elle."""
        po = self.at / "polices" / "ttf"
        fiche = self.sc.f["voile"]["vadrille"]
        f = self.at / "voile" / f"encre_{hashlib.sha256((ICI / 'decor.py').read_bytes() + repr(fiche).encode()).hexdigest()[:10]}.npy"
        if f.exists():
            return np.load(f)
        pa, pl = self.v["patron"], self.v["places"]
        e = D.noms_de_la_voile({"petites": [po / f"{n}-latin-400-normal.ttf" for n in ("caveat", "reenie-beanie", "la-belle-aurore", "homemade-apple")], "grosse": po / "caveat-brush-latin-400-normal.ttf"}, pa, fiche)
        k = e.shape[1] / np.ptp(pa[..., 0])
        h, w = e.shape[0] // 6, e.shape[1] // 6
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        l = np.zeros((h, w), np.float32)
        for i, j in pl:
            u, v = pa[i, j]
            px, py = (np.ptp(pa[..., 0]) - (u - pa[..., 0].min())) * k / 6, (pa[..., 1].max() - v) * k / 6 + .30 * k / 6
            d2 = ((x - px) ** 2 + (y - py) ** 2) / (k / 6) ** 2
            l += .055 / (d2 + .055) * np.exp(-d2 * .55)
        from PIL import Image
        l = np.asarray(Image.fromarray((np.clip(l / 1.6, 0, 1) * 255).astype(np.uint8)).resize((e.shape[1], e.shape[0]), Image.BICUBIC))
        r = np.ascontiguousarray(np.stack([e, l], -1))
        np.save(f, r)
        return r

    def _toile(self):
        from scipy.ndimage import zoom
        pa = self.v["patron"]
        r = np.stack([1 - (pa[..., 0] - pa[..., 0].min()) / np.ptp(pa[..., 0]), 1 - (pa[..., 1] - pa[..., 1].min()) / np.ptp(pa[..., 1])], -1)
        self.fin = 3
        self.zoom = lambda a: np.stack([zoom(a[..., c], self.fin, order=3, mode="nearest", grid_mode=False) for c in range(a.shape[-1])], -1)
        q = self.zoom(r)
        n, m = q.shape[:2]
        k = np.arange(n * m).reshape(n, m)
        t = np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4)
        self.toile_r = np.concatenate([q.reshape(-1, 2), np.zeros((n * m, 1))], 1).astype(np.float32)
        self.toile_t = np.concatenate([t[:, :3], t[:, [0, 2, 3]]])

    def suite(self, nom, t):
        """La simulation tourne à trente images par seconde : on lit entre deux."""
        s = min(max(t * 30, 0), 3599.999)
        i = int(s)
        a, b = self.v[nom][i], self.v[nom][min(i + 1, 3600)]
        return ((a + (b - a) * (s - i)) * [1, -1, 1] - [0, 0, self.sc.f["sol"]]).astype(np.float32)

    def part(self, nom, t):
        """Une suite sans place : l'ouverture des lanternes."""
        s = min(max(t * 30, 0), 3599.999)
        return self.v[nom][int(s)] * (1 - s % 1) + self.v[nom][min(int(s) + 1, 3600)] * (s % 1)

    def voile(self, t0, t1, oeil):
        g = [self.zoom(self.suite("toile", t)) for t in (t0, t1)]
        n = np.cross(np.gradient(g[0], axis=1), np.gradient(g[0], axis=0))
        n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
        k = len(self.toile_r)
        f = [dict(v0=g[0].reshape(-1, 3).astype(np.float32), v1=g[1].reshape(-1, 3).astype(np.float32), n=n.reshape(-1, 3).astype(np.float32), c=np.tile(np.float32([.50, .42, .30]), (k, 1)), r=self.toile_r, m=np.int64(R.VOILE), t=self.toile_t)]
        a0, l0, a1, l1 = (self.suite(q, t) for t in (t0, t1) for q in ("accroche", "lanterne"))
        s0, s1 = (self.part("ouverte", t) for t in (t0, t1))
        pend = (a0 - l0) / (np.linalg.norm(a0 - l0, axis=1, keepdims=True) + 1e-6)
        x = np.cross(pend, [0, 1., 0])
        x /= np.linalg.norm(x, axis=1, keepdims=True)
        N, B = len(l0), np.stack([x, np.cross(pend, x), pend], 2)

        def semer(m, B, p0, p1, h0=None, h1=None):
            """Le même petit modèle partout : chacun son sens, sa place, et sa hauteur s'il est plié."""
            v = [m["v"][None] * np.stack([np.ones(N), np.ones(N), h], 1)[:, None] if h is not None else np.broadcast_to(m["v"], (N, *m["v"].shape)) for h in (h0, h1)]
            v0, v1 = (np.einsum("nij,nkj->nki", B, q) + p[:, None] for q, p in zip(v, (p0, p1)))
            return dict(v0=v0.reshape(-1, 3).astype(np.float32), v1=v1.reshape(-1, 3).astype(np.float32), n=np.einsum("nij,kj->nki", B, m["n"]).reshape(-1, 3), c=np.tile(m["c"], (N, 1)), r=np.tile(m["r"], (N, 1)), m=np.tile(m["m"], N),
                        t=(m["t"][None] + np.arange(N)[:, None, None] * len(m["v"])).reshape(-1, 3))
        f.append(semer(self.lan, B, l0, l1, s0, s1))
        # la cheville qui tient chaque fil : plantée dans la toile, elle la suit
        J, I = self.v["places"].T * 3
        o0, o1, nt = g[0][J, I], g[1][J, I], n[J, I] * np.sign(n[J, I][:, :1] + 1e-9)
        y = np.cross(nt, [0, 0, 1.])
        y /= np.linalg.norm(y, axis=1, keepdims=True) + 1e-9
        f.append(semer(self.chev, np.stack([nt, y, np.cross(nt, y)], 2), o0, o1))
        # la vergue et ce qui la porte
        p = self.suite("pic", t0)
        d = (p[1] - p[0]) / np.linalg.norm(p[1] - p[0])
        f.append(D.tube([p[0] - d * .5, p[0] + d * 6, p[1] + d * .6], [.085, .10, .06], D.B2, R.BOIS, 9))
        for _, q in [*tenues.greement(self.sc, p, t0), ("ecoute", self.suite("ecoute", t0))]:
            f.append(D.tube(q, .016, (.34, .26, .16), R.CORDE, 5))
        for c in self.v["cargues"][min(int(round(t0 * 30)), 3600)]:
            f.append(D.tube(tenues.cargue(p, c * [1, -1, 1, 1, 1] - [0, 0, self.sc.f["sol"], 0, 0])[1], .010, (.34, .26, .16), R.CORDE, 5))
        for c in self.v["colonnes"]:
            k = int(c) * (g[0].shape[1] - 1) // 40
            a, b = (D.tube(q[:, k] + n[:, k] * .014, .007, (.30, .23, .15), R.CORDE, 4) for q in g)
            f.append({"v0": a["v"].astype(np.float32), "v1": b["v"].astype(np.float32), **{q: a[q] for q in "ncrmt"}})
        # de loin, la voile n'est que quelques foyers ; de près, ses lanternes sont des lampes
        force = .42
        bl = [(a * 3 // 57) * 3 + b * 3 // 41 for a, b in self.v["places"]]
        luit = tenues.luit(s0)
        foyers = [[*l0[np.array(bl) == q].mean(0), 1, *(LUEUR * force * 7.5 * luit[np.array(bl) == q].sum()), 1.5] for q in range(9) if (np.array(bl) == q).any()]
        d = np.linalg.norm(l0 - oeil, axis=1)
        proches = [[*l0[i], 3.2, *(LUEUR * force * luit[i]), .09] for i in np.argsort(d)[:70] if d[i] < 9]
        return f, foyers, proches

    # -- les gens
    def roles(self, t0, t1, oeil, axe, champ, kx):
        """Ceux que la caméra peut voir, et ce qu'ils tiennent."""
        f, lampes, prises = [], [], {}
        sc = self.sc
        dequi = tenues.equipes(sc, t0)
        for nom, (co, jeu, fin) in sc.roles.items():
            if fin and t0 >= fin:
                continue
            c = self.corps(co)
            p, o = jeu(t0)
            d = np.asarray(p["ici"]) + HAUT - oeil
            l = np.linalg.norm(d)
            hors = l > 3.2 and d @ axe / l < math.cos(math.radians(min(champ * .5 + 10 + 90 / l, 100)))
            if hors and (nom not in dequi or l > 30):
                continue
            r, x, _ = c.a.jouer(p)
            if nom in dequi:
                prises.setdefault(dequi[nom], []).extend(tenues.prises(c.a, p, r, x))
            if hors:
                continue
            M0 = matrices(c.a, r, x, c.os)
            if t1 > t0:
                p1, _ = jeu(t1)
                r1, x1, _ = c.a.jouer(p1)
                M1 = matrices(c.a, r1, x1, c.os)
            else:
                M1 = M0
            f.append(c.maille(M0, M1, "p" if l / kx < .0042 else "l", tenues.visage(p, t0, sc.fin), tenues.pli(t0) if nom == "héros" else 0.))
            for q in o.values():
                self._objet(f, lampes, *tenues.placer(sc, c.a, r, x, q, t0), t0)
        return f, lampes, prises

    def _objet(self, f, lampes, quoi, B, o, t):
        if quoi == "lanterne_perluise":
            ou = o + B @ np.array([0, 0, -.285])
            f.append(D.placer(self.fer, ou, R=B))
            f += [D.placer(q, o, R=B) for q in self.anse]
            lampes.append([*ou, 5., *(LUEUR * .95), .05])
        elif quoi == "lanterne_graine":
            k = tenues.graine(t, self.sc.fin)
            f.append(D.placer(D.lanterne_graine(t, k), o, R=B))
            k *= .9 + .1 * math.sin(t * 3.1) * math.sin(t * 5.3)
            if k > .01:
                lampes.append([*(o + B[:, 2] * .038 - B[:, 0] * .01), 3.2, *(np.array([1., .62, .26]) * .30 * k), .04])
        else:
            f.append(D.placer(self.objets[quoi], o, R=B))

    def cordes(self, t, prises):
        return [tenues.corde(self.sc, v, prises.get(v, []), t) for v in self.sc.cordes]

    # -- une image
    def image(self, t, passes=3, grain=.03, expo=None):
        plan = self.cad.plan(t)
        t1 = min(t + .5 / IPS, plan["a"] - 1e-3)
        if t < self.sc.fin <= t1:
            t1 = t
        sc, im = self.sc, self.im
        oeil, vise, champ = self.cad(t, plan)
        haut = float(sc.m.hauteur(t))
        if plan.get("tient_a") == "mer":
            oeil, vise = oeil - HAUT * haut, vise - HAUT * haut
        im.fixe["v0"][self.eau, 2] = im.fixe["v1"][self.eau, 2] = sc.mer - haut
        axe = (vise - oeil) / np.linalg.norm(vise - oeil)
        kx = im.W / 2 / math.tan(math.radians(champ) / 2)
        f, foyers, proches = self.voile(t, t1, oeil)
        g, tenus, mains = self.roles(t, t1, oeil, axe, champ, kx)
        drisses = self.cordes(t, mains)
        f += g + [D.tube(c, menus.RAYON, (.34, .25, .15), R.CORDE, 8) for c in drisses]
        f += self.fixes(t) + self.petites(t, t1, oeil, drisses)
        bouffees = self.bouffees.a(t)[:, 1:]
        if self.large.visible(oeil, vise, champ):          # Oréa est toujours là ; encore faut-il que la caméra regarde de son côté
            f += self.large.a(t, t1)
            bouffees = np.concatenate([bouffees, self.large.embruns(t)])
        lampes = np.concatenate([self.lampes, np.array([*proches, *tenus], float).reshape(-1, 8)])
        d = np.linalg.norm(lampes[:, :3] - oeil, axis=1)
        lampes = lampes[d < (190 if plan.get("tient_a") == "mer" else 48)]
        k = next((i for i in range(13, 0, -1) if t >= sc.coups[i - 1]), 0)
        coup = t - sc.coups[k - 1] if k else 9.
        age = float(sc.m.age(t))
        houle = (1 + .55 * math.exp(-max(age, 0) * .7)) * (1 - .97 * rampe(t, sc.fin + .5, sc.fin + 11))
        centre = np.mean([q[:3] for q in foyers], 0)
        net = float(np.interp(t, *np.array(plan["net"]).T)) if "net" in plan else None
        vers = vise if np.linalg.norm(vise - oeil) < 22 else oeil + axe * 16
        dv = centre - vers
        return im.rendre(f, (oeil, vise, champ), lampes, foyers, t, passes=passes, eau=plan["id"] in MER, pas_age=max(age, 0), coup_age=coup, houle=houle, expo=(expo or EXPO.get(plan["id"], EXPO[""])), grain=grain,
                         ombre=max(7., min(np.linalg.norm(vise - oeil) * 1.4, 24)), voile_dir=dv / np.linalg.norm(dv), voile_centre=vers, graine=int(t * IPS) + 1, niveau=sc.mer - haut, net=net, souffles=bouffees, **({"brume": BRUME[plan["id"]]} if plan["id"] in BRUME else {}))

    def fixes(self, t):
        """Les objets que personne ne tient plus."""
        return [D.placer(self.objets[quoi], ou, R=B) for _, quoi, B, ou in tenues.poses(self.sc, t) + tenues.falots(self.sc)]


MER = {"s05", "s06", "s08a", "s09", "s11", "s12"}
EXPO = {"": 1., "s01a": 1.5, "s01b": 1.45, "s03c": 1.35, "s03d": .95, "s07d": 1.25, "s08d": 1.35, "s08b": 1.15, "s10": 1.7, "s11": 1.05, "s05": 1.2, "s12": 1.2}
BRUME = {"s11": (.010, .015, .028, .0012, .0030)}          # sous la voile, la brume dorée cacherait Oréa


def main():
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument("quoi", choices=("planche", "film"))
    q.add_argument("atelier")
    q.add_argument("sortie")
    q.add_argument("temps", nargs="+", type=float)
    q.add_argument("--large", type=int)
    q.add_argument("--passes", type=int)
    q.add_argument("--colonnes", type=int, default=3)
    q.add_argument("--expo", type=float)
    a = q.parse_args()
    from PIL import Image, ImageDraw
    d = time.time()
    if a.quoi == "planche":
        pl = Plateau(a.atelier, a.large or 640)
        print("plateau", round(time.time() - d, 1), "s", flush=True)
        ims = []
        for t in a.temps:
            d = time.time()
            i = Image.fromarray(pl.image(t, a.passes or 1, expo=a.expo))
            ImageDraw.Draw(i).text((6, 4), f"{pl.cad.plan(t)['id']}  {t:.1f}", fill=(255, 225, 150))
            ims.append(i)
            print(t, round(time.time() - d, 2), "s", flush=True)
        c = min(a.colonnes, len(ims))
        w, h = ims[0].size
        p = Image.new("RGB", (c * (w + 4) - 4, (len(ims) + c - 1) // c * (h + 4) - 4))
        for k, i in enumerate(ims):
            p.paste(i, (k % c * (w + 4), k // c * (h + 4)))
        p.save(a.sortie)
        return
    debut, fin, part, parts = a.temps
    s = Path(a.sortie)
    s.mkdir(parents=True, exist_ok=True)
    pl = Plateau(a.atelier, a.large or 1280)
    for n in range(int(round(debut * IPS)), int(round(fin * IPS))):
        f = s / f"{n:05d}.jpg"
        if n % int(parts) != int(part) or f.exists():
            continue
        d = time.time()
        Image.fromarray(pl.image(n / IPS, a.passes or 3)).save(s / f".{n:05d}.part", "JPEG", quality=95, subsampling=0)
        os.replace(s / f".{n:05d}.part", f)
        print(n, round(time.time() - d, 2), flush=True)


if __name__ == "__main__":
    main()
