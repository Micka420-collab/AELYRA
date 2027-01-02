"""Des fautes que seul Unreal voyait, sur le PC : un nom de type déclaré deux fois, une variable locale qui masque un
membre, et un fichier qui se sert d'un type ou d'une macro du plugin sans inclure son en-tête ;
ou une fiche que les gestes réclament et que personne n'ouvre."""

import re
import unittest
from collections import defaultdict
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "engine/Aelyra/Plugins/Aelyra/Source/AelyraRuntime"
TYPE = r"(?:auto|bool|float|double|u?int(?:8|16|32|64)|size_t|[FUAETS][A-Z]\w*(?:::\w+)?(?:<[^;{}()]*>)?)"


def texts(*patterns):
    for pattern in patterns:
        for path in sorted(SOURCE.rglob(pattern)):
            yield path.name, re.sub(r"//[^\n]*|/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)


def classes():
    """Chaque classe du plugin : sa mère, et ses membres."""
    found = {}
    for _, text in texts("*.h"):
        for m in re.finditer(r"^class (?:AELYRARUNTIME_API )?(\w+)[^;{]*?(?:: public (\w+))?[^;{]*\n?\{(.*?)^\};", text, re.S | re.M):
            body = re.sub(r"\bUPROPERTY\((?:[^()]|\([^()]*\))*\)", "", m.group(3))
            members = set(re.findall(rf"^\s*(?:mutable |const )*(?:class |struct )?{TYPE}[\s*&]+(\w+)(?:\[[^\]]*\])?\s*(?:=[^;]*|\{{[^;]*\}})?;", body, re.M))
            found[m.group(1)] = (m.group(2), members)
    return found


class SourceTest(unittest.TestCase):
    def test_chaque_type_n_est_declare_qu_une_fois(self):
        where = defaultdict(list)
        for name, text in texts("*.h"):
            for m in re.finditer(r"^DECLARE_\w*DELEGATE(?:_RetVal\w*\([^,]+,|\w*\()\s*(F\w+)|^(?:struct|class|enum class) (?:AELYRARUNTIME_API )?(\w+)[^;]*$", text, re.M):
                where[m.group(1) or m.group(2)].append(name)
        self.assertGreater(len(where), 40)
        self.assertEqual({k: v for k, v in where.items() if len(v) > 1}, {})

    def test_aucune_variable_ne_masque_un_membre(self):
        known = classes()
        self.assertIn("Kind", known["UAelyraCombatComponent"][1])
        seen, hidden = 0, []
        for name, text in texts("*.cpp"):
            for m in re.finditer(r"^[^\s#/}][^\n;]*?\b(\w+)::~?\w+\(([^;{]*?)\)[^;{]*\n\{(.*?)^\}", text, re.S | re.M):
                owner, members = m.group(1), set()
                while owner in known:
                    members |= known[owner][1]
                    owner = known[owner][0]
                seen += bool(members)
                for local in re.finditer(rf"(?<![\w.:>]){TYPE}[\s*&]+(\w+)\s*(?:=|;|\{{|:|,|\)|$)", m.group(2) + "\n" + m.group(3), re.M):
                    if local.group(1) in members:
                        hidden.append(f"{name} : {local.group(1)} dans {m.group(0).splitlines()[0]}")
        self.assertGreater(seen, 150)
        self.assertEqual(hidden, [])

    def test_chaque_fichier_inclut_ce_dont_il_se_sert(self):
        text = dict(texts("*.h", "*.cpp"))
        links = {name: {Path(i).name for i in re.findall(r'^\s*#include "([^"]+)"', body, re.M)} & set(text) for name, body in text.items()}
        home = {}
        for name, body in text.items():
            if name.endswith(".h"):
                for m in re.finditer(r"^(?:struct|class|enum class) (?:AELYRARUNTIME_API )?(\w+)[^;]*$|^namespace (\w+)", body, re.M):
                    home.setdefault(m.group(1) or m.group(2), set()).add(name)
        self.assertIn("FAelyraData", home)
        missing = []
        for name, body in text.items():
            if not name.endswith(".cpp"):
                continue
            near, todo = set(), [name]
            while todo:
                for other in links[todo.pop()] - near:
                    near.add(other)
                    todo.append(other)
            for word in set(re.findall(r"\b([FUAE]?[Aa]elyra\w*)::|<([UA]Aelyra\w+)>\(", body)):
                word = next(filter(None, word))
                if word != "aelyra" and word in home and not home[word] & (near | {name}):
                    missing.append(f"{name} : {word} ({', '.join(sorted(home[word]))})")
            macros = {m for other in near for m in re.findall(r"^\s*#define (AELYRA_\w+)", text[other], re.M)}
            for line in body.splitlines():
                if m := re.match(r"\s*#(define|undef) (AELYRA_\w+)", line):
                    (macros.add if m.group(1) == "define" else macros.discard)(m.group(2))
                else:
                    missing += [f"{name} : {word} hors de sa portée" for word in re.findall(r"\b(AELYRA_\w+)\(", line) if word not in macros]
        self.assertEqual(missing, [])

    def test_every_sheet_the_gestures_need_is_read(self):
        """Une fiche que native/gesture réclame par son nom et que le plugin n'ouvre pas : aucun geste en jeu, et un simple avertissement."""
        native = SOURCE.parents[5] / "native/gesture/gesture.cpp"
        asked = set(re.findall(r'files\.find\("(\w+)"\)', native.read_text(encoding="utf-8")))
        given = set(re.findall(r'Files\["(\w+)"\]', (SOURCE / "Private/AelyraData.cpp").read_text(encoding="utf-8")))
        self.assertTrue(asked)
        self.assertEqual(asked - given, set())


if __name__ == "__main__":
    unittest.main()
