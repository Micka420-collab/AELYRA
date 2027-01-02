"""Prend les clips FSD50K demandés. Usage : python3 prendre_fsd.py <dossier> <identifiant>..."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fsd
d = pathlib.Path(sys.argv[1])
for i in sys.argv[2:]:
    try:
        r = fsd.prendre(i, d)
        if not any(x in r['licence_url'] for x in ('publicdomain/zero/1.0', 'licenses/by/3.0', 'licenses/by/4.0')):
            raise RuntimeError('licence refusée ' + r['licence_url'])
        (d / f'{i}.json').write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
    except Exception as e:
        print('refus', i, e)
print(len(list(d.glob('*.wav'))), 'clips présents')
