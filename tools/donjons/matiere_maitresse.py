"""La matière maîtresse, décrite une seule fois : Blender et Unreal lisent les mêmes nombres.

Un seul programme pour tout le donjon. Chaque instance porte quatre valeurs (patine, humidité, cendre, hasard) :
le même mur est neuf près du quai, vert au milieu, noir de suie en bas, sans une matière ni un appel de dessin de plus.
"""
VIEILLIR = dict(
    ton=(0.84, 1.40),                     # clair ou sombre selon le bloc (couleur de sommet R)
    crasse=0.66,                          # assombrit les creux (couleur de sommet V)
    arete=0.38,                           # éclaircit les arêtes usées (couleur de sommet B)
    echelle_masques_m=6.0,                # largeur du monde couverte par l'image de masques
    patine_sombre=(0.022, 0.092, 0.078), patine_claire=(0.115, 0.345, 0.275), patine_rugosite=0.78,
    mousse_sombre=(0.018, 0.030, 0.007), mousse_claire=(0.150, 0.185, 0.045),   # la patine verdit sur ce qui regarde le ciel
    mousse_part={"Dalle": 0.42},          # un sol où l'on marche garde moins de mousse ; 1 pour les autres matières
    cendre=(0.235, 0.220, 0.205), cendre_rugosite=0.95,
    eau_assombrit=0.50, eau_rugosite=0.10, flaque_rugosite=0.085,
)
# couleur et force des matières lumineuses
SEVE = dict(couleur=(1.0, 0.44, 0.085), sombre=(0.030, 0.014, 0.005), force=6.5)
BRAISE = dict(couleur=(1.0, 0.17, 0.022), force=1.6)     # la couleur de sommet A dit où elle couve ; plus fort, l'image la blanchit
LAMPE = dict(bord=(1.0, 0.17, 0.012), coeur=(1.0, 0.56, 0.17), force=1.15, veines_m=1.3)     # une goutte de sève : rousse au bord, dorée au coeur, traversée de veines
EAU = dict(couleur=(0.010, 0.070, 0.068), lueur=(0.02, 0.42, 0.38), rugosite=0.04)
CASCADE = dict(profond=(0.010, 0.330, 0.330), ecume=(0.50, 0.95, 0.91), fil=(0.42, 0.98), lueur=0.62, rugosite=0.12, opacite=(0.42, 0.97), chute_ms=6.5)
JOUR = dict(force=3.2)                    # la couleur vient de l'instance : patine, humide, cendre portent ici le rouge, le vert et le bleu
