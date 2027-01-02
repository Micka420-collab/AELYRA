"""Textures d'un habitant : plis, coutures, teintures, boue, usure et peau, cuits dans deux atlas."""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter

from .champ import normales
from .maille import Couche, Morceau, aire_plane, aretes_libres, balaye, courbure, interpole, leger, proche, range_formes, range_rectangles, replie, tangentes
from .squelette import unitaire
from .tissus import ETOFFES

BOUE = np.array([0.105, 0.080, 0.058])
VERS_BAS = np.array([1.0, -1.0, 1.0])       # les calculs montent avec v ; une carte DirectX descend avec les lignes de l'image


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def lineaire(x):
    x = np.asarray(x, float)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def hexa(c: str) -> tuple:
    """Couleur « #rrggbb » → valeurs linéaires."""
    c = c.lstrip("#")
    return tuple(float(x) for x in lineaire(np.array([int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)])))


@dataclass
class Atlas:
    """Images de H × W pixels, ligne 0 en haut. Couleur linéaire, normale DirectX de -1 à 1."""
    couleur: np.ndarray
    normale: np.ndarray
    orm: np.ndarray
    echelle: float                # pixels par centimètre

    def ecrit(self, chemin):
        """Trois PNG : _BC (sRGB), _N (DirectX), _ORM."""
        o = lambda x: (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)
        cv2.imwrite(f"{chemin}_BC.png", o(srgb(self.couleur))[..., ::-1])
        cv2.imwrite(f"{chemin}_N.png", o(self.normale * 0.5 + 0.5)[..., ::-1])
        cv2.imwrite(f"{chemin}_ORM.png", o(self.orm)[..., ::-1])


def _bruit(g, forme, s, amp=1.0):
    """Bruit lisse, calculé petit puis agrandi."""
    k = max(int(s / 2), 1)
    b = gaussian_filter(g.normal(size=(forme[0] // k + 3, forme[1] // k + 3)), s / k)
    b = cv2.resize(b.astype(np.float32), (forme[1], forme[0]), interpolation=cv2.INTER_CUBIC)
    return amp * b / (b.std() + 1e-9)


def _etale(img, plein, tours=14):
    """Prolonge les îlots pour que les petites mips ne bavent pas."""
    img, m = img.copy(), plein.astype(np.float32)
    for _ in range(tours):
        if m.all():
            break
        den = cv2.blur(m, (3, 3))
        num = cv2.blur(img * m[..., None], (3, 3)).reshape(img.shape)          # une image à un seul canal perd le sien
        nouveau = (m < 0.5) & (den > 1e-4)
        img[nouveau] = num[nouveau] / den[nouveau][:, None]
        m[nouveau] = 1
    vide = m < 0.5
    if vide.any():
        img[vide] = img[~vide].mean(0)
    return img


# ---- motifs d'Oréa ------------------------------------------------------------------------------------------------
def motif(nom: str, u, v, ourlet):
    """Part de la seconde teinte (0 à 1) en un point du patron (cm). `ourlet` : distance au bord libre (cm)."""
    d = lambda x, w=0.06: np.clip(0.5 - x / w, 0, 1)            # bord net, adouci sur un demi-millimètre
    bande = lambda x, p, l: d(np.abs((x + p / 2) % p - p / 2) - l / 2)
    if nom == "":
        return np.zeros_like(u)
    if nom == "fronces":                                        # un relief, pas une couleur (voir cuit_etoffes)
        return np.zeros_like(u)
    if nom == "rayures":
        return bande(u, 5.2, 2.0)
    if nom == "fines":
        return np.maximum(bande(u, 3.0, 0.35), bande(u + 0.7, 3.0, 0.15))
    if nom == "travers":
        return bande(v, 4.4, 1.7)
    if nom == "carreaux":
        return np.clip(0.55 * bande(u, 6.0, 2.2) + 0.55 * bande(v, 6.0, 2.2), 0, 1)
    if nom == "galon":                                          # la vague d'Oréa : un pas, un creux
        o = ourlet
        t = u
        vague = d(np.abs(o - 3.0 - 0.75 * np.sin(2 * np.pi * t / 3.6)) - 0.26)
        points = d(np.hypot((t + 0.9) % 3.6 - 1.8, o - 3.0) - 0.30)
        return np.maximum.reduce([d(np.abs(o - 1.5) - 0.18), d(np.abs(o - 4.5) - 0.18), vague, points])
    if nom == "bord":
        return np.maximum(d(o := np.abs(ourlet - 1.9) - 1.0), 0)
    if nom == "marin":                                          # trois raies au bas
        return np.maximum.reduce([d(np.abs(ourlet - k) - w) for k, w in ((3.0, 0.9), (5.6, 0.45), (7.3, 0.25))])
    if nom == "cartes":                                         # rapiécé de vieilles cartes cirées
        i, j = np.floor(u / 15.0 + 0.5 * (np.floor(v / 17.0) % 2)), np.floor(v / 17.0)
        h = np.mod(np.sin(i * 12.9898 + j * 78.233) * 43758.5453, 1.0)
        a, b = np.mod(u / 15.0 + 0.5 * (j % 2), 1.0) * 15.0, np.mod(v / 17.0, 1.0) * 17.0
        bord_ = np.minimum(np.minimum(a, 15.0 - a), np.minimum(b, 17.0 - b))
        t = h * 6.28
        x, y = a * np.cos(t) + b * np.sin(t), -a * np.sin(t) + b * np.cos(t)
        cote = np.abs(np.mod(y + 1.6 * np.sin(x * 0.55 + 9 * h) + 0.5 * np.sin(x * 1.7), 2.6) - 1.3)
        trait = np.maximum(d(cote - 0.05), 0.45 * d(np.abs(np.mod(x, 3.0) - 1.5) - 0.03))
        point_ = d(np.abs(bord_ - 0.55) - 0.07) * (np.mod(a + b, 1.1) < 0.65)
        return np.clip(0.55 * h + 0.75 * trait + point_, 0, 1)
    raise KeyError(nom)


def _bords(c: Couche):
    """Arêtes de patron au bord : (cousues, libres, à orner), indices de patron."""
    e = aretes_libres(c.t)
    libres = {tuple(x) for x in np.sort(aretes_libres(c.ts), 1).tolist()}
    s = np.sort(c.soude[e], 1)
    lib = np.array([tuple(x) in libres for x in s.tolist()], bool) if len(s) else np.zeros(0, bool)
    libre = e[lib]
    if not c.bas_seul or not len(libre):
        return e[~lib], libre, libre
    # bord du bas de chaque pièce, et lisières verticales de l'ouverture : ni l'encolure, ni l'emmanchure
    v = c.p[:, 1]
    il = c.ilot[libre[:, 0]]
    bas, haut = (np.array([f(v[c.ilot == i]) if (c.ilot == i).any() else 0.0 for i in range(int(c.ilot.max()) + 1)]) for f in (np.min, np.max))
    mv = v[libre].mean(1)
    d = c.p[libre[:, 1]] - c.p[libre[:, 0]]
    droit = np.abs(d[:, 1]) > 6 * np.abs(d[:, 0])
    if droit.any():                                             # une ouverture est longue ; le flanc d'une encolure ne l'est pas
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        q = libre[droit]
        _, k = connected_components(coo_matrix((np.ones(len(q)), (q[:, 0], q[:, 1])), shape=(len(c.p),) * 2), directed=False)
        long_ = np.bincount(k[q[:, 0]], np.abs(d[droit, 1]), k.max() + 1)
        droit[droit] = long_[k[q[:, 0]]] > 14.0
    g = (mv < bas[il] + 0.22 * (haut[il] - bas[il])) | droit
    return e[~lib], libre, libre[g]


def _distance(forme, pts, aretes, ech):
    """Distance (cm) aux arêtes et abscisse le long du bord, dans une petite image."""
    H, W = forme
    if not len(aretes):
        return np.full(forme, 1e3, np.float32), np.zeros(forme, np.float32)
    im = np.full(forme, 255, np.uint8)
    abs_ = np.zeros(forme, np.float32)
    a, b = pts[aretes[:, 0]], pts[aretes[:, 1]]
    lg = np.linalg.norm(b - a, axis=1)
    # abscisse : les arêtes se suivent, on les enchaîne
    suite = {int(i): k for k, i in enumerate(aretes[:, 0])}
    s0, fait = np.zeros(len(aretes)), np.zeros(len(aretes), bool)
    for k in range(len(aretes)):
        if fait[k]:
            continue
        s, j = 0.0, k
        while j is not None and not fait[j]:
            s0[j], fait[j] = s, True
            s += lg[j]
            j = suite.get(int(aretes[j, 1]))
    for k in range(len(aretes)):
        m = max(int(lg[k] * 1.5), 2)
        w = np.linspace(0, 1, m)
        q = a[k] * (1 - w)[:, None] + b[k] * w[:, None]
        i, j = np.clip(q[:, 1].astype(int), 0, H - 1), np.clip(q[:, 0].astype(int), 0, W - 1)
        im[i, j] = 0
        abs_[i, j] = s0[k] + lg[k] * w
    d, lab = cv2.distanceTransformWithLabels(im, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    z = np.argwhere(im == 0)
    table = np.zeros(lab.max() + 1, np.float32)
    table[lab[z[:, 0], z[:, 1]]] = abs_[z[:, 0], z[:, 1]]
    return d / ech, table[lab] / ech


# ---- étoffes ----------------------------------------------------------------------------------------------------------
def allege(couches: list[Couche], erreur=0.10, normale=0.55, marge_vue=3.5, plie=None) -> dict:
    """Ce qui se voit de chaque couche : rang → (couche, normales, triangles vus, triangles allégés). `plie(c)` : la même pièce sur quelqu'un d'assis."""
    pieces = {}
    for i, c in enumerate(couches):
        n = normales(c.x, c.ts)
        vu = proche(c.x, c.vu, marge_vue) if c.vu is not None else np.ones(len(c.x), bool)
        if c.cache is not None:
            vu &= ~c.cache
        tri = vu[c.ts].any(1)
        if not tri.any():
            continue
        pieces[i] = (c, n, tri, leger(c, n, erreur, normale, tri, plie(c) if plie and c.os is not None and not c.rigide else None))
    return pieces


def cuit_etoffes(pieces: dict, T=2048, graine=0, salissure=1.0, usure=None):
    """Range et cuit toutes les pièces portées, telles que `allege` les rend. `usure` : la main qui patine et tache (voir usure.py). Renvoie (Morceau, Atlas)."""
    g = np.random.default_rng(graine)
    pieces = list(pieces.values())
    # îlots et rangement
    ilots = []
    for k, (c, n, tri, tl) in enumerate(pieces):
        for i in np.unique(c.ilot[c.t[tri]]):
            s = np.unique(c.t[tri][c.ilot[c.t[tri][:, 0]] == i])
            ilots.append((k, i, c.p[s].min(0), c.p[s].max(0)))
    tailles = np.array([b - a for _, _, a, b in ilots]) + 0.05
    ech, pos, tour = range_rectangles(tailles, T, T)
    PX = [np.zeros((len(c.p), 2)) for c, *_ in pieces]
    boites = []
    for (k, i, a, b), q, r in zip(ilots, pos, tour):
        c = pieces[k][0]
        m = c.ilot == i
        u, v = c.p[m, 0] - a[0], c.p[m, 1] - a[1]
        PX[k][m] = (np.column_stack([v, u]) if r else np.column_stack([u, (b[1] - a[1]) - v])) * ech + q
        boites.append((q - 5, q + (tailles[len(boites)][::-1] if r else tailles[len(boites)]) * ech + 5))
    # balayage du dense et du léger
    dec = np.cumsum([0] + [len(c.p) for c, *_ in pieces])
    uvpx = np.concatenate(PX)
    td = np.concatenate([c.t[tri] + d for (c, _, tri, _), d in zip(pieces, dec)])
    tl = np.concatenate([t + d for (*_, t), d in zip(pieces, dec)])
    X = np.concatenate([c.x[c.soude] for c, *_ in pieces])
    N = np.concatenate([n[c.soude] for c, n, *_ in pieces])
    J = np.concatenate([(c.jour if c.jour is not None else np.ones(len(c.x)))[c.soude] for c, *_ in pieces])
    K = np.concatenate([np.full(len(c.p), k) for k, (c, *_) in enumerate(pieces)])
    P = np.concatenate([c.p for c, *_ in pieces])
    uv = np.column_stack([uvpx[:, 0] / T, 1 - uvpx[:, 1] / T])
    TG = tangentes(X, N, uv, tl)
    tri_d, bar_d = balaye(uvpx, td, T, T, 2.0)
    tri_l, bar_l = balaye(uvpx, tl, T, T, 2.0)
    plein = tri_d >= 0
    piece = np.zeros((T, T), np.int32)
    piece[plein] = K[td[tri_d[plein], 0]]
    nd = np.zeros((T, T, 3))
    nd[plein] = unitaire(interpole(N, td, tri_d, bar_d, plein))
    jour, haut_ = np.ones((T, T)), np.full((T, T), 200.0)
    jour[plein] = interpole(J, td, tri_d, bar_d, plein)
    saillie = np.zeros((T, T))
    saillie[plein] = interpole(np.concatenate([courbure(c.x, c.ts)[c.soude] for c, *_ in pieces]), td, tri_d, bar_d, plein)
    lieu = interpole(X, td, tri_d, bar_d, plein)                # où se trouve chaque point sur la personne debout
    haut_[plein] = lieu[:, 2]
    uu, vv = np.zeros((T, T)), np.zeros((T, T))
    uu[plein], vv[plein] = interpole(P[:, 0], td, tri_d, bar_d, plein), interpole(P[:, 1], td, tri_d, bar_d, plein)
    # coutures et ourlets
    relief, libre_d = np.zeros((T, T)), np.full((T, T), 1e3)
    couture_d, orne_d = np.full((T, T), 1e3), np.full((T, T), 1e3)
    bords = [_bords(c) for c, *_ in pieces]
    for (k, i, a, b), (q0, q1) in zip(ilots, boites):
        c = pieces[k][0]
        x0, y0 = np.maximum(np.floor(q0).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(q1).astype(int), T)
        loc = PX[k] - [x0, y0]
        cousu, lib, orne = (e[c.ilot[e[:, 0]] == i] for e in bords[k])
        dc, sc = _distance((y1 - y0, x1 - x0), loc, cousu, ech)
        dl, sl = _distance((y1 - y0, x1 - x0), loc, lib, ech)
        do = _distance((y1 - y0, x1 - x0), loc, orne, ech)[0] if c.motif else dl
        r = np.zeros_like(dc)
        if c.ourlet:
            e_ = c.epais
            point = lambda s: np.clip(np.cos(2 * np.pi * s / 0.62) * 1.6 + 0.3, 0, 1)
            r += -0.16 * np.exp(-(dc / 0.13) ** 2) + 0.05 * np.clip((0.75 - dc) / 0.15, 0, 1)
            r += -0.05 * np.exp(-((dc - 0.55) / 0.10) ** 2) * (1 - point(sc)) - 0.02 * np.exp(-((dc - 0.55) / 0.10) ** 2)
            r += 0.035 * np.sin(2 * np.pi * (sc / 1.7 + 0.3 * np.sin(sc / 5))) * np.exp(-dc / 0.9) * np.clip(dc / 0.3, 0, 1)
            r += 0.06 * e_ / 0.18 * np.clip((1.65 - dl) / 0.14, 0, 1) - 0.06 * np.exp(-((dl - 1.35) / 0.11) ** 2) * (1 - 0.7 * point(sl))
            r += 0.045 * np.sin(2 * np.pi * (sl / 2.1 + 0.25 * np.sin(sl / 4))) * np.exp(-((dl - 1.6) / 0.8) ** 2)
        z = (slice(y0, y1), slice(x0, x1))
        ici = (piece[z] == k) & plein[z]
        if c.motif == "fronces":                                # les plis serrés d'une coulisse, trop fins pour le maillage
            pli = np.sin(2 * np.pi * (uu[z] / 0.74 + 0.30 * np.sin(uu[z] / 2.3) + 0.12 * np.sin(1.9 * vv[z] + uu[z])))
            r += 0.050 * pli
            saillie[z] = np.where(ici, saillie[z] + 0.55 * pli, saillie[z])
        relief[z] = np.where(ici, r, relief[z])
        libre_d[z] = np.where(ici, dl if c.ourlet else 1e3, libre_d[z])
        couture_d[z] = np.where(ici, dc if c.ourlet else 1e3, couture_d[z])
        orne_d[z] = np.where(ici, do, orne_d[z])
    # normales : plis vus par le maillage léger, plus le relief des coutures
    couvert = plein & (tri_l >= 0)
    nl = unitaire(interpole(N, tl, tri_l, bar_l, couvert))
    tg = interpole(TG[:, :3], tl, tri_l, bar_l, couvert)
    tg = unitaire(tg - (tg * nl).sum(1, keepdims=True) * nl)
    sg = np.sign(interpole(TG[:, 3], tl, tri_l, bar_l, couvert) + 1e-9)
    bi = np.cross(nl, tg) * sg[:, None]
    w = nd[couvert]
    ts = np.column_stack([(w * tg).sum(1), (w * bi).sum(1), np.maximum((w * nl).sum(1), 0.15)])
    nt = np.zeros((T, T, 3))
    nt[..., 2] = 1
    nt[couvert] = unitaire(ts)
    gy, gx = np.gradient(gaussian_filter(relief, 0.6))
    nt[..., 0] -= gx * ech * nt[..., 2]
    nt[..., 1] += gy * ech * nt[..., 2]                        # v monte quand la ligne descend
    nt = unitaire(nt)
    # couleur
    coul, rug, met = np.zeros((T, T, 3)), np.ones((T, T)), np.zeros((T, T))
    large, moyen, fin = _bruit(g, (T, T), 7 * ech), _bruit(g, (T, T), 2.0 * ech), _bruit(g, (T, T), 0.35 * ech)
    for k, (c, n, tri, _) in enumerate(pieces):
        m = plein & (piece == k)
        if not m.any():
            continue
        t1 = np.array(c.teinte)
        o = libre_d[m]
        q = motif(c.motif, uu[m], vv[m], orne_d[m]) if c.motif else np.zeros(m.sum())
        t2 = np.array(c.teinte2 if c.teinte2 is not None else t1)
        b = t1 * (1 - q[:, None]) + t2 * q[:, None]
        e = ETOFFES[c.etoffe]
        usage = 0.055 * large[m] + 0.045 * moyen[m] + 0.02 * fin[m]
        b = b * np.clip(1 + usage, 0.6, 1.5)[:, None]
        gris = b.mean(1, keepdims=True)
        pale = np.clip(0.55 * np.exp(-o / 0.5) + 0.35 * np.exp(-np.abs(couture_d[m] - 0.55) / 0.3), 0, 1) * 0.35
        b = b + pale[:, None] * (0.55 * gris + 0.45 * b + 0.05 - b)            # bords et coutures usés
        # les crêtes des plis s'éclaircissent à force de frotter, la crasse reste au creux
        sa = saillie[m]
        cuir = c.etoffe == "cuir"
        crete = np.clip(sa * (1.1 if cuir else 0.7) + 0.16 * moyen[m] * cuir, 0, 1) * (0.55 if cuir else 0.28)
        b = b + crete[:, None] * (1.55 * b + 0.035 - b)
        b = b * (1 - np.clip(-sa, 0, 1) * (0.42 if cuir else 0.22))[:, None]
        cr = np.exp(-(couture_d[m] / 0.12) ** 2) * 0.5
        b = b * (1 - cr)[:, None]
        s = np.clip((52 - haut_[m]) / 52, 0, 1) ** 1.6 * np.clip(0.55 + 0.35 * moyen[m] + 0.25 * large[m], 0, 1.2) * salissure
        s = np.clip(s * (1.25 if c.etoffe == "cuir" else 0.9), 0, 0.78)
        b = b * (1 - s)[:, None] + BOUE * s[:, None]
        r = e.rugosite + 0.05 * moyen[m] + 0.10 * s + (0.16 * crete + 0.08 * np.clip(large[m], -1, 1) if cuir else 0.0)
        if usure is not None:
            b, r = usure(c, lieu[m[plein]], nd[m], b, r, large[m], moyen[m], fin[m])
        b = b * (0.70 + 0.30 * jour[m])[:, None]
        if c.metal:
            im_ = np.zeros((T, T), bool)
            ids = np.zeros(len(P), np.int32)
            ids[dec[k]:dec[k + 1]] = c.ilot
            im_[plein] = np.isin(ids[td[tri_d[plein], 0]], c.metal)
            metal = im_[m]
            b = np.where(metal[:, None], np.array([0.60, 0.42, 0.18]) * np.clip(1 + 0.15 * moyen[m], 0.5, 1.3)[:, None], b)
            r = np.where(metal, 0.38 + 0.10 * np.clip(moyen[m], -1, 2), r)
            met[m] = metal * 1.0
        coul[m], rug[m] = b, r
    orm = np.dstack([jour, np.clip(rug, 0.05, 1), met])
    atlas = Atlas(_etale(np.clip(coul, 0, 1), plein), unitaire(_etale(nt, plein)) * VERS_BAS, _etale(orm, plein), ech)
    # maillage
    M = None
    for k, (c, n, tri, t) in enumerate(pieces):
        e = ETOFFES[c.etoffe]
        v, nn, src, tt = c.x[c.soude], n[c.soude], np.arange(len(c.p)), t
        gl, gp = np.zeros((len(c.p), 2)), np.zeros((len(c.p), 2))
        if c.ourlet:
            h = replie(c, n, t, plans=(PX[k] / ech, c.p))
            if h is not None:
                v2, n2, s2, t2, (g1, g2) = h
                gl, gp = np.concatenate([gl, g1]), np.concatenate([gp, g2])
                tt = np.concatenate([t, t2 + len(v)])
                v, nn, src = np.concatenate([v, v2]), np.concatenate([nn, n2]), np.concatenate([src, s2])
        uvk = uv[dec[k]:dec[k + 1]][src] + gl * [ech / T, -ech / T]
        col = np.column_stack([np.full(len(v), (e.rang * 16 + 8) / 255), np.full(len(v), (c.fente * 64 + 32) / 255), np.ones(len(v)), np.ones(len(v))])
        W_ = c.os[c.soude][src]
        m = Morceau(v, nn, uvk, (c.p[src] + gp) / e.cote, col, W_, tt).compact()
        M = m if M is None else M + m
    return M, atlas


# ---- peau ---------------------------------------------------------------------------------------------------------------
@dataclass
class Traits:
    """Poils peints à même la peau (sourcils, barbe rase, naissance des cheveux) : racines, directions, longueurs en cm."""
    p: np.ndarray
    d: np.ndarray
    l: np.ndarray
    teinte: tuple
    epais: float = 0.035
    force: float = 0.85


@dataclass
class Grains:
    """Petites taches rondes : rousseur, vieillesse, grains de beauté. Centres et rayons en cm ; `teinte` multiplie la peau."""
    p: np.ndarray
    r: np.ndarray
    teinte: tuple
    force: np.ndarray


def _vers_image(p, x, px, t):
    """Où tombent des points de la peau dans l'image dépliée : (pixels, cm → pixels (n, 2, 3), pixels par cm)."""
    from scipy.spatial import cKDTree
    c = x[t].mean(1)
    _, k = cKDTree(c).query(p, k=min(6, len(c)))
    a, b, e = x[t[k, 0]], x[t[k, 1]], x[t[k, 2]]
    n = np.cross(b - a, e - a)
    w = p[:, None] - a
    j = np.stack([b - a, e - a], -1)                            # (n, k, 3, 2)
    inv = np.linalg.pinv(j, rcond=1e-4)
    uv = np.einsum("nkij,nkj->nki", inv, w)
    hors = np.maximum(0, -uv).sum(-1) + np.maximum(0, uv.sum(-1) - 1)
    h = np.abs((w * n).sum(-1)) / np.maximum(np.linalg.norm(n, axis=-1), 1e-9)
    m = np.argmin(hors * 2 + h, 1)
    r = np.arange(len(m))
    k, inv = k[r, m], inv[r, m]
    q0, q1, q2 = px[t[k, 0]], px[t[k, 1]], px[t[k, 2]]
    J = np.stack([q1 - q0, q2 - q0], -1) @ inv
    return q0 + np.einsum("nij,nj->ni", J, p - x[t[k, 0]]), J, float(np.median(np.linalg.norm(J, axis=(1, 2)))) / np.sqrt(2)


def _trace(traits: Traits, x, px, t, W, H, graine):
    """Dessine les poils dans l'image dépliée. Renvoie (couverture, nuance)."""
    o, J, ech = _vers_image(traits.p, x, px, t)
    d = np.einsum("nij,nj->ni", J, traits.d)
    l = np.linalg.norm(d, axis=1, keepdims=True)
    d = d / np.maximum(l, 1e-6) * np.minimum(l, 1.6 * ech) * traits.l[:, None]
    g = np.random.default_rng(graine)
    nor = np.stack([-d[:, 1], d[:, 0]], -1) * g.normal(0, 0.10, (len(d), 1))
    S, al, nu = 2, np.zeros((H * 2, W * 2), np.uint8), np.zeros((H * 2, W * 2), np.uint8)
    larg = traits.epais * ech * S
    for i in np.argsort(g.random(len(o))):
        v, f = int(g.integers(60, 255)), int(255 * np.clip(g.normal(0.9, 0.12), 0.4, 1) * min(1.0, 0.35 + larg))
        pts = [o[i], o[i] + 0.5 * d[i] + nor[i], o[i] + d[i]]
        for a_, b_, z in ((0, 1, 1.0), (1, 2, 0.6)):
            A, B = (tuple(np.round(pts[z_] * S * 16).astype(int).tolist()) for z_ in (a_, b_))
            e_ = max(1, int(round(larg * (1 if a_ == 0 else 0.7))))
            cv2.line(al, A, B, int(f * z), e_, cv2.LINE_AA, 4)
            cv2.line(nu, A, B, v, e_, cv2.LINE_AA, 4)
    al, nu = (cv2.resize(z, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255 for z in (al, nu))
    return al, np.clip(nu / np.maximum(al, 0.05), 0, 1)


def _seme(grains: Grains, x, px, t, W, H, graine) -> np.ndarray:
    """Couverture (H, W) des taches rondes, aux bords un peu irréguliers."""
    o, _, ech = _vers_image(grains.p, x, px, t)
    g, S, al = np.random.default_rng(graine), 2, np.zeros((H * 2, W * 2), np.float32)
    for c, r, f in zip(o, grains.r * ech * S, grains.force):
        for _ in range(3):
            q = np.round((c * S + g.normal(0, 0.28 * r, 2)) * 16).astype(int)
            m = max(int(round(r * g.uniform(0.62, 0.95) * 16)), 8)
            x0, y0 = max(int(c[0] * S - 2 * r - 4), 0), max(int(c[1] * S - 2 * r - 4), 0)
            bout = al[y0:int(c[1] * S + 2 * r + 5), x0:int(c[0] * S + 2 * r + 5)]
            if bout.size:
                z = np.zeros_like(bout)
                cv2.circle(z, tuple((q - [x0 * 16, y0 * 16]).tolist()), m, float(f), -1, cv2.LINE_AA, 4)
                np.maximum(bout, z, out=bout)
    return gaussian_filter(cv2.resize(al, (W, H), interpolation=cv2.INTER_AREA), 0.6)


@dataclass
class Peinture:
    """Ce qu'on ajoute à la peau : ombre des cheveux, de la barbe, rougeurs, saleté. Par sommet du corps."""
    cheveux: np.ndarray
    barbe: np.ndarray
    teinte: tuple
    force_barbe: float = 0.0
    hale: float = 0.0             # peau tannée par le vent
    sale: float = 0.0
    traits: tuple = ()
    taches: tuple = ()            # (par sommet 0-1, teinte, force) : fusain, farine, encre
    bas: tuple | None = None      # (par sommet 0-1, teinte) : bas tricotés sous une robe
    grains: tuple = ()
    rides: tuple = ()             # (Traits, creux) : la couleur s'assombrit au fond, le relief suit
    paupieres: np.ndarray | None = None      # où effacer le maquillage de la photo
    finesse: np.ndarray | None = None        # finesse voulue de l'image, par sommet : le visage et les mains d'abord
    mains: object = None                     # retouche calculée en trois dimensions (voir mains.py)


def _teint(c, plein):
    """Ramène un teint trop rouge vers celui d'une vraie peau. Mesuré en lumière linéaire, une peau claire renvoie environ
    1,9 fois plus de rouge que de vert, une peau sombre 2,2 fois ; certaines photos libres de droits vont jusqu'à 5."""
    med = np.median(c[plein], axis=0) + 1e-5
    lum = float(med @ [0.2126, 0.7152, 0.0722])
    rv, vb = np.interp(lum, [0.04, 0.25], [2.2, 1.9]), 1.55
    g = max(med[0] / med[1] / rv, 1.0) ** 0.9
    b = g * max(med[1] / med[2] / vb, 1.0) ** 0.7
    k = np.array([1.0, g, b])
    apres = float((med * k) @ [0.2126, 0.7152, 0.0722])
    return c * k * ((lum if lum > 0.13 else 0.5 * lum + 0.065) / apres)      # mesurées, les peaux les plus sombres renvoient 7 à 9 % de la lumière


def cuit_peau(v, n, f, fuv, vt, garde, source, peinture: Peinture, jour, W=1024, H=2048, graine=0, rouge=None):
    """Découpe, range et repeint la peau visible. `garde` : quadrilatères gardés. Renvoie (coins, uv, triangles, Atlas).

    `coins` : sommet du corps pour chaque sommet du maillage ; les triangles ne sont pas encore allégés.
    """
    f, fuv = f[garde], fuv[garde]
    q = np.stack([f, fuv], -1).reshape(-1, 2)
    u, inv = np.unique(q, axis=0, return_inverse=True)
    inv = inv.reshape(-1, 4)
    t = np.concatenate([inv[:, [0, 1, 2]], inv[:, [0, 2, 3]]])
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
    coins, s_uv = u[:, 0], vt[u[:, 1]]
    S = source.shape[0]
    spx = np.column_stack([s_uv[:, 0] * S, (1 - s_uv[:, 1]) * S])
    from .maille import _composantes
    il = _composantes(len(u), t)
    ids = np.unique(il)
    boite = [(spx[il == i].min(0), spx[il == i].max(0)) for i in ids]
    f_ = np.ones(len(ids))
    if peinture.finesse is not None:                            # chaque îlot reçoit la finesse que son morceau de corps mérite
        x3 = v[coins]
        a3 = 0.5 * np.linalg.norm(np.cross(x3[t[:, 1]] - x3[t[:, 0]], x3[t[:, 2]] - x3[t[:, 0]]), axis=1)
        a2 = aire_plane(spx, t)
        k_ = np.searchsorted(ids, il[t[:, 0]])
        som = lambda q: np.bincount(k_, q, len(ids))
        f_ = som(a3 * peinture.finesse[coins][t].mean(1)) / np.maximum(som(a3), 1e-6) / np.sqrt(np.maximum(som(a2), 1e-3) / np.maximum(som(a3), 1e-6))
    ilots = []
    for i, (a, _), q in zip(ids, boite, f_):
        m = np.flatnonzero(il == i)
        rang = np.zeros(len(il), int)
        rang[m] = np.arange(len(m))
        ilots.append(((spx[m] - a) * q, rang[t[il[t[:, 0]] == i]]))
    ech, places = range_formes(ilots, W, H)
    px = np.zeros_like(spx)
    for i, p in zip(ids, places):
        px[il == i] = p
    tri, bar = balaye(px, t, W, H, 2.0)
    plein = tri >= 0
    sm = np.zeros((H, W, 2), np.float32)
    sm[plein] = interpole(spx, t, tri, bar, plein)
    img = cv2.remap(source, sm[..., 0] - 0.5, sm[..., 1] - 0.5, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    c = lineaire(np.clip(img, 0, 1))
    c = _teint(_etale(c, plein), plein)
    lit = lambda x: (lambda r: (r.__setitem__(plein, interpole(np.asarray(x, float)[coins], t, tri, bar, plein)), r)[1])(np.zeros((H, W)))
    g = np.random.default_rng(graine)
    lum = c.mean(-1)
    fin, moyen = _bruit(g, (H, W), 2.0), _bruit(g, (H, W), 14)
    # grain de peau : les petits creux de la photo deviennent du relief
    rel = gaussian_filter(lum, 0.7) - gaussian_filter(lum, 6.0)
    rel = rel / (gaussian_filter(lum, 20) + 1e-3)
    rel = np.clip(rel * min(1.0, 0.026 / max(float(rel[plein].std()), 1e-4)), -0.12, 0.12)      # une photo plus bruitée ne fait pas une peau de cuir
    if peinture.paupieres is not None:
        m = np.clip(lit(peinture.paupieres), 0, 1)[..., None]
        bas_ = np.dstack([gaussian_filter(c[..., k], 7) for k in range(3)])
        c = c * (1 + m * (np.clip(np.median(c[plein], axis=0) * 0.97 / np.maximum(bas_, 1e-4), 0.85, 2.0) - 1))
    creux = np.zeros((H, W))
    for z, (tr, f) in enumerate(peinture.rides):
        al, nu = _trace(tr, v[coins], px, t, W, H, graine + 7 * z)
        creux = np.maximum(creux, gaussian_filter(al * (0.55 + 0.45 * nu), 1.1) * f * plein)
    rel = rel - 0.20 * creux
    che, bar_ = lit(peinture.cheveux), lit(peinture.barbe)
    masque = np.clip(che + bar_, 0, 1)
    pt = np.array(peinture.teinte)
    k = np.clip(che * (0.78 + 0.10 * fin + 0.05 * moyen), 0, 0.94)[..., None]
    c = c * (1 - k) + (0.14 * c + 0.70 * pt) * k
    if peinture.force_barbe > 0:
        k = np.clip(bar_ * peinture.force_barbe * (0.75 + 0.28 * fin), 0, 0.85)[..., None]
        c = c * (1 - k) + (0.35 * c + 0.45 * pt) * k
    c = c * (1 - creux[..., None] * np.array([0.20, 0.34, 0.38]))
    for z, gr in enumerate(peinture.grains):
        al = (_seme(gr, v[coins], px, t, W, H, graine + 13 * z) * plein)[..., None]
        c = c * (1 - al * (1 - np.array(gr.teinte)))
    poil_ = np.zeros((H, W))
    for z, tr in enumerate(peinture.traits):
        al, nu = _trace(tr, v[coins], px, t, W, H, graine + 31 * z)
        k = (al * tr.force * plein)[..., None]
        c = c * (1 - k) + (np.array(tr.teinte) * (0.45 + 0.75 * nu)[..., None] + 0.06 * c) * k
        poil_ = np.maximum(poil_, k[..., 0])
    for m_, col, fo in peinture.taches:
        k = np.clip(lit(m_) * fo * (0.55 + 0.45 * moyen + 0.35 * fin), 0, 0.92)[..., None]
        c = c * (1 - k) + np.array(col) * k
    if peinture.hale:
        c = c * (1 - peinture.hale * np.array([0.10, 0.22, 0.34]))
    if rouge is not None:
        k = np.clip(lit(rouge), 0, 1)[..., None]
        c = c * (1 - k * np.array([0.00, 0.22, 0.20]))
    if peinture.sale:
        k = np.clip(peinture.sale * (0.5 + 0.5 * moyen), 0, 0.5)[..., None]
        c = c * (1 - k) + BOUE * 1.4 * k
    laine = np.zeros((H, W))
    if peinture.bas is not None:
        laine = np.clip(lit(peinture.bas[0]) * 1.5 - 0.25, 0, 1)
        k = laine[..., None]
        c = c * (1 - k) + np.array(peinture.bas[1]) * (1 + 0.10 * fin + 0.10 * moyen)[..., None] * k
    jr = lit(jour)
    jr[~plein] = 1
    rel = rel * (1 - 0.7 * masque)
    rug = np.clip(0.50 - 0.5 * rel + 0.04 * moyen + 0.12 * np.maximum(masque, poil_), 0.3, 0.9)
    if peinture.mains is not None:
        champ3 = lambda q: (lambda r: (r.__setitem__(plein, interpole(np.asarray(q, float)[coins], t, tri, bar, plein)), r)[1])(np.zeros((H, W, 3)))
        c, rel, rug = peinture.mains(champ3(v), unitaire(champ3(n) + 1e-9), plein, lit, c, rel, rug)
    c = _etale(c * (0.72 + 0.28 * jr)[..., None], plein)        # au-delà des coutures, la couleur retouchée continue : sinon un trait se dessine
    rel = _etale(rel[..., None], plein)[..., 0]
    gy, gx = np.gradient(rel * 2.4 + 0.012 * fin)
    nt = unitaire(np.dstack([-gx, gy, np.ones((H, W))]))
    rug = rug * (1 - laine) + 0.88 * laine
    atlas = Atlas(np.clip(c, 0, 1), _etale(nt, plein) * VERS_BAS, _etale(np.dstack([jr, rug, np.zeros((H, W))]), plein), ech)
    return coins, np.column_stack([px[:, 0] / W, 1 - px[:, 1] / H]), t, atlas
