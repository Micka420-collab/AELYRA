"""Réunit l'aperçu des attaques en une seule page, sans rien charger d'Internet.

    pip install numpy ziglang==0.17.1
    python native/vfx/apercu/construire.py corps.json dossier_images page.html [scene]

corps.json vient de tools/vfx/mannequin.py, les images de tools/vfx/textures.py. scene : un nom de design/vfx/scenes
(epee par défaut) ou un chemin. Le moteur C++ compilé et les gestes cuits sont gardés d'une fois sur l'autre tant que
rien n'a changé : refaire la page après une retouche de fiche prend une seconde.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

RACINE = Path(__file__).resolve().parents[3]
ICI = Path(__file__).resolve().parent
VFX = RACINE / "design/vfx"
CACHE = Path(os.environ.get("AELYRA_VFX_CACHE", Path(tempfile.gettempdir()) / "aelyra-vfx"))
SOURCES = [ICI / "web_api.cpp", *(RACINE / f"native/vfx/{n}.cpp" for n in ("formula", "library", "scene"))]
EXPORTS = ("vx_alloc", "vx_free", "vx_request", "vx_places", "vx_layer_size", "vx_reset", "vx_load", "vx_errors", "vx_ready", "vx_play", "vx_follow", "vx_hit", "vx_stop", "vx_clear",
           "vx_gesture_time", "vx_collect", "vx_layers", "vx_sounds", "vx_bodies", "vx_lights", "vx_screen", "vx_formula", "vx_formula_names", "vx_value", "vx_text")
sys.path.insert(0, str(RACINE / "tools/vfx"))


def garder(nom, empreinte, faire):
    """Rend le fichier déjà calculé pour ces mêmes entrées, ou le calcule."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{nom}-{hashlib.sha256(empreinte).hexdigest()[:24]}"
    if not f.exists():
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:  # écrit à côté puis renommé : deux constructions en même temps ne se gênent pas
            provisoire = Path(tmp) / nom
            faire(provisoire)
            provisoire.replace(f)
    return f


def moteur():
    options = ["-target", "wasm32-wasi", "-std=c++17", "-O2", "-s", "-Wall", "-Wextra", "-Werror", "-fno-exceptions", "-fno-rtti", "-ffp-contract=off", "-mexec-model=reactor", *(f"-Wl,--export={e}" for e in EXPORTS)]
    entrees = [*SOURCES, RACINE / "native/vfx/effects.h", RACINE / "native/vfx/formula.h", RACINE / "native/combat/json.h"]
    empreinte = "\0".join(options).encode() + b"".join(f.read_bytes() for f in entrees)
    return garder("moteur.wasm", empreinte, lambda f: subprocess.run([sys.executable, "-m", "ziglang", "c++", *options, *map(str, SOURCES), "-o", str(f)], check=True)).read_bytes()


def technique(r):
    """Ce que les effets lisent d'une ligne d'abilities.json : durées, tailles, puissance, élément."""
    forme = r.get("shape") or {}
    rendu = {"nom": r["name"], "incantation": r.get("cast_s") or 0, "retour": r.get("recover_s") or 0, "portee": r.get("range_m") or 2, "puissance": max((r.get("power_pct") or 100) / 100, .2), "element": r.get("affinity") or "none"}
    rendu["rayon"] = forme.get("radius_m") or r.get("range_m") or 2
    rendu["largeur"] = forme.get("width_m") or 1
    rendu["angle"] = (forme.get("angle_deg") or 86) * 3.141592653589793 / 180
    return rendu


def cuire(scene):
    """Un mouvement par acteur : sa garde, ses techniques, puis ce qu'il subit."""
    import gestes as G
    fiches, squelette = G.lire_fiches(), G.lire_squelette()
    techniques = {r["id"]: r for r in json.loads((RACINE / "design/data/abilities.json").read_text("utf-8"))["records"]}
    contacts = {}
    for f in (VFX / "fiches").glob("*.json"):
        contacts.update({k: (e.get("contact", 0), e.get("geste_nom", k)) for k, e in json.loads(f.read_text("utf-8")).get("effets", {}).items()})
    corps, rendu = G.Corps(squelette["repos"]), {}
    for nom, a in scene["acteurs"].items():
        liste = [{"geste": a["garde"], "t": 0}] if a.get("garde") else []
        for x in scene["actions"]:
            contact, geste = contacts.get(x["technique"], (0, x["technique"]))
            incantation = x.get("incantation", techniques.get(x["technique"], {}).get("cast_s") or 0)
            if x["qui"] == nom:
                liste.append({"geste": x.get("geste", geste), "t": x["t"]})
            if nom in x.get("cibles", ()) and x.get("reaction") and x.get("touche_cible", True):
                q = x["reaction"] if isinstance(x["reaction"], dict) else {"geste": x["reaction"]}
                liste.append({"geste": q["geste"], "t": round(x["t"] + incantation + (0 if incantation else contact) + q.get("decale", 0), 4)})
        liste.sort(key=lambda e: e["t"])
        noms = {e["geste"] for e in liste}
        entree = json.dumps([liste, {n: fiches[n] for n in sorted(noms)}, squelette, a.get("arme"), scene["duree"]], sort_keys=True).encode() + (RACINE / "tools/vfx/gestes.py").read_bytes()

        def faire(f, liste=liste, a=a):
            cuit, manque = G.cuire(corps, liste, fiches, scene["duree"] + .1, squelette["armes"][a.get("arme") or "aucune"])
            loin = {k: v for k, v in manque.items() if v[0] > .02}
            if loin:
                print(f"{nom} : main ou pied hors de portée (mètres, seconde) {loin}")
            del cuit["coupes"]  # le trajet des armes vient de coupes.json, comme dans le jeu
            f.write_text(json.dumps(cuit, separators=(",", ":")), "utf-8")
        rendu[nom] = json.loads(garder("gestes.json", entree, faire).read_text("utf-8"))
    return rendu


def lire_vfx():
    ordre = sorted((VFX / "fiches").glob("*.json"), key=lambda f: (f.stem != "communs", f.stem))
    return {**{n: (VFX / f"{n}.json").read_text("utf-8") for n in ("couches", "style", "coupes")}, "fiches": [f.read_text("utf-8") for f in ordre], "noms": [f.name for f in ordre]}


def main(corps, images, page, scene="epee"):
    debut, images = time.time(), Path(images)
    chemin = Path(scene) if scene.endswith(".json") else VFX / f"scenes/{scene}.json"
    scene = json.loads(chemin.read_text("utf-8"))
    couches = json.loads((VFX / "couches.json").read_text("utf-8"))
    fichiers = sorted({{"motif": "fissure"}.get(i, i) for m in couches["matieres"].values() for i in m["images"]} | {"bruits"})
    donnees = {
        "corps": json.loads(Path(corps).read_text("utf-8")),
        "gestes": cuire(scene),
        "scene": scene,
        "techniques": {r["id"]: technique(r) for r in json.loads((RACINE / "design/data/abilities.json").read_text("utf-8"))["records"]},
        "fiches": lire_vfx(),
        "wasm": base64.b64encode(moteur()).decode(),
        "hlsl": {n: (ICI.parent / f"matieres/{n}.hlsl").read_text("utf-8") for n in ("commun", "formes", "matieres", "solides", "corps")},
        "images": {n: "data:image/png;base64," + base64.b64encode((images / f"{n}.png").read_bytes()).decode() for n in fichiers},
    }
    texte = (ICI / "page.html").read_text("utf-8")
    scripts = "\n".join((ICI / n).read_text("utf-8") for n in ("moteur.js", "noyau.js", "scene.js"))
    # « < » est échappé pour qu'aucun texte des fiches ne puisse fermer le script.
    texte = texte.replace("/*DONNEES*/", "const DONNEES = " + json.dumps(donnees, separators=(",", ":")).replace("<", "\\u003c") + ";").replace("/*SCRIPTS*/", scripts.replace("</script", "<\\/script"))
    Path(page).write_text(texte, "utf-8")
    print(page, Path(page).stat().st_size // 1024, "Ko,", round(time.time() - debut, 1), "s")


if __name__ == "__main__":
    if len(sys.argv) not in (4, 5):
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
