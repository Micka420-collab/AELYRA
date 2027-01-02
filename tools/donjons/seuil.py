"""Assemble l'entrée d'un donjon : modules posés, lumières, pièces que le jeu anime, repères pour l'interface, le son et la caméra."""
from __future__ import annotations

import numpy as np

from . import kit_seuil as Z, kit_vie as V, regles as G
from .assemblage import Donjon, Mobile
from .formes import alea, pose

LIEU = "seuil"
DANGERS = ("praticable", "risqué", "dangereux", "mortel", "sans retour")      # les mots de dungeons.json, du plus doux au pire
TROISIEME = 3                              # à partir de ce rang, la dernière phrase du héraut s'allume
# ce que le décor en dit, rang par rang : braise du casque, sève dans les joints de l'écaille, couleur et force de ce qui monte du puits, braise de la dernière marche
BRAISES = (0.12, 0.55, 1.05, 1.75, 2.8)
JOINTS = (0.40, 0.60, 0.85, 1.15, 1.7)
MARCHE = (0.0, 0.0, 0.0, 1.0, 1.7)
SANG = (1.0, 0.13, 0.035)                  # le puits rougeoie au dernier rang : on ne lit rien, on a compris
FORCES = (1.0, 1.0, 0.85, 0.50, 1.0)
OUVERTURE = Z.OUVERTURE
PIEUX = ((20, 0), (31, 1), (-11, 2), (159, 3), (148, 4), (192, 5))              # angle, et ce que ce garde a laissé ; l'arrière reste libre pour aller voir la relique
PLACE_LIBRE, BANC = -42.0, (-139.0, 5.62)


class PlanSeuil:
    """Ce que l'assembleur demande à un plan, pour un lieu qui n'a pas d'intérieur."""

    def __init__(self, donjon):
        self.id, self.graine = donjon, 1
        self.theme = donjon.removeprefix("dg_")
        self.pieces, self.liens = [], []


def places(n):
    """Angles des veilleuses, de part et d'autre du chemin : la première est à gauche de qui arrive. Elles s'écartent comme des bras ouverts."""
    ecarts = (31.0, 67.0) if n <= 4 else (31.0, 56.0, 78.0, 103.0)
    return np.array([-90.0 + (-1 if k % 2 == 0 else 1) * ecarts[k // 2] for k in range(n)])


def vantail_ouvert(sens, angle):
    """Un vantail tourne autour de son axe, au-dehors de la margelle."""
    return pose(sens * Z.GONDS[1], 0, Z.GONDS[2], lacet=0 if sens > 0 else 180) @ pose(roulis=angle)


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
    heraut = G.heraut(donjon, s.heraut)
    pierre, cuivre = dict(patine=0.34, humide=0.34, cendre=0.0), dict(patine=0.24, humide=0.30, cendre=0.0)

    # le socle, l'avertissement, la question
    met("seuil_socle", Z.socle, pose(), tuple(heraut), vie=dict(pierre, seve=JOINTS[danger]))
    for k, phrase in enumerate(heraut):
        met(f"seuil_marche_{k}", Z.marche_gravee, pose(), k, phrase, k == 2, role="avertissement" if k == 2 else "", vie=dict(pierre, seve=MARCHE[danger] if k == 2 else 0.0))
    met("seuil_pierre", Z.pierre_de_seuil, pose(), vie=dict(patine=0.20, humide=0.45, cendre=0.0, seve=0.9))

    # les côtes, et ce qu'elles portent
    for n, sens in (("gauche", -1), ("droite", 1)):
        met(f"seuil_cote_{n}", Z.cote_geante, pose(), sens, vie=dict(patine=0.50, humide=0.24, cendre=0.0, seve=0.8))
        met(f"seuil_vergue_{n}", Z.vergue, pose(), sens, vie=dict(patine=0.28, humide=0.30, cendre=0.0))
        met(f"seuil_banniere_{n}", Z.banniere, pose(*Z.place_vergue(sens)), sens > 0, role=f"banniere_{n}", vie=dict(patine=0.10, humide=0.18, cendre=0.02))
    met("seuil_croisee", Z.croisee, pose(), vie=dict(patine=0.30, humide=0.25, cendre=0.0))
    met("seuil_gardien", Z.gardien_enseigne, pose(*Z.PIVOT, lacet=r.uniform(-4, 4)), role="gardien", vie=dict(patine=0.10, humide=0.25, cendre=0.0, seve=BRAISES[danger]))
    D.mobiles.append(Mobile("gardien", "pendule", LIEU, None, "treize_mesures", dict(axe="X", amplitude_deg=2.5, periode_s=5.2, secousse_m=0.12, braise=list(BRAISES))))
    D.mobiles.append(Mobile("avertissement", "lueur", LIEU, None, "danger", dict(parametre="seve", forces=list(MARCHE), secondes=1.2)))
    D.mobiles.append(Mobile("souffle", "lueur", LIEU, None, "danger", dict(calme=list(s.souffle), dernier=list(SANG), forces=list(FORCES), joints=list(JOINTS), secondes=1.2)))

    # le puits et sa trappe
    met("seuil_puits", Z.puits, pose(), vie=cuivre)
    met("seuil_gonds", Z.gonds, pose(), vie=dict(patine=0.35, humide=0.30, cendre=0.0))
    if ouvert:
        met("seuil_retenues", Z.retenues, pose(), role="retenues", vie=dict(patine=0.35, humide=0.30, cendre=0.0))
    for k, sens in enumerate((1, -1)):
        role = f"vantail_{k}"
        met(f"seuil_vantail_{k}", Z.vantail, vantail_ouvert(sens, OUVERTURE if ouvert else 0.0), k, role=role, vie=dict(patine=0.28, humide=0.34, cendre=0.0))
        D.mobiles.append(Mobile(role, "battants", LIEU, None, "ouvert", dict(axe="Y", ferme_deg=0.0, ouvert_deg=OUVERTURE, secondes=1.6, niveau=fiche.get("door", {}).get("min_level", 0))))

    # la stèle, et ce qu'on a posé devant et derrière
    met("seuil_stele", Z.stele, pose(), vie=dict(patine=0.34, humide=0.30, cendre=0.0, seve=0.35))
    met("seuil_griffes", Z.griffes, pose(), vie=dict(patine=0.42, humide=0.28, cendre=0.0))
    met("seuil_stele_pied", Z.pied_de_stele, pose(), vie=pierre)
    met(f"seuil_ardoise_{s.donjon}", Z.ardoise, pose(), s.titre, recit["subtitle"], s.signe, vie=dict(patine=0.08, humide=0.30, cendre=0.0))
    met("seuil_plaque", Z.plaque_seul, pose(), vie=dict(patine=0.12, humide=0.15, cendre=0.0))
    met("seuil_offrandes", Z.offrandes, pose(), vie=dict(patine=0.25, humide=0.20, cendre=0.05))
    met(f"seuil_niche_{s.donjon}", Z.niche, pose(), s.relique, vie=dict(patine=0.25, humide=0.22, cendre=0.05))
    q = Z.coussin_de_relique()
    met(f"relique_{s.donjon}", Z.sifflet, pose(*q, lacet=196), role="relique", vie=dict(patine=0.05, humide=0.05, cendre=0.15))
    if noms:
        met("exemple_noms", Z.stele_noms, pose(), tuple(noms), date, suite, role="exemple", vie=dict(patine=0.05, humide=0.1, cendre=0.0, seve=1.0))
    if seul:
        met("exemple_seul", Z.plaque_nom, pose(), seul, role="exemple", vie=dict(patine=0.05, humide=0.1, cendre=0.0, seve=0.9))

    # une lampe par personne attendue
    for k, a in enumerate(places(groupe)):
        t = np.radians(a)
        g = pose(Z.R_VEILLEUSE * np.cos(t), Z.R_VEILLEUSE * np.sin(t), 0, lacet=a + 90)
        allumee = k < presents
        met(f"seuil_veilleuse_{k % 4}", Z.veilleuse, g, k % 4, vie=dict(patine=0.30, humide=0.25, cendre=0.0))
        met("seuil_veilleuse_lampe", Z.veilleuse_lampe, g @ pose(*Z.ACCROCHE), role=f"veilleuse_{k}", vie=dict(patine=0.2, seve=0.85 if allumee else 0.02))
        D.mobiles.append(Mobile(f"veilleuse_{k}", "lueur", LIEU, None, "personne_presente", dict(rang=k, parametre="seve", repos=0.02, tenu=0.85, secondes=0.6)))
        p = (g @ [*(Z.ACCROCHE + (0, 0, -0.33 * Z.LAMPE_E)), 1])[:3]
        if allumee:
            D.lampe("POINT", p, 150, (1.0, 0.56, 0.22), 0.10, LIEU, priorite=0 if k < 2 else 1, portee=8, role=f"veilleuse_{k}")
        D.repere("veilleuse", str(k), p, a, LIEU, rang=k)

    # les gardes qu'on n'a pas relevés, une place libre, et de quoi s'asseoir en attendant les autres
    for a, v in PIEUX:
        t = np.radians(a)
        met(f"seuil_pieu_{v}", Z.pieu, pose(Z.R_PIEU * np.cos(t), Z.R_PIEU * np.sin(t), 0, lacet=(a if abs(a) < 90 else a - 360) * 0.45 + (0 if abs(a) < 90 else 81) + r.uniform(-12, 12)), v, vie=dict(patine=0.28, humide=0.24, cendre=0.10))
    t = np.radians(PLACE_LIBRE)
    met("seuil_pieu_nu", Z.pieu_nu, pose(Z.R_PIEU * np.cos(t), Z.R_PIEU * np.sin(t), 0, lacet=-28), vie=dict(patine=0.28, humide=0.24, cendre=0.05))
    t = np.radians(BANC[0])
    met("seuil_banc", Z.banc_maillon, pose(BANC[1] * np.cos(t), BANC[1] * np.sin(t), 0, lacet=BANC[0] + 90), vie=dict(patine=0.55, humide=0.34, cendre=0.0))
    met("seuil_mousses", Z.mousses, pose(), vie=dict(patine=0.3, humide=0.4, cendre=0.0))

    # la lumière
    met("jour_souffle", V.jour, pose(0, 0, -0.42, tangage=180), Z.R_PUITS + 0.05, role="souffle", vie=dict(patine=souffle[0], humide=souffle[1], cendre=souffle[2], seve=0.16 * fort))
    D.lampe("SPOT", (0, 0, -0.30), 1900 * fort, souffle, 0.9, LIEU, vers=(0, 0, 9), angle=52, fondu=0.9, priorite=0, portee=11, reflet=0.0)
    f = Z.CASQUE_Z - 0.93 * Z.CASQUE_H
    D.lampe("POINT", (0.0, -0.72 * Z.CASQUE_H, f + 0.05), 14 + 46 * BRAISES[danger], s.braise, 0.25, LIEU, priorite=0, portee=8, reflet=0.0, role="gardien")
    D.lampe("POINT", (0.0, 0.0, Z.CASQUE_Z - 0.80 * Z.CASQUE_H), 10 + 48 * BRAISES[danger], (1.0, 0.26, 0.07), 0.12, LIEU, priorite=1, portee=5, reflet=0.3, role="gardien")
    D.lampe("SPOT", (0.0, 0.9, 5.60), 620, (1.0, 0.72, 0.42), 0.25, LIEU, vers=(0, Z.STELE_Y, Z.STELE_Z - 0.4), angle=84, fondu=0.7, priorite=1, portee=7, reflet=0.0, appoint=True)
    D.lampe("POINT", q + (0.275, 0.015, 0.16), 5, (1.0, 0.55, 0.22), 0.015, LIEU, priorite=2, portee=2.5)

    # ce que les autres métiers viennent chercher
    face = lambda y: (0.0, Z.STELE_Y - Z.CREUX, Z.STELE_Z + y)
    for nom, y, haut, police, large in Z.LIGNES:
        n = groupe if nom == "equipe" else 1
        D.repere("stele", nom, face(y), -90, LIEU, haut_m=haut, large_m=large, police=police, lignes=n, pas_m=Z.PAS_EQUIPE if n > 1 else 0.0, fixe=nom in ("titre", "sous_titre", "entete"))
    o, pente = Z._appui()
    D.repere("stele", "seul", o, -90, LIEU, haut_m=0.105, large_m=1.16, police="titre", lignes=1, pas_m=0.0, fixe=False, pente_deg=round(90 - pente, 1), bas_m=0.045)
    D.repere("annonce", s.titre, (0, -1.0, 0), 90, LIEU, rayon_m=9.0, recit=donjon)
    D.repere("entrer", s.titre, (0, -2.3, Z.HAUT), 90, LIEU, rayon_m=2.35)
    D.repere("relique", s.relique, q, 90, LIEU, rayon_m=1.9)
    D.repere("renforts", "le Pousse-soleil dépose ici", (0, -8.2, 0), 90, LIEU, rayon_m=2.0)
    D.repere("fusee", "ciel libre", (0, 0, 45.0), 90, LIEU, minutes=20)
    D.repere("regard", "contre-plongée", (0.9, -8.6, 1.35), 90, LIEU, vers=[0.0, 0.0, 5.4], focale_mm=24, secondes=4.0)
    D.repere("brume", "souffle", (0, 0, -0.4), 0, LIEU, couleur=[round(0.86 * c, 3) for c in souffle], haut_m=5.0, rayon_bas_m=1.45, rayon_haut_m=2.3, densite=round(0.30 * fort, 3))
    D.repere("son", "souffle_du_puits", (0, 0, Z.HAUT), 0, LIEU)
    D.repere("son", "fer_vide", (0, 0, f), 0, LIEU)
    return D
