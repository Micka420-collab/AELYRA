"""Montures : la liste de l'élevage à gauche, l'animal, sa mue, son couple, sa lignée ou son enclos à droite.

Une seule des cinq pages est visible. Le choix d'un objet, d'un partenaire ou d'une destination s'ouvre par-dessus.
"""
from ..fiche import IVOIRE, OR, bar, canvas, column, field, image, text
from ..pieces import RARITIES, button, fact, frame, grid, panel, purse, rail, search, tabs, tile

ROWS, TABS, GESTURES, HARNESS, FORMS, PARENTS, CHECKS, COMMON, ROBES, ELDERS, THINGS, CHOICES, WAITS = 10, 5, 7, 4, 4, 2, 7, 4, 21, 4, 12, 5, 4
LX, LW, LY, STEP = 122, 344, 206, 56
X, Y, W, H = 500, 206, 916, 556                      # la page, à droite de la liste
SOFT, ALERT, GOOD, DIM = "#D9E6E8", "#FFB39E", "#8FE0A8", "#93A5A8"
SHOWN = dict(Vide=dict(opacity=0), Survol=dict(image="UI/ChoixSurvol", opacity=1), Choisi=dict(image="UI/Choix", opacity=1), ChoisiLoin=dict(image="UI/Choix", opacity=0.6))


def halo(name, w, h, m=3):
    """Fond d'une ligne qui se choisit : son contour entoure la case de m points, sa lueur déborde."""
    return image("UI/Choix", name=f"{name}_Fond").at(-m, -m, w + 2 * m, h + 2 * m).states(**SHOWN)


def robe(name, x, y, w, h):
    """Les deux souches d'une robe, côte à côte. Le C++ écrit la teinte de chaque moitié."""
    return [image(color="#D9A45A").at(x, y, w, h), image(color="#04121B", name=f"{name}_A").at(x + 1, y + 1, w / 2 - 1, h - 2), image(color="#04121B", name=f"{name}_B").at(x + w / 2, y + 1, w / 2 - 1, h - 2)]


def portrait(name, x, y, w, h):
    return [image(color="#D9A45A99").at(x - 1, y - 1, w + 2, h + 2), image(color="#071A22").at(x, y, w, h), image("Animaux/caravan_beast", name=name).at(x, y, w, h)]


def mark(name=None):
    return canvas(name, image(color="#04121B").at(0, 0, 6, 20), image(color="#FFF3D6").at(2, 2, 2, 16))


def gauge(name, x, y, w, seuil=False):
    """Nom, valeur et barre ; un trait clair marque le seuil si on le demande."""
    return canvas(name, text("Petit", name=f"{name}_Nom").at(0, 0, w - 90, 22), text("Corps", name=f"{name}_Valeur", justify="right").at(w - 90, -2, 90, 26),
                  image("UI/Jauge").at(0, 22, w, 16), bar(f"{name}_Barre", "UI/JaugePleine", w - 16, 8).at(8, 26, w - 16, 8),
                  *([mark(name=f"{name}_Seuil").at(0, 20, 6, 20)] if seuil else [])).at(x, y, w, 40)


def tiled(prefix, i, x, y, w, h, *inside):
    """Carte ou ligne qui se choisit."""
    n = f"{prefix}_{i:02}"
    return canvas(n, halo(n, w, h), *inside).at(x, y, w, h).hit()


# ---------------------------------------------------------------- Liste

def line(i):
    n = f"Ligne_{i:02}"
    return tiled("Ligne", i, LX, LY + i * STEP, LW, STEP - 6,
                 canvas(f"{n}_Lieu", image(color="#D9A45A4D").at(0, STEP - 8, LW, 1), image("UI/ICO_Maison", name=f"{n}_Icone").at(6, 11, 28, 28),
                        text("Section", name=f"{n}_Titre", overflow="ellipsis").at(44, 8, 214, 32), text("Corps", name=f"{n}_Places", justify="right").at(232, 13, 104, 26)).at(0, 0, LW, STEP - 6),
                 canvas(f"{n}_Bete", image(color="#04121B", name=f"{n}_A").at(2, 3, 6, 22), image(color="#04121B", name=f"{n}_B").at(2, 25, 6, 22),
                        *portrait(f"{n}_Portrait", 14, 3, 58, 44),
                        text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(84, 1, 178, 26), text("Petit", name=f"{n}_Genre", overflow="ellipsis").at(84, 25, 220, 22),
                        text("Petit", name=f"{n}_Niveau", justify="right").at(262, 4, 74, 22), image("UI/ICO_Oeuf", name=f"{n}_Etat").at(312, 25, 24, 24).hidden()).at(0, 0, LW, STEP - 6))


def herd():
    return [
        *search("Recherche", "Chercher…", LX, 153, 206), button("Trier", style="Corps").at(LX + 212, 150, 132, 40),
        canvas("Ligne").at(LX - 8, LY - 6, LW + 20, ROWS * STEP + 8).hit(), *[line(i) for i in range(ROWS)],
        *rail("Rail", LX + LW + 8, LY, ROWS * STEP - 8),
        text("Corps", name="Liste_Vide", wrap=280, justify="center").at(LX + 32, LY + 350, 280, 130).hidden(),
    ]


# ---------------------------------------------------------------- Page de l'animal

def gesture(i):
    n = f"Geste_{i:02}"
    return tiled("Geste", i, 646, 172 + i * 53, 256, 46,
                 image("UI/ICO_Main", name=f"{n}_Icone").at(6, 9, 28, 28), text("Ligne", name=f"{n}_Nom").at(42, -1, 214, 27).states(Normal=dict(color=IVOIRE), Eteint=dict(color=DIM)),
                 text("Petit", name=f"{n}_Detail", overflow="ellipsis").at(42, 24, 214, 22).states(Normal=dict(color=SOFT), Eteint=dict(color=DIM)))


def animal():
    mid, right = 330, 646
    return canvas(
        "PageAnimal",
        *portrait("Portrait", 0, 0, 296, 222), image("UI/CadreCarte").at(-5, -5, 306, 232),
        canvas("Bandeau", image(color="#04121BE0").at(0, 0, 280, 30), image("UI/ICO_Oeuf", name="Bandeau_Icone").at(8, 3, 24, 24),
               text("Petit", name="Bandeau_Texte", overflow="ellipsis").at(38, 4, 236, 22)).at(8, 184, 280, 30).hidden(),
        text("Section", name="Nom", overflow="ellipsis").at(0, 236, 296, 32),
        text("Petit", name="Nature", overflow="ellipsis").at(0, 266, 296, 22),
        *robe("Pelage", 0, 296, 44, 20), text("Corps", name="Pelage_Nom", overflow="ellipsis").at(54, 293, 242, 26),
        text("Petit", name="Forme_Nom", overflow="ellipsis").at(0, 322, 296, 22),
        text("Petit", name="Niveau").at(0, 350, 92, 22), image("UI/Jauge").at(92, 353, 204, 16), bar("Niveau_Barre", "UI/JaugePleine", 188, 8).at(100, 357, 188, 8),
        image("UI/Filet").at(0, 384, 296, 9), text("Petit", "Harnachement").at(0, 400, 200, 22),
        *[w for i, name in enumerate(("Selle", "Sacoches", "Talisman", "Apparence")) for w in
          (tile("Harnais", i, 68).at(i * 76, 426, 68, 68), text("Vignette", name, justify="center").at(i * 76 - 6, 499, 80, 20))],

        text("Section", "Jauges").at(mid, -2, 200, 34), *[gauge(f"Jauge_{i:02}", mid, 38 + i * 46, 282, True) for i in range(4)],
        mark().at(mid + 4, 221, 6, 20), text("Vignette", "Ce qu’il faut pour avoir un petit").at(mid + 20, 220, 260, 20),
        text("Section", "Aptitudes").at(mid, 250, 200, 34), *[gauge(f"Aptitude_{i:02}", mid, 290 + i * 44, 282) for i in range(4)],
        text("Petit", name="Empreintes", wrap=282, lines=3).at(mid, 474, 282, 80),

        panel(right - 20, -10, 290, 560),
        text("Section", "Voyage").at(right, 5, 200, 34), column(None, *[fact("Voyage", i) for i in range(4)]).at(right, 36, 256, 126),
        text("Corps", name="Voyage_Vide", wrap=256).at(right, 40, 256, 118).hidden(),
        image("UI/Filet").at(right, 158, 256, 9), *[gesture(i) for i in range(GESTURES)]).at(X, Y, W, H)


# ---------------------------------------------------------------- Page de la Mue

def form(i):
    n, x, y = f"Forme_{i:02}", (i % 2) * 284, 82 + (i // 2) * 202
    return tiled("Forme", i, x, y, 262, 186, image("UI/PanneauFin").at(0, 0, 262, 186),
                 image("Icones/molt_shard_stone", name=f"{n}_Icone").at(16, 16, 52, 52), text("Ligne", name=f"{n}_Nom", wrap=172, lines=2).at(78, 14, 174, 50),
                 text("Petit", name=f"{n}_Allure", wrap=230, lines=2).at(16, 74, 232, 50), text("Corps", name=f"{n}_Don").at(16, 124, 232, 25),
                 image("UI/ICO_Cadenas", name=f"{n}_Marque").at(14, 150, 22, 22), text("Petit", name=f"{n}_Etat", overflow="ellipsis").at(42, 150, 206, 22))


def check_line(name, x, y, w):
    return canvas(name, image("UI/ICO_Coche", name=f"{name}_Ok").at(0, 1, 22, 22), text("Corps", name=f"{name}_Texte", overflow="ellipsis").at(32, 0, w - 32, 24).states(Bon=dict(color=IVOIRE), Mauvais=dict(color=ALERT), Attente=dict(color=DIM))).at(x, y, w, 24)


def molt():
    right = 590
    return canvas(
        "PageMue", text("Section", name="Mue_Titre", overflow="ellipsis").at(0, 0, 546, 32), text("Petit", name="Mue_Texte", wrap=546, lines=2).at(0, 30, 546, 52),
        *[form(i) for i in range(FORMS)], *[image("UI/ICO_Chevron").at(263, 165 + i * 202, 20, 20) for i in range(2)],
        button("Peau_00", style="Corps").at(0, 492, 330, 42), text("Petit", name="Retour_Texte", wrap=206, lines=2).at(342, 500, 206, 53),
        panel(right - 20, -10, 346, 560),
        text("Section", name="Mue_Nom", wrap=308).at(right, 10, 308, 32), text("Petit", name="Mue_Allure", wrap=308, lines=2).at(right, 42, 308, 48),
        text("Corps", name="Mue_Don", wrap=308, lines=2).at(right, 90, 308, 48),
        image("UI/Filet").at(right, 146, 308, 9), text("Petit", name="Mue_Avant").at(right, 162, 308, 22),
        column(None, *[fact("Effet", i) for i in range(4)]).at(right, 186, 308, 126), text("Corps", name="Mue_Compagnon", wrap=308).at(right, 190, 308, 100).hidden(),
        image("UI/Filet").at(right, 306, 308, 9), text("Petit", name="Mue_Conditions").at(right, 322, 308, 22),
        *[check_line(f"Condition_{i:02}", right, 350 + i * 30, 308) for i in range(4)],
        button("Muer_00").at(right, 484, 308, 54)).at(X, Y, W, H).hidden()


# ---------------------------------------------------------------- Page du couple

def parent(i):
    n, w = f"Parent_{i:02}", 372
    return tiled("Parent", i, i * 544, 0, w, 122, image("UI/PanneauFin").at(0, 0, w, 122), canvas(f"{n}_Connu", *portrait(f"{n}_Portrait", 14, 14, 125, 94)).at(0, 0, 144, 122),
                 image("UI/ICO_Patte", name=f"{n}_Inconnu", opacity=0.45).at(46, 31, 60, 60).hidden(),
                 text("Petit", ("Mère", "Père")[i], color=OR).at(156, 11, 60, 22), text("Petit", name=f"{n}_Maitre", justify="right", overflow="ellipsis").at(204, 11, 154, 22),
                 text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(156, 33, 202, 26), canvas(f"{n}_Robe", *robe(f"{n}", 0, 3, 40, 18), text("Petit", name=f"{n}_RobeNom", overflow="ellipsis").at(48, 0, 154, 22)).at(156, 62, 202, 24),
                 text("Petit", name=f"{n}_Rang", overflow="ellipsis").at(156, 88, 202, 22))


def checks():
    """Une ligne par condition : la mère, puis le père. Le signe dit déjà tout, la valeur explique."""
    y, out = 136, [text("Petit", "Mère", color=OR).at(180, 136, 88, 22), text("Petit", "Père", color=OR).at(296, 136, 82, 22)]
    for i in range(CHECKS):
        n, line_y = f"Regle_{i:02}", y + 25 + i * 27
        out += [text("Petit", name=f"{n}_Nom", overflow="ellipsis").at(0, line_y, 150, 22),
                *[w for j, who in enumerate(("Mere", "Pere")) for w in
                  (image("UI/ICO_Coche", name=f"{n}_{who}Ok").at(154 + j * 116, line_y, 20, 20),
                   text("Petit", name=f"{n}_{who}", overflow="ellipsis").at(180 + j * 116, line_y, 88 - 6 * j, 22).states(Bon=dict(color=IVOIRE), Mauvais=dict(color=ALERT)))]]
    out.append(image("UI/Filet").at(0, y + 218, 378, 9))
    for i in range(COMMON):
        n, line_y = f"Commun_{i:02}", y + 232 + i * 27
        out += [image("UI/ICO_Coche", name=f"{n}_Ok").at(0, line_y, 20, 20), text("Petit", name=f"{n}_Texte", overflow="ellipsis").at(28, line_y, 350, 22).states(Bon=dict(color=IVOIRE), Mauvais=dict(color=ALERT), Attente=dict(color=DIM))]
    return out


def robe_cell(i):
    n, x, y = f"Robe_{i:02}", (i % 7) * 62, 34 + (i // 7) * 58
    return tiled("Robe", i, x, y, 58, 54, canvas(f"{n}_Teinte", *robe(n, 0, 0, 46, 25)).at(6, 5, 46, 25),
                 image("UI/ICO_Coche", name=f"{n}_Marque").at(37, 16, 20, 20).hidden(),
                 text("Vignette", name=f"{n}_Chance", justify="center").at(-2, 33, 62, 20).states(Possible=dict(color=IVOIRE), Eveil=dict(color=GOOD), Nulle=dict(color=DIM)))


def couple():
    w = 430
    odds = canvas("Chances", text("Section", "Robes du petit").at(0, -2, 170, 34), text("Petit", name="Robes_Compte", justify="right", overflow="ellipsis").at(170, 6, 256, 22),
                  *[robe_cell(i) for i in range(ROBES)],
                  text("Corps", name="Robe_Texte", overflow="ellipsis").at(0, 212, w, 24), text("Petit", name="Heritage", overflow="ellipsis").at(0, 238, w, 22), text("Petit", name="Portee", wrap=w, lines=2).at(0, 260, w, 46),
                  canvas("Pollen_00", image("UI/CaseNuit", name="Pollen_00_Case").at(0, 0, 28, 28).states(Non=dict(image="UI/CaseNuit"), Oui=dict(image="UI/CaseNuitCochee")),
                         text("Petit", name="Pollen_00_Texte", wrap=w - 38, lines=2).at(38, 3, w - 38, 52).states(Normal=dict(color=SOFT), Vif=dict(color="#FFFFFF"), Eteint=dict(color=DIM))).at(0, 306, w, 52).hit()).at(486, 132, w, 352)
    due = canvas("Naissance", image("UI/Halo", opacity=0.35, tint="#67D8C4").at(115, 0, 200, 200), image("UI/ICO_Oeuf").at(155, 40, 120, 120),
                 text("Section", name="Naissance_Titre", wrap=w, justify="center").at(0, 200, w, 34), canvas("Naissance_Temps", image("UI/Jauge").at(0, 0, 320, 18), bar("Naissance_Barre", "UI/JaugePleine", 304, 10).at(8, 4, 304, 10)).at(55, 246, 320, 18),
                 text("Petit", name="Naissance_Texte", wrap=420, justify="center").at(5, 274, 420, 70)).at(486, 132, w, 352).hidden()
    return canvas("PageCouple", parent(0), parent(1), image("UI/ICO_Losange").at(440, 12, 36, 36), text("Section", name="Parente", justify="center").at(376, 46, 164, 34), text("Vignette", name="Parente_Texte", justify="center", wrap=164).at(376, 78, 164, 40),
                  *checks(), odds, due, button("Couple_00").at(486, 492, w, 54), text("Petit", name="Couple_Texte", wrap=378, lines=3).at(0, 480, 378, 66)).at(X, Y, W, H).hidden()


# ---------------------------------------------------------------- Page de la lignée

def elder(prefix, i, x, y, w=276):
    n = f"{prefix}_{i:02}"
    return tiled(prefix, i, x, y, w, 96, image("UI/PanneauFin").at(0, 0, w, 96), canvas(f"{n}_Connu", *portrait(f"{n}_Portrait", 17, 20, 76, 57)).at(0, 0, 100, 96),
                 image("UI/ICO_Patte", name=f"{n}_Inconnu", opacity=0.45).at(33, 26, 44, 44), text("Petit", name=f"{n}_Role", overflow="ellipsis").at(103, 12, 166, 22).states(Normal=dict(color=OR)),
                 text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(103, 32, 162, 26), canvas(f"{n}_Robe", *robe(n, 0, 3, 28, 16), text("Petit", name=f"{n}_RobeNom", overflow="ellipsis").at(36, 0, 130, 22)).at(103, 60, 166, 24))


def lineage():
    a, b, trait = 320, 640, "#D9A45A80"
    links = [(276, 211, 22, 1), (298, 105, 1, 212), (298, 105, 22, 1), (298, 317, 22, 1)]
    for k in range(2):
        links += [(596, 105 + 212 * k, 22, 1), (618, 52 + 212 * k, 1, 106), (618, 52 + 212 * k, 22, 1), (618, 158 + 212 * k, 22, 1)]
    return canvas("PageLignee", *[image(color=trait).at(*l) for l in links], elder("Soi", 0, 0, 163), *[elder("Aine", i, a, 57 + i * 212) for i in range(2)], *[elder("Aieul", i, b, 4 + i * 106) for i in range(ELDERS)],
                  text("Petit", name="Soi_Titre", wrap=276, lines=4).at(0, 10, 276, 130),
                  image("UI/Filet").at(0, 428, W, 9),
                  text("Petit", "Rang", color=OR).at(0, 446, 276, 22), text("Petit", name="Lignee_Rang", wrap=276, lines=4).at(0, 468, 276, 86),
                  text("Petit", "Empreintes", color=OR).at(a, 446, 276, 22), text("Petit", name="Lignee_Marques", wrap=290, lines=4).at(a, 468, 290, 86),
                  text("Petit", "Petits", color=OR).at(b, 446, 276, 22), text("Petit", name="Lignee_Petits", wrap=276, lines=4).at(b, 468, 276, 86)).at(X, Y, W, H).hidden()


# ---------------------------------------------------------------- Page du lieu

def thing(i):
    n, x, y = f"Objet_{i:02}", 506 + (i % 4) * 98, 52 + (i // 4) * 116
    return [tile("Objet", i, 78).at(x + 8, y, 78, 78),
            canvas(f"Tient_{i:02}", bar(f"Tient_{i:02}_Barre", "UI/JaugePleine", 78, 5, tint="#FFFFFF").at(8, 82, 78, 5), text("Vignette", name=f"Tient_{i:02}_Texte", justify="center").at(-1, 88, 96, 20)).at(x, y, 94, 108)]


def pen():
    cols = (150, 236, 322)
    return canvas("PageEnclos", text("Titre", name="Enclos_Nom", overflow="ellipsis").at(0, -4, 424, 42), text("Petit", name="Enclos_Genre", overflow="ellipsis").at(0, 36, 424, 22),
                  text("Corps", name="Enclos_Places").at(0, 70, 424, 26), canvas("Enclos_Jauge", image("UI/Jauge").at(0, 0, 424, 16), bar("Enclos_Barre", "UI/JaugePleine", 408, 8).at(8, 4, 408, 8)).at(0, 98, 424, 16),
                  text("Section", "Ce que donne ce lieu, par heure").at(0, 138, 424, 34),
                  *[text("Petit", t, justify="right", color=OR).at(x, 178, 92, 22) for t, x in zip(("Nature", "Objets", "En tout"), cols)],
                  *[w for i in range(4) for w in (text("Corps", name=f"Bilan_{i:02}_Nom").at(0, 206 + i * 32, 150, 26),
                                                  *[text("Corps", name=f"Bilan_{i:02}_{k}", justify="right").at(x, 206 + i * 32, 92, 26).states(Egal=dict(color=IVOIRE), Plus=dict(color=GOOD), Moins=dict(color=ALERT)) for k, x in zip(("Nature", "Objets", "Total"), cols)])],
                  text("Petit", name="Enclos_Texte", wrap=424, lines=3).at(0, 346, 424, 80),
                  text("Section", "Ce qui t’attend ici").at(0, 426, 424, 34),
                  *[w for i in range(WAITS) for w in (text("Petit", name=f"Attend_{i:02}_Nom").at(0, 464 + i * 23, 160, 22), text("Petit", name=f"Attend_{i:02}_Texte", overflow="ellipsis").at(164, 464 + i * 23, 260, 22).states(Plein=dict(color=IVOIRE), Vide=dict(color=DIM)))],
                  panel(484, -10, 432, 560), text("Section", name="Objets_Titre").at(506, 8, 388, 34), *[w for i in range(THINGS) for w in thing(i)], text("Corps", name="Objets_Vide", wrap=350, justify="center").at(525, 150, 350, 120).hidden(),
                  canvas("Objet_Fiche", text("Corps", name="Objet_Nom", overflow="ellipsis").at(0, 0, 388, 26), text("Petit", name="Objet_Texte", wrap=388, lines=2).at(0, 26, 388, 52)).at(506, 406, 388, 78),
                  button("Poser_00").at(498, 486, 404, 54)).at(X, Y, W, H).hidden()


# ---------------------------------------------------------------- Choix par-dessus la page

def choice(i):
    n = f"Choix_{i:02}"
    return tiled("Choix", i, 24, 98 + i * 80, 384, 74,
                 canvas(f"{n}_Objet", image("UI/Alveole").at(0, 0, 60, 60), image("Icones/or", name=f"{n}_Icone").at(8, 8, 44, 44),
                        text("Vignette", name=f"{n}_Compte", justify="right", shadow=True).at(2, 40, 54, 20).states(Normal=dict(color=IVOIRE), Alerte=dict(color=ALERT))).at(8, 7, 60, 60),
                 canvas(f"{n}_Bete", *portrait(f"{n}_Portrait", 0, 0, 72, 54), image(color="#04121B", name=f"{n}_A").at(76, 0, 6, 27), image(color="#04121B", name=f"{n}_B").at(76, 27, 6, 27)).at(8, 10, 86, 54),
                 text("Ligne", name=f"{n}_Nom", overflow="ellipsis").at(102, 2, 274, 28).states(Normal=dict(color=IVOIRE), Eteint=dict(color=DIM)),
                 text("Petit", name=f"{n}_Detail", wrap=274, lines=2).at(102, 28, 274, 46).states(Normal=dict(color=SOFT), Alerte=dict(color=ALERT)))


def choose():
    inside = canvas("Choisir_Cadre", image(color="#04121B").at(4, 4, 428, 564), panel(0, 0, 436, 572, 1), text("Section", name="Choisir_Titre", overflow="ellipsis").at(24, 16, 388, 32),
                    text("Petit", name="Choisir_Texte", wrap=388, lines=2).at(24, 46, 388, 50), canvas("Choix").at(18, 94, 392, CHOICES * 80 + 2).hit(), *[choice(i) for i in range(CHOICES)],
                    *rail("Barre", 414, 98, CHOICES * 80 - 6), text("Corps", name="Choix_Vide", wrap=340, justify="center").at(48, 200, 340, 160).hidden(),
                    canvas("Renommer", image("UI/Champ").at(24, 0, 388, 48), field("Nouveau_Nom", "Ligne", "Son nouveau nom", max=20).at(46, 10, 344, 28), button("Nommer_00").at(68, 72, 300, 54)).at(0, 130, 436, 130).hidden(),
                    button("Fermer_Choix", "Revenir", style="Corps").at(118, 508, 200, 44)).at(496, 0, 436, 572).hit()
    return canvas("Choisir", image(color="#04121B99", name="Fermer_Voile").at(0, 0, 940, 572).hit(), inside).at(X - 12, Y - 12, 940, 572, z=20).hidden()


def build():
    body = [*herd(), *tabs("Onglet", TABS, X, 146, 180), purse(1372, 113), animal(), molt(), couple(), lineage(), pen(), choose(),
            text("Section", name="Page_Vide", wrap=460, justify="center").at(X + 228, Y + 200, 460, 120).hidden()]
    return frame("Montures", "Montures", "UI/ICO_Selle", body,
                 {"Ligne": ROWS, "Onglet": TABS, "Geste": GESTURES, "Harnais": HARNESS, "Forme": FORMS, "Parent": PARENTS, "Regle": CHECKS, "Commun": COMMON, "Robe": ROBES, "Aieul": ELDERS, "Objet": THINGS, "Attend": WAITS, "Choix": CHOICES})
