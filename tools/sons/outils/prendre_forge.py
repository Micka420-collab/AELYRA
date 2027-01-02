"""Prend quelques fichiers de « Sound of Work: Blacksmith edition 1 » dans son archive, un par un."""
import hashlib, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import RESEAU
import zip_distant as zd
zd.ATTENTE = 0.3
s = json.load(open(RESEAU / 'sow.json', encoding='utf-8')); z = zd.ZipDistant.__new__(zd.ZipDistant)
z.v, z.t, z.entrees = [s['url']], [s['taille']], {k: tuple(v) for k, v in s['entrees'].items()}
d = pathlib.Path(sys.argv[1]); d.mkdir(parents=True, exist_ok=True)
index = {k.split('/')[-1]: k for k in z.entrees if k.endswith('.wav') and '__MACOSX' not in k}
for debut in sys.argv[2:]:
    noms = [n for n in index if n.startswith(debut)]
    if len(noms) != 1:
        print('ambigu ou absent', debut, noms); continue
    f = d / noms[0]
    if not f.exists():
        f.write_bytes(z.prendre(index[noms[0]], 40 * 1024 * 1024))
    (d / (noms[0] + '.json')).write_text(json.dumps({'fichier_source': index[noms[0]], 'octets': f.stat().st_size, 'sha256': hashlib.sha256(f.read_bytes()).hexdigest()}), encoding='utf-8')
print(len(list(d.glob('*.wav'))), 'fichiers')
