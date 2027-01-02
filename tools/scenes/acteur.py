"""Faire jouer un corps : des mains, des pieds et un regard placés dans le monde, et les os qui suivent.

Le moteur des attaques (tools/vfx/gestes.py) part d'une arme ; celui-ci part de ce que la personne touche et regarde.
Il ne connaît que la place des articulations au repos : le même jeu se cuit pour n'importe quel corps au format de Manny.

Repère d'Unreal en mètres : X devant, Y à droite, Z en haut. Dans une scène : X est, Y sud, Z en haut, sol à zéro.
"""
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vfx"))
from gestes import Corps, base, part, rx, ry, rz, unit  # noqa: E402

DOIGTS = ("thumb", "index", "middle", "ring", "pinky")
# Flexion de chaque phalange en degrés (trois par doigt), pouce compris ; dernier nombre : écart entre les doigts.
MAINS = {
    "repos": ((12, 14, 12), (18, 24, 14), (22, 28, 16), (26, 32, 18), (30, 36, 20), 3),
    "plate": ((4, 4, 2), (3, 4, 2), (3, 4, 2), (4, 5, 3), (5, 6, 4), 6),
    "ouverte": ((-8, 0, 0), (2, 6, 4), (4, 8, 5), (6, 10, 6), (8, 12, 8), 12),
    "corde": ((34, 34, 30), (62, 78, 42), (66, 82, 44), (70, 84, 46), (74, 86, 48), 1),
    "poing": ((36, 42, 40), (78, 92, 56), (82, 94, 58), (84, 96, 60), (86, 96, 60), 0),
    "anse": ((30, 30, 24), (66, 80, 40), (70, 84, 42), (74, 84, 44), (70, 78, 40), 0),
    "pince": ((26, 20, 14), (46, 46, 20), (52, 54, 26), (62, 66, 36), (68, 72, 40), 2),
    "plume": ((24, 26, 18), (48, 38, 12), (56, 50, 22), (66, 70, 40), (72, 76, 44), 0),
    "pointe": ((26, 34, 30), (4, 6, 4), (76, 90, 50), (80, 92, 52), (82, 92, 52), 0),
    "verre": ((20, 24, 16), (40, 46, 26), (42, 48, 28), (44, 50, 30), (46, 52, 32), 4),
    "violon": ((16, 20, 10), (42, 60, 40), (40, 62, 42), (38, 62, 42), (34, 58, 40), 6),
    "coupe": ((2, 10, 12), (16, 26, 18), (18, 28, 20), (20, 30, 22), (26, 34, 24), 5),
    "couvre": ((16, 20, 14), (30, 44, 26), (33, 47, 28), (36, 50, 30), (40, 52, 32), 4),
    "paume": ((-4, 6, 4), (10, 14, 8), (12, 16, 10), (14, 18, 12), (18, 20, 14), 8),
}


def doux(x):
    x = min(max(x, 0.), 1.)
    return x * x * (3 - 2 * x)


def rampe(t, a, b):
    """0 avant a, 1 après b, départ et arrivée en douceur."""
    return doux((t - a) / (b - a)) if b > a else float(t >= b)


def cloche(t, a, b, c, d):
    return rampe(t, a, b) * (1 - rampe(t, c, d))


def suite(t, cles):
    """Valeur à t d'une liste [(instant, valeur), …], en douceur entre deux clés. Valeur : nombre, vecteur."""
    if t <= cles[0][0]:
        return np.asarray(cles[0][1], float)
    for (a, x), (b, y) in zip(cles, cles[1:]):
        if t <= b:
            return np.asarray(x, float) + (np.asarray(y, float) - np.asarray(x, float)) * doux((t - a) / (b - a))
    return np.asarray(cles[-1][1], float)


def regards(t, cles, oeil=.07, tete=.42):
    """Suite de points regardés [(instant, point), …] : l'œil saute, la tête suit. Rend (point pour l'œil, point pour la tête)."""
    k = max([i for i, (a, _) in enumerate(cles) if a <= t], default=0)
    but = np.asarray(cles[k][1], float)
    if k == 0:
        return but, but
    avant = np.asarray(cles[k - 1][1], float)
    d = t - cles[k][0]
    return avant + (but - avant) * doux(d / oeil), avant + (but - avant) * doux((d - .05) / tete)


def remous(t, graine, f=.22):
    """Petit balancement qui ne se répète pas : trois valeurs entre -1 et 1."""
    g = graine * 12.9898
    return np.array([math.sin(2 * math.pi * f * t * q + g * p) * .62 + math.sin(2 * math.pi * f * 1.83 * t * q + g * p * 1.7 + 1.1) * .38 for p, q in ((1., 1.), (2.3, .87), (3.1, 1.13))])


def axe_angle(a, deg):
    a = unit(np.asarray(a, float))
    s, c = math.sin(math.radians(deg)), math.cos(math.radians(deg))
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + s * k + (1 - c) * k @ k


def lacet(v):
    return math.degrees(math.atan2(v[1], v[0]))


def bras_bas(u, r, sg, e=1.):
    """Le bras le long du corps, comme prise de départ."""
    return {"p": u + r @ (np.array([.09, sg * .24, .80]) * e), "doigts": r @ np.array([.18, 0, -1]), "paume": r @ np.array([-.1, -sg, 0]), "coude": r @ np.array([-.9, sg * .5, 0])}


def fondre(a, b, k):
    """Entre deux prises de main."""
    if k <= 0:
        return a
    if k >= 1:
        return b
    r = {"p": np.asarray(a["p"]) + (np.asarray(b["p"]) - np.asarray(a["p"])) * k}
    for c in ("doigts", "paume", "pouce", "coude"):
        if c in a and c in b:
            r[c] = np.asarray(a[c], float) * (1 - k) + np.asarray(b[c], float) * k
    for c in ("doigts", "paume", "pouce", "coude"):
        if c not in r and (c in a or c in b):
            q = a if (c in a and k < .5) or c not in b else b
            if c in q:
                r[c] = np.asarray(q[c], float)
    return r


class Acteur(Corps):
    def __init__(self, repos):
        super().__init__({k: v for k, v in repos.items()})
        j = self.j
        self.taille = j["head"][2] / .905
        self.e = self.taille / 1.75
        self.mains = {}
        for c, s in (("r", 1), ("l", -1)):
            if f"index_01_{c}" in j:
                f = unit(j[f"middle_01_{c}"] - j[f"hand_{c}"])
                t = j[f"index_01_{c}"] - j[f"pinky_01_{c}"]
                centre = j[f"hand_{c}"] * .36 + j[f"middle_01_{c}"] * .64
            else:
                f = unit(j[f"hand_{c}"] - j[f"lowerarm_{c}"])
                t = np.array([1., 0, 0])
                centre = j[f"hand_{c}"] + f * .068 * self.e
            t = unit(t - f * (f @ t))
            n = np.cross(f, t)
            n = n * np.sign(n @ np.array([.1, -s, -1.]))      # au repos, la paume regarde la cuisse
            self.mains[c] = (np.stack([f, n, t], 1), centre + n * .012 * self.e)
        self.sol = {c: j[f"ball_{c}"][2] for c in "rl"}
        self.bras = {c: float(np.linalg.norm(j[f"upperarm_{c}"] - j[f"lowerarm_{c}"]) + np.linalg.norm(j[f"lowerarm_{c}"] - j[f"hand_{c}"])) for c in "rl"}

    def main(self, c, doigts=None, paume=None, pouce=None):
        """Rotation d'une main d'après deux directions du monde : où vont les doigts, où regarde la paume, où pointe le pouce."""
        m0 = self.mains[c][0]
        s = np.sign(np.linalg.det(m0))
        if doigts is not None and paume is not None:
            f = unit(np.asarray(doigts, float))
            n = np.asarray(paume, float)
            n = unit(n - f * (n @ f))
            t = np.cross(f, n) * s
        elif pouce is not None and paume is not None:
            n = unit(np.asarray(paume, float))
            t = np.asarray(pouce, float)
            t = unit(t - n * (t @ n))
            f = np.cross(n, t) * s
        else:
            t = unit(np.asarray(pouce, float))
            f = np.asarray(doigts, float)
            f = unit(f - t * (f @ t))
            n = np.cross(t, f) * s
        return np.stack([f, n, t], 1) @ m0.T

    def jouer(self, p):
        """Pose complète. Rend (rotations, places) par os, dans le monde, et l'écart de chaque main ou pied à son but.

        p : ici (x, y, z), cap ; bassin (avant, droite, haut) ; tour, buste (lacet, penché, incliné) ; regard, oeil (points) ;
        d, g : mains {"p", "r" | "doigts"+"paume"…, "coude"} ou rien, et alors le bras pend ; main_d, main_g : forme des doigts ;
        pied_d, pied_g : {"p" (x, y, z) de l'avant du pied, "cap", "talon"} ou rien, et alors le pied reste sous la hanche ;
        siege : hauteur de ce sur quoi la personne est assise.
        """
        r, x, manque, loin = self._jouer(p, None)
        aide = np.zeros(3)
        for _ in range(3):               # une main trop courte : le buste se penche, le bassin suit, comme on ferait soi-même
            v = [q for q in loin if q @ q > 1e-4]
            if not v or p.get("raide"):
                break
            aide = aide + np.sum(v, 0) * .8
            n = np.linalg.norm(aide)
            aide = aide * min(1., .17 * self.e / n)
            r, x, manque, loin = self._jouer(p, aide)
        return r, x, manque

    def _jouer(self, p, aide):
        j, e, r, x = self.j, self.e, {}, {}
        cap = rz(p.get("cap", 0))
        ici = np.asarray(p.get("ici", (0, 0, 0)), float)
        b = np.asarray(p.get("bassin", (0, 0, 0)), float) * e
        plus = np.zeros(3)
        if aide is not None:
            a = cap.T @ aide
            b = b + a * [.35, .35, .30]
            plus = np.array([0, math.degrees(a[0] * .65 / (.44 * e)), -math.degrees(a[1] * .65 / (.44 * e))])
        r["pelvis"] = cap @ rz(0) @ self._tour(p.get("tour", (0, 0, 0)))
        hanche = j["pelvis"][2] if "siege" not in p else p["siege"] + .095 * e       # assis : le bassin se pose, quelle que soit la taille
        x["pelvis"] = ici + cap @ (np.array([j["pelvis"][0], 0, hanche]) + b)
        souffle = math.sin(2 * math.pi * p.get("souffle", 0)) * p.get("effort", .5)
        bu = np.asarray(p.get("buste", (0, 0, 0)), float) + [0, -1.1 * souffle, 0] + plus
        tors = r["pelvis"].T @ cap @ self._tour(bu)
        for nom, avant, k in (("spine_01", "pelvis", .30), ("spine_02", "spine_01", .66), ("spine_03", "spine_02", 1.)):
            x[nom] = x[avant] + r[avant] @ (j[nom] - j[avant])
            r[nom] = r["pelvis"] @ part(tors, k)
        poitrine = r["spine_03"]
        x["neck_01"] = x["spine_03"] + poitrine @ (j["neck_01"] - j["spine_03"])
        self._tete(p, cap, r, x)
        manque, loin = {}, []
        for c, s, nom in (("r", 1, "d"), ("l", -1, "g")):
            loin.append(self._bras(c, s, p.get(nom), p.get("main_" + nom, "repos"), p, cap, r, x, manque))
            self._jambe(c, s, p.get("pied_" + nom), cap, ici, r, x, manque)
        return r, x, manque, loin

    @staticmethod
    def _tour(v):
        return rz(v[0]) @ ry(v[1]) @ rx(v[2])

    def _tete(self, p, cap, r, x):
        j = self.j
        poitrine = r["spine_03"]
        ou = p.get("regard")
        plus = self._tour(p.get("tete", (0, 0, 0)))
        face = x["neck_01"] + poitrine @ (j["head"] - j["neck_01"]) + np.array([0, 0, .07 * self.e])
        if ou is not None:
            d = poitrine.T @ unit(np.asarray(ou, float) - face)
            la = np.clip(math.degrees(math.atan2(d[1], d[0])), -78, 78)
            ha = np.clip(math.degrees(math.asin(np.clip(d[2], -1, 1))), -48, 52)
            vers = poitrine @ rz(la * .88) @ ry(-ha * .82) @ rx(la * .05)
        else:
            vers = poitrine
        r["head"] = vers @ plus
        r["neck_01"] = poitrine @ part(poitrine.T @ r["head"], .45)
        x["head"] = x["neck_01"] + r["neck_01"] @ (j["head"] - j["neck_01"])
        oeil = p.get("oeil", ou)
        for c in "rl":
            n = f"oeil_{c}"
            if n not in j:
                continue
            x[n] = x["head"] + r["head"] @ (j[n] - j["head"])
            if oeil is None:
                r[n] = r["head"]
                continue
            d = r["head"].T @ unit(np.asarray(oeil, float) - x[n])
            la = np.clip(math.degrees(math.atan2(d[1], max(d[0], .05))), -30, 30)
            ha = np.clip(math.degrees(math.asin(np.clip(d[2], -1, 1))), -24, 20)
            r[n] = r["head"] @ rz(la) @ ry(-ha)

    def _bras(self, c, s, but, forme, p, cap, r, x, manque):
        j, e = self.j, self.e
        poitrine = r["spine_03"]
        cl, ep, co, ma = (n + c for n in ("clavicle_", "upperarm_", "lowerarm_", "hand_"))
        x[cl] = x["spine_03"] + poitrine @ (j[cl] - j["spine_03"])
        m0, creux = self.mains[c]
        if but is None:      # le bras pend, un peu en avant et plié d'un rien, et balance avec le corps
            bal = np.broadcast_to(np.asarray(p.get("ballant", 0.), float), 2)
            av = math.radians(bal[0] * .8 + 6)
            l_ = self.bras[c] * .968
            bas = np.array([math.sin(av) * l_, s * (.055 * e + .01 * bal[1]), -math.cos(av) * l_])
            but = {"p": x[cl] + poitrine @ (j[ep] - j[cl]) + cap @ (bas + np.array([.14, 0, -1.]) * .068 * e), "doigts": cap @ np.array([.16 + .01 * bal[0], s * .02, -1.]), "paume": cap @ np.array([-.18, -s, 0.]), "coude": cap @ np.array([-.9, s * .5, 0.])}
        rm = but["r"] if "r" in but else self.main(c, but.get("doigts"), but.get("paume"), but.get("pouce"))
        poignet = np.asarray(but["p"], float) - rm @ (creux - j[ma])
        local = poitrine.T @ (poignet - x[cl]) / e
        loin = np.clip((np.linalg.norm(local) - .42) / .25, 0, 1)
        haut, avant = local[2] / (np.linalg.norm(local) + 1e-6), local[0] / (np.linalg.norm(local) + 1e-6)
        ep_ = p.get("epaules", 0.)
        r[cl] = poitrine @ rz(-s * (avant * 22 * loin + 2)) @ rx(-s * np.clip(haut * 30 * loin + 5 + ep_, -6, 34))
        x[ep] = x[cl] + r[cl] @ (j[ep] - j[cl])
        pole = np.asarray(but.get("coude", cap @ np.array([-.45, s * .55, -.9])), float)
        r1, r2, coude, bout, manque[ma] = self.deux_os((ep, co, ma), x[ep], poignet, pole, np.array([1., 0, 0]))
        # la main tourne : l'avant-bras prend la moitié de la torsion, le haut du bras un dixième
        axe = unit(bout - coude)
        rel = r2.T @ rm
        ax0 = unit(j[ma] - j[co])
        tors = math.degrees(2 * math.atan2(self._quat(rel)[:3] @ ax0, self._quat(rel)[3]))
        tors = (tors + 180) % 360 - 180
        r[co] = axe_angle(axe, tors * .5) @ r2
        r[ep] = axe_angle(unit(coude - x[ep]), tors * .1) @ r1
        r[ma], x[co], x[ma] = rm, coude, bout
        self._doigts(c, forme, r, x)
        return poignet - bout

    @staticmethod
    def _quat(m):
        t = np.trace(m)
        if t > 0:
            q = math.sqrt(t + 1) * 2
            v = np.array([(m[2, 1] - m[1, 2]) / q, (m[0, 2] - m[2, 0]) / q, (m[1, 0] - m[0, 1]) / q, q / 4])
        else:
            i = int(np.argmax(np.diag(m)))
            j, k = (i + 1) % 3, (i + 2) % 3
            q = math.sqrt(max(1 + m[i, i] - m[j, j] - m[k, k], 1e-12)) * 2
            v = np.zeros(4)
            v[i], v[3], v[j], v[k] = q / 4, (m[k, j] - m[j, k]) / q, (m[j, i] + m[i, j]) / q, (m[k, i] + m[i, k]) / q
        return v if v[3] >= 0 else -v

    def _doigts(self, c, forme, r, x):
        """Les phalanges se plient vers la paume. forme : un nom de MAINS, ou (nom, nom, mélange)."""
        j = self.j
        if f"index_01_{c}" not in j:
            return
        if isinstance(forme, tuple):
            a, b, k = MAINS[forme[0]], MAINS[forme[1]], forme[2]
            f = [[u + (v - u) * k for u, v in zip(q, w)] if np.ndim(q) else q + (w - q) * k for q, w in zip(a, b)]
        else:
            f = MAINS[forme]
        m0, _ = self.mains[c]
        n0, t0, f0 = m0[:, 1], m0[:, 2], m0[:, 0]
        rm, xm = r[f"hand_{c}"], x[f"hand_{c}"]
        for i, d in enumerate(DOIGTS):
            o = [f"{d}_0{k}_{c}" for k in (1, 2, 3)]
            d0 = unit(j[o[1]] - j[o[0]])
            if d == "thumb":
                pli = unit(np.cross(d0, unit(n0 * .55 - t0 * .85)))      # le pouce se ferme par-dessus la paume
            else:
                pli = unit(np.cross(d0, n0))
            av_r, av_x, av_j = rm, xm, j[f"hand_{c}"]
            for k in range(3):
                local = axe_angle(pli, f[i][k])
                if k == 0 and d != "thumb":
                    local = axe_angle(np.cross(f0, t0), f[5] * (1.5 - (i - 1))) @ local
                x[o[k]] = av_x + av_r @ (j[o[k]] - av_j)
                r[o[k]] = av_r @ local
                av_r, av_x, av_j = r[o[k]], x[o[k]], j[o[k]]

    def _jambe(self, c, s, pied, cap, ici, r, x, manque):
        j, e = self.j, self.e
        h, g, a, o = (n + c for n in ("thigh_", "calf_", "foot_", "ball_"))
        pied = pied or {}
        la = pied.get("cap")
        face = cap if la is None else rz(la)
        ou = pied.get("p")
        if ou is None:
            ou = ici + cap @ np.array([j[o][0] - .02, s * .105 * e, 0])
            face = cap @ rz(s * 9) if la is None else face
        talon = pied.get("talon", 0)
        orteil = np.asarray(ou, float) + np.array([0, 0, self.sol[c]])
        ouvre = math.atan2(j[o][1] - j[a][1], j[o][0] - j[a][0])      # le pied de repos est un peu ouvert
        rf = face @ ry(talon) @ rx(pied.get("bord", 0)) @ rz(-math.degrees(ouvre))
        x[h] = x["pelvis"] + r["pelvis"] @ (j[h] - j["pelvis"])
        but = orteil + rf @ (j[a] - j[o])
        genou = pied.get("genou")
        avant = face[:, 0] * .75 + r["pelvis"][:, 0] * .4 + np.array([0, 0, .2]) if genou is None else np.asarray(genou, float)
        r[h], r[g], x[g], x[a], manque[a] = self.deux_os((h, g, a), x[h], but, avant, np.array([-1., 0, 0]))
        r[a] = rf
        x[o] = x[a] + rf @ (j[o] - j[a])
        r[o] = face @ rz(-math.degrees(ouvre)) if talon > 0 else rf


def matrices(acteur, r, x, noms):
    """[os, 3, 4] : ce que devient un point du corps au repos."""
    m = np.zeros((len(noms), 3, 4))
    for k, o in enumerate(noms):
        m[k, :, :3] = r[o]
        m[k, :, 3] = x[o] - r[o] @ acteur.j[o]
    return m
