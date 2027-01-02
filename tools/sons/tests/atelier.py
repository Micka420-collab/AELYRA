"""Un atelier d'essai, vide et jetable, que les essais des outils se partagent : sons fabriqués, faux originaux et leurs reçus.

Les outils lisent AELYRA_ATELIER_SONS au moment où on les importe : ce module doit donc être importé avant eux.
"""
import atexit, json, os, pathlib, subprocess, sys, tempfile

import numpy as np
import soundfile as sf

OUTILS = pathlib.Path(__file__).resolve().parents[1] / 'outils'
RECETTES = OUTILS.parent / 'recettes'
_dossier = tempfile.TemporaryDirectory(prefix='atelier-sons-')
atexit.register(_dossier.cleanup)
ATELIER = pathlib.Path(_dossier.name).resolve()
os.environ['AELYRA_ATELIER_SONS'] = str(ATELIER)
sys.path.insert(0, str(OUTILS))

from empreinte import sha  # noqa: E402

SR = 48000
CC0 = 'https://creativecommons.org/publicdomain/zero/1.0/'
BY4 = 'https://creativecommons.org/licenses/by/4.0/'


def coup(duree=1.0, a=.5, hz=900, niveau=.5, graine=1):
    """Un fond très faible, puis un coup qui s'éteint, à l'instant a."""
    t = np.arange(int(duree * SR)) / SR
    x = np.random.default_rng(graine).normal(0, 1e-4, len(t))
    u = t - a
    return x + np.where(u >= 0, niveau * np.sin(2 * np.pi * hz * u) * np.exp(-np.clip(u, 0, None) * 30), 0)


def original(nom, x, auteur='Une personne', licence=CC0):
    """Dépose un faux original et son reçu, comme le fait prendre_bsd.py."""
    p = ATELIER / 'brut' / 'bsd' / f'{nom}.wav'
    p.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(p), x, SR, subtype='PCM_24')
    recu = dict(titre=f'Prise {nom}', auteur=auteur, licence_url=licence, page=f'https://freesound.org/s/{nom}/', archive='essai', fichier_source=f'audio/{nom}.wav', sha256=sha(p))
    p.with_suffix('.json').write_text(json.dumps(recu), encoding='utf-8')
    return f'brut/bsd/{nom}.wav'


def lancer(outil, *arguments):
    return subprocess.run([sys.executable, '-I', str(OUTILS / outil), *map(str, arguments)], capture_output=True, text=True, env={**os.environ})


def dossier():
    """Un dossier neuf dans l'atelier : il part avec lui."""
    return pathlib.Path(tempfile.mkdtemp(dir=ATELIER))


def hauteur(x):
    """La fréquence la plus forte d'un son, à une fraction de hertz près."""
    n = 1 << 18
    return float(np.abs(np.fft.rfft(x * np.hanning(len(x)), n)).argmax() * SR / n)


def force(x):
    return float(10 * np.log10((np.asarray(x) ** 2).mean() + 1e-20))
