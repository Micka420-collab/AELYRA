"""Prend, un par un, des extraits publics du programme SanctSound (NOAA et US Navy) et vérifie l'empreinte MD5 donnée par le serveur.

Usage : python -I prendre_noaa.py <liste.json du serveur> <sortie> <manifeste.json> <motif>...
"""
import base64, hashlib, json, pathlib, re, sys, time, urllib.parse, urllib.request

BASE = 'https://storage.googleapis.com/noaa-passive-bioacoustic/'

def prendre(liste, sortie, manifeste, motifs):
    objets = json.loads(pathlib.Path(liste).read_text()); sortie = pathlib.Path(sortie); sortie.mkdir(parents=True, exist_ok=True)
    man = pathlib.Path(manifeste); deja = {f['fichier']: f for f in json.loads(man.read_text())} if man.exists() else {}
    for o in objets:
        nom = o['name'].split('/')[-1]
        if nom.endswith('.json') or not any(re.search(m, nom) for m in motifs): continue
        if not re.fullmatch(r'[\w.+-]+\.wav', nom): print('nom refusé', nom); continue
        p = sortie / nom; url = BASE + urllib.parse.quote(o['name']); attendu = base64.b64decode(o['md5Hash']).hex()
        if not p.exists() or hashlib.md5(p.read_bytes()).hexdigest() != attendu:
            if int(o['size']) > 200e6: print('trop gros', nom); continue
            b = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'curl'}), timeout=120).read()
            if hashlib.md5(b).hexdigest() != attendu: print('empreinte fausse', nom); continue
            p.write_bytes(b); time.sleep(.2)
        deja[nom] = {'fichier': nom, 'chemin': str(p), 'url': url, 'octets': p.stat().st_size, 'md5_serveur': attendu, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'source': 'SanctSound (NOAA, US Navy)'}
        print('ok', o['size'], nom)
    man.write_text(json.dumps(list(deja.values()), ensure_ascii=False, indent=1))

if __name__ == '__main__': prendre(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
