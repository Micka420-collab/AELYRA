# SPDX-License-Identifier: GPL-3.0-or-later
"""Pièces organiques : morceaux du corps libre de droits, affinés, gonflés en vêtement ou reposés.

La version dense est le morceau subdivisé (surface de Catmull-Clark) ; la version légère est le même
morceau réduit. Le détail fin (`relief3d`) est une fonction de la position au repos.
"""
from __future__ import annotations

import numpy as np

from .corps import COTES, DOIGTS, CorpsRecale, rotation_axe
from .maillage import Maillage, normales_soudees, unitaire
from .pieces import Leger, Piece


# ---- passerelle avec Blender ------------------------------------------------------------------
def vers_blender(nom, v, f, uv=None, fuv=None, att=None):
    import bpy
    me = bpy.data.meshes.new(nom)
    me.from_pydata(np.asarray(v, float).tolist(), [], np.asarray(f).tolist())
    if uv is not None:
        c = me.uv_layers.new(name="UV")
        c.data.foreach_set("uv", np.asarray(uv, np.float32)[np.asarray(fuv).ravel()].ravel())
    for k, x in (att or {}).items():
        a = me.attributes.new(k, "FLOAT", "POINT")
        a.data.foreach_set("value", np.asarray(x, np.float32))
    o = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def depuis_blender(o, attributs=()):
    """(sommets, triangles, uv par coin, attributs) après application des modificateurs."""
    import bpy
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    n, m = len(me.vertices), len(me.loop_triangles)
    v = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", v)
    t = np.empty(m * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", t)
    coins = np.empty(m * 3, np.int32)
    me.loop_triangles.foreach_get("loops", coins)
    uv = None
    if me.uv_layers:
        u = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[0].data.foreach_get("uv", u)
        uv = u.reshape(-1, 2)[coins].reshape(-1, 3, 2).astype(float)
    att = {}
    for k in attributs:
        x = np.empty(n, np.float32)
        me.attributes[k].data.foreach_get("value", x)
        att[k] = x.astype(float)
    r = v.reshape(-1, 3).astype(float), t.reshape(-1, 3).astype(np.int64), uv, att
    ev.to_mesh_clear()
    return r


def oublie(o):
    import bpy
    me = o.data
    bpy.data.objects.remove(o, do_unlink=True)
    if me.users == 0:
        bpy.data.meshes.remove(me)


def extrait(v, f, masque_faces, fuv=None):
    """Sous-maillage : (sommets, faces, faces UV, indices d'origine)."""
    f2 = f[masque_faces]
    util = np.unique(f2)
    rang = np.full(len(v), -1)
    rang[util] = np.arange(len(util))
    return v[util], rang[f2], (None if fuv is None else fuv[masque_faces]), util


def subdivise(v, f, niveaux, att=None, uv=None, fuv=None, simple=False):
    o = vers_blender("tmp_sub", v, f, uv, fuv, att)
    m = o.modifiers.new("s", "SUBSURF")
    m.levels = m.render_levels = niveaux
    m.subdivision_type = "SIMPLE" if simple else "CATMULL_CLARK"
    m.boundary_smooth = "PRESERVE_CORNERS"
    r = depuis_blender(o, tuple(att or ()))
    oublie(o)
    return r


def reduit(v, f, uv, fuv, triangles, att=None):
    """Réduction par contraction d'arêtes de Blender, qui respecte les coutures d'UV."""
    o = vers_blender("tmp_red", v, f, uv, fuv, att)
    n = sum(len(q) - 2 for q in f)
    if triangles < n:
        m = o.modifiers.new("d", "DECIMATE")
        m.ratio = triangles / n
        m.use_collapse_triangulate = True
    r = depuis_blender(o, tuple(att or ()))
    oublie(o)
    return r


def lisse_laplace(v, f, tours, force=0.5, fixe=None, masque=None):
    """Lissage de Taubin léger ; `fixe` garde des sommets en place, `masque` module la force."""
    q = np.asarray(f)
    a = np.concatenate([q[:, [i, (i + 1) % q.shape[1]]] for i in range(q.shape[1])])
    a = np.unique(np.sort(a, 1), axis=0)
    n = len(v)
    deg = np.bincount(a.ravel(), minlength=n).astype(float)
    k = np.ones(n) if masque is None else np.asarray(masque, float)
    if fixe is not None:
        k = np.where(fixe, 0, k)
    v = v.copy()
    for i in range(tours):
        for l in (force, -force * 0.92) if tours > 2 else (force,):
            s = np.zeros_like(v)
            for d in range(3):
                s[:, d] = np.bincount(a[:, 0], v[a[:, 1], d], minlength=n) + np.bincount(a[:, 1], v[a[:, 0], d], minlength=n)
            v += (l * k / np.maximum(deg, 1))[:, None] * (s - deg[:, None] * v) * (deg > 0)[:, None]
    return v


def bords(f):
    """Booléen des sommets situés sur un bord ouvert."""
    q = np.asarray(f)
    a = np.sort(np.concatenate([q[:, [i, (i + 1) % q.shape[1]]] for i in range(q.shape[1])]), 1)
    u, n = np.unique(a, axis=0, return_counts=True)
    r = np.zeros(int(q.max()) + 1, bool)
    r[u[n == 1].ravel()] = True
    return r


class Organique(Piece):
    def __init__(self, nom, matiere, haute: Maillage, v, t, uv_coins, relief3d=None, att_bas=None, **kw):
        super().__init__(nom, matiere, **kw)
        self.haute, self.relief3d = haute, relief3d
        self.nh = normales_soudees(haute.v, haute.t)
        self._v, self._t, self._uv = v, t, uv_coins
        self.poids_bas = att_bas or {}
        self._rayons = None

    def dense(self, pas=0.0) -> Maillage:
        m = self.haute.copie()
        if self.relief3d is not None:
            h, masques = self.relief3d(m.v, self.nh, m.att)
            m.v = m.v + self.nh * h[:, None]
            m.att.update(masques)
        m.att["zone"] = np.zeros(len(m.v))
        return m

    def leger(self, qualite=1.0) -> Leger:
        v, t, uv = self._v, self._t, self._uv
        n = normales_soudees(v, t)
        # échelle de l'îlot ramenée en centimètres
        a3 = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1).sum()
        e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
        a2 = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum()
        plan = uv * np.sqrt(a3 / max(a2, 1e-12))
        cle = np.column_stack([t.ravel(), np.round(plan.reshape(-1, 2) * 2000).astype(np.int64)])
        u, premier, inv = np.unique(cle, axis=0, return_index=True, return_inverse=True)
        idx = u[:, 0]
        nt = inv.reshape(-1, 3)
        pl = plan.reshape(-1, 2)[premier]
        ilot = _composantes(nt, len(idx))
        self.indice_bas = idx
        return Leger(v[idx], n[idx], nt, pl, pl, np.zeros(len(idx), int), ilot)

    # ---- détail au pixel : on retrouve la surface fine par lancer de rayons -----------------------
    def projette(self, p, n, portee=2.2):
        from .rayons import Tireur
        if self._rayons is None:
            self._rayons = Tireur(self.haute.v, self.haute.t)
        tri, bar, ok = self._rayons.plus_proche_le_long(p, n, portee)
        t = self.haute.t[tri]
        P = (self.haute.v[t] * bar[..., None]).sum(1)
        N = unitaire((self.nh[t] * bar[..., None]).sum(1))
        P, N = np.where(ok[:, None], P, p), np.where(ok[:, None], N, n)
        att = {k: (x[t] * bar).sum(1) for k, x in self.haute.att.items()}
        return P, N, att

    def releve(self, l: Leger, tri, bar):
        """Même contrat que `Plaque.releve` : le relief est lu sur la surface fine, trouvée par un rayon."""
        t = l.t[tri]
        p = (l.v[t] * bar[..., None]).sum(1)
        n = unitaire((l.n[t] * bar[..., None]).sum(1))
        P, N, att = self.projette(p, n)
        m = dict(att)
        if self.relief3d is not None:
            h, masques = self.relief3d(P, N, att)
            P = P + N * h[:, None]
            m.update(masques)
        return P, N, m, np.zeros(len(t), bool)


class Exemplaires(Organique):
    """Petite pièce dessinée et cuite une seule fois, puis posée à plusieurs endroits : maillons, boucles, clous.

    Toutes les copies partagent les mêmes pixels. `poses` : (rotation 3x3, position) de chaque copie, une échelle peut
    être fondue dans la rotation ; `poids_poses` : les os de chaque copie, {os: part}.
    """

    def __init__(self, nom, matiere, haute: Maillage, v, t, uv_coins, relief3d=None, poses=(), poids_poses=(), **kw):
        super().__init__(nom, matiere, haute, v, t, uv_coins, relief3d, None, **kw)
        self.poses, self.poids_poses = list(poses), list(poids_poses)
        self.scene = f"seul_{nom}"           # cuite dans son propre repère, sans l'ombre de ses voisines
        self.os = None

    def ajoute(self, rotation, position, poids: dict[str, float], echelle=1.0):
        self.poses.append((np.asarray(rotation, float) * echelle, np.asarray(position, float)))
        self.poids_poses.append(dict(poids))

    def une(self) -> Maillage:
        """Une seule copie, dans son propre repère."""
        return super().dense()

    def dense(self, pas=0.0) -> Maillage:
        from .maillage import fusionne
        r = []
        une = self.une()
        for rot, o in self.poses:
            m = une.copie()
            m.v = m.v @ rot.T + o
            r.append(m)
        return fusionne(r)


def _composantes(t, n):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    i = np.concatenate([t[:, 0], t[:, 1], t[:, 2]])
    j = np.concatenate([t[:, 1], t[:, 2], t[:, 0]])
    return connected_components(coo_matrix((np.ones(len(i)), (i, j)), shape=(n, n)), directed=False)[1]


# ---- poses de la main ----------------------------------------------------------------------------
def pose_main(corps: CorpsRecale, cote: str, flexions: dict[str, tuple[float, float, float]], pouce=None, ecart=0.0):
    """Sommets du corps avec les doigts pliés. Angles en degrés (base, milieu, bout)."""
    sq = corps.sq
    f = sum(unitaire(sq[f"{d}_01_{cote}"] - sq[f"hand_{cote}"]) for d in DOIGTS[1:])
    l = unitaire(sq[f"index_01_{cote}"] - sq[f"pinky_01_{cote}"])
    f = unitaire(f - (f @ l) * l)
    paume = np.cross(f, l) * (1 if cote == "l" else -1)
    # la paume regarde du côté où les doigts se plient déjà au repos
    pli = sq[f"middle_03_{cote}"] - sq[f"middle_01_{cote}"]
    if pli @ paume < 0:
        paume = -paume
    n = len(corps.v_tout)
    m = {k: (np.eye(3), np.zeros(3)) for k in corps.poids}

    def compose(a, r, p):
        """Rotation r autour du point p (au repos), suivie de la transformation du parent a."""
        ra, ta = a
        return ra @ r, ra @ (p - r @ p) + ta

    for d, angles in list(flexions.items()) + ([("thumb", pouce)] if pouce else []):
        t = (np.eye(3), np.zeros(3))
        for k, a in enumerate(angles):
            o = sq[f"{d}_0{k + 1}_{cote}"]
            if d == "thumb":
                axe, angle = a
                r = rotation_axe(axe[0] * f + axe[1] * l + axe[2] * paume, np.radians(angle))
            else:
                suite = sq[f"{d}_0{min(k + 2, 3)}_{cote}"] - sq[f"{d}_0{min(k + 1, 2)}_{cote}"]
                axe = np.cross(unitaire(suite), paume)
                r = rotation_axe(axe, np.radians(a))
            t = compose(t, r, o)
            m[f"{d}_0{k + 1}_{cote}"] = t
    v = np.zeros((n, 3))
    for k, w in corps.poids.items():
        r, t = m[k]
        actif = w > 0
        v[actif] += w[actif, None] * (corps.v_tout[actif] @ r.T + t)
    joints = {}
    for d in DOIGTS:
        for k in (1, 2, 3):
            parent = m[f"{d}_0{k - 1}_{cote}"] if k > 1 else (np.eye(3), np.zeros(3))
            joints[f"{d}_{k}"] = parent[0] @ sq[f"{d}_0{k}_{cote}"] + parent[1]
        r, t = m[f"{d}_03_{cote}"]
        bout = sq[f"{d}_03_{cote}"] + (sq[f"{d}_03_{cote}"] - sq[f"{d}_02_{cote}"]) * 0.9
        joints[f"{d}_4"] = r @ bout + t
    return v[: len(corps.v)], joints, dict(doigts=f, travers=l, paume=paume)


__all__ = ["COTES", "DOIGTS", "Exemplaires", "Organique", "vers_blender", "depuis_blender", "oublie", "extrait", "subdivise", "reduit",
           "lisse_laplace", "bords", "pose_main"]
