"""Des compositions entières pour le plan d'un envoi : une ligne du plan devient un acteur et tout ce qui va avec lui.

Dans `envois/*.json`, la liste « compose » parle en mètres et en degrés, dans le repère de l'atelier (x à l'est, y au nord,
z en haut, cap dans le sens inverse des aiguilles d'une montre). `developpe` la traduit en ce que l'éditeur attend :
centimètres, y retourné, et pour chaque acteur la liste de ses petits voisins (« garnit »), posés en instances dans son
repère à lui. On déplace la jardinière dans l'éditeur, ses iris la suivent.
"""
from __future__ import annotations

import json
import math

import numpy as np

from ..catalogue import charge
from . import jardinieres

LAME, SOLIVE = 0.279, 0.60          # d'une lame à l'autre, d'une paire de clous à l'autre


def lames_du_pont(xs, ys, r, pas=LAME, solive=SOLIVE):
    """Places des lames : des rangs le long de X, coupés droit sur les solives, jamais deux joints voisins l'un à côté de l'autre.

    Rend (variante, rang, x, y, cap)."""
    longues, n = {6: [f"longue_{c}" for c in "abcde"], 4: ["moyenne_a", "moyenne_b"], 2: ["courte"]}, round((xs[1] - xs[0]) / solive)
    places, avant = [], set()
    for j, y in enumerate(np.arange(ys[1] - pas / 2, ys[0], -pas)):
        for _ in range(60):                                                     # un tirage, refait tant qu'un joint tombe à côté d'un joint du rang d'avant
            k, suite = 0, []
            while k < n:
                c = [q for q in (6, 6, 6, 6, 6, 4, 4, 2) if q <= n - k and n - k - q != 1]
                q = int(r.choice(c)) if c else n - k
                suite.append((k, q))
                k += q
            joints = {a for a, _ in suite if a}
            if not joints & avant:
                break
        avant = joints
        places += [(str(r.choice(longues[q])), j, xs[0] + solive * (a + q / 2), float(y), 180 * int(r.integers(2))) for a, q in suite]
    return places


def modele(nom: str) -> str:
    """« touffe_iris:a » : le nom du maillage livré."""
    cle, _, v = nom.partition(":")
    f = charge()[cle]
    if (v or f.variantes[0]) not in f.variantes:
        raise ValueError(f"variante inconnue : {nom}")
    return f.modele(v or f.variantes[0])


def unreal(x, y, z, cap) -> list:
    return [round(100 * float(x), 2), round(-100 * float(y), 2), round(100 * float(z), 2), round(-float(cap) % 360, 2)]


def _acteur(nom, objet, x, y, z, cap=0.0, echelle=1.0, **suite) -> dict:
    *cm, lacet = unreal(x, y, z, cap)
    return {"nom": nom, "modele": modele(objet), "cm": cm, "cap": lacet, "echelle": echelle, **suite}


def objet(nom, objet, x, y, z, cap=0.0, echelle=1.0) -> list:
    return [_acteur(nom, objet, x, y, z, cap, echelle)]


def jardiniere(nom, variante, x, y, z, cap=0.0, graine=3) -> list:
    """Une jardinière de pierre, ses touffes plantées, et à son pied ce que le ressac et le vent y ont laissé."""
    garnit = {modele(k): v for k, v in jardinieres.pour_unreal(variante, graine).items()}
    return [_acteur(nom, f"jardiniere_pierre:{variante}", x, y, z, cap, garnit=garnit)]


def pont(nom, x, y, z, graine=4) -> list:
    """Des lames clouées, du nord au sud, sur tout un rectangle. Une seule est un acteur, les autres sont ses instances.

    Sans collision : le plancher d'origine reste dessous, à un centimètre, et garde la sienne. Aucune lame n'est tout à fait
    à plat : chacune renvoie le ciel à sa façon."""
    r = np.random.default_rng(graine)
    if abs((y[1] - y[0]) / SOLIVE - round((y[1] - y[0]) / SOLIVE)) > 1e-3:
        raise ValueError(f"{nom} : la longueur du pont ne tombe pas sur une solive")
    large = x[1] - x[0]
    lames = [(v, a, b, 90 + cap, r.normal(0, 0.0012), math.degrees(r.normal(0, 0.004))) for v, _, b, a, cap in lames_du_pont(y, x, r, large / round(large / LAME), SOLIVE)]
    i = min(range(len(lames)), key=lambda k: math.hypot(lames[k][1] - (x[0] + x[1]) / 2, lames[k][2] - (y[0] + y[1]) / 2))
    v0, x0, y0, cap0, *_ = lames.pop(i)
    c, s = math.cos(math.radians(cap0)), math.sin(math.radians(cap0))
    garnit = {}
    for v, a, b, cap, h, roulis in lames:
        dx, dy = a - x0, b - y0
        garnit.setdefault(modele(f"lame_pont:{v}"), []).append([*unreal(c * dx + s * dy, -s * dx + c * dy, h, cap - cap0), 1.0, round(roulis, 2)])
    return [_acteur(nom, f"lame_pont:{v0}", x0, y0, z, cap0, garnit=dict(sorted(garnit.items())), collision=False)]


def garde_corps(nom, x, y, z, travees, filets=(), lanternes=()) -> list:
    """Une rangée de travées vers l'est, son dernier poteau, et les lanternes sur les poteaux nommés."""
    L, haut = 4.10, 1.3485
    r = [_acteur(f"{nom}_{i:02d}", "garde_corps_chene:" + ("filet" if i in filets else "travee"), x + L * i, y, z) for i in range(travees)]
    r.append(_acteur(f"{nom}_{travees:02d}", "garde_corps_chene:pilier", x + L * travees, y, z))
    tour = np.random.default_rng(len(r))
    return r + [_acteur(f"{nom}_Lanterne_{i:02d}", "lanterne_poteau:allumee", x + L * i, y, z + haut, 60 * int(tour.integers(6)) + float(tour.normal(0, 4))) for i in lanternes]


COMPOSITIONS = {"objet": objet, "pont": pont, "jardiniere": jardiniere, "garde_corps": garde_corps}


def developpe(plan: dict) -> dict:
    """Le plan que l'éditeur lira : chaque ligne de « compose » devenue un ou plusieurs acteurs."""
    ajoute = [dict(q) for q in plan.get("ajoute", [])]
    for q in plan.get("compose", []):
        q = dict(q)
        scene, apres = q.pop("scene", "objet"), q.pop("apres", None)
        ajoute += [a | ({"apres": apres} if apres else {}) for a in COMPOSITIONS[scene](**q)]
    noms = [q["nom"] for q in ajoute]
    if len(set(noms)) < len(noms):
        raise ValueError(f"deux acteurs du même nom : {sorted({n for n in noms if noms.count(n) > 1})}")
    return {"carte": plan["carte"], "remplace": plan.get("remplace", []), "ajoute": ajoute}


def modeles(plan: dict) -> set:
    """Tous les maillages qu'un plan développé pose, instances comprises."""
    return {q["modele"] for q in plan["remplace"] + plan["ajoute"]} | {k for q in plan["ajoute"] for k in q.get("garnit", {})}


def ecrit(plan: dict) -> str:
    """Le plan en JSON, un acteur par ligne : il se relit et se corrige à la main."""
    j = lambda q: json.dumps(q, ensure_ascii=False)
    lignes = lambda l: "[" + ",".join("\n   " + j(q) for q in l) + ("\n  ]" if l else "]")
    return f'{{\n  "carte": {j(plan["carte"])},\n  "remplace": {lignes(plan["remplace"])},\n  "ajoute": {lignes(plan["ajoute"])}\n}}\n'
