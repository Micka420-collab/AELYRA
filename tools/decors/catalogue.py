"""Le registre des objets : ce qu'ils sont, à quoi ils servent, ce qui les rend propres à Oréa."""
from __future__ import annotations

import hashlib
import importlib
import pkgutil
from dataclasses import dataclass, field

import numpy as np

from .formes import Maille

OBJETS: dict = {}


@dataclass
class Produit:
    """Un objet fini : sa forme, ses volumes de collision, ses lumières et ses points d'attache."""
    m: Maille
    corps: list = field(default_factory=list)
    feux: list = field(default_factory=list)
    prises: dict = field(default_factory=dict)
    pendu: bool = False
    humide: float | None = None      # remplace l'humidité de la fiche pour cette variante


@dataclass(frozen=True)
class Fiche:
    cle: str
    nom: str
    famille: str
    fonction: str
    traits: tuple                # trois traits propres à Aelyra
    pistes: tuple                # deux idées essayées sur le papier, la première gardée
    variantes: tuple
    budget: int                  # triangles du premier niveau, au plus
    fabrique: object
    humide: float = 0.0
    recit: str = ""              # passage de l'histoire qui l'explique, s'il y en a un
    zones: tuple = ("orea_quay",)

    def graine(self, v: str) -> int:
        return int.from_bytes(hashlib.sha256(f"{self.cle}/{v}".encode()).digest()[:4], "little")

    def modele(self, v: str) -> str:
        """Nom de fichier : SM_Decor_Cle ou SM_Decor_Cle_Variante."""
        c = lambda x: "".join(p[:1].upper() + p[1:] for p in x.split("_"))
        return f"SM_Decor_{c(self.cle)}" + ("" if len(self.variantes) == 1 else f"_{c(v)}")


def objet(cle, nom, famille, fonction, traits, pistes, variantes=("a",), budget=2000, humide=0.0, recit="", zones=("orea_quay",)):
    def pose(f):
        if cle in OBJETS:
            raise ValueError(f"objet déjà décrit : {cle}")
        OBJETS[cle] = Fiche(cle, nom, famille, fonction, tuple(traits), tuple(pistes), tuple(variantes), budget, f, humide, recit, zones)
        return f
    return pose


def charge() -> dict:
    """Lit tous les ateliers du dossier `objets`, toujours dans le même ordre."""
    from . import objets
    for a in sorted(m.name for m in pkgutil.iter_modules(objets.__path__)):
        importlib.import_module(f".objets.{a}", __package__)
    return OBJETS


_PLANCHES = None


def fabrique(cle, v=None, cuit=True, rayons=72, fin=False) -> Produit:
    """Construit un objet. Même clé, même variante : même maillage, au bit près. `fin` : étoffes à pleine finesse."""
    from .assainit import assainit
    from .cuisson import cuit as cuisson
    from .matieres import planches
    from .ornements import Orneur
    from .usages import clous
    global _PLANCHES
    _PLANCHES = _PLANCHES or planches()
    f = charge()[cle]
    v = v or f.variantes[0]
    if v not in f.variantes:
        raise KeyError(f"{cle} n'a pas de variante {v}")
    g = f.graine(v)
    p = f.fabrique(Orneur(_PLANCHES, g, fin), v)
    p.m = clous(assainit(p.m), g % 9973)
    if cuit:
        p.m = cuisson(p.m, f.humide if p.humide is None else p.humide, None if p.pendu else 0.0, rayons, graine=g % 1000)
    return p


# ---------------------------------------------------------------------------------------- volumes de collision

def c_boite(x, y, z, lx, ly, h, cap=0.0):
    """Pavé posé en (x, y, z), `cap` en degrés."""
    a = np.radians(cap)
    p = np.array([(i, j) for i in (-lx / 2, lx / 2) for j in (-ly / 2, ly / 2)]) @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    return np.array([(x + i, y + j, k) for i, j in p for k in (z, z + h)])


def c_cylindre(x, y, z, r, h, r2=None, n=8):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False) + np.pi / n
    r2 = r if r2 is None else r2
    return np.concatenate([np.column_stack([x + q * np.cos(a), y + q * np.sin(a), np.full(n, k)]) for q, k in ((r, z), (r2, z + h))])


def c_barre(a, b, r):
    """Barre inclinée : un pavé autour de l'axe a-b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = (b - a) / np.linalg.norm(b - a)
    u = np.cross(t, [0, 0, 1.0] if abs(t[2]) < 0.9 else [1.0, 0, 0])
    u /= np.linalg.norm(u)
    w = np.cross(t, u)
    return np.array([o + i * r * u + j * r * w for o in (a, b) for i in (-1, 1) for j in (-1, 1)])
