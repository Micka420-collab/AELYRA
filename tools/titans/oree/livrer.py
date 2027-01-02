"""Met le Titan d'Oréa vu du Pont coupé au format d'Unreal : FBX en mètres de la carte, textures, manifeste vérifié par l'importateur.

    python -m tools.titans.oree.livrer DOSSIER            écrit DOSSIER/SM_Oree_*.fbx, T_Oree_*.png et pont-coupe.json

Les places, normales et UV sont arrondies (8 mm, 1/256, 1/16384) : l'œil n'y voit rien et le fichier fond de moitié.
Masques dans la couleur des sommets, linéaires : R exposition, V mousse, B lichen turquoise, A corne. Aucun fichier ne porte de matière.
"""
import json
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import numpy as np
from PIL import Image

from tools.titans.corps import lointain as LO
from .lieux import ici

D = ici("")
ICI = Path(LO.__file__).resolve().parents[1] / "unreal"                  # les modes d'emploi et l'importateur
MATIERES = {"Tete": "M_AEL_ORE_Peau", "Cou": "M_AEL_ORE_Peau", "Epaule": "M_AEL_ORE_Peau", "PatteSud": "M_AEL_ORE_Peau", "Levre": "M_AEL_ORE_Carapace",
            "Ecus": "M_AEL_ORE_Carapace", "Yeux": "M_AEL_ORE_Oeil", "Mousse": "M_AEL_ORE_Mousse", "Vie": "M_AEL_ORE_Vie", "Filets": "M_AEL_ORE_Eau"}
PRES = {"Peau": 4.0, "Corne": 4.0, "Carapace": 6.0, "Mousse": 3.0}
LIMITE = 24_500_000


def arrondir(P, N, UV):
    return np.round(P * 128) / 128, np.round(N * 256) / 256, np.round(UV * 16384) / 16384


def pieces():
    """(nom, P, T, N par coin, UV par coin, masques par sommet, textures)"""
    z = np.load(D + "livre.npz")
    nu = np.linalg.norm(z["N"], axis=1) < .5
    Nf = np.cross(z["M"][z["F"][:, 1]] - z["M"][z["F"][:, 0]], z["M"][z["F"][:, 2]] - z["M"][z["F"][:, 0]])
    Nf /= np.maximum(np.linalg.norm(Nf, axis=1, keepdims=True), 1e-12)
    for p, nom in enumerate(("Tete", "Cou")):
        q = z["pl"] == p
        F = z["F"][q]
        N = np.where(nu[F][..., None], Nf[q][:, None], z["N"][F])
        k, i = np.unique(F, return_inverse=True)
        yield nom, z["M"][k], i.reshape(-1, 3), N, z["UV"][q], z["col"][k], nom
    for nom in ("Epaule", "Levre", "PatteSud", "Ecus"):
        z = np.load(D + f"piece_{nom}.npz")
        yield nom, z["P"], z["T"], z["N"], z["UV"], z["C"], nom
    z = np.load(D + "oeil.npz")
    yield "Yeux", z["P"], z["T"], z["N"], z["UV"], np.tile(np.float32([1, 0, 0, 0]), (len(z["P"]), 1)), "Oeil"
    for nom in ("Mousse", "Vie", "Filets"):
        z = np.load(D + f"{nom.lower()}.npz")
        yield nom, z["P"], z["T"], z["N"], z["UV"], z["C"], nom if nom != "Filets" else None


def largeur(P, T, UV):
    """Largeur de la planche en mètres : racine du rapport des aires, au milieu des triangles."""
    a = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1)
    d, e = UV[:, 1] - UV[:, 0], UV[:, 2] - UV[:, 0]
    b = np.abs(d[:, 0] * e[:, 1] - d[:, 1] * e[:, 0])
    return float(np.sqrt(np.median(a[b > 1e-14] / b[b > 1e-14])))


def couper(P, T, n):
    """Coupe une pièce trop lourde en n tranches d'égal poids, d'ouest en est."""
    c = P[T].mean(1)[:, 0]
    b = np.quantile(c, np.linspace(0, 1, n + 1)[1:-1])
    return np.searchsorted(b, c)


def sans_doubles(T):
    """Vrai pour les triangles à garder. Deux triangles sur les mêmes trois points : les importateurs en jettent un, au hasard. Un double exact ne reste
    qu'une fois ; une lame sans épaisseur, dos à dos, s'en va toute entière, et la surface reste jointe dessous."""
    r = T[np.arange(len(T))[:, None], (T.argmin(1)[:, None] + np.arange(3)) % 3]
    envers = r[:, 1] > r[:, 2]
    s = np.sort(T, 1)
    _, i, q = np.unique(s, axis=0, return_index=True, return_inverse=True)
    q = q.ravel()
    faces = np.stack([np.bincount(q, ~envers), np.bincount(q, envers)], 1)
    garde = np.zeros(len(T), bool)
    for c in (0, 1):                                                     # le premier de chaque sens, s'il n'a pas son contraire en face
        k = np.flatnonzero(envers == c)
        _, j = np.unique(q[k], return_index=True)
        garde[k[j]] = faces[q[k[j]], 1 - c] == 0
    return garde


def notice(sortie):
    """Le mode d'emploi, rempli avec les vrais chiffres du manifeste, et ce que le fil d'Unreal doit trouver à côté."""
    m = json.loads((sortie / "pont-coupe.json").read_text(encoding="utf-8"))
    fbx, images = [f for f in m["fichiers"] if f["fichier"].endswith(".fbx")], [f for f in m["fichiers"] if "cote" in f]
    nombre = lambda n: f"{n:,}".replace(",", " ")
    ligne = lambda f: f"| `{f['fichier']}` | {nombre(f['triangles'])} | `{f['matieres'][0]}` | " + (f"`{f['textures']}_*` |" if f.get("textures") else "aucune |")
    memoire = lambda plafond: str(round(sum(min(f["cote"] / 4096, plafond) ** 2 * 22.4 for f in images)))
    t = (ICI / "LISEZ-MOI-oree-pont-coupe.md").read_text(encoding="utf-8")
    for a, b in (("@TRIANGLES@", nombre(m["triangles"])), ("@TABLE@", "\n".join(["| Fichier | Triangles | Matière | Images |", "|---|---|---|---|", *map(ligne, fbx)])), ("@MEMOIRE4K@", memoire(1)), ("@MEMOIRE2K@", memoire(.5))):
        assert a in t, a
        t = t.replace(a, b)
    (sortie / "LISEZ-MOI.md").write_text(t, encoding="utf-8")
    shutil.copy(ICI / "importe_lointain.py", sortie / "importe_lointain.py")
    shutil.copy(D + "places.json", sortie / "places.json")


def principal(sortie: Path):
    sortie.mkdir(parents=True, exist_ok=True)
    fiches, total, metres = [], 0, {}
    fabrique = ProcessPoolExecutor(3, mp_context=get_context("spawn"))   # les images se compressent pendant que Blender écrit les maillages
    images = {}
    for nom in ("Tete", "Cou", "Epaule", "Levre", "PatteSud", "Ecus", "Oeil", "Mousse", "Vie"):
        for s in ("BC", "N", "ORM", "eclat"):
            a = Path(D + f"{nom}_{s}.png")
            if a.exists():
                images[nom, s] = fabrique.submit(image, a, sortie / f"T_Oree_{nom}_{'E' if s == 'eclat' else s}.png", 2048 if s == "ORM" or nom == "PatteSud" else 4096, srvb=s == "BC", normale=s == "N")
    for nom, m in PRES.items():
        for s in ("D", "N"):
            images["Pres_" + nom, s] = fabrique.submit(image, Path(D + f"pres_{nom}_{s}.png"), sortie / f"T_Oree_Pres_{nom}_{s}.png", srvb=False, normale=s == "N", metres=m)
    seuls = set(sys.argv[2:])
    for nom, P, T, N, UV, C, cartes in pieces():
        if seuls and nom not in seuls:
            continue
        metres[cartes] = largeur(np.asarray(P, float), T, np.asarray(UV, float))
        P, N, UV = arrondir(np.asarray(P, float), np.asarray(N, float), np.asarray(UV, float))
        C = np.round(np.clip(C, 0, 1) * 255) / 255
        plat = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) < 1e-5
        bon = ~plat
        bon[bon] = sans_doubles(T[bon])
        T, N, UV = T[bon], N[bon], UV[bon]
        poids = len(T) * 37                                              # estimation ; corrigée sur le fichier écrit
        n = max(1, int(np.ceil(poids / LIMITE)))
        while True:
            part, faits = couper(P, T, n), []
            for i in range(n):
                q = part == i
                k, t = np.unique(T[q], return_inverse=True)
                f = sortie / f"SM_Oree_{nom}{'' if n == 1 else '_%d' % (i + 1)}.fbx"
                LO.ecrire_fbx(f, f.stem, P[k].astype(np.float32), t.reshape(-1, 3).astype(np.int32), N[q].astype(np.float32), UV[q].astype(np.float32), C[k].astype(np.float32), [MATIERES[nom]])
                faits.append((f, P[k], t.reshape(-1, 3)))
            if max(f.stat().st_size for f, _, _ in faits) <= LIMITE:
                break
            for f, _, _ in faits:
                f.unlink()
            n += 1
        for f, p, t in faits:
            fiches.append(LO.fiche(f, p, t, [MATIERES[nom]], **({"textures": f"T_Oree_{cartes}"} if cartes else {})))
            total += len(t)
            print("%-26s %8d triangles  %5.1f Mo" % (f.name, len(t), f.stat().st_size / 1e6), flush=True)
    for (nom, _), x in images.items():
        fiches.append({**x.result(), **({"metres": round(metres[nom], 1)} if nom in metres and nom not in ("Mousse", "Vie") else {})})
    fabrique.shutdown()
    (sortie / "pont-coupe.json").write_text(json.dumps({"titan": "Oree", "vue": "PontCoupe", "repere": "mètres de la carte, x est, y nord, z haut, mer à 0 ; poser à l'origine", "triangles": total,
                                                        "masques": "R exposition, V mousse, B lichen turquoise, A corne (linéaires)", "fichiers": fiches}, ensure_ascii=False, indent=1))
    if not seuls:
        notice(sortie)
    print(total, "triangles,", round(sum(x["octets"] for x in fiches) / 1e6), "Mo")


def alleger(a):
    """Une image sur 7 bits par voie, arrondie au pair le plus proche : 128, la normale plate, et 255 ne bougent pas. L'écart reste d'un pas sur 255."""
    return np.where(a == 255, 255, np.minimum((a.astype(np.int16) + (a & 2 > 0)) // 2 * 2, 254)).astype(np.uint8)


def image(source, but, plafond=4096, **plus):
    with Image.open(source) as plein:
        plein.load()
        im = plein.reduce(plein.size[0] // plafond) if plein.size[0] > plafond else plein.copy()
        reduite = im.size[0] < plein.size[0]
    if plus.get("normale"):                                              # le bleu ne porte rien : Unreal le recalcule, et le fichier perd un quart de son poids
        a = np.array(im.convert("RGB"))
        if reduite:                                                      # une moyenne raccourcit la normale : on lui rend sa longueur
            n = a / 127.5 - 1
            a = np.clip((n / np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6) * .5 + .5) * 255 + .5, 0, 255).astype(np.uint8)
        a[..., 2] = 255
        im = Image.fromarray(a)
    im.save(but, optimize=False, compress_level=7)
    if but.stat().st_size > LIMITE:                                      # trop lourd pour le dossier partagé : un bit de moins par voie, moins d'un demi-degré d'écart
        im = Image.fromarray(alleger(np.array(im)))
        im.save(but, optimize=False, compress_level=9)
        assert but.stat().st_size <= LIMITE, f"{but.name} pèse encore {but.stat().st_size / 1e6:.1f} Mo"
    return {"fichier": but.name, "octets": but.stat().st_size, "sha256": LO.empreinte(but), "cote": im.size[0], **plus}


if __name__ == "__main__":
    principal(Path(sys.argv[1]))
