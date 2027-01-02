"""Carte : ce qu'elle montre à gauche, la carte au milieu, la fiche du lieu choisi à droite."""
from ..fiche import IVOIRE, OR, bar, canvas, column, field, image, overlay, row, scroll, size, text
from ..pieces import button, fact, frame, panel, rail

LEFT, MAP_X, TOP, VIEW, RIGHT = 124, 436, 140, 608, 1076                  # VIEW : même côté que Atlas::kView
PINS, ROWS, FINDS, CRUMBS, LINES, KINDS = 48, 8, 4, 4, 5, 9


def chooser(name, *inside, h):
    """Ligne à choisir dans une liste. L'image porte sa lueur : elle déborde de la ligne."""
    return canvas(name, image("UI/Choix", name=f"{name}_Fond").at(-17, -16, (284 if name.startswith("Lieu") else 312) + 34, h + 32).states(
        Normale=dict(image="UI/ChoixSurvol", opacity=0.22), Vive=dict(image="UI/ChoixSurvol", opacity=1), Choisie=dict(image="UI/Choix", opacity=1)), *inside)


def left():
    out = [image("UI/Champ", name="Recherche_Fond").at(LEFT, TOP, 296, 36).states(Normal=dict(image="UI/Champ", opacity=0.85), Vif=dict(image="UI/ChampVif", opacity=1)),
           image("UI/ICO_Loupe").at(LEFT + 9, TOP + 7, 22, 22), field("Recherche", "Petit", "Chercher un lieu…", max=40).at(LEFT + 38, TOP + 7, 250, 22)]
    for i in range(KINDS):
        n = f"Filtre_{i:02}"
        out.append(overlay(n, image("UI/Touche", name=f"{n}_Fond").align("fill", "fill").states(
                               Normal=dict(image="UI/Touche", opacity=0.45), Vif=dict(image="UI/AlveoleChoisie", opacity=1), Choisi=dict(image="UI/Touche", opacity=1)),
                           row(None, image("UI/ICO_Etoile", name=f"{n}_Icone", w=20, h=20).align("center", "center").pad(0, 0, 4, 0).states(Normale=dict(opacity=1), Eteinte=dict(opacity=0.35)),
                               text("Vignette", name=f"{n}_Nom", shadow=True).align("center", "center").pad(0, 0, 0, 2).states(Normal=dict(color=IVOIRE), Eteint=dict(color="#8FA3A8")))
                           .align("center", "center")).at(LEFT + 99 * (i % 3), TOP + 46 + 39 * (i // 3), 98, 36).hit())
    out += [overlay(None, text("Section", name="Liste_Titre", shadow=True).align("left", "center")).at(LEFT + 2, TOP + 163, 200, 40),
            text("Petit", name="Liste_Nombre", justify="right").at(LEFT + 180, TOP + 175, 104, 22)]
    for i in range(ROWS):
        n = f"Lieu_{i:02}"
        out.append(chooser(n, image("UI/ICO_Etoile", name=f"{n}_Icone").at(10, 9, 28, 28),
                           text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(48, 0, 228, 25),
                           text("Vignette", name=f"{n}_Sous", overflow="ellipsis", color="#A9BDC2").at(48, 23, 228, 20), h=46).at(LEFT, TOP + 204 + 50 * i, 284, 46).hit())
    return [canvas("Lieu").at(LEFT, TOP + 200, 296, ROWS * 50 + 4).hit(), *out, *rail("Rail", LEFT + 286, TOP + 204, ROWS * 50 - 4),
            text("Corps", name="Liste_Vide", wrap=240, justify="center").at(LEFT + 22, TOP + 330, 240, 90).hidden()]


def pin(i):
    """44 points à toucher, dessin plus petit. Le nombre de lieux rangés dessous tient dans le coin."""
    n = f"Repere_{i:02}"
    return overlay(n, image("UI/Touche", name=f"{n}_Fond").align("fill", "fill").pad(5, 5, 5, 5).states(
                       Normale=dict(image="UI/Touche", opacity=1, scale=1), Petite=dict(image="UI/Touche", opacity=0.92, scale=0.72), Vive=dict(image="UI/Touche", opacity=1, scale=1.18),
                       Choisie=dict(image="UI/AlveoleChoisie", opacity=1, scale=1.42), Nu=dict(image="UI/Touche", opacity=0, scale=1)),
                   image("UI/ICO_Etoile", name=f"{n}_Icone").align("fill", "fill").pad(11, 11, 11, 11).states(Normale=dict(scale=1), Petite=dict(scale=0.76), Grande=dict(scale=2.1)),
                   overlay(f"{n}_Plus", image("UI/Touche").align("fill", "fill"),          # clair sur sombre, quelle que soit la carte dessous
                           text("Touche", name=f"{n}_Nombre", color=OR).align("center", "center").pad(7, 2, 7, 3)).align("right", "top").pad(0, -1, -3, 0).hidden()).at(0, 0, 44, 44, z=2).hidden().hit()


def label(i):
    n = f"Nom_{i:02}"
    return overlay(n, image("UI/Halo", tint="#04121B", opacity=0.9).align("fill", "fill").pad(-20, -9, -20, -9), image(color="#04121B80").align("fill", "fill"),
                   column(None, text("Vignette", name=f"{n}_Texte", justify="center").align("center", "top").states(Normal=dict(color=IVOIRE), Choisi=dict(color=OR)),
                          text("Vignette", name=f"{n}_Ligne", justify="center", color="#D3E2E2").align("center", "top").hidden()).pad(7, 1, 7, 3))._slot({"x": 0, "y": 0, "pivot": [0.5, 0], "z": 3}).hidden()


def chart():
    marks = [*(pin(i) for i in range(PINS)), *(label(i) for i in range(PINS)),
             canvas("Marque", image("UI/Halo", opacity=0.55, tint="#F7C56B").at(-32, -50, 64, 64), image("UI/ICO_Banniere").at(-17, -34, 34, 34)).at(0, 0, z=4).hidden(),
             canvas("Moi", image("UI/Halo", opacity=0.7, tint="#7CF5DA").at(-32, -32, 64, 64), image("UI/Cap", name="Moi_Cap", turns=True).at(-17, -17, 34, 34),
                    image("UI/ICO_Losange", name="Moi_Point").at(-15, -15, 30, 30).hidden()).at(0, 0, z=5).hidden(),
             canvas("Viseur", image("UI/ICO_Cercle").at(-24, -24, 48, 48), image("UI/ICO_Losange").at(-6, -6, 12, 12)).at(0, 0, z=6).hidden()]
    view = canvas("Carte_00", image(color="#0B2A30").at(0, 0, VIEW, VIEW), image("Cartes/monde", name="Carte_Image").at(0, 0, VIEW, VIEW),
                  text("Section", name="Carte_Vide", wrap=320, justify="center", shadow=True).at(144, 270, 320, 80).hidden(), *marks,
                  clip=True, explore=True).at(MAP_X, TOP, VIEW, VIEW).hit()
    crumbs = []
    for i in range(CRUMBS):
        n = f"Niveau_{i:02}"
        if i:
            crumbs.append(text("Section", "›", name=f"{n}_Vers", shadow=True).align("center", "center").pad(5, 0, 5, 4))
        crumbs.append(overlay(n, image("UI/Touche", name=f"{n}_Fond").align("fill", "fill").states(
                                  Normal=dict(image="UI/Touche", opacity=1, tint="#FFFFFF"), Vif=dict(image="UI/Touche", opacity=1, tint="#9FF5DF"), Choisi=dict(image="UI/Touche", opacity=1, tint="#FFFFFF")),
                              text("Petit", name=f"{n}_Nom", shadow=True).align("center", "center").pad(13, 3, 13, 6).states(Normal=dict(color="#C9D6D4"), Choisi=dict(color=OR))).hit())
    zoom = [overlay(f"Zoom_{n}", image("UI/Touche").align("fill", "fill"), inside.align("center", "center")).at(0, 48 * i, 44, 44).hit().states(Normal=dict(opacity=1), Eteint=dict(opacity=0.45))
            for i, (n, inside) in enumerate((("Plus", text("Croix", "+").pad(0, 0, 0, 5)), ("Moins", text("Croix", "−").pad(0, 0, 0, 5)), ("Moi", image("UI/Cap", w=24, h=24))))]
    over = canvas("Dessus",
                  row("Chemin", *crumbs).at(10, 10),
                  overlay("Regle", image("UI/Touche").align("fill", "fill"),
                          row(None, image("UI/ICO_Blason", name="Regle_Signe", w=20, h=20).align("center", "center").pad(0, 0, 7, 0), text("Vignette", name="Regle_Texte").align("center", "center")).pad(10, 3, 12, 5)).at(10, 52).hidden(),
                  canvas("Zoom", *zoom).at(556, 356, 44, 140),
                  canvas("Nord", image("UI/Halo", tint="#04121B", opacity=0.9).at(-14, -14, 120, 120), image("UI/ICO_Rose", name="Nord_Rose", turns=True).at(14, 14, 64, 64),
                         text("Cardinal", "N", name="Nord_Lettre", shadow=True).center(46, 11)).at(506, 504, 92, 92).hidden(),
                  canvas("Echelle", image(color="#04121B99", name="Echelle_Fond").at(0, 0, 176, 34), text("Vignette", name="Echelle_Texte", shadow=True).at(12, 1, 156, 20),
                         canvas("Echelle_Regle", bar("Echelle_Trait", None, 150, 3, color=IVOIRE).at(0, 5, 150, 3), image(color=IVOIRE).at(0, 0, 2, 8),
                                canvas("Echelle_Fin", image(color=IVOIRE).at(-1, 0, 2, 8)).at(0, 0, 0, 0)).at(12, 20, 150, 8)).at(12, 566, 176, 32).hidden()).at(MAP_X, TOP, VIEW, VIEW)
    border = image("UI/CadreCarte", name="Carte_Cadre").at(MAP_X - 9, TOP - 9, VIEW + 18, VIEW + 18).states(Normal=dict(tint="#FFFFFF"), Vif=dict(tint="#D8FFF4"))
    return [view, border, over]


def sheet():
    w = 324
    risk = [row(None, image("UI/ICO_Blason", name=f"Risque_{i:02}_Signe", w=24, h=24).align("left", "center").pad(2, 0, 10, 0),
                text("Petit", name=f"Risque_{i:02}_Texte", wrap=w - 42).align("left", "center").states(Calme=dict(color="#A9E6C0"), Danger=dict(color="#FFB39E"))).pad(0, 0, 0, 4) for i in range(2)]
    body = column(None,
                  row(None, size(52, 52, overlay(None, image("UI/Alveole").align("fill", "fill"), image("UI/ICO_Carte", name="Fiche_Icone").align("fill", "fill").pad(10, 10, 10, 10))),
                      column(None, text("Section", name="Fiche_Nom", wrap=w - 72, lines=2), text("Petit", name="Fiche_Genre", wrap=w - 72)).grow().align("fill", "center").pad(12, 0, 0, 0)),
                  image("UI/Filet", h=11).align("fill", "top").pad(0, 2, 0, 3),
                  column("Risque", *risk).pad(0, 0, 0, 3),
                  text("Corps", name="Fiche_Texte", wrap=w - 4).hidden().pad(0, 0, 0, 4),
                  *[fact("Fiche", i) for i in range(LINES)],
                  text("Petit", name="Fiche_Alerte", wrap=w - 4, color="#FFB39E").hidden())
    out = [panel(RIGHT - 18, TOP - 6, w + 36, VIEW + 12), scroll("Fiche", body).at(RIGHT, TOP + 6, w, 332),
           canvas("Trouve").at(RIGHT, TOP + 362, w, FINDS * 36).hit(),
           text("Petit", name="Trouve_Titre", color=OR).at(RIGHT + 2, TOP + 338, w, 22).hidden()]
    for i in range(FINDS):
        n = f"Trouve_{i:02}"
        out.append(chooser(n, image("UI/ICO_Etoile", name=f"{n}_Icone").at(7, 5, 22, 22), row(
            None, text("Petit", name=f"{n}_Nom", overflow="ellipsis").grow().align("fill", "center").pad(0, 0, 8, 0),
            text("Vignette", name=f"{n}_Valeur", color="#A9BDC2").align("right", "center")).at(36, 4, 268, 24), h=32).at(RIGHT, TOP + 362 + 36 * i, 312, 32).hit())
    return [*out, *rail("TrouveRail", RIGHT + 314, TOP + 362, FINDS * 36 - 4, bar=40),
            button("Action_00", style="Ligne").at(RIGHT + 4, TOP + 512, w - 8, 44), button("Action_01", style="Ligne").at(RIGHT + 4, TOP + 560, w - 8, 40)]


def build():
    return frame("Carte", "Carte", "UI/ICO_Carte", [*left(), *chart(), *sheet()],
                 {"Repere": PINS, "Nom": PINS, "Lieu": ROWS, "Trouve": FINDS, "Niveau": CRUMBS, "Filtre": KINDS, "Action": 2, "FicheLigne": LINES})
