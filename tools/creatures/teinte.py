"""La livrée d'une bête : une seule formule, la même dans nos rendus et dans Unreal.

La peau est peinte une fois, dans ses couleurs de base. Un masque à trois canaux dit où se trouvent le flanc, le dessous
et la corne. Changer de livrée déplace chaque pixel de la paire de base vers la paire voulue, à sa propre clarté :

    v = (clarté(BC) - clarté(B0)) / (clarté(B1) - clarté(B0)), entre 0 et 1
    BC' = BC + masque * (mélange(T0, T1, v) - mélange(B0, B1, v))

L'usure, la rouille et les coulures restent donc à leur place, et la livrée de base redonne la peinture au bit près.
Toutes les couleurs sont linéaires, pas en sRGB. `HLSL` est le texte de la matière d'Unreal ; un essai le rejoue en Python
et compare les deux.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

CLARTE = np.array([0.2126, 0.7152, 0.0722])
ZONES = ("flanc", "dessous", "corne")                    # canaux R, V et B du masque
ECART = 1e-4                                             # deux couleurs de même clarté ne disent pas où l'on se trouve entre elles


@dataclass(frozen=True)
class Livree:
    """Trois paires de couleurs, chacune du plus sombre au plus clair. Changer de livrée ne change aucune règle."""
    nom: str
    flanc: tuple
    dessous: tuple
    corne: tuple

    def __post_init__(self):
        for z in ZONES:
            p = np.asarray(getattr(self, z), float)
            if p.shape != (2, 3) or not np.isfinite(p).all() or p.min() < 0 or p.max() > 1:
                raise ValueError(f"livrée {self.nom} : {z} doit donner deux couleurs linéaires entre 0 et 1")
            if (p[1] - p[0]) @ CLARTE <= ECART:
                raise ValueError(f"livrée {self.nom} : {z} doit aller du sombre au clair")

    def paires(self) -> np.ndarray:
        """(3 zones, 2 couleurs, 3 canaux)."""
        return np.array([getattr(self, z) for z in ZONES], float)

    def fiche(self) -> dict:
        return dict(nom=self.nom, **{z: [[round(float(c), 5) for c in x] for x in getattr(self, z)] for z in ZONES})


def teinte(bc, masques, base: Livree, tenue: Livree) -> np.ndarray:
    """Couleur linéaire (…, 3) d'une peau peinte dans la livrée `base`, vue dans la livrée `tenue`."""
    bc, m = np.asarray(bc, float), np.asarray(masques, float)
    l, r = bc @ CLARTE, bc.copy()
    for i, ((b0, b1), (t0, t1)) in enumerate(zip(base.paires(), tenue.paires())):
        a = b0 @ CLARTE
        v = np.clip((l - a) / max(b1 @ CLARTE - a, ECART), 0, 1)[..., None]
        r = r + m[..., i, None] * ((t0 + (t1 - t0) * v) - (b0 + (b1 - b0) * v))
    return np.maximum(r, 0)


def hlsl() -> str:
    """La même formule pour le noeud « Custom » d'Unreal. Entrées : C, M, puis B0, B1, T0 et T1 de chaque zone."""
    l = ["float3 Y = float3(0.2126, 0.7152, 0.0722);", "float3 r = C;", "float l = dot(C, Y);", "float a = 0;", "float v = 0;"]
    for z, k in zip(ZONES, "rgb"):
        n = z.capitalize()
        l += [f"a = dot({n}_B0, Y);", f"v = saturate((l - a) / max(dot({n}_B1, Y) - a, {ECART}));",
              f"r = r + M.{k} * (lerp({n}_T0, {n}_T1, v) - lerp({n}_B0, {n}_B1, v));"]
    return "\n".join(l + ["return max(r, 0);"])


ENTREES = tuple(f"{z.capitalize()}_{k}" for z in ZONES for k in ("B0", "B1", "T0", "T1"))
