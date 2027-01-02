"""Cuit une scène pour Unreal : chaque rôle, la voile, ses lanternes, les cordes, les objets, la vapeur et les caméras, image par image.

    python tools/scenes/cuire.py <fiche.json> <corps> <voile.npz> <sortie> [--parts 4] [--seulement héros,Vadrille]

<corps> contient un .npz par corps : ses os et leurs places au repos. <sortie> reçoit gestes/*.gst et cuisson.json.
Changer un corps, un repère ou un instant demande seulement de recuire : rien n'est retouché à la main.

Repère écrit : celui d'Unreal, en centimètres. X est, Y sud, Z en haut, planches à zéro ; un corps regarde vers X.
Un os n'a pas de rotation au repos. Sa place au repos est dans cuisson.json ; sa rotation, à chaque image, est celle de son parent vers lui.

Les fichiers .gst sont décrits dans gst.py.
"""
from __future__ import annotations

import argparse
import json
import math
from multiprocessing import get_context
from pathlib import Path
import sys
import unicodedata

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arrivee  # noqa: E402
import cameras  # noqa: E402
import menus  # noqa: E402
import tenues  # noqa: E402
from acteur import Acteur, rampe, rz  # noqa: E402
from gst import CM, IPS, ecrire, quaternions, relire, rotations  # noqa: E402,F401

DOIGTS = ("thumb", "index", "middle", "ring", "pinky")
PARENTS = {"pelvis": "root", "spine_01": "pelvis", "spine_02": "spine_01", "spine_03": "spine_02", "neck_01": "spine_03", "head": "neck_01"}
for _c in "rl":
    PARENTS |= {f"clavicle_{_c}": "spine_03", f"upperarm_{_c}": f"clavicle_{_c}", f"lowerarm_{_c}": f"upperarm_{_c}", f"hand_{_c}": f"lowerarm_{_c}", f"thigh_{_c}": "pelvis", f"calf_{_c}": f"thigh_{_c}", f"foot_{_c}": f"calf_{_c}", f"ball_{_c}": f"foot_{_c}", f"oeil_{_c}": "head"}
    for _d in DOIGTS:
        PARENTS |= {f"{_d}_01_{_c}": f"hand_{_c}", f"{_d}_02_{_c}": f"{_d}_01_{_c}", f"{_d}_03_{_c}": f"{_d}_02_{_c}"}
# Ce que l'objectif fait de chaque plan : son ouverture. Un portrait détache le visage ; un plan de foule garde tout.
OUVERTURE = {"s01a": 4., "s01b": 2.8, "s02": 5.6, "s04": 8., "s05": 8., "s06": 4., "s08c": 4., "s09": 4., "s10": 2.8, "s11": 2.8, "s12": 8.}
CAPTEUR = 24.89            # largeur du capteur, en millimètres (Super 35)
FORMAT = 2.388


def propre(nom):
    """Un nom pour Unreal : minuscules sans accent, soulignés."""
    s = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    return "".join(c if c.isalnum() else "_" for c in s)


# ---- les rôles
_etat = {}


def _ouvrir(fiche, corps, suivi):
    _etat["sc"] = arrivee.Scene(json.loads(Path(fiche).read_text("utf-8")), suivi=suivi)
    _etat["corps"], _etat["acteurs"] = Path(corps), {}


def acteur(nom):
    a = _etat["acteurs"]
    if nom not in a:
        z = np.load(_etat["corps"] / f"{nom.replace(' ', '_')}.npz", allow_pickle=False)
        a[nom] = Acteur({str(o): v.astype(float) for o, v in zip(z["os"], z["j"])})
        a[nom].noms = [str(o) for o in z["os"]]
    return a[nom]


def cuire_role(nom):
    """Toutes les images d'un rôle. Un rôle qui s'en va garde sa dernière pose : plus personne ne le voit."""
    sc = _etat["sc"]
    co, jeu, fin = sc.roles[nom]
    a = acteur(co)
    n = int(sc.f["duree"] * IPS) + 1
    noms = ["root"] + a.noms
    R, X = np.zeros((n, len(noms), 3, 3)), np.zeros((n, len(noms), 3))
    vis = np.zeros((n, len(tenues.EXPRESSIONS) + 1))
    objets, tient, pire = {}, [()] * n, 0.
    for k in range(n):
        t = k / IPS
        if fin and t > fin - 1 / IPS:
            t = fin - 1 / IPS
        p, o = jeu(t)
        r, x, manque = a.jouer(p)
        pire = max(pire, *manque.values()) if manque else pire
        R[k, 0], X[k, 0] = rz(p.get("cap", 0)), np.asarray(p.get("ici", (0, 0, 0)), float)
        for i, q in enumerate(a.noms, 1):
            R[k, i], X[k, i] = r[q], x[q]
        v = tenues.visage(p, t, sc.fin)
        vis[k] = [v[e] for e in tenues.EXPRESSIONS] + [tenues.pli(t) if nom == "héros" else 0.]
        if not (fin and k / IPS >= fin):
            for cle, q in o.items():
                m, B, ou = tenues.placer(sc, a, r, x, q, t)
                objets.setdefault((cle, m), {})[k] = (B, ou)
            tient[k] = tenues.prises(a, p, r, x)
    ip = [0] + [noms.index(PARENTS[q]) for q in a.noms]
    Rp, Xp = R[:, ip], X[:, ip]
    local = np.einsum("nkji,nkjl->nkil", Rp, R)
    local[:, 0] = R[:, 0]
    place = np.einsum("nkji,nkj->nki", Rp, X - Xp)
    repos = np.array([np.zeros(3)] + [a.j[q] for q in a.noms])
    repos_local = repos - repos[ip]
    ecart = np.linalg.norm(place[:, 1:] - repos_local[1:], axis=-1).max(0)
    libres = [noms[i + 1] for i in np.flatnonzero(ecart > 4e-4)]
    places = {"root": X[:, 0], **{q: place[:, noms.index(q)] for q in libres}}
    return dict(nom=nom, corps=co, fin=fin, os=noms, q=quaternions(local), places=places, libres=libres, objets=objets, tient=tient, manque=pire,
                courbes={e: vis[:, i] for i, e in enumerate((*tenues.EXPRESSIONS, "pli")) if vis[:, i].max() > .002})


# ---- la voile
def reperes(p, du, dv):
    """Axes d'un bout d'étoffe, d'après ses deux directions."""
    n = np.cross(du, dv)
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
    b = dv / (np.linalg.norm(dv, axis=-1, keepdims=True) + 1e-12) + 0
    a = du / (np.linalg.norm(du, axis=-1, keepdims=True) + 1e-12)
    m = a + np.cross(b, n)                        # ni l'une ni l'autre ne l'emporte
    m /= np.linalg.norm(m, axis=-1, keepdims=True) + 1e-12
    return np.stack([m, np.cross(n, m), n], -1)


class Voile:
    """La toile simulée, portée par une grille d'os. Au repos elle est à plat, debout, à sa place finale."""

    def __init__(self, chemin, sol, pas=2):
        z = np.load(chemin)
        g = lambda k: z[k].astype(float) * [1, -1, 1] - [0, 0, sol]
        self.toile, self.accroche, self.lanterne, self.pic, self.ecoute = g("toile"), g("accroche"), g("lanterne"), g("pic"), g("ecoute")
        self.ouverte = z["ouverte"].astype(float)
        self.boucles = z["cargues"].astype(float) * [1, -1, 1, 1, 1] - [0, 0, sol, 0, 0]
        self.colonnes = z["colonnes"]
        self.places, pa = z["places"], z["patron"].astype(float)
        self.ni, self.nj = pa.shape[:2]
        self.ci, self.cj = np.arange(0, self.ni, pas), np.arange(0, self.nj, pas)
        u, v = pa[..., 0] - pa[..., 0].mean(), pa[..., 1]
        self.repos = np.stack([-158 + 0 * u, 14.2 - u, 5.5 + v - v.min()], -1)       # dans le plan nord-sud, l'encre vers l'est
        self.uv = np.stack([1 - (pa[..., 0] - pa[..., 0].min()) / np.ptp(pa[..., 0]), 1 - (pa[..., 1] - pa[..., 1].min()) / np.ptp(pa[..., 1])], -1)
        self.noms = [f"v_{i:02d}_{j:02d}" for i in self.ci for j in self.cj]
        self.fixe = self._axes(self.repos[None])[0]

    def _axes(self, g):
        du, dv = np.gradient(g, axis=2), np.gradient(g, axis=1)
        return reperes(g, du, dv)[:, self.ci][:, :, self.cj]

    def os(self):
        return self.repos[np.ix_(self.ci, self.cj)].reshape(-1, 3)

    def cuire(self, images):
        g = self.toile[images]
        r = np.einsum("nijab,ijcb->nijac", self._axes(g), self.fixe)
        return r.reshape(len(images), -1, 3, 3), g[:, self.ci][:, :, self.cj].reshape(len(images), -1, 3)

    def poids(self, ni, nj):
        """Quatre os par point d'une grille plus fine : indices et poids."""
        a, b = np.linspace(0, len(self.ci) - 1, ni), np.linspace(0, len(self.cj) - 1, nj)
        i, j = np.minimum(a.astype(int), len(self.ci) - 2), np.minimum(b.astype(int), len(self.cj) - 2)
        s, t = (a - i)[:, None], (b - j)[None]
        s, t = s * s * (3 - 2 * s), t * t * (3 - 2 * t)          # chaque os garde son voisinage : pas de pli au passage
        k = (i[:, None] * len(self.cj) + j[None])
        return np.stack([k, k + 1, k + len(self.cj), k + len(self.cj) + 1], -1).reshape(-1, 4), np.stack([(1 - s) * (1 - t), (1 - s) * t, s * (1 - t), s * t], -1).reshape(-1, 4)


# ---- cordes, objets, lanternes
def tuteur(p):
    """Axes le long d'une ligne [n, 3] : x suit la ligne, et la torsion ne saute jamais."""
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-12
    r = np.zeros((len(p), 3, 3))
    z = np.array([0, 0, 1.]) if abs(d[0, 2]) < .9 else np.array([1., 0, 0])
    for k in range(len(p)):
        z = z - d[k] * (z @ d[k])
        z /= np.linalg.norm(z)
        r[k] = np.stack([d[k], np.cross(z, d[k]), z], 1)
    return r


def rythmer(p, n):
    """n points également espacés le long d'une ligne."""
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    u = np.linspace(0, s[-1], n)
    return np.stack([np.interp(u, s, p[:, c]) for c in range(3)], 1)


TENU, LIBRE = 72, 28          # os d'une drisse : de la poulie à la dernière main, puis jusqu'à son bout


def cuire_cordes(args):
    """Les drisses, image par image, d'après les mains qui les tiennent."""
    prises, images = args
    sc = _etat["sc"]
    s = {}
    for v in sc.cordes:
        R, X = np.zeros((len(images), TENU + LIBRE, 3, 3)), np.zeros((len(images), TENU + LIBRE, 3))
        for n, k in enumerate(images):
            p = tenues.corde(sc, v, [np.asarray(m) for m in prises[v][n]], k / IPS)
            X[n] = np.concatenate([rythmer(p[:-11], TENU), rythmer(p[-12:], LIBRE + 1)[1:]])
            R[n] = tuteur(X[n])
        s[v] = R, X
    return s


# ---- les petites choses : rubans, gouttes, vapeur, haleine, fumée, poussière
BOUFFEE, PLEIN = .25, .6          # un carré de vapeur à l'échelle 1 : son demi-côté en mètres ; la densité que code sa plus petite hauteur


def cuire_rubans():
    ru = menus.Rubans(_etat["sc"], acteur)
    return ru.long, ru.p, ru.R, ru.bande


def petites(sc, n, rubans, dossier):
    """Un os par point de ruban, par bracelet et par goutte."""
    long_, p, r, bande = rubans
    os_, R, X, repos, E = [], [], [], [], {}
    for i, l in enumerate(long_):
        os_ += [f"ruban_{i}_{k}" for k in range(menus.NOEUDS)]
        R.append(r[:, i])
        X.append(p[:, i])
        repos.append(p[:, i, 0].mean(0) + np.linspace(0, l, menus.NOEUDS)[:, None] * [1, 0, 0])
    for i in range(bande.shape[1]):
        os_.append(f"bande_{i}")
        R.append(bande[:, i:i + 1, :, :3])
        X.append(bande[:, i:i + 1, :, 3])
        repos.append(X[-1].mean(0))
    gouttes = menus.gouttes(sc)
    for i, q in enumerate(gouttes):
        x, e = zip(*(menus.goutte(q, k / IPS) for k in range(n)))
        os_.append(f"goutte_{i}")
        R.append(np.tile(np.eye(3), (n, 1, 1, 1)))
        X.append(np.array(x)[:, None])
        repos.append(X[-1].mean(0))
        E[os_[-1]] = np.maximum(e, .0001)
    g, m = rigide("menus", dossier / "menus.gst", os_, np.concatenate(R, 1), np.concatenate(X, 1), np.concatenate(repos), E)
    return {**g, "maillage": "menus"}, {"genre": "menus", "rubans": [round(float(l), 4) for l in long_], "gouttes": [q[4] for q in gouttes], **m}


def yeux(cams, n):
    """La place de l'objectif à chaque image, en mètres ; à une coupe, c'est déjà celle du plan qui arrive."""
    o = np.zeros((n, 3))
    for p in cams:
        o[p["de"]:p["a"] + 1] = np.array(p["cles"])[:, :3] / CM
    return o


def vapeurs(sc, n, cams, dossier):
    """Un carré par bouffée, toujours tourné vers l'objectif. Sa largeur est son diamètre ; sa hauteur, de une à deux fois la largeur,
    dit sa densité : la matière relit les deux à l'écran et redessine une boule. Un seul os porte donc tout, sans courbe à animer."""
    b = menus.Bouffees(sc, acteur)
    N, oeil = b.nombre(), yeux(cams, n)
    R, X, S, vu = np.tile(np.eye(3), (n, N, 1, 1)), np.zeros((n, N, 3)), np.full((n, N, 3), .0001), np.zeros((n, N), bool)
    for k in range(n):
        q = b.a(k / IPS)
        i, p, r = q[:, 0].astype(int), q[:, 1:4], q[:, 4:5] / BOUFFEE
        f = oeil[k] - p
        f /= np.linalg.norm(f, axis=1, keepdims=True) + 1e-9
        y = np.cross([0, 0, 1.], f)
        y /= np.linalg.norm(y, axis=1, keepdims=True) + 1e-9
        R[k, i], X[k, i], vu[k, i] = np.stack([f, y, np.cross(f, y)], -1), p, True
        S[k, i] = np.concatenate([r, r, r * (2 - np.clip(q[:, 5:6] / PLEIN, 0, 1))], 1)
    genres = [g for nom, m in menus.Bouffees.PLACES.items() for g in [b.l[nom][0][6] if b.l[nom] else 0] * m]
    os_, repos = [f"b_{i:03d}" for i in range(N)], np.zeros((N, 3))
    for i in np.flatnonzero(vu.any(0)):
        k = np.flatnonzero(vu[:, i])
        avant = k[np.clip(np.searchsorted(k, np.arange(n), "right") - 1, 0, len(k) - 1)]          # éteinte, elle attend où elle a fini
        R[:, i], X[:, i], repos[i] = R[avant, i], X[avant, i], X[k, i].mean(0)
    g, m = rigide("vapeurs", dossier / "vapeurs.gst", os_, R, X, repos, {o: S[:, i] for i, o in enumerate(os_)})
    return {**g, "maillage": "vapeurs", "ombre": False}, {"genre": "vapeurs", "genres": genres, **m}


# ---- Oréa
def angles(r):
    """Tangage, lacet et roulis d'Unreal, en degrés, d'une rotation écrite dans le repère de la scène."""
    return [math.degrees(math.atan2(r[2, 0], math.hypot(r[0, 0], r[1, 0]))), math.degrees(math.atan2(r[1, 0], r[0, 0])), math.degrees(math.atan2(-r[2, 1], r[2, 2]))]


def cuire_titan(sc, n, pas=3):
    """La place et le sens de chaque pièce d'Oréa, dix fois par seconde : elle est lente. La paupière, à chaque image tant qu'elle s'ouvre."""
    f, o, pieces = sc.f["titan"], sc.titan, []
    base = np.array([0, 0, -sc.f["sol"]])                          # les pièces sont livrées dans le repère du quai, mer comprise
    a, b = (int(q * IPS) for q in f["paupiere"]["reveil"])
    for nom, matiere in f["pieces"].items():
        cles = []
        for k in [0] if nom in f["fixes"] else sorted({*range(0, n, pas), n - 1, *(range(a - 2, b + 45) if nom == "Paupiere" else ())}):
            R, T = (np.eye(3), np.zeros(3)) if nom in f["fixes"] else o.pose(k / IPS)
            ou = o.oeil if nom == "Paupiere" else base
            ou = ou if nom in f["fixes"] else R @ (ou - o.pivot) + o.pivot + T
            cles.append([k, *(ou * CM).round(2).tolist(), *np.round(angles(R @ o.paupiere(k / IPS) if nom == "Paupiere" else R), 5).tolist()])
        pieces.append({"nom": nom, "maillage": f["dossier"] + "SM_Oree_Arrivee_" + nom, "matiere": matiere, "cles": cles})
    return pieces


def filets(sc, n, dossier):
    """L'eau d'Oréa. Entre les écailles du bord elle s'amasse, et tombe en rideau quand le pied se pose ; les mèches de son menton s'égouttent
    tant qu'elle marche. Un os par filet : large quand l'eau vient, mince quand elle manque, réduit à rien quand il n'y en a plus."""
    f, o = sc.f["titan"], sc.titan
    bord, brins = o.ici(f["eau"]), o.ici(f["brins"])
    N = len(bord) + len(brins)
    R, X, S = np.tile(np.eye(3), (n, N, 1, 1)), np.zeros((n, N, 3)), np.ones((n, N, 3))
    dehors = np.gradient(bord, axis=0) @ np.array([[0, 1., 0], [-1, 0, 0], [0, 0, 0]])
    dehors *= np.sign(dehors[:, 1:2] + 1e-9) * (1 / np.linalg.norm(dehors, axis=1, keepdims=True))        # vers le large, au sud
    R[:, :len(bord)] = np.stack([dehors, np.cross([0, 0, 1.], dehors), np.tile([0, 0, 1.], (len(bord), 1))], 2)
    R[:, len(bord):] = np.array([[.954, .30, 0], [-.30, .954, 0], [0, 0, 1]])                            # la mer les voit de face
    afflux = lambda a: np.clip(a / .5, 0, 1) * np.exp(-np.maximum(a - .5, 0) / 1.9)
    for k in range(n):
        t = k / IPS
        age = float(sc.m.age(t)) if t < sc.fin + 8 else 99.
        i = np.arange(len(bord))
        q = afflux(age - .30 - .13 * (i * 7 % 11)) + afflux(age + 7.7 - .13 * (i * 7 % 11)) + .05 * (1 - rampe(t, sc.fin, sc.fin + 12))
        X[k] = np.concatenate([bord, o.suit(brins, t)])
        j = np.arange(len(brins))
        vif = (1 - rampe(t, sc.fin + 2, sc.fin + 22)) * (.55 + .45 * np.sin(t * .9 + j * 2.4))
        S[k, :, 1] = np.clip(np.concatenate([q, vif]), 0, 1)
    vide = S[..., 1] < .03
    S[..., 1] = .22 + .78 * S[..., 1]
    S[vide] = .0001
    os_ = [f"filet_{i:02d}" for i in range(N)]
    haut = np.concatenate([bord[:, 2] - sc.mer + .6, brins[:, 2] - sc.mer + 2])
    g, m = rigide("filets", dossier / "filets.gst", os_, R, X, X[0], {q: S[:, i] for i, q in enumerate(os_)})
    return {**g, "maillage": "filets", "ombre": False}, {"genre": "filets", "tailles": [[round(1.3 + 1.5 * (i * .618 % 1), 2) if i < len(bord) else 5., round(float(h), 2)] for i, h in enumerate(haut)], **m}


# ---- les caméras
def cuire_cameras(sc):
    cad = cameras.Cadreur(sc, acteur)
    plans = []
    for p in sc.f["plans"]:
        a, b = int(round(p["de"] * IPS)), int(round(p["a"] * IPS))
        c = []
        lacet = None
        for k in range(a, b + 1):
            t = min(k / IPS, p["a"] - 1e-4)
            oeil, vise, champ = cad(t, p)
            d = vise - oeil
            l = float(np.linalg.norm(d))
            y = math.degrees(math.atan2(d[1], d[0]))
            if lacet is not None:
                y += 360 * round((lacet - y) / 360)
            lacet = y
            net = float(np.interp(t, *np.array(p["net"]).T)) if "net" in p else l
            c.append([*(oeil * CM).round(3), round(math.degrees(math.asin(d[2] / l)), 4), round(y, 4), round(CAPTEUR / 2 / math.tan(math.radians(champ) / 2), 4), round(net * CM, 2)])
        plans.append({"id": p["id"], "nom": p["nom"], "de": a, "a": b, "ouverture": OUVERTURE.get(p["id"], 2.8), "cles": c})
    return plans


def chair(nom, t):
    """Le corps d'un rôle à un instant donné : sommets [n, 3] en mètres, triangles."""
    sc = _etat["sc"]
    co, jeu, fin = sc.roles[nom]
    a = acteur(co)
    z = np.load(_etat["corps"] / f"{co.replace(' ', '_')}.npz", allow_pickle=False)
    r, x, _ = a.jouer(jeu(min(t, fin - 1 / IPS) if fin else t)[0])
    v, i, w = z["l_v"].astype(float), z["l_i"].astype(int), z["l_w"].astype(float)
    R, J, X = (np.stack([d[q] for q in a.noms]) for d in (r, a.j, x))
    return (w[..., None] * (np.einsum("nkab,nkb->nka", R[i], v[:, None] - J[i]) + X[i])).sum(1), z["l_t"].astype(int)


def semis(v, f, pas):
    """Des points serrés sur toute une peau : ce qu'il faut pour savoir ce qu'elle cache. Chaque triangle reçoit les siens, selon sa taille."""
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    l = np.linalg.norm(np.stack([b - a, c - b, a - c]), axis=-1).max(0)
    n = 2 ** np.ceil(np.log2(np.clip(np.ceil(l / pas), 1, 512))).astype(int)
    r = [v]
    for k in np.unique(n):
        i, j = (q.ravel() for q in np.mgrid[:k + 1, :k + 1])
        i, j = (i[i + j <= k] / k)[None, :, None], (j[i + j <= k] / k)[None, :, None]
        t = n == k
        r.append((a[t][:, None] + (b - a)[t][:, None] * i + (c - a)[t][:, None] * j).reshape(-1, 3))
    return np.concatenate(r)


def pave(taille, pas):
    """Des points serrés sur les faces d'une boîte posée au sol."""
    e, l, h = taille
    a, b, z = (np.linspace(0, 1, int(d / pas) + 2) for d in taille)
    f = [np.stack(np.meshgrid([s * e / 2], (b - .5) * l, z * h, indexing="ij"), -1) for s in (-1, 1)] + [np.stack(np.meshgrid((a - .5) * e, [s * l / 2], z * h, indexing="ij"), -1) for s in (-1, 1)]
    return np.concatenate([q.reshape(-1, 3) for q in f])


LARGE = 1920               # largeur de l'image où l'on cherche ce qui dépasse


def ville(quai, sc):
    """Ce qui est dur dans la vraie ville, pour cacher qui s'en va : les feuilles n'y comptent pas, le vent les pousse. quai : le fichier de quai_vrai.py."""
    z = np.load(quai, allow_pickle=False)
    mou = np.flatnonzero(np.char.startswith(z["palette"], "ramure_"))
    return z["v"].astype(float) * [1, -1, 1] - [0, 0, sc.f["sol"]], z["t"][~np.isin(z["c"], mou)]


def presents(sc, cams, noms, dur=None):
    """Qui s'en va à l'arrêt ne doit pas se voir à cet instant : hors du cadre, ou caché tout entier. Rend les fautes. dur : ce que rend ville."""
    k = int(sc.fin * IPS)
    plan = next(p for p in cams if p["de"] <= k < p["a"])
    x, y, z, tangage, lacet, focale, _ = plan["cles"][k - plan["de"]]
    o = np.array([x, y, z]) / CM
    cy, sy, cp, sp = (f(math.radians(v)) for v in (lacet, tangage) for f in (math.cos, math.sin))
    av, dr = np.array([cy * cp, sy * cp, sp]), np.array([-sy, cy, 0])
    ha = np.cross(av, dr)
    pixels = LARGE * focale / CAPTEUR

    def vue(v):
        d = v - o
        p = d @ av
        return d @ dr / np.maximum(p, .05) * pixels, d @ ha / np.maximum(p, .05) * pixels, p

    def dedans(v, marge=0):
        a, b, p = vue(v)
        return (p > .05) & (abs(a) < LARGE / 2 + marge) & (abs(b) < LARGE / 2 / FORMAT + marge)
    t, fautes = (k - 1) / IPS, []
    partants = [q for q in noms if sc.roles[q][2]]
    for nom in partants:
        v, _ = chair(nom, t)
        vus = dedans(v)
        if not vus.any():
            continue
        v = v[vus]
        a, b, p = vue(v)
        g, h = int(a.min()) - 3, int(b.min()) - 3
        fond = np.full((int(a.max()) - g + 4, int(b.max()) - h + 4), np.inf)
        pas = float(p.min()) / pixels * .7
        devant = [ou + pave(taille, pas) @ rz(cap).T for ou, cap, taille in sc.ecrans]
        for autre in noms:
            if autre in partants:
                continue
            ici = np.asarray(sc.roles[autre][1](t)[0]["ici"], float)
            if not 0 < (ici - o) @ av < p.max() + 1 or not dedans(ici + np.array([[0, 0, .9]]), 400)[0]:
                continue
            devant.append(semis(*chair(autre, t), pas))
        if dur is not None:
            (c, e, prof), T = vue(dur[0]), dur[1]
            x, y, l = c[T], e[T], prof[T]
            devant.append(semis(dur[0], T[(l.min(1) > .05) & (l.min(1) < p.max()) & (x.max(1) > a.min() - 3) & (x.min(1) < a.max() + 3) & (y.max(1) > b.min() - 3) & (y.min(1) < b.max() + 3)], pas))
        for q in devant:
            c, e, prof = vue(q)
            i, j = np.round(c - g).astype(int), np.round(e - h).astype(int)
            bon = (prof > .05) & (i >= 0) & (j >= 0) & (i < fond.shape[0]) & (j < fond.shape[1])
            np.minimum.at(fond, (i[bon], j[bon]), prof[bon])
        # un point n'est caché que si ses huit voisins le sont aussi : un pixel de marge, à pleine largeur d'écran
        w = np.pad(fond, 1, constant_values=np.inf)
        pire = np.max([w[1 + i:w.shape[0] - 1 + i, 1 + j:w.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)
        nu = pire[np.round(a - g).astype(int), np.round(b - h).astype(int)] > p - .01
        if nu.any():
            fautes.append(f"{nom} se voit encore à l'arrêt : {nu.mean():.1%} du corps, de {v[nu, 2].min():.2f} à {v[nu, 2].max():.2f} m de haut")
    return fautes


def lumieres(sc, voile, roles, n):
    """Peu de lampes, et elles suivent ce qui brille : neuf foyers pour les trois cents lanternes, une par lanterne portée."""
    im = np.arange(0, n, 3)
    bl = np.array([(a * 3 // voile.ni) * 3 + b * 3 // voile.nj for a, b in voile.places])
    l = []
    for q in range(9):
        if (bl == q).any():
            c = voile.lanterne[np.minimum(im, len(voile.lanterne) - 1)][:, bl == q].mean(1) * CM
            l.append({"id": f"voile_{q}", "couleur": [1., .60, .27], "candelas": round(3.2 * int((bl == q).sum()), 1), "portee": 2600, "source": 150, "ombres": q == 4, "cles": [[int(k), *p.round(1).tolist()] for k, p in zip(im, c)],
                      "force": [[int(k), round(float(p), 3)] for k, p in zip(im, tenues.luit(voile.ouverte[np.minimum(im, len(voile.ouverte) - 1)][:, bl == q]).mean(1))]})          # elle s'allume à mesure que les lanternes s'ouvrent
    for nom, r in roles.items():
        for (cle, modele), v in r["objets"].items():
            if modele not in ("lanterne_perluise", "lanterne_graine"):
                continue
            k = sorted(v)[::3]
            bas = modele == "lanterne_perluise"
            p = [(v[i][1] + v[i][0] @ ([0, 0, -.285] if bas else [-.01, 0, .038])) * CM for i in k]
            d = {"id": propre(f"{nom}_{cle}"), "couleur": [1., .60, .27], "candelas": 14. if bas else 3.5, "portee": 700 if bas else 350, "source": 4, "ombres": bas and nom == "héros", "de": int(min(v)), "a": int(max(v)) + 1, "cles": [[int(i), *q.round(1).tolist()] for i, q in zip(k, p)]}
            if not bas:
                d["force"] = [[int(i), round(float(tenues.graine(i / IPS, sc.fin) * (.9 + .1 * math.sin(i / IPS * 3.1) * math.sin(i / IPS * 5.3))), 3)] for i in k]
            l.append(d)
    for nom, _, _, ou in tenues.falots(sc):
        l.append({"id": nom, "couleur": [1., .60, .27], "candelas": 11., "portee": 460, "source": 3, "ombres": nom == "falot_" + sc.suivi, "cles": [[0, *((ou + tenues.FLAMME_FALOT) * CM).round(1).tolist()]]})
    return l


def rigide(nom, chemin, noms, R, X, repos, echelles=None):
    """Un maillage dont tous les os partent de la racine."""
    n = len(R)
    q = np.concatenate([np.tile([0, 0, 0, 1.], (n, 1, 1)), quaternions(R)], 1)
    places = {"root": np.zeros((n, 3)), **{o: X[:, k] for k, o in enumerate(noms)}}
    f = ecrire(chemin, ["root", *noms], q, places, echelles)
    return {"id": nom, **f}, {"os": [["root", None, [0, 0, 0]]] + [[o, "root", (repos[k] * CM).round(4).tolist()] for k, o in enumerate(noms)]}


def cuire(fiche, corps, voile, sortie, suivi="kwang", parts=4, seulement=None, quai=None):
    sortie = Path(sortie)
    (sortie / "gestes").mkdir(parents=True, exist_ok=True)
    _ouvrir(fiche, corps, suivi)
    sc = _etat["sc"]
    n = int(sc.f["duree"] * IPS) + 1
    noms = [r for r in sc.roles if not seulement or r in seulement]
    images = np.arange(n)
    with get_context("spawn").Pool(parts, _ouvrir, (fiche, corps, suivi)) as pool:
        rubans = None if seulement else pool.apply_async(cuire_rubans)
        roles = {r["nom"]: r for r in pool.imap(cuire_role, noms)}
        # qui tient quelle corde, image par image
        prises = {v: [[] for _ in range(n)] for v in sc.cordes}
        for k in range(n):
            for nom, v in tenues.equipes(sc, k / IPS).items():
                if nom in roles and not (roles[nom]["fin"] and k / IPS >= roles[nom]["fin"]):
                    prises[v][k].extend(roles[nom]["tient"][k])
        bouts = np.array_split(images, parts * 2)
        drisses = pool.map(cuire_cordes, [({v: [prises[v][k] for k in b] for v in prises}, b) for b in bouts])
        rubans = rubans and rubans.get()
    gestes, maillages, fautes = [], {}, []
    for nom, r in roles.items():
        parti = None if r["fin"] is None else {"root": np.where(images < r["fin"] * IPS, 1., .0001)}        # qui s'en va est réduit à rien, dans le geste même
        g = ecrire(sortie / "gestes" / f"{propre(nom)}.gst", r["os"], r["q"], r["places"], parti, r["courbes"])
        gestes.append({"id": propre(nom), "role": nom, "maillage": "corps_" + propre(r["corps"]), "fin": None if r["fin"] is None else int(r["fin"] * IPS), **g})
        a = acteur(r["corps"])
        maillages["corps_" + propre(r["corps"])] = {"genre": "corps", "corps": r["corps"], "os": [["root", None, [0, 0, 0]]] + [[q, PARENTS[q], (a.j[q] * CM).round(4).tolist()] for q in a.noms]}
        long_ = [q for q in r["libres"] if q != "pelvis"]
        if long_:
            fautes.append(f"{nom} : os qui s'allongent, {', '.join(long_)}")
    # la toile et ses lanternes
    vo = Voile(voile, sc.f["sol"])
    if len(vo.toile) < n:
        raise ValueError("la voile simulée est plus courte que la scène")
    R, X = vo.cuire(images)
    nc = vo.boucles.shape[1]
    b = vo.boucles[images]
    Rb = np.stack([[tenues.cargue(vo.pic[i], vo.boucles[i, k])[0] for k in range(nc)] for i in images])
    boucles = [f"cargue_{k}" for k in range(nc)]
    ech = {o: np.column_stack([np.ones(n), b[:, k, 3:]]) for k, o in enumerate(boucles)}
    g, m = rigide("voile", sortie / "gestes" / "voile.gst", vo.noms + boucles, np.concatenate([R, Rb], 1), np.concatenate([X, b[..., :3]], 1), np.concatenate([vo.os(), vo.repos[-1, vo.colonnes]]), ech)
    gestes.append({**g, "maillage": "voile"})
    maillages["voile"] = {"genre": "voile", "sol": sc.f["sol"], **m}
    pend = vo.accroche[images] - vo.lanterne[images]
    pend /= np.linalg.norm(pend, axis=-1, keepdims=True) + 1e-9
    x = np.cross(pend, [0, 1., 0])
    x /= np.linalg.norm(x, axis=-1, keepdims=True) + 1e-9
    l = [f"l_{k:03d}" for k in range(len(vo.places))]
    g, m = rigide("lanternes", sortie / "gestes" / "lanternes.gst", l, np.stack([x, np.cross(pend, x), pend], -1), vo.lanterne[images], vo.repos[vo.places[:, 0], vo.places[:, 1]],
                  {o: np.column_stack([np.ones((n, 2)), vo.ouverte[images][:, k]]) for k, o in enumerate(l)})
    gestes.append({**g, "maillage": "lanternes"})
    maillages["lanternes"] = {"genre": "lanternes", **m}
    # drisses, gréement, vergue
    os_, R, X, repos = [], [], [], []
    for v in sc.cordes:
        R.append(np.concatenate([d[v][0] for d in drisses]))
        X.append(np.concatenate([d[v][1] for d in drisses]))
        os_ += [f"{v}_{k:03d}" for k in range(TENU + LIBRE)]
        p = X[-1][0]
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        repos.append(p[0] + np.stack([s, 0 * s, 0 * s], 1))
    pics = vo.pic[images]
    lignes = [[*tenues.greement(sc, pics[k], k / IPS), ("ecoute", vo.ecoute[k])] for k in range(n)]
    for i, (nom, _) in enumerate(lignes[0]):
        p = np.array([q[i][1] for q in lignes])
        R.append(np.stack([tuteur(q) for q in p]))
        X.append(p)
        os_ += [f"{nom}_{k:03d}" for k in range(p.shape[1])]
        s = np.linalg.norm(np.diff(p, axis=1), axis=2)
        s = np.concatenate([[0], np.cumsum(s[s.sum(1).argmax()])])          # au repos, chaque corde est à sa plus grande longueur : elle ne s'amincit jamais
        repos.append(p[0, 0] + np.stack([s, 0 * s, 0 * s], 1))
    d = pics[:, 1] - pics[:, 0]
    R.append(np.stack([tuteur(np.array([[0, 0, 0], e]))[0] for e in d])[:, None])
    X.append(pics[:, :1])
    os_.append("vergue")
    repos.append(pics[0][:1])
    g, m = rigide("cordages", sortie / "gestes" / "cordages.gst", os_, np.concatenate(R, 1), np.concatenate(X, 1), np.concatenate(repos))
    gestes.append({**g, "maillage": "cordages"})
    maillages["cordages"] = {"genre": "cordages", "suivi": suivi, "vergue": round(float(np.linalg.norm(d, axis=1).mean()), 3), **m}
    # les objets tenus, puis lâchés
    o = {}
    for nom, r in roles.items():
        for (cle, modele), v in r["objets"].items():
            o[propre(f"{nom}_{cle}")] = (modele, v)
    if not seulement:
        for k in range(int(sc.fin * IPS), n):
            for cle, modele, B, ou in tenues.poses(sc, k / IPS):
                o.setdefault("lache_" + cle, (modele, {}))[1][k] = (B, ou)
        for cle, modele, B, ou in tenues.falots(sc):
            o[cle] = (modele, dict.fromkeys(range(n), (B, ou)))
    if o:
        R, X, E, repos = np.tile(np.eye(3), (n, len(o), 1, 1)), np.zeros((n, len(o), 3)), {}, []
        for i, (cle, (_, v)) in enumerate(o.items()):
            k = np.array(sorted(v))
            R[k, i], X[k, i] = np.array([v[q][0] for q in k]), np.array([v[q][1] for q in k])
            avant = k[np.clip(np.searchsorted(k, images, "right") - 1, 0, len(k) - 1)]           # absent : il reste où on l'a vu, réduit à rien
            R[:, i], X[:, i] = R[avant, i], X[avant, i]
            repos.append(X[k, i].mean(0))
            if len(k) < n:
                E[cle] = np.where(np.isin(images, k), 1., .0001)
        h = {c: np.array([tenues.graine(k / IPS, sc.fin) for k in images]) for c, (m_, _) in o.items() if m_ == "lanterne_graine"}
        q = np.concatenate([np.tile([0, 0, 0, 1.], (n, 1, 1)), quaternions(R)], 1)
        f = ecrire(sortie / "gestes" / "objets.gst", ["root", *o], q, {"root": np.zeros((n, 3)), **{c: X[:, i] for i, c in enumerate(o)}}, E, {"graine_fermee": 1 - v for v in h.values()})
        gestes.append({"id": "objets", "maillage": "objets", **f})
        maillages["objets"] = {"genre": "objets", "modeles": {c: m_ for c, (m_, _) in o.items()}, "os": [["root", None, [0, 0, 0]]] + [[c, "root", (repos[i] * CM).round(4).tolist()] for i, c in enumerate(o)]}
    cams = cuire_cameras(sc)
    if not seulement:
        fautes += presents(sc, cams, [q for q in sc.roles if q in roles], ville(quai, sc) if quai else None)
        for g, m in (petites(sc, n, rubans, sortie / "gestes"), vapeurs(sc, n, cams, sortie / "gestes"), filets(sc, n, sortie / "gestes")):
            gestes.append(g)
            maillages[g["id"]] = m
    r = {"schema_version": 1, "scene": sc.f["id"], "ips": IPS, "images": n - 1, "origine": [0, 0, sc.f["sol"] * CM], "capteur": [CAPTEUR, round(CAPTEUR / FORMAT, 3)], "suivi": suivi, "maillages": maillages, "gestes": gestes, "cameras": cams, "lumieres": lumieres(sc, vo, roles, n), "titan": cuire_titan(sc, n), "fautes": fautes,
         "mains": {nom: round(float(r["manque"]), 3) for nom, r in roles.items() if r["manque"] > .05}}
    (sortie / "cuisson.json").write_text(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    return r


def main():
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument("fiche")
    q.add_argument("corps")
    q.add_argument("voile")
    q.add_argument("sortie")
    q.add_argument("--suivi", default="kwang")
    q.add_argument("--parts", type=int, default=4)
    q.add_argument("--seulement")
    q.add_argument("--quai", help="le quai rebâti par quai_vrai.py : il compte dans ce qui cache les disparus")
    a = q.parse_args()
    r = cuire(a.fiche, a.corps, a.voile, a.sortie, a.suivi, a.parts, a.seulement.split(",") if a.seulement else None, a.quai)
    print(f"{len(r['gestes'])} gestes, {sum(g['octets'] for g in r['gestes']) / 1e6:.1f} Mo, {len(r['cameras'])} caméras, {len(r['lumieres'])} lampes")
    for f in r["fautes"]:
        print("FAUTE", f)
    print("mains ou pieds loin de leur but (m) :", r["mains"])
    return 1 if r["fautes"] else 0


if __name__ == "__main__":
    sys.exit(main())
