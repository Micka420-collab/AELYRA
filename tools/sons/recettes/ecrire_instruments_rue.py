"""Écrit recettes/lot-instruments-rue.json : les vrais instruments de la fête du quai, tirés de la bibliothèque VCSL (CC0).

Usage : python -I ecrire_instruments_rue.py <clone de sgossner/vcsl>
Chaque prise est mesurée : hauteur par YIN pour les notes tenues, grave dominant pour les peaux, niveau, durée utile.
Rien n'est coupé ni modifié : le lot contient les fichiers d'origine.
"""
import json, pathlib, re, subprocess, sys, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'outils'))
import numpy as np, soundfile as sf
import sonie
from chemins import RECETTES
from hauteur_voix import nom, yin

V = pathlib.Path(sys.argv[1]); CC0 = 'https://creativecommons.org/publicdomain/zero/1.0/'
C = subprocess.run(['git', '-C', str(V), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
FORCES = {'v1': 'douce', 'v2': 'moyenne', 'v3': 'forte', 'vl1': 'douce', 'vl2': 'forte'}
SEULES = {'vl1': 'douce', 'vl2': 'moyenne', 'vl3': 'forte', 'vl4': 'très forte'}     # mains d'une seule personne : quatre forces
FRAPPES = {'HDrumL_Hit_': 'grand tambour, frappe ouverte', 'HDrumL_HitMuted': 'grand tambour, frappe étouffée', 'HDrumL_Hand': 'grand tambour, à la main', 'HDrumS_Hit_': 'petit tambour, frappe ouverte', 'HDrumS_HitMuted': 'petit tambour, frappe étouffée', 'HDrumS_Hand': 'petit tambour, à la main',
           'Darbuka_1': 'coup grave au centre (doum)', 'Darbuka_2': 'coup clair au bord (tek)', 'Darbuka_3': 'frappe courte et sèche', 'Darbuka_4': 'frappe courte, un peu plus ronde', 'Darbuka_5': 'frappe légère', 'SoloClap': 'une personne', 'Clap_': 'un groupe', '_Roll': 'roulement', '_Shake': 'secoué', '_shake': 'secoués', '_Hit': 'frappé', '_hit': 'frappés'}
PEAU, IDIO, FLUTE = 'Membranophones/Struck Membranophones', 'Idiophones/Struck Idiophones', 'Aerophones/Edge-blown Aerophones'
# dossier, filtre, préfixe du fichier rangé, instrument, genre de mesure
G = [(f'{PEAU}/Frame Drum', '', 'tambour_cadre', 'tambour sur cadre', 'peau'), (f'{PEAU}/Darbuka', '', 'darbouka', 'darbouka', 'peau'),
     (f'{IDIO}/Claps', '', 'mains', 'mains qui claquent', 'coup'), (f'{IDIO}/Tambourine 1', '', 'tambourin1', 'tambourin à cymbalettes, premier modèle', 'coup'),
     (f'{IDIO}/Tambourine 2', '', 'tambourin2', 'tambourin à cymbalettes, second modèle', 'coup'), (f'{IDIO}/Finger Cymbals', '', 'cymbalettes', 'petites cymbales de doigts', 'coup'),
     (f'{IDIO}/Sleigh Bells', '', 'grelots', 'grelots', 'coup'), (f'{FLUTE}/Baroque Alto Recorder/Sustain', '', 'flute_alto', 'flûte à bec baroque alto', 'note'),
     (f'{FLUTE}/Baroque Tenor Recorder/Sustain', '', 'flute_tenor', 'flûte à bec baroque ténor', 'note'), (f'{FLUTE}/Baroque Soprano Recorder/Sustain', '', 'flute_soprano', 'flûte à bec baroque soprano', 'note'),
     ('Chordophones/Zithers/Psaltery, Bowed and Plucked/LongBow', '', 'psalterion_archet', 'psaltérion à archet', 'note')]

def mesurer(p, genre):
    x, sr = sf.read(str(p), always_2d=True, dtype='float64'); m = x.mean(axis=1); c = np.abs(x).max(); h = sr // 100
    e = np.array([np.abs(m[k:k + h]).max() for k in range(0, len(m) - h, h)]); d = int(np.flatnonzero(e > e.max() * 10 ** (-20 / 20))[0]); u = np.flatnonzero(e > e.max() * 10 ** (-40 / 20))
    r = {'duree_s': round(len(m) / sr, 2), 'frequence_hz': sr, 'canaux': x.shape[1], 'crete_dbfs': round(float(20 * np.log10(c)), 1), 'attaque_s': round(d * .01, 2), 'utile_s': round((u[-1] - d) * .01, 2)}
    if genre == 'note':
        k = e > e.max() * 10 ** (-12 / 20); i = np.flatnonzero(k); a, b = int((i[0] * .01 + .15) * sr), int(i[-1] * .01 * sr); Y = yin(m[a:max(b, a + sr // 2)], sr, bas=100, haut=2400, fen=.03)[:, 1]; Y = Y[~np.isnan(Y)]
        hz = float(np.median(Y)); n, cents = nom(hz); dev = 1200 * np.log2(Y / hz)
        r |= {'hz': round(hz, 1), 'note': n, 'cents': round(cents), 'tenue_s': round((b - a) / sr, 2), 'ecart_type_cents': round(float(np.std(dev[np.abs(dev) < 100])), 1)}
    elif genre == 'peau':
        a = int((d * .01 + .03) * sr); y = m[a:a + int(.35 * sr)]; P = np.abs(np.fft.rfft(y * np.hanning(len(y)), 1 << 18)); f = np.fft.rfftfreq(1 << 18, 1 / sr); k = (f > 45) & (f < 1500); r['hz'] = round(float(f[k][P[k].argmax()]), 1)
    return r

F = []
for d, filtre, prefixe, instrument, genre in G:
    for p in sorted((V / d).glob('*.wav')):
        r = mesurer(p, genre); N = SEULES if p.stem.startswith('SoloClap') else FORCES; force = next((N[k] for k in re.findall(r'(?<![A-Za-z])(vl?\d)(?!\d)', p.stem) if k in N), None); tete = re.sub(r'[^A-Za-z0-9]+', '_', p.stem.replace('#', 'd')).strip('_')
        F.append(dict(local=str(p), fichier=f'{prefixe}/{tete}.wav', titre=f'{instrument} : {p.stem}', auteur='Versilian Studios et contributeurs', licence='CC0-1.0', licence_url=CC0, page=f'https://github.com/sgossner/VCSL/tree/{C}', url=f'https://github.com/sgossner/VCSL/blob/{C}/{urllib.parse.quote(p.relative_to(V).as_posix())}',
                      instrument=instrument, frappe=next((v for k, v in FRAPPES.items() if k in p.stem), None) if genre != 'note' else None, force=force, **r))
T = f"""VCSL, Versilian Community Sample Library
https://github.com/sgossner/VCSL, version {C}

Licence : CC0 1.0 (fichier LICENSE du dépôt, lu le 2027-01-02).
Texte des auteurs, page d'accueil du dépôt :
"Essentially it's Public Domain- you can do whatever you want with these sounds (even make commercial software), no royalties, no credit, no special terms."

Aucun crédit n'est exigé ; nous citons quand même Versilian Studios.
"""
NOTES = ["Enregistrements d'origine, entiers et sans traitement, 16 ou 24 bits, 44,1 ou 48 kHz selon la prise.",
         "« note » et « hz » sont mesurés (la4 = 440 Hz). Les noms des fichiers de flûte et de psaltérion disent une octave trop bas : AltRecorder_Sus_C4 sonne do5.",
         "Flûtes à bec : aucune ne s'écarte de plus de 2 centièmes de demi-ton de sa note, et l'écart type reste sous 6 : il n'y a pas de vibrato. Ténor de do4 à do6, alto de fa4 à mi6, soprano de do5 à do7.",
         "Tambours sur cadre : deux forces et deux prises par frappe. Les deux prises à la main (HDrumL_Hand, HDrumS_Hand) sont enregistrées très bas, sous -55 dBFS en 16 bits : leur souffle monte avec elles.",
         "Psaltérion à archet : il remplace une vièle dans l'aigu seulement, de la#4 à fa#6 ; un coup d'archet tient deux à trois secondes, puis la corde résonne.",
         "Mesurés, pas encore écoutés par une personne."]
json.dump(dict(lot='instruments-de-rue', titre='Instruments de rue pour la fête du quai', pour='Créer la musique et les ambiances', licence_texte=T, notes=NOTES, fiches=F), open(RECETTES / 'lot-instruments-rue.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for f in F: print(f"{f['fichier'][:52]:52} {f['duree_s']:5.1f} s utile {f['utile_s']:5.2f} crête {f['crete_dbfs']:6.1f} " + (f"{f.get('hz', 0):7.1f} Hz " if 'hz' in f else '') + (f"{f['note']:>5} {f['cents']:+4d} tenue {f['tenue_s']:.1f} s ± {f['ecart_type_cents']}" if 'note' in f else str(f['force'] or '')))
