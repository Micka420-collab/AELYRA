"""Inventaire : ce que l'on porte à gauche, le sac au milieu, la fiche de l'objet choisi à droite."""
from ..fiche import bar, canvas, column, image, overlay, row, size, text
from ..pieces import button, detail, fact, frame, grid, panel, purse, rail, search, tabs, tile

COLS, ROWS, TABS, STATS = 8, 7, 7, 4
LEFT, GRID_X, RIGHT, TOP, SIDE, GAP = 124, 428, 1072, 214, 68, 8
GRID_H = ROWS * (SIDE + GAP) - GAP


def small_button(name, x, y, w, h, style="Corps"):
    return button(name, style=style).at(x, y, w, h)


def worn():
    """Quatre emplacements autour du blason de la voie, avec leur nom dessous."""
    places = ((LEFT, 284), (LEFT + 196, 284), (LEFT, 396), (LEFT + 196, 396))
    out = [image("UI/EmblemeVoie").at(LEFT + 96, 330, 88, 88)]
    for i, (x, y) in enumerate(places):
        out += [tile("Tenue", i, 84).at(x, y, 84, 84), text("Vignette", name=f"Place_{i:02}", justify="center").at(x - 10, y + 85, 104, 20)]
    return out


def left():
    w = 280
    return [
        text("Section", name="Heros_Nom", shadow=True).at(LEFT, 210, w, 30),
        text("Petit", name="Heros_Ligne", wrap=w).at(LEFT, 240, w, 42),
        *worn(),
        image("UI/Filet").at(LEFT, 508, w, 9),
        column(None, *[fact("Stat", i) for i in range(STATS)]).at(LEFT, 524, w, 104),
        canvas("Usure",
               text("Petit", "Équipement").at(0, 0, 90, 22), text("Petit", name="Usure_Texte", justify="right").at(140, 0, 140, 22),
               image("UI/Jauge").at(0, 23, w, 14), bar("Usure_Barre", "UI/JaugePleine", w - 8, 8).at(4, 26, w - 8, 8),
               small_button("Reparer_00", 22, 42, w - 44, 40)).at(LEFT, 634, w, 84),
        canvas("Repas", size(44, 44, overlay(None, image("UI/Alveole").align("fill", "fill"), image("Icones/quay_stew", name="Repas_Icone").align("fill", "fill").pad(5, 5, 5, 5))).at(0, 0, 44, 44),
               text("Corps", name="Repas_Nom", overflow="ellipsis").at(54, 0, 226, 24), text("Petit", name="Repas_Reste").at(54, 22, 226, 22)).at(LEFT, 724, w, 46).hidden(),
        text("Petit", "Aucun repas actif", name="Repas_Vide").at(LEFT, 736, w, 22),
    ]


def middle():
    return [
        *grid("Case", COLS, ROWS, GRID_X, TOP, SIDE, GAP),
        *rail("Rail", GRID_X + COLS * (SIDE + GAP) + 2, TOP, GRID_H),
        text("Corps", name="Sac_Vide", wrap=380, justify="center").at(GRID_X + 114, TOP + 210, 380, 80).hidden(),
    ]


def right():
    w = 340
    return [
        panel(RIGHT - 12, TOP - 14, w + 24, 494),
        detail("Fiche", w - 16).at(RIGHT + 8, TOP + 8, w - 16, 450),
        text("Corps", name="Fiche_Vide", wrap=260, justify="center").at(RIGHT + 40, TOP + 190, 260, 80).hidden(),
        button("Action_00").at(RIGHT + 10, 700, w - 20, 56),
    ]


def build():
    body = [
        *tabs("Onglet", TABS, LEFT, 146, 128),
        *search("Recherche", "Chercher…", 1056, 152, 206), small_button("Trier", 1272, 149, 140, 40),
        purse(1372, 113),
        *left(), *middle(), *right(),
    ]
    return frame("Inventaire", "Inventaire", "UI/ICO_SacOrne", body, {"Case": COLS * ROWS, "Tenue": 4, "Onglet": TABS, "StatLigne": STATS})
