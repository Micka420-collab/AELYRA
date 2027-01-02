"""Rejoue en Python les petits textes de matière que nous écrivons pour Unreal, avec des tableaux à la place des pixels.

Assez pour nos formules, pas plus : une affectation par ligne, puis `return`. Un nombre est un tableau (…, 1), une couleur
un tableau (…, 3).
"""
import re

import numpy as np


def _float3(*x):
    x = np.broadcast_arrays(*(np.asarray(v, float) for v in x))
    return np.concatenate(x, -1) if x[0].ndim else np.array(x)


FONCTIONS = dict(
    float3=_float3, dot=lambda a, b: (a * b).sum(-1, keepdims=True), saturate=lambda x: np.clip(x, 0, 1), cos=np.cos, max=np.maximum,
    lerp=lambda a, b, t: a + (b - a) * t, normalize=lambda x: x / np.linalg.norm(x, axis=-1, keepdims=True))
CANAUX = dict(r=0, g=1, b=2, x=0, y=1, z=2)


def joue(texte, **entrees):
    v = dict(FONCTIONS, **{k: np.asarray(x, float) for k, x in entrees.items()})
    for l in texte.splitlines():
        l = re.sub(r"\b([A-Za-z_]\w*)\.([rgbxyz])\b", lambda m: f"{m[1]}[..., {CANAUX[m[2]]}:{CANAUX[m[2]] + 1}]", l.strip().rstrip(";"))
        l = re.sub(r"^float[34]? (?=\w+ =)", "", l)
        exec(re.sub(r"^return ", "sortie = ", l), {"__builtins__": {}}, v)
    return v["sortie"]


def rend(materiau, reglages, images, bord=0.0, qualite="Default") -> dict:
    """Calcule les sorties d'un graphe du faux éditeur. `images` : nom du réglage -> (…, 4) ; `bord` : 0 de face, 1 en rasant."""
    faits = {}

    def valeur(n, sortie):
        x = noeud(n)
        if x.shape[-1] == 4:
            return x[..., :3] if sortie in ("", "RGB") else x if sortie == "RGBA" else x[..., ["RGBA".index(sortie)]]
        return x

    def noeud(n):
        if n not in faits:
            faits[n] = _noeud(type(n).__name__.removeprefix("MaterialExpression"), n._p, {k: valeur(*v) for k, v in n.liens.items()})
        return faits[n]

    def _noeud(genre, p, l):
        nom = p.get("parameter_name")
        if genre == "TextureSampleParameter2D":
            return np.asarray(images[nom], float)
        if genre == "ScalarParameter":
            return np.array([reglages.get(nom, p["default_value"])], float)
        if genre == "VectorParameter":
            c = reglages.get(nom, p["default_value"])
            return np.array([c.r, c.g, c.b, c.a], float)
        if genre == "Constant":
            return np.array([p["r"]], float)
        if genre == "TextureCoordinate":
            return np.zeros(2)
        if genre == "Fresnel":
            return p["base_reflect_fraction"] + (1 - p["base_reflect_fraction"]) * np.array([bord], float) ** p["exponent"]
        if genre == "Multiply":
            return l["A"] * l["B"]
        if genre == "LinearInterpolate":
            a, b = l.get("A", p["const_a"]), l.get("B", p["const_b"])
            return a + (b - a) * l["Alpha"]
        if genre == "QualitySwitch":
            return l.get(qualite, l["Default"])
        return joue(p["code"], **l)
    return {k: valeur(*v) for k, v in materiau.sorties.items()}
