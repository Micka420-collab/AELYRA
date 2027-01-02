"""La voile aux trois cents lanternes : calcul de la toile, du tas sur les planches jusqu'à la Nuit immobile.

    python tools/scenes/voile.py design/scenes/arrivee_voile.json voile.npz [images par seconde] [fin]

La toile est une grille de points liés (XPBD) : deux drisses la hissent par son pic et sa gorge, l'écoute l'ouvre, la marche
d'Oréa la gonfle, puis la marche cesse. Rien n'est animé à la main : les coins suivent la fiche de la scène, le vent suit pas.py.
Tant que la corde ne l'a pas soulevé, chaque point attend dans l'accordéon plié par les marins ; il n'y a donc jamais de nœud.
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
PLI, LARGE = .62, 1.5       # accordéon : toile par pli, largeur du tas
VITE = 14                   # m/s : plus vite, ce serait une erreur de calcul
FILET = .30                 # longueur du fil d'une lanterne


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
        self.laisses = [(k, np.linalg.norm(q.reshape(-1, 2) - q.reshape(-1, 2)[k], axis=1) * AMPLE * 1.005) for k in (0, nu, self.coin_a, self.coin_e)]
        self.tas = self.plier()
        self.libre = np.zeros(len(self.haut), bool)
        self.x = self.tas.copy()
        self.x[:nu + 1] = self.rangee(0)
        self.va = np.zeros_like(self.x)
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
                long = np.linalg.norm(q[J + dj, I + di] - q[J, I], axis=1) * AMPLE
                r.append((J * (nu + 1) + I, (J + dj) * (nu + 1) + I + di, long, souple))
        return r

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
        """L'accordéon des marins : la toile va et vient sous le pic, le haut au-dessus, le bas contre les planches."""
        pic, h = self.rangee(0), self.haut.reshape(self.u.shape)
        tour = h / LARGE
        n = np.floor(tour)
        s = tour - n
        va = np.where(n % 2 == 0, s, 1 - s)                       # position dans la largeur
        rond = .5 - .5 * np.cos(np.pi * np.clip(va, 0, 1))        # les plis s'arrondissent au bord
        larg = LARGE * (.94 + .06 * np.sin(self.u * 11 + n * 1.7))
        x = np.zeros(self.u.shape + (3,))
        x[..., 0] = pic[:, 0] + (rond * .35 + va * .65 - .5) * larg + .03 * np.sin(self.u * 17 + n)
        x[..., 1] = pic[:, 1] + .05 * np.sin(n * 2.1 + self.u * 6)
        couches = h.max() / LARGE
        x[..., 2] = self.f["sol"] + .05 + .46 * (1 - tour / couches) * (.86 + .14 * np.sin(self.u * 9 + 1)) + .05 * np.sin(np.pi * va) * (1 - tour / couches)
        # la partie du pic qui dépasse la rambarde pend dehors : la toile y est serrée contre le bois
        x[0] = pic
        return x.reshape(-1, 3)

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
        rangs = np.tile(np.arange(nu + 1), self.nv + 1)
        for s in range(SOUS):
            ts = t + h * (s + 1)
            x, v = self.x, self.va
            tete = self.rangee(ts)
            # un point quitte le tas quand la toile qui le relie au pic est tendue
            loin = np.linalg.norm(x - tete[rangs], axis=1)
            self.libre |= loin > self.haut * .985
            w = np.where(self.libre, self.w0, 0)
            X = x.reshape(forme)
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
            p = np.where(self.libre[:, None], x + h * v, x)
            p[:nu + 1] = tete
            self.coins(ts, p, w)
            for a, b, long, souple in self.ressorts:
                d = p[a] - p[b]
                l = np.sqrt((d * d).sum(1)) + 1e-9
                wa, wb = w[a], w[b]
                k = (l - long) / ((wa + wb + souple / (h * h) + 1e-12) * l)
                if souple > 1e-4:
                    k = np.where(l < long, k, 0)            # la raideur ne fait que déplier
                d *= k[:, None]
                p[a] -= d * wa[:, None]
                p[b] += d * wb[:, None]
            # les ralingues : aucun point ne s'éloigne d'un coin tenu plus que la toile ne le permet
            d = p - tete[rangs]
            self.retenir(p, d, self.haut * 1.005, w)
            for c, long in self.laisses:
                if w[c] == 0 and (c <= nu or c in self.pris):
                    self.retenir(p, p - p[c], long, w)
            bas = (w > 0) & (p[:, 0] > -186) & (p[:, 1] > -16.5) & (p[:, 2] < self.f["sol"] + .05)
            p[bas, 2] = self.f["sol"] + .05
            p[bas, :2] += (x[bas, :2] - p[bas, :2]) * .4
            self.va = (p - x) / h
            vite = np.linalg.norm(self.va, axis=1, keepdims=True)
            self.va *= np.minimum(1, VITE / (vite + 1e-9))
            self.x = p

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


def lanternes(x, places, dt, arret, debut):
    """Chaque lanterne pend à sa boutonnière : un petit poids au bout d'un fil, qui ne traverse jamais la toile."""
    n, nv, nu, _ = x.shape
    J, I = np.array(places).T
    o = x[:, J, I]
    b = x[:, np.minimum(J + 2, nv - 1), I] - x[:, np.maximum(J - 2, 0), I]
    a = x[:, J, np.minimum(I + 2, nu - 1)] - x[:, J, np.maximum(I - 2, 0)]
    no = np.cross(a, b)
    no /= np.linalg.norm(no, axis=2, keepdims=True) + 1e-9
    no *= np.sign(no[..., :1] + 1e-9)  # du côté de la fête, à l'est
    acc = o + no * .07
    p = acc[0] + [0, 0, -FILET]
    v = np.zeros_like(p)
    r = np.zeros_like(acc)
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
        r[i] = p
    return acc, r


def calculer(fiche, ips=30, fin=None, dit=True):
    t = Toile(fiche)
    duree = fiche["duree"] if fin is None else fin
    images = np.zeros((int(round(duree * ips)) + 1,) + t.u.shape + (3,), np.float32)
    images[0] = t.x.reshape(images.shape[1:])
    fois = 60 // ips
    pat = np.linalg.norm(t.patron[1:] - t.patron[:-1], axis=2) * AMPLE
    for i in range(1, len(images)):
        for s in range(fois):
            t.avancer((i - 1) / ips + s / 60, 1 / 60)
        images[i] = t.x.reshape(images.shape[1:])
        if dit and i % (5 * ips) == 0:
            X = images[i]
            e = np.linalg.norm(X[1:] - X[:-1], axis=2) / pat
            print(f"{i / ips:5.0f} s  étirement {e.max():.3f}  vitesse {np.linalg.norm(t.va, axis=1).max():.2f} m/s  libres {t.libre.mean():.2f}", flush=True)
    return t, images


if __name__ == "__main__":
    fiche = json.loads(Path(sys.argv[1]).read_text("utf-8"))
    ips = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    fin = float(sys.argv[4]) if len(sys.argv) > 4 else None
    toile, images = calculer(fiche, ips, fin)
    acc, lan = lanternes(images.astype(float), toile.places, 1 / ips, fiche["arret"], 0)
    np.savez(sys.argv[2], toile=images, accroche=acc.astype(np.float32), lanterne=lan.astype(np.float32), places=np.array(toile.places), patron=toile.patron, ips=ips, pic=np.array([toile.tete(i / ips) for i in range(len(images))], np.float32))
    print(f"{toile.aire:.0f} m² de toile, {len(toile.places)} lanternes, {len(images)} images")
