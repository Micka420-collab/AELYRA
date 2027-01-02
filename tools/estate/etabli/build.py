"""Construit l'établi jouable : un dossier à ouvrir dans un navigateur, depuis les données du jeu et les images du projet.

    python -m tools.estate.etabli.build DOSSIER --partage /mnt/project-files
    python -m http.server --directory DOSSIER

Les règles sont dans regles.js, le jumeau de tools/estate. La chasse, le port et les autres joueurs sont inventés (monde.js), et la page le dit.
Images et sons ne sont pas dans le dépôt, ils viennent du dossier partagé du projet : objets et salle (rendus Blender), cartes et cadres (dessinés
par le code du jeu), sons enregistrés CC0 ou du domaine public. Il faut Pillow, numpy, fontTools et ffmpeg ; les essais du dépôt n'en ont pas besoin.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from ..world import DATA, Rules
from .donnees import rules_for_js, world

HERE = Path(__file__).resolve().parent
FONTS = DATA.parent / "interface" / "polices"
PAGE = ("index.html", "style.css", "regles.js", "monde.js", "sons.js", "scene.js", "ecran.js")
SMALL, WIDE, WEAPON, OBJECT = 128, 12, 512, 320    # côté d'une petite image et nombre par rangée ; côté des grandes
ZONES = {"city_orea": "orea_quay", "city_ostrelle": "ostrelle", "city_vesperine": "vesperine", "city_cindre": "cindre", "city_aumelin": "aumelin"}
FRAMES = {"Fenetre": 640, "PanneauFin": 256, "BoutonJade": 768, "BoutonJadeVif": 768, "BoutonJadeEteint": 768, "Alveole": 192, "AlveoleChoisie": 192, "Cire": 320, **{"Rarete_" + r: 192 for r in ("common", "uncommon", "rare", "epic", "legendary", "mythic")}}
SIGNS = ("Epee", "Enclume", "Troc", "Plume", "Patte", "SacOrne", "Pieces", "Carte", "Oreille", "Coche", "Cadenas", "Etoile", "Armure", "Botte", "Relique", "Maison", "Selle", "Sceau", "Foyer", "Titan", "Groupe", "Alarme", "Fiole", "Engrenage", "Ranger")
# nom dans la page : (fichier, début, durée). Crédits : sons/CREDITS.md du dossier partagé, tous CC0 ou domaine public.
SOUNDS = {
    **{"enclume%d" % n: ("effets/enclume_0%d.wav" % n, 0, 1.6) for n in (1, 2, 3)}, "plonge": ("effets/trempe_01.wav", 0, 1.97), **{"maille%d" % n: ("effets/maille_0%d.wav" % n, 0, .45) for n in (1, 2, 3)},
    **{"goutte%d" % k: ("port/S_Astra_Goutte_0%d.wav" % n, 0, .8) for k, n in ((1, 1), (2, 3), (3, 7))}, **{"corde%d" % k: ("port/S_Astra_Bois_Corde_%02d.wav" % n, 0, 1.1) for k, n in ((1, 3), (2, 5), (3, 9))},
    "midi": ("effets/bronze_01.wav", 0, 4.5), "gong": ("effets/bronze_03.wav", 0, 3.5), "verre": ("effets/bol_chante_04.wav", 0, 5), "cloche": ("port/S_Astra_Cloche_02.wav", 0, 2.2),
    "toile": ("effets/cape_03.wav", 0, .8), "souffle": ("effets/souffle_01.wav", 0, .8), "dechire": ("effets/etoffe_dechire_04.wav", 0, .5), "coeur": ("scenes/coeur_battement_01.wav", 0, .7),
}
AIRS = {"city_orea": ("eau_canal", 20), "city_ostrelle": ("vent_cimes", 20), "city_vesperine": ("vent_cordages", 20), "city_cindre": ("feu_camp", 20), "city_aumelin": ("feuillages_01", 20), "foule": ("foule_marche_01", 30)}
AIR_S, GAP_S, RATE = 15, .12, 32000


def lent(rules):
    """L'arme prêtée à chaque classe, la même que Monde.lent."""
    rows = [r for r in rules.equipment["records"] if r["slot"] == "weapon" and rules.items[r["id"]]["rarity"] == "legendary"]
    return [min((r for r in rows if r["class_id"] == kind), key=lambda r: r["item_level"])["id"] for kind in ("blade", "axe", "staff", "necromancer", "bow")]


def seam(image):
    """La ligne que suit la couture de lumière : le milieu de la partie la plus large, le long du grand axe de l'arme. [x, y, demi-largeur], de 0 à 1."""
    import numpy as np
    alpha = np.asarray(image.convert("RGBA").resize((200, 200)))[:, :, 3] > 140
    ys, xs = np.nonzero(alpha)
    middle = np.array([xs.mean(), ys.mean()])
    axis = np.linalg.svd(np.stack([xs, ys], 1)[::7] - middle, full_matrices=False)[2][0]
    if axis[1] > 0:                                # du manche, en bas, vers la pointe
        axis = -axis
    side, along = np.array([-axis[1], axis[0]]), (np.stack([xs, ys], 1) - middle) @ axis
    rows, before = [], None
    for t in np.linspace(*np.quantile(along, (.06, .97)), 64):
        run, runs = [], []
        for s in np.arange(-100, 100, .5):
            x, y = np.round(middle + axis * t + side * s).astype(int)
            if 0 <= x < 200 and 0 <= y < 200 and alpha[y, x]:
                run.append(s)
            elif run:
                runs.append(run)
                run = []
        if not runs:
            continue
        best = max(runs, key=lambda r: len(r) - (0 if before is None else 1.5 * abs((r[0] + r[-1]) / 2 - before)))
        before = (best[0] + best[-1]) / 2
        rows.append([t, before, len(best) / 4])
    table = np.array(rows)
    for k in (1, 2):                               # lissage : la couture est un fil, pas un électrocardiogramme
        table[:, k] = np.convolve(np.pad(table[:, k], 5, mode="edge"), np.ones(11) / 11, "valid")
    return [[round(float(v), 4) for v in (*((middle + axis * t + side * s) / 200), w / 200)] for t, s, w in table]


def lamps(image):
    """Les fenêtres et les lanternes d'une carte, pour les allumer la nuit : [x, y], de 0 à 1. Les grandes taches claires (ballon, soleil, courge) n'en sont pas."""
    import numpy as np
    a = np.asarray(image.convert("RGB").resize((768, 768))).astype(float) / 255
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    hot, out = (r > .86) & (g > .55) & (b < .55) & (r - b > .42), []
    for y in range(8, 760, 8):
        for x in range(8, 760, 8):
            ys, xs = np.nonzero(hot[y:y + 8, x:x + 8])
            if 3 <= len(xs) <= 26 and hot[max(0, y - 8):y + 16, max(0, x - 8):x + 16].sum() < 90:
                out.append([round((x + xs.mean()) / 768, 4), round((y + ys.mean()) / 768, 4)])
    return out


def pictures(rules, shared, out):
    """Petites images sur une planche, grandes images sur une planche par métier ou par classe. Rend ce que la page doit savoir pour les placer."""
    from PIL import Image
    icons, kit = shared / "objets" / "icones", (shared / "interface" / "textures", DATA.parents[1] / "tools" / "orea_01" / "interface" / "textures")
    (out / "images").mkdir(parents=True, exist_ok=True)
    open_kit = lambda name: Image.open(next(p for p in (d / ("T_UI_%s.png" % name) for d in kit) if p.exists())).convert("RGBA")

    def sheet(name, pictures, side, wide, quality):
        """Une planche de carrés. Rend la place de chacun."""
        im = Image.new("RGBA", (side * wide, side * -(-len(pictures) // wide)))
        for k, (_, picture) in enumerate(pictures):
            im.paste(picture.resize((side, side), Image.LANCZOS), (k % wide * side, k // wide * side))
        im.save(out / "images" / (name + ".webp"), quality=quality, method=4)
        return {i: [name, k % wide * side, k // wide * side, side] for k, (i, _) in enumerate(pictures)}

    names = sorted(p.stem for p in icons.glob("*.png") if p.stem in rules.items)
    art = {n: Image.open(icons / (n + ".png")).convert("RGBA") for n in names}
    first, groups, kinds = lent(rules), {}, {r["id"]: r["class_id"] for r in rules.equipment["records"]}
    for n in names:
        if rules.items[n]["category"] == "weapon":
            if n not in first and n in kinds:
                groups.setdefault(kinds[n], []).append(n)
        else:
            for r in rules.recipes.values():
                if r["output_item"] == n:
                    groups.setdefault(r["profession"], []).append(n)
                    break
    big = sheet("prets", [(n, art[n]) for n in first], WEAPON, 3, 84)
    for name, members in groups.items():
        weapon = rules.items[members[0]]["category"] == "weapon"
        big.update(sheet(name, [(n, art[n]) for n in members], WEAPON if weapon else OBJECT, 3 if weapon else 6, 82))
    cells = sheet("objets", [(n, art[n]) for n in names], SMALL, WIDE, 82)
    signs = sheet("signes", [(n, open_kit("ICO_" + n)) for n in SIGNS], 96, 5, 88)
    lights = {}
    for city, zone in ZONES.items():
        with Image.open(kit[0] / ("T_UI_Carte_%s.png" % zone)) as im:
            lights[city] = lamps(im)
            im.convert("RGB").resize((1024, 1024), Image.LANCZOS).save(out / "images" / (city + ".webp"), quality=70, method=6)
    with Image.open(kit[0] / "T_UI_Table.png") as im:
        im.convert("RGB").resize((1600, 900), Image.LANCZOS).save(out / "images" / "salle.webp", quality=80, method=6)
    for name, width in FRAMES.items():
        im = open_kit(name)
        im.resize((width, round(im.height * width / im.width)), Image.LANCZOS).save(out / "images" / (name + ".webp"), quality=88, method=6)
    strip = lambda places: {i: v[1:3] for i, v in places.items()}
    return {"small": {"wide": WIDE, "rows": -(-len(names) // WIDE), "side": SMALL, "at": strip(cells)}, "signs": {"wide": 5, "rows": -(-len(SIGNS) // 5), "side": 96, "at": strip(signs)},
            "big": big, "seams": {n: seam(art[n]) for n in names if rules.items[n]["category"] == "weapon"}, "lamps": lights}


def sounds(shared, out):
    """Deux bandes, les bruits et les ambiances, au même volume. Rend la place de chaque son : [début, durée], en secondes."""
    import numpy as np
    (out / "sons").mkdir(parents=True, exist_ok=True)

    def read(path, start, length):
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(start), "-t", str(length), "-i", str(shared / "sons" / path), "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"], check=True, capture_output=True).stdout
        return np.frombuffer(raw, "f4").copy()

    def tape(name, clips, rate):
        places, rows, at = {}, [], 0
        for key, clip in clips.items():
            places[key] = [name, round(at / RATE, 4), round(len(clip) / RATE, 3)]
            rows += [clip, np.zeros(int(GAP_S * RATE), "f4")]
            at += len(clip) + int(GAP_S * RATE)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "1", "-i", "-", "-b:a", rate, str(out / "sons" / (name + ".mp3"))], input=np.concatenate(rows).tobytes(), check=True)
        return places

    noises = {}
    for key, (path, start, length) in SOUNDS.items():
        clip = read(path, start, length)
        end = min(len(clip) // 2, int(.25 * RATE))
        clip[-end:] *= np.linspace(1, 0, end) ** 2
        noises[key] = clip * .8 / max(1e-4, abs(clip).max())
    airs = {key: (clip := read("ambiances/%s.wav" % name, start, AIR_S)) * np.clip(.07 / max(1e-4, np.sqrt((clip ** 2).mean())), 0, .9 / max(1e-4, abs(clip).max())) for key, (name, start) in AIRS.items()}
    return {**tape("bruits", noises, "80k"), **tape("airs", airs, "56k")}


def fonts(out):
    """Alegreya, sous licence OFL, réduite aux lettres du français."""
    from fontTools import subset
    from fontTools.ttLib import TTFont
    (out / "polices").mkdir(parents=True, exist_ok=True)
    for name in ("Alegreya-Medium", "Alegreya-Bold", "Alegreya-BoldItalic"):
        f = TTFont(FONTS / (name + ".ttf"))
        s = subset.Subsetter(subset.Options(layout_features=["kern", "liga", "lnum", "pnum", "tnum"], notdef_outline=True))
        s.populate(unicodes=[*range(0x20, 0x7f), *range(0xa0, 0x180), 0x2018, 0x2019, 0x201c, 0x201d, 0x2013, 0x2026, 0x202f, 0x2212, 0x00d7])
        s.subset(f)
        f.flavor = "woff2"
        f.save(out / "polices" / (name + ".woff2"))
    shutil.copy(FONTS / "OFL-Alegreya.txt", out / "polices" / "OFL-Alegreya.txt")


def build(out, shared, only_code=False):
    """`only_code` ne refait que la page et les données : images, sons et polices déjà construits restent."""
    rules, out, shared = Rules.load(), Path(out), Path(shared)
    out.mkdir(parents=True, exist_ok=True)
    facts = out / ".places.json"
    if not (only_code and facts.exists()):
        facts.write_text(json.dumps({"images": pictures(rules, shared, out), "sounds": sounds(shared, out)}), "utf-8")
        fonts(out)
    for name in PAGE:
        shutil.copy(HERE / name, out / name)
    data = {"rules": rules_for_js(rules), "places": world(rules), **json.loads(facts.read_text("utf-8"))}
    (out / "donnees.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    cli.add_argument("out")
    cli.add_argument("--partage", default="/mnt/project-files")
    cli.add_argument("--code", action="store_true", help="ne refaire que la page et les données")
    args = cli.parse_args()
    build(args.out, args.partage, args.code)
    files = [p for p in Path(args.out).rglob("*") if p.is_file() and not p.name.startswith(".")]
    print("%s : %d fichiers, %.1f Mo" % (args.out, len(files), sum(p.stat().st_size for p in files) / 1e6))
