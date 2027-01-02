"""Du rendu à l'icône : cadrage à 86 %, micro-contraste, ombre douce, couleur étalée sous le bord."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter

COTE, PART = 512, 0.86
OMBRE = dict(flou=6.0, chute=4.0, force=0.42)  # demandé par les interfaces, mesuré à 512 px


def lit(chemin):
    """Image 8 ou 16 bits en flottants, alpha droit."""
    import cv2
    a = cv2.imread(str(chemin), cv2.IMREAD_UNCHANGED)
    if a is None or a.ndim != 3 or a.shape[2] != 4:
        raise ValueError(f"Il faut une image à quatre canaux : {chemin}")
    return a[..., [2, 1, 0, 3]].astype(np.float32) / (65535 if a.dtype == np.uint16 else 255)


def ecrit(chemin, a):
    from PIL import Image
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(chemin, optimize=True)


def _flou(a, s):
    return gaussian_filter(a, (s, s, 0) if a.ndim == 3 else s, mode="nearest")


def etale(rgb, alpha, seuil=0.02):
    """Prolonge la couleur du bord sous les pixels transparents : aucun liseré quand l'icône est réduite ou agrandie."""
    vide = alpha < seuil
    if not vide.any() or vide.all():
        return rgb
    i = distance_transform_edt(vide, return_distances=False, return_indices=True)
    r = rgb[tuple(i)]
    m = vide[..., None].astype(np.float32)
    return r * m + rgb * (1 - m)


HALO = ((1.6, 0.55), (5.0, 0.50), (14.0, 0.46), (30.0, 0.26))  # rayon à 512 px, part de lumière


def halo(e, cote=COTE):
    """Lumière répandue autour de ce qui brille. `e` : passe d'émission linéaire, déjà au cadre de l'icône."""
    f = e.max(-1, keepdims=True)
    # la teinte vient de l'émission, la force est bornée : une grande surface ne noie pas l'objet
    t = e / np.maximum(f, 1e-4) * np.minimum(f, 1.6)
    q = cote / 512
    return sum(_flou(t, r * q) * k for r, k in HALO)


def icone(rendu, cote=COTE, part=PART, contraste=1.0, ombre=True, lueur=None):
    """`rendu` : tableau RGBA à alpha droit ; `lueur` : passe d'émission du même cadre. Renvoie l'icône finale, en flottants."""
    import cv2
    a = np.clip(rendu[..., 3], 0, 1)
    ys, xs = np.where(a > 0.35)
    if not len(ys):
        raise ValueError("Image vide")
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    k = cote * part / max(x1 - x0, y1 - y0)
    pre = np.dstack([rendu[..., :3] * a[..., None], a])
    # réduction par surface puis placement au centre
    M = np.array([[k, 0, cote / 2 - k * (x0 + x1) / 2], [0, k, cote / 2 - k * (y0 + y1) / 2]], np.float32)
    s = max(1, int(np.ceil(2 / k)))
    g = cv2.warpAffine(pre, M * s + np.array([[0, 0, (s - 1) / 2]] * 2, np.float32), (cote * s, cote * s), flags=cv2.INTER_CUBIC)
    r = cv2.resize(g, (cote, cote), interpolation=cv2.INTER_AREA) if s > 1 else g
    al = np.clip(r[..., 3], 0, 1)
    c = np.clip(r[..., :3] / np.maximum(al, 1e-4)[..., None], 0, 1)
    c = etale(c, al)
    q = cote / 256
    for sig, f in ((6.0 * q, 0.26), (0.9 * q, 0.42)):  # relief lisible en petit
        base = _flou(c * al[..., None], sig) / np.maximum(_flou(al, sig), 1e-3)[..., None]
        c = np.clip(c + (c - base) * f * contraste, 0, 1)
    l = (c @ np.array((0.3, 0.59, 0.11), np.float32))[..., None]
    c = np.clip(l + (c - l) * 1.06, 0, 1)
    eclat = None
    if lueur is not None and lueur.max() > 0.05:
        e = cv2.warpAffine(lueur.astype(np.float32), M * s + np.array([[0, 0, (s - 1) / 2]] * 2, np.float32), (cote * s, cote * s), flags=cv2.INTER_LINEAR)
        e = np.maximum(cv2.resize(e, (cote, cote), interpolation=cv2.INTER_AREA) if s > 1 else e, 0)
        h = 1 - np.exp(-halo(e, cote) * 1.15)
        eclat = np.clip(h, 0, 1) ** (1 / 1.9)
        c = 1 - (1 - c) * (1 - eclat * 0.72)
    if ombre:
        e = cote / 512
        o = np.roll(gaussian_filter(al, OMBRE["flou"] * e), int(round(OMBRE["chute"] * e)), 0)
        o[: int(round(OMBRE["chute"] * e))] = 0
        o = np.clip(o * OMBRE["force"], 0, 1) * (1 - al)
        t = al + o
        c = c * (al / np.maximum(t, 1e-4))[..., None]
        c = np.where((t > 0.004)[..., None], c, 0)
        al = t
    if eclat is not None:                       # hors de l'objet, la lumière porte sa propre transparence, tenue près de la source
        b = np.clip(eclat.max(-1) * 0.62 - 0.05, 0, 1) * (1 - al)
        t = al + b
        teinte = eclat / np.maximum(eclat.max(-1, keepdims=True), 1e-4)
        c = np.where((t > 0.004)[..., None], (c * al[..., None] + teinte * b[..., None]) / np.maximum(t, 1e-4)[..., None], c)
        al = t
    return np.dstack([c, al])


def pose_sur(ic, fond):
    """Icône posée sur une couleur unie, en flottants sRGB."""
    return ic[..., :3] * ic[..., 3:] + np.asarray(fond, np.float32) * (1 - ic[..., 3:])


# ---- lisibilité ---------------------------------------------------------------------------------------------
_LMS = np.array([[17.8824, 43.5161, 4.11935], [3.45565, 27.1554, 3.86714], [0.0299566, 0.184309, 1.46709]])
_VUE = {
    "protan": np.array([[0, 2.02344, -2.52581], [0, 1, 0], [0, 0, 1]]),
    "deutan": np.array([[1, 0, 0], [0.494207, 0, 1.24827], [0, 0, 1]]),
    "tritan": np.array([[1, 0, 0], [0, 1, 0], [-0.395913, 0.801109, 0]]),
    "gris": None,
}


def daltonien(rgb, genre):
    """Simulation d'une vision des couleurs réduite (Viénot et Brettel)."""
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    if genre == "gris":
        r = np.repeat((lin @ np.array((0.2126, 0.7152, 0.0722)))[..., None], 3, -1)
    else:
        r = lin @ (np.linalg.inv(_LMS) @ _VUE[genre] @ _LMS).T
    r = np.clip(r, 0, 1)
    return np.where(r <= 0.0031308, r * 12.92, 1.055 * r ** (1 / 2.4) - 0.055)


def reduit(ic, taille):
    """Réduction comme à l'écran, alpha prémultiplié."""
    import cv2
    p = np.dstack([ic[..., :3] * ic[..., 3:], ic[..., 3]]).astype(np.float32)
    r = cv2.resize(p, (taille, taille), interpolation=cv2.INTER_AREA)
    return np.dstack([np.clip(r[..., :3] / np.maximum(r[..., 3:], 1e-4), 0, 1), r[..., 3]])


def ressemblance(a, b, taille=30, fond=(0.105, 0.125, 0.150), genre=None):
    """Écart moyen entre deux icônes vues en petit : 0 si on ne peut pas les distinguer."""
    x, y = (pose_sur(reduit(i, taille), fond) for i in (a, b))
    if genre:
        x, y = daltonien(x, genre), daltonien(y, genre)
    return float(np.sqrt(((x - y) ** 2).sum(-1)).mean())
