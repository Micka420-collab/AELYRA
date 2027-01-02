"""La matière maîtresse, décrite une seule fois : Blender et Unreal lisent les mêmes nombres.

Un seul programme pour tout le donjon. Chaque instance porte quatre valeurs (patine, humidité, cendre, hasard) :
le même mur est neuf près du quai, vert au milieu, noir de suie en bas, sans une matière ni un appel de dessin de plus.
"""
VIEILLIR = dict(
    ton=((0.72, 0.77, 0.80), (1.46, 1.38, 1.24)),      # le bloc est sombre et froid, ou clair et chaud (couleur de sommet R)
    crasse=(0.60, 0.66, 0.74),            # assombrit et brunit les creux (couleur de sommet V)
    arete=0.38,                           # éclaircit les arêtes usées (couleur de sommet B)
    echelle_masques_m=6.0,                # largeur du monde couverte par l'image de masques
    patine_sombre=(0.022, 0.092, 0.078), patine_claire=(0.115, 0.345, 0.275), patine_rugosite=0.78,
    mousse_sombre=(0.018, 0.030, 0.007), mousse_claire=(0.150, 0.185, 0.045),   # la patine verdit sur ce qui regarde le ciel
    mousse_part={"Dalle": 0.42},          # un sol où l'on marche garde moins de mousse ; 1 pour les autres matières
    cendre=(0.235, 0.220, 0.205), cendre_rugosite=0.95,
    eau_assombrit=0.50, eau_rugosite=0.10, flaque_rugosite=0.085,
)
# L'usure : là où l'on frotte, où l'on cogne, où l'eau revient, la matière du dessous paraît. Elle suit la couleur de sommet B, le grain et le relief.
# seuil et largeur du passage, couleur, rugosité, métal ; `apprêt` : une couche intermédiaire qui dépasse tout autour (la laque sur son noir de fond).
NU = {
    "Laque": dict(seuil=0.60, large=0.05, couleur=(0.150, 0.140, 0.132), rugosite=0.42, metal=0.95, appret=dict(avance=0.10, couleur=(0.014, 0.010, 0.010), rugosite=0.62)),
    "Bois": dict(seuil=0.66, large=0.16, couleur=(0.290, 0.195, 0.118), rugosite=0.80, metal=0.0),
    "Cuivre": dict(seuil=0.60, large=0.18, couleur=(0.700, 0.370, 0.200), rugosite=0.24, metal=1.0),
    "Fer": dict(seuil=0.62, large=0.14, couleur=(0.330, 0.318, 0.305), rugosite=0.32, metal=1.0),
    "Calcaire": dict(seuil=0.66, large=0.20, couleur=(0.660, 0.600, 0.480), rugosite=0.86, metal=0.0),
    "Dalle": dict(seuil=0.70, large=0.20, couleur=(0.480, 0.435, 0.350), rugosite=0.46, metal=0.0),
    "Ardoise": dict(seuil=0.62, large=0.16, couleur=(0.180, 0.205, 0.190), rugosite=0.70, metal=0.0),
    "Os": dict(seuil=0.68, large=0.20, couleur=(0.800, 0.730, 0.590), rugosite=0.30, metal=0.0),
    "Ecaille": dict(seuil=0.70, large=0.20, couleur=(0.720, 0.650, 0.500), rugosite=0.34, metal=0.0),
    "Cuir": dict(seuil=0.62, large=0.20, couleur=(0.330, 0.215, 0.130), rugosite=0.70, metal=0.0),
}
# La patine a la couleur de ce qui ronge chaque matière ; `avance` : elle y prend plus tôt ; `creux` : ce qu'y pèse un creux (0,30 sinon). Sans ligne ici : le turquoise d'Oréa, sur la pierre et l'os.
PATINES = {
    "Fer": dict(sombre=(0.070, 0.020, 0.007), claire=(0.340, 0.120, 0.034), rugosite=0.92),
    "Cuivre": dict(sombre=(0.030, 0.115, 0.095), claire=(0.165, 0.375, 0.300), rugosite=0.86, avance=0.20),
    "Bois": dict(sombre=(0.018, 0.026, 0.013), claire=(0.105, 0.125, 0.062), rugosite=0.90),
    "Laque": dict(sombre=(0.030, 0.016, 0.010), claire=(0.210, 0.095, 0.050), rugosite=0.80, creux=0.62),
    "Cuir": dict(sombre=(0.050, 0.046, 0.036), claire=(0.200, 0.190, 0.160), rugosite=0.92),
    "Toile": dict(sombre=(0.034, 0.029, 0.025), claire=(0.170, 0.150, 0.128), rugosite=0.96),      # toutes les laines ont la même : un emblème ou un galon cousu dessus vieillit avec elle
    "Garance": dict(sombre=(0.034, 0.029, 0.025), claire=(0.170, 0.150, 0.128), rugosite=0.96),
    "Chanvre": dict(sombre=(0.016, 0.024, 0.012), claire=(0.095, 0.118, 0.058), rugosite=0.95),
}


def patine_de(nom):
    """La patine d'une matière ; rien pour la pierre et l'os, qui verdissent. Broderies et galons prennent celle de la laine qui les porte."""
    return PATINES.get("Garance" if nom.startswith(("Broderie", "Passementerie")) else nom)


# Le grain de très près : une seule lecture de plus, commune à toute une famille, qui s'efface entre deux distances. `ton` : part du clair-obscur ; `relief` : force ajoutée à la normale.
MICRO = {
    "Calcaire": dict(famille="mineral", metres=0.300, ton=1.25, relief=1.50, rugosite=0.18), "Dalle": dict(famille="mineral", metres=0.300, ton=1.15, relief=1.35, rugosite=0.18),
    "Ardoise": dict(famille="mineral", metres=0.240, ton=0.85, relief=0.80, rugosite=0.16), "Strate": dict(famille="mineral", metres=0.320, ton=1.25, relief=1.50, rugosite=0.16),
    "Os": dict(famille="os", metres=0.300, ton=1.10, relief=1.30, rugosite=0.20), "Ecaille": dict(famille="os", metres=0.280, ton=0.95, relief=1.10, rugosite=0.20),
    "Cuivre": dict(famille="metal", metres=0.240, ton=0.62, relief=0.85, rugosite=0.24), "Fer": dict(famille="metal", metres=0.240, ton=0.70, relief=1.00, rugosite=0.22),
    "Laque": dict(famille="metal", metres=0.280, ton=0.30, relief=0.45, rugosite=0.14), "Bois": dict(famille="bois", metres=0.300, ton=1.10, relief=1.30, rugosite=0.16),
}
MICRO_LOIN = (4.0, 9.0)                   # mètres : plein jusqu'au premier, absent au-delà du second
# Le dépôt (couleur de sommet A) : ce qui regarde le ciel prend la poussière, ce qui est debout ou regarde en bas prend la suie.
SUIE = dict(couleur=(0.013, 0.011, 0.010), rugosite=0.94)
# La crue : une seule hauteur d'eau pour tout le donjon, lue dans la hauteur du monde. Sous la ligne, la vase a teint la pierre et l'algue a séché en coulures ; sur la ligne, un liseré de sel.
CRUE = dict(
    vase=(0.400, 0.375, 0.290), part=(0.94, 0.62), sur=(0.5, 2.9),      # teinte multipliée, sa part sous la ligne puis au pied, et entre quelles profondeurs elle s'éclaircit
    algue=(0.034, 0.050, 0.020), part_algue=0.72, sel=(0.600, 0.585, 0.540),
    lignes=((0.000, 0.022, 0.95), (0.150, 0.012, 0.50), (0.370, 0.015, 0.36), (0.900, 0.012, 0.22)),
    matieres=("Calcaire", "Dalle", "Strate", "Os", "Ecaille", "Ardoise"))
VELOURS = 1.35                            # le duvet des étoffes : elles s'éclairent quand on les voit de biais
# couleur et force des matières lumineuses
SEVE = dict(couleur=(1.0, 0.44, 0.085), sombre=(0.030, 0.014, 0.005), force=6.5)
BRAISE = dict(                            # la couleur de sommet A dit où elle couve ; la croûte est noire, la chaleur sort par ses fentes ; trop fort, l'image la blanchit
    froid=(0.62, 0.022, 0.002), couleur=(1.0, 0.155, 0.018), chaud=(1.0, 0.50, 0.12), force=1.9, fentes_m=0.34, croute=(0.014, 0.011, 0.010), cendre=(0.120, 0.108, 0.098))
LAMPE = dict(                             # une goutte de sève : dorée au coeur, rousse au bord, un fond trouble ; au-dessus de son niveau, un verre fumé
    fond=(0.55, 0.055, 0.004), bord=(1.0, 0.150, 0.010), coeur=(1.0, 0.600, 0.200), force=1.25, vide=(0.030, 0.011, 0.004), vide_lueur=0.10,
    veines_m=0.55, bulles_m=0.16, corps=(0.05, 0.018, 0.004), rugosite=0.12)
EAU = dict(couleur=(0.010, 0.070, 0.068), lueur=(0.02, 0.42, 0.38), rugosite=0.04)
CASCADE = dict(profond=(0.010, 0.330, 0.330), ecume=(0.50, 0.95, 0.91), fil=(0.42, 0.98), lueur=0.62, rugosite=0.12, opacite=(0.42, 0.97), chute_ms=6.5)
JOUR = dict(force=3.2)                    # la couleur vient de l'instance : patine, humide, cendre portent ici le rouge, le vert et le bleu
