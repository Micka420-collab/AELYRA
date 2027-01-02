"""Relit le dossier partagé : chaque empreinte annoncée doit être celle du fichier, sans fichier en trop ni manquant.

Usage : python -I verifier_depot.py <racine> [sous-dossier...]
"""
import concurrent.futures as cf, pathlib, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from empreinte import sha

R = pathlib.Path(sys.argv[1]); t = time.time(); faux = 0
S = [R / x / 'SHA256SUMS' for x in sys.argv[2:]] if len(sys.argv) > 2 else sorted(R.glob('*/SHA256SUMS')) + sorted(R.glob('sources/*/SHA256SUMS'))
for s in S:
    L = [l.split('  ', 1) for l in s.read_text().splitlines()]; att = {n: h for h, n in L}
    with cf.ThreadPoolExecutor(6) as ex: V = dict(zip(att, ex.map(lambda n: sha(s.parent / n) if (s.parent / n).exists() else None, att)))
    vus = {str(p.relative_to(s.parent)) for p in s.parent.rglob('*') if p.is_file()} - {'catalogue.json', 'SHA256SUMS', 'LICENCE.txt', 'fiches.json', 'LICENCE.md', 'LISEZMOI.md', 'notes.json'}
    ko = [n for n in att if V[n] != att[n]]; trop = sorted(vus - set(att)); faux += len(ko) + len(trop)
    print(f"{str(s.parent.relative_to(R)):34} {len(att):3} fichiers, {len(att) - len(ko)} exacts" + (f", FAUX {ko}" if ko else '') + (f", EN TROP {trop}" if trop else ''))
print(f"{'tout est exact' if not faux else str(faux) + ' anomalies'} ({time.time() - t:.0f} s)"); sys.exit(bool(faux))
