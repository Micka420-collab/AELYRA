"""Dépose des enregistrements d'origine, tels quels, dans le dossier partagé, avec fiches, licence et empreintes.

Usage : python3 -I deposer.py <lot.json> <racine partagée>            copie et écrit les fiches
        python3 -I deposer.py --sceller <racine partagée> <lot>...    au moins dix secondes après : relit et scelle

lot.json : {lot, titre, pour, licence_texte, notes[], fiches: [{local, fichier, titre, auteur, licence, licence_url, page, url…}]}
Le dossier partagé ajoute une marque C2PA aux fichiers audio : on compare donc le son (sha256_son),
puis on relève l'empreinte du fichier tel qu'il est rangé (sha256). Rien n'est jamais effacé ici.
"""
import concurrent.futures as cf, json, pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from empreinte import sha, sha_son

AUDIO = {'.wav', '.mp3', '.flac', '.aif', '.aiff', '.ogg', '.m4a'}
def son(p): return sha_son(p) if pathlib.Path(p).suffix.lower() in AUDIO else sha(p)

def deposer(lot, R):
    d = R / 'originaux' / lot['lot']; d.mkdir(parents=True, exist_ok=True); J = d / 'fiches.json'; F = {f['fichier']: f for f in json.loads(J.read_text(encoding='utf-8'))['fiches']} if J.exists() else {}
    def un(f):
        f = dict(f); src = pathlib.Path(f.pop('local')); dst = d / f['fichier']; f['sha256_origine'] = sha(src); f['sha256_son'] = son(src); f['octets'] = src.stat().st_size; neuf = 0
        if not (dst.exists() and son(dst) == f['sha256_son']):
            if dst.exists(): raise RuntimeError(f"{f['fichier']} : un autre fichier porte déjà ce nom")
            dst.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(src, dst); neuf = 1
        return f, neuf
    noms = [f['fichier'] for f in lot['fiches']]; assert len(set(noms)) == len(noms), 'noms en double'; assert not any('..' in n or n.startswith('/') for n in noms)
    n = 0
    with cf.ThreadPoolExecutor(8) as ex:
        for f, k in ex.map(un, lot['fiches']): F[f['fichier']] = F.get(f['fichier'], {}) | f; n += k
    (d / 'LICENCE.txt').write_text(lot['licence_texte'], encoding='utf-8')
    J.write_text(json.dumps(dict(lot=lot['titre'], pour=lot['pour'], ecoute_humaine=False, traitement='aucun, enregistrements d\'origine', notes=lot.get('notes', []), fiches=[F[k] for k in sorted(F)]), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f"originaux/{lot['lot']} : {len(F)} fiches, {n} copiés, {sum(f['octets'] for f in F.values())/1e6:.0f} Mo")

def sceller(R, nom):
    d = R / 'originaux' / nom; J = json.loads((d / 'fiches.json').read_text(encoding='utf-8')); faux = []
    def voir(f): p = d / f['fichier']; return (sha(p), son(p) == f['sha256_son']) if p.exists() else (None, False)
    with cf.ThreadPoolExecutor(8) as ex: V = list(ex.map(voir, J['fiches']))
    for f, (h, ok) in zip(J['fiches'], V):
        f['sha256'] = h
        if not ok: faux.append(f['fichier'])
    (d / 'fiches.json').write_text(json.dumps(J, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    (d / 'SHA256SUMS').write_text(''.join(f"{f['sha256']}  {f['fichier']}\n" for f in J['fiches']), encoding='utf-8')
    print(f"originaux/{nom} : {len(V) - len(faux)} sur {len(V)} exacts" + (f', FAUX {faux[:10]}' if faux else '')); return len(faux)

if __name__ == '__main__':
    if sys.argv[1] == '--sceller': sys.exit(bool(sum(sceller(pathlib.Path(sys.argv[2]), n) for n in sys.argv[3:])))
    deposer(json.load(open(sys.argv[1], encoding='utf-8')), pathlib.Path(sys.argv[2]))
