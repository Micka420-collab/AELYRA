"""Le Crabe de quille : squelette, pièces, matières et assemblage."""
from __future__ import annotations

import numpy as np

from personnages.maillage import unitaire

from . import arthropode as A
from . import crabe_coque as C
from . import crabe_membres as M
from . import crabe_parures as U
from . import crabe_peau as K
from . import sculpture as S
from .depliage import face_boite, plan_tore, plans_boite
from .montage import Montage, Recette, region_faces, region_membre, sous_le_ventre

# pied au repos des pattes marcheuses de gauche, et inclinaison de l'ongle
PIEDS = {"av": ((41.0, 45.0), 14.0), "ma": ((9.0, 60.0), 16.0), "mr": ((-27.0, 55.0), 16.0)}
LONGS = (M.L1, M.L2, M.L3)
# pattes arrière de gauche : direction de chaque os, l'aviron levé hors de l'eau
AVIRON = ((-0.74, 0.62, 0.24), (-0.60, 0.46, 0.66), (-0.66, 0.42, 0.62))


# le talon de quille est percé : l'anneau d'amarre y pend vers l'arrière, et un bout de cordage pend à l'anneau
TROU = np.array([-26.6, 0.0, float(C.crete(-26.6)) + 4.1])
VERS = unitaire(np.array([-0.93, 0.0, -0.36]))
NOEUD = 50.0                                               # place du noeud sur l'anneau, en degrés depuis le bas


def _miroir(v, s):
    return np.asarray(v, float) * [1, s, 1]


def _amarre():
    """(repère de l'anneau, centre de l'anneau, repère du cordage, noeud)."""
    r = np.column_stack([(0.0, 1.0, 0.0), np.cross(-VERS, (0, 1, 0)), -VERS])
    centre = TROU + 3.1 * VERS
    a = np.radians(NOEUD)
    noeud = centre + r @ (3.1 * np.array([np.sin(a), 0, -np.cos(a)]))
    z = unitaire(noeud - np.array([-32.2, 5.2, 34.5]))       # le cordage passe à côté des ferrures du gouvernail
    x = r @ np.array([np.cos(a), 0, np.sin(a)])
    x = unitaire(x - (x @ z) * z)
    return r, centre, np.column_stack([x, np.cross(z, x), z]), noeud


def ossature() -> A.Ossature:
    sq = A.Ossature("crabe_de_quille")
    sq.ajoute("racine", None, (0, 0, 0))
    sq.ajoute("corps", "racine", (0, 0, 24.0))
    sq.ajoute("abdomen", "corps", (-26.0, 0, 26.0))
    sq.ajoute("tete", "corps", (20.0, 0, 26.0))
    for c, s in (("d", -1), ("g", 1)):
        sq.ajoute(f"mandibule_{c}", "tete", (26.0, s * 2.6, 28.0))
        sq.ajoute(f"oeil_{c}", "corps", _miroir(C.ECUBIER, s), A.repere(_miroir(C.REGARD, s)))
        sq.ajoute(f"antenne_{c}", "tete", (28.4, s * 7.4, 29.4), A.repere((1, s * 0.25, 0.25)))
    ep = _miroir(C.EPAULE, -1)
    r1 = A.repere((0.36, -0.92, 0.14), (0.1, -0.15, 1))
    coude = ep + r1[:, 0] * M.LB
    r2 = A.repere((0.95, 0.27, 0.02), (0.0, -0.34, 1))
    sq.ajoute("pince_d_bras", "corps", ep, r1).ajoute("pince_d_avant", "pince_d_bras", coude, r2)
    sq.ajoute("pince_d_haut", "pince_d_avant", coude + r2 @ M.CHARNIERE, r2 @ A.tour((0, 1, 0), -14))
    r1 = A.repere((0.50, 0.85, 0.12), (0.1, 0.15, 1))
    coude = C.EPAULE + r1[:, 0] * M.LBG
    r2 = A.repere((0.90, -0.42, -0.06), (0.0, 0.25, 1))
    sq.ajoute("pince_g_bras", "corps", C.EPAULE, r1).ajoute("pince_g_avant", "pince_g_bras", coude, r2)
    sq.ajoute("pince_g_haut", "pince_g_avant", coude + r2 @ M.CHARNIERE_G, r2 @ A.tour((0, 1, 0), -10))
    for n, ((x, y), inc) in PIEDS.items():
        for c, s in (("d", -1), ("g", 1)):
            rot, pts, manque = A.plie(_miroir(C.HANCHES[n], s), (x, s * y, 0), LONGS, inc)
            if manque > 1e-6:
                raise ValueError(f"patte {n} trop courte de {manque:.1f} cm")
            for i in range(3):
                sq.ajoute(f"patte_{n}_{c}_0{i + 1}", "corps" if i == 0 else f"patte_{n}_{c}_0{i}", pts[i], rot[i])
    for c, s in (("d", -1), ("g", 1)):
        o, n = _miroir(C.HANCHES["ar"], s), "corps"
        for i, (d, l) in enumerate(zip(AVIRON, (M.L1, M.L2, M.LA))):
            # ces pattes plient vers le haut : leur dos regarde le sol
            sq.ajoute(f"patte_ar_{c}_0{i + 1}", n, o, A.repere(_miroir(d, s), (-0.6, 0.6 * s, -1.0)))
            o, n = o + sq.rotation(f"patte_ar_{c}_0{i + 1}")[:, 0] * l, f"patte_ar_{c}_0{i + 1}"
    r, _, rc, noeud = _amarre()
    return sq.ajoute("amarre_01", "corps", TROU, r).ajoute("amarre_02", "amarre_01", noeud, rc)


# ---- coutures ---------------------------------------------------------------------------------------------------------
def _regions_corps(c, n):
    """Où couper la peau de la coque : chaque morceau s'ouvre presque à plat, et la couture suit la ligne de flottaison."""
    d, t, x = C.situe(c)
    r = np.where(c[:, 1] > 0, 0, 1) + np.where(t > 0.50, 2, 0)
    bas = (c[:, 2] < C.bord(x) + 0.9) & (np.abs(c[:, 1]) < C.largeur(x) - 1.0) & (c[:, 0] > C.POUPE + 1.0)
    r[bas & (n[:, 2] < 0.35)] = 10
    r[C.dessous(c) < 0.25] = np.where(c[C.dessous(c) < 0.25, 1] > 0, 11, 12)
    for i, o in enumerate(list(C.HANCHES.values()) + [C.EPAULE]):
        for s in (1, -1):
            v = c - _miroir(o, s)
            r[(np.linalg.norm(v, axis=1) < 4.6) & ((v * n).sum(1) < -0.8)] = 20 + 2 * i + (s > 0)
    r[(c[:, 0] < C.POUPE + 0.14 * (c[:, 2] - 34) + 1.3) & (n[:, 0] < -0.55) & (d < -0.8)] = 5
    e = C.etambot(c) < 0.25
    r[e] = 100 + face_boite(n[e])
    for i, z in enumerate((42.0, 33.0)):                                     # ferrures du gouvernail : dedans et dehors de l'oeil
        cx = C.POUPE + 0.14 * (c[:, 2] - 34) - 2.6
        l = np.hypot(c[:, 0] - cx, c[:, 1])
        f = e & (np.abs(c[:, 2] - z) < 0.75) & (l < 1.95) & (c[:, 0] - cx < 1.1)
        r[f] = 15 + i
    q = (np.abs(c[:, 1]) < 2.7) & ((c[:, 2] > C.crete(np.clip(x, -32, 35)) + 0.55) | (c[:, 0] > 32.0)) & (C.quille(c) < 0.3)
    r[q] = np.where(c[q, 1] > 0, 7, 8)
    for i, (a, ray, cassee) in enumerate(C.TOLETS):
        k = np.linalg.norm(c - a.point(0.45), axis=1) < 0.6 * a.long + ray + 0.6
        m = np.zeros(len(c), bool)
        m[k] = (C._tolet(c[k], a, ray, cassee) < 0.25) & (a.situe(c[k])[0] > 0.16)
        r[m] = np.where(n[m, 2] > 0, 40, 80) + i                               # dessus et dessous de l'épine
    for s in (1, -1):
        o, m = _miroir(C.ECUBIER, s), _miroir(C.REGARD, s)
        z = (c - o) @ m
        l = np.linalg.norm(c - o - z[:, None] * m, axis=1)
        r[(l < 3.3) & (z < 1.4) & (z > -4.5)] = 60 + (s > 0)
        r[(l >= 3.3) & (l < 4.35) & (S.tore(c, o + 0.2 * m, m, 3.35, 0.95) < 0.25)] = 62 + (s > 0)
    return r


def _plans_corps():
    """Les ferrures, les écubiers et l'étambot connaissent leur plan : anneaux déroulés, faces droites."""
    r = plans_boite(100)
    for i, z in enumerate((42.0, 33.0)):
        r[15 + i] = plan_tore((C.POUPE + 0.14 * (z - 34) - 2.6, 0, z), (0, 0, 1), 1.25, 0.55)
    for s in (1, -1):
        o, m = _miroir(C.ECUBIER, s), _miroir(C.REGARD, s)
        r[62 + (s > 0)] = plan_tore(o + 0.2 * m, m, 3.35, 0.95)
    return r


def _dessous_tole(c, n):
    """Tôle et feuillard : 1 pour la face tournée vers la coque, 0 pour le dessus et les chants."""
    dehors = unitaire(S.pente(lambda p: C.situe(p)[0], c, 0.05))
    return ((n * dehors).sum(1) < -0.55).astype(int)


def _deborde(q, contour, epais, e=0.5):
    """Plan d'une tôle dont le chant est rabattu vers le dehors : aucune couture au bord, aucun pixel étiré."""
    g = np.column_stack([contour(q + [e, 0]) - contour(q - [e, 0]), contour(q + [0, e]) - contour(q - [0, e])])
    return q + unitaire(g + 1e-12) * np.maximum(epais, 0)[:, None]


def _plan_tole(p):
    d, q = U._tole_plan(p)
    return _deborde(q, U._contour_tole, 1.66 + U.leve(q) + 0.22 - d)


def _plan_feuillard(p):
    d, x, u = U._feuillard_plan(p)
    contour = lambda q: np.maximum(np.abs(q[:, 0]) - 1.3, np.maximum(1.0 - q[:, 1], q[:, 1] - 41.5))
    return _deborde(np.column_stack([x, u]), contour, U._appui(u) + 0.17 - d, 0.05)


def _dessous_seve(c, n):
    h, x, u = U._plan(c)
    return (h - U.appui(c, x, u) < -0.12).astype(int)


def _regions_cordage(c, n):
    """0 le cordage, 1 et 2 le dedans et le dehors de la ganse."""
    q = c - [0, 0, 0.9]
    l = np.hypot(q[:, 1], q[:, 2])
    r = np.where((q[:, 1] * n[:, 1] + q[:, 2] * n[:, 2]) < 0, 1, 2)
    return np.where((l < 1.75) & (c[:, 2] > -0.35), r, 0)


MOLAIRES_D = [(np.array([x, 0.2 * np.sin(x), z]), k) for x, z, k in ((21.6, -1.6, 1.75), (24.6, -2.2, 1.45), (27.3, -2.55, 1.6), (29.8, -2.6, 1.15), (31.9, -2.5, 0.95))]
MOLAIRES_G = [(np.array([x, 0, -0.35 - 0.03 * (x - 14)]), 0.62) for x in np.arange(14.5, 23, 1.35)]


# ---- pièces -------------------------------------------------------------------------------------------------------------
def recettes() -> dict[str, Recette]:
    j = lambda l: np.array([l, 0.0, 0.0])
    mb, R, V = K.detail_membre, Recette, sous_le_ventre
    pied = lambda z: lambda c, n: (c[:, 2] < z).astype(int)
    return {
        "corps": R(C.corps, *C.BOITE, 0.30, 4000, _regions_corps, "carapace", K.detail_corps, 1.0, {10: 0.5, 11: 0.7, 5: 0.9, 60: 0.6, 61: 0.6, **{k: 0.4 for k in range(20, 30)}},
                   projections=_plans_corps(), miettes=3),
        "tete": R(M.tete, (12, -13, 17), (33, 13, 37), 0.22, 380, lambda c, n: np.where(n[:, 0] < -0.25, 2, np.where(c[:, 1] > 0, 0, 1)), "tete", K.detail_tete, 0.9, {2: 0.3}),
        "mandibule": R(M.mandibule, (-3, -5, -11), (5, 4, 4), 0.14, 170, lambda c, n: (n[:, 0] < -0.1).astype(int), "mandibule", K.detail_mandibule, 1.2, {1: 0.35}),
        "oeil": R(M.pedoncule, (-6, -4, -4), (10, 4, 6), 0.14, 230, lambda c, n: np.where(c[:, 0] < -2.3, 2, (c[:, 0] < 3.0).astype(int)), "oeil", K.detail_oeil, 1.3, ote=(2,)),
        "antenne": R(M.antenne, (-2, -2, -2), (26, 18, 8), 0.12, 96, lambda c, n: ((c[:, 0] < 0.5) & (n[:, 0] < -0.35)).astype(int), "antenne", mb(M.ANTENNE, 0.01, 0, 0.3, 0.02), 0.8, {}, V, ote=(1,)),
        "cuisse": R(M.cuisse, (-4, -5, -9), (33, 5, 8), 0.20, 330, region_membre(M.R1, j(M.L1), M.R2 + 0.22), "patte", mb(M.AXE_1, M.R1, 1), 1.0, {1: 0.6, 2: 0.5}, V),
        "jambe": R(M.jambe, (-4, -4, -5), (28, 4, 7), 0.18, 270, region_membre(M.R2, j(M.L2), M.R3 + 0.2), "patte", mb(M.AXE_2, M.R2, 2), 1.0, {1: 0.8, 2: 0.5}, V),
        "griffe": R(M.griffe, (-3, -3, -4), (17, 3, 4), 0.13, 110, region_membre(M.R3), "ongle", mb(M.AXE_3, M.R3, 3, 0.5, 0.03), 1.0, {1: 0.8}, V),
        "aviron": R(M.aviron, (-3, -8, -4), (25, 8, 4), 0.16, 220, region_faces(M.AXE_A), "aviron", mb(M.AXE_A, M.R3, 4, 0.6, 0.03), 0.95),
        "bras_d": R(M.bras_droit, (-6, -12, -10), (34, 10, 14), 0.24, 600, region_membre(M.RB, j(M.LB), M.RP + 0.3), "patte", mb(M.AXE_B, M.RB, 5, 0.85, 0.07), 0.95, {1: 0.5, 2: 0.5}, V),
        "paume_d": R(M.paume_droite, (-6, -10, -15), (50, 10, 19), 0.26, 1160, region_membre(M.RP, M.CHARNIERE + [2, 0, 1.0], 6.2, M.AXE_P, M.GRAND), "pince",
                     mb(M.AXE_P, M.RP, 6, 0.95, 0.09, M.GRAND, MOLAIRES_D), 1.1, {1: 0.6, 2: 0.5}),
        "lame_d": R(M.lame_droite, (-6, -11, -14), (28, 11, 12), 0.20, 620, region_faces(M.AXE_H, M.GRAND), "lame", K.detail_lame(M.AXE_H, 3.1 * M.GRAND, M.GRAND), 1.15),
        "bras_g": R(M.bras_gauche, (-4, -6, -7), (27, 8, 9), 0.20, 420, region_membre(M.RBG, j(M.LBG), M.RPG + 0.22), "patte", mb(M.AXE_BG, M.RBG, 7, 0.75, 0.05), 0.9, {1: 0.5, 2: 0.5}, V),
        "paume_g": R(M.paume_gauche, (-4, -5, -6), (32, 5, 9), 0.18, 480, region_membre(M.RPG, M.CHARNIERE_G + [1.2, 0, 0.6], 3.2, M.AXE_PG), "pince",
                     mb(M.AXE_PG, M.RPG, 8, 0.7, 0.06, 1.0, MOLAIRES_G), 1.05, {1: 0.6, 2: 0.5}),
        "lame_g": R(M.lame_gauche, (-3, -3, -6), (18, 3, 5), 0.14, 190, region_membre(1.8), "lame", K.detail_lame(M.AXE_HG, 1.8), 1.0, {1: 0.7}, V),
        "queue": R(M.queue, (-6, -12, -19), (21, 12, 8), 0.24, 420, region_faces(M.AXE_Q), "queue", K.detail_queue, 0.85, {1: 0.4}),
        "tole": R(U.tole, (-26, 5, 34), (0, 31, 56), 0.16, 230, _dessous_tole, "tole", K.detail_tole, 1.2, {1: 0.3}, projections={0: _plan_tole, 1: lambda p: U._tole_plan(p)[1]}),
        "feuillard": R(U.feuillard, (-20, -3, 22), (-6, 33, 60), 0.15, 190, _dessous_tole, "feuillard", K.detail_feuillard, 1.0, {1: 0.25}, projections={0: _plan_feuillard, 1: lambda p: np.column_stack(U._feuillard_plan(p)[1:])}),
        "seve": R(U.seve, (-12, 12, 30), (6, 36, 52), 0.14, 260, _dessous_seve, "seve", K.detail_seve, 1.2, ote=(1,)),
        "balane": R(U.balane, (-1.6, -1.6, -0.8), (1.6, 1.6, 1.7), 0.05, 58, pied(-0.32), "balane", K.detail_balane, 1.9, ote=(1,)),
        "bernique": R(U.bernique, (-2.2, -2, -0.7), (2.2, 2, 1.5), 0.06, 34, pied(-0.32), "bernique", K.detail_bernique, 1.4, ote=(1,)),
        "anneau": R(U.anneau, (-4.3, -1.5, -4.3), (4.3, 1.5, 4.3), 0.10, 150, lambda c, n: ((c[:, 0] ** 2 + c[:, 2] ** 2) < 3.1 ** 2).astype(int), "anneau", K.detail_fer, 1.0),
        "cordage": R(U.cordage, (-2.6, -2.6, -14.5), (2.6, 2.6, 3.2), 0.12, 200, _regions_cordage, "cordage", K.detail_cordage, 1.0, cage=lambda p: U.cordage(p, 0.0)),
        "goemon": R(U.goemon, (-5, -2.5, -16.5), (5.5, 2.8, 1.5), 0.09, 190, lambda c, n: (n[:, 1] < 0).astype(int), "goemon", K.detail_goemon, 0.9,
                    projections={i: (lambda p: p[:, [0, 2]]) for i in (0, 1)}),
    }


# ---- passagers ------------------------------------------------------------------------------------------------------------
AMAS = (  # (x, u, côté, étendue, nombre, taille moyenne)
    (-19.0, 26.0, -1, 5.6, 8, 1.50), (-25.5, 31.0, 1, 2.8, 3, 1.15), (16.0, 25.0, -1, 4.0, 4, 1.25), (8.0, 34.0, 1, 3.6, 4, 1.20), (21.0, 11.5, 1, 2.8, 3, 1.05))
BERNIQUES = ((9.5, 14.0, -1, 1.15), (13.0, 17.5, -1, 0.85), (-3.0, 33.5, -1, 1.0), (16.5, 9.5, 1, 1.0))


def _pose_passager(rng, p, n, taille, enfonce=0.12):
    """Repère d'un passager collé à la coque : Z vers le dehors, tourné au hasard, à sa taille."""
    x = unitaire(np.cross(n, rng.normal(size=3)))
    return np.column_stack([x, np.cross(n, x), n]) * taille, p - enfonce * taille * n


def passagers():
    """Balanes en amas et berniques isolées, posées sur la vraie forme de la carapace."""
    rng = np.random.default_rng(K.GRAINE + 900)
    b, pris = [], []
    for x, u, s, e, n, t in AMAS:
        k = 0
        for _ in range(400):
            if k == n:
                break
            dx, du = rng.normal(0, e / 1.8, 2)
            r = t * rng.uniform(0.65, 1.35)
            p, m = U.sur_coque(x + dx, u + du, s)
            q, ok = S.touche(C.corps, p + 5 * m, -m, 9)
            if not ok[0] or any(np.linalg.norm(q[0] - c) < 0.92 * (r + rc) for c, rc in pris):
                continue
            g = unitaire(S.pente(C.corps, q, 0.5))[0]
            if g @ m[0] < 0.75:
                continue
            pris.append((q[0], r))
            b.append(_pose_passager(rng, q[0], g, r))
            k += 1
    l = []
    for x, u, s, r in BERNIQUES:
        p, m = U.sur_coque(x, u, s)
        q, ok = S.touche(C.corps, p + 5 * m, -m, 9)
        if not ok[0]:
            raise ValueError(f"bernique hors de la coque en {x}, {u}")
        l.append(_pose_passager(rng, q[0], unitaire(S.pente(C.corps, q, 0.8))[0], r, 0.05))
    return b, l


# ---- montage ----------------------------------------------------------------------------------------------------------------
SEGMENTS = {"cuisse": ("av", "ma", "mr", "ar"), "jambe": ("av", "ma", "mr", "ar"), "griffe": ("av", "ma", "mr"), "aviron": ("ar",)}
RANG = {"cuisse": 1, "jambe": 2, "griffe": 3, "aviron": 3}


def monte(processus=4, dossier=None) -> Montage:
    """Squelette, pièces posées et scènes d'ombre, prêts pour les textures."""
    m = Montage("crabe", ossature(), recettes(), dossier).realise(processus)
    for n in ("corps", "tole", "feuillard", "seve"):
        m.fixe(n, "corps")
    m.fixe("tete", "tete")
    for n in ("mandibule", "oeil", "antenne"):
        m.paire(n, n + "_{}")
    for n, pattes in SEGMENTS.items():
        m.paire(n, [f"patte_{p}_{{}}_0{RANG[n]}" for p in pattes])
    for c in "dg":
        for n, o in (("bras", "bras"), ("paume", "avant"), ("lame", "haut")):
            m.pose(f"{n}_{c}", f"pince_{c}_{o}")
    m.pose("queue", "abdomen")
    b, l = passagers()
    m.pose("balane", "corps", b)
    m.pose("bernique", "corps", l)
    r, centre, rc, noeud = _amarre()
    m.pose("anneau", "amarre_01", [(r, centre)])
    m.pose("cordage", "amarre_02", [(rc, noeud - 0.9 * rc[:, 2])])
    m.pose("goemon", "corps", [(A.tour((0, 0, 1), a) * k, C.TOLETS[i][0].point(0.30) + [0, 0, 0.6]) for i, a, k in ((7 + 1, 200, 0.85), (2, 14, 0.78))])
    # ombres : le corps entier pour ce qui ne bouge pas, les voisins directs pour un segment
    fixes = ("corps", "tole", "feuillard", "seve", "tete")
    m.ombre_monde("corps", fixes + ("mandibule", "balane", "bernique", "queue", "goemon"), fixes)
    p = lambda k, i: f"patte_{k}_g_0{i}"
    m.ombre_locale("cuisse", p("ma", 1), [("jambe", p("ma", 2))])
    m.ombre_locale("jambe", p("ma", 2), [("cuisse", p("ma", 1)), ("griffe", p("ma", 3))])
    m.ombre_locale("griffe", p("ma", 3), [("jambe", p("ma", 2))])
    m.ombre_locale("aviron", p("ar", 3), [("jambe", p("ar", 2))])
    for c in "dg":
        os_ = {n: f"pince_{c}_{o}" for n, o in (("bras", "bras"), ("paume", "avant"), ("lame", "haut"))}
        for n, autres in (("bras", ("paume",)), ("paume", ("bras", "lame")), ("lame", ("paume",))):
            m.ombre_locale(f"{n}_{c}", os_[n], [(f"{a}_{c}", os_[a]) for a in autres])
    for n, o in (("mandibule", "mandibule_g"), ("oeil", "oeil_g"), ("antenne", "antenne_g"), ("queue", "abdomen")):
        m.ombre_locale(n, o, monde="corps")
    m4 = lambda rot, o: np.block([[rot, np.reshape(o, (3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]])
    m.ombre_locale("anneau", m4(r, centre), monde="corps")
    m.ombre_locale("cordage", m4(rc, noeud - 0.9 * rc[:, 2]), monde="corps")
    m.ombre_locale("goemon")
    m.ombre_au_sol("balane", 0.02)
    m.ombre_au_sol("bernique", 0.02)
    return m.verifie()
