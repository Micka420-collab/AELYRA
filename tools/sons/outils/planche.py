"""Planche d'images : forme d'onde et spectrogramme de plusieurs sons, pour voir ce qu'on ne peut pas écouter.

Usage : python -I planche.py <sortie.png> <colonnes> <fichier[@debut:duree]>...
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, numpy as np
from mesurer import lire

def dessiner(sortie, col, entrees):
    n = len(entrees); lig = -(-n // col)
    fig, ax = plt.subplots(lig * 2, col, figsize=(4.6 * col, 2.5 * lig), squeeze=False, gridspec_kw={'height_ratios': [1, 2] * lig})
    for a in ax.flat: a.axis('off')
    for i, e in enumerate(entrees):
        f, _, r = e.partition('@'); d, du = 0, None
        if r:
            d, _, du = r.partition(':'); d = float(d); du = float(du) if du else None
        x = lire(f, d, du).mean(axis=1); l, c = divmod(i, col); a, b = ax[2 * l][c], ax[2 * l + 1][c]
        a.axis('on'); b.axis('on'); t = np.arange(len(x)) / 48000 + d
        pas = max(1, len(x) // 6000); m = np.abs(x[:len(x) // pas * pas].reshape(-1, pas)).max(axis=1); tt = np.arange(len(m)) * pas / 48000 + d
        a.plot(tt, 20 * np.log10(m + 1e-6), lw=.6, color='#235'); a.set_ylim(-90, 3); a.set_xlim(tt[0], tt[-1]); a.set_yticks([-60, -30, 0]); a.tick_params(labelsize=6); a.set_xticklabels([])
        a.set_title(pathlib.Path(f).stem[-44:], fontsize=7, pad=2); a.grid(alpha=.3)
        b.specgram(x + 1e-9, NFFT=1024, Fs=48000, noverlap=768 if len(x) < 48000 * 20 else 256, cmap='magma', xextent=(d, d + len(x) / 48000), vmin=-150, vmax=-40)
        b.set_yscale('symlog', linthresh=500); b.set_ylim(40, 22000); b.set_yticks([100, 500, 2000, 8000, 16000]); b.set_yticklabels(['100', '500', '2k', '8k', '16k']); b.tick_params(labelsize=6)
    fig.tight_layout(pad=.4); fig.savefig(sortie, dpi=80); plt.close(fig)

if __name__ == '__main__':
    dessiner(sys.argv[1], int(sys.argv[2]), sys.argv[3:])
