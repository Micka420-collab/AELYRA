"""Cas de comparaison pour native/interface/host : ce que le C++ doit rendre à partir des mêmes états.

    python -m tools.interface.hote SORTIE.json

Les lignes attendues viennent de tools/story et de tools/combat, comme les données de la page d'essai ; celles des réglages, de Hote.
"""
import json
import random
import sys

from tools.interface import parcours, partie, reglages
from tools.interface.essais import inventaire
from tools.interface.essais import reglages as machines

EVERY = 23          # un état sur 23 : assez pour croiser chaque chapitre, et rester sous quelques secondes


def stories():
    cases = []
    for voie in ("Yin", "Kwang", "Voyageur"):
        count = 0

        def watch(state, world, rows):
            nonlocal count
            count += 1
            if count % EVERY == 1:
                cases.append({"voie": state.voie, "lean": state.lean, "level": state.level, "flags": sorted(state.flags), "done": sorted(state.done),
                              "active": {q: [p.step, p.count] for q, p in state.active}, "week": world.week, "outcomes": dict(world.outcomes), "rows": list(rows.values())})
        parcours.play(voie, watch=watch)
    return cases


def bodies():
    ref, cases = inventaire.reference(), []
    for class_id, own in ref.classes.items():
        for level in (1, 2, 14, ref.combat["base"]["level_max"]):
            gear = {"weapon": own["starter_weapon"], **inventaire.WORN} if level > 1 else {"weapon": own["starter_weapon"]}
            try:
                ref.character(class_id, "yin", level, gear)
            except ValueError:
                gear = {"weapon": own["starter_weapon"]}
            trees = [None] + [ref.trame.follow(class_id, p["id"], level) for p in ref.trame.tree(class_id)["patterns"]] * (level == 14)
            for tree in trees:
                now = ref.character(class_id, "yin", level, gear, talents=tree)
                cases.append({"class": class_id, "voie": "yin", "level": level, "gear": gear, "talents": tree or "", "figures": {k: now[k] for k in ("hp", "power", "armor", "speed")},
                              "boosts": inventaire.body(ref, class_id, "yin", level, tree)["apports"]})
    return cases


LATER = "Pas encore possible dans cette version du jeu"
CLOSED = {"son_musique": {"": LATER}, "eclairage": {"3": machines.LIMITED, "4": machines.LIMITED}, "touche.carte": {"": LATER}, "bouton.carte": {"": LATER}, "bouton.sauter": {"": LATER}}
BROKEN = {"ombres": "9", "echelle": "52", "son_general": "050", "synchro": "OUI", "resolution": "800x600", "touche.sauter": "Ampersand", "touche.esquiver": "Gamepad_DPad_Up", "bouton.avancer": "Gamepad_DPad_Up",
          "bouton.cible": "Gamepad_LeftTrigger", "rien": "1", "touche.rien": "K", "son_musique": "40", "touche.carte": "K", "eclairage": "4", "profil": ""}
GOOD = {"ombres": "0", "echelle": "55", "synchro": "oui", "resolution": "1280x720", "touche.potion": "ThumbMouseButton", "touche.interagir": "", "bouton.cible": "Gamepad_RightTrigger+Gamepad_DPad_Up"}


def preferences():
    """Demandes au hasard, possibles ou non, sur trois machines : chaque raison, puis tout ce qui est en vigueur et gardé."""
    t, dice, cases = reglages.load(), random.Random(11), []
    known = [t["profil"]["cle"], *(r["cle"] for r in t["reglages"]), *(f"{k}.{a['id']}" for a in t["actions"] for k in ("touche", "bouton"))]
    wild = ["", "0", "4", "5", "oui", "non", "50", "100", "101", "007", "-5", "1920x1080", "800x600", "K", "Ampersand", "Escape", "Gamepad_LeftTrigger", "Gamepad_LeftTrigger+Gamepad_DPad_Up", "K+K"]
    for name, impossible in (("reference", {}), ("modeste", None), ("reference", CLOSED)):
        machine = machines.machine(name)
        if impossible is not None:
            machine = {**machine, "impossible": impossible}
        saved = {**BROKEN, **GOOD}
        host, steps = reglages.Hote(t, machine, saved), []
        for _ in range(1500):
            key, verb = dice.choice([*known, "rien", "touche.rien", "autre.sauter"]), dice.choice(("regler", "regler", "essayer"))
            kind, _, action = key.partition(".")
            row = next((r for r in t["reglages"] if r["cle"] == key), None)
            good = sorted(reglages.keys(t, kind)) if action and kind != "autre" else (reglages.choices(t, row) or machine["resolutions"]) if row else list("01234")
            value = dice.choice(wild if dice.random() < 0.3 else good)
            try:
                host.do(verb, key, value)
                reason = ""
            except reglages.Refus as e:
                reason = str(e)
            steps.append([verb, key, value, reason])
        cases.append({"machine": machine, "saved": saved, "start": reglages.Hote(t, machine, saved).live, "steps": steps, "live": host.live, "kept": host.kept})
    names = [*t["touches"]["clavier"], *t["touches"]["souris"], *t["touches"]["azerty"], "Mouse2D", "Escape", ""]
    return {"table": t, "cases": cases, "owners": {k: reglages.owner(t, k) for k in names}}


if __name__ == "__main__":
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump({"stories": stories(), "bodies": bodies(), "preferences": preferences()}, f, ensure_ascii=False)
