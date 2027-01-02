"""Fichiers livrés au jeu : un GLB par objet et par niveau de détail.

Les GLB sont écrits ici, octet par octet, sans Blender : le même objet redonne toujours le même fichier. Le format est
celui de l'Asset Library (tools/asset_library/lot_modeles.py) : échelle réelle en mètres, Y vers le haut comme le veut
glTF, pivot à la base, aucune image incorporée, collisions convexes nommées UCX_<modèle>_00.

Masques des sommets. Selon sa version, Unreal garde la couleur d'un glTF telle quelle ou lui applique la courbe sRGB
(0,5 ressort alors à 0,73). Plutôt que de parier, chaque sommet porte un témoin : le bleu vaut 0,5 partout. La matière
regarde ce qu'il est devenu et défait la même courbe sur les autres. L'alpha ne passe par aucune courbe.

    COLOR_0    rouge : ombre des creux ; vert : mousse ; bleu : témoin ; alpha : souplesse au vent, ou, si rien ne bouge, dépôt d'usage (0,5 : aucun)
               sur une plante (emplacement Feuillage), en linéaire : rouge, souplesse de 0 au pied à 1 à la pointe ;
               vert, décalage au hasard de la tige ; bleu, battement de la feuille ou du pétale ; alpha, ombre des creux
    TEXCOORD_1 u : classe d'usure (partie entière, table de `usure.py`) et teinte de la pièce (partie décimale) ;
               v : distance à l'arête usée la plus proche, en mètres (1 : rien ne s'use ici)
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np

from .formes import AO, BAT, BORD, DEPOT, HASARD, MATIERES, MOUSSE, TEINTE, VENT, Maille
from .usure import TEMPS, classes, feu, feuillage

TEMOIN = 0.5
SEUIL = 0.33                             # opacité au-dessus de laquelle une toile découpée se voit
# emplacement de matière : (planche peinte, matière maîtresse). Une corde n'a ni trou ni vent : opaque, elle coûte bien moins.
EMPLACEMENTS = {"Bois": ("Bois", "Plein"), "Metal": ("Metal", "Plein"), "Terre": ("Terre", "Plein"), "Cordage": ("Etoffe", "Cordage"),
                "Etoffe": ("Etoffe", "Souple"), "Filet": ("Etoffe", "Ajoure"), "Vivant": ("Vivant", "Ajoure"),
                "Jardin": ("Jardin", "Plein"), "Feuillage": ("Jardin", "Feuillage"), "Flamme": ("Terre", "Flamme")}      # terre, mousse, osier et pierre d'un côté, plantes de l'autre
TOILES = ("indigo1", "ivoire1", "garance1", "jute1", "broderie1")      # ce que la lumière traverse ; une corde, même au vent, reste opaque
OPAQUES = ("Bois", "Metal", "Terre", "Cordage")
AMPLITUDE_VENT = 0.20                    # mètres parcourus par un point tout à fait souple, par vent plein


def emplacements(m: Maille) -> np.ndarray:
    """Emplacement de matière de chaque triangle, dans l'ordre d'EMPLACEMENTS."""
    from .matieres import planches
    noms = list(EMPLACEMENTS)
    r = np.array([noms.index({"Etoffe": "Cordage"}.get(n, n)) for n in MATIERES])[m.m]
    e = m.m == MATIERES.index("Etoffe")
    if e.any():
        pl = planches()["Etoffe"]
        y = ((1 - m.uv[m.t].mean(1)[:, 1]) * pl.cote) % pl.cote
        dans = lambda n: (y > pl.zones[n].y - 0.004) & (y < pl.zones[n].y + pl.zones[n].h + 0.004)
        bouge = np.zeros(int(m.p.max()) + 1, bool)
        bouge[m.p[(m.c[m.t][:, :, VENT] > 0).any(1)]] = True            # toute la pièce suit le vent, ou aucun triangle
        r[e & bouge[m.p] & np.any([dans(n) for n in TOILES], axis=0)] = noms.index("Etoffe")
        r[e & dans("filet1")] = noms.index("Filet")
    r[feuillage(m)] = noms.index("Feuillage")
    r[feu(m)] = noms.index("Flamme")
    return r


def au_vent(m: Maille, lieu=None) -> list[str]:
    """Emplacements dont une partie bouge : un anneau de cuivre cousu à une toile a besoin, lui aussi, de la matière qui suit le vent."""
    lieu = emplacements(m) if lieu is None else lieu
    bouge = (m.c[m.t][:, :, VENT] > 0).any(1)
    return [nom for k, nom in enumerate(EMPLACEMENTS) if (bouge & (lieu == k)).any()]


def gltf(v):
    """Du repère de l'atelier (Z vers le haut) à celui de glTF (Y vers le haut), comme l'exporteur de Blender."""
    v = np.asarray(v, float)
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)


class _Glb:
    def __init__(self):
        self.d = {"asset": {"version": "2.0", "generator": "AELYRA decors"}, "scene": 0, "scenes": [{"nodes": []}],
                  "nodes": [], "meshes": [], "materials": [], "accessors": [], "bufferViews": [], "buffers": [{}]}
        self.octets = bytearray()

    def acces(self, a, genre, cible=None, bornes=False, normalise=False):
        a = np.ascontiguousarray(a)
        while len(self.octets) % 4:
            self.octets.append(0)
        vue = {"buffer": 0, "byteOffset": len(self.octets), "byteLength": a.nbytes}
        if cible:
            vue["target"] = cible
        self.d["bufferViews"].append(vue)
        self.octets += a.astype(a.dtype.newbyteorder("<")).tobytes()
        x = {"bufferView": len(self.d["bufferViews"]) - 1, "count": len(a), "type": genre,
             "componentType": {"f4": 5126, "u2": 5123, "u4": 5125}[a.dtype.str[1:]]}
        if normalise:
            x["normalized"] = True
        if bornes:
            x["min"], x["max"] = ([float(q) for q in f(0)] for f in (a.min, a.max))
        self.d["accessors"].append(x)
        return len(self.d["accessors"]) - 1

    def matiere(self, nom):
        for i, m in enumerate(self.d["materials"]):
            if m["name"] == f"M_Decor_{nom}":
                return i
        m = {"name": f"M_Decor_{nom}", "pbrMetallicRoughness": {"metallicFactor": 0.0, "roughnessFactor": 0.8}}
        if EMPLACEMENTS[nom][1] == "Ajoure":
            m |= {"alphaMode": "MASK", "alphaCutoff": SEUIL}
        if EMPLACEMENTS[nom][1] not in ("Plein", "Flamme"):
            m["doubleSided"] = True
        self.d["materials"].append(m)
        return len(self.d["materials"]) - 1

    def indices(self, t, n):
        return self.acces(t.astype(np.uint16 if n < 65535 else np.uint32).ravel(), "SCALAR", 34963)

    def noeud(self, nom, primitives):
        self.d["meshes"].append({"name": nom, "primitives": primitives})
        self.d["nodes"].append({"name": nom, "mesh": len(self.d["meshes"]) - 1})
        self.d["scenes"][0]["nodes"].append(len(self.d["nodes"]) - 1)

    def rend(self) -> bytes:
        while len(self.octets) % 4:
            self.octets.append(0)
        self.d["buffers"][0]["byteLength"] = len(self.octets)
        j = json.dumps(self.d, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode()
        j += b" " * (-len(j) % 4)
        b = bytes(self.octets)
        return struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(b)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(b), b"BIN\0") + b


SANS_USURE, SANS_SOL, MARGE = len(TEMPS), 16, 0.03


def usure_sommets(m: Maille, pose=True) -> np.ndarray:
    """Seconde texture : (classe + teinte, distance à l'arête). 16 s'ajoute à la classe de ce que la boue du sol n'atteint pas."""
    k = np.full(len(m.v), SANS_USURE)
    q = classes(m)
    k[m.t.ravel()] = np.repeat(np.where(q < 0, SANS_USURE, q), 3)
    u = k + (0 if pose else SANS_SOL) + MARGE + (1 - 2 * MARGE) * np.clip(m.c[:, TEINTE], 0, 1)
    return np.column_stack([u, np.where(k == SANS_USURE, 1.0, np.clip(m.c[:, BORD], 0, 1))])


def enveloppe(points):
    """Enveloppe convexe : sommets et triangles tournés vers le dehors."""
    from scipy.spatial import ConvexHull
    p = np.unique(np.round(np.asarray(points, float), 5), axis=0)
    h = ConvexHull(p)
    t = h.simplices
    c = p[h.vertices].mean(0)
    n = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    dehors = np.einsum("ij,ij->i", n, p[t].mean(1) - c) > 0
    t = np.where(dehors[:, None], t, t[:, ::-1])
    u, i = np.unique(t, return_inverse=True)
    return p[u], i.reshape(-1, 3)


def glb(nom: str, m: Maille, corps=(), pose=True) -> bytes:
    """Un objet et ses volumes de collision. `pose` : il touche le sol, sa base se salit."""
    g, prims, lieu = _Glb(), [], emplacements(m)
    for k, matiere in enumerate(EMPLACEMENTS):
        if not (lieu == k).any():
            continue
        q = m.garde(lieu == k)
        c = np.clip(q.c, 0, 1)
        couleur = c[:, [VENT, HASARD, BAT, AO]] if matiere == "Feuillage" else np.column_stack([c[:, AO], c[:, MOUSSE], np.full(len(c), TEMOIN), c[:, VENT] if c[:, VENT].max() > 0 else 0.5 + 0.5 * np.clip(q.c[:, DEPOT], -1, 1)])
        n = q.n / np.maximum(np.linalg.norm(q.n, axis=1, keepdims=True), 1e-9)
        prims.append({"attributes": {
            "POSITION": g.acces(gltf(q.v).astype(np.float32), "VEC3", 34962, bornes=True),
            "NORMAL": g.acces(gltf(n).astype(np.float32), "VEC3", 34962),
            "TEXCOORD_0": g.acces(np.column_stack([q.uv[:, 0], 1 - q.uv[:, 1]]).astype(np.float32), "VEC2", 34962),
            "TEXCOORD_1": g.acces(usure_sommets(q, pose).astype(np.float32), "VEC2", 34962),
            "COLOR_0": g.acces(np.round(couleur * 65535).astype(np.uint16), "VEC4", 34962, normalise=True)},
            "indices": g.indices(q.t, len(q.v)), "material": g.matiere(matiere), "mode": 4})
    g.noeud(nom, prims)
    for i, points in enumerate(corps):
        v, t = enveloppe(points)
        g.noeud(f"UCX_{nom}_{i:02d}", [{"attributes": {"POSITION": g.acces(gltf(v).astype(np.float32), "VEC3", 34962, bornes=True)}, "indices": g.indices(t, len(v)), "mode": 4}])
    return g.rend()


def mire() -> bytes:
    """Neuf marches dont tout est connu : l'import la relit avant tout le reste, et refuse d'aller plus loin si l'échelle,
    les axes, la seconde texture ou la collision ne sont pas ceux attendus. Marche k : x = 0,1 k, y = -0,03 k, teinte = k / 8,
    arête à 2 k centimètres."""
    from .matieres import planches
    v, c, t = [], [], []
    for i, x in enumerate(np.linspace(0, 1, 9)):
        k = 4 * i
        v += [(0.1 * i, -0.03 * i, 0), (0.1 * i + 0.09, -0.03 * i, 0), (0.1 * i + 0.09, -0.03 * i, 0.09), (0.1 * i, -0.03 * i, 0.09)]
        ligne = [0.0] * 9
        ligne[AO], ligne[MOUSSE], ligne[TEINTE], ligne[VENT], ligne[BORD] = x, 1 - x, x, 0.0, 0.02 * i
        c += [ligne] * 4
        t += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    v = np.array(v)
    uv = planches()["Bois"].uv("large1", v[:, 0], 0.05 + v[:, 2])      # au milieu d'une seule bande : une seule classe d'usure
    m = Maille(v, np.tile([0.0, -1, 0], (len(v), 1)), uv, np.array(c), np.array(t), np.zeros(len(t), int), np.zeros(len(t), int))
    coins = np.array([(x, y, z) for x in (0, 0.89) for y in (-0.24, 0) for z in (0, 0.09)])
    return glb("SM_Decor_Mire", m, [coins])


def lit(octets: bytes) -> dict:
    """Relit un GLB sans rien supposer : c'est ce que reçoit le jeu, et ce que les essais mesurent."""
    if len(octets) < 28:
        raise ValueError("GLB tronqué")
    magie, version, longueur = struct.unpack_from("<4sII", octets)
    taille, genre = struct.unpack_from("<I4s", octets, 12)
    if magie != b"glTF" or version != 2 or longueur != len(octets) or genre != b"JSON" or 28 + taille > longueur:
        raise ValueError("GLB invalide")
    d = json.loads(octets[20:20 + taille])
    nb, genre = struct.unpack_from("<I4s", octets, 20 + taille)
    if genre != b"BIN\0" or 28 + taille + nb != longueur:
        raise ValueError("GLB invalide")
    b = octets[28 + taille:]
    def tableau(i):
        a = d["accessors"][i]
        w = d["bufferViews"][a["bufferView"]]
        t = {5126: "<f4", 5123: "<u2", 5125: "<u4"}[a["componentType"]]
        c = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        if a["count"] * c * np.dtype(t).itemsize != w["byteLength"] or w["byteOffset"] + w["byteLength"] > len(b):
            raise ValueError("GLB invalide : tableau hors du fichier")
        x = np.frombuffer(b, t, a["count"] * c, w["byteOffset"])
        x = x / 65535.0 if a.get("normalized") else x
        return x.reshape(-1, c) if c > 1 else x
    r = {}
    for n in d["nodes"]:
        prims = []
        for p in d["meshes"][n["mesh"]]["primitives"]:
            q = {k: tableau(i) for k, i in p["attributes"].items()}
            q["indices"] = tableau(p["indices"]).astype(int).reshape(-1, 3)
            q["matiere"] = d["materials"][p["material"]]["name"] if "material" in p else None
            if q["indices"].max(initial=0) >= len(q["POSITION"]):
                raise ValueError("GLB invalide : indice hors du tableau")
            prims.append(q)
        r[n["name"]] = prims
    if d.get("images"):
        raise ValueError("images incorporées : les textures doivent rester à part")
    return r


def ecrit(chemin: Path, octets: bytes) -> None:
    """Écriture d'un seul geste : jamais de fichier à moitié écrit, même si la machine s'arrête."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_name(chemin.name + ".part")
    provisoire.write_bytes(octets)
    provisoire.replace(chemin)
