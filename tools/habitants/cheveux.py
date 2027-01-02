"""Cheveux, barbes et sourcils : des centaines de mèches plates qui poussent sur la peau.

Chaque mèche part d'un point du cuir chevelu, suit une direction de coiffage, pèse, et reste à distance de
la tête grâce au champ de distance. Elle porte un morceau de l'atlas `atlas()`, dessiné cheveu par cheveu.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
from scipy.ndimage import gaussian_filter1d

from .champ import Champ, normales, triangles
from .corps import NB_CORPS
from .squelette import unitaire

# colonnes de l'atlas : (u0, u1) ; les mèches occupent v de 0 (racine) à V_MECHES (pointe)
COLONNES = {"dense": [(0, 3), (3, 6), (6, 9)], "fine": [(9, 11), (11, 13)], "onde": [(13, 15)], "frise": [(15, 17)], "crepu": [(17, 20)], "barbe": [(20, 22)], "poil": [(22, 23)], "lisiere": [(23, 24)]}
NB_COL = 24
V_MECHES = 0.875                                               # le bas de l'atlas garde les cils
BOUCLES = 7                                                    # cases carrées de la colonne des cheveux crépus
PENCHE = 1.6                                                   # pente du cheveu quand B vaut 1 : la matière d'Unreal porte le même nombre
CILS = {"fournis": (0, 1), "clairs": (2, 3)}                   # dans cette bande, quatre cases : cils du haut puis du bas


@dataclass
class Meches:
    """Cartes de cheveux : maillage, place dans l'atlas, normales de volume, nuance par mèche."""
    x: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    f: np.ndarray = field(default_factory=lambda: np.zeros((0, 4), np.int64))
    uv: np.ndarray = field(default_factory=lambda: np.zeros((0, 2)))
    n: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    nuance: np.ndarray = field(default_factory=lambda: np.zeros(0))
    bout: np.ndarray = field(default_factory=lambda: np.zeros(0))       # 0 à la racine, 1 à la pointe
    saute: np.ndarray | None = None                                     # de combien avancer pour trouver le prochain rang utile ; 0 : ce rang l'est

    jour: np.ndarray | None = None                                      # part de ciel déjà connue ; NaN : à mesurer

    def __post_init__(self):
        if self.saute is None:
            self.saute = np.zeros(len(self.x), np.int64)
        if self.jour is None:
            self.jour = np.full(len(self.x), np.nan)

    def __add__(self, o: "Meches") -> "Meches":
        return Meches(np.concatenate([self.x, o.x]), np.concatenate([self.f, o.f + len(self.x)]), np.concatenate([self.uv, o.uv]),
                      np.concatenate([self.n, o.n]), np.concatenate([self.nuance, o.nuance]), np.concatenate([self.bout, o.bout]), np.concatenate([self.saute, o.saute]), np.concatenate([self.jour, o.jour]))

    def garde(self, lesquels) -> "Meches":
        """Ne garde que certaines facettes ; un rang qui devient le premier d'un reste de mèche redevient utile."""
        f, s = self.f[lesquels], self.saute.copy()
        s[np.setdiff1d(f[:, :2], f[:, 2:])] = 0
        return replace(self, f=f, saute=s)

    def utiles(self) -> np.ndarray:
        """Facettes sans les rangs qui ne dessinent rien : une mèche presque droite n'en a pas besoin de neuf."""
        f = self.f[self.saute[self.f[:, 0]] == 0].copy()
        f[:, 2:] += self.saute[f[:, 2:]]
        return f


def _sauts(q, tol=0.05) -> np.ndarray:
    """q (m, k, d) : trajets. Rend (m, k), la distance de chaque rang au prochain rang utile ; passer par les seuls rangs utiles s'écarte de moins de `tol`."""
    m, k = q.shape[:2]
    j = np.arange(k)
    s = np.concatenate([np.zeros((m, 1)), np.cumsum(np.linalg.norm(np.diff(q[..., :3], axis=1), axis=2), axis=1)], 1)
    utile = np.zeros((m, k), bool)
    utile[:, [0, -1]] = True
    for _ in range(k - 2):
        a = np.maximum.accumulate(np.where(utile, j, 0), 1)
        b = np.minimum.accumulate(np.where(utile, j, k - 1)[:, ::-1], 1)[:, ::-1]
        sa, sb = np.take_along_axis(s, a, 1), np.take_along_axis(s, b, 1)
        u = ((s - sa) / np.maximum(sb - sa, 1e-9))[..., None]
        e = np.linalg.norm(np.take_along_axis(q, a[..., None], 1) * (1 - u) + np.take_along_axis(q, b[..., None], 1) * u - q, axis=2)
        e[utile] = 0
        pire = e.argmax(1)
        ici = np.flatnonzero(e[np.arange(m), pire] > tol)
        if not len(ici):
            break
        utile[ici, pire[ici]] = True
    return np.minimum.accumulate(np.where(utile, j, k - 1)[:, ::-1], 1)[:, ::-1] - j


# ---- l'atlas --------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Sorte:
    """Comment se dessine une sorte de mèche. Les cheveux y vont par petites touffes : à deux mètres, c'est elles qu'on voit."""
    touffes: int                    # touffes dans la largeur de la mèche
    par_touffe: int                 # cheveux dans chacune
    epais: float                    # épaisseur d'un cheveu, en points à 2048
    tenue: float                    # plus courte touffe, en part de la longueur
    pied: float                     # racines échelonnées sur cette part de la longueur
    serre: tuple = (0.25, 0.75)     # de combien une touffe se resserre vers sa pointe
    folles: float = 0.05            # part de cheveux qui s'échappent
    onde: float = 0.0               # creux des vagues, en part de la largeur
    tours: tuple = (3.2, 3.2)       # nombre de vagues sur la longueur
    accord: float = 1.0             # 1 : les cheveux d'une touffe ondulent ensemble ; 0 : chacun pour soi
    libres: float = 0.0             # longueur de poils semés partout dans la mèche, sans ligne de racines


SORTES = {
    "dense": Sorte(15, 17, 2.2, 0.50, 0.10, (0.10, 0.62)),
    "fine": Sorte(8, 8, 2.0, 0.50, 0.16, (0.30, 0.85), 0.10),
    "onde": Sorte(11, 12, 2.3, 0.72, 0.09, (0.15, 0.60), 0.05, 0.13),
    "frise": Sorte(7, 11, 2.4, 0.55, 0.03, (-0.10, 0.30), 0.10, 0.15, (7.0, 10.0), 0.75),
    "barbe": Sorte(19, 3, 1.9, 0.50, 0.18, (-0.15, 0.40), 0.16, 0.035, (0.6, 1.5), 0.25),
    "poil": Sorte(13, 1, 2.9, 0.25, 0.25, (0.0, 0.0), 0.0),
    "lisiere": Sorte(11, 1, 2.5, 0.50, 0.0, (0.0, 0.0), 0.0, libres=0.42),
}


def _brins(s: Sorte, g, t):
    """Les cheveux d'une mèche, du plus enfoui au plus haut : (place en travers le long de `t`, départ, fin, épaisseur, relief, nuance)."""
    K = s.touffes
    c0 = (np.arange(K) + 0.5 + g.uniform(-0.34, 0.34, K)) / K
    c0 = 0.5 + (c0 - 0.5) * (1 - 1.7 * s.onde)                  # la vague garde sa place dans la mèche
    bord = np.abs(2 * c0 - 1)                                   # au bord de la mèche, des touffes plus maigres et plus courtes : pas de tranche nette
    large = 0.62 / K * g.uniform(0.75, 1.45, K)
    etage, ton = g.permutation(K) / max(K - 1, 1), g.beta(1.3, 1.3, K)
    fin = np.clip(s.tenue + (1 - s.tenue) * g.power(1.5, K) * (1 - 0.35 * bord ** 2), 0, 1)
    derive, serre = g.normal(0, 0.030, K) - 0.06 * (c0 - 0.5), g.uniform(*s.serre, K)
    tours, phase = g.uniform(*s.tours, K), g.normal(0, 0.10 if s.tours[0] == s.tours[1] else 1.0, K)
    r = []
    for j in range(K):
        n = max(1, int(round(s.par_touffe * (1 - 0.45 * bord[j] ** 2) * g.uniform(0.75, 1.25))))
        for _ in range(n):
            e = np.clip(g.normal(0, 0.5), -1.2, 1.2)
            folle = g.random() < s.folles
            u = c0[j] + derive[j] * t ** 1.4 + e * large[j] * (1 - serre[j] * t ** 1.2) + g.normal(0, 0.010) * t ** 2
            if folle:
                u = u + g.normal(0, 0.11) * t ** g.uniform(1.2, 2.4)
            if s.onde:
                q = tours[j] + (1 - s.accord) * g.normal(0, 0.8)
                p = phase[j] + (1 - s.accord) * g.random()
                u = u + s.onde * g.uniform(0.8, 1.2) * (np.sin(2 * np.pi * (t * q + p)) - (np.sin(2 * np.pi * p) if s.tours[0] < 3 else 0)) * np.clip(t * 4, 0, 1)
            pied = s.pied * (g.power(1.6) if g.random() > 0.12 else 0.35 * g.random())
            bout = fin[j] * (1 - 0.34 * g.random() ** 1.6) if not folle else min(1.0, fin[j] * g.uniform(0.7, 1.15))
            if s.libres:
                pied = g.uniform(0, 1 - s.libres)
                bout = pied + s.libres * g.uniform(0.6, 1.0)
            haut = 0.72 * etage[j] + 0.28 * (1 - min(abs(e), 1.0))      # une touffe est ronde : ses bords passent sous sa voisine
            r.append((u, pied, max(bout, pied + 0.08), s.epais * g.uniform(0.6, 1.15) * (0.7 if folle else 1.0), haut, 0.66 * ton[j] + 0.34 * g.random()))
    return sorted(r, key=lambda x: x[4])


def atlas(taille=2048, graine=11) -> np.ndarray:
    """Image (taille, taille, 4) : R relief, G nuance, B pente du cheveu dans la mèche (0,5 = droit, `PENCHE` au bout de l'échelle), A couverture. Tracée à la main, sans source extérieure."""
    import cv2
    s = 2 if taille >= 2048 else 3
    H, W = int(taille * V_MECHES) * s, taille * s
    img = np.zeros((H, W, 3), np.float32)
    al = np.zeros((H, W), np.float32)
    g = np.random.default_rng(graine)
    px = taille / 2048
    t = np.linspace(0, 1, 97)
    for genre, cols in COLONNES.items():
        for c0, c1 in cols if genre in SORTES else ():
            x0, l = c0 / NB_COL * W + 3 * s, (c1 - c0) / NB_COL * W - 6 * s
            for u, pied, fin, ep, haut, ton in _brins(SORTES[genre], g, t):
                z = 2 * u - 1                                   # un cheveu qui sort de la mèche se recourbe ; coupé net, il y traçait une ligne droite
                z = np.where(np.abs(z) > 0.8, np.sign(z) * (0.8 + 0.2 * np.tanh((np.abs(z) - 0.8) / 0.2)), z)
                x, y = (0.5 + 0.5 * z) * l, (pied + t * (fin - pied)) * (H - 4 * s)
                penche = np.clip(np.gradient(x) / np.gradient(y) * 2.5 + g.normal(0, 0.10), -1, 1) * 0.5 / PENCHE
                q = np.round(np.column_stack([x0 + x, y]) * 16).astype(np.int32)
                e = ep * px * s
                for a in range(0, 96, 8):                       # la racine naît fine, la pointe s'affine ; le penchant suit le tracé
                    f = np.interp(a / 88, [0, 0.10, 0.55, 1], [0.6, 1.0, 0.95, 0.40])
                    k = q[a:a + 9]
                    cv2.polylines(img, [k], False, (0.25 + 0.75 * haut, ton, 0.5 + 0.5 * float(penche[a:a + 9].mean())), max(1, int(round(e * f))), cv2.LINE_AA, 4)
                    cv2.polylines(al, [k], False, 1.0, max(1, int(round(e * f))), cv2.LINE_AA, 4)
    _dessine_boucles(img, al, g, s, px)
    h = int(taille * V_MECHES)
    img = cv2.resize(img, (taille, h), interpolation=cv2.INTER_AREA)
    al = cv2.resize(al, (taille, h), interpolation=cv2.INTER_AREA)
    img /= np.maximum(al, 0.06)[..., None]
    r = np.zeros((taille, taille, 4), np.float32)
    r[:h, :, :3] = np.clip(img, 0, 1)
    r[:h, :, 3] = np.clip(al, 0, 1)
    # la couleur déborde sous les trous, sinon les bords des mèches noircissent au loin
    plein = (r[:h, :, 3] > 0.25).astype(np.float32)
    num, den = r[:h, :, :3] * plein[..., None], plein.copy()
    for k in (2, 5, 12, 30, 60):
        m = den < 0.05
        a, b = cv2.GaussianBlur(num, (0, 0), k), cv2.GaussianBlur(den, (0, 0), k)
        num[m], den[m] = a[m], b[m]
    r[:h, :, :3] = np.clip(num / np.maximum(den, 1e-4)[..., None], 0, 1)
    r[h:] = _dessine_cils(taille, taille - h)
    return r


def _dessine_boucles(img, al, g, s, px):
    """Les cheveux crépus : sept cases, chacune une poignée de petites boucles serrées, aux bords ajourés.

    Une boucle est une hélice vue de biais, au rayon et au pas changeants ; ce qui passe devant est clair et cache ce qui passe derrière."""
    import cv2
    H, W = al.shape
    c0, c1 = COLONNES["crepu"][0]
    x0, l = c0 / NB_COL * W + 3 * s, (c1 - c0) / NB_COL * W - 6 * s
    vague = lambda n, pas, a: a * np.interp(np.arange(n), np.arange(0, n + pas, pas), g.normal(size=len(np.arange(0, n + pas, pas))))
    for case in range(BOUCLES):
        traits, y0, nb = [], case / BOUCLES * H + 3 * s, 44
        for j in range(nb):
            couche = j / (nb - 1)                               # les premières sont au fond de la poignée
            a, ecarte = g.uniform(0, 2 * np.pi), min(0.17 * np.sqrt(-2 * np.log(1 - 0.97 * g.random())), 0.42)
            o = np.array([0.5, 0.5]) + ecarte * np.array([np.cos(a), np.sin(a)])
            long_, rho = g.uniform(0.20, 0.42), g.uniform(0.030, 0.062)
            pas, k_ = rho * g.uniform(0.9, 1.7), g.uniform(0.35, 0.85)
            tours = long_ / pas
            n = int(tours * 20) + 8
            q = np.linspace(0, 1, n)
            th = g.uniform(0, 2 * np.pi) + g.uniform(-1.6, 1.6) * (q - 0.5) + vague(n, 26, 0.35)
            d = np.column_stack([np.cos(th), np.sin(th)])
            axe = o + np.concatenate([[[0, 0]], np.cumsum(d[:-1] * long_ / n, axis=0)]) - d.mean(0) * long_ / 2
            nr = np.column_stack([-d[:, 1], d[:, 0]])
            ph, ton = 2 * np.pi * tours * q + g.uniform(0, 6.3) + vague(n, 17, 0.5), g.beta(1.4, 1.4)
            serre = np.interp(q, [0, 0.15, 0.75, 1], [0.6, 1, 0.95, 0.35]) * (1 + vague(n, 22, 0.20))
            for b in range(8):                                  # les cheveux d'une même boucle se suivent sans se coller
                e = g.normal(0, 0.55)
                folle = g.random() < 0.25
                r_ = rho * serre * (1 + 0.16 * g.normal()) * (1 + vague(n, 15, 0.10 + 0.14 * folle))
                dec = 0.85 * e + vague(n, 30, 0.12 + 0.35 * folle)
                x = axe + (r_ * np.cos(ph + dec))[:, None] * nr + (k_ * r_ * np.sin(ph + dec))[:, None] * d + e * 0.16 * rho * nr
                z = np.sin(ph + dec) * np.sqrt(1 - k_ ** 2)
                i0, i1 = int(n * 0.20 * g.random()), n - int(n * 0.35 * g.random())
                ep, t_ = 1.5 * g.uniform(0.6, 1.2), 0.55 * ton + 0.45 * g.random()
                for i in range(i0, i1 - 1, 3):
                    m = x[i:min(i + 4, i1)]
                    if len(m) < 2:
                        continue
                    dx, dy = m[-1] - m[0]
                    pente = np.clip(dx / (dy if abs(dy) > 1e-6 else 1e-6) / PENCHE, -1, 1)
                    zz = float(z[i:i + 4].mean())
                    traits.append((1.5 * couche + 0.45 * zz, m, ep, 0.02 + 0.50 * couche + 0.48 * (0.5 + 0.5 * zz), t_, pente))
        for _, m, ep, haut, ton, pente in sorted(traits, key=lambda k: k[0]):
            m = np.clip(m, 0.004, 0.996)
            q = np.round(np.column_stack([x0 + m[:, 0] * l, y0 + m[:, 1] * (H / BOUCLES - 6 * s)]) * 16).astype(np.int32)
            e = max(1, int(round(ep * px * s)))
            cv2.polylines(img, [q], False, (0.06 + 0.94 * min(haut, 1.0), ton, 0.5 + 0.5 * pente), e, cv2.LINE_AA, 4)
            cv2.polylines(al, [q], False, 1.0, e, cv2.LINE_AA, 4)


def _dessine_cils(taille, h, graine=23) -> np.ndarray:
    """Les cils, tracés un à un et droits : la paupière en haut de la bande, les pointes en bas. Fournis, puis clairsemés."""
    import cv2
    s, W = 4, taille // 4
    g = np.random.default_rng(graine)
    r = np.zeros((h, taille, 4), np.float32)
    r[..., :3] = (0.3, 0.5, 0.5)
    for sorte, nombres in (("fournis", (86, 50)), ("clairs", (52, 30))):
        for case, nb, haut in zip(CILS[sorte], nombres, (True, False)):
            al = np.zeros((h * s, W * s), np.float32)
            u = (np.arange(nb) + g.uniform(0.15, 0.85, nb)) / nb
            grappes = np.sort(g.uniform(0, 1, nb // 3))         # les cils se rejoignent par deux ou trois
            for x in u:
                l = np.interp(x, [0, 0.15, 0.5, 0.85, 1], [0.34, 0.58, 0.82, 0.96, 0.80] if haut else [0.30, 0.50, 0.72, 0.84, 0.70]) * g.uniform(0.62, 1.02)
                but = grappes[np.argmin(np.abs(grappes - x))]
                bout = x + (but - x) * g.uniform(0.2, 0.8) + g.normal(0, 0.004)
                t = np.linspace(0, 1, 15)
                px = np.column_stack([(0.03 + 0.94 * (x + (bout - x) * t ** 1.5)) * W * s, (0.012 + l * 0.95 * t) * h * s])
                ep = (2.5 if haut else 2.0) * s * taille / 2048 * g.uniform(0.8, 1.15)
                for k in range(14):
                    cv2.line(al, *(tuple(np.round(px[j] * 16).astype(int).tolist()) for j in (k, k + 1)), 1.0, max(1, int(round(ep * (1 - 0.72 * (k / 13) ** 1.3)))), cv2.LINE_AA, 4)
            r[:, case * W:(case + 1) * W, 3] = np.clip(cv2.resize(al, (W, h), interpolation=cv2.INTER_AREA), 0, 1)
    return r


# ---- où pousse le poil -----------------------------------------------------------------------------------
@dataclass
class Visage:
    """Repères et zones de pousse, sur la topologie commune à tous les corps."""
    centre: np.ndarray
    oeil: np.ndarray                # milieu de l'œil gauche
    bouche: np.ndarray              # coin gauche de la bouche
    nez: np.ndarray                 # base du nez, au milieu
    menton: np.ndarray
    crane: np.ndarray               # densité des cheveux par sommet
    barbe: np.ndarray
    moustache: np.ndarray


def reperes_visage(corps) -> Visage:
    """`corps` : un `Corps` quelconque, dans sa pose d'origine (la tête y est droite)."""
    v = corps.v[:NB_CORPS]
    b = corps.base
    cible = lambda nom: b.cible(f"expression/units/caucasian/{nom}")
    pris = lambda nom, q: (lambda i, d: i[np.linalg.norm(d, axis=1) > q * np.linalg.norm(d, axis=1).max()])(*cible(nom))
    paup = pris("eye-left-closure", 0.5)
    paup = paup[(paup < NB_CORPS)]
    oeil = v[paup].mean(0)
    coin = pris("mouth-corner-puller", 0.92)
    coin = coin[(coin < NB_CORPS)]
    coin = coin[v[coin, 0] > 0]
    bouche = v[coin].mean(0)
    tete = v[:, 2] > corps.os["head"][0][2] - 11
    h = v[:, 2].max()
    mil = tete & (np.abs(v[:, 0]) < 0.6) & (v[:, 1] < oeil[1] + 2.5)
    zm = bouche[2]
    nez_z = zm + 0.36 * (oeil[2] - zm)
    nez = np.array([0, v[mil & (np.abs(v[:, 2] - nez_z) < 0.6)][:, 1].min(), nez_z])
    bas = v[mil & (v[:, 2] < zm - 1.2) & (v[:, 2] > zm - 6.5)]
    bas = bas[bas[:, 1] < bas[:, 1].min() + 1.6]                # le profil avant que le cou ne recule
    menton = bas[np.argmin(bas[:, 2])]
    ech = (h - menton[2]) / 22.0                                # 1 pour un adulte
    zc = oeil[2] + 0.3
    bande = tete & (np.abs(v[:, 2] - zc) < 1.5)
    c = np.array([0, 0.5 * (v[bande][:, 1].min() + v[bande][:, 1].max()), zc])
    # cheveux : bord défini par l'angle depuis le sommet, selon l'azimut (0 devant, 180 derrière)
    d = v - c
    ph = np.degrees(np.arctan2(np.abs(d[:, 0]), -d[:, 1]))
    el = np.degrees(np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1])))   # élévation
    bord = np.interp(ph, [0, 22, 40, 55, 66, 74, 84, 96, 106, 122, 145, 180], [47, 46, 43, 36, 14, -6, -8, 12, 4, -28, -44, -48])
    crane = np.clip((el - bord) / 5.0 + 0.5, 0, 1) * tete
    # oreilles exclues : loin du crâne sur le côté
    r = np.hypot(d[:, 0] / 7.6, d[:, 1] / 9.9) / ech
    oreille = (np.abs(ph - 97) < 20) & (el < 16) & (el > -40) & (r > 1.04)
    crane *= ~oreille
    # barbe : sous une ligne qui va du favori au coin de la bouche
    x = np.abs(v[:, 0])
    k = lambda a: a * ech
    ligne = np.interp(ph, [0, 20, 34, 52, 66, 78], [nez[2] - k(0.2), nez[2] - k(0.2), zm + k(0.9), zm + k(2.2), oeil[2] - k(1.8), oeil[2] - k(0.2)])
    dessous = np.interp(ph, [0, 30, 60, 84], [menton[2] - k(2.6), menton[2] - k(2.2), menton[2] + k(0.4), zm - k(0.5)])
    barbe = tete & (ph < 84) & (v[:, 2] < ligne) & (v[:, 2] > dessous) & ~oreille
    levres = (np.abs(v[:, 2] - zm) < k(1.05) * np.sqrt(np.clip(1 - (x / (bouche[0] + k(0.4))) ** 2, 0, 1))) & (x < bouche[0] + k(0.4))
    barbe = barbe & ~levres & (v[:, 1] < c[1] + 1.0)
    mou = barbe & (v[:, 2] > zm) & (x < bouche[0] + k(0.9))
    soul = barbe & ~mou
    return Visage(c, oeil, bouche, nez, menton, crane.astype(float), soul.astype(float), mou.astype(float))


def lisiere(t, densite, tours=5):
    """1 au bord de la zone de pousse, 0 au cœur."""
    return np.clip((1 - _lisse(t, len(densite), densite, tours)) * 2.2, 0, 1)


def _lisse(t, n, x, tours=2):
    a = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    a = np.concatenate([a, a[:, ::-1]])
    for _ in range(tours):
        s, c = np.zeros(n), np.zeros(n)
        np.add.at(s, a[:, 0], x[a[:, 1]]); np.add.at(c, a[:, 0], 1)
        x = 0.5 * x + 0.5 * s / np.maximum(c, 1)
    return x


def racines(v, t, densite, nombre, graine=1, tirages=14, lis=None):
    """Points bien espacés sur la peau : (positions, normales, valeur de `lis` au point, 0 par défaut)."""
    g = np.random.default_rng(graine)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    w = densite[t].mean(1)
    aire = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1) * np.where(w > 0.35, w, 0)
    if aire.sum() <= 0:
        raise ValueError("aucune peau où faire pousser")
    n = normales(v, t)
    m = nombre * tirages
    k = g.choice(len(t), m, p=aire / aire.sum())
    r1, r2 = np.sqrt(g.random(m)), g.random(m)
    l = np.column_stack([1 - r1, r1 * (1 - r2), r1 * r2])
    p = (v[t[k]] * l[..., None]).sum(1)
    q = unitaire((n[t[k]] * l[..., None]).sum(1))
    # élimination : chaque nouveau point est le plus éloigné des précédents parmi quelques candidats
    garde = [0]
    dist = np.linalg.norm(p - p[0], axis=1)
    for _ in range(nombre - 1):
        i = int(np.argmax(dist))
        garde.append(i)
        dist = np.minimum(dist, np.linalg.norm(p - p[i], axis=1))
    b_ = np.zeros(len(garde)) if lis is None else (lis[t[k[garde]]] * l[garde]).sum(1)
    return p[garde], q[garde], b_


# ---- la pousse -------------------------------------------------------------------------------------------
def pousse(p, n, champ: Champ, direction, longueur, segments, ecart, raideur=0.6, poids=0.0, bruit=0.12, graine=3, colle=0.0, onde=(0.0, 1.0), disperse=0.4, serre=0.0, souple=0.0, leve=0.55):
    """Trajets (m, segments + 1, 3). `direction(p, n, s)` : coiffage voulu ; `ecart(s)` : distance à la peau ; `colle` : retour vers la peau.

    `serre` : de 0 à 1, des pas plus courts à la racine, là où le crâne tourne ; `souple` : arrondit les coudes du trajet ;
    `leve` : de combien la racine se dresse, un nombre ou un par poil."""
    g = np.random.default_rng(graine)
    m = len(p)
    L = np.broadcast_to(np.asarray(longueur, float), (m,))
    w = np.linspace(1 - serre, 1 + serre, segments)
    w = w / w.sum()
    fait = np.concatenate([[0.0], np.cumsum(w)])
    ecs = np.broadcast_to(np.asarray(g.uniform(1 - disperse, 1 + disperse, m)), (m,))
    d = unitaire(direction(p, n, 0.0) + np.broadcast_to(np.asarray(leve, float), (m,))[:, None] * n)
    q = p - 0.12 * n
    tr = [q.copy()]
    derive = g.normal(0, bruit, (m, 3))
    for i in range(1, segments + 1):
        s, pas = fait[i], (L * w[i - 1])[:, None]
        nn = champ.pente(q + 0.01)
        but = direction(q, nn, s)
        but = but - np.minimum((but * nn).sum(1, keepdims=True), 0) * nn
        d = unitaire(d * (1 - raideur) + raideur * unitaire(but + derive + g.normal(0, bruit * 0.5, (m, 3))) + np.array([0, 0, -1.0]) * poids * s)
        q = q + d * pas
        e = champ.lit(q)
        e = np.where(e > 100, 9.0, e)
        nn = champ.pente(q)
        voulu = ecart(s) * ecs
        q = q + nn * np.maximum(voulu - e, 0)[:, None] - nn * (colle * np.clip(e - voulu, 0, 1.0))[:, None]
        d = unitaire(q - tr[-1])
        tr.append(q.copy())
    tr = np.stack(tr, 1)
    if souple:
        d = gaussian_filter1d(tr, souple, axis=1, mode="nearest") - tr
        tr = tr + d * np.clip(np.arange(segments + 1) / 2.0, 0, 1)[None, :, None]
        plat = tr[:, 2:].reshape(-1, 3)
        e = champ.lit(plat)
        tr[:, 2:] = (plat + champ.pente(plat) * np.clip(0.15 - e, 0, 1.0)[:, None]).reshape(m, -1, 3)
    if onde[0]:
        s = fait
        ph = g.uniform(0, 2 * np.pi, m)
        lat = unitaire(np.cross(tr[:, -1] - tr[:, 0], n))
        tr += (onde[0] * np.sin(2 * np.pi * s[None] * (L / onde[1])[:, None] + ph[:, None]) * np.clip(s * 3, 0, 1))[..., None] * lat[:, None]
    return tr


def vers(but, arrivee=None):
    """Coiffage tiré vers un point (chignon, natte)."""
    b = np.asarray(but, float)

    def f(p, n, s):
        d = b - p
        return unitaire(d - (d * n).sum(1, keepdims=True) * n * 0.9)
    return f


def _deux(tr, largeur, genre, bord, champ, centre, graine, **k) -> Meches:
    """Mèches pleines au cœur, mèches fines à la lisière : la naissance des cheveux n'est pas un trait."""
    l = np.broadcast_to(np.asarray(largeur, float), (len(tr),))
    m = bord > 0.45
    r = Meches()
    if (~m).any():
        r = r + cartes(tr[~m], l[~m], genre, champ, centre, graine, **k)
    if m.any():
        r = r + cartes(tr[m], l[m] * 1.1, "fine" if genre == "dense" else genre, champ, centre, graine + 50, **k)
    return r


def cartes(tr, largeur, genre, champ: Champ | None, centre, graine=5, racine=0.75, pointe=0.55, penche=0.25, trois=True, vmin=0.0, vmax=1.0, nuance=1.0, galbe=0.5, axe=None) -> Meches:
    """Trajets → bandes. La normale d'éclairage suit le volume de la coiffure, pas la bande : la lumière coule d'une mèche à l'autre.

    `axe` : ligne (k, 3) au milieu d'une queue de cheval ; ses cheveux s'éclairent autour d'elle, et non autour de la tête."""
    g = np.random.default_rng(graine)
    m, k = tr.shape[:2]
    L = np.broadcast_to(np.asarray(largeur, float), (m,))
    t = unitaire(np.gradient(tr, axis=1))
    plat = tr.reshape(-1, 3)
    vol = unitaire(plat - np.asarray(centre, float))
    nn = champ.pente(plat) if champ is not None else vol
    nn = np.where((champ.lit(plat) > 100)[:, None], vol, nn) if champ is not None else nn
    nv = 0.55 * nn + 0.45 * vol
    nv[:, 2] *= np.where(nv[:, 2] < 0, 0.35, 1.0)               # un cheveu qui pend reçoit la lumière de côté, pas celle du sol
    nv = unitaire(nv).reshape(tr.shape)
    if axe is not None:
        nv = unitaire(0.85 * unitaire(tr - np.asarray(axe, float)[None] + 1e-6) + 0.15 * nv)
    nv = nv - (nv * t).sum(-1, keepdims=True) * t               # Unreal tire le sens du cheveu de cette normale : elle doit lui être perpendiculaire
    plate = np.linalg.norm(nv, axis=-1, keepdims=True) < 0.2
    nv = unitaire(np.where(plate, np.cross(t, unitaire(np.cross(t, [0.13, 0.97, 0.21]))), nv))
    b = unitaire(np.cross(t, nv))
    a = g.normal(0, penche, m)[:, None, None]
    o = np.cross(b, t)
    b2, o2 = b * np.cos(a) + o * np.sin(a), o * np.cos(a) - b * np.sin(a)
    s = np.concatenate([np.zeros((m, 1)), np.cumsum(np.linalg.norm(np.diff(tr, axis=1), axis=2), axis=1)], 1)
    s = s / np.maximum(s[:, -1:], 1e-6)                         # l'image suit la longueur vraie : des pas inégaux ne l'étirent pas
    l = L[:, None] * np.interp(s, [0, 0.35, 1], [racine, 1.0, pointe])
    bords = (-0.5, 0.0, 0.5) if trois else (-0.5, 0.5)
    nc = len(bords)
    x = np.stack([tr + (e * l)[..., None] * b2 + ((0.16 if abs(e) < 0.1 else 0.0) * l)[..., None] * o2 for e in bords], 2)      # (m, k, nc, 3)
    nrm = np.stack([unitaire(nv + galbe * e * b2) for e in bords], 2)     # un galbe fort fait de chaque mèche une tuile
    cols = np.array(COLONNES[genre], float)
    c = cols[g.integers(0, len(cols), m)]
    mir = g.random(m) < 0.5
    u0, u1 = np.where(mir, c[:, 1], c[:, 0]) / NB_COL, np.where(mir, c[:, 0], c[:, 1]) / NB_COL
    marge = 0.06 * (u1 - u0)
    u = np.stack([(u0 + marge) + (e + 0.5) * (u1 - u0 - 2 * marge) for e in bords], 1)
    uv = np.empty((m, k, nc, 2))
    uv[..., 0] = u[:, None]
    uv[..., 1] = ((vmin + s * (vmax - vmin)) * V_MECHES * 0.995)[..., None]
    i = np.arange(m * k * nc).reshape(m, k, nc)
    f = np.stack([i[:, :-1, :-1], i[:, :-1, 1:], i[:, 1:, 1:], i[:, 1:, :-1]], -1).reshape(-1, 4)
    h = tr[:, 0] @ g.normal(0, 1.5, (3, 5)) + g.uniform(0, 6.3, 5)       # la nuance change par plaques de quelques centimètres, pas d'une mèche à sa voisine
    nu = np.broadcast_to((0.5 + nuance * (0.30 * np.sin(h).sum(1) / np.sqrt(2.5) + 0.45 * (g.random(m) - 0.5))).clip(0, 1)[:, None, None], (m, k, nc))
    return Meches(x.reshape(-1, 3), f, uv.reshape(-1, 2), nrm.reshape(-1, 3), nu.reshape(-1).copy(), np.broadcast_to(s[..., None], (m, k, nc)).reshape(-1).copy(),
                  np.repeat(_sauts(np.concatenate([tr, 0.2 * nv], 2)) * nc, nc))


def lumiere(M: Meches, rayon=0.75, opacite=0.75) -> np.ndarray:
    """Part du jour qui atteint chaque point de la coiffure, entre 0 et 1 : ce que laissent passer les mèches posées dessus.

    Éclaircir chaque mèche de la racine à la pointe dessinait des écailles ; ici, deux mèches voisines de la même couche se fondent."""
    from scipy.spatial import cKDTree
    a, b, c, d = (M.x[M.f[:, k]] for k in range(4))
    aire = 0.5 * np.linalg.norm(np.cross(c - a, d - b), axis=1)
    m = (a + b + c + d) / 4
    k = min(220, len(m))
    dist, i = cKDTree(m).query(M.x, k=k, distance_upper_bound=2.2 * rayon)
    bon = np.isfinite(dist)
    i = np.where(bon, i, 0)
    w = m[i] - M.x[:, None]
    h = (w * M.n[:, None]).sum(-1)
    lat = np.linalg.norm(w - h[..., None] * M.n[:, None], axis=-1)
    poids = bon * np.clip(1.15 - lat / rayon, 0, 1) * np.clip((h - 0.03) / 0.10, 0, 1)
    plein = np.pi * rayon ** 2 * 0.44                           # ∫ du poids sur le disque
    couche = (poids * aire[i]).sum(1) * opacite / plein
    return np.where(np.isnan(M.jour), np.exp(-0.62 * couche), M.jour)


# ---- coiffures --------------------------------------------------------------------------------------------
def court(v, t, vis: Visage, champ, nombre=None, longueur=(3.2, 5.5), cote=1.0, volume=1.0, genre="dense", clair=0.0, graine=1) -> Meches:
    """Cheveux courts, épi au sommet, devant balayé sur le côté. `clair` : 1 = crâne dégarni.

    Beaucoup de mèches étroites aux pointes ouvertes et de tons voisins : larges et pointues, elles font des feuilles."""
    nombre = nombre or int(1900 * (1 - 0.5 * clair))
    dens = vis.crane.copy()
    c = vis.centre
    epi = np.array([0.8 * cote, c[1] + 4.0, v[vis.crane > 0.5][:, 2].max()])
    if clair:
        r = np.linalg.norm((v - [0, c[1] + 1.0, epi[2]]) / [1.0, 1.25, 1.1], axis=1)
        dens *= np.clip((r - 9.5 * clair) / 2.0, 0, 1)
    p, n, lis = racines(v, t, dens, nombre, graine, lis=lisiere(t, dens))

    def d(q, nn, s):
        w = q - epi
        w = w - (w * nn).sum(1, keepdims=True) * nn
        w = unitaire(w + 1e-6)
        dev = np.clip((-(q[:, 1] - c[1]) - 1.0) / 6.0, 0, 1) * np.clip((q[:, 2] - c[2] - 3.0) / 4.0, 0, 1)
        return w * (1 - 0.55 * dev[:, None]) + np.outer(dev, [0.95 * cote, -0.35, 0.15]) + np.array([0, 0, -0.25])

    g = np.random.default_rng(graine)
    haut = np.clip((p[:, 2] - c[2]) / 9.0, 0, 1)
    L = longueur[0] + (longueur[1] - longueur[0]) * haut ** 1.2
    L = L * g.uniform(0.66, 1.18, len(p)) * np.clip(np.linalg.norm(p - epi, axis=1) / 2.4, 0.45, 1)       # au cœur de l'épi, des cheveux courts et couchés
    tr = pousse(p, n, champ, d, L, 3, lambda s: 0.22 + volume * 0.70 * np.sin(np.pi * min(s, 0.75) / 1.5), raideur=0.60, poids=0.10, bruit=0.15, graine=graine, colle=0.45, disperse=0.22)
    return _deux(tr, 0.66 * g.uniform(0.6, 1.35, len(p)), genre, np.where(g.random(len(p)) < 0.45, 1.0, lis), champ, c, graine, racine=0.95, pointe=0.80, penche=0.20, trois=False, nuance=0.30, galbe=0.10)


def tire(v, t, vis: Visage, champ, noeud, nombre=380, genre="dense", ecart_=0.45, graine=2, garde=None) -> Meches:
    """Cheveux tirés vers un nœud : toute la chevelure converge, sans traverser le crâne."""
    dens = vis.crane.copy() if garde is None else vis.crane * garde
    p, n, lis = racines(v, t, dens, nombre, graine, lis=lisiere(t, dens))
    noeud = np.asarray(noeud, float)
    g = np.random.default_rng(graine)
    seg = 9
    q = p - 0.1 * n
    tr = [q.copy()]
    vol = g.uniform(0.15, 1.0, len(p))
    for i in range(1, seg + 1):
        s = i / seg
        r = noeud - q
        nn = champ.pente(q)
        d = unitaire(r - (r * nn).sum(1, keepdims=True) * nn * (1 - s ** 3))
        pas = np.linalg.norm(r, axis=1, keepdims=True) * (1.08 / (seg - i + 1))
        q = q + d * np.minimum(pas, np.linalg.norm(r, axis=1, keepdims=True))
        e = champ.lit(q)
        voulu = 0.18 + ecart_ * vol * np.sin(np.pi * min(s * 1.1, 1.0)) ** 0.7 + 0.5 * s ** 4
        q = q + champ.pente(q) * (np.maximum(voulu - e, 0) - 0.6 * np.clip(e - voulu, 0, 1.5) * (1 - s ** 3))[:, None]
        tr.append(q.copy())
    tr = np.stack(tr, 1)
    return _deux(tr, 2.0 * g.uniform(0.8, 1.2, len(p)), genre, lis, champ, vis.centre, graine, racine=0.9, pointe=0.45, penche=0.12, trois=False, galbe=0.35)


def nuque(v, vis: Visage) -> np.ndarray:
    """D'où part un chignon, une natte ou une queue : l'arrière du crâne, un peu au-dessus de son milieu."""
    arr = v[(v[:, 2] > vis.centre[2]) & (vis.crane >= 0)][:, 1].max()
    return np.array([0, vis.centre[1] + (arr - vis.centre[1]) * 0.92, vis.centre[2] + 1.5])


def chignon(noeud, axe, rayon=3.1, nombre=34, graine=4, genre="dense", aplati=0.8) -> Meches:
    """Chignon : des mèches enroulées autour d'un cœur, serrées sur l'axe."""
    g = np.random.default_rng(graine)
    axe = unitaire(axe)
    a = unitaire(np.cross(axe, [0, 0, 1.0] if abs(axe[2]) < 0.9 else [1.0, 0, 0]))
    b = np.cross(axe, a)
    c = np.asarray(noeud, float) + axe * rayon * 0.55
    tr = []
    for k in range(nombre):
        la = g.uniform(-1.0, 1.35)
        th = np.linspace(0, g.uniform(1.6, 2.9), 9) + g.uniform(0, 2 * np.pi)
        la_ = la + 0.35 * np.sin(th * 1.3 + g.uniform(0, 6))
        r = rayon * g.uniform(0.86, 1.04)
        q = c + r * (np.cos(la_)[:, None] * (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b) + aplati * np.sin(la_)[:, None] * axe)
        tr.append(q)
    return cartes(np.array(tr), rayon * 0.62 * g.uniform(0.8, 1.2, nombre), genre, None, c, graine, racine=0.8, pointe=0.7, penche=0.08)


def pend(noeud, champ, longueur=26.0, nombre=54, genre="dense", ecarte=1.3, graine=6, vers_=(0, 0.5, -0.2)) -> Meches:
    """Queue de cheval : part du nœud, tombe, se pose sur le dos."""
    g = np.random.default_rng(graine)
    p = np.asarray(noeud, float) + g.normal(0, 0.35, (nombre, 3))
    d0 = unitaire(np.asarray(vers_, float) + g.normal(0, 0.16, (nombre, 3)))
    L = longueur * g.uniform(0.75, 1.08, nombre)
    seg = 11
    q, d, tr = p.copy(), d0, [p.copy()]
    for i in range(1, seg + 1):
        d = unitaire(d * 0.62 + np.array([0, 0, -1.0]) * 0.55 + g.normal(0, 0.03 * ecarte, (nombre, 3)))
        q = q + d * (L / seg)[:, None]
        e = np.where(champ.lit(q) > 100, 9, champ.lit(q))
        q = q + champ.pente(q) * np.maximum(0.5 + g.uniform(0, 1.2, nombre) - e, 0)[:, None]
        tr.append(q.copy())
    tr = np.stack(tr, 1)
    return cartes(tr, 1.7 * g.uniform(0.8, 1.2, nombre), genre, champ, p.mean(0), graine, racine=0.6, pointe=0.85, penche=0.5, nuance=0.5, galbe=0.25, axe=tr.mean(0))


def natte(depart, champ, longueur=30.0, rayon=1.25, graine=7, vers_=(0, 0.6, -0.5), lien=True):
    """Natte à trois brins qui tombe du nœud et se pose sur le dos. Renvoie (Meches, trajet)."""
    n = int(longueur * 2.2)
    q, d = np.asarray(depart, float), unitaire(np.asarray(vers_, float))
    ch = [q.copy()]
    for i in range(n):
        d = unitaire(d * 0.86 + np.array([0, 0, -0.2]))
        q = q + d * (longueur / n)
        e = float(champ.lit(q[None])[0])
        if e < 100:
            q = q + champ.pente(q[None])[0] * max(rayon + 0.25 - e, 0)
        ch.append(q.copy())
    c = gaussian_filter1d(np.array(ch), 3.0, axis=0, mode="nearest")
    from .formes import reperes
    t, nr, b = reperes(c, haut=(0, 1.0, 0.1))
    s = np.linspace(0, longueur, len(c))
    lam = rayon * 4.2
    fer = np.interp(s, [0, 3, longueur * 0.75, longueur], [0.55, 1.0, 0.85, 0.5])
    M = Meches()
    for j in range(3):
        ph = 2 * np.pi * (s / lam + j / 3)
        brin = c + (rayon * 0.62 * fer * np.sin(ph))[:, None] * b + (rayon * 0.34 * fer * np.sin(2 * ph))[:, None] * nr
        tt = unitaire(np.gradient(brin, axis=0))
        nn = unitaire(nr - (nr * tt).sum(1, keepdims=True) * tt)
        bb = np.cross(tt, nn)
        psi = np.linspace(0, 2 * np.pi, 8, endpoint=False)
        r = rayon * 0.62 * fer
        x = brin[:, None] + (r[:, None] * np.cos(psi) * 0.72)[..., None] * nn[:, None] + (r[:, None] * np.sin(psi))[..., None] * bb[:, None]
        nrm = unitaire(np.cos(psi)[None, :, None] * nn[:, None] / 0.72 + np.sin(psi)[None, :, None] * bb[:, None])
        x, nrm = np.concatenate([x, x[:, :1]], 1), np.concatenate([nrm, nrm[:, :1]], 1)
        k, nc = x.shape[:2]
        c0, c1 = np.array(COLONNES["dense"][j]) / NB_COL
        uv = np.empty((k, nc, 2))
        w = np.linspace(0, 1, nc)
        uv[..., 0] = c0 + (c1 - c0) * (0.22 + 0.56 * np.abs(2 * w - 1))
        uv[..., 1] = (0.14 + 0.30 * np.abs((s / 14.0) % 2 - 1))[:, None]      # zone pleine de l'atlas, en miroir
        i = np.arange(k * nc).reshape(k, nc)
        f = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        M = M + Meches(x.reshape(-1, 3), f[:, ::-1], uv.reshape(-1, 2), nrm.reshape(-1, 3), np.full(k * nc, 0.3 + 0.2 * j), np.repeat(s / longueur, nc))
    M = M + pend(c[-1] - t[-1] * 0.4, champ, 6.0, 9, ecarte=2.0, graine=graine, vers_=t[-1])
    return M, c


def long(v, t, vis: Visage, champ, nombre=660, longueur=30.0, raie=1.5, genre="dense", graine=8, onde=(0.0, 1.0)) -> Meches:
    """Cheveux lâchés, raie décalée, qui tombent sur les épaules (le champ doit contenir les vêtements).

    Des mèches étroites, de tons voisins : deux fois plus larges, elles pendent comme des planches."""
    p, n, lis = racines(v, t, vis.crane, nombre, graine, lis=lisiere(t, vis.crane))
    c = vis.centre
    g = np.random.default_rng(graine)
    # deux rangs serrés le long de la raie : il n'y reste qu'un fil de peau
    h = v[(vis.crane > 0.5) & (np.abs(v[:, 0] - raie) < 1.0) & (v[:, 2] > c[2] + 3)]
    if len(h):
        y = np.linspace(h[:, 1].min() - 0.2, c[1] + 3.5, 46)
        q = np.column_stack([raie + np.where(np.arange(92) % 2, 0.14, -0.14), np.repeat(y, 2) + g.normal(0, 0.06, 92), np.full(92, h[:, 2].max() + 3.0)])
        for _ in range(60):
            e = champ.lit(q)
            q[:, 2] -= np.clip(np.where(e > 100, 1.0, e), 0, 1.0) * 0.8
        k = champ.pente(q)
        k = k * np.sign((k * (q - c)).sum(1, keepdims=True))
        p, n, lis = np.concatenate([p, q]), np.concatenate([n, k]), np.concatenate([lis, np.full(92, 0.3)])
    cot = np.where(p[:, 0] > raie, 1.0, -1.0)
    arr = np.clip((p[:, 1] - c[1]) / 7.0, -0.2, 1)

    def d(q, nn, s):
        lat = np.column_stack([cot * (1 - np.clip(1.25 * arr, 0, 1)), 0.55 + 0.5 * arr, np.zeros(len(q))])
        w = lat * max(1 - 1.9 * s, 0.0) + np.array([0, 0.05, -1.0]) * (0.25 + 1.2 * s)
        nuque = np.column_stack([-q[:, 0], c[1] + 3.5 - q[:, 1], np.zeros(len(q))])          # sous l'oreille, la chevelure rejoint la nuque
        w = w + nuque / 7.0 * 0.55 * np.clip((c[2] - 2.0 - q[:, 2]) / 6.0, 0, 1)[:, None]
        return unitaire(w - (w * nn).sum(1, keepdims=True) * nn * (0.8 if s < 0.5 else 0.3))

    z = (p[:, 2] - c[2]) / 11.0
    L = np.clip(longueur + 9.0 * z, 9, None) * g.uniform(0.86, 1.08, len(p))
    tr = pousse(p, n, champ, d, L, 13, lambda s: 0.25 + 0.5 * min(2.5 * s, 1.0), raideur=0.55, poids=0.35, bruit=0.05, graine=graine, colle=0.5, onde=onde, serre=0.55, souple=0.9)
    return _deux(tr, 1.9 * g.uniform(0.75, 1.25, len(p)), genre, lis, champ, c, graine, penche=0.16, pointe=0.85, trois=False, nuance=0.28, galbe=0.12, vmin=0.05)


def tresses(v, t, vis: Visage, champ, noeud, rangs=11, rayon=0.42) -> Meches:
    """Tresses collées : des rangs réguliers, du front au nœud."""
    c = vis.centre
    noeud = np.asarray(noeud, float)
    from .vestiaire import rayon_libre
    M = Meches()
    for k in range(rangs):
        a = np.radians(np.linspace(-78, 78, rangs)[k])
        el = np.radians(np.interp(abs(np.degrees(a)), [0, 30, 55, 78], [48, 46, 36, 8]))
        d0 = np.array([np.sin(a) * np.cos(el), -np.cos(a) * np.cos(el), np.sin(el)])
        d1 = unitaire(noeud - c)
        w = np.linspace(0, 1, 46)
        haut = np.array([np.sin(a) * 0.55, 0.12, 1.0])
        d = unitaire((1 - w)[:, None] ** 1.2 * d0 + w[:, None] ** 1.2 * d1 + (np.sin(np.pi * w) * 0.75)[:, None] * haut)
        r = rayon_libre(champ, c, d, rayon * 0.45, 25.0)
        ch = c + r[:, None] * d
        from .formes import tube
        T = tube("t", ch, rayon * np.interp(w, [0, 0.1, 1], [0.6, 1, 1]), 7, profil=lambda psi, q: 0.82 + 0.22 * np.abs(np.sin(np.pi * q / 0.95 + 0.5 * np.sin(psi))))
        tri = triangles(T.f)
        nrm = normales(T.x, tri)
        uv = np.column_stack([(15.3 + 1.4 * (T.uv[:, 0] - T.uv[:, 0].min()) / max(np.ptp(T.uv[:, 0]), 1e-6)) / NB_COL, 0.05 + 0.2 * np.abs((T.uv[:, 1] / 6) % 2 - 1)])
        M = M + Meches(T.x, T.f, uv, nrm, np.full(len(T.x), 0.4), np.full(len(T.x), 0.2))
    return M


def crepu(v, t, vis: Visage, champ, nombre=3000, epaisseur=2.2, taille=2.2, graine=9) -> Meches:
    """Cheveux crépus coupés en volume : des poignées de petites boucles, couchées sur la boule de la coiffure ou dressées à son bord.

    Chaque carte montre une case entière de l'atlas, tournée au hasard. Le jour et le ton ne dépendent que de la profondeur
    et de l'endroit, jamais de la carte : sinon on voit des écailles."""
    p, n, lis = racines(v, t, vis.crane, nombre, graine, lis=lisiere(t, vis.crane))
    g = np.random.default_rng(graine)
    m = len(p)
    vol = unitaire(0.5 * n + 0.5 * unitaire(p - vis.centre))
    dresse = g.random(m) < 0.30
    haut = epaisseur * (1 - 0.60 * lis)
    bosse = 0.10 * epaisseur * np.sin(p @ g.normal(0, 1.3, (3, 5)) + g.uniform(0, 6.3, 5)).sum(1) / 1.6       # la coupe n'est pas une boule parfaite
    h = haut * np.where(dresse, 1.0, g.uniform(0.0, 1.0, m) ** 0.45) + bosse * (1 - lis)
    cote = taille * (1 - 0.45 * lis) * g.uniform(0.75, 1.2, m)
    a = unitaire(np.cross(vol, g.normal(size=(m, 3))))          # dans la surface de la coiffure : le haut de la carte
    b = np.where(dresse[:, None], vol, np.cross(vol, a))         # son autre côté : à plat, ou dressé
    b = unitaire(b + np.where(dresse, 0.30, 0.17)[:, None] * g.normal(size=(m, 3)))
    b = unitaire(b - (b * a).sum(1, keepdims=True) * a)
    c = p + vol * (h - np.where(dresse, 0.34 * cote, 0.0))[:, None]
    u, w = np.array([-0.5, 0.5, 0.5, -0.5]), np.array([-0.5, -0.5, 0.5, 0.5])
    x = c[:, None] + (cote[:, None] * u)[..., None] * b[:, None] + (cote[:, None] * w)[..., None] * a[:, None]
    for _ in range(2):                                          # un coin qui entrerait dans la peau remonte à sa surface
        e = champ.lit(x.reshape(-1, 3)).reshape(m, 4)
        x = x + (np.where(e > 90, 0, np.clip(0.10 - e, 0, 1.6)))[..., None] * vol[:, None]
    e = champ.lit(x.reshape(-1, 3)).reshape(m, 4)
    jour = np.interp(np.where(e > 90, haut[:, None], e) / np.maximum(haut, 0.5)[:, None], [0.0, 0.45, 0.85, 1.25], [0.30, 0.52, 0.88, 1.0])
    nv = unitaire(0.45 * vol[:, None] + 0.55 * unitaire(x - vis.centre))
    nv = unitaire(nv - (nv * a[:, None]).sum(-1, keepdims=True) * a[:, None])      # perpendiculaire au sens de la carte, comme partout
    c0, c1 = np.array(COLONNES["crepu"][0], float) / NB_COL
    marge = 3.5 / 2048
    case, mir, tete = g.integers(0, BOUCLES, m), g.random(m) < 0.5, g.random(m) < 0.5
    U = np.where(mir[:, None], u[None], -u[None]) + 0.5
    V = np.where(tete[:, None], w[None], -w[None]) + 0.5
    uv = np.stack([c0 + marge + U * (c1 - c0 - 2 * marge), ((case[:, None] + V) * (1 / BOUCLES - 2 * marge) + case[:, None] * 2 * marge + marge) * V_MECHES], -1)
    nu = (0.5 + 0.09 * np.sin(x.reshape(-1, 3) @ g.normal(0, 1.1, (3, 4)) + g.uniform(0, 6.3, 4)).sum(1)).clip(0, 1)
    i = np.arange(4 * m).reshape(m, 4)
    dehors = (np.cross(x[:, 1] - x[:, 0], x[:, 3] - x[:, 0]) * vol).sum(1) > 0
    f = np.where(dehors[:, None], i, i[:, ::-1])
    return Meches(x.reshape(-1, 3), f, uv.reshape(-1, 2), nv.reshape(-1, 3), nu, np.repeat((h / epaisseur).clip(0, 1), 4), None, jour.reshape(-1))


def barbe(v, t, vis: Visage, champ, longueur=2.0, moustache=1.4, nombre=640, graine=10, pointe=0.0) -> Meches:
    """Barbe et moustache. `pointe` : allonge le menton (cm)."""
    g = np.random.default_rng(graine)
    M = Meches()
    if longueur > 0:
        p, n, lis = racines(v, t, vis.barbe, int(1.55 * nombre * np.clip(1.9 - 0.35 * longueur, 1.0, 1.7)), graine, lis=lisiere(t, vis.barbe, 4))
        k = (g.random(len(p)) > 0.35 * lis) | (p[:, 2] < vis.bouche[2] - 1.5)      # sur la joue, la barbe s'éclaircit avant de s'arrêter
        p, n, lis = p[k], n[k], lis[k]
        m = vis.menton
        au_menton = np.exp(-((p[:, 0] / 3.2) ** 2)) * np.clip((m[1] + 5.5 - p[:, 1]) / 5.0, 0, 1)
        favori = np.clip((p[:, 2] - vis.bouche[2]) / 3.5, 0, 1)
        L = (longueur * (1 - 0.45 * favori) * np.where(lis > 0.24, 1.5, 1 - 0.45 * lis) + pointe * au_menton) * g.uniform(0.8, 1.2, len(p))
        couche = 1 - np.clip(lis / 0.5, 0, 1)                   # au bord, le poil sort presque à plat : dressé, il dessinait de petits crochets
        d = lambda q, nn, s: np.array([0, -0.10, -1.0]) + 0.45 * couche[:, None] * nn + np.column_stack([-0.12 * q[:, 0] / 4, 0 * q[:, 0], 0 * q[:, 0]]) * s
        tr = pousse(p, n, champ, d, L, 4 if longueur < 4 else 6, lambda s: 0.06 + (0.06 + 0.35 * s * min(longueur, 3)) * (0.25 + 0.75 * couche), raideur=0.55, poids=0.25, bruit=0.17, graine=graine, leve=0.10 + 0.45 * couche)
        l = np.clip(0.52 + 0.13 * longueur, 0.55, 1.3) * g.uniform(0.8, 1.2, len(p))
        M = M + _poilue(tr, l, lis, champ, vis.centre, graine, penche=0.45)
    if moustache > 0:
        p, n, lis = racines(v, t, vis.moustache, 230, graine + 1, lis=lisiere(t, vis.moustache, 3))
        d = lambda q, nn, s: np.column_stack([np.sign(q[:, 0]) * 0.9, np.full(len(q), -0.15), np.full(len(q), -0.75)]) + 0.15 * nn
        tr = pousse(p, n, champ, d, moustache * np.where(lis > 0.24, 1.25, 1 - 0.3 * lis) * g.uniform(0.8, 1.25, len(p)), 3, lambda s: 0.08 + 0.22 * s, raideur=0.6, poids=0.15, bruit=0.10, graine=graine, leve=0.20)
        M = M + _poilue(tr, 0.60 * g.uniform(0.8, 1.2, len(p)), lis, champ, vis.centre, graine + 1, penche=0.3)
    return M


def _poilue(tr, largeur, lis, champ, centre, graine, penche) -> Meches:
    """Barbe fournie au cœur ; à sa lisière, des poils isolés couchés sur la peau, qui la fondent dans la joue."""
    M, bord = Meches(), lis > 0.24
    for m, genre, k, e in ((~bord, "barbe", 1.0, 0), (bord, "lisiere", 0.80, 70)):
        if m.any():
            M = M + cartes(tr[m], largeur[m] * k, genre, champ, centre, graine + e, penche=penche * (1 - 0.6 * (genre == "lisiere")), trois=False, nuance=0.35, galbe=0.18)
    return M


def sourcils(vis: Visage, champ, epais=1.0, long_=1.0, arc=0.35, nombre=340, graine=12):
    """Racines, directions et longueurs des sourcils, poil par poil : dressés près du nez, couchés vers la tempe."""
    g = np.random.default_rng(graine)
    o = vis.oeil
    ech = np.clip((vis.oeil[2] - vis.menton[2]) / 11.5, 0.6, 1.15)
    r = []
    for sg in (1.0, -1.0):
        u = (np.arange(nombre) + g.uniform(0.0, 1.0, nombre)) / nombre
        u = u ** 0.92
        x = (0.92 + 4.15 * long_ * u) * ech + g.normal(0, 0.10, nombre) * (u < 0.12)
        z = o[2] + ech * (1.62 + 0.55 * np.sin(np.pi * np.clip(u * 0.72, 0, 1)) * (0.6 + arc) - 0.55 * np.clip(u - 0.72, 0, 1) / 0.28)
        ep = 0.40 * epais * ech * np.interp(u, [0, 0.10, 0.28, 0.62, 1], [0.45, 0.80, 1.0, 0.70, 0.10])
        z = z + np.clip(g.normal(-0.1, 0.5, nombre), -1, 1) * ep + sg * g.uniform(0, 0.05)       # jamais tout à fait à la même hauteur
        q = np.column_stack([sg * x, np.full(nombre, vis.nez[1] - 4.0), z])
        for _ in range(60):                                     # avance jusqu'à la peau
            e = champ.lit(q)
            e = np.where(e > 100, 1.0, e)
            q[:, 1] += np.clip(e - 0.02, 0, 1.0) * 0.8
        n = champ.pente(q)
        sous = np.clip((z - o[2] - 1.62 * ech) / max(ep.max(), 1e-3), -1, 1)                # le bas monte, le haut descend : les poils se rejoignent
        d = np.column_stack([sg * np.interp(u, [0, 0.25, 1], [0.35, 1.0, 1.0]), np.full(nombre, 0.12), np.interp(u, [0, 0.25, 1], [0.95, 0.30, -0.30]) - 0.18 * sous])
        d = unitaire(d - (d * n).sum(1, keepdims=True) * n + g.normal(0, 0.09, (nombre, 3)))
        r.append((q, d, 0.78 * ech * np.interp(u, [0, 0.2, 1], [0.7, 1.0, 0.75]) * g.uniform(0.75, 1.2, nombre)))
    return tuple(np.concatenate([a, b]) for a, b in zip(*r))


def sourcils_meches(vis: Visage, champ, epais=1.0, long_=1.0, arc=0.35, nombre=120, graine=12) -> Meches:
    """Les mêmes sourcils en relief : de petites mèches de poils séparés, couchées sur ceux qui sont peints."""
    p, d, l = sourcils(vis, champ, epais * 0.86, long_ * 0.94, arc, nombre, graine)
    n = champ.pente(p)
    s = np.linspace(0, 1, 4)
    tr = p[:, None] - 0.03 * n[:, None] + (l[:, None] * 1.22 * s)[..., None] * d[:, None]
    for k in range(4):
        e = champ.lit(tr[:, k])
        tr[:, k] += champ.pente(tr[:, k]) * (0.02 + 0.055 * np.sin(np.pi * s[k] * 0.8) - np.where(e > 100, 0, e))[:, None] * (k > 0)
    return cartes(tr, 0.15 * np.sqrt(epais), "poil", champ, vis.centre, graine, racine=0.85, pointe=0.9, penche=0.18, trois=False, nuance=0.5)


def duvet(v, t, densite, nombre, longueur, sens, graine=13):
    """Poils ras à peindre sur la peau. `sens(p, n)` donne leur direction."""
    g = np.random.default_rng(graine)
    p, n, _ = racines(v, t, densite, nombre, graine, tirages=3)
    d = np.asarray(sens(p, n), float)
    d = unitaire(unitaire(d - (d * n).sum(1, keepdims=True) * n) + g.normal(0, 0.16, d.shape))
    return p, d, longueur * g.uniform(0.6, 1.25, len(p))
