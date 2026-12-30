"""Contrôle du catalogue et publication locale versionnée des seules sources vérifiées."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[3] / 'assets' / 'library' / 'orea'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def component(value):
    if (not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_][a-zA-Z0-9_&. -]{0,149}', value)
            or value.endswith(('.', ' ')) or '..' in value):
        raise ValueError(f'Nom non portable {value!r}')
    return value


def inspect(root=ROOT):
    data = read(root / 'catalogue.json')
    receipts = read(root / 'sources-quai.json')
    items = {}
    files = {}
    for entry in data:
        key = component(entry['id'])
        if key in items or not entry['author'] or not entry['status']:
            raise ValueError(f'Fiche non unique ou incomplète {key}')
        for field in ('source', 'download', 'license_url'):
            url = urlsplit(entry[field])
            if url.scheme != 'https' or not url.hostname or url.username or url.password:
                raise ValueError(f'Lien invalide {key} {field}')
        items[key] = entry
    expected = {key for key, entry in items.items() if entry['downloaded']}
    for rec in receipts:
        key = rec['id']
        if key not in expected:
            raise ValueError(f'Reçu inattendu {key}')
        expected.remove(key)
        item = items[key]
        if (rec['license'] != 'CC0-1.0' or rec['license'] != item['license']
                or item['commercial_use'] is not True or rec['source'] != item['source']
                or rec['category'] != item['category']):
            raise ValueError(f'Droits ou provenance incohérents {key}')
        path = Path(component(rec['category'])) / key
        total = 0
        if not rec['files']:
            raise ValueError('Reçu vide')
        for f in rec['files']:
            rel = path / component(f['name'])
            if rel.suffix not in ('.gltf', '.bin', '.jpg') or rel in files:
                raise ValueError(f'Fichier hors lot ou en double {rel}')
            if not re.fullmatch('[a-f0-9]{64}', f['sha256']) or not 0 < f['bytes'] <= 48*1024**2:
                raise ValueError(f'Empreinte ou taille invalide {rel}')
            files[rel] = f
            total += f['bytes']
        if total != item['bytes']:
            raise ValueError(f'Taille incohérente {key}')
    if expected:
        raise ValueError(f'Reçus absents {sorted(expected)}')
    return items, files


def verify(folder, files):
    root = folder.resolve(strict=True)
    for rel, f in files.items():
        src = (root / rel).resolve(strict=True)
        if (not src.is_relative_to(root) or not src.is_file()
                or src.stat().st_size != f['bytes'] or digest(src) != f['sha256']):
            raise ValueError(f'Source altérée {rel}')


def publish(source, target, root=ROOT):
    """Le dossier cible doit déjà être monté. Aucun serveur ne sera recherché."""
    _, files = inspect(root)
    verify(source, files)
    target = target.resolve(strict=True)
    if not target.is_dir():
        raise NotADirectoryError(target)
    manifests = (root/'catalogue.json', root/'sources-quai.json')
    version = hashlib.sha256(''.join(map(digest, manifests)).encode()).hexdigest()[:16]
    dest = target / ('orea-' + version)
    if dest.exists():
        verify(dest, files)
        if any(digest(dest / p.name) != digest(p) for p in manifests):
            raise FileExistsError(dest)
        return dest
    with tempfile.TemporaryDirectory(dir=target, prefix='.orea-') as scratch:
        stage = Path(scratch) / 'sources'
        for rel in files:
            (stage / rel).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(source / rel, stage / rel)
        for path in manifests:
            shutil.copyfile(path, stage / path.name)
        verify(stage, files)
        if dest.exists():
            raise FileExistsError(dest)
        stage.rename(dest)
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, help='Racine de la bibliothèque de travail')
    parser.add_argument('--cible', type=Path, help='Dossier déjà monté, par exemple un partage Proxmox')
    options = parser.parse_args()
    items, files = inspect()
    print(len(items), 'fiches,', len(files), 'fichiers attendus')
    if options.cible and not options.source:
        parser.error('Indiquer --source pour publier')
    if options.cible:
        print(publish(options.source, options.cible))
    elif options.source:
        verify(options.source, files)
        print('Empreintes vérifiées')
