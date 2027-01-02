"""Écrit recettes/lot-betes.json : les bêtes et appels de « Le géant passe », avec passages et notes mesurées.

Usage : venv/bin/python -I recettes/ecrire_betes.py
Chaque passage est (début, fin, ce qu'on entend[, grave-aigu]) ; avec une bande, la hauteur tenue est mesurée ici
et la note est nommée avec la4 = 440 Hz. Rien n'est coupé ni modifié : le lot contient les fichiers d'origine.
"""
import json, pathlib, subprocess, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'outils'))
from chemins import ATELIER as R, RECETTES, RESEAU
from mesurer import lire

CC0, PDM = 'https://creativecommons.org/publicdomain/zero/1.0/', 'https://creativecommons.org/publicdomain/mark/1.0/'
NOMS = {'CC0-1.0': 'CC0 1.0', 'PDM-1.0': 'Domaine public (PDM 1.0)', 'CC-BY-3.0': 'CC BY 3.0', 'CC-BY-4.0': 'CC BY 4.0'}
LIENS = {CC0: 'CC0-1.0', PDM: 'PDM-1.0', 'https://creativecommons.org/licenses/by/3.0/': 'CC-BY-3.0', 'https://creativecommons.org/licenses/by/4.0/': 'CC-BY-4.0'}
GAMME = ['do', 'do#', 'ré', 'ré#', 'mi', 'fa', 'fa#', 'sol', 'sol#', 'la', 'la#', 'si']
def note(f): m = 69 + 12 * np.log2(f / 440); k = int(round(m)); return f"{GAMME[k % 12]}{k // 12 - 1}", int(round(100 * (m - k)))
def tenue(p, d, f, lo, hi, sr=16000, n=4096, h=320):
    """Partiel le plus fort entre lo et hi, toutes les 20 ms ; médiane des instants où il sort nettement du fond."""
    x = lire(p, d, f - d, sr, 1)[:, 0]; n = min(n, max(1024, 2 ** int(np.log2(max(len(x) // 2, 1024))))); w = np.hanning(n); q = np.fft.rfftfreq(4 * n, 1 / sr); m = (q >= lo) & (q <= hi); F = []
    for i in range(0, len(x) - n, h):
        S = np.abs(np.fft.rfft(x[i:i + n] * w, 4 * n))[m]; k = int(np.argmax(S))
        if 20 * np.log10(S[k] + 1e-9) - 20 * np.log10(np.median(S) + 1e-9) > 15: F.append(q[m][k])
    if len(F) < 5: return {}
    hz = float(np.median(F)); no, c = note(hz); return dict(hz=round(hz, 1), note=no, ecart_cents=c, hz_debut=round(float(np.mean(F[:5]))), hz_fin=round(float(np.mean(F[-5:]))))

# dossier, source, fichier local ou numéro, titre, à savoir, passages
L = [
 # 1. baleines : Halmyre
 ('baleines', 'noaa', 'SanctSound_CI02_05_humpbackwhale_20201014T134715Z.wav', 'Baleine à bosse, grondement puis longue plainte tenue, îles Channel, Californie', "La plus belle note tenue : 6 secondes qui descendent à la fin.", [(.4, 4.4, 'grondement', '100-1000'), (7, 13.6, 'longue plainte tenue', '500-1100')]),
 ('baleines', 'noaa', 'SanctSound_CI02_05_humpbackwhalesong_20201014T134727Z.wav', 'Baleine à bosse, une minute de chant, îles Channel, Californie', 'Suite de la prise précédente, douze secondes plus tard.', [(3, 7, 'plainte qui monte depuis le grave', '100-1000'), (12, 17, 'plainte', '100-1100'), (18.5, 25.5, 'longue plainte tenue', '500-1100'), (27, 29, 'appel', '100-1100'), (32, 36, 'plainte', '100-1100'), (41, 44, 'plainte', '100-1100')]),
 ('baleines', 'noaa', 'SanctSound_HI01_01_humpbackwhalesong_20190216T045823Z.wav', 'Baleine à bosse, une minute de chant, Hawaï', 'La plus propre : presque aucun bruit de mer entre les phrases.', [(5, 8, 'plainte', '200-1000'), (11.5, 14.5, 'plainte qui monte', '100-1000'), (18, 19, 'cri bref', '100-1500'), (27, 29, 'appel', '100-1500'), (32, 33, 'cri bref', '100-1500'), (34.5, 38.5, 'longue plainte', '200-1000'), (42, 44.5, 'plainte', '200-1000'), (52, 54, 'appel', '100-1500')]),
 ('baleines', 'noaa', 'SanctSound_SB03_09_humpackwhale_20200430T014300Z.wav', 'Baleine à bosse, sept appels, banc Stellwagen, Massachusetts', 'Appels courts et séparés, faciles à isoler.', [(1, 2, 'appel', '150-1500'), (4, 5, 'appel', '150-1500'), (7, 9, 'appel', '150-1500'), (10, 11, 'appel', '150-1500'), (13, 14.8, 'appel tenu', '300-1000'), (15.8, 17.8, 'appel tenu', '300-1000')]),
 ('baleines', 'noaa', 'SanctSound_OC02_02_humpbackwhale_20191024T074335Z.wav', "Baleine à bosse, une minute, côte Olympique, État de Washington", 'Deux registres : grave vers 390 Hz, aigu vers 900 Hz.', [(3.5, 6, 'plainte', '200-700'), (8, 13, 'longue note aiguë', '600-1200'), (19, 20, 'cri bref', '150-1500'), (23, 27, 'plainte', '150-1500'), (32, 33, 'cri bref', '150-1500'), (48, 50, 'plainte', '150-1500'), (56, 57, 'cri bref', '150-1500')]),
 ('baleines', 'noaa', 'SanctSound_HI03_01_humpbackwhalesong_20190130T144409Z.wav', 'Baleine à bosse, appels réguliers, Hawaï', 'Un appel court toutes les cinq à sept secondes : un pouls naturel.', [(0, 1.5, 'appel', '100-1500'), (5, 6.5, 'appel', '100-1500'), (10, 11.5, 'appel', '100-1500'), (23, 25, 'appel', '100-1500'), (29, 30.5, 'appel', '100-1500'), (35, 36.5, 'appel', '100-1500'), (42, 43.5, 'appel', '100-1500'), (49, 50.5, 'appel', '100-1500')]),
 ('baleines', 'noaa', 'SanctSound_HI05_01_humpbackwhalesong_20190101T105712Z.wav', 'Baleine à bosse, phrases répétées, Hawaï', 'Phrases de deux à trois secondes.', [(7, 9, 'phrase', '100-1500'), (10, 13, 'phrase', '100-1500'), (17, 19, 'phrase', '100-1500'), (21, 23, 'phrase', '100-1500'), (50, 53, 'phrase', '100-1500')]),
 ('baleines', 'noaa', 'SanctSound_CI05_03_bluewhale_20190926T230959Z_41dBgain_4xSpeed.wav', 'Baleine bleue, îles Channel, accélérée quatre fois par la NOAA', "Le chant réel est quatre fois plus lent et deux octaves plus bas, sous ce qu'une oreille entend bien : la NOAA l'a accéléré. À dire si on parle de vrai son.", [(1, 3, 'appel très grave', '30-400'), (4, 6, 'appel très grave', '30-400')]),
 ('baleines', 'noaa', 'SanctSound_OC02_02_bluewhale_20191028T005013Z_45dBgain_6xSpeed.wav', 'Baleine bleue, côte Olympique, accélérée six fois par la NOAA', "Même remarque : accélérée six fois par la NOAA.", [(2, 4, 'appel très grave', '30-500'), (4, 6, 'appel très grave', '30-500')]),
 ('baleines', 'noaa', 'SanctSound_OC03_02_killerwhale_20191128T091339Z.wav', 'Orques, côte Olympique', 'Cris aigus et perçants, autre couleur que la baleine.', [(1.5, 3, 'cri', '500-6000')]),
 ('baleines', 'noaa', 'SanctSound_MB01_05_killerwhale_20200423T164427Z.wav', 'Orque, baie de Monterey', 'Un seul cri.', [(2, 3, 'cri', '400-4000')]),
 # 3. éléphant : la toux de Cindre
 ('elephant', 'bsd', '819668', 'Éléphant : barrissement, grondement, souffle', "Un zoo, de tout près. Le barrissement est bref et vient en premier ; le grondement ensuite fait une vraie toux de géant.", [(0, .7, 'barrissement', '400-1500'), (1.6, 5.6, 'grondement', '60-400'), (6.2, 7.5, 'grand souffle')]),
 ('elephant', 'fsd', '35142', 'Éléphant qui gronde, Tanzanie', "Quatre grondements profonds de un à quatre secondes. Crédit obligatoire ; l'auteur précise que la prise est de G de Courtivron.", [(.9, 2.5, 'grondement', '60-500'), (3, 7.3, 'long grondement', '60-500'), (8.2, 10.4, 'grondement', '60-500'), (10.7, 14.9, 'long grondement', '60-500')]),
 ('elephant', 'bsd', '818986', 'Éléphant la nuit dans le Serengeti', 'Grondement plus faible, sous les grillons : en réserve.', [(5, 10, 'grondement sous les grillons', '40-400')]),
 # 4. grues : Pli des Semences, Aumelin
 ('grues', 'aporee', 'aporee_55027_62906', 'Grues cendrées en migration, la nuit, dans la brume, Landes', "La plus belle : la troupe passe au-dessus, la plus forte vers 345 s. Des voitures de 500 à 670 s : à éviter. Crédit obligatoire.", [(73, 130, 'troupe qui passe'), (247, 252, 'cri seul, proche', '500-2000'), (257, 258, 'cri seul, proche', '500-2000'), (262, 267, 'cris seuls', '500-2000'), (273, 280, 'cris seuls', '500-2000'), (285, 288, 'cris seuls', '500-2000'), (321, 383, 'grande troupe, au plus fort à 345 s')]),
 ('grues', 'aporee', 'aporee_33920_39015', 'Grues en migration, vague après vague, Linum, Allemagne', 'De jour, sur un grand marais.', [(91, 97, 'vague', '500-2000'), (247, 252, 'vague', '500-2000')]),
 ('grues', 'fsd', '424141', 'Deux grues qui se répondent', "Le couple demandé : la première appelle, la seconde répond un peu plus d'un ton plus haut.", [(.5, 1.25, 'la première appelle', '600-1400'), (1.25, 2.1, 'la seconde répond', '600-1400')]),
 ('grues', 'fsd', '424137', 'Grue seule, trois cris', 'Trois cris séparés par du silence.', [(.9, 1.7, 'cri', '600-1400'), (4.3, 5.1, 'cri', '600-1400'), (9, 10, 'cri', '600-1400')]),
 ('grues', 'fsd', '424140', 'Grues, cris rapprochés', 'Plusieurs oiseaux.', [(1, 4, 'cris', '600-1400'), (6, 7, 'cri', '600-1400'), (11, 16, 'cris', '600-1400')]),
 ('grues', 'nps', 'nri-SandhillCranesDENA.mp3', 'Grues du Canada, Denali, Alaska', 'Troupe dense, roulement continu.', [(0, 6.3, 'troupe')]),
 # 5. phoques : Grève des Mues
 ('phoques', 'aporee', 'aporee_64969_75046', 'Phoque barbu sous la banquise, Svalbard', "La trouvaille : un chant qui descend en spirale pendant près de trente secondes, comme une scie musicale. On dirait un esprit. Rien d'autre autour.", [(15, 43, 'longue spirale qui descend', '200-2500'), (43, 52, 'le plus beau passage', '400-1500'), (52, 68, 'suite', '200-1500'), (68, 94, 'fin de la spirale, grave', '150-800')]),
 ('phoques', 'aporee', 'aporee_58972_67674', "Phoques gris qui hurlent sur la plage de Winterton, Angleterre", "Vrais hurlements, avec la mer. Éviter 70-77 s (une parole probable) et 340-470 s (hélicoptère) : aucune autre parole reconnue.", [(56, 69, 'hurlements', '200-1000'), (78, 99, 'hurlements', '200-1000'), (233, 251, 'hurlements', '200-1000'), (304, 320, 'hurlements', '200-1000'), (542, 576, 'hurlements', '200-1000')]),
 ('phoques', 'aporee', 'aporee_47099_53528', 'Phoques gris, Donna Nook, Angleterre', 'Un hurlement net. Crédit obligatoire.', [(6, 11, 'hurlement', '150-1000')]),
 ('phoques', 'aporee', 'aporee_33076_38010', 'Éléphants de mer, Mexique', "Claquements de gorge énormes, plus monstre que phoque. Crédit obligatoire.", [(1158, 1165, 'rugissement de gorge'), (1166, 1172, 'rugissement de gorge'), (1176, 1180, 'rugissement de gorge')]),
 # 6. marais : Vannes-Basses
 ('marais', 'aporee', 'aporee_63811_73552', 'Butor étoilé, une nuit après la tempête, Suffolk, Angleterre', "Le souffle grave du butor, en séries de quatre à six coups. Le plus fort : 592-609 s. Bruits d'animaux vers 115 et 477-493 s.", [(2, 14, 'série', '90-250'), (28, 38, 'série', '90-250'), (67, 80, 'série', '90-250'), (169, 181, 'série', '90-250'), (264, 275, 'série', '90-250'), (295, 322, 'longue série', '90-250'), (416, 430, 'série', '90-250'), (592, 609, 'la série la plus forte', '90-250'), (676, 687, 'série', '90-250')]),
 ('marais', 'nps', 'nri-AlligatorEVER1.mp3', 'Alligator qui gronde, Everglades, Floride', "Très grave, autour de 50 Hz, avec le crépitement de l'eau : à entendre au casque ou sur un caisson.", [(1, 4, 'grondement', '30-120'), (7.5, 12, 'grondement', '30-120'), (15, 19, 'grondement', '30-120'), (22, 25, 'grondement', '30-120')]),
 # 7. horloge : Ostrelle
 ('horloge', 'aporee', 'aporee_37397_42822', "Cœur de la tour de l'horloge de Sarajevo", "Le battement demandé : un coup par seconde environ, qui boite un peu (0,90 puis 1,08 s), sans sonnerie.", [(0, 60, 'battement lent')]),
 ('horloge', 'aporee', 'aporee_42072_47963', "Mécanisme de l'horloge de l'hôtel de ville de Leszno, Pologne", 'Un coup toutes les 1,98 s ; le passage le plus net est court.', [(18, 28.5, 'battement très lent')]),
 # 8. chevaux : Vallée de Lauze
 ('chevaux', 'fsd', '194982', 'Troupeau de chevaux sauvages qui court', 'La horde demandée, sur herbe. Crédit obligatoire.', [(4, 12, 'la horde au plus fort')]),
 ('chevaux', 'fsd', '189737', 'Un cheval au galop', 'Un seul cheval, net. Crédit obligatoire.', [(4, 13, 'galop')]),
 ('chevaux', 'fsd', '41180', 'Galop puis hennissement', 'Crédit obligatoire.', [(0, 4, 'galop'), (14.3, 15.5, 'hennissement', '400-2500')]),
 ('chevaux', 'fsd', '23500', 'Sabots sur une route', 'Sabots sur sol dur, allure régulière du début à la fin.', [(0, 13.4, 'sabots')]),
 # 9. fauves : Frontière des Sutures
 ('fauves', 'fsd', '223978', 'Plainte de lion', 'Huit grondements seuls, de plus en plus espacés.', [(0, 2, 'plainte', '60-500'), (3.6, 5.8, 'plainte', '60-500'), (7, 9, 'plainte', '60-500'), (10.5, 12.3, 'plainte', '60-500'), (13.4, 15.2, 'plainte', '60-500'), (17, 18.7, 'plainte', '60-500'), (19.7, 20.6, 'plainte', '60-500'), (21.6, 23.2, 'plainte', '60-500')]),
 ('fauves', 'fsd', '69571', 'Deux lions', 'Grondements qui se suivent.', [(4.8, 6, 'grondement', '60-400'), (7.5, 8.7, 'grondement', '60-400'), (10, 11, 'grondement', '60-400'), (12, 14, 'grondement', '60-400'), (16, 18, 'grondement', '60-400')]),
 ('fauves', 'fsd', '97380', 'Rugissement de lion', "Éviter 1,5-6,8 s, on entend un sifflement. Crédit obligatoire.", [(7, 9, 'rugissement', '60-500'), (14, 15, 'rugissement', '60-500')]),
 ('fauves', 'nps', 'nri-BearwithCubsDENA.mp3', 'Ourse et ses oursons, Denali, Alaska', 'Plutôt des plaintes que des grondements.', [(0, 6.3, 'plaintes', '150-1000')]),
 # 10. cornes : Vesperine, et remplaçantes de la conque
 ('cornes', 'bsd', '806021', "Corne de brume d'un navire, sous la corne, mer du Nord", "La grande corne demandée : un seul souffle grave de cinq secondes, très au-dessus de la mer, sans écho.", [(6.1, 11.1, 'souffle de corne', '80-400')]),
 ('cornes', 'aporee', 'aporee_38137_43620', 'Corne de brume de Seahouses, Northumberland', "Cinq souffles de neuf secondes séparés par la mer seule. Timbre doux, entre le cor et la conque : ma proposition pour remplacer la conque. Crédit obligatoire.", [(83, 92, 'souffle', '200-400'), (181, 190, 'souffle', '200-400'), (279, 288, 'souffle', '200-400'), (377, 386, 'souffle', '200-400'), (475, 484, 'souffle', '200-400')]),
 ('cornes', 'bsd', '352374', "Trois coups de corne d'un grand navire, Hambourg", "Le troisième coup laisse neuf secondes d'écho naturel sur le fleuve.", [(0, 5.5, 'premier coup', '150-400'), (6, 12, 'deuxième coup', '150-400'), (13, 19, 'troisième coup', '150-400'), (19, 28, 'écho naturel')]),
 ('cornes', 'fsd', '325542', 'Sirène de brume au loin, port finlandais', 'Trois signaux. Crédit obligatoire.', [(.8, 5, 'signal', '150-400'), (9.2, 13.5, 'signal', '150-400'), (17.8, 22, 'signal', '150-400')]),
 ('cornes', 'bsd', '833643', 'Cornes de brume du Golden Gate', 'Très grave ; quelques voitures sur le pont. Crédit obligatoire.', [(3.7, 6, 'corne', '60-200'), (23.5, 26, 'corne', '60-200')]),
 ('cornes', 'fsd', '234681', 'Corne de brume, deux souffles', 'Crédit obligatoire.', [(.9, 3.8, 'souffle', '150-400'), (5.3, 8.3, 'souffle', '150-400')]),
 ('cornes', 'fsd', '371290', 'Corne de brume, quatre souffles', 'Quatre souffles de trois secondes.', [(0, 4, 'souffle', '150-400'), (5, 9, 'souffle', '150-400'), (11, 14, 'souffle', '150-400'), (15, 17.5, 'souffle', '150-400')]),
 ('cornes', 'aporee', 'aporee_33206_38180', 'Corne de brume du cap Lizard sous la pluie, Cornouailles', 'Un son toutes les 30 secondes, plus aigu, avec la pluie.', [(46, 49, 'souffle', '300-900'), (76, 79, 'souffle', '300-900'), (135.5, 138.5, 'souffle', '300-900'), (165, 168, 'souffle', '300-900'), (196, 199, 'souffle', '300-900')]),
 # en plus : brame de Bourgogne
 ('cerf', 'bsd', '826419', 'Brame du cerf, Bourgogne, première prise', "Léger bourdonnement électrique : couper sous 120 Hz.", [(14, 18, 'brame', '100-1000'), (20.5, 22, 'brame', '100-1000')]),
 ('cerf', 'bsd', '826420', 'Brame du cerf, Bourgogne, deuxième prise', 'Même remarque.', [(7, 9.7, 'brame', '100-1000'), (10.5, 12, 'brame', '100-1000'), (13.8, 14.8, 'brame', '100-1000')]),
 ('cerf', 'bsd', '826421', 'Brame du cerf, Bourgogne, troisième prise', 'Même remarque.', [(6, 8.3, 'brame', '100-1000'), (25.8, 28.5, 'brame', '100-1000'), (28.7, 30, 'brame', '100-1000')]),
]
TRI = {x['objet']: x for x in json.load(open(R / 'rapports/tri-betes.json'))} | {x['objet']: x for x in json.load(open(R / 'rapports/betes-aporee.json'))}
NOAA = {x['fichier']: x for x in json.load(open(R / 'rapports/betes-noaa.json'))}; NPS = json.load(open(R / 'rapports/betes-nps.json'))
DATA = 'https://catalog.data.gov/dataset/sanctsound-raw-passive-acoustic-data'

def source(s, k):
    if s == 'noaa':
        x = NOAA[k]; j = next(t for t in k.split('_') if t[:2] == '20' and 'T' in t)
        return R / x['chemin'], k, dict(auteur='NOAA Office of National Marine Sanctuaries et U.S. Navy, projet SanctSound', licence='CC0-1.0', licence_url=CC0, page=DATA, url=x['url'], date=f'{j[:4]}-{j[4:6]}-{j[6:8]}', md5_publie=x['md5_serveur'], credit='SanctSound, NOAA Office of National Marine Sanctuaries et U.S. Navy, 2020, NOAA National Centers for Environmental Information, https://doi.org/10.25921/saca-sp25, CC0 1.0')
    if s == 'nps':
        x = NPS[k]; return R / 'brut/betes/nps' / k, k, dict(auteur='National Park Service', licence='Domaine public', licence_url='https://www.nps.gov/subjects/sound/gallery.htm', page=x['page'], url=x['adresse'], date=None, credit='National Park Service, Natural Sounds and Night Skies Division')
    if s == 'aporee':
        x = TRI[k]; assert x['origine'] == 'original', k; p = R / x['local']; a = x['auteur'].split('@')[0]; l = LIENS[x['licence_url'].replace('http://', 'https://')]
        return p, f"{k}__{p.name[-60:].lstrip('_')}", dict(auteur=a, licence=l, licence_url=x['licence_url'], page=x['page'], url=x['url'], date=x['date'], titre_origine=x['titre'], md5_publie=x['md5_publie'], credit=f"« {x['titre']} », {a}, radio aporee ::: maps, {x['page']}, {NOMS[l]}")
    d = R / ('brut/bsd' if s == 'bsd' else 'brut/fsd50k'); x = json.load(open(d / f'{k}.json')); a = x['auteur'].split('@')[0]; l = LIENS[x['licence_url'].replace('http://', 'https://')]
    return d / f'{k}.wav', f"{s}_{k}.wav", dict(auteur=a, licence=l, licence_url=x['licence_url'].replace('http://', 'https://'), page=x['page'], url=x['archive'], date=None, titre_origine=x['titre'], archive=x['archive'], fichier_source=x['fichier_source'], credit=f"« {x['titre']} », {a}, {x['page']}, {NOMS[l]}")

F = []; vus = []
for dos, s, k, titre, savoir, P in L:
    p, nom, d = source(s, k); assert p.exists(), p
    j = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=sample_rate,channels,bit_rate,codec_name,bits_per_raw_sample,bits_per_sample:format=duration', '-of', 'json', str(p)], capture_output=True, text=True, check=True).stdout); a = j['streams'][0]; du = float(j['format']['duration']); Q = []
    for t in P:
        assert 0 <= t[0] < t[1] <= du + .2, (k, t, du); q = dict(debut=t[0], fin=round(min(t[1], du), 2), quoi=t[2])
        if len(t) > 3: q |= tenue(p, t[0], min(t[1], du), *map(float, t[3].split('-')))
        Q.append(q)
    if d['licence'].startswith('CC-BY') and 'Crédit obligatoire' not in savoir: savoir = (savoir + ' Crédit obligatoire.').strip()
    F.append(dict(local=str(p), fichier=f'{dos}/{nom}', titre=titre, **{**d, 'licence': NOMS.get(d['licence'], d['licence'])}, duree=round(du, 2), hz=int(a['sample_rate']), canaux=a['channels'], codec=a['codec_name'], debit_kbs=round(int(a.get('bit_rate') or 0) / 1000) or None, usage=dos, a_savoir=savoir, passages=Q, credit_obligatoire=d['licence'].startswith('CC-BY')))
    print(f"{dos:9} {nom[:58]:58} {du:7.1f} s {a['sample_rate']} {a['channels']}c {d['licence']:9} {d['auteur'][:20]:20} " + ' ; '.join(f"{q['debut']}-{q['fin']} {q.get('note', '')} {q.get('hz', '')}" for q in Q))
by = [x for x in F if x['credit_obligatoire']]
T = """Bêtes, cornes et horloges de « Le géant passe » : d'où viennent ces enregistrements et ce qu'ils permettent
Licences lues fiche par fiche le 30 décembre 2026. Aucun fichier de ce lot n'interdit la vente d'un jeu.

1. SanctSound_… : NOAA Office of National Marine Sanctuaries et U.S. Navy. CC0 1.0, indiquée par la fiche officielle
   https://catalog.data.gov/dataset/sanctsound-raw-passive-acoustic-data ; travail d'agents publics américains.
   La NOAA demande de citer : "NOAA Office of National Marine Sanctuaries and U.S Navy. 2020. SanctSound Raw Passive Acoustic
   Data. NOAA National Centers for Environmental Information. https://doi.org/10.25921/saca-sp25"
2. nri-… : National Park Service, https://www.nps.gov/subjects/sound/gallery.htm
   "The files are in the public domain and may be downloaded. Enjoy, and please give the appropriate credit."
3. aporee_… : carte sonore radio aporee ::: maps, sur archive.org. Domaine public (Public Domain Mark 1.0) ou CC BY 3.0, selon la fiche.
4. fsd_… : FSD50K, Zenodo 4060432. CC0 1.0 ou CC BY 3.0, selon la fiche.
5. bsd_… : Broad Sound Dataset, Zenodo 19187100 et 19868804. CC0 1.0 ou CC BY 4.0, selon la fiche.

Crédit obligatoire (CC BY), texte prêt dans « credit » de fiches.json :
""" + ''.join(f"- {x['fichier']} : {x['credit']}\n" for x in by) + """
Les noms et licences des sons fsd_ et bsd_ sont ceux du jour où ces recueils ont été faits ; ils ont pu changer sur Freesound depuis.

Cherché et non pris, faute de droit de vendre : appels de bergères nordiques (kulning), cors de vache et näverlur du Zenodo 5608239
(l'article qu'ils accompagnent interdit l'usage commercial), conques néolithiques de Catalogne (CC BY-NC-SA), éléphants de Cornell
(permission à demander), baleines du parc de Glacier Bay (le parc demande de vérifier à qui elles appartiennent).

------------------------------------------------------------ texte de la CC BY 3.0

""" + (RESEAU / 'lic/licenses_by_3.0_legalcode.txt').read_text(errors='replace') + "\n------------------------------------------------------------ texte de la CC BY 4.0\n\n" + (RESEAU / 'lic/licenses_by_4.0_legalcode.txt').read_text(errors='replace')
N = ["Enregistrements d'origine, entiers et sans traitement. « passages » donne en secondes les moments nets, avec la hauteur tenue mesurée (hz), la note la plus proche (la4 = 440 Hz) et l'écart en centièmes de demi-ton.",
     "Les sons fsd_ et bsd_ viennent de recueils de recherche : mono, 44,1 kHz, 16 bits, 30 secondes au plus.",
     "Deux baleines bleues ont été accélérées par la NOAA (4 et 6 fois) pour qu'on les entende.",
     "Passages relevés par mesure, spectrogramme et reconnaissance automatique. Personne n'a encore écouté.",
     "Sans source libre pour la vente : la conque, le cor des Alpes et l'appel de berger chanté (kulning)."]
json.dump(dict(lot='betes', titre='Les bêtes et les appels de « Le géant passe »', pour='Créer la musique et les ambiances', licence_texte=T, notes=N, fiches=F), open(RECETTES / 'lot-betes.json', 'w'), ensure_ascii=False, indent=1)
print(len(F), 'fichiers,', sum(pathlib.Path(x['local']).stat().st_size for x in F) // 10**6, 'Mo,', sum(len(x['passages']) for x in F), 'passages,', len(by), 'crédits obligatoires')
