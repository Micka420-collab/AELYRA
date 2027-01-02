"""Lance plusieurs recherches archive.org en parallèle, licences qui permettent la vente seulement.

Usage : python3 -I ia_filet.py <sortie.json> <requete>...
Garde CC0, domaine public, CC BY 3.0 et 4.0. Écarte NC, ND, SA et l'absence de licence.
"""
import concurrent.futures as cf, json, pathlib, re, subprocess, sys, urllib.parse

OK = {'publicdomain/zero/1.0': 'CC0', 'publicdomain/mark/1.0': 'PDM', 'licenses/by/4.0': 'BY4', 'licenses/by/3.0': 'BY3'}

def cherche(q, n=60):
    p = [('q', f'({q}) AND mediatype:audio AND licenseurl:*'), ('rows', str(n)), ('output', 'json')] + [('fl[]', c) for c in ('identifier', 'title', 'creator', 'licenseurl', 'description', 'downloads', 'collection')]
    r = subprocess.run(['curl', '-sS', '-m', '50', '--retry', '2', '-A', 'curl', 'https://archive.org/advancedsearch.php?' + urllib.parse.urlencode(p)], capture_output=True, text=True)
    try: d = json.loads(r.stdout)['response']
    except Exception: return q, -1, []
    L = []
    for x in d['docs']:
        u = re.sub(r'^https?://(www\.)?creativecommons\.org/', '', x.get('licenseurl', '')).rstrip('/')
        if u not in OK: continue
        t = x.get('description') or ''; t = ' '.join(t) if isinstance(t, list) else t; t = ' '.join(re.sub('<[^>]+>', ' ', t).split()); c = x.get('creator') or ''; c = c if isinstance(c, str) else ', '.join(c)
        L.append(dict(id=x['identifier'], titre=str(x.get('title')), auteur=c.split('@')[0], lic=OK[u], desc=t, vus=x.get('downloads', 0), aporee='radio-aporee-maps' in (x.get('collection') or []) or x['identifier'].startswith('aporee')))
    return q, d['numFound'], L

if __name__ == '__main__':
    tout = {}
    with cf.ThreadPoolExecutor(6) as ex:
        for q, n, L in ex.map(cherche, sys.argv[2:]):
            print(f'\n## {q}  ({n} trouvés, {len(L)} libres)')
            for x in L:
                neuf = x['id'] not in tout; tout.setdefault(x['id'], x | {'requetes': []})['requetes'].append(q)
                if neuf: print(f"  {x['id'][:44]} | {x['lic']} | {x['titre'][:88]} | {x['auteur'][:22]} | {x['desc'][:150]}")
    pathlib.Path(sys.argv[1]).write_text(json.dumps(list(tout.values()), ensure_ascii=False, indent=1), encoding='utf-8')
