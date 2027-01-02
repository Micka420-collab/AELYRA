"""Oréa vue de la mer, pour l'aperçu : la tête et le cou levés, le rebord de la carapace sous le quai, l'eau qui en tombe, la Longue Jetée.

La tête est celle du 30 décembre (tete_orea.py la lit et l'allège), mise à sa vraie taille, 320 m du museau à la nuque, et posée à 1 440 m de la dernière caméra :
quand la caméra recule, le quai rapetisse et elle non. C'est à cela que l'on voit qu'elle est immense.
Ce que le fil des Titans livrera la remplacera dans Unreal. Repère de la scène : x est, y sud, z en haut, planches à zéro.
"""
import json
import math

import numpy as np

import decor as D
import rendu as R
from acteur import cloche, rampe

HAUT = np.array([0, 0, 1.])
G = 9.81
TAILLE = 4.9                         # la tête du 30 décembre mesurait 65 m
MODELE, LIEU = np.array([-290., 48., -11.5]), np.array([-1447., -111., 172.])          # le centre de la tête, dans son fichier puis dans la scène
CAP_MODELE, CAP = 70., 56.           # degrés au sud de l'ouest
PLONGE = 235.                        # m : le cou descend de la tête à la mer
COU = np.array([(-137, 7.5, -35), (-164, 1.5, -40), (-200, -10, -43), (-236, -19, -44), (-262, -12, -40), (-281, 8, -30), (-287, 30, -18), (-290, 48, -11.5), (-300, 78, -9)], float)
BORD = np.array([(-760, -330), (-560, -250), (-400, -160), (-300, -86), (-240, -30), (-208, 6), (-194, 18), (-181, 22), (-171, 18.5), (-163, 12.5), (-152, 11), (-140, 11), (-130, 12.5), (-122, 19), (-110, 25), (-92, 26.5), (-64, 29), (-36, 35), (-6, 47), (34, 60), (80, 68), (130, 66)], float)
JETEE = np.array([(-132.0, 32.05), (-127.67, 105.17), (-141.98, 184.69), (-126.89, 252.26), (-146.3, 331.18), (-133.48, 405.21), (-148.83, 491.48)], float)
MATS = ((-129.4, 45.8), (-127.7, 73.2), (-126.3, 98.5), (-131.4, 136.4), (-141.1, 169.8), (-139.6, 205.0), (-131.0, 240.0), (-130.9, 275.0), (-139.9, 312.0))
TABLIER = -6.1
BARQUE = (-392., 32.)


def courbe(p, pas):
    """Une courbe lisse par ces points, à pas constant."""
    p = np.asarray(p, float)
    q = np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
    u = np.linspace(0, 1, 40, endpoint=False)[:, None]
    c = np.concatenate([.5 * (2 * q[i] + (q[i + 1] - q[i - 1]) * u + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * u ** 2 + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * u ** 3) for i in range(1, len(p))] + [p[-1:]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    w = np.linspace(0, s[-1], max(int(s[-1] / pas), 2) + 1)
    return np.stack([np.interp(w, s, c[:, k]) for k in range(p.shape[1])], 1), w


def _grille(v, c, m, ferme=False):
    """Un tissu de points (n, k, 3) en maillage, normales lissées."""
    n, k = v.shape[:2]
    a = np.gradient(v, axis=0)
    b = np.gradient(v, axis=1)
    q = np.cross(a, b)
    q /= np.linalg.norm(q, axis=-1, keepdims=True) + 1e-9
    i = np.arange(n * k).reshape(n, k)
    t = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    return D.maille(v.reshape(-1, 3), q.reshape(-1, 3), c.reshape(-1, 3), m, np.concatenate([t[:, :3], t[:, [0, 2, 3]]]))


class Large:
    """Ce que l'on ne voit que du large."""

    def __init__(self, atelier, sc):
        self.sc, self.mer, self.at, self.brins = sc, sc.mer, atelier, []
        f = atelier / "titan" / "tete.npz"
        self.tete = self._tete(np.load(f)) if f.exists() else None
        self.chutes = self._sources()

    # -- ce qui ne bouge pas
    def fixe(self):
        return [self.rebord(), *self.jetee(), *self.barque()]

    def rebord(self):
        """Les écailles du bord, chacune posée sur la suivante : ses lignes de croissance, son arête usée, la mousse dessus, le sel au ras de l'eau."""
        g = np.random.default_rng(80027)
        p, s = courbe(BORD, .4)
        T = np.gradient(p, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        N = np.stack([-T[:, 1], T[:, 0]], 1)
        N *= np.sign((N @ np.array([0, 1.])).sum())
        bornes = np.cumsum(np.r_[0, g.uniform(10.5, 16, 200)])
        self.joints = [float(b) for b in bornes if 3 < b < s[-1] - 3]
        k = np.searchsorted(bornes, s, "right") - 1
        u = (s - bornes[k]) / (bornes[k + 1] - bornes[k])
        bas = self.mer - 1.6
        prof = np.array([(-16, -1.0), (-9, -1.15), (-4, -1.35), (-1.6, -1.55), (-.5, -1.85), (.15, -2.25), (.55, -2.75), (.75, -3.3), (.62, -3.9), (.2, -4.5), (-.5, -5.1), (-1.4, -5.7), (-2.3, -6.2), (-3.1, -6.7), (-3.6, -7.3), (-3.8, bas)])
        fin = np.linspace(0, len(prof) - 1, 46)
        prof = np.stack([np.interp(fin, np.arange(len(prof)), prof[:, i]) for i in (0, 1)], 1)
        joint = np.exp(-(np.minimum(u, 1 - u) * 13 / .55) ** 2)
        lit = g.normal(0, 1, 97)
        bruit = lambda x, e: np.interp((x / e) % 96, np.arange(97), lit)
        v = np.zeros((len(p), len(prof), 3))
        c = np.zeros_like(v)
        for j, (o, z) in enumerate(prof):
            dehors = np.clip((o + 15) / 10., 0, 1)
            cernes = np.sin(6.2832 * (np.abs(u - .46) * 13 + .35 * bruit(s, 3.1) - .22 * z) / .85) * .10 * dehors
            r = o - 1.15 * joint * dehors + .35 * np.sin(np.pi * u) * dehors + .28 * (u - .5) * dehors + cernes + .13 * bruit(s + 11 * z, 1.9) + .06 * bruit(s * 1.7 + 5 * z, .8)
            v[:, j, :2] = p + N * r[:, None]
            v[:, j, 2] = z + .22 * bruit(s, 7.) * dehors + .34 * np.sin(np.pi * u) * dehors - .45 * joint * dehors + .9 * cernes * (o < 0)
            corne = np.array([.105, .088, .068]) * (1 + .7 * np.clip(cernes[:, None] * 8, -1, 1)) * (.85 + .2 * bruit(s, .9))[:, None].clip(.5, 1.5)
            mousse = np.clip((1.3 * joint + .35 * bruit(s + 3 * j, 2.3) - .15) * np.clip((z + 3.1) / .9, 0, 1), 0, 1)[:, None]
            algue = np.clip((self.mer + 2.0 - z) / 1.2 + .3 * bruit(s, 1.3), 0, 1)[:, None]
            sel = (np.clip(1 - np.abs(z - self.mer - 1.35) / .38, 0, 1) * np.clip(.35 + bruit(s, .7), 0, 1))[:, None]
            q = corne * (1 - mousse) + np.array([.034, .050, .014]) * mousse
            q = q * (1 - algue) + np.array([.010, .020, .012]) * algue
            c[:, j] = (q * (1 - sel) + np.array([.24, .23, .19]) * sel) * (1 - .55 * joint * dehors)[:, None]
        self.levre = (s, p, N)
        return _grille(v, c, R.TITAN)

    def jetee(self):
        """La Longue Jetée, telle que le fil du décor la pose : un tablier, ses pieux, un falot de loin en loin."""
        p, s = courbe(JETEE, 2.0)
        k = s < 300
        p, s = p[k], s[k]
        T = np.gradient(p, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        N = np.stack([-T[:, 1], T[:, 0]], 1)
        f = []
        for a, b, z, e in ((-2.2, 2.2, TABLIER, .22),):
            q = [np.concatenate([p + N * o, np.full((len(p), 1), h)], 1) for o, h in ((a, z - e), (a, z), (b, z), (b, z - e))]
            f.append(_grille(np.stack(q, 1), np.tile(np.array(D.B1) * .8, (len(p), 4, 1)), R.BOIS))
        for i in range(0, len(p), 2):
            for o in (-2.1, 2.1):
                x = p[i] + N[i] * o
                f.append(D.tube([(*x, TABLIER + (1.15 if i % 4 == 0 else .1)), (*x, self.mer - 1.5)], .14, D.B3, R.BOIS, 7))
        for o in (-2.1, 2.1):
            for z in (TABLIER + 1.05, TABLIER + .6):
                f.append(D.tube(np.concatenate([p[::2] + N[::2] * o, np.full((len(p[::2]), 1), z)], 1), .035, D.B2, R.BOIS, 5))
        for x, y in MATS:
            f += [D.tube([(x, y, TABLIER), (x, y, TABLIER + 2.7)], [.07, .05], D.B3, R.BOIS, 7), D.placer(D.lanterne_fer(.42, .13), (x, y, -3.76))]
        return f

    def barque(self):
        """Une barque de pêche et son falot, sous le menton : elle donne la taille de la tête."""
        u = np.linspace(-1, 1, 21)
        b = .85 * (1 - np.abs(u) ** 2.4)
        h = np.array([0, .3, .6, .85, 1.])
        f = []
        for c in (-1, 1):
            v = np.stack([np.repeat(u[:, None] * 2.7, 5, 1), c * b[:, None] * np.array([.1, .62, .88, .98, 1.]), (.75 + .45 * np.abs(u) ** 2.5)[:, None] * h - .22], -1)
            f.append(_grille(v, np.tile([.06, .05, .04], (21, 5, 1)), R.BOIS))
        f += [D.tube([(1.2, 0, .3), (1.2, 0, 2.3)], .03, D.B2, R.BOIS, 6), D.placer(D.lanterne_fer(.36, .12), (1.45, 0, 1.95)), D.tube([(1.2, 0, 2.25), (1.45, 0, 2.2)], .02, D.B2, R.BOIS, 5)]
        f.append(D.tourne([(.20, 0), (.24, .35), (.20, .72), (.09, .80), (.12, .95), (.10, 1.08), (0, 1.12)], (.07, .06, .06), R.LAINE, 12, (-.9, 0, .1)))
        return [D.placer(q, (*BARQUE, self.mer), 24.) for q in f]

    def lampes(self):
        x, y = BARQUE[0] + 1.45 * math.cos(math.radians(24)), BARQUE[1] + 1.45 * math.sin(math.radians(24))
        return np.array([[x, y, -3.76, 11., *(np.array([1., .52, .20]) * 2.2), .08] for x, y in MATS] + [[x, y, self.mer + 1.95, 10., *(np.array([1., .52, .20]) * 2.0), .08]])

    # -- la tête
    def _tete(self, z):
        v, c = z["_Tete_v"].astype(float) * [1, -1, 1] - [0, 0, 78], z["_Tete_c"].astype(float)
        from scipy.spatial import cKDTree
        axe, s = courbe(COU, 1.)
        _, i = cKDTree(axe).query(v)
        i = s[i]
        b0, b1 = s[np.argmin(abs(axe[:60, 0] + 186))], s[np.argmin(np.linalg.norm(axe - [-286, 25, -20], axis=1))]
        leve = np.clip((i - b0) / (b1 - b0), 0, 1)
        leve = leve * leve * (3 - 2 * leve)
        creux, mousse, lichen, corne = (c[:, k:k + 1] for k in range(4))
        co = np.array([.135, .112, .088]) * (.20 + 1.0 * creux)
        co = co * (1 - corne) + np.array([.34, .30, .225]) * corne * (.35 + .8 * creux)
        co = co * (1 - lichen) + np.array([.13, .36, .34]) * lichen
        co = co * (1 - mousse * .9) + np.array([.040, .060, .016]) * mousse * .9 * (.4 + .8 * creux)
        co *= .46 + .54 * np.clip((leve[:, None] - .25) / .75, 0, 1) ** 2          # le cou sort de l'eau : plus il descend, plus il est mouillé et sombre
        a = math.radians(CAP_MODELE - CAP)
        T = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.]])
        self.devant = T @ np.array([math.cos(math.radians(CAP_MODELE)) * -1, math.sin(math.radians(CAP_MODELE)), 0])
        pose = lambda p, w: ((p - MODELE) * TAILLE) @ T.T + LIEU - HAUT * (PLONGE * (1 - w))[:, None]
        n = (z["_Tete_n"].astype(float) * [1, -1, 1]) @ T.T
        o = z["_Oeil_G_v"].astype(float) * [1, -1, 1] - [0, 0, 78]
        centre = (o.min(0) + o.max(0)) / 2
        d = o - centre
        rayon = np.linalg.norm(d, axis=1).max()
        arbre = cKDTree(v)
        f = self.at / "titan" / "fbx" / "mousse_pendante.json"
        brins = [np.array(q["chemin"]) * [1, -1, 1] - [0, 0, 78] for q in json.loads(f.read_text())["points"]] if f.exists() else []
        _, j = arbre.query(np.array([q[0] for q in brins]).reshape(-1, 3))
        self.brins = [(pose(q, np.full(len(q), leve[k])), float(leve[k])) for q, k in zip(brins, j)]
        # le regard : par où la paupière laisse voir l'œil
        u = d / np.linalg.norm(d, axis=1, keepdims=True)
        dist, _ = arbre.query(centre + u * (rayon + .25))
        g = T @ u[dist > np.quantile(dist, .86)].mean(0)
        w = pose(v, leve)
        k = (w[:, 2] > self.mer - 30) | (leve > .5)          # ce qui est loin sous l'eau ne sert à rien
        t = z["_Tete_t"][:, ::-1]
        return {"v": w, "n": n.astype(np.float32), "c": co.astype(np.float32), "r": v.astype(np.float32), "t": t[k[t].any(1)], "leve": leve, "oeil": (pose(centre[None], np.ones(1))[0], rayon * TAILLE), "regard": g / np.linalg.norm(g)}

    def balance(self, t):
        """La tête suit le pas : elle plonge quand le pied se pose, remonte, et dérive d'un côté puis de l'autre. Une chose si grande prend son temps. Après l'arrêt, plus rien."""
        m = self.sc.m
        vit = 1 - rampe(t, self.sc.fin, self.sc.fin + 4)
        a = m.age(t) if t < self.sc.fin else self.sc.fin % 8 + 8
        plonge = -cloche(a, .1, 2.1, 2.9, 7.6)
        return (np.array([0, 5.5 * math.sin(math.pi * t / 8 + .6), 9. * plonge])) * vit, math.radians(1.1) * plonge * vit

    def suit(self, p, w, t):
        """Ces points de la tête ou du cou, à cet instant."""
        d, tangue = self.balance(t)
        return p + d * np.asarray(w)[:, None] + HAUT * (tangue * np.maximum((p - LIEU) @ self.devant + 32 * TAILLE, 0))[:, None]

    def clin(self, t):
        """La paupière : close quand l'œil entre dans le cadre, elle s'ouvre après le pas de 40. Après l'arrêt, elle ne bouge plus."""
        return 1 - rampe(t, 41.0, 43.8)

    def a(self, t, t1):
        """Ce qui bouge avec le pas : la tête, son œil, sa mousse, l'eau qui tombe."""
        f = []
        if self.tete:
            q = self.tete
            v0, v1 = (self.suit(q["v"], q["leve"], w).astype(np.float32) for w in (t, t1))
            f.append(dict(v0=v0, v1=v1, n=q["n"], c=q["c"], r=q["r"], m=np.int64(R.TITAN), t=q["t"]))
            f += self._oeil(t) + self._mousse(t) + self._ecume(t, v0)
        return f + self.eau(t, t1)

    def _mousse(self, t):
        """Les rideaux de mousse : ils retardent sur la tête, et s'égouttent tant qu'elle marche. De si haut, une goutte met cinq secondes à tomber."""
        va = 2.6 * math.radians(self.sc.m.balance(t, 24.))
        v, c, tr = [], [], []
        cote = np.array([.30, .954, 0])               # large en travers de ce que voit la mer
        for i, (q, w) in enumerate(self.brins):
            p = self.suit(q, np.full(len(q), w), t)
            l = np.linalg.norm(q - q[0], axis=1)
            p = p + np.array([-1., .25, 0]) * (va * l * (1 + .3 * math.sin(i * 2.4)))[:, None]
            bout = l / max(l[-1], 1e-3)
            for k in range(5):
                o = cote * TAILLE * ((k - 2) * .20 + .12 * math.sin(i * 5.1 + k * 2.2)) * (1 - .35 * bout)[:, None]
                long = .55 + .45 * abs(math.sin(i * 3.3 + k * 1.9))
                e = (.10 * TAILLE * (1 - .85 * bout))[:, None]
                a = p[0] + (p - p[0]) * long + o
                b = len(v)
                for m in range(len(p)):
                    v += [a[m] - cote * e[m], a[m] + cote * e[m]]
                    c += [np.array([.030, .046, .014]) * (.6 + .5 * abs(math.sin(i + k)))] * 2
                tr += [q_ for m in range(len(p) - 1) for q_ in ((b + 2 * m, b + 2 * m + 1, b + 2 * m + 3), (b + 2 * m, b + 2 * m + 3, b + 2 * m + 2))]
            h = p[-1, 2] - self.mer
            vif = 1 - rampe(t, self.sc.fin + 2, self.sc.fin + 22)
            if h > 20 and i % 2 == 0 and vif > .02:          # un filet d'eau s'en échappe, se rompt, et finit en bruine
                for k in range(11):
                    ag = (t + i * 1.37) % .5 + k * .5
                    n = math.floor((t + i * 1.37) / .5) - k
                    z = .5 * G * ag ** 2
                    if z < h and (n * .618034 + i * .37) % 1 < .75 * vif:
                        e = min(1.2 + .30 * G * ag, 15.) * (.6 + .7 * ((n * .7548) % 1))
                        x, b = p[-1] - HAUT * z, len(v)
                        l = .30 + .55 * z / h
                        v += [x - cote * l * .6, x + cote * l * .6, x + cote * l + HAUT * e, x - cote * l + HAUT * e]
                        c += [np.array([.50, .58, .68]) * (1.1 - .75 * z / h)] * 4
                        tr += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
        if not v:
            return []
        return [D.maille(np.array(v), np.tile([.66, .33, .67], (len(v), 1)), np.array(c), R.CHUTE, np.array(tr))]

    def _ecume(self, t, v):
        """L'écume que le cou et le rebord poussent devant eux : elle s'élargit après chaque pas, et s'efface après l'arrêt."""
        vif = 1 - rampe(t, self.sc.fin + 1, self.sc.fin + 16)
        if vif < .02:
            return []
        g = np.random.default_rng(3)
        k = np.flatnonzero(np.abs(v[:, 2] - self.mer) < 4.)
        k = k[g.permutation(len(k))[:1100]]
        s, p, N = self.levre
        i = g.integers(0, len(s), 1500)
        i = i[(p[i, 0] > -260) & (p[i, 0] < 60)]
        lieu = np.concatenate([v[k, :2], p[i] - N[i] * 3.4])
        vers = np.concatenate([self.tete["n"][k, :2], N[i]])
        vers = vers / (np.linalg.norm(vers, axis=1, keepdims=True) + 1e-6)
        n = len(lieu)
        gros = np.r_[np.full(len(k), 7.), np.ones(len(i))]
        a = (t * .19 / np.sqrt(gros) + g.random(n)) % 1
        pas = .45 + .55 * math.exp(-max(self.sc.m.age(min(t, self.sc.fin - 1e-6)) - .6, 0) / 2.5)
        o = np.column_stack([lieu + vers * (gros * (.15 + (.4 + 3.2 * a * pas) * g.random(n) ** .7))[:, None], np.full(n, self.mer + .03)])
        e = gros * (.10 + .42 * g.random(n) ** 2) * np.sin(np.pi * a) ** .6 * vif * pas
        w = g.random(n) * 6.28
        x, y = np.column_stack([np.cos(w), np.sin(w), 0 * w]) * e[:, None], np.column_stack([-np.sin(w), np.cos(w), 0 * w]) * (e * (.35 + .5 * g.random(n)))[:, None]
        q = np.stack([o - x - y, o + x - y * .6, o + x * .8 + y, o - x * .7 + y], 1).reshape(-1, 3)
        b = np.arange(n)[:, None] * 4
        return [D.maille(q, np.tile(HAUT, (len(q), 1)), np.tile([.50, .56, .62], (len(q), 1)), R.CHUTE, np.concatenate([b + [0, 1, 2], b + [0, 2, 3]]))]

    def _oeil(self, t):
        c, r = self.tete["oeil"]
        c = self.suit(c[None], [1.], t)[0]
        g = self.tete["regard"]
        y = np.cross(HAUT, g)
        y /= np.linalg.norm(y)
        B = np.stack([g, y, np.cross(g, y)], 1)
        a, b = np.meshgrid(np.linspace(0, 1.75, 40), np.linspace(0, 2 * np.pi, 72), indexing="ij")
        u = np.stack([np.cos(a), np.sin(a) * np.cos(b), np.sin(a) * np.sin(b)], -1)
        bombe = r * (1 + .05 * np.exp(-(a / .5) ** 2))[..., None] * .985
        oeil = _grille(c + (u * bombe) @ B.T, np.zeros_like(u), R.PRUNELLE)
        oeil["n"] = ((u @ B.T).reshape(-1, 3)).astype(np.float32)
        oeil["r"] = u.reshape(-1, 3).astype(np.float32)
        k = self.clin(t)
        f = [oeil]
        if k > .01:                     # chez les tortues, c'est la paupière du bas qui monte
            a, b = np.meshgrid(np.linspace(-.25, .25 + 1.55 * k, 26), np.linspace(-1.35, 1.35, 50), indexing="ij")
            q = np.stack([np.cos(a - 1.05) * np.cos(b), np.sin(b), np.sin(a - 1.05) * np.cos(b)], -1)
            pli = 1 + .012 * np.sin(a * 34 + b * 1.3)
            p = _grille(c + (q * (r * 1.025 * pli)[..., None]) @ B.T, np.tile([.085, .070, .055], (*a.shape, 1)) * (.7 + .5 * np.sin(a * 34)[..., None] ** 2), R.TITAN)
            p["n"] = ((q @ B.T).reshape(-1, 3)).astype(np.float32)
            p["r"] = (p["r"] - np.float32(c)) / np.float32(TAILLE)
            f.append(p)
        return f

    # -- l'eau
    def _sources(self):
        """Où l'eau s'échappe : aux joints des écailles, et sous le menton."""
        g = np.random.default_rng(5)
        self.rebord()
        s, p, N = self.levre
        f = []
        for b in self.joints:
            i = int(np.searchsorted(s, b))
            if not -196 < p[i, 0] < 40:
                continue
            l = float(g.choice([.5, .9, 1.4, 2.4], p=[.3, .3, .25, .15]))
            f.append((np.array([*(p[i] - N[i] * .2), -2.9]), np.array([N[i, 1], -N[i, 0], 0]), np.array([*N[i], 0]), l, g.random(int(6 + 9 * l)), g.random()))
        return f

    def debit(self, t, g):
        """Le pas secoue la carapace : l'eau vient juste après, puis se fait rare. Après l'arrêt, elle s'épuise."""
        fin = self.sc.fin
        a = self.sc.m.age(min(t, fin - 1e-6)) + max(t - fin, 0)
        q = .30 + .85 * rampe(a, .25 + .5 * g, 1.3 + .5 * g) * math.exp(-max(a - 1.3, 0) / 3.2)
        return q * (1 - rampe(t, fin + 1, fin + 13 + 6 * g))

    def eau(self, t, t1):
        v, v2, n, c, tr = [], [], [], [], []
        pas = .11
        for ou, lg, dehors, l, al, g in self.chutes:
            h = ou[2] - self.mer
            for j, e in enumerate(al):
                q = self.debit(t, (g + e) % 1)
                if q < .02:
                    continue
                large = (.05 + .10 * ((e * 7.3) % 1)) * (.5 + q)
                x = ou + lg * (e - .5) * l
                k0 = (t / pas + e * 9.7) % 1
                for k in range(int(math.sqrt(2 * h / G) / pas) + 2):
                    ag = (k + k0) * pas
                    if (e * 131 + math.floor(t / pas + e * 9.7) - k) * .618034 % 1 > q * 1.5:
                        continue
                    z0, z1 = -.5 * G * ag ** 2, -.5 * G * (ag + pas * min(.45 + q, 1.05)) ** 2
                    if -z0 > h:
                        break
                    z1 = max(z1, -h)
                    o = x + dehors * (.25 + .5 * ag)
                    w = lg * large * .5
                    b = len(v)
                    v += [o - w + HAUT * z0, o + w + HAUT * z0, o + w * .8 + HAUT * z1, o - w * .8 + HAUT * z1]
                    tr += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
                    n += [dehors + HAUT * .3] * 4
                    c += [np.array([.50, .58, .66]) * (.55 + .5 * ((e * 3.1) % 1))] * 4
        if not v:
            return []
        return [D.maille(np.array(v), np.array(n), np.array(c), R.CHUTE, np.array(tr))]

    def embruns(self, t):
        """Là où l'eau retombe : x, y, z, rayon, densité, genre, graine."""
        r = []
        for ou, lg, dehors, l, al, g in self.chutes:
            q = self.debit(t, g)
            if q > .05:
                for k in range(2 + int(l)):
                    a = (t * .42 + g * 5 + k * .37) % 1
                    r.append([*(ou + lg * (k - .5 * l) * .5 + dehors * (.6 + 1.4 * a)).tolist()[:2], self.mer + .35 + 1.1 * a, .7 + 1.5 * a + .3 * l, .13 * q * math.sin(math.pi * a) ** .7, 0, g * 50 + k])
        # une brume mince posée sur l'eau, au pied du cou et le long du bord ; elle dérive tant que la marche la pousse
        va = min(t, self.sc.fin) * .35
        for k, (x, y, e) in enumerate(((-960, 40, 95), (-880, -30, 80), (-800, -90, 75), (-1040, 120, 100), (-720, -40, 60), (-1130, 190, 110), (-620, -120, 50), (-640, 30, 48), (-470, -60, 34), (-380, 10, 26), (-290, 24, 18), (-236, 30, 12), (-205, 34, 9), (-1230, 160, 120))):
            r.append([x + 2.2 * e ** .6 * math.sin(va * .05 + k * 2.1), y + e ** .6 * math.sin(va * .03 + k), self.mer + e * .10, e, .10 + .04 * math.sin(k * 3.7), 0, 200 + k])
        return np.array(r, float).reshape(-1, 7)
