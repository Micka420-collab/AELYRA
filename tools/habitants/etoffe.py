"""Étoffe cousue : des particules, des fils et des plis, résolus par positions (XPBD, petits pas).

- fils : chaque arête garde sa longueur de patron, raide dans le droit fil, souple en biais ;
- plis : flexion quadratique de chaque charnière (deux triangles voisins), linéaire donc stable ;
- corps : champ de distance, avec frottement de Coulomb ;
- étoffe contre étoffe : deux couches proches se repoussent au lieu de se croiser.

Même graine, même résultat : aucun tirage au sort pendant le calcul.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numba import njit

from .champ import Champ, lit


@dataclass(frozen=True)
class Matiere:
    """Souplesses en cm/(unité de force) ; plus le nombre est grand, plus la matière cède."""

    nom: str
    fil: float = 2e-8            # dans le droit fil
    biais: float = 4e-6          # en diagonale
    pli: float = 2e-3            # flexion : petit = raide (cuir), grand = mou (voile)
    epaisseur: float = 0.35      # distance gardée au corps (cm)
    frottement: float = 0.45


LIN = Matiere("lin", biais=5e-6, pli=6e-3, epaisseur=0.35)
LAINE = Matiere("laine", biais=3e-6, pli=1.2e-3, epaisseur=0.6)
TRICOT = Matiere("tricot", fil=4e-7, biais=8e-6, pli=2.5e-3, epaisseur=0.7, frottement=0.6)
CUIR = Matiere("cuir", biais=6e-7, pli=2.0e-4, epaisseur=0.5, frottement=0.5)
TOILE_CIREE = Matiere("toile_ciree", biais=1e-6, pli=6e-4, epaisseur=0.45, frottement=0.3)


def charnieres(t: np.ndarray, p2: np.ndarray, coins: np.ndarray | None = None):
    """Flexion quadratique : pour chaque arête intérieure, quatre sommets et leurs poids de cotangentes.

    `p2` : positions au repos (patron, à plat) par coin de triangle quand `coins` est donné, sinon par sommet.
    """
    t = np.asarray(t, np.int64)
    q = p2[t] if coins is None else p2[coins]                     # (m, 3, 2)
    cote = {}
    idx, poids = [], []
    for k in range(len(t)):
        for a in range(3):
            i, j, o = a, (a + 1) % 3, (a + 2) % 3
            cle = (min(t[k, i], t[k, j]), max(t[k, i], t[k, j]))
            if cle in cote:
                k2, a2 = cote.pop(cle)
                r = _charniere(t, q, k2, a2, k, a)
                if r is not None:
                    idx.append(r[0]); poids.append(r[1])
            else:
                cote[cle] = (k, a)
    return np.asarray(idx, np.int64).reshape(-1, 4), np.asarray(poids, float).reshape(-1, 4)


def _charniere(t, q, k1, a1, k2, a2):
    i, j = t[k1, a1], t[k1, (a1 + 1) % 3]
    o1, o2 = t[k1, (a1 + 2) % 3], t[k2, (a2 + 2) % 3]
    if o1 == o2:
        return None

    def cot(k, a, b, c):
        """Cotangente de l'angle en a du triangle k, entre b et c."""
        u, w = q[k, b] - q[k, a], q[k, c] - q[k, a]
        return float(np.clip((u @ w) / (abs(u[0] * w[1] - u[1] * w[0]) + 1e-9), -4, 4))

    p = (a1, (a1 + 1) % 3, (a1 + 2) % 3)
    r = (a2, (a2 + 1) % 3, (a2 + 2) % 3)
    if t[k2, a2] != i:                       # même arête, parcourue dans l'autre sens
        r = (r[1], r[0], r[2])
    ci1, cj1 = cot(k1, p[0], p[1], p[2]), cot(k1, p[1], p[0], p[2])
    ci2, cj2 = cot(k2, r[0], r[1], r[2]), cot(k2, r[1], r[0], r[2])

    def aire(k):
        u, w = q[k, 1] - q[k, 0], q[k, 2] - q[k, 0]
        return 0.5 * abs(u[0] * w[1] - u[1] * w[0])

    ech = np.sqrt(3.0 / (aire(k1) + aire(k2) + 1e-9))
    return (i, j, o1, o2), (ech * (cj1 + cj2), ech * (ci1 + ci2), ech * -(ci1 + cj1), ech * -(ci2 + cj2))


@njit(cache=True)
def _voisins(x, rayon, groupe, repos, maxi):
    """Paires de particules plus proches que `rayon`, sauf celles qui le sont déjà sur le patron."""
    n = len(x)
    b0, b1, b2 = x[:, 0].min(), x[:, 1].min(), x[:, 2].min()
    cle = np.empty(n, np.int64)
    for i in range(n):
        cle[i] = (int((x[i, 0] - b0) / rayon) << 40) + (int((x[i, 1] - b1) / rayon) << 20) + int((x[i, 2] - b2) / rayon)
    ordre = np.argsort(cle)
    c = cle[ordre]
    paires = np.empty((maxi, 2), np.int64)
    m = 0
    r2 = rayon * rayon
    for a in range(n):
        i = ordre[a]
        for dx in range(0, 2):
            for dy in range(-1 if dx else 0, 2):
                for dz in range(-1 if (dx or dy) else 0, 2):
                    k = c[a] + (dx << 40) + (dy << 20) + dz
                    s = a + 1 if (dx == 0 and dy == 0 and dz == 0) else np.searchsorted(c, k)
                    while s < n and c[s] == k:
                        j = ordre[s]
                        s += 1
                        if groupe[i] == groupe[j]:
                            e0, e1 = repos[i, 0] - repos[j, 0], repos[i, 1] - repos[j, 1]
                            if e0 * e0 + e1 * e1 < 9 * r2:
                                continue
                        q = (x[i, 0] - x[j, 0]) ** 2 + (x[i, 1] - x[j, 1]) ** 2 + (x[i, 2] - x[j, 2]) ** 2
                        if q < r2 and m < maxi:
                            paires[m, 0], paires[m, 1] = i, j
                            m += 1
    return paires[:m].copy()


@njit(cache=True, fastmath=True)
def _pas(x, v, w, paires, repos, souplesse, charn, kc, flexion, cv, cr, cs, proches, ecart,
         champ, bas, pas, epaisseur, plafond, frottement, sous_pas, dt, gravite, vent, amorti, pousse):
    n = x.shape[0]
    prec = np.empty_like(x)
    idt2 = 1.0 / (dt * dt)
    h = 0.5 * pas
    for _ in range(sous_pas):
        for i in range(n):
            prec[i, 0] = x[i, 0]; prec[i, 1] = x[i, 1]; prec[i, 2] = x[i, 2]
            if w[i] > 0:
                v[i, 2] -= gravite * dt
                for k in range(3):
                    v[i, k] = (v[i, k] + vent[k] * dt) * amorti
                    x[i, k] += v[i, k] * dt
        for c in range(paires.shape[0]):
            i, j = paires[c, 0], paires[c, 1]
            s = w[i] + w[j]
            if s == 0:
                continue
            dx, dy, dz = x[i, 0] - x[j, 0], x[i, 1] - x[j, 1], x[i, 2] - x[j, 2]
            l = (dx * dx + dy * dy + dz * dz) ** 0.5 + 1e-9
            k = (l - repos[c]) / (s + souplesse[c] * idt2) / l
            a, b = w[i] * k, w[j] * k
            x[i, 0] -= a * dx; x[i, 1] -= a * dy; x[i, 2] -= a * dz
            x[j, 0] += b * dx; x[j, 1] += b * dy; x[j, 2] += b * dz
        # élastiques et cordons : ne travaillent qu'en traction
        for c in range(cv.shape[0]):
            i, j = cv[c, 0], cv[c, 1]
            s = w[i] + w[j]
            if s == 0:
                continue
            dx, dy, dz = x[i, 0] - x[j, 0], x[i, 1] - x[j, 1], x[i, 2] - x[j, 2]
            l = (dx * dx + dy * dy + dz * dz) ** 0.5 + 1e-9
            if l <= cr[c]:
                continue
            k = (l - cr[c]) / (s + cs[c] * idt2) / l
            a, b = w[i] * k, w[j] * k
            x[i, 0] -= a * dx; x[i, 1] -= a * dy; x[i, 2] -= a * dz
            x[j, 0] += b * dx; x[j, 1] += b * dy; x[j, 2] += b * dz
        for c in range(charn.shape[0]):
            a, b, o, p = charn[c, 0], charn[c, 1], charn[c, 2], charn[c, 3]
            k0, k1, k2, k3 = kc[c, 0], kc[c, 1], kc[c, 2], kc[c, 3]
            den = w[a] * k0 * k0 + w[b] * k1 * k1 + w[o] * k2 * k2 + w[p] * k3 * k3 + flexion[c] * idt2
            for k in range(3):
                l = -(k0 * x[a, k] + k1 * x[b, k] + k2 * x[o, k] + k3 * x[p, k]) / den
                x[a, k] += w[a] * k0 * l; x[b, k] += w[b] * k1 * l
                x[o, k] += w[o] * k2 * l; x[p, k] += w[p] * k3 * l
        for c in range(proches.shape[0]):
            i, j = proches[c, 0], proches[c, 1]
            s = w[i] + w[j]
            if s == 0:
                continue
            dx, dy, dz = x[i, 0] - x[j, 0], x[i, 1] - x[j, 1], x[i, 2] - x[j, 2]
            l = (dx * dx + dy * dy + dz * dz) ** 0.5 + 1e-9
            if l >= ecart:
                continue
            k = (l - ecart) / s / l
            x[i, 0] -= w[i] * k * dx; x[i, 1] -= w[i] * k * dy; x[i, 2] -= w[i] * k * dz
            x[j, 0] += w[j] * k * dx; x[j, 1] += w[j] * k * dy; x[j, 2] += w[j] * k * dz
        for i in range(n):
            if w[i] > 0:
                e = lit(champ, bas, pas, x[i, 0], x[i, 1], x[i, 2])
                if e < epaisseur[i] or (e > plafond[i] and e < 50.0):
                    gx = lit(champ, bas, pas, x[i, 0] + h, x[i, 1], x[i, 2]) - lit(champ, bas, pas, x[i, 0] - h, x[i, 1], x[i, 2])
                    gy = lit(champ, bas, pas, x[i, 0], x[i, 1] + h, x[i, 2]) - lit(champ, bas, pas, x[i, 0], x[i, 1] - h, x[i, 2])
                    gz = lit(champ, bas, pas, x[i, 0], x[i, 1], x[i, 2] + h) - lit(champ, bas, pas, x[i, 0], x[i, 1], x[i, 2] - h)
                    l = (gx * gx + gy * gy + gz * gz) ** 0.5
                    if l > 1e-9 and l < 1e2:
                        gx /= l; gy /= l; gz /= l
                        p = min(epaisseur[i] - e, pousse) if e < epaisseur[i] else max(plafond[i] - e, -pousse)
                        x[i, 0] += p * gx; x[i, 1] += p * gy; x[i, 2] += p * gz
                        d0, d1, d2 = x[i, 0] - prec[i, 0], x[i, 1] - prec[i, 1], x[i, 2] - prec[i, 2]
                        q = d0 * gx + d1 * gy + d2 * gz
                        d0 -= q * gx; d1 -= q * gy; d2 -= q * gz
                        t = (d0 * d0 + d1 * d1 + d2 * d2) ** 0.5
                        r = min(1.0, frottement * abs(p) / (t + 1e-9))
                        x[i, 0] -= r * d0; x[i, 1] -= r * d1; x[i, 2] -= r * d2
            for k in range(3):
                v[i, k] = (x[i, k] - prec[i, k]) / dt


@dataclass
class Etape:
    """Un temps du drapé : d'abord assembler sans poids, puis laisser tomber, puis calmer."""

    images: int
    gravite: float = 981.0
    amorti: float = 0.995
    serre: float = 1.0                 # part du raccourcissement des cordons atteinte à la fin
    vent: tuple[float, float, float] = (0.0, 0.0, 0.0)
    flexion: float = 1.0
    croit: tuple[float, float] = (1.0, 1.0)   # longueur des fils au début et à la fin de l'étape


# le vêtement part au ras du corps, se déploie sans poids, puis tombe et s'apaise
CALME = (Etape(36, gravite=60.0, amorti=0.93, serre=0.4, flexion=8.0, croit=(0.72, 1.0)), Etape(70, amorti=0.995), Etape(44, amorti=0.97))


class Drape:
    """Tient ensemble le maillage soudé, ses contraintes et le champ du corps."""

    def __init__(self, x, t, repos2, groupe, matiere: Matiere, champ: Champ, coins=None, p2=None, epingles=None, masse=None):
        """`repos2` : position à plat de chaque particule ; `p2`/`coins` : patron par coin, quand des pièces sont cousues."""
        self.x = np.ascontiguousarray(x, np.float64).copy()
        self.t = np.asarray(t, np.int64)
        self.repos2, self.groupe = np.ascontiguousarray(repos2, np.float64), np.ascontiguousarray(groupe, np.int64)
        self.matiere, self.champ = matiere, champ
        self.w = np.ones(len(x)) if masse is None else 1.0 / np.asarray(masse, float)
        if epingles is not None:
            self.w[np.asarray(epingles)] = 0.0
        q = (self.repos2[self.t] if coins is None else p2[coins])
        cotes, longs, pentes = [], [], []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            e = q[:, b] - q[:, a]
            cotes.append(np.sort(self.t[:, [a, b]], axis=1))
            longs.append(np.linalg.norm(e, axis=1))
            pentes.append(np.minimum(np.abs(e[:, 0]), np.abs(e[:, 1])) / (np.linalg.norm(e, axis=1) + 1e-9))
        cotes, longs, pentes = np.concatenate(cotes), np.concatenate(longs), np.concatenate(pentes)
        u, inv, nb = np.unique(cotes, axis=0, return_inverse=True, return_counts=True)
        inv = inv.ravel()
        self.paires = u
        self.repos = np.bincount(inv, longs) / nb
        biais = np.bincount(inv, pentes) / nb                     # 0 : droit fil, 0,7 : plein biais
        self.souplesse = matiere.fil + (matiere.biais - matiere.fil) * np.clip(biais / 0.6, 0, 1) ** 2
        self.charn, self.kc = charnieres(self.t, self.repos2 if coins is None else p2, coins)
        self.flexion = np.full(len(self.charn), 1.0 / matiere.pli)
        self.cordons: list[tuple[np.ndarray, np.ndarray, float]] = []
        ordre = np.random.default_rng(7).permutation(len(self.paires))      # un ordre balayé ferait dériver l'étoffe
        self.paires, self.repos, self.souplesse = self.paires[ordre].copy(), self.repos[ordre].copy(), self.souplesse[ordre].copy()
        ordre = np.random.default_rng(8).permutation(len(self.charn))
        self.charn, self.kc, self.flexion = self.charn[ordre].copy(), self.kc[ordre].copy(), self.flexion[ordre].copy()
        self.epaisseur = np.full(len(x), matiere.epaisseur)
        self.plafond = np.full(len(x), np.inf)

    def cordon(self, chaine, longueur: float, souplesse: float = 0.0, ferme: bool = True, fronce: float = 3.4):
        """Serre une suite de particules (taille, poignet, col) à une longueur totale donnée.

        Le cordon ne retient qu'un point tous les `fronce` centimètres : entre deux, l'étoffe en trop peut plisser.
        """
        c = np.asarray(chaine, np.int64)
        c = c[np.concatenate([[True], c[1:] != c[:-1]])]
        if ferme and c[0] == c[-1]:
            c = c[:-1]
        suite = np.column_stack([c, np.roll(c, -1)]) if ferme else np.column_stack([c[:-1], c[1:]])
        d = np.linalg.norm(self.repos2[suite[:, 0]] - self.repos2[suite[:, 1]], axis=1)
        # entre deux pièces cousues, la distance à plat n'a pas de sens : on prend la médiane
        d = np.where(self.groupe[suite[:, 0]] == self.groupe[suite[:, 1]], d, np.median(d))
        s = np.concatenate([[0.0], np.cumsum(d)])
        n = max(3 if ferme else 2, int(round(s[-1] / fronce)))
        k = np.unique(np.searchsorted(s[:-1], np.linspace(0, s[-1], n, endpoint=not ferme)).clip(0, len(c) - 1))
        p = np.column_stack([k, np.roll(k, -1)]) if ferme else np.column_stack([k[:-1], k[1:]])
        l = s[p[:, 1]] - s[p[:, 0]]
        if ferme:
            l[-1] += s[-1]
        self.cordons.append((c[p], l * (longueur / l.sum()), souplesse))
        return self

    def plaque(self, points, distance: float):
        """Une ceinture, un lien : ces particules ne s'écartent pas du corps de plus de `distance`."""
        i = np.asarray(points, np.int64)
        self.plafond[i] = np.minimum(self.plafond[i], distance)
        return self

    def lance(self, etapes=CALME, sous_pas: int = 16, collision_propre: bool = True) -> np.ndarray:
        x, v = self.x, np.zeros_like(self.x)
        dt = 1.0 / 60.0 / sous_pas
        pas_moyen = float(np.median(self.repos))
        ecart = min(0.62 * pas_moyen, 2.0 * self.matiere.epaisseur)
        if self.cordons:
            cv = np.concatenate([c[0] for c in self.cordons])
            cible = np.concatenate([c[1] for c in self.cordons])
            cs = np.concatenate([np.full(len(c[0]), c[2]) for c in self.cordons])
            depart = np.maximum(np.linalg.norm(x[cv[:, 0]] - x[cv[:, 1]], axis=1), cible)
        else:
            cv, cible, cs, depart = np.zeros((0, 2), np.int64), np.zeros(0), np.zeros(0), np.zeros(0)
        avance = 0.0
        vide = np.zeros((0, 2), np.int64)
        for e in etapes:
            debut = avance
            for k in range(e.images):
                avance = debut + (max(e.serre, debut) - debut) * (k + 1) / e.images
                taille = e.croit[0] + (e.croit[1] - e.croit[0]) * (k + 1) / e.images
                proches = _voisins(x, 1.6 * ecart, self.groupe, self.repos2, 12 * len(x)) if collision_propre else vide
                _pas(x, v, self.w, self.paires, self.repos * taille, self.souplesse, self.charn, self.kc, self.flexion / e.flexion,
                     cv, depart + (cible - depart) * avance, cs, proches, ecart,
                     self.champ.d, self.champ.bas, self.champ.pas, self.epaisseur, self.plafond, self.matiere.frottement,
                     sous_pas, dt, e.gravite, np.asarray(e.vent, float), e.amorti, 0.25)
                lim = 400.0
                np.clip(v, -lim, lim, out=v)
            if not np.isfinite(x).all():
                raise RuntimeError("le drapé a divergé")
        return x

    def tension(self) -> np.ndarray:
        """Allongement de chaque fil (1 = longueur du patron) : sert à vérifier qu'un vêtement va à son porteur."""
        d = np.linalg.norm(self.x[self.paires[:, 0]] - self.x[self.paires[:, 1]], axis=1)
        return d / np.maximum(self.repos, 1e-6)
