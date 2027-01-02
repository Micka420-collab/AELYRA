"""Oréa | Maison Sauge 07. Les traces de vie : ce que des mains, des couteaux, des tasses, l'eau et le feu ont laissé.

Une trace se pose sur une peau déjà faite et en reprend la matière, la lecture et le hasard : le fil du bois passe dessous sans
rupture. Seule l'usure change, et elle s'éteint sur ses bords. Deux façons de faire :
- `Peau.bande` et ce qui en découle ajoutent une peau très fine pour un trait net (entaille, rond de tasse, coulure, halo de clou) ;
- `peint` resserre la maille là où il faut et y change l'usure, sans rien ajouter : un passage au sol, un bas de porte grisé.
Chaque appel dit dans son commentaire qui a laissé la trace. Sans réponse, pas de trace.
"""
import numpy as np

from toile import TAU, nuage, unit, vec

LEVE, ENFOUI = .0005, .00012                                                    # au-dessus de la peau, en mètres : plus que l'arrondi de Nanite


def _tri(F):
    """Triangles (face, coins) d'une liste de faces à trois ou quatre coins."""
    quad = np.flatnonzero(F[:, 3] >= 0)
    tous = np.arange(len(F))
    return np.concatenate([tous, quad]), np.concatenate([np.tile([0, 1, 2], (len(F), 1)), np.tile([0, 2, 3], (len(quad), 1))])


class Peau:
    """La peau d'une toile, telle qu'elle est au moment de l'appel. `garde` (matière -> bool) choisit ce qui peut être marqué."""

    def __init__(self, t, garde=None, boite=None):
        P, F, T, M, C, _ = t.tout()
        qui, coins = _tri(F)
        M = np.array(M, object)
        ok = np.ones(len(qui), bool) if garde is None else np.array([garde(m) for m in M])[qui]
        S = P[np.take_along_axis(F[qui], coins, 1)]
        if boite is not None:
            b, h = (np.asarray(x, float) for x in boite)
            ok &= (S.max(1) > b).all(1) & (S.min(1) < h).all(1)
        ok &= np.linalg.norm(np.cross(S[:, 1] - S[:, 0], S[:, 2] - S[:, 0]), axis=1) > 1e-12
        qui, coins = qui[ok], coins[ok]
        self.t, self.S, self.M = t, S[ok], M[qui]
        self.T = np.take_along_axis(T[qui], coins[..., None], 1)
        self.C = C[np.take_along_axis(F[qui], coins, 1)]
        self.N = unit(np.cross(self.S[:, 1] - self.S[:, 0], self.S[:, 2] - self.S[:, 0]))
        self.bas, self.haut = self.S.min(1), self.S.max(1)

    def touche(self, O, n, portee=.03, droit=.75):
        """Première peau sous chaque point en allant contre n. Rend (triangle ou -1, hauteur au-dessus d'elle)."""
        O, n = np.asarray(O, float).reshape(-1, 3), unit(n)
        D = O + n * portee
        b, h = np.minimum(D, O - n * portee).min(0) - 1e-4, np.maximum(D, O - n * portee).max(0) + 1e-4
        ici = np.flatnonzero((self.haut > b).all(1) & (self.bas < h).all(1))
        ici = ici[self.N[ici] @ n > droit]
        qui, loin = np.full(len(O), -1), np.full(len(O), np.inf)
        if not len(ici):
            return qui, loin
        A, U, V = self.S[ici, 0], self.S[ici, 1] - self.S[ici, 0], self.S[ici, 2] - self.S[ici, 0]
        q = np.cross(-n, V)
        det = (U * q).sum(1)
        for k in range(0, len(O), 256):
            s = D[k:k + 256, None] - A
            u = (s * q).sum(2) / det
            r = np.cross(s, U)
            v = (r @ -n) / det
            d = (r * V).sum(2) / det
            bon = (u > -1e-6) & (v > -1e-6) & (u + v < 1 + 1e-6) & (d > 0) & (d < 2 * portee)
            d = np.where(bon, d, np.inf)
            j = d.argmin(1)
            m = d[np.arange(len(j)), j]
            qui[k:k + 256], loin[k:k + 256] = np.where(np.isfinite(m), ici[j], -1), m - portee
        return qui, loin

    def _lit(self, qui, X):
        """Lecture et usure de la peau au point X, prolongées hors du triangle s'il le faut."""
        S, n = self.S[qui], np.cross(self.S[qui, 1] - self.S[qui, 0], self.S[qui, 2] - self.S[qui, 0])
        nn = (n * n).sum(1)
        w = np.stack([(np.cross(S[:, 2] - S[:, 1], X - S[:, 1]) * n).sum(1) / nn, (np.cross(S[:, 0] - S[:, 2], X - S[:, 2]) * n).sum(1) / nn], 1)
        w = np.concatenate([w, 1 - w.sum(1, keepdims=True)], 1)
        return np.einsum("ij,ijk->ik", w, self.T[qui]), np.einsum("ij,ijk->ik", np.clip(w, 0, 1) / np.clip(w, 0, 1).sum(1, keepdims=True), self.C[qui])

    def grille(self, G, n, poids, use=None, sale=None, leve=LEVE, ferme=False, portee=.03, matiere=None):
        """Plaque une grille de points (r, k, 3) sur la peau. `poids` (r, k) de 0 (peau intacte) à 1 (usure voulue) ; `matiere` remplace celle de la peau (vert-de-gris, cire)."""
        G, n = np.asarray(G, float), unit(n)
        r, k = G.shape[:2]
        c2 = np.arange(k) if ferme else np.arange(k - 1)
        i, j = (x.ravel() for x in np.meshgrid(np.arange(r - 1), c2, indexing="ij"))
        j2 = (j + 1) % k
        f = np.stack([i * k + j, i * k + j2, (i + 1) * k + j2, (i + 1) * k + j], 1)
        X = G.reshape(-1, 3)
        sens = np.cross(X[f[:, 1]] - X[f[:, 0]], X[f[:, 3]] - X[f[:, 0]]) @ n
        if np.median(sens) < 0:
            f = f[:, ::-1]
        qv, dv = self.touche(X, n, portee)
        qf, df = self.touche(X[f].mean(1), n, portee)
        bon = (qf >= 0) & np.isfinite(dv)[f].all(1)                                             # rien ne déborde dans le vide au bord d'une pièce
        poids = np.broadcast_to(np.asarray(poids, float), (r, k)).reshape(-1).copy()
        poids[f[~bon].ravel()] = 0                                                              # et la trace s'éteint avant ce bord, au lieu d'y finir en dents de scie
        f, qf = f[bon], qf[bon]
        if not len(f):
            return self
        # Chaque face a ses propres points : deux planches voisines n'ont ni la même lecture ni la même hauteur.
        coins = X[f]
        N = self.N[qf]
        plan = coins - n * (((coins - self.S[qf, 0][:, None]) * N[:, None]).sum(2) / (N @ n)[:, None])[..., None]
        vrai = np.where(np.isfinite(dv), dv, 1e9)[f][..., None]
        vrai = coins - n * vrai
        proche = np.linalg.norm(vrai - plan, axis=2, keepdims=True) < .0015
        w = poids[f].reshape(-1)
        peau, qui, N4 = np.where(proche, vrai, plan).reshape(-1, 3), np.repeat(qf, 4), np.repeat(N, 4, 0)
        uv, c = self._lit(qui, peau)
        plat = peau + N4 * (np.clip(w / .15, 0, 1) * (leve + ENFOUI) - ENFOUI)[:, None]        # le bord s'enfonce d'un cheveu : ni liseré ni ombre portée
        for canal, voulu in ((0, use), (1, sale)):
            if voulu is not None:
                v = np.broadcast_to(np.asarray(voulu, float), (r, k)).reshape(-1)[f].reshape(-1)
                c[:, canal] = c[:, canal] * (1 - w) + v * w
        m = len(f)
        self.t.pose(plat, np.arange(m * 4).reshape(m, 4), uv.reshape(m, 4, 2), matiere or list(self.M[qf]), c[:, 0], c[:, 1], c[:, 2])
        return self

    # -- des gestes ------------------------------------------------------------------------
    def bande(self, ligne, n, large, profil=((-1, 0, 0, 0), (0, 1, 0, 1), (1, 0, 0, 0)), bouts=.08, **k):
        """Un trait le long d'une ligne. `profil` : (place de -1 à 1, poids, use, sale) de part et d'autre ; `bouts` : part qui s'éteint."""
        L, n = np.asarray(ligne, float), unit(n)
        a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))])
        q = np.array(profil, float)
        cote = unit(np.cross(n, np.gradient(L, axis=0)))
        demi = np.broadcast_to(np.asarray(large, float), (len(L),)) / 2
        fin = np.clip(np.minimum(a, a[-1] - a) / max(a[-1] * bouts, 1e-9), 0, 1) if bouts else np.ones(len(L))
        return self.grille(L[:, None] + cote[:, None] * (demi[:, None] * q[:, 0])[..., None], n, fin[:, None] * q[:, 1], np.tile(q[:, 2], (len(L), 1)), np.tile(q[:, 3], (len(L), 1)), **k)

    def entaille(self, p, q, n, large=.0016):
        """Un coup de lame : le fond noirci par la crasse, les deux lèvres claires."""
        return self.bande([vec(p) + (vec(q) - vec(p)) * s for s in (0, .15, .85, 1)], n, large * 2.6, ((-1, 0, 0, 0), (-.5, .9, 1, 0), (-.22, 1, 0, 1), (.22, 1, 0, 1), (.5, .9, 1, 0), (1, 0, 0, 0)), bouts=.15)

    def griffe(self, p, q, n, large=.0012):
        """Une rayure claire, nue : le fer qui glisse sur le cuivre ou sur le vernis."""
        return self.bande([vec(p) + (vec(q) - vec(p)) * s for s in (0, .3, .7, 1)], n, large * 2, ((-1, 0, 0, 0), (0, 1, 1, 0), (1, 0, 0, 0)), bouts=.3)

    def rond(self, c, n, r, large=.005, force=.8, graine=0, sale=1., use=0., matiere=None):
        """Le pied d'une tasse mouillée, d'un pot : un cercle jamais entier, plus foncé là où l'eau a tardé à sécher."""
        u = unit(np.cross(n, (0, 1, 0) if abs(unit(n)[1]) < .9 else (1, 0, 0)))
        v, g = np.cross(unit(n), u), np.arange(40) * TAU / 40
        q = np.array([(-1, 0), (-.35, .8), (.35, 1), (1, 0)])
        d = np.stack([np.cos(g), np.sin(g), 0 * g], 1)
        k = np.clip(.62 + .9 * nuage(d * 1.1, 1., graine + 31, 2), 0, 1) * force
        G = vec(c) + (np.cos(g)[:, None] * u + np.sin(g)[:, None] * v)[None] * (r + q[:, :1] * large * .5)[..., None]
        return self.grille(G, n, q[:, 1:] * k, use, sale, ferme=True, matiere=matiere)

    def tache(self, c, n, r, force=.8, use=None, sale=1., graine=0, dur=.5, rangs=4, cotes=18, etire=(1, 1), haut=None, **k):
        """Une tache au bord irrégulier : halo de clou, brûlure, goutte d'huile, poli de la main (use et sale ensemble)."""
        n = unit(n)
        v = unit(vec(haut) - n * np.dot(haut, n)) if haut is not None else unit(np.cross(n, (1, 0, 0) if abs(n[0]) < .9 else (0, 1, 0)))
        u, g = np.cross(v, n), np.arange(cotes) * TAU / cotes
        s = np.linspace(.02, 1, rangs + 1)
        bord = 1 + .30 * nuage(np.stack([np.cos(g), np.sin(g), 0 * g + graine], 1), 1.3, graine + 5, 3)
        G = vec(c) + ((np.cos(g) * etire[0] * bord)[:, None] * u + (np.sin(g) * etire[1] * bord)[:, None] * v)[None] * (s * r)[:, None, None]
        x = np.clip((1 - s) / (1 - dur), 0, 1)
        return self.grille(G, n, np.tile((force * x * x * (3 - 2 * x))[:, None], (1, cotes)), use, sale, ferme=True, **k)

    def coulure(self, p, n, long, large=.012, bas=(0, 0, -1), force=.8, use=None, sale=1., graine=0, **k):
        """L'eau qui a coulé sous un clou, un appui, une ferrure : large en haut, effilée et pâlie en bas."""
        s = np.linspace(0, 1, 9)
        n, bas = unit(n), unit(bas)
        cote = np.cross(n, bas)
        L = vec(p) + bas * (s * long)[:, None] + cote * (large * .35 * nuage(s[:, None] * 2.2, 1., graine, 2) * s)[:, None]
        q = np.array([-1, -.4, .4, 1])
        w = force * (1 - s) ** .7 * np.clip(s * 14 + .2, 0, 1)
        return self.grille(L[:, None] + cote * (large * (1 - .55 * s))[:, None, None] * .5 * q[None, :, None], n, w[:, None] * np.array([0, 1, 1, 0]), use, sale, **k)


def peint(t, loin, pas, use=None, sale=None, fond=.0, garde=None, vers=None):
    """Change l'usure d'une peau sans rien lui ajouter. `loin(P)` : mètres jusqu'au bord de la trace, négatifs dedans ; `fond` : sur quelle
    profondeur elle s'établit. `use`, `sale` : nombres ou fonctions de P. `vers` : seulement les faces tournées de ce côté. La maille se resserre près de la trace, et nulle part ailleurs."""
    M, debut = [], 0
    for b in range(len(t.P)):
        P, F, T, C, G = t.P[b], t.F[b], t.T[b], t.C[b], t.G[b]
        m, debut = np.array(t.M[debut:debut + len(F)], object), debut + len(F)
        d = loin(P)
        taille = np.linalg.norm(P.max(0) - P.min(0))
        if d.min() > taille or (garde is not None and not any(garde(x) for x in set(m))):
            M += m.tolist()
            continue
        base = F[F >= 0].min()
        f0 = np.where(F >= 0, F - base, -1)
        qui, coins = _tri(f0)
        f, uv, m, g = np.take_along_axis(f0[qui], coins, 1), np.take_along_axis(T[qui], coins[..., None], 1), m[qui], G[qui]
        face = np.ones(len(f), bool) if vers is None else unit(np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]])) @ unit(vers) > .4
        for _ in range(14):
            e = np.stack([f, np.roll(f, -1, 1)], 2)                                            # arête k : coins k et k + 1
            a, z = P[e[..., 0]], P[e[..., 1]]
            L, ecart = np.linalg.norm(a - z, axis=2), loin(((a + z) / 2).reshape(-1, 3)).reshape(f.shape)
            coupe = L > np.maximum(pas, 2 * (ecart - L / 2))
            coupe &= face[:, None]
            if not coupe.any():
                break
            cle = np.sort(e, 2)
            uniq, inv = np.unique(cle[coupe], axis=0, return_inverse=True)
            neuf = np.full(f.shape, -1)
            neuf[coupe] = len(P) + inv.reshape(-1)
            P, C = np.concatenate([P, P[uniq].mean(1)]), np.concatenate([C, C[uniq].mean(1)])
            mi = (uv + np.roll(uv, -1, 1)) / 2
            out = []
            nb = coupe.sum(1)
            reste = nb == 0
            out.append((f[reste], uv[reste], np.flatnonzero(reste)))
            for n_ in (1, 2, 3):                                                                # on tourne le triangle pour n'avoir que trois cas
                ici = np.flatnonzero(nb == n_)
                if not len(ici):
                    continue
                k = coupe[ici].argmax(1) if n_ == 1 else ((~coupe[ici]).argmax(1) + 1) % 3 if n_ == 2 else np.zeros(len(ici), int)
                o = (k[:, None] + np.arange(3)) % 3
                v, w = np.take_along_axis(f[ici], o, 1), np.take_along_axis(neuf[ici], o, 1)
                u, x = np.take_along_axis(uv[ici], o[..., None], 1), np.take_along_axis(mi[ici], o[..., None], 1)
                S, U = np.concatenate([v, w], 1), np.concatenate([u, x], 1)
                for tri in {1: ((0, 3, 2), (3, 1, 2)), 2: ((3, 1, 4), (0, 3, 4), (0, 4, 2)), 3: ((0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5))}[n_]:
                    out.append((S[:, tri], U[:, tri], ici))
            f, uv, src = (np.concatenate([o[i] for o in out]) for i in range(3))
            m, g, face = m[src], g[src], face[src]
        d = loin(P)
        w = np.clip(-d / max(fond, 1e-6), 0, 1)
        w = w * w * (3 - 2 * w)
        if garde is not None:
            touche = np.zeros(len(P), bool)
            touche[f[np.array([garde(x) for x in m])].ravel()] = True
            w = w * touche
        C = C.copy()
        for canal, voulu in ((0, use), (1, sale)):
            if voulu is not None:
                C[:, canal] = np.clip(C[:, canal] * (1 - w) + w * (voulu(P) if callable(voulu) else voulu), 0, 1)
        t.P[b], t.C[b], t.G[b] = P, C, g
        t.F[b] = np.concatenate([f + base, -np.ones((len(f), 1), np.int64)], 1)
        t.T[b] = np.concatenate([uv, uv[:, :1]], 1)
        M += m.tolist()
    # Les pièces ont grandi : on renumérote.
    n = 0
    for b in range(len(t.P)):
        F = t.F[b]
        t.F[b] = np.where(F >= 0, F - (F[F >= 0].min() if len(F) else 0) + n, -1)
        n += len(t.P[b])
    t.M, t.n = M, n
    return t


# -- des zones pour `peint` ----------------------------------------------------------------
def boule(c, r):
    return lambda P: np.linalg.norm((np.asarray(P, float) - vec(c)) / (vec(r) / max(vec(r))) if np.ndim(r) else np.asarray(P, float) - vec(c), axis=-1) - (max(vec(r)) if np.ndim(r) else r)


def chemin(ligne, large):
    """Autour d'une ligne brisée : un passage."""
    L = np.asarray(ligne, float)

    def loin(P):
        P, d = np.asarray(P, float), np.inf
        for a, b in zip(L[:-1], L[1:]):
            s = np.clip(((P - a) @ (b - a)) / max((b - a) @ (b - a), 1e-12), 0, 1)
            d = np.minimum(d, np.linalg.norm(P - a - s[..., None] * (b - a), axis=-1))
        return d - large
    return loin


def sous(z, axe=2):
    """Tout ce qui est plus bas que z."""
    return lambda P: np.asarray(P, float)[..., axe] - z


def ride(zone, force, echelle, graine=0):
    """Le même bord, mais irrégulier."""
    return lambda P: zone(P) + force * nuage(np.asarray(P, float), echelle, graine, 3)
