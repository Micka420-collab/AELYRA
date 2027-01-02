# SPDX-License-Identifier: GPL-3.0-or-later
"""L'outillage des maisons d'Ostrelle, posé sur le kit : murs ombrés, toits bombés, baies, bois et traces de vie.

Une maison est une forge qui connaît son emprise et tient son budget de matières. Le kit peut demander du fer ou du cuivre :
la table de renvoi le peint sur une matière déjà présente, à la même couleur. Huit matières de près, quatre de loin.
Repères : la façade est à y = -profondeur / 2 ; `f.mur("rue")` ouvre le repère du kit (x à droite, z en haut, dehors vers -Y).
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
import math

import bpy  # noqa: F401 : c'est lui qui rend mathutils disponible, dont la forge a besoin pour percer un prisme
import numpy as np

from ..commun import kit
from ..commun.forge import TAU, Forge, arc, lineaire, lisser, unitaire
from ..commun.matieres import MATIERES

OST = kit.OSTRELLE
COULEUR = {n: lineaire(m["secours"]) for n, m in MATIERES.items()}
SOCLE = ("crepi", "bois_sombre", "calcaire_taille", "tuile", "laiton", "verre_chaud")      # les six matières de toute maison
RENVOI = {"calcaire_lisse": "calcaire_taille", "fer_noir": "laiton", "cuivre_patine": "tuile", "bois_clair": "crepi", "terre": "bois_sombre",
          "corde": "crepi", "toile": "crepi", "jade": "tuile", "ambre": "verre_chaud", "corne": "crepi", "verre_froid": "verre_chaud",
          "enseignes": "crepi", "feuillage": "crepi", "ecorce": "bois_sombre", "pave": "calcaire_taille", "dalle": "calcaire_taille"}
LOIN = {"calcaire_taille": "crepi", "laiton": "crepi", "tuile": "tuile_rang"}
PROFIL = np.array([[0, 0, -1.0], [-1.0, 0, 0], [0, 1.0, 0]])      # un profil (sortie, hauteur) tiré le long de la façade
VITRE = lineaire("#161D24")                       # une vitre éteinte, peinte sur la matière des carreaux éclairés
LUEURS = ("#FFFFFF", "#FFE9CC", "#FFD9A8", "#F2BE86", "#FFF4E2")
# Peintures : teintes données au crépi, qui sert de bois peint.
LIE, NUIT, SAUGE, OCRE, ROUILLE, CREME, CANARD, PRUNE, ARDOISE = "#85423A", "#42587A", "#758C78", "#C6944F", "#A85A42", "#F6E9D0", "#37646A", "#6E4E60", "#64768A"
LAITON = "#FFF4DE"


class Maison(Forge):
    """Une forge aux dimensions d'une maison. `garde` : matières permises en plus des six du socle."""

    def __init__(self, nom, detail, graine, style=OST, garde=(), l=9.0, p=7.75, h=6.2):
        super().__init__(nom, detail, graine)
        self.s, self.l, self.p, self.h = style, l, p, h
        self.permis = set(SOCLE) | set(garde)
        self.niveau, self.loin = detail, detail >= 2           # le vrai niveau de détail, même dans `sobre`

    @contextmanager
    def sobre(self):
        """Un cran de détail en moins, pour ce que personne ne voit de près : murs mitoyens, étages du jardin, dessus des toits."""
        self.detail = min(self.niveau + 1, 2) if self.niveau < 2 else self.niveau
        try:
            yield self
        finally:
            self.detail = self.niveau

    def prise(self, nom, p=(0, 0, 0)):
        """Une prise dont le nom est déjà pris reçoit un numéro : `Porte` donne sur la rue, `Porte_01` sur le jardin."""
        super().prise(nom if nom not in self.prises else f"{nom}_{1 + sum(k.startswith(nom + '_') for k in self.prises):02d}", p)

    def matiere(self, nom, teinte=None, ombre=None, mousse=None):
        vers = nom
        while vers not in self.permis and vers in RENVOI:
            vers = RENVOI[vers]
        if self.loin and vers not in ("crepi", "bois_sombre", "verre_chaud"):
            vers = LOIN.get(vers, RENVOI.get(vers, "crepi"))
        elif self.niveau == 1 and vers == "tuile":
            vers = "tuile_rang"
        if nom == "verre_froid" and vers == "verre_chaud":
            teinte = VITRE / COULEUR[vers]
        elif vers != nom and not (vers == "tuile_rang" and nom == "tuile") and not (nom == "bois_clair" and vers == "crepi" and teinte is not None):
            teinte = np.clip(COULEUR[nom] * (1.0 if teinte is None else lineaire(teinte)) / COULEUR[vers], 0, 1)    # le bois clair teinté est du bois peint
        return super().matiere(vers, teinte, 1.0 if ombre is None else ombre, 0.0 if mousse is None else mousse)

    def mur(self, cote="rue", d=None, z=0.0, x=0.0):
        """Le repère d'un mur : 'rue', 'droite', 'jardin' ou 'gauche', à la distance `d` du centre."""
        demi = self.p / 2 if cote in ("rue", "jardin") else self.l / 2
        d = demi if d is None else d
        tour = {"rue": 0, "droite": 90, "jardin": 180, "gauche": -90}[cote]
        a = math.radians(tour)
        dehors, droite = np.array([math.sin(a), -math.cos(a), 0]), np.array([math.cos(a), math.sin(a), 0])
        return self.repere(dehors * d + droite * x + (0, 0, z), tour)

    def finir(self, pied=0.36):
        """La dernière passe : le pied des murs se salit, les dessous s'assombrissent, le bas moussu verdit."""
        lueur = [bool(MATIERES[n].get("emission")) for n in self.noms]
        minerai = [n in ("calcaire_taille", "tuile", "tuile_rang", "corne") for n in self.noms]
        for p, n, _, c, m in self.lots:
            if lueur[m]:
                continue
            z = np.maximum(p[..., 2], 0)
            k = (1 - pied * np.exp(-z / 0.40)) * np.where(n[..., 2] < -0.55, 0.70, 1.0)
            c[..., :3] *= k[..., None]
            if minerai[m]:
                c[..., 3] = np.maximum(c[..., 3], 0.42 * np.exp(-z / 0.55))
        return self


NU = 0.006                                                      # retrait des murs derrière ce qu'on y pose : deux faces confondues scintillent
SOUS = (0.07, 0.02, 0.02, 0.02)                                 # retrait du haut des murs sous le toit : de près, le voligeage passe entre eux et les écailles


def style(**k) -> kit.Style:
    return replace(OST, **k)


# ------------------------------------------------------------------------------------------------ surfaces
def _plis(z1, x0, x1, jeu, maxi):
    """Le haut d'un mur au loin : le moins de plis possible pour suivre `z1` à `jeu` près, sans jamais percer le toit."""
    xs = np.linspace(x0, x1, 65)
    z, k = np.array([z1(x) for x in xs]), [0, 64]
    while True:
        trop = np.interp(xs, xs[k], z[k]) - z
        pire = int(np.abs(trop).argmax())
        if abs(trop[pire]) < jeu or len(k) > maxi:
            break
        k = sorted(k + [pire])
    return xs[k], z[k] - [max(0.0, trop[k[max(i - 1, 0)]:k[min(i + 1, len(k) - 1)] + 1].max()) for i in range(len(k))]


def panneau(f: Forge, x0, x1, z0, z1, y=0.0, haut=1.0, bas=1.0, coupe=0.55, n=8):
    """Un rectangle de mur face à -Y. `haut` et `bas` : ombre posée le long de ces bords (1 = aucune).
    `z1` peut être une fonction de x : le mur monte alors jusque sous le toit, en `n` tranches."""
    libre = callable(z1)
    m = max(1, n // (1 + f.detail)) if libre else 1
    if libre and f.detail:
        xs, tops = _plis(z1, x0, x1, (0.03, 0.04, 0.20)[f.detail - 1], m + 2)
        tops = np.maximum(tops, z0)
    else:
        xs = np.linspace(x0, x1, m + (m > 1 and m % 2) + 1)   # un nombre pair de tranches garde la pointe des pignons
        tops = np.array([z1(x) for x in xs]) if libre else np.full(len(xs), float(z1))
    plein = f.detail >= 2 or (haut == bas == 1.0)
    P, U, C = [], [], []
    for a, b, ta, tb in zip(xs[:-1], xs[1:], tops[:-1], tops[1:]):
        m = min(ta, tb)
        bord = z0 + min(coupe, 0.3 * (m - z0))
        niveaux = [(z0, z0), (ta, tb)] if plein else [(z0, z0), (bord, bord), (max(bord, ta - coupe * 1.1), max(bord, tb - coupe * 1.1)) if libre else (z1 - min(coupe, 0.3 * (z1 - z0)),) * 2, (ta, tb)]
        ks = [0.5 + 0.25 * (haut + bas)] * 2 if plein else [bas, 1.0, 1.0, haut]
        for (a0, b0), (a1, b1), k0, k1 in zip(niveaux[:-1], niveaux[1:], ks[:-1], ks[1:]):
            P.append([(a, y, a0), (b, y, b0), (b, y, b1), (a, y, a1)])
            U.append([(a, a0), (b, b0), (b, b1), (a, a1)])
            C.append(f._teinte * np.array([k0, k0, k1, k1])[:, None])
    P = np.array(P, float)
    f.poser(P, np.broadcast_to((0.0, -1.0, 0.0), P.shape), np.array(U, float), teinte=np.array(C))


def murs(f: Maison, x0, x1, y0, y1, z0, z1, matiere="crepi", teinte=None, haut=0.72, bas=1.0, cotes="rdjg", toit=None, n=8, sommets=None):
    """Les quatre murs d'un volume. `cotes` : r(ue), d(roite), j(ardin), g(auche). `toit` : les murs montent jusqu'à lui
    (sous un faîte tourné vers la rue, les deux murs de côté seulement : `Toit.pignon` fait les autres).
    `sommets` : {côté: z(x, y)}, pour un mur qui s'arrête sous un avant-toit."""
    f.matiere(matiere, teinte)
    x0, x1, y0, y1 = x0 + NU, x1 - NU, y0 + NU, y1 - NU         # le nu du mur, juste derrière les bois et les pierres
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for c, (p, tour, w) in {"r": ((cx, y0), 0, x1 - x0), "d": ((x1, cy), 90, y1 - y0), "j": ((cx, y1), 180, x1 - x0), "g": ((x0, cy), -90, y1 - y0)}.items():
        if c not in cotes:
            continue
        a = math.radians(tour)
        if toit is not None:
            toit.appui(c, p[1] if c in "rj" else p[0])
        sommet = z1 if toit is None or (toit.tour and c in "rj") else (lambda x, p=p, a=a: max(z1, toit.haut(p[0] + x * math.cos(a), p[1] + x * math.sin(a), f.detail) - SOUS[f.detail]))
        if sommets and c in sommets:
            sommet = lambda x, h=sommets[c], p=p, a=a: h(p[0] + x * math.cos(a), p[1] + x * math.sin(a))
        with f.repere((*p, 0), tour):
            panneau(f, -w / 2, w / 2, z0, sommet, haut=haut, bas=bas, n=max(n, round(w / 0.45)) if c == "r" and not f.detail else n)


def plafond(f: Forge, x0, x1, y0, y1, z, teinte="#B79C8A", solives=0.0):
    """Le dessous d'un encorbellement ou d'un porche : planches vues d'en bas, et solives selon Y."""
    if f.detail >= 2:
        return
    f.matiere("bois_sombre", teinte, ombre=0.8)
    f.polygone([(x0, y1, z + 0.012), (x1, y1, z + 0.012), (x1, y0, z + 0.012), (x0, y0, z + 0.012)])
    if solives and f.detail == 0:
        f.matiere("bois_sombre")
        n = max(2, round((x1 - x0) / solives))
        for k in range(n):
            f.boite((x0 + (k + 0.5) * (x1 - x0) / n, (y0 + y1) / 2, z - 0.06), (0.12, y1 - y0, 0.13), fil="y", sans=("+z", "+y"))


def dalle(f: Forge, x0, x1, y0, y1, z, ep=0.12, matiere="bois_sombre", teinte=None, biseau=0.015):
    """Un plancher ou une tablette : dessus à z."""
    f.matiere(matiere, teinte)
    f.boite(((x0 + x1) / 2, (y0 + y1) / 2, z - ep / 2), (x1 - x0, y1 - y0, ep), biseau, fil="x" if x1 - x0 > y1 - y0 else "y")


def ecailles(f: Forge, fonction, l, dev, teintes, tuile=(0.50, 0.50), loin=((10, 5), (6, 3), (3, 2)), leve=0.10, pointe=0.38, jeu=0.35, mousse=0.18):
    """Une couverture d'écailles sur une surface (u, v). `loin` : (selon le faîte, selon la pente) pour les niveaux 1, 2 et 3."""
    f.matiere("tuile", teintes[0], mousse=mousse)
    if f.detail == 0:
        f.couverture(fonction, max(3, round(l / tuile[0])), max(2, round(dev / tuile[1])), teintes=list(teintes), leve=leve, pointe=pointe, jeu=jeu)
        return sous_toiture(f, fonction, l, dev, teintes)
    else:
        nu, nv = loin[f.detail - 1]
        f.couverture(fonction, nu * (5 if f.detail == 1 else 12), nv * (2 if f.detail == 1 else 5), teintes=list(teintes), leve=leve)


def _faite(g):
    """Au loin, la forge soulève une couverture selon sa normale. Ici elle la trouve verticale au faîte (v = 0) : les deux versants
    s'y soulèvent ensemble, et aucune fente ne court le long de l'arête."""
    def fonction(u, v):
        x, y, z = g(u, v)
        return x, y, np.where((v > 0) & (v < 2e-3), g(u, np.zeros_like(v))[2], z)
    return fonction


def sous_toiture(f: Forge, fonction, l, dev, teintes):
    """Le voligeage sombre sous les écailles : sans lui, le jour passe entre deux tuiles. Rend ses points, (nu + 1, nv + 1, 3)."""
    p = lambda a, b: np.array([float(q) for q in np.broadcast_arrays(*fonction(np.float64(a), np.float64(b)))])
    endroit = np.cross(p(0.55, 0.5) - p(0.45, 0.5), p(0.5, 0.55) - p(0.5, 0.45))[2] > 0

    def fond(u, v):
        u = u - 0.55 * np.sin(TAU * u) / TAU                   # plus serré aux deux bouts, là où les toits s'arrondissent
        x, y, z = fonction(u if endroit else 1 - u, v)
        return x, y, z - 0.03
    f.matiere("tuile", np.mean([lineaire(t) for t in teintes], 0) * 0.40)
    nu, nv = max(2, round(l / 0.95)), max(4, round(dev / 0.70))
    f.nappe(fond, nu, nv)
    return np.stack(np.broadcast_arrays(*fond(*np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij"))), -1)


def _hauteur(grille, x, y):
    """La hauteur d'une nappe (ses points) au-dessus de (x, y), ou None à côté d'elle."""
    a, b, c, d = grille[:-1, :-1], grille[1:, :-1], grille[1:, 1:], grille[:-1, 1:]
    t = np.concatenate([np.stack([a, b, c], 2).reshape(-1, 3, 3), np.stack([a, c, d], 2).reshape(-1, 3, 3)])
    e1, e2, q = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0], np.array([x, y]) - t[:, 0, :2]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    ok = np.abs(det) > 1e-9
    det = np.where(ok, det, 1.0)
    u, v = (q[:, 0] * e2[:, 1] - q[:, 1] * e2[:, 0]) / det, (e1[:, 0] * q[:, 1] - e1[:, 1] * q[:, 0]) / det
    ok &= (u > -1e-6) & (v > -1e-6) & (u + v < 1 + 1e-6)
    return float((t[:, 0, 2] + u * e1[:, 2] + v * e2[:, 2])[ok].min()) if ok.any() else None


# ------------------------------------------------------------------------------------------------ toits
PROFILS = {
    "miche": [(0, 1.0), (0.30, 0.955), (0.58, 0.78), (0.80, 0.47), (0.93, 0.17), (1.0, 0.03)],       # la voiture de caravane
    "berceau": [(0, 1.0), (0.26, 0.955), (0.50, 0.82), (0.70, 0.60), (0.84, 0.34), (0.93, 0.13), (1.0, 0.06)],
    "cloche": [(0, 1.0), (0.10, 0.90), (0.26, 0.73), (0.48, 0.52), (0.70, 0.31), (0.86, 0.12), (1.0, 0.05)],
    "coque": [(0, 1.0), (0.30, 0.62), (0.62, 0.30), (0.84, 0.10), (1.0, 0.09)],
    "brise": [(0, 1.0), (0.40, 0.955), (0.50, 0.87), (0.68, 0.50), (0.86, 0.13), (1.0, 0.04)],
    "pignon": [(0, 1.0), (0.34, 0.68), (0.66, 0.36), (0.86, 0.13), (1.0, 0.05)],
}


class Toit:
    """Un toit d'écailles à deux versants courbes. `l` : le long du faîte, `p` : en travers, débords compris.

    `bout` : longueur sur laquelle le toit retombe à ses extrémités (0 = des pignons). `coins` : arrondi des angles en plan.
    `fuseau` : les bouts se resserrent en plan, comme une barque. `cambre` : relevé des bouts du faîte ; `retrousse` : relevé des quatre angles de l'égout. `tour` : 90 met le faîte face à la rue.
    `sourcils` : [(position, demi-largeur, hauteur, côté)], l'égout se soulève en arche au-dessus d'une baie.
    `jour` : (x0, x1, y), le versant de la rue s'arrête à `y` entre x0 et x1, pour laisser passer une tour (faîte selon X) ; `jour_dos` : l'autre versant.
    `vitrage` : (u0, u1, v0, v1), la part du versant de la rue laissée à un châssis de verre. `avant` : le débord d'un pignon, à doubler par-dessous."""

    def __init__(self, l, p, fleche, z, profil="miche", bout=0.0, coins=0.0, sourcils=(), x=0.0, y=0.0, cambre=0.0, retrousse=0.0, tour=0, jour=None, fuseau=0.0, vitrage=None, avant=0.62, jour_dos=None, loin=None):
        self.avant, self.dedans = avant, 1.0
        self.loin = loin or (((3, 3), (2, 2), (1, 2)) if l * p < 16 else ((12, 5), (8, 3), (4, 2)))      # les mailles des niveaux 1, 2 et 3
        self.l, self.p, self.fleche, self.z, self.bout, self.coins, self.sourcils = l, p, fleche, z, bout, coins, sourcils
        self.x, self.y, self.cambre, self.retrousse, self.tour = x, y, cambre, retrousse, tour
        w = p / 2
        c = lisser(np.array([(a * w, b * fleche) for a, b in (PROFILS[profil] if isinstance(profil, str) else profil)]), 40)
        self.v, self.cy, self.ch = np.linspace(0, 1, 40), c[:, 0], c[:, 1]
        # Le long du faîte : plat, puis la même retombée, avec des pas réguliers sur la surface.
        e = lisser(np.array([(l / 2 - bout, 1.0), (l / 2 - bout * 0.62, 0.93), (l / 2 - bout * 0.28, 0.66), (l / 2 - bout * 0.09, 0.30), (l / 2, 0.04)]), 24) if bout else np.array([(l / 2, 1.0)])
        self.ux, self.uh = np.concatenate([-e[::-1, 0], e[:, 0]]), np.concatenate([e[::-1, 1], e[:, 1]])
        s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(self.ux), np.diff(self.uh) * fleche * 0.75))])
        self.u, self.long = s / s[-1], float(s[-1])
        self.dev = float(np.sum(np.hypot(np.diff(self.cy), np.diff(self.ch))))
        self.jour, self.fuseau = jour, fuseau
        self.morceaux = {-1: [(0.0, 1.0, 0.0, 1.0)], 1: [(0.0, 1.0, 0.0, 1.0)]}      # les pièces (u0, u1, v0, v1) de chaque versant
        self.jours = {c: q for c, q in ((-1, jour), (1, jour_dos)) if q}
        for c, (x0, x1, yj) in self.jours.items():
            a, b = (float(np.interp(q - x, self.ux, self.u)) if abs(q - x) < l / 2 else float(q > x) for q in (x0, x1))
            self.morceaux[c] = [m for m in ((0.0, a, 0.0, 1.0), (a, b, 0.0, float(np.interp(c * (yj - y), self.cy, self.v))), (b, 1.0, 0.0, 1.0)) if m[1] - m[0] > 1e-3]
        self.vitrage = vitrage
        if vitrage:
            a, b, c, e = vitrage
            self.morceaux[-1] = [(0.0, a, 0.0, 1.0), (a, b, 0.0, c), (a, b, e, 1.0), (b, 1.0, 0.0, 1.0)]

    def appui(self, cote, d):
        """Un mur porte ce toit du côté `cote` ('r', 'd', 'j', 'g'), à la coordonnée `d` : le dessous de l'avant-toit rentrera jusque
        derrière lui. Sans quoi, de la rue, le regard passe au-dessus du mur et voit l'envers des tuiles."""
        e = abs(d - (self.y if cote in "rj" else self.x))
        if (cote in "rj") != bool(self.tour):                  # sous un égout
            v = float(np.interp(e, self.cy, self.v))
            self.dedans = min(self.dedans, v - 0.05) if v > 0.45 else self.dedans
        elif e > 0.25 * self.l:                                # sous un bout
            self.avant = max(self.avant, self.l / 2 - e + 0.10)

    def pieces(self, cote, detail):
        """Les pièces d'un versant à ce niveau. Au loin, un châssis de verre se pose sur un versant entier, et un jour s'arrête sur
        une rangée de mailles : les pièces voisines partagent leurs points, il ne reste pas de fente entre elles."""
        if detail >= 3 or (detail == 2 and self.vitrage and cote < 0):
            return ((0.0, 1.0, 0.0, 1.0),)
        if not detail or cote not in self.jours:
            return self.morceaux[cote]
        n = self.loin[detail - 1][1]
        return [(a, b, c, e if e == 1 else min(n - 1, math.ceil(e * n - 0.05)) / n) for a, b, c, e in self.morceaux[cote]]

    def joues(self, f, teinte=None, z=None, sol="bois_sombre", plan=None):
        """Ferme le jour laissé pour une tour : un petit sol (ou `plan`, son contour, s'il épouse la tour), et les murs qui
        remontent jusqu'au toit."""
        x0, x1, y1 = self.jour
        z = self.z if z is None else z
        yr = self.y - self.p / 2 + 0.12
        x1 = min(x1, self.x + self.l / 2 - 0.12)
        f.matiere(sol, "#E2CDBE")
        if plan:
            f.prisme(plan, z - 0.12, z)
        else:
            f.boite(((x0 + x1) / 2, (yr + y1) / 2, z - 0.06), (x1 - x0, y1 - yr, 0.12), fil="x")
        f.matiere("crepi", teinte)
        with f.repere(((x0 + x1) / 2, y1, 0)):
            panneau(f, -(x1 - x0) / 2, (x1 - x0) / 2, z, lambda x: max(z, self.haut((x0 + x1) / 2 + x, y1 + 0.02, f.detail)), n=6)
        for px, tour in ((x0, 90), (x1, -90)):
            if (tour == 90 and x0 > self.x - self.l / 2 + 0.2) or (tour == -90 and x1 < self.x + self.l / 2 - 0.2):
                sx = -0.02 if tour == 90 else 0.02
                with f.repere((px, (yr + y1) / 2, 0), tour):
                    panneau(f, -(y1 - yr) / 2, (y1 - yr) / 2, z, lambda q: max(z, self.haut(px + sx, (yr + y1) / 2 + (q if tour == 90 else -q), f.detail) - SOUS[f.detail]), n=6)

    def pan(self, cote, sur=0.0):
        """La surface d'un versant (-1 : la rue, ou la droite si le faîte est tourné ; 1 : l'autre), relevée de `sur`."""
        def fonction(u, v):
            u, v = np.asarray(u, float), np.asarray(v, float)
            x, e = np.interp(u, self.u, self.ux), np.interp(u, self.u, self.uh)
            y, h = np.interp(v, self.v, self.cy), np.interp(v, self.v, self.ch)
            a, b = 2 * x / self.l, 2 * y / self.p
            z = h * e + self.cambre * np.abs(a) ** 2.6 * (1 - 0.6 * v) + self.retrousse * np.abs(a) ** 5 * np.clip(v, 0, 1) ** 3
            for sx, demi, haut, c in self.sourcils:
                if c == cote:
                    t = np.clip(np.abs(x - sx) / demi, 0, 1)
                    z = z + haut * (0.5 + 0.5 * np.cos(math.pi * t)) * np.clip((v - 0.35) / 0.65, 0, 1) ** 1.6
            px, py = x * np.sqrt(1 - self.coins * b * b / 2), cote * y * np.sqrt(1 - self.coins * a * a / 2) * (1 - self.fuseau * np.abs(a) ** 3)
            return (self.x + px, self.y + py, self.z + z + sur) if not self.tour else (self.x - py, self.y + px, self.z + z + sur)
        return fonction

    def haut(self, x, y, detail=0):
        """La hauteur du toit au-dessus d'un point du plan, coins et sourcils compris. Au loin le toit n'a plus que quelques
        facettes, qui passent sous sa vraie courbe : `detail` donne la hauteur de ces facettes, pour que les murs s'arrêtent dessous."""
        px, py = (x - self.x, y - self.y) if not self.tour else (y - self.y, self.x - x)
        c, py = (-1 if py < 0 else 1), abs(py)
        qx, qy = px, py
        for _ in range(6):
            a, b = np.clip(2 * qx / self.l, -1, 1), np.clip(2 * qy / self.p, 0, 1)
            qx, qy = px / math.sqrt(1 - self.coins * b * b / 2), py / math.sqrt(1 - self.coins * a * a / 2) / (1 - self.fuseau * abs(a) ** 3)
        u, v = float(np.interp(qx, self.ux, self.u)), float(np.interp(qy, self.cy, self.v))
        if not detail:
            return float(self.pan(c)(u, v)[2])
        u0, u1, v0, v1 = next((m for m in self.pieces(c, detail) if m[0] <= u <= m[1] and m[2] <= v <= m[3]), (0.0, 1.0, 0.0, 1.0))
        (m, n), (m0, n0) = self.loin[detail - 1], ((2, 3) if detail == 1 else (1, 2))
        a, b = np.linspace(u0, u1, max(m0, round(m * (u1 - u0))) + 1), np.linspace(v0, v1, max(n0, round(n * (v1 - v0))) + 1)
        g = np.stack(np.broadcast_arrays(*self.pan(c)(*np.meshgrid(a, b, indexing="ij"))), -1) - (self.x, self.y, 0)
        long, large = (g[..., 0], np.abs(g[..., 1])) if not self.tour else (g[..., 1], np.abs(g[..., 0]))
        cols = [float(np.interp(px, long[:, j], np.arange(len(a)))) for j in range(len(b))]
        ligne = lambda t: [float(np.interp(k, np.arange(len(a)), t[:, j])) for j, k in enumerate(cols)]
        t = float(np.interp(py, ligne(large), np.arange(len(b))))
        j = min(int(t), len(b) - 2)
        t -= j
        s = (1 - t) * cols[j] + t * cols[j + 1]
        i = min(int(s), len(a) - 2)
        s -= i
        (z00, z01), (z10, z11) = g[i:i + 2, j:j + 2, 2]
        # Une facette gauche se plie sur l'une ou l'autre diagonale, selon le moteur : on retient la plus basse des deux, et un peu de jeu.
        d0 = z00 + s * (z10 - z00) + t * (z11 - z10) if s > t else z00 + t * (z01 - z00) + s * (z11 - z01)
        d1 = z00 + s * (z10 - z00) + t * (z01 - z00) if s + t < 1 else z11 + (1 - s) * (z01 - z11) + (1 - t) * (z10 - z11)
        return float(min(d0, d1)) - (0, 0, 0.02, 0.07)[detail]

    def ligne(self, cote, v=1.0, sur=0.0, n=20, u=(0.0, 1.0)):
        """Des points le long de l'égout (v = 1) ou du faîte (v = 0)."""
        t = np.linspace(*u, n)
        return np.stack(np.broadcast_arrays(*self.pan(cote, sur)(t, np.full(n, float(v)))), 1)

    def rive(self, cote, bout, sur=0.0, n=12, v=(0.0, 1.0)):
        """Des points le long d'un pignon (bout = 0 ou 1), du faîte à l'égout."""
        t = np.linspace(*v, n)
        return np.stack(np.broadcast_arrays(*self.pan(cote, sur)(np.full(n, float(bout)), t)), 1)

    def dessous(self, f, c, u0, u1, v0, v1, nu, nv):
        """Les planches d'un avant-toit, à 10 cm sous les tuiles. De près, là où le toit se courbe, leurs facettes passeraient
        au-dessus du voligeage : on abaisse ces points-là, jamais ceux de l'égout, qui touchent la planche de rive."""
        g = self.pan(c, -0.10)
        ou = lambda a, b: (u0 + (u1 - u0) * (a if c < 0 else 1 - a), v0 + (v1 - v0) * b)
        bas = np.zeros((nu + 1, nv + 1))
        if f.detail == 0:
            a, b = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij")
            p = np.stack(np.broadcast_arrays(*g(*ou(a, b))), -1)
            for i in range(nu):
                for j in range(nv):
                    q, bord = p[i:i + 2, j:j + 2].reshape(4, 3), v1 > 0.999 and j == nv - 1
                    m = [*q[[0, 2]], (q[0] + q[3]) / 2, (q[0] + q[1]) / 2, (q[2] + q[3]) / 2, (q[0] + q[2]) / 2] + ([] if bord else [*q[[1, 3]], (q[1] + q[3]) / 2])
                    s = 0.0
                    for x, y, z in m:
                        h = [k for k in (_hauteur(t, x, y) for t in self.fonds[c]) if k is not None]
                        s = max(s, z - (min(h) if h else self.haut(x, y) - 0.03) + 0.02)
                    s = min(0.16, s * (2 if bord else 1))
                    bas[i:i + 2, j:j + 1 if bord else j + 2] = np.maximum(bas[i:i + 2, j:j + 1 if bord else j + 2], s)

        def surface(a, b):
            x, y, z = g(*ou(np.asarray(a, float), np.asarray(b, float)))
            return x, y, z - (bas[np.rint(np.asarray(a) * nu).astype(int), np.rint(np.asarray(b) * nv).astype(int)] if f.detail == 0 else 0.0)
        f.nappe(surface, nu, nv)

    def couvrir(self, f, teintes, tuile=(0.50, 0.50), rive="bois_sombre", faitage=True, debord=0.72, colliers=1.3, epis=True, large=0.20, chevrons=0.0, dos=None):
        """Écailles, dessous d'avant-toit, planches de rive, faîtière à colliers, épis. `dos` : taille d'écaille du versant arrière.
        `epis` : aux deux bouts, à aucun, ou "avant" (un pignon dont le fond meurt dans un plus grand toit)."""
        self.fonds = {-1: [], 1: []}
        for c in (-1, 1):
            for a, b, v0, v1 in self.pieces(c, f.detail):
                g = self.pan(c) if f.detail < 2 else _faite(self.pan(c))
                k = [(max(1, round(m * (b - a))), max(1, round(n * (v1 - v0)))) for m, n in self.loin]
                self.fonds[c].append(ecailles(f, (lambda g, a, b, v0, v1: lambda u, v: g(a + (b - a) * np.asarray(u, float), v0 + (v1 - v0) * np.asarray(v, float)))(g, a, b, v0, v1), self.long * (b - a), self.dev * (v1 - v0), teintes, dos if dos and c > 0 else tuile, k))
        if f.detail >= 3:
            return self
        fin, section = f.detail == 0, kit.CARRE if f.detail else kit.CHANFREIN
        menu = self.l * self.p < 16                            # une lucarne : des rives plus simples, et à un cran, plus de dessous
        petit = f.detail == 1 and menu
        debord = min(debord, self.dedans)
        if petit and not self.bout:
            f.matiere("bois_sombre", "#CDB6A6", ombre=0.85)
            n, b = self.loin[0][1], min(0.4, max(0.085, self.avant / self.l))
            for c in (-1, 1):
                g = self.pan(c, -0.10)
                for u0, u1, v0, m in ((0.0, b, 0.0, n), (1 - b, 1.0, 0.0, n), (b, 1 - b, 1 - 1 / n, 1)):
                    f.nappe((lambda g, c, u0, u1, v0: lambda a, w: g(u0 + (u1 - u0) * (a if c < 0 else 1 - a), v0 + (1 - v0) * w))(g, c, u0, u1, v0), 1, m)
        elif f.detail < 2:
            f.matiere("bois_sombre", "#CDB6A6", ombre=0.85)
            for c in (-1, 1):                          # l'avant-toit vu d'en bas
                if self.bout:                          # les bouts arrondis, vus de dessous
                    ue = float(np.interp(-self.l / 2 + max(self.bout * 0.45, self.avant + 0.05), self.ux, self.u))
                    for i, (u0, u1) in enumerate(((0.0, ue), (1 - ue, 1.0))):
                        self.dessous(f, c, u0, u1, 0.0, min(debord, self.morceaux[c][-i][3]), *((4, 6) if fin else (3, 5)))
                for u0, u1, _, bas in self.morceaux[c]:
                    if bas == 1:
                        self.dessous(f, c, u0, u1, debord, 1.0, max(2, round(14 * (u1 - u0))), 4)
                if not self.bout:                      # et le débord des pignons
                    large_ = max(0.085, min(0.45, self.avant / self.l))
                    for i, (b0, b1) in enumerate(((0.0, large_), (1 - large_, 1.0))):
                        self.dessous(f, c, b0, b1, 0.0, min(debord, self.morceaux[c][-i][3]), 3 if fin and (self.cambre > 0.5 or self.fuseau) else 1, 8)
        if rive and f.detail < 2:
            f.matiere(rive)
            n = (22 if self.sourcils else 14) if fin else self.loin[0][0] + 1 if self.sourcils else 9
            for c in self.jours:                       # les joues du jour
                for u0, u1, _, bas in self.morceaux[c]:
                    for u in (u0, u1) if bas < 1 else ():
                        if 0.01 < u < 0.99:
                            q = np.stack(np.broadcast_arrays(*self.pan(c, -0.03)(np.full(5, u), np.linspace(bas, 1, 5))), 1)
                            f.tube(q, [(0.045, 0.085)] * len(q), section=kit.CARRE, seuil=30)
            if self.bout:
                for c in (-1, 1):
                    for u0, u1, _, bas in self.morceaux[c]:
                        if bas == 1:
                            q = self.ligne(c, sur=-0.02, n=max(3, round(n * (u1 - u0))), u=(u0, u1))
                            f.tube(q, [(0.055, 0.075)] * len(q), section=section, bouts=fin or bool(self.jours), seuil=30)
                    for b in (0, 1):                   # la planche du bout
                        q = self.rive(c, b, sur=-0.02, n=7 if fin else 3, v=(0.0, self.morceaux[c][-b][3]))
                        f.tube(q, [(0.055, 0.075)] * len(q), section=kit.CARRE, bouts=bool(self.jours), seuil=30)
            else:
                for c in self.jours:                   # la planche au bord du jour
                    for u0, u1, _, bas in self.morceaux[c]:
                        if bas < 1:
                            q = self.ligne(c, bas, -0.03, 4, (u0, u1))
                            f.tube(q, [(0.05, 0.08)] * len(q), section=kit.CARRE, seuil=30)
                droit = not self.cambre and not self.retrousse and not self.sourcils
                for c in (-1, 1):
                    for u0, u1, _, bas in self.morceaux[c]:
                        if bas == 1:
                            q = self.ligne(c, sur=-0.03, n=2 if droit else max(3, round(n * (u1 - u0))), u=(u0, u1))
                            f.tube(q, [(0.05, 0.07)] * len(q), section=kit.CARRE, bouts=fin or bool(self.jours), seuil=30)
                    for b in (0, 1):
                        m = self.morceaux[c][-b]
                        q = self.rive(c, b, sur=-large * 0.35 - 0.004 * (c > 0), n=(8 if menu else 12) if fin else 6, v=(0.0, m[3]))
                        q[:, 1 if self.tour else 0] += 0.004 * (c > 0) * (1 if b else -1)     # deux rives croisées au faîte, jamais confondues
                        f.tube(q, [(0.055, large)] * len(q), section=kit.CARRE, haut=(0, 0, 1), seuil=30)
        elif rive and not self.bout:
            f.matiere(rive)
            for c in (-1, 1):
                q = self.rive(c, 0, sur=0.02, n=5)
                r = q - (0, 0, large * 1.5)
                p = np.stack([q[:-1], r[:-1], r[1:], q[1:]], 1)
                g = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]).mean(0) @ ((0, -1.0, 0) if self.tour else (-1.0, 0, 0))
                for k in (p if g > 0 else p[:, ::-1]):
                    f.polygone(k)
        if chevrons and fin:
            f.matiere("bois_sombre", kit.melange(f, f.s.bois))
            n = max(2, round(self.l / chevrons))
            for c in (-1, 1):
                for k in range(n):
                    u, v = (k + 0.5) / n, np.linspace(max(debord, min(self.dedans, 0.8)), 0.985, 3)      # du mur à l'égout, sans percer la courbe
                    q = np.stack(np.broadcast_arrays(*self.pan(c)(np.full(3, u), v)), 1) - np.array([[0, 0, 0.19], [0, 0, 0.16], [0, 0, 0.13]])
                    f.tube(q, [(0.045, 0.055)] * 3, section=kit.CARRE, seuil=30)
        if faitage and f.detail < 2:
            e = self.bout * 0.55 / self.l
            q = self.ligne(1, 0.0, 0.06, (6 if menu else 11) if fin else 5, (e, 1 - e))
            f.matiere("tuile", teintes[-1])
            f.tube(q, [(0.17, 0.12)] * len(q), 7)
            d = unitaire(q[-1] - q[0])
            f.matiere("laiton", LAITON)
            if fin and colliers:
                n = max(2, round(self.l / colliers))
                for k in range(n + 1):
                    bord = 0.07 / np.linalg.norm(q[-1] - q[0])
                    c = q[0] + (q[-1] - q[0]) * (bord + (1 - 2 * bord) * k / n)
                    if epis is not True and self.tour and c[1] > self.y + (0.35 if epis else 0.20) * self.l:      # le bout noyé dans le grand toit
                        continue
                    c[2] = np.interp((c - q[0]) @ d, (q - q[0]) @ d, q[:, 2])
                    f.tube([c - d * 0.045, c + d * 0.045], [(0.195, 0.150)] * 2, 8)
            if epis and not self.bout:
                for s, c in ((-1, q[0]), (1, q[-1])):
                    if epis == "avant" and c[1] > self.y:      # celui du fond est sous les tuiles du grand toit
                        continue
                    v, z = d * s, np.array([0, 0, 1.0])
                    c = c - v * 0.28
                    f.tube([c - v * 0.1, c + v * 0.16 + z * 0.08, c + v * 0.24 + z * 0.36, c + v * 0.12 + z * 0.56, c + v * 0.02 + z * 0.44], [0.10, 0.085, 0.06, 0.04, 0.02], 6, lisse=9)
        return self

    def pignon(self, f, d, z0, teinte=None, cote="rue", matiere="crepi", portee=None, n=14, haut=0.62, y=0.0):
        """Le mur sous le toit, au bout d'un faîte tourné vers ce côté ; `d` : distance du mur au centre."""
        w = (portee or self.p) / 2
        s = {"rue": 1, "jardin": -1, "droite": 1, "gauche": -1}[cote]
        en = (lambda x: self.haut(self.x + s * x, -s * d, f.detail)) if cote in ("rue", "jardin") else (lambda x: self.haut(s * d, self.y + s * x, f.detail))
        self.appui({"rue": "r", "jardin": "j", "droite": "d", "gauche": "g"}[cote], d if cote in ("droite", "jardin") else -d)
        f.matiere(matiere, teinte)
        with f.mur(cote, d - NU, x=s * (self.x if cote in ("rue", "jardin") else self.y)):
            panneau(f, -w, w, z0, lambda x: max(z0 + 0.01, en(x) - SOUS[f.detail]), y, haut=haut, n=max(n, 12) if f.detail == 0 else n)


# ------------------------------------------------------------------------------------------------ baies
def _lueur(f: Forge, n0, chaud, z0, h):
    """Éclaire les vitres posées depuis le lot `n0` : la lampe est en bas, le haut du carreau reste plus sombre."""
    if chaud:
        t = lineaire(kit.melange(f, LUEURS)) * f.alea.uniform(0.72, 1.0)
        verre = f.noms.index("verre_chaud")
        for p, _, _, c, m in f.lots[n0:]:
            if m == verre:
                k = np.clip((p[..., 2] - z0) / max(h, 1e-6), 0, 1)
                c[..., :3] = np.clip(c[..., :3] * t * (1.0 - 0.42 * k)[..., None], 0, 1)


def vitre(f: Forge, x, z, l, h, y=0.0, chaud=True, voussure=0.0, n=6):
    """Un carreau nu, sans cadre."""
    n0 = len(f.lots)
    with f.repere((x, y, z)):
        f.matiere("verre_chaud" if chaud else "verre_froid")
        f.prisme(kit.baie(l, h, voussure if f.detail < 2 else 0, n), -0.004, 0.012, base=kit.FACADE, sans=("bas", "cotes"))
    _lueur(f, n0, chaud, f.point((x, y, z))[2], h)


def rideau(f: Forge, x, z, l, h, y=0.0, genre="mi", teinte="#FBF1DF", chaud=False):
    """Le linge de maison : 'mi' (demi-rideau sur tringle), 'deux' (pans noués sur les côtés), 'store' (toile à demi baissée).
    Devant une pièce éclairée, la toile laisse passer la lampe."""
    if f.detail:
        return
    if chaud:
        f.matiere("verre_chaud", ("#E9B27E", "#DDA183", "#E3BE92")[int(f.alea.integers(0, 3))], ombre=0.62)
    else:
        f.matiere("toile" if "toile" in getattr(f, "permis", ()) else "crepi", teinte, ombre=0.9)
    y -= 0.034                                                 # devant le verre, derrière le nez des petits bois
    if genre == "mi":
        f.polygone([(x - l / 2, y, z + 0.02), (x + l / 2, y, z + 0.02), (x + l / 2, y, z + h * 0.42), (x - l / 2, y, z + h * 0.42)])
    elif genre == "store":
        f.polygone([(x - l / 2, y, z + h * 0.66), (x + l / 2, y, z + h * 0.66), (x + l / 2, y, z + h * 0.92), (x - l / 2, y, z + h * 0.92)])
    else:
        for s in (-1, 1):
            a, b, c = x + s * l / 2, x + s * l * 0.10, x + s * l * 0.34
            q = [(a, y, z + h * 0.36), (c, y, z + h * 0.36), (b, y, z + h * 0.88), (a, y, z + h * 0.88)]
            f.polygone(q if s < 0 else q[::-1])
            q = [(a, y, z + 0.02), (x + s * l * 0.26, y, z + 0.02), (c, y, z + h * 0.36), (a, y, z + h * 0.36)]
            f.polygone(q if s < 0 else q[::-1])


def _sans_tranche(f: Forge, n0, z0, partout=False):
    """Retire les tranches de bois (ou de tout) posées exactement sur la pierre : deux faces confondues scintillent."""
    bois = f.noms.index("bois_sombre") if "bois_sombre" in f.noms else -1
    for i in range(n0, len(f.lots)):
        p, n, uv, c, m = f.lots[i]
        if partout or m == bois:
            garde = ~(np.abs(p[..., 2] - z0) < 1e-6).all(1)
            f.lots[i] = (p[garde], n[garde], uv[garde], c[garde], m)


def fenetre(f: Maison, x, z, l=0.9, h=1.3, chaud=None, loin=True, y=0.0, linge=None, **k):
    """La fenêtre du kit, avec une lumière qui varie. Au niveau 2, un cadre et un carreau ; au niveau 3, le carreau s'il compte."""
    chaud = f.alea.random() < 0.74 if chaud is None else chaud
    if f.detail >= 2:
        if f.detail == 2:
            f.matiere("bois_sombre")
            f.polygone([(x - l / 2 - 0.12, y - 0.05, z - 0.10), (x + l / 2 + 0.12, y - 0.05, z - 0.10), (x + l / 2 + 0.12, y - 0.05, z + h + 0.12), (x - l / 2 - 0.12, y - 0.05, z + h + 0.12)])
        if f.detail == 2 or (loin and chaud):
            vitre(f, x, z, l, h, y - 0.07, chaud)
        return
    n0 = len(f.lots)
    with f.repere((0, y, 0)):
        kit.fenetre(f, f.s, x, z, l, h, chaud=chaud, **k)
        _lueur(f, n0, chaud, f.point((x, 0, z))[2], h)
        _sans_tranche(f, n0, f.point((x, 0, z))[2])
        if linge:
            rideau(f, x, z, l, h, genre=linge, chaud=chaud)


def hublot(f: Maison, x, z, r=0.5, chaud=True, loin=True, y=0.0, leger=False, **k):
    """L'oculus du kit, avec sa lumière. `leger` : un cadre et une croix, pour les murs que l'on voit de loin."""
    if f.detail == 3 and not loin:
        return
    if f.detail >= 2:
        for q, c, e in ((r * 1.24, "bois_sombre", 0.04), (r, "verre_chaud" if chaud else "verre_froid", 0.07))[f.detail - 2:]:
            f.matiere(c)
            f.polygone([(x + q * math.cos(a), y - e, z + q * math.sin(a)) for a in np.arange(8) * TAU / 8 + TAU / 16])
        return
    n0 = len(f.lots)
    with f.repere((0, y - (0.03 if f.detail else 0), 0)):
        if leger and f.detail < 2:
            rond = lambda q: [(q * math.cos(a), q * math.sin(a)) for a in np.arange(12) / 12 * TAU]
            f.matiere("verre_chaud" if chaud else "verre_froid")
            f.prisme(rond(r), 0.004, 0.02, base=kit.FACADE, centre=(x, 0, z), sans=("bas", "cotes"))
            f.matiere("bois_sombre")
            f.prisme(rond(r * 1.22), -0.03 if f.detail else 0, 0.09, 0, trous=[rond(r)], base=kit.FACADE, centre=(x, 0, z), sans=("bas",))
            if f.detail == 0:
                for t in ((2 * r, 0.05, 0.045), (0.045, 0.05, 2 * r)):
                    f.boite((x, -0.03, z), t, sans=("+y",))
        else:
            kit.oculus(f, f.s, x, z, r, chaud=chaud, **k)
    _lueur(f, n0, chaud, f.point((x, y, z))[2] - r, 2 * r)


def rondi(l, h, r=0.18, n=3, x=0.0, z=0.0):
    """Un rectangle aux coins ronds, centré en x, posé sur z."""
    w = l / 2
    r = min(r, w, h / 2)
    return [(a + x, b + z) for a, b in arc(w - r, r, r, -90, 0, n) + arc(w - r, h - r, r, 0, 90, n) + arc(r - w, h - r, r, 90, 180, n) + arc(r - w, r, r, 180, 270, n)]


def glace(f: Maison, x, z, l=1.1, h=1.15, chaud=None, cadre="laiton", y=0.0, r=0.2, traverse=0.62, loin=True, linge=None):
    """La vitre de voiture : coins ronds, cadre de laiton, châssis qui descend et sa sangle de cuir."""
    chaud = f.alea.random() < 0.74 if chaud is None else chaud
    if f.detail >= 2:
        if f.detail == 2 or (loin and chaud):
            vitre(f, x, z, l, h, y - 0.03, chaud)
        return
    n = 4 if f.detail == 0 else 2
    n0 = len(f.lots)
    with f.repere((x, y, z)):
        f.matiere("verre_chaud" if chaud else "verre_froid")
        f.prisme(rondi(l, h, r, n), 0, 0.012, base=kit.FACADE, sans=("bas", "cotes"))
    _lueur(f, n0, chaud, f.point((x, y, z))[2], h)
    if linge:
        rideau(f, x, z, l - r * 0.4, h, y, linge, chaud=chaud)
    with f.repere((x, y, z)):
        f.matiere(cadre, LAITON if cadre == "laiton" else None)
        f.prisme(rondi(l + 0.16, h + 0.16, r + 0.08, n, z=-0.08), 0, 0.065, trous=[rondi(l, h, r, n)], base=kit.FACADE, sans=("bas",))
        if f.detail == 0:
            f.matiere("bois_sombre")
            f.boite((0, -0.030, h * traverse), (l, 0.035, 0.055), sans=("+y", "+x", "-x"))
            f.boite((0, -0.022, h * traverse / 2), (0.035, 0.03, h * traverse), sans=("+y", "+z", "-z"))
            f.matiere("bois_sombre", "#C98F62")
            f.boite((0.0, -0.045, h * traverse - 0.16), (0.055, 0.012, 0.24), sans=("+y",))


def porte(f: Maison, x=0.0, y=0.0, l=1.2, h=2.2, teinte=None, lampe=1, **k):
    """La porte du kit au nu d'un mur en retrait. `lampe` : 1 à droite, -1 à gauche, 0 aucune."""
    with f.repere((0, y, 0)):
        if f.detail < 2:                                       # le seuil, tenu dans l'emprise de la maison
            f.matiere("calcaire_lisse", f.s.pierre)
            f.boite((x, -0.13, 0.065), (l + 0.66, 0.54, 0.13), 0.02, sans=("-z", "+y"))
        n0, deja = len(f.lots), set(f.prises)
        with f.repere((0, 0, 0.14)):
            kit.porte(f, f.s, x, l, h, teinte=teinte, lampe=False, seuil=0, **k)
        _sans_tranche(f, n0, f.point((0, 0, 0.14))[2], partout=True)
        for nom in set(f.prises) - deja:                       # la prise de la porte, au niveau du pavé
            f.prises[nom] = f.point((x, -0.6, 0))
        if lampe and f.detail < 3:
            applique(f, (x + lampe * (l / 2 + 0.52), 0, 2.02))


def applique(f: Maison, p, h=0.44, sortie=0.24, nom="Lumiere", vers=(0, -1, 0)):
    """Une lanterne courte sur sa console : elle tient dans l'épaisseur d'un porche."""
    v, p = unitaire(vers), np.asarray(p, float)
    if f.detail >= 3:
        return
    if f.detail < 2:
        f.matiere("fer_noir")
        f.tube([p + (0, 0, 0.10), p + v * sortie * 0.5 + (0, 0, 0.34 * h + 0.16), p + v * sortie + (0, 0, 0.12)], [0.020, 0.016, 0.012], 5, lisse=7)
    kit.lanterne(f, p + v * sortie - (0, 0, h * 1.02), h, suspendue=True, pompon=False, nom=nom)


# ------------------------------------------------------------------------------------------------ bois
def arcade(f: Forge, x0, x1, z0, z1, ep=0.15, y=0.0, monte=None, teinte=None, plate=0.0, n=9, biseau=0.014, dos=False):
    """L'arc de bois cintré entre deux poteaux : une planche épaisse dont le bas dessine l'arche. `monte` : hauteur de clé."""
    if f.detail >= 2:
        return
    w, c = (x1 - x0) / 2, (x0 + x1) / 2
    monte = min(z1 - z0 - 0.10, w) if monte is None else monte
    n = n if f.detail == 0 else 5
    bas = [(c + (w - plate) * math.cos(a), z0 + monte * math.sin(a)) for a in np.linspace(0, math.pi, n)]
    f.matiere("bois_sombre", teinte or kit.melange(f, f.s.bois))
    f.prisme([(x0, z0), (x0, z1), (x1, z1), (x1, z0)] + bas[1:-1] if plate == 0 else [(x0, z0), (x0, z1), (x1, z1), (x1, z0)] + bas, 0, ep, biseau, base=kit.FACADE, centre=(0, y, 0), sans=() if dos else ("bas",), seuil=28)


def poteau(f: Maison, x, z0, z1, l=0.22, y=0.0, ep=None, teinte=None, collier=(), sans=("+z", "-z"), biseau=0.018, haut=(1, 1)):
    """Un poteau et ses colliers de laiton."""
    ep = ep or l
    f.matiere("bois_sombre", teinte or kit.melange(f, f.s.bois))
    f.boite((x, y, (z0 + z1) / 2), (l, ep, z1 - z0), biseau, fil="z", sans=sans if f.detail else sans, haut=haut)
    if f.detail == 0:
        f.matiere("laiton", LAITON)
        for z in collier:
            f.boite((x, y, z), (l + 0.035, ep + 0.035, 0.07), sans=())


def flanc(cote, a, b):
    """De y = a à y = b sur un mur de côté, dit dans le repère de ce mur : à gauche, le jardin est devant."""
    return (a, b) if cote == "droite" else (-b, -a)


def sabliere(f: Maison, x0, x1, z, h=0.24, ep=0.24, y=0.0, teinte=None, div=1, sans=("+y",)):
    """Une poutre horizontale sur la façade. z : son milieu."""
    if f.detail >= 3:
        return
    f.matiere("bois_sombre", teinte or kit.melange(f, f.s.bois))
    f.boite(((x0 + x1) / 2, y, z), (x1 - x0, ep, h), 0.018, fil="x", sans=sans, div=div if f.detail == 0 else 1)


def solives(f: Maison, x0, x1, z, sortie=0.4, pas=0.55, y=0.0, s=0.13, plein=True):
    """Les bouts de solives qui portent un étage, coupés en biseau."""
    if f.detail:
        return
    n = max(2, round((x1 - x0) / pas))
    f.matiere("bois_sombre", kit.melange(f, f.s.bois))
    for k in range(n + 1):
        f.boite((x0 + (x1 - x0) * k / n, y - sortie / 2, z), (s, sortie, s), fil="y", sans=("+y", "+z") if plein else ("+y",))


def rambarde(f: Maison, points, h=0.95, motif="barreaux", pas=1.3, teinte=None, boules=True, lisse_="bois_sombre"):
    """Un garde-corps léger. Motifs : 'barreaux', 'vague' (une onde de laiton court sous la main courante), 'croix', 'plein'."""
    p = np.asarray(points, float)
    z = np.array([0, 0, 1.0])
    teinte = teinte or kit.melange(f, f.s.bois)
    fermee = len(p) > 3 and np.allclose(p[0], p[-1])
    for i, (a, b) in enumerate(zip(p[:-1], p[1:])):
        lo = float(np.linalg.norm(b - a))
        if lo < 1e-3:
            continue
        n = max(1, round(lo / pas))
        if f.detail >= 2:
            f.matiere("bois_sombre", teinte)
            f.polygone([a, b, b + z * h, a + z * h])
            continue
        f.matiere(lisse_, teinte)
        f.poutre(a + z * h, b + z * h, 0.12, 0.07, 0.014)
        f.poutre(a + z * 0.12, b + z * 0.12, 0.06, 0.06, 0)
        base = kit._axe(b - a)
        for k in range(n + 1):
            if (k == 0 and i > 0) or (fermee and k == n and i == len(p) - 2):
                continue
            f.boite(a + (b - a) * k / n + z * (h + 0.05) / 2, (0.11, 0.11, h + 0.05), 0.014, fil="z", base=base, sans=("-z",))
        if f.detail:
            continue
        for k in range(n):
            q0, q1 = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
            u, m = unitaire(q1 - q0), np.linalg.norm(q1 - q0)
            if motif in ("barreaux", "vague"):
                f.matiere("bois_sombre", teinte)
                c = max(2, round(m / 0.21))
                for j in range(1, c):
                    f.boite(q0 + u * m * j / c + z * (0.12 + h) / 2, (0.034, 0.034, h - 0.16), fil="z", base=base, sans=("+z", "-z"))
            if motif == "vague":
                ondes = 1.5 if m > 0.8 else 0.5
                t = np.linspace(0.04, 0.96, 11 if m > 0.8 else 5)
                f.matiere("laiton", LAITON)
                f.tube([q0 + u * m * s + z * (h * 0.68 + 0.09 * math.sin(s * TAU * ondes)) for s in t], [(0.026, 0.034)] * len(t), section=kit.CARRE, bouts=False)
            if motif == "croix":
                f.matiere("bois_sombre", teinte)
                f.poutre(q0 + z * 0.16, q1 + z * (h - 0.06), 0.05, 0.06, 0)
                f.poutre(q0 + z * (h - 0.06), q1 + z * 0.16, 0.045, 0.06, 0)
            if motif == "plein":
                f.matiere("crepi", f.s.portes[0])
                f.boite((q0 + q1) / 2 + z * (0.12 + h) / 2, (m - 0.10, 0.05, h - 0.18), base=base, sans=("+z", "+x", "-x"))
        if boules:
            f.matiere("laiton", LAITON)
            for k in range(n + 1):
                if k == 0 and i > 0:
                    continue
                f.tour([(0.034, 0), (0.056, 0.06), (0.040, 0.115), (0, 0.13)], 5, a + (b - a) * k / n + z * h * 1.04, seuil=80)


def balcon(f: Maison, x, z, l=2.4, prof=0.5, y=0.0, h=0.92, motif="vague", consoles=3, fleurs=True, teinte=None):
    """Un balcon : plancher, consoles cintrées, garde-corps, jardinière accrochée. z : le dessus du plancher."""
    if f.detail >= 3:
        return
    f.matiere("bois_sombre", teinte or kit.melange(f, f.s.bois))
    f.boite((x, y - prof / 2, z - 0.07), (l, prof, 0.14), 0.02, fil="x", sans=("+y",))
    for k in range(consoles):
        with f.repere((0, y, 0)):
            kit.corbeau(f, f.s, x + (l - 0.3) * (k / max(1, consoles - 1) - 0.5), z - 0.14, prof * 0.92, 0.55, 0.14)
    e = prof - 0.06
    rambarde(f, [(x - l / 2 + 0.06, y - 0.02, z), (x - l / 2 + 0.06, y - e, z), (x + l / 2 - 0.06, y - e, z), (x + l / 2 - 0.06, y - 0.02, z)] if f.detail < 2 else [(x - l / 2, y - e, z), (x + l / 2, y - e, z)], h, motif, l / 2)
    if fleurs and f.detail < 2 and "feuillage" in f.permis:
        kit.jardiniere(f, f.s, (x + l * 0.20, y - e + 0.17, z + 0.36), l * 0.42)


# ------------------------------------------------------------------------------------------------ pierre
def socle(f: Maison, x0, x1, h=0.75, avance=0.10, y=0.0, teinte=None, libre=(), pierres=5):
    """Le soubassement de pierre bleue : talus chanfreiné, et quelques blocs qui dépassent. `libre` : intervalles laissés ouverts (portes)."""
    t = teinte or f.s.socle
    bornes, x = [], x0
    for a, b in sorted(libre):
        bornes.append((x, a))
        x = b
    bornes.append((x, x1))
    for a, b in bornes:
        if b - a < 0.05:
            continue
        f.matiere("calcaire_taille", t)
        if f.detail >= 2:
            panneau(f, a, b, 0, h, y - avance)
            continue
        q = [(0, 0), (avance + 0.05, 0), (avance + 0.05, 0.16), (avance, 0.20), (avance, h - 0.07), (avance - 0.05, h), (0, h)]
        f.prisme(q, a, b, 0, base=PROFIL, centre=(a + b, y, 0), seuil=20)
        if f.detail == 0:
            n = max(1, round(pierres * (b - a) / (x1 - x0)))
            for k in range(n):
                lo = f.alea.uniform(0.34, 0.62)
                px = f.alea.uniform(a + lo / 2, max(a + lo / 2 + 1e-3, b - lo / 2))
                hh = f.alea.uniform(0.20, 0.27)
                z = 0.21 + (h - 0.30 - hh) * f.alea.integers(0, 2) + hh / 2
                f.matiere("calcaire_taille", lineaire(t) * f.alea.uniform(0.80, 1.12))
                f.boite((px, y - avance - 0.005 * k, z), (lo, 0.07, hh), 0.02, sans=("+y",))


def chaine(f: Maison, x, z0, z1, sens=1, y=0.0, teinte=None, l=(0.62, 0.40), ep=0.07, pas=0.36):
    """Une chaîne d'angle : blocs longs et courts. `sens` : 1 si le mur part vers la droite de x."""
    if f.detail >= 2:
        return
    n = max(1, round((z1 - z0) / pas))
    if f.detail == 1:
        f.matiere("calcaire_taille", teinte or f.s.socle)
        f.boite((x + sens * l[1] / 2, y - ep / 2, (z0 + z1) / 2), (l[1], ep, z1 - z0), sans=("+y", "-z"))
        return
    for k in range(n):
        lo = l[k % 2] * f.alea.uniform(0.92, 1.06)
        f.matiere("calcaire_taille", lineaire(teinte or f.s.socle) * f.alea.uniform(0.86, 1.12))
        f.boite((x + sens * lo / 2, y - ep / 2, z0 + (z1 - z0) * (k + 0.5) / n), (lo, ep, (z1 - z0) / n - 0.018), 0.018, sans=("+y",))


def eclat(f: Maison, x, z, l=0.9, h=0.7, y=0.0):
    """L'enduit est tombé : on voit la pierre bleue dessous."""
    if f.detail:
        return
    for j in range(max(1, round(h / 0.20))):
        w = l * (1 - abs(2 * (j + 0.5) / max(1, round(h / 0.20)) - 1) * 0.55) * f.alea.uniform(0.8, 1.1)
        px = x - w / 2 + f.alea.uniform(-0.1, 0.1)
        while px < x + w / 2 - 0.08:
            lo = f.alea.uniform(0.20, 0.38)
            f.matiere("calcaire_taille", lineaire(f.s.socle) * f.alea.uniform(0.78, 1.1))
            f.boite((px + lo / 2, y - 0.012, z + 0.20 * (j + 0.5)), (lo - 0.02, 0.05, 0.18), sans=("+y",))
            px += lo


def horloge(f: Maison, centre, r=0.8, heure=10.15, saillie=0.14, dessin="cadran"):
    """L'horloge du kit ; de loin, quand l'atlas n'est plus là, un disque de nacre dans son cercle de laiton."""
    if f.detail < 2:
        kit.horloge(f, f.s, centre, r, heure, saillie, dessin)
        return
    x, y, z = centre
    for q, m, t, e in ((r * 1.14, "laiton", LAITON, 0.04), (r, "crepi", "#FFFFFF", 0.07))[f.detail - 2:]:
        f.matiere(m, t)
        f.polygone([(x + q * math.cos(a), y - e, z + q * math.sin(a)) for a in (np.arange(8) + 0.5) / 8 * TAU])


def fanal(f: Maison, p, h=0.62, nom="Lumiere"):
    """La lanterne du kit pendue dans le vide ; de très loin, il n'en reste que la lueur. `p` : le centre de sa base."""
    if f.detail >= 3:
        f.matiere("verre_chaud", "#FFE2BC")
        f.boite(np.asarray(p, float) + (0, 0, h * 0.4), (h * 0.5, h * 0.5, h * 0.7), sans=("-z",))
        return
    kit.lanterne(f, p, h, suspendue=True, pompon=f.detail == 0 and h > 0.7, nom=nom)


# ------------------------------------------------------------------------------------------------ objets
CUIR, PAILLE, ECRU, GARANCE, INDIGO, TERRE_CUITE = "#C98F62", "#D9BE8C", "#F6EDDD", "#A8483E", "#5A6A9C", "#C9805E"


def _pres(f: Forge, niveau=0):
    """Vrai si l'on est trop loin pour voir le détail."""
    return f.detail > niveau


def seau(f: Forge, p, r=0.16, h=0.27, teinte=None, plein=True):
    if _pres(f):
        return
    with f.repere(p, f.alea.uniform(0, 360)):
        f.matiere("bois_sombre", teinte or "#E0B48C")
        f.tour([(r * 0.78, 0), (r, h)], 8)
        f.matiere("fer_noir")
        f.tour([(r * 0.90, h * 0.30), (r * 0.94, h * 0.30), (r * 0.97, h * 0.42)], 8)
        f.tube([(-r, 0, h), (-r * 0.7, 0.03, h + 0.15), (r * 0.7, 0.03, h + 0.15), (r, 0, h)], 0.009, 3, bouts=False)
        f.matiere("verre_froid" if plein else "bois_sombre", None if plein else "#6A5040")
        f.tour([(r * 0.985, h * 0.985), (0, h * 0.985)], 8)


def panier(f: Forge, p, r=0.24, h=0.22, fruits="#D96A4A", anse=True):
    if _pres(f):
        return
    with f.repere(p, f.alea.uniform(0, 360)):
        f.matiere("crepi", PAILLE)
        f.tour([(0, 0), (r * 0.74, 0), (r * 1.02, h * 0.85), (r * 1.06, h), (r * 0.94, h)], 9)
        f.matiere("bois_sombre", "#C9A98C")
        f.tour([(r * 0.96, h * 0.985), (0, h * 1.0)], 9)
        if anse:
            f.tube([(-r, 0, h), (-r * 0.7, 0, h + 0.20), (r * 0.7, 0, h + 0.20), (r, 0, h)], 0.014, 3, lisse=7, bouts=False)
        if fruits:
            f.matiere("tuile", fruits)
            for _ in range(6):
                a, q = f.alea.uniform(0, TAU), r * f.alea.uniform(0, 0.62)
                f.tour([(0, 0), (0.06, 0.045), (0.05, 0.09), (0, 0.11)], 5, (q * math.cos(a), q * math.sin(a), h * 0.96 + f.alea.uniform(0, 0.03)))


def chaise(f: Forge, p, tour=0.0, teinte=None):
    if _pres(f):
        return
    with f.repere(p, tour):
        f.matiere("bois_sombre", teinte or "#F0CDB0")
        f.boite((0, 0, 0.45), (0.42, 0.40, 0.045), 0.012)
        for x in (-0.18, 0.18):
            f.boite((x, -0.16, 0.22), (0.04, 0.04, 0.44), fil="z", sans=("+z", "-z"))
            f.boite((x, 0.18, 0.46), (0.04, 0.04, 0.92), fil="z", sans=("-z",))
        f.boite((0, 0.18, 0.82), (0.40, 0.025, 0.12), 0)
        f.boite((0, 0.18, 0.62), (0.34, 0.02, 0.06), 0)


def banc(f: Forge, p, l=1.5, tour=0.0, dossier=True, teinte=None):
    if _pres(f, 1):
        return
    with f.repere(p, tour):
        f.matiere("bois_sombre", teinte or "#F0CDB0")
        for y in ((-0.11, 0.10) if f.detail == 0 else (0.0,)):
            f.boite((0, y, 0.45), (l, 0.18 if f.detail == 0 else 0.4, 0.05), 0.012, fil="x")
        for x in (-l / 2 + 0.14, l / 2 - 0.14):
            f.boite((x, 0, 0.215), (0.07, 0.38, 0.43), 0.01, haut=(1, 0.8), sans=("-z", "+z"))
        if dossier:
            f.boite((0, 0.23, 0.78), (l, 0.04, 0.16), 0.012, fil="x")
            for x in (-l / 2 + 0.14, l / 2 - 0.14):
                f.boite((x, 0.21, 0.62), (0.06, 0.05, 0.40), 0, fil="z", sans=("-z",))


def balai(f: Forge, p, penche=(0.10, 0.16), h=1.35):
    if _pres(f):
        return
    p = np.asarray(p, float)
    a, b = p + (0, -penche[1], 0.05), p + (penche[0], 0, h)
    f.matiere("bois_sombre", "#F0CDB0")
    f.tube([a + (b - a) * 0.2, b], 0.015, 4)
    f.matiere("crepi", PAILLE)
    f.tube([a, a + (b - a) * 0.12, a + (b - a) * 0.27], [(0.12, 0.05), (0.09, 0.045), (0.022, 0.022)], 6)


def cage(f: Forge, p, r=0.17, h=0.40, oiseau="#6E8FBF", chaine=0.25):
    """Une cage à oiseaux de laiton. `p` : le point où elle pend."""
    if _pres(f):
        return
    with f.repere(np.asarray(p, float) - (0, 0, h + chaine)):
        f.matiere("laiton", LAITON)
        f.tour([(0, -0.02), (r * 1.05, 0), (r * 1.05, 0.035), (0, 0.04)], 8)
        for k in range(8):
            a = TAU * k / 8
            c, s = math.cos(a), math.sin(a)
            f.tube([(c * r, s * r, 0.03), (c * r, s * r, h * 0.62), (c * r * 0.62, s * r * 0.62, h * 0.88), (0, 0, h)], 0.007, 3, bouts=False)
        f.tube([(0, 0, h), (0, 0, h + chaine)], 0.008, 3, bouts=False)
        f.tour([(r * 1.0, h * 0.36), (r * 1.03, h * 0.38), (r * 1.0, h * 0.40)], 8)
        f.tube([(-r, 0, 0.135), (r, 0, 0.135)], 0.007, 3, bouts=False)
        f.matiere("tuile", oiseau)
        f.tour([(0, 0.13), (0.035, 0.16), (0.040, 0.21), (0.022, 0.25), (0.026, 0.28), (0, 0.31)], 6)


def tonneau(f: Forge, p, r=0.30, h=0.80, couche=False, teinte=None):
    if _pres(f, 1):
        return
    base = np.array([[0, 0, 1.0], [0, 1.0, 0], [-1.0, 0, 0]]) if couche else None
    with f.repere(p, f.alea.uniform(0, 40), base=base):
        f.matiere("bois_sombre", teinte or "#F2CFAE")
        f.tour([(r * 0.80, 0), (r * 0.96, h * 0.25), (r, h * 0.5), (r * 0.96, h * 0.75), (r * 0.80, h), (r * 0.70, h), (r * 0.70, h - 0.04), (0, h - 0.04)] if f.detail == 0 else [(r * 0.8, 0), (r, h * 0.5), (r * 0.8, h), (0, h)], 10)
        if f.detail == 0:
            f.matiere("fer_noir")
            for z in (0.16, 0.82):
                f.tour([(r * 0.905, h * z - 0.03), (r * 0.945, h * z), (r * 0.915, h * z + 0.03)], 10)


def caisse(f: Forge, p, t=(0.6, 0.5, 0.45), tour=None, teinte=None, planches=True):
    if _pres(f, 1):
        return
    with f.repere(p, f.alea.uniform(-8, 8) if tour is None else tour):
        x, y, z = t
        f.matiere("bois_sombre", teinte or "#F6D2B0")
        f.boite((0, 0, z / 2), t, 0.012, sans=("-z",))
        if planches and f.detail == 0:
            f.matiere("bois_sombre", "#C9A98C")
            for sy in (-1, 1):
                for zz in (0.14, 0.86):
                    f.boite((0, sy * y / 2, z * zz), (x + 0.02, 0.03, 0.07), sans=("+y" if sy < 0 else "-y",))
                f.poutre((-x * 0.45, sy * (y / 2 + 0.006), z * 0.20), (x * 0.45, sy * (y / 2 + 0.006), z * 0.80), 0.02, 0.06, 0)


def malle(f: Forge, p, t=(0.72, 0.42, 0.40), tour=None, teinte=CUIR, matiere="bois_sombre", bombee=True, leger=False):
    """Une malle de voyage : couvercle bombé, sangles, coins de laiton."""
    if _pres(f, 1):
        return
    x, y, z = t
    with f.repere(p, f.alea.uniform(-10, 10) if tour is None else tour):
        f.matiere(matiere, teinte)
        if f.detail:
            f.boite((0, 0, z / 2), t, sans=("-z",))
            return
        q = [(-y / 2, 0), (y / 2, 0), (y / 2, z * 0.72)] + ([(y * 0.36, z * 0.92), (0, z), (-y * 0.36, z * 0.92)] if bombee else [(y / 2 - 0.02, z), (-y / 2 + 0.02, z)]) + [(-y / 2, z * 0.72)]
        cote = np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]])
        f.prisme(q, -x / 2, x / 2, 0 if leger else 0.012, base=cote, seuil=50)
        f.matiere("bois_sombre", "#A87C5C")
        g = [(a * 1.045, b * 1.03 if b > 0 else -0.006) for a, b in q]
        for k in (-0.28, 0.28):
            f.prisme(g, k * x - 0.03, k * x + 0.03, 0, base=cote, seuil=50)
        if leger:
            return
        f.matiere("laiton", LAITON)
        f.boite((0, -y / 2 - 0.008, z * 0.68), (0.09, 0.03, 0.10), sans=("+y",))
        for sx in (-1, 1):
            f.boite((sx * (x / 2 - 0.035), -y / 2 + 0.02, 0.04), (0.085, 0.06, 0.085), sans=("-z",))


def valise(f: Forge, p, t=(0.50, 0.17, 0.36), tour=None, teinte=CUIR):
    if _pres(f):
        return
    x, y, z = t
    with f.repere(p, f.alea.uniform(-15, 15) if tour is None else tour):
        f.matiere("bois_sombre", teinte)
        f.boite((0, 0, z / 2), t, 0.02, fil="x")
        f.matiere("laiton", LAITON)
        for k in (-0.3, 0.3):
            f.boite((k * x, 0, z / 2), (0.035, y + 0.014, z + 0.012), sans=("-z",))
        f.tube([(-0.08, 0, z), (-0.06, 0, z + 0.06), (0.06, 0, z + 0.06), (0.08, 0, z)], 0.010, 3, bouts=False)


def ballot(f: Forge, p, r=0.36, h=0.46, teinte=ECRU, tour=None):
    """Un baluchon ficelé."""
    if _pres(f, 1):
        return
    with f.repere(p, f.alea.uniform(0, 360) if tour is None else tour, (1.25, 0.9, 1.0)):
        f.matiere("toile", teinte)
        f.tour([(r * 0.72, 0), (r, h * 0.30), (r * 0.94, h * 0.62), (r * 0.45, h * 0.90), (r * 0.12, h * 0.98), (r * 0.26, h * 1.18), (0, h * 1.08)] if f.detail == 0 else [(r * 0.8, 0), (r, h * 0.5), (0, h)], 8, seuil=75)


def rouleau(f: Forge, a, b, r=0.13, teinte=GARANCE):
    """Un tapis roulé, de a à b."""
    if _pres(f, 1):
        return
    a, b = np.asarray(a, float), np.asarray(b, float)
    f.matiere("toile", teinte)
    f.tube([a, b], r, 8)
    if f.detail == 0:
        f.matiere("toile", ECRU)
        for k in (0.05, 0.95):
            q = a + (b - a) * k
            f.tube([q - (b - a) * 0.025, q + (b - a) * 0.025], r * 1.05, 8, bouts=False)


def linge(f: Forge, a, b, pieces="tcst", teintes=(ECRU, "#C9D3DE", "#E3B9A0", INDIGO, ECRU), fleche=0.14, vent=0.05, corde=True, bras=None):
    """Une corde à linge de a à b. `pieces` : t(orchon), c(hemise), s(erviette), d(rap). `bras` : l'ordonnée du mur d'où deux bras la portent."""
    if _pres(f, 1):
        return
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    lo = float(np.linalg.norm(d))
    u = d / lo
    n = unitaire(np.cross(u, (0, 0, 1.0)))
    au = lambda t: a + d * t - np.array([0, 0, fleche * 4 * t * (1 - t)])
    if corde and getattr(f, "niveau", f.detail) == 0:
        f.matiere("toile", "#B8A888")
        f.tube([au(t) for t in np.linspace(0, 1, 8)], 0.009, 3, bouts=False)
        if bras is not None:
            f.matiere("bois_sombre", "#C9A98C")
            for q in (a, b):
                m = np.array([q[0], bras, q[2]])
                f.tube([m, m + (q - m) * (1 + 0.05 / abs(q[1] - bras))], 0.017, 4)
                if abs(q[1] - bras) > 0.5:
                    f.tube([m - (0, 0, 0.45), m + (q - m) * 0.62], 0.014, 4, bouts=False)
    if f.detail:
        pieces = pieces[::2]
    for k, genre in enumerate(pieces):
        t = (k + 0.5) / len(pieces)
        c = au(t)
        f.matiere("toile", teintes[k % len(teintes)])
        n0 = len(f.lots)
        l, h = {"t": (0.34, 0.48), "c": (0.46, 0.62), "s": (0.44, 0.78), "d": (0.92, 0.98)}[genre]
        l = min(l, lo / len(pieces) * 0.92)
        ph = f.alea.uniform(0, 6)

        def tissu(p, q, l=l, h=h, c=c, ph=ph):
            return c + u * p * l + np.array([0, 0, -q * h]) + n * vent * q * math.sin(q * 2.6 + p * 3 + ph) * 2
        if genre == "c":                                # la chemise, pendue par les poignets du bas
            pts = [(-0.5, 0), (0.5, 0), (0.46, 0.55), (-0.46, 0.55), (0.52, 0.86), (-0.52, 0.86), (0.98, 0.66), (0.90, 0.44), (-0.98, 0.66), (-0.90, 0.44), (0.18, 0.92), (-0.18, 0.92)]
            q = [tissu(*x) for x in pts]
            for face in ((3, 2, 1, 0), (5, 4, 2, 3), (11, 10, 4, 5), (4, 6, 7, 2), (3, 9, 8, 5)):
                f.polygone([q[i] for i in face])
        else:
            m = 2 if f.detail == 0 else 1
            for j in range(m):
                f.polygone([tissu(-0.5, (j + 1) / m), tissu(0.5, (j + 1) / m), tissu(0.5, j / m), tissu(-0.5, j / m)])
        if not f.deux_faces:                                   # du crépi peint n'a qu'un côté
            for p, n_, uv, c_, mat in f.lots[n0:]:
                f.lots.append((p[:, ::-1] , -n_[:, ::-1], uv[:, ::-1], c_[:, ::-1], mat))


def plante(f: Forge, p, r=0.20, h=0.34, dessin="fougere", teinte="#8FA9BC", touffe=1.0, feuilles=None, cartes=3):
    """Un pot et sa plante."""
    if _pres(f, 1) or "feuillage" not in f.permis:
        return
    with f.repere(p):
        f.matiere("tuile" if f.detail == 0 else "crepi", teinte)
        f.tour([(r * 0.62, 0), (r * 0.98, h * 0.5), (r * 0.82, h * 0.88), (r * 0.98, h), (r * 0.80, h)] if f.detail == 0 else [(r * 0.7, 0), (r, h)], 8)
        f.matiere("bois_sombre", "#7A5C46")
        f.tour([(r * 0.82, h * 0.92), (0, h * 0.92)], 6)
        if dessin.startswith("erable") and f.detail == 0:
            q, tour = r * 1.8 * touffe, f.alea.uniform(0, 180)
            f.matiere("bois_sombre", "#C7AE9C")
            f.tube([(0, 0, h * 0.9), (0.12 * q, 0.04 * q, h * 0.9 + q * 0.55), (-0.05 * q, 0, h * 0.9 + q * 1.2)], [0.05 * q, 0.04 * q, 0.015 * q], 4, bouts=False)
            rameaux(f, (0, 0, h * 0.85 + q), q * 0.80, 10, (dessin,), math.radians(tour))
            return
        kit.touffe(f, dessin, (0, 0, h * 0.85), r * 3.6 * touffe, r * 3.6 * touffe, cartes, feuilles)


def rameaux(f: Forge, c, r, n, dessins, tour=0.0):
    """Une couronne de rameaux en spirale, chacun tourné vers le dehors : un petit arbre sans cartes croisées."""
    f.matiere("feuillage")
    for k in range(n):
        h = 1 - 1.6 * (k + 0.5) / n
        a, s = k * 2.39996 + tour, math.sqrt(max(0.0, 1 - h * h))
        lacet, pente, roulis = a + 0.6 * math.sin(k * 2.1 + tour), 0.75 * h + 0.25 * math.sin(k * 1.7), 0.6 * math.sin(k * 3.3)
        e = np.array([math.cos(lacet) * math.cos(pente), math.sin(lacet) * math.cos(pente), math.sin(pente)])
        u = np.array([-math.sin(lacet), math.cos(lacet), 0.0])
        v = np.cross(e, u)
        u, v = u * math.cos(roulis) + v * math.sin(roulis), v * math.cos(roulis) - u * math.sin(roulis)
        f._teinte = lineaire(("#FFFFFF", "#F2D9C6", "#FFE4C4", "#DDB49E")[k % 4]) * (0.66 + 0.34 * (0.5 + 0.5 * h))
        with f.repere(np.asarray(c, float) + np.array([s * math.cos(a), s * math.sin(a), h]) * r * (0.62 if k % 3 else 0.42), base=np.stack([u, -e, v], 1)):
            f.carton((0, 0, 0), r * 1.25, r * 1.25, kit.case(dessins[k % len(dessins)]), recto_verso=True)


def lierre(f: Forge, x, z0, z1, l=0.8, y=0.0, dessin="lierre", n=None, teinte=None):
    """Une coulée de lierre plaquée au mur, du haut (z1) vers le bas."""
    if _pres(f, 1) or "feuillage" not in f.permis:
        return
    n = n or max(2, round((z1 - z0) / (0.55 if f.detail == 0 else 1.1)))
    f.matiere("feuillage", teinte)
    for k in range(n):
        t = (k + 0.5) / n
        w = l * (1.0 - 0.45 * t) * f.alea.uniform(0.85, 1.2)
        f.carton((x + f.alea.uniform(-0.18, 0.18) * l, y - 0.05 - 0.03 * (k % 2), z1 - (z1 - z0) * t), w, (z1 - z0) / n * 1.45, kit.case(dessin if k % 3 else "liane_a"), recto_verso=False)


def guirlande(f: Forge, a, b, n=6, fleche=0.35, genre="lampions", teintes=(INDIGO, ECRU, GARANCE)):
    """Une corde de lampions, ou de fanions, entre a et b."""
    if _pres(f, 1 if genre == "lampions" else 0):
        return
    a, b = np.asarray(a, float), np.asarray(b, float)
    au = lambda t: a + (b - a) * t - np.array([0, 0, fleche * 4 * t * (1 - t)])
    f.matiere("bois_sombre", "#8A6A58")
    if f.detail == 0:
        f.tube([au(t) for t in np.linspace(0, 1, 9)], 0.010, 3, bouts=False)
    for k in range(n):
        q = au((k + 0.5) / n)
        if genre == "lampions":
            f.matiere("verre_chaud", ("#FFD9A8", "#FFFFFF", "#FFB98A")[k % 3])
            with f.repere(q):
                f.tour([(0, -0.25), (0.088, -0.18), (0.088, -0.10), (0, -0.03)] if f.detail == 0 else [(0, -0.26), (0.095, -0.14), (0, -0.02)], 6, seuil=80)
        else:
            u = unitaire(b - a)
            f.matiere("toile", teintes[k % len(teintes)])
            f.polygone([q - u * 0.11, q - (0, 0, 0.27), q + u * 0.11])


def roue(f: Forge, p, r=0.55, ep=0.10, rayons=8, base=None, teinte=None):
    """Une roue de caravane, face à -Y : bandage de fer, jante, rayons et moyeu de laiton."""
    if _pres(f, 1):
        return
    n = (16 if r > 0.5 else 11) if f.detail == 0 else 8
    b = kit.FACADE if base is None else np.asarray(base, float)
    rond = lambda q: [(q * math.cos(a), q * math.sin(a)) for a in np.arange(n) / n * TAU]
    with f.repere(p):
        f.matiere("fer_noir")
        f.prisme(rond(r), -ep / 2, ep / 2, 0, trous=[rond(r * 0.90)] if r <= 0.5 else [rond(r * 0.93)], base=b, sans=("bas",) if r <= 0.5 else ())
        f.matiere("bois_sombre", teinte or "#F0CDB0")
        if r > 0.5:
            f.prisme(rond(r * 0.95), -ep * 0.42, ep * 0.42, 0, trous=[rond(r * 0.80)], base=b)
        if f.detail:
            return
        for k in range(rayons):
            a = TAU * (k + 0.5) / rayons
            c, s = math.cos(a), math.sin(a)
            q0, q1 = b @ (c * r * 0.14, s * r * 0.14, 0), b @ (c * r * 0.92, s * r * 0.92, 0)
            f.boite((q0 + q1) / 2, (np.linalg.norm(q1 - q0), 0.05, 0.055), fil="x", base=np.stack([unitaire(q1 - q0), np.cross(b[:, 2], unitaire(q1 - q0)), b[:, 2]], 1), sans=("+x", "-x"))
        f.matiere("laiton", LAITON)
        f.tour([(r * 0.20, -ep * 0.2), (r * 0.20, ep * 0.55), (r * 0.12, ep * 0.95), (0, ep * 1.0)], 7, base=b)


def buches(f: Forge, x0, x1, z0, rangs=4, y=0.0, prof=0.42, r=0.085):
    """Un tas de bois : des bouts de bûches vus de face."""
    if _pres(f):
        return
    n = max(2, int((x1 - x0) / (2 * r)))
    for j in range(rangs):
        for k in range(n - (j & 1)):
            q, s = r * f.alea.uniform(0.84, 1.06), f.alea.uniform(0, 1.2)
            f.matiere("bois_sombre", lineaire("#FFE2C4") * f.alea.uniform(0.55, 1.0))
            cx, cz, av = x0 + r * (2 * k + 1 + (j & 1)), z0 + r * (1 + 1.72 * j), y - prof + f.alea.uniform(0, 0.07)
            rond = [(cx + q * math.cos(s + i * TAU / 5), cz + q * math.sin(s + i * TAU / 5)) for i in range(5)]
            f.polygone([(px, av, pz) for px, pz in rond])
            for (ax, az), (bx, bz) in zip(rond, rond[1:] + rond[:1]):
                if az + bz > 2 * cz - q or j == 0:
                    f.polygone([(bx, av, bz), (ax, av, az), (ax, y, az), (bx, y, bz)])


def echelle(f: Forge, a, b, l=0.42, barreaux=9, teinte=None):
    if _pres(f):
        return
    a, b = np.asarray(a, float), np.asarray(b, float)
    x = np.array([1.0, 0, 0]) if abs(b[0] - a[0]) < abs(b[1] - a[1]) + 0.2 else np.array([0, 1.0, 0])
    f.matiere("bois_sombre", teinte or "#F0CDB0")
    for s in (-1, 1):
        f.poutre(a + x * s * l / 2, b + x * s * l / 2, 0.045, 0.07, 0, dessus=(0.2, -1, 0.3))
    for k in range(barreaux):
        q = a + (b - a) * (k + 0.7) / barreaux
        f.tube([q - x * l / 2, q + x * l / 2], 0.018, 4, bouts=False)


def horaires(f: Forge, x, z, l=1.0, h=1.2, y=0.0, dessin="horaires", toitet=True):
    """Le tableau d'horaires : cadre de bois, petit toit de cuivre. (x, z) : le bas du cadre, au milieu."""
    if f.detail >= 2 or "enseignes" not in f.permis:
        return
    f.matiere("bois_sombre")
    f.boite((x, y - 0.045, z + h / 2), (l, 0.09, h), 0.014, sans=("+y",))
    f.matiere("enseignes")
    f.carton((x, y - 0.094, z + h / 2), l - 0.14, h - 0.14, kit.case(dessin))
    if toitet and f.detail == 0:
        f.matiere("cuivre_patine")
        f.nappe(lambda u, v: (x + (u - 0.5) * (l + 0.24), y - 0.26 * (1 - v), z + h + 0.03 + 0.12 * v ** 0.6), 1, 3, epaisseur=0.02)


def fumee(f: Forge, x, y, z0, z1, r=0.13, nom="Fumee"):
    """Un tuyau de poêle, son chapeau pointu et la prise de sa fumée."""
    if f.detail >= 3:
        return
    f.matiere("cuivre_patine", "#A98468")
    f.tour([(r, z0), (r, z1), (0, z1 + 0.02)], 8, (x, y, 0))
    if f.detail < 2:
        f.tour([(r * 1.02, z0 + (z1 - z0) * 0.42), (r * 1.22, z0 + (z1 - z0) * 0.45), (r * 1.02, z0 + (z1 - z0) * 0.48)], 8, (x, y, 0))
    f.tour([(r * 0.6, z1 - 0.01), (r * 2.0, z1 + 0.09), (r * 1.1, z1 + 0.24), (0, z1 + 0.36)], 8, (x, y, 0), seuil=20)
    f.prise(nom, (x, y, z1 + 0.12))


def souche(f: Maison, p, h=1.6, l=0.7, nom="Fumee", **k):
    """La cheminée du kit, avec sa prise de fumée."""
    if f.detail >= 3:
        f.matiere("calcaire_taille", f.s.socle)
        f.boite((p[0], p[1], p[2] + h / 2), (l, l * 0.8, h), sans=("-z",))
        return
    kit.cheminee(f, f.s, p, h, l, **k)
    f.prise(nom, (p[0], p[1], p[2] + h + 0.5))


def girouette(f: Forge, p, h=1.0):
    """Une girouette de laiton : une étoile, une flèche, une boule."""
    if f.detail >= 2:
        return
    p = np.asarray(p, float)
    f.matiere("laiton", LAITON)
    f.tube([p, p + (0, 0, h)], 0.022, 4)
    f.tour([(0.03, 0), (0.09, 0.07), (0.03, 0.15)], 6, p + (0, 0, h * 0.35))
    if f.detail == 0:
        f.boite(p + (0, 0, h * 0.72), (0.85, 0.02, 0.03))
        f.polygone([p + (0.40, 0, h * 0.72 - 0.09), p + (0.60, 0, h * 0.72), p + (0.40, 0, h * 0.72 + 0.09)]).polygone([p + (0.40, 0.001, h * 0.72 + 0.09), p + (0.60, 0.001, h * 0.72), p + (0.40, 0.001, h * 0.72 - 0.09)])
        kit.etoile(f, p + (-0.30, -0.012, h * 0.72), 0.16)
        kit.etoile(f, p + (-0.30, 0.012, h * 0.72), 0.16, base=np.array([[-1.0, 0, 0], [0, 0, 1.0], [0, 1.0, 0]]))
    f.prise("Girouette", p + (0, 0, h * 0.72))


# ------------------------------------------------------------------------------------------------ pièces d'Ostrelle
def boucle(l, p, r, n=4):
    """Le plan d'une voiture : rectangle aux coins ronds, centré sur l'origine."""
    return [(x, y - p / 2) for x, y in rondi(l, p, r, n)]


def encadrement(f: Maison, x, z, l, h, voussure=0.6, ep=0.10, large=0.17, y=0.0, cle=True, appui=True, teinte=None):
    """Un encadrement de pierre autour d'une baie, sa clé et son appui."""
    if f.detail >= 2:
        return
    n = 9 if f.detail == 0 else 5
    with f.repere((x, y, z)):
        f.matiere("calcaire_lisse", teinte or f.s.pierre)
        f.prisme(kit.baie(l + 2 * large, h + large, voussure, n), 0, ep, 0.016, trous=[kit.baie(l, h, voussure, n)], base=kit.FACADE, sans=("bas",))
        if cle and f.detail == 0:
            f.boite((0, -ep * 0.62, h + large * 0.45), (0.19, ep * 1.3, large + 0.13), 0.02, haut=(1.28, 1.0), sans=("+y",))
        if appui:
            f.boite((0, -ep * 0.75, -0.049), (l + 2 * large + 0.12, ep * 1.5 + 0.05, 0.11), 0.02, sans=("+y",))


def lanterneau(f: Maison, x, y, z, l=6.0, p=1.5, h=0.55, n=9, corps=LIE, cuivre="#E9E2D6", events=3):
    """Le lanterneau d'une voiture : une rangée de petits carreaux éclairés tout le long du faîte. z : le faîte du toit."""
    r = min(0.45, p * 0.32)
    with f.repere((x, y, z)):
        if f.detail >= 2:
            f.matiere("crepi", corps)
            murs(f, -l / 2, l / 2, -p / 2, p / 2, -0.5, h, teinte=corps, haut=1.0)
            f.matiere("verre_chaud", "#FFE2BC")
            for tour in (0, 180):
                with f.repere((0, 0, 0), tour):
                    f.polygone([(-l * 0.44, -p / 2 - 0.03, 0.08), (l * 0.44, -p / 2 - 0.03, 0.08), (l * 0.44, -p / 2 - 0.03, h - 0.08), (-l * 0.44, -p / 2 - 0.03, h - 0.08)])
            f.matiere("cuivre_patine", cuivre)
            w, t = l / 2 + 0.25, p / 2 + 0.28
            for s in (0, 180):
                with f.repere((0, 0, 0), s):
                    f.polygone([(-w, -t, h - 0.02), (w, -t, h - 0.02), (w, 0, h + 0.36), (-w, 0, h + 0.36)])
            return
        f.matiere("crepi", corps)
        f.prisme(boucle(l, p, r, 4), -0.55, h, sans=("haut", "bas"))
        pas = (l - 2 * r) / n
        for tour in (0, 180):
            with f.repere((0, 0, 0), tour):
                for k in range(n):
                    cx = -l / 2 + r + pas * (k + 0.5)
                    n0 = len(f.lots)
                    f.matiere("verre_chaud")
                    f.polygone([(cx - pas * 0.40, -p / 2 - 0.012, 0.10), (cx + pas * 0.40, -p / 2 - 0.012, 0.10), (cx + pas * 0.40, -p / 2 - 0.012, h - 0.09), (cx - pas * 0.40, -p / 2 - 0.012, h - 0.09)])
                    _lueur(f, n0, True, f.point((0, 0, 0.1))[2], h)
                f.matiere("bois_sombre")
                f.boite((0, -p / 2 - 0.02, 0.05), (l - 2 * r + 0.1, 0.09, 0.09), sans=("+y",))
                f.boite((0, -p / 2 - 0.02, h - 0.05), (l - 2 * r + 0.1, 0.09, 0.09), sans=("+y", "+z"))
                if f.detail == 0:
                    for k in range(n + 1):
                        f.boite((-l / 2 + r + pas * k, -p / 2 - 0.02, h / 2), (0.075, 0.07, h - 0.16), sans=("+y", "+z", "-z"))
        chapeau = Toit(l + 0.62, p + 0.62, 0.34, h, [(0, 1.0), (0.4, 0.90), (0.75, 0.55), (0.94, 0.12), (1.0, 0.02)], bout=0.55, coins=0.5)
        f.matiere("cuivre_patine", cuivre)
        for c in (-1, 1):
            g = chapeau.pan(c)
            f.nappe((lambda g, c: lambda a, b: g(a if c > 0 else 1 - a, b))(g, c), 16, 4)
            g = chapeau.pan(c, -0.05)
            f.nappe((lambda g, c: lambda a, b: g(a if c < 0 else 1 - a, b))(g, c), 8, 3)
            for b in (0, 1):                                   # la tranche des deux bouts
                q, r_ = (chapeau.rive(c, b, e, 4 if f.detail == 0 else 3) for e in (0.0, -0.05))
                for k in range(len(q) - 1):
                    face = [r_[k], r_[k + 1], q[k + 1], q[k]]
                    f.polygone(face if c * (2 * b - 1) > 0 else face[::-1])
        t = np.linspace(0, 1, 15 if f.detail == 0 else 7)
        tour = np.vstack([np.stack(chapeau.pan(-1, -0.02)(t, np.ones_like(t)), 1), np.stack(chapeau.pan(1, -0.02)(t[::-1], np.ones_like(t)), 1)[1:]])
        f.matiere("laiton", LAITON)
        f.tube(tour, [(0.03, 0.045)] * len(tour), section=kit.CARRE, bouts=False, seuil=30)
        for k in range(events):
            q = (0.0 if events == 1 else (k / (events - 1) - 0.5) * l * 0.72, 0, h + 0.30)
            f.matiere("laiton", LAITON)
            f.tour([(0.09, 0), (0.09, 0.14), (0.20, 0.17), (0.12, 0.27), (0, 0.31)], 8, q, seuil=40)


def tampon(f: Maison, p, sens=1, r=0.17):
    """Un tampon de voiture, tourné vers +X (sens = 1) ou -X."""
    if _pres(f, 1):
        return
    b = np.array([[0, 0, 1.0], [0, 1.0, 0], [-1.0, 0, 0]]) if sens > 0 else np.array([[0, 0, -1.0], [0, 1.0, 0], [1.0, 0, 0]])
    f.matiere("fer_noir")
    f.tour([(r * 0.55, 0), (r * 0.55, 0.10), (r * 0.36, 0.11), (r * 0.36, 0.17), (r, 0.19), (r * 0.96, 0.235), (0, 0.255)] if f.detail == 0 else [(r * 0.5, 0), (r, 0.2), (0, 0.25)], 10, p, base=b)


def cale(f: Maison, p, sens=1, teinte=GARANCE):
    """La cale peinte en rouge qu'on n'a jamais osé retirer."""
    if _pres(f):
        return
    f.matiere("crepi", teinte)
    f.prisme([(0, 0), (0.34 * sens, 0), (0.04 * sens, 0.20)], -0.09, 0.09, 0, base=np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]]), centre=p)


# ------------------------------------------------------------------------------------------------ gros œuvre
def solide(f: Maison, x0, x1, y0, y1, z, retrait=0.45, porte=1.9, haut=None, avance=0.0, cote=0.0, x=0.0):
    """Les collisions d'une maison : on glisse le long de la façade sans accrocher les poteaux, seule la porte s'ouvre en niche.
    `z` : le dessous de l'encorbellement ; `haut` : le sommet des murs ; `avance`, `cote` : débords de l'étage."""
    a, b = x - porte / 2, x + porte / 2
    cy, py = (y0 + y1) / 2, y1 - y0
    f.volume(((x0 + a) / 2, cy, z / 2), (a - x0, py, z))
    f.volume(((b + x1) / 2, cy, z / 2), (x1 - b, py, z))
    f.volume((x, cy + retrait / 2, z / 2), (porte, py - retrait, z))
    f.volume((x, y0 + retrait - 0.24, 0.07), (porte - 0.1, 0.48, 0.14))
    if haut:
        f.volume(((x0 + x1) / 2, cy - avance / 2, (z + haut) / 2), (x1 - x0 + 2 * cote, py + avance, haut - z))


def coiffe(f: Maison, toit):
    """La collision d'un toit : l'enveloppe de quelques points de sa surface."""
    u, v = np.meshgrid(np.linspace(0, 1, 6), np.linspace(0, 1, 4), indexing="ij")
    q = np.concatenate([np.stack(np.broadcast_arrays(*toit.pan(c)(u, v)), -1).reshape(-1, 3) for c in (-1, 1)])
    f.volume_convexe(q)


def porche(f: Maison, xs, z=2.66, y=-0.32, l=0.24, monte=0.62, libres=(), arcs=True, collier=(1.95,), de=0.42, poutre=0.26, teinte=None, volee=0.0):
    """Une rangée de poteaux sur dés de pierre, leurs arcs cintrés et la poutre qui porte l'étage. y : devant le mur du repère."""
    if f.detail >= 3:
        return
    t = teinte or kit.melange(f, f.s.bois)
    for x in xs:
        poteau(f, x, de if f.detail < 2 else 0, z, l, y, teinte=t, collier=collier)
        if f.detail < 2:
            f.matiere("calcaire_taille", f.s.socle)
            f.boite((x, y, de / 2), (l + 0.16, l + 0.12, de), 0.03, haut=(0.86, 0.90), sans=("-z",))
    if arcs:
        for k, (a, b) in enumerate(zip(xs[:-1], xs[1:])):
            if k not in libres:
                arcade(f, a + l / 2 - 0.02, b - l / 2 + 0.02, z - monte, z + 0.02, 0.14, y + 0.07, monte=monte - 0.12, teinte=t)
    sabliere(f, xs[0] - l / 2 - volee, xs[-1] + l / 2 + volee, z + poutre / 2, poutre, l + 0.04, y, teinte=t, sans=())


def velum(f: Maison, x0, x1, y0, y1, za, zb, creux=0.22, n=8, teintes=None, poteaux=(), base=0.0):
    """Une toile rayée tendue à plat entre quatre points : za côté rue (y0), zb côté jardin (y1)."""
    ta, tb = (lineaire(c) for c in (teintes or f.s.toiles))
    if f.detail >= 2:
        f.matiere("toile", (ta + tb) / 2)
        f.polygone([(x0, y0, za), (x1, y0, za), (x1, y1, zb), (x0, y1, zb)])
        return
    n = n if f.detail == 0 else 4
    for k in range(n):
        f.matiere("toile", ta if k % 2 == 0 else tb)
        a, b = k / n, (k + 1) / n

        def bande(u, v, a=a, b=b):
            t = a + (b - a) * u
            return x0 + (x1 - x0) * t, y0 + (y1 - y0) * v, za + (zb - za) * v - creux * 4 * v * (1 - v) * (0.35 + 0.65 * 4 * t * (1 - t)) - creux * 0.5 * 4 * t * (1 - t)
        f.nappe(bande, 1, 5, recto_verso=True)
    for x, y in poteaux:
        zt = za if abs(y - y0) < abs(y - y1) else zb
        poteau(f, x, base, zt + 0.06, 0.10, y, collier=(zt - 0.02,))


def oriel(f: Maison, x, z0, z1, l=2.2, prof=0.45, y=0.0, corps=None, chaud=True, console=True, petits=(4, 3), appui=0.75):
    """Une avancée vitrée à pans coupés, sur ses consoles, coiffée d'un petit toit de cuivre."""
    if f.detail >= 3:
        vitre(f, x, z0 + appui, l * 0.8, z1 - z0 - appui - 0.25, y - 0.05, chaud)
        return
    c = prof * 0.95
    plan = [(-l / 2, 0), (-l / 2 + c, -prof), (l / 2 - c, -prof), (l / 2, 0)]
    corps = corps or f.s.enduits[0]
    pans = list(zip(plan[:-1], plan[1:]))
    with f.repere((x, y, 0)):
        for i, (a, b) in enumerate(pans):
            a, b = np.array(a), np.array(b)
            w = float(np.linalg.norm(b - a))
            with f.repere((*(a + b) / 2, 0), math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))):
                f.matiere("crepi", corps)
                panneau(f, -w / 2, w / 2, z0, z0 + appui, haut=1.0, bas=0.8)
                n0 = len(f.lots)
                f.matiere("verre_chaud" if chaud else "verre_froid")
                panneau(f, -w / 2, w / 2, z0 + appui, z1 - 0.16)
                _lueur(f, n0, chaud, f.point((0, 0, z0 + appui))[2], z1 - z0 - appui)
                if f.detail >= 2:
                    continue
                f.matiere("bois_sombre", f.s.bois[0])
                for zz, h in ((z0 + 0.06, 0.14), (z0 + appui, 0.12), (z1 - 0.12, 0.20)):
                    f.boite((0, -0.02, zz), (w + 0.06, 0.10, h), 0.012, sans=("+y",))
                for s in (-1, 1):
                    f.boite((s * (w / 2 - 0.03), -0.02, (z0 + z1) / 2), (0.10, 0.09, z1 - z0 - 0.1), sans=("+y", "+z", "-z"))
                if f.detail == 0:
                    m = petits[0] if i == 1 else max(1, round(petits[0] * w / l * 1.1))
                    zz0, zz1 = z0 + appui, z1 - 0.2
                    for k in range(1, m):
                        f.boite((-w / 2 + w * k / m, -0.012, (zz0 + zz1) / 2), (0.032, 0.03, zz1 - zz0), sans=("+y", "+z", "-z"))
                    for k in range(1, petits[1]):
                        f.boite((0, -0.012, zz0 + (zz1 - zz0) * k / petits[1]), (w, 0.03, 0.032), sans=("+y", "+x", "-x"))
        if f.detail < 2:
            plafond_ = [(px, py, z0) for px, py in plan]
            f.matiere("bois_sombre", "#B79C8A", ombre=0.8)
            f.polygone(plafond_[::-1])
        g = [(-l / 2 - 0.10, 0.0), (-l / 2 + c - 0.05, -prof - 0.10), (l / 2 - c + 0.05, -prof - 0.10), (l / 2 + 0.10, 0.0)]
        if f.detail < 2:
            f.polygone([(px, py, z1 - 0.03) for px, py in g[::-1]])
        f.matiere("cuivre_patine", "#E9E2D6")
        for a, b in zip(g[:-1], g[1:]):
            q = [(*a, z1 - 0.03), (*b, z1 - 0.03), (b[0] * 0.55, 0.0, z1 + 0.42), (a[0] * 0.55, 0.0, z1 + 0.42)]
            f.polygone(q if a[0] * 0.55 != b[0] * 0.55 else q[:3])
        if console and f.detail < 2:
            for s in (-1, 1):
                kit.corbeau(f, f.s, s * (l / 2 - c - 0.04), z0, prof * 0.9, 0.60, 0.15)


def aisselier(f: Maison, x, z, avance=0.44, h=1.15, l=0.17, teinte=None, pied=True):
    """La grande console cintrée qui porte un encorbellement, posée sur un corbeau de pierre. (x, z) : son angle, contre le mur."""
    if f.detail >= 2:
        return
    t = teinte or kit.melange(f, f.s.bois)
    f.matiere("bois_sombre", t)
    n = 7 if f.detail == 0 else 3
    creux = [(0.10 + (avance - 0.10) * (1 - math.sin(a)), -0.13 - (h - 0.13) * (1 - math.cos(a))) for a in np.linspace(0, math.pi / 2, n)]
    f.prisme([(0, 0), (avance, 0), (avance, -0.13)] + creux[1:-1] + [(0.10, -h), (0, -h)], -l / 2, l / 2, 0.014, base=PROFIL, centre=(x, 0, z), seuil=25)
    if pied and f.detail == 0:
        f.matiere("calcaire_taille", f.s.socle)
        f.boite((x, -0.09, z - h - 0.09), (l + 0.12, 0.20, 0.20), 0.03, sans=("+y",))
        f.matiere("laiton", LAITON)
        f.boite((x, -avance * 0.5, z - 0.10), (l + 0.03, avance * 0.55, 0.05))


def appentis(f: Maison, x0, x1, prof=0.55, z=2.35, chute=0.42, y=0.0, teintes=None, garni=True):
    """L'appentis du jardin : quelques rangs d'écailles, deux poteaux, le bois de l'hiver dessous."""
    if f.detail >= 3:
        return
    teintes = teintes or f.s.toits
    g = lambda u, v: (x0 + (x1 - x0) * np.asarray(u, float), y - 0.02 - (prof - 0.02) * np.asarray(v, float), z - chute * np.asarray(v, float) ** 0.8)
    ecailles(f, g, x1 - x0, math.hypot(prof, chute), teintes, (0.45, 0.36), ((2, 2), (1, 1), (1, 1)), leve=0.07)
    if f.detail >= 2:
        return
    f.matiere("bois_sombre", "#CDB6A6", ombre=0.8)
    f.polygone([(x0, y, z - 0.05), (x1, y, z - 0.05), (x1, y - prof, z - chute - 0.05), (x0, y - prof, z - chute - 0.05)])
    f.matiere("bois_sombre")
    f.boite(((x0 + x1) / 2, y - prof + 0.015, z - chute - 0.005), (x1 - x0, 0.03, 0.12), sans=("+y",))
    for s, x in ((-1, x0), (1, x1)):
        q = [(x, y, z - 0.07), (x, y - prof, z - chute - 0.07), (x, y - prof, z - chute + 0.05), (x, y, z + 0.05)]
        f.polygone(q[::-1] if s > 0 else q).polygone([(a - s * 0.004, b, c) for a, b, c in (q if s > 0 else q[::-1])])
    for x in (x0 + 0.08, x1 - 0.08):
        poteau(f, x, 0, z - chute, 0.10, y - prof + 0.09, biseau=0)
    sabliere(f, x0, x1, z - chute - 0.06, 0.10, 0.09, y - prof + 0.08, sans=())
    if garni:
        buches(f, x0 + 0.15, x0 + (x1 - x0) * 0.72, 0.0, 4, y, prof - 0.16, 0.105)
        seau(f, (x1 - 0.32, y - prof * 0.5, 0))


def arriere(f: Maison, y, porte_=-1.9, fenetres=(0.5, 2.9), abri=(1.2, 4.0), teinte=SAUGE, prof=0.55, pierre=0.7, sous=None):
    """Le côté jardin du rez-de-chaussée : porte de service, fenêtres, appentis. Sobre, mais fini.

    `sous` = (demi-largeur, y, z) : le dessous de l'étage, quand il déborde sur le jardin jusqu'à y."""
    if f.detail >= 3:
        return
    if sous:
        plafond(f, -sous[0], sous[0], y - 0.02, sous[1], sous[2])
    with f.mur("jardin", y):
        socle(f, -f.l / 2 + 0.1, f.l / 2 - 0.1, pierre, 0.06, libre=[(porte_ - 0.58, porte_ + 0.58)], pierres=2)
        with f.sobre():
            porte(f, porte_, 0, 0.95, 2.02, teinte, lampe=0, montant=0.10, voussure=0.25)
        for x in fenetres:
            fenetre(f, x, 1.15, 0.85, 1.05, voussure=0.25, petits=(2, 2), linge=("mi", None)[int(f.alea.integers(0, 2))])
        if abri:
            appentis(f, abri[0], abri[1], prof)


def pans(f: Maison, xs, z0, z1, motifs="", section=0.18, saillie=0.07, y=0.0, teinte=None, sablieres=(True, True), allege=0.85):
    """Un pan de bois posé sur mesure : un poteau à chaque `xs`, et un motif par travée.

    '.' rien ; 'd' et 'g' : écharpe cintrée qui monte vers la droite ou la gauche ; 'o' : deux écharpes en ogive ;
    'x' : croix ; 'v' : onde ; 'a' : allège à croix cintrée sous une fenêtre ; 'n' : allège en onde."""
    if f.detail >= 3:
        return
    t = teinte or kit.melange(f, f.s.bois)
    e, b = section * 0.8, 0.012
    f.matiere("bois_sombre", t)
    if f.detail == 2:
        for x in xs:
            f.boite((x, y - saillie / 2, (z0 + z1) / 2), (section, saillie, z1 - z0), sans=("+y", "+z", "-z"))
        for z, ok in ((z0 + section / 2, sablieres[0]), (z1 - section / 2, sablieres[1])):
            if ok:
                f.boite(((xs[0] + xs[-1]) / 2, y - saillie / 2 - 0.005, z), (xs[-1] - xs[0] + section + 0.012, saillie, section), sans=("+y",))
        return
    for z, ok in ((z0 + section / 2, sablieres[0]), (z1 - section / 2, sablieres[1])):
        if ok:
            f.boite(((xs[0] + xs[-1]) / 2, y - saillie / 2 + 0.02, z), (xs[-1] - xs[0] + section + 0.012, e + saillie, section), b, sans=("+y",))
    za, zb = z0 + section * sablieres[0], z1 - section * sablieres[1]
    for x in xs:
        f.boite((x, y - saillie * 0.4 + 0.02, (za + zb) / 2), (section, e + saillie * 0.8, zb - za), b, fil="z", sans=("+y", "+z", "-z"))
        if f.detail == 0:
            kit.cheville(f, (x, y - saillie * 0.8 - e / 2 + 0.02, zb - 0.10), 0.026)
            f.matiere("bois_sombre", t)
    yy, s2 = y - saillie * 0.45, section * 0.72

    def cintre(p, q, creux=0.24):
        p, q = np.array(p, float), np.array(q, float)
        m = (p + q) / 2 + np.array([(q[0] - p[0]) * creux, 0, -abs(q[2] - p[2]) * creux])
        f.tube([p, m, q], [(e / 2, s2 / 2)] * 3, section=kit.CARRE, lisse=8, bouts=False, seuil=30)
    for k, m in enumerate(motifs[:len(xs) - 1]):
        a, c = xs[k] + section / 2, xs[k + 1] - section / 2
        if m == "d":
            cintre((a, yy, za), (c, yy, zb))
        elif m == "g":
            cintre((c, yy, za), (a, yy, zb))
        elif m == "o":
            cintre((a, yy, za + (zb - za) * 0.15), ((a + c) / 2 - 0.02, yy, zb), -0.22)
            cintre((c, yy, za + (zb - za) * 0.15), ((a + c) / 2 + 0.02, yy, zb), -0.22)
        elif m == "x":
            f.poutre((a, yy, za), (c, yy, zb), e, s2, 0)
            f.poutre((a, yy * 0.8, zb), (c, yy * 0.8, za), e, s2, 0)
        elif m in "anv":
            h0, h1 = (za, za + allege - section) if m != "v" else (za + (zb - za) * 0.30, za + (zb - za) * 0.70)
            if m != "v":
                f.boite(((a + c) / 2, y - saillie * 0.4 + 0.02, h1 + s2 / 2), (c - a, e + saillie * 0.6, s2), sans=("+y", "+x", "-x"))
            if m == "a":
                cintre((a, yy, h0), (c, yy, h1), 0.12)
                cintre((c, yy * 0.8, h0), (a, yy * 0.8, h1), 0.12)
            else:
                u = np.linspace(0, 1, 11 if f.detail == 0 else 5)
                f.tube(np.stack([a + (c - a) * u, np.full(len(u), yy), (h0 + h1) / 2 - (h1 - h0) * 0.34 * np.cos(u * TAU)], 1), [(e / 2, s2 * 0.42)] * len(u), section=kit.CARRE, bouts=False, seuil=40)


def eventail(f: Maison, x, z, r0, r1, n=10, y=0.0, chaud=True, a0=0.0, a1=180.0, bois=True, l=0.07):
    """Un éventail de verre : des carreaux rayonnants entre deux arcs, comme au fronton d'une gare."""
    pas = np.radians(a1 - a0) / n
    n0 = len(f.lots)
    f.matiere("verre_chaud" if chaud else "verre_froid")
    m = 2 if f.detail == 0 else 1
    for k in range(n):
        for j in range(m):
            u, v = math.radians(a0) + pas * (k + j / m), math.radians(a0) + pas * (k + (j + 1) / m)
            f.polygone([(x + r * math.cos(w), y, z + r * math.sin(w)) for r, w in ((r0, v), (r1, v), (r1, u), (r0, u))][::-1])
    _lueur(f, n0, chaud, f.point((x, y, z))[2] - r1 * 0.3, r1 * 1.5)
    if not bois or f.detail:
        return
    f.matiere("bois_sombre")
    for k in range(n + (a1 - a0 < 359)):
        a = math.radians(a0) + pas * k
        c, s = math.cos(a), math.sin(a)
        f.poutre((x + c * r0, y - 0.03, z + s * r0), (x + c * r1, y - 0.03, z + s * r1), 0.06, l * (1.6 if k % 2 == 0 else 0.7), 0, dessus=(-s, 0, c))
    rm = (r0 + r1) / 2 + 0.1
    t = np.radians(np.linspace(a0, a1, 2 * n + 1))
    f.tube(np.stack([x + rm * np.cos(t), np.full(len(t), y - 0.025), z + rm * np.sin(t)], 1), [(0.025, 0.028)] * len(t), section=kit.CARRE, haut=(0, 1, 0), bouts=False, seuil=30)


def croissant(f: Maison, x, z, r, r1, dx=0.0, dz=0.0, y=0.0, ep=0.12, n=28, matiere="bois_sombre", teinte=None, biseau=0.012):
    """Un anneau d'Ostrelle : le trou n'est jamais au centre. `r` : le jour, `r1` : le bord, décalé de (dx, dz)."""
    if f.detail >= 2:
        return
    n = n if f.detail == 0 else n // 2
    rond = lambda q, cx=0.0, cz=0.0: [(cx + q * math.cos(a), cz + q * math.sin(a)) for a in np.arange(n) / n * TAU]
    f.matiere(matiere, teinte)
    f.prisme(rond(r1, dx, dz), 0, ep, biseau, trous=[rond(r)], base=kit.FACADE, centre=(x, y, z), sans=("bas",))


def arche(f: Maison, x, z0, r, l=0.26, ep=0.26, y=0.0, pied=0.0, n=16, teinte=None, collier=True, clef=True, matiere="bois_sombre"):
    """Un grand arc de charpente, en plein cintre, naissance à z0, jambes jusqu'à `pied`."""
    if f.detail >= 3:
        return
    n = {0: n, 1: 8}.get(f.detail, 5)
    q = [(x + (r + l / 2) * math.cos(a), y - ep / 2, z0 + (r + l / 2) * math.sin(a)) for a in np.linspace(0, math.pi, n + 1)]
    q = [(x + r + l / 2, y - ep / 2, pied)] * (pied < z0) + q + [(x - r - l / 2, y - ep / 2, pied)] * (pied < z0)
    f.matiere(matiere, teinte)
    f.tube(q, [(l / 2, ep / 2)] * len(q), section=kit.CHANFREIN if f.detail == 0 else kit.CARRE, haut=(0, 1, 0), bouts=False, seuil=30)
    if f.detail == 0 and collier:
        f.matiere("laiton", LAITON)
        for s in (-1, 1):
            f.boite((x + s * (r + l / 2), y - ep / 2, z0), (l + 0.04, ep + 0.04, 0.10))
    if f.detail < 2 and clef:
        f.matiere("bois_sombre", teinte)
        f.boite((x, y - ep / 2 - 0.03, z0 + r + l / 2), (0.30, ep + 0.06, l + 0.16), 0.03, haut=(1.25, 1), sans=("+y",))


def cone(f: Maison, p, r, h, teintes, tuile=(0.42, 0.38), cotes=0, bosse=1.25, loin=((8, 2), (6, 1), (4, 1)), epi=True, evase=1.4, tour0=0.0):
    """La toiture en cloche d'une tourelle, bord évasé. `p` : le centre de son égout ; `cotes` : 0 = ronde."""
    p = np.asarray(p, float)

    def g(u, v):
        u, v = np.asarray(u, float), np.clip(np.asarray(v, float), 0, 1)
        a = u * TAU + tour0
        q = 0.02 + (r - 0.02) * v ** evase
        if cotes:
            s = math.pi / cotes
            q = q * math.cos(s) / np.cos((a - tour0) % (2 * s) - s)
        return p[0] + q * np.cos(a), p[1] + q * np.sin(a), p[2] + h * (1 - v) ** bosse

    def clos(u, v):
        """Le même cône, dont les deux bords (u = 0 et 1) ont la même normale : au loin, il se referme sans fente."""
        w = np.minimum(u, 1 - u)
        return tuple(np.where((w > 0) & (w < 2e-3), c0 + np.where(u < 0.5, 0.5, -0.5) * (c1 - c2), c)
                     for c, c0, c1, c2 in zip(g(u, v), g(np.zeros_like(u), v), g(w, v), g(-w, v)))
    ecailles(f, clos if f.detail else g, TAU * r * 0.72, math.hypot(r, h), teintes, tuile, loin, leve=0.05)
    if f.detail < 2:
        t = np.linspace(0, 1, (cotes or 14) + 1 if f.detail == 0 else (cotes or 7) + 1)
        q = np.stack(g(t, np.ones_like(t)), 1) - (0, 0, 0.04)
        f.matiere("bois_sombre")
        f.tube(q, [(0.05, 0.05)] * len(q), section=kit.CARRE, bouts=False, seuil=30)
        f.matiere("bois_sombre", "#B79C8A", ombre=0.75)      # le dessous
        for a, b in zip(q[:-1], q[1:]):
            f.polygone([b, a, (p[0], p[1], p[2] + 0.02)])
    if epi and f.detail < 2:
        f.matiere("laiton", LAITON)
        f.tour([(0.10, -0.08), (0.06, 0.06), (0.11, 0.16), (0.05, 0.27), (0.03, 0.36), (0, 0.62)], 7, p + (0, 0, h))
