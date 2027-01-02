# SPDX-License-Identifier: GPL-3.0-or-later
"""Un actif du jeu : une fonction qui le construit à chaque niveau de détail, et son export vers Unreal.

Chaque module de tools/titans/ville/ expose un dictionnaire :

    CATALOGUE = {"SM_AEL_OST_Maison_A2": Actif(lambda d: maison_a(d, etages=2), budget=18000)}

`exporter` écrit un FBX par actif : un groupe de niveaux de détail, les collisions UCX et les prises. Le manifeste garde
les triangles, les matières, les dimensions et les prises, déjà traduits dans le repère d'Unreal (centimètres, y inversé).
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from pathlib import Path
from typing import Callable

import numpy as np

from .forge import Forge


@dataclass
class Actif:
    construire: Callable[[int], Forge]
    budget: int = 20000                       # triangles permis au niveau 0
    lods: tuple = (0, 1, 2, 3)
    ecrans: tuple = (1.0, 0.30, 0.10, 0.03)   # part de l'écran sous laquelle on passe au niveau suivant
    nanite: bool = True
    collision: str = "ucx"                    # "ucx", "complexe" (la surface elle-même) ou "aucune"
    note: str = ""
    etiquettes: tuple = field(default_factory=tuple)


def controler(nom: str, actif: Actif) -> dict:
    """Construit tous les niveaux et vérifie ce qui se vérifie sans moteur. Lève AssertionError au premier défaut."""
    fiches, avant = [], None
    for d in actif.lods:
        f = actif.construire(d)
        assert f.lots, f"{nom} : niveau {d} vide"
        P = np.concatenate([l[0].reshape(-1, 3) for l in f.lots])
        N = np.concatenate([l[1].reshape(-1, 3) for l in f.lots])
        U = np.concatenate([l[2].reshape(-1, 2) for l in f.lots])
        assert np.isfinite(P).all() and np.isfinite(N).all() and np.isfinite(U).all(), f"{nom} : niveau {d}, valeurs non finies"
        t = f.triangles()
        mini, maxi = f.boite_englobante()
        if avant is None:
            assert t <= actif.budget, f"{nom} : {t} triangles, budget {actif.budget}"
            assert actif.collision != "ucx" or f.volumes, f"{nom} : aucune collision"
            taille0 = maxi - mini
        else:
            assert t < avant, f"{nom} : le niveau {d} n'est pas plus léger ({t} contre {avant})"
            ecart = np.abs((maxi - mini) - taille0).max()
            assert ecart <= max(0.6, 0.12 * taille0.max()), f"{nom} : la silhouette du niveau {d} change de {ecart:.2f} m"
        avant = t
        # Une face dont la normale géométrique contredit la normale posée serait invisible ou noire en jeu.
        mauvais = total = 0
        for p, n, *_ in f.lots:
            g = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
            if p.shape[1] > 3:
                g = g + np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 0])
            aire = np.linalg.norm(g, axis=1)
            ok = aire > 1e-9
            mauvais += int(np.sum(np.sum(g[ok] * n[ok].mean(1), 1) < -0.05 * aire[ok]))
            total += int(ok.sum())
        assert mauvais <= 0.002 * total, f"{nom} : niveau {d}, {mauvais} faces sur {total} tournées à l'envers"
        fiches.append({"niveau": d, "triangles": t, "sommets": int(len(f.tableaux()[0])), "matieres": len(f.noms)})
    return {"nom": nom, "taille_m": [round(float(x), 2) for x in taille0], "niveaux": fiches}


def _en_unreal(p) -> list[float]:
    return [round(float(p[0]) * 100, 1), round(float(-p[1]) * 100, 1), round(float(p[2]) * 100, 1)]


def exporter(nom: str, actif: Actif, dossier) -> dict:
    """Écrit `dossier/nom.fbx` et rend sa fiche de manifeste."""
    import bpy
    from .apercu import neuve
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    neuve()
    scene = bpy.context.scene
    # Le groupe ne doit pas porter le nom du maillage : Unreal ignorerait alors les collisions (constaté depuis 5.5).
    groupe = bpy.data.objects.new(f"LOD_{nom}", None)
    groupe["fbx_type"] = "LodGroup"
    scene.collection.objects.link(groupe)
    niveaux, prises, volumes, noms, mini, maxi = [], {}, [], [], None, None
    for k, d in enumerate(actif.lods):
        f = actif.construire(d)
        f.nom = f"{nom}_LOD{k}" if len(actif.lods) > 1 else nom
        o = f.objet()
        o.parent = groupe if len(actif.lods) > 1 else None
        niveaux.append(f.triangles())
        if k == 0:
            prises, volumes, noms = f.prises, f.volumes, list(f.noms)
            mini, maxi = f.boite_englobante()
            racine = o
            for n, p in prises.items():
                e = bpy.data.objects.new(f"SOCKET_{n}", None)
                e.empty_display_size = 0.1
                e.location = p
                e.parent = o
                scene.collection.objects.link(e)
    if len(actif.lods) == 1:
        bpy.data.objects.remove(groupe)
    if actif.collision == "ucx":
        from scipy.spatial import ConvexHull
        for k, v in enumerate(volumes):
            h = ConvexHull(v)
            tri = h.simplices.copy()
            for t, eq in zip(tri, h.equations):         # faces tournées vers l'extérieur
                if np.dot(np.cross(v[t[1]] - v[t[0]], v[t[2]] - v[t[0]]), eq[:3]) < 0:
                    t[1], t[2] = t[2], t[1]
            me = bpy.data.meshes.new(f"UCX_{racine.name}_{k + 1:02d}")
            me.from_pydata([tuple(x) for x in v], [], [tuple(int(i) for i in t) for t in tri])
            o = bpy.data.objects.new(me.name, me)
            o.parent = racine.parent
            scene.collection.objects.link(o)
    chemin = dossier / f"{nom}.fbx"
    bpy.ops.export_scene.fbx(filepath=str(chemin), object_types={"MESH", "EMPTY"}, mesh_smooth_type="FACE", use_tspace=False, use_mesh_modifiers=False,
                             colors_type="SRGB", add_leaf_bones=False, bake_anim=False, path_mode="STRIP", axis_forward="-Z", axis_up="Y")
    return {"nom": nom, "fichier": chemin.name, "sha256": hashlib.sha256(chemin.read_bytes()).hexdigest(), "octets": chemin.stat().st_size,
            "triangles": niveaux, "ecrans": list(actif.ecrans[:len(actif.lods)]), "nanite": actif.nanite, "collision": actif.collision, "volumes": len(volumes),
            "matieres": noms, "min_cm": np.minimum(_en_unreal(mini), _en_unreal(maxi)).tolist(), "max_cm": np.maximum(_en_unreal(mini), _en_unreal(maxi)).tolist(), "prises_cm": {n: _en_unreal(p) for n, p in prises.items()}, "note": actif.note}


def main(catalogue: dict, argv=None):
    """`python -m tools.titans.ville.<module> [--controle | --export DOSSIER] [noms...]`"""
    import argparse
    import json
    import sys
    import time
    a = argparse.ArgumentParser()
    a.add_argument("noms", nargs="*")
    a.add_argument("--export")
    o = a.parse_args(sys.argv[1:] if argv is None else argv)
    choix = {n: v for n, v in catalogue.items() if not o.noms or any(m in n for m in o.noms)}
    fiches, rate = [], 0
    for n, v in choix.items():
        t = time.time()
        try:
            c = controler(n, v)
        except AssertionError as e:
            print("DEFAUT ", e)
            rate += 1
            continue
        print(f"{n:44s} {' / '.join(str(x['triangles']) for x in c['niveaux']):>28s} tri  {c['niveaux'][0]['matieres']} matières  {c['taille_m']} m  {time.time() - t:.1f} s")
        if o.export:
            fiches.append(exporter(n, v, o.export))
    if o.export:
        chemin = Path(o.export) / "manifeste.json"
        tout = json.loads(chemin.read_text()) if chemin.exists() else {}
        tout.update({f["nom"]: f for f in fiches})
        chemin.write_text(json.dumps(dict(sorted(tout.items())), ensure_ascii=False, indent=1))
    return rate
