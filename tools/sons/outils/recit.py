"""Des scènes à écouter les yeux fermés : pose des sons déjà rangés sur une ligne de temps.

Usage : python -I recit.py <recette.json> <racine> <dossier_sortie> <catalogue.json> [nom…]

racine : le dossier qui contient « sons/ » et « musique/ ». Une scène : nom, geste, duree_s et pistes. Une piste :
  son        le fichier, depuis la racine
  a          instant où il part (s)
  fort       son passage le plus fort (LUFS, sur 100 ms) : on règle ce que l'on entend, pas un gain
  place      -1 à gauche, 1 à droite
  de, tenir  début lu et durée tenue (s) ; une boucle tourne aussi longtemps qu'on la tient
  monte, baisse  fondus (s) ; loin_hz : au-dessus, le son s'éteint doucement, comme de loin
  lieu       {db, …} : l'écho mesuré d'un vrai lieu, décrit comme dans resonner.py
  d_apres    pour un son qui n'est pas dans sons/ : les sons de sons/ dont il est fait, pour les crédits
Ces scènes servent à écouter et à choisir. Dans le jeu, c'est le moteur qui joue chaque son.
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, soundfile as sf
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import butter, sosfiltfilt
import sonie

SR, CIBLE, PLAFOND, RETENUE = sonie.SR, -20., -1., 6.     # RETENUE : de combien un choc peut être retenu (dB), pour que les passages doux s'entendent sur un téléphone
ORIGINE = ('sha256_original', 'original', 'source', 'titre', 'auteur', 'licence', 'licence_url', 'preuve_cc0', 'page', 'archive', 'url', 'fichier_source', 'date')

def chemin(racine, son):
    q = pathlib.PurePosixPath(son)
    if q.is_absolute() or '..' in q.parts: raise ValueError(f'chemin refusé : {son}')
    return racine / q

def lire(racine, p):
    """Le passage demandé, en (n, voies). Une piste tenue plus longtemps que son fichier tourne sur elle-même."""
    x, sr = sf.read(str(chemin(racine, p['son'])), always_2d=True); assert sr == SR, f"{p['son']} : {sr} Hz"
    d = int(p.get('de', 0) * SR); n = int(p['tenir'] * SR) if 'tenir' in p else len(x) - d
    return x[np.arange(d, d + n) % len(x)]

def poser(x, place):
    """Deux voies, à puissance égale ; un son déjà stéréo garde sa largeur et penche seulement."""
    if x.shape[1] == 1: a = (place + 1) * np.pi / 4; return x * [[np.cos(a) * 2 ** .5, np.sin(a) * 2 ** .5]]
    return x * [[min(1., 1 - place), min(1., 1 + place)]]

def piste(racine, p, lieux=None):
    x = lire(racine, p).astype(float); g = 10 ** ((p['fort'] - sonie.courte(x)) / 20)
    if p.get('loin_hz'): x = sosfiltfilt(butter(1, p['loin_hz'], 'lowpass', fs=SR, output='sos'), x, axis=0); g = 10 ** ((p['fort'] - sonie.courte(x)) / 20)
    for cle, sens in (('monte', 1), ('baisse', -1)):
        if (n := min(len(x), int(p.get(cle, 0) * SR))): x[::sens][:n] *= np.sin(np.linspace(0, np.pi / 2, n))[:, None] ** 2
    x = poser(x * g, p.get('place', 0))
    if l := p.get('lieu'):
        from resonner import lieu, resonner
        h, _ = (lieux or lieu)({k: v for k, v in l.items() if k != 'db'}); s = x.mean(axis=1, keepdims=True); e = resonner(s, h, l['db'], len(x) + len(h)); e[:len(s)] -= s
        x = np.pad(x, ((0, len(h)), (0, 0))) + (e if e.shape[1] == 2 else np.repeat(e, 2, axis=1))
    return x

def retenir(y, crete, pas=48, avance=4, retour_s=.15):
    """Abaisse les crêtes au-dessus de « crete » : le niveau descend quelques millisecondes avant le choc et remonte doucement après. Ce qui est dessous ne change pas."""
    n = -(-len(y) // pas); m = np.zeros(n * pas); m[:len(y)] = np.abs(y).max(axis=1); besoin = np.minimum(1, crete / np.maximum(m.reshape(n, pas).max(axis=1), 1e-9))
    g = minimum_filter1d(besoin, 2 * avance + 1); k = 1 - np.exp(-pas / SR / retour_s)
    for i in range(1, n): g[i] = min(g[i], g[i - 1] + (1 - g[i - 1]) * k)
    g = uniform_filter1d(g, 2 * avance - 1, mode='nearest'); return y * np.interp(np.arange(len(y)), (np.arange(n) + .5) * pas, g)[:, None]

def monter(scene, racine, lieux=None):
    """La scène en stéréo, près de la sonie visée, sans jamais dépasser la crête permise ni retenir un choc de plus de RETENUE."""
    y = np.zeros((int(scene['duree_s'] * SR), 2))
    for p in scene['pistes']:
        x, a = piste(racine, p, lieux), int(p['a'] * SR)
        if a >= len(y): raise ValueError(f"{scene['nom']} : {p['son']} part après la fin")
        x = x[:len(y) - a]; y[a:a + len(x)] += x
    n = int(.25 * SR); y[-n:] *= np.cos(np.linspace(0, np.pi / 2, n))[:, None] ** 2
    y = retenir(y * 10 ** (min(CIBLE - sonie.integree(y), PLAFOND + RETENUE - sonie.crete_vraie(y)) / 20), 10 ** ((PLAFOND - .3) / 20))
    return y * 10 ** (min(0., PLAFOND - sonie.crete_vraie(y)) / 20)

def origines(scene, racine):
    """Toutes les vraies prises entendues dans la scène, une fois chacune, d'après les catalogues des sons rangés."""
    vus, C = {}, {}
    for p in scene['pistes']:
        for s in p.get('d_apres', [p['son']]):
            d, _, f = s.removeprefix('sons/').partition('/')
            if d not in C: C[d] = {e['fichier']: e for e in json.loads((racine / 'sons' / d / 'catalogue.json').read_text(encoding='utf-8'))['sons']}
            e = C[d][f]
            for k in e.get('couches') or [e]: vus.setdefault((k['source'], k['original']), {**{c: k[c] for c in ORIGINE if k.get(c)}, 'role': f'entendue dans {s}'})
    return list(vus.values())

def main():
    recette, racine, sortie, catalogue = [pathlib.Path(a) for a in sys.argv[1:5]]; voulus = set(sys.argv[5:]); sortie.mkdir(parents=True, exist_ok=True)
    F = {f['nom']: f for f in json.loads(catalogue.read_text(encoding='utf-8'))} if catalogue.is_file() else {}; S = json.loads(recette.read_text(encoding='utf-8'))
    for s in S:
        if voulus and s['nom'] not in voulus: continue
        y = monter(s, racine); f = s['nom'] + '.wav'; sf.write(str(sortie / f), y, SR, subtype='PCM_24'); O = origines(s, racine)
        F[f] = {'nom': f, 'famille': s['nom'], 'geste': s['geste'], 'duree_s': round(len(y) / SR, 3), 'canaux': 2, 'sonie_lufs': round(sonie.integree(y), 2), 'crete_dbtp': round(sonie.crete_vraie(y), 2), 'traitement': [f"montage à écouter : {len(s['pistes'])} sons rangés posés sur une ligne de temps"] + [f"{p['a']} s : {p['son']}" for p in s['pistes']], **O[0], 'couches': O}
        print(f"{f:34} {len(y) / SR:5.1f} s  {F[f]['sonie_lufs']:6.1f} LUFS  crête {F[f]['crete_dbtp']:5.1f}  {len(O)} prises d'origine", flush=True)
    catalogue.write_text(json.dumps([F[s['nom'] + '.wav'] for s in S if s['nom'] + '.wav' in F], ensure_ascii=False, indent=1), encoding='utf-8')

if __name__ == '__main__': main()
