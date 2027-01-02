"""Où tout s'accroche sur le Crabe de quille : ses deux pinces, sa bouche, une patte, le dos et la cale.

Les places sont données pour la barque adulte et suivent la taille des autres âges. Le bout des pinces, lui, vient des
gestes : c'est le point même qui touche la cible ou le quai.
"""
from __future__ import annotations

import numpy as np

from . import crabe_gestes as G
from .prises import AXES, Prise


def bouts_des_pinces(age="adult", taille=1.0) -> dict[str, float]:
    """Du coude au point qui frappe, en centimètres. Les gestes le disent pour chaque âge dès qu'ils le savent."""
    if hasattr(G, "pinces"):
        return dict(G.pinces(age))
    return {c: l * taille for c, l in G.PINCE.items()}


def prises(age="adult", taille=1.0) -> dict[str, Prise]:
    l = bouts_des_pinces(age, taille)
    k = lambda *p: tuple(float(x) for x in np.multiply(p, taille))
    return {p.nom: p for p in (
        Prise("pince_d", "pince_d_avant", (l["d"], 0.0, 0.0), role="bout de la grande pince, le point qui touche"),
        Prise("pince_g", "pince_g_avant", (l["g"], 0.0, 0.0), role="bout de la petite pince"),
        Prise("bouche", "tete", k(9.0, 0, -4.0), role="entre les mandibules : bulles, écume"),
        Prise("patte_av_d", "patte_av_d_03", k(14.0, 0, 0), role="pointe de la patte avant droite"),
        Prise("carapace", "corps", k(0, 0, 27.2), AXES["haut"], role="sur la quille, au milieu du dos"),
        # sous la queue : quand il est mort et retourné, la queue se lève comme une trappe et le butin est là
        Prise("cale", "corps", k(-14.0, 0, -8.8), AXES["bas"], role="butin, sous la queue, quand la barque est à l'endroit"))}
