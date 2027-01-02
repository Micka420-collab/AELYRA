"""Relève l'empreinte des fichiers tels que le dossier partagé les garde, après avoir vérifié que le son est exact.

Usage : python -I sceller.py <racine>      (au moins dix secondes après ranger.py)
"""
import concurrent.futures as cf, json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from empreinte import sha, sha_son

R = pathlib.Path(sys.argv[1]); faux = 0
def voir(a): p, son = a; return (sha(p), sha_son(p) == son)
for c in sorted(R.glob('*/catalogue.json')) + sorted(R.glob('sources/*/fiches.json')):
    J = json.loads(c.read_text(encoding='utf-8')); lot = 'sons' in J
    E = [(c.parent / e['fichier'], e) for e in J['sons']] if lot else [(c.parent / e['copie'], e) for e in J.values() if e.get('copie')]
    with cf.ThreadPoolExecutor(6) as ex: V = list(ex.map(voir, [(p, e['sha256_son']) for p, e in E]))
    ko = [p.name for (p, e), v in zip(E, V) if not v[1]]; faux += len(ko)
    for (p, e), v in zip(E, V): e['sha256' if lot else 'sha256_copie'] = v[0]
    t = json.dumps(J, ensure_ascii=False, indent=1) + '\n'
    if t != c.read_text(encoding='utf-8'): c.write_text(t, encoding='utf-8')
    s = ''.join(sorted((f'{v[0]}  {p.relative_to(c.parent)}\n' for (p, e), v in zip(E, V)), key=lambda l: l[66:])); S = c.parent / 'SHA256SUMS'
    if not S.exists() or S.read_text() != s: S.write_text(s)
    print(f'{str(c.parent.relative_to(R)):34} {len(E):3} fichiers, son exact pour {len(E) - len(ko)}' + (f', FAUX {ko}' if ko else ''))
sys.exit(bool(faux))
