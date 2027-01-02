"""Oréa | Maison Sauge 07. Fabrique tout ce qu'Unreal importe : textures vérifiées, un FBX par pièce, plan de pose et lumières.

    blender -b --factory-startup -P fabrique.py -- SORTIE [pièce …]      (ou : python fabrique.py SORTIE, avec le module bpy)

Rien n'est écrit dans le dépôt. `kit.json` liste chaque fichier avec son empreinte : l'import refuse un fichier abîmé."""
import hashlib
import json
from math import cos, radians, sin
from pathlib import Path
import sys
import time

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))

import numpy as np

import atelier
import controle
import corps
import maison
import peint
import plan
import textures
from toile import tourne

GENRES = {n: m["genre"] for n, m in atelier.TABLE["matieres"].items()}
VERRE = ("verre", "fumee")
# Feux et lampes : ancre -> (candelas, portée en cm, rayon en cm, ombre portée, teinte linéaire)
FEUX = {"feu": (30, 620, 16, True, (1., .46, .18)), "lanterne": (4.2, 330, 4, False, (1., .62, .34)), "bougie": (1.7, 240, 4, False, (1., .60, .31)), "couronne": (19, 620, 30, True, (1., .64, .37)),
        "jour": (2.4, 430, 42, False, (.56, .74, 1.))}


def empreinte(chemin):
    return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()


def forme(t, ombre):
    """L'empreinte de la pièce elle-même. Celle du FBX change à chaque fois, car Blender y écrit l'heure ; celle-ci ne change que si la pièce change."""
    P, F, T, M, C, G = t.tout()
    h = hashlib.sha256()
    for a in (P.round(6) + 0., F, T.round(5) + 0., C.round(4) + 0., np.asarray(ombre, float).round(3) + 0., np.asarray(G)):
        h.update(np.ascontiguousarray(a).tobytes())
    h.update(json.dumps([list(M), {m: atelier.lecture(m) for m in sorted(set(M))}, t.creux], default=lambda x: np.asarray(x, float).round(6).tolist()).encode())
    return h.hexdigest()


def lumieres(poses):
    """Une lumière par flamme posée ; les huit bougies du lustre n'en font qu'une.

    `vers` : la bougie posée sur la tablette d'une croisée n'éclaire que la pièce. Sans cela, elle traversait la vitre et brûlait les fleurs du dehors."""
    out = []
    for nom, x, y, z, a, groupe in poses:
        t = maison.toile(nom)
        R, place = tourne((0, 0, 1), radians(a)), np.array([x, y, z])
        bougies = [p for k, (p, _) in t.ancres.items() if k.startswith("flamme_")]
        petite = "lanterne" if "anterne" in nom else "bougie"
        sources = [("feu" if k == "feu" else petite, p) for k, (p, _) in t.ancres.items() if k in ("feu", "flamme")]
        if len(bougies) > 3:
            sources.append(("couronne", np.mean(bougies, 0) + np.array([0, 0, .10])))
        elif bougies:
            sources.append((petite, np.mean(bougies, 0)))
        for genre, p in sources:
            cd, portee, rayon, ombre, teinte = FEUX[genre]
            ou = R @ np.array(p) + place + np.array([0, 0, .03])
            out.append({"nom": f"{nom}_{len(out)}", "groupe": groupe, "position_m": ou.round(4).tolist(),
                        "candelas": cd, "portee_cm": portee, "rayon_cm": rayon, "ombre": ombre, "teinte": list(teinte)})
            if genre == "bougie" and -.14 < ou[1] < .10:
                out[-1]["vers"] = [0, 1, 0]
    # Le ciel, ou la lune, entre par chaque croisée : une nappe froide et faible, tournée vers la pièce. Elle répond à l'orange des feux.
    cd, portee, rayon, ombre, teinte = FEUX["jour"]
    for mur, c, (l, bas, haut) in [(m, c, corps.BAIE) for m, c in corps.BAIES] + [(m, c, corps.FENESTRON) for m, c in corps.FENESTRONS]:
        n, k = np.asarray(mur.n, float), l * (haut - bas) / 2.2
        out.append({"nom": f"Jour_{len(out)}", "groupe": "Bati", "position_m": np.asarray(mur(c, (bas + haut) / 2, -corps.E - .10)).round(4).tolist(),
                    "candelas": round(cd * k, 2), "portee_cm": portee, "rayon_cm": rayon, "ombre": ombre, "teinte": list(teinte), "vers": (-n).round(6).tolist()})
    return out


def main(sortie, choix=()):
    t0 = time.time()
    sortie = Path(sortie).resolve()
    if ICI.parents[2] in (sortie, *sortie.parents):
        raise SystemExit("Choisir un dossier hors du dépôt : les binaires n'y entrent pas.")
    fbx, tex = sortie / "FBX", sortie / "Textures"
    fbx.mkdir(parents=True, exist_ok=True)
    textures.assure(tex)
    dessines = [f"{n}_ORM" for n in atelier.TABLE["peints"]] + ["patine_Usure"] + [f"{n}_Menu" for n in atelier.TABLE["menus"]]
    if not peint.a_jour(tex) or not all((tex / f"T_Sauge07_{n}.png").exists() for n in dessines):
        peint.peins(tex)
    fixes = [(n, 0, 0, 0, 0, "Bati") for l in maison.FIXES.values() for n in l] + [(n, 0, 0, 0, 0, "Mezzanine") for l in maison.ETAGE.values() for n in l]
    poses = fixes + [tuple(p) for p in maison.POSES]
    noms = list(dict.fromkeys(p[0] for p in poses)) + [n for n in maison.EN_PLUS if n not in {p[0] for p in poses}]
    if choix:
        noms = [n for n in noms if n in choix]
    atelier.table_rase()
    M = atelier.Matieres(tex)
    # L'ombre de contact du bâti se lit sur la maison montée ; celle des meubles, sur la pièce seule.
    monte = [n for n in noms if n in {f[0] for f in fixes}]
    ombre = dict(zip(monte, atelier.ombres([(maison.toile(n).dos_a_dos(), np.eye(3), (0, 0, 0)) for n in monte], .06))) if monte else {}
    kit = {"modeles": {}, "poses": [list(p) for p in poses], "lumieres": lumieres(maison.POSES), "ancres": {}, "marche": plan.parcours(plan.boites())}
    for nom in noms:
        t = maison.toile(nom)
        d = controle.verifie(t, flotte=False)
        if d:
            raise SystemExit(nom + " : " + " ; ".join(d))
        souffle(t.dos_a_dos())
        o = ombre.get(nom)
        if o is None:
            P = t.tout()[0]
            o = atelier.ombres([(t, np.eye(3), (0, 0, 0))], max(.006, float((P.max(0) - P.min(0)).max()) / 90))[0]
        plein, verre = separe(t, o)
        for moitie, suffixe in ((plein, ""), (verre, "_Verre")):
            if moitie is None:
                continue
            m, om = moitie
            m.nom = nom + suffixe
            m.epure()
            m.creux = t.creux if (suffixe == "" or plein is None) else []
            ob = atelier.objet(m, M, ombre=om)
            if len(ob.data.polygons) != sum(map(len, m.F)):
                raise RuntimeError(f"{m.nom} : Blender a jeté {sum(map(len, m.F)) - len(ob.data.polygons)} faces")
            slots = [x.name.removeprefix("M_Sauge07_") for x in ob.data.materials]
            f = atelier.exporte(ob, m, fbx)
            P = m.tout()[0]
            kit["modeles"][m.nom] = {"fbx": "FBX/" + f.name, "sha256": empreinte(f), "forme": forme(m, om), "triangles": m.triangles, "matieres": slots, "collisions": len(m.creux), "nanite": suffixe == "", "lieu": maison.climat(nom),
                                     "bas_cm": (P.min(0) * 100).round(2).tolist(), "haut_cm": (P.max(0) * 100).round(2).tolist()}
            me = ob.data
            atelier.bpy.data.objects.remove(ob, do_unlink=True)
            atelier.bpy.data.meshes.remove(me)
        kit["ancres"][nom] = {k: [*map(float, p), float(a)] for k, (p, a) in t.ancres.items()}
        print(f"{nom:20} {t.triangles:7} triangles, {len(t.creux):2} collisions, {time.time() - t0:5.0f} s", flush=True)
    kit["textures"] = {f.name: empreinte(f) for f in sorted(tex.glob("T_Sauge07_*")) if f.suffix in (".jpg", ".png")}
    (sortie / "kit.json").write_text(json.dumps(kit, ensure_ascii=False, indent=1), "utf-8")
    print("triangles", sum(m["triangles"] for m in kit["modeles"].values()), "pièces", len(kit["modeles"]), "secondes", round(time.time() - t0))


def souffle(t):
    """Une flamme bouge plus à la pointe : `use` y devient la hauteur, que la matière lit."""
    i = 0
    for p, f, c in zip(t.P, t.F, t.C):
        if all(m == "Flamme" for m in t.M[i:i + len(f)]):
            z = p[:, 2]
            c[:, 0] = (z - z.min()) / max(float(np.ptp(z)), 1e-6)
        i += len(f)


def separe(t, o):
    """Le verre et la fumée, translucides, partent dans un modèle à part : Nanite ne prend que l'opaque."""
    if not any(GENRES[m] in VERRE for m in set(t.M)):
        return (t, o), None
    vieux = t.C
    t.C = [np.concatenate([c, p[:, None]], 1) for c, p in zip(vieux, np.split(o, np.cumsum([len(p) for p in t.P])[:-1]))]
    moities = t.separe(lambda m: GENRES[m] not in VERRE)
    t.C = vieux
    out = []
    for m in moities:
        if m is None:
            out.append(None)
            continue
        om = np.concatenate([c[:, 3] for c in m.C])
        m.C = [c[:, :3] for c in m.C]
        m.ancres = t.ancres
        out.append((m, om))
    return out


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    main(a[0], a[1:])
