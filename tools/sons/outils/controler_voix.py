"""Contrôle indépendant des notes de voix : format, justesse, tenue, bruit de fond, clics, bruits étrangers.

Usage : python -I controler_voix.py <dossier> <catalogue.json> <rapport.json>
"""
import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import BRUT
import numpy as np, soundfile as sf, soxr
from scipy.signal import butter, sosfiltfilt
import sonie
from hauteur_voix import yin
from oreille import Oreille

d = pathlib.Path(sys.argv[1]); C = json.load(open(sys.argv[2])); o = Oreille(2); fautes = []; R = []
assert {p.name for p in d.glob('*.wav')} == {c['nom'] for c in C}
for c in C:
    i = sf.info(str(d / c['nom'])); x, sr = sf.read(d / c['nom'], dtype='float64'); f = lambda t: fautes.append(f"{c['nom']} : {t}")
    if (i.samplerate, i.subtype, i.channels) != (48000, 'PCM_24', 1): f('format')
    p = yin(x, sr, fen=.06); t = len(x) / sr; m = (p[:, 0] > .2 * t) & (p[:, 0] < .8 * t); ct = 1200 * np.log2(p[m, 1] / c['hz'])
    if np.isnan(ct).mean() > .02: f(f'note interrompue ({np.isnan(ct).mean():.0%})')
    ct = ct[~np.isnan(ct)]; med = np.median(ct); et = np.percentile(ct, 95) - np.percentile(ct, 5)
    if abs(med) > 12: f(f'fausse de {med:+.0f} centièmes')
    if et > 260 or ('droite' in c['nom'] and et > 75): f(f'instable : {et:.0f} centièmes')
    cv = sonie.crete_vraie(x[:, None]); pic = np.abs(x).max(); saut = np.abs(np.diff(x, 2)); clic = saut.max() / (np.percentile(saut, 99.9) + 1e-12)
    if cv > -.99: f(f'crête {cv:.2f}')
    if max(abs(x[0]), abs(x[-1])) > pic * 1e-3: f('bord qui claque')
    if clic > 6: f(f'clic possible ({clic:.1f})')
    y, s2 = sf.read(str(BRUT / c['original']), dtype='float64'); y = sosfiltfilt(butter(4, 150, 'highpass', fs=s2, output='sos'), y) * 10 ** (c['gain_db'] / 20); h = int(.05 * s2); e = np.sqrt((y[:len(y) // h * h].reshape(-1, h) ** 2).mean(axis=1)); fond = 20 * np.log10(np.percentile(e, 4) + 1e-12)
    N = o.notes(soxr.resample(x, sr, 16000).astype(np.float32)).max(axis=0); mal = {k: round(float(N[v].max()), 2) for k, v in o.familles.items() if k in ('oiseau', 'moteur', 'bip', 'foule') and N[v].max() > .3}
    if not 2.4 <= t <= 8: f(f'durée {t:.2f} s')
    R.append(dict(nom=c['nom'], duree=round(t, 2), ecart=round(float(med), 1), etendue=round(float(et)), fond_db=round(fond, 1), clic=round(float(clic), 1), a_verifier=mal)); print(f"{c['nom']:32} {t:4.1f} s  {med:+5.1f} ct  étendue {et:3.0f} ct  fond {fond:5.1f} dB  régularité {clic:3.1f}  {mal or ''}")
print(len(C), 'notes contrôlées,', len(fautes), 'fautes'); [print('  FAUTE', x) for x in fautes]; json.dump(dict(notes=R, fautes=fautes), open(sys.argv[3], 'w'), ensure_ascii=False, indent=1); sys.exit(bool(fautes))
