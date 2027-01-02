"""Écrit recettes/interface.json et regles_interface.json : gestes courts et secs pour l'interface, tous enregistrés sur de vrais objets.

Usage : python -I ecrire_interface.py
"""
import json, pathlib, sys
import soundfile as sf
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'outils'))
from chemins import ATELIER, RECETTES

F, R = [], {}
def famille(nom, duree, lignes, attendu=(), depart_ms=120, **commun):
    R[nom] = dict(n=len(lignes), duree=list(duree), attendu=list(attendu), depart_ms=depart_ms)
    for k, (source, debut, fin, geste, *reste) in enumerate(lignes, 1):
        F.append(dict(nom=f'{nom}_{k:02d}', source=source, debut=debut, fin=fin, geste=geste, **{**dict(entree_ms=1, sortie_ms=45, seuil_db=28), **commun, **(reste[0] if reste else {})}))
def de(i, geste, *bornes):
    s = f'brut/{"bsd" if int(i) > 790000 else "fsd50k"}/{i}.wav'; return [(s, a, b, geste) for a, b in bornes]
def dc(chemin, geste, *bornes): return [(f'brut/designers-choice/{chemin}_Nicholas_Judy_TDC.wav', a, b, geste) for a, b in bornes]
O, B = 'Designers-Choice-Collection-Objects/', 'bois/Designers-Choice-Collection-Wood/WOODImpt-'

P = 'papier/' + O + 'OBJBook-Blue_Snowball_Microphone_Book_Page_Turn_'
def serie(geste, *ids): return [(f'brut/fsd50k/{i}.wav', 0., None, geste) for i in ids]   # prises déjà isolées par leur auteur : on garde tout

famille('parchemin', (.15, .65), de(112579, 'un vieux parchemin épais qu’on déroule ou qu’on froisse', (0., .42), (1.28, 1.75), (3.45, 4.05), (5.14, 5.62), (8.10, 8.32), (8.55, 8.80), (9.55, 10.15)), coupe_bas=90)
famille('page', (.4, 1.2), [l for n, a, b in (('01', .09, .93), ('02', .19, 1.01), ('05', .50, 1.32), ('06', .52, 1.39)) for l in dc(P + n, 'une page de livre tourne', (a, b))] +
        de(828802, 'une grande page de papier tourne', (.02, .52)) + de(811255, 'une page de carnet tourne', (0., 1.13)) + de(827488, 'une page de livre tourne', (.15, .90)), souffle=8, coupe_bas=120, sortie_ms=80)
famille('papier', (.5, 1.45), de(371897, 'un papier se froisse dans la main', (1.13, 1.70)) + de(332112, 'une grande feuille qu’on ouvre d’un coup', (.15, 1.54)), coupe_bas=100, sortie_ms=80)
famille('plume', (.4, 1.), dc('plume/' + O + 'OBJWrite-Blue_Snowball_Microphone_MCU_Quill_Pen_Writing', 'une plume d’oie gratte le papier', (2.85, 3.40), (14.05, 14.75), (16.18, 17.10)), coupe_bas=250, souffle=8)
famille('piece_gagnee', (.25, .6), serie('une pièce tombe sur un tas de pièces', 393777, 393908, 393909, 393910, 393911, 163452, 368203), ('bip', 'musique'), coupe_bas=120)
famille('pieces_etouffees', (.4, 1.35), serie('des pièces tombent dans un tissu : la bourse ou la poche', 336575, 336574, 336573, 336572, 336579, 336578, 336577, 336576, 336580), ('bip', 'musique'), coupe_bas=90, depart_ms=250)
famille('bourse_prise', (.3, .65), de(807645, 'on attrape une bourse pleine', (1.50, 1.96), (4.50, 4.99), (7.38, 7.78), (10.33, 10.86), (17.42, 17.86), (20.45, 21.0)), ('bip', 'musique'), depart_ms=400, coupe_bas=70)
famille('bourse_posee', (.3, .6), de(807645, 'une bourse pleine tombe sur la table', (.01, .43), (3.06, 3.48), (6.19, 6.63), (8.97, 9.42), (11.89, 12.36), (19.04, 19.52)), ('bip', 'musique'), depart_ms=150, coupe_bas=45)
famille('bourse_secouee', (.8, 1.1), de(807645, 'on secoue la bourse, les pièces roulent', (25.25, 26.22), (26.46, 27.46), (28.20, 29.20)), ('bip', 'musique'), coupe_bas=90, sortie_ms=80)
famille('cuir_pose', (.25, .65), de(829198, 'une ceinture de cuir roulée qu’on pose sur la table', (.46, .80), (1.86, 2.36), (5.56, 5.97), (10.02, 10.41), (11.90, 12.32), (13.74, 14.33), (17.50, 18.02), (18.76, 19.19)), depart_ms=200, coupe_bas=70)
famille('cuir_pris', (.9, 1.2), de(829198, 'on reprend la ceinture de cuir', (3.64, 4.62), (21.05, 22.15)), depart_ms=300, coupe_bas=70)
famille('cuir_craque', (.15, .65), de(127555, 'le cuir se plie et craque', (.55, .91), (1.03, 1.49), (2.41, 2.99), (3.24, 3.41), (7.11, 7.38)), ('animal',), coupe_bas=90)
famille('tissu', (.5, 1.2), de(806646, 'une grosse étoffe de coton qu’on froisse', (1.05, 1.75), (2.64, 3.64), (5.52, 6.30), (14.10, 14.90), (20.30, 20.95), (21.75, 22.82), (24.25, 25.15), (25.55, 26.50)), depart_ms=600, coupe_bas=90, souffle=10, sortie_ms=90)
famille('etoffe_claque', (.35, .55), de(817062, 'une étoffe fend l’air', (.16, .62), (1.73, 2.20)) + de(389170, 'une étoffe de coton fend l’air', (.03, .50)), coupe_bas=70, souffle=6, sortie_ms=80)
famille('bois_pose', (.25, .85), serie('un petit objet de bois posé d’un coup', 406273, 406272, 406271, 406270, 406277, 406276, 406275, 406274, 406278), coupe_bas=60)
famille('petit_bois_tombe', (.4, .6), dc(B + 'Blue_Snowball_Microphone_CU_Small_Pile_of_Twigs_Drop_to_Floor', 'un petit tas de brindilles tombe', (0., .48)) + dc(B + 'CU_Sticks_Small_Dropping', 'de petits bâtons tombent', (0., .56)), coupe_bas=110)
famille('des', (.75, 1.5), de(829639, 'un dé roule sur le bois', (9.16, 9.96), (11.76, 12.67), (15.12, 16.06), (17.65, 18.78)) + de(832754, 'quatre dés roulent sur le bois', (10.76, 11.72)) + de(808134, 'des dés roulent sur la table', (.01, 1.45)), coupe_bas=70, sortie_ms=70)
famille('cles', (.3, .7), serie('un trousseau de clés', 336198, 336197, 336196, 336195, 336202, 336201, 336200, 336199, 336204, 336203), ('bip', 'musique'), coupe_bas=150)
famille('equiper_metal', (.7, 1.1), de(829499, 'on saisit une arme ou une pièce d’armure', (.04, .96), (1.32, 2.42), (2.76, 3.74), (4.21, 5.02)), ('bip', 'musique'), depart_ms=400, coupe_bas=60)
T = 'tiroir/Designers-Choice-Collection-Drawers/DRWRWood-Samsung_Galaxy_Smartphone_Drawer_Antique_Open_Close'
famille('tiroir_ouvre', (.7, .95), dc(T, 'un vieux tiroir de bois s’ouvre', (7.29, 8.12), (10.41, 11.23)), depart_ms=400, coupe_bas=70, souffle=6)
famille('tiroir_ferme', (.4, 1.35), dc(T, 'un vieux tiroir de bois se ferme', (5.64, 6.60), (72.64, 73.86)), depart_ms=600, coupe_bas=70, souffle=6)
for f in F:
    if f['fin'] is None: f['fin'] = round(sf.info(str(ATELIER / f['source'])).duration, 3)
(RECETTES / 'interface.json').write_text(json.dumps(F, ensure_ascii=False, indent=1), encoding='utf-8'); (RECETTES / 'regles_interface.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
print(len(F), 'sons,', len(R), 'familles')
