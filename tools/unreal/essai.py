"""Joue le vrai jeu tout seul sur une carte, école par école, et rend images et mesures.

Le projet doit avoir le plugin branché et compilé (voir attach). L'éditeur reste
fermé : le jeu s'ouvre dans sa fenêtre, joue ses duels, écrit ce qu'il a vu dans
Saved/Aelyra/essai/<école>, puis se ferme. La carte n'est jamais enregistrée.

Deux passages par école : un pour les mesures, un pour les images, car chaque
prise arrête le jeu un instant.

    python -m tools.unreal.essai C:/Projets/MonJeu --moteur "C:/…/UE_5.9" --carte /Game/Orea/Cartes/L_Quai
    python -m tools.unreal.essai C:/Projets/MonJeu --lire
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

from tools.unreal.attach import ASSET, MODE, editor_open, project_file
from tools.unreal.pack_plugin import PackError

SCHOOLS = {"blade": "Yin", "axe": "Kwang", "staff": "Voyageur", "necromancer": "Yin", "bow": "Voyageur"}   # école, et une voie pour chacune
PASSES = {"mesures": "", "images": "images "}
WAIT = 600                                                 # secondes accordées à un passage, chargement compris


def command(engine, project, level, school, mode, duels=3, size=(1920, 1080)):
    """La ligne qui lance un passage. Le son est coupé : quelqu'un travaille peut-être à côté."""
    if not ASSET.fullmatch(level):
        raise PackError("Carte attendue sous la forme /Game/Dossier/Nom : " + level)
    if school not in SCHOOLS:
        raise PackError("École inconnue : %s. Connues : %s" % (school, ", ".join(SCHOOLS)))
    # Une chaîne, pas une liste : Unreal veut ses guillemets après « = », là où Python les mettrait autour du tout.
    return '"%s" "%s" "%s%s?Class=%s?Voie=%s" -game -windowed -ResX=%d -ResY=%d -nosound -nosplash -unattended -ExecCmds="aelyra.essai %sduels=%d quitter"' % (
        Path(engine) / "Engine" / "Binaries" / "Win64" / "UnrealEditor.exe", project_file(project), level, MODE, school, SCHOOLS[school], *size, PASSES[mode], duels)


def play(line, wait=WAIT):
    """Lance le jeu et attend qu'il se ferme. Passé le temps accordé, arrête celui-là, et aucun autre."""
    began = time.monotonic()
    game = subprocess.Popen(line)
    try:
        return game.wait(wait), time.monotonic() - began
    except subprocess.TimeoutExpired:
        game.kill()
        game.wait()
        return None, time.monotonic() - began


def folder(project, school):
    return Path(project) / "Saved" / "Aelyra" / "essai" / school


def lines(project):
    """Ce que les passages ont écrit, en phrases."""
    out, places = [], None
    for school in SCHOOLS:
        file = folder(project, school) / "mesures.json"
        if not file.is_file():
            continue
        r = json.loads(file.read_text("utf-8"))
        ms = r["images_ms"]
        won = sum(d["gagne"] for d in r["duels"])
        out.append("%s : %d duels gagnés sur %d, %d techniques montrées, fin : %s" % (school, won, len(r["duels"]), len(r["techniques"]), r["fin"]))
        out.append("  image %.1f ms en médiane, %.1f au 99e centile ; jeu %.1f, dessin %.1f, carte graphique %.1f ; fenêtre %d × %d" % (
            ms["image"]["mediane"], ms["image"]["p99"], ms["jeu"]["mediane"], ms["dessin"]["mediane"], ms["carte_graphique"]["mediane"], *r["vue"]))
        out.append("  %d pas, pied posé qui glisse de %.2f cm au plus" % (r["corps"]["pas"], r["corps"]["pied_pose_glisse_cm"]))
        out += ["  arrêté en %s : %s" % (h["position_m"], h["raison"]) for h in r["arrets"]]
        places = places or r["carte_sous_les_lieux"]
    for p in places or ():
        if "sol" not in p:
            out.append("%s en %s, regard %.0f°" % (p["lieu"], p["position_m"], p["regard_deg"]))
        elif not (p["sol"] and p["navigation"]) or abs(p["ecart_au_sol_cm"]) > 50:
            out.append("%s en %s : sol %s, à %.0f cm, navigation %s" % (p["lieu"], p["position_m"], "trouvé" if p["sol"] else "absent", p["ecart_au_sol_cm"], "présente" if p["navigation"] else "absente"))
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("projet", type=Path)
    p.add_argument("--moteur", type=Path, help="dossier d'Unreal, celui qui contient Engine")
    p.add_argument("--carte", default="", help="/Game/Dossier/Nom")
    p.add_argument("--ecoles", nargs="+", default=list(SCHOOLS), choices=list(SCHOOLS))
    p.add_argument("--passages", nargs="+", default=list(PASSES), choices=list(PASSES))
    p.add_argument("--duels", type=int, default=3)
    p.add_argument("--lire", action="store_true", help="redire les derniers résultats sans rien lancer")
    a = p.parse_args()
    try:
        if not a.lire:
            if not a.moteur or not a.carte:
                raise PackError("--moteur et --carte sont nécessaires pour jouer")
            if editor_open():
                raise PackError("Un Unreal est ouvert : le fermer d'abord, il fausserait les mesures et la mémoire manquerait")
            for school in a.ecoles:
                for mode in a.passages:
                    line = command(a.moteur, a.projet, a.carte, school, mode, a.duels)
                    (folder(a.projet, school) / (mode + ".json")).unlink(missing_ok=True)   # un vieux résultat ne passe pas pour celui-ci
                    code, spent = play(line)
                    done = (folder(a.projet, school) / (mode + ".json")).is_file()
                    print("%s, %s : %s en %.0f s" % (school, mode, "fini" if done else "rien d'écrit, %s" % ("arrêté" if code is None else "code %s" % code), spent), flush=True)
        for row in lines(a.projet):
            print(row)
    except (PackError, OSError) as error:
        raise SystemExit(str(error))


if __name__ == "__main__":
    main()
