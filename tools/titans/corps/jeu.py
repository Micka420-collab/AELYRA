# SPDX-License-Identifier: GPL-3.0-or-later
"""La version de jeu d'un Titan : du maillage du sculpteur à quatre niveaux légers, dépliés, pesés, prêts à cuire.

    cacher      retire ce que personne ne verra jamais, avec une marge pour ce qui bouge
    alleger     simplifie jusqu'au budget en gardant les lèvres
    planches    découpe la surface en grandes planches naturelles (une bande, un écu, un côté de lame, une patte fendue au-dedans)
    deplier     met chaque planche à plat : conforme, puis « aussi rigide que possible »
    ranger      serre les planches dans une image carrée
    peser       poids d'os lissés le long de la peau
    niveaux     les trois niveaux suivants : mêmes sommets, mêmes UV, mêmes images, coutures gardées

Tout est en mètres, dans le repère de Blender.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
from numba import njit
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.sparse.linalg import splu


@dataclass
class Maille:
    """Sommets soudés et triangles, avec ce que le sculpteur sait de chaque sommet."""
    P: np.ndarray
    T: np.ndarray
    matiere: np.ndarray
    piece: np.ndarray
    os: np.ndarray
    enfoui: np.ndarray
    dehors: np.ndarray
    N: np.ndarray
    vu: np.ndarray           # nombre de directions d'où rien ne cache le sommet
    noms: list = field(default_factory=list)

    CHAMPS = ("P", "matiere", "piece", "os", "enfoui", "dehors", "N", "vu")

    @classmethod
    def lue(cls, m: dict, vu: np.ndarray) -> "Maille":
        return cls(m["P"].astype(float), m["T"].astype(np.int64), m["matiere"].astype(np.int64), m["piece"].astype(np.int64), m["os"].astype(np.int64), m["enfoui"].astype(float),
                   m["dehors"].astype(float), m["N"].astype(float), vu.astype(np.int64), list(m["noms"]))

    def garder(self, tri: np.ndarray) -> "Maille":
        """Le sous-maillage de ces triangles, sommets inutiles retirés."""
        T = self.T[tri] if tri.dtype == bool or tri.ndim == 1 else tri
        u, inv = np.unique(T, return_inverse=True)
        return replace(self, T=inv.reshape(-1, 3), **{c: getattr(self, c)[u] for c in self.CHAMPS})

    def avec(self, autre: "Maille") -> "Maille":
        return replace(self, T=np.concatenate([self.T, autre.T + len(self.P)]), **{c: np.concatenate([getattr(self, c), getattr(autre, c)]) for c in self.CHAMPS})


# ---------------------------------------------------------------- mesures
def normales_faces(P, T):
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    a = np.linalg.norm(n, axis=1)
    return n / (a[:, None] + 1e-20), a * 0.5


def aretes(T, n):
    """Les demi-arêtes triées par arête : (clé, triangle, coin de départ)."""
    m = len(T)
    a = np.concatenate([T[:, 0], T[:, 1], T[:, 2]])
    b = np.concatenate([T[:, 1], T[:, 2], T[:, 0]])
    cle = np.minimum(a, b) * n + np.maximum(a, b)
    tri, coin = np.tile(np.arange(m), 3), np.repeat(np.arange(3), m)
    o = np.argsort(cle, kind="stable")
    return cle[o], tri[o], coin[o], (a < b)[o]


def voisins(T, n, label=None):
    """Couples de triangles qui partagent une arête (t1, c1, t2, c2). Une arête à quatre triangles est appariée dans l'ordre des étiquettes."""
    cle, tri, coin, sens = aretes(T, n)
    debut = np.flatnonzero(np.r_[True, cle[1:] != cle[:-1]])
    compte = np.diff(np.r_[debut, len(cle)])
    d = debut[compte == 2]
    paires = [np.stack([tri[d], coin[d], tri[d + 1], coin[d + 1]], 1)]
    for s, c in zip(debut[compte > 2], compte[compte > 2]):
        q = list(range(s, s + c))
        while len(q) > 1:
            a = q.pop(0)
            meme = [b for b in q if sens[b] != sens[a] and (label is None or label[tri[b]] == label[tri[a]])] or [b for b in q if sens[b] != sens[a]]
            if not meme:
                continue
            b = meme[0]
            q.remove(b)
            paires.append(np.array([[tri[a], coin[a], tri[b], coin[b]]]))
    return np.concatenate(paires)


def bords(T, n):
    """Sommets au bord d'un trou."""
    cle = aretes(T, n)[0]
    u, c = np.unique(cle, return_counts=True)
    b = u[c % 2 == 1]
    return np.unique(np.concatenate([b // n, b % n])), len(b)


# ---------------------------------------------------------------- greffer : un morceau sculpté plus fin, cousu dans la peau
def _taches(T, n, choix):
    """Composantes, par les arêtes, des triangles choisis : (nombre, étiquette de chaque triangle ou -1)."""
    v = voisins(T, n)
    v = v[choix[v[:, 0]] & choix[v[:, 2]]]
    k, c = connected_components(coo_matrix((np.ones(len(v)), (v[:, 0], v[:, 2])), (len(T),) * 2), False)
    c = np.unique(np.where(choix, c, -1), return_inverse=True)[1].reshape(-1) - (0 if choix.all() else 1)
    return c.max() + 1, c


def _net(T, n, choix, tours=4):
    """Une tache d'un seul tenant, sans île ni dent isolée."""
    v = voisins(T, n)
    choix = choix.copy()
    for _ in range(tours):
        q = np.bincount(v[:, 0], choix[v[:, 2]], len(T)) + np.bincount(v[:, 2], choix[v[:, 0]], len(T))
        choix = np.where(q >= 2, True, np.where(q == 0, False, choix))
    for sens in (True, False, True):                                     # la plus grande tache, sans ses trous, puis sans les miettes que cela a prises
        q = choix if sens else ~choix
        k, c = _taches(T, n, q)
        garde = c == np.bincount(c[c >= 0]).argmax()
        choix = garde if sens else ~garde
    return choix


def _anneau(T, choix):
    """Le bord d'une tache, sommet après sommet, la tache à main gauche."""
    e = np.concatenate([T[choix][:, [0, 1]], T[choix][:, [1, 2]], T[choix][:, [2, 0]]])
    n = int(T.max()) + 1
    seul = ~np.isin(e[:, 0] * n + e[:, 1], e[:, 1] * n + e[:, 0])
    suite = {}
    for a, b in e[seul].tolist():
        suite.setdefault(a, []).append(b)
    boucles = []
    while suite:
        a = next(iter(suite))
        l = [a]
        while l[-1] in suite:
            q = suite[l[-1]]
            b = q.pop()
            if not q:
                del suite[l[-1]]
            if b == a:
                break
            l.append(b)
        boucles.append(l)
    boucles.sort(key=len, reverse=True)
    assert len(boucles) == 1 or len(boucles[1]) < 4, [len(b) for b in boucles]
    return np.array(boucles[0])


def greffer(m: dict, f: dict, centre, rayon: float, jour: float = 1.0) -> dict:
    """Remplace ce que le maillage `m` (celui de vue.lire) porte à moins de `rayon` mètres de `centre` par la peau plus fine de `f`, et coud les bords."""
    def loin(P):
        return np.linalg.norm(P - np.asarray(centre, float), axis=1)
    T, F, n = m["T"], f["T"], len(m["P"])
    ote = _net(T, n, (loin(m["P"]) < rayon)[T].any(1))
    mis = _net(F, len(f["P"]), (loin(f["P"]) < rayon - jour)[F].all(1))
    A, B = _anneau(T, ote), _anneau(F, mis) + n                          # tous deux tournent dans le même sens
    P = np.concatenate([m["P"], f["P"]]).astype(float)
    d = np.linalg.norm(P[A][:, None] - P[B][None], axis=2)
    i0, j0 = np.unravel_index(d.argmin(), d.shape)
    A, B = np.roll(A, -i0), np.roll(B, -j0)
    A, B, couture, i, j = np.r_[A, A[0]], np.r_[B, B[0]], [], 0, 0
    while i < len(A) - 1 or j < len(B) - 1:
        a = np.linalg.norm(P[A[i + 1]] - P[B[j]]) if i < len(A) - 1 else np.inf
        b = np.linalg.norm(P[A[i]] - P[B[j + 1]]) if j < len(B) - 1 else np.inf
        if a <= b:
            couture.append((A[i], A[i + 1], B[j]))
            i += 1
        else:
            couture.append((A[i], B[j + 1], B[j]))
            j += 1
    r = {k: np.concatenate([m[k], f[k]]) for k in ("P", "N", "C", "A", "matiere", "os", "piece", "enfoui", "dehors")}
    t = np.concatenate([T[~ote], F[mis] + n, np.array(couture)])
    u, inv = np.unique(t, return_inverse=True)
    return {**{k: v[u] for k, v in r.items()}, "T": inv.reshape(-1, 3), "noms": m["noms"]}


# ---------------------------------------------------------------- alléger
def cacher(m: Maille, marge, seuil: float = 8.0) -> Maille:
    """Ne garde que ce qu'on peut voir, plus une marge (en mètres le long de la surface, un nombre ou un par sommet) pour les
    parties qui bougent. `seuil` : enfoui plus profond que cela dans une autre pièce, on oublie."""
    n = len(m.P)
    e = np.concatenate([m.T[:, [0, 1]], m.T[:, [1, 2]], m.T[:, [2, 0]]])
    _, i = np.unique(e.min(1) * n + e.max(1), return_index=True)
    e = e[i]
    g = csr_matrix(coo_matrix((np.linalg.norm(m.P[e[:, 0]] - m.P[e[:, 1]], axis=1) + 1e-6, (e[:, 0], e[:, 1])), (n, n)))
    d = dijkstra(g, directed=False, indices=np.flatnonzero(m.vu > 1), min_only=True, limit=float(np.max(marge)) + 1)
    bon = (d <= marge) & (m.enfoui > -seuil)
    m = m.garder(bon[m.T].any(1))
    return miettes(m, 200)


def miettes(m: Maille, mini: int = 60, aire: float = 60.0) -> Maille:
    """Retire les éclats que la simplification a détachés : liés par des arêtes, moins de `mini` triangles ou d'`aire` mètres carrés."""
    v = voisins(m.T, len(m.P))
    k, c = connected_components(coo_matrix((np.ones(len(v)), (v[:, 0], v[:, 2])), (len(m.T),) * 2), False)
    return m.garder(((np.bincount(c, minlength=k) >= mini) & (np.bincount(c, normales_faces(m.P, m.T)[1], k) >= aire))[c])


def _entourage(T, n):
    """Matrice de voisinage des sommets et nombre de voisins."""
    I, J = np.r_[T[:, 0], T[:, 1], T[:, 2]], np.r_[T[:, 1], T[:, 2], T[:, 0]]
    A = csr_matrix((np.ones(2 * len(I), np.float32), (np.r_[I, J], np.r_[J, I])), (n, n))
    A.data[:] = 1
    return A, np.maximum(np.asarray(A.sum(1)).ravel(), 1)


def apaiser(m: Maille, tours, force=1.0) -> Maille:
    """Efface le petit relief que des triangles de trois mètres ne sauraient rendre (la carte de relief le portera), sans rétrécir les
    masses : lissage de Taubin. `tours` paires de passes, `force` : 0 à 1 par sommet. Les normales sont celles de la forme apaisée."""
    A, d = _entourage(m.T, len(m.P))
    f = np.broadcast_to(np.asarray(force, float), len(m.P)).copy()
    f[bords(m.T, len(m.P))[0]] = 0
    c = m.P.mean(0)
    P = (m.P - c).astype(np.float32)
    for k in range(2 * tours):
        P += ((0.5 if k % 2 == 0 else -0.53) * f)[:, None].astype(np.float32) * ((A @ P) / d[:, None].astype(np.float32) - P)
    P = P.astype(float) + c
    N = np.cross(P[m.T[:, 1]] - P[m.T[:, 0]], P[m.T[:, 2]] - P[m.T[:, 0]])
    N = np.stack([np.bincount(m.T.ravel(), np.repeat(N[:, a], 3), len(P)) for a in range(3)], 1)
    return replace(m, P=P, N=N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-20))


@njit(cache=True)
def _sans_conflit(ordre, a, b, nt):
    """Parmi des bascules triées, celles qui ne se partagent aucun triangle."""
    pris, garde = np.zeros(nt, np.uint8), np.zeros(len(ordre), np.uint8)
    for i in ordre:
        if not pris[a[i]] and not pris[b[i]]:
            pris[a[i]] = pris[b[i]] = 1
            garde[i] = 1
    return garde


def basculer(m: Maille, tours=10, ecart=0.9) -> Maille:
    """Retourne les arêtes mal posées : fini les éclats qui prennent le soleil de travers. Une bascule doit rapprocher les faces des
    normales de leurs sommets, ou arrondir les triangles, sans bouger la surface de plus de `ecart` mètre."""
    T, P, N, n = m.T.copy(), m.P, m.N, len(m.P)
    sceau = m.piece * 8 + m.matiere

    def note(a, b, c):
        x = np.cross(P[b] - P[a], P[c] - P[a])
        l = np.linalg.norm(x, axis=1)
        nf = x / (l[:, None] + 1e-12)
        al = np.minimum(np.minimum((nf * N[a]).sum(1), (nf * N[b]).sum(1)), (nf * N[c]).sum(1))
        q = 2 * np.sqrt(3) * l / (((P[b] - P[a]) ** 2).sum(1) + ((P[c] - P[b]) ** 2).sum(1) + ((P[a] - P[c]) ** 2).sum(1) + 1e-12)
        return np.minimum(al, 0.6) + 0.55 * np.minimum(q, 0.5), nf

    for tour in range(tours):
        v = voisins(T, n)
        t1, c1, t2, c2 = v.T
        a, b, c, d = T[t1, c1], T[t1, (c1 + 1) % 3], T[t1, (c1 + 2) % 3], T[t2, (c2 + 2) % 3]
        ok = (T[t2, c2] == b) & (T[t2, (c2 + 1) % 3] == a) & (c != d)
        e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
        cles = np.unique(e.min(1) * n + e.max(1))
        k = np.minimum(c, d) * n + np.maximum(c, d)
        ok &= cles[np.minimum(np.searchsorted(cles, k), len(cles) - 1)] != k                     # l'arête neuve ne doit pas déjà servir
        ok &= (sceau[a] == sceau[b]) | (sceau[c] == sceau[d])
        i = np.flatnonzero(ok)
        a, b, c, d, t1, t2 = (x[i] for x in (a, b, c, d, t1, t2))
        (n1, f1), (n2, f2), (n3, f3), (n4, f4) = note(a, b, c), note(b, a, d), note(a, d, c), note(d, b, c)
        gain = np.minimum(n3, n4) - np.minimum(n1, n2)
        u, w = P[b] - P[a], P[d] - P[c]                                                         # distance entre les deux diagonales
        x = np.cross(u, w)
        dist = np.abs(((P[c] - P[a]) * x).sum(1)) / (np.linalg.norm(x, axis=1) + 1e-9)
        s = (gain > 0.03) & (dist < ecart) & ((f3 * f4).sum(1) > -0.2) & ((f3 * (f1 + f2)).sum(1) > 0.1) & ((f4 * (f1 + f2)).sum(1) > 0.1)
        i = np.flatnonzero(s)
        if len(i) < 1 + len(T) // 20000:
            break
        g = _sans_conflit(np.argsort(-gain[i]), t1[i], t2[i], len(T)).astype(bool)
        i = i[g]
        T[t1[i]], T[t2[i]] = np.stack([a[i], d[i], c[i]], 1), np.stack([d[i], b[i], c[i]], 1)
    return replace(m, T=T)


def defroisser(m: Maille, tours=8, seuil=0.17) -> Maille:
    """Les triangles repliés, presque à l'équerre de la surface qui les entoure, sont tirés à plat : ils faisaient des éclats noirs.
    Un groupe de sommets voisins que le remède replie davantage revient à sa place."""
    P, n = m.P.copy(), len(m.P)
    A, d = _entourage(m.T, n)
    libre = np.ones(n, bool)
    libre[bords(m.T, n)[0]] = False

    def accord(P):
        """De chaque triangle avec la normale de ses sommets, au pire."""
        nf, a = normales_faces(P, m.T)
        N = np.stack([np.bincount(m.T.ravel(), np.repeat(nf[:, k] * a, 3), n) for k in range(3)], 1)
        N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-20
        return (nf[:, None] * N[m.T]).sum(2).min(1), a

    for _ in range(tours):
        v = np.zeros(n, bool)
        v[m.T[accord(P)[0] < seuil].ravel()] = True
        v &= libre
        if not v.any():
            break
        P[v] += 0.5 * ((A[v] @ P) / d[v, None] - P[v])
    bouge = np.abs(P - m.P).max(1) > 0
    B = A.tocoo()
    s = bouge[B.row] & bouge[B.col]
    groupe = connected_components(coo_matrix((np.ones(s.sum()), (B.row[s], B.col[s])), (n, n)), False)[1]
    mal = np.zeros((2, n))
    for k, Q in enumerate((m.P, P)):
        t, a = accord(Q)
        g = np.where(bouge[m.T], groupe[m.T], -1).max(1)
        mal[k] = np.bincount(g[g >= 0], (np.maximum(0, 0.5 - t) * a)[g >= 0], n)
    pire = bouge & (mal[1] > 0.98 * mal[0])[groupe]
    P[pire] = m.P[pire]
    return replace(m, P=P)


@njit(cache=True)
def _rabats(T, P, N, debut, liste, mal, libre, sceau, ecart):
    """Pour chaque sommet d'un triangle replié, le voisin sur qui le rabattre efface le mieux le pli : (voisin ou -1, gain)."""
    n = len(P)
    vers, gain = np.full(n, -1, np.int64), np.zeros(n)
    marque = np.full(n, -1, np.int64)

    def defaut(a, b, c):
        x, y = P[b] - P[a], P[c] - P[a]
        q = np.array([x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]])
        l = np.sqrt((q ** 2).sum())
        if l < 1e-6:
            return 1.0, q
        z = P[c] - P[b]
        d = min((q * N[a]).sum(), (q * N[b]).sum(), (q * N[c]).sum()) / l
        forme = 2 * np.sqrt(3.0) * l / ((x ** 2).sum() + (y ** 2).sum() + (z ** 2).sum() + 1e-12)
        return max(0.0, 0.5 - d) * l * 0.5 + max(0.0, 0.12 - forme) * 2.0, q

    for v in range(n):
        if not mal[v] or not libre[v]:
            continue
        tri = liste[debut[v]:debut[v + 1]]
        m = 0
        avant = 0.0
        for t in tri:
            avant += defaut(T[t, 0], T[t, 1], T[t, 2])[0]
            for k in range(3):
                if T[t, k] != v and marque[T[t, k]] != v:
                    marque[T[t, k]] = v
                    m += 1
        if m != len(tri):                                                # bord ou nœud de plusieurs nappes : on n'y touche pas
            continue
        for t0 in tri:
            for k0 in range(3):
                w = T[t0, k0]
                if w == v or sceau[w] != sceau[v] or T[t0, (k0 + 2) % 3] != v:
                    continue
                commun = 0                                               # deux voisins en commun, pas un de plus : la surface reste une surface
                for t in liste[debut[w]:debut[w + 1]]:
                    for k in range(3):
                        if T[t, k] != v and T[t, k] != w and marque[T[t, k]] == v:
                            commun += 1
                if commun != 4 and commun != 2:
                    continue
                partage = 0
                apres, bon = 0.0, True
                s = np.zeros(3)
                for t in tri:
                    if T[t, 0] == w or T[t, 1] == w or T[t, 2] == w:
                        partage += 1
                        continue
                    a, b, c = (w if T[t, 0] == v else T[t, 0]), (w if T[t, 1] == v else T[t, 1]), (w if T[t, 2] == v else T[t, 2])
                    d, q = defaut(a, b, c)
                    apres += d
                    s += q
                    if (q ** 2).sum() < 1e-6:
                        bon = False
                        break
                if not bon or partage != 2:
                    continue
                l = np.sqrt((s ** 2).sum()) + 1e-12
                if abs((s * (P[v] - P[w])).sum()) / l > ecart:
                    continue
                g = avant - apres
                if g > gain[v] and g > 0.35 * avant and g > 0.05:
                    gain[v], vers[v] = g, w
    return vers, gain


def ecraser(m: Maille, tours=8, ecart=1.1, seuil=0.3) -> Maille:
    """Les plis minuscules que la simplification a froissés : un sommet du pli se rabat sur un voisin, et le pli disparaît."""
    for _ in range(tours):
        T, n = m.T, len(m.P)
        nf, _ = normales_faces(m.P, T)
        mal = np.zeros(n, bool)
        mal[T[(nf[:, None] * m.N[T]).sum(2).min(1) < seuil].ravel()] = True
        o = np.argsort(T.ravel(), kind="stable")
        debut = np.searchsorted(T.ravel()[o], np.arange(n + 1))
        libre = np.ones(n, bool)
        libre[bords(T, n)[0]] = False
        vers, gain = _rabats(T, m.P, m.N, debut, o // 3, mal, libre, m.piece * 8 + m.matiere, ecart)
        i = np.flatnonzero(vers >= 0)
        if not len(i):
            break
        pris, table = np.zeros(n, bool), np.arange(n)
        for v in i[np.argsort(-gain[i])]:                                # les plus utiles d'abord, jamais deux sur le même tour de sommets
            r = np.unique(T[np.r_[o[debut[v]:debut[v + 1]], o[debut[vers[v]]:debut[vers[v] + 1]]] // 3])
            if not pris[r].any():
                pris[r] = True
                table[v] = vers[v]
        T = table[T]
        m = replace(m, T=T).garder((T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0]))
    return m


def caler(m: Maille, tours=6, force=1.0, course=0.9) -> Maille:
    """Les facettes se calent sur les vraies normales de leurs sommets : les masses et les plis restent, les facettes s'effacent.
    Un triangle dont les sommets ne sont pas d'accord entre eux (une arête, une lèvre) ne tire pas. `course` : le plus grand déplacement."""
    P, T, n = m.P.copy(), m.T, len(m.P)
    f = np.broadcast_to(np.asarray(force, float), n).copy()
    f[bords(T, n)[0]] = 0
    g = m.N[T].sum(1)
    l = np.linalg.norm(g, axis=1, keepdims=True)
    g, foi = g / (l + 1e-20), np.clip(2 * l[:, 0] / 3 - 1, 0, 1)
    for _ in range(tours):
        a = normales_faces(P, T)[1]
        h = ((P[T].mean(1)[:, None] - P[T]) * g[:, None]).sum(2) * (a * foi)[:, None]
        P += (f / (np.bincount(T.ravel(), np.repeat(a, 3), n) + 1e-9))[:, None] * np.stack([np.bincount(T.ravel(), (h * g[:, k:k + 1]).ravel(), n) for k in range(3)], 1)
    q = P - m.P
    return replace(m, P=m.P + q * np.minimum(1, course / (np.linalg.norm(q, axis=1) + 1e-9))[:, None])


def _simplifier(T, P, A, cible, verrou=None, options=None):
    """meshopt_simplifyWithAttributes, appelé avec ses vrais types (l'enveloppe Python ne les déclare pas). Un écart d'attribut y coûte ce
    qu'il vaut fois le côté du triangle : une normale se donne telle quelle, une longueur se divise par un côté courant."""
    import ctypes as c
    import meshoptimizer as mo
    from meshoptimizer._loader import lib
    f, z, uf, uu = lib.meshopt_simplifyWithAttributes, c.c_size_t, c.POINTER(c.c_float), c.POINTER(c.c_uint)
    f.restype, f.argtypes = z, [uu, uu, z, uf, z, z, uf, z, uf, z, c.POINTER(c.c_ubyte), z, c.c_float, c.c_uint, uf]
    I = np.ascontiguousarray(T.ravel(), np.uint32)
    P, A, W = np.ascontiguousarray(P, np.float32), np.ascontiguousarray(A, np.float32), np.ones(A.shape[1], np.float32)
    V = None if verrou is None else np.ascontiguousarray(verrou, np.uint8)
    sortie, err = np.zeros(len(I), np.uint32), c.c_float()
    k = f(sortie.ctypes.data_as(uu), I.ctypes.data_as(uu), len(I), P.ctypes.data_as(uf), len(P), 12, A.ctypes.data_as(uf), A.shape[1] * 4, W.ctypes.data_as(uf), A.shape[1],
          None if V is None else V.ctypes.data_as(c.POINTER(c.c_ubyte)), int(cible) * 3, 1.0, mo.SIMPLIFY_PRUNE if options is None else options, c.byref(err))
    return k, sortie


def alleger(m: Maille, cible: int, plis: np.ndarray | None = None, poids_normale=0.25, verrou: np.ndarray | None = None, palier=0.7) -> Maille:
    """Simplifie jusqu'à `cible` triangles, par paliers : d'un seul coup, meshoptimizer réduit partout de même et ne choisit qu'à la fin.
    `poids_normale` : ce que vaut un radian d'erreur, en côtés de triangle ; un nombre, ou un par sommet pour garder plus de triangles là où
    l'on regarde de près. `plis` : attributs en plus, à la même échelle (la peau qui plie garde ses boucles)."""
    P = np.ascontiguousarray(m.P, np.float32)
    A = [m.N * np.reshape(poids_normale, (-1, 1))]
    if plis is not None:
        A.append(plis)
    A, T = np.ascontiguousarray(np.concatenate(A, 1), np.float32), m.T
    while len(T) > cible:
        k, sortie = _simplifier(T, P, A, max(cible, int(len(T) * palier)), verrou)
        if k >= T.size:
            break
        T = sortie[:k].reshape(-1, 3).astype(np.int64)
    return m.garder(T)


# ---------------------------------------------------------------- planches
def lisser_etiquettes(T, n, lab, tours=6):
    """Chaque triangle prend l'avis de ses voisins : les coutures se redressent."""
    v = voisins(T, n)
    m = len(T)
    vus = np.full((m, 3), -1)
    vus[v[:, 0], v[:, 1]] = v[:, 2]
    vus[v[:, 2], v[:, 3]] = v[:, 0]
    lab = lab.copy()
    for _ in range(tours):
        q = np.where(vus >= 0, lab[np.maximum(vus, 0)], lab[:, None])
        for i, j in ((0, 1), (0, 2), (1, 2)):
            s = (q[:, i] == q[:, j]) & (q[:, i] != lab)
            lab[s] = q[s, i]
    return lab


def planches(m: Maille, lab: np.ndarray, angle: np.ndarray | None = None, petit: float = 700.0, mini: int = 60, seules=()):
    """Rend (planche de chaque triangle, sommet déplié de chaque coin, étiquettes nettes). `angle` : par triangle, NaN sauf pour les tubes à fendre à ±pi.
    Un îlot rejoint la planche avec qui il partage la plus longue frontière, sauf si son étiquette est dans `seules`."""
    import heapq
    n, nt = len(m.P), len(m.T)
    lab = lisser_etiquettes(m.T, n, lab)
    aire = normales_faces(m.P, m.T)[1]
    v = voisins(m.T, n, lab)
    ok = lab[v[:, 0]] == lab[v[:, 2]]
    k, comp = connected_components(coo_matrix((np.ones(ok.sum()), (v[ok, 0], v[ok, 2])), (nt, nt)), False)
    a, c = np.bincount(comp, aire, k), np.bincount(comp, minlength=k)
    etiq = np.zeros(k, lab.dtype)
    etiq[comp] = lab
    f = v[~ok]
    lon = np.linalg.norm(m.P[m.T[f[:, 0], f[:, 1]]] - m.P[m.T[f[:, 0], (f[:, 1] + 1) % 3]], axis=1)
    cote = [dict() for _ in range(k)]
    for i, j, l in zip(comp[f[:, 0]].tolist(), comp[f[:, 2]].tolist(), lon.tolist()):
        cote[i][j] = cote[i].get(j, 0) + l
        cote[j][i] = cote[j].get(i, 0) + l
    pere = list(range(k))
    def racine(i):
        while pere[i] != i:
            pere[i] = pere[pere[i]]
            i = pere[i]
        return i
    garde = set(seules)
    tas = [(a[i], i) for i in range(k)]
    heapq.heapify(tas)
    while tas:
        x, i = heapq.heappop(tas)
        if pere[i] != i or x != a[i] or not cote[i] or not (a[i] < petit or c[i] < mini) or (etiq[i] in garde and c[i] >= mini):
            continue
        j = max(cote[i], key=lambda q: cote[i][q] * (0.05 if etiq[q] in garde else 1))
        pere[i] = j
        a[j] += a[i]
        c[j] += c[i]
        for q, l in cote[i].items():                                     # les frontières de l'îlot passent à son hôte
            del cote[q][i]
            if q != j:
                cote[j][q] = cote[j].get(q, 0) + l
                cote[q][j] = cote[q].get(j, 0) + l
        cote[i] = {}
        heapq.heappush(tas, (a[j], j))
    lab = etiq[np.array([racine(i) for i in range(k)])[comp]]
    v = voisins(m.T, n, lab)
    ok = lab[v[:, 0]] == lab[v[:, 2]]
    if angle is not None:                                               # la fente d'un tube
        ok &= ~(np.abs(angle[v[:, 0]] - angle[v[:, 2]]) > np.pi)
    w = v[ok]
    k, comp = connected_components(coo_matrix((np.ones(len(w)), (w[:, 0], w[:, 2])), (nt, nt)), False)
    # Coins soudés par les arêtes non coupées. Une arête est parcourue en sens contraire par ses deux triangles ; on s'en assure.
    coin = lambda t, i: t * 3 + i % 3
    plat = m.T.ravel()
    a0, a1, b0, b1 = coin(w[:, 0], w[:, 1]), coin(w[:, 0], w[:, 1] + 1), coin(w[:, 2], w[:, 3]), coin(w[:, 2], w[:, 3] + 1)
    croise = plat[a0] == plat[b1]
    i, j = np.r_[a0, a1], np.r_[np.where(croise, b1, b0), np.where(croise, b0, b1)]
    _, soude = connected_components(coo_matrix((np.ones(len(i)), (i, j)), (nt * 3, nt * 3)), False)
    return comp, soude.reshape(-1, 3), lab


def _repos(P, T):
    """Chaque triangle posé dans son plan : trois points de R²."""
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    e = b - a
    l = np.linalg.norm(e, axis=1) + 1e-9
    u = e / l[:, None]
    f = c - a
    x = (f * u).sum(1)
    y = np.linalg.norm(np.cross(u, f), axis=1) + 1e-9
    X = np.zeros((len(T), 3, 2))
    X[:, 1, 0], X[:, 2, 0], X[:, 2, 1] = l, x, y
    return X


def _conforme(X, T, n):
    """Carte conforme libre (moindres carrés), deux sommets fixés aux bouts."""
    A = 0.5 * X[:, 1, 0] * X[:, 2, 1]
    s = 1 / np.sqrt(2 * A)
    # pour chaque triangle : somme W_j U_j = 0, W_j complexe
    W = np.stack([X[:, 2] - X[:, 1], X[:, 0] - X[:, 2], X[:, 1] - X[:, 0]], 1) * s[:, None, None]
    m = len(T)
    r, c = np.repeat(np.arange(m), 3), T.ravel()
    a, b = W[..., 0].ravel(), W[..., 1].ravel()
    M = csr_matrix(coo_matrix((np.r_[a, -b, b, a], (np.r_[r, r, r + m, r + m], np.r_[c, c + n, c, c + n])), (2 * m, 2 * n)))
    return M


def aplatir(P, T, tours=40):
    """Une planche mise à plat. Rend (U, nombre de triangles retournés)."""
    n = len(P)
    X = _repos(P, T)
    M = _conforme(X, T, n)
    c = P.mean(0)
    _, _, V = np.linalg.svd(P[:: max(1, n // 4000)] - c, full_matrices=False)
    t = (P - c) @ V[0]
    i, j = int(t.argmin()), int(t.argmax())
    l = t[j] - t[i]
    fixe = np.array([i, j, i + n, j + n])
    val = np.array([0, l, 0, 0.0])
    libre = np.setdiff1d(np.arange(2 * n), fixe)
    H = (M[:, libre].T @ M[:, libre]).tocsc()
    H = H + csr_matrix((np.full(len(libre), 1e-10 * H.diagonal().mean()), (np.arange(len(libre)),) * 2), H.shape).tocsc()
    x = np.zeros(2 * n)
    x[fixe] = val
    x[libre] = splu(H).solve(-(M[:, libre].T @ (M[:, fixe] @ val)))
    U = np.stack([x[:n], x[n:]], 1)
    d = _det(U, T)
    if d.sum() < 0:
        U[:, 1] *= -1
    # L'échelle d'une carte conforme dérive : on part de l'aire juste, puis chaque triangle tire vers sa forme rigide.
    U *= np.sqrt((X[:, 1, 0] * X[:, 2, 1]).sum() / max(1e-9, np.abs(_det(U, T)).sum()))
    cot = np.empty((len(T), 3))
    for k in range(3):
        p, q = X[:, (k + 1) % 3] - X[:, k], X[:, (k + 2) % 3] - X[:, k]
        cot[:, k] = (p * q).sum(1) / np.abs(p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0])
    cot = np.clip(cot, 0.05, 20)                                         # poids du côté opposé au coin k
    I = np.concatenate([T[:, (k + 1) % 3] for k in range(3)])
    J = np.concatenate([T[:, (k + 2) % 3] for k in range(3)])
    w = np.concatenate([cot[:, k] for k in range(3)])
    L = coo_matrix((np.r_[w, w, -w, -w], (np.r_[I, J, I, J], np.r_[I, J, J, I])), (n, n)).tocsc()
    L = L + csr_matrix((np.full(n, 1e-7 * L.diagonal().mean()), (np.arange(n),) * 2), (n, n)).tocsc()
    lu = splu(L)
    dX = [X[:, (k + 1) % 3] - X[:, (k + 2) % 3] for k in range(3)]
    meilleur, score = U, (_det(U, T) <= 0).sum()
    for tour in range(tours):
        S = np.zeros((len(T), 2, 2))
        for k in range(3):
            dU = U[T[:, (k + 1) % 3]] - U[T[:, (k + 2) % 3]]
            S += cot[:, k, None, None] * dU[:, :, None] * dX[k][:, None, :]
        th = np.arctan2(S[:, 1, 0] - S[:, 0, 1], S[:, 0, 0] + S[:, 1, 1])
        co, si = np.cos(th), np.sin(th)
        B = np.zeros((n, 2))
        for k in range(3):
            v = cot[:, k, None] * np.stack([co * dX[k][:, 0] - si * dX[k][:, 1], si * dX[k][:, 0] + co * dX[k][:, 1]], 1)
            for a in range(2):
                B[:, a] += np.bincount(T[:, (k + 1) % 3], v[:, a], n) - np.bincount(T[:, (k + 2) % 3], v[:, a], n)
        U = lu.solve(B)
        if tour >= 6:
            s = (_det(U, T) <= 0).sum()
            if s <= score or tour == 6:
                meilleur, score = U, s
    return _demeler(meilleur, T)


def _det(U, T):
    a, b = U[T[:, 1]] - U[T[:, 0]], U[T[:, 2]] - U[T[:, 0]]
    return a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]


def _demeler(U, T, tours=60):
    """Les triangles retournés : leurs sommets glissent vers le milieu de leurs voisins."""
    n = len(U)
    I, J = np.r_[T[:, 0], T[:, 1], T[:, 2], T[:, 1], T[:, 2], T[:, 0]], np.r_[T[:, 1], T[:, 2], T[:, 0], T[:, 0], T[:, 1], T[:, 2]]
    A = csr_matrix((np.ones(len(I)), (I, J)), (n, n))
    A.data[:] = 1
    deg = np.asarray(A.sum(1)).ravel()
    U = U.copy()
    for _ in range(tours):
        f = _det(U, T) <= 1e-7
        if not f.any():
            break
        v = np.zeros(n, bool)
        v[T[f].ravel()] = True
        U[v] = 0.35 * U[v] + 0.65 * (A[v] @ U) / deg[v, None]
    return U, int((_det(U, T) <= 0).sum())


def lisser(P, T, n, tours=3, pas=0.5):
    """Forme de repos adoucie : le relief fin ne doit pas froisser la planche."""
    A, deg = _entourage(T, n)
    for _ in range(tours):
        P = P + pas * ((A @ P) / deg[:, None] - P)
    return P


@njit(cache=True)
def _semer(Q, lot, w, h, priorite):
    """Sème les triangles case par case. `lot` < 0 : on compte les couches, et l'on rend la part de chaque triangle couverte par un autre.
    Sinon les lots se posent dans l'ordre de `priorite` ; un lot qui tombe pour plus d'un quart sur un lot déjà posé est refusé."""
    C = np.zeros((h, w), np.int32)
    part, dessus, cases = np.zeros(len(Q)), np.zeros(len(priorite)), np.zeros(len(priorite))
    refus = np.zeros(len(priorite), np.uint8)
    compter = len(priorite) == 0
    for tour in range(2 if compter else 2 * len(priorite)):
        for t in range(len(Q)):
            if not compter and lot[t] != priorite[tour // 2]:
                continue
            ax, ay, bx, by, cx, cy = Q[t, 0, 0], Q[t, 0, 1], Q[t, 1, 0], Q[t, 1, 1], Q[t, 2, 0], Q[t, 2, 1]
            s = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if abs(s) < 1e-9:
                continue
            n = k = 0
            for j in range(max(0, int(np.ceil(min(ay, by, cy) - 0.5))), min(h - 1, int(np.floor(max(ay, by, cy) - 0.5))) + 1):
                for i in range(max(0, int(np.ceil(min(ax, bx, cx) - 0.5))), min(w - 1, int(np.floor(max(ax, bx, cx) - 0.5))) + 1):
                    x, y = i + 0.5, j + 0.5
                    u, v = ((x - ax) * (cy - ay) - (y - ay) * (cx - ax)) / s, ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / s
                    if u < 1e-4 or v < 1e-4 or u + v > 0.9999:
                        continue
                    n += 1
                    if compter:
                        if tour == 0:
                            C[j, i] += 1
                        else:
                            k += C[j, i] > 1
                    elif tour % 2 == 0:
                        k += C[j, i] > 0
                    elif not refus[tour // 2]:
                        C[j, i] = 1
            if compter:
                part[t] = k / n if n else 0
            elif tour % 2 == 0:
                cases[tour // 2] += n
                dessus[tour // 2] += k
        if not compter and tour % 2 == 0:
            refus[tour // 2] = dessus[tour // 2] > 0.25 * cases[tour // 2]
    return part, refus


def _recouvrir(U, grain):
    """Une planche vue en cases : (triangles en cases, largeur, hauteur)."""
    Q = U / grain
    Q = Q - Q.reshape(-1, 2).min(0)
    w, h = np.ceil(Q.reshape(-1, 2).max(0)).astype(int) + 1
    return Q, int(w), int(h)


def _souder(T, n):
    """Coins soudés par les seules arêtes partagées : deux nappes qui ne se touchent qu'en un point se séparent."""
    v = voisins(T, n)
    coin = lambda t, i: t * 3 + i % 3
    a0, a1, b0, b1 = coin(v[:, 0], v[:, 1]), coin(v[:, 0], v[:, 1] + 1), coin(v[:, 2], v[:, 3]), coin(v[:, 2], v[:, 3] + 1)
    plat = T.ravel()
    croise = plat[a0] == plat[b1]
    i, j = np.r_[a0, a1], np.r_[np.where(croise, b1, b0), np.where(croise, b0, b1)]
    _, s = connected_components(coo_matrix((np.ones(len(i)), (i, j)), (T.size, T.size)), False)
    k, c = connected_components(coo_matrix((np.ones(len(v)), (v[:, 0], v[:, 2])), (len(T),) * 2), False)
    return s.reshape(-1, 3), k, c


def _detacher(P, T, V, part, aire, mini):
    """Les triangles à ôter d'une planche repliée pour que le reste ne se recouvre plus : dans chaque pli, la plus petite des couches."""
    n = len(P)
    sur, sens = part > 0.2, _det(V, T) > 0
    v = voisins(T, n)
    ok = sur[v[:, 0]] & sur[v[:, 2]] & (sens[v[:, 0]] == sens[v[:, 2]])
    k, lot = connected_components(coo_matrix((np.ones(ok.sum()), (v[ok, 0], v[ok, 2])), (len(T),) * 2), False)
    lot = np.where(sur, lot, -1)
    a = np.bincount(lot[sur], aire[sur], k)
    a[np.unique(lot[sur & ~sens])] *= 1e-3                               # la couche à l'envers passe après toutes les autres
    ordre = np.unique(lot[sur])
    ordre = ordre[np.argsort(-a[ordre])]
    Q, w, h = _recouvrir(V[T], 0.35)
    refus = np.zeros(k, bool)
    refus[ordre] = _semer(Q, lot, w, h, ordre)[1] > 0
    ote = sur & refus[np.maximum(lot, 0)]
    for _ in range(4):                                                   # un contour sans dents
        q = np.bincount(v[:, 0], ote[v[:, 2]], len(T)) + np.bincount(v[:, 2], ote[v[:, 0]], len(T))
        ote = np.where(q >= 2, True, np.where(q == 0, False, ote))
    return _sans_ilot(P, T, ote, aire, mini) if ote.any() else ote


def _sans_ilot(P, T, choix, aire, mini):
    """Les îlots trop petits pour faire une planche restent avec le morceau qui les entoure."""
    for _ in range(3):
        change = False
        for sens in (True, False):
            if not (choix == sens).any():
                return choix
            k, c = _taches(T, len(P), choix == sens)
            petit = np.bincount(c[c >= 0], aire[c >= 0], k) < mini
            q = (c >= 0) & petit[np.maximum(c, 0)]
            if q.any() and not petit.all():
                choix, change = np.where(q, not sens, choix), True
        if not change:
            break
    return choix


def _partager(P, T, aire, mini):
    """Une planche trop courbe pour être mise à plat, coupée en deux selon ses normales."""
    nf, _ = normales_faces(P, T)
    c = nf[aire.argmax()][None]
    c = np.concatenate([c, nf[(nf @ c[0]).argmin()][None]])
    for _ in range(12):
        q = (nf @ c.T).argmax(1)
        c = np.stack([(nf * (aire * (q == i))[:, None]).sum(0) for i in (0, 1)])
        c /= np.linalg.norm(c, axis=1, keepdims=True) + 1e-12
    return _sans_ilot(P, T, lisser_etiquettes(T, len(P), q, 10) == 1, aire, mini)


def deplier(m: Maille, comp, coin, tours=30, tolere=3.0, mini=40.0):
    """Chaque planche à plat, en mètres. Une planche qui se recouvre elle-même donne ses plis à de nouvelles planches (de `mini` m² au moins),
    tant qu'il en reste plus de `tolere` m². Rend (planche de chaque triangle, sommet déplié de chaque coin, U par coin, triangles retournés, m² encore doubles)."""
    ns = coin.max() + 1
    P = np.zeros((ns, 3))
    P[coin.ravel()] = m.P[m.T.ravel()]
    P = lisser(P, coin, ns, 4)
    ordre = np.argsort(comp, kind="stable")
    borne = np.searchsorted(comp[ordre], np.arange(comp.max() + 2))
    pile = [(ordre[a:b], coin[ordre[a:b]], 0, np.inf) for a, b in zip(borne, borne[1:])]
    U, C, K = np.zeros((len(m.T), 3, 2)), np.zeros_like(coin), np.zeros_like(comp)
    planche = sommet = retournes = 0
    doubles = 0.0
    while pile:
        t, Tg, fois, avant = pile.pop()
        u, inv = np.unique(Tg, return_inverse=True)
        T = inv.reshape(-1, 3)
        X = P[u]
        V, r = aplatir(X, T, tours)
        aire = normales_faces(X, T)[1]
        Q, w, h = _recouvrir(V[T], 0.35)
        part = _semer(Q, np.zeros(len(T), np.int64), w, h, np.zeros(0, np.int64))[0]
        double = float((part * aire).sum())
        if double > tolere and fois < 12 and len(T) > 40:
            ote = _detacher(X, T, V, part, aire, mini) if double < 0.7 * avant else np.zeros(len(T), bool)
            if not ote.any():                                            # une spirale : les couches ne font qu'un, il faut couper la planche en deux
                ote = _partager(X, T, aire, mini)
            if ote.any() and not ote.all():
                for garde in (ote, ~ote):
                    S, k, c = _souder(T[garde], len(X))
                    ids = np.empty(S.max() + 1, np.int64)
                    ids[S.ravel()] = u[T[garde].ravel()]
                    decale = len(P)
                    P = np.concatenate([P, P[ids]])
                    for i in range(k):
                        pile.append((t[garde][c == i], S[c == i] + decale, fois + 1, double))
                continue
        U[t], C[t], K[t] = V[T], T + sommet, planche
        planche, sommet, retournes, doubles = planche + 1, sommet + len(u), retournes + r, doubles + double
    return K, C, U, retournes, doubles


@njit(cache=True)
def _masque(T, w, h):
    """Les cases touchées par des triangles (en cases) : on sème chaque triangle au quart de case."""
    M = np.zeros((h, w), np.uint8)
    for t in range(len(T)):
        ax, ay, bx, by, cx, cy = T[t, 0, 0], T[t, 0, 1], T[t, 1, 0], T[t, 1, 1], T[t, 2, 0], T[t, 2, 1]
        l = max(abs(bx - ax), abs(by - ay), abs(cx - ax), abs(cy - ay), abs(cx - bx), abs(cy - by))
        n = int(l * 3) + 1
        for i in range(n + 1):
            for j in range(n + 1 - i):
                u, v = i / n, j / n
                M[int(ay + (by - ay) * u + (cy - ay) * v), int(ax + (bx - ax) * u + (cx - ax) * v)] = 1
    return M


@njit(cache=True)
def _elargir(M, r):
    h, w = M.shape
    G = np.zeros((h + 2 * r, w + 2 * r), np.uint8)
    for y in range(h):
        for x in range(w):
            if M[y, x]:
                for j in range(2 * r + 1):
                    for i in range(2 * r + 1):
                        if (i - r) ** 2 + (j - r) ** 2 <= r * r + 1:
                            G[y + j, x + i] = 1
    return G


@njit(cache=True)
def _plages(M):
    """Les plages pleines de chaque ligne : (ligne, début, longueur), les plus longues d'abord : ce sont elles qui refusent."""
    out = []
    for y in range(M.shape[0]):
        x = 0
        while x < M.shape[1]:
            if M[y, x]:
                d = x
                while x < M.shape[1] and M[y, x]:
                    x += 1
                out.append((y, d, x - d))
            else:
                x += 1
    q = np.array(out, np.int64)
    return q[np.argsort(-q[:, 2])]


@njit(cache=True)
def _place(libre, S, w, h, n, r, meilleur):
    """Première place où toutes les plages tiennent, bord bas le plus bas. `libre[y, x]` : cases libres à partir de x. Les marges (r) peuvent sortir."""
    for y in range(0, n - h + 2 * r + 1):
        if y + h >= meilleur:
            break
        x = 0
        while x <= n - w + 2 * r:
            saut = 0
            for k in range(len(S)):
                yy, xx = S[k, 0] + y, S[k, 1] + x
                besoin = S[k, 2]
                if yy < r or yy >= n + r:
                    continue
                a, b = max(xx, r), min(xx + besoin, n + r)
                if b <= a:
                    continue
                l = libre[yy - r, a - r]
                if l < b - a:                                             # la case occupée est en a + l : on saute au-delà
                    saut = max(1, a + l - xx + 1)
                    break
            if saut == 0:
                return y, x
            x += saut
    return -1, -1


@njit(cache=True)
def _poser(libre, M, oy, ox, n):
    for y in range(M.shape[0]):
        yy = y + oy
        touche = False
        for x in range(M.shape[1]):
            if M[y, x]:
                libre[yy, x + ox] = 0
                touche = True
        if touche:
            c = 0
            for x in range(n - 1, -1, -1):
                c = 0 if libre[yy, x] == 0 else c + 1
                libre[yy, x] = c


def ranger(U, coin, comp, cote=4096, marge=8, grain=4, essais=10, dire=print):
    """Range les planches (en mètres × densité voulue) dans un carré, serrées au grain de quelques texels, dans la meilleure de
    huit orientations. Rend (UV par coin dans [0, 1], texels par unité)."""
    k, n, r = comp.max() + 1, cote // grain, max(1, round(marge / grain))
    ordre = np.argsort(comp, kind="stable")
    borne = np.searchsorted(comp[ordre], np.arange(k + 1))
    pieces, aire = [], np.zeros(k)
    for i in range(k):
        Q = U[ordre[borne[i]:borne[i + 1]]]
        a = Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0]
        aire[i] = np.abs(a[0][:, 0] * a[1][:, 1] - a[0][:, 1] * a[1][:, 0]).sum() / 2
        X = Q.reshape(-1, 2)
        ang = np.linspace(0, np.pi / 2, 31)[:-1]                          # l'axe de la plus petite boîte
        boite = [np.ptp(X @ np.array([np.cos(t), np.sin(t)])) * np.ptp(X @ np.array([-np.sin(t), np.cos(t)])) for t in ang]
        pieces.append((Q, ang[int(np.argmin(boite))]))
    poids = np.array([np.ptp(p[0].reshape(-1, 2), 0).max() for p in pieces]) * np.sqrt(aire + 1e-9)
    alea = np.random.default_rng(7)

    def tenter(e, tirages):
        """Toutes les planches à l'échelle e (cases par unité). Rend les poses, ou None."""
        formes = []
        for Q, t0 in pieces:
            f = []
            for q in range(8):
                t = t0 + q * np.pi / 2 + (np.pi / 4 if q >= 4 else 0)
                R = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
                Z = (Q @ R.T) * e
                bas = Z.reshape(-1, 2).min(0) - 0.25
                Z = Z - bas
                w, h = (np.floor(Z.reshape(-1, 2).max(0)) + 1).astype(int)
                if w > n or h > n:
                    continue
                M = _masque(Z, w, h)
                G = _elargir(M, r)
                f.append((M, _plages(G), G.shape[1], G.shape[0], R, bas))
            if not f:
                return None
            formes.append(f)
        for tirage in range(tirages):
            o = np.argsort(-poids * (1 if tirage == 0 else np.exp(alea.normal(0, 0.18, k))))
            libre = np.tile(np.arange(n, 0, -1, dtype=np.int64), (n, 1))
            poses = [None] * k
            for i in o:
                choix, haut = None, 1 << 30
                for M, S, w, h, R, bas in formes[i]:
                    y, x = _place(libre, S, w, h, n, r, haut)
                    if y >= 0 and y + h < haut:
                        haut, choix = y + h, (M, y, x, R, bas)
                if choix is None:
                    break
                M, y, x, R, bas = choix
                _poser(libre, M, y, x, n)
                poses[i] = (R, bas, x, y)
            else:
                return poses
        return None

    total = aire.sum()
    e, bas_, haut, garde = n / np.sqrt(total) * 0.80, 0.0, n / np.sqrt(total), None
    for _ in range(14):
        p = tenter(e, essais)
        if p:
            bas_, garde = e, p
        else:
            haut = e
        if bas_ and haut / bas_ < 1.012:
            break
        e = 0.5 * (bas_ + haut) if bas_ else e * 0.95
    uv = np.zeros_like(U)
    for i, (R, bas, x, y) in enumerate(garde):
        t = ordre[borne[i]:borne[i + 1]]
        uv[t] = ((U[t] @ R.T) * bas_ - bas + [x, y]) / n
    dire(f"  rangement : {k} planches, {bas_ * grain:.3f} texel par unité, remplissage {total * bas_ ** 2 / n ** 2:.3f}, étendue {uv.min():.4f} à {uv.max():.4f}")
    return uv, bas_ * grain


# ---------------------------------------------------------------- normales
def normales_coins(P, T, coin, seuil=np.cos(np.radians(42))):
    """Normales lisses partout, sauf aux coutures d'une arête vraiment vive, où chaque planche garde la sienne."""
    nf, _ = normales_faces(P, T)
    ang = np.empty((len(T), 3))
    for k in range(3):
        a, b = P[T[:, (k + 1) % 3]] - P[T[:, k]], P[T[:, (k + 2) % 3]] - P[T[:, k]]
        ang[:, k] = np.arccos(np.clip((a * b).sum(1) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) + 1e-20), -1, 1))
    def somme(idx, n):
        s = np.stack([np.bincount(idx.ravel(), (nf[:, None, a] * ang).ravel(), n) for a in range(3)], 1)
        return s / (np.linalg.norm(s, axis=1, keepdims=True) + 1e-20)
    tout, part = somme(T, len(P)), somme(coin, coin.max() + 1)
    pire = np.ones(len(P))
    np.minimum.at(pire, T.ravel(), (tout[T] * part[coin]).sum(2).ravel())
    N = np.where((pire[T] < seuil)[..., None], part[coin], tout[T])
    return np.where(((N * N).sum(2) < 0.5)[..., None], np.where((nf * nf).sum(1)[:, None, None] < 0.5, [0, 0, 1.0], nf[:, None]), N)      # deux faces qui s'annulent


def tangentes(P, T, N, UV):
    """Tangentes MikkTSpace, celles de Blender et d'Unreal : (m, 3, 4), le signe de la bitangente en dernier."""
    import bpy
    me = bpy.data.meshes.new("t")
    me.vertices.add(len(P))
    me.vertices.foreach_set("co", np.ascontiguousarray(P, np.float32).ravel())
    me.loops.add(len(T) * 3)
    me.loops.foreach_set("vertex_index", np.ascontiguousarray(T, np.int32).ravel())
    me.polygons.add(len(T))
    me.polygons.foreach_set("loop_start", np.arange(0, len(T) * 3, 3, dtype=np.int32))
    me.update(calc_edges=True)
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.ascontiguousarray(UV, np.float32).ravel())
    me.normals_split_custom_set(np.ascontiguousarray(N.reshape(-1, 3), np.float32))
    me.calc_tangents(uvmap="UVMap")
    n = len(T) * 3
    t, s, q = np.empty(n * 3, np.float32), np.empty(n, np.float32), np.empty(n * 3, np.float32)
    me.loops.foreach_get("tangent", t)
    me.loops.foreach_get("bitangent_sign", s)
    me.loops.foreach_get("normal", q)
    bpy.data.meshes.remove(me)
    return np.c_[t.reshape(-1, 3), s].reshape(-1, 3, 4), q.reshape(-1, 3, 3)


# ---------------------------------------------------------------- poids d'os
def diffuser(P, T, W, sigma, pas=3):
    """Lisse des poids le long de la peau, sur une distance `sigma` (mètres, par sommet)."""
    n = len(P)
    X = [P[T[:, k]] for k in range(3)]
    I, J, w = [], [], []
    for k in range(3):
        a, b = X[(k + 1) % 3] - X[k], X[(k + 2) % 3] - X[k]
        cot = (a * b).sum(1) / (np.linalg.norm(np.cross(a, b), axis=1) + 1e-9)
        i, j = T[:, (k + 1) % 3], T[:, (k + 2) % 3]
        I.append(i), J.append(j), w.append(0.5 * np.clip(cot, 0.02, 10) * 0.5 * (sigma[i] ** 2 + sigma[j] ** 2))
    I, J, w = map(np.concatenate, (I, J, w))
    L = coo_matrix((np.r_[w, w, -w, -w], (np.r_[I, J, I, J], np.r_[I, J, J, I])), (n, n)).tocsc()
    masse = np.bincount(T.ravel(), np.repeat(normales_faces(P, T)[1] / 3, 3), n) + 1e-6
    M = csr_matrix((masse, (np.arange(n),) * 2), (n, n)).tocsc()
    lu = splu(M + L * (0.5 / pas))                                       # la chaleur s'étale de sigma quand le temps vaut sigma²/2
    for _ in range(pas):
        W = lu.solve(masse[:, None] * W)
    return np.clip(W, 0, None)


def quatre(W):
    """Les quatre os les plus forts de chaque sommet, somme 1 : (indices, poids)."""
    o = np.argsort(-W, 1)[:, :4]
    w = np.take_along_axis(W, o, 1)
    w[w < 0.004] = 0
    w /= w.sum(1, keepdims=True)
    return np.where(w > 0, o, 0), w


# ---------------------------------------------------------------- niveaux de détail
def volets(T):
    """Les triangles à garder : deux faces collées dos à dos ne sont que des restes, et leurs normales s'annulent."""
    s = np.sort(T, 1)
    _, i, c = np.unique(s, axis=0, return_inverse=True, return_counts=True)
    return (c[i.reshape(-1)] == 1) & (s[:, 0] != s[:, 1]) & (s[:, 1] != s[:, 2])


def niveaux(P, T, N, UV, cibles, plis=None, texel=1.0, dire=print):
    """Des versions de plus en plus légères : (sommets, T, N, UV) par coin, sommets pris dans P. Les coutures d'UV glissent sans s'ouvrir."""
    cle = np.concatenate([T.reshape(-1, 1), np.round(UV.reshape(-1, 2) * 65536), np.round(N.reshape(-1, 3) * 512)], 1).astype(np.int64)
    _, prem, inv = np.unique(cle, axis=0, return_index=True, return_inverse=True)
    v, n, uv = T.ravel()[prem], N.reshape(-1, 3)[prem], UV.reshape(-1, 2)[prem]
    I, out = inv.reshape(-1, 3), []
    A = np.concatenate([n * 0.35, uv * texel * 0.04] + ([] if plis is None else [plis[v]]), 1)
    for cible in cibles:
        while len(I) > cible:
            k, s = _simplifier(I, P[v], A, max(cible, int(len(I) * 0.7)))
            if k >= I.size:
                break
            I = s[:k].reshape(-1, 3).astype(np.int64)
        I = I[volets(v[I])]                                              # ni triangle pincé sur une couture, ni faces dos à dos
        dire(f"  niveau : {len(I)} triangles pour {cible}")
        u, t = np.unique(v[I], return_inverse=True)
        out.append((u, t.reshape(-1, 3), n[I], uv[I]))
    return out


def esquisser(m: Maille, cible: int, famille, soin, calme=14, dire=print) -> Maille:
    """Le dernier niveau d'un maillage fait de cent petites pièces, chacune simplifiée à part : les coutures d'UV du niveau 0 et les fonds
    retirés y casseraient les formes. `m` : les pièces entières du sculpteur. `famille(piece)` : ce qui se simplifie ensemble quand deux
    pièces se touchent ; `soin(piece)` : la part de triangles de chacune, à surface égale."""
    m = alleger(apaiser(m, calme), min(len(m.T), 60_000), poids_normale=0.2)
    m = m.garder(volets(m.T))
    f = famille(m.piece)
    m = m.garder((f[m.T] == f[m.T[:, :1]]).all(1))
    comp = connected_components(coo_matrix((np.ones(len(m.T) * 2), (np.r_[m.T[:, 0], m.T[:, 1]], np.r_[m.T[:, 1], m.T[:, 2]])), (len(m.P),) * 2), False)[1][m.T[:, 0]]
    a = normales_faces(m.P, m.T)[1] * (m.vu[m.T].max(1) > 6)
    vue_ = np.bincount(comp, a)
    qui = np.flatnonzero(vue_ > 25)
    part = np.array([soin(np.bincount(m.piece[m.T[comp == c, 0]]).argmax()) for c in qui]) * vue_[qui] ** 0.6
    n, lot = np.maximum(8, cible * part / part.sum()), None
    n *= cible / n.sum()
    for k, c in zip(n, qui):
        q = m.garder(comp == c)
        t, s = _simplifier(q.T, q.P, q.N * 0.15, int(k), options=0)
        T = s[:t].reshape(-1, 3).astype(np.int64)
        q = q.garder(T[volets(T)])
        lot = q if lot is None else lot.avec(q)
    dire(f"  niveau : {len(lot.T)} triangles pour {cible}, en {len(qui)} pièces")
    return lot


def habiller(m: Maille, P, T, N, UV, comp, sommets):
    """Rend à une esquisse les UV et les normales du niveau 0 (P, T, N, UV, comp) : chaque triangle les prend dans une seule planche.
    `sommets` : étiquette de chaque sommet du niveau 0 ; un triangle ne prend que chez la sienne (m.piece). Rend (sommet voisin, N, UV)."""
    from scipy.spatial import cKDTree
    coins, pl, N0, UV0 = T.ravel(), np.repeat(comp, 3), N.reshape(-1, 3), UV.reshape(-1, 2)
    gf, _ = normales_faces(m.P, m.T)
    lisse = np.stack([np.bincount(m.T.ravel(), np.repeat(gf[:, k], 3), len(m.P)) for k in range(3)], 1)
    lisse /= np.linalg.norm(lisse, axis=1, keepdims=True) + 1e-20
    parent, arbres = np.zeros(len(m.P), int), {}
    for p in np.unique(m.piece):
        j = np.flatnonzero(sommets[coins] == p)
        s = np.flatnonzero(m.piece == p)
        parent[s] = coins[j[cKDTree(P[coins[j]]).query(m.P[s])[1]]]
        arbres[p] = [(q := j[pl[j] == c], cKDTree(P[coins[q]])) for c in np.unique(pl[j])]
    choix = np.zeros((len(m.T), 3), int)
    for t, tri in enumerate(m.T):
        cote, meilleur = np.linalg.norm(m.P[tri] - m.P[np.roll(tri, 1)], axis=1).sum(), np.inf
        for j, arbre in arbres[m.piece[tri[0]]]:
            d, i = arbre.query(m.P[tri])
            w = j[i]
            tendu = np.linalg.norm(UV0[w] - UV0[np.roll(w, 1)], axis=1).sum() / cote
            note = (d.sum() / cote + 0.02) * (2.2 - (N0[w] @ gf[t]).mean()) * (1 + tendu)
            if note < meilleur:
                meilleur, choix[t] = note, w
    n = N0[choix]
    return parent, np.where(((n * gf[:, None]).sum(2) < 0.25)[..., None], lisse[m.T], n), UV0[choix]
