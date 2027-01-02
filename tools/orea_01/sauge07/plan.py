"""Oréa | Maison Sauge 07. Peut-on vivre dedans ? Le plan au sol lu sur les collisions, sans Blender ni Unreal.

Les boîtes de toutes les pièces posées sont coupées en tranches ; un personnage (36 cm de rayon, 1,80 m) doit pouvoir aller
du ponton à chaque chose utile, porte ouverte, et deux meubles ne doivent pas s'enfoncer l'un dans l'autre."""
import sys
from collections import deque
from heapq import heappop, heappush
from math import hypot, radians

import numpy as np

import maison
from corps import M, P, PORTE, SOL
from toile import tourne

RAYON, TAILLE, MARCHE = .36, 1.80, .30            # le héros joué, mesuré dans Unreal : capsule de 35 cm de rayon (un de plus ici), 1,80 m ; une marche de 45 cm y passe, 30 suffisent
PAS = .04
X0, Y0, X1, Y1 = -6.2, -3.2, 6.2, 9.2
# Ce que le joueur vient faire, et où il se tient pour le faire.
PORTES = {("Chaudron", "Foyer"), ("Lutrin", "Journal")}                     # posés l'un dans l'autre exprès
BUTS = {"foyer": (-1.86, 6.05), "table": (2.35, 1.62), "lit": (2.45, 6.45), "bibliotheque": (3.95, 2.66), "tableau": (4.1, 4.42), "etagere": (4.1, 1.25),
        "buffet": (.86, 6.55), "lutrin": (-2.3, 2.0), "vitrine": (-1.74, 1.05), "poele": (-2.20, 1.78), "trophee": (-4.20, 1.05), "escalier": None, "coffre": (3.22, 1.35)}

# Ce que le héros va voir à pied dans Unreal (`seance.py etape marche`), dans cet ordre.
NID = (1.2, 5.4)                                                            # le coin à soi, à l'étage
VISITE = ("table", "bibliotheque", "lit", "buffet", "foyer", "lutrin", "etage")


def boites(poses=None, groupes=("Bati", "Mezzanine", "Vie", "Jardin", "Exemple", "ExempleEtage", "Lierre"), ouverture=-96):
    """Les huit coins de chaque boîte de collision, dans la maison : [(pièce, rang de pose, coins 8×3)]."""
    fixes = [(n, 0, 0, 0, 0, "Bati") for l in maison.FIXES.values() for n in l] + [(n, 0, 0, 0, 0, "Mezzanine") for l in maison.ETAGE.values() for n in l]
    out = []
    cube = np.array([(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)])
    for rang, (nom, x, y, z, a, g) in enumerate(fixes + list(poses or maison.POSES)):
        if g not in groupes:
            continue
        if nom == "Porte":                                                      # ouverte vers la pièce, comme dès qu'on a acheté la maison
            a += ouverture
        R = tourne((0, 0, 1), radians(a))
        for c, s, lacet, tangage, roulis in maison.toile(nom).creux:
            r = tourne((0, 0, 1), lacet) @ tourne((0, 1, 0), tangage) @ tourne((1, 0, 0), roulis)
            out.append((nom, rang, (cube * s @ r.T + c) @ R.T + (x, y, z)))
    return out


def dedans(coins, Q, marge=0.):
    """Points Q (n,3) contenus dans la boîte."""
    o = coins[0]
    ok = np.ones(len(Q), bool)
    for k in (4, 2, 1):
        v = coins[k] - o
        l = np.linalg.norm(v)
        d = (Q - o) @ (v / l)
        ok &= (d > -marge) & (d < l + marge)
    return ok


def grille():
    x, y = np.arange(X0, X1, PAS), np.arange(Y0, Y1, PAS)
    return x, y


def sols(liste):
    """Pour chaque case : hauteur du sol sous les pieds d'un visiteur, et s'il y tient debout."""
    x, y = grille()
    X, Y = np.meshgrid(x, y, indexing="ij")
    sol = np.full(X.shape, SOL)
    pleins = []
    for nom, _, c in liste:
        b, h = c.min(0), c.max(0)
        i = slice(*np.searchsorted(x, (b[0], h[0]))), slice(*np.searchsorted(y, (b[1], h[1])))
        if X[i].size == 0:
            continue
        pleins.append((i, c, b[2], h[2]))
    return x, y, X, Y, sol, pleins


def atteint(liste, depart=(0., -2.6)):
    """Cases où le visiteur peut aller depuis le ponton, marche après marche. Rend (x, y, hauteur atteinte ou NaN)."""
    x, y, X, Y, sol, pleins = sols(liste)
    # Colonnes de matière : pour chaque case, les tranches de 5 cm occupées entre le ponton et 5 m.
    z = np.arange(SOL - .10, 5.2, .05)
    V = np.zeros((*X.shape, len(z)), bool)
    for i, c, b, h in pleins:
        k = np.nonzero((z > b - .05) & (z < h + .05))[0]
        if not len(k):
            continue
        G = np.stack(np.broadcast_arrays(X[i][..., None], Y[i][..., None], z[k]), -1)
        V[i[0], i[1], k[0]:k[-1] + 1] |= dedans(c, G.reshape(-1, 3)).reshape(G.shape[:3])
    V[..., z < SOL - .01] = True                                                # le ponton
    r = int(round(RAYON / PAS))
    disque = [(a, b) for a in range(-r, r + 1) for b in range(-r, r + 1) if a * a + b * b <= r * r]
    large = np.zeros_like(V)                                                    # la matière, grossie du rayon du visiteur
    for a, b in disque:
        large[max(0, a):V.shape[0] + min(0, a), max(0, b):V.shape[1] + min(0, b)] |= V[max(0, -a):V.shape[0] - max(0, a), max(0, -b):V.shape[1] - max(0, b)]
    haut = int(round((TAILLE - MARCHE) / .05))
    monte = int(round(MARCHE / .05))
    bords = (x[0] + RAYON, x[-1] - RAYON, y[0] + RAYON, y[-1] - RAYON)
    hauteur = np.full(X.shape + (2,), np.nan)                                   # deux niveaux : rez-de-chaussée et étage
    i0, j0 = np.searchsorted(x, depart[0]), np.searchsorted(y, depart[1])

    def pied(i, j, k):
        """Rang du sol où se poser en venant du rang k : on monte d'une marche au plus, on descend d'un mètre au plus."""
        for q in range(min(k + monte, V.shape[2] - haut - monte - 1), max(-1, k - 20), -1):
            if V[i, j, q]:
                return q
        return None
    k0 = pied(i0, j0, int(np.searchsorted(z, SOL)) + 1)
    file, vu = deque([(i0, j0, k0)]), {(i0, j0, k0 // 20)}
    while file:
        i, j, k = file.popleft()
        n = int(z[k] > 2.)
        hauteur[i, j, n] = z[k]
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p, q = i + a, j + b
            if not (bords[0] < x[min(p, len(x) - 1)] < bords[1] and bords[2] < y[min(q, len(y) - 1)] < bords[3]):
                continue
            s = pied(p, q, k)
            if s is None or (p, q, s // 20) in vu or large[p, q, s + monte + 1:s + monte + 1 + haut].any():
                continue
            vu.add((p, q, s // 20))
            file.append((p, q, s))
    return x, y, hauteur


def parcours(liste, depart=(0., -2.2)):
    """Le chemin à pied d'un but de VISITE au suivant : [(nom, [[x, y], …])], en lignes droites où l'on tient debout tout du long.

    Raser un meuble coûte quatre fois un pas au large : le héros ne serre les murs que là où il n'a pas le choix, dans l'escalier."""
    x, y, H = atteint(liste)
    lieu = lambda p: (int(np.argmin(abs(x - p[0]))), int(np.argmin(abs(y - p[1]))))
    cout = np.stack([np.where(recule(np.isfinite(H[..., n])), 1, 4) for n in (0, 1)], -1)
    libre = np.where(np.isfinite(H), H, 99.)
    passe = lambda de, a: abs(libre[a] - libre[de]) < MARCHE + .06

    def droit(chemin):
        """Peut-on aller du premier au dernier point du chemin sans tourner, sans raser plus de meubles que lui ?"""
        p, q = chemin[0], chemin[-1]
        ici, serre, pas = p, 0, max(abs(q[0] - p[0]), abs(q[1] - p[1]))
        for k in np.linspace(0, 1, 2 * pas + 1)[1:]:
            i, j = (int(round(a + (b - a) * k)) for a, b in zip(p[:2], q[:2]))
            la = min(((i, j, 0), (i, j, 1)), key=lambda c: abs(libre[c] - libre[ici]))
            if not passe(ici, la):
                return False
            serre += (cout[la] > 1) * .5
            ici = la
        return ici == q and serre <= sum(cout[c] > 1 for c in chemin)
    ici, out = (*lieu(depart), 0), []
    for nom in VISITE:
        bx, by = NID if nom == "etage" else BUTS[nom]
        fini = lambda c: c[2] == int(nom == "etage") and hypot(x[c[0]] - bx, y[c[1]] - by) < .30
        file, pere, prix, but = [(0, ici)], {ici: None}, {ici: 0}, None
        while file:
            d, c = heappop(file)
            if d > prix[c]:
                continue
            if fini(c):
                but = c
                break
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for n in (0, 1):
                    v = c[0] + a, c[1] + b, n
                    if passe(c, v) and d + cout[v] < prix.get(v, 1e9):
                        prix[v], pere[v] = d + int(cout[v]), c
                        heappush(file, (prix[v], v))
        if but is None:
            out.append((nom, []))
            continue
        chemin = [but]
        while pere[chemin[-1]] is not None:
            chemin.append(pere[chemin[-1]])
        chemin = chemin[::-1]
        points, k = [], 0
        while k < len(chemin) - 1:                                              # on tend la corde : le plus loin qu'on voie en ligne droite
            k = next(q for q in range(len(chemin) - 1, k, -1) if q == k + 1 or droit(chemin[k:q + 1]))
            points.append([round(float(x[chemin[k][0]]), 2), round(float(y[chemin[k][1]]), 2)])
        out.append((nom, points))
        ici = but
    return out


def recule(libre):
    """Les cases dont les quatre voisines sont libres aussi."""
    o = libre.copy()
    o[1:] &= libre[:-1]
    o[:-1] &= libre[1:]
    o[:, 1:] &= libre[:, :-1]
    o[:, :-1] &= libre[:, 1:]
    return o


def chocs(liste, jeu=.03):
    """Meubles enfoncés l'un dans l'autre de plus de `jeu`, hors pièces portées l'une par l'autre."""
    libres = [(n, r, c) for n, r, c in liste if r >= sum(map(len, maison.FIXES.values())) + sum(map(len, maison.ETAGE.values())) and n not in ("Porte", "Volet", "VoletMiroir")]
    fixes = [(n, r, c) for n, r, c in liste if n in ("Murs", "Escalier", "Mezzanine", "Foyer", "Poele", "GardeCorps", "Fondation", "Cheminee")]
    out = set()
    g = (np.arange(7) + .5) / 7
    U = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
    for i, (n, r, c) in enumerate(libres):
        v = np.stack([c[4] - c[0], c[2] - c[0], c[1] - c[0]])
        L = np.linalg.norm(v, axis=1)
        Q = c[0] + (jeu / L + U * (1 - 2 * np.minimum(jeu / L, .45))) @ v
        for m, s, d in libres[i + 1:] + fixes:
            if r == s or (n, m) in PORTES or n.startswith("Livre") or m.startswith("Livre") or (c.min(0) > d.max(0) - jeu).any() or (d.min(0) > c.max(0) - jeu).any():
                continue
            if dedans(d, Q, -jeu).any():
                out.add((n, m, *np.round((c.min(0) + c.max(0)) / 2, 1).tolist()))
    return sorted(out)


def acces(liste, image=None):
    """Chaque but du joueur, et s'il peut s'en approcher à moins de 35 cm de l'endroit prévu."""
    x, y, H = atteint(liste)
    lieu = lambda p: (int(np.searchsorted(x, p[0])), int(np.searchsorted(y, p[1])))
    va = {}
    for nom, p in BUTS.items():
        if p is None:
            continue
        i, j = lieu(p)
        r = int(.35 / PAS)
        va[nom] = bool(np.isfinite(H[i - r:i + r + 1, j - r:j + r + 1, 0]).any())
    va["escalier"] = bool((H[..., 1] > 2.5).sum() * PAS * PAS > 4.)             # l'étage : au moins quatre mètres carrés où marcher
    if image:
        from PIL import Image
        Z = H[:, :, 0].T[::-1]
        px = np.zeros((*Z.shape, 3), np.uint8) + 60
        px[np.isfinite(Z)] = (150, 190, 140)
        px[np.isfinite(H[:, :, 1].T[::-1])] += np.array([60, 0, 60], np.uint8)
        for n, r, c in liste:
            if c[:, 2].max() > .15 and c[:, 2].min() < 1.6:
                b, h = c.min(0), c.max(0)
                i, j = np.searchsorted(x, (b[0], h[0])), np.searchsorted(y, (b[1], h[1]))
                px[len(y) - j[1]:len(y) - j[0], i[0]:i[1]] = px[len(y) - j[1]:len(y) - j[0], i[0]:i[1]] // 2 + np.array([90, 50, 20], np.uint8)
        Image.fromarray(px).resize((px.shape[1] * 3, px.shape[0] * 3), 0).save(image)
    return va


if __name__ == "__main__":
    tout = boites()
    va, heurts = acces(tout, sys.argv[1] if len(sys.argv) > 1 else None), chocs(tout)
    print("Accessible :", ", ".join(k for k, v in va.items() if v))
    print("Hors d'atteinte :", ", ".join(k for k, v in va.items() if not v) or "rien")
    for h in heurts:
        print("Choc :", *h)
    raise SystemExit(bool(heurts) or not all(va.values()))
