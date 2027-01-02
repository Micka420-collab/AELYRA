"""Inventaire : ce que l'on porte à gauche, le sac au milieu, la fiche de l'objet choisi à droite."""
from ..fiche import OR, bar, canvas, column, image, overlay, row, size, text
from ..pieces import button, detail, fact, frame, grid, panel, purse, rail, search, tabs, tile

COLS, ROWS, TABS, STATS = 8, 7, 7, 4
LEFT, GRID_X, RIGHT, TOP, SIDE, GAP = 124, 440, 1072, 204, 65, 8
GRID_W, GRID_H = COLS * (SIDE + GAP) - GAP, ROWS * (SIDE + GAP) - GAP
WIDE = 280                      # colonne de gauche


def worn():
    """Quatre emplacements autour du blason de la voie, avec leur nom dessous."""
    side = 70
    out = [image("UI/EmblemeVoie").at((WIDE - 84) / 2, 42, 84, 84)]
    for i, (x, y) in enumerate(((12, 0), (WIDE - side - 12, 0), (12, 98), (WIDE - side - 12, 98))):
        out += [tile("Tenue", i, side).at(x, y, side, side), text("Vignette", name=f"Place_{i:02}", justify="center").at(x - 17, y + side, 104, 25)]
    return size(WIDE, 193, canvas(None, *out))


def left():
    """Une colonne : ce qui reste de hauteur se partage entre les blocs, et le texte peut grandir sans rien recouvrir."""
    w = WIDE
    blocks = [
        column(None, row(None, text("Section", name="Heros_Nom", shadow=True, overflow="ellipsis").grow().align("fill", "bottom"),
                         text("Corps", name="Heros_Niveau", color=OR).align("right", "bottom").pad(10, 0, 0, 2)),
               text("Petit", name="Heros_Ligne", wrap=w)),
        worn(),
        image("UI/Filet", h=9),
        column(None, *[fact("Stat", i) for i in range(STATS)]),
        size(w, 82, canvas("Usure",
                           text("Petit", "Équipement").at(0, -2, 130, 27), text("Petit", name="Usure_Texte", justify="right").at(140, -2, 140, 27),
                           image("UI/Jauge").at(0, 24, w, 14), bar("Usure_Barre", "UI/JaugePleine", w - 8, 8).at(4, 27, w - 8, 8),
                           button("Reparer_00", style="Corps").at(22, 43, w - 44, 38))),
        size(w, 52, overlay(None,
                            canvas("Repas", overlay(None, image("UI/Alveole").align("fill", "fill"), image("Icones/quay_stew", name="Repas_Icone").align("fill", "fill").pad(6, 6, 6, 6)).at(0, 1, 50, 50),
                                   text("Corps", name="Repas_Nom", overflow="ellipsis").at(62, -2, 218, 30), text("Petit", name="Repas_Reste").at(62, 24, 218, 27)).hidden(),
                            text("Petit", "Aucun repas actif", name="Repas_Vide").align("left", "center"))),
    ]
    spaced = [blocks[0]]
    for block in blocks[1:]:
        spaced += [canvas(None).grow(), block]
    return [column(None, *spaced).at(LEFT, 200, w, 580)]


def middle():
    """Le sac, puis de quoi y chercher et le ranger, au même endroit que dans le journal."""
    foot = TOP + GRID_H + 12
    return [
        *grid("Case", COLS, ROWS, GRID_X, TOP, SIDE, GAP),
        *rail("Rail", GRID_X + GRID_W + 10, TOP, GRID_H),
        text("Corps", name="Sac_Vide", wrap=380, justify="center").at(GRID_X + (GRID_W - 380) / 2, TOP + 200, 380, 80).hidden(),
        *search("Recherche", "Chercher un objet", GRID_X, foot, 300), button("Trier", style="Corps").at(GRID_X + GRID_W - 160, foot - 2, 160, 38),
    ]


def right():
    w = 340
    return [
        panel(RIGHT - 12, 200, w + 24, 494),
        detail("Fiche", w - 16).at(RIGHT + 8, 222, w - 16, 450),
        text("Corps", name="Fiche_Vide", wrap=260, justify="center").at(RIGHT + 40, 404, 260, 80).hidden(),
        button("Action_00").at(RIGHT + 10, 700, w - 20, 56),
    ]


def build():
    body = [
        *tabs("Onglet", TABS, LEFT, 146, 181),
        purse(1372, 113),
        *left(), *middle(), *right(),
    ]
    return frame("Inventaire", "Inventaire", "UI/ICO_SacOrne", body, {"Case": COLS * ROWS, "Tenue": 4, "Onglet": TABS, "StatLigne": STATS})
