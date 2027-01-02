"""Oréa | Maison Sauge 07. Contrôles sans Blender : rien ne flotte, rien n'est vide, rien ne dépasse ce qui est annoncé."""
import json
from pathlib import Path

import numpy as np

TABLE = json.loads((Path(__file__).resolve().parent / "matieres.json").read_text("utf-8"))


def _cases(P, F, pas):
    """Cases de la grille touchées par des faces, échantillonnées assez fin pour ne rien sauter."""
    q = np.where(F < 0, F[:, :1], F)
    A, B, C, D = (P[q[:, i]] for i in range(4))
    long = np.maximum(np.linalg.norm(B - A, axis=1), np.linalg.norm(D - A, axis=1))
    long = np.maximum(long, np.maximum(np.linalg.norm(C - B, axis=1), np.linalg.norm(C - D, axis=1)))
    n = np.clip(np.ceil(long / pas * 1.3), 1, 60).astype(int)
    out = [np.floor(P / pas).astype(np.int64)]
    for k in np.unique(n):
        ici = n == k
        for u in (np.arange(k) + .5) / k:
            for v in (np.arange(k) + .5) / k:
                out.append(np.floor(((A[ici] * (1 - u) + B[ici] * u) * (1 - v) + (D[ici] * (1 - u) + C[ici] * u) * v) / pas).astype(np.int64))
    return np.unique(np.concatenate(out), axis=0)


def flottants(toile, pas=.008, appui=None):
    """Morceaux sans contact avec le reste. `appui` : fonction (P) -> bool, points considérés comme tenus (sol, mur)."""
    chef = list(range(len(toile.P)))

    def racine(i):
        while chef[i] != i:
            chef[i] = chef[chef[i]]
            i = chef[i]
        return i
    vus, depart = {}, 0
    voisins = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)]
    cases = []
    for P, F in zip(toile.P, toile.F):
        cases.append(_cases(P, np.where(F < 0, -1, F - depart), pas))
        depart += len(P)
    for i, cs in enumerate(cases):
        for c in map(tuple, cs.tolist()):
            vus.setdefault(c, i)
            a, b = racine(i), racine(vus[c])
            if a != b:
                chef[a] = b
    for c, i in vus.items():
        for d in voisins[14:]:
            j = vus.get((c[0] + d[0], c[1] + d[1], c[2] + d[2]))
            if j is not None:
                a, b = racine(i), racine(j)
                if a != b:
                    chef[a] = b
    if appui is None:
        bas = min(P[:, 2].min() for P in toile.P)
        appui = lambda P: P[:, 2] < bas + .02
    tenus = {racine(i) for i, P in enumerate(toile.P) if np.any(appui(P))}
    if not tenus:
        tenus = {max(set(map(racine, range(len(chef)))), key=lambda r: sum(racine(i) == r for i in range(len(chef))))}
    return [(i, toile.P[i].mean(0).round(3).tolist()) for i in range(len(chef)) if racine(i) not in tenus]


def _boucles(bords):
    """Range des arêtes de bord, point par point, dans la boucle dont elles font partie."""
    chef = {}

    def de(x):
        while chef.setdefault(x, x) != x:
            chef[x] = chef[chef[x]]
            x = chef[x]
        return x
    for x, y in bords:
        chef[de(x)] = de(y)
    return np.array([de(x) for x, _ in bords], int)


def _corps(toile):
    """Chaque morceau avec ses couvercles : une peau et les bouts qui la ferment sont posés à la suite, et ne font qu'un volume."""
    groupes, depart, peau = [], 0, None
    for i, (P, F) in enumerate(zip(toile.P, toile.F)):
        f = np.where(F < 0, -1, F - depart)
        depart += len(P)
        if peau is not None and len(f) == len(P) - 1 and (f[:, 3] < 0).all() and set(map(tuple, P[:-1].round(6).tolist())) <= peau:
            _, A, B = groupes[-1]
            groupes[-1] = (groupes[-1][0], np.concatenate([A, P]), np.concatenate([B, np.where(f < 0, -1, f + len(A))]))
            continue
        groupes.append((i, P, f))
        peau = set(map(tuple, P.round(6).tolist())) if i + 1 < len(toile.P) and len(toile.F[i + 1]) == len(toile.P[i + 1]) - 1 else None
    return groupes


def _bords(P, f):
    """Arêtes qui n'ont de face que d'un côté, et la place de chaque point. Les points se rejoignent par leur lieu : la couture d'une lecture n'est pas un bord."""
    _, place = np.unique(P.round(6), axis=0, return_inverse=True)
    place = place.reshape(-1)
    q = place[np.where(f < 0, f[:, :1], f)]
    a = np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 3]], q[:, [3, 0]]])
    aretes = set(map(tuple, a[a[:, 0] != a[:, 1]].tolist()))
    return np.array([(x, y) for x, y in sorted(aretes) if (y, x) not in aretes], int).reshape(-1, 2), place


def _ferme(P, f):
    return not len(_bords(P, f)[0])


def retournes(toile):
    """Morceaux fermés dont les faces regardent vers l'intérieur : invisibles dans Unreal."""
    faux = []
    for i, P, f in _corps(toile):
        q = np.where(f < 0, f[:, :1], f)
        A, B, C, D = (P[q[:, k]] - P.mean(0) for k in range(4))
        v = (np.einsum("ij,ij->i", A, np.cross(B, C)) + np.einsum("ij,ij->i", A, np.cross(C, D))).sum() / 6
        seuil = -1e-4 * np.prod(np.maximum(P.max(0) - P.min(0), 1e-4))
        if v >= seuil:
            continue
        bords, place = _bords(P, f)
        lieu = np.zeros((place.max() + 1, 3))
        lieu[place] = P - P.mean(0)
        X, Y = lieu[bords[:, 0]], lieu[bords[:, 1]]
        # Une nappe (un pan de mur, une feuille) a un long contour, au moins 3,5 fois la racine de sa surface ; un volume, au plus ses deux bouts ouverts.
        aire = (np.linalg.norm(np.cross(B - A, C - A), axis=1) + np.linalg.norm(np.cross(C - A, D - A), axis=1)).sum() / 2
        if np.linalg.norm(X - Y, axis=1).sum() >= 2 * np.sqrt(aire):
            continue
        # Un bout ouvert fausse le volume : on le bouche par son milieu avant de juger.
        if len(bords):
            boucle = _boucles(bords.tolist())
            for b in np.unique(boucle):
                k = boucle == b
                v += np.einsum("ij,ij->i", Y[k], np.cross(X[k], np.broadcast_to(X[k].mean(0), X[k].shape))).sum() / 6
        if v < seuil:
            faux.append(i)
    return faux


def verifie(toile, taille=None, triangles=None, appui=None, pas=.008, flotte=True):
    """Rend la liste des défauts. Vide : la pièce est bonne à montrer."""
    d = []
    P, F, T, M, C, G = toile.tout()
    if not (np.isfinite(P).all() and np.isfinite(T).all() and np.isfinite(C).all()):
        d.append("nombre invalide")
    inconnues = set(M) - set(TABLE["matieres"])
    if inconnues:
        d.append("matière inconnue : " + ", ".join(sorted(inconnues)))
    if F.max() >= len(P):
        d.append("face hors du maillage")
    q = np.where(F < 0, F[:, :1], F)
    aire = np.linalg.norm(np.cross(P[q[:, 2]] - P[q[:, 0]], P[q[:, 3]] - P[q[:, 1]]), axis=1) + np.linalg.norm(np.cross(P[q[:, 1]] - P[q[:, 0]], P[q[:, 2]] - P[q[:, 0]]), axis=1)
    vides = float((aire < 1e-10).mean())
    if vides > .02:
        d.append(f"{vides:.1%} de faces vides")
    r = retournes(toile)
    if r:
        d.append(f"{len(r)} morceaux à l'envers (faces vers l'intérieur), par exemple le n° {r[0]} vers {toile.P[r[0]].mean(0).round(3).tolist()}")
    t = P.max(0) - P.min(0)
    if taille is not None and np.any(t > np.array(taille) + .002):
        d.append(f"taille {np.round(t, 3).tolist()} au-delà de {list(taille)}")
    if triangles and toile.triangles > triangles:
        d.append(f"{toile.triangles} triangles pour {triangles}")
    if flotte:
        f = flottants(toile, pas, appui)
        if f:
            d.append(f"{len(f)} morceaux flottent, par exemple vers {f[0][1]}")
    return d


if __name__ == "__main__":
    import importlib
    import sys
    faux = 0
    for quoi in sys.argv[1:]:
        module, _, fonction = quoi.partition(":")
        fait = getattr(importlib.import_module(module), fonction)()
        for nom, t in (fait if isinstance(fait, dict) else {fait.nom: fait}).items():
            d = verifie(t)
            faux += bool(d)
            print(nom, t.triangles, "triangles", d or "bon")
    raise SystemExit(bool(faux))
