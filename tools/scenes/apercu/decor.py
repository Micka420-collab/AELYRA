"""Le quai d'essai : de quoi juger la lumière et les cadres de l'arrivée en attendant la vraie carte d'Unreal.

Rien ici n'entre dans le jeu. Les places viennent de la fiche de la scène et de Positions-quai.json ; les formes sont faites à la main.
Repère : x est, y sud, z en haut, planches à zéro.
"""
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rendu import BOIS, CORDE, EAU, FAIENCE, FENETRE, FEUILLE, FLAMME, LIQUIDE, METAL, MUR, NOIR, PAPIER, PAVE, PIERRE, PLANCHE, TOIT, LAINE, TOILE, CUIR, VERRE, VOILE  # noqa: E402

AMBRE = np.array([1., .47, .14])          # le verre et le papier, tels qu'on les voit
LUEUR = np.array([1., .60, .27])          # ce qu'ils éclairent
B1, B2, B3 = (.17, .105, .062), (.25, .165, .10), (.10, .066, .045)
IVOIRE, FER, OR = (.44, .39, .30), (.075, .07, .068), (.62, .40, .16)


# ---- formes
HAUT3 = np.array([0, 0, 1.])


def maille(v, n, c, m, t, r=None):
    v = np.asarray(v, np.float32)
    return {"v": v, "n": np.asarray(n, np.float32), "c": np.broadcast_to(np.asarray(c, np.float32), v.shape), "r": v if r is None else np.asarray(r, np.float32), "m": np.broadcast_to(np.int64(m), len(v)), "t": np.asarray(t, np.int64)}


def coller(*ms):
    ms = [q for m in ms for q in (m if isinstance(m, (list, tuple)) else [m])]
    n = np.cumsum([0] + [len(m["v"]) for m in ms])
    return {**{k: np.concatenate([m[k] for m in ms]) for k in "vncrm"}, "t": np.concatenate([m["t"] + n[i] for i, m in enumerate(ms)])}


def placer(m, ou=(0, 0, 0), cap=0., R=None, ech=1.):
    if R is None:
        a = math.radians(cap)
        R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    return {**m, "v": (m["v"] * ech @ R.T + np.asarray(ou)).astype(np.float32), "n": (m["n"] @ R.T).astype(np.float32)}


def facette(o, a, b, c, m, pas=1.6, n=None, r=None):
    """Un parallélogramme quadrillé : aucune maille trop grande, sinon elle disparaît quand elle passe derrière l'œil."""
    o, a, b = (np.asarray(q, float) for q in (o, a, b))
    i, j = max(int(np.linalg.norm(a) / pas + .99), 1), max(int(np.linalg.norm(b) / pas + .99), 1)
    u, v = np.meshgrid(np.linspace(0, 1, i + 1), np.linspace(0, 1, j + 1), indexing="ij")
    p = (o + u[..., None] * a + v[..., None] * b).reshape(-1, 3)
    n = np.cross(a, b) if n is None else np.asarray(n, float)
    k = np.arange((i + 1) * (j + 1)).reshape(i + 1, j + 1)
    q = np.stack([k[:-1, :-1], k[1:, :-1], k[1:, 1:], k[:-1, 1:]], -1).reshape(-1, 4)
    rr = None if r is None else np.stack([u.ravel() * r[0], v.ravel() * r[1], np.full(u.size, r[2])], 1)
    return maille(p, np.broadcast_to(n / np.linalg.norm(n), p.shape), c, m, np.concatenate([q[:, :3], q[:, [0, 2, 3]]]), rr)


def boite(centre, taille, c, m=BOIS, cap=0., pas=1.6):
    """Ses coordonnées de matière suivent sa plus grande longueur : le fil du bois va dans le bon sens."""
    s = np.asarray(taille, float) / 2
    f = []
    for d in range(3):
        for sg in (-1, 1):
            e, g = (d + 1) % 3, (d + 2) % 3
            o, a, b = -s.copy(), np.zeros(3), np.zeros(3)
            o[d] *= -sg
            a[e], b[g] = 2 * s[e], 2 * s[g]
            n = np.zeros(3)
            n[d] = sg
            f.append(facette(o, a, b, c, m, pas, n))
    q = coller(f)
    r = q["v"] + np.float32((hash((round(centre[0], 2), round(centre[1], 2))) % 97) * .37)
    if m == BOIS:
        o = np.argsort(s)                    # la longueur devient la hauteur de l'image
        r = r[:, [o[0], o[1], o[2]]] if s[2] < s.max() else r
    return placer({**q, "r": r}, centre, cap)


def tube(pts, rayon, c, m=CORDE, cotes=7, tour=0.):
    p = np.asarray(pts, float)
    ra = np.broadcast_to(np.asarray(rayon, float), len(p))
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    h = np.where(np.abs(d[:, 2:3]) < .93, [[0, 0, 1.]], [[1., 0, 0]])
    a = np.cross(d, h)
    a /= np.linalg.norm(a, axis=1, keepdims=True) + 1e-9
    b = np.cross(d, a)
    w = np.linspace(0, 2 * np.pi, cotes + 1)
    n = a[:, None] * np.cos(w)[None, :, None] + b[:, None] * np.sin(w)[None, :, None]
    v = p[:, None] + n * ra[:, None, None]
    lg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    r = np.stack([np.broadcast_to(lg[:, None], n.shape[:2]), np.broadcast_to(w / (2 * np.pi), n.shape[:2]), np.zeros(n.shape[:2])], -1)
    k = np.arange(len(p) * (cotes + 1)).reshape(len(p), -1)
    q = np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4)
    return maille(v.reshape(-1, 3), n.reshape(-1, 3), c, m, np.concatenate([q[:, :3], q[:, [0, 2, 3]]]), (r if m == CORDE else v).reshape(-1, 3))


def tourne(profil, c, m, cotes=18, ou=(0, 0, 0)):
    """Une forme de tour : [(rayon, hauteur), …]."""
    p = np.asarray(profil, float)
    w = np.linspace(0, 2 * np.pi, cotes + 1)
    v = np.stack([p[:, :1] * np.cos(w), p[:, :1] * np.sin(w), np.broadcast_to(p[:, 1:], (len(p), cotes + 1))], -1)
    d = np.gradient(p, axis=0)
    nr, nz = d[:, 1:], -d[:, :1]
    n = np.stack([nr * np.cos(w), nr * np.sin(w), np.broadcast_to(nz, (len(p), cotes + 1))], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    k = np.arange(v[..., 0].size).reshape(len(p), -1)
    q = np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4)
    v = v.reshape(-1, 3)
    return maille(v + np.asarray(ou), n.reshape(-1, 3), c, m, np.concatenate([q[:, :3], q[:, [0, 2, 3]]]), v)


# ---- lanternes
def lanterne_fer(h=.34, l=.105, c=AMBRE * 1.5):
    """Six vitres ambrées, une flamme que l'on voit, jamais un bloc blanc. Origine : le centre de la flamme."""
    f = []
    w = np.arange(7) / 6 * 2 * np.pi
    hb, hh = -h * .42, h * .42
    for i in range(6):
        a, b = (np.array([math.cos(q), math.sin(q), 0]) * l for q in (w[i], w[i + 1]))
        bas, haut = .80, 1.
        o = a * bas + [0, 0, hb]
        v = np.array([a * bas + [0, 0, hb], b * bas + [0, 0, hb], b * haut + [0, 0, hh], a * haut + [0, 0, hh]])
        n = np.cross(v[1] - v[0], v[3] - v[0])
        f.append(maille(v, np.tile(n / np.linalg.norm(n), (4, 1)), c, VERRE, [(0, 1, 2), (0, 2, 3)]))
        f.append(tube([o, a * haut + [0, 0, hh]], .0065, FER, METAL, 5))
    f.append(tourne([(0, hb - .035), (l * .75, hb - .03), (l * .92, hb), (l * .7, hb + .006), (0, hb + .006)], FER, METAL, 6))
    f.append(tourne([(l * 1.22, hh - .01), (l * 1.16, hh + .012), (l * .45, hh + .085), (l * .2, hh + .10), (.0, hh + .12)], FER, METAL, 6))
    f.append(flamme())
    return coller(f)


def falot(ruban):
    """Le falot qu'une équipe pose au bout de sa corde, pour voir où mettre les pieds. Chaque équipe y noue un bout d'étoffe à sa couleur. Origine : sous le socle."""
    z = .165
    f = [placer(lanterne_fer(.20, .066), (0, 0, z)), tourne([(0, .0), (.078, .0), (.080, .012), (.070, .022), (.052, .040), (.056, .058), (0, .058)], FER, METAL, 18)]
    f += [tube([(.060 * math.cos(a), .060 * math.sin(a), .058), (.076 * math.cos(a), .076 * math.sin(a), .13), (.074 * math.cos(a), .074 * math.sin(a), .24)], .0034, FER, METAL, 5) for a in np.arange(4) * 1.571 + .5]
    a = np.linspace(0, np.pi, 13)
    f.append(tube(np.stack([.012 + 0 * a, .078 * np.cos(a), .255 + .030 * np.sin(a) * np.cos(.6) + .0 * a], 1), .0038, FER, METAL, 6))          # l'anse, rabattue
    for k, l in enumerate((.075, .058)):                     # le bout d'étoffe, effiloché au bord
        s = np.linspace(0, 1, 9)
        c = np.stack([.060 + .018 * np.sin(s * 5 + k), .030 + k * .016 + .010 * np.sin(s * 7 + k * 2), .262 - l * s], 1)
        d = np.array([.35, .94, 0]) * .0085
        f.append(maille(np.concatenate([c - d, c + d]), np.tile([.94, -.35, 0], (18, 1)), ruban, TOILE, [q for i in range(8) for q in ((i, i + 1, i + 10), (i, i + 10, i + 9))]))
    return coller(f)


def anse():
    """L'anse d'une lanterne portée. Origine : la main."""
    return [tube([(0, s * y, z) for y, z in ((0, -.005), (.03, -.02), (.055, -.06), (.05, -.13))], .0035, FER, METAL, 5) for s in (1, -1)]


def flamme(h=.075, ou=(0, 0, -.02)):
    p = np.array([(0, 0), (.011, .012), (.0125, .024), (.008, .046), (.003, .064), (0, .075)]) * h / .075
    m = tourne(p, (1, 1, 1), FLAMME, 8)
    return {**placer(m, ou), "r": m["r"] / h}


def lanterne_papier(R=.085, h=.20, c=(1., .50, .17)):
    """Les lanternes de la voile : papier huilé, baguettes, lumière plus forte en bas."""
    z = np.linspace(-1, 1, 7)
    p = np.stack([R * np.sqrt(1 - .62 * z**2), z * h / 2], 1)
    m = tourne(p, c, PAPIER, 10)
    w = np.arctan2(m["r"][:, 1], m["r"][:, 0]) / (2 * np.pi) + .5
    m["r"] = np.stack([w, np.zeros(len(w)), m["r"][:, 2] / (h / 2)], 1).astype(np.float32)
    return coller(m, tourne([(R * .62, h / 2), (R * .66, h / 2 + .012), (R * .3, h / 2 + .016)], B3, NOIR, 10), tourne([(R * .62, -h / 2), (R * .3, -h / 2 - .01)], B3, NOIR, 10))


def lanterne_graine(t=0., ouverte=1.):
    """La graine de Racinore : cinq écailles de bois pâle qui s'ouvrent sur une lueur, et se referment quand on l'oublie."""
    f = []
    for i in range(5):
        a = i * 2 * math.pi / 5
        u = np.linspace(0, 1, 7)
        for s in (0,):
            ecart = (.010 + .030 * ouverte) * np.sin(np.pi * u * .5) ** 2
            larg = .032 * np.sin(np.pi * np.clip(u * .93 + .05, 0, 1)) ** .7
            z = -.055 + .115 * u
            rr = .046 * np.sin(np.pi * np.clip(u * .86 + .10, 0, 1)) + ecart
            v = np.concatenate([np.stack([rr * np.cos(a + q * larg / .05) * 1., rr * np.sin(a + q * larg / .05), z], 1) for q in (-1, -.33, .33, 1)])
            k = np.arange(28).reshape(4, 7)
            q = np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4)
            n = v * [1, 1, .4]
            f.append(maille(v, n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9), (.20, .105, .045), FEUILLE, np.concatenate([q[:, :3], q[:, [0, 2, 3]]]), v * .02))
    coeur = tourne([(0, -.03), (.022, -.018), (.028, 0), (.020, .02), (0, .034)], np.array([1., .60, .24]) * (.04 + .78 * ouverte), PAPIER, 10)
    coeur["r"] = coeur["r"] * 0 + np.float32([.25, 0, -.25])
    return coller(f, coeur)


# ---- objets tenus
def beignet_mordu(o, R, rayon=.0235, gros=.0125, graine=0, mordu=False):
    """Un anneau de pâte frite : brun dessus et dessous, clair à la taille, du sucre, et la marque des dents si on l'a entamé."""
    g = np.random.default_rng([77, graine])
    a, b = np.meshgrid(np.linspace(0, 2 * np.pi, 41), np.linspace(0, 2 * np.pi, 19), indexing="ij")
    bosse = 1 + .07 * np.sin(a * 3 + graine) + .05 * np.sin(a * 5 + b * 2) + .03 * np.sin(a * 11 + b * 5)
    r = gros * bosse
    p = np.stack([(rayon + r * np.cos(b)) * np.cos(a), (rayon + r * np.cos(b)) * np.sin(a), r * np.sin(b) * .92], -1)
    c = np.array([.40, .185, .058]) * (1 - .22 * np.sin(a * 7 + b * 3)[..., None] ** 2)
    c = c + (np.array([.66, .46, .22]) - c) * np.exp(-(np.sin(b) / .22) ** 2)[..., None] * (np.cos(b) > 0)[..., None]
    if mordu:                                                # trois arcs de dents ; dessous, la mie
        for x, y in ((rayon + .010, -.012), (rayon + .014, .004), (rayon + .006, .018)):
            d = np.hypot(p[..., 0] - x, p[..., 1] - y)
            k = d < .0135
            e = np.stack([p[..., 0] - x, p[..., 1] - y], -1) / (d[..., None] + 1e-9)
            p[k, :2] = (np.array([x, y]) + e * .0135)[k]
            c[k] = np.array([.72, .55, .31]) * (.8 + .3 * g.random((int(k.sum()), 1)))
    n = np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1))
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
    k = np.arange(a.size).reshape(a.shape)
    q = np.stack([k[:-1, :-1], k[1:, :-1], k[1:, 1:], k[:-1, 1:]], -1).reshape(-1, 4)
    m = maille(p.reshape(-1, 3), n.reshape(-1, 3), c.reshape(-1, 3), LAINE, np.concatenate([q[:, :3], q[:, [0, 2, 3]]]))
    i = g.choice(np.flatnonzero(n.reshape(-1, 3)[:, 2] > .1), 46)
    return placer(coller(m, sucre(p.reshape(-1, 3)[i], n.reshape(-1, 3)[i], g)), o, R=R)


def sucre(p, n, g):
    """Des grains de sucre : de petits cubes de travers, trois à six dixièmes de millimètre."""
    b = np.stack(np.meshgrid([-1., 1], [-1., 1], [-1., 1], indexing="ij"), -1).reshape(-1, 3)
    f = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
    v, t = [], []
    for k, (o, d) in enumerate(zip(p, n)):
        q = np.linalg.qr(g.normal(size=(3, 3)))[0]
        v.append(o + d * .0003 + b @ q * g.uniform(.00035, .0007))
        t.append(f + 8 * k)
    v = np.concatenate(v)
    return maille(v, np.tile(b / math.sqrt(3), (len(p), 1)), (.86, .84, .80), FAIENCE, np.concatenate(t))


def papier_gras():
    """Le papier des beignets : une feuille froissée que l'on tient en berceau. La friture a traversé dessous, le sucre est resté au fond des plis.
    Origine : le creux de la main ; z sort de la paume, x suit les doigts."""
    g = np.random.default_rng(1306)
    u, w = np.meshgrid(np.linspace(-1, 1, 47), np.linspace(-1, 1, 43), indexing="ij")
    x, y = .086 * u, .074 * w
    z = .030 * u ** 2 + .052 * np.abs(w) ** 1.7 - .036
    for _ in range(26):                                      # des plis droits : le papier casse, il n'ondule pas
        a, c = g.uniform(0, np.pi), g.uniform(-.9, .9)
        d = np.cos(a) * u + np.sin(a) * w - c
        z = z + g.normal(0, .0038) * np.maximum(1 - np.abs(d) / g.uniform(.12, .5), 0)
    bord = np.maximum(np.abs(u), np.abs(w)) ** 6
    x, y = x * (1 - .10 * np.abs(w) ** 2 * bord) + .004 * np.sin(w * 7) * bord, y * (1 - .16 * np.abs(u) ** 3)
    p = np.stack([x, y, z], -1)
    n = np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1))
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
    c = np.array([.56, .49, .37]) * (.90 + .16 * np.sin(u * 23 + w * 9)[..., None] * np.sin(w * 31)[..., None] * .4)
    for cx, cy, r in ((-.024, -.014, .036), (.026, .016, .033), (.050, -.030, .013), (-.060, .030, .009), (.010, -.050, .007)):
        d = np.hypot(x - cx, y - cy) / r + .10 * np.sin(np.arctan2(y - cy, x - cx) * 5 + cx * 90)
        k = np.clip((1.05 - d) / .10, 0, 1)[..., None]
        c = c * (1 - k) + np.array([.27, .175, .075]) * k    # la tache : plus sombre, et bordée net
    k = np.arange(u.size).reshape(u.shape)
    q = np.stack([k[:-1, :-1], k[1:, :-1], k[1:, 1:], k[:-1, 1:]], -1).reshape(-1, 4)
    feuille = maille(p.reshape(-1, 3), n.reshape(-1, 3), c.reshape(-1, 3), TOILE, np.concatenate([q[:, :3], q[:, [0, 2, 3]]]), np.zeros((u.size, 3)))      # un papier n'a pas de trame
    i = g.choice(np.flatnonzero((np.hypot(x, y) < .075).ravel()), 130)
    return coller(feuille, sucre(p.reshape(-1, 3)[i], n.reshape(-1, 3)[i], g), beignet_mordu((-.024, -.014, -.015), _rot(14, 8) @ np.array([[.34, .94, 0], [-.94, .34, 0], [0, 0, 1]]), graine=1, mordu=True), beignet_mordu((.027, .015, -.008), _rot(-24, 20), graine=2))


def _rot(a, b):
    """Incliné de a degrés autour de x, puis de b autour de y."""
    a, b = math.radians(a), math.radians(b)
    return np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]]) @ np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])


def objets():
    d = {"chope": coller(tourne([(0, .0), (.036, 0), (.041, .004), (.040, .10), (.042, .112), (.037, .112), (.036, .096), (0, .096)], B2, BOIS, 14, (0, 0, -.055)), tourne([(.0418, .018), (.0425, .024), (.0418, .03)], FER, METAL, 14, (0, 0, -.055)), tourne([(.0418, .08), (.0425, .086), (.0418, .092)], FER, METAL, 14, (0, 0, -.055)),
                         {**tourne([(.036, .099), (0, .099)], (.055, .008, .012), LIQUIDE, 14, (0, 0, -.055))}),
         "pain": coller(placer(tourne([(0, -.085), (.022, -.075), (.030, -.03), (.031, .03), (.022, .075), (0, .085)], (.46, .27, .12), TOILE, 12), R=np.array([[0, 0, 1.], [0, 1, 0], [-1, 0, 0]]))),
         "piece": tourne([(0, 0), (.0135, 0), (.014, .001), (.014, .002), (.0135, .003), (0, .003)], OR, METAL, 16),
         "bol": coller(tourne([(0, -.035), (.030, -.035), (.055, -.01), (.068, .022), (.064, .022), (.052, -.006), (0, -.02)], (.36, .30, .22), FAIENCE, 18), tourne([(.058, .008), (0, .008)], (.20, .085, .03), LIQUIDE, 18)),
         "louche": coller(tube([[0, 0, .02], [0, 0, .40]], .0075, B2, BOIS, 6), tourne([(0, -.03), (.025, -.022), (.036, 0), (.033, 0), (.023, -.018), (0, -.025)], FER, METAL, 12)),
         "plume": coller(tube([[0, 0, 0], [0, 0, .05]], [.0008, .0028], (.5, .46, .38), TOILE, 5), placer(facette((-.012, 0, .05), (.024, 0, 0), (.004, 0, .13), (.62, .60, .55), TOILE), (0, 0, 0))),
         "mailloche": coller(tube([[0, 0, -.14], [0, 0, .16]], .009, B2, BOIS, 6), tourne([(0, .13), (.032, .15), (.040, .18), (.030, .215), (0, .225)], (.50, .44, .33), TOILE, 12)),
         "manteau": None, "papier": None, "corde_morte": tube([[0, 0, .10], [.01, .0, .0], [.02, .02, -.12], [.03, .05, -.45], [.0, .09, -.80], [-.04, .16, -1.02], [-.16, .30, -1.05], [-.35, .36, -1.05]], .013, (.33, .25, .15))}
    # le manteau plié de Fournaubin, sur les avant-bras de Seuillan
    u, v = np.meshgrid(np.linspace(-1, 1, 15), np.linspace(-1, 1, 13), indexing="ij")
    pli = .022 * np.sin(u * 5 + v * 2) + .014 * np.sin(v * 9 - u)
    x, y, z = .15 * v + .02 * np.sin(u * 3), .24 * u, .055 - .11 * np.abs(v) ** 2.6 - .05 * np.abs(u) ** 3 + pli
    p = np.stack([x, y, z], -1)
    k = np.arange(15 * 13).reshape(15, 13)
    q = np.stack([k[:-1, :-1], k[1:, :-1], k[1:, 1:], k[:-1, 1:]], -1).reshape(-1, 4)
    n = np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)).reshape(-1, 3)
    n *= np.sign(n[:, 2:] + 1e-9)
    pan = maille(p.reshape(-1, 3), n / np.linalg.norm(n, axis=1, keepdims=True), (.055, .075, .11), TOILE, np.concatenate([q[:, :3], q[:, [0, 2, 3]]]))
    d["manteau"] = coller(pan, placer(pan, (0, 0, -.035), ech=.97), [tourne([(0, 0), (.011, .002), (.009, .006), (0, .008)], OR, METAL, 8, (.03, -.12 + .07 * i, .075)) for i in range(3)])
    d["papier"] = papier_gras()
    # instruments
    ame = lambda s, e, c: coller(*(maille(np.concatenate([np.column_stack([s, np.full(len(s), z)]), [[*s.mean(0), z]]]), np.tile([0, 0, sg], (len(s) + 1, 1)), c, BOIS, [(i, (i + 1) % len(s), len(s)) for i in range(len(s))]) for z, sg in ((e, 1), (-e, -1))), maille(np.concatenate([np.column_stack([s, np.full(len(s), z)]) for z in (e, -e)]), np.tile(np.column_stack([(s - s.mean(0)) / np.linalg.norm(s - s.mean(0), axis=1, keepdims=True), np.zeros(len(s))]), (2, 1)), c, BOIS, [q for i in range(len(s)) for q in ((i, (i + 1) % len(s), len(s) + i), ((i + 1) % len(s), len(s) + (i + 1) % len(s), len(s) + i))]))
    a = np.linspace(0, 2 * np.pi, 33)[:-1]
    taille = .5 + .5 * np.cos(a)
    larg = .100 + .0 * a - .038 * np.exp(-((np.cos(a) - .12) / .22) ** 2) - .018 * taille
    s = np.stack([.175 + .18 * np.cos(a), larg * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .75], 1)
    d["violon"] = coller(ame(s, .020, (.30, .10, .035)), boite((.45, 0, .010), (.26, .024, .018), B3), boite((.40, 0, .026), (.26, .020, .006), (.02, .018, .018), NOIR), tourne([(0, 0), (.014, .004), (.016, .02), (0, .03)], B3, BOIS, 8, (.585, 0, .0)), boite((.17, 0, .038), (.006, .05, .034), B2), [tube([[.05, y, .035], [.17, y, .056], [.58, y * .6, .026]], .0007, (.7, .68, .62), METAL, 4) for y in (-.009, -.003, .003, .009)])
    d["archet"] = coller(tube([[0, 0, .012], [.2, 0, .020], [.45, 0, .018], [.66, 0, .012]], .0042, B2, BOIS, 6), tube([[.01, 0, -.008], [.65, 0, -.004]], .0026, (.72, .68, .58), TOILE, 4), boite((.02, 0, .002), (.04, .012, .024), B3))
    d["flute"] = coller(tube([[-.03, 0, 0], [.52, 0, 0]], .012, (.33, .20, .10), BOIS, 10), [tourne([(.0128, -.004), (.0145, 0), (.0128, .004)], OR, METAL, 10) for _ in ()], [boite((x, 0, .0118), (.010, .010, .002), (.02, .015, .01), NOIR) for x in (.10, .14, .18, .25, .29, .33)])
    a = np.linspace(0, 2 * np.pi, 29)[:-1]
    s = np.stack([-.02 + .20 * np.cos(a) * (1 + .18 * (np.cos(a) > 0)), .145 * np.sin(a) * (1 - .25 * np.cos(a))], 1)
    d["luth"] = coller(ame(s, .035, (.42, .24, .10)), tourne([(0, -.036), (.10, -.07), (.14, -.036)], (.20, .10, .05), BOIS, 14, (-.03, 0, 0)), boite((.42, 0, .02), (.44, .045, .022), B3), boite((.66, .03, -.02), (.03, .05, .16), B3, cap=0), tourne([(0, .036), (.034, .037), (.036, .036)], (.02, .015, .012), NOIR, 14, (.06, 0, 0)), [tube([[-.14, y, .045], [.64, y * .7, .036]], .0008, (.7, .66, .56), METAL, 4) for y in np.linspace(-.016, .016, 6)])
    peau = (.58, .50, .37)
    couche = np.array([[0, 0, 1.], [1, 0, 0], [0, 1, 0]])        # l'axe du tambour passe en travers, de la gauche vers la droite
    d["caisse"] = placer(coller(tourne([(.30, -.24), (.315, -.24), (.315, .24), (.30, .24)], (.34, .10, .06), BOIS, 26), tourne([(0, .235), (.30, .235)], peau, TOILE, 26), tourne([(.30, -.235), (0, -.235)], peau, TOILE, 26), [tourne([(.318, z - .018), (.326, z), (.318, z + .018)], B2, BOIS, 26) for z in (-.22, .22)], [tube([[.325 * math.cos(w), .325 * math.sin(w), -.21], [.325 * math.cos(w + .2), .325 * math.sin(w + .2), .21]], .004, (.5, .42, .28), CORDE, 4) for w in np.arange(12) * .5236]), R=couche.T)
    d["tambour"] = placer(coller(tourne([(.20, -.035), (.208, -.035), (.208, .035), (.20, .035)], B2, BOIS, 24), tourne([(0, .032), (.20, .032)], peau, TOILE, 24)), R=np.array([[.35, 0, .94], [0, 1, 0], [-.94, 0, .35]]))
    return d


# ---- maisons et rue
def maison(x, y, larg, prof, haut, cap, graine, etages=2, toit=(.20, .21, .26), mur=IVOIRE, mi=2.6):
    """Façade à colombages sur un soubassement de pierre, fenêtres à petits plombs, toit d'ardoise. La façade regarde vers +x avant rotation."""
    g = np.random.default_rng(graine)
    f, lampes = [], []
    f.append(boite((-prof / 2, 0, haut / 2), (prof, larg, haut), mur, MUR, pas=2.6))
    f.append(boite((.02, 0, .55), (.22, larg + .1, 1.1), (.34, .32, .28), PIERRE))
    for z in np.linspace(mi, haut, etages + 1):
        f.append(boite((.10, 0, z), (.22, larg + .16, .22), B1))
    for yy in np.linspace(-larg / 2, larg / 2, max(int(larg / 1.7), 2) + 1):
        f.append(boite((.07, yy, haut / 2 + .5), (.17, .17, haut - 1), B1))
    for e in range(etages + 1):
        z0 = 1.25 if e == 0 else mi + (haut - mi) * (e - 1) / etages + .55
        for yy in np.linspace(-larg / 2, larg / 2, max(int(larg / 2.3), 1) + 1)[:-1] + larg / max(int(larg / 2.3), 1) / 2:
            if g.random() < .22:
                continue
            w, h = .92, 1.25
            vif = g.choice([0, .22, 1., 1.3], p=[.30, .15, .35, .20])
            f.append(facette((.085, yy - w / 2, z0), (0, w, 0), (0, 0, h), AMBRE * [1, 1.15, 1.5] * (.03 + .55 * vif), FENETRE, 2., (1, 0, 0), (4., 6., g.random())))
            for dy in (-w / 2, w / 2):
                f.append(boite((.12, yy + dy, z0 + h / 2), (.12, .09, h + .16), B3))
            f.append(boite((.16, yy, z0 - .05), (.22, w + .25, .09), B3))
            f.append(boite((.12, yy, z0 + h + .05), (.12, w + .2, .10), B3))
            if vif > .9:
                lampes.append([.75, yy, z0 + h / 2, 4.2, *(LUEUR * .42 * vif), .35])
    # toit à deux pentes, et le débord
    p = larg / 2 + .5
    fa = haut + larg * .52
    for s in (-1, 1):
        a = np.array([0, -s * p, fa - haut + .25])
        f.append(facette((.55, s * p, haut - .25), (-prof - 1.1, 0, 0), a, toit, TOIT, 2., np.cross((-1, 0, 0), a) * s))
        for xx in (.5, -prof - .5):
            f.append(tube([(xx, s * p, haut - .22), (xx, 0, fa + .04)], .09, B3, BOIS, 5))
    t = maille([(.02, -larg / 2, haut), (.02, larg / 2, haut), (.02, 0, fa - .25)], [(1, 0, 0)] * 3, mur, MUR, [(0, 1, 2)])
    f.append(t)
    q = placer(coller(f), (x, y, 0), cap)
    a = math.radians(cap)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    for L in lampes:
        L[:2] = R @ L[:2] + [x, y]
    return q, lampes


def erable(x, y, h, graine, teinte=(.30, .035, .025)):
    """Un érable rouge : tronc, charpente, et des feuilles à cinq pointes."""
    g = np.random.default_rng(graine)
    f = []
    bouts = []

    def pousse(p, d, l, r, n):
        pts = [p]
        for i in range(4):
            d = d + g.normal(0, .16, 3) + [0, 0, .05]
            d /= np.linalg.norm(d)
            pts.append(pts[-1] + d * l / 4)
        f.append(tube(pts, np.linspace(r, r * .68, 5), (.10, .075, .06), BOIS, 7))
        if n:
            for _ in range(3 if n > 1 else 4):
                e = d + g.normal(0, .62, 3)
                pousse(pts[-1], e / np.linalg.norm(e), l * .68, r * .60, n - 1)
        else:
            bouts.extend(pts[1:])
    pousse(np.array([x, y, 0.]), np.array([0, 0, 1.]), h * .42, .17 * h / 6, 3)
    b = np.array(bouts)
    n = min(len(b) * 26, 7200)
    c = b[g.integers(len(b), size=n)] + g.normal(0, .33, (n, 3))
    w = np.array([0, 36, 72, 108, 144, 180, 216, 252, 288, 324]) * np.pi / 180
    etoile = np.stack([np.cos(w), np.sin(w), 0 * w], 1) * np.where(np.arange(10) % 2, .42, 1.)[:, None]
    a = g.normal(size=(n, 3))
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    k = np.cross(a, g.normal(size=(n, 3)))
    k /= np.linalg.norm(k, axis=1, keepdims=True)
    l = np.cross(a, k)
    ta = g.uniform(.05, .095, n)
    v = c[:, None] + (etoile[None, :, :1] * k[:, None] + etoile[None, :, 1:2] * l[:, None]) * ta[:, None, None]
    t = np.array([(0, 1, 9), (1, 2, 3), (3, 4, 5), (5, 6, 7), (7, 8, 9), (1, 3, 9), (3, 5, 7), (3, 7, 9)])
    col = np.asarray(teinte) * g.uniform(.5, 1.5, (n, 1)) * [1, 1, 1]
    f.append(maille(v.reshape(-1, 3), np.repeat(a, 10, 0), np.repeat(col, 10, 0), FEUILLE, (t[None] + np.arange(n)[:, None, None] * 10).reshape(-1, 3)))
    return coller(f)


def etal(x, y, lx, ly, cap, rayures, graine):
    """Un comptoir, quatre poteaux, un auvent rayé, des caisses dessus."""
    g = np.random.default_rng(graine)
    f = [boite((0, 0, .45), (lx, .75, .9), B2), boite((0, 0, .93), (lx + .15, .9, .06), B1)]
    for sx in (-1, 1):
        for yy, h in ((-.2, 2.25), (ly * .6, 2.75)):
            f.append(boite((sx * lx / 2, yy, h / 2), (.11, .11, h), B3))
    n = max(int(lx / .5), 3)
    for i in range(n):
        x0 = -lx / 2 - .2 + (lx + .4) * i / n
        f.append(facette((x0, -.85, 2.05), ((lx + .4) / n, 0, 0), (0, ly * .6 + 1.1, .85), rayures[i % 2], TOILE, .7, (0, -.6, 1)))
        f.append(facette((x0, -.85, 1.83), ((lx + .4) / n, 0, 0), (0, 0, .22), rayures[i % 2], TOILE, .7, (0, -1, 0)))
    for i in range(int(lx / .55)):
        xx = -lx / 2 + .35 + i * .55
        f.append(boite((xx, 0, 1.02), (.42, .5, .12), B3))
        for _ in range(9):
            f.append(tourne([(0, -.04), (.035, -.02), (.04, 0), (.03, .03), (0, .04)], [(.42, .10, .04), (.45, .30, .08), (.16, .20, .07)][i % 3], FAIENCE, 7, (xx + g.uniform(-.15, .15), g.uniform(-.18, .18), 1.11)))
    return placer(coller(f), (x, y, 0), cap)


def tonneau(x, y, c=B2, couche=False, h=.86):
    z = np.linspace(-1, 1, 9)
    m = coller(tourne(np.stack([.26 + .07 * (1 - z**2), z * h / 2], 1), c, BOIS, 18), tourne([(0, h / 2 - .03), (.26, h / 2 - .03)], B1, BOIS, 18), [tourne([(.005 + .26 + .07 * (1 - q**2) - .004, q * h / 2 - .025), (.26 + .07 * (1 - q**2) + .008, q * h / 2), (.26 + .07 * (1 - q**2) + .001, q * h / 2 + .025)], FER, METAL, 18) for q in (-.72, -.28, .28, .72)])
    return placer(m, (x, y, .33 if couche else h / 2), R=np.array([[0, 0, 1.], [0, 1, 0], [-1, 0, 0]]) if couche else None)


def tabouret(x, y, h, r=.17):
    return coller(tourne([(0, h - .04), (r, h - .04), (r + .006, h - .02), (r, h), (0, h)], B2, BOIS, 14, (x, y, 0)), [tube([(x + math.cos(a) * r * .6, y + math.sin(a) * r * .6, h - .03), (x + math.cos(a) * r * 1.15, y + math.sin(a) * r * 1.15, 0)], .016, B1, BOIS, 6) for a in (.5, 2.6, 4.7)])


def coque(li, mer, demi=13., bau=2.6):
    """Le Passe-Houle, bord à quai : la lisse passe par le repère, la poupe est à l'est, ses trois fenêtres éclairées."""
    u = np.linspace(-1, 1, 61)
    b = bau * np.where(u < 0, 1 - .96 * np.abs(u) ** 2.6, 1 - .24 * np.abs(u) ** 2.5)
    x, yc = li[0] + demi * u, li[1] + .02 + bau
    lisse = 1.0 + np.where(u < 0, .9, 1.5) * np.abs(u) ** 3.2
    h = np.array([0, .05, .10, .16, .22, .28, .34, .40, .46, .52, .58, .64, .70, .76, .82, .88, .94, 1.])
    w = np.interp(h, [0, .05, .16, .30, .50, .80, 1.], [.02, .30, .70, .93, 1., .99, .965])
    quille = mer - 2.3 + 1.1 * np.clip(np.abs(u) - .5, 0, 1) ** 1.6
    f = []
    for c in (-1, 1):
        v = np.stack([np.repeat(x[:, None], len(h), 1), yc + c * b[:, None] * (w + (1 - w) * np.clip(-u[:, None] - .6, 0, 1) * .0), quille[:, None] + (lisse - quille)[:, None] * h], -1)
        teinte = np.zeros_like(v)
        for j, k in enumerate(h):
            z = v[:, j, 2]
            base = np.where((np.abs(k - .76) < .035)[..., None], (.30, .20, .08), np.where((k > .8)[..., None] if isinstance(k, np.ndarray) else k > .8, (.045, .075, .11), (.030, .026, .022)))
            sale = np.clip((mer + .9 - z) / .8, 0, 1)[:, None]
            teinte[:, j] = base * (1 - sale) + np.array([.018, .030, .015]) * sale
        i = np.arange(len(x) * len(h)).reshape(len(x), len(h))
        q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        n = np.cross(np.gradient(v, axis=0), np.gradient(v, axis=1)) * -c
        n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
        f.append(maille(v.reshape(-1, 3), n.reshape(-1, 3), teinte.reshape(-1, 3), BOIS, np.concatenate([q[:, :3], q[:, [0, 2, 3]]])))
        bord = np.stack([x, yc + c * b * .965, lisse], 1)
        f.append(tube(bord, .045 if c < 0 else .05, B2, BOIS, 8))
        for k in (.76,):
            f.append(tube(np.stack([x, yc + c * b * 1.0, quille + (lisse - quille) * k], 1), .07, (.30, .20, .08), BOIS, 6))
    f.append(facette((x[6], yc - bau * .93, 0), (x[-2] - x[6], 0, 0), (0, bau * 1.86, 0), (.27, .19, .13), PLANCHE, 1., (0, 0, 1)))
    # le tableau : trois fenêtres, un filet d'or, le fanal
    e, l, z0, z1 = x[-1], b[-1] * .97, quille[-1], lisse[-1]
    f.append(facette((e + .01, yc - l, z0), (0, 2 * l, 0), (0, 0, z1 - z0), (.032, .030, .030), BOIS, 1., (1, 0, 0)))
    for k in (-1, 0, 1):
        f += [boite((e + .05, yc + k * 1.12, -1.15), (.08, .86, 1.12), (.30, .20, .08)), facette((e + .10, yc + k * 1.12 - .35, -1.62), (0, .70, 0), (0, 0, .94), AMBRE * [1, 1.05, 1.1] * .9, FENETRE, 1., (1, 0, 0), (2., 3., .37 + .2 * k))]
    for z in (-1.95, -.35, .62):
        f.append(boite((e + .05, yc, z), (.07, 2 * l, .07), (.30, .20, .08)))
    f += [placer(lanterne_fer(.62, .20), (e + .25, yc, z1 + .75)), tube([(e, yc, z1), (e + .25, yc, z1 + .30)], .03, FER, METAL, 6)]
    # deux mâts, leurs voiles serrées, leurs haubans, le beaupré
    for dx, ht, r in ((2.6, 17.5, .17), (-5.2, 14.5, .15)):
        m = np.array([li[0] + dx, yc - .7 if dx > 0 else yc, 0])
        f.append(tube([m, m + [0, 0, ht]], [r, r * .55], B2, BOIS, 10))
        for z, lg in ((ht * .50, 4.4), (ht * .80, 3.2)):
            k = np.linspace(-1, 1, 15)
            f += [tube([m + [-.25, -lg * .5, z], m + [-.25, lg * .5, z]], [.06, .06], B1, BOIS, 7), tube(np.stack([np.full(15, m[0] - .28), m[1] + k * lg * .46, z + .13 - .05 * np.abs(np.sin(k * 9))], 1), .12, (.34, .30, .22), TOILE, 8)]
        for s in (-1, 1):
            for o in (-1.3, 0, 1.3):
                f.append(tube([m + [0, 0, ht * .9], (m[0] + o, yc + s * bau * .95, 1.0)], .014, (.12, .10, .08), CORDE, 4))
    f += [tube([(x[3], yc, .9), (x[0] - 4.6, yc, 3.1)], [.13, .06], B2, BOIS, 8), tube([(x[0] - 4.4, yc, 3.0), (li[0] - 5.2, yc, 13.)], .014, (.12, .10, .08), CORDE, 4)]
    # les amarres qui montent au quai, et les défenses de chanvre entre les deux bois
    for a, c in (((x[4], yc - b[4] * .9, 1.2), (li[0] - 16.5, 16.5, .35)), ((x[-5], yc - b[-5] * .9, 1.6), (li[0] + 15.0, 16.5, .35))):
        a, c = np.array(a, float), np.array(c, float)
        k = np.linspace(0, 1, 9)[:, None]
        f.append(tube(a + (c - a) * k - HAUT3 * .5 * (4 * k * (1 - k)), .028, (.32, .25, .15), CORDE, 7))
    for o in (-7., -2.6, 3.4, 8.):
        f.append(placer(tourne([(0, -.42), (.14, -.34), (.19, 0), (.14, .34), (0, .42)], (.24, .18, .11), CORDE, 12), (li[0] + o, li[1] - .28, -.75)))
    return f


def quai(sc):
    """Rend (maillages fixes, lampes fixes). sc : la scène, pour les repères."""
    f, L, _ = _quai(sc)
    return [coller(f)], L


def accessoires(sc):
    """{nom: maillage} : ce dont la scène a besoin et que la ville n'a pas. Sert aussi de remplaçant dans Unreal."""
    f, _, bornes = _quai(sc)
    noms = sorted(bornes, key=bornes.get)
    return {n: coller(f[bornes[n]:bornes[q]]) for n, q in zip(noms, noms[1:]) if not n.startswith("_")}


def _quai(sc):
    r, f, L, bornes = sc.r, [], [], {}
    g = np.random.default_rng(13)
    amb = lambda p, i=1., portee=6.5: L.append([*p, portee, *(LUEUR * i), .07])
    # sols
    f += [facette((-178, .3, 0), (62, 0, 0), (0, 16.5, 0), (.30, .215, .145), PLANCHE, 1., (0, 0, 1)), facette((-178, -8.5, 0), (62, 0, 0), (0, 8.8, 0), (.27, .28, .31), PAVE, 1., (0, 0, 1)), facette((-118, -40, 0), (60, 0, 0), (0, 58, 0), (.26, .26, .28), PAVE, 3., (0, 0, 1))]
    f += [boite((-147, 16.75, -.16), (62, .30, .34), B1), boite((-147, .3, .02), (62, .16, .06), (.30, .29, .27), PIERRE)]
    for x in np.arange(-177, -117, 3.1):
        f.append(tube([(x, 16.6, .05), (x + .05, 16.7, sc.mer - .6)], .17, B3, BOIS, 9))
    # la rambarde
    for x in np.arange(-176.5, -117, 2.25):
        if not -149.6 < x < -144.4:
            f.append(boite((x, 16.5, .56), (.13, .13, 1.12), B1))
    for a, b in ((-177, -149.3), (-144.6, -117)):
        f += [boite(((a + b) / 2, 16.5, 1.045), (b - a, .15, .08), B2), boite(((a + b) / 2, 16.5, .46), (b - a, .07, .08), B2), boite(((a + b) / 2, 16.5, .76), (b - a, .05, .06), B2)]
    # maisons de la rue, puis celles de l'est
    for x, l, h, n in ((-171.5, 7.0, 7.2, 1), (-163.6, 7.6, 8.6, 2), (-155.2, 8.0, 7.4, 3), (-146.8, 7.4, 9.0, 4), (-138.6, 7.8, 7.8, 5), (-130.2, 7.6, 8.8, 6), (-121.9, 7.8, 7.5, 7)):
        m, q = maison(x, -8.6, l, 7.5, h, 90, n, 2 if h < 8.5 else 3, mur=[IVOIRE, (.36, .30, .25), (.40, .37, .33)][n % 3])
        f.append(m)
        L.extend(q)
    for y, l, h, n in ((-5.5, 8.0, 8.2, 11), (3.4, 7.6, 9.4, 12), (11.8, 7.8, 7.6, 13)):
        m, q = maison(-113.5, y, l, 8, h, 180, n, 2 if h < 9 else 3, mur=[(.38, .33, .27), IVOIRE][n % 2])
        f.append(m)
        L.extend(q)
    # la ville, plus haut derrière : silhouettes et fenêtres
    for x, y, l, h, n in ((-104.5, -6.5, 8.0, 8.4, 31), (-104.0, 2.6, 7.6, 9.8, 32), (-104.5, 11.4, 7.8, 8.0, 33), (-93.5, 5.0, 8.4, 10.6, 34), (-94.5, 13.2, 7.4, 7.8, 35), (-83.0, 11.5, 8.2, 9.2, 36), (-72.5, 12.6, 7.6, 8.2, 37), (-62.5, 10.5, 8.0, 9.6, 38)):
        m, q = maison(x, y + 1.2, l, 7.6, h, 90, n, 2 if h < 9 else 3, mur=[(.38, .33, .27), IVOIRE, (.34, .31, .29)][n % 3])
        f.append(m)
        L.extend(q)
    f.append(boite((-88, 18.1, -1.4), (60, .6, 3.2), (.25, .24, .22), PIERRE))
    for x in np.arange(-115, -58, 6.4):
        f += [tube([(x, 17.4, 0), (x, 17.4, 2.5)], [.075, .05], FER, METAL, 6), placer(lanterne_fer(.44, .14), (x, 17.4, 2.8))]
        amb((x, 17.4, 2.8), 1.9, 7.5)
    for i in range(88):
        a = g.random()
        x, y = -196 + 168 * a, -22 - 50 * g.random()
        z = 3 + (-y - 20) * .42 + 10 * a
        l, h = g.uniform(5, 9), g.uniform(5, 11)
        f += [boite((x, y, z + h / 2 - 6), (l, l, h + 12), np.array([.10, .10, .12]), MUR, pas=6)]
        for s in (-1, 1):
            f.append(facette((x - l / 2 - .3, y + s * (l / 2 + .3), z + h), (l + .6, 0, 0), (0, -s * (l / 2 + .3), l * .55), (.06, .065, .08), TOIT, 6, (0, s, 1)))
        for k in range(g.integers(4, 11)):               # soir de fête : presque toutes les maisons sont éclairées
            f.append(facette((x + g.uniform(-l / 2 + .4, l / 2 - 1.2), y + l / 2 + .03, z + g.uniform(.8, h - 1.6)), (.8, 0, 0), (0, 0, 1.1), AMBRE * [1, 1.1, 1.3] * g.uniform(.3, .95), FENETRE, 3, (0, 1, 0), (2., 3., g.random())))
        if i % 3 == 0:
            L.append([x + l * .6, y + l / 2 + 1.2, z + 2.2, 13, *(LUEUR * g.uniform(1.6, 3.4)), .07])
    # le phare
    f += [tourne([(3.1, 0), (2.9, 5), (2.5, 11), (2.45, 12.6), (3.0, 12.7), (3.0, 13.0), (1.7, 13.0)], IVOIRE, MUR, 20, (-176.0, -2.7, 0)), tourne([(2.5, 15.0), (1.9, 15.3), (.3, 17.0), (0, 17.6)], (.16, .17, .20), TOIT, 20, (-176.0, -2.7, 0))]
    f += [tube([(-176 + 2 * math.cos(a), -2.7 + 2 * math.sin(a), 13), (-176 + 2 * math.cos(a), -2.7 + 2 * math.sin(a), 15.1)], .07, FER, METAL, 6) for a in np.arange(8) * .785]
    f.append(placer(lanterne_fer(1.3, .6, AMBRE * 2.2), (-176, -2.7, 14.1)))
    L.append([-173.0, -2.7, 14.1, 16, *(LUEUR * 26), .5])
    # arches de la rue
    for x in (-146.5, -152.6, -159.8, -166.9):
        for y in (-5.6, 1.0):
            f += [tube([(x, y, 0), (x, y, 3.0)], [.20, .17], B2, BOIS, 12), tourne([(.30, 0), (.30, .35), (.22, .42)], (.30, .29, .27), PIERRE, 12, (x, y, 0))]
            p = (x + .36, y, 2.35)
            f += [placer(lanterne_fer(.42, .13), p), tube([(x + .1, y, 2.78), (x + .36, y, 2.72)], .014, FER, METAL, 5)]
            amb(p, 1.5)
        a = np.linspace(0, np.pi, 15)
        f.append(tube(np.stack([np.full(15, x), -2.3 - 3.3 * np.cos(a), 2.9 + 1.9 * np.sin(a)], 1), .14, B2, BOIS, 9))
    # lampadaires du quai
    for x, y in ((-140.5, 1.2), (-134.2, -1.6), (-124.2, 1.4), (-134.5, 15.6), (-141.5, 15.9), (-152.5, 15.8), (-121.0, 14.6)):
        f += [tube([(x, y, 0), (x, y, 2.55)], [.075, .05], FER, METAL, 8), tourne([(.20, 0), (.20, .22), (.10, .34)], (.28, .27, .25), PIERRE, 8, (x, y, 0)), placer(lanterne_fer(.40, .125), (x, y, 2.82))]
        amb((x, y, 2.82), 1.7, 7.5)
    # guirlandes
    papier = lanterne_papier(.075, .17)
    for a, b, n in (((-146.5, 1.0, 4.4), (-132.6, 1.6, 3.9), 9), ((-132.6, 1.6, 3.9), (-121.5, 3.6, 3.6), 7), ((-124.2, 1.4, 3.8), (-121.0, 14.6, 3.8), 8), ((-140.5, 1.2, 3.9), (-141.5, 15.9, 3.9), 8), ((-130.2, -8.3, 4.6), (-132.6, 1.6, 3.9), 6), ((-138.6, -8.3, 4.6), (-140.5, 1.2, 3.9), 6)):
        a, b = np.array(a), np.array(b)
        u = np.linspace(0, 1, 2 * n + 1)
        p = a + (b - a) * u[:, None] - np.array([0, 0, 1]) * (.16 * np.linalg.norm(b - a) * u * (1 - u))[:, None]
        f.append(tube(p, .006, (.10, .08, .06), CORDE, 4))
        for q in p[1::2]:
            f.append(placer(papier, q - [0, 0, .12]))
            L.append([*(q - [0, 0, .14]), 3.6, *(LUEUR * .42), .08])
    for (x, y) in ((-134.2, -1.6), (-124.2, 1.4), (-121.0, 14.6), (-140.5, 1.2), (-141.5, 15.9)):
        f.append(tube([(x, y, 3.1), (x, y, 4.0)], .03, B3, BOIS, 6))
    # étals
    f += [etal(-147.6, 4.6, 5.2, 3.4, 180, ((.07, .10, .19), (.42, .37, .28)), 1), etal(-158.0, 4.3, 4.6, 3.4, 180, ((.26, .05, .04), (.42, .37, .28)), 2), etal(-153.6, 12.9, 3.8, 3.0, 0, ((.10, .16, .11), (.42, .37, .28)), 3)]
    for p in ((-148.8, 3.4, 1.75), (-146.4, 3.4, 1.75), (-158.6, 3.1, 1.75), (-153.6, 13.6, 1.75)):
        f.append(placer(lanterne_fer(), p))
        amb(p, .9, 4.5)
    # le comptoir de la Treizième Chope
    bornes["comptoir"] = len(f)
    c = r["comptoir"]
    f += [boite(c + [0, 0, .50], (.50, 2.5, 1.0), B2), boite(c + [0, 0, .995], (.64, 2.7, .045), B1), boite(c + [1.75, 0, 1.1], (.34, 2.6, 2.2), B3)]
    for z in (.9, 1.45, 2.0):
        f.append(boite(c + [1.55, 0, z], (.30, 2.5, .04), B2))
        for y in np.linspace(-1.1, 1.1, 9):
            f.append(tourne([(0, 0), (.045, 0), (.05, .08), (.03, .13), (.015, .17), (.018, .19), (0, .19)], [(.05, .09, .06), (.14, .06, .03), (.20, .16, .10)][g.integers(3)], FAIENCE, 9, c + [1.52, y + g.uniform(-.05, .05), z + .02]))
    f += [tonneau(c[0] + .9, c[1] - 1.75), tonneau(c[0] + 1.5, c[1] + 1.95), tonneau(c[0] + .75, c[1] + 2.2, couche=True)]
    for y in (-1.25, 1.25):
        f.append(boite(c + [0, y, 1.45], (.10, .10, 2.9), B3))
    for i in range(6):
        f.append(facette(c + [-.75, -1.45 + i * .483, 2.55], (0, .483, 0), (2.7, 0, .55), ((.26, .05, .04), (.44, .38, .28))[i % 2], TOILE, .7, (-.2, 0, 1)))
    for y in (-.72, .74):
        p = c + [.02, y, 2.05]
        f += [placer(lanterne_fer(), p), tube([p + [0, 0, .25], p + [0, 0, .55]], .006, FER, METAL, 4)]
        amb(p, 1.0, 4.5)
    verre = tourne([(0, 0), (.032, 0), (.007, .009), (.006, .048), (.030, .064), (.046, .088), (.052, .116), (.0505, .1165), (.045, .09), (.02, .072)], (.50, .44, .34), FAIENCE, 28)
    f += [placer(verre, c + [-.17, .30, 1.018]), placer(tourne([(.0500, .1095), (.03, .1095), (.012, .1095), (0, .1095)], (.10, .008, .014), LIQUIDE, 32), c + [-.17, .30, 1.018]), placer(objets_fixes()["chope"], c + [-.08, -.85, 1.075]), placer(objets_fixes()["chope"], c + [-.13, .92, 1.075])]
    # la marmite d'Écuelline sur ses braises
    bornes["marmite"] = len(f)
    m = r["marmite"]
    f += [tourne([(0, .34), (.17, .36), (.26, .48), (.285, .64), (.26, .80), (.275, .86), (.255, .86), (.24, .79)], FER, METAL, 24, m), tourne([(.245, .80), (0, .80)], (.17, .062, .022), LIQUIDE, 24, m)]
    f += [tube([m + [math.cos(a) * .25, math.sin(a) * .25, .45], m + [math.cos(a) * .33, math.sin(a) * .33, 0]], .018, FER, METAL, 6) for a in (.3, 2.4, 4.5)]
    f += [placer(tourne([(0, -.05), (.05, -.02), (.055, .01), (.03, .045), (0, .05)], AMBRE * [1, .55, .3] * g.uniform(.3, 1.), PAPIER, 6), m + [g.uniform(-.17, .17), g.uniform(-.17, .17), .06]) for _ in range(16)]
    L.append([*(m + [0, 0, .20]), 4.0, 1.5, .42, .08, .16])
    bol = tourne([(0, .006), (.03, .006), (.032, 0), (.04, .004), (.072, .05), (.078, .078), (.073, .078), (.066, .052), (.03, .016), (0, .014)], (.30, .24, .17), FAIENCE, 20)
    for ou, cap, (e, l, h) in sc.ecrans:                      # deux caisses de bols empilées : elles cachent la cuisinière au moment où sa place se vide
        caisse = []
        for k in range(2):
            z, haut, biais = k * h / 2, h / 2, (0., 2.5)[k]
            caisse += [placer(coller(boite((0, 0, z + haut / 2), (e - .05, l - .05, haut - .012), B3), *[boite((0, 0, z + haut * (.09 + .205 * i)), (e, l, haut * .165), (B2, B1)[(i + k) % 2], pas=.5) for i in range(5)],
                                     *[boite((sx * (e / 2 - .01), sy * (l / 2 - .01), z + haut / 2), (.05, .05, haut - .01), B1) for sx in (-1, 1) for sy in (-1, 1)]), cap=biais)]
        caisse += [placer(bol, (x, y, h + .030 * i), cap=40. * i) for x, y, n in ((-.10, -.20, 6), (-.11, .0, 4), (-.08, .20, 7), (.10, -.11, 5), (.10, .12, 3)) for i in range(n)]
        f += [placer(q, ou, cap) for q in caisse]
    # le registre
    bornes["registre"] = len(f)
    q = r["registre"]
    f += [boite(q + [.06, .08, .75], (1.25, .56, .05), B2)] + [boite(q + [.06 + x, .08 + y, .37], (.07, .07, .74), B1) for x in (-.55, .55) for y in (-.22, .22)]
    f += [boite(q + [.04, .10, .790], (.50, .36, .026), (.16, .07, .04), CUIR), boite(q + [-.08, .10, .806], (.232, .33, .012), (.58, .52, .41), TOILE), boite(q + [.165, .10, .806], (.232, .33, .012), (.58, .52, .41), TOILE)]
    f += [tourne([(0, 0), (.032, 0), (.036, .03), (.018, .045), (.018, .05), (.014, .05)], (.05, .06, .09), FAIENCE, 12, q + [.36, .0, .775]), placer(tourne([(.014, .046), (0, .046)], (.006, .008, .02), LIQUIDE, 12), q + [.36, 0, .775]), placer(lanterne_fer(.26, .085), q + [-.42, .06, .93])]
    amb(q + [-.42, .06, .93], .55, 3.2)
    f += [tabouret(*(q + [.42, -.62, 0])[:2], .62), tabouret(*(q + [-.22, -.52, 0])[:2], .46), tabouret(r["musiciens"][0], 8.4, .50)]
    # le treuil, le banc de Faufiline, bobines et caisses
    bornes["_treuil"] = len(f)
    w = r["treuil"]
    f += [placer(tonneau(0, 0, B2, True, .9), w * [1, 1, 0] + [.9, .9, .12]), boite(w * [1, 1, 0] + [.9, 1.45, .35], (.12, .12, .7), B1), boite(w * [1, 1, 0] + [.9, .35, .35], (.12, .12, .7), B1)]
    bornes["banc"] = len(f)
    b = r["faufiline"]
    f += [boite(b + [.40, .02, .39], (1.75, .36, .06), B2)] + [boite(b + [x, .02, .18], (.10, .32, .36), B1) for x in (-.35, 1.15)]
    bornes["_caisses"] = len(f)
    for x, y, h in ((-144.9, 12.8, .62), (-144.2, 12.5, .5), (-144.7, 12.7, 1.05), (-137.2, 10.6, .5), (-124.6, 12.9, .6), (-125.4, 13.2, .5), (-119.8, 9.2, .7), (-119.9, 9.9, .55), (-156.0, 9.6, .6)):
        f.append(boite((x, y, h - .25 if h > 1 else h / 2), (.62, .58, min(h, .5)), B2, cap=float(g.uniform(-25, 25))))
    f += [tonneau(-143.3, 13.3), tonneau(-120.3, 8.1), tonneau(-155.1, 8.7), tonneau(-136.3, 11.1)]
    for x, y in ((-133.0, 14.6), (-145.9, 7.9), (-127.0, 11.6)):
        a = np.linspace(0, 2 * np.pi * 5, 110)
        f.append(tube(np.stack([x + (.34 - .012 * a / 6.28) * np.cos(a), y + (.34 - .012 * a / 6.28) * np.sin(a), .03 + .045 * a / 6.28], 1), .024, (.34, .26, .16), CORDE, 6))
    # poulies au ras des planches
    bornes["poulies"] = len(f)
    for v in sc.cordes:
        p = r["poulie_" + v]
        f += [boite(p + [-.05, 0, -.06], (.34, .10, .22), B1), tourne([(.10, -.02), (.075, 0), (.10, .02)], FER, METAL, 14, p)]
    # la cloche du refuge, son battant emmailloté
    bornes["cloche_refuge"] = len(f)
    c = r["cloche_refuge"]
    f += [boite((c[0], c[1] - .52, 1.75), (.18, .18, 3.5), B1), boite((c[0], c[1] - .10, 3.28), (.16, 1.15, .16), B1), tube([(c[0], c[1] - .46, 2.7), (c[0], c[1] - .05, 3.22)], .05, B2, BOIS, 6), facette((c[0] - .5, c[1] - .75, 3.45), (1.0, 0, 0), (0, 1.5, .28), (.16, .17, .20), TOIT, 1., (0, -.2, 1))]
    f += [tourne([(.0, .24), (.06, .235), (.115, .19), (.135, .08), (.155, -.06), (.205, -.17), (.215, -.185), (.19, -.185), (.14, -.06), (.10, .15)], (.50, .33, .14), METAL, 26, c + [0, 0, .06]), tube([c + [0, 0, .30], c + [0, 0, .47]], .018, FER, METAL, 6)]
    f += [tourne([(0, .05), (.030, .035), (.052, .0), (.055, -.03), (.035, -.06), (0, -.068)], (.60, .54, .43), TOILE, 14, c + [0, 0, -.18]), tube([c + [0, 0, -.14], c + [0, 0, .02]], .012, (.5, .44, .34), TOILE, 6)]
    f += [tube([c + [.052 * math.cos(a), .052 * math.sin(a), -.19 + .006 * k] for a in np.linspace(0, 6.3, 12)], .0035, (.28, .22, .14), CORDE, 4) for k in (0, 2, 5)]
    p = c + [.55, .12, .20]
    f += [placer(lanterne_fer(), p), boite((c[0] + .28, c[1] + .12, c[2] + .56), (.62, .05, .05), B3)]
    amb(p, 1.1, 5)
    # le Passe-Houle, amarré
    bornes["passe_houle"] = len(f)
    li = r["lisse"]
    f += coque(li, sc.mer)
    p = np.array([li[0] + 1.25, li[1] + 1.55, 1.75])
    f += [placer(lanterne_fer(), p), tube([p + [0, 0, .25], p + [1.35, .35, .5]], .008, FER, METAL, 4)]
    amb(p, 1.2, 5)
    tasse = tourne([(0, 0), (.027, 0), (.034, .02), (.038, .062), (.0355, .062), (.031, .02), (0, .008)], (.46, .43, .36), FAIENCE, 16)
    for dx in (-.13, .13):
        f += [placer(tasse, (li[0] + dx, li[1] + .02, 1.045)), placer(tourne([(.0345, .05), (0, .05)], (.13, .055, .015), LIQUIDE, 16), (li[0] + dx, li[1] + .02, 1.045))]
    f.append(boite((li[0], li[1] + .02, 1.03), (.62, .16, .03), B2))
    # le mât de la voile, ses haubans
    bornes["mat"] = len(f)
    a = r["mat"]
    f += [tube([a, a + [0, 0, 16], a + [0, 0, 33.5]], [.30, .25, .15], B2, BOIS, 14), tourne([(.52, 0), (.52, .5), (.36, .62)], B1, BOIS, 14, a)]
    for dx, dy in ((-9, -7), (-9, 8), (3, -8.5), (6.5, 9.5)):
        f.append(tube([a + [0, 0, 32.5], a + [dx, dy, .2]], .022, (.13, .11, .09), CORDE, 5))
    # arbres et jardinières
    bornes["_arbres"] = len(f)
    for x, y, h, n in ((-142.6, -5.6, 6.2, 21), (-134.0, -5.8, 5.6, 22), (-125.6, -5.4, 6.4, 23), (-118.6, 15.4, 5.4, 24)):
        f += [erable(x, y, h, n), boite((x, y, .25), (1.5, 1.5, .5), (.34, .32, .29), PIERRE), boite((x, y, .50), (1.3, 1.3, .06), (.05, .035, .025), NOIR)]
    # la mer
    for (x0, x1, y0, y1), pas in (((-182, -60, 9., 62), 2.), ((-520, -182, -260, 320), 16.), ((-182, 90, 62, 320), 12.), ((-6500, -520, -3000, 3000), 250.), ((-520, 90, 320, 3000), 120.)):
        f.append(facette((x0, y0, sc.mer), (x1 - x0, 0, 0), (0, y1 - y0, 0), (.01, .02, .03), EAU, pas, (0, 0, 1)))
    return f, np.array(L, float), bornes


_fixes = None


EQUIPES = {"kwang": (.56, .40, .09), "yin": (.20, .36, .19), "voyageur": (.09, .21, .40)}          # la couleur que chaque équipe noue à son falot


def objets_fixes():
    global _fixes
    _fixes = _fixes or objets() | {f"falot_{v}": falot(c) for v, c in EQUIPES.items()}
    return _fixes


def noms_de_la_voile(polices, patron, vadrille, W=3072, graine=300):
    """Les écritures du quai sur la toile, à l'encre : trois cents petits noms, et un nom en énorme. Rend l'encre, de 0 à 255."""
    from PIL import Image, ImageDraw, ImageFont
    larg, haut = np.ptp(patron[..., 0]), np.ptp(patron[..., 1])
    k = W / larg
    H = int(W * haut / larg)
    im = Image.new("L", (W, H))
    g = np.random.default_rng(graine)
    f = [[ImageFont.truetype(str(p), int(k * t)) for t in (.15, .19, .24, .30)] for p in polices["petites"]]
    a = "Brum Cord Amarr Goudr Filass Galét Chand Bourr Mous Gris Tart Vent Houl Sal Quill Rouf Pouss Bard Lest Gouv Racl Sèch Trém Ballot Flott Creus Nuit Sabl Ombr Port Rid Écum Gréem Tamb Poul Clap".split()
    b = "eline elot ise ivelle ain oline aume uche ette ouin ardine ival erin ousse ombe igale elin otte afre urelle".split()
    pris = [(.04 * W, H * (1 - vadrille["hauteur"]) - k * vadrille["lettre"] * .62, .96 * W, H * (1 - vadrille["hauteur"]) + k * vadrille["lettre"] * .78)]
    for _ in range(4200):
        n = a[g.integers(len(a))] + b[g.integers(len(b))]
        if g.random() < .18:
            n += " et " + a[g.integers(len(a))] + b[g.integers(len(b))]
        po = f[g.integers(len(f))][g.choice(4, p=[.35, .35, .2, .1])]
        q = Image.new("L", (int(po.getlength(n)) + 20, po.size * 2))
        ImageDraw.Draw(q).text((10, po.size * .3), n, font=po, fill=int(g.uniform(150, 255)))
        q = q.rotate(g.normal(0, 5), expand=True, resample=Image.BICUBIC)
        x, y = int(g.uniform(.03, .97) * W - q.width / 2), int(g.uniform(.03, .97) * H)
        c = (x, y, x + q.width, y + q.height * .8)
        if x < 0 or c[2] > W or c[3] > H or any(c[0] < p[2] and c[2] > p[0] and c[1] < p[3] and c[3] > p[1] for p in pris):
            continue
        pris.append(c)
        im.paste(255, (x, y), q)
    gros = ImageFont.truetype(str(polices["grosse"]), int(k * vadrille["lettre"] * 1.28))
    t = "VADRILLE"
    l = gros.getlength(t)
    if l > W * .60:
        gros = ImageFont.truetype(str(polices["grosse"]), int(k * vadrille["lettre"] * 1.28 * W * .60 / l))
        l = gros.getlength(t)
    x = (W - l) / 2
    for i, q in enumerate(t):                 # chaque lettre à sa hauteur : le nom a été écrit à genoux, avec un balai
        c = Image.new("L", (int(gros.getlength(q) * 1.6), int(gros.size * 1.6)))
        ImageDraw.Draw(c).text((gros.getlength(q) * .3, gros.size * .1), q, font=gros, fill=255)
        c = c.rotate(g.normal(0, 3.2), resample=Image.BICUBIC)
        im.paste(255, (int(x - gros.getlength(q) * .3), int(H * (1 - vadrille["hauteur"]) - gros.size * .66 + g.normal(0, .05) * gros.size)), c)
        x += gros.getlength(q)
    toi = f[0][3].font_variant(size=int(k * .42))
    ImageDraw.Draw(im).text((W * .66, H * (1 - vadrille["hauteur"]) + k * vadrille["lettre"] * .60), "ton nom", font=toi, fill=255)
    a = np.asarray(im, np.uint8)
    # l'encre a bu : bords irréguliers
    return np.ascontiguousarray((a * (.72 + .28 * np.clip(g.normal(.7, .5, a.shape), 0, 1))).astype(np.uint8))
