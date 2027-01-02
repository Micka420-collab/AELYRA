"""Éloigne un son : ajoute l'absorption de l'air sur une distance donnée (ISO 9613-1), rien d'autre.

Usage : python -I eloigner.py <entree.wav> <sortie.wav> <distance_m> [température °C] [humidité %]
L'air mange les aigus bien plus vite que les graves : c'est ce qui fait entendre « loin ».
Le niveau général n'est pas baissé, la distance se règle ensuite dans le jeu.
"""
import sys
import numpy as np, soundfile as sf

def absorption_db_par_m(f, T=15.0, h=70.0, p=1.0):
    """Coefficient d'absorption atmosphérique, formule de l'ISO 9613-1 (p en atmosphères)."""
    T = T + 273.15; T0, T01 = 293.15, 273.16; f = np.maximum(np.asarray(f, float), 1e-3)
    C = -6.8346 * (T01 / T) ** 1.261 + 4.6151; H = h * 10 ** C / p
    frO = p * (24 + 4.04e4 * H * (.02 + H) / (.391 + H)); frN = p * (T / T0) ** -.5 * (9 + 280 * H * np.exp(-4.170 * ((T / T0) ** (-1 / 3) - 1)))
    return 8.686 * f ** 2 * (1.84e-11 / p * (T / T0) ** .5 + (T / T0) ** -2.5 * (.01275 * np.exp(-2239.1 / T) / (frO + f ** 2 / frO) + .1068 * np.exp(-3352.0 / T) / (frN + f ** 2 / frN)))

def eloigner(x, sr, metres, T=15.0, h=70.0, n=4097):
    """Filtre à phase nulle (pas de décalage dans le temps)."""
    f = np.fft.rfftfreq(n - 1, 1 / sr); G = 10 ** (-np.minimum(absorption_db_par_m(f, T, h) * metres, 120) / 20); r = np.fft.fftshift(np.fft.irfft(G)) * np.hanning(n - 1)
    L = len(x) + n; X = np.fft.rfft(x, L, axis=0) * np.fft.rfft(r, L)[:, None]; return np.fft.irfft(X, L, axis=0)[(n - 1) // 2:(n - 1) // 2 + len(x)]

if __name__ == '__main__':
    if sys.argv[1] == '--essai':     # valeurs de contrôle à 20 °C et 70 % (ISO 9613-2, tableau 2), en dB/km
        for f, v in ((125, .339), (250, 1.13), (500, 2.80), (1000, 4.98), (2000, 9.02), (4000, 22.9), (8000, 76.6)): c = float(absorption_db_par_m(f, 20, 70)) * 1000; print(f, round(c, 3), v, 'ok' if abs(c / v - 1) < .03 else 'FAUX')
        sys.exit()
    e, s, d = sys.argv[1], sys.argv[2], float(sys.argv[3]); x, sr = sf.read(e, always_2d=True, dtype='float64'); y = eloigner(x, sr, d, *map(float, sys.argv[4:6])); c = np.abs(y).max(); sf.write(s, y * min(1, .89 / c), sr, subtype='PCM_24')
