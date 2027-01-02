# SPDX-License-Identifier: GPL-3.0-or-later
"""Écrit les corps, la voile, les cordes et les objets d'une scène cuite, au format FBX, pour l'importateur d'Unreal.

    python tools/scenes/maillages.py <cuisson.json> <corps> <voile.npz> <mpfb2> <sortie> [--part 0 --parts 4] [--seulement nom,nom]
    python tools/scenes/maillages.py --textes <encre.npy> <sortie>          les deux images : la toile écrite, les yeux

Demande le module bpy. Centimètres, Z en haut. Unreal retourne l'axe Y à la lecture : Blender reçoit donc (x, -y, z), et
chaque os y est posé le long de Y, sans rotation ; dans Unreal il n'a alors aucune rotation au repos, comme cuire.py l'attend.
Les corps et les décors d'ici sont des remplaçants d'essai : les personnages du jeu prendront leur place avec les mêmes gestes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI / "apercu")]

MIROIR = np.array([1., -1, 1])
MATIERES = {0: "peau", 1: "toile", 2: "laine", 3: "cuir", 4: "cheveu", 5: "oeil", 6: "marque", 10: "bois", 11: "pierre", 12: "bois", 13: "pierre", 14: "bois", 15: "voile", 16: "papier", 17: "flamme", 18: "verre", 19: "metal", 20: "verre", 22: "toile", 23: "corde", 24: "liquide", 25: "pierre", 26: "faience", 27: "bois", 40: "fibre", 41: "goutte", 42: "vapeur", 43: "filet"}
IRIS = [(.085, .045, .02), (.05, .028, .014), (.10, .085, .035), (.055, .075, .085), (.05, .07, .04)]


def propre(nom):
    from cuire import propre as f
    return f(nom)


def ecran(c):
    """De la lumière à la couleur d'écran, sur 0–1."""
    return np.clip(np.asarray(c, float), 0, 1) ** (1 / 2.2)


def scene_vide():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    u = bpy.context.scene.unit_settings
    u.system, u.scale_length, u.length_unit = "METRIC", .01, "CENTIMETERS"


def armature(os_):
    """os_ : [[nom, parent, place en cm]]. Tous parallèles : aucune rotation au repos."""
    a = bpy.data.armatures.new("Armature")
    ob = bpy.data.objects.new("Armature", a)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for nom, parent, p in os_:
        b = a.edit_bones.new(nom)
        b.head = np.array(p) * MIROIR
        b.tail = b.head + type(b.head)((0, 2., 0))
        b.roll = 0
        if parent:
            b.parent = a.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def maillage(nom, m, os_=None, corps=None, mimiques=None):
    """m : v (cm), n, t, c (écran), m (matière par point) ; w, i (poids et os) ; uv. Rend l'objet."""
    v, n, t = np.asarray(m["v"], float) * MIROIR, np.asarray(m["n"], float) * MIROIR, np.asarray(m["t"], np.int64)
    g = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    t = np.where(((g * n[t].sum(1)).sum(1) < 0)[:, None], t[:, ::-1], t)            # la face regarde du côté de ses normales
    garde = np.linalg.norm(g, axis=1) > 1e-7
    t = t[garde & (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    me = bpy.data.meshes.new(nom)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(3 * len(t))
    me.loops.foreach_set("vertex_index", t.ravel().astype(np.int32))
    me.polygons.add(len(t))
    me.polygons.foreach_set("loop_start", np.arange(0, 3 * len(t), 3, dtype=np.int32))
    noms = [MATIERES[k] for k in sorted(MATIERES)]
    par_point = np.array([MATIERES[int(k)] for k in m["m"]])
    utiles = [k for k in dict.fromkeys(noms) if (par_point[t[:, 0]] == k).any()]
    for k in utiles:
        me.materials.append(bpy.data.materials.get("S_" + k) or bpy.data.materials.new("S_" + k))
    me.polygons.foreach_set("material_index", np.array([utiles.index(k) for k in par_point[t[:, 0]]], np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
    me.update(calc_edges=True)
    c = me.color_attributes.new("Couleur", "BYTE_COLOR", "POINT")
    c.data.foreach_set("color_srgb", np.column_stack([np.clip(m["c"], 0, 1), np.ones(len(v))]).ravel())
    uv = np.asarray(m["uv"]) if m.get("uv") is not None else np.zeros((len(v), 2))
    me.uv_layers.new(name="UV").data.foreach_set("uv", (uv * [1, -1] + [0, 1])[t.ravel()].ravel())          # v descend dans Unreal
    l = np.linalg.norm(n, axis=1, keepdims=True)
    me.normals_split_custom_set_from_vertices((n / np.where(l < 1e-9, 1, l)).tolist())
    ob = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(ob)
    if mimiques:
        ob.shape_key_add(name="Basis", from_mix=False)
        for cle, d in mimiques.items():
            k = ob.shape_key_add(name=cle, from_mix=False)
            k.data.foreach_set("co", (v + np.asarray(d, float) * MIROIR).ravel())
    if os_:
        w = np.asarray(m["w"], float)
        q = np.rint(w / w.sum(1, keepdims=True) * 255).astype(int)
        q[np.arange(len(q)), q.argmax(1)] += 255 - q.sum(1)
        i = np.asarray(m["i"], np.int64)
        for b in np.unique(i[q > 0]):
            vg = ob.vertex_groups.new(name=os_[b])
            ou = np.where(i == b, q, 0).sum(1)
            for p in np.unique(ou[ou > 0]):
                vg.add(np.flatnonzero(ou == p).tolist(), p / 255, "REPLACE")
        ob.parent = corps
        ob.modifiers.new("Armature", "ARMATURE").object = corps
    return ob


def exporter(chemin, squelette=True):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.fbx(filepath=str(chemin), use_selection=True, global_scale=1., apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", axis_forward="Y", axis_up="Z", bake_space_transform=False, object_types={"ARMATURE", "MESH"} if squelette else {"MESH"},
                             mesh_smooth_type="FACE", use_mesh_modifiers=False, colors_type="SRGB", add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X", use_armature_deform_only=False, bake_anim=False, path_mode="STRIP", embed_textures=False)
    b = Path(chemin).read_bytes()
    return {"fichier": "maillages/" + Path(chemin).name, "octets": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def ecrire(chemin, nom, m, os_=None, mimiques=None):
    scene_vide()
    a = armature(os_) if os_ else None
    ob = maillage(nom, m, [o[0] for o in os_] if os_ else None, a, mimiques)
    f = exporter(chemin, bool(os_))
    return {**f, "points": len(ob.data.vertices), "triangles": len(ob.data.polygons), "matieres": [s.name for s in ob.data.materials], "taille": [round(float(x), 2) for x in np.ptp(np.asarray(m["v"]), axis=0)], **({"mimiques": list(mimiques)} if mimiques else {})}


# ---- les corps
class Corps:
    def __init__(self, dossier, mpfb2):
        self.dossier, self.mpfb2, self.mi = Path(dossier), mpfb2, None

    def finesse(self, nom, f):
        """f : « p » de près, « l » de loin. Rend (maillage en cm, expressions)."""
        q = np.load(self.dossier / f"{nom.replace(' ', '_')}.npz", allow_pickle=False)
        os_ = [str(o) for o in q["os"]]
        j = {o: p.astype(float) for o, p in zip(os_, q["j"])}
        v, c, m = q[f + "_v"].astype(float), q[f + "_c"].astype(float).copy(), q[f + "_m"].astype(int)
        c[m == 0] **= 1.8 / 2.2                       # la peau est peinte un peu plus claire que l'étoffe
        iris = int(hashlib.sha256(nom.encode()).hexdigest(), 16) % len(IRIS)
        uv = np.zeros((len(v), 2))
        for cote, s in (("oeil_r", 1), ("oeil_l", -1)):
            u = (m == 5) & (np.sign(v[:, 1]) == s)
            d = (v[u] - j[cote]) / .01605
            derriere = d[:, 0] < 0                    # l'image de l'œil est vue de face : le dos de l'œil prend le blanc du bord
            d = np.where(derriere[:, None], d / (np.linalg.norm(d[:, 1:], axis=1, keepdims=True) + 1e-9), d)
            uv[u] = np.stack([(iris + .5 + .48 * d[:, 1]) / len(IRIS), .5 - .48 * d[:, 2]], 1)
        c[m == 5] = 1.
        r = dict(v=v * 100, n=q[f + "_n"], t=q[f + "_t"].astype(np.int64), c=np.clip(c, 0, 1), m=m, i=q[f + "_i"].astype(np.int64) + 1, w=q[f + "_w"], uv=uv)      # + 1 : la racine passe devant
        if f == "l":
            return r, None
        if self.mi is None:
            from filmer import mimiques
            self.mi = mimiques(self.mpfb2)
        a, source = int(q["tete_debut"]), q["tete_source"]
        e = np.ptp(v[a:a + len(source)][:, 1]) / self.mi["largeur"](source)
        d = {}
        for cle, cible in self.mi["cibles"].items():
            d[cle] = np.zeros_like(v)
            d[cle][a:a + len(source)] = cible[source] * e * 100
        if nom == "héros":
            from filmer import Figurant
            w, _ = Figurant(self.dossier, nom, self.mi).pli(q["p_v"], q["p_n"], {"m": m}, 1.)
            d["pli"] = (w - q["p_v"]) * 100
        return r, d


# ---- les autres
def torons(longueur, rayon=1.55, pas=10.5, maille=1.1, cotes=12):
    """Une corde à trois torons, le long de X, en cm : ses creux sont de vrais creux."""
    s, a = np.linspace(0, longueur, int(longueur / maille) + 1), np.arange(cotes) / cotes * 2 * np.pi
    f = a[None] * 1. + s[:, None] * 2 * np.pi / pas
    r = rayon * (.80 + .20 * np.sqrt(np.abs(np.cos(1.5 * f))))
    v = np.stack([np.broadcast_to(s[:, None], r.shape), r * np.cos(a), r * np.sin(a)], -1)
    n = np.cross(np.gradient(v, axis=1, edge_order=2), np.gradient(v, axis=0))
    n = (np.roll(v, -1, 1) - np.roll(v, 1, 1))
    n = np.cross(np.gradient(v, axis=0), n)
    n *= np.sign((n * (v * [0, 1, 1])).sum(-1, keepdims=True))
    k = np.arange(v.shape[0] * cotes).reshape(-1, cotes)
    q = np.stack([k[:-1], np.roll(k, -1, 1)[:-1], np.roll(k, -1, 1)[1:], k[1:]], -1).reshape(-1, 4)
    c = np.array([.34, .25, .15]) * (.45 + .75 * ((r - .80 * rayon) / (.2 * rayon)))[..., None]
    return dict(v=v.reshape(-1, 3), n=(n / np.linalg.norm(n, axis=-1, keepdims=True)).reshape(-1, 3), t=np.concatenate([q[:, :3], q[:, [0, 2, 3]]]), c=ecran(c.reshape(-1, 3)), m=np.full(v.shape[0] * cotes, 23)), np.repeat(s, cotes)


def lier(s, os_s, premier):
    """Poids le long d'une ligne : chaque point entre ses deux os voisins."""
    k = np.clip(np.searchsorted(os_s, s, "right") - 1, 0, len(os_s) - 2)
    u = np.clip((s - os_s[k]) / (os_s[k + 1] - os_s[k]), 0, 1)
    return np.stack([k + premier, k + 1 + premier], 1), np.stack([1 - u, u], 1)


def du_decor(m, ou=(0, 0, 0)):
    """Un maillage du décor d'essai (mètres, lumière) vers ce format (centimètres, écran)."""
    return dict(v=(m["v"] + np.asarray(ou)) * 100., n=m["n"], t=m["t"], c=ecran(m["c"]), m=m["m"], r=m["r"])


def coller(ms):
    n = np.cumsum([0] + [len(m["v"]) for m in ms])
    return {**{k: np.concatenate([m[k] for m in ms]) for k in ("v", "n", "c", "m", "i", "w")}, "t": np.concatenate([m["t"] + n[q] for q, m in enumerate(ms)])}


def rigide(m, os_):
    return {**m, "i": np.full((len(m["v"]), 2), os_), "w": np.tile([1., 0], (len(m["v"]), 1))}


def voile(d, chemin):
    import decor as D
    import rendu as R
    from scipy.ndimage import zoom
    from cuire import Voile
    vo = Voile(chemin, d["sol"])
    z = lambda a: np.stack([zoom(a[..., c], 3, order=3, mode="nearest", grid_mode=False) for c in range(a.shape[-1])], -1)
    p, uv = z(vo.repos), z(vo.uv)
    i, w = vo.poids(*p.shape[:2])
    k = np.arange(p.shape[0] * p.shape[1]).reshape(p.shape[:2])
    q = np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4)
    ms = [dict(v=p.reshape(-1, 3) * 100, n=np.tile([1., 0, 0], (k.size, 1)), t=np.concatenate([q[:, :3], q[:, [0, 2, 3]]]), c=np.tile(ecran([.50, .42, .30]), (k.size, 1)), m=np.full(k.size, 15), i=i + 1, w=w)]
    uv = [uv.reshape(-1, 2)]
    # les cargues : un cordon sur chaque face, cousu à la toile, et la boucle qui serre ce qui reste du paquet
    w4 = lambda a: np.pad(a, ((0, 0), (0, 2)))
    for c, col in enumerate(vo.colonnes):
        j = int(col) * (p.shape[1] - 1) // (vo.nj - 1)
        for cote in (1, -1):
            x = p[:, j] + [.014 * cote, 0, 0]
            m = du_decor(D.tube(x, .007, (.30, .23, .15), R.CORDE, 5))
            r = np.repeat(np.arange(len(x)), len(m["v"]) // len(x)) * p.shape[1] + j
            ms.append({**m, "i": i[r] + 1, "w": w[r]})
        a = np.linspace(0, 2 * np.pi, 33)
        m = du_decor(D.tube(np.column_stack([0 * a, np.cos(a), np.sin(a)]), .026, (.34, .26, .16), R.CORDE, 6))
        ms.append({**rigide({**m, "v": m["v"] + vo.repos[-1, col] * 100}, 1 + len(vo.noms) + c)})
        ms[-1].update(i=w4(ms[-1]["i"]).astype(int), w=w4(ms[-1]["w"]))
    # la cheville de chaque lanterne : du bois tourné, planté dans la toile, qui la suit
    bois = du_decor(D.cheville())
    i, w = vo.poids(vo.ni, vo.nj)
    for a, b in vo.places:
        r = np.full(len(bois["v"]), a * vo.nj + b)
        ms.append({**bois, "v": bois["v"] + vo.repos[a, b] * 100, "i": i[r] + 1, "w": w[r]})
    return {**coller(ms), "uv": np.concatenate(uv + [np.zeros((len(m["v"]), 2)) for m in ms[1:]])}, None


def lanternes(d, _):
    import decor as D
    m = du_decor(D.lanterne_papier())
    papier = m["m"] == 16                              # plus clair en bas, comme le papier au-dessus d'une flamme
    m["c"][papier] *= np.clip(.62 + .60 * np.exp(-(m["r"][papier, 2:] + .25) ** 2 * 3.2), 0, 1)
    return coller([rigide({**m, "v": m["v"] + np.array(o[2])}, k) for k, o in enumerate(d["os"]) if k]), None


def cordages(d, _):
    import decor as D
    import menus
    import rendu as R
    os_, ms, k = d["os"], [], 1
    while k < len(os_):
        nom, p0 = os_[k][0], np.array(os_[k][2])
        if nom == "vergue":
            l = d["vergue"]
            m = du_decor(D.tube([[-.5, 0, 0], [6, 0, 0], [l + .6, 0, 0]], [.085, .10, .06], D.B2, R.BOIS, 14))
            ms.append(rigide({**m, "v": m["v"] + p0}, k))
            k += 1
        else:
            f = nom.rsplit("_", 1)[0]
            n = sum(o[0].startswith(f + "_") and o[0][len(f) + 1:].isdigit() for o in os_)
            s = np.array([os_[k + q][2][0] - p0[0] for q in range(n)])
            if f.startswith("drisse_"):                # là-haut, personne ne voit les torons : un tube, un anneau tous les demi-mètres
                x = np.linspace(0, s[-1] / 100, int(s[-1] / 50) + 2)
                m = du_decor(D.tube(np.column_stack([x, 0 * x, 0 * x]), .016, (.34, .26, .16), R.CORDE, 6))
                i, w = lier(m["v"][:, 0], s, k)
                ms.append({**m, "v": m["v"] + p0, "i": i, "w": w})
                k += n
                continue
            m, sv = torons(s[-1], maille=2.1, cotes=8) if f == "ecoute" else torons(s[-1])
            i, w = lier(sv, s, k)
            ms.append({**m, "v": m["v"] + p0, "i": i, "w": w})
            # les brins qui dépassent, là où les mains et la caméra passent : les sept derniers mètres
            b = menus.duvet(min(7., s[-1] / 100), par_metre=620 if f == d["suivi"] else 90 if f == "ecoute" else 260, graine=7 + k)
            x = s[-1] / 100 - b[:, 0]
            v, nr, t = menus.brins(b, x[:, None] * [1., 0, 0], np.tile(np.eye(3), (len(b), 1, 1)))
            sv = np.repeat(x * 100, 3)
            i, w = lier(sv, s, k)
            ms.append(dict(v=v * 100 + p0, n=nr, t=t, c=np.tile(ecran([.52, .41, .26]), (len(v), 1)) * (.8 + .35 * np.repeat(b[:, 2:3] / .011, 3, 0)), m=np.full(len(v), 40), i=i, w=w))
            k += n
    return coller(ms), None


def objets(d, _):
    import decor as D
    o = D.objets_fixes()
    fer = D.coller([D.placer(D.lanterne_fer(.30, .095), (0, 0, -.285)), *D.anse()])
    ms, ferme = [], []
    for k, (nom, _, p) in enumerate(d["os"]):
        if not k:
            continue
        modele = d["modeles"][nom]
        q = fer if modele == "lanterne_perluise" else D.lanterne_graine(0., 1.) if modele == "lanterne_graine" else o[modele]
        m = du_decor(q)
        ms.append(rigide({**m, "v": m["v"] + np.array(p)}, k))
        z = np.zeros_like(m["v"])
        if modele == "lanterne_graine":
            f = D.lanterne_graine(0., 0.)["v"] * 100.
            f[m["m"] == 16] *= .35                     # la lueur se retire avant que les écailles se touchent
            z = f - m["v"]
        ferme.append(z)
    return coller(ms), {"graine_fermee": np.concatenate(ferme)}


def petites(d, _):
    """Les rubans de Voltebrise, leurs nœuds, et les gouttes."""
    import menus
    ms, k = [], 1
    ou = lambda q: np.array(d["os"][q][2])
    for l in d["rubans"]:
        v, n, c, t, s = menus.ruban(l)
        i, w = lier(s * 100, np.linspace(0, l * 100, menus.NOEUDS), k)
        ms.append(dict(v=v * 100 + ou(k), n=n, t=t, c=ecran(c), m=np.full(len(v), 1), i=i, w=w))
        k += menus.NOEUDS
    while d["os"][k][0].startswith("bande_"):
        v, n, c, t = menus.noue(.0345 if int(d["os"][k][0][6:]) % 4 < 2 else .0445)
        ms.append(rigide(dict(v=v * 100 + ou(k), n=n, t=t, c=ecran(c), m=np.full(len(v), 1)), k))
        k += 1
    for r in d["gouttes"]:
        v, n, t = menus.larme(r)
        ms.append(rigide(dict(v=v * 100 + ou(k), n=n, t=t, c=np.full((len(v), 3), .5), m=np.full(len(v), 41)), k))
        k += 1
    return coller(ms), None


SOUFFLES = {0: (.90, .93, .96), 1: (.52, .52, .54), 2: (.44, .35, .25), 3: (.88, .92, .97)}          # vapeur, fumée, poussière, haleine


def vapeurs(d, _):
    """Un carré par bouffée. Le coin dit où l'on est dans la boule ; sa partie entière, de quelle bouffée il s'agit."""
    from cuire import BOUFFEE
    c = np.array([[0, 0], [1, 0], [1, 1], [0, 1.]])
    ms = []
    for k, (genre, (_, _, p)) in enumerate(zip(d["genres"], d["os"][1:]), 1):
        v = np.column_stack([np.zeros(4), (c * 2 - 1) * BOUFFEE * 100]) + np.array(p)
        ms.append({**rigide(dict(v=v, n=np.tile([1., 0, 0], (4, 1)), t=np.array([[0, 1, 2], [0, 2, 3]]), c=np.tile(SOUFFLES[int(genre)], (4, 1)), m=np.full(4, 42)), k), "uv": c + [k % 16, k // 16]})
    return {**coller(ms), "uv": np.concatenate([m["uv"] for m in ms])}, None


def filets(d, _):
    """Un filet d'eau par os : trois voiles minces, courbes, l'un derrière l'autre. Le coin compte en mètres de chute ; sa partie entière dit quel voile."""
    ms = []
    for k, ((large, haut), (_, _, p)) in enumerate(zip(d["tailles"], d["os"][1:]), 1):
        x, rang = np.linspace(-1, 1, 7), 4 * (haut > 15)                                  # au-delà de quinze mètres, c'est une mèche du menton
        for c, (recul, part) in enumerate(((.16, .82), (0., 1.), (-.15, .66))):
            z = np.linspace(0, haut, 9)
            v = np.stack([np.stack([recul + .20 * (1 - x ** 2), x * part * large / 2, 0 * x - q], 1) for q in z]) * 100
            n = np.stack([.45 * x * part, 0 * x], 1)
            n = np.column_stack([np.ones(7), n])
            n = np.tile(n / np.linalg.norm(n, axis=1, keepdims=True), (9, 1))
            i = np.arange(63).reshape(9, 7)
            q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
            uv = np.stack(np.broadcast_arrays((x[None] * .49 + .5) + rang + (3 * k + c) % 4, z[:, None]), -1).reshape(-1, 2)      # petits nombres : le coin n'a que onze bits
            ms.append({**rigide(dict(v=v.reshape(-1, 3) + np.array(p), n=n, t=np.concatenate([q[:, :3], q[:, [0, 2, 3]]]), c=np.tile(ecran([.50, .58, .68]), (63, 1)), m=np.full(63, 43)), k), "uv": uv})
    return {**coller(ms), "uv": np.concatenate([m["uv"] for m in ms])}, None


GENRES = {"voile": voile, "lanternes": lanternes, "cordages": cordages, "objets": objets, "menus": petites, "vapeurs": vapeurs, "filets": filets}


def tout(cuisson, corps, voile_, mpfb2, sortie, part=0, parts=1, seulement=None):
    c = json.loads(Path(cuisson).read_text("utf-8"))
    s = Path(sortie) / "maillages"
    s.mkdir(parents=True, exist_ok=True)
    co = Corps(corps, mpfb2)
    travaux = [(n, d) for n, d in c["maillages"].items()] + [("decor", None)]
    for k, (nom, d) in enumerate(travaux):
        if k % parts != part or (seulement and nom not in seulement):
            continue
        if nom == "decor":                             # ce que la scène demande et que la ville n'a pas encore
            import arrivee
            import decor as D
            r = {f"decor_{n}": [ecrire(s / f"decor_{n}.fbx", f"SM_Scene_{n}", du_decor(m))] for n, m in D.accessoires(arrivee.Scene()).items()}
        elif d["genre"] == "corps":
            r = {nom: [ecrire(s / f"{nom}_{i}.fbx", f"SK_Scene_{nom}", *_ordre(co.finesse(d["corps"], f), d["os"])) for i, f in enumerate("pl")]}
        else:
            m, mi = GENRES[d["genre"]](d, voile_)
            r = {nom: [ecrire(s / f"{nom}_0.fbx", f"SK_Scene_{nom}", m, d["os"], mi)]}
        for n, l in r.items():
            (s / f"{n}.json").write_text(json.dumps(l, ensure_ascii=False) + "\n", "utf-8")
            print(n, [(q["points"], q["triangles"], round(q["octets"] / 1e6, 2)) for q in l], flush=True)


def _ordre(f, os_):
    return f[0], os_, f[1]


def images(encre, sortie):
    """La toile : l'encre en rouge, la lueur des lanternes en vert. Les yeux : cinq couleurs côte à côte."""
    from PIL import Image
    s = Path(sortie) / "images"
    s.mkdir(parents=True, exist_ok=True)
    e = np.load(encre)
    v = np.stack([e[..., 0], e[..., 1], np.zeros_like(e[..., 0])], -1).astype(np.uint8)
    Image.fromarray(v).resize((4096, 4096), Image.LANCZOS).save(s / "T_Scene_Voile.png", optimize=True)
    n = 512
    y, x = (np.mgrid[0:n, 0:n] + .5) / n * 2 - 1
    r = np.hypot(x, y) / .96
    a = np.arctan2(y, x)
    g = np.random.default_rng(5)
    fil = sum(np.sin(a * k + g.uniform(0, 6.28)) * g.uniform(.3, 1) for k in (19, 31, 47, 61, 83, 120)) / 4
    d = []
    for c in IRIS:
        pupille, iris = np.sin(np.radians(11.2)), np.sin(np.radians(22.3))
        u = np.clip((r - pupille) / (iris - pupille), 0, 1)
        f = (.62 + .9 * u * (1 - u) * 2 + .28 * fil * (1 - .4 * u))[..., None] * np.array(c) * 1.9
        f = f * (1 - .72 * np.clip((u - .80) / .20, 0, 1))[..., None]
        blanc = np.array([.58, .53, .50]) * (1 - .22 * np.clip((r - .7) / .3, 0, 1))[..., None] * [1, .985, .97]
        bord = lambda b, l=.018: np.clip((r - b) / l + .5, 0, 1)[..., None]
        q = np.array([.004] * 3) * (1 - bord(pupille)) + f * bord(pupille)
        d.append(ecran(q * (1 - bord(iris, .035)) + blanc * bord(iris, .035)))
    Image.fromarray((np.concatenate(d, 1) * 255).astype(np.uint8)).resize((2048, 512), Image.LANCZOS).save(s / "T_Scene_Yeux.png", optimize=True)
    for f in sorted(s.glob("*.png")):
        print(f.name, round(f.stat().st_size / 1e6, 2), "Mo")


def main():
    if sys.argv[1:2] == ["--textes"]:
        return images(*sys.argv[2:4])
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for a in ("cuisson", "corps", "voile", "mpfb2", "sortie"):
        q.add_argument(a)
    q.add_argument("--part", type=int, default=0)
    q.add_argument("--parts", type=int, default=1)
    q.add_argument("--seulement")
    a = q.parse_args()
    tout(a.cuisson, a.corps, a.voile, a.mpfb2, a.sortie, a.part, a.parts, a.seulement.split(",") if a.seulement else None)


if __name__ == "__main__":
    sys.exit(main())
