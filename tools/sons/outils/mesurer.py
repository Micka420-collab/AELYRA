"""Mesures d'un passage : niveau, stabilité, grave, aigu, largeur stéréo, événements isolés.

Usage : python mesurer.py <fichier> [début] [durée]   ou   from mesurer import mesure
"""
import json, subprocess, sys
import numpy as np

def lire(f, debut=0, duree=None, sr=48000, canaux=2):
    c = ['ffmpeg', '-v', 'error', '-nostdin', '-ss', str(debut), '-i', str(f)] + (['-t', str(duree)] if duree else []) + \
        ['-map', 'a:0', '-ac', str(canaux), '-ar', str(sr), '-f', 'f32le', '-']
    r = subprocess.run(c, capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, canaux).astype(np.float64)

def bandes(m, sr):
    n = 8192; w = np.hanning(n); P = np.zeros(n // 2 + 1); k = 0
    for d in range(0, len(m) - n, n):
        P += np.abs(np.fft.rfft(m[d:d + n] * w)) ** 2; k += 1
    f = np.fft.rfftfreq(n, 1 / sr); return f, P / max(k, 1)

def mesure(x, sr=48000):
    m = x.mean(axis=1); f, P = bandes(m, sr); T = P[f > 20].sum()
    b = {k: float(10 * np.log10(P[(f >= a) & (f < z)].sum() / T + 1e-12)) for k, a, z in (('inf80', 20, 80), ('80-250', 80, 250), ('250-2k', 250, 2000), ('2k-8k', 2000, 8000), ('8k-16k', 8000, 16000), ('16k+', 16000, 22000))}
    h = int(.4 * sr); e = np.array([np.mean(m[d:d + h] ** 2) for d in range(0, len(m) - h, h // 2)]); db = 10 * np.log10(e + 1e-14)
    h2 = int(.01 * sr); p = np.array([np.abs(m[d:d + h2]).max() for d in range(0, len(m) - h2, h2)]) + 1e-9
    cor = np.corrcoef(x[:, 0], x[:, 1])[0, 1] if x.shape[1] > 1 and x[:, 0].std() > 0 and x[:, 1].std() > 0 else 1.
    plein = 10 * np.log10(P + 1e-20); seuil = plein[(f > 1000) & (f < 4000)].mean() - 60
    haut = f[np.flatnonzero(plein > max(seuil, plein[f > 21000].mean() + 6))[-1]] if (plein > max(seuil, plein[f > 21000].mean() + 6)).any() else 0
    return {'duree': len(m) / sr, 'rms': float(10 * np.log10(np.mean(m ** 2) + 1e-14)), 'crete': float(20 * np.log10(np.abs(x).max() + 1e-9)),
            'variation': float(np.percentile(db, 95) - np.percentile(db, 5)), 'pics': float(20 * np.log10(np.percentile(p, 99.5) / np.median(p))),
            'centre': float((P[f > 20] * f[f > 20]).sum() / T), 'plafond': float(haut), 'correlation': float(cor), **b}

if __name__ == '__main__':
    print(json.dumps(mesure(lire(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0, float(sys.argv[3]) if len(sys.argv) > 3 else None)), indent=1))
