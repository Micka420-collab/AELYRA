"""Les petites choses d'une scène : la goutte qui quitte le chanvre, la vapeur d'une tasse, l'haleine, un filet de fumée, la poussière
sous huit pieds, les rubans de Voltebrise.

Personne ne les remarque ; leur absence se voit. Chacune répond à « qui, ou quoi, a fait ça ici ? », et aucune n'annonce le treizième
coup : rien ne change avant la seconde 80, tout change après, parce que le sol ne marche plus.

Tout est une fonction du temps ou une simulation rejouable : l'aperçu et la cuisson lisent la même chose. Repère de la scène, en mètres :
x est, y sud, z en haut, planches à zéro.
"""
from __future__ import annotations

import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tenues  # noqa: E402
from acteur import rampe, unit  # noqa: E402

HAUT = np.array([0, 0, 1.])
IPS, G = 30, 9.81
LARGE, NOEUDS = .015, 10                                 # un ruban : sa largeur, ses points
RUBANS = [("hand_r", .44), ("hand_r", .31), ("hand_l", .40), ("hand_l", .28), ("foot_r", .36), ("foot_r", .25), ("foot_l", .34), ("foot_l", .27)]
RAYON = .0155                                            # celui des drisses


def _alea(*g):
    return np.random.default_rng([1300, *g])


# ---- ce qui tombe
def gouttes(sc):
    """(naît à, tombe à, place tant qu'elle pend, sol, rayon). Le chanvre est mouillé : il pleure quand le pas le tend."""
    l = []
    co = sc.cordes[sc.suivi]
    sous = lambda s: (lambda t: co.a_(s) - HAUT * (RAYON + .001))
    for naît, tombe, s, r in ((-.5, .55, 1.57, .0030), (.35, 1.62, 2.04, .0024), (1.25, 2.50, 1.60, .0027), (2.3, 3.45, 2.12, .0023)):         # entre les mains, là où la corde se voit
        l.append((naît, tombe, sous(s), .002, r))
    g = _alea(1)
    for k in range(6):                                   # la corde en enfilade, pendant que l'on tire encore
        t = 17.4 + .42 * k
        l.append((t, t + .7 + float(g.uniform(0, .3)), sous(4.5 + .42 * k), .002, .0021))
    return l


def goutte(q, t):
    """(place, taille) d'une goutte à l'instant t ; taille 0 quand elle n'existe pas. Elle grossit, s'étire, lâche, et s'écrase."""
    naît, tombe, ou, sol, _ = q
    if t < naît:
        return ou(naît), 0.
    if t < tombe:
        u = (t - naît) / (tombe - naît)
        return ou(t) - HAUT * .0022 * u ** 3, .25 + .75 * u ** .6
    p = ou(tombe) - HAUT * (.0022 + .5 * G * (t - tombe) ** 2)
    return (p, 1.) if p[2] > sol else (np.array([p[0], p[1], sol]), 0.)


# ---- ce qui monte et se défait
class Bouffees:
    """Vapeur, haleine, fumée, poussière : des boules molles. Chacune naît, dérive, grossit, pâlit. Une même place sert à plusieurs,
    l'une après l'autre : c'est elle qui devient un os dans le moteur."""
    PLACES = {"tasse_gauche": 15, "tasse_droite": 15, "marmite": 20, "haleine": 26, "fumee": 44, "poussiere": 44}

    def __init__(self, sc, acteur, duree=None):
        self.sc, self.acteur = sc, acteur
        self.l = {k: [] for k in self.PLACES}
        duree = duree or sc.f["duree"]
        self._tasses(duree)
        self._haleines()
        self._fumee()
        self._poussiere()
        self.debuts = {k: np.array([b[0] for b in l]) for k, l in self.l.items()}

    def _vent(self, t):
        """La brise vient de la marche d'Oréa. Quand le sol s'arrête, l'air retombe."""
        return np.array([.11, .02, 0]) * (1 - .94 * rampe(t, self.sc.fin, self.sc.fin + 1.6))

    def _tasses(self, duree):
        r = self.sc.r
        for nom, dx, force, fin in (("tasse_gauche", .16, .30, duree), ("tasse_droite", -.16, .12, self.sc.fin + 6)):
            g = _alea(2, int(dx > 0))
            o = np.array([r["lisse"][0] + dx, r["lisse"][1] + .02, 1.10])
            for k in range(int(fin / .17)):
                t = k * .17
                self.l[nom].append((t, 2.3, o + g.normal(0, .010, 3) * [1, 1, 0], HAUT * .145 + g.normal(0, .012, 3), .016, .066, force, 0, g.uniform(0, 99)))
        g = _alea(3)
        o = r["marmite"] * [1, 1, 0] + HAUT * .78
        for k in range(int(duree / .15)):
            a, d = g.uniform(0, 2 * math.pi), .15 * math.sqrt(g.uniform())
            self.l["marmite"].append((k * .15, 2.7, o + np.array([math.cos(a) * d, math.sin(a) * d, 0]), HAUT * .26 + g.normal(0, .03, 3), .045, .21, .17, 0, g.uniform(0, 99)))

    def _haleines(self):
        """Au bout du quai il fait froid : on voit les mots de qui parle. Le héros, lui, retient son souffle jusqu'à ses deux lanternes."""
        for nom, a, b, force in (("héros", 99.5, 105.2, .5), ("Toumandre" if self.sc.suivi == "kwang" else "Voltebrise" if self.sc.suivi == "yin" else "Arpemonde", 105., 110.2, 1.), ("Lampyrelle", 110., 115.2, 1.)):
            corps, jeu, _ = self.sc.roles[nom]
            ac = self.acteur(corps)
            g = _alea(4, int(a))
            for k in range(int((b - a) / .09)):
                t = a + k * .09
                p, _ = jeu(t)
                souffle = max(p.get("bouche", 0.), .34 * max(math.sin(2 * math.pi * p.get("souffle", t / 3.6)), 0) ** 2) * force
                if souffle < .05:
                    continue
                r, x, _ = ac.jouer(p)
                devant = r["head"][:, 0]
                o = x["head"] + r["head"] @ (np.array([.105, 0, .012]) * ac.taille / 1.75)
                self.l["haleine"].append((t, 1.5, o, devant * .34 - HAUT * .03 + g.normal(0, .03, 3), .010, .105, .20 * min(souffle, 1), 3, g.uniform(0, 99)))

    def _fumee(self):
        """La graine s'est refermée : un fil de fumée, tout droit, parce qu'il n'y a plus de vent."""
        corps, jeu, _ = self.sc.roles["héros"]
        ac, t0 = self.acteur(corps), self.sc.fin + 23.9
        g = _alea(5)
        for k in range(110):
            t = t0 + k / 36
            p, o = jeu(t)
            q = o.get("graine")
            if q is None:
                continue
            r, x, _ = ac.jouer(p)
            _, B, ou = tenues.placer(self.sc, ac, r, x, q, t)
            balance = np.array([math.sin(t * 2.1), math.cos(t * 1.7), 0]) * .010
            self.l["fumee"].append((t, 1.2, ou + B[:, 2] * .075, HAUT * .30 + balance + g.normal(0, .002, 3), .0036, .020, .55 * math.exp(-k / 70), 1, 7.))

    def _poussiere(self):
        """Huit pieds ensemble, à la huitième frappe ; puis deux, tout seuls, au pas qui ne vient pas."""
        g = _alea(6)
        for quand, qui, n in ((70.0, (1, 2, 3, 4), 5), (88.0, (2,), 6)):
            for i in qui:
                corps, jeu, _ = self.sc.roles[f"enfant {i}"]
                _, x, _ = self.acteur(corps).jouer(jeu(quand + .01)[0])
                for c in "rl":
                    o = x["foot_" + c] * [1, 1, 0] + HAUT * .012
                    for _ in range(n):
                        a = g.uniform(0, 2 * math.pi)
                        v = np.array([math.cos(a), math.sin(a), .22]) * g.uniform(.5, 1.05)
                        self.l["poussiere"].append((quand + g.uniform(0, .04), 1.25, o + v * .05, v, .022, .115, .17, 2, g.uniform(0, 99)))

    def a(self, t):
        """Toutes les bouffées visibles : [place dans le réservoir, x, y, z, rayon, densité, genre, graine]."""
        r, debut = [], 0
        for nom, n in self.PLACES.items():
            l = self.l[nom]
            j = int(np.searchsorted(self.debuts[nom], t, "right"))
            for k in range(max(j - n, 0), j):
                naît, vie, o, v, r0, r1, a, genre, gr = l[k]
                s = t - naît
                u = s / vie
                if not 0 <= u < 1:
                    continue
                if genre == 2:                            # la poussière part vite et s'arrête aussitôt
                    p = o + v * (1 - math.exp(-5 * s)) / 5
                elif genre == 3:
                    p = o + v * (1 - math.exp(-2.2 * s)) / 2.2 + HAUT * .05 * s * s + self._vent(t) * .5 * s
                else:
                    p = o + v * s + self._vent(naît) * s * (.5 + .35 * s) + np.array([math.sin(gr + s * 2.3), math.cos(gr * 1.7 + s * 1.9), 0]) * .012 * s * (genre == 0)
                r.append([debut + k % n, *p, r0 + (r1 - r0) * u ** .7, a * min(u * 7, 1) * (1 - u) ** 1.35, genre, gr])
            debut += n
        return np.array(r, float).reshape(-1, 8)

    @classmethod
    def nombre(cls):
        return sum(cls.PLACES.values())


# ---- ce qui flotte
class Rubans:
    """Huit rubans noués aux poignets et aux chevilles de Voltebrise. Ils montrent le vent ; quand le sol s'arrête, ils tombent, tous
    ensemble. Un fil de points, simulé à 240 images par seconde, qui ne traverse ni ses jambes, ni son buste, ni les planches."""
    CORPS = (("thigh_r", "calf_r", .078), ("calf_r", "foot_r", .050), ("thigh_l", "calf_l", .078), ("calf_l", "foot_l", .050), ("pelvis", "spine_03", .150), ("lowerarm_r", "hand_r", .034), ("lowerarm_l", "hand_l", .034))

    def __init__(self, sc, acteur, duree=None, sous=8):
        corps, jeu, _ = sc.roles["Voltebrise"]
        a = acteur(corps)
        n = int((duree or sc.f["duree"]) * IPS) + 1
        N = len(RUBANS)
        self.long = np.array([l for _, l in RUBANS])
        attache = np.zeros((n, N, 3))
        sens = np.zeros((n, N, 3))
        caps = np.zeros((n, len(self.CORPS), 2, 3))
        bande = np.zeros((n, 4, 3, 4))
        for k in range(n):
            r, x, _ = a.jouer(jeu(k / IPS)[0])
            for i, (o, _) in enumerate(RUBANS):
                av = {"hand": "lowerarm", "foot": "calf"}[o[:4]] + o[4:]
                s = 1 if o.endswith("r") else -1
                axe = unit(a.j[o] - a.j[av])
                dehors = unit(np.cross(axe, [s, 0, 0]))               # au repos : à l'extérieur du poignet ou de la cheville
                dehors = dehors if dehors @ np.array([0, s, .3]) > 0 else -dehors
                tour = .034 if o[:4] == "hand" else .044
                base = (a.j[o] - axe * (.030 if o[:4] == "hand" else .050)) - a.j[av]
                attache[k, i] = x[av] + r[av] @ (base + dehors * tour + np.array([.010, 0, 0]) * (1 if i % 2 else -1))
                sens[k, i] = r[av] @ axe
                if i % 2 == 0:
                    bande[k, i // 2] = np.column_stack([r[av] @ np.stack([dehors, np.cross(axe, dehors), axe], 1), x[av] + r[av] @ base])
            for c, (u, v, _) in enumerate(self.CORPS):
                caps[k, c] = x[u], x[v]
        self.bande = bande
        rayons = np.array([q for *_, q in self.CORPS])
        pas = (self.long / (NOEUDS - 1))[:, None]
        p = attache[0][:, None] - HAUT * (np.arange(NOEUDS)[None, :, None] * pas[..., None])
        vieux = p.copy()
        h = 1 / (IPS * sous)
        self.p = np.zeros((n, N, NOEUDS, 3))
        idx = np.arange(NOEUDS)
        phase = np.arange(N)[:, None] * 1.9 - idx * .95
        for k in range(-60, n):                                       # deux secondes de mise en place avant la première image
            i0, i1 = max(k, 0), max(min(k + 1, n - 1), 0)
            for q in range(sous):
                u = q / sous
                t = (k + u) / IPS
                vent = 1 - .985 * rampe(t, sc.fin, sc.fin + 1.1)
                rafale = (2.5 + .9 * math.sin(t * .83) + .6 * math.sin(t * 2.1 + 1) + .8 * math.exp(-max(float(sc.m.age(t)), 0) * 1.5)) * vent
                air = np.zeros((N, NOEUDS, 3))
                air[..., 0] = rafale
                onde = np.sin(phase + t * 21) * 1.2 + np.sin(phase * .6 + t * 13 + 1) * .9
                air[..., 1] = (.35 + onde * .55) * vent
                air[..., 2] = (.25 + np.cos(phase * .8 + t * 17) * .75) * vent
                vit = (p - vieux) / h
                neuf = p + vit * h + (-HAUT * G + 7.0 * (air - vit)) * h * h
                vieux, p = p, neuf
                ancre = attache[i0] * (1 - u) + attache[i1] * u
                dire = sens[i0] * (1 - u) + sens[i1] * u
                A = caps[i0] * (1 - u) + caps[i1] * u
                for _ in range(5):
                    p[:, 0] = ancre
                    p[:, 1] += (ancre + dire * pas * .35 - HAUT * pas * .6 - p[:, 1]) * .12        # il sort du nœud, pas de travers
                    for pair in (0, 1):
                        a_, b_ = p[:, pair:-1:2], p[:, pair + 1::2]
                        m = min(a_.shape[1], b_.shape[1])
                        a_, b_ = a_[:, :m], b_[:, :m]
                        d = b_ - a_
                        l = np.linalg.norm(d, axis=-1, keepdims=True) + 1e-9
                        c = d * (1 - pas[..., None] / l)
                        w = np.ones((1, m, 1)) * .5
                        if pair == 0:
                            w[:, 0] = 0
                        a_ += c * w
                        b_ -= c * (1 - w)
                    p[:, 1:-1] += (p[:, :-2] + p[:, 2:] - 2 * p[:, 1:-1]) * .03
                    ab = A[:, 1] - A[:, 0]
                    s = np.clip(np.einsum("nkj,cj->nkc", p, ab) - (A[:, 0] * ab).sum(1), 0, (ab * ab).sum(1)) / (ab * ab).sum(1)
                    e = p[:, :, None] - (A[:, 0] + s[..., None] * ab)
                    l = np.linalg.norm(e, axis=-1)
                    creux = np.clip(rayons + .006 - l, 0, None)
                    creux[:, :2] = 0                                   # le nœud touche la peau : lui, on le laisse
                    p += (e / (l[..., None] + 1e-9) * creux[..., None]).sum(2)
                    p[..., 2] = np.maximum(p[..., 2], .006)
                sol = p[..., 2] <= .0065
                vieux[sol] = p[sol] - (p[sol] - vieux[sol]) * [.5, .5, 0]
            if k + 1 >= 0 and k + 1 < n:
                self.p[k + 1] = p
        self.p[0] = self.p[1]
        self._axes(sens)

    def _axes(self, sens):
        """Trois axes par point : le long du ruban, en travers, et sa face. Le travers se transporte sans tourner sur lui-même."""
        p = self.p
        T = np.gradient(p, axis=2)
        T /= np.linalg.norm(T, axis=-1, keepdims=True) + 1e-9
        S = np.zeros_like(T)
        s = np.cross(T[:, :, 0], sens)
        s /= np.linalg.norm(s, axis=-1, keepdims=True) + 1e-9
        for k in range(NOEUDS):
            s = s - T[:, :, k] * (s * T[:, :, k]).sum(-1, keepdims=True)
            s /= np.linalg.norm(s, axis=-1, keepdims=True) + 1e-9
            S[:, :, k] = s
        for k in range(1, len(S)):                                    # et il ne saute pas d'une image à l'autre
            S[k] *= np.sign((S[k] * S[k - 1]).sum(-1, keepdims=True).sum(1, keepdims=True) + 1e-12)
        self.R = np.stack([T, S, np.cross(T, S)], -1)

    def a(self, t):
        """(points, axes) entre deux images."""
        s = min(max(t * IPS, 0), len(self.p) - 1.001)
        i = int(s)
        u = s - i
        return self.p[i] * (1 - u) + self.p[i + 1] * u, self.R[i if u < .5 else i + 1]


# ---- leurs formes (mètres ; les mêmes dans l'aperçu et dans le moteur)
OURLET, SOIE = np.array([.34, .38, .27]), np.array([.62, .66, .50])


def ruban(longueur, large=LARGE, coupes=3):
    """Une bande à plat le long de X : ourlets plus sombres, bout coupé en biseau. Rend (points, normales, couleurs, triangles, place le long)."""
    n = (NOEUDS - 1) * coupes + 1
    s = np.linspace(0, longueur, n)
    y = np.array([-.5, -.36, 0, .36, .5]) * large
    v = np.stack(np.broadcast_arrays(s[:, None], y[None], 0.), -1).copy()
    v[-1, :, 0] -= np.array([0, .14, .5, .86, 1.]) * large * .9
    c = np.stack([OURLET, SOIE, SOIE * 1.04, SOIE, OURLET])[None] * (1 - .10 * np.cos(s * 700))[:, None, None]
    k = np.arange(n * 5).reshape(n, 5)
    q = np.stack([k[:-1, :-1], k[1:, :-1], k[1:, 1:], k[:-1, 1:]], -1).reshape(-1, 4)
    return v.reshape(-1, 3), np.tile([0, 0, 1.], (n * 5, 1)), np.broadcast_to(c, (n, 5, 3)).reshape(-1, 3).copy(), np.concatenate([q[:, :3], q[:, [0, 2, 3]]]), np.repeat(s, 5)


def noue(rayon, large=LARGE, cotes=20):
    """Le tour du poignet, et un petit nœud plat du côté de X : (points, normales, couleurs, triangles)."""
    a = np.linspace(0, 2 * np.pi, cotes, endpoint=False)
    z = np.array([-.5, -.36, .36, .5]) * large
    r = rayon * np.array([1., 1.03, 1.03, 1.])
    v = np.stack(np.broadcast_arrays(np.cos(a)[:, None] * r, np.sin(a)[:, None] * r, z[None]), -1).reshape(-1, 3)
    n = np.stack(np.broadcast_arrays(np.cos(a)[:, None], np.sin(a)[:, None], np.zeros(4)[None]), -1).reshape(-1, 3)
    k = np.arange(cotes * 4).reshape(cotes, 4)
    q = np.stack([k[:, :-1], np.roll(k, -1, 0)[:, :-1], np.roll(k, -1, 0)[:, 1:], k[:, 1:]], -1).reshape(-1, 4)
    c = np.tile(np.stack([OURLET, SOIE, SOIE, OURLET]), (cotes, 1))
    b = np.stack(np.meshgrid([-1., 1], [-1., 1], [-1., 1], indexing="ij"), -1).reshape(-1, 3)
    f = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
    return np.concatenate([v, b * [.003, .0055, .0060] + [rayon + .002, 0, 0]]), np.concatenate([n, b / math.sqrt(3)]), np.concatenate([c, np.tile(SOIE * .8, (8, 1))]), np.concatenate([q[:, :3], q[:, [0, 2, 3]], f + cotes * 4])


def larme(rayon, cotes=10):
    """Une goutte, sa pointe en haut."""
    u = np.linspace(0, math.pi, 9)
    r, z = np.sin(u) * (1 - .45 * np.clip(np.cos(u), 0, 1) ** 1.5), np.cos(u) * np.where(np.cos(u) > 0, 1.55, 1.)
    a = np.linspace(0, 2 * np.pi, cotes, endpoint=False)
    v = np.stack(np.broadcast_arrays(r[:, None] * np.cos(a), r[:, None] * np.sin(a), z[:, None]), -1)
    n = v / np.linalg.norm(v, axis=-1, keepdims=True)
    k = np.arange(9 * cotes).reshape(9, cotes)
    q = np.stack([k[:-1], k[1:], np.roll(k, -1, 1)[1:], np.roll(k, -1, 1)[:-1]], -1).reshape(-1, 4)
    return v.reshape(-1, 3) * rayon, n.reshape(-1, 3), np.concatenate([q[:, :3], q[:, [0, 2, 3]]])


def duvet(longueur, rayon=RAYON, par_metre=620, graine=7):
    """Les brins qui dépassent du chanvre : (place le long, angle, dehors, le long, large) de chacun."""
    g = _alea(8, graine)
    n = int(longueur * par_metre)
    return np.stack([np.sort(g.uniform(0, longueur, n)), g.uniform(0, 2 * np.pi, n), .0015 + .0095 * g.uniform(0, 1, n) ** 2.2, g.normal(0, .006, n), g.uniform(.00036, .00075, n)], 1)


def brins(d, p, R):
    """Les brins posés sur une corde : p [n, 3] et R [n, 3, 3] (le long, côté, haut) au droit de chacun. Un triangle par brin."""
    radial = R[:, :, 1] * np.cos(d[:, 1:2]) + R[:, :, 2] * np.sin(d[:, 1:2])
    cote = np.cross(R[:, :, 0], radial)
    pied = p + radial * RAYON * .93
    bout = p + radial * (RAYON + d[:, 2:3]) + R[:, :, 0] * d[:, 3:4]
    v = np.stack([pied - cote * d[:, 4:5], pied + cote * d[:, 4:5], bout], 1).reshape(-1, 3)
    return v, np.repeat(radial, 3, 0), np.arange(len(v)).reshape(-1, 3)
