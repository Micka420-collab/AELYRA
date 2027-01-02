"""Remet une famille coupée par plusieurs outils à la même sonie, crête vraie à -1 dBTP au plus, puis réunit les catalogues.

Usage : python -I meme_niveau.py <dossier> <catalogue réuni> <catalogue>...
"""
import collections, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import soundfile as sf
import sonie
D, S = map(pathlib.Path, sys.argv[1:3]); T = [x for f in sys.argv[3:] for x in json.load(open(f, encoding='utf-8'))]; F = collections.defaultdict(list)
for x in T: F[x['famille']].append(x)
for f, G in F.items():
    cible = min(x['sonie_100ms'] + (-1.0 - x['crete_dbtp']) for x in G)
    for x in G:
        g = cible - x['sonie_100ms']
        if abs(g) < .02: continue
        y, sr = sf.read(str(D / x['nom']), dtype='float64', always_2d=True); y = y * 10 ** (g / 20); sf.write(str(D / x['nom']), y, sr, subtype='PCM_24')
        x['gain_db'] = round(x['gain_db'] + g, 2); x['sonie_100ms'] = round(sonie.courte(y), 2); x['crete_dbtp'] = round(sonie.crete_vraie(y), 2)
S.write_text(json.dumps(T, ensure_ascii=False, indent=1), encoding='utf-8'); print(len(T), 'sons,', {f: (round(G[0]['sonie_100ms'], 1), max(x['crete_dbtp'] for x in G)) for f, G in F.items()})
