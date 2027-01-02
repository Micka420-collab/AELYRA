"""Ce que la couche Unreal des écrans attend du dépôt. Rien n'est compilé contre Unreal ici."""
import configparser
import json
import re
import struct
import unittest
from pathlib import Path

from tools.interface import catalogue, fiche, images, reglages

ROOT = Path(__file__).resolve().parents[2]
NATIVE = ROOT / "native" / "interface"
MODULE = ROOT / "engine" / "Aelyra" / "Plugins" / "Aelyra" / "Source" / "AelyraRuntime"
SHEETS = ROOT / "design" / "interface"


class Unreal(unittest.TestCase):
    def test_every_native_file_is_compiled_in_the_module(self):
        wanted = {f"interface/{p.name}" for p in NATIVE.glob("*.cpp") if p.name != "web_api.cpp"} | {"interface/host/host.cpp", "interface/host/preferences.cpp"}
        found = set()
        for path in (MODULE / "Private" / "Native").glob("Interface_*.cpp"):
            found |= set(re.findall(r'#include "(interface/[\w/]+\.cpp)"', path.read_text("utf-8")))
        self.assertEqual(found, wanted)

    def test_no_native_name_is_an_unreal_macro(self):
        """`check(…)` est une macro d'Unreal : une fonction de ce nom compile partout, sauf dans le jeu."""
        macros = r"(?<![\w.>:])(check|checkf|checkSlow|checkCode|checkNoEntry|verify|verifyf|ensure|ensureMsgf|ensureAlways|TEXT|PI|IN|OUT|INDEX_NONE)\s*\("
        for path in [*NATIVE.glob("*.h"), *NATIVE.glob("*.cpp"), *(NATIVE / "host").glob("*.*")]:
            if path.name == "web_api.cpp":
                continue
            for n, line in enumerate(path.read_text("utf-8").splitlines(), 1):
                code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', line).split("//")[0]
                self.assertIsNone(re.search(macros, code), f"{path.name}:{n} : {line.strip()}")

    def test_a_type_name_is_used_once(self):
        """Deux types du même nom dans le même espace de noms : chaque fichier compile, et le programme prend l'un pour l'autre."""
        seen = {}
        for path in [*NATIVE.glob("*.h"), *(NATIVE / "host").glob("*.h")]:
            for name in re.findall(r"^(?:struct|class|enum class|enum) (\w+)[^;\n]*\{", path.read_text("utf-8"), re.M):
                self.assertNotIn(name, seen, f"{name} : {path.name} et {seen.get(name)}")
                seen[name] = path.name
        self.assertGreater(len(seen), 40)

    def test_images_and_catalog_are_up_to_date(self):
        lost, idle = images.check()
        self.assertEqual((lost, idle), ([], []))
        self.assertFalse(images.stale(), "design/data a changé : relancer python -m tools.interface.images")

    def test_every_kind_of_item_has_a_name_and_an_icon(self):
        """Une catégorie ou un objet de plus dans design/data se voit tout de suite, même si les écrans ne le montrent pas encore."""
        rows = json.loads(images.SHEET.read_text("utf-8"))["images"]
        bare = {}
        for item in json.loads((ROOT / "design/data/items.json").read_text("utf-8"))["records"]:
            if item["category"] not in catalogue.CATEGORIES: bare.setdefault(item["category"], []).append("catégorie sans nom dans tools/interface/catalogue.py")
            if f"Icones/{item['id']}" not in rows: bare.setdefault(item["category"], []).append(item["id"])
        self.assertEqual(bare, {}, "objets sans icône, par catégorie")

    def test_images_are_well_formed(self):
        rows = json.loads(images.SHEET.read_text("utf-8"))["images"]
        self.assertEqual(len({r["asset"] for r in rows.values()}), len(rows), "deux images auraient la même texture")
        for key, row in rows.items():
            self.assertTrue(all(v > 0 for v in row["size"]), key)
            slices = row.get("slices", [0, 0, 0, 0])
            self.assertTrue(slices[0] + slices[2] < 1 and slices[1] + slices[3] < 1, f"{key} : cadre sans milieu")

    def test_fonts_are_shipped_with_their_licence_and_every_letter(self):
        folder = SHEETS / "polices"
        asked = re.findall(r'TEXT\("(Alegreya-\w+\.ttf)"\)', (MODULE / "Private/Interface/AelyraEcrans.cpp").read_text("utf-8"))
        self.assertEqual(sorted(asked), sorted(p.name for p in folder.glob("*.ttf")))
        self.assertIn("SIL Open Font License", (folder / "OFL-Alegreya.txt").read_text("utf-8"))
        text = "".join(p.read_text("utf-8") for p in [*SHEETS.glob("*.json"), *(ROOT / "design" / "data").rglob("*.json")])
        for path in NATIVE.glob("*.cpp"):                      # textes écrits dans le C++, en clair ou en \\uXXXX
            words = "".join(re.findall(r'"(?:[^"\\\n]|\\.)*"', re.sub(r"//.*", "", path.read_text("utf-8"))))
            text += words + "".join(chr(int(c, 16)) for c in re.findall(r"\\u([0-9a-fA-F]{4})", words))
        asked, arrows = {c for c in text if ord(c) >= 0x20}, set("←↑→↓")
        for path in folder.glob("*.ttf"):
            known = {chr(c) for c in glyphs(path)}
            lost = asked - known - (arrows if "Italic" in path.name else set())      # les flèches ne servent qu'aux touches
            self.assertEqual({f"{c} U+{ord(c):04X}" for c in lost}, set(), f"{path.name} : caractères absents")

    def test_build_refuses_a_missing_file(self):
        build = (MODULE / "AelyraRuntime.Build.cs").read_text("utf-8")
        for name in ("catalogue.json", "images.json", "polices/Alegreya-Medium.ttf"):
            self.assertIn(f'"{name}"', build)

    def test_widget_names_are_unique_and_legal(self):
        """Un nom de widget devient un nom d'objet Unreal : sans doublon, sans caractère interdit, et sans jouer sur la casse."""
        for stem in fiche.SCREENS:
            names = [w["name"] for w, _ in fiche.walk(fiche.load(stem)["root"]) if w.get("name")]
            self.assertEqual(len({n.lower() for n in names}), len(names), stem)
            self.assertEqual([n for n in names if not re.fullmatch(r"\w+", n)], [], stem)

    def test_no_local_name_hides_a_widget_member(self):
        """Unreal compile le masquage d'un membre comme une erreur. UWidget a des membres Slot, Cursor, Visibility…"""
        members = "Slot|Cursor|Visibility|Navigation|Clipping|RenderTransform|RenderOpacity|ToolTipText|Padding|Priority|WidgetTree"
        source = (MODULE / "Private/Interface/AelyraEcran.cpp").read_text("utf-8")
        inside = source[source.index("bool UAelyraEcran::Setup"):]
        self.assertEqual(re.findall(rf"^.*(?:[\w>&*] |\*|&)(?:{members})(?: =|\(|,|\)|;).*$", re.sub(r"(->|\.|::)(\w+)", "", inside), re.M), [])

    def test_every_setting_is_applied_or_says_why_not(self):
        """Un réglage de la table que le jeu n'applique pas doit donner sa raison, et rien ne doit être promis deux fois."""
        code, table = (MODULE / "Private/Interface/AelyraReglages.cpp").read_text("utf-8"), reglages.load()
        applied, later = (set(re.findall(r'\{"(\w+)", ', code[code.index(start):code.index("};", code.index(start))])) for start in ("Applied = {", "Later = {"))
        self.assertEqual(applied & later, set())
        self.assertEqual(applied | later, {r["cle"] for r in [*table["reglages"], table["profil"]]})

    def test_settings_are_written_only_when_the_screen_closes(self):
        """Une réglette qui glisse demande dix valeurs par seconde : aucune ne doit écrire un fichier."""
        code = (MODULE / "Private/Interface/AelyraReglages.cpp").read_text("utf-8")
        bodies = {m[1]: m[2] for m in re.finditer(r"^\S[^\n]*UAelyraReglages::(\w+)\([^\n]*\n\{\n(.*?)^\}", code, re.M | re.S)}
        self.assertEqual({n for n, b in bodies.items() if re.search(r"SetString\(|ResetKeyInSection\(|SaveSettings\(|->Flush\(", b)}, {"Write"})
        self.assertEqual({n for n, b in bodies.items() if "Write();" in b}, {"Leave"})
        self.assertEqual({n for n, b in bodies.items() if "Leave();" in b}, {"Deinitialize"})

    def test_the_settings_know_every_key_of_the_game(self):
        """Un geste est reconnu à sa touche de départ : une touche du contrôleur absente de la table ne se changerait pas."""
        code, table = (MODULE / "Private/AelyraPlayerController.cpp").read_text("utf-8"), reglages.load()
        body = code[code.index("::SetupInputComponent"):]
        body = body[:body.index("\n}\n")]
        self.assertGreater(body.index("->Adopt(*this, *Keys)"), body.rindex("BindAction("))      # confié aux réglages une fois rempli
        keys = set(re.findall(r"EKeys::(\w+)", body))
        whole = {"Mouse2D", "Gamepad_Left2D", "Gamepad_Right2D"}      # la souris et les manches ne sont pas des actions de la table
        self.assertLessEqual(whole, keys)
        keys -= whole
        self.assertEqual({k for k in keys if k.startswith("Gamepad_")}, set())      # les boutons viennent de la table, et d'elle seule
        self.assertGreater(len(keys), 25)
        self.assertEqual({k for k in keys if not reglages.owner(table, k)}, set())
        for sign, digit in table["touches"]["azerty"].items():
            self.assertEqual(reglages.owner(table, sign), reglages.owner(table, digit), sign)

    def test_the_settings_can_always_be_opened(self):
        """Échap et Menu ne se donnent à aucune action : quoi que la personne choisisse, elle peut revenir en arrière."""
        code, table = (MODULE / "Private/Interface/AelyraEcrans.cpp").read_text("utf-8"), reglages.load()
        opening = set(re.findall(r"\{EKeys::(\w+), SettingsId\}", code))
        self.assertLessEqual({"Escape", "Gamepad_Special_Right"}, opening & set(table["touches"]["annuler"]))
        for name in reglages.keys(table, "touche") | reglages.keys(table, "bouton"):
            self.assertNotIn(name.split("+")[-1], table["touches"]["annuler"])

    def test_screens_do_not_swallow_the_buttons_of_the_game(self):
        """Le contexte des écrans passe avant celui du jeu : s'il avalait la croix gauche, « LT + croix gauche » n'y arriverait plus."""
        code = (MODULE / "Private/Interface/AelyraEcrans.cpp").read_text("utf-8")
        self.assertEqual(code.count("NewObject<UInputAction>"), code.count("->bConsumeInput = false;"))

    def test_the_hud_names_the_chosen_keys(self):
        """L'affichage de jeu lit les touches de la personne : écrites en dur, elles seraient fausses au premier changement."""
        code = (MODULE / "Private/AelyraHUD.cpp").read_text("utf-8")
        self.assertEqual(re.findall(r'TEXT\("(?:[^"]*\. )?\w(?: : [^"]*)?"\)', code), [])
        named = set(re.findall(r'TEXT\("(technique_\d|voie_\w|interagir)"\)', code))
        self.assertEqual(len(named), 11)
        self.assertLessEqual(named, {a["id"] for a in reglages.load()["actions"]})

    def test_the_quality_levels_keep_the_promises_of_the_screen(self):
        """« Clairsemée, jamais supprimée », « une seule ombre simple »… : les niveaux d'Epic feraient autre chose."""
        levels = configparser.ConfigParser(comment_prefixes=";")
        levels.read(MODULE.parents[3] / "Config" / "DefaultScalability.ini", "utf-8")
        told = {r["cle"]: r.get("precisions", {}) for r in reglages.load()["reglages"]}
        self.assertTrue(told["ombres"]["0"] and told["vegetation"]["0"] and told["textures"]["0"] and told["distance"]["4"])
        self.assertGreater(levels.getint("ShadowQuality@0", "r.ShadowQuality"), 0)
        for density in ("foliage.DensityScale", "grass.DensityScale"):
            self.assertTrue(0 < levels.getfloat("FoliageQuality@0", density) < 0.4, density)      # 0,4 : le niveau suivant, chez Epic
        self.assertLessEqual(levels.getfloat("TextureQuality@0", "r.Streaming.MipBias"), 1)
        self.assertEqual(levels.getfloat("ViewDistanceQuality@Cine", "r.ViewDistanceScale"), 2)

    def test_written_text_is_compared_with_its_case(self):
        """« == » et « != » entre deux FString ignorent la casse : un champ ne verrait pas « b » devenir « B »."""
        for path in (MODULE / "Private" / "Interface").glob("*.cpp"):
            self.assertEqual(re.findall(r"^.*ToString\(\) [!=]= .*$", path.read_text("utf-8"), re.M), [], path.name)


def glyphs(path):
    """Codes de caractères d'une police TrueType, lus dans sa table cmap (format 4)."""
    data = path.read_bytes()
    count = struct.unpack(">H", data[4:6])[0]
    tables = {data[12 + 16 * i:16 + 16 * i]: struct.unpack(">II", data[20 + 16 * i:28 + 16 * i]) for i in range(count)}
    base = tables[b"cmap"][0]
    out = set()
    for i in range(struct.unpack(">H", data[base + 2:base + 4])[0]):
        at = base + struct.unpack(">I", data[base + 8 + 8 * i:base + 12 + 8 * i])[0]
        if struct.unpack(">H", data[at:at + 2])[0] != 4:
            continue
        n = struct.unpack(">H", data[at + 6:at + 8])[0] // 2
        ends = struct.unpack(f">{n}H", data[at + 14:at + 14 + 2 * n])
        starts = struct.unpack(f">{n}H", data[at + 16 + 2 * n:at + 16 + 4 * n])
        for a, b in zip(starts, ends):
            if b != 0xFFFF:
                out |= set(range(a, b + 1))
    return out


if __name__ == "__main__":
    unittest.main()
