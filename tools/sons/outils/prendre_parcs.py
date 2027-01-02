"""Prend des sons du National Park Service cités sur des pages déjà lues, avec leur titre, auteur, date et texte.

Usage : python3 -I prendre_parcs.py <dossier des pages> <sortie> <manifeste.json> <motif> <page.html|adresse>...
Une seule connexion, une pause entre deux fichiers, reprise de ce qui est déjà reçu.
"""
import hashlib, html, json, pathlib, re, subprocess, sys, time

pages, sortie, manif, motif = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]), re.compile(sys.argv[4], re.I)
sortie.mkdir(parents=True, exist_ok=True); M = json.load(open(manif)) if manif.exists() else {}

def texte(x): return html.unescape(' '.join(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<(script|style).*?</\1>', ' ', x)).split()))

for p in sys.argv[5:]:
    f, adresse = p.split('|'); t = (pages / f).read_text(encoding='utf-8', errors='replace'); vus = []
    P = [(m.start(), m.group(0)) for m in re.finditer(r'https://www\.nps\.gov/nps-audiovideo/[^"\'\s<>]+\.mp3', t)]
    for pos, u in P:
        if u in vus: continue
        vus.append(u); n = u.rsplit('/', 1)[1]
        if not motif.search(n): continue
        # texte autour du lecteur : le titre et la description sont avant, le crédit et la date après
        avant, apres = texte(t[max(0, pos - 9000):pos])[-420:], texte(t[pos:pos + 9000])[:900]
        c = sortie / n
        if not c.exists():
            subprocess.run(['curl', '-sS', '-f', '-L', '--proto', '=https', '-C', '-', '-m', '280', '-A', 'curl', '-o', str(c), u]); time.sleep(.6)
        if not c.exists(): print('ÉCHEC', n, flush=True); continue
        b = c.read_bytes()
        if not (b[:3] == b'ID3' or b[0] == 0xFF): print('PAS UN MP3', n, flush=True); c.unlink(); continue
        s = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration,bit_rate:format_tags:stream=sample_rate,channels', '-of', 'json', str(c)], capture_output=True, text=True).stdout)
        M[n] = dict(adresse=u, page=adresse, avant=avant, apres=apres, local=str(c), octets=len(b), sha256=hashlib.sha256(b).hexdigest(), duree=round(float(s['format']['duration']), 1), debit=int(s['format'].get('bit_rate', 0)) // 1000, hz=int(s['streams'][0]['sample_rate']), canaux=s['streams'][0]['channels'], balises=s['format'].get('tags', {}))
        manif.write_text(json.dumps(M, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f"{n[:62]:62} {M[n]['duree']:7.1f} s {M[n]['hz']} Hz {M[n]['canaux']}c {M[n]['debit']} kb/s {len(b) // 1000} ko", flush=True)
