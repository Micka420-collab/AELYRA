"""Empreintes : du fichier entier, et du son seul (indépendante des étiquettes et des marques d'origine)."""
import hashlib, pathlib, struct, subprocess

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()

def sha_son(p):
    """SHA-256 des échantillons. WAV : le bloc « data ». Autres formats : les paquets audio, lus par ffmpeg.

    Même résultat avec : ffmpeg -v error -i FICHIER -map 0:a -c copy -f hash -hash sha256 -
    """
    p = pathlib.Path(p)
    if p.suffix.lower() == '.wav':
        with open(p, 'rb') as f:
            t = f.read(12); assert t[:4] == b'RIFF' and t[8:] == b'WAVE', f'{p.name} : pas un WAV'
            while len(e := f.read(8)) == 8:
                k, n = e[:4], struct.unpack('<I', e[4:])[0]
                if k == b'data':
                    h = hashlib.sha256()
                    while n > 0 and (b := f.read(min(n, 1 << 20))): h.update(b); n -= len(b)
                    assert n == 0, f'{p.name} : fichier coupé'; return h.hexdigest()
                f.seek(n + (n & 1), 1)
        raise ValueError(f'{p.name} : aucun son')
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(p), '-map', '0:a', '-c', 'copy', '-f', 'hash', '-hash', 'sha256', '-'], capture_output=True, text=True, check=True); return r.stdout.strip().split('=')[1]
