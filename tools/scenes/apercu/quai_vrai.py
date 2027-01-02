# SPDX-License-Identifier: GPL-3.0-or-later
"""Le vrai quai d'Oréa, reconstruit hors d'Unreal : mâts, haubans, treuils, cabanes, étals, arbres, maisons.

    git archive origin/astra/sauvegarde-orea assets/blender/orea_01/Source | tar x -C sources
    python tools/scenes/apercu/quai_vrai.py sources/assets/blender/orea_01/Source Positions-quai.json quai.npz [design/scenes/quai_releve.json]

Les modèles du quai sont écrits par du code Blender, gardé dans la branche astra/sauvegarde-orea. Ce code est rejoué ici sans rien
exporter, puis chaque modèle est posé à la place relevée dans le niveau L_Quai. Le résultat tombe à quelques centimètres des boîtes
mesurées dans Unreal. Il sert à l'aperçu, et il donne la carte des solides que lit lieu.py : dans le niveau, treuils, haubans,
auvents et couronnes d'arbres n'ont pas de collision, donc aucun tracé ne les trouve.

Demande bpy, numpy et scipy. Repères : le fichier .npz est en mètres, x est, y nord, z comme dans Positions-quai.json ; la carte des
solides est dans le repère des gestes : x est, y SUD, z = 0 sur les planches.
"""
import base64
import json
import math
from pathlib import Path
import sys
import tempfile
import zlib

import bpy  # noqa: F401
import bmesh  # noqa: F401
import numpy as np
from scipy.ndimage import label

LOTS = "amarres pontons vigie metiers primeveres inventaire averse chemins ruevivante annexes ruedunord parvis ramures".split()
# ce que la scène ne voit jamais, ou que d'autres ont remplacé
LOIN = {"OR_Carapace", "OR_Bassin", "OR_Halle", "OR_Prairie", "OR_HerbesDesRemparts", "OR_FeteDesVoeux", "OR_PromenadeRoyale", "OR_Versants", "OR_Aiguilles", "OR_Bosquets", "OR_Bordures", "OR_ToursDuSoleil", "OR_PorteAstrale"}
ZONE = (-190, -95, -30, 32)                                   # ouest, est, sud, nord
SOLS = ("OR_Parvis", "Passage_Pierres", "Passage_Petales", "OR_PromenadeNord")       # on marche dessus
VIVANTS = ("SK_", "Kwang", "Yin")                               # des gens et des bêtes : ils ne sont pas du décor
COFFRE = ("SK_Coffre",)
SOUFFLES = ("VentDuVerger",)                                    # le vent et ses pétales : un effet, on passe au travers
ARBRES = ("PommierFruits", "CheneFeuille", "AmandierFleurs", "ArbreSolaire")          # le hasard du feuillage ne se rejoue pas : la couronne bouge d'un mètre
PLANCHES = 78.018
ETAGES = (("bas", (-168., -8., 0.), (-114., 20., 3.), (.1, .1, .1)), ("haut", (-172., -8., 3.), (-112., 28., 33.), (.2, .2, .2)))


def rejouer(sources):
    """Rejoue les fichiers du quai et garde chaque modèle tel que son code l'écrit : {nom: (points, triangles, couleur, lissé)}."""
    tmp = Path(tempfile.mkdtemp(prefix="quai-")) / "Source"
    tmp.mkdir()
    g = {"__name__": "atelier", "__file__": str(tmp / "atelier.py")}
    lire = lambda nom: (sources / f"{nom}.py").read_text("utf-8-sig")
    exec(compile(lire("atelier").split("def finish():")[0], "atelier.py", "exec"), g)
    g["src"] = sources
    exec(compile(lire("utils"), "utils.py", "exec"), g)
    modeles = {}

    def fini(m, biseau=0.):
        modeles[m.name] = m

    def garder(nom, *_, **__):
        if g["m"].name == nom:
            modeles[nom] = g["m"]

    def inclure(nom):
        exec(compile(lire(nom), nom + ".py", "exec"), g)
        brancher()

    def brancher():
        g.update(done=fini, save_blend=lambda n: None, fbx=garder, include=inclure)

    brancher()
    for nom in LOTS:
        g["random"].seed(1313)
        inclure(nom)
    teintes = {k: [v / 255 for v in bytes.fromhex(c)] for k, c in g["palette"].items()}
    for k, m in g["mats"].items():                             # couleurs ajoutées en route par certains fichiers
        teintes.setdefault(k, [min(1., max(0., v)) ** (1 / 2.2) for v in m.diffuse_color[:3]])
    noms = list(teintes)
    r = {}
    for nom, m in modeles.items():
        t, c, s = [], [], []
        for f, coul, lisse in zip(m.f, m.c, m.s):
            for i in range(1, len(f) - 1):
                t.append((f[0], f[i], f[i + 1]))
                c.append(noms.index(coul))
                s.append(lisse)
        r[nom] = (np.array([tuple(p) for p in m.v], float), np.array(t, np.int32), np.array(c, np.int16), np.array(s, bool))
    return r, noms, np.array(list(teintes.values()))


def poser(modeles, positions):
    """Chaque acteur du niveau, à sa place. Rend le maillage, les noms, et les boîtes de ce qui n'a pas de source."""
    v_, t_, c_, s_, o_, noms, boites, n = [], [], [], [], [], [], [], 0
    pire = [(0., ""), (0., "")]
    for a in positions["acteurs"]:
        c, d = np.array(a["centre"]), np.array(a["dimensions"])
        if a["nom"] in LOIN or not (max(d) > 20 and a["nom"].startswith("OR_") or ZONE[0] < c[0] < ZONE[1] and ZONE[2] < c[1] < ZONE[3]):
            continue
        for m in a["mailles"]:
            quoi = m["maillage"].split("/")[-1]
            if quoi not in modeles:
                if not a["nom"].startswith(SOUFFLES) and (not quoi.startswith(VIVANTS) or quoi.startswith(COFFRE)):
                    boites.append((a["nom"], *c, *d))
                continue
            v, t, coul, lisse = modeles[quoi]
            w = -math.radians(a["cap"])                         # le cap d'Unreal tourne dans l'autre sens, y y est inversé
            r = np.array([[math.cos(w), -math.sin(w), 0], [math.sin(w), math.cos(w), 0], [0, 0, 1]])
            p = v * np.array(a["echelle"]) @ r.T + np.array(a["position"])
            milieu = (v.max(0) + v.min(0)) / 2 * np.array(a["echelle"])          # Unreal tourne la boîte du modèle, pas ses points
            ecart = np.abs(r @ milieu + np.array(a["position"]) - c).max() if len(a["mailles"]) == 1 else 0.
            arbre = quoi in ARBRES
            pire[arbre] = max(pire[arbre], (ecart, a["nom"]))
            if ecart > (1.1 if arbre else .30):
                raise ValueError(f"{a['nom']} tombe à {ecart:.2f} m de sa place relevée dans Unreal")
            v_.append(p)
            t_.append(t + n)
            c_.append(coul)
            s_.append(lisse)
            o_.append(np.full(len(t), len(noms), np.int16))
            noms.append(a["nom"])
            n += len(p)
    print("plus grand écart avec le niveau : " + ", ".join(f"{e * 100:.1f} cm ({n})" for e, n in pire))
    return (*(np.concatenate(q) for q in (v_, t_, c_, s_, o_)), noms, boites)


def solides(v, t, c, o, noms, palette, boites):
    """La carte que lit lieu.py : des cases de dix centimètres là où l'on marche, de vingt au-dessus."""
    w = v * [1, -1, 1] - [0, 0, PLANCHES]
    feuille = np.isin(c, [i for i, k in enumerate(palette) if k.startswith("ramure_")])
    dehors = np.isin(o, [i for i, k in enumerate(noms) if k in SOLS])
    hasard = np.random.default_rng(3)
    r = []
    for nom, a, b, pas in ETAGES:
        a, b, pas = (np.array(q) for q in (a, b, pas))
        n = np.round((b - a) / pas).astype(int)
        etage = {"nom": nom, "origine": a.tolist(), "pas": pas.tolist(), "taille": n.tolist()}
        for cle, masque in (("dur", ~feuille & ~dehors), ("feuilles", feuille)):
            plein = np.zeros(n, bool)
            p = w[t[masque]]
            p = p[((p.max(1) > a) & (p.min(1) < b)).all(1)]
            for lot in np.array_split(p, 24):
                aire = np.linalg.norm(np.cross(lot[:, 1] - lot[:, 0], lot[:, 2] - lot[:, 0]), axis=1) / 2
                long = np.linalg.norm(lot - np.roll(lot, 1, 1), axis=2).max(1, initial=0)
                k = np.repeat(np.arange(len(lot)), np.ceil(aire / .0016).astype(int) + np.ceil(long / .05).astype(int) + 2)
                u = hasard.random((len(k), 2))
                u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
                u[hasard.random(len(k)) < .25, 1] = 0           # et le long d'une arête : les fils minces n'ont presque pas d'aire
                q = lot[k, 0] + (lot[k, 1] - lot[k, 0]) * u[:, :1] + (lot[k, 2] - lot[k, 0]) * u[:, 1:]
                i = np.floor((q[q[:, 2] > .07] - a) / pas).astype(int)
                i = i[((i >= 0) & (i < n)).all(1)]
                plein[i[:, 0], i[:, 1], i[:, 2]] = True
            if cle == "dur":
                for _, x, y, z, *d in boites:
                    m = np.array([x, -y, z - PLANCHES])
                    i, j = (np.clip(np.round((m + s * np.array(d) * .46 - a) / pas), 0, n).astype(int) for s in (-1, 1))
                    plein[i[0]:j[0], i[1]:j[1], i[2]:j[2]] = True
            brut = base64.b64encode(zlib.compress(np.packbits(plein).tobytes(), 9)).decode()
            etage[cle] = [brut[k:k + 200] for k in range(0, len(brut), 200)]
        r.append(etage)
    return r


def repertoire(v, t, o, noms, boites):
    """Le nom et la boîte de chaque objet, pour dire ce que l'on touche. Les grands assemblages sont comptés morceau par morceau."""
    w = v * [1, -1, 1] - [0, 0, PLANCHES]
    a, b = np.array([-172., -8, 0]), np.array([-112., 28, 34])
    r = []
    for i, nom in enumerate(noms):
        if nom in SOLS:
            continue
        p = w[np.unique(t[o == i])]
        p = p[((p > a) & (p < b)).all(1)]
        if not len(p):
            continue
        morceaux = [p]
        if nom.startswith("OR_"):
            k = np.floor((p - a) / .25).astype(int)
            grille = np.zeros(np.ceil((b - a) / .25).astype(int), bool)
            grille[tuple(k.T)] = True
            n = label(grille, np.ones((3, 3, 3)))[0][tuple(k.T)]
            morceaux = [p[n == j] for j in range(1, n.max() + 1)]
        r += [[nom, *np.round(np.r_[q.min(0), q.max(0)], 2).tolist()] for q in morceaux if np.ptp(q, axis=0).max() > .6]
    for nom, x, y, z, *d in boites:
        m = np.array([x, -y, z - PLANCHES])
        r.append([nom, *np.round(np.r_[m - np.array(d) / 2, m + np.array(d) / 2], 2).tolist()])
    return r


def main(sources, positions, sortie, releve=None):
    modeles, palette, teintes = rejouer(Path(sources))
    v, t, c, s, o, noms, boites = poser(modeles, json.loads(Path(positions).read_text("utf-8")))
    np.savez(sortie, v=v.astype(np.float32), t=t, c=c, s=s, o=o, noms=np.array(noms), palette=np.array(palette), rgb=teintes, boites=np.array([b[1:] for b in boites]), boites_noms=np.array([b[0] for b in boites]))
    print(f"{len(noms)} objets, {len(t)} triangles, {len(boites)} boîtes sans source")
    if releve:
        d = {"schema_version": 1, "id": "quai_des_marees",
             "sens": "Ce qui est plein sur le quai L_Quai. Repère des gestes : mètres, x est, y sud, z = 0 sur les planches. Chaque étage est une grille de cases : bits rangés x, puis y, puis z, serrés par zlib, écrits en base64.",
             "provenance": "Code Blender du quai (branche astra/sauvegarde-orea, assets/blender/orea_01/Source), posé d'après Positions-quai.json relevé dans Unreal le 30 décembre 2026 ; sols relevés par tracés dans Unreal le 2 janvier 2027. Fait par tools/scenes/apercu/quai_vrai.py.",
             "sols": [{"nom": "les planches", "z": 0.0}, {"nom": "le dallage de la rue", "z": 0.036, "nord_de": -0.45}],
             "bord": {"rambarde": 16.48, "dessus": 1.124, "fin_des_planches": 17.5},
             "objets": repertoire(v, t, o, noms, boites), "etages": solides(v, t, c, o, noms, palette, boites)}
        lignes = ["{"]
        for k, (cle, x) in enumerate(d.items()):
            fin = "" if k == len(d) - 1 else ","
            if cle in ("objets", "etages"):
                lignes += [f'  "{cle}": ['] + ["    " + json.dumps(q, ensure_ascii=False) + ("," if i < len(x) - 1 else "") for i, q in enumerate(x)] + ["  ]" + fin]
            else:
                lignes.append(f'  "{cle}": ' + json.dumps(x, ensure_ascii=False) + fin)
        Path(releve).write_text("\n".join(lignes + ["}"]) + "\n", "utf-8")
        print(releve, f"{Path(releve).stat().st_size / 1e3:.0f} ko")


if __name__ == "__main__":
    main(*sys.argv[1:5])
