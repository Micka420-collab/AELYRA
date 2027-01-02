"""Copie le plugin Aelyra dans un projet Unreal, avec les règles et les données dont il a besoin.

Dans le dépôt, le plugin lit native/ et design/ sur place. Ailleurs, il les
cherche dans son propre dossier Shared/ : cet outil le remplit. Il ne remplace
qu'une copie qu'il a lui-même faite et que personne n'a modifiée depuis. Une
copie coupée en route (disque plein, fichier tenu par Unreal) se reprend avec
la même commande.

    python -m tools.unreal.pack_plugin C:/Projets/MonJeu            # crée ou met à jour Plugins/Aelyra
    python -m tools.unreal.pack_plugin C:/Projets/MonJeu --check    # dit seulement ce qui changerait
"""
import argparse
import json
import os
import re
import shutil
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "engine" / "Aelyra" / "Plugins" / "Aelyra"
SEAL = "copie-aelyra.json"                                   # empreinte de chaque fichier ; pendant une copie, celles d'avant et d'après
STAGE = Path("Intermediate") / "CopieAelyra"                 # dans la copie elle-même, donc toujours sur le même disque qu'elle
BUILT = {"Binaries", "Intermediate", "Saved", "DerivedDataCache", "Data", "Interface", "vfx"}      # dossiers que la construction remplit à la racine du plugin
DESIGN = ("data", "interface", "vfx")                       # dossiers de design/ que lit le plugin ; les deux derniers arrivent avec leurs équipes
INCLUDE = re.compile(r'^\s*#\s*include\s*"([^"]+)"', re.M)


class PackError(Exception):
    pass


def native_files(sources, native):
    """Fichiers de native/ atteints depuis le code du plugin, de proche en proche."""
    todo, found = list(sources), set()
    while todo:
        path = todo.pop()
        for name in INCLUDE.findall(path.read_text("utf-8")):
            for base in (native, path.parent):
                target = (base / name).resolve()
                if target.is_file() and target.is_relative_to(native) and target not in found:
                    found.add(target)
                    todo.append(target)
                    break
    return found


def listing(folder):
    """Fichiers du plugin, sans ce que la construction y a déposé."""
    rows = {p.relative_to(folder).as_posix(): p for p in sorted(folder.rglob("*")) if p.is_file()}
    return {n: p for n, p in rows.items() if n.split("/", 1)[0] not in BUILT}


def plan(root=ROOT, plugin=PLUGIN):
    """Chemin dans la copie -> fichier du dépôt."""
    files = {n: p for n, p in listing(plugin).items() if not n.startswith("Shared/")}
    code = [p for p in files.values() if p.suffix in (".h", ".cpp")]
    shared = native_files(code, (root / "native").resolve())
    for folder in DESIGN:
        shared |= {p for p in (root / "design" / folder).rglob("*") if p.is_file()}
    files.update({"Shared/" + p.relative_to(root).as_posix(): p for p in sorted(shared)})
    if not any(name.endswith("native/zone/realm.h") for name in files):
        raise PackError("native/zone/realm.h introuvable : la copie ne compilerait pas")
    return files


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def states(note):
    """Les états de la copie que cet outil a pu laisser : celui d'une copie finie, ou ceux d'avant et d'après une copie coupée."""
    try:
        seal = json.loads(note.read_text("utf-8"))
    except ValueError:
        seal = None
    found = [seal["avant"], seal["apres"]] if isinstance(seal, dict) and seal.keys() == {"avant", "apres"} else [seal]
    if not all(isinstance(state, dict) and all(isinstance(mark, str) for mark in state.values()) for state in found):
        raise PackError("%s est illisible, rien n'est modifié : mettre Plugins/Aelyra de côté, puis relancer la même commande" % note)
    return found


def edited(here, known):
    """Ce qui, dans la copie, ne correspond à aucun état laissé par cet outil."""
    names = here.keys() | {n for state in known for n in state}
    return sorted(n for n in names if all(here.get(n) != state.get(n) for state in known))


def pack(project, check=False, root=ROOT, plugin=PLUGIN):
    project = Path(project).resolve()
    if not any(project.glob("*.uproject")):
        raise PackError("%s ne contient pas de fichier .uproject" % project)
    if project.is_relative_to(root) and not check:
        raise PackError("Ce projet est dans le dépôt : il lit déjà le plugin et ses règles sur place")
    target, files = project / "Plugins" / "Aelyra", plan(root, plugin)
    here, known = {}, []
    if present := listing(target):
        if SEAL not in present:
            raise PackError("%s existe et ne vient pas de cet outil : rien n'est modifié" % target)
        known = states(target / SEAL)
        here = {n: digest(p) for n, p in present.items() if n != SEAL}
        if mine := edited(here, known):
            raise PackError("La copie a été modifiée sur place, rien n'est remplacé :\n  %s\nReporter ces changements dans le dépôt. Si personne n'y a touché, supprimer Plugins/Aelyra, puis relancer la même commande." % "\n  ".join(mine))
    fresh = {name: digest(path) for name, path in files.items()}
    changed = sorted(n for n in fresh.keys() | here.keys() if fresh.get(n) != here.get(n))
    if not check and (changed or known != [fresh] or (target / STAGE).exists()):
        replace(target, here, fresh, changed, files)
    return changed


def settle(path):
    """Attend que le disque ait vraiment écrit : après une coupure de courant, un fichier mis en place avant cela peut se retrouver vide."""
    with open(path, "rb+") as file:
        os.fsync(file.fileno())


def prune(folder, top):
    """Retire les dossiers devenus vides, jusqu'à `top` exclu."""
    while folder != top:
        try:
            folder.rmdir()
        except OSError:
            return
        folder = folder.parent


def replace(target, before, after, changed, files):
    """Tout est copié à côté, puis chaque fichier prend sa place d'un coup : à tout instant, chacun est entier, dans son état d'avant ou d'après."""
    stage = target / STAGE
    if stage.exists():
        shutil.rmtree(stage)  # reste d'une copie coupée
    stage.mkdir(parents=True)
    placed = {name: stage / str(row) for row, name in enumerate(n for n in changed if n in after)}  # des numéros : Unreal prendrait un second .uplugin pour un autre plugin

    def seal(content):
        note = stage / SEAL
        note.write_text(json.dumps(content, indent=0, sort_keys=True) + "\n", encoding="utf-8")
        settle(note)
        os.replace(note, target / SEAL)

    def untouched(name):
        """Quelqu'un a pu enregistrer un fichier depuis que la copie a été lue."""
        file = target / name
        if (digest(file) if file.is_file() else None) != before.get(name):
            raise PackError("%s vient d'être modifié dans la copie : il n'est pas remplacé" % name)
        return file

    try:
        for name, copy in placed.items():
            shutil.copyfile(files[name], copy)
            if digest(copy) != after[name]:
                raise PackError("%s a changé pendant la copie : relancer la même commande" % name)
            settle(copy)
        if changed:
            seal({"avant": before, "apres": after})
        # Les retraits d'abord : sous Windows, Vieux.h et vieux.h sont le même fichier, et retirer l'un après avoir posé l'autre perdrait les deux.
        for name in changed:
            if name not in after:
                untouched(name).unlink()
                prune((target / name).parent, target)
        for name, copy in placed.items():
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            os.replace(copy, untouched(name))
        seal(after)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
        prune(stage.parent, target)


def unguarded(project):
    """Vrai si le projet laisse un client accélérer son horloge. Unreal livre ce contrôle éteint, et il se règle hors du plugin."""
    ini = Path(project) / "Config" / "DefaultGame.ini"
    text = ini.read_text("utf-8-sig", "replace") if ini.is_file() else ""
    section, on = "", {}
    for line in map(str.strip, text.splitlines()):
        if line.startswith("["):
            section = line.lower()
        elif section == "[/script/engine.gamenetworkmanager]" and (found := re.fullmatch(r"bMovementTimeDiscrepancy(Detection|Resolution)\s*=\s*(\w+)", line, re.I)):
            on[found[1].lower()] = found[2].lower() in ("true", "1", "yes", "on")  # le dernier l'emporte
    return not (on.get("detection") and on.get("resolution"))  # détecter sans corriger ne fait qu'écrire dans le journal


def main():
    p = argparse.ArgumentParser()
    p.add_argument("project", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    try:
        changed = pack(a.project, a.check)
    except PackError as error:
        raise SystemExit(str(error))
    except OSError as error:
        raise SystemExit("Copie interrompue : %s\nFermer Unreal, libérer de la place ou retirer la lecture seule (Perforce : p4 edit), puis relancer la même commande : elle reprend où elle en était." % error)
    print("%d fichier(s) %s" % (len(changed), "changeraient" if a.check else "copiés ou retirés"))
    if unguarded(a.project):
        print("Contre les horloges accélérées, reprendre dans Config/DefaultGame.ini la partie [/Script/Engine.GameNetworkManager] de engine/Aelyra/Config/DefaultGame.ini")


if __name__ == "__main__":
    main()
