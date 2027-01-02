"""Ce que les armes ont en commun : aciers, poignées, gardes, pommeaux, points de suture et cerclages.

Repère de toutes les armes : origine au centre de la prise, +Z le long de l'arme, +X vers le tranchant, centimètres.
Les repères (`lame_talon`, `lame_pointe`, `main_gauche`, `foyer`…) sont rangés dans `o.reperes` et partent dans le JSON du modèle.
"""
from __future__ import annotations

import math

import numpy as np

from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import plaque as P
from ..atelier.bruits import bosses, cellules, cretes, fbm, lisse
from .communs import TAU

AMBRE = dict(couleur=(1.0, 0.17, 0.004), coeur=(1.0, 0.42, 0.03))
VERT = dict(couleur=(0.0, 0.55, 0.20), coeur=(0.10, 0.95, 0.42))
BLEU = dict(couleur=(0.0, 0.16, 1.0), coeur=(0.03, 0.42, 1.0))
VIOLET = dict(couleur=(0.42, 0.02, 1.0), coeur=(0.62, 0.22, 1.0))
BRAISE = dict(couleur=(1.0, 0.06, 0.0), coeur=(1.0, 0.26, 0.01))
NACRE = dict(couleur=(0.02, 0.38, 0.80), coeur=(0.25, 0.75, 1.0))

CU = ("cuivre_arme", M.cuivre, dict(graine=4, oxy=0.35))
CU_V = ("cuivre_verdi", M.cuivre, dict(graine=6, oxy=1.0))
FER = ("fer_noir", M.fer, dict(graine=3, rouille=0.20))
IV = ("ivoire_arme", M.ivoire, dict(graine=3))
CORDE = ("corde_arme", M.corde, dict(graine=5))
CUIR = ("cuir_arme", M.cuir, dict(graine=3))


def cuir(nom, clair, sombre, graine=3, **k):
    return (nom, M.cuir, dict(clair=clair, sombre=sombre, graine=graine, **k))


CUIR_NOIR = cuir("cuir_noir", (0.090, 0.066, 0.052), (0.026, 0.019, 0.016))
CUIR_BLEU = cuir("cuir_indigo", (0.066, 0.092, 0.150), (0.020, 0.028, 0.055))
CUIR_ROUX = cuir("cuir_roux", (0.27, 0.105, 0.040), (0.080, 0.028, 0.012))
CUIR_VERT = cuir("cuir_vert", (0.090, 0.130, 0.070), (0.026, 0.040, 0.022))


def lum(nom, c, force=3.0):
    """Lumière d'arme : bord franc, cœur plus vif. La force est ramenée là où l'écran garde la couleur, jamais au blanc."""
    return (nom, M.feu, dict(c, force=min(0.42 + 0.115 * force, 1.6)))


# ---- aciers -----------------------------------------------------------------------------------------------------
def acier(g, graine=0, fil=1.1, plat=((0.032, 0.033, 0.038), (0.096, 0.096, 0.102)), vif=(0.50, 0.50, 0.505), rouille=0.22, trempe=0.0, martele=0.0, sens="z", use=0.9):
    """Acier forgé : le plat reste noir de forge, le biseau est poli. `trempe` colore le bord, du paille au bleu."""
    p = g.pos()
    b = M.metal(g, plat[0], plat[1], tuple(x * 0.72 for x in vif), ((0.10, 0.032, 0.012), (0.27, 0.095, 0.030)), graine, martele, use, rouille, 0.44, 0.5)
    d = g.att("d")
    n = (g.bruit(p, 0.9, 3, 0.55, 0.2, graine + 20) - 0.5) * fil * 0.35
    m = (d + n).lisse(fil * 1.05, fil * 0.86) * (d + n * 0.2).lisse(0.0, 0.03)
    q = p * ((1.0, 1.0, 0.05) if sens == "z" else (0.05, 1.0, 1.0))
    ra = g.bruit(q, 0.045, 3, 0.65, 0, graine + 21)
    v = g.mel(tuple(x * 0.62 for x in vif), vif, (ra * 0.7 + g.bruit(p, 1.8, 3, 0.55, 0, graine + 22) * 0.6 - 0.15).borne(0.1, 0.9))
    if trempe:
        e = (d + (g.bruit(p, 1.3, 4, 0.6, 0.2, graine + 23) - 0.5) * 0.9) / (fil * 1.9)
        t = g.rampe(e.borne(0, 1), [(0.0, (0.62, 0.60, 0.56)), (0.20, (0.66, 0.47, 0.22)), (0.38, (0.46, 0.20, 0.115)), (0.54, (0.24, 0.105, 0.24)), (0.70, (0.075, 0.150, 0.36)), (0.88, (0.14, 0.24, 0.30)), (1.0, (0.13, 0.13, 0.135))])
        v = g.mel(v, t, trempe)
        m = m.max((d + n).lisse(fil * 2.0, fil * 1.6) * trempe)
    c = g.mel(b["couleur"], v, m)
    r = g.mel(b["rug"], 0.20 + 0.0, m) + ra * 0.10 * m
    h = b["relief"] * (1.0 - m * 0.85) + ra * 0.0025 * m
    return dict(couleur=c, rug=r, metal=b["metal"], relief=h)


def ACIER(nom="acier", **k):
    return (nom, acier, k)


def pierre(g, graine=0, clair=(0.21, 0.20, 0.19), sombre=(0.055, 0.052, 0.055), mousse=0.0, lit_=0.55, polie=0.0, use=0.85):
    """Pierre de strate : des lits serrés, l'arête blanchie, le creux noir."""
    p = g.pos()
    a = p.z + p.x * 0.18 + (g.bruit(p, 3.2, 3, 0.5, 0, graine) - 0.5) * 1.6
    li = (a / lit_ + g.bruit(p, 0.8, 3, 0.5, 0, graine + 1) * 0.6).sin() * 0.5 + 0.5
    c = g.mel(sombre, clair, (g.bruit(p, 1.6, 5, 0.6, 0.3, graine + 2) * 0.8 + li * 0.45 - 0.15).borne(0.1, 0.9))
    c = g.mel(c, (0.235, 0.160, 0.095), g.bruit(p * (1, 1, 2.2), 2.1, 4, 0.55, 0, graine + 3).lisse(0.56, 0.68) * 0.6)
    c = g.mel(c, (0.47, 0.445, 0.40), M.usure(g, p, graine, 0.60, 0.18) * use)
    if mousse:
        v = (g.normale().z * 0.5 + g.bruit(p, 1.5, 5, 0.6, 0.3, graine + 5)).lisse(0.74, 0.92) * mousse
        c = g.mel(c, g.mel((0.040, 0.075, 0.012), (0.16, 0.22, 0.050), g.bruit(p, 0.16, 3, 0.6, 0, graine + 6)), v)
    c = g.mel(c, (0.014, 0.012, 0.013), M.crasse(g, p, graine, 0.40, 0.45) * 0.9)
    return dict(couleur=c, rug=0.80 - 0.45 * polie, relief=(g.bruit(p, 0.22, 5, 0.66, 0.2, graine) - 0.5) * 0.07 * (1 - 0.7 * polie) + li * 0.012, vernis=0.5 * polie, vernis_rug=0.2)


def braise(g, graine=0, force=5.0, ech=1.0, croute=(0.018, 0.015, 0.015), seuil=0.10):
    """Scorie fendue : la croûte noire laisse voir le feu dans ses fentes."""
    p = g.pos()
    q = p + g.bruit3(p, 1.6 * ech, 2, graine) * 0.6 * ech
    d = g.cellules(q, 1.25 * ech, "DISTANCE_TO_EDGE") + (g.bruit(p, 0.35 * ech, 4, 0.6, 0, graine) - 0.5) * 0.09
    f = d.lisse(seuil, 0.0)
    c = g.mel(croute, (0.085, 0.066, 0.058), g.bruit(p, 0.5 * ech, 5, 0.65, 0.3, graine + 1).lisse(0.35, 0.75))
    l = g.mel((0.75, 0.075, 0.006), (1.0, 0.50, 0.10), d.lisse(seuil * 0.75, 0.0))
    return dict(couleur=c, rug=0.78, relief=d.borne(0, 0.4) * 0.5 * ech + g.bruit(p, 0.2 * ech, 4, 0.65, 0, graine + 2) * 0.05, lueur=l * f, force=force)


def ambre_clair(g, graine=0, clair=(1.0, 0.56, 0.13), sombre=(0.85, 0.24, 0.020), nuage=0.5, lueur=0.0):
    """Sève durcie qu'on voit de part en part : claire au bord, rousse au cœur, quelques bulles."""
    p = g.pos()
    n = g.bruit(p, 1.8, 4, 0.55, 0.4, graine)
    c = g.mel(clair, sombre, (n * 0.9 + g.att("d") * 0.10 - 0.15).borne(0.15, 0.95))
    v = g.bruit(p * (1, 1, 0.5), 0.9, 5, 0.6, 0.6, graine + 1).lisse(0.56, 0.74) * nuage
    b = g.cellules(p, 0.55, "F1").lisse(0.055, 0.03)
    c = g.mel(c, (1.0, 0.80, 0.42), b * 0.7)
    r = dict(couleur=c, rug=0.05, trans=1.0, ior=1.45, sss=0.0, vernis=0.6, vernis_rug=0.04, relief=(g.bruit(p, 0.7, 3, 0.5, 0, graine + 2) - 0.5) * 0.012)
    r["trans"] = g.mel(0.92, 0.35, v)
    if lueur:
        r["lueur"], r["force"] = c, lueur
    return r


def corail(g, graine=0, clair=(0.62, 0.27, 0.20), sombre=(0.22, 0.060, 0.052), bout=(0.88, 0.74, 0.62)):
    p = g.pos()
    c = M.patine(g, p, clair, sombre, graine, (2.2, 0.6, 0.18), 1.0)
    pt = g.cellules(p, 0.34, "F1").lisse(0.05, 0.13)
    c = g.mel(bout, c, pt)
    c = g.mel(c, bout, g.att("bout").borne(0, 1) * 0.85)
    c = g.mel(c, (0.045, 0.014, 0.014), M.crasse(g, p, graine, 0.42, 0.5) * 0.8)
    return dict(couleur=c, rug=0.55, relief=pt * -0.035 + g.bruit(p, 0.25, 4, 0.6, 0, graine) * 0.03, sss=0.18, sss_rayon=0.12)


def nacre_mat(g, graine=0, a=(0.70, 0.76, 0.76), b=(0.86, 0.72, 0.74), lignes=1.0):
    p = g.pos()
    q = g.bruit3(p, 2.2, 2, graine)
    t = (p.z * 0.55 + p.x * 0.35 + q.x * 2.4).sin() * 0.5 + 0.5
    c = g.mel(a, b, t)
    c = g.mel(c, (0.55, 0.72, 0.62), ((p.y * 0.8 + q.y * 2.6).sin() * 0.5 + 0.5) * 0.45)
    li = ((p.z + q.z * 0.8) / 0.10).sin() * 0.5 + 0.5
    c = g.mel(c, (0.16, 0.14, 0.13), M.crasse(g, p, graine, 0.40, 0.45) * 0.7)
    return dict(couleur=c, rug=0.22, relief=li * 0.003 * lignes, vernis=0.8, vernis_rug=0.08, film=430.0, sss=0.12, sss_rayon=0.1)


# ---- poignées -----------------------------------------------------------------------------------------------------
def ovale(k=0.78):
    """Section ovale : large du côté du tranchant (x), mince à plat (y)."""
    return lambda t: 1 / np.sqrt(np.cos(t) ** 2 + (np.sin(t) / k) ** 2)


def fusee(o, z0, z1, r=1.65, genre="cuir", matiere=None, k=0.80, galbe=0.10, pas=2.0, graine=0, nom="fusee", tors=1):
    """Poignée. `genre` : cuir en lanière, corde, fil de cuivre ou bois nu. `galbe` : renflement au milieu."""
    H = z1 - z0
    ray = lambda z: r * (1 + galbe * np.sin(np.pi * np.clip((z - z0) / H, 0, 1)) - galbe * 0.4)
    pr = [(0, z0), (r * 0.98, z0), (float(ray(z0 + H * 0.25)), z0 + H * 0.25), (float(ray(z0 + H * 0.5)), z0 + H * 0.5), (float(ray(z0 + H * 0.75)), z0 + H * 0.75), (r * 0.98, z1), (0, z1)]
    pr[1] += ("v",)
    pr[-2] += ("v",)
    if genre == "corde":
        o.ajoute(nom + "_ame", F.tour([(0, z0), (r * 0.86, z0, "v"), (r * 0.86, z1, "v"), (0, z1)], section=ovale(k)), matiere or CORDE, vif=50)
        rc = 0.30
        n = int(H / (rc * 1.92))
        s = np.linspace(0, TAU * n, int(n * (46 if F.fin() else 7)) + 2)
        zz = z0 + rc + (H - 2 * rc) * s / s[-1]
        se = ovale(k)
        rr = (ray(zz) - rc * 0.8) * se(s)
        if F.fin():
            c = np.stack([rr * np.cos(s), rr * np.sin(s), zz + 0.03 * np.sin(s * 0.37 + graine)], 1)
            o.ajoute(nom, F.corde(c, rc, 3, poils=0.07, graine=graine), matiere or CORDE, vif=70)
        else:
            o.pieces.pop()
            o.ajoute(nom, F.tour(pr, section=ovale(k)), matiere or CORDE, vif=50)
        return ray
    if genre == "bois":
        rel = lambda t, s, rr, z: 0.02 * fbm(np.stack([rr * np.cos(t), rr * np.sin(t), z * 0.3], -1), 0.9, 4, graine)
        o.ajoute(nom, F.tour(pr, section=ovale(k), relief=rel), matiere or ("bois_arme", M.bois, dict(graine=graine)), vif=50)
        return ray
    fil = genre == "fil"
    pas = 0.36 if fil else pas

    def rel(t, s, rr, z):
        a = ((z - z0) / pas - tors * t / TAU + 0.12 * fbm(np.stack([np.cos(t), np.sin(t), z * 0.2], -1), 1.0, 2, graine)) % 1.0
        if fil:
            return 0.11 * np.sqrt(np.clip(1 - (2 * a - 1) ** 2, 0, 1)) - 0.05
        h = 0.13 * a ** 0.8 * lisse(a, 1.0, 0.93) - 0.05 * lisse(a, 0.10, 0.0)
        h = h + 0.035 * np.exp(-((a - 0.86) / 0.035) ** 2) * (0.5 + 0.5 * np.sin(t * 34 + z * 9))
        return h + 0.03 * fbm(np.stack([rr * np.cos(t), rr * np.sin(t), z], -1), 0.8, 4, graine + 1)
    o.ajoute(nom, F.tour(pr, section=ovale(k), relief=rel), matiere or (CU if fil else CUIR), vif=60)
    return ray


def virole(o, z, larg, r, k=0.80, epais=0.28, matiere=CU, nom="virole", graine=0, profil="jonc", ouvert=0.0, angle=0.0):
    """Bague autour d'un manche. `ouvert` : degrés laissés libres, pour le cercle qui ne ferme pas."""
    se = ovale(k)
    op = math.radians(ouvert)

    def f(u, v):
        a = angle + op / 2 + v * (TAU - op)
        x = 2 * u - 1
        b = np.sqrt(np.clip(1 - np.abs(x) ** 3.2, 0, 1)) if profil == "jonc" else np.clip(1.6 * (1 - np.abs(x)), 0, 1)
        rr = (r * se(a) if k != 1 else r) + epais * (0.25 + 0.75 * b)
        if profil == "gorge":
            rr = rr - epais * 0.45 * np.exp(-(x / 0.28) ** 2)
        return np.stack([rr * np.cos(a), rr * np.sin(a), z + x * larg / 2], -1)
    nu, nv = (24, 300) if F.fin() else (3, max(7, F.cotes(r)))
    m = F.nappe(f, nu, nv, ferme_v=ouvert == 0)
    if (m.normales()[:, :2] * m.v[:, :2]).sum(1).mean() < 0:
        m.retourne()
    if F.fin():
        m.gonfle(0.05 * epais * fbm(m.v, larg * 0.7, 3, graine) - 0.10 * epais * lisse(cretes(m.v, larg * 0.6, 3, graine + 1), 0.66, 0.92))
    if ouvert:
        m = m + F.nappe(lambda u, v: f(u, v) * [0.90, 0.90, 1], nu, nv).retourne() if F.fin() else m
    return o.ajoute(nom, m, matiere, vif=50)


def cabochon(o, p, r, matiere, nom="cabochon", vers=(0, -1, 0), aplati=0.55, monture=None):
    """Goutte sertie : pierre, sève ou lumière."""
    b = F.tour([(0, 0), (r, 0, "v"), (r * 0.86, r * aplati * 0.55), (r * 0.45, r * aplati * 0.92), (0, r * aplati)])
    R = F.vers(vers)
    o.ajoute(nom, b.matrice(R, p), matiere, vif=40)
    if monture:
        t = np.linspace(0, TAU, 120 if F.fin() else 10, endpoint=False)
        o.ajoute(nom + "_monture", F.tube(np.stack([r * 1.02 * np.cos(t), r * 1.02 * np.sin(t), 0 * t + 0.04], 1), r * 0.16, ferme=True).matrice(R, p), monture, vif=60)


def agrafe(p, d, larg, haut, r, face=-1, pique=0.35):
    """Point de suture en fil de cuivre, posé en travers d'une fente. `p` centre, `d` direction dans le plan (x, z)."""
    d = np.array([d[0], 0, d[1]], float)
    d /= np.linalg.norm(d)
    n = np.array([0, face, 0], float)
    q = [p + d * s * larg / 2 + n * h for s, h in ((-1, -pique), (-0.98, haut * 0.55), (-0.72, haut), (0, haut * 1.10), (0.72, haut), (0.98, haut * 0.55), (1, -pique))]
    return F.tube(F.courbe(np.array(q), 40), lambda t: r * (1 - 0.15 * np.abs(2 * t - 1) ** 3))


def coulee(ligne, r, y, face=-1, graine=0, bosse=0.30):
    """Cordon de sève durcie posé dans une fente du plat, à la profondeur `y`."""
    l = np.asarray(ligne, float)
    c = np.stack([l[:, 0], np.full(len(l), y * -face * -1.0), l[:, 1]], 1)
    k = lambda t: r * (0.85 + bosse * 0.5 * np.sin(t * 23 + graine) * np.sin(t * 9.1 + 2 * graine) + bosse * 0.3 * np.sin(t * 57 + graine)) * np.clip(np.minimum(t, 1 - t) * 14, 0.15, 1) ** 0.5
    m = F.tube(F.courbe(c, 240 if F.fin() else 14), k, aplati=0.55, haut=(0, 1, 0))
    return m


def brise(a, b, casse=0.6, n=9, graine=0):
    """Ligne brisée entre deux points du plan (x, z)."""
    g = np.random.default_rng(graine)
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = np.linspace(0, 1, n)
    d = b - a
    q = np.array([-d[1], d[0]]) / np.linalg.norm(d)
    e = g.uniform(-1, 1, n) * casse
    e[[0, -1]] = 0
    t[1:-1] += g.uniform(-0.25, 0.25, n - 2) / n
    return a + d * t[:, None] + q * e[:, None]


def reperes(o, **k):
    """Points d'attache en centimètres, dans le repère de l'arme."""
    if not hasattr(o, "reperes"):
        o.reperes = {}
    for n, v in k.items():
        o.reperes[n] = v if isinstance(v, dict) else [round(float(x), 2) for x in v] if hasattr(v, "__len__") else v


def finit(o, kx=1.35, ky=1.20, fixes=(), garde=9.0):
    """Dernière passe d'une épée. Élargit la lame au-dessus de la garde, pour qu'elle se lise de loin ; les pièces rondes
    (`fixes`) suivent sans se déformer. Sur l'icône, la poignée se raccourcit elle aussi."""
    kb = F.long(1.0) ** 0.45
    g = lambda z, k: 1 + (k - 1) * lisse(z, garde, garde + 5)
    bas = lambda z: np.where(z < garde, garde + (z - garde) * kb, z)
    for p in o.pieces:
        v = p.m.v
        c = (v.min(0) + v.max(0)) / 2
        if p.nom in fixes:
            v += np.array([c[0] * (g(c[2], kx) - 1), c[1] * (g(c[2], ky) - 1), 0])
        else:
            v[:, 0] *= g(v[:, 2], kx)
            v[:, 1] *= g(v[:, 2], ky)
        if kb < 1:
            if np.ptp(v[:, 2]) < 5.5:
                v[:, 2] += float(bas(c[2])) - c[2]
            else:
                v[:, 2] = bas(v[:, 2])
    for n, r in getattr(o, "reperes", {}).items():
        if isinstance(r, list) and len(r) == 3 and n != "lueur":
            r[0], r[1], r[2] = round(r[0] * float(g(r[2], kx)), 2), round(r[1] * float(g(r[2], ky)), 2), round(float(bas(r[2])), 2)
    return o


def queue(o, z0, z1, r, k, matiere, nom, relief=None, profil=None):
    """Pommeau tourné, à section ovale."""
    H = z1 - z0
    pts = profil or [(0, 0), (0.55, 0.0), (0.95, 0.22), (1.0, 0.52), (0.82, 0.84), (0.60, 1.0, "v"), (0, 1.0)]
    m = F.tour([(p[0] * r, z0 + p[1] * H) + tuple(p[2:]) for p in pts], section=ovale(k), relief=relief)
    return o.ajoute(nom, m, matiere, vif=50)


# ---- manches longs ----------------------------------------------------------------------------------------------
def raccourci(tete):
    """Hauteur sur un long manche : l'icône raccourcit seulement ce qui est sous la tête."""
    return lambda z: tete + F.long(z - tete) if z < tete else float(z)


def manche(o, bas=-52.0, haut=92.0, r=1.55, matiere=None, graine=0, galbe=0.12, prise=None, pied=FER, courbe_=0.0, Z=float, prises=((-9.0, 9.0), (-49.0, -33.0)), rel=None):
    """Manche de bois ovale, un peu plus gros au pied et sous la tête. La partie entre les mains reste nue.

    `Z` place une hauteur réelle ; l'icône s'en sert pour raccourcir la partie nue."""
    b, h = Z(bas), Z(haut)
    zz = np.linspace(0, 1, 60)
    pr = [(0, b), (r * 1.10, b, "v")] + [(r * (1 + galbe * (np.exp(-(t / 0.10) ** 2) + 0.7 * np.exp(-((t - 0.72) / 0.16) ** 2)) + 0.02 * math.sin(t * 40)), b + (h - b) * t) for t in (0.06, 0.18, 0.35, 0.55, 0.75, 0.92)] + [(r * 0.98, h, "v"), (0, h)]
    m = F.tour(pr, section=ovale(0.80), relief=lambda t, s, rr, z: 0.030 * fbm(np.stack([rr * np.cos(t), rr * np.sin(t), z * 0.25], -1), 0.8, 4, graine) - 0.05 * lisse(cretes(np.stack([rr * np.cos(t), rr * np.sin(t), z * 0.12], -1), 0.7, 3, graine + 1), 0.72, 0.92))
    if courbe_:
        m.deforme(lambda v: v + np.stack([courbe_ * np.sin(np.pi * np.clip((v[:, 2] - b) / (h - b), 0, 1)), 0 * v[:, 0], 0 * v[:, 0]], 1))
    o.ajoute("manche", m, matiere or ("manche_bois", M.bois, dict(graine=graine + 2, clair=(0.20, 0.115, 0.058), sombre=(0.062, 0.031, 0.016))), vif=50)
    if prise:
        for k, (a, c) in enumerate(prises):
            fusee(o, Z(a), Z(c), r * (1.06 + 0.04 * k), prise[0], prise[1], graine=graine + 3 + k, nom=f"prise{k}", pas=1.6)
    queue(o, b - 3.4, b + 1.2, r * 1.42, 0.86, pied, "pied", profil=[(0, 0), (0.62, 0.02), (0.98, 0.24), (1.0, 0.62), (0.90, 0.80, "v"), (0.90, 1.0, "v"), (0, 1.0)])
    return b, h


def ligature(o, z, haut_, r=2.9, tours=6, graine=0, matiere=CORDE, nom="ligature", k=0.92):
    """Corde serrée autour de la tête et du manche."""
    n = int(tours * (60 if F.fin() else 8))
    t = np.linspace(0, TAU * tours, n)
    c = np.stack([r * np.cos(t), r * k * np.sin(t), z - haut_ / 2 + haut_ * t / t[-1] + 0.06 * np.sin(t * 0.7 + graine)], 1)
    o.ajoute(nom, F.corde(c, haut_ / tours * 0.52, 3, poils=0.05, graine=graine), matiere, vif=70)


def collier(o, z, larg, rx, ry, ep=0.40, matiere=CU, nom="collier", graine=0, ouvert=False):
    """Bride plate qui serre la tête sur le manche."""
    t = np.linspace(0.25 if ouvert else 0, TAU - (0.25 if ouvert else 0), 200, endpoint=ouvert)
    s = (np.abs(np.cos(t)) ** 5 + np.abs(np.sin(t)) ** 5) ** (-1 / 5)
    c = np.stack([rx * s * np.cos(t), ry * s * np.sin(t), z + 0 * t], 1)
    m = F.tube(c, larg / 2, ferme=not ouvert, section=F.carre(5), aplati=ep / larg * 2, haut=(0, 0, 1))
    if F.fin():
        m.gonfle(0.05 * fbm(m.v, 0.9, 3, graine) - 0.06 * lisse(cretes(m.v, 0.8, 3, graine + 1), 0.66, 0.92))
    o.ajoute(nom, m, matiere, vif=50)


def rivets(o, pts, r, y, matiere=FER, nom="rivets"):
    ti = F.tour([(0, 0), (r, 0, "v"), (r * 0.86, r * 0.42), (r * 0.42, r * 0.66), (0, r * 0.70)])
    l = []
    for x, z in pts:
        yy = y(x, z) if callable(y) else y
        for f in (-1, 1):
            l.append(ti.copie().matrice(F.vers((0, f, 0)), (x, f * yy, z)))
    o.ajoute(nom, F.reunit(l), matiere, vif=40)
