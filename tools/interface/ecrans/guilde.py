"""Guilde : cinq onglets sur trois colonnes, une par page de téléphone. À gauche qui ou quoi, à droite la fiche et ses gestes."""
from ..fiche import BRUME, IVOIRE, bar, canvas, field, image, overlay, row, text, walk
from ..pieces import button, detail, frame, grid, panel, purse, rail, tabs, toggle

TABS, ROWS, PEOPLE, ACTIONS, TILLS, REQUESTS, COLS, LINES, MOVES, MODES = 5, 9, 8, 4, 3, 3, 5, 4, 9, 3
A, B, C, W = 144, 576, 1008, 372                               # bord gauche et largeur utile des trois colonnes
WIDE = B + W - A                                                # le tableau occupe les deux premières
TOP, BAR, ROW, MAN, ASK, MOVE, MODE = 254, 696, 46, 54, 46, 52, 46   # BAR : rangée de boutons au bas des panneaux
GENS = TOP + 10                                                 # le halo de la première ligne reste sous le titre
HEAD = 218                                                      # haut des titres de panneau
REFUS = "#FFB39E"


def view(name, *children):
    """Ce qui se montre ou se cache d'un bloc quand on change d'onglet."""
    return canvas(name, *children).at(0, 0, 1536, 864).hidden()


def column(x, h=552, y=206, w=W):
    return panel(x - 26, y, w + 52, h)


def back(n, w, h):
    """Surlignage d'une ligne, sous le pointeur ou choisie. Une liste qui défile donne w - 8 : la pointe reste à gauche du curseur."""
    return image("UI/Choix", name=f"{n}_Fond").at(-6, -2, w + 10, h + 4).states(
        Vide=dict(opacity=0), Survol=dict(image="UI/ChoixSurvol", opacity=1), Choisi=dict(image="UI/Choix", opacity=1), ChoisiLoin=dict(image="UI/Choix", opacity=0.6))


def deed(name, x, y):
    """Un geste : son bouton, et à droite ce qu'il fait ou la raison de ne pas pouvoir."""
    return canvas(f"{name}_Rang", button(name, style="Ligne").at(0, 0, 168, 42), overlay(None,
                  text("Petit", name=f"{name}_Note", wrap=194, lines=2).align("left", "center").states(Normal=dict(color=BRUME), Refus=dict(color=REFUS))).at(178, 0, 194, 42)).at(x, y, W, 42)


def person(i):
    n, w = f"Proche_{i:02}", W
    return canvas(n, back(n, w - 8, MAN - 6),
                  image("UI/ICO_Groupe", name=f"{n}_Icone").at(4, 9, 30, 30),
                  text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(44, 0, 186, 30), text("Petit", name=f"{n}_Note", overflow="ellipsis").at(44, 24, w - 56, 26),
                  text("Petit", name=f"{n}_Etat", justify="right", overflow="ellipsis").at(w - 138, 3, 118, 26).states(Normal=dict(color=BRUME), Vif=dict(color="#8FE0A8"), Alerte=dict(color=REFUS)),
                  canvas(f"{n}_Jauge", image("UI/Jauge").at(0, 0, 92, 12), bar(f"{n}_Volume", "UI/JaugePleine", 86, 6).at(3, 3, 86, 6)).at(w - 112, 30, 92, 12).hidden()
                  ).at(A, GENS + i * MAN, w, MAN - 6).hit()


def people():
    return view("VueGens", column(A), text("Section", name="Gens_Titre").at(A + 6, HEAD, 220, 38), text("Petit", name="Gens_Compte", justify="right").at(A + 222, HEAD + 6, 144, 22),
                canvas("Proche").at(A - 6, GENS - 6, W, PEOPLE * MAN + 6).hit(), *[person(i) for i in range(PEOPLE)],
                *rail("RailGens", A + W + 5, GENS, PEOPLE * MAN),
                text("Corps", name="Gens_Vide", wrap=320, justify="center").at(A + 26, GENS + 110, 320, 150).hidden())


def line(i):
    n, w = f"Ligne_{i:02}", WIDE
    return canvas(n, back(n, w - 8, ROW - 5),
                  image("UI/ICO_Blason", name=f"{n}_Icone").at(4, 6, 28, 28), text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(42, 7, 262, 30),
                  text("Corps", name=f"{n}_A", overflow="ellipsis").at(312, 8, 112, 30), text("Corps", name=f"{n}_B", overflow="ellipsis").at(432, 8, 180, 30),
                  text("Petit", name=f"{n}_C", overflow="ellipsis").at(622, 9, 178, 26)).at(A, TOP + i * ROW, w, ROW - 5).hit()


def table():
    return view("VueTable", column(A, w=WIDE),
                *[text("Petit", name=f"Colonne_{i:02}").at(A + x, 217, w, 26) for i, (x, w) in enumerate(((42, 262), (312, 112), (432, 180), (622, 178)))],
                image("UI/Filet").at(A, 239, WIDE, 9),
                canvas("Ligne").at(A - 6, TOP - 4, WIDE + 12, ROWS * ROW + 4).hit(), *[line(i) for i in range(ROWS)],
                *rail("RailTable", A + WIDE + 5, TOP, ROWS * ROW - 8),
                text("Corps", name="Table_Vide", wrap=420, justify="center").at(A + 192, TOP + 150, 420, 100).hidden(),
                image("UI/Filet").at(A, 676, WIDE, 9), text("Corps", name="Table_Pied", wrap=WIDE - 12).at(A + 6, 704, WIDE - 12, 26).hidden(), deed("Partir_00", B, BAR))


def naming():
    """Écrire un nom : inviter dans la guilde, ou trouver une personne pour couper sa voix."""
    return view("VueNommer", canvas("Nom_Champ", image("UI/Champ").at(0, 0, 196, 42), field("Nom", "Corps", "Nom exact", max=40).at(20, 9, 162, 26)).at(A, BAR, 196, 42),
                overlay(None, text("Petit", name="Nommer_00_Note", wrap=190, lines=2, color=REFUS).align("left", "center").hidden()).at(A, BAR, 190, 42),
                button("Nommer_00", style="Ligne").at(A + 204, BAR, 168, 42))


def card():
    return view("VueFiche", column(C), detail("Carte", W).at(C, 225, W, 326),
                *[deed(f"Action_{i:02}", C, 552 + 48 * i) for i in range(ACTIONS)])


def switch(name, label, x, y, h=44, note=False):
    """Bascule avec son nom : toute la ligne répond."""
    return canvas(f"{name}_Rang", back(name, W, h), text("Ligne", label).at(8, 2 if note else 9, 270, 26),
                  *([text("Petit", name=f"{name}_Note", overflow="ellipsis").at(8, 27, 276, 26)] if note else []),
                  toggle(name).at(W - 84, (h - 36) // 2, 76, 36)).at(x, y, W, h).hit()


def truce():
    out = []
    for i, (x, title) in enumerate(((B, "Entre équipiers"), (C, "Entre membres de la guilde"))):
        n = f"Treve_{i:02}"
        out += [column(x, 308), text("Section", title, justify="center").at(x, HEAD, W, 38), image("UI/ICO_Blason", name=f"{n}_Icone").at(x + W // 2 - 30, 253, 60, 60),
                text("Titre", name=f"{n}_Dit", justify="center").at(x, 311, W, 48).states(Normal=dict(color="#8FE0A8"), Attente=dict(color="#F5DCAE"), Ouvert=dict(color=REFUS)),
                text("Corps", name=f"{n}_Detail", wrap=W - 16, justify="center").at(x + 8, 357, W - 16, 90), switch(n, "Autoriser les dégâts", x, 448)]
    return view("VueTreve", *out, column(B, 236, 522, C + W - B),
                text("Section", "La règle").at(B + 6, 534, W - 6, 38), text("Corps", name="Treve_Regle", wrap=W - 6).at(B + 6, 566, W - 6, 178),
                text("Section", name="Zone_Nom", overflow="ellipsis").at(C + 6, 534, W - 12, 38), text("Corps", name="Zone_Regle", wrap=W - 12).at(C + 6, 566, W - 12, 178))


def request(i):
    n, w = f"Demande_{i:02}", W
    return canvas(n, back(n, w - 8, ASK - 4), image("UI/ICO_Plume", name=f"{n}_Icone").at(4, 7, 28, 28),
                  text("Corps", name=f"{n}_Nom", overflow="ellipsis").at(42, -3, 200, 29), text("Petit", name=f"{n}_Note", overflow="ellipsis").at(42, 20, 220, 26),
                  text("Ligne", name=f"{n}_Or", justify="right").at(w - 136, 8, 116, 26)).at(A, 496 + i * ASK, w, ASK - 4).hit()


def move(i):
    n, w = f"Ecrit_{i:02}", W
    return canvas(n, back(n, w - 8, MOVE - 6), image("UI/ICO_Pieces", name=f"{n}_Icone").at(4, 8, 30, 30),
                  text("Corps", name=f"{n}_Nom", overflow="ellipsis").at(44, 0, 204, 29), text("Petit", name=f"{n}_Note", overflow="ellipsis").at(44, 24, w - 48, 26),
                  text("Ligne", name=f"{n}_Nombre", justify="right").at(w - 122, -1, 110, 26).states(Egal=dict(color=IVOIRE), Plus=dict(color="#8FE0A8"), Moins=dict(color="#FF9C8A"))
                  ).at(C, TOP + i * MOVE, w, MOVE - 6).hit()


def treasury():
    return view("VueTresor", column(A), column(B), column(C),
                text("Section", "Trésor").at(A + 6, HEAD, 120, 38), text("Petit", name="Tresor_Garde", justify="right").at(A + 130, HEAD + 6, 236, 22),
                row(None, image("UI/ICO_Pieces", w=34, h=34).align("center", "center").pad(0, 4, 10, 0), text("Banniere", name="Tresor_Or").align("left", "center"),
                    text("Petit", name="Tresor_Route", justify="right", overflow="ellipsis").grow().align("fill", "center").pad(10, 4, 6, 0)).at(A, 253, W, 46),
                *[deed(f"Caisse_{i:02}", A, 302 + 48 * i) for i in range(TILLS)],
                image("UI/Filet").at(A, 449, W, 9), text("Section", "Demandes de retrait").at(A + 6, 458, 250, 38), text("Petit", name="Demande_Compte", justify="right").at(A + 258, 464, 108, 22),
                canvas("Demande").at(A - 6, 492, W, REQUESTS * ASK + 2).hit(), *[request(i) for i in range(REQUESTS)], *rail("RailDemandes", A + W + 5, 496, REQUESTS * ASK - 6, 40),
                text("Corps", name="Demande_Vide", wrap=340, justify="center").at(A + 16, 528, 340, 76).hidden(),
                *[deed(f"Signer_{i:02}", A, 648 + 48 * i) for i in range(2)],
                text("Section", "Coffre de la guilde").at(B + 6, HEAD, W - 6, 38), *[image("UI/ChoixSurvol", name=f"Rayon_{i:02}_Halo").at(B + 190 * i - 4, 253, 190, 40).states(Vide=dict(opacity=0), Vif=dict(opacity=1)) for i in range(2)],
                *tabs("Rayon", 2, B, 255, 182, 36, 8),
                *grid("Case", COLS, LINES, B, 296, 68, 8), *rail("RailCoffre", B + W + 5, 296, 296),
                text("Corps", name="Coffre_Vide", wrap=300, justify="center").at(B + 36, 410, 300, 80).hidden(),
                text("Ligne", name="Choisi_Nom", overflow="ellipsis").at(B + 6, 597, W - 6, 30), text("Petit", name="Choisi_Genre", overflow="ellipsis").at(B + 6, 621, W - 6, 26),
                deed("Objet_00", B, 648), deed("Banque_00", B, 696),
                text("Section", "Journal").at(C + 6, HEAD, 200, 38), canvas("Ecrit").at(C - 6, TOP - 4, W, MOVES * MOVE).hit(), *[move(i) for i in range(MOVES)],
                *rail("RailJournal", C + W + 5, TOP, MOVES * MOVE - 8), text("Corps", name="Journal_Vide", wrap=300, justify="center").at(C + 36, 400, 300, 80).hidden())


def mode(i):
    n = f"Mode_{i:02}"
    return canvas(n, back(n, W, MODE - 4), image("UI/ICO_Cercle", name=f"{n}_Marque").at(6, 9, 24, 24), text("Ligne", name=f"{n}_Nom").at(42, 7, 120, 26),
                  text("Corps", name=f"{n}_Portee", justify="right", overflow="ellipsis").at(170, 8, W - 182, 30).states(Normal=dict(color=IVOIRE), Refus=dict(color=REFUS))
                  ).at(B, 410 + i * MODE, W, MODE - 4).hit()


def voices():
    return view("VueVoix", column(B), text("Section", "Ta voix").at(B + 6, HEAD, W - 6, 38),
                switch("Reglage_00", "Voix de proximité", B, 250, 54, True), switch("Reglage_01", "Avec les adversaires aussi", B, 308, 54, True),
                image("UI/Filet").at(B, 367, W, 9), text("Section", "Portée").at(B + 6, 375, W - 6, 38), *[mode(i) for i in range(MODES)],
                image("UI/Filet").at(B, 553, W, 9),
                row(None, image("UI/ICO_Micro", w=30, h=30).align("center", "top").pad(0, 2, 10, 0), text("Corps", name="Voix_Etat", wrap=326).grow()).at(B, 567, W, 90),
                text("Petit", name="Voix_Regle", wrap=W - 12).at(B + 6, 662, W - 12, 82))


def founding():
    return view("VueFonder", column(B), text("Section", "Fonder une guilde").at(B + 6, HEAD, W - 6, 38),
                image("UI/ICO_Banniere").at(B + W // 2 - 48, 262, 96, 96), text("Corps", name="Fonder_Texte", wrap=W - 20, justify="center").at(B + 10, 372, W - 20, 124),
                text("Petit", name="Fonder_Regle").at(B + 6, 512, W - 6, 22), image("UI/Champ").at(B, 538, W, 44), field("NomGuilde", "Ligne", "Nom de la guilde", max=24).at(B + 22, 547, W - 44, 28),
                deed("Fonder_00", B, 600))


def roomy(screen):
    """À 130 % : la raison d'une règle tient sur une ligne, et une question montre deux lignes, un nombre et sa note au-dessus des boutons."""
    named = {w.get("name"): w for w, _ in walk(screen["root"])}
    named["Avis"]["wrap"] = 1180
    window = named["Dialogue"]["children"][1].at(488, 247, 560, 370)
    for piece, place in zip(window["children"], ((0, 0, 560, 370), (40, 34, 480, 260), (38, 286, 236, 52), (286, 286, 236, 52))):
        piece.at(*place)
    return screen


def build():
    body = [
        *tabs("Onglet", TABS, 118, 146, 160),
        text("Section", name="Entete_Nom", justify="right", overflow="ellipsis").at(946, 147, 426, 36), text("Petit", name="Entete_Ligne", justify="right", overflow="ellipsis").at(946, 177, 426, 26),
        purse(1372, 113),
        people(), table(), naming(), card(), truce(), treasury(), voices(), founding(),
    ]
    return roomy(frame("Guilde", "Guilde", "UI/ICO_Blason", body, {
        "Onglet": TABS, "Ligne": ROWS, "Proche": PEOPLE, "Action": ACTIONS, "Caisse": TILLS, "Demande": REQUESTS, "Signer": 2, "Rayon": 2, "Case": COLS * LINES,
        "Ecrit": MOVES, "Mode": MODES, "Treve": 2, "Reglage": 2}))
