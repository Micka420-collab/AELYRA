"""De la recette à l'habitant : corps, vêtements, cheveux, yeux, poids et textures, prêts pour le jeu.

Une recette (`habitants.json`) tient en quelques lignes ; la même recette redonne toujours le même habitant.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates, maximum_filter1d
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree

from . import cheveux as poil
from . import facons, formes, mains, signes, vestiaire, visage
from .accessoires import lire
from .champ import Champ, normales, triangles
from .corps import NB_CORPS, Base, Corps, Silhouette
from .cuisson import Atlas, Peinture, Traits, allege, cuit_etoffes, cuit_peau, hexa
from .dessous import ROBES, cache
from .etoffe import CUIR, LAINE, LIN, TOILE_CIREE, TRICOT
from .garnitures import Assise, Mercier
from .maille import Couche, Morceau, de_coque, de_vetement, eclaire, proche, simplifie
from .mesures import Mesures
from .squelette import ETOFFE, NOMS, RANG, Carrure, poids_pans, unitaire
from .usure import Usure

MATIERES = {"lin": LIN, "toile": LIN, "sergé": LIN, "laine": LAINE, "tricot": TRICOT, "cuir": CUIR, "ciré": TOILE_CIREE}

# teintures qu'on sait faire à Oréa : garance, guède, gaude, brou, tanin, et le lin écru
TEINTES = {
    "ecru": "#cdbf9f", "creme": "#ded3b8", "chaume": "#b89a62", "ocre": "#a8742f", "gaude": "#b8953c", "rouille": "#8a4526", "garance": "#7d2b22",
    "lie": "#5a2328", "guede": "#3c536b", "indigo": "#26344a", "ardoise": "#4a5560", "mer": "#2f5556", "mousse": "#5b6340", "lichen": "#7d8462",
    "brou": "#5a4230", "tourbe": "#3a2c22", "fauve": "#8a5a34", "suie": "#2b2826", "cendre": "#8b867c", "os": "#d8ccb2", "prune": "#4b3245", "miel": "#c08a3e",
}
POILS = {"noir": (.016, .013, .012), "brun": (.060, .034, .020), "chatain": (.135, .072, .036), "roux": (.240, .080, .026), "blond": (.380, .240, .110), "gris": (.300, .285, .262), "blanc": (.620, .600, .560)}
IRIS = {"brun": 0, "noisette": 1, "vert": 2, "gris": 3, "bleu": 4, "ambre": 5, "noir": 6, "ardoise": 7}

EXPRESSIONS = {
    "clignement": {"eye-left-closure": 1.0, "eye-right-closure": 1.0},
    "parole": {"mouth-open": 0.42},
    "rond": {"mouth-open": 0.22, "mouth-compression": 0.5} ,
    "sourire": {"mouth-corner-puller": 0.9, "eye-left-closure": 0.18, "eye-right-closure": 0.18},
    "rire": {"mouth-corner-puller": 1.0, "mouth-open": 0.55, "eye-left-closure": 0.45, "eye-right-closure": 0.45},
    "surprise": {"eyebrows-left-up": 1.0, "eyebrows-right-up": 1.0, "mouth-open": 0.25, "eye-left-opened-up": 0.7, "eye-right-opened-up": 0.7},
    "souci": {"eyebrows-left-inner-up": 0.9, "eyebrows-right-inner-up": 0.9, "mouth-depression": 0.5},
    "effort": {"eyebrows-left-down": 0.9, "eyebrows-right-down": 0.9, "eye-left-closure": 0.35, "eye-right-closure": 0.35, "mouth-retraction": 0.5},
}


def teinte(nom) -> tuple:
    return hexa(nom if str(nom).startswith("#") else TEINTES[nom])


@dataclass
class Habitant:
    id: str
    carrure: Carrure
    morceaux: dict[str, Morceau]          # etoffe, peau, poils, yeux
    atlas: dict[str, Atlas]               # etoffe, peau
    poils: tuple
    mesures: dict = field(default_factory=dict)


class Atelier:
    """Garde en mémoire ce qui sert à tous : corps CC0, squelettes, peaux."""

    def __init__(self, corps_cc0, makehuman):
        self.base = Base(corps_cc0)
        self.mh = Path(makehuman)
        self._carrures: dict[str, Carrure] = {}
        self.f = self.base.f[self.base.groupes["body"]]
        self.fuv = self.base.fuv[self.base.groupes["body"]]
        self.t = triangles(self.f)
        self.bouche = self._ilot_uv((0.758, 0.012, 0.924, 0.136))

    def _ilot_uv(self, b):
        """Sommets du corps dépliés dans un rectangle de la texture d'origine."""
        uv = self.base.vt[self.fuv]
        d = (uv[..., 0] > b[0]) & (uv[..., 0] < b[2]) & (uv[..., 1] > b[1]) & (uv[..., 1] < b[3])
        m = np.zeros(NB_CORPS, bool)
        m[np.unique(self.f[d.all(1)])] = True
        return m

    def carrure(self, nom) -> Carrure:
        if nom not in self._carrures:
            self._carrures[nom] = Carrure(self.base, nom)
        return self._carrures[nom]

    def image_peau(self, nom) -> np.ndarray:
        d = self.mh / "skins" / nom
        c = sorted(d.glob("*diffuse*.png")) or [p for p in sorted(d.glob("*.png")) if "thumb" not in p.name and "normal" not in p.name]
        if not c:
            raise FileNotFoundError(f"peau {nom}")
        return cv2.imread(str(c[0]), cv2.IMREAD_COLOR)[..., ::-1].astype(np.float32) / 255


# ---- poids -------------------------------------------------------------------------------------------------------------
def _lisse_poids(ts, w, tours):
    n = len(w)
    a = np.concatenate([ts[:, [0, 1]], ts[:, [1, 2]], ts[:, [2, 0]]])
    a = np.concatenate([a, a[:, ::-1]])
    m = coo_matrix((np.ones(len(a)), (a[:, 0], a[:, 1])), shape=(n, n)).tocsr()
    d = np.maximum(np.asarray(m.sum(1)).ravel(), 1)
    for _ in range(tours):
        w = 0.5 * w + 0.5 * (m @ w) / d[:, None]
    return w


def _voisinage(c: Couche):
    """(matrice des voisins, nombre de voisins) des sommets soudés."""
    n = len(c.x)
    a = np.concatenate([c.ts[:, [0, 1]], c.ts[:, [1, 2]], c.ts[:, [2, 0]]])
    m = coo_matrix((np.ones(2 * len(a)), (np.r_[a[:, 0], a[:, 1]], np.r_[a[:, 1], a[:, 0]])), shape=(n, n)).tocsr()
    m.data[:] = 1.0
    return m, np.maximum(np.asarray(m.sum(1)).ravel(), 1)


def _deplie(c: Couche, champ, tours=60, ecart=0.25):
    """Un pli qui s'est retourné (l'envers du tissu passe devant) est détendu jusqu'à ce que l'endroit revienne dessus."""
    n = len(c.x)
    m, d = _voisinage(c)
    x = c.x.copy()
    dehors = normales(x, c.ts)                                  # le sens général du tissu à quelques centimètres à la ronde
    for _ in range(60):
        dehors = 0.3 * dehors + 0.7 * (m @ dehors) / d[:, None]
    dehors = unitaire(dehors)[c.ts].mean(1)
    for i in range(tours):
        f = x[c.ts]
        q = np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0])
        envers = (q * dehors).sum(1) < 0.04 * np.linalg.norm(q, axis=1)
        if not envers.any():
            break
        k = np.zeros(n)
        k[c.ts[envers].ravel()] = 1.0
        k = np.maximum(k, 0.6 * ((m @ k) > 0))
        x = x + (0.5 * k)[:, None] * ((m @ x) / d[:, None] - x)
        if i % 6 == 5:
            e = champ.lit(x)
            dedans = (e < ecart) & (k > 0)
            x[dedans] += ((ecart - e[dedans]) * 0.9)[:, None] * champ.pente(x[dedans])
    c.x = x


def _defroisse(c: Couche, champ, portee, tours=40, ecart=0.3):
    """Un bas resserré garde ses fronces, pas ses plis cassés : on lisse près de l'ourlet, sans rentrer dans la jambe."""
    n = len(c.x)
    m, d = _voisinage(c)
    h = np.full(n, 1e9)
    np.minimum.at(h, c.soude, c.p[:, 1] - c.p[:, 1].min())
    k = np.clip(1.15 - h / portee, 0, 1)
    x = c.x
    for i in range(tours):
        x = x + (0.55 * k)[:, None] * ((m @ x) / d[:, None] - x)
        if i % 4 == 3:
            e = champ.lit(x)
            dedans = (e < ecart) & (k > 0)
            x[dedans] += ((ecart - e[dedans]) * 0.9)[:, None] * champ.pente(x[dedans])
    c.x = x


def _ourle(c: Couche, champ, boucles, portee=8.0, ecart=0.35, tours=14):
    """Un ourlet qui tombe sur la chaussure garde une ligne nette : ni pointe aux coutures, ni chiffon pris dans la tige.

    `boucles` : sommets soudés de chaque ourlet, dans l'ordre. Le tissu suit son bord, de moins en moins, sur `portee` cm."""
    n, x = len(c.x), c.x.copy()
    h = np.full(n, 1e9)
    np.minimum.at(h, c.soude, c.p[:, 1] - c.p[:, 1].min())
    m, d = _voisinage(c)
    k = np.clip(1.05 - h / portee, 0, 1)
    for l in boucles:
        l = np.asarray(l)[np.r_[True, np.diff(l) != 0]]
        l = l[:-1] if l[0] == l[-1] else l
        p = x[l]
        pas = np.linalg.norm(p - np.roll(p, 1, 0), axis=1).mean()
        but = np.column_stack([gaussian_filter1d(p[:, :2], 2.2 / pas, axis=0, mode="wrap"), gaussian_filter1d(p[:, 2], 4.5 / pas, mode="wrap")])
        tour = lambda q: np.linalg.norm(q - np.roll(q, 1, 0), axis=1).sum()
        t0 = tour(p[:, :2])
        for i in range(18):                                     # la boucle s'écarte de la chaussure, puis se retend : elle en fait le tour sans se plier
            e = champ.lit(but)
            but = but + np.clip(ecart + 0.1 - e, 0, 1.5)[:, None] * champ.pente(but)
            if i < 17:
                but = np.column_stack([gaussian_filter1d(but[:, :2], 1.3 / pas, axis=0, mode="wrap"), gaussian_filter1d(but[:, 2], 2.0 / pas, mode="wrap")])
                r = but[:, :2] - but[:, :2].mean(0)             # lisser une boucle la rétrécit : on lui rend son tour
                but[:, :2] += r * np.clip(t0 / max(tour(but[:, :2]), 1e-6) - 1, 0, 0.03)
        ici = np.flatnonzero((h < portee) & (np.linalg.norm(x[:, :2] - but[:, :2].mean(0), axis=1) < 22) & (np.sign(x[:, 0]) == np.sign(but[:, 0].mean())))
        q = x[ici]
        o = but.mean(0)
        voisin = cKDTree(np.column_stack([np.cos(t := np.arctan2(p[:, 1] - o[1], p[:, 0] - o[0])), np.sin(t)]))
        t = np.arctan2(q[:, 1] - o[1], q[:, 0] - o[0])
        j = voisin.query(np.column_stack([np.cos(t), np.sin(t)]), k=4)[1]
        x[ici] += ((but - p)[j].mean(1)) * (k[ici] ** 1.5)[:, None]
        x[l] = but
    libre = k.copy()
    libre[np.concatenate([np.asarray(l) for l in boucles])] = 0.0     # le bord, lui, est déjà droit
    for i in range(tours):
        x = x + (0.5 * libre)[:, None] * ((m @ x) / d[:, None] - x)
        e = champ.lit(x)
        dedans = (e < ecart) & (k > 0)
        g = unitaire(champ.pente(x[dedans]) * [1, 1, 0.15])     # il passe devant la chaussure, il ne monte pas dessus
        x[dedans] += ((ecart - e[dedans]) * 0.9)[:, None] * g
    c.x = x


class Peseur:
    """Donne à chaque point d'un vêtement les poids de la peau qu'il couvre, membre par membre."""

    def __init__(self, v, w, repos):
        self.v, self.w, self.repos = v, w, repos
        g = lambda *n: w[:, [RANG[k] for k in n]].sum(1)
        bras = {c: g(*[k for k in NOMS if k.endswith("_" + c) and k.split("_")[0] in ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")]) for c in "lr"}
        bas_bras = g(*[k for k in NOMS if k.split("_")[0] in ("lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")])
        jambe = {c: g(f"thigh_{c}", f"calf_{c}", f"foot_{c}", f"ball_{c}") for c in "lr"}
        main = g(*[k for k in NOMS if k.split("_")[0] in ("hand", "thumb", "index", "middle", "ring", "pinky")])
        self.zones = {
            "tronc": (bas_bras < 0.02) & (bras["l"] + bras["r"] < 0.75),
            "manche_l": (bras["l"] > 0.05) & (main < 0.6), "manche_r": (bras["r"] > 0.05) & (main < 0.6),
            "jambe_l": (jambe["r"] < 0.25) & (bras["l"] + bras["r"] < 0.05), "jambe_r": (jambe["l"] < 0.25) & (bras["l"] + bras["r"] < 0.05),
            "epaules": (bas_bras < 0.02) & (jambe["l"] + jambe["r"] < 0.05), "tout": np.ones(len(v), bool)}
        self.arbres = {k: (cKDTree(v[m]), w[m]) for k, m in self.zones.items() if m.any()}

    def pese(self, x, zone, k=10):
        a, w = self.arbres[zone]
        d, i = a.query(x, k=k)
        p = 1 / (d + 0.35) ** 2
        p /= p.sum(1, keepdims=True)
        return (w[i] * p[..., None]).sum(1)

    def pans(self, x, w, haut=None):
        """Sous les hanches, l'étoffe quitte les jambes pour ses propres os."""
        e, prise = poids_pans(self.repos, x)
        w = w * (1 - prise[:, None])
        w[:, ETOFFE] += e
        return w


def _un_os(n, os):
    w = np.zeros((n, len(NOMS)))
    w[:, RANG[os]] = 1.0
    return w


# ---- la tenue ------------------------------------------------------------------------------------------------------------
class Essayage:
    """Habille un corps, une pièce après l'autre : chaque étoffe se pose sur les précédentes."""

    def __init__(self, at: Atelier, r: dict):
        self.at, self.r = at, r
        self.car = at.carrure(r["carrure"])
        c = dict(r["corps"])
        c["origines"] = tuple(c.get("origines", (.1, .1, .8)))
        self.corps = Corps(at.base, Silhouette(**c))
        self.v, self.w = self.car.habille(at.base, self.corps)
        self.repos = self.car.repos
        self._torse_lisse()
        self.m = Mesures(self.v, self.w, self.repos)
        self.vb = self.v[:NB_CORPS]
        self.champ = Champ.autour(self.vb, 15, 0.6).solide(self.vb, at.f)
        self.champ_nu = self.champ.copie()
        self.poses: list[tuple[Couche, float]] = []             # ce que sentent les étoffes suivantes
        self.apres: list = []                                   # ce qui se coudra une fois tout en place
        self._assises: dict[int, Assise] = {}
        self.peseur = Peseur(self.vb, self.w[:NB_CORPS], self.repos)
        self.tete = self.vb[self.w[:NB_CORPS, RANG["head"]] > 0.5]
        self.couches: list[Couche] = []
        self.coiffe, self.pied_cache, self.chapeau = False, -1.0, None
        vis = poil.reperes_visage(self.corps)
        t = self.w[:NB_CORPS, RANG["head"]] > 0.9
        d = (self.vb[t] - self.corps.v[:NB_CORPS][t]).mean(0)
        for k in ("centre", "oeil", "bouche", "nez", "menton"):
            setattr(vis, k, getattr(vis, k) + d)
        for k in ("crane", "barbe", "moustache"):               # rien ne pousse à l'intérieur de la bouche
            x = np.array(getattr(vis, k), float)
            x[at.bouche] = 0.0
            setattr(vis, k, x)
        self.vis = vis
        noue = max([i for i, p in enumerate(r["tenue"]) if p["piece"] in ("longe", "ceinturon")], default=-1)
        for i, p in enumerate(r["tenue"]):
            p = dict(p)
            if i < noue and p["piece"] in ("chemise", "tunique", "robe", "gilet", "manteau"):        # la corde serre tout ce qu'elle entoure
                p.setdefault("ceinture", {"manteau": 7.0, "gilet": 4.0}.get(p["piece"], 2.5))
            getattr(self, "_" + p["piece"])(p)
        signes.pose(self, r.get("signes", []))
        self.mercier = Mercier(sum(r["id"].encode()))
        for f in self.apres:
            f(self.mercier)

    def _torse_lisse(self, tours=14):
        """Le tissu tombe sur un torse sans détail : on lisse le buste en gardant son volume."""
        w = self.w[:NB_CORPS]
        k = np.clip(w[:, [RANG[n] for n in ("spine_01", "spine_02", "spine_03")]].sum(1) * 1.6 - 0.5, 0, 1)
        t = self.at.t
        a = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
        m = coo_matrix((np.ones(2 * len(a)), (np.r_[a[:, 0], a[:, 1]], np.r_[a[:, 1], a[:, 0]])), shape=(NB_CORPS,) * 2).tocsr()
        m.data[:] = 1.0
        d = np.asarray(m.sum(1)).ravel()
        x = self.v[:NB_CORPS].copy()
        for i in range(2 * tours):
            x += ((0.60 if i % 2 == 0 else -0.62) * k)[:, None] * ((m @ x) / np.maximum(d, 1)[:, None] - x)
        self.v[:NB_CORPS] = x

    # ---- ce dont les façons ont besoin ---------------------------------------------------------------------
    def _pese_sur(self, c: Couche, ep: float):
        self.poses.append((c, ep))
        self.champ.feuille(c.x, c.ts, ep)

    def assise(self, c: Couche, ouvrage=None) -> Assise:
        if id(c) not in self._assises:
            self._assises[id(c)] = Assise(c, next(i for i, k in enumerate(self.couches) if k is c), ouvrage)
        return self._assises[id(c)]

    def monte(self, q, style, w, ep=0.05, lisse=0) -> Couche:
        """Ajoute une pièce en volume ; `w` : poids par point de la coque."""
        st = dict(style)
        if st.get("motif") not in ("rayures", "fines", "carreaux", "travers", "fronces"):
            st["motif"] = ""
        c = de_coque(q, **st)
        c.os = facons.soude(q, w)
        if lisse:
            c.os = _lisse_poids(c.ts, c.os, lisse)
        self.couches.append(c)
        self._pese_sur(c, ep)
        return c

    def serre(self, z, large, incline=0.0, reste=0.16, fondu=3.5):
        """Une ceinture à la hauteur z écrase tout ce qui a été mis avant elle ; les fronces restent, au-dessus et au-dessous."""
        n = 120
        th = np.linspace(0, 2 * np.pi, n, endpoint=False)
        d = np.column_stack([np.sin(th), -np.cos(th), 0 * th])
        c = self.m.milieu(z)
        zs = np.arange(z - large / 2 - fondu - abs(incline) - 1, z + large / 2 + fondu + abs(incline) + 1.01, 1.0)
        R0 = np.stack([vestiaire.rayon_libre(self.champ_nu, c * [1, 1, 0] + [0, 0, q], d, 0.0, self.m.depart(q, d)) for q in zs])
        R0 = gaussian_filter(R0, (1.0, 2.0), mode=("nearest", "wrap"))
        bras = [i for i, k in enumerate(NOMS) if k.split("_")[0] in ("upperarm", "lowerarm", "hand")]
        cumul = 0.05
        for k, _ in self.poses:
            q = k.x - c
            r = np.hypot(q[:, 0], q[:, 1])
            a = np.mod(np.arctan2(q[:, 0], -q[:, 1]), 2 * np.pi)
            h = np.abs(k.x[:, 2] - z + incline * np.sin(a))
            m = (h < large / 2 + fondu) & (k.os[:, bras].sum(1) < 0.4) & (r < self.m.depart(z, np.column_stack([np.sin(a), -np.cos(a)])) + 4)
            if not m.any():
                continue
            s = np.clip((h[m] - large / 2) / fondu, 0, 1)
            s = reste + (1 - reste) * s * s * (3 - 2 * s)
            r0 = map_coordinates(np.concatenate([R0, R0[:, :1]], 1), [k.x[m, 2] - zs[0], a[m] / (2 * np.pi) * n], order=1, mode="nearest")
            neuf = r0 + (cumul + 0.5 * k.epais) * (1 - s) + s * np.maximum(r[m] - r0, 0.0)
            k.x[m, :2] = c[:2] + q[m, :2] * (neuf / r[m])[:, None]
            cumul += 1.6 * k.epais + 0.05
        self.champ = self.champ_nu.copie()
        for k, ep in self.poses:
            self.champ.feuille(k.x, k.ts, ep)

    def presse(self, o, R, demi, fondu=(4.0, 5.0), creux=0.9):
        """Ce qui pend à la ceinture plaque l'étoffe derrière lui. `o` : milieu de son dos ; `R` : (côté, dehors, haut) ; `demi` : sa taille.

        Les plis restent, mais aplatis dans `creux` centimètres ; l'étoffe ne rentre jamais dans le corps.
        """
        doux = lambda t: (lambda q: q * q * (3 - 2 * q))(np.clip(t, 0, 1))
        bras = [i for i, k in enumerate(NOMS) if k.split("_")[0] in ("upperarm", "lowerarm", "hand")]
        for j, (k, _) in enumerate(self.poses):
            q = (k.x - o) @ R
            f = doux(1 - (np.abs(q[:, 0]) - demi[0]) / fondu[0]) * doux(1 - (np.abs(q[:, 2]) - demi[1]) / fondu[1])
            m = np.flatnonzero((f > 0) & (np.abs(q[:, 1]) < 16) & (k.os[:, bras].sum(1) < 0.4))
            if not len(m):
                continue
            plein = q[m][f[m] > 0.5, 1]
            haut = float(plein.max()) if len(plein) else 0.0
            if haut < -0.2:
                continue
            but = -0.22 - creux * (haut - q[m, 1]) / max(haut - float(plein.min()), 1.0)
            recul = np.maximum(q[m, 1] - but, 0) * f[m]
            x, part = k.x[m], np.zeros(len(m))
            for t in np.linspace(0.125, 1, 8):                  # autant que le corps le permet, et pas plus loin que le premier contact
                libre = self.champ_nu.lit(x - (t * recul)[:, None] * R[:, 1]) > 0.30 + 0.30 * min(j, 4)
                part = np.where(libre & (part > t - 0.13), t, part)
            k.x[m] = x - (part * recul)[:, None] * R[:, 1]
        self.champ = self.champ_nu.copie()
        for k, ep in self.poses:
            self.champ.feuille(k.x, k.ts, ep)

    def poids_dessous(self, x, z, demi) -> np.ndarray:
        """Poids de l'étoffe la plus proche : ce qui serre un manteau bouge avec lui, jamais contre lui."""
        L = [k for k, _ in self.poses if k.nom in ("chemise", "tunique", "robe", "jupe", "gilet", "manteau", "braies")]
        P, W = np.concatenate([k.x for k in L]), np.concatenate([k.os for k in L])
        m = np.abs(P[:, 2] - z) < demi + 2
        d, i = cKDTree(P[m]).query(x, k=12)
        p = 1 / (d + 0.3) ** 2
        return (W[m][i] * (p / p.sum(1, keepdims=True))[..., None]).sum(1)

    def _facon(self, p, **defaut) -> dict:
        """Retire de la pièce ce qui regarde sa façon ; la fiche l'emporte sur l'usage."""
        f = dict(defaut)
        f.update(p.pop("facon", {}))
        return f

    def _demi_cou(self) -> float:
        z = self.repos[RANG["neck_01"]][2] + 2.0
        k = (np.abs(self.vb[:, 2] - z) < 1.2) & (self.w[:NB_CORPS, RANG["neck_01"]] + self.w[:NB_CORPS, RANG["head"]] > 0.35)
        return float(np.percentile(np.abs(self.vb[k, 0]), 97)) if k.any() else 6.0

    def z(self, os, plus=0.0):
        return float(self.repos[RANG[os]][2] + plus)

    def _style(self, p, etoffe, couleur):
        """Retire de la recette ce qui regarde l'aspect ; le reste est donné au patron."""
        p.pop("piece")
        k = dict(etoffe=p.pop("etoffe", etoffe), teinte=teinte(p.pop("teinte", couleur)), motif=p.pop("motif", ""), fente=p.pop("fente", 0))
        if "teinte2" in p:
            k["teinte2"] = teinte(p.pop("teinte2"))
        return k

    def _pose(self, g, style, zones, pan=False, ep=None, retouche=None):
        c = de_vetement(g, pan=pan, **style)
        _deplie(c, self.champ)
        if retouche:
            retouche(c)
        w = np.zeros((len(c.x), len(NOMS)))
        poids = np.zeros(len(c.x))
        for i, nom in enumerate(g.pieces):
            s = np.unique(c.soude[c.ilot == i])
            z = zones(nom)
            a = self.peseur.pese(c.x[s], z)
            if pan and not nom.startswith("manche"):
                a = self.peseur.pans(c.x[s], a)
            w[s] += a
            poids[s] += 1
        w /= np.maximum(poids, 1)[:, None]
        c.os = _lisse_poids(c.ts, w, 8)
        self.couches.append(c)
        self._pese_sur(c, c.epais if ep is None else ep)
        self.assise(c, g.ouvrage)
        return c

    def _coque(self, g, style, w=None, zone="tout", lisse=4, feuille=True, **k):
        c = de_coque(g, **style, **k)
        c.os = w if w is not None else _lisse_poids(c.ts, self.peseur.pese(c.x, zone, 16), lisse)
        self.couches.append(c)
        if feuille:
            self._pese_sur(c, 0.05)
        return c

    # pièces ------------------------------------------------------------------------------------
    def _bottes(self, p):
        f = self._facon(p, lacets=p.get("tige", 12.0) < 13, brides=(0.30, 0.82) if p.get("tige", 12.0) >= 18 else ())
        st = self._style(p, "cuir", "brou")
        d, s = formes.chausse(self.m, self.at.f, **p)
        sem = dict(st, teinte=tuple(0.55 * x for x in st["teinte"]))
        self.pied_cache = float(d.x[:, 2].max()) - 2.5          # plus rien du pied ne se voit
        self.m.enfile("l", d.x); self.m.enfile("r", d.miroir().x)
        for a, b in ((d, s), (d.miroir(), s.miroir())):
            z = "jambe_l" if a.x[:, 0].mean() > 0 else "jambe_r"
            ca, cb = self._coque(a, st, zone=z), self._coque(b, sem, zone=z, feuille=False)
            k = facons.Cordonnier(self, a, b, self.assise(ca), self.assise(cb), st, d.grille, z == "jambe_r")
            k.coutures()
            if f["lacets"]:
                k.lacets(**(f["lacets"] if isinstance(f["lacets"], dict) else {}))
            for h in f["brides"]:                               # part de la tige, du haut vers la cheville
                k.bride(d.rangs["tige"] + h * (d.rangs["talon"] - d.rangs["tige"]))

    _chaussures = _bottes

    def _haut(self, p, nom, etoffe, couleur, pan):
        st = self._style(p, etoffe, couleur)
        z = lambda n: n if n.startswith("manche") else "tronc"
        g = vestiaire.haut(self.m, self.champ, nom=nom, matiere=MATIERES[st["etoffe"]], **p)
        c = self._pose(g, st, z, pan=pan)
        if st.get("motif") == "galon":
            facons.galon(self, self.assise(c), st)
        return c, self.assise(c), st

    def _manches(self, p, f, st):
        """Poignets montés au bout des manches longues, ourlet roulé pour les autres."""
        if p.get("poignet", 1) is not None and p.get("manche", 1.0) > 0.75 and f.get("poignets"):
            facons.poignets(self, st, bouton=f.get("bouton"), fil=facons.eclaircit(st["teinte"], 0.3))

    def _chemise(self, p):
        tricot = p.get("etoffe") == "tricot"
        f = self._facon(p, col="roule" if tricot else "droit", bouton="bouton_os", nombre=4, patte=0 if tricot else 23.0, poignets=not tricot)
        p.setdefault("bas", self.z("thigh_l", -4)); p.setdefault("pas", 1.1)
        q = max(6.4, self._demi_cou() + 0.7)
        p.setdefault("encolure", (q, 4.8, 1.2) if f["col"] else (q + 1.0, 6.5, 1.5))
        if f["col"] in ("droit", "rabattu"):
            p.setdefault("fendu", 4.5)
        if f["poignets"]:
            p.setdefault("raccourci", 2.4)
        k = dict(p)
        c, a, st = self._haut(p, "chemise", "lin", "ecru", p["bas"] < self.z("thigh_l", -8))
        if f["col"] == "roule":
            facons.col_roule(self, c, a.o, st)
        elif f["col"]:
            q = facons.col(self, c, a.o, st, haut=2.8 if f["col"] == "droit" else 3.0, rabat=0.0 if f["col"] == "droit" else 4.2, ep=0.16, baille=f.get("baille", 1.6), ecart=0.35)
            self.apres.append(lambda M: facons.surpique(M, q, "avant", facons.eclaircit(st["teinte"], 0.3), d=0.4, cotes="b" if f["col"] == "droit" else ""))
        if f["patte"]:
            haut = self.z("neck_01", -1.0) - k["encolure"][1] - k.get("fendu", 0.0) + 0.8
            facons.boutonnage(self, a, st, "devant", haut, f["patte"], f["nombre"], f["bouton"], fil=facons.eclaircit(st["teinte"], 0.3))
        self._manches(k, f, st)

    def _tunique(self, p):
        f = self._facon(p, fendu=10.0, lacet="brou", poignets=False, bord="feston")
        p.setdefault("bas", self.z("thigh_l", -20)); p.setdefault("pas", 1.1); p.setdefault("ceinture", 2.0)
        q = max(6.4, self._demi_cou() + 0.9)
        p.setdefault("encolure", (q, 5.0, 1.2))
        if f["fendu"]:
            p.setdefault("fendu", f["fendu"])
        k = dict(p)
        c, a, st = self._haut(p, "tunique", "lin", "guede", True)
        self._encolure_bordee(a, st, f)
        if f["fendu"] and f["lacet"]:
            z0 = self.z("neck_01", -1.0) - k["encolure"][1]
            facons.lacage(self, a, ("devant", 1.75), ("devant", -1.75), np.linspace(z0 - k["fendu"] + 1.0, z0 - 0.9, max(int(k["fendu"] / 2.6), 3)), teinte(f["lacet"]), fil=facons.eclaircit(st.get("teinte2") or st["teinte"], 0.2))
        self._manches(k, f, st)

    def _encolure_bordee(self, a, st, f):
        """Un point de broderie court le long de l'encolure, et de la fente s'il y en a une."""
        if not f.get("bord"):
            return
        fil = facons.eclaircit(st.get("teinte2") or st["teinte"], 0.25)
        av = dict(a.o.par_nom["devant"].cotes)
        noms = [n for n in ("cou_p", "fente_p", "fente_b", "fente_n", "cou_n", "cou") if n in av]

        def coudre(M):
            M.bande(a, "devant", facons.chemin(a, "devant", noms, 0.55), f["bord"], fil, h=0.03, pas=0.9)
            M.bande(a, "dos", facons.chemin(a, "dos", ["cou"], 0.55), f["bord"], fil, h=0.03, pas=0.9)

        self.apres.append(coudre)

    def _robe(self, p):
        f = self._facon(p, chemisette="creme", corsage=None, poignets=False, bord="feston", broche=None)
        p.setdefault("bas", self.z("foot_l", 8)); p.setdefault("pas", 1.3); p.setdefault("evase", 16); p.setdefault("aisance", 18); p.setdefault("ceinture", 2.0)
        q = max(7.0, self._demi_cou() + 1.6)
        p.setdefault("encolure", (q, 6.4, 1.6))
        k = dict(p)
        c, a, st = self._haut(p, "robe", "lin", "ocre", True)
        z0 = self.z("neck_01", -1.0) - k["encolure"][1]
        if f["corsage"]:
            facons.corsage(self, a, dict(st, teinte=teinte(f["corsage"]), teinte2=None), "devant", z0 - 1.2, self.m.taille() + 2.5, st)
        if f["chemisette"]:
            facons.col(self, c, a.o, dict(st, etoffe="lin", teinte=teinte(f["chemisette"]), teinte2=None, motif="fronces"), haut=1.8, ep=0.16, fronce=0.07, galbe=0.30, baille=0.0, ecart=0.35, clos=True, nom="chemisette")
        self._encolure_bordee(a, st, f)
        if f["broche"]:
            facons.fibule(self, a, "devant", (0.0, z0 - 2.6), R=1.5, matiere=f["broche"])
        self._manches(k, f, st)

    def _manteau(self, p):
        f = self._facon(p, col=5.5, fermeture="olive", bouton="bouton_corne", nombre=4, revers=7.0, poches=True)
        for k, x in dict(pas=1.3, ouvert=True, aisance=32, bas=self.z("calf_l", 6), evase=10, epaule=4.5, large_manche=8, poignet=None).items():
            p.setdefault(k, x)
        q = max(7.6, self._demi_cou() + 1.9)
        p.setdefault("encolure", (q, 6.5, 1.5))
        k = dict(p)
        z0 = self.z("neck_01", -1.0) - k["encolure"][1]
        vs = np.linspace(z0 - 3.0, self.m.taille() + 7.0, f["nombre"])
        if f["fermeture"] == "olive":
            p["joint"] = tuple(vs)
        c, a, st = self._haut(p, "manteau", "laine", "ardoise", True)
        fil = facons.eclaircit(st["teinte"], 0.25)
        if f["col"]:
            q = facons.col(self, c, a.o, st, haut=3.4, rabat=f["col"], ep=0.34, baille=2.4, pointe=0.55, ecart=0.45)
            self.apres.append(lambda M: M.bande(q, 0, np.array([(0.4, q.taille[0][1] * 0.46), (q.taille[0][0] - 0.4, q.taille[0][1] * 0.46)]), "sellier", fil, h=0.02))
        if f["revers"] and k.get("manche", 1.0) > 0.75:
            facons.poignets(self, st, large=f["revers"], bouton=f["bouton"] if f["fermeture"] == "boutons" else None, fil=fil, au_bout=0.2, serre=False, ep=0.34, leve=0.18, revers=True)
        if f["fermeture"] == "olive":
            facons.brandebourgs(self, a, vs)
        elif f["fermeture"] == "boutons":
            for s in (1, -1):
                facons.rangee(self, a, "devant_l" if s > 0 else "devant_r", s * 4.2, vs, f["bouton"], r=0.95, ouvre=0.0)
        if f["poches"]:
            for s, n in ((1, "devant_l"), (-1, "devant_r")):
                facons.poche(self, a, st, n, (s * 15.0, self.m.taille() - 19.0), 14.5, 15.0, rabat=5.5, bouton=f["bouton"], fil=fil)
        for n in ("devant_l", "devant_r"):
            self.apres.append(lambda M, n=n: M.bande(a, n, a.cote(n, "bord", dedans=0.9, bouts=1.5), "sellier", fil, h=0.02, pas=1.8))

    def _gilet(self, p):
        f = self._facon(p, fermeture="boutons", bouton="bouton_corne", nombre=5, poches=False)
        for k, x in dict(pas=1.0, sans_manche=True, ouvert=True, aisance=22, evase=2, epaule=-2.2, aisselle=5.0, encolure=(8.0, 9, 1.5), bas=self.z("thigh_l", 3)).items():
            p.setdefault(k, x)
        k = dict(p)
        z0 = self.z("neck_01", -1.0) - k["encolure"][1]
        vs = np.linspace(max(k["bas"] + 4.0, self.m.taille() - 6.0), z0 - 1.8, f["nombre"])
        if f["fermeture"]:
            p.update(joint=tuple(vs), ecart=3.0 if f["fermeture"] == "lacet" else 0.5)
        c, a, st = self._haut(p, "gilet", "laine", "rouille", False)
        fil, cuir = facons.eclaircit(st["teinte"], 0.3), st["etoffe"] == "cuir"
        if f["fermeture"] == "lacet":
            facons.lacage(self, a, ("devant_l", 1.9), ("devant_r", -1.9), vs, teinte(f.get("lacet", "brou")), oeillet="oeillet_laiton" if cuir else "oeillet_fil", fil=fil)
        elif f["fermeture"]:
            facons.croisure(self, a, st, vs, k["bas"] + 0.3, z0 - 0.3, f["bouton"], fil)
        if f["poches"]:
            for s, n in ((1, "devant_l"), (-1, "devant_r")):
                facons.poche(self, a, st, n, (s * 11.5, self.m.taille() - 1.0), 9.0, 7.5, fil=fil, bombe=0.25)
        for n in ("devant_l", "devant_r"):
            self.apres.append(lambda M, n=n: M.bande(a, n, facons.chemin(a, n, ["cou"], 0.7), "sellier", fil, h=0.02, pas=1.4))

    def _braies(self, p):
        st = self._style(p, "lin", "brou")
        f = self._facon(p, genoux=None, reprises=0)
        p.setdefault("pas", 1.1)
        serre = p.get("serre_bas")
        g = vestiaire.braies(self.m, self.champ, matiere=MATIERES[st["etoffe"]], **p)
        c = self._pose(g, st, lambda n: "jambe_" + n[-1], retouche=(lambda c: _defroisse(c, self.champ, 9.0)) if serre else
                       (lambda c: _ourle(c, self.champ, [np.concatenate([g.ouvrage.bord(f"av_{q}", "ourlet"), g.ouvrage.bord(f"ar_{q}", "ourlet")[::-1]]) for q in "lr"])))
        zg = self.z("calf_l")
        for s in f["genoux"] or ():                             # « l », « r » : le côté usé
            facons.rapiece(self, self.assise(c), dict(st, teinte=facons.eclaircit(facons.fonce(st["teinte"], 0.9), 0.14), motif=""), f"av_{s}", (0.0, zg + 1.0), 13.0, 15.0, facons.eclaircit(st["teinte"], 0.5), graine=ord(s))
        g_ = np.random.default_rng(len(self.couches))
        for k in range(f["reprises"]):
            s = "lr"[k % 2]
            facons.reprise(self, self.assise(c), f"av_{s}", (g_.uniform(-3, 3), zg + g_.uniform(-14, 18)), facons.eclaircit(st["teinte"], 0.3))

    def _jupe(self, p):
        st = self._style(p, "lin", "garance")
        p.setdefault("pas", 1.2)
        f = self._facon(p, bouton="bouton_corne")
        zt = (self.m.taille() - 1.0) if p.get("z_haut") is None else p["z_haut"]
        self._pose(vestiaire.jupe(self.m, self.champ, matiere=MATIERES[st["etoffe"]], **p), st, lambda n: "tronc", pan=True)
        facons.taille_montee(self, zt - 1.0, st, bouton=f["bouton"])

    def _tablier(self, p):
        cuir = p.get("etoffe") == "cuir"
        f = self._facon(p, poche=True, torchon=False)
        st = self._style(p, "toile", "creme")
        p.setdefault("pas", 1.1)
        bav, zt = p.get("bavette", 0.0), (self.m.taille() + 0.5) if p.get("z_haut") is None else p["z_haut"]
        c = self._pose(vestiaire.tablier(self.m, self.champ, **p), st, lambda n: "tronc", pan=True)
        a, fil = self.assise(c), facons.eclaircit(st["teinte"], 0.45) if cuir else facons.fonce(st["teinte"], 0.72)
        if bav:
            facons.bretelle_cou(self, a, dict(st, motif=""), "tablier", (11.5 - 1.3, zt + bav - 1.2), 2.4 if cuir else 2.0, attache="anneau" if cuir else "bouton_os", fil=fil)
        if f["poche"]:
            facons.poche(self, a, dict(st, motif=""), "tablier", (9.0, zt - 15.0), 15.0, 14.0, fil=fil, bombe=0.35)
        for n in ("p", "n", "ourlet"):
            self.apres.append(lambda M, n=n: M.bande(a, "tablier", a.cote("tablier", n, dedans=1.1, bouts=0.8), "sellier" if cuir else "avant", fil, h=0.02, pas=2.2))
        g = formes.liens(self.m, self.champ, self.m.taille() - 0.6 if p.get("z_haut") is None else p["z_haut"] - 1.1)
        c = self._coque(g, dict(st, motif="", fente=0), zone="tronc", lisse=4, feuille=False)
        c.os = _lisse_poids(c.ts, self.peseur.pans(c.x, c.os), 12)

    def _chale(self, p):
        f = self._facon(p, frange=True, broche="laiton")
        st = dict(self._style(p, "laine", "garance"), bas_seul=False)
        c = self._pose(vestiaire.chale(self.m, self.champ, **p), st, lambda n: "epaules")
        if f["frange"]:
            facons.frange_de(self, self.assise(c), "chale", ["bas"], teinte=facons.eclaircit(st.get("teinte2") or st["teinte"], 0.1))
        if f["broche"]:                                         # là où les deux pans se croisent
            s = np.unique(c.soude[np.abs(np.abs(c.p[:, 0]) - 40.0) < 14.0])
            dev = s[c.x[s, 1] < np.percentile(c.x[s, 1], 12)]
            o = c.x[dev].mean(0) * [0, 1, 1] - [0, 6.0, 0]
            i = int(np.argmin(np.linalg.norm(c.x - o, axis=1)))
            facons.fibule(self, self.assise(c), "chale", c.p[np.flatnonzero(c.soude == i)[0]], R=2.2, matiere=f["broche"])

    def _pelerine(self, p):
        f = self._facon(p, col=4.5, agrafe="os")
        st = dict(self._style(p, "laine", "mousse"), bas_seul=False)
        c = self._pose(vestiaire.pelerine(self.m, self.champ, **p), st, lambda n: "epaules")
        a = self.assise(c)
        if f["col"]:
            facons.col(self, c, a.o, st, haut=2.8, rabat=f["col"], ep=0.32, baille=1.8, pointe=0.35, ecart=0.45)
        if f["agrafe"]:
            facons.agrafe_cape(self, a, matiere=f["agrafe"])

    def _fichu(self, p):
        st = dict(self._style(p, "lin", "garance"), bas_seul=False)
        g = vestiaire.coiffe(self.tete, self.champ, **p)
        c = de_vetement(g, **st)
        c.os = _un_os(len(c.x), "head")
        self.couches.append(c)
        self._pese_sur(c, 0.2)
        facons.noeud_fichu(self, st, self.tete)
        self.coiffe = True

    def _tete(self, g, st, **k):
        self._coque(g, st, w=_un_os(len(de_coque(g).x), "head"), **k)
        self.coiffe = True

    def _bonnet(self, p):
        st = self._style(p, "tricot", "mer")
        self._tete(formes.bonnet(self.tete, self.champ, **p), st)

    def _chapeau(self, p):
        st = self._style(p, "paille", "chaume")
        self.chapeau = dict(p)
        self._tete(formes.chapeau(self.tete, self.champ, **p), st)

    def _echarpe(self, p):
        st = self._style(p, "tricot", "garance")
        q = formes.echarpe(self.m, self.champ, **p)
        c = self._coque(q, st, zone="epaules", lisse=10)
        a = self.assise(c)
        U, V = a.taille[0]

        def franges(M):                                         # les deux bouts de la bande, brin par brin
            for l in (np.array([(0.05, 0.35), (U - 0.05, 0.35)]), np.array([(U - 0.05, V - 0.35), (0.05, V - 0.35)])):
                M.frange(a, 0, l, "frange", facons.eclaircit(st["teinte"], 0.15), 7.0, self.champ, tombe=3.0)

        self.apres.append(franges)

    def _ceinturon(self, p):
        st = self._style(p, "cuir", "tourbe")
        facons.ceinture(self, self.m.taille() + p.pop("z", 0.0), st, **p)

    def _longe(self, p):
        st = self._style(p, "corde", "chaume")
        z, tours, ray = self.m.taille() + p.pop("z", 0.0), p.get("tours", 2), p.get("rayon", 0.75)
        self.serre(z, 1.9 * ray * tours, reste=0.30, fondu=2.6)
        g = formes.longe(self.m, self.champ, z, **p)
        c = self._coque(g, st, zone="tronc", lisse=6, feuille=False)
        pres = np.clip(1 - (np.abs(c.x[:, 2] - z) - 3.0) / 4.0, 0, 1)[:, None]
        c.os = c.os * (1 - pres) + self.poids_dessous(c.x, z, 5.0) * pres
        # les bouts qui pendent suivent les os d'étoffe : ils balancent avec la marche, jamais dans la jambe
        c.os = _lisse_poids(c.ts, self.peseur.pans(c.x, c.os), 30)

    def _boussole(self, p):
        """Boussole de laiton au bout d'un cordon de cuir, sur la poitrine."""
        yc = self.m.milieu(self.z("spine_03"))[1]
        ph = np.linspace(0, 2 * np.pi, 150, endpoint=False)
        face = np.clip((np.cos(ph - np.pi) - 0.42) / 0.58, 0, 1)
        haut, bas = self.z("neck_01", 1.5), self.z("spine_03", p.pop("z", -4.0))
        c = np.column_stack([0 * ph, np.full(len(ph), yc), haut + (bas - haut) * face ** 1.25])
        d = np.column_stack([np.sin(ph), np.cos(ph), 0 * ph])
        r = vestiaire.rayon_libre(self.champ, c, d, 0.40, 30.0)
        r = gaussian_filter1d(maximum_filter1d(r, 9, mode="wrap"), 2.0, mode="wrap")          # un cordon tendu saute les creux du tissu
        x = c + np.maximum(r, vestiaire.rayon_libre(self.champ, c, d, 0.34, 30.0))[:, None] * d
        i = int(np.argmin(x[:, 2]))
        st = self._style(p, "cuir", "suie")
        self._coque(formes.corde("cordon", x, 0.16, seg=6, ferme=True), st, zone="tronc", lisse=2, feuille=False)
        o = x[i] + [0, -0.75, -2.6]
        profil = np.column_stack([np.array([0.01, 1.6, 2.05, 2.15, 2.15, 2.05, 1.85, 1.75, 0.01]), np.array([-.55, -.55, -.42, -.15, .25, .45, .50, .34, .34])])
        q = formes.tourne("boitier", profil, seg=28)
        q.x = o + q.x[:, [0, 2, 1]] * [1, -1, 1]
        st2 = dict(st, etoffe="cuir", teinte=(0.42, 0.27, 0.09))
        k = self._coque(q, st2, zone="tronc", lisse=0, feuille=False, metal=(0,))
        k.os[:] = k.os.mean(0)

    def _rubans(self, p):
        """Rubans noués aux poignets et aux chevilles : ils disent d'où vient le vent."""
        st = self._style(p, "lin", "guede")
        g = np.random.default_rng(5)
        for c, s in (("l", 1.0), ("r", -1.0)):
            for a, b, t, n in (("lowerarm", "hand", 0.93, 4), ("calf", "foot", 0.90, 3)):
                o, f = (self.repos[RANG[f"{k}_{c}"]] for k in (a, b))
                axe = unitaire(f - o)
                cen = o + (f - o) * t
                e1 = unitaire(np.cross(axe, [0, 1.0, 0]))
                e2 = np.cross(axe, e1)
                ph = np.linspace(0, 2 * np.pi, 25)
                d = np.cos(ph)[:, None] * e1 + np.sin(ph)[:, None] * e2
                r = vestiaire.rayon_libre(self.champ, cen[None] + 0 * d, d, 0.15, 14.0)
                anneau = np.stack([cen + r[:, None] * d + axe * h + d * 0.05 for h in (-1.1, 0.0, 1.1)], 1)
                pieces = [formes.nappe("ruban", anneau)]
                for j in range(n):                              # pans libres
                    k = int(g.integers(0, 24))
                    l = g.uniform(16, 30)
                    u = np.linspace(0, 1, 9)
                    p0 = cen + (r[k] + 0.2) * d[k]
                    ch = p0 + np.column_stack([d[k][0] * 2.0 * u + 1.2 * np.sin(5 * u + j), d[k][1] * 2.0 * u + 1.0 * np.cos(4 * u + 2 * j) - 1.0, -l * u])
                    la = unitaire(np.cross(d[k], [0, 0, 1.0]))
                    tw = 1.3 * np.sin(3 * u + j)
                    lat = np.cos(tw)[:, None] * la + np.sin(tw)[:, None] * d[k]
                    pieces.append(formes.nappe("ruban", np.stack([ch - lat * 0.9, ch, ch + lat * 0.9], 0)))
                w = np.zeros((1, len(NOMS)))
                w[0, RANG[f"{a}_twist_01_{c}" if a == "lowerarm" else f"{a}_{c}"]] = 1.0
                x = formes.reunit("rubans", *pieces)
                self._coque(x, st, w=np.repeat(w, len(de_coque(x).x), 0), feuille=False)

    def _sacoche(self, p):
        st = self._style(p, "cuir", "fauve")
        facons.besace(self, self.m.taille() + p.pop("z", 0.0), st, **p)


# ---- cheveux, sourcils, cils -------------------------------------------------------------------------------------------------
def _poils(e: Essayage) -> poil.Meches:
    r, vis, v, t = e.r, e.vis, e.vb, e.at.t
    ch = e.champ
    M = poil.Meches()
    c = dict(r.get("cheveux") or {})
    style = c.pop("style", "")
    c.pop("teinte", None)
    if e.coiffe:                                                # sous un couvre-chef, seuls les cheveux du bord poussent
        vis = poil.Visage(**{k: getattr(vis, k) for k in vis.__dataclass_fields__})
        vu = proche(v, e.jour_vu, 1.6)
        vis.crane = vis.crane * vu
    if style and (vis.crane > 0.4).sum() > 30:
        arr = v[(v[:, 2] > vis.centre[2]) & (vis.crane >= 0)][:, 1].max()
        nq = np.array([0, vis.centre[1] + (arr - vis.centre[1]) * 0.92, vis.centre[2] + 1.5])
        hx = np.array([0, 1.1, c.pop("noeud", 2.5)])
        if style == "court":
            M = poil.court(v, t, vis, ch, **c)
        elif style == "chignon":
            ray = c.pop("rayon", 3.1)
            M = poil.tire(v, t, vis, ch, nq + hx, **c) + (poil.chignon(nq + hx, [0, .8, .1 + .14 * hx[2]], ray) if not e.coiffe else poil.Meches())
        elif style == "natte":
            l = c.pop("longueur", 24.0)
            M = poil.tire(v, t, vis, ch, nq + hx * [1, 1, -1], **c) + poil.natte(nq + hx * [1, 1, -1] + [0, 0, -.3], ch, l)[0]
        elif style == "queue":
            l = c.pop("longueur", 18.0)
            M = poil.tire(v, t, vis, ch, nq + hx, **c) + poil.pend(nq + hx, ch, l)
        elif style == "long":
            M = poil.long(v, t, vis, ch, **c)
        elif style == "tresses":
            M = poil.tresses(v, t, vis, ch, nq + [0, .5, 4], **c) + poil.chignon(nq + [0, .3, 4.5], [0, .6, .75], 2.9, genre="crepu")
        elif style == "crepu":
            M = poil.crepu(v, t, vis, ch, **c)
        else:
            raise KeyError(style)
    if e.chapeau is not None and len(M.f):
        M.x, cache = formes.sous_chapeau(M.x, e.tete, ch, **e.chapeau)
        M = M.garde(~cache[M.f].all(1))
    b = dict(r.get("barbe") or {})
    if b:
        M = M + poil.barbe(v, t, vis, ch, **b)
    return M


def _fougere(e: Essayage, c="r", graine=21) -> list:
    """La marque que laisse la foudre : une fougère pâle, du poignet au coude."""
    g = np.random.default_rng(graine)
    o, f = e.repos[RANG[f"lowerarm_{c}"]], e.repos[RANG[f"hand_{c}"]]
    L = float(np.linalg.norm(f - o))
    axe = unitaire(f - o)
    e1 = unitaire(np.cross(axe, [0, 1.0, 0]))                   # le dessus de l'avant-bras
    e2 = np.cross(axe, e1)
    x = e.vb[e.w[:NB_CORPS, [RANG[f"lowerarm_{c}"], RANG[f"lowerarm_twist_01_{c}"]]].sum(1) > 0.5]
    d = x - o
    h = d @ axe
    R = float(np.median(np.linalg.norm(d - h[:, None] * axe, axis=1)))
    sg = 1.0 if (e1 * [1.0 if c == "l" else -1.0, 0, 1.0]).sum() > 0 else -1.0
    ang = np.arctan2(d @ e2, sg * (d @ e1))
    a = cKDTree(np.column_stack([h, ang * R]))
    segs = ([], [])

    def branche(p, th, l, niveau):
        n = 9 if niveau == 0 else 5
        for i in range(n):
            th += g.normal(0, 0.16)
            q = p + l / n * np.array([np.cos(th), np.sin(th)])
            segs[niveau > 0].append((p, q))
            p = q
            if niveau < 3 and g.random() < 0.9:
                s = 1 if (i + niveau) % 2 else -1
                branche(p, th + s * g.uniform(0.55, 0.95), l * g.uniform(0.28, 0.42) * (1 - 0.5 * i / n), niveau + 1)

    branche(np.array([0.94 * L, 0.0]), np.pi, 0.82 * L, 0)

    def peau(p):
        k, i = a.query(p, k=4)
        w = 1 / (k + 0.1) ** 2
        return (x[i] * w[..., None]).sum(1) / w.sum(1, keepdims=True)

    r = []
    for s, ep in zip(segs, (0.13, 0.055)):
        P, Q = (peau(np.array([k[j] for k in s])) for j in (0, 1))
        l = np.linalg.norm(Q - P, axis=1)
        r.append(Traits(P, unitaire(Q - P), l * 1.1, (.43, .20, .135), ep, 0.62))
    return r


def _taches(e: Essayage) -> tuple:
    """Ce que le métier laisse sur les doigts."""
    pr, w = e.r.get("peau", {}), e.w[:NB_CORPS]
    r = []
    for nom, col, os in (("fusain", (.022, .021, .020), ("02", "03")), ("encre", (.018, .026, .075), ("03",)), ("farine", (.62, .58, .50), ("01", "02", "03"))):
        if pr.get(nom):
            k = w[:, [i for i, n in enumerate(NOMS) if n.split("_")[0] in ("thumb", "index", "middle", "ring", "pinky") and n.split("_")[1] in os]].sum(1)
            r.append((np.clip(k * 1.3, 0, 1), col, pr[nom]))
    return tuple(r)


def _bas(e: Essayage):
    """Sous une robe ou une jupe, des bas de laine : on ne voit jamais une jambe nue quand l'ourlet se soulève."""
    if not any(c.nom in ROBES for c in e.couches) or any(c.nom == "braies" for c in e.couches):
        return None
    j = e.w[:NB_CORPS, [RANG[f"{k}_{c}"] for k in ("thigh", "calf", "foot", "ball") for c in "lr"]].sum(1)
    return np.clip(j * 1.5, 0, 1), teinte((e.r.get("bas") or "cendre"))


def _traits(e: Essayage, g) -> tuple:
    """Poils peints : sourcils, barbe rase sous les mèches, petits cheveux à la lisière."""
    r, vis, v, t = e.r, e.vis, e.vb, e.at.t
    c, b, pr = dict(r.get("cheveux") or {}), dict(r.get("barbe") or {}), r.get("peau", {})
    nom = c.get("teinte", "brun")
    col = np.array(POILS[nom])
    s = np.array(POILS[r.get("sourcils", {}).get("teinte", nom)]) if r.get("sourcils") else col
    fonce = s * (0.55 if nom in ("blond", "roux", "chatain") else 0.85)
    L = [Traits(*poil.sourcils(vis, e.champ_tete, **{k: x for k, x in (r.get("sourcils") or {}).items() if k != "teinte"}, graine=g % 97, nombre=420), tuple(fonce), 0.034, 0.62)]
    bas = lambda p, n: np.column_stack([-0.03 * p[:, 0], np.full(len(p), -0.1), np.full(len(p), -1.0)])
    if b or pr.get("ombre_barbe"):
        k = pr.get("ombre_barbe", 1.0) if not b else 1.0
        L.append(Traits(*poil.duvet(v, t, np.clip(vis.barbe + vis.moustache, 0, 1), int((3000 if not b else 4200) * k), 0.16 if not b else min(0.9, 0.35 + 0.25 * b.get("longueur", 1)), bas, 13), tuple(col * 0.8), 0.022 if not b else 0.042, 0.45 if not b else 0.95))
    if c.get("style") not in ("", None) and not c.get("clair"):
        fr = np.where((vis.crane > 0.10) & (vis.crane < 0.80) & (v[:, 2] > vis.oeil[2] - 2), 1.0, 0.0)
        haut = np.array([0, vis.centre[1] + 4.0, e.vb[:, 2].max()])
        if (fr > 0).sum() > 12:
            L.append(Traits(*poil.duvet(v, t, fr, 1300, 0.9, lambda p, n: haut - p, 17), tuple(col), 0.030, 0.75))
    if c.get("style") == "crepu":
        L.append(Traits(*poil.duvet(v, t, vis.crane, 2600, 0.5, lambda p, n: np.random.default_rng(3).normal(size=p.shape), 19), tuple(col), 0.060, 0.9))
    if pr.get("couperose"):
        L.append(visage.couperose(e, pr["couperose"], g))
    if pr.get("fougere"):
        L += _fougere(e)
    return tuple(L)


def _poids_cheveux(e: Essayage, x):
    """Tête, puis cou et haut du dos pour ce qui descend plus bas."""
    w = _un_os(len(x), "head")
    z0, z1 = e.vis.menton[2] - 1.0, e.repos[RANG["neck_01"]][2] - 6.0
    k = np.clip((z0 - x[:, 2]) / (z0 - z1), 0, 1)[:, None]
    bas = e.peseur.pese(x, "epaules", 24)
    return w * (1 - k) + bas * k


# ---- yeux et dents --------------------------------------------------------------------------------------------------------------
def image_yeux(mh, T=1024) -> np.ndarray:
    """Atlas commun : huit iris peints (2 rangées de 4, 256 px) au-dessus, les dents CC0 au-dessous. Couleur sRGB."""
    img = np.zeros((T, T, 3), np.float32)
    n = T // 4
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(y, x)
    teint = [((.050, .022, .010), (.150, .068, .026)), ((.075, .046, .018), (.190, .125, .050)), ((.045, .062, .032), (.145, .165, .082)), ((.085, .098, .100), (.240, .265, .272)),
             ((.040, .080, .130), (.165, .255, .345)), ((.072, .034, .010), (.190, .104, .032)), ((.018, .009, .006), (.055, .030, .018)), ((.052, .070, .092), (.150, .185, .225))]
    for k, (c0, c1) in enumerate(teint):
        g = np.random.default_rng(60 + k)
        fib = sum(g.normal() * np.sin(a * f + g.uniform(0, 6.3) + 1.6 * np.sin(r * 9 + g.uniform(0, 6))) for f in g.integers(18, 95, 26))
        fib = fib / (np.abs(fib).max() + 1e-6)
        R, P = 0.335, 0.095                                  # bord de l'iris (30° de part et d'autre de l'axe), pupille
        u = np.clip((r - P) / (R - P), 0, 1)
        m = np.clip(0.52 + 0.62 * fib * np.sin(np.pi * np.clip(u * 1.05, 0, 1)) + 0.38 * np.exp(-((u - 0.22) / 0.12) ** 2) - 0.25 * u, 0, 1)[..., None]
        iris = np.array(c0) * (1 - m) + np.array(c1) * m
        iris *= (1 - 0.72 * np.clip((u - 0.80) / 0.2, 0, 1) ** 1.5)[..., None]
        pup = np.clip((r - P) / 0.018, 0, 1)[..., None]
        iris = iris * pup + 0.006 * (1 - pup)
        ven = gaussian(g, n, 1.1) * np.clip((r - 0.62) / 0.4, 0, 1)
        blanc = np.array([.60, .555, .52]) * (1 - np.array([0.03, 0.30, 0.34]) * np.clip(np.abs(ven)[..., None] * 1.1, 0, 1)) * (1 - 0.30 * np.clip((r - 0.55) / 0.45, 0, 1))[..., None]
        b = np.clip((r - R) / 0.030, 0, 1)[..., None]
        from .cuisson import srgb
        i, j = divmod(k, 4)
        img[i * n:(i + 1) * n, j * n:(j + 1) * n] = srgb(iris * (1 - b) + blanc * b)
    d = cv2.imread(str(Path(mh) / "teeth/teeth_base/teeth.png"), cv2.IMREAD_COLOR)[..., ::-1].astype(np.float32) / 255
    img[2 * n:] = cv2.resize(d, (T, 2 * n), interpolation=cv2.INTER_AREA) * 0.86
    return img


def gaussian(g, n, s):
    from scipy.ndimage import gaussian_filter
    b = gaussian_filter(g.normal(size=(n, n)), s) - gaussian_filter(g.normal(size=(n, n)), s * 5)
    b = np.exp(-(b / (0.10 * b.std())) ** 2)
    return gaussian_filter(b, 0.7)


def _oeil(centre, rayon, cellule, anneaux=(0, 5, 10, 16, 23, 31, 41, 53, 68, 86), seg=18, tourne=np.eye(3)):
    """Calotte d'œil tournée vers -Y, cornée légèrement bombée. Renvoie (v, n, uv, t)."""
    v, n, uv = [], [], []
    i, j = divmod(cellule, 4)
    for k, a in enumerate(np.radians(anneaux)):
        b = np.linspace(0, 2 * np.pi, seg, endpoint=False) if k else np.zeros(1)
        d = np.column_stack([np.sin(a) * np.cos(b), np.full(len(b), -np.cos(a)), np.sin(a) * np.sin(b)])
        r = rayon * (1 + 0.075 * np.exp(-(a / 0.38) ** 4))
        v.append(d * r); n.append(d)
        q = a / np.radians(90)                                 # 90° au bord de la cellule
        uv.append(np.column_stack([(j + 0.5 + 0.49 * q * np.cos(b)) / 4, 1 - (i + 0.5 - 0.49 * q * np.sin(b)) / 4]))
    t = [(0, 1 + (s + 1) % seg, 1 + s) for s in range(seg)]
    for k in range(1, len(anneaux) - 1):
        o = 1 + (k - 1) * seg
        for s in range(seg):
            a, b = o + s, o + (s + 1) % seg
            t += [(a, b, b + seg), (a, b + seg, a + seg)]
    v, n, t = np.concatenate(v), np.concatenate(n), np.array(t)
    f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    if (f * v[t].mean(1)).sum() < 0:
        t = t[:, ::-1]
    return v @ tourne.T + centre, n @ tourne.T, np.concatenate(uv), t


def _yeux(e: Essayage, formes_v: dict[str, np.ndarray]) -> tuple[Morceau, list]:
    a = lire(e.at.mh / "eyes/high-poly/high-poly.mhclo")
    p = a.pose(e.v)
    cel = IRIS[e.r.get("yeux", "brun")]
    M, boules = None, []
    from .squelette import rot_axe
    for s in (1, -1):
        q = p[p[:, 0] * s > 0]
        A = np.column_stack([2 * q, np.ones(len(q))])
        x = np.linalg.lstsq(A, (q ** 2).sum(1), rcond=None)[0]
        c, R = x[:3], float(np.sqrt(x[3] + x[:3] @ x[:3]))
        R = float(np.percentile(np.linalg.norm(q - c, axis=1), 50))
        boules.append((c, R))
        f = lambda m=np.eye(3): _oeil(c, R * 0.985, cel, tourne=m)
        v, n, uv, t = f()
        col = np.column_stack([np.ones(len(v)), np.clip(1 - 0.55 * np.clip((v[:, 2] - c[2]) / R * 1.4 - 0.25, 0, 1), 0, 1), np.zeros(len(v)), np.ones(len(v))])
        fm = {}
        for nom, axe, ang in (("regard_gauche", (0, 0, 1), 24), ("regard_droite", (0, 0, 1), -24), ("regard_haut", (1, 0, 0), -16), ("regard_bas", (1, 0, 0), 20)):
            fm[nom] = f(rot_axe(axe, np.radians(ang)))[0] - v
        m = Morceau(v, n, uv, uv * 0, col, _un_os(len(v), "head"), t, fm)
        M = m if M is None else M + m
    # dents : gencives et deux rangées, très allégées
    d = lire(e.at.mh / "teeth/teeth_base/teeth_base.mhclo")
    x = d.pose(e.v)
    k = np.stack([d.f, d.fuv], -1).reshape(-1, 2)
    u, inv = np.unique(k, axis=0, return_inverse=True)
    inv = inv.reshape(-1, 4)
    t = np.concatenate([inv[:, [0, 1, 2]], inv[:, [0, 2, 3]]])
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
    pv, pn = x[u[:, 0]], normales(x, triangles(d.f))[u[:, 0]]
    t = simplifie(pv, pn, np.full(3, 0.2), t, 0.06, 420)
    uv = d.vt[u[:, 1]] * [1, 0.5]
    fm = {nom: (d.pose(w) - x)[u[:, 0]] for nom, w in formes_v.items()}
    col = np.column_stack([np.zeros(len(pv)), np.full(len(pv), 0.55), np.ones(len(pv)), np.ones(len(pv))])
    return M + Morceau(pv, pn, uv, uv * 0, col, _un_os(len(pv), "head"), t, fm).compact(), boules


def _finesse(e: Essayage) -> np.ndarray:
    """Part de l'image de peau que mérite chaque sommet : 1 pour le visage et presque autant pour les mains."""
    w = e.w[:NB_CORPS]
    som = lambda *noms: w[:, [i for i, n in enumerate(NOMS) if n.split("_")[0] in noms]].sum(1)
    r = 0.5 + 0.5 * som("head") + 0.42 * som("hand", "thumb", "index", "middle", "ring", "pinky") + 0.22 * som("neck") - 0.2 * som("thigh", "calf", "foot", "ball")
    return np.where(e.at.bouche, 0.3, r)


# ---- tout ensemble ----------------------------------------------------------------------------------------------------------------
def graine_de(r: dict) -> int:
    return int.from_bytes(r["id"].encode()[:4].ljust(4, b"x"), "little") % 100000


def expressions(e: Essayage) -> dict:
    """Les points du corps dans chaque expression du visage : l'écart entre deux habillages du même corps."""
    at, formes_v = e.at, {}
    for nom, unites in EXPRESSIONS.items():
        bons = {k: x for k, x in unites.items() if (at.base.dossier / f"targets/expression/units/caucasian/{k}.target.gz").exists()}
        c2 = object.__new__(Corps)
        c2.__dict__.update(e.corps.__dict__)
        c2.v = e.corps.v + e.corps.deplacements(bons)
        tete = e.w[:, RANG["head"]] + e.w[:, RANG["neck_01"]] > 0.05
        v2 = e.v.copy()
        d = c2.v - e.corps.v                                    # la tête ne fait que se déplacer et s'étirer un peu : même transformation que le corps
        v2[tete] += d[tete]
        formes_v[nom] = v2
    return formes_v


def chevelure(e: Essayage, formes_v: dict) -> Morceau:
    """Cheveux, barbe, sourcils et cils. `e.jour_vu` et `e.champ_tete` doivent être prêts."""
    traits = {k: x for k, x in (e.r.get("sourcils") or {}).items() if k != "teinte"}
    m = _poils(e) + poil.sourcils_meches(e.vis, e.champ_tete, **traits, graine=graine_de(e.r) % 89)
    c = np.column_stack([m.nuance, poil.lumiere(m), np.ones(len(m.x)), np.ones(len(m.x))])
    M = Morceau(m.x, m.n, np.column_stack([m.uv[:, 0], 1 - m.uv[:, 1]]), np.column_stack([m.bout, m.bout * 0]), c, _poids_cheveux(e, m.x), triangles(m.f), visage.mimique(e, m.x, formes_v))
    return M + visage.cils(e, formes_v)


def fabrique(at: Atelier, r: dict, T=2048, journal=None) -> Habitant:
    import time
    t0 = time.time()
    dit = (lambda *a: journal(f"{r['id']} {time.time() - t0:5.1f} s", *a)) if journal else (lambda *a: None)
    e = Essayage(at, r)
    dit("habillé", len(e.couches), "pièces")
    g = graine_de(r)
    jour, vu = eclaire(e.couches, e.vb, at.t)
    e.jour_vu = vu
    vb, cache_ = cache(e.couches, e.vb, at.t, e.w[:NB_CORPS], e.repos)
    e.champ_tete = Champ(e.tete.min(0) - 3, e.tete.max(0) + 3, 0.35).solide(e.vb, at.f)
    dit("éclairé")
    formes_v = expressions(e)
    vues = allege(e.couches)
    M_et, A_et = cuit_etoffes(vues, T=T, graine=g, salissure=r.get("salissure", 1.0), usure=Usure(e, g))
    dit("étoffes", len(M_et.t), "triangles,", round(A_et.echelle, 1), "px/cm")
    M_ga = e.mercier.morceau(e.couches, {i: p[3] for i, p in vues.items()})
    dit("garnitures", 0 if M_ga is None else len(M_ga.t), "triangles")
    # peau visible
    jambes = e.w[:NB_CORPS, [RANG[f"{k}_{c}"] for k in ("thigh", "calf") for c in "lr"]].sum(1) > 0.5
    pantalon = any(c.nom == "braies" for c in e.couches)        # une robe se soulève, un pantalon dans des bottes ne montre rien
    g1, g2 = proche(e.vb, vu, 2.6), proche(e.vb, vu, 12.0) & jambes & (not pantalon)
    gorge = e.w[:NB_CORPS, [RANG[k] for k in ("neck_01", "spine_03", "clavicle_l", "clavicle_r")]].sum(1) > 0.5
    g3 = proche(e.vb, vu, 5.0) & gorge                          # le regard plonge dans une encolure
    garde_v = (g1 | g2 | g3) & (e.vb[:, 2] > e.pied_cache) & ~cache_
    lev = at.bouche & (e.w[:NB_CORPS, RANG["head"]] > 0.5)
    garde = (garde_v[at.f].any(1)) | lev[at.f].all(1)
    n = normales(e.vb, at.t)
    vis = e.vis
    b = r.get("barbe") or {}
    joue = np.exp(-(((np.abs(e.vb[:, 0]) - 4.4) / 2.0) ** 2 + ((e.vb[:, 2] - vis.nez[2] - 0.4) / 1.9) ** 2)) * (e.vb[:, 1] < vis.centre[1] - 3)
    nez = np.exp(-((e.vb - (vis.nez + [0, 0, 1.0])) ** 2).sum(1) / 2.6)
    rouge = (0.75 * joue + 0.9 * nez) * r.get("rougeur", 0.45)
    pr = r.get("peau", {})
    pe = Peinture(vis.crane * (0.0 if (r.get("cheveux") or {}).get("style") == "tresses" else 1.0) * (0.35 if (r.get("cheveux") or {}).get("clair") else 1.0), np.clip(vis.barbe + vis.moustache, 0, 1),
                  POILS[(r.get("cheveux") or {}).get("teinte", "brun")], force_barbe=min(0.62, 0.25 + 0.2 * b.get("longueur", 0)) if b else 0.6 * pr.get("ombre_barbe", 0.0), traits=_traits(e, g), taches=_taches(e),
                  hale=pr.get("hale", 0.15), sale=pr.get("sale", 0.06), bas=_bas(e), grains=visage.grains(e, g), rides=visage.rides(e, g), paupieres=visage.paupieres(e),
                  finesse=_finesse(e), mains=mains.peint(e, g))
    coins, uv, t, A_p = cuit_peau(e.vb, n, at.f, at.fuv, at.base.vt, garde, at.image_peau(pr.get("image", "young_caucasian_male")), pe, jour, graine=g, rouge=rouge)
    px = uv * [1024, 2048]
    a, b2 = t[:, 0], t[:, 1]
    grain = 3.2 * float(np.median(np.linalg.norm(px[a] - px[b2], axis=1) / np.maximum(np.linalg.norm(e.vb[coins[a]] - e.vb[coins[b2]], axis=1), 1e-3)))    # pixels par carreau de pores
    face = e.w[coins, RANG["head"]] > 0.6
    t1 = simplifie(e.vb[coins], n[coins], np.full(3, 0.35), t[face[t].all(1)], 0.012)
    t2 = simplifie(e.vb[coins], n[coins], np.full(3, 0.35), t[~face[t].all(1)], 0.05)
    t = np.concatenate([t1, t2])
    fm = {nom: (w[:NB_CORPS] - e.vb)[coins] for nom, w in formes_v.items()}
    M_p = Morceau(vb[coins], n[coins], uv, uv * [1024 / grain, 2048 / grain], np.column_stack([np.ones(len(coins)), jour[coins], np.zeros(len(coins)), np.ones(len(coins))]),
                  e.w[:NB_CORPS][coins], t, fm).compact()
    dit("peau", len(M_p.t), "triangles")
    M_c = chevelure(e, formes_v)
    M_y, boules = _yeux(e, formes_v)
    dit("poils", len(M_c.t), "yeux", len(M_y.t))
    h = Habitant(r["id"], e.car, dict(etoffe=M_et, peau=M_p, poils=M_c, yeux=M_y, **({"garnitures": M_ga} if M_ga is not None else {})), dict(etoffe=A_et, peau=A_p), POILS[(r.get("cheveux") or {}).get("teinte", "brun")],
                 dict(hauteur=float(e.vb[:, 2].max()), oeil=e.vis.oeil.tolist(), secondes=round(time.time() - t0, 1)))
    return h

