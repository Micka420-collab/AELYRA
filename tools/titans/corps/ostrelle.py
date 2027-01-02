"""Ostrelle, de la sculpture à la version de jeu.

    python -m tools.titans.corps.ostrelle              toute la chaîne : une vingtaine de minutes, aucun calcul de plus de deux
    python -m tools.titans.corps.ostrelle --grossier   la même, en petit, en trois minutes (écrase la grande : à relancer ensuite)
    python -m tools.titans.corps.ostrelle --etape cuire --etape planches

Étapes : sculpter, jeu, cuire, planches. Sorties dans build/titans/corps/ostrelle/, en mètres, repère de Blender :

    {dos,corps,plaques}_{0..3}.npz
        P (n,3)  T (m,3)  N (m,3,3)  UV (m,3,2 ; v vers le haut)  tangente (m,3,4 ; le signe de la bitangente en dernier)
        matiere (m) : 0 carapace, 1 peau, 2 corne, 3 sève, 4 œil    piece (m) : ce qu'est ce triangle, voir PIECES
        vu (n) : nombre de directions, sur 160, d'où rien ne cache le sommet
        plaques : os (n), indice dans noms_os ; corps : poids (n,4) et poids_os (n,4) ; dos : tout suit l'os « dos »
    T_AEL_OST_{Dos,Corps}_{BC,N,ORM,M}.png       « Dos » habille dos ; « Corps » habille corps et plaques
        N : tangentes MikkTSpace, vert inversé (DirectX)    ORM : occlusion, rugosité, 0
        M : mousse et replats, sève, usure des arêtes, hauteur
    fiche.json, infos.json (texels par mètre)

PIECES
    dos      10000 + 1000 · bande + scutelle ; 2001..2010 faîtière d'une lame ; 2100 cristaux d'ambre ; 3001..3010 les lames, d'avant en arrière
    corps    1 tronc, 2 cou, 3 tête, 4 queue ; 10..15 les pattes, dans l'ordre de PATTES
    plaques  3011, 3012 les deux lames de la queue ; 4000 à 4199 écus du casque ; 4200, 4201 le bec ; 4300, 4301 les cornes ;
             4390 pavage du front, 4391 arcades, 4400 les yeux ; 5000 à 5999 cou et queue ; 6000 le balancier ; 7000 genoux ; 8000 griffes
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import time

import numpy as np

from . import jeu, vue
from .squelette import squelette

RACINE = Path(__file__).resolve().parents[3]
TRAVAIL = RACINE / "build/titans/corps"
SORTIE = TRAVAIL / "ostrelle"
FILS = vue.FILS


BUDGETS = {"dos": (220_000, 70_000, 20_000, 5_000), "corps": (130_000, 45_000, 14_000, 4_000), "plaques": (60_000, 20_000, 6_000, 1_500)}
PAS = {"dos": 1.05, "corps": 1.45, "plaques": 0.95}


def lancer(*arg, entree=None) -> str:
    """Un des programmes de native/titans, en douceur : la machine est partagée."""
    nom, reste = arg[0], [str(a) for a in arg[1:]]
    r = subprocess.run(["nice", "-n", "10", str(vue.outil(nom)), *reste], input=entree, capture_output=True, text=True, cwd=RACINE)
    if r.returncode:
        raise RuntimeError(f"{nom} {' '.join(reste)} : {r.returncode}\n{r.stderr}")
    return r.stdout


# ================================================================ découpe : à quelle planche appartient un triangle
def majorite(v, T):
    a, b, c = v[T[:, 0]], v[T[:, 1]], v[T[:, 2]]
    return np.where(b == c, b, a)


HAUTS = (404, 306, 205, 106, 4, -99, -256, -344, -430)                   # bords arrière des bandes, comme dans ostrelle.hpp


def decoupe_dos(m: jeu.Maille):
    """Étiquette et densité de texture de chaque triangle de la carapace."""
    nf, _ = jeu.normales_faces(m.P, m.T)
    x, y, z = m.P[m.T].mean(1).T
    s, q = m.dehors[m.T].mean(1), majorite(m.piece, m.T)
    bande = q >= 10000
    k = np.where(bande, (q - 10000) // 1000, np.digitize(-x, [-v for v in HAUTS]))
    loc = np.where(bande, (q - 10000) % 1000, 0)
    loc = loc - 50 * ((loc >= 50) & (y > 0))
    lab = k * 4 + (y > 0) + 2 * (bande & (loc > 5))                      # le dos et la jupe d'une bande, bâbord et tribord
    lab = np.where(s < -0.2, 100 + k * 2 + (y > 0), lab)                 # dessous de lèvre
    lab = np.where((q >= 3000) & (q < 3100), 320 + (q - 3000) * 2 + (nf[:, 1] > 0), lab)
    lab = np.where((q >= 2000) & (q < 2100), 300 + (q - 2000), lab)
    lab = np.where((k == 2) & bande & (nf[:, 0] < -0.5) & (np.abs(y) < 124) & (z > 398), 210, lab)
    f = (np.abs(x) / 208) ** 4.5 + (np.abs(y) / 150) ** 4.5
    return np.where((f < 1.02) & (z > 400) & (z < 425) & ((nf[:, 2] > 0.7) | (np.abs(z - 413) < 5)), 200 + (z > 413), lab), None


def densite_dos(lab):
    d = np.ones(len(lab))
    d[(lab >= 100) & (lab < 200)] = 0.55
    d[lab == 200], d[lab == 201], d[lab == 210], d[lab >= 320] = 0.13, 0.25, 1.6, 1.35          # sous la ville ; la collerette et les lames, qu'on voit de près
    return d


def _angle(P, ligne, dehors):
    """Angle autour d'une ligne d'axe : 0 vers `dehors`, ±pi à l'opposé."""
    ligne = np.asarray(ligne, float)
    meilleur, ang = np.full(len(P), np.inf), np.zeros(len(P))
    for a, b in zip(ligne, ligne[1:]):
        u = b - a
        l = np.linalg.norm(u)
        u /= l
        v = P - (a + np.clip((P - a) @ u, 0, l)[:, None] * u)
        d = (v ** 2).sum(1)
        e1 = dehors - np.dot(dehors, u) * u
        e1 /= np.linalg.norm(e1)
        t = np.arctan2(v @ np.cross(u, e1), v @ e1)
        s = d < meilleur
        meilleur[s], ang[s] = d[s], t[s]
    return ang


OS = squelette("ostrelle")
PAR_NOM = {o.nom: o for o in OS}
PATTES = ("avant_g", "avant_d", "milieu_g", "milieu_d", "arriere_g", "arriere_d")


def decoupe_corps(m: jeu.Maille):
    nf, _ = jeu.normales_faces(m.P, m.T)
    c = m.P[m.T].mean(1)
    x, y, z = c.T
    q = majorite(m.piece, m.T)
    lab, ang = q * 10, np.zeros(len(q))
    lab = np.where(q == 1, 10 + np.digitize(x, (-216, 0, 216)), lab)
    lab = np.where(q == 3, 30 + (y > 0), lab)
    for piece, prefixe in ((2, "cou"), (4, "queue")):
        s = q == piece
        l = [o for o in OS if o.nom.startswith(prefixe + "_")]
        ang[s] = _angle(c[s], [l[0].tete] + [o.queue for o in l], np.array([0, 0, -1.0]))
    for i, nom in enumerate(PATTES):
        s = q == 10 + i
        cu, ti, pi = (PAR_NOM[f"{k}_{nom}"] for k in ("cuisse", "tibia", "pied"))
        ang[s] = _angle(c[s], [cu.tete, ti.tete, pi.tete, pi.queue], np.array([0, 1.0 if nom.endswith("g") else -1.0, 0]))
        lab[s & (nf[:, 2] < -0.8) & (z < -7)] = 200 + i
    return lab, ang


def densite_corps(lab):
    d = np.ones(len(lab))
    d[(lab >= 10) & (lab < 20)] = 0.82
    d[(lab >= 30) & (lab < 40)] = 1.45
    d[lab >= 200] = 0.35
    return d


def decoupe_plaques(m: jeu.Maille):
    nf, _ = jeu.normales_faces(m.P, m.T)
    c = m.P[m.T].mean(1)
    s, q, o = m.dehors[m.T].mean(1), majorite(m.piece, m.T), m.os[m.T[:, 0]]
    lab, ang = q * 4 + 100_000 * o, np.zeros(len(q))
    plate = ((q >= 4000) & (q < 4200)) | ((q >= 5000) & (q < 6000)) | ((q >= 7000) & (q < 8000))
    lab = np.where(plate & (s < -0.2), lab + 1, lab)
    cote = ((q >= 3000) & (q < 3100)) | (q == 6000)
    lab = np.where(cote, lab + (nf[:, 1] > 0), lab)
    lab = np.where((q >= 4200) & (q < 4210), lab + 2 * (c[:, 1] > 0), lab)
    for i in (0, 1):                                                     # une corne est un tube : fendu en dessous, vers la nuque
        t = q == 4300 + i
        if not t.any():
            continue
        axe = np.array(CORNES[i])
        ang[t] = _angle(c[t], axe, np.array([0.3, 0.6 if i == 0 else -0.6, 1.0]))
    return lab, ang


CORNES = (((674, 27, 407), (644, 43, 428), (606, 62, 442), (562, 81, 449), (516, 97, 450), (474, 107, 449), (440, 111, 455)),
          ((674, -27, 407), (646, -42, 429), (612, -59, 445), (576, -74, 456), (544, -83, 466)))


def densite_plaques(lab):
    q, dessous = lab % 100_000 // 4, lab % 4 == 1
    d = np.ones(len(lab))
    d[(q >= 4000) & (q < 4300)] = 1.5
    d[(q >= 4300) & (q < 4400)] = 1.1
    d[(q >= 5000) & (q < 6000)] = 0.9
    d[q >= 8000] = 1.3
    plate = ((q >= 4000) & (q < 4200)) | ((q >= 5000) & (q < 6000)) | ((q >= 7000) & (q < 8000))
    d[plate & dessous] = 0.4
    return d


# ================================================================ poids d'os de la peau
def os_durs(m: jeu.Maille):
    """Chaque sommet de la peau à son os, sans partage, et la distance sur laquelle le partage se fera."""
    P, q = m.P, m.piece
    noms = ["dos"] + [o.nom for o in OS if o.nom.split("_")[0] in ("cou", "tete", "machoire", "queue", "cuisse", "tibia", "pied", "griffes")]
    num = {n: i for i, n in enumerate(noms)}
    W, sigma = np.zeros((len(P), len(noms))), np.full(len(P), 24.0)
    tete = np.array(PAR_NOM["tete"].tete, float)
    axe = np.array(PAR_NOM["tete"].queue) - tete
    axe /= np.linalg.norm(axe)
    chef = q == 3
    a, b = (P - tete) @ axe, (P - tete) @ np.array([-axe[2], 0, axe[0]])
    for prefixe, piece, large in (("cou", 2, 15.0), ("queue", 4, 13.0)):
        l = [o for o in OS if o.nom.startswith(prefixe + "_")]
        s = np.flatnonzero((q == piece) | (chef & (a < -34) if piece == 2 else False))
        pts = np.array([l[0].tete] + [o.queue for o in l], float)
        qui = np.zeros(len(s), int)
        for k in range(len(l)):                                          # au-delà du plan qui coupe l'angle de deux os, on change d'os
            u = pts[k + 1] - pts[k]
            u /= np.linalg.norm(u)
            v = u if k == 0 else u + (pts[k] - pts[k - 1]) / np.linalg.norm(pts[k] - pts[k - 1])
            qui[(P[s] - pts[k]) @ v > 0] = k + 1
        W[s, [0 if k == 0 else num[l[k - 1].nom] for k in qui]] = 1
        sigma[s] = large * np.interp(np.abs(P[s, 0]), (470, 700), (1.5, 0.8 if prefixe == "cou" else 0.45))
    s = chef & ~(a < -34)
    bouche = np.interp(a, (38, 46, 55, 68, 84, 100, 116, 137, 155), (-11, -16, -20.5, -22.5, -21.5, -19, -17.6, -19.2, -26.5))
    bas = s & (a > 44) & (b < bouche)
    W[s, num["tete"]] = 1
    W[bas], W[bas, num["machoire"]] = 0, 1
    sigma[s] = np.interp(a[s], (-34, 0, 40), (12, 5, 3.5))
    for i, nom in enumerate(PATTES):
        s = np.flatnonzero(q == 10 + i)
        cu, ti, pi = (PAR_NOM[f"{k}_{nom}"] for k in ("cuisse", "tibia", "pied"))
        h, k, c = (np.array(o.tete, float) for o in (cu, ti, pi))
        u1, u2 = (k - h) / np.linalg.norm(k - h), (c - k) / np.linalg.norm(c - k)
        X = P[s]
        genou, cheville = (X - k) @ (u1 + u2), (X - c) @ (u2 + np.array([0, 0, -1.0]))
        hanche = np.clip((h[2] + 44 - X[:, 2]) / 60, 0, 1)
        hanche = hanche * hanche * (3 - 2 * hanche)
        haut = genou <= 0
        W[s[haut], 0], W[s[haut], num[cu.nom]] = 1 - hanche[haut], hanche[haut]
        milieu = ~haut & (cheville <= 0)
        W[s[milieu], num[ti.nom]] = 1
        pied = ~haut & ~milieu
        doigts = pied & (X[:, 0] - c[0] > 38) & (X[:, 2] < 18)
        W[s[pied & ~doigts], num[pi.nom]] = 1
        W[s[doigts], num[f"griffes_{nom}"]] = 1
        sigma[s] = np.interp(X[:, 2], (-10, 10, 26, 60, 120, 160, 210, 290), (4, 6, 9, 13, 16, 18, 18, 24))
    W[(q == 1)] = 0
    W[(q == 1), 0] = 1
    sigma[q == 1] = 26
    vide = W.sum(1) < 0.5
    W[vide, 0] = 1
    return noms, W, sigma


def tourner(axe, angle):
    x, y, z = np.asarray(axe, float) / np.linalg.norm(axe)
    c, s = np.cos(angle), np.sin(angle)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) * c + s * K + (1 - c) * np.outer((x, y, z), (x, y, z))


def poser(angles: dict, montee=0.0) -> dict:
    """Une pose : {os: (tangage, lacet, roulis) en degrés} dans le repère du monde, à l'articulation. Rend {os: (R, t)}."""
    R, t = {}, {}
    for o in OS:
        r = np.eye(3)
        for axe, d in zip(((0, 1, 0), (0, 0, 1), (1, 0, 0)), angles.get(o.nom, (0, 0, 0))):
            r = tourner(axe, np.radians(d)) @ r
        a = np.array(o.tete, float)
        if o.parent is None:
            R[o.nom], t[o.nom] = r, a - r @ a + [0, 0, montee]
        else:                                                            # x' = Rp (r (x - a) + a) + tp
            R[o.nom], t[o.nom] = R[o.parent] @ r, R[o.parent] @ (a - r @ a) + t[o.parent]
    return {o.nom: (R[o.nom], t[o.nom]) for o in OS}


def deformer(z: dict, pose: dict) -> dict:
    """Un maillage de jeu (npz) dans une pose : mélange linéaire, comme dans le moteur."""
    noms = [str(n) for n in z["noms_os"]]
    P, T, N = z["P"].astype(float), z["T"], z["N"].astype(float)
    if "poids" in z:
        w, o = z["poids"], z["poids_os"]
    else:
        w, o = np.ones((len(P), 1)), (z["os"] if "os" in z else np.zeros(len(P), int))[:, None]
    R, t = np.stack([pose[n][0] for n in noms]), np.stack([pose[n][1] for n in noms])
    M, b = np.einsum("vk,vkij->vij", w, R[o]), np.einsum("vk,vki->vi", w, t[o])
    N = np.einsum("mcij,mcj->mci", M[T], N)
    return {**z, "P": np.einsum("vij,vj->vi", M, P) + b, "N": N / np.linalg.norm(N, axis=2, keepdims=True)}


# ================================================================ cristaux : des prismes francs
def prismes():
    """Les bouquets d'ambre : (P, T, N par coin, U en mètres, planche, coin déplié)."""
    P, T, N, U, comp, coin = [], [], [], [], [], []
    nv = nc = 0
    for i, l in enumerate(lancer("sculpter", "cristaux").split("\n")):
        v = np.array(l.split(), float)
        if len(v) < 14:
            continue
        pied, axe, u, w, haut, r = v[:3], v[3:6], v[6:9], v[9:12], v[12], v[13]
        ang = np.arange(6) * np.pi / 3
        rayon = lambda h: r * (0.9 + 0.1 * h / haut) / np.cos(np.pi / 6)
        epaule = haut - 0.62 * r
        anneau = lambda h: pied + axe * h + rayon(h) * (np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * w)
        P += [*anneau(0.0), *anneau(epaule), pied + axe * haut]
        cote, pointe = rayon(epaule), np.hypot(0.62 * r, r)
        for k in range(6):
            q = (k + 1) % 6
            uv = {"a": (k * cote, 0), "b": ((k + 1) * cote, 0), "c": ((k + 1) * cote, epaule), "d": (k * cote, epaule), "e": ((k + 0.5) * cote, epaule + pointe)}
            som = {"a": k, "b": q, "c": 6 + q, "d": 6 + k, "e": 12}
            ide = {"a": k, "b": k + 1, "c": 8 + k, "d": 7 + k, "e": 14 + k}
            for tri in ("abc", "acd", "dce"):
                X = np.array([P[nv + som[s]] for s in tri])
                n = np.cross(X[1] - X[0], X[2] - X[0])
                T.append([nv + som[s] for s in tri]), U.append([uv[s] for s in tri]), coin.append([nc + ide[s] for s in tri])
                N.append(np.repeat((n / np.linalg.norm(n))[None], 3, 0)), comp.append(i)
        nv += 13
        nc += 20
    P, T, N, U = np.array(P), np.array(T), np.array(N), np.array(U, float)
    m = P[T].mean(1)
    dehors = (N[:, 0] * (m - m.reshape(-1, 18, 3).mean(1).repeat(18, 0))).sum(1)
    assert (dehors > 0).all(), "un cristal est retourné"
    return P, T, N, U, np.array(comp), np.array(coin)


# ================================================================ yeux : deux calottes lisses, leur propre morceau d'image
OEIL, RAYON_OEIL = np.array([735.04, 45.0, 367.30]), 6.0                 # Corps::OEILC dans le repère du monde, à bâbord


def yeux():
    """Les globes : (P, T, N par coin, U en mètres, planche, coin déplié). Carte polaire : la pupille au milieu, sans couture devant."""
    tours, n = np.radians([0, 7, 14, 22, 31, 41, 53, 67, 82, 97, 112]), 28
    P, T, U, N, comp, coin = [], [], [], [], [], []
    for i, cote in enumerate((1, -1)):
        e, a = np.array([0, cote, 0.0]), np.array([1.0, 0, 0])
        b, c = np.cross(e, a), OEIL * [1, cote, 1]
        t = np.r_[0, np.repeat(tours[1:], n)]
        f = np.r_[0, np.tile(np.arange(n), len(tours) - 1) * 2 * np.pi / n]
        d = np.cos(t)[:, None] * e + np.sin(t)[:, None] * (np.cos(f)[:, None] * a + np.sin(f)[:, None] * b)
        u = RAYON_OEIL * t[:, None] * np.stack([np.cos(f), np.sin(f)], 1)
        tri = [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)]
        for j in range(len(tours) - 2):
            for k in range(n):
                p, q = 1 + j * n + k, 1 + j * n + (k + 1) % n
                tri += [(p, p + n, q + n), (p, q + n, q)]
        tri = np.array(tri)
        P.append(c + RAYON_OEIL * d), N.append(d[tri]), U.append(u[tri]), T.append(tri + i * len(d)), coin.append(tri + i * len(d)), comp.append(np.full(len(tri), i))
    P, T, N, U, comp, coin = (np.concatenate(x) for x in (P, T, N, U, comp, coin))
    nf, _ = jeu.normales_faces(P, T)
    assert ((nf * N[:, 0]).sum(1) > 0).all(), "un œil est retourné"
    return P, T, N, U, comp, coin


# ================================================================ étapes
def sculpter(grossier=False):
    TRAVAIL.mkdir(parents=True, exist_ok=True)
    for nom, pas in PAS.items():
        print("  " + lancer("sculpter", "maille", nom, pas * (2.2 if grossier else 1), TRAVAIL / f"{nom}.bin", FILS).strip())
    peau = vue.lire(TRAVAIL / "corps.bin")                               # les paupières font un mètre d'épaisseur : elles sont sculptées trois fois plus fin, puis cousues
    for cote in (1, -1):
        c, f = OEIL * [1, cote, 1], TRAVAIL / "paupiere.bin"
        lancer("sculpter", "maille", "corps", 1.0 if grossier else 0.5, f, FILS, *(c - 18), *(c + 18))
        peau = jeu.greffer(peau, vue.lire(f), c, 13.5, 1.6 if grossier else 1.0)
        f.unlink()
    vue.ecrire(TRAVAIL / "corps.bin", peau)
    print("  " + lancer("vu", 48 if grossier else 160, 2.0 if grossier else 1.0, *(TRAVAIL / f"{n}.bin" for n in PAS)).strip().replace("\n", "\n  "))


def marges(nom, P, piece):
    """De combien un mouvement peut découvrir une partie cachée."""
    x, y = P[:, 0], np.abs(P[:, 1])
    if nom == "dos":
        return np.full(len(P), 9.0)
    if nom == "plaques":
        return np.where((piece >= 5000) & (piece < 6000), 10.0, 5.0)
    hanche = np.minimum(np.minimum(np.abs(x - 432), np.abs(x)), np.abs(x + 432)) < 135
    return np.where((hanche & (y > 80)) | (np.abs(x) > 440), 26.0, 8.0)


def attention(nom, m: jeu.Maille):
    """Combien de triangles chaque endroit mérite (poids des normales dans la simplification), et combien de petit relief on lui retire (0 à 1)."""
    x, y, z = m.P.T
    pas_ = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))
    cache = 0.35 + 0.65 * pas_(0, 26, m.vu * 1.0)                        # ce qu'on ne voit que de peu d'endroits se contente de peu
    if nom == "dos":                                                     # la ville : on marche au bord, on lève les yeux vers la collerette
        f = ((np.abs(x) / 208) ** 4.5 + (np.abs(y) / 150) ** 4.5) ** (1 / 4.5)
        pres = pas_(1.22, 1.06, f) * pas_(372, 396, z)
        mur = pas_(255, 215, np.abs(x)) * pas_(150, 100, np.abs(y)) * pas_(404, 410, z)
        w = 0.25 + 0.25 * np.maximum(pres, mur) + 0.1 * (m.matiere == 2)
        return np.where(m.dehors < -0.2, 0.15, w) * cache, 0.45 + 0.55 * mur
    if nom == "corps":
        d = np.minimum(np.linalg.norm(m.P - OEIL, axis=1), np.linalg.norm(m.P - OEIL * [1, -1, 1], axis=1))
        chef, cou = pas_(600, 640, x), pas_(478, 520, x)
        w = 0.25 + 0.20 * cou + 0.15 * chef + 1.6 * pas_(17, 9, d) + 0.10 * pas_(70, 25, z) * (1 - cou)
        return w * cache, (1 - 0.75 * chef) * pas_(9, 20, d)
    chef = (m.piece >= 4000) & (m.piece < 4400)                          # le visage d'abord ; les genoux, vastes et lisses, se contentent de peu
    w = np.select([chef & (m.dehors < -0.2), chef & (x > 625), chef, m.dehors < -0.2, m.piece >= 8000, m.piece >= 7000, (m.piece >= 5000) & (x > 0)], [0.12, 0.55, 0.38, 0.08, 0.22, 0.14, 0.24], 0.18)
    return w * cache, np.where(chef, 0.7, 1.0)


MURAILLE = 10_000                                                        # triangles réservés à la face de la collerette qui regarde la ville


def muraille(m):
    """La face de la collerette qui regarde la ville : on se promène à son pied, ses strates sont taillées dans les triangles."""
    x, y, z = m.P.T
    return (x > 198) & (x < 223) & (np.abs(y) < 123) & (z > 405)


def reduire(nom, m, cible, mini):
    """Calme le petit relief, simplifie, balaie les miettes, puis efface les facettes : bascules, plis rabattus, calage sur les vraies normales."""
    poids, force = attention(nom, m)
    large = int(cible * 1.02)                                            # ce que le ménage mangera
    if nom == "dos":                                                     # la muraille d'abord, seule ; puis le reste, sans y toucher
        u = muraille(m)
        m = jeu.apaiser(jeu.apaiser(m, 7, np.where(u, 0, force)), 2, 1.0 * u)
        m = jeu.alleger(m, len(m.T) - u[m.T].all(1).sum() + MURAILLE, poids_normale=np.where(u, 0.5, poids), verrou=~u)
        m = jeu.alleger(m, large, poids_normale=attention(nom, m)[0], verrou=muraille(m))
    else:
        m = jeu.alleger(jeu.apaiser(m, {"corps": 10, "plaques": 4}[nom], force), large, poids_normale=poids)
    aire = 12.0 if nom == "plaques" else 60.0
    m = jeu.basculer(jeu.ecraser(jeu.basculer(jeu.miettes(m, mini, aire))), 6)
    for tours in (6, 3):
        m = jeu.basculer(jeu.caler(m, tours, calage(nom, m), {"corps": 0.9, "plaques": 0.5, "dos": 0.4}[nom]), 4)
    m = jeu.basculer(jeu.defroisser(m), 3)
    m = m.garder(jeu.volets(m.T))
    if len(m.T) > cible:
        m = jeu.miettes(jeu.basculer(jeu.alleger(m, cible, poids_normale=attention(nom, m)[0]), 3), mini, aire)
    m.P[:, 2] = aplomb(nom, m.P)
    return m


def calage(nom, m):
    """Où les facettes peuvent se caler : partout, sauf sur le plateau, sa muraille et les arêtes vives des plaques."""
    if nom == "corps":
        return 1.0
    if nom == "plaques":
        return np.where(np.abs(m.dehors) < 0.35, 0.4, 1.0)
    f = (np.abs(m.P[:, 0]) / 208) ** 4.5 + (np.abs(m.P[:, 1]) / 150) ** 4.5
    return np.where((f < 1.25) | muraille(m), 0.0, np.where(np.abs(m.dehors) < 0.35, 0.3, 0.8))


def aplomb(nom, P):
    """La hauteur exacte là où la marche et la ville l'exigent : l'adoucissement arrondit les angles rentrants de quelques décimètres."""
    x, y, z = P[:, 0], np.abs(P[:, 1]), P[:, 2]
    if nom != "dos":                                                     # la semelle, à plat
        return np.where(z < -8.2, -10, z) if nom == "corps" else np.maximum(z, -10)
    dans = (np.abs(x) / 208) ** 4.5 + (y / 150) ** 4.5 < 0.973            # à un mètre en dedans du bord
    z = np.where(dans & ((x > -105) | (y > 111)), np.minimum(z, 407.5), z)
    return np.where(dans & (x < -107) & (y < 109), np.minimum(z, 419.5), z)


def legere(nom, cible):
    """Du maillage du sculpteur au niveau 0 découpé et mis à plat."""
    f = TRAVAIL / f"{nom}.bin"
    m = jeu.Maille.lue(vue.lire(f), np.fromfile(f"{f}.vu", np.uint16))
    n0 = len(m.T)
    if nom == "plaques":                                                 # les globes du sculpteur laissent la place aux calottes de yeux()
        m = m.garder((m.matiere[m.T] != 4).all(1))
    m = jeu.cacher(m, marges(nom, m.P, m.piece), 5.0 if nom == "plaques" else 8.0)
    n1 = len(m.T)
    mini, petit = (16, 90.0) if nom == "plaques" else (60, 700.0)
    m = reduire(nom, m, cible, mini)
    lab, ang = globals()[f"decoupe_{nom}"](m)
    comp, coin, lab = jeu.planches(m, lab, ang, petit, mini)
    aire = jeu.normales_faces(m.P, m.T)[1]
    k = comp.max() + 1
    garde = (np.bincount(comp, minlength=k) > 6)[comp]                   # restes de deux triangles dos à dos
    if not garde.all():
        lab = lab[garde]
        m = m.garder(garde)
        comp = np.unique(comp[garde], return_inverse=True)[1]
        coin = np.unique(coin[garde], return_inverse=True)[1].reshape(-1, 3)
    avant = comp.max() + 1
    comp, coin, U, retournes, doubles = jeu.deplier(m, comp, coin)
    d = globals()[f"densite_{nom}"](lab)
    b, nb = jeu.bords(m.T, len(m.P))
    print(f"  {nom} : {n0} triangles sculptés, {n1} visibles, {len(m.T)} au niveau 0 ; {avant} planches, {comp.max() + 1} sans pli ({retournes} triangles retournés à plat, {doubles:.0f} m² encore doubles) ; {nb} arêtes de bord ; {aire.sum():.0f} m²")
    return m, comp, coin, U * d[:, None, None], lab


def ecrire(nom, niveau, P, T, N, UV, sommets, noms_os):
    """Un niveau : `sommets` tient tout ce qui se lit par sommet ; matière et plaque passent aux triangles à la majorité."""
    tg, n = jeu.tangentes(P, T, N, UV)
    nul = np.linalg.norm(n, axis=2) < 0.99                               # Blender rend une normale nulle quand deux faces s'annulent
    n[nul] = N[nul] / np.linalg.norm(N[nul], axis=1, keepdims=True)
    nul = np.linalg.norm(tg[..., :3], axis=2) < 0.5
    u = np.cross(n[nul], np.where(np.abs(n[nul][:, 2:]) < 0.9, [[0, 0, 1.0]], [[1.0, 0, 0]]))
    tg[nul, :3] = u / np.linalg.norm(u, axis=1, keepdims=True)
    s = dict(sommets)
    np.savez_compressed(SORTIE / f"{nom}_{niveau}.npz", P=P.astype(np.float32), T=T.astype(np.int32), N=n.astype(np.float32), UV=UV.astype(np.float32), tangente=tg.astype(np.float32),
                        matiere=majorite(s.pop("matiere"), T).astype(np.uint8), piece=majorite(s.pop("piece"), T).astype(np.int32), noms_os=np.array(noms_os), **s)


def finir(nom, P, T, N, UV, texel, sommets, noms_os, comp=None, entier=None):
    """Écrit le niveau 0, puis les trois suivants. `entier` : les pièces du sculpteur, quand le dernier niveau se refait à partir d'elles."""
    ecrire(nom, 0, P, T, N, UV, sommets, noms_os)
    plis = None
    if "poids" in sommets:                                               # la peau garde ses boucles aux articulations : un poids mal rendu coûte comme une bosse
        rang = {"dos": 0, "tete": 1, "machoire": 2, "cuisse": 3, "tibia": 4, "pied": 5, "griffes": 6}
        r = np.array([rang[x.split("_")[0]] if x.split("_")[0] in rang else 7 + int(x.split("_")[1]) % 3 for x in noms_os])
        plis = np.zeros((len(P), 10))
        np.add.at(plis, (np.arange(len(P))[:, None], r[sommets["poids_os"]]), sommets["poids"] * 1.0)
    for i, (u, t, n, uv) in enumerate(jeu.niveaux(P, T, N, UV, BUDGETS[nom][1:4 if entier is None else 3], plis, texel), 1):
        ecrire(nom, i, P[u], t, n, uv, {k: v[u] for k, v in sommets.items()}, noms_os)
    if entier is not None:
        e = jeu.esquisser(entier, BUDGETS[nom][3], famille, soin)
        e.P[:, 2] = aplomb(nom, e.P)
        u, n, uv = jeu.habiller(e, P, T, N, UV, comp, sommets["piece"])
        ecrire(nom, 3, e.P, e.T, n, uv, {**{k: v[u] for k, v in sommets.items()}, "piece": e.piece, "matiere": e.matiere, "vu": e.vu.astype(np.uint8)}, noms_os)


def famille(p):
    """Au dernier niveau : le casque d'un bloc, le bec et chaque corne à part, les plaques d'un même os ensemble."""
    return np.where((p >= 4200) & (p < 4391), p, np.where(p < 4000, 3000, np.where(p < 5000, 4000, p // 1000)))


def soin(p):
    return 2.2 if 4000 <= p < 5000 else 1.3 if p < 4000 or p == 6000 else 0.8


def faire_jeu(grossier=False):
    SORTIE.mkdir(parents=True, exist_ok=True)
    cote = 1024 if grossier else 4096
    essais = 3 if grossier else 10
    cristaux, globes = prismes(), yeux()
    fait = {nom: legere(nom, BUDGETS[nom][0] - {"dos": len(cristaux[1]), "corps": 0, "plaques": len(globes[1])}[nom]) for nom in PAS}
    commun = lambda m: {"matiere": m.matiere, "piece": m.piece, "vu": m.vu.astype(np.uint8)}
    # ---- la carapace, avec ses cristaux
    m, comp, coin, U, lab = fait["dos"]
    pp, pt, pn, pu, pc, pk = cristaux
    P, T = np.concatenate([m.P, pp]), np.concatenate([m.T, pt + len(m.P)])
    UV, texel = jeu.ranger(np.concatenate([U, pu * 1.6]), np.concatenate([coin, pk + coin.max() + 1]), np.concatenate([comp, pc + comp.max() + 1]), cote, essais=essais)
    N = np.concatenate([jeu.normales_coins(m.P, m.T, coin), pn])
    ajout = {"matiere": 3, "piece": 2100, "vu": np.where(np.arange(len(pp)) % 13 < 6, 0, 160)}          # treize sommets par cristal, le pied d'abord : enterré
    finir("dos", P, T, N, UV, cote / texel, {k: np.r_[v, np.broadcast_to(ajout[k], len(pp)).astype(v.dtype)] for k, v in commun(m).items()}, ["dos"])
    facettes("dos", np.r_[np.zeros(len(m.T), int), np.full(len(pt), 2)])
    infos = {"texels_par_metre_dos": texel, "cote": cote}
    # ---- la peau et les plaques, dans la même image
    (a, ca, ka, ua, _), (b, cb, kb, ub, _), (gp, gt, gn, gu, gc, gk) = fait["corps"], fait["plaques"], globes
    lots = [(ua, ka, ca), (ub, kb, cb), (gu * 6.0, gk, gc)]
    base = np.cumsum([[0, 0]] + [[k.max() + 1, c.max() + 1] for _, k, c in lots], 0)
    UV, texel = jeu.ranger(np.concatenate([u for u, _, _ in lots]), np.concatenate([k + i for (_, k, _), (i, _) in zip(lots, base)]), np.concatenate([c + j for (_, _, c), (_, j) in zip(lots, base)]), cote, essais=essais)
    noms, W, sigma = os_durs(a)
    o, w = jeu.quatre(jeu.diffuser(a.P, a.T, W, sigma))
    finir("corps", a.P, a.T, jeu.normales_coins(a.P, a.T, ka), UV[:len(a.T)], cote / texel, {**commun(a), "poids": w.astype(np.float32), "poids_os": o.astype(np.uint8)}, noms)
    facettes("corps", np.ones(len(a.T), int))
    P, T, N = np.concatenate([b.P, gp]), np.concatenate([b.T, gt + len(b.P)]), np.concatenate([jeu.normales_coins(b.P, b.T, kb), gn])
    tete = b.noms.index("tete")
    ajout = {"matiere": 4, "piece": 4400, "vu": np.where(np.abs(gp[:, 1]) < np.abs(gp[:, 1]).min() + 0.01, 0, 160), "os": tete}         # le bord du globe est dans l'orbite
    entier = jeu.Maille.lue(vue.lire(TRAVAIL / "plaques.bin"), np.fromfile(TRAVAIL / "plaques.bin.vu", np.uint16))
    entier = entier.garder((entier.matiere[entier.T] != 4).all(1))
    finir("plaques", P, T, N, UV[len(a.T):], cote / texel, {k: np.r_[v, np.broadcast_to(ajout[k], len(gp)).astype(v.dtype)] for k, v in {**commun(b), "os": b.os.astype(np.uint8)}.items()}, b.noms,
          np.r_[cb, gc + cb.max() + 1], entier)
    facettes("plaques", 10 + np.r_[b.os[b.T[:, 0]], np.full(len(gt), tete)])
    infos["texels_par_metre_corps"] = texel
    (SORTIE / "infos.json").write_text(json.dumps(infos, indent=1))


def facettes(nom, champ):
    """Les triangles du niveau 0, comme `sculpter cuire` les lit."""
    z = np.load(SORTIE / f"{nom}_0.npz")
    m = len(z["T"])
    coins = np.concatenate([z["P"][z["T"]], z["N"], z["tangente"], z["UV"]], 2).astype("<f4")
    r = np.zeros(m, np.dtype([("champ", "<i4"), ("c", "<f4", (3, 12))]))
    r["champ"], r["c"] = champ, coins
    r.tofile(TRAVAIL / f"facettes_{nom}.bin")


# ================================================================ cuisson
def cuire(grossier=False, essai=None):
    """Les images. `essai` : un côté plus petit que celui du rangement, pour juger avant la vraie cuisson."""
    cote = essai or json.loads((SORTIE / "infos.json").read_text())["cote"]
    morceaux = max(1, (cote // 1024) ** 2 // 2)
    for image, noms in (("Dos", ("dos",)), ("Corps", ("corps", "plaques"))):
        brut, tri = TRAVAIL / f"cuisson_{image}.raw", TRAVAIL / f"triangles_{image}.bin"
        octets = [(TRAVAIL / f"facettes_{n}.bin").read_bytes() for n in noms]
        tri.write_bytes(np.int32(sum(map(len, octets)) // 148).tobytes() + b"".join(octets))
        brut.unlink(missing_ok=True)
        with open(brut, "wb") as f:
            f.truncate(cote * cote * 13)
        for i in range(morceaux):
            print(f"  {image} " + lancer("sculpter", "cuire", tri, cote, brut, cote * i // morceaux, cote * (i + 1) // morceaux, FILS).strip())
        images(image, brut, cote)
        brut.unlink()


def images(image, brut, cote):
    """Du brut aux quatre PNG ; hors des planches, chaque texel prend la valeur du plus proche."""
    from PIL import Image
    from scipy import ndimage
    b = np.fromfile(brut, np.uint8).reshape(cote, cote, 13)
    plein = b[..., 12] > 0
    i, j = ndimage.distance_transform_edt(~plein, return_distances=False, return_indices=True)
    b = b[i, j]
    for nom, c in (("BC", slice(0, 3)), ("N", slice(3, 6)), ("ORM", slice(6, 9)), ("M", slice(9, 13))):
        Image.fromarray(np.ascontiguousarray(b[..., c])).save(SORTIE / f"T_AEL_OST_{image}_{nom}.png", compress_level=4)
    print(f"  T_AEL_OST_{image}_BC, N, ORM, M : {cote}², {100 * plein.mean():.1f} % de texels utiles")


# ================================================================ relire, montrer
def charger(niveau=0) -> dict:
    return {n: dict(np.load(SORTIE / f"{n}_{niveau}.npz")) for n in PAS}


def cartes():
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    return [tuple(np.asarray(Image.open(SORTIE / f"T_AEL_OST_{i}_{c}.png"))[..., :3] for c in ("BC", "N", "ORM")) for i in ("Dos", "Corps")]


def a_voir(z: dict) -> list:
    """Les trois maillages, liés à leurs cartes, pour vue.composer."""
    return [{**z["dos"], "carte": 0}, {**z["corps"], "carte": 1}, {**z["plaques"], "carte": 1}]


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--grossier", action="store_true", help="tout en petit : pour vérifier la chaîne")
    a.add_argument("--etape", action="append", choices=("sculpter", "jeu", "cuire"), help="une étape seulement (répétable)")
    a.add_argument("--essai", type=int, help="côté des images d'une cuisson d'essai, par exemple 2048")
    o = a.parse_args()
    for nom, f in (("sculpter", sculpter), ("jeu", faire_jeu), ("cuire", cuire)):
        if o.etape and nom not in o.etape:
            continue
        t = time.time()
        print(f"{nom} :", flush=True)
        f(o.grossier, **({"essai": o.essai} if nom == "cuire" else {}))
        print(f"  fait en {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main()
