"""Le Crabe de quille en mouvement : attente, marche, course, touché, mort et ses deux attaques.

Il se déplace de côté comme un vrai crabe : le corps tourné vers la gauche, la grande pince ouvre la route. Sa mort est
celle d'une barque : il chavire, se retrouve enfin à l'endroit, et se balance sur sa quille jusqu'à l'arrêt.
"""
from __future__ import annotations

import math

import numpy as np

from personnages.maillage import unitaire

from . import arthropode as A
from . import crabe_coque as C
from . import crabe_membres as M
from . import sculpture as S
from .crabe import LONGS, PIEDS, ossature
from .chute import Solide, tombe
from .mouvement import Geste, Pantin, arc, assiette, coude, ecarte, enveloppe, instants, joue, pas, pendule, pose4, ressort, tour

PATTES = [f"{n}_{c}" for n in PIEDS for c in "dg"]
S_ = {"d": -1.0, "g": 1.0}
PINCE = {"d": 44.0, "g": 25.0}                                # du coude au point qui frappe
CORPS0 = np.array([0.0, 0.0, 24.0])
LIBRES = ("racine", "corps", "oeil_d", "oeil_g")               # les yeux rentrent dans leur écubier
BOUTS = {f"patte_{p}_03": np.array([M.L3, 0.0, 0.0]) for p in PATTES}


class Crabe(Pantin):
    """Traduit des réglages lisibles (corps, pieds, pinces, yeux...) en place de chaque os."""

    def __init__(self):
        super().__init__(ossature())
        sq = self.sq
        self.repos4 = {n: sq.matrice(n) for n in sq.noms}
        self.pied0 = {f"{n}_{c}": np.array([x, S_[c] * y, 0.0]) for n, ((x, y), _) in PIEDS.items() for c in "dg"}
        self.ongle0 = {f"{n}_{c}": inc for n, (_, inc) in PIEDS.items() for c in "dg"}
        self.cible0, self.cote0, self.long0 = {}, {}, {}
        for c in "dg":
            ep, co, r = sq[f"pince_{c}_bras"], sq[f"pince_{c}_avant"], sq.rotation(f"pince_{c}_avant")
            self.cible0[c] = co + r[:, 0] * PINCE[c]
            self.cote0[c] = co - 0.5 * (ep + self.cible0[c])
            self.long0[c] = float(np.linalg.norm(co - ep))
        self.manque = 0.0
        self.peau = {c: peau_pince(c) for c in "dg"}

    # ---- membres, dans le repère du modèle au repos -----------------------------------------------------------------
    def membre_patte(self, p, pied, ongle, plie=None, repli=0.0, leve=0.0):
        """La patte va à son pied ; repliée, elle suit ses propres angles (cap et pente de chaque os), levés de `leve` degrés."""
        h = self.sq[f"patte_{p}_01"]
        rot, pts, manque = A.plie(h, pied, LONGS, ongle)
        if repli > 0 or leve:
            a = A.angles_patte(rot)
            if repli > 0:
                a = a + repli * (np.asarray(plie, float) - a)
            rot, pts = A.patte(h, a + [0, leve, leve, leve], LONGS)
        else:
            self.manque = max(self.manque, manque)
        return [pose4(q, o) for q, o in zip(rot, pts)]

    def membre_rame(self, c, reglage):
        """Aviron : levée, balayage vers l'avant, flexion."""
        s, (leve, balaye, flexion) = S_[c], reglage
        n = f"patte_ar_{c}_01"
        r1 = self.sq.rotation(n)
        axe = np.cross(unitaire(np.array([r1[0, 0], r1[1, 0], 0.0])), [0, 0, 1.0])
        g = [pose4(tour((0, 0, 1), -s * balaye) @ tour(axe, leve) @ r1, self.sq[n])]
        for i, k in ((2, 0.6), (3, 0.4)):
            g.append(g[-1] @ self.locales[f"patte_ar_{c}_0{i}"] @ pose4(tour((0, 1, 0), k * flexion), (0, 0, 0)))
        return g

    def membre_pince(self, c, ecart, ecart_coude=(0, 0, 0), vrille=0.0):
        """La main va à sa cible, le coude s'écarte vers son côté : place du bras et de la paume."""
        ep = self.sq[f"pince_{c}_bras"]
        co, bout = coude(ep, self.cible0[c] + ecart, self.long0[c], PINCE[c], self.cote0[c] + ecart_coude)
        rb, ra = self.sq.rotation(f"pince_{c}_bras"), self.sq.rotation(f"pince_{c}_avant")
        x = unitaire(bout - co)
        return pose4(arc(rb[:, 0], co - ep) @ rb, ep), pose4(tour(x, S_[c] * vrille) @ arc(ra[:, 0], x) @ ra, co)

    def bas_pince(self, c, paume, ouvre) -> float:
        """Hauteur du point le plus bas de la pince, la paume étant posée là."""
        fixe, mobile = self.peau[c]
        lame = paume @ self.locales[f"pince_{c}_haut"] @ pose4(tour((0, 1, 0), -float(ouvre)), (0, 0, 0))
        return float(min((fixe @ paume[2]).min(), (mobile @ lame[2]).min()))

    # ---- une image -------------------------------------------------------------------------------------------------
    def image(self, r: dict) -> dict[str, np.ndarray]:
        """`r` : réglages de cette image. Tout ce qui manque reste au repos."""
        sq, mondes, tours = self.sq, {}, {}
        z = lambda n, k: np.asarray(r.get(n, np.zeros(k)), float)
        corps = r["matrice"] if "matrice" in r else pose4(assiette(*z("corps", 3)), CORPS0 + z("place", 3))
        mondes["corps"] = corps
        m = corps @ np.linalg.inv(self.repos4["corps"])        # du modèle au repos vers cette image
        im = np.linalg.inv(m)
        for p in PATTES:
            # l'appui est compté dans le monde ; `fige` le compte dans le repère du corps, quand la bête a quitté le sol
            f = r[f"fige_{p}"] if f"fige_{p}" in r and np.isfinite(r[f"fige_{p}"]).all() else (im @ np.append(r.get(f"pied_{p}", self.pied0[p]), 1.0))[:3]
            for i, g in enumerate(self.membre_patte(p, f, float(r.get(f"ongle_{p}", self.ongle0[p])), r.get(f"plie_{p}"), float(r.get(f"repli_{p}", 0.0)), float(r.get(f"leve_{p}", 0.0)))):
                mondes[f"patte_{p}_0{i + 1}"] = m @ g
        for c, s in S_.items():
            for i, g in enumerate(self.membre_rame(c, z(f"rame_{c}", 3))):
                mondes[f"patte_ar_{c}_0{i + 1}"] = m @ g
            bras, paume = self.membre_pince(c, z(f"pince_{c}", 3), z(f"coude_{c}", 3), float(r.get(f"vrille_{c}", 0.0)))
            mondes[f"pince_{c}_bras"], mondes[f"pince_{c}_avant"] = m @ bras, m @ paume
            tours[f"pince_{c}_haut"] = tour((0, 1, 0), -float(r.get(f"ouvre_{c}", 0.0)))
            # yeux : (vers la gauche, vers le haut, rentré dans l'écubier)
            lac, lev, rentre = z(f"oeil_{c}", 3)
            ro_ = sq.rotation(f"oeil_{c}")
            q = tour((0, 0, 1), lac) @ ro_ @ tour((0, 1, 0), -lev)
            mondes[f"oeil_{c}"] = m @ pose4(q, sq[f"oeil_{c}"] - q[:, 0] * rentre)
            lac, lev = z(f"antenne_{c}", 2)
            tours[f"antenne_{c}"] = tour((0, 0, 1), s * lac) @ tour((0, 1, 0), -lev)
            tours[f"mandibule_{c}"] = tour((0, 0, 1), s * float(r.get(f"mandibule_{c}", 0.0)))
        tours["tete"] = tour((0, 1, 0), float(r.get("tete", 0.0)))
        tours["abdomen"] = tour((0, 1, 0), float(r.get("abdomen", 0.0)))
        # l'anneau et son bout de cordage pendent au talon de quille
        a1, a2 = self.repos4["amarre_01"], self.repos4["amarre_02"]
        q1 = arc((0, 0, -1), r.get("anneau", (0, 0, -1)), 34) @ a1[:3, :3]
        q2 = arc((0, 0, -1), r.get("cordage", (0, 0, -1)), 60) @ a2[:3, :3]
        mondes["amarre_01"] = m @ pose4(q1, a1[:3, 3])
        mondes["amarre_02"] = m @ pose4(q2, a1[:3, 3] + q1 @ a1[:3, :3].T @ (a2[:3, 3] - a1[:3, 3]))
        return self.pose(tours, mondes)

    # ---- une animation ------------------------------------------------------------------------------------------------
    def geste(self, nom, t, reglages: dict, cadence, boucle=False, **kw) -> Geste:
        """`reglages` : une valeur par image pour chaque réglage. L'anneau et le cordage suivent tout seuls."""
        n = len(t)
        reglages = {k: np.broadcast_to(np.asarray(v, float), (n,) + np.shape(v)[1:]) if np.ndim(v) else np.full(n, float(v)) for k, v in reglages.items()}
        zero = np.zeros((n, 3))
        corps = reglages.get("matrice")
        if corps is None:
            corps = np.stack([pose4(assiette(*c), CORPS0 + p) for p, c in zip(reglages.get("place", zero), reglages.get("corps", zero))])
        for cle, os_, long, am in (("anneau", "amarre_01", 7.0, 0.30), ("cordage", "amarre_02", 15.0, 0.16)):
            if cle not in reglages:
                reglages[cle] = pendule(corps, self.sq[os_] - CORPS0, long, cadence, am, boucle)
        self.manque = 0.0
        poses = [self.image({k: v[i] for k, v in reglages.items()}) for i in range(n)]
        if self.manque > 0.05:
            raise ValueError(f"{nom} : une patte est trop courte de {self.manque:.1f} cm")
        return Geste(nom, poses, cadence, boucle, **kw)


# ---- petits mouvements de vie ----------------------------------------------------------------------------------------------
def _onde(t, periode, phase=0.0):
    return np.sin(2 * np.pi * (t / periode + phase))


def _coups(t, instants_, monte, tient, descend):
    """Bosses brèves : 0, puis 1, puis 0, une par instant."""
    r = np.zeros_like(t)
    for a in instants_:
        r = np.maximum(r, joue(t, (a, 0), (a + monte, 1, "freine"), (a + monte + tient, 1), (a + monte + tient + descend, 0)))
    return r


def attente(b: Crabe) -> Geste:
    """Il respire, surveille d'un oeil puis de l'autre, fait claquer sa petite pince et tâte le quai du bout d'une patte."""
    ca, duree = 30, 4.8
    t = instants(duree, ca, True)
    souffle = _onde(t, duree / 2)
    r = {
        "place": np.column_stack([0.5 * _onde(t, duree, 0.10), 0.7 * _onde(t, duree, 0.35), 0.55 * souffle - 0.2]),
        "corps": np.column_stack([0.7 * _onde(t, duree, 0.30), 0.8 * _onde(t, duree / 2, 0.06), 0.9 * _onde(t, duree, 0.05)]),
        "tete": 1.2 * _onde(t, duree / 2, 0.2), "abdomen": 2.2 * _onde(t, duree / 2, -0.1)}
    # grande pince : elle pèse, elle suit le souffle avec du retard, et s'entrouvre
    r["pince_d"] = ressort(np.column_stack([0.6 * souffle, 0.5 * _onde(t, duree, 0.2), 1.5 * _onde(t, duree / 2, -0.12)]), ca, 1.6, 0.7, True)
    r["ouvre_d"] = 3.0 + 3.0 * _onde(t, duree / 2, -0.2) + 7 * _coups(t, [3.35], 0.25, 0.10, 0.45)
    r["vrille_d"] = 2.0 * _onde(t, duree, 0.1)
    # petite pince : deux claquements doux, puis un troisième
    clac = _coups(t, [1.45], 0.16, 0.06, 0.07) + _coups(t, [1.80], 0.12, 0.03, 0.06) + 0.8 * _coups(t, [4.02], 0.16, 0.08, 0.07)
    r["ouvre_g"] = 2 + 24 * clac - 2 * _coups(t, [1.72, 2.0], 0.04, 0.03, 0.15)
    leve = _coups(t, [1.15], 0.35, 0.80, 0.55) + 0.7 * _coups(t, [3.75], 0.3, 0.4, 0.28)
    r["pince_g"] = ressort(np.column_stack([1.5 * leve, -1.0 * leve, 5.5 * leve + 0.5 * souffle]), ca, 2.6, 0.6, True)
    # yeux : par à-coups, chacun pour soi, avec un clin d'oeil rentré dans l'écubier
    g = joue(t, (0.0, 0), (0.55, 0), (0.67, 16, "freine"), (1.7, 16), (1.82, -10, "freine"), (2.9, -10), (3.02, 4, "freine"), (4.2, 4), (4.35, 0))
    d = joue(t, (0.0, 0), (0.95, 0), (1.05, -14, "freine"), (2.2, -14), (2.32, 18, "freine"), (3.4, 18), (3.55, 0, "freine"), (4.7, 0))
    clin = _coups(t, [2.62], 0.07, 0.06, 0.16)
    for c, x, k in (("g", g, 0.6), ("d", d, 1.0)):
        r[f"oeil_{c}"] = ressort(np.column_stack([x, 3 * _onde(t, duree, 0.3 if c == "g" else 0.6) + 5 * np.abs(x) / 16, np.zeros_like(t)]), ca, 6.5, 0.75, True)
        r[f"oeil_{c}"][:, 2] += 2.6 * k * clin
    # antennes : elles goûtent l'air
    for c, f, p in (("g", 0.0, [0.6, 2.4, 2.7]), ("d", 0.45, [1.3, 3.1, 4.0])):
        coup = _coups(t, p, 0.10, 0.05, 0.35)
        r[f"antenne_{c}"] = ressort(np.column_stack([6 * _onde(t, duree / 2, f) + 12 * coup, 5 * _onde(t, duree, f + 0.2) + 14 * coup]), ca, 3.2, 0.30, True)
        r[f"mandibule_{c}"] = ressort(5 * _coups(t, [0.2, 0.42, 0.64, 2.95, 3.17] if c == "g" else [0.31, 0.53, 0.75, 3.06, 3.28], 0.07, 0.02, 0.09), ca, 7, 0.7, True)
        r[f"rame_{c}"] = ressort(np.column_stack([3.0 * _onde(t, duree / 2, 0.25 * (c == "d")), 3.0 * _onde(t, duree, 0.3 + 0.2 * (c == "d")), 4.0 * _onde(t, duree / 2, 0.1 + 0.25 * (c == "d"))]), ca, 1.7, 0.4, True)
    # il tâte deux fois le quai
    tape = _coups(t, [2.35], 0.16, 0.02, 0.14) + 0.7 * _coups(t, [2.70], 0.13, 0.02, 0.13)
    r["pied_av_g"] = b.pied0["av_g"] + np.outer(tape, [2.0, 1.2, 5.0])
    ap = {f"patte_{p}_03": np.ones(len(t), bool) if p != "av_g" else tape < 1e-9 for p in PATTES}
    return b.geste("attente", t, r, ca, True, appuis=ap, note="claque deux fois de la petite pince, tâte le quai de la patte avant gauche")


# ---- déplacements -------------------------------------------------------------------------------------------------------------
# ordre des pas : deux trépieds alternés, l'avant de chaque côté un peu en avance sur l'arrière
PHASES = {"av_d": 0.00, "ma_g": 0.03, "mr_d": 0.07, "av_g": 0.50, "ma_d": 0.53, "mr_g": 0.57}


def _deplace(b: Crabe, nom, duree, vitesse, appui, leve, lacet, ecarte, bas, balance, ca=60) -> Geste:
    t = instants(duree, ca, True)
    q = t / duree
    longueur = vitesse * duree * appui
    cap = tour((0, 0, 1), lacet)
    r, ap = {}, {}
    for p, ph in PHASES.items():
        x, z, pose = pas(q - ph, appui, longueur, leve)
        f0 = cap @ (b.pied0[p] * [ecarte, ecarte, 1])
        # la hanche suit le corps ; le pas est centré un peu en arrière pour les pattes de tête, en avant pour les autres
        h = cap @ (b.sq[f"patte_{p}_01"] * [1, 1, 0])
        f0[0] -= 0.10 * longueur * np.sign(f0[0] - h[0])
        r[f"pied_{p}"] = np.column_stack([f0[0] + x, np.full_like(x, f0[1]), z])
        # l'ongle s'ouvre quand la patte s'étend, se redresse quand elle se ramasse
        d = np.hypot(r[f"pied_{p}"][:, 0] - h[0], r[f"pied_{p}"][:, 1] - h[1])
        d0 = np.linalg.norm((b.pied0[p] - b.sq[f"patte_{p}_01"])[:2])
        r[f"ongle_{p}"] = np.clip(b.ongle0[p] + 0.95 * (d - d0), -28, 58)
        ap[f"patte_{p}_03"] = pose
    deux = lambda ph, k=2: _onde(q, 1 / k, ph)
    creux = appui / 2                                            # le corps est au plus bas au milieu de l'appui
    haut = -np.cos(4 * np.pi * (q - creux))
    r["place"] = np.column_stack([0.6 * balance * deux(0.1), 0.5 * balance * _onde(q, 1, 0.1), balance * haut - bas])
    r["corps"] = np.column_stack([1.6 * balance * _onde(q, 1, 0.20), 1.0 * balance * deux(0.05), lacet + 1.8 * balance * _onde(q, 1, 0.0)])
    r["abdomen"] = ressort(2.5 * balance * deux(0.0), ca, 5, 0.5, True)
    r["tete"] = 1.0 * balance * deux(0.3)
    return t, q, r, ap, longueur


def marche(b: Crabe) -> Geste:
    ca, v = 60, 90.0
    t, q, r, ap, long = _deplace(b, "marche", 0.6, v, 0.62, 8.0, 52.0, 0.97, 0.6, 0.9)
    r["pince_d"] = ressort(np.column_stack([1.0 * _onde(q, 0.5, 0.2), 0.8 * _onde(q, 1, 0.1), 1.6 * _onde(q, 0.5, 0.0) + 3.0]), ca, 3.0, 0.45, True)
    r["pince_g"] = ressort(np.column_stack([0.6 * _onde(q, 0.5, 0.1), 0.5 * _onde(q, 1, 0.3), 1.0 * _onde(q, 0.5, 0.05) + 2.0]), ca, 4.0, 0.45, True)
    r["ouvre_d"], r["ouvre_g"] = 5 + 2 * _onde(q, 0.5, 0.3), 4 + 3 * _onde(q, 1, 0.3)
    for c, f in (("d", 0.0), ("g", 0.5)):
        # les avirons nagent dans l'air
        r[f"rame_{c}"] = ressort(np.column_stack([7 * _onde(q, 1, f), 12 * _onde(q, 1, f + 0.25), 9 * _onde(q, 1, f + 0.1)]), ca, 3.2, 0.5, True)
        r[f"antenne_{c}"] = ressort(np.column_stack([7 * _onde(q, 1, f), 6 * _onde(q, 0.5, f) + 3]), ca, 4.0, 0.30, True)
        r[f"mandibule_{c}"] = 3 * _onde(q, 0.5, f)
        r[f"oeil_{c}"] = np.column_stack([np.full_like(q, -16 if c == "d" else -34) - 1.5 * _onde(q, 1, f), 4 + 2.5 * _onde(q, 0.5, 0.45), 0 * q])
    return b.geste("marche", t, r, ca, True, vitesse=v, appuis=ap, note="de côté, la grande pince devant")


def course(b: Crabe) -> Geste:
    ca, v = 60, 260.0
    t, q, r, ap, long = _deplace(b, "course", 0.3, v, 0.42, 11.0, 56.0, 0.95, 2.4, 1.5)
    r["corps"] = r["corps"] + np.array([-3.0, 1.5, 0.0])         # penché dans la course
    r["pince_d"] = ressort(np.column_stack([1.6 * _onde(q, 0.5, 0.2) - 3, 1.2 * _onde(q, 1, 0.1) + 2, 2.4 * _onde(q, 0.5, 0.0) + 6.5]), ca, 5.0, 0.40, True)
    r["pince_g"] = ressort(np.column_stack([1.0 * _onde(q, 0.5, 0.1) - 3, 0.8 * _onde(q, 1, 0.3), 1.6 * _onde(q, 0.5, 0.05) + 4.0]), ca, 6.0, 0.40, True)
    r["ouvre_d"], r["ouvre_g"] = 11 + 4 * _onde(q, 0.5, 0.3), 9 + 5 * _onde(q, 0.5, 0.1)
    for c, f in (("d", 0.0), ("g", 0.5)):
        r[f"rame_{c}"] = ressort(np.column_stack([-12 + 9 * _onde(q, 1, f), 16 * _onde(q, 1, f + 0.25) - 6, 6 + 12 * _onde(q, 1, f + 0.1)]), ca, 5.5, 0.45, True)
        r[f"antenne_{c}"] = ressort(np.column_stack([10 + 8 * _onde(q, 1, f), 9 * _onde(q, 0.5, f) + 10]), ca, 6.0, 0.30, True)
        r[f"mandibule_{c}"] = 4 * _onde(q, 0.5, f)
        r[f"oeil_{c}"] = np.column_stack([np.full_like(q, -18 if c == "d" else -38) - 2 * _onde(q, 1, f), 2 + 3 * _onde(q, 0.5, 0.45), 0 * q + 0.8])
    return b.geste("course", t, r, ca, True, vitesse=v, appuis=ap, note="de côté, par bonds courts, les avirons rabattus")


# ---- attaques ---------------------------------------------------------------------------------------------------------------------
def _regard(t, *cles):
    """Les deux yeux convergent vers l'avant : 1 = droit devant."""
    x = joue(t, *cles)
    return {"oeil_d": 40 * x, "oeil_g": -40 * x}


def pince_de_quille(b: Crabe) -> Geste:
    """Grande pince ouverte en l'air, puis il se jette en avant et la referme. Touche à 0,6 s."""
    ca, coup, duree = 60, 0.6, 1.2
    t = instants(duree, ca)
    r = {
        "place": joue(t, (0, (0, 0, 0)), (0.17, (-5, 1, -3.0)), (0.40, (-9, 1, 0.8), "freine"), (0.47, (-10, 1, -0.6)), (coup, (17, 1, -4.5), "claque"),
                      (0.68, (18.5, 1, -5.5), "freine"), (0.80, (11, 0.5, -3.0)), (1.02, (2, 0, 0.6)), (duree, (0, 0, 0))),
        "corps": joue(t, (0, (0, 0, 0)), (0.17, (2, 3, -5)), (0.40, (-5, -9, -15), "freine"), (0.47, (-6, -10, -17)), (coup, (5, 6, 13), "claque"),
                      (0.68, (6, 7, 15), "freine"), (0.84, (2, 1, 6)), (1.04, (-0.6, -0.8, -1)), (duree, (0, 0, 0))),
        "abdomen": ressort(joue(t, (0, 0), (0.40, -5), (coup, 9, "claque"), (duree, 0)), ca, 6, 0.4)}
    # la grande pince : ramenée, ouverte en grand au-dessus de lui, puis lancée droit devant
    r["pince_d"] = joue(t, (0, (0, 0, 0)), (0.15, (-15, -7, 1)), (0.38, (-17, -10, 25), "freine"), (0.47, (-20, -11, 27)), (0.555, (4, 6, 12), "part"), (coup, (13.5, 14, 6), "droit"),
                        (0.70, (13, 15, 5), "freine"), (0.84, (3, 7, 5)), (1.02, (-1, 0.5, 1.5)), (duree, (0, 0, 0)))
    r["coude_d"] = joue(t, (0, (0, 0, 0)), (0.38, (-4, -6, -8)), (coup, (0, -6, 5)), (duree, (0, 0, 0)))
    fremit = 1.6 * np.sin(2 * np.pi * 15 * t) * joue(t, (0.26, 0), (0.38, 1), (0.47, 1), (0.52, 0))
    r["ouvre_d"] = fremit + joue(t, (0, 0), (0.13, -8), (0.36, 45, "depasse"), (0.50, 48), (coup, -14, "claque"), (0.76, -14), (0.92, 12), (duree, 0))
    r["vrille_d"] = joue(t, (0, 0), (0.38, -16), (0.50, -18), (coup, 10, "claque"), (0.72, 22, "freine"), (0.95, 4), (duree, 0))
    # la petite reste en garde devant la bouche
    r["pince_g"] = ressort(joue(t, (0, (0, 0, 0)), (0.36, (-9, -5, 5)), (coup, (-13, 3, -2), "claque"), (0.85, (-4, 0, 2)), (duree, (0, 0, 0))), ca, 5, 0.6)
    r["ouvre_g"] = joue(t, (0, 0), (0.36, 14), (coup, -6), (0.9, 6), (duree, 0))
    # il saute : plus une patte au sol pendant l'élan. Celles de devant partent les premières et reçoivent le coup, celles de derrière poussent et traînent
    part, pose = 0.43, 0.62
    for p, (z, avance) in {"av_d": (8, 15), "av_g": (8, 15), "ma_d": (6, 9), "ma_g": (6, 9), "mr_d": (4, -3), "mr_g": (4, -3)}.items():
        q = {"av_d": 0.84, "av_g": 0.93, "ma_d": 0.95, "ma_g": 0.82, "mr_d": 0.70, "mr_g": 0.74}[p]
        x = joue(t, (part, 0), (pose, avance, "droit"), (q, avance), (q + 0.14, 0))
        vole, revient = (np.clip((t - a) / d, 0, 1) for a, d in ((part, pose - part), (q, 0.14)))
        h = z * np.sin(np.pi * vole ** 0.8) + 0.6 * z * np.sin(np.pi * revient) ** 2
        r[f"pied_{p}"] = b.pied0[p] + np.column_stack([x, 0 * x, h])
    fixe = _regard(t, (0, 0), (0.20, 0.75, "freine"), (0.9, 0.75), (duree, 0))
    rentre = joue(t, (0.5, 0), (coup, 2.4, "part"), (0.75, 2.2), (1.0, 0))
    for c, s in S_.items():
        r[f"oeil_{c}"] = np.column_stack([ressort(fixe[f"oeil_{c}"], ca, 8, 0.8), joue(t, (0, 0), (0.36, 9), (coup, -6), (duree, 0)), rentre])
        fouet = joue(t, (0, (0, 0)), (0.30, (-6, 16)), (0.50, (-8, 20)), (coup, (22, 34), "claque"), (0.80, (6, -6)), (duree, (0, 0)))
        r[f"antenne_{c}"] = ressort(fouet, ca, 7, 0.30)
        r[f"mandibule_{c}"] = ressort(joue(t, (0, 0), (0.30, 10), (0.5, 12), (coup, -3), (duree, 0)), ca, 9, 0.5)
        # les avirons donnent le coup de rame qui le lance
        rame = joue(t, (0, (0, 0, 0)), (0.40, (22, 26, -10)), (0.48, (24, 30, -12)), (coup, (-14, -26, 16), "part"), (0.85, (-4, -6, 6)), (duree, (0, 0, 0)))
        r[f"rame_{c}"] = ressort(rame, ca, 7, 0.55)
    return _finit(b, "ca_crab_pinch", t, r, ca, contacts=(coup,), frappe=("pince_d",), fenetre=(0.5, 0.7), bond=(0.45, coup, 95.0),
                  lueur=((0.0, 1.0), (0.3, 1.0), (0.58, 2.4), (0.72, 1.5), (duree, 1.0)), note="grande pince ouverte en l'air, puis bond et coup droit")


def double_frappe(b: Crabe) -> Geste:
    """La grande pince frappe le quai une fois pour prévenir, puis il se dresse et abat les deux. Touche à 1,1 s."""
    ca, un, deux, duree = 60, 0.55, 1.1, 1.7
    t = instants(duree, ca)
    r = {
        "place": joue(t, (0, (0, 0, 0)), (0.26, (-5, 2, 1.5), "freine"), (0.42, (-6, 2, 2)), (un, (3, -1, -5), "claque"), (0.63, (2, -1, -4)),
                      (0.88, (-11, 0, 8), "freine"), (0.99, (-12, 0, 8.5)), (deux, (8, 0, -7.5), "claque"), (1.18, (6, 0, -4), "freine"), (1.30, (4, 0, -4.5)), (1.52, (0.5, 0, 0.5)), (duree, (0, 0, 0))),
        "corps": joue(t, (0, (0, 0, 0)), (0.26, (6, -7, -6), "freine"), (0.42, (7, -8, -7)), (un, (-4, 5, 4), "claque"), (0.63, (-3, 4, 3)),
                      (0.88, (0, -21, 0), "freine"), (0.99, (0, -23, 0)), (deux, (0, 8, 0), "claque"), (1.18, (0, 4, 0), "freine"), (1.30, (0, 5, 0)), (1.52, (0, -0.8, 0)), (duree, (0, 0, 0)))}
    # la coque sonne après chaque coup
    for a, f in ((un, 0.6), (deux, 1.0)):
        s = np.maximum(t - a, 0)
        r["corps"] = r["corps"] + (f * (t >= a) * np.exp(-s * 14))[:, None] * np.column_stack([2.2 * np.sin(2 * np.pi * 11 * s), 1.6 * np.sin(2 * np.pi * 9 * s), 0 * s])
    r["abdomen"] = ressort(joue(t, (0, 0), (0.42, -4), (un, 5), (0.95, -10), (deux, 12, "claque"), (duree, 0)), ca, 6, 0.35)
    # places au sol des deux coups, comptées dans le monde
    sol = {"d": (np.array([62.0, -20.0, 6.0]), np.array([66.0, -15.0, 6.0])), "g": (None, np.array([52.0, 21.0, 4.0]))}
    haut_d, haut_g = (-19, 3, 33), (-6, 1, 4)
    r["pince_d"] = joue(t, (0, (0, 0, 0)), (0.26, haut_d, "freine"), (0.42, np.add(haut_d, (-3, 0, 3))), (un, (0, 0, 0), "claque"), (0.63, (0, 0, 0)),
                        (0.88, (-24, 1, 38), "freine"), (0.99, (-26, 1, 40)), (deux, (0, 0, 0), "claque"), (1.24, (0, 0, 0)), (1.50, (-2, -1, 4)), (duree, (0, 0, 0)))
    r["pince_g"] = joue(t, (0, (0, 0, 0)), (0.42, haut_g), (un, (-4, 2, -1)), (0.63, (-3, 2, 0)),
                        (0.88, (-13, -1, 34), "freine"), (0.99, (-14, -1, 35)), (deux, (0, 0, 0), "claque"), (1.24, (0, 0, 0)), (1.50, (-1, 0, 3)), (duree, (0, 0, 0)))
    au_sol = {"d": [(un, 0.63, 0), (deux, 1.24, 1)], "g": [(deux, 1.24, 1)]}
    poing = joue(t, (0, 0), (0.24, 18), (0.40, 16), (0.50, -13, "part"), (0.66, -13), (0.86, 24), (1.0, 22), (1.07, -13, "part"), (1.26, -13), (1.45, 6), (duree, 0))
    r["ouvre_d"], r["ouvre_g"] = poing, 0.7 * joue(t, (0, 0), (0.6, 4), (0.86, 24), (1.0, 22), (1.07, -11, "part"), (1.26, -11), (1.45, 6), (duree, 0))
    r["coude_d"] = joue(t, (0, (0, 0, 0)), (0.42, (-6, -10, 2)), (un, (0, 0, 14)), (0.99, (-6, -14, 2)), (deux, (0, 0, 14)), (1.26, (0, 0, 12)), (duree, (0, 0, 0)))
    r["coude_g"] = joue(t, (0.6, (0, 0, 0)), (0.99, (-4, 10, 2)), (deux, (0, 0, 10)), (1.26, (0, 0, 8)), (duree, (0, 0, 0)))
    # pattes : l'avant décolle quand il se dresse, et retombe avec les pinces
    leve = joue(t, (0.70, 0), (0.90, 1, "freine"), (1.0, 1), (deux, 0, "claque"))
    for p, k in (("av_d", 1.0), ("av_g", 0.92)):
        r[f"pied_{p}"] = b.pied0[p] + np.outer(leve, [-6, -S_[p[-1]] * 9 * k, 20 * k])
        r[f"ongle_{p}"] = b.ongle0[p] - 26 * leve
    regard = _regard(t, (0, 0), (0.25, 0.5, "freine"), (1.3, 0.6), (duree, 0))
    rentre = 2.0 * _coups(t, [un - 0.03], 0.04, 0.06, 0.14) + 3.0 * _coups(t, [deux - 0.03], 0.04, 0.16, 0.22)
    for c, s in S_.items():
        r[f"oeil_{c}"] = np.column_stack([ressort(regard[f"oeil_{c}"], ca, 8, 0.8), joue(t, (0, 0), (0.42, 6), (un, -4), (0.95, 14), (deux, -8), (duree, 0)), rentre])
        fouet = joue(t, (0, (0, 0)), (0.40, (0, 14)), (un, (12, 26), "claque"), (0.75, (0, 0)), (1.0, (0, 20)), (deux, (24, 38), "claque"), (1.35, (4, -4)), (duree, (0, 0)))
        r[f"antenne_{c}"] = ressort(fouet, ca, 7, 0.28)
        r[f"mandibule_{c}"] = ressort(joue(t, (0, 0), (0.4, 6), (un, -3), (0.95, 13), (deux, -4), (duree, 0)), ca, 9, 0.5)
        rame = joue(t, (0, (0, 0, 0)), (0.42, (10, 0, -6)), (un, (-8, 0, 8), "part"), (0.70, (0, 0, 0)), (0.99, (30, 12, -16)), (deux, (-20, 0, 18), "claque"), (1.35, (-4, 0, 4)), (duree, (0, 0, 0)))
        r[f"rame_{c}"] = ressort(rame, ca, 7, 0.5)
    r = _pose_pinces(b, t, r, sol, au_sol)
    return _finit(b, "ca_crab_slam", t, r, ca, contacts=(un, deux), frappe=("pince_d", "pince_g"), fenetre=(1.0, 1.15),
                  lueur=((0.0, 1.0), (0.45, 1.0), (un, 1.6), (0.68, 1.1), (0.80, 1.1), (1.08, 2.6), (1.30, 1.4), (duree, 1.0)),
                  note="premier coup d'avertissement à 0,55 s, sans dégâts ; le second porte l'onde")


def peau_pince(c: str) -> tuple[np.ndarray, np.ndarray]:
    """Points de la peau d'une pince : ceux de la paume et de son doigt fixe, puis ceux du doigt mobile, chacun dans son os."""
    k = M.GRAND if c == "d" else 1.0
    (ap, hp, ep), (ah, hh, eh) = (((M.AXE_P, M._hp, M._ep), (M.AXE_H, M._hh, M._eh)) if c == "d" else ((M.AXE_PG, M._hpg, M._epg), (M.AXE_HG, M._hhg, M._ehg)))
    r = []
    for axe, h, e in ((ap, hp, ep), (ah, hh, eh)):
        p = []
        for a in np.linspace(0.12, 1.0, 15):
            x, y = float(h(np.array(a))), float(e(np.array(a)))
            p += [axe.point(a, 0.0, x), axe.point(a, 0.0, -x), axe.point(a, y, 0.0), axe.point(a, -y, 0.0)]
        r.append(np.column_stack([np.array(p) * k, np.ones(len(p))]))
    return tuple(r)


def _pose_pinces(b: Crabe, t, r, sol, au_sol):
    """Sur les images où une pince est au sol, sa cible est comptée dans le monde et le dessous de la paume touche juste le quai."""
    n = len(t)
    r = {k: np.broadcast_to(np.asarray(v, float), (n,) + np.shape(v)[1:]).copy() if np.ndim(v) else np.full(n, float(v)) for k, v in r.items()}
    zero = np.zeros((n, 3))
    for c, passages in au_sol.items():
        cle, tenue = f"pince_{c}", {}
        for debut, fin, i in passages:
            for k in np.nonzero((t >= debut - 1e-6) & (t <= fin + 1e-6))[0]:
                corps = pose4(assiette(*r["corps"][k]), CORPS0 + r["place"][k])
                im = np.linalg.inv(corps @ np.linalg.inv(b.repos4["corps"]))
                cible = sol[c][i].copy()
                m = np.linalg.inv(im)
                for _ in range(12):
                    r[cle][k] = (im @ np.append(cible, 1.0))[:3] - b.cible0[c]
                    paume = b.membre_pince(c, r[cle][k], r.get(f"coude_{c}", zero)[k], r.get(f"vrille_{c}", zero[:, 0])[k])[1]
                    bas = b.bas_pince(c, m @ paume, r[f"ouvre_{c}"][k])
                    cible[2] -= bas
                    if abs(bas) < 0.01:
                        break
                tenue[k] = r[cle][k].copy()
        # le geste qui mène au sol et celui qui en repart visent la place exacte
        r[cle] = _recolle(t, r[cle], sorted(tenue), passages)
    return r


def _recolle(t, x, tenues, passages, avant=0.12, apres=0.22):
    """Répartit l'écart entre la clé (zéro) et la vraie place au sol sur l'approche et sur le départ."""
    x = x.copy()
    for debut, fin, _ in passages:
        i, j = int(np.searchsorted(t, debut - 1e-6)), int(np.searchsorted(t, fin + 1e-6)) - 1
        a, z = x[i].copy(), x[j].copy()
        k = (t < t[i]) & (t > t[i] - avant)
        x[k] += (((t[k] - (t[i] - avant)) / avant) ** 4)[:, None] * a
        k = (t > t[j]) & (t < t[j] + apres)
        u = (t[k] - t[j]) / apres
        x[k] += (1 - u * u * (3 - 2 * u))[:, None] * z
    return x


def touche(b: Crabe) -> Geste:
    """Un coup le fait reculer : il rentre les yeux, ramène les pinces, puis se remet en garde."""
    ca, duree = 60, 0.45
    t = instants(duree, ca)
    choc = joue(t, (0, 0), (0.06, 1, "freine"), (0.12, 0.92), (0.30, -0.12), (duree, 0))
    r = {"place": np.outer(choc, [-7, 1.0, -3.0]), "corps": np.outer(choc, [4, -8, 7]), "abdomen": ressort(8 * choc, ca, 8, 0.4)}
    r["pince_d"] = ressort(np.outer(joue(t, (0, 0), (0.09, 1, "freine"), (0.18, 0.9), (duree, 0)), [-14, 6, 7]), ca, 9, 0.7)
    r["pince_g"] = ressort(np.outer(joue(t, (0, 0), (0.08, 1, "freine"), (0.18, 0.9), (duree, 0)), [-10, -5, 6]), ca, 10, 0.7)
    r["ouvre_d"], r["ouvre_g"] = -9 * choc, 14 * choc
    for c, s in S_.items():
        r[f"oeil_{c}"] = np.column_stack([0 * t, -4 * choc, 3.6 * joue(t, (0, 0), (0.05, 1, "freine"), (0.20, 1), (0.38, 0), (duree, 0))])
        r[f"antenne_{c}"] = ressort(np.outer(choc, [16, 30]), ca, 7, 0.28)
        r[f"rame_{c}"] = ressort(np.outer(choc, [18, 14 * s, -12]), ca, 6, 0.45)
        r[f"mandibule_{c}"] = 8 * choc
    return _finit(b, "touche", t, r, ca, note="à jouer par-dessus tout, sans interrompre une attaque lancée")


def _finit(b: Crabe, nom, t, r, ca, retour=0.12, **kw) -> Geste:
    """Un geste repart de la pose d'attente et y revient : les ressorts encore en mouvement s'y éteignent à la fin."""
    f = joue(t, (t[-1] - retour, 1), (t[-1], 0))
    r = {k: (np.asarray(v, float) * f.reshape((-1,) + (1,) * (np.ndim(v) - 1)) if k.split("_")[0] in ("antenne", "rame", "abdomen", "mandibule", "oeil", "pince") else v) for k, v in r.items()}
    corps = np.stack([pose4(assiette(*c), CORPS0 + p) for p, c in zip(r["place"], r["corps"])])
    for cle, os_, long, am in (("anneau", "amarre_01", 7.0, 0.30), ("cordage", "amarre_02", 15.0, 0.16)):
        d = pendule(corps, b.sq[os_] - CORPS0, long, ca, am)
        r[cle] = unitaire(d * f[:, None] + np.array([0, 0, -1.0]) * (1 - f)[:, None])
    ap = {f"patte_{p}_03": np.abs(np.broadcast_to(r.get(f"pied_{p}", b.pied0[p]), (len(t), 3))[:, 2]) < 1e-6 for p in PATTES}
    # un pied qui se déplace au ras du sol n'est pas un appui
    for p in PATTES:
        if f"pied_{p}" in r:
            v = np.linalg.norm(np.gradient(r[f"pied_{p}"], axis=0), axis=1)
            ap[f"patte_{p}_03"] &= v < 1e-6
    return b.geste(nom, t, r, ca, appuis=ap, **kw)


# ---- la mort --------------------------------------------------------------------------------------------------------------------------
def _coque_solide() -> Solide:
    """La coque vue par le calcul de chute : des points de sa peau et l'arête de sa quille, dans le repère de l'os du corps."""
    n = 700
    z = np.linspace(-1, 1, n)
    a = np.pi * (1 + 5 ** 0.5) * np.arange(n)
    d = np.column_stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z])
    q, ok = S.touche(C.corps, np.array([0, 0, 33.0]) + d * 90, -d, 90)
    x = np.linspace(-32, 36, 60)
    return Solide.coque(np.concatenate([q[ok], np.column_stack([x, 0 * x, C.crete(x) + 0.6])]) - CORPS0, part=1.3)


def mort(b: Crabe) -> Geste:
    """Il se cabre, chavire, et la barque se retrouve à l'endroit : elle rebondit, se balance sur sa quille et s'arrête."""
    ca, saut, duree = 60, 0.25, 3.0
    t = instants(duree, ca)
    i0 = round(saut * ca)
    place = joue(t, (0, (0, 0, 0)), (0.13, (-6, -3, -7), "freine"), (saut, (-6, -4, 4), "part"))
    corps = joue(t, (0, (0, 0, 0)), (0.13, (6, -9, 5), "freine"), (saut, (-14, -5, 6), "part"))
    m = np.stack([pose4(assiette(*c), CORPS0 + p) for p, c in zip(place, corps)])
    vol, charge = tombe(_coque_solide(), m[i0], (0, 8, 205), (-430, 25, -40), duree - saut, ca)
    m[i0:] = vol
    choc = saut + int(np.argmax(charge > 0.5 * charge.max())) / ca
    r = {"matrice": m}
    dehors = {"av": 0.00, "ma": 0.05, "mr": 0.09}
    for p in PATTES:
        n, c = p.split("_")
        d = dehors[n] + (0.04 if c == "d" else 0.0)
        # les pattes se referment sur le ventre, se desserrent au choc, puis se crispent une dernière fois
        ferme = joue(t, (saut - 0.03 + d, 0), (saut + 0.20 + d, 1, "freine"), (choc, 0.95), (choc + 0.12 + d, 0.72, "freine"), (choc + 0.55 + d, 0.98), (2.2 + d, 0.96), (2.32 + d, 1.07), (2.5 + d, 0.98))
        cap = math.degrees(math.atan2(*(b.pied0[p] - b.sq[f"patte_{p}_01"])[[1, 0]]))
        ouverte, fermee = np.array([cap, 38.0, -38.0, -80.0]), np.array([cap * (1.04 if n == "ma" else 1.0), 26.0 - 5 * (n == "ma"), -122.0, -204.0])
        r[f"plie_{p}"] = ressort(ouverte + (fermee - ouverte) * ferme[:, None], ca, 6, 0.5)
        r[f"repli_{p}"] = joue(t, (saut - 0.02, 0), (saut + 0.13 + d * 0.5, 1, "part"))
        # au départ, elles poussent : le pied reste au sol jusqu'au saut, puis part avec le corps
        fige = np.full((len(t), 3), np.nan)
        fige[i0:] = (np.linalg.inv(m[i0] @ np.linalg.inv(b.repos4["corps"])) @ np.append(b.pied0[p], 1.0))[:3]
        r[f"fige_{p}"] = fige
    r["abdomen"] = ressort(joue(t, (0, 0), (0.13, 8), (saut, -6), (choc, 16), (choc + 0.5, 5), (duree, 7)), ca, 4, 0.3)
    r["pince_d"] = joue(t, (0, (0, 0, 0)), (0.13, (-10, -6, 14), "freine"), (saut + 0.12, (-26, -14, 10)), (choc, (-20, -16, 12)))
    r["pince_g"] = joue(t, (0, (0, 0, 0)), (0.13, (-8, 4, 12), "freine"), (saut + 0.12, (-20, 6, 6)), (choc, (-14, 8, 8)))
    r["ouvre_d"] = ressort(joue(t, (0, 0), (0.13, 36, "freine"), (saut + 0.15, -10), (choc, 20), (choc + 0.4, 6), (2.25, 6), (2.36, 13), (2.6, 9)), ca, 6, 0.5)
    r["ouvre_g"] = ressort(joue(t, (0, 0), (0.13, 24, "freine"), (saut + 0.15, -6), (choc, 14), (choc + 0.4, 4), (duree, 5)), ca, 7, 0.5)
    for c, s in S_.items():
        r[f"oeil_{c}"] = np.column_stack([ressort(joue(t, (0, 0), (0.13, 10 * s), (choc, 0), (choc + 0.3, -18 * s), (duree, -20 * s)), ca, 4, 0.3),
                                          ressort(joue(t, (0, 0), (0.13, 8), (choc - 0.05, -10), (choc + 0.1, 20), (duree, 16)), ca, 4, 0.3), joue(t, (0, 0), (0.12, 0), (choc, 3.2, "part"), (choc + 0.5, 0.5), (duree, 0.8))])
        r[f"antenne_{c}"] = ressort(joue(t, (0, (0, 0)), (0.13, (12, 24)), (saut, (0, -30)), (choc, (20, 45)), (choc + 0.4, (14, 26)), (duree, (16, 30))), ca, 4.5, 0.22)
        r[f"mandibule_{c}"] = ressort(joue(t, (0, 0), (0.13, 12), (choc, -2), (choc + 0.3, 9), (duree, 9)), ca, 6, 0.4)
        # les avirons retombent de chaque côté, comme ceux d'une barque qu'on vient de quitter
        r[f"rame_{c}"] = joue(t, (0, (0, 0, 0)), (0.13, (20, 10, -10), "freine"), (saut + 0.16, (-34, -6, 26)), (choc, (-30, 0, 30)))
    balance = ressort(joue(t, (0, 0), (saut, 0), (choc, 50), (choc + 0.5, 42), (duree, 44)), ca, 2.0, 0.2)
    corde = ressort(joue(t, (0, 0), (saut, 0), (choc, 78), (choc + 0.5, 60), (duree, 64)), ca, 1.5, 0.18)
    r["anneau"] = np.column_stack([0 * t, np.sin(np.radians(balance)), -np.cos(np.radians(balance))])
    r["cordage"] = np.column_stack([0 * t, np.sin(np.radians(corde)), -np.cos(np.radians(corde))])
    _pose_mort(b, t, r, choc)
    return b.geste("mort", t, r, ca, lueur=((0.0, 1.0), (0.13, 2.2), (choc, 0.9), (choc + 0.12, 1.3), (2.45, 0.25), (2.75, 0.0)), note="chavire et finit à l'endroit, comme une barque ; la dernière image se tient")


def _pose_mort(b: Crabe, t, r, choc):
    """Après le choc, les pinces tombent sur le quai et y restent pendant que la coque se balance ; les avirons s'y posent.

    Rien ne traverse le sol : une pince se soulève, une patte se replie ou une antenne se couche, juste ce qu'il faut.
    """
    n = len(t)
    for k, v in list(r.items()):
        r[k] = np.array(np.broadcast_to(np.asarray(v, float), (n,) + np.shape(v)[1:]))
    ms = r["matrice"] @ np.linalg.inv(b.repos4["corps"])
    fin = {"d": (np.array([58.0, 44.0, 8.0]), choc + 0.10, choc + 0.42), "g": (np.array([50.0, -34.0, 5.0]), choc + 0.06, choc + 0.32)}
    for c, (place, part, pose) in fin.items():
        cle = f"pince_{c}"
        libre, leve = r[cle].copy(), np.zeros(n)
        bas = lambda i, x: b.bas_pince(c, ms[i] @ b.membre_pince(c, x)[1], r[f"ouvre_{c}"][i])
        for i in range(n):
            im = np.linalg.inv(ms[i])
            x = libre[i]
            if t[i] > part:
                # la chute de la pince : elle accélère, touche, rebondit à peine
                u = joue(t[i], (part, 0), (pose, 1, "part"), (pose + 0.08, 0.93, "freine"), (pose + 0.17, 1, "part"))
                cible = place.copy()
                for _ in range(10):
                    y = (im @ np.append(cible, 1.0))[:3] - b.cible0[c]
                    h = bas(i, y)
                    cible[2] -= h
                    if abs(h) < 0.02:
                        break
                x = libre[i] + (y - libre[i]) * u
            r[cle][i] = x
            leve[i] = ecarte(lambda k: bas(i, x + im[:3, 2] * k), leve[i - 1] if i else 0.0, (0.0, 60.0), 4.0)
        r[cle] += enveloppe(leve, 60)[:, None] * np.linalg.inv(ms)[:, :3, 2]
    for c in "dg":
        bout = np.array([M.LA, 0.0, 0.0, 1.0])
        cle = f"rame_{c}"
        libre = r[cle].copy()
        haut = lambda i, x: float((ms[i] @ b.membre_rame(c, x)[2] @ bout)[2]) - 1.2
        for i in np.nonzero(t > 0.25)[0]:
            u = joue(t[i], (choc, 0), (choc + 0.34, 1, "part"), (choc + 0.44, 0.9, "freine"), (choc + 0.54, 1, "part"))
            if u > 0:
                bas_, haut_ = -60.0, 40.0
                for _ in range(22):                                         # le bout de la pelle se pose juste sur le sol
                    k = 0.5 * (bas_ + haut_)
                    bas_, haut_ = (k, haut_) if haut(i, (k, 0, 14)) > 0 else (bas_, k)
                libre[i] = libre[i] + (np.array([k, 0, 14]) - libre[i]) * u
            r[cle][i] = libre[i]
        gene = np.zeros(n)
        for i in np.nonzero(t > 0.25)[0]:                                   # tête en bas, « lever » l'aviron l'enfonce : on l'abaisse
            s = -1.0 if ms[i][2, 2] < 0 else 1.0
            gene[i] = s * ecarte(lambda k: haut(i, r[cle][i] + [s * k, 0, 0]), abs(gene[i - 1]), (0.0, 80.0), 5.0)
        for s in (1.0, -1.0):
            r[cle][:, 0] += s * enveloppe(np.maximum(s * gene, 0), 60)
    for p in PATTES:
        h0, w = b.sq[f"patte_{p}_01"], r[f"repli_{p}"]
        gene = np.zeros((n, 2))
        rayon = np.array([3.4, 2.6, 0.2])

        def bas_patte(i, k, s):
            f = r[f"fige_{p}"][i] if np.isfinite(r[f"fige_{p}"][i]).all() else (np.linalg.inv(ms[i]) @ np.append(b.pied0[p], 1.0))[:3]
            a = A.angles_patte(A.plie(h0, f, LONGS, b.ongle0[p])[0])
            a = a + w[i] * (r[f"plie_{p}"][i] - a) + [0, s * k, s * k, s * k]
            pts = np.array(A.patte(h0, a, LONGS)[1][1:])
            return float((pts @ ms[i][2, :3] + ms[i][2, 3] - rayon).min()) + (0.6 if w[i] < 1 else 0.0)
        for i in np.nonzero(t > 0.25)[0]:
            j = 0 if ms[i][2, 2] > 0 else 1
            gene[i, j] = ecarte(lambda k: bas_patte(i, k, 1.0 if j == 0 else -1.0), gene[i - 1, j], (0.0, 100.0), 6.0)
        r[f"leve_{p}"] = enveloppe(gene[:, 0], 60) - enveloppe(gene[:, 1], 60)
    for c, s in S_.items():
        cle, gene = f"antenne_{c}", np.zeros((n, 2))
        long = np.array([M.ANTENNE.long * 0.8, 0, 0, 1.0])

        def bas_antenne(i, k, j):
            q = tour((0, 0, 1), s * r[cle][i, 0]) @ tour((0, 1, 0), -(r[cle][i, 1] + (k if j == 0 else -k)))
            return float((ms[i] @ b.repos4[cle] @ pose4(q, (0, 0, 0)) @ long)[2])
        for i in np.nonzero(t > 0.25)[0]:
            j = 0 if ms[i][2, 2] > 0 else 1
            gene[i, j] = ecarte(lambda k: bas_antenne(i, k, j), gene[i - 1, j], (0.0, 100.0), 6.0)
        r[cle][:, 1] += enveloppe(gene[:, 0], 60) - enveloppe(gene[:, 1], 60)


GESTES = (attente, marche, course, touche, mort, pince_de_quille, double_frappe)
