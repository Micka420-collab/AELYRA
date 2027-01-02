"""Marché : les ventes des autres, le comptoir du port, ce que l'on vend, ses ventes en cours et l'atelier.

La colonne de droite est la même pour les cinq onglets : la fiche de ce qui est choisi, le compte, puis le bouton.
"""
from ..fiche import BRUME, IVOIRE, OR, bar, canvas, column, field, image, overlay, row, size, text
from ..pieces import RARITIES, button, detail, fact, frame, grid, panel, purse, rail, search, tabs, toggle

TRADES = 72, 70, 102, 84, 72                     # largeur de chaque métier : les noms n'ont pas la même longueur
ADVICE = 104, 94, 96, 104                        # largeur de chaque prix conseillé
TABS, SALES, AISLES, SHELF, BEASTS, PEERS, RECIPES, CITIES = 5, 10, 8, 10, 7, 7, 9, 5
LEFT, LIST, MIDDLE, RIGHT, TOP = 124, 320, 604, 1072, 206
ROW, HEAD = 51, 236
SIDE, GAP = 64, 6
PLUS, MOINS = "#8FE0A8", "#FF9C8A"
SENSE = dict(Egal=dict(color=IVOIRE), Plus=dict(color=PLUS), Moins=dict(color=MOINS))


def back(n, w, h, dx=8, up=4, down=5, part="Fond"):
    """Cadre écrit par Market::draw_mark : plein là où est la sélection, pâle sur une ligne choisie quand la sélection est ailleurs."""
    return image("UI/Choix", name=f"{n}_{part}").at(-dx, -up, w + 2 * dx, h + up + down).states(
        Vide=dict(opacity=0), Survol=dict(image="UI/ChoixSurvol", opacity=1), Choisi=dict(image="UI/Choix", opacity=1), ChoisiLoin=dict(image="UI/Choix", opacity=0.6))


def chip(n, w, h, *content):
    """Un choix parmi quelques-uns : _Fond dit ce qui est retenu, _Cadre où est la sélection."""
    return canvas(n, back(n, w, h, 7, 5, 5, "Cadre"), overlay(None, image("UI/Onglet", name=f"{n}_Fond").align("fill", "fill").states(
        Normal=dict(image="UI/Onglet", opacity=0.85), Actif=dict(image="UI/OngletActif", opacity=1), Eteint=dict(image="UI/Onglet", opacity=0.4)), *content).at(0, 0, w, h))


def thing(n, x, y, side):
    """Petite case qui n'agit pas seule : le clic appartient à la ligne."""
    edge = round(side * .11)
    return overlay(None, image("UI/Alveole").align("fill", "fill"),
                   image("Icones/or", name=f"{n}_Icone").align("fill", "fill").pad(edge, edge, edge, edge),
                   image("UI/Rarete_common", name=f"{n}_Rarete").align("fill", "fill").states(**{r: dict(image=f"UI/Rarete_{r}") for r in RARITIES})).at(x, y, side, side)


def line(style, name, x, y, w, **props):
    """Texte d'une ligne, dans une boîte assez haute pour les jambages au plus grand texte."""
    return text(style, name=name, **props).at(x, y, w, {"Section": 37, "Ligne": 30, "Corps": 29, "Petit": 26}[style])


def named(n, x, y, w, under=0):
    return [line("Ligne", f"{n}_Nom", x, y, w, overflow="ellipsis"), line("Petit", f"{n}_Sous", x, y + 25, under or w, overflow="ellipsis")]


def figure(name, x, y, w, style="Ligne", **states):
    t = line(style, name, x, y, w, justify="right")
    return t.states(**states) if states else t


def heading(i, label, x, w, side="right"):
    n = f"Colonne_{i:02}"
    return canvas(n, back(n, w, 28, 7, 2, 2), overlay(None, text("Petit", label, name=f"{n}_Nom").align(side, "center").states(Normal=dict(color=BRUME), Actif=dict(color=OR))).at(0, 0, w, 28)).at(x, TOP - 2, w, 28).hit()


def stepper(name, field_name, x, y, w):
    """Nombre que l'on tape ou que l'on règle, comme dans la boîte de confirmation."""
    return [overlay(f"{name}_Moins", image("UI/Touche").align("fill", "fill"), text("Croix", "−").align("center", "center").pad(0, 0, 0, 5)).at(x, y, 40, 40).hit(),
            image("UI/Champ", name=f"{name}_00_Fond").at(x + 48, y - 1, w - 96, 42).states(Normal=dict(image="UI/Champ", opacity=0.8), Vif=dict(image="UI/ChampVif", opacity=1)),
            field(field_name, "Section", "", max=14, justify="center").at(x + 56, y + 4, w - 112, 32),
            overlay(f"{name}_Plus", image("UI/Touche").align("fill", "fill"), text("Croix", "+").align("center", "center").pad(0, 0, 0, 5)).at(x + w - 40, y, 40, 40).hit()]


def aisle(i):
    n, w = f"Rayon_{i:02}", 178
    return canvas(n, back(n, w, 34, 8, 1, 1), image("UI/ICO_Sac", name=f"{n}_Icone").at(2, 5, 24, 24), line("Corps", f"{n}_Nom", 31, 3, 106).states(Normal=dict(color=IVOIRE), Actif=dict(color=OR)),
                  figure(f"{n}_Compte", 138, 5, 38, "Petit")).at(LEFT, 232 + i * 34, w, 34).hit()


def rarity(i, name):
    n, w = f"Rarete_{i:02}", 178
    return canvas(n, back(n, w, 30, 8, 1, 1), image("UI/Alveole").at(2, 3, 24, 24),
                  image("UI/ICO_Coche", name=f"{n}_Case").at(6, 7, 16, 16).states(Normal=dict(opacity=0), Cochee=dict(opacity=1)),
                  line("Corps", f"{n}_Nom", 31, 1, 118, color=RARITIES[name]), figure(f"{n}_Compte", 146, 3, 30, "Petit")).at(LEFT, 556 + i * 31, w, 30).hit()


def sale(i):
    n, w = f"Vente_{i:02}", 712
    return canvas(n, back(n, w, ROW - 4), thing(n, 4, 2, 43), *named(n, 56, -2, 190, 250),
                  figure(f"{n}_Unite", 238, -4, 90), figure(f"{n}_Prix", 334, -4, 86), figure(f"{n}_Coursier", 306, 25, 114, "Petit"),
                  figure(f"{n}_Ecart", 424, -2, 70, **SENSE),
                  line("Corps", f"{n}_Vendeur", 510, -1, 136, overflow="ellipsis"), line("Petit", f"{n}_Ville", 510, 23, 136, overflow="ellipsis"),
                  figure(f"{n}_Depuis", 640, 0, 68, "Petit")).at(LIST, HEAD + i * ROW, w, ROW - 4).hit()


def buying():
    return canvas(
        "PageAcheter",
        text("Petit", "Rayons", color=OR).at(LEFT + 4, TOP, 160, 22),
        *[aisle(i) for i in range(AISLES)],
        image("UI/Filet").at(LEFT, 514, 172, 9),
        text("Petit", "Raretés", color=OR).at(LEFT + 4, 528, 160, 22),
        *[rarity(i, r) for i, r in enumerate(RARITIES)],
        heading(0, "Objet", LIST + 56, 100, "left"), heading(1, "À l’unité", LIST + 230, 98), heading(2, "Prix", LIST + 346, 74), heading(3, "Écart", LIST + 432, 62),
        overlay(None, text("Petit", "Vendeur").align("left", "center")).at(LIST + 510, TOP - 2, 100, 28), heading(4, "Depuis", LIST + 626, 82),
        canvas("Vente").at(LIST - 6, HEAD - 4, 744, SALES * ROW + 6).hit(), *[sale(i) for i in range(SALES)],
        *rail("RailVentes", LIST + 720, HEAD, SALES * ROW - 4),
        text("Corps", name="Ventes_Vide", wrap=420, justify="center").at(LIST + 146, HEAD + 170, 420, 110).hidden()).at(0, 0, 1536, 864).hidden()


def goods(i):
    n, w = f"Etal_{i:02}", 420
    return canvas(n, back(n, w, ROW - 4), thing(n, 4, 2, 43), line("Ligne", f"{n}_Nom", 56, -2, 240, overflow="ellipsis"),
                  line("Petit", f"{n}_Sous", 56, 23, 220, overflow="ellipsis").states(Normal=dict(color=BRUME), Ici=dict(color=OR)),
                  figure(f"{n}_Prix", 300, -2, 114), figure(f"{n}_Reference", 280, 23, 134, "Petit")).at(LEFT, HEAD + i * ROW, w, ROW - 4).hit()


def counter():
    w = 6 * (SIDE + GAP) - GAP
    return canvas(
        "PageComptoir",
        text("Section", "Le port vend").at(LEFT + 4, TOP - 11, 300, 37),
        canvas("Etal").at(LEFT - 6, HEAD - 4, 452, SHELF * ROW + 6).hit(), *[goods(i) for i in range(SHELF)],
        *rail("RailEtal", LEFT + 428, HEAD, SHELF * ROW - 4),
        text("Corps", name="Etal_Vide", wrap=320, justify="center").at(LEFT + 50, HEAD + 170, 320, 80).hidden(),
        text("Section", "Le port rachète").at(MIDDLE, TOP - 11, 300, 37),
        text("Petit", "Sa bourse pour toi aujourd’hui").at(MIDDLE, 238, 250, 22), figure("Bourse_Reste", MIDDLE + w - 160, 234, 160),
        image("UI/Jauge").at(MIDDLE, 264, w, 14), bar("Bourse_Barre", "UI/JaugePleine", w - 8, 8).at(MIDDLE + 4, 267, w - 8, 8),
        text("Petit", name="Bourse_Texte", wrap=w).at(MIDDLE, 283, w, 42),
        *grid("Rachat", 6, 6, MIDDLE, 334, SIDE, GAP), *rail("RailRachat", MIDDLE + w + 8, 334, 6 * (SIDE + GAP) - GAP),
        text("Corps", name="Rachat_Vide", wrap=320, justify="center").at(MIDDLE + 47, 480, 320, 80).hidden()).at(0, 0, 1536, 864).hidden()


def kind(i):
    n = f"Genre_{i:02}"
    return chip(n, 200, 36, text("Corps", name=f"{n}_Nom", shadow=True).align("center", "center").pad(0, 0, 0, 2)).at(LEFT + i * 214, TOP - 8, 200, 36).hit()


def animal(i):
    n, w, h = f"Bete_{i:02}", 414, 62
    return canvas(n, back(n, w, h), overlay(None, image("UI/Alveole").align("fill", "fill"), image("UI/ICO_Patte").align("fill", "fill").pad(9, 9, 9, 9)).at(4, 5, 52, 52),
                  line("Ligne", f"{n}_Nom", 68, 5, 340, overflow="ellipsis"), line("Petit", f"{n}_Sous", 68, 33, 340, overflow="ellipsis")
                  ).at(LEFT, 246 + i * (SIDE + GAP), w, h).hit()


def advice(i):
    n, w = f"Conseil_{i:02}", ADVICE[i]
    return chip(n, w, 66, column(None, text("Vignette", name=f"{n}_Nom", justify="center").align("center", "top"),
                                 text("Ligne", name=f"{n}_Prix", justify="center").align("center", "top")).align("center", "center").pad(0, 0, 0, 2)).at(MIDDLE + sum(ADVICE[:i]) + 6 * i, 472, w, 66).hit()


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
               line("Section", "Offre_Nom", x + 78, 209, w - 78, overflow="ellipsis"), line("Petit", "Offre_Genre", x + 78, 246, w - 78, overflow="ellipsis").states(**{r: dict(color=c) for r, c in RARITIES.items()}),
               image("UI/Filet").at(x, 286, w, 9),
               canvas("Offre_Quantite", text("Corps", "Quantité").at(x, 306, 120, 29), line("Petit", "Quantite_Sur", x, 332, 120), *stepper("Quantite", "Vente_Nombre", x + 126, 312, 210),
                      button("Tout", "Tout", style="Corps").at(x + 346, 312, 70, 40)).at(0, 0, 1536, 864),
               text("Petit", name="Offre_Certificat", wrap=w, lines=2).at(x, 304, w, 56).hidden(),
               overlay(None, column(None, text("Corps", name="Offre_Prix"), text("Petit", name="Prix_Unite").hidden()).align("left", "center")).at(x, 366, 126, 60), *stepper("Montant", "Vente_Prix", x + 126, 376, 210),
               overlay(None, text("Petit", "or").align("left", "center")).at(x + 346, 376, 60, 40),
               line("Petit", "Conseil_Titre", x, 440, w), *[advice(i) for i in range(len(ADVICE))],
               image("UI/Filet").at(x, 552, w, 9),
               text("Petit", "Tes ventes conclues cette semaine").at(x, 570, 300, 26), figure("Fatigue_Compte", x + w - 110, 566, 110),
               image("UI/Jauge").at(x, 598, w, 14), bar("Fatigue_Barre", "UI/JaugePleine", w - 8, 8).at(x + 4, 601, w - 8, 8),
               text("Petit", name="Fatigue_Texte", wrap=w).at(x, 620, w, 126)).at(0, 0, 1536, 864).hidden()).at(0, 0, 1536, 864).hidden()


def peers():
    """Ventes en cours du même objet, à la place de la fiche dans l'onglet Vendre."""
    def peer(i):
        n = f"Pair_{i:02}"
        return canvas(n, line("Petit", f"{n}_Nom", 0, 2, 150, overflow="ellipsis"), figure(f"{n}_Nombre", 148, 2, 56, "Petit"), figure(f"{n}_Unite", 206, 0, 110)).at(0, 72 + i * 29, 316, 29).hidden()
    return canvas("Pairs", text("Section", "Déjà en vente").at(0, 0, 316, 37), line("Petit", "Pairs_Texte", 0, 33, 316, overflow="ellipsis"),
                  image("UI/Filet").at(0, 60, 316, 9), *[peer(i) for i in range(PEERS)],
                  text("Corps", name="Pairs_Vide", wrap=260, justify="center").at(28, 120, 260, 90).hidden()).hidden()


def own(i):
    n, w = f"Mienne_{i:02}", 908
    return canvas(n, back(n, w, ROW - 4), thing(n, 4, 2, 43), *named(n, 56, -2, 190),
                  figure(f"{n}_Unite", 238, -2, 90), figure(f"{n}_Prix", 334, -2, 86), figure(f"{n}_Recu", 440, -2, 96),
                  line("Corps", f"{n}_Rang", 570, 0, 160, overflow="ellipsis").states(**SENSE), line("Corps", f"{n}_Ville", 738, 0, 94, overflow="ellipsis"),
                  figure(f"{n}_Depuis", 834, 0, 70, "Petit")).at(LEFT, HEAD + i * ROW, w, ROW - 4).hit()


def mine():
    def label(value, x, w, side="right"):
        return text("Petit", value, justify=side).at(LEFT + x, TOP, w, 26)
    return canvas(
        "PageMiennes",
        label("Objet", 56, 120, "left"), label("À l’unité", 238, 90), label("Prix", 334, 86), label("Pour toi", 440, 96), label("Face aux autres", 570, 160, "left"), label("Ville", 738, 90, "left"), label("Depuis", 834, 70),
        canvas("Mienne").at(LEFT - 6, HEAD - 4, 932, SALES * ROW + 6).hit(), *[own(i) for i in range(SALES)], *rail("RailMiennes", LEFT + 914, HEAD, SALES * ROW - 4),
        text("Corps", name="Miennes_Vide", wrap=420, justify="center").at(LEFT + 244, HEAD + 170, 420, 110).hidden()).at(0, 0, 1536, 864).hidden()


def craft(i):
    n, w = f"Metier_{i:02}", TRADES[i]
    return chip(n, w, 52, column(None, image("UI/ICO_Enclume", name=f"{n}_Icone", w=26, h=26).align("center", "top"), text("Vignette", name=f"{n}_Nom", justify="center", shadow=True).align("center", "top")
                                 ).align("center", "center")).at(LEFT + sum(TRADES[:i]) + 5 * i, TOP - 10, w, 52).hit()


def feasible():
    """Bascule et son nom, dans un même cadre de sélection."""
    return canvas("Faisable_00", back("Faisable_00", 152, 32, 4, 1, 1), text("Petit", "Faisables", justify="right").at(0, 3, 88, 26), toggle("Faisable_00_Bascule").at(96, 2, 54, 28)).at(LEFT + 268, 253, 152, 32).hit()


def recipe(i):
    n, w = f"Recette_{i:02}", 420
    return canvas(n, back(n, w, ROW - 4), thing(n, 4, 2, 43), *named(n, 56, -2, 230),
                  figure(f"{n}_Faisable", 290, -2, 124, **SENSE), figure(f"{n}_Manque", 234, 23, 180, "Petit")).at(LEFT, 288 + i * ROW, w, ROW - 4).hit()


def material(i):
    n, w = f"Matiere_{i:02}", 416
    return canvas(n, back(n, w, 56), thing(n, 4, 4, 48), line("Ligne", f"{n}_Nom", 64, 2, 220, overflow="ellipsis"), line("Petit", f"{n}_Sous", 64, 29, 220, overflow="ellipsis"),
                  figure(f"{n}_Nombre", 280, 14, 98, **SENSE), image("UI/ICO_Coche", name=f"{n}_Etat").at(386, 18, 22, 22)).at(MIDDLE, 300 + i * 62, w, 56).hit()


def workshop():
    x, w = MIDDLE, 416
    return canvas(
        "PageAtelier", *[craft(i) for i in range(5)],
        line("Petit", "Metier_Texte", LEFT + 4, 256, 260, overflow="ellipsis"), feasible(),
        canvas("Recette").at(LEFT - 6, 284, 452, RECIPES * ROW + 6).hit(), *[recipe(i) for i in range(RECIPES)], *rail("RailRecettes", LEFT + 428, 288, RECIPES * ROW - 4),
        text("Corps", name="Recettes_Vide", wrap=320, justify="center").at(LEFT + 50, 440, 320, 110).hidden(),
        panel(x - 18, TOP - 14, w + 36, 564),
        canvas("Plan", line("Section", "Plan_Nom", x, 208, w, overflow="ellipsis"), line("Petit", "Plan_Sous", x, 245, w, overflow="ellipsis"), image("UI/Filet").at(x, 276, w, 9),
               *[material(i) for i in range(4)], image("UI/Filet").at(x, 556, w, 9),
               column(None, *[fact("Plan", i) for i in range(3)], text("Petit", "Choisis une matière pour la chercher au marché.", name="Plan_Aide", wrap=w).pad(0, 10, 0, 0)).at(x, 574, w, 144)).at(0, 0, 1536, 864).hidden()).at(0, 0, 1536, 864).hidden()


def city(i):
    n, w, h = f"Ville_{i:02}", 248, 432
    def wares(k):
        m = f"{n}_Bon{k}"
        return column(None, size(52, 52, overlay(None, image("UI/Alveole").align("fill", "fill"), image("Icones/or", name=f"{m}_Icone").align("fill", "fill").pad(6, 6, 6, 6))).align("center", "top"),
                      text("Vignette", name=f"{m}_Nom", wrap=70, lines=2, justify="center").align("center", "top").pad(0, 2, 0, 0)).at(14 + k * 74, 308, 72, 106)
    return canvas(n, image("UI/AlveoleChoisie", name=f"{n}_Cadre").at(-6, -6, w + 12, h + 12).states(Vide=dict(opacity=0), Survol=dict(opacity=0.45), Choisi=dict(opacity=1)),
                  image("UI/Cadre", opacity=0.92).at(0, 0, w, h),
                  image("UI/ICO_Ancre").at(20, 20, 30, 30), text("Titre", name=f"{n}_Nom").at(60, 14, 176, 42),
                  text("Corps", name=f"{n}_Texte", wrap=212).at(20, 66, 212, 120), text("Petit", name=f"{n}_Lieux", wrap=212, lines=3).at(20, 192, 212, 80),
                  text("Petit", "Moins cher ici", color=OR).at(20, 279, 200, 26), *[wares(k) for k in range(3)]).at(LEFT + i * 260, 300, w, h).hit()


def outside():
    return canvas("PageDehors", text("Titre", "Le marché se tient dans les villes", justify="center").at(368, 192, 800, 48),
                  text("Corps", name="Dehors_Texte", wrap=960, justify="center").at(288, 242, 960, 56), *[city(i) for i in range(CITIES)]).at(0, 0, 1536, 864).hidden()


def choice():
    """Colonne de droite : le compte et la raison prennent la hauteur de leur texte, la fiche a le reste et défile."""
    x, w = RIGHT, 324
    return canvas(
        "Droite", panel(x - 12, 190, w + 40, 514),
        column(None,
               overlay(None, detail("Fiche", w).align("fill", "fill"), peers(), text("Corps", name="Fiche_Vide", wrap=260, justify="center").align("center", "center").hidden()).grow(),
               column("Compte", image("UI/Filet", h=9).align("fill", "top").pad(0, 8, 0, 4), *[fact("Compte", i) for i in range(3)],
                      row(None, text("Section", name="Total_Nom").align("left", "center"), text("Section", name="Total_Valeur", overflow="ellipsis", justify="right").grow().align("fill", "center").pad(12, 0, 0, 0))).hidden(),
               text("Petit", name="Raison", wrap=w).hidden().states(Calme=dict(color=BRUME), Attention=dict(color=OR), Alerte=dict(color="#FFB39E"))).at(x + 8, 207, w, 470),
        button("Action_00").at(x + 10, 711, w - 4, 52)).at(0, 0, 1536, 864)


def build():
    body = [
        *tabs("Onglet", TABS, LEFT, 146, 180), canvas("Cherche", *search("Recherche", "Chercher…", RIGHT, 152, 340)).at(0, 0, 1536, 864),
        image("UI/ICO_Ancre").at(LEFT + 14, 112, 24, 24), line("Section", "Lieu_Nom", LEFT + 46, 107, 300), line("Petit", "Lieu_Texte", LEFT + 236, 753, 676, overflow="ellipsis", justify="right"),
        purse(1372, 113), buying(), counter(), selling(), mine(), workshop(), choice(), outside(),
        line("Petit", "Pied", LEFT + 36, 753, 200),
    ]
    return frame("Marche", "Marché", "UI/ICO_Balance", body, {
        "Onglet": TABS, "Rayon": AISLES, "Rarete": len(RARITIES), "Colonne": 5, "Vente": SALES, "Etal": SHELF, "Rachat": 36, "Genre": 2, "Mien": 42, "Bete": BEASTS, "Conseil": len(ADVICE),
        "Pair": PEERS, "Mienne": SALES, "Metier": 5, "Recette": RECIPES, "Matiere": 4, "Ville": CITIES, "CompteLigne": 3, "PlanLigne": 3})
