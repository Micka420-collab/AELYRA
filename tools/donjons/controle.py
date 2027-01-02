"""Contrôle des pièces qui se traversent, flottent, percent une toile ou clignotent, sur un donjon ou une entrée tout montés.

Le calcul appartient à l'outil de relecture commun du projet (`montage.py`, essayé par `essai_montage.py`). Ce fichier lui traduit nos poses : il dit
ce qui porte, ce qui pend, ce qui coule, et pour chaque rencontre voulue, pourquoi elle l'est. Rien n'est excusé sans raison écrite ici.
"""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

OUTIL = Path(os.environ.get("AELYRA_MONTAGE", "/mnt/project-files/revue-details/outils"))
# ce qui porte : les pièces s'y posent, s'y appuient ou s'y scellent
PORTE = ("sol", "mur", "voute", "nervure", "cote", "arc_", "chambranle", "fuseau", "oculus", "medaillon", "embrasure", "baie", "gouffre", "roche", "paroi", "rebord", "volee", "tournant", "pilier",
         "cercle", "socle", "puits", "clef", "vantail", "cadran", "caniveau", "dalle_de_faction", "traces", "pied_de_mur", "gravats")
COULE = ("cascade", "eau", "jour_", "embruns", "poste_lueur", "flaque")
FLUIDES = ("Eau", "Cascade", "Jour", "Seve", "Lampe", "Braise")


def genre(nom):
    n = nu(nom)
    return "fluide" if n.startswith(COULE) else "structure" if n.startswith(PORTE) else "objet"


def outil():
    if not (OUTIL / "montage.py").is_file():
        raise FileNotFoundError(f"montage.py est introuvable dans {OUTIL} ; indiquez son dossier dans AELYRA_MONTAGE")
    if str(OUTIL) not in sys.path:
        sys.path.insert(0, str(OUTIL))
    import montage
    return montage


def poses(D, lieux=None, detail=1, absents=True, sauf=(), centre=None):
    """Les poses d'un donjon assemblé, pour l'outil. `lieux` : "p20", "c12"… ; tout sinon. `centre` : l'origine des mesures. Loin d'elle, un nombre
    sur 32 bits ne sépare plus deux pièces qui se touchent de deux pièces écartées d'un cheveu : on contrôle un lieu autour de son propre milieu."""
    M = outil()
    caches = {x.id for x in D.mobiles if x.course.get("avant") is False} if absents else set()
    centre = milieu(D, lieux) if centre is None else np.asarray(centre, float)
    maille, sortie = {}, []
    for q in D.poses:
        if (lieux is not None and q.lieu not in lieux) or q.role in caches or any(s in q.module for s in sauf):
            continue
        if q.module not in maille:
            maille[q.module] = D.modules[q.module].maille(detail)
        m = maille[q.module]
        if m is None or not m.triangles:
            continue
        g = np.array(q.m, float)
        g[:3, 3] -= centre
        sortie.append(M.Pose.de_maille(q.module, m, g, genre(q.module)))
    return sortie


def milieu(D, lieux=None):
    """Le milieu d'un ou de plusieurs lieux, au mètre près."""
    p = np.array([q.m[:3, 3] for q in D.poses if lieux is None or q.lieu in lieux])
    return np.round(np.median(p, 0)) if len(p) else np.zeros(3)      # la médiane : la roche, elle, se pose depuis l'origine du monde


def controle(P, sol=None, travaux=4):
    """(constats des objets, constats de la scène)"""
    return outil().controle_tout(P, travaux=travaux, sol=sol, fluides=FLUIDES)


# ---- ce qui est voulu, et pourquoi ------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Voulu:
    """Une rencontre voulue. `pieces` : un motif par pièce en cause, dans n'importe quel ordre ; `jusqua` : la mesure au-delà de laquelle ce n'est plus voulu."""
    sorte: str
    pieces: tuple
    jusqua: float
    raison: str
    mot: str = ""                          # ce que doit dire le constat : la matière en cause, par exemple

    def admet(self, c):
        if c.sorte != self.sorte or c.valeur > self.jusqua or (self.mot and not re.search(self.mot, c.phrase)):
            return False
        noms = [nu(p) for p in c.poses]
        if len(self.pieces) == 1:
            return all(re.match(self.pieces[0], n) for n in noms)
        return len(noms) == 2 and any(re.match(self.pieces[0], a) and re.match(self.pieces[1], b) for a, b in (noms, noms[::-1]))


SEUL = 9e9
MURS = r"(mur|embrasure|chambranle|fuseau|voute|baie|arc_|cote|nervure|pilier|oculus|roche|paroi|volee|tournant|seuil_)"
SOLS = r"(sol|dalle|medaillon|cadran|caniveau|volee|tournant|seuil_)"
VOULUS = (
    # le bâti : les pièces d'un mur, d'un sol, d'une voûte sont faites pour s'emboîter
    Voulu("se traverse", (MURS, MURS), 2.0, "le bâti s'emboîte : une côte entre dans le mur qu'elle porte, une voûte repose sur ses murs"),
    Voulu("se traverse", (SOLS, SOLS), 0.6, "les pièces du sol s'emboîtent"),
    Voulu("se traverse", (MURS, SOLS), 2.0, "un mur descend sous le sol qu'il borde"),
    Voulu("copies", (MURS + "|" + SOLS + r"|plafond|rebord",), SEUL, "c'est un kit : chaque module a au moins deux tirages, et deux voisins n'ont jamais les mêmes pierres"),
    Voulu("envers visible", (MURS + "|" + SOLS + r"|gouffre|rebord|medaillon|marche|plafond",), SEUL, "côté rocher, où personne ne va ; les rayons tirés depuis l'intérieur prouvent qu'aucun envers ne se voit d'où l'on marche"),
    Voulu("envers visible", (r"(ecubier|chaumard|encorbellement|support)",), SEUL, "la partie scellée dans la maçonnerie n'a pas de fond"),
    Voulu("percé", (MURS + r"|gouffre|sol",), SEUL, "les pièces d'un mur se recouvrent : la moulure, le sabot ou la plaque passe devant la pierre qu'elle tient"),
    Voulu("décollé", (MURS + r"|gouffre",), 0.16, "les écailles se chevauchent et se soulèvent : le jour est derrière elles, contre la roche"),
    Voulu("scintille", (r"mur_",), 0.10, "le dessus de deux moitiés d'une même pierre, à 3,9 m du sol, où personne ne monte", r"Calcaire"),
    Voulu("scintille", (r"(etendards|place_vide|banniere)",), 0.01, "deux tours de la même corde se croisent : même chanvre, même teinte", r"Chanvre"),
    # ce qui est scellé, planté ou pendu
    Voulu("se traverse", (r"ancre_murale", r"(mur|fuseau)"), 0.45, "deux corbeaux d'os scellés dans le mur, un crampon de fer planté dans la voûte"),
    Voulu("se traverse", (r"(lanterne_geante|enseigne_casque)", r"fuseau"), 0.70, "la potence et la défense sont scellées dans la voûte"),
    Voulu("se traverse", (r"(etendards|place_vide|etendard_treize|banniere)", r"(mur|fuseau|embrasure|chambranle)"), 0.60, "la corde qui brêle la barre fait le tour de la côte et passe dans le joint, derrière elle ; l'étoffe, elle, ne touche pas le mur : des rayons le long de toutes ses arêtes l'ont vérifié"),
    Voulu("se traverse", (r"(etendards|place_vide|etendard_treize|banniere)", r"cote"), 0.045, "la corde serre l'os ; ses creux se ferment un peu sous elle"),
    Voulu("se traverse", (r"(atelier_chaine|lit_de_veille|tableau_releve|ratelier|ardoise|reglement|applique|lampe|console|support|encorbellement|levier|niche)", r"(mur|pilier|cote|embrasure)"), 0.20, "des griffes, des chevilles et des consoles scellées dans le mur"),
    Voulu("se traverse", (r"(ecubier|chaumard|caniveau|chaine_garde)", r"(mur_chaine|baie|mur|sol|caniveau|chaumard|ecubier)"), 0.45, "le passage de la chaîne est taillé dans le mur et dans le sol : chaque pièce est encastrée dans la suivante"),
    Voulu("se traverse", (r"rideau", r"chambranle"), 0.12, "les quatre chaînes du sceau entrent dans leurs pitons, scellés dans le chambranle"),
    Voulu("envers visible", (r"rideau",), 0.011, "le dos des rosaces de cuivre est plaqué contre le montant de la porte", r"Cuivre"),
    Voulu("se traverse", (r"corniche_gouffre", r"gouffre"), 0.60, "les jambes de force du chemin de ronde sont scellées dans la paroi"),
    Voulu("flotte", (r"baie",), 0.10, "les écailles au-dessus de l'arche s'avancent sur la voûte : leur jour est contre la roche", r"Ecaille"),
    Voulu("se traverse", (r"chaine_gouffre", r"(roche|gouffre)"), 6.0, "la grande chaîne sort de la roche, hors de portée"),
    Voulu("se traverse", (r"(poste|medaillon|cadran|traces|lueur)", SOLS), 0.05, "incrusté dans le sol"),
    Voulu("percé", (r"traces",), SEUL, "des marques à fleur de dalle : la dalle bombe un peu et les couvre par endroits"),
    # les détails qui mordent exprès dans ce qui les porte
    Voulu("percé", (r".*",), SEUL, "une bernique, une balane ou une mousse mord dans la pierre qu'elle colonise", r"(« \w+ » passe devant « (Os|Mousse) »).*jusqu'à [0-9](,\d)? (cm|mm)"),
    Voulu("toile traversée", (r"(etendards|banniere|etendard_treize|capes|tenture)",), SEUL, "les points de couture percent la toile, comme de vrais points", r"Passementerie"),
    Voulu("percé", (r"(casque_garde|pied_de_mur|lit_de_veille)",), SEUL, "la rondelle de l'anneau est sertie dans la laque du casque, au sommet", r"« Laque » passe devant « Cuivre »"),
    Voulu("percé", (r"(seuil_(veilleuse|pieu|cote)|enseigne)",), SEUL, "le bord roulé d'un chapeau de fer affleure sous sa laque", r"« (Fer|Laque) » passe devant « (Fer|Laque) »"),
    Voulu("toile traversée", (r"seuil_banc",), SEUL, "deux cordes ligotent le coussin à la barre, et la barre le porte : elles s'enfoncent dans l'étoffe", r"(Chanvre|Fer)"),
    Voulu("toile traversée", (r"seuil_banniere",), SEUL, "le galon est cousu sur l'étoffe", r"Passementerie"),
    Voulu("envers visible", (r"lit_de_veille",), SEUL, "une jugulaire de cuir : les deux faces d'une lanière se voient, la matière est à deux faces", r"« Cuir »"),
    Voulu("flotte", (r"seuil_banc",), SEUL, "les dalles du quai, soulevées par le maillon, sortent du pavage", r"Ardoise"),
    Voulu("flotte", (r"seuil_mousses",), 0.04, "une touffe sort d'un joint du pavage", r"Mousse"),
    Voulu("flotte", (r"seuil_puits",), 0.03, "les pierres du puits sont posées devant leur lit de mortier, joints ouverts", r"Calcaire"),
    Voulu("creux", (r"seuil_puits",), SEUL, "la même chose : pierres devant, mortier derrière, joints ouverts de trois centimètres", r"Calcaire"),
    Voulu("flotte", (r"seuil_socle",), 0.04, "la sève monte dans le joint entre deux écailles", r"Ecaille"),
    Voulu("flotte", (r"seuil_vantail",), 0.008, "de loin, les traits gravés sont posés devant les planches bombées", r"Bois"),
    Voulu("creux", (r"seuil_marche_\d",), SEUL, "de loin, la contremarche gravée est une plaque posée devant une contremarche nue, et la marche couvre la fente", r"Calcaire"),
    Voulu("scintille", (r"(seuil_veilleuse|seuil_socle|traces|medaillon|sol_|reglement|enseigne_casque|dalle_de_faction)",), 0.004, "de loin seulement, moins de quarante centimètres carrés, sous une corde ou entre deux marques du même ton"),
    Voulu("flotte", (r"gouffre",), 0.20, "la paroi du gouffre, à plus de vingt mètres du joueur : une écaille se soulève, la chair est derrière", r"Ecaille"),
    Voulu("flotte", (r"chaine_gouffre",), SEUL, "elle sort de la roche à vingt-six mètres du sol, plus haut que l'arche de la baie ne laisse voir"),
    Voulu("flotte", (r"(gouffre|roche|enseigne_casque|fuseau|voute)",), SEUL, "les pièces sont imbriquées : le jour qui les sépare est caché par la pièce du dessus", r"le jour est caché"),
)


def nu(nom):
    """« gardien9_mur_0_2 » est un « mur_0_2 » : la famille de la salle n'y change rien."""
    return re.sub(r"^[a-z]+\d+_", "", nom)


def trie(constats, voulus=VOULUS):
    """(ce qui reste à corriger, ce qui est voulu avec sa raison)"""
    reste, admis = [], []
    for c in constats:
        v = next((v for v in voulus if v.admet(c)), None)
        (reste.append(c) if v is None else admis.append((c, v.raison)))
    return reste, admis


def main():
    import argparse
    from . import assemblage, plan, seuil
    a = argparse.ArgumentParser(description="Contrôle de montage d'un lieu : ce qui se traverse, flotte, perce une toile ou clignote.")
    a.add_argument("monde", help="world.json du générateur")
    a.add_argument("donjon")
    a.add_argument("lieux", nargs="+", help="p20, c12… ou « seuil » pour l'entrée")
    a.add_argument("--detail", type=int, default=1)
    a.add_argument("--facettes", action="store_true", help="signale aussi les courbes trop anguleuses : utile au détail 0 seulement")
    a.add_argument("--rapport", type=Path)
    o = a.parse_args()
    D = seuil.assemble(o.donjon) if o.lieux == ["seuil"] else assemblage.assemble(plan.lis(o.monde, o.donjon))
    lieux = None if o.lieux == ["seuil"] else set(o.lieux)
    objets, scene = controle(poses(D, lieux, o.detail), sol=0.0 if lieux is None else None)
    reste, admis = trie([c for c in scene + objets if o.facettes or c.sorte != "facettes"])
    print("origine des positions :", *milieu(D, lieux))
    for c, n in outil().groupe(reste):
        print(f"{c.gravite} {c.sorte} | {' / '.join(c.poses)} | {c.phrase} | x {n}")
    print(f"{len(reste)} à reprendre, {len(admis)} voulus")
    if o.rapport:
        pourquoi = sorted({f"- {c.sorte}, {' / '.join(c.poses)} : {r}" for c, r in admis})
        o.rapport.write_text(outil().rapport(reste, f"Contrôle de montage, {o.donjon}, {' '.join(o.lieux)}") + "\n## Voulu, et pourquoi\n\n" + "\n".join(pourquoi) + "\n", encoding="utf-8")
    raise SystemExit(bool(reste))


if __name__ == "__main__":
    main()
