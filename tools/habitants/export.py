"""Livre les habitants au jeu : maillages à quatre niveaux, textures, gestes, et un rapport qui nomme chaque fichier.

    python -m tools.habitants.export personnes --ids seuillan,perluise --corps … --makehuman … --sortie …
    python -m tools.habitants.export gestes --carrures homme,femme,enfant --corps … --prises … --sortie …
    python -m tools.habitants.export communs --makehuman … --sortie …
    python -m tools.habitants.export rapport --sortie …

Rien de tout cela n'entre dans le dépôt public : les fichiers vont dans le dossier partagé du projet.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import time
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np

ICI = Path(__file__).parent
DENTS = 0.5                    # au-dessus, le bleu de la couleur de sommet désigne les dents


def fiches(nom: str) -> dict:
    return json.loads((ICI / f"{nom}.json").read_text(encoding="utf-8"))


def _png(chemin, image):
    """Image de 0 à 1, rouge-vert-bleu (et couverture), en huit bits."""
    x = (np.clip(np.asarray(image, np.float32), 0, 1) * 255 + 0.5).astype(np.uint8)
    x = x[..., [2, 1, 0, 3]] if x.shape[-1] == 4 else x[..., ::-1]
    if not cv2.imwrite(str(chemin), x, [cv2.IMWRITE_PNG_COMPRESSION, 7]):
        raise RuntimeError(f"écriture refusée : {chemin}")


def _reduit(image, n: int):
    """Divise la taille par n, par moyenne de blocs."""
    h, w = image.shape[0] // n, image.shape[1] // n
    return cv2.resize(np.asarray(image, np.float32), (w, h), interpolation=cv2.INTER_AREA)


# ---- une personne -------------------------------------------------------------------------------------------
def personne(h, recette: dict, sortie) -> dict:
    """Écrit les fichiers d'un habitant et rend sa fiche pour le jeu."""
    from .cuisson import srgb
    from .fbx import ecrit_personne
    from .lods import NIVEAUX, niveau
    d = Path(sortie) / "personnes" / h.id
    d.mkdir(parents=True, exist_ok=True)
    niveaux = []
    for k in range(len(NIVEAUX)):
        ms = niveau(h, k)
        ecrit_personne(h, d / f"SK_Hab_{h.id}_LOD{k}.fbx", f"SK_Hab_{h.id}", ms, NIVEAUX[k].expressions)
        niveaux.append({"triangles": sum(len(m.t) for m in ms.values()), "sommets": sum(len(m.v) for m in ms.values()), "matieres": list(ms)})
    for nom, a in h.atlas.items():
        base = d / f"T_Hab_{h.id}_{nom.capitalize()}"
        _png(f"{base}_BC.png", srgb(np.asarray(a.couleur, np.float32)))
        _png(f"{base}_N.png", np.asarray(a.normale, np.float32) * 0.5 + 0.5)
        _png(f"{base}_ORM.png", _reduit(a.orm, 2))             # l'occlusion et la rugosité varient lentement
    m = h.morceaux
    bas = min(float(x.v[:, 2].min()) for x in m.values())
    haut = max(float(x.v[:, 2].max()) for x in m.values())
    return {"id": h.id, "nom": recette["nom"], "role": recette.get("role", ""), "canon": bool(recette.get("canon")), "carrure": h.carrure.nom, "taille": recette.get("taille", 1.0),
            "poils": [round(float(x), 4) for x in h.poils], "niveaux": niveaux, "hauteur_cm": round(haut, 2), "bas_cm": round(bas, 2),
            "oeil_cm": round(float(h.mesures["oeil"][2]), 2), "expressions": sorted(m["peau"].forme), "matieres": list(m)}


_ATELIER = None


def _une(a):
    global _ATELIER
    from .habitant import Atelier, fabrique
    recette, corps, mh, sortie, T = a
    if _ATELIER is None:
        _ATELIER = Atelier(corps, mh)
    t = time.time()
    f = personne(fabrique(_ATELIER, recette, T=T, journal=lambda *_: None), recette, sortie)
    return f, time.time() - t


def personnes(ids, corps, mh, sortie, T=2048, n=3) -> list[dict]:
    R = {h["id"]: h for h in fiches("habitants")["habitants"]}
    ids = list(R) if ids == ["tous"] else ids
    d = Path(sortie)
    d.mkdir(parents=True, exist_ok=True)
    faits = []
    with get_context("spawn").Pool(min(n, len(ids))) as p:
        for f, s in p.imap_unordered(_une, [(R[i], str(corps), str(mh), str(d), T) for i in ids]):
            (d / "personnes" / f["id"] / "fiche.json").write_text(json.dumps(f, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"{f['id']:18s} {[x['triangles'] for x in f['niveaux']]} {s:.0f} s", flush=True)
            faits.append(f)
    return faits


# ---- les gestes -----------------------------------------------------------------------------------------------
def _gestes(a):
    from .corps import Base
    from .fbx import ecrit_gestes
    from .gestes import IPS, Atelier, Reprise
    from .squelette import Carrure
    carrure, noms, corps, prises, sortie = a
    at = Atelier(Reprise(Carrure(Base(corps), carrure)), prises)
    J = {g["nom"]: g for g in fiches("gestes")["gestes"]}
    d = Path(sortie) / "gestes" / carrure
    d.mkdir(parents=True, exist_ok=True)
    r = {}
    for n in noms:
        c = at.fait(J[n])
        ecrit_gestes(at.rep.car, [c], d, f"A_Hab_{carrure}_")
        r[n] = {"duree": round(len(c.rot) / IPS, 4) if c.boucle else round((len(c.rot) - 1) / IPS, 4), "boucle": bool(c.boucle), "vitesse": round(float(c.vitesse), 2),
                "source": c.source, "marques": {k: v for k, v in c.marques.items() if k != "additif"}}
        if c.marques.get("additif"):
            r[n]["additif"] = True
    return carrure, r


def gestes(carrures, noms, corps, prises, sortie, n=3) -> dict:
    J = [g["nom"] for g in fiches("gestes")["gestes"]]
    L = [(c, [x for x in J if noms == ["tous"] or x in noms][i::n], str(corps), str(prises), str(sortie)) for c in carrures for i in range(n)]
    L = [x for x in L if x[1]]
    r: dict = {}
    with get_context("spawn").Pool(min(n, len(L))) as p:
        for c, x in p.imap_unordered(_gestes, L):
            r.setdefault(c, {}).update(x)
            print(c, sorted(x), flush=True)
    for c, x in r.items():
        f = Path(sortie) / "gestes" / c / "gestes.json"
        ancien = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        ancien.update(x)
        f.write_text(json.dumps(dict(sorted(ancien.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return r


# ---- ce qui sert à tous ------------------------------------------------------------------------------------------
def image_poils(mh, T=2048) -> np.ndarray:
    """Atlas des mèches ; les cils du corps CC0 occupent la bande du bas."""
    from . import cheveux as C
    a = C.atlas(T)
    m = cv2.imread(str(Path(mh) / "eyelashes/eyelashes02/eyelashes02.png"), cv2.IMREAD_UNCHANGED)
    b = T - int(T * C.V_MECHES)
    c = cv2.resize(m, (T // 4, b), interpolation=cv2.INTER_AREA)[..., 3] / 255.0
    a[T - b:] = 0
    a[T - b:, :T // 4] = np.dstack([c * 0 + .3, c * 0 + .5, c * 0 + .5, c])
    return a


def communs(mh, sortie) -> dict:
    """Atlas des poils et des yeux, puis neuf carreaux d'étoffe et de peau à empiler."""
    from .habitant import image_yeux
    from .tissus import ETOFFES, carreau
    d = Path(sortie) / "communs"
    d.mkdir(parents=True, exist_ok=True)
    _png(d / "T_Hab_Poils.png", image_poils(mh))
    _png(d / "T_Hab_Yeux.png", image_yeux(mh))
    r = {}
    for nom, e in sorted(ETOFFES.items(), key=lambda x: x[1].rang):
        n, t = carreau(nom)
        _png(d / f"T_Hab_Carreau{e.rang}_N.png", n[..., :3])
        _png(d / f"T_Hab_Carreau{e.rang}_D.png", t)
        r[nom] = {"rang": e.rang, "cote_cm": e.cote, "duvet": e.duvet}
    (d / "carreaux.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return r


# ---- le rapport ----------------------------------------------------------------------------------------------------
def empreinte(chemin) -> str:
    """SHA-256 du fichier ou, pour un PNG, de ses seuls morceaux d'image : le partage ajoute un manifeste aux PNG."""
    b = Path(chemin).read_bytes()
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        return hashlib.sha256(b).hexdigest()
    h, i, dernier = hashlib.sha256(), 8, b""
    while i + 12 <= len(b):
        n = struct.unpack(">I", b[i:i + 4])[0]
        dernier = b[i + 4:i + 8]
        if i + 12 + n > len(b):
            return "tronqué"
        if dernier in (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"):
            h.update(b[i + 4:i + 8 + n])
        i += 12 + n
    return h.hexdigest() if dernier == b"IEND" else "tronqué"


def rapport(sortie) -> dict:
    """Rassemble les fiches et signe chaque fichier livré."""
    from .lods import NIVEAUX
    d = Path(sortie)
    lis = lambda f: json.loads(f.read_text(encoding="utf-8"))
    fichiers = sorted(f for f in d.rglob("*") if f.suffix in (".fbx", ".png"))
    r = {"repere": "centimètres, Z en haut, face vers -Y dans le fichier", "ecrans": [n.ecran for n in NIVEAUX],
         "personnes": [lis(f) for f in sorted((d / "personnes").glob("*/fiche.json"))],
         "gestes": {f.parent.name: lis(f) for f in sorted((d / "gestes").glob("*/gestes.json"))},
         "carreaux": lis(d / "communs/carreaux.json") if (d / "communs/carreaux.json").exists() else {},
         "sha256": {f.relative_to(d).as_posix(): empreinte(f) for f in fichiers}}
    (d / "rapport.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return r


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("quoi", choices=("personnes", "gestes", "communs", "rapport"))
    p.add_argument("--ids", default="tous")
    p.add_argument("--carrures", default="homme,femme,enfant")
    p.add_argument("--noms", default="tous")
    p.add_argument("--corps")
    p.add_argument("--makehuman")
    p.add_argument("--prises")
    p.add_argument("--sortie", required=True)
    p.add_argument("--taille", type=int, default=2048)
    p.add_argument("--en-parallele", type=int, default=3)
    a = p.parse_args(argv)
    if a.quoi == "personnes":
        personnes(a.ids.split(","), a.corps, a.makehuman, a.sortie, a.taille, a.en_parallele)
    elif a.quoi == "gestes":
        gestes(a.carrures.split(","), a.noms.split(","), a.corps, a.prises, a.sortie, a.en_parallele)
    elif a.quoi == "communs":
        communs(a.makehuman, a.sortie)
    else:
        r = rapport(a.sortie)
        print(len(r["personnes"]), "personnes,", {c: len(x) for c, x in r["gestes"].items()}, len(r["sha256"]), "fichiers")


if __name__ == "__main__":
    main()
