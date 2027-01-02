"""Vérifie la cadence qu'une gamme annonce : ses notes mesurées doivent tomber entre les deux notes écrites dans son nom.

Usage : python -I gammes.py <fichier>...          (code 1 si une gamme est juste à une autre cadence que la sienne)

L'alto de l'université de l'Iowa annonce 44 100 échantillons par seconde et n'est juste qu'à 96 000 : lu tel quel, il
sonne plus d'une octave trop bas, et rien d'autre ne le montre. Le nom dit la première et la dernière note
(Viola.arco.ff.sulC.C3B3.aif) ; on mesure chaque note tenue, puis on cherche la cadence où toutes y entrent.
"""
import pathlib, re, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt

DEMI = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
CADENCES = (44100, 48000, 88200, 96000)

def midi(note): return 12 * (int(note[-1]) + 1) + DEMI[note[0]] - ('b' in note[1:])

def bornes(nom):
    """Première et dernière note écrites dans un nom de fichier de l'Iowa, en demi-tons, ou rien."""
    g = re.search(r'\.([A-G]b?\d)([A-G]b?\d)?\.', nom); return (midi(g[1]), midi(g[2] or g[1])) if g else None

def tenues(x, fs, pas=.05, mini=.8):
    """Passages (début, fin) où le son dépasse son fond, en échantillons."""
    n = int(pas * fs); e = np.sqrt(np.add.reduceat(x ** 2, np.arange(0, len(x), n)) / n)
    haut = np.r_[False, e > max(min(6 * np.percentile(e, 5), .05 * e.max()), .01 * e.max()), False]; bords = np.flatnonzero(np.diff(haut)); return [(a * n, b * n) for a, b in bords.reshape(-1, 2) if (b - a) * pas >= mini]

def hauteur(s, fs, haut=3000):
    """Hauteur (Hz) d'un court passage : premier grand sommet de l'autocorrélation, après qu'elle est retombée."""
    s = s * np.hanning(len(s)); ac = np.fft.irfft(np.abs(np.fft.rfft(s, 2 << int(np.log2(len(s))) + 1)) ** 2); c = ac[:int(fs / 24)] / (ac[0] + 1e-30); bas = np.flatnonzero(c < .5)
    if not len(bas): return np.nan
    d = max(int(fs / haut), int(bas[0]))
    if c[d:].max() < .4: return np.nan               # du bruit : rien ne se répète
    q = d + np.flatnonzero((c[d:-1] > .9 * c[d:].max()) & (c[d:-1] >= c[d - 1:-2]) & (c[d:-1] >= c[d + 1:])); return fs / q[0] if len(q) else np.nan

def juger(x, fs, notes):
    """Part des notes qui entrent dans la gamme, pour la cadence annoncée et les cadences habituelles."""
    essais = sorted({int(fs), *CADENCES}); plancher = .8 * 440 * 2 ** ((notes[0] - 69) / 12) * fs / max(essais)      # le grondement de la salle, sous la plus basse note possible à toutes les cadences
    x = sosfiltfilt(butter(4, plancher, 'highpass', fs=fs, output='sos'), x); n = int(.25 * fs); F = []
    for a, b in tenues(x, fs):                       # cinq mesures au cœur de la note : le vibrato et le bruit d'archet s'y compensent
        h = [hauteur(x[k:k + n], fs) for k in np.linspace(a + .3 * (b - a), a + .7 * (b - a) - n, 5).astype(int)]; F += [np.nanmedian(h)] if np.isfinite(h).any() else []
    m = 69 + 12 * np.log2(np.array(F) / 440); return {c: float(np.mean(np.abs(m + 12 * np.log2(c / fs) - sum(notes) / 2) < (notes[1] - notes[0]) / 2 + .7)) for c in essais} if F else {}

def voir(chemin):
    """Rend (cadence annoncée, cadence la plus juste, parts), ou rien si moins de la moitié des notes se laissent lire.
    À égalité, la cadence annoncée gagne."""
    p = pathlib.Path(chemin); notes = bornes(p.name)
    if not notes: return None
    x, fs = sf.read(str(p), always_2d=True); parts = juger(x.mean(axis=1), fs, notes); return (fs, max(parts, key=lambda c: (parts[c], c == fs)), parts) if max(parts.values(), default=0) >= .5 else None

if __name__ == '__main__':
    faux = 0
    for c in sys.argv[1:]:
        r = voir(c)
        if r is None: print(f'{pathlib.Path(c).name} : pas de gamme lisible'); continue
        annoncee, juste, parts = r; faux += juste != annoncee
        print(f"{pathlib.Path(c).name} : annonce {annoncee}, " + ('juste' if juste == annoncee else f'FAUX, juste à {juste}') + ' (' + ', '.join(f'{k} : {v:.0%}' for k, v in parts.items()) + ')')
    sys.exit(bool(faux))
