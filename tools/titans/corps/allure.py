"""La pose d'un Titan à une heure du serveur : la Ronde donne les pattes, ce module en fait des os.

    poses("ostrelle", [360.0])        -> [{os: (R, t)}, ...] dans le repère de Blender, prêt pour ostrelle.deformer
    au_mole("ostrelle")               -> la pose d'arrêt face au quai d'Oréa, l'encolure tournée vers ceux qui regardent
    en_plein_pas("ostrelle")          -> au même endroit, les pattes ouvertes comme au milieu d'un grand pas (image fixe seulement)

Rien n'est deviné : native/titans/pas.cpp interroge native/world/ronde.cpp, le même code que le jeu. Le repère du moteur a son
y vers tribord ; c'est ici qu'on retourne le signe, et les angles de lacet avec lui.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import json
import math
from pathlib import Path
import subprocess

import numpy as np

from .squelette import RACINE, jambes, plier, squelette

BINAIRE, TABLES = RACINE / "build/titans/pas", RACINE / "build/titans/tables.json"
SOURCES = [RACINE / "native/titans/pas.cpp", RACINE / "native/world/ronde.cpp"]


def moteur() -> Path:
    """Compile au besoin le programme qui parle à la Ronde, et réunit les tables du dépôt."""
    donnees = [RACINE / "design/data/world/ronde.json", RACINE / "design/data/zones.json"]
    if not BINAIRE.exists() or BINAIRE.stat().st_mtime < max(s.stat().st_mtime for s in SOURCES):
        BINAIRE.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["g++", "-std=c++20", "-O2", "-fno-exceptions", "-ffp-contract=off", *map(str, SOURCES), "-o", str(BINAIRE)], check=True)
    if not TABLES.exists() or TABLES.stat().st_mtime < max(d.stat().st_mtime for d in donnees):
        TABLES.write_text(json.dumps({"ronde": json.loads(donnees[0].read_text()), "zones": json.loads(donnees[1].read_text())}, ensure_ascii=False))
    return BINAIRE


@dataclass(frozen=True)
class Instant:
    """Un Titan à un instant : la place de son corps dans le monde (repère de la carte) et celle de ses pattes dans le sien (repère de Blender)."""
    t: float
    s: float
    foulee: float
    vitesse: float
    arret: bool
    lieu: str
    corps: tuple           # x est, y sud, z haut
    cap: float             # de x vers y, en radians
    tangage: float
    roulis: float
    pattes: tuple          # une par patte : dict hanche, genou, cheville, sole, cap, tangage, pas, pose


def instants(ident: str, heures) -> list[Instant]:
    """Ce que le moteur répond, patte par patte : avant gauche, avant droite, milieu gauche…"""
    exe, out = moteur(), []
    heures = [f"{h:.6f}" for h in heures]
    for i in range(0, len(heures), 400):
        r = subprocess.run([str(exe), str(TABLES), f"titan_{ident}", *heures[i:i + 400]], capture_output=True, text=True, check=True)
        for ligne in r.stdout.splitlines():
            d = json.loads(ligne)
            pattes = []
            for p in d["pattes"]:
                q = {k: np.array(p[k], float) * (1, -1, 1) for k in ("hanche", "genou", "cheville", "sole")}
                pattes.append({**q, "cap": -p["cap"], "tangage": p["tangage"], "pas": p["pas"], "pose": p["pose"], "sole_monde": np.array(p["sole_monde"], float)})
            out.append(Instant(d["t"], d["s"], d["foulee"], d["vitesse"], d["arret"], d["lieu"], tuple(d["corps"]), d["cap"], d["tangage"], d["roulis"], tuple(pattes)))
    return out


def _repere(u, n):
    u = u / np.linalg.norm(u)
    n = n - u * np.dot(n, u)
    n = n / np.linalg.norm(n)
    return np.stack([u, n, np.cross(u, n)], 1)


def os_des_pattes(ident: str, i: Instant) -> dict:
    """{os: (R, t)} des cuisses, tibias, pieds et griffes : x' = R x + t, dans le repère du corps."""
    repos = {o.nom: o for o in squelette(ident)}
    out = {}
    for j, p in zip(jambes(ident), i.pattes):
        h0, k0, c0, s0 = (np.array(repos[n].tete, float) for n in (f"cuisse_{j.nom}", f"tibia_{j.nom}", f"pied_{j.nom}", f"pied_{j.nom}"))
        s0 = np.array(repos[f"pied_{j.nom}"].queue, float)
        h1, k1, c1 = p["hanche"], p["genou"], p["cheville"]
        # Le plan où la patte plie : celui de l'axe hanche-cheville et de l'avant du corps, comme dans le moteur.
        n0, n1 = (np.cross(c - h, (j.genou, 0.0, 0.0)) for h, c in ((h0, c0), (h1, c1)))
        for nom, a0, b0, a1, b1 in ((f"cuisse_{j.nom}", h0, k0, h1, k1), (f"tibia_{j.nom}", k0, c0, k1, c1)):
            R = _repere(b1 - a1, n1) @ _repere(b0 - a0, n0).T
            out[nom] = (R, a1 - R @ a0)
        cy, sy, cp, sp = math.cos(p["cap"]), math.sin(p["cap"]), math.cos(p["tangage"]), math.sin(p["tangage"])
        R = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1.0]]) @ np.array([[cp, 0, -sp], [0, 1, 0], [sp, 0, cp]])     # nez du pied vers le haut : x va vers z
        out[f"pied_{j.nom}"] = out[f"griffes_{j.nom}"] = (R, c1 - R @ c0)
    return out


def poses(ident: str, heures, allure=None) -> list[dict]:
    """Les os de tout le corps à chaque heure. `allure(instant)` ajoute l'encolure, la tête et la queue, en degrés (voir ostrelle.poser)."""
    return [_entier(ident, i, allure(i) if allure else {}) for i in instants(ident, heures)]


def _entier(ident, i: Instant, angles) -> dict:
    from .ostrelle import poser
    return {**poser(angles), **os_des_pattes(ident, i)}


def regard(vers=1.0, tete=11.0):
    """L'encolure qui se tourne vers un bord (+1 bâbord, -1 tribord) et s'abaisse un peu ; la queue répond de l'autre côté."""
    a = {f"cou_{k}": (1.0, vers * 2.6, 0) for k in range(1, 7)}
    a["tete"] = (4.0, vers * tete, vers * 1.5)
    a |= {f"queue_{k}": (-0.6, -vers * (1.5 + 0.8 * k), 0) for k in range(1, 9)}
    return a


# Jusqu'où la tête peut aller sans qu'une corne touche un toit : part du lacet de `regard`, tangage de chaque vertèbre du cou, tangage de la tête
# (degrés, positif vers le bas). Toute animation reste là-dedans ; test_lointain rejoue les coins de ce domaine sur la ville entière.
BORNES = {"lacet": (-1.0, 1.0), "cou": (0.0, 2.0), "tete": (-2.0, 10.0)}


def tourner_la_tete(lacet, cou, tete) -> dict:
    """`regard`, avec ses tangages choisis un à un."""
    a = regard(1.0)
    return {n: (tete, lacet * q[1], lacet * q[2]) if n == "tete" else (cou, lacet * q[1], 0) if n.startswith("cou_") else tuple(lacet * v for v in q) for n, q in a.items()}


def au_mole(ident="ostrelle", heure=360.0, vers=1.0):
    """L'arrêt au Môle, au milieu des douze minutes : (pose, instant)."""
    i = instants(ident, [heure])[0]
    if not (i.arret and i.lieu == "stop_mole"):
        raise ValueError(f"{ident} n'est pas au Môle à {heure} s : {i.lieu}")
    return _entier(ident, i, regard(vers)), i


# De combien chaque cheville passe devant sa hanche, en mètres : trois pattes devant, trois derrière, comme marche un animal à six pattes.
# Plus long que la foulée du jeu (94 m de part et d'autre) : c'est une pose d'image, pas un instant de la Ronde.
PAS = {"ostrelle": {"avant_g": 133.0, "milieu_d": 112.0, "arriere_g": 112.0, "avant_d": -104.0, "milieu_g": -76.0, "arriere_d": -112.0}}


def en_plein_pas(ident="ostrelle", heure=360.0, vers=1.0):
    """La place, le cap et le regard de l'arrêt, les pattes au milieu d'un grand pas : (pose, instant). Les soles restent à plat sur le fond."""
    _, i = au_mole(ident, heure, vers)
    pattes = []
    for j, p in zip(jambes(ident), i.pattes):
        d = np.array([p["hanche"][0] + PAS[ident][j.nom] - p["cheville"][0], 0.0, 0.0])
        c = p["cheville"] + d
        if np.linalg.norm(c - p["hanche"]) > .999 * (j.cuisse + j.tibia):
            raise ValueError(f"{ident} {j.nom} : {PAS[ident][j.nom]:.0f} m devant la hanche, la patte n'y arrive pas")
        pattes.append({**p, "cheville": c, "sole": p["sole"] + d, "genou": plier(p["hanche"], c, j.cuisse, j.tibia, (j.genou, 0, 0))})
    i = replace(i, arret=False, pattes=tuple(pattes))
    return _entier(ident, i, regard(vers)), i


if __name__ == "__main__":
    pose, i = au_mole()
    print(f"corps {[round(x, 1) for x in i.corps]}, cap {math.degrees(i.cap):.1f}°, foulée {i.foulee:.2f} m")
    for j, p in zip(jambes("ostrelle"), i.pattes):
        R, t = pose[f"pied_{j.nom}"]
        print(f"{j.nom:10s} sole {np.round(p['sole'], 2)}  cap {math.degrees(p['cap']):.1f}°  genou {np.round(p['genou'], 1)}")
