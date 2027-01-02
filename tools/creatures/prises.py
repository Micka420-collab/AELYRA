"""Points d'accroche d'une bête, et ce que le jeu doit savoir de ses gestes.

Un point d'accroche tient à un os. Son X part vers l'extérieur, dans le sens où le coup, le souffle ou le butin s'en va.
L'atelier compte Y vers la gauche, Unreal vers la droite : tout ce qui sort d'ici vers le jeu est déjà retourné, et chaque
fiche le dit. La racine de la bête reste à l'origine : c'est le jeu qui la place, l'avance et la fait bondir.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from personnages.squelette import MIROIR

from . import regles as R

REPERE = "Unreal : X devant, Y à droite, Z en haut, centimètres, racine de la bête à l'origine"
# le jeu lit la matière sous le point de contact et choisit l'effet ; le geste ne la connaît pas
SURFACES = ("eau", "pierre", "bois", "herbe")
AXES = {                                                  # colonnes X, Y, Z ; X est le sens du départ
    "devant": np.eye(3),
    "haut": np.array([[0.0, 0, -1], [0, 1, 0], [1, 0, 0]]),
    "bas": np.array([[0.0, 0, 1], [0, 1, 0], [-1, 0, 0]]),
}


@dataclass(frozen=True)
class Prise:
    nom: str
    os: str
    position: tuple                                      # centimètres, dans le repère de l'os
    axes: np.ndarray = field(default_factory=lambda: np.eye(3))      # rotation dans le repère de l'os
    role: str = ""

    def __post_init__(self):
        r = np.asarray(self.axes, float)
        if r.shape != (3, 3) or np.abs(r.T @ r - np.eye(3)).max() > 1e-9 or np.linalg.det(r) < 0:
            raise ValueError(f"{self.nom} : ses axes ne forment pas une rotation")
        if len(self.position) != 3 or not np.isfinite(np.asarray(self.position, float)).all():
            raise ValueError(f"{self.nom} : place illisible")

    @property
    def locale(self) -> np.ndarray:
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = self.axes, self.position
        return m

    def monde(self, pose: dict[str, np.ndarray]) -> np.ndarray:
        """Place 4x4 dans une pose (nom d'os -> matrice globale), repère de l'atelier."""
        return np.asarray(pose[self.os], float) @ self.locale


# ---- vers Unreal ---------------------------------------------------------------------------------------------------------
def retourne(m) -> np.ndarray:
    """Place 4x4 de l'atelier (main droite) -> la même dans Unreal (main gauche)."""
    m = np.asarray(m, float)
    r = np.eye(4)
    r[:3, :3], r[:3, 3] = MIROIR @ m[:3, :3] @ MIROIR, MIROIR @ m[:3, 3]
    return r


def rotateur(r) -> tuple[float, float, float]:
    """(roulis, tangage, lacet) d'Unreal, en degrés, pour une rotation déjà retournée. Même calcul que `FMatrix::Rotator`."""
    x, y, z = np.asarray(r, float).T
    p, l = math.atan2(x[2], math.hypot(x[0], x[1])), math.atan2(x[1], x[0])
    sy = np.array([-math.sin(l), math.cos(l), 0.0])
    return tuple(math.degrees(a) + 0.0 for a in (math.atan2(z @ sy, y @ sy), p, l))


def du_rotateur(roulis, tangage, lacet) -> np.ndarray:
    """L'inverse : les axes X, Y, Z (en colonnes) d'un `FRotator`, comme `FRotationMatrix`."""
    (sr, cr), (sp, cp), (sy, cy) = ((math.sin(math.radians(a)), math.cos(math.radians(a))) for a in (roulis, tangage, lacet))
    return np.array([[cp * cy, cp * sy, sp],
                     [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp],
                     [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]]).T


def _n(x, chiffres=3):
    """Arrondi lisible, sans zéro négatif."""
    return [round(float(v), chiffres) + 0.0 for v in np.ravel(x)]


def fiche_prise(p: Prise) -> dict:
    m = retourne(p.locale)
    return dict(nom=p.nom, os=p.os, position_cm=_n(m[:3, 3]), rotation_deg=dict(zip(("roulis", "tangage", "lacet"), _n(rotateur(m[:3, :3])))), role=p.role)


# ---- les gestes ------------------------------------------------------------------------------------------------------------
def frappes(g, prises: dict[str, Prise], instant=None) -> dict[str, np.ndarray]:
    """Place de chaque point qui frappe au dernier contact, dans le repère de l'atelier."""
    if not g.contacts:
        return {}
    absents = [n for n in g.frappe if n not in prises]
    if absents:
        raise ValueError(f"{g.nom} frappe avec {', '.join(absents)}, que la bête n'a pas")
    pose = g.poses[g.image(g.contacts[-1] if instant is None else instant)]
    return {n: prises[n].monde(pose)[:3, 3] for n in g.frappe}


def _arrivee(g, p: Prise, instant) -> np.ndarray:
    """Vitesse du point juste avant le contact : elle dit lequel frappe vraiment, et dans quel sens partent les éclats."""
    i = g.image(instant)
    if i == 0:
        return np.zeros(3)
    return (p.monde(g.poses[i])[:3, 3] - p.monde(g.poses[i - 1])[:3, 3]) * g.cadence


def _pas(g) -> list[dict]:
    """Les instants où un pied se pose : bruits de pas, éclaboussures, traces mouillées."""
    r = []
    for os_, pose in g.appuis.items():
        pose = np.asarray(pose, bool)
        avant = np.roll(pose, 1)
        if not g.boucle:
            avant[0] = True
        r += [dict(instant_s=round(int(i) / g.cadence, 6), os=os_) for i in np.nonzero(pose & ~avant)[0]]
    return sorted(r, key=lambda x: (x["instant_s"], x["os"]))


def fiche_geste(g, prises: dict[str, Prise], attaque: R.Attaque | None = None, fichier: str | None = None) -> dict:
    """Tout ce que le jeu lit d'un geste. Une attaque donne en plus la course de ses points d'accroche, image par image."""
    e = R.controle_marques(g)
    if e:
        raise ValueError(f"{g.nom} : " + " ; ".join(e))
    r = dict(nom=g.nom, fichier=fichier, boucle=g.boucle, cadence=g.cadence, images=len(g.poses), duree_s=round(g.duree, 6), vitesse_cm_s=g.vitesse,
             note=g.note, pas=_pas(g), lueur=[[round(float(t), 6), round(float(f), 4)] for t, f in g.lueur],
             elan=None if g.bond is None else dict(debut_s=g.bond[0], fin_s=g.bond[1], max_cm=g.bond[2]))
    if attaque is None and not g.contacts:
        return r
    onde = attaque.rayon if attaque is not None and attaque.forme == "around" else 0.0
    dernier = g.contacts[-1] if g.contacts else None
    contacts = []
    for c in g.contacts:
        places, vites = frappes(g, prises, c), {n: _arrivee(g, prises[n], c) for n in g.frappe}
        fort = max(np.linalg.norm(v) for v in vites.values())
        contacts.append(dict(
            instant_s=round(float(c), 6), porte=c == dernier, onde_cm=round(onde, 3) if c == dernier else 0.0, surface=None,
            points={n: dict(position_cm=_n(MIROIR @ p), sol_cm=_n(MIROIR @ (p * [1, 1, 0])), arrivee_cm_s=_n(MIROIR @ vites[n], 1),
                            frappe=bool(np.linalg.norm(vites[n]) >= 0.5 * fort)) for n, p in places.items()}))
    course = {n: _n(np.array([retourne(p.monde(q))[:3, 3] for q in g.poses]).round(2), 2) for n, p in prises.items()}
    sens = {n: _n(np.array([retourne(p.monde(q))[:3, 0] for q in g.poses]), 3) for n, p in prises.items() if n in g.frappe}
    par3 = lambda x: [x[i:i + 3] for i in range(0, len(x), 3)]
    r.update(frappe=list(g.frappe), fenetre_s=None if g.fenetre is None else [round(float(x), 6) for x in g.fenetre], contacts=contacts,
             positions_cm={n: par3(x) for n, x in course.items()}, sens={n: par3(x) for n, x in sens.items()})
    if attaque is not None:
        r["regle"] = dict(id=attaque.id, nom=attaque.nom, annonce=attaque.annonce, forme=attaque.forme, portee_cm=round(attaque.portee, 3), angle_deg=attaque.angle,
                          largeur_cm=round(attaque.largeur, 3), onde_cm=round(onde, 3), preparation_s=attaque.preparation, retour_s=attaque.retour, recharge_s=attaque.recharge,
                          evitee_en_l_air=attaque.au_sol)
    return r
