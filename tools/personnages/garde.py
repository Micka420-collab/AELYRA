"""Le garde de cendre : assemble toutes ses pièces, avec leurs os."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import garde_armure as armure
from . import garde_etoffes as etoffes
from . import garde_objets as objets
from . import poids
from .attaches import Boucles
from .base_humaine import BaseHumaine
from .garde_casque import casque
from .garde_corps import CorpsGarde, botte, echarpe, sangles_botte, semelle
from .maillage import fusionne
from .pieces import Miroir, Piece
from .rayons import Tireur
from .squelette import Squelette


JEUX = ("corps", "armure", "casque")


@dataclass
class Garde:
    sq: Squelette
    corps: CorpsGarde
    pieces: list[Piece] = field(default_factory=list)
    capitaine: list[Piece] = field(default_factory=list)

    def toutes(self):
        return self.pieces + self.capitaine

    def a_cuire(self, jeu):
        """Pièces d'un jeu de textures ; les copies en miroir n'ont pas de pixels à elles."""
        return [p for p in self.toutes() if p.jeu == jeu and not isinstance(p, Miroir)]


def construit(dossier_cc0, squelette_json, cache: Path | None = None) -> Garde:
    base = BaseHumaine(dossier_cc0)
    sq = Squelette(squelette_json)
    g = CorpsGarde(base, sq)
    peau = poids.Peau(g.c)
    cst = poids.constant
    cuirasse = cst(**poids.CUIRASSE)

    def moyen(p, points):
        """Même mélange d'os pour toute la pièce, pris sur la peau sous elle."""
        w = {k: float(x.mean()) for k, x in peau.pres_de(points).items() if x.mean() > 0.02}
        p.os = cst(**w)
        return p

    def os(p, f):
        p.os = f
        return p

    r = []
    # corps : les poids viennent des sommets d'origine
    tete, bras, md, mg = g.tete(), g.bras_droit(), g.main_droite(), g.main_gauche()
    gam = g.gambison()[0]
    pan_ = g.pantalon(None if cache is None else cache / "pantalon.npz")
    for p in (tete, bras, mg, gam, pan_):
        p.os = None
    md.os = cst(hand_r=1.0)
    r += [tete, bras, md, mg, gam, pan_]
    boucles, bo = Boucles(), botte(sq)
    for b in [bo, semelle(sq)] + sangles_botte(sq, bo.dense(), boucles):
        r += [os(b, peau.pres_de), os(Miroir(b.nom[:-1] + "r", b, (0, 0, 0), (1, 0, 0)), peau.pres_de)]
    r += [os(p, lambda q: peau.pres_de(q, 40, 3.0)) for p in echarpe(sq)]
    jupe = [os(p, poids.pan) for p in etoffes.jupe()]
    r += jupe
    # armure
    pl, do, ce = armure.plastron(), armure.dossiere(), armure.ceinture()
    r += [os(pl, cuirasse), os(do, cuirasse), os(ce, cst(pelvis=0.75, spine_01=0.25)), os(objets.coeur(), cuirasse), os(objets.sangle_epaule(), cuirasse)]
    for p, (c, h) in zip(armure.Epauliere(sq).lames(), ((0.62, 0.38), (0.42, 0.58), (0.18, 0.82), (0.0, 1.0))):
        r.append(os(p, cst(**{k: v for k, v in (("clavicle_l", c), ("upperarm_l", h)) if v > 0})))
    for p in armure.tassettes(sq):
        # lame rigide, mais liée comme la jupe qu'elle couvre
        t = float(poids.pan(p.dense(1.0).v)["pelvis"].mean())
        r.append(os(p, cst(pelvis=t, thigh_l=1 - t)))
    for c in "lr":
        r.append(os(armure.genouillere(sq, c), cst(**{f"thigh_{c}": 0.45, f"calf_{c}": 0.55})))
    r += [os(armure.greve(sq), cst(calf_l=1.0)), os(armure.brassard(sq), cst(lowerarm_l=1.0)),
          os(armure.cubitiere(sq), cst(upperarm_l=0.5, lowerarm_l=0.5))]
    r.append(boucles)
    # tabard : tombe sur les jambes, la jupe et la ceinture
    genoux = [p.dense(0.7) for p in r if p.nom.startswith(("genouillere", "tassette_1", "tassette_2", "tassette_3"))]
    tab = etoffes.tabard(etoffes.champ_jupe((g.c.v, g.c.f), [(m.v, m.t) for m in genoux]))
    r += [os(p, poids.pan) for p in tab]
    # chaîne et accessoires
    ob = fusionne([gam.dense(), pl.dense(0.5), do.dense(0.5), ce.dense(0.5)] + [p.dense(0.6) for p in jupe])
    tireur = Tireur(ob.v, ob.t)
    chemin = objets.chemin_chaine(tireur)
    ch = objets.chaine(tireur, lambda o: {k: float(x[0]) for k, x in poids.baudrier(np.asarray(o)[None]).items()})
    r.append(ch)
    r += [os(p, cst(pelvis=1.0)) for p in objets.anneaux(chemin) + [objets.lanterne(sq), objets.lime(sq)]]
    for p in objets.cordages(sq):
        (u0, v0), (u1, v1) = p.contour.boite
        a = np.linspace(u0, u1, 24)[1:-1]
        moyen(p, p.surface.P(a, np.full(22, (v0 + v1) / 2)))
        r.append(p)
    bd = etoffes.bandelette(sq)
    r.append(os(bd, peau.pres_de))
    # tête
    cas = casque()
    tete_ = cst(head=1.0)
    r += [os(cas, tete_), os(etoffes.jugulaire(), tete_)] + [os(p, tete_) for p in objets.ligne_de_vie(cas.surface) + objets.yeux()]
    # arme : le jeu n'en accroche aucune, elle suit donc la main
    r += [os(p, cst(hand_r=1.0)) for p in objets.arme(g.prise)]
    sommet = cas.surface.P(np.array([0.0]), np.array([0.6]))[0]
    cap = [os(p, poids.ruban) for p in etoffes.rubans(sommet, cas.surface)]
    for p in r:
        if p.nom.startswith(("lame", "garde_arme", "fusee")):
            p.scene = "arme"
    for p in cap:
        p.scene = "option"
    return Garde(sq, g, r, cap)
