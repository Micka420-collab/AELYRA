"""Prépare les notes de voix : une note par fichier, juste (la = 440 Hz), au même niveau, sans grave de salle.

Usage : python -I couper_voix.py <notes.jsonl> <sortie> <catalogue.json> <voix=chanteuse>...
"""
import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, soundfile as sf, soxr
from scipy.signal import butter, sosfiltfilt
import sonie
from decouper import fondus
from hauteur_voix import nom, yin
from provenance import provenance, RACINE

SR = 48000; VOYELLES = {'u': 'ou', 'a': 'a'}; TENUE = {'straight': 'droite', 'pp': 'vibree'}; CIBLE = -20.

def main():
    notes, sortie, cat = map(pathlib.Path, sys.argv[1:4]); V = {b: a for a, b in (x.split('=') for x in sys.argv[4:])}; sortie.mkdir(parents=True, exist_ok=True); F = []
    for l in map(json.loads, open(notes)):
        qui, _, jeu, v = l['fichier'].split('_')
        if qui not in V or l['duree'] < 1.5: continue
        s = f"brut/vocalset/{l['fichier']}.wav"; x, sr = sf.read(RACINE / s, dtype='float64'); midi = int(round(69 + 12 * np.log2(l['hz'] / 440))); midi -= {61: 1, 73: 1, 78: 1}.get(midi, 0)   # do4, do5, fa5 demandés par l'exercice
        but = 440 * 2 ** ((midi - 69) / 12); a, b = max(0, l['debut'] - .06), min(len(x) / sr, l['fin'] + .16); y = x[int(a * sr):int(b * sr)]
        p = yin(y, sr); u = len(y) / sr; q = p[(p[:, 0] > .2 * u) & (p[:, 0] < .8 * u), 1]; l['hz'] = float(np.nanmedian(q))   # justesse jugée au cœur de la note
        y = soxr.resample(y, sr * but / l['hz'], SR, quality='VHQ'); y = sosfiltfilt(butter(4, 150, 'highpass', fs=SR, output='sos'), y)[:, None]
        e = np.abs(y[:, 0]); h = int(.01 * SR); r = np.sqrt(np.convolve(y[:, 0] ** 2, np.ones(h) / h, 'same')); k = np.flatnonzero(r > r.max() * 10 ** (-38 / 20)); y = y[max(0, k[0] - int(.01 * SR)):min(len(y), k[-1] + int(.12 * SR))]
        y = fondus(y, 12, 110); t = len(y) / SR; c = int(.15 * len(y)); g = min(CIBLE - sonie.integree(y[c:-c]), -1.05 - sonie.crete_vraie(y)); y = y * 10 ** (g / 20)
        p = yin(y[:, 0], SR); q = p[(p[:, 0] > .2 * t) & (p[:, 0] < .85 * t), 1]; q = q[~np.isnan(q)]; ec = 1200 * np.log2(np.median(q) / but)
        n = f"{V[qui]}_{VOYELLES[v]}_{nom(but)[0]}_{TENUE[jeu]}.wav"; sf.write(sortie / n, y, SR, subtype='PCM_24')
        F.append(dict(nom=n, famille=V[qui], usage=f"voix de femme seule, « {VOYELLES[v]} » tenu, " + ('sans vibrato' if jeu == 'straight' else 'doux, avec vibrato'), note=nom(but)[0], midi=midi, hz=round(but, 2), ecart_cents=round(float(ec), 1), duree_s=round(t, 2), canaux=1, extrait_s=[round(a, 2), round(b, 2)],
                      gain_db=round(g, 2), sonie_lufs=round(CIBLE, 1), crete_dbtp=round(sonie.crete_vraie(y), 2), traitement=['coupe-bas 150 Hz', f"accordé de {1200 * np.log2(but / l['hz']):+.0f} centièmes de demi-ton", 'fondus 12 et 110 ms'], **provenance(s)))
        print(f"{n:32} {t:5.2f} s  {but:6.1f} Hz écart {ec:+5.1f} ct  gain {g:+5.1f}  crête {F[-1]['crete_dbtp']:5.1f}")
    cat.write_text(json.dumps(F, ensure_ascii=False, indent=1)); print(len(F), 'notes')
if __name__ == '__main__': main()
