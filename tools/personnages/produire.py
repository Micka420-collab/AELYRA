# SPDX-License-Identifier: GPL-3.0-or-later
"""Produit un garde de cendre complet, du corps humain libre de droits jusqu'aux fichiers importables.

    python -m personnages.produire --base DOSSIER_MPFB2 --squelette SK_GardeCendre.json --sortie DOSSIER

À lancer depuis `tools/`. Le squelette relevé dans Unreal est un contenu d'Epic : il reste hors du dépôt, et la
sortie aussi, car elle contient ce squelette.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from . import details
from .empreintes import empreinte

MATIERES = {"corps": "M_Garde_Corps", "armure": "M_Garde_Armure", "casque": "M_Garde_Casque"}
# le casque se teinte par un paramètre : les trois tenues partagent les mêmes textures
TENUES = {
    "SK_GardeCendre": dict(ruban=False, teinte=None, force=0.0, braise=1.0),
    "SK_GardeCendre_Estran": dict(ruban=False, teinte=[0.42, 0.028, 0.016], force=0.96, braise=1.0),
    "SK_GardeCendre_Pale": dict(ruban=False, teinte=None, force=0.0, braise=0.16),
    "SK_GardeCendre_Capitaine": dict(ruban=True, teinte=[0.045, 0.10, 0.24], force=0.55, braise=1.0),
}


def ecrit_image(chemin: Path, x: np.ndarray):
    import cv2
    ok = cv2.imwrite(str(chemin), x[..., [2, 1, 0, 3]] if x.shape[2] == 4 else x[..., ::-1])
    if not ok:
        raise OSError(f"écriture impossible : {chemin}")


def lecteur_de_clarte(chemin: Path):
    """Luminosité floue d'une texture, pour choisir où une pièce simplifiée va prendre sa couleur."""
    import cv2
    im = cv2.GaussianBlur(cv2.imread(str(chemin), cv2.IMREAD_UNCHANGED)[..., :3].mean(2) / 255.0, (0, 0), 2)
    h, l = im.shape

    def f(uv):
        return im[np.clip(((1 - uv[:, 1]) * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * l).astype(int), 0, l - 1)]
    return f


def modele(args, dire):
    from . import assemblage, cuisson, garde
    g = garde.construit(args.base, args.squelette, args.cache)
    jeux = [cuisson.range_ilots(n, g.a_cuire(n), cache=args.cache) for n in garde.JEUX]
    a = assemblage.assemble(g.toutes(), jeux, g.sq.noms)
    dire(f"modèle : {len(a.t)} triangles, images remplies à {', '.join(f'{j.remplissage:.0%}' for j in jeux)}")
    return g, jeux, a


def peint(args, g, jeux, dire):
    from . import assemblage, cuisson
    sc = assemblage.scenes_occlusion(g.pieces, g.capitaine, 0.4)
    for j in jeux:
        if args.jeu and j.nom not in args.jeu:
            continue
        taille = args.taille if j.nom != "casque" else args.taille // 2
        for k, x in cuisson.cuit(j, sc, taille, args.sur, rayons=args.rayons, journal=lambda m, n=j.nom: dire(f"{n} : {m}")).items():
            ecrit_image(args.sortie / f"T_Garde_{j.nom.capitalize()}_{k}.png", x)


def fichiers(args, sq, a, dire):
    """Un FBX par niveau de détail, contrôlé un par un. Le capitaine est le seul à changer de forme."""
    from . import fichier, niveaux
    noms = [MATIERES[j] for j in a.jeux]
    clarte = lecteur_de_clarte(args.sortie / "T_Garde_Armure_BC.png")
    r = []
    for nom, ruban in (("SK_GardeCendre", False), ("SK_GardeCendre_Capitaine", True)):
        b = a if ruban else a.sans("ruban")
        extra = len(a.t) - len(a.sans("ruban").t) if ruban else 0
        for i in range(len(niveaux.NIVEAUX) + 1):
            c, erreur = (b, 0.0) if i == 0 else niveaux.reduit(b, niveaux.NIVEAUX[i - 1], clarte, extra)
            f = fichier.ecrit_fbx(c, sq, args.sortie / f"{nom}_LOD{i}.fbx", nom, noms)
            k = fichier.controle(f, c, sq, noms)
            k["erreur_cm"] = round(erreur, 3)
            r.append(k)
            dire(f"{f.name} : {k['triangles']} triangles, contrôlé")
    return r


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base", type=Path, required=True, help="dossier mpfb2 du paquet anny (corps humain CC0)")
    p.add_argument("--squelette", type=Path, required=True, help="relevé JSON du squelette, fait par exporte_squelette.py")
    p.add_argument("--sortie", type=Path, required=True)
    p.add_argument("--cache", type=Path, default=None, help="garde le drapé et le rangement des îlots d'un essai à l'autre")
    p.add_argument("--taille", type=int, default=2048, help="côté des images du corps et de l'armure, le casque en prend la moitié")
    p.add_argument("--sur", type=int, default=2, help="suréchantillonnage")
    p.add_argument("--rayons", type=int, default=48, help="rayons d'occlusion par point")
    p.add_argument("--detail", type=int, default=details.TAILLE, help="côté des quatre images de micro-relief, communes à tous les personnages")
    p.add_argument("--jeu", action="append", choices=list(MATIERES), help="ne peindre que ces images")
    p.add_argument("--etapes", default="peindre,exporter", help="peindre, exporter, ou les deux")
    args = p.parse_args(argv)
    etapes = set(args.etapes.split(","))
    if not etapes <= {"peindre", "exporter"}:
        p.error(f"étape inconnue : {args.etapes}")
    if args.taille & (args.taille - 1) or not 256 <= args.taille <= 4096:
        p.error("la taille doit être une puissance de deux entre 256 et 4096")
    if args.detail & (args.detail - 1) or not 128 <= args.detail <= 2048:
        p.error("le côté du micro-relief doit être une puissance de deux entre 128 et 2048")
    for d in (args.sortie, args.cache):
        if d is not None:
            d.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    dire = lambda m: print(f"{time.time() - t0:6.1f} s  {m}", flush=True)
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    g, jeux, a = modele(args, dire)
    a.enregistre(args.sortie / "assemblage.npz")
    if "peindre" in etapes:
        peint(args, g, jeux, dire)
    # refaites à chaque fois : le rapport donne leurs forces, une image d'une version passée les fausserait
    micro = details.ecrit(args.sortie, args.detail)
    dire(f"{len(micro)} images de micro-relief")
    if "exporter" in etapes:
        controles = fichiers(args, g.sq, a, dire)
        images = sorted(args.sortie.glob("T_Garde_*.png")) + micro
        rapport = dict(fichiers=controles, tenues=TENUES, matieres=MATIERES, micro_relief=details.reglages(),
                       arme=dict(os="hand_r", talon_cm=[-14.55, 1.05, 8.64], pointe_cm=[-63.80, -10.03, 80.06]),
                       sha256={f.name: empreinte(f) for f in images + sorted(args.sortie.glob("*.fbx"))})
        (args.sortie / "rapport.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=1) + "\n")
        dire("rapport.json écrit")


if __name__ == "__main__":
    main()
