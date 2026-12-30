import json
import shutil
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest import mock

from tools.unreal import pack_plugin
from tools.unreal.pack_plugin import PLUGIN, ROOT, SEAL, STAGE, PackError, pack, plan, unguarded


class Pack(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.project = Path(folder.name) / "Jeu"
        self.project.mkdir()
        (self.project / "Jeu.uproject").write_text("{}", "utf-8")
        self.copy = self.project / "Plugins" / "Aelyra"

    def test_la_copie_contient_tout_ce_que_le_plugin_inclut(self):
        files = plan()
        for name in ("Aelyra.uplugin", "Shared/native/zone/realm.cpp", "Shared/native/combat/combat.cpp", "Shared/native/story/story.cpp", "Shared/design/data/realm.json"):
            self.assertIn(name, files)
        self.assertFalse([n for n in files if "_test" in n or n.endswith("bench.cpp")], "les essais hors d'Unreal restent dans le dépôt")
        self.assertTrue(any(n.startswith("Shared/design/data/quest_scripts/") for n in files))

    def test_copier_puis_mettre_a_jour(self):
        self.assertTrue(pack(self.project))
        self.assertEqual((self.copy / "Shared/native/zone/realm.h").read_bytes(), (ROOT / "native/zone/realm.h").read_bytes())
        self.assertEqual(pack(self.project), [], "rien à refaire")
        # Un fichier retiré du dépôt quitte la copie, et ce que la compilation a produit reste.
        seal = json.loads((self.copy / SEAL).read_text("utf-8"))
        (self.copy / "Source" / "Vieux.h").write_text("//", "utf-8")
        seal["Source/Vieux.h"] = sha256(b"//").hexdigest()
        (self.copy / SEAL).write_text(json.dumps(seal), "utf-8")
        for built in ("Binaries", "Data", "Interface"):
            (self.copy / built).mkdir()
            (self.copy / built / "x.bin").write_bytes(b"x")
        self.assertEqual(pack(self.project, check=True), ["Source/Vieux.h"])
        self.assertTrue((self.copy / "Source" / "Vieux.h").exists(), "--check ne touche à rien")
        self.assertEqual(pack(self.project), ["Source/Vieux.h"])
        self.assertFalse((self.copy / "Source" / "Vieux.h").exists())
        self.assertTrue((self.copy / "Binaries" / "x.bin").exists())

    def test_ne_touche_pas_au_travail_des_autres(self):
        with self.assertRaisesRegex(PackError, "uproject"):
            pack(self.project.parent)
        with self.assertRaisesRegex(PackError, "sur place"):
            pack(ROOT / "engine" / "Aelyra")
        self.copy.mkdir(parents=True)
        (self.copy / "Aelyra.uplugin").write_text("autre", "utf-8")
        with self.assertRaisesRegex(PackError, "ne vient pas de cet outil"):
            pack(self.project)
        shutil.rmtree(self.copy)
        pack(self.project)
        for change in (lambda p: p.write_text("// retouche", "utf-8"), lambda p: p.unlink()):
            file = self.copy / "Shared/native/zone/realm.h"
            change(file)
            with self.assertRaisesRegex(PackError, "modifiée sur place"):
                pack(self.project)
            shutil.copyfile(ROOT / "native/zone/realm.h", file)
        (self.copy / "Source" / "Neuf.h").write_text("//", "utf-8")
        with self.assertRaisesRegex(PackError, "Neuf.h"):
            pack(self.project)

    def small(self):
        """Un dépôt de quelques fichiers, pour couper la copie à chacun de ses gestes."""
        root = self.project.parent / "depot"
        for name, text in (("plugin/Aelyra.uplugin", "{}"), ("plugin/Source/A.cpp", '#include "zone/realm.h"'), ("native/zone/realm.h", "// un"), ("design/data/realm.json", "{}")):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text, "utf-8")
        return root, lambda check=False: pack(self.project, check, root, root / "plugin")

    def cut(self, call, after):
        """Lance la copie et la coupe à son n-ième geste sur le disque, au milieu du fichier quand elle en écrit un."""
        left = [after]

        def failing(real, half):
            def act(first, *rest, **more):
                left[0] -= 1
                if left[0] < 0:
                    if half:
                        Path(rest[0]).write_bytes(Path(first).read_bytes()[:1])
                    raise PermissionError("fichier tenu par un autre programme")
                return real(first, *rest, **more)
            return act

        tidy = shutil.rmtree

        def killed(path, ignore_errors=False):
            """Un programme tué ne range rien derrière lui."""
            if not ignore_errors:
                tidy(path)

        with mock.patch.object(shutil, "copyfile", failing(shutil.copyfile, True)), mock.patch.object(pack_plugin.os, "replace", failing(pack_plugin.os.replace, False)), \
                mock.patch.object(Path, "unlink", failing(Path.unlink, False)), mock.patch.object(shutil, "rmtree", killed):
            try:
                call()
                return False
            except PermissionError:
                return True

    def test_une_copie_coupee_se_reprend(self):
        root, copy = self.small()

        def whole():
            """La copie est exactement le dépôt, et l'outil la reconnaît comme la sienne."""
            wanted = plan(root, root / "plugin")
            self.assertEqual({n: p.read_bytes() for n, p in pack_plugin.listing(self.copy).items() if n != SEAL}, {n: p.read_bytes() for n, p in wanted.items()})
            self.assertEqual(copy(), [])
            self.assertFalse((self.project / STAGE).exists())

        cuts = 0
        while True:  # première copie, coupée à chaque geste possible
            shutil.rmtree(self.project / "Plugins", ignore_errors=True)
            shutil.rmtree(self.project / STAGE, ignore_errors=True)
            if not self.cut(copy, cuts):
                break
            copy(check=True)
            copy()
            whole()
            cuts += 1
        self.assertGreater(cuts, 8)
        self.assertFalse(any((self.project / "Plugins").rglob("*.uplugin.*")))

        updates, turn = 0, 0
        while True:  # mise à jour : un fichier change, un arrive, un s'en va ; coupée deux fois, et le dépôt avance entre les deux
            turn += 1
            shutil.rmtree(self.project / STAGE, ignore_errors=True)
            (root / "plugin" / "Vieux.txt").write_text("ancien", "utf-8")
            copy()
            (root / "plugin" / "Vieux.txt").unlink()
            (root / "plugin" / ("Neuf%d.txt" % turn)).write_text("neuf", "utf-8")
            (root / "native/zone/realm.h").write_text("// deux, %d" % turn, "utf-8")
            if not self.cut(copy, updates):
                break
            (root / "native/zone/realm.h").write_text("// trois, %d" % turn, "utf-8")
            self.cut(copy, updates)
            copy()
            whole()
            updates += 1
        self.assertGreater(updates, 5)

    def test_une_copie_coupee_garde_le_travail_des_autres(self):
        root, copy = self.small()
        copy()
        (root / "native/zone/realm.h").write_text("// deux", "utf-8")
        (root / "design/data/realm.json").write_text("[]", "utf-8")
        self.assertTrue(self.cut(copy, 4), "coupée entre deux fichiers")
        mine = self.copy / "Shared/native/zone/realm.h"
        mine.write_text("// à moi", "utf-8")
        with self.assertRaisesRegex(PackError, "modifiée sur place"):
            copy()
        self.assertEqual(mine.read_text("utf-8"), "// à moi")

    def test_un_fichier_qui_change_pendant_la_copie(self):
        root, copy = self.small()
        real = shutil.copyfile

        def late(a, b):
            Path(a).write_text("// pendant la copie", "utf-8")
            return real(a, b)

        with mock.patch.object(shutil, "copyfile", late), self.assertRaisesRegex(PackError, "pendant la copie"):
            copy()
        self.assertFalse(self.copy.exists(), "rien n'est posé")
        self.assertTrue(copy())

    def test_signale_un_projet_sans_controle_des_horloges(self):
        self.assertFalse(unguarded(ROOT / "engine" / "Aelyra"), "le projet du dépôt est protégé")
        self.assertTrue(unguarded(self.project), "aucun réglage")
        ini = self.project / "Config" / "DefaultGame.ini"
        ini.parent.mkdir()
        for text, open_door in (("=True", False), (" = true ", False), ("=1", False), ("=False", True), ("=0", True)):
            ini.write_text("[/Script/Engine.GameNetworkManager]\nbMovementTimeDiscrepancyDetection%s\n" % text, "utf-8")
            self.assertEqual(unguarded(self.project), open_door, text)
        for text in ("; bMovementTimeDiscrepancyDetection=True\n", "[/Script/Autre.Reglage]\nbMovementTimeDiscrepancyDetection=True\n"):
            ini.write_text(text, "utf-8")
            self.assertTrue(unguarded(self.project), text)

    def test_chaque_regle_native_est_compilee_par_le_plugin(self):
        """Un .cpp ajouté dans native/combat, story ou zone et oublié dans Private/Native ne casserait qu'à l'édition de liens, sur le PC."""
        wrapped = {n for n in plan() if n.startswith("Shared/native/") and n.endswith(".cpp")}
        expected = {"Shared/" + p.relative_to(ROOT).as_posix() for part in ("combat", "story", "zone") for p in (ROOT / "native" / part).glob("*.cpp")
                    if not p.stem.endswith("_test") and p.stem != "bench"}
        self.assertLessEqual(expected, wrapped)
        self.assertTrue(PLUGIN.is_dir())


if __name__ == "__main__":
    unittest.main()
