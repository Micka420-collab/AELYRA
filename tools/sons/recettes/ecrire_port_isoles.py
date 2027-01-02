"""Écrit les recettes des sons isolés du port : bois et cordes, amarre, lanterne, goutte."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'outils'))
from chemins import ATELIER, RECETTES as R
M = 'brut/radio-aporee/port/aporee_61584_70831/PlatjadeMuroCanalSiuranamuelleflotantemadera.wav'
T = 'brut/radio-aporee/port/aporee_65563_75724/Harbour20241014174716.wav'
J = 'brut/radio-aporee/port/aporee_64136_73985/CreakingQuay.wav'
K = next((ATELIER / 'brut/radio-aporee/port/aporee_40403_46142').iterdir()).relative_to(ATELIER).as_posix()

# 1. Bois et cordes : de vraies planches qui travaillent, puis deux grincements d'un vrai quai de Tromsø
W = 'brut/bsd/812588.wav'
G, O, N = 'brut/bsd/802595.wav', 'brut/bsd/799523.wav', 'brut/bsd/820118.wav'     # plancher, grande porte de bois, enseigne de saloon : du vrai bois qui travaille
A = [(G, .04, 1.36), (J, 94.63, 95.86), (W, 12.58, 13.45), (W, 18.52, 19.62), (W, 13.74, 14.72), (J, 254.27, 255.45), (N, .62, 1.95), (O, 5.10, 6.38), (W, 28.88, 29.62), (W, 6.25, 6.92)]
json.dump([{'nom': f'S_Astra_Bois_Corde_{i+1:02d}', 'source': s, 'debut': a, 'fin': b, 'geste': 'le quai de bois travaille : il grince par à-coups' if s == J else 'les planches travaillent : elles grincent, puis lâchent',
            'canaux': 1, 'coupe_bas': 190 if s == J else 90, 'souffle': 10, 'entree_ms': 8, 'sortie_ms': 140, 'seuil_db': 26} for i, (s, a, b) in enumerate(A)], open(R / 'port-bois.json', 'w'), ensure_ascii=False, indent=1)

# 2. Amarre : l'amarre d'un ponton se tend (Tromsø), puis un canot touche le quai (prise de nuit, autre port)
B = [((T, 19.97, 22.98), (408.82, 409.14), 1180), ((T, 29.10, 30.28), (1097.84, 1098.08), 1120), ((T, 35.20, 37.45), (598.40, 598.95), 930), ((T, 38.14, 39.86), (534.12, 534.62), 1640),
     ((T, 56.98, 59.25), (410.76, 411.42), 1010), ((T, 78.86, 80.16), (532.25, 532.55), 1230), ((T, 113.60, 116.95), (568.94, 569.44), 1120), ((J, 83.56, 84.64), (539.60, 539.98), 1040)]
L = []
for i, ((s, a, b), (c, d), r) in enumerate(B):
    L.append({'nom': f'S_Astra_Amarre_{i+1:02d}', 'geste': "l'amarre se tend et gémit, puis la coque touche le quai", 'duree_s': round(max(b - a, r / 1000 + d - c) + .02, 3), 'entree_ms': 15, 'sortie_ms': 180,
              'couches': [{'source': s, 'debut': a, 'fin': b, 'niveau_db': 0, 'retard_ms': 0, 'role': 'amarre qui se tend', 'seuil_db': 26, 'coupe_bas': 330 if s == T else 190, 'souffle': 10, 'entree_ms': 15, 'sortie_ms': 180},
                          {'source': K, 'debut': c, 'fin': d, 'niveau_db': 2, 'retard_ms': r, 'role': 'coque contre le quai', 'seuil_db': 16, 'coupe_bas': 70, 'coupe_haut': 3500, 'souffle': 8, 'sortie_ms': 120}]})
json.dump(L, open(R / 'port-amarre.json', 'w'), ensure_ascii=False, indent=1)

# 3. Lanterne : une charnière rouillée qui grince, puis la cage d'une vraie lanterne
F, B = 'brut/fsd50k/', 'brut/bsd/'
S = [(F + '433749.wav', .0, .80), (B + '820118.wav', 9.06, 10.16), (B + '820118.wav', 14.76, 15.80), (B + '824572.wav', 7.87, 8.95), (B + '824572.wav', 17.95, 18.95), (F + '54269.wav', .62, 1.62), (F + '109825.wav', .0, .42), (F + '109826.wav', .06, .40)]
C = [(2.40, 2.62), (5.84, 6.04), (9.69, 9.86), (13.58, 13.78), (17.45, 17.61), (25.51, 25.70), (28.73, 28.86), (13.58, 13.78)]
L = []
for k, ((s, a, b), (c, d)) in enumerate(zip(S, C)):
    r = int(1000 * (b - a) * .86)
    L.append({'nom': f'S_Astra_Lanterne_{k+1:02d}', 'geste': 'la lanterne se balance : la charnière rouillée grince, la cage touche', 'duree_s': round(r / 1000 + (d - c) - .012, 3), 'entree_ms': 3, 'sortie_ms': 70,
              'couches': [{'source': s, 'debut': a, 'fin': b, 'niveau_db': 0, 'retard_ms': 0, 'role': 'charnière', 'seuil_db': 20, 'coupe_bas': 350, 'souffle': 8, 'sortie_ms': 60},
                          {'source': B + '813358.wav', 'debut': c, 'fin': d, 'niveau_db': -10, 'retard_ms': r, 'role': 'cage de la lanterne', 'seuil_db': 14, 'coupe_bas': 700}]})
json.dump(L, open(R / 'port-lanterne.json', 'w'), ensure_ascii=False, indent=1)

# 4. Goutte : un robinet au-dessus d'un seau plein, puis deux gouttes d'une autre prise
D = [('brut/bsd/807590.wav', a, b) for a, b in ((.0, .80), (1.0, 1.46), (1.655, 2.48), (2.745, 3.55), (3.855, 4.66), (4.985, 5.86), (6.12, 6.565), (6.57, 7.25))] + [('brut/fsd50k/273870.wav', 0., .30), ('brut/fsd50k/273869.wav', .03, .60)]
json.dump([{'nom': f'S_Astra_Goutte_{i+1:02d}', 'source': s, 'debut': a, 'fin': b, 'geste': "une goutte tombe dans l'eau", 'canaux': 1, 'coupe_bas': 120, 'seuil_db': 22, 'entree_ms': 1, 'sortie_ms': 120} for i, (s, a, b) in enumerate(D)], open(R / 'port-goutte.json', 'w'), ensure_ascii=False, indent=1)
