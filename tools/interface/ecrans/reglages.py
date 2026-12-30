"""Réglages : trois colonnes, du choix d'ensemble au détail, et à droite ce que fait la ligne choisie.

Les lignes, les groupes et les commandes viennent de design/interface/tables/reglages.json ; le C++ en écrit les noms et les valeurs.
"""
from ..fiche import BRUME, IVOIRE, JADE, OR, bar, canvas, column, image, overlay, text
from ..pieces import button, detail, frame, panel, slider, tabs, toggle
from ..reglages import ROWS, layout, load

TABS, PROFILES, CARDS = 5, 5, 3
X, W, TOP, BODY = (124, 556, 988), 408, 202, 236              # trois colonnes de même largeur : une par page sur un téléphone tenu droit
ROW, CARD, ACT = 40, 176, 32
DIM = dict(color="#93A5A8")
CORAL = "#FFB39E"


def heading(label, x, y, name=None):
    return [text("Section", label, name=name, shadow=True).at(x, y, 220, 30), image("UI/Filet").at(x, y + 27, W, 9)]


def glow(name, x, y, w, h):
    """Fond d'une ligne ou d'une carte : éclat de la ligne choisie, plus léger au survol."""
    return image("UI/Choix", name=f"{name}_Fond").at(x, y, w, h)


def control(prefix, i, x, y, w):
    """Les trois façons de régler une ligne ; le C++ n'en montre qu'une."""
    n = f"{prefix}_{i:02}"

    def arrow(side, ax):
        a = f"{prefix}{side}_{i:02}"
        return overlay(a, image("UI/ICO_Chevron", name=f"{a}_Fleche", w=18, h=18, turns=True).align("center", "center").states(
            Normal=dict(opacity=0.85), Vif=dict(opacity=1), Eteint=dict(opacity=0.2))).at(ax, 0, 34, 34).hit()
    look = dict(Normal=dict(color=IVOIRE), Eteint=DIM)
    return [
        canvas(f"{n}_Choix", image("UI/Champ").at(0, 0, w, 34), arrow("Moins", 1), arrow("Plus", w - 35),
               overlay(None, text("Corps", name=f"{n}_Valeur", shadow=True).align("center", "center").pad(0, 0, 0, 2).states(**look)).at(35, 0, w - 70, 32),
               bar(f"{n}_Niveau", None, w - 84, 2, color=JADE).at(42, 28, w - 84, 2).hidden()).at(x, y, w, 34),
        canvas(f"{n}_Reglette", slider(f"{prefix}Barre_{i:02}", w - 74).at(0, 2, w - 74, 30),
               text("Corps", name=f"{n}_Mesure", justify="right", shadow=True).at(w - 74, 4, 70, 26).states(**look)).at(x, y, w, 34).hidden(),
        canvas(f"{n}_Bascule", toggle(f"{prefix}Bascule_{i:02}").at(0, 0, 72, 36),
               text("Corps", name=f"{n}_Mot", shadow=True).at(80, 5, 90, 26).states(**look)).at(x, y, 180, 36).hidden(),
    ]


def line(prefix, i, x, y):
    n = f"{prefix}_{i:02}"
    return canvas(n, glow(n, -12, -5, W + 24, ROW + 6).states(
                      Normal=dict(opacity=0), Survol=dict(image="UI/ChoixSurvol", opacity=1), Choisi=dict(image="UI/Choix", opacity=1), ChoisiLoin=dict(image="UI/Choix", opacity=0.5)),
                  image("UI/ICO_Losange", name=f"{n}_Marque").at(0, 11, 14, 14).hidden(),
                  text("Corps", name=f"{n}_Nom", shadow=True).at(18, 5, 154, 26).states(Normal=dict(color=IVOIRE), Eteint=DIM),
                  *control(prefix, i, 172, 1, 232)).at(x, y, W, 36).hit()


def card(prefix, i, x, y):
    n, h = f"{prefix}_{i:02}", CARD - 10
    return canvas(n, image("UI/PanneauFin").at(0, 0, W, h),
                  glow(n, -4, -4, W + 8, h + 8).states(
                      Normal=dict(opacity=0), Survol=dict(image="UI/ChoixSurvol", opacity=0.7), Choisi=dict(image="UI/ChoixSurvol", opacity=1), ChoisiLoin=dict(image="UI/ChoixSurvol", opacity=0.5)),
                  text("Section", name=f"{n}_Nom", shadow=True).at(24, 16, W - 80, 32).states(Normal=dict(color=OR), Eteint=DIM),
                  image("UI/ICO_Losange", name=f"{n}_Marque").at(W - 40, 22, 18, 18).hidden(),
                  text("Petit", name=f"{n}_Aide", wrap=W - 48).at(24, 48, W - 48, 62),
                  *control(prefix, i, 24, 118, W - 48)).at(x, y, W, h).hit()


def profile(i):
    n, h = f"Profil_{i:02}", 98
    return canvas(n, image("UI/PanneauFin", name=f"{n}_Fond").at(-4, -4, W + 8, h + 8).states(
                      Normal=dict(image="UI/PanneauFin", opacity=1), Vif=dict(image="UI/ChoixSurvol", opacity=1),
                      Choisi=dict(image="UI/Choix", opacity=0.72), ChoisiVif=dict(image="UI/Choix", opacity=1)),
                  text("Section", name=f"{n}_Nom", shadow=True).at(24, 10, 150, 32),
                  text("Petit", name=f"{n}_Etat", justify="right", shadow=True, color=IVOIRE).at(174, 15, 176, 24),
                  image("UI/ICO_Coche", name=f"{n}_Coche").at(W - 52, 12, 28, 28).hidden(),
                  text("Petit", name=f"{n}_Texte", wrap=W - 48).at(24, 42, W - 48, 46)).at(X[0], BODY + i * 106, W, h).hit()


def picture():
    split = BODY + ROWS["image"][0] * ROW + 14
    return canvas("PageImage", *heading("Profil d’ensemble", X[0], TOP), *[profile(i) for i in range(PROFILES)],
                  *heading("Détail", X[1], TOP), *[line("Detail", i, X[1], BODY + 2 + i * ROW) for i in range(ROWS["image"][0])],
                  *heading("Affichage", X[1], split), *[line("Ecran", i, X[1], split + 36 + i * ROW) for i in range(ROWS["image"][1])],
                  text("Petit", name="Machine", justify="center").at(X[1], split + 36 + ROWS["image"][1] * ROW + 4, W, 22).hidden()).at(0, 0, 1536, 864)


def cards():
    return canvas("PageListe", *heading("", X[0], TOP, "TitreG"), *heading("", X[1], TOP, "TitreD"),
                  *[card("OptionG", i, X[0], BODY + 2 + i * CARD) for i in range(CARDS)], *[card("OptionD", i, X[1], BODY + 2 + i * CARD) for i in range(CARDS)]).at(0, 0, 1536, 864).hidden()


def key_cell(name, x, y):
    return overlay(name,
                   image("UI/Touche", name=f"{name}_Fond").align("fill", "fill").states(
                       Normal=dict(image="UI/Touche", opacity=1), Vide=dict(image="UI/Touche", opacity=0.35), Vif=dict(image="UI/Choix", opacity=1)),
                   text("Touche", name=f"{name}_Texte", shadow=True).align("center", "center").pad(0, 0, 0, 2).states(
                       Normal=dict(color=OR), Vide=DIM, Fixe=DIM, Conflit=dict(color=CORAL))).at(x, y, 106, 28).hit()


def commands():
    out = []
    for c, groups in enumerate(layout(load(), "commandes")):
        zone, x, y, i = "ActeG" if c == 0 else "ActeD", X[c], TOP, 0
        for k, (group, rows) in enumerate(groups):
            out += [text("Section", group["nom"], shadow=True).at(x, y, 180, 30), image("UI/Filet").at(x, y + 26, W, 9)]
            if k == 0:
                out += [text("Vignette", "Touche", justify="center", color=BRUME).at(x + 190, y + 6, 106, 20), text("Vignette", "Manette", justify="center", color=BRUME).at(x + 302, y + 6, 106, 20)]
            y += 35
            for _ in rows:
                out += [text("Corps", name=f"Nom{zone}_{i:02}", shadow=True).at(x + 4, y + 2, 184, 26).states(Normal=dict(color=BRUME), Choisi=dict(color="#FFFFFF")),
                        key_cell(f"{zone}_{2 * i:02}", x + 190, y), key_cell(f"{zone}_{2 * i + 1:02}", x + 302, y)]
                y += ACT
                i += 1
            y += 1
        if y > 768:
            raise ValueError(f"Colonne {c} des commandes trop haute : {y}")
    return canvas("PageCommandes", *out).at(0, 0, 1536, 864).hidden()


def side():
    x, w = X[2], W + 16
    return [
        panel(x - 12, TOP - 4, w + 24, 452),
        detail("Fiche", w - 40).at(x + 20, TOP + 20, w - 40, 404),
        canvas("Apercu",
               image("UI/Infobulle", name="Apercu_Fond").at(0, 0, w - 24, 104).states(Normal=dict(opacity=0.7), Grand=dict(opacity=1)),
               overlay("Apercu_Normal", text("Corps", name="Apercu_Normal_Texte", wrap=w - 76, justify="center", shadow=True).align("center", "center")).at(20, 8, w - 64, 86),
               overlay("Apercu_Grand", text("Section", name="Apercu_Grand_Texte", wrap=w - 70, justify="center", shadow=True, color="#FFFFFF").align("center", "center")).at(16, 4, w - 56, 94).hidden()
               ).at(x + 12, TOP + 332, w - 24, 104).hidden(),
        button("Defaut_00", style="Ligne").at(x + 16, 660, w - 32, 44).hidden(),
        button("Retablir_00").at(x + 16, 712, w - 32, 54),
    ]


def capture():
    """Attente d'une touche. Couvre tout l'écran, comme la confirmation."""
    w, h = 560, 330
    return canvas("Capture", image(color="#02060ACC").at(-2000, -2000, 5536, 4864),
                  canvas(None, image("UI/Fenetre").at(0, 0, w, h),
                         column(None, text("Titre", name="Capture_Titre", justify="center").align("center", "top"),
                                image("UI/Filet", w=352, h=11).align("center", "top").pad(0, 4, 0, 6),
                                text("Corps", name="Capture_Texte", wrap=w - 90, justify="center").align("center", "top")).at(40, 30, w - 80, 116),
                         image("UI/ICO_Clavier", name="Capture_Icone").at(128, 148, 52, 52),
                         overlay(None, image("UI/Touche").align("fill", "fill"), text("Ligne", name="Capture_Touche", shadow=True, color=OR).align("center", "center").pad(0, 0, 0, 3)).at(196, 152, 200, 44),
                         text("Corps", name="Capture_Avis", justify="center", wrap=w - 60).at(30, 206, w - 60, 28).states(Normal=dict(color=BRUME), Refus=dict(color=CORAL)),
                         button("Capture_Annuler").at(38, h - 84, 236, 52), button("Capture_Vider").at(w - 274, h - 84, 236, 52)).at((1536 - w) / 2, (864 - h) / 2, w, h)
                  ).at(0, 0, 1536, 864, z=40).hit().hidden()


def build():
    rows = [sum(len(r) for _, r in c) for c in layout(load(), "commandes")]
    body = [*tabs("Onglet", TABS, X[0], 146, 210), picture(), cards(), commands(), *side(),
            text("Corps", "Le jeu n’a pas encore donné ses réglages.", name="Vide", wrap=380, justify="center").at(580, 400, 380, 60).hidden(), capture()]
    return frame("Reglages", "Réglages", "UI/ICO_Engrenage", body,
                 {"Onglet": TABS, "Profil": PROFILES, "Detail": ROWS["image"][0], "Ecran": ROWS["image"][1], "OptionG": CARDS, "OptionD": CARDS, "ActeG": 2 * rows[0], "ActeD": 2 * rows[1]})
