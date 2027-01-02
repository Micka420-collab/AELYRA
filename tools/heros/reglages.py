"""Contrôle des réglages d'apparence : python tools/heros/reglages.py

`design/data/looks.json` est écrit par ce fil ; l'écran de création, le codec C++ et le serveur le lisent.
Ce contrôle garde les promesses du contrat : rangs jamais réattribués, bornes, aucun avantage en combat.
Bibliothèque standard seulement.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
CHEMIN = RACINE / "design/data/looks.json"
RANGS = 62  # un octet par réglage, rang 0 pour la version, 64 octets au plus
PLANS = {"entree", "plein", "buste", "visage", "profil", "nuque", "taille", "mains", "dos", "arme"}
CIBLES = ("morph", "material", "mesh", "bone", "outfit")
TEINTE = re.compile(r"#[0-9a-f]{6}")
IDENT = re.compile(r"[a-z][a-z0-9_]{0,31}")


def charge(chemin: Path = CHEMIN) -> dict:
    return json.loads(Path(chemin).read_text(encoding="utf-8"))


def valeur(reglage: dict, cran: int) -> float:
    """Ce que vaut le cran d'un curseur, dans l'unité de sa cible."""
    if not 1 <= cran <= reglage["steps"]:
        raise ValueError(f"{reglage['id']} : cran {cran} hors de 1 à {reglage['steps']}")
    d = reglage["does"]
    return d["min"] + (cran - 1) * (d["max"] - d["min"]) / (reglage["steps"] - 1)


def depart(donnees: dict, heros: str) -> dict:
    """L'apparence d'origine d'un héros, en valeurs lisibles : cibles, pièces et teintes."""
    h, sortie = donnees["heroes"][heros]["default"], {}
    for s in donnees["settings"]:
        v = h.get(s["id"])
        sortie[s["id"]] = valeur(s, v) if s["kind"] == "slide" else v
    return sortie


def morphs(donnees: dict) -> set[str]:
    """Toutes les cibles de morphing que les modèles doivent porter."""
    n = set()
    for s in donnees["settings"]:
        for d in [s.get("does", {})] + [v.get("does", {}) for v in s.get("values", [])]:
            if "morph" in d:
                n.add(d["morph"])
    return n


def controle(d: dict, classes: list[str]) -> list[str]:
    e: list[str] = []
    dit = e.append
    pages = {p["id"]: p for p in d["pages"]}
    for p in d["pages"]:
        if p["shot"] not in PLANS:
            dit(f"page {p['id']} : plan inconnu {p['shot']}")
        if p["follows"] not in ("founder", "school"):
            dit(f"page {p['id']} : suit {p['follows']!r}")
    if d["rules"]["persistent_save"] is not False:
        dit("la sauvegarde des joueurs n'est pas décidée : persistent_save doit rester faux")
    ids = [s["id"] for s in d["settings"]]
    if len(set(ids)) != len(ids):
        dit("deux réglages portent le même identifiant")
    rangs = [s["place"] for s in d["settings"]]
    if len(set(rangs)) != len(rangs) or not all(1 <= r <= RANGS for r in rangs):
        dit(f"les rangs doivent être uniques, de 1 à {RANGS}")
    for s in d["settings"]:
        nom = s["id"]
        if not IDENT.fullmatch(nom):
            dit(f"{nom} : identifiant mal écrit")
        if s["page"] not in pages:
            dit(f"{nom} : page inconnue {s['page']}")
        if s.get("shot", "plein") not in PLANS:
            dit(f"{nom} : plan inconnu {s['shot']}")
        if s["page"] == "visage" and not s.get("group"):
            dit(f"{nom} : la page Visage se range par groupes (group)")
        if not isinstance(s.get("ready"), bool):
            dit(f"{nom} : dire si le modèle existe (ready)")
        fait = [x for x in [s.get("does")] + [v.get("does") for v in s.get("values", [])] if x]
        if not fait:
            dit(f"{nom} : ne change rien")
        for f in fait:
            if not any(c in f for c in CIBLES):
                dit(f"{nom} : cible inconnue {sorted(f)}")
        if s["kind"] == "slide":
            f = s["does"]
            if not f["min"] < f["max"] or not 2 <= s["steps"] <= 255:
                dit(f"{nom} : bornes du curseur")
            elif "bone" in f and not (0.97 <= f["min"] and f["max"] <= 1.03):
                dit(f"{nom} : plus de 3 % de taille")
        elif s["kind"] in ("choice", "tint"):
            v = [x["id"] for x in s["values"]]
            if len(set(v)) != len(v) or not 2 <= len(v) <= 255:
                dit(f"{nom} : valeurs en double ou trop nombreuses")
            if s["kind"] == "tint":
                e += [f"{nom} : couleur {x.get('color')!r}" for x in s["values"] if not TEINTE.fullmatch(x.get("color", ""))]
        else:
            dit(f"{nom} : genre {s['kind']!r}")
    if list(d["heroes"]) != classes:
        dit("les héros doivent être les écoles de classes.json, dans le même ordre")
    par_id = {s["id"]: s for s in d["settings"]}
    for s in d["settings"]:
        if "like" in s:
            autre = par_id.get(s["like"])
            if autre is None or autre is s or "like" in autre or autre["kind"] != s["kind"]:
                dit(f"{s['id']} : suit {s['like']!r}, qui n'est pas un réglage du même genre")
            elif [v["id"] for v in autre.get("values", [])] != [v["id"] for v in s.get("values", [])]:
                dit(f"{s['id']} : suit {s['like']} sans offrir les mêmes valeurs")
    for h, x in d["heroes"].items():
        e += [f"{h} : {k} n'existe pas" for k in [*x["default"], *x["without"], *x["only"]] if k not in par_id]
        for k, permis in x["only"].items():
            if k in par_id and not set(permis) <= {v["id"] for v in par_id[k].get("values", [])}:
                dit(f"{h} : {k} permet une valeur qui n'existe pas")
        for k, v in x["default"].items():
            s = par_id.get(k)
            if s is None:
                continue
            if s["kind"] == "slide":
                if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= s["steps"]:
                    dit(f"{h} : {k} part d'un cran impossible, {v!r}")
            elif v not in x["only"].get(k, [y["id"] for y in s["values"]]):
                dit(f"{h} : {k} part de {v!r}, qui ne lui est pas permis")
    return e


def ecoles() -> list[str]:
    d = json.loads((RACINE / "design/data/classes.json").read_text(encoding="utf-8"))
    return [c["id"] for c in d["records"]]


def main() -> int:
    d = charge()
    e = controle(d, ecoles())
    for m in e:
        print("ERREUR", m)
    if not e:
        prets = sum(s["ready"] for s in d["settings"])
        print(f"Apparence : {len(d['settings'])} réglages sur {RANGS} rangs, {len(morphs(d))} cibles de morphing, "
              f"{prets} réglages dont le modèle existe.")
    return 1 if e else 0


if __name__ == "__main__":
    sys.exit(main())
