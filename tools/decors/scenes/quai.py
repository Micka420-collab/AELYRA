# SPDX-License-Identifier: GPL-3.0-or-later
"""Le Quai des Marées au couchant : les objets du lot, posés comme des gens les auraient laissés.

    python -m decors.scenes.quai --textures DOSSIER --sortie image.png [--taille 1600x900] [--echantillons 48] [--vue large]
"""
from __future__ import annotations

import argparse
import math
import time
from pathlib import Path

import numpy as np

from .. import rendu as R
from ..catalogue import fabrique
from ..matieres import planches
from ..ornements import Orneur as Artisan
from ..traces import TRACES
from ..vignettes import deplie
from . import doublures as D

EAU = -0.98

# vignettes : clé, x, y, cap en degrés (0 : façade vers -Y, vers la caméra)
GROUPES = [
    ("amarrage", -1.45, -0.35, 90), ("pile_de_caisses", 1.42, -1.30, -20), ("marchand_etoffes", 2.55, 2.20, -50), ("poissonnier", 0.55, 6.2, -36), ("banc_des_adieux", -0.42, 3.05, 66), ("partie_de_dames", 2.6, 6.9, 10),
    ("siege_du_guetteur", 3.7, 4.55, -72), ("chantier_de_calfat", 2.9, 11.2, 14), ("coin_de_peche", -1.35, 8.9, -92), ("pavois", -1.42, 5.0, -8), ("pavois", -1.42, 10.6, 0), ("pavois", 4.75, 0.55, -14), ("pavois", -1.42, 16.5, 0),
]
# objets seuls : clé, variante, x, y, z, cap
POSES = [
    ("casier_crabes", "pile", 0.62, 0.72, 0, 24), ("jarre", "recollee", 2.72, -1.62, 0, 40), ("presentoir", None, 1.25, 0.05, 0, -30), ("sac_sel", "pile", 3.95, -0.55, 0, -40), ("cargaison_bachee", None, 4.0, 9.2, 0, -80),
    ("lampadaire_nervure", "simple", -1.50, 1.75, 0, -90), ("lampadaire_nervure", "corde", -1.50, 7.6, 0, -90), ("lampadaire_nervure", "simple", -1.50, 13.6, 0, -90),
    ("bouee_phrase", "un", -1.30, 4.05, 0, -60), ("glene", "tas", -1.25, 6.2, 0, 0), ("bitte_vertebre", "nue", -1.48, 6.9, 0, 90), ("potence", None, -1.15, 12.2, 0, -96), ("cabestan", None, 1.2, 13.4, 0, 12),
    ("sechoir_filet", None, 1.2, 15.6, 0, -14), ("sechoir_poisson", None, 3.6, 13.4, 0, -78), ("poteau_directionnel", None, 0.20, 9.2, 0, 20), ("panneau_avis", None, 3.9, 8.0, 0, -62), ("charrette", None, 0.6, 11.0, 0, 200), ("brasero", None, 1.15, 8.35, 0, 0),
    ("barque", "a", -3.35, 1.75, EAU + 0.02 - 0.16, 97), ("barque", "a", -3.5, 9.6, EAU + 0.02 - 0.16, 84), ("lumignon_flottant", None, -3.0, -0.95, EAU - 0.02, 10), ("lumignon_flottant", None, -4.45, 3.9, EAU - 0.02, 60),
    ("lumignon_flottant", None, -5.4, 0.9, EAU - 0.02, 120), ("lumignon_flottant", None, -3.9, 6.4, EAU - 0.02, 10), ("lumignon_flottant", None, -6.6, 5.4, EAU - 0.02, 200), ("lumignon_flottant", None, -5.2, 10.0, EAU - 0.02, 90),
    ("lumignon_flottant", None, -8.2, 9.0, EAU - 0.02, 20), ("lumignon_flottant", None, -7.4, 14.0, EAU - 0.02, 20), ("feuilles_erable", "semis", -3.2, -0.6, EAU + 0.004, 0), ("feuilles_erable", "semis", -4.6, 1.2, EAU + 0.004, 90),
    ("feuilles_erable", "semis", 0.35, -1.0, 0.004, 0), ("feuilles_erable", "semis", 1.4, 3.8, 0.004, 40), ("feuilles_erable", "tas", 2.0, -2.35, 0.004, 20), ("feuilles_erable", "tas", -1.78, 1.05, 0.004, 90),
]

VUES = {   # position, point visé, focale, point net, ouverture
    "large": ((-0.95, -5.4, 1.72), (0.42, 3.4, 1.02), 27, (1.6, 1.0, 0.9), 7.0),
    "etal": ((0.25, -1.55, 1.52), (2.35, 2.3, 1.05), 40, (2.2, 1.9, 1.0), 4.0),
    "eau": ((-6.4, -3.2, 0.35), (-1.6, 3.2, 0.55), 32, (-2.6, 1.6, 0.4), 6.0),
    "detail": ((-0.30, -2.75, 0.92), (-1.45, -0.45, 0.30), 48, (-1.40, -0.75, 0.40), 3.2),
}


def monte(textures, vue="large", leger=False):
    A = Artisan(planches(), 7)
    R.neuf()
    mats = R.materiaux(textures)
    vu = {}
    def pose(cle, v, x, y, z=0.0, cap=0.0, rx=0.0, ry=0.0, puissance=34.0):
        if (cle, v) not in vu:
            vu[cle, v] = fabrique(cle, v, rayons=36 if leger else 72)
        p = vu[cle, v]
        o = R.objet(f"{cle}_{v}", p.m, mats, (x, y, z), cap, pose=not p.pendu)
        o.rotation_euler[0], o.rotation_euler[1] = math.radians(rx), math.radians(ry)
        c, s = math.cos(math.radians(cap)), math.sin(math.radians(cap))
        for f in p.feux:
            q = f["position"]
            R.point((x + c * q[0] - s * q[1], y + s * q[0] + c * q[1], z + q[2]), puissance * f["force"], f["couleur"], 0.045)
        return o
    for cle, v, x, y, z, cap in POSES:
        pose(cle, v, x, y, z, cap, puissance=11 if cle == "lumignon_flottant" else 34)
    for g, x, y, cap in GROUPES:
        objets, sol = deplie(g, x, y, 0.0, cap)
        for q in objets:
            pose(*q)
        for t, a, b, h, k in sol:
            R.trace(TRACES[t].zone, textures, (a, b, h + 0.010), k, TRACES[t].echelle)
    pose("ancre", None, 4.35, -1.35, 0.02, 62, rx=-24)
    # sol, bord du quai et mur
    D.dallage(A, mats, -1.55, 7.8, -6.2, 19.0)
    r = np.random.default_rng(5)
    marg = [A.bloc(0.62, 1.18, 0.30, 0.022, teinte=t).masque(1, m) for t, m in ((0.3, 0.05), (0.7, 0.2), (0.5, 0.0), (0.1, 0.3))]
    mur = [A.bloc(0.50, 0.78, 0.36, 0.020, teinte=t).masque(1, m) for t, m in ((0.3, 0.35), (0.6, 0.55), (0.5, 0.45), (0.1, 0.7))]
    for k, y in enumerate(np.arange(-6.2, 19.0, 1.20)):
        i = int(r.integers(4))
        R.objet(f"margelle_{i}", marg[i], mats, (-1.88 + r.normal(0, 0.006), y, -0.30 + 0.035 + r.normal(0, 0.004)), 180 * int(r.integers(2)))
    for n, z in enumerate((-0.64, -1.01, -1.38)):
        for y in np.arange(-6.2 + 0.4 * (n % 2), 19.0, 0.80):
            i = int(r.integers(4))
            R.objet(f"mur_{i}", mur[i], mats, (-1.86 + r.normal(0, 0.010), y, z), 180 * int(r.integers(2)))
    for y in np.arange(-3.0, 12.0, 1.05):
        pose("algues", "bord", -2.13, y + r.uniform(-0.2, 0.2), EAU + 0.42, -90)
        if r.random() < 0.7:
            pose("coquillages", "mur", -2.125, y + 0.4, EAU + 0.12, -90)
        if r.random() < 0.6:
            pose("mousse_pendante", "frange", -2.20, y, -0.262, -90)
    D.eau(EAU)
    # la façade : enseignes, appliques, lanternes et mousse sous l'avant-toit
    M = D.facade(A, mats, 5.15, 4.2, -90, 9.6, 3.05, ((-3.3, 1.2), (0.35, 1.2), (3.4, 1.0)), 2.05)
    for cle, v, a, z in (("enseigne", "poissonnier", -0.95, 2.42), ("enseigne", "cordier", 1.45, 2.42), ("enseigne", "voilier", 4.2, 2.42), ("applique_seve", None, -2.3, 1.95), ("applique_seve", None, 1.18, 1.75), ("filet_mural", None, -2.35, 0.0)):
        if cle != "filet_mural":
            q = M((a, -0.11, z))
            pose(cle, v, q[0], q[1], q[2], -90)
    for a in (-4.2, -1.5, 0.9, 3.4):
        q = M((a, -1.13, 2.98))
        pose("lanterne_seve", "petite", q[0], q[1], q[2], -90 + r.uniform(-20, 20), puissance=42)
    for a, v, e in ((-4.55, "frange", 0.75), (-3.1, "touffe", 0.8), (-0.35, "touffe", 0.9), (1.9, "frange", 0.55), (4.6, "frange", 0.8)):
        q = M((a, -1.16, 3.03))
        pose("mousse_pendante", v, q[0], q[1], q[2], -90).scale = (1, 1, e)
    q = M((2.05, -0.10, 2.20))
    pose("rideau_porte", "indigo", q[0], q[1], q[2], -90)
    for y in (4.18, 9.78):                # chaque guirlande part d'un mât de pavois et finit sur l'avant-toit
        pose("guirlande_lanternes", None, 1.465, y, 3.35, -15.9, puissance=42)
    pose("linge", None, 2.8, 14.6, 3.2, 14)
    # traces au sol
    for z, x, y, cap, e in (("flaque", -0.62, 2.1, 100, 1.7), ("flaque", 0.75, 4.4, 60, 2.2), ("fissures", 0.55, -2.4, 0, 1.7), ("fissures", 1.6, 5.0, 70, 1.8), ("feuilles_sol", 0.2, 0.0, 10, 2.0), ("feuilles_sol", -0.9, 1.0, 80, 2.0),
                            ("pas_mouille", -1.30, -1.55, -62, 1.0), ("pas_mouille", -0.98, -1.62, -66, 1.0), ("pas_mouille", -0.62, -1.82, -60, 1.0), ("pas_mouille", -0.28, -1.84, -58, 1.0), ("marelle", -0.25, 1.35, 78, 2.7)):
        R.trace(z, textures, (x, y, 0.010), cap, e)
    return A, mats


def eclaire():
    """Soleil bas derrière la ville, à gauche : contre-jour doré, ombres longues vers la caméra."""
    h, a = 10.5, 153.0      # hauteur et cap du soleil
    v = (math.cos(math.radians(h)) * -math.sin(math.radians(180 - a)) , math.cos(math.radians(h)) * -math.cos(math.radians(a)), math.sin(math.radians(h)))
    D.ciel_couchant(v, force=1.05)
    import bpy  # noqa: F401  (mathutils vient avec lui)
    from mathutils import Vector
    o = R.soleil(h, 0, 7.5, (1.0, 0.56, 0.25), 1.1)
    R.lampe((-4.5, -9.0, 6.5), (1.0, 2.0, 0.6), 7.0, 620, (1.0, 0.80, 0.62))        # le ciel derrière la caméra, rabattu sur le quai
    o.rotation_euler = Vector(v).to_track_quat("Z", "Y").to_euler()
    return v


def lointain():
    """Ville en terrasses sur la carapace, de l'autre côté du bassin. Elle ne masque pas le soleil du premier plan."""
    import bpy
    avant = set(bpy.data.objects)
    r = np.random.default_rng(21)
    roc = D.matiere("roc", (0.060, 0.058, 0.055), 0.9, grain=0.12)
    n = 48
    for (cx, cy, a, b, h) in ((-34, 74, 46, 26, 17), (22, 96, 40, 24, 13)):          # deux bosses de carapace
        v, f = [], []
        for i in range(12):
            t = i / 11
            for q in np.linspace(0, 2 * math.pi, n, endpoint=False):
                e = 1 + 0.05 * math.sin(5 * q) + 0.03 * math.sin(11 * q + 2)
                v.append((cx + a * e * math.cos(q) * math.cos(t * math.pi / 2), cy + b * e * math.sin(q) * math.cos(t * math.pi / 2), EAU - 0.5 + h * math.sin(t * math.pi / 2) ** 0.8))
        f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(11) for j in range(n)]
        D.maille("carapace", v, f, roc)
        for k in range(30):
            q, d = r.uniform(math.pi, 2 * math.pi), r.uniform(0.0, 0.92) ** 0.6
            x, y = cx + a * d * math.cos(q) * 0.9, cy + b * d * math.sin(q) * 0.9
            z = EAU - 0.5 + h * max(0.0, 1 - d ** 2) ** 0.42
            D.pagode(x, y, z - 1.2, r.uniform(3.2, 5.5), int(r.integers(1, 4)) + (2 if k < 2 else 0), k)
    # une jonque à voiles rouges, loin sur le bassin
    voile, coque = D.matiere("voile_loin", (0.34, 0.030, 0.018), 0.8), D.matiere("coque_loin", (0.050, 0.028, 0.017), 0.7)
    for (x, y, e, cap) in ((-13.5, 33, 1.0, 0.3), (-27, 52, 1.1, -0.2)):
        c = [(-5.2, 0.4, 2.2), (-4.2, 1.5, 1.4), (0, 1.9, 1.0), (4.0, 1.3, 1.6), (5.8, 0.1, 2.6)]
        v = [(p[0], s * p[1], p[2]) for s in (-1, 1) for p in c] + [(p[0] * 0.8, 0, -0.4) for p in c]
        f = [(i, i + 1, 10 + i + 1, 10 + i) for i in range(4)] + [(5 + i, 5 + i + 1, 10 + i + 1, 10 + i) for i in range(4)] + [(i, i + 1, 5 + i + 1, 5 + i) for i in range(4)]
        T = lambda p: (x + e * (p[0] * math.cos(cap) - p[1] * math.sin(cap)), y + e * (p[0] * math.sin(cap) + p[1] * math.cos(cap)), EAU + e * p[2])
        D.maille("jonque", [T(p) for p in v], f, coque)
        for mx, h, l in ((-2.6, 7.2, 3.2), (1.2, 9.4, 4.2)):
            D.maille("mat", [T((mx + a, b, z)) for z in (0.8, h + 0.8) for a, b in ((-0.07, -0.07), (0.07, -0.07), (0.07, 0.07), (-0.07, 0.07))], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], coque)
            m, k = 7, 5
            v = [T((mx - 0.35 * l + l * (j / k) * (1 - 0.18 * (i / m)) + 0.20 * i / m, 0.45 * math.sin(math.pi * j / k) + 0.08 * (i % 2), 1.9 + (h - 1.6) * i / m + 0.5 * (j / k) * (i / m))) for i in range(m + 1) for j in range(k + 1)]
            D.maille("voile", v, [(i * (k + 1) + j, i * (k + 1) + j + 1, (i + 1) * (k + 1) + j + 1, (i + 1) * (k + 1) + j) for i in range(m) for j in range(k)], voile, False)
    for o in set(bpy.data.objects) - avant:
        o.visible_shadow = False


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--textures", type=Path, required=True)
    a.add_argument("--sortie", type=Path, required=True)
    a.add_argument("--taille", default="1600x900")
    a.add_argument("--echantillons", type=int, default=48)
    a.add_argument("--vue", default="large", choices=tuple(VUES))
    a.add_argument("--leger", action="store_true")
    a.add_argument("--exposition", type=float, default=0.35)
    q = a.parse_args(argv)
    t0 = time.time()
    monte(q.textures, q.vue, q.leger)
    lointain()
    eclaire()
    p, vers, foc, net, ouv = VUES[q.vue]
    R.camera(p, vers, foc, ouv, net)
    print("montage", round(time.time() - t0, 1), "s", flush=True)
    t0 = time.time()
    taille = tuple(map(int, q.taille.split("x")))
    brut, prof = q.sortie.with_suffix(".brut.png"), q.sortie.with_suffix(".prof.png")
    R.tire(brut, taille, q.echantillons, q.exposition)
    loin = D.distances(prof, taille)
    D.brume(brut, prof, q.sortie, loin)
    R.halo(q.sortie, 0.55)
    print("rendu", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
