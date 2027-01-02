"""Prend des sons choisis dans les recueils BSD35k-CS et BSD10k (Zenodo), un par un, licence lue son par son.

Usage : python3 -I prendre_bsd.py <dossier> <identifiant>...
Le sommaire de l'archive est lu une fois puis gardé. Chaque son est contrôlé par la somme CRC-32 de l'archive.
Refuse toute licence autre que CC0, CC BY 3.0 ou CC BY 4.0, et tout son que son auteur dit fait par une IA.
"""
import csv, hashlib, io, json, pathlib, re, sys, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import RESEAU
import zip_distant as zd
from prendre_zip import extraire
from bsd_cherche import ADULTE, IA
csv.field_size_limit(10 ** 9); C = RESEAU / 'bsd'
R = {'bsd35': ('https://zenodo.org/api/records/19187100/files/audio.zip/content', 35091942026, 'bsd35.zip', 'metadata/BSD35k-CS_metadata.csv', 'BSD35k-CS, DOI 10.5281/zenodo.19187100'),
     'bsd10': ('https://zenodo.org/api/records/19868804/files/audio.zip/content', 8576285410, 'bsd10.zip', 'metadata/BSD10k_metadata.csv', 'BSD10k, DOI 10.5281/zenodo.19868804')}
OK = ('publicdomain/zero/1.0', 'licenses/by/3.0', 'licenses/by/4.0')

def sommaire(r):
    p = C / f'dir-{r}.json'
    if not p.exists(): p.write_text(json.dumps(zd.ZipDistant([R[r][0]], [R[r][1]]).entrees))
    return {k: tuple(v) for k, v in json.loads(p.read_text()).items()}

def main():
    d = pathlib.Path(sys.argv[1]); d.mkdir(parents=True, exist_ok=True); reste = set(sys.argv[2:])
    for r in R:
        if not reste: break
        M = {x['sound_id']: x for x in csv.DictReader(io.TextIOWrapper(zipfile.ZipFile(C / R[r][2]).open(R[r][3]), encoding='utf-8')) if x['sound_id'] in reste}
        if not M: continue
        E = sommaire(r); par = {re.sub(r'\D.*', '', pathlib.PurePosixPath(n).name): n for n in E if not n.endswith('/') and '__MACOSX' not in n}
        for i, x in M.items():
            if not any(k in x['license'] for k in OK): print('licence refusée', i, x['license']); reste.discard(i); continue
            if IA.search(x['title'] + ' ' + x['tags'] + ' ' + x['description']): print('se dit fait par une IA, refusé', i, x['title']); reste.discard(i); continue
            if ADULTE.search(x['title'] + ' ' + x['tags'] + ' ' + x['description']): print('son pour adultes, refusé', i); reste.discard(i); continue
            n = par.get(i)
            if not n: print('absent de l’archive', i, r); continue
            c = d / f"{i}{pathlib.PurePosixPath(n).suffix.lower()}"
            if not c.exists():
                e = E[n]; b = zd.tranche(R[r][0], e[1], min(30 + len(n.encode()) + 400 + e[2], R[r][1] - e[1])); o = extraire(b, 0, n, e); c.write_bytes(o)
            o = c.read_bytes(); u = x['license'].replace('http://', 'https://')
            (d / f'{i}.json').write_text(json.dumps(dict(id=i, titre=x['title'], auteur=x['uploader'], licence_url=u, page=f'https://freesound.org/s/{i}/', archive=R[r][4], fichier_source=n, classe=x['class'], description=re.sub(r'\s+', ' ', x['description'])[:1500], etiquettes=x['tags'], local=str(c), octets=len(o), sha256=hashlib.sha256(o).hexdigest()), ensure_ascii=False, indent=1), encoding='utf-8')
            print(i, r, len(o), 'CC0' if 'zero' in u else 'BY', x['uploader'], '|', x['title'][:70], flush=True); reste.discard(i)
    if reste: print('introuvables', sorted(reste))
if __name__ == '__main__': main()
