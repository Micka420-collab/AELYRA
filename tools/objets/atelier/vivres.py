"""Matières de cuisine : croûte, mie, bouillon, légumes, viande, poisson, fromage. Mêmes règles que `matieres`."""
from __future__ import annotations

from .matieres import crasse, patine, usure

PALE, DORE, BRUN, NOIR = (0.80, 0.58, 0.31), (0.60, 0.275, 0.066), (0.265, 0.086, 0.018), (0.050, 0.016, 0.007)


def croute(g, cuit=0.45, farine=0.5, graine=0, z=(0.0, 6.0), dore=DORE, brun=BRUN, noir=NOIR, pale=PALE, lustre=0.0, cloques=1.0, ton=(0.90, 0.85, 0.75)):
    """Pâte cuite. L'attribut `ouvert` vaut 1 dans une entaille, où la pâte est restée claire."""
    p = g.pos()
    ouv = g.att("ouvert")
    haut = p.z.borne(z[0], z[1])
    n = g.bruit(p, 2.4, 4, 0.55, 0.5, graine) * 0.55 + g.bruit(p, 0.55, 5, 0.62, 0.2, graine + 1) * 0.45
    t = haut * 0.34 + (g.att("courb") - 0.5) * 1.1 + (n - 0.5) * 1.25 + cuit - ouv * 0.55 + (1.0 - g.att("occ")) * 0.10
    c = g.rampe(t.borne(0.0, 1.15), [(0.0, pale), (0.30, dore), (0.62, brun), (0.98, noir)])
    # petites cloques et pores de cuisson
    d = g.cellules(p + g.bruit3(p, 0.5, 2, graine) * 0.12, 0.30)
    clo = d.lisse(0.26, 0.05) * g.bruit(p, 0.9, 3, 0.6, 0, graine + 3).lisse(0.46, 0.62) * cloques * (1.0 - ouv)
    c = g.mel(c, tuple(min(1, x * 1.35 + 0.02) for x in dore), clo * 0.35)
    fend = g.cellules(p + g.bruit3(p, 0.7, 3, graine + 4) * 0.55, 1.15, "DISTANCE_TO_EDGE").lisse(0.030, 0.0) * g.bruit(p, 1.8, 2, 0.5, 0, graine + 5).lisse(0.45, 0.62) * (1.0 - ouv)
    c = g.mel(c, tuple(x * 0.45 for x in brun), fend * 0.55)
    fib = g.bruit(p * (1.0, 1.0, 0.4), 0.10, 4, 0.7, 0.8, graine + 6)
    c = g.mel(c, tuple(x * 0.62 for x in dore), ouv * fib.lisse(0.55, 0.35) * 0.55)
    f = (g.normale().z * 0.42 + g.bruit(p, 0.20, 6, 0.72, 0.0, graine + 7) * 1.15 + g.bruit(p, 1.7, 2, 0.5, 0, graine + 8) * 0.55 - (g.att("courb") - 0.5) * 0.45).lisse(1.05, 1.42) * farine
    c = g.mel(c, ton, f)
    h = clo * 0.030 - fend * 0.030 + (g.bruit(p, 0.09, 3, 0.65, 0, graine) - 0.5) * 0.018 + ouv * (fib - 0.5) * 0.06 + f * 0.008
    return dict(couleur=c, rug=g.mel(0.62 - 0.30 * lustre, 0.92, f), relief=h, sss=0.18, sss_rayon=0.12, sss_teinte=(1.0, 0.5, 0.2), vernis=0.12 + 0.6 * lustre, vernis_rug=0.22)


def mie(g, clair=(0.84, 0.66, 0.40), sombre=(0.44, 0.26, 0.10), graine=0, trous=0.34, etire=(1, 1, 1)):
    """Mie alvéolée : grands trous irréguliers et fines bulles."""
    p = g.pos() * etire
    q = p + g.bruit3(p, 0.9, 3, graine) * (trous * 0.9)
    a = g.cellules(q, trous).lisse(0.16, 0.44)
    b = g.cellules(q + (3.1, 1.7, 0.4), trous * 0.42).lisse(0.12, 0.42)
    m = g.bruit(p, 1.2, 3, 0.5, 0, graine + 1).lisse(0.36, 0.60)
    creux = (1.0 - a) * m + (1.0 - b) * 0.45
    c = g.mel(patine(g, p, clair, tuple(x * 0.82 for x in clair), graine, (1.6, 0.4, 0.1), 0.8), sombre, creux.borne(0.0, 1.3))
    c = g.mel(c, tuple(x * 0.6 for x in sombre), crasse(g, p, graine, 0.35, 0.5) * 0.5)
    return dict(couleur=c, rug=0.90, relief=(a * m * 0.085 + b * 0.028) * (trous / 0.34), sss=0.35, sss_rayon=0.16, sss_teinte=(1.0, 0.62, 0.32))


def bouillon(g, clair=(0.92, 0.40, 0.060), sombre=(0.36, 0.095, 0.010), graine=0, yeux=1.0, trouble=0.4, ech=0.62):
    """Surface d'un bouillon : couleur profonde, yeux de gras qui accrochent la lumière."""
    p = g.pos()
    v = g.bruit(p, 2.0, 4, 0.55, 1.2, graine)
    c = g.mel(sombre, clair, (v * 0.8 + (1.0 - g.att("occ")) * -0.35 + 0.12).borne(0.18, 0.70))
    q = p + g.bruit3(p, 1.0, 2, graine) * 0.14
    m = g.bruit(p, 1.5, 2, 0.5, 0, graine + 2).lisse(0.44, 0.58) * yeux
    d = g.cellules(q, ech)
    disque = d.lisse(0.30, 0.265) * m
    bord = d.lisse(0.36, 0.30) * d.lisse(0.22, 0.285) * m
    d2 = g.cellules(q + (5.0, 2.0, 0), ech * 0.36)
    disque2 = d2.lisse(0.30, 0.25) * m
    c = g.mel(c, tuple(min(1, x * 1.25 + 0.05) for x in clair), (disque * 0.55 + disque2 * 0.35).min(1.0))
    c = g.mel(c, tuple(min(1, x * 1.6 + 0.12) for x in clair), bord * 0.65)
    return dict(couleur=c, rug=0.05 + 0.10 * trouble, relief=(disque + disque2 * 0.4) * 0.012 + (g.bruit(p, 1.6, 2, 0.5, 0.5, graine + 4) - 0.5) * 0.030, sss=0.75, sss_rayon=0.45, sss_teinte=(1.0, 0.42, 0.10), vernis=1.0, vernis_rug=0.02, ior=1.4)


def legume(g, clair, sombre, graine=0, fil=(1, 1, 0.12), rayures=0.5, luisant=0.5, taches=0.0, tache=(0.10, 0.05, 0.02), roti=0.0):
    """Racine, bulbe ou fruit : fines stries dans le sens de la pousse, peau cireuse, taches de cuisson possibles."""
    p = g.pos()
    c = patine(g, p, clair, sombre, graine, (1.7, 0.5, 0.14), 0.9)
    s = g.bruit(p * fil, 0.11, 3, 0.6, 0, graine + 2)
    c = g.mel(c, sombre, s.lisse(0.50, 0.68) * rayures)
    c = g.mel(c, tuple(min(1, x * 1.35 + 0.03) for x in clair), usure(g, p, graine, 0.60, 0.25) * 0.35)
    if taches:
        c = g.mel(c, tache, g.cellules(p, 0.42).lisse(0.17, 0.06) * g.bruit(p, 1.0, 2, 0.5, 0, graine + 3).lisse(0.45, 0.6) * taches)
    if roti:
        r = (g.bruit(p, 0.8, 5, 0.62, 0.3, graine + 5) + (g.att("courb") - 0.5) * 0.9 + g.normale().z * 0.10).lisse(0.50, 0.76) * roti
        c = g.mel(c, g.mel((0.42, 0.145, 0.026), (0.075, 0.022, 0.008), r.lisse(0.5, 1.0)), r)
    k = crasse(g, p, graine, 0.36, 0.5)
    c = g.mel(c, tuple(x * 0.35 for x in sombre), k * 0.65)
    return dict(couleur=c, rug=0.42 - 0.16 * luisant, relief=(s - 0.5) * 0.020 + (g.bruit(p, 0.6, 3, 0.5, 0, graine) - 0.5) * 0.03, sss=0.40, sss_rayon=0.18, sss_teinte=(1.0, 0.65, 0.40), vernis=0.55 * luisant, vernis_rug=0.16)


def viande(g, clair=(0.40, 0.135, 0.050), sombre=(0.125, 0.034, 0.014), graine=0, fil=(0.10, 1, 1), jus=0.6, grille=None):
    """Chair rôtie : fibres, croûte brune sur les bosses, jus brillant. `grille` : pas des marques de gril."""
    p = g.pos()
    f = g.bruit(p * fil, 0.12, 4, 0.62, 0.3, graine)
    v = g.bruit(p, 0.9, 5, 0.6, 0.4, graine + 1)
    c = g.mel(sombre, clair, (f * 0.55 + v * 0.55).borne(0.32, 0.78))
    b = ((g.att("courb") - 0.5) * 1.2 + v).lisse(0.52, 0.86)
    c = g.mel(c, (0.045, 0.014, 0.008), b * 0.65)
    if grille:
        r = ((p.x + p.y * 0.35) / grille).frac()
        m = (r - 0.5).abs().lisse(0.17, 0.09) * g.normale().z.lisse(0.25, 0.65) * v.lisse(0.25, 0.45)
        c = g.mel(c, (0.016, 0.008, 0.006), m * 0.88)
    c = g.mel(c, (0.030, 0.010, 0.006), crasse(g, p, graine, 0.40, 0.5) * 0.7)
    return dict(couleur=c, rug=0.40 - 0.14 * jus, relief=(f - 0.5) * 0.045 + (v - 0.5) * 0.03, sss=0.25, sss_rayon=0.12, sss_teinte=(1.0, 0.35, 0.18), vernis=0.7 * jus, vernis_rug=0.14)


def poisson(g, dos=(0.030, 0.075, 0.120), flanc=(0.42, 0.50, 0.52), ventre=(0.78, 0.76, 0.68), graine=0, ecaille=0.20, grille=0.0, axe="z", milieu=0.0, demi=1.0):
    """Peau de poisson : dos sombre, ventre clair, écailles nacrées, ligne de points sur le flanc.

    `h` (attribut) vaut 1 sur le dos et -1 sous le ventre ; `u` et `v` suivent la longueur et le tour.
    """
    p = g.pos()
    h = g.att("h")
    n = g.bruit(p, 0.6, 4, 0.6, 0.3, graine)
    t = h + (n - 0.5) * 0.5
    c = g.rampe(t.borne(-1.0, 1.0), [(0.0, ventre), (0.42, flanc), (0.60, tuple((a * 0.5 + b * 0.5) for a, b in zip(dos, flanc))), (0.74, dos), (1.0, tuple(x * 0.6 for x in dos))])
    # écailles en quinconce sur les UV
    u = g.uv()
    ligne = (u.y / (ecaille * 0.62)).plancher()
    x = (u.x / ecaille + (ligne % 2.0) * 0.5).frac() - 0.5
    y = (u.y / (ecaille * 0.62)).frac()
    d = (x * x * 2.6 + (y - 0.2) * (y - 0.2)).sqrt()
    e = d.lisse(0.62, 0.74) * g.att("ecailles")
    c = g.mel(c, tuple(x * 0.5 for x in dos), e * 0.45)
    if grille:
        r = (p.x * 0.8 + p.y * 0.5).frac()
        m = (r - 0.5).abs().lisse(0.18, 0.08) * (n + 0.35).lisse(0.5, 0.75)
        c = g.mel(c, (0.020, 0.010, 0.006), m * grille)
        c = g.mel(c, (0.30, 0.115, 0.024), (n + (g.att("courb") - 0.5)).lisse(0.45, 0.75) * grille * 0.6)
    c = g.mel(c, (0.030, 0.020, 0.016), crasse(g, p, graine, 0.36, 0.45) * 0.6)
    return dict(couleur=c, rug=0.24 + 0.2 * grille, metal=0.32 * (1 - 0.8 * grille), relief=(1.0 - e) * 0.014, vernis=0.8, vernis_rug=0.10, film=320.0 * (1 - grille), sss=0.12, sss_rayon=0.10)


def fromage(g, clair=(0.86, 0.60, 0.215), sombre=(0.62, 0.34, 0.080), graine=0, trous=0.0):
    p = g.pos()
    c = patine(g, p, clair, sombre, graine, (2.0, 0.6, 0.15), 0.9)
    gr = g.bruit(p, 0.12, 4, 0.7, 0, graine + 1)
    c = g.mel(c, (0.95, 0.80, 0.50), usure(g, p, graine, 0.60, 0.22) * 0.5)
    c = g.mel(c, tuple(x * 0.45 for x in sombre), crasse(g, p, graine, 0.42, 0.5) * 0.7)
    return dict(couleur=c, rug=0.46, relief=(gr - 0.5) * 0.022 + (g.bruit(p, 0.7, 3, 0.55, 0, graine) - 0.5) * 0.04, sss=0.55, sss_rayon=0.30, sss_teinte=(1.0, 0.62, 0.22), vernis=0.25, vernis_rug=0.25)


def poudre(g, clair=(0.78, 0.74, 0.68), sombre=(0.42, 0.38, 0.35), graine=0, grain=0.06, paillettes=0.0):
    """Tas de poudre, de sable ou de sel."""
    p = g.pos()
    c = patine(g, p, clair, sombre, graine, (0.9, 0.25, 0.05), 1.1)
    d = g.cellules(p, grain)
    c = g.mel(c, tuple(min(1, x * 1.3) for x in clair), g.cellules(p, grain, sortie="Color").x.lisse(0.80, 0.86) * 0.7)
    c = g.mel(c, tuple(x * 0.4 for x in sombre), g.cellules(p, grain, sortie="Color").y.lisse(0.86, 0.90) * 0.7)
    c = g.mel(c, tuple(x * 0.4 for x in sombre), crasse(g, p, graine, 0.38, 0.5) * 0.6)
    return dict(couleur=c, rug=0.92 - 0.5 * paillettes, relief=d.lisse(0.6, 0.1) * grain * 0.45)


def beurre(g, clair=(0.93, 0.74, 0.36), sombre=(0.76, 0.48, 0.14), graine=0):
    p = g.pos()
    return dict(couleur=patine(g, p, clair, sombre, graine, (1.0, 0.3, 0.1), 0.8), rug=0.30, relief=(g.bruit(p, 0.35, 3, 0.55, 0, graine) - 0.5) * 0.03, sss=0.7, sss_rayon=0.35, sss_teinte=(1.0, 0.75, 0.35), vernis=0.6, vernis_rug=0.12)


def coque(g, clair=(0.075, 0.085, 0.120), sombre=(0.016, 0.018, 0.030), nacre=(0.70, 0.72, 0.76), graine=0):
    """Coquille de moule : stries de croissance dehors ; l'attribut `dedans` vaut 1 sur la nacre."""
    p = g.pos()
    u = g.att("u")
    s = ((u * 26.0 + g.bruit(p, 0.5, 3, 0.5, 0, graine) * 2.0)).sin() * 0.5 + 0.5
    c = g.mel(sombre, clair, s * 0.6 + g.bruit(p, 0.4, 3, 0.6, 0, graine + 1) * 0.5)
    c = g.mel(c, (0.20, 0.15, 0.10), usure(g, p, graine, 0.58, 0.2) * 0.6)
    d = g.att("dedans")
    c = g.mel(c, nacre, d)
    return dict(couleur=c, rug=g.mel(0.34, 0.16, d), relief=s * 0.012 * (1.0 - d), vernis=0.8, vernis_rug=0.10, film=d * 420.0, metal=d * 0.25)


def miel(g, clair=(0.86, 0.325, 0.022), sombre=(0.36, 0.080, 0.005), graine=0):
    """Miel et sirop en nappe : couleur profonde, surface lisse, un seul reflet net. Les bords fins sont plus clairs."""
    p = g.pos()
    v = g.bruit(p, 1.3, 3, 0.5, 0.4, graine)
    c = g.mel(sombre, clair, ((v - 0.5) * 0.6 + (g.att("courb") - 0.5) * 0.9 + 0.55).borne(0.1, 1.0))
    c = g.mel(c, tuple(x * 0.5 for x in sombre), crasse(g, p, graine, 0.42, 0.5) * 0.55)
    return dict(couleur=c, rug=0.10, sss=0.35, sss_rayon=0.10, sss_teinte=(1.0, 0.45, 0.10), vernis=1.0, vernis_rug=0.05, ior=1.46)


def crepe(g, graine=0, cuit=0.5):
    """Crêpe : fond blond, dentelle brune là où la pâte a touché la poêle."""
    p = g.pos()
    q = p + g.bruit3(p, 1.0, 3, graine) * 0.7
    n = g.bruit(p, 2.2, 4, 0.55, 0.4, graine)
    d = g.cellules(q, 1.15).lisse(0.42, 0.10)
    d2 = g.cellules(q, 0.42).lisse(0.36, 0.08)
    t = (d * 0.55 + d2 * 0.30 + (n - 0.5) * 1.1 + (g.att("courb") - 0.5) * 0.9 + cuit - 0.35).borne(0, 1.05)
    c = g.rampe(t, [(0.0, (0.86, 0.60, 0.27)), (0.32, (0.74, 0.40, 0.115)), (0.62, (0.42, 0.155, 0.030)), (1.0, (0.150, 0.045, 0.012))])
    return dict(couleur=c, rug=0.50, relief=(d2 - 0.5) * 0.03, sss=0.25, sss_rayon=0.12, sss_teinte=(1.0, 0.6, 0.28), vernis=0.25, vernis_rug=0.25)
