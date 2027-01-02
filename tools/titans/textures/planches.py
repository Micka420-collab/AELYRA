"""Planches de contrôle : chaque matière éclairée en lumière rasante, de près et répétée 4 × 4, relue dans les PNG livrés.

    python -m tools.titans.textures.planches [matieres...]

En haut : une répétition, puis 4 × 4. En bas : couleur, relief, ORM, un extrait au pixel près, et la vue d'un joueur
d'un mètre soixante-quinze. Aucun Blender : tout est calculé ici, à partir des fichiers.
"""
from __future__ import annotations

import math
from pathlib import Path
import sys

import numpy as np

from .socle import ABSENTES, F, MATIERES, fichier, lin, srvb

DOSSIER = Path("/home/claude/atelier/planches/textures")
CIEL, SOL, HORIZON = lin("#A9C4E4") * 0.95, lin("#6E6151") * 0.55, lin("#E9E4D6") * 1.05


def lire(nom, n=None):
    from PIL import Image
    ims = [np.asarray(Image.open(fichier(nom, i)).convert("RGB")).astype(F) / 255 for i in ("BC", "N", "ORM")]
    return [lin(ims[0]), ims[1] * 2 - 1, ims[2]]


def reduire(a, k):
    n = a.shape[0] // k * k
    return a[:n, :n].reshape(n // k, k, n // k, k, -1).mean((1, 3))


def ambiance(R, rug):
    """Le décor que voient les reflets : sol, horizon clair, ciel, et une fenêtre de lumière en haut à gauche."""
    y = -R[..., 1] + 0.18                             # la plaque penche un peu : à plat, elle ne refléterait que l'horizon
    s = 0.06 + 1.1 * rug ** 2
    a = 1 / (1 + np.exp(-y / s * 4))[..., None]
    b = np.exp(-(y / (0.18 + s)) ** 2)[..., None]
    c = SOL * (1 - a) + CIEL * a
    c = c * (1 - 0.6 * b) + HORIZON * 0.6 * b
    k = np.exp(-((R[..., 0] + 0.45) ** 2 + (y - 0.45) ** 2) / (0.03 + 0.5 * rug ** 2)) / (0.35 + 3.0 * rug)
    return c + k[..., None] * lin("#FFF1D8")


def eclairer(bc, n, orm, emission=0.0, soleil=(145.0, 32.0), force=4.3, vue=(0, 0, 1.0)):
    """Lumière rasante : azimut (90 = haut de l'image, 180 = gauche) et hauteur, en degrés. Rend du linéaire."""
    az, el = map(math.radians, soleil)
    L = np.array([math.cos(az) * math.cos(el), -math.sin(az) * math.cos(el), math.sin(el)], F)   # y vers le bas : DirectX
    V = np.array(vue, F) / np.linalg.norm(vue)
    N = n / np.maximum(1e-6, np.linalg.norm(n, axis=-1, keepdims=True))
    occ, rug, met = orm[..., 0:1], np.clip(orm[..., 1], 0.05, 1), orm[..., 2:3]
    nl, nv = np.clip(N @ L, 0, 1), np.clip(N @ V, 1e-3, 1)
    H = (L + V) / np.linalg.norm(L + V)
    nh, vh = np.clip(N @ H, 0, 1), float(np.clip(V @ H, 0, 1))
    a2 = rug ** 4
    D = a2 / (math.pi * (nh * nh * (a2 - 1) + 1) ** 2)
    k = (rug + 1) ** 2 / 8
    G = 1 / ((nl * (1 - k) + k) * (nv * (1 - k) + k) * 4)
    F0 = 0.04 * (1 - met) + bc * met
    Fr = F0 + (1 - F0) * (1 - vh) ** 5
    jour = np.array([1.06, 1.0, 0.88], F) * force
    direct = (bc * (1 - met) / math.pi + D[..., None] * G[..., None] * Fr) * nl[..., None] * jour
    haut = np.clip(0.5 - 0.5 * N[..., 1:2] * 0.8, 0, 1) * 0.75 + 0.25 * N[..., 2:3]
    ciel = bc * (1 - met) * (CIEL * haut + SOL * (1 - haut)) * 0.55 * occ
    R = 2 * nv[..., None] * N - V
    Fe = F0 + np.maximum(1 - rug[..., None], F0) * (1 - nv[..., None]) ** 5 * 0.8
    reflet = ambiance(R, rug) * Fe * occ * np.where(met > 0.5, 1.0, 0.8)
    reflet = reflet * np.where(met > 0.5, 1.0, 0.55)
    if emission:
        return 0.35 * (direct + ciel) + reflet + bc * (0.55 + 0.10 * emission)
    return direct + ciel + reflet


def ton(c):
    """Épaule douce au-dessus de 0,7, puis sRVB en huit bits."""
    c = np.where(c > 0.7, 1 - 0.3 * np.exp(-(np.maximum(c, 0.7) - 0.7) / 0.3), c)
    return (np.clip(srvb(c), 0, 1) * 255 + 0.5).astype(np.uint8)


def joueur(bc, n, orm, m, em, taille=(960, 540), oeil=1.75, pente=24.0, mur=False):
    """Ce que voit un joueur : un sol qui file, ou un mur vu de biais. Un mur ordinaire est à deux pas ; le flanc d'un Titan, à trente mètres."""
    w, h = taille[0] * 2, taille[1] * 2
    pyr = [(bc, n, orm)]
    while pyr[-1][0].shape[0] > 16:
        pyr.append(tuple(reduire(a, 2) for a in pyr[-1]))
    j, i = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
    fx = math.tan(math.radians(35))
    dx, dy = ((i + 0.5) / w * 2 - 1) * fx, (1 - (j + 0.5) / h * 2) * fx * h / w
    p = math.radians(pente)
    if mur:
        a = math.radians(38)                                     # mur dans le plan y = 2, regard tourné
        d = np.stack([dx * math.cos(a) + math.sin(a), -dx * math.sin(a) + math.cos(a), dy], -1)
        t = max(1.6, 0.6 * m if m > 10 else 0) / np.maximum(1e-4, d[..., 1])
        u, v = d[..., 0] * t, -(oeil + d[..., 2] * t)
        ok, cosv = (d[..., 1] > 0.02), np.abs(d[..., 1]) / np.linalg.norm(d, axis=-1)
        vue = (-0.55, 0.0, 0.8)
    else:
        d = np.stack([dx, math.cos(p) + dy * math.sin(p), dy * math.cos(p) - math.sin(p)], -1)
        t = oeil / np.maximum(1e-4, -d[..., 2])
        u, v = d[..., 0] * t, -d[..., 1] * t
        ok, cosv = d[..., 2] < -0.02, np.abs(d[..., 2]) / np.linalg.norm(d, axis=-1)
        vue = (0.0, 0.75, 0.55)
    dist = t * np.linalg.norm(d, axis=-1)
    pas = dist * (2 * fx / w) / (m / bc.shape[0])
    niveau = np.clip(np.log2(np.maximum(1e-6, pas / np.maximum(0.25, cosv) ** 0.5)), 0, len(pyr) - 1.001)
    res = [np.zeros((h, w, 3), F) for _ in range(3)]
    for k, lot in enumerate(pyr):
        c = lot[0].shape[0]
        x, y = u / m * c - 0.5, v / m * c - 0.5
        ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
        fx2, fy2 = (x - ix)[..., None].astype(F), (y - iy)[..., None].astype(F)
        poids = np.clip(1 - np.abs(niveau - k), 0, 1)[..., None].astype(F)
        masque = (poids[..., 0] > 0) & ok
        if not masque.any():
            continue
        a, b, a1, b1 = iy[masque] % c, ix[masque] % c, (iy[masque] + 1) % c, (ix[masque] + 1) % c
        qx, qy, qp = fx2[masque], fy2[masque], poids[masque]
        for r, im in zip(res, lot):
            r[masque] += qp * ((im[a, b] * (1 - qx) + im[a, b1] * qx) * (1 - qy) + (im[a1, b] * (1 - qx) + im[a1, b1] * qx) * qy)
    im = eclairer(res[0], res[1], res[2], em, soleil=(125.0, 34.0), vue=vue)
    brume = (1 - np.exp(-np.minimum(dist, 200) / 60))[..., None] if not mur else 0
    im = np.where(ok[..., None], im * (1 - brume) + lin("#C9D3DA") * 0.7 * brume, lin("#C9D3DA") * 0.7)
    return ton(im.reshape(h // 2, 2, w // 2, 2, 3).mean((1, 3)))


SOLS = ("pave", "dalle", "herbe", "terre", "bois_clair", "tuile_rang")
TEINTES = {"tuile": "#3E5F78", "tuile_rang": "#3E5F78", "toile": "#3F4A7C"}


def planche(nom, dossier=DOSSIER):
    from PIL import Image, ImageDraw
    d = MATIERES[nom]
    bc, n, orm = lire(nom)
    c = bc.shape[0]
    em = d.get("emission", 0.0)
    G = 1000
    pres = eclairer(bc, n, orm, em)
    pres = np.asarray(Image.fromarray(ton(pres)).resize((G, G), Image.LANCZOS))
    # De loin : les cartes sont d'abord réduites, comme le ferait la carte graphique.
    k = max(1, c // 256)
    petit = [np.tile(reduire(a, k), (4, 4, 1)) for a in (bc, n, orm)]
    loin = np.asarray(Image.fromarray(ton(eclairer(*petit, em))).resize((G, G), Image.LANCZOS))
    B = 400
    vign = lambda a: np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize((B, B), Image.LANCZOS))
    o = c // 3
    extrait = ton(eclairer(*(a[o:o + B, o:o + B] for a in (bc, n, orm)), em))
    bas = [vign(srvb(bc)), vign(n * 0.5 + 0.5), vign(orm), extrait]
    out = Image.new("RGB", (2 * G + 10, G + 10 + B), (18, 21, 27))
    out.paste(Image.fromarray(pres), (0, 0))
    out.paste(Image.fromarray(loin), (G + 10, 0))
    for q, a in enumerate(bas):
        out.paste(Image.fromarray(a), (q * (B + 2), G + 10))
    dessin = ImageDraw.Draw(out)
    dessin.text((6, 6), f"{nom}  {d['taille_m']} m  {c} px", fill=(255, 220, 90), stroke_width=2, stroke_fill=(0, 0, 0))
    if nom in TEINTES:
        x = eclairer(bc[:B, :B] * lin(TEINTES[nom]), n[:B, :B], orm[:B, :B], em)
        out.paste(Image.fromarray(ton(x)), (4 * (B + 2), G + 10))
    dossier.mkdir(parents=True, exist_ok=True)
    out.save(dossier / f"{nom}.jpg", quality=93)
    if not d.get("atlas"):
        im = joueur(bc * (lin(TEINTES[nom]) if nom in TEINTES else 1), n, orm, d["taille_m"], em, mur=nom not in SOLS)
        Image.fromarray(im).save(dossier / f"{nom}_joueur.jpg", quality=93)
    return dossier / f"{nom}.jpg"


def mosaique(noms, chemin, c=360, colonnes=6):
    """Toutes les matières sur une seule image, pour juger l'ensemble."""
    from PIL import Image, ImageDraw
    lignes = math.ceil(len(noms) / colonnes)
    out = Image.new("RGB", (colonnes * c, lignes * c), (18, 21, 27))
    dessin = ImageDraw.Draw(out)
    for q, nom in enumerate(noms):
        if not fichier(nom, "ORM").exists():
            continue
        bc, n, orm = lire(nom)
        if nom in TEINTES:
            bc = bc * lin(TEINTES[nom])
        im = Image.fromarray(ton(eclairer(bc, n, orm, MATIERES[nom].get("emission", 0.0)))).resize((c - 4, c - 4), Image.LANCZOS)
        out.paste(im, ((q % colonnes) * c, (q // colonnes) * c))
        dessin.text(((q % colonnes) * c + 6, (q // colonnes) * c + 6), nom, fill=(255, 220, 90), stroke_width=2, stroke_fill=(0, 0, 0))
    out.save(chemin, quality=92)
    return chemin


if __name__ == "__main__":
    voulus = sys.argv[1:] or [n for n in MATIERES if n not in ABSENTES]
    for nom in voulus:
        if fichier(nom, "ORM").exists():
            print(planche(nom), flush=True)
    if not sys.argv[1:]:
        print(mosaique(voulus, DOSSIER / "ensemble.jpg"))
