"""Accès clip par clip à FSD50K (Zenodo 4060432) : licence de chaque clip, durée, extraction."""
import hashlib, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import RESEAU
import zip_distant as zd

B = 'https://zenodo.org/api/records/4060432/files/{}/content'
V = 3221225472
VOLUMES = {'dev': ([f'FSD50K.dev_audio.z0{i}' for i in range(1, 6)] + ['FSD50K.dev_audio.zip'], [V] * 5 + [2306663327]),
           'eval': (['FSD50K.eval_audio.z01', 'FSD50K.eval_audio.zip'], [V, 3037675767])}
SOMMAIRE = RESEAU / 'fsd/sommaire.json'
CLIPS = json.load(open(RESEAU / 'fsd/clips.json', encoding='utf-8'))


def ouvrir(part, memo={}):
    if part not in memo:
        noms, tailles = VOLUMES[part]
        s = json.loads(SOMMAIRE.read_text()) if SOMMAIRE.exists() else {}
        z = zd.ZipDistant.__new__(zd.ZipDistant); z.v, z.t = [B.format(n) for n in noms], tailles
        if part in s:
            z.entrees = {k: tuple(v) for k, v in s[part].items()}
        else:
            z.__init__(z.v, z.t); s[part] = z.entrees; SOMMAIRE.write_text(json.dumps(s))
        memo[part] = z
    return memo[part]


def duree(ident):
    c = CLIPS[ident]; e = ouvrir(c['part']).entrees[f"FSD50K.{c['part']}_audio/{ident}.wav"]
    return (e[3] - 44) / 88200


def prendre(ident, dossier):
    c = CLIPS[ident]; z = ouvrir(c['part']); nom = f"FSD50K.{c['part']}_audio/{ident}.wav"
    f = pathlib.Path(dossier) / f'{ident}.wav'; f.parent.mkdir(parents=True, exist_ok=True)
    if not f.exists():
        f.write_bytes(z.prendre(nom))
    return {'id': ident, 'titre': c['title'], 'auteur': c['uploader'], 'licence_url': c['license'], 'page': f"https://freesound.org/s/{ident}/",
            'archive': 'https://zenodo.org/records/4060432', 'fichier_source': nom, 'local': str(f), 'octets': f.stat().st_size,
            'sha256': hashlib.sha256(f.read_bytes()).hexdigest()}


if __name__ == '__main__':
    for p in ('eval', 'dev'):
        print(p, len(ouvrir(p).entrees))
