"""Place une vraie prise sèche dans l'écho mesuré d'un vrai lieu, sans toucher aux originaux.

Usage : python -I resonner.py <recette.json> <dossier_sortie> <catalogue.json>

Ligne : nom, geste, duree_s, sortie_ms, echo_db, lieu {source, impact, nom, au besoin coupe_bas, raccourci, fond et droite}, et la prise sèche : source, debut, fin et les réglages de decouper.py.
Une ligne sans prise sèche (« source » absente) écrit la réponse du lieu seule, pour un effet de convolution dans le moteur.
fond « fin » : la prise commence sur le coup, le bruit de fond se mesure donc dans sa dernière demi-seconde. droite : une seconde prise du même lieu, pour la voie de droite.

Principe : un coup bref enregistré dans une citerne contient tout son écho. On en tire la réponse du lieu :
1. le timbre du coup est retiré (les 100 ms qui suivent deviennent plates, tiers d'octave par tiers d'octave) ;
2. chaque bande suit sa propre décroissance, mesurée au-dessus du bruit de fond, et la garde en dessous :
   ni le souffle du micro ni les petits bruits venus après le coup ne passent dans l'écho.
La prise sèche est ensuite convoluée avec cette réponse. echo_db : énergie de l'écho face au son direct, pour un son blanc.
"""
import collections, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, soundfile as sf
from scipy.ndimage import median_filter
from scipy.signal import butter, fftconvolve, sosfiltfilt, stft, istft
import sonie
from decouper import traiter, fondus, SR, PLAFOND
from provenance import provenance, RACINE

BANDES = 1000 * 2 ** (np.arange(-10, 13) / 3)      # tiers d'octave, de 100 Hz à 16 kHz
PAS, TAILLE = 512, 2048

def par_bandes(P, f):
    """Énergie moyenne par tiers d'octave : P (fréquences, temps) -> (bandes, temps)."""
    return np.stack([P[(m if (m := (f >= b * 2 ** (-1 / 6)) & (f < b * 2 ** (1 / 6))).any() else np.abs(f - b) == np.abs(f - b).min())].mean(axis=0) for b in BANDES])

def decroissance(E, fond, pas_s, debut=2):
    """Droite (dB) ajustée à la décroissance tant qu'elle dépasse le fond de 10 dB. Rend (niveau au départ, dB par seconde, instants utiles)."""
    L = 10 * np.log10(median_filter(E, 7, mode='nearest') + 1e-20); sous = np.flatnonzero(L[debut:] < 10 * np.log10(fond + 1e-20) + 10); n = debut + (int(sous[0]) if len(sous) else len(L) - debut)
    if n - debut < 8: return None
    t = np.arange(debut, n) * pas_s; p, a = np.polyfit(t, L[debut:n], 1)
    return (a, min(p, -1e-3), n - debut)

def reponse(x, k, duree_s, coupe_bas=90., raccourci=1., sr=SR, fond='avant'):
    """x : enregistrement (n, voies), k : échantillon du coup, avec au moins 0,6 s de calme avant lui, ou après l'écho si fond vaut « fin ».
    raccourci : 0,5 divise par deux la durée de l'écho dans chaque bande, pour un lieu plus petit de même matière.
    Rend la réponse du lieu (n, voies), écho seul, d'énergie 1 par voie en moyenne, et la durée d'écho de chaque bande (s, pour 60 dB)."""
    x = sosfiltfilt(butter(4, coupe_bas, 'highpass', fs=sr, output='sos'), x, axis=0); n = int(duree_s * sr); calme = x[-int(.5 * sr):] if fond == 'fin' else x[max(0, k - sr):max(0, k - int(.05 * sr))]
    assert len(calme) >= sr // 2 and (fond != 'fin' or len(x) - k >= sr), 'pas assez de calme avant le coup'
    h = x[k:k + n]; h = np.pad(h, ((0, n - len(h)), (0, 0))); f, _, B = stft(calme, sr, nperseg=TAILLE, noverlap=TAILLE - PAS, axis=0, boundary=None, padded=False); bruit = par_bandes((np.abs(B) ** 2).mean(axis=1), f).mean(axis=1)
    _, _, H = stft(h, sr, nperseg=TAILLE, noverlap=TAILLE - PAS, axis=0); E = par_bandes((np.abs(H) ** 2).mean(axis=1), f); G = np.zeros_like(E); rt = {}; t = np.arange(E.shape[1]) * PAS / sr
    for i, b in enumerate(BANDES):
        d = decroissance(E[i], bruit[i], PAS / sr)
        if d is None: continue                       # bande noyée dans le bruit : elle ne donne rien
        a, p, _ = d; rt[round(float(b))] = round(float(-60 / p * raccourci), 2); cible = 10 ** ((a + p * t) / 10)
        G[i] = np.sqrt(np.minimum(1., cible / (E[i] + 1e-20)) * 10 ** (p * t * (1 / raccourci - 1) / 10) / 10 ** ((a + p * .05) / 10))
    lf = np.log2(np.maximum(f, 1.)); g = np.stack([np.interp(lf, np.log2(BANDES), G[:, j], left=0., right=0.) for j in range(G.shape[1])], axis=1)
    _, y = istft(H * g[:, None, :], sr, nperseg=TAILLE, noverlap=TAILLE - PAS, time_axis=-1, freq_axis=0); y = (y.T if y.shape[0] == x.shape[1] else y)[:n]
    m = int(.003 * sr); y[:m] *= (.5 - .5 * np.cos(np.pi * np.arange(m) / m))[:, None]      # le son direct vient de la prise sèche
    return y / np.sqrt((y ** 2).sum(axis=0).mean()), rt

def coup(x, sr=SR, autour=None):
    """Échantillon où le coup démarre : premier dépassement de -14 dB sous la crête, à 60 ms près de l'instant annoncé."""
    a, b = (0, len(x)) if autour is None else (max(0, autour - int(.06 * sr)), autour + int(.06 * sr)); m = np.abs(x[a:b]).max(axis=1); return a + int(np.flatnonzero(m > .2 * m.max())[0])

_lieux = {}
def mesurer(source, impact, l):
    from boucler import passage
    duree = l.get('duree_s', 9.); x, d, _ = passage(RACINE / source, impact, duree, marge=1.3); return reponse(x, coup(x, autour=d), duree, l.get('coupe_bas', 90.), l.get('raccourci', 1.), fond=l.get('fond', 'avant'))

def lieu(l):
    c = json.dumps(l, sort_keys=True)
    if c not in _lieux:
        h, rt = mesurer(l['source'], l['impact'], l)
        if l.get('droite'): h = np.stack([h[:, 0], mesurer(*l['droite'], l)[0][:, 0]], axis=1)      # deux prises du même lieu : un vrai espace, pas un mono doublé
        _lieux[c] = h, rt
    return _lieux[c]

def resonner(sec, h, echo_db, n):
    """sec (n, 1) : prise sèche. Rend n échantillons, en autant de voies que le lieu."""
    y = np.zeros((n, h.shape[1])); m = min(n, len(sec)); y[:m] += sec[:m, :1]; g = 10 ** (echo_db / 20)
    for v in range(h.shape[1]): w = fftconvolve(sec[:, 0], h[:, v])[:n]; y[:len(w), v] += g * w
    return y

def faire(l):
    h, rt = lieu(l['lieu']); n = int(l['duree_s'] * SR)
    if 'source' not in l: y = h[:n].copy()
    else: sec = traiter({**l, 'canaux': 1, 'sortie_ms': l.get('sortie_sec_ms', 30)}); y = resonner(sec if sec.shape[1] == 1 else sec.mean(axis=1, keepdims=True), h, l.get('echo_db', 0.), n)
    return fondus(y, l.get('entree_ms', 1) if 'source' in l else 0, l.get('sortie_ms', 1500)), rt

def main():
    recette, sortie, catalogue = [pathlib.Path(p) for p in sys.argv[1:4]]; L = json.loads(recette.read_text(encoding='utf-8')); sortie.mkdir(parents=True, exist_ok=True); F = collections.defaultdict(list); fiches = []
    for l in L: x, rt = faire(l); F[re.sub(r'_\d+$', '', l['nom'])].append((l, x, rt, sonie.courte(x), sonie.crete_vraie(x)))
    for f, G in F.items():
        cible = min(s + (PLAFOND - c) for *_, s, c in G)
        for l, x, rt, s, c in G:
            g = cible - s; y = x * 10 ** (g / 20); p = sortie / (l['nom'] + '.wav'); assert np.abs(y).max() < 1; sf.write(str(p), y, SR, subtype='PCM_24'); e = l['lieu']; echo = {**provenance(e['source']), 'extrait_s': [e['impact'], round(e['impact'] + e.get('duree_s', 9.), 2)], 'role': 'écho du lieu', 'niveau_db': l.get('echo_db', 0)}
            duree = {b: rt[b] for b in (250, 500, 1000, 2000, 4000) if b in rt}; lieu_dit = f"écho de {e['nom']}, mesuré sur un coup bref de la prise et prolongé sous son bruit de fond{', puis raccourci à ' + str(round(100 * e['raccourci'])) + ' %' if e.get('raccourci', 1) != 1 else ''} ; durée d'écho en secondes par fréquence : {', '.join(f'{b} Hz {d}' for b, d in duree.items())}"
            tete = {'nom': p.name, 'famille': f, 'geste': l['geste'], 'duree_s': round(len(y) / SR, 3), 'canaux': y.shape[1]}; mesure = {'gain_db': round(g, 2), 'sonie_100ms': round(sonie.courte(y), 2), 'crete_dbtp': round(c + g, 2)}
            if 'source' not in l: fiches.append({**tete, 'extrait_s': echo['extrait_s'], **mesure, 'traitement': [lieu_dit, 'timbre du coup retiré'], **{k: v for k, v in echo.items() if k not in ('role', 'niveau_db', 'extrait_s')}}); continue
            sec = {**provenance(l['source']), 'extrait_s': [l['debut'], l['fin']], 'role': 'prise sèche', 'niveau_db': 0}
            fiches.append({**tete, 'extrait_s': sec['extrait_s'], **mesure, 'traitement': ['montage : une vraie prise placée dans l’écho d’un vrai lieu', lieu_dit] + [f"{q['role']} : {q['titre']}, {q['auteur']}, {q['licence']}, {q['extrait_s'][0]} à {q['extrait_s'][1]} s" for q in (sec, echo)], **{k: v for k, v in sec.items() if k not in ('role', 'niveau_db', 'extrait_s')}, 'couches': [sec, echo]})
    catalogue.write_text(json.dumps(fiches, ensure_ascii=False, indent=1), encoding='utf-8'); print(len(fiches), 'sons écrits')

if __name__ == '__main__': main()
