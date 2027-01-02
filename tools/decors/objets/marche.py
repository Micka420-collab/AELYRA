"""Le marché : étals, présentoirs, balance, ardoise et séchoirs. Vides : les denrées viennent se poser dessus."""
from __future__ import annotations

import math

import numpy as np

from .. import drape
from ..catalogue import Produit, c_barre, c_boite, c_cylindre, objet
from ..formes import AO, VENT, courbe, joint, unit
from ..pieces import feu, galbe, nervure_section, rond


def velum(A, L, dos, barre, devant, zones, mou=1.030, tombant=0.24, graine=0, n_par=4):
    """Auvent cousu sur la traverse du dos, posé sur celle du milieu, passé par-dessus la barre avant d'où pend son
    lambrequin. `dos`, `barre`, `devant` : axes (y, z) des trois bois, qui le portent vraiment : rien ne traverse la toile."""
    k = len(zones)
    nc = k * n_par + 1
    x = np.linspace(-L / 2, L / 2, nc)
    # la toile est lacée sur le plat des traverses : deux rangs tenus sur chacune, elle ne pend qu'entre elles
    e = 0.0315
    tenu = [(dos[0] + 0.020, dos[1] + e), (dos[0] - 0.028, dos[1] + e), (barre[0] + 0.028, barre[1] + e), (barre[0] - 0.028, barre[1] + e), (devant[0], devant[1] + 0.022)]
    rangs, fixes = [tenu[0]], [0]
    for (a, za), (b, zb), n in zip(tenu, tenu[1:], (1, 6, 1, 4)):
        rangs += [(a + (b - a) * i / n, za + (zb - za) * i / n) for i in range(1, n + 1)]
        fixes.append(len(rangs) - 1)
    nl = len(rangs)
    G = np.zeros((nl, nc, 3))
    G[..., 0] = x
    G[..., 1:] = np.array(rangs)[:, None]
    Q = drape.tombe(G, tenus=[i * nc + j for i in fixes for j in range(nc)], ampleur=mou, pas=260, amorti=0.96, soupl=(0.0, 0.6, 3.0))
    lon = float(np.linalg.norm(np.diff(Q, axis=0), axis=2).sum(0).mean())
    libre = np.min([np.abs(Q[..., 1] - q[0]) for q in (dos, barre, devant)], axis=0)
    r = [A.tenture(Q, zones, lon, vent=0.30 * np.clip((libre - 0.085) / 0.30, 0, 1), teinte=0.5)]
    # lambrequin : chaque lé finit en langue, avec un plomb de cuivre au bout
    s = np.array([0, 0.055, 0.28, 0.52, 0.76, 1.0])
    f = (x + L / 2) / (L / k) % 1.0
    f[-1] = 1.0
    bas = tombant * (0.60 + 0.40 * np.sin(np.pi * np.clip(f, 0, 1)) ** 0.7)
    onde = 0.030 * np.sin(2 * np.pi * x / (L / k) * 0.5 + graine) + 0.018 * np.sin(5.3 * x + graine)
    V = np.zeros((len(s), nc, 3))
    V[..., 0] = x
    V[..., 1] = Q[-1, :, 1] - np.minimum(s / 0.055, 1)[:, None] * 0.0245 - s[:, None] * (0.010 + onde) - 0.02 * s[:, None] ** 2
    V[..., 2] = Q[-1, :, 2] - s[:, None] * bas
    pend = np.clip((s - 0.22) / 0.78, 0, 1)                 # il touche encore la barre sur ses premiers centimètres
    r.append(A.tenture(V, zones, tombant, vent=0.9 * pend[:, None] ** 1.3 * np.ones((1, nc)), teinte=0.5))
    for i in range(k):
        j = i * n_par + n_par // 2
        p = V[-1, j]
        r.append(A.tour([(0.0, -0.034), (0.0085, -0.026), (0.0095, -0.014), (0.004, 0.0), (0.0, 0.004)], "Metal:tole_c1", 6, v=(0.2, 0.5)).deplace(*p).masque(VENT, 0.9))
    return joint(r), Q, V


def suit(m, P, W):
    """Ce qui est cousu, noué ou posé sur une étoffe bouge avec elle : chaque point prend la souplesse du point d'étoffe le plus proche."""
    from scipy.spatial import cKDTree
    _, i = cKDTree(np.asarray(P, float).reshape(-1, 3)).query(m.v)
    m.c[:, VENT] = np.asarray(W, float).ravel()[i]
    return m


def velum_lourd(A, L, dos, barre, avant, appuis, zones, tombant=0.36, n_par=6, mou=1.030, creux=0.050, vent=-0.55, dechirures=3):
    """Auvent de grosse toile à voile : jeté sur sa traverse, tendu devant par une corde qui ploie entre ses appuis, l'ourlet
    effiloché. Rend le maillage, la grille tombée (lignes, colonnes, 3), sa souplesse au vent et la hauteur de la corde en x."""
    k = len(zones)
    nc = k * n_par + 1
    x = np.linspace(-L / 2, L / 2, nc)
    ap = np.sort(np.asarray(appuis, float))
    def corde_z(q):
        i = np.clip(np.searchsorted(ap, q) - 1, 0, len(ap) - 2)
        d = ap[i + 1] - ap[i]
        t = (q - ap[i]) / d
        return avant[1] - creux * d / 1.8 * 4 * np.clip(t * (1 - t), 0, None)
    zc = corde_z(x)
    n1, n2, n3 = 9, 9, 6
    un = np.ones(nc)
    p = [np.column_stack([x, a * un, b * un]) for a, b in ((dos[0] + 0.020, dos[1] + 0.034), (barre[0], barre[1] + 0.046))]
    p += [np.column_stack([x, (avant[0] - 0.003) * un, zc + 0.020]), np.column_stack([x, (avant[0] - 0.024) * un, zc - tombant])]
    G = np.concatenate([np.array([p[i] + (p[i + 1] - p[i]) * q / n for q in range(n)]) for i, n in enumerate((n1, n2, n3))] + [p[3][None]])
    d = np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1)
    d[:n1 + n2] *= mou
    U = np.concatenate([[0], np.cumsum(d)])
    plat = np.zeros_like(G)
    plat[..., 0], plat[..., 1] = x * 1.022, U[:, None]
    xs = np.linspace(-L / 2 - 0.05, L / 2 + 0.05, 30)
    fil = np.column_stack([xs, np.full(30, avant[0]), corde_z(xs)])
    vol = [drape.capsule((-L / 2 - 0.1, *barre), (L / 2 + 0.1, *barre), 0.040)] + [drape.capsule(fil[i], fil[i + 1], 0.0165) for i in range(29)]
    rc = n1 + n2
    tenus = [j for j in range(nc)] + [rc * nc + j for j in range(0, nc, n_par)]
    G[1:, :, 2] += A.r.normal(0, 0.0015, G[1:, :, 2].shape)
    Q = drape.tombe(G, tenus, plat, vol, pas=460, amorti=0.970, epais=0.004, vent=(0.12, vent, 0.0), soupl=(0.0, 0.5, 2.2))
    b = np.interp(np.arange(nc), np.arange(0, nc, 3), A.r.normal(0, 0.008, len(range(0, nc, 3)))) + A.r.normal(0, 0.0045, nc)
    Q[-1, :, 2] += b                                                                                    # l'ourlet ne finit jamais droit
    t = np.arange(len(U))
    W = np.where(t <= n1, 0.20 * np.sin(np.pi * t / n1), np.where(t <= rc, 0.24 * np.sin(np.pi * (t - n1) / n2), 0.0)) + np.clip((t - rc) / n3, 0, 1) ** 1.2 * 0.85
    W = np.repeat(np.maximum(W, 0)[:, None], nc, 1)
    N = unit(np.cross(np.gradient(Q, axis=0), np.gradient(Q, axis=1)))
    dehors = N * np.sign(N[n1 // 2, nc // 2, 2])                                                        # vers le ciel, puis vers la rue sur le pan qui tombe
    lis = list(A.r.permutation(np.arange(1, k))[:dechirures])
    r = []
    for i in range(k):
        a, c = i * n_par, (i + 1) * n_par + 1
        P, te = Q[:, a:c].copy(), A.u(0.12, 0.46)
        for cote, j, col in ((1, i, 0), (-1, i + 1, -1)):                                                # une couture qui a lâché s'ouvre en V et ses coins s'enroulent
            if j in lis:
                for h, o in ((-1, 0.030), (-2, 0.013)):
                    P[h, col] += [cote * o, 0, 0.35 * o] + dehors[h, a if col == 0 else c - 1] * 0.5 * o
        m = A.nappe(P, [zones[i]], U, teinte=te, vent=W[:, a:c], normales=N[:, a:c])
        r.append(m.masque(AO, lambda v: 0.72 + 0.28 * np.clip((v[:, 2] - (zc.min() - tombant)) / 0.12, 0, 1)))
        h0 = Q[-1, a:c] + unit(Q[-2, a:c] - Q[-1, a:c]) * 0.032
        if i not in lis and i + 1 not in lis and A.u() < 0.75:                                          # le rempli de l'ourlet, là où il tient encore
            e = dehors[-1, a:c] * 0.0024
            r.append(suit(A.nappe(np.stack([h0 + e, Q[-1, a:c] + e]), [zones[i]], np.array([0, 0.032]), teinte=max(te - 0.1, 0), normales=np.stack([N[-1, a:c]] * 2)), Q, W))
        for _ in range(int(A.r.integers(9, 15))):                                                       # les fils qui s'échappent
            j = A.u(a + 0.1, c - 1.1)
            o = Q[-1, int(j)] + (Q[-1, int(j) + 1] - Q[-1, int(j)]) * (j % 1)
            l, q = A.u(0.010, 0.046), A.r.normal(0, 0.28, 3) * [1, 1, 0.1]
            r.append(suit(A.tube([o + [0, 0, 0.004], o + 0.5 * l * (q * 0.6 - [0, 0, 1]), o + l * (q + A.r.normal(0, 0.2, 3) * [1, 1, 0] - [0, 0, 0.9])], [0.0011, 0.0009, 0.0004], zones[i], 3, haut=(1, 0, 0), teinte=te), Q, W))
    for i in range(1, k):                                                                               # coutures rabattues
        j, fin = i * n_par, len(U) - (2 if i in lis else 0)
        r.append(suit(A.ruban(Q[1:fin, j] + 0.0013 * dehors[1:fin, j], dehors[1:fin, j], 0.020, 0.0018, zones[i], bouts=False, teinte=0.25), Q, W))
    r.append(A.corde(fil, 0.0165, "Etoffe:corde1", 9, bouts=False, pas=0.09))
    for j in range(0, nc, n_par):                                                                       # chaque couture est liée à la corde
        o = np.array([x[j], avant[0], zc[j]])
        for s in (-1, 1):
            r.append(A.anneau(0.0235, 0.0032, "Etoffe:filin1", 10, 5).ry(90 + 14 * s).deplace(*(o + [0.006 * s, -0.001, 0.0015])))
    i0, j0 = 11, n_par * int(A.choix(3, 8)) + 2                                                         # une pièce cousue après un coup de vent
    g = Q[i0:i0 + 4, j0:j0 + 5] + dehors[i0:i0 + 4, j0:j0 + 5] * 0.0030
    r.append(suit(A.nappe(g, ["Etoffe:jute1"], U[i0:i0 + 4] - U[i0], teinte=0.30, normales=N[i0:i0 + 4, j0:j0 + 5]), Q, W))
    e = np.concatenate([g[0], g[1:, -1], g[-1, ::-1][1:], g[::-1, 0][1:]])
    r.append(suit(A.couture(e, (0, -0.55, 0.83), 0.020, 0.012, 0.0011, travers=0.35), Q, W))
    return joint(r), Q, W, corde_z


@objet("etal_marche", "Étal du marché", "marché", "Étal d'artisan ou de marchand : comptoir, tablette et auvent. Les denrées se posent dessus.",
       ("quatre montants en côtes, qui s'écartent vers le haut", "auvent à lés alternés cousus main, plombé d'écailles de cuivre", "treize encoches sur le montant de caisse : les dettes de la semaine"),
       ("auvent en pente vers le client, gardée", "tente ronde, écartée pour le quai : trop de prise au vent"), ("indigo", "garance", "ivoire"), 60000, 0.20)
def etal(A, v):
    A.finesse = 0.75
    L, P, zc = 2.30, 0.86, 0.90
    r = []
    mont = []
    for x in (-1, 1):
        for y, h in ((-1, 2.040), (1, 2.440)):
            ch = [(x * (L / 2 - 0.05), y * (P / 2 - 0.03), 0.0), (x * (L / 2 - 0.035), y * (P / 2 - 0.02), 0.9), (x * (L / 2 + 0.005), y * (P / 2 + 0.055), h)]
            r.append(A.nervure(0, 0.082, 0.096, 0.052, 0.060, ch, "equarri", 0.42, c=0.006))
            mont.append(ch)
    # plateau légèrement incliné vers le client, rebord devant
    inc = 5.0
    pl = [A.panneau(L + 0.10, P + 0.08, 0.034, "brut", 0.165, 0.004, 0.02), A.poutre((-L / 2 - 0.05, -P / 2 - 0.05, 0.016), (L / 2 + 0.05, -P / 2 - 0.05, 0.016), 0.072, 0.024, "equarri", 0.004, haut=(0, -1, 0), pas=0.8)]
    r.append(joint(pl).rx(inc).deplace(z=zc))
    for y in (-P / 2 + 0.05, P / 2 - 0.05):
        z = zc - 0.062 + math.sin(math.radians(inc)) * y
        r.append(A.poutre((-L / 2 + 0.02, y, z), (L / 2 - 0.02, y, z), 0.060, 0.088, "equarri", 0.006, pas=0.8, fleche=0.004))
    for x in (-L / 2 + 0.05, L / 2 - 0.05):
        r.append(A.poutre((x, -P / 2, 0.30), (x, P / 2, 0.30), 0.045, 0.070, "equarri", 0.005, pas=1.0))
    r.append(A.panneau(L - 0.06, P - 0.12, 0.024, "brut", 0.20, 0.010, 0.01).deplace(z=0.350))
    # jupe du comptoir : planches debout peintes, une plaque d'écaille battue au milieu
    c = {"indigo": "indigo", "garance": "brut", "ivoire": "ivoire"}[v]
    n = 9
    for i in range(n):
        x = -L / 2 + 0.16 + (L - 0.32) * (i + 0.5) / n
        r.append(A.planche(0.43 + A.u(-0.012, 0.012), (L - 0.32) / n - 0.008, 0.016, c, dessous=False).ry(90).rz(-90).deplace(x, -P / 2 + 0.004, 0.595))
    r.append(A.poutre((-L / 2 + 0.05, -P / 2 - 0.008, 0.40), (L / 2 - 0.05, -P / 2 - 0.008, 0.40), 0.050, 0.020, "brut", 0.003, haut=(0, -1, 0), pas=0.9))
    r.append(A.disque(0.135, "Metal:embleme", 26, bombe=0.014, bord=0.005).rx(90).deplace(0, -P / 2 - 0.014, 0.615))
    r += [A.clou((0.112 * math.cos(a), -P / 2 - 0.020, 0.615 + 0.112 * math.sin(a)), (0, -1, 0), 0.008, "c") for a in (0.8, 2.35, 3.93, 5.5)]
    # traverses hautes et auvent
    zd, zv = 2.43, 2.03
    r.append(A.poutre((-L / 2 - 0.12, P / 2 + 0.05, zd), (L / 2 + 0.12, P / 2 + 0.05, zd), 0.050, 0.055, "equarri", 0.005, pas=0.9))
    r.append(A.poutre((-L / 2 - 0.12, -P / 2 - 0.05, zv), (L / 2 + 0.12, -P / 2 - 0.05, zv), 0.050, 0.055, "equarri", 0.005, pas=0.9))
    zones = {"indigo": ["Etoffe:indigo1", "Etoffe:ivoire1"], "garance": ["Etoffe:garance1", "Etoffe:ivoire1"], "ivoire": ["Etoffe:ivoire1", "Etoffe:ivoire1"]}[v] * 5
    if v == "ivoire":
        zones[3] = zones[4] = "Etoffe:indigo1"
    # la barre avant de l'auvent est portée par deux jambes de force
    yb, zb = -0.47 - P / 2, zv - 0.075
    m, Q, V = velum(A, L + 0.30, (P / 2 + 0.05, zd), (-P / 2 - 0.05, zv), (yb, zb), zones[:9], graine=A.u(0, 6))
    r.append(m)
    r.append(A.poutre((-L / 2 - 0.17, yb, zb), (L / 2 + 0.17, yb, zb), 0.036, 0.036, "equarri", 0.005, pas=0.9))
    for x in (-L / 2 - 0.005, L / 2 + 0.005):
        r.append(A.nervure(0, 0.038, 0.046, 0.030, 0.034, [(x, -P / 2 - 0.02, zv - 0.44), (x, -P / 2 - 0.22, zv - 0.24), (x, yb + 0.01, zb - 0.01)], "equarri", 0.18, c=0.004))
        for y, z in ((P / 2 + 0.05, zd), (-P / 2 - 0.045, zv - 0.02)):
            r.append(A.ligature(r, (x, y, z), r=0.0105, n=3, cotes=5, bout=0.12, limite=0.075))
    # le montant de caisse et ses treize encoches
    f = A.coupe(mont[0], 0.082, 0.096, 0.052, 0.060)
    for k in range(13):
        h = 1.20 + 0.026 * k + (0.012 if k >= 5 else 0) + (0.012 if k >= 10 else 0)
        q = f(h)
        a, b = q[1], q[2]
        n_ = unit(np.array([(b - a)[1], -(b - a)[0], 0]))
        m0, m1 = np.array([*(a * 0.80 + b * 0.20), h]), np.array([*(a * 0.25 + b * 0.75), h + 0.006])
        r.append(A.ruban([m0 - 0.0010 * n_, m1 - 0.0010 * n_], n_, 0.006, 0.0014, "Bois:peint2", bouts=False).masque(0, 0.9))
    r.append(A.crochet(0.10, 0.0055).deplace(0.62, -P / 2 - 0.05, zv - 0.028))
    r.append(A.crochet(0.10, 0.0055).deplace(-0.38, -P / 2 - 0.05, zv - 0.028))
    corps = [c_boite(0, 0, 0, L, P, zc), c_boite(0, -0.16, zv - 0.02, L + 0.3, 0.05, 0.06)] + [c_barre((x * (L / 2 - 0.04), y * (P / 2), 0.9), (x * (L / 2), y * (P / 2 + 0.05), h), 0.045) for x in (-1, 1) for y, h in ((-1, 2.04), (1, 2.44))]
    return Produit(joint(r), corps, prises={"comptoir": [0, 0, zc + 0.02], "tablette": [0, 0, 0.365], "crochet_droit": [0.62, -P / 2 - 0.09, zv - 0.12], "crochet_gauche": [-0.38, -P / 2 - 0.09, zv - 0.12]})


@objet("etal_poisson", "Étal à poisson", "marché", "Vendre la pêche du jour ; le sel remplace la glace.",
       ("bac de cuivre battu, incliné pour que l'eau s'écoule", "lit de gros sel de quai", "rigole qui rend l'eau à la mer par un bec d'écaille"),
       ("bac de cuivre sur tréteaux, gardée", "charrette à poisson, gardée pour la charrette à bras"), ("a",), 11000, 0.30)
def etal_poisson(A, v):
    L, P = 1.72, 0.82
    r, inc = [], 11.0
    bac = []
    e = 0.012
    fond = A.plaque([(-L / 2, -P / 2), (L / 2, -P / 2), (L / 2, P / 2), (-L / 2, P / 2)], e, "Metal:tole_c1", 0.003)
    bac.append(fond)
    for a, b, d in (((-L / 2, -P / 2), (L / 2, -P / 2), (0, -1, 0)), ((-L / 2, P / 2), (L / 2, P / 2), (0, 1, 0)), ((-L / 2, -P / 2), (-L / 2, P / 2), (-1, 0, 0)), ((L / 2, -P / 2), (L / 2, P / 2), (1, 0, 0))):
        h = 0.105
        q = np.array([(*a, h / 2), (*(0.5 * (np.array(a) + b)), h / 2), (*b, h / 2)])
        bac.append(A.poutre(q[0], q[2], h, 0.010, "Metal:tole_c1", 0.003, haut=d, pas=0.6))
        n = max(8, round(np.linalg.norm(q[2] - q[0]) / 0.10))
        bac.append(A.tube(courbe([q[0] + [0, 0, h / 2], q[1] + [0, 0, h / 2 + 0.002], q[2] + [0, 0, h / 2]], 0.2), 0.013, "Metal:jonc_c1", 6, bouts=True))
    X, Y = np.meshgrid(np.linspace(-L / 2 + 0.012, L / 2 - 0.012, 26), np.linspace(-P / 2 + 0.012, P / 2 - 0.012, 14), indexing="ij")
    b = 0.5 * np.sin(5.1 * X + 1) * np.sin(6.3 * Y + 2) + 0.3 * np.sin(13 * X + 2.1 * Y) + 0.25 * np.sin(17 * Y - 4 * X)
    bac.append(A.nappe(np.dstack([X, Y, 0.052 + 0.014 * b + 0.03 * np.exp(-((Y - P / 2) / 0.2) ** 2)]), ["Etoffe:ivoire1"] * 4, np.linspace(0, L, 26), teinte=1.0))
    for _ in range(46):      # gros grains de sel
        t = A.u(0.010, 0.024)
        bac.append(A.bloc(t, t * A.u(0.8, 1.2), t, 0.002, matiere="Bois:peint2", pas=1, bossue=0.5, teinte=1.0).rx(A.u(0, 40)).rz(A.u(0, 90)).deplace(A.u(-0.47, 0.47) * L, A.u(-0.46, 0.46) * P, 0.050))
    bec = courbe([(L / 2 - 0.22, -P / 2 + 0.01, 0.012), (L / 2 - 0.22, -P / 2 - 0.07, 0.004), (L / 2 - 0.22, -P / 2 - 0.125, -0.030)], 0.03)
    bac.append(A.tube(bec, 0.024, "Metal:jonc_c1", 8, haut=(0, 0, 1)))
    r.append(joint(bac).rx(inc).deplace(z=0.80))
    for x in (-L / 2 + 0.24, L / 2 - 0.24):       # tréteaux en côtes croisées
        for y0, y1 in ((-0.36, 0.23), (0.36, -0.23)):
            z = 0.76 + math.tan(math.radians(inc)) * y1
            r.append(A.nervure(0, 0.070, 0.075, 0.055, 0.060, [(x + 0.028 * np.sign(y0), y0, 0), (x + 0.028 * np.sign(y0), 0.52 * y0 + 0.20 * y1, 0.40), (x + 0.028 * np.sign(y0), y1, z)], "equarri", 0.25, c=0.005))
        r.append(A.ligature(r, (x, 0.0, 0.485), r=0.0095, n=4, zone="Etoffe:corde2", cotes=5, bout=0.14, limite=0.11))
        r.append(A.poutre((x, -P / 2 + 0.03, 0.768 - 0.075), (x, P / 2 - 0.03, 0.768 + 0.075), 0.075, 0.050, "equarri", 0.005, pas=1.0))
    r.append(A.poutre((-L / 2 + 0.24, 0, 0.30), (L / 2 - 0.24, 0, 0.30), 0.045, 0.055, "equarri", 0.005, pas=0.7))
    return Produit(joint(r), [c_boite(0, 0, 0.55, L + 0.03, P + 0.02, 0.36), c_boite(-L / 2 + 0.24, 0, 0, 0.14, 0.76, 0.6), c_boite(L / 2 - 0.24, 0, 0, 0.14, 0.76, 0.6)], prises={"poissons": [0, 0, 0.87]})


@objet("presentoir", "Présentoir à gradins", "marché", "Trois marches pour fruits, pots et flacons.",
       ("gradins en écailles empilées", "bords relevés : le sol marche, rien ne doit rouler", "dos peint à l'indigo"),
       ("trois gradins à bords, gardée", "étagère verticale, gardée pour les boutiques"), ("a",), 34000, 0.0)
def presentoir(A, v):
    L, r = 1.05, []
    for k in range(3):
        y, z = -0.24 + 0.235 * k, 0.12 + 0.17 * k
        r.append(A.panneau(L, 0.235, 0.020, "brut", 0.12, 0.004, 0.006).deplace(0, y, z))
        r.append(A.poutre((-L / 2, y - 0.122, z + 0.016), (L / 2, y - 0.122, z + 0.016), 0.052, 0.014, "indigo", 0.003, haut=(0, -1, 0), pas=0.6))
    for x in (-L / 2 + 0.012, L / 2 - 0.012):
        c = [(-0.375, 0.0), (0.36, 0.0), (0.36, 0.555), (0.13, 0.555), (0.10, 0.385), (-0.10, 0.385), (-0.13, 0.215), (-0.34, 0.215)]
        r.append(A.plaque(c, 0.024, "Bois:large1" if x < 0 else "Bois:large2", 0.004).rx(90).rz(90).deplace(x, 0, 0))
    r.append(A.panneau(L, 0.52, 0.016, "indigo", 0.13, 0.005, 0.01).rx(90).deplace(0, 0.365, 0.33))
    return Produit(joint(r), [c_boite(0, 0, 0, L, 0.74, 0.17), c_boite(0, 0.11, 0.17, L, 0.50, 0.17), c_boite(0, 0.23, 0.34, L, 0.28, 0.24)], prises={"gradin_1": [0, -0.24, 0.135], "gradin_2": [0, -0.005, 0.305], "gradin_3": [0, 0.23, 0.475]})


@objet("balance", "Balance du quai", "marché", "Peser la pêche : personne n'y touche sans la saunière.",
       ("fléau en côte, un peu tordu, toujours juste", "deux plateaux d'écaille de tailles inégales", "poids en galets marqués d'un trait de cuivre"),
       ("balance à fléau sur pied, gardée", "peson à ressort, écartée : trop mécanique"), ("a",), 3300, 0.0)
def balance(A, v):
    r = [A.tour(galbe([(0.130, 0.0), (0.135, 0.018), (0.105, 0.034), (0.040, 0.050), (0.022, 0.085)], 0.02) + galbe([(0.020, 0.10), (0.016, 0.26), (0.020, 0.44), (0.030, 0.462)], 0.06) + [(0.018, 0.485), (0.0, 0.490)], "Metal:fonte_c1", 16, "miroir")]
    p = courbe([(-0.250, 0, 0.452), (-0.16, 0, 0.482), (0, 0, 0.470), (0.17, 0, 0.476), (0.250, 0, 0.440)], 0.04)
    x = np.linspace(-1, 1, len(p))
    r.append(A.tube(p, 0.0075 + 0.0065 * (1 - np.abs(x)), "Metal:jonc_c1", 7, bouts=True, haut=(0, 0, 1)))
    r.append(A.tube([(0, 0, 0.475), (0.004, 0, 0.55)], np.array([0.0055, 0.0015]), "Metal:jonc_c1", 5, bouts=True))
    for s, R, z in ((-1, 0.108, 0.150), (1, 0.092, 0.138)):
        o = np.array([s * 0.250, 0, 0.452 if s < 0 else 0.440])
        r.append(A.anneau(0.012, 0.0028, segments=8, cotes=4).deplace(*(o - [0, 0, 0.012])))
        for k in range(3):
            a = 2 * math.pi * k / 3 + 0.4
            r.append(A.corde([o - [0, 0, 0.022], o * [1, 1, 0] + [0.96 * R * math.cos(a), 0.96 * R * math.sin(a), z + 0.018]], 0.0028, "Etoffe:filin1", 4, pas=0.2))
        r.append(A.tour(galbe([(0.0, 0.0), (0.45 * R, 0.003), (0.85 * R, 0.012), (R, 0.026)], 0.03) + [(0.97 * R, 0.027), (0.80 * R, 0.0155), (0.42 * R, 0.0065), (0.0, 0.004)], "Metal:tole_c1", 18, "miroir").deplace(o[0], 0, z - 0.008))
    for k, (x, y, t) in enumerate(((0.165, -0.09, 0.052), (0.245, -0.125, 0.040), (0.112, -0.135, 0.032))):
        r.append(A.disque(t / 2, "Terre:bloc2", 10, bombe=0.62 * t, bord=0.0, teinte=0.3).deplace(x, y, 0.002))
        r.append(A.ruban([(x - 0.42 * t, y, 0.30 * t), (x - 0.2 * t, y, 0.57 * t), (x + 0.2 * t, y, 0.57 * t), (x + 0.42 * t, y, 0.30 * t)], (0, 0, 1), 0.10 * t, 0.0012, "Metal:feuillard_c1", bouts=False))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.13, 0.05), c_cylindre(0, 0, 0.05, 0.03, 0.44), c_cylindre(-0.25, 0, 0.13, 0.11, 0.05), c_cylindre(0.25, 0, 0.12, 0.10, 0.05)])


@objet("ardoise_etal", "Ardoise d'étal", "marché", "Prix du jour à la craie, effacés vingt fois.",
       ("cadre lié à la corde, sans un clou", "le dessin compte plus que le mot : on vend à des gens de partout", "l'éponge pend au bout d'une ficelle"),
       ("chevalet et ardoise pendue, gardées", "panneau peint, écartée : le prix change trop vite"), ("chevalet", "pendue"), 2000, 0.0)
def ardoise_etal(A, v):
    def cadre(zone, l=0.46, h=0.34):
        r = [A.plaque([(-l / 2, -h / 2), (l / 2, -h / 2), (l / 2, h / 2), (-l / 2, h / 2)], 0.012, zone, 0.002)]
        for s in (-1, 1):
            r.append(A.poutre((-l / 2 - 0.035, s * h / 2, 0.004), (l / 2 + 0.035, s * h / 2, 0.004), 0.032, 0.022, "brut", 0.003, haut=(0, 0, 1), pas=1.0))
            r.append(A.poutre((s * l / 2, -h / 2 - 0.035, 0.0), (s * l / 2, h / 2 + 0.035, 0.0), 0.032, 0.022, "brut", 0.003, haut=(0, 0, 1), pas=1.0))
        for x in (-1, 1):
            for y in (-1, 1):
                r.append(A.tours(-0.010, 0.0215, 0.0050, 2, 0.021, "Etoffe:filin1", 4, 7, bout=0).rx(90).rz(45 * x * y).deplace(x * l / 2, y * h / 2, 0.003))
        return joint(r)
    if v == "pendue":
        m = joint([cadre("Terre:ardoise1").rx(90).deplace(0, 0, -0.36)] + [A.corde([(0, 0, 0), (s * 0.12, 0, -0.085), (s * 0.23, 0, -0.17)], 0.0055, "Etoffe:corde1", 5, pas=0.1) for s in (-1, 1)] + [A.corde([(0.23, -0.012, -0.55), (0.236, -0.014, -0.63), (0.230, -0.014, -0.69)], 0.0025, "Etoffe:filin1", 4), A.bloc(0.045, 0.030, 0.034, 0.008, matiere="Terre:liege1", pas=1).deplace(0.230, -0.016, -0.725)])
        return Produit(m, [c_boite(0, 0, -0.55, 0.54, 0.04, 0.42)], pendu=True)
    r = [cadre("Terre:ardoise2", 0.50, 0.38).rx(78).deplace(0, -0.150, 0.62)]          # le cadre s'appuie devant les pieds
    for s in (-1, 1):
        r.append(A.nervure(0, 0.034, 0.040, 0.026, 0.030, [(s * 0.25, -0.24, 0), (s * 0.245, -0.16, 0.42), (s * 0.235, -0.045, 0.93)], "equarri", 0.4, c=0.004))
        r.append(A.nervure(0, 0.034, 0.040, 0.026, 0.030, [(s * 0.23, 0.25, 0), (s * 0.23, 0.13, 0.45), (s * 0.23, -0.02, 0.92)], "equarri", 0.4, c=0.004))
    r.append(A.poutre((-0.27, -0.030, 0.905), (0.27, -0.030, 0.905), 0.030, 0.030, "equarri", 0.004, pas=1.0))
    r.append(A.poutre((-0.27, -0.196, 0.372), (0.27, -0.196, 0.372), 0.060, 0.026, "equarri", 0.004, pas=1.0))
    r.append(A.corde([(0, -0.165, 0.36), (0.02, 0.0, 0.31), (0, 0.165, 0.36)], 0.0055, "Etoffe:corde1", 5, pas=0.08))
    return Produit(joint(r), [c_boite(0, 0, 0, 0.56, 0.52, 0.95)])


@objet("sechoir_poisson", "Séchoir à poissons", "marché", "Faire sécher la pêche au vent ; les poissons viennent du fil des objets.",
       ("deux chevalets en côtes croisées", "perches lisses, sans clou", "fils de lin déjà prêts, treize par perche"),
       ("deux chevalets et trois perches, gardée", "cadre fermé, écartée"), ("a",), 5900, 0.18)
def sechoir_poisson(A, v):
    L, r = 2.0, []
    for x in (-L / 2 + 0.15, L / 2 - 0.15):
        for s in (-1, 1):
            r.append(A.nervure(0, 0.058, 0.066, 0.036, 0.042, [(x + 0.022 * s, 0.52 * s, 0), (x + 0.022 * s, 0.24 * s, 0.86), (x + 0.022 * s, -0.09 * s, 1.92)], "equarri", 0.42, c=0.005))
        r.append(A.ligature(r, (x, 0.0, 1.65), r=0.0100, n=5, cotes=5, bout=0.18, limite=0.09))
        r.append(A.poutre((x - 0.05, -0.36, 0.72), (x - 0.05, 0.36, 0.72), 0.034, 0.045, "equarri", 0.004, pas=1.0))
    pr = {}
    for k, (y, z) in enumerate(((0.0, 1.745), (-0.262, 1.02), (0.262, 1.02))):
        ch = courbe([(-L / 2 - 0.10, y, z + 0.012), (0, y + 0.01, z - 0.012), (L / 2 + 0.10, y, z + 0.010)], 0.32)
        r.append(A.tube(ch, 0.0185, "Bois:fut1", 7, bouts=True, haut=(0, 0, 1), tour=0.4))
        for i in range(13):
            x = -0.70 + 1.40 * i / 12 + A.u(-0.012, 0.012)
            q = 0.075 + A.u(-0.012, 0.015)
            r.append(A.corde([(x, y - 0.019, z), (x, y, z + 0.0205), (x, y + 0.019, z), (x + 0.004, y + 0.004, z - q), (x, y - 0.019, z)], 0.0026, "Etoffe:filin1", 3, bouts=False, pas=0.05))
            pr[f"fil_{k + 1}_{i + 1}"] = [round(x, 3), y, round(z - q, 3)]
    return Produit(joint(r), [c_barre((x, 0.5 * s, 0), (x, -0.06 * s, 1.9), 0.04) for x in (-L / 2 + 0.15, L / 2 - 0.15) for s in (-1, 1)] + [c_barre((-1.1, y, z), (1.1, y, z), 0.03) for y, z in ((0, 1.745), (-0.262, 1.02), (0.262, 1.02))], prises=pr)
