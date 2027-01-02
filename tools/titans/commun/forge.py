# SPDX-License-Identifier: GPL-3.0-or-later
"""La forge : un constructeur de maillages pour les villes des Titans.

Tout se construit en mètres, z vers le haut, x vers l'avant de l'objet. Chaque primitive pose ses propres normales
(les grandes faces restent planes, les chanfreins accrochent la lumière), ses UV en mètres et sa couleur de sommet.
On obtient donc un maillage prêt pour le jeu, sans modificateur à appliquer.

Couleur de sommet : RVB = teinte multipliée par l'ombre, en linéaire ; A = mousse et salissure, de 0 à 1.

    f = Forge("SM_AEL_Banc", detail=0)
    f.matiere("bois_sombre")
    f.boite((0, 0, 0.45), (1.8, 0.4, 0.06), biseau=0.012)
    objet = f.objet()

`detail` vaut 0 près de la caméra, puis 1, 2 et 3 : à chaque niveau, l'auteur retire ce qui ne se voit plus.
"""
from __future__ import annotations

from contextlib import contextmanager
import math

import numpy as np

from .matieres import MATIERES

TAU = 2 * math.pi


def lineaire(couleur) -> np.ndarray:
    """'#RRVVBB' en sRVB, ou triplet déjà linéaire, vers un triplet linéaire."""
    if isinstance(couleur, str):
        h = couleur.lstrip("#")
        c = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
        return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return np.asarray(couleur, float)


def unitaire(v, axis=-1):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=axis, keepdims=True)
    return v / np.where(n < 1e-12, 1, n)


def rotation(axe, angle) -> np.ndarray:
    """Matrice 3 x 3, angle en radians, autour de 'x', 'y', 'z' ou d'un vecteur."""
    a = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}.get(axe, axe) if isinstance(axe, str) else axe
    x, y, z = unitaire(a)
    c, s, t = math.cos(angle), math.sin(angle), 1 - math.cos(angle)
    return np.array([[t * x * x + c, t * x * y - s * z, t * x * z + s * y],
                     [t * x * y + s * z, t * y * y + c, t * y * z - s * x],
                     [t * x * z - s * y, t * y * z + s * x, t * z * z + c]])


def bezier(p0, p1, p2, p3, n) -> np.ndarray:
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = (np.asarray(p, float) for p in (p0, p1, p2, p3))
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3


def lisser(points, n) -> np.ndarray:
    """Courbe de Catmull-Rom centripète passant par les points, rééchantillonnée en n points à pas constant."""
    p = np.asarray(points, float)
    if len(p) < 3:
        t = np.linspace(0, 1, n)[:, None]
        return p[0] * (1 - t) + p[-1] * t
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1], q[i], q[i + 1], q[i + 2]
        t0 = 0.0
        t1 = t0 + max(1e-9, np.linalg.norm(b - a)) ** 0.5
        t2 = t1 + max(1e-9, np.linalg.norm(c - b)) ** 0.5
        t3 = t2 + max(1e-9, np.linalg.norm(d - c)) ** 0.5
        t = np.linspace(t1, t2, 17)[:, None]
        a1 = (t1 - t) / (t1 - t0) * a + (t - t0) / (t1 - t0) * b
        a2 = (t2 - t) / (t2 - t1) * b + (t - t1) / (t2 - t1) * c
        a3 = (t3 - t) / (t3 - t2) * c + (t - t2) / (t3 - t2) * d
        b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
        b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
        out.append(((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)[:-1])
    fin = np.vstack(out + [p[-1:]])
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fin, axis=0), axis=1))])
    s = np.linspace(0, arc[-1], n)
    return np.stack([np.interp(s, arc, fin[:, k]) for k in range(fin.shape[1])], 1)


def cercle(r, n, ry=None, phase=0.0) -> np.ndarray:
    a = np.arange(n) / n * TAU + phase
    return np.stack([r * np.cos(a), (ry if ry else r) * np.sin(a)], 1)


def arc(cx, cy, r, a0, a1, n) -> list[tuple[float, float]]:
    """Points d'un arc de cercle, degrés, extrémités comprises."""
    return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in np.linspace(a0, a1, n)]


def _direct(base) -> np.ndarray:
    """Une base 3 x 3 en colonnes. Une base indirecte retournerait les faces : on la refuse tout de suite."""
    b = np.asarray(base, float)
    if np.linalg.det(b) <= 0:
        raise ValueError("base indirecte : la troisième colonne doit être le produit vectoriel des deux premières")
    return b


def _normale_polygone(p: np.ndarray) -> np.ndarray:
    q = np.roll(p, -1, axis=0)
    return unitaire(np.array([np.sum((p[:, 1] - q[:, 1]) * (p[:, 2] + q[:, 2])),
                              np.sum((p[:, 2] - q[:, 2]) * (p[:, 0] + q[:, 0])),
                              np.sum((p[:, 0] - q[:, 0]) * (p[:, 1] + q[:, 1]))]))


class Forge:
    def __init__(self, nom: str, detail: int = 0, graine: int = 1):
        self.nom, self.detail = nom, detail
        self.alea = np.random.default_rng(graine)
        self.noms: list[str] = []          # matières utilisées, dans l'ordre des emplacements
        self._mat = 0
        self._teinte = np.ones(3)
        self._ombre = 1.0
        self._mousse = 0.0
        self.lots: list[tuple] = []        # (P[n,k,3], N[n,k,3], UV[n,k,2], C[n,k,4], matière)
        self.pile: list = []               # transformations, de l'extérieur vers l'intérieur
        self.prises: dict[str, np.ndarray] = {}   # points d'attache nommés, exportés comme sockets
        self.volumes: list[tuple] = []     # collisions : listes de points convexes

    # ------------------------------------------------------------------ état
    def matiere(self, nom: str, teinte=None, ombre: float | None = None, mousse: float | None = None) -> "Forge":
        """Choisit la matière. La teinte revient au blanc si on ne la donne pas."""
        if nom not in MATIERES:
            raise KeyError(f"matière inconnue : {nom}")
        if nom not in self.noms:
            self.noms.append(nom)
        self._mat = self.noms.index(nom)
        self._teinte = np.ones(3) if teinte is None else lineaire(teinte)
        if ombre is not None:
            self._ombre = ombre
        if mousse is not None:
            self._mousse = mousse
        return self

    @property
    def deux_faces(self) -> bool:
        """Vrai si la matière courante se voit des deux côtés : inutile alors de doubler les faces."""
        return bool(MATIERES[self.noms[self._mat]].get("deux_faces"))

    @contextmanager
    def repere(self, position=(0, 0, 0), tour: float = 0.0, echelle=1.0, base=None):
        """Repère local : `tour` en degrés autour de z, ou `base` matrice 3 x 3. Échelle négative = miroir."""
        m = np.eye(4)
        r = rotation("z", math.radians(tour)) if base is None else _direct(base)
        m[:3, :3] = r @ np.diag(np.broadcast_to(np.asarray(echelle, float), 3))
        m[:3, 3] = position
        self.pile.append(m)
        try:
            yield self
        finally:
            self.pile.pop()

    @contextmanager
    def courbe(self, fonction):
        """Déforme tout ce qui est posé dedans : fonction(P[n,3]) -> P'[n,3], dans le repère courant."""
        self.pile.append(fonction)
        try:
            yield self
        finally:
            self.pile.pop()

    def _appliquer(self, p: np.ndarray, n: np.ndarray | None):
        """Vers le repère de l'objet. Rend aussi True si le sens des faces s'inverse."""
        forme, p, retourne = p.shape, p.reshape(-1, 3), False
        n = None if n is None else n.reshape(-1, 3)
        for t in reversed(self.pile):
            if callable(t):
                if n is not None:
                    e = 1e-3
                    j = np.stack([(t(p + d) - t(p - d)) / (2 * e) for d in np.eye(3) * e], 2)   # j[:, i, k] = d p'_i / d p_k
                    c = np.stack([np.cross(j[:, :, 1], j[:, :, 2]), np.cross(j[:, :, 2], j[:, :, 0]), np.cross(j[:, :, 0], j[:, :, 1])], 2)
                    n = unitaire(np.einsum("nik,nk->ni", c, n))
                p = t(p)
            else:
                m = t[:3, :3]
                if n is not None:
                    d = np.linalg.det(m)
                    n = unitaire(n @ np.linalg.inv(m))   # inverse transposée, en lignes
                    if d < 0:
                        retourne = not retourne
                p = p @ m.T + t[:3, 3]
        return p.reshape(forme), None if n is None else n.reshape(forme), retourne

    def point(self, p) -> np.ndarray:
        return self._appliquer(np.asarray(p, float).reshape(1, 3), None)[0][0]

    def prise(self, nom: str, p=(0, 0, 0)):
        """Un point d'attache nommé (socket)."""
        self.prises[nom] = self.point(p)

    def poser(self, p, n, uv, teinte=None, mat=None, uv_brut=False):
        """Ajoute un lot de faces à k coins : P[n,k,3], N[n,k,3], UV[n,k,2] en mètres, sens direct vu de dehors."""
        p, n, uv = np.asarray(p, float), np.asarray(n, float), np.asarray(uv, float)
        if p.ndim == 2:
            p, n, uv = p[None], n[None], uv[None]
        if not len(p):
            return
        p, n, retourne = self._appliquer(p, n)
        mat = self._mat if mat is None else mat
        t = np.broadcast_to(self._teinte if teinte is None else np.asarray(teinte, float), p.shape) if np.ndim(teinte) < 2 \
            else np.broadcast_to(np.asarray(teinte, float).reshape(len(p), -1, 3), p.shape)
        c = np.concatenate([np.clip(t * self._ombre, 0, 1), np.full(p.shape[:2] + (1,), self._mousse)], 2)
        if not uv_brut:
            uv = uv / MATIERES[self.noms[mat]]["taille_m"]
        if retourne:
            p, n, uv, c = p[:, ::-1], n[:, ::-1], uv[:, ::-1], c[:, ::-1]
        self.lots.append((p, n, uv, c, mat))

    # ------------------------------------------------------------------ primitives
    def boite(self, centre=(0, 0, 0), taille=(1, 1, 1), biseau=0.0, fil=None, haut=(1.0, 1.0), div=1, base=None, sans=(), alea_uv=True):
        """Boîte chanfreinée. `fil` : axe du fil du bois ('x','y','z'), sinon le plus long. `haut` : échelle du dessus.
        `div` : coupes le long du fil, pour la courber. `base` : rotation 3 x 3. `sans` : faces à ne pas créer, '-z' par exemple."""
        h = np.asarray(taille, float) / 2
        b = min(biseau, h.min() * 0.95) if self.detail == 0 else 0.0
        axe = {"x": 0, "y": 1, "z": 2}[fil] if fil else int(np.argmax(h))
        dec = self.alea.uniform(0, 5, 2) if alea_uv else np.zeros(2)
        r = np.eye(3) if base is None else _direct(base)

        def place(q):
            q = np.array(q, float)
            k = (q[..., 2:3] + h[2]) / (2 * h[2]) if h[2] > 0 else 0
            q[..., 0:1] *= 1 + (haut[0] - 1) * k
            q[..., 1:2] *= 1 + (haut[1] - 1) * k
            return q @ r.T + np.asarray(centre, float)

        def carte(q, normal):
            # Le fil suit U ; l'autre axe de la face suit V.
            autres = [i for i in range(3) if i != normal]
            u = axe if axe in autres else autres[0]
            v = [i for i in autres if i != u][0]
            return np.stack([q[..., u], q[..., v]], -1) + dec

        coins = {}
        for normal in range(3):
            i, j = [(1, 2), (2, 0), (0, 1)][normal]
            for s in (-1, 1):
                nom = "-+"[s > 0] + "xyz"[normal]
                hi, hj = h[i] - b, h[j] - b
                carre = [(-hi, -hj), (hi, -hj), (hi, hj), (-hi, hj)]
                if s < 0:
                    carre = carre[::-1]
                q = np.zeros((4, 3))
                q[:, normal] = s * h[normal]
                for k, (x, y) in enumerate(carre):
                    q[k, i], q[k, j] = x, y
                coins[(normal, s)] = q
                if nom in sans:
                    continue
                if div > 1 and axe != normal:
                    t = np.linspace(0, 1, div + 1)
                    # On coupe le quadrilatère le long du fil.
                    k0 = 0 if abs(q[1, axe] - q[0, axe]) > 1e-9 else 1
                    a, bb, c, d = q[k0], q[(k0 + 1) % 4], q[(k0 + 2) % 4], q[(k0 + 3) % 4]
                    lo, hi2 = a + (bb - a) * t[:, None], d + (c - d) * t[:, None]
                    quads = np.stack([lo[:-1], lo[1:], hi2[1:], hi2[:-1]], 1)
                else:
                    quads = q[None]
                n0 = np.zeros(3)
                n0[normal] = s
                p = place(quads)
                nn = unitaire(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]))[:, None].repeat(4, 1)
                self.poser(p, nn, carte(quads, normal))
        if b <= 0:
            return self
        # Chanfreins : douze arêtes et huit coins, normales empruntées aux grandes faces voisines.
        faces_p, faces_n, faces_uv = [], [], []
        for a in range(3):
            i, j = [(1, 2), (2, 0), (0, 1)][a]
            for si in (-1, 1):
                for sj in (-1, 1):
                    t = np.linspace(-(h[a] - b), h[a] - b, (div if a == axe else 1) + 1)
                    for t0, t1 in zip(t[:-1], t[1:]):
                        q = np.zeros((4, 3))
                        q[:, a] = (t0, t1, t1, t0)
                        q[:2, i], q[:2, j] = si * h[i], sj * (h[j] - b)
                        q[2:, i], q[2:, j] = si * (h[i] - b), sj * h[j]
                        nn = np.zeros((4, 3))
                        nn[:2, i], nn[2:, j] = si, sj
                        m = np.zeros(3)
                        m[i], m[j] = si, sj
                        if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), m) < 0:
                            q, nn = q[::-1], nn[::-1]
                        faces_p.append(q), faces_n.append(nn), faces_uv.append(carte(q, i))
        p = place(np.array(faces_p))
        self.poser(p, unitaire(np.array(faces_n) @ r.T), np.array(faces_uv))
        tp, tn, tu = [], [], []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    s = np.array([sx, sy, sz])
                    q = np.array([s * (h - b * (np.arange(3) != k)) for k in range(3)])
                    nn = np.diag(s).astype(float)
                    if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), s) < 0:
                        q, nn = q[::-1], nn[::-1]
                    tp.append(q), tn.append(nn), tu.append(carte(q, 2))
        self.poser(place(np.array(tp)), unitaire(np.array(tn) @ r.T), np.array(tu))
        return self

    def poutre(self, a, b, largeur, epaisseur, biseau=0.01, dessus=(0, 0, 1), div=1):
        """Une pièce de bois de a à b. `largeur` : en travers, `epaisseur` : selon `dessus`."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        x = unitaire(b - a)
        z = np.asarray(dessus, float) - x * np.dot(dessus, x)
        z = unitaire(z) if np.linalg.norm(z) > 1e-6 else unitaire(np.cross(x, (0, 1, 0)))
        y = np.cross(z, x)
        return self.boite((a + b) / 2, (np.linalg.norm(b - a), largeur, epaisseur), biseau, "x", div=div, base=np.stack([x, y, z], 1))

    def tour(self, profil, n=16, centre=(0, 0, 0), seuil=38.0, facettes=False, angles=(0.0, 360.0), base=None, phase=0.0, sens=1):
        """Révolution autour de z. `profil` : [(rayon, z)] du bas vers le haut, surface tournée vers l'extérieur.
        `facettes` : lanterne à pans. `angles` : portion, en degrés. `sens=-1` : surface intérieure (dôme vu de dessous)."""
        pr = np.asarray(profil, float)
        if self.detail:
            n = max(4 if facettes else 5, int(n / (1 + 0.75 * self.detail)))
        seg = np.diff(pr, axis=0)
        lon = np.linalg.norm(seg, axis=1)
        garde = lon > 1e-9
        nr = unitaire(np.stack([seg[:, 1], -seg[:, 0]], 1))      # normale (r, z) d'un segment montant
        cum = np.concatenate([[0], np.cumsum(lon)])
        a0, a1 = math.radians(angles[0]), math.radians(angles[1])
        plein = abs(angles[1] - angles[0]) >= 359.999
        th = np.linspace(a0, a1, n + 1) + phase
        r3 = np.eye(3) if base is None else _direct(base)
        cosl = math.cos(math.radians(seuil))
        tous_p, tous_n, tous_uv = [], [], []
        for k in range(len(seg)):
            if not garde[k]:
                continue
            na = nb = nr[k]
            if k > 0 and garde[k - 1] and np.dot(nr[k - 1], nr[k]) > cosl:
                na = unitaire(nr[k - 1] * lon[k - 1] + nr[k] * lon[k])
            if k + 1 < len(seg) and garde[k + 1] and np.dot(nr[k + 1], nr[k]) > cosl:
                nb = unitaire(nr[k + 1] * lon[k + 1] + nr[k] * lon[k])
            (ra, za), (rb, zb) = pr[k], pr[k + 1]
            rm = max(ra, rb)
            for i in range(n):
                t0, t1 = th[i], th[i + 1]
                m0 = m1 = (t0 + t1) / 2
                if not facettes:
                    m0, m1 = t0, t1
                q = np.array([[ra * math.cos(t0), ra * math.sin(t0), za], [ra * math.cos(t1), ra * math.sin(t1), za],
                              [rb * math.cos(t1), rb * math.sin(t1), zb], [rb * math.cos(t0), rb * math.sin(t0), zb]])
                nn = np.array([[na[0] * math.cos(m0), na[0] * math.sin(m0), na[1]], [na[0] * math.cos(m1), na[0] * math.sin(m1), na[1]],
                               [nb[0] * math.cos(m1), nb[0] * math.sin(m1), nb[1]], [nb[0] * math.cos(m0), nb[0] * math.sin(m0), nb[1]]])
                uv = np.array([[t0 * rm, cum[k]], [t1 * rm, cum[k]], [t1 * rm, cum[k + 1]], [t0 * rm, cum[k + 1]]])
                tous_p.append(q), tous_n.append(nn), tous_uv.append(uv)
        p, nn, uv = np.array(tous_p), np.array(tous_n), np.array(tous_uv)
        if sens < 0:
            p, nn, uv = p[:, ::-1], -nn[:, ::-1], uv[:, ::-1]
        p, nn = p @ r3.T + np.asarray(centre, float), nn @ r3.T
        # Aux pôles, un quadrilatère se réduit à un triangle.
        bas = np.linalg.norm(p[:, 0] - p[:, 1], axis=1) < 1e-7
        haut = np.linalg.norm(p[:, 2] - p[:, 3], axis=1) < 1e-7
        plat = ~bas & ~haut
        self.poser(p[plat], nn[plat], uv[plat])
        for masque, garde3 in ((bas & ~haut, [0, 2, 3]), (haut & ~bas, [0, 1, 2])):
            if masque.any():
                self.poser(p[masque][:, garde3], nn[masque][:, garde3], uv[masque][:, garde3])
        return self

    def tube(self, points, rayons, n=8, section=None, bouts=True, haut=(0, 0, 1), torsion=0.0, seuil=50.0, lisse=None):
        """Balaye une section le long d'un chemin. `rayons` : nombre, liste, ou [(ru, rv)]. `section` : [(u, v)] de rayon 1,
        sens direct, sinon un cercle à n côtés. `lisse` : nombre de points d'une courbe passant par `points`."""
        p = np.asarray(points, float)
        r = np.asarray(rayons, float)
        if r.ndim == 0:
            r = np.full(len(p), float(r))
        if r.ndim == 1:
            r = np.stack([r, r], 1)
        if lisse:
            m = max(2, int(lisse / (1 + self.detail)))
            s0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
            p2 = lisser(p, m)
            s1 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p2, axis=0), axis=1))])
            r = np.stack([np.interp(s1 / s1[-1], s0 / s0[-1], r[:, k]) for k in (0, 1)], 1)
            p = p2
        if section is None:
            if self.detail:
                n = max(3, int(n / (1 + 0.6 * self.detail)))
            sec, doux = cercle(1.0, n), True
        else:
            sec, doux = np.asarray(section, float), False
        m, k = len(p), len(sec)
        t = np.empty_like(p)
        t[1:-1] = p[2:] - p[:-2]
        t[0], t[-1] = p[1] - p[0], p[-1] - p[-2]
        t = unitaire(t)
        # Repère transporté : pas de vrille parasite.
        v = np.asarray(haut, float) - t[0] * np.dot(haut, t[0])
        if np.linalg.norm(v) < 1e-3:
            v = np.cross(t[0], (0, 1, 0)) if abs(t[0][1]) < 0.9 else np.cross(t[0], (1, 0, 0))
        v = unitaire(v)
        vs = [v]
        for i in range(1, m):
            v = v - t[i] * np.dot(v, t[i])
            v = unitaire(v)
            vs.append(v)
        vs = np.array(vs)
        us = np.cross(vs, t)
        arcs = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        ang = torsion * arcs / max(arcs[-1], 1e-9)
        ca, sa = np.cos(ang)[:, None], np.sin(ang)[:, None]
        us, vs = us * ca + vs * sa, vs * ca - us * sa
        anneaux = p[:, None] + us[:, None] * (sec[None, :, 0:1] * r[:, None, 0:1]) + vs[:, None] * (sec[None, :, 1:2] * r[:, None, 1:2])
        # Normales de la section, avec arêtes vives au-delà du seuil.
        s2 = sec * r.mean(0)
        e = np.roll(s2, -1, axis=0) - s2
        ne = unitaire(np.stack([e[:, 1], -e[:, 0]], 1))
        le = np.linalg.norm(e, axis=1)
        na, nb = ne.copy(), ne.copy()
        cosl = -1.0 if doux else math.cos(math.radians(seuil))
        for i in range(k):
            pr, su = (i - 1) % k, (i + 1) % k
            if np.dot(ne[pr], ne[i]) > cosl:
                na[i] = unitaire(ne[pr] + ne[i])
            if np.dot(ne[su], ne[i]) > cosl:
                nb[i] = unitaire(ne[su] + ne[i])
        per = np.concatenate([[0], np.cumsum(le)])
        # Pente du rayon : la normale bascule vers l'axe quand le tube s'effile.
        rm = r.mean(1)
        pente = np.gradient(rm, arcs) if m > 2 else np.full(m, (rm[-1] - rm[0]) / max(arcs[-1], 1e-9))
        i0 = np.arange(k)
        i1 = (i0 + 1) % k
        P = np.stack([anneaux[:-1][:, i0], anneaux[:-1][:, i1], anneaux[1:][:, i1], anneaux[1:][:, i0]], 2).reshape(-1, 4, 3)

        def nor(j, nn):
            w = us[j][:, None] * nn[None, :, 0:1] + vs[j][:, None] * nn[None, :, 1:2]
            return unitaire(w - t[j][:, None] * pente[j][:, None, None])
        a, b = np.arange(m - 1), np.arange(1, m)
        N = np.stack([nor(a, na), nor(a, nb), nor(b, nb), nor(b, na)], 2).reshape(-1, 4, 3)
        dec = self.alea.uniform(0, 3)
        U0, U1 = np.meshgrid(arcs[:-1], per[:-1], indexing="ij")
        U2, U3 = np.meshgrid(arcs[1:], per[1:], indexing="ij")
        UV = np.stack([np.stack([U0, U1], -1), np.stack([U0, U3], -1), np.stack([U2, U3], -1), np.stack([U2, U1], -1)], 2).reshape(-1, 4, 2) + dec
        bas = np.linalg.norm(P[:, 0] - P[:, 1], axis=1) < 1e-7
        hau = np.linalg.norm(P[:, 2] - P[:, 3], axis=1) < 1e-7
        ok = ~bas & ~hau
        self.poser(P[ok], N[ok], UV[ok])
        for masque, g in ((bas & ~hau, [0, 2, 3]), (hau & ~bas, [0, 1, 2])):
            if masque.any():
                self.poser(P[masque][:, g], N[masque][:, g], UV[masque][:, g])
        if bouts:
            for j, s in ((0, -1), (m - 1, 1)):
                if r[j].max() > 1e-4:
                    ring = anneaux[j] if s > 0 else anneaux[j][::-1]
                    ss = s2 if s > 0 else s2[::-1]
                    self.poser(ring[None], np.broadcast_to(t[j] * s, ring.shape)[None], ss[None] + dec)
        return self

    def prisme(self, poly, z0, z1, biseau=0.0, trous=(), base=None, centre=(0, 0, 0), seuil=35.0, sans=()):
        """Polygone plan (x, y) extrudé de z0 à z1, avec trous éventuels. Sens indifférent. `sans` : 'haut', 'bas', 'cotes'."""
        from mathutils.geometry import tessellate_polygon
        from mathutils import Vector

        def direct(q, positif):
            q = np.asarray(q, float)
            aire = np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
            return q if (aire > 0) == positif else q[::-1]

        def rentre(q, d):
            a, c = np.roll(q, 1, axis=0), np.roll(q, -1, axis=0)
            e0, e1 = unitaire(q - a), unitaire(c - q)
            n0, n1 = np.stack([-e0[:, 1], e0[:, 0]], 1), np.stack([-e1[:, 1], e1[:, 0]], 1)
            m = n0 + n1
            return q + m * (d / np.maximum(0.35, 1 + np.sum(n0 * n1, 1)))[:, None]
        r3 = np.eye(3) if base is None else _direct(base)
        c0 = np.asarray(centre, float)
        b = min(biseau, abs(z1 - z0) * 0.45) if self.detail == 0 else 0.0
        contours = [direct(poly, True)] + [direct(t, False) for t in trous]
        dec = self.alea.uniform(0, 3, 2)
        cosl = math.cos(math.radians(seuil))

        def envoyer(p, n, uv):
            self.poser(np.asarray(p, float) @ r3.T + c0, np.asarray(n, float) @ r3.T, uv)
        for z, s, nom in ((z1, 1, "haut"), (z0, -1, "bas")):
            if nom in sans:
                continue
            boucles = [rentre(q, b) if b else q for q in contours]
            if len(boucles) == 1 and len(boucles[0]) <= 4:
                q = boucles[0] if s > 0 else boucles[0][::-1]
                envoyer([np.column_stack([q, np.full(len(q), z)])], [np.tile((0, 0, s), (len(q), 1))], [q + dec])
                continue
            pts = np.vstack(boucles)
            tri = tessellate_polygon([[Vector((x, y, 0)) for x, y in q] for q in boucles])
            t = np.array([tuple(face) for face in tri], int)
            if not len(t):
                continue
            q = pts[t]
            aire = (q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 2, 0] - q[:, 0, 0]) * (q[:, 1, 1] - q[:, 0, 1])
            q = q[np.abs(aire) > 1e-10]
            aire = aire[np.abs(aire) > 1e-10]
            q[aire * s < 0] = q[aire * s < 0][:, ::-1]
            envoyer(np.concatenate([q, np.full(q.shape[:2] + (1,), z)], 2), np.broadcast_to((0.0, 0.0, s), q.shape[:2] + (3,)), q + dec)
        if "cotes" in sans:
            return self
        for q in contours:
            k = len(q)
            su = np.roll(q, -1, axis=0)
            e = su - q
            le = np.linalg.norm(e, axis=1)
            ne = unitaire(np.stack([e[:, 1], -e[:, 0]], 1))
            pr, sv = np.roll(ne, 1, axis=0), np.roll(ne, -1, axis=0)
            na = np.where((np.sum(pr * ne, 1) > cosl)[:, None], unitaire(pr + ne), ne)
            nb = np.where((np.sum(sv * ne, 1) > cosl)[:, None], unitaire(sv + ne), ne)
            u = np.concatenate([[0], np.cumsum(le)])
            za, zb = min(z0, z1) + b, max(z0, z1) - b
            o = np.zeros((k, 1))
            P = np.stack([np.column_stack([q, o + za]), np.column_stack([su, o + za]), np.column_stack([su, o + zb]), np.column_stack([q, o + zb])], 1)
            N = np.stack([np.column_stack([na, o]), np.column_stack([nb, o]), np.column_stack([nb, o]), np.column_stack([na, o])], 1)
            UV = np.stack([np.column_stack([u[:-1], o + za]), np.column_stack([u[1:], o + za]), np.column_stack([u[1:], o + zb]), np.column_stack([u[:-1], o + zb])], 1)
            envoyer(P, N, UV)
            if b:
                qi, si = rentre(q, b), np.roll(rentre(q, b), -1, axis=0)
                for (zz, zi, s) in ((zb, max(z0, z1), 1), (za, min(z0, z1), -1)):
                    if ("haut" if s > 0 else "bas") in sans:
                        continue
                    P = np.stack([np.column_stack([q, o + zz]), np.column_stack([su, o + zz]), np.column_stack([si, o + zi]), np.column_stack([qi, o + zi])], 1)
                    up = np.tile((0.0, 0.0, s), (k, 1))
                    N = np.stack([np.column_stack([na, o]), np.column_stack([nb, o]), up, up], 1)
                    if s < 0:
                        P, N = P[:, ::-1], N[:, ::-1]
                    envoyer(P, N, UV if s > 0 else UV[:, ::-1])
        return self

    def nappe(self, fonction, nu, nv, epaisseur=0.0, recto_verso=False, uv_m=None, teinte=None):
        """Surface paramétrée : fonction(u, v) -> (x, y, z) sur [0, 1]², tableaux numpy. Endroit : côté du/dx ^ dv/dx.
        Avec une épaisseur, le dessous et les bords sont fermés. `uv_m` : taille (largeur, hauteur) en mètres des UV."""
        if self.detail:
            nu, nv = max(1, int(nu / (1 + self.detail))), max(1, int(nv / (1 + self.detail)))
        u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij")

        def f(a, b):
            return np.stack(np.broadcast_arrays(*fonction(a, b)), -1).astype(float)
        p = f(u, v)
        e = 1e-4
        du = f(np.minimum(u + e, 1), v) - f(np.maximum(u - e, 0), v)
        dv = f(u, np.minimum(v + e, 1)) - f(u, np.maximum(v - e, 0))
        n = unitaire(np.cross(du, dv))
        mauvais = np.linalg.norm(np.cross(du, dv), axis=-1) < 1e-14
        if mauvais.any() and not mauvais.all():
            n[mauvais] = unitaire(n[~mauvais].mean(0))
        if uv_m is None:
            lu = np.linalg.norm(np.diff(p, axis=0), axis=-1).sum(0).max()
            lv = np.linalg.norm(np.diff(p, axis=1), axis=-1).sum(1).max()
            uv_m = (lu, lv)
        t = np.stack([u * uv_m[0], v * uv_m[1]], -1)

        def quads(a):
            return np.stack([a[:-1, :-1], a[1:, :-1], a[1:, 1:], a[:-1, 1:]], 2).reshape(-1, 4, a.shape[-1])
        tq = None
        if teinte is not None:
            c = np.asarray(teinte(u, v) if callable(teinte) else teinte, float)
            tq = quads(np.broadcast_to(c, p.shape)) if c.ndim == 3 else c
        P, N, T = quads(p), quads(n), quads(t)
        self.poser(P, N, T, teinte=tq)
        if recto_verso and not epaisseur and self.deux_faces:
            return self
        if epaisseur or recto_verso:
            q = p - n * (epaisseur or 0.004)
            Q = quads(q)
            self.poser(Q[:, ::-1], -N[:, ::-1], T[:, ::-1], teinte=None if tq is None or np.ndim(tq) < 2 else tq[:, ::-1])
        if epaisseur:
            for a, b, ta in ((p[:, 0], q[:, 0], t[:, 0]), (p[::-1, -1], q[::-1, -1], t[::-1, -1]), (p[-1, :], q[-1, :], t[-1, :]), (p[0, ::-1], q[0, ::-1], t[0, ::-1])):
                B = np.stack([b[:-1], b[1:], a[1:], a[:-1]], 1)
                nb = unitaire(np.cross(B[:, 1] - B[:, 0], B[:, 3] - B[:, 0]))[:, None].repeat(4, 1)
                tt = np.stack([ta[:-1], ta[1:], ta[1:] + epaisseur, ta[:-1] + epaisseur], 1)
                self.poser(B, nb, tt)
        return self

    def couverture(self, fonction, colonnes, rangs, epaisseur=0.05, leve=0.10, pointe=0.35, jeu=0.35, teintes=None, matiere_loin="tuile_rang"):
        """Toit en écailles sur une surface fonction(u, v) : u le long du faîte, v du faîte (0) vers l'égout (1), dehors = du ^ dv
        inversé si besoin. `leve` : hauteur du bord aval d'une écaille, `pointe` : arrondi du bord, `jeu` : irrégularité.
        `teintes` : liste de couleurs tirées au hasard. Au-delà du détail 0, des rangs continus, puis une simple surface."""
        def f(a, b):
            return np.stack(np.broadcast_arrays(*fonction(np.asarray(a, float), np.asarray(b, float))), -1).astype(float)

        def nrm(a, b):
            e = 1e-3
            du = f(np.clip(a + e, 0, 1), b) - f(np.clip(a - e, 0, 1), b)
            dv = f(a, np.clip(b + e, 0, 1)) - f(a, np.clip(b - e, 0, 1))
            n = np.cross(dv, du)
            return unitaire(np.where((n[..., 2:3] < 0), -n, n))
        teintes = [self._teinte] if teintes is None else [lineaire(c) for c in teintes]
        if self.detail >= 1:
            garde, t0 = self._mat, self._teinte
            self.matiere(matiere_loin, np.mean(teintes, 0))
            nu, nv = (max(2, colonnes // 5), max(3, rangs // 2)) if self.detail == 1 else (max(1, colonnes // 12), max(2, rangs // 5))
            u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij")
            p, n = f(u, v) + nrm(u, v) * leve * 0.6, nrm(u, v)
            lu, lv = np.linalg.norm(np.diff(p, axis=0), axis=-1).sum(0).max(), np.linalg.norm(np.diff(p, axis=1), axis=-1).sum(1).max()
            t = np.stack([u * lu, -v * lv], -1)
            q = lambda a: np.stack([a[:-1, :-1], a[:-1, 1:], a[1:, 1:], a[1:, :-1]], 2).reshape(-1, 4, a.shape[-1])
            P, N, T = q(p), q(n), q(t)
            geo = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
            inv = np.sum(geo * N[:, 0], 1) < 0
            P[inv], N[inv], T[inv] = P[inv][:, ::-1], N[inv][:, ::-1], T[inv][:, ::-1]
            self.poser(P, N, T)
            self._mat, self._teinte = garde, t0
            return self
        i, j = np.meshgrid(np.arange(colonnes + 1), np.arange(rangs), indexing="ij")
        i, j = i.ravel(), j.ravel()
        dec = (j & 1) * 0.5
        u0, u1 = np.clip((i - dec) / colonnes, 0, 1), np.clip((i + 1 - dec) / colonnes, 0, 1)
        ok = u1 - u0 > 0.2 / colonnes
        i, j, u0, u1 = i[ok], j[ok], u0[ok], u1[ok]
        k = len(i)
        hz = lambda a, b: self.alea.uniform(a, b, k)
        pas = 1 / rangs
        v0, v1 = np.maximum(0, j * pas - 0.35 * pas), np.minimum(1.0, (j + 1) * pas + hz(-0.10, 0.10) * jeu * pas)
        marge = 0.035 / colonnes * (u1 - u0 > 0.6 / colonnes)
        a, b = u0 + marge, u1 - marge
        plat = v1 - pointe * pas
        cotes = [(a, v0, 0.0), (b, v0, 0.0), (b, plat, 0.82), ((a * 0.18 + b * 0.82), v1 - 0.1 * pointe * pas, 0.97), ((a * 0.82 + b * 0.18), v1 - 0.1 * pointe * pas, 0.97), (a, plat, 0.82)]
        monte = leve * (1 + hz(-0.5, 0.9) * jeu)
        creux = [0, 0, 0.0, 0.22, 0.22, 0.0]
        P, T = [], []
        for (uu, vv, h), c in zip(cotes, creux):
            n = nrm(uu, vv)
            P.append(f(uu, vv) + n * (monte * h + epaisseur * (0.15 + c))[:, None])
            T.append(np.stack([uu, vv], -1))
        P, T = np.stack(P, 1), np.stack(T, 1)
        lu = np.linalg.norm(np.diff(f(np.linspace(0, 1, 9), np.full(9, 0.5)), axis=0), axis=1).sum()
        lv = np.linalg.norm(np.diff(f(np.full(9, 0.5), np.linspace(0, 1, 9)), axis=0), axis=1).sum()
        T = T * (lu, -lv) + self.alea.uniform(0, 4, (k, 1, 2))
        geo = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        inverse = np.sum(geo * nrm(a, v0), 1) < 0
        if inverse.mean() > 0.5:
            P, T = P[:, ::-1], T[:, ::-1]
            ordre = [5, 4, 3, 2, 1, 0]
        else:
            ordre = list(range(6))
        N = np.stack([_normale_lot(P)] * 6, 1)
        # Le bord se bombe un peu : la normale s'ouvre vers l'extérieur de l'écaille.
        c = P.mean(1, keepdims=True)
        N = unitaire(N + 0.28 * unitaire(P - c))
        choix = np.array(teintes)[self.alea.integers(0, len(teintes), k)] * self.alea.uniform(0.80, 1.12, (k, 1))
        col = np.repeat(choix[:, None], 6, 1)
        self.poser(P, N, T, teinte=col)
        # La tranche du bord aval.
        inv = {o: x for x, o in enumerate(ordre)}
        bords = [(2, 3), (3, 4), (4, 5)]
        for x, y in bords:
            A, B = P[:, inv[x]], P[:, inv[y]]
            nb = nrm(cotes[x][0], cotes[x][1])
            C, D = B - nb * (epaisseur + monte[:, None] * 0.75), A - nb * (epaisseur + monte[:, None] * 0.75)
            Q = np.stack([A, D, C, B], 1)
            nn = _normale_lot(Q)
            sortie = np.sum(nn * (A + B - 2 * c[:, 0]), 1) < 0
            Q[sortie] = Q[sortie][:, ::-1]
            nn = np.stack([_normale_lot(Q)] * 4, 1)
            self.poser(Q, nn, np.stack([T[:, inv[x]], T[:, inv[x]] + epaisseur, T[:, inv[y]] + epaisseur, T[:, inv[y]]], 1), teinte=np.repeat(choix[:, None] * 0.72, 4, 1))
        return self

    def polygone(self, points, uv=None):
        """Une face plane quelconque, sens direct vu de dehors."""
        p = np.asarray(points, float)
        n = _normale_polygone(p)
        if uv is None:
            a = unitaire(p[1] - p[0])
            b = np.cross(n, a)
            uv = np.stack([(p - p[0]) @ a, (p - p[0]) @ b], 1)
        self.poser(p[None], np.broadcast_to(n, p.shape)[None], np.asarray(uv, float)[None])
        return self

    def carton(self, centre, largeur, hauteur, uv, base=None, recto_verso=False):
        """Un rectangle qui montre une case d'atlas : uv = (u0, v0, u1, v1), de 0 à 1, v vers le haut. Il regarde -y par défaut."""
        r = np.eye(3) if base is None else _direct(base)
        w, h = largeur / 2, hauteur / 2
        p = np.array([(-w, 0, -h), (w, 0, -h), (w, 0, h), (-w, 0, h)]) @ r.T + np.asarray(centre, float)
        t = np.array([(uv[0], uv[1]), (uv[2], uv[1]), (uv[2], uv[3]), (uv[0], uv[3])])
        n = np.tile(np.array([0, -1, 0]) @ r.T, (4, 1))
        self.poser(p[None], n[None], t[None], uv_brut=True)
        if recto_verso and not self.deux_faces:
            self.poser(p[None, ::-1] - n[None] * 0.004, -n[None], t[None, ::-1], uv_brut=True)
        return self

    # ------------------------------------------------------------------ collisions
    def volume(self, centre, taille, tour=0.0):
        """Boîte de collision (UCX), dans le repère courant."""
        h = np.asarray(taille, float) / 2
        q = np.array([(sx, sy, sz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]) * h
        q = q @ rotation("z", math.radians(tour)).T + np.asarray(centre, float)
        self.volumes.append(self._appliquer(q, None)[0])

    def volume_convexe(self, points):
        self.volumes.append(self._appliquer(np.asarray(points, float), None)[0])

    # ------------------------------------------------------------------ assemblage
    def ajouter(self, autre: "Forge"):
        """Recopie une autre forge dans le repère courant : maillage, prises et collisions."""
        ici = self._mat
        for p, n, uv, c, m in autre.lots:
            nom = autre.noms[m]
            if nom not in self.noms:
                self.noms.append(nom)
            q, nn, retourne = self._appliquer(p, n)
            if retourne:
                q, nn, uv, c = q[:, ::-1], nn[:, ::-1], uv[:, ::-1], c[:, ::-1]
            self.lots.append((q, nn, uv, c, self.noms.index(nom)))
        self._mat = ici
        for nom, p in autre.prises.items():
            self.prises.setdefault(nom, self.point(p))
        for v in autre.volumes:
            self.volumes.append(self._appliquer(v, None)[0])
        return self

    def triangles(self) -> int:
        return sum(len(p) * (p.shape[1] - 2) for p, *_ in self.lots)

    def boite_englobante(self):
        p = np.concatenate([l[0].reshape(-1, 3) for l in self.lots])
        return p.min(0), p.max(0)

    def tableaux(self):
        """Maillage soudé : sommets, tailles des faces, index, normales, UV, couleurs, matière par face."""
        P = np.concatenate([l[0].reshape(-1, 3) for l in self.lots])
        N = np.concatenate([l[1].reshape(-1, 3) for l in self.lots])
        U = np.concatenate([l[2].reshape(-1, 2) for l in self.lots])
        C = np.concatenate([l[3].reshape(-1, 4) for l in self.lots])
        K = np.concatenate([np.full(len(l[0]), l[0].shape[1], np.int32) for l in self.lots])
        M = np.concatenate([np.full(len(l[0]), l[4], np.int32) for l in self.lots])
        cle = np.round(P * 5000).astype(np.int64)
        _, premier, idx = np.unique(cle, axis=0, return_index=True, return_inverse=True)
        idx = idx.reshape(-1).astype(np.int32)
        # Deux coins d'une même face soudés au même sommet figent ou font tomber `normals_split_custom_set` :
        # on retire le coin en double, et la face s'il en reste moins de trois.
        face = np.repeat(np.arange(len(K)), K)
        _, garde = np.unique(np.stack([face, idx], 1), axis=0, return_index=True)
        if len(garde) < len(idx):
            garde = np.sort(garde)
            taille = np.bincount(face[garde], minlength=len(K))
            garde = garde[taille[face[garde]] >= 3]
            idx, N, U, C = idx[garde], N[garde], U[garde], C[garde]
            K, M = taille[taille >= 3].astype(np.int32), M[taille >= 3]
        return P[premier], K, idx, unitaire(N), U, C, M

    def objet(self, lier=True):
        """Crée l'objet Blender, avec ses matières, ses UV, ses couleurs et ses normales."""
        import bpy
        from .matieres import materiau
        V, K, I, N, U, C, M = self.tableaux()
        me = bpy.data.meshes.new(self.nom)
        me.vertices.add(len(V))
        me.vertices.foreach_set("co", V.astype(np.float32).ravel())
        me.loops.add(len(I))
        me.loops.foreach_set("vertex_index", I)
        me.polygons.add(len(K))
        me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(K)[:-1]]).astype(np.int32))
        me.polygons.foreach_set("material_index", M)
        me.polygons.foreach_set("use_smooth", np.ones(len(K), bool))
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", U.astype(np.float32).ravel())
        me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        me.update(calc_edges=True)
        # Une face réduite à une arête perturbe les normales : validate() la retire, on repose donc les couleurs après.
        me.color_attributes["Col"].data.foreach_set("color", _vers_srvb(C).astype(np.float32).ravel())
        me.normals_split_custom_set(N.astype(np.float32))
        for nom in self.noms:
            me.materials.append(materiau(nom))
        ob = bpy.data.objects.new(self.nom, me)
        if lier:
            bpy.context.scene.collection.objects.link(ob)
        return ob


def _normale_lot(p: np.ndarray) -> np.ndarray:
    q = np.roll(p, -1, axis=1)
    return unitaire(np.stack([np.sum((p[..., 1] - q[..., 1]) * (p[..., 2] + q[..., 2]), 1),
                              np.sum((p[..., 2] - q[..., 2]) * (p[..., 0] + q[..., 0]), 1),
                              np.sum((p[..., 0] - q[..., 0]) * (p[..., 1] + q[..., 1]), 1)], 1))


def _vers_srvb(c: np.ndarray) -> np.ndarray:
    """foreach_set('color') attend du linéaire sur un attribut BYTE_COLOR : Blender code lui-même en sRVB."""
    return np.clip(c, 0, 1)
