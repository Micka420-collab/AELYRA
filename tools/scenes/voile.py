"""La voile aux trois cents lanternes : calcul de la toile, du paquet pendu sous sa vergue jusqu'à la Nuit immobile.

    python tools/scenes/voile.py design/scenes/arrivee_voile.json voile.npz [images par seconde] [fin]

La toile est une grille de points liés (XPBD) : deux drisses la hissent par son pic et sa gorge, l'écoute l'ouvre, la marche
d'Oréa la gonfle, puis la marche cesse. Rien n'est animé à la main : les coins suivent la fiche de la scène, le vent suit pas.py.
Tant que la vergue ne l'a pas tiré, chaque point attend dans l'accordéon plié par les marins ; il n'y a donc jamais de nœud.
La toile touche les vrais haubans du grand mât sans les traverser, et l'écoute qui la suit traîne, pèse et passe la rambarde.
Numpy seul. Repère : x est, y nord, z en haut, mètres.
"""
import json
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pas  # noqa: E402

NU, NV = 40, 56             # mailles le long du pic, mailles de haut en bas
SOUS = 12                   # sous-pas par soixantième de seconde
TOILE, LANTERNE = .42, .40  # kg par m², kg pièce
VENT = 3.5                  # m/s de vent apparent, vers l'est, quand Oréa marche
AMPLE = 1.03                # la toile est un peu plus grande que son cadre : c'est ce qui fait le ventre
LARGE, EPAIS = .88, .56     # le paquet : largeur d'un demi-pli pour un mètre de toile, et sa hauteur sous la vergue
VITE = 14                   # m/s : plus vite, ce serait une erreur de calcul
FILET = .30                 # longueur du fil d'une lanterne
BRINS = 56                  # morceaux de l'écoute


def cle(liste, t):
    """Valeur à l'instant t d'une liste [[instant, x, y, z], …], départs et arrivées en douceur."""
    if t <= liste[0][0]:
        return np.array(liste[0][1:], float)
    for a, b in zip(liste, liste[1:]):
        if t <= b[0]:
            k = (t - a[0]) / (b[0] - a[0])
            return np.array(a[1:], float) + (np.array(b[1:], float) - a[1:]) * k * k * (3 - 2 * k)
    return np.array(liste[-1][1:], float)


def hisse(liste, t, tractions, dure):
    """Comme cle, mais à force de bras : cinq coups par traction, et la toile redescend d'un rien entre deux prises."""
    for d in tractions:
        if d <= t < d + dure:
            n, s = divmod(t - d, 1)
            k = min(s / .62, 1)
            y = (n + k * k * (3 - 2 * k) - .05 * max(0, s - .62) / .38) / dure
            return cle(liste, d + dure * _inverse(y))
    return cle(liste, t)


def _inverse(y):
    """x tel que x²(3-2x) = y : les clés de la fiche gardent leur heure d'arrivée, la montée devient régulière."""
    return .5 - math.sin(math.asin(1 - 2 * min(max(y, 0.), 1.)) / 3)


class Toile:
    def __init__(self, fiche, nu=NU, nv=NV):
        self.f, self.nu, self.nv = fiche, nu, nv
        self.marche = pas.Marche(fiche["arret"])
        c = fiche["voile"]["coins"]
        g, p, a, e = (np.array(c[k][-1][1:], float) for k in ("gorge", "pic", "amure", "ecoute"))
        d = e - a
        d[2] = 0
        d /= np.linalg.norm(d)
        plat = [np.array([(q - g) @ d, q[2] - g[2]]) for q in (g, p, a, e)]  # le patron, à plat
        u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1))
        self.u, self.v = u, v
        q = ((1 - v) * (1 - u))[..., None] * plat[0] + ((1 - v) * u)[..., None] * plat[1] + (v * (1 - u))[..., None] * plat[2] + (v * u)[..., None] * plat[3]
        q[..., 1] -= 1.5 * 4 * u * (1 - u) * v ** 3        # le bas est coupé en arrondi : gonflé, il paraît droit
        q[..., 0] += .7 * 4 * v * (1 - v) * (2 * u - 1)    # les deux côtés aussi
        self.patron = q
        self.pic = np.linalg.norm(plat[1] - plat[0])
        d1, d2 = q[1:, 1:] - q[:-1, :-1], q[1:, :-1] - q[:-1, 1:]
        aire = np.abs(d1[..., 0] * d2[..., 1] - d1[..., 1] * d2[..., 0]) / 2
        self.aire = aire.sum()
        m = np.zeros(u.shape)
        for k in (np.s_[:-1, :-1], np.s_[1:, :-1], np.s_[:-1, 1:], np.s_[1:, 1:]):
            m[k] += aire * TOILE / 4
        self.places = semer(nu, nv, fiche["voile"]["lanternes"])
        for j, i in self.places:
            m[j, i] += LANTERNE
        self.w0 = (1 / m).ravel()
        self.w0[:nu + 1] = 0
        self.ressorts = self.lier()
        self.haut = np.linalg.norm(q - q[0], axis=2).ravel() * AMPLE     # longueur de toile jusqu'au pic
        self.coin_a, self.coin_e = nv * (nu + 1), nv * (nu + 1) + nu
        self.incline = math.asin((plat[1] - plat[0])[1] / self.pic)
        self.biaiser(self.incline)
        self.depart = self.rangee(0)
        self.rangs = np.tile(np.arange(nu + 1), nv + 1)
        self.tas = self.plier()
        self.ecart = (self.tas - self.depart[self.rangs]) * [1, 1, 0]
        self.libre = np.zeros(len(self.haut), bool)
        self.x = self.tas + self.attend(0)[self.rangs]
        self.x[:nu + 1] = self.depart
        self.a, self.b, self.r = haubans(fiche)
        self.pres = np.zeros(0, int)
        self.va = np.zeros_like(self.x)
        self.age = np.where(np.arange(len(self.haut)) <= nu, 9., 0.)      # depuis combien de temps chaque point a quitté le paquet
        self.pris = {}

    def lier(self):
        q, nu, nv, r = self.patron, self.nu, self.nv, []
        for dj, di, souple in ((0, 1, 2e-7), (1, 0, 2e-7), (1, 1, 4e-6), (1, -1, 4e-6), (0, 2, 6e-4), (2, 0, 6e-4)):
            for s in range(2):  # deux couleurs par famille : aucun point n'est tiré deux fois à la fois
                def file(n, d):
                    return np.concatenate([np.arange(s * d + k, n + 1 - d, 2 * d) for k in range(d)])
                j0 = file(nv, dj) if dj else np.arange(nv + 1)
                i0 = file(nu, di) if not dj else np.arange(nu + 1 - abs(di)) + (1 if di < 0 else 0)
                J, I = (x.ravel() for x in np.meshgrid(j0, i0, indexing="ij"))
                d = q[J + dj, I + di] - q[J, I]
                cote = q[J, I + di] - q[J, I] if dj and di else None
                r.append((J * (nu + 1) + I, (J + dj) * (nu + 1) + I + di, np.linalg.norm(d, axis=1) * AMPLE, souple, d, cote))
        return r

    def biaiser(self, angle):
        """Une toile tissée cède en biais, pas en longueur : tant que la vergue n'est pas à sa pente, les diagonales ont du jeu, juste assez pour que les laizes pendent droit."""
        a = angle - self.incline
        tourne = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
        q = self.patron
        b = (q - q[0] + (q[0] - q[0, 0]) @ tourne).reshape(-1, 2)
        q = q.reshape(-1, 2)
        self.laisses = [(k, np.maximum(np.linalg.norm(q - q[k], axis=1), np.linalg.norm(b - b[k], axis=1)) * AMPLE * 1.005) for k in (0, self.nu, self.coin_a, self.coin_e)]
        self.tire = []
        for i, j, long, souple, d, cote in self.ressorts:
            if cote is None:
                self.tire.append((i, j, long, long, souple))
            else:
                autre = np.linalg.norm(d - cote + cote @ tourne, axis=1) * AMPLE
                self.tire.append((i, j, np.minimum(long, autre), np.maximum(long, autre), souple))

    def tete(self, t):
        """Le pic en bois, droit et de longueur fixe."""
        c, cordes = self.f["voile"]["coins"], {k["voie"]: k for k in self.f["cordes"]}
        g = hisse(c["gorge"], t, cordes["kwang"]["tire"], cordes["kwang"]["dure"])
        p = hisse(c["pic"], t, cordes["voyageur"]["tire"], cordes["voyageur"]["dure"])
        return g, g + (p - g) / np.linalg.norm(p - g) * self.pic

    def rangee(self, t):
        g, p = self.tete(t)
        return g + (p - g) * self.u[0][:, None]

    def plier(self):
        """Le paquet des marins : un pli toutes les deux rangées, serré à chaque cargue, un peu ventru entre deux. Rien n'y est étiré."""
        pic, u = self.rangee(0), self.u
        rang = np.round(self.v * self.nv).astype(int)
        cote = np.array([-1, 0, 1, 0])[rang % 4]                  # d'un bord à l'autre de la vergue, et retour
        laize = np.linalg.norm(self.patron[1:] - self.patron[:-1], axis=2) * AMPLE
        serre = .5 + .5 * np.cos(2 * np.pi * (u * self.f["voile"]["cargues"] - .5))
        bas = self.v                                              # 0 sous la vergue, 1 tout en bas
        large = np.vstack([laize[:1], laize]) * LARGE * (1 - .20 * serre) * (.80 + .20 * np.sin(np.pi * np.clip(.12 + .76 * bas, 0, 1))) * (.96 + .04 * np.sin(u * 11 + rang * .9))
        a = pic[-1] - pic[0]
        a /= np.linalg.norm(a)
        e = np.cross(a, [0, 0, 1.])
        e /= np.linalg.norm(e)
        x = pic + e * (cote * large + .02 * np.sin(u * 17 + rang * .4))[..., None] + a * (.02 * np.sin(rang * .9 + u * 6))[..., None]
        x[..., 2] -= .13 + EPAIS * bas * (1 - .16 * serre) * (.94 + .06 * np.sin(u * 9 + 1)) + .08 * (1 - serre) * bas + .03 * (cote == 0)
        x[0] = pic
        return x.reshape(-1, 3)

    def attend(self, t):
        """Où pend le paquet : il suit sa vergue de côté, et balance au bout de ses cargues à chaque pas d'Oréa."""
        d = self.rangee(t) - self.depart
        k = np.linspace(0, self.nu, 5).astype(int)
        longs = np.maximum(d[k, 2], 0) + .6
        sway = np.interp(np.arange(self.nu + 1), k, [-l * math.sin(math.radians(self.marche.balance(t, float(l)))) for l in longs])
        d[:, 0] += sway
        d[:, 2] = 0
        return d

    def vent(self, t, x):
        """Le vent de la marche : il vient de l'avant, vers l'est, avec de lentes bouffées, et il est faible au ras des toits."""
        s = self.marche.souffle(t)
        h = np.clip((x[:, 2] - self.f["sol"] - 2) / 9, .25, 1)
        b = s * h * (1 + .15 * np.sin(.55 * t + x[:, 1] * .31) * np.sin(.83 * t + x[:, 2] * .22 + 1.3))
        v = np.zeros_like(x)
        v[:, 0] = VENT * b
        v[:, 1] = VENT * b * .14 * np.sin(.47 * t + x[:, 2] * .35)
        v[:, 2] = VENT * b * .10 * np.sin(.71 * t + x[:, 1] * .27)
        return v

    def mou(self, t):
        """Frottement général : faible en mouvement, plus fort une fois la marche finie, jusqu'au repos complet."""
        u = t - self.f["arret"]
        return .15 if u < 0 else .25 + 2.2 * min(u / 8, 1) ** 2

    def avancer(self, t, dt):
        nu, forme = self.nu, self.u.shape + (3,)
        h = dt / SOUS
        rangs = self.rangs
        pend0, pend1 = self.attend(t), self.attend(t + dt)
        g, pic = self.tete(t + dt)
        self.biaiser(min(math.asin((pic - g)[2] / self.pic), self.incline))
        for s in range(SOUS):
            ts = t + h * (s + 1)
            x, v = self.x, self.va
            tete = self.rangee(ts)
            # un point quitte le paquet quand la toile qui le relie à la vergue est tendue
            loin = np.linalg.norm(x - tete[rangs], axis=1)
            avant = self.libre.copy()
            self.libre |= loin > self.haut * .985
            monte = ((tete - self.rangee(ts - .01)) / .01)[rangs]
            v = np.where((self.libre & ~avant)[:, None], monte, v)      # il part à la vitesse de la vergue
            self.age[self.libre] += h
            plat = np.minimum(self.age / .9, 1)             # un pli met presque une seconde à s'effacer
            plie = plat.min() < 1
            X = x.reshape(forme)
            part = np.clip(1 - (self.haut - loin) / .9, 0, 1)[:, None]       # le pli qui va partir glisse d'abord sous la vergue
            w = np.where(self.libre, self.w0, 0)
            no = np.cross(X[1:, 1:] - X[:-1, :-1], X[1:, :-1] - X[:-1, 1:]) / 2
            aire = np.linalg.norm(no, axis=2, keepdims=True) + 1e-9
            if s % 4 == 0:
                air = self.vent(ts, x).reshape(forme)
                air = (air[1:, 1:] + air[:-1, :-1] + air[1:, :-1] + air[:-1, 1:]) / 4
            V = v.reshape(forme)
            rel = air - (V[1:, 1:] + V[:-1, :-1] + V[1:, :-1] + V[:-1, 1:]) / 4
            pousse = (rel * no).sum(2, keepdims=True) * no / aire * np.linalg.norm(rel, axis=2, keepdims=True) * .5 * 1.22 * 1.35
            pousse += rel * aire * .035                     # l'air frotte aussi le long de la toile
            f = np.zeros(forme)
            for k in (np.s_[:-1, :-1], np.s_[1:, :-1], np.s_[:-1, 1:], np.s_[1:, 1:]):
                f[k] += pousse / 4
            v = v + h * (f.reshape(-1, 3) * self.w0[:, None] + [0, 0, -9.81])
            v *= 1 - h * self.mou(ts)
            if plie:
                v += (monte - v) * (h * 14 * np.exp(-self.age / .5))[:, None]      # les plis frottent les uns sur les autres
            p = np.where(self.libre[:, None], x + h * v, self.tas - self.ecart * part * part * (3 - 2 * part) + (pend0 + (pend1 - pend0) * (s + 1) / SOUS)[rangs])
            p[:nu + 1] = tete
            self.coins(ts, p, w)
            for a, b, court, long, souple in self.tire:
                d = p[a] - p[b]
                l = np.sqrt((d * d).sum(1)) + 1e-9
                wa, wb = w[a], w[b]
                k = (l - np.clip(l, court, long)) / ((wa + wb + souple / (h * h) + 1e-12) * l)
                if souple > 1e-4:
                    k = np.minimum(k, 0)                    # la raideur ne fait que déplier
                if plie:
                    k = np.where(k < 0, k * (plat[a] * plat[b]) ** 2, k)      # un pli se laisse écraser, pas étirer
                d *= k[:, None]
                p[a] -= d * wa[:, None]
                p[b] += d * wb[:, None]
            # les ralingues : aucun point ne s'éloigne d'un coin tenu plus que la toile ne le permet
            d = p - tete[rangs]
            self.retenir(p, d, self.haut * 1.005, w)
            for c, long in self.laisses:
                if w[c] == 0 and (c <= nu or c in self.pris):
                    self.retenir(p, p - p[c], long, w)
            self.ecarter(p, x, w, s % 6 == 0)
            bas = (w > 0) & (p[:, 1] > -16.5) & (p[:, 2] < self.f["sol"] + .05)
            p[bas, 2] = self.f["sol"] + .05
            p[bas, :2] += (x[bas, :2] - p[bas, :2]) * .4
            self.va = (p - x) / h
            vite = np.linalg.norm(self.va, axis=1, keepdims=True)
            self.va *= np.minimum(1, VITE / (vite + 1e-9))
            self.x = p

    def ecarter(self, p, x, w, cherche):
        """Les haubans et le mât : la toile s'y appuie, elle ne passe pas au travers."""
        def proche(q):
            k = np.clip(((q[:, None] - self.a) * (self.b - self.a)).sum(2) / ((self.b - self.a) ** 2).sum(1), 0, 1)
            e = q[:, None] - self.a - (self.b - self.a) * k[..., None]
            l = np.linalg.norm(e, axis=2) - self.r
            j = l.argmin(1)
            n = np.arange(len(q))
            return e[n, j], l[n, j], self.r[j]
        if cherche:
            i = np.flatnonzero(w > 0)
            self.pres = i[proche(p[i])[1] < .5] if len(i) else i
        if len(self.pres):
            e, l, rayon = proche(p[self.pres])
            k = l < 0
            i = self.pres[k]
            p[i] += e[k] * (-l[k] / (rayon[k] + l[k] + 1e-9))[:, None]
            p[i] -= (p[i] - x[i]) * .25                     # le chanvre accroche un peu

    @staticmethod
    def retenir(p, d, long, w):
        l = np.sqrt((d * d).sum(1)) + 1e-9
        k = np.where((l > long) & (w > 0), (l - long) / l, 0)
        p -= d * k[:, None]

    def coins(self, t, p, w):
        """L'amure et l'écoute : prises à leur heure, en douceur ; l'écoute se détend quand la marche cesse."""
        c = self.f["voile"]["coins"]
        for nom, i in (("amure", self.coin_a), ("ecoute", self.coin_e)):
            t0 = c[nom][0][0]
            if t < t0 - 1.2 or not self.libre[i]:
                continue
            if i not in self.pris:
                self.pris[i] = (t, p[i].copy())
            deb, ou = self.pris[i]
            but = cle(c[nom], t)
            if nom == "ecoute" and t > self.f["arret"]:    # plus rien ne tire : la corde a du mou
                k = min((t - self.f["arret"]) / 1.4, 1)
                but = but + np.array([-1.3, .9, -1.1]) * k * k * (3 - 2 * k)
            k = min((t - deb) / max(t0 - deb, .6), 1)
            but = ou + (but - ou) * k * k * (3 - 2 * k)
            for _ in range(3):  # une corde ne tire jamais plus loin que la toile ne le permet
                for a, long in self.laisses:
                    if a != i and w[a] == 0:
                        d = but - p[a]
                        l = np.linalg.norm(d)
                        but = p[a] + d * min(1, .985 * long[i] / l)
            p[i] = but
            w[i] = 0


def semer(nu, nv, n):
    """Place n lanternes en quinconce, loin des bords, aussi également que la grille le permet."""
    ech = [(j, i) for k, j in enumerate(range(3, nv - 1, 3)) for i in range(2 + (k % 2), nu - 1, 2)]
    if len(ech) < n:
        raise ValueError(f"{len(ech)} places seulement pour {n} lanternes")
    return [ech[k] for k in np.linspace(0, len(ech) - 1, n).round().astype(int)]


def haubans(fiche):
    """Les vrais haubans du grand mât et le mât lui-même : bouts et rayons des morceaux que la toile peut toucher."""
    h, m = fiche["voile"]["haubans"], np.array(fiche["reperes"]["mat"], float)
    a, b, r = [m], [m + [0, 0, 27.]], [.42]
    pied = np.array(h["pied"])
    for haut, fleche in zip(h["hauts"], h["fleche"]):
        u = np.linspace(0, 1, 9)[:, None]
        q = np.array(haut) + (pied - haut) * u - [0, 0, 1.] * (4 * fleche * u * (1 - u))
        a.extend(q[:-1])
        b.extend(q[1:])
        r.extend([h["rayon"]] * 8)
    return np.array(a), np.array(b), np.array(r)


def cargues(x, libres, n):
    """Les n boucles qui serrent ce qui reste du paquet : centre, demi-largeur, demi-hauteur, image par image. Vide, la boucle se ferme sur le bas de la toile."""
    nu = x.shape[2] - 1
    col = [round((k + .5) / n * nu) for k in range(n)]
    r = np.zeros((len(x), n, 5), np.float32)
    for k, c in enumerate(col):
        q, at = x[:, :, c].astype(float), ~libres[:, :, c]
        a = x[:, 0, min(c + 1, nu)].astype(float) - x[:, 0, max(c - 1, 0)]
        e = np.cross(a, [0, 0, 1.])
        e /= np.linalg.norm(e, axis=1, keepdims=True)
        large = np.einsum("nij,nj->ni", q - q[:, -1:], e)
        for i in range(len(x)):
            m = at[i]
            m[0] = False
            if m.sum() > 2:
                g, h = large[i, m], q[i, m, 2]
                ce, dl, dh = q[i, -1] * [1, 1, 0] + e[i] * (g.max() + g.min()) / 2, (g.max() - g.min()) / 2 + .03, (h.max() - h.min()) / 2 + .035
                r[i, k] = [*ce[:2], (h.max() + h.min()) / 2, dl, max(dh, .06)]
            else:
                r[i, k] = [*q[i, -1], .03, .045]
    f = np.ones(7) / 7                                            # une corde glisse, elle ne saute pas d'un pli à l'autre
    return np.stack([np.stack([np.convolve(np.pad(r[:, k, j], 3, mode="edge"), f, "valid") for j in range(5)], 1) for k in range(n)], 1).astype(np.float32), col


def trainer(fiche, coin, ips=30):
    """L'écoute, de sa poulie au coin de la toile : elle traîne, s'élève quand la toile l'emporte, puis l'équipe la tend."""
    c = next(q for q in fiche["cordes"] if "couche" in q)
    sol, mer, rive, lisse, bord = fiche["sol"], fiche["mer"], -16.48, 79.142 + .03, -17.5
    p0, n = np.array(fiche["reperes"]["poulie_" + c["voie"]], float), BRINS
    dessus = [[x, y, sol + .022] for x, y in c["couche"]]
    pont = np.array([dessus[-1][0] - .4, rive, lisse])
    l0 = c["long"][0][1]

    def chemin(creux):
        m = (pont + coin[0]) / 2 - [0, 0, creux]
        u = np.linspace(0, 1, 15)[:, None]
        return np.concatenate([[p0], dessus, (1 - u) ** 2 * pont + 2 * u * (1 - u) * m + u ** 2 * coin[0]])
    long_ = lambda q: np.linalg.norm(np.diff(q, axis=0), axis=1).sum()
    bas, haut = 0., 12.
    for _ in range(40):
        k = (bas + haut) / 2
        bas, haut = (k, haut) if long_(chemin(k)) < l0 else (bas, k)
    q = chemin(bas)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    x = np.stack([np.interp(np.linspace(0, s[-1], n + 1), s, q[:, j]) for j in range(3)], 1)
    v, r = np.zeros_like(x), np.zeros((len(coin), n + 1, 3), np.float32)
    rang = np.arange(n + 1)[:, None]
    h = 1 / (ips * 16)
    d80 = None
    for i in range(-5 * ips, len(coin)):                          # cinq secondes pour se poser avant de commencer
        for k in range(16):
            t = (i - 1 + (k + 1) / 16) / ips
            a, b = coin[max(min(i - 1, len(coin) - 1), 0)], coin[max(i, 0)]
            bout = a + (b - a) * (k + 1) / 16
            loin = np.linalg.norm(bout - p0)
            libre = float(np.interp(t, *np.array(c["long"]).T))
            m = min(max((t - c["long"][-1][0]) / (c["tendue"] - c["long"][-1][0]), 0), 1)
            l = libre + (loin * 1.0006 - libre) * m * m * (3 - 2 * m)
            if t > fiche["arret"]:
                d80 = d80 or loin
                m = min((t - fiche["arret"]) / .9, 1)
                l = max(d80 * 1.0006 + c["mou"] * m * m * (3 - 2 * m), loin * 1.0006)
            l = max(l, loin * 1.0006) / n
            v = (v + [0, 0, -9.81 * h]) * (1 - h * (.8 if t < fiche["arret"] else 1.4))
            p = x + h * v
            p[0], p[-1] = p0, bout
            for _ in range(3):
                for d in (0, 1):
                    e = p[d + 1::2] - p[d:-1:2]
                    g = np.linalg.norm(e, axis=1, keepdims=True) + 1e-9
                    e *= np.maximum(g - l, 0) / g / 2
                    p[d:-1:2] += e
                    p[d + 1::2] -= e
                p[0], p[-1] = p0, bout
            for o, k_ in ((p0, rang), (bout, n - rang)):          # jamais plus loin d'un bout que la corde ne le permet
                e = p - o
                g = np.linalg.norm(e, axis=1, keepdims=True) + 1e-9
                p -= e * np.maximum(g - k_ * l * 1.0005, 0) / g
            # les planches portent la corde ; leur tranche, elle, est un mur : un brin qui pend dehors n'y remonte pas tout seul
            quai = p[:, 1] > bord
            fond = np.where(quai, sol + .022, mer)
            sous = np.maximum(fond - p[:, 2], 0)
            mur = quai & (p[:, 1] - bord < sous)
            touche = (sous > 0) & ~mur
            p[mur, 1] = bord
            p[touche, 2] = fond[touche]
            p[touche, :2] += (x[touche, :2] - p[touche, :2]) * np.where(quai[touche], .85, .3)[:, None]
            # l'arête du quai et la rambarde : le brin qui les franchit y repose, il ne passe ni au travers ni en dessous
            for plan, dessus_, tient in ((bord, sol + .022, .3), (rive, lisse, .5)):
                g = p[:, 1] - plan
                j = np.flatnonzero(g[:-1] * g[1:] < 0)
                m = (g[j] / (g[j] - g[j + 1]))[:, None]
                creux = np.maximum(dessus_ - p[j, 2:] * (1 - m) - p[j + 1, 2:] * m, 0) / ((1 - m) ** 2 + m ** 2)
                pose = creux[:, 0] > 0
                p[j, 2:] += creux * (1 - m)
                p[j + 1, 2:] += creux * m
                for q in (j[pose], j[pose] + 1):
                    p[q, :2] += (x[q, :2] - p[q, :2]) * tient
                    touche[q] = True
            p[0], p[-1] = p0, bout
            vy, vz = v[:, 1].copy(), np.maximum(v[:, 2], 0)
            v = (p - x) / h
            v[touche, 2] = np.minimum(v[touche, 2], vz[touche])      # se poser n'est pas rebondir
            v[mur, 1] = np.minimum(v[mur, 1], np.minimum(vy[mur], 0))
            v *= np.minimum(1, 12 / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9))
            x = p
        if i >= 0:
            r[i] = x
    return r


PLATE, PENDU, CHEVILLE = .13, .41, .07   # une lanterne pliée, en part de sa hauteur ; du trou de la toile au bas de la lanterne ; la cheville qui l'écarte de la toile (m)


def lanternes(x, places, dt, arret, debut, libres=None):
    """Chaque lanterne pend à sa cheville : un petit poids au bout d'un fil, qui ne traverse jamais la toile.
    Dans le paquet elle est pliée à plat, comme un accordéon. Son pli se libère : elle tombe, s'ouvre d'un coup sec, rebondit, et se balance.
    Rend l'attache, le centre, et l'ouverture de 0,13 (plate) à 1."""
    n, nv, nu, _ = x.shape
    J, I = np.array(places).T
    o = x[:, J, I]
    b = x[:, np.minimum(J + 2, nv - 1), I] - x[:, np.maximum(J - 2, 0), I]
    a = x[:, J, np.minimum(I + 2, nu - 1)] - x[:, J, np.maximum(I - 2, 0)]
    no = np.cross(a, b)
    no /= np.linalg.norm(no, axis=2, keepdims=True) + 1e-9
    no *= np.sign(no[..., :1] + 1e-9)  # du côté de la fête, à l'est
    plie = np.zeros((n, len(J)), bool) if libres is None else ~libres[:, J, I]
    sortie = np.ones((n, len(J)))                                   # la cheville se redresse en un cinquième de seconde
    for i in range(n):
        sortie[i] = np.where(plie[i], 0, 1 if i == 0 else np.minimum(sortie[i - 1] + dt / .2, 1))
    acc = o + no * (CHEVILLE * sortie * (2 - sortie))[..., None]
    p = acc[0] + [0, 0, -FILET]
    v = np.zeros_like(p)
    r = np.zeros_like(acc)
    bas, chute = np.where(plie[0], PLATE, 1.) * PENDU, np.zeros(len(J))
    ouverte = np.zeros((n, len(J)))
    sous = 6
    h = dt / sous
    for i in range(n):
        q0, q1 = acc[max(i - 1, 0)], acc[i]
        for s in range(sous):
            q = q0 + (q1 - q0) * (s + 1) / sous
            v = (v + h * np.array([0, 0, -9.81])) * (1 - h * (.9 if debut + i * dt < arret else 1.1))
            y = p + h * v
            y = q + (y - q) * (FILET / (np.linalg.norm(y - q, axis=1, keepdims=True) + 1e-9))
            y += no[i] * np.maximum(.15 - ((y - o[i]) * no[i]).sum(1, keepdims=True), 0)
            y = q + (y - q) * (FILET / (np.linalg.norm(y - q, axis=1, keepdims=True) + 1e-9))
            v, p = (y - p) / h, y
            # le fond de bois tombe, le papier se tend, et le choc le renvoie un peu
            chute = (chute + 9.81 * h) * (1 - 1.2 * h)
            bas = bas + chute * h
            tendu = bas > PENDU
            chute, bas = np.where(tendu, np.where(chute > .25, -.32 * chute, 0), chute), np.minimum(bas, PENDU)
        p[plie[i]], v[plie[i]] = acc[i][plie[i]] + [0, 0, -FILET], 0
        bas[plie[i]], chute[plie[i]] = PLATE * PENDU, 0
        ouverte[i] = bas / PENDU
        r[i] = acc[i] + (p - acc[i]) * ouverte[i][:, None]
    return acc, r, ouverte


def calculer(fiche, ips=30, fin=None, dit=True):
    t = Toile(fiche)
    duree = fiche["duree"] if fin is None else fin
    images = np.zeros((int(round(duree * ips)) + 1,) + t.u.shape + (3,), np.float32)
    images[0] = t.x.reshape(images.shape[1:])
    libres = np.zeros(images.shape[:3], bool)
    fois = 60 // ips
    pat = np.linalg.norm(t.patron[1:] - t.patron[:-1], axis=2) * AMPLE
    for i in range(1, len(images)):
        for s in range(fois):
            t.avancer((i - 1) / ips + s / 60, 1 / 60)
        images[i] = t.x.reshape(images.shape[1:])
        libres[i] = t.libre.reshape(libres.shape[1:])
        if dit and i % (5 * ips) == 0:
            X = images[i]
            e = np.linalg.norm(X[1:] - X[:-1], axis=2) / pat
            print(f"{i / ips:5.0f} s  étirement {e.max():.3f}  vitesse {np.linalg.norm(t.va, axis=1).max():.2f} m/s  libres {t.libre.mean():.2f}", flush=True)
    return t, images, libres


def decoule(fiche, images, libres, places, ips=30):
    """Ce que la toile entraîne : ses lanternes, ses cargues, son écoute. Se refait seul en une minute quand la toile n'a pas bougé."""
    toile = images.astype(float)
    acc, lan, ouverte = lanternes(toile, places, 1 / ips, fiche["arret"], 0, libres)
    boucles, colonnes = cargues(images, libres, fiche["voile"]["cargues"])
    return dict(accroche=acc.astype(np.float32), lanterne=lan.astype(np.float32), ouverte=ouverte.astype(np.float32), cargues=boucles, colonnes=np.array(colonnes), ecoute=trainer(fiche, toile[:, -1, -1], ips))


def instants(fiche, z):
    """L'instant et la place où chaque lanterne finit de s'ouvrir à demi, dans le repère de la scène : de quoi faire sonner son papier."""
    o, seuil = z["ouverte"], .5 * (PLATE + 1)
    return sorted([round(i / int(z["ips"]), 2), *(round(float(v), 1) for v in (x, -y, h - fiche["sol"]))] for n, i in enumerate((o > seuil).argmax(0).tolist()) if o[i, n] > seuil for x, y, h in [z["accroche"][i, n]])


if __name__ == "__main__":
    fiche = json.loads(Path(sys.argv[1]).read_text("utf-8"))
    if sys.argv[3:4] == ["--instants"]:                             # voile.py fiche.json voile.npz --instants lanternes.json : pour les sons
        l = ",\n  ".join(json.dumps(q) for q in instants(fiche, np.load(sys.argv[2])))
        sens = "Chaque lanterne de la voile : l'instant où elle s'ouvre, puis sa place, en mètres depuis l'origine du quai (est, sud, haut depuis les planches). Calculé par tools/scenes/voile.py, à refaire si la voile change."
        Path(sys.argv[4]).write_text(f'{{\n "schema_version": 1,\n "scene": {json.dumps(fiche["id"])},\n "sens": {json.dumps(sens, ensure_ascii=False)},\n "ouvertures": [\n  {l}\n ]\n}}\n', "utf-8")
        sys.exit()
    if sys.argv[3:4] == ["--suite"]:                                # voile.py fiche.json voile.npz --suite : garde la toile, refait le reste
        z = dict(np.load(sys.argv[2]))
        z.update(decoule(fiche, z["toile"], np.unpackbits(z["libre"])[:z["toile"][..., 0].size].reshape(z["toile"].shape[:3]).astype(bool), z["places"], int(z["ips"])))
        np.savez(sys.argv[2], **z)
        sys.exit()
    ips = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    fin = float(sys.argv[4]) if len(sys.argv) > 4 else None
    toile, images, libres = calculer(fiche, ips, fin)
    np.savez(sys.argv[2], toile=images, libre=np.packbits(libres), places=np.array(toile.places), patron=toile.patron, ips=ips, pic=np.array([toile.tete(i / ips) for i in range(len(images))], np.float32), **decoule(fiche, images, libres, toile.places, ips))
    print(f"{toile.aire:.0f} m² de toile, {len(toile.places)} lanternes, {len(images)} images")
