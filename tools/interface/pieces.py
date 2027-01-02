"""Pièces communes aux écrans : fenêtre, cases, onglets, boutons, fiche d'objet, boîte de confirmation.

Les noms de widgets sont ceux qu'écrit native/interface/pieces.cpp. Un écran assemble ces pièces et n'en redessine aucune :
c'est ce qui garde le même aspect partout.
"""
from .fiche import (BRUME, CORAIL, IVOIRE, JADE, canvas, column, field, hints, image, node, overlay, row, screen, scroll, size, text)

FACTS = 8                       # même nombre que kFacts
RARITIES = {"common": "#D9E6E8", "uncommon": "#8FE0A8", "rare": "#7FC4F5", "epic": "#CFA5F2", "legendary": "#F7C56B", "mythic": "#FF9C8A"}
TAB = dict(Normal=dict(image="UI/Onglet", opacity=0.85), Vif=dict(image="UI/OngletVif", opacity=1), Choisi=dict(image="UI/OngletActif", opacity=1), ChoisiVif=dict(image="UI/OngletActifVif", opacity=1))
AT_REST = {"Table": dict(image="UI/Table", opacity=1), "Monde": dict(image="UI/Voile", opacity=1)}


def close(x=1400, y=96):
    return overlay("Fermer", image("UI/Touche").align("fill", "fill"), text("Croix", "×").align("center", "center").pad(0, 0, 0, 5)).at(x, y, 40, 40).hit()


def tile(prefix, i, side=72):
    """Case d'objet, écrite par draw_tile. À placer avec .at(x, y, side, side) : la case prend la taille de sa place.

    L'anneau du choix passe au-dessus de l'objet : le liseré d'un objet rare cacherait un fond simplement éclairé.
    """
    n, edge = f"{prefix}_{i:02}", round(side * .11)
    return overlay(
        n,
        image("UI/Alveole", name=f"{n}_Fond").align("fill", "fill").states(
            Normale=dict(image="UI/Alveole"), Vive=dict(image="UI/AlveoleChoisie"), Choisie=dict(image="UI/AlveoleChoisie"), ChoisieLoin=dict(image="UI/AlveoleLoin")),
        overlay(f"{n}_Contenu",
                image("Icones/or", name=f"{n}_Icone").align("fill", "fill").pad(edge, edge, edge, edge).states(Normale=dict(opacity=1), Eteinte=dict(opacity=0.38)),
                image("UI/Rarete_common", name=f"{n}_Rarete").align("fill", "fill").states(**{r: dict(image=f"UI/Rarete_{r}") for r in RARITIES}),
                text("Vignette", name=f"{n}_Nombre", shadow=True).align("right", "bottom").pad(0, 0, edge, edge - 3),
                image("UI/ICO_Coche", name=f"{n}_Marque", w=round(side * .3), h=round(side * .3)).align("left", "top").pad(edge - 4, edge - 4, 0, 0).hidden())
        .align("fill", "fill").hidden(),
        image("UI/AnneauLoin", name=f"{n}_Choix").align("fill", "fill").states(Loin=dict(image="UI/AnneauLoin"), Vif=dict(image="UI/Anneau")).hidden()).hit()


def grid(prefix, cols, rows, x, y, side=72, gap=8):
    """Cases placées dans un CanvasPanel. Le fond, du nom du groupe, reçoit la molette entre les cases."""
    step = side + gap
    return [canvas(prefix).at(x - gap, y - gap, cols * step + gap, rows * step + gap).hit(),
            *[tile(prefix, i, side).at(x + step * (i % cols), y + step * (i // cols), side, side) for i in range(cols * rows)]]


def rail(name, x, y, h, bar=60):
    """Barre de défilement, écrite par draw_rail(view, zone, name, h - bar)."""
    return [image("UI/Rail", name=name).at(x + 3, y, 6, h).hidden(),
            canvas(None, image("UI/Curseur", name=f"{name}_Curseur").at(0, 0, 12, bar).hidden()).at(x, y, 12, h)]


def button(name, label="", icon=None, style="Bouton"):
    """Bouton de jade, écrit par draw_button. À placer avec .at(x, y, largeur, 40 à 66)."""
    inside = [image(icon, w=26, h=26).align("center", "center").pad(0, 0, 10, 0)] if icon else []
    return overlay(name,
                   image("UI/BoutonJade", name=f"{name}_Fond").align("fill", "fill").states(
                       Normal=dict(image="UI/BoutonJade"), Vif=dict(image="UI/BoutonJadeVif"),
                       Eteint=dict(image="UI/BoutonJadeEteint"), EteintVif=dict(image="UI/BoutonJadeEteintVif")),
                   row(None, *inside, text(style, label, name=f"{name}_Texte", shadow=True).align("center", "center").pad(0, 0, 0, 3)).align("center", "center")).hit()


def quiet(name, label="", style="Bouton"):
    """Bouton discret, écrit par draw_quiet : pour revenir en arrière ou pour ce qui détruit, à côté du geste que l'on attend."""
    return overlay(name,
                   image("UI/Onglet", name=f"{name}_Fond").align("fill", "fill").states(
                       Normal=dict(image="UI/Onglet", opacity=1), Vif=dict(image="UI/OngletVif", opacity=1),
                       Eteint=dict(image="UI/Onglet", opacity=.45), EteintVif=dict(image="UI/OngletVif", opacity=.55)),
                   text(style, label, name=f"{name}_Texte", shadow=True).align("center", "center").pad(0, 0, 0, 3).states(Normal=dict(color=IVOIRE), Eteint=dict(color=BRUME))).hit()


def tabs(prefix, count, x, y, w, h=46, gap=4):
    """Rangée d'onglets, écrite par draw_tab. « Vif » dit où est la sélection, « Choisi » quel onglet est ouvert."""
    out = []
    for i in range(count):
        n = f"{prefix}_{i:02}"
        out.append(overlay(n, image("UI/Onglet", name=f"{n}_Fond").align("fill", "fill").states(**TAB),
                           row(None, image("UI/ICO_Sac", name=f"{n}_Icone", w=28, h=28).align("center", "center").pad(0, 0, 9, 0),
                               text("Ligne", name=f"{n}_Nom", shadow=True).align("center", "center").pad(0, 0, 0, 2)).align("center", "center"))
                   .at(x + i * (w + gap), y, w, h).hit())
    return out


def fact(name, i):
    n = f"{name}Ligne_{i:02}"
    return row(n, text("Petit", name=f"{n}_Nom").grow().align("left", "center"),
               text("Corps", name=f"{n}_Valeur").align("right", "center").states(
                   Egal=dict(color=IVOIRE), Plus=dict(color="#8FE0A8"), Moins=dict(color="#FF9C8A"))).pad(0, 0, 0, 3)


def detail(name, w, facts=FACTS):
    """Fiche d'objet, écrite par draw_detail. Colonne à placer dans un panneau ; défile si le texte est long."""
    if facts != FACTS:
        raise ValueError("Une fiche a toujours FACTS lignes : le C++ les écrit toutes")
    return scroll(name, column(
        None,
        row(None, size(84, 84, overlay(None, image("UI/Alveole").align("fill", "fill"), image("Icones/or", name=f"{name}_Icone").align("fill", "fill").pad(9, 9, 9, 9))),
            column(None, text("Section", name=f"{name}_Nom", wrap=w - 104),
                   text("Petit", name=f"{name}_Genre", wrap=w - 104).states(**{r: dict(color=c) for r, c in RARITIES.items()})).grow().align("fill", "center").pad(14, 0, 0, 0)),
        image("UI/Filet", h=11).align("fill", "top").pad(0, 8, 0, 8),
        *[fact(name, i) for i in range(FACTS)],
        text("Corps", name=f"{name}_Texte", wrap=w - 6).hidden().pad(0, 6, 0, 0),
        text("Petit", name=f"{name}_Alerte", wrap=w - 6, color="#FFB39E").hidden().pad(0, 6, 0, 0)), stick=True)


def search(name, hint, x, y, w):
    return [image("UI/Champ").at(x, y, w, 34), image("UI/ICO_Loupe").at(x + 8, y + 6, 22, 22), field(name, "Petit", hint, max=40).at(x + 36, y + 6, w - 46, 22)]


def purse(x, y, name="Bourse", icon="UI/ICO_Pieces"):
    """Somme d'or alignée à droite sur x : l'écran écrit <name>_Or."""
    return row(name, text("Section", name=f"{name}_Or").align("right", "center"), image(icon, w=28, h=28).align("center", "center").pad(8, 2, 0, 0))._slot({"x": x, "y": y, "pivot": [1, 0]})


def toggle(name):
    """Bascule : l'écran écrit le style Oui ou Non sur <name>_Etat."""
    return overlay(name, image("UI/Bascule", name=f"{name}_Etat").align("fill", "fill").states(Non=dict(image="UI/Bascule"), Oui=dict(image="UI/BasculeActive"))).hit()


def slider(name, w):
    """Réglette : l'écran écrit la valeur de <name>_Barre et la place de <name>_Bouton, de 0 à w - 24."""
    return canvas(name, image("UI/Jauge").at(0, 8, w, 14), node("ProgressBar", f"{name}_Barre", image="UI/JaugePleine", w=w - 8, h=8).at(4, 11, w - 8, 8),
                  image("UI/ICO_Losange", name=f"{name}_Bouton").at(0, 1, 28, 28), slider=True).hit()


def dialog():
    """Question posée par Board::confirm. Couvre tout l'écran : rien d'autre ne répond tant qu'elle est ouverte.

    La boîte grandit avec ses textes : une longue mise en garde en grands caractères ne passe jamais sous les boutons.
    """
    w, h = 560, 330
    amount = row("Dialogue_Quantite",
                 overlay("Dialogue_Moins", image("UI/Touche").align("fill", "fill"), text("Croix", "−").align("center", "center").pad(12, 0, 12, 4)).hit(),
                 overlay(None, image("UI/Champ", name="Dialogue_Nombre_Fond", w=170, h=42).align("center", "center").states(Normal=dict(image="UI/Champ", opacity=0.8), Vif=dict(image="UI/ChampVif", opacity=1)),
                         size(150, 30, field("Dialogue_Nombre", "Section", "", max=14, justify="center")).align("center", "center")).pad(10, 0, 10, 0),
                 overlay("Dialogue_Plus", image("UI/Touche").align("fill", "fill"), text("Croix", "+").align("center", "center").pad(12, 0, 12, 4)).hit()).align("center", "top").pad(0, 12, 0, 0)
    body = column(None, text("Titre", name="Dialogue_Titre", wrap=w - 80, justify="center").align("center", "top"),
                  image("UI/Filet", w=352, h=11).align("center", "top").pad(0, 4, 0, 6),
                  text("Corps", name="Dialogue_Texte", wrap=w - 90, justify="center").align("center", "top"),
                  amount, text("Corps", name="Dialogue_Note", wrap=w - 90, justify="center", color="#F5DCAE").align("center", "top").pad(0, 10, 0, 0))
    answers = row(None, size(236, 52, button("Dialogue_Non", "Annuler")).pad(0, 0, 12, 0), size(236, 52, button("Dialogue_Oui", "Confirmer")))
    box = overlay("Dialogue_Boite", image("UI/Fenetre").align("fill", "fill"), image(w=w, h=h, opacity=0).align("left", "top"),       # la seconde image, invisible, donne la plus petite taille
                  body.align("fill", "top").pad(40, 34, 40, 104), answers.align("center", "bottom").pad(0, 0, 0, 32))
    return canvas("Dialogue", image(color="#02060ACC").at(-2000, -2000, 5536, 4864), box.center(768, 432)).at(0, 0, 1536, 864, z=50).hit().hidden()


def notice(y=770):
    return overlay("Avis_Bloc", text("Corps", name="Avis", wrap=1180, justify="center", shadow=True, color="#FFD9A8").hidden())._slot({"x": 768, "y": y, "pivot": [0.5, 0.5]})


def panel(x, y, w, h, opacity=0.92):
    """Sous-panneau étirable, pour grouper une fiche ou une liste dans la fenêtre."""
    return image("UI/Cadre", opacity=opacity).at(x, y, w, h)


def frame(name, title, icon, body, pools, x=96, y=92, w=1344, h=704, backdrop=None, avis=770):
    """Écran entier : fenêtre laquée, bannière de titre, croix, avis, confirmation, rappel des touches."""
    model = canvas("Maquette", image("UI/Fenetre").at(x, y, w, h),
                   *body,
                   canvas(None, image("UI/FenetreTitre").at(0, 0, 460, 84), image(icon).at(86, 19, 42, 42),       # l'icône dans son médaillon
                          text("Section" if len(title) > 18 else "Titre" if len(title) > 17 else "Banniere", title, shadow=True)._slot({"x": 272, "y": 38, "pivot": [0.5, 0.5]})).at(768 - 230, y - 44, 460, 84),
                   close(x + w - 52, y + 12), notice(avis), hints(), dialog())
    return screen(name, model, backdrop or AT_REST, {**pools, "Aide": 6})
