"""Atelier : les recettes, l'ouvrage que l'on soigne geste après geste, la trempe de ville en ville et les procédés perdus.

À gauche, une seule liste sert aux recettes, aux pièces et aux procédés ; pendant un ouvrage, le carnet des humeurs prend sa place.
À droite, une page par onglet. Rien ici ne dit une règle : les nombres et les phrases viennent du C++, qui les lit dans les données.
"""
from ..fiche import IVOIRE, OR, bar, canvas, column, image, overlay, text
from ..pieces import RARITIES, button, detail, fact, frame, panel, purse, quiet, rail, search, tabs, tile
from .montures import ALERT, DIM, GOOD, SOFT, tiled

ROWS, TABS, TRADES, NEEDS, MOODS, GRADES, HOLDS, ACTS, STEPS, ASKS, AMONG, SLOTS, NOTES, GAINS = 9, 4, 5, 4, 4, 4, 12, 4, 5, 3, 8, 4, 12, 3
LX, LW, LTOP, LY, STEP = 122, 344, 150, 284, 53
X, Y, W, H = 500, 206, 916, 556                      # la page, à droite de la liste
RIGHT = 590                                          # colonne de droite d'une page, dans son panneau
AURA = dict(calm="#67D8C4", supple="#8FE0A8", bright="#FFE7A8", sulky="#B49CF0")
SEAMS = ("marine", "noon_gold", "pale_hemp", "ember", "twin_pearl")
HAVE = dict(Assez=dict(color=GOOD), Manque=dict(color=ALERT), Normal=dict(color=IVOIRE))
SAID = dict(Normal=dict(color=SOFT), Alerte=dict(color=ALERT), Bon=dict(color=GOOD), Eteint=dict(color=DIM))


def thing(n, x, y, side):
    """Petite case qui n'agit pas seule : le clic appartient à la ligne."""
    edge = round(side * .11)
    return overlay(None, image("UI/Alveole").align("fill", "fill"), image("Icones/or", name=f"{n}_Icone").align("fill", "fill").pad(edge, edge, edge, edge),
                   image("UI/Rarete_common", name=f"{n}_Rarete").align("fill", "fill").states(**{r: dict(image=f"UI/Rarete_{r}") for r in RARITIES})).at(x, y, side, side)


def centred(style, name, x, y, w, h, lines=None, **props):
    return text(style, name=name, wrap=w, justify="center", lines=lines, **props).at(x, y, w, h)


# ---------------------------------------------------------------- Colonne de gauche

def trade(i):
    n = f"Metier_{i:02}"
    inside = text("Petit", "Tout") if i == 0 else image("UI/ICO_Enclume", name=f"{n}_Icone", w=28, h=28)
    return overlay(n, image("UI/Onglet", name=f"{n}_Fond").align("fill", "fill").states(Normal=dict(image="UI/Onglet", opacity=.85), Vif=dict(image="UI/OngletVif", opacity=1), Choisi=dict(image="UI/OngletActif", opacity=1),
                                                                                 ChoisiVif=dict(image="UI/OngletActifVif", opacity=1)), inside.align("center", "center")).at(i * 70, 46, 64, 42).hit()


def heads():
    """Ce qui surmonte la liste : chercher parmi les recettes, ou dire à quoi servent les pièces et les procédés."""
    def told(name, title):
        return canvas(name, text("Section", title).at(0, 0, LW, 34), text("Petit", name=f"{name}_Texte", wrap=LW, lines=4).at(0, 36, LW, 90)).at(LX, LTOP, LW, 128).hidden()
    return [canvas("TeteRecettes", *search("Recherche", "Chercher…", 0, 3, 206),
                   canvas("Faisable_00", image("UI/Choix", name="Faisable_00_Fond").at(-4, -3, 140, 46).states(Vide=dict(opacity=0), Survol=dict(image="UI/ChoixSurvol", opacity=1), Choisi=dict(image="UI/Choix", opacity=1)),
                          image("UI/Bascule", name="Faisable_00_Bascule_Etat").at(4, 8, 44, 24).states(Non=dict(image="UI/Bascule"), Oui=dict(image="UI/BasculeActive")), text("Petit", "Faisables").at(54, 9, 80, 24)).at(212, 0, 134, 40).hit(),
                   *[trade(i) for i in range(TRADES)], text("Petit", name="Metier_Texte", overflow="ellipsis").at(0, 96, LW, 26)).at(LX, LTOP, LW, 128),
            told("TetePieces", "Tes pièces"), told("TeteProcedes", "Procédés perdus")]


def line(i):
    n = f"Ligne_{i:02}"
    return tiled("Ligne", i, LX, LY + i * STEP, LW, STEP - 6, thing(n, 3, 2, 43), text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(56, -2, 280, 30).states(Normal=dict(color=IVOIRE), Eteint=dict(color=DIM)),
                 text("Petit", name=f"{n}_Sous", overflow="ellipsis").at(56, 24, 246, 26), text("Corps", name=f"{n}_Compte", justify="right", overflow="ellipsis").at(256, -1, 82, 29).states(**HAVE),
                 image("UI/ICO_Etoile", name=f"{n}_Marque").at(314, 24, 22, 22).hidden())


def book():
    """Le carnet, à la place de la liste : ce que donne chaque humeur, et ce que vaut chaque rang."""
    def mood(i):
        n = f"Humeur_{i:02}"
        return canvas(n, image("UI/PanneauFin", name=f"{n}_Fond").at(0, 0, LW, 62).states(Autre=dict(opacity=.55), Ensuite=dict(opacity=.8), Maintenant=dict(opacity=1)), image("UI/Humeur_calm", name=f"{n}_Icone").at(10, 11, 40, 40),
                      text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(62, 5, 150, 30), text("Petit", name=f"{n}_Don", overflow="ellipsis").at(62, 32, 272, 26),
                      text("Petit", name=f"{n}_Quand", justify="right", color=OR).at(212, 8, 120, 24)).at(0, 38 + i * 67, LW, 62)

    def grade(i):
        n = f"Rang_{i:02}"
        return canvas(n, image("UI/ICO_Coche", name=f"{n}_Marque").at(4, 5, 24, 24).states(Atteint=dict(image="UI/ICO_Coche", opacity=1), Possible=dict(image="UI/ICO_Etoile", opacity=.8), Ferme=dict(image="UI/ICO_Cadenas", opacity=.45)),
                      text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(40, 0, 190, 30).states(**SAID), text("Petit", name=f"{n}_Soin", justify="right").at(230, 3, 108, 24),
                      text("Petit", name=f"{n}_Don", overflow="ellipsis").at(40, 27, 300, 26)).at(0, 350 + i * 63, LW, 56)
    return canvas("Carnet", text("Section", "L’humeur de la matière").at(0, 0, LW, 36), *[mood(i) for i in range(MOODS)], image("UI/Filet").at(0, 304, LW, 9), text("Section", "Ce que vaut l’ouvrage").at(0, 314, LW, 36),
                  *[grade(i) for i in range(GRADES)]).at(LX, LTOP, LW, 612).hidden()


def left():
    return [*heads(), canvas("Ligne").at(LX - 8, LY - 6, LW + 20, ROWS * STEP + 8).hit(), *[line(i) for i in range(ROWS)], *rail("Rail", LX + LW + 8, LY, ROWS * STEP - 8), book(),
            text("Corps", name="Liste_Vide", wrap=290, justify="center").at(LX + 27, LY + 120, 290, 200).hidden()]


# ---------------------------------------------------------------- Fabriquer

def need(i):
    n = f"Matiere_{i:02}"
    return tiled("Matiere", i, 0, 40 + i * 67, 546, 61, image("UI/PanneauFin").at(0, 0, 546, 61), thing(n, 8, 6, 49), text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(70, 4, 310, 30),
                 text("Petit", name=f"{n}_Sous", overflow="ellipsis").at(70, 32, 330, 26), text("Ligne", name=f"{n}_Compte", justify="right").at(390, 4, 142, 28).states(**HAVE),
                 text("Petit", name=f"{n}_Etat", justify="right", overflow="ellipsis").at(400, 32, 132, 26).states(**SAID))


def told(name, icon, x, y, w, lines=2):
    """Une remarque avec son signe."""
    return canvas(name, image(icon, name=f"{name}_Signe").at(0, 0, 24, 24), text("Petit", name=f"{name}_Texte", wrap=w - 34, lines=lines).at(34, 1, w - 34, 27 * lines)).at(x, y, w, 27 * lines + 1)


def making():
    return canvas("PageFabriquer", text("Section", "Ce qu’il faut").at(0, -2, 174, 36), text("Petit", name="Besoin_Sous", justify="right", overflow="ellipsis").at(390, 7, 156, 26), quiet("Retour_00", "Recette d’avant", "Corps").at(346, -6, 200, 40).hidden(), *[need(i) for i in range(NEEDS)],
                  image("UI/Filet").at(0, 312, 546, 9), column(None, *[fact("Cout", i) for i in range(3)]).at(0, 325, 546, 108),
                  button("Faire_00").at(0, 438, 266, 54), button("Faire_01").at(280, 438, 266, 54),
                  text("Petit", name="Fabriquer_Note", wrap=262, lines=2).at(2, 495, 264, 54).states(**SAID), text("Petit", name="Soigner_Note", wrap=262, lines=2).at(282, 495, 264, 54).states(**SAID),
                  panel(RIGHT - 20, -10, 346, 576), detail("Fiche", 308).at(RIGHT, 10, 308, 410), image("UI/Filet", name="Fiche_Filet").at(RIGHT, 426, 308, 9),
                  told("Inedite", "UI/ICO_Etoile", RIGHT, 440, 308).hidden(), told("Premier", "UI/ICO_Coupe", RIGHT, 498, 308)).at(X, Y, W, H)


# ---------------------------------------------------------------- L'ouvrage soigné

def aura(mood, ms, low):
    """La lueur d'une humeur. Chacune a son souffle : lent quand la matière est calme, court quand elle boude."""
    return overlay(f"Aura_{mood}", image("UI/Halo", tint=AURA[mood]).align("fill", "fill")).at(0, 0, 300, 300).pulse(ms, low).hidden()


def measure(name, y, w=466):
    """Une jauge et son espoir : la partie pâle est ce que donnerait le geste visé."""
    return canvas(name, text("Ligne", name=f"{name}_Nom").at(0, 0, 200, 28), text("Ligne", name=f"{name}_Valeur", justify="right").at(200, 0, w - 200, 28), image("UI/Jauge").at(0, 30, w, 20),
                  bar(f"{name}_Espoir", "UI/JaugePleine", w - 16, 12, opacity=.42).at(8, 34, w - 16, 12), bar(f"{name}_Barre", "UI/JaugePleine", w - 16, 12).at(8, 34, w - 16, 12)).at(450, y, w, 52)


def act(i):
    n = f"Geste_{i:02}"
    return tiled("Geste", i, i * 232, 408, 220, 148, image("UI/PanneauFin").at(0, 0, 220, 148), image("UI/ICO_Main", name=f"{n}_Icone").at(12, 11, 38, 38).states(Normal=dict(opacity=1), Eteint=dict(opacity=.35)),
                 text("Ligne", name=f"{n}_Nom", wrap=152, lines=2).at(60, 5, 154, 54).states(Normal=dict(color=IVOIRE), Eteint=dict(color=DIM)), text("Corps", name=f"{n}_Effet", overflow="ellipsis").at(14, 62, 196, 29).states(**SAID),
                 text("Petit", name=f"{n}_Texte", wrap=194, lines=2).at(14, 90, 196, 52).states(**SAID))


def working():
    open_ = canvas("Ouvrage", *[aura(m, ms, low) for m, ms, low in (("calm", 4200, .6), ("supple", 3000, .5), ("bright", 2200, .55), ("sulky", 1600, .7))],
                   image("UI/Alveole").at(66, 66, 168, 168), image("Icones/or", name="Ouvrage_Icone").at(84, 84, 132, 132),
                   image("UI/Humeur_calm", name="Humeur_Signe").at(226, 20, 62, 62), centred("Titre", "Humeur_Titre", 0, 296, 400, 44), centred("Corps", "Humeur_Texte", 0, 342, 400, 58, 2),
                   text("Petit", "Ensuite", justify="center", color=OR).at(302, 128, 120, 24), image("UI/Humeur_calm", name="Suite_Signe").at(336, 154, 52, 52), text("Corps", name="Suite_Nom", justify="center").at(302, 208, 120, 28),
                   text("Section", name="Ouvrage_Nom", overflow="ellipsis").at(450, -2, 466, 37), text("Petit", name="Ouvrage_Sous", overflow="ellipsis").at(450, 34, 466, 26),
                   text("Ligne", name="Reste_Texte", overflow="ellipsis").at(450, 64, 130, 30), *[image("UI/ICO_Losange", name=f"Reste_{i:02}").at(584 + i * 27, 66, 24, 24).states(Reste=dict(opacity=1), Vise=dict(opacity=.55), Fait=dict(opacity=.16)).hidden() for i in range(HOLDS)],
                   measure("Forme", 98), measure("Soin", 158),
                   *[w for i in range(GRADES - 1) for w in (canvas(f"Seuil_{i:02}", image(color="#04121B").at(0, 0, 6, 24), image(color="#FFF3D6").at(2, 2, 2, 20)).at(450, 186, 6, 24),
                                                            text("Vignette", name=f"Seuil_{i:02}_Nom", justify="right").at(450, 212, 130, 22).states(**SAID))],
                   told("Espoir", "UI/ICO_Etoile", 450, 242, 466, 1), text("Petit", name="Ouvrage_Rend", wrap=466, lines=3).at(450, 269, 466, 80), button("Finir_00").at(450, 350, 466, 52), *[act(i) for i in range(ACTS)]).at(0, 0, W, H).hidden()
    free = canvas("Etabli", image("UI/Halo", opacity=.35, tint=AURA["calm"]).at(318, 0, 280, 280), image("UI/ICO_Enclume").at(398, 78, 120, 120), centred("Titre", "Etabli_Titre", 128, 282, 660, 44), centred("Corps", "Etabli_Texte", 178, 330, 560, 90, 3),
                  centred("Petit", "Etabli_Reste", 178, 422, 560, 26), button("Choisir_00", "Choisir une recette").at(298, 462, 320, 56)).at(0, 0, W, H)
    return canvas("PageOuvrage", free, open_).at(X, Y, W, H).hidden()


# ---------------------------------------------------------------- La trempe

def station(i):
    n = f"Etape_{i:02}"
    return tiled("Etape", i, i * 185, 126, 176, 146, image("UI/PanneauFin").at(0, 0, 176, 146), image(f"UI/Couture_{SEAMS[i]}", name=f"{n}_Couture").at(8, 15, 160, 20).states(Posee=dict(opacity=1), Prochaine=dict(opacity=.62), Attente=dict(opacity=.28)),
                 text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(14, 42, 156, 30), text("Petit", name=f"{n}_Ville", overflow="ellipsis").at(14, 69, 156, 26), text("Petit", name=f"{n}_Maitre", overflow="ellipsis").at(14, 91, 160, 26),
                 image("UI/ICO_Coche", name=f"{n}_Marque").at(13, 116, 20, 20).states(Faite=dict(image="UI/ICO_Coche", opacity=1), Prochaine=dict(image="UI/ICO_Losange", opacity=1), Loin=dict(image="UI/ICO_Chevron", opacity=.6), Fermee=dict(image="UI/ICO_Cadenas", opacity=.5)),
                 text("Petit", name=f"{n}_Etat", overflow="ellipsis").at(38, 115, 132, 26).states(**SAID))


def asked(i):
    n = f"Demande_{i:02}"
    return tiled("Demande", i, RIGHT, 296 + i * 50, 308, 44, thing(n, 2, 1, 42), text("Corps", name=f"{n}_Nom", overflow="ellipsis").at(52, -1, 190, 29), text("Petit", name=f"{n}_Sous", overflow="ellipsis").at(52, 22, 190, 26).states(**SAID),
                 text("Corps", name=f"{n}_Compte", justify="right").at(242, 9, 56, 26).states(**HAVE))


def tempering():
    def gain(i):
        n, y = f"Gain_{i:02}", 30 + i * 29
        return canvas(n, text("Petit", name=f"{n}_Nom", overflow="ellipsis").at(0, 3, 138, 26), text("Corps", name=f"{n}_Avant", justify="right", overflow="ellipsis").at(138, 0, 68, 29),
                      text("Corps", name=f"{n}_Apres", justify="right", overflow="ellipsis").at(212, 0, 96, 29).states(Plus=dict(color=GOOD), Egal=dict(color=IVOIRE))).at(RIGHT, y, 308, 28)
    return canvas("PageTremper", thing("Piece", 0, 0, 104), text("Section", name="Piece_Nom", overflow="ellipsis").at(120, 2, 426, 37), text("Petit", name="Piece_Genre", overflow="ellipsis").at(120, 38, 426, 26).states(**{r: dict(color=c) for r, c in RARITIES.items()}),
                  text("Corps", name="Piece_Trempe", overflow="ellipsis").at(120, 66, 426, 29),
                  text("Petit", "Aujourd’hui", justify="right", color=OR).at(RIGHT + 96, 2, 110, 26), text("Petit", name="Gain_Apres", justify="right", color=OR, overflow="ellipsis").at(RIGHT + 212, 2, 96, 26), *[gain(i) for i in range(GAINS)],
                  *[image(color="#D9A45A59").at(i * 185 + 176, 150, 9, 2) for i in range(STEPS - 1)], *[station(i) for i in range(STEPS)],      # le fil passe d'une ville à l'autre
                  text("Section", name="Etape_Titre", overflow="ellipsis").at(0, 286, 546, 37), text("Corps", name="Etape_Texte", wrap=546, lines=4).at(0, 322, 546, 118),
                  text("Petit", name="Etape_Note", wrap=546, lines=2).at(0, 439, 546, 53).states(**SAID),
                  quiet("Forger_00").at(0, 492, 240, 52), text("Petit", name="Defaire_Note", wrap=290, lines=2).at(254, 492, 292, 54).states(**SAID),
                  panel(RIGHT - 20, 282, 346, 284), *[asked(i) for i in range(ASKS)], image("UI/Filet").at(RIGHT, 451, 308, 9), fact("Prix", 0).at(RIGHT, 460, 308, 30), button("Forger_01").at(RIGHT, 492, 308, 54),
                  text("Corps", name="Demande_Vide", wrap=300, justify="center").at(RIGHT + 4, 318, 300, 120).hidden()).at(X, Y, W, H).hidden()


# ---------------------------------------------------------------- Les procédés perdus

def note(i):
    n = f"Note_{i:02}"
    return canvas(n, *[image("Icones/or", name=f"{n}_{k}").at(k * 35, 0, 33, 33) for k in range(SLOTS)], text("Petit", name=f"{n}_Texte", overflow="ellipsis").at(146, 4, 166, 26)).at(RIGHT, 48 + i * 42, 312, 38).hidden()


def seeking():
    def slot(i):
        x = 51 + i * 116
        return [text("Petit", f"{i + 1}", name=f"Place_{i:02}_Rang", justify="center", color=OR).at(x, 276, 96, 24), tile("Place", i, 96).at(x, 300, 96, 96)]
    return canvas("PageProcedes", text("Titre", name="Procede_Nom", overflow="ellipsis").at(0, -8, 546, 46), text("Corps", name="Procede_Texte", wrap=546, lines=3).at(0, 38, 546, 86), text("Petit", name="Procede_Don", wrap=546, lines=2).at(0, 124, 546, 54),
                  canvas("Parmi").at(-4, 178, 554, 68), *[tile("Parmi", i, 60).at(3 + i * 68, 182, 60, 60) for i in range(AMONG)], centred("Corps", "Parmi_Nom", 0, 246, 546, 28),
                  *[w for i in range(SLOTS) for w in slot(i)], centred("Petit", "Essai_Note", 0, 400, 546, 54, 2), button("Chercher_00").at(0, 456, 266, 54), button("Chercher_01").at(280, 456, 266, 54),
                  text("Petit", name="Lecon_Note", wrap=546, lines=2, justify="center").at(0, 512, 546, 54).states(**SAID),
                  panel(RIGHT - 20, -10, 346, 576), text("Section", "Ton carnet").at(RIGHT, 8, 308, 36), *[note(i) for i in range(NOTES)], text("Corps", name="Notes_Vide", wrap=300, justify="center").at(RIGHT + 4, 190, 300, 150).hidden()).at(X, Y, W, H).hidden()


# ---------------------------------------------------------------- L'ouvrage terminé, par-dessus la page

def done():
    w, h = 560, 520
    card = canvas("Fini_Carte", image(color="#04121B").at(4, 4, w - 8, h - 8), panel(0, 0, w, h, 1), image("UI/Halo", opacity=.5, tint="#FFE7A8").at(w / 2 - 150, 2, 300, 300), image("UI/Alveole").at(w / 2 - 80, 62, 160, 160),
                  image("Icones/or", name="Fini_Icone").at(w / 2 - 62, 80, 124, 124), centred("Petit", "Fini_Sous", 40, 18, w - 80, 26, color=OR), centred("Banniere", "Fini_Rang", 20, 226, w - 40, 50), centred("Ligne", "Fini_Nom", 30, 278, w - 60, 30),
                  centred("Corps", "Fini_Texte", 50, 310, w - 100, 58, 2), centred("Petit", "Fini_Rend", 40, 364, w - 80, 54, 2), centred("Corps", "Fini_Mot", 30, 419, w - 60, 28).states(Premier=dict(color="#FFE7A8"), Conseil=dict(color=IVOIRE)),
                  button("Suite_00", "Continuer").at(52, 452, 220, 50), button("Suite_01", "Recommencer").at(288, 452, 220, 50)).at(190, 24, w, h).enter(0, 420, 0, 16, .96).hit()
    return canvas("Fini", image(color="#04121B00", name="Fini_Voile").at(0, 0, 940, 590).hit(), card).at(X - 12, Y - 16, 940, 590, z=20).hidden()


def build():
    body = [*left(), *tabs("Onglet", TABS, X, 146, 226), purse(1372, 113), making(), working(), tempering(), seeking(), done(),
            text("Section", name="Page_Vide", wrap=500, justify="center").at(X + 208, Y + 200, 500, 130).hidden()]
    return frame("Atelier", "Atelier", "UI/ICO_Enclume", body, {"Ligne": ROWS, "Onglet": TABS, "Metier": TRADES, "Matiere": NEEDS, "Humeur": MOODS, "Rang": GRADES, "Reste": HOLDS, "Geste": ACTS, "Etape": STEPS, "Demande": ASKS,
                                                              "Parmi": AMONG, "Place": SLOTS, "Note": NOTES, "Gain": GAINS})
