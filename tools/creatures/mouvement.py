"""Met une bête en mouvement : clés et allures, ressorts, choses qui pendent, pas au sol, membres à deux os.

Tout se règle en fonctions du temps, sur toutes les images à la fois. Les longueurs sont en centimètres, les angles en
degrés, les durées en secondes. Une pose est un dictionnaire nom d'os -> matrice globale 4x4 ; la racine ne bouge jamais,
c'est le jeu qui déplace la bête.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from personnages.maillage import unitaire

GRAVITE = 981.0                                          # cm/s²


# ---- le temps --------------------------------------------------------------------------------------------------------
ALLURES = {
    "droit": lambda u: u,
    "doux": lambda u: u * u * (3 - 2 * u),               # part et arrive sans à-coup
    "ample": lambda u: u ** 3 * (u * (6 * u - 15) + 10),
    "part": lambda u: u ** 2.2,                          # prend de la vitesse
    "claque": lambda u: u ** 4,                          # retenu, puis arrive à pleine vitesse
    "freine": lambda u: 1 - (1 - u) ** 3,                # part vite, s'arrête doucement
    "tient": lambda u: 1 - (1 - u) ** 6,
    "depasse": lambda u: 1 + 2.70158 * (u - 1) ** 3 + 1.70158 * (u - 1) ** 2,   # va un peu trop loin et revient
}


def joue(t, *cles) -> np.ndarray:
    """Suit des clés (instant, valeur, allure d'arrivée). Avant la première et après la dernière, la valeur ne bouge plus."""
    t = np.asarray(t, float)
    quand = np.array([c[0] for c in cles], float)
    if len(cles) < 2 or (np.diff(quand) <= 0).any():
        raise ValueError("il faut au moins deux clés, dans l'ordre du temps")
    val = np.array([np.asarray(c[1], float) for c in cles])
    i = np.clip(np.searchsorted(quand, t, "right") - 1, 0, len(cles) - 2)
    u = np.clip((t - quand[i]) / (quand[i + 1] - quand[i]), 0, 1)
    f = np.empty_like(u)
    for k in range(len(cles) - 1):
        m = i == k
        f[m] = ALLURES[cles[k + 1][2] if len(cles[k + 1]) > 2 else "doux"](u[m])
    f = f.reshape(f.shape + (1,) * (val.ndim - 1))
    return val[i] * (1 - f) + val[i + 1] * f


def instants(duree, cadence, boucle=False) -> np.ndarray:
    """Une image tous les 1/cadence. Une boucle ne répète pas sa première image, un geste garde sa dernière."""
    n = duree * cadence
    if abs(n - round(n)) > 1e-6:
        raise ValueError(f"{duree} s ne tombent pas juste à {cadence} images par seconde")
    return np.arange(round(n) + (0 if boucle else 1)) / cadence


def ressort(cible, cadence, hertz, amorti=0.55, boucle=False, pas=8, depart=None) -> np.ndarray:
    """Ce qui est souple suit avec un temps de retard et oscille. En boucle, on attend que le mouvement se répète.

    `depart` : place au premier instant, si ce n'est pas celle de la cible.
    """
    x = np.asarray(cible, float)
    n, w, dt = len(x), 2 * math.pi * hertz, 1 / (cadence * pas)
    y, v, r = np.array(x[0] if depart is None else depart, float), np.zeros_like(x[0]), np.empty_like(x)
    tours = max(2, math.ceil(9 / (amorti * w) * cadence / n)) if boucle else 1
    for k in range(tours * n):
        i = k % n
        s = x[(i + 1) % n] if boucle or i + 1 < n else x[i]
        if k >= (tours - 1) * n:
            r[i] = y
        for j in range(pas):
            c = x[i] + (s - x[i]) * ((j + 0.5) / pas)
            v = v + dt * (w * w * (c - y) - 2 * amorti * w * v)
            y = y + dt * v
    return r


def derive(x, cadence, boucle=False) -> np.ndarray:
    """Vitesse, image par image."""
    x = np.asarray(x, float)
    if boucle:
        return (np.roll(x, -1, 0) - np.roll(x, 1, 0)) * (cadence / 2)
    return np.gradient(x, axis=0) * cadence


# ---- rotations -------------------------------------------------------------------------------------------------------
def tour(axe, degres) -> np.ndarray:
    a = unitaire(np.asarray(axe, float))
    t = math.radians(float(degres))
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(t) * k + (1 - math.cos(t)) * k @ k


def assiette(roulis, tangage, lacet) -> np.ndarray:
    """Attitude du corps : roulis autour de X (dos vers la droite si positif), tangage (nez en bas si positif), lacet (vers la gauche)."""
    return tour((0, 0, 1), lacet) @ tour((0, 1, 0), tangage) @ tour((1, 0, 0), roulis)


def arc(a, b, borne=180.0) -> np.ndarray:
    """Plus petite rotation qui mène la direction a sur b, arrêtée à `borne` degrés."""
    a, b = unitaire(np.asarray(a, float)), unitaire(np.asarray(b, float))
    n = np.cross(a, b)
    s, c = np.linalg.norm(n), float(a @ b)
    if s < 1e-9:
        if c > 0:
            return np.eye(3)
        n = np.cross(a, [1.0, 0, 0] if abs(a[0]) < 0.9 else [0, 1.0, 0])
    return tour(n, min(math.degrees(math.atan2(s, c)), borne))


def angle(r) -> float:
    """Angle d'une rotation, en degrés ; précis aussi pour les tout petits angles."""
    v = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]])
    return math.degrees(math.atan2(np.linalg.norm(v) / 2, (np.trace(r) - 1) / 2))


def pose4(rotation, position) -> np.ndarray:
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = rotation, position
    return m


# ---- membres et appuis -------------------------------------------------------------------------------------------------
def coude(epaule, cible, l1, l2, cote) -> tuple[np.ndarray, np.ndarray]:
    """Bras à deux os : place du coude, poussé vers `cote`, et place atteinte par la main (la cible, si elle est à portée)."""
    d = np.asarray(cible, float) - epaule
    l = np.linalg.norm(d)
    u = d / max(l, 1e-9)
    l = min(max(l, abs(l1 - l2) * 1.02 + 1e-6), (l1 + l2) * 0.9985)
    c = (l1 * l1 + l * l - l2 * l2) / (2 * l1 * l)
    p = np.asarray(cote, float)
    p = unitaire(p - (p @ u) * u)
    return epaule + l1 * (c * u + math.sqrt(max(1 - c * c, 0)) * p), epaule + l * u


def pendule(corps, point, longueur, cadence, amorti=0.16, boucle=False, repos=(0, 0, -1)) -> np.ndarray:
    """Direction, dans le repère du corps, de ce qui pend à `point` quand le corps bouge. `corps` : matrices globales, une par image."""
    m = np.asarray(corps, float)
    p = (m[:, :3, :3] @ np.asarray(point, float)) + m[:, :3, 3]
    a = derive(derive(p, cadence, boucle), cadence, boucle)
    g = np.einsum("nji,nj->ni", m[:, :3, :3], np.array([0, 0, -GRAVITE]) - np.clip(a, -3 * GRAVITE, 3 * GRAVITE)) / GRAVITE
    depart = None if boucle else -m[0, 2, :3] - np.asarray(repos, float)         # avant le geste, rien ne bouge : il pend tout droit
    d = ressort(g - np.asarray(repos, float), cadence, math.sqrt(GRAVITE / longueur) / (2 * math.pi), amorti, boucle, depart=depart)
    return unitaire(d + np.asarray(repos, float))


def pas(phase, appui, longueur, leve, elan=1.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Un pied sur un cycle : (avance, hauteur, posé), pour une phase entre 0 et 1, le pied se posant à 0.

    Posé, il recule à vitesse constante de `longueur` sur la part `appui` du cycle : il ne glisse pas quand la bête avance.
    En l'air, il part et revient à cette même vitesse, donc il se pose sans racler.
    """
    q = np.asarray(phase, float) % 1.0
    pose = q < appui
    s = np.clip((q - appui) / (1 - appui), 0, 1)
    v = -longueur * (1 - appui) / appui * elan
    h00, h10, h01, h11 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s, -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
    x = np.where(pose, longueur * (0.5 - q / appui), h00 * (-longueur / 2) + h10 * v + h01 * (longueur / 2) + h11 * v)
    z = np.where(pose, 0.0, leve * np.sin(np.pi * s ** 0.85) ** 2)
    return x, z, pose


def ecarte(manque, regle, bornes=(0.0, 90.0), pas=3.0) -> float:
    """Plus petit écart entre `bornes` qui dégage un membre. `manque(x)` : hauteur de son point le plus bas, à rendre positive.

    `regle` : dernier écart trouvé, pour chercher d'abord tout près. Si rien ne dégage, rend l'écart qui fait le mieux.
    """
    if manque(bornes[0]) >= 0:
        return bornes[0]
    x = np.unique(np.clip(np.concatenate([[regle], np.arange(bornes[0], bornes[1] + pas, pas)]), *bornes))
    h = np.array([manque(k) for k in x])
    if (h < 0).all():
        return float(x[h.argmax()])
    i = int(np.argmax(h >= 0))
    a, b = x[max(i - 1, 0)], x[i]
    for _ in range(12):
        c = 0.5 * (a + b)
        a, b = (a, c) if manque(c) >= 0 else (c, b)
    return float(b)


def enveloppe(x, cadence, large=0.05) -> np.ndarray:
    """Lisse une suite d'écarts sans jamais passer dessous : le membre se dégage un peu avant et revient un peu après."""
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d
    n = max(1, round(large * cadence))
    return np.maximum(gaussian_filter1d(maximum_filter1d(np.asarray(x, float), 4 * n + 1, axis=0, mode="nearest"), n, axis=0, mode="nearest"), x)


# ---- squelette ---------------------------------------------------------------------------------------------------------
class Pantin:
    """Pose un squelette : `tours` tourne ou décale un os dans ses propres axes, `mondes` impose sa place globale."""

    def __init__(self, sq):
        self.sq = sq
        self.locales = {n: sq.locale(n) for n in sq.noms}

    def pose(self, tours=None, mondes=None) -> dict[str, np.ndarray]:
        tours, mondes, g = tours or {}, mondes or {}, {}
        inconnus = (set(tours) | set(mondes)) - set(self.sq.noms)
        if inconnus:
            raise KeyError(f"os inconnus : {sorted(inconnus)}")
        for n in self.sq.noms:
            if n in mondes:
                g[n] = np.asarray(mondes[n], float)
                continue
            p = self.sq.os[n].parent
            m = self.locales[n]
            if n in tours:
                t = np.asarray(tours[n], float)
                m = m @ (t if t.shape == (4, 4) else pose4(t, (0, 0, 0)))
            g[n] = m if p is None else g[p] @ m
        return g


@dataclass
class Geste:
    """Une animation prête à écrire : poses à cadence fixe, et ce que le jeu doit en savoir."""
    nom: str
    poses: list[dict[str, np.ndarray]]
    cadence: int
    boucle: bool = False
    vitesse: float = 0.0                                 # avance vers +X qui va avec les appuis, en cm/s
    appuis: dict[str, np.ndarray] = field(default_factory=dict)      # os -> images où son bout est posé
    contacts: tuple = ()                                 # instants où l'attaque touche, en secondes
    frappe: tuple = ()                                   # points d'accroche qui frappent
    fenetre: tuple | None = None                         # (début, fin) du passage tranchant
    bond: tuple | None = None                            # (départ, arrivée, centimètres) : élan que le jeu ajuste à la distance de la cible
    lueur: tuple = ()                                    # (instant, force) : éclat demandé à la matière, 1 au repos
    note: str = ""

    @property
    def duree(self) -> float:
        return (len(self.poses) - (0 if self.boucle else 1)) / self.cadence

    def image(self, instant) -> int:
        i = instant * self.cadence
        if abs(i - round(i)) > 1e-6 or not 0 <= round(i) < len(self.poses):
            raise ValueError(f"{self.nom} : {instant} s n'est pas une image de l'animation")
        return round(i)


# ---- contrôles -----------------------------------------------------------------------------------------------------------
def controle_geste(g: Geste, sq, bouts: dict[str, np.ndarray] | None = None, libres=("racine", "corps"), glisse=0.15, saut=50.0) -> dict:
    """Refuse un os qui s'étire, une boucle qui saute, un pied posé qui glisse ou s'enfonce, un membre qui se téléporte.

    `bouts` : pour chaque os porteur, le point de contact dans son repère. `libres` : os qui ont le droit de quitter leur
    place sur leur parent. `glisse` et l'enfoncement sont en centimètres, `saut` est le plus grand angle permis d'une image
    à l'autre, ramené à 60 images par seconde.
    """
    faux, n = [], len(g.poses)
    m = {o: np.stack([p[o] for p in g.poses]) for o in sq.noms}
    for o, x in m.items():
        r = x[:, :3, :3]
        if not np.isfinite(x).all():
            raise ValueError(f"{g.nom} : {o} n'a pas de place")
        if np.abs(np.einsum("nji,njk->nik", r, r) - np.eye(3)).max() > 1e-6 or (np.linalg.det(r) < 0.999).any():
            faux.append(f"{o} est déformé")
        p = sq.os[o].parent
        if p is not None and o not in libres:
            l = np.einsum("nji,nj->ni", m[p][:, :3, :3], x[:, :3, 3] - m[p][:, :3, 3])
            e = np.abs(l - sq.locale(o)[:3, 3]).max()
            if e > 1e-3:
                faux.append(f"{o} se détache de {p} de {e:.2f} cm")
    if np.abs(m["racine"] - np.eye(4)).max() > 1e-9:
        faux.append("la racine bouge")
    plus = 0.0
    for o, x in m.items():
        suite = np.concatenate([x, x[:1]]) if g.boucle else x
        a = np.array([angle(u[:3, :3].T @ v[:3, :3]) for u, v in zip(suite, suite[1:])]) * g.cadence / 60
        d = np.linalg.norm(np.diff(suite[:, :3, 3], axis=0), axis=1) * g.cadence / 60
        plus = max(plus, float(a.max()))
        if a.max() > saut:
            faux.append(f"{o} tourne de {a.max():.0f} degrés en une image, à l'image {int(a.argmax())}")
        if g.boucle and n > 3:
            for nom, y, tol in (("angle", a, 0.4), ("place", d, 0.12)):
                voisins = max(y[-2], y[0], y[-1 - n // 2 : -1].max() * 0.8)
                if y[-1] > voisins * 1.6 + tol:
                    faux.append(f"{o} : la boucle saute ({nom} {y[-1]:.2f} contre {voisins:.2f})")
    pire = 0.0
    for o, pose in g.appuis.items():
        b = np.append(np.asarray(bouts[o], float), 1.0)
        p = (m[o] @ b)[:, :3]
        z = p[pose, 2]
        if len(z) and np.abs(z).max() > 0.2:
            faux.append(f"{o} : pied posé à {np.abs(z).max():.2f} cm du sol")
        if p[:, 2].min() < -0.3:
            faux.append(f"{o} : pied enfoncé de {-p[:, 2].min():.2f} cm")
        suiv = np.roll(np.arange(n), -1) if g.boucle else np.minimum(np.arange(n) + 1, n - 1)
        k = pose & pose[suiv] & (suiv != np.arange(n))
        if k.any():
            e = np.linalg.norm(p[suiv][k] - p[k] + [g.vitesse / g.cadence, 0, 0], axis=1).max()
            pire = max(pire, float(e))
            if e > glisse:
                faux.append(f"{o} glisse de {e:.2f} cm par image")
    if faux:
        raise ValueError(f"{g.nom} refusé : " + " ; ".join(faux))
    return dict(nom=g.nom, images=n, cadence=g.cadence, duree=round(g.duree, 4), boucle=g.boucle, tour_max=round(plus, 1), glisse_max=round(pire, 3))
