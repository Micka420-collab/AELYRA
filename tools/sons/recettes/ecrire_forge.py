"""Écrit recettes/forge.json et regles_forge.json : la forge, coups isolés, soufflet, trempe.

Usage : python -I ecrire_forge.py
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'outils'))
from chemins import RECETTES

F, R = [], {}
def famille(nom, duree, lignes, attendu=(), depart_ms=6, **commun):
    R[nom] = dict(n=len(lignes), duree=list(duree), attendu=list(attendu), depart_ms=depart_ms, **({'proches': .95} if nom.startswith('marteau') else {}))   # même barre, même enclume : le grave se répète, l'aigu change
    for k, (source, debut, fin, geste, *reste) in enumerate(lignes, 1):
        F.append(dict(nom=f'{nom}_{k:02d}', source=source, debut=debut, fin=fin, geste=geste, **{**commun, **(reste[0] if reste else {})}))

O = 'brut/forge/'
for n, f, t, s in (('marteau_rouge', '16_lokomo-a-100kg_1-red-glow4_4bar.wav', (0., 2.965, 5.975, 8.983), 'fer rouge'),
                   ('marteau_jaune', '17_lokomo-a-100kg_1-yellow-glow4_4bar.wav', (0., 2.978, 5.970, 8.928), 'fer jaune'),
                   ('marteau_blanc', '18_lokomo-a-100kg_1-white-glow4_4bar.wav', (0., 2.956, 5.970, 8.970), 'fer blanc, presque mou')):
    famille(n, (.8, 1.8), [(O + f, a, a + 1.45, f'un coup de marteau sur une barre, {s}, enclume de 100 kg') for a in t], ('bip', 'musique'), entree_ms=.3, sortie_ms=250)
famille('enclume_nue', (1., 2.3), [(O + f, 0., d, g) for f, d, g in (('01_lokomo-a-100kg-cold_2-on-back1_1bar.wav', 1.93, 'le marteau sonne sur la table de l’enclume de 100 kg'),
    ('10_lokomo-125kg-cold_2-16mm-steel1_1bar.wav', 2.16, 'coup sur une barre froide de 16 mm, enclume de 125 kg'), ('13_lokomo-125kg-cold_2-3mm-steel1_1bar.wav', 1.2, 'coup sur une tôle froide de 3 mm'),
    ('13_lokomo-125kg-cold_2b-3mm-steel1_1bar.wav', 1.27, 'même tôle, second coup'))], ('bip', 'musique'), entree_ms=.2, sortie_ms=250)
V = 'brut/vcsl/Idiophones/Struck Idiophones/Anvil/Anvil_Hit{}_v{}_rr1_Mid.wav'
for v, n in ((1, 'doux'), (2, 'moyen'), (3, 'fort')):
    famille(f'enclume_{n}', (.5, 1.9), [(V.format(h, v), 0., d, f'enclume qui chante, frappe {n}, place {h}') for h, d in ((1, {1: 1.25, 2: 1.3, 3: 1.85}[v]), (2, {1: 1.2, 2: 1.6, 3: 1.6}[v]), (3, {1: 1.05, 2: 1.1, 3: 1.45}[v]))], ('bip', 'musique'), entree_ms=.3, sortie_ms=200, coupe_bas=60)
B = 'brut/bsd/157735.wav'
famille('soufflet_souffle', (.5, .95), [(B, a, b, 'le soufflet se ferme : l’air entre dans la braise, le feu gronde') for a, b in ((.03, .68), (2.38, 3.14), (4.72, 5.55), (19.86, 20.62), (22.04, 22.82), (24.18, 25.05))], ('animal', 'moteur'), 500, entree_ms=45, sortie_ms=120, coupe_bas=45, seuil_db=34, caler=False)
famille('soufflet_aspire', (.5, .85), [(B, a, b, 'le soufflet s’ouvre et reprend de l’air') for a, b in ((1.20, 1.90), (3.62, 4.27), (18.775, 19.38), (21.04, 21.64), (23.28, 23.94))], ('animal', 'moteur'), 500, entree_ms=30, sortie_ms=90, coupe_bas=150, seuil_db=34, caler=False)
famille('trempe_entiere', (7.5, 9.), [(O + '110_steel_hot-to-water_4bar.wav', .125, 8.6, 'acier rouge plongé dans l’eau, de l’entrée jusqu’aux dernières bulles')], ('animal',), entree_ms=2, sortie_ms=900, coupe_bas=40)
famille('charbon', (2., 2.6), [(O + '55_forge_1-adding-coal_1bar.wav', 0., 2.53, 'une pelletée de charbon versée sur le feu')], ('animal',), 60, entree_ms=2, sortie_ms=150, coupe_bas=40)
famille('etau', (1.8, 2.3), [(O + '216_leg-vise_1-turn_1bar.wav', 0., 2.2, 'on serre l’étau à pied, premier tour'), (O + '216_leg-vise_2-turn_1bar.wav', .09, 2.18, 'on serre l’étau à pied, second tour')], ('animal',), 60, entree_ms=3, sortie_ms=120, coupe_bas=50)
famille('palan', (.7, 1.1), [(O + '198_chain-pulley-750kg_up-down_4bar.wav', a, b, 'la chaîne du palan court dans sa poulie') for a, b in ((0., .80), (2.92, 3.85), (4.44, 5.22), (5.84, 6.84), (7.35, 8.32), (8.94, 9.95))], ('animal',), 300, entree_ms=3, sortie_ms=120, coupe_bas=80)
famille('fer_au_feu', (.3, .45), [(O + '217_steel_drop-to-forge_1beat.wav', 0., .41, 'le fer posé dans la braise')], ('animal',), 20, entree_ms=.5, sortie_ms=90, coupe_bas=40)
(RECETTES / 'forge.json').write_text(json.dumps(F, ensure_ascii=False, indent=1), encoding='utf-8'); (RECETTES / 'regles_forge.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
(RECETTES / 'forge-boucle.json').write_text(json.dumps([dict(nom='foyer_forge_01', source=O + '58_forge_1-coal-burning_8bar.wav', debut=.4, longueur=20, fondu=3, coupe_bas=35, usage='foyer de forge au charbon, braise qui craque')], ensure_ascii=False, indent=1), encoding='utf-8')
print(len(F), 'sons,', len(R), 'familles')
