"""Lancer de rayons sur processeur avec Embree (paquet embreex, licence BSD)."""
from __future__ import annotations

import numpy as np


class Tireur:
    def __init__(self, v, t):
        from embreex.mesh_construction import TriangleMesh
        from embreex.rtcore_scene import EmbreeScene
        self.v, self.t = np.asarray(v, np.float32), np.asarray(t, np.int32)
        self.scene = EmbreeScene()
        self._m = TriangleMesh(self.scene, self.v, self.t)

    def tire(self, o, d, loin=None):
        """Premier impact : (triangle ou -1, barycentriques (n, 3), distance). `d` unitaire."""
        o, d = np.ascontiguousarray(o, np.float32), np.ascontiguousarray(d, np.float32)
        r = self.scene.run(o, d, output=True) if loin is None else self.scene.run(o, d, np.broadcast_to(np.float32(loin), len(o)).copy(), output=True)
        u, v = r["u"].astype(float), r["v"].astype(float)
        return r["primID"], np.column_stack([1 - u - v, u, v]), r["tfar"].astype(float)

    def plus_proche_le_long(self, p, n, portee):
        """Impact le plus proche de p sur la droite portée par n, de part et d'autre."""
        t1, b1, d1 = self.tire(p - n * 1e-4, n, portee)
        t2, b2, d2 = self.tire(p + n * 1e-4, -n, portee)
        d1 = np.where(t1 >= 0, d1, 1e9)
        d2 = np.where(t2 >= 0, d2, 1e9)
        a = d1 < d2
        tri = np.where(a, t1, t2)
        bar = np.where(a[:, None], b1, b2)
        ok = tri >= 0
        return np.where(ok, tri, 0), np.where(ok[:, None], bar, [[1.0, 0, 0]]), ok
