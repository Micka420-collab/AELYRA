"""La rue d'Ostrelle : le catalogue du mobilier et du marché, et la place de chaque chose.

    python -m tools.titans.ville.rue                     contrôle et bilan (un morceau de nom suffit à en choisir : Etal, Guichet)
    python -m tools.titans.ville.rue --export DOSSIER    écrit aussi les FBX et le manifeste

`choisir(piece, ville)` donne l'actif d'une pièce du plan. `poser(ville)` donne en plus tout ce que le plan ne détaille pas : les
modules du parapet le long du bord, les côtes du Titan au-dessus des rues, les clôtures des terrains, les guirlandes et le linge.

Les poses sont écrites comme les pièces de `villes.json` : `p` en mètres dans le repère du plan (x vers la tête, y vers tribord),
`yaw_deg` dans le sens du plan, et `echelle` sur l'axe X de l'actif. C'est aussi le repère d'Unreal, à cent près : une pose se
recopie telle quelle, sans retourner de signe.
"""
from __future__ import annotations

from functools import lru_cache
import json
import math

import numpy as np

from ..commun.actif import main
from . import rue_clotures, rue_etals, rue_guichets, rue_lumiere, rue_mobilier
from .sol_plan import Plan, distance_segment

_OST = "SM_AEL_OST_"

CATALOGUE = {**rue_lumiere.CATALOGUE, **rue_mobilier.CATALOGUE, **rue_etals.CATALOGUE, **rue_guichets.CATALOGUE, **rue_clotures.CATALOGUE}

# Ce que chaque guichet du plan devient. Les deux premiers appartiennent aux quais (`quais_kiosques`).
GUICHETS = {"courier": "Relais_Courriers", "ferry_office": "Bureau_Reviens_Vite", "bank": "Guichet_Banque", "housing": "Guichet_Logements",
            "guilds": "Guichet_Guildes", "market": "Guichet_Marche", "inn": "Guichet_Auberge", "stable": "Guichet_Ecurie"}
ENSEIGNES = {"courier": "Courrier", "ferry_office": "Reviens_Vite", "bank": "Banque", "housing": "Logement", "guilds": "Guilde", "market": "Marche", "inn": "Auberge", "stable": "Ecurie"}
MARCHE = "ACBD"                                                                  # le tour du marché : deux voisins ne vendent jamais la même chose
ACCROCHES = {"Balancier": _OST + "Balancier"}                                    # prise des lampadaires -> l'actif qui s'y pend et qui bat la mesure
PARTS = ("stall", "sign", "bench", "lamp", "crate")


# ------------------------------------------------------------------------------------------------ une pièce du plan
def _guichet(p, ville):
    """Le guichet du plan le plus proche d'un point, et sa distance."""
    s = min(ville["spots"], key=lambda s: math.dist(s["p"][:2], p[:2]))
    return s["id"], math.dist(s["p"][:2], p[:2])


def choisir(piece: dict, ville: dict) -> str:
    """L'actif d'une pièce du plan : stall, sign, bench, lamp ou crate. Un étal posé sur un `spot` devient le guichet de ce spot."""
    part, p, taille = piece["part"], piece["p"], piece["size_m"]
    if part == "lamp":
        axe = next((s for s in ville["streets"] if s["id"] == "main_line"), None)
        if axe is None:
            return _OST + "Lampadaire"
        a, b = (np.array(q, float) for q in axe["points"][:2])
        return _OST + ("Lampadaire_Double" if distance_segment(np.array(p[:2], float), a, b) <= axe["width_m"] / 2 + 1.5 else "Lampadaire")
    if part == "bench":
        return _OST + ("Banc_A" if taille[0] < 1.7 else "Banc_B")
    if part == "sign":
        return _OST + ("Tableau" if taille[2] > 2.5 else "Panneau_" + ENSEIGNES[_guichet(p, ville)[0]])
    if part == "stall":
        nom, d = _guichet(p, ville)
        if d < 0.5:
            return _OST + GUICHETS[nom]
        c = np.mean([q["p"][:2] for q in ville["pieces"] if q["part"] == "stall" and _guichet(q["p"], ville)[1] >= 0.5], 0)
        rang = lambda q: math.atan2(q[1] - c[1], q[0] - c[0]) % math.tau
        tour = sorted(rang(q["p"]) for q in ville["pieces"] if q["part"] == "stall" and _guichet(q["p"], ville)[1] >= 0.5)
        return _OST + "Etal_" + MARCHE[int(np.argmin(np.abs(np.array(tour) - rang(p)))) % len(MARCHE)]
    if part == "crate":                                                          # la famille vient de la variante, la grosseur de la place qu'on nous laisse
        cote = min(taille[:2])
        if piece["variant"] % 6 < 2:
            return _OST + ("Caisse_C" if cote >= 1.05 else "Caisse_B" if cote >= 0.90 else "Caisse_A")
        if piece["variant"] % 6 < 4:
            return _OST + ("Malles" if cote >= 0.86 else "Caisse_A")
        return _OST + ("Tonneaux" if cote >= 0.90 else "Caisse_A")
    raise ValueError(f"la rue ne fait pas de « {part} » : elle connaît {', '.join(PARTS)}")


# ------------------------------------------------------------------------------------------------ ce que le plan ne détaille pas
@lru_cache(maxsize=2)
def _relever(texte):
    plan = Plan(json.loads(texte))
    plan.hauteurs = [p["size_m"][2] for p in plan.ville["pieces"] if p["part"] == "house"]
    return plan


def _plan(ville) -> Plan:
    """Le plan vu par le paveur ; le même tant que la ville n'a pas changé d'une virgule."""
    return _relever(json.dumps(ville, sort_keys=True))


def _pose(actif, p, lacet, z=0.0, echelle=1.0):
    """`p` et `lacet` (radians) dans le repère de Blender, celui de `sol_plan` ; la pose est rendue dans celui du plan."""
    return {"actif": _OST + actif, "p": [round(float(p[0]), 3), round(-float(p[1]), 3), round(float(z), 3)], "yaw_deg": round(-math.degrees(lacet) % 360, 3), "echelle": round(float(echelle), 4)}


def _aligner(a, b, pas):
    """Des modules de longueur `pas`, bout à bout de a à b : (milieux, angle, échelle)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    long = float(np.hypot(*d))
    n = max(1, round(long / pas))
    return [a + d * (k + 0.5) / n for k in range(n)], math.atan2(d[1], d[0]), long / (n * pas)


def rives(ville: dict):
    """Les bords libres de la ville, tels que le plan les donne : [(points (n, 2) dans le repère de Blender, z)], la ville à droite
    quand on les suit. Le ponton, l'embarcadère, la terrasse et ses montées ont leurs propres garde-corps."""
    a, b = ville["half_m"]
    n = ville["power"]
    part = lambda x, y: (abs(x / a) ** n + abs(y / b) ** n) ** (1 / n)
    suites = []
    for x0, y0, z0, x1, y1, z1 in ville["edges"]:
        if not (abs(part(x0, y0) - 0.996) < 0.002 and abs(part(x1, y1) - 0.996) < 0.002 and math.hypot(x1 - x0, y1 - y0) < 14 and z0 == z1):
            continue
        p, q = np.array([x0, -y0]), np.array([x1, -y1])
        if suites and np.hypot(*(suites[-1][0][-1] - p)) < 0.05 and suites[-1][1] == z0:
            suites[-1][0].append(q)
        else:
            suites.append(([p, q], z0))
    out = []
    for points, z in suites:
        q = np.array(points)
        d, m = q[1] - q[0], (q[0] + q[1]) / 2
        out.append((q if -d[1] * m[0] + d[0] * m[1] > 0 else q[::-1], float(z)))   # à gauche du chemin, le vide
    return out


def _courbe(q, k=24):
    """Une courbe qui passe par les points d'un bord sans faire d'angle (Catmull-Rom), finement découpée."""
    p = np.vstack([2 * q[0] - q[1], q, 2 * q[-1] - q[-2]])
    t = np.linspace(0, 1, k, endpoint=False)[:, None]
    m = [0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t ** 2 + (3 * b - a - 3 * c + e) * t ** 3) for a, b, c, e in zip(p[:-3], p[1:-2], p[2:-1], p[3:])]
    return np.vstack([*m, q[-1:]])


def parapets(ville: dict, cadence=5):
    """Le garde-corps du bord : des modules de trois mètres qui suivent la courbe, un pilier aux bouts et tous les `cadence` modules."""
    out = []
    for q, z in rives(ville):
        c = _courbe(q)
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(c, axis=0).T))])
        n = max(1, round(s[-1] / rue_clotures.PAS))
        t = np.linspace(0, s[-1], n + 1)
        noeuds = np.stack([np.interp(t, s, c[:, 0]), np.interp(t, s, c[:, 1])], 1)
        d = np.diff(noeuds, axis=0)
        a = np.arctan2(d[:, 1], d[:, 0])
        for k in range(n):
            out.append(_pose("Parapet", (noeuds[k] + noeuds[k + 1]) / 2, a[k], z, np.hypot(*d[k]) / rue_clotures.PAS))
        rangs = sorted({0, n} | {round(j * n / max(1, round(n / cadence))) for j in range(max(1, round(n / cadence)) + 1)})
        for k in rangs:
            u = d[max(0, k - 1)] / np.hypot(*d[max(0, k - 1)]) + d[min(n - 1, k)] / np.hypot(*d[min(n - 1, k)])
            out.append(_pose("Parapet_Pilier", noeuds[k], math.atan2(u[1], u[0]), z))
    return out


def cotes(ville: dict):
    """Les côtes du Titan : tous les quarante mètres au-dessus de la Grande Ligne, et là où les petites rues leur laissent la place."""
    plan = _plan(ville)
    return [_pose(n[len(_OST):], c, a, plan.z(c)) for n, c, a in plan.cotes()]


def terrains(ville: dict):
    """Les terrains à bâtir : clôture, coins, portail au milieu de la façade, écriteau ; abri et mangeoires dans les enclos."""
    out = []
    plan = _plan(ville)
    for t, genre in zip(plan.terrains, plan.genres):
        z = float(plan.z(t.c))
        monde = lambda x, y: t.c + t.droite * x - t.devant * y                   # repère du terrain : la rue du côté -y
        l, p = t.l / 2, t.p / 2
        x = 2.52                                                                 # le portail tient les cinq mètres du milieu
        for a, b in (((-l, -p), (-x, -p)), ((x, -p), (l, -p)), ((l, -p), (l, p)), ((l, p), (-l, p)), ((-l, p), (-l, -p))):
            milieux, angle, e = _aligner(monde(*a), monde(*b), 2.0)
            out += [_pose("Cloture", m, angle, z, e) for m in milieux]
        out += [_pose("Cloture_Angle", monde(sx * l, sy * p), t.angle, z) for sx in (-1, 1) for sy in (-1, 1)]
        out += [_pose("Portail_Terrain", monde(0, -p), t.angle, z), _pose("Ecriteau", monde(3.75, -p - 0.32), t.angle, z)]
        if genre == "pen":
            out.append(_pose("Abri_Betes", monde(-l + 3.4, p - 2.3), t.angle, z))
            out += [_pose("Mangeoire", monde(l - 2.2 - 2.6 * k, p - 1.0), t.angle, z) for k in range(1 if t.l < 24 else 3)]
    return out


def _facades(plan, c, n):
    """De part et d'autre d'un point de la rue, la distance de la première façade et la hauteur de sa maison."""
    out = [(1e9, 0.0), (1e9, 0.0)]
    centres = np.array([m.c for m in plan.maisons])
    for i in np.flatnonzero(np.hypot(*(centres - c).T) < 20):
        m = plan.maisons[i]
        r, demi = c - m.c, np.array([m.l, m.p]) / 2
        o = np.array([r @ m.droite, r @ m.devant])
        for k, u in enumerate((-n, n)):
            w = np.array([u @ m.droite, u @ m.devant])
            w = np.where(np.abs(w) < 1e-9, 1e-9, w)
            t = np.sort(np.stack([(-demi - o) / w, (demi - o) / w]), 0)
            entre, sort = t[0].max(), t[1].min()
            if 0 < entre < sort and entre < out[k][0]:
                out[k] = float(entre), float(plan.hauteurs[i])
    return out


def tentures(ville: dict):
    """Les guirlandes de la Grande Ligne et de la rue du Ponton, le linge des ruelles : seulement entre deux maisons hautes qui se
    font face, loin des arbres et des côtes du Titan."""
    plan = _plan(ville)
    out, prises = [], [(c, 7.0) for _, c, _ in plan.cotes()] + [(c, 6.0) for c, _ in plan.arbres]
    for r in plan.rues:
        actif, portee, pas = ("Guirlande", 14.0, 20.0) if r.largeur > 12 else ("Linge", 8.0, 26.0)
        if r.largeur > 12 or r.largeur <= 8:
            for a, b in r.segments():
                lo = float(np.hypot(*(b - a)))
                d = (b - a) / lo
                n = np.array([-d[1], d[0]])
                for s in np.arange(6.0, lo - 6.0, 1.0):
                    c = a + d * s
                    if any(np.hypot(*(c - q)) < rr for q, rr in prises) or any(np.hypot(*(c - q)) < rr + 4 for _, q, rr in plan.places):
                        continue
                    (g, hg), (e, he) = _facades(plan, c, n)
                    if min(hg, he) >= 8 and abs((g + e) / portee - 1) <= 0.16:
                        m = c + n * (e - g) / 2                                  # rang 0 : -n, rang 1 : +n
                        out.append(_pose(actif, m, math.atan2(n[1], n[0]), plan.z(c), (g + e) / portee))
                        prises.append((c, pas))
    return out


def poser(ville: dict, pieces=True):
    """Tout ce que la rue pose dans une ville, dans le repère du plan."""
    out = []
    if pieces:
        out += [{"actif": choisir(q, ville), "p": list(q["p"]), "yaw_deg": q["yaw_deg"], "echelle": 1.0} for q in ville["pieces"] if q["part"] in PARTS]
    return out + parapets(ville) + cotes(ville) + terrains(ville) + tentures(ville)


if __name__ == "__main__":
    raise SystemExit(main(CATALOGUE))
