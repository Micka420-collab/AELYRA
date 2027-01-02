import json
import shutil
import sys
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest import mock

from tools.unreal import pack_plugin
from tools.unreal.pack_plugin import PLUGIN, ROOT, SEAL, STAGE, PackError, listing, main, pack, plan, unguarded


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
        for name in ("Aelyra.uplugin", "Shared/native/zone/realm.cpp", "Shared/native/combat/combat.cpp", "Shared/native/story/story.cpp", "Shared/native/voice/headset.cpp",
                     "Shared/native/third_party/monocypher/monocypher.c", "Shared/native/net/contract.h", "Shared/design/data/realm.json"):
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

    def alone(self):
        """Unreal cherche les plugins partout dans Plugins/ : même coupée, la copie n'en montre jamais un second."""
        self.assertLessEqual({p.relative_to(self.project).as_posix() for p in (self.project / "Plugins").rglob("*.uplugin*")}, {"Plugins/Aelyra/Aelyra.uplugin"})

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
                mock.patch.object(Path, "unlink", failing(Path.unlink, False)), mock.patch.object(pack_plugin.os, "fsync", failing(pack_plugin.os.fsync, False)), \
                mock.patch.object(shutil, "rmtree", killed):
            try:
                call()
                return False
            except PermissionError:
                return True
            finally:
                self.alone()

    def test_une_copie_coupee_se_reprend(self):
        root, copy = self.small()

        def whole():
            """La copie est exactement le dépôt, et l'outil la reconnaît comme la sienne."""
            wanted = plan(root, root / "plugin")
            self.assertEqual({n: p.read_bytes() for n, p in listing(self.copy).items() if n != SEAL}, {n: p.read_bytes() for n, p in wanted.items()})
            self.assertEqual(copy(), [])
            self.assertFalse((self.copy / STAGE.parts[0]).exists(), "rien ne traîne")

        cuts = 0
        while True:  # première copie, coupée à chaque geste possible
            shutil.rmtree(self.project / "Plugins", ignore_errors=True)
            if not self.cut(copy, cuts):
                break
            copy(check=True)
            copy()
            whole()
            cuts += 1
        self.assertGreater(cuts, 12)

        updates, turn = 0, 0
        while True:  # mise à jour : un fichier change, un arrive, un s'en va ; coupée deux fois, et le dépôt avance entre les deux
            turn += 1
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
        self.assertGreater(updates, 8)

    def test_une_copie_coupee_garde_le_travail_des_autres(self):
        root, copy = self.small()
        copy()
        (root / "native/zone/realm.h").write_text("// deux", "utf-8")
        (root / "design/data/realm.json").write_text("[]", "utf-8")
        self.assertTrue(self.cut(copy, 7), "coupée entre deux fichiers")
        mine = self.copy / "Shared/native/zone/realm.h"
        mine.write_text("// à moi", "utf-8")
        with self.assertRaisesRegex(PackError, "modifiée sur place"):
            copy()
        self.assertEqual(mine.read_text("utf-8"), "// à moi")

    def test_un_fichier_enregistre_pendant_la_copie_reste(self):
        """La copie est relue, puis quelqu'un enregistre un fichier avant que le sien n'arrive : le sien reste."""
        root, copy = self.small()
        for late in ("Shared/native/zone/realm.h", "Source/Vieux.h"):
            shutil.rmtree(self.project / "Plugins", ignore_errors=True)
            (root / "plugin/Source/Vieux.h").write_text("//", "utf-8")
            copy()
            (root / "plugin/Source/Vieux.h").unlink()
            (root / "native/zone/realm.h").write_text("// nouveau pour %s" % late, "utf-8")
            real = shutil.copyfile

            def meanwhile(a, b):
                (self.copy / late).write_text("// à moi", "utf-8")
                return real(a, b)

            with mock.patch.object(shutil, "copyfile", meanwhile), self.assertRaisesRegex(PackError, late + " vient d'être modifié"):
                copy()
            self.assertEqual((self.copy / late).read_text("utf-8"), "// à moi")
            with self.assertRaisesRegex(PackError, "modifiée sur place"):
                copy()

    def test_dit_tout_ce_qui_a_ete_modifie(self):
        root, copy = self.small()
        copy()
        for row in range(12):
            (self.copy / ("Note%d.txt" % row)).write_text("à moi", "utf-8")
        with self.assertRaises(PackError) as refused:
            copy()
        for row in range(12):
            self.assertIn("Note%d.txt" % row, str(refused.exception))

    def test_un_sceau_illisible_se_dit(self):
        root, copy = self.small()
        copy()
        good = json.loads((self.copy / SEAL).read_text("utf-8"))
        for bad in ("", "{", "[]", "null", '{"a": 1}', json.dumps({"avant": good}), json.dumps({"avant": good, "apres": 3})):
            (self.copy / SEAL).write_text(bad, "utf-8")
            with self.assertRaisesRegex(PackError, "illisible", msg=bad):
                copy()
        (self.copy / SEAL).write_bytes(b"\xff\xfe{")
        with self.assertRaisesRegex(PackError, "illisible"):
            copy()

    def gestures(self, call):
        """Les gestes de la copie sur le disque, dans l'ordre : (geste, nom)."""
        seen = []

        def noted(real, kind, which):
            def act(*args, **more):
                seen.append((kind, args[which] if isinstance(args[which], int) else Path(args[which]).name))
                return real(*args, **more)
            return act

        with mock.patch.object(pack_plugin.os, "replace", noted(pack_plugin.os.replace, "pose", 1)), mock.patch.object(Path, "unlink", noted(Path.unlink, "retire", 0)), \
                mock.patch.object(pack_plugin.os, "fsync", noted(pack_plugin.os.fsync, "écrit", 0)), mock.patch.object(shutil, "copyfile", noted(shutil.copyfile, "copie", 0)):
            call()
        return seen

    def test_l_ordre_des_gestes(self):
        root, copy = self.small()
        (root / "plugin/Source/Ancien").mkdir()
        (root / "plugin/Source/Ancien/Vieux.h").write_text("//", "utf-8")
        copy()
        # Un renommage de casse : sous Windows, retirer l'ancien nom après avoir posé le neuf perdrait le fichier.
        shutil.move(root / "plugin/Source/Ancien", root / "plugin/Source/ancien")
        (root / "plugin/Source/ancien/Vieux.h").rename(root / "plugin/Source/ancien/vieux.h")
        seen = self.gestures(copy)
        self.assertEqual([kind for kind, _ in seen], ["copie", "écrit", "écrit", "pose", "retire", "pose", "écrit", "pose"])
        self.assertEqual([name for kind, name in seen if kind in ("pose", "retire")], [SEAL, "Vieux.h", "vieux.h", SEAL])
        self.assertFalse((self.copy / "Source/Ancien").exists(), "le dossier vidé s'en va")
        self.assertTrue((self.copy / "Source/ancien/vieux.h").is_file())
        self.assertEqual(self.gestures(copy), [], "rien à changer : rien n'est écrit, même le sceau")

    def test_le_dernier_sceau_se_refait(self):
        """Tout est posé, mais le sceau final a échoué : la copie suivante le pose, même sans autre fichier à changer."""
        root, copy = self.small()
        real, left = pack_plugin.os.replace, [len(plan(root, root / "plugin")) + 1]

        def last(a, b):
            left[0] -= 1
            if left[0] < 0:
                raise PermissionError("tenu")
            return real(a, b)

        with mock.patch.object(pack_plugin.os, "replace", last), self.assertRaises(PermissionError):
            copy()
        self.assertIn("avant", json.loads((self.copy / SEAL).read_text("utf-8")))
        self.assertEqual(copy(), [])
        self.assertNotIn("avant", json.loads((self.copy / SEAL).read_text("utf-8")))

    def test_une_copie_sur_un_autre_disque(self):
        """Plugins/Aelyra peut être un lien vers un autre disque, où un fichier ne se déplace pas d'un coup."""
        root, copy = self.small()
        real = pack_plugin.os.replace

        def same_disk(a, b):
            if not Path(a).resolve().is_relative_to(self.copy.resolve()) or not Path(b).resolve().is_relative_to(self.copy.resolve()):
                raise OSError(18, "Invalid cross-device link")
            return real(a, b)

        with mock.patch.object(pack_plugin.os, "replace", same_disk):
            self.assertTrue(copy())

    def test_une_copie_refusee_par_le_disque_dit_quoi_faire(self):
        real = pack_plugin.os.replace
        with mock.patch.object(sys, "argv", ["pack_plugin", str(self.project)]), mock.patch.object(pack_plugin.os, "replace", side_effect=PermissionError("tenu")):
            with self.assertRaisesRegex(SystemExit, "relancer la même commande"):
                main()
        self.assertIs(pack_plugin.os.replace, real)
        with mock.patch.object(sys, "argv", ["pack_plugin", str(self.project)]), mock.patch("builtins.print") as said:
            main()
        self.assertIn("horloges", " ".join(str(line) for line in said.call_args_list))
        self.assertEqual(pack(self.project), [])

    def test_un_fichier_qui_change_pendant_la_copie(self):
        root, copy = self.small()
        real = shutil.copyfile

        def late(a, b):
            Path(a).write_text("// pendant la copie", "utf-8")
            return real(a, b)

        with mock.patch.object(shutil, "copyfile", late), self.assertRaisesRegex(PackError, "pendant la copie"):
            copy()
        self.assertEqual(listing(self.copy), {}, "rien n'est posé")
        self.assertTrue(copy())

    def test_signale_un_projet_sans_controle_des_horloges(self):
        self.assertFalse(unguarded(ROOT / "engine" / "Aelyra"), "le projet du dépôt est protégé")
        self.assertTrue(unguarded(self.project), "aucun réglage")
        ini = self.project / "Config" / "DefaultGame.ini"
        ini.parent.mkdir()
        section, both = "[/Script/Engine.GameNetworkManager]\n", ("bMovementTimeDiscrepancyDetection", "bMovementTimeDiscrepancyResolution")
        for text, open_door in (("=True", False), (" = true ", False), ("=1", False), ("=False", True), ("=0", True)):
            for key, other in (both, both[::-1]):
                ini.write_text(section + "%s=True\n%s%s\n" % (other, key, text), "utf-8")
                self.assertEqual(unguarded(self.project), open_door, key + text)
        for key in both:
            ini.write_text(section + key + "=True\n", "utf-8")
            self.assertTrue(unguarded(self.project), key + " seul")
        ini.write_text(section + "%s=True\n%s=True\n%s=False\n" % (*both, both[0]), "utf-8")
        self.assertTrue(unguarded(self.project), "la dernière valeur l'emporte")
        for text in ("; %s=True\n; %s=True\n" % both, "[/Script/Autre.Reglage]\n%s=True\n%s=True\n" % both):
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
