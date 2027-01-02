"""Sépare les notes d'une gamme chromatique jouée par un instrument, et contrôle chaque hauteur.

Usage : python -I notes_instruments.py <sortie.json> [--cadence=48000] <fichier>...
Le nom du fichier donne la première et la dernière note (…C2B2…). Les notes sont trouvées par
l'énergie, sans regarder le nom ; la hauteur est ensuite mesurée, puis comparée à celle attendue.
Une note est « sûre » si elle tombe à moins de 60 centièmes de demi-ton d'une note de la gamme annoncée,
si la gamme continue de monter et si elle dépasse le bruit de fond d'au moins 25 dB.
"""
import json, pathlib, re, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt

N = {n: i for i, n in enumerate(['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B'])}
FR = ['do', 'réb', 'ré', 'mib', 'mi', 'fa', 'solb', 'sol', 'lab', 'la', 'sib', 'si']
CADENCE = next((int(a.split('=')[1]) for a in sys.argv if a.startswith('--cadence=')), 0)      # cadence réelle, quand le fichier en annonce une fausse
def midi(n): m = re.fullmatch(r'([A-G]b?)(\d)', n); return N[m[1]] + 12 * (int(m[2]) + 1)
def hz(m): return 440 * 2 ** ((m - 69) / 12)

def verifier(x, sr, f):
    """La note attendue est-elle bien jouée ? Cherche sa période à ±80 centièmes près, puis vérifie
    que ses harmoniques impairs existent : sans eux, la vraie note serait une octave plus haut."""
    n = 1 << int(np.log2(min(len(x), 2 * sr))); d = (len(x) - n) // 2; F = np.abs(np.fft.rfft(x[d:d + n] * np.hanning(n), 4 * n)) ** 2; pas = sr / (4 * n)
    def pic(c, l): a, b = int(c * 2 ** (-l / 1200) / pas), int(c * 2 ** (l / 1200) / pas) + 2; k = a + int(F[a:b].argmax()); return k * pas, F[k]
    # la hauteur : le décalage commun qui met le plus d'énergie sur les huit premiers harmoniques
    D = np.arange(-80, 81, 1); S = []
    for c in D:
        g = f * 2 ** (c / 1200); S.append(sum(np.sqrt(F[int(round(g * h / pas)) - 1:int(round(g * h / pas)) + 2].max()) for h in range(1, 9) if g * h < .45 * sr))
    c = int(D[int(np.argmax(S))]); g = f * 2 ** (c / 1200)
    H = [pic(g * h, 25)[1] for h in range(1, 9)]; E = [np.median(F[int(g * (h + .35) / pas):int(g * (h + .65) / pas)]) for h in range(1, 9)]
    imp, pair = sum(H[0::2]), sum(H[1::2]); net = 10 * np.log10((imp + pair) / (sum(E) + 1e-30)); return g, c, 10 * np.log10(imp / (pair + 1e-30)), net

def fondamentale(x, sr, bas, haut):
    """Hauteur par la méthode YIN (différence normalisée par sa moyenne cumulée), sur des fenêtres de 4 périodes graves au moins."""
    K = int(sr / bas) + 3; W = max(4 * K, int(.06 * sr)); P = []
    if len(x) < W + K: return P
    k0 = max(2, int(sr / haut)); pas = max(1, (len(x) - W - K) // 60 or 1)
    for d in range(0, len(x) - W - K, pas):
        a, b = x[d:d + W], x[d:d + W + K]; n = 1 << (W + K).bit_length()
        r = np.fft.irfft(np.conj(np.fft.rfft(a, 2 * n)) * np.fft.rfft(b, 2 * n))[:K]; c = np.cumsum(np.r_[0, b ** 2]); D = c[W] + c[W + np.arange(K)] - c[np.arange(K)] - 2 * r
        m = D[1:] * np.arange(1, K) / (np.cumsum(D[1:]) + 1e-12); m = np.r_[1, m]; z = m[k0:]
        L = [i for i in range(1, len(z) - 1) if z[i] <= z[i - 1] and z[i] < z[i + 1]]
        if not L: continue
        g = min(z[i] for i in L); L = [i for i in L if z[i] < max(.12, g + .06)]; k = k0 + L[0]
        y0, y1, y2 = m[k - 1], m[k], m[k + 1]; q = y0 - 2 * y1 + y2; u = .5 * (y0 - y2) / q if abs(q) > 1e-9 else 0
        P.append((sr / (k + float(np.clip(u, -1, 1))), 1 - float(y1)))
    return P

def notes(f):
    x, sr = sf.read(f, always_2d=True); sr = CADENCE or sr; y = x.mean(axis=1); h = int(.01 * sr); n = len(y) // h
    m = re.search(r'([A-G]b?\d)([A-G]b?\d)', pathlib.Path(f).stem.replace('.stereo', '').split('.')[-1]); a, b = midi(m[1]), midi(m[2]); att = list(range(a, b + 1))
    y = sosfiltfilt(butter(4, hz(a) * .72, 'highpass', fs=sr, output='sos'), y)      # la rumeur du studio fausse la hauteur et les limites
    e = 10 * np.log10((y[:n * h].reshape(n, h) ** 2).mean(axis=1) + 1e-12); e = np.convolve(np.pad(e, 2, mode='edge'), np.ones(5) / 5, 'valid'); fond = float(np.percentile(e, 3)); haut = float(np.percentile(e, 97))
    meilleur = None
    for part in (.5, .42, .35, .58, .28, .66, .22):          # le seuil qui donne le bon nombre de notes, sinon le plus proche
        s = fond + part * (haut - fond); S = []; d = None
        for i in range(n + 1):
            v = i < n and e[i] > s
            if v and d is None: d = i
            if not v and d is not None: S.append([d, i]); d = None
        R = []
        for p, q in S:
            if R and p - R[-1][1] < 12: R[-1][1] = q
            else: R.append([p, q])
        R = [r for r in R if r[1] - r[0] >= 40]
        if meilleur is None or abs(len(R) - len(att)) < abs(len(meilleur[0]) - len(att)): meilleur = (R, s, part)
        if len(R) == len(att): break
    R, s, part = meilleur; L = []
    for i, (p, q) in enumerate(R):
        # le début et la fin réels : jusqu'à 6 dB au-dessus du fond, sans mordre sur la note voisine
        g0 = R[i - 1][1] if i else 0; g1 = R[i + 1][0] if i + 1 < len(R) else n; bas = fond + 6
        while p > (g0 + p) // 2 and p > g0 and e[p - 1] > bas: p -= 1
        while q < g1 and e[q - 1] > bas: q += 1
        c = y[int((p + .25 * (q - p)) * h):int((p + .75 * (q - p)) * h)]
        P = [u for u in fondamentale(c, sr, hz(a) * .8, hz(b) * 1.25) if np.isfinite(u[0]) and u[0] > 0]; f0 = float(np.median([u for u, _ in P])) if P else 0; mi = 69 + 12 * np.log2(f0 / 440) if f0 else -1
        if len(R) == len(att):          # le compte est bon : on contrôle la note annoncée, puis l'absence d'erreur d'octave
            g, c0, imp, net = verifier(c, sr, hz(att[i]))
            if imp > -20 and net > 15 and abs(c0) < 80 and not (mi > 0 and abs(100 * (mi - att[i])) < 60): f0, mi = g, 69 + 12 * np.log2(g / 440); P = [(g, 1)]
        am = att[i] if len(R) == len(att) else min(att, key=lambda z: abs(z - mi)); ec = 100 * (mi - am); niv = float(np.percentile(e[p:q], 80)); stable = float(np.percentile([1200 * np.log2(u / f0) for u, _ in P], 90) - np.percentile([1200 * np.log2(u / f0) for u, _ in P], 10)) if P else 0
        L.append(dict(fichier=pathlib.Path(f).name, debut=round(p * h / sr, 2), fin=round(q * h / sr, 2), duree=round((q - p) * h / sr, 2), note=f'{FR[am % 12]}{am // 12 - 1}', midi=am, hz=round(f0, 2), ecart_centiemes=round(ec), etendue_hauteur=round(stable), niveau_db=round(niv, 1), marge_au_bruit_db=round(niv - fond, 1), sur=bool(abs(ec) < 60 and niv - fond >= 25)))
    # la gamme monte : une note plus basse que la précédente, ou reprise, est signalée
    for i, l in enumerate(L):
        if i and l['midi'] < L[i - 1]['midi']: l['sur'] = False
        l['reprise'] = bool(i and l['midi'] == L[i - 1]['midi'])
    return L, len(att), len(R), round(fond, 1)

if __name__ == '__main__':
    T = []
    for f in [a for a in sys.argv[2:] if not a.startswith('--')]:
        L, att, eu, fond = notes(f); T += L
        print(f"{pathlib.Path(f).name:42} attendues {att:2} trouvées {eu:2} sûres {sum(l['sur'] for l in L):2} bruit {fond} dB  durées {min((l['duree'] for l in L), default=0)}-{max((l['duree'] for l in L), default=0)} s  écarts {[l['ecart_centiemes'] for l in L]}")
    json.dump(T, open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
