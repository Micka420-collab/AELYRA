"""Superpose deux vraies prises pour un même geste (cuir puis mailles), sans toucher aux originaux.

Usage : python -I couches.py <recette.json> <dossier_sortie> <catalogue.json>
Ligne : nom, geste, duree_s, sortie_ms, couches [{source, debut, fin, niveau_db, retard_ms, coupe_bas, coupe_haut, …}].
Chaque couche passe par decouper.traiter, est mise à la sonie demandée (niveau_db, relatif à la première), retardée puis ajoutée.
Le catalogue cite chaque prise : la première dans les champs habituels, les autres dans « couches ».
"""
import collections, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt
import sonie
from decouper import traiter, fondus, SR, PLAFOND
from provenance import provenance

def melanger(l):
    N = int(l['duree_s'] * SR); y = np.zeros((N, 1))
    for i, c in enumerate(l['couches']):
        x = traiter({**c, 'canaux': 1, 'seuil_db': c.get('seuil_db', 30)}); x = x if x.shape[1] == 1 else x.mean(axis=1, keepdims=True)
        if c.get('coupe_haut'): x = sosfiltfilt(butter(1, c['coupe_haut'], 'lowpass', fs=SR, output='sos'), x, axis=0)
        x = x * 10 ** ((-23 + c.get('niveau_db', 0) - sonie.courte(x)) / 20); a = int(c.get('retard_ms', 0) * SR / 1000); n = min(len(x), N - a); y[a:a + n] += x[:n]
    return fondus(y, l.get('entree_ms', 1), l.get('sortie_ms', 50))

def main():
    recette, sortie, catalogue = [pathlib.Path(p) for p in sys.argv[1:4]]; L = json.loads(recette.read_text(encoding='utf-8')); sortie.mkdir(parents=True, exist_ok=True); F = collections.defaultdict(list); fiches = []
    for l in L: x = melanger(l); F[re.sub(r'_\d+$', '', l['nom'])].append((l, x, sonie.courte(x), sonie.crete_vraie(x)))
    for f, G in F.items():
        cible = min(s + (PLAFOND - c) for _, _, s, c in G)
        for l, x, s, c in G:
            g = cible - s; y = x * 10 ** (g / 20); p = sortie / (l['nom'] + '.wav'); assert np.abs(y).max() < 1; sf.write(str(p), y, SR, subtype='PCM_24'); A, *B = l['couches']
            P = [{**provenance(k['source']), 'extrait_s': [k['debut'], k['fin']], 'role': k.get('role'), 'niveau_db': k.get('niveau_db', 0)} for k in l['couches']]
            fiches.append({'nom': p.name, 'famille': f, 'geste': l['geste'], 'duree_s': round(len(y) / SR, 3), 'canaux': 1, 'extrait_s': [A['debut'], A['fin']], 'gain_db': round(g, 2), 'sonie_100ms': round(sonie.courte(y), 2), 'crete_dbtp': round(c + g, 2),
                           'traitement': [f"{len(P)} vraies prises superposées", *(f"{q['role']} : {q['titre']}, {q['auteur']}, {q['licence']}, {q['extrait_s'][0]} à {q['extrait_s'][1]} s, {q['niveau_db']} dB" for q in P)], **{k: v for k, v in provenance(A['source']).items()}, 'couches': P})
    catalogue.write_text(json.dumps(fiches, ensure_ascii=False, indent=1), encoding='utf-8'); print(len(fiches), 'sons écrits')

if __name__ == '__main__': main()
