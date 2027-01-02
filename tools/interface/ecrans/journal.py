"""Journal de voyage : sommaire laqué, page de la quête, carte du lieu."""
from ..fiche import (ENCRE, IVOIRE, SEPIA, bar, canvas, column, field, hints, image, overlay,
                     row, screen, scroll, size, text)

ROWS, STEPS, TILES, TRAIL = 12, 6, 4, 40
ROW_H, LEFT, TOP, LIST_W = 34, 232, 188, 274
FAITE, DANGER = "#5A3B22", "#7E1F10"        # encres lisibles sur le parchemin, même en petit


def line(i):
    n = f"Ligne_{i:02}"
    section = canvas(
        f"{n}_Section",
        image(color="#D9A45A4D").at(0, 1, LIST_W, 1),
        image(color="#D9A45A4D").at(0, ROW_H - 1, LIST_W, 1),
        image("UI/ICO_Etoile", name=f"{n}_Icone").at(4, 3, 28, 28),
        overlay(None, text("Section", name=f"{n}_Nom").align("left", "center"), text("Petit", name=f"{n}_Compte").align("right", "center")).at(42, 0, LIST_W - 77, ROW_H),
        image("UI/ICO_Chevron", name=f"{n}_Chevron", turns=True).at(LIST_W - 23, 8, 18, 18)).at(0, 0, LIST_W, ROW_H)
    quest = canvas(
        f"{n}_Quete",
        image("UI/ICO_Losange", name=f"{n}_Suivie").at(2, 6, 22, 22),
        overlay(None, text("Ligne", name=f"{n}_Titre", overflow="ellipsis").align("fill", "center").states(
            Finie=dict(color="#C9C3B4"), Active=dict(color=IVOIRE), Ouverte=dict(color="#E8D9B8"),
            Pause=dict(color="#93A5A8"), Choisie=dict(color="#FFFFFF"))).at(26, 0, LIST_W - 50, ROW_H),
        image("UI/ICO_Cercle", name=f"{n}_Etat").at(LIST_W - 24, 6, 22, 22)).at(0, 0, LIST_W, ROW_H)
    return canvas(
        n,
        image("UI/Choix", name=f"{n}_Fond").at(-4, -2, LIST_W + 6, ROW_H + 4).states(
            Vide=dict(opacity=0), Survol=dict(image="UI/ChoixSurvol", opacity=1), Choisi=dict(image="UI/Choix", opacity=1),
            ChoisiLoin=dict(image="UI/Choix", opacity=0.6)),
        section, quest).at(LEFT, TOP + i * ROW_H, LIST_W, ROW_H).hit()


def summary():
    foot = TOP + ROWS * ROW_H + 6
    return [
        canvas("Liste").at(LEFT - 14, TOP - 6, LIST_W + 28, ROWS * ROW_H + 12).hit(),
        *[line(i) for i in range(ROWS)],
        text("Corps", name="Liste_Vide", wrap=250, justify="center").at(LEFT + 11, TOP + 90, 250, 120).hidden(),
        image("UI/Rail", name="Rail").at(LEFT + LIST_W + 5, TOP + 2, 6, ROWS * ROW_H - 4).hidden(),
        canvas(None, image("UI/Curseur", name="Curseur").at(0, 0, 12, 60).hidden()).at(LEFT + LIST_W + 2, TOP + 2, 12, ROWS * ROW_H - 4),
        image("UI/Champ").at(LEFT, foot, LIST_W - 42, 34),
        image("UI/ICO_Loupe").at(LEFT + 8, foot + 6, 22, 22),
        field("Recherche", "Petit", "Quête, lieu, personne", max=40).at(LEFT + 36, foot + 6, LIST_W - 88, 22),
        overlay("Historique", image("UI/Alveole", name="Historique_Fond").align("fill", "fill").states(
                    Normal=dict(image="UI/Alveole"), Vif=dict(image="UI/AlveoleLoin"), Actif=dict(image="UI/AlveoleChoisie")),
                image("UI/ICO_Coche", w=22, h=22).align("center", "center")).at(LEFT + LIST_W - 35, foot, 34, 34).hit(),
    ]


def step(i):
    n = f"Etape_{i:02}"
    return row(n,
               image("UI/Case", name=f"{n}_Case", w=24, h=24).align("left", "top").pad(2, 1, 12, 0).states(
                   Normal=dict(image="UI/Case"), Faite=dict(image="UI/CaseCochee")),
               text("EncreEtape", name=f"{n}_Texte", wrap=340).grow().align("fill", "center").states(
                   Normal=dict(color=ENCRE), Faite=dict(color=FAITE))).pad(0, 0, 0, 7)


def heading(name, wide):
    return row(None, text("EncreSection", name=name).align("left", "center"),
               image("UI/FiletEncre", h=14).grow().align("fill", "center").pad(12, 3, 0, 0), w=wide)


def tile(i):
    n = f"Butin_{i:02}"
    return size(94, 110, overlay(
        None, image("UI/Vignette").align("fill", "fill"),
        column(None, image("Icones/or", name=f"{n}_Icone", w=50, h=50).align("center", "top").pad(0, 6, 0, 0),
               text("Vignette", name=f"{n}_Nom", wrap=84, justify="center", lines=2).align("center", "top")).align("fill", "top")),
        name=n).hit().states(Normal=dict(scale=1), Vif=dict(scale=1.06)).pad(2, 0, 2, 0)


def page():
    x, w = 566, 392
    return [
        scroll("Page",
               column(None,
                      text("EncreTitre", name="Page_Titre", wrap=w - 14, justify="center").align("center", "top"),
                      image("UI/FiletTitre", h=16, w=300).align("center", "top").pad(0, 0, 14, 3),
                      row(None, text("EncrePetit", name="Page_Lieu", overflow="ellipsis", color=SEPIA).grow().align("left", "center"),
                          text("EncrePetit", name="Page_Niveau", color=SEPIA).align("right", "center").pad(8, 0, 0, 0)).pad(0, 0, 14, 6),
                      text("Encre", name="Page_Texte", wrap=w - 14).pad(0, 0, 0, 6),
                      row("Page_Note", image("UI/ICO_Pause", name="Page_Note_Icone", w=24, h=24).align("left", "center").pad(0, 0, 10, 0).states(
                              Calme=dict(image="UI/ICO_Pause", tint=SEPIA), Danger=dict(image="UI/ICO_Sac", tint=DANGER)),
                          text("EncreNote", name="Page_Note_Texte", wrap=w - 48).grow().align("fill", "center").states(
                              Calme=dict(color=SEPIA), Danger=dict(color=DANGER))).hidden().pad(0, 0, 14, 4),
                      column("Etapes", heading("Etapes_Nom", w - 14).pad(0, 0, 0, 7), *[step(i) for i in range(STEPS)]).pad(0, 4, 0, 0)), stick=True)
        .at(x, 178, w, 360),
        column("Butins", heading("Butins_Nom", w - 6).pad(0, 0, 0, 5),
               row(None, *[tile(i) for i in range(TILES)]).align("center", "top")).at(x, 541, w, 152),
        overlay("Suivre", image("UI/BoutonJade", name="Suivre_Fond").align("fill", "fill").states(
                    Normal=dict(image="UI/BoutonJade"), Actif=dict(image="UI/BoutonJade"), Vif=dict(image="UI/BoutonJadeVif"),
                    Eteint=dict(image="UI/BoutonJadeEteint"), EteintVif=dict(image="UI/BoutonJadeEteintVif")),
                row(None, image("UI/ICO_Souffle", w=30, h=30).align("center", "center").pad(0, 0, 12, 0),
                    text("Bouton", name="Suivre_Texte", shadow=True).align("center", "center").pad(0, 0, 0, 3)).align("center", "center"))
        .at(761 - 160, 697, 320, 52).hit(),
        text("EncreSection", name="Page_Vide", wrap=300, justify="center").at(612, 380, 300, 80).hidden(),
        overlay("Avis_Bloc", image("UI/Infobulle").align("fill", "fill"),
                text("Corps", name="Avis", wrap=560, justify="center", color="#FFD9A8").pad(26, 9, 26, 12).hidden()).hidden()._slot({"x": 768, "y": 776, "pivot": [0.5, 0.5]}),
    ]


def chart():
    mx, my, mw, mh = 1005, 200, 400, 432
    compass = canvas(None,
                     image("UI/BoussoleCarte").at(0, 0, 148, 148),
                     *[text("Cardinal", c, justify="center").at(x - 12, y - 11, 24, 20) for c, x, y in
                       (("N", 74, 15), ("E", 133, 74), ("S", 74, 133), ("O", 15, 74))]).at(1284, 586, 148, 148)
    ruler = canvas("Echelle",
                   bar("Echelle_Trait", None, 150, 2, color=ENCRE).at(0, 20, 150, 2),
                   image(color=ENCRE).at(-1, 14, 2, 14),
                   canvas("Echelle_Milieu", image(color=ENCRE).at(-1, 14, 2, 14),
                          text("EncreCarte", name="Echelle_Milieu_Texte", justify="center").at(-30, -10, 60, 24)).at(0, 0, 0, 0),
                   canvas("Echelle_Fin", image(color=ENCRE).at(-1, 14, 2, 14),
                          text("EncreCarte", name="Echelle_Fin_Texte", justify="center").at(-30, -10, 60, 24)).at(0, 0, 0, 0),
                   text("EncreCarte", "0", justify="center").at(-30, -10, 60, 24)).at(1042, 678, 160, 34)
    marks = canvas("Reperes",
                   *[image("UI/Point", name=f"Trace_{i:02}", w=8, h=8).center(0, 0).hidden() for i in range(TRAIL)],
                   image("UI/Repere", name="Repere", w=58, h=58).center(0, 0).hidden(),
                   image("UI/Cap", name="Cap", w=34, h=34, turns=True).center(0, 0).hidden()).at(mx, my, mw, mh)
    return [
        image("Cartes/orea_quay", name="Carte").at(mx, my, mw, mh).hit(),
        text("EncreSection", name="Carte_Vide", wrap=300, justify="center").at(mx + 50, my + 180, 300, 80).hidden(),
        image("UI/CadreCarte", name="CadreCarte").at(mx - 7, my - 7, mw + 14, mh + 14).states(
            Normal=dict(tint="#FFFFFF"), Vif=dict(tint="#D8FFF4")),
        marks,
        overlay("Cartouche", image("UI/Cartouche").align("fill", "fill"),
                row(None, image("UI/ICO_Ancre", w=22, h=22, tint=SEPIA).align("center", "center").pad(0, 0, 8, 0),
                    text("Cartouche", name="Cartouche_Texte").align("center", "center").pad(0, 0, 0, 2)).align("center", "center").pad(26, 8, 26, 8))
        ._slot({"x": mx + mw / 2, "y": my + 4, "pivot": [0.5, 0.5]}),
        compass, ruler,
    ]


def build():
    title = canvas(None,
                   image("UI/JournalTitre").at(5, 11, 590, 128),
                   text("Banniere", "Journal de voyage", justify="center", shadow=True).at(114, 49, 318, 54)).at(384, 40, 600, 150)
    model = canvas("Maquette",
                   image("UI/Livre", name="Livre").at(64, 88, 1408, 704),
                   *summary(), *page(), *chart(), title,
                   overlay("Fermer", image("UI/Touche").align("fill", "fill"), text("Croix", "×").align("center", "center").pad(0, 0, 0, 5))
                   .at(1440, 92, 40, 40).hit().states(Normal=dict(opacity=1)),
                   # La bulle d'un objet se place au-dessus de sa tuile.
                   canvas("Bulles", overlay("Bulle", image("UI/Infobulle").align("fill", "fill"),
                                            column(None, text("Ligne", name="Bulle_Nom", wrap=230),
                                                   text("Petit", name="Bulle_Genre").states(
                                                       common=dict(color="#D9E6E8"), uncommon=dict(color="#8FE0A8"), rare=dict(color="#7FC4F5"),
                                                       epic=dict(color="#CFA5F2"), legendary=dict(color="#F7C56B"), mythic=dict(color="#FF9C8A"))).pad(20, 12, 20, 14))
                          ._slot({"x": 200, "y": 110, "pivot": [0.5, 1]}).hidden()).at(562, 462, 400, 110),
                   hints())
    return screen("Journal", model, {"Table": dict(image="UI/Table", opacity=1), "Monde": dict(image="UI/Voile", opacity=1)},
                  pools={"Ligne": ROWS, "Etape": STEPS, "Butin": TILES, "Trace": TRAIL, "Aide": 6})
