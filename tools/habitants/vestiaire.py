"""Vestiaire d'Oréa : chaque vêtement est un patron taillé aux mesures de qui le porte.

Repère des patrons : u vers la droite, v vers le haut, vus de l'extérieur du vêtement. Pour les pièces du
tronc, v est directement la hauteur au-dessus du sol.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import gaussian_filter1d

from .champ import Champ
from .etoffe import CALME, LAINE, LIN, Drape, Etape, Matiere
from .mesures import Mesures
from .patrons import Ouvrage, courbe, longueur
from .squelette import unitaire


@dataclass
class Vetement:
    """Une étoffe posée : particules soudées, triangles, et le patron qui sert de dépliage."""

    nom: str
    x: np.ndarray            # (n, 3) cm
    tri: np.ndarray          # (m, 3) indices soudés
    coins: np.ndarray        # (m, 3) indices du patron, même ordre que tri
    patron: np.ndarray       # (p, 2) cm
    soude: np.ndarray        # (p,) patron → soudé
    groupe: np.ndarray       # (p,) numéro de pièce
    pieces: list[str]
    matiere: Matiere
    drape: Drape
    ouvrage: Ouvrage | None = None


def coud(o: Ouvrage, nom: str, matiere: Matiere, champ: Champ, cordons=(), etapes=CALME, epingles=None, plaques=(), fronce=3.4, **k) -> Vetement:
    """Assemble, fixe les épingles, tend les cordons et laisse tomber l'étoffe."""
    o.assemble()
    d = Drape(o.x0, o.tri, o.repos2, o.groupe, matiere, champ, coins=o.coins, p2=o.patron, epingles=epingles(o) if epingles else None)
    for chaine, l, s, ferme in cordons:
        d.cordon(chaine(o), l, s, ferme, fronce)
    for points, distance in plaques:
        d.plaque(points(o), distance)
    d.lance(etapes, **k)
    return Vetement(nom, d.x, o.tri, o.coins, o.patron, o.soude, o.groupe_coin, [p.nom for p in o.pieces], matiere, d, o)


# ---- poses de départ ------------------------------------------------------------------------------
def autour_du_tronc(m: Mesures, avant: bool, demi, z_aisselle: float, z_epaule: float, marge: float = 1.2):
    """Enroule une pièce autour du tronc ; `demi(z)` : demi-largeur du patron à cette hauteur.

    L'ampleur part vers l'avant et l'arrière, jamais vers les côtés : sinon le tissu commence dans les bras.
    """
    s = 1.0 if avant else -1.0

    def f(p):
        u, z = p[:, 0], p[:, 1]
        a, yf, yb = m.section(np.minimum(z, z_aisselle))
        yc = 0.5 * (yf + yb)
        g = np.maximum(demi(z), 1e-3)
        larg = a + marge
        prof = np.maximum(0.5 * (yb - yf) + marge, np.sqrt(np.maximum(2 * (2 * g / np.pi) ** 2 - larg ** 2, 0.0)))
        prof = np.minimum(prof, 0.5 * (yb - yf) + 9.0)
        t = np.clip(u / g, -1, 1) * np.pi / 2
        x, y = larg * np.sin(t), -prof * np.cos(t) * s
        # au-dessus des aisselles, devant et dos se rejoignent sur l'épaule
        h = np.clip((z - z_aisselle) / max(z_epaule - z_aisselle, 1e-3), 0, 1)
        x = x * (1 - h) + np.clip(u, -g, g) * h
        y = y * np.sqrt(np.maximum(1 - h ** 2, 0.0)) + yc * (1 - h) + 0.5 * h
        return np.column_stack([s * x, y, z + 1.0 * h])

    return f


def autour_du_bras(m: Mesures, cote: str, largeur, depart: float = 0.0, marge: float = 1.0):
    """Tube autour du bras : v = 0 à la tête de manche, négatif vers la main."""
    e, k, w, (r0, r1, r2) = m.bras(cote)
    axe = np.array([e, k, w, w + (w - k)])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(axe, axis=0), axis=1))])

    def f(p):
        t = -p[:, 1] + depart
        c = np.column_stack([np.interp(t, s, axe[:, i]) for i in range(3)])
        av = t < 0
        c[av] += t[av, None] * unitaire(k - e)
        c2 = np.column_stack([np.interp(t + 2.0, s, axe[:, i]) for i in range(3)])
        c1 = np.column_stack([np.interp(t - 2.0, s, axe[:, i]) for i in range(3)])
        d = unitaire(c2 - c1)
        dehors = np.array([1.0 if cote == "l" else -1.0, 0.0, 0.35])
        o = unitaire(dehors - (d @ dehors)[:, None] * d)
        tg = np.cross(-d, o)
        # au ras du bras : l'ampleur se déploiera ensuite, sans jamais commencer dans le tronc
        r = np.interp(t, [s[1] * 0.45, s[1] * 0.95, s[2]], [r0, r1, r2]) + marge
        a = p[:, 0] / np.maximum(largeur(p[:, 1]), 1e-3) * 2 * np.pi
        return c + r[:, None] * (np.cos(a)[:, None] * o + np.sin(a)[:, None] * tg)

    return f


def encolure_ronde(demi: float, creux: float, n: int = 20) -> np.ndarray:
    """Demi-ellipse de (demi, 0) à (-demi, 0), passant par (0, -creux)."""
    a = np.linspace(0, np.pi, n + 1)
    return np.column_stack([demi * np.cos(a), -creux * np.sin(a) ** 0.9])


# ---- le haut du corps --------------------------------------------------------------------------------
def haut(m: Mesures, champ: Champ, nom="chemise", matiere=LIN, pas=1.0, aisance=22.0, bas=None, evase=4.0, epaule=4.0,
         encolure=(8.5, 7.5, 1.5), manche=1.0, poignet=20.0, large_manche=4.0, ceinture=None, ouvert=False, fente=0.0,
         etapes=CALME, sans_manche=False, aisselle=3.0, fendu=0.0, raccourci=0.0, joint=(), ecart=0.5) -> Vetement:
    """Chemise, tunique, robe ou gilet, selon les longueurs.

    `aisance` : ce qu'on ajoute au tour de poitrine ; `bas` : hauteur de l'ourlet ; `epaule` : débord de l'épaule ;
    `encolure` : demi-largeur, creux devant, creux derrière ; `manche` : 1 = jusqu'au poignet, 0,5 = au coude ;
    `ceinture` : aisance laissée à la taille par la corde (None : pas de corde) ; `ouvert` : fendu devant, comme un manteau ;
    `fendu` : longueur de la fente d'encolure ; `raccourci` : ce que la manche laisse à un poignet rapporté.
    `joint` : hauteurs où les deux pans d'un vêtement ouvert sont boutonnés, à `ecart` cm l'un de l'autre.
    """
    e, k, w, (r_haut, r_coude, r_poignet) = m.bras("l")
    z_ais = e[2] - r_haut - 4.5 - aisselle
    tour_p = float(m.tour(np.linspace(z_ais - 8, z_ais, 5)).max())
    d_ais = (tour_p + aisance) / 4
    x_ep = e[0] + epaule
    z_cou = m.os("neck_01")[2] - 1.0
    z_ep = z_cou - 0.32 * (x_ep - encolure[0])
    bas = bas if bas is not None else m.os("thigh_l")[2] - 18
    d_bas = max(d_ais + evase, (float(m.tour(max(bas, m.os("calf_l")[2] + 20))) + aisance * 0.8) / 4)
    lar, cav, car = encolure

    def demi(z):
        return np.interp(z, [bas, z_ais, z_ep, z_cou], [d_bas, d_ais, x_ep, lar])

    o = Ouvrage(pas)
    for avant in (True, False):
        g, d = ("l", "r") if avant else ("r", "l")           # le dos se regarde de dos
        creux = cav if avant else car
        if ouvert and avant:
            continue
        cou = encolure_ronde(lar, creux) + [0, z_cou]
        tour_cou = [("cou", cou)]
        if avant and fendu:                                  # deux lisières à un centimètre, arrondies au bas
            j, y = 0.5, z_cou - creux
            tour_cou = [("cou_p", np.concatenate([cou[cou[:, 0] > j + 0.4], [[j, y]]])), ("fente_p", [(j, y), (j, y - fendu)]),
                        ("fente_b", [(j, y - fendu), (0.0, y - fendu - 0.6), (-j, y - fendu)]), ("fente_n", [(-j, y - fendu), (-j, y)]),
                        ("cou_n", np.concatenate([[[-j, y]], cou[cou[:, 0] < -j - 0.4]]))]
        cotes = [("ourlet", [(-d_bas, bas), (d_bas, bas)]),
                 (f"flanc_{g}", courbe((d_bas, bas), (d_ais, z_ais), 0.0)),
                 (f"bras_{g}", courbe((d_ais, z_ais), (x_ep, z_ep), 1.6)),
                 (f"epaule_{g}", [(x_ep, z_ep), (lar, z_cou)]),
                 *tour_cou,
                 (f"epaule_{d}", [(-lar, z_cou), (-x_ep, z_ep)]),
                 (f"bras_{d}", courbe((-x_ep, z_ep), (-d_ais, z_ais), 1.6)),
                 (f"flanc_{d}", courbe((-d_ais, z_ais), (-d_bas, bas), 0.0))]
        o.piece("devant" if avant else "dos", cotes, autour_du_tronc(m, avant, demi, z_ais, z_ep))
    if ouvert:
        j = 0.8                                                # les deux pans se touchent presque
        for c, sg in (("l", 1), ("r", -1)):
            pts = dict(a=(sg * j, bas), b=(sg * d_bas, bas), c=(sg * d_ais, z_ais), d=(sg * x_ep, z_ep), e=(sg * lar, z_cou), f=(sg * j, z_cou - cav))
            cotes = [("ourlet", [pts["a"], pts["b"]]), (f"flanc_{c}", [pts["b"], pts["c"]]), (f"bras_{c}", courbe(pts["c"], pts["d"], 1.6 * sg)),
                     (f"epaule_{c}", [pts["d"], pts["e"]]), ("cou", courbe(pts["e"], pts["f"], -lar * 0.30 * sg)), ("bord", [pts["f"], pts["a"]])]
            o.piece(f"devant_{c}", cotes, autour_du_tronc(m, True, demi, z_ais, z_ep))
    dev = (lambda c: f"devant_{c}") if ouvert else (lambda c: "devant")
    for c in "lr":
        for cote in ("flanc", "epaule"):
            o.coud((dev(c), f"{cote}_{c}"), ("dos", f"{cote}_{c}"), inverse=not (ouvert and c == "r"))
    cordons, plaques = [], []
    if not sans_manche:
        cap = longueur(courbe((d_ais, z_ais), (x_ep, z_ep), 1.6))
        l_bras = np.linalg.norm(k - e) + np.linalg.norm(w - k)
        l_manche = max((l_bras - epaule) * manche - raccourci, 10.0)
        h_cap = 5.0
        w_haut = 2 * np.sqrt(max(cap ** 2 - h_cap ** 2, 25.0)) * 0.99
        r_bas = r_poignet if manche > 0.75 else r_coude
        w_bas = max(2 * np.pi * (r_bas + 1.0) + large_manche, (poignet or 0.0) if manche > 0.75 else 0.0)

        def larg(v):
            return np.interp(v, [-l_manche, -h_cap, 0], [w_bas, w_haut, w_haut])

        for c in "lr":
            cotes = [("poignet", [(-w_bas / 2, -l_manche), (w_bas / 2, -l_manche)]),
                     ("dessous_p", courbe((w_bas / 2, -l_manche), (w_haut / 2, -h_cap), 0)),
                     ("tete_p", courbe((w_haut / 2, -h_cap), (0, 0), 0.8)),
                     ("tete_n", courbe((0, 0), (-w_haut / 2, -h_cap), 0.8)),
                     ("dessous_n", courbe((-w_haut / 2, -h_cap), (-w_bas / 2, -l_manche), 0))]
            o.piece(f"manche_{c}", cotes, autour_du_bras(m, c, larg, depart=epaule))
            o.coud((f"manche_{c}", "dessous_p"), (f"manche_{c}", "dessous_n"), inverse=True)
            pa, pb = ("dos", dev(c)) if c == "l" else (dev(c), "dos")
            # tete_p va de l'aisselle au sommet, tete_n du sommet à l'aisselle
            o.coud((f"manche_{c}", "tete_p"), (pa, f"bras_{c}"), inverse=_sens(pa, c, ouvert, True))
            o.coud((f"manche_{c}", "tete_n"), (pb, f"bras_{c}"), inverse=_sens(pb, c, ouvert, False))
            if manche > 0.75 and poignet and poignet < w_bas - 0.5:
                cordons.append((lambda o, c=c: o.bord(f"manche_{c}", "poignet"), poignet, 0.0, False))
    if ouvert:                                                 # un bouton tient les deux pans : l'étoffe se tend autour, et le devant se ferme vraiment
        for z in joint:
            cordons.append((lambda o, z=z: np.array([o.ligne(f"devant_{c}", (sg * 0.8, z), (sg * 0.8, z))[0] for c, sg in (("r", -1), ("l", 1))]), ecart, 0.0, False))
    if ceinture is not None:
        z_t = m.taille()
        l_t = float(m.tour(z_t)) + 2 * np.pi * (matiere.epaisseur + 0.2) + ceinture

        def taille(o):
            dos = o.ligne("dos", (-demi(z_t), z_t), (demi(z_t), z_t))          # de la gauche à la droite de qui le porte
            if ouvert:
                av = np.concatenate([o.ligne("devant_r", (-demi(z_t), z_t), (-0.8, z_t)), o.ligne("devant_l", (0.8, z_t), (demi(z_t), z_t))])
            else:
                av = o.ligne("devant", (-demi(z_t), z_t), (demi(z_t), z_t))
            return np.concatenate([av, dos])

        cordons.append((taille, l_t, 0.0, True))
        plaques.append((lambda o: np.unique(np.concatenate([_bande(o, p, z_t, 1.3) for p in o.par_nom if not p.startswith("manche")])), matiere.epaisseur + 0.9))
    return coud(o, nom, matiere, champ, cordons, etapes, plaques=plaques)


def _bande(o: Ouvrage, piece: str, v: float, demi: float) -> np.ndarray:
    """Particules d'une pièce à moins de `demi` cm de la hauteur v du patron."""
    p = o.par_nom[piece]
    d = sum(len(q.points) for q in o.pieces[: o.pieces.index(p)])
    return o.soude[d + np.nonzero(np.abs(p.points[:, 1] - v) < demi)[0]]


def _sens(piece: str, c: str, ouvert: bool, monte: bool) -> bool:
    """L'emmanchure est parcourue de l'aisselle à l'épaule, ou l'inverse, selon la pièce : on coud toujours aisselle sur aisselle."""
    if piece == "dos":
        vers_haut = c == "r"
    elif ouvert:
        vers_haut = True
    else:
        vers_haut = c == "l"
    return vers_haut != monte


# ---- le bas du corps -----------------------------------------------------------------------------------
def braies(m: Mesures, champ: Champ, nom="braies", matiere=LIN, pas=1.0, aisance=14.0, bas=None, bas_large=8.0, serre_bas=None,
           haut_taille=3.0, etapes=CALME) -> Vetement:
    """Pantalon large à quatre pièces. `bas` : hauteur de l'ourlet ; `serre_bas` : tour du lien à la cheville (None : libre)."""
    h, g, f = m.jambe("l")
    z_t = m.taille() - 4.0
    entre = m.tronc[np.abs(m.tronc[:, 0]) < 0.9]
    z_f = float(entre[entre[:, 2] > g[2]][:, 2].min()) - 1.5                  # la fourche, un peu sous le corps
    bas = f[2] + 3.0 if bas is None else bas
    hanches = float(m.tour(np.linspace(z_f, z_t, 12)).max())
    quart = (hanches + aisance) / 4
    fourche = 0.052 * hanches
    zs = np.linspace(bas, z_f, 12)
    rj = np.array([m.rayon_jambe("l", z) for z in zs])
    rj = np.maximum.accumulate(rj)                                            # un patron ne se resserre pas au genou
    cuisse = (quart * 2 + 2.2 * fourche) / 2                                  # largeur d'une pièce à la fourche
    demi_z = np.interp(zs, [bas, z_f], [0, 1]) ** 0.8
    large = np.maximum((1 - demi_z) * (np.pi * (rj[0] + 1) + bas_large) + demi_z * cuisse, np.pi * (rj + 0.9))
    axe = lambda z: np.column_stack([np.interp(z, [f[2], g[2], h[2]], [q[k] for q in (f, g, h)]) for k in range(2)])

    def pose(avant, cote):
        s, c = (1.0 if avant else -1.0), (1.0 if cote == "l" else -1.0)

        def p3(p):
            u, z = p[:, 0], p[:, 1]
            # jambe : demi-tube ; `i` va de 0 (entrejambe) à 1 (côté)
            l = np.interp(z, zs, large)
            dehors = u * s * c                                                 # positif vers l'extérieur du corps
            i = np.clip((dehors + x_int(z)) / np.maximum(l, 1e-3), 0, 1)
            a = axe(z)
            r = np.interp(z, zs, rj) + 1.1
            ang = (i - 0.5) * np.pi
            xj, yj = a[:, 0] + r * np.sin(ang), a[:, 1] - s * r * np.cos(ang)
            # bassin : quart d'ellipse
            A, yf, yb = m.section(np.maximum(z, z_f + 4))
            i2 = np.clip((dehors + x_int(z)) / (x_int(z) + quart - x0), 0, 1)
            xb, yb_ = (A + 1.1) * np.sin(i2 * np.pi / 2), 0.5 * (yf + yb) - s * (0.5 * (yb - yf) + 1.3) * np.cos(i2 * np.pi / 2)
            k = np.clip((z - z_f + 1.0) / 9.0, 0, 1)
            k = k * k * (3 - 2 * k)
            return np.column_stack([c * ((1 - k) * xj + k * xb), (1 - k) * yj + k * yb_, z])

        return p3

    x0 = quart * 0.46                                                          # le fil passe au milieu de la jambe
    x_int = lambda z: np.where(z > z_f, np.interp(z, [z_f, z_f + 5.0, z_f + 10.0], [x0 + fourche * 1.1, x0 + fourche * 0.25, x0]), np.interp(z, zs, large) * (x0 + fourche * 1.1) / cuisse)
    x_ext = lambda z: np.where(z > z_f, quart - x0, np.interp(z, zs, large) - x_int(z))
    o = Ouvrage(pas)
    zj = np.linspace(bas, z_f, 14)
    zb = np.linspace(z_f, z_t, 10)
    for avant in (True, False):
        for cote in "lr":
            sg = (1.0 if avant else -1.0) * (1.0 if cote == "l" else -1.0)
            xe = gaussian_filter1d(x_ext(np.concatenate([zj, zb[1:]])), 1.6, mode="nearest")        # une hanche ronde, sans bosse
            ext = np.column_stack([sg * xe, np.concatenate([zj, zb[1:]])])
            itj = np.column_stack([-sg * x_int(zj), zj])
            cen = np.column_stack([-sg * x_int(zb), zb])
            itj[-1] = cen[0]
            o.piece(f"{'av' if avant else 'ar'}_{cote}", [("ourlet", [itj[0], ext[0]]), ("cote", ext), ("taille", [ext[-1], cen[-1]]),
                                                         ("milieu", cen[::-1]), ("entrejambe", itj[::-1])], pose(avant, cote))
    for cote in "lr":
        o.coud((f"av_{cote}", "cote"), (f"ar_{cote}", "cote")).coud((f"av_{cote}", "entrejambe"), (f"ar_{cote}", "entrejambe"))
    o.coud(("av_l", "milieu"), ("av_r", "milieu")).coud(("ar_l", "milieu"), ("ar_r", "milieu"))
    tour = float(m.tour(z_t)) + 2 * np.pi * matiere.epaisseur + haut_taille

    def taille(o):
        # côté -> milieu dans chaque pièce : on enchaîne devant droit, devant gauche, dos gauche, dos droit
        return np.concatenate([o.bord("av_r", "taille"), o.bord("av_l", "taille")[::-1], o.bord("ar_l", "taille"), o.bord("ar_r", "taille")[::-1]])

    cordons = [(taille, tour, 0.0, True)]
    if serre_bas:
        for c in "lr":
            cordons.append((lambda o, c=c: np.concatenate([o.bord(f"av_{c}", "ourlet"), o.bord(f"ar_{c}", "ourlet")[::-1]]), serre_bas, 0.0, True))
    return coud(o, nom, matiere, champ, cordons[1:], etapes, epingles=lambda o: np.unique(taille(o)), fronce=2.6)


def jupe(m: Mesures, champ: Champ, nom="jupe", matiere=LIN, pas=1.0, ampleur=2.1, evase=14.0, bas=None, z_haut=None, etapes=None) -> Vetement:
    """Jupe froncée à la taille : `ampleur` fois le tour de taille, puis évasée."""
    z_t = (m.taille() - 1.0) if z_haut is None else z_haut
    bas = m.os("foot_l")[2] + 4.0 if bas is None else bas
    tour = float(m.tour(z_t)) + 2 * np.pi * (matiere.epaisseur + 0.35)
    haut_, bas_ = tour * ampleur / 4, tour * ampleur / 4 + evase
    A0, f0, b0 = m.section(z_t)

    def pose(avant):
        s = 1.0 if avant else -1.0

        def p3(p):
            u, z = p[:, 0], p[:, 1]
            A, yf, yb = m.section(z)
            A, yf, yb = np.maximum(A, A0), np.minimum(yf, f0), np.maximum(yb, b0)
            t = (z_t - z) / (z_t - bas)
            g = haut_ + (bas_ - haut_) * t
            i = np.clip(u / g, -1, 1) * np.pi / 2
            ec = matiere.epaisseur + 0.15 + 7.0 * np.minimum(t * 1.6, 1.0)
            return np.column_stack([s * (A + ec) * np.sin(i), 0.5 * (yf + yb) - s * (0.5 * (yb - yf) + ec) * np.cos(i), z])

        return p3

    o = Ouvrage(pas)
    for n, av in (("devant", True), ("dos", False)):
        o.piece(n, [("ourlet", [(-bas_, bas), (bas_, bas)]), ("p", [(bas_, bas), (haut_, z_t)]), ("taille", [(haut_, z_t), (-haut_, z_t)]), ("n", [(-haut_, z_t), (-bas_, bas)])], pose(av))
    o.coud(("devant", "p"), ("dos", "n"), inverse=True).coud(("devant", "n"), ("dos", "p"), inverse=True)
    etapes = etapes or (Etape(40, gravite=150.0, amorti=0.95, flexion=4.0, croit=(0.55, 1.0)), Etape(80, amorti=0.994), Etape(50, amorti=0.97))
    return coud(o, nom, matiere, champ, (), etapes, epingles=lambda o: np.concatenate([o.bord("devant", "taille"), o.bord("dos", "taille")]))


def rayon_libre(champ: Champ, centre, direction, ecart: float, depart=45.0) -> np.ndarray:
    """Distance au centre, dans chaque direction, du premier point à `ecart` cm des vêtements déjà portés."""
    c, d = np.broadcast_to(np.asarray(centre, float), np.shape(direction)), unitaire(direction)
    r = np.broadcast_to(np.asarray(depart, float), (len(d),)).copy()
    for _ in range(80):
        e = champ.lit(c + r[:, None] * d)
        e = np.where(e > 100.0, 2.0, e)                        # hors de la grille : on avance
        r = np.maximum(r - np.clip(0.85 * (e - ecart), 0.0, 2.5), 0.5)
    return r


def tablier(m: Mesures, champ: Champ, nom="tablier", matiere=LIN, pas=1.0, demi=17.0, ampleur=1.3, longueur_=52.0, bavette=0.0, z_haut=None) -> Vetement:
    """Tablier noué à la taille, posé par-dessus le reste ; `bavette` : hauteur du plastron (0 : sans).

    `demi` : demi-longueur de la ceinture couverte, mesurée en suivant le corps.
    """
    z_t = (m.taille() + 0.5) if z_haut is None else z_haut
    l, hp = demi * ampleur, 11.5
    ec = matiere.epaisseur + 0.15
    _, yf, yb = m.section(z_t)
    yc = 0.5 * (yf + yb)
    tab = np.radians(np.linspace(-120, 120, 97))
    dirs = np.column_stack([np.sin(tab), -np.cos(tab), np.zeros(len(tab))])
    anneau = rayon_libre(champ, (0.0, yc, z_t), dirs, ec, m.depart(z_t, dirs))[:, None] * dirs[:, :2]
    s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(anneau, axis=0), axis=1))])
    s_ -= np.interp(0.0, tab, s_)

    def pose(p):
        u, z = p[:, 0], p[:, 1]
        bas_ = np.clip((z_t - z) / 30.0, 0, 1)
        arc = np.where(z >= z_t, u, u * (demi / l) * (1 - 0.35 * bas_) + u * 0.35 * bas_)
        a = np.interp(arc, s_, tab)
        d = np.column_stack([np.sin(a), -np.cos(a), np.zeros(len(a))])
        r0 = np.interp(a, tab, np.linalg.norm(anneau, axis=1))
        r = rayon_libre(champ, np.column_stack([np.zeros(len(a)), np.full(len(a), yc), z]), d, ec, m.depart(z, d))
        r = np.where(z < z_t, np.maximum(r, r0) + 1.2 * bas_, r)
        r = np.where(np.abs(z - z_t) < 0.05, r0, r)
        return np.column_stack([r * d[:, 0], yc + r * d[:, 1], z])

    o = Ouvrage(pas)
    b = z_t - longueur_
    if bavette:
        bord_h = [(hp, z_t + bavette), (-hp, z_t + bavette)]
        cotes = [("ourlet", [(-l, b), (l, b)]), ("p", [(l, b), (l, z_t)]), ("lien_p", [(l, z_t), (hp, z_t + 1.0)]), ("bav_p", [(hp, z_t + 1.0), bord_h[0]]),
                 ("haut", bord_h), ("bav_n", [bord_h[1], (-hp, z_t + 1.0)]), ("lien_n", [(-hp, z_t + 1.0), (-l, z_t)]), ("n", [(-l, z_t), (-l, b)])]
    else:
        cotes = [("ourlet", [(-l, b), (l, b)]), ("p", [(l, b), (l, z_t)]), ("taille", [(l, z_t), (-l, z_t)]), ("n", [(-l, z_t), (-l, b)])]
    o.piece("tablier", cotes, pose)

    def epingles(o):
        if not bavette:
            return o.bord("tablier", "taille")
        return np.concatenate([o.bord("tablier", "haut"), o.ligne("tablier", (-l, z_t), (l, z_t))])

    etapes = (Etape(30, gravite=200.0, amorti=0.95, flexion=3.0), Etape(70, amorti=0.994), Etape(40, amorti=0.97))
    return coud(o, nom, matiere, champ, (), etapes, epingles=epingles)


# ---- épaules et tête ------------------------------------------------------------------------------------
def chale(m: Mesures, champ: Champ, nom="chale", matiere=LAINE, pas=1.1, demi=72.0, large=46.0, croise=-16.0, pointe=True) -> Vetement:
    """Châle posé sur les épaules, pointe dans le dos, deux bouts croisés sur la poitrine.

    `demi` : demi-longueur du bord qui suit le cou ; `large` : hauteur de la pointe ; `croise` : hauteur du nœud sous le cou.
    """
    cou = m.os("neck_01")
    zc = cou[2] - 1.0
    _, yf, _ = m.section(zc + croise)
    # chemin du bord haut, de la nuque au nœud
    dem = np.array([[0.0, cou[1] + 7.5, zc + 1.5], [6.5, cou[1] + 5.0, zc + 1.5], [9.5, cou[1] - 1.0, zc - 0.5], [8.0, cou[1] - 8.0, zc - 6.0], [2.0, yf - 2.0, zc + croise],
                    [-4.0, yf - 2.5, zc + croise - 12.0], [-7.0, yf - 2.5, zc + croise - 60.0]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(dem, axis=0), axis=1))])
    noeud = s[4]

    def pose(p):
        u, v = p[:, 0], p[:, 1]                                  # v : 0 au cou, négatif vers le bas
        a, sg = np.abs(u), np.sign(u) * -1.0                     # vu de dos : u > 0 est sa droite
        c = np.column_stack([np.interp(a, s, dem[:, k]) for k in range(3)])
        t = np.clip(a / noeud, 0, 1)
        ext = np.column_stack([np.sin(t * np.pi * 0.62), np.cos(t * np.pi * 0.62), np.zeros(len(a))])
        d = -v
        # la nappe glisse sur l'épaule puis tombe
        plat = 15.0 * np.sin(np.clip(t, 0, 1) * np.pi) + 3.0
        h = np.minimum(d, plat)
        q = c + h[:, None] * ext
        q[:, 2] -= 0.35 * h + np.maximum(d - plat, 0.0)
        q[:, 0] *= np.where(sg == 0, 1, sg)
        loin = champ.lit(q) < matiere.epaisseur + 0.3
        for _ in range(40):
            if not loin.any():
                break
            q[loin] += 0.5 * champ.pente(q[loin])
            loin = champ.lit(q) < matiere.epaisseur + 0.3
        return q

    o = Ouvrage(pas)
    l = demi
    bas = [(-l, -7.0), (-l * 0.5, -large * 0.55), (0, -large), (l * 0.5, -large * 0.55), (l, -7.0)] if pointe else [(-l, -large), (l, -large)]
    o.piece("chale", [("bas", bas), ("p", [bas[-1], (l, 0)]), ("cou", [(l, 0), (-l, 0)]), ("n", [(-l, 0), bas[0]])], pose)

    def epingles(o):
        p = o.par_nom["chale"]
        return o.soude[np.nonzero((np.abs(np.abs(p.points[:, 0]) - noeud) < 1.3) & (p.points[:, 1] > -3.5))[0]]

    etapes = (Etape(40, gravite=300.0, amorti=0.95, flexion=3.0), Etape(90, amorti=0.994), Etape(50, amorti=0.97))
    return coud(o, nom, matiere, champ, (), etapes, epingles=epingles)


def coiffe(tete: np.ndarray, champ: Champ, nom="fichu", matiere=LIN, pas=0.8, rayon=27.0, nuque=10.0, devant=1.2, serre=None, incline=24.0) -> Vetement:
    """Carré d'étoffe noué sur la nuque : un disque posé sur le crâne, serré par un lien.

    `tete` : sommets du crâne ; `nuque` : étoffe qui pend derrière le lien ; `incline` : pente du lien, du front à la nuque.
    """
    haut_ = tete[:, 2].max()
    zc = haut_ - 11.5
    bande = tete[np.abs(tete[:, 2] - zc) < 2.0]
    c = np.array([0.0, 0.5 * (bande[:, 1].min() + bande[:, 1].max()), zc])
    a = np.radians(incline)
    haut_t = np.array([0.0, np.sin(a), np.cos(a)])               # axe du crâne, penché vers l'arrière
    av = np.array([0.0, -np.cos(a), np.sin(a)])
    gau = np.array([1.0, 0.0, 0.0])
    lien = 15.2                                                  # longueur d'étoffe du sommet au lien

    def pose(p):
        r, ph = np.hypot(p[:, 0], p[:, 1]), np.arctan2(p[:, 0], -p[:, 1])
        b = r / lien * np.radians(92)
        d = np.sin(b)[:, None] * (np.cos(ph)[:, None] * av + np.sin(ph)[:, None] * gau) + np.cos(b)[:, None] * haut_t
        R = rayon_libre(champ, c, d, matiere.epaisseur + 0.15, 30.0)
        return c + R[:, None] * d

    n = 72
    ph = np.linspace(0, 2 * np.pi, n, endpoint=False)
    # devant, l'étoffe s'arrête juste sous le lien ; derrière, elle pend
    r = lien + devant + (nuque - devant) * np.clip((np.cos(ph - np.pi) - 0.35) / 0.65, 0, 1) ** 1.2
    bord = np.column_stack([r * np.sin(ph), -r * np.cos(ph)])
    o = Ouvrage(pas)
    o.piece("coiffe", [("a", bord[: n // 2 + 1]), ("b", np.concatenate([bord[n // 2:], bord[:1]]))], pose)

    def chaine(o):
        from scipy.spatial import cKDTree
        m2 = 4 * n
        q = np.column_stack([lien * np.sin(np.linspace(0, 2 * np.pi, m2, endpoint=False)), -lien * np.cos(np.linspace(0, 2 * np.pi, m2, endpoint=False))])
        i = o.soude[cKDTree(o.par_nom["coiffe"].points).query(q)[1]]
        return i[np.concatenate([[True], i[1:] != i[:-1]])]

    dirs = np.cos(ph)[:, None] * av + np.sin(ph)[:, None] * gau
    R = rayon_libre(champ, c, dirs, matiere.epaisseur, 30.0)
    anneau = c + R[:, None] * dirs
    tour = float(np.linalg.norm(anneau - np.roll(anneau, -1, axis=0), axis=1).sum())
    etapes = (Etape(40, gravite=100.0, amorti=0.93, flexion=3.0, serre=0.9), Etape(50, gravite=700.0, amorti=0.99), Etape(40, amorti=0.96))
    return coud(o, nom, matiere, champ, [(chaine, serre or tour + 0.4, 0.0, True)], etapes, fronce=2.0)


def pelerine(m: Mesures, champ: Champ, nom="pelerine", matiere=LAINE, pas=1.2, longueur_=34.0, ouvre=0.35, etapes=None) -> Vetement:
    """Courte cape ronde posée sur les épaules, fermée au cou, ouverte devant. `ouvre` : angle libre devant (radians)."""
    cou = m.os("neck_01")
    c0 = np.array([0.0, cou[1] + 0.5, cou[2] + 1.0])
    r0 = 9.0
    R = r0 + longueur_
    a0 = ouvre / 2
    part = 0.80                                                  # cône : moins d'un tour complet de patron

    def pose(p):
        r, t = np.hypot(p[:, 0], p[:, 1]), np.arctan2(p[:, 0], -p[:, 1]) / part
        # t = 0 dans le dos
        d = np.column_stack([-np.sin(t), np.cos(t) * 0.8, np.zeros(len(t))])
        s = r - r0
        larg = 15.0 * np.abs(np.sin(t)) + 7.0
        plat = np.minimum(s, larg)
        q = c0 + (r0 * 0.75 + plat)[:, None] * d
        q[:, 2] -= 0.38 * plat + np.maximum(s - larg, 0)
        for _ in range(60):
            e = champ.lit(q) < matiere.epaisseur + 0.3
            if not e.any():
                break
            q[e] += 0.5 * d[e] + [0, 0, 0.12]
        return q

    o = Ouvrage(pas)
    t = np.linspace(-np.pi + a0, np.pi - a0, 90) * part
    ext = np.column_stack([R * np.sin(t), -R * np.cos(t)])
    col = np.column_stack([r0 * np.sin(t), -r0 * np.cos(t)])
    o.piece("pelerine", [("ourlet", ext), ("p", [ext[-1], col[-1]]), ("cou", col[::-1]), ("n", [col[0], ext[0]])], pose)
    tour = 2 * np.pi * r0 * 0.78
    etapes = etapes or (Etape(40, gravite=250.0, amorti=0.95, flexion=3.0), Etape(90, amorti=0.994), Etape(40, amorti=0.97))
    return coud(o, nom, matiere, champ, [(lambda o: o.bord("pelerine", "cou"), tour, 0.0, True)], etapes)
