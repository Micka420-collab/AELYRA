"""Trames : petites images qui se répètent sans couture, communes à toutes les bêtes.

    python -m creatures.trames --sortie DOSSIER

Le grain est un relief très fin que la matière répète sur toute la peau : une bête deux fois plus grande a moins de pixels
par centimètre, il lui rend ce qu'elle perd de près. La nacre et la mousse sont les apparences rares, posées par-dessus la
peau là où le masque le permet. Un masque vide complète le tout : la matière commune s'en sert avant de connaître sa bête.
Tout vient de calculs à graine fixe : aucune photo, aucune image d'ailleurs.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

COTE = 512
VIDE = 32                                                # côté du masque vide
TRAMES = {"Grain": 9.0, "Nacre": 24.0, "Mousse": 18.0}   # centimètres couverts par une image


# ---- bruits qui se répètent -------------------------------------------------------------------------------------------------
def nuage(n, graine, bas, haut, pente=1.0, etire=(1.0, 1.0)) -> np.ndarray:
    """Bruit lisse dont les vagues comptent de `bas` à `haut` périodes par image. Moyenne nulle, écart-type un."""
    y, x = np.meshgrid(np.fft.fftfreq(n) * n * etire[0], np.fft.rfftfreq(n) * n * etire[1], indexing="ij")
    f = np.hypot(x, y)
    k = np.where((f >= bas) & (f <= haut), np.maximum(f, 1e-9) ** -pente, 0.0)
    r = np.fft.irfft2(np.fft.rfft2(np.random.default_rng(graine).normal(size=(n, n))) * k, (n, n))
    return (r - r.mean()) / max(float(r.std()), 1e-12)


def cellules(n, nombre, graine, tord=0.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(distance à la graine la plus proche, à la deuxième, numéro) en parts d'image. `tord` : ondulation des frontières."""
    a = np.random.default_rng(graine)
    p = a.random((nombre, 2))
    for _ in range(4):                                   # quelques tours de détente : des cellules de tailles voisines
        d, i = cKDTree(p, boxsize=1).query(p, 2)
        e = (p - p[i[:, 1]] + 0.5) % 1 - 0.5
        p = (p + 0.35 * e * np.maximum(1 - d[:, 1:] * np.sqrt(nombre), 0)) % 1
    c = (np.arange(n) + 0.5) / n
    q = np.stack(np.meshgrid(c, c, indexing="ij"), -1)
    if tord:
        q = (q + tord * np.stack([nuage(n, graine + 700 + k, 3, 24, 1.1) for k in (0, 1)], -1)) % 1
    d, i = cKDTree(p, boxsize=1).query(q.reshape(-1, 2), 2)
    return d[:, 0].reshape(n, n), d[:, 1].reshape(n, n), i[:, 0].reshape(n, n)


def marche(x, a, b):
    """0 avant a, 1 après b, doucement entre les deux."""
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def normale(h, cote_cm) -> np.ndarray:
    """Image de normales DirectX d'une hauteur en centimètres : rouge vers la droite, vert vers le bas."""
    pas = 2 * cote_cm / len(h)
    v = np.stack([(np.roll(h, 1, 1) - np.roll(h, -1, 1)) / pas, (np.roll(h, 1, 0) - np.roll(h, -1, 0)) / pas, np.ones_like(h)], -1)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def _mele(a, b, k):
    return np.asarray(a, float) + (np.asarray(b, float) - np.asarray(a, float)) * np.asarray(k)[..., None]


# ---- les trois trames ----------------------------------------------------------------------------------------------------------
def grain(n=COTE) -> dict:
    """Corne et bois mouillé de près : pores, fibres et quelques griffures. Relief seul."""
    c = TRAMES["Grain"]
    d, _, i = cellules(n, 900, 11)
    a = np.random.default_rng(12).random(900)[i]
    pores = -0.012 * (1 - marche(d * np.sqrt(900), 0.05, 0.16 + 0.22 * a)) * (a > 0.35)
    fibres = 0.0035 * nuage(n, 13, 6, 200, 0.7, etire=(1.0, 9.0))
    peau = 0.006 * nuage(n, 14, 4, 26, 0.8)
    trait = nuage(n, 15, 2, 90, 0.5, etire=(1.0, 22.0))
    griffes = -0.010 * marche(trait, 2.1, 3.0)
    h = pores + fibres + peau + griffes
    return dict(h=h, N=normale(h, c))


def nacre(n=COTE) -> dict:
    """Intérieur de coquille : lignes de croissance, rose, vert d'eau et crème qui se fondent."""
    c = TRAMES["Nacre"]
    onde = nuage(n, 21, 1, 4, 1.4)
    y = np.arange(n)[:, None] / n
    lignes = 0.5 + 0.5 * np.sin(2 * np.pi * (9 * y + 0.55 * onde))
    fines = 0.5 + 0.5 * np.sin(2 * np.pi * (47 * y + 1.9 * onde + 0.25 * nuage(n, 22, 3, 12, 1.0)))
    # la couleur suit l'épaisseur des couches, comme dans une vraie coquille : elle tourne doucement, sans tache
    phase = (y + 0.30 * onde + 0.10 * nuage(n, 23, 2, 14, 1.2))[..., None] + np.array([0.0, 0.36, 0.64])
    t1 = 0.5 + 0.5 * np.cos(2 * np.pi * phase)
    bc = np.array([0.60, 0.57, 0.52]) + np.array([0.17, 0.13, 0.16]) * t1
    bc = bc * (0.86 + 0.10 * lignes + 0.06 * fines)[..., None]
    h = 0.020 * lignes ** 2 + 0.004 * fines + 0.012 * onde
    a = np.clip(0.5 + 0.20 * nuage(n, 25, 2, 22, 1.0) + 0.05 * (lignes - 0.5), 0, 1)
    orm = np.stack([0.94 + 0.06 * lignes, 0.17 + 0.07 * (1 - fines) + 0.05 * t1[..., 0], np.zeros((n, n))], -1)
    return dict(h=h, BC=np.dstack([bc, a]), N=normale(h, c), ORM=orm)


def mousse(n=COTE) -> dict:
    """Coussins de mousse : touffes serrées, brins clairs au sommet, creux presque noirs."""
    c = TRAMES["Mousse"]
    d1, d2, i = cellules(n, 46, 31, tord=0.013)
    haut = 0.60 + 0.40 * np.random.default_rng(32).random(46)[i]
    rond = np.maximum(1 - (d1 * np.sqrt(46) / 0.95) ** 2, 0) ** 0.5
    coussin = np.clip(haut * rond * (0.45 + 0.55 * marche(d2 - d1, 0.0, 0.05)) + 0.09 * nuage(n, 37, 4, 18, 1.0), 0, 1)
    e1, e2, k = cellules(n, 4200, 33)
    brin = np.random.default_rng(34).random(4200)[k]
    pointe = (1 - np.minimum(e1 * np.sqrt(4200) / 0.72, 1)) * (0.35 + 0.65 * brin)
    h01 = np.clip(0.70 * coussin + 0.34 * pointe * (0.4 + 0.6 * coussin), 0, 1)
    k1 = marche(h01, 0.12, 0.72)
    teinte = marche(nuage(n, 35, 1, 6, 1.1), -1.0, 1.2)
    bc = _mele((0.012, 0.022, 0.007), _mele((0.040, 0.100, 0.016), (0.105, 0.135, 0.020), teinte), k1)
    bc = _mele(bc, (0.24, 0.30, 0.060), 0.60 * marche(pointe, 0.55, 0.95) * k1)
    bc = _mele(bc, (0.12, 0.060, 0.022), 0.6 * ((brin > 0.965) & (pointe > 0.2)))
    a = np.clip(0.18 + 0.72 * h01 + 0.10 * nuage(n, 36, 2, 10, 1.0), 0, 1)
    orm = np.stack([0.30 + 0.70 * marche(h01, 0.0, 0.5), 0.96 - 0.10 * k1, np.zeros((n, n))], -1)
    return dict(h=0.55 * h01, BC=np.dstack([bc, a]), N=normale(0.55 * h01, c), ORM=orm)


FABRIQUES = {"Grain": grain, "Nacre": nacre, "Mousse": mousse}


def opaque(x) -> np.ndarray:
    """L'éditeur d'Unreal remplace la couleur d'un pixel tout à fait transparent d'un PNG par celle d'un voisin : jamais zéro."""
    if x.shape[-1] == 4:
        x = x.copy()
        x[..., 3] = np.maximum(x[..., 3], 1)
    return x


def octets(genre, x) -> np.ndarray:
    """Prêt à écrire : la couleur passe en sRGB, le reste garde ses valeurs."""
    x = np.asarray(x, float)
    if genre == "N":
        x = 0.5 + 0.5 * x
    elif genre == "BC":
        c = np.clip(x[..., :3], 0, 1)
        x = np.dstack([np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055), x[..., 3:]])
    return opaque(np.round(255 * np.clip(x, 0, 1)).astype(np.uint8))


def nom_texture(trame, genre) -> str:
    return f"T_Trame_{trame}_{genre}"


def ecrit(sortie: Path, cote=COTE) -> dict:
    """Écrit les trames, le masque vide et leur rapport, au même format que les bêtes."""
    from personnages.empreintes import empreinte
    from personnages.produire import ecrit_image
    d = Path(sortie)
    d.mkdir(parents=True, exist_ok=True)
    r = dict(version=1, cote=cote, trames={}, vide=dict(fichier=nom_texture("Vide", "M") + ".png", pixels=VIDE, srgb=False))
    ecrit_image(d / r["vide"]["fichier"], octets("M", np.zeros((VIDE, VIDE, 4))))
    for t, f in FABRIQUES.items():
        images = f(cote)
        r["trames"][t] = dict(echelle_cm=TRAMES[t], textures={})
        for g in ("BC", "N", "ORM"):
            if g in images:
                nom = nom_texture(t, g) + ".png"
                ecrit_image(d / nom, octets(g, images[g]))
                r["trames"][t]["textures"][g] = dict(fichier=nom, pixels=cote, srgb=g == "BC")
    noms = [r["vide"]["fichier"]] + [x["fichier"] for t in r["trames"].values() for x in t["textures"].values()]
    r["sha256"] = {n: empreinte(d / n) for n in sorted(noms)}
    (d / "rapport.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return r


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sortie", type=Path, required=True)
    args = p.parse_args(argv)
    r = ecrit(args.sortie)
    print(f"{len(r['sha256'])} images de {r['cote']} pixels écrites dans {args.sortie}")


if __name__ == "__main__":
    sys.exit(main())
