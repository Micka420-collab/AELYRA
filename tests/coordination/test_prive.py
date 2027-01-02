"""Le dépôt est public : ce qui ne doit pas y entrer se voit avant la fusion, et le contrôle lui-même n'en répète rien.

Les exemples sont écrits en deux morceaux : entiers, ils seraient refusés par le contrôle qu'ils essaient.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.coordination import prive

SUITE = "Ab3d" * 12
PRIVES = {
    "clé privée": ["-----BEGIN OPENSSH " + f"PRIVATE KEY-----\n{SUITE}\n", "\"-----BEGIN " + f"PRIVATE KEY-----\\n{SUITE}\"", "'-----BEGIN RSA " + f"PRIVATE KEY-----',\n  '{SUITE}'",
                   "-----BEGIN PGP " + f"PRIVATE KEY BLOCK-----\nVersion: essai 2\nComment: à moi\n\n{SUITE}", "-----BEGIN RSA " + f"PRIVATE KEY-----\nProc-Type: 4,ENCRYPTED\nDEK-Info: AES-128-CBC,0A1B\n\n{SUITE}",
                   "\"-----BEGIN RSA " + f"PRIVATE KEY-----\\nProc-Type: 4,ENCRYPTED\\n\\n{SUITE}\"", "PrivateKey" + f" = {SUITE[:43]}=", "\"preshared_key\"" + f": \"{SUITE[:43]}=\""],
    "jeton": ["ghp_" + SUITE[:36], "github_pat_" + SUITE, "sk-" + "ant-" + SUITE, "sk_" + "live_" + SUITE[:24], "whsec_" + SUITE, "AKIA" + "ABCDEFGH12345678", "AIza" + SUITE[:35], "xoxb" + "-1234567890-abc",
              "glpat-" + SUITE[:20], "ya29." + SUITE, "GOCSPX-" + SUITE[:28], "hf_" + SUITE[:34], "npm_" + SUITE[:36], "pypi-" + SUITE + "Ab3d", "sbp_" + "0a1b" * 10, "shpat_" + "0a1b" * 8, "dop_v1_" + "0a1b" * 16,
              "SG." + f"{SUITE[:22]}.{SUITE[:43]}", "N" + f"{SUITE[:25]}.Ab3dAb.{SUITE[:38]}", "tskey-" + "auth-k1", "PVEAPIToken=" + "a@pve!b=01234567-89ab-cdef-0123-456789abcdef", "eyJ" + f"{SUITE}.eyJ{SUITE}.{SUITE}", "https://discord.com/api/" + f"webhooks/123456/{SUITE}"],
    "mot de passe écrit": ["POSTGRES_PASSWORD=" + "'abcd1234'", "\"password\"" + ": \"abcdefgh\"", "'passwd'" + ": 'abcdefgh'", "passphrase" + " = \"abcdefgh\"", "mdp" + "='abcdefgh'", "mot_de_passe_du_jeu" + " = \"abcd1234\"",
                           "x\n  - JEU_PASSWORD=" + "abcdefgh", "x\nexport MDP=" + "abcdefgh", "x\nPASSWD: " + "abcdefgh", "sshpass -p " + "abcd ssh jeu", "sshpass -p" + "'abcd' ssh jeu",
                           "curl -s -u " + "moi:abcd https://exemple.org", "curl --user=" + "'moi:abcd' https://exemple.org", "curl -u \"$QUI:" + "abcd\" https://exemple.org",
                           "mdp : " + "abcd1234", "mdp:" + "abcd1234", "le mot de passe est " + "abcd1234.", "**Mot de passe** : `" + "abcd1234`", "| mots de passe | " + "abcd1234 |", "mot de passe :\n\n    " + "abcd1234", "password: " + "abcd1234",
                           "passwd : " + "abcd1234", "passphrase : " + "abcd1234", "mot de passe : « " + "a1b2c3 »", "`mdp` : " + "abcd1234", "\"mdp\" : " + "abcd1234", "'mdp' : " + "abcd1234", "mdp = " + "abcd1234", "x\nmdp=" + "abcd1234",
                           "-o username=moi,password=" + "abcd1234,uid=0", "mdp " + "ab1cd234", *("root, mot de passe « " + f"Soleil77{signe} »" for signe in "!@#%&"), "qm set 1 --cipassword " + "abcd1234", "--cipassword=" + "abcd1234",
                           "New-SmbMapping -Password " + "abcd1234", "cmdkey /add:serveur /pass:" + "abcd1234", "ConvertTo-SecureString " + "'abcd1234' -AsPlainText", "ConvertTo-SecureString -String " + "\"abcd1234\" -Force",
                           "net use Z: \\\\serveur\\jeu /user:moi " + "abcd1234", "net use Z: \\\\serveur\\jeu " + "abcd1234 /user:moi", "smbclient //serveur/jeu -U moi%" + "abcd1234", "mysqldump -u moi -p" + "abcd1234 jeu",
                           "plink -ssh -pw " + "abcd1234 serveur", "pscp -pw " + "abcd1234 a serveur:", "psftp -pw " + "abcd1234 serveur", "openssl " + "passwd -6 abcd1234", "sudo chpasswd <<< moi:" + "abcd1234", "chpasswd <<<\"moi:" + "abcd1234\"",
                           "x\n  root:" + "abcd1234\n", "echo 'moi:" + "abcd1234' | sudo chpasswd", "echo \"$QUI:" + "abcd1234\" | chpasswd", "echo -n " + "abcd1234 | sudo -S ls", "printf '" + "abcd1234\\nabcd1234\\n' | smbpasswd -s -a moi"],
    "lien avec mot de passe": ["postgres://aelyra:" + "abcd1234@base.exemple/jeu", "https://moi:" + "jeton-long@exemple.org/depot"],
    "adresse d'une machine": ["192.168." + "77.7", "10.0." + "0.9", "172.20." + "3.9", "100.100." + "1.2", "http://192.168." + "77.7:8006/", "192.168." + "77.7/24", "la machine est 192.168." + "77.7.", "machine.192.168." + "77.7",
                              "82.64." + "7.7", "172.32." + "1.4", "100.128." + "7.1", "5.39." + "7.7", "2a01:e0a:" + "12:34::5", "FE80::" + "be24:11ff:fe0a:1b2c", "[fd12:3456::" + "7]:8006", "BC:24:11:" + "0A:1B:2C", "bc-24-11-" + "0a-1b-2c",
                              "jeu.tail0a1b." + "ts.net"],
    "dossier personnel": ["C:\\Users\\" + "Prenom\\jeu", "d:/users/" + "prenom/jeu", "C:\\\\Users\\\\" + "prenom\\\\jeu", "/mnt/c/Users/" + "prenom", "(C:\\Users\\" + "prenom)"],
    "courriel personnel": ["prenom.nom@" + "gmail.com", "Quelqu-un@" + "Orange.fr"],
}
SAINS = ["mot de passe Windows11", "un mot de passe OAuth2.0", "mot de passe 24h/24", "mots de passe questions1", "mot de passe estampille2", "mot de passe : 12 caractères", "mot de passe : 12345678", "mot de passe : illisible",
         *(f"(mot de passe : {bord[0]}2FA{bord[1]}/TOTP" for bord in ("``", "''", '""', "«»", "  ", "||", " )")), *(f"mot de passe : {debut}mot2passe" for debut in ("$", "/etc/jeu/", "~/", "./", "--", "https://")),
         *(f"mot de passe : {methode}" for methode in ("argon2id", "bcrypt12", "scrypt2048", "pbkdf2-sha256", "sha-256", "sha512crypt", "md5crypt", "aes-256-gcm", "wpa3-sae", "base64url", "ed25519")),
         "connecte(password=secret2)", "connecte(password=secret2, qui=moi)", "mdp : genere(mot2passe)", "mdp : lu[mot2passe]", "mot de passe : <mot2passe>", "mdp : jeu-${MOT2}", "--password \"$MOT2PASSE\"", "qm set 1 --password --champ2mot",
         "echo \"root:$MOT2PASSE\" | chpasswd", "chpasswd <<< \"root:$MOT2PASSE\"", "x\nroot:x:0:0:root:/root:/bin/bash", "echo etiquette2 | sort", "type=\"password\" id=champ2mot", "password2reset_mail", "mon_password : mot2passe", "type=\"password\" maxlength=64", "echo \"etiquette:v1.2.3\"", "x\nroot:x:0:0:root:/root:/bin/bash", "un mot de passe réinitialisé 24h après", "les mots de passe, 3e partie",
         "version 10.5.1", "192.168.0.0/16 et 10.0.0.0/8", "127.0.0.1", "192.0.2.10", "1.10.0.0.7", "10.0.0.7.1", "v10.5.1.2", "10.5.1.2rc1", "https://a:b@exemple.org", "192.168.1.20",
         "le paquet 4.0.3.7", "le paquet 0.12.3.4", "8.8.8.8", "255.255.255.0", "255.255.255.255", "224.0.0.251", "169.254.10.11", "198.51.100.7", "203.0.113.7", "300.64.7.7", "2001:db8::7", "fd7a:115c:a1e0::/48", "fe80::1", "le 2027:01:02 à 05:14", "std::fe80::dec",
         "00:00:00:00:00:00", "FF:FF:FF:FF:FF:FF", "0a:1b:2c:3d:4e:5f:6a:7b", "vm.abc.ts.net", "aide.ts.net", "C:\\Users\\nom\\jeu", "C:/Users/Public/jeu", "C:\\Users\\<ton nom>", "C:\\Users\\%USERNAME%", "C:\\Users\\quelqu'un", "/home/nom/jeu",
         "PASSWORD=\"$LE_MOT_DU_JEU\"", "password = \"{mot_du_jeu}\"", "password: \"<le-mot-du-jeu>\"", "mdp = '%MOT_DU_JEU%'", "password: '********'", "password: \"${{ secrets.JEU }}\"", "password = \"court\"", "x\nMDP=$(openssl rand -hex 16)", "x\nPASSWORD = lis_le_mot()", "password=\"\"", "type=\"password\" name=\"mot\"", 'sshpass -p "$MOT" ssh jeu',
         "curl -u \"$QUI:$MOT\" https://exemple.org", "curl -u moi https://exemple.org", "curl --user-agent=essai:jeu https://exemple.org", "curl https://exemple.org | tr -u a:b", "PrivateKey = <la clé>", "-----BEGIN PGP " + f"PUBLIC KEY BLOCK-----\n\n{SUITE}", "noreply@anthropic.com", "marie@exemple.org",
         "https://exemple.org:8080/a@b", "git@github.com:a/b.git", "-----BEGIN " + "PRIVATE KEY----- est le début d'une clé", "le mot de passe se choisit à l'installation", "task-" + "a" * 30, "${{ github.event.number }}"]


def git(ou: Path, *demande: str) -> None:
    subprocess.run(["git", "-C", str(ou), "-c", "user.name=essai", "-c", "user.email=essai@invalid", "-c", "commit.gpgsign=false", *demande], check=True, capture_output=True)


class Formes(unittest.TestCase):
    def test_chaque_forme_est_vue_sous_son_nom(self):
        self.assertEqual(set(PRIVES), set(prive.FORMES))
        for nom, exemples in PRIVES.items():
            for exemple in exemples:
                with self.subTest(nom, debut=exemple[:12]):
                    vus = list(prive.cherche(f"un\ndeux {exemple} fin"))
                    self.assertEqual({v[1] for v in vus}, {nom})
                    self.assertIn(vus[0][0], (2, 3))                               # 3 : la forme ne compte qu'au début d'une ligne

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

    def dit(self, **monde):
        with contextlib.redirect_stdout(io.StringIO()) as sortie, mock.patch.dict(os.environ, monde):
            if not monde:
                os.environ.pop("GITHUB_EVENT_PATH", None)                          # GitHub le donne aussi à ces essais
            code = prive.main(self.ou)
        return code, sortie.getvalue()

    def test_un_depot_propre_passe(self):
        self.assertEqual(self.dit()[0], 0)

    def test_dit_ou_et_jamais_quoi(self):
        exemples = [exemple for suite in PRIVES.values() for exemple in suite]
        for i, exemple in enumerate(exemples):
            self.ecris(f"dossier é/à voir {i}.txt", f"un\n{exemple}\n")
        code, sortie = self.dit()
        self.assertEqual(code, 1)
        for i, exemple in enumerate(exemples):
            self.assertRegex(sortie, rf"(?m)^dossier é/à voir {i}\.txt:[23] : ")          # pas encore dans un commit, et déjà vu
            self.assertNotIn(exemple, sortie)
        for morceau in (SUITE[:8], "abcd", "prenom", "77.7", "0a1b"):
            self.assertNotIn(morceau, sortie.lower() if morceau != SUITE[:8] else sortie)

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

    def test_ce_qu_ecrit_powershell_se_lit(self):
        for codage, marque in (("utf-16-le", b"\xff\xfe"), ("utf-16-be", b"\xfe\xff")):
            self.ecris("sortie.txt", marque + ("un\r\nla machine 192.168." + "77.7\r\n").encode(codage))
            self.assertIn("sortie.txt:2 : adresse d'une machine", self.dit()[1], codage)
        self.valide("sortie")
        self.ecris("sortie.txt", "rien\n")
        self.valide("sortie vidée")
        self.assertRegex(self.dit()[1], r"(?m)^commit [0-9a-f]+, sortie\.txt : adresse d'une machine$")

    def test_un_jeton_dans_un_dessin_se_voit_aussi_apres_coup(self):
        jeton = ("ghp_" + SUITE[:36]).encode()
        for contenu in (b"\x89PNG\0\0" + jeton + b"\0", b"\0\0\0" + jeton.decode().encode("utf-16-le")):
            self.ecris("image.png", contenu)
            self.assertIn("image.png:1 : jeton", self.dit()[1])
        self.ecris("photo.jpg", b"\xff\xd8\0\0" + PRIVES["clé privée"][0].encode())
        self.assertIn("photo.jpg:1 : clé privée", self.dit()[1])
        (self.ou / "photo.jpg").unlink()
        self.valide("image")
        self.ecris("image.png", b"\x89PNG\0\0")
        self.valide("image propre")
        self.assertRegex(self.dit()[1], r"(?m)^commit [0-9a-f]+, image\.png : jeton$")

    def test_un_fichier_que_git_ne_montre_pas_se_lit_quand_meme(self):
        self.ecris(".gitattributes", "*.lock -diff\n")
        self.ecris("dossier é/a.lock", "machine 192.168." + "77.7\n")
        self.valide("caché")
        self.ecris("dossier é/a.lock", "rien\n")
        self.valide("propre")
        self.assertRegex(self.dit()[1], r"(?m)^commit [0-9a-f]+, dossier é/a\.lock : adresse d'une machine$")

    def test_le_message_d_une_etiquette_est_public_aussi(self):
        self.ecris("lu.txt", "bonsoir\n")
        self.valide("essai sur 192.168." + "77.7")
        git(self.ou, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(self.ou, "tag", "simple")                                              # elle répète le message d'un commit que main a déjà
        git(self.ou, "tag", "-a", "v1", "-m", "première")
        self.assertEqual(self.dit()[0], 0)
        git(self.ou, "tag", "-a", "v2", "-m", "essai\n\nsur 192.168." + "77.7")
        self.assertEqual(self.dit()[1].splitlines()[0], "étiquette v2, son message : adresse d'une machine")

    def test_le_titre_et_la_description_d_une_pull_request(self):
        recu = self.ou.parent / (self.ou.name + ".json")
        self.addCleanup(recu.unlink)
        for demande, attendu in (({"title": "Essai", "body": None}, None), ({"title": "Sur 192.168." + "77.7", "body": ""}, "pull request, son titre"), ({"title": "", "body": "un\n192.168." + "77.7"}, "pull request, sa description")):
            recu.write_text(json.dumps({"pull_request": demande}), "utf-8")
            code, sortie = self.dit(GITHUB_EVENT_PATH=str(recu))
            self.assertEqual((code, sortie.split(" : ")[0]) if attendu else code, (1, attendu) if attendu else 0)
        recu.write_text(json.dumps({"ref": "refs/heads/main"}), "utf-8")
        self.assertEqual(self.dit(GITHUB_EVENT_PATH=str(recu))[0], 0)               # une poussée n'a pas de pull request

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
