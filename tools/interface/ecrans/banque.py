"""Le Comptoir des Marées : quatre onglets sur trois colonnes de même largeur, qui sont aussi les trois pages du téléphone tenu droit."""
from ..fiche import IVOIRE, bar, canvas, column, field, image, row, text
from ..pieces import button, fact, frame, grid, panel, purse, rail, search, slider, tabs

A, B, C, W, ROW = 124, 556, 996, 412, 396       # colonnes ; ROW : largeur d'une ligne de liste, à gauche de sa barre
TOP, PAD, INNER = 206, 24, 364                  # PAD, INNER : retrait et largeur utiles dans un panneau orné
COLS, ROWS, SIDE, GAP, GRID_Y = 5, 5, 70, 8, 294
GRID_H = ROWS * (SIDE + GAP) - GAP
STATEMENT, STEPS, CONTACTS, MOTIVES, FACTS, ROUTES, ARRIVALS, COFFERS, LINES, PEOPLE, ACCESS = 10, 4, 5, 6, 6, 4, 5, 6, 9, 8, 9
SIGNS = dict(Plus=dict(color="#8FE0A8"), Moins=dict(color="#FFC9A3"))
LINE = "#D9A45A33"


def listed(prefix, i, x, y, h, *inside, w=ROW):
    """Ligne d'une liste : fond allumé au survol, trait fin dessous."""
    n = f"{prefix}_{i:02}"
    return canvas(n, image("UI/Choix", name=f"{n}_Fond").at(-8, -3, w + 16, h + 4).states(
                      Vide=dict(opacity=0), Survol=dict(image="UI/ChoixSurvol", opacity=1), Choisi=dict(image="UI/Choix", opacity=1), ChoisiLoin=dict(image="UI/Choix", opacity=0.6)),
                  image(color=LINE).at(0, h - 1, w, 1), *inside).at(x, y, w, h).hit()


def rows(prefix, count, x, y, h, inside, rail_name):
    """Liste défilante : le fond porte le nom du groupe pour recevoir la molette."""
    return [canvas(prefix).at(x - 8, y - 4, ROW + 16, count * h + 8).hit(),
            *[listed(prefix, i, x, y + i * h, h, *inside(f"{prefix}_{i:02}")) for i in range(count)],
            *rail(rail_name, x + ROW + 4, y, count * h)]


def title(label, x, y, w=W):
    return text("Section", label, shadow=True).at(x, y, w, 32)


def gauge(name, x, y, w):
    return [image("UI/Jauge").at(x, y, w, 14), bar(name, "UI/JaugePleine", w - 8, 8).at(x + 4, y + 3, w - 8, 8)]


def entry(cell, name, hint, x, y, w, h=42, icon="UI/ICO_Plume", style="Ligne", limit=40):
    """Champ de saisie qui se choisit aussi à la manette."""
    return canvas(cell, image("UI/Champ", name=f"{cell}_Fond").at(0, 0, w, h).states(Normal=dict(image="UI/Champ", opacity=0.8), Vif=dict(image="UI/ChampVif", opacity=1)),
                  image(icon).at(10, (h - 24) / 2, 24, 24), field(name, style, hint, max=limit).at(42, (h - 30) / 2, w - 54, 30)).at(x, y, w, h).hit()


def choice(cell, x, y, w, h=42):
    """Choix unique : une case et un mot. La coche dit ce qui est choisi, le champ allumé où l'on est : les deux se voient ensemble."""
    return canvas(cell, image("UI/Champ", name=f"{cell}_Fond").at(0, 0, w, h).states(
                      Normal=dict(image="UI/Champ", opacity=0.7, tint="#FFFFFF"), Vif=dict(image="UI/ChampVif", opacity=1, tint="#FFFFFF"), Choisi=dict(image="UI/Champ", opacity=1, tint="#D8FFF4")),
                  image("UI/Case", name=f"{cell}_Case").at(10, (h - 24) / 2, 24, 24), text("Corps", name=f"{cell}_Nom", overflow="ellipsis").at(44, (h - 26) / 2, w - 50, 30)).at(x, y, w, h).hit()


def account():
    half, gap = 202, 8
    def side(x, icon, label, name):
        return [panel(x, TOP + 2, half, 278), image(icon).at(x + 46, TOP + 26, 110, 110), text("Ligne", label, justify="center").at(x, TOP + 148, half, 26),
                text("Banniere", name=name, justify="center", shadow=True).at(x, TOP + 176, half, 48), text("Petit", "or", justify="center").at(x, TOP + 224, half, 22)]
    right = A + half + gap
    money = [*side(A, "UI/ICO_SacOrne", "Ta bourse", "Argent_Bourse"), *side(right, "UI/ICO_Coffre", "Ton compte", "Argent_Compte"),
             button("Caisse_00").at(A, 498, half, 58), button("Caisse_01").at(right, 498, half, 58),
             button("Caisse_02", style="Corps").at(A, 564, half, 46), button("Caisse_03", style="Corps").at(right, 564, half, 46),
             text("Corps", name="Argent_Note", wrap=W).at(A, 628, W, 92)]

    def movement(n):
        return [image("UI/ICO_Pieces", name=f"{n}_Icone").at(4, 10, 28, 28), text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(42, 0, 216, 30),
                text("Petit", name=f"{n}_Quand", overflow="ellipsis").at(42, 24, 216, 26), text("Ligne", name=f"{n}_Or", justify="right").at(262, 11, 130, 26).states(**SIGNS)]
    book = [title("Relevé", B, TOP), *rows("Releve", STATEMENT, B, 250, 50, movement, "RailReleve"),
            text("Corps", "Aucun mouvement pour l’instant. Ton premier dépôt s’écrira ici.", name="Releve_Vide", wrap=320, justify="center").at(B + 40, 420, 320, 60).hidden()]

    x = C + PAD
    def step(i):
        n, y = f"Palier_{i:02}", 390 + i * 32
        return canvas(n, image("UI/ICO_Losange", name=f"{n}_Marque").at(0, 4, 20, 20), text("Corps", name=f"{n}_Nom").at(28, 2, 250, 24).states(Ici=dict(color="#F5DCAE"), Autre=dict(color=IVOIRE)),
                      text("Corps", name=f"{n}_Taux", justify="right").at(INNER - 90, 2, 90, 24)).at(x, y, INNER, 30)
    keep = [panel(C - 4, TOP + 2, W + 8, 546), title("Frais de garde", x, TOP + 24, w=INNER),
            text("Banniere", name="Garde_Du", shadow=True).at(x, 262, INNER, 48), text("Petit", name="Garde_Quand", wrap=INNER).at(x, 312, INNER, 54),
            image("UI/Filet").at(x, 370, INNER, 11), *[step(i) for i in range(STEPS)],
            text("Petit", name="Garde_Quoi").at(x, 531, 236, 22), text("Ligne", name="Garde_Total", justify="right").at(x + INNER - 130, 528, 130, 26),
            *gauge("Garde_Barre", x, 558, INNER), text("Petit", name="Garde_Suite").at(x, 577, INNER, 22), image("UI/Filet").at(x, 608, INNER, 11),
            text("Corps", name="Garde_Regle", wrap=INNER).at(x, 628, INNER, 100)]
    return [*money, *book, *keep]


def send():
    def contact(n):
        return [image("UI/ICO_Coche", name=f"{n}_Icone").at(6, 6, 22, 22), text("Corps", name=f"{n}_Nom", overflow="ellipsis").at(38, 3, 230, 30), text("Petit", name=f"{n}_Note", justify="right").at(276, 6, 112, 22)]
    form = [title("À qui\u00A0?", A, TOP), entry("Qui_00", "Destinataire", "Nom exact du personnage", A, 240, W),
            *rows("Carnet", CONTACTS, A, 290, 36, contact, "RailCarnet"),
            text("Petit", name="Carnet_Vide", wrap=360).at(A + 10, 304, 360, 70).hidden(),
            title("Combien\u00A0?", A, 478),
            canvas("Montant_00", image("UI/Champ", name="Montant_00_Fond").at(0, 0, 160, 44).states(Normal=dict(image="UI/Champ", opacity=0.8), Vif=dict(image="UI/ChampVif", opacity=1)),
                   field("Somme", "Section", "0", max=14, justify="right").at(12, 4, 108, 36), text("Petit", "or").at(128, 12, 26, 22), slider("Regle", 230).at(178, 7, 230, 30)).at(A, 512, W, 44).hit(),
            title("Pourquoi\u00A0?", A, 566), *[choice(f"Motif_{i:02}", A + (i % 2) * 210, 600 + i // 2 * 50, 202) for i in range(MOTIVES)]]

    x = B + PAD
    recap = [panel(B - 4, TOP + 2, W + 8, 386), title("Ton envoi", x, TOP + 24, w=INNER),
             column(None, *[fact("Envoi", i) for i in range(FACTS)], text("Petit", name="Envoi_Note", wrap=INNER).pad(0, 6, 0, 0)).at(x, 264, INNER, 252), button("Envoi_00").at(x, 518, INNER, 54),
             title("Reste à envoyer", B, 602), text("Corps", "Aujourd’hui").at(B, 634, 150, 24), text("Corps", name="Reste_Jour", justify="right").at(B + 152, 634, 260, 24), *gauge("Reste_JourBarre", B, 661, W),
             text("Corps", "Cette semaine").at(B, 680, 150, 24), text("Corps", name="Reste_Semaine", justify="right").at(B + 152, 680, 260, 24), *gauge("Reste_SemaineBarre", B, 707, W),
             text("Petit", name="Reste_Note", wrap=W).at(B, 727, W, 52)]

    def going(n):
        send = [text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(4, 1, 160, 30), text("Ligne", name=f"{n}_Or", justify="right").at(164, 1, 108, 30),
                text("Petit", name=f"{n}_Motif", overflow="ellipsis").at(4, 27, 118, 26), text("Petit", name=f"{n}_Reste", justify="right").at(122, 27, 150, 26),
                image("UI/BoutonJade", name=f"{n}_Reprise").at(282, 7, 114, 40).states(Normal=dict(image="UI/BoutonJade"), Vif=dict(image="UI/BoutonJadeVif")),
                text("Petit", "Reprendre", justify="center", shadow=True, color=IVOIRE).at(282, 15, 114, 24)]
        sale = [text("Ligne", name=f"{n}_VenteNom", overflow="ellipsis").at(4, 1, 250, 30), text("Ligne", name=f"{n}_VenteOr", justify="right", color="#8FE0A8").at(256, 1, 134, 30),
                text("Petit", name=f"{n}_VenteQuand", overflow="ellipsis").at(4, 27, 386, 26)]
        return [canvas(f"{n}_Envoi", *send).at(0, 0, ROW, 56), canvas(f"{n}_Vente", *sale).at(0, 0, ROW, 56).hidden()]

    def came(n):
        return [text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(4, -1, 240, 29), text("Petit", name=f"{n}_Quand", overflow="ellipsis").at(4, 22, 240, 26), text("Ligne", name=f"{n}_Or", justify="right", color="#8FE0A8").at(250, 10, 140, 26)]
    lists = [title("En route", C, TOP), text("Petit", name="Route_Compte", justify="right").at(C + 180, TOP + 7, 212, 22), *rows("Route", ROUTES, C, 246, 56, going, "RailRoute"),
             text("Corps", "Aucun envoi en route. Un envoi se reprend en entier tant qu’il n’est pas arrivé.", name="Route_Vide", wrap=320, justify="center").at(C + 38, 316, 320, 76).hidden(),
             title("Reçus", C, 482), *rows("Recu", ARRIVALS, C, 516, 48, came, "RailRecu"),
             text("Corps", name="Recu_Vide", wrap=320, justify="center").at(C + 38, 610, 320, 60).hidden()]
    return [*form, *recap, *lists]


def coffers():
    def box(n):
        return [image("UI/ICO_Coffre", name=f"{n}_Icone").at(6, 10, 36, 36), text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(54, 2, 250, 30),
                text("Petit", name=f"{n}_Ligne", overflow="ellipsis").at(54, 28, 260, 26), text("Petit", name=f"{n}_Places", justify="right").at(312, 16, 78, 24)]
    left = [*rows("Coffre", COFFERS, A, TOP + 4, 56, box, "RailCoffre"), text("Corps", "Aucun coffre pour l’instant.", name="Coffre_Vide", wrap=320, justify="center").at(A + 38, 350, 320, 52).hidden(),
            button("Ouvrir_00").at(A, 562, W, 50), button("Regler_00", style="Corps").at(A, 622, 212, 46), button("Regler_01", style="Corps").at(A + 218, 622, 194, 46),
            text("Petit", name="Regler_Note", wrap=W).at(A, 678, W, 54)]

    def foot(x, side, action):
        n = f"Choix_{side}"
        return [canvas(n, text("Ligne", name=f"{n}Nom", overflow="ellipsis").at(0, 0, 226, 30), text("Petit", name=f"{n}Ligne", wrap=226).at(0, 26, 226, 54)).at(x, 688, 226, 80), button(action).at(x + 234, 690, 156, 54)]

    def items(prefix, x, side, action):
        return [*grid(prefix, COLS, ROWS, x, GRID_Y, SIDE, GAP), *rail(f"Rail{prefix}", x + ROW + 4, GRID_Y, GRID_H),
                text("Corps", name=f"{prefix}_Vide", wrap=300, justify="center").at(x + 46, 440, 300, 80).hidden(), *foot(x, side, action)]

    middle = [canvas("Tiroir", text("Section", name="Tiroir_Nom", shadow=True, overflow="ellipsis").at(B, TOP - 2, ROW, 38), text("Petit", name="Tiroir_Places").at(B, TOP + 32, ROW, 22), *gauge("Tiroir_Barre", B, TOP + 58, ROW),
                     *items("Contenu", B, "Coffre", "Prendre_00")).at(0, 0, 1536, 864)]
    empty = text("Corps", "Tu n’as encore aucun coffre. Ouvre le tien\u00A0: tu le retrouveras dans toutes les villes.", name="Tiroir_Vide", wrap=300, justify="center").at(B + 46, 380, 300, 80).hidden()
    x = PAD + 4
    new = canvas("Nouveau", panel(0, 0, W + 8, 546), title("Nouveau coffre", x, 22, w=INNER), choice("Pour_00", x, 62, 178), choice("Pour_01", x + 186, 62, 178),
                 text("Petit", "Son nom").at(x, 118, 200, 22), entry("Nom_00", "NomCoffre", "Nom du coffre", x, 142, INNER, limit=24),
                 column(None, *[fact("Nouveau", i) for i in range(5)], text("Corps", name="Nouveau_Note", wrap=INNER).pad(0, 8, 0, 0)).at(x, 202, INNER, 262),
                 button("Creer_00").at(x, 468, INNER, 58)).at(B - 4, TOP + 2, W + 8, 546).hidden()

    bag = canvas("VoletSac", *search("Chercher", "Chercher dans le sac et le coffre", C, 252, ROW), *items("Sac", C, "Sac", "Deposer_00")).at(0, 0, 1536, 864)

    def trace(n):
        return [image("Icones/or", name=f"{n}_Icone").at(4, 4, 40, 40), text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(54, 0, 256, 30),
                text("Petit", name=f"{n}_Qui", overflow="ellipsis").at(54, 24, 338, 26), text("Ligne", name=f"{n}_Nombre", justify="right").at(312, -1, 78, 26).states(**SIGNS)]
    journal = canvas("VoletJournal", *rows("Trace", LINES, 0, 0, 50, trace, "RailTrace"),
                     text("Corps", name="Trace_Vide", wrap=300, justify="center").at(46, 180, 300, 60).hidden()).at(C, 258, W, 460).hidden()

    def person(i):
        n, y = f"Personne_{i:02}", 30 + i * 42
        def right(k):
            b = f"Droit_{i * 3 + k:02}"
            return canvas(b, image("UI/ChoixSurvol", name=f"{b}_Fond").at(0, 0, 64, 38).states(
                              Vide=dict(opacity=0), Survol=dict(image="UI/ChoixSurvol", opacity=1), Choisi=dict(image="UI/Choix", opacity=1)), image("UI/Case", name=f"{b}_Case").at(20, 7, 24, 24).states(Normale=dict(opacity=1), Eteinte=dict(opacity=0.35))).at(176 + k * 78, y, 64, 38).hit()
        return [canvas(n, text("Corps", name=f"{n}_Nom", overflow="ellipsis").at(4, 5, 166, 30).states(Avec=dict(color=IVOIRE), Sans=dict(color="#9FB2B5"))).at(0, y, 172, 38), *[right(k) for k in range(3)]]
    heads = canvas("Partage_Tetes", *[text("Petit", label, justify="center").at(170 + k * 78, 0, 76, 26) for k, label in enumerate(("Voir", "Déposer", "Prendre"))]).at(0, 0, W, 24)
    sharing = canvas("VoletPartage", heads, canvas("Droit").at(-8, 26, ROW + 16, PEOPLE * 42 + 8).hit(), *[w for i in range(PEOPLE) for w in person(i)], *rail("RailDroit", ROW + 4, 30, PEOPLE * 42),
                     canvas("Partage_Invite", entry("Invite_00", "Invite", "Ajouter quelqu’un par son nom", 0, 0, ROW)).at(0, 376, ROW, 42).hidden(),
                     text("Petit", name="Partage_Note", wrap=ROW).at(0, 428, ROW, 80),
                     text("Corps", name="Partage_Vide", wrap=300, justify="center").at(46, 184, 300, 80).hidden()).at(C, 254, W, 512).hidden()
    here = [image("UI/Choix", name=f"Volet_{i:02}_Ici").at(C + i * 138 - 5, TOP - 4, 146, 48).hidden() for i in range(3)]      # halo derrière l'onglet où l'on est
    return [*left, *middle, empty, new, *here, *tabs("Volet", 3, C, TOP, 136, 40, gap=2), bag, journal, sharing]


def safety():
    x = A + PAD
    lock = [panel(A - 4, TOP + 2, W + 8, 546), image("UI/ICO_Cadenas", name="Verrou_Image").at(A + 131, 236, 150, 150).states(
                Ouvert=dict(image="UI/ICO_CadenasOuvert", opacity=1), Ferme=dict(image="UI/ICO_Cadenas", opacity=1), Attend=dict(image="UI/ICO_Cadenas", opacity=0.6)),
            text("Titre", name="Verrou_Titre", justify="center", shadow=True).at(x, 398, INNER, 44), text("Corps", name="Verrou_Texte", wrap=INNER - 20, justify="center").at(x + 10, 446, INNER - 20, 128),
            canvas("Verrou_Attente", *gauge("Verrou_Barre", 0, 0, INNER), text("Petit", name="Verrou_Reste", justify="center").at(0, 20, INNER, 22)).at(x, 584, INNER, 44).hidden(),
            button("Verrou_00").at(x, 656, INNER, 62)]

    def effect(i):
        n, y = f"Effet_{i:02}", 244 + i * 37
        return [image("UI/ICO_Coche", name=f"{n}_Icone").at(B + 4, y + 5, 24, 24), text("Corps", name=f"{n}_Nom").at(B + 42, y + 5, 280, 24),
                text("Corps", name=f"{n}_Etat", justify="right").at(B + 322, y + 5, 90, 24).states(Libre=dict(color="#8FE0A8"), Bloque=dict(color="#FFC9A3")), image(color=LINE).at(B, y + 36, W, 1)]
    always = ("Déposer de l’or ou un objet", "Recevoir un envoi", "Reprendre un envoi en route", "Retirer à quelqu’un son accès")
    middle = [title("Ce que le verrou arrête", B, TOP), *[w for i in range(4) for w in effect(i)],
              title("Toujours possible", B, 400), *[w for i, line in enumerate(always) for w in (image("UI/ICO_Coche").at(B + 4, 437 + i * 32, 24, 24), text("Corps", line).at(B + 42, 437 + i * 32, 360, 24))],
              panel(B - 4, 566, W + 8, 188), title("Un compte volé\u00A0?", B + PAD, 582, w=INNER),
              text("Corps", "Verrouille d’abord, puis reprends tes envois en route\u00A0: tout te revient.", wrap=INNER).at(B + PAD, 614, INNER, 60),
              canvas("Secours", button("Secours_00", style="Corps").at(0, 0, INNER, 48)).at(B + PAD, 682, INNER, 48).hidden()]

    def access(n):
        return [image("UI/ICO_Groupe").at(4, 9, 30, 30), text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(46, 0, 240, 30), text("Petit", name=f"{n}_Coffre", overflow="ellipsis").at(46, 24, 240, 26),
                text("Corps", name=f"{n}_Droit", justify="right").at(290, 12, 100, 24)]
    right = [title("Qui a accès à tes coffres", C, TOP), *rows("Acces", ACCESS, C, 250, 50, access, "RailAcces"),
             text("Corps", "Personne d’autre que toi. Un coffre se partage depuis l’onglet Coffres.", name="Acces_Vide", wrap=320, justify="center").at(C + 38, 420, 320, 60).hidden(),
             text("Petit", "Le verrou ne retire pas ces droits\u00A0: décoche «\u00A0Voir\u00A0» dans le partage du coffre.", wrap=ROW).at(C, 706, ROW, 54)]
    return [*lock, *middle, *right]


def build():
    status = row("Etat", image("UI/ICO_Ancre", w=22, h=22).align("center", "center").pad(0, 0, 8, 0), text("Corps", name="Etat_Ville").align("left", "center"),
                 image("UI/ICO_Cadenas", w=22, h=22).align("center", "center").pad(22, 0, 8, 0), text("Corps", name="Etat_Verrou").align("left", "center")).at(132, 114)
    views = (("VueCompte", account()), ("VueEnvoi", send()), ("VueCoffres", coffers()), ("VueSecurite", safety()))
    body = [*tabs("Onglet", 4, A, 146, 156, gap=2), status, purse(1372, 113),
            *[canvas(name, *parts).at(0, 0, 1536, 864) if name == "VueCompte" else canvas(name, *parts).at(0, 0, 1536, 864).hidden() for name, parts in views]]
    pools = {"Onglet": 4, "Caisse": 4, "Releve": STATEMENT, "Palier": STEPS, "Carnet": CONTACTS, "Motif": MOTIVES, "EnvoiLigne": FACTS, "Route": ROUTES, "Recu": ARRIVALS, "Coffre": COFFERS,
             "Contenu": COLS * ROWS, "Sac": COLS * ROWS, "Volet": 3, "Trace": LINES, "Personne": PEOPLE, "Droit": 3 * PEOPLE, "Acces": ACCESS}
    return frame("Banque", "Comptoir des Marées", "UI/ICO_Coffre", body, pools)
