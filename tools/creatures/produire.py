"""Produit une bête complète, un âge à la fois : textures, maillages à quatre niveaux, animations, points d'accroche.

    python -m creatures.produire --bete keel_crab --age adult --sortie DOSSIER

À lancer depuis `tools/`. Chaque âge reçoit son dossier, prêt pour `creatures/unreal/importe_creature.py`, à côté des
trames communes à toutes les bêtes. Trois étapes, ensemble ou séparément (`--etapes`) : « peindre » cuit les textures,
« exporter » écrit les maillages, « animer » écrit les gestes. Chaque fichier est relu et comparé avant d'être accepté ;
un geste qui ne suit plus les règles du serveur n'est pas livré. `rapport.json` dit tout : contrôles, budgets, empreintes
des fichiers et des sources, et ce qui manque encore.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from dataclasses import dataclass
from importlib import import_module, util
from pathlib import Path

import numpy as np

from personnages.assemblage import Assemblage
from personnages.empreintes import empreinte

from . import betes as B
from . import prises as P
from . import regles as R
from . import reserve
from . import teinte as T
from . import trames

ETAPES = ("peindre", "exporter", "animer")
GENRES = {"BC": True, "N": False, "ORM": False, "M": False}      # genre d'image : vrai pour une couleur, faux pour des valeurs
ECRANS = (1.0, 0.40, 0.18, 0.06)                         # part de la hauteur d'écran où chaque niveau commence, au plus tôt
LIGNES = 1440                                            # à cette hauteur d'écran, l'erreur d'un niveau reste sous un pixel
COMMUNS = "Communs"                                      # dossier des trames, à côté de ceux des âges
OUTILS = Path(__file__).resolve().parents[1]


@dataclass
class Modele:
    montage: object
    jeu: object
    a: Assemblage


# ---- contrôles avant le long travail -------------------------------------------------------------------------------------
def verifie_recettes(b: B.Bete, age: str) -> dict:
    """Chaque matière nommée par une recette a un peintre : mieux vaut le savoir avant de sculpter."""
    peintres = b.peintres(age)
    besoins = {f"{b.prefixe}_{r.matiere}": n for n, r in b.recettes(age).items()}
    sans = sorted(set(besoins) - set(peintres))
    if sans:
        raise ValueError("matières sans peintre : " + ", ".join(f"{m} (pièce {besoins[m]})" for m in sans))
    return peintres


def _cuit():
    """La cuisson des bêtes rend aussi le masque des livrées ; tant qu'elle n'existe pas, celle des personnages sert."""
    return import_module("creatures.cuisson" if util.find_spec("creatures.cuisson") else "personnages.cuisson").cuit


def modele(b: B.Bete, age: str, processus: int, dire) -> Modele:
    from personnages import matieres
    peintres = verifie_recettes(b, age)
    m = b.monte(age, processus)
    if m.nom != b.prefixe:
        raise ValueError(f"le montage s'appelle {m.nom}, le registre attend {b.prefixe}")
    matieres.MATIERES.update(peintres)
    j = m.range(cache=reserve.DOSSIER)
    a = m.assemble()
    budget = b.ages[age].triangles
    if len(a.t) > budget:
        raise ValueError(f"{len(a.t)} triangles, le budget est de {budget}")
    dire(f"modèle : {len(a.t)} triangles sur {budget}, image remplie à {j.remplissage:.0%}")
    return Modele(m, j, a)


def _tampon(*tableaux) -> str:
    h = hashlib.sha256()
    for x in tableaux:
        x = np.ascontiguousarray(x)
        h.update(repr((x.dtype.str, x.shape)).encode())
        h.update(x.tobytes())
    return h.hexdigest()[:24]


def tampon_modele(a: Assemblage) -> str:
    """Deux étapes faites sur des modèles différents ne vont pas ensemble : les textures suivent les UV au pixel près."""
    return _tampon(np.round(a.v, 4), np.round(a.uv, 6), a.t)


def tampon_squelette(sq) -> str:
    return _tampon(np.array([f"{n}<{sq.os[n].parent}" for n in sq.noms]), np.round([sq.matrice(n) for n in sq.noms], 5))


# ---- les trois étapes -------------------------------------------------------------------------------------------------------
def peint(b, age, m: Modele, d: Path, taille, sur, rayons, dire) -> dict:
    from personnages.produire import ecrit_image
    im = _cuit()(m.jeu, m.montage.scenes, taille, sur, pas_occlusion=4 if taille * sur > 1500 else 2, rayons=rayons, journal=dire)
    inconnus, manque = set(im) - set(GENRES), {"BC", "N", "ORM"} - set(im)
    if inconnus or manque:
        raise ValueError(f"la cuisson rend {sorted(im)}, il faut BC, N, ORM et au besoin M")
    r = {}
    for k, x in im.items():
        if x.shape[:2] != (taille, taille) or x.dtype != np.uint8:
            raise ValueError(f"image {k} : {x.shape}, {x.dtype}")
        f = d / f"{b.texture(age, k)}.png"
        ecrit_image(f, trames.opaque(x))
        r[k] = dict(fichier=f.name, pixels=taille, srgb=GENRES[k])
    return r


def exporte(b, age, m: Modele, d: Path, dire) -> tuple[list, list]:
    """Un FBX par niveau de détail, relu et comparé. Un niveau n'apparaît que lorsque son erreur passe sous un pixel."""
    from personnages import fichier

    from .lointain import Loin, reduit
    nom, sq = b.maillage(age), m.montage.sq
    rayon = float(np.linalg.norm(m.a.v - 0.5 * (m.a.v.min(0) + m.a.v.max(0)), axis=1).max())
    r, ecrans = [], []
    for i, part in enumerate((1.0,) + tuple(b.parts)):
        c, erreur = m.a, 0.0
        if i:
            # le premier niveau se voit encore de près : ses textures restent exactes ; les suivants reçoivent leurs coutures après coup
            c, erreur, _ = reduit(m.a, Loin(round(part * len(m.a.t)), tuple(b.sans[i - 1]), coutures=i == 1), b.soin)
            if len(c.t) >= r[-1]["triangles"]:
                raise ValueError(f"le niveau {i} n'est pas plus léger que le précédent")
        k = fichier.controle(fichier.ecrit_fbx(c, sq, d / f"{nom}_LOD{i}.fbx", nom, [b.matiere]), c, sq, [b.matiere])
        ecran = min(ECRANS[i], 2 * rayon / (LIGNES * erreur) if erreur > 0 else 1.0, (ecrans[-1] if ecrans else 1.0) * (0.8 if i else 1))
        ecrans.append(round(ecran, 4))
        perdues = sorted({m.a.noms[x] for x in np.unique(m.a.piece)} - {c.noms[x] for x in np.unique(c.piece)})
        imprevues = [x for x in perdues if not i or not x.startswith(tuple(b.sans[i - 1]))]
        if imprevues:
            raise ValueError(f"le niveau {i} perd {', '.join(imprevues)}")
        k.update(erreur_cm=round(erreur, 3), ecran=ecrans[-1], sans=perdues)
        r.append(k)
        dire(f"{k['fichier']} : {k['triangles']} triangles, erreur {erreur:.2f} cm, à partir de {ecrans[-1]:.0%} de l'écran")
    return r, ecrans


def ecrit_gestes(b, age, gestes, regle, prises, noms, chemin: Path) -> dict:
    """La fiche que lisent le jeu et les effets : un geste par ligne, pour qu'un changement se voie dans une comparaison."""
    f = dict(version=1, bete=b.id, age=age, taille=b.ages[age].taille, repere=P.REPERE, surfaces=list(P.SURFACES),
             lecture="surface : le jeu lit la matière sous le point de contact ; porte : ce contact inflige les dégâts ; onde_cm : rayon des règles, l'effet s'y arrête ; "
                     "elan : le jeu avance la bête vers sa cible, jusqu'à max_cm ; lueur : multiplie le paramètre Lueur de la matière ; hâte : jouer plus vite, ne rien couper",
             prises=[P.fiche_prise(p) for p in prises.values()],
             gestes={n: P.fiche_geste(g, prises, regle.attaques.get(n), noms.get(n)) for n, g in gestes.items()})
    court = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    l = [f" {court(k)}: {court(v)}" for k, v in f.items() if k != "gestes"]
    l.append(' "gestes": {\n' + ",\n".join(f"  {court(n)}: {court(v)}" for n, v in f["gestes"].items()) + "\n }")
    chemin.write_text("{\n" + ",\n".join(l) + "\n}\n", encoding="utf-8")
    return f


def bornes(a: Assemblage, sq, gestes, pas=2) -> dict:
    """Place occupée au repos et dans chaque geste : le jeu ne doit pas effacer la bête au bord de l'écran quand elle bondit."""
    from personnages.poses import deforme
    boite = lambda v: [np.round(v.min(0), 2).tolist(), np.round(v.max(0), 2).tolist()]
    r = dict(repos=boite(a.v), gestes={})
    for n, g in gestes.items():
        v = [deforme(a, sq, q).v for q in g.poses[::pas] + g.poses[-1:]]
        r["gestes"][n] = boite(np.array([(x.min(0), x.max(0)) for x in v]).reshape(-1, 3))
    return r


def anime(b, age, sq, a: Assemblage | None, d: Path, dire) -> dict:
    from . import animations, mouvement
    gestes, prises, regle, faux = b.gestes(age), b.prises(age), b.regle(age), []
    k = b.ages[age].taille
    for n, g in gestes.items():
        mouvement.controle_geste(g, sq, b.bouts(age), b.libres, glisse=0.15 * max(k, 1.0))
        if n in regle.attaques:
            faux += [f"{n} : {x}" for x in R.ecarts(g, regle.attaques[n], P.frappes(g, prises))]
    faux += [f"{n} : aucune animation pour cette attaque" for n in regle.attaques if n not in gestes]
    if b.course not in gestes:
        faux.append(f"aucun geste {b.course}")
    if faux:
        raise ValueError("ces gestes ne suivent pas les règles du serveur : " + " ; ".join(faux))
    if regle.vitesse:
        R.accorde_course(gestes[b.course], regle)
    r, noms = [], {}
    for n, g in gestes.items():
        f = animations.ecrit_anim(g, sq, d / f"{b.animation(age, n)}.fbx")
        r.append(animations.controle_anim(f, g, sq))
        noms[n] = f.stem
    dire(f"{len(r)} gestes écrits et relus, écart le plus grand {max(x['ecart_position_cm'] for x in r):.5f} cm")
    f = d / f"G_{b.maillage(age)[3:]}.json"
    ecrit_gestes(b, age, gestes, regle, prises, noms, f)
    return dict(animations=r, gestes=f.name, prises=[P.fiche_prise(p) for p in prises.values()], bornes_cm=None if a is None else bornes(a, sq, gestes))


# ---- le rapport ---------------------------------------------------------------------------------------------------------------
def sources() -> dict:
    """Empreinte de chaque fichier de l'atelier réellement chargé, et des tables du jeu."""
    r = {}
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        if f and Path(f).suffix == ".py":
            f = Path(f).resolve()
            if f.is_relative_to(OUTILS / "creatures") or f.is_relative_to(OUTILS / "personnages"):
                r[f.relative_to(OUTILS.parent).as_posix()] = empreinte(f)
    for f in (R.DONNEES / "creatures.json", R.DONNEES / "creature_combat.json"):
        r[f.relative_to(OUTILS.parent).as_posix()] = empreinte(f)
    return dict(sorted(r.items()))


def ce_qui_manque(r: dict) -> list[str]:
    e, l = r["etapes"], []
    l += [f"étape {n}" for n in ETAPES if n not in e]
    for quoi, a, z in (("modele", "peindre", "exporter"), ("squelette", "exporter", "animer")):
        if a in e and z in e and e[a][quoi] != e[z][quoi]:
            l.append(f"{a} et {z} n'ont pas été faits sur le même {'modèle' if quoi == 'modele' else quoi}")
    if "peindre" in e and "M" not in r["textures"]:
        l.append("masque des livrées (M)")
    if "animer" in e and r["bornes_cm"] is None:
        l.append("place occupée par les gestes (refaire « animer » après « exporter »)")
    return l


def produit(b: B.Bete, age: str, sortie: Path, etapes=ETAPES, taille=2048, sur=2, rayons=48, processus=4, dire=print) -> dict:
    """Fait les étapes demandées pour un âge et met à jour le rapport de son dossier."""
    inconnues = set(etapes) - set(ETAPES)
    if inconnues or not etapes:
        raise ValueError(f"étapes inconnues : {sorted(inconnues)} ; il y a {', '.join(ETAPES)}")
    if taille & (taille - 1) or not 256 <= taille <= 4096:
        raise ValueError("la taille doit être une puissance de deux entre 256 et 4096")
    d, regle = Path(sortie) / b.maillage(age)[3:], b.regle(age)
    d.mkdir(parents=True, exist_ok=True)
    f = d / "rapport.json"
    r = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    if r and (r.get("version"), r["bete"]["id"], r["age"]["id"]) != (1, b.id, age):
        raise ValueError(f"{f} décrit autre chose que {b.id} {age}")
    a_ = b.ages[age]
    r.update(version=1, bete=dict(id=b.id, nom=regle.nom, fichier=b.fichier), age=dict(id=a_.id, nom=a_.nom, taille=a_.taille), maillage=b.maillage(age), matiere=b.matiere,
             lueur=b.lueur, grain=b.grain, ages=[b.maillage(x) for x in b.ages],
             regles=dict(longueur_cm=regle.longueur, rayon_cm=regle.rayon, vitesse_cm_s=regle.vitesse, triangles=a_.triangles, texture_jeu_px=regle.texture_max))
    r.setdefault("etapes", {})
    for k, v in (("textures", {}), ("maillages", []), ("ecrans", []), ("animations", []), ("prises", []), ("gestes", None), ("bornes_cm", None)):
        r.setdefault(k, v)
    m, sq = None, b.ossature(age)
    if {"peindre", "exporter"} & set(etapes):
        m = modele(b, age, processus, dire)
        m.a.enregistre(d / "assemblage.npz")
        r["texels_par_cm"] = round(m.jeu.texels_par_cm, 6)
    for n in ETAPES:
        if n not in etapes:
            continue
        t = time.time()
        if n == "peindre":
            r["textures"] = peint(b, age, m, d, taille, sur, rayons, dire)
            e = dict(modele=tampon_modele(m.a), taille=taille, sur=sur, rayons=rayons)
        elif n == "exporter":
            r["maillages"], r["ecrans"] = exporte(b, age, m, d, dire)
            e = dict(modele=tampon_modele(m.a), squelette=tampon_squelette(m.montage.sq))
        else:
            a = m.a if m is not None else Assemblage.ouvre(d / "assemblage.npz") if (d / "assemblage.npz").exists() else None
            r.update(anime(b, age, sq, a, d, dire))
            e = dict(squelette=tampon_squelette(sq))
        r["etapes"][n] = dict(**e, secondes=round(time.time() - t, 1), sources=hashlib.sha256(json.dumps(sources()).encode()).hexdigest()[:24])
    livrees = {k: x.fiche() for k, x in b.livrees(age).items()}
    if livrees and "base" not in livrees:
        raise ValueError("les livrées ne disent pas laquelle est celle de la peinture (« base »)")
    r["livrees"] = livrees
    inconnues = set(b.surcouches) - set(regle.variantes)
    if inconnues:
        raise ValueError(f"apparences absentes des règles : {sorted(inconnues)}")
    r["surcouches"] = {k: dict(nom=s.nom, trame=s.trame, seuil=s.seuil, fondu=T.FONDU, force=s.force, irise=s.irise) for k, s in b.surcouches.items()}
    r["manque"] = ce_qui_manque(r)
    r["complet"] = not r["manque"]
    r["sources"] = sources()
    livres = [x["fichier"] for x in r["textures"].values()] + [x["fichier"] for x in r["maillages"] + r["animations"]] + ([r["gestes"]] if r["gestes"] else [])
    r["sha256"] = {n: empreinte(d / n) for n in sorted(livres)}
    f.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    dire(f"{f} écrit" + ("" if r["complet"] else " ; il manque : " + ", ".join(r["manque"])))
    return r


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--bete", required=True, choices=B.noms())
    p.add_argument("--age", action="append", help="identifiant d'un âge, ou « tous » ; à défaut, l'adulte")
    p.add_argument("--sortie", type=Path, required=True)
    p.add_argument("--taille", type=int, default=2048, help="côté des images, en pixels")
    p.add_argument("--sur", type=int, default=2, help="suréchantillonnage de la cuisson")
    p.add_argument("--rayons", type=int, default=48, help="rayons d'occlusion par point")
    p.add_argument("--processus", type=int, default=4, help="pièces sculptées de front")
    p.add_argument("--etapes", default=",".join(ETAPES), help=f"à séparer par des virgules : {', '.join(ETAPES)}")
    args = p.parse_args(argv)
    b = B.bete(args.bete)
    ages = args.age or ["adult" if "adult" in b.ages else next(iter(b.ages))]
    ages = list(b.ages) if "tous" in ages else ages
    if set(ages) - set(b.ages):
        p.error(f"âges inconnus : {sorted(set(ages) - set(b.ages))} ; {args.bete} a : {', '.join(b.ages)}")
    t0 = time.time()
    trames.ecrit(args.sortie / COMMUNS)
    r = [produit(b, x, args.sortie, tuple(args.etapes.split(",")), args.taille, args.sur, args.rayons, args.processus, dire=lambda m: print(f"{time.time() - t0:6.1f} s  {m}", flush=True)) for x in ages]
    return 0 if all(x["complet"] for x in r) else 3


if __name__ == "__main__":
    sys.exit(main())
