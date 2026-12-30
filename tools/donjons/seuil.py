"""Assemble l'entrée d'un donjon : modules posés, lumières, pièces que le jeu anime, repères pour l'interface, le son et la caméra."""
from __future__ import annotations

import numpy as np

from . import kit_arene as A, kit_seuil as Z, kit_vie as V, regles as G
from .assemblage import Donjon, Mobile
from .formes import alea, pose

LIEU = "seuil"
DANGERS = ("praticable", "risqué", "rude", "mortel", "sans retour")
# ce que le décor en dit, rang par rang : braise du casque, sève dans les joints de l'écaille, couleur et force de ce qui monte du puits
BRAISES = (0.12, 0.55, 1.05, 1.75, 2.8)
JOINTS = (0.40, 0.60, 0.85, 1.15, 1.7)
SANG = (1.0, 0.13, 0.035)                  # le puits rougeoie au dernier rang : on ne lit rien, on a compris
FORCES = (1.0, 1.0, 0.85, 0.50, 1.0)
OUVERTURE = 112.0                          # degrés : vantaux grands ouverts


class PlanSeuil:
    """Ce que l'assembleur demande à un plan, pour un lieu qui n'a pas d'intérieur."""

    def __init__(self, donjon):
        self.id, self.graine = donjon, 1
        self.theme = donjon.removeprefix("dg_")
        self.pieces, self.liens = [], []


def places(n):
    """Angles des veilleuses, de part et d'autre du chemin : la première est à gauche de qui arrive."""
    k = np.arange(n)
    return -90.0 + np.where(k % 2 == 0, -1, 1) * (24.0 + 34.0 * (k // 2) * min(1.0, 3 / max(1, n / 2)))


def assemble(donjon="dg_underways", danger=1, presents=None, ouvert=True, noms=(), date="", seul="", suite=""):
    """L'entrée dans un état donné. Les noms viennent toujours du serveur ; ceux qu'on passe ici ne servent qu'aux images."""
    fiche, recit, s = G.donjon(donjon), G.recit(donjon), Z.SEUILS[donjon]
    D = Donjon(PlanSeuil(donjon))
    D.lieux[LIEU] = dict(genre="seuil", nom=s.titre, z=0.0, cases=0)
    met = lambda nom, f, m, *a, role="", vie=None, **o: D.met(D.module(nom, f, *a, **o), m, LIEU, role=role, **(vie or {}))
    r = alea("seuil", donjon)
    groupe = fiche["group_max"]
    souffle, fort = (SANG if danger == 4 else s.souffle), FORCES[danger]
    presents = groupe if presents is None else presents

    met("seuil_socle", Z.socle, pose(), vie=dict(patine=0.34, humide=0.34, cendre=0.0, seve=JOINTS[danger]))
    met("seuil_releve", Z.releve, pose(), vie=dict(seve=0.8))
    met("seuil_cotes", Z.cotes, pose(), vie=dict(patine=0.36, humide=0.22, cendre=0.0))
    met("seuil_gardien", Z.gardien_enseigne, pose(*Z.CROISEE, lacet=r.uniform(-4, 4)), role="gardien", vie=dict(patine=0.10, humide=0.25, cendre=0.0, seve=BRAISES[danger]))
    D.mobiles.append(Mobile("gardien", "pendule", LIEU, None, "treize_mesures", dict(axe="X", amplitude_deg=2.5, periode_s=5.2, secousse_m=0.12, braise=list(BRAISES))))
    D.mobiles.append(Mobile("souffle", "lueur", LIEU, None, "danger", dict(calme=list(s.souffle), dernier=list(SANG), forces=list(FORCES), joints=list(JOINTS), secondes=1.2)))
    for k, sens in enumerate((1, -1)):
        role = f"vantail_{k}"
        g = pose(sens * (Z.R_PUITS + 0.03), 0, Z.HAUT + 0.16, lacet=0 if sens > 0 else 180)
        met("seuil_vantail", Z.vantail, g @ pose(roulis=OUVERTURE if ouvert else 0.0), role=role, vie=dict(patine=0.20, humide=0.2, cendre=0.0))
        D.mobiles.append(Mobile(role, "battants", LIEU, None, "ouvert", dict(axe="Y", ferme_deg=0.0, ouvert_deg=OUVERTURE, secondes=1.6)))

    met("seuil_stele", Z.stele, pose(), vie=dict(patine=0.30, humide=0.30, cendre=0.0))
    met("seuil_stele_fond", Z.stele_fond, pose(), vie=dict(patine=0.0, humide=0.55, cendre=0.0))
    met(f"stele_{s.donjon}", Z.stele_lieu, pose(), s.titre, recit["subtitle"], s.signe, vie=dict(patine=0.0, humide=0.1, cendre=0.0))
    if noms:
        met("exemple_noms", Z.stele_noms, pose(), tuple(noms), date, seul, suite, role="exemple", vie=dict(patine=0.05, humide=0.2, cendre=0.0, seve=2.2))

    for k, a in enumerate(places(groupe)):
        t = np.radians(a)
        g = pose(Z.R_VEILLEUSE * np.cos(t), Z.R_VEILLEUSE * np.sin(t), 0, lacet=a + 90)
        allumee = k < presents
        met("seuil_veilleuse", Z.veilleuse, g, vie=dict(patine=0.30, humide=0.25, cendre=0.0))
        met("seuil_veilleuse_lampe", Z.veilleuse_lampe, g @ pose(*Z.LAMPE_V), role=f"veilleuse_{k}", vie=dict(patine=0.2, seve=0.85 if allumee else 0.02))
        D.mobiles.append(Mobile(f"veilleuse_{k}", "lueur", LIEU, None, "personne_presente", dict(rang=k, parametre="seve", repos=0.02, tenu=0.85, secondes=0.6)))
        p = (g @ [*(Z.LAMPE_V + (0, 0, -0.60)), 1])[:3]
        if allumee:
            D.lampe("POINT", p, 170, (1.0, 0.56, 0.22), 0.16, LIEU, priorite=0 if k < 2 else 1, portee=7)
        D.repere("veilleuse", str(k), p, a, LIEU, rang=k)

    for k in range(13):                                      # la ronde : douze casques, et la place du treizième au bord du chemin
        a = np.radians(-8 + 196 * k / 11) if k < 12 else np.radians(-29)
        x, y = Z.R_PIEU * np.cos(a), Z.R_PIEU * np.sin(a)
        met(f"seuil_pieu_{k % 4}" if k < 12 else "seuil_pieu_vide", Z.pieu, pose(x, y, 0, lacet=np.degrees(a) + 90 + r.uniform(-14, 14)), k % 4, k == 12, vie=dict(patine=0.28, humide=0.2, cendre=0.10))
    for x, y, l, tg, rl, z in ((-4.35, -4.05, 38, 24, 66, 0.10), (4.95, -2.60, -52, 10, 20, -0.35)):
        met("seuil_maillon", Z.maillon_echoue, pose(x, y, z, lacet=l, tangage=tg, roulis=rl), vie=dict(patine=0.34, humide=0.35, cendre=0.0))
    for k, (x, z, l) in enumerate(((-3.95, 6.55, 8), (3.95, 6.40, -8))):    # le rouge du casque : on le voit depuis l'autre bout du quai
        met(f"seuil_garance_{k}", A.banniere, pose(x, 0.10, z, lacet=l), 8 + k, l=1.75, h=4.3, matiere="Garance", signe=s.signe, vie=dict(patine=0.04, humide=0.1, cendre=0.02))
    for k in range(9):
        a, d = r.uniform(0, 2 * np.pi), r.choice([5.05, 4.40, 3.80])
        met(f"mousse_touffe_{k % 3}", V.mousse_touffe, pose(d * np.cos(a), d * np.sin(a), {5.05: 0.0, 4.40: 0.18, 3.80: 0.36}[d], lacet=np.degrees(a) + 90), k % 3, vie=dict(patine=0.3, humide=0.4))

    met("jour_souffle", V.jour, pose(0, 0, -0.42, tangage=180), Z.R_PUITS + 0.05, role="souffle", vie=dict(patine=souffle[0], humide=souffle[1], cendre=souffle[2], seve=0.16 * fort))
    D.lampe("SPOT", (0, 0, -0.30), 5200 * fort, souffle, 0.9, LIEU, vers=(0, 0, 9), angle=74, fondu=0.9, priorite=0, portee=11, reflet=0.0)
    f = Z.CASQUE_Z - 0.93 * Z.CASQUE_H
    D.lampe("POINT", (0.0, -0.72 * Z.CASQUE_H, f + 0.05), 14 + 46 * BRAISES[danger], s.braise, 0.25, LIEU, priorite=0, portee=8, reflet=0.0)
    D.lampe("SPOT", (0.0, 1.0, 5.55), 900, (1.0, 0.72, 0.42), 0.25, LIEU, vers=(0, Z.STELE_Y, Z.STELE_Z - 0.5), angle=84, fondu=0.7, priorite=1, portee=7, reflet=0.0)

    # ce que les autres métiers viennent chercher
    face = lambda y: (0.0, Z.STELE_Y - Z.CREUX, Z.STELE_Z + y)
    for nom, y, haut, police, large in Z.LIGNES:
        n = groupe if nom == "equipe" else 1
        D.repere("stele", nom, face(y), -90, LIEU, haut_m=haut, large_m=large, police=police, lignes=n, pas_m=Z.PAS_EQUIPE if n > 1 else 0.0, fixe=nom in ("titre", "sous_titre", "entete"))
    D.repere("annonce", s.titre, (0, -1.0, 0), 90, LIEU, rayon_m=9.0, recit=donjon)
    D.repere("entrer", s.titre, (0, -2.3, Z.HAUT), 90, LIEU, rayon_m=2.35)
    D.repere("regard", "contre-plongée", (0.9, -8.6, 1.35), 90, LIEU, vers=[0.0, 0.0, 5.4], focale_mm=24, secondes=4.0)
    D.repere("brume", "souffle", (0, 0, -0.4), 0, LIEU, couleur=[round(0.86 * c, 3) for c in souffle], haut_m=5.0, rayon_bas_m=1.45, rayon_haut_m=2.3, densite=round(0.30 * fort, 3))
    D.repere("son", "souffle_du_puits", (0, 0, Z.HAUT), 0, LIEU)
    D.repere("son", "fer_vide", (0, 0, f), 0, LIEU)
    return D
