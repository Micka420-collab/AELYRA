# SPDX-License-Identifier: GPL-3.0-or-later
"""Cuisson : la sculpture est lue depuis le modèle du jeu, texel par texel, puis ses matières sont calculées en une image.

1. Le modèle du jeu est mis en triangles et ses îlots sont rangés dans une texture (atlas.py).
2. Pour chaque texel, un rayon cherche la sculpture ; position, normale et mesures du point touché sont gardées.
3. Cycles rend une plaque qui couvre la texture. Les matières y lisent ces mesures au lieu du maillage. Une seule image
   suffit, car chaque sortie (couleur, lueur, rugosité, métal, relief) part dans son propre canal.
4. Le relief devient une normale, écrite dans le repère tangent que le moteur recalculera (MikkTSpace, sens DirectX).
"""
from __future__ import annotations

import math
import os
import tempfile
from dataclasses import dataclass, field

import numpy as np

from . import atlas as A
from . import couture as couture_
from . import scene as S
from .noeuds import Graphe, V

ANGLE = 70.0          # une arête plus vive que cela est une couture et une cassure de l'éclairage
RASANT = 0.35         # angle de vue supposé là où une matière change selon le regard
CANAUX = ("couleur", "lueur", "valeurs", "suite")


@dataclass
class Bas:
    """Modèle du jeu, une ligne par triangle, prêt à cuire et à exporter."""
    noms: list                      # nom de chaque pièce
    piece: np.ndarray               # pièce de chaque triangle
    v: np.ndarray                   # (n, 3, 3) coins
    n: np.ndarray                   # (n, 3, 3) normales des coins
    t: np.ndarray                   # (n, 3, 3) tangentes
    signe: np.ndarray               # (n, 3) sens de la bitangente
    uv: np.ndarray                  # (n, 3, 2) de 0 à 1, V vers le haut
    ech: float                      # pixels par centimètre
    plein: float                    # part de la texture occupée
    taille: tuple                   # largeur et hauteur de la texture
    genre: list = field(default_factory=list)   # « opaque », « verre » ou « liquide », par pièce
    maillages: list = field(default_factory=list)


# ---- modèle du jeu ------------------------------------------------------------------------------------------------
def _coins(m):
    """Triangles et UV par coin, dans le même ordre que Maillage.tri()."""
    return m.tri(), np.concatenate([m.ut, m.uq[:, [0, 1, 2]], m.uq[:, [0, 2, 3]]])


def _propre(m):
    """Triangles d'aire non nulle."""
    t, uv = _coins(m)
    _, a = A.normales_faces(m.v, t)
    b = a > 1e-7
    return t[b], uv[b]


def _maillage(nom, v, t, uv):
    import bpy
    me = bpy.data.meshes.new(nom)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", np.asarray(v, np.float32).ravel())
    me.loops.add(3 * len(t))
    me.loops.foreach_set("vertex_index", np.asarray(t, np.int32).ravel())
    me.polygons.add(len(t))
    me.polygons.foreach_set("loop_start", np.arange(len(t), dtype=np.int32) * 3)
    me.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
    me.update(calc_edges=True)
    couche = me.uv_layers.new(name="UV")
    couche.data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    return me


def _lit_coins(me, nom, n=3):
    a = np.empty(len(me.loops) * n, np.float32)
    if nom == "normal":
        me.corner_normals.foreach_get("vector", a)
    else:
        me.loops.foreach_get(nom, a)
    return a.reshape(-1, 3, n) if n > 1 else a.reshape(-1, 3)


def _normales_ponderees(nom, v, t, uv, angle):
    """Normales de coin : les grandes faces commandent, les arêtes vives restent vives."""
    import bpy
    me = _maillage(nom, v, t, uv)
    me.set_sharp_from_angle(angle=math.radians(angle))
    o = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(o)
    mod = o.modifiers.new("poids", "WEIGHTED_NORMAL")
    mod.mode, mod.keep_sharp, mod.weight = "FACE_AREA_WITH_ANGLE", True, 50
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    n = _lit_coins(ev.to_mesh(), "normal").copy()
    ev.to_mesh_clear()
    bpy.data.objects.remove(o)
    return me, n


def prepare_bas(objet, cote, cote_y=None, angle=ANGLE):
    """Range les îlots de l'objet et calcule le repère tangent de chaque coin."""
    cote_y = cote_y or cote
    donnees, aire = [], 0.0
    for p in objet.pieces:
        t, uv = _propre(p.m)
        donnees.append((p.m.v, t, uv))
        e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
        aire += float(np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum() / 2)
    longueur = 0.90 * max(cote, cote_y) / math.sqrt(cote * cote_y * 0.80 / max(aire, 1e-6))
    liste = []
    for k, (v, t, uv) in enumerate(donnees):
        v, t, uv, tr = A.tranche(v, t, uv, longueur)
        donnees[k] = (v, t, uv)
        liste += A.decoupe(k, v, t, uv, longueur, angle, tr)
    pix, ech, plein = A.range_(liste, cote, cote_y)
    uvs = [np.zeros((len(t), 3, 2)) for _, t, _ in donnees]
    for i, p in zip(liste, pix):
        uvs[i.piece][i.faces] = p
    b = Bas([p.nom for p in objet.pieces], *[None] * 6, ech, plein, (cote, cote_y))
    ps, vs, ns, ts, ss, us = [], [], [], [], [], []
    for k, ((v, t, _), u) in enumerate(zip(donnees, uvs)):
        u = u / (cote, cote_y)
        me, n = _normales_ponderees(b.noms[k], v, t, u, angle)
        me.normals_split_custom_set(n.reshape(-1, 3).tolist())
        me.calc_tangents(uvmap="UV")
        ps.append(np.full(len(t), k)), vs.append(v[t]), us.append(u)
        ns.append(_lit_coins(me, "normal")), ts.append(_lit_coins(me, "tangent")), ss.append(_lit_coins(me, "bitangent_sign", 1))
        me.free_tangents()
        b.maillages.append(me)
    b.piece, b.v, b.n, b.t, b.signe, b.uv = (np.concatenate(x) for x in (ps, vs, ns, ts, ss, us))
    return b


# ---- lecture de la sculpture --------------------------------------------------------------------------------------
@dataclass
class Haut:
    v: np.ndarray
    t: np.ndarray
    n: np.ndarray            # normales des coins
    uv: np.ndarray
    dessin: np.ndarray
    att: dict
    mat: np.ndarray          # matière de chaque triangle


def _lit_piece(p, mat):
    me = S.maille("lu", p.m, p.vif, None, valide=False)
    a = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get("vector", a)
    a = a.reshape(-1, 3)
    nq = len(p.m.q)
    q, t3 = a[:4 * nq].reshape(-1, 4, 3), a[4 * nq:].reshape(-1, 3, 3)
    import bpy
    bpy.data.meshes.remove(me)
    t, uv = _coins(p.m)
    d = np.zeros((len(p.m.v), 2)) if p.dessin is None else np.asarray(p.dessin, float)
    return Haut(p.m.v, t, np.concatenate([t3, q[:, [0, 1, 2]], q[:, [0, 2, 3]]]), uv, d, p.m.att, np.full(len(t), mat))


def _reunit(hauts):
    k = np.cumsum([0] + [len(h.v) for h in hauts])
    noms = sorted(set().union(*[h.att for h in hauts]))
    return Haut(np.concatenate([h.v for h in hauts]), np.concatenate([h.t + d for h, d in zip(hauts, k)]),
                np.concatenate([h.n for h in hauts]), np.concatenate([h.uv for h in hauts]), np.concatenate([h.dessin for h in hauts]),
                {a: np.concatenate([np.asarray(h.att.get(a, np.zeros(len(h.v))), np.float32) for h in hauts]) for a in noms},
                np.concatenate([h.mat for h in hauts]))


def attache(haut, bas):
    """Pièces de la sculpture lues par chaque pièce du jeu. Celles qui n'existent qu'en sculpture vont sur la plus proche."""
    from scipy.spatial import cKDTree
    index = {p.nom: k for k, p in enumerate(bas.pieces)}
    r, seules = [[] for _ in bas.pieces], []
    for p in haut.pieces:
        if p.nom in index:
            r[index[p.nom]].append(p)
        elif not p.flotte:
            seules.append(p)
    vides = [bas.pieces[k].nom for k, x in enumerate(r) if not x]
    if vides:
        raise ValueError(f"{bas.id} : pièces sans sculpture : {', '.join(vides)}")
    if seules:
        # l'hôte est la pièce dont la sculpture passe au plus près ; une âme cachée sous un cordage suit le cordage
        arbres = [cKDTree(np.concatenate([p.m.v for p in x])[::7]) for x in r]
        for p in seules:
            e = p.m.v[:: max(1, len(p.m.v) // 400)]
            r[int(np.argmin([np.median(a.query(e)[0]) for a in arbres]))].append(p)
    return r


def _scene_rayons(h):
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene
    sc = EmbreeScene()
    TriangleMesh(sc, h.v.astype(np.float32), h.t.astype(np.int32))
    return sc


def _tir(sc, o, d, portee):
    x = sc.run(np.ascontiguousarray(o.astype(np.float32)), np.ascontiguousarray(d.astype(np.float32)), np.broadcast_to(np.float32(portee), len(o)).copy(), output=1)
    return x["primID"], x["u"], x["v"], x["tfar"], (x["Ng"] * d).sum(1) < 0


def _rayons(h, P, N, recul):
    """Point de la sculpture en face de chaque texel, vu depuis l'extérieur.

    Le rayon part de `recul` au-dessus du modèle. S'il ne touche pas là où un départ tout proche aurait touché, deux cas :
    des brins mêlés (corde, tresse), où seul le dehors compte, ou une autre partie de la pièce qui passe au-dessus. On
    traverse alors la matière en comptant les entrées et les sorties, et on garde l'entrée depuis le vide la plus proche."""
    sc, n = _scene_rayons(h), len(P)
    prim, bu, bv = np.full(n, -1), np.zeros(n, np.float32), np.zeros(n, np.float32)
    haut = np.zeros(n, np.float32)                     # hauteur du point touché au-dessus du modèle
    reste = np.arange(n)
    for e in (recul, recul * 2.2):
        if not len(reste):
            break
        i, u, v, t, face = _tir(sc, P[reste] + N[reste] * e, -N[reste], 2.2 * e + 0.01)
        ok = (i >= 0) & face
        k = reste[ok]
        prim[k], bu[k], bv[k], haut[k] = i[ok], u[ok], v[ok], e - t[ok]
        reste = reste[~ok]
    # départ tout proche : s'il trouve plus près, la réponse est à vérifier
    pres = recul * 0.22 + 0.004
    j = np.where((prim >= 0) & (haut > pres))[0]
    if len(j):
        i, u, v, t, face = _tir(sc, P[j] + N[j] * pres, -N[j], 2.2 * pres + 0.01)
        j = j[(i >= 0) & face]
    if len(j):
        e = haut[j] + 0.002
        dedans, avance = np.zeros(len(j), int), np.zeros(len(j), np.float32)
        actif, mieux = np.arange(len(j)), np.abs(haut[j]).copy()
        fin_ = e + recul + 0.01
        for _ in range(14):
            if not len(actif):
                break
            q = j[actif]
            i, u, v, t, face = _tir(sc, P[q] + N[q] * (e[actif] - avance[actif])[:, None], -N[q], 1e3)
            a = avance[actif] + t
            ok = (i >= 0) & (a <= fin_[actif])
            actif, i, u, v, a, face = actif[ok], i[ok], u[ok], v[ok], a[ok], face[ok]
            entre = face & (dedans[actif] == 0)
            s = np.abs(e[actif] - a)
            g = entre & (s < mieux[actif] - 1e-4)
            k = j[actif[g]]
            prim[k], bu[k], bv[k] = i[g], u[g], v[g]
            mieux[actif[g]] = s[g]
            dedans[actif] = np.maximum(dedans[actif] + np.where(face, 1, -1), 0)
            avance[actif] = a + 2e-4
    return prim, bu, bv, reste


def lit_sculpture(haut, bas, b, matieres, finesse=2):
    """Tampon de la texture : position, normale, UV, mesures et matière du point de sculpture en face de chaque texel.

    `finesse` : la normale est la moyenne de finesse × finesse rayons par texel, les autres mesures viennent du centre."""
    from scipy.spatial import cKDTree
    L, H = b.taille
    num, w1, w2, bord = A.texels(b.uv * (L, H), L, H, 2.0)
    masque = num >= 0
    f = num[masque]
    w = np.stack([1 - w1[masque] - w2[masque], w1[masque], w2[masque]], 1)[..., None]
    P, N = (b.v[f] * w).sum(1), (b.n[f] * w).sum(1)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    # pas d'un texel sur la surface, pour décaler les rayons de la normale
    e1, e2 = b.v[f][:, 1] - b.v[f][:, 0], b.v[f][:, 2] - b.v[f][:, 0]
    q = b.uv[f] * (L, H)
    d1, d2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
    det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
    det = np.where(np.abs(det) < 1e-9, 1e9, det)[:, None]
    dx, dy = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det, (e2 * d1[:, :1] - e1 * d2[:, :1]) / det
    groupes = attache(haut, bas)
    noms = sorted({a for p in haut.pieces for a in p.m.att})
    T = {"pos": np.zeros((len(f), 3), np.float32), "nor": np.zeros((len(f), 3), np.float32), "uv": np.zeros((len(f), 2), np.float32),
         "dessin": np.zeros((len(f), 2), np.float32), "mat": np.zeros(len(f), np.int32), **{a: np.zeros(len(f), np.float32) for a in noms}}
    rates, pas = 0, [((i + 0.5) / finesse - 0.5, (j + 0.5) / finesse - 0.5) for i in range(finesse) for j in range(finesse)] if finesse > 1 else []
    for k, pieces in enumerate(groupes):
        ici = np.where(b.piece[f] == k)[0]
        if not len(ici):
            continue
        h = _reunit([_lit_piece(p, matieres[p.matiere_cle]) for p in pieces])
        arbre = cKDTree(h.v)
        d = arbre.query(P[ici[:: max(1, len(ici) // 4000)]])[0]
        recul = max(float(np.percentile(d, 99.5)), 0.01) * 1.25 + 0.01
        prim, u, v, reste = _rayons(h, P[ici], N[ici], recul)
        if len(reste):                                  # rien en face : le sommet le plus proche fait foi
            rates += len(reste)
            i = arbre.query(P[ici[reste]])[1]
            de = np.zeros(len(h.v), np.int64)
            for c in (0, 1, 2):
                de[h.t[:, c]] = np.arange(len(h.t)) * 3 + c
            prim[reste], c = de[i] // 3, de[i] % 3
            u[reste], v[reste] = c == 1, c == 2
        w_ = np.stack([1 - u - v, u, v], 1)
        t = h.t[prim]
        T["pos"][ici] = (h.v[t] * w_[..., None]).sum(1)
        T["uv"][ici] = (h.uv[prim] * w_[..., None]).sum(1)
        T["dessin"][ici] = (h.dessin[t] * w_[..., None]).sum(1)
        T["mat"][ici] = h.mat[prim]
        for a, x in h.att.items():
            T[a][ici] = (x[t] * w_).sum(1)
        n0 = (h.n[prim] * w_[..., None]).sum(1)
        n = n0 if not pas else 0
        for x, y in pas:
            p2, u, v, _ = _rayons(h, P[ici] + dx[ici] * x + dy[ici] * y, N[ici], recul)
            w_ = np.stack([1 - u - v, u, v], 1)
            n = n + np.where((p2 >= 0)[:, None], (h.n[p2] * w_[..., None]).sum(1), n0)
        T["nor"][ici] = n
    n = np.linalg.norm(T["nor"], axis=1, keepdims=True)
    T["nor"] = np.where(n > 1e-6, T["nor"] / np.maximum(n, 1e-9), N)
    return dict(masque=masque, num=num, bord=bord, poids=w[..., 0], T=T, rates=rates / max(len(f), 1), noms=noms)


# ---- matières lues dans la texture ----------------------------------------------------------------------------------
class GrapheCuit(Graphe):
    """Même langage que les matières, mais chaque mesure vient d'une image de la texture au lieu du maillage."""

    def __init__(s, arbre, images, rapport):
        super().__init__(arbre)
        s.images, s.vu = images, {}
        g = s.noeud("ShaderNodeNewGeometry")
        s.lieu = V(s, g.outputs["Position"], "v") * (1.0, rapport, 0.0)

    def _canal(s, nom):
        if nom in s.vu:
            return s.vu[nom]
        img, i = s.images.get(nom, (None, 0))
        if img is None:                             # mesure absente : zéro, comme un attribut absent
            v = s.noeud("ShaderNodeValue")
            v.outputs[0].default_value = 0.0
            r = V(s, v.outputs[0], "f")
        else:
            cle = "img:" + img.name
            if cle not in s.vu:
                n = s.noeud("ShaderNodeTexImage", image=img, extension="EXTEND", interpolation="Linear")
                s.pose(n.inputs[0], s.lieu)
                s.vu[cle] = V(s, n.outputs[0], "v")
            r = s.vu[cle] if i is None else (s.vu[cle].x, s.vu[cle].y, s.vu[cle].z)[i]
        s.vu[nom] = r
        return r

    def att(s, nom, vecteur=False):
        return s._canal(nom)

    def uv(s, nom="UV"):
        return s._canal("dessin" if nom == "dessin" else "uv")

    def normale(s):
        return s._canal("nor")

    def rasant(s, ior=1.45):
        v = s.noeud("ShaderNodeValue")
        v.outputs[0].default_value = RASANT
        return V(s, v.outputs[0], "f")


def _image(nom, a, L, H):
    import bpy
    img = bpy.data.images.new(nom, L, H, alpha=True, float_buffer=True, is_data=True)
    x = np.ones((H, L, 4), np.float32)
    x[..., :a.shape[-1]] = a
    img.pixels.foreach_set(x.ravel())
    img.update()
    return img


def _sorties(g, m):
    """Réglages d'une matière, ramenés à ce qu'un moteur de jeu sait lire. Renvoie (genre, quatre triplets)."""
    s = m
    couleur, rug, metal = s.get("couleur", (0.5, 0.5, 0.5)), s.get("rug", 0.5), s.get("metal", 0.0)
    lueur, force, genre = s.get("lueur", (0.0, 0.0, 0.0)), s.get("force", 1.0) if "lueur" in s else 0.0, "opaque"
    if "vernis" in s:                                # une couche brillante lisse surtout les reflets
        rug = g.mel(rug, s.get("vernis_rug", 0.08), 0.55 * s["vernis"] if not isinstance(s["vernis"], V) else s["vernis"] * 0.55)
    if s.get("verre"):
        genre = "verre"
        if "volume" in s:
            x, genre = s["volume"], "liquide"
            couleur = g.mel(x["teinte"], x.get("diffuse_teinte", x["teinte"]), 0.35)
            if "lueur" in x:
                lueur, force = x["lueur"]
    f3 = lambda a, b, c: g.xyz(a, b, c)
    return genre, (couleur, lueur, f3(rug, metal, force), f3(s["relief"] if s.get("relief") is not None else 0.0, s.get("alpha", 1.0) if s.get("alpha") is not None else 1.0, 0.0))


def _matiere(nom, f, par, images, rapport):
    import bpy
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    g = GrapheCuit(m.node_tree, images, rapport)
    genre, quatre = _sorties(g, f(g, **par))
    for canal, val in zip(CANAUX, quatre):
        a = g.noeud("ShaderNodeOutputAOV", aov_name=canal)
        g.pose(a.inputs["Color"], g.triplet(val) if isinstance(val, V) else val)
    e = g.noeud("ShaderNodeEmission")
    e.inputs[1].default_value = 1.0
    o = g.noeud("ShaderNodeOutputMaterial")
    g.a.links.new(e.outputs[0], o.inputs[0])
    return m, genre


def _bandes(mat, masque, n, L):
    """Rectangles d'un texel de haut qui couvrent exactement les texels de chaque matière."""
    x = np.where(masque, mat, -1)
    p = np.pad(x, ((0, 0), (1, 1)), constant_values=-2)
    change = p[:, 1:] != p[:, :-1]
    j, i = np.nonzero(change)
    fin = np.concatenate([(j[1:] == j[:-1]), [False]])
    j, a, b = j[fin], i[fin], np.concatenate([i[1:], [0]])[fin]
    c = x[j, a]
    g = c >= 0
    return j[g], a[g], b[g], c[g]


def calcule_matieres(liste, tampon, b, echantillons=6, fils=0):
    """Rend toutes les matières d'un coup, à plat dans la texture. `liste` : (nom, recette, réglages) par numéro."""
    import bpy
    L, H = b.taille
    masque, T = tampon["masque"], tampon["T"]
    from scipy.ndimage import distance_transform_edt
    voisin = distance_transform_edt(~masque, return_distances=False, return_indices=True)
    numero = np.zeros((H, L), np.int64)
    numero[masque] = np.arange(masque.sum())
    numero = numero[tuple(voisin)]
    S.neuf()
    sc = bpy.context.scene
    images = {}
    for nom in ("pos", "nor", "uv", "dessin"):
        images[nom] = (_image(nom, T[nom][numero], L, H), None)
    noms = tampon["noms"]
    for k in range(0, len(noms), 3):
        lot = noms[k:k + 3]
        img = _image("mesures%d" % k, np.stack([T[a][numero] for a in lot], -1), L, H)
        for i, a in enumerate(lot):
            images[a] = (img, i)
    genres, mats = [], []
    for k, (nom, f, par) in enumerate(liste):
        m, genre = _matiere(f"{k}_{nom}", f, par, images, L / H)
        mats.append(m), genres.append(genre)
    M = np.zeros((H, L), np.int32)
    M[masque] = T["mat"]
    j, x0, x1, c = _bandes(M, masque, len(liste), L)
    v = np.zeros((len(j) * 4, 3), np.float32)
    v[0::4, 0], v[1::4, 0], v[2::4, 0], v[3::4, 0] = x0 / L, x1 / L, x1 / L, x0 / L
    v[0::4, 1], v[1::4, 1], v[2::4, 1], v[3::4, 1] = j / L, j / L, (j + 1) / L, (j + 1) / L
    me = bpy.data.meshes.new("plaque")
    me.vertices.add(len(v)), me.vertices.foreach_set("co", v.ravel())
    me.loops.add(len(v)), me.loops.foreach_set("vertex_index", np.arange(len(v), dtype=np.int32))
    me.polygons.add(len(j)), me.polygons.foreach_set("loop_start", np.arange(len(j), dtype=np.int32) * 4)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", c.astype(np.int32))
    me.update(calc_edges=True)
    o = bpy.data.objects.new("plaque", me)
    sc.collection.objects.link(o)
    cam = bpy.data.cameras.new("dessus")
    cam.type, cam.ortho_scale, cam.clip_start, cam.clip_end = "ORTHO", max(1.0, H / L), 0.1, 3.0
    co = bpy.data.objects.new("dessus", cam)
    co.location = (0.5, H / L / 2, 1.0)
    sc.collection.objects.link(co)
    sc.camera = co
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device, cy.samples, cy.use_adaptive_sampling, cy.use_denoising = "CPU", echantillons, False, False
    cy.max_bounces, cy.pixel_filter_type = 0, "BOX"
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = L, H, 100
    if fils:
        sc.render.threads_mode, sc.render.threads = "FIXED", fils
    vl = sc.view_layers[0]
    for canal in CANAUX:
        a = vl.aovs.add()
        a.name, a.type = canal, "COLOR"
    s = sc.render.image_settings
    s.media_type = "MULTI_LAYER_IMAGE"
    s.file_format, s.color_depth, s.exr_codec = "OPEN_EXR_MULTILAYER", "32", "NONE"
    with tempfile.TemporaryDirectory() as d:
        sc.render.filepath = os.path.join(d, "a.exr")
        bpy.ops.render.render(write_still=True)
        r = {canal: S.passe_exr(os.path.join(d, "a.exr"), "." + canal)[::-1] for canal in CANAUX}
    return r, genres


# ---- textures finales -------------------------------------------------------------------------------------------------
def _pente(h, meme, axe):
    """Dérivée du relief entre texels d'une même matière et d'un même îlot."""
    d = np.diff(h, axis=axe)
    ok = np.diff(meme, axis=axe) == 0
    d = np.where(ok, d, 0)
    z = [(0, 0), (0, 0)]
    a, b = list(z), list(z)
    a[axe], b[axe] = (1, 0), (0, 1)
    s = np.pad(d, a) + np.pad(d, b)
    n = np.pad(ok.astype(np.float32), a) + np.pad(ok.astype(np.float32), b)
    return s / np.maximum(n, 1)


def compose(b, tampon, r, eclat=2.0):
    """Assemble BC (alpha : éclat), ORM et N, en 8 bits, première ligne en haut."""
    L, H = b.taille
    masque, T, num = tampon["masque"], tampon["T"], tampon["num"]
    f = num[masque]
    w = tampon["poids"][..., None]
    N, Ta = (b.n[f] * w).sum(1), (b.t[f] * w).sum(1)
    si = np.sign((b.signe[f] * w[..., 0]).sum(1))[:, None]
    B = np.cross(N, Ta) * si
    # repère tangent non redressé, comme dans le moteur : on inverse la matrice entière
    n = T["nor"]
    det = (Ta * np.cross(B, N)).sum(1)
    det = np.where(np.abs(det) < 1e-9, 1e-9, det)[:, None]
    x = np.stack([(n * np.cross(B, N)).sum(1), (n * np.cross(N, Ta)).sum(1), (n * np.cross(Ta, B)).sum(1)], 1) / det
    x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)
    # relief de la matière, ajouté comme une pente
    h = r["suite"][..., 0]
    meme = np.full((H, L), -1, np.int64)
    meme[masque] = T["mat"].astype(np.int64) * 100003 + b.piece[f]
    px, py = _pente(h, meme, 1)[masque] * b.ech, _pente(h, meme, 0)[masque] * b.ech
    px, py = np.clip(px, -1.6, 1.6), np.clip(py, -1.6, 1.6)
    z = np.maximum(x[:, 2], 0.18)
    y = np.stack([x[:, 0] / z - px, x[:, 1] / z - py, np.ones(len(z))], 1)
    y /= np.linalg.norm(y, axis=1, keepdims=True)
    y[:, 1] *= -1                                     # sens DirectX
    couleur, lueur, val = r["couleur"][masque], r["lueur"][masque], r["valeurs"][masque]
    e = np.maximum(lueur * val[:, 2:3], 0)
    em, cm = e.max(1, keepdims=True), couleur.max(1, keepdims=True)
    part = np.clip(em / np.maximum(em + cm * 0.9, 1e-6), 0, 1) ** 0.8
    teinte = np.clip(couleur, 0, 1) * (1 - part) + lueur / np.maximum(lueur.max(1, keepdims=True), 1e-6) * part
    srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-9), 1 / 2.4) - 0.055)
    bc = np.concatenate([srgb(np.clip(teinte, 0, 1)), np.clip(em / eclat, 0, 1) ** 0.5], 1)
    orm = np.stack([np.clip(T["occ"], 0, 1) if "occ" in T else np.ones(len(f)), np.clip(val[:, 0], 0.04, 1), np.clip(val[:, 1], 0, 1)], 1)
    r8 = lambda a: (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    out = {}
    for nom, a in (("BC", bc), ("ORM", orm), ("N", y * 0.5 + 0.5)):
        c = a.shape[1]
        im = np.zeros((H, L, c), np.uint8)
        im[masque] = r8(a)
        im = A.remplit(im, masque)
        if c == 4:
            im[..., 3][~masque] = 0
        out[nom] = im[::-1]
    return out


def cuit(haut, bas, cote=1024, cote_y=None, echantillons=6, fils=0, famille=""):
    """Cuit un objet. `famille` : le tracé de la couture des trempes, pour une arme. Renvoie le modèle rangé, les textures et le compte rendu."""
    import time
    t0 = time.time()
    liste, index = [], {}
    for p in haut.pieces:
        nom, f, par = p.matiere
        cle = (nom, f.__module__, f.__name__, repr(sorted(par.items(), key=lambda x: x[0])))
        if cle not in index:
            index[cle] = len(liste)
            liste.append((nom, f, par))
        p.matiere_cle = cle
    S.neuf()
    b = prepare_bas(bas, cote, cote_y)
    t1 = time.time()
    tampon = lit_sculpture(haut, bas, b, index)
    t2 = time.time()
    r, genres = calcule_matieres(liste, tampon, b, echantillons, fils)
    t3 = time.time()
    couture, dit = couture_.masque(famille, haut, bas, b, tampon)
    tex = compose(b, tampon, r)
    if couture is not None:
        tex["Couture"] = couture_.texture(couture, tampon["masque"])
    # le genre d'une pièce est celui de sa propre matière, pas celui d'un détail posé dessus
    par_nom = {p.nom: genres[index[p.matiere_cle]] for p in haut.pieces}
    b.genre = [par_nom[n] for n in b.noms]
    b.maillages = []                                  # effacés avec la scène : l'export les refait
    infos = dict(trempe=dit, pixels_par_cm=round(b.ech, 1), occupe=round(b.plein, 3), rates=round(tampon["rates"], 5), triangles=int(len(b.v)),
                 secondes=dict(rangement=round(t1 - t0, 1), rayons=round(t2 - t1, 1), matieres=round(t3 - t2, 1), textures=round(time.time() - t3, 1)))
    return b, tex, infos
