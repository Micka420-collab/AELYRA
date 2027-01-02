"""Micro-relief partagé : quatre petites images carrelables, communes à tous les personnages.

Les images d'un personnage comptent 7 à 19 pixels par centimètre : à 60 cm de la caméra, une toile ou un cuir y
sont flous. Les agrandir coûterait de la mémoire à chaque personnage. Ces quatre images en comptent cent par
centimètre et servent à tous : fils de l'étoffe, grain du cuir, piqûres du métal, poudre de la cendre. Elles se
posent sur la seconde couche d'UV du modèle, à l'échelle réelle, et la couleur de sommet dit laquelle lire.

Rouge et vert portent la pente du relief (convention DirectX, comme nos autres normales), le bleu ce qui dépasse ou
se creuse autour de 0,5. Tout est calculé ici, sans photographie ni image extérieure.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

COTE_CM = 5.0          # une image couvre cinq centimètres de matière
TAILLE = 512
SUR = 2                # suréchantillonnage : les bords des fils et des rayures sont moyennés
CLASSES = ("Etoffe", "Cuir", "Metal", "Cendre")

# matière de `matieres.MATIERES` : image à lire
CLASSE = {
    "corde": "Etoffe", "laine": "Etoffe", "gambison": "Etoffe", "toile": "Etoffe", "tabard": "Etoffe", "ruban": "Etoffe",
    "cuir": "Cuir", "cuir_souple": "Cuir", "cuir_botte": "Cuir",
    "fer": "Metal", "plastron": "Metal", "fer_casque": "Metal", "fer_chaine": "Metal", "fer_lame": "Metal", "cuivre": "Metal",
    "lanterne": "Metal", "lime": "Metal",
    "cendre": "Cendre", "oeil": "Cendre",
}


@dataclass(frozen=True)
class Force:
    """Ce qu'une image change à la matière, à force 1 : pente ajoutée à la normale, rugosité et couleur selon la hauteur."""
    normale: float
    rugosite: float
    couleur: float


# réglées à l'oeil sur le garde : nettes à 60 cm, encore lisibles à 1,2 m, sans grain visible à 3 m
FORCES = {"Etoffe": Force(0.70, 0.00, 0.50), "Cuir": Force(0.45, -0.20, 0.40), "Metal": Force(0.24, -0.25, 0.35), "Cendre": Force(1.00, -0.15, 0.90)}
DISTANCE_CM = (250.0, 700.0)      # le détail s'efface entre ces deux distances de la caméra
SANS = (1.0, 1.0, 1.0, 1.0)       # sommet sans micro-relief : le blanc qu'Unreal donne à un maillage sans couleurs
# Comment les fils du carreau se couchent sur la matière : angle dans le patron, en degrés, finesse le long des fils et en travers.
# La maille du tricot est déjà peinte : le micro-relief n'y montre que les brins, plus fins que les fils d'une toile.
# Une corde n'est pas tissée : le même carreau, très étiré dans le sens des torons peints par garde_objets, en donne les fibres.
TRAME = {"laine": (0.0, 1.8, 1.8), "corde": (-33.0, 0.12, 1.3)}


def classe(matiere: str) -> str:
    try:
        return CLASSE[matiere]
    except KeyError:
        raise ValueError(f"matière sans micro-relief : {matiere!r}. Ajoute-la à details.CLASSE ({', '.join(CLASSES)})") from None


def couleur(matiere: str) -> tuple[float, float, float]:
    """Un seul canal à 1 : rouge étoffe, vert cuir, bleu métal ; tout à 0 pour la cendre. Aucun gamma ne peut le changer."""
    k = CLASSES.index(classe(matiere))
    return tuple(float(i == k) for i in range(3))


def pose(plan, ilot, affines, matiere: str):
    """Seconde couche d'UV et couleur de sommet d'une pièce : (n, 2) et (n, 4).

    `plan` : position de chaque sommet dans le patron, en cm. `affines` : place de chaque îlot dans l'image du
    personnage. Le micro-relief suit le droit fil du patron, ou les torons d'une corde, alors que l'îlot a pu être
    tourné pour tenir dans l'image : l'alpha garde l'angle entre les deux, en tours, et la matière tourne la pente
    du détail d'autant.
    """
    ilot = np.asarray(ilot)
    angle, long, travers = TRAME.get(matiere, (0.0, 1.0, 1.0))
    angle = math.radians(angle)
    c, s = math.cos(angle), math.sin(angle)
    uv = np.asarray(plan, float) @ np.array([[c, -s], [s, c]]) * [long, travers] / COTE_CM
    # le motif se répète à chaque unité : près de zéro, les UV en demi-précision du moteur restent justes
    n = np.maximum(np.bincount(ilot, minlength=len(affines)), 1)
    uv = uv - np.round(np.column_stack([np.bincount(ilot, uv[:, k], len(affines)) / n for k in (0, 1)]))[ilot]
    a = np.asarray(affines, float)
    tours = ((np.arctan2(a[:, 1, 0], a[:, 0, 0]) + angle) / (2 * math.pi)) % 1.0
    return uv, np.column_stack([np.tile(couleur(matiere), (len(uv), 1)), np.where(tours > 1 - 1e-6, 0.0, tours)[ilot]])


# ---- outils périodiques -------------------------------------------------------------------------------------------
def _repli(d):
    """Écart le plus court sur un carreau replié."""
    return (d + 0.5) % 1.0 - 0.5


def _marche(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _grille(n):
    """(vers le bas, vers la droite) au centre de chaque pixel, en parts de carreau."""
    c = (np.arange(n) + 0.5) / n
    return np.meshgrid(c, c, indexing="ij")


def onde(n, court, long, graine, pente=0.0, angle=0.0, etire=1.0):
    """Bruit d'écart type 1, périodique, fait des longueurs d'onde comprises entre `court` et `long` centimètres.

    `etire` allonge le dessin dans la direction `angle`. Le dessin ne dépend que de la graine, pas de la taille.
    """
    m = math.ceil(COTE_CM / court)
    k = np.arange(-m, m + 1)
    ky, kx = np.meshgrid(k, k, indexing="ij")
    r = np.random.default_rng(graine)
    c = r.normal(size=ky.shape) + 1j * r.normal(size=ky.shape)
    f = np.hypot((kx * math.cos(angle) + ky * math.sin(angle)) * etire, ky * math.cos(angle) - kx * math.sin(angle))
    bas, haut = COTE_CM / long, COTE_CM / court
    c *= _marche(0.75 * bas, 1.25 * bas, f) * (1 - _marche(0.8 * haut, haut, f)) * np.maximum(f, 0.5) ** -pente
    c /= math.sqrt(0.5 * (np.abs(c) ** 2).sum())
    c *= np.exp(1j * math.pi * (kx + ky) / n)             # valeurs prises au centre des pixels
    ok = (np.abs(kx) < n / 2) & (np.abs(ky) < n / 2)
    s = np.zeros((n, n), complex)
    s[ky[ok] % n, kx[ok] % n] = c[ok]
    return np.fft.ifft2(s).real * n * n


def semis(nombre, graine, tours=5):
    """Points bien répartis, sans grumeau ni alignement, sur un carreau replié."""
    p = np.random.default_rng(graine).random((nombre, 2))
    y, x = _grille(max(64, int(3 * math.sqrt(nombre))))
    q = np.column_stack([y.ravel(), x.ravel()])
    for _ in range(tours):
        _, i = cKDTree(p, boxsize=1.0).query(q)
        d = _repli(q - p[i])
        c = np.maximum(np.bincount(i, minlength=nombre), 1)
        p = (p + 0.8 * np.column_stack([np.bincount(i, d[:, a], nombre) / c for a in (0, 1)])) % 1.0
        p[p >= 1.0] = 0.0
    return p


def cellules(y, x, p, voisins=5):
    """Pavage de Voronoï replié : (distance au bord en cm, numéro de cellule, écart au centre en cm)."""
    q = np.column_stack([y.ravel(), x.ravel()]) % 1.0
    q[q >= 1.0] = 0.0
    _, i = cKDTree(p, boxsize=1.0).query(q, k=voisins, workers=-1)
    a = _repli(q - p[i[:, 0]])
    bord = np.full(len(q), 1.0)
    for j in range(1, voisins):
        b = _repli(p[i[:, j]] - p[i[:, 0]])
        l = np.maximum(np.hypot(b[:, 0], b[:, 1]), 1e-9)
        bord = np.minimum(bord, l / 2 - (a * b).sum(1) / l)
    return bord.reshape(y.shape) * COTE_CM, i[:, 0].reshape(y.shape), a.reshape(*y.shape, 2) * COTE_CM


def pastilles(y, x, nombre, rayon, graine, irregulier=None):
    """Creux ronds de `rayon` cm, 1 au centre et 0 dehors. `irregulier` déforme leur contour."""
    p = semis(nombre, graine, 2)
    q = np.column_stack([y.ravel(), x.ravel()])
    d, _ = cKDTree(p, boxsize=1.0).query(q, workers=-1)
    d = d.reshape(y.shape) * COTE_CM / rayon
    if irregulier is not None:
        d = d * (1 + irregulier)
    return np.clip(1 - d * d, 0, 1) ** 1.6


def traits(n, nombre, longueur, epaisseur, graine, angles=None, courbe=0.15, dispersion=0.12):
    """Traits fins à main levée, effilés aux deux bouts, qui traversent les bords du carreau. Valeurs de 0 à 1.

    `longueur` et `epaisseur` : bornes en cm. `angles` : directions préférées en radians, sinon toutes.
    """
    import cv2
    r = np.random.default_rng(graine)
    im = np.zeros((n, n), np.float32)
    ech = n / COTE_CM
    for _ in range(nombre):
        l = math.exp(r.uniform(*np.log(longueur))) * ech
        a = r.uniform(0, math.pi) if angles is None else angles[r.integers(len(angles))] + r.normal(0, dispersion)
        m = max(4, int(l / (0.12 * ech)))
        s = np.linspace(0, 1, m + 1)
        dir_ = a + courbe * (r.normal() * (s - 0.5) + 0.5 * r.normal() * np.sin(2 * math.pi * s))
        p = np.cumsum(np.column_stack([np.cos(dir_), np.sin(dir_)]) * l / m, 0) + r.random(2) * n
        force = r.uniform(0.35, 1.0)
        e = r.uniform(*epaisseur) * ech
        o = np.floor(p.min(0) - e - 3)
        h = (np.ceil(p.max(0) + e + 3) - o).astype(int)
        coin = np.zeros((h[1], h[0]), np.uint8)
        pts = np.round((p - o) * 16).astype(int)
        for i in range(m):
            t = (i + 0.5) / m
            cv2.line(coin, tuple(map(int, pts[i])), tuple(map(int, pts[i + 1])), int(255 * force * min(1, 3.2 * min(t, 1 - t))), max(1, round(e)), cv2.LINE_AA, 4)
        i, j = np.nonzero(coin)
        # le trait qui sort d'un côté rentre de l'autre
        np.maximum.at(im, ((i + int(o[1])) % n, (j + int(o[0])) % n), coin[i, j] / np.float32(255))
    return im


# ---- les quatre matières : hauteur en centimètres ------------------------------------------------------------------
def _fils(le_long, travers, nombre, croises, decalage, graine):
    """Un rang de fils parallèles : hauteur en parts de fil, très bas entre eux. Chaque fil est plus ou moins gros."""
    r = np.random.default_rng(graine)
    m = 256
    f = np.fft.rfftfreq(m, 1 / m)

    def lent(periodes, force):
        """Une courbe douce par fil, qui se referme au bord du carreau."""
        s = (r.normal(size=(nombre, len(f))) + 1j * r.normal(size=(nombre, len(f)))) * np.exp(-(f / periodes) ** 2) * (f > 0)
        c = np.fft.irfft(s, m, axis=1)
        return force * c / c.std()
    # quelques fils nettement plus gros, et des boutons de filage le long de tous
    rayon = 0.49 * (1 + r.normal(0, 0.06, nombre) + 0.15 * (r.random(nombre) > 0.88))[:, None] * (1 + lent(9, 0.06) + 0.20 * np.clip(lent(16, 1.0) - 1.7, 0, 1.4))
    centre = 0.5 + np.clip(r.normal(0, 0.05, nombre), -0.1, 0.1)[:, None] + lent(5, 0.05)
    niveau = r.normal(0, 0.10, nombre)[:, None] + lent(5, 0.06)
    phase, tours = r.random(nombre) * 2 * math.pi, round(1.1 * croises)
    c = travers * nombre
    i0 = np.floor(c).astype(int)
    a = (le_long * m) % m
    j = a.astype(int) % m
    p = a - np.floor(a)
    lit = lambda table, i: table[i, j] * (1 - p) + table[i, (j + 1) % m] * p
    haut = np.full(c.shape, -9.0)
    for d in (-1, 0, 1):
        i = (i0 + d) % nombre
        # dessus, dessous : le fil ondule autour de ceux qu'il croise, s'étale quand il passe dessus et se serre dessous
        o = np.cos(math.pi * (le_long * croises - 0.5 + i + decalage))
        t = (c - i0 - d - lit(centre, i)) / (lit(rayon, i) * (1 + 0.20 * o))
        rond = np.sqrt(np.clip(1 - t * t, 0, 1))
        # brins tordus : des sillons en biais sur chaque fil
        brins = np.cos(2 * math.pi * (tours * le_long + 1.9 * np.arcsin(np.clip(t, -1, 1)) / 1.4) + phase[i]) * rond
        haut = np.where(np.abs(t) < 1, np.maximum(haut, 0.40 * o + 0.6 * lit(niveau, i) + 0.60 * rond + 0.055 * brins), haut)
    return haut


def _etoffe(n):
    """Toile filée à la main : huit fils au centimètre dans un sens, sept dans l'autre, jamais de la même grosseur."""
    y, x = _grille(n)
    chaine, trame = 40, 36                                    # nombres pairs : le damier se referme aux bords
    dy, dx = (0.0022 * onde(n, 0.5, 2.5, s) for s in (11, 12))      # le tissage n'est jamais tout à fait droit
    h = np.maximum(_fils(y + dy, x + dx, chaine, trame, 0, 21), _fils(x + dx, y + dy, trame, chaine, 1, 22))
    h = np.maximum(h, -0.55)                                  # fond des jours entre les fils
    h = 0.032 * h + 0.0022 * onde(n, 0.35, 1.6, 13) + 0.0008 * onde(n, 0.03, 0.08, 14)
    peluche = gaussian_filter(traits(n, 90, (0.25, 1.0), (0.006, 0.009), 15, courbe=1.6), 0.4 * SUR, mode="wrap")
    return h + 0.010 * np.minimum(peluche * 1.6, 1)


def _cuir(n):
    """Cuir gras : grain à petites cellules bombées, plis qui les traversent, pores et craquelures."""
    y, x = _grille(n)
    wy, wx = (0.0036 * onde(n, 0.25, 1.4, s) for s in (31, 32))
    r = np.random.default_rng(34)

    def bombe(nombre, graine, rayon):
        bord, qui, _ = cellules(y + wy, x + wx, semis(nombre, graine))
        t = 1 - np.clip(bord / rayon, 0, 1)
        return (1 - t ** 2.2) * (0.7 + 0.6 * r.random(nombre)[qui])
    # grandes cellules, elles-mêmes couvertes d'un grain plus fin
    grain = 0.0150 * bombe(1150, 33, 0.055) + 0.0050 * bombe(4200, 43, 0.026)
    large, _, _ = cellules(y + 1.6 * wy, x + 1.6 * wx, semis(120, 35))
    plis = np.exp(-(np.maximum(large, 0) / 0.030) ** 2) * _marche(-0.5, 0.7, onde(n, 0.5, 2.0, 36))
    fend, _, _ = cellules(y + 2.4 * wx, x - 2.4 * wy, semis(300, 37))
    craquelures = np.exp(-(np.maximum(fend, 0) / 0.010) ** 2) * _marche(0.35, 1.1, onde(n, 0.4, 1.5, 38))
    pores = pastilles(y, x, 420, 0.022, 39, 0.22 * onde(n, 0.03, 0.1, 40))
    return grain - 0.0130 * plis - 0.0110 * craquelures - 0.0085 * pores + 0.0024 * onde(n, 0.25, 1.0, 41) + 0.0006 * onde(n, 0.025, 0.07, 42)


def _metal(n):
    """Fer porté : rayures de tous les jours, piqûres de rouille par petits groupes, presque rien de plus large."""
    y, x = _grille(n)
    peau = 0.0004 * onde(n, 0.10, 0.45, 51, 0.8) + 0.0006 * onde(n, 0.25, 1.1, 52) + 0.0002 * onde(n, 0.02, 0.05, 53)
    b = 0.16 * onde(n, 0.05, 0.16, 54)
    amas = _marche(-0.4, 1.0, onde(n, 0.35, 1.3, 60))
    piqures = (0.0022 * pastilles(y, x, 300, 0.017, 55, b) * (0.15 + 0.85 * amas) + 0.0032 * pastilles(y, x, 70, 0.027, 56, b) * (0.25 + 0.75 * amas)
               + 0.0035 * pastilles(y, x, 9, 0.045, 57, b))
    # polissage à la pierre en trois passes, puis les coups reçus : nombreux et courts, aucun ne se remarque d'un carreau à l'autre
    fines = gaussian_filter(traits(n, 1100, (0.35, 2.4), (0.005, 0.010), 58, (0.42, 2.05, 2.75), 0.06, 0.13), 0.35 * SUR, mode="wrap")
    coups = traits(n, 210, (0.30, 1.8), (0.010, 0.026), 59, None, 0.12)
    fortes, bourrelet = gaussian_filter(coups, 0.5 * SUR, mode="wrap"), gaussian_filter(coups, 1.8 * SUR, mode="wrap")
    relief = peau - piqures - 0.0022 * fines - 0.0040 * fortes + 0.0014 * bourrelet
    # une rayure est creuse et pourtant claire : elle met le fer à nu
    return relief, relief + 0.0031 * fines + 0.0062 * fortes


def _cendre(n):
    """Cendre prise en croûte : écailles qui se chevauchent, fentes, pores, éclats, et une poudre par-dessus."""
    y, x = _grille(n)
    wy, wx = (0.0040 * onde(n, 0.16, 1.2, s, 0.5) for s in (61, 62))
    r = np.random.default_rng(63)

    def ecailles(nombre, graine, haut, penche, vif):
        """Chaque écaille a sa hauteur et sa pente : un bord dépasse, l'autre passe dessous."""
        bord, qui, d = cellules(y + wy, x + wx, semis(nombre, graine))
        pan = haut * r.random(nombre)[qui] + (d * r.normal(0, penche, (nombre, 2))[qui]).sum(-1)
        return pan - haut * 0.5 * np.exp(-np.maximum(bord, 0) / vif)
    grandes = ecailles(230, 64, 0.022, 0.060, 0.010)
    petites = ecailles(1500, 65, 0.011, 0.075, 0.006) * _marche(-0.3, 0.8, onde(n, 0.4, 1.6, 66))
    fendu, _, _ = cellules(y + 1.3 * wx, x - 1.3 * wy, semis(110, 67))
    fentes = np.exp(-(np.maximum(fendu, 0) / 0.012) ** 2) * _marche(0.0, 0.9, onde(n, 0.35, 1.5, 68))
    pores = 0.7 * pastilles(y, x, 520, 0.020, 69, 0.2 * onde(n, 0.03, 0.1, 70)) + pastilles(y, x, 80, 0.038, 71, 0.2 * onde(n, 0.05, 0.15, 72))
    poudre = 0.0015 * onde(n, 0.02, 0.06, 73) + 0.0022 * onde(n, 0.06, 0.25, 74)
    return gaussian_filter(grandes + petites, 0.55 * SUR, mode="wrap") - 0.022 * fentes - 0.014 * pores + poudre


RELIEFS = {"Etoffe": _etoffe, "Cuir": _cuir, "Metal": _metal, "Cendre": _cendre}
# rayon, en cm, du voisinage auquel la hauteur se compare : plus large, chaque carreau montrerait ses taches de loin
VOISINAGE = {"Etoffe": 0.14, "Cuir": 0.10, "Metal": 0.05, "Cendre": 0.07}


# ---- images --------------------------------------------------------------------------------------------------------
def releve(classe_: str, taille=TAILLE):
    """(pente vers la droite et vers le bas, hauteur au-dessus du voisinage), en cm, moyennées sur chaque pixel de l'image."""
    n = taille * SUR
    h = RELIEFS[classe_](n)
    h, clair = h if isinstance(h, tuple) else (h, h)
    # rien de plus large que deux centimètres et demi : un défaut isolé se répéterait à l'oeil tous les cinq
    s = np.fft.fft2(h)
    k = np.fft.fftfreq(n, 1 / n)
    s[np.hypot(*np.meshgrid(k, k)) <= COTE_CM / 2.5] = 0
    h = np.fft.ifft2(s).real
    pas = 2 * COTE_CM / n
    g = np.stack([np.roll(h, -1, 1) - np.roll(h, 1, 1), np.roll(h, -1, 0) - np.roll(h, 1, 0)], -1) / pas
    pente = -g / np.sqrt(1 + (g * g).sum(-1, keepdims=True))
    clair = clair - gaussian_filter(clair, VOISINAGE[classe_] * n / COTE_CM, mode="wrap")
    moyenne = lambda a: a.reshape(taille, SUR, taille, SUR, -1).mean((1, 3))
    return moyenne(pente), moyenne(clair)[..., 0]


def image(classe_: str, taille=TAILLE) -> np.ndarray:
    """Image RVB en octets. Pente et hauteur occupent toute la plage utile : `FORCES` leur rend leur ampleur."""
    if taille < 32 or taille & (taille - 1):
        raise ValueError(f"la taille doit être une puissance de deux, au moins 32 : {taille}")
    pente, h = releve(classe_, taille)
    pente = pente - pente.mean((0, 1))
    pente = pente * 0.92 / np.percentile(np.hypot(*np.moveaxis(pente, -1, 0)), 99.7)
    pente = pente / np.maximum(1, np.hypot(*np.moveaxis(pente, -1, 0)) / 0.99)[..., None]
    h = h - h.mean()
    h = np.clip(h / np.percentile(np.abs(h), 99.5), -1, 1)
    x = np.dstack([pente - pente.mean((0, 1)), h - h.mean()])
    return np.round(np.clip(x * 0.5 + 0.5, 0, 1) * 255).astype(np.uint8)


def reglages() -> dict:
    """Ce que la matière du moteur doit savoir : échelle, distances du fondu et forces de chaque image."""
    return dict(cote_cm=COTE_CM, distance_cm=list(DISTANCE_CM),
                classes={c: dict(normale=f.normale, rugosite=f.rugosite, couleur=f.couleur) for c, f in FORCES.items()})


def nom_image(classe_: str) -> str:
    return f"T_Detail_{classe_}.png"


def ecrit(dossier: Path, taille=TAILLE) -> list[Path]:
    """Écrit les quatre images."""
    import cv2
    r = []
    for c in CLASSES:
        f = Path(dossier) / nom_image(c)
        if not cv2.imwrite(str(f), image(c, taille)[..., ::-1]):
            raise OSError(f"écriture impossible : {f}")
        r.append(f)
    return r
