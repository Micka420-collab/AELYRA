"""Rattache chaque fichier brut à sa source : titre, auteur, licence, page, empreinte."""
import csv, functools, hashlib, json, pathlib, re, sys, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import ATELIER, RECETTES, RESEAU

RACINE = ATELIER
CC0 = 'https://creativecommons.org/publicdomain/zero/1.0/'
PDM = 'https://creativecommons.org/publicdomain/mark/1.0/'
BY3 = 'https://creativecommons.org/licenses/by/3.0/'
BY4 = 'https://creativecommons.org/licenses/by/4.0/'
NOMS = {CC0: 'CC0-1.0', PDM: 'PDM-1.0', BY3: 'CC-BY-3.0', BY4: 'CC-BY-4.0'}
IOWA = 'https://theremin.music.uiowa.edu/'
SITES = {'nps.gov/': 'Domaine-public-NPS', 'theremin.music.uiowa.edu/': 'Permission-Iowa-MIS'}
PARCS = {'nps-yellowstone': 'lot-yellowstone.json', 'parcs': 'lot-parcs.json'}
PAGES_IOWA = {'tamtam': 'MISgongtamtams.html', 'windgong': 'MISgongtamtams.html', 'Vibraphone': 'MISvibraphone.html'}
TITRES_IOWA = {'28tamtam.bow': 'Tam-tam de 28 pouces joué à l\'archet', '22tamtam.bow': 'Tam-tam de 22 pouces joué à l\'archet', '40tamtam.bow': 'Tam-tam de 40 pouces joué à l\'archet', '20windgong.bow': 'Gong à vent de 20 pouces joué à l\'archet',
               'Vibraphone.bow.C3B3': 'Vibraphone joué à l\'archet, do3 à si3', 'Vibraphone.bow.C4B4': 'Vibraphone joué à l\'archet, do4 à si4'}
_memo = {}

def _lire(p): return json.loads(pathlib.Path(p).read_text(encoding='utf-8'))

def identifiant(url):
    """L'identifiant court d'une licence, lu dans son adresse : les fiches écrivent son nom de plusieurs façons."""
    u = re.sub(r'^https?://(www\.)?', '', (url or '').strip()).rstrip('/') + '/'
    for a, n in NOMS.items():
        if u == a.removeprefix('https://'): return n
    for a, n in SITES.items():
        if u.startswith(a): return n
    raise ValueError(f'licence inconnue ou interdite à la vente : {url!r}')

def _nom(a):
    """Un pseudonyme qui ressemble à une adresse coupée n'est pas recopié en entier."""
    return a.split('@')[0].strip(' !') if a else a

def _forge():
    if 'forge' not in _memo:
        clips = _lire(RESEAU / 'fsd/clips.json'); T = {v['title'].strip().lower(): (k, v) for k, v in clips.items() if v['uploader'] == 'ldezem'}
        _memo['forge'] = {r[0]: (r[1], r[3], T.get(r[1].strip().lower())) for r in csv.reader((RESEAU / 'ia/forge/3_sow-blacksmith-ed1.csv').read_text(encoding='utf-8').splitlines()) if r}
    return _memo['forge']

def _archive():
    if 'ia' not in _memo:
        _memo['ia'] = {}
        for r in ('dc', 'dc2', 'ambiances', 'complement', 'port_feu', 'nature_originaux', 'effets2', 'effets2_b', 'craquements', 'scenes_originaux', 'scenes_originaux2', 'nature_fin', 'haltes_originaux', 'arrivee_foule', 'arrivee_foule3', 'arrivee_voix', 'histoire_aporee'):
            f = RACINE / 'rapports' / f'{r}.json'
            if f.exists(): _memo['ia'].update({str(pathlib.Path(m['local']) if pathlib.Path(m['local']).is_absolute() else RACINE / m['local']): m for m in _lire(f)})
    return _memo['ia']

@functools.lru_cache(maxsize=None)
def _empreinte(p, octets, date):
    """Une scène reprend la même prise des dizaines de fois : on ne relit le fichier que s'il a changé."""
    return hashlib.sha256(p.read_bytes()).hexdigest()

def provenance(chemin):
    p = pathlib.Path(chemin); p = p if p.is_absolute() else RACINE / p; rel = p.relative_to(RACINE / 'brut').parts
    e = p.stat(); sha = _empreinte(p, e.st_size, e.st_mtime_ns); r = {'sha256_original': sha, 'original': str(p.relative_to(RACINE / 'brut'))}
    if rel[0] == 'fsd50k':
        d = _lire(p.with_suffix('.json')); lic = d['licence_url'].replace('http://', 'https://')
        r.update(source='fsd50k', titre=d['titre'], auteur=d['auteur'], licence=NOMS[lic], licence_url=lic, page=d['page'], archive=d['archive'], fichier_source=d['fichier_source'])
        assert d['sha256'] == sha, 'fichier modifié depuis son téléchargement'
    elif rel[0] == 'bsd':
        d = _lire(p.with_suffix('.json')); lic = d['licence_url'].replace('http://', 'https://')
        r.update(source='bsd', titre=d['titre'], auteur=_nom(d['auteur']), licence=NOMS[lic], licence_url=lic, page=d['page'], archive=d['archive'], fichier_source=d['fichier_source'])
        assert d['sha256'] == sha, 'fichier modifié depuis son téléchargement'
    elif rel[0] == 'forge':
        d = _lire(str(p) + '.json'); t, desc, jumeau = _forge()[p.name]
        r.update(source='sound-of-work-blacksmith', titre=t, auteur='Eero Yli-Vakkuri et Jesse Sipola (Ore.e Refineries)', licence='CC0-1.0' if jumeau else 'PDM-1.0', licence_url=CC0 if jumeau else PDM,
                 page='https://archive.org/details/sow-blacksmith-ed1', fichier_source=d['fichier_source'], description=desc.split('. Recorded')[0])
        if jumeau: r['preuve_cc0'] = f'https://freesound.org/s/{jumeau[0]}/'
        assert d['sha256'] == sha, 'fichier modifié depuis son téléchargement'
    elif rel[0] in ('designers-choice', 'designers-choice2', 'radio-aporee'):
        d = _archive()[str(p)]; lic = d['licence_url'].replace('http://', 'https://'); lic = lic if lic.endswith('/') else lic + '/'
        r.update(source=rel[0].rstrip('2'), titre=pathlib.PurePosixPath(d['fichier_source']).stem if rel[0].startswith('designers-choice') else d['titre'], auteur=_nom(d['auteur']), licence=NOMS[lic], licence_url=lic, page=d['page'], fichier_source=d['fichier_source'], url=d['url'], date=d.get('date'))
        assert d['sha256'] == sha, 'fichier modifié depuis son téléchargement'
    elif rel[0] == 'vocalset':
        d = {x['fichier'] if 'fichier' in x else pathlib.PurePosixPath(x.get('fichier_source', x.get('nom', ''))).name: x for x in _lire(p.parent / 'recus.json')}
        r.update(source='vocalset', titre=p.stem, auteur='Julia Wilkins, Prem Seetharaman, Alison Wahl, Bryan Pardo', licence='CC-BY-4.0', licence_url=BY4, page='https://zenodo.org/records/1193957', fichier_source=str(d.get(p.name, {}).get('fichier_source', p.name)))
    elif rel[0] == 'mswc':     # mots d'un corpus parlé : on ne garde que le numéro public de la prise, jamais un identifiant de personne
        d = _lire(p.parent / 'recus.json')[p.name]
        r.update(source='mswc', titre=f"Multilingual Spoken Words Corpus : « {d['mot']} »", auteur='MLCommons, d’après Mozilla Common Voice', licence='CC-BY-4.0', licence_url=BY4, page='https://huggingface.co/datasets/MLCommons/ml_spoken_words', fichier_source=d['fichier_source'])
        assert d['sha256'] == sha, 'fichier modifié depuis son téléchargement'
    elif rel[0] in PARCS:
        d = next(f for f in _lire(RECETTES / PARCS[rel[0]])['fiches'] if pathlib.PurePosixPath(f['local']).name == p.name)
        r.update(source=rel[0].replace('parcs', 'nps-parcs'), titre=d['titre'], auteur=d['auteur'], licence='Domaine-public-NPS', licence_url=d['licence_url'], page=d['page'], fichier_source=d['fichier'], url=d['url'], date=d.get('date'))
    elif rel[0] == 'iowa-perc':
        d = _lire(RACINE / 'rapports/iowa_perc.json')[p.name]; page = next((v for k, v in PAGES_IOWA.items() if k in p.name), 'MISfoundobjects1.html')
        r.update(source='iowa', titre=TITRES_IOWA.get(p.stem, f'Objets trouvés 1 : {p.stem}'), auteur='University of Iowa Electronic Music Studios', licence='Permission-Iowa-MIS', licence_url=IOWA + 'MIS.html', page=IOWA + page, fichier_source=d['url_relative'], url=d['url'])
        assert d['sha256'] == sha, 'fichier modifié depuis son téléchargement'
    elif rel[0] == 'vcsl':   # dossiers rangés comme dans le dépôt d'origine, à la version lue
        v = '7f9e4b50cf48d03092cbcb8091c77bc67cd81409'; q = '/'.join(rel[1:])
        r.update(source='vcsl', titre=f'{rel[-2]} : {p.stem}', auteur='Versilian Studios et contributeurs', licence='CC0-1.0', licence_url=CC0, page=f'https://github.com/sgossner/VCSL/tree/{v}', fichier_source=q, url=f'https://github.com/sgossner/VCSL/blob/{v}/{urllib.parse.quote(q)}')
    else:
        raise KeyError(f'source inconnue : {rel[0]}')
    return r
