"""Cherche des enregistrements libres sur archive.org (API publique advancedsearch).

Usage : python3 -I ia_cherche.py "<requete>" [lignes]
La requete est ajoutee au filtre de licence CC0 / domaine public.
"""
import json, subprocess, sys, urllib.parse

LIBRE = '(licenseurl:*publicdomain* OR licenseurl:*zero*)'

def cherche(requete, lignes=60, filtre=LIBRE):
    params = [('q', f'({requete}) AND {filtre} AND mediatype:audio'),
              ('rows', str(lignes)), ('output', 'json'), ('sort[]', 'downloads desc')]
    for champ in ('identifier', 'title', 'creator', 'licenseurl', 'description', 'subject', 'downloads'):
        params.append(('fl[]', champ))
    url = 'https://archive.org/advancedsearch.php?' + urllib.parse.urlencode(params)
    brut = subprocess.run(['curl', '-sS', '-m', '90', '--retry', '2', url], capture_output=True, text=True, check=True).stdout
    return json.loads(brut)['response']

if __name__ == '__main__':
    lignes = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    r = cherche(sys.argv[1], lignes)
    print('trouves :', r['numFound'])
    for d in r['docs']:
        desc = d.get('description') or ''
        if isinstance(desc, list):
            desc = ' '.join(desc)
        desc = ' '.join(desc.split())
        lic = d.get('licenseurl', '').replace('http://creativecommons.org/', '')
        print(f"* {d['identifier']} | {d.get('title')} | {d.get('creator')} | {lic} | {d.get('downloads')}")
        print('    ', desc[:330])
