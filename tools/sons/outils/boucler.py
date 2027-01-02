"""Fabrique des boucles d'ambiance sans raccord audible, d'après une recette, sans toucher aux originaux.

Usage : python -I boucler.py <recette.json> <dossier_sortie> <catalogue.json>

Ligne : nom, source, debut, longueur, fondu (secondes), coupe_bas (Hz), usage.
Au besoin : sonie (LUFS visés), brouiller (rend une foule incompréhensible), canal (0 gauche, 1 droite : sortie mono), souffle, coupe_haut, claques ([force, seuil dB] : retient les claques isolées).
Principe : on lit longueur + fondu ; la fin du passage se fond, à puissance
constante, dans son début. Le dernier échantillon enchaîne donc sur le premier.
"""
import concurrent.futures as cf, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, soundfile as sf, soxr
from scipy.signal import butter, sosfiltfilt
import sonie
from mesurer import lire
from provenance import provenance, RACINE

SR, PLAFOND = 48000, -1.0

def passage(source, debut, duree, marge=1.):
    a = max(0., debut - marge); s = pathlib.Path(source)
    if s.suffix.lower() == '.mp3':
        x = lire(s, a, duree + (debut - a) + marge, SR, 2)
    else:
        i = sf.info(str(s)); x, sr = sf.read(str(s), start=int(a * i.samplerate), stop=min(i.frames, int((debut + duree + marge) * i.samplerate)), always_2d=True, dtype='float64')
        x = x if sr == SR else soxr.resample(x, sr, SR, quality='VHQ')
        x = x[:, :2] if x.shape[1] >= 2 else np.repeat(x, 2, axis=1)
    return x, int(round((debut - a) * SR)), int(round(duree * SR))

def boucle(x, n, f):
    """x : n + f échantillons. Rend n échantillons qui tournent en rond."""
    t = (np.arange(f) + .5) / f; monte, descend = np.sin(t * np.pi / 2)[:, None], np.cos(t * np.pi / 2)[:, None]
    a, b = x[:f], x[n:n + f]; r = float((a * b).sum() / np.sqrt((a ** 2).sum() * (b ** 2).sum() + 1e-20))
    y = x[:n].copy(); y[:f] = (a * monte + b * descend) / np.sqrt(1 + 2 * r * monte * descend)
    return y

def lisser(x, force, fenetre=3.):
    """Calme les rafales : ramène le niveau lent vers sa médiane, d'une fraction « force » de l'écart en dB."""
    h = SR // 10; k = len(x) // h; e = 10 * np.log10((sonie.ponderer(x)[:k * h].reshape(k, -1) ** 2).mean(axis=1) + 1e-12)
    w = np.hanning(int(fenetre * 10) | 1); w /= w.sum(); e = np.convolve(np.pad(e, len(w) // 2, mode='edge'), w, 'valid'); g = -force * (e - np.median(e))
    return x * (10 ** (np.interp(np.arange(len(x)), (np.arange(k) + .5) * h, g) / 20))[:, None]

def adoucir(x, force, seuil=12., fenetre=.12):
    """Retient les claques isolées : au-dessus de la médiane + seuil (dB), ne garde que (1 - force) du dépassement. Gain lent et symétrique, donc sans écrasement."""
    h = SR // 100; k = len(x) // h; e = 10 * np.log10((x[:k * h] ** 2).mean(axis=1).reshape(k, h).mean(axis=1) + 1e-12)
    w = np.hanning(int(fenetre * 100) | 1); w /= w.sum(); g = -force * np.maximum(0., e - np.median(e) - seuil)
    from scipy.ndimage import minimum_filter1d
    g = np.convolve(np.pad(minimum_filter1d(g, len(w)), len(w) // 2, mode='edge'), w, 'valid')
    return x * (10 ** (np.interp(np.arange(len(x)), (np.arange(k) + .5) * h, g) / 20))[:, None]

def caler_rythme(x, d, n, f):
    """Déplace la fin du passage de 0,6 s au plus pour que les deux rythmes fondus tombent ensemble (grillons)."""
    p = 96; e = np.abs(sosfiltfilt(butter(4, 2500, 'highpass', fs=SR, output='sos'), x.mean(axis=1))); k = len(e) // p; e = e[:k * p].reshape(k, p).mean(axis=1); e = np.convolve(e, np.hanning(9), 'same')
    a = e[d // p:(d + f) // p]; a = a - a.mean(); m = []
    for q in range(-int(.6 * SR / p), 1):
        b = e[(d + n) // p + q:(d + n) // p + q + len(a)]; b = b - b.mean(); m.append((float((a * b).sum() / np.sqrt((a ** 2).sum() * (b ** 2).sum())), q))
    c, q = max(m); return n + q * p, c

def faire(l):
    s = RACINE / l['source']; f = l['fondu']; x, d, n = passage(s, l['debut'], l['longueur'] + f)
    if l.get('brouiller'):
        from brouiller import brouiller
        x = brouiller(x, **l['brouiller']); d = min(d, len(x) - n)
    x = sosfiltfilt(butter(l.get('pente', 2), l.get('coupe_bas', 30), 'highpass', fs=SR, output='sos'), x, axis=0)
    if l.get('canal') is not None: x = x[:, [int(l['canal'])]]     # une seule oreille : un vrai mono, sans les creux qu'une somme creuserait
    if l.get('souffle'):
        from decouper import reduire_souffle
        x = reduire_souffle(x, s, l['souffle'])
    if l.get('coupe_haut'): x = sosfiltfilt(butter(2, l['coupe_haut'], 'lowpass', fs=SR, output='sos'), x, axis=0)
    if l.get('lisser'): x = lisser(x, l['lisser'])
    if l.get('claques'): x = adoucir(x, *l['claques'])
    if len(x) < d + n: raise ValueError(f"{l['nom']} : passage trop court ({(len(x) - d)/SR:.1f} s)")
    L, F_ = int(round(l['longueur'] * SR)), int(round(f * SR))
    if l.get('rythme'): L, accord = caler_rythme(x, d, L, F_)
    y = boucle(x[d:d + L + F_], L, F_); y -= y.mean(axis=0)
    g = min(l.get('sonie', -23.) - sonie.integree(y), PLAFOND - sonie.crete_vraie(np.concatenate([y, y[:4800]]))); y *= 10 ** (g / 20)
    p = pathlib.Path(sys.argv[2]) / (l['nom'] + '.wav'); sf.write(str(p), y, SR, subtype='PCM_24')
    return {'nom': p.name, 'usage': l['usage'], 'boucle': True, 'duree_s': round(len(y) / SR, 3), 'canaux': y.shape[1], 'extrait_s': [l['debut'], round(l['debut'] + l['longueur'] + f, 2)], 'gain_db': round(g, 2),
            'sonie_lufs': round(sonie.integree(y), 2), 'crete_dbtp': round(sonie.crete_vraie(y), 2),
            'traitement': [f"coupe-bas {l.get('coupe_bas', 30)} Hz", f"raccord fondu sur {f} s"] + (['voie gauche seule' if int(l['canal']) == 0 else 'voie droite seule'] if l.get('canal') is not None else []) + ([f"souffle réduit de {l['souffle']} dB au plus"] if l.get('souffle') else []) + ([f"coupe-haut {l['coupe_haut']} Hz"] if l.get('coupe_haut') else []) + ([f"rafales adoucies ({int(100*l['lisser'])} % de l'écart)"] if l.get('lisser') else []) + ([f"claques isolées retenues de {int(100*l['claques'][0])} % au-dessus de {l['claques'][1]} dB"] if l.get('claques') else []) + (['raccord calé sur le rythme'] if l.get('rythme') else []) + (['voix mélangées par syllabes pour rendre la langue incompréhensible'] if l.get('brouiller') else []), **provenance(l['source'])}

if __name__ == '__main__':
    L = json.load(open(sys.argv[1])); pathlib.Path(sys.argv[2]).mkdir(parents=True, exist_ok=True)
    with cf.ProcessPoolExecutor(4) as ex: F = list(ex.map(faire, L))
    json.dump(F, open(sys.argv[3], 'w'), ensure_ascii=False, indent=1)
    for f in F: print(f"{f['nom']:<28} {f['duree_s']:6.1f} s  gain {f['gain_db']:6.1f}  {f['sonie_lufs']:6.1f} LUFS  crête {f['crete_dbtp']:5.1f}  {f['licence']}")
