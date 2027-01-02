"""Les yeux d'Oréa : un globe fermé par côté, bombé sur l'iris comme une cornée mouillée, et sa planche peinte.

    python -m tools.titans.oree.oeil      écrit build/titans/oree/oeil.npz (les deux globes, mètres de la carte) et build/titans/oree/Oeil_{BC,N,ORM,eclat}.png
"""
import numpy as np
from PIL import Image
from scipy import ndimage

from . import tete as T
from tools.titans.corps import patine as PA
from .lieux import ici

pas, teinte = PA.pas, PA.teinte
COTE = 1024
IRIS = .5 * T.IRIS_R / T.OEIL_R                                          # rayon de l'iris dans la planche
PUPILLE = (.185, .205)                                                     # demi-largeur et demi-hauteur, en parts de l'iris


def planche(cote=COTE, graine=7):
    """Albédo, normale (DirectX), (occlusion, rugosité, 0) et part lumineuse de l'iris. Le haut de l'image est le haut de l'œil."""
    v, u = np.mgrid[0:cote, 0:cote].astype(np.float32)
    x, y = (u + .5) / cote - .5, .5 - (v + .5) / cote
    r, a = np.hypot(x, y) / IRIS, np.arctan2(y, x)
    plat = lambda *c: np.stack([np.asarray(q, np.float64).ravel() * np.ones(cote * cote) for q in c], 1)
    bruit = lambda m, o, g, *c: PA.nuage(plat(*c), (float(m),) * 3, o, g).reshape(cote, cote)
    ca, sa = np.cos(a), np.sin(a)
    # fibres : un bruit sur le cylindre des angles, très étiré vers le centre, un peu tordu
    tors = .10 * bruit(.5, 3, 11, x / IRIS, y / IRIS, 0)
    c2, s2 = np.cos(a + tors), np.sin(a + tors)
    fib = bruit(.055, 3, graine, c2, s2, r * .09)
    gros = bruit(.20, 3, graine + 1, c2, s2, r * .22)
    cryptes = pas(.18, .55, bruit(.16, 2, graine + 2, c2, s2, r * .55)) * pas(.42, .55, r) * pas(.95, .75, r)
    c = np.ones((cote, cote, 3), np.float32) * teinte("#C8690C")
    f = lambda c, t, k: c * (1 - k[..., None]) + teinte(t) * k[..., None]
    c = f(c, "#F0971A", .70 * pas(.74, .34, r + .10 * gros))               # le tour de la pupille, doré
    c = f(c, "#F8B44A", .40 * pas(.10, .55, fib) * pas(.95, .45, r))
    c = f(c, "#843A0A", .66 * pas(.05, .55, -fib + .4 * gros))
    c = f(c, "#6B2C08", .70 * cryptes)
    collerette = np.exp(-((r - .50 - .05 * gros) / .035) ** 2)
    c = f(c, "#FFD083", .26 * collerette)
    c = f(c, "#5A2208", .80 * pas(.74, .97, r + .05 * gros))               # l'iris s'assombrit vers son bord
    c = f(c, "#3A1606", .62 * pas(.10, .95, y / IRIS + .08 * gros))          # la paupière haute fait de l'ombre : le bas de l'iris reste le plus vif
    limbe = pas(.86, .98, r) * pas(1.16, 1.02, r)
    c = f(c, "#150804", .94 * limbe)
    # blanc de l'œil : brun ambré, veiné, plus sombre vers les angles
    blanc = pas(1.0, 1.10, r)
    bl = np.ones((cote, cote, 3), np.float32) * teinte("#70431F")
    n1 = bruit(.30, 4, graine + 5, x / IRIS, y / IRIS, 1.0)
    veine = pas(.90, .985, 1 - np.abs(bruit(.34, 4, graine + 6, x / IRIS, y / IRIS, 3.0)))
    bl = f(bl, "#A06E3C", .50 * pas(-.1, .6, n1))
    bl = f(bl, "#6E1E12", .55 * veine * pas(1.0, 1.35, r))
    bl = f(bl, "#2A150C", .85 * pas(1.35, 2.0, r))
    c = c * (1 - blanc[..., None]) + bl * blanc[..., None]
    pup = np.hypot(x / IRIS / PUPILLE[0], y / IRIS / PUPILLE[1]) + .03 * gros
    noir = pas(1.10, .97, pup)
    c = c * (1 - noir[..., None]) + teinte("#050302") * noir[..., None]
    # le relief ne touche pas la cornée : elle reste un miroir ; seul le blanc est à peine bosselé
    h = ndimage.gaussian_filter(n1 * blanc, 2) * .5
    gy, gx = np.gradient(h)
    n = np.stack([-gx * 1.2, -gy * 1.2, np.ones_like(h)], 2)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    rug = .045 + .10 * blanc
    orm = np.stack([1 - .35 * limbe, rug, 0 * r], 2)
    eclat = (1 - blanc) * (1 - noir) * (1 - .9 * limbe) * (.45 + .55 * pas(.95, .35, r))
    o8 = lambda q: (np.clip(q, 0, 1) * 255 + .5).astype(np.uint8)
    return o8(c), o8(n * .5 + .5), o8(orm), o8(eclat)


def globes():
    """Les deux yeux d'un seul maillage : P (carte, m), T, N (m,3,3), UV (m,3,2), côté de chaque triangle."""
    E = T.echine()
    P, F, N, U, C = [], [], [], [], []
    n = 0
    for cote in (1, -1):
        V, f, uv, c, ax = T.oeil(E, cote)
        M = T.vers_carte(V + c)
        nn = T.vers_carte(V / np.linalg.norm(V, axis=1, keepdims=True)) - T.vers_carte(np.zeros((1, 3)))
        nn = T.normales(M, f)
        u = uv[f].copy()
        m = f.max(1) == len(V) - 1                                       # au dos du globe, la planche continue hors de l'iris
        u[m] = np.where(u[m] > 1.2, .5, u[m])
        P.append(M), F.append(f + n), N.append(nn[f]), U.append(np.clip(u, 0, 1)), C.append(np.full(len(f), cote))
        n += len(M)
    return {"P": np.concatenate(P), "T": np.concatenate(F), "N": np.concatenate(N), "UV": np.concatenate(U), "cote": np.concatenate(C)}


if __name__ == "__main__":
    g = globes()
    c = (g["P"].min(0) + g["P"].max(0)) / 2
    v = ((g["P"][g["T"][:, 1]] - g["P"][g["T"][:, 0]]) * 0 + np.cross(g["P"][g["T"][:, 1]] - g["P"][g["T"][:, 0]], g["P"][g["T"][:, 2]] - g["P"][g["T"][:, 0]]))
    dehors = 0
    for s in (1, -1):
        q = g["cote"] == s
        m = g["P"][g["T"][q]].mean((0, 1))
        dehors += ((g["P"][g["T"][q]].mean(1) - m) * v[q]).sum(1).clip(0).astype(bool).sum()
    print("faces vers le dehors : %.1f %%" % (100 * dehors / len(g["T"])))
    np.savez(ici("oeil.npz"), **g)
    for k, im in zip(("BC", "N", "ORM", "eclat"), planche()):
        Image.fromarray(im).save(ici(f"Oeil_{k}.png"))
    print(len(g["T"]), "triangles")
