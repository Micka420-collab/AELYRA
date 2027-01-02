"""Images de présentation du garde, faites avec les fichiers produits par `produire.py`.

    python -m personnages.images --modele DOSSIER --squelette SK_GardeCendre.json --scene trio --sortie trio.jpg

À lancer depuis `tools/`. Chaque image porte la mention « rendu Blender, pas une capture du jeu ». Les poses de marche
et de course se lisent dans des animations exportées d'Unreal (`--animation marche=chemin.fbx`), qui restent hors du
dépôt ; sans elles, le garde est montré au repos.
"""
from __future__ import annotations

import argparse
import math
import tempfile
from pathlib import Path

import numpy as np

from .produire import TENUES

MENTION = "rendu Blender, pas une capture du jeu"
TAILLES = {"trio": (1600, 1100), "sombre": (1100, 1500), "visage": (1100, 1100), "salut": (900, 1200), "mouvement": (1800, 1100), "jour": (900, 1200), "tour": (1900, 900)}


def legende(source: Path, sortie: Path, texte=MENTION, qualite=92):
    """Écrit la mention dans l'image : elle reste lisible même quand l'image circule seule."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(source).convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    f = ImageFont.load_default(max(18, im.width // 70))
    x0, y0, x1, y1 = d.textbbox((0, 0), texte, font=f)
    l, h = x1 - x0, y1 - y0
    x, y = im.width - l - 27, im.height - h - 24
    d.rounded_rectangle((x - 13, y - 9, x + l + 13, y + h + 9), 8, fill=(0, 0, 0, 130))
    d.text((x - x0, y - y0), texte, font=f, fill=(235, 238, 242, 255))
    im.save(sortie, quality=qualite) if sortie.suffix.lower() in (".jpg", ".jpeg") else im.save(sortie)


def salut(sq, g):
    """Le geste du garde dans les tables : la main gauche monte au front avant de frapper."""
    from .poses import tourne
    g = tourne(sq, g, "upperarm_l", (1, 0, 0), -38)
    g = tourne(sq, g, "upperarm_l", (0, 1, 0), -52)
    coude, main = g["lowerarm_l"][:3, 3], g["hand_l"][:3, 3]
    cible = g["head"][:3, 3] + np.array([5.5, -12.5, 13.0]) - coude
    axe = np.cross(main - coude, cible)
    g = tourne(sq, g, "lowerarm_l", axe, math.degrees(math.atan2(np.linalg.norm(axe), (main - coude) @ cible)))
    return tourne(sq, g, "neck_01", (1, 0, 0), 9)


class Plateau:
    """Pose des gardes devant la caméra. Les positions sont en mètres, les angles en degrés (0 = de face)."""

    def __init__(self, modele: Path, squelette: Path, animations: dict[str, Path]):
        from .assemblage import Assemblage
        from .squelette import Squelette
        self.modele, self.animations = modele, animations
        self.sq = Squelette(squelette)
        self.a = Assemblage.ouvre(modele / "assemblage.npz")

    def globales(self, geste, instant):
        from . import poses
        if geste not in self.animations:
            return poses.repos(self.sq)
        return poses.lit_animation(self.animations[geste], (instant,))[0]

    def garde(self, tenue="", geste="attente", instant=0.0, angle=0.0, x=0.0, y=0.0, modifie=None):
        from . import details, poses, rendu
        t = TENUES["SK_GardeCendre" + (f"_{tenue}" if tenue else "")]
        g = self.globales(geste, instant)
        b = poses.deforme(self.a if t["ruban"] else self.a.sans("ruban"), self.sq, modifie(self.sq, g) if modifie else g)
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        m = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        # un modèle produit avant le micro-relief se montre comme avant
        micro = self.modele if all((self.modele / details.nom_image(k)).is_file() for k in details.CLASSES) else None
        mats = [rendu.materiau(j, self.modele, teinte=t["teinte"], force=t["force"], braise=7.0 * t["braise"], micro=micro) for j in b.jeux]
        return rendu.maillage(f"garde_{tenue}", b.v @ m.T + [x * 100, y * 100, 0], b.n @ m.T, b.uv, b.t, b.matiere, mats, uv2=b.uv2, couleur=b.couleur)


def scene(nom, p: Plateau) -> dict:
    """Compose une scène et renvoie ses réglages de développement."""
    from . import rendu as R
    R.ambiance({"sombre": "cave", "visage": "cave", "jour": "jour"}.get(nom, "studio"))
    if nom == "trio":
        p.garde("Estran", angle=12, x=-1.15, y=0.1)
        p.garde(instant=0.5, angle=-4, y=-0.15)
        p.garde("Capitaine", angle=-14, x=1.15, y=0.1)
        R.camera((0, -6.9, 1.35), (0, 0, 0.97), 72)
    elif nom == "sombre":
        p.garde(angle=18)
        R.camera((0.35, -3.6, 1.15), (0, 0, 1.02), 62, ouverture=4.0)
        return dict(halo=0.7, exposition=0.35)
    elif nom == "visage":
        p.garde(angle=22)
        R.camera((0.05, -1.75, 1.60), (0.02, 0, 1.52), 80, ouverture=5.6)
        return dict(halo=0.6, exposition=0.5)
    elif nom == "salut":
        p.garde(angle=14, modifie=salut)
        R.camera((0.2, -3.9, 1.45), (0, 0, 1.12), 70)
    elif nom == "mouvement":
        p.garde(angle=16, x=-1.55, modifie=salut)
        p.garde("Estran", "marche", 0.25, 38, -0.05, 0.05)
        p.garde("Capitaine", "course", 0.25, 42, 1.6)
        R.camera((0, -7.6, 1.35), (0.05, 0, 1.06), 66)
    elif nom == "jour":
        p.garde(angle=-8)
        R.camera((-0.13, -4.6, 1.35), (-0.13, 0, 0.955), 75)
        return dict(halo=0.35)
    elif nom == "tour":
        for i in range(4):
            p.garde(angle=90 * i, x=(i - 1.5) * 1.25)
        R.camera((0, -8.4, 1.25), (0, 0, 0.95), 72)
    else:
        raise ValueError(f"scène inconnue : {nom}")
    return dict(halo=0.5)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--modele", type=Path, required=True, help="dossier de sortie de produire.py")
    p.add_argument("--squelette", type=Path, required=True, help="relevé JSON du squelette")
    p.add_argument("--sortie", type=Path, required=True)
    p.add_argument("--scene", choices=list(TAILLES), default="trio")
    p.add_argument("--animation", action="append", default=[], metavar="NOM=FBX", help="attente, marche ou course")
    p.add_argument("--echantillons", type=int, default=48)
    p.add_argument("--echelle", type=float, default=1.0)
    args = p.parse_args(argv)
    animations = {}
    for x in args.animation:
        nom, egal, chemin = x.partition("=")
        if nom not in ("attente", "marche", "course") or not egal or not Path(chemin).is_file():
            p.error(f"animation illisible : {x}")
        animations[nom] = Path(chemin)
    from . import rendu
    rendu.neuf()
    reglages = scene(args.scene, Plateau(args.modele, args.squelette, animations))
    taille = tuple(int(c * args.echelle) for c in TAILLES[args.scene])
    with tempfile.TemporaryDirectory() as d:
        brut = Path(d) / "brut.png"
        rendu.tire(brut, taille, args.echantillons, **reglages)
        legende(brut, args.sortie)


if __name__ == "__main__":
    main()
