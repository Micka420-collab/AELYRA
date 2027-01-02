"""Propose les coups isolés de plusieurs prises : mesures, écoute automatique et planche d'images.

Usage : python -I proposer.py <planche.png|-> <ecart_db> <silence_s> <duree_min> <duree_max> <fichier[@debut:duree]>...
"""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, soxr
from evenements import evenements
from mesurer import lire
from oreille import Oreille

SR = 48000

def proposer(entrees, ecart, silence, dmin, dmax, o):
    R = []
    for e in entrees:
        f, _, r = e.partition('@'); d, _, u = r.partition(':'); d = float(d or 0); x = lire(f, d, float(u) if u else None)
        for v in evenements(x, ecart, silence):
            t = v['fin'] - v['debut']
            if not dmin <= t <= dmax: continue
            a = max(0, int((v['debut'] - .02) * SR)); s = x[a:int((v['fin'] + .05) * SR)].mean(axis=1); F = np.abs(np.fft.rfft(s)) ** 2; q = np.fft.rfftfreq(len(s), 1 / SR)
            N = o.notes(soxr.resample(s, SR, 16000).astype(np.float32)).max(axis=0); top = np.argsort(-N)[:3]; mal = {k: round(float(N[w].max()), 2) for k, w in o.familles.items() if k in ('parole', 'oiseau', 'moteur', 'musique', 'foule', 'animal') and N[w].max() > .25}
            R.append(dict(f=f, debut=d + v['debut'], fin=d + v['fin'], pic=v['pic'] - v['debut'], crete=v['crete'], marge=v['crete'] - v['fond'], centre=(F * q).sum() / F.sum(), top=[(o.classes[k], round(float(N[k]), 2)) for k in top], mal=mal))
    return R

if __name__ == '__main__':
    P = sys.argv[1]; R = proposer(sys.argv[6:], *map(float, sys.argv[2:6]), Oreille(2))
    for i, r in enumerate(R): print(f"{i:3} {pathlib.Path(r['f']).stem[:26]:<26} {r['debut']:7.2f}-{r['fin']:7.2f} {r['fin']-r['debut']:5.2f}s pic+{r['pic']*1000:4.0f}ms crête {r['crete']:5.1f} marge {r['marge']:4.0f} centre {r['centre']:5.0f} | " + ', '.join(f'{k[:22]} {v}' for k, v in r['top']) + (f"  << {r['mal']}" if r['mal'] else ''))
    if P != '-':
        from planche import dessiner
        dessiner(P, 8, [f"{r['f']}@{max(0, r['debut'] - .05):.3f}:{r['fin'] - r['debut'] + .15:.3f}" for r in R[:64]])
