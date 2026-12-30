"""Marché : les ventes des autres, le comptoir du port, ce que l'on vend, ses ventes en cours et l'atelier.

La colonne de droite est la même pour les cinq onglets : la fiche de ce qui est choisi, le compte, puis le bouton.
"""
from ..fiche import BRUME, IVOIRE, OR, bar, canvas, column, field, image, overlay, row, size, text
from ..pieces import RARITIES, button, detail, fact, frame, grid, panel, purse, rail, search, tabs, toggle

TABS, SALES, AISLES, SHELF, BEASTS, PEERS, RECIPES, CITIES = 5, 10, 8, 10, 7, 7, 9, 5
LEFT, LIST, MIDDLE, RIGHT, TOP = 124, 320, 604, 1072, 206
ROW, HEAD = 51, 236
SIDE, GAP = 64, 6
PLUS, MOINS = "#8FE0A8", "#FF9C8A"
SENSE = dict(Egal=dict(color=IVOIRE), Plus=dict(color=PLUS), Moins=dict(color=MOINS))


def back(n, w, h):
    """Fond d'une ligne choisie ou survolée."""
    return image("UI/Choix", name=f"{n}_Fond").at(-8, -5, w + 16, h + 10).states(
        Vide=dict(opacity=0), Survol=dict(image="UI/ChoixSurvol", opacity=1), Choisi=dict(image="UI/Choix", opacity=1), ChoisiLoin=dict(image="UI/Choix", opacity=0.6))


def thing(n, x, y, side):
    """Petite case qui n'agit pas seule : le clic appartient à la ligne."""
    edge = round(side * .11)
    return overlay(None, image("UI/Alveole").align("fill", "fill"),
                   image("Icones/or", name=f"{n}_Icone").align("fill", "fill").pad(edge, edge, edge, edge),
                   image("UI/Rarete_common", name=f"{n}_Rarete").align("fill", "fill").states(**{r: dict(image=f"UI/Rarete_{r}") for r in RARITIES})).at(x, y, side, side)


def named(n, x, y, w, sub=True):
    out = [text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(x, y, w, 25)]
    return out + ([text("Petit", name=f"{n}_Sous", overflow="ellipsis").at(x, y + 23, w, 22)] if sub else [])


def figure(name, x, y, w, style="Ligne", **states):
    t = text(style, name=name, justify="right").at(x, y, w, 25 if style != "Petit" else 22)
    return t.states(**states) if states else t


def heading(i, label, x, w, side="right"):
    n = f"Colonne_{i:02}"
    return overlay(n, text("Petit", label, name=f"{n}_Nom").align(side, "center").states(Normal=dict(color=BRUME), Vif=dict(color=IVOIRE), Actif=dict(color=OR))).at(x, TOP - 2, w, 28).hit()


def stepper(name, field_name, x, y, w):
    """Nombre que l'on tape ou que l'on règle, comme dans la boîte de confirmation."""
    return [overlay(f"{name}_Moins", image("UI/Touche").align("fill", "fill"), text("Croix", "−").align("center", "center").pad(0, 0, 0, 5)).at(x, y, 40, 40).hit(),
            image("UI/Champ", name=f"{name}_00_Fond").at(x + 48, y - 1, w - 96, 42).states(Normal=dict(image="UI/Champ", opacity=0.8), Vif=dict(image="UI/ChampVif", opacity=1)),
            field(field_name, "Section", "", max=14, justify="center").at(x + 56, y + 4, w - 112, 32),
            overlay(f"{name}_Plus", image("UI/Touche").align("fill", "fill"), text("Croix", "+").align("center", "center").pad(0, 0, 0, 5)).at(x + w - 40, y, 40, 40).hit()]


def aisle(i):
    n, w = f"Rayon_{i:02}", 172
    return canvas(n, back(n, w, 34), image("UI/ICO_Sac", name=f"{n}_Icone").at(4, 5, 24, 24), text("Corps", name=f"{n}_Nom").at(36, 4, 100, 26),
                  text("Petit", name=f"{n}_Compte", justify="right").at(130, 6, 36, 22)).at(LEFT, 232 + i * 34, w, 34).hit()


def rarity(i, name):
    n, w = f"Rarete_{i:02}", 172
    return canvas(n, back(n, w, 30), image("UI/Alveole").at(4, 3, 24, 24),
                  image("UI/ICO_Coche", name=f"{n}_Case").at(8, 7, 16, 16).states(Normal=dict(opacity=0), Cochee=dict(opacity=1)),
                  text("Corps", name=f"{n}_Nom", color=RARITIES[name]).at(36, 2, 100, 26), text("Petit", name=f"{n}_Compte", justify="right").at(130, 4, 36, 22)
                  ).at(LEFT, 556 + i * 31, w, 30).hit()


def sale(i):
    n, w = f"Vente_{i:02}", 712
    return canvas(n, back(n, w, ROW - 4), thing(n, 4, 2, 43), *named(n, 56, 1, 194),
                  figure(f"{n}_Unite", 246, 1, 82), figure(f"{n}_Prix", 334, 1, 86), figure(f"{n}_Coursier", 324, 24, 96, "Petit"),
                  figure(f"{n}_Ecart", 424, 1, 66, **SENSE),
                  text("Corps", name=f"{n}_Vendeur", overflow="ellipsis").at(510, 1, 136, 25), text("Petit", name=f"{n}_Ville", overflow="ellipsis").at(510, 24, 136, 22),
                  figure(f"{n}_Depuis", 640, 3, 68, "Petit")).at(LIST, HEAD + i * ROW, w, ROW - 4).hit()


def buying():
    return canvas(
        "PageAcheter",
        text("Petit", "Rayons", color=OR).at(LEFT + 4, TOP, 160, 22),
        *[aisle(i) for i in range(AISLES)],
        image("UI/Filet").at(LEFT, 514, 172, 9),
        text("Petit", "Raretés", color=OR).at(LEFT + 4, 528, 160, 22),
        *[rarity(i, r) for i, r in enumerate(RARITIES)],
        heading(0, "Objet", LIST + 56, 180, "left"), heading(1, "À l’unité", LIST + 246, 82), heading(2, "Prix", LIST + 344, 76), heading(3, "Écart", LIST + 430, 60),
        text("Petit", "Vendeur").at(LIST + 510, TOP + 2, 100, 22), heading(4, "Depuis", LIST + 640, 68),
        canvas("Vente").at(LIST - 6, HEAD - 4, 744, SALES * ROW + 6).hit(), *[sale(i) for i in range(SALES)],
        *rail("RailVentes", LIST + 720, HEAD, SALES * ROW - 4),
        text("Corps", name="Ventes_Vide", wrap=420, justify="center").at(LIST + 146, HEAD + 170, 420, 110).hidden()).at(0, 0, 1536, 864).hidden()


def goods(i):
    n, w = f"Etal_{i:02}", 420
    return canvas(n, back(n, w, ROW - 4), thing(n, 4, 2, 43), text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(56, 1, 240, 25),
                  text("Petit", name=f"{n}_Sous", overflow="ellipsis").at(56, 24, 240, 22).states(Normal=dict(color=BRUME), Ici=dict(color=OR)),
                  figure(f"{n}_Prix", 310, 1, 104), figure(f"{n}_Reference", 300, 24, 114, "Petit")).at(LEFT, HEAD + i * ROW, w, ROW - 4).hit()


def counter():
    w = 6 * (SIDE + GAP) - GAP
    return canvas(
        "PageComptoir",
        text("Section", "Le port vend").at(LEFT + 4, TOP - 6, 300, 32),
        canvas("Etal").at(LEFT - 6, HEAD - 4, 452, SHELF * ROW + 6).hit(), *[goods(i) for i in range(SHELF)],
        *rail("RailEtal", LEFT + 428, HEAD, SHELF * ROW - 4),
        text("Corps", name="Etal_Vide", wrap=320, justify="center").at(LEFT + 50, HEAD + 170, 320, 80).hidden(),
        text("Section", "Le port rachète").at(MIDDLE, TOP - 6, 300, 32),
        text("Petit", "Sa bourse pour toi aujourd’hui").at(MIDDLE, 238, 250, 22), figure("Bourse_Reste", MIDDLE + w - 160, 236, 160),
        image("UI/Jauge").at(MIDDLE, 264, w, 14), bar("Bourse_Barre", "UI/JaugePleine", w - 8, 8).at(MIDDLE + 4, 267, w - 8, 8),
        text("Petit", name="Bourse_Texte", wrap=w).at(MIDDLE, 283, w, 42),
        *grid("Rachat", 6, 6, MIDDLE, 334, SIDE, GAP), *rail("RailRachat", MIDDLE + w + 8, 334, 6 * (SIDE + GAP) - GAP),
        text("Corps", name="Rachat_Vide", wrap=320, justify="center").at(MIDDLE + 47, 480, 320, 80).hidden()).at(0, 0, 1536, 864).hidden()


def kind(i):
    n = f"Genre_{i:02}"
    return overlay(n, image("UI/Onglet", name=f"{n}_Fond").align("fill", "fill").states(
        Normal=dict(image="UI/Onglet", opacity=0.85), Vif=dict(image="UI/Onglet", opacity=1), Choisi=dict(image="UI/OngletActif", opacity=1)),
        text("Corps", name=f"{n}_Nom", shadow=True).align("center", "center").pad(0, 0, 0, 2)).at(LEFT + i * 210, TOP - 8, 204, 38).hit()


def animal(i):
    n, w, h = f"Bete_{i:02}", 414, 62
    return canvas(n, back(n, w, h), overlay(None, image("UI/Alveole").align("fill", "fill"), image("UI/ICO_Patte").align("fill", "fill").pad(9, 9, 9, 9)).at(4, 5, 52, 52),
                  text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(68, 6, 340, 25), text("Petit", name=f"{n}_Sous", overflow="ellipsis").at(68, 32, 340, 22)
                  ).at(LEFT, 246 + i * (SIDE + GAP), w, h).hit()


def advice(i):
    n = f"Conseil_{i:02}"
    return overlay(n, image("UI/Onglet", name=f"{n}_Fond").align("fill", "fill").states(
        Normal=dict(image="UI/Onglet", opacity=0.85), Vif=dict(image="UI/Onglet", opacity=1), Choisi=dict(image="UI/OngletActif", opacity=1), Eteint=dict(image="UI/Onglet", opacity=0.4)),
        column(None, text("Vignette", name=f"{n}_Nom", justify="center").align("center", "top"),
               text("Ligne", name=f"{n}_Prix", justify="center").align("center", "top")).align("center", "center").pad(0, 0, 0, 2)).at(MIDDLE + i * 141, 474, 134, 58).hit()


def selling():
    w, x = 416, MIDDLE
    return canvas(
        "PageVendre", *[kind(i) for i in range(2)],
        *grid("Mien", 6, 7, LEFT, 246, SIDE, GAP), canvas("Bete").at(LEFT - 6, 242, 426, 7 * (SIDE + GAP)).hit(), *[animal(i) for i in range(BEASTS)],
        *rail("RailMien", LEFT + 426, 246, 7 * (SIDE + GAP) - GAP),
        text("Corps", name="Mien_Vide", wrap=320, justify="center").at(LEFT + 47, 420, 320, 80).hidden(),
        panel(x - 18, TOP - 14, w + 36, 564),
        text("Corps", name="Offre_Vide", wrap=300, justify="center").at(x + 58, 420, 300, 80).hidden(),
        canvas("Offre",
               thing("Offre", x, 212, 64),
               text("Section", name="Offre_Nom", overflow="ellipsis").at(x + 78, 212, w - 78, 32), text("Petit", name="Offre_Genre", overflow="ellipsis").at(x + 78, 246, w - 78, 22).states(**{r: dict(color=c) for r, c in RARITIES.items()}),
               image("UI/Filet").at(x, 286, w, 9),
               canvas("Offre_Quantite", text("Corps", "Quantité").at(x, 310, 110, 26), text("Petit", name="Quantite_Sur").at(x, 332, 120, 22), *stepper("Quantite", "Vente_Nombre", x + 126, 312, 210),
                      button("Tout", "Tout", style="Corps").at(x + 346, 312, 70, 40)).at(0, 0, 1536, 864),
               text("Petit", name="Offre_Certificat", wrap=w, lines=2).at(x, 312, w, 44).hidden(),
               text("Corps", "Prix du lot", name="Offre_Prix").at(x, 374, 120, 26), text("Petit", name="Prix_Unite").at(x, 396, 126, 22), *stepper("Montant", "Vente_Prix", x + 126, 376, 210),
               text("Petit", "or").at(x + 346, 386, 60, 22),
               text("Petit", name="Conseil_Titre").at(x, 444, w, 22), *[advice(i) for i in range(3)],
               image("UI/Filet").at(x, 552, w, 9),
               text("Petit", "Tes ventes conclues cette semaine").at(x, 572, 260, 22), figure("Fatigue_Compte", x + w - 140, 570, 140),
               image("UI/Jauge").at(x, 598, w, 14), bar("Fatigue_Barre", "UI/JaugePleine", w - 8, 8).at(x + 4, 601, w - 8, 8),
               text("Petit", name="Fatigue_Texte", wrap=w).at(x, 620, w, 126)).at(0, 0, 1536, 864).hidden()).at(0, 0, 1536, 864).hidden()


def peers():
    """Ventes en cours du même objet, dans la colonne de droite de l'onglet Vendre."""
    def line(i):
        n = f"Pair_{i:02}"
        return canvas(n, text("Petit", name=f"{n}_Nom", overflow="ellipsis").at(0, 2, 150, 22), figure(f"{n}_Nombre", 148, 2, 50, "Petit"), figure(f"{n}_Unite", 206, 0, 110)).at(RIGHT + 8, 280 + i * 29, 316, 27).hidden()
    return canvas("Pairs", text("Section", "Déjà en vente").at(RIGHT + 8, 208, 316, 32), text("Petit", name="Pairs_Texte", overflow="ellipsis").at(RIGHT + 8, 240, 316, 22),
                  image("UI/Filet").at(RIGHT + 8, 266, 316, 9), *[line(i) for i in range(PEERS)],
                  text("Corps", name="Pairs_Vide", wrap=260, justify="center").at(RIGHT + 36, 340, 260, 90).hidden()).at(0, 0, 1536, 864).hidden()


def own(i):
    n, w = f"Mienne_{i:02}", 908
    return canvas(n, back(n, w, ROW - 4), thing(n, 4, 2, 43), *named(n, 56, 1, 194),
                  figure(f"{n}_Unite", 246, 1, 82), figure(f"{n}_Prix", 334, 1, 86), figure(f"{n}_Recu", 440, 1, 96),
                  text("Corps", name=f"{n}_Rang", overflow="ellipsis").at(570, 1, 160, 26).states(**SENSE), text("Corps", name=f"{n}_Ville", overflow="ellipsis").at(738, 1, 90, 26),
                  figure(f"{n}_Depuis", 832, 3, 72, "Petit")).at(LEFT, HEAD + i * ROW, w, ROW - 4).hit()


def mine():
    def label(value, x, w, side="right"):
        return text("Petit", value, justify=side).at(LEFT + x, TOP + 1, w, 22)
    return canvas(
        "PageMiennes",
        label("Objet", 56, 120, "left"), label("À l’unité", 246, 82), label("Prix", 334, 86), label("Pour toi", 440, 96), label("Face aux autres", 570, 160, "left"), label("Ville", 738, 90, "left"), label("Depuis", 832, 72),
        canvas("Mienne").at(LEFT - 6, HEAD - 4, 932, SALES * ROW + 6).hit(), *[own(i) for i in range(SALES)], *rail("RailMiennes", LEFT + 914, HEAD, SALES * ROW - 4),
        text("Corps", name="Miennes_Vide", wrap=420, justify="center").at(LEFT + 244, HEAD + 170, 420, 110).hidden()).at(0, 0, 1536, 864).hidden()


def craft(i):
    n, w = f"Metier_{i:02}", 80
    return overlay(n, image("UI/Onglet", name=f"{n}_Fond").align("fill", "fill").states(
        Normal=dict(image="UI/Onglet", opacity=0.85), Vif=dict(image="UI/Onglet", opacity=1), Choisi=dict(image="UI/OngletActif", opacity=1)),
        column(None, image("UI/ICO_Enclume", name=f"{n}_Icone", w=26, h=26).align("center", "top"), text("Vignette", name=f"{n}_Nom", justify="center", shadow=True).align("center", "top")
               ).align("center", "center")).at(LEFT + i * 85, TOP - 10, w, 56).hit()


def recipe(i):
    n, w = f"Recette_{i:02}", 420
    return canvas(n, back(n, w, ROW - 4), thing(n, 4, 2, 43), *named(n, 56, 1, 230),
                  figure(f"{n}_Faisable", 296, 1, 118, **SENSE), figure(f"{n}_Manque", 286, 24, 128, "Petit")).at(LEFT, 288 + i * ROW, w, ROW - 4).hit()


def material(i):
    n, w = f"Matiere_{i:02}", 416
    return canvas(n, back(n, w, 56), thing(n, 4, 4, 48), text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(64, 4, 220, 25), text("Petit", name=f"{n}_Sous", overflow="ellipsis").at(64, 29, 220, 22),
                  figure(f"{n}_Nombre", 280, 16, 98, **SENSE), image("UI/ICO_Coche", name=f"{n}_Etat").at(386, 18, 22, 22)).at(MIDDLE, 300 + i * 62, w, 56).hit()


def workshop():
    x, w = MIDDLE, 416
    return canvas(
        "PageAtelier", *[craft(i) for i in range(5)],
        text("Petit", name="Metier_Texte", overflow="ellipsis").at(LEFT + 4, 260, 262, 22), text("Petit", "Faisables", justify="right").at(LEFT + 272, 260, 88, 22), toggle("Faisable_00").at(LEFT + 366, 256, 54, 28),
        canvas("Recette").at(LEFT - 6, 284, 452, RECIPES * ROW + 6).hit(), *[recipe(i) for i in range(RECIPES)], *rail("RailRecettes", LEFT + 428, 288, RECIPES * ROW - 4),
        text("Corps", name="Recettes_Vide", wrap=320, justify="center").at(LEFT + 50, 440, 320, 110).hidden(),
        panel(x - 18, TOP - 14, w + 36, 564),
        canvas("Plan", text("Section", name="Plan_Nom", overflow="ellipsis").at(x, 212, w, 32), text("Petit", name="Plan_Sous", overflow="ellipsis").at(x, 244, w, 22), image("UI/Filet").at(x, 276, w, 9),
               *[material(i) for i in range(4)], image("UI/Filet").at(x, 556, w, 9),
               column(None, *[fact("Plan", i) for i in range(3)]).at(x, 576, w, 84),
               text("Petit", "Choisis une matière pour la chercher au marché.", name="Plan_Aide", wrap=w).at(x, 676, w, 44)).at(0, 0, 1536, 864).hidden()).at(0, 0, 1536, 864).hidden()


def city(i):
    n, w, h = f"Ville_{i:02}", 248, 400
    def wares(k):
        m = f"{n}_Bon{k}"
        return column(None, size(52, 52, overlay(None, image("UI/Alveole").align("fill", "fill"), image("Icones/or", name=f"{m}_Icone").align("fill", "fill").pad(6, 6, 6, 6))).align("center", "top"),
                      text("Vignette", name=f"{m}_Nom", wrap=70, lines=2, justify="center").align("center", "top").pad(0, 2, 0, 0)).at(14 + k * 74, 286, 72, 100)
    return canvas(n, image("UI/Cadre", name=f"{n}_Fond").at(0, 0, w, h).states(Normal=dict(opacity=0.92), Vif=dict(opacity=1, tint="#D8FFF4")),
                  image("UI/ICO_Ancre").at(20, 20, 30, 30), text("Titre", name=f"{n}_Nom").at(60, 14, 176, 42),
                  text("Corps", name=f"{n}_Texte", wrap=212).at(20, 66, 212, 116), text("Petit", name=f"{n}_Lieux", wrap=212, lines=3).at(20, 188, 212, 62),
                  text("Petit", "Moins cher ici", color=OR).at(20, 260, 200, 22), *[wares(k) for k in range(3)]).at(LEFT + i * 260, 300, w, h).hit()


def outside():
    return canvas("PageDehors", text("Titre", "Le marché se tient dans les villes", justify="center").at(368, 204, 800, 44),
                  text("Corps", name="Dehors_Texte", wrap=760, justify="center").at(388, 250, 760, 26), *[city(i) for i in range(CITIES)]).at(0, 0, 1536, 864).hidden()


def choice():
    """Colonne de droite : la fiche, le compte et le bouton."""
    x, w = RIGHT, 340
    return canvas(
        "Droite", panel(x - 12, 190, w + 24, 514),
        detail("Fiche", w - 16).at(x + 8, 207, w - 16, 324), peers(),
        text("Corps", name="Fiche_Vide", wrap=260, justify="center").at(x + 40, 340, 260, 80).hidden(),
        canvas("Compte", image("UI/Filet").at(x + 8, 533, w - 16, 9),
               column(None, *[fact("Compte", i) for i in range(3)]).at(x + 8, 543, w - 16, 80),
               text("Section", name="Total_Nom").at(x + 8, 617, 170, 32), text("Section", name="Total_Valeur", justify="right").at(x + 152, 617, 180, 32)).at(0, 0, 1536, 864).hidden(),
        text("Petit", name="Raison", wrap=w - 16, lines=2).at(x + 8, 647, w - 16, 42).hidden().states(Calme=dict(color=BRUME), Alerte=dict(color="#FFB39E")),
        button("Action_00").at(x + 10, 711, w - 20, 52)).at(0, 0, 1536, 864)


def build():
    body = [
        *tabs("Onglet", TABS, LEFT, 146, 180), canvas("Cherche", *search("Recherche", "Chercher…", RIGHT, 152, 340)).at(0, 0, 1536, 864),
        image("UI/ICO_Ancre").at(LEFT + 14, 112, 24, 24), text("Section", name="Lieu_Nom").at(LEFT + 46, 108, 300, 32), text("Petit", name="Lieu_Texte", overflow="ellipsis", justify="right").at(LEFT + 236, 755, 676, 22),
        purse(1372, 113), buying(), counter(), selling(), mine(), workshop(), choice(), outside(),
        text("Petit", name="Pied").at(LEFT + 36, 755, 190, 22),
    ]
    return frame("Marche", "Marché", "UI/ICO_Balance", body, {
        "Onglet": TABS, "Rayon": AISLES, "Rarete": len(RARITIES), "Colonne": 5, "Vente": SALES, "Etal": SHELF, "Rachat": 36, "Genre": 2, "Mien": 42, "Bete": BEASTS, "Conseil": 3,
        "Pair": PEERS, "Mienne": SALES, "Metier": 5, "Recette": RECIPES, "Matiere": 4, "Ville": CITIES, "CompteLigne": 3, "PlanLigne": 3})
