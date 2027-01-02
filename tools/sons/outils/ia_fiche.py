"""Affiche les fichiers audio, la licence et la description d'objets archive.org.

Usage : python3 -I ia_fiche.py <dossier_cache> <identifiant>...
"""
import concurrent.futures as cf, json, pathlib, subprocess, sys

def meta(identifiant, cache):
    f = cache / f'{identifiant}.json'
    if not f.exists():
        r = subprocess.run(['curl', '-sS', '-m', '60', '--retry', '3', '--retry-delay', '2', '-o', str(f),
                            f'https://archive.org/metadata/{identifiant}'], capture_output=True, text=True)
        if r.returncode:
            return identifiant, None
    return identifiant, json.loads(f.read_text(encoding='utf-8'))

if __name__ == '__main__':
    cache = pathlib.Path(sys.argv[1]); cache.mkdir(parents=True, exist_ok=True)
    with cf.ThreadPoolExecutor(4) as ex:
        for ident, d in ex.map(lambda i: meta(i, cache), sys.argv[2:]):
            if not d or 'metadata' not in d:
                print('!!', ident, 'illisible'); continue
            m = d['metadata']
            desc = m.get('description') or ''
            desc = ' '.join((' '.join(desc) if isinstance(desc, list) else desc).split())
            print(f"* {ident} | {m.get('title')} | {m.get('creator')} | {m.get('licenseurl')} | {m.get('date')}")
            print('   ', desc[:260])
            for x in d.get('files', []):
                if x['name'].lower().endswith(('.wav', '.flac', '.mp3', '.ogg', '.aif', '.aiff')):
                    print(f"    - {x['name'][:80]} | {x.get('format')} | {x.get('source')} | {int(x.get('size', 0))/1e6:.1f} Mo | {x.get('length')} s")
