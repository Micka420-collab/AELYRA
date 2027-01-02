"""La couture des trempes : le dessin qui dit combien de fois une arme a été améliorée.

Une arme trempée garde son modèle. Une couture de lumière court dessus, de la poignée à la pointe, et bat autant de fois que
l'arme a de trempes, puis se tait. Chaque palier a sa couleur et son point de couture : on les distingue sans voir les couleurs,
et la couture grossit à chaque trempe. Un seul dessin tient les cinq paliers, car la texture ne garde pas un trait : elle
garde l'endroit où l'on se trouve dans la couture, et la matière dessine le point du palier à partir de là.

  R, V   place dans le point, sous la forme cosinus et sinus d'un tour : aucune coupure entre deux points
  B      distance au fil, en travers, signée ; 0,5 est sur le fil
  A      place le long de l'arme, de la poignée à la pointe : la matière la lit pour faire courir chaque battement

Tout y est continu. La texture reste donc petite et le trait net de près. De loin, R et V se moyennent vers 0,5 : la matière le voit
et remplace les points par leur clarté moyenne, au lieu de les laisser scintiller.

Trois tracés suffisent pour les cinq familles : la ligne médiane d'une lame ou d'une branche d'arc, le tour d'un fer de hache,
l'hélice d'un manche ou d'une cloche.
"""
from __future__ import annotations

import math

import numpy as np

from .bruits import lisse

TAU = 2 * math.pi
PALIERS = [dict(nom="marée", point="point devant", couleur=(0.02, 0.20, 0.95), seconde=None, halo=1.0),
           dict(nom="or de midi", point="point arrière", couleur=(1.0, 0.42, 0.015), seconde=None, halo=1.2),
           dict(nom="chanvre clair", point="point de croix", couleur=(0.95, 0.86, 0.62), seconde=None, halo=1.3),
           dict(nom="braise", point="point de chevron", couleur=(1.0, 0.07, 0.003), seconde=None, halo=1.5),
           dict(nom="nacre", point="broderie perlée", couleur=(0.04, 0.80, 0.85), seconde=(0.95, 0.12, 0.62), halo=1.65)]

COTE = 512                  # côté de la texture ; tout y est lisse, le trait est tiré dans la matière
PAS = 3.0                   # longueur d'un point, en centimètres, à l'échelle 1
PORTEE = 2.8                # distance au fil que la texture sait dire, en centimètres, à l'échelle 1
LARGE = 1.15                # demi-largeur du point le plus large
PAS_MANCHE = 11.0           # un tour de fil tous les onze centimètres : le manche reste cousu de partout
CYCLE, BATTEMENT, COURSE = 8.0, 0.56, 0.32      # secondes : le cycle entier, un battement, le temps d'aller de la poignée à la pointe
REPOS = 0.16                # ce qui reste allumé entre deux battements
RUBAN = 12.0                # longueur d'une teinte de nacre, en centimètres


# ---- les cinq points, lus par la matière ------------------------------------------------------------------------------
def dessin(x, t, n):
    """Distance au bord du fil, positive dedans. `x` : place dans le point, de -PAS/2 à PAS/2 ; `t` : en travers ; `n` : palier."""
    a = np.abs(x)
    boudin = lambda x, y, demi, r: r - np.hypot(np.maximum(x - demi, 0), y)

    def segment(x, y, x0, y0, x1, y1, r):
        u, v = x1 - x0, y1 - y0
        k = np.clip(((x - x0) * u + (y - y0) * v) / (u * u + v * v), 0, 1)
        return r - np.hypot(x - x0 - k * u, y - y0 - k * v)
    if n == 1:                                       # devant : des tirets
        return boudin(a, t, 0.70, 0.23)
    if n == 2:                                       # arrière : des points penchés qui se touchent presque, comme un cordon
        penche = lambda x: boudin(np.abs(x * 0.978 + t * 0.208), t * 0.978 - x * 0.208, 1.14, 0.33)
        return np.maximum(penche(x), penche(x - np.where(x < 0, -PAS, PAS)))      # et le voisin, qui dépasse chez lui
    if n == 3:                                       # croix
        return segment(a, np.abs(t), 0, 0, 0.98, 0.98, 0.20)
    if n == 4:                                       # chevron : une ligne brisée, barrée à chaque sommet
        z = segment(a, t, 0, 0.84, PAS / 2, -0.84, 0.19)
        return np.maximum(z, np.maximum(boudin(a, t - 0.84, 0.40, 0.19), boudin(PAS / 2 - a, t + 0.84, 0.40, 0.19)))
    s, c = np.sin(TAU * a / PAS), np.cos(TAU * a / PAS)         # broderie : deux fils qui s'enlacent, une perle dans chaque boucle
    fils = 0.15 - np.abs(np.abs(t) - 0.98 * np.abs(s)) / np.sqrt(1 + (0.98 * TAU / PAS * c) ** 2)
    return np.maximum(fils, 0.36 - np.hypot(a - PAS / 4, t))


def trous(x, t, n):
    """Distance au bord des trous où le fil entre dans le métal, positive dedans. Un trou à chaque bout de point."""
    a, b = np.abs(x), np.abs(t)
    if n == 1:
        return 0.24 - np.hypot(a - 1.03, t)
    if n == 2:
        return 0.27 - np.hypot(PAS / 2 - a, t)
    if n == 3:
        return 0.25 - np.hypot(a - 1.10, b - 1.10)
    if n == 4:
        return 0.21 - np.minimum(np.hypot(a - 0.64, t - 0.84), np.hypot(PAS / 2 - a - 0.64, t + 0.84))
    return 0.24 - np.hypot(np.minimum(a, PAS / 2 - a), t)


def _moyennes():
    x, t = np.meshgrid(np.linspace(-PAS / 2, PAS / 2, 181), np.linspace(-LARGE, LARGE, 161))
    return [round(float((dessin(x, t, n) > 0).mean()), 3) for n in range(1, 6)]


MOYENNES = _moyennes()      # part de la bande couverte par chaque point : sa clarté quand on ne distingue plus les points


def lit(c, n, flou=0.04, long=100.0):
    """Ce que calcule la matière : `c` est la texture (0 à 1), `n` le palier, `flou` la taille d'un pixel sur l'arme, en centimètres.

    Renvoie le fil, le halo et le trou (0 à 1), puis la couleur du fil avec ses brins tordus."""
    u, v = c[..., 0] * 2 - 1, c[..., 1] * 2 - 1
    net = np.clip((np.hypot(u, v) - 0.35) / 0.40, 0, 1)
    s = c[..., 3] * long
    x = (np.arctan2(v, u) / TAU % 1 - 0.5) * PAS
    t = (c[..., 2] * 2 - 1) * PORTEE
    t = t + 0.06 * np.sin(1.9 * s) + 0.04 * np.sin(0.73 * s + 1.0)        # cousu à la main : la ligne respire un peu
    d, b = dessin(x, t, n), np.abs(t)
    fil = lisse(d, -flou, flou) * net + (1 - net) * MOYENNES[n - 1] * lisse(b, LARGE + flou, LARGE - flou)
    large = PALIERS[n - 1]["halo"]
    bande = np.clip(1 - (b - LARGE) / large, 0, 1)                # la broderie est si serrée que sa lumière ne fait qu'un ruban
    halo = bande if n == 5 else np.clip(1 + d / large, 0, 1) * net + (1 - net) * bande
    trou = lisse(trous(x, t, n), -flou, flou) * net * (1 - fil)
    brins = 1 - net * (1 - (0.62 + 0.38 * lisse(d, 0, 0.15)) * (1 + 0.24 * np.clip(1 - 7 * flou, 0, 1) * np.sin(TAU * (2.6 * x + 3.4 * t))))
    p = PALIERS[n - 1]
    a, z = np.array(p["couleur"]), np.array(p["seconde"] or p["couleur"])
    k = lisse(np.sin(np.pi * s / RUBAN), -0.14, 0.14)             # la nacre change de teinte tous les douze centimètres
    k = np.where(np.hypot(np.abs(x) - PAS / 4, t) < 0.42, 1 - k, k)          # et chaque perle prend l'autre
    return fil, halo ** 2, trou, (z + (a - z) * k[..., None]) * brins[..., None]


def battement(place, temps, n):
    """Clarté de la couture : `n` battements qui courent vers la pointe, puis le repos."""
    c = temps % CYCLE - COURSE * place
    f = c / BATTEMENT
    bat = (c >= 0) & (f < n)
    f = f % 1
    return REPOS + (1 - REPOS) * bat * lisse(f, 0, 0.14) * np.exp(-4.0 * f) * 1.75


# ---- où passe le fil ------------------------------------------------------------------------------------------------
def _aire(p):
    t = p.m.tri()
    a, b, c = p.m.v[t[:, 0]], p.m.v[t[:, 1]], p.m.v[t[:, 2]]
    return float(np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2)


def _plus_grande(bas, ok):
    l = [p for p in bas.pieces if not p.flotte and ok(p)]
    return max(l, key=_aire) if l else None


def _mediane(v, bas_, haut_, n=70):
    """Milieu de la pièce, tranche par tranche : (hauteur, x du milieu, demi-largeur), lissé."""
    z = np.linspace(bas_, haut_, n)
    e = (haut_ - bas_) / n * 1.3
    m = np.full((n, 2), np.nan)
    for i, h in enumerate(z):
        x = v[np.abs(v[:, 2] - h) < e, 0]
        if len(x) > 1:
            m[i] = (x.min() + x.max()) / 2, (x.max() - x.min()) / 2
    for c in (0, 1):
        ok = np.isfinite(m[:, c])
        m[:, c] = np.interp(z, z[ok], m[ok, c]) if ok.any() else 0.0
        q = np.pad(m[:, c], 4, mode="edge")
        m[:, c] = np.convolve(q, np.hanning(11)[1:-1] / np.hanning(11).sum(), "valid")
    return z, m[:, 0], m[:, 1]


def _rang(s, long, k):
    """Place dans la suite des points, en nombre entier de points, et dépassement aux deux bouts, en centimètres."""
    n = max(1, round(long / (PAS * k)))
    return s / long * n, np.maximum(np.maximum(-s, s - long), 0)


def _ligne(P, N, v, z0, z1, k=None, face=0.30):
    """Couture sur la ligne médiane d'une pièce plate, lue sur ses deux faces. Une pièce étroite reçoit des points plus petits."""
    z, xc, lr = _mediane(v, z0, z1)
    k = k or float(np.clip(np.median(lr) / (LARGE + 0.55), 0.45, 1.0))
    pente = np.gradient(xc, z)
    long = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xc), np.diff(z)))])
    h = P[:, 2]
    p = np.interp(h, z, pente)
    cos = 1 / np.sqrt(1 + p ** 2)
    ecart = P[:, 0] - np.interp(h, z, xc)
    s = np.interp(h, z, long) + np.minimum(h - z0, 0) + np.maximum(h - z1, 0) + ecart * p * cos
    rang, sort = _rang(s, long[-1], k)
    large = np.interp(h, z, lr)                      # une pièce trop fine n'a plus de place pour un point
    return rang, (ecart * cos) / k, sort / k, (np.abs(N[:, 1]) > face) & (large > 0.25), np.clip((h - z0) / (z1 - z0), 0, 1), k


def _helice(P, z0, z1, tours, k=1.0, phase=0.0):
    """Couture qui tourne autour d'un manche ou d'une robe de cloche : on la voit de partout."""
    r, a = np.hypot(P[:, 0], P[:, 1]), np.arctan2(P[:, 1], P[:, 0])
    u = (P[:, 2] - z0) / (z1 - z0)
    q = np.linspace(0, 1, 65)
    rayon = np.array([np.median(r[np.abs(u - x) < 0.03]) if (np.abs(u - x) < 0.03).any() else np.nan for x in q])
    ok = np.isfinite(rayon)
    rayon = np.interp(q, q[ok], rayon[ok])
    vite = np.hypot(z1 - z0, TAU * tours * rayon)              # longueur de fil par unité de hauteur
    long = np.concatenate([[0], np.cumsum((vite[1:] + vite[:-1]) / 2 * np.diff(q))])
    e = ((a - phase - TAU * tours * u + np.pi) % TAU - np.pi) * r
    n = np.hypot(z1 - z0, TAU * tours * r)
    cos, sin = (z1 - z0) / n, TAU * tours * r / n
    s = np.interp(u, q, long) + np.minimum(u, 0) * vite[0] + np.maximum(u - 1, 0) * vite[-1] + e * sin
    rang, sort = _rang(s, long[-1], k)
    return rang, e * cos / k, sort / k, np.ones(len(P), bool), np.clip(u, 0, 1), k


def _tour(P, N, d, v, dv, k=1.0, retrait=3.3, face=0.30):
    """Couture qui suit le bord d'une plaque, à distance constante du fil. La longueur se mesure sur la courbe elle-même."""
    from scipy.interpolate import griddata
    from scipy.spatial import cKDTree
    from skimage.measure import find_contours
    retrait = min(retrait, 0.52 * float(np.max(dv)))
    a, b, pas = v[:, [0, 2]].min(0) - 1, v[:, [0, 2]].max(0) + 1, 0.25
    x, z = np.arange(a[0], b[0], pas), np.arange(a[1], b[1], pas)
    g = griddata(v[:, [0, 2]], dv, tuple(np.meshgrid(x, z, indexing="ij")), method="linear", fill_value=-1.0)
    c = max(find_contours(g, retrait), key=len) * pas + a
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    s = np.linspace(0, l[-1], max(64, int(l[-1] / 0.05)), endpoint=False)
    c = np.stack([np.interp(s, l, c[:, 0]), np.interp(s, l, c[:, 1])], 1)
    i = cKDTree(c).query(P[:, [0, 2]])[1]
    rang, _ = _rang(s[i], l[-1], k)
    return rang, (d - retrait) / k, np.zeros(len(P)), np.abs(N[:, 1]) > face, k


def masque(famille, haut, bas, b, tampon):
    """La couture pour chaque texel occupé : quatre valeurs de 0 à 1, et sa description. Rien pour un objet qui n'est pas une arme."""
    f = tampon["num"][tampon["masque"]]
    P = (b.v[f] * tampon["poids"][..., None]).sum(1)
    N = (b.n[f] * tampon["poids"][..., None]).sum(1)
    piece = b.piece[f]
    noms = [p.nom for p in bas.pieces]
    travers, rang, place = np.full(len(P), PORTEE), np.full(len(P), np.nan), np.zeros(len(P))
    echelles = []

    def pose(p, r, de=0.0, a=1.0):
        i = np.flatnonzero(piece == noms.index(p.nom))
        x, t, sort, ok, u, k = r(i)
        t = np.where(t < 0, -1.0, 1.0) * (np.abs(t) + 2.5 * sort)     # au bout du fil, tout s'éloigne : le halo s'éteint en rond
        vide = ~np.isfinite(rang[i])                 # hors du fil, le texel garde son côté : deux voisins de signes contraires
        travers[i] = np.where(vide, np.copysign(PORTEE, t), travers[i])       # feraient naître un faux fil entre eux
        mieux = ok & (np.abs(t) < np.abs(travers[i]))
        travers[i], rang[i] = np.where(mieux, t, travers[i]), np.where(mieux, x, rang[i])
        place[i] = np.where(mieux, de + (a - de) * u, place[i])
        echelles.append(k)
    plaque = lambda p: "d" in p.m.att
    haute = lambda p: np.ptp(p.m.v[:, 2])
    sculpt = {p.nom: p for p in haut.pieces}
    if famille == "epees":
        p = _plus_grande(bas, lambda p: plaque(p) and haute(p) > 25)
        z0, z1 = p.m.v[:, 2].min(), p.m.v[:, 2].max()
        L = z1 - z0
        pose(p, lambda i: _ligne(P[i], N[i], sculpt[p.nom].m.v, z0 + 0.05 * L, z1 - 0.09 * L))
        genre, etendue = "ligne", (z0, z1)
    elif famille == "haches":
        m = next(p for p in bas.pieces if p.nom == "manche")
        fers = [p for p in bas.pieces if plaque(p) and not p.flotte and haute(p) > 25]
        z1 = min(p.m.v[:, 2].min() for p in fers) + 2
        pose(m, lambda i: _helice(P[i], 10.0, z1, (z1 - 10.0) / PAS_MANCHE, 0.6, 0.6), 0.0, 0.45)
        for p in fers:
            a, e, h = p.m.v[:, 2].min(), p.m.v[:, 2].max(), sculpt[p.nom].m

            def autour(i, a=a, e=e, h=h):
                x, t, sort, ok, k = _tour(P[i], N[i], tampon["T"]["d"][i], h.v, np.asarray(h.att["d"], float))
                return x, t, sort, ok, np.clip((P[i, 2] - a) / (e - a), 0, 1), k
            pose(p, autour, 0.45, 1.0)
        genre, etendue = "hélice et tour", (10.0, max(p.m.v[:, 2].max() for p in fers))
    elif famille == "batons":
        m = next(p for p in bas.pieces if p.nom == "manche")
        z1 = m.m.v[:, 2].max() - 1.0
        pose(m, lambda i: _helice(P[i], -46.0, z1, (z1 + 46.0) / PAS_MANCHE, 0.6))
        genre, etendue = "hélice", (-46.0, z1)
    elif famille == "cloches":
        for p in [p for p in bas.pieces if not p.flotte and p.m.v[:, 2].min() > 6 and haute(p) > 14]:
            pose(p, lambda i: _helice(P[i], 9.5, 28.5, 2.0, 0.65, 0.4))
        genre, etendue = "hélice", (10.0, 28.5)
    elif famille == "arcs":
        l = [p for p in bas.pieces if not p.flotte and haute(p) > 14 and np.abs(p.m.v[:, 2]).max() > 38 and "corde" not in p.nom]
        g = max((_aire(p) for p in l), default=0)
        for p in [p for p in l if _aire(p) > 0.55 * g]:
            s = 1.0 if p.m.v[:, 2].mean() > 0 else -1.0
            v = sculpt[p.nom].m.v * (1, 1, s)
            z0, z1 = max(v[:, 2].min(), 8.0), v[:, 2].max() - 3.0
            pose(p, lambda i: _ligne(P[i] * (1, 1, s), N[i], v, z0, z1), max(z0 / 82.0, 0), z1 / 82.0)
        genre, etendue = "deux lignes", (-80.0, 80.0)
    else:
        return None, None
    cousu = np.isfinite(rang)
    a = TAU * np.where(cousu, rang, 0.5)
    r = np.stack([0.5 + 0.5 * np.cos(a), 0.5 + 0.5 * np.sin(a), np.clip(0.5 + 0.5 * travers / PORTEE, 0, 1), np.clip(place, 0, 1)], 1)
    return r, dict(texture="Couture", trace=genre, etendue_cm=[round(float(x), 1) for x in etendue], echelles=sorted({round(k, 2) for k in echelles}), part_cousue=round(float((np.abs(travers) < LARGE).mean()), 4),
                   pas_cm=PAS, portee_cm=PORTEE, cycle_s=CYCLE, paliers=[dict(p, couleur=list(p["couleur"]), seconde=list(p["seconde"]) if p["seconde"] else None) for p in PALIERS],
                   note="R et V : place dans le point (cosinus, sinus) ; B : distance au fil, en travers ; A : place de la poignée vers la pointe. Le point de chaque palier est dessiné par la matière : tools/objets/unreal/couture.hlsl.")


def texture(valeurs, masque_, cote=COTE):
    """Range les quatre valeurs dans une petite image, première ligne en haut. Chaque texel est la moyenne des texels cousus qu'il couvre."""
    from . import atlas as A
    H, L = masque_.shape
    k = max(1, L // cote)
    im = np.zeros((H, L, 4))
    im[masque_] = valeurs
    somme = lambda a: a.reshape(H // k, k, L // k, k, *a.shape[2:]).sum((1, 3))
    n = somme(masque_.astype(float))
    plein = n > 0
    petit = somme(im) / np.maximum(n, 1)[..., None]
    r = A.remplit((np.clip(petit, 0, 1) * 255 + 0.5).astype(np.uint8), plein)
    return r[::-1]


def peint(image, n, cote=2048, instant=None, long=100.0, flou=0.04):
    """La couture telle que la matière l'affiche, agrandie comme le fait une carte graphique, première ligne en haut :
    le fil, le halo, le trou, la couleur et la clarté du battement.

    `instant` : secondes dans le cycle ; sans lui, chaque point est montré au plus fort."""
    import cv2
    c = cv2.resize(np.asarray(image, np.float32) / 255, (cote, cote), interpolation=cv2.INTER_LINEAR)
    return *lit(c, n, flou, long), np.ones(c.shape[:2]) if instant is None else battement(c[..., 3], instant, n)
