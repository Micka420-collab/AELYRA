# SPDX-License-Identifier: GPL-3.0-or-later
"""De la description d'une arme aux fichiers livrés : textures, niveaux de détail, FBX, GLB, fiche et images.

    python -m ateliers.fabrique --arme shop_headband_sword --sortie DOSSIER

À lancer depuis `tools/`. Les images portent la mention « rendu Blender, pas une capture du jeu ».
"""
from __future__ import annotations

import argparse
import contextlib
import functools
import importlib
import json
import math
import time
from pathlib import Path

import numpy as np
from personnages import cuisson, niveaux
from personnages.assemblage import Assemblage
from personnages.maillage import fusionne
from personnages.pieces import Miroir

ARMES = {"shop_headband_sword": "relieurs"}
TALON, POINTE = 12.0, 112.0                       # cm depuis le centre de la prise, règle commune des épées
TRIANGLES = (3000, 1350, 500, 150)
# du repère de dessin (x le long de l'arme, y vers le tranchant) au repère commun (Z le long de l'arme, X vers le tranchant)
VERS_ARME = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)


def charge(ident):
    return importlib.import_module(f".{ARMES[ident]}", __package__)


@contextlib.contextmanager
def ombre_courte(portee=5.0, decalage=0.05):
    """Une arme est petite : ses creux se lisent à quelques centimètres, pas à la distance d'un corps."""
    ancienne = cuisson.occlusion
    cuisson.occlusion = functools.partial(ancienne, portee=portee, decalage=decalage)
    try:
        yield
    finally:
        cuisson.occlusion = ancienne


def assemble(pieces, jeu) -> Assemblage:
    """Pièces légères réunies, copies en miroir comprises ; une arme n'a pas de squelette."""
    place = {x.piece.nom: x for x in jeu.tranches}
    r = {k: [] for k in ("v", "n", "uv", "t", "piece", "zone")}
    d = 0
    for i, p in enumerate(pieces):
        x = place[(p.source if isinstance(p, Miroir) else p).nom]
        l = p.applique(x.leger) if isinstance(p, Miroir) else x.leger
        r["v"].append(l.v); r["n"].append(l.n); r["uv"].append(x.uv); r["t"].append(l.t + d)
        r["piece"].append(np.full(len(l.t), i)); r["zone"].append(np.zeros(len(l.t), int))
        d += len(l.v)
    c = {k: np.concatenate(v) for k, v in r.items()}
    n = len(c["v"])
    return Assemblage(**c, matiere=np.zeros(len(c["t"]), int), os=np.zeros((n, 4), int), w=np.tile([1.0, 0, 0, 0], (n, 1)), noms=[p.nom for p in pieces],
                      jeux=[jeu.nom], noms_os=["arme"])


def cuit(ident, sortie: Path, taille=2048, sur=2, rayons=48, journal=print):
    """Déplie, cuit et range une arme. Renvoie son maillage complet et les mesures de sa texture."""
    m = charge(ident)
    pieces = m.epee()
    sortie.mkdir(parents=True, exist_ok=True)
    cache = sortie / "cache"
    cache.mkdir(exist_ok=True)
    t0 = time.time()
    dire = lambda *a: journal(f"  {time.time() - t0:5.1f} s", *a)
    jeu = cuisson.range_ilots(m.NOM.lower().replace(" ", "_").replace("-", "_"), [p for p in pieces if not isinstance(p, Miroir)], marge=3.0 * 1024 / 2048, cache=cache)
    a = assemble(pieces, jeu)
    dire(f"{len(a.t)} triangles, {jeu.texels_par_cm * taille:.1f} pixels par cm, image remplie à {jeu.remplissage:.0%}")
    scene = fusionne([p.dense(0.16) for p in pieces])
    dire(f"scène fine : {len(scene.t)} triangles")
    with ombre_courte():
        im = cuisson.cuit(jeu, {"tout": (scene.v, scene.t)}, taille, sur, 4 if sur > 1 else 2, rayons, journal=dire)
    from PIL import Image
    for k, x in im.items():
        Image.fromarray(x).save(sortie / f"T_{jeu.nom.capitalize()}_{k}.png")
    a.enregistre(sortie / "assemblage.npz")
    dire("textures écrites")
    return a, jeu


# ---- images ---------------------------------------------------------------------------------------------------------
def lumiere(fond=(0.030, 0.032, 0.037)):
    """Table de studio : un ciel dégradé à deux bandes claires pour que les métaux aient quelque chose à refléter."""
    import bpy
    sc = bpy.context.scene
    w = bpy.data.worlds.new("atelier")
    sc.world = w
    w.use_nodes = True
    g = w.node_tree
    g.nodes.clear()
    n = lambda t: g.nodes.new(t)
    so, mix, bg, vu, lp, co, sep, ramp = (n(t) for t in ("ShaderNodeOutputWorld", "ShaderNodeMixShader", "ShaderNodeBackground", "ShaderNodeBackground", "ShaderNodeLightPath",
                                                           "ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
    g.links.new(co.outputs["Generated"], sep.inputs[0])
    ad = n("ShaderNodeMath"); ad.operation = "MULTIPLY_ADD"; ad.inputs[1].default_value = 0.5; ad.inputs[2].default_value = 0.5
    g.links.new(sep.outputs["Z"], ad.inputs[0]); g.links.new(ad.outputs[0], ramp.inputs[0])
    r = ramp.color_ramp
    pts = [(0.0, (0.035, 0.032, 0.030)), (0.36, (0.10, 0.092, 0.085)), (0.47, (0.62, 0.55, 0.46)), (0.55, (0.20, 0.215, 0.24)), (0.70, (0.34, 0.40, 0.48)), (0.80, (0.95, 1.0, 1.06)), (1.0, (0.30, 0.36, 0.44))]
    r.elements[0].position, r.elements[0].color = pts[0][0], (*pts[0][1], 1)
    r.elements[1].position, r.elements[1].color = pts[-1][0], (*pts[-1][1], 1)
    for p, c in pts[1:-1]:
        r.elements.new(p).color = (*c, 1)
    g.links.new(ramp.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 0.85
    vu.inputs[0].default_value, vu.inputs[1].default_value = (*fond, 1), 1.0
    g.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0]); g.links.new(bg.outputs[0], mix.inputs[1]); g.links.new(vu.outputs[0], mix.inputs[2]); g.links.new(mix.outputs[0], so.inputs[0])


def pose(a: Assemblage, dossier: Path, m=None, o=(0, 0, 0), nom="arme"):
    """Pose l'arme dans la scène. `m` : base (colonnes) où vont x, y, z du dessin ; `o` en centimètres."""
    from personnages import rendu
    m = np.eye(3) if m is None else np.asarray(m, float)
    mat = rendu.materiau(a.jeux[0], dossier, "T_", braise=0.0)
    return rendu.maillage(nom, a.v @ m.T + np.asarray(o, float), a.n @ m.T, a.uv, a.t, a.matiere, [mat])


# l'arme debout, vue de côté : la pointe en haut, le tranchant à gauche ou à droite
DEBOUT = np.array([[0, 1, 0], [0, 0, -1], [1, 0, 0]], float)


def vues(a, dossier: Path, sortie: Path, cadres, echantillons=24, transparent=False):
    """Une image par cadre : (nom, visée x, y en cm, largeur vue en cm, taille en pixels, angles, retournée)."""
    from personnages import rendu
    for nom, (cx, cy), large, taille, (tour, haut), rot in cadres:
        rendu.neuf()
        import bpy
        from mathutils import Matrix
        lumiere()
        # l'arme est couchée devant la caméra : x du dessin vers la droite, y vers le haut
        r = math.radians(rot)
        m = np.array([[math.cos(r), -math.sin(r), 0], [0, 0, 0], [math.sin(r), math.cos(r), 0]]) + np.array([[0, 0, 0], [0, 0, -1], [0, 0, 0]])
        ob = pose(a, dossier, m, -(m @ np.array([cx, cy, 0])))
        ob.matrix_world = Matrix.Rotation(math.radians(tour), 4, "Z") @ Matrix.Rotation(math.radians(haut), 4, "X")
        f = 85
        d = large / 100 * f / 36
        rendu.camera((0, -d, 0), (0, 0, 0), f)
        k = large / 60
        rendu.lampe("cle", (-0.55 * k, -0.75 * k, 0.85 * k), (0, 0, 0), 0.45 * k, 13 * k * k, (1.0, 0.94, 0.86))
        rendu.lampe("bord", (0.8 * k, 0.35 * k, 0.55 * k), (0, 0, 0), 0.30 * k, 16 * k * k, (0.78, 0.88, 1.0))
        rendu.lampe("bas", (0.2 * k, -0.6 * k, -0.8 * k), (0, 0, 0), 0.7 * k, 3.5 * k * k, (1.0, 0.80, 0.62))
        sc = bpy.context.scene
        sc.render.film_transparent = transparent
        sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
        rendu.tire(sortie / f"{nom}.png", taille, echantillons)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--arme", choices=sorted(ARMES), required=True)
    p.add_argument("--sortie", type=Path, required=True)
    p.add_argument("--apercu", action="store_true", help="textures en 1K, sans suréchantillonnage")
    args = p.parse_args(argv)
    d = args.sortie / args.arme
    cuit(args.arme, d, *((1024, 1, 20) if args.apercu else ()))


if __name__ == "__main__":
    main()
