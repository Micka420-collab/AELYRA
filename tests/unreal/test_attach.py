import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.unreal import attach as tool
from tools.unreal.attach import MODE, NOTE, OURS, PLAY, Ini, attach, detach, main, pairs
from tools.unreal.pack_plugin import PackError

GAME = "; Le quai\r\n[/Script/EngineSettings.GeneralProjectSettings]\r\nProjectName=Orea\r\n\r\n[/Script/Engine.GameSession]\r\nMaxSpectators=2\r\n; gardé\r\nMaxPlayers=8\r\n"
INPUT = "[/Script/Engine.InputSettings]\nDefaultPlayerInputClass=/Script/Engine.PlayerInput\n+ActionMappings=(ActionName=\"Sauter\")\n"
SHEET = '{\n\t"FileVersion": 3,\n\t"Plugins": [\n\t\t{ "Name": "Niagara", "Enabled": true }\n\t]\n}\n'


class Attach(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.project = Path(folder.name) / "Orea"
        self.config = self.project / "Config"
        self.config.mkdir(parents=True)
        self.sheet = self.project / "Orea.uproject"
        self.sheet.write_bytes(SHEET.encode())
        (self.config / "DefaultGame.ini").write_bytes(b"\xef\xbb\xbf" + GAME.encode())
        (self.config / "DefaultInput.ini").write_bytes(INPUT.encode("utf-16"))
        # La copie du plugin a ses propres essais ; ici, elle ne ferait que ralentir.
        fake = mock.patch.object(tool, "pack", return_value=["x"])
        self.pack = fake.start()
        self.addCleanup(fake.stop)

    def files(self):
        return {p.relative_to(self.project).as_posix(): p.read_bytes() for p in sorted(self.project.rglob("*")) if p.is_file()}

    def value(self, file, section, key):
        return Ini(self.config / file).get(section, key)

    def test_les_modeles_suivent_les_noms_des_donnees(self):
        good = {"blade": "/Game/Orea/SK_A.SK_A", "ash_guard": "/Game/Orea/SK_B"}
        self.assertEqual(pairs(["%s=%s" % row for row in good.items()]), good)
        for bad in ("sword=/Game/A", "blade", "blade=C:/a.uasset", "ash_guard=/Game/A B", "=/Game/A"):
            with self.assertRaises(PackError):
                pairs([bad])

    def test_brancher_puis_tout_rendre_octet_pour_octet(self):
        before = self.files()
        attach(self.project, "first_steps", {"blade": "/Game/Heros/SK_Lame"}, {"blade": "/Game/Armes/SM_Lame.SM_Lame"})
        self.assertEqual(self.value("DefaultGame.ini", OURS, "Place"), "first_steps")
        self.assertEqual(self.value("DefaultGame.ini", OURS, "bTestGround"), "False")
        self.assertEqual(self.value("DefaultGame.ini", OURS, "Models"), '(("blade", "/Game/Heros/SK_Lame.SK_Lame"))')
        self.assertEqual(self.value("DefaultGame.ini", "/Script/Engine.GameSession", "MaxSpectators"), "0")
        self.assertEqual(self.value("DefaultGame.ini", "/Script/Engine.GameSession", "MaxPlayers"), "8")
        self.assertEqual(self.value("DefaultGame.ini", "/Script/EngineSettings.GeneralProjectSettings", "ProjectName"), "Orea", "le nom du projet n'est pas le nôtre")
        self.assertEqual(self.value("DefaultGame.ini", "/Script/Engine.GameNetworkManager", "bMovementTimeDiscrepancyDetection"), "True")
        self.assertEqual(self.value("DefaultInput.ini", "/Script/Engine.InputSettings", "DefaultPlayerInputClass"), "/Script/EnhancedInput.EnhancedPlayerInput")
        self.assertEqual(self.value("DefaultEditorPerProjectUserSettings.ini", PLAY, "AdditionalServerGameOptions"), MODE)
        names = {p["Name"]: p["Enabled"] for p in json.loads(self.sheet.read_text("utf-8"))["Plugins"]}
        self.assertEqual(names, {"Niagara": True, "Aelyra": True})
        raw = (self.config / "DefaultGame.ini").read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf; Le quai\r\n") and raw.count(b"\n") == raw.count(b"\r\n"), "encodage et fins de ligne gardés")
        self.assertTrue((self.config / "DefaultInput.ini").read_bytes().startswith(b"\xff\xfe"))
        self.assertEqual(detach(self.project), [])
        self.assertEqual(self.files(), before)

    def test_rebrancher_ne_change_rien_et_garde_la_valeur_d_origine(self):
        before = self.files()
        attach(self.project, "first_steps")
        once = self.files()
        self.assertEqual(attach(self.project, "first_steps")[1], [])
        self.assertEqual(self.files(), once)
        attach(self.project, "orea_quay")
        self.assertEqual(self.value("DefaultGame.ini", OURS, "Place"), "orea_quay")
        self.assertEqual(detach(self.project), [])
        self.assertEqual(self.files(), before)

    def test_ce_que_quelqu_un_a_change_depuis_reste(self):
        attach(self.project)
        game = Ini(self.config / "DefaultGame.ini")
        game.put("/Script/Engine.GameSession", "MaxSpectators", "4")
        game.put(OURS, "MusicMusic", "1")
        game.save()
        kept = detach(self.project)
        self.assertEqual(len(kept), 1)
        self.assertIn("MaxSpectators=4", kept[0])
        self.assertEqual(self.value("DefaultGame.ini", "/Script/Engine.GameSession", "MaxSpectators"), "4")
        self.assertEqual(self.value("DefaultGame.ini", OURS, "MusicMusic"), "1")
        self.assertIsNone(self.value("DefaultGame.ini", OURS, "Place"))

    def test_rien_ne_bouge_quand_le_plugin_ne_se_copie_pas(self):
        before = self.files()
        self.pack.side_effect = PackError("copie modifiée")
        with self.assertRaises(PackError):
            attach(self.project)
        self.assertEqual(self.files(), before)

    def test_refus(self):
        with self.assertRaisesRegex(PackError, "rien à retirer"):
            detach(self.project)
        self.sheet.write_text("{", "utf-8")
        with self.assertRaisesRegex(PackError, "illisible"):
            attach(self.project)
        (self.project / "Autre.uproject").write_text("{}", "utf-8")
        with self.assertRaisesRegex(PackError, "un seul"):
            attach(self.project)
        for bad in ("hache=/Game/x/y", "axe", "axe=C:/x", 'axe=/Game/x")),Place=("'):
            with self.assertRaises(PackError):
                pairs([bad])

    def test_editeur_ouvert_ou_lieu_inconnu(self):
        before = self.files()
        for opened, place, words in ((True, "first_steps", "éditeur"), (False, "nulle_part", "Lieu inconnu")):
            with mock.patch.object(tool, "editor_open", return_value=opened), mock.patch.object(sys, "argv", ["attach", str(self.project), "--place", place]):
                with self.assertRaisesRegex(SystemExit, words):
                    main()
        self.assertEqual(self.files(), before)

    def run_main(self, *words):
        """La commande telle qu'on la tape, éditeur fermé ; rend ce qu'elle écrit."""
        out = io.StringIO()
        with mock.patch.object(tool, "editor_open", return_value=False), mock.patch.object(sys, "argv", ["attach", str(self.project), *words]), contextlib.redirect_stdout(out):
            main()
        return out.getvalue()

    def test_la_commande_branche_puis_rend_tout(self):
        before = self.files()
        said = self.run_main("--place", "first_steps", "--model", "blade=/Game/Heros/SK_Lame", "--model", "bow=/Game/Heros/SK_Arc", "--weapon", "blade=/Game/Armes/SM_Lame")
        self.assertEqual(self.value("DefaultGame.ini", OURS, "Place"), "first_steps")
        self.assertEqual(self.value("DefaultGame.ini", OURS, "Models"), '(("blade", "/Game/Heros/SK_Lame.SK_Lame"),("bow", "/Game/Heros/SK_Arc.SK_Arc"))')
        self.assertEqual(self.value("DefaultGame.ini", OURS, "Weapons"), '(("blade", "/Game/Armes/SM_Lame.SM_Lame"))')
        about = json.loads(self.sheet.read_text("utf-8"))
        self.assertIn({"Name": "Aelyra", "Enabled": True}, about["Plugins"])
        settings = len(json.loads((self.project / NOTE).read_text("utf-8"))["reglages"])
        self.assertIn("1 fichier(s) du plugin copiés ou retirés, %d réglage(s) :" % (settings + 1), said)   # et le plugin, dans la fiche du projet
        for word in ("Place=first_steps", "Orea.uproject : plugin Aelyra actif", "éditeur fermé", MODE):
            self.assertIn(word, said)

        said = self.run_main("--remove")
        self.assertIn("Réglages rendus", said)
        self.assertNotIn("gardé", said)
        self.assertEqual(self.files(), before)
        with self.assertRaisesRegex(SystemExit, "rien à retirer"):
            self.run_main("--remove")

    def test_la_commande_dit_ce_que_quelqu_un_a_change(self):
        self.run_main("--place", "first_steps")
        ini = Ini(self.config / "DefaultGame.ini")
        ini.put(OURS, "Place", "ailleurs")
        ini.save()
        self.assertIn("  gardé, quelqu'un l'a changé depuis : DefaultGame.ini [%s] Place=ailleurs" % OURS, self.run_main("--remove"))
        self.assertEqual(self.value("DefaultGame.ini", OURS, "Place"), "ailleurs")

    def test_la_commande_refuse_un_modele_et_raconte_une_panne(self):
        before = self.files()
        for words in (("--model", "sword=/Game/A"), ("--weapon", "blade=C:/a.uasset")):
            with self.assertRaisesRegex(SystemExit, "écrire une école ou une créature"):
                self.run_main(*words)
        self.pack.side_effect = PermissionError("fichier tenu")
        with self.assertRaisesRegex(SystemExit, "interrompu : fichier tenu\n.*--remove"):
            self.run_main("--place", "first_steps")
        self.assertEqual(self.files(), before)

    def test_l_editeur_ouvert_se_voit_sous_windows_seulement(self):
        listed = {True: "UnrealEditor.exe              1036 Console     1  9 812 340 K\n", False: "INFO: No tasks are running which match the specified criteria.\n"}
        for opened, text in listed.items():
            done = subprocess.CompletedProcess([], 0, stdout=text)
            with mock.patch.object(tool.os, "name", "nt"), mock.patch.object(tool.subprocess, "run", return_value=done) as asked:
                self.assertIs(tool.editor_open(), opened)
            self.assertIn("IMAGENAME eq UnrealEditor.exe", asked.call_args.args[0])
        with mock.patch.object(tool.os, "name", "posix"), mock.patch.object(tool.subprocess, "run", side_effect=AssertionError("rien à demander")):
            self.assertIs(tool.editor_open(), False)

    def test_un_ini_sans_retour_final_ou_une_fiche_abimee(self):
        (self.config / "DefaultGame.ini").write_bytes(GAME.rstrip().encode())
        attach(self.project, "first_steps", chart="/Game/Cartes/L_Quai.L_Quai=first_steps")
        text = (self.config / "DefaultGame.ini").read_bytes().decode()
        self.assertTrue(text.endswith("\r\n"))
        self.assertIn("MaxPlayers=8\r\n", text)
        self.assertEqual(self.value("DefaultGame.ini", OURS, "Maps"), "/Game/Cartes/L_Quai.L_Quai=first_steps")
        note = self.project / NOTE
        for bad in ("[]", "{", '{"reglages": []}'):
            note.write_text(bad, "utf-8")
            before = self.files()
            for act in (lambda: attach(self.project), lambda: detach(self.project)):
                with self.assertRaisesRegex(PackError, "illisible"):
                    act()
            self.assertEqual(self.files(), before)

    def test_un_projet_qui_avait_deja_le_plugin_eteint(self):
        for plugins in ([{"Name": "Aelyra", "Enabled": False, "Optional": True}], None):
            about = {"FileVersion": 3}
            if plugins:
                about["Plugins"] = plugins
            self.sheet.write_text(json.dumps(about), "utf-8")
            attach(self.project)
            entry = json.loads(self.sheet.read_text("utf-8"))["Plugins"][0]
            self.assertIs(entry["Enabled"], True)
            self.assertEqual(entry.get("Optional"), True if plugins else None)
            detach(self.project)
            self.assertEqual(json.loads(self.sheet.read_text("utf-8")), about)
        with mock.patch.object(tool, "WANTED", [("DefaultGame.ini", "Une section absente")]), self.assertRaisesRegex(PackError, "ne dit rien"):
            attach(self.project)


if __name__ == "__main__":
    unittest.main()
