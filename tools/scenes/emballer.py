"""Réunit ce que cuire.py, maillages.py et sons.py ont fait, en un paquet qu'Unreal peut monter d'un seul script.

    python tools/scenes/emballer.py <fiche.json> <matieres.json> <dossier cuit> <dossier des sons> <paquet> [--zip 24]

Écrit <paquet>/scene.json, copie les fichiers, et refuse tout fichier absent, vide ou changé depuis sa fabrication.
--zip : range le paquet en archives d'au plus ce nombre de mégaoctets, pour l'envoi au PC, et fait une petite archive
        pour la sonde seule.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gst  # noqa: E402

LIEU = ("eau", "foule", "amarre", "lanternes")
MARGES = {"voile": 900, "lanternes": 900, "cordages": 3500, "objets": 700, "menus": 300, "vapeurs": 900, "filets": 3000}
REGLAGES = "/Game/Aelyra/Musique/Reglages/"
AUDIO = Path(__file__).resolve().parents[2] / "design" / "audio" / "sources.json"


def matieres(chemin):
    """La fiche des matières ; un code long y est écrit ligne par ligne, et « comme » reprend une autre matière, aux différences près."""
    l = json.loads(Path(chemin).read_text("utf-8"))["matieres"]
    for nom, m in list(l.items()):
        if "comme" in m:
            l[nom] = {**l[m["comme"]], **{k: v for k, v in m.items() if k != "comme"}}
    for m in l.values():
        m["sorties"] = {k: v if isinstance(v, str) else "\n".join(v) for k, v in m["sorties"].items()}
    return l


def empreinte(f):
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()


def temoins(chemin, os_, instants=(0., 15., 40., 52., 79., 91., 112.), voulus=("hand_r", "hand_l", "head", "foot_l")):
    """Où sont quelques os, à quelques instants : Unreal doit retrouver les mêmes places."""
    h, q, places, echelles, _ = gst.relire(chemin)
    place, parent = {o[0]: np.array(o[2]) for o in os_}, {o[0]: o[1] for o in os_}
    r = []
    for t in instants:
        k = int(round(t * h["ips"]))
        if k >= h["images"]:
            continue
        R, X, S = {}, {}, {}
        for i, o in enumerate(h["os"]):
            a, x, s = gst.rotations(q[k, i]), places[o][k] if o in places else place[o] - place[parent[o]], echelles[o][k] if o in echelles else 1.
            p = parent[o]
            R[o], X[o], S[o] = (a, x, s) if p is None else (R[p] @ a, X[p] + S[p] * (R[p] @ x), S[p] * s)
        for o in [v for v in voulus if v in X] or [os_[len(os_) // 2][0], os_[-1][0]]:
            r.append([round(k / h["ips"], 4), o, X[o].round(3).tolist()])
    return r


def marques(fiche):
    """Chaque endroit où un rôle pose les pieds : de quoi mesurer le sol de la vraie carte."""
    import arrivee
    sc, r = arrivee.Scene(fiche), []
    for nom, (_, jeu, fin) in sc.roles.items():
        vus = []
        for t in sorted({0., 20., 47., 53., 79., 91., 112., *np.arange(0, fiche["duree"], .75)}):
            if fin and t >= fin:
                break
            p = np.asarray(jeu(t)[0].get("ici", (0, 0, 0)), float)
            if all(np.linalg.norm(p - v) > .5 for v in vus):
                vus.append(p)
                r.append([f"{nom} à {t:g} s", round(p[0] * 100, 1), round(p[1] * 100, 1)])
    return r


def bandes(d, scene, sortie):
    """Trois pistes pour la séquence : la musique, le lieu, les gestes."""
    import sons
    d, sortie = Path(d), Path(sortie)
    f = {p.stem.rsplit("_", 1)[-1]: p for p in d.glob(f"{scene}_bruits_*.wav")}
    if not set(LIEU) < set(f) or not (d / f"{scene}_musique.wav").exists():
        raise FileNotFoundError(f"{d} : pistes de bruits ou de musique absentes ; relancer sons.py avec --corps et --musique")
    groupes = {"musique": [d / f"{scene}_musique.wav"], "lieu": [f[k] for k in LIEU], "gestes": [p for k, p in sorted(f.items()) if k not in LIEU]}
    r = []
    for nom, l in groupes.items():
        x = sum(sons.lire(p) for p in l)
        c = sortie / f"S_Scene_{scene}_{nom}.wav"
        sons.ecrire(c, sons.limiter(x))
        r.append({"fichier": f"sons/{c.name}", "sha256": empreinte(c), "submix": REGLAGES + {"musique": "SMX_Musique", "lieu": "SMX_Ambiance", "gestes": "SMX_Effets"}[nom]})
    return r


def credits(son, sources=AUDIO):
    """Les crédits des bruits et de la musique, et l'avis entier des licences qui l'exigent."""
    t = "\n".join((Path(son) / f).read_text("utf-8") for f in ("CREDITS.md", "CREDITS-MUSIQUE.md"))
    l = json.loads(Path(sources).read_text("utf-8"))["banques"]
    avis = [(x["titre"], x["avis"]) for x in l.values() if x.get("avis") and x["titre"] in t]
    if t.count("joindre l'avis de licence entier") > len(avis):
        raise ValueError(f"un avis de licence manque : {sources} ne l'a pas")
    return t + "".join(f"\n## Avis de licence : {n}\n\n{a}\n" for n, a in avis)


def emballer(fiche, fiche_matieres, cuit, son, paquet):
    fiche, cuit, p = json.loads(Path(fiche).read_text("utf-8")), Path(cuit), Path(paquet)
    c = json.loads((cuit / "cuisson.json").read_text("utf-8"))
    if c["fautes"]:
        raise ValueError("la cuisson a des fautes : " + " ; ".join(c["fautes"]))
    if p.exists():
        shutil.rmtree(p)
    for d in ("gestes", "maillages", "images", "sons"):
        (p / d).mkdir(parents=True)

    def copier(f):
        a = cuit / f["fichier"]
        if empreinte(a) != f["sha256"]:
            raise ValueError(f"{a} a changé depuis sa fabrication")
        shutil.copyfile(a, p / f["fichier"])
    m = {}
    for j in sorted((cuit / "maillages").glob("*.json")):
        l = json.loads(j.read_text("utf-8"))
        d = c["maillages"].get(j.stem)
        if d is None and not j.stem.startswith("decor_"):
            continue
        for f in l:
            copier(f)
        m[j.stem] = {"fichiers": [{k: f[k] for k in ("fichier", "sha256", "points", "triangles", "matieres")} for f in l]}
        if d:
            m[j.stem] |= {"os": d["os"], "genre": d["genre"], "bornes": 1. if d["genre"] in MARGES else 1.6, "marge": MARGES.get(d["genre"], 0)}
    absents = set(c["maillages"]) - set(m)
    if absents:
        raise FileNotFoundError("maillages absents : " + ", ".join(sorted(absents)))
    for g in c["gestes"]:
        copier(g)
        g["temoins"] = temoins(cuit / g["fichier"], c["maillages"][g["maillage"]]["os"])
    images = []
    for f in sorted((cuit / "images").glob("*.png")):
        shutil.copyfile(f, p / "images" / f.name)
        images.append({"fichier": "images/" + f.name, "sha256": empreinte(p / "images" / f.name), "couleur": "Voile" not in f.name})
    mat = matieres(fiche_matieres)
    vues = {q.removeprefix("S_") for x in m.values() for f in x["fichiers"] for q in f["matieres"]} | {x["matiere"] for x in c.get("titan", [])}
    if vues - set(mat):
        raise ValueError("matières sans définition : " + ", ".join(sorted(vues - set(mat))))
    r = {"schema_version": 1, "scene": c["scene"], "nom_asset": "Arrivee", "ips": c["ips"], "images": c["images"], "origine": c["origine"], "capteur": c["capteur"], "sonde": ["vadrille", "objets"], "images_source": images, "matieres": {k: v for k, v in mat.items() if k in vues}, "maillages": m, "gestes": c["gestes"], "cameras": c["cameras"], "lumieres": c["lumieres"], "titan": c.get("titan", []), "cacher": fiche.get("cacher", {}).get("noms", []),
         "sons": bandes(son, c["scene"], p / "sons"), "marques": marques(fiche), "photos": fiche["photos"]}
    r["empreinte"] = hashlib.sha256(json.dumps(r, sort_keys=True).encode()).hexdigest()
    (p / "scene.json").write_text(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    for f in ("construire_scene.py", "capturer_scene.py", "LISEZMOI.md"):
        shutil.copyfile(Path(__file__).parent / "unreal" / f, p / f)
    (p / "CREDITS.md").write_text(credits(son), "utf-8")
    (p / "etat.json").write_text(json.dumps({"scene": c["scene"], "empreinte": r["empreinte"], "faux_editeur": "tests/scenes/test_unreal.py", "vrai_editeur": "sonde réussie dans Unreal 5.9.0 le 2 janvier 2027 ; scène entière jamais montée"}, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return r


def ranger(paquet, mo):
    """Des archives que l'on ouvre toutes au même endroit."""
    p = Path(paquet)
    for a in p.parent.glob(p.name + "-[0-9][0-9].zip"):
        a.unlink()
    lots, poids = [[]], 0
    for f in sorted((f for f in p.rglob("*") if f.is_file()), key=lambda f: -f.stat().st_size):
        t = f.stat().st_size
        ou = next((l for l in lots if sum(q.stat().st_size for q in l) + t < mo * 1e6), None)
        if ou is None:
            ou = []
            lots.append(ou)
        ou.append(f)
    for i, l in enumerate(q for q in lots if q):
        with zipfile.ZipFile(p.parent / f"{p.name}-{i + 1:02d}.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for f in l:
                z.write(f, f.relative_to(p).as_posix())
    return sorted(p.parent.glob(p.name + "-[0-9][0-9].zip"))


def sonder(paquet):
    """Une seule petite archive, avec ce que lit le mode « sonde » et rien d'autre : trois minutes d'éditeur, un seul fichier à copier."""
    p = Path(paquet)
    s = json.loads((p / "scene.json").read_text("utf-8"))
    g = [x for x in s["gestes"] if x["id"] in s["sonde"]]
    l = {"scene.json", "construire_scene.py", "capturer_scene.py", "LISEZMOI.md", "CREDITS.md", "etat.json"} | {x["fichier"] for x in s["images_source"]} | {x["fichier"] for x in g}
    l |= {f["fichier"] for x in g for f in s["maillages"][x["maillage"]]["fichiers"]}
    z = p.parent / f"{p.name}-sonde.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as a:
        for f in sorted(l):
            a.write(p / f, f)
    return z


def main():
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for a in ("fiche", "matieres", "cuit", "sons", "paquet"):
        q.add_argument(a)
    q.add_argument("--zip", type=float)
    a = q.parse_args()
    r = emballer(a.fiche, a.matieres, a.cuit, a.sons, a.paquet)
    t = sum(f.stat().st_size for f in Path(a.paquet).rglob("*") if f.is_file())
    print(f"{len(r['maillages'])} maillages, {len(r['gestes'])} gestes, {len(r['cameras'])} caméras, {len(r['lumieres'])} lampes, {len(r['marques'])} marques au sol, {t / 1e6:.0f} Mo")
    if a.zip:
        for z in [*ranger(a.paquet, a.zip), sonder(a.paquet)]:
            print(z.name, round(z.stat().st_size / 1e6, 1), "Mo")


if __name__ == "__main__":
    main()
