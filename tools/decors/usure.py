"""Où un objet s'use, et ce que l'usure découvre.

Ce qu'on touche, cogne et frotte perd d'abord ses arêtes : la peinture laisse voir le bois, le vert-de-gris laisse voir
le cuivre, l'émail s'ébrèche. Chaque sommet porte donc sa distance, en mètres, à l'arête vive la plus proche de sa
pièce. La matière du jeu en fait une bande d'usure irrégulière, sans une texture de plus.

Une arête compte si elle est saillante et franche : deux faces qui se coupent net, ou une face plate et son chanfrein.
Les pans d'un tube tournent tout aussi vite, mais tous de la même façon : ils ne sont qu'un rond, et ne s'usent pas.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from .formes import BORD, MATIERES, NEUF, Maille, unit

LOIN = 1.0                               # mètres : au-delà, plus rien ne dépend de l'arête


# ------------------------------------------------------------------------------------------------ ce que le temps change
@dataclass(frozen=True)
class Temps:
    """Ce que les années font à une matière : ses arêtes s'usent, ses surfaces se patinent.

    `garde` : part de la couleur d'origine qui reste, éclaircie de moitié, là où l'arête est usée. La patine (mousse
    exclue) suit un bruit dans l'espace de l'objet et ses creux : deux objets qui partagent une planche n'ont jamais la
    même tache.
    """
    nom: str
    largeur: float                       # bande usée, en mètres
    couleur: tuple                       # ce que l'usure découvre, en linéaire
    garde: float
    rugosite: float
    metal: float
    force: float
    patine: float                        # part de la surface patinée ; 0 : jamais
    sombre: tuple                        # couleurs de la patine, des creux aux bosses
    clair: tuple
    couvre: float                        # opacité de la patine
    mat: float                           # sa rugosité


TEMPS = (
    Temps("bois", 0.0056, (0.176, 0.101, 0.054), 0.60, 0.66, 0.0, 0.52, 0.26, (0.036, 0.021, 0.013), (0.128, 0.083, 0.053), 0.36, 0.84),
    Temps("bois peint", 0.0100, (0.165, 0.104, 0.058), 0.00, 0.82, 0.0, 0.94, 0.26, (0.075, 0.060, 0.048), (0.190, 0.165, 0.138), 0.34, 0.88),
    Temps("fer", 0.0017, (0.150, 0.142, 0.132), 0.30, 0.25, 1.0, 0.64, 0.17, (0.032, 0.019, 0.013), (0.104, 0.053, 0.029), 0.60, 0.88),
    Temps("cuivre", 0.0044, (0.430, 0.275, 0.152), 0.00, 0.36, 1.0, 0.62, 0.26, (0.046, 0.098, 0.078), (0.140, 0.245, 0.195), 0.84, 0.88),
    Temps("pierre", 0.0100, (0.430, 0.395, 0.335), 0.55, 0.92, 0.0, 0.70, 0.36, (0.075, 0.064, 0.046), (0.205, 0.180, 0.135), 0.46, 0.94),
    Temps("terre émaillée", 0.0030, (0.330, 0.160, 0.082), 0.00, 0.90, 0.0, 0.92, 0.16, (0.080, 0.068, 0.050), (0.190, 0.165, 0.130), 0.40, 0.85),
    Temps("écaille", 0.0050, (0.400, 0.310, 0.200), 0.50, 0.50, 0.0, 0.70, 0.20, (0.060, 0.050, 0.036), (0.170, 0.145, 0.105), 0.36, 0.86),
    Temps("étoffe", 0.0080, (0.300, 0.270, 0.220), 0.75, 0.95, 0.0, 0.55, 0.20, (0.070, 0.060, 0.047), (0.150, 0.130, 0.100), 0.30, 0.96),
    # le relief d'un ornement est poli par les mains et les chiffons : le vert ne tient que dans les creux
    Temps("cuivre orné", 0.0034, (0.560, 0.365, 0.205), 0.00, 0.28, 1.0, 0.72, 0.19, (0.035, 0.070, 0.055), (0.120, 0.215, 0.170), 0.80, 0.84),
    Temps("étoffe neuve", 0.0050, (0.300, 0.270, 0.220), 0.85, 0.92, 0.0, 0.25, 0.02, (0.070, 0.060, 0.047), (0.150, 0.130, 0.100), 0.12, 0.96),
    Temps("bronze noirci", 0.0028, (0.290, 0.205, 0.132), 0.00, 0.36, 1.0, 0.52, 0.20, (0.026, 0.027, 0.023), (0.088, 0.096, 0.080), 0.42, 0.86),
    Temps("cuir", 0.0042, (0.240, 0.130, 0.068), 0.20, 0.58, 0.0, 0.78, 0.28, (0.024, 0.013, 0.008), (0.120, 0.082, 0.052), 0.50, 0.80),
    Temps("bois de bout", 0.0050, (0.150, 0.087, 0.047), 0.55, 0.80, 0.0, 0.45, 0.32, (0.031, 0.020, 0.013), (0.112, 0.082, 0.057), 0.46, 0.92),   # il boit l'eau : il grise par taches, jamais le long d'un fil
    Temps("pierre sombre", 0.0085, (0.270, 0.236, 0.184), 0.55, 0.92, 0.0, 0.66, 0.34, (0.046, 0.039, 0.028), (0.135, 0.118, 0.086), 0.46, 0.94),   # grès et granit du dehors : l'arête pâlit, jamais jusqu'au blanc
)
BOIS, PEINT, FER, CUIVRE, PIERRE, EMAIL, ECAILLE, ETOFFE, ORNE, NEUVE, NOIRCI, CUIR, BOUT, BORNE = range(14)
# force du grain fin (`grain.py`) : l'émail et le cuir poli n'en montrent presque pas
GRAIN = (1.00, 0.75, 1.00, 0.90, 1.00, 0.12, 0.35, 1.00, 0.45, 0.85, 0.80, 0.10, 0.00, 1.00)
GRAIN_SANS = {"Cordage": 1.0, "Filet": 0.6, "Etoffe": 0.0, "Bois": 0.5, "Metal": 0.5, "Terre": 0.08, "Vivant": 0.0, "Jardin": 0.90, "Feuillage": 0.0}   # par emplacement, pour ce qui ne s'use pas
FLOU = (0.04, 0.66)                      # bord d'une flamme : cosinus où elle apparaît, où elle est pleine
PIED, POINTE = (0.22, 3.6), (0.50, 1.02, 0.88)   # elle naît presque transparente : ce qu'on en voit au pied, à quelle vitesse elle s'épaissit ; où sa pointe se dissipe, et combien
GRAS, SEL = (0.0, 0.90), (0.08, 1.05)    # masque DEPOT : où le gras et le sel commencent à se voir, où ils couvrent tout
POLI = (2.2, 0.60, 0.33, 0.85)      # la main et la corde ferment le bois : plein effet dès −1/2,2 ; part du relief effacée ; rugosité visée, et jusqu'où on y va
GRAS_TON, GRAS_GARDE, SEL_TON, SEL_COUVRE = (0.0035, 0.0026, 0.0018), 0.34, (0.400, 0.382, 0.340), 0.58
ROUILLE, ROUILLE_COUVRE = (0.118, 0.046, 0.017), 0.86      # sur le fer, le sel ne blanchit pas : il rouille
COUPE = (-0.55, 0.45)                    # le fil brillant d'une arête de métal s'interrompt : on ne touche pas partout
MONTEE, BOSSES = (0.30, 1.45), (1.6, 3.2)    # l'arête usée se découvre en fondu ; ce que les creux peints et le grain fin en gardent sombre
MOUSSU, VERT_S, VERT_C = (0.10, 1.7), (0.0100, 0.0135, 0.0042), (0.118, 0.126, 0.038)      # la mousse peinte gagne la pierre grain par grain : part du bruit fin, du grain ; ses creux, ses pointes
# flaques : chaque pièce a gauchi à sa façon, somme d'ondes longues (rad/m, rad/m, phase, poids) décalée par pièce ; l'eau remplit le creux d'une seule lame
ONDES = ((1.15, 1.4, 1.3, 1.00), (-1.6, 0.7, 4.0, 1.00), (1.8, -1.0, 2.2, 0.90), (0.5, 1.9, 5.5, 0.90), (3.9, 2.3, 0.4, 0.22), (-2.5, 4.2, 3.1, 0.22),
         (7.7, -5.3, 1.9, 0.06), (-2.2, 9.6, 5.0, 0.06), (21.0, 9.0, 0.7, 0.018), (-12.0, 20.0, 2.9, 0.018))
NIVEAU = (2.10, 2.08)                     # hauteur de l'eau, en écarts types du gauchi : 2,10 · √averse − 2,08
CUVETTE = (1.90, 0.25, 0.050, 0.16, 0.03) # une pièce plus basse que ses voisines ; ses bords relevés, sur cinq centimètres ; les gerces boivent d'abord ; les brins dépassent
RIVE, HALO, BUE, BU = 0.03, 0.20, 2.60, (0.60, 0.40)   # le bord d'une flaque est net ; une auréole sombre de cinq centimètres ; plus loin, le bois a bu de moins en moins


def ecart_ondes() -> float:
    """Écart type de la somme des ondes : chacune compte pour la moitié du carré de son poids."""
    return float(np.sqrt(0.5 * sum(w * w for *_, w in ONDES)))


MOUILLE = (0.62, 0.55, 0.49)             # ce qui reste de la couleur d'un bois trempé : il fonce et roussit
HUMIDE = (0.40, 0.18)                    # rugosité d'une matière humide, selon la sienne : mate encore ; seul un film d'eau brille
FILM = (0.40, 1.00, 0.75)                # au-delà d'une averse, l'eau ne s'en va plus assez vite : un film continu couvre tout
BOIT = (0.95, 30.0)                      # au-delà de cette rugosité, c'est de la terre ou de la mousse : rien n'y stagne
BIAIS = 0.50                             # regard le plus rasant que compte une vitre ou une flamme (cosinus)
ECART = 0.0725                           # écart type des bruits, autour de 0,5 ; la matière les ramène à un écart type de un


def classe(planche: str, zone: str) -> int:
    """Ce que l'usure découvre sous une bande de matière ; -1 si elle ne s'use pas."""
    if planche == "Bois":
        return PEINT if zone.startswith(("peint", "frise")) else BOUT if zone.startswith("bout_") else BOIS
    if planche == "Metal":
        if zone.startswith(("frise", "medaillon", "plaque", "embleme")):
            return ORNE
        return FER if "_f" in zone or "_r" in zone else NOIRCI if "_n" in zone else CUIVRE
    if planche == "Etoffe":
        return CUIR if zone.startswith("cuir") else ETOFFE if zone.startswith(("indigo", "ivoire", "garance", "jute")) else -1
    if planche == "Terre":
        if zone.startswith(("bloc", "ardoise", "frise")):
            return PIERRE
        if zone.startswith(("vernis", "terre", "carreau")):
            return EMAIL
        return ECAILLE if zone.startswith(("ecaille", "osier", "liege")) else -1
    if planche == "Jardin":
        return BORNE if zone.startswith(("granit", "gres")) else BOIS if zone.startswith("baguette") else -1
    return -1


PLEIN_JARDIN = ("humus", "mousse", "granit", "gres", "baguette")      # le reste de la planche Jardin est fait de feuilles et de pétales


def feuillage(m: Maille, z=None) -> np.ndarray:
    """Triangles d'une plante : deux faces, lumière qui traverse, vent."""
    r = m.m == MATIERES.index("Jardin")
    if r.any():
        r &= np.array([p == "Jardin" and not n.startswith(PLEIN_JARDIN) for p, n in noms_zones()])[zones(m) if z is None else z]
    return r


def feu(m: Maille, z=None) -> np.ndarray:
    """Triangles d'une flamme : elle a sa propre matière, sans ombre, au bord qui se fond."""
    r = m.m == MATIERES.index("Terre")
    if r.any():
        r &= np.array([p == "Terre" and n.startswith("flamme") for p, n in noms_zones()])[zones(m) if z is None else z]
    return r


_CARTES = {}


def _cartes():
    from .matieres import planches
    if not _CARTES:
        k = 0
        for p in MATIERES:
            pl = planches()[p]
            _CARTES[p] = (k, np.array([(z.x if not z.file else -1e9, z.y, z.l if not z.file else 2e9, z.h) for z in pl.zones.values()]), pl.cote, list(pl.zones))
            k += len(pl.zones)
    return _CARTES


def zones(m: Maille) -> np.ndarray:
    """Zone de matière de chaque triangle : numéro dans `noms_zones()`."""
    _cartes()
    r = np.zeros(len(m.t), int)
    q = m.uv[m.t].mean(1)
    for i, p in enumerate(MATIERES):
        s = m.m == i
        if s.any():
            k, b, cote, _ = _CARTES[p]
            x, y = q[s, 0] * cote, ((1 - q[s, 1]) % 1.0) * cote
            # la zone dont le rectangle est le plus près : une pièce étirée peut mordre d'un cheveu sur sa marge
            e = np.maximum(np.maximum(b[:, 0] - x[:, None], x[:, None] - b[:, 0] - b[:, 2]), 0) + np.maximum(np.maximum(b[:, 1] - y[:, None], y[:, None] - b[:, 1] - b[:, 3]), 0)
            r[s] = k + e.argmin(1)
    return r


def noms_zones() -> list:
    """[(planche, zone)], dans l'ordre des numéros rendus par `zones`."""
    zones(Maille.vide())
    return [(p, z) for p in MATIERES for z in _CARTES[p][3]]


def classes(m: Maille, z=None) -> np.ndarray:
    """Classe d'usure de chaque triangle."""
    t = np.array([classe(p, n) for p, n in noms_zones()])
    k = t[zones(m) if z is None else z]
    return np.where((k == ETOFFE) & (m.c[m.t, NEUF].mean(1) > 0.5), NEUVE, k)


# ------------------------------------------------------------------------------------------------ arêtes vives
def cle(*colonnes) -> np.ndarray:
    """Une seule clé entière pour plusieurs colonnes d'entiers : bien plus rapide à trier que des lignes."""
    h = np.zeros(len(colonnes[0]), np.uint64)
    for c in colonnes:
        h = (h ^ np.asarray(c, np.int64).view(np.uint64)) * np.uint64(0x9E3779B97F4A7C15)
        h ^= h >> np.uint64(29)
    return h


def pieces(m: Maille) -> np.ndarray:
    """Pièce de chaque sommet."""
    r = np.zeros(len(m.v), np.int64)
    r[m.t.ravel()] = np.repeat(m.p, 3)
    return r


def soude(m: Maille, sp=None) -> np.ndarray:
    """Lieu de chaque sommet : deux sommets au même endroit de la même pièce portent le même numéro."""
    q = np.round(m.v / 2e-5).astype(np.int64)
    return np.unique(cle(pieces(m) if sp is None else sp, *q.T), return_inverse=True)[1]


@dataclass
class Aretes:
    a: np.ndarray                        # (k, 3)
    b: np.ndarray
    p: np.ndarray                        # pièce

    def __len__(self):
        return len(self.p)


def vives(m: Maille) -> Aretes:
    """Arêtes que l'usage mange, et ourlets des étoffes."""
    if not len(m.t):
        return Aretes(np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0, int))
    w = soude(m)
    t = w[m.t]
    q = m.v[m.t]
    g = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    aire2, fn, centre = np.linalg.norm(g, axis=1), unit(g), q.mean(1)
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    s = np.concatenate([m.t[:, [0, 1]], m.t[:, [1, 2]], m.t[:, [2, 0]]])
    f = np.tile(np.arange(len(t)), 3)
    tourne = e[:, 0] > e[:, 1]
    s[tourne], e[tourne] = s[tourne][:, ::-1], e[tourne][:, ::-1]
    c = e[:, 0].astype(np.int64) * (int(w.max()) + 1) + e[:, 1]
    o = np.argsort(c, kind="stable")
    d = np.flatnonzero(np.r_[True, np.diff(c[o]) != 0])
    n = np.diff(np.r_[d, len(c)])
    kl = classes(m)

    i, j = o[d[n == 2]], o[d[n == 2] + 1]
    A, B = f[i], f[j]
    nA, nB = fn[A], fn[B]
    angle = lambda x, y: np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", x, y), -1, 1)))
    th = angle(nA, nB)
    lA, lB = unit(m.n[s[i, 0]] + m.n[s[i, 1]]), unit(m.n[s[j, 0]] + m.n[s[j, 1]])
    lon = np.linalg.norm(m.v[s[i, 0]] - m.v[s[i, 1]], axis=1)
    saillant = np.einsum("ij,ij->i", centre[B] - centre[A], nA) < -1e-7
    dur = (angle(lA, lB) > 25) & (th > 25)
    franc = np.abs(angle(lA, nA) - angle(lB, nB)) > 0.55 * th                      # une face plate contre un chanfrein
    hA, hB = aire2[A] / np.maximum(lon, 1e-9), aire2[B] / np.maximum(lon, 1e-9)
    mince = np.minimum(hA, hB) < 0.40 * np.maximum(hA, hB)                         # un pan étroit contre un pan large
    use = saillant & (th > 18) & (dur | franc | mince) & (np.minimum(kl[A], kl[B]) >= 0) & (lon > 1e-4)
    i = i[use]
    ourlet = o[d[n == 1]]
    ourlet = ourlet[kl[f[ourlet]] == ETOFFE]
    k = np.concatenate([i, ourlet])
    return Aretes(m.v[s[k, 0]], m.v[s[k, 1]], m.p[f[k]])


def distance(v: np.ndarray, p: np.ndarray, r: Aretes, pas=0.006) -> np.ndarray:
    """Distance de chaque point à l'arête vive la plus proche de sa pièce."""
    from scipy.spatial import cKDTree
    d = np.full(len(v), LOIN)
    if not len(r) or not len(v):
        return d
    n = np.maximum(1, np.ceil(np.linalg.norm(r.b - r.a, axis=1) / pas).astype(int))
    k = np.repeat(np.arange(len(r)), n + 1)
    rang = np.arange(len(k)) - np.repeat(np.r_[0, np.cumsum(n + 1)[:-1]], n + 1)
    x = r.a[k] + (rang / n[k])[:, None] * (r.b - r.a)[k]
    # une seule recherche pour toutes les pièces : elles s'écartent dans une quatrième dimension
    loin = 50.0
    h, i = cKDTree(np.column_stack([x, loin * r.p[k]])).query(np.column_stack([v, loin * np.asarray(p, float)]), distance_upper_bound=LOIN + 0.01, workers=1)
    ok = np.isfinite(h)
    s = k[i[ok]]
    ab, ap = (r.b - r.a)[s], v[ok] - r.a[s]
    u = np.clip(np.einsum("ij,ij->i", ap, ab) / np.maximum(np.einsum("ij,ij->i", ab, ab), 1e-18), 0, 1)
    d[ok] = np.minimum(np.linalg.norm(ap - u[:, None] * ab, axis=1), LOIN)
    return d


# ------------------------------------------------------------------------------------------------ couper des triangles
def coupe(m: Maille, i, j, v=None, n=None) -> Maille:
    """Ajoute un sommet au milieu des arêtes (i, j) données, i < j, et recoupe tous les triangles qui les touchent."""
    N = len(m.v)
    c = np.asarray(i, np.int64) * N + j
    o = np.argsort(c)
    c = c[o]
    def milieu(a, b):
        q = np.minimum(a, b).astype(np.int64) * N + np.maximum(a, b)
        k = np.minimum(np.searchsorted(c, q), len(c) - 1)
        return np.where(c[k] == q, N + o[k], -1)
    P = m.t.T
    M = np.stack([milieu(P[k], P[(k + 1) % 3]) for k in range(3)])
    nb = (M >= 0).sum(0)
    r, qui = [m.t[nb == 0]], [np.flatnonzero(nb == 0)]
    def tourne(k, dec):
        s = (dec + np.arange(3)[:, None]) % 3
        return np.take_along_axis(P[:, k], s, 0), np.take_along_axis(M[:, k], s, 0)
    k = np.flatnonzero(nb == 1)
    (a, b, d), (x, _, _) = tourne(k, (M[:, k] >= 0).argmax(0))
    r += [np.column_stack([a, x, d]), np.column_stack([x, b, d])]
    qui += [k, k]
    w = np.concatenate([m.v, 0.5 * (m.v[i] + m.v[j]) if v is None else v])
    k = np.flatnonzero(nb == 2)
    (a, b, d), (x, y, _) = tourne(k, ((M[:, k] < 0).argmax(0) + 1) % 3)
    court = np.linalg.norm(w[a] - w[y], axis=1) < np.linalg.norm(w[x] - w[d], axis=1)
    r += [np.column_stack([x, b, y]), np.where(court[:, None], np.column_stack([a, x, y]), np.column_stack([a, x, d])), np.where(court[:, None], np.column_stack([a, y, d]), np.column_stack([x, y, d]))]
    qui += [k, k, k]
    k = np.flatnonzero(nb == 3)
    a, b, d = P[:, k]
    x, y, z = M[:, k]
    r += [np.column_stack(q) for q in ((a, x, z), (x, b, y), (z, y, d), (x, y, z))]
    qui += [k] * 4
    qui = np.concatenate(qui)
    return Maille(w, np.concatenate([m.n, unit(m.n[i] + m.n[j]) if n is None else n]), np.concatenate([m.uv, 0.5 * (m.uv[i] + m.uv[j])]),
                  np.concatenate([m.c, 0.5 * (m.c[i] + m.c[j])]), np.concatenate(r), m.m[qui], m.p[qui])


def cotes(m: Maille):
    """Arêtes du maillage, chacune une fois : (i, j) avec i < j."""
    e = np.sort(np.concatenate([m.t[:, [0, 1]], m.t[:, [1, 2]], m.t[:, [2, 0]]]), 1).astype(np.int64)
    k = np.unique(e[:, 0] * len(m.v) + e[:, 1])
    return k // len(m.v), k % len(m.v)


def marque(m: Maille, r: Aretes | None = None, tours=5, gain=0.009, mini=0.013) -> Maille:
    """Écrit la distance à l'arête dans les masques. Une face large qui n'a de sommets que sur ses bords en reçoit au milieu,
    sinon la carte graphique croirait la face entière usée."""
    r = vives(m) if r is None else r
    if not len(r):
        return m
    for tour in range(tours):
        d = distance(m.v, pieces(m), r)
        i, j = cotes(m)
        x = 0.5 * (m.v[i] + m.v[j])
        vrai = distance(x, pieces(m)[i], r)
        casse = (vrai < LOIN) & (vrai > mini) & (vrai - 0.5 * (d[i] + d[j]) > gain)
        if not casse.any():
            break
        m = coupe(m, i[casse], j[casse])
    c = m.c.copy()
    c[:, BORD] = np.where((c[:, NEUF] > 0.5) & (m.c[:, BORD] >= LOIN), LOIN, np.minimum(c[:, BORD], distance(m.v, pieces(m), r)))     # « neuf » : rien ne frotte cette pièce, ses arêtes gardent leur patine
    return replace(m, c=c)
