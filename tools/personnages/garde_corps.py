# SPDX-License-Identifier: GPL-3.0-or-later
"""Parties organiques du garde de cendre : visage, bras nu, mains, gambison, pantalon, bottes, écharpe."""
from __future__ import annotations

import math

import numpy as np

from .bruits import craquelures, cretes, fbm, lisse
from .corps import DOIGTS, CorpsRecale
from .maillage import Contour, Maillage, Surface, SurfaceGrille, courbe, interpole, normales_sommets, unitaire
from .organiques import (Organique, bords, extrait, lisse_laplace, oublie, pose_main, reduit, subdivise,
                         vers_blender)
from .pieces import Plaque

MACRO = "macrodetails/"
MORPHOLOGIE = {
    MACRO + "caucasian-male-old": 0.45, MACRO + "african-male-old": 0.20, MACRO + "asian-male-old": 0.10,
    MACRO + "caucasian-male-young": 0.25,
    MACRO + "universal-male-old-maxmuscle-averageweight": 0.35, MACRO + "universal-male-young-maxmuscle-averageweight": 0.65,
    "head/head-age-incr": 0.35, "head/head-fat-decr": 0.7, "chin/chin-bones-incr": 0.7,
    "cheek/l-cheek-volume-decr": 1.0, "cheek/r-cheek-volume-decr": 1.0,
    "cheek/l-cheek-bones-incr": 0.8, "cheek/r-cheek-bones-incr": 0.8,
    "torso/torso-vshape-incr": 0.4, "arms/l-upperarm-muscle-incr": 0.3, "arms/r-upperarm-muscle-incr": 0.5,
    "arms/r-lowerarm-muscle-incr": 0.6,
}
POING = {"index": (48, 72, 38), "middle": (58, 78, 42), "ring": (66, 80, 44), "pinky": (74, 80, 46)}
POUCE = [((0.2, -0.5, 0.8), 25), ((0, 0, 1), 18), ((0, 0, 1), 30)]
INCLINAISON_ARME = 26.0  # degrés vers les doigts, comme une prise de sabre
YEUX = (np.array([3.0, -9.9, 167.69]), np.array([-3.0, -9.9, 167.69]))
GRAINE = 9000


def tri(q):
    return np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])


# ---- cendre vive ------------------------------------------------------------------------------------
def relief_cendre(chaleur, force=1.0, graine=GRAINE, echelle=1.0):
    """Peau devenue cendre : écailles claires, joints charbonneux, braise au fond des plus larges.

    `chaleur(P)` dit, de 0 à 1, où le feu affleure.
    """
    def f(p, n, att):
        d1, id1 = craquelures(p, 2.9 * echelle, graine, 0.42)
        d2, id2 = craquelures(p, 1.15 * echelle, graine + 1, 0.40)
        d3, _ = craquelures(p, 0.42 * echelle, graine + 2, 0.35)
        c = chaleur(p)
        rong = 0.5 + 0.5 * fbm(p, 6.0, 3, graine + 3)
        large = 0.028 + 0.055 * c + 0.025 * rong
        j1 = lisse(d1, large, large * 0.35)
        j2 = lisse(d2, 0.10, 0.025) * lisse(rong, 0.35, 0.62)
        j3 = lisse(d3, 0.10, 0.03) * 0.5
        # chaque écaille se soulève un peu sur un bord
        bombe = np.minimum(d1, 0.35) / 0.35
        h = force * (0.085 * (bombe ** 0.6 - 1) + 0.050 * (id1 - 0.5) + 0.028 * (id2 - 0.5) * (1 - j1))
        h -= force * (0.15 * j1 + 0.06 * j2 + 0.022 * j3)
        feuille = cretes(p * [1.0, 1.0, 1.6], 0.55, 4, graine + 5)
        h += force * (0.018 * feuille + 0.010 * fbm(p, 0.16, 3, graine + 6))
        braise = j1 * lisse(c, 0.12, 0.75)
        braise = np.maximum(braise, 0.65 * j2 * lisse(c, 0.55, 1.0))
        return h, {"joint": np.maximum(j1, 0.8 * j2), "joint_fin": j3, "braise": braise, "ecaille": id1, "ecaille2": id2,
                   "chaleur": c, "feuille": feuille}
    return f


def gauss(p, c, r):
    return np.exp(-((p - np.asarray(c)) ** 2).sum(1) / (r * r))


class CorpsGarde:
    def __init__(self, base, sq):
        self.c = CorpsRecale(base, sq, MORPHOLOGIE)
        self.sq = sq
        self.n = len(self.c.v)
        self.centre_faces = self.c.v[self.c.f].mean(1)

    def _poids(self, *debuts):
        r = np.zeros(self.n)
        for k, w in self.c.poids.items():
            if any(k.startswith(d) or k == d for d in debuts):
                r += w[: self.n]
        return r

    def _piece(self, nom, matiere, v, f, fuv, idx, triangles, relief, niveaux=2, haute=None, att=None, **kw):
        c = self.c
        if haute is None:
            hv, ht, _, _ = subdivise(v, f, niveaux)
            haute = Maillage(hv, ht, att(hv) if att else {})
        poids = {k: w[: self.n][idx] for k, w in c.poids.items() if (w[: self.n][idx] > 1e-4).any()}
        bv, bt, buv, bw = reduit(v, f, c.uv, fuv, triangles, poids)
        return Organique(nom, matiere, haute, bv, bt, buv, relief, bw, **kw)

    # ---- tête ----------------------------------------------------------------------------------------
    def tete(self) -> Organique:
        c, cf = self.c, self.centre_faces
        orbite = np.zeros(len(c.f), bool)
        for o in YEUX:   # fond des orbites : remplacé par les braises
            q = c.uv[c.fuv].mean(1)
        orbite |= (q[:, 0] < 0.16) & (q[:, 1] > 0.545) & (q[:, 1] < 0.635)
        bouche = (q[:, 0] > 0.755) & (q[:, 0] < 0.925) & (q[:, 1] < 0.145)
        cou = 1 - self._poids("clavicle", "upperarm", "spine_04", "spine_05")[c.f].mean(1)
        sous_casque = cf[:, 2] < 171.5 - 0.42 * np.clip(cf[:, 1] + 4, 0, None)
        s = (cf[:, 2] > 149.5) & (np.abs(cf[:, 0]) < 9.6) & (cou > 0.2) & sous_casque & ~orbite & ~bouche
        v, f, fuv, idx = extrait(c.v, c.f, s, c.fuv)

        def chaleur(p):
            r = np.zeros(len(p))
            for o in YEUX:
                r = np.maximum(r, 0.80 * gauss(p, o + [0, -1.0, 0], 1.9))
            r = np.maximum(r, 0.34 * gauss(p, (0, -11.5, 160.4), 2.2))
            joue = 0.38 * gauss(p, (5.2, -7.0, 161.5), 3.0)
            return np.clip(np.maximum(r, joue) + 0.08 * fbm(p, 4.0, 2, 77), 0, 1)

        base = relief_cendre(chaleur, 0.72, GRAINE, 0.72)

        def relief(p, n, att):
            h, m = base(p, n, att)
            # orbites creusées et noircies, pour que les deux braises se lisent comme des yeux
            m["orbite"] = np.max([lisse(np.linalg.norm((p - o) * [1.0, 0.5, 1.35], axis=1), 2.5, 1.5) for o in YEUX], axis=0)
            return h, m

        return self._piece("tete", "cendre", v, f, fuv, idx, 1560, relief, 3, jeu="corps", densite=1.75)

    # ---- bras droit nu ---------------------------------------------------------------------------------
    def _zone_bras(self, cote):
        w = self._poids(f"upperarm_{cote}", f"upperarm_twist_01_{cote}", f"upperarm_twist_02_{cote}", f"lowerarm_{cote}",
                        f"lowerarm_twist_01_{cote}", f"lowerarm_twist_02_{cote}")
        return w[self.c.f].mean(1)

    def _zone_main(self, cote):
        w = self._poids(f"hand_{cote}", *[f"{d}_0{k}_{cote}" for d in DOIGTS for k in (1, 2, 3)])
        return w[self.c.f].mean(1)

    def _long_bras(self, p, cote):
        a, b = self.sq[f"upperarm_{cote}"], self.sq[f"lowerarm_{cote}"]
        x = unitaire(b - a)
        return (p - a) @ x

    def chaleur_bras(self, p):
        b, m = self.sq["lowerarm_r"], self.sq["hand_r"]
        t = (p - b) @ unitaire(m - b)
        r = 0.10 + 0.62 * lisse(t, 4, 24)
        r = np.maximum(r, 0.55 * gauss(p, b, 5.0))
        return np.clip(r + 0.42 * fbm(p, 6.0, 3, 88), 0, 1)

    def bras_droit(self) -> Organique:
        c, cf = self.c, self.centre_faces
        s = (self._zone_bras("r") + self._zone_main("r") > 0.5) & (self._long_bras(cf, "r") > 5.5) & (self._zone_main("r") < 0.55)
        v, f, fuv, idx = extrait(c.v, c.f, s, c.fuv)
        return self._piece("bras_r", "cendre", v, f, fuv, idx, 700, relief_cendre(self.chaleur_bras, 1.15, GRAINE + 50, 1.15), 3,
                           jeu="corps", densite=1.25)

    def main_droite(self):
        c = self.c
        pv, joints, axes = pose_main(c, "r", POING, POUCE)
        s = self._zone_main("r") >= 0.40
        v, f, fuv, idx = extrait(pv, c.f, s, c.fuv)
        p = self._piece("main_r", "cendre", v, f, fuv, idx, 720, relief_cendre(self.chaleur_bras, 0.75, GRAINE + 50, 0.85), 2,
                        jeu="corps", densite=1.35)
        # une main qui tient une arme est rigide : tous ses poids vont à l'os de la main
        p.rigide = "hand_r"
        f_, l_, n_ = axes["doigts"], axes["travers"], axes["paume"]
        centre = np.mean([joints[f"{d}_{k}"] for d in ("middle", "ring") for k in (1, 2, 3, 4)], 0) + 0.2 * n_ - 0.2 * f_
        a = math.radians(INCLINAISON_ARME)
        self.prise = dict(centre=centre, axe=unitaire(math.cos(a) * l_ + math.sin(a) * f_), paume=n_, doigts=f_)
        return p

    def main_gauche(self) -> Organique:
        c, cf = self.c, self.centre_faces
        # le gant remonte sous la manche : aucun jour au poignet quand la main se plie
        s = (self._zone_main("l") >= 0.02) & (cf[:, 0] > 0)
        v, f, fuv, idx = extrait(c.v, c.f, s, c.fuv)
        n = normales_sommets(v, tri(f))
        v = v + 0.26 * n
        doigt = {d: (self.sq[f"{d}_01_l"], self.sq[f"{d}_02_l"], self.sq[f"{d}_03_l"]) for d in DOIGTS}

        def relief(p, nn, att):
            h = 0.035 * cretes(p, 0.9, 4, GRAINE + 70) + 0.02 * fbm(p, 0.3, 3, GRAINE + 71)
            plis = np.zeros(len(p))
            for a, b, e in doigt.values():
                for o, ax in ((b, unitaire(b - a)), (e, unitaire(e - b)), (a, unitaire(b - a))):
                    t = (p - o) @ ax
                    r = np.linalg.norm(p - o, axis=1)
                    plis = np.maximum(plis, lisse(r, 2.0, 1.0) * (0.5 + 0.5 * np.cos(t * 2 * np.pi / 0.42)) ** 2)
            h -= 0.05 * plis
            return h, {"rides": plis, "couture": np.zeros(len(p))}
        return self._piece("main_l", "cuir_souple", v, f, fuv, idx, 640, relief, 2, jeu="corps", densite=1.0)

    # ---- gambison ----------------------------------------------------------------------------------------
    def gambison(self) -> list[Organique]:
        c, cf = self.c, self.centre_faces
        main = self._zone_main("l") + self._zone_main("r")
        s = (cf[:, 2] > 83.5) & (cf[:, 2] < 153.5) & (main < 0.30)
        jambe = self._poids("thigh", "calf")[c.f].mean(1)
        s &= ~((cf[:, 2] < 92) & (jambe > 0.5) & (np.abs(cf[:, 0]) < 4))
        s &= ~((cf[:, 0] < 0) & (self._zone_bras("r") > 0.5) & (self._long_bras(cf, "r") > 12.5))
        # rien sous les tôles ni sous la jupe : ces faces ne se voient jamais
        phi = np.degrees(np.arctan2(cf[:, 0], -(cf[:, 1] + 1.5)))
        bras = self._zone_bras("l") + self._zone_bras("r")
        devant = (np.abs(phi) < 74) & (cf[:, 2] < 137 - 0.10 * np.abs(phi))
        dos = (np.abs(phi) > 106) & (cf[:, 2] < 141 - 0.12 * (180 - np.abs(phi)))
        s &= ~((devant | dos) & (bras < 0.35)) & (cf[:, 2] > 99.5)
        v, f, fuv, idx = extrait(c.v, c.f, s, c.fuv)
        v0 = v
        v = lisse_laplace(v, f, 6, 0.5, fixe=bords(f))
        n = normales_sommets(v, tri(f))
        z = v[:, 2]
        bras = self._zone_bras_sommets()[idx]
        gonfle = 1.25 + 0.35 * lisse(bras, 0.4, 1.0)
        # serré sous la cuirasse et la ceinture, dégagé au cou
        gonfle = gonfle - 0.55 * lisse(np.abs(z - 103), 6, 2) * (1 - bras) - 0.45 * lisse(z, 149, 152.5)
        v = v + gonfle[:, None] * n
        del v0
        sq = self.sq
        axes = {k: (sq[f"upperarm_{k}"], sq[f"lowerarm_{k}"], sq[f"hand_{k}"]) for k in "lr"}

        def relief(p, nn, att):
            phi = np.arctan2(p[:, 0], -(p[:, 1] + 1.5))
            x = phi * 15 / (2 * np.pi * 15 / 30)
            canal = np.abs(2 * (x - np.floor(x)) - 1)           # 1 sur la couture, 0 au milieu du boudin
            le_long = p[:, 2]
            sur_bras = np.zeros(len(p))
            for k, (a, b, m) in axes.items():
                ax1, ax2 = unitaire(b - a), unitaire(m - b)
                t1 = (p - a) @ ax1
                l1 = np.linalg.norm(b - a)
                haut = t1 < l1
                ax = np.where(haut[:, None], ax1, ax2)
                o = np.where(haut[:, None], a, b)
                t = np.where(haut, t1, l1 + (p - b) @ ax2)
                r = p - o - ((p - o) * ax).sum(1)[:, None] * ax
                e1 = unitaire(np.cross(ax, [0, 1.0, 0]))
                e2 = np.cross(ax, e1)
                th = np.arctan2((r * e1).sum(1), (r * e2).sum(1))
                cote = (p[:, 0] > 0) if k == "l" else (p[:, 0] < 0)
                b_ = cote & (t > 3.2) & (np.linalg.norm(r, axis=1) < 14)
                y = th / (2 * np.pi) * 11
                cb = np.abs(2 * (y - np.floor(y)) - 1)
                canal = np.where(b_, cb, canal)
                le_long = np.where(b_, t, le_long)
                sur_bras = np.where(b_, 1.0, sur_bras)
                emm = np.exp(-((t - 3.2) / 0.16) ** 2) * cote * (np.linalg.norm(r, axis=1) < 15)
                sur_bras = np.maximum(sur_bras, 0)
                canal = np.maximum(canal, emm)
            # largeur réelle d'un boudin : environ 3,2 cm
            joint = lisse((1 - canal) * 1.6, 0.20, 0.03)
            boudin = np.sqrt(np.maximum(1 - canal ** 2.4, 0))
            h = 0.46 * (boudin - 0.8)
            fronces = cretes(np.column_stack([p[:, :2] * 0.35, le_long * 1.0]), 1.5, 3, GRAINE + 90)
            h += 0.055 * fronces * (0.4 + 0.6 * canal)
            point = joint * (np.mod(le_long, 0.78) < 0.46)
            h += 0.05 * point - 0.05 * joint
            h += 0.07 * fbm(p, 5.0, 3, GRAINE + 91)
            return h, {"couture": joint, "point": point, "boudin": boudin, "fronce": fronces, "bras": sur_bras}

        p = self._piece("gambison", "gambison", v, f, fuv, idx, 1080, relief, 3, jeu="corps", densite=0.85)
        return [p]

    def _zone_bras_sommets(self):
        return self._poids("upperarm", "lowerarm")

    # ---- pantalon simulé ------------------------------------------------------------------------------------
    def pantalon(self, cache=None) -> Organique:
        import bpy
        from .etoffes import simule
        c, cf = self.c, self.centre_faces
        bras = self._poids("upperarm", "lowerarm", "hand", *DOIGTS)[c.f].mean(1)
        s = (cf[:, 2] < 101) & (cf[:, 2] > 24) & (bras < 0.3)
        v, f, fuv, idx = extrait(c.v, c.f, s, c.fuv)
        v = lisse_laplace(v, f, 8, 0.5)
        n = normales_sommets(v, tri(f))
        z = v[:, 2]
        v = v + (0.9 + 1.2 * lisse(z, 95, 80) * lisse(z, 24, 40))[:, None] * n
        o = vers_blender("s", v, f)
        m = o.modifiers.new("s", "SUBSURF")
        m.levels = 2
        ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = ev.to_mesh()
        q = np.array([p.vertices[:] for p in me.polygons])
        vs = np.array([x.co[:] for x in me.vertices])
        ev.to_mesh_clear()
        oublie(o)
        if cache is not None and cache.exists():
            r = np.load(cache)["v"]
        else:
            vs = vs + 0.02 * np.random.default_rng(3).normal(size=vs.shape)
            ep = np.maximum(bords(q).astype(float), lisse(vs[:, 2], 96.5, 99))
            r = simule(vs, q, ep, [(lisse_laplace(c.v, c.f, 3, 0.4), c.f)], images=26, retrait=-0.09, masse=0.28,
                       tension=14, cisaille=5, pliage=1.6, qualite=5, epaisseur=0.4)
            if cache is not None:
                np.savez(cache, v=r)
        r = lisse_laplace(r, q, 2, 0.45)
        # version légère : mêmes sommets d'origine, posés sur l'étoffe adoucie
        doux = lisse_laplace(r, q, 14, 0.5)
        bas = doux[: len(v)]
        hv, ht, _, _ = subdivise(r, q, 1)

        def relief(p, nn, att):
            h = 0.02 * fbm(p, 1.6, 3, GRAINE + 95)
            cote = np.exp(-(np.abs(p[:, 1] + 1.0) / 0.10) ** 2) * (np.abs(p[:, 0]) > 11)
            return h - 0.05 * cote, {"couture": cote}
        return self._piece("pantalon", "toile", bas, f, fuv, idx, 960, relief, haute=Maillage(hv, ht), jeu="corps", densite=0.85)


# ---- bottes : une seule modelée, l'autre est son miroir ------------------------------------------------------
class FormeBotte:
    """Surface de la botte gauche : `sec(s, w)`, s de la tige (0) à la pointe (1), w l'angle autour."""
    TAB = np.array([
        # s, avancée le long du pied, hauteur, demi-largeur, demi-hauteur avant, arrière, inclinaison du plan
        (0.00, -0.2, 34.0, 6.9, 6.8, 7.1, 0),
        (0.10, -0.3, 29.0, 6.5, 6.4, 6.7, 0),
        (0.22, -0.4, 22.5, 5.6, 5.5, 5.8, 0),
        (0.34, -0.3, 16.0, 4.75, 4.8, 5.1, 4),
        (0.44, 0.3, 11.2, 4.45, 5.1, 5.3, 18),
        (0.53, 1.9, 7.9, 4.55, 5.5, 6.5, 40),
        (0.62, 5.0, 5.7, 4.65, 4.8, 5.9, 64),
        (0.72, 8.8, 4.4, 4.85, 4.0, 4.6, 80),
        (0.82, 12.9, 3.6, 5.05, 3.30, 3.6, 88),
        (0.91, 16.4, 3.1, 4.75, 2.75, 3.1, 90),
        (0.965, 18.9, 2.8, 3.65, 2.2, 2.8, 92),
        (0.995, 20.2, 2.65, 1.6, 1.2, 1.7, 94),
        (1.00, 20.45, 2.6, 0.15, 0.12, 0.15, 95),
    ])

    def __init__(self, sq):
        self.ch, bal, self.genou = sq["foot_l"], sq["ball_l"], sq["calf_l"]
        self.d = unitaire(np.array([bal[0] - self.ch[0], bal[1] - self.ch[1], 0]))
        self.lat = np.array([-self.d[1], self.d[0], 0])           # vers l'extérieur du pied gauche

    def sec(self, s, w):
        ch, d, lat = self.ch, self.d, self.lat
        av, z, la, ha, hr, inc = interpole(s, self.TAB)
        inc = np.radians(inc)
        e2 = np.cos(inc)[..., None] * d + np.sin(inc)[..., None] * np.array([0, 0, 1.0])
        x, y = np.cos(w), np.sin(w)
        nx = 2.0 + 0.7 * lisse(s, 0.6, 0.8)
        k = (np.abs(x) ** nx + np.abs(y) ** nx) ** (-1 / nx)
        b = np.where(y > 0, ha, hr)
        # revers de tige : le cuir est replié sur cinq centimètres
        repli = 0.42 * lisse(s, 0.088, 0.080)
        c0 = np.array([ch[0], ch[1], 0]) + av[..., None] * d + np.array([0, 0, 1.0]) * z[..., None]
        inc_j = np.clip((z - 8) / (self.genou[2] - 8), 0, 1)
        c0 = c0 + inc_j[..., None] * np.array([self.genou[0] - ch[0], self.genou[1] - ch[1], 0])
        p = c0 + (k * x * (la + repli))[..., None] * lat + (k * y * (b + repli))[..., None] * e2
        sol = 0.9
        p[..., 2] = np.where(p[..., 2] < sol, sol + 0.10 * (p[..., 2] - sol), p[..., 2])
        return p

    @staticmethod
    def bourrelets(s, w):
        """Plis d'affaissement au cou-de-pied et sur la tige."""
        a = 0.50 * np.exp(-((s - 0.42) / 0.09) ** 2) + 0.26 * np.exp(-((s - 0.20) / 0.08) ** 2)
        o = s * 60 + 1.3 * np.sin(w + 0.6) + 0.8 * np.sin(2 * w + 1.9)
        return a * (0.5 + 0.5 * np.sin(o)) ** 1.6


def botte(sq) -> Organique:
    """Botte gauche : tige à revers, plis au cou-de-pied, bout cousu. La droite est son miroir."""
    fo = FormeBotte(sq)
    n_l, n_t = 300, 168

    def monte(nl, nt, fin):
        s = np.linspace(0, 1, nl) if fin else np.array([0, .040, .080, .090, .16, .23, .30, .36, .41, .46, .52, .59, .67, .76, .86, .93, .975, 1.0])
        w = np.linspace(-np.pi / 2, 1.5 * np.pi, nt + 1)
        ss, ww = np.meshgrid(s, w, indexing="ij")
        p = fo.sec(ss, ww)
        n = unitaire(np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)))
        if (n[len(s) // 3, :, :] * (p[len(s) // 3] - p[len(s) // 3].mean(0))).sum() < 0:
            n = -n
        p = p + (fo.bourrelets(ss, ww) * (1.0 if fin else 0.7))[..., None] * n * lisse(p[..., 2], 1.0, 3.0)[..., None]
        k = nt + 1
        i = np.arange(len(s) * k).reshape(len(s), k)
        q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
        t = tri(q)
        v = p.reshape(-1, 3)
        fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        ce = v[t].mean(1) - p.mean(1)[np.minimum(t[:, 0] // k, len(s) - 1)]
        if (fn * ce).sum() < 0:
            t = t[:, ::-1]
        u = (ww + np.pi / 2) / (2 * np.pi) * 32
        uv = np.stack([np.broadcast_to((s * 50.0)[:, None], ss.shape), u], -1).reshape(-1, 2)
        return v, t, uv, ss.ravel(), ww.ravel()

    hv, ht, _, hs, hw = monte(n_l, n_t, True)
    bv, bt, buv, _, _ = monte(0, 12, False)
    haute = Maillage(hv, ht, {"s": hs, "wx": np.cos(hw), "wy": np.sin(hw)})

    def relief(q, n, att):
        s = att["s"]
        # bout rapporté, contrefort du talon et couture de tige
        bout = s - 0.80 - 0.05 * att["wy"]
        emp = np.exp(-(bout / 0.0035) ** 2)
        talon = np.exp(-(((q - fo.ch) @ fo.d + 2.6 - 0.18 * (q[:, 2] - 4)) / 0.11) ** 2) * lisse(q[:, 2], 10.5, 9.8)
        arriere = np.exp(-(att["wx"] / 0.045) ** 2) * (att["wy"] < 0) * lisse(s, 0.50, 0.46)
        fil = (np.exp(-((bout - 0.012) / 0.0022) ** 2) + np.exp(-((bout - 0.021) / 0.0022) ** 2)) * (np.mod(att["wx"] * 9, 0.7) < 0.45)
        rides = cretes(q * [1, 1, 1.7], 1.3, 4, GRAINE + 120)
        plat = lisse(np.abs(s - 0.45), 0.24, 0.03)
        eraf = cretes(q, 0.8, 3, GRAINE + 122) * lisse(s, 0.80, 0.92)
        h = 0.060 * rides * (0.35 + plat) + 0.014 * fbm(q, 0.35, 3, GRAINE + 121) - 0.03 * np.abs(eraf)
        h = h - 0.08 * emp - 0.07 * talon + 0.09 * arriere + 0.05 * np.clip(fil, 0, 1) + 0.10 * lisse(bout, 0.0, 0.004)
        sol = lisse(q[:, 2], 2.6, 2.0)
        return h, {"rides": rides, "couture": np.clip(fil + 0.5 * arriere, 0, 1), "creux": np.maximum(np.maximum(emp, talon), sol),
                   "revers_cuir": lisse(s, 0.086, 0.082), "pointe": lisse(s, 0.84, 0.95)}

    return Organique("botte_l", "cuir_botte", haute, bv, bt, buv[bt], relief, None, jeu="armure", densite=0.9)


def semelle(sq) -> Plaque:
    """Semelle débordante, clouée ; son chant se voit à chaque pas."""
    fo = FormeBotte(sq)
    dehors = [(-7.3, 0.0), (-6.4, 3.1), (-2.0, 4.6), (4, 4.6), (9.5, 5.2), (13.5, 5.6), (17.6, 4.8), (20.4, 2.6)]
    dedans = [(21.4, -0.2), (20.6, -2.9), (17.6, -4.8), (13.0, -5.4), (8, -4.7), (3, -4.4), (-2, -4.4), (-6.4, -2.9)]
    o = np.array([fo.ch[0], fo.ch[1], 1.05])
    s = Surface(lambda u, v: o + np.asarray(v)[..., None] * fo.d + np.asarray(u)[..., None] * fo.lat + 0.9 * lisse(v, 16.0, 22.0)[..., None] * np.array([0, 0, 1.0]))
    _, _, _, n = s.repere(np.zeros(1), np.zeros(1))
    if n[0, 2] < 0:
        s.signe = -1.0
    c = Contour(courbe([(b, a) for a, b in dehors + dedans], 0.2))

    def rel(u, v, d, s_, p):
        return 0.03 * cretes(p, 0.8, 3, GRAINE + 125), {"creux": lisse(d, 0.8, 1.2), "semelle": np.ones(len(u))}
    return Plaque("semelle_l", s, c, "cuir_botte", rel, epaisseur=1.9, arrondi=0.30, pas_bord=4.2, pas_int=30.0, tol_bord=0.16, levre=1.0, jeu="armure", densite=0.7)


def sangles_botte(sq) -> list[Plaque]:
    """Deux sangles à boucle, sur la cheville et le cou-de-pied."""
    fo = FormeBotte(sq)
    r = []
    for k, (s0, ds, large, wb) in enumerate(((0.335, 0.020, 2.5, 0.25), (0.505, -0.075, 2.3, 0.45))):
        w = np.linspace(-np.pi / 2, 1.5 * np.pi, 97)
        ce = fo.sec(s0 + ds * np.sin(w), w)
        l = np.linalg.norm(np.diff(ce, axis=0), axis=1).sum()
        vs = np.linspace(-0.9 * large, 0.9 * large, 13)
        g = np.stack([fo.sec(s0 + ds * np.sin(w) + v / 50.0, w) for v in vs], 1)
        nn = unitaire(np.cross(np.gradient(g, axis=0), np.gradient(g, axis=1)))
        if (nn[0] * (g[0] - g.mean((0, 1)))).sum() < 0:
            nn = -nn
        g = g + 0.62 * nn
        su = SurfaceGrille(g, 0.0, vs[0], l / 96, vs[1] - vs[0])
        _, _, _, n = su.repere(np.array([l / 4]), np.zeros(1))
        if n[0] @ nn[24, 6] < 0:
            su.signe = -1.0
        us = np.linspace(0.02, l - 0.02, 50)
        m = large / 2
        c = Contour(np.concatenate([np.column_stack([us, 0 * us - m]), np.column_stack([us[::-1], 0 * us + m])]))
        ub = (wb * np.pi + np.pi / 2) / (2 * np.pi) * l

        def rel(u, v, d, s_, p, ub=ub, m=m):
            x, y = np.abs(u - ub), np.abs(v)
            cadre = np.maximum(x / 1.75, y / (m * 1.08))
            bo = lisse(np.abs(cadre - 0.84), 0.17, 0.11)
            ard = lisse(y, 0.20, 0.10) * lisse(x, 1.7, 1.5)
            bo = np.maximum(bo, ard)
            trou = np.hypot(np.mod(u - ub, 1.5) - 0.75, v) * lisse(u - ub, 1.9, 2.1)
            tr = lisse(trou, 0.20, 0.13) * (u - ub > 2.0) * (u - ub < 9)
            fil = np.exp(-((d - 0.26) / 0.05) ** 2) * (np.mod(u, 0.6) < 0.38) * (1 - bo)
            rides = cretes(p, 0.9, 4, GRAINE + 127)
            return 0.03 * rides + 0.24 * bo - 0.14 * tr + 0.035 * fil, {"rides": rides, "clou": bo, "couture": fil, "creux": tr}
        r.append(Plaque(f"sangle_botte_{k + 1}_l", su, c, "cuir", rel, epaisseur=0.34, arrondi=0.12, pas_bord=4.4, pas_int=30.0, tol_bord=0.12, levre=0.0,
                        jeu="armure", densite=0.95))
    return r


# ---- écharpe ----------------------------------------------------------------------------------------------------
def echarpe(sq) -> list[Organique]:
    """Deux tours de laine qui se croisent autour du cou. Il a froid."""
    return [_tour_echarpe("echarpe_bas", 1.05, -0.9, 0.10, 0.0, 0.92, 540), _tour_echarpe("echarpe_haut", 0.90, 1.9, -0.16, 2.1, 0.80, 470)]


def _tour_echarpe(nom, ampleur, monte_z, penche, phase, epais, triangles) -> Organique:
    c0 = np.array([0.0, 0.1, 151.8 + monte_z])

    def forme(a, w, fin=True):
        """a : angle le long des tours (0 à 2 pi) ; w : angle de la section."""
        # section : large bande repliée, plus haute derrière et tombante devant
        larg = (3.5 + 0.5 * np.cos(a) + 0.45 * np.sin(2 * a + 0.8 + phase)) * epais
        ep = (2.2 + 0.30 * np.sin(3 * a + phase)) * epais
        cx = ampleur * (8.6 + 0.5 * np.cos(2 * a)) * np.sin(a)
        cy = -ampleur * (8.9 + 0.7 * np.cos(a)) * np.cos(a)
        cz = -1.3 * np.cos(a) + penche * cx + 0.40 * np.cos(2 * a + 0.6 + phase)
        n = np.stack([np.sin(a), -np.cos(a), np.zeros_like(a)], -1)
        m = np.stack([0.30 * np.sin(a), -0.30 * np.cos(a), -np.ones_like(a)], -1)   # vers le bas et le dehors
        m = unitaire(m)
        ro = 1.0
        if fin:
            tors = w * 1.0 + 1.6 * np.sin(a + 0.4 + phase) + 0.7 * np.sin(3 * a + 2 * phase)
            plis = 0.0
            for k, amp, dec in ((5, 0.30, 0.0), (9, 0.17, 1.7), (14, 0.08, 0.4)):
                plis = plis + amp * np.abs(np.sin(k * tors / 2 + dec + 0.9 * np.sin(2 * a + k)))
            ro = 1.0 + 0.55 * (plis - 0.30)
        p = c0 + np.stack([cx, cy, cz], -1) + (ro * ep * np.cos(w))[..., None] * n + (ro * larg * np.sin(w))[..., None] * m
        # la partie basse s'évase sur les épaules
        bas = np.clip(np.sin(w), 0, 1) ** 2
        p = p + (2.1 * epais * bas)[..., None] * n + np.array([0, 0, 1.0]) * (0.9 * bas * np.abs(np.sin(a)))[..., None]
        return p

    def monte(na, nw, fin):
        a = np.linspace(0, 2 * np.pi, na + 1)
        w = np.linspace(0, 2 * np.pi, nw + 1)
        aa, ww = np.meshgrid(a, w, indexing="ij")
        p = forme(aa, ww, fin)
        k = nw + 1
        i = np.arange((na + 1) * k).reshape(na + 1, k)
        q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        t = tri(q)
        v = p.reshape(-1, 3)
        ce = v[t].mean(1) - np.repeat(p.mean(1), k, 0)[t[:, 0]]
        fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        if (fn * ce).sum() < 0:
            t = t[:, ::-1]
        uv = np.stack([aa * 9.5, ww * 3.3], -1).reshape(-1, 2)
        return v, t, uv
    hv, ht, huv = monte(420, 200, True)
    # la version légère est la forme plissée elle-même, réduite : la silhouette garde ses plis
    mv, mt, muv = monte(150, 72, True)
    bv, bt, buv, _ = reduit(mv, mt, muv, mt, triangles)
    haute = Maillage(hv, ht, {"long": huv[:, 0], "travers": huv[:, 1]})

    def relief(p, n, att):
        # tricot : colonnes de mailles en V, un peu irrégulières
        l = att["long"] + 0.10 * fbm(p, 2.0, 2, GRAINE + 142 + int(9 * phase))
        w = att["travers"] + 0.12 * fbm(p, 2.5, 2, GRAINE + 143)
        x = w / 0.62
        col = 2 * np.abs(x - np.floor(x) - 0.5)                 # 1 entre deux colonnes, 0 au milieu
        y = l / 0.44 + 0.62 * (1 - col)
        brin = np.abs(np.sin(np.pi * y))
        maille = (1 - col ** 2.2) * (0.35 + 0.65 * brin ** 0.8)
        tour = w / (2 * np.pi * 3.3)
        raie = np.exp(-((np.mod(tour * 4, 1.0) - 0.5) / 0.09) ** 2) * (np.mod(np.floor(tour * 4), 2) == 0)
        return 0.115 * (maille - 0.5) + 0.03 * fbm(p, 0.8, 3, GRAINE + 141), {"maille": maille, "raie": raie}
    return Organique(nom, "laine", haute, bv, bt, buv, relief, None, jeu="corps", densite=0.9)
