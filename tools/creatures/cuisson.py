"""La cuisson des bêtes : les images de `personnages.cuisson`, au bit près, faites à plusieurs et avec un masque de plus.

Les pièces sont relevées et peintes par lots de pixels, chaque processus écrivant à sa place dans une mémoire commune :
une image de 4096 pixels tient en quelques minutes sur quatre coeurs.

Le masque M dit au jeu où changer la couleur. Personne ne le peint : la peinture est une suite de mélanges, donc linéaire
en chacune de ses couleurs. En ajoutant un petit écart à une couleur de base et en repeignant, la différence donne
exactement la part de cette couleur dans chaque pixel, après l'usure, les coulures et la crasse. Son alpha dit où une
apparence rare prend d'abord : les creux, l'ombre, et ce qui regarde le ciel.
"""
from __future__ import annotations

import mmap
import multiprocessing as mp
from contextlib import contextmanager

import numpy as np

from personnages import cuisson as C
from personnages import matieres as M
from personnages.bruits import fbm, lisse
from personnages.maillage import croix2, unitaire

LOT = 120_000                                            # pixels confiés d'un coup à un processus
ECART = 2.0 ** -7                                        # petit écart ajouté à une couleur, exact en binaire
ZONES = ("flanc", "dessous", "corne")                    # canaux R, V et B du masque, comme dans `teinte.py`
PATIENCE = 180                                           # secondes sans aucun résultat avant de finir seul
_T: dict = {}                                            # ce que les processus se partagent, le temps d'une cuisson


def _partage(forme, genre=np.float32, valeur=0) -> np.ndarray:
    """Tableau posé dans une mémoire commune à tous les processus."""
    n = int(np.prod(forme))
    a = np.frombuffer(mmap.mmap(-1, max(n, 1) * np.dtype(genre).itemsize), genre, n).reshape(forme)
    if valeur:
        a[...] = valeur
    return a


def _copiable() -> bool:
    """Vrai si ce processus peut se dédoubler : OpenMP, s'il a déjà servi, l'interdit."""
    import numba
    try:
        return numba.threading_layer() != "omp"
    except ValueError:                                   # aucun calcul parallèle n'a encore eu lieu
        return True


def _a_plusieurs(f, taches, processus):
    if processus < 2 or len(taches) < 2 or not _copiable():
        return [f(t) for t in taches]
    with mp.get_context("fork").Pool(processus, initializer=_seul) as p:
        suite, r = p.imap_unordered(f, taches, chunksize=1), []
        try:
            for _ in taches:
                r.append(suite.next(timeout=PATIENCE))
            return r
        except mp.TimeoutError:                          # un processus né au mauvais moment peut rester bloqué
            p.terminate()
    return [f(t) for t in taches]                        # refaire un lot écrit les mêmes pixels à la même place


def _seul():
    """Un processus par coeur : chacun calcule sur un seul fil."""
    import numba
    numba.set_num_threads(1)


def _lots(pixels):
    """Morceaux de pièces, les plus gros d'abord."""
    l = [(k, i, min(i + LOT, len(q.ij))) for k, q in enumerate(pixels) for i in range(0, len(q.ij), LOT)]
    return sorted(l, key=lambda x: x[1] - x[2])


def _coupe(q, a, b):
    return q.ij[a:b, 0], q.ij[a:b, 1], q.tri[a:b], q.bar[a:b]


# ---- relief ------------------------------------------------------------------------------------------------------------
def _essai_masques(x, q) -> dict:
    """Noms des masques d'une pièce, appris sur quelques pixels."""
    s = np.unique(np.linspace(0, len(q.ij) - 1, 8).astype(int))
    return {k: np.asarray(v).dtype for k, v in x.piece.releve(x.leger, q.tri[s], q.bar[s])[2].items()}


def _releve(tache):
    k, a, b = tache
    x, (i, j, tri, bar) = _T["jeu"].tranches[k], _coupe(_T["pixels"][k], a, b)
    l = x.leger
    t = l.t[tri]
    P, N, m, f = x.piece.releve(l, tri, bar)
    _T["pos"][i, j], _T["nl"][i, j], _T["fixe"][i, j] = P, N, f
    _T["nt"][i, j] = (l.n[t] * bar[..., None]).sum(1)
    masques = _T["masques"][k]
    if set(m) != set(masques):
        raise RuntimeError(f"{x.piece.nom} : ses masques changent d'un lot à l'autre, {sorted(set(m) ^ set(masques))}")
    for n, v in m.items():
        masques[n][a:b] = v


# ---- occlusion -----------------------------------------------------------------------------------------------------------
def _ombres(points: dict, scenes: dict, processus, **reglages) -> dict:
    """`personnages.cuisson.occlusion` sur toutes les scènes ensemble. Chaque scène n'est rangée pour les rayons qu'une fois."""
    from personnages.rayons import Tireur
    if processus < 2 or not _copiable():
        return {k: C.occlusion(*scenes[k], p, n, processus=1, **reglages) for k, (p, n) in points.items()}
    r, lots, pas = {}, [], 20_000                        # les mêmes lots que l'original, donc les mêmes tirages
    try:
        for k, (p, n) in points.items():
            t = Tireur(*scenes[k])
            t.tire(np.zeros((1, 3)), np.array([[0, 0, 1.0]]), 1.0)
            C._SCENE[k] = dict(p=p + n * 0.16, n=n, tireur=t)
            r[k] = np.ones(len(p))
            lots += [(k, i, min(i + pas, len(p)), reglages["rayons"], reglages["portee"], reglages["graine"]) for i in range(0, len(p), pas)]
        for k, i, x in _a_plusieurs(_ombre, sorted(lots, key=lambda x: x[1] - x[2]), processus):
            r[k][i:i + len(x)] = x
    finally:
        for k in points:
            C._SCENE.pop(k, None)
    return r


def _ombre(tache):
    return tache[0], *C._travail_occlusion(tache)


# ---- peinture ----------------------------------------------------------------------------------------------------------
@contextmanager
def decale(module, nom, e):
    """Le temps d'une peinture, la paire de couleurs `module.nom` est plus claire de `e`."""
    garde = getattr(module, nom)
    setattr(module, nom, tuple(tuple(float(c) + e for c in x) for x in garde))
    try:
        yield
    finally:
        setattr(module, nom, garde)


def place(c) -> np.ndarray:
    """Où une mousse ou une nacre s'installe d'abord, de 0 à 1 : dans les creux, à l'ombre, et sur ce qui regarde le ciel."""
    v = 0.34 + 0.30 * np.clip(c.haut, -0.6, 1) + 0.34 * lisse(c.ao, 0.95, 0.35) + 0.22 * c.creux - 0.30 * c.vif
    return np.clip(v + 0.30 * fbm(c.P, 7.0, 4, c.graine + 901) + 0.16 * fbm(c.P, 1.4, 3, c.graine + 902), 0, 1)


def _couleur(nom, c, rivets):
    k = M.MATIERES[nom](c, rivets)
    return k.base.copy(), k


def _peint(tache):
    k, a, b = tache
    x, q = _T["jeu"].tranches[k], _T["pixels"][k]
    i, j, tri, bar = _coupe(q, a, b)
    fin, large, ao = _T["fin"][i, j], _T["large"][i, j], _T["ao"][i, j].astype(float)
    nt = _T["nt"][i, j].astype(float)

    def contexte():
        # une matière peut creuser la normale ou retoucher un masque : chaque peinture part du même état
        return M.Contexte(_T["pos"][i, j].astype(float), _T["nv"][i, j].astype(float), ao.copy(), lisse(fin, 0.9, 4.5), lisse(-fin, 0.7, 3.8),
                          np.clip(large * 1.6, -1, 1).astype(float), {n: v[a:b].copy() for n, v in _T["masques"][k].items()}, x.leger.zone[x.leger.t[tri, 0]], _T["graine"] + 100 * k)

    c, nom, rivets = contexte(), x.piece.matiere, x.piece.rivets()
    base, ru, me, al = M.peint(nom, c, rivets)
    if not (np.isfinite(base).all() and np.isfinite(ru).all() and np.isfinite(al).all()):
        raise RuntimeError(f"{x.piece.nom} : couleur invalide")
    ombre = 0.72 + 0.28 * c.ao                           # les recoins s'assombrissent un peu, comme pour les personnages
    _T["base"][i, j, :3], _T["base"][i, j, 3] = base * ombre[:, None], al
    _T["orm"][i, j] = np.column_stack([c.ao, ru, me])
    tg, sg = _T["tangentes"][k]
    n = C._en_tangent(c.N, nt, (tg[tri] * bar[..., None]).sum(1), sg[tri, 0])
    if not np.isfinite(n).all():
        raise RuntimeError(f"{x.piece.nom} : {(~np.isfinite(n).all(1)).sum()} normales invalides")
    _T["ntg"][i, j] = n
    if _T["masque"] is None:
        return
    _T["masque"][i, j, 3] = place(c)
    if _T["teintes"]:
        nue = _couleur(nom, contexte(), rivets)[0]
        for z, n in enumerate(ZONES):
            d = np.zeros(len(i))
            for module, attribut in _T["teintes"].get(n, ()):
                with decale(module, attribut, ECART):
                    d += (_couleur(nom, contexte(), rivets)[0] - nue).mean(1) / ECART
            _T["masque"][i, j, z] = np.clip(d * ombre, 0, 1)


# ---- une cuisson -------------------------------------------------------------------------------------------------------
def cuit(jeu, scenes: dict, taille=2048, sur=2, pas_occlusion=4, rayons=48, graine=7, journal=None, processus=4, teintes=None, masque=True, portee=16.0) -> dict:
    """Mêmes images que `personnages.cuisson.cuit`, lignes du haut vers le bas, et le masque M.

    `teintes` : zone -> [(module, nom)], les paires de couleurs que les livrées ont le droit de changer. `portee` : distance,
    en centimètres, au-delà de laquelle une pièce n'en assombrit plus une autre.
    """
    import cv2
    inconnues = set(teintes or ()) - set(ZONES)
    if inconnues:
        raise ValueError(f"zones de teinte inconnues : {sorted(inconnues)} ; il y a {', '.join(ZONES)}")
    n, dire = taille * sur, journal or (lambda *_: None)
    pixels, plein = C.balaye(jeu, n, debord=1.5)
    _T.clear()
    _T.update(jeu=jeu, pixels=pixels, graine=graine, teintes={k: list(v) for k, v in (teintes or {}).items()},
              pos=_partage((n, n, 3)), nl=_partage((n, n, 3)), nt=_partage((n, n, 3)), fixe=_partage((n, n), bool),
              masques=[{k: _partage((len(q.ij),)) for k in _essai_masques(x, q)} if len(q.ij) else {} for x, q in zip(jeu.tranches, pixels)])
    try:
        ide, signe, k0 = np.full((n, n), -1, np.int32), np.zeros((n, n), np.float32), 0
        for x, q in zip(jeu.tranches, pixels):
            l, (i, j) = x.leger, q.ij.T
            ide[i, j] = k0 + l.ilot[l.t[q.tri, 0]]
            signe[i, j] = np.sign(croix2(x.uv[l.t[:, 1]] - x.uv[l.t[:, 0]], x.uv[l.t[:, 2]] - x.uv[l.t[:, 0]]))[q.tri]
            k0 += int(l.ilot.max()) + 1
        lots = _lots(pixels)
        _a_plusieurs(_releve, lots, processus)
        dire("relief relevé")
        pos, nl = _T["pos"], _T["nl"]
        nv = C._normales_image(pos, ide, signe, nl, _T["fixe"], 1.0 / (jeu.texels_par_cm * n))
        # courbure fine (usure des arêtes) puis large (plis, volumes)
        fin = C.flou(C._courbure(pos, unitaire(C.flou(nv, plein, 0.9 * sur) + 1e-9).astype(np.float32), ide), plein, 0.6 * sur)
        large = C.flou(C._courbure(pos, unitaire(C.flou(nv, plein, 6.0 * sur) + 1e-9).astype(np.float32), ide), plein, 3.0 * sur)
        dire("normales et courbure")
        s, dec, par_scene = pas_occlusion, pas_occlusion // 2, {}
        petit, couvert = np.ones((n // s, n // s), np.float32), np.zeros((n // s, n // s), bool)
        for x, q in zip(jeu.tranches, pixels):
            g = (q.ij[:, 0] % s == dec) & (q.ij[:, 1] % s == dec)
            par_scene.setdefault(getattr(x.piece, "scene", "tout"), []).append(q.ij[g])
        ou = {k: np.concatenate(l).T for k, l in par_scene.items()}
        vus = _ombres({k: (pos[i, j].astype(float), unitaire(nl[i, j].astype(float))) for k, (i, j) in ou.items()}, scenes, processus, rayons=rayons, graine=graine, portee=portee)
        for k, (i, j) in ou.items():
            petit[i // s, j // s], couvert[i // s, j // s] = vus[k], True
        ao = np.clip(cv2.resize(C.etale(C.flou(petit, couvert, 0.8), couvert, 6), (n, n), interpolation=cv2.INTER_LINEAR), 0, 1)
        dire("occlusion")
        _T.update(nv=nv, fin=fin, large=large, ao=ao, tangentes=[C.tangentes(x.leger.v, x.leger.n, x.leger.t, x.uv) for x in jeu.tranches],
                  base=_partage((n, n, 4)), orm=_partage((n, n, 3)), ntg=_partage((n, n, 3)), masque=_partage((n, n, 4)) if masque else None)
        _a_plusieurs(_peint, lots, processus)
        dire("matières")
        images = {k: np.asarray(_T[k]) for k in ("base", "orm", "ntg")} | ({"masque": _T["masque"]} if masque else {})
        images = {k: C.etale(v, plein, 8 * sur) for k, v in images.items()}
    finally:
        _T.clear()
    ntg = images["ntg"]
    ntg[~plein & (np.abs(ntg).sum(-1) == 0)] = (0, 0, 1)
    while sur > 1:
        images = {k: C.moitie(v) for k, v in images.items()}
        sur //= 2
    base, orm, ntg = images["base"], images["orm"], images["ntg"]
    # une normale moyennée raccourcit : ce relief perdu devient de la rugosité
    lon = np.linalg.norm(ntg, axis=-1)
    orm[..., 1] = np.sqrt(np.clip(orm[..., 1] ** 2 + 0.35 * np.clip(1 - lon, 0, 0.5), 0, 1))
    ntg = ntg / np.maximum(lon, 1e-6)[..., None]
    r = {"BC": np.concatenate([C.srgb(base[..., :3]), base[..., 3:]], -1),
         "N": np.stack([ntg[..., 0], -ntg[..., 1], ntg[..., 2]], -1) * 0.5 + 0.5,      # vert vers le bas : convention DirectX
         "ORM": orm} | ({"M": images["masque"]} if masque else {})
    return {k: C.octets(v)[::-1] for k, v in r.items()}
