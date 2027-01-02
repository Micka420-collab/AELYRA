"""Range les sons préparés dans le dossier partagé : sons, catalogue, crédits, licences, originaux, empreintes.

Usage : python -I ranger.py <lots.json> <racine partagée> <lot>...

Chaque lot reçoit catalogue.json et ses sons ; sources/<source>/ reçoit les originaux de 16 Mo au
plus, leurs fiches et le texte de licence. Les plus longs restent cités par leur adresse, leur
empreinte et le passage utilisé. Un son déjà identique n'est pas réécrit.

Le dossier partagé ajoute lui-même à chaque fichier audio une marque d'origine C2PA (« fourni par
Claude »). On la laisse : le son ne change pas, mais l'empreinte du fichier oui. On compare donc les
sons eux-mêmes (sha256_son), et sceller.py relève ensuite l'empreinte des fichiers tels que rangés.
"""
import collections, datetime, json, pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import ATELIER, BRUT, RECETTES, RESEAU, TEXTES
from empreinte import sha, sha_son
from provenance import identifiant

LIC = RESEAU / 'lic'; MAX = 16_000_000
CODES = {'CC0-1.0': 'publicdomain_zero_1.0_legalcode.txt', 'CC-BY-3.0': 'licenses_by_3.0_legalcode.txt', 'CC-BY-4.0': 'licenses_by_4.0_legalcode.txt'}
PDM = """Public Domain Mark 1.0
https://creativecommons.org/publicdomain/mark/1.0/

Ce n'est pas une licence mais une étiquette : la personne qui publie l'enregistrement
déclare qu'il est libre de tout droit connu. Elle permet la copie, la modification et
l'usage commercial, sans crédit obligatoire. À la différence de CC0, elle ne contient
pas de renonciation écrite de l'auteur. Ici, l'étiquette a été posée par l'auteur de
l'enregistrement lui-même, sur sa propre page. Nous citons quand même chaque auteur.
"""
SOW = """Sound of Work: Blacksmith edition 1
Eero Yli-Vakkuri et Jesse Sipola, Ore.e Refineries, Helsinki et Turku, 22 mars 2017
https://archive.org/details/sow-blacksmith-ed1

Texte des auteurs, livré avec les sons :
"We grant you full right to perform, edit, share and remix these recordings any way
you see fit. You can use the material in commercial projects."

La page d'Internet Archive porte la mention Public Domain Mark 1.0. Les auteurs ont aussi
publié une grande partie de ces sons sous CC0 1.0 sur Freesound : quand le même son y
existe, le catalogue indique CC0-1.0 et l'adresse de cette page (preuve_cc0).
"""
IOWA = (TEXTES / 'permission-iowa.txt').read_text(encoding='utf-8')
NPS = (TEXTES / 'domaine-public-nps.txt').read_text(encoding='utf-8')
def texte(l): return PDM if l == 'PDM-1.0' else NPS if l == 'Domaine-public-NPS' else IOWA if l == 'Permission-Iowa-MIS' else f"{l}\n\n" + (LIC / CODES[l]).read_text(encoding='utf-8')
NOMS = {'bsd': 'Broad Sound Dataset, BSD35k-CS et BSD10k (sons de Freesound réunis par l\'université Pompeu Fabra), Zenodo 19187100 et 19868804', 'fsd50k': 'FSD50K (sons de Freesound réunis par l\'université Pompeu Fabra), Zenodo 4060432', 'sound-of-work-blacksmith': 'Sound of Work: Blacksmith edition 1, Internet Archive',
        'vcsl': 'VCSL, Versilian Community Sample Library, github.com/sgossner/VCSL',
        'designers-choice': "Designer's Choice, Nicholas A. Judy, Internet Archive", 'radio-aporee': 'Radio Aporee ::: Maps, Internet Archive', 'vocalset': 'VocalSet, Zenodo 1193957', 'iowa': 'University of Iowa Electronic Music Studios, Musical Instrument Samples', 'nps-yellowstone': 'Sonothèque du parc de Yellowstone, National Park Service', 'nps-parcs': 'Sonothèques des parcs nationaux américains, National Park Service',
        'mswc': 'Multilingual Spoken Words Corpus, MLCommons, d’après Mozilla Common Voice, huggingface.co/datasets/MLCommons/ml_spoken_words'}

CORR = json.loads((RECETTES / 'credits_corriges.json').read_text(encoding='utf-8'))
def corriger(x):
    """Ajoute le nom et la licence affichés aujourd'hui, sans effacer ceux du jour de la collecte."""
    c = CORR.get(pathlib.PurePosixPath(x.get('original', '')).stem) if x.get('source') == 'fsd50k' else None
    if c: x.update(c, credit_lu_le='2026-12-30', credit_lu_par='fil de relecture, page Freesound')
    return x

def nommer(x): x = corriger(x); x['auteur'] = x['auteur'].split('@')[0].strip(' !'); return x

def prises(e):
    """Les enregistrements qui composent un son : chaque couche d'un son superposé, sinon le son lui-même."""
    return e['couches'] if e.get('couches') else [e]

def poser(src, dst):
    if dst.exists() and sha_son(dst) == sha_son(src): return 0
    dst.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(src, dst); return 1

def ecrire(dst, texte):
    if dst.exists() and dst.read_text(encoding='utf-8') == texte: return 0
    dst.parent.mkdir(parents=True, exist_ok=True); dst.write_text(texte, encoding='utf-8'); return 1

def ranger(lot, R):
    d = R / lot['lot']; C = []; n = 0
    for cat, dos in zip(lot['catalogues'], lot['sons'], strict=True):  # strict : un dossier oublié arrête tout, au lieu de perdre des sons en silence
        for x in json.loads((ATELIER / cat).read_text(encoding='utf-8')):
            f = ATELIER / dos / x['nom']; x = nommer(dict(x))
            if x.get('couches'): x['couches'] = [nommer(dict(k)) for k in x['couches']]
            e = collections.OrderedDict(fichier=x.pop('nom'), usage=x.pop('usage', None) or x.pop('geste', None), sha256_son=sha_son(f), ecoute_humaine=False, ia_generative=False); x.pop('geste', None); e.update(x); C.append(e); n += poser(f, d / e['fichier'])
    ecrire(d / 'catalogue.json', json.dumps(dict(lot=lot['titre'], pour=lot['pour'], format='WAV 48 kHz 24 bits', prepare_le=datetime.datetime.now(datetime.timezone.utc).date().isoformat(), notes=lot.get('notes', []), sons=C), ensure_ascii=False, indent=1) + '\n')
    print(f"{lot['lot']:12} {len(C):3} sons, {n} copiés, {sum((d / e['fichier']).stat().st_size for e in C)/1e6:.1f} Mo")

def sources(R):
    """Un dossier par source : originaux légers, fiches, texte de licence, empreintes."""
    S = collections.defaultdict(dict)
    for c in sorted(R.glob('*/catalogue.json')):
        for e in json.loads(c.read_text(encoding='utf-8'))['sons']:
            for p in prises(e):
                f = S[p['source']].setdefault(p['original'], {k: p.get(k) for k in ('titre', 'auteur', 'licence', 'licence_url', 'preuve_cc0', 'page', 'archive', 'url', 'fichier_source', 'date', 'sha256_original') if p.get(k)} | {'sert_a': []})
                f['sert_a'].append({'fichier': f"{c.parent.name}/{e['fichier']}", 'extrait_s': p.get('extrait_s')})
    for s, F in S.items():
        d = R / 'sources' / s; H = 0; n = 0; noms = [pathlib.PurePosixPath(o).name for o in F]
        if len(set(noms)) != len(noms): raise SystemExit(f'{s} : deux originaux portent le même nom, {sorted({x for x in noms if noms.count(x) > 1})}')
        for o, f in sorted(F.items()):
            p = BRUT / o; f['octets'] = p.stat().st_size
            if f['octets'] <= MAX: q = pathlib.PurePosixPath(o).name; n += poser(p, d / 'originaux' / q); H += 1; f['copie'] = f'originaux/{q}'; f['sha256_son'] = sha_son(p)
            else: f['copie'] = None; f['a_reprendre'] = f.get('url')
        T = sorted({f['licence'] for f in F.values()}); t = NOMS[s] + '\n' + '=' * 60 + '\n\nLicence de chaque fichier : voir fiches.json. Textes joints ci-dessous.\n\n'
        if s == 'sound-of-work-blacksmith': t += SOW + '\n' + '-' * 60 + '\n\n'
        t += ('\n' + '-' * 60 + '\n\n').join(texte(l) for l in T)
        ecrire(d / 'LICENCE.txt', t); ecrire(d / 'fiches.json', json.dumps(F, ensure_ascii=False, indent=1, sort_keys=True) + '\n')
        seuls = sorted({q.name for q in (d / 'originaux').glob('*')} - set(noms)) if (d / 'originaux').is_dir() else []
        print(f"sources/{s:26} {len(F):3} originaux dont {H} copiés ({n} nouveaux), {T}" + (f', PLUS UTILISÉS {seuls}' if seuls else ''))

def credits(R):
    """CREDITS.md : une phrase par source, d'abord les crédits obligatoires, puis les crédits de courtoisie."""
    G = collections.defaultdict(lambda: collections.defaultdict(list))
    for c in sorted(R.glob('*/catalogue.json')):
        for s in json.loads(c.read_text(encoding='utf-8'))['sons']:
            for e in prises(s):
                a = e['auteur'] + (f" (aujourd'hui {e['auteur_actuel']})" if e.get('auteur_actuel') else ''); u = e['licence_url'] + (f" au moment de la collecte, {e['licence_actuelle_url']} sur la page lue le {e['credit_lu_le']}" if e.get('licence_actuelle') else '')
                n = f"{c.parent.name}/{s['fichier']}"; L = G[e['licence']][(e['source'], a, e['titre'], e['page'], u, e.get('preuve_cc0', ''))]
                if n not in L: L.append(n)
    t = "# Crédits des sons\n\nSauf ceux du dossier originaux, tous les sons ont été modifiés : coupés, nettoyés, mis à niveau, parfois mis en boucle ou placés dans l'écho d'un vrai lieu.\nCeux du dossier originaux sont tels que leurs auteurs les ont publiés.\n"
    for l, titre in (('CC-BY-3.0', 'Crédit obligatoire, CC BY 3.0'), ('CC-BY-4.0', 'Crédit obligatoire, CC BY 4.0'), ('CC0-1.0', 'Crédit de courtoisie, CC0 1.0'), ('PDM-1.0', 'Crédit de courtoisie, domaine public (Public Domain Mark 1.0)'), ('Permission-Iowa-MIS', "Crédit de courtoisie, permission écrite de l'université de l'Iowa : usage libre dans tout projet"), ('Domaine-public-NPS', 'Crédit de courtoisie, domaine public des États-Unis (National Park Service)')):
        if l not in G: continue
        t += f"\n## {titre}\n\n"
        for (s, a, ti, p, u, v), F in sorted(G[l].items(), key=lambda z: (z[0][1].lower(), z[0][2])):
            t += f"- « {ti} », {a}, {p}" + (f", licence {u}" if l.startswith('CC-BY') else '') + (f", même prise publiée sous CC0 1.0 par ses auteurs : {v}" if v else '') + f". Sert à : {', '.join(F)}\n"
    O = sorted(R.glob('originaux/*/fiches.json'))
    if O: t += "\n## Enregistrements d'origine (dossier originaux)\n"
    for c in O:
        J = json.loads(c.read_text(encoding='utf-8')); K = collections.defaultdict(list)
        for f in J['fiches']: K[(identifiant(f['licence_url']), f['auteur'], f['page'], f['licence_url'], f.get('credit'))].append(f)
        t += f"\n### {J['lot']} (originaux/{c.parent.name}/)\n\n"
        for (l, a, p, u, cr), F in sorted(K.items(), key=lambda z: (not z[0][0].startswith('CC-BY'), str(z[0]))):
            t += '- ' + ('Crédit obligatoire. ' if l.startswith('CC-BY') else '') + ((cr + ('' if p in cr else f" Page lue : {p}.")) if cr else f"{a}, {p}, {l}" + (f", {u}" if l.startswith('CC-BY') else '')) + (f" : « {F[0]['titre']} »" if len(F) == 1 else f" ({len(F)} prises)") + "\n"
    ecrire(R / 'CREDITS.md', t); print('CREDITS.md', {l: len(v) for l, v in G.items()}, 'originaux', [c.parent.name for c in O])

if __name__ == '__main__':
    lots = {l['lot']: l for l in json.loads(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8'))}; R = pathlib.Path(sys.argv[2])
    for n in sys.argv[3:]: ranger(lots[n], R)
    sources(R); credits(R)
