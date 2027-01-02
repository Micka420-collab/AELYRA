"""Recette des dix bruits de harnais à poser par-dessus les pas : une seule prise, calée sur une attaque franche.

Coupe-bas à 350 Hz : il ne reste aucun choc sourd qui ressemblerait à une semelle.
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'outils'))
from chemins import RECETTES
F = [(3.222, 3.47), (3.708, 3.99), (6.160, 6.42), (9.585, 9.80), (12.572, 12.86), (13.640, 13.86), (15.025, 15.30), (16.620, 16.83), (8.295, 8.56), (10.935, 11.16)]
L = [dict(nom=f'S_Astra_Pas_Armure_{k:02d}', source='brut/bsd/805470.wav', debut=a, fin=b, geste="harnais qui bouge : boucles et crochets de métal sur des sangles, sans bruit de semelle", coupe_bas=350, entree_ms=1, sortie_ms=90, seuil_db=26, canaux=1) for k, (a, b) in enumerate(F, 1)]
(RECETTES / 'port-armure.json').write_text(json.dumps(L, ensure_ascii=False, indent=1)); print(len(L))
