"""Cordes, nœuds et sangles du couseur : laçage des bottes, liens du brassard et de la jambière, cordon de nacre.

Chaque corde est posée sur ce qu'elle serre ; ses bouts pendent, s'effilochent et ne rentrent dans rien.
"""
from __future__ import annotations

import numpy as np
from personnages.cordes import OUVERT, PAS, RAYON, Bande, Bouts, Corde, balaie, cadre, dans_toron, profil, quadrillage, relief_corde
from personnages.maillage import Maillage, courbe, tube_uv, unitaire
from personnages.organiques import Exemplaires

from . import teintures


class Noeud(Exemplaires):
    """Demi-nœud serré, modelé une fois. Repère : x le long de la corde, y vers le dehors."""

    def __init__(self, nom, matiere, jeu="objets", densite=1.8):
        t = np.linspace(0, 2 * np.pi, 241)
        c = np.column_stack([np.sin(t) + 2 * np.sin(2 * t), np.cos(t) - 2 * np.cos(2 * t), -np.sin(3 * t)])
        c = c[:, [0, 2, 1]] * [1.12, 1.25, .86]  # plus long que large, à plat sur ce qu'il serre
        l = np.linalg.norm(np.diff(c, axis=0), axis=1).sum()
        # un nœud serré fait environ dix-sept diamètres de corde
        c *= 17.2 * 2 * RAYON / l
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
        L = PAS * round(s[-1] / PAS)
        u = np.linspace(0, L, 301)
        ax = np.column_stack([np.interp(u, s * L / s[-1], c[:, k]) for k in range(3)])
        haut = np.broadcast_to([0, 1.0, 0], ax.shape)
        fin = self._tube(ax, haut, u, 25, lambda w: RAYON * profil(dans_toron(u[:, None], w)))
        pas = np.linspace(0, len(u) - 1, 25).round().astype(int)
        bas = self._tube(ax[pas], haut[pas], u[pas], 6, lambda w: np.full(w.shape, RAYON * .99))
        plan = np.column_stack([bas[2]["long"], (bas[2]["tour"] + np.pi) * RAYON])
        super().__init__(nom, matiere, Maillage(fin[0], fin[1], fin[2]), bas[0], bas[1], plan[bas[1]], self._relief, jeu=jeu, densite=densite)

    @staticmethod
    def _tube(c, haut, u, cotes, rayon):
        _, n, b = cadre(c, haut, ferme=False)
        w = np.broadcast_to(np.linspace(-np.pi, np.pi, cotes), (len(c), cotes))
        p, _ = balaie(c, n, b, w, rayon(w))
        q = quadrillage(len(c), cotes)
        return p.reshape(-1, 3), np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]), {"long": np.repeat(u, cotes), "tour": w.ravel().copy()}

    @staticmethod
    def _relief(p, n, att):
        h, m = relief_corde(p, n, att)
        # la forme des torons est déjà dans la haute : il ne reste que les fils
        r = profil(dans_toron(att["long"], att["tour"]))
        m["entre"] = 0 * m["entre"]
        return h - RAYON * (r - 1) * (1 + .10 * m["use"]), m


class Attirail:
    """Une sorte de corde : sa bande cuite, son nœud, ses bouts, et tout ce qui en est fait."""

    def __init__(self, nom, matiere, noeud=True, jeu="objets"):
        self.nom = nom
        self.bande = Bande(f"bande_{nom}", jeu, 2.0)
        self.bande.matiere = matiere
        self.noeuds = Noeud(f"noeud_{nom}", matiere, jeu) if noeud else None
        self.bouts = Bouts(f"bouts_{nom}", jeu, 1.8)
        self.bouts.matiere = matiere
        self.cordes = []
        self.k = 0

    def pieces(self):
        return [self.bande] + ([self.noeuds] if self.noeuds is not None else []) + [self.bouts] + self.cordes

    def corde(self, nom, c, dehors, rayon, appui=None, poids=None, angle=24.0, pas=3.2, angles=None, libre=False):
        k = Corde(nom, self.bande, c, dehors, rayon, 3.7 * self.k, appui)
        self.k += 1
        k.poids = poids
        if libre:
            k.posee(0, None, np.linspace(-np.pi, np.pi, 7), 30.0, 1.6).effile()
        else:
            k.posee(0, None, angles or (-OUVERT, -OUVERT / 3, OUVERT / 3, OUVERT), angle, pas)
        self.cordes.append(k)
        return k

    def noue(self, nom, p, t, n, rayon, obstacle, poids, queues=(4.2, 5.4), monte=.55):
        """Un nœud au point `p` (axe de la corde), ses deux bouts qui pendent et s'effilochent."""
        t, n = unitaire(np.asarray(t, float)), np.asarray(n, float)
        n = unitaire(n - (n @ t) * t)
        b = np.cross(t, n)
        e = rayon / RAYON
        o = np.asarray(p, float) + n * monte * rayon
        self.noeuds.ajoute(np.column_stack([t, n, b]), o, poids, e)
        for k, (q, s) in enumerate(zip(queues, (-1, 1))):
            x = np.linspace(0, q, max(8, int(q / .25)))
            d0 = unitaire(s * .75 * t + .55 * n - .25 * np.array([0, 0, 1.0]))
            w = np.clip(x / (.45 * q), 0, 1)[:, None]
            d = d0 * (1 - w) + np.array([0, 0, -1.0]) * w + .10 * n * np.sin(np.pi * x / q)[:, None]
            d /= np.linalg.norm(d, axis=1, keepdims=True)
            c = o + d0 * rayon * .9 + np.vstack([np.zeros(3), np.cumsum(.5 * (d[1:] + d[:-1]) * np.diff(x)[:, None], axis=0)])
            if obstacle is not None:
                for _ in range(12):
                    dist, g = obstacle.lit(c)
                    c += g * np.clip(rayon * 1.1 - dist, 0, .6)[:, None]
                c = courbe(c[::2], .2, ferme=False)
            kd = self.corde(f"{nom}_bout_{k + 1}", c, np.broadcast_to(n, c.shape), rayon, None, poids, libre=True)
            rot, oo = kd.bout(True)
            self.bouts.ajoute(rot, oo, poids, e)


def tours(M, t, n_tours, rayon, depart, pas=None, cache=.12, sens=1, graine=0):
    """Tours de corde serrés sur un `Manchon` : axe, dehors, appui."""
    rng = np.random.default_rng(graine)
    n = int(n_tours * 72)
    a = depart + sens * np.linspace(0, 2 * np.pi * n_tours, n + 1)
    pas = 2.05 * rayon if pas is None else pas
    f = rng.uniform(0, 6.28, 3)
    tt = t + pas * (np.linspace(0, n_tours, n + 1) - n_tours / 2) + .12 * np.sin(a * .9 + f[0]) + .06 * np.sin(2.3 * a + f[1])
    p, d = M.point(a, tt, rayon - cache)
    q, _ = M.point(a, tt, 0.0)
    return p, d, q


def coulant(nom, rayon, long=1.5):
    """Coulant de laiton, tube ouvert autour du cordon : deux bourrelets et un pli gravé. Axe : z."""
    from .ceinture import tourne

    r = rayon + .04
    prof = ((r - .02, -long / 2), (r + .14, -long / 2), (r + .22, -long / 2 + .12), (r + .14, -long / 2 + .28), (r + .09, -long / 2 + .36), (r + .09, long / 2 - .36),
            (r + .14, long / 2 - .28), (r + .22, long / 2 - .12), (r + .14, long / 2), (r - .02, long / 2))

    def relief(p, n, att):
        w = np.mod(7 * (att["tour"] + .9 * att["z"]) / (2 * np.pi), 1)
        m = np.clip((long / 2 - .40 - np.abs(att["z"])) / .1, 0, 1)
        return -.035 * np.exp(-((w - .5) / .10) ** 2) * m, {"creux": np.exp(-((w - .5) / .12) ** 2) * m}

    return tourne(nom, prof, teintures.laiton, relief, leger=12, densite=2.0)


__all__ = ["Attirail", "Noeud", "tours", "coulant", "tube_uv"]
