"""Ma demeure : le monde reste visible. Salles en haut, outils à gauche, pièce choisie à droite, catalogue en bas."""
from ..fiche import BRUME, JADE, OR, canvas, column, hints, image, overlay, row, screen, size, text
from ..pieces import button, dialog, panel, search, tabs, tile

CASES, TABS, ROOMS, TOOLS, ACTS = 10, 5, 4, 6, 3
LEFT, LEFT_W = 24, 196                  # colonne des outils
RIGHT, TOP, RIGHT_W = 1220, 192, 300    # panneau de la pièce choisie
BAR, SIDE, STEP, FIRST = 598, 88, 130, 118
ALERTE = "#FF9A84"


def line(name, label="", icon=None):
    """Ligne d'action du panneau et des outils : écrite par draw_button, sans la masse d'un bouton de jade."""
    inside = [image(icon, name=f"{name}_Icone", w=26, h=26).align("center", "center").pad(0, 0, 12, 0)] if icon else []
    return overlay(name,
                   image("UI/ChoixSurvol", name=f"{name}_Fond").align("fill", "fill").states(
                       Normal=dict(image="UI/ChoixSurvol", opacity=0.55), Vif=dict(image="UI/Choix", opacity=1), Eteint=dict(image="UI/ChoixSurvol", opacity=0.22),
                       EteintVif=dict(image="UI/Choix", opacity=0.55)),
                   row(None, *inside, text("Corps", label, name=f"{name}_Texte", shadow=True).align("left", "center").pad(0, 0, 0, 2).states(Normal=dict(opacity=1), Eteint=dict(opacity=0.45)))
                   .align("left", "center").pad(18, 0, 10, 0)).hit()


def rooms():
    """Une salle par onglet, avec son compteur. La rangée se recentre selon leur nombre."""
    chips = []
    for i in range(ROOMS):
        n = f"Salle_{i:02}"
        chips.append(overlay(
            n, image("UI/Onglet", name=f"{n}_Fond").align("fill", "fill").states(
                Normal=dict(image="UI/Onglet", opacity=0.82), Vif=dict(image="UI/Onglet", opacity=1), Choisi=dict(image="UI/OngletActif", opacity=1)),
            row(None, image("UI/ICO_Cadenas", name=f"{n}_Cadenas", w=22, h=22).align("center", "center").pad(0, 0, 8, 0).hidden(),
                column(None, text("Corps", name=f"{n}_Nom", justify="center", shadow=True).align("center", "center"),
                       text("Vignette", name=f"{n}_Compte", justify="center", shadow=True).align("center", "center").pad(0, -3, 0, 0)).align("center", "center"))
            .align("center", "center").pad(40, 5, 40, 9)).pad(5, 0, 5, 0).hit().hidden())
    return row("Salles", *chips)._slot({"x": 768, "y": 182, "pivot": [0.5, 0.5]})


def left():
    return [
        overlay("Fermer", image("UI/PanneauFin", opacity=0.85).align("fill", "fill"), row(None, size(40, 40, overlay(None, image("UI/Touche").align("fill", "fill"), text("Croix", "×").align("center", "center").pad(0, 0, 0, 5))),
                              text("Corps", "Quitter", shadow=True).align("left", "center").pad(10, 0, 0, 2)).align("center", "center").pad(0, 0, 4, 0)).at(LEFT, 104, 132, 46).hit(),
        image("UI/PanneauFin", opacity=0.92).at(LEFT, 290, LEFT_W, 306),
        *search("Recherche", "Chercher…", LEFT + 12, 304, LEFT_W - 24),
        *[line(f"Outil_{i:02}").at(LEFT + 10, 346 + 40 * i, LEFT_W - 20, 36) for i in range(TOOLS)],
    ]


def right():
    x, w = RIGHT + 20, RIGHT_W - 40
    return [
        panel(RIGHT, TOP, RIGHT_W, 410, 0.96),
        canvas("Fiche",
               image("UI/ICO_Fauteuil", name="Fiche_Genre").at(0, 11, 34, 34),
               overlay(None, text("Section", name="Fiche_Nom", wrap=w - 46, lines=2).align("left", "center")).at(46, 0, w - 46, 58),
               image("UI/PanneauFin").at(-6, 58, w + 12, 124),
               image("Icones/or", name="Fiche_Image").at(w / 2 - 56, 64, 112, 112),
               text("Petit", name="Fiche_Mesure", overflow="ellipsis").at(2, 182, w - 4, 21),
               text("Petit", name="Fiche_Etat", overflow="ellipsis").at(2, 202, w - 4, 21).states(Calme=dict(color=BRUME), Alerte=dict(color=ALERTE)))
        .at(x, TOP + 16, w, 224),
        text("Corps", name="Fiche_Vide", wrap=w - 20, justify="center").at(x + 10, TOP + 120, w - 20, 120).hidden(),
        *[line(f"Geste_{i:02}", icon="UI/ICO_Main").at(x - 4, TOP + 244 + 36 * i, w + 8, 34) for i in range(ACTS)],
        button("Valider_00", "Valider", "UI/ICO_Coche").at(x - 6, TOP + 354, w + 12, 46),
    ]


def arrow(name, src, x):
    return overlay(name, image(src, name=f"{name}_Fond", w=33, h=36).align("center", "center").states(
        Normal=dict(opacity=0.85), Vif=dict(opacity=1), Eteint=dict(opacity=0.3))).at(x, BAR + 66, 44, SIDE).hit()


def bottom():
    out = [image("UI/BarreBasse").at(31, BAR, 1474, 224), *tabs("Onglet", TABS, 206, BAR + 15, 220, 46, 6),
           canvas("Case").at(FIRST - 8, BAR + 63, STEP * CASES + 8, 144).hit()]
    for i in range(CASES):
        x = FIRST + STEP * i
        out += [tile("Case", i, SIDE).at(x + (STEP - SIDE) / 2, BAR + 66, SIDE, SIDE),
                text("Vignette", name=f"Legende_{i:02}", justify="center", wrap=STEP - 6, lines=2, shadow=True).at(x + 3, BAR + 157, STEP - 6, 50)]     # deux lignes entières, même au plus grand texte
    return out + [
        arrow("Avant", "UI/Fleche_G", 82), arrow("Apres", "UI/Fleche_D", 1410),
        text("Vignette", name="Planche", justify="center").at(1394, BAR + 140, 76, 20),
        text("Corps", name="Case_Vide", wrap=620, justify="center").at(458, BAR + 108, 620, 50).hidden(),
    ]


def state():
    """Ce qui gêne le meuble en main, ou ce qui reste à valider : une icône, une phrase, une couleur."""
    return overlay("Etat", image("UI/Champ").align("fill", "fill"),
                   row(None, image("UI/ICO_Coche", name="Etat_Icone", w=24, h=24).align("center", "center").pad(0, 0, 10, 0),
                       text("Corps", name="Etat_Texte", shadow=True).align("center", "center").pad(0, 0, 0, 2).states(
                           Libre=dict(color=JADE), Attente=dict(color=OR), Refus=dict(color=ALERTE)))
                   .align("center", "center").pad(26, 7, 26, 7)).hidden()._slot({"x": 720, "y": 572, "pivot": [0.5, 0.5]})


def answer():
    """L'avis commun, sur un fond : ici le monde est derrière."""
    return overlay("Avis_Bloc", image("UI/Champ", name="Avis_Fond").align("fill", "fill").hidden(),
                   text("Corps", name="Avis", wrap=660, justify="center", shadow=True, color="#FFD9A8").align("center", "center").pad(28, 9, 28, 11).hidden())._slot({"x": 720, "y": 572, "pivot": [0.5, 0.5]})


def build():
    model = canvas(
        "Maquette",
        canvas("Monde").at(-2000, -2000, 5536, 4864).hit(),
        image("UI/FenetreTitre").at(520, 66, 496, 78), image("UI/ICO_Maison").at(615, 83, 40, 40),
        text("Banniere", "Ma demeure", shadow=True)._slot({"x": 792, "y": 103, "pivot": [0.5, 0.5]}),
        rooms(), *left(), *right(), *bottom(), state(), answer(), hints(y=842), dialog())
    return screen("Demeure", model, {"Monde": dict(image="UI/Voile", opacity=0.2)},          # un souffle de voile : la salle reste claire
                  {"Case": CASES, "Onglet": TABS, "Salle": ROOMS, "Outil": TOOLS, "Geste": ACTS, "Aide": 6})
