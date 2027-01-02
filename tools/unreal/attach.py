"""Branche le plugin Aelyra dans un projet Unreal, et le retire sans rien laisser.

Copie le plugin et ses règles (voir pack_plugin), l'active dans le .uproject,
puis écrit dans Config/ les seuls réglages dont il a besoin. Aucune carte n'est
touchée. Chaque réglage changé est noté avec sa valeur d'avant : --remove les
rend, sauf ceux que quelqu'un a changés depuis.

    python -m tools.unreal.attach C:/Projets/MonJeu --place orea_quay --model blade=/Game/Heros/SK_Lame
    python -m tools.unreal.attach C:/Projets/MonJeu --remove
"""
import argparse
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from tools.unreal.pack_plugin import PLUGIN, ROOT, PackError, pack

HOST = ROOT / "engine" / "Aelyra" / "Config"                # le projet hôte du dépôt fait référence pour ces réglages
NOTE = Path("Saved") / "Aelyra" / "branchement.json"
OURS = "/Script/AelyraRuntime.AelyraSettings"
PLAY = "/Script/UnrealEd.LevelEditorPlaySettings"
MODE = "?game=/Script/AelyraRuntime.AelyraGameMode"
# Ce qui vient du projet hôte : fichier, section. Le reste de ses réglages n'appartient qu'à lui.
WANTED = (("DefaultInput.ini", "/Script/Engine.InputSettings"), ("DefaultGame.ini", "/Script/Engine.GameNetworkManager"), ("DefaultGame.ini", "/Script/Engine.GameSession"),
          ("DefaultGame.ini", "/Script/UnrealEd.ProjectPackagingSettings"))
ASSET = re.compile(r"/[A-Za-z0-9_]+(?:/[A-Za-z0-9_\-]+)+(?:\.[A-Za-z0-9_\-]+)?")
LINE = re.compile(r"([+\-.!]?)([^=;\[\s][^=]*?)\s*=\s*(.*?)\s*$")


def read(path):
    """Le texte d'un réglage, avec son encodage et ses fins de ligne : Unreal en écrit de plusieurs sortes."""
    if not path.is_file():
        return "", "utf-8", "\n"
    raw = path.read_bytes()
    code = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig" if raw[:3] == b"\xef\xbb\xbf" else "utf-8"
    try:
        text = raw.decode(code)
    except UnicodeDecodeError as error:
        raise PackError("%s est illisible, rien n'est modifié : %s" % (path, error))
    return text.replace("\r\n", "\n"), code, "\r\n" if "\r\n" in text else "\n"


def write(path, text, code="utf-8", line="\n"):
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_name(path.name + ".aelyra")
    fresh.write_bytes(text.replace("\n", line).encode(code))
    os.replace(fresh, path)


class Ini:
    """Un fichier de réglages : on n'y change que la ligne demandée, les autres gardent leur place et leurs commentaires."""

    def __init__(self, path):
        self.path = path
        text, self.code, self.line = read(path)
        self.was = text
        self.rows = text.split("\n") if text else []
        self.fresh = not path.is_file()

    def spans(self, section):
        found, start = [], None
        for n, row in enumerate(self.rows + ["["]):
            if row.lstrip().startswith("["):
                if start is not None:
                    found.append((start, n))
                start = n if row.strip().lower() == "[%s]" % section.lower() else None
        return found

    def find(self, section, key, value=None):
        """Rang de la ligne qui compte : la dernière, comme Unreal. Une liste (+Clé) se cherche avec sa valeur."""
        last = None
        for start, end in self.spans(section):
            for n in range(start + 1, end):
                m = LINE.match(self.rows[n].strip())
                if m and (m[1] + m[2]).lower() == key.lower() and (value is None or m[3] == value):
                    last = n
        return last

    def get(self, section, key, value=None):
        n = self.find(section, key, value)
        return None if n is None else LINE.match(self.rows[n].strip())[3]

    def put(self, section, key, value, old=None):
        n = self.find(section, key, old)
        if value is None:
            if n is not None:
                del self.rows[n]
            return
        row = "%s=%s" % (key, value)
        if n is not None:
            self.rows[n] = row
            return
        if not self.spans(section):
            while self.rows and not self.rows[-1].strip():
                self.rows.pop()
            self.rows += ([""] if self.rows else []) + ["[%s]" % section, ""]
        start, end = self.spans(section)[-1]
        while end - 1 > start and not self.rows[end - 1].strip():
            end -= 1
        self.rows.insert(end, row)

    def drop(self, section):
        """Retire une section que nous avions ajoutée, si plus rien ne s'y trouve."""
        for start, end in reversed(self.spans(section)):
            if not any(row.strip() for row in self.rows[start + 1:end]):
                del self.rows[start:end]
                while self.rows and start == len(self.rows) and not self.rows[-1].strip():
                    self.rows.pop()
                    start -= 1
                if self.rows:
                    self.rows.append("")

    def save(self):
        text = "\n".join(self.rows)
        if text and not text.endswith("\n"):
            text += "\n"
        if text != self.was:
            write(self.path, text, self.code, self.line)


def editor_open():
    """Un éditeur ouvert réécrirait ces réglages en se fermant, et tiendrait les fichiers du plugin."""
    if os.name != "nt":
        return False
    seen = subprocess.run(["tasklist", "/FI", "IMAGENAME eq UnrealEditor.exe", "/NH"], capture_output=True, text=True, errors="replace").stdout
    return "UnrealEditor.exe" in seen


def project_file(project):
    found = sorted(Path(project).glob("*.uproject"))
    if len(found) != 1:
        raise PackError("%s : il faut un seul fichier .uproject, il y en a %d" % (project, len(found)))
    return found[0]


def table(rows):
    """Une table d'Unreal : (("clé", "valeur"),…)."""
    return "(%s)" % ",".join('("%s", "%s")' % (k, v if "." in v.rsplit("/", 1)[-1] else v + "." + v.rsplit("/", 1)[-1]) for k, v in sorted(rows.items()))


def wishes(place, models, weapons, chart, host=HOST):
    """Chaque réglage voulu : fichier, section, clé, valeur."""
    for file, section in WANTED:
        ini = Ini(host / file)
        rows = [LINE.match(ini.rows[n].strip()) for start, end in ini.spans(section) for n in range(start + 1, end)]
        if not any(rows):
            raise PackError("%s du dépôt ne dit rien de [%s]" % (file, section))
        for m in filter(None, rows):
            yield file, section, m[1] + m[2], m[3]
    yield "DefaultGame.ini", OURS, "Place", place
    yield "DefaultGame.ini", OURS, "bTestGround", "False"    # son sol et son soleil d'essai tomberaient au milieu de la carte
    for key, rows in (("Models", models), ("Weapons", weapons)):
        if rows:
            yield "DefaultGame.ini", OURS, key, table(rows)
    if chart:
        yield "DefaultGame.ini", OURS, "Maps", chart
    yield "DefaultEditorPerProjectUserSettings.ini", PLAY, "AdditionalServerGameOptions", MODE


def load(note):
    try:
        known = json.loads(note.read_text("utf-8")) if note.is_file() else {"reglages": [], "sections": [], "fichiers": [], "plugin": None}
        assert isinstance(known, dict) and known.keys() == {"reglages", "sections", "fichiers", "plugin"}
        return known
    except (ValueError, AssertionError):
        raise PackError("%s est illisible, rien n'est modifié" % note)


def attach(project, place="", models=None, weapons=None, chart="", root=ROOT, plugin=PLUGIN):
    project = Path(project).resolve()
    sheet = project_file(project)
    rows, code, line = read(sheet)
    try:
        about = json.loads(rows)
        assert isinstance(about, dict) and isinstance(about.get("Plugins", []), list)
    except (ValueError, AssertionError):
        raise PackError("%s est illisible, rien n'est modifié" % sheet)
    wanted = list(wishes(place, models or {}, weapons or {}, chart, root / "engine" / "Aelyra" / "Config"))
    note = project / NOTE
    known = load(note)
    keep = {(r["fichier"], r["section"], r["cle"]): r for r in known["reglages"]}
    files, done = {}, []
    for file, section, key, value in wanted:
        ini = files.setdefault(file, Ini(project / "Config" / file))
        many = key.startswith("+")
        now = ini.get(section, key, value if many else None)
        if now == value:
            continue
        mine = keep.get((file, section, key))
        if not ini.spans(section) and [file, section] not in known["sections"]:
            known["sections"].append([file, section])
        if ini.fresh and file not in known["fichiers"]:
            known["fichiers"].append(file)
        if mine and now == mine["apres"]:
            mine["apres"] = value                            # notre propre valeur, changée : celle d'avant nous reste la même
        else:
            known["reglages"] = [r for r in known["reglages"] if r is not mine]
            known["reglages"].append({"fichier": file, "section": section, "cle": key, "avant": now, "apres": value})
        ini.put(section, key, value)
        done.append("%s [%s] %s=%s" % (file, section, key, value))

    # Le plugin d'abord : s'il ne peut pas être copié, le projet reste tel qu'il était.
    changed = pack(project, root=root, plugin=plugin)
    entry = next((p for p in about.get("Plugins", []) if isinstance(p, dict) and p.get("Name") == "Aelyra"), None)
    if entry is None or entry.get("Enabled") is not True:
        if known["plugin"] is None:
            known["plugin"] = {"avant": dict(entry) if entry else None}
        if entry:
            entry["Enabled"] = True
        else:
            about.setdefault("Plugins", []).append({"Name": "Aelyra", "Enabled": True})
        done.append("%s : plugin Aelyra actif" % sheet.name)
    for path in [sheet] + [project / "Config" / file for file in files]:
        spare = note.parent / "avant" / path.name
        if path.is_file() and path.name not in known["fichiers"] and not spare.exists():
            spare.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, spare)
    write(note, json.dumps(known, ensure_ascii=False, indent=1) + "\n")  # avant les changements : coupé ici, --remove sait quoi rendre
    if any("plugin Aelyra" in row for row in done):
        write(sheet, json.dumps(about, ensure_ascii=False, indent="\t") + "\n", code, line)
    for ini in files.values():
        ini.save()
    return changed, done


def detach(project):
    project = Path(project).resolve()
    sheet, note = project_file(project), project / NOTE
    if not note.is_file():
        raise PackError("Aucun branchement noté dans %s : rien à retirer" % project)
    known = load(note)
    files, kept = {}, []
    for row in reversed(known["reglages"]):
        ini = files.setdefault(row["fichier"], Ini(project / "Config" / row["fichier"]))
        many = row["cle"].startswith("+")
        now = ini.get(row["section"], row["cle"], row["apres"] if many else None)
        if now == row["apres"]:
            ini.put(row["section"], row["cle"], row["avant"], row["apres"] if many else None)
        elif now != row["avant"]:
            kept.append("%s [%s] %s=%s" % (row["fichier"], row["section"], row["cle"], now))
    for file, section in known["sections"]:
        if file in files:
            files[file].drop(section)
    for ini in files.values():
        if not any(row.strip() for row in ini.rows) and ini.path.name in known["fichiers"]:
            ini.path.unlink(missing_ok=True)
        else:
            ini.save()
    if known["plugin"] is not None:
        text, code, line = read(sheet)
        about = json.loads(text)
        before = known["plugin"]["avant"]
        about["Plugins"] = [p if not (isinstance(p, dict) and p.get("Name") == "Aelyra") else before for p in about.get("Plugins", [])]
        about["Plugins"] = [p for p in about["Plugins"] if p is not None]
        if not about["Plugins"]:
            del about["Plugins"]
        spare = note.parent / "avant" / sheet.name
        if spare.is_file() and json.loads(read(spare)[0]) == about:
            shutil.copyfile(spare, sheet)                    # mise en page comprise
        else:
            write(sheet, json.dumps(about, ensure_ascii=False, indent="\t") + "\n", code, line)
    note.unlink()
    shutil.rmtree(note.parent / "avant", ignore_errors=True)
    return kept


def pairs(rows, root=ROOT):
    """ÉCOLE=/Game/… ou CRÉATURE=/Game/…, avec les noms des données."""
    found, known = {}, set()
    for file in ("classes", "creatures"):
        known |= {r["id"] for r in json.loads((root / "design" / "data" / (file + ".json")).read_text("utf-8"))["records"]}
    for row in rows or []:
        body, _, path = row.partition("=")
        if body not in known or not ASSET.fullmatch(path):
            raise PackError("« %s » : écrire une école ou une créature des données, « = », puis le chemin du modèle dans Unreal, /Game/…" % row)
        found[body] = path
    return found


def main():
    p = argparse.ArgumentParser()
    p.add_argument("project", type=Path)
    p.add_argument("--place", default="", help="lieu de design/data/places.json que pose le serveur ; vide, la carte pose les siens")
    p.add_argument("--model", action="append", metavar="ÉCOLE=/Game/…", help="modèle d'une école ou d'une créature")
    p.add_argument("--weapon", action="append", metavar="ÉCOLE=/Game/…")
    p.add_argument("--remove", action="store_true")
    a = p.parse_args()
    try:
        if editor_open():
            raise PackError("Un éditeur Unreal est ouvert : le fermer d'abord, il réécrirait ces réglages")
        if a.remove:
            kept = detach(a.project)
            print("Réglages rendus. Plugins/Aelyra est resté : il ne sert plus, on peut le supprimer.")
            for row in kept:
                print("  gardé, quelqu'un l'a changé depuis : " + row)
            return
        if a.place and a.place not in {r["id"] for r in json.loads((ROOT / "design" / "data" / "places.json").read_text("utf-8"))["records"]}:
            raise PackError("Lieu inconnu de design/data/places.json : " + a.place)
        changed, done = attach(a.project, a.place, pairs(a.model), pairs(a.weapon))
    except PackError as error:
        raise SystemExit(str(error))
    except OSError as error:
        raise SystemExit("Branchement interrompu : %s\nRelancer la même commande, ou --remove pour rendre les réglages." % error)
    print("%d fichier(s) du plugin copiés ou retirés, %d réglage(s) :" % (len(changed), len(done)))
    for row in done:
        print("  " + row)
    print("Reste à compiler, éditeur fermé. En jeu hors de l'éditeur, ajouter « %s » au nom de la carte." % MODE)


if __name__ == "__main__":
    main()
