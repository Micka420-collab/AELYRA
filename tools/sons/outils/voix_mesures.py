"""Mesure les notes tenues : hauteur, stabilité, souffle, durée utile, bruit de fond."""
import pathlib, sys
import numpy as np, soundfile as sf

def f0(x, sr, bas=120, haut=900):
    """Hauteur par autocorrélation normalisée, fenêtre de 60 ms, pas de 20 ms."""
    n, h = int(.06 * sr), int(.02 * sr); r = []
    for d in range(0, len(x) - 2 * n, h):
        a = x[d:d + n]; a = a - a.mean()
        S = np.fft.rfft(np.r_[a * np.hanning(n), np.zeros(n)]); c = np.fft.irfft(np.abs(S) ** 2)[:n]
        if c[0] <= 0: r.append((0, 0)); continue
        w = np.fft.irfft(np.abs(np.fft.rfft(np.r_[np.hanning(n), np.zeros(n)])) ** 2)[:n]
        c = c / np.maximum(w, 1e-9) / (c[0] / w[0])
        i0, i1 = int(sr / haut), int(sr / bas); k = i0 + int(np.argmax(c[i0:i1]))
        m = [j for j in range(i0 + 1, i1 - 1) if c[j] > .9 * c[k] and c[j] >= c[j - 1] and c[j] >= c[j + 1]]
        k = m[0] if m else k
        y0, y1, y2 = c[k - 1], c[k], c[min(k + 1, n - 1)]; dn = y0 - 2 * y1 + y2
        r.append((sr / (k + (.5 * (y0 - y2) / dn if dn else 0)), c[k]))
    return np.array(r)

NOMS = 'do do# ré ré# mi fa fa# sol sol# la la# si'.split()
if __name__ == '__main__':
    for f in sorted(pathlib.Path(sys.argv[1]).glob(sys.argv[2] if len(sys.argv) > 2 else '*.wav')):
        x, sr = sf.read(f, always_2d=True); info = sf.info(f); m = x.mean(axis=1)
        h = int(.02 * sr); e = np.array([np.sqrt(np.mean(m[d:d + h] ** 2) + 1e-14) for d in range(0, len(m) - h, h)]); db = 20 * np.log10(e)
        act = db > db.max() - 25; i = np.flatnonzero(act); utile = len(i) * .02
        fond = np.percentile(db, 2)
        p = f0(m, sr); ok = p[:, 1] > .8; hz = np.median(p[ok, 0]) if ok.any() else 0
        midi = 69 + 12 * np.log2(hz / 440) if hz else 0; cents = 1200 * np.log2(p[ok, 0] / hz) if hz else np.array([0])
        print(f"{f.name:<28} {info.samplerate} {info.subtype} {info.channels}c {len(m)/sr:5.1f}s utile {utile:4.1f}s | {hz:5.0f} Hz {NOMS[round(midi)%12]}{round(midi)//12-1:<2} écart {100*(midi-round(midi)):+4.0f} ct, dispersion {np.percentile(np.abs(cents),80):4.0f} ct | crête {20*np.log10(np.abs(x).max()+1e-9):5.1f} dB, fond {fond:5.0f} dB, marge {np.percentile(db,90)-fond:3.0f} dB, voisé {ok.mean():.0%}")
