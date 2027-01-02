"""Compétences : l'arme de l'école, couchée comme la traverse d'un métier à poids, et son arbre pendu à trois soies.

À droite, du haut vers le bas : le point choisi, les arbres conseillés, la validation. Où pend chaque point et par où passe chaque
cordon : ../trame.py, que lit aussi l'atelier des images (../art/metier.py).
"""
from ..fiche import BRUME, IVOIRE, JADE, OR, canvas, column, image, overlay, row, text
from ..pieces import TAB, button, frame, panel
from ..trame import CENTRES, ETAGES, ETIQUETTE, PAR_BRANCHE, POINTS, POUTRE, SOIES, cadre, cordons, place

ECOLES, BRANCHES, RANGS, CONSEILS = 5, len(CENTRES), 3, 6
ONGLETS = (85, 98, 95, 101, 73)                       # un onglet par école, à la mesure de son nom : Épée, Hache, Bâton, Cloche, Arc
TEINTES = ("#E9BE62", "#E56A4E", "#5FA9DC")          # les trois soies, pour le fil de bâti
ALERTE, BON, PALE = "#FFB39E", "#8FE0A8", "#8FA3A6"
DX, DW = 1008, 416                                   # la colonne de droite
X, W = DX + 18, DW - 36


# ---------------------------------------------------------------- Le métier

def chanvre():
    """Les cordons nus, dessous : tout l'arbre se devine avant d'être cousu."""
    out = []
    for i in range(POINTS):
        for forme, x, y, _ in cordons(i):
            dx, dy, w, h = cadre(forme)
            out.append(image(f"UI/Soie_{forme}_Nue").at(x + dx, y + dy, w, h))
    return out


def soie(nom, i, source, **props):
    """Les cordons qui mènent à un point, un ou deux, dans leur plus petit cadre commun."""
    brins = [(forme, x + cadre(forme)[0], y + cadre(forme)[1], *cadre(forme)[2:], b) for forme, x, y, b in cordons(i)]
    x0, y0 = min(b[1] for b in brins), min(b[2] for b in brins)
    return canvas(f"{nom}_{i:02}", *[image(source(forme, b), **({"tint": TEINTES[b]} if "tint" in props else {})).at(x - x0, y - y0, w, h) for forme, x, y, w, h, b in brins]) \
        .at(x0, y0, max(b[1] + b[3] for b in brins) - x0, max(b[2] + b[4] for b in brins) - y0)


def etage(i):
    """Rangée d'un point, de 0 en haut à 5 pour les maîtres-points ; les coutures vont avec l'étage qu'elles suivent."""
    return 4 if i >= PAR_BRANCHE * BRANCHES else min(i % PAR_BRANCHE // 2, 4) + (i % PAR_BRANCHE == 9)


def tissage(i):
    """La soie posée, puis le fil de bâti du brouillon. À l'ouverture, l'arbre se tisse de haut en bas, un étage après l'autre."""
    return [soie("Soie", i, lambda forme, b: f"UI/Soie_{forme}_{SOIES[b]}").enter(after=45 * etage(i), ms=340, y=-12).hidden(),
            soie("Bati", i, lambda forme, b: f"UI/Faufil_{forme}", tint=True).enter(ms=200, y=-8).hidden()]


def point(i):
    n, (x, y) = f"Point_{i:02}", place(i)
    maitre, simple = i < PAR_BRANCHE * BRANCHES and i % PAR_BRANCHE == 9, i < PAR_BRANCHE * BRANCHES and i % PAR_BRANCHE in (0, 1, 3, 5, 7)
    forme = "Sceau" if maitre else "Noeud" if i >= PAR_BRANCHE * BRANCHES else "Rond" if simple else "Losange"
    c, cadre_, signe, choix = {"Sceau": (92, 108, 50, 116), "Noeud": (54, 58, 27, 80)}.get(forme, (56, 64, 30, 76))

    def au_milieu(w, taille):
        return w.at((c - taille) / 2, (c - taille) / 2, taille, taille)
    # Les trois rangs : des perles serties dans le bas de l'anneau.
    perles = [image("UI/Perle_Vide", name=f"{n}_Rang_{k}").at(c / 2 + (k - 1) * 15 - 8, c / 2 + (19 if k == 1 else 14), 16, 16).states(
        Vide=dict(image="UI/Perle_Vide", opacity=1), Bati=dict(image=f"UI/Perle_{SOIES[i // PAR_BRANCHE]}", opacity=.62), Plein=dict(image=f"UI/Perle_{SOIES[i // PAR_BRANCHE]}", opacity=1)) for k in range(RANGS)] if simple else []
    return canvas(n, au_milieu(image("UI/Halo", name=f"{n}_Halo", tint=JADE), round(cadre_ * 1.5)).pulse(2600, .35).hidden(),
                  au_milieu(image(f"UI/Medaillon_{forme}_Clos", name=f"{n}_Fond"), cadre_),
                  au_milieu(image("UI/Signe_Coeur", name=f"{n}_Signe"), signe).states(Vif=dict(opacity=1), Pale=dict(opacity=.5)),
                  au_milieu(image(f"UI/Medaillon_{forme}_Bati", name=f"{n}_Bati"), cadre_).enter(ms=200, scale=1.12).hidden(),
                  *perles,
                  au_milieu(image("UI/Medaillon_Choix", name=f"{n}_Choix"), choix).states(Vif=dict(opacity=1), Loin=dict(opacity=.5)).hidden()).at(x - c / 2, y - c / 2, c, c).hit()


def branche(b):
    n, (y, h) = f"Branche_{b:02}", ETIQUETTE
    return canvas(n, image(f"UI/Etiquette_{SOIES[b]}").at(0, 0, 168, 48),
                  overlay(None, text("Cartouche", name=f"{n}_Nom", justify="center", overflow="ellipsis", color=IVOIRE, shadow=True).align("fill", "center")).at(12, 4, 144, 42),
                  image("UI/Touche").at(172, 8, 32, 32), text("Petit", name=f"{n}_Compte", justify="center").at(172, 13, 32, 22).states(Tendu=dict(color=OR), Vide=dict(color=PALE))) \
        .at(CENTRES[b] - 84, y + h / 2 - 24, 204, 48).hit()


def ecole(i):
    n = f"Ecole_{i:02}"
    return overlay(n, image("UI/Onglet", name=f"{n}_Fond").align("fill", "fill").states(**TAB),
                   row(None, image("Icones/or", name=f"{n}_Icone", w=25, h=25).align("center", "center").pad(0, 0, 3, 0),
                       text("Petit", name=f"{n}_Nom", shadow=True).align("center", "center").pad(0, 0, 0, 2)).align("center", "center")).at(119 + sum(ONGLETS[:i]) + 3 * i, 95, ONGLETS[i], 38).hit()


def metier():
    niveaux = [w for i, y in enumerate(ETAGES) for w in
               (text("Petit", name=f"Etage_{i:02}").at(118, y - 20, 92, 22).states(Ouvert=dict(color=OR), Ferme=dict(color=PALE)),
                text("Vignette", name=f"Etage_{i:02}_Points", color=PALE).at(118, y, 92, 20))]
    return [image("UI/Metier_blade", name="Metier").at(*POUTRE), *[ecole(i) for i in range(ECOLES)], *niveaux, *chanvre(), *[w for i in range(POINTS) for w in tissage(i)],
            *[branche(b) for b in range(BRANCHES)], *[point(i) for i in range(POINTS)],
            text("Ligne", name="Niveau", overflow="ellipsis").at(DX + 2, 97, 380, 26),
            text("Corps", name="Libres", overflow="ellipsis").at(DX + 2, 122, 380, 24).states(Libre=dict(color=JADE), Repos=dict(color=BRUME)),
            text("Petit", name="Devise", justify="center", overflow="ellipsis", color=OR).at(118, 760, 880, 27)]


# ---------------------------------------------------------------- À droite

def rang(i):
    n = f"Rang_{i:02}"
    return row(n, image("UI/Perle_Vide", name=f"{n}_Perle", w=16, h=16).align("left", "top").pad(0, 4, 8, 0),
               text("Corps", name=f"{n}_Texte", wrap=W - 26).states(Acquis=dict(color=IVOIRE), Prochain=dict(color=JADE), Futur=dict(color=PALE))).pad(0, 0, 0, 5)


def fiche():
    return [panel(DX, 152, DW, 374),
            canvas(None, image("UI/Medaillon_Rond_Clos", name="Fiche_Fond").at(0, 0, 64, 64), image("UI/Signe_Coeur", name="Fiche_Signe").at(17, 17, 30, 30)).at(X - 4, 164, 64, 64),
            text("Section", name="Fiche_Nom", overflow="ellipsis").at(X + 70, 165, W - 70, 34), text("Petit", name="Fiche_Genre", overflow="ellipsis").at(X + 70, 199, W - 70, 24),
            image("UI/Filet").at(X, 232, W, 9), column(None, *[rang(i) for i in range(RANGS)]).at(X, 246, W, 178),
            text("Petit", name="Fiche_Besoin", wrap=W, lines=2).at(X, 424, W, 53).states(Normal=dict(color=BRUME), Ferme=dict(color=ALERTE), Cousu=dict(color=BON)),
            button("Geste_00").at(X, 478, W / 2 - 5, 39), button("Geste_01").at(X + W / 2 + 5, 478, W / 2 - 5, 39)]


def conseil(i):
    n = f"Conseil_{i:02}"
    return overlay(n, image("UI/Onglet", name=f"{n}_Fond").align("fill", "fill").states(**TAB), text("Corps", name=f"{n}_Nom").align("center", "center").pad(0, 0, 0, 2)) \
        .at(DX + i % 2 * (DW / 2 + 4), 563 + i // 2 * 37, DW / 2 - 4, 34).hit()


def conseils():
    return [text("Petit", "Arbres conseillés", color=OR, justify="center").at(X, 535, W, 22), *[conseil(i) for i in range(CONSEILS)]]


def validation():
    return [button("Valider_00").at(DX, 683, DW, 49), button("Pied_00", style="Corps").at(DX, 738, DW / 2 - 4, 40), button("Pied_01", style="Corps").at(DX + DW / 2 + 4, 738, DW / 2 - 4, 40),
            text("Corps", name="Repos", wrap=W).at(X, 690, W, 90).hidden()]


def build():
    return frame("Competences", "Compétences", "UI/Signe_Fuseau", [*metier(), *fiche(), *conseils(), *validation()],
                 {"Ecole": ECOLES, "Point": POINTS, "Soie": POINTS, "Bati": POINTS, "Etage": len(ETAGES), "Branche": BRANCHES, "Rang": RANGS, "Geste": 2, "Conseil": CONSEILS, "Valider": 1, "Pied": 2},
                 x=84, y=70, w=1368, h=736, avis=772)
