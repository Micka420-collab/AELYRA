"""La peau de Cindre : allègement, déroulé, planches cuites depuis la sculpture, masques et lumières.

    python -m tools.titans.cindre.peau [--pose arret|pas] [--cote 4096] [--triangles 320000] [--sans-planches]
    lit build/titans/cindre/brut_Peau_<pose>.npz, écrit piece_Peau_<pose>.npz et T_AEL_CIN_Loin_Peau_{BC,N,ORM}.png

Masques des sommets, les mêmes que ceux d'Ostrelle : R creux (0) et arêtes (1) ; V lichen et cendre ; B mer ; A lumière propre (braises, œil, gueule).
"""
from __future__ import annotations

import argparse
import time

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

from ..corps import patine as PA
from . import corps as C

pas, nuage, teinte, _vers = PA.pas, PA.nuage, PA.teinte, PA._vers
MER = 6.3                                                                # la mer dans le repère du corps, à l'arrêt du Môle
MASQUES = ("roc", "ao", "tete", "genou", "pattes", "relief")
t0 = time.time()


def dire(*a):
    print("[%5.1f s]" % (time.time() - t0), *a, flush=True)


def _sur(c, forme):
    return np.broadcast_to(teinte(c), forme).astype(np.float32).copy()


def chair(P, N, m):
    """(couleur, hauteur, rugosité, cendre, lumière) de la peau : un cuir de pachyderme, tanné par la chaleur, cendreux sur les rouleaux."""
    grand, moyen, petit, grain = nuage(P, (90.,) * 3, 3, 611), nuage(P, (26.,) * 3, 4, 613), nuage(P, (6.5,) * 3, 4, 617), nuage(P, (1.9,) * 3, 3, 619)
    creux, arete = pas(.60, .22, m["ao"] + .035 * m["relief"]), pas(-.6, .9, m["relief"]) * pas(.35, .8, m["ao"])
    c = _vers(_sur("#40362F", P.shape), teinte("#574F48"), pas(-.3, .5, grand + .5 * moyen))
    c = _vers(c, teinte("#63452F"), .50 * pas(.05, .6, moyen + .4 * petit - .2 * grand))
    c = _vers(c, teinte("#5A2C1B"), .46 * pas(-.05, -.8, N[:, 2]) * pas(-.4, .4, moyen))      # le ventre chauffe : brun rouge
    c = _vers(c, teinte("#8B8073"), .52 * arete * pas(-.5, .35, petit))
    c = _vers(c, teinte("#A39A8C"), .46 * pas(.30, .85, N[:, 2]) * pas(-.3, .4, petit + .5 * moyen))             # la cendre se pose
    coule = nuage(P, (2.8, 2.8, 52.), 3, 623)
    c = _vers(c, teinte("#2C2522"), .34 * pas(.10, .6, coule + .4 * moyen) * pas(.7, .2, np.abs(N[:, 2])))
    ecaille, clair = C.reseau(P)
    c = c * (1 + .24 * clair - .30 * ecaille)[:, None]
    c = _vers(c, teinte("#1F1815"), .70 * creux)
    # le mufle est de corne ; les lèvres et le bord des paupières, noirs
    Q = C.ANCRE + (P - C.POSEE) / C.ECHELLE
    bec = m["tete"] * pas(566., 612., Q[:, 0] + 5 * petit) * pas(338., 318., Q[:, 2])
    c = _vers(c, _vers(_sur("#6D6052", P.shape), teinte("#A08F74"), pas(-.2, .5, moyen + .5 * petit)), .80 * bec)
    c = _vers(c, teinte("#3A2E26"), .45 * bec * pas(.1, .6, nuage(P, (3., 3., 26.), 3, 631)))
    lumiere = np.zeros(len(P), np.float32)
    levre = np.abs(Q[:, 2] - _bouche(Q[:, 0]))
    dedans = m["tete"] * pas(526., 534., Q[:, 0]) * pas(3.4, 1.5, levre)
    c = _vers(c, teinte("#17100D"), .85 * dedans)
    souffle = nuage(P, (11., 11., 5.), 3, 651)                           # le feu n'est qu'au fond de la fente, par places
    braise = pas(.30, .05, m["ao"]) * m["tete"] * pas(2.3, .5, levre) * pas(536., 578., Q[:, 0]) * (.25 + .75 * pas(-.25, .35, souffle))
    for s in (-1, 1):
        d = np.linalg.norm((Q - (641, 13 * s, 313)) / (9, 5.0, 6.0), axis=1)
        c = _vers(c, teinte("#17100D"), .8 * pas(1.35, .95, d) * m["tete"])
        braise = np.maximum(braise, pas(1.0, .6, d) * pas(.45, .15, m["ao"]) * m["tete"])
    c = _vers(c, _vers(_sur("#7A1606", P.shape), teinte("#FF8A30"), pas(.25, .85, braise)), .95 * pas(.04, .30, braise))
    o = np.stack([Q[:, 0], np.abs(Q[:, 1]), Q[:, 2]], 1) - C.OEIL[:3]
    r = np.linalg.norm(o, axis=1)
    globe = pas(C.OEIL[3] + .8, C.OEIL[3] + .25, r) * m["tete"]
    rayon = np.hypot(o[:, 0] - 1.0, o[:, 2])
    c = _vers(c, teinte("#1A110C"), .8 * pas(15., 10., r) * m["tete"])
    iris = _vers(_sur("#FFB43A", P.shape), teinte("#D2460F"), pas(1.5, 5.2, rayon))
    iris = _vers(iris, teinte("#0E0805"), np.maximum(pas(1.25, .8, np.hypot((o[:, 0] - 1.0) * 2.4, o[:, 2] * .62)), pas(5.0, 6.2, rayon)))
    c = _vers(c, iris, globe)
    lumiere = np.maximum(.9 * braise, globe * pas(5.8, 4.0, rayon) * .75)
    # la mer au bas des pattes
    z = P[:, 2] - MER + 3.0 * moyen + 1.5 * petit
    mouille, algue, sel = pas(20., 6., z), pas(13., 4., z) * pas(-.5, .3, petit + .4 * grain), pas(36., 25., z) * pas(17., 23., z)
    c = _vers(c, teinte("#C9C2B2"), .40 * sel * pas(-.3, .5, petit))
    c = _vers(c, teinte("#2E3A22"), .74 * algue)
    c = c * (1 - .40 * mouille)[:, None]
    h = .14 * grain + .24 * petit - .42 * ecaille + .14 * coule * m["pattes"]
    rug = np.clip(.80 + .05 * petit - .10 * bec, .3, 1) * (1 - .55 * mouille)
    rug = rug * (1 - globe) + .12 * globe
    return c * (1 + .10 * petit + .07 * grain)[:, None], h, rug, .5 * pas(.30, .85, N[:, 2]), lumiere, mouille


def _bouche(x):
    t = (x - 530) / 120.0
    return 285.0 - 13.0 * (1 - pas(0, .55, t)) - 13.0 * pas(.78, 1.0, t)


def patiner(P, N, m):
    """Couleur, hauteur, rugosité, occlusion et masques (arêtes, lichen, mer, lumière) d'un lot de points."""
    c, h, rug, lic, lum, mer = chair(P, N, m)
    chaud = pas(-588., -606., P[:, 0]) * pas(.34, .12, m["ao"])          # entre les orgues de la massue, la chair rougeoie
    c, lum = _vers(c, teinte("#FF7A22"), .85 * chaud), np.maximum(lum, .8 * chaud)
    pied = pas(.25, .9, m["roc"])                                        # autour d'un prisme, la peau est brûlée et luisante
    c = _vers(c, teinte("#2A211C"), .6 * pied)
    return np.clip(c, .02, 1.0), h.astype(np.float32), np.clip(rug - .2 * pied, .1, 1), np.clip(.28 + .80 * m["ao"], 0, 1), np.stack([m["ao"], lic, mer, lum], 1).astype(np.float32)


def cuire(pose="arret", cote=4096, triangles=320_000, planches=True, piece="Peau"):
    """La pièce du jeu : maillage allégé, UV, et ses trois images. La pose ne change pas les images : elles se cuisent sur l'arrêt."""
    from ..oree import cuire as K
    from ..oree import habiller as H
    from ..oree import tete as T
    z = np.load(C.SORTIE / f"brut_{piece}_{pose}.npz")
    fV, fN, F0 = z["V"].astype(float), z["N"].astype(float), z["F"]
    fM = np.stack([z[k] for k in MASQUES], 1)
    k, F = K.alleger(fV, F0, None, triangles)
    V, N = fV[k], T.normales(fV[k], F)
    N0 = N.copy()
    for _ in range(2):
        N0 = T.normer(T.lissage(N0, *T.voisinage(F, len(V)), .6, 30))
    UV, metres, n = H.derouler(V, F, N0)
    dire(piece, len(F), "triangles,", n, "îlots, %.2f m par texel" % (metres / cote))
    masque = patiner(V, N, dict(zip(MASQUES, fM[k].T)))[4]
    np.savez(C.SORTIE / f"piece_{piece}_{pose}.npz", P=V.astype(np.float32), T=F, N=N[F].astype(np.float32), UV=UV.astype(np.float32), C=masque, metres=metres / cote)
    if not planches:
        return
    im, plein = PA.etaler(UV, np.concatenate([V[F], N[F]], 2), cote)
    vu = ndimage.binary_dilation(plein, iterations=5).ravel()
    i = np.flatnonzero(vu)
    a = im.reshape(-1, 6)[i].astype(np.float64)
    tan, det = _tangentes(V, F, UV)
    t = PA.etaler(UV, np.concatenate([np.repeat(tan[:, None], 3, 1), np.repeat(np.sign(det)[:, None, None], 3, 1)], 2), cote)[0].reshape(-1, 4)[i].astype(np.float64)
    BC, Nm, ORM, hh, NN = (np.zeros(s, np.float32) for s in ((cote * cote, 3), (cote * cote, 3), (cote * cote, 3), cote * cote, (len(i), 3)))
    Nm[:, 2] = 1
    arbre = cKDTree(fV)
    for d in range(0, len(i), 1_500_000):
        s = slice(d, d + 1_500_000)
        e, j = arbre.query(a[s, :3], k=4, workers=T.FILS)
        w = 1 / (e ** 2 + .05)
        w /= w.sum(1, keepdims=True)
        nf = T.normer((fN[j] * w[..., None]).sum(1))
        NN[s] = nf
        BC[i[s]], h, rug, ao, _ = patiner(a[s, :3], nf, dict(zip(MASQUES, (fM[j] * w[..., None]).sum(1).astype(np.float32).T)))
        hh[i[s]], ORM[i[s]] = h, np.stack([ao, rug, 0 * ao], 1)
    gy, gx = np.gradient(hh.reshape(cote, cote), metres / cote)
    bord = ndimage.binary_erosion(vu.reshape(cote, cote), iterations=2)
    n0 = T.normer(a[:, 3:])
    tt = T.normer(t[:, :3] - (t[:, :3] * n0).sum(1, keepdims=True) * n0)
    bi = np.cross(n0, tt) * np.where(t[:, 3:] < 0, -1, 1)
    nt = np.stack([(NN * tt).sum(1), -(NN * bi).sum(1), np.maximum((NN * n0).sum(1), .25)], 1)
    nt[:, 0] -= (gx * bord).ravel()[i] * nt[:, 2]
    nt[:, 1] -= (gy * bord).ravel()[i] * nt[:, 2]
    Nm[i] = T.normer(nt)
    ou = ndimage.distance_transform_edt(~vu.reshape(cote, cote), return_distances=False, return_indices=True)
    for nom, c in (("BC", BC), ("N", Nm * .5 + .5), ("ORM", ORM)):
        q = (np.clip(c.reshape(cote, cote, -1)[ou[0], ou[1]], 0, 1) * 255 + .5).astype(np.uint8)
        Image.fromarray(q).save(C.SORTIE / f"T_AEL_CIN_Loin_{piece}_{nom}.png", compress_level=4)
    dire(piece, "planches cuites, remplies à %.0f %%" % (100 * plein.mean()))


def _tangentes(V, F, UV):
    e1, e2, d1, d2 = V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]], UV[:, 1] - UV[:, 0], UV[:, 2] - UV[:, 0]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    tan = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / np.where(np.abs(det) < 1e-16, 1e-16, det)[:, None]
    return tan / np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9), det


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--pose", choices=("arret", "pas"), default="arret")
    a.add_argument("--cote", type=int, default=4096)
    a.add_argument("--triangles", type=int, default=320_000)
    a.add_argument("--sans-planches", action="store_true")
    o = a.parse_args()
    cuire(o.pose, o.cote, o.triangles, not o.sans_planches)


if __name__ == "__main__":
    main()
