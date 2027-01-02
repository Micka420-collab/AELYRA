"""Monte une scène sonore sur une ligne de temps à partir de vraies prises, sans toucher aux originaux.

Usage : python -I monter.py <recette.json> <dossier_sortie> <catalogue.json> [nom…]

Ligne : nom, geste, duree_s, pistes ; au besoin canaux (1 ou 2), entree_ms, sortie_ms, sonie (LUFS visés, pour une nappe longue), fondu (secondes : la fin rejoint le début, le son tourne en boucle), enroule (true : ce qui dépasse la fin revient au début ; un coup commencé à la fin s'éteint au début, et la boucle n'a aucun raccord).
Piste : source, debut, fin et les réglages de decouper.py, puis au besoin
  a          seconde où elle commence dans la scène ; role : ce qu'elle apporte
  niveau_db  sonie de ses 100 ms les plus fortes, face aux autres pistes
  courbe     [[seconde, dB], …] depuis le début de la piste, une fois ralentie ou accélérée
  vitesse    0.5 : lue deux fois plus lentement, donc une octave plus bas
  place      de -1 (gauche) à 1 (droite), ou [départ, arrivée]
  coupe_haut au-dessus de cette fréquence, le son s'éteint (Hz) ; pente_haut : 1 doucement, 4 net
  echo       {lieu, db, sec_db} : place la piste dans l'écho mesuré d'un vrai lieu (voir resonner.py)
  resonne    {partiels: [[Hz, dB, secondes pour tomber de 60 dB], …], db, sec_db} : la prise fait sonner un corps (une dalle, un masque, une coque) sur ces notes, aux niveaux écrits
  tenir      secondes : une voyelle ou une note trop courte est tenue jusque-là, en rejouant ce qui suit son attaque, calé sur sa période
  fele       de 0 à 1 : au-delà de cette part de sa crête, l'onde bute contre les bords de la fêlure, et grésille tant qu'elle est forte
Semis : « semis » {n, graine, de, jusqu, niveau_db, vitesse, place, coupe_haut, densite, ecart_s} et « prises » [[source, debut, fin], …] posent n passages tirés au sort.
  La graine est fixe : la même recette rend toujours la même scène. Plus un passage est faible, plus il est sourd, comme au loin.
"""
import bisect, collections, json, pathlib, random, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, soundfile as sf, soxr
from scipy.signal import butter, fftconvolve, sosfiltfilt
import sonie
from couches import poser
from decouper import traiter, fondus, SR, PLAFOND
from provenance import provenance

REGLAGES = ('coupe_bas', 'souffle', 'sans_raies', 'loin_m', 'queue_grave', 'entree_ms', 'sortie_ms', 'seuil_db', 'caler')

def entre(h, v):
    """Une valeur fixe, ou un tirage entre deux bornes."""
    return h.uniform(*v) if isinstance(v, (list, tuple)) else v

def instants(h, s):
    """n instants entre « de » et « jusqu » : au hasard, ou selon une densité [[seconde, poids], …], jamais à moins d'« ecart_s » l'un de l'autre."""
    a, b = s['de'], s['jusqu']; D = s.get('densite') or [[a, 1], [b, 1]]; T = np.linspace(a, b, 2001); C = np.cumsum(np.interp(T, *zip(*D))); C = C / C[-1]; pris, essais = [], 0
    while len(pris) < s['n']:
        t = float(np.interp(h.random(), C, T)); essais += 1
        if essais > 400 * s['n']: raise ValueError(f"{s['n']} passages ne tiennent pas entre {a} et {b} s avec {s.get('ecart_s')} s d'écart")
        k = bisect.bisect(pris, t)
        if all(abs(t - pris[j]) >= s.get('ecart_s', 0) for j in (k - 1, k) if 0 <= j < len(pris)): pris.insert(k, t)
    return pris

def semer(p):
    """Étend un semis en pistes simples. Deux passages qui se suivent ne viennent jamais de la même prise quand il y en a plusieurs."""
    s = p['semis']; h = random.Random(s['graine']); lot, L, avant = [], [], None
    for t in instants(h, s):
        if not lot: lot = h.sample(p['prises'], len(p['prises']))
        k = next((i for i, q in enumerate(lot) if q[0] != avant), 0); source, debut, fin = lot.pop(k); avant = source
        n = entre(h, s.get('niveau_db', 0)); q = dict(source=source, debut=debut, fin=fin, a=t, niveau_db=n, role=p.get('role'), **{c: p[c] for c in REGLAGES if c in p})
        if 'vitesse' in s: q['vitesse'] = entre(h, s['vitesse'])
        if 'place' in s: q['place'] = entre(h, s['place'])
        if 'coupe_haut' in s:      # du plus sourd au plus clair, dans le même ordre que les niveaux
            bas, haut = s['coupe_haut'] if isinstance(s['coupe_haut'], (list, tuple)) else (s['coupe_haut'],) * 2; lo, hi = s['niveau_db'] if isinstance(s.get('niveau_db'), (list, tuple)) else (n, n)
            q['coupe_haut'] = bas * (haut / bas) ** ((n - lo) / (hi - lo) if hi > lo else 1)
        for c in ('echo', 'courbe', 'resonne', 'pente_haut'):
            if c in p: q[c] = p[c]
        L.append(q)
    return L

def pistes(l): return [q for p in l['pistes'] for q in (semer(p) if 'semis' in p else [p])]

def corps(x, r):
    """La prise x fait sonner un corps accordé : chaque note culmine au niveau écrit, même si la prise est faible à cette hauteur, puis s'éteint à son rythme.
    Le contact compte dans ce sommet : après un coup très mou (2 ms et plus), une note aiguë résonne donc un peu sous le niveau écrit."""
    t = np.arange(int(max(d for *_, d in r['partiels']) * SR)) / SR; y = np.zeros(len(x) + len(t) - 1)
    for hz, n, d in r['partiels']:
        z = fftconvolve(x, np.exp(-6.9078 * t / d) * np.sin(2 * np.pi * hz * t)); y += z * 10 ** (n / 20) / (np.abs(z).max() + 1e-12)
    return y * np.sqrt((x ** 2).sum() / (y ** 2).sum())

def feler(x, seuil):
    """Un seul côté de l'onde bute : les partiels se mélangent et la cloche sonne comme une casserole, puis se calme en s'éteignant. Le décalage que cela laisse est retiré."""
    if not 0 < seuil <= 1: raise ValueError(f'fêlure hors de 0 à 1 : {seuil}')
    return sosfiltfilt(butter(2, 40, 'highpass', fs=SR, output='sos'), np.minimum(x, seuil * np.abs(x).max()))

def tenir(x, duree_s, raccord_s=.035, sortie_s=.05):
    """Tient une voyelle : la suite reprend après l'attaque, là où l'onde ressemble le plus à celle qu'elle prolonge, et à la même force.
    La pente de la prise continue donc : une voix qui baisse baisse encore. C'est ce qu'il faut pour finir une syllabe, pas pour tenir une note des secondes."""
    n, k = int(duree_s * SR), int(raccord_s * SR); q = x[len(x) // 3:]; m = np.linspace(0, 1, k); jeu = min(SR // 70, (len(q) - k) // 2)
    if jeu < 1 or n <= 0: raise ValueError(f'prise trop courte pour être tenue : {len(x) / SR:.3f} s')
    while len(x) < n:
        fin = x[-k:]; d = max(range(jeu), key=lambda d: float(fin @ q[d:d + k]) / (np.linalg.norm(q[d:d + k]) + 1e-9)); g = np.linalg.norm(fin) / (np.linalg.norm(q[d:d + k]) + 1e-9)
        x = np.concatenate([x[:-k], fin * (1 - m) + g * q[d:d + k] * m, g * q[d + k:]])
    return fondus(x[:n, None], 0, sortie_s * 1000)[:, 0]

_prets = {}
def sec(p):
    """La prise nettoyée, ralentie ou accélérée, filtrée, mise à son niveau : un son mono."""
    c = json.dumps([p['source'], p['debut'], p['fin'], {k: p[k] for k in REGLAGES if k in p}], sort_keys=True)
    if c not in _prets: x = traiter({'seuil_db': 30, **p, 'canaux': 1}); _prets[c] = x[:, 0] if x.shape[1] == 1 else x.mean(axis=1)
    x = _prets[c]
    if p.get('tenir'): x = tenir(x, p['tenir'])
    if p.get('vitesse', 1) != 1: x = soxr.resample(x, SR * p['vitesse'], SR, quality='VHQ')
    if p.get('fele'): x = feler(x, p['fele'])
    if p.get('resonne'): r = p['resonne']; y = corps(x, r) * 10 ** (r.get('db', 0) / 20); y[:len(x)] += x * 10 ** (r.get('sec_db', 0) / 20); x = y
    if p.get('coupe_haut'): x = sosfiltfilt(butter(p.get('pente_haut', 1), min(p['coupe_haut'], 23000), 'lowpass', fs=SR, output='sos'), x)
    x = x * 10 ** ((-23 + p.get('niveau_db', 0) - sonie.courte(x[:, None])) / 20)
    if p.get('courbe'): t, v = zip(*p['courbe']); x = x * 10 ** (np.interp(np.arange(len(x)) / SR, t, v) / 20)
    return x

def placer(x, place):
    if not isinstance(place, (list, tuple)): return poser(x[:, None], place)
    if not all(-1 <= v <= 1 for v in place): raise ValueError(f'place hors de l’image : {place}')
    a = (np.linspace(*place, len(x)) + 1) * np.pi / 4; return x[:, None] * np.stack([np.cos(a), np.sin(a)], axis=1)

def monter(l):
    L = pistes(l); voies = l.get('canaux', 2 if any('place' in p for p in L) else 1); f = l.get('fondu', 0); N = int(round((l['duree_s'] + f) * SR)); tour = bool(l.get('enroule')); y = np.zeros((N, voies))
    if tour and f: raise ValueError(f"{l['nom']} : une boucle est fondue ou enroulée, pas les deux")
    for p in L:
        x = sec(p); a = int(round(p.get('a', 0) * SR))
        if a < 0 or a >= N: raise ValueError(f"{l['nom']} : une piste commence hors de la scène ({p.get('a')} s)")
        if p.get('echo'):
            from resonner import lieu
            e = p['echo']; h, _ = lieu(e['lieu']); h = h if voies == 2 and h.shape[1] == 2 else np.repeat(h[:, :1], voies, axis=1)
            w = np.stack([fftconvolve(x, h[:, v]) for v in range(voies)], axis=1) * 10 ** (e['db'] / 20); d = (placer(x, p.get('place', 0)) if voies == 2 else x[:, None]) * 10 ** (e.get('sec_db', 0) / 20); w[:len(d)] += d; x = w
        elif voies == 2: x = placer(x, p.get('place', 0))
        else: x = x[:, None]
        if tour:
            for k in range(0, a + len(x), N): d = max(0, k - a); m = x[d:k + N - a]; y[a + d - k:a + d - k + len(m)] += m
        else: n = min(len(x), N - a); y[a:a + n] += x[:n]
    if tour: return y
    if f:
        from boucler import boucle
        return boucle(y, N - int(round(f * SR)), int(round(f * SR)))
    return fondus(y, l.get('entree_ms', 1), l.get('sortie_ms', 50))

def citer(l):
    """Chaque passage utilisé une fois, avec sa source ; « nombre » dit combien de fois la scène l'emploie."""
    V = collections.OrderedDict()
    for p in pistes(l):
        c = (p['source'], p['debut'], p['fin'], p.get('role'))
        if c in V: V[c]['nombre'] = V[c].get('nombre', 1) + 1; continue
        V[c] = {**provenance(p['source']), 'extrait_s': [p['debut'], p['fin']], 'role': p.get('role'), 'niveau_db': round(p.get('niveau_db', 0), 1), **({'vitesse': round(p['vitesse'], 3)} if 'vitesse' in p else {})}
    return list(V.values())

def raconter(l, P):
    """Le montage en clair, une ligne par rôle."""
    R = collections.OrderedDict()
    for q in P: R.setdefault(q['role'] or 'prise', []).append(q)
    L = [f"montage : {len(pistes(l))} passages de {len({(q['page'], q.get('fichier_source')) for q in P})} vraies prises"]
    for r, G in R.items():
        qui = sorted({f"{q['titre']}, {q['auteur']}, {q['licence']}" for q in G}); v = sorted({q['vitesse'] for q in G if q.get('vitesse', 1) != 1})
        L.append(f"{r} : {' ; '.join(qui)}" + (f", lu {v[0]} fois la vitesse" if len(v) == 1 else f", lus de {v[0]} à {v[-1]} fois la vitesse" if v else ''))
    raies = sorted({hz for p in pistes(l) for hz in p.get('sans_raies', ())}); L += [f"raies retirées : {', '.join(map(str, raies))} Hz"] if raies else []
    lieux = sorted({p['echo']['lieu']['nom'] for p in pistes(l) if p.get('echo')}); return L + [f'écho mesuré : {n}' for n in lieux] + ([f"raccord fondu sur {l['fondu']} s"] if l.get('fondu') else []) + (['ce qui dépasse la fin revient au début'] if l.get('enroule') else [])

def main():
    recette, sortie, catalogue = [pathlib.Path(p) for p in sys.argv[1:4]]; L = json.loads(recette.read_text(encoding='utf-8')); noms = [l['nom'] for l in L]; seuls = set(sys.argv[4:]); sortie.mkdir(parents=True, exist_ok=True)
    if len(set(noms)) != len(noms) or not all(re.fullmatch(r'[a-z0-9_]+', n) for n in noms): raise SystemExit('nom en double, ou nom avec autre chose que des minuscules, des chiffres et « _ »')
    F = collections.defaultdict(list); fiches = []
    for l in L:
        if seuls and re.sub(r'_\d+$', '', l['nom']) not in seuls: continue
        x = monter(l); F[re.sub(r'_\d+$', '', l['nom'])].append((l, x, sonie.courte(x), sonie.crete_vraie(x)))
    for f, G in F.items():
        cible = min(s + (PLAFOND - c) for _, _, s, c in G)       # la variante la plus pointue fixe la sonie commune
        for l, x, s, c in G:
            g = min(l['sonie'] - sonie.integree(x), PLAFOND - c) if 'sonie' in l else cible - s; y = x * 10 ** (g / 20); p = sortie / (l['nom'] + '.wav'); assert np.abs(y).max() < 1; sf.write(str(p), y, SR, subtype='PCM_24'); P = citer(l); A = P[0]
            fiches.append({'nom': p.name, 'famille': f, 'geste': l['geste'], **({'boucle': True} if l.get('fondu') or l.get('enroule') else {}), 'duree_s': round(len(y) / SR, 3), 'canaux': y.shape[1], 'extrait_s': A['extrait_s'], 'gain_db': round(g, 2), 'sonie_100ms': round(sonie.courte(y), 2),
                           'crete_dbtp': round(c + g, 2), **({'sonie_lufs': round(sonie.integree(y), 2)} if 'sonie' in l else {}), 'traitement': raconter(l, P), **{k: v for k, v in A.items() if k not in ('role', 'niveau_db', 'extrait_s', 'vitesse', 'nombre')}, **({'couches': P} if len(P) > 1 else {})})
    if seuls and catalogue.exists():      # une famille refaite remplace l'ancienne, les autres fiches restent
        ordre = {n + '.wav': k for k, n in enumerate(noms)}; neufs = {x['nom'] for x in fiches}; fiches = sorted([x for x in json.loads(catalogue.read_text(encoding='utf-8')) if x['nom'] in ordre and x['nom'] not in neufs] + fiches, key=lambda x: ordre[x['nom']])
    catalogue.write_text(json.dumps(fiches, ensure_ascii=False, indent=1), encoding='utf-8'); print(len(fiches), 'sons au catalogue')

if __name__ == '__main__': main()
