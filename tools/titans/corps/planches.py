"""Les planches d'Ostrelle : ce qu'on regarde avant de livrer.

    python -m tools.titans.corps.planches [--vers dossier] [heros tour tete carapace ville pattes niveaux foulee cartes champ]

Tout vient de la version de jeu et de ses images cuites, dans native/titans/regarder.cpp ; « champ » met en face la sculpture elle-même,
lue au grain de la cuisson (`sculpter loupe`) : l'écart entre les deux est ce que le jeu perd.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import ostrelle as O, vue

DOSSIER = Path("/home/claude/atelier/planches/corps")
ENCRE, PAPIER = (232, 224, 206), (30, 32, 34)
SOIR = dict(soleil=(21.0, -104.0), brume=1 / 11000, exposition=0.70)

VUES = {**vue.VUES,
        "heros": ((1420, -1230, 330), (215, 0, 318), 50),
        "cou": ((760, -330, 300), (600, 0, 340), 40),
        "gorge": ((800, -190, 250), (640, 0, 350), 32),
        "bec": ((905, -150, 400), (775, 0, 385), 45),
        "crete": ((-60, 14, 436), (-330, -6, 446), 28),
        "ponton": ((60, -260, 414), (-10, -150, 402), 34),
        "aisselle": ((300, -330, 40), (380, -90, 270), 24)}

# une foulée : tripode avant gauche, milieu droit, arrière gauche en l'air, puis l'autre ; le cou et la queue balancent
FOULEE = {"cuisse_avant_g": (-13, 0, 0), "tibia_avant_g": (32, 0, 0), "pied_avant_g": (-17, 0, 0), "cuisse_milieu_d": (14, 0, 0), "tibia_milieu_d": (-29, 0, 0),
          "pied_milieu_d": (14, 0, 0), "cuisse_arriere_g": (14, 0, 0), "tibia_arriere_g": (-31, 0, 0), "pied_arriere_g": (16, 0, 0),
          "cuisse_avant_d": (9, 0, 0), "tibia_avant_d": (-4, 0, 0), "pied_avant_d": (-5, 0, 0),
          "cou_1": (0, 3, 0), "cou_2": (0, 4, 0), "cou_3": (0, 5, 0), "cou_4": (-2, 5, 0), "cou_5": (-2, 5, 0), "tete": (6, 7, 0),
          "queue_2": (0, -6, 0), "queue_3": (0, -7, 0), "queue_4": (0, -8, 0), "queue_5": (0, -9, 0), "queue_6": (0, -9, 0)}


def police(n):
    return ImageFont.load_default(n)


def planche(chemin, titre, tuiles, colonnes=2, largeur=1200):
    """Des images légendées sur une feuille sombre."""
    ims = [(l, im.convert("RGB").resize((largeur, round(im.height * largeur / im.width)), Image.LANCZOS)) for l, im in tuiles]
    h = max(im.height for _, im in ims)
    lignes = (len(ims) + colonnes - 1) // colonnes
    f = Image.new("RGB", (colonnes * (largeur + 12) + 12, 64 + lignes * (h + 44)), PAPIER)
    d = ImageDraw.Draw(f)
    d.text((16, 14), titre, fill=ENCRE, font=police(30))
    for i, (l, im) in enumerate(ims):
        x, y = 12 + (i % colonnes) * (largeur + 12), 64 + (i // colonnes) * (h + 44)
        f.paste(im, (x, y))
        d.text((x + 4, y + h + 7), l, fill=ENCRE, font=police(22))
    f.save(chemin, optimize=True)
    print(f"  {chemin} : {f.width} x {f.height}", flush=True)


class Atelier:
    def __init__(self, dossier):
        self.dossier, self.cartes = Path(dossier), O.cartes()
        self.niveaux = {}
        self.dossier.mkdir(parents=True, exist_ok=True)

    def bete(self, niveau=0):
        if niveau not in self.niveaux:
            self.niveaux[niveau] = O.charger(niveau)
        return O.a_voir(self.niveaux[niveau])

    def voir(self, nom, niveau=0, taille=(1600, 900), bete=None, **o):
        with tempfile.TemporaryDirectory() as t:
            f = f"{t}/i.png"
            vue.composer(bete or self.bete(niveau), f, *VUES[nom], taille=taille, cartes=self.cartes, **o)
            return Image.open(f).copy()

    # ---------------------------------------------------------------- les planches
    def heros(self):
        f = self.dossier / "01_heros.png"
        self.voir("heros", taille=(2400, 1350), **SOIR).save(f)
        print(f"  {f}", flush=True)

    def tour(self):
        v = {"trois_quarts": "trois quarts avant, tribord", "profil": "profil tribord : 1 560 m", "face": "de face", "arriere": "trois quarts arrière, bâbord", "dessus": "de dessus", "trois_quarts_bas": "vue du sol"}
        planche(self.dossier / "02_tour.png", "Ostrelle, tour de la bête (niveau 0, cartes cuites)", [(l, self.voir(n)) for n, l in v.items()])

    def tete(self):
        v = {"tete": "trois quarts", "tete_profil": "profil", "tete_face": "face", "oeil": "l'œil : neuf mètres", "bec": "le bec", "gorge": "gorge plissée, vue de dessous"}
        planche(self.dossier / "03_tete.png", "La tête", [(l, self.voir(n, avec_ville=n != "tete_face")) for n, l in v.items()])

    def carapace(self):
        v = {"flanc": "les wagons, flanc tribord", "flanc_pres": "scutelles, strates et sève", "collerette": "la collerette et les premières Heures", "lames": "les Heures de l'arrière",
             "epaule": "l'épaule et l'arche de la patte", "queue": "la queue et son balancier"}
        planche(self.dossier / "04_carapace.png", "Carapace, lames, queue", [(l, self.voir(n)) for n, l in v.items()])

    def ville(self):
        v = {"ville_avant": "de la grand-place vers la collerette et la porte du Greffe", "ville_arriere": "vers la terrasse haute", "quai": "au bord, côté ponton", "ponton": "le ponton, vu du large"}
        planche(self.dossier / "05_ville.png", "Ce que voit la ville (boîtes d'essai à la place des maisons)", [(l, self.voir(n)) for n, l in v.items()])

    def pattes(self):
        v = {"patte": "patte avant", "pied": "le pied et ses quatre griffes", "dessous": "sous l'épaule", "ventre": "le ventre, vu du sol", "aisselle": "l'aisselle", "cou": "le cou"}
        planche(self.dossier / "06_pattes.png", "Vue d'en bas", [(l, self.voir(n)) for n, l in v.items()])

    def niveaux_(self):
        t = []
        for k in range(4):
            z = self.bete(k)
            n = sum(len(m["T"]) for m in z)
            t += [(f"niveau {k} : {n} triangles".replace(",", " "), self.voir("trois_quarts", k)), (f"niveau {k}, de près", self.voir("flanc", k))]
        planche(self.dossier / "07_niveaux.png", "Les quatre niveaux, mêmes images", t, 2, 1000)

    def foulee(self):
        pose = O.poser(FOULEE)
        z = {n: (O.deformer(m, pose) if n != "dos" else m) for n, m in O.charger(0).items()}
        planche(self.dossier / "08_foulee.png", "Une foulée forcée : la peau plie, les plaques suivent leur os",
                [(l, self.voir(n, bete=O.a_voir(z), avec_ville=n != "dessous")) for n, l in {"trois_quarts": "trois quarts", "profil": "profil", "patte": "la patte levée", "arriere": "arrière"}.items()])

    def cartes_(self):
        t = []
        for i in ("Dos", "Corps"):
            for c, l in (("BC", "couleur"), ("N", "relief, DirectX"), ("ORM", "occlusion, rugosité"), ("M", "mousse, sève, usure (hauteur en alpha)")):
                im = Image.open(O.SORTIE / f"T_AEL_OST_{i}_{c}.png")
                t.append((f"T_AEL_OST_{i}_{c} : {l}, {im.width}²", im.convert("RGB").resize((900, 900), Image.BOX)))
        planche(self.dossier / "09_cartes.png", "Les huit images", t, 4, 900)

    def champ(self):
        t = []
        for n in ("flanc_pres", "tete", "patte"):
            o, c, f = VUES[n]
            with tempfile.TemporaryDirectory() as d:
                subprocess.run(["nice", "-n", "10", str(vue.outil("sculpter")), "loupe", f"{d}/l.ppm", "1200", "675", *map(str, (*o, *c, f)), str(O.FILS)], check=True, capture_output=True)
                t.append((f"{n} : la sculpture elle-même", Image.open(f"{d}/l.ppm").copy()))
            t.append((f"{n} : la version de jeu", self.voir(n, avec_ville=False, taille=(1200, 675))))
        planche(self.dossier / "10_champ_et_jeu.png", "Ce que le jeu perd", t)


TOUTES = {"heros": "heros", "tour": "tour", "tete": "tete", "carapace": "carapace", "ville": "ville", "pattes": "pattes", "niveaux": "niveaux_", "foulee": "foulee", "cartes": "cartes_", "champ": "champ"}


def tracer(dossier=DOSSIER, noms=()):
    a = Atelier(dossier)
    for n in noms or TOUTES:
        getattr(a, TOUTES[n])()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--vers", default=str(DOSSIER))
    p.add_argument("noms", nargs="*", choices=[*TOUTES, []])
    o = p.parse_args()
    tracer(o.vers, o.noms)
