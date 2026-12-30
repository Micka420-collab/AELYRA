"""Domaines : les villes à gauche, leurs terrains au milieu, la fiche du lieu choisi à droite.

À 130 %, une ligne de Titre fait 47 points de haut, Section 38, Ligne 31, Corps 30, Petit 27 et Vignette 25 : les hauteurs viennent de là.
"""
from ..fiche import IVOIRE, JADE, OR, canvas, column, image, overlay, row, size, text
from ..pieces import button, frame, panel, purse, rail, search, tabs

TOWNS, ROWS, LOTS, ACCESS, PEOPLE, LINES, LIMITS, SPECIALTIES = 7, 9, 4, 4, 4, 5, 6, 3
LEFT, LEFT_W, MID, MID_W, RIGHT, RIGHT_W, TOP = 124, 368, 518, 408, 1004, 392, 146
CITY_Y, PLACE_Y, PAGE = 432, 160, 131                          # haut de la fiche de ville, de la fiche du lieu, et de ses pages dans celle-ci
TOWN_H, ROW_H, LINE_H, LOT_H, PERSON_H = 38, 50, 28, 48, 37
# Une teinte par ville, pour son nom seulement : jade du port, bleu des horaires, braise, mauve de veille, paille, herbe.
TINTS = {"city_orea": "#8FE3D0", "city_ostrelle": "#A9CBF5", "city_cindre": "#FFB38A", "city_vesperine": "#D3C1EE", "city_aumelin": "#F2D58E", "flank_pastures": "#BCE09A", "Autre": OR}


def choices(prefix, count, x, y, w, h):
    """Fonds des lignes : rien, survolée, choisie, choisie pendant que la main est ailleurs. Posés avant les lignes : leur lueur ne couvre aucun texte."""
    return [image("UI/Choix", name=f"{prefix}_{i:02}_Fond").at(x, y + i * h, w, h + 2).states(
                Vide=dict(opacity=0), Survol=dict(image="UI/ChoixSurvol", opacity=1), Choisi=dict(image="UI/Choix", opacity=1), ChoisiLoin=dict(image="UI/Choix", opacity=0.6))
            for i in range(count)]


def glow(name, x, y, w, h):
    """Lueur derrière un onglet : la sélection du clavier est ici, que l'onglet soit déjà ouvert ou non."""
    return image("UI/Choix", name=f"{name}_Lueur").at(x - 7, y - 6, w + 14, h + 12).hidden()


def line(name, i, w):
    """Une ligne « nom, valeur », écrite par draw_fact, de même hauteur à toutes les tailles de texte."""
    n = f"{name}Ligne_{i:02}"
    return size(w, LINE_H, row(None, text("Petit", name=f"{n}_Nom").grow().align("left", "center"),
                               text("Corps", name=f"{n}_Valeur").align("right", "center").states(Egal=dict(color=IVOIRE), Plus=dict(color="#8FE0A8"), Moins=dict(color="#FF9C8A"))), name=n)


def town(i):
    n = f"Ville_{i:02}"
    return canvas(n,
                  row(None, image("UI/ICO_Foyer", name=f"{n}_Icone", w=30, h=30).align("center", "center").pad(10, 0, 12, 0),
                      text("Ligne", name=f"{n}_Nom", overflow="ellipsis", shadow=True).grow().align("fill", "center"),
                      image("UI/ICO_Rose", name=f"{n}_Ici", w=22, h=22).align("center", "center").pad(8, 0, 0, 0).hidden(),
                      size(82, 27, text("Petit", name=f"{n}_Compte", justify="right").align("fill", "center")).align("right", "center").pad(0, 0, 12, 0)).at(0, 0, LEFT_W, TOWN_H - 2)
                  ).at(LEFT, TOP + i * TOWN_H, LEFT_W, TOWN_H - 2).hit().hidden()


def specialty(i, w=108):
    n = f"Specialite_{i:02}"
    return size(w, 96, canvas(None, image("UI/Alveole").at(w / 2 - 22, 0, 44, 44), image("Icones/or", name=f"{n}_Icone").at(w / 2 - 17, 5, 34, 34),
                              text("Vignette", name=f"{n}_Nom", wrap=w, justify="center").at(0, 46, w, 50)), name=n).pad(2, 0, 2, 0)


def left():
    w = LEFT_W - 32
    return [
        *choices("Ville", TOWNS, LEFT - 10, TOP - 2, LEFT_W + 20, TOWN_H), *[town(i) for i in range(TOWNS)],
        panel(LEFT - 4, CITY_Y - 14, LEFT_W + 8, 336),
        canvas("Cite",
               image("Cartes/orea_quay", name="Cite_Carte").at(8, 6, 76, 82), image("UI/CadreCarte").at(2, 0, 88, 94),
               overlay(None, column(None, text("Titre", name="Cite_Nom", shadow=True, overflow="ellipsis").states(**{k: dict(color=c) for k, c in TINTS.items()}),
                                    text("Petit", name="Cite_Etat", wrap=w - 102)).align("fill", "center")).at(102, -4, w - 102, 100),
               overlay(None, text("Corps", name="Cite_Trait", wrap=w).align("left", "center")).at(0, 97, w, 90),
               text("Petit", name="Cite_Marche").at(0, 186, w, 27),
               overlay(None, row(None, *[specialty(i) for i in range(SPECIALTIES)]).align("center", "top")).at(0, 215, w, 96)).at(LEFT + 16, CITY_Y, w, 312),
    ]


def plot(i):
    n = f"Terrain_{i:02}"
    return canvas(n,
                  image("UI/Alveole").at(3, 3, 44, 44), image("UI/ICO_Maison", name=f"{n}_Icone").at(9, 9, 32, 32),
                  image("UI/ICO_Cadenas", name=f"{n}_Marque").at(33, 31, 18, 18).hidden(),
                  row(None, text("Ligne", name=f"{n}_Nom", overflow="ellipsis").grow().align("fill", "center"),
                      text("Ligne", name=f"{n}_Prix").align("right", "center").pad(10, 0, 0, 0).states(Libre=dict(color=OR), Mien=dict(color=JADE), Guilde=dict(color="#A9CBF5"))).at(58, 0, 342, 30),
                  row(None, text("Petit", name=f"{n}_Genre", overflow="ellipsis").grow().align("fill", "center"),
                      text("Petit", name=f"{n}_Etat").align("right", "center").pad(10, 0, 0, 0)).at(58, 25, 342, 26)).at(MID, TOP + 38 + i * ROW_H, MID_W, ROW_H - 2).hit().hidden()


def middle():
    y, h, foot = TOP + 38, ROWS * ROW_H, 640
    ours, theirs = 158, 222                                    # « Quartier général » demande plus de place que « Maisons »
    purses = [("Toi", None, "Limite_Or", MID, ours, 34), ("", "Limite_Guilde", "Limite_Tresor", MID + MID_W - theirs, theirs, 86)]
    return [
        text("Section", name="Liste_Titre", shadow=True).at(MID, TOP - 6, 180, 38), text("Petit", name="Liste_Note", justify="right").at(MID + 170, TOP + 3, MID_W - 170, 27),
        canvas("Terrain").at(MID - 8, y - 4, MID_W + 16, h + 8).hit(),
        *choices("Terrain", ROWS, MID - 10, y - 1, MID_W + 20, ROW_H), *[plot(i) for i in range(ROWS)],
        *rail("Rail", MID + MID_W + 4, y, h - 2),
        text("Corps", name="Liste_Vide", wrap=320, justify="center").at(MID + 44, y + 150, 320, 150).hidden(),
        image("UI/Filet").at(MID, foot - 6, MID_W, 9),
        *[part for label, name, gold, x, w, skip in purses
          for part in (text("Petit", label, name=name, color=OR).at(x, foot, skip, 27), text("Petit", name=gold, color=OR, justify="right").at(x + skip, foot, w - skip, 27))],
        column(None, *[line("Limite", i, ours) for i in range(3)]).at(MID, foot + 25, ours),
        column(None, *[line("Limite", i, theirs) for i in range(3, LIMITS)]).at(MID + MID_W - theirs, foot + 25, theirs),
    ]


def lot(i, y):
    n, buy = f"Piece_{i:02}", button(f"Piece_{i:02}_Bouton", style="Corps").align("right", "center").pad(4, 0, 0, 0).hidden()
    buy.update(w=132, h=40)                                    # le prix seul : « Mezzanine à deux échelles » tient à côté à 130 %
    return canvas(n,
                  row(None, overlay(None, text("Corps", name=f"{n}_Nom", overflow="ellipsis").align("fill", "top"), text("Petit", name=f"{n}_Detail", overflow="ellipsis").align("fill", "top").pad(0, 23, 0, 0)).grow(),
                      text("Corps", name=f"{n}_Prix").align("right", "center").pad(12, 0, 0, 0).hidden(), buy).at(8, -1, RIGHT_W - 12, 50)).at(0, y, RIGHT_W, LOT_H - 2).hit().hidden()


def access(i, w):
    """Un des quatre choix, écrit par draw_tab : l'icône au-dessus du mot, pour que les quatre tiennent à toutes les tailles."""
    n, x = f"Acces_{i:02}", i * (w + 4)
    return [glow(n, x, 4, w, 58),
            overlay(n, image("UI/Onglet", name=f"{n}_Fond").align("fill", "fill").states(
                        Normal=dict(image="UI/Onglet", opacity=0.85), Vif=dict(image="UI/Onglet", opacity=1), Choisi=dict(image="UI/OngletActif", opacity=1)),
                    image("UI/ICO_Cadenas", name=f"{n}_Icone", w=26, h=26).align("center", "top").pad(0, 5, 0, 0),
                    text("Ligne", name=f"{n}_Nom", shadow=True).align("center", "bottom").pad(0, 0, 0, 2)).at(x, 4, w, 58).hit()]


def person(i, y):
    n = f"Ami_{i:02}"
    return canvas(n,
                  row(None, image("UI/ICO_Cercle", name=f"{n}_Icone", w=22, h=22).align("center", "center").pad(6, 0, 12, 0),
                      text("Corps", name=f"{n}_Nom", overflow="ellipsis").grow().align("fill", "center").states(Ami=dict(color=IVOIRE), Vif=dict(color=IVOIRE), Autre=dict(color="#B9C6C8")),
                      text("Petit", name=f"{n}_Geste").align("right", "center").pad(12, 0, 0, 0).states(Normal=dict(color="#B9C6C8"), Vif=dict(color=OR))).at(0, 0, RIGHT_W - 32, PERSON_H - 2)
                  ).at(0, y + i * PERSON_H, RIGHT_W - 24, PERSON_H - 2).hit().hidden()


def right():
    w, half, quarter, people = RIGHT_W, (RIGHT_W - 4) // 2, (RIGHT_W - 12) // 4, 200
    place = canvas(
        "PageLieu",
        column(None, *[line("Lieu", i, w) for i in range(LINES)],
               size(w, 39 + LOTS * LOT_H, canvas(None, text("Section", name="Pieces_Titre").at(0, 2, 200, 36), image("UI/Filet").at(204, 16, w - 204, 9),
                                                         *choices("Piece", LOTS, -8, 38, w + 16, LOT_H), *[lot(i, 39 + i * LOT_H) for i in range(LOTS)]))
               ).at(0, 0, w)).at(RIGHT, PLACE_Y + PAGE, w, 394)
    visits = canvas(
        "PageVisites",
        *[part for i in range(ACCESS) for part in access(i, quarter)],
        text("Corps", name="Acces_Texte", wrap=w).at(0, 68, w, 58),
        text("Section", "Liste d’amis").at(0, 124, 220, 36), text("Petit", name="Amis_Compte", justify="right").at(w - 160, 131, 160, 27),
        *search("Nom", "Écrire un nom…", 0, 160, w),
        canvas("Ami").at(0, people - 3, w, PEOPLE * PERSON_H + 4).hit(),
        *choices("Ami", PEOPLE, -8, people - 2, w - 8, PERSON_H), *[person(i, people) for i in range(PEOPLE)],
        *rail("RailAmis", w - 13, people, PEOPLE * PERSON_H - 2),
        text("Corps", name="Amis_Vide", wrap=300, justify="center").at(46, people + 28, 300, 92).hidden()).at(RIGHT, PLACE_Y + PAGE, w, 394).hidden()
    return [
        panel(976, 150, 448, 604),
        canvas("Lieu",
               image("UI/Alveole").at(0, 9, 64, 64), image("UI/ICO_Maison", name="Lieu_Icone").at(10, 19, 44, 44),
               overlay(None, column(None, text("Section", name="Lieu_Nom", overflow="ellipsis"), text("Petit", name="Lieu_Genre", wrap=w - 76)).align("fill", "center")).at(76, -4, w - 76, 90),
               text("Corps", name="Lieu_Phrase", wrap=w).at(0, 94, w, 32),
               *[glow(f"Volet_{i:02}", i * (half + 4), 84, half, 40) for i in range(2)], *tabs("Volet", 2, 0, 84, half, 40),
               overlay(None, text("Petit", name="Lieu_Alerte", wrap=w, justify="center", color="#FFB39E").align("center", "bottom").hidden()).at(0, 473, w, 54),
               button("Achat_00").at(0, 530, w, 52).hidden(),
               button("Action_00").at(0, 530, 244, 52).hidden(), button("Action_01", style="Corps").at(254, 534, w - 254, 44).hidden()).at(RIGHT, PLACE_Y, w, 586).hidden(),
        place, visits,
        text("Corps", name="Lieu_Vide", wrap=260, justify="center").at(RIGHT + (w - 260) // 2, TOP + 260, 260, 90).hidden(),
    ]


def build():
    body = [purse(1372, 113), *left(), *middle(), *right()]
    return frame("Domaines", "Domaines", "UI/ICO_Maison", body,
                 {"Ville": TOWNS, "Terrain": ROWS, "Piece": LOTS, "Acces": ACCESS, "Ami": PEOPLE, "LieuLigne": LINES, "LimiteLigne": LIMITS, "Specialite": SPECIALTIES})
