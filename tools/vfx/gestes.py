"""Transforme les fiches de gestes (design/vfx/gestes/*.json) en mouvements d'os.

    python tools/vfx/gestes.py coupes                 écrit design/vfx/coupes.json, le trajet de chaque arme
    python tools/vfx/gestes.py coupes --verifier      échoue si coupes.json n'est plus à jour

Une fiche donne des poses clés en secondes : bassin, buste, tête, mains, arme, pieds. Le calcul place les
os par cinématique inverse, donc la même fiche convient à tout squelette au format de Manny.
Repère d'Unreal en mètres : X devant, Y à droite, Z en haut. Angles en degrés : lacet vers la droite,
penché vers l'avant, incliné vers la droite. Une direction s'écrit [azimut, hauteur].
"""
import base64
import json
import math
from pathlib import Path
import sys

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
FICHES = RACINE / "design/vfx/gestes"
COUPES = RACINE / "design/vfx/coupes.json"
CADENCE = 120
TAILLE = 1.86  # les fiches sont écrites pour un corps de cette taille
# Voie : (nombre de valeurs, rangs des angles qui suivent un tour complet du corps, valeur de repos)
VOIES = {
    "bassin": (3, (), (0, 0, .97)), "tour": (3, (0,), (0, 0, 0)), "buste": (3, (), (0, 0, 0)), "tete": (3, (0,), (0, 0, 0)),
    "main": (3, (0,), (60, -60, .5)), "arme": (2, (0,), (90, -30)), "gauche": (3, (0,), (-60, -60, .5)), "prise": (1, (), (0,)), "ecart": (1, (), (1,)), "glisse": (1, (), (0,)),  # mains qui coulissent sur un manche : écart entre elles (1 = normal), mètres d'allonge de l'arme
    "coude_d": (2, (0,), (150, -55)), "coude_g": (2, (0,), (-150, -55)),
    "pied_d": (5, (3,), (0, .11, 0, 8, 0)), "pied_g": (5, (3,), (0, -.11, 0, -8, 0)), "racine": (4, (), (0, 0, 0, 0)),
    "bascule": (2, (), (0, 0)),  # roulade du corps entier autour du bassin : vers l'avant, vers la droite
}


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


def direction(az, el):
    a, e = math.radians(az), math.radians(el)
    return np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])


def rz(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])


def ry(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return np.array([[c, 0, s], [0, 1., 0], [-s, 0, c]])


def rx(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return np.array([[1., 0, 0], [0, c, s], [0, -s, c]])


def tourner(v):
    return rz(v[0]) @ ry(v[1]) @ rx(v[2])


def part(r, k):
    """La fraction k d'une rotation."""
    a = math.acos(np.clip((np.trace(r) - 1) / 2, -1, 1))
    if a < 1e-6:
        return np.eye(3)
    n = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]]) / (2 * math.sin(a))
    q = np.array([[0, -n[2], n[1]], [n[2], 0, -n[0]], [-n[1], n[0], 0]])
    a *= k
    return np.eye(3) + math.sin(a) * q + (1 - math.cos(a)) * q @ q


def base(d, h):
    h = unit(h - d * (h @ d))
    return np.stack([d, h, np.cross(d, h)], 1)


class Corps:
    def __init__(self, repos):
        self.j = {k: np.array(v, float) for k, v in repos.items()}
        self.e = (self.j["head"][2] + .23) / TAILLE  # échelle du corps

    def deux_os(self, noms, a, but, pole, plie0):
        """Bras ou jambe : place le coude ou le genou, rend les deux rotations et la place du bout."""
        j, (n1, n2, n3) = self.j, noms
        o1, o2 = j[n2] - j[n1], j[n3] - j[n2]
        l1, l2 = np.linalg.norm(o1), np.linalg.norm(o2)
        corde = but - a
        long = np.linalg.norm(corde)
        d = corde / max(long, 1e-9)
        portee = np.clip(long, abs(l1 - l2) * 1.02 + .02, (l1 + l2) * .9985)
        cote = unit(pole - d * (pole @ d))
        c = np.clip((l1 * l1 + portee * portee - l2 * l2) / (2 * l1 * portee), -1, 1)
        m = a + d * (l1 * c) + cote * (l1 * math.sqrt(1 - c * c))
        bout = a + d * portee
        pli, pli0 = np.cross(d, -cote), np.cross(unit(o1), plie0)
        r1 = base(unit(m - a), pli) @ base(unit(o1), pli0).T
        r2 = base(unit(bout - m), pli) @ base(unit(o2), pli0).T
        return r1, r2, m, bout, max(long - (l1 + l2), 0)

    def main_sur(self, cote, lame, avant_bras):
        """Orientation de la main qui tient l'arme : le poing suit l'avant-bras, le manche peut pencher de 30°."""
        s = math.sqrt(.5)
        f0, p0 = np.array([0, s if cote == "r" else -s, -s]), np.array([1., 0, 0])
        k = lame @ avant_bras
        f = avant_bras - lame * k
        f = unit(f if np.linalg.norm(f) > .15 else f + np.cross(lame, [0, 1., 0]) * .3) + lame * np.clip(k, -.5, .5)
        f = unit(f)
        return base(f, lame) @ base(f0, p0).T, f0

    def poser(self, p, arme):
        """Rend les rotations et places des os, la prise, la direction de l'arme et celle de l'avant-bras qui la tient."""
        j, e, r, x = self.j, self.e, {}, {}
        rac = rz(p["racine"][3])
        place = np.array([*p["racine"][:3]]) * e
        roule, centre = ry(p["bascule"][0]) @ rx(p["bascule"][1]), p["bassin"] * e
        place, rac = place + rac @ (centre - roule @ centre), rac @ roule
        r["pelvis"] = tourner(p["tour"])
        x["pelvis"] = p["bassin"] * e
        tors = tourner(p["buste"])
        for nom, avant, k in (("spine_01", "pelvis", .28), ("spine_02", "spine_01", .62), ("spine_03", "spine_02", 1.)):
            x[nom] = x[avant] + r[avant] @ (j[nom] - j[avant])
            r[nom] = r["pelvis"] @ part(tors, k)
        poitrine = r["spine_03"]
        tete = tourner(p["tete"])
        x["neck_01"] = x["spine_03"] + poitrine @ (j["neck_01"] - j["spine_03"])
        r["neck_01"] = poitrine @ part(poitrine.T @ tete, .45)
        x["head"] = x["neck_01"] + r["neck_01"] @ (j["head"] - j["neck_01"])
        r["head"] = tete
        pivot = x["spine_03"] + poitrine @ (np.array([0, 0, 1.44]) * e - j["spine_03"])
        lame = direction(*p["arme"])
        prise = pivot + direction(p["main"][0], p["main"][1]) * p["main"][2] * e
        libre = pivot + direction(p["gauche"][0], p["gauche"][1]) * p["gauche"][2] * e
        porte = arme["porte"]
        if porte == "l":  # l'arc : la main gauche tient, la droite tire la corde
            prise, libre = libre, prise
        tenue = float(np.clip(p["prise"][0], 0, 1))
        libre = libre * (1 - tenue) + (prise - lame * arme["ecart"] * float(p["ecart"][0]) * e) * tenue
        manque, coudes = {}, {"r": direction(*p["coude_d"]), "l": direction(*p["coude_g"])}
        for c, but in ((porte, prise), ("l" if porte == "r" else "r", libre)):
            pole, s = coudes[c], 1 if c == "r" else -1
            cl, ep, co, ma = (n + c for n in ("clavicle_", "upperarm_", "lowerarm_", "hand_"))
            x[cl] = x["spine_03"] + poitrine @ (j[cl] - j["spine_03"])
            local = poitrine.T @ (but - x[cl])
            haut, avant = local[2] / (np.linalg.norm(local) + 1e-6), local[0] / (np.linalg.norm(local) + 1e-6)
            loin = np.clip((np.linalg.norm(but - x[cl]) / e - .45) / .3, 0, 1)
            r[cl] = poitrine @ rz(-s * (avant * 24 * loin + 4)) @ rx(-s * np.clip(haut * 30 * loin + 6, -6, 32))
            x[ep] = x[cl] + r[cl] @ (j[ep] - j[cl])
            av = unit(but - x[ep])
            for _ in range(4):  # la place du poignet dépend de l'avant-bras, qui dépend du poignet
                rm, f0 = self.main_sur(c, lame, av)
                if c != porte and tenue < 1:
                    b0 = unit(j[ma] - j[co])
                    rl = base(av, np.cross(av, poitrine @ np.array([1., 0, 0]))) @ base(b0, np.cross(b0, [1., 0, 0])).T
                    rm = rl @ part(rl.T @ rm, tenue)
                r1, r2, coude, bout, manque[ma] = self.deux_os((ep, co, ma), x[ep], but - rm @ f0 * .068 * e, pole, np.array([1., 0, 0]))
                av = unit(bout - coude)
            r[ep], r[co], r[ma], x[co], x[ma] = r1, r2, rm, coude, bout
            if c == porte:
                prise, avant_bras = bout + rm @ f0 * .068 * e, av
        for c in "rl":
            h, g, a, o = (n + c for n in ("thigh_", "calf_", "foot_", "ball_"))
            px, py, pz, lacet, talon = p["pied_d" if c == "r" else "pied_g"]
            orteil = np.array([px, py, pz]) * e + np.array([0, 0, j[o][2]])
            rf = rz(lacet) @ ry(talon)
            x[h] = x["pelvis"] + r["pelvis"] @ (j[h] - j["pelvis"])
            but = orteil + rf @ (j[a] - j[o])
            avant = rz(lacet)[:, 0] * .75 + r["pelvis"][:, 0] * .5 + np.array([0, 0, .25])
            r[h], r[g], x[g], x[a], manque[a] = self.deux_os((h, g, a), x[h], but, avant, np.array([-1., 0, 0]))
            r[a] = rf
            x[o] = x[a] + rf @ (j[o] - j[a])
            r[o] = rz(lacet) if talon > 0 else rf
        for n in r:
            r[n], x[n] = rac @ r[n], rac @ x[n] + place
        prise = prise + lame * p["glisse"][0] * e
        return r, x, rac @ prise + place, rac @ lame, rac @ avant_bras, manque


# ---- poses clés vers mouvement
def melanger(cles):
    """Courbe par voie : passe par chaque clé, sans dépasser aux arrêts marqués « tenir »."""
    pistes = {}
    for voie, (n, _, repos) in VOIES.items():
        q = [(c["t"], np.array(np.atleast_1d(c[voie]), float), c.get("tenir") is True or voie in (c.get("tenir") or ())) for c in cles if voie in c]
        if not q:
            q = [(0, np.array(repos, float), True)]
        for _, v, _ in q:
            if len(v) != n:
                raise ValueError(f"{voie} attend {n} valeurs")
        t = np.array([a for a, _, _ in q])
        if (np.diff(t) <= 0).any():
            raise ValueError(f"{voie} : clés dans le désordre à {t}")
        v = np.stack([b for _, b, _ in q])
        m = np.zeros_like(v)
        for i in range(1, len(q) - 1):
            if q[i][2]:
                continue
            a, b = (v[i] - v[i - 1]) / (t[i] - t[i - 1]), (v[i + 1] - v[i]) / (t[i + 1] - t[i])
            # pente douce si le mouvement continue, nulle s'il repart en arrière
            m[i] = np.where(a * b > 0, 3 * (t[i + 1] - t[i - 1]) / ((2 * t[i + 1] - t[i] - t[i - 1]) / np.where(a == 0, 1, a) + (t[i + 1] + t[i] - 2 * t[i - 1]) / np.where(b == 0, 1, b)), 0)
        pistes[voie] = (t, v, m)
    return pistes


def lire(pistes, t):
    p = {}
    for voie, (k, v, m) in pistes.items():
        i = int(np.clip(np.searchsorted(k, t, "right") - 1, 0, len(k) - 1))
        if t <= k[0]:
            p[voie] = v[0]
        elif i >= len(k) - 1:
            p[voie] = v[-1]
        else:
            h = k[i + 1] - k[i]
            s = (t - k[i]) / h
            p[voie] = (2 * s**3 - 3 * s**2 + 1) * v[i] + (s**3 - 2 * s**2 + s) * h * m[i] + (3 * s**2 - 2 * s**3) * v[i + 1] + (s**3 - s**2) * h * m[i + 1]
    return p


def enchainer(liste, fiches):
    """Met bout à bout des fiches : la suivante coupe la fin de la précédente, comme dans le jeu."""
    # tours : pirouettes ; culbutes [avant, droite] : roulades ; moulinets [azimut, hauteur] : tours de l'arme seule
    cles, tours, culbutes, moulinets, x0 = [], 0, np.zeros(2), np.zeros(2), np.zeros(3)
    for rang, etape in enumerate(liste):
        f = fiches[etape["geste"]]
        debut, fin = etape["t"], liste[rang + 1]["t"] if rang + 1 < len(liste) else math.inf
        for c in f["cles"]:
            t = debut + c["t"] * etape.get("allure", 1)
            if t >= fin - 1e-6 and rang + 1 < len(liste):
                break
            q = {"t": t}
            for k, v in c.items():
                if k in VOIES:
                    v = np.array(np.atleast_1d(v), float)
                    for i in VOIES[k][1]:
                        v[i] += 360 * tours
                    if k == "racine":
                        v[:3] += x0
                    if k == "bascule":
                        v += 360 * culbutes
                    if k == "arme":
                        v += 360 * moulinets
                    q[k] = v
                elif k != "t":
                    q[k] = v
            cles.append(q)
        tours += f.get("tours", 0)
        culbutes = culbutes + f.get("culbutes", (0, 0))
        moulinets = moulinets + f.get("moulinets", (0, 0))
    return cles


def coupe(t, pointe, prise):
    """Le croissant qui suit la lame : plan, centre, rayon, angles et avancée de la tête."""
    m = pointe.mean(0)
    _, _, vt = np.linalg.svd(pointe - m)
    n = vt[2] * np.sign(np.cross(pointe[len(t) // 3] - m, pointe[len(t) // 3 + 1] - m) @ vt[2] or 1)
    n = n if n[2] >= 0 else -n
    ax = unit(np.array([1., 0, 0]) - n * n[0])
    ay = np.cross(n, ax)
    q = np.stack([(pointe - m) @ ax, (pointe - m) @ ay], 1)
    a = np.column_stack([2 * q, np.ones(len(q))])
    c = np.linalg.lstsq(a, (q * q).sum(1), rcond=None)[0][:2]
    centre = m + ax * c[0] + ay * c[1]
    d = np.stack([(pointe - centre) @ ax, (pointe - centre) @ ay], 1)
    ang = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    tete = (ang - ang[0]) / (ang[-1] - ang[0])
    creux = np.linalg.norm(prise - centre, axis=1).mean()
    return {"centre": centre, "x": ax, "y": ay, "z": n, "rayon": float(np.linalg.norm(d, axis=1).max()), "creux": float(creux), "angle": float(ang[0]), "ouverture": float(ang[-1] - ang[0]),
            "tete": [(float(a), float(np.clip(b, 0, 1))) for a, b in zip(t, tete)]}


def fil_unique(lame, vit):
    """Tranchant d'une arme à un seul fil, comme la hache : il se tourne d'avance vers le coup qui vient et ne frappe jamais du dos."""
    v = vit - lame * (vit * lame).sum(1, keepdims=True)
    force = np.maximum(np.linalg.norm(v, axis=1) - 12, 0) ** 2  # ni l'armé ni le retour ne font rouler le manche
    fil, avant = np.zeros_like(lame), np.cross([0, 1., 0], lame[0])
    for i, l in enumerate(lame):
        avant = unit(avant - l * (avant @ l))
        k = slice(max(i - 3, 0), i + 22)
        w = force[k, None] * np.linspace(1, .3, len(force[k]))[:, None]
        but = ((v[k] - ((v[k] @ l) / (1.0001 + lame[k] @ l))[:, None] * (lame[k] + l)) * w).sum(0)  # ramené au manche d'à présent
        but -= l * (but @ l)
        if np.linalg.norm(but) > 1:
            a = math.degrees(math.atan2(np.cross(avant, but) @ l, avant @ but))
            a = math.radians(np.clip(a * .35, -11, 11))
            avant = unit(avant * math.cos(a) + np.cross(l, avant) * math.sin(a))
        fil[i] = avant
    return fil


def cuire(corps, liste, fiches, duree, arme):
    pistes = melanger(enchainer(liste, fiches))
    n = int(round(duree * CADENCE)) + 1
    os_ = list(corps.j)
    m = np.zeros((n, len(os_) + 1, 12), np.float32)
    prise, lame, bras, pires = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3)), {}
    for i in range(n):
        r, x, prise[i], lame[i], bras[i], manque = corps.poser(lire(pistes, i / CADENCE), arme)
        for k, o in enumerate(os_):
            m[i, k] = np.column_stack([r[o], x[o] - r[o] @ corps.j[o]]).ravel()
        for k, v in manque.items():
            if v > pires.get(k, (0,))[0]:
                pires[k] = (round(float(v), 3), round(i / CADENCE, 3))
    pointe = prise + lame * arme["longueur"] * corps.e
    vit = np.gradient(pointe, 1 / CADENCE, axis=0)
    seul = arme["porte"] == "r" and arme["pointe"][0] > .05  # tête déportée : un seul tranchant
    fil = fil_unique(lame, vit) if seul else np.zeros((n, 3))
    avant = None
    for i in range(0 if not seul else n, n):  # le tranchant suit la coupe, sans jamais se retourner d'un coup
        if arme["porte"] == "l":  # un arc regarde là où le bras le pointe
            fil[i] = unit(bras[i] - lame[i] * (bras[i] @ lame[i]))
            continue
        v = vit[i] - lame[i] * (vit[i] @ lame[i])
        s = np.linalg.norm(v)
        repli = avant if avant is not None else np.cross(lame[i], [0, 1., 0])
        if s > 1e-6 and v @ repli < 0 and arme.get("deux_tranchants", True):
            v = -v
        w = min(s / 9, 1) ** 2
        f = unit(repli - lame[i] * (repli @ lame[i])) * (1 - w * .5) + (v / s if s > 1e-6 else 0) * w * .5
        fil[i] = avant = unit(f - lame[i] * (f @ lame[i]))
    for i in range(n):
        m[i, -1] = np.column_stack([np.stack([fil[i], np.cross(lame[i], fil[i]), lame[i]], 1), prise[i]]).ravel()
    coupes = {}
    for etape in liste:
        for nom, (a, b) in fiches[etape["geste"]].get("coupes", {}).items():
            k = np.arange(int(round((etape["t"] + a) * CADENCE)), int(round((etape["t"] + b) * CADENCE)) + 1)
            coupes[nom] = coupe(k / CADENCE - etape["t"], pointe[k], prise[k])
    return {"cadence": CADENCE, "images": n, "os": len(os_) + 1, "m": base64.b64encode(m.astype("<f4").tobytes()).decode(), "coupes": coupes}, pires


def lire_fiches():
    return {f.stem: json.loads(f.read_text("utf-8")) for f in sorted(FICHES.glob("*.json"))}


def lire_squelette():
    return json.loads((RACINE / "design/vfx/squelette.json").read_text("utf-8"))


def quaternion(x, y, z):
    """[x, y, z, w] depuis trois axes."""
    m = np.stack([x, y, z], 1)
    t = np.trace(m)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4]
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = math.sqrt(1 + m[i, i] - m[j, j] - m[k, k]) * 2
        q = [0, 0, 0, (m[k, j] - m[j, k]) / s]
        q[i], q[j], q[k] = s / 4, (m[j, i] + m[i, j]) / s, (m[k, i] + m[i, k]) / s
    return q


def ecrire_coupes(verifier=False):
    """Mesure sur chaque geste le croissant que l'arme trace, en partant de la garde de la classe."""
    squelette, fiches, rendu = lire_squelette(), lire_fiches(), {}
    corps = Corps(squelette["repos"])
    net = lambda v: [round(float(a), 4) + 0. for a in v]  # noqa: E731
    for nom, f in fiches.items():
        if not f.get("coupes"):
            continue
        garde, arme = f.get("garde"), squelette["armes"][f.get("arme", "epee")]
        depart = .6
        liste = ([{"geste": garde, "t": 0}] if garde else []) + [{"geste": nom, "t": depart if garde else 0}]
        fin = max(b for _, b in f["coupes"].values())
        cuit, _ = cuire(corps, liste, fiches, depart + fin + .05, arme)
        rendu[nom] = [{"nom": k, "centre": net(c["centre"]), "tour": net(quaternion(c["x"], c["y"], c["z"])), "angle": round(c["angle"], 4), "ouverture": round(c["ouverture"], 4),
                       "rayon": round(c["rayon"], 3), "creux": round(c["creux"], 3), "tete": [net(h) for h in c["tete"]]} for k, c in cuit["coupes"].items()]
        for c in rendu[nom]:
            print(f"{nom} {c['nom']} : rayon {c['rayon']} m, ouverture {round(math.degrees(c['ouverture']))}°")
    lignes = ",\n".join(f'    {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}' for k, v in rendu.items())
    texte = '{\n  "sens": "Trajet des armes, mesuré par tools/vfx/gestes.py sur les fiches de gestes. Ne pas corriger à la main.",\n  "gestes": {\n' + lignes + "\n  }\n}\n"
    if verifier:
        if not COUPES.exists() or COUPES.read_text("utf-8") != texte:
            raise SystemExit("design/vfx/coupes.json n'est plus à jour : relancer python tools/vfx/gestes.py coupes")
        print("coupes.json à jour")
    else:
        COUPES.write_text(texte, "utf-8")


if __name__ == "__main__":
    if sys.argv[1:] not in (["coupes"], ["coupes", "--verifier"]):
        raise SystemExit(__doc__)
    ecrire_coupes("--verifier" in sys.argv)
