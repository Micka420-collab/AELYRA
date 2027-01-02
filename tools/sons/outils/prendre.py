"""Télécharge un petit nombre de fichiers choisis sur archive.org, avec preuves.

Usage : python3 -I prendre.py <panier.json> <dossier_sortie> <manifeste.json> [--ecoute] [--doux] [--part=1/2]

panier.json : liste d'objets {"besoin", "objet", "fichier" (facultatif)}.
  Sans "fichier", l'original est choisi : WAV, puis FLAC, puis AIFF, puis MP3.
--ecoute : prend la version MP3 légère fabriquée par archive.org, pour trier
  les candidats sans charger le site. Les originaux ne sont pris qu'après le tri.

Refuse : licence absente ou hors liste, fichier de plus de 200 Mo, taille ou
empreinte différente de celle publiée, contenu qui n'est pas de l'audio.
"""
import concurrent.futures as cf, hashlib, json, pathlib, re, subprocess, sys, unicodedata, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import RESEAU

LICENCES = {
    'creativecommons.org/publicdomain/zero/1.0': 'CC0-1.0',
    'creativecommons.org/publicdomain/mark/1.0': 'PDM-1.0',
    'creativecommons.org/licenses/by/4.0': 'CC-BY-4.0',
    'creativecommons.org/licenses/by/3.0': 'CC-BY-3.0',
}
TAILLE_MAX = 200 * 1024 * 1024
RANG = {'.wav': 0, '.flac': 1, '.aif': 2, '.aiff': 2, '.mp3': 3, '.ogg': 4}
CACHE = RESEAU / 'ia/meta'


def licence(url):
    propre = re.sub(r'^https?://(www\.)?', '', (url or '').strip()).rstrip('/')
    return LICENCES.get(propre)


def curl(url, sortie, delai):
    r = subprocess.run(['curl', '-sS', '-L', '--proto', '=https', '--proto-redir', '=https', '-m', str(delai),
                        '--retry', '3', '--retry-delay', '3', '-A', 'curl', '-o', str(sortie),
                        '-w', '%{http_code} %{url_effective}', url], capture_output=True, text=True)
    code, _, finale = r.stdout.partition(' ')
    if r.returncode or code != '200':
        raise RuntimeError(f'réponse {code or "aucune"} {r.stderr.strip()[:160]}')
    hote = urllib.parse.urlsplit(finale).hostname or ''
    if not (hote == 'archive.org' or hote.endswith('.archive.org')):
        raise RuntimeError(f'redirigé hors d\'archive.org : {hote}')


def fiche(objet):
    if not re.fullmatch(r'[A-Za-z0-9._-]{3,120}', objet):
        raise ValueError(f'identifiant refusé : {objet!r}')
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f'{objet}.json'
    if not f.exists():
        curl(f'https://archive.org/metadata/{objet}', f, 60)
    d = json.loads(f.read_text(encoding='utf-8'))
    if 'metadata' not in d:
        f.unlink()
        raise RuntimeError('objet introuvable')
    return d


def nom_sur(nom):
    base = unicodedata.normalize('NFKD', pathlib.PurePosixPath(nom).name).encode('ascii', 'ignore').decode()
    base = re.sub(r'[^A-Za-z0-9._-]+', '_', base).strip('._') or 'son'
    return base[-110:]


def audio(chemin):
    t = chemin.read_bytes()[:16]
    return (t[:4] in (b'RIFF', b'RF64') and t[8:12] == b'WAVE') or t[:4] in (b'fLaC', b'OggS', b'FORM') \
        or t[:3] == b'ID3' or (t[0] == 0xFF and t[1] & 0xE0 == 0xE0)


def choisir(d, voulu, ecoute):
    sons = [x for x in d.get('files', []) if pathlib.PurePosixPath(x['name']).suffix.lower() in RANG]
    if voulu:
        exact = [x for x in sons if x['name'] == voulu]
        if not exact:
            raise RuntimeError(f'fichier absent de la fiche : {voulu}')
        return exact[0]
    if ecoute:
        mp3 = [x for x in sons if x['name'].lower().endswith('.mp3')]
        if mp3:
            return min(mp3, key=lambda x: int(x.get('size', 0)))
    orig = [x for x in sons if x.get('source') == 'original'] or sons
    if not orig:
        raise RuntimeError('aucun fichier audio')
    return min(orig, key=lambda x: (RANG[pathlib.PurePosixPath(x['name']).suffix.lower()], -int(x.get('size', 0))))


LIMITE = int(next((a[9:] for a in sys.argv if a.startswith('--limite=')), 400))   # secondes par fichier

def prendre(ligne, sortie, ecoute):
    d = fiche(ligne['objet']); m = d['metadata']
    lic = licence(m.get('licenseurl'))
    if not lic:
        raise RuntimeError(f"licence refusée : {m.get('licenseurl')!r}")
    x = choisir(d, ligne.get('fichier'), ecoute)
    taille = int(x.get('size', 0))
    if not 0 < taille <= TAILLE_MAX:
        raise RuntimeError(f'taille refusée : {taille}')
    dossier = sortie / ligne['besoin'] / ligne['objet']; dossier.mkdir(parents=True, exist_ok=True)
    cible = dossier / nom_sur(x['name'])
    url = f"https://archive.org/download/{ligne['objet']}/{urllib.parse.quote(x['name'])}"
    if not (cible.exists() and cible.stat().st_size == taille):
        curl(url, cible, LIMITE)
    octets = cible.read_bytes()
    md5, sha1 = hashlib.md5(octets).hexdigest(), hashlib.sha1(octets).hexdigest()
    if len(octets) != taille or md5 != x.get('md5') or sha1 != x.get('sha1'):
        cible.unlink()
        raise RuntimeError(f'empreinte ou taille différente ({len(octets)} pour {taille})')
    if not audio(cible):
        cible.unlink()
        raise RuntimeError('le contenu n\'est pas de l\'audio')
    return {'besoin': ligne['besoin'], 'objet': ligne['objet'], 'titre': m.get('title'), 'auteur': m.get('creator'),
            'page': f"https://archive.org/details/{ligne['objet']}", 'url': url, 'fichier_source': x['name'],
            'origine': x.get('source'), 'licence': lic, 'licence_url': m.get('licenseurl'), 'date': m.get('date'),
            'octets': taille, 'md5_publie': md5, 'sha256': hashlib.sha256(octets).hexdigest(), 'local': str(cible)}


def main():
    ecoute = '--ecoute' in sys.argv
    panier, sortie, manifeste = [pathlib.Path(a) for a in sys.argv[1:] if not a.startswith('--')]
    lignes = json.loads(panier.read_text(encoding='utf-8'))
    if '--part' in ''.join(sys.argv):          # --part=1/2 : une partie du panier seulement
        i, n = [int(v) for v in [a for a in sys.argv if a.startswith('--part=')][0][7:].split('/')]; lignes = lignes[i - 1::n]
    recus, refus = [], []
    with cf.ThreadPoolExecutor(1 if '--doux' in sys.argv else 4) as ex:
        for ligne, f in [(l, ex.submit(prendre, l, sortie, ecoute)) for l in lignes]:
            try:
                recus.append(f.result()); manifeste.parent.mkdir(parents=True, exist_ok=True); manifeste.write_text(json.dumps(recus, ensure_ascii=False, indent=1), encoding='utf-8')
            except Exception as e:
                refus.append((ligne['besoin'], ligne['objet'], ligne.get('fichier'), str(e)))
    manifeste.parent.mkdir(parents=True, exist_ok=True)
    manifeste.write_text(json.dumps(recus, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"{len(recus)} reçus et vérifiés, {sum(r['octets'] for r in recus)/1e6:.1f} Mo ; {len(refus)} refusés")
    for r in refus:
        print('  refus', *r, sep=' | ')


if __name__ == '__main__':
    main()
