"""Écrit la recette des bruits des 46 grandes scènes de l'année : Titans qui respirent, deux clés, chaises, dalles, vaisselle, oiseaux…

Usage : python -I ecrire_histoire.py
Écrit histoire.json (monter.py) et regles_histoire.json (controler.py).
Ni les treize coups, ni la musique, ni la voix derrière la porte, ni les pas d'Oréa : c'est l'atelier de musique qui les fait.
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'outils'))
from chemins import RECETTES

L, R = [], {}
APOREE = 'brut/radio-aporee/histoire'
def fsd(lot, i): return f'brut/fsd50k/histoire-{lot}/{i}.wav'
def bsd(lot, i): return f'brut/bsd/histoire-{lot}/{i}.wav'

def p(source, debut, fin, role, niveau=0., a=0., **k):
    """Une piste : l'extrait, ce qu'il apporte, son niveau (dB) et l'instant où il entre."""
    return dict(source=source, debut=debut, fin=fin, role=role, niveau_db=niveau, a=a, **{**dict(caler=False, entree_ms=4, sortie_ms=60), **k})
def semis(role, prises, n, graine, de, jusqu, niveau=0., **k):
    """n passages tirés au sort parmi les prises, avec une graine fixe."""
    s = {c: k.pop(c) for c in ('vitesse', 'place', 'coupe_haut', 'densite', 'ecart_s') if c in k}
    return dict(role=role, prises=[list(q) for q in prises], semis=dict(n=n, graine=graine, de=de, jusqu=jusqu, niveau_db=niveau, **s), **{**dict(caler=False, entree_ms=4, sortie_ms=60), **k})
def famille(nom, geste, montages, attendu=(), depart_ms=120, proches=None, **commun):
    """montages : (durée, pistes[, réglages]). attendu : mots que les juges peuvent confondre avec ce geste. proches : ressemblance tolérée, quand c'est le même objet qui sonne."""
    R[nom] = {**dict(n=len(montages), duree=[round(.9 * min(m[0] for m in montages), 2), round(1.1 * max(m[0] for m in montages), 2)], attendu=list(attendu), depart_ms=depart_ms, **({'proches': proches} if proches else {}))}
    for k, (duree, pistes, *reste) in enumerate(montages, 1): L.append(dict(nom=f'{nom}_{k:02d}', geste=geste, duree_s=duree, pistes=pistes, **{**commun, **(reste[0] if reste else {})}))

# --- Les Titans : une poitrine humaine très ralentie, et sous elle un lieu réel qui respire (rocher de Royan, trou souffleur d'Islay, mer de Crète).
ROYAN, ISLAY, CRETE = [f'{APOREE}/souffle/{f}' for f in ('aporee_28417_32754/capsRoyanWeirdrockbreathinglikeadragon.mp3', 'aporee_40277_45995/1805220653IslayBlowholeextract.mp3', 'aporee_44451_50540/1644balosbreathingsea.wav')]
HOMME_A, HOMME_B, HOMME_C, FEMME = fsd('respire', 146769), fsd('respire', 345459), fsd('respire', 361869), bsd('souffle', 800927)
CHARBON, CHOC = 'brut/forge/55_forge_1-adding-coal_1bar.wav', fsd('titan', 232358)
def inspire(T): return [[0, -26], [.12 * T, -12], [.45 * T, -3], [.78 * T, 0], [.93 * T, -5], [T, -30]]
def expire(T): return [[0, -14], [.06 * T, -3], [.16 * T, 0], [.45 * T, -5], [.75 * T, -13], [T, -34]]
def accroche(T, k=.76, creux=-12):
    """L'inspiration de Cindre accroche, tout en haut : un trou bref, puis l'air passe d'un coup."""
    return [[0, -26], [.12 * T, -12], [.45 * T, -3], [(k - .03) * T, 0], [k * T, creux], [(k + .025) * T, creux], [(k + .04) * T, 1], [.93 * T, -4], [T, -30]]
def souffle(T, sens, poitrine, lieu, *plus, **k):
    """poitrine : (prise, debut, fin, coupe_haut, pente) lue pour durer T ; lieu : (prise, debut, niveau, coupe_haut)."""
    (s, a, b, haut, pente), (f, fa, fn, fh) = poitrine, lieu; c = {'courbe': sens(T)} if sens is accroche else {}
    return (round(T + .05, 2), [p(s, a, b, 'poitrine humaine ralentie', vitesse=round((b - a) / T, 4), coupe_bas=60, coupe_haut=haut, pente_haut=pente, entree_ms=60, sortie_ms=120, **c),
                                p(f, fa, fa + T, 'lieu qui respire', fn, coupe_bas=35, coupe_haut=fh, pente_haut=3, entree_ms=20, sortie_ms=60, courbe=sens(T)), *plus], dict(entree_ms=5, sortie_ms=60, **k))
def rocher(a, T, n, sens, v=.82): return p(ROYAN, a, round(a + T * v, 3), 'rocher qui siffle', n, vitesse=v, coupe_bas=500, entree_ms=40, sortie_ms=80, courbe=sens(T))
def gravier(T, n, de=.12, v=.5): return p(CHARBON, 0., round(min(2.5, v * T * .8), 3), 'charbon au fond de la poitrine', n, a=round(de * T, 2), vitesse=v, coupe_bas=70, coupe_haut=1500, entree_ms=250, sortie_ms=500)

famille('orea_inspire', 'Oréa prend son souffle : ample, grave, sans effort', [souffle(3.3, inspire, (HOMME_A, .35, 1.40, 2600, 1), (ISLAY, 65.0, -3, 1500)), souffle(3.5, inspire, (HOMME_B, 2.22, 3.17, 2600, 1), (ISLAY, 73.6, -3, 1500)), souffle(3.7, inspire, (HOMME_B, 4.80, 5.80, 2600, 1), (ISLAY, 92.4, -3, 1500))], ('wind', 'ocean', 'breath'), depart_ms=2500)
famille('orea_expire', 'Oréa relâche son souffle, plus long que l’inspiration', [souffle(4.7, expire, (HOMME_A, 2.18, 4.10, 2200, 1), (ISLAY, 30.4, -2, 1400)), souffle(4.9, expire, (HOMME_B, 3.17, 4.75, 2200, 1), (ISLAY, 103.4, -2, 1400)), souffle(5.2, expire, (HOMME_B, 5.80, 7.25, 2200, 1), (ISLAY, 203.4, -2, 1400))], ('wind', 'ocean', 'breath'), depart_ms=1500)
famille('cindre_inspire', 'Cindre inspire : l’air siffle entre les pierres, et accroche tout en haut', [souffle(4.0, accroche, (HOMME_C, 2.66, 3.62, 2400, 1), (ISLAY, 65.0, -6, 900), rocher(21.3, 4.0, 1, accroche)), souffle(4.3, accroche, (HOMME_C, 5.28, 6.30, 2400, 1), (ISLAY, 73.6, -6, 900), rocher(51.0, 4.3, 1, accroche)), souffle(4.6, accroche, (HOMME_C, 8.15, 9.10, 2400, 1), (ISLAY, 92.4, -6, 900), rocher(22.0, 4.6, 1, accroche))], ('wind', 'breath', 'whistle'), depart_ms=2500)
famille('cindre_expire', 'Cindre expire : un sifflement de rocher, et du charbon au fond', [souffle(5.4, expire, (HOMME_C, 3.64, 4.80, 2200, 1), (ISLAY, 30.4, -5, 900), rocher(15.0, 5.4, 0, expire), gravier(5.4, -12)), souffle(5.7, expire, (HOMME_C, 6.34, 7.60, 2200, 1), (ISLAY, 103.4, -5, 900), rocher(45.0, 5.7, 0, expire), gravier(5.7, -12)), souffle(6.0, expire, (HOMME_C, 1.08, 1.98, 2200, 1), (ISLAY, 203.4, -5, 900), rocher(15.4, 6.0, 0, expire), gravier(6.0, -12))], ('wind', 'breath', 'whistle'), depart_ms=1500)
famille('halmyre_inspire', 'Halmyre inspire, si lentement que l’on croit qu’elle s’est arrêtée', [souffle(5.5, inspire, (FEMME, 2.20, 3.55, 1800, 4), (CRETE, 26., -12, 900)), souffle(6.0, inspire, (FEMME, 14.75, 16.10, 1800, 4), (CRETE, 104., -12, 900))], ('wind', 'breath', 'ocean'), depart_ms=3500)
famille('halmyre_expire', 'Halmyre expire, à peine', [souffle(7.5, expire, (FEMME, 3.70, 5.75, 1600, 2), (ISLAY, 203.4, -9, 700)), souffle(8.0, expire, (FEMME, 16.95, 19.30, 1600, 2), (ISLAY, 30.4, -9, 700))], ('wind', 'breath', 'ocean'), depart_ms=2000)
# --- Les deux clés, les chaises, la table de pierre, le volet, la laine.
CLES, COMPTOIR, LOURDES, VERROU, POIGNEE = bsd('suite', 831456), fsd('suite', 248046), bsd('suite', 833819), fsd('suite', 164649), fsd('suite', 364682)
DEUX = p(CLES, 15.535, 16.45, 'une vraie paire de vieilles clés', vitesse=.8, coupe_bas=1200, souffle=14, entree_ms=2, sortie_ms=160)
famille('deux_cles', 'deux vieilles clés : l’une bouge, l’autre répond, une dernière touche', [(1.35, [DEUX])], ('keys', 'metal', 'coin', 'cutlery'), sortie_ms=250)

CHAISE = bsd('chaise', 802694)
RECULS = [(1.92, 3.00), (4.44, 5.50), (7.04, 8.00), (9.54, 10.48), (12.02, 13.04), (14.60, 15.52), (17.64, 18.44), (20.14, 21.18), (22.66, 23.78), (25.40, 26.52)]
def recul(k, role='chaise de bois repoussée', niveau=0., a=0., **r): return p(CHAISE, *RECULS[k], role, niveau, a, **{**dict(coupe_bas=70, entree_ms=3, sortie_ms=90), **r})
famille('chaise_recule', 'une chaise de bois que l’on repousse, sur un plancher', [(1.2, [recul(7)]), (1.25, [recul(8)]), (1.15, [recul(4)]), (1.15, [recul(0)]), (1.05, [recul(2)]), (1.05, [recul(3)])], ('chair', 'door', 'scrape', 'wood', 'furniture'), depart_ms=400)
LOURDE, GRAIN, SOURDE = bsd('pierre', 802691), bsd('pierre', 802689), bsd('pierre', 802692)
BLOC, BRIQUE = fsd('pierre', 93959), bsd('pierre', 834352)
def racle(a1, a2, a3, T, de=0.):
    """Un siège qui pèse autant qu'une personne : le frottement grave, le grain, la poussière de rainure."""
    return [p(LOURDE, a1, round(a1 + .6 * T, 3), 'pierre lourde qui frotte', 0, de, vitesse=.6, coupe_bas=45, entree_ms=40, sortie_ms=90), p(GRAIN, a2, round(a2 + .55 * T, 3), 'grain de la rainure', -9, de, vitesse=.55, coupe_bas=150, entree_ms=60, sortie_ms=120), p(SOURDE, a3, round(a3 + .5 * T, 3), 'pierre sourde', -5, de, vitesse=.5, coupe_bas=40, coupe_haut=2500, entree_ms=40, sortie_ms=90)]
def cran(a, n=0.): return [p(BLOC, 10.59, 10.94, 'le siège trouve son cran', n, a, coupe_bas=35, coupe_haut=2500, pente_haut=2, vitesse=.8, entree_ms=1, sortie_ms=90), p(BRIQUE, 3.585, 4.0, 'le siège trouve son cran', n - 11, a, coupe_bas=120, vitesse=.75, coupe_haut=2300, pente_haut=2, entree_ms=1, sortie_ms=160)]
famille('siege_pierre_racle', 'un siège de pierre que l’on fait tourner d’un demi-tour, puis qui trouve son cran', [(4.6, [*racle(3.80, 3.10, 3.70, 3.85), *cran(3.80, 2)])], ('stone', 'scrape', 'grind', 'rock', 'drag'), depart_ms=900, sortie_ms=250)
famille('siege_pierre_debut', 'le siège de pierre s’arrache à sa place', [(.9, [p(LOURDE, 7.42, 7.96, 'pierre lourde qui frotte', 0, 0, vitesse=.6, coupe_bas=45, entree_ms=2, sortie_ms=150), p(GRAIN, 8.38, 8.85, 'grain de la rainure', -8, .02, vitesse=.55, coupe_bas=150, entree_ms=2, sortie_ms=150)])], ('stone', 'scrape', 'grind', 'rock', 'drag'), sortie_ms=200)
famille('siege_pierre_boucle', 'le siège de pierre tourne tant que l’on pousse : la boucle', [(3.2, racle(10.95, 11.40, 7.50, 4.0), dict(fondu=.7))], ('stone', 'scrape', 'grind', 'rock', 'drag'))
famille('siege_pierre_fin', 'le siège de pierre s’arrête, et reste où il est', [(1.2, [p(LOURDE, 9.35, 9.87, 'pierre lourde qui frotte', -3, 0, vitesse=.6, coupe_bas=45, entree_ms=30, sortie_ms=200), *cran(.28, 0)])], ('stone', 'scrape', 'grind', 'rock', 'drag'), depart_ms=500, sortie_ms=250)

CHARNIERE, PORTE_FER = bsd('volet', 824249), bsd('volet', 828392)
famille('volet_crie', 'une charnière qui n’a pas servi depuis la fête', [(2.3, [p(CHARNIERE, 1.62, 3.85, 'vieille charnière', coupe_bas=250, souffle=12, entree_ms=15, sortie_ms=180)]), (2.05, [p(CHARNIERE, 10.0, 12.0, 'vieille charnière', coupe_bas=250, souffle=12, entree_ms=15, sortie_ms=180)]), (2.0, [p(PORTE_FER, .42, 1.95, 'vieille charnière', vitesse=.78, coupe_bas=180, souffle=10, entree_ms=15, sortie_ms=180)])], ('door', 'creak', 'squeak', 'hinge'), depart_ms=700)

LAINE = bsd('divers', 831454)
famille('laine_deplie', 'une porte qui s’ouvre comme de la laine que l’on déplie', [(2.2, [p(LAINE, 1.05, 2.45, 'laine que l’on déplie', vitesse=.68, coupe_bas=60, entree_ms=60, sortie_ms=350)]), (2.0, [p(LAINE, 11.3, 12.7, 'laine que l’on déplie', vitesse=.72, coupe_bas=60, entree_ms=60, sortie_ms=350)]), (2.0, [p(LAINE, 23.2, 24.6, 'laine que l’on déplie', vitesse=.72, coupe_bas=60, entree_ms=60, sortie_ms=350)])], ('cloth', 'fabric', 'rustle', 'wind'), depart_ms=900)

ORAGE = 'brut/parcs/rocheuses/romo-ThunderstormAmbientROMO6716SunriseSite2Final.mp3'
famille('tonnerre_devant', 'le tonnerre, avant l’éclair : un coup franc, puis un long roulement', [(10.0, [p(ORAGE, 1744.93, 1754.9, 'vrai tonnerre des Rocheuses', coupe_bas=28, coupe_haut=3200, pente_haut=3, entree_ms=4, sortie_ms=3500)], dict(canaux=1)), (10.0, [p(ORAGE, 1676.07, 1686.05, 'vrai tonnerre des Rocheuses', coupe_bas=28, coupe_haut=1700, pente_haut=5, entree_ms=4, sortie_ms=3500)], dict(canaux=1))], ('thunder', 'rumble'), depart_ms=900)
# --- Ce qui sonne juste : dalles, verres, cloches. Les notes sont celles des cités (docs/production/MUSIQUE.md) ; aucune n'est un fa dièse.
CITES = {'orea': (73.42, 2, 3, 4, 6, 8), 'ostrelle': (98.00, 2, 3, 4, 6, 8), 'tessane': (82.41, 2, 3, 4, 6, 8), 'cindre': (110.00, 2, 3, 4, 6, 8), 'vesperine': (130.81, 2, 3, 4, 6, 8), 'ileane': (123.47, 2, 8 / 3, 4, 8), 'aumelin': (146.83, 2, 3, 4, 6, 8)}
COUPS = [(1.095, 1.24), (2.63, 2.78), (4.87, 5.02), (8.17, 8.32), (10.595, 10.745), (12.78, 12.93), (19.75, 19.90)]      # un bloc de béton qui tombe, sept fois
RANGS = {2: (-1, 1.35), 8 / 3: (-3, 1.05), 3: (-3, 1.0), 4: (-2, .85), 6: (-4, .6), 8: (-4, .5)}      # rang du partiel : niveau (dB), extinction (s)
def partiels(hz, *rangs):
    """La note, puis ses partiels, pour qu'un petit haut-parleur la rende aussi : aucun n'est la tierce, et la quinte d'Iléane (un fa dièse) laisse place à la quarte."""
    return [[round(hz, 2), 0, 2.0]] + [[round(hz * r, 2), *RANGS[r]] for r in rangs]
SIEGES = {'orea': 'd’Oréa', 'ostrelle': 'd’Ostrelle', 'tessane': 'de Tessane', 'cindre': 'de Cindre', 'vesperine': 'de Vesperine', 'ileane': 'd’Iléane', 'aumelin': 'd’Aumelin'}
for (ville, (hz, *rangs)), (a, b) in zip(CITES.items(), COUPS):
    famille(f'dalle_pleine_{ville}', f'la dalle sonne plein : le siège {SIEGES[ville]} est à sa place', [(2.6, [p(BLOC, a, b, 'la dalle accordée', 0, 0, coupe_bas=round(.8 * hz), coupe_haut=3200, pente_haut=2, entree_ms=1, sortie_ms=60, resonne=dict(partiels=partiels(hz, *rangs), db=0, sec_db=-60)), p(BLOC, a, b, 'le choc de la pierre', -4, 0, coupe_bas=round(.8 * hz), coupe_haut=2600, pente_haut=2, entree_ms=1, sortie_ms=60), p(BRIQUE, 3.585, 4.0, 'l’éclat de la pierre', -15, 0, coupe_bas=250, vitesse=.7, coupe_haut=2200, pente_haut=2, entree_ms=1, sortie_ms=160)])], ('thump', 'drum', 'bell', 'wood', 'stone', 'gong'), sonie=-26., sortie_ms=400)
famille('dalle_creuse', 'la dalle sonne creux : ce siège n’est pas à sa place', [(.8, [p(BLOC, a, b, 'le choc de la pierre', 0, 0, coupe_bas=60, coupe_haut=2200, pente_haut=2, entree_ms=1, sortie_ms=60, vitesse=v, resonne=dict(partiels=[[151 * v, 0, .20], [233 * v, -2, .16], [388 * v, -6, .12], [517 * v, -11, .09]], db=2, sec_db=0)), p(BRIQUE, *q, 'l’éclat de la pierre', -12, 0, coupe_bas=200, coupe_haut=2600, pente_haut=2, entree_ms=1, sortie_ms=140)]) for a, b, v, q in ((1.095, 1.24, 1., (5.59, 5.9)), (8.17, 8.32, .94, (7.87, 8.2)), (12.78, 12.93, 1.07, (9.66, 9.98)))], ('thump', 'knock', 'wood', 'drum', 'stone'), sortie_ms=150)

# Sept verres, dans l'ordre où l'on avait parlé : ré, sol, mi, la, do, si, ré. Le huitième siège n'a pas de verre : il manque un fa dièse.
HARPE, TAPE = bsd('verre', 797583), bsd('verre', 235724)
CHANTS = [(11.50, 12.90), (12.90, 14.75), (14.75, 16.30), (16.30, 18.40), (18.40, 20.90), (20.90, 23.22), (23.22, 26.0)]
NOTES_VERRES = (587.33, 783.99, 659.26, 880.00, 1046.50, 987.77, 1174.66)
def chante(k, hz, T=2.6, niveau=0., a=0., **r):
    """Un verre que l'on frotte, ramené à la note voulue, sans attaque."""
    d, f = CHANTS[k]; v = hz / 1112.
    return p(HARPE, d, round(min(f, d + T * v), 3), 'verre qui chante', niveau, a, **{**dict(vitesse=round(v, 4), coupe_bas=250, coupe_haut=4200, entree_ms=260, sortie_ms=900), **r})
famille('verre_vibre', 'un verre se met à vibrer tout seul ; les sept sont numérotés dans l’ordre des voix', [(2.8, [chante(k, hz)]) for k, hz in enumerate(NOTES_VERRES)], ('glass', 'chime', 'bell', 'sine wave', 'singing bowl', 'music'), depart_ms=900, sonie=-20.)
famille('reponse_verre', 'la réponse d’un verre à pied, à donner au moteur pour faire passer une voix dans le verre', [(1.0, [p(TAPE, 23.23, 24.2, 'un verre à pied que l’on touche', coupe_bas=300, souffle=10, entree_ms=1, sortie_ms=300)])], ('glass', 'chime', 'bell'), sortie_ms=250)

# Cloches fêlées : une vraie cloche de vache, toutes sur un sol un peu bas (384 Hz). La fêlure bute tant que le coup est fort.
VACHE = [(801793, 450.9), (801797, 450.9), (801794, 447.4), (801799, 450.9), (801796, 447.4)]
SECOUEE = bsd('cloches', 801800)
def felee(k, niveau=0., a=0., T=1.5, **r):
    i, f0 = VACHE[k]; v = 384. / f0; d = .062 if i == 801797 else 0.; c = [[0, 0], [.10, -2], [.45, -12], [T, -38]]; q = dict(coupe_bas=180, entree_ms=1, sortie_ms=200, courbe=c)
    return [p(bsd('cloches', i), d, round(d + T * v, 3), 'cloche de vache fêlée', niveau, a, **{**q, **dict(vitesse=round(v, 4), fele=.30), **r}), p(bsd('cloches', i), d, round(d + T * v, 3), 'l’autre bord de la fêlure', niveau - 5, a, **{**q, **dict(vitesse=round(v * 1.011, 4), fele=.22), **r})]
famille('cloche_felee', 'une cloche fêlée : un sol un peu bas, qui grésille et s’arrête trop tôt', [(1.55, felee(k)) for k in range(5)], ('bell', 'cowbell', 'clang', 'pan', 'metal'), sortie_ms=250)
famille('cloche_felee_secouee', 'la cloche fêlée que l’on secoue : un bruit de casserole', [(1.6, [p(SECOUEE, a, b, 'cloche secouée', vitesse=.8516, coupe_bas=180, coupe_haut=5200, pente_haut=2, fele=.28, entree_ms=2, sortie_ms=250)]) for a, b in ((7.0, 8.35), (10.4, 11.75), (14.2, 15.55))], ('bell', 'cowbell', 'pan', 'metal', 'dishes'), sortie_ms=200)
# --- Toute la ville tinte : la vaisselle, les vitres, les cloches. Rien n'est frappé : tout est mis en branle par le pas.
import random
SERMENT = {'sol3': 196.0, 'la3': 220.0, 'si3': 246.94, 'do4': 261.63, 're4': 293.66, 'mi4': 329.63, 'sol4': 392.0, 'la4': 440.0, 'si4': 493.88, 'do5': 523.25, 're5': 587.33, 'mi5': 659.26, 'sol5': 783.99}
ETAGERE, TASSES, PANNEAUX, VITRE = bsd('vaisselle', 329555), [(fsd('vaisselle', 406716), .665, .84), (fsd('vaisselle', 406717), .405, .56), (fsd('vaisselle', 406717), 1.255, 1.42), (fsd('vaisselle', 406718), 1.035, 1.2), (fsd('vaisselle', 406719), 1.135, 1.29)], bsd('vaisselle', 831672), fsd('vaisselle', 346715)
def vaisselle(T, a=0., n=0., de=1.3, **r): return p(ETAGERE, de, round(de + T, 3), 'étagère de tasses et d’assiettes qui tremble', n, a, **{**dict(coupe_bas=260, coupe_haut=9000, entree_ms=900, sortie_ms=1800), **r})
def tasses_proches(T, a=0., n=-4., de=.12, **r): return p(fsd('reprise', 329557), de, round(de + T, 3), 'des tasses qui s’entrechoquent, toutes proches', n, a, **{**dict(coupe_bas=250, coupe_haut=7500, entree_ms=700, sortie_ms=1200), **r})
def vitres(T, a=0., n=0., **r):
    """Des panneaux de verre qui vibrent, tuilés pour durer, et des carreaux qui battent dans leur mastic."""
    q, k, L_ = dict(coupe_bas=70, coupe_haut=5000, entree_ms=900, sortie_ms=1100), 0, []
    while k * 2.1 < T - 1:
        d, v = ((.05, .94), (.95, .80), (.35, 1.10))[k % 3]; L_.append(p(PANNEAUX, d, 3.9, 'panneaux de verre qui vibrent', n - (k % 2), round(a + 2.1 * k, 2), **{**q, 'vitesse': v, **r})); k += 1
    return L_ + [semis('carreaux mal tenus', [(VITRE, s, s + .28) for s in (.49, .99, 1.49, 2.02, 3.49, 4.03, 4.56, 5.08, 9.69, 11.35, 13.09)], int(2.2 * T), 5201, a + .6, a + T - 1., [n - 17, n - 6], vitesse=[.9, 1.15], place=r.get('etendue', [-.7, .7]), coupe_haut=[1800, 5500], ecart_s=.07, coupe_bas=90, sortie_ms=120)]
def etageres(T, a=0., n=0., de=.12, **r):
    """Les tasses d'abord, que l'on reconnaît ; une seconde étagère plus loin ; le meuble ne fait que le corps."""
    m = T - 1.2; c = lambda *v: [[round(x * m, 2), y] for x, y in v]; haut = r.pop('coupe_haut', 9500)
    return [tasses_proches(round(min(m, 6.6 - de), 2), a + .5, n, de=de, coupe_haut=haut, courbe=c((0, -16), (.34, -2), (.55, 0), (.75, -3), (1, -18)), place=-.35), tasses_proches(round(min(m, 6.4), 2), a + .2, n - 6, de=.3, vitesse=.84, coupe_haut=haut * .5, courbe=c((0, -14), (.4, 0), (.6, 0), (1, -16)), place=.55),
            vaisselle(T, a, n - 10, courbe=[[0, -12], [round(.4 * T, 2), 0], [T, -12]], coupe_haut=haut * .6)]
famille('vaisselle_tremble', 'la vaisselle tremble sur ses étagères, sans que personne n’y touche', [(8.0, etageres(7.9), dict(canaux=2, sonie=-26.)), (5.5, etageres(5.4, de=2.1, coupe_haut=6000), dict(canaux=2, sonie=-28.))], ('dishes', 'glass', 'rattle', 'cutlery'), depart_ms=2500)
h_ = random.Random(5101); DEUX_VILLES = []
for k in range(6):       # chaque ville bat à son pas ; l'écart entre elles, et le désordre dans chacune, fondent jusqu'au dernier coup
    for cote, v, retard in ((-.6, 1., 0.), (.6, .92, .58 * (1 - k / 5) ** .8)):
        for _ in range(7): DEUX_VILLES.append(p(*TASSES[h_.randrange(5)], 'tasses de la première ville' if cote < 0 else 'tasses de la seconde ville', round(h_.uniform(-13, -3), 1), round(1.02 * k + retard + h_.uniform(0, .20 * (1 - k / 5) + .03), 3), vitesse=round(v * h_.uniform(.84, 1.08), 3), coupe_bas=300, coupe_haut=round(h_.uniform(2500, 6000)), sortie_ms=90, place=round(cote + h_.uniform(-.3, .3), 2)))
famille('tasses_ensemble', 'les tasses de deux villes tintent en désordre, puis ensemble', [(5.8, DEUX_VILLES, dict(canaux=2, sortie_ms=300))], ('dishes', 'glass', 'chime', 'cup'))
famille('vitres_tremblent', 'les vitres tremblent dans leurs cadres', [(8.0, vitres(8.0), dict(canaux=2, sonie=-26., entree_ms=400, sortie_ms=1500))], ('glass', 'window', 'rattle'), depart_ms=1500)

# De vraies cloches et de vrais bols, effleurés ; chacun est ramené à une note des cités. La grosse cloche ne garde que sa note, sans sa tierce.
BOLS = [(fsd('cloches', 170669), 0., 8.6, 425.2, 3200, 'bol de bronze, à peine touché', ('re4', 'mi4', 'sol4', 'la4', 'si4', 'do5')), (fsd('cloches', 280206), 1.3, 5.9, 663.3, 1900, 'bol de temple que l’on fait chanter', ('re5', 'mi5', 'do5', 'sol5', 'si4')),
        (bsd('cloches', 816273), .0, 7.0, 264.1, 380, 'cloche de l’église d’Espéraza', ('sol3', 'la3', 'si3', 'do4', 're4')), (bsd('cloches', 346328), .0, 9.0, 478.4, 3000, 'petite cloche tibétaine', ('sol4', 'la4', 'si4', 'do5', 're5')), (fsd('cloches', 82901), .15, 4.5, 391.3, 2400, 'bol grave, adouci', ('sol4', 'mi4', 're4', 'la4'))]
def effleurees(n, graine, de, jusqu, niveau, T=4.5):
    """n cloches mises en branle par le sol : pas d'attaque, et jamais deux fois de suite la même note."""
    h = random.Random(graine); Q, avant = [], None
    for k in range(n):
        s, a, b, f0, haut, role, notes = BOLS[k % 5]; c = h.choice([x for x in notes if x != avant]); avant = c; v = SERMENT[c] / f0; t = de + (jusqu - de) * (k + h.uniform(.1, .9)) / n; d = h.uniform(.7, 1.) * T
        Q.append(p(s, a, round(min(b, a + d * v), 3), role, round(niveau + h.uniform(-9, 0) - (3 if role.startswith('cloche') else 0), 1), round(t, 2), vitesse=round(v, 4), coupe_bas=120, coupe_haut=haut, pente_haut=3 if haut < 500 else 2, souffle=18, entree_ms=round(h.uniform(50, 160)), sortie_ms=1400, place=round(h.uniform(-.85, .85), 2)))
    return Q
famille('cloches_effleurees', 'toutes les cloches de la ville, à peine effleurées', [(10.0, effleurees(18, 5301, 0., 6.5, 0.), dict(canaux=2, sonie=-26., sortie_ms=2500)), (7.0, effleurees(10, 5302, 0., 3.6, 0.), dict(canaux=2, sonie=-28., sortie_ms=2000))], ('bell', 'chime', 'singing bowl', 'music'), depart_ms=1500)
famille('ville_tinte', 'd’abord la vaisselle, puis les vitres, puis toutes les cloches, à peine effleurées', [(13.5, [*etageres(7.6, 0., -1.), *vitres(6.0, 3.0, -4), *effleurees(17, 5303, 5.8, 11.2, -3.)], dict(canaux=2, sonie=-25., sortie_ms=2200))], ('dishes', 'glass', 'bell', 'chime'), depart_ms=3000)

PINCES = [(bsd('verre', 235724), .0 + t, t + .9) for t in (2.16, 9.59, 11.58, 17.60)] + [('brut/bsd/797577.wav', a, a + 1.6) for a in (.484, 3.538, 6.166, 9.16)]
h_ = random.Random(5401); TINTE = []
for k in range(70):      # le frisson part du coup d'en haut, court le long du quai et s'éteint avant le coup d'en bas
    t = 7.0 * (k / 70) ** 1.35; s, a, b = PINCES[h_.randrange(8)]
    TINTE.append(p(s, a, b, 'verres du quai', round(-6 - 1.5 * t + h_.uniform(-9, 0), 1), round(.1 + t + h_.uniform(0, .1), 2), vitesse=round(h_.uniform(.58, .92), 3), coupe_bas=300, coupe_haut=round(h_.uniform(1500, 3200)), entree_ms=round(h_.uniform(14, 40)), sortie_ms=500, place=round(max(-.9, min(.9, -.85 + 1.7 * t / 7.0 + h_.uniform(-.3, .3))), 2)))
famille('verres_entre_deux_coups', 'tous les verres du quai tintent, entre un coup d’en haut et un coup d’en bas', [(8.0, TINTE + [chante(k, hz, 2.8, -7 - k, round(.5 + .85 * k, 2), coupe_haut=3000, entree_ms=700, sortie_ms=1400, place=round(-.7 + .23 * k, 2)) for k, hz in enumerate(NOTES_VERRES)], dict(canaux=2, sonie=-27., sortie_ms=900))], ('glass', 'chime', 'dishes', 'bell'), depart_ms=1200)

# L'ancre, tout en haut de la galerie : elle grince à chaque souffle d'Oréa. Impaires : il inspire. Paires : il expire.
TOLE, PLACARD, RESSORT, NAVIRE = fsd('metal', 172407), fsd('metal', 104367), fsd('metal', 429130), bsd('divers', 818587)
def grince(s, a, b, T, n=0., t=0., haut=2200, **r): return p(s, a, b, 'vieux métal qui grince', n, t, **{**dict(vitesse=round((b - a) / T, 4), coupe_bas=90, coupe_haut=haut, entree_ms=250, sortie_ms=600), **r})
famille('ancre_grince', 'quelque chose grince, tout en haut, au rythme d’un souffle', [(3.4, [grince(TOLE, .78, 1.46, 3.0, 0, .2, courbe=[[0, -14], [1.6, 0], [3, -10]]), grince(RESSORT, .50, 2.10, 3.2, -7, 0, 1600)]), (4.6, [grince(TOLE, 1.74, 2.25, 2.6, 0, .1, courbe=[[0, -4], [.6, 0], [2.6, -14]]), grince(RESSORT, 2.95, 5.15, 4.4, -6, 0, 1500)]),
    (3.4, [grince(TOLE, 3.07, 3.64, 2.7, 0, .3, courbe=[[0, -14], [1.4, 0], [2.7, -10]]), grince(PLACARD, .2, 1.6, 3.2, -8, 0, 1300)]), (4.6, [grince(PLACARD, 1.7, 4.2, 4.4, -3, 0, 1500, courbe=[[0, -4], [.8, 0], [4.4, -14]]), grince(TOLE, 2.42, 2.56, .9, -6, .2)])], ('creak', 'squeak', 'metal', 'door'), depart_ms=1800)

BOUGIES, BOUGIE, CIRE = f'{APOREE}/meches/aporee_51459_58716/201107Birkenstein.wav', bsd('divers', 807942), bsd('divers', 841394)
famille('meches_brulent', 'personne ne respire : on entend brûler les mèches', [(12.0, [p(BOUGIES, 40.0, 53.5, 'quarante bougies allumées', 0, 0, coupe_bas=60, coupe_haut=6000, souffle=14, entree_ms=5, sortie_ms=5), semis('une mèche grésille', [(CIRE, .44, .62), (CIRE, .66, .78), (CIRE, .82, 1.02), (CIRE, 1.18, 1.3), (CIRE, 1.33, 1.5)], 16, 5501, .2, 13.0, [-20, -9], vitesse=[.7, 1.0], coupe_haut=[3000, 9000], ecart_s=.25, coupe_bas=250, sortie_ms=40)], dict(fondu=1.5, sonie=-34.))], ('fire', 'crackle', 'wind', 'noise'))
# --- Les gens. Les lieux sont de vraies places mesurées au ballon crevé par Sadiquecat (CC0) : on y pose des prises sèches.
def lieu(nom, gauche, droite=None, duree_s=3.): return dict(nom=nom, source=f'brut/bsd/lieux/{gauche}.wav', impact=.01, duree_s=duree_s, fond='fin', coupe_bas=70, **({'droite': [f'brut/bsd/lieux/{droite}.wav', .01]} if droite else {}))
PLACE, EGLISE, TUNNEL, CUISINE, SALON = lieu('la place d’Espéraza', 816189, 816190), lieu('l’église d’Espéraza', 816202, 816203, 4.), lieu('le tunnel du cimetière de Pratgraussal, à Albi', 819402, 819403), lieu('une vieille cuisine d’Espéraza', 816195, 816194, 1.5), lieu('un vieux salon d’Espéraza', 816196, 816197, 1.)
def dans(l, db, sec_db=0.): return dict(echo=dict(lieu=l, db=db, sec_db=sec_db))

STOMPS = [(bsd('divers', 841140), 4.32, 4.52), (bsd('divers', 841140), 4.95, 5.14), (bsd('divers', 841140), 5.33, 5.49), (bsd('divers', 841141), 4.05, 4.20), (bsd('divers', 841141), 9.82, 9.95), (bsd('divers', 841141), 10.55, 10.70), (bsd('divers', 841141), 11.80, 11.94), (bsd('divers', 841141), 12.11, 12.26), (bsd('divers', 841141), 12.41, 12.51)]
def ville_frappe(graine, n=70):
    """Tout le monde frappe du pied au même pas : un paquet serré tout près, puis les rues plus loin, que le son met un instant à rejoindre."""
    c = dict(coupe_bas=45, entree_ms=1, sortie_ms=70)
    return [semis('pieds sur les planches', STOMPS, n, graine, .0, .20, [-16, 0], vitesse=[.78, 1.25], place=[-.95, .95], coupe_haut=[500, 4500], densite=[[0, .2], [.05, 1], [.09, 1], [.2, .05]], **c), semis('pieds des rues voisines', STOMPS, n, graine + 1, .16, .52, [-24, -12], vitesse=[.7, 1.05], place=[-1, 1], coupe_haut=[300, 900], densite=[[.16, .5], [.26, 1], [.52, .05]], **c)]
famille('foule_frappe_pied', 'toute la ville frappe du pied en même temps que le Titan', [(1.3, ville_frappe(6001)), (1.3, ville_frappe(6011)), (1.3, ville_frappe(6021))], ('thump', 'footsteps', 'drum', 'stomp', 'explosion'), canaux=2, sortie_ms=300)

# Un trousseau à la ceinture : de vraies clés, lues plus lentement pour sembler plus lourdes ; une touche par pas.
CLES_MAIN = fsd('suite', 182713)
famille('trousseau_marche', 'un gros trousseau qui bat contre une hanche, une touche par pas', [(.60, [p(CLES_MAIN, a, a + .50, 'trousseau', vitesse=.9, coupe_bas=300, coupe_haut=10000, entree_ms=2, sortie_ms=200, courbe=[[0, 0], [.16, -2], [.5, -16]])]) for a in (.82, 1.28, 1.88, 2.36, 3.14, 3.84)], ('keys', 'metal', 'jingle', 'coin'), sortie_ms=150)
famille('serrure_verifie', 'un garde vérifie une serrure : la poignée résiste', [(1.5, [p(POIGNEE_, a, b, 'vieille poignée de porte', 0, 0, vitesse=.85, coupe_bas=90, coupe_haut=7000, sortie_ms=150), p(VERROU, .0, .5, 'vieux verrou', -6, .5, coupe_bas=90)]) for POIGNEE_, a, b in ((fsd('suite', 345312), .97, 2.14), (fsd('suite', 345312), 3.17, 3.94))], ('door', 'lock', 'handle', 'rattle'), sortie_ms=180)

# Toux. Une salle entière : une personne, une autre, puis tout le monde ; personne ne tousse deux fois de suite.
TOUX = [(bsd('toux', 804884), .57, 1.28), (bsd('toux', 804885), .48, 1.20), (bsd('toux', 812007), .03, .87), (fsd('toux', 145364), .20, .90), (fsd('toux', 146873), .10, 1.30), (fsd('toux', 148225), .02, .74), (fsd('toux', 169726), .0, .97), (fsd('toux', 240373), .15, .94), (fsd('toux', 240375), .03, .66), (fsd('toux', 319363), .11, .97), (fsd('toux', 341086), .01, .87), (fsd('toux', 343880), .06, .65), (fsd('toux', 343986), .10, 1.35), (fsd('toux', 426271), .99, 1.63), (fsd('toux', 218306), .65, 1.19), (fsd('toux', 93031), .37, 1.49), (fsd('toux', 207829), .04, .55), (bsd('toux', 814799), .35, .92)]
SEULES = [(bsd('toux', 804884), .57, 1.28), (fsd('toux', 240373), .15, .94), (bsd('toux', 812007), .03, .87), (fsd('toux', 426271), .99, 1.63), (fsd('toux', 319363), .11, .97), (fsd('toux', 343880), .06, .65)]
famille('toux_seule', 'une personne tousse une fois', [(1.25, [p(s, a, b, 'une toux', coupe_bas=90, sortie_ms=90)]) for s, a, b in SEULES], ('cough', 'throat'), depart_ms=260, sortie_ms=80)
famille('salle_tousse', 'une toux, une autre, puis la salle entière', [(11.0, [p(*SEULES[1], 'la première toux', -1, .25, coupe_bas=90, place=-.5, **dans(SALON, -7)), p(*SEULES[2], 'la deuxième toux', -3, 1.9, coupe_bas=90, place=.55, **dans(SALON, -7)),
    semis('la salle entière', TOUX, 34, 6101, 3.0, 9.7, [-16, -2], vitesse=[.93, 1.08], place=[-.95, .95], coupe_haut=[2500, 11000], densite=[[3, .15], [5, .8], [7.5, 1.3], [9.7, 1]], ecart_s=.05, coupe_bas=90, sortie_ms=90, **dans(SALON, -7))], dict(canaux=2, sonie=-24., sortie_ms=500))], ('cough', 'crowd', 'sneeze'), depart_ms=600)
CATHEDRALE = f'{APOREE}/foule/aporee_70974_82767/ClermontFNotreDamedeLAssomptionMassOrganSilenceBinaural.flac'
# Les rires font le tour des rues : d'abord tout au fond, puis une voisine, puis d'une place à l'autre.
RIRES = {'loin': (bsd('rires', 389640), .0, 2.2), 'voisine': (bsd('rires', 397673), .0, 1.9), 'femme': (bsd('rires', 433921), .0, 2.4), 'fille': (bsd('rires', 433960), .0, 1.8), 'deux': (fsd('rires', 319365), .2, 2.6), 'claire': (fsd('rires', 93775), .2, 2.2)}
def rit(qui, a, n, place, metres, haut, v=1.): return p(*RIRES[qui], 'un rire, dans une rue', n, a, vitesse=v, coupe_bas=170, coupe_haut=haut, pente_haut=2, loin_m=metres, entree_ms=20, sortie_ms=250, place=place, **dans(PLACE, -1 if metres > 100 else -5, -3 if metres > 100 else 0))
famille('rires_de_rue_en_rue', 'quelqu’un rit au fond de la ville, une voisine reprend, et cela fait le tour des rues', [(9.0, [rit('loin', .1, -14, -.75, 260, 1300), rit('voisine', 1.35, -5, .35, 60, 4200), rit('deux', 2.7, -11, .85, 160, 1900), rit('femme', 3.9, -13, -.9, 220, 1500), rit('claire', 4.7, -8, -.35, 110, 2600), rit('fille', 5.6, -15, .6, 260, 1300, .95), rit('loin', 6.3, -18, .1, 320, 1000, 1.06)], dict(canaux=2, sonie=-27., sortie_ms=1500))], ('laughter', 'chuckle', 'giggle', 'crowd'), depart_ms=1500)
VADRILLE, FETE = 'brut/fsd50k/241500.wav', 'brut/radio-aporee/arrivee-foule/foule/aporee_41452_47282/PiazzadelleVettovagliePisa0610182200.mp3'
COQUE = dict(partiels=[[610, 0, .05], [1190, -3, .045], [1830, -8, .035]], db=-2, sec_db=-4)
famille('rire_fond_coque', 'le rire de la première semaine, et toute une fête derrière, minuscule, au fond d’une coque', [(6.5, [p(FETE, 236.0, 242.6, 'la fête du premier soir', -9, 0, coupe_bas=420, coupe_haut=2300, pente_haut=2, entree_ms=1500, sortie_ms=2200, resonne=COQUE), p(VADRILLE, .08, 1.33, 'le rire de Vadrille', 0, 2.0, coupe_bas=380, souffle=8, coupe_haut=2600, pente_haut=2, entree_ms=10, sortie_ms=250, resonne=COQUE)], dict(sonie=-26.))], ('laughter', 'crowd', 'speech', 'chuckle'), depart_ms=2800)

# Respirer : dans un masque, derrière une porte, tous ensemble.
SOUFFLEUR, MASQUE = bsd('souffle', 812528), fsd('masque', 256519)
PLATRE = dict(partiels=[[390, 0, .020], [860, -2, .018], [1540, -5, .015]], db=-9, sec_db=0)
def masque(s, de, fin, **r): return p(s, de, fin, 'respiration', **{**dict(coupe_bas=110, coupe_haut=5500, souffle=8, entree_ms=40, sortie_ms=140, resonne=PLATRE), **r})
def dans_le_masque(a, b, c, d, v=.9):
    """Un vrai masque lourd, enregistré du dedans ; par-dessus, l'air de la bouche, sec et tout proche."""
    return [p(MASQUE, a, b, 'respiration dans un masque', 0, .02, vitesse=v, coupe_bas=90, coupe_haut=6000, entree_ms=35, sortie_ms=160), p(SOUFFLEUR, c, d, 'l’air de la bouche', -8, 0, vitesse=round((d - c) / ((b - a) / v + .04), 3), coupe_bas=420, coupe_haut=7000, pente_haut=2, souffle=8, entree_ms=70, sortie_ms=160)]
famille('souffle_masque_inspire', 'on inspire dans un masque, de trop près', [(1.9, dans_le_masque(*q)) for q in ((3.30, 4.56, .50, 2.12), (6.92, 8.14, 4.90, 6.52), (10.16, 11.24, 9.00, 10.32))], ('breath', 'wind', 'snoring', 'gasp'), depart_ms=900, sortie_ms=120)
famille('souffle_masque_expire', 'on expire dans un masque, de trop près', [(2.0, dans_le_masque(*q, v=.8)) for q in ((4.64, 5.62, 2.38, 4.22), (8.22, 9.30, 6.68, 8.42), (11.34, 12.26, 10.58, 12.02))], ('breath', 'wind', 'snoring', 'sigh'), depart_ms=700, sortie_ms=120)
famille('souffle_masque_autre', 'un souffle tout contre l’oreille gauche, et ce n’est pas le tien', [(4.6, [masque(FEMME, 2.15, 3.58, place=-.95, vitesse=.92), masque(FEMME, 3.68, 5.78, a=1.75, niveau=-1., place=-.95, vitesse=.92)], dict(canaux=2, sortie_ms=200))], ('breath', 'wind', 'sigh', 'whispering'), depart_ms=900)
famille('souffle_repris', 'quelqu’un reprend son souffle, longuement', [(4.9, [p(FEMME, 14.70, 16.12, 'une femme reprend son souffle', 0, 0, vitesse=.80, coupe_bas=120, souffle=10, entree_ms=60, sortie_ms=120, courbe=[[0, -10], [.55, -2], [.72, -9], [.86, -1], [1.15, 0], [1.28, -7], [1.42, 1], [1.78, -4]]), p(FEMME, 16.92, 19.32, 'une femme reprend son souffle', -5, 2.05, vitesse=.92, coupe_bas=120, souffle=10, entree_ms=60, sortie_ms=400)], dict(sortie_ms=250)),
    (3.9, [p(fsd('soupirs', 318084), .60, 2.38, 'une femme reprend son souffle', 0, 0, vitesse=.9, coupe_bas=120, souffle=12, entree_ms=120, sortie_ms=90), p(fsd('soupirs', 318086), .74, 2.05, 'une femme reprend son souffle', -3, 2.1, vitesse=.82, coupe_bas=120, souffle=10, entree_ms=30, sortie_ms=300)], dict(sortie_ms=200))], ('breath', 'gasp', 'sigh', 'wind'), depart_ms=1500)
AIRS = [(fsd('respire', i), a, b) for i, a, b in ((146769, 2.20, 3.56), (252224, .02, .58), (318088, .06, 1.10), (318090, .74, 1.94), (336539, 2.04, 3.10), (336540, 2.28, 3.04), (340984, .27, .90), (360424, 2.47, 3.00), (360424, 3.85, 4.30), (361869, 5.28, 6.32), (361869, 6.34, 7.22), (361869, 8.14, 9.94), (363654, .06, .68), (363654, 1.34, 2.02), (364483, .14, 1.12), (364483, 1.16, 2.78), (389992, .0, 1.04), (389992, 1.88, 3.40), (391910, .12, 2.08), (399291, .04, .68), (399291, 1.04, 1.88), (399641, 1.12, 1.98), (399642, 1.34, 2.20), (409125, .40, 1.04), (409131, .96, 1.98), (409192, .18, 1.76), (411022, .94, 1.72), (414693, .06, 1.14), (425681, .90, 1.42), (429999, 1.62, 2.64), (429999, 7.30, 8.54), (65619, .16, .86), (345459, .86, 1.74), (345459, 3.18, 4.10), (202606, .42, 2.14), (21983, 1.06, 2.54))] + [(FEMME, 2.20, 3.55), (FEMME, 3.70, 5.75), (FEMME, 14.75, 16.10), (FEMME, 16.95, 19.30)]      # une trentaine de personnes
LOIN_S, PRES_S = dict(coupe_bas=220, souffle=8, entree_ms=90, sortie_ms=220), dict(coupe_bas=180, souffle=10, entree_ms=60, sortie_ms=200)
famille('souvenirs_respirent', 'des centaines de petites respirations, et pas deux au même rythme', [(16.0, [semis('des centaines de respirations, au loin', AIRS, 210, 6201, .0, 17.6, [-29, -16], vitesse=[1.2, 1.9], place=[-1, 1], coupe_haut=[900, 2600], **LOIN_S), semis('des respirations toutes proches', AIRS, 26, 6202, .0, 17.4, [-7, 0], vitesse=[1.1, 1.75], place=[-.95, .95], coupe_haut=[4000, 9000], ecart_s=.3, **PRES_S)], dict(canaux=2, fondu=2.5, sonie=-30.))], ('breath', 'wind', 'waves', 'noise', 'whispering'))
# Derrière la porte : quatre personnes, chacune à son propre rythme, celui de sa prise ; dessous, le silence d'une salle pleine.
def quelquun(s, n, place, haut, *bouts, v=1.): return [p(s, a, b, 'quelqu’un respire', n, t, vitesse=v, place=place, coupe_bas=130, coupe_haut=haut, pente_haut=1, souffle=14, entree_ms=90, sortie_ms=220) for t, a, b in bouts]
NEZ, CALME, LENT = fsd('masque', 325888), bsd('souffle', 800927), fsd('respire', 361869)
famille('souffles_derriere_porte', 'derrière la porte, des gens respirent', [(12.0, [*quelquun(CALME, 0, -.35, 4200, (0., .0, 14.9)), *quelquun(SOUFFLEUR, -6, .4, 2600, (.9, .3, 11.9), v=.84), *quelquun(LENT, -11, .05, 1800, (.2, .0, 9.9), (10.9, .0, 3.9)), *quelquun(NEZ, -9, -.7, 2000, (1.6, .50, 2.55), (4.1, 2.72, 4.34), (6.4, 4.52, 6.80), (9.2, 6.96, 8.60), (11.7, 8.72, 10.52), v=.95),
    p(CATHEDRALE, 556.0, 571.0, 'une salle pleine qui se tait', -18, 0, coupe_bas=120, coupe_haut=900, entree_ms=5, sortie_ms=5)], dict(canaux=2, fondu=2.5, sonie=-32.))], ('breath', 'wind', 'waves', 'snoring'))
SILENCE = [(40.0, [p(CATHEDRALE, 554.0, 600.0, 'une cathédrale pleine, après l’orgue', coupe_bas=170, entree_ms=5, sortie_ms=5), semis('des gens qui respirent', AIRS, 150, 6151, .0, 44.6, [-16, -3], vitesse=[.85, 1.15], place=[-1, 1], coupe_haut=[900, 3800], coupe_bas=140, souffle=8, entree_ms=70, sortie_ms=180, **dans(EGLISE, -12))], dict(canaux=2, fondu=6., sonie=-34.))]
famille('foule_se_tait', 'des centaines de gens qui respirent sans parler', SILENCE, ('inside', 'silence', 'crowd', 'noise', 'hubbub', 'breath'))
GENOUX, CUIR = bsd('divers', 841852), 'brut/bsd/829198.wav'
famille('assise_veilleuse', 'deux genoux, une ceinture de cuir, un très long soupir', [(7.2, [p(GENOUX, .20, .60, 'un genou', -4, .0, coupe_bas=60, coupe_haut=4200), p(CUIR, 3.70, 4.38, 'ceinture de cuir', -8, .30, coupe_bas=120, vitesse=.85), p(GENOUX, .20, .60, 'l’autre genou', -2, 1.05, coupe_bas=50, coupe_haut=3200, vitesse=.86), p(CUIR, 5.55, 5.80, 'ceinture de cuir', -12, 1.55, coupe_bas=120, vitesse=.8), p(bsd('divers', 837948), 25.5, 26.6, 'étoffe', -17, .15, coupe_bas=150, entree_ms=150, sortie_ms=400), p(FEMME, 14.75, 16.10, 'la veilleuse', -9, 2.15, coupe_bas=120, souffle=10, entree_ms=80, sortie_ms=120), p(FEMME, 16.95, 19.30, 'la veilleuse', -2, 3.70, vitesse=.72, coupe_bas=90, souffle=10, entree_ms=80, sortie_ms=700)], dict(sortie_ms=300))], ('breath', 'leather', 'footsteps', 'sigh', 'cloth'), depart_ms=3000)
famille('bougie_soufflee', 'un petit souffle, net, comme sur une bougie', [(.62, [p(s, a, b, 'quelqu’un souffle une bougie', coupe_bas=110, entree_ms=6, sortie_ms=90)]) for s, a, b in ((bsd('reprise', 831946), .0, .42), (fsd('feu', 406643), 1.18, 1.47), (fsd('feu', 406645), 2.84, 3.14))], ('breath', 'wind', 'whoosh', 'blow'), sortie_ms=80)
# Une salle entière se lève : une chaise, une autre, puis presque toutes, à petits coups ; la dernière est seule, et plus rien.
h_ = random.Random(5101); DEBOUT = [recul(7, 'les premières chaises', 0, .10, place=-.2, **dans(EGLISE, -14)), recul(2, 'les premières chaises', -4, 1.95, place=.5, **dans(EGLISE, -13)), recul(5, 'les premières chaises', -2, 3.25, place=-.65, **dans(EGLISE, -13))]
for k, t in enumerate((4.10, 4.45, 4.72, 4.95, 5.22, 5.41, 5.68, 5.86, 6.12, 6.40, 6.63, 6.98, 7.35, 7.92)):
    (d, f), n = RECULS[(3 * k + 1) % 10], h_.uniform(-13, -3); d = d + h_.uniform(0, .25)
    DEBOUT.append(p(CHAISE, round(d, 3), round(min(f, d + h_.uniform(.30, .58)), 3), 'les chaises de la salle', round(n, 1), t, coupe_bas=80, vitesse=round(h_.uniform(.88, 1.16), 3), place=round(h_.uniform(-.95, .95), 2), coupe_haut=round(2600 + 420 * (n + 13)), entree_ms=4, sortie_ms=90, **dans(EGLISE, -13)))
DEBOUT.append(recul(0, 'la dernière chaise', -3, 9.1, place=.6, **dans(EGLISE, -13)))
famille('salle_se_leve', 'des chaises que l’on recule, une à une, puis plus rien', [(11.8, DEBOUT, dict(canaux=2, sonie=-25., sortie_ms=900))], ('chair', 'scrape', 'wood', 'furniture'), depart_ms=600)
# --- Les petits gestes : une main derrière une porte, un cœur sous du velours, des limes sans métal, des craies, une plume, des pieds nus.
TAPS = [(bsd('souffle', 812363), .362, .505), (bsd('souffle', 808949), 1.012, 1.50), (bsd('souffle', 802232), 1.930, 2.36)]
PORTE = dict(partiels=[[104, 0, .16], [171, -2, .13], [263, -6, .10], [402, -11, .07]], db=-3, sec_db=0)      # le panneau d'une lourde porte de bois
def toc(k, niveau=0., a=0., **r): return p(*TAPS[k], 'un petit coup sur une porte', niveau, a, **{**dict(coupe_bas=70, coupe_haut=1250, pente_haut=2, souffle=8, entree_ms=1, sortie_ms=110, resonne=PORTE), **r})
famille('petit_coup_porte', 'un petit coup derrière la porte, léger, tout près du sol', [(.70, [toc(k)]) for k in range(3)], ('knock', 'wood', 'thump', 'door', 'tap'), sortie_ms=160)
famille('petit_coup_douce_main', 'un coup encore plus doux : une autre main, qui a appris à ne pas déranger', [(.70, [toc(k, vitesse=v, coupe_haut=620, entree_ms=7)]) for k, v in ((1, .9), (0, .86))], ('knock', 'wood', 'thump', 'door', 'tap', 'heart'), sortie_ms=200)
# Un seul coup, qui revient de tous les murs : chaque retour arrive plus vite, plus grave, plus large et plus fort.
SOUTERRAIN = lieu('un souterrain', 812604, duree_s=4.)
RETOURS = [(.05, 1., -17, 0., 1250), (1.15, .92, -12.5, -.55, 1100), (2.00, .84, -9.5, .6, 1000), (2.68, .76, -7, -.8, 900), (3.22, .68, -4.5, .85, 800), (3.66, .60, -2.2, -.5, 720), (4.02, .52, 0, .4, 650)]
def grandit(t, v, n, x, haut):
    e = {} if t < 1 else dans(TUNNEL, -7) if t < 2.5 else dans(SOUTERRAIN, -5)
    return [toc(1, n, t, vitesse=v, coupe_bas=round(70 * v), coupe_haut=haut, place=x, **e)] + ([p(BLOC, 10.59, 10.80, 'la pierre des murs', n - 5, t, vitesse=round(v * .8, 3), coupe_bas=32, coupe_haut=420, pente_haut=2, entree_ms=4, sortie_ms=120, place=round(-x, 2), **e)] if t > 2.5 else [])
famille('coup_qui_grandit', 'un coup, qui revient de tous les murs, chaque fois un peu plus gros', [(7.2, [q for c in RETOURS for q in grandit(*c)], dict(canaux=2, sortie_ms=1200))], ('knock', 'thump', 'drum', 'door', 'explosion', 'boom'), depart_ms=900)

COEUR = 'brut/radio-aporee/effets2/coeur/aporee_22213_25786/hearth.wav'
def bat(a, n=0., t=0.): return p(COEUR, a, a + .62, 'un vrai cœur', n, t, coupe_bas=85, souffle=12, coupe_haut=360, pente_haut=2, entree_ms=15, sortie_ms=160, courbe=[[0, -8], [.04, 0], [.13, 0], [.20, -7], [.255, -3], [.33, -5], [.44, -22], [.62, -40]])
famille('battement_velours', 'un battement sous du velours, ou le souvenir d’un battement', [(1.3, [bat(a), *[p(*TAPS[1], 'le bois du coffret', n, t, vitesse=.78, coupe_bas=180, coupe_haut=620, pente_haut=2, entree_ms=14, sortie_ms=90) for n, t in ((-9, .035), (-14, .262))], p(bsd('divers', 837948), 25.5, 26.2, 'étoffe', -24, .12, coupe_bas=250, coupe_haut=2500, entree_ms=160, sortie_ms=350)]) for a in (.745, 1.495)], ('heart', 'heart sounds', 'thump', 'throb'), depart_ms=120, sortie_ms=350)

# Douze bras qui liment le vide : douze manches, chacune à son allure, et aucun métal. Trois bras tout proches, les autres au fond du dortoir.
MANCHE, COUPES = bsd('divers', 837948), (10.38, 11.13, 11.68, 12.32, 12.94, 13.61, 14.24, 14.84, 15.43, 15.93, 16.70, 17.36, 17.91, 18.49, 19.07, 19.68, 20.38, 20.91, 21.62)
m_ = random.Random(6401); LIMES = []
for bras, (allure, x, n) in enumerate(((1.34, -.45, 0), (1.52, .6, -3), (1.18, -.9, -6), (1.27, .15, -15), (1.43, .9, -16), (1.22, -.65, -17), (1.58, .4, -17), (1.36, -.2, -18), (1.49, .75, -19), (1.14, -.8, -19), (1.40, .3, -20), (1.62, -.35, -21))):
    t, aller = m_.uniform(0, .7), True
    while t < 9.9:
        T = allure * (.46 if aller else .54); k = m_.choice([i for i in range(len(COUPES) - 1) if COUPES[i] != 14.24]); d, f = COUPES[k], COUPES[k + 1]; v = (f - d) / (T * .93)      # l'aller mord, le retour glisse
        LIMES.append(p(MANCHE, d, f, 'une manche qui va et vient', round(n + (0 if aller else -5) + m_.uniform(-1, 1), 1), round(t, 3), vitesse=round(v, 3), place=x, coupe_bas=450, coupe_haut=(7000 if n > -10 else 2600) if aller else (3600 if n > -10 else 1700), souffle=10, entree_ms=90, sortie_ms=140, courbe=[[0, -18], [round(.35 * T, 3), -3], [round(.62 * T, 3), 0], [round(.93 * T, 3), -20]])); t += T * m_.uniform(.97, 1.03); aller = not aller
famille('limes_vide', 'le va-et-vient d’une lime, sans rien qui grince : douze bras dans leur sommeil', [(8.0, LIMES, dict(canaux=2, fondu=2., sonie=-32.))], ('cloth', 'rub', 'brush', 'scratch', 'sweep', 'breath', 'sawing'))

famille('pomme_croque', 'une grosse bouchée de pomme', [(1.0, [p(s, a, b, 'une pomme que l’on croque', coupe_bas=110, entree_ms=2, sortie_ms=120)]) for s, a, b in ((bsd('divers', 808019), .84, 1.58), (bsd('divers', 798675), .02, .94), (bsd('divers', 822335), .36, .95))], ('chewing', 'crunch', 'bite', 'crush', 'biting'), depart_ms=260, sortie_ms=100)

# Sept mains qui écrivent à la craie, chacune d'un vrai trait continu ; les plus proches s'arrêtent d'abord, et la dernière, la plus petite, hésite.
CRAIE_A, CRAIE_B, COUR = fsd('reprise', 398491), fsd('reprise', 398490), []
for s_, fin_, arret, x, n, v in ((CRAIE_A, 3.02, 1.00, -.55, 0, 1.08), (CRAIE_B, 2.20, 1.75, .7, -1.5, .97), (CRAIE_A, 5.66, 2.40, -.9, -3, 1.02), (CRAIE_B, 5.58, 3.05, .25, -3.5, 1.10), (CRAIE_A, 4.42, 3.70, .95, -5, .94), (CRAIE_B, 4.40, 4.35, -.3, -5.5, 1.), (CRAIE_A, 5.70, 5.20, .45, -6, .90)):
    COUR.append(p(s_, round(max(0., fin_ - arret * v), 3), fin_, 'une craie qui écrit', n, 0, vitesse=v, place=x, coupe_bas=300, souffle=14, coupe_haut=round(8500 + 600 * n), entree_ms=30, sortie_ms=40, **dans(PLACE, -16)))
COUR.append(p(CRAIE_B, 5.90, 6.22, 'une craie qui écrit', -10, 6.0, vitesse=.8, place=.45, coupe_bas=300, souffle=14, coupe_haut=4500, entree_ms=10, sortie_ms=80, **dans(PLACE, -14)))
famille('cour_se_tait', 'les craies s’arrêtent, une à une ; la dernière hésite', [(7.4, COUR, dict(canaux=2, sonie=-28., sortie_ms=600))], ('scratch', 'chalk', 'writing', 'rub', 'scrape', 'blackboard'), depart_ms=300)
famille('ballon_roule_mur', 'un ballon roule jusqu’à un mur, et s’arrête', [(3.2, [p(bsd('suite', 810894), 3.9, 6.42, 'un ballon qui roule', 0, 0, coupe_bas=70, coupe_haut=3000, entree_ms=500, sortie_ms=160, courbe=[[0, -12], [1.2, -5], [2.1, -3], [2.2, 0]], **dans(PLACE, -17))], dict(sortie_ms=400))], ('rolling', 'ball', 'rumble', 'thump', 'roll'), depart_ms=1200)

PLUME = 'brut/designers-choice/plume/Designers-Choice-Collection-Objects/OBJWrite-Blue_Snowball_Microphone_MCU_Quill_Pen_Writing_Nicholas_Judy_TDC.wav'
def grattement(d, f, a, n=0., **r): return p(PLUME, d, f, 'une plume d’oie', n, a, **{**dict(coupe_bas=900, souffle=14, entree_ms=20, sortie_ms=12), **r})
famille('plume_s_arrete', 'un souffle de vieux papier, et une plume qui s’arrête au milieu d’un trait', [(5.2, [p('brut/fsd50k/112579.wav', 1.22, 2.60, 'vieux parchemin', -4, .05, coupe_bas=140, coupe_haut=5200, vitesse=.82, entree_ms=60, sortie_ms=350, **dans(SALON, -13)), grattement(10.25, 11.95, 1.55, -1, **dans(SALON, -14)), grattement(2.35, 3.02, 3.38, 0, **dans(SALON, -14))], dict(sortie_ms=500))], ('writing', 'scratch', 'paper', 'rub', 'crumpling', 'page'), depart_ms=700)

# Pieds nus, mouillés, sur les planches ; des sauts d'enfant, de pierre en pierre, entendus de la cuisine.
NUS = [(.735, .92), (1.03, 1.19), (1.32, 1.50), (1.94, 2.08), (2.23, 2.42), (2.83, 3.02), (3.74, 3.93), (4.03, 4.24), (4.34, 4.52)]
EAUX = [(.172, .30), (.352, .50), (.965, 1.10), (2.010, 2.14)]
def nu(k, e, a=0., n=0., v=1., **r): return [p('brut/fsd50k/arr-enfants/369639.wav', *NUS[k], 'un pied nu', n, a, vitesse=v, coupe_bas=80, entree_ms=1, sortie_ms=60, **r), p(bsd('divers', 823843), *EAUX[e], 'la plante mouillée', n - 7, a + .012, vitesse=v, coupe_bas=260, souffle=10, entree_ms=1, sortie_ms=60, **r), p(STOMPS[k][0], *STOMPS[k][1:], 'la planche sous le pied', n - 8, a, vitesse=1.15, coupe_bas=70, coupe_haut=700, entree_ms=1, sortie_ms=90, **r)]
famille('pas_nu_mouille', 'un pied nu et mouillé sur une planche', [(.42, nu(k, e, v=v)) for k, e, v in ((0, 0, 1.), (2, 1, 1.03), (4, 2, .97), (5, 3, 1.), (6, 0, 1.05), (7, 1, .95))], ('footsteps', 'slap', 'walk', 'tap', 'thump', 'splash'), sortie_ms=90)
def course(graine, de, vers, n=17):
    h = random.Random(graine); L, t = [], .04
    for k in range(n):
        u = k / (n - 1); L += nu((5 * k + graine) % 9, (3 * k + graine) % 4, round(t, 3), round(-2.5 * abs(u - .55) * 4 + h.uniform(-1.2, .6), 1), round(1.06 + h.uniform(-.05, .05), 3), place=round(de + (vers - de) * u, 2), **dans(PLACE, -19)); t += h.uniform(.215, .245)
    return L
famille('pieds_nus_courent', 'des pieds nus, mouillés, qui courent sur les planches', [(4.3, course(61, -.8, .75)), (4.3, course(67, .85, -.7))], ('footsteps', 'run', 'running', 'slap', 'walk', 'patter', 'jogging'), canaux=2, sortie_ms=200)
SEMELLES = [(1.028, 1.115), (1.618, 1.71), (2.058, 2.15), (2.428, 2.52), (2.738, 2.83), (3.288, 3.38), (3.758, 3.85), (5.268, 5.36), (8.068, 8.16), (9.468, 9.56), (10.298, 10.39)]
def saute(k, a, n=0., deux=False, **r):
    L = [p(fsd('suite', 370314), *SEMELLES[k], 'une semelle d’enfant sur la pierre', n, a, vitesse=1.08, coupe_bas=90, coupe_haut=2100, pente_haut=2, entree_ms=1, sortie_ms=40, **dans(PLACE, -16), **r)]
    return L + (saute((k + 4) % 11, round(a + .024, 3), n - 2, **r) if deux else [])
MARELLE = [(0, .10, -3, 0), (3, .58, -2, 0), (1, 1.06, 0, 1), (5, 1.62, -3, 0), (2, 2.10, 0, 1), (7, 3.20, -12, 0), (8, 3.36, -10, 0), (9, 3.95, 1, 1), (4, 4.55, -3, 0), (6, 5.02, 0, 1)]      # une pierre de trop, à tout petits pas : il triche
famille('enfant_saute_pierres', 'deux pieds sautent de pierre en pierre, dehors ; un petit pas de trop, et ils repartent', [(6.2, [q for k, a, n, d in MARELLE for q in saute(k, a, n, bool(d))], dict(sonie=-30., sortie_ms=500))], ('footsteps', 'walk', 'tap', 'knock', 'hop', 'thump'), depart_ms=300)
# --- Les voix : le quai qui compte, celui qui s'excuse, le cri que l'on se passe ; puis deux lieux pleins de gens.
# Dix-sept adultes, douze hommes et cinq femmes, pris au corpus de mots parlés de MLCommons (CC BY 4.0). La même personne dit « deux » et « trois » ; le corpus
# n'a pas de mot de deux lettres : le « un » est le début de « ainsi », tenu un peu plus longtemps, ou la fin de « aucun », dits par la même personne ou par une voix de même hauteur.
# Chaque mot : prise, début, fin, instant le plus fort depuis le début, vitesse, durée tenue. On cale les voix sur cet instant, comme des gens qui comptent ensemble.
HOMMES, FEMMES = 12, 5
QUAI = [(('ainsi__common_voice_fr_19603819', 0.276, 0.424, 0.08, 1.002, 0.2), ('deux__common_voice_fr_19610783', 0.355, 0.665, 0.212, 1.0, None), ('trois__common_voice_fr_19610809', 0.39, 0.635, 0.155, 1.0, None)),
        (('aucun__common_voice_fr_19667073', 0.48, 0.66, 0.036, 1.021, None), ('deux__common_voice_fr_22008455', 0.31, 0.58, 0.103, 1.0, None), ('trois__common_voice_fr_22008377', 0.27, 0.645, 0.179, 1.0, None)),
        (('ainsi__common_voice_fr_18672923', 0.292, 0.436, 0.036, 0.919, 0.2), ('deux__common_voice_fr_22011795', 0.325, 0.57, 0.115, 1.0, None), ('trois__common_voice_fr_22011697', 0.29, 0.535, 0.131, 1.0, None)),
        (('ainsi__common_voice_fr_18640795', 0.272, 0.424, 0.04, 1.051, 0.2), ('deux__common_voice_fr_22026011', 0.25, 0.74, 0.34, 1.0, None), ('trois__common_voice_fr_22026001', 0.25, 0.69, 0.226, 1.0, None)),
        (('ainsi__common_voice_fr_17324233', 0.184, 0.32, 0.024, 0.93, 0.2), ('deux__common_voice_fr_22093990', 0.39, 0.675, 0.071, 1.0, None), ('trois__common_voice_fr_22094022', 0.285, 0.72, 0.204, 1.0, None)),
        (('aucun__common_voice_fr_20280495', 0.492, 0.68, 0.031, 1.009, None), ('deux__common_voice_fr_18901583', 0.38, 0.62, 0.085, 1.0, None), ('trois__common_voice_fr_18901599', 0.395, 0.635, 0.12, 1.0, None)),
        (('aucun__common_voice_fr_18269731', 0.464, 0.73, 0.128, 0.953, None), ('deux__common_voice_fr_22011348', 0.32, 0.585, 0.174, 1.0, None), ('trois__common_voice_fr_22011294', 0.27, 0.59, 0.217, 1.0, None)),
        (('ainsi__common_voice_fr_17322655', 0.204, 0.328, 0.048, 0.972, 0.2), ('deux__common_voice_fr_22132780', 0.275, 0.625, 0.221, 1.0, None), ('trois__common_voice_fr_22132785', 0.26, 0.705, 0.297, 1.0, None)),
        (('aucun__common_voice_fr_18719401', 0.512, 0.715, 0.034, 0.999, None), ('deux__common_voice_fr_22018827', 0.33, 0.645, 0.173, 1.0, None), ('trois__common_voice_fr_22018748', 0.325, 0.6, 0.141, 1.0, None)),
        (('chacun__common_voice_fr_17323115', 0.432, 0.7, 0.182, 0.966, None), ('deux__common_voice_fr_21945158', 0.19, 0.69, 0.321, 1.0, None), ('trois__common_voice_fr_21945157', 0.23, 0.585, 0.193, 1.0, None)),
        (('ainsi__common_voice_fr_17305609', 0.18, 0.32, 0.068, 1.003, 0.2), ('deux__common_voice_fr_22111982', 0.405, 0.595, 0.085, 1.0, None), ('trois__common_voice_fr_22111987', 0.375, 0.545, 0.077, 1.0, None)),
        (('ainsi__common_voice_fr_19181997', 0.268, 0.368, 0.064, 1.003, 0.2), ('deux__common_voice_fr_19181870', 0.435, 0.58, 0.065, 1.0, None), ('trois__common_voice_fr_19182090', 0.36, 0.665, 0.137, 1.0, None)),
        (('ainsi__common_voice_fr_19808991', 0.26, 0.396, 0.08, 1.048, 0.2), ('deux__common_voice_fr_18389539', 0.315, 0.68, 0.174, 1.0, None), ('trois__common_voice_fr_18389539', 0.365, 0.65, 0.155, 1.0, None)),
        (('ainsi__common_voice_fr_19733732', 0.204, 0.32, 0.08, 0.995, 0.2), ('deux__common_voice_fr_22022029', 0.31, 0.62, 0.188, 1.0, None), ('trois__common_voice_fr_22022028', 0.315, 0.635, 0.201, 1.0, None)),
        (('ainsi__common_voice_fr_19952452', 0.208, 0.336, 0.088, 1.03, 0.2), ('deux__common_voice_fr_22098659', 0.28, 0.64, 0.211, 1.0, None), ('trois__common_voice_fr_22098700', 0.295, 0.67, 0.225, 1.0, None)),
        (('ainsi__common_voice_fr_19758242', 0.328, 0.464, 0.096, 0.934, 0.2), ('deux__common_voice_fr_22082236', 0.295, 0.655, 0.177, 1.0, None), ('trois__common_voice_fr_22082238', 0.28, 0.675, 0.25, 1.0, None)),
        (('ainsi__common_voice_fr_19962400', 0.304, 0.436, 0.076, 1.001, 0.2), ('deux__common_voice_fr_20091704', 0.44, 0.585, 0.065, 1.0, None), ('trois__common_voice_fr_20091703', 0.41, 0.595, 0.083, 1.0, None))]
def compte(graine, qui, t0=.35, mesure=1.08, n=0., pres=4, autres=0):
    """« Un, deux, trois », à mi-voix : quelques voix toutes proches, dont au moins une femme, les autres derrière ; « autres » ajoute du monde plus loin sur la place."""
    h = random.Random(graine); qui = h.sample(qui, len(qui)); Q = []
    if pres < len(qui) and all(i < HOMMES for i in qui[:pres]): k = next((k for k, i in enumerate(qui) if i >= HOMMES), 0); qui[pres - 1], qui[k] = qui[k], qui[pres - 1]
    for k, i in enumerate(qui + [h.choice(qui) for _ in range(autres)]):
        loin = k >= len(qui); pre = k < pres; x = h.uniform(-.5, .5) if pre else h.uniform(-.95, .95); dans_ = {} if pre else dans(PLACE, -7 if loin else -13, -1 if loin else 0); v = h.choice([.91, .94, 1.06, 1.09]) if loin else 1.; retard = h.uniform(-.03, .03) + (h.uniform(.05, .12) if loin else 0)
        for m, (prise, d, f, fort, vit, tenu) in enumerate(QUAI[i]):
            a = t0 + m * mesure + retard + h.gauss(0, .014) - fort / (vit * v)
            Q.append(p(f'brut/mswc/choisis/{prise}.opus', d, f, ('une voix du quai, toute proche' if pre else 'des voix du quai'), round(n + (h.uniform(-4, 0) if pre else h.uniform(-13, -7) if not loin else h.uniform(-20, -14)), 1), round(max(0., a), 3), vitesse=round(vit * v, 3), place=round(x, 2),
                       coupe_bas=120, coupe_haut=5200 if pre else 3200 if not loin else 1800, entree_ms=8, sortie_ms=2 if tenu else 45, **({'tenir': tenu} if tenu else {}), **dans_))
    return Q
TOUS = list(range(len(QUAI)))
famille('quai_compte', 'tout le quai compte à mi-voix : un, deux, trois', [(3.9, compte(6501 + g, TOUS, autres=8), dict(canaux=2, sonie=-26., sortie_ms=300)) for g in range(4)], ('speech', 'crowd', 'chatter', 'conversation', 'whispering'), depart_ms=400)
MONTE = [q for k, (nb, pres, autres, n) in enumerate(((3, 2, 0, -7.), (7, 3, 0, -4.), (len(QUAI), 4, 8, -1.5), (len(QUAI), 4, 24, 0.))) for q in compte(6511 + k, TOUS[k:k + nb] if nb < len(QUAI) else TOUS, t0=.4 + 4.7 * k, n=n, pres=pres, autres=autres)]
famille('quai_compte_monte', 'trois personnes comptent, puis sept, puis tout le quai ; entre deux comptes, on tire', [(19.6, MONTE, dict(canaux=2, sonie=-25., sortie_ms=900))], ('speech', 'crowd', 'chatter', 'conversation'), depart_ms=500)
famille('pardon_tout_bas', 'quelqu’un a toussé, et s’excuse tout bas', [(1.1, [p(f'brut/mswc/choisis/pardon__common_voice_fr_{i}.opus', a, b, 'quelqu’un dit pardon', 0, .05, coupe_bas=110, coupe_haut=5200, entree_ms=8, sortie_ms=60)]) for i, a, b in ((18195526, .27, .69), (19740836, .265, .755), (17588293, .33, .69))], ('speech', 'whispering', 'conversation', 'male speech', 'female speech'), depart_ms=250)
# Le cri que l'on se passe dans la tempête. cri_releve laisse la place de la première voix, celle de Voltebrise.
HE, HE_F = fsd('voix', 328842), bsd('voix', 362665)
def releve(a, loin, autre): return [p(HE_F, *loin, 'une voix, plus loin dans la file', -7, a, loin_m=40, coupe_bas=250, coupe_haut=3600, place=.35, sortie_ms=80, **dans(PLACE, -4)), p(HE, *autre, 'une autre, tout au bout', -16, a + 1.0, loin_m=120, coupe_bas=300, coupe_haut=1700, pente_haut=2, place=.7, sortie_ms=80, vitesse=.94, **dans(PLACE, 0, -3))]
famille('cri_passe', 'un cri bref, puis le même, plus loin, puis tout au bout', [(3.6, [p(HE, d, f, 'un cri, tout près', 0, .04, coupe_bas=200, place=-.15, entree_ms=6, sortie_ms=70, **dans(PLACE, -12)), *releve(.95, l, q)], dict(canaux=2, sortie_ms=500)) for (d, f), l, q in (((.91, 1.27), (6.53, 6.90), (3.33, 3.58)), ((3.33, 3.58), (8.62, 9.18), (.91, 1.27)))], ('shout', 'speech', 'yell', 'call', 'male speech'), depart_ms=200)
famille('cri_releve', 'le cri repris plus loin, puis tout au bout, sans la première voix', [(2.6, releve(.02, l, q), dict(canaux=2, sortie_ms=500)) for l, q in (((6.53, 6.90), (3.33, 3.58)), ((8.62, 9.18), (.91, 1.27)))], ('shout', 'speech', 'yell', 'call', 'female speech'), depart_ms=250)
# Une grande salle pleine, au petit matin : des portes mouillées qui s'égouttent, et des gens qui parlent bas pour ne pas réveiller les autres.
BAS, CHUCHOTE, GOUTTE = [(bsd('voix', 806682), a, b) for a, b in ((.2, 4.6), (10.9, 15.3), (19.3, 24.0))] + [(bsd('voix', 806688), a, b) for a, b in ((.3, 5.6), (9.9, 14.8), (19.1, 24.9))], fsd('voix', 144904), [('brut/bsd/807590.wav', a, b) for a, b in ((.0, .8), (1.0, 1.46), (1.655, 2.48), (2.745, 3.55), (3.855, 4.66), (4.985, 5.86), (6.57, 7.25))]
famille('salle_au_matin', 'de l’eau qui goutte, et des voix que l’on retient', [(28.0, [p(CATHEDRALE, 560.0, 591.0, 'une salle pleine qui se tait', -20, 0, coupe_bas=120, coupe_haut=1500, entree_ms=5, sortie_ms=5),
    semis('des voix basses, dans une langue inventée', BAS, 9, 6601, .0, 27.5, [-15, -7], vitesse=[.9, 1.06], place=[-.95, .95], coupe_haut=[700, 1500], ecart_s=1.6, coupe_bas=140, souffle=8, entree_ms=250, sortie_ms=500, **dans(EGLISE, -3)), semis('quelqu’un chuchote', [(CHUCHOTE, 2.5, 4.4), (CHUCHOTE, 5.0, 7.6)], 4, 6602, 2.0, 26.0, [-20, -14], place=[-.8, .8], coupe_haut=[2200, 4200], ecart_s=4., coupe_bas=300, entree_ms=180, sortie_ms=300, **dans(EGLISE, -6)),
    semis('les portes s’égouttent', GOUTTE, 34, 6603, .0, 30.4, [-17, -6], vitesse=[.72, 1.15], place=[-.95, .95], coupe_haut=[2200, 9000], ecart_s=.16, coupe_bas=250, entree_ms=1, sortie_ms=60, **dans(EGLISE, -9)), semis('des gens dorment', AIRS, 20, 6604, .0, 30.0, [-24, -15], vitesse=[.7, .95], place=[-1, 1], coupe_haut=[700, 1800], coupe_bas=150, souffle=8, entree_ms=120, sortie_ms=260, **dans(EGLISE, -8))], dict(canaux=2, fondu=3., sonie=-31.))], ('water', 'drip', 'whispering', 'inside', 'speech', 'drop'))
# Tout un escalier qui dort, dans l'écho mesuré d'une cage d'escalier. Chaque dormeur garde son propre rythme, lent et régulier ; comme ce rythme tient un nombre entier de fois dans la boucle, le raccord tombe juste.
ESCALIER, TOUR = lieu('une cage d’escalier', 818246, duree_s=1.2), 26.0
DORMEUR, DORMEUSE = fsd('dort', 195794), fsd('dort', 18631)
def endormi(source, inspire, expire, n, place, haut, tours, depart, v=.9, db=-9):
    """Une personne qui dort : une inspiration, un petit temps, une expiration un peu plus forte, « tours » fois par boucle."""
    Q, pas = [], TOUR / tours
    for k in range(int((TOUR + 3.2) / pas) + 1):
        t = depart + k * pas + .22 * ((k % tours) * .618 % 1 - .5)
        for (d, f), t_, m in ((inspire, t, n - 4), (expire, t + (inspire[1] - inspire[0]) / v + .18, n)):
            if 0 <= t_ < TOUR + 3: Q.append(p(source, d, f, 'quelqu’un dort', m, round(t_, 3), vitesse=v, place=place, coupe_bas=150, coupe_haut=haut, souffle=12, entree_ms=110, sortie_ms=240, **dans(ESCALIER, db)))
    return Q
AIR = lambda i: fsd('respire', i)
DORMEURS = [*[{**q, **dans(ESCALIER, -12)} for q in quelquun(CALME, 0, .15, 5200, (.2, 14.55, 29.6), (20.6, 2.2, 10.6))], *endormi(AIR(146769), (.55, 1.42), (2.18, 3.95), -6, -.5, 4200, 5, 2.6, v=.95), *endormi(DORMEUR, (4.15, 5.45), (5.75, 7.55), -10, .6, 3200, 6, 1.3, v=1.), *endormi(AIR(399291), (.0, .82), (1.06, 2.08), -13, -.85, 2800, 7, .9, v=.84),
    *endormi(AIR(364483), (.08, 1.12), (1.16, 2.55), -14, .9, 2600, 5, 4.4), *endormi(DORMEUSE, (3.62, 4.02), (4.10, 4.78), -15, .35, 2800, 7, 2.2, v=.72, db=-7), *endormi(AIR(363654), (.06, .72), (1.36, 2.04), -17, -.3, 2200, 6, 3.4, v=.78, db=-6), *endormi(SOUFFLEUR, (.48, 2.12), (2.36, 4.25), -18, -.95, 2000, 5, 1.6, v=1., db=-6), *endormi(AIR(361869), (.15, 1.0), (1.05, 2.0), -19, .75, 1900, 6, 2.0, db=-5)]
famille('escalier_dort', 'un escalier entier qui respire', [(TOUR, [*DORMEURS, semis('les autres, marche après marche', AIRS, 22, 6611, .0, 28.4, [-32, -25], vitesse=[.78, .98], place=[-1, 1], coupe_haut=[1100, 2400], coupe_bas=160, souffle=10, entree_ms=150, sortie_ms=300, **dans(ESCALIER, -4)),
    semis('le bois travaille', [('brut/bsd/822745.wav', 1.08, 1.78), ('brut/bsd/822745.wav', 5.65, 6.77)], 2, 6612, 8., 22., [-22, -19], vitesse=[.7, .85], place=[-.7, .7], coupe_haut=900, ecart_s=6., coupe_bas=90, entree_ms=20, sortie_ms=150, **dans(ESCALIER, -4))], dict(canaux=2, fondu=3., sonie=-31.))], ('breath', 'wind', 'snoring', 'waves', 'sigh'))
famille('planche_assise', 'une planche craque : quelqu’un s’est assis', [(1.9, [p(MANCHE, 11.13, 11.68, 'un manteau que l’on ramasse', -19, .0, coupe_bas=300, coupe_haut=3200, souffle=10, entree_ms=120, sortie_ms=200, vitesse=.8), p(f'brut/bsd/{i}.wav', .0, f, 'une planche', 0, .30, coupe_bas=70, vitesse=.82, entree_ms=8, sortie_ms=60, **dans(ESCALIER, -13))], dict(sortie_ms=350)) for i, f in ((802582, .7), (802574, .73))], ('creak', 'wood', 'door', 'crackle', 'squeak'), depart_ms=520)
# --- Les grands : une toux de la taille d'une ville, deux masses qui s'appuient, un ciel d'oiseaux, la mer qui retombe.
TOUSSE, TOUSSE_B = bsd('suite', 835646), fsd('toux', 207829)
def racle_loin(a, T, n, v=.46, k=0): return p(LOURDE, (3.85, 7.50, 10.95, 14.50)[k], round((3.85, 7.50, 10.95, 14.50)[k] + T * v, 3), 'un sac que l’on traîne', n, a, vitesse=v, coupe_bas=45, coupe_haut=900, pente_haut=2, entree_ms=250, sortie_ms=500, courbe=[[0, -6], [.15 * T, 0], [.5 * T, -2], [.62 * T, -7], [.72 * T, -1], [T, -16]])
def quinte(a, n, v, k): return [p(CHOC, *((2.10, 2.50), (7.30, 7.95), (4.58, 4.98), (1.20, 1.62))[k], 'un choc dans la poitrine', n, a, vitesse=v, coupe_bas=28, coupe_haut=700, pente_haut=2, entree_ms=3, sortie_ms=160),
                                p(TOUSSE, *((11.79, 12.17), (12.27, 12.47), (12.85, 13.26), (11.79, 12.17))[k], 'une vraie toux, très ralentie', n - 3, a + .03, vitesse=round(v * .72, 3), coupe_bas=40, coupe_haut=620, pente_haut=2, entree_ms=5, sortie_ms=200)]
famille('cindre_toux', 'Cindre tousse : un choc sourd, puis un long frottement, comme un sac de charbon que l’on traîne', [(6.4, [*quinte(.02, 0, .46, k), *([*quinte(1.02, -5, .42, (k + 1) % 4)] if k == 1 else []), racle_loin(1.1 + .5 * (k == 1), 3.9, -7, .44 + .02 * k, k), p(CHARBON, 0., 2.45, 'du charbon', -10, 1.3 + .5 * (k == 1), vitesse=.62, coupe_bas=70, coupe_haut=2200, entree_ms=300, sortie_ms=700), p(ORAGE, 1745.6, 1749.6, 'la ville qui renvoie le coup', -15, .35, coupe_bas=35, coupe_haut=260, pente_haut=3, entree_ms=500, sortie_ms=1800)], dict(sortie_ms=900)) for k in range(3)], ('thump', 'explosion', 'cough', 'rumble', 'scrape', 'thunder', 'drag'), depart_ms=600)
# La même quinte, entendue par les semelles : plus aucun aigu, et elle monte.
def sous_la_rue(graine, temps):
    h = random.Random(graine); L = []
    for i, t in enumerate(temps):
        for q in quinte(t, -11 + 11 * i / (len(temps) - 1), round(h.uniform(.42, .52), 3), (i + graine) % 4): L.append({**q, 'coupe_haut': 330, 'pente_haut': 2})
        L.append(p(TOUSSE, *((11.79, 12.17), (12.27, 12.47), (12.85, 13.26))[(i + graine) % 3], 'une vraie toux, très ralentie', -22 + 11 * i / (len(temps) - 1), t + .05, vitesse=.40, coupe_bas=230, coupe_haut=620, pente_haut=2, entree_ms=40, sortie_ms=250))
    return L + [p(ORAGE, 1746.0, 1752.6, 'le sol qui gronde', -7, .0, coupe_bas=32, coupe_haut=300, pente_haut=2, entree_ms=1500, sortie_ms=1800, courbe=[[0, -14], [3.6, 0], [4.6, -3], [6.6, -24]])]
famille('cindre_quinte_rue', 'une quinte de toux qui monte par les semelles', [(6.8, sous_la_rue(1, (.15, 1.25, 2.05, 2.70, 3.25, 3.75))), (6.8, sous_la_rue(2, (.10, .95, 2.10, 2.75, 3.55)))], ('rumble', 'thunder', 'thump', 'explosion', 'earthquake', 'heart'), depart_ms=900, sortie_ms=900)

# L'air descend dans le puits et passe entre les gens : quatre poumons qui se relaient, chacun part avant que l'autre ne finisse.
def passe(s, d, f, a, T, n, x, haut, bosse=.5): return p(s, d, f, 'l’air qui passe entre les gens', n, a, vitesse=round((f - d) / T, 4), coupe_bas=55, coupe_haut=haut, souffle=8, entree_ms=70, sortie_ms=70, place=x, courbe=[[0, -28], [.18 * T, -12], [bosse * T, 0], [.85 * T, -10], [T, -30]])
famille('cindre_inspiration_longue', 'une inspiration qui descend vers le fond du puits, et qui ne finit pas', [(13.5, [p(ISLAY, 65.0, 78.5, 'le puits', -6, 0, coupe_bas=35, coupe_haut=700, pente_haut=3, entree_ms=900, sortie_ms=900, courbe=[[0, -12], [3, -3], [11.5, 0], [13.5, -6]]), p(ROYAN, 21.3, 33.5, 'un rocher qui siffle', -7, .6, vitesse=.95, coupe_bas=450, coupe_haut=2200, pente_haut=3, entree_ms=1800, sortie_ms=1500, courbe=[[0, -12], [5, -2], [11, 0], [12.7, -14]]),
    passe(HOMME_C, 2.66, 3.62, 0, 4.6, -2, [-.9, .1], 2600, .6), passe(HOMME_B, 2.22, 3.17, 2.5, 4.8, 0, [.9, -.3], 2300), passe(FEMME, 2.20, 3.55, 5.0, 4.9, -1, [-.7, .8], 2000), passe(HOMME_C, 5.28, 6.30, 7.3, 4.9, 0, [.6, -.9], 1700), passe(HOMME_B, 4.80, 5.80, 9.3, 4.2, -1, [-.3, .5], 1400, .6)], dict(canaux=2, entree_ms=5, sortie_ms=900))], ('wind', 'breath', 'ocean', 'waves', 'snoring'), depart_ms=3000)
ARBRE, GLACE = 'brut/radio-aporee/nature/troncs/aporee_54877_62741/breathingsingingtree.wav', 'brut/radio-aporee/nature/glace/aporee_51900_59267/IceBooms.wav'
famille('titans_s_appuient', 'dehors, deux masses qui se calent l’une contre l’autre, et un très long soupir', [(9.0, [p(ARBRE, 113.2, 115.75, 'deux vrais troncs qui frottent', -3, .1, vitesse=.52, coupe_bas=40, coupe_haut=900, pente_haut=4, entree_ms=250, sortie_ms=250, place=[-.7, -.2]), p(ARBRE, 182.2, 183.7, 'deux vrais troncs qui frottent', -7, 1.1, vitesse=.47, coupe_bas=40, coupe_haut=800, pente_haut=4, entree_ms=250, sortie_ms=300, place=[.8, .2]),
    p(GLACE, 60.30, 62.2, 'la glace d’un lac', -6, 2.35, vitesse=.5, coupe_bas=35, coupe_haut=800, pente_haut=2, entree_ms=5, sortie_ms=500, place=-.2), p(BLOC, 10.59, 10.80, 'la pierre qui se cale', -3, 2.35, vitesse=.36, coupe_bas=28, coupe_haut=420, pente_haut=2, entree_ms=6, sortie_ms=250, place=.1), racle_loin(.4, 2.3, -12, .42, 2),
    p(fsd('respire', 389998), .33, 3.9, 'un très long soupir', 0, 3.35, vitesse=.66, coupe_bas=55, coupe_haut=1500, pente_haut=2, souffle=10, entree_ms=500, sortie_ms=900, courbe=[[0, -20], [.5, -7], [1.1, 0], [2.8, -3], [5.4, -16]]), p(ISLAY, 30.4, 35.6, 'un lieu qui respire', -5, 3.3, coupe_bas=35, coupe_haut=900, pente_haut=3, entree_ms=150, sortie_ms=1200, courbe=expire(5.2)), p(HOMME_A, 2.18, 4.10, 'un très long soupir', -5, 3.6, vitesse=.38, coupe_bas=50, coupe_haut=1100, entree_ms=100, sortie_ms=600, place=.35)], dict(canaux=2, sortie_ms=900))], ('creak', 'wind', 'breath', 'groan', 'thunder', 'ocean', 'sigh'), depart_ms=2600)

# Des braises sur la tôle : chaque braise tombe, rebondit de plus en plus vite, et grésille une seconde.
FEUILLES = [(bsd('tole', 806647), a, a + .34) for a in (1.715, 3.885, 5.945, 7.885, 10.185, 12.715, 14.61, 16.555, 20.21, 21.67, 23.43, 25.085)]
GRAINS = [(bsd('tole', 811946), a, a + .062) for a in (1.332, 1.476, 1.632, 1.800, 1.872, 1.940, 2.004)]
GRILLE = [(fsd('feu', 405755), 1.385, 1.95), (fsd('feu', 405755), 1.95, 2.60), (fsd('feu', 405753), .86, 1.60), (fsd('feu', 405753), 3.2, 3.9)]
def braise(graine, a=0., n=0., x=None, v=1.):
    h = random.Random(graine); L, t, d, k = [], a, h.uniform(.17, .25), {} if x is None else dict(place=x)
    for i in range(h.randint(4, 6)):
        L += [p(*GRAINS[h.randrange(7)], 'une vis qui tombe sur un toit de tôle', round(n - 3.4 * i, 1), round(t, 3), vitesse=round(v * h.uniform(.72, .95) * 1.03 ** i, 3), coupe_bas=300, coupe_haut=6500, entree_ms=1, sortie_ms=25, **k),
              p(*FEUILLES[h.randrange(12)], 'une tôle que l’on frappe', round(n - 9 - 3.4 * i, 1), round(t, 3), vitesse=round(v * h.uniform(1.5, 2.1), 3), coupe_bas=150, coupe_haut=2600, entree_ms=1, sortie_ms=110, **k)]; t += d; d *= h.uniform(.58, .70)
    return L + [p(*GRILLE[h.randrange(4)], 'de l’eau sur une poêle brûlante', round(n - 14, 1), round(a + .05, 3), coupe_bas=900, coupe_haut=7000, entree_ms=30, sortie_ms=350, courbe=[[0, 0], [.6, -14]], **k)]
famille('braise_rebond', 'une braise tombe sur la tôle, rebondit et grésille', [(1.1, braise(7100 + k)) for k in range(6)], ('metal', 'knock', 'tap', 'thump', 'hail', 'bouncing'), sortie_ms=200)
b_ = random.Random(7200); PLUIE = [p(bsd('eau', 819793), 4.0, 14.0, 'de la vraie grêle', -9, 0, vitesse=.85, coupe_bas=220, coupe_haut=4200, entree_ms=5, sortie_ms=5, place=0.), p(bsd('eau', 822760), 3.0, 13.0, 'de la vraie grêle', -12, 0, vitesse=.85, coupe_bas=250, coupe_haut=3200, entree_ms=5, sortie_ms=5, place=-.4)]
for k in range(46): PLUIE += braise(7300 + k, round(.05 + 11.4 * (k + b_.random()) / 46, 3), round(b_.triangular(-17, 0, -12), 1), round(b_.uniform(-.95, .95), 2), round(b_.uniform(.75, 1.25), 3))
famille('braises_tole', 'de la grêle, mais chaude, qui rebondit partout sur la tôle', [(10.0, PLUIE, dict(fondu=2., sonie=-24.))], ('hail', 'rain', 'metal', 'tap', 'rattle', 'raindrop', 'patter'), canaux=2)

NUEE, GAZOUIS = f'{APOREE}/nuee/aporee_58066_66568/0021258starlingflockcarspassingvoicesquietbirdsflyoffwinddistravenedit.mp3', f'{APOREE}/nuee/aporee_66904_77412/flutebitr.mp3'
BATTE = [(fsd('reprise', 330965), .22, 1.42), (fsd('reprise', 330966), .14, 1.18), (fsd('reprise', 330964), .47, 1.52), (fsd('reprise', 330967), .32, 1.62), (fsd('reprise', 207387), .22, 1.86), (fsd('reprise', 207387), .30, 1.10), (fsd('reprise', 120107), .82, 2.10), (fsd('reprise', 120107), 2.98, 3.92)]
def essor(a, v, n, x, haut): T = 2.5 / v; return p(NUEE, 239.42, 241.92, 'des étourneaux qui s’envolent', n, a, vitesse=v, coupe_bas=420, coupe_haut=haut, entree_ms=120, sortie_ms=700, place=x, courbe=[[0, -14], [.22 * T, 0], [.5 * T, -3], [T, -18]])
famille('nuee_envol', 'des milliers d’oiseaux s’envolent d’un coup, puis s’éloignent', [(10.0, [semis('des ailes toutes proches', BATTE, 34, 7401, .0, 3.4, [-13, 0], vitesse=[1.05, 1.5], place=[-1, 1], coupe_haut=[3000, 11000], densite=[[0, 1.4], [.5, 1.6], [1.4, .8], [3.4, .15]], coupe_bas=260, entree_ms=5, sortie_ms=160),
    semis('des ailes, plus loin', BATTE, 110, 7402, .25, 7.6, [-27, -12], vitesse=[1.2, 1.9], place=[-1, 1], coupe_haut=[900, 4200], densite=[[.25, .6], [1.6, 1.4], [3.5, .9], [7.6, .12]], coupe_bas=300, entree_ms=20, sortie_ms=180),
    essor(.10, 1.05, -8, [-.7, .1], 9000), essor(.7, .9, -7, [.5, -.4], 6500), essor(1.6, .82, -10, [-.2, .8], 4500), essor(2.8, .76, -14, [.6, -.3], 3000),
    p(NUEE, 222.0, 232.0, 'des étourneaux qui pépient', -5, .1, coupe_bas=1000, coupe_haut=9000, entree_ms=40, sortie_ms=1500, place=[-.5, .6], courbe=[[0, -8], [.6, 0], [3, -2], [6.5, -11], [9.8, -24]]), p(GAZOUIS, 26.0, 36.0, 'une nuée qui pépie', -6, 0, coupe_bas=1100, coupe_haut=8000, entree_ms=40, sortie_ms=1500, place=[.5, .9], courbe=[[0, -12], [1, 0], [3.5, -3], [7, -13], [9.8, -26]])], dict(canaux=2, sortie_ms=1500))], ('bird', 'flap', 'wing', 'wind', 'pigeon', 'chirp', 'applause', 'flock'), depart_ms=900)

BARRAGE, ECLUSE, GOUTTIERES, GOUTTES = bsd('eau', 811347), f'{APOREE}/ecluse/aporee_28970_33359/ecluseducanal.mp3', (bsd('eau', 808488), bsd('eau', 808490)), [('brut/bsd/807590.wav', .02, .5), ('brut/fsd50k/273870.wav', .02, .5), ('brut/fsd50k/273869.wav', .02, .5)]
def paquet(a, d, T, n, x, haut, v): return p(BARRAGE, d, round(d + T * v, 3), 'un pan de mer qui retombe', n, a, vitesse=v, coupe_bas=35, coupe_haut=haut, entree_ms=60, sortie_ms=600, place=x, courbe=[[0, -24], [.10 * T, -4], [.17 * T, 0], [.45 * T, -7], [T, -30]])
def gerbe(d, a, n, x, haut, v=.8): return p(ISLAY, d, round(d + 3.2 * v, 3), 'un trou souffleur qui crache', n, a, vitesse=v, coupe_bas=45, coupe_haut=haut, entree_ms=40, sortie_ms=900, place=x, courbe=[[0, -10], [.35, 0], [1.3, -5], [3.2, -24]])
famille('mer_retombe', 'la mer retombe le long de la ville, et n’en finit pas', [(16.0, [q for a, d, T, n, x, haut, v, g in ((.0, 1., 5.6, 0, [-.3, .1], 4200, .62, 30.4), (2.2, 9., 4.8, -3, .75, 3200, .7, 103.4), (4.3, 15., 4.6, -5, -.85, 2700, .66, 203.4), (6.7, 21., 4.6, -8, .4, 2200, .74, 30.4), (9.3, 3., 4.4, -12, -.5, 1700, .7, 103.4)) for q in (paquet(a, d, T, n, x, haut, v), gerbe(g, a + .1, n - 2, x if not isinstance(x, list) else 0., haut, v + .15))] + [p(ECLUSE, 8.3, 23.3, 'une écluse qui déborde', -14, .6, coupe_bas=60, coupe_haut=2400, entree_ms=1200, sortie_ms=3500, place=.1, courbe=[[0, -10], [2, 0], [8, -5], [15, -24]]),
    p(GOUTTIERES[0], 2.0, 15.0, 'des gouttières', -15, 2.2, coupe_bas=250, coupe_haut=6000, entree_ms=1800, sortie_ms=3000, place=-.8, courbe=[[0, -12], [5, 0], [9, -3], [13, -20]]), p(GOUTTIERES[1], 3.0, 15.5, 'des gouttières', -16, 3.1, coupe_bas=250, coupe_haut=6000, entree_ms=1800, sortie_ms=3000, place=.85, courbe=[[0, -12], [5, 0], [8, -3], [12.5, -18]])], dict(canaux=2, sonie=-22., sortie_ms=1200))], ('water', 'waterfall', 'ocean', 'waves', 'rain', 'stream', 'splash'), depart_ms=1500)
ECOLE, CLOCHE_V = f'{APOREE}/cloche/aporee_58797_67462/BruayJulesFerry.wav', round(1318.51 / 1713, 4)      # la cloche, ramenée sur un mi
famille('ecole_loin', 'très loin, tout en bas, la cloche d’une école et des enfants qui sortent', [(12.5, [p(ECOLE, .36, 5.35, 'la cloche d’une vraie école', 0, .25, vitesse=CLOCHE_V, coupe_bas=250, coupe_haut=1500, pente_haut=2, loin_m=500, entree_ms=10, sortie_ms=1200, **dans(PLACE, -3, -2)), p(ECOLE, 5.6, 13.6, 'la sortie de la même école', -6, 4.2, coupe_bas=250, coupe_haut=1500, pente_haut=1, loin_m=500, entree_ms=1200, sortie_ms=2500, courbe=[[0, 0], [4.9, 0], [5.2, -10], [5.9, -10], [6.3, -2], [8, -4]], **dans(PLACE, -2, -3))], dict(sonie=-33., sortie_ms=1500))], ('bell', 'children', 'playing', 'speech', 'outside', 'bird'), depart_ms=1500)
# --- Neuf scènes de plus. Un anneau de fer que l'on touche : ses modes sont ceux d'un anneau (1 : 2,7 : 5,3), posés sur ré, sol et sol ; chacun est double, car un anneau forgé n'est jamais bien rond, et il bat.
PAILLE = [('brut/bsd/836390.wav', 1.64, 2.73), ('brut/bsd/836390.wav', 11.98, 13.336), ('brut/bsd/836390.wav', 16.734, 17.966)]
def anneau(k, paille, *modes, encore=None):
    semelle = (fsd('suite', 370314), *SEMELLES[k])
    return [p(*semelle, 'une semelle sur le fer', -3, .06, vitesse=.78, coupe_bas=70, coupe_haut=1600, pente_haut=2, entree_ms=1, sortie_ms=60, **dans(EGLISE, -22)),
            p(*semelle, 'un anneau de fer haut comme un homme', 0, .062, vitesse=.78, coupe_bas=60, entree_ms=1, sortie_ms=60, resonne=dict(partiels=[list(m) for m in modes], db=0, sec_db=-70), courbe=[[0, -10], [.06, -3], [.3, 0], [16, 0]], **dans(EGLISE, -17)),
            p(*PAILLE[paille], 'un peu de paille dessous', -15, 0, coupe_bas=250, coupe_haut=5200, souffle=8, entree_ms=40, sortie_ms=300),
            *([p(fsd('suite', 370314), *SEMELLES[encore], 'une semelle sur le fer', -12, .41, vitesse=.95, coupe_bas=90, coupe_haut=1900, pente_haut=2, entree_ms=1, sortie_ms=60, **dans(EGLISE, -22))] if encore else [])]
famille('anneau_repond', 'un anneau de fer haut comme un homme, touché de la semelle : il répond tout bas, et très longtemps', [
    (15.0, anneau(1, 0, [146.83, 0, 17], [147.29, -4, 15], [392.0, -12, 9], [392.9, -16, 8], [783.99, -22, 4], [1318.5, -30, 1.6])),
    (15.0, anneau(6, 1, [146.83, 0, 18], [147.33, -6, 15], [392.0, -16, 9], [392.8, -18, 8], [783.99, -27, 4])),
    (15.0, anneau(9, 2, [146.83, 0, 16], [147.25, -3, 15], [392.0, -9, 9], [393.0, -14, 8], [783.99, -19, 4], [1318.5, -27, 1.6], encore=4))], ('bell', 'gong', 'singing bowl', 'hum', 'chime', 'metal', 'tuning fork'), proches=.93, sortie_ms=2500)

# La cloche emmitouflée : un vrai poing dans un vrai sac lourd, plus lent ; le bronze voudrait sonner, les chiffons le retiennent.
SAC = bsd('neuf', 813405)
TUE = dict(partiels=[[146.83, 0, .20], [293.66, -5, .14], [440., -13, .09]], db=-8, sec_db=0)
def etouffe(d, f, v, revient, lent, chiffon):
    return [p(SAC, d, f, 'un poing dans un sac', 0, .10, vitesse=v, coupe_bas=42, coupe_haut=1000, entree_ms=3, sortie_ms=150, resonne=TUE), p(SAC, 2.415, 2.84, 'un poing dans un sac', -20, revient, vitesse=lent, coupe_bas=42, coupe_haut=330, pente_haut=2, entree_ms=30, sortie_ms=200),
            p(MANCHE, 16.70, 17.36, 'des chiffons serrés', -19, .02, vitesse=chiffon, coupe_bas=220, coupe_haut=2600, souffle=10, entree_ms=40, sortie_ms=round(300 / chiffon))]
famille('cloche_etouffee', 'une cloche emmitouflée que l’on pousse : un poing dans un oreiller', [(1.7, etouffe(2.415, 2.84, .76, .93, .50, .80)), (1.7, etouffe(1.115, 1.375, .66, .84, .56, .95)), (1.7, etouffe(1.868, 2.035, .58, 1.02, .45, .68))], ('thump', 'punch', 'knock', 'drum', 'heart', 'thud'), proches=.88, sortie_ms=300)

# La note du vent. Ce sont de vrais fils tendus sur une lande, et ils chantent un ré : c'est la note d'Oréa. Une octave plus bas, elle passe d'abord dans le bois. Le ronflement du secteur, 100 Hz, est retiré.
FILS = 'brut/radio-aporee/nature/cables/aporee_57003_65200/windinwiresshapmosshydroedit.WAV'
def houle(T, monte=.42, tient=.7): return [[0, -46], [.12 * T, -24], [monte * T, -3], [(monte + tient) / 2 * T, 0], [tient * T, -3], [.9 * T, -26], [T, -50]]
def fil(a, T, debut, n=0., octave=1, courbe=None, **r):
    v = .5011 * octave; return p(FILS, debut, round(debut + T * v, 3), 'de vrais fils tendus dans le vent', n, a, vitesse=v, sans_raies=[100, 200, 300], coupe_bas=60, coupe_haut=360 if octave == 1 else 420, pente_haut=3, entree_ms=250, sortie_ms=250, courbe=courbe or houle(T), **r)
ECHELLE = dict(partiels=[[73.42, -2, .5], [146.83, 0, .4], [220.25, -6, .3], [293.66, -12, .25]], db=0, sec_db=-12)      # un barreau qui bat dans son trou, et rien au-dessus : la cinquième harmonique d'un ré est un fa dièse
def barreau(a, T, debut, n, courbe=None): return p(FILS, debut, round(debut + T * .5011, 3), 'un barreau qui tremble dans son logement', n, a, vitesse=.5011, sans_raies=[100, 200, 300], coupe_bas=60, fele=.35, resonne=ECHELLE, coupe_haut=300, pente_haut=4, entree_ms=250, sortie_ms=250, courbe=courbe or houle(T, .36, .62))
CRAQUE = [('brut/bsd/822745.wav', *z) for z in ((0., .66), (1.08, 1.78), (3.33, 4.17), (7.12, 7.89))]
famille('note_du_vent', 'une seule voix, immense, qui répète la même note depuis des siècles : on la sent dans le bois avant de l’entendre', [(20.0, [
    barreau(.0, 9.2, 176.0, -7), fil(.7, 9.0, 180.0), fil(1.5, 8.0, 231.0, -9, 2), barreau(9.9, 9.4, 205.0, -8), fil(10.7, 9.2, 212.0, -1), fil(11.6, 8.1, 246.0, -10, 2),
    *[p(*CRAQUE[k], 'l’échelle', n, a, vitesse=.8, coupe_bas=150, coupe_haut=2200, souffle=10, entree_ms=20, sortie_ms=120) for k, a, n in ((0, 4.6, -30), (3, 14.3, -29))]], dict(enroule=True, sonie=-27.))], ('hum', 'sine wave', 'drone', 'wind', 'bass', 'mains hum', 'throbbing', 'music'))
TIENT = [[0, 0], [1.9, 0], [2.15, -5], [2.6, -24], [3.0, -52]]
famille('note_s_arrete', 'la note s’arrête ; l’échelle vibre encore un peu', [(6.0, [
    fil(0, 3.0, 190.0, 0, courbe=TIENT), fil(0, 3.0, 238.0, -9, 2, courbe=TIENT), barreau(0, 5.6, 200.0, -12, [[0, 0], [2.4, 0], [3.0, -5], [3.8, -13], [4.7, -26], [5.6, -48]]),
    *[p(s, d, round(d + .12, 3), 'le bois qui se repose', n, a, vitesse=.85, coupe_bas=170, coupe_haut=1900, pente_haut=2, souffle=10, entree_ms=2, sortie_ms=90) for (s, d), a, n in (((CRAQUE[1][0], 1.30), 2.70, -24), ((CRAQUE[1][0], 1.45), 3.62, -28))]], dict(entree_ms=400, sortie_ms=400, sonie=-25.))], ('hum', 'sine wave', 'drone', 'bass', 'wood', 'mains hum', 'creak', 'throbbing'))

# Une place pleine la nuit, et devant elle une vraie salle de théâtre qui prend place, entendues à travers la roche : on sait que l'on parle, jamais ce qui se dit.
SALLE = bsd('neuf', 807726)
famille('murmures_derriere_roche', 'une foule qui parle bas derrière la roche, comme au théâtre avant le noir', [(13.0, [p(s, d, d + 15, role, n, 0, coupe_bas=130, coupe_haut=950, entree_ms=5, sortie_ms=5, place=x, **dans(TUNNEL, -18))
    for s, d, role, x, n in ((FETE, 300., 'une vraie place pleine, la nuit', -.75, 0), (FETE, 340., 'une vraie place pleine, la nuit', .75, 0), (SALLE, .1, 'un vrai public qui prend place au théâtre', -.25, -5), (SALLE, 14.6, 'un vrai public qui prend place au théâtre', .3, -6))], dict(canaux=2, fondu=2., sonie=-34.))], ('crowd', 'speech', 'chatter', 'hubbub', 'babble', 'rumble', 'noise', 'conversation'))

# Une ville qui cloue : onze charpentiers, chacun avec son marteau, son bois et son allure. Leurs coups gardent le rythme de la vraie main ; une mesure décale chaque série pour que deux coups ne tombent jamais ensemble.
def coups(s, *H): return s, list(H)
NAIL, BOIS, LOIN, LENTS = bsd('neuf', 378684), bsd('neuf', 420054), bsd('neuf', 810969), fsd('neuf', 419927)
SERIES = {'clou': [coups(NAIL, 1.64, 2.24, 2.83, 3.43, 4.04), coups(NAIL, 4.62, 5.20, 5.77, 6.36, 6.93, 7.50, 8.04), coups(NAIL, 11.40, 11.78, 12.29, 12.76, 13.32, 13.68)],
          'madrier': [coups(BOIS, 2.32, 3.14, 3.56, 3.98, 4.41, 4.82, 5.24, 5.71), coups(BOIS, 6.90, 7.43, 7.96), coups(BOIS, 9.50, 10.28, 10.79, 11.36, 11.84), coups(BOIS, 12.69, 13.16, 13.63, 14.10, 14.55, 15.02)],
          'autre_rue': [coups(LOIN, .44, .83, 1.25, 1.68, 2.06, 2.48, 2.87, 3.18), coups(LOIN, 6.46, 6.92, 7.34, 7.74, 8.10, 8.49, 8.94), coups(LOIN, 14.59, 15.02, 15.38)],
          'planche': [coups(fsd('neuf', 154465), .13, .81, 1.47, 2.12), coups(fsd('neuf', 154465), 2.77, 3.39, 4.03, 4.67)], 'cheville': [coups(fsd('neuf', 207782), .18, .62, 1.10, 1.60, 2.10), coups(fsd('neuf', 207782), 2.60, 3.10, 3.61, 4.10)],
          'poutre': [coups(fsd('neuf', 328762), .20, .93, 1.66, 2.40), coups(fsd('neuf', 328762), 3.12, 3.83, 4.52)], 'caisse': [coups(fsd('neuf', 337813), .74, 1.50, 2.30, 3.09), coups(fsd('neuf', 337815), .85, 1.62, 2.39, 3.11, 3.84), coups(fsd('neuf', 337816), .71, 1.35, 2.02)],
          'vite': [coups(fsd('neuf', 394891), .76, 1.05, 1.30, 1.57, 1.86, 2.12), coups(fsd('neuf', 394891), 2.92, 3.19, 3.46, 3.72, 3.96, 4.22, 4.49, 4.74)], 'volet': [coups(bsd('neuf', 811941), .54, .77, 1.00, 1.22, 1.45, 1.68), coups(bsd('neuf', 811941), 2.55, 2.97, 3.40, 3.83, 4.26), coups(bsd('neuf', 811941), 7.96, 8.35, 8.74, 9.14, 9.54, 9.93)]}
def serie(s, H, a, n, v, x, haut, ech, sec): return p(s, round(H[0] - .03, 3), round(H[-1] + .30, 3), 'un vrai marteau sur du vrai bois', n, round(a - .03 / v, 3), vitesse=v, place=x, coupe_bas=90, coupe_haut=haut, souffle=12, entree_ms=2, sortie_ms=90, **dans(PLACE, ech, sec))
CHARPENTIERS = [('planche', .97, -.45, 0, 9000, -18, 0), ('vite', .98, .55, -4, 7000, -15, 0), ('clou', .93, .15, -6, 7000, -14, 0), ('cheville', 1.05, -.85, -8, 5000, -12, 0), ('poutre', .90, .88, -9, 4500, -11, 0), ('madrier', 1.00, -.2, -12, 3600, -10, -1),
                ('volet', .87, -.95, -14, 3200, -9, -2), ('caisse', .91, .35, -15, 2800, -8, -2), ('autre_rue', 1.00, .7, -17, 2600, -12, 0), ('planche', 1.16, -.6, -20, 2000, -6, -3), ('autre_rue', 1.13, 0., -21, 1800, -9, -2)]      # qui, allure, place, niveau, aigus, écho, part directe : du plus proche au plus lointain
def ville_qui_cloue(T, graine, ecart=.075, repos=(4.5, 10.)):
    """Place les séries de chacun sur un tour de T secondes ; rend les pistes et l'instant de chaque coup."""
    h, pris, L = random.Random(graine), [], []
    libre = lambda t: all(min((t - u) % T, (u - t) % T) >= ecart for u in pris)
    for qui, v, x, n, haut, ech, sec in CHARPENTIERS:
        t = premier = h.uniform(0, 9); S = h.sample(SERIES[qui], len(SERIES[qui])); k = 0
        while True:
            s, H = S[k % len(S)]; dure = (H[-1] - H[0]) / v; k += 1
            while t + dure < premier + T - 1.2 and (t % T < .05 or not all(libre((t + (c - H[0]) / v) % T) for c in H)): t += .011
            if t + dure >= premier + T - 1.2: break
            pris += [(t + (c - H[0]) / v) % T for c in H]; L.append(serie(s, H, t % T, round(n + h.uniform(-1.2, 1.2), 1), v, x, haut, ech, sec)); t += dure + h.uniform(*repos)
    return L, sorted(pris)
VILLE, COUPS = ville_qui_cloue(38., 1204)
famille('marteaux_partout', 'des marteaux dans toutes les rues, et jamais deux ensemble', [(38.0, VILLE, dict(canaux=2, enroule=True, sonie=-27.))], ('hammer', 'knock', 'tap', 'wood', 'thump', 'chop', 'tick'))
P_, E_, D_ = fsd('neuf', 328762), fsd('neuf', 207782), fsd('neuf', 154465)
DERNIERS = [serie(fsd('neuf', 337816), [1.35, 2.02], .22, -11, .91, -.15, 2800, -6, -3), serie(D_, [.13, .81, 1.47], .05, -7, .97, -.75, 5000, -11, 0), serie(E_, [.18, .62, 1.10, 1.60], .41, -10, 1.05, .2, 3600, -8, -2), serie(LOIN, [.44, .83, 1.25, 1.68, 2.06], .62, -14, 1., .4, 2400, -7, 0),
            serie(P_, [.20, .93], 1.07, 0, .9, .55, 5200, -7, 0), *[serie(P_, [c], a, n, .9, .55, 5200, -5, 0) for c, a, n in ((2.40, 4.05, 0), (3.12, 4.86, -.5), (3.83, 5.74, -2))]]
famille('dernier_marteau', 'les marteaux se taisent, l’un après l’autre ; le dernier donne encore trois coups', [(8.6, DERNIERS, dict(canaux=2, sortie_ms=900))], ('hammer', 'knock', 'tap', 'wood', 'thump', 'chop'))

# La table de huit heures : des couverts et des verres, et personne qui parle. Le rire, lui, est une seule prise, jouée deux fois : même place, même force.
COUVERTS, RACLES, BOLS, CRISTAL, VIN = bsd('neuf', 798366), bsd('neuf', 813448), bsd('neuf', 804990), 'brut/bsd/797577.wav', 'brut/bsd/799584.wav'
FOURCHETTES = [(COUVERTS, *z) for z in ((.55, 1.24), (2.28, 2.52), (3.73, 4.61), (6.46, 7.40), (9.46, 9.75), (11.90, 12.66), (14.02, 14.18), (15.67, 15.81), (17.61, 18.59), (19.50, 19.71), (20.53, 20.71))] + [(RACLES, *z) for z in ((7.66, 8.25), (8.66, 8.80), (9.08, 9.56), (10.66, 10.85))] + [(BOLS, *z) for z in ((.37, .62), (.90, 1.2), (4.92, 5.2))]
TABLE = dans(PLACE, -24)      # une table dehors, sous une treille, dans une rue propre
CANTINE = bsd('neuf', 807593)
def trinque(s, d, f, a, n, x): return p(s, d, f, 'deux verres qui se touchent', n, a, place=x, coupe_bas=300, souffle=6, entree_ms=1, sortie_ms=250, **TABLE)
famille('repas_de_huit_heures', 'des fourchettes, des verres, et personne qui parle', [(26.0, [
    semis('des couverts sur des assiettes', FOURCHETTES, 36, 8001, .1, 25.9, [-17, -6], vitesse=[.92, 1.08], place=[-.95, .95], coupe_haut=[4200, 11000], ecart_s=.24, coupe_bas=220, sortie_ms=70, **TABLE),
    *[p(CANTINE, d, d + 15, 'd’autres couverts, plus loin à la table', -11, a, place=x, coupe_bas=520, coupe_haut=5200, souffle=14, entree_ms=1800, sortie_ms=1800, **dans(PLACE, -16)) for d, a, x in ((.3, 0., -.6), (4.2, 12.9, .65))],
    semis('des couverts sur des assiettes', FOURCHETTES[:11], 7, 8011, 1.0, 25.0, [-4, 0], vitesse=[.96, 1.03], place=[-.4, .4], ecart_s=2.2, coupe_bas=200, sortie_ms=70, **TABLE),
    trinque(CRISTAL, .484, 2.3, 3.4, -9, -.5), trinque(VIN, 4.22, 4.53, 9.1, -12, .7), trinque(VIN, 10.88, 11.4, 9.75, -13, .55), trinque(CRISTAL, 9.16, 11.0, 15.8, -10, .35), trinque(VIN, 15.79, 16.25, 21.9, -12, -.75)],
    dict(canaux=2, enroule=True, sonie=-32.))], ('dishes', 'cutlery', 'silverware', 'glass', 'chink', 'clink', 'coin', 'jingle', 'tick'))
RIRE = bsd('neuf', 838056)
famille('meme_rire', 'un rire ; puis le même rire, exactement', [(5.6, [p(RIRE, .06, 1.86, 'un rire, une seule prise jouée deux fois', 0, a, coupe_bas=140, souffle=6, entree_ms=12, sortie_ms=60, **dans(PLACE, -20)) for a in (.05, 3.05)], dict(sortie_ms=250))], ('laughter', 'giggle', 'chuckle', 'chortle', 'snicker', 'speech', 'belly laugh'))
def fige(lot, a, n, x, v=1., fin=1.90):
    """Un couvert arrêté net à la seconde « fin », comme tous les autres."""
    s, d, f = lot; return p(s, d, round(min(f, d + (fin - a) * v), 3), 'des couverts qui s’arrêtent', n, a, vitesse=v, place=x, coupe_bas=220, entree_ms=2, sortie_ms=28, **TABLE)
famille('fourchettes_arretent', 'toutes les fourchettes s’arrêtent à la fois', [(5.0, [
    *[fige(FOURCHETTES[k], a, n, x, v) for k, a, n, x, v in ((0, .05, -2, -.3, 1.), (11, .12, -8, .8, .97), (4, .46, -6, -.85, 1.03), (2, .62, -1, .25, 1.), (13, .86, -9, .6, 1.05), (9, .98, -7, -.6, .96), (8, 1.10, 0, -.1, 1.02), (3, 1.22, -4, .5, .98), (11, 1.36, -7, -.9, 1.06), (5, 1.45, -3, .9, 1.), (13, 1.55, -8, -.4, .94), (0, 1.58, -2, .1, 1.04))],
    p(CANTINE, 9.0, 10.9, 'd’autres couverts, plus loin à la table', -10, 0, place=-.5, coupe_bas=520, coupe_haut=5200, souffle=14, entree_ms=5, sortie_ms=28, **dans(PLACE, -16)), trinque(CRISTAL, 12.234, 14.44, 1.34, -11, .45)], dict(canaux=2, sortie_ms=900, sonie=-26.))], ('dishes', 'cutlery', 'silverware', 'glass', 'chink', 'clink', 'coin', 'jingle'))

# Le Greffe : une plume tout au fond d'une salle longue comme une rue, qui ne s'arrête pour personne ; puis la lampe ; puis la même plume, plus lente, tout près.
TRAITS, t_ = [(10.33, 13.67), (14.03, 15.91), (16.23, 18.70), (1.52, 4.60), (4.62, 7.81), (22.16, 25.32), (26.93, 29.25)], .1
FOND = []
for k, (d, f) in enumerate(TRAITS): FOND.append(grattement(d, f, round(t_, 3), (0, -2, -1, -1, 0, -1, -3)[k], coupe_haut=6000, **dans(EGLISE, -12))); t_ += f - d + (.16, .34, .18, .05, .42, .22, .30)[k]
famille('plume_au_loin', 'tout au fond, une plume qui gratte et ne s’arrête pour personne', [(round(t_, 2), FOND, dict(canaux=2, enroule=True, sonie=-40.))], ('writing', 'scratch', 'rub', 'scrape', 'pencil', 'brush', 'noise', 'rustle'))
famille('plume_posee', 'la plume finit son trait, et se pose', [(2.6, [grattement(8.37, 9.82, .03, 0, **dans(EGLISE, -20)), *[p(*TAPS[1], 'une plume que l’on pose sur du bois', n, a, vitesse=1.9, coupe_bas=500, coupe_haut=5200, souffle=8, entree_ms=1, sortie_ms=60, **dans(EGLISE, -20)) for n, a in ((-12, 1.74), (-19, 1.83))]], dict(sortie_ms=500))], ('writing', 'scratch', 'rub', 'scrape', 'pencil', 'tap', 'tick'), depart_ms=300)
MECHE = dict(vitesse=.8, coupe_bas=90, coupe_haut=3500, souffle=6, entree_ms=900, sortie_ms=900)      # la flamme de la bougie à mèche de bois, ralentie : une flamme de lampe est plus lente
famille('lampe_seule', 'plus rien ne gratte : on entend une lampe', [(18.4, [p(BOUGIE, .05, 8.35, 'une vraie flamme de bougie', 0, .0, **MECHE), p(BOUGIE, .05, 8.35, 'une vraie flamme de bougie', -1.5, 9.35, **{**MECHE, 'vitesse': .83})], dict(enroule=True, sonie=-44.))], ('fire', 'crackle', 'noise', 'hiss', 'tick', 'crackling'))
famille('plume_repart', 'la plume repart, plus lentement, et s’arrête pour réfléchir', [(12.0, [*[p('brut/fsd50k/112579.wav', d, f, 'une feuille que l’on retourne, une autre que l’on prend', n, a, coupe_bas=160, coupe_haut=6000, souffle=8, entree_ms=15, sortie_ms=200, **dans(EGLISE, -21)) for d, f, a, n in ((9.50, 10.78, .05, -6), (3.45, 4.02, 1.55, -9))],
    *[grattement(d, f, a, n, vitesse=v, **dans(EGLISE, -20)) for d, f, a, n, v in ((10.33, 11.95, 2.90, 0, .80), (22.16, 23.55, 5.55, -1, .76), (16.23, 17.05, 7.75, -2, .78), (1.52, 3.10, 9.35, 0, .74))]], dict(sortie_ms=500))], ('writing', 'scratch', 'rub', 'scrape', 'pencil', 'tap', 'brush'), depart_ms=400)

# Une fonderie dans un corps. D'abord une respiration trop rapide, derrière les murs : la matière de Cindre, mais courte, et une fois sur cinq elle accroche.
def halete(a, T, sens, seg, isl, n=0.):
    d, f = seg; c = sens(T)
    return [p(HOMME_C, d, f, 'une poitrine humaine, ralentie', n, a, vitesse=round((f - d) / T, 4), coupe_bas=55, coupe_haut=640, pente_haut=2, entree_ms=40, sortie_ms=80, courbe=c, **dans(EGLISE, -13)),
            p(ISLAY, isl, round(isl + T, 3), 'un trou de rocher qui souffle', n - 2, a, coupe_bas=35, coupe_haut=320, pente_haut=3, entree_ms=20, sortie_ms=60, courbe=c, **dans(EGLISE, -13)),
            p(ROYAN, isl % 40 + 12, round(isl % 40 + 12 + T * .6, 3), 'un rocher qui siffle', n - 13, a, vitesse=.6, coupe_bas=450, coupe_haut=1100, pente_haut=2, entree_ms=40, sortie_ms=80, courbe=c, **dans(EGLISE, -12))]
HATE, t_ = [], .05
for k, (i, e, n) in enumerate(((.98, 1.24, 0), (.92, 1.18, -1), (1.06, 1.30, 0), (.90, 1.16, -2), (1.00, 1.34, -.5))):
    HATE += halete(round(t_, 3), i, accroche if k == 2 else inspire, [(2.80, 3.40), (5.45, 6.05), (8.30, 8.92), (2.95, 3.50), (5.60, 6.22)][k], (65., 73.6, 92.4, 74.9, 66.2)[k], n - 2); t_ += i + .03
    HATE += halete(round(t_, 3), e, expire, [(3.66, 4.40), (6.36, 7.10), (1.10, 1.85), (3.70, 4.42), (6.40, 7.20)][k], (30.4, 103.4, 203.4, 31.0, 104.)[k], n); t_ += e + .07
famille('respiration_trop_rapide', 'aucune machine : une respiration trop rapide, derrière les murs', [(round(t_, 2), HATE, dict(canaux=2, enroule=True, sonie=-28.))], ('breath', 'wind', 'ocean', 'gasp', 'pant', 'waves', 'noise', 'rumble'))

# La pluie arrive jusqu'en bas pour la première fois depuis vingt ans : une goutte, une autre, puis l'averse. C'est de la vraie neige fondue qui tombe sur de la vraie tôle rouillée.
AVERSE = fsd('neuf', 121359)
GOUTTES = [(AVERSE, *z) for z in ((.80, .95), (1.01, 1.17), (1.55, 1.75), (2.28, 2.50), (4.06, 4.30), (5.28, 5.48), (6.03, 6.28), (8.35, 8.52), (9.08, 9.34), (10.10, 10.40), (11.27, 11.55), (11.97, 12.25), (13.42, 13.68), (14.16, 14.40), (16.37, 16.60))]
def goutte(k, a, n, x, v): return p(*GOUTTES[k], 'une goutte sur de la tôle', n, a, place=x, vitesse=v, coupe_bas=170, souffle=12, entree_ms=2, sortie_ms=130, **dans(EGLISE, -20))
famille('pluie_sur_fonte', 'une goutte sur de la fonte tiède, une autre, puis l’averse', [(11.5, [*[goutte(*g) for g in ((4, .01, 0, -.1, .86), (2, 1.32, -2, .45, .95), (11, 2.10, -1, -.5, .9), (0, 2.22, -7, -.3, 1.05), (7, 2.78, -3, .15, 1.), (9, 3.25, -1, .7, .92), (5, 3.41, -6, .2, 1.1), (12, 3.95, -2, .05, .9))],
    p(AVERSE, .1, 9.3, 'la pluie sur de la tôle', -2, 2.4, coupe_bas=170, place=-.35, entree_ms=2600, sortie_ms=1200, **dans(EGLISE, -16)), p(AVERSE, 7.5, 13.4, 'la pluie sur de la tôle', -4, 3.1, vitesse=.92, coupe_bas=170, place=.5, entree_ms=3200, sortie_ms=1200, **dans(EGLISE, -14))], dict(canaux=2, sortie_ms=1600, sonie=-30.))], ('rain', 'drip', 'water', 'tick', 'tap', 'raindrop', 'metal', 'wood'))
famille('pluie_sur_fonte_boucle', 'la pluie, sur la fonte tiède', [(15.0, [p(AVERSE, .1, 16.5, 'la pluie sur de la tôle', 0, 0, coupe_bas=170, place=-.35, entree_ms=5, sortie_ms=5, **dans(EGLISE, -15)), p(AVERSE, .6, 16.7, 'la pluie sur de la tôle', -3, 0, vitesse=.976, coupe_bas=170, place=.5, entree_ms=5, sortie_ms=5, **dans(EGLISE, -13))], dict(canaux=2, fondu=1.4, sonie=-32.))], ('rain', 'drip', 'water', 'tick', 'tap', 'raindrop', 'metal'))

# Les foyers s'éteignent : à chaque volet qui retombe, le feu baisse d'une marche ; après le dernier, il ne reste que la fosse.
POELE, AUTRE_POELE, BOITE, TOLE = bsd('neuf', 801840), bsd('neuf', 801779), bsd('neuf', 811339), bsd('tole', 806647)
VOLETS = [(.60, -.8, 0), (1.05, .5, -2), (1.62, -.3, -1), (2.35, .85, -3), (3.25, .1, 0), (4.40, -.6, -2), (5.90, .6, -3), (7.95, -.15, -1), (10.90, .35, -2)]      # l'instant où le volet touche, sa place sur le mur, sa force
PORTES = [(POELE, 8.58, 9.1, .30), (POELE, .20, .72, .24), (AUTRE_POELE, 7.66, 8.0, .14), (POELE, 8.58, 9.1, .30), (AUTRE_POELE, 13.15, 13.62, .18), (POELE, .20, .72, .24), (AUTRE_POELE, 7.66, 8.0, .14), (POELE, 8.58, 9.1, .30), (POELE, .20, .72, .24)]      # la charnière parle, puis le fer touche, tant de secondes après
def volet(k, a, x, n):
    v = (1., .9, 1.08, .92, .96, 1.04, .9, 1.06, .86)[k]; s, d, f, avant = PORTES[k]; r = dict(place=x, coupe_bas=90, **dans(EGLISE, -14))
    return [p(s, d, f, 'la porte d’un vrai poêle', n, round(a - avant / v, 3), vitesse=v, coupe_haut=9000, entree_ms=5, sortie_ms=160, **r), p(BOITE, 4.785, 5.25, 'le battant d’une vraie boîte aux lettres', n - 7, a, vitesse=round(.9 * v, 3), coupe_haut=7000, entree_ms=1, sortie_ms=200, **r), p(TOLE, 7.92, 8.68, 'de la tôle', n - 10, a, vitesse=round(1.5 * v, 3), coupe_haut=3000, entree_ms=1, sortie_ms=200, **r)]
MARCHES = [[0, 0]] + [q for k, (a, _, _) in enumerate(VOLETS) for q in ([a, -2.6 * k], [a + .14, -2.6 * (k + 1)])] + [[11.3, -60]]
famille('volets_retombent', 'les petits volets des foyers retombent, un par un, de plus en plus espacés, et le feu baisse à chaque fois', [(14.0, [*[q for k, (a, x, n) in enumerate(VOLETS) for q in volet(k, a, x, n)],
    *[p('brut/forge/58_forge_1-coal-burning_8bar.wav', d, d + 11.4, 'un vrai feu de forge', -13, 0, place=x, coupe_bas=45, coupe_haut=1400, pente_haut=2, entree_ms=400, sortie_ms=300, courbe=MARCHES, **dans(EGLISE, -14)) for d, x in ((.5, -.6), (12.2, .6))]], dict(canaux=2, sortie_ms=1800))], ('door', 'slam', 'metal', 'clang', 'thump', 'bang', 'knock', 'fire', 'clatter'))

noms = [l['nom'] for l in L]; assert len(set(noms)) == len(noms), 'nom en double'
for nom, contenu in (('histoire', L), ('regles_histoire', R)): (RECETTES / f'{nom}.json').write_text(json.dumps(contenu, ensure_ascii=False, indent=1), encoding='utf-8')
print(len(L), 'sons,', len(R), 'familles')
