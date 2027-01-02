"""Prend une liste de fichiers de theremin.music.uiowa.edu, un par un, avec reprise et contrôle de taille.

Usage : python prendre_iowa.py <liste.json> <sortie> <manifeste.json>
liste.json : [{"url_relative": "...", "famille": "..."}]. Un fichier déjà reçu à la bonne taille n'est pas repris.
"""
import hashlib, json, pathlib, subprocess, sys, time, urllib.parse
BASE = 'https://theremin.music.uiowa.edu/'
def taille(u):
    r = subprocess.run(['curl', '-sSIL', '--max-time', '25', '-A', 'curl', u], capture_output=True, text=True)
    t = [l.split(':')[1].strip() for l in r.stdout.splitlines() if l.lower().startswith('content-length')]
    c = [l.split()[1] for l in r.stdout.splitlines() if l.startswith('HTTP/')]
    return (c[-1] if c else '0'), int(t[-1]) if t else 0
liste, sortie, manif = json.load(open(sys.argv[1])), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
sortie.mkdir(parents=True, exist_ok=True); M = json.load(open(manif)) if manif.exists() else {}
for x in liste:
    u = BASE + urllib.parse.quote(x['url_relative']); n = x['url_relative'].split('/')[-1].replace(' ', '_'); f = sortie / n
    if n in M and f.exists() and f.stat().st_size == M[n]['octets']: continue
    c, t = taille(u)
    if c != '200' or not t: print('ABSENT', c, t, x['url_relative'], flush=True); continue
    for essai in range(3):
        subprocess.run(['curl', '-sSL', '--fail', '-C', '-', '--max-time', '900', '-A', 'curl', '-o', str(f), u])
        if f.exists() and f.stat().st_size == t: break
        time.sleep(3)
    ok = f.exists() and f.stat().st_size == t
    if ok: M[n] = dict(x, url=u, octets=t, sha256=hashlib.sha256(f.read_bytes()).hexdigest()); manif.write_text(json.dumps(M, ensure_ascii=False, indent=1))
    print('OK ' if ok else 'RATE', n, t, flush=True); time.sleep(.5)
