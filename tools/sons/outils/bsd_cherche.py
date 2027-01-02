"""Cherche dans les deux recueils « Broad Sound Dataset » (Zenodo 19187100 et 19868804, sons de Freesound, licence par son).

Usage : python3 -I bsd_cherche.py <regex titre+tags> [regex à exclure] [--desc] [--titre] [--n=30]
N'affiche que les sons dont la licence permet la vente (CC0, CC BY 3.0 ou 4.0), écarte les sons pour adultes,
et signale ceux qui se disent faits par une IA.
"""
import csv, io, pathlib, re, sys, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import RESEAU
csv.field_size_limit(10 ** 9); D = str(RESEAU / 'bsd') + '/'; Z = {'bsd35': ('bsd35.zip', 'metadata/BSD35k-CS_metadata.csv'), 'bsd10': ('bsd10.zip', 'metadata/BSD10k_metadata.csv')}
OK = ('publicdomain/zero/1.0', 'licenses/by/3.0', 'licenses/by/4.0'); IA = re.compile(r'\b(ai[- ]generated|artificial intelligence|suno|elevenlabs|eleven labs|stable audio|generated (?:by|with|using)|text[- ]to[- ](?:sound|audio|sfx)|synthetic voice|tts|udio)\b', re.I)
ADULTE = re.compile(r'\b(porn|nsfw|sex\w*|masturbat\w*|orgasm\w*|vagina\w*|pussy|penis|erotic\w*|moan\w*)\b', re.I)   # jamais dans un jeu ouvert aux plus jeunes
def tout():
    for r, (z, n) in Z.items():
        for x in csv.DictReader(io.TextIOWrapper(zipfile.ZipFile(D + z).open(n), encoding='utf-8')):
            if any(k in x['license'] for k in OK) and not ADULTE.search(x['title'] + ' ' + x['tags'] + ' ' + x['description']): x['recueil'] = r; yield x
if __name__ == '__main__':
    a = [s for s in sys.argv[1:] if not s.startswith('--')]; m = re.compile(a[0], re.I); sauf = re.compile(a[1], re.I) if len(a) > 1 else None; desc = '--desc' in sys.argv; titre = '--titre' in sys.argv; n = next((int(s[4:]) for s in sys.argv if s.startswith('--n=')), 30); v = set(); k = 0
    for x in tout():
        t = x['title'] if titre else x['title'] + ' ' + x['tags'] + (' ' + x['description'] if desc else '')
        if x['sound_id'] in v or not m.search(t) or (sauf and sauf.search(t)): continue
        v.add(x['sound_id']); k += 1
        if k <= n: print(x['recueil'], x['sound_id'], 'CC0' if 'zero' in x['license'] else 'BY', x['class'], '|', x['uploader'][:18], '|', x['title'][:64], '|', re.sub(r'\s+', ' ', x['description'])[:170], '| IA ?' if IA.search(x['title'] + x['tags'] + x['description']) else '')
    print(f'{k} trouvés')
