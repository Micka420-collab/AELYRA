"""Empreinte d'un fichier livré, stable même si un partage de fichiers ajoute des métadonnées aux images.

Observé le 30 décembre 2026 : une image PNG déposée dans le dossier partagé du projet reçoit un morceau « caBX »
(manifeste C2PA). Les pixels ne changent pas, l'empreinte du fichier entier si. On ne compte donc que l'image.
"""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path

SIGNATURE = b"\x89PNG\r\n\x1a\n"
IMAGE = (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND")


def empreinte(chemin) -> str:
    """SHA-256 du fichier ou, pour un PNG, de ses seuls morceaux d'image."""
    b = Path(chemin).read_bytes()
    h = hashlib.sha256()
    if not b.startswith(SIGNATURE):
        h.update(b)
        return h.hexdigest()
    i, dernier = len(SIGNATURE), b""
    while i + 12 <= len(b):
        n, = struct.unpack(">I", b[i:i + 4])
        dernier = b[i + 4:i + 8]
        if i + 12 + n > len(b):
            raise ValueError(f"{Path(chemin).name} est tronqué")
        if dernier in IMAGE:
            h.update(b[i + 4:i + 8 + n])
        i += 12 + n
    if dernier != b"IEND":
        raise ValueError(f"{Path(chemin).name} est tronqué")
    return h.hexdigest()
