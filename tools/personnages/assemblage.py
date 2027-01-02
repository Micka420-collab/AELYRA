"""Réunit les pièces légères en un seul maillage : sommets, normales, UV, matières et poids."""
from __future__ import annotations

from dataclasses import dataclass, fields, replace

import numpy as np

from . import details
from .cuisson import Jeu
from .maillage import fusionne, unitaire
from .pieces import Miroir
from .poids import limite


@dataclass
class Assemblage:
    v: np.ndarray
    n: np.ndarray
    uv: np.ndarray
    t: np.ndarray
    matiere: np.ndarray       # indice du jeu de textures, par triangle
    piece: np.ndarray         # indice dans `noms`, par triangle
    zone: np.ndarray          # par triangle : 0 face visible, 1 chant, 2 revers, 3 lèvre intérieure
    os: np.ndarray            # (n, 4) indices d'os
    w: np.ndarray             # (n, 4) poids
    noms: list[str]
    jeux: list[str]
    noms_os: list[str]
    uv2: np.ndarray | None = None        # (n, 2) seconde couche d'UV : carreaux du micro-relief, à l'échelle réelle
    couleur: np.ndarray | None = None    # (n, 4) micro-relief à lire et angle de l'îlot, voir details.py

    def __post_init__(self):
        """Un modèle enregistré avant le micro-relief s'ouvre encore : ses sommets sont blancs, donc sans détail."""
        n = len(self.v)
        if self.uv2 is None:
            self.uv2 = np.zeros((n, 2))
        if self.couleur is None:
            self.couleur = np.tile(details.SANS, (n, 1))
        if self.uv2.shape != (n, 2) or self.couleur.shape != (n, 4):
            raise ValueError(f"micro-relief : {self.uv2.shape} et {self.couleur.shape} pour {n} sommets")

    def garde(self, triangles: np.ndarray) -> "Assemblage":
        """Sous-ensemble de triangles, sommets inutiles retirés."""
        return self.avec(self.t[triangles], self.matiere[triangles], self.piece[triangles], self.zone[triangles])

    def avec(self, t, matiere, piece, zone) -> "Assemblage":
        """Mêmes sommets, autres triangles : normales, UV, couleurs et poids sont repris tels quels."""
        u, inv = np.unique(t, return_inverse=True)
        return replace(self, v=self.v[u], n=self.n[u], uv=self.uv[u], t=inv.reshape(-1, 3), matiere=matiere, piece=piece, zone=zone,
                       os=self.os[u], w=self.w[u], uv2=self.uv2[u], couleur=self.couleur[u])

    def enregistre(self, chemin):
        np.savez(chemin, **{f.name: np.asarray(getattr(self, f.name)) for f in fields(self)})

    @classmethod
    def ouvre(cls, chemin) -> "Assemblage":
        z = np.load(chemin)
        listes = ("noms", "jeux", "noms_os")
        return cls(**{f.name: [str(x) for x in z[f.name]] if f.name in listes else z[f.name] for f in fields(cls) if f.name in z or f.default is not None})

    def sans(self, *prefixes) -> "Assemblage":
        exclus = [i for i, n in enumerate(self.noms) if n.startswith(prefixes)]
        return self.garde(~np.isin(self.piece, exclus))


def assemble(pieces, jeux: list[Jeu], noms_os: list[str], sans_micro=()) -> Assemblage:
    """`sans_micro` : noms des pièces sans micro-relief, comme celles d'un monstre. Leurs sommets restent blancs.

    Toute autre pièce doit avoir une matière classée dans details.py, même dans le même appel.
    """
    place = {x.piece.nom: (k, x) for k, j in enumerate(jeux) for x in j.tranches}
    r = {k: [] for k in ("v", "n", "uv", "t", "matiere", "piece", "zone", "os", "w", "uv2", "couleur")}
    dec = 0
    for ip, p in enumerate(pieces):
        source = p.source if isinstance(p, Miroir) else p
        k, x = place[source.nom]
        l = p.applique(x.leger) if isinstance(p, Miroir) else x.leger
        zone = l.zone[l.t[:, 0]]
        if hasattr(source, "epaisseur"):
            zone = np.where((zone == 1) & (l.param[l.t][..., 1].min(1) > source.epaisseur * 0.999), 3, zone)
        uv2, couleur = (np.zeros((len(l.v), 2)), np.tile(details.SANS, (len(l.v), 1))) if p.nom in sans_micro else details.pose(l.plan, l.ilot, x.affines, source.matiere)
        poses = getattr(p, "poses", None) or [(np.eye(3), np.zeros(3))]
        for ipose, (rot, o) in enumerate(poses):
            v, n = l.v @ rot.T + o, unitaire(l.n @ rot.T)
            if hasattr(p, "poids_poses"):
                w = {a: np.full(len(v), b) for a, b in p.poids_poses[ipose].items()}
            elif p.os is not None:
                w = p.os(v)
            else:
                w = {a: b[p.indice_bas] for a, b in p.poids_bas.items()}
            i, w = limite(w, len(v), noms_os)
            r["v"].append(v); r["n"].append(n); r["uv"].append(x.uv); r["t"].append(l.t + dec)
            r["matiere"].append(np.full(len(l.t), k)); r["piece"].append(np.full(len(l.t), ip)); r["zone"].append(zone)
            r["os"].append(i); r["w"].append(w); r["uv2"].append(uv2); r["couleur"].append(couleur)
            dec += len(v)
    c = {k: np.concatenate(v) for k, v in r.items()}
    return Assemblage(**c, noms=[p.nom for p in pieces], jeux=[j.nom for j in jeux], noms_os=list(noms_os))


def scenes_occlusion(pieces, optionnelles=(), pas=0.35):
    """Le corps ne doit pas porter l'ombre de l'arme, qui bouge, ni celle des pièces en option."""
    arme = [p for p in pieces if getattr(p, "scene", "tout") == "arme"]
    main = [p for p in pieces if p.nom == "main_r"]
    corps = [p for p in pieces if p not in arme]
    f = lambda q: (lambda m: (m.v, m.t))(fusionne([p.dense(pas) for p in q]))
    r = {"tout": f(corps), "arme": f(arme + main)}
    if optionnelles:
        r["option"] = f(corps + list(optionnelles))
    # maillon, boucle : une pièce posée plusieurs fois est cuite seule, dans son propre repère
    for p in [*pieces, *optionnelles]:
        if hasattr(p, "poses"):
            r[p.scene] = (p.haute.v, p.haute.t)
    return r
