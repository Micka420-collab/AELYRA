"""Montage d'une bête : des recettes de pièces, leur place sur les os, et ce qui fait de l'ombre à chacune.

Une recette dit tout d'une pièce : sa forme, la finesse de la sculpture, son budget de triangles, ses coutures, son
détail au pixel et sa matière. `Montage` la réalise une seule fois, puis la pose autant de fois qu'il faut : huit pattes
partagent les pixels d'une seule.
"""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace

import numpy as np

from personnages.maillage import Maillage, fusionne, unitaire
from personnages.pieces import Miroir

from . import reserve
from . import sculpture as S
from .depliage import sculpte


@dataclass(frozen=True)
class Recette:
    forme: Callable                        # points -> distance approchée
    bas: tuple
    haut: tuple
    pas: float                             # finesse de la sculpture, en centimètres
    triangles: int
    regions: Callable                      # (centres, normales) -> numéro de morceau
    matiere: str
    detail: Callable | None = None         # (P, N, att) -> (hauteur, masques)
    densite: float = 1.0
    finesses: dict = field(default_factory=dict)
    fente: Callable | None = None          # où les coutures ont le droit de passer
    projections: dict = field(default_factory=dict)   # région -> plan connu d'avance
    ote: tuple = ()                        # régions toujours cachées, retirées du modèle
    miettes: int = 6                       # plus petit morceau gardé à part, en triangles
    cage: Callable | None = None           # forme plus simple qui porte les triangles, quand le reste tient au pixel


def region_membre(rotule, joint=None, creux=0.0, axe=None, grand=1.0):
    """Coupe d'un segment de patte : 1 la rotule, 2 le fond de l'emboîture, 0 l'enveloppe. Avec `axe`, deux joues : 0 et 3."""
    def f(c, n):
        r = np.zeros(len(c), int)
        if axe is not None:
            r[axe.situe(c / grand)[1] < 0] = 3
        r[c[:, 0] < 0.30 * rotule] = 1
        if joint is not None:
            v = c - joint
            l = np.linalg.norm(v, axis=1)
            r[(l < creux * 1.45) & ((v * n).sum(1) < -0.25 * l)] = 2
        return r
    return f


def region_faces(axe, grand=1.0):
    """Lame ou pelle : une face de chaque côté, dos puis ventre."""
    return lambda c, n: (axe.situe(c / grand)[2] < 0).astype(int)


def sous_le_ventre(v):
    """Coût d'une couture : faible sous le membre, là où l'œil ne va pas."""
    return 1.0 + 3.0 * (v[:, 2] > -0.5)


def bouge(m: Maillage, r, o) -> Maillage:
    r = np.asarray(r, float)
    return Maillage(m.v @ r.T + o, m.t if np.linalg.det(r) > 0 else m.t[:, ::-1])


REFLET = np.diag([1.0, -1.0, 1.0])
_EN_COURS = {}


def _realise(nom):
    try:
        _EN_COURS["montage"]._piece(nom)
    except Exception as e:
        raise RuntimeError(f"pièce {nom} : {e}") from e
    return nom


class Montage:
    """Pièces d'une bête sur son squelette. `sq` expose noms, [nom], rotation(nom) et matrice(nom)."""

    def __init__(self, nom, sq, recettes: dict[str, Recette], dossier=None):
        self.nom, self.sq, self.recettes = nom, sq, recettes
        self.dossier = reserve.DOSSIER if dossier is None else dossier
        self.sources, self.poses, self.scenes = {}, [], {}

    # ---- réalisation ------------------------------------------------------------------------------------
    def _piece(self, nom):
        r = self.recettes[nom]
        m = reserve.forme(nom, r.cage or r.forme, r.bas, r.haut, r.pas)
        return sculpte(nom, f"{self.nom}_{r.matiere}", m, r.triangles, r.regions, S.affine(r.forme, r.detail), cache_fente=r.fente,
                       finesses=r.finesses, projections=r.projections, ote=r.ote, miettes=r.miettes, reserve=self.dossier, jeu=self.nom, densite=r.densite)

    def realise(self, processus=4):
        """Sculpte et déplie toutes les pièces, à plusieurs ; ce qui n'a pas changé vient de la réserve."""
        import multiprocessing as mp
        _EN_COURS["montage"] = self
        try:
            if processus > 1:
                with ProcessPoolExecutor(processus, mp_context=mp.get_context("fork")) as ex:
                    list(ex.map(_realise, sorted(self.recettes, key=lambda k: -self.recettes[k].triangles)))
        finally:
            _EN_COURS.clear()
        self.sources = {n: self._piece(n) for n in self.recettes}
        return self

    # ---- place des pièces -----------------------------------------------------------------------------------
    def pose(self, nom, os_, places=None, piece=None):
        """Pose une pièce sur un os, ou sur plusieurs. `places` : (rotation, origine) dans le monde ; à défaut, celles des os."""
        q = self.sources[nom] if piece is None else piece
        os_ = [os_] if isinstance(os_, str) else list(os_)
        q.poses = [(self.sq.rotation(o), self.sq[o]) for o in os_] if places is None else list(places)
        q.poids_poses = [{o: 1.0} for o in (os_ if len(os_) == len(q.poses) else os_ * len(q.poses))]
        self.poses.append(q)
        return q

    def fixe(self, nom, os_):
        """Pièce sculptée directement à sa place dans le monde."""
        return self.pose(nom, os_, [(np.eye(3), np.zeros(3))])

    def paire(self, nom, gabarits):
        """Pièce dessinée pour la gauche et son reflet à droite : `gabarits` contient {} à la place de g ou d."""
        gabarits = [gabarits] if isinstance(gabarits, str) else gabarits
        self.pose(nom, [o.format("g") for o in gabarits])
        self.pose(nom, [o.format("d") for o in gabarits], piece=Miroir(f"{nom}_droite", self.sources[nom], (0, 0, 0), (0, 1, 0)))

    # ---- ombres -------------------------------------------------------------------------------------------------
    def _haute(self, nom):
        m = self.sources[nom].haute
        return Maillage(m.v, m.t)

    def ensemble(self, noms) -> Maillage:
        """Toutes les poses des pièces nommées, dans le monde, au repos."""
        r = []
        for q in self.poses:
            s = q.source if isinstance(q, Miroir) else q
            if s.nom in noms:
                m = self._haute(s.nom)
                if q is not s:
                    m = bouge(m, REFLET, np.zeros(3))
                r += [bouge(m, *k) for k in q.poses]
        return fusionne(r)

    def ombre_monde(self, cle, noms, recoivent):
        """Une scène au repos dans le monde, pour les pièces qui n'y bougent pas."""
        m = self.ensemble(noms)
        self.scenes[cle] = (m.v, m.t)
        for n in recoivent:
            self.sources[n].scene = cle

    def ombre_locale(self, nom, place=None, voisins=(), monde=None):
        """Scène dans le repère de la pièce : elle-même, ses voisines (nom, os) et au besoin une scène du monde.

        `place` : os qui porte la pièce, ou matrice 4x4 de sa pose.
        """
        m4 = self.sq.matrice(place) if isinstance(place, str) else np.eye(4) if place is None else place
        inv = np.linalg.inv(m4)
        l = [self._haute(nom)]
        for n, o in voisins:
            g = inv @ self.sq.matrice(o)
            l.append(bouge(self._haute(n), g[:3, :3], g[:3, 3]))
        if monde is not None:
            l.append(bouge(Maillage(*self.scenes[monde]), inv[:3, :3], inv[:3, 3]))
        m = fusionne(l)
        self.scenes[nom] = (m.v, m.t)
        self.sources[nom].scene = nom

    def ombre_au_sol(self, nom, hauteur=0.0, cote=6.0):
        """Un passager est cuit debout sur un petit sol plat."""
        c = cote
        sol = Maillage(np.array([(-c, -c, hauteur), (c, -c, hauteur), (c, c, hauteur), (-c, c, hauteur)], float), np.array([(0, 1, 2), (0, 2, 3)]))
        m = fusionne([self._haute(nom), sol])
        self.scenes[nom] = (m.v, m.t)
        self.sources[nom].scene = nom

    # ---- textures et maillage ---------------------------------------------------------------------------------------
    def verifie(self):
        """Toute pièce réalisée est posée, et toute pièce posée a sa scène d'ombre."""
        posees = {(q.source if isinstance(q, Miroir) else q).nom for q in self.poses}
        if posees != set(self.sources):
            raise ValueError(f"pièces jamais posées : {sorted(set(self.sources) - posees)}")
        sans = [n for n, p in self.sources.items() if getattr(p, "scene", None) not in self.scenes]
        if sans:
            raise ValueError(f"pièces sans scène d'ombre : {sans}")
        return self

    def range(self, marge=1.5, cache=None):
        from personnages.cuisson import range_ilots
        self.jeu = range_ilots(self.nom, list(self.sources.values()), marge=marge, cache=cache)
        return self.jeu

    def assemble(self):
        from personnages.assemblage import assemble
        a = assemble(self.poses, [self.jeu], self.sq.noms, sans_micro={p.nom for p in self.poses})
        # les passagers sont posés à des tailles différentes : leurs normales reprennent leur longueur
        return replace(a, n=unitaire(a.n))
