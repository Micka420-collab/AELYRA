"""Prend des enregistrements de la sonothèque de Yellowstone (National Park Service, domaine public).

Usage : python3 -I prendre_nps.py <dossier des pages> <sortie> <manifeste.json> <page>...
Relève sur chaque page le titre, l'auteur, la date et la description de chaque son, puis prend le MP3.
"""
import concurrent.futures as cf, hashlib, html, json, pathlib, re, subprocess, sys, time

pages, sortie, manifeste = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
sortie.mkdir(parents=True, exist_ok=True); L = {}
for p in sys.argv[4:]:
    adresse = f'https://www.nps.gov/yell/learn/photosmultimedia/sounds-{p}.htm'; f = pages / f'p_{p}.htm'
    if not f.exists(): subprocess.run(['curl', '-sS', '-f', '-L', '-m', '30', '-A', 'curl', '-o', str(f), adresse], check=True)
    t = f.read_text(encoding='utf-8', errors='replace')
    # chaque lecteur audio : titre, texte, crédit, date, puis adresse du son
    for m in re.finditer(r'https://www\.nps\.gov/nps-audiovideo/[^"\'\s<>]+\.mp3', t):
        u = m.group(0)
        if u in L: continue
        L[u] = dict(adresse=u, page=adresse, pos=m.start())
    x = html.unescape(' '.join(re.sub('<[^>]+>', ' ', re.sub(r'(?s)<(script|style).*?</\1>', ' ', t)).split()))
    L[f'page:{p}'] = x
def un(u):
    n = u.rsplit('/', 1)[1]; c = sortie / n
    if not c.exists():
        subprocess.run(['curl', '-sS', '-f', '-L', '--proto', '=https', '-m', '50', '-A', 'curl', '-o', str(c), u], check=True)
    b = c.read_bytes()
    if not (b[:3] == b'ID3' or b[0] == 0xFF): raise RuntimeError(f'{n} : pas un MP3')
    s = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration,bit_rate:format_tags:stream=sample_rate,channels', '-of', 'json', str(c)], capture_output=True, text=True).stdout)
    return L[u] | dict(local=str(c), octets=len(b), sha256=hashlib.sha256(b).hexdigest(), duree=round(float(s['format']['duration']), 1), debit=int(s['format'].get('bit_rate', 0)) // 1000, hz=int(s['streams'][0]['sample_rate']), canaux=s['streams'][0]['channels'], balises=s['format'].get('tags', {}))
U = [k for k in L if k.startswith('https')]; R = []
with cf.ThreadPoolExecutor(4) as ex:
    for f in cf.as_completed([ex.submit(un, u) for u in U]):
        try: R.append(f.result())
        except Exception as e: print('ÉCHEC', e)
R.sort(key=lambda r: (r['page'], r['pos'])); manifeste.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
for r in R: print(f"{r['page'].rsplit('-',1)[1][:-4]:16} {r['local'].rsplit('/',1)[1][:70]:70} {r['duree']:7.1f} s {r['hz']} Hz {r['canaux']}c {r['debit']} kb/s {r['octets']//1000} ko {str(r['balises'])[:90]}")
