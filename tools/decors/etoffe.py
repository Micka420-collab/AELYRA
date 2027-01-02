"""Cordes, toiles, filets et cuir : tout ce qui se noue, se coud et sèche au vent."""
from __future__ import annotations

import numpy as np

from .bruits import Toile, lisse, mele
from .peinture import coul, creux, saillie
from .planche import Champs, bord_de

CORDE_S, CORDE_C, SILLON = coul(0.150, 0.091, 0.049), coul(0.430, 0.292, 0.176), coul(0.052, 0.031, 0.018)      # accordées à la corde de l'image du ponton
INDIGO, IVOIRE, GARANCE = coul(0.034, 0.053, 0.086), coul(0.420, 0.342, 0.232), coul(0.205, 0.026, 0.020)
JUTE, CRASSE = coul(0.215, 0.146, 0.076), coul(0.016, 0.013, 0.010)
CUIR_S, CUIR_C = coul(0.040, 0.018, 0.009), coul(0.125, 0.058, 0.028)


def corde(t: Toile, graine: int, tours: int, torons=4, brins=6, ton=1.0, gris=0.3, goudron=0.0, vert=0.0, use=0.5) -> Champs:
    """Tour complet d'un cordage. `tours` : nombre entier de tours sur la longueur, pour que la bande se referme.

    Les torons tournent dans un sens et leurs fils dans l'autre : vus de près, les fils courent presque dans l'axe de la corde.
    """
    u, v = t.x / t.l, t.y / t.h
    th = v - u * tours + 0.012 * t.fbm((0.30, 0.06), 2, 1)
    p = torons * th + 0.05 * t.fbm((0.11, 0.05), 2, 11)
    num = np.floor(p) % torons
    s = (p - np.floor(p)) * 2 - 1                                          # -1..1 en travers du toron
    # section vraie : des torons ronds, serrés l'un contre l'autre autour de l'axe
    R, q = t.h / (2 * np.pi), np.sin(np.pi / torons)
    rt, axe = R * q / (1 + q), R / (1 + q)
    phi = s * np.pi / torons
    haut = axe * np.cos(phi) + np.sqrt(np.clip(rt ** 2 - (axe * np.sin(phi)) ** 2, 0, None))
    fond = axe * np.cos(np.pi / torons)
    dome = np.clip((haut - fond) / (R - fond), 0, 1)
    creuse = 0.85 * (R - fond)
    lache = 0.55 * t.fbm((0.09, 0.035), 3, 2)
    f = brins * (0.5 * s + 0.62 * torons * (v + 0.35 * u * tours) + 0.06 * num) + lache
    fil = np.sqrt(np.clip(1 - (2 * (f - np.floor(f)) - 1) ** 2 * 0.96, 0, 1))
    ident = np.sin(12.9898 * (np.floor(f) % 64) + 78.233 * num) * 43758.5453
    ident = (ident - np.floor(ident)).astype(np.float32)
    fibre = t.fbm((0.020, 0.0009), 3, 3, 0.6, y=t.y + 0.30 * t.x)
    ouvert = lisse(t.fbm((0.045, 0.010), 3, 21), -0.20, 0.50) * (0.4 + 0.6 * ident)        # le trait entre deux fils s'ouvre et se referme
    fil = 1 - (1 - fil) * (0.30 + 0.70 * ouvert)
    relief = creuse * dome + 0.0056 * t.h * fil * (0.35 + 0.65 * dome) * (0.70 + 0.6 * ident) + 0.00014 * fibre
    ecrase = lisse(t.fbm((0.16, 0.08), 4, 4), 0.15, 0.65) * use               # là où la corde a frotté, les fils sont rasés
    relief -= 0.0035 * t.h * ecrase * fil
    o = creux(relief, t.densite, (0.0010, 0.0028, 0.0070), True)
    c = mele(CORDE_S, CORDE_C, np.clip(0.40 + 0.14 * fil + 0.32 * fibre + 0.30 * (ident - 0.5) + 0.12 * dome + 0.06 * (num - 1.5), 0, 1))
    c = c * (1 + 0.26 * t.fbm((0.35, 0.10), 3, 5))[..., None]
    c = mele(c, coul(0.265, 0.236, 0.190) * (0.74 + 0.36 * fil)[..., None], 0.8 * lisse(t.fbm((0.30, 0.09), 4, 6) + 0.3 * dome, 0.65 - 1.0 * gris, 1.2 - 0.9 * gris))
    c = mele(c, coul(0.520, 0.400, 0.260), 0.50 * ecrase * dome ** 2)
    rug = 0.90 - 0.05 * fil
    if vert:
        a = lisse(t.fbm((0.12, 0.06), 4, 7) + 0.5 * (1 - o), 0.7 - 1.2 * vert, 1.1 - 1.1 * vert)
        c = mele(c, coul(0.055, 0.075, 0.026) * (0.6 + 0.6 * fil)[..., None], 0.8 * a)
        rug = mele(rug, 0.55, a)
    if goudron:
        a = lisse(t.fbm((0.22, 0.08), 4, 8), 0.7 - 1.7 * goudron, 1.0 - 1.4 * goudron)
        c = mele(c, coul(0.022, 0.016, 0.012) * (0.7 + 0.6 * fil)[..., None], 0.94 * a)
        rug = mele(rug, 0.42, a)
    ombre = np.clip(0.55 * (1 - o) + 0.66 * (1 - lisse(dome, 0.0, 0.62)) + 0.10 * (1 - fil), 0, 1)
    c = c * (1 - 0.86 * ombre)[..., None] + SILLON * (0.30 * ombre)[..., None]
    # fibres échappées : de courts poils clairs, dans tous les sens, posés sur les torons
    for k, (a, b) in enumerate((((0.018, 0.012), 0.5), ((0.014, 0.016), -0.9), ((0.022, 0.009), 1.6))):
        poil = lisse(np.abs(t.fbm(a, 2, 9 + 20 * k, y=t.y + b * 0.25 * t.x)), 0.016, 0.004) * lisse(t.fbm(0.024, 2, 10 + 20 * k), 0.12, 0.30)
        c = mele(c, CORDE_C * 1.35 * (1 - 0.8 * goudron), 0.40 * poil * dome)
        relief += 0.00014 * poil * dome
    return Champs(relief, c * ton, np.clip(rug, 0.3, 0.98), 0.0, 1.0, np.minimum(o, 1 - 0.55 * ombre))


def toron(t: Toile, graine: int, tours=24, brins=13, ton=1.0) -> Champs:
    """Peau d'un seul toron, pour les gros cordages dont les torons sont modelés : des fils de caret ronds, serrés l'un contre l'autre.

    Le cordier tord les fils dans un sens et les torons dans l'autre, c'est ce qui empêche la corde de se défaire : vus du
    dehors, les fils courent donc droit dans l'axe de la corde, en travers du toron qu'ils composent (`tours` : à cinq degrés
    près, pour des torons qui font un tour tous les 4,5 rayons). Chaque fil a sa grosseur, son ton et sa rondeur ; un joint ne court jamais
    d'un bout à l'autre. La bande fait le tour du toron, v = 0 vers le dehors : ce côté-là est poli, l'autre garde la crasse.
    """
    u, v = t.x / t.l, t.y / t.h
    pente = t.y - t.x * tours * t.h / t.l                                                  # en travers des fils
    p = brins * (v - u * tours) + 1.10 * t.fbm((0.10, 0.026), 3, 1, y=pente) + 0.30 * t.fbm((0.020, 0.0100), 3, 2, y=pente)
    num = np.floor(p) % brins
    s = (p - np.floor(p)) * 2 - 1
    ident = np.sin(12.9898 * num + 4.1) * 43758.5453
    ident = (ident - np.floor(ident)).astype(np.float32)
    rond = np.sqrt(np.clip(1 - (0.97 * s) ** 2, 0, 1))                                     # le fil est un cylindre : sa lumière tourne, il n'est pas cerné d'un trait
    bord = lisse(np.abs(s), 0.62, 1.0)                                                     # 1 au joint de deux fils
    ouvert = lisse(t.fbm((0.022, 0.0095), 3, 12, y=pente) + 0.35 * (ident - 0.5), 0.02, 0.42)   # un joint sur trois bâille, sur deux à cinq centimètres
    serre = lisse(t.fbm((0.030, 0.0140), 3, 15, y=pente), 0.10, 0.55)                       # ailleurs deux fils se fondent l'un dans l'autre
    voile = sum(lisse(np.abs(t.fbm((0.030, 0.0045), 2, 40 + k, y=t.y + b * t.x)), 0.060, 0.010) for k, b in enumerate((0.10, -0.16, 0.34, -0.40))) / 2   # fibres fines couchées en travers
    tord = t.y - t.x * (tours - 11) * t.h / t.l                                            # torsion du fil sur lui-même : ses fibres reviennent dans l'autre sens
    brin = t.fbm((0.014, 0.0013), 4, 3, 0.66, y=tord + 0.0007 * t.fbm((0.020, 0.006), 2, 13))
    fin = t.fbm((0.0060, 0.00060), 2, 4, 0.6, y=tord)
    meche = t.fbm((0.038, 0.0048), 3, 14, 0.6, y=pente)                                    # paquets de fibres plus clairs ou plus sombres
    dehors = 0.5 + 0.5 * np.cos(2 * np.pi * v)
    use = lisse(dehors + 0.42 * t.fbm((0.085, 0.040), 4, 5), 0.62, 1.20)
    relief = 0.00115 * rond * (0.72 + 0.56 * ident) * (1 - 0.55 * serre) * (1 - 0.35 * use) - 0.00030 * bord * ouvert + 0.00034 * brin + 0.00020 * fin + 0.00014 * meche + 0.00014 * voile
    o = creux(relief, t.densite, (0.0008, 0.0022, 0.0050), True)
    c = mele(CORDE_S, CORDE_C, np.clip(0.50 + 0.42 * brin + 0.26 * fin + 0.22 * meche + 0.30 * (ident - 0.5) + 0.20 * (dehors - 0.5), 0, 1))
    c = c * (1 + 0.20 * t.fbm((0.30, 0.10), 3, 6))[..., None]
    c = mele(c, coul(0.300, 0.262, 0.208) * (0.90 + 0.22 * brin)[..., None], 0.50 * lisse(t.fbm((0.26, 0.08), 4, 7), 0.35, 0.95))     # grisé par le sel
    c = mele(c, coul(0.085, 0.052, 0.030), 0.45 * lisse(t.fbm((0.20, 0.07), 4, 8) + 0.35 * (0.5 - dehors), 0.45, 1.0))                # mains, goudron, vase
    c = mele(c, coul(0.560, 0.430, 0.285) * (0.94 + 0.16 * brin)[..., None], 0.46 * use)                                              # la crête, polie par les mains et le bois
    c = mele(c, CORDE_C * 1.12, 0.22 * voile)
    c = c * (1 - 0.10 * bord * (1 - serre) - 0.20 * bord * ouvert - 0.15 * np.clip(1 - o, 0, 1))[..., None]
    for k, (a, b) in enumerate((((0.016, 0.010), 0.55), ((0.020, 0.008), -0.35), ((0.012, 0.014), 1.3))):
        poil = lisse(np.abs(t.fbm(a, 2, 9 + 20 * k, y=t.y + b * 0.3 * t.x)), 0.018, 0.004) * lisse(t.fbm(0.022, 2, 10 + 20 * k), 0.10, 0.28)
        c = mele(c, CORDE_C * 1.35, 0.34 * poil)
        relief += 0.00018 * poil
    return Champs(relief, c * ton, np.clip(0.92 - 0.14 * use + 0.03 * brin, 0.3, 0.98), 0.0, 1.0, 1 - 0.6 * (1 - o))


def bout(t: Toile, graine: int, torons=4, ton=1.0) -> Champs:
    """Coupe d'un cordage : quatre torons serrés, faits de fils vus en bout."""
    x, y = 2 * t.x / t.longueur - 1, 2 * t.y / t.largeur - 1
    d, a = np.hypot(x, y), np.arctan2(y, x)
    k = np.round((a - 0.4) / (2 * np.pi / torons))
    ax = 0.4 + k * 2 * np.pi / torons
    e = np.hypot(x - 0.52 * np.cos(ax), y - 0.52 * np.sin(ax)) / 0.46
    f1, f2, ident = t.cellules(0.0042, 1, 0.8)
    fil = lisse(f2 - f1, 0.02, 0.30)
    dome = np.sqrt(np.clip(1 - np.minimum(e, 1) ** 2, 0, 1))
    relief = 0.0030 * dome + 0.0009 * fil * (0.6 + 0.6 * ident)
    c = mele(CORDE_S, CORDE_C * 1.15, np.clip(0.25 + 0.55 * fil + 0.4 * (ident - 0.5), 0, 1))
    c = c * (0.25 + 0.75 * lisse(e, 1.02, 0.80))[..., None] * (1 - 0.4 * lisse(d, 0.86, 1.0))[..., None]
    return Champs(relief, c * ton, np.full_like(d, 0.94), 0.0, 1.0, np.clip(0.4 + 0.6 * dome, 0, 1))


def broderie(t: Toile, graine: int) -> Champs:
    """Fil d'or terni par le sel, au passé plat : des points serrés qui traversent le motif, un peu en biais."""
    v = np.clip(t.y / t.largeur, 0, 1)
    p = (t.x + 0.45 * t.y) / 0.0021 + 0.35 * t.fbm((0.03, 0.02), 2, 1)
    f = p - np.floor(p)
    ident = np.sin(np.floor(p) * 12.9898) * 43758.5453
    ident = (ident - np.floor(ident)).astype(np.float32)
    fil = np.sqrt(np.clip(1 - (2 * f - 1) ** 2, 0, 1))
    bombe = np.sqrt(np.clip(1 - (2 * v - 1) ** 2, 0, 1))
    relief = 0.0011 * bombe + 0.00035 * fil * (0.7 + 0.6 * ident)
    c = mele(coul(0.150, 0.082, 0.026), coul(0.560, 0.370, 0.130), np.clip(0.15 + 0.55 * fil + 0.45 * (ident - 0.5) + 0.25 * bombe, 0, 1))
    terni = lisse(t.fbm((0.10, 0.03), 4, 2), -0.15, 0.45)
    c = mele(c, coul(0.300, 0.270, 0.210) * (0.6 + 0.5 * fil)[..., None], 0.62 * terni)
    use = lisse(t.fbm((0.05, 0.02), 3, 3), 0.42, 0.55)                    # ici le fil est parti : on voit la toile
    c = mele(c, coul(0.055, 0.045, 0.045), 0.8 * use)
    c = c * (0.55 + 0.45 * lisse(np.minimum(v, 1 - v), 0.0, 0.16))[..., None]
    return Champs(relief * (1 - 0.7 * use), c, mele(0.52, 0.85, np.maximum(terni * 0.7, use)), 0.35 * (1 - np.maximum(terni * 0.7, use)), 1.0, np.clip(0.55 + 0.45 * fil, 0, 1))


def tissage(t: Toile, fil=0.0019, graine=0, lache=0.0):
    """Armure toile : hauteur d'un fil sur deux, fils irréguliers. Rend (hauteur 0..1, chaîne visible, identité des fils)."""
    nu, nv = max(2, 2 * round(t.l / fil / 2)), 2 * round(t.h / fil / 2)
    x = t.x + 0.00045 * t.fbm((0.05, 0.03), 2, 90)
    y = t.y + 0.00045 * t.fbm((0.03, 0.05), 2, 91)
    a, b = x / t.l * nu, y / t.h * nv
    i, j = np.floor(a), np.floor(b)
    fa, fb = a - i - 0.5, b - j - 0.5
    pair = ((i + j) % 2) == 0
    rg = np.random.default_rng(graine + 77)
    gi, gj = rg.normal(0, 1, nu).astype(np.float32), rg.normal(0, 1, abs(int(nv)) + 64).astype(np.float32)
    ti, tj = gi[(i % nu).astype(int)], gj[j.astype(int) % len(gj)]
    pr = lambda f: np.sqrt(np.clip(1 - (2.05 * f) ** 2, 0, 1))
    ch = pr(fa) * (0.62 + 0.38 * np.cos(np.pi * fb) * np.where(pair, 1, -1))
    tr = pr(fb) * (0.62 + 0.38 * np.cos(np.pi * fa) * np.where(pair, -1, 1))
    dessus = ch * (1 + 0.10 * ti) > tr * (1 + 0.10 * tj)
    return np.maximum(ch * (1 + 0.10 * ti), tr * (1 + 0.10 * tj)), dessus, np.where(dessus, ti, tj)


def toile(t: Toile, graine: int, couleur, fil=0.0019, passe=0.5, sel=0.3, sale=0.3, couture=False, plis=1.0, motif=None, couleur_motif=None) -> Champs:
    """Toile à voile. `motif` : masque 0..1 imprimé ; `couture` : lé cousu à ses voisins par deux rangs de points."""
    h, dessus, idt = tissage(t, fil, graine)
    b = bord_de(t)
    froisse = t.cretes((0.20, 0.13), 4, 1, 0.55)
    relief = 0.00042 * h + plis * (0.0011 * froisse + 0.0016 * t.fbm((0.34, 0.16), 3, 2))
    c = np.asarray(couleur, np.float32) * np.ones((*t.x.shape, 1), np.float32)
    if motif is not None:
        m = motif * lisse(t.fbm((0.05, 0.05), 4, 3) + 0.35 * h, -0.75, -0.25)
        c = mele(c, np.asarray(couleur_motif, np.float32), m)
    c = c * (0.80 + 0.26 * h + 0.055 * idt + 0.05 * dessus)[..., None]
    c = c * (1 + 0.22 * t.fbm((0.33, 0.20), 4, 4))[..., None]
    lum = c @ coul(0.3, 0.5, 0.2)
    use = lisse(t.fbm((0.25, 0.14), 4, 5) + 0.65 * froisse, 0.55 - 0.8 * passe, 1.15 - 0.7 * passe)
    c = mele(c, (0.70 * c + 0.30 * lum[..., None] + 0.030) * 1.18, 0.50 * use)
    if sel:       # auréoles de sel : des lignes blanches fermées, là où l'eau de mer a séché
        s0 = t.fbm((0.42, 0.24), 4, 6)
        ligne = sum(np.exp(-((s0 - k) / 0.013) ** 2) for k in (0.05, 0.22)) + 0.45 * lisse(s0, 0.05, 0.22)
        c = mele(c, coul(0.40, 0.39, 0.37), np.clip(0.34 * sel * ligne * (0.5 + 0.8 * t.fbm(0.02, 3, 7)), 0, 0.5))
    if sale:
        d = lisse(t.fbm((0.30, 0.18), 5, 8), 0.30 - 0.5 * sale, 0.95 - 0.4 * sale)
        c = c * (1 - 0.55 * sale * d)[..., None]
    rug = np.full_like(h, 0.90)
    if couture:
        for k, y0 in enumerate((0.010, 0.027, t.largeur - 0.010, t.largeur - 0.027)):
            y = t.y - y0 - 0.0006 * t.fbm((0.09, 1.0), 2, 11 + k)
            pas = t.l / round(t.l / 0.0125)
            f = ((t.x + 0.004 * k) / pas) % 1.0
            pt = (1 - lisse(np.abs(y), 0.0009, 0.0017)) * lisse(np.minimum(f, 0.72 - f), 0.0, 0.10)
            relief += 0.0011 * pt - 0.0009 * np.exp(-(y / 0.0032) ** 2) * (1 - pt)
            relief += 0.0007 * np.exp(-(y / 0.014) ** 2) * np.sin(2 * np.pi * f)
            c = mele(c, IVOIRE * 0.72 if lum.mean() < 0.2 else coul(0.17, 0.13, 0.085), 0.85 * pt)
        relief += 0.0012 * lisse(b, 0.036, 0.033)                     # épaisseur du rabat
        c = c * (1 - 0.22 * np.exp(-((b - 0.036) / 0.0018) ** 2) - 0.16 * lisse(b, 0.012, 0.0))[..., None]
    o = creux(relief, t.densite, (0.0008, 0.003, 0.012))
    c = mele(c, CRASSE, np.clip(0.5 * (1 - o), 0, 0.6))
    return Champs(relief, c, rug, 0.0, 1.0, o)


def filet(t: Toile, graine: int, maille=0.050, fil=0.0030, couleur=None, ton=1.0) -> Champs:
    """Filet de pêche en losanges, nœuds compris, avec opacité. `t` doit être fermé dans les deux sens."""
    nu, nv = 2 * round(t.l / maille / 2), 2 * round(t.h / maille / 2)
    a = t.x / t.l * nu + 0.055 * t.fbm((0.11, 0.11), 2, 1)
    b = t.y / t.h * nv + 0.055 * t.fbm((0.11, 0.11), 2, 2)
    m = 0.5 * (t.l / nu + t.h / nv)
    p, q = (a + b) / 2, (a - b) / 2                     # deux nappes de fils en diagonale
    dp, dq = np.abs(p - np.round(p)) * m * np.sqrt(2), np.abs(q - np.round(q)) * m * np.sqrt(2)
    lp, lq = (a - b) * m / np.sqrt(2), (a + b) * m / np.sqrt(2)
    r = fil / 2
    f = lambda d, l: np.sqrt(np.clip(1 - (d / r) ** 2, 0, 1)) * (0.86 + 0.14 * np.abs(np.sin(np.pi * (l / (fil * 1.15) + d / fil))))
    h = np.maximum(f(dp, lp), f(dq, lq))
    n = np.hypot(dp, dq)
    noeud = np.sqrt(np.clip(1 - (n / (2.05 * r)) ** 2, 0, 1))
    tour = 0.75 + 0.25 * np.abs(np.sin(2.6 * np.arctan2(dq + 1e-6, dp + 1e-6) + 900 * n))
    h = np.maximum(h, 1.45 * noeud * tour)
    relief = r * h
    alpha = lisse(h, 0.02, 0.30)
    c = mele(CORDE_S * 0.8, CORDE_C, np.clip(0.35 + 0.45 * h + 0.3 * t.fbm(0.004, 3, 3), 0, 1)) if couleur is None else np.asarray(couleur, np.float32) * (0.55 + 0.55 * h)[..., None]
    c = c * (1 + 0.30 * t.fbm((0.20, 0.20), 3, 4))[..., None] * ton
    c = c * (0.45 + 0.55 * lisse(h, 0.1, 0.8))[..., None]
    return Champs(relief, c, np.full_like(h, 0.86), 0.0, alpha, np.clip(0.55 + 0.45 * h, 0, 1))


def cuir(t: Toile, graine: int, ton=1.0, use=0.5, couture=True) -> Champs:
    """Sangle de cuir gras : grain, craquelures aux plis, tranche cirée, un rang de points sellier."""
    f1, f2, ident = t.cellules(0.0042, 1)
    b = bord_de(t)
    grain = lisse(f2 - f1, 0.0, 0.35)
    pli = t.cretes((0.030, 0.10), 4, 2)
    relief = 0.00026 * grain + 0.0008 * t.fbm((0.12, 0.05), 3, 3) - 0.0006 * lisse(pli, 0.55, 0.9)
    relief += 0.0008 * lisse(b, 0.0, 0.004)
    c = mele(CUIR_S, CUIR_C, np.clip(0.42 + 0.5 * t.fbm((0.13, 0.05), 4, 4) + 0.2 * grain, 0, 1))
    if couture:
        for y0 in (0.0055, t.largeur - 0.0055):
            pas = t.l / round(t.l / 0.0085)
            f = (t.x / pas) % 1.0
            pt = (1 - lisse(np.abs(t.y - y0), 0.0006, 0.0012)) * lisse(np.minimum(f, 0.74 - f), 0, 0.1)
            relief += 0.0008 * pt - 0.0006 * np.exp(-((t.y - y0) / 0.0018) ** 2) * (1 - pt)
            c = mele(c, coul(0.30, 0.24, 0.15), 0.8 * pt)
    o, haut = creux(relief, t.densite, (0.0008, 0.0025, 0.008)), saillie(relief, t.densite, 0.003)
    v = np.clip(lisse(b, 0.004, 0.0) * 0.8 + haut * 0.4, 0, 1) * use
    c = mele(c, coul(0.21, 0.115, 0.060), v)
    c = mele(c, CRASSE, np.clip(0.8 * (1 - o), 0, 0.85))
    return Champs(relief, c * ton, np.clip(0.55 - 0.16 * v + 0.10 * t.fbm(0.03, 3, 5), 0.3, 0.9), 0.0, 1.0, o)
