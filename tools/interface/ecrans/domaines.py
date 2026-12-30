"""Domaines : les villes à gauche, leurs terrains au milieu, la fiche du lieu choisi à droite."""
from ..fiche import IVOIRE, JADE, OR, canvas, column, image, text
from ..pieces import button, fact, frame, panel, purse, rail, search, tabs

TOWNS, ROWS, LOTS, ACCESS, PEOPLE, LINES, LIMITS, SPECIALTIES = 7, 9, 4, 4, 4, 5, 6, 3
LEFT, LEFT_W, MID, MID_W, RIGHT, RIGHT_W, TOP, PAGE_Y = 124, 368, 518, 408, 992, 416, 146, 300
TOWN_H, ROW_H, LOT_H, PERSON_H = 40, 50, 45, 40
# Une teinte par ville, pour son nom seulement : jade du port, bleu des horaires, braise, mauve de veille, paille, herbe.
TINTS = {"city_orea": "#8FE3D0", "city_ostrelle": "#A9CBF5", "city_cindre": "#FFB38A", "city_vesperine": "#D3C1EE", "city_aumelin": "#F2D58E", "flank_pastures": "#BCE09A", "Autre": OR}


def choice(name, x, y, w, h):
    """Fond d'une ligne : rien, survolée, choisie, choisie pendant que la main est ailleurs."""
    return image("UI/Choix", name=f"{name}_Fond").at(x, y, w, h).states(
        Vide=dict(opacity=0), Survol=dict(image="UI/ChoixSurvol", opacity=1), Choisi=dict(image="UI/Choix", opacity=1), ChoisiLoin=dict(image="UI/Choix", opacity=0.6))


def town(i):
    n = f"Ville_{i:02}"
    return canvas(n, choice(n, -10, -4, LEFT_W + 20, TOWN_H + 6),
                  image("UI/ICO_Foyer", name=f"{n}_Icone").at(10, 5, 30, 30),
                  text("Ligne", name=f"{n}_Nom", overflow="ellipsis", shadow=True).at(52, 7, 190, 26),
                  image("UI/ICO_Rose", name=f"{n}_Ici").at(252, 9, 22, 22).hidden(),
                  text("Petit", name=f"{n}_Compte", justify="right").at(280, 10, 76, 22)).at(LEFT, TOP + i * TOWN_H, LEFT_W, TOWN_H - 2).hit().hidden()


def specialty(i, w=108):
    n = f"Specialite_{i:02}"
    return canvas(n, image("UI/Alveole").at(w / 2 - 23, 0, 46, 46), image("Icones/or", name=f"{n}_Icone").at(w / 2 - 18, 5, 36, 36),
                  text("Vignette", name=f"{n}_Nom", wrap=w, justify="center").at(0, 48, w, 36)).at(i * (w + 6), 210, w, 84)


def left():
    y, w = 440, LEFT_W - 32
    return [
        *[town(i) for i in range(TOWNS)],
        panel(LEFT - 4, y - 8, LEFT_W + 8, 322),
        canvas("Cite",
               image("Cartes/orea_quay", name="Cite_Carte").at(4, 4, 104, 112), image("UI/CadreCarte").at(-2, -2, 116, 124),
               text("Titre", name="Cite_Nom", shadow=True, overflow="ellipsis").at(126, 0, w - 126, 40).states(**{k: dict(color=c) for k, c in TINTS.items()}),
               text("Petit", name="Cite_Etat", wrap=w - 126).at(126, 42, w - 126, 60),
               text("Corps", name="Cite_Trait", wrap=w).at(0, 128, w, 48),
               text("Petit", name="Cite_Marche").at(0, 186, w, 22),
               *[specialty(i) for i in range(SPECIALTIES)]).at(LEFT + 16, y + 6, w, 310),
    ]


def plot(i):
    n = f"Terrain_{i:02}"
    return canvas(n, choice(n, -10, -4, MID_W + 20, ROW_H + 6),
                  image("UI/Alveole").at(3, 3, 44, 44), image("UI/ICO_Maison", name=f"{n}_Icone").at(9, 9, 32, 32),
                  image("UI/ICO_Cadenas", name=f"{n}_Marque").at(33, 31, 18, 18).hidden(),
                  text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(58, 2, 236, 25), text("Petit", name=f"{n}_Genre", overflow="ellipsis").at(58, 26, 262, 21),
                  text("Ligne", name=f"{n}_Prix", justify="right").at(296, 2, 104, 25).states(Libre=dict(color=OR), Mien=dict(color=JADE), Guilde=dict(color="#A9CBF5")),
                  text("Petit", name=f"{n}_Etat", justify="right").at(322, 26, 78, 21)).at(MID, TOP + 38 + i * ROW_H, MID_W, ROW_H - 2).hit().hidden()


def middle():
    y, h, foot = TOP + 38, ROWS * ROW_H, 646
    half = (MID_W - 28) // 2
    return [
        text("Section", name="Liste_Titre", shadow=True).at(MID, TOP - 2, 180, 30), text("Petit", name="Liste_Note", justify="right").at(MID + 170, TOP + 5, MID_W - 170, 22),
        canvas("Terrain").at(MID - 8, y - 4, MID_W + 16, h + 8).hit(),
        *[plot(i) for i in range(ROWS)],
        *rail("Rail", MID + MID_W + 4, y, h - 2),
        text("Corps", name="Liste_Vide", wrap=320, justify="center").at(MID + 44, y + 150, 320, 130).hidden(),
        image("UI/Filet").at(MID, foot - 7, MID_W, 9),
        text("Petit", "Toi", color=OR).at(MID, foot + 6, 80, 22), text("Petit", name="Limite_Or", color=OR, justify="right").at(MID + 80, foot + 6, half - 80, 22),
        text("Petit", name="Limite_Guilde", color=OR).at(MID + half + 28, foot + 6, 90, 22), text("Petit", name="Limite_Tresor", color=OR, justify="right").at(MID + half + 118, foot + 6, half - 90, 22),
        column(None, *[fact("Limite", i) for i in range(3)]).at(MID, foot + 28, half, 78),
        column(None, *[fact("Limite", i) for i in range(3, LIMITS)]).at(MID + half + 28, foot + 28, half, 78),
    ]


def lot(i):
    n = f"Piece_{i:02}"
    return canvas(n, choice(n, -8, -4, RIGHT_W + 16, LOT_H + 6),
                  text("Corps", name=f"{n}_Nom", overflow="ellipsis").at(2, 0, 244, 24), text("Petit", name=f"{n}_Detail", overflow="ellipsis").at(2, 22, 244, 21),
                  text("Corps", name=f"{n}_Prix", justify="right").at(276, 10, 136, 24).hidden(),
                  button(f"{n}_Bouton", style="Corps").at(250, 2, 166, 40).hidden()).at(0, 172 + i * LOT_H, RIGHT_W, LOT_H - 2).hit().hidden()


def person(i):
    n = f"Ami_{i:02}"
    return canvas(n, choice(n, -8, -4, RIGHT_W - 8, PERSON_H + 6),
                  image("UI/ICO_Cercle", name=f"{n}_Icone").at(6, 8, 22, 22),
                  text("Corps", name=f"{n}_Nom", overflow="ellipsis").at(40, 7, 238, 25).states(Ami=dict(color=IVOIRE), Autre=dict(color="#B9C6C8")),
                  text("Petit", name=f"{n}_Geste", justify="right").at(288, 8, 96, 22).states(Normal=dict(color="#B9C6C8"), Vif=dict(color=OR))
                  ).at(0, 198 + i * PERSON_H, RIGHT_W - 24, PERSON_H - 2).hit().hidden()


def right():
    w = RIGHT_W
    place = canvas(
        "PageLieu",
        column(None, *[fact("Lieu", i) for i in range(LINES)]).at(0, 0, w, 134),
        text("Section", name="Pieces_Titre").at(0, 138, 240, 30), image("UI/Filet").at(150, 150, w - 150, 9),
        *[lot(i) for i in range(LOTS)]).at(RIGHT, PAGE_Y, w, 364)
    visits = canvas(
        "PageVisites",
        *tabs("Acces", ACCESS, 0, 2, (w - 12) // 4),
        text("Corps", name="Acces_Texte", wrap=w).at(0, 58, w, 66),
        text("Section", "Liste d’amis").at(0, 124, 240, 30), text("Petit", name="Amis_Compte", justify="right").at(w - 160, 131, 160, 22),
        *search("Nom", "Écrire un nom…", 0, 158, w),
        canvas("Ami").at(0, 196, w, PEOPLE * PERSON_H + 4).hit(),
        *[person(i) for i in range(PEOPLE)],
        *rail("RailAmis", w - 13, 198, PEOPLE * PERSON_H - 2),
        text("Corps", name="Amis_Vide", wrap=300, justify="center").at(58, 244, 300, 72).hidden()).at(RIGHT, PAGE_Y, w, 364).hidden()
    return [
        panel(RIGHT - 16, 150, w + 32, 604),
        canvas("Lieu",
               image("UI/Alveole").at(0, 0, 72, 72), image("UI/ICO_Maison", name="Lieu_Icone").at(11, 11, 50, 50),
               text("Section", name="Lieu_Nom", overflow="ellipsis").at(88, 4, w - 88, 32), text("Petit", name="Lieu_Genre", wrap=w - 88).at(88, 35, w - 88, 42),
               text("Corps", name="Lieu_Phrase", wrap=w).at(0, 84, w, 46),
               *tabs("Volet", 2, 0, 82, w // 2 - 2, 42),
               text("Petit", name="Lieu_Alerte", wrap=w, justify="center", color="#FFB39E").at(0, 486, w, 42).hidden(),
               button("Achat_00").at(0, 528, w, 54).hidden(),
               button("Action_00").at(0, 528, 262, 54).hidden(), button("Action_01", style="Corps").at(274, 533, w - 274, 44).hidden()).at(RIGHT, 164, w, 584).hidden(),
        place, visits,
        text("Corps", name="Lieu_Vide", wrap=260, justify="center").at(RIGHT + 78, TOP + 260, 260, 80).hidden(),
    ]


def build():
    body = [purse(1372, 100), *left(), *middle(), *right()]
    return frame("Domaines", "Domaines", "UI/ICO_Maison", body,
                 {"Ville": TOWNS, "Terrain": ROWS, "Piece": LOTS, "Acces": ACCESS, "Ami": PEOPLE, "LieuLigne": LINES, "LimiteLigne": LIMITS, "Specialite": SPECIALTIES})
