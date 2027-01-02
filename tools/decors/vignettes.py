"""Petites compositions toutes prêtes : des objets posés comme quelqu'un vient de les laisser.

Une vignette se place d'un seul geste, puis chaque objet reste libre. Les positions sont en mètres, l'axe Z vers le haut,
la façade vers -Y, les caps en degrés. Au bord de l'eau, l'eau est du côté +Y.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Vignette:
    cle: str
    nom: str
    histoire: str       # ce que le joueur comprend en la regardant
    poses: tuple        # (objet, variante, x, y, z, cap)
    traces: tuple = ()  # (trace, x, y, z, cap)
    recit: str = ""


VIGNETTES = {v.cle: v for v in (
    Vignette("marchand_etoffes", "Le marchand d'étoffes", "Les trois teintures du port, une balance pour rien : ici tout se négocie.", (
        ("etal_marche", "indigo", 0, 0, 0, 0), ("etoffes", "rouleaux", -0.80, 0.02, 0.92, 84), ("etoffes", "pliees", 0.02, -0.08, 0.92, 4), ("vaisselle", "vases", 0.62, 0.10, 0.92, 0),
        ("vaisselle", "bols", 0.88, -0.22, 0.92, 20), ("chandelles", None, 0.42, -0.30, 0.92, 0), ("lanterne_seve", "petite", 0.62, -0.52, 1.91, 10), ("lanterne_seve", "petite", -0.38, -0.52, 1.91, 40),
        ("jarre", "bassine", -0.55, 0.0, 0.365, 0), ("glene", "plate", 0.35, 0.0, 0.365, 0), ("ardoise_etal", "chevalet", -1.55, -0.75, 0, 22), ("panier_poisson", "hotte", 1.62, -0.45, 0, 10), ("tabouret", None, 0.3, 0.95, 0, 30)),
        (("feuilles_sol", -0.7, -1.2, 0, 30),)),
    Vignette("poissonnier", "L'étal du poissonnier", "La pêche est vendue ; il ne reste que la glace d'algue, les écailles et l'odeur.", (
        ("etal_poisson", None, 0, 0, 0, 0), ("balance", None, -0.52, 0.20, 0.90, 8), ("panier_poisson", "plateau", 1.30, -0.10, 0, 20), ("panier_poisson", "plateau", 1.22, 0.10, 0.185, -14), ("caisse_quai", "large", -1.42, 0.12, 0, 82), ("ardoise_etal", "chevalet", 0.95, -0.95, 0, -16)),
        (("ecailles_poisson", 0.1, -0.75, 0, 0), ("flaque", -0.45, -1.05, 0, 40))),
    Vignette("partie_de_dames", "La partie interrompue", "Cinq pions, deux tasses encore chaudes : les joueurs viennent de se lever.", (
        ("table_damier", None, 0, 0, 0, 8), ("tabouret", None, -0.62, 0.05, 0, 0), ("tabouret", None, 0.60, -0.18, 0, 65), ("chandelles", None, 0.19, 0.20, 0.785, 0), ("vaisselle", "service", 0.88, 0.62, 0, 30)),
        (("feuilles_sol", 0.3, -0.7, 0, 100),), "chapitre 8 : le damier cloué à un tonneau, cinq pions"),
    Vignette("siege_du_guetteur", "Le siège du guetteur", "Quelqu'un passe ses nuits ici : un fauteuil défoncé, des bottes qui sèchent, du thé.", (
        ("fauteuil_defonce", None, 0, 0, 0, 0), ("bottes", None, 0.62, -0.42, 0, 24), ("rechaud", None, -0.70, -0.25, 0, 40), ("caisse_quai", "pas_touche", 0.78, 0.30, 0, -12), ("lumignon_flottant", None, 0.78, 0.30, 0.335, 0)),
        (), "chapitre 2 : un fauteuil défoncé derrière les tonneaux"),
    Vignette("chantier_de_calfat", "Le chantier du calfat", "Une coque fendue attend d'être recollée à la sève.", (
        ("barque", "retournee", 0, 0, 0, 0), ("etabli_calfat", None, 0.35, -1.65, 0, 172), ("pot_goudron", None, -1.15, -1.15, 0, 0), ("glene", "goudronnee", -1.75, -1.55, 0, 60), ("rames", "seule", 1.95, 0.0, 0, 6), ("rames", "seule", 2.15, 0.1, 0, 2)), ()),
    Vignette("amarrage", "L'amarrage", "Une aussière bien lovée : la barque ne repartira pas ce soir.", (
        ("bitte_vertebre", "amarree", 0, 0, 0, 0), ("glene", "plate", 0.62, -0.98, 0, 35), ("defense_corde", None, -0.62, 0.60, -0.08, 0)), ()),
    Vignette("pile_de_caisses", "Les caisses de la douane", "Trois arrivages, trois couleurs, un seul sceau.", (
        ("caisse_quai", "large", 0, 0, 0, 0), ("caisse_quai", "indigo", -0.04, 0.02, 0.485, 15), ("caisse_quai", "haute", 0.86, 0.14, 0, -9), ("sac_sel", "debout", -0.78, -0.10, 0, 30), ("jarre", "bleue", 0.74, -0.62, 0, 0), ("glene", "plate", 0.86, 0.14, 0.71, 0)), (("feuilles_sol", -0.3, -0.75, 0, 10),)),
    Vignette("banc_des_adieux", "Le banc des adieux", "Deux prénoms gravés dessous ; l'un des deux s'efface.", (
        ("banc_quai", "dossier", 0, 0, 0, 0), ("bateau_jouet", None, 0.42, -0.04, 0.47, 30), ("feuilles_erable", "tas", -0.7, 0.35, 0.004, 0)), (("feuilles_sol", 0.2, -0.6, 0, 0),), "chapitre 1 : « Lisane et moi » sous un banc"),
    Vignette("coin_de_peche", "Le coin de pêche", "Une ligne encore tendue, un casier ouvert, personne.", (
        ("canne_peche", None, 0, 0, 0, 0), ("tabouret", None, 0.42, 0.72, 0, 15), ("casier_crabes", "pose", 1.05, 0.45, 0, -30), ("panier_poisson", "hotte", -0.45, 0.55, 0, 0), ("filet_tas", None, 1.35, 1.45, 0, 40)), (("ecailles_poisson", 0.5, 0.2, 0, 0),)),
    Vignette("pavois", "Le pavois", "Les couleurs d'Oréa, à demi noyées comme l'anneau de l'emblème.", (("mat_pavois", None, 0, 0, 0, 0), ("banniere", "garance", 0, -0.10, 4.08, 0)), ()),
)}


def deplie(cle, x=0.0, y=0.0, z=0.0, cap=0.0):
    """Positions de tous les objets et de toutes les traces d'une vignette posée en (x, y, z), tournée de `cap` degrés."""
    v = VIGNETTES[cle]
    c, s = math.cos(math.radians(cap)), math.sin(math.radians(cap))
    m = lambda a, b: (x + c * a - s * b, y + s * a + c * b)
    return ([(o, w, *m(a, b), z + h, cap + k) for o, w, a, b, h, k in v.poses], [(t, *m(a, b), z + h, cap + k) for t, a, b, h, k in v.traces])


def registre() -> list:
    from .catalogue import charge
    f = charge()
    return [{"id": f"VIG_{v.cle}", "nom": v.nom, "histoire": v.histoire, "recit": v.recit,
             "objets": [{"modele": f[o].modele(w or f[o].variantes[0]), "position_m": [round(a, 3), round(b, 3), round(h, 3)], "cap_deg": k} for o, w, a, b, h, k in v.poses],
             "traces": [{"trace": f"DEC_{t}", "position_m": [round(a, 3), round(b, 3), round(h, 3)], "cap_deg": k} for t, a, b, h, k in v.traces]} for v in VIGNETTES.values()]
