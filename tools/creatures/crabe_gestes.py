"""Le Crabe de quille en mouvement : attente, marche, course, touché, mort et ses deux attaques.

Il se déplace de côté comme un vrai crabe : le corps tourné vers la gauche, la grande pince ouvre la route. Sa mort est
celle d'une barque : il chavire, se retrouve enfin à l'endroit, et se balance sur sa quille jusqu'à l'arrêt.
"""
from __future__ import annotations

import math

import numpy as np

from personnages.maillage import unitaire

from . import arthropode as A
from . import crabe_membres as M
from .crabe import LONGS, PIEDS, ossature
from .mouvement import Geste, Pantin, arc, assiette, coude, instants, joue, pas, pendule, pose4, ressort, tour

PATTES = [f"{n}_{c}" for n in PIEDS for c in "dg"]
S_ = {"d": -1.0, "g": 1.0}
PINCE = {"d": 44.0, "g": 25.0}                                # du coude au point qui frappe
CORPS0 = np.array([0.0, 0.0, 24.0])
LIBRES = ("racine", "corps", "oeil_d", "oeil_g")               # les yeux rentrent dans leur écubier
BOUTS = {f"patte_{p}_03": np.array([M.L3, 0.0, 0.0]) for p in PATTES}


def _mele(a, b, w):
    """Rotation à mi-chemin de a et b."""
    r = a.T @ b
    v = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]])
    n = np.linalg.norm(v)
    if n < 1e-9:
        return a
    return a @ tour(v, w * math.degrees(math.atan2(n / 2, (np.trace(r) - 1) / 2)))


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

    # ---- une image -------------------------------------------------------------------------------------------------
    def image(self, r: dict) -> dict[str, np.ndarray]:
        """`r` : réglages de cette image. Tout ce qui manque reste au repos."""
        sq, mondes, tours = self.sq, {}, {}
        z = lambda n, k: np.asarray(r.get(n, np.zeros(k)), float)
        t, (ro, ta, la) = z("place", 3), z("corps", 3)
        corps = pose4(assiette(ro, ta, la), CORPS0 + t)
        mondes["corps"] = corps
        m = corps @ np.linalg.inv(self.repos4["corps"])        # du modèle au repos vers cette image
        im = np.linalg.inv(m)
        # pattes : le bout suit son appui, compté dans le monde, ou une place dans le repère du corps quand il se replie
        for p in PATTES:
            f = (im @ np.append(r.get(f"pied_{p}", self.pied0[p]), 1.0))[:3]
            w = float(r.get(f"repli_{p}", 0.0))
            if w > 0:
                f = f + w * (np.asarray(r[f"plie_{p}"], float) - f)
            h = sq[f"patte_{p}_01"]
            rot, pts, manque = A.plie(h, f, LONGS, float(r.get(f"ongle_{p}", self.ongle0[p])))
            self.manque = max(self.manque, manque)
            for i in range(3):
                mondes[f"patte_{p}_0{i + 1}"] = m @ pose4(rot[i], pts[i])
        for c, s in S_.items():
            # avirons : levée, balayage vers l'avant, flexion
            leve, balaye, flexion = z(f"rame_{c}", 3)
            r1 = sq.rotation(f"patte_ar_{c}_01")
            dehors = unitaire(np.array([r1[0, 0], r1[1, 0], 0.0]))
            axe = np.cross(dehors, [0, 0, 1.0])
            mondes[f"patte_ar_{c}_01"] = m @ pose4(tour((0, 0, 1), -s * balaye) @ tour(axe, leve) @ r1, sq[f"patte_ar_{c}_01"])
            tours[f"patte_ar_{c}_02"] = tour((0, 1, 0), 0.6 * flexion)
            tours[f"patte_ar_{c}_03"] = tour((0, 1, 0), 0.4 * flexion)
            # pinces : la main va à sa cible, le coude s'écarte vers son côté
            ep = sq[f"pince_{c}_bras"]
            cible = self.cible0[c] + z(f"pince_{c}", 3)
            co, bout = coude(ep, cible, self.long0[c], PINCE[c], self.cote0[c] + z(f"coude_{c}", 3))
            rb, ra = sq.rotation(f"pince_{c}_bras"), sq.rotation(f"pince_{c}_avant")
            x = unitaire(bout - co)
            mondes[f"pince_{c}_bras"] = m @ pose4(arc(rb[:, 0], co - ep) @ rb, ep)
            mondes[f"pince_{c}_avant"] = m @ pose4(tour(x, s * float(r.get(f"vrille_{c}", 0.0))) @ arc(ra[:, 0], x) @ ra, co)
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
