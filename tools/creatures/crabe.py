"""Le Crabe de quille : squelette, pièces, matières et assemblage."""
from __future__ import annotations

import numpy as np

from personnages.maillage import unitaire

from . import arthropode as A
from . import crabe_coque as C
from . import crabe_membres as M

# pied au repos des pattes marcheuses de gauche, et inclinaison de l'ongle
PIEDS = {"av": ((41.0, 45.0), 14.0), "ma": ((9.0, 60.0), 16.0), "mr": ((-27.0, 55.0), 16.0)}
LONGS = (M.L1, M.L2, M.L3)
# pattes arrière de gauche : direction de chaque os, l'aviron levé hors de l'eau
AVIRON = ((-0.74, 0.62, 0.24), (-0.60, 0.46, 0.66), (-0.66, 0.42, 0.62))


def _miroir(v, s):
    return np.asarray(v, float) * [1, s, 1]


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
    return sq
