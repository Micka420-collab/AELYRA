"""Voir un Titan dans son paysage : le maillage du sculpteur ou la version de jeu, sa ville en boîtes, des arbres de 10 m.

    python -m tools.titans.corps.vue sortie.png profil,tete dos.bin corps.bin plaques.bin

Les vues nommées sont dans VUES. `composer` accepte n'importe quel maillage (P, N, C ou UV et carte, T, matière) et le rend en
une à trois secondes avec native/titans/regarder.cpp. C'est un juge d'atelier : la lumière finale est celle d'Unreal.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import numpy as np

RACINE = Path(__file__).resolve().parents[3]
VILLES = Path("/mnt/project-files/carte/villes/villes.json")
FILS = int(os.environ.get("AELYRA_FILS", "3"))
OPTIONS = ["-std=c++20", "-O3", "-march=native", "-ffast-math", "-fno-finite-math-only", "-Wall", "-Wextra", "-pthread"]
# lueur, métal, rugosité, carte, sol
MATIERES = {"carapace": (0, 0, .72, -1, 0), "peau": (0, 0, .82, -1, 0), "corne": (0, 0, .5, -1, 0), "seve": (.9, 0, .25, -1, 0), "oeil": (.10, 0, .10, -1, 0),
            "mur": (0, 0, .85, -1, 0), "toit": (0, 0, .45, -1, 0), "sol": (0, 0, .95, -1, 1), "feuille": (0, 0, .9, -1, 0)}
NUM = {n: i for i, n in enumerate(MATIERES)}


def lineaire(h):
    c = np.array([int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def outil(nom: str) -> Path:
    """Compile au besoin un programme de native/titans."""
    source, sortie = RACINE / f"native/titans/{nom}.cpp", RACINE / f"build/titans/{nom}"
    dates = [p.stat().st_mtime for p in [source, *source.parent.glob("*.hpp")]]
    if not sortie.exists() or sortie.stat().st_mtime < max(dates):
        sortie.parent.mkdir(parents=True, exist_ok=True)
        tmp = sortie.with_suffix(f".{os.getpid()}")
        subprocess.run(["g++", *OPTIONS, str(source), "-o", str(tmp)], check=True)
        tmp.replace(sortie)
    return sortie


def lire(chemin) -> dict:
    """Un maillage écrit par `sculpter maille`."""
    b = Path(chemin).read_bytes()
    n, m = struct.unpack_from("<2i", b)
    o, out = 8, {}
    for nom, k in (("P", 3), ("N", 3), ("C", 3), ("A", 1)):
        out[nom] = np.frombuffer(b, "<f4", n * k, o).reshape((n, 3) if k == 3 else (n,)).copy()
        o += 4 * n * k
    out["matiere"], out["os"] = np.frombuffer(b, "u1", n, o).copy(), np.frombuffer(b, "u1", n, o + n).copy()
    o += 2 * n
    out["piece"], out["enfoui"], out["dehors"] = (np.frombuffer(b, t, n, o + 4 * n * k).copy() for k, t in enumerate(("<i4", "<f4", "<f4")))
    o += 12 * n
    out["T"] = np.frombuffer(b, "<u4", m * 3, o).reshape(m, 3).astype(np.int64)
    out["noms"] = b[o + 12 * m:].decode().split()
    return out


def ecrire(chemin, m: dict):
    """Le contraire de `lire`."""
    with open(chemin, "wb") as f:
        f.write(struct.pack("<2i", len(m["P"]), len(m["T"])))
        for nom, t in (("P", "<f4"), ("N", "<f4"), ("C", "<f4"), ("A", "<f4"), ("matiere", "u1"), ("os", "u1"), ("piece", "<i4"), ("enfoui", "<f4"), ("dehors", "<f4"), ("T", "<u4")):
            f.write(np.ascontiguousarray(m[nom], t).tobytes())
        f.write("".join(f"{n}\n" for n in m["noms"]).encode())


# ---------------------------------------------------------------- décor : triangles libres (P, N, C, matière)
def _libre(P, C, M):
    P = np.asarray(P, float)
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    C = np.asarray(C, float)
    return P, np.repeat(n[:, None], 3, 1), np.repeat(C[:, None], 3, 1) if C.ndim == 2 else C, np.asarray(M, np.int32)


def _boites(c, t, yaw, teinte, faite=0.0):
    P, C, M = [], [], []
    for (x, y, z), (w, d, h), a, k in zip(c, t, yaw, teinte):
        ca, sa = math.cos(a), math.sin(a)
        def v(i, j, l):
            return (x + ca * i * w / 2 - sa * j * d / 2, y + sa * i * w / 2 + ca * j * d / 2, z + l)
        hm = h * (1 - faite)
        murs = [[v(-1, -1, 0), v(1, -1, 0), v(1, -1, hm), v(-1, -1, hm)], [v(1, 1, 0), v(-1, 1, 0), v(-1, 1, hm), v(1, 1, hm)],
                [v(1, -1, 0), v(1, 1, 0), v(1, 1, hm), v(1, -1, hm)], [v(-1, 1, 0), v(-1, -1, 0), v(-1, -1, hm), v(-1, 1, hm)]]
        toits = []
        if faite:
            e = 1.14
            toits = [[v(-e, -e, hm - .35), v(e, -e, hm - .35), v(e, 0, h), v(-e, 0, h)], [v(e, e, hm - .35), v(-e, e, hm - .35), v(-e, 0, h), v(e, 0, h)]]
            for s in (-1, 1):
                P.append([v(s, -s, hm), v(s, s, hm), v(s, 0, h)]), M.append(NUM["mur"]), C.append(k)
        else:
            murs.append([v(-1, -1, h), v(1, -1, h), v(1, 1, h), v(-1, 1, h)])
        for f, m in [(f, "mur") for f in murs] + [(f, "toit") for f in toits]:
            for tri in ((0, 1, 2), (0, 2, 3)):
                P.append([f[i] for i in tri]), M.append(NUM[m]), C.append((0.040, 0.115, 0.135) if m == "toit" else k)
    return _libre(P, C, M)


def _arbres(p, h, teinte, cotes=5):
    """Des houppes : deux cônes tronqués, assez pour lire dix mètres."""
    a = np.arange(cotes) / cotes * 2 * np.pi
    prof = [(0.05, 0.12), (0.40, 0.35), (0.26, 0.75), (0.0, 1.0)]
    P, C = [], []
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        for i in range(cotes):
            b, d = a[i], a[(i + 1) % cotes]
            q = np.array([(r0 * np.cos(b), r0 * np.sin(b), z0), (r0 * np.cos(d), r0 * np.sin(d), z0), (r1 * np.cos(d), r1 * np.sin(d), z1), (r1 * np.cos(b), r1 * np.sin(b), z1)])
            for t in ((0, 1, 2), (0, 2, 3)):
                P.append(q[list(t)])
    P = np.array(P)
    p, h = np.asarray(p, float), np.asarray(h, float)
    Q = (P[None] * h[:, None, None, None] + p[:, None, None]).reshape(-1, 3, 3)
    C = np.repeat(np.asarray(teinte, float), len(P), 0)
    return _libre(Q, C, np.full(len(Q), NUM["feuille"]))


def ville(ident="ostrelle", z0=410.0):
    """La ville en boîtes : maisons, tours, sol, terrasse, ponton. Le plan a son y vers tribord : on le retourne ici."""
    v = next(c for c in json.loads(VILLES.read_text()) if c["zone"] == ident)
    alea = np.random.default_rng(3)
    c, t, a, k = [], [], [], []
    for p in v["pieces"]:
        if p["part"] in ("house", "stall"):
            x, y, z = p["p"]
            c.append((x, -y, z0 + z)), t.append(p["size_m"]), a.append(-math.radians(p["yaw_deg"])), k.append(lineaire("#CDBF9F") * alea.uniform(0.7, 1.0))
    lots = [_boites(c, t, a, k, 0.42)]
    tours = [((x, -y, z0 + z), (1.5 * l["r_m"], 1.5 * l["r_m"], l["h_m"])) for l in v["landmarks"] for x, y, z in [l["p"]]]
    lots.append(_boites([q[0] for q in tours], [q[1] for q in tours], [0] * len(tours), [lineaire("#CDBF9F")] * len(tours), 0.3))
    lots.append(_arbres([(p["p"][0], -p["p"][1], z0 + p["p"][2]) for p in v["trees"]], [9 * p["scale"] for p in v["trees"]],
                        [lineaire("#8E3526" if p["species"] == "tide_maple" else "#52683A") for p in v["trees"]]))
    s = np.array(v["outline"], float)
    s[:, 1] *= -1
    def dalle(pts, z, teinte):
        pts = np.asarray(pts, float)
        m = pts.mean(0)
        P = np.array([[(*m, z), (*pts[i], z), (*pts[(i + 1) % len(pts)], z)] for i in range(len(pts))])
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])[:, 2]
        P[n < 0] = P[n < 0][:, ::-1]
        return _libre(P, np.repeat(lineaire(teinte)[None], len(P), 0), np.full(len(P), NUM["mur"]))
    lots.append(dalle(s, z0, "#8F8674"))
    # parapet : la tranche entre la carapace et le pavé
    q = np.roll(s, -1, 0)
    P = np.concatenate([np.stack([np.c_[s, np.full(len(s), z0 - 3)], np.c_[q, np.full(len(s), z0 - 3)], np.c_[q, np.full(len(s), z0 + 1)]], 1),
                        np.stack([np.c_[s, np.full(len(s), z0 - 3)], np.c_[q, np.full(len(s), z0 + 1)], np.c_[s, np.full(len(s), z0 + 1)]], 1)])
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    P[(n[:, :2] * P[:, :, :2].mean(1)).sum(1) < 0] = P[(n[:, :2] * P[:, :, :2].mean(1)).sum(1) < 0][:, ::-1]
    lots.append(_libre(P, np.repeat(lineaire("#9A8F78")[None], len(P), 0), np.full(len(P), NUM["mur"])))
    r = v["upper"]["rect_m"]
    haut = np.array([q for q in s if q[0] < r[1] and abs(q[1]) < r[3]] + [(r[1], y) for y in np.linspace(-r[3], r[3], 9)])
    lots.append(dalle(haut[np.argsort(np.arctan2(haut[:, 1], haut[:, 0] + 150))], z0 + v["upper"]["z_m"], "#9C927F"))
    j = v["pier"]
    lots.append(_boites([(0, -(j["root_m"] + j["reach_m"]) / 2, z0 - 3)], [(j["width_m"], j["reach_m"] - j["root_m"], 3)], [0], [lineaire("#7A5F42")]))
    return tuple(np.concatenate([l[i] for l in lots]) for i in range(4))


def paysage(graine=5, n=9000, rayon=2600.0, centre=(0.0, 0.0)):
    """Le sol, et des bosquets dont les arbres font dix mètres : c'est eux qui disent la taille de la bête."""
    g = np.linspace(-1, 1, 61)
    g = np.sign(g) * np.abs(g) ** 3.2 * 16000.0                      # serré sous l'œil : rien ne se perd au plan proche
    x, y = (a.ravel() + c for a, c in zip(np.meshgrid(g[:-1], g[:-1], indexing="ij"), centre))
    x1, y1 = (a.ravel() + c for a, c in zip(np.meshgrid(g[1:], g[1:], indexing="ij"), centre))
    q = np.stack([np.stack([x, y], 1), np.stack([x1, y], 1), np.stack([x1, y1], 1), np.stack([x, y1], 1)], 1)
    q = np.concatenate([q, np.zeros((len(q), 4, 1))], 2)
    p = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    sol = (p, np.broadcast_to((0, 0, 1.0), p.shape).copy(), np.ones(p.shape), np.full(len(p), NUM["sol"], np.int32))
    alea = np.random.default_rng(graine)
    centres = alea.uniform(-rayon, rayon, (170, 2))
    p = centres[alea.integers(0, len(centres), n)] + alea.normal(0, 1, (n, 2)) * alea.uniform(18, 95, (n, 1))
    p = p[(np.abs(np.abs(p[:, 1]) - 170) > 62)]                      # les deux pistes restent nues
    t = lineaire("#3E5230") * alea.uniform(0.55, 1.25, (len(p), 1)) + alea.uniform(0, 0.02, (len(p), 1)) * np.array([1.0, 0.6, 0.1])
    arbres = _arbres(np.c_[p, np.zeros(len(p))], alea.uniform(6, 13, len(p)), t)
    return arbres, sol


VUES = {
    # nom : (œil, visée, focale en mm sur 36)
    "profil": ((20, -3300, 300), (20, 0, 268), 68),
    "profil_babord": ((20, 3300, 300), (20, 0, 268), 68),
    "trois_quarts": ((1750, -1500, 420), (110, 0, 275), 50),
    "trois_quarts_bas": ((1500, -1150, 14), (150, 0, 300), 34),
    "arriere": ((-1750, 1400, 460), (-60, 0, 290), 50),
    "face": ((2500, 0, 300), (0, 0, 300), 72),
    "dessus": ((10, -900, 2300), (10, 0, 300), 50),
    "dessous": ((330, -330, 2), (120, 60, 300), 20),
    "ventre": ((250, -20, 2), (-120, 10, 260), 20),
    "ville_avant": ((60, -20, 423), (300, 6, 440), 28),
    "ville_arriere": ((-60, 14, 436), (-330, -6, 446), 28),
    "quai": ((-20, -147, 412), (260, -120, 420), 30),
    "flanc": ((60, -560, 400), (110, -150, 372), 40),
    "flanc_pres": ((250, -330, 405), (130, -165, 375), 40),
    "epaule": ((640, -420, 330), (380, -60, 350), 34),
    "tete": ((960, -330, 380), (690, 0, 385), 42),
    "tete_profil": ((715, -620, 385), (690, 0, 400), 50),
    "tete_face": ((1180, 0, 350), (690, 0, 390), 50),
    "tete_bas": ((900, -170, 150), (690, 0, 370), 34),
    "oeil": ((800, -170, 385), (724, -40, 383), 50),
    "collerette": ((420, -330, 520), (250, 0, 420), 36),
    "lames": ((-120, -300, 560), (-370, 0, 420), 36),
    "patte": ((640, -470, 20), (420, -150, 150), 32),
    "pied": ((620, -300, 6), (432, -170, 40), 40),
    "queue": ((-860, -420, 330), (-600, 0, 320), 36),
}


def composer(maillages, chemin, oeil, visee, focale=50.0, taille=(1600, 900), soleil=(33.0, -108.0), avec_ville=True, surechantillon=2, avec_paysage=True, cartes=(), brume=1 / 7500, exposition=0.62, extra=()):
    """Rend des maillages {P, N, T, matiere, et C + A (par sommet) ou UV (par coin) + carte (indice)}. `cartes` : liste de (BC, N, ORM) en uint8 RGB."""
    lots = []                                                        # P, N, C, A, UV, tangente, M
    mats = [list(v) + [0, 0] for v in MATIERES.values()]
    for m in maillages:
        t = m["T"].astype(np.int64)
        k = len(t)
        N = m["N"][t] if len(m["N"]) == len(m["P"]) else m["N"].reshape(-1, 3, 3)
        C = m["C"][t] if "C" in m else np.ones((k, 3, 3))
        A = m["A"][t] if "A" in m else np.ones((k, 3))
        U = m["UV"].reshape(k, 3, 2) if "UV" in m else np.zeros((k, 3, 2))
        G = m["tangente"].reshape(k, 3, 4) if "tangente" in m and "UV" in m else np.zeros((k, 3, 4))
        mat = m["matiere"]
        M = (mat[t[:, 0]] if len(mat) == len(m["P"]) and len(mat) != k else mat).astype(np.int32)
        if "carte" in m:                                             # une copie des matières, liée à sa carte
            base = len(mats)
            for v in list(MATIERES.values())[:5]:
                mats.append([v[0], v[1], v[2], m["carte"], 0, 0, 0])
            M = M + base
        lots.append((m["P"][t], N, C, A, U, G, M))
    def decor(l):
        p, n, c, mm = l
        return p, n, c, np.ones((len(p), 3)), np.zeros((len(p), 3, 2)), np.zeros((len(p), 3, 4)), mm
    if avec_ville:
        lots.append(decor(ville()))
    lots += [decor(e) for e in extra]
    n_ombre = sum(len(l[0]) for l in lots)
    if avec_paysage:
        arbres, sol = paysage(centre=(oeil[0], oeil[1]))
        lots.append(decor(arbres))
        lots.append(decor(sol))
    P, N, C, A, U, G, M = (np.concatenate([l[i] for l in lots]) for i in range(7))
    oeil, visee = np.asarray(oeil, float), np.asarray(visee, float)
    vers = (oeil - visee) / np.linalg.norm(oeil - visee)
    droite = np.cross((0, 0, 1.0), vers)
    droite /= np.linalg.norm(droite)
    haut = np.cross(vers, droite)
    tx = 18.0 / focale
    es, az = map(math.radians, soleil)
    vs = (math.cos(es) * math.cos(az), math.cos(es) * math.sin(az), math.sin(es))
    with tempfile.TemporaryDirectory() as d:
        scene, image = Path(d) / "s.bin", Path(d) / "i.ppm"
        with open(scene, "wb") as o:
            o.write(struct.pack("<8i", taille[0], taille[1], surechantillon, len(P), len(mats), len(cartes), FILS, n_ombre))
            for v in (droite, haut, vers, oeil, (tx, tx * taille[1] / taille[0]), vs, (3.05, 2.55, 1.95), (0.72, 0.78, 0.82), (0.20, 0.36, 0.66), (brume, exposition)):
                o.write(np.asarray(v, np.float32).tobytes())
            for v in (P, N, C, A, U, G):
                o.write(np.ascontiguousarray(v, np.float32).tobytes())
            o.write(M.astype(np.int32).tobytes())
            o.write(np.asarray(mats, np.float32).tobytes())
            for c in cartes:
                o.write(struct.pack("<i", c[0].shape[0]))
                for im in c:
                    o.write(np.ascontiguousarray(im[..., :3], np.uint8).tobytes())
        subprocess.run([str(outil("regarder")), str(scene), str(image)], check=True)
        from PIL import Image
        Image.open(image).save(chemin)
    return chemin


def main(arg):
    sortie, vues, fichiers = arg[0], arg[1].split(","), arg[2:]
    m = [lire(f) for f in fichiers]
    for v in vues:
        o, c, f = VUES[v]
        dest = sortie if len(vues) == 1 else str(Path(sortie).with_name(f"{Path(sortie).stem}_{v}.png"))
        composer(m, dest, o, c, f)
        print(dest)


if __name__ == "__main__":
    main(sys.argv[1:])
