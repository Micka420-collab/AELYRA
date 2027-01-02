"""Prépare la page d'écoute : pour chaque famille, une bande légère, son image et ses crédits.

Usage : python -I preparer.py <dossier des sons rangés> <sortie> [lieu-famille…]
AELYRA_PAGE_MUSIQUE peut donner l'adresse de la page où s'écoute la musique : elle est privée, donc jamais écrite ici.

Une famille tient dans un seul MP3 : ses prises se suivent, séparées par du silence, et l'image suit la même horloge.
Un seul gain par famille, jamais par prise : rien n'est compressé ni limité, on entend le son tel qu'il est rangé.
Une boucle est écrite avec un quart de seconde de plus devant et derrière. Comme elle est périodique, la page peut
tourner de « marge » à « marge + durée » sans raccord, quel que soit le retard que le décodeur MP3 du téléphone ajoute.
"""
import concurrent.futures as cf, html, itertools, json, os, pathlib, re, subprocess, sys

import numpy as np
import soundfile as sf
import soxr
from scipy.signal import butter, sosfiltfilt, spectrogram

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / 'outils'))
from sonie import SR, courte, crete_vraie, integree  # noqa: E402

RECUEILS = {'vocalset': 'VocalSet'}        # un recueil dont la page est la même pour toutes les prises
OBLIGATOIRES = ('CC-BY-3.0', 'CC-BY-4.0')
TETE, QUEUE, BORD = .12, .30, .25          # silence avant la première prise, après la dernière ; débord d'une boucle
CRETE, FORT, FOND = -1., -11., -19.        # crête vraie, sonie des coups sur 100 ms, sonie intégrée des boucles
# Couleurs de l'image, du silence au plus fort : la nuit du port, puis la lampe.
TEINTES = [(0, (11, 32, 31)), (.30, (19, 62, 57)), (.55, (62, 133, 113)), (.76, (243, 181, 98)), (.92, (255, 236, 196)), (1, (255, 250, 238))]


def definitions():
    return verifier(json.loads((ICI / 'familles.json').read_text(encoding='utf-8'))['lieux'])


def repartir(lieu, sons):
    """Chaque son rangé va à une famille de la page et une seule ; un son oublié ou une famille vide arrête tout.
    « hors » nomme, avec sa raison, ce qui est rangé mais ne s'écoute pas.
    « reunit » fait entendre plusieurs familles sur une ligne, à tour de rôle : une inspiration, une expiration, puis les suivantes."""
    prefixe, hors = lieu.get('prefixe', ''), set(lieu.get('hors', {}))
    noms = [n for f in lieu['familles'] for n in f.get('reunit', [f['id']])] + sorted(hors)
    if len(set(noms)) != len(noms):
        raise SystemExit(f"{lieu['id']} : une famille est demandée deux fois")
    trouves = {k: [] for k in noms}
    for s in sons:
        nom = pathlib.Path(s['fichier']).stem.removeprefix(prefixe)
        cle = next((k for k in (nom, s.get('famille', '').removeprefix(prefixe), re.sub(r'_\d+$', '', nom)) if k in trouves), None)
        if cle is None:
            raise SystemExit(f"{lieu['id']} : {s['fichier']} n'a pas de famille sur la page")
        trouves[cle].append(s)
    if vides := [k for k, v in trouves.items() if not v]:
        raise SystemExit(f"{lieu['id']} : familles sans aucun son : {', '.join(vides)}")
    return {f['id']: [s for tour in itertools.zip_longest(*(trouves[n] for n in f.get('reunit', [f['id']]))) for s in tour if s] for f in lieu['familles']}


def partager(lieux, catalogues):
    """Des lieux peuvent puiser dans le même dossier : ensemble, ils doivent le vider. Rend, pour chaque lieu, les sons de ses familles."""
    parts = {}
    for dossier in dict.fromkeys(l['dossier'] for l in lieux if 'dossier' in l):
        la = [l for l in lieux if l.get('dossier') == dossier]
        tout = {**la[0], 'id': ' et '.join(l['id'] for l in la), 'familles': [f for l in la for f in l['familles']], 'hors': {k: v for l in la for k, v in l.get('hors', {}).items()}}
        if len({l.get('prefixe', '') for l in la}) > 1 or len({f['id'] for f in tout['familles']}) != len(tout['familles']):
            raise SystemExit(f"{tout['id']} : même dossier, mais un préfixe différent ou une famille en double")
        sons = repartir(tout, catalogues(dossier))
        parts |= {l['id']: {f['id']: sons[f['id']] for f in l['familles']} for l in la}
    return parts


def verifier(lieux):
    """Un lieu « reprend » est une courte liste de sons qui vivent ailleurs : chacun doit exister, une seule fois."""
    connus = [f"{l['id']}-{f['id']}" for l in lieux for f in l.get('familles', [])]
    if len(set(connus)) != len(connus):
        raise SystemExit('deux familles portent le même nom')
    for l in lieux:
        if 'reprend' in l and (len(set(l['reprend'])) != len(l['reprend']) or not set(l['reprend']) <= set(connus)):
            raise SystemExit(f"{l['id']} : reprend un son inconnu ou deux fois le même")
    return lieux


def lire(chemin, extrait=None, coupe_bas=None):
    with sf.SoundFile(str(chemin)) as f:
        sr = f.samplerate
        if extrait:
            f.seek(int(extrait[0] * sr))
        x = f.read(int((extrait[1] - extrait[0]) * sr) if extrait else -1, dtype='float64', always_2d=True)
    if sr != SR:
        x = soxr.resample(x, sr, SR, quality='VHQ')
    if coupe_bas:
        x = sosfiltfilt(butter(4, coupe_bas, 'high', fs=SR, output='sos'), x, axis=0)
    if extrait:                                    # un extrait commence et finit en douceur, l'original reste entier
        for n, sens in ((int(.03 * SR), 1), (int(.9 * SR), -1)):
            x[::sens][:n] *= np.sin(np.linspace(0, np.pi / 2, n))[:, None] ** 2
    return x


def gain_de(prises, boucle):
    """Le même gain pour toute la famille : les écarts entre les prises sont ceux du jeu."""
    sonie = max((integree if boucle or len(p) > 12 * SR else courte)(p) for p in prises)
    cible = FOND if boucle or max(map(len, prises)) > 12 * SR else FORT
    return float(min(cible - sonie, CRETE - max(crete_vraie(p) for p in prises)))


def assembler(prises, boucle):
    """Rend la bande et la place de chaque prise, en secondes : [[début, durée], …]."""
    voies = max(p.shape[1] for p in prises)
    prises = [p if p.shape[1] == voies else np.repeat(p, voies, axis=1) for p in prises]
    if boucle:
        x, n = prises[0], int(BORD * SR)
        return np.concatenate([x[-n:], x, x[:n]]), [[BORD, round(len(x) / SR, 4)]]
    vide = .34 if max(map(len, prises)) < .6 * SR else .5
    morceaux, places, t = [np.zeros((int(TETE * SR), voies))], [], int(TETE * SR)
    for i, p in enumerate(prises):
        places.append([round(t / SR, 4), round(len(p) / SR, 4)])
        blanc = np.zeros((int((vide if i < len(prises) - 1 else QUEUE) * SR), voies))
        morceaux += [p, blanc]
        t += len(p) + len(blanc)
    return np.concatenate(morceaux), places


def dessiner(x, colonnes, lignes=300):
    """Le spectre du son dans le temps : grave en bas, aigu en haut, 45 Hz à 18 kHz sur une échelle de notes."""
    m = x.mean(axis=1)
    n = 2048 if len(m) > 4 * SR else 1024
    pas = max(1, len(m) // (colonnes * 2))
    f, _, s = spectrogram(np.pad(m, n // 2), SR, 'hann', n, n - min(pas, n), nfft=8192, mode='psd')
    db = 10 * np.log10(s + 1e-13) + 3 * np.log2(np.maximum(f, 20) / 1000)[:, None]      # +3 dB par octave, comme l'oreille les équilibre
    t = np.linspace(0, db.shape[1] - 1, colonnes)
    bande = np.geomspace(18000, 45, lignes + 1)
    bas, haut = np.searchsorted(f, bande[1:]), np.searchsorted(f, bande[:-1])
    image = np.stack([db[a:max(a + 1, b)].max(axis=0) for a, b in zip(bas, haut)])
    image = np.maximum(image[:, np.floor(t).astype(int)], image[:, np.ceil(t).astype(int)])
    sommet = max(np.percentile(image, 99.7), np.median(image) + 27)      # un bruit continu reste dans les verts, un cri ressort
    v = np.clip((image - sommet + 58) / 58, 0, 1) ** 1.15
    reperes, teintes = zip(*TEINTES)
    return np.stack([np.interp(v, reperes, [c[k] for c in teintes]) for k in range(3)], axis=-1).astype(np.uint8)


def credits(sons):
    """Une ligne par prise d'origine, sans doublon : auteur, titre, licence, adresse de la licence, page."""
    vus = {}
    for s in sons:
        for q in [s, *s.get('couches', []), *s.get('autres_sources', [])]:
            if q.get('auteur'):
                c = [q['auteur'], RECUEILS.get(q.get('source')) or q.get('titre', ''), q['licence'], q['licence_url'], q['page']]
                vus[c[0], c[4]] = c
    return list(vus.values())


def faire(lieu, fam, sons, racine, sortie):
    nom = f"{lieu['id']}-{fam['id']}"
    if 'original' in fam:
        prises = [lire(racine / 'originaux' / fam['original'], fam['extrait'], fam.get('coupe_bas'))]
    else:
        prises = [lire(racine / lieu['dossier'] / s['fichier']) for s in sons]
    boucle = any(s.get('boucle') for s in sons)
    g = gain_de(prises, boucle)
    bande, places = assembler([p * 10 ** (g / 20) for p in prises], boucle)
    dits = credits(sons)
    mp3, image = sortie / 'son' / f'{nom}.mp3', sortie / 'vue' / f'{nom}.webp'
    brut = np.clip(bande, -1, 1).astype('<f4').tobytes()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', str(bande.shape[1]), '-i', '-', '-c:a', 'libmp3lame', '-q:a', '2',
                    '-metadata', f"title={fam['nom']}", '-metadata', 'artist=' + ', '.join(dict.fromkeys(d[0] for d in dits)),
                    '-metadata', 'copyright=' + ', '.join(dict.fromkeys(f'{d[2]} {d[3]}' for d in dits)), str(mp3)], input=brut, check=True)
    from PIL import Image
    vue = bande[int(BORD * SR):-int(BORD * SR)] if boucle else bande
    Image.fromarray(dessiner(vue, 1600 if len(vue) > 12 * SR else 1200)).save(image, quality=62, method=6)
    fiche = {'id': nom, 'nom': fam['nom'], 'ou': fam['ou'], 'prises': places, 'duree': round(len(bande) / SR, 3), 'octets': mp3.stat().st_size, 'credits': dits}
    if boucle:
        fiche['boucle'] = places[0][1]
    elif 'original' not in fam and (r := fam.get('rythme') or lieu.get('rythme')):
        fiche['rythme'] = r
    if 'avec' in fam:
        fiche['avec'] = fam['avec']
    if 'original' not in fam and len(sons) < fam.get('total', 0):
        fiche['total'] = fam['total']
    return fiche


def licence_courte(fiche):
    """Les prises entières disent leur licence en toutes lettres ; la page garde le même sigle partout."""
    l = fiche['licence']
    sigle = {'CC0 1.0': 'CC0-1.0', 'CC BY 3.0': 'CC-BY-3.0', 'CC BY 4.0': 'CC-BY-4.0', 'Domaine public (PDM 1.0)': 'PDM-1.0'}.get(l)
    return {**fiche, 'licence': sigle or ('Domaine-public-NPS' if 'nps.gov' in fiche['licence_url'] + fiche['page'] else l)}


def main(racine, sortie, voulues):
    racine, sortie = pathlib.Path(racine), pathlib.Path(sortie)
    for d in ('son', 'vue'):
        (sortie / d).mkdir(parents=True, exist_ok=True)
    taches, lieux = [], []
    fiches, voulus = {}, definitions()
    parts = partager(voulus, lambda d: json.loads((racine / d / 'catalogue.json').read_text(encoding='utf-8'))['sons'])
    for lieu in voulus:
        lieux.append({k: lieu[k] for k in ('id', 'nom', 'invite', 'fond', 'reprend') if k in lieu})
        if 'reprend' in lieu:
            continue
        if 'dossier' in lieu:
            sons = parts[lieu['id']]
        else:
            sons = {}
            for fam in lieu['familles']:
                depot, _, fichier = fam['original'].partition('/')
                if depot not in fiches:
                    fiches[depot] = {x['fichier']: x for x in json.loads((racine / 'originaux' / depot / 'fiches.json').read_text(encoding='utf-8'))['fiches']}
                sons[fam['id']] = [licence_courte(fiches[depot][fichier])]
        for fam in lieu['familles']:
            l = sons[fam['id']]
            if 'garder' in fam:                    # quelques prises, réparties sur toute la famille
                fam['total'] = len(l)
                l = [l[int(i)] for i in np.linspace(0, len(l) - 1, fam['garder']).round()]
            taches.append((lieu, fam, l))
    ancien = sortie / 'donnees.json'
    gardees = {f['id']: f for x in json.loads(ancien.read_text(encoding='utf-8'))['lieux'] for f in x.get('familles', [])} if voulues and ancien.exists() else {}
    # sans préparation précédente, rien n'est gardé : tout est donc à faire
    a_faire = [t for t in taches if not voulues or (cle := f"{t[0]['id']}-{t[1]['id']}") in voulues or cle not in gardees]
    with cf.ProcessPoolExecutor() as ex:
        for f in ex.map(faire, *zip(*a_faire), [racine] * len(a_faire), [sortie] * len(a_faire)):
            gardees[f['id']] = f
    for x, lieu in zip(lieux, definitions()):
        if 'familles' in lieu:
            x['familles'] = [gardees[f"{lieu['id']}-{f['id']}"] for f in lieu['familles']]
    ancien.write_text(json.dumps({'marge': BORD, 'lieux': lieux}, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    composer(sortie)
    poids = sum(p.stat().st_size for d in ('son', 'vue') for p in (sortie / d).iterdir())
    print(f"{len(gardees)} familles, {sum(len(f['prises']) for f in gardees.values())} prises, {poids / 1e6:.1f} Mo, données {ancien.stat().st_size / 1e3:.0f} Ko")


def typographier(t):
    """Apostrophes courbes et espaces qui ne coupent pas une ligne devant « : » ou dans des guillemets."""
    t = t.replace("'", '’').replace('« ', '«\u00a0').replace(' »', '\u00a0»').replace(' :', '\u00a0:')
    return re.sub(r' ([;?!])', '\u00a0\\1', t)


def composer(sortie):
    """Place les données et les crédits obligatoires dans la page. Un « < » des données ne peut pas ouvrir une balise."""
    donnees = json.loads((sortie / 'donnees.json').read_text(encoding='utf-8'))
    dus = {}
    for x in donnees['lieux']:
        for f in x.get('familles', []):
            for auteur, titre, licence, url, page in f['credits']:
                if licence in OBLIGATOIRES:
                    dus.setdefault((auteur, licence, url), {})[page] = titre
    e = lambda t: html.escape(str(t), quote=True)
    musique = os.environ.get('AELYRA_PAGE_MUSIQUE', '')
    if musique and not musique.startswith('https://'):
        raise SystemExit('AELYRA_PAGE_MUSIQUE : une adresse https est attendue')
    musique = musique and f'  <p>La musique s’écoute sur sa propre page\u00a0: <a href="{e(musique)}">Musique d’AELYRA</a>.</p>'
    lignes = [f'<li><strong>{e(a)}</strong>, ' + ', '.join(f'<a href="{e(p)}">{e(t or p)}</a>' for p, t in sorted(pages.items()))
              + f', <a href="{e(u)}">{e(l.replace("-", " "))}</a></li>' for (a, l, u), pages in sorted(dus.items(), key=lambda q: q[0][0].lower())]
    page = (ICI / 'index.html').read_text(encoding='utf-8')
    corps, fin = page.index('<body>'), page.index('<script', page.index('<body>'))
    page = page[:corps] + re.sub(r'(?<=>)[^<]+(?=<)', lambda m: typographier(m[0]), page[corps:fin]) + page[fin:]
    for repere, valeur in (('/*DONNEES*/null', json.dumps(donnees, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')), ('<!--CREDITS-->', '\n'.join(lignes)), ('<!--MUSIQUE-->', musique)):
        if page.count(repere) != 1:
            raise SystemExit(f'index.html : le repère {repere} doit y être une seule fois')
        page = page.replace(repere, valeur)
    (sortie / 'index.html').write_text(page, encoding='utf-8')


if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2], set(sys.argv[3:]))
