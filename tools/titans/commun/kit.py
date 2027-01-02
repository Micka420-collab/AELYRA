"""Le vocabulaire bâti d'AELYRA : ce que toutes les maisons ont en commun, pour qu'une ville ait une seule main.

Convention des façades : on les regarde depuis la rue vers +Y. La façade est le plan y = 0, X va vers la droite, Z monte,
et tout ce qui dépasse avance vers -Y. Pour travailler sur un autre mur, on ouvre un repère tourné :

    with f.repere((x, y, 0), tour=90): kit.fenetre(f, s, 0, 1.2, 0.9, 1.3)

Chaque pièce sait se simplifier : elle lit `f.detail` (0 de près, 3 très loin) et retire ce qui ne se verrait plus.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np

from .forge import Forge, arc, bezier, lisser, unitaire

# Repère d'un dessin posé sur une façade : (px, py) deviennent (x, z), l'épaisseur sort vers -Y.
FACADE = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])
CARRE = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
CHANFREIN = [(-0.8, -1), (0.8, -1), (1, -0.8), (1, 0.8), (0.8, 1), (-0.8, 1), (-1, 0.8), (-1, -0.8)]

# Atlas des enseignes et du feuillage : seize cases, quatre par rangée, la première en haut à gauche.
ENSEIGNES = ("cadran", "cadran_ronde", "etoile", "vague", "auberge", "banque", "courrier", "guilde",
             "logement", "marche", "ecurie", "reviens_vite", "horaires", "quai", "greffe", "caravane")
FEUILLAGE = ("erable_a", "erable_b", "erable_vert", "feuille_a", "feuille_b", "liane_a", "liane_b", "mousse_pend",
             "herbe_a", "herbe_b", "fleur_blanche", "fleur_jaune", "fleur_violette", "lavande", "fougere", "lierre")


def case(nom: str, marge=0.004):
    """Les UV (u0, v0, u1, v1) d'une case d'atlas, v vers le haut."""
    k = (ENSEIGNES if nom in ENSEIGNES else FEUILLAGE).index(nom)
    x, y = k % 4, k // 4
    return (x / 4 + marge, 1 - (y + 1) / 4 + marge, (x + 1) / 4 - marge, 1 - y / 4 - marge)


@dataclass(frozen=True)
class Style:
    """Les couleurs d'une ville. Les teintes se multiplient à la texture : blanc = la texture telle quelle."""
    nom: str
    bois: tuple = ("#FFFFFF", "#F0DCCB", "#E2CDBE")
    enduits: tuple = ("#FFFFFF", "#FFF1DE", "#F6E2CC", "#E9EEE8")
    socle: str = "#9FB0C4"                      # pierre bleue des soubassements
    pierre: str = "#FFFFFF"
    toits: tuple = ("#2F4A5E", "#3E5F78", "#27404F", "#35566B")
    toiles: tuple = ("#3F4A7C", "#F1E8D6")      # deux couleurs de rayures
    portes: tuple = ("#5E7FA0", "#8C4A3C", "#6E8F7E", "#C99B5A")
    os: str = "#F3E9D2"


OSTRELLE = Style("ostrelle")


def melange(f: Forge, choix):
    return choix[int(f.alea.integers(0, len(choix)))]


# ------------------------------------------------------------------------------------------------ dessin
def baie(l, h, voussure=0.6, n=10):
    """Contour d'une ouverture posée sur y = 0, centrée en x. `voussure` : 0 = linteau droit, 1 = plein cintre."""
    w, fl = l / 2, voussure * l / 2
    if fl < 1e-3:
        return [(-w, 0), (w, 0), (w, h), (-w, h)]
    r = (w * w + fl * fl) / (2 * fl)
    a = math.degrees(math.asin(min(1.0, w / r)))
    return [(-w, 0), (w, 0)] + arc(0, h - r, r, 90 - a, 90 + a, n)


def courbe(f: Forge, points, largeur, epaisseur, lisse=14, haut=(0, 0, 1), bouts=True, section=None):
    """Une pièce de bois cintrée. `largeur` en travers de `haut`, `epaisseur` selon `haut`."""
    return f.tube(points, np.broadcast_to((largeur / 2, epaisseur / 2), (len(points), 2)), haut=haut, lisse=lisse, bouts=bouts,
                  section=section or (CARRE if f.detail else CHANFREIN), seuil=30)


def cheville(f: Forge, p, r=0.03, vers=(0, -1, 0)):
    """Une cheville de laiton : le détail qui accroche la lumière."""
    if f.detail:
        return
    z = unitaire(vers)
    x = unitaire(np.cross((0.3, 0.2, 1), z))
    f.matiere("laiton")
    f.tour([(r, 0), (r, 0.4 * r), (0.6 * r, 0.9 * r), (0, r)], 6, p, base=np.stack([x, np.cross(z, x), z], 1))


# ------------------------------------------------------------------------------------------------ lumière
def lanterne(f: Forge, p, h=0.62, pans=6, suspendue=True, pompon=True, nom="Lumiere"):
    """La lanterne d'AELYRA : pans de nacre chaude, chapeau relevé. `p` : le centre de sa base."""
    r = h * 0.34
    with f.repere(p):
        f.prise(f"{nom}_{sum(k.startswith(nom) for k in f.prises):02d}", (0, 0, h * 0.42))
        f.matiere("verre_chaud")
        f.tour([(r * 0.80, 0.10 * h), (r * 0.92, 0.70 * h)], pans, facettes=True)
        f.matiere("cuivre_patine" if f.detail < 2 else "fer_noir", "#8C6A50")
        chapeau = [(r * 0.98, 0.69 * h), (r * 1.32, 0.735 * h), (r * 0.74, 0.83 * h), (r * 0.30, 0.94 * h), (r * 0.13, 0.965 * h), (r * 0.17, 1.0 * h), (0, 1.05 * h)]
        f.tour(chapeau if f.detail < 2 else [chapeau[1], chapeau[3], (0, 1.02 * h)], pans, facettes=True)
        f.tour([(0, -0.05 * h), (r * 0.42, 0.0), (r * 0.98, 0.035 * h), (r * 0.98, 0.09 * h), (r * 0.80, 0.115 * h)] if f.detail < 2 else [(0, 0), (r, 0.05 * h), (r * .8, 0.1 * h)], pans, facettes=True)
        if f.detail == 0:
            f.matiere("bois_sombre")
            for k in range(pans):
                a = 2 * math.pi * k / pans
                c, s = math.cos(a), math.sin(a)
                f.poutre((c * r * 0.83, s * r * 0.83, 0.09 * h), (c * r * 0.95, s * r * 0.95, 0.71 * h), 0.05 * h, 0.05 * h, 0.004, dessus=(c, s, 0))
                b = a + math.pi / pans
                q = math.cos(math.pi / pans)
                f.poutre((math.cos(b) * r * 0.82 * q, math.sin(b) * r * 0.82 * q, 0.10 * h), (math.cos(b) * r * 0.94 * q, math.sin(b) * r * 0.94 * q, 0.70 * h), 0.018 * h, 0.018 * h, 0, dessus=(math.cos(b), math.sin(b), 0))
            f.tour([(r * 0.90, 0.40 * h), (r * 0.93, 0.41 * h), (r * 0.93, 0.43 * h), (r * 0.90, 0.44 * h)], pans, facettes=True)
        if suspendue and f.detail < 2:
            f.matiere("fer_noir")
            f.tube([(0, 0, 1.03 * h), (0, 0, 1.30 * h)], 0.014, 5)
        if pompon and f.detail == 0:
            f.matiere("jade")
            f.tour([(0, -0.20 * h), (0.05 * h, -0.16 * h), (0.05 * h, -0.12 * h), (0, -0.08 * h)], 6)
            f.matiere("toile", "#2F8F7C")
            f.tour([(0.045 * h, -0.48 * h), (0.035 * h, -0.24 * h), (0.012 * h, -0.20 * h)], 6)


def potence(f: Forge, p, longueur=0.7, h=0.6, vers=(0, -1, 0)):
    """Un bras de fer forgé avec sa lanterne, fixé au mur en `p`."""
    v = unitaire(vers)
    p = np.asarray(p, float)
    bout = p + v * longueur
    f.matiere("fer_noir")
    if f.detail < 2:
        f.tube([p - (0, 0, 0.45), p + v * longueur * 0.35 + (0, 0, -0.08), p + v * longueur * 0.8 + (0, 0, 0.12), bout + (0, 0, 0.02)], [0.030, 0.026, 0.020, 0.014], 6, lisse=10)
        f.tube([p, bout + v * 0.06], 0.018, 5)
    lanterne(f, bout - (0, 0, h * 1.32), h)


# ------------------------------------------------------------------------------------------------ ouvertures
def fenetre(f: Forge, s: Style, x, z, l=0.9, h=1.3, voussure=0.5, petits=(2, 3), volets=False, bac=False, chaud=None, cadre=0.09, saillie=0.10, appui=True):
    """Une fenêtre dont l'appui est en (x, z). Le cadre dépasse, la vitre reste au nu du mur."""
    if chaud is None:
        chaud = f.alea.random() < 0.72
    n = 8 if f.detail == 0 else 4
    v = voussure if f.detail < 2 else 0
    with f.repere((x, 0, z)):
        f.matiere("verre_chaud" if chaud else "verre_froid")
        f.prisme(baie(l, h, v, n), 0.004, 0.02, base=FACADE, sans=("bas", "cotes"))
        if f.detail >= 3:
            return
        f.matiere("bois_sombre", melange(f, s.bois))
        dehors = [(px + (cadre if px > 0 else -cadre), py) for px, py in baie(l, h, v, n)] if v < 1e-3 else baie(l + 2 * cadre, h + cadre, v, n)
        if v < 1e-3:
            dehors[2], dehors[3] = (l / 2 + cadre, h + cadre), (-l / 2 - cadre, h + cadre)
        f.prisme(dehors, 0, saillie, 0.012, trous=[baie(l, h, v, n)] if f.detail < 2 else (), base=FACADE, sans=("bas",)) if f.detail < 2 else \
            [f.boite((sx * (l + cadre) / 2, -saillie / 2, h / 2), (cadre, saillie, h), sans=("+y",)) for sx in (-1, 1)]
        if f.detail == 0:
            t = 0.032
            for k in range(1, petits[0]):
                px = -l / 2 + l * k / petits[0]
                haut = h - (1 - math.sqrt(max(0, 1 - (2 * px / l) ** 2))) * voussure * l / 2
                f.boite((px, -0.03, haut / 2), (t, 0.04, haut), 0)
            for k in range(1, petits[1]):
                f.boite((0, -0.03, h * k / petits[1] * 0.94), (l, 0.04, t), 0)
        if appui and f.detail < 2:
            f.matiere("calcaire_lisse", s.pierre)
            f.boite((0, -0.11, -0.05), (l + 3.4 * cadre, 0.26, 0.10), 0.02)
        if volets and f.detail < 2:
            f.matiere("bois_clair", melange(f, s.portes))
            for sx in (-1, 1):
                cx = sx * (l / 2 + cadre + l * 0.27)
                f.boite((cx, -0.05, h * 0.46), (l * 0.48, 0.05, h * 0.92), 0.01, fil="z")
                if f.detail == 0:
                    f.matiere("bois_sombre")
                    for zz in (0.16, 0.76):
                        f.boite((cx, -0.085, h * zz), (l * 0.44, 0.03, 0.07), 0.006)
                    f.matiere("bois_clair", melange(f, s.portes))
        if bac and f.detail < 2:
            jardiniere(f, s, (0, -0.24, -0.10), l + 0.1)


def oculus(f: Forge, s: Style, x, z, r=0.7, rayons=8, chaud=True, saillie=0.12, anneau="laiton"):
    """La fenêtre ronde des pignons, à croisillons en étoile. (x, z) : son centre."""
    n = {0: 28, 1: 16, 2: 8}.get(f.detail, 6)
    rond = lambda q: [(q * math.cos(a), q * math.sin(a)) for a in np.arange(n) / n * 2 * math.pi]
    with f.repere((x, 0, z)):
        f.matiere("verre_chaud" if chaud else "verre_froid")
        f.prisme(rond(r), 0.004, 0.02, base=FACADE, sans=("bas", "cotes"))
        if f.detail >= 3:
            return
        f.matiere("bois_sombre", melange(f, s.bois))
        f.prisme(rond(r * 1.20), 0, saillie, 0.015, trous=[rond(r)], base=FACADE, sans=("bas",))
        if f.detail < 2:
            f.matiere(anneau)
            f.prisme(rond(r * 1.05), saillie * 0.6, saillie + 0.025, 0.008, trous=[rond(r * 0.96)], base=FACADE, sans=("bas",))
        if f.detail == 0:
            f.matiere("bois_sombre")
            f.prisme(rond(r * 0.50), 0.02, 0.065, 0, trous=[rond(r * 0.44)], base=FACADE, sans=("bas",))
            for k in range(rayons):
                a = 2 * math.pi * (k + 0.5) / rayons
                c, d = math.cos(a), math.sin(a)
                f.poutre((c * r * 0.46, -0.04, d * r * 0.46), (c * r * 0.99, -0.04, d * r * 0.99), 0.035, 0.045, 0, dessus=(0, -1, 0))
            etoile(f, (0, -0.05, 0), r * 0.42, 8, 0.03)


def porte(f: Forge, s: Style, x=0.0, l=1.15, h=2.25, voussure=0.8, teinte=None, seuil=1, lampe=True, montant=0.16):
    """Une porte cintrée au ras du sol, avec son seuil, ses pentures et sa lanterne."""
    n = 10 if f.detail == 0 else 5
    v = voussure if f.detail < 2 else 0
    with f.repere((x, 0, 0)):
        f.matiere("bois_clair", teinte or melange(f, s.portes))
        bas = 0.14 * seuil
        contour = [(px, py + bas) for px, py in baie(l, h, v, n)]
        f.prisme(contour, 0.0, 0.05, base=FACADE, sans=("bas",))
        if f.detail >= 3:
            return
        f.matiere("calcaire_lisse", s.pierre)
        dehors = [(px, py + bas) for px, py in baie(l + 2 * montant, h + montant, v, n)]
        if f.detail < 2:
            f.prisme(dehors, 0, 0.16, 0.02, trous=[contour], base=FACADE, sans=("bas",))
        for k in range(seuil):
            f.boite((0, -0.16 - 0.30 * (seuil - 1 - k) / 1.0, 0.07 + 0.14 * k), (l + 0.7 - 0.12 * k, 0.62 + 0.30 * (seuil - 1 - k), 0.14), 0.02)
        if f.detail == 0:
            f.matiere("bois_sombre")
            for k in range(1, 5):
                px = -l / 2 + l * k / 5
                f.boite((px, -0.052, bas + h * 0.44), (0.012, 0.012, h * 0.86), 0)
            f.matiere("fer_noir")
            for zz in (0.22, 0.70):
                f.boite((-l * 0.10, -0.062, bas + h * zz), (l * 0.78, 0.02, 0.06), 0.004)
                f.tour([(0.05, 0), (0.05, 0.02), (0, 0.025)], 8, (l * 0.29, -0.052, bas + h * zz), base=FACADE)
            f.matiere("laiton")
            f.tour([(0.055, 0), (0.055, 0.015), (0.025, 0.03), (0.03, 0.06), (0.0, 0.075)], 10, (l * 0.36, -0.05, bas + 1.02), base=FACADE)
            f.matiere("calcaire_lisse", s.pierre)
            f.boite((0, -0.12, bas + h + montant * 0.55), (0.24, 0.26, 0.34), 0.03, haut=(1.25, 1.0))
        if lampe:
            potence(f, (l / 2 + montant + 0.28, 0, bas + h * 0.98), 0.42, 0.46)
        f.prise("Porte", (0, -0.6, 0))


# ------------------------------------------------------------------------------------------------ bois
def colombage(f: Forge, s: Style, l, z0, z1, travees=3, motif="cintre", section=0.17, saillie=0.05, libres=()):
    """Un pan de bois sur le mur : poteaux, sablières et écharpes cintrées. `libres` : travées sans écharpe (fenêtres)."""
    if f.detail >= 3:
        return
    f.matiere("bois_sombre", melange(f, s.bois))
    e = section * 0.9
    bi = 0.012
    for z in (z0 + section / 2, z1 - section / 2):
        f.boite((0, -saillie / 2, z), (l, e + saillie, section), bi, sans=("+y",))
    for k in range(travees + 1):
        x = -l / 2 + section / 2 + (l - section) * k / travees
        f.boite((x, -saillie / 2, (z0 + z1) / 2), (section, e + saillie * 0.8, z1 - z0 - 2 * section), bi, fil="z", sans=("+y", "+z", "-z"))
    if f.detail >= 2:
        return
    pas = (l - section) / travees
    for k in range(travees):
        if k in libres:
            continue
        xa, xb = -l / 2 + section + pas * k, -l / 2 + pas * (k + 1)
        za, zb = z0 + section, z1 - section
        y = -saillie * 0.55
        if motif == "cintre":
            sens = 1 if (k * 2 + 1) < travees else -1
            a, b = (xa, xb) if sens > 0 else (xb, xa)
            courbe(f, [(a, y, za + 0.05), (a + (b - a) * 0.55, y, za + (zb - za) * 0.22), (b, y, zb - 0.05)], e, section * 0.75, 9, haut=(0, 0, 1), bouts=False)
        elif motif == "croix":
            f.poutre((xa, y, za), (xb, y, zb), e, section * 0.7, 0, dessus=(0, 0, 1))
            f.poutre((xa, y * 0.9, zb), (xb, y * 0.9, za), e, section * 0.7, 0, dessus=(0, 0, 1))
        elif motif == "vague":
            t = np.linspace(0, 1, 9)
            zz = (za + zb) / 2 + (zb - za) * 0.30 * np.sin(t * 2 * math.pi)
            courbe(f, np.stack([xa + (xb - xa) * t, np.full(9, y), zz], 1), e, section * 0.7, 16, bouts=False)


def corbeau(f: Forge, s: Style, x, z, avance=0.5, h=0.6, l=0.16):
    """La console cintrée qui porte un étage ou un avant-toit. (x, z) : le dessus, contre le mur."""
    if f.detail >= 2:
        return
    f.matiere("bois_sombre", melange(f, s.bois))
    f.prisme([(0, 0), (avance, 0), (avance, -h * 0.16)] + [(q[0], q[1]) for q in bezier((avance * 0.86, -h * 0.22, 0), (avance * 0.45, -h * 0.28, 0), (avance * 0.24, -h * 0.62, 0), (0.0, -h, 0), 6 if f.detail == 0 else 3)],
             -l / 2, l / 2, 0.012, base=np.array([[0, 0, -1.0], [-1.0, 0, 0], [0, 1.0, 0]]), centre=(x, 0, z))


def garde_corps(f: Forge, s: Style, points, h=1.0, pas=1.5, matiere="bois_sombre", motif="barreaux", teinte=None):
    """Une rambarde le long d'une ligne brisée. Les poteaux finissent en bouton de laiton."""
    p = np.asarray(points, float)
    teinte = teinte or melange(f, s.bois)
    for a, b in zip(p[:-1], p[1:]):
        lo = np.linalg.norm(b - a)
        if lo < 1e-3:
            continue
        n = max(1, round(lo / pas))
        f.matiere(matiere, teinte)
        z = np.array([0, 0, 1.0])
        f.poutre(a + z * h, b + z * h, 0.13, 0.08, 0.015)
        if f.detail < 2:
            f.poutre(a + z * h * 0.14, b + z * h * 0.14, 0.07, 0.06, 0)
        if f.detail < 2:
            for k in range(n + 1):
                q = a + (b - a) * k / n
                f.boite(q + z * (h * 0.53), (0.12, 0.12, h * 1.06), 0.015, fil="z", base=_axe(b - a))
        if f.detail == 0:
            for k in range(n):
                q0, q1 = a + (b - a) * (k + 0.06) / n, a + (b - a) * (k + 0.94) / n
                if motif == "barreaux":
                    m = max(2, int(np.linalg.norm(q1 - q0) / 0.22))
                    for j in range(1, m):
                        q = q0 + (q1 - q0) * j / m
                        f.boite(q + z * h * 0.56, (0.035, 0.035, h * 0.80), 0, fil="z", base=_axe(b - a))
                elif motif == "arcs":
                    milieu = (q0 + q1) / 2
                    courbe(f, [q0 + z * h * 0.17, milieu + z * h * 0.90, q1 + z * h * 0.17], 0.05, 0.05, 10)
                    courbe(f, [q0 + z * h * 0.92, milieu + z * h * 0.30, q1 + z * h * 0.92], 0.05, 0.05, 10)
            f.matiere("laiton")
            for k in range(n + 1):
                q = a + (b - a) * k / n
                f.tour([(0.075, 0), (0.075, 0.02), (0.035, 0.05), (0.055, 0.09), (0.04, 0.13), (0, 0.145)], 8, q + z * h * 1.06)


def _axe(d):
    x = unitaire(np.array([d[0], d[1], 0.0]))
    return np.stack([x, np.array([-x[1], x[0], 0]), np.array([0, 0, 1.0])], 1)


def cote(f: Forge, s: Style, points, r0=0.45, r1=0.12, lisse=22, pied=1.6, anneaux=True):
    """Une côte du Titan : l'os qui sort du sol et porte la ville. Elle s'affine, s'aplatit et garde des anneaux de croissance."""
    p = np.asarray(points, float)
    n = max(4, int(lisse / (1 + f.detail)))
    q = lisser(p, n)
    t = np.linspace(0, 1, n)
    r = r0 + (r1 - r0) * t ** 0.8
    r = r * (1 + (pied - 1) * np.exp(-t * 14))
    if anneaux and f.detail == 0:
        r = r * (1 + 0.035 * np.sin(t * 70) + 0.02 * np.sin(t * 31 + 1))
    f.matiere("corne", s.os)
    f.tube(q, np.stack([r, r * 0.72], 1), 10 if f.detail == 0 else 7, bouts=True)
    return q


# ------------------------------------------------------------------------------------------------ toits
def profil_toit(nom="wagon", portee=8.0, fleche=2.4, debord=0.7, n=40):
    """Demi-profil d'un toit, du faîte à l'égout, en (écart, hauteur) au-dessus de la sablière. Rend une fonction v -> (y, z)."""
    w = portee / 2
    d = {
        # La voiture de caravane : presque plate au sommet, ronde sur les flancs, bord relevé.
        "wagon": [(0, fleche), (w * 0.45, fleche * 0.93), (w * 0.82, fleche * 0.60), (w + debord * 0.35, fleche * 0.10), (w + debord, -0.02)],
        # La coque : pente creuse qui se relève à l'égout, comme les toits d'Oréa.
        "coque": [(0, fleche), (w * 0.35, fleche * 0.60), (w * 0.75, fleche * 0.22), (w + debord * 0.4, -0.02), (w + debord, 0.06)],
        # La carapace : bombée, un ressaut à mi-pente.
        "carapace": [(0, fleche), (w * 0.40, fleche * 0.86), (w * 0.72, fleche * 0.56), (w * 0.95, fleche * 0.20), (w + debord, -0.10)],
        "cintre": [(w * math.sin(a), fleche * math.cos(a)) for a in np.linspace(0, math.pi / 2 * 0.96, 6)] + [(w + debord * 0.6, -0.06)],
    }[nom]
    c = lisser(np.array(d, float), n)
    v = np.linspace(0, 1, n)
    return lambda t: (np.interp(t, v, c[:, 0]), np.interp(t, v, c[:, 1]))


def pan(profil, l, cote, z=0.0, cambre=0.0, pince=0.0):
    """La surface d'un pan, faîte selon X : fonction (u, v) pour `couverture` et `nappe`. `cambre` : relevé des pignons."""
    def fonction(u, v):
        y, h = profil(v)
        x = (np.asarray(u, float) - 0.5) * l
        bout = np.abs(2 * np.asarray(u, float) - 1)
        return x * (1 + pince * (1 - np.asarray(v, float))), cote * y, z + h + cambre * bout ** 3.2
    return fonction


def toit(f: Forge, s: Style, l, profil, z=0.0, cambre=0.25, tuile=(0.42, 0.40), teintes=None, faitage="laiton", chevrons=0.7, epi=True, sousface=True):
    """Un toit à deux pans, faîte selon X, de longueur l débords compris : écailles, faîtière, planches de rive, chevrons."""
    teintes = teintes or s.toits
    v = np.linspace(0, 1, 30)
    y, h = profil(v)
    dev = float(np.sum(np.hypot(np.diff(y), np.diff(h))))
    for c in (-1, 1):
        f.matiere("tuile", teintes[0])
        f.couverture(pan(profil, l, c, z, cambre), max(4, round(l / tuile[0])), max(3, round(dev / tuile[1])), teintes=list(teintes))
        if sousface and f.detail < 3:
            f.matiere("bois_sombre", "#C9B4A4")
            g = pan(profil, l - 0.10, c, z - 0.07, cambre)
            f.nappe((lambda g: lambda a, b: g(a if c < 0 else 1 - a, b))(g), 10, 8)     # vue de dessous
    if f.detail >= 3:
        return
    bout = lambda x: z + cambre * abs(2 * x / l) ** 3.2
    # Faîtière bombée, avec un collier de laiton par mètre et demi.
    xs = np.linspace(-l / 2 - 0.06, l / 2 + 0.06, 13)
    ligne = np.stack([xs, np.zeros(13), [bout(x) + profil(0)[1] + 0.10 for x in xs]], 1)
    f.matiere("tuile", teintes[-1])
    f.tube(ligne, np.broadcast_to((0.17, 0.13), (13, 2)), 8 if f.detail == 0 else 5)
    if f.detail == 0:
        f.matiere(faitage)
        for x in np.arange(-l / 2 + 0.35, l / 2 - 0.2, 1.5):
            f.tube([(x - 0.05, 0, bout(x) + profil(0)[1] + 0.10), (x + 0.05, 0, bout(x) + profil(0)[1] + 0.10)], [(0.20, 0.16)] * 2, 10)
    # Planches de rive : elles suivent le profil et finissent en volute.
    m = 14 if f.detail == 0 else 6
    t = np.linspace(0, 1, m)
    py, pz = profil(t)
    for sx in (-1, 1):
        for c in (-1, 1):
            f.matiere("bois_sombre", s.bois[0])
            q = np.stack([np.full(m, sx * (l / 2 - 0.02)), c * py, z + cambre + pz - 0.03], 1)
            f.tube(q, [(0.05, 0.15)] * m, section=CARRE if f.detail else CHANFREIN, haut=(0, 0, 1), seuil=30)
        if epi and f.detail < 2:
            f.matiere("laiton")
            c0 = np.array([sx * (l / 2 + 0.02), 0, bout(l / 2) + profil(0)[1] + 0.10])
            f.tube([c0, c0 + (sx * 0.22, 0, 0.10), c0 + (sx * 0.34, 0, 0.42), c0 + (sx * 0.16, 0, 0.62), c0 + (sx * 0.04, 0, 0.48)], [0.10, 0.085, 0.06, 0.04, 0.02], 7, lisse=12)
    # Sablières et chevrons apparents sous l'égout.
    if f.detail < 2:
        ye, ze = profil(0.93)
        f.matiere("bois_sombre", s.bois[0])
        for c in (-1, 1):
            f.poutre((-l / 2 + 0.05, c * (ye - 0.12), z + ze - 0.16), (l / 2 - 0.05, c * (ye - 0.12), z + ze - 0.16), 0.10, 0.12, 0.01)
            if f.detail == 0 and chevrons:
                y0, z0 = profil(0.80)
                y1, z1 = profil(0.985)
                for x in np.arange(-l / 2 + 0.35, l / 2 - 0.2, chevrons):
                    f.poutre((x, c * y0, bout(x) + z0 - 0.16), (x, c * y1, bout(x) + z1 - 0.13), 0.09, 0.11, 0)


def pignon(f: Forge, profil, z=0.0, x=0.0, epaisseur=0.2, matiere="crepi", teinte=None, retrait=0.10, portee=None):
    """Le mur sous le toit, dans le plan x = constante, de la sablière au faîte. `portee` coupe les débords."""
    t = np.linspace(0, 1, 15 if f.detail == 0 else 8 if f.detail < 3 else 5)
    y, h = profil(t)
    w = portee / 2 if portee else y[-1]
    garde = y < w - 1e-3
    y, h = np.append(y[garde], w), np.append(h[garde] - retrait, max(0.0, np.interp(w, y, h) - retrait))
    poly = [(-a, b) for a, b in zip(y[::-1], h[::-1])] + [(a, b) for a, b in zip(y[1:], h[1:])] + [(w, 0), (-w, 0)]
    f.matiere(matiere, teinte)
    f.prisme(poly, -epaisseur / 2, epaisseur / 2, base=np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]]), centre=(x, 0, z))


def cheminee(f: Forge, s: Style, p, h=1.6, l=0.7):
    """Une souche de pierre coiffée d'un chapeau de cuivre."""
    with f.repere(p):
        f.matiere("calcaire_taille", s.socle)
        f.boite((0, 0, h / 2), (l, l * 0.8, h), 0.03, fil="x")
        if f.detail < 2:
            f.matiere("calcaire_lisse", s.pierre)
            f.boite((0, 0, h - 0.05), (l * 1.28, l * 1.08, 0.14), 0.03)
            f.matiere("cuivre_patine")
            for k in (-1, 1):
                f.tour([(0.10, 0), (0.10, 0.28), (0.17, 0.30), (0.02, 0.50)], 8, (k * l * 0.24, 0, h))


# ------------------------------------------------------------------------------------------------ ornements
def etoile(f: Forge, centre, r, branches=8, relief=0.05, base=None, matiere="laiton", creux=0.40, alterne=0.62):
    """L'étoile d'AELYRA, à huit pointes inégales, en relief. Elle regarde -Y par défaut."""
    if f.detail >= 3:
        return
    b = FACADE if base is None else np.asarray(base, float)
    c0 = np.asarray(centre, float)
    f.matiere(matiere)
    P, N, U = [], [], []
    for k in range(branches):
        a = math.pi / 2 + 2 * math.pi * k / branches
        q = r * (1.0 if k % 2 == 0 else alterne)
        rc = r * creux * 0.62
        tip = np.array([q * math.cos(a), q * math.sin(a), 0])
        cen = np.array([0, 0, relief])
        for s in (-1, 1):
            val = np.array([rc * math.cos(a + s * math.pi / branches), rc * math.sin(a + s * math.pi / branches), 0])
            tri = np.array([cen, tip, val]) if s > 0 else np.array([cen, val, tip])
            P.append(tri), N.append(np.tile(unitaire(np.cross(tri[1] - tri[0], tri[2] - tri[0])), (3, 1))), U.append(tri[:, :2])
    f.poser(np.array(P) @ b.T + c0, np.array(N) @ b.T, np.array(U))


def horloge(f: Forge, s: Style, centre, r=0.8, heure=10.15, saillie=0.14, dessin="cadran", aiguilles=True):
    """Un cadran cerclé de laiton. Les prises `Aiguille_*` donnent l'axe pour qu'Unreal fasse tourner les aiguilles."""
    n = {0: 32, 1: 18, 2: 10}.get(f.detail, 6)
    u0, v0, u1, v1 = case(dessin)
    a = np.arange(n) / n * 2 * math.pi
    c, d = np.cos(a), np.sin(a)
    with f.repere(centre):
        f.matiere("enseignes")
        f.polygone(np.stack([r * c, np.full(n, -saillie * 0.35), r * d], 1), np.stack([(u0 + u1) / 2 + (u1 - u0) / 2 * c, (v0 + v1) / 2 + (v1 - v0) / 2 * d], 1))
        if f.detail >= 3:
            return
        f.matiere("laiton")
        f.tour([(r * 1.16, 0), (r * 1.16, saillie * 0.55), (r * 1.10, saillie * 1.05), (r * 1.0, saillie), (r * 0.97, saillie * 0.30)], round(n * (1 + 0.75 * f.detail)), base=FACADE)
        if aiguilles and f.detail < 2:
            h, m = heure % 12, (heure % 1) * 60
            for angle, lo, la in ((h / 12, 0.55, 0.075), (m / 60, 0.84, 0.05)):
                t = math.pi / 2 - angle * 2 * math.pi
                ex, ey = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
                q = [ex * -0.16 * r + ey * la * r * 0.7, ex * -0.16 * r - ey * la * r * 0.7, ex * lo * 0.72 * r - ey * la * r, ex * lo * r, ex * lo * 0.72 * r + ey * la * r]
                f.matiere("fer_noir")
                f.prisme(q, saillie * 0.55, saillie * 0.75, 0, base=FACADE, sans=("bas",))
            f.matiere("laiton")
            f.tour([(0.07 * r, saillie * 0.4), (0.07 * r, saillie * 0.9), (0, saillie * 1.05)], 10, base=FACADE)
        f.prise("Aiguilles", (0, -saillie, 0))


def enseigne(f: Forge, s: Style, p, dessin, l=0.8, h=0.8, bras=1.0):
    """Une enseigne pendue à un bras de fer. `p` : le point du mur ; elle avance vers -Y et se lit des deux côtés de la rue."""
    p = np.asarray(p, float)
    f.matiere("fer_noir")
    if f.detail < 2:
        f.tube([p, p + (0, -bras, 0.06)], 0.025, 6)
        f.tube([p + (0, 0, -0.5), p + (0, -bras * 0.4, -0.12), p + (0, -bras * 0.75, 0.02)], [0.03, 0.022, 0.014], 6, lisse=8)
        for k in (-0.32, 0.32):
            f.tube([p + (0, -bras * 0.56 + k * l, 0.03), p + (0, -bras * 0.56 + k * l, -0.10)], 0.012, 4)
    c = p + (0, -bras * 0.56, -0.10 - h / 2)
    f.matiere("bois_sombre", s.bois[0])
    f.boite(c, (0.07, l, h), 0.012, fil="y")
    f.matiere("enseignes")
    for sx, b in ((1, np.array([[0, -1.0, 0], [1.0, 0, 0], [0, 0, 1.0]])), (-1, np.array([[0, 1.0, 0], [-1.0, 0, 0], [0, 0, 1.0]]))):
        f.carton(c + (sx * 0.037, 0, 0), l * 0.92, h * 0.92, case(dessin), base=b)


def banniere(f: Forge, s: Style, p, l=0.7, h=2.2, dessin="etoile", teinte=None, vent=0.10):
    """Une bannière à deux pointes, pendue par le haut en `p`, face à -Y."""
    p = np.asarray(p, float)
    t = teinte or s.toiles[0]
    if f.detail < 2:
        f.matiere("laiton")
        f.tube([p + (-l * 0.62, 0, 0), p + (l * 0.62, 0, 0)], 0.028, 6)

    def drap(u, v):
        bas = h * (0.82 + 0.18 * np.abs(2 * u - 1))
        return p[0] + (u - 0.5) * l, p[1] - 0.02 - vent * np.sin(v * 4.2 + u * 1.7) * v, p[2] - v * bas
    f.matiere("toile", t)
    f.nappe(lambda u, v: drap(u, 1 - v), 6, 10, recto_verso=True)
    if f.detail < 2:
        f.matiere("enseignes")
        f.carton(p + (0, -0.05 - vent * 0.9, -h * 0.40), l * 0.74, l * 0.74, case(dessin))


def auvent(f: Forge, s: Style, x, z, l=2.6, avance=1.3, chute=0.45, rayures=None, poteaux=False, teintes=None, dessous=0.0):
    """Une toile rayée tendue devant une porte ou un étal, bord festonné. (x, z) : son attache au mur."""
    a, b = teintes or s.toiles
    n = rayures or max(4, round(l / 0.34))
    from .forge import lineaire
    ca, cb = lineaire(a), lineaire(b)
    f.matiere("toile")
    if f.detail >= 2:
        f._teinte = (ca + cb) / 2
        f.nappe(lambda u, v: (x + (u - 0.5) * l, -avance * (1 - v), z - chute * (1 - v)), 1, 1, recto_verso=True)
        return
    for k in range(n):
        f._teinte = ca if k % 2 == 0 else cb
        u0, u1 = k / n, (k + 1) / n

        def bande(u, v, u0=u0, u1=u1):
            t = 1 - v
            return x + (u0 + (u1 - u0) * u - 0.5) * l, -avance * t, z - chute * t - 0.10 * np.sin(np.pi * t) - 0.02 * np.sin(np.pi * u) * t
        f.nappe(bande, 2, 4, recto_verso=True)
        if f.detail == 0:
            f.nappe(lambda u, v, u0=u0, u1=u1: (x + (u0 + (u1 - u0) * u - 0.5) * l, np.full_like(u, -avance - 0.005), z - chute - (1 - v) * (0.10 + 0.14 * np.sin(np.pi * u))), 5, 1, recto_verso=True)
    f.matiere("bois_sombre", s.bois[0])
    f.poutre((x - l / 2, -avance + 0.03, z - chute - 0.03), (x + l / 2, -avance + 0.03, z - chute - 0.03), 0.05, 0.05, 0)
    for sx in (-1, 1):
        if poteaux:
            f.boite((x + sx * (l / 2 - 0.05), -avance + 0.03, (z - chute + dessous) / 2), (0.09, 0.09, z - chute - dessous), 0.01, fil="z")
        else:
            f.poutre((x + sx * l * 0.46, 0, z - chute - 0.55), (x + sx * l * 0.46, -avance + 0.05, z - chute - 0.04), 0.045, 0.045, 0)


def touffe(f: Forge, dessin, p, l=0.6, h=0.6, cartes=3, teinte=None, tour=None):
    """Un bouquet de cartes croisées tirées de l'atlas du feuillage, pied en `p`."""
    f.matiere("feuillage", teinte)
    t0 = f.alea.uniform(0, 180) if tour is None else tour
    cartes = cartes if f.detail == 0 else 2 if f.detail == 1 else 1
    with f.repere(p):
        for k in range(cartes):
            with f.repere((0, 0, h / 2), t0 + 180 * k / cartes):
                f.carton((0, 0, 0), l, h, case(dessin), recto_verso=True)


def jardiniere(f: Forge, s: Style, p, l=1.0, fleurs=("fleur_blanche", "fleur_violette", "fougere")):
    """Un bac de bois fleuri, fixé sous un appui. `p` : le milieu de son bord haut."""
    p = np.asarray(p, float)
    f.matiere("bois_clair", "#C9A98C")
    f.boite(p - (0, 0, 0.12), (l, 0.26, 0.24), 0.015)
    if f.detail >= 2:
        return
    f.matiere("terre")
    f.boite(p - (0, 0, 0.03), (l - 0.06, 0.20, 0.05), 0, sans=("-z",))
    for x in np.arange(-l / 2 + 0.16, l / 2 - 0.05, 0.27 if f.detail == 0 else 0.5):
        touffe(f, melange(f, fleurs), p + (x, f.alea.uniform(-0.04, 0.04), -0.05), 0.42, f.alea.uniform(0.34, 0.5), 2)
    if f.detail == 0:
        for x in np.arange(-l / 2 + 0.2, l / 2, 0.45):
            f.matiere("feuillage")
            f.carton(p + (x, -0.15, -0.28), 0.40, 0.52, case("lierre"), recto_verso=True)


def pot(f: Forge, p, r=0.24, h=0.42, plante="fougere", teinte="#6E8FA3"):
    with f.repere(p):
        f.matiere("tuile", teinte)
        f.tour([(r * 0.62, 0), (r * 0.98, h * 0.45), (r * 0.80, h * 0.86), (r * 0.95, h), (r * 0.82, h), (r * 0.74, h * 0.9)], 14)
        f.matiere("terre")
        f.tour([(r * 0.78, h * 0.88), (0, h * 0.90)], 10)
        if plante:
            touffe(f, plante, (0, 0, h * 0.86), r * 3.4, r * 3.2, 3)


def moulure(f: Forge, points, h=0.18, avance=0.12, matiere="calcaire_lisse", teinte=None):
    """Un bandeau mouluré qui court le long d'une ligne brisée horizontale, dehors à droite du sens de marche."""
    f.matiere(matiere, teinte)
    if f.detail >= 2:
        sec = [(-0.2, -1), (1, -1), (1, 1), (-0.2, 1)]
    else:
        sec = [(-0.3, -1), (0.35, -1), (0.55, -0.55), (0.9, -0.2), (1.0, 0.25), (1.0, 0.65), (0.8, 1.0), (-0.3, 1.0)]
    f.tube(points, [(avance, h / 2)] * len(points), section=sec, seuil=40)


def escalier(f: Forge, s: Style, l, h, giron=0.34, marche=0.17, matiere="calcaire_lisse", limon=True):
    """Un escalier droit qui monte vers +Y, première marche en y = 0. Rend la longueur au sol."""
    n = max(1, round(h / marche))
    d = giron * n
    if f.detail >= 2:
        f.matiere(matiere, s.pierre)
        f.polygone([(-l / 2, 0, 0), (l / 2, 0, 0), (l / 2, d, h), (-l / 2, d, h)])
        return d
    f.matiere(matiere, s.pierre)
    for k in range(n):
        f.boite((0, (k + 0.5) * giron + 0.02, (k + 0.5) * h / n), (l, giron + 0.04, h / n), 0.018, fil="x", sans=("-z", "+y"))
    if limon:
        f.matiere("calcaire_taille", s.socle)
        for sx in (-1, 1):
            f.prisme([(0, 0), (0, h / n + 0.12), (d, h + 0.12), (d, 0)], -0.16, 0.16, 0.02, base=np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]]), centre=(sx * (l / 2 + 0.14), 0, 0))
    return d


def rail(f: Forge, points, ecart=1.1):
    """La voie des caravanes : deux filets de laiton pris dans le pavé."""
    p = np.asarray(points, float)
    f.matiere("laiton", "#D9B98A")
    for c in (-1, 1):
        d = np.gradient(p, axis=0)
        n = unitaire(np.stack([-d[:, 1], d[:, 0], np.zeros(len(p))], 1))
        f.tube(p + n * c * ecart / 2, [(0.045, 0.018)] * len(p), section=CARRE, seuil=20)
