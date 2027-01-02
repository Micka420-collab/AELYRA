"""Contrôle indépendant de sons découpés : lecture, format, durée, silences, crête, doublons, bruits indésirables.

Usage : python -I controler.py <dossier> <regles.json> [rapport.json]
regles.json : {"famille": {"n": 6, "duree": [min, max], "attendu": ["bois", ...], "depart_ms": 6}}
proches : ressemblance tolérée entre deux prises (0,8 sans elle) ; plus haute quand le même objet sonne à chaque coup.
depart_ms : silence toléré avant le geste ; plus long pour un son qui enfle doucement (archet, souffle).
"""
import collections, itertools, json, pathlib, re, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, soundfile as sf, soxr
import sonie
from oreille import Oreille

SR = 48000; INTERDITS = ('parole', 'foule', 'oiseau', 'animal', 'moteur', 'musique', 'bip')

def ressemblance(a, b):
    n = len(a) + len(b) - 1; c = np.fft.irfft(np.fft.rfft(a, n) * np.conj(np.fft.rfft(b, n)), n)
    return float(np.abs(c).max() / np.sqrt((a ** 2).sum() * (b ** 2).sum()))

def main():
    d = pathlib.Path(sys.argv[1]); regles = json.load(open(sys.argv[2])); o = Oreille(2); F = collections.defaultdict(list); fautes, rapport = [], []
    for p in sorted(d.glob('*.wav')):
        i = sf.info(str(p)); x, _ = sf.read(str(p), always_2d=True, dtype='float64'); f = re.sub(r'_\d+$', '', p.stem); r = regles.get(f)
        def faute(t): fautes.append(f'{p.name} : {t}')
        if r is None: faute('famille inconnue'); continue
        if (i.samplerate, i.subtype, i.format) != (SR, 'PCM_24', 'WAV'): faute(f'format {i.samplerate} {i.subtype}')
        z = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', str(p), '-f', 'f64le', '-'], capture_output=True)
        if z.returncode or z.stderr or abs(np.frombuffer(z.stdout, np.float64).reshape(-1, i.channels) - x).max() > 1e-6: faute('ffmpeg lit autre chose')
        t = len(x) / SR; m = np.abs(x).max(axis=1); c = m.max(); cv = sonie.crete_vraie(x)
        if not r['duree'][0] - .02 <= t <= r['duree'][1] + .02: faute(f"durée {t:.2f} s hors de {r['duree']}")
        if cv > -.99: faute(f'crête vraie {cv:.2f} dBTP')
        if abs(x.mean()) > 1e-3 * c: faute('décalage continu')
        tete = np.flatnonzero(m > c * 10 ** (-45 / 20))[0] / SR * 1000; pic = m.argmax() / SR * 1000
        if tete > r.get('depart_ms', 6): faute(f'{tete:.0f} ms de silence avant le geste')
        if m[0] > c * 10 ** (-40 / 20): faute('démarre sur un clic')
        if m[-1] > c * 10 ** (-60 / 20): faute('finit sur un clic')
        y = soxr.resample(x.mean(axis=1), SR, 16000).astype(np.float32); N = o.notes(y).max(axis=0); top = np.argsort(-N)[:4]
        mauvais = {k: float(N[v].max()) for k, v in o.familles.items() if k in INTERDITS and k not in r.get('attendu', []) and N[v].max() > .3}
        F[f].append((p.name, x.mean(axis=1))); rapport.append({'nom': p.name, 'duree': t, 'crete_dbtp': cv, 'attaque_ms': tete, 'pic_ms': pic, 'entendu': [(o.classes[k], round(float(N[k]), 2)) for k in top], 'a_verifier': mauvais})
    for f, r in regles.items():
        if len(F[f]) != r['n']: fautes.append(f"{f} : {len(F[f])} variantes au lieu de {r['n']}")
        for (a, x), (b, y) in itertools.combinations(F[f], 2):
            q = ressemblance(x, y)
            if q > r.get('proches', .8): fautes.append(f'{a} et {b} sont presque le même son ({q:.2f})')
    for r in rapport: print(f"{r['nom']:<24} {r['duree']:5.2f} s  crête {r['crete_dbtp']:6.2f}  pic à {r['pic_ms']:4.0f} ms  " + ', '.join(f'{k} {v}' for k, v in r['entendu']) + (f"   << {r['a_verifier']}" if r['a_verifier'] else ''))
    print(len(rapport), 'sons contrôlés,', len(fautes), 'fautes'); [print('  FAUTE', x) for x in fautes]
    if len(sys.argv) > 3: json.dump({'sons': rapport, 'fautes': fautes}, open(sys.argv[3], 'w'), ensure_ascii=False, indent=1)
    sys.exit(bool(fautes))

if __name__ == '__main__':
    main()
