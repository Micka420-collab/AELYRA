"""Garde sur disque les formes déjà sculptées : une forme inchangée n'est jamais recalculée.

La clé vient des valeurs de la forme en 24 000 points tirés dans sa boîte, du texte de sa fonction et des réglages :
changer une cote, une table ou une fonction appelée change ces valeurs, donc la clé.
"""
from __future__ import annotations

import hashlib
import inspect
import os
import zipfile
from pathlib import Path

import numpy as np

from personnages.maillage import Maillage

from . import sculpture as S

ABIME = (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile)          # ce que lève un fichier absent, vide ou coupé
DOSSIER = Path(os.environ.get("AELYRA_RESERVE", Path.home() / ".cache" / "aelyra-creatures"))


def cle(f, bas, haut, pas, **reglages) -> str:
    bas, haut = np.asarray(bas, float), np.asarray(haut, float)
    p = np.random.default_rng(7).uniform(bas, haut, (24_000, 3))
    h = hashlib.sha256(np.round(S._par_lots(f, p), 9).tobytes())
    try:
        h.update(inspect.getsource(f).encode())
    except (OSError, TypeError):
        pass
    h.update(Path(S.__file__).read_bytes())
    h.update(repr((bas.tolist(), haut.tolist(), float(pas), sorted(reglages.items()))).encode())
    return h.hexdigest()[:24]


def forme(nom, f, bas, haut, pas=0.3, **reglages) -> Maillage:
    """`sculpture.extrait` avec mémoire. Une forme abîmée sur disque est recalculée."""
    c = DOSSIER / f"{nom}-{cle(f, bas, haut, pas, **reglages)}.npz"
    try:
        with np.load(c) as z:
            return Maillage(z["v"], z["t"])
    except ABIME:
        pass
    m = S.extrait(f, bas, haut, pas, **reglages)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    tmp = c.with_name(f"{c.stem}.{os.getpid()}.tmp.npz")
    np.savez(tmp, v=m.v, t=m.t)
    tmp.replace(c)
    return m
