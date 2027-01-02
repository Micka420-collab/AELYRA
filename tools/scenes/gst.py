"""Le format des gestes cuits (.gst), entre l'atelier et l'éditeur Unreal.

« AELGST1\\n », longueur de l'en-tête (u32), en-tête JSON, puis des différences d'une image à la suivante, compressées :
  rotations (x, y, z, w en i16, unité 1/16384), places (x, y, z en i32, unité 1/1000 cm), échelles, échelles par axe (trois suites),
  puis courbes (i16, unité 1/10000).

Une rotation ou une place est celle de l'os depuis son parent, dans le repère d'Unreal. Le lecteur d'Unreal, sans numpy, est
dans unreal/construire_scene.py ; un essai compare les deux.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import struct
import zlib

import numpy as np

IPS = 30
MAGIE = b"AELGST1\n"
CM = 100.


def quaternions(m):
    """[…, 3, 3] → […, 4] (x, y, z, w). Méthode du plus grand terme, sans division par un petit nombre."""
    m = np.asarray(m, float)
    t = np.stack([1 + m[..., 0, 0] - m[..., 1, 1] - m[..., 2, 2], 1 - m[..., 0, 0] + m[..., 1, 1] - m[..., 2, 2], 1 - m[..., 0, 0] - m[..., 1, 1] + m[..., 2, 2], 1 + m[..., 0, 0] + m[..., 1, 1] + m[..., 2, 2]], -1)
    a, b, c = m[..., 2, 1], m[..., 0, 2], m[..., 1, 0]
    d, e, f = m[..., 1, 2], m[..., 2, 0], m[..., 0, 1]
    q = np.stack([np.stack([t[..., 0], c + f, b + e, a - d], -1), np.stack([c + f, t[..., 1], a + d, b - e], -1), np.stack([b + e, a + d, t[..., 2], c - f], -1), np.stack([a - d, b - e, c - f, t[..., 3]], -1)], -2)
    k = np.argmax(t, -1)
    q = np.take_along_axis(q, k[..., None, None], -2)[..., 0, :]
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def rotations(q):
    x, y, z, w = np.moveaxis(np.asarray(q, float), -1, 0)
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1), np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1), np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


def ecrire(chemin, os_, q, places=None, echelles=None, courbes=None):
    """q : [images, os, 4]. places : {os: [images, 3]} en mètres. echelles : {os: [images] ou [images, 3]}. courbes : {nom: [images]}."""
    places, echelles, courbes = places or {}, echelles or {}, courbes or {}
    n = len(q)
    signe = np.cumprod(np.where((q[1:] * q[:-1]).sum(-1) < 0, -1., 1.), axis=0)
    q = np.concatenate([q[:1], q[1:] * signe[..., None]])
    def deltas(v, unite, genre):
        e = np.rint(np.asarray(v, float) * unite).astype(np.int64)
        d = np.diff(e, axis=0, prepend=0)
        if np.abs(d).max(initial=0) > np.iinfo(genre).max:
            raise OverflowError(f"{chemin} : un saut trop grand")
        return d.astype(genre).T.tobytes()          # une suite par composante
    blocs = [deltas(q[:, k], 16384, "<i2") for k in range(len(os_))] + [deltas(places[o], CM * 1000, "<i4") for o in places]
    une, trois = ([o for o in echelles if (np.ndim(echelles[o]) == 2) == b] for b in (False, True))
    blocs += [deltas(echelles[o], 10000, "<i2") for o in une + trois] + [deltas(courbes[c], 10000, "<i2") for c in courbes]
    tete = {"images": n, "ips": IPS, "os": list(os_), "places": list(places), "echelles": une, **({"echelles_xyz": trois} if trois else {}), "courbes": list(courbes)}
    tete = json.dumps(tete, separators=(",", ":")).encode()
    brut = MAGIE + struct.pack("<I", len(tete)) + tete + zlib.compress(b"".join(blocs), 9)
    Path(chemin).write_bytes(brut)
    return {"fichier": "gestes/" + Path(chemin).name, "octets": len(brut), "sha256": hashlib.sha256(brut).hexdigest()}


def relire(chemin):
    """L'inverse d'ecrire, pour les essais : (en-tête, q, places en cm, échelles, courbes)."""
    b = Path(chemin).read_bytes()
    if b[:8] != MAGIE:
        raise ValueError(f"{chemin} n'est pas un geste")
    l, = struct.unpack("<I", b[8:12])
    h = json.loads(b[12:12 + l])
    d, n, i = zlib.decompress(b[12 + l:]), h["images"], 0
    def prendre(genre, k, unite):
        nonlocal i
        t = np.dtype(genre).itemsize * k * n
        v = np.cumsum(np.frombuffer(d[i:i + t], genre).reshape(k, n), 1).T / unite
        i += t
        return v
    q = np.stack([prendre("<i2", 4, 16384.) for _ in h["os"]], 1)
    pl = {o: prendre("<i4", 3, 1000.) for o in h["places"]}
    ec = {o: prendre("<i2", 1, 10000.)[:, 0] for o in h["echelles"]} | {o: prendre("<i2", 3, 10000.) for o in h.get("echelles_xyz", [])}
    co = {o: prendre("<i2", 1, 10000.)[:, 0] for o in h["courbes"]}
    if i != len(d):
        raise ValueError(f"{chemin} : longueur inattendue")
    return h, q, pl, ec, co
