"""Oréa | Maison Sauge 07. Le plan de pose : quelles pièces, où, et dans quel état. Sans Blender.

`FIXES` : le bâti, posé à l'origine. `POSES` : [pièce, x, y, z, lacet en degrés, groupe]. Un groupe s'allume ou s'éteint d'un bloc :
« Mezzanine » est un achat du joueur, « Lierre » suit l'âge de la maison, « Exemple » et « ExempleEtage » montrent une décoration possible.
Un meuble regarde vers -Y ; ce qui s'accroche a son dos en y = 0."""
import importlib
from functools import lru_cache
from math import radians

import numpy as np

import corps
from corps import BAIE, BAIES, CROISEE, FACADE, LONGUE, M, P, PORTE, SABLIERE, SOL
from toile import tourne

FIXES = {
    "corps": ["Murs", "Fondation", "Marches", "Colombages", "Charpente", "Rives", "Ardoises", "Cheminee"],
    "ouvrages": ["Fenetres", "Rosace", "Marquise", "Gouttieres", "Foyer", "Poele", "Plancher", "Lambris"],
    "jardin": ["MoussesToit", "MoussesPierre"],
}
ETAGE = {"ouvrages": ["Mezzanine", "Escalier", "GardeCorps"]}
MODULES = ("corps", "ouvrages", "mobilier", "etoffes", "jardin", "souvenirs")
EN_PLUS = ["Fumee", "Ponton", "EnseignePotence", "EnseignePanneau", "Heurtoir", "Lierre0", "Lierre2", "Lierre4"]  # livrées, posées par le jeu


@lru_cache(maxsize=None)
def _module(nom):
    for m in MODULES:
        try:
            module = importlib.import_module(m)
        except ModuleNotFoundError as e:
            if e.name != m:
                raise
            continue
        f = getattr(module, "PIECES", {}).get(nom) or (getattr(module, nom, None) if m in ("corps", "ouvrages") else None)
        if f:
            return m, f
    raise KeyError("Pièce inconnue : " + nom)


@lru_cache(maxsize=None)
def toile(nom):
    return _module(nom)[1]()


def climat(nom):
    """Ce que la pluie et le vent font à une pièce : suffixe de ses matières dans Unreal."""
    m = _module(nom)[0]
    if nom in ("EnseignePanneau", "Girouette"):
        return "_Pendu"
    if nom in ("Volet", "VoletMiroir", "Ponton", "EnseignePotence", "GirouetteAxe") or m == "jardin" and nom not in ("HerbesSechees", "Buches", "Balai"):
        return "_Dehors"
    if nom in ("Rideau", "RideauMiroir", "RideauTire", "Cantonniere"):
        return "_Vent"
    return "_Bati" if m in ("corps", "ouvrages") and nom != "Porte" else ""


def _volets():
    out = []
    larg, bas, _ = BAIE
    for mur, c in BAIES:
        for s in (-1, 1):
            # Gonds sur le montant de la baie ; volet ouvert, à plat contre le mur, légèrement en biais.
            u = (c if mur is FACADE else -c) + s * (larg / 2 + .035)
            p = mur(u, bas + .01, .205)
            base = 0 if mur is FACADE else 180
            out.append(["Volet" if s > 0 else "VoletMiroir", *p.round(4).tolist(), base - s * 5, "Bati"])
    return out


class Plan:
    def __init__(self):
        self.poses = [["Porte", PORTE[0] / 2 - .01, -.05, 0, 0, "Bati"]] + _volets()

    def pose(self, groupe, nom, x, y, z=0., lacet=0., **dessus):
        """Pose une pièce. `dessus` : ancre=pièce ou ancre=(pièce, lacet), posée sur cette ancre."""
        self.poses.append([nom, round(x, 4), round(y, 4), round(z, 4), lacet, groupe])
        if dessus:
            R = tourne((0, 0, 1), radians(lacet))
            for ancre, quoi in dessus.items():
                fils, tour = quoi if isinstance(quoi, tuple) else (quoi, 0)
                p = R @ np.array(toile(nom).ancres[ancre][0]) + np.array([x, y, z])
                self.pose(groupe, fils, *p, lacet + tour)
        return self

    def ancre(self, groupe, piece, ancre, nom, lacet=0., decale=(0, 0, 0), **dessus):
        """Pose une pièce sur une ancre du bâti."""
        p = np.array(toile(piece).ancres[ancre][0]) + np.array(decale)
        return self.pose(groupe, nom, *p, lacet, **dessus)


def _dehors(p):
    """La façade vit : jardinières, pots, lanternes, panier et caisse, feuilles d'érable poussées par le vent."""
    j = "Jardin"
    p.pose(j, "JardinierePlantee", -3.216, -.47, .52).pose(j, "JardinierePlantee", 3.216, -.47, .52)
    sur, dans = -.163, SOL
    p.pose(j, "JarreLavande", -1.34, -.60, sur, 20).pose(j, "JarreFleurs", 1.44, -.62, sur, 140).pose(j, "JarreLavande", 1.98, -.78, dans, 250)
    for x, y, z, pot, plante, a in ((-1.92, -.70, dans, "PotC", "SaugeC", 200), (-2.36, -.62, dans, "PotA", "Eglantine", 10), (2.44, -.60, dans, "PotC", "SaugeA", 75)):
        p.pose(j, pot, x, y, z, a, terre=(plante, a))
    for x, y, a in ((-5.35, 1.0, 30), (-5.45, 2.3, 130), (-5.35, 5.1, 220)):
        p.pose(j, "PotC", x, y, dans, a, terre=(("SaugeB", "Fougere", "SaugeA")[int(a) % 3], a))
    p.pose(j, "Caisse", -4.78, -1.02, dans, 8).pose(j, "Corbeille", -4.02, -.92, dans, 40).pose(j, "Caisse", -4.72, -1.00, dans + .42, -14)
    p.pose(j, "Tonneau", 5.42, 7.47, dans, 30).pose(j, "Tonneau", 5.52, .95, dans, 100).pose(j, "Caisse", 5.48, 1.75, dans, 84).pose(j, "Seau", 5.50, 1.72, dans + .42, 20)
    p.pose(j, "Arrosoir", -2.75, -.78, dans, 205)
    for x, y, a in ((-2.4, -2.1, 10), (.7, -2.6, 80), (2.9, -1.7, 150), (4.2, -2.9, 220), (-.9, -3.6, 300), (3.5, -4.2, 20), (1.9, -3.4, 260)):
        p.pose(j, "FeuillesMortes", x, y, dans + .002, a)
    for x, y, a, n in ((-1.50, -.80, 0, "MousseB"), (1.62, -1.08, 90, "MousseA"), (-1.72, -1.10, 30, "MousseA"), (3.0, -.40, 0, "MousseB"), (-3.3, -.40, 10, "MousseA"), (4.35, -.42, 0, "MousseB"), (-4.3, -.41, 5, "MousseB")):
        p.pose(j, n, x, y, dans, a)
    p.pose("Lierre", "LierrePoteau", 4.62, -.375, .285).pose("Lierre", "Grimpante", -4.55, -.345, SABLIERE[0] + .12)
    for cote in ("gauche", "droite"):
        p.ancre("Bati", "Marquise", "lanterne_" + cote, "GrandeApplique", 0, (0, 0, .26), lanterne="GrandeLanterne")
    p.pose("Bati", "GirouetteAxe", 0, corps.ARRIERE + .07, LONGUE.faite + .66, 0, girouette=("Girouette", 35))


# Ce que porte chaque rayon de la bibliothèque, de gauche à droite : une lettre par livre, un blanc où quelqu'un a pris le sien, et ce que l'on pose là « pour cinq minutes ».
RAYONS = ("DADCFEBDAE CF", "BFACE  PileLivres DC", "ECADBFDACE", "FBDACE TropheeBoussole BAD", "ACFDBEAD FCB", "CEB Tasse  ADFACE", "BDAFCE BADCE", "PileLivres  EBFAD", "DCAEB Bocaux FAC")


def _rayons(p, groupe, ancres, x0, y0):
    """Range les livres. Chacun est un peu plus tiré ou poussé que son voisin, et jamais tout à fait droit ; rien ne dépasse du rayon."""
    R, h = tourne((0, 0, 1), radians(-90)), np.random.default_rng(43)
    for r, contenu in enumerate(RAYONS):
        q, x = np.array(ancres[f"rayon_{r}"][0]), -.325
        for mot in contenu.replace(" ", " \x00 ").split(" "):
            if mot == "\x00":
                x += .018
                continue
            for nom in ([mot] if len(mot) > 1 and not mot.isupper() else ["Livre" + c for c in mot]):
                S = toile(nom).tout()[0]
                bas, haut = S.min(0), S.max(0)
                if x + haut[0] - bas[0] > .33:
                    break                                           # le rayon est plein
                livre = nom.startswith("Livre")
                lieu = q + np.array([x - bas[0], .018 + h.uniform(0, .022) - bas[1] if livre else .05 - bas[1], .002])
                p.pose(groupe, nom, *(R @ lieu + np.array([x0, y0, 0])), -90 + (h.uniform(-1.2, 1.2) if livre else h.uniform(-9, 9)))
                x += haut[0] - bas[0] + .005 + .02 * (not livre)


def _dedans(p):
    """Ce qui fait vivre la maison même vide (feux, rideaux, lumières aux fenêtres, coffre et pupitre), puis une décoration possible, pièce par pièce."""
    v, e = "Vie", "Exemple"
    # Le coin du feu.
    p.ancre(v, "Foyer", "foyer", "Chenets").ancre(v, "Foyer", "foyer", "BuchesFoyer", 0, (0, 0, .04))
    p.pose(e, "Cremaillere", corps.FOYER, 7.16, 2.06)
    c = toile("Cremaillere").ancres["crochet"][0]
    p.pose(e, "Chaudron", corps.FOYER + c[0], 7.16, 2.06 + c[2] - toile("Chaudron").ancres["anse"][0][2], 15)
    p.pose(e, "Tisonniers", -.58, 6.92).pose(e, "Soufflet", -3.05, 6.62, .03, 70).pose(e, "Buches", -3.62, 7.34)
    for k, n, a in ((0, "Bocaux", 0), (1, "TropheeBoussole", 12), (2, "LanternePosee", 0), (3, "Theiere", 30)):
        p.ancre(e, "Foyer", f"manteau_{k}", n, a)
    p.ancre(e, "Foyer", "au_dessus", "CarteMurale", 0, (0, 0, -.12))
    # Le poêle de l'entrée : son feu regarde la porte, sa lanterne pend derrière la fenêtre de gauche.
    p.ancre(v, "Poele", "foyer", "BuchesFoyer", 90).ancre(v, "Poele", "crochet", "Lanterne", 20)
    p.ancre(e, "Poele", "tablette_0", "Tasse", 60).ancre(e, "Poele", "tablette_1", "Chandelle", 0)
    p.pose(e, "Tapis", -1.72, 4.78, .002)
    p.pose(e, "Fauteuil", -2.86, 5.30, 0, 150, accoudoir="Plaid").pose(e, "Fauteuil", -.78, 5.26, 0, -149, assise="Coussin")
    p.pose(e, "Tabouret", -1.84, 5.15, .05, 10, dessus="Tasse")
    # La table, le pain, les chaises tirées comme si l'on venait de se lever.
    p.pose(e, "Table", 2.35, 2.78, 0, 0, centre="Bougeoir", place_0=("Vaisselle", 180), place_1="Pain")
    p.pose(e, "Chaise", 1.98, 2.10, 0, 184).pose(e, "ChaiseB", 2.74, 3.46, 0, -3).pose(e, "ChaiseC", 2.86, 1.98, 0, 158)
    # Aux fenêtres de la rue, une lumière et trois silhouettes : on sait que quelqu'un vit là.
    for c, a, autres in ((-3.50, 20, (("TropheeCloche", -3.06, 0), ("LivreF", -2.80, 90))), (3.47, 160, (("Theiere", 3.10, 200), ("Bocaux", 2.86, 0)))):
        p.pose(v, "Bougeoir", c, -.04, .845, a)
        for n, x, b in autres:
            p.pose(e, n, x, -.04, .845, b)
    # Le mur du fond : buffet, vaisselier, casseroles.
    p.pose(e, "Buffet", .86, 7.35).pose(e, "Vaisselier", .86, 7.60, .965, **{f"assiette_{k}": "AssietteB" if k in (1, 6) else "Assiette" for k in range(8) if k != 3})
    p.pose(e, "Vaisselle", 1.34, 7.22, .965, 190).pose(e, "Tasse", 1.02, 7.20, .965, 40).pose(e, "Tasse", .90, 7.25, .965, 250).pose(e, "Bocaux", .82, 7.24, .965, 4)
    p.pose(e, "Mortier", .40, 7.28, .965, 20).pose(e, "Casseroles", -.24, 7.60, 2.00)
    # La chambre, sous la mezzanine.
    p.pose(e, "Lit", 3.72, 6.50, 0, -90, matelas="Matelas").pose(e, "Oreiller", 4.46, 6.86, .61, -90).pose(e, "OreillerB", 4.46, 6.14, .61, -90)
    m = toile("Lit").ancres["matelas"][0][2] + .2
    p.pose(e, "Couette", 3.66, 6.50, m, -90)
    bord = corps.BORD + .09                                                                       # l'alcôve se ferme par des tentures, pendues au bord de la mezzanine
    p.pose(e, "Tringle", 3.20, bord, 2.42, 180)                                                   # deux tringles qui se croisent, comme sur une baie large
    p.pose(e, "Tringle", 3.91, bord + .045, 2.42, 180)
    for x, n in ((2.70, "RideauMiroir"), (3.52, "Rideau"), (4.06, "RideauMiroir"), (4.40, "Rideau")):
        p.pose(e, n, x, bord, 2.42, 180)
    p.pose(e, "Chevet", 4.56, 5.38, 0, -90, chandelle="Chandelle", livre=("LivreF", 90))
    p.pose(e, "TapisRond", 2.10, 5.62, .002)
    # Le mur de droite : livres sous la fenêtre, tableau des découvertes, souvenirs.
    b = toile("Bibliotheque").ancres
    p.pose(e, "Bibliotheque", 4.59, 2.66, 0, -90, chandelle=("LanternePosee", 15))
    _rayons(p, e, b, 4.59, 2.66)
    p.pose(e, "TableauDecouvertes", M - .005, 4.42, 1.72, -90)
    p.pose(e, "EtagereSouvenirs", M - .005, .98, 1.50, -90, objet1="TropheePlume", objet2="TropheeCloche", objet3="TropheeBrume")
    p.pose(v, "Applique", M - .02, 1.27, 2.34, -90, lanterne="Lanterne")                     # au poteau du mur : elle éclaire les souvenirs, et la fenêtre de droite vue de la rue
    p.pose(e, "Banc", 3.216, .24, 0, 180, place_1="CoussinB")                                # devant : le coffre du joueur, un acteur du jeu (Reserve_MaisonSauge)
    # L'entrée : vitrine, socle dans l'angle, banc face au poêle, journal, poteau des jours.
    p.pose(e, "Vitrine", -1.74, .26, 0, 180, objet1="TropheeMasque", objet2="TropheeEclat", objet4="Cloche")
    p.pose(e, "SocleTrophee", -4.50, .36, 0, 120, objet="TropheePince")
    p.pose(e, "Banc", -3.20, .20, 0, 180, place_0="CoussinB")
    p.pose(v, "Lutrin", -2.35, 2.72, 0, 12, journal="Journal")                               # le pupitre du propriétaire reste, même maison vide
    p.pose(e, "PoteauDesJours", 1.30, .03, 0, 180).pose(e, "TapisRond", 0, 1.35, .002, 40).pose(e, "Balai", -4.62, 5.05, 0, 90).pose(e, "Sac", 2.02, 7.30, 0, 15)
    # Aux fenêtres, des rideaux de lin ; aux solives, des herbes et des lanternes ; sous la croisée, le lustre.
    for c, y, a in ((-3.216, .15, 180), (3.216, .15, 180), (3.216, P - .15, 0)):              # au fond à gauche, la cheminée prend la place
        R = tourne((0, 0, 1), radians(a))
        p.pose(v, "Tringle", c, y, 2.42, a)
        if a:                                                                                     # côté rue, un voile de dentelle dans l'embrasure
            p.pose(v, "Cantonniere", c, .035, 2.455)
        for s, n in ((-1, "Rideau"), (1, "RideauMiroir")) if a else ((-1, "RideauTire"), (1, "RideauTire")):       # ouverts sur la rue, tirés côté chambre
            d = R @ np.array([s * (.98 if a else .3857), 0, 0])
            p.pose(v, n, c + d[0], y + d[1], 2.42, a)
    for k, a in ((0, 10), (1, 70), (2, 120)):
        p.ancre("ExempleEtage", "Mezzanine", f"solive_{k}", "HerbesSechees", a)
    p.ancre("Mezzanine", "Mezzanine", "lanterne_0", "Lanterne").ancre("Mezzanine", "Mezzanine", "lanterne_1", "Lanterne", 30)
    p.pose(e, "Lustre", 0, CROISEE, LONGUE.faite - 1.22)
    # Le nid sous le toit.
    h, g = corps.ETAGE, "ExempleEtage"
    p.pose(g, "Matelas", -3.06, 5.72, h, 90).pose(g, "Couette", -3.11, 5.72, h + .20, 90).pose(g, "Oreiller", -3.80, 5.64, h + .20, 90)
    p.pose(g, "PileLivres", -1.72, 5.95, h, 25, dessus="LanternePosee").pose(g, "TapisRond", .9, 6.1, h + .002, 0).pose(g, "Fauteuil", 1.15, 6.62, h, -28, assise="CoussinB")
    p.pose(g, "Coffre", 2.55, 7.15, h, 0, charniere="Couvercle")


def _plan():
    p = Plan()
    _dehors(p), _dedans(p)
    return p.poses


POSES = _plan()
