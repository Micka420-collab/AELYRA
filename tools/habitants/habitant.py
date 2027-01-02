"""De la recette à l'habitant : corps, vêtements, cheveux, yeux, poids et textures, prêts pour le jeu.

Une recette (`habitants.json`) tient en quelques lignes ; la même recette redonne toujours le même habitant.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.spatial import cKDTree

from . import cheveux as poil
from . import formes, vestiaire
from .accessoires import lire
from .champ import Champ, normales, triangles
from .corps import NB_CORPS, Base, Corps, Silhouette
from .cuisson import Atlas, Peinture, Traits, cuit_etoffes, cuit_peau, hexa
from .dessous import ROBES, cache
from .etoffe import CUIR, LAINE, LIN, TOILE_CIREE, TRICOT
from .maille import Couche, Morceau, de_coque, de_vetement, eclaire, proche, simplifie
from .mesures import Mesures
from .squelette import ETOFFE, NOMS, RANG, Carrure, poids_pans, unitaire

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
    from scipy.sparse import coo_matrix
    n = len(w)
    a = np.concatenate([ts[:, [0, 1]], ts[:, [1, 2]], ts[:, [2, 0]]])
    a = np.concatenate([a, a[:, ::-1]])
    m = coo_matrix((np.ones(len(a)), (a[:, 0], a[:, 1])), shape=(n, n)).tocsr()
    d = np.maximum(np.asarray(m.sum(1)).ravel(), 1)
    for _ in range(tours):
        w = 0.5 * w + 0.5 * (m @ w) / d[:, None]
    return w


def _deplie(c: Couche, champ, tours=60, ecart=0.25):
    """Un pli qui s'est retourné (l'envers du tissu passe devant) est détendu jusqu'à ce que l'endroit revienne dessus."""
    from scipy.sparse import coo_matrix
    n = len(c.x)
    a = np.concatenate([c.ts[:, [0, 1]], c.ts[:, [1, 2]], c.ts[:, [2, 0]]])
    m = coo_matrix((np.ones(2 * len(a)), (np.r_[a[:, 0], a[:, 1]], np.r_[a[:, 1], a[:, 0]])), shape=(n, n)).tocsr()
    m.data[:] = 1.0
    d = np.maximum(np.asarray(m.sum(1)).ravel(), 1)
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
    from scipy.sparse import coo_matrix
    n = len(c.x)
    a = np.concatenate([c.ts[:, [0, 1]], c.ts[:, [1, 2]], c.ts[:, [2, 0]]])
    m = coo_matrix((np.ones(2 * len(a)), (np.r_[a[:, 0], a[:, 1]], np.r_[a[:, 1], a[:, 0]])), shape=(n, n)).tocsr()
    m.data[:] = 1.0
    d = np.maximum(np.asarray(m.sum(1)).ravel(), 1)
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

    def _torse_lisse(self, tours=14):
        """Le tissu tombe sur un torse sans détail : on lisse le buste en gardant son volume."""
        from scipy.sparse import coo_matrix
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
        self.champ.feuille(c.x, c.ts, c.epais if ep is None else ep)
        return c

    def _coque(self, g, style, w=None, zone="tout", lisse=4, feuille=True, **k):
        c = de_coque(g, **style, **k)
        c.os = w if w is not None else _lisse_poids(c.ts, self.peseur.pese(c.x, zone, 16), lisse)
        self.couches.append(c)
        if feuille:
            self.champ.feuille(c.x, c.ts, 0.05)
        return c

    # pièces ------------------------------------------------------------------------------------
    def _bottes(self, p):
        st = self._style(p, "cuir", "brou")
        d, s = formes.chausse(self.m, self.at.f, **p)
        sem = dict(st, teinte=tuple(0.55 * x for x in st["teinte"]))
        self.pied_cache = float(d.x[:, 2].max()) - 2.5          # plus rien du pied ne se voit
        self.m.enfile("l", d.x); self.m.enfile("r", d.miroir().x)
        for a, b in ((d, s), (d.miroir(), s.miroir())):
            self._coque(a, st, zone="jambe_l" if a.x[:, 0].mean() > 0 else "jambe_r")
            self._coque(b, sem, zone="jambe_l" if b.x[:, 0].mean() > 0 else "jambe_r", feuille=False)

    _chaussures = _bottes

    def _haut(self, p, nom, etoffe, couleur, pan):
        st = self._style(p, etoffe, couleur)
        z = lambda n: n if n.startswith("manche") else "tronc"
        return self._pose(vestiaire.haut(self.m, self.champ, nom=nom, matiere=MATIERES[st["etoffe"]], **p), st, z, pan=pan)

    def _chemise(self, p):
        p.setdefault("bas", self.z("thigh_l", -4)); p.setdefault("pas", 1.1)
        self._haut(p, "chemise", "lin", "ecru", p["bas"] < self.z("thigh_l", -8))

    def _tunique(self, p):
        p.setdefault("bas", self.z("thigh_l", -20)); p.setdefault("pas", 1.1); p.setdefault("ceinture", 2.0)
        self._haut(p, "tunique", "lin", "guede", True)

    def _robe(self, p):
        p.setdefault("bas", self.z("foot_l", 8)); p.setdefault("pas", 1.3); p.setdefault("evase", 16); p.setdefault("aisance", 18); p.setdefault("ceinture", 2.0); p.setdefault("encolure", (10, 8, 2))
        self._haut(p, "robe", "lin", "ocre", True)

    def _manteau(self, p):
        for k, x in dict(pas=1.3, ouvert=True, aisance=32, bas=self.z("calf_l", 6), evase=10, epaule=4.5, encolure=(9.5, 9, 1.5), large_manche=8, poignet=None).items():
            p.setdefault(k, x)
        self._haut(p, "manteau", "laine", "ardoise", True)

    def _gilet(self, p):
        for k, x in dict(pas=1.0, sans_manche=True, ouvert=True, aisance=22, evase=2, epaule=-2.2, aisselle=5.0, encolure=(8.0, 9, 1.5), bas=self.z("thigh_l", 3)).items():
            p.setdefault(k, x)
        self._haut(p, "gilet", "laine", "rouille", False)

    def _braies(self, p):
        st = self._style(p, "lin", "brou")
        p.setdefault("pas", 1.1)
        serre = p.get("serre_bas")
        g = vestiaire.braies(self.m, self.champ, matiere=MATIERES[st["etoffe"]], **p)
        self._pose(g, st, lambda n: "jambe_" + n[-1], retouche=(lambda c: _defroisse(c, self.champ, 9.0)) if serre else None)

    def _jupe(self, p):
        st = self._style(p, "lin", "garance")
        p.setdefault("pas", 1.2)
        self._pose(vestiaire.jupe(self.m, self.champ, matiere=MATIERES[st["etoffe"]], **p), st, lambda n: "tronc", pan=True)

    def _tablier(self, p):
        st = self._style(p, "toile", "creme")
        p.setdefault("pas", 1.1)
        self._pose(vestiaire.tablier(self.m, self.champ, **p), st, lambda n: "tronc", pan=True)
        g = formes.liens(self.m, self.champ, self.m.taille() - 0.6 if p.get("z_haut") is None else p["z_haut"] - 1.1)
        c = self._coque(g, dict(st, motif="", fente=0), zone="tronc", lisse=4, feuille=False)
        c.os = _lisse_poids(c.ts, self.peseur.pans(c.x, c.os), 12)

    def _chale(self, p):
        st = dict(self._style(p, "laine", "garance"), bas_seul=False)
        self._pose(vestiaire.chale(self.m, self.champ, **p), st, lambda n: "epaules")

    def _pelerine(self, p):
        st = dict(self._style(p, "laine", "mousse"), bas_seul=False)
        self._pose(vestiaire.pelerine(self.m, self.champ, **p), st, lambda n: "epaules")

    def _fichu(self, p):
        st = dict(self._style(p, "lin", "garance"), bas_seul=False)
        g = vestiaire.coiffe(self.tete, self.champ, **p)
        c = de_vetement(g, **st)
        c.os = _un_os(len(c.x), "head")
        self.couches.append(c)
        self.champ.feuille(c.x, c.ts, 0.2)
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
        self._coque(formes.echarpe(self.m, self.champ, **p), st, zone="epaules", lisse=10)

    def _ceinturon(self, p):
        st = self._style(p, "cuir", "tourbe")
        c = self._coque(formes.ceinturon(self.m, self.champ, self.m.taille() + p.pop("z", 0.0), **p), st, zone="tronc", lisse=14)
        c.metal = tuple(i for i in np.unique(c.ilot) if i != c.ilot[0])

    def _longe(self, p):
        st = self._style(p, "corde", "chaume")
        g = formes.longe(self.m, self.champ, self.m.taille() + p.pop("z", 0.0), **p)
        c = self._coque(g, st, zone="tronc", lisse=6, feuille=False)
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
        g = formes.sacoche(self.m, self.champ, self.m.taille() + p.pop("z", 0.0), **p)
        c = de_coque(g)
        h = c.x[c.x[:, 2] > c.x[:, 2].max() - 2].mean(0)[None]
        w = self.peseur.pans(np.array([[h[0, 0], h[0, 1], h[0, 2] - 12]]), self.peseur.pese(h, "tronc", 24))
        self._coque(g, st, w=np.repeat(0.35 * w + 0.65 * self.peseur.pese(h, "tronc", 24), len(c.x), 0))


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
    L = [Traits(*poil.sourcils(vis, e.champ_tete, **{k: x for k, x in (r.get("sourcils") or {}).items() if k != "teinte"}, graine=g % 97), tuple(fonce), 0.045, 0.95)]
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


def _cils(e: Essayage, formes_v) -> Morceau:
    """Cils, plus courts chez les hommes, les enfants et les anciens."""
    co = e.r["corps"]
    f = 1.0 - 0.50 * co.get("sexe", 0) - 0.25 * (e.r["carrure"] == "enfant") - 0.25 * (co.get("age", .5) > .8)
    a = lire(e.at.mh / "eyelashes/eyelashes02/eyelashes02.mhclo")
    x = a.pose(e.v)
    k = np.stack([a.f, a.fuv], -1).reshape(-1, 2)
    u, inv = np.unique(k, axis=0, return_inverse=True)
    inv = inv.reshape(-1, 4)
    t = np.concatenate([inv[:, [0, 1, 2]], inv[:, [0, 2, 3]]])
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
    v = x[u[:, 0]]
    uv = a.vt[u[:, 1]] * [0.25, 1 - poil.V_MECHES]
    n = np.tile([0, -0.9, 0.43], (len(v), 1))
    loin = np.clip(e.champ_tete.lit(v), 0, 2.0)
    v = v - (loin * (1 - max(f, 0.35)))[:, None] * e.champ_tete.pente(v)
    return Morceau(v, n, uv, uv * 0, np.tile([0.0, 0.0, 0.0, 1.0], (len(v), 1)), _un_os(len(v), "head"), t, {nom: (a.pose(w) - x)[u[:, 0]] for nom, w in formes_v.items()})


# ---- tout ensemble ----------------------------------------------------------------------------------------------------------------
def fabrique(at: Atelier, r: dict, T=2048, journal=None) -> Habitant:
    import time
    t0 = time.time()
    dit = (lambda *a: journal(f"{r['id']} {time.time() - t0:5.1f} s", *a)) if journal else (lambda *a: None)
    e = Essayage(at, r)
    dit("habillé", len(e.couches), "pièces")
    g = int.from_bytes(r["id"].encode()[:4].ljust(4, b"x"), "little") % 100000
    jour, vu = eclaire(e.couches, e.vb, at.t)
    e.jour_vu = vu
    vb, cache_ = cache(e.couches, e.vb, at.t, e.w[:NB_CORPS], e.repos)
    e.champ_tete = Champ(e.tete.min(0) - 3, e.tete.max(0) + 3, 0.35).solide(e.vb, at.f)
    dit("éclairé")
    # expressions : l'écart entre deux habillages du même corps
    formes_v = {}
    for nom, unites in EXPRESSIONS.items():
        bons = {k: x for k, x in unites.items() if (at.base.dossier / f"targets/expression/units/caucasian/{k}.target.gz").exists()}
        c2 = object.__new__(Corps)
        c2.__dict__.update(e.corps.__dict__)
        c2.v = e.corps.v + e.corps.deplacements(bons)
        tete = e.w[:, RANG["head"]] + e.w[:, RANG["neck_01"]] > 0.05
        v2 = e.v.copy()
        # la tête ne fait que se déplacer et s'étirer un peu : on suit la même transformation que le corps
        d = c2.v - e.corps.v
        v2[tete] += d[tete]
        formes_v[nom] = v2
    M_et, A_et = cuit_etoffes(e.couches, T=T, graine=g, salissure=r.get("salissure", 1.0))
    dit("étoffes", len(M_et.t), "triangles,", round(A_et.echelle, 1), "px/cm")
    # peau visible
    jambes = e.w[:NB_CORPS, [RANG[f"{k}_{c}"] for k in ("thigh", "calf") for c in "lr"]].sum(1) > 0.5
    g1, g2 = proche(e.vb, vu, 2.6), proche(e.vb, vu, 12.0) & jambes
    garde_v = (g1 | g2) & (e.vb[:, 2] > e.pied_cache) & ~cache_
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
                  hale=pr.get("hale", 0.15), sale=pr.get("sale", 0.06), bas=_bas(e))
    coins, uv, t, A_p = cuit_peau(e.vb, n, at.f, at.fuv, at.base.vt, garde, at.image_peau(pr.get("image", "young_caucasian_male")), pe, jour, graine=g, rouge=rouge)
    px = uv * [1024, 2048]
    a, b2 = t[:, 0], t[:, 1]
    grain = 3.2 * float(np.median(np.linalg.norm(px[a] - px[b2], axis=1) / np.maximum(np.linalg.norm(e.vb[coins[a]] - e.vb[coins[b2]], axis=1), 1e-3)))    # pixels par carreau de pores
    visage = e.w[coins, RANG["head"]] > 0.6
    t1 = simplifie(e.vb[coins], n[coins], np.full(3, 0.35), t[visage[t].all(1)], 0.012)
    t2 = simplifie(e.vb[coins], n[coins], np.full(3, 0.35), t[~visage[t].all(1)], 0.05)
    t = np.concatenate([t1, t2])
    fm = {nom: (w[:NB_CORPS] - e.vb)[coins] for nom, w in formes_v.items()}
    M_p = Morceau(vb[coins], n[coins], uv, uv * [1024 / grain, 2048 / grain], np.column_stack([np.ones(len(coins)), jour[coins], np.zeros(len(coins)), np.ones(len(coins))]),
                  e.w[:NB_CORPS][coins], t, fm).compact()
    dit("peau", len(M_p.t), "triangles")
    m = _poils(e)
    tt = triangles(m.f)
    c = np.column_stack([m.nuance, m.bout, np.ones(len(m.x)), np.ones(len(m.x))])
    M_c = Morceau(m.x, m.n, np.column_stack([m.uv[:, 0], 1 - m.uv[:, 1]]), m.uv * 0, c, _poids_cheveux(e, m.x), tt, {})
    M_c = M_c + _cils(e, formes_v)
    M_y, boules = _yeux(e, formes_v)
    dit("poils", len(M_c.t), "yeux", len(M_y.t))
    h = Habitant(r["id"], e.car, dict(etoffe=M_et, peau=M_p, poils=M_c, yeux=M_y), dict(etoffe=A_et, peau=A_p), POILS[(r.get("cheveux") or {}).get("teinte", "brun")],
                 dict(hauteur=float(e.vb[:, 2].max()), oeil=e.vis.oeil.tolist(), secondes=round(time.time() - t0, 1)))
    return h

