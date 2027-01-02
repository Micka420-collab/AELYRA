"""Ce qui attend d'être chargé : caisses, casiers, jarres, sacs, paniers et marchandises sous bâche."""
from __future__ import annotations

import math

import numpy as np

from .. import drape
from ..catalogue import Produit, c_boite, c_cylindre, objet
from ..formes import courbe, joint, unit
from ..pieces import galbe, rond


def caisse_nue(A, L, P, H, couvercle=True, sorte="brut", lames=3, poignees=True, ferrures=True, clous=True):
    """Caisse à claire-voie serrée : planches dehors, montants dedans, patins dessous."""
    e, z0 = 0.021, 0.035
    dedans = dict(dessous=not couvercle)             # une caisse fermée n'a pas d'intérieur : un fond noir suffit derrière les joints
    r = [A.poutre((x, -P / 2 + 0.01, z0 / 2), (x, P / 2 - 0.01, z0 / 2), 0.055, z0, "brut", 0.004, pas=1.0) for x in (-L / 2 + 0.075, L / 2 - 0.075)]
    h = H - z0 - (e if couvercle else 0)
    for s in (-1, 1):
        r.append(A.panneau(L, h, e, sorte, h / lames, 0.006, 0.006, **dedans).rx(-90 if s > 0 else 90).deplace(0, s * (P / 2 - e / 2), z0 + h / 2))
        r.append(A.panneau(P - 2 * e, h, e, sorte, h / lames, 0.006, 0.0, **dedans).rx(90).rz(90 * s).deplace(s * (L / 2 - e / 2), 0, z0 + h / 2))
    for x in (-1, 1):
        for y in (-1, 1):
            r.append(A.poutre((x * (L / 2 + 0.009), y * (P / 2 - 0.028), z0), (x * (L / 2 + 0.009), y * (P / 2 - 0.028), z0 + h), 0.056, 0.018, "brut", 0.003, haut=(x, 0, 0), pas=1.0))
            if clous:
                r += [A.clou((x * (L / 2 + 0.018), y * (P / 2 - 0.028 + A.u(-0.012, 0.012)), z0 + h * (k + 0.5) / lames + A.u(-0.012, 0.012)), (x, 0, 0), 0.0068, "f") for k in range(lames)]
    if couvercle:
        r.append(A.poutre((-L / 2 + 0.024, 0, z0 + h / 2), (L / 2 - 0.024, 0, z0 + h / 2), P - 0.048, h - 0.006, "brut", 0.001, pas=9).masque(0, 0.04))
    else:
        r.append(A.panneau(L - 2 * e, P - 2 * e, 0.016, "brut", 0.13).deplace(z=z0 + 0.008))
    if couvercle:
        r.append(A.panneau(L + 0.024, P + 0.024, e, sorte, (P + 0.024) / 4, 0.005, 0.008, dessous=False).deplace(z=H - e / 2))
        for x in (-L / 2 + 0.10, L / 2 - 0.10):
            r.append(A.poutre((x, -P / 2 + 0.02, H + 0.008), (x, P / 2 - 0.02, H + 0.008), 0.058, 0.018, "brut", 0.003, pas=1.0))
            if clous:
                r += [A.clou((x + A.u(-0.01, 0.01), y, H + 0.017), (0, 0, 1), 0.0068, "f") for y in np.linspace(-P / 2 + 0.06, P / 2 - 0.06, 4)]
    if poignees:
        for s in (-1, 1):
            x, z = s * (L / 2 + 0.008), z0 + 0.66 * h
            r.append(A.corde([(x - s * 0.02, -0.075, z), (x + s * 0.016, -0.072, z), (x + s * 0.042, -0.045, z - 0.036), (x + s * 0.050, 0, z - 0.055), (x + s * 0.042, 0.045, z - 0.036), (x + s * 0.016, 0.072, z), (x - s * 0.02, 0.075, z)], 0.0095, "Etoffe:corde1", 6, bouts=False, pas=0.025))
            r += [A.tours(-0.008, 0.0095, 0.0060, 2, cotes=5, segments=8, bout=0).ry(90 * s).deplace(x + s * 0.010, y, z) for y in (-0.073, 0.073)]
    if ferrures:
        for x in (-1, 1):
            for z in (z0 + 0.045, z0 + h - 0.045):
                c = x * (L / 2 + 0.019)
                p = courbe([(c - x * 0.115, -P / 2 - 0.001, z), (c - x * 0.012, -P / 2 - 0.001, z)], 0.1)
                q = np.concatenate([p, [[c - x * 0.003, -P / 2 + 0.004, z], [c, -P / 2 + 0.014, z], [c, -P / 2 + 0.085, z]]])
                d = np.array([[0, -1.0, 0]] * len(p) + [[x * 0.7, -0.7, 0], [x, -0.2, 0], [x, 0, 0]])
                r.append(A.ruban(q, d, 0.036, 0.003, "Metal:feuillard_c1"))
                r.append(A.clou((c - x * 0.088, -P / 2 - 0.004, z), (0, -1, 0), 0.0065, "c"))
    return r


@objet("caisse_quai", "Caisse de quai", "stockage", "Marchandise en transit ; se grimpe, se pousse, cache un passage.",
       ("patins et poignées de corde : on la porte à deux", "équerres de cuivre seulement devant, côté regard des douaniers", "une planche refaite et recollée à la sève"),
       ("planches horizontales et montants dehors, gardée", "croix de Saint-André, écartée : vue dans trop de jeux"), ("large", "haute", "indigo", "ouverte", "pas_touche"), 33000, 0.18,
       recit="chapitre 2 : une caisse « pas touche », deux écritures d'enfants")
def caisse(A, v):
    L, P, H = {"large": (0.78, 0.54, 0.46), "haute": (0.56, 0.52, 0.70), "indigo": (0.66, 0.50, 0.42), "ouverte": (0.74, 0.52, 0.42), "pas_touche": (0.50, 0.38, 0.32)}[v]
    r = caisse_nue(A, L, P, H, v != "ouverte", {"indigo": "indigo", "pas_touche": "ivoire"}.get(v, "brut"), 4 if v == "haute" else 3)
    if v in ("large", "haute"):
        z = 0.30 * H if v == "large" else 0.62 * H
        r.append(A.seve([(-0.16, -P / 2 - 0.001, z + 0.012), (-0.05, -P / 2 - 0.001, z - 0.016), (0.03, -P / 2 - 0.001, z + 0.014), (0.13, -P / 2 - 0.001, z - 0.006)], 0.0085, normale=(0, -1, 0), goutte=0.62))
    if v == "indigo":
        r.append(A.disque(0.085, "Metal:embleme", 22, bombe=0.010, bord=0.004).rx(90).deplace(0, -P / 2 - 0.004, 0.52 * H))
    if v == "ouverte":      # couvercle posé contre la caisse, paille et toile dedans
        r.append(joint([A.panneau(L + 0.02, P + 0.02, 0.021, "brut", 0.14, 0.005, 0.008)] + [A.poutre((x, -P / 2 + 0.02, 0.019), (x, P / 2 - 0.02, 0.019), 0.058, 0.018, "brut", 0.003, pas=1.0) for x in (-L / 2 + 0.1, L / 2 - 0.1)]).rx(74).deplace(0.05, -P / 2 - 0.105, 0.27))
        X, Y = np.meshgrid(np.linspace(-L / 2 + 0.02, L / 2 - 0.02, 12), np.linspace(-P / 2 + 0.02, P / 2 - 0.02, 10), indexing="ij")
        f = lambda a, b: np.sin(a * X + b) * np.cos(b * 9 * Y + a)
        Z = H - 0.10 + 0.030 * f(13, 1.1) + 0.022 * f(23, 2.0) + 0.05 * (X / L) ** 2
        r.append(A.tenture(np.dstack([X, Y, Z]), ["Etoffe:jute1"] * 4, L))
    if v == "pas_touche":
        r.append(A.plaque([(-0.13, -0.045), (0.125, -0.050), (0.135, 0.040), (0.02, 0.050), (-0.125, 0.043)], 0.010, "Terre:ardoise2", 0.002).rx(90).rz(0).ry(4).deplace(0, -P / 2 - 0.006, 0.54 * H))
        r += [A.clou((x, -P / 2 - 0.013, 0.54 * H + 0.022), (0, -1, 0), 0.006, "c") for x in (-0.10, 0.10)]
    return Produit(joint(r), [c_boite(0, 0, 0, L + 0.03, P + 0.02, H + (0.01 if v != "ouverte" else 0))])


@objet("casier_crabes", "Casier à crabes", "stockage", "Matériel de pêche ; s'empile au bord des pontons.",
       ("trois arceaux en côtes", "entrée en entonnoir, côté terre", "plombs en écailles de cuivre, comptés par paires"),
       ("demi-rond à trois arceaux, gardée", "cage carrée, écartée : silhouette de prison"), ("pose", "pile"), 12000, 0.35)
def casier(A, v):
    def un():
        L, P, H = 0.74, 0.50, 0.37
        r = [A.planche(L, 0.045, 0.016, ebreche=0).deplace(0, y, 0.026) for y in np.linspace(-P / 2 + 0.03, P / 2 - 0.03, 5)]
        r += [A.poutre((x, -P / 2, 0.010), (x, P / 2, 0.010), 0.040, 0.018, "brut", 0.003) for x in (-L / 2 + 0.03, 0, L / 2 - 0.03)]
        arc = lambda t, k=1.0: np.column_stack([k * P / 2 * np.cos(t), 0.028 + k * (H - 0.028) * np.sin(t) ** 0.86])
        for x in (-L / 2 + 0.03, 0.0, L / 2 - 0.03):
            t = np.linspace(0.0, math.pi, 13)
            q = arc(np.clip(t, 1e-3, math.pi - 1e-3))
            r.append(A.tube(np.column_stack([np.full(13, x), q]), 0.0125, "Bois:fut1", 6, haut=(1, 0, 0), tour=0.35))
        for t in np.radians([28, 62, 90, 118, 152]):
            y, z = arc(np.array([t]), 1.03)[0]
            r.append(A.planche(L - 0.01, 0.030, 0.011, ebreche=0).rx(math.degrees(t) - 90).deplace(0, y, z))
        t = np.linspace(0.03, math.pi - 0.03, 15)
        x = np.linspace(-L / 2 + 0.03, L / 2 - 0.03, 8)
        q = arc(t, 0.985)
        S = np.stack([np.column_stack([np.full(15, a), q[:, 0], q[:, 1] - 0.012 * np.sin(2 * math.pi * (a / L + 0.5)) ** 2]) for a in x])
        lon = float(np.linalg.norm(np.diff(q, axis=0), axis=1).sum())
        k = max(1, round(lon / 0.115))
        # quatorze intervalles : on tend le filet par lés de deux
        r.append(A.nappe(S, ["Etoffe:filet1"] * 7, np.linspace(0, L, 8)))
        for s in (-1, 1):       # joues de filet, avec l'entonnoir côté +X
            n = 15
            c = np.array([s * (L / 2 - 0.03 - (0.16 if s > 0 else 0.0)), 0, 0.17])
            bord = np.column_stack([np.full(n, s * (L / 2 - 0.03)), q])
            R = np.linspace(1, 0.30 if s > 0 else 0.02, 5)
            G = np.stack([c + (bord - c) * a for a in R], 1)
            r.append(A.nappe(G, ["Etoffe:filet1"] * 2, np.linspace(0, lon, n)))
            if s > 0:
                r.append(A.tube(np.array([c + (b - c) * 0.30 for b in np.vstack([bord, [[bord[0, 0], 0, 0.028]]])]), 0.006, "Etoffe:corde1", 5, ferme=True, haut=(1, 0, 0)))
        r.append(A.corde([(-0.20, 0.0, H + 0.01), (-0.12, -0.02, H + 0.085), (0.02, 0.01, H + 0.11), (0.14, 0.02, H + 0.07), (0.20, 0.0, H + 0.01)], 0.0095, "Etoffe:corde2", 6))
        r += [A.tours(-0.012, 0.0150, 0.0065, 3, cotes=5, segments=8, bout=0).ry(90).deplace(x, 0, H + 0.012) for x in (-0.20, 0.20)]
        r += [A.ecaille(0.026, "Metal:ecaille_c2", bombe=0.3, ep=0.2, segments=9, dessous=False).rx(90).deplace(x, -P / 2 - 0.012, 0.045) for x in (-0.27, -0.215, 0.215, 0.27)]
        return joint(r)
    if v == "pose":
        return Produit(un(), [c_boite(0, 0, 0, 0.76, 0.54, 0.30)])
    return Produit(joint([un(), un().rz(3).deplace(0.02, 0.50, 0), un().rx(4).rz(-7).deplace(-0.03, 0.24, 0.355)]), [c_boite(0, 0.24, 0, 0.80, 1.06, 0.33), c_boite(0, 0.24, 0.33, 0.76, 0.54, 0.38)])


@objet("jarre", "Jarre vernissée", "stockage", "Eau douce, huile ou saumure ; se casse, donc se recolle.",
       ("émail versé en deux fois, qui s'arrête avant le pied", "cassée puis recollée à la sève : la couture luit", "couvercle en écaille de mue"),
       ("galbe haut à épaule, gardée", "amphore à pointe, écartée : elle ne tient pas sur un sol qui marche"), ("bleue", "recollee", "terre", "bassine"), 5100, 0.12)
def jarre(A, v):
    r, z = [], {"bleue": "Terre:vernis_bleu", "recollee": "Terre:vernis_vert", "terre": "Terre:terre_cuite", "bassine": "Terre:vernis_vert"}[v]
    if v == "bassine":
        ext = galbe([(0.195, 0.0), (0.262, 0.060), (0.330, 0.160), (0.352, 0.240)], 0.03) + [(0.372, 0.258), (0.366, 0.278), (0.342, 0.276)]
        r.append(A.tour(ext, z, 30, v=(0.98, 0.04)))
        r.append(A.tour(galbe([(0.342, 0.276), (0.318, 0.180), (0.245, 0.072), (0.0, 0.050)], 0.04), z, 30, v=(0.05, 0.55)))
        return Produit(joint(r), [c_cylindre(0, 0, 0, 0.26, 0.28, 0.38)])
    H, R = {"bleue": (0.72, 0.245), "recollee": (0.96, 0.305), "terre": (0.52, 0.200)}[v]
    g = galbe([(0.60 * R, 0.0), (0.74 * R, 0.11 * H), (0.95 * R, 0.33 * H), (1.0 * R, 0.55 * H), (0.88 * R, 0.74 * H), (0.60 * R, 0.86 * H), (0.47 * R, 0.905 * H)], 0.05)
    col = [(0.46 * R, 0.945 * H), (0.55 * R, 0.965 * H), (0.57 * R, 0.985 * H), (0.53 * R, 1.0 * H), (0.42 * R, 0.995 * H), (0.38 * R, 0.90 * H)]
    r.append(A.tour([(0.55 * R, 0.004)] + g + col, z, 32, v=(1.0, 0.0), angle=55))
    rayon = lambda h: float(np.interp(h, [p[1] for p in g], [p[0] for p in g]))
    if v == "recollee":      # la cassure fait le tour de l'épaule et descend : on suit la surface
        f = lambda a, h, d=0.0: ((rayon(h) + d) * math.cos(a), (rayon(h) + d) * math.sin(a), h)
        a0 = -math.pi / 2
        a, h = np.array([-0.95, -0.72, -0.40, -0.12, 0.14, 0.40, 0.72]), np.array([0.62, 0.70, 0.60, 0.66, 0.52, 0.55, 0.40]) * H
        r.append(A.seve([f(a0 + x, y) for x, y in zip(a, h)], 0.0125, normale=(0, -1, 0), goutte=0.40))
        r.append(A.seve([f(a0 - 0.12, 0.66 * H), f(a0 - 0.16, 0.74 * H), f(a0 - 0.02, 0.81 * H)], 0.009, normale=(0, -1, 0.4)))
        r.append(A.seve([f(a0 + 0.14, 0.52 * H), f(a0 + 0.05, 0.42 * H), f(a0 + 0.16, 0.30 * H), f(a0 + 0.10, 0.20 * H)], 0.010, normale=(0, -1, 0)))
    if v != "terre":
        r.append(A.ecaille(0.66 * R, "Terre:ecaille3", bombe=0.30, ep=0.12, segments=20, lobes=6).deplace(z=1.005 * H))
        r.append(A.corde([(0.10 * R, 0, 1.0 * H + 0.19 * R), (0.10 * R, 0, H + 0.34 * R), (-0.10 * R, 0, H + 0.34 * R), (-0.10 * R, 0, H + 0.19 * R)], 0.0085, "Etoffe:corde1", 6))
    r.append(A.tours(0.905 * H, 0.47 * R, 0.0085, 3, zone="Etoffe:corde1", cotes=5, segments=16, bout=0.15))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.72 * R, 0.33 * H, R), c_cylindre(0, 0, 0.33 * H, R, 0.30 * H), c_cylindre(0, 0, 0.63 * H, R, 0.42 * H, 0.60 * R)])


def habille_sac(A, P, col=None, axe=(0, 0, 1.0), coutures=True, piece=None, lien=True, teinte=None, cote=1):
    """La toile d'un sac calculé : jute par lés, surjet le long des coutures, pièce rapportée, ficelle au col."""
    nl, nc = P.shape[:2]
    centre = P[: (col or nl - 1)].reshape(-1, 3).mean(0)
    Q = np.concatenate([P, P[:, :1]], 1).transpose(1, 0, 2)                      # lignes autour, colonnes du fond vers le col
    lon = float(np.linalg.norm(np.diff(P[: (col or nl - 1) + 1], axis=0), axis=2).sum(0).mean())
    tour = float(np.linalg.norm(np.diff(Q[:, nl // 3], axis=0), axis=1).sum())
    T = A.u(0.35, 0.65) if teinte is None else teinte
    garde = [1] if col is None else [1, col - 1, col, col + 1]
    r = [A.toile(Q, ["Etoffe:jute1"] * max(3, round((lon + 0.10) / 0.12)), np.linspace(0, tour, nc + 1), (2, 2), True, T, dehors=centre, garde=garde)]
    N = unit(P - (centre + ((P - centre) @ np.asarray(axe, float))[..., None] * np.asarray(axe, float)))
    fin = (col or nl) - 1
    if coutures:
        for j in ((0, nc // 2) if cote == 0 else (0,) if cote > 0 else (nc // 2,)):
            r.append(A.couture(P[1:fin, j] + 0.0010 * N[1:fin, j], N[fin // 2, j], 0.0165, 0.0135, 0.00125, travers=64, teinte=0.85))
    if piece is not None:                                                         # raccommodé avec ce qu'on avait
        i, j, h, l, zone = piece
        G = (P + 0.0022 * N)[i:i + h, np.arange(j, j + l) % nc]
        r.append(A.toile(G.transpose(1, 0, 2), [zone], np.linspace(0, 0.014 * l, l), (1, 1), False, 0.4, dehors=centre))
        bord = np.concatenate([G[0], G[1:, -1], G[-1, ::-1][1:], G[::-1, 0][1:]])
        r.append(A.couture(bord + 0.0008 * unit(bord - centre), unit(G.reshape(-1, 3).mean(0) - centre), 0.0095, 0.0070, 0.0008, travers=78, teinte=0.95))
    if col is not None and lien:
        c = P[col].mean(0)
        R = float(np.linalg.norm(P[col] - c, axis=1).mean())
        r.append(A.noeud(c, axe, 1.06 * R, 0.0042, 3, "Etoffe:filin1", 0.11, 6))
    return joint(r), N, centre


def etiquette_nouee(A, o, n, l=0.080, penche=0.0):
    """Étiquette de toile cirée au bout d'une ficelle, posée contre une surface."""
    from ..ornements import repere
    n = unit(n)
    m = A.plaque([(-l / 2, -0.52 * l / 2), (0.36 * l, -0.52 * l / 2), (l / 2, -0.12 * l), (l / 2, 0.12 * l), (0.36 * l, 0.52 * l / 2), (-l / 2, 0.52 * l / 2)], 0.0018, "Terre:etiquette1", 0.0005, tranche="Etoffe:filin1")
    m = joint([m, A.anneau(0.0042, 0.0012, segments=9, cotes=4).rx(90).deplace(0.42 * l, 0, 0.0012)])
    return m.rz(penche).pose(repere(np.asarray(o, float) + 0.0035 * n, n))


@objet("sac_sel", "Sac de sel", "stockage", "Sel de quai, grain ou sable ; amortit, bloque une porte, s'empile.",
       ("jute raidi par le sel, plissé sous la ficelle", "deux oreilles cousues : on le porte à deux", "raccommodé avec un bout de voile"),
       ("sac lié, sac entamé avec sa pelle, sac vide plié, gardés", "tonnelet, écartée : trop proche des tonneaux du quai"), ("debout", "couche", "pile", "entame", "vide"), 13000, 0.10)
def sac(A, v):
    g = int(A.r.integers(1 << 30))
    if v == "debout":
        P, zs, k = drape.sac(0.46, 0.60, 0.0285, graine=g)
        m, N, c = habille_sac(A, P, k, coutures=True, cote=0, piece=(9, 11, 9, 9, "Etoffe:indigo1"))
        j = int(np.argmin(P[k - 5, :, 1]))
        o = P[k - 6, (j + 4) % P.shape[1]]
        e = etiquette_nouee(A, o, unit(N[k - 6, (j + 4) % P.shape[1]] + [0, 0, 0.5]), 0.082, -72)
        col = P[k].mean(0)
        f = A.corde([col + [0.02, -0.036, 0.0], 0.5 * (col + o) + [0.012, -0.030, 0.012], o + [0.004, -0.008, 0.034]], 0.0014, "Etoffe:filin1", 4, bouts=False)
        tas = tas_sel(A, 0.085, 0.020).deplace(0.215, -0.120, 0)
        return Produit(joint([m, e, f, tas]), [c_cylindre(0, 0, 0, 0.17, float(P[..., 2].max()) - 0.03)])
    if v == "entame":
        P, zs, _ = drape.sac(0.46, 0.44, 0.0240, lie=False, graine=g, nl=28)
        return Produit(sac_ouvert(A, P, zs), [c_cylindre(0, 0, 0, 0.18, zs + 0.06)])
    if v == "vide":
        r, z = [], 0.0
        for q in range(3):
            m = A.pliee(0.44 * A.u(0.96, 1.03), 0.27, 4, 0.0042, "Etoffe:jute1", 0.008, couture=False)
            h = float(m.v[:, 2].max())
            r.append(m.rz(A.u(-6, 6)).deplace(A.u(-0.012, 0.012), A.u(-0.01, 0.01), z))
            z += h * 0.93
        e = 0.008
        for x in (-0.10, 0.11):
            r.append(A.corde([(x, -0.150, e), (x, -0.158, 0.5 * z), (x, -0.140, z + 0.002), (x + 0.004, 0, z + 0.004), (x, 0.140, z + 0.002), (x, 0.158, 0.5 * z), (x, 0.150, e)], 0.0036, "Etoffe:filin1", 6, bouts=False, pas=0.02))
            r.append(A.noeud((x + 0.002, -0.01, z + 0.005), (0, 1, 0), 0.0036, 0.0034, 2, "Etoffe:filin1", 0.045, 5))
        return Produit(joint(r), [c_boite(0, 0, 0, 0.46, 0.30, z)])
    def couche(**k):
        P, zs, c = drape.sac(0.44, 0.60, 0.0255, couche=True, graine=int(A.r.integers(1 << 30)), **k)
        return P, c
    if v == "couche":
        P, c = couche()
        m, N, o = habille_sac(A, P, c, (0, -1.0, 0), cote=0, piece=(12, 12, 8, 8, "Etoffe:ivoire1"))
        return Produit(m, [c_boite(0, 0.04, 0, 0.42, 0.62, float(P[: c, :, 2].max()) - 0.02)])
    r = []
    for x, a, q in ((-0.215, 4, 1), (0.215, 184, -1)):
        P, c = couche()
        m, *_ = habille_sac(A, P, c, (0, -1.0, 0), cote=q)
        r.append(m.rz(a).deplace(x, 0.0 if a < 90 else 0.02, 0))
    vol = [drape.boite((s * 0.0, y, 0.085), (0.26, 0.165, 0.080), 0.075) for s, y in ((0, -0.195), (0, 0.195))]      # vus de côté, les deux sacs du dessous
    P, c = couche(z0=0.165, volumes=vol + [drape.plan(0.0)])
    m, *_ = habille_sac(A, P, c, (0, -1.0, 0), cote=0, piece=(10, 14, 8, 9, "Etoffe:garance1"))
    r.append(m.rz(88).deplace(0.02, 0.0, 0))
    h = max(float(q.v[:, 2].max()) for q in r[:2])
    bas = r[2].v[:, 2].min()
    r[2] = r[2].deplace(z=min(0.0, 0.60 * h - bas))
    return Produit(joint(r), [c_boite(0, 0, 0, 0.84, 0.66, 0.17), c_boite(0, 0, 0.17, 0.62, 0.42, 0.18)])


def tas_sel(A, R, h, segments=16):
    """Petit tas de gros sel renversé, bord irrégulier, quelques grains autour."""
    ph = A.r.uniform(0, 6.28, 3)
    m = A.disque(R, "Terre:sel1", segments, bombe=h, rangs=[0, 0.25, 0.5, 0.75, 0.93, 1.0], forme=lambda a: 1 + 0.16 * np.sin(2 * a + ph[0]) + 0.09 * np.sin(5 * a + ph[1]))
    m = m.deforme(lambda q: np.column_stack([q[:, 0], q[:, 1], q[:, 2] * (0.55 + 0.45 * np.exp(-(np.hypot(q[:, 0], q[:, 1]) / (0.55 * R)) ** 2)) + 0.0012 * np.sin(70 * q[:, 0] + ph[2])]))
    g = []
    for _ in range(9):
        a, d, t = A.u(0, 6.28), R * A.u(1.05, 1.6), A.u(0.0022, 0.0042)
        g.append(A.disque(t, "Terre:sel1", 5, bombe=0.9 * t, rangs=[0, 0.7, 1.0]).deplace(d * math.cos(a), d * math.sin(a), 0))
    return joint([m, *g], False)


def sac_ouvert(A, P, zs, pelle=True):
    """Sac entamé : le haut roulé en bourrelet, le sel creusé par la pelle de bois."""
    nl, nc = P.shape[:2]
    a = np.arange(nc) * 2 * np.pi / nc
    k = int(np.argmin(np.abs(P[..., 2].mean(1) - (zs - 0.015))))                  # la toile tient le grain jusque-là
    Q = P[: k + 1].copy()
    c = Q[-1].mean(0)
    e = Q[-1] - c
    ray = np.linalg.norm(e[:, :2], axis=1)
    d = np.column_stack([e[:, 0] / ray, e[:, 1] / ray, 0 * ray])
    lis = np.fft.irfft(np.fft.rfft(ray) * (np.arange(nc // 2 + 1) < 5), nc)
    ph = A.r.uniform(0, 6.28, 4)
    haut = zs + 0.052 + 0.010 * np.sin(2 * a + ph[0]) + 0.006 * np.sin(5 * a + ph[1])
    rangs = []
    for t in np.linspace(0, 1, 5)[1:]:
        z = Q[-1][:, 2] * (1 - t) + haut * t
        R = ray * (1 - t) + lis * (0.985 - 0.03 * t) * t
        rangs.append(np.column_stack([c[0] + d[:, 0] * R, c[1] + d[:, 1] * R, z]))
    bord = rangs[-1]
    rho = 0.0175 * (1 + 0.22 * np.sin(3 * a + ph[2]) + 0.12 * np.sin(7 * a + ph[3]))
    for f in np.radians(np.linspace(30, 470, 16)):                                # il s'enroule vers dehors
        x = rho * (1 - 0.32 * f / 8.2)
        o = bord + rho[:, None] * d
        rangs.append(o - (x * np.cos(f))[:, None] * d + np.column_stack([0 * x, 0 * x, x * np.sin(f)]))
    G = np.concatenate([Q, rangs])
    m, N, centre = habille_sac(A, G, None, coutures=False)
    r = [m]
    for j in (0, nc // 2):
        r.append(A.couture(Q[1:, j] + 0.001 * d[j], d[j], 0.0165, 0.0135, 0.00125, travers=64, teinte=0.85))
    R = float(lis.mean()) * 0.985
    sel = A.disque(R, "Terre:sel1", 26, bombe=0.0, rangs=[0, 0.2, 0.4, 0.6, 0.8, 1.0], forme=lambda q: np.interp(q % (2 * np.pi), np.append(a, 2 * np.pi), np.append(lis, lis[0])) / lis.mean())
    creux = np.array([0.045, -0.050])
    r.append(sel.deforme(lambda q: np.column_stack([q[:, 0], q[:, 1], 0.030 * np.exp(-((q[:, 0] + 0.03) ** 2 + (q[:, 1] - 0.03) ** 2) / 0.006) - 0.040 * np.exp(-((q[:, 0] - creux[0]) ** 2 + (q[:, 1] - creux[1]) ** 2) / 0.0022) + 0.002 * np.sin(60 * q[:, 0]) * np.sin(55 * q[:, 1])])).deplace(c[0], c[1], zs - 0.002))
    if pelle:
        r.append(pelle_sel(A).rx(-58).rz(28).deplace(c[0] + 0.040, c[1] - 0.045, zs - 0.012))
    r.append(tas_sel(A, 0.055, 0.010).deplace(-0.20, -0.135, 0))
    return joint(r)


def pelle_sel(A):
    """Pelle à main taillée dans un seul morceau : le manche vers +Y, la cuillère vers −Y."""
    b = "Bois:" + A.choix("moyen1", "moyen4")
    x = np.linspace(0, 1, 8)
    P, L = [], 0.125
    for t in x:                                                                     # gouttière qui s'ouvre
        w, h = 0.036 + 0.010 * t, 0.030 * (1 - 0.55 * t ** 2)
        g = np.radians(np.linspace(200, 340, 9))
        P.append(np.column_stack([w * np.cos(g) / 0.94, np.full(9, -L * t), h * (np.sin(g) + 1.0)]))
    P = np.array(P)
    N = unit(np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)))
    e = 0.0032
    r = [A.nappe(P + e * N, [b], np.linspace(0, L, 8)), A.nappe((P - e * N)[:, ::-1], [b], np.linspace(0, L, 8))]
    bord = np.concatenate([np.stack([P[:, 0] + e * N[:, 0], P[:, 0] - e * N[:, 0]], 1), np.stack([P[-1] + e * N[-1], P[-1] - e * N[-1]], 1), np.stack([P[::-1, -1] + e * N[::-1, -1], P[::-1, -1] - e * N[::-1, -1]], 1)])
    r.append(A.nappe(bord, ["Bois:chant2"], np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(bord[:, 0], axis=0), axis=1))])))
    r.append(A.plaque([(-0.034, 0.002), (0.034, 0.002), (0.030, 0.022), (0.016, 0.034), (-0.016, 0.034), (-0.030, 0.022)], 0.012, b, 0.002).rx(90).deplace(0, 0.004, 0))
    r.append(A.tour([(0.0085, 0.0), (0.0095, 0.03), (0.0080, 0.07), (0.0110, 0.105), (0.0125, 0.118), (0.0070, 0.128), (0.0, 0.130)], b, 9, v=(0.1, 0.6)).rx(-90).deplace(0, 0.006, 0.022))
    return joint(r, False)


@objet("panier_poisson", "Panier à poisson", "stockage", "Vide ou garni ; les poissons viennent du fil des objets.",
       ("osier de quai tressé serré, bord épais", "anse de corde passée dans deux œillets de cuivre", "fond plus sombre : il a toujours été mouillé"),
       ("plateau rond évasé, gardée", "hotte haute, gardée en deuxième variante"), ("plateau", "hotte"), 2000, 0.12)
def panier(A, v):
    r = []
    if v == "plateau":
        R, H = 0.30, 0.150
        g = [(0.235, 0.0), (0.262, 0.055), (0.292, 0.135)]
        r.append(A.tour(g, "Terre:osier1", 28, v=(1, 0)))
        r.append(A.tour([(0.286, 0.137), (0.255, 0.058), (0.228, 0.020)], "Terre:osier1", 28, v=(0, 1)))
        r.append(A.disque(0.232, "Terre:osier1", 20, teinte=0.1).masque(0, 0.55).deplace(z=0.020))
        a = np.linspace(0, 2 * math.pi, 40, endpoint=False)
        r.append(A.tube(np.column_stack([0.292 * np.cos(a), 0.292 * np.sin(a), 0.143 + 0.0035 * np.sin(20 * a)]), 0.0145, "Etoffe:corde1", 7, ferme=True, haut=(0, 0, 1)))
        for s in (-1, 1):
            r.append(A.corde([(s * 0.285, -0.06, 0.13), (s * 0.325, -0.055, 0.165), (s * 0.350, 0, 0.185), (s * 0.325, 0.055, 0.165), (s * 0.285, 0.06, 0.13)], 0.0085, "Etoffe:corde1", 6))
        return Produit(joint(r), [c_cylindre(0, 0, 0, 0.24, 0.155, 0.31)], prises={"contenu": [0, 0, 0.03]})
    g = galbe([(0.150, 0.0), (0.188, 0.14), (0.225, 0.34), (0.248, 0.52)], 0.06)
    k = 3
    for i in range(k):       # trois hauteurs de vannerie, séparées par un bourrelet
        z0, z1 = 0.52 * i / k, 0.52 * (i + 1) / k
        rr = lambda z: float(np.interp(z, [p[1] for p in g], [p[0] for p in g]))
        r.append(A.tour([(rr(z0), z0), (rr((z0 + z1) / 2), (z0 + z1) / 2), (rr(z1), z1)], "Terre:osier1", 26, v=(1, 0)))
        a = np.linspace(0, 2 * math.pi, 34, endpoint=False)
        r.append(A.tube(np.column_stack([(rr(z1) + 0.002) * np.cos(a), (rr(z1) + 0.002) * np.sin(a), z1 + 0.003 * np.sin(17 * a)]), 0.0125 if i == k - 1 else 0.0085, "Etoffe:corde1", 6, ferme=True, haut=(0, 0, 1)))
    r.append(A.tour([(0.242, 0.52), (0.215, 0.34), (0.180, 0.16), (0.0, 0.15)], "Terre:osier1", 26, v=(0, 1)).masque(0, 0.6))
    for s in (-1, 1):
        r.append(A.ruban(courbe([(s * 0.08, 0.232, 0.47), (s * 0.095, 0.285, 0.36), (s * 0.085, 0.250, 0.16), (s * 0.075, 0.170, 0.06)], 0.05), (0, 1, 0), 0.045, 0.006, "Etoffe:cuir1"))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.17, 0.53, 0.26)], prises={"contenu": [0, 0, 0.18]})


@objet("cargaison_bachee", "Cargaison sous bâche", "stockage", "Gros volume du quai : couvert, contournable, on y grimpe.",
       ("bâche indigo raccommodée d'un lé ivoire", "cordes croisées, jamais au milieu", "un coin relevé laisse voir la caisse et ce qu'on n'a pas déclaré"),
       ("bâche tombée sur caisses, gardée", "filet de cargaison, gardée pour la potence"), ("a",), 41000, 0.10)
def cargaison(A, v):
    A.finesse = 0.7
    r = []
    for (L, P, H), o, cap in (((0.86, 0.62, 0.56), (-0.36, -0.02, 0), 2), ((0.70, 0.60, 0.44), (0.46, 0.03, 0), -3), ((0.62, 0.48, 0.38), (-0.26, 0.02, 0.575), 6)):
        r.append(joint(caisse_nue(A, L, P, H, poignees=False, ferrures=False, clous=False)).rz(cap).deplace(*o))
    cotes = [((-0.36, -0.02, 0.30), (0.478, 0.352, 0.292)), ((0.46, 0.03, 0.24), (0.392, 0.345, 0.238)), ((-0.26, 0.02, 0.79), (0.362, 0.300, 0.200))]
    vol = [drape.plan(0.0)] + [drape.boite(c, d, 0.02) for c, d in cotes]
    nx, ny = 41, 33
    X, Y = np.meshgrid(np.linspace(-1.22, 1.12, nx), np.linspace(-0.98, 1.02, ny), indexing="ij")
    P0 = np.dstack([X, Y, np.full_like(X, 1.02)])
    Q = drape.tombe(P0, volumes=vol, pas=260, dt=0.010, amorti=0.975, epais=0.012, frott=0.55, soupl=(0.0, 0.35, 2.0))
    # un coin soulevé et rabattu sur le dessus : la caisse et sa planche se voient
    k = np.clip((X + 0.15) / 1.2, 0, 1) * np.clip((-Y - 0.18) / 0.8, 0, 1)
    Q[..., 2] += 0.42 * k ** 1.2
    Q[..., 1] += 0.55 * k
    zones = ["Etoffe:indigo1"] * 8
    zones[5] = "Etoffe:ivoire1"
    libre = np.min([np.linalg.norm(np.maximum(np.abs(Q - c) - d, 0), axis=-1) for c, d in cotes] + [Q[..., 2]], axis=0)
    vent = 0.12 * np.clip((libre - 0.03) / 0.12, 0, 1) * np.clip((np.abs(X - X[25, 0]) - 0.06) / 0.2, 0, 1) * np.clip((np.abs(X - X[12, 0]) - 0.06) / 0.2, 0, 1)
    r.append(A.tenture(Q, zones, 2.34, vent=vent, teinte=0.45))
    # deux cordes qui serrent la bâche : elles épousent sa surface, d'un bord à l'autre
    for i in (12, 25):
        q = Q[i] + [0, 0, 0.010]
        q = q[(q[:, 2] > 0.03)]
        d = np.gradient(q, axis=0)
        n = unit(np.cross(np.array([1.0, 0, 0]), d))
        n *= np.sign(n[:, 2:] + 1e-6)
        r.append(A.corde(list(q[::2] + 0.009 * n[::2]), 0.0125, "Etoffe:corde1", 6))
    return Produit(joint(r), [c_boite(-0.36, -0.02, 0, 0.94, 0.72, 0.60), c_boite(0.46, 0.03, 0, 0.78, 0.70, 0.48), c_boite(-0.26, 0.02, 0.6, 0.72, 0.58, 0.40)])
