"""Planche de prises longues : niveau par bandes et spectrogramme moyenné, rapide même pour une heure de son.

Usage : python -I planche_longue.py <sortie.png> <colonnes> <fichier[@debut:duree]>...
Haut : niveau (dB) des graves sous 200 Hz en rouge, de 200 à 2 000 Hz en bleu, au-dessus en vert. Bas : spectrogramme, une colonne par tranche.
"""
import pathlib, subprocess, sys
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, numpy as np

def trames(f, d, du, hz=24000, n=2048):
    c = ['ffmpeg', '-v', 'error', '-nostdin', '-protocol_whitelist', 'file'] + (['-ss', str(d)] if d else []) + (['-t', str(du)] if du else []) + ['-i', f, '-ac', '1', '-ar', str(hz), '-f', 'f32le', '-']
    p = subprocess.Popen(c, stdout=subprocess.PIPE); w = np.hanning(n).astype('f4'); S = []
    while True:
        b = p.stdout.read(n * 4 * 512)
        if len(b) < n * 4: break
        x = np.frombuffer(b[:len(b) // (n * 4) * n * 4], 'f4').reshape(-1, n) * w
        S.append((np.abs(np.fft.rfft(x, axis=1)) ** 2 / (w ** 2).sum() / hz * 2).astype('f4'))
    p.wait(); return np.concatenate(S), n / hz, np.fft.rfftfreq(n, 1 / hz)

def dessiner(sortie, col, entrees):
    n = len(entrees); lig = -(-n // col)
    fig, ax = plt.subplots(lig * 2, col, figsize=(6.2 * col, 2.7 * lig), squeeze=False, gridspec_kw={'height_ratios': [1, 2] * lig})
    for a in ax.flat: a.axis('off')
    for i, e in enumerate(entrees):
        f, _, r = e.partition('@'); d, du = 0., None
        if r: d, _, du = r.partition(':'); d = float(d); du = float(du) if du else None
        S, pas, fr = trames(f, d, du); g = max(1, len(S) // 760); m = len(S) // g; Z = S[:m * g].reshape(m, g, -1); t = d + (np.arange(m) + .5) * g * pas
        l, c = divmod(i, col); a, b = ax[2 * l][c], ax[2 * l + 1][c]; a.axis('on'); b.axis('on'); df = fr[1]
        for lo, hi, k in ((20, 200, '#c33'), (200, 2000, '#247'), (2000, 12000, '#2a5')):
            q = (fr >= lo) & (fr < hi); a.plot(t, 10 * np.log10(Z[:, :, q].sum(2).max(1) * df + 1e-10), lw=.7, color=k)
        a.set_ylim(-85, 0); a.set_xlim(t[0], t[-1]); a.set_yticks([-60, -40, -20]); a.tick_params(labelsize=6); a.grid(alpha=.3); a.set_title(pathlib.Path(f).stem[-60:], fontsize=7, pad=2); a.set_xticklabels([])
        bandes = np.geomspace(30, 12000, 110); idx = np.clip(np.searchsorted(fr, bandes), 1, len(fr) - 1); M = Z.mean(1); I = np.stack([M[:, u:max(u + 1, v)].mean(1) for u, v in zip(idx[:-1], idx[1:])])
        b.imshow(10 * np.log10(I + 1e-14), aspect='auto', origin='lower', cmap='magma', extent=(t[0], t[-1], 0, len(bandes) - 1), vmin=-125, vmax=-45)
        y = [int(np.argmin(abs(bandes - v))) for v in (50, 100, 250, 500, 1000, 2000, 5000, 10000)]; b.set_yticks(y); b.set_yticklabels(['50', '100', '250', '500', '1k', '2k', '5k', '10k'], fontsize=6); b.tick_params(labelsize=6)
    fig.tight_layout(pad=.4); fig.savefig(sortie, dpi=80); plt.close(fig)

if __name__ == '__main__': dessiner(sys.argv[1], int(sys.argv[2]), sys.argv[3:])
