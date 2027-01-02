"""Le dépôt est public : ce qui ne doit pas y entrer se voit avant la fusion, et le contrôle lui-même n'en répète rien.

Les exemples sont écrits en deux morceaux : entiers, ils seraient refusés par le contrôle qu'ils essaient.
"""
from __future__ import annotations

import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.coordination import prive

SUITE = "Ab3d" * 12
PRIVES = {
    "clé privée": ["-----BEGIN OPENSSH " + f"PRIVATE KEY-----\n{SUITE}\n", "\"-----BEGIN " + f"PRIVATE KEY-----\\n{SUITE}\"", "'-----BEGIN RSA " + f"PRIVATE KEY-----',\n  '{SUITE}'"],
    "jeton": ["ghp_" + SUITE[:36], "github_pat_" + SUITE, "sk-" + "ant-" + SUITE, "sk_" + "live_" + SUITE[:24], "whsec_" + SUITE, "AKIA" + "ABCDEFGH12345678", "AIza" + SUITE[:35], "xoxb" + "-1234567890-abc",
              "tskey-" + "auth-k1", "PVEAPIToken=" + "a@pve!b=01234567-89ab-cdef-0123-456789abcdef", "eyJ" + f"{SUITE}.eyJ{SUITE}.{SUITE}", "https://discord.com/api/" + f"webhooks/123456/{SUITE}"],
    "lien avec mot de passe": ["postgres://aelyra:" + "abcd1234@base.exemple/jeu", "https://moi:" + "jeton-long@exemple.org/depot"],
    "adresse d'une machine": ["192.168." + "77.7", "10.0." + "0.9", "172.20." + "3.9", "100.100." + "1.2", "http://192.168." + "77.7:8006/", "192.168." + "77.7/24", "la machine est 192.168." + "77.7.", "machine.192.168." + "77.7"],
    "courriel personnel": ["prenom.nom@" + "gmail.com", "Quelqu-un@" + "Orange.fr"],
}
SAINS = ["version 10.5.1", "192.168.0.0/16 et 10.0.0.0/8", "127.0.0.1", "192.0.2.10", "172.32.1.4", "100.128.0.1", "1.10.0.0.7", "10.0.0.7.1", "v10.5.1.2", "10.5.1.2rc1", "https://a:b@exemple.org", "192.168.1.20", "noreply@anthropic.com", "marie@exemple.org",
         "https://exemple.org:8080/a@b", "git@github.com:a/b.git", "-----BEGIN " + "PRIVATE KEY----- est le début d'une clé", "le mot de passe se choisit à l'installation", "task-" + "a" * 30, "${{ github.event.number }}"]


def git(ou: Path, *demande: str) -> None:
    subprocess.run(["git", "-C", str(ou), "-c", "user.name=essai", "-c", "user.email=essai@invalid", "-c", "commit.gpgsign=false", *demande], check=True, capture_output=True)


class Formes(unittest.TestCase):
    def test_chaque_forme_est_vue_sous_son_nom(self):
        self.assertEqual(set(PRIVES), set(prive.FORMES))
        for nom, exemples in PRIVES.items():
            for exemple in exemples:
                self.assertEqual(list(prive.cherche(f"un\ndeux {exemple} fin")), [(2, nom)], exemple[:12])

    def test_un_fichier_de_cles_se_reconnait_a_son_nom(self):
        for nom in (".env", "serveur/.env.local", "prod.env", "id_ed25519", "clés/Serveur.PEM", "a.pfx", "coffre.kdbx"):
            self.assertEqual(list(prive.cherche("", nom)), [(1, "fichier de clés")], nom)
        for nom in ("", ".env.example", "id_ed25519.pub", "pem/lisez-moi.txt", "clavier.keys", "environnement.py"):
            self.assertEqual(list(prive.cherche("", nom)), [], nom)

    def test_le_reste_ne_gene_personne(self):
        for sain in SAINS:
            self.assertEqual(list(prive.cherche(f"un\ndeux {sain} fin")), [], sain)


class Depot(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.ou = Path(dossier.name)
        git(self.ou, "init", "-q", "-b", "main")
        self.ecris("lu.txt", "bonjour\n")
        self.valide("début")
        git(self.ou, "update-ref", "refs/remotes/origin/main", "HEAD")

    def ecris(self, nom, texte):
        (self.ou / nom).parent.mkdir(parents=True, exist_ok=True)
        (self.ou / nom).write_bytes(texte if isinstance(texte, bytes) else texte.encode())

    def valide(self, message):
        git(self.ou, "add", "-A")
        git(self.ou, "commit", "-q", "-m", message)

    def dit(self):
        with contextlib.redirect_stdout(io.StringIO()) as sortie:
            code = prive.main(self.ou)
        return code, sortie.getvalue()

    def test_un_depot_propre_passe(self):
        self.assertEqual(self.dit()[0], 0)

    def test_dit_ou_et_jamais_quoi(self):
        for exemples in PRIVES.values():
            for i, exemple in enumerate(exemples):
                with self.subTest(exemple[:12]):
                    self.ecris("dossier é/à voir.txt", f"un\n{exemple}\n")
                    code, sortie = self.dit()
                    self.assertEqual(code, 1)
                    self.assertIn("dossier é/à voir.txt:2 : ", sortie)          # pas encore dans un commit, et déjà vu
                    self.assertNotIn(exemple, sortie)
                    self.assertNotIn(SUITE[:8], sortie)

    def test_ce_qui_a_ete_retire_reste_dans_l_historique(self):
        self.ecris("dossier é/notes du soir.txt", "machine 192.168." + "77.7\n")
        self.valide("notes")
        self.ecris("dossier é/notes du soir.txt", "machine du salon\n")
        self.valide("notes sans adresse")
        code, sortie = self.dit()
        self.assertEqual(code, 1)
        self.assertRegex(sortie, r"(?m)^commit [0-9a-f]+, dossier é/notes du soir\.txt : adresse d'une machine$")
        self.assertNotIn("soir.txt:", sortie)

    def test_ce_que_main_a_deja_ne_se_redit_pas_a_chaque_pull_request(self):
        self.ecris("notes.txt", "machine 192.168." + "77.7\n")
        self.valide("notes")
        git(self.ou, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.assertIn("notes.txt:1 : ", self.dit()[1])                             # encore dans le dossier : à enlever
        self.ecris("notes.txt", "machine du salon\n")
        self.valide("notes sans adresse")
        self.assertEqual(self.dit()[0], 0)                                         # l'enlever n'est pas une faute

    def test_un_coffre_illisible_se_voit_quand_meme(self):
        self.ecris("mes clés.kdbx", b"\x03\xd9\xa2\x9a\0\0")
        self.assertIn("mes clés.kdbx:1 : fichier de clés", self.dit()[1])
        self.valide("coffre")
        (self.ou / "mes clés.kdbx").unlink()
        self.valide("sans coffre")
        sortie = self.dit()[1].splitlines()
        self.assertRegex(sortie[0], r"^commit [0-9a-f]+, mes clés\.kdbx : fichier de clés$")
        self.assertEqual(len(sortie), 2)                                           # le commit qui le supprime n'est pas une faute

    def test_une_cle_sur_plusieurs_lignes_dans_un_commit(self):
        self.ecris("cle.pem", PRIVES["clé privée"][0])
        self.valide("clé")
        (self.ou / "cle.pem").unlink()
        self.valide("sans clé")
        self.assertRegex(self.dit()[1], r"(?m)^commit [0-9a-f]+, cle\.pem : clé privée$")

    def test_le_message_d_un_commit_est_public_aussi(self):
        self.ecris("lu.txt", "bonsoir\n")
        self.valide("essai sur 192.168." + "77.7")
        self.assertRegex(self.dit()[1], r"(?m)^commit [0-9a-f]+, son message : adresse d'une machine$")

    def test_ce_qu_une_fusion_ajoute_a_la_main(self):
        git(self.ou, "checkout", "-q", "-b", "autre")
        self.ecris("lu.txt", "bonsoir\n")
        self.valide("autre")
        git(self.ou, "checkout", "-q", "main")
        self.ecris("lu.txt", "salut\n")
        self.valide("ici")
        with self.assertRaises(subprocess.CalledProcessError):
            git(self.ou, "merge", "autre")
        self.ecris("lu.txt", "machine 192.168." + "77.7\n")
        self.valide("réunis")
        self.ecris("lu.txt", "salut et bonsoir\n")
        self.valide("propre")
        self.assertRegex(self.dit()[1], r"(?m)^commit [0-9a-f]+, lu\.txt : adresse d'une machine$")

    def test_un_dessin_n_est_pas_un_texte_et_un_texte_mal_ecrit_se_lit_quand_meme(self):
        self.ecris("image.png", b"\x89PNG\0\0" + b"192.168." + b"77.7")
        self.assertEqual(self.dit()[0], 0)
        self.ecris("vieux.txt", "é".encode("latin-1") + b" 192.168." + b"77.7")
        self.assertIn("vieux.txt:1 : ", self.dit()[1])

    def test_un_lien_ne_fait_pas_lire_ailleurs(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt") as dehors:
            dehors.write("192.168." + "77.7")
            dehors.flush()
            (self.ou / "lien.txt").symlink_to(dehors.name)
            self.assertEqual(self.dit()[0], 0)

    def test_ce_que_git_ignore_n_est_pas_lu(self):
        self.ecris(".gitignore", "prive/\n")
        self.ecris("prive/a.txt", "192.168." + "77.7")
        self.assertEqual(self.dit()[0], 0)


if __name__ == "__main__":
    unittest.main()
