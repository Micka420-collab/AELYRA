"""Contrôle indépendant des boucles : raccord, niveau, lecture, bruits indésirables.

Usage : python -I controler_boucles.py <dossier> [rapport.json] [fichier...]
"""
import concurrent.futures as cf, json, pathlib, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, soundfile as sf, soxr
SR = 48000

def un(p):
    import sonie
    from oreille import Oreille
    i = sf.info(str(p)); x, _ = sf.read(str(p), always_2d=True, dtype='float64'); n = len(x); fautes = []
    if (i.samplerate, i.subtype) != (SR, 'PCM_24'): fautes.append('format')
    if subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', str(p), '-f', 'null', '-'], capture_output=True).stderr: fautes.append('ffmpeg se plaint')
    # 1. le saut entre le dernier et le premier échantillon doit ressembler aux autres
    d = np.abs(np.diff(x, axis=0)).max(axis=1); saut = float(np.abs(x[0] - x[-1]).max()); rang = float((d < saut).mean())
    if rang > .9995: fautes.append(f'clic au raccord (saut plus fort que {100*rang:.2f} % des autres)')
    # 2. le spectre et le niveau de part et d'autre du raccord doivent changer comme ailleurs
    y = np.concatenate([x[-6 * SR:], x[:6 * SR]]).mean(axis=1); m = x.mean(axis=1); h = SR // 2
    def bandes(v):
        k = len(v) // h; w = np.hanning(h); P = np.abs(np.fft.rfft(v[:k * h].reshape(k, h) * w, axis=1)) ** 2; q = np.fft.rfftfreq(h, 1 / SR)
        return np.stack([10 * np.log10(P[:, (q >= a) & (q < b)].sum(axis=1) + 1e-14) for a, b in ((40, 250), (250, 1000), (1000, 4000), (4000, 12000))], 1)
    B, R = bandes(m), bandes(y); ec = np.abs(B[4:] - B[:-4]).max(axis=1); er = float(np.abs(R[12:16].mean(axis=0) - R[8:12].mean(axis=0)).max()); ref = np.array([np.abs(B[k + 4:k + 8].mean(axis=0) - B[k:k + 4].mean(axis=0)).max() for k in range(len(B) - 8)])
    z = float((ref < er).mean())
    if z > .98 and er > 3: fautes.append(f'le raccord change de couleur ({er:.1f} dB, plus que {100*z:.0f} % des instants)')
    # 3. niveau : pas de trou ni de bosse dans la zone fondue
    I, C = sonie.integree(x), sonie.crete_vraie(x)
    if C > -.99: fautes.append(f'crête vraie {C:.2f}')
    if np.abs(x.mean(axis=0)).max() > 1e-4: fautes.append('décalage continu')
    o = Oreille(1); N = o.notes(soxr.resample(np.concatenate([m, m[:SR]]), SR, 16000).astype(np.float32)); t = np.argsort(-N.mean(axis=0))[:4]
    ind = {k: [round(float((N[:, v].max(axis=1) > .25).mean()), 3), round(float(N[:, v].max()), 2)] for k, v in o.familles.items() if k in ('oiseau', 'animal', 'moteur', 'parole', 'musique', 'cloche', 'bip', 'orage') and N[:, v].max() > .25}
    g, dr = x[:, 0], x[:, -1]; cor = float(np.corrcoef(g, dr)[0, 1]) if g.std() > 0 and dr.std() > 0 else 1.
    return {'nom': p.name, 'duree_s': n / SR, 'lufs': I, 'crete': C, 'saut_rang': rang, 'raccord_db': er, 'raccord_rang': z, 'correlation': cor, 'entendu': [(o.classes[k], round(float(N[:, k].mean()), 2)) for k in t], 'indesirables': ind, 'fautes': fautes}

if __name__ == '__main__':
    d = pathlib.Path(sys.argv[1]); F = [d / f for f in sys.argv[3:]] or sorted(d.glob('*.wav'))
    with cf.ProcessPoolExecutor(4) as ex: R = list(ex.map(un, F))
    for r in R:
        print(f"{r['nom']:<28} {r['duree_s']:5.1f} s {r['lufs']:6.1f} LUFS crête {r['crete']:5.1f}  raccord {r['raccord_db']:3.1f} dB (rang {r['raccord_rang']:.2f}) saut {r['saut_rang']:.2f}  cor {r['correlation']:5.2f}  " + ', '.join(f'{a} {b}' for a, b in r['entendu']))
        if r['indesirables']: print('      à regarder :', ', '.join(f'{k} {100*v[0]:.1f} % (max {v[1]})' for k, v in r['indesirables'].items()))
        for f in r['fautes']: print('      FAUTE', f)
    if len(sys.argv) > 2: json.dump(R, open(sys.argv[2], 'w'), ensure_ascii=False, indent=1)
    print(len(R), 'boucles,', sum(len(r['fautes']) for r in R), 'fautes')
