"""Fabrique le lot complet : textures, modèles et leurs trois niveaux, collisions, mire d'essai et manifeste.

    python -m decors.livraison --sortie DOSSIER                 # le lot entier, une à deux minutes sur quatre cœurs
    python -m decors.livraison --sortie DOSSIER --objet barque  # un seul objet, pour l'essayer
    python -m decors.livraison --sortie DOSSIER --envoi quai_1  # ce qui part vers Unreal : FBX, plan de pose et script d'import

Rien n'est livré à moitié : chaque objet passe les contrôles de `controle.py` et de son budget, sinon tout s'arrête et
le manifeste, écrit en dernier, n'existe pas. Mêmes sources, même graine : mêmes fichiers, au bit près.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing
import os
import shutil
import struct
import sys
import time
from pathlib import Path

import numpy as np

from . import catalogue, controle, grain, matiere, matieres, niveaux, sortie, traces, usure, vignettes
from .bruits import Toile
from .formes import MATIERES, VENT

ICI = Path(__file__).parent
SCHEMA, LOT = 2, "orea_quay"
PLANCHES = MATIERES
PEINTRES = ("bruits", "planche", "peinture", "bois", "metal", "etoffe", "pierre", "dessins", "vivant", "vegetal", "matieres", "grain")
ECRAN = 16 / 9                              # largeur du point de vue de référence : champ de 90 degrés, image 16/9
BRUIT = 256                                 # pixels de côté de la texture de bruit
FINS = ("filin1", "osier1", "filet1")        # zones des filets et des vanneries ; les feuilles s'y ajoutent
SECOURS = 15000                             # triangles gardés au plus dans le maillage de secours, quand Nanite est coupé
REGLAGES = {"Couleur": (True, "TC_BC7", "TEXTUREGROUP_WORLD"), "Normale": (False, "TC_NORMALMAP", "TEXTUREGROUP_WORLD_NORMAL_MAP"),
            "ORM": (False, "TC_MASKS", "TEXTUREGROUP_WORLD_SPECULAR"), "Grain": (False, "TC_BC7", "TEXTUREGROUP_WORLD"), "Bruit": (False, "TC_VECTOR_DISPLACEMENTMAP", "TEXTUREGROUP_WORLD")}


# ------------------------------------------------------------------------------------------------- empreintes
def empreinte(chemin: Path) -> str:
    """SHA-256 du fichier ou, pour un PNG, de ses seuls morceaux d'image. Le dossier partagé du projet ajoute aux PNG un
    morceau « caBX » : les pixels ne changent pas, l'empreinte du fichier entier si. Même calcul que personnages/empreintes.py."""
    b = Path(chemin).read_bytes()
    h = hashlib.sha256()
    if not b.startswith(b"\x89PNG\r\n\x1a\n"):
        h.update(b)
        return h.hexdigest()
    i, dernier = 8, b""
    while i + 12 <= len(b):
        n, = struct.unpack(">I", b[i:i + 4])
        dernier = b[i + 4:i + 8]
        if i + 12 + n > len(b):
            raise ValueError(f"{Path(chemin).name} est tronqué")
        if dernier in (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"):
            h.update(b[i + 4:i + 8 + n])
        i += 12 + n
    if dernier != b"IEND":
        raise ValueError(f"{Path(chemin).name} est tronqué")
    return h.hexdigest()


def sources(noms=None) -> str:
    """Empreinte des sources de l'atelier : elle dit si des fichiers déjà faits sont encore à jour."""
    f = [ICI / f"{n}.py" for n in noms] if noms else [p for p in ICI.rglob("*.py") if not {"tests", "unreal", "scenes"} & set(p.relative_to(ICI).parts) and p.name != "rendu.py"]
    h = hashlib.sha256()
    for p in sorted(f, key=lambda q: q.relative_to(ICI).as_posix()):
        t = p.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
        h.update(f"{p.relative_to(ICI).as_posix()}\0{len(t)}\0".encode() + t)
    return h.hexdigest()


# --------------------------------------------------------------------------------------------------- textures
def bruit(taille=BRUIT) -> np.ndarray:
    """Deux bruits en trois dimensions rangés dans une seule petite image, qui se referme sur ses quatre bords.

    La matière les lit par tranches : rouge et vert sont la même image, décalée de DECALAGE ; un seul accès donne donc
    deux tranches voisines, qu'elle mélange selon la hauteur (procédé connu, décrit par Inigo Quilez). Rouge et vert :
    grandes taches de mousse, douze par tour ; bleu et alpha : son grain, vingt-quatre par tour. La moyenne vaut 0,5 et
    l'écart type 0,18 : 2,5 fois celui du bruit de Blender, pour garder huit bits utiles.
    """
    r = []
    for k, (cases, octaves) in enumerate(((12, 3), (24, 3))):
        t = Toile(1.0, 1.0, taille, ferme_v=True, graine=k + 1)
        b = t.fbm(1.0 / cases, octaves, 5, gain=0.5)
        b = (b - b.mean()) / b.std()
        b = np.clip(0.5 + 0.0725 * 2.5 * b, 0, 1)
        r += [b, np.roll(b, (-DECALAGE[1], -DECALAGE[0]), (0, 1))]
    return np.round(np.dstack(r) * 255).astype(np.uint8)


DECALAGE = (37, 17)                         # pixels entre une tranche et la suivante, premiers avec la taille de l'image


def textures(dossier: Path, taille: int, coeurs: int) -> None:
    """Peint les cinq planches si leurs sources ou leur taille ont changé, puis la texture de bruit."""
    import cv2
    temoin = dossier / "sources.json"
    vise = {"taille": taille, "sources": sources(PEINTRES)}
    attendus = [f"T_Decor_{p}_{k}.png" for p in PLANCHES for k in ("Couleur", "Normale", "ORM")] + [f"T_Decor_Grain_{k}.png" for k in grain.TUILES]
    faites = temoin.exists() and all((dossier / f).exists() for f in attendus) and json.loads(temoin.read_text()) == vise
    if not faites:
        temoin.unlink(missing_ok=True)
        matieres.produit(dossier, taille, coeurs=coeurs)
        grain.ecrit(dossier)
        temoin.write_text(json.dumps(vise))
    if not cv2.imwrite(str(dossier / "T_Decor_Bruit.png"), cv2.cvtColor(bruit(), cv2.COLOR_RGBA2BGRA)):
        raise OSError("T_Decor_Bruit.png n'a pas pu être écrite")


# ---------------------------------------------------------------------------------------------------- modèles
def sphere(m) -> float:
    """Rayon de la sphère qui entoure l'objet, centrée comme le fait Unreal sur le milieu de sa boîte."""
    a, b = m.boite()
    return float(np.linalg.norm(m.v - (a + b) / 2, axis=1).max())


def ecran(rayon: float, metres: float) -> float:
    """Part de l'écran que l'objet occupe à cette distance : c'est le seuil qu'Unreal attend pour changer de niveau."""
    return 1.0 if metres <= 0 else round(min(1.0, ECRAN * rayon / metres), 5)


def boite(points) -> list:
    """Plus petite boîte droite autour d'un volume, tournée autour de la verticale : centre, cap et côtés d'Unreal, en centimètres."""
    import cv2
    p = np.asarray(points, float)
    (x, y), (l, h), a = cv2.minAreaRect(p[:, :2].astype(np.float32))
    bas, haut = p[:, 2].min(), p[:, 2].max()
    return [[round(100 * x, 2), round(-100 * y, 2), round(50 * (bas + haut), 2)], round(-a, 2), [round(100 * l, 2), round(100 * h, 2), round(100 * (haut - bas), 2)]]


def mince(m) -> float:
    """Part de la surface faite de fils et de brins : de loin, Nanite les ferait disparaître si rien ne lui demande de garder leur surface."""
    z = usure.zones(m)
    fins = np.array([n in FINS for _, n in usure.noms_zones()])[z] | usure.feuillage(m, z)
    a = m.v[m.t]
    aire = np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1)
    return float(aire[fins].sum() / aire.sum())


def modele(cle: str, variante: str, dossier: str | None = None, rayons=72) -> dict:
    """Construit un objet, contrôle chaque niveau, écrit ses fichiers et rend sa ligne du manifeste."""
    f = catalogue.charge()[cle]
    p = catalogue.fabrique(cle, variante, rayons=rayons)
    nom = f.modele(variante)
    lods = niveaux.decline(p.m, f.graine(variante) % 1000)
    e = [f"{x} (vent)" for x in controle.decroches(p.m)]
    for i, m in enumerate(lods):
        e += [f"niveau {i} : {x}" for x in controle.sain(m)]
    if len(lods[0].t) > f.budget:
        e.append(f"{len(lods[0].t)} triangles pour un budget de {f.budget}")
    if any(len(a.t) <= len(b.t) and len(b.t) for a, b in zip(lods, lods[1:])):
        e.append(f"un niveau n'allège rien : {[len(m.t) for m in lods]}")
    if not all(len(m.t) for m in lods):
        e.append("un niveau est vide")
    if e:
        raise ValueError(f"{nom} : " + " ; ".join(e))
    base = lods[0]
    R, (bas, haut) = sphere(base), base.boite()
    lieux = [sortie.emplacements(m) for m in lods]
    noms = list(sortie.EMPLACEMENTS)
    for i, m in enumerate(lods):
        if dossier:
            sortie.ecrit(Path(dossier) / "modeles" / fichier(nom, i), sortie.glb(nom, m, p.corps if i == 0 else (), not p.pendu))
    vent = sortie.au_vent(base, lieux[0])
    slots = [n for k, n in enumerate(noms) if (lieux[0] == k).any()]
    cm = lambda q: [round(100 * q[0], 2), round(-100 * q[1], 2), round(100 * q[2], 2)]
    return {
        "id": nom, "objet": cle, "variante": variante, "nom": f.nom, "famille": f.famille, "zones": list(f.zones),
        "niveaux": [{"fichier": f"modeles/{fichier(nom, i)}", "triangles": len(m.t), "sommets": sum(len(np.unique(m.t[z == k])) for k in np.unique(z)),
                     "metres": n.metres, "ecran": ecran(R, n.metres), "matieres": [x for k, x in enumerate(noms) if (z == k).any()]}
                    for i, (m, z, n) in enumerate(zip(lods, lieux, niveaux.NIVEAUX))],
        "taille_m": [round(float(q), 3) for q in haut - bas], "bornes_cm": [cm((bas[0], haut[1], bas[2])), cm((haut[0], bas[1], haut[2]))], "rayon_cm": round(100 * R, 2),
        "matieres": slots, "au_vent": vent, "souplesse": round(float(base.c[:, VENT].max()), 3) if vent else 0.0,
        "collisions": len(p.corps), "boites_cm": [boite(c) for c in p.corps], "pendu": p.pendu, "nanite": True, "ajoure": mince(base) > 0.25, "secours": round(min(1.0, SECOURS / len(base.t)), 4),
        "coupure_cm": int(round(np.clip(320 * R, 40, 400), -1) * 100), "budget": f.budget,
        "feux": [{"nom": f"Feu_{i + 1}", "cm": cm(q["position"]), "force": q["force"], "rayon_cm": round(100 * q["rayon_m"]), "couleur": q["couleur"], "sorte": q["sorte"]} for i, q in enumerate(p.feux)],
        "prises": [{"nom": k, "cm": cm(q)} for k, q in p.prises.items()],
    }


def fichier(nom: str, niveau: int) -> str:
    return f"{nom}.glb" if niveau == 0 else f"{nom}_LOD{niveau}.glb"


def _un(q):
    try:
        return modele(*q), None
    except Exception as e:                  # l'erreur revient avec le nom de l'objet, et les autres finissent
        return None, f"{q[0]}:{q[1]} : {type(e).__name__} : {e}"


def modeles(dossier: Path | None, cles=None, coeurs=4, rayons=72, dit=lambda t: None) -> list[dict]:
    f = catalogue.charge()
    inconnues = set(cles or ()) - set(f)
    if inconnues:
        raise KeyError(f"objets inconnus : {sorted(inconnues)}")
    liste = [(k, v, str(dossier) if dossier else None, rayons) for k, q in f.items() if not cles or k in cles for v in q.variantes]
    r, rates = [], []
    os.environ["NUMBA_NUM_THREADS"] = "1"
    with multiprocessing.get_context("spawn").Pool(min(coeurs, len(liste))) as pool:
        for i, (x, e) in enumerate(pool.imap(_un, liste, 1)):
            (rates if e else r).append(e or x)
            if (i + 1) % 25 == 0:
                dit(f"{i + 1} sur {len(liste)}")
    if rates:
        raise ValueError("objets refusés :\n  " + "\n  ".join(rates))
    return r


# --------------------------------------------------------------------------------------------------- manifeste
def _vignettes() -> list:
    """Les compositions, prêtes à poser : centimètres d'Unreal, cap en degrés autour de la verticale."""
    r = []
    for v in vignettes.registre():
        pose = lambda q: {"cm": [round(100 * q["position_m"][0], 1), round(-100 * q["position_m"][1], 1), round(100 * q["position_m"][2], 1)], "cap": -q["cap_deg"]}
        r.append({**{k: v[k] for k in ("id", "nom", "histoire", "recit")}, "objets": [{"modele": q["modele"], **pose(q)} for q in v["objets"]],
                  "traces": [{"trace": q["trace"], **pose(q)} for q in v["traces"]]})
    return r


def manifeste(dossier: Path, liste: list, taille: int) -> dict:
    pl = matieres.planches()
    noms = [(f"T_Decor_{p}_{k}", k) for p in PLANCHES for k in ("Couleur", "Normale", "ORM")] + [(f"T_Decor_Grain_{k}", "Grain") for k in grain.TUILES] + [("T_Decor_Bruit", "Bruit")]
    tx = {n: {"fichier": f"textures/{n}.png", "srgb": REGLAGES[k][0], "compression": REGLAGES[k][1], "groupe": REGLAGES[k][2]} for n, k in noms}
    fichiers = [t["fichier"] for t in tx.values()] + ["essai/SM_Decor_Mire.glb"] + [n["fichier"] for m in liste for n in m["niveaux"]]
    lue = sortie.lit((dossier / "essai/SM_Decor_Mire.glb").read_bytes())["SM_Decor_Mire"][0]
    marches = [[round(float(x), 5) for x in lue["TEXCOORD_1"][4 * i]] for i in range(9)]
    if np.abs(lue["TEXCOORD_1"].reshape(9, 4, 2) - np.array(marches)[:, None]).max() > 1e-4:
        raise ValueError("mire : les quatre coins d'une marche ne disent pas la même chose, l'import la refuserait")
    return {
        "schema": SCHEMA, "lot": LOT, "sources": sources(),
        "repere": "Unreal : X vers la droite, Y vers l'avant de l'objet, Z vers le haut, en centimètres ; pivot au sol, ou à l'attache si « pendu »",
        "textures": tx, "planches": {p: {"cote_m": pl[p].cote, "alpha": {"Etoffe": "opacite", "Vivant": "opacite", "Jardin": "lumiere_traverse"}.get(p, "lueur")} for p in PLANCHES}, "matiere": matiere.description(),
        "mire": {"fichier": "essai/SM_Decor_Mire.glb", "bornes_cm": [[0, 0, 0], [89, 24, 9]], "collisions": 1, "uv1": marches},
        "modeles": liste, "traces": traces.registre(), "vignettes": [v for v in _vignettes() if {o["modele"] for o in v["objets"]} <= {m["id"] for m in liste}],
        "sha256": {f: empreinte(dossier / f) for f in sorted(fichiers)},
    }


def envoi(nom: str) -> dict:
    """Un envoi vers Unreal : ses objets et la place qu'ils prennent dans la carte (`envois/`)."""
    if not nom.replace("_", "").isalnum():
        raise ValueError(f"nom d'envoi refusé : {nom}")
    q = json.loads((ICI / "envois" / f"{nom}.json").read_text(encoding="utf-8"))
    return q


def expedie(dossier: Path, nom: str, taille=2048, coeurs=None, rayons=72, dit=print) -> dict:
    """Le lot, ses FBX, le plan de pose et le script d'import : tout ce que l'éditeur attend, dans un seul dossier."""
    from . import fbx
    from .scenes import poses
    q = envoi(nom)
    plan, f = poses.developpe(q["plan"]), catalogue.charge()
    absents = poses.modeles(plan) - {f[k].modele(v) for k in q["objets"] for v in f[k].variantes}
    if absents:                                                # dit avant les deux minutes de fabrication
        raise ValueError(f"le plan pose des modèles absents de l'envoi : {sorted(absents)}")
    livre(dossier, taille, q["objets"], coeurs, rayons, dit, lot=nom)
    r = fbx.lot(dossier, coeurs, dit)
    sortie.ecrit(dossier / "plan.json", poses.ecrit(plan).encode())
    shutil.copyfile(ICI / "unreal" / "importe_decors.py", dossier / "importe_decors.py")
    return r


def livre(dossier: Path, taille=2048, cles=None, coeurs=None, rayons=72, dit=print, lot=LOT) -> dict:
    coeurs = coeurs or os.cpu_count() or 1
    t = time.time()
    (dossier / "manifeste.json").unlink(missing_ok=True)       # tant que tout n'est pas refait, le lot n'est pas livrable
    dossier.mkdir(parents=True, exist_ok=True)
    textures(dossier / "textures", taille, coeurs)
    dit(f"textures : {time.time() - t:.0f} s")
    for d in ("modeles", "fbx"):
        if (not cles or lot != LOT) and (dossier / d).exists():
            shutil.rmtree(dossier / d)                         # un objet retiré du catalogue ne doit pas rester dans le lot
    sortie.ecrit(dossier / "essai" / "SM_Decor_Mire.glb", sortie.mire())
    liste = modeles(dossier, cles, coeurs, rayons, dit)
    for m in liste:                                            # relus sur le disque : c'est ce fichier-là que le jeu recevra
        for n in m["niveaux"]:
            lu = sortie.lit((dossier / n["fichier"]).read_bytes())
            if sum(len(q["indices"]) for q in lu[m["id"]]) != n["triangles"]:
                raise ValueError(f"{n['fichier']} : triangles perdus à l'écriture")
            if any(np.ptp(np.floor(q["TEXCOORD_1"][:, 0][q["indices"]]), axis=1).any() for q in lu[m["id"]]):
                raise ValueError(f"{n['fichier']} : un triangle mêle deux classes d'usure, la matière en lirait une troisième")
    r = manifeste(dossier, liste, taille) | {"lot": lot}
    sortie.ecrit(dossier / "manifeste.json", (json.dumps(r, ensure_ascii=False, indent=1) + "\n").encode())
    s = [sum(m["niveaux"][i]["triangles"] for m in liste) for i in range(3)]
    dit(f"{len(liste)} modèles, {s[0]} / {s[1]} / {s[2]} triangles, {sum(p.stat().st_size for p in dossier.rglob('*') if p.is_file()) / 1e6:.0f} Mo, {time.time() - t:.0f} s")
    return r


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--sortie", type=Path, required=True)
    a.add_argument("--taille", type=int, default=2048, choices=(512, 1024, 2048, 4096))
    a.add_argument("--objet", action="append")
    a.add_argument("--envoi")
    a.add_argument("--coeurs", type=int)
    q = a.parse_args(argv)
    try:
        dit = lambda t: print(t, flush=True)
        if q.envoi:
            expedie(q.sortie, q.envoi, q.taille, q.coeurs, dit=dit)
        else:
            livre(q.sortie, q.taille, q.objet, q.coeurs, dit=dit)
    except (ValueError, KeyError, OSError) as e:
        print(f"livraison refusée : {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
