"""Outils de la verdure : faire pousser un squelette, l'habiller d'écorce, l'orner de cartes de feuillage, l'alléger pour le lointain.

Rien ici ne connaît une espèce : voir `verdure_arbres`, `verdure_jardin` et `verdure_semis`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math

import numpy as np

from ..commun.forge import Forge, lineaire, lisser, unitaire
from ..commun.kit import case

HAUT = np.array([0.0, 0.0, 1.0])


# ================================================================================================ bois
@dataclass
class Nuage:
    """Un étage de feuillage : un ellipsoïde aplati."""
    centre: np.ndarray
    rayons: np.ndarray
    teinte: int = 0
    pente: tuple = (0.0, 0.0)         # inclinaison du plateau selon x et y


@dataclass
class Bois:
    """Un squelette : des nœuds, leur parent, leur rayon, et les chaînes qu'on habille."""
    P: np.ndarray
    parent: np.ndarray
    r: np.ndarray
    chaines: list
    nuages: list = field(default_factory=list)


def _dans(alea, nuage: Nuage, n):
    """Des points tirés dans un nuage, plus serrés vers le dessus et le bord."""
    d = unitaire(alea.normal(size=(n, 3)))
    d[:, 2] = np.abs(d[:, 2]) * np.where(alea.random(n) < 0.72, 1, -1)
    return nuage.centre + d * nuage.rayons * (alea.random(n) ** 0.42)[:, None]


def coloniser(alea, P, parent, actifs, cibles, pas=0.25, portee=3.6, coupe=0.5, inertie=0.45, tropisme=(0, 0, 0.0), bruit=0.12, tours=110):
    """Fait pousser un squelette vers des points d'appel. `actifs` : les nœuds de départ qui ont le droit de bourgeonner."""
    from scipy.spatial import cKDTree
    P, parent, vif = [np.array(p, float) for p in P], list(parent), list(actifs)
    dirs = [unitaire(P[i] - P[parent[i]]) if parent[i] >= 0 else HAUT.copy() for i in range(len(P))]
    cibles = np.asarray(cibles, float)
    trop = np.asarray(tropisme, float)
    fils = [0] * len(P)
    for k in parent:
        if k >= 0:
            fils[k] += 1
    for _ in range(tours):
        if not len(cibles):
            break
        idx = np.flatnonzero(vif)
        arbre = cKDTree(np.array([P[i] for i in idx]))
        d, j = arbre.query(cibles, distance_upper_bound=portee)
        ok = np.isfinite(d)
        if not ok.any():
            break
        tire = np.zeros((len(idx), 3))
        np.add.at(tire, j[ok], unitaire(cibles[ok] - np.array([P[i] for i in idx])[j[ok]]))
        neufs = []
        for q in np.flatnonzero(np.linalg.norm(tire, axis=1) > 1e-6):
            i = int(idx[q])
            v = unitaire(unitaire(tire[q]) + dirs[i] * inertie + trop + alea.normal(0, bruit, 3))
            n = P[i] + v * pas
            if fils[i] >= 3 or arbre.query(n)[0] < 0.42 * pas:
                vif[i] = fils[i] < 3 and vif[i] and alea.random() > 0.35
                continue
            P.append(n), parent.append(i), dirs.append(v), vif.append(True), fils.append(0)
            fils[i] += 1
            neufs.append(n)
        if not neufs:
            break
        cibles = cibles[cKDTree(np.array(neufs)).query(cibles)[0] > coupe]
    return np.array(P), np.array(parent)


def habiller(P, parent, r_base, r_bout=0.007, gamma=2.5, lissage=3, fixes=1, charpente=0.03) -> Bois:
    """Rayons par la loi des sections, positions adoucies, chaînes de la plus grosse fille en plus grosse fille.
    r^gamma d'une branche = somme des r^gamma de ses filles, tant qu'elle porte plus de `charpente` de l'arbre ; en deçà, les rameaux
    s'effilent plus vite, jusqu'à `r_bout` à la pointe : sans cela toutes les brindilles auraient l'épaisseur d'un manche."""
    n = len(P)
    enfants = [[] for _ in range(n)]
    for i in range(n):
        if parent[i] >= 0:
            enfants[parent[i]].append(i)
    s = np.zeros(n)
    for i in range(n - 1, -1, -1):          # un enfant a toujours un indice plus grand que son parent
        s[i] = max(s[i], 1.0)
        if parent[i] >= 0:
            s[parent[i]] += s[i]
    x = np.log(s / s[0])
    x1, y1 = math.log(max(charpente, 1.5 / s[0])), math.log(max(charpente, 1.5 / s[0])) / gamma
    y0 = math.log(r_bout / r_base)
    r = r_base * np.exp(np.where(x > x1, x / gamma, y0 + (x + math.log(s[0])) / (x1 + math.log(s[0])) * (y1 - y0)))
    chef = np.array([max(e, key=lambda k: (r[k], -k)) if e else -1 for e in enfants])
    P = np.array(P, float)
    for _ in range(lissage):
        Q = P.copy()
        for i in range(fixes, n):
            if parent[i] >= 0 and chef[i] >= 0:
                Q[i] = 0.5 * P[i] + 0.25 * (P[parent[i]] + P[chef[i]])
        P = Q
    chaines, pile = [], [(0, -1)]
    while pile:
        i, venu = pile.pop()
        c = [venu] if venu >= 0 else []
        while True:
            c.append(i)
            for k in enfants[i]:
                if k != chef[i]:
                    pile.append((k, i))
            if chef[i] < 0:
                break
            i = int(chef[i])
        chaines.append(np.array(c))
    chaines.sort(key=lambda c: -r[c[1]] if len(c) > 1 else 0)
    return Bois(P, np.asarray(parent), r, chaines)


def fut(f: Forge, P, R, cotes, forme=None, ombre=None, mousse=0.0, haut=(0, 0, 1), graine=0.0):
    """Un tuyau de bois le long de P (n, 3), rayons R (n,). `forme(angle, s)` : facteur du rayon, `s` en mètres depuis le pied, pour les côtes et l'empattement.
    `ombre` et `mousse` : nombre, ou une valeur par anneau. Normales tirées de la surface elle-même."""
    P, R = np.asarray(P, float), np.asarray(R, float)
    m = len(P)
    t = unitaire(np.gradient(P, axis=0))
    v = np.asarray(haut, float) - t[0] * np.dot(haut, t[0])
    if np.linalg.norm(v) < 0.2:
        v = np.cross(t[0], (0.0, 1.0, 0.0)) if abs(t[0][1]) < 0.9 else np.cross(t[0], (1.0, 0, 0))
    v = unitaire(v)
    vs = []
    for i in range(m):
        v = unitaire(v - t[i] * np.dot(v, t[i]))
        vs.append(v)
    vs = np.array(vs)
    us = np.cross(vs, t)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    a = np.linspace(0, 2 * math.pi, cotes + 1)
    A, S = np.meshgrid(a, arc, indexing="ij")
    k = np.ones_like(A) if forme is None else forme(A % (2 * math.pi), S)
    k[-1] = k[0]
    dirs = us[None] * np.cos(A)[..., None] + vs[None] * np.sin(A)[..., None]
    G = P[None] + dirs * (R[None] * k)[..., None]                     # cotes + 1, m, 3
    da = np.concatenate([G[1:2] - G[-2:-1], G[2:] - G[:-2], G[1:2] - G[-2:-1]], 0)
    ds = np.gradient(G, axis=1)
    N = unitaire(np.cross(da, ds))
    N = np.where(np.sum(N * dirs, -1, keepdims=True) < 0, -N, N)
    tour = max(2 * math.pi * float(np.mean(R)), 0.05)
    UV = np.stack([np.broadcast_to(arc, A.shape) + graine, A / (2 * math.pi) * tour + graine * 0.37], -1)
    q = lambda x: np.stack([x[:-1, :-1], x[1:, :-1], x[1:, 1:], x[:-1, 1:]], 2).reshape(-1, 4, x.shape[-1])
    f.poser(q(G), q(N), q(UV))
    om = np.broadcast_to(1.0 if ombre is None else np.asarray(ombre, float), m)
    mo = np.broadcast_to(np.asarray(mousse, float), m)
    c = f.lots[-1][3]
    c[..., :3] *= q(np.broadcast_to(om, A.shape)[..., None])
    c[..., 3] = q(np.broadcast_to(mo, A.shape)[..., None])[..., 0]
    return G


def boiser(f: Forge, b: Bois, seuil, pas, cotes, teinte="#D9C6C0", fut_forme=None, fut_cotes=12, fut_pas=0.35, mousse=None, ombre=None, chaines=None):
    """Habille les chaînes dont le départ dépasse `seuil`. `cotes(r)` : nombre de pans selon le rayon."""
    f.matiere("ecorce", teinte)
    for k, c in enumerate(b.chaines[:chaines]):
        P, r = b.P[c], b.r[c].copy()
        if len(c) < 2:
            continue
        if k:
            if r[1] < seuil:
                continue
            r[0] = min(r[0], r[1] * (1.0 if c[0] == 0 else 1.35))     # un collet, pas une cheville plantée
        garde = max(2, int(np.searchsorted(-r, -seuil * 0.7)))         # le bout trop fin se cache dans les feuilles
        P, r = P[:garde], r[:garde]
        arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        tronc = k == 0 or c[0] == 0
        p = fut_pas if tronc else pas * (1 + 3.0 * max(0.0, 0.05 - r[0]))
        m = max(2, int(round(arc[-1] / p)) + 1)
        Q = lisser(P, m)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))])
        R = np.interp(s / s[-1], arc / arc[-1], r)
        R[-1] *= 0.30                                                  # une pointe, jamais un tuyau coupé
        om = 1.0 if ombre is None else ombre(Q)
        mo = 0.0 if mousse is None else mousse(Q)
        fut(f, Q, R, fut_cotes if tronc else cotes(r[0]), fut_forme if tronc else None, om, mo, haut=(0, 1, 0) if tronc else (0, 0, 1), graine=float(k % 7) * 0.31)


# ================================================================================================ feuillage
@dataclass
class Bouquets:
    """Les cartes d'un arbre au niveau 0, rangées de sorte que les premières couvrent déjà tout le houppier."""
    centre: np.ndarray
    axe: np.ndarray             # du pied vers la pointe du rameau
    face: np.ndarray            # le dessus de la carte
    taille: np.ndarray
    dessin: np.ndarray          # indice dans `dessins`
    teinte: np.ndarray
    ombre: np.ndarray
    nuage: np.ndarray           # centre du nuage de chacun
    dessins: tuple = ("erable_a", "erable_b")


def eloigner(P, premier=0):
    """Ordre du plus lointain : les k premiers points sont toujours bien répartis."""
    n = len(P)
    ordre = [premier]
    d = np.linalg.norm(P - P[premier], axis=1)
    for _ in range(n - 1):
        i = int(np.argmax(d))
        ordre.append(i)
        d = np.minimum(d, np.linalg.norm(P - P[i], axis=1))
    return np.array(ordre)


def trier(b: Bouquets) -> Bouquets:
    o = eloigner(b.centre)
    return Bouquets(*(getattr(b, k)[o] for k in ("centre", "axe", "face", "taille", "dessin", "teinte", "ombre", "nuage")), b.dessins)


def feuiller(f: Forge, b: Bouquets, coeur, rayon, combien=None, gonfle=1.0, bombe=0.16, plat=False, part=(0.55, 0.30, 0.15), cadre=(0.0, 0.0, 1.0, 1.0), rapport=1.0):
    """Pose les cartes. Quatre triangles en dais, ou deux si `plat`. La normale mêle l'extérieur du houppier, celui du nuage et la face :
    `part`. `coeur`, `rayon` : l'ellipsoïde du houppier. `cadre` : la part de la case qu'on montre."""
    n = len(b.centre) if combien is None else min(combien, len(b.centre))
    C, ax, fa, t = b.centre[:n], b.axe[:n], b.face[:n], b.taille[:n] * gonfle
    cote = np.cross(ax, fa)
    l, h = (t * rapport / 2)[:, None], (t / 2)[:, None]
    if gonfle > 1:                                       # agrandie, une carte du bord sortirait de la silhouette : on la rentre
        lo, hi = etendue(b, rapport)
        d = np.abs(cote * l) + np.abs(ax * h)
        C = np.where(2 * d > hi - lo, C, np.clip(C, lo + d, hi - d))
    # Les coins retombent, plus à la pointe qu'au pied : aucune carte n'est un plan.
    k = 0.0 if plat else bombe
    coins = [C - cote * l - ax * h - fa * t[:, None] * k * 0.55, C + cote * l - ax * h - fa * t[:, None] * k * 0.55, C + cote * l + ax * h - fa * t[:, None] * k * 1.25, C - cote * l + ax * h - fa * t[:, None] * k * 1.25]
    cases = np.array([case(x) for x in b.dessins])[b.dessin[:n]]
    u0, v0 = cases[:, 0] + (cases[:, 2] - cases[:, 0]) * cadre[0], cases[:, 1] + (cases[:, 3] - cases[:, 1]) * cadre[1]
    u1, v1 = cases[:, 0] + (cases[:, 2] - cases[:, 0]) * cadre[2], cases[:, 1] + (cases[:, 3] - cases[:, 1]) * cadre[3]
    uv = [np.stack(q, 1) for q in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
    if plat:
        P = np.stack(coins, 1)
        U = np.stack(uv, 1)
        rep = 1
    else:
        m, um = C + fa * t[:, None] * k * 0.45, np.stack([(u0 + u1) / 2, (v0 + v1) / 2], 1)
        P = np.stack([np.stack([coins[i], coins[(i + 1) % 4], m], 1) for i in range(4)], 1).reshape(-1, 3, 3)
        U = np.stack([np.stack([uv[i], uv[(i + 1) % 4], um], 1) for i in range(4)], 1).reshape(-1, 3, 2)
        rep = 4
    F, G = np.repeat(fa, rep, 0)[:, None], np.repeat(b.nuage[:n], rep, 0)[:, None]
    # Un peu de ciel dans toutes les normales : le dessous du houppier reçoit la lumière de l'horizon, pas celle du sol.
    N = unitaire(part[0] * unitaire((P - coeur) / rayon) + part[1] * unitaire(P - G - (0, 0, -0.25)) + part[2] * F + (0, 0, 0.22))
    T = np.repeat((b.teinte[:n] * b.ombre[:n, None])[:, None], P.shape[1], 1)
    T = np.repeat(T, rep, 0)
    poser_libre(f, P, N, U, T, _poids(P, coeur, rayon))


def etendue(b: Bouquets, rapport=1.0):
    """La boîte des cartes du niveau 0."""
    d = np.abs(np.cross(b.axe, b.face) * (b.taille * rapport / 2)[:, None]) + np.abs(b.axe * (b.taille / 2)[:, None])
    return (b.centre - d).min(0), (b.centre + d).max(0)


def _poids(P, coeur, rayon):
    """Le poids du vent : nul au cœur, plein au bord du houppier."""
    return np.clip(np.linalg.norm((P - coeur) / rayon, axis=-1), 0, 1) ** 1.4


def poser_libre(f: Forge, P, N, U, T, poids=None):
    """Des faces à deux côtés : on choisit pour chacune le sens qui s'accorde à sa normale."""
    g = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    if P.shape[1] > 3:
        g = g + np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 0])
    inv = np.sum(g * N.mean(1), 1) < 0
    P, N, U, T = P.copy(), N.copy(), U.copy(), np.array(T, float)
    for a in (P, N, U, T):
        a[inv] = a[inv][:, ::-1]
    f.poser(P, N, U, teinte=T, uv_brut=True)
    if poids is not None:
        w = np.broadcast_to(np.asarray(poids, float), P.shape[:2]).copy()
        w[inv] = w[inv][:, ::-1]
        f.lots[-1][3][..., 3] = np.clip(w, 0, 1)


def ancrer(alea, b: Bois, n, taille, dessins, poids, teintes, rayon_max=0.022, ecart=0.34, releve=0.25, jeu=0.42, retombe=0.18, vent=(0.0, 0.0, 0.0), dessus=(0.55, 1.1)) -> Bouquets:
    """Accroche les rameaux aux brindilles : pied sur le bois, pointe vers l'air libre, face vers le ciel."""
    fins, vent = np.flatnonzero((b.r < rayon_max) & (b.parent >= 0)), np.asarray(vent, float)
    C = np.array([q.centre for q in b.nuages])
    R = np.array([q.rayons for q in b.nuages])
    P = b.P[fins]
    e = np.linalg.norm((P[:, None] - C[None]) / R[None], axis=2)
    k = np.argmin(e, 1)
    garde = e[np.arange(len(P)), k] < 1.45
    fins, P, k, e = fins[garde], P[garde], k[garde], e[np.arange(len(e)), np.argmin(e, 1)][garde]
    pris = []
    ordre = np.argsort(-e + alea.normal(0, 0.15, len(e)))
    tentatives = 0
    # On repasse sur les mêmes brindilles tant qu'il manque des rameaux, en écartant chaque fois un peu moins.
    centres = np.zeros((0, 3))
    out = {x: [] for x in ("centre", "axe", "face", "taille", "dessin", "teinte", "ombre", "nuage")}
    while len(pris) < n and tentatives < 9:
        for i in ordre:
            if len(pris) >= n:
                break
            c, ray = C[k[i]], R[k[i]]
            d = (P[i] - c) / ray
            dehors = unitaire(d * (1, 1, 0.8) + alea.normal(0, 0.30, 3))
            fil = unitaire(P[i] - b.P[b.parent[fins[i]]])
            axe = unitaire(dehors * (1, 1, 0.55) + 0.55 * fil + (0, 0, releve * alea.uniform(-0.4, 1.2)) + vent + alea.normal(0, jeu, 3))
            t = taille * alea.uniform(0.82, 1.18) * (1 - 0.18 * (tentatives > 2))
            m = P[i] + axe * t * alea.uniform(0.34, 0.50)
            if len(centres) and np.min(np.linalg.norm(centres - m, axis=1)) < ecart * t * (0.86 ** tentatives):
                continue
            face = unitaire(HAUT * alea.uniform(*dessus) + dehors * alea.uniform(0.2, 1.1) + alea.normal(0, jeu, 3))
            face = unitaire(face - axe * np.dot(face, axe))
            axe = unitaire(axe - (0, 0, retombe * alea.uniform(0.3, 1.6)))
            face = unitaire(face - axe * np.dot(face, axe))
            centres = np.concatenate([centres, m[None]])
            pris.append(i)
            q = b.nuages[k[i]]
            pal = teintes[q.teinte % len(teintes)]
            haut = np.clip(0.5 + 0.5 * (m[2] - c[2]) / ray[2], 0, 1)
            fond = np.clip(np.linalg.norm((m - c) / ray), 0, 1)
            out["centre"].append(m), out["axe"].append(axe), out["face"].append(face), out["taille"].append(t)
            out["dessin"].append(alea.choice(len(dessins), p=poids)), out["nuage"].append(c)
            out["teinte"].append(lineaire(pal[int(alea.integers(0, len(pal)))]) * alea.uniform(0.93, 1.0))
            out["ombre"].append(0.52 + 0.30 * haut + 0.18 * fond)
        tentatives += 1
    return trier(Bouquets(*(np.array(out[x]) for x in ("centre", "axe", "face", "taille", "dessin", "teinte", "ombre", "nuage")), tuple(dessins)))


def napper(alea, nuages, n, taille, dessins, poids, teintes, vent=(-1.0, 0, 0), jeu=0.20, queue=0.45) -> Bouquets:
    """Garnit des plateaux de feuillage peignés par le vent. Chaque nuage devient une goutte : ronde au vent, effilée derrière.
    Les cartes suivent le fil du vent, s'ouvrent vers les bords et retombent un peu : le plateau a un dessus, un dessous et une frange."""
    vent = np.asarray(vent, float)
    aire = np.array([c.rayons[0] * c.rayons[1] for c in nuages])
    combien = np.floor(n * aire / aire.sum() + 0.5).astype(int)
    out = {x: [] for x in ("centre", "axe", "face", "taille", "dessin", "teinte", "ombre", "nuage")}
    for c, k in zip(nuages, combien):
        pris, (px, py) = np.zeros((0, 3)), c.pente
        for _ in range(k):
            m = 14
            a, u = alea.uniform(0, 2 * math.pi, m), alea.random(m) ** 0.55
            q = np.column_stack([u * np.cos(a), u * np.sin(a), np.sqrt(np.clip(1 - u ** 2, 0.05, 1)) * alea.uniform(-0.75, 1.0, m)])
            q[:, 1] *= 1 - queue * np.clip(-q[:, 0], 0, 1) ** 1.3
            if len(pris):                                       # le candidat le plus loin de ses voisins
                d = np.min(np.linalg.norm((q[:, None] - pris[None]) * (1, 1, 0.55), axis=2), 1)
                q = q[int(np.argmax(d))]
            else:
                q = q[0]
            pris = np.concatenate([pris, q[None]])
            r = float(np.hypot(q[0], q[1]))
            dehors = np.array([q[0], q[1], 0.0]) / max(r, 1e-6)
            axe = unitaire(vent + (0.80 if q[0] < 0 else 0.42) * dehors * r + (0, 0, 0.16 - 0.34 * r * r) + alea.normal(0, jeu, 3))
            axe = unitaire(axe + (0, 0, axe[0] * px + axe[1] * py))
            face = unitaire(HAUT + 0.50 * dehors * r - (px, py, 0) + alea.normal(0, jeu * 1.25, 3))
            face = unitaire(face - axe * np.dot(face, axe))
            pal = teintes[c.teinte % len(teintes)]
            m = q * c.rayons
            out["centre"].append(c.centre + m + (0, 0, m[0] * px + m[1] * py)), out["axe"].append(axe), out["face"].append(face)
            out["taille"].append(taille * alea.uniform(0.80, 1.20) * (1.08 - 0.16 * r)), out["nuage"].append(c.centre)
            out["dessin"].append(alea.choice(len(dessins), p=poids))
            out["teinte"].append(lineaire(pal[int(alea.integers(0, len(pal)))]) * alea.uniform(0.92, 1.0))
            out["ombre"].append(0.46 + 0.32 * np.clip(0.5 + 0.5 * q[2], 0, 1) + 0.22 * r)
    return trier(Bouquets(*(np.array(out[x]) for x in ("centre", "axe", "face", "taille", "dessin", "teinte", "ombre", "nuage")), tuple(dessins)))


def loin(f: Forge, b: Bouquets, coeur, rayon, dessins, teinte, etages=2, angles=(15.0, 75.0, 135.0), cadre=(0.04, 0.09, 0.96, 0.97), serre=0.99, dais=((0.88, 0.40), (0.80, 0.25)), gonfle=1.0):
    """Le dernier niveau : pour chaque étage du houppier, des cartes croisées qui portent un rameau entier. Le bord de la carte est déjà
    découpé par ses feuilles, donc aucune arête droite ne se voit, et les jours entre les étages restent.
    `dais` : par étage, la carte à plat qui le ferme vu d'en haut (largeur, hauteur dans l'étage). Elle se tient là où les autres sont larges,
    sinon elle dépasse d'un trait quand on la voit par la tranche. `gonfle` : un rameau n'emplit pas les coins de sa carte ; au-dessus de 1,
    la carte grandit pour que le volume, lui, ne maigrisse pas."""
    f.matiere("feuillage")
    d = np.abs(np.cross(b.axe, b.face) * (b.taille / 2)[:, None]) + np.abs(b.axe * (b.taille / 2)[:, None])
    points = np.concatenate([b.centre - d, b.centre + d])
    z = b.centre[:, 2]
    bornes = [z.min() - 1e-6] + [_creux(z, k / etages) for k in range(1, etages)] + [z.max() + 1e-6]
    c = lineaire(teinte)
    for k in range(etages):
        m = np.tile((z >= bornes[k]) & (z < bornes[k + 1]), 2)
        q = points[m]
        bas, haut = np.quantile(q[:, 2], 1 - serre), np.quantile(q[:, 2], serre)
        if k == 0:
            bas = q[:, 2].min()
        if k == etages - 1:
            haut = q[:, 2].max()
        haut, bas = haut + (0 if k == etages - 1 else 0.10 * (haut - bas)), bas - (0.14 * (haut - bas) if k else 0)
        haut += (gonfle - 1) * 0.5 * (haut - bas)
        milieu = (q.min(0) + q.max(0)) / 2
        u0, v0, u1, v1 = case(dessins[k % len(dessins)])
        u0, u1, v0, v1 = u0 + (u1 - u0) * cadre[0], u0 + (u1 - u0) * cadre[2], v0 + (v1 - v0) * cadre[1], v0 + (v1 - v0) * cadre[3]
        U = np.array([[(u0, v0), (u1, v0), (u1, v1), (u0, v1)]])
        clair = lambda P: c * (0.70 + 0.30 * np.clip((P[..., 2:] - bas) / max(haut - bas, 1e-6), 0, 1))
        for a in np.radians(np.asarray(angles) + 25.0 * k):
            e = np.array([math.cos(a), math.sin(a)])
            x = q[:, :2] @ e
            x0, x1 = np.quantile(x, 1 - serre), np.quantile(x, serre)
            o = milieu[:2] - e * np.dot(milieu[:2], e)
            # Chaque bord prend la largeur de sa moitié d'étage : la carte penche, s'évase ou se resserre comme le houppier.
            mi = np.median(q[:, 2])
            (b0, b1), (h0, h1) = (np.quantile(x[c_], (1 - serre, serre)) for c_ in (q[:, 2] <= mi, q[:, 2] >= mi))
            if k == etages - 1:                                        # et la cime s'arrondit
                h0, h1 = h0 + 0.16 * (h1 - h0), h1 - 0.16 * (h1 - h0)
            if b1 - b0 < x1 - x0 and h1 - h0 < x1 - x0:                # l'un des deux bords porte toujours la largeur entière
                b0, b1 = (x0, x1) if b1 - b0 >= h1 - h0 else (b0, b1)
                h0, h1 = (x0, x1) if b1 - b0 < h1 - h0 else (h0, h1)
            b0, b1, h0, h1 = (x_ + (gonfle - 1) * (x_ - (x0 + x1) / 2) for x_ in (b0, b1, h0, h1))
            P = np.array([[(*(o + e * b0), bas), (*(o + e * b1), bas), (*(o + e * h1), haut), (*(o + e * h0), haut)]])
            N = unitaire(unitaire((P - coeur) / rayon) + (0, 0, 0.35))
            poser_libre(f, P, N, U, clair(P), _poids(P, coeur, rayon))
        if k < len(dais):
            h = (q.max(0) - q.min(0)) / 2 * dais[k][0]
            zc = bas + dais[k][1] * (haut - bas)
            P = np.array([[(milieu[0] - h[0], milieu[1] - h[1], zc), (milieu[0] + h[0], milieu[1] - h[1], zc), (milieu[0] + h[0], milieu[1] + h[1], zc), (milieu[0] - h[0], milieu[1] + h[1], zc)]])
            poser_libre(f, P, unitaire(0.4 * (P - coeur) / rayon + (0, 0, 1.0)), U, np.broadcast_to(c, P.shape), _poids(P, coeur, rayon))


def mat(f: Forge, pied, genou, pointe, r_pied, r_genou):
    """Un fût de neuf triangles pour le lointain : trois pans qui s'évasent au pied, à la place des racines, et finissent en pointe."""
    Q = [np.asarray(q, float) for q in (pied, genou, pointe)]
    t = unitaire(Q[2] - Q[0])
    v = unitaire(np.array([1.0, 0.0, 0.0]) - t * t[0])                        # une arête au vent, où les racines tirent le plus loin
    a = np.arange(4) * 2 * math.pi / 3
    d = np.cos(a)[:, None] * v + np.sin(a)[:, None] * np.cross(t, v)
    A, B, h = Q[0] + r_pied * d, Q[1] + r_genou * d, np.linalg.norm(Q[1] - Q[0])
    u = np.arange(4) * r_genou * 2.1
    f.poser(np.stack([A[:-1], A[1:], B[1:], B[:-1]], 1), np.stack([d[:-1], d[1:], d[1:], d[:-1]], 1), np.stack([np.stack([u[i], np.full(3, z)], -1) for i, z in ((slice(0, 3), 0.0), (slice(1, 4), 0.0), (slice(1, 4), h), (slice(0, 3), h))], 1))
    m, H = unitaire(d[:-1] + d[1:]), h + np.linalg.norm(Q[2] - Q[1])
    f.poser(np.stack([B[:-1], B[1:], np.broadcast_to(Q[2], (3, 3))], 1), np.stack([d[:-1], d[1:], m], 1), np.stack([np.stack([u[:-1], np.full(3, h)], -1), np.stack([u[1:], np.full(3, h)], -1), np.stack([(u[:-1] + u[1:]) / 2, np.full(3, H)], -1)], 1))


def _amas(b: Bouquets, n, plat=6.0, tours=14):
    """Range les cartes en `n` étages, du bas vers le haut : des amas au plus proche, d'autant plus plats que `plat` est grand."""
    X, w = b.centre * (1, 1, plat), b.taille ** 2
    c = np.array([X[q].mean(0) for q in np.array_split(np.argsort(X[:, 2], kind="stable"), n)])
    for _ in range(tours):
        k = np.argmin(((X[:, None] - c[None]) ** 2).sum(2), 1)
        c = np.array([np.average(X[k == i], axis=0, weights=w[k == i]) if (k == i).any() else c[i] for i in range(n)])
    return [k == i for i in np.argsort(c[:, 2])]


def voiles(f: Forge, b: Bouquets, coeur, rayon, dessin, teinte, etages=3, pente=(40.0, 48.0), epais=1.05, marge=1.05, ecarts=(0.0,), dais=(0.95, 0.95, 0.95), cadre=(0.05, 0.03, 0.95, 0.97), serre=0.99):
    """Le dernier niveau d'un arbre en plateaux. Deux cartes par étage : l'une file avec le vent, l'autre le croise, toutes deux versées de biais
    pour se voir de côté comme d'en haut ; `dais` en ajoute une à plat (sa largeur, zéro pour s'en passer). Les jours entre les étages font la
    silhouette : debout et croisées, les mêmes cartes donnaient un cyprès. Chaque carte verse du côté où son étage penche vraiment.
    `pente` : versant de chaque carte, `ecarts` : ce qu'on y ajoute étage par étage, pour qu'aucun regard n'en prenne deux par la tranche."""
    f.matiere("feuillage")
    d = np.abs(np.cross(b.axe, b.face) * (b.taille / 2)[:, None]) + np.abs(b.axe * (b.taille / 2)[:, None])
    u0, v0, u1, v1 = case(dessin)
    u0, u1, v0, v1 = u0 + (u1 - u0) * cadre[0], u0 + (u1 - u0) * cadre[2], v0 + (v1 - v0) * cadre[1], v0 + (v1 - v0) * cadre[3]
    U = np.array([[(u0, v0), (u1, v0), (u1, v1), (u0, v1)]])
    coins, moyenne = ((-1, -1), (-1, 1), (1, 1), (1, -1)), b.teinte.mean(0)
    for j, m in enumerate(_amas(b, etages)):
        q, w = np.concatenate([b.centre[m] - d[m], b.centre[m] + d[m]]), b.taille[m] ** 2
        lo, hi = np.quantile(q, 1 - serre, axis=0), np.quantile(q, serre, axis=0)
        milieu, demi = (lo + hi) / 2, (hi - lo) / 2 * marge
        t = lineaire(teinte) * (0.80 + 0.20 * b.teinte[m].mean(0) / moyenne) * (0.80 + 0.20 * j / max(etages - 1, 1))
        ecart = b.centre[m] - np.average(b.centre[m], axis=0, weights=w)
        faces = []
        for k in (0, 1):
            long, travers = np.eye(3)[k], np.eye(3)[1 - k]
            monte = 1.0 if np.sum(w * ecart[:, 1 - k] * ecart[:, 2]) > 0 else -1.0
            h = demi[2] * epais
            v = min(h / math.tan(math.radians(pente[k] + ecarts[j % len(ecarts)])), demi[1 - k])
            sens = -1.0 if k == 0 or j % 2 == 0 else 1.0                       # le rameau file vers la queue
            faces.append(([milieu + sens * x * demi[k] * long + y * (monte * v * travers + h * HAUT) for x, y in coins], 0.75))
        if dais[j]:
            faces.append(([milieu + (-x * demi[0] * dais[j], y * demi[1] * dais[j], 0.25 * demi[2]) for x, y in coins], 1.0))
        for P, ciel in faces:
            P = np.array([P])
            poser_libre(f, P, unitaire(0.45 * unitaire((P - coeur) / rayon) + (0, 0, ciel)), U, np.broadcast_to(t, P.shape), _poids(P, coeur, rayon))


def _creux(z, part):
    """Le palier le moins garni autour d'une fraction de la hauteur : c'est là qu'un houppier se coupe en étages."""
    lo, hi = z.min(), z.max()
    h, x = np.histogram(z, 24, (lo, hi))
    h = np.convolve(np.pad(h, 2, mode="edge"), np.ones(5) / 5, "valid")
    m = (x[:-1] + x[1:]) / 2
    ok = np.abs((m - lo) / (hi - lo) - part) < 0.17
    return float(m[ok][np.argmin(h[ok])]) if ok.any() else lo + part * (hi - lo)
