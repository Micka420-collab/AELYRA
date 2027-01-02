"""Découpe des coups isolés d'après une recette, sans toucher aux originaux.

Usage : python -I decouper.py <recette.json> <dossier_sortie> <catalogue.json>

Chaque ligne : nom, source, debut, fin (secondes dans l'original), et au besoin
entree_ms, sortie_ms, coupe_bas (Hz), gain_db_max, souffle (réduction légère du
bruit de fond, en dB), sans_raies (Hz : notes étrangères à retirer, comme le ronflement
du secteur), loin_m (absorption de l'air sur cette distance), geste (ce qu'on doit entendre), canaux (1 ou 2).
Tous les sons d'une même famille (nom sans le numéro) reçoivent la même sonie.
"""
import collections, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, soundfile as sf, soxr
from scipy.signal import butter, filtfilt, iirnotch, sosfiltfilt, stft, istft
from scipy.ndimage import uniform_filter
import sonie
from provenance import provenance, RACINE
from eloigner import eloigner

SR, PLAFOND, MARGE = 48000, -1.0, .25

def charger(source, debut, fin):
    """Rend l'extrait avec une marge de chaque côté, pour filtrer sans effet de bord."""
    i = sf.info(str(source)); a = max(0, int((debut - MARGE) * i.samplerate)); b = min(i.frames, int((fin + MARGE) * i.samplerate))
    x, sr = sf.read(str(source), start=a, stop=b, always_2d=True, dtype='float64')
    if sr != SR: x = soxr.resample(x, sr, SR, quality='VHQ')
    return x, int(round((debut - a / i.samplerate) * SR)), int(round((fin - a / i.samplerate) * SR))

def reduire_souffle(x, source, db):
    """Soustraction douce : profil de bruit pris dans les 10 % d'instants les plus calmes de l'original, baisse plafonnée."""
    y, sr = sf.read(str(source), always_2d=True, dtype='float64'); y = y if sr == SR else soxr.resample(y, sr, SR, quality='VHQ'); r = np.empty_like(x)
    for c in range(x.shape[1]):
        _, _, N = stft(y[:, c], SR, nperseg=1024, noverlap=768); P = np.abs(N) ** 2; t = P.sum(axis=0); q = np.quantile(t[t > 0], .1); bruit = P[:, (t > 0) & (t <= q)].mean(axis=1)
        _, _, X = stft(x[:, c], SR, nperseg=1024, noverlap=768); G = 1 - 1.5 * bruit[:, None] / (np.abs(X) ** 2 + 1e-20)
        G = uniform_filter(np.sqrt(np.clip(G, 10 ** (-db / 10), 1)), (3, 3)); _, z = istft(X * G, SR, nperseg=1024, noverlap=768); z = np.pad(z, (0, max(0, len(x) - len(z)))); r[:, c] = z[:len(x)]
    return r

def fondus(x, entree, sortie):
    a, b = min(len(x), int(entree * SR / 1000)), min(len(x), int(sortie * SR / 1000)); y = x.copy()
    if a: y[:a] *= (.5 - .5 * np.cos(np.pi * np.arange(a) / a))[:, None]
    if b: y[-b:] *= (.5 + .5 * np.cos(np.pi * (np.arange(b) + 1) / b))[:, None]
    return y

def traiter(l):
    s = RACINE / l['source']; x, a, b = charger(s, l['debut'], l['fin'])
    if x.shape[1] == 2:
        ecart = np.sqrt(((x[:, 0] - x[:, 1]) ** 2).mean() / ((x ** 2).mean() + 1e-20))
        if ecart < 10 ** (-40 / 20) or l.get('canaux') == 1: x = x.mean(axis=1, keepdims=True)   # deux voies identiques : un vrai mono, placé en 3D sans piège
    if l.get('souffle'): x = reduire_souffle(x, s, l['souffle'])
    x = sosfiltfilt(butter(2, l.get('coupe_bas', 30), 'highpass', fs=SR, output='sos'), x, axis=0, padlen=min(3000, len(x) - 1))
    for hz in l.get('sans_raies', ()): x = filtfilt(*iirnotch(hz, hz / 3, fs=SR), x, axis=0)   # une fente de 3 Hz : les notes voisines restent
    if l.get('queue_grave'):   # après l'instant donné, la résonance n'a plus d'aigus : on retire les bruits de main
        t0, hz, bascule = [*l['queue_grave'], .08][:3]; g = sosfiltfilt(butter(4, hz, 'lowpass', fs=SR, output='sos'), x, axis=0); k = a + int(t0 * SR); n = int(bascule * SR)
        m = np.zeros(len(x)); m[k:k + n] = np.linspace(0, 1, len(m[k:k + n])); m[k + n:] = 1; x = x * (1 - m[:, None]) + g * m[:, None]
    if l.get('loin_m'): x = eloigner(x, SR, l['loin_m'])   # l'air mange les aigus avec la distance (ISO 9613-1)
    y = x[a:b]
    if l.get('caler', True):   # le geste commence tout de suite : pas de retard dans le jeu
        m = np.abs(y).max(axis=1); k = int(np.flatnonzero(m > m.max() * 10 ** (-l.get('seuil_db', 45) / 20))[0]); y = y[max(0, k - int(.003 * SR)):]
    return fondus(y, l.get('entree_ms', 1), l.get('sortie_ms', 40))

def niveau_grave(x):
    """Niveau des 100 ms les plus fortes sous 120 Hz : la sonie pondérée K compte à peine l'extrême grave."""
    y = sosfiltfilt(butter(4, 120, 'lowpass', fs=SR, output='sos'), x, axis=0); n = int(.1 * SR); c = np.concatenate([[0], np.cumsum((y ** 2).mean(axis=1))]); n = min(n, len(y))
    return float(10 * np.log10((c[n:] - c[:-n]).max() / n + 1e-14))

def main():
    recette, sortie, catalogue = [pathlib.Path(p) for p in sys.argv[1:4]]; L = json.loads(recette.read_text(encoding='utf-8')); sortie.mkdir(parents=True, exist_ok=True)
    noms = [l['nom'] for l in L]; assert len(set(noms)) == len(noms), 'nom en double'
    F = collections.defaultdict(list)
    for l in L:
        assert re.fullmatch(r'[A-Za-z0-9_]+', l['nom']), l['nom']; x = traiter(l); F[re.sub(r'_\d+$', '', l['nom'])].append((l, x, niveau_grave(x) if l.get('norme') == 'grave' else sonie.courte(x), sonie.crete_vraie(x)))
    fiches = []
    for f, G in F.items():
        cible = min(s + (PLAFOND - c) for _, _, s, c in G)        # la variante la plus pointue fixe la sonie commune
        for l, x, s, c in G:
            g = cible - s; y = x * 10 ** (g / 20); p = sortie / (l['nom'] + '.wav'); assert np.abs(y).max() < 1
            sf.write(str(p), y, SR, subtype='PCM_24')
            fiches.append({'nom': p.name, 'famille': f, 'geste': l['geste'], 'duree_s': round(len(y) / SR, 3), 'canaux': y.shape[1], 'extrait_s': [l['debut'], l['fin']], 'gain_db': round(g, 2),
                           'sonie_100ms': round(sonie.courte(y), 2), **({'niveau_sous_120hz_100ms': round(cible, 2)} if l.get('norme') == 'grave' else {}), 'crete_dbtp': round(c + g, 2), 'traitement': [f"coupe-bas {l.get('coupe_bas', 30)} Hz"] + ([f"souffle réduit de {l['souffle']} dB au plus"] if l.get('souffle') else []) + ([f"raies retirées : {', '.join(str(h) for h in l['sans_raies'])} Hz"] if l.get('sans_raies') else []) + ([f"aigus retirés après {l['queue_grave'][0]} s au-dessus de {l['queue_grave'][1]} Hz"] if l.get('queue_grave') else []) + ([f"éloigné : absorption de l'air sur {l['loin_m']} m (ISO 9613-1)"] if l.get('loin_m') else []) + [f"fondus {l.get('entree_ms', 1)} et {l.get('sortie_ms', 40)} ms"], **provenance(l['source'])})
    catalogue.write_text(json.dumps(fiches, ensure_ascii=False, indent=1), encoding='utf-8'); print(len(fiches), 'sons écrits')

if __name__ == '__main__':
    main()
