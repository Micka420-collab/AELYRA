# SPDX-License-Identifier: GPL-3.0-or-later
"""Un Titan vu du quai : le corps dans sa pose d'arrêt, les pieds dans l'eau, prêt pour Nanite.

    python -m tools.titans.corps.lointain [--vers DOSSIER] [--pose arret|pas]

Sorties : SM_AEL_OST_Loin_Carapace.fbx, _Peau.fbx, _Plaques.fbx et deux jeux d'images de 2048 (couleur, relief, ORM), plus un
manifeste. `--pose pas` : les pattes ouvertes comme au milieu d'un pas ; seules la peau et les plaques changent, leurs fichiers finissent
par _Pas. Mètres ; tête vers +x, bâbord vers +y, z vers le haut ; origine sous le milieu du corps, au niveau de la mer.
La couleur des sommets porte les masques, écrits tels quels : R creux (0) et arêtes (1), 0,5 au repos ; V mousse ; B mer
(mouillé, algues, coquillages) ; A lumière propre (sève, œil).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from . import allure, ostrelle as O, patine

SORTIE = O.RACINE / "build/titans/lointain/ostrelle"
IMAGES = {"Dos": ("dos",), "Corps": ("corps", "plaques")}
COTE = 2048                                                              # du quai, un pixel couvre un mètre : inutile d'aller plus fin
PIECES = {"dos": ("Carapace", "M_AEL_OST_Carapace"), "corps": ("Peau", "M_AEL_OST_Peau"), "plaques": ("Plaques", "M_AEL_OST_Peau")}


def reduire(im: np.ndarray, normale=False) -> np.ndarray:
    """Une image ramenée à COTE par moyennes de blocs ; une normale est remise à la longueur 1."""
    k = im.shape[0] // COTE
    if k <= 1:
        return im
    r = im.reshape(COTE, k, COTE, k, -1).astype(np.float32).mean((1, 3))
    if normale:
        n = r / 127.5 - 1
        r = (n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6) + 1) * 127.5
    return (r + .5).astype(np.uint8)


def vieillir(mer: float) -> dict:
    """Les images patinées, gardées sur le disque : {"Dos": {...}, "Corps": {...}}."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    dossier = SORTIE / "images"
    dossier.mkdir(parents=True, exist_ok=True)
    sources = [Path(patine.__file__), *(O.SORTIE / f"T_AEL_OST_{i}_BC.png" for i in IMAGES)]
    cle, temoin = f"{mer:.3f} " + " ".join(f"{s.stat().st_mtime:.0f}" for s in sources), dossier / "cle.txt"
    frais = temoin.exists() and temoin.read_text() == cle
    out, z = {}, None
    for image, noms in IMAGES.items():
        fichiers = {k: dossier / f"T_AEL_OST_Loin_{image}_{k}.png" for k in ("BC", "N", "ORM", "masques")}
        if not (frais and all(f.exists() for f in fichiers.values())):
            z = z or O.charger(0)
            lues = [reduire(np.asarray(Image.open(O.SORTIE / f"T_AEL_OST_{image}_{c}.png")), c == "N") for c in ("BC", "N", "ORM", "M")]
            r = patine.patiner([z[n] for n in noms], lues, mer=mer, mousse=1.5)
            for k, f in fichiers.items():
                Image.fromarray(r[k]).save(f, compress_level=4)
        out[image] = {k: np.asarray(Image.open(f)) for k, f in fichiers.items()}
    temoin.write_text(cle)
    return out


def masques_sommets(z: dict, image) -> np.ndarray:
    """Les masques aux sommets, réels de 0 à 1 : la moyenne de l'image autour de chaque coin, puis des coins d'un même sommet."""
    from scipy import ndimage
    im = np.stack([ndimage.uniform_filter(image[..., k].astype(np.float32), 5) for k in range(4)], -1) / 255
    v = patine.lire_image(im, z["UV"]).reshape(-1, 4)
    s, n = np.zeros((len(z["P"]), 4)), np.zeros(len(z["P"]))
    np.add.at(s, z["T"].ravel(), v)
    np.add.at(n, z["T"].ravel(), 1)
    return s / np.maximum(n, 1)[:, None]


def _maillage(nom, P, T, N, UV, C, M):
    import bpy
    me, m = bpy.data.meshes.new(nom), len(T)
    me.vertices.add(len(P))
    me.vertices.foreach_set("co", np.ascontiguousarray(P, np.float32).ravel())
    me.loops.add(3 * m)
    me.loops.foreach_set("vertex_index", np.ascontiguousarray(T, np.int32).ravel())
    me.polygons.add(m)
    me.polygons.foreach_set("loop_start", np.arange(0, 3 * m, 3, dtype=np.int32))
    if M is not None:
        me.polygons.foreach_set("material_index", np.ascontiguousarray(M, np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(m, bool))
    for k, u in enumerate(UV if isinstance(UV, (list, tuple)) else [UV]):
        me.uv_layers.new(name=("UVMap", "Palette")[k]).data.foreach_set("uv", np.ascontiguousarray(u, np.float32).ravel())
    me.update(calc_edges=True)
    me.color_attributes.new("Masques", "FLOAT_COLOR", "CORNER")
    me.color_attributes["Masques"].data.foreach_set("color", np.ascontiguousarray(np.clip(C, 0, 1), np.float32).ravel())
    me.normals_split_custom_set(np.ascontiguousarray(N, np.float32).reshape(-1, 3))
    return me


def ecrire_fbx(chemin, nom, P, T, N, UV, C, matieres, M=None):
    """Un maillage de triangles en FBX. N (m,3,3) et UV (m,3,2) par coin ; C (n,4) par sommet ou (m,3,4) par coin, écrit sans conversion."""
    import bpy
    from ..commun.apercu import neuve
    neuve()
    C, T = (C[T] if C.ndim == 2 else C), np.array(T)
    for _ in range(4):                                                   # deux faces dos à dos annulent la normale d'un sommet : on le dédouble
        me = _maillage(nom, P, T, N, UV, C, M)
        n = np.empty(9 * len(T), np.float32)
        me.corner_normals.foreach_get("vector", n)
        perdus = np.flatnonzero((np.abs(np.linalg.norm(n.reshape(-1, 3, 3), axis=2) - 1) > .01).any(1))
        if not len(perdus):
            break
        P, T[perdus] = np.concatenate([P, P[T[perdus]].reshape(-1, 3)]), len(P) + np.arange(3 * len(perdus)).reshape(-1, 3)
        bpy.data.meshes.remove(me)
    else:
        raise ValueError(f"{nom} : {len(perdus)} triangles sans normale")
    for x in matieres:
        me.materials.append(bpy.data.materials.get(x) or bpy.data.materials.new(x))
    o = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(o)
    bpy.ops.export_scene.fbx(filepath=str(chemin), object_types={"MESH"}, mesh_smooth_type="FACE", use_tspace=False, use_mesh_modifiers=False, colors_type="LINEAR",
                             add_leaf_bones=False, bake_anim=False, path_mode="STRIP", axis_forward="-Z", axis_up="Y")
    return chemin


def empreinte(chemin):
    """Même calcul que l'importateur Unreal : pour un PNG, les seuls morceaux d'image, car le partage y ajoute un manifeste."""
    b = Path(chemin).read_bytes()
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        return hashlib.sha256(b).hexdigest()
    h, i = hashlib.sha256(), 8
    while i + 12 <= len(b):
        n = int.from_bytes(b[i:i + 4], "big")
        if b[i + 4:i + 8] in (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"):
            h.update(b[i + 4:i + 8 + n])
        i += 12 + n
    return h.hexdigest()


def fiche(chemin, P, T, matieres, **plus):
    """Une ligne du manifeste, bornes en centimètres dans le repère d'Unreal (y inversé)."""
    a, b = 100 * P.min(0), 100 * P.max(0)
    return {"fichier": Path(chemin).name, "octets": Path(chemin).stat().st_size, "sha256": empreinte(chemin), "triangles": int(len(T)),
            "matieres": list(matieres), "min_cm": [round(float(a[0]), 1), round(float(-b[1]), 1), round(float(a[2]), 1)], "max_cm": [round(float(b[0]), 1), round(float(-a[1]), 1), round(float(b[2]), 1)], **plus}


POSES = {"arret": (allure.au_mole, ""), "pas": (allure.en_plein_pas, "_Pas")}


def corps_pose(vers=1.0, pose="arret"):
    """Le corps d'Ostrelle au Môle : ({piece: maillage}, images, instant). z = 0 est la mer. pose : "arret" ou "pas"."""
    pose, i = POSES[pose][0]("ostrelle", vers=vers)
    bas = round(i.corps[2], 1)                                           # le fond, sous la mer
    images = vieillir(mer=-bas)
    z = O.charger(0)
    out = {}
    for image, noms in IMAGES.items():
        for n in noms:
            m = O.deformer(z[n], pose)
            m["P"] = m["P"] + (0, 0, bas)
            m["masques"] = masques_sommets(z[n], images[image]["masques"])
            out[n] = m
    return out, images, i


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--vers", default=str(SORTIE))
    a.add_argument("--pose", choices=tuple(POSES), default="arret")
    o = a.parse_args()
    from PIL import Image
    sortie = Path(o.vers)
    sortie.mkdir(parents=True, exist_ok=True)
    corps, images, i = corps_pose(pose=o.pose)
    fiches, fin = [], POSES[o.pose][1]
    for n, m in corps.items():
        suffixe, matiere = PIECES[n][0] + fin, PIECES[n][1]
        if fin and n == "dos":                                           # la carapace ne bouge pas
            continue
        f = ecrire_fbx(sortie / f"SM_AEL_OST_Loin_{suffixe}.fbx", f"SM_AEL_OST_Loin_{suffixe}", m["P"], m["T"], m["N"], m["UV"], m["masques"], [matiere])
        fiches.append(fiche(f, m["P"], m["T"], [matiere]))
        print(f"  {f.name} : {len(m['T'])} triangles, {f.stat().st_size / 1e6:.1f} Mo")
    for image, r in images.items() if not fin else ():
        for k in ("BC", "N", "ORM"):
            f = sortie / f"T_AEL_OST_Loin_{image}_{k}.png"
            Image.fromarray(r[k]).save(f, compress_level=9)
            fiches.append({"fichier": f.name, "octets": f.stat().st_size, "sha256": empreinte(f), "cote": int(r[k].shape[0]), "srvb": k == "BC", "normale": k == "N"})
    (sortie / f"corps{fin.lower()}.json").write_text(json.dumps({"titan": "ostrelle", "pose": {"arret": "arrêt au Môle", "pas": "au Môle, en plein pas"}[o.pose], "cap_carte_deg": round(float(np.degrees(i.cap)), 2), "corps_carte_m": [round(x, 2) for x in i.corps], "fichiers": fiches}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
