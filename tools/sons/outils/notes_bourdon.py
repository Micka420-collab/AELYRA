"""Repère les notes tenues d'un instrument à bourdon (cornemuse, vielle) : le bourdon ne s'arrête jamais, seul le chant change.

Usage : python -I notes_bourdon.py <fichier> [debut] [fin] [durée minimale, s] [seuil]
Le spectre entre 300 et 6000 Hz reste immobile pendant une note tenue ; une note commence et finit quand il bouge.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
from hauteur_voix import nom
from mesurer import lire
SR = 24000

def reperer(f, debut=0., fin=None, mini=2.5, seuil=.28):
    x = lire(f, debut, (fin - debut) if fin else None, SR, 1)[:, 0]; n, h = 4096, SR // 20; w = np.hanning(n); k = (len(x) - n) // h
    q = np.fft.rfftfreq(n, 1 / SR); b = (q > 300) & (q < 6000); S = np.stack([np.abs(np.fft.rfft(x[i * h:i * h + n] * w))[b] for i in range(k)]); S = np.sqrt(S); S /= np.linalg.norm(S, axis=1, keepdims=True) + 1e-9
    d = np.r_[1 - (S[4:] * S[:-4]).sum(axis=1), np.ones(4)]; calme = d < seuil; R = []; i = 0
    while i < k:
        if not calme[i]: i += 1; continue
        j = i
        while j < k and calme[j]: j += 1
        a, z = i * h / SR, (j * h + n) / SR
        if z - a >= mini: R.append((debut + a, debut + z, x[int(a * SR):int(z * SR)]))
        i = j + 1
    return R

def chant(y, bas=380., haut=1050.):
    """Fondamentale du chant, lue dans ses harmoniques au-dessus de 1000 Hz, où le bourdon ne compte presque plus."""
    n = 1 << 18; P = np.abs(np.fft.rfft(y * np.hanning(len(y)), n)); q = np.fft.rfftfreq(n, 1 / SR); P[(q < 1000) | (q > 7000)] = 0
    L = np.maximum(20 * np.log10(P / P.max() + 1e-6) + 35, 0); pas = q[1]; c = np.arange(bas, haut, .25); s = []
    for f in c:
        m = np.arange(int(np.ceil(1000 / f)), int(7000 / f) + 1); s.append(sum(L[int((k * f - 4) / pas):int((k * f + 4) / pas)].max() - 9 for k in m))
    f = c[int(np.argmax(s))]; m = np.arange(int(np.ceil(1000 / f)), int(7000 / f) + 1); z = [(q[a + int(P[a:b].argmax())] / k, P[a:b].max()) for k in m for a, b in [(int((k * f - 6) / pas), int((k * f + 6) / pas))]]
    return float(np.average([u for u, _ in z], weights=[v for _, v in z]))

if __name__ == '__main__':
    A = sys.argv[1:]; R = reperer(A[0], float(A[1]) if len(A) > 1 else 0., float(A[2]) if len(A) > 2 else None, float(A[3]) if len(A) > 3 else 2.5, float(A[4]) if len(A) > 4 else .28)
    for a, z, y in R:
        hz = chant(y); print(f"{a:8.2f} → {z:8.2f}  {z - a:5.2f} s  chant {hz:6.1f} Hz {nom(hz)[0]:>5} {nom(hz)[1]:+4.0f}")
    print(len(R), 'notes tenues')
