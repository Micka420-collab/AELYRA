"""Traces de vie posées à plat : le jeu les affiche en décalcomanies, toutes prises dans la planche Vivant."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Trace:
    cle: str
    nom: str
    zone: str
    echelle: float      # taille réelle divisée par la taille peinte
    pose: str           # « sol », « mur » ou « bois »
    usage: str
    recit: str = ""


TRACES = {t.cle: t for t in (
    Trace("marelle", "Marelle à la craie", "marelle", 2.7, "sol", "Sept cases comptées en bâtons, la vague au bout.", "chapitre 1"),
    Trace("feuilles_sol", "Feuilles tassées", "feuilles_sol", 2.2, "sol", "Sous les érables et dans les angles, de loin comme de près."),
    Trace("fissures", "Fissures de dalle", "fissures", 1.6, "sol", "Casse la répétition des dalles et des murs."),
    Trace("flaque", "Flaque", "flaque", 2.4, "sol", "Reflète les lanternes ; à poser dans les creux."),
    Trace("pas_mouille", "Pas mouillé", "pas_mouille", 1.0, "sol", "Par paires, de l'eau vers le quai : quelqu'un vient de sortir du bassin."),
    Trace("ecailles_poisson", "Écailles de poisson", "ecailles_poisson", 2.6, "sol", "Autour des étals et des tables à écailler."),
    Trace("coulure_cuivre", "Coulure de cuivre", "coulure_c", 1.6, "mur", "Sous les ferrures et les cloches."),
    Trace("coulure_fer", "Coulure de rouille", "coulure_f", 1.6, "mur", "Sous les anneaux et les crochets de fer."),
    Trace("mot_lisane", "« Lisane et moi »", "mot_lisane", 1.0, "bois", "Sous un banc ; le « moi » a presque disparu.", "chapitre 1"),
    Trace("mot_odrel", "« Odrel »", "mot_odrel", 1.0, "bois", "Sur une rame, à l'endroit poli par la main.", "chapitre 1"),
    Trace("mot_kb", "« K » et « B »", "mot_kb", 1.0, "bois", "Sur le banc du poste ; le « B » est plus profond.", "chapitre 2"),
    Trace("mot_pas_touche", "« pas touche »", "mot_pas_touche", 1.4, "bois", "Sur une caisse, de deux écritures d'enfants.", "chapitre 2"),
    Trace("mot_neria", "« Sauf à Néria. »", "mot_neria", 1.0, "bois", "Sur un tabouret que personne d'autre ne prend.", "chapitre 3"),
    Trace("mot_celes", "« Céles »", "mot_celes", 1.0, "bois", "Sur la coque d'un petit bateau.", "chapitre 5"),
)}


def registre() -> list:
    """Ce qu'il faut au jeu pour poser une trace : sa place dans la planche (origine en haut à gauche) et sa taille en mètres."""
    from .matieres import planches
    p = planches()["Vivant"]
    r = []
    for t in TRACES.values():
        z = p.zones[t.zone]
        r.append({"id": f"DEC_{t.cle}", "nom": t.nom, "planche": "Vivant", "uv": [round(q / p.cote, 6) for q in (z.x, z.y, z.l, z.h)],
                  "taille_m": [round(z.l * t.echelle, 3), round(z.h * t.echelle, 3)], "pose": t.pose, "usage": t.usage, "recit": t.recit})
    return r
